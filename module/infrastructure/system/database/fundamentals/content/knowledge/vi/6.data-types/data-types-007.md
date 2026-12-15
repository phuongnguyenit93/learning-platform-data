# Ngày, giờ, thời điểm và múi giờ

Khách hàng ở Hà Nội đặt cuộc hẹn lúc **10:00 ngày 15/01/2026**, còn nhân viên ở London mở cùng cuộc hẹn trên hệ thống. Hai người cần thấy **cùng một sự kiện thực tế**, nhưng giờ hiển thị theo địa phương có thể khác nhau. Ngược lại, cửa hàng quy định “mở cửa lúc 09:00 mỗi ngày” thì **09:00** là giờ địa phương theo lịch, không phải một thời điểm UTC cố định cho mọi ngày.

Đó là lý do trong cơ sở dữ liệu cần phân biệt **ngày lịch (date)**, **giờ trong ngày (time)**, **ngày giờ địa phương (local date-time)**, **thời điểm tuyệt đối (instant)**, **độ lệch UTC (offset)** và **múi giờ theo vùng (time zone)**. Chọn nhầm kiểu dữ liệu có thể dẫn đến lịch hẹn lệch giờ, báo cáo doanh thu sai ngày, sai thời hạn hết hiệu lực hoặc lỗi khi quốc gia thay đổi quy tắc giờ mùa hè.

Bài học thuộc chương **Kiểu dữ liệu** của module **DATABASE_FUNDAMENTALS**. Các khái niệm này nối liền việc thiết kế bảng và ràng buộc với SQL, giao dịch, truy vấn chỉ mục, kết nối ứng dụng và báo cáo trong kho dữ liệu.

Sau bài học, bạn có thể:

- Phân loại yêu cầu nghiệp vụ để chọn lưu **`DATE`**, **`TIME`**, **timestamp không múi giờ** hoặc **timestamp biểu diễn thời điểm tuyệt đối**.
- Phân biệt **UTC**, độ lệch `+07:00` và định danh múi giờ như `Asia/Ho_Chi_Minh` hoặc `America/New_York`.
- Giải thích vì sao giờ mùa hè (*Daylight Saving Time* – DST) tạo ra **giờ không tồn tại** và **giờ xuất hiện hai lần**.
- Viết truy vấn lọc và tổng hợp theo ngày địa phương mà vẫn giữ điều kiện lọc phù hợp cho chỉ mục.
- Nhận diện khác biệt giữa PostgreSQL, MySQL, SQL Server, Oracle Database và SQLite về kiểu ngày giờ.

## 1. Sáu khái niệm không thể dùng thay nhau

| Khái niệm | Trả lời câu hỏi | Ví dụ | Ứng dụng điển hình |
| --- | --- | --- | --- |
| **Ngày lịch** (*calendar date*) | Là **ngày nào** trên lịch? | `2026-01-15` | Ngày sinh, ngày nghỉ, hạn nộp theo lịch. |
| **Giờ trong ngày** (*local time*) | Đồng hồ hiển thị **mấy giờ**? | `09:00:00` | Giờ mở cửa hằng ngày, giờ học định kỳ. |
| **Ngày giờ địa phương** (*local date-time*, *wall time*) | Trên đồng hồ của một nơi là **ngày nào, mấy giờ**? | `2026-01-15 10:00:00` | Cuộc hẹn dự kiến ở một địa điểm; thời gian nhập từ lịch. |
| **Thời điểm tuyệt đối** (*instant*) | Sự kiện xảy ra **tại điểm nào trên trục thời gian**? | `2026-01-15T03:00:00Z` | Lúc thanh toán, thời điểm tạo bản ghi, hạn hết phiên. |
| **Độ lệch UTC** (*UTC offset*) | Giờ địa phương lệch UTC **bao nhiêu** tại thời điểm ấy? | `+07:00`, `-05:00` | Diễn giải timestamp kèm offset, trao đổi dữ liệu qua API. |
| **Múi giờ theo vùng** (*time zone*) | **Bộ quy tắc thời gian** áp dụng ở đâu và khi nào? | `Asia/Ho_Chi_Minh` | Lịch hẹn, lịch làm việc, quy đổi theo DST và lịch sử vùng. |

Ví dụ, lúc **10:00 ngày 15/01/2026** ở Việt Nam (UTC+07:00) ứng với thời điểm:

```text
Giờ địa phương: 2026-01-15 10:00:00
Vùng:           Asia/Ho_Chi_Minh
Độ lệch hôm đó: +07:00
Thời điểm UTC:  2026-01-15T03:00:00Z
```

Hai chuỗi `2026-01-15T10:00:00+07:00` và `2026-01-15T03:00:00Z` biểu diễn **cùng một thời điểm**, nhưng có cách thể hiện khác nhau.

Ngược lại, chỉ có `2026-01-15 10:00:00` thì **chưa đủ** để xác định một thời điểm: cần thêm múi giờ hoặc độ lệch và quy tắc xử lý trong vùng đó.

## 2. Phân biệt lịch, đồng hồ và trục thời gian

Hãy tưởng tượng một **trục thời gian UTC**; mỗi sự kiện hoàn tất có một vị trí trên trục đó. Người dùng ở những vùng khác nhau nhìn **cùng vị trí** qua đồng hồ và ngày lịch địa phương của họ.

```mermaid
flowchart LR
    A["10:00, 15/01/2026<br/>Asia/Ho_Chi_Minh"] --> C["Instant<br/>2026-01-15T03:00:00Z"]
    B["03:00, 15/01/2026<br/>UTC"] --> C
    C --> D[("Thời điểm được lưu<br/>trong CSDL")]
    D --> E["Hiển thị theo<br/>múi giờ người xem"]
```

Khi thiết kế, nên phân biệt ba nhu cầu:

1. **Ghi nhận một sự kiện đã xảy ra:** “đơn hàng được thanh toán lúc nào?”. Đây là **instant**; giá trị cần đại diện cho một mốc thời gian duy nhất.
2. **Ghi một quy tắc lịch:** “cửa hàng mở 09:00 từ thứ Hai đến thứ Sáu tại Hà Nội”. Đây là **giờ địa phương + quy tắc lịch + vùng**, không phải một instant duy nhất.
3. **Ghi một ngày không gắn giờ:** “sinh ngày 15/01/2000”. Đây là **calendar date**; chuyển qua UTC có thể làm lệch ngày sinh nếu vô tình gán một giờ và múi giờ.

Một giá trị ngày giờ tốt là giá trị **đúng loại ý nghĩa ngay từ đầu**. Lưu mọi thứ dưới dạng timestamp rồi xử lý về sau thường khiến ứng dụng phải đoán thời gian ban đầu có ý nghĩa gì.

## 3. UTC, offset và múi giờ theo vùng khác nhau thế nào?

**UTC** (Coordinated Universal Time) là chuẩn tham chiếu thời gian phổ biến giữa hệ thống. Ký hiệu `Z` trong chuỗi ngày giờ có nghĩa là **UTC (offset +00:00)**.

**Offset** là độ chênh lệch của đồng hồ địa phương so với UTC tại một thời điểm. Ví dụ:

- `2026-01-15T10:00:00+07:00` là **03:00 UTC**.
- `2026-01-15T10:00:00-05:00` là **15:00 UTC**.
- `2026-01-15T10:00:00Z` là **10:00 UTC**.

Cả ba chuỗi có **10:00** nhưng không cùng một instant vì các offset khác nhau.

**Time zone theo vùng** như `America/New_York` hoặc `Europe/London` lưu **quy tắc**: vùng đó có thể đổi offset theo thời gian, theo luật lịch sử hoặc DST. Đối với cùng New York:

| Thời điểm tại New York | Offset theo quy tắc năm 2026 | UTC tương ứng |
| --- | --- | --- |
| `2026-01-15 10:00` | `-05:00` | `2026-01-15T15:00:00Z` |
| `2026-07-15 10:00` | `-04:00` | `2026-07-15T14:00:00Z` |

Vì vậy:

- **`+07:00` là một offset**, không phải tên múi giờ theo vùng.
- **`Asia/Ho_Chi_Minh` là định danh vùng** trong cơ sở dữ liệu múi giờ IANA; với các ngày ví dụ, vùng này có offset `+07:00`.
- **`America/New_York` không tương đương `-05:00` quanh năm**, vì có các thời điểm offset là `-04:00`.
- Các viết tắt như `CST` hoặc `IST` dễ mơ hồ giữa nhiều vùng. Trong dữ liệu trao đổi lâu dài, ưu tiên ID vùng đầy đủ khi cần giữ **quy tắc địa phương**.

Một offset trong chuỗi timestamp có thể giúp xác định instant, nhưng **không đủ để tính chính xác quy tắc giờ địa phương của một thành phố cho những ngày tương lai**.

## 4. Giờ mùa hè (DST): có giờ không tồn tại và giờ lặp lại

Một số vùng chuyển đồng hồ theo mùa. Khi chuyển giờ, **ngày địa phương có thể không dài đúng 24 giờ**.

### 4.1. Khoảng giờ không tồn tại (*gap*)

Theo quy tắc giờ mùa hè của `America/New_York` năm 2026, ngày **08/03/2026** đồng hồ nhảy từ **01:59:59** sang **03:00:00**. Vì vậy:

```text
2026-03-08 01:30 tại New York  → tồn tại
2026-03-08 02:30 tại New York  → KHÔNG tồn tại
2026-03-08 03:30 tại New York  → tồn tại
```

Nếu một khách đặt lịch vào `02:30` hôm đó, hệ thống **không thể ánh xạ trực tiếp** giờ địa phương này tới một instant hợp lệ theo quy tắc vùng. Thư viện thời gian hoặc DBMS có thể báo lỗi, điều chỉnh sang giờ khác hoặc áp dụng chính sách mặc định; ứng dụng cần quy định và kiểm tra rõ hành vi.

### 4.2. Khoảng giờ lặp lại (*overlap*)

Ngày **01/11/2026**, New York chuyển từ giờ mùa hè trở lại giờ tiêu chuẩn. Khi đó **01:30** xuất hiện **hai lần**:

```text
2026-11-01 01:30 -04:00 → 2026-11-01T05:30:00Z
2026-11-01 01:30 -05:00 → 2026-11-01T06:30:00Z
```

Hai instant cách nhau **một giờ** nhưng trên đồng hồ địa phương cùng hiển thị `01:30`. Nếu chỉ lưu `2026-11-01 01:30:00` cộng với `America/New_York`, cần thêm **chính sách chọn lần đầu/lần sau** (hoặc offset được chọn) mới xác định được instant duy nhất.

### 4.3. Vì sao điều này quan trọng với thiết kế lịch?

- **Sự kiện đã xảy ra:** lưu instant xác định; có thể lưu thêm ID vùng để hiển thị theo bối cảnh người dùng.
- **Cuộc hẹn tương lai:** lưu ngày giờ địa phương người dùng chọn, ID vùng và quy tắc xử lý DST; nếu đã chốt một instant, có thể lưu thêm instant đã được xác định.
- **Lịch lặp “09:00 mỗi thứ Hai”:** giữ **09:00 + lịch + ID vùng**. Nếu chỉ cộng 7 × 24 giờ vào một instant cho mọi tuần, giờ hiển thị địa phương có thể bị lệch khi qua DST.

Chính sách timezone có thể thay đổi do quyết định của chính phủ. Vì vậy, ứng dụng lên lịch tương lai cần có cách kiểm soát/cập nhật **cơ sở dữ liệu múi giờ (tzdb)** và xác định có tính lại instant của các sự kiện tương lai khi quy tắc đổi hay không.

## 5. Các kiểu dữ liệu SQL cho ngày và giờ

Trong hệ quản trị quan hệ, những tên kiểu phổ biến gồm:

| Kiểu hoặc nhóm kiểu | Ý nghĩa dự kiến | Ví dụ nên lưu | Lưu ý |
| --- | --- | --- | --- |
| `DATE` | Ngày lịch, không có phần giờ. | Ngày sinh, ngày nghỉ lễ. | Không tự gắn giờ `00:00 UTC`. |
| `TIME` | Giờ trong ngày, thường không mang ngày. | Giờ mở cửa `09:00`. | Không đủ để xác định instant hoặc số giây đã trôi qua. |
| `TIMESTAMP` / `DATETIME` không có múi giờ | Cặp ngày và giờ địa phương, không đủ thông tin vùng. | `2026-01-15 10:00:00` trong lịch đặt chỗ. | Có thể bị hiểu sai nếu ứng dụng tự đoán zone. |
| Timestamp có múi giờ / biểu diễn instant | Một thời điểm có thể quy đổi giữa UTC và giờ địa phương. | Thời điểm thanh toán, `created_at`. | Ngữ nghĩa và cách lưu phụ thuộc DBMS; tên kiểu không bảo đảm lưu ID vùng. |
| `INTERVAL` / biểu diễn khoảng thời gian | Chênh lệch hoặc lượng thời gian cần áp dụng. | `30 minutes`, `1 month`. | “Một tháng” không có độ dài giây cố định. |

**Đặc biệt với PostgreSQL:**

- `TIMESTAMP WITHOUT TIME ZONE` (thường viết ngắn là `TIMESTAMP`) lưu **ngày giờ không gắn vùng**.
- `TIMESTAMP WITH TIME ZONE` (viết tắt `TIMESTAMPTZ`) lưu thời điểm tuyệt đối có thể hiển thị theo múi giờ **của phiên kết nối**; nó **không lưu nguyên ID vùng nhập vào**.
- `DATE` và `TIME WITHOUT TIME ZONE` phù hợp với dữ liệu lịch/đồng hồ không cần instant.
- `INTERVAL` biểu diễn khoảng thời gian có thể gồm tháng, ngày, đơn vị nhỏ hơn; khi cộng vào timestamp phải chú ý quy tắc lịch và DST.

Không nên đọc tên `TIMESTAMP WITH TIME ZONE` rồi kết luận rằng PostgreSQL sẽ nhớ `America/New_York` của sự kiện. Nếu nghiệp vụ cần biết **người dùng đã chọn vùng nào**, hãy lưu ID vùng đó trong **cột riêng**.

## 6. Ví dụ thiết kế lược đồ: chọn đúng kiểu theo ý nghĩa nghiệp vụ

Một ứng dụng đặt lịch có thể cần quản lý cả thời điểm sự kiện lẫn quy tắc giờ mở cửa.

### 6.1. Sự kiện một lần với thời điểm đã xác định

Ví dụ PostgreSQL:

```sql
CREATE TABLE appointments (
    appointment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    starts_at      TIMESTAMPTZ NOT NULL,
    ends_at        TIMESTAMPTZ NOT NULL,
    display_zone   TEXT NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_appointment_time CHECK (ends_at > starts_at)
);
```

Giải thích:

- `starts_at`, `ends_at` là **hai instant**, vì cần sắp thứ tự, gửi nhắc hẹn và so sánh thời gian thực tế.
- `display_zone` lưu ID IANA như `Asia/Ho_Chi_Minh` để hiển thị lại theo vùng mà nghiệp vụ mong muốn. Kiểu `TEXT NOT NULL` **không tự kiểm tra** tên vùng hợp lệ; ứng dụng hoặc lớp kiểm tra dữ liệu phải xác minh ID vùng.
- `created_at` là instant ghi nhận thời gian tạo bản ghi.
- `CHECK (ends_at > starts_at)` ngăn thời điểm kết thúc không sau thời điểm bắt đầu; nó không kiểm tra lịch trống của nhân viên hay việc trùng lịch giữa các bản ghi.

Lệnh tạo một cuộc hẹn minh họa:

```sql
INSERT INTO appointments (starts_at, ends_at, display_zone)
VALUES (
    TIMESTAMPTZ '2026-01-15 10:00:00+07:00',
    TIMESTAMPTZ '2026-01-15 11:00:00+07:00',
    'Asia/Ho_Chi_Minh'
);
```

Ngày 15/01/2026 lúc `10:00 +07:00` là `03:00Z`. Trong PostgreSQL, truy vấn kết quả qua một phiên đặt múi giờ khác có thể hiển thị đồng hồ khác, nhưng `starts_at` vẫn chỉ cùng một instant.

### 6.2. Quy tắc giờ mở cửa lặp hằng tuần

```sql
CREATE TABLE weekly_opening_hours (
    location_id BIGINT NOT NULL,
    iso_weekday SMALLINT NOT NULL CHECK (iso_weekday BETWEEN 1 AND 7),
    opens_at    TIME NOT NULL,
    closes_at   TIME NOT NULL,
    zone_id     TEXT NOT NULL,
    PRIMARY KEY (location_id, iso_weekday, opens_at)
);
```

Quy ước ví dụ: `iso_weekday = 1` là thứ Hai, `7` là Chủ nhật. Mỗi hàng là một quy tắc của **giờ địa phương** và **vùng**, chưa phải thời điểm UTC cụ thể. Nếu một cửa hàng mở qua nửa đêm, cần mô hình hóa thêm **ngày kết thúc** hoặc quy tắc ca qua ngày; không thể mặc định `closes_at > opens_at` trong mọi trường hợp.

### 6.3. Sinh nhật nên lưu gì?

Một ngày sinh như `1999-12-31` nên lưu bằng **`DATE`** nếu chỉ cần ngày lịch. Nếu tùy tiện lưu `1999-12-31T00:00:00Z` rồi hiển thị ở vùng có offset âm, người dùng có thể thấy **ngày 30/12** dù ngày sinh khai báo là 31/12.

**Nguyên tắc chọn kiểu:** Quyết định dữ liệu đại diện **một ngày lịch**, **quy tắc đồng hồ** hay **một instant**, sau đó mới chọn tên kiểu của DBMS.

## 7. Chuyển đổi thời gian trong PostgreSQL

PostgreSQL cung cấp toán tử `AT TIME ZONE`. Ý nghĩa của toán tử phụ thuộc **kiểu giá trị ở phía trái**:

1. `TIMESTAMP WITHOUT TIME ZONE AT TIME ZONE zone`: **diễn giải** ngày giờ địa phương theo vùng để tạo `TIMESTAMPTZ`.
2. `TIMESTAMPTZ AT TIME ZONE zone`: **hiển thị** instant theo đồng hồ vùng đó, trả về `TIMESTAMP WITHOUT TIME ZONE`.

Ví dụ:

```sql
-- 10:00 tại Hà Nội -> instant tương ứng.
SELECT TIMESTAMP '2026-01-15 10:00:00'
       AT TIME ZONE 'Asia/Ho_Chi_Minh' AS starts_at;

-- Cùng instant đó, hiển thị theo đồng hồ Hà Nội.
SELECT TIMESTAMPTZ '2026-01-15 03:00:00+00'
       AT TIME ZONE 'Asia/Ho_Chi_Minh' AS local_time;
-- Giá trị local_time: 2026-01-15 10:00:00 (không kèm vùng).
```

Hai chuỗi có offset khác nhau có thể được kiểm tra là cùng thời điểm:

```sql
SELECT
    TIMESTAMPTZ '2026-01-15 10:00:00+07:00'
    = TIMESTAMPTZ '2026-01-15 03:00:00+00:00'
    AS same_instant;
-- true
```

Khi xuất `TIMESTAMPTZ` ra chuỗi, PostgreSQL có thể **hiển thị offset theo cấu hình `TimeZone` của phiên**, dù instant không đổi. Kết quả hiển thị không chứng minh DBMS đã lưu đúng nguyên chuỗi vùng người dùng nhập.

**Lưu ý quan trọng:** Nếu ép chuỗi ngày giờ không vùng sang `TIMESTAMPTZ` mà **không có offset hoặc ID vùng**, PostgreSQL có thể diễn giải theo `TimeZone` hiện tại của phiên. Trong hệ thống có connection pool, phụ thuộc ngầm vào cấu hình phiên dễ gây lỗi. Nên truyền timestamp theo kiểu dữ liệu và offset/zone đã được xác định ở tầng ứng dụng.

## 8. Lọc theo ngày địa phương sao cho đúng và hiệu quả

Giả sử hệ thống ghi `occurred_at` là `TIMESTAMPTZ` và nhà quản lý muốn thống kê **tất cả giao dịch trong ngày 15/12/2026 theo giờ Việt Nam**.

### 8.1. Sai lầm: coi ngày UTC là ngày địa phương

```sql
-- KHÔNG đáp ứng yêu cầu ngày Việt Nam:
-- các mốc UTC này tạo ra ngày UTC, không phải ngày địa phương.
SELECT COUNT(*)
FROM payments
WHERE occurred_at >= TIMESTAMPTZ '2026-12-15 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-12-16 00:00:00+00';
```

Ngày Việt Nam bắt đầu lúc **17:00 UTC của ngày hôm trước** (với UTC+07). Nếu dùng mốc nửa đêm UTC, kết quả có thể bỏ sót giao dịch đầu ngày Việt Nam và tính thêm giao dịch đầu ngày hôm sau.

### 8.2. Đúng: chuyển hai ranh giới ngày địa phương sang instant

Giả sử bảng `payments(payment_id, occurred_at, amount)` đã tồn tại và `occurred_at` là `TIMESTAMPTZ`:

```sql
-- PostgreSQL: khoảng [đầu ngày, đầu ngày kế tiếp) theo giờ Hà Nội.
SELECT COUNT(*) AS payment_count
FROM payments
WHERE occurred_at >= (
    TIMESTAMP '2026-12-15 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND occurred_at < (
    TIMESTAMP '2026-12-16 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
);
```

Hai ranh giới tương ứng với:

```text
Bắt đầu: 2026-12-14T17:00:00Z   (bao gồm)
Kết thúc: 2026-12-15T17:00:00Z   (không bao gồm)
```

Đây là **khoảng nửa mở `[start, end)`**, thường an toàn hơn `BETWEEN` khi lọc thời điểm:

- Giao dịch đúng **00:00 ngày đầu** được tính.
- Giao dịch đúng **00:00 ngày hôm sau** không thuộc ngày trước.
- Không cần viết “23:59:59.999999…” và đoán độ chính xác của kiểu dữ liệu.

**Quan trọng với DST:** Nếu lọc ngày ở New York, vẫn nên tạo **hai mốc nửa đêm địa phương** rồi chuyển sang instant. Ngày đổi DST có thể dài **23 hoặc 25 giờ**, nên **không** mặc định cộng `24 hours` vào instant đầu ngày để lấy đầu ngày hôm sau.

### 8.3. Giữ điều kiện lọc thân thiện với chỉ mục

Ví dụ:

```sql
CREATE INDEX idx_payments_occurred_at ON payments (occurred_at);
```

Khi điều kiện trực tiếp so sánh `occurred_at` với hai ranh giới instant:

```sql
WHERE occurred_at >= :start_instant
  AND occurred_at <  :end_instant
```

DBMS **có cơ hội** sử dụng chỉ mục trên `occurred_at` nếu bộ tối ưu thấy có lợi. Các placeholder `:start_instant`, `:end_instant` là **mã giả ở lớp truy cập dữ liệu**; cú pháp binding cụ thể phụ thuộc driver.

Ngược lại, áp dụng hàm lên **từng hàng**:

```sql
-- Đúng về ý nghĩa ngày địa phương nếu biểu thức và vùng được hiểu đúng,
-- nhưng có thể khó tận dụng chỉ mục thông thường trên occurred_at.
WHERE (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
      = DATE '2026-12-15'
```

có thể buộc DBMS xử lý biểu thức trên rất nhiều giá trị và không dùng trực tiếp chỉ mục `occurred_at`. Một số DBMS hỗ trợ expression index hoặc tối ưu hóa đặc biệt, vì vậy phải xem kế hoạch thực thi thay vì kết luận mọi trường hợp đều quét toàn bảng.

### 8.4. Nhóm báo cáo theo ngày địa phương

```sql
SELECT (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
           AS local_business_date,
       COUNT(*) AS payments_count,
       SUM(amount) AS total_amount
FROM payments
GROUP BY local_business_date
ORDER BY local_business_date;
```

Truy vấn này phân nhóm theo ngày **trên đồng hồ Việt Nam**, không phải ngày UTC. Nếu báo cáo có nhiều khu vực, cần xác định múi giờ của **từng khu vực hoặc từng cửa hàng** và tránh âm thầm nhóm tất cả theo timezone của máy chủ.

## 9. Khoảng thời gian tuyệt đối và phép toán lịch là hai vấn đề khác nhau

Ngôn ngữ thường ngày “sau một ngày” có thể có hai nghĩa:

- **Sau đúng 24 giờ đã trôi qua:** một **duration** cố định (86.400 giây trong cách tính thời gian ứng dụng thông thường, chưa xét chính sách hệ đặc biệt về leap second).
- **Cùng giờ đồng hồ của ngày lịch kế tiếp:** một **calendar period** theo múi giờ đã chọn. Qua DST, khoảng thời gian trôi qua có thể là 23 hoặc 25 giờ.

Ví dụ một buổi học diễn ra lúc **09:00 mỗi ngày tại New York**: giữ nguyên `09:00` địa phương khi đến ngày đổi DST nghĩa là instant UTC **có thể lệch một giờ** so với hôm trước. Cộng đơn thuần `24 hours` vào instant lần trước có thể làm giờ học địa phương thành 10:00 hoặc 08:00 trong giai đoạn chuyển DST.

Tương tự:

- **“Sau 30 phút”** thường là duration tính từ một instant.
- **“Sau 1 tháng”** là phép lịch: tháng có 28, 29, 30 hoặc 31 ngày; cần quy tắc cho ngày 31 khi tháng đích ngắn hơn.
- **“Kết thúc ngày 31/12”** cần định nghĩa vùng và xem người dùng kỳ vọng đến đầu ngày 01/01 năm sau hay một thời điểm khác.
- **“Đến hạn trong 7 ngày làm việc”** cần lịch làm việc và ngày nghỉ; phép cộng `7 × 24 giờ` không đáp ứng yêu cầu.

Trong PostgreSQL, phép cộng `INTERVAL '1 day'` và `INTERVAL '24 hours'` với `TIMESTAMPTZ` **có thể cho instant khác nhau** quanh DST tùy `TimeZone` của phiên. Cần chọn đơn vị và kiểu phép toán theo **ý nghĩa nghiệp vụ**, không chọn vì cú pháp ngắn.

## 10. Sự khác nhau giữa các DBMS về kiểu ngày giờ

Tên kiểu giống nhau chưa bảo đảm ngữ nghĩa giống nhau. Bảng sau là định hướng để **đọc tài liệu theo sản phẩm và phiên bản**:

| DBMS | Kiểu hoặc cơ chế thường gặp | Điểm cần lưu ý |
| --- | --- | --- |
| **PostgreSQL** | `DATE`, `TIME`, `TIMESTAMP`, `TIMESTAMPTZ`, `INTERVAL`; `AT TIME ZONE`. | `TIMESTAMPTZ` thể hiện instant; xuất theo timezone của phiên, không giữ ID vùng nhập. |
| **MySQL** | `DATE`, `TIME`, `DATETIME`, `TIMESTAMP`; `CONVERT_TZ`. | `TIMESTAMP` thường được quy đổi giữa timezone phiên và UTC khi lưu/đọc; `DATETIME` lưu ngày giờ như đã cho, không tự quy đổi như `TIMESTAMP`. Kiểu, phạm vi giá trị và dữ liệu timezone cần xét theo phiên bản/cấu hình. |
| **SQL Server** | `date`, `time`, `datetime2`, `datetimeoffset`; `AT TIME ZONE`. | `datetimeoffset` lưu ngày giờ và **offset**, không tự giữ ID vùng IANA. Cơ chế timezone trong `AT TIME ZONE` theo tên vùng mà môi trường hỗ trợ. |
| **Oracle Database** | `DATE`, `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, `TIMESTAMP WITH LOCAL TIME ZONE`. | `DATE` của Oracle có cả thành phần giờ/phút/giây; hai kiểu timestamp có timezone có cách lưu/hiển thị khác nhau. |
| **SQLite** | Thường dùng `TEXT`, `REAL` hoặc `INTEGER` để biểu diễn thời gian; có các hàm date/time. | Không có một kiểu cột native tương đương hoàn toàn `TIMESTAMPTZ` của PostgreSQL; ứng dụng cần quy ước rõ dạng lưu, định dạng và phép chuyển đổi. |

Một số lưu ý khi di chuyển ứng dụng giữa DBMS:

1. **Không dịch kiểu chỉ theo tên.** Ví dụ `DATE` của Oracle không đồng nghĩa tuyệt đối với `DATE` của PostgreSQL.
2. **Kiểm tra độ chính xác và phạm vi.** Số chữ số phần giây, mốc giới hạn và cách làm tròn có thể khác.
3. **Kiểm tra timezone của session.** Driver, connection pool và máy chủ có thể chọn mặc định khác nhau.
4. **Kiểm tra khả năng xử lý vùng theo tên.** Hỗ trợ bảng timezone hoặc quy tắc DST có thể phụ thuộc dữ liệu hệ điều hành/DBMS.
5. **Kiểm thử cả thời điểm biên**: nửa đêm, cuối tháng, năm nhuận, thời điểm DST và chuyển ngày theo vùng.

ORM và driver có thể ánh xạ `TIMESTAMP` sang đối tượng thời gian của ngôn ngữ lập trình theo cách khác nhau. Chẳng hạn **`Date` trong JavaScript** mang ngữ nghĩa một thời điểm, trong khi một “ngày sinh” chỉ nên là ngày lịch; việc tự động biến `DATE` thành instant có thể gây lỗi dịch ngày.

## 11. Định dạng ngày giờ trong API và ứng dụng

Định dạng giúp giảm mơ hồ khi trao đổi dữ liệu giữa frontend, backend và DBMS.

### 11.1. Các chuỗi dễ hiểu và khó hiểu

```text
2026-01-15                     # Ngày lịch, không có thời gian.
2026-01-15T10:00:00+07:00     # Ngày giờ + offset: xác định instant.
2026-01-15T03:00:00Z          # Cùng instant ở UTC.
2026-01-15T10:00:00           # Ngày giờ không kèm vùng: chưa đủ để biết instant.
15/01/2026 10:00             # Dễ hiểu với người Việt, nhưng không phù hợp
                             # làm định dạng trao đổi dữ liệu mặc định.
```

Với timestamp đại diện instant, API thường dùng chuỗi theo **RFC 3339/ISO 8601**, có **`Z` hoặc offset cụ thể**. Với dữ liệu chỉ ngày, dùng `YYYY-MM-DD` và diễn giải là **calendar date**, không tự thêm múi giờ.

Nếu nhận lịch hẹn tương lai từ người dùng, một payload có thể tách rõ:

```json
{
  "localDateTime": "2026-01-15T10:00:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

Backend kiểm tra ID vùng và quy tắc DST, chuyển thành instant, đồng thời lưu thông tin cần thiết để tái hiện ý định ban đầu. Khi cần truyền một sự kiện đã được xác định:

```json
{
  "startsAt": "2026-01-15T03:00:00Z",
  "displayZone": "Asia/Ho_Chi_Minh"
}
```

Hai payload giải quyết **hai bước khác nhau**: từ ý định theo đồng hồ địa phương sang instant, rồi trao đổi instant đã xác định.

### 11.2. Unix timestamp: giây hay mili giây?

Unix timestamp biểu diễn số giây trôi qua từ mốc **1970-01-01T00:00:00Z** theo quy ước POSIX/Unix time. Các API cũng dùng **mili giây**. Hai giá trị khác đơn vị sẽ lệch nhau **1.000 lần** nếu diễn giải nhầm.

- Giây và mili giây cần được chỉ rõ trong tên trường hoặc tài liệu API, ví dụ `createdAtEpochSeconds` và `createdAtEpochMillis`.
- Unix timestamp không mang theo tên vùng hay quy tắc lịch địa phương.
- Nếu cần phân giải microsecond/nanosecond, phải biết hệ lưu trữ và driver có giữ đủ độ chính xác không.
- Không nên suy ra đơn vị chỉ bằng độ dài chuỗi số; tài liệu hợp đồng dữ liệu phải xác định rõ đơn vị.

## 12. “Bây giờ” được lấy từ đâu, và mốc thời gian nào đáng tin?

Một ứng dụng có thể có nhiều nguồn đồng hồ: trình duyệt người dùng, backend, DBMS, máy xử lý hàng đợi, worker hoặc nền tảng phân tích.

**Trong PostgreSQL:**

- `CURRENT_TIMESTAMP` và `now()` thường trả thời gian tại **đầu giao dịch hiện tại**, nên nhiều lời gọi trong cùng giao dịch có thể nhận **cùng giá trị**.
- `statement_timestamp()` lấy thời gian bắt đầu câu lệnh hiện tại.
- `clock_timestamp()` cho thời gian đồng hồ thực tại lúc gọi; giá trị có thể thay đổi trong cùng câu lệnh.

Ví dụ:

```sql
SELECT CURRENT_TIMESTAMP AS transaction_time,
       statement_timestamp() AS statement_time,
       clock_timestamp() AS wall_clock_time;
```

Chọn nguồn thời gian theo yêu cầu:

- **`created_at` theo giao dịch:** dùng mặc định DBMS trong những bảng yêu cầu audit đơn giản, biết rõ ý nghĩa đồng hồ của DBMS.
- **Thời điểm người dùng thực hiện thao tác trên thiết bị:** có thể ghi nhận từ client như **dữ liệu bổ sung**, nhưng không nên mặc định tin tuyệt đối vì đồng hồ máy người dùng có thể sai.
- **Hạn phiên hoặc bảo vệ truy cập:** cần sử dụng nguồn thời gian đáng tin cậy và tính nhất quán phù hợp giữa các thành phần.
- **Độ trễ xử lý:** dùng phép đo thời gian trôi qua có tính đơn điệu (*monotonic clock*) trong chương trình khi có thể, thay vì chỉ lấy hiệu hai đồng hồ lịch có thể bị điều chỉnh.

Một giá trị `created_at` chính xác ở mức microsecond cũng không tự tạo ra **thứ tự tổng thể chính xác của mọi sự kiện** khi có nhiều máy, xử lý đồng thời và độ trễ truyền dữ liệu. Khi cần thứ tự giao dịch/sự kiện, có thể phải kết hợp ID, sequence, vị trí log hoặc các cơ chế sắp thứ tự khác.

## 13. Ngày giờ trong pipeline và kho dữ liệu phân tích

Với OLTP, bảng đơn hàng cần biết “đơn được tạo lúc nào”. Với OLAP, báo cáo thường cần cả **thời điểm nghiệp vụ**, **thời điểm hệ nhận dữ liệu**, **thời điểm nạp thành công** và **ngày kinh doanh địa phương**.

| Trường dữ liệu | Ý nghĩa | Ví dụ áp dụng |
| --- | --- | --- |
| `event_at` | Khi sự kiện xảy ra theo nghiệp vụ, là một instant nếu đã xác định. | Khách bấm thanh toán lúc 23:59 địa phương. |
| `received_at` | Khi backend hoặc dịch vụ tiếp nhận sự kiện. | Điện thoại mất mạng gửi dữ liệu sau 20 phút. |
| `ingested_at` | Khi pipeline ghi sự kiện vào kho dữ liệu. | Batch nạp bản ghi lúc 00:30 ngày hôm sau. |
| `business_date` | Ngày lịch áp dụng cho tính toán nghiệp vụ theo **quy tắc vùng**. | Giao dịch lúc 00:05 có thể thuộc ngày khác nếu xét UTC. |
| `source_time_zone` | Vùng được dùng để diễn giải ngày giờ của nguồn nếu cần. | `Asia/Ho_Chi_Minh`, `Europe/London`. |

Ví dụ đơn hàng phát sinh ở Hà Nội lúc **23:50 ngày 15/12/2026**:

```text
event_at UTC:               2026-12-15T16:50:00Z
business_date ở Việt Nam:   2026-12-15
ingested_at (ví dụ):        2026-12-15T17:10:00Z
Ngày UTC của ingested_at:   2026-12-15
Ngày Việt Nam khi ingest:   2026-12-16
```

Nếu hệ thống tính báo cáo theo **ngày nạp** thay vì **ngày xảy ra**, giao dịch trên có thể bị ghi nhầm sang **16/12** theo giờ Việt Nam. Cần thống nhất tiêu chí cho báo cáo và xử lý **sự kiện đến trễ, dữ liệu sửa lại, sự kiện trùng**.

Một số hệ thống cần “business day” khác ngày lịch, ví dụ ca bán hàng bắt đầu lúc 06:00 và kết thúc 05:59 ngày hôm sau. Khi đó, `business_date` cần được xác định theo **quy tắc riêng của nghiệp vụ**, không nhất thiết là ép timestamp về `DATE`.

Đối với kho dữ liệu, đôi khi lưu cả khóa `date_key` cho bảng chiều ngày và instant sự kiện. Hai giá trị hỗ trợ **hai câu hỏi khác nhau**, không nên coi một giá trị là bản sao hoàn toàn của giá trị kia.

## 14. Những lỗi thiết kế thường gặp

| Cách làm dễ sai | Vì sao gây lỗi | Cách tiếp cận phù hợp |
| --- | --- | --- |
| Lưu ngày sinh bằng timestamp UTC nửa đêm. | Khi hiển thị ở múi giờ âm có thể chuyển về ngày hôm trước. | Dùng `DATE` cho ngày sinh. |
| Lưu cuộc hẹn bằng chuỗi `2026-11-01 01:30` không có vùng. | Không xác định được instant; ở New York thời điểm này lặp hai lần. | Lưu local date-time + IANA zone và cách giải quyết ambiguity; lưu instant sau khi quyết định. |
| Gắn cố định `-05:00` cho New York cả năm. | Mùa hè có thể dùng `-04:00`. | Sử dụng ID vùng và tzdb khi cần quy tắc địa phương. |
| Dùng `timestamp` không múi giờ cho mọi sự kiện. | Mỗi dịch vụ/phiên có thể diễn giải khác nhau. | Dùng kiểu đại diện instant khi ghi sự kiện thực tế; ghi rõ chính sách chuyển đổi. |
| Dùng `BETWEEN` từ 00:00 đến 23:59:59 để lọc ngày. | Bỏ sót phần giây cuối ngày hoặc phụ thuộc độ chính xác DBMS. | Dùng khoảng `[start, next_start)`. |
| Cộng `24 hours` để ra ngày kế tiếp theo vùng. | Ngày đổi DST có thể dài 23 hoặc 25 giờ. | Cộng **một ngày lịch ở múi giờ nghiệp vụ**, rồi chuyển mốc đầu ngày thành instant. |
| Nhóm doanh thu theo ngày UTC khi yêu cầu ngày địa phương. | Những giao dịch gần nửa đêm bị phân vào ngày khác. | Quy định timezone báo cáo; chuyển trước khi xác định ngày nhóm. |
| Tạo chỉ mục trên timestamp nhưng lọc bằng hàm đặt lên cột. | Có thể không tận dụng được chỉ mục đơn giản. | Tính ranh giới từ phía tham số và so sánh trực tiếp cột timestamp. |
| Lưu toàn bộ timestamp dưới chuỗi tự định dạng. | Dễ mất khả năng kiểm tra kiểu, so sánh, truy vấn và kiểm soát precision. | Dùng kiểu ngày giờ của DBMS phù hợp; chuẩn hóa định dạng ở API. |
| Tin đồng hồ thiết bị người dùng là mốc audit duy nhất. | Đồng hồ có thể sai, đổi vùng hoặc bị chỉnh. | Lưu thời gian nhận/xử lý ở nguồn đáng tin cậy, và giữ thời gian client như ngữ cảnh bổ sung. |
| Lưu ID vùng trong cột `TIMESTAMPTZ` và giả định DBMS giữ nguyên ID đó. | Nhiều hệ chỉ lưu instant hoặc offset, không giữ tên vùng. | Lưu thêm cột `time_zone_id` nếu cần vùng gốc. |
| Nghĩ hai timestamp khác chuỗi là hai sự kiện khác thời điểm. | `10:00+07:00` và `03:00Z` là cùng instant. | So sánh theo kiểu timestamp/instant sau chuyển đổi đúng. |

## 15. Quy trình thiết kế dữ liệu thời gian

Khi cần thêm một trường ngày giờ, hãy trả lời lần lượt:

1. **Trường này mô tả gì?** Một ngày lịch, giờ hằng ngày, ngày giờ của địa điểm, instant hay khoảng thời gian?
2. **Có phải hiển thị ở nhiều múi giờ không?** Nếu có, xác định instant trước khi chuyển đổi hiển thị.
3. **Có cần nhớ vùng gốc không?** Nếu người dùng chọn `Europe/London` cho lịch tương lai, lưu ID vùng bên cạnh các giá trị cần thiết.
4. **Có thể gặp giờ không tồn tại hoặc giờ lặp?** Xác định chính sách với DST ở tầng nghiệp vụ.
5. **Thời gian nhập từ nguồn nào?** Trình duyệt, backend, DBMS, thiết bị ngoại tuyến hay hệ thứ ba?
6. **Độ chính xác cần đến đâu?** Phút, giây, milli/micro/nanosecond; xác nhận DBMS và driver hỗ trợ.
7. **Các truy vấn chủ yếu là gì?** Lọc khoảng instant, nhóm theo ngày địa phương, tìm cuộc hẹn sắp tới hay tính thời hạn?
8. **Timezone báo cáo là gì?** Theo người xem, địa điểm bán, múi giờ của công ty hay ngày kinh doanh riêng?
9. **Nếu dùng nhiều DBMS hoặc dịch vụ thì sao?** Kiểm thử ánh xạ kiểu, timezone phiên, định dạng API và hành vi phần giây.
10. **Đã thử ngày biên chưa?** Nửa đêm, cuối tháng, ngày 29/02, chuyển DST, thời gian client và server khác nhau.

Một yêu cầu rõ ràng có thể được viết:

> “`paid_at` là instant thời điểm thanh toán được xác nhận; lưu bằng `TIMESTAMPTZ` trong PostgreSQL và xuất qua API dưới dạng RFC 3339 có offset. Doanh thu mỗi ngày tính theo `Asia/Ho_Chi_Minh` từ 00:00 địa phương đến trước 00:00 ngày kế tiếp.”

Mô tả như vậy cho phép thiết kế **kiểu dữ liệu**, **hợp đồng API** và **truy vấn báo cáo** thống nhất.

## 16. Tự luyện tập

**Câu 1.** Ngày sinh `2001-05-10` của khách hàng nên lưu bằng `DATE` hay `TIMESTAMPTZ`?

**Gợi ý:** `DATE` vì dữ liệu biểu thị **ngày lịch**, không phải một instant.

**Câu 2.** Hai chuỗi `2026-01-15T10:00:00+07:00` và `2026-01-15T03:00:00Z` có cùng thời điểm không?

**Gợi ý:** **Có.** `10:00` ở UTC+07 tương ứng `03:00 UTC`.

**Câu 3.** Ứng dụng lưu `2026-11-01 01:30` tại `America/New_York`. Đã đủ để gửi lời nhắc vào một instant duy nhất chưa?

**Gợi ý:** **Chưa.** Vào ngày đó, `01:30` xuất hiện hai lần; cần chính sách chọn offset/lần tương ứng rồi xác định instant.

**Câu 4.** Một cửa hàng mở 09:00 mỗi ngày tại London. Có nên lưu một instant UTC duy nhất rồi cộng 24 giờ mãi mãi?

**Gợi ý:** **Không.** Đây là lịch theo giờ địa phương. Qua DST, instant UTC của 09:00 địa phương có thể dịch chuyển.

**Câu 5.** Vì sao lọc ngày bằng `BETWEEN '00:00' AND '23:59:59'` có nguy cơ thiếu dữ liệu?

**Gợi ý:** Các giao dịch trong phần giây sau `23:59:59` không được tính, tùy độ chính xác lưu trữ. Nên dùng `>= đầu ngày` và `< đầu ngày kế tiếp`.

**Câu 6.** Một khoản thanh toán ở Hà Nội diễn ra lúc 00:30 ngày 16/12 nhưng là 17:30 ngày 15/12 theo UTC. Báo cáo “doanh thu ngày 16/12 tại Việt Nam” có tính giao dịch này không?

**Gợi ý:** **Có**, nếu báo cáo dùng ngày địa phương `Asia/Ho_Chi_Minh` và giao dịch đáp ứng các điều kiện ghi nhận. Nhóm theo ngày UTC sẽ xếp sai ngày.

**Câu 7.** Cột `TIMESTAMPTZ` của PostgreSQL có tự nhớ người dùng nhập `Europe/Paris` hay `Asia/Ho_Chi_Minh` không?

**Gợi ý:** **Không.** PostgreSQL biểu diễn instant; nếu phải giữ ID vùng gốc, cần lưu cột riêng.

**Câu 8.** “Sau một tháng” và “sau 30 ngày” có luôn bằng nhau không?

**Gợi ý:** **Không.** Độ dài tháng lịch khác nhau, và phép tính theo giờ địa phương còn có thể bị DST ảnh hưởng.

---

**Ghi nhớ:** **Ngày lịch** dùng cho sự kiện trên lịch; **giờ trong ngày** dùng cho quy tắc đồng hồ; **ngày giờ địa phương + ID múi giờ** dùng để diễn tả ý định theo địa phương; **instant** dùng để so sánh và sắp thứ tự các sự kiện đã được xác định trên trục thời gian. **Offset không thay thế được múi giờ theo vùng**, và **không phải mọi ngày địa phương đều dài 24 giờ**. Chọn đúng ý nghĩa ngay từ lược đồ sẽ giúp truy vấn SQL, API, lịch hẹn và báo cáo dữ liệu nhất quán hơn.
