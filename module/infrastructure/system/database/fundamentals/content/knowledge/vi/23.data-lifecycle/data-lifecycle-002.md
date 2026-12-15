# Thời điểm tạo, cập nhật và hiệu lực nghiệp vụ của dữ liệu

> **Chương:** Vòng đời dữ liệu  
> **Module:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục, kết nối và vận hành kho dữ liệu.  
> **Hệ quản trị minh họa:** PostgreSQL.

Một bản ghi có thể được tạo hôm nay nhưng mô tả sự kiện đã xảy ra từ tuần trước; một thay đổi được nhập vào hệ thống hôm nay nhưng chỉ có hiệu lực từ tháng sau; một thông tin đúng ở thời điểm trước có thể được sửa lại sau khi phát hiện sai sót. Nếu chỉ lưu một cột `created_at` hoặc ghi đè dữ liệu cũ bằng giá trị mới, hệ thống rất khó trả lời: “Giá trị nào có hiệu lực vào ngày 1/6?”, “Khi nào tổ chức biết về thay đổi này?”, “Ai đã sửa bản ghi?” và “Bản ghi cũ bị thay thế từ thời điểm nào?”.

Quản lý vòng đời dữ liệu cần phân biệt **thời điểm ghi nhận trong hệ thống** với **thời điểm dữ liệu có hiệu lực trong nghiệp vụ**. Cùng với trạng thái, lịch sử thay đổi, thời hạn lưu giữ và quy trình lưu trữ/xóa, các khái niệm này giúp dữ liệu có thể được giải thích, kiểm toán và truy vấn đúng theo thời gian.

Bài học sử dụng PostgreSQL để trình bày cách mô hình hóa thời gian, quản lý trạng thái, lưu lịch sử, xử lý thay đổi có hiệu lực trong quá khứ/tương lai và thực hành truy vấn dữ liệu tại một thời điểm cụ thể.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt thời điểm sự kiện, thời điểm hệ thống ghi nhận và thời gian hiệu lực nghiệp vụ.
2. Giải thích vì sao `created_at` và `updated_at` không thay thế được thời gian hiệu lực.
3. Chọn `date`, `timestamp` hoặc `timestamptz` theo ý nghĩa dữ liệu.
4. Thiết kế khoảng hiệu lực có điểm bắt đầu/kết thúc rõ ràng.
5. Phân biệt trạng thái vòng đời với khoảng thời gian dữ liệu có hiệu lực.
6. Mô hình hóa thay đổi có hiệu lực trong tương lai hoặc được ghi nhận trễ.
7. Lưu lịch sử thay đổi thay vì chỉ ghi đè giá trị cũ.
8. Giải thích mô hình temporal hai chiều (valid time và transaction/recorded time).
9. Dùng constraint và transaction để tránh các khoảng hiệu lực chồng lấn.
10. Truy vấn giá trị có hiệu lực tại một thời điểm.
11. Quản lý xóa mềm, lưu trữ, thời hạn lưu giữ và xóa vật lý.
12. Theo dõi thời gian tạo/cập nhật bằng PostgreSQL và audit trigger.
13. Xử lý múi giờ, ranh giới ngày và độ chính xác thời gian.
14. Xây dựng quy trình kiểm tra và vận hành vòng đời dữ liệu.

## 2. Vì sao một bản ghi cần nhiều khái niệm thời gian?

Giả sử hợp đồng của khách hàng quy định mức phí mới có hiệu lực từ ngày 1/7. Nhân viên nhập thông tin vào database ngày 20/6. Đến ngày 5/7, tổ chức phát hiện ngày hiệu lực đúng ra phải là 15/6 và sửa lại.

Có ít nhất ba mốc khác nhau:

| Mốc thời gian | Giá trị trong ví dụ | Ý nghĩa |
|---|---|---|
| Thời điểm sự kiện/nguồn phát sinh | 15/6 hoặc 1/7 tùy nội dung hợp đồng | Khi điều kiện nghiệp vụ xảy ra hoặc bắt đầu áp dụng |
| Thời điểm ghi nhận | 20/6 | Khi hệ thống nhận và lưu thông tin |
| Thời điểm sửa/biết lại | 5/7 | Khi hệ thống ghi nhận thông tin đã được hiệu chỉnh |

Nếu chỉ có `updated_at = 5/7`, không thể biết mức phí đã có hiệu lực từ ngày nào. Nếu chỉ có `effective_from`, không thể biết hệ thống đã nhận thông tin đó khi nào.

### 2.1. Event time — thời điểm sự kiện

**Event time** là thời điểm sự kiện xảy ra theo nguồn nghiệp vụ: đơn hàng được đặt, thanh toán được xác nhận, thiết bị ghi nhận nhiệt độ, nhân viên ký hợp đồng hoặc khách hàng đổi địa chỉ.

Thời điểm này có thể đến từ thiết bị, hệ thống bên ngoài hoặc người dùng. Nó có thể được gửi trễ, sai đồng hồ hoặc được điều chỉnh sau đó.

### 2.2. Recorded time — thời điểm ghi nhận

**Recorded time** là lúc database/hệ thống ghi nhận một thông tin. Nó trả lời câu hỏi “hệ thống đã biết điều này từ khi nào?”.

Các cột như `created_at`, `recorded_at`, `ingested_at` hoặc `received_at` thường đại diện cho một loại recorded time. Cần đặt tên theo đúng ý nghĩa:

- `received_at`: thời điểm dịch vụ nhận thông điệp.
- `ingested_at`: thời điểm dữ liệu được nạp vào kho.
- `recorded_at`: thời điểm ghi nhận phiên bản thông tin trong hệ thống.
- `created_at`: thời điểm tạo hàng/bản ghi theo quy ước của ứng dụng.

Không mặc định các cột này có cùng giá trị hoặc cùng ngữ nghĩa.

### 2.3. Valid time — thời gian hiệu lực nghiệp vụ

**Valid time** mô tả khoảng thời gian mà một sự kiện, thuộc tính hoặc quy tắc đúng trong thế giới nghiệp vụ.

Ví dụ:

- Mức phí A có hiệu lực từ ngày 1/1 đến hết ngày 30/6.
- Mức phí B có hiệu lực từ ngày 1/7 trở đi.
- Nhân viên thuộc phòng ban X trong một giai đoạn, sau đó chuyển sang phòng ban Y.
- Địa chỉ giao hàng mới chỉ có hiệu lực từ ngày khách hàng yêu cầu.

Valid time trả lời: “Thông tin này đúng vào thời điểm nghiệp vụ nào?”.

### 2.4. Không đồng nhất các mốc thời gian

Ví dụ một sự kiện thanh toán:

- Thiết bị thanh toán phát sinh sự kiện lúc 10:00.
- API nhận sự kiện lúc 10:00:03.
- Consumer ghi vào database lúc 10:00:05.
- Kế toán xác nhận giao dịch lúc 14:00.

Bốn thời điểm này có thể đều hữu ích, nhưng mỗi thời điểm trả lời một câu hỏi khác nhau. Đừng ghi tất cả vào một cột `created_at`.

## 3. Các cột thời gian phổ biến và cách chọn kiểu dữ liệu

PostgreSQL có các kiểu thời gian thường gặp:

| Kiểu | Ý nghĩa | Ví dụ sử dụng |
|---|---|---|
| `date` | Ngày lịch, không chứa giờ/múi giờ | Ngày sinh, ngày hiệu lực theo lịch |
| `time` | Giờ trong ngày, không có ngày | Giờ mở cửa |
| `timestamp without time zone` | Ngày và giờ không gắn múi giờ | Giờ địa phương theo một quy ước riêng |
| `timestamp with time zone` (`timestamptz`) | Một thời điểm tuyệt đối | Thời điểm tạo, nhận, cập nhật sự kiện |
| `interval` | Khoảng thời lượng | Thời hạn 30 ngày, thời gian chờ |

### 3.1. Dùng timestamptz cho thời điểm tuyệt đối

Với thời điểm sự kiện hoặc thời điểm ghi nhận, thường nên dùng `timestamptz`:

~~~sql
CREATE TABLE payment_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payment_ref TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
~~~

PostgreSQL chuẩn hóa giá trị `timestamptz` thành một thời điểm tuyệt đối và hiển thị theo timezone của session. Kiểu này không lưu nguyên chuỗi tên múi giờ mà người dùng đã nhập. Nếu cần giữ múi giờ/địa điểm nguồn, lưu riêng mã timezone, ví dụ `Asia/Ho_Chi_Minh`.

### 3.2. Dùng date cho ngày nghiệp vụ không có giờ

Nếu hợp đồng quy định “có hiệu lực từ ngày 1/7” và không có ý nghĩa giờ/phút, `date` có thể đúng hơn `timestamptz`.

Không tự chuyển một ngày lịch thành nửa đêm UTC nếu nghiệp vụ chỉ nói ngày. Việc diễn giải “ngày 1/7” có thể phụ thuộc timezone pháp lý hoặc địa phương.

### 3.3. Cẩn trọng với timestamp without time zone

`timestamp without time zone` chỉ lưu các thành phần ngày/giờ, không mang thông tin múi giờ. Nếu ứng dụng ghi `2026-07-01 09:00` ở hai khu vực khác nhau, database không biết hai giá trị có cùng thời điểm hay không.

Chỉ dùng kiểu này khi ngữ nghĩa thật sự là giờ địa phương không gắn một instant, hoặc khi hệ thống có quy ước timezone riêng được mô tả rõ.

### 3.4. Múi giờ trong ứng dụng

Nên:

- Lưu instant bằng `timestamptz`.
- Chuyển đổi sang timezone hiển thị ở tầng ứng dụng hoặc theo session có kiểm soát.
- Dùng tên timezone IANA như `Asia/Ho_Chi_Minh` thay vì tự cộng cố định số giờ.
- Lưu timezone nguồn riêng nếu cần tái hiện lịch địa phương.
- Kiểm tra các thời điểm chuyển đổi giờ mùa hè nếu hệ thống phục vụ khu vực có DST.

## 4. created_at, updated_at và effective_from khác nhau thế nào?

Ba cột này thường bị dùng thay thế lẫn nhau dù ý nghĩa khác nhau:

| Cột | Câu hỏi được trả lời |
|---|---|
| `created_at` | Hàng/bản ghi được tạo trong hệ thống khi nào? |
| `updated_at` | Hàng/bản ghi được sửa lần gần nhất khi nào? |
| `effective_from` | Giá trị/quy tắc bắt đầu có hiệu lực nghiệp vụ khi nào? |
| `effective_to` | Giá trị/quy tắc hết hiệu lực khi nào? |

Ví dụ:

~~~sql
CREATE TABLE customer_addresses (
    address_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    address_text TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    effective_from DATE NOT NULL,
    effective_to DATE,
    CHECK (effective_to IS NULL OR effective_to > effective_from)
);
~~~

Một địa chỉ có thể được nhập ngày 20/6 (`created_at`) nhưng khách hàng yêu cầu bắt đầu dùng ngày 1/7 (`effective_from`). Sau đó địa chỉ được sửa chính tả ngày 25/6 (`updated_at`) mà không làm thay đổi ngày hiệu lực.

### 4.1. DEFAULT timestamp không tự cập nhật khi UPDATE

Khai báo `updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP` chỉ đặt giá trị mặc định khi INSERT. Nó không tự thay đổi khi UPDATE. Muốn tự cập nhật, cần ứng dụng gán cột, trigger hoặc cơ chế tương ứng.

### 4.2. CURRENT_TIMESTAMP, now() và clock_timestamp()

PostgreSQL cung cấp nhiều hàm thời gian có ngữ nghĩa khác nhau:

| Hàm | Giá trị |
|---|---|
| `CURRENT_TIMESTAMP` / `now()` / `transaction_timestamp()` | Thời điểm bắt đầu transaction hiện tại |
| `statement_timestamp()` | Thời điểm bắt đầu statement hiện tại |
| `clock_timestamp()` | Thời gian thực tại lúc hàm được gọi; có thể thay đổi trong cùng statement |

Nếu một transaction mở lâu rồi mới INSERT, `CURRENT_TIMESTAMP` vẫn phản ánh thời điểm bắt đầu transaction. Nếu muốn timestamp gần thời điểm thực thi từng lần gọi, cân nhắc `clock_timestamp()`, nhưng phải xác định đúng yêu cầu audit.

Không có một hàm “thời gian đúng nhất” cho mọi trường hợp. Cần thống nhất cột đang đo transaction time, statement time hay wall-clock time.

## 5. Khoảng hiệu lực: từ thời điểm nào đến thời điểm nào?

Một giá trị có hiệu lực trong một khoảng thời gian thường được mô hình hóa bằng điểm bắt đầu và điểm kết thúc:

- `valid_from`: thời điểm bắt đầu có hiệu lực.
- `valid_to`: thời điểm kết thúc; có thể NULL nếu chưa biết hoặc chưa có thời điểm kết thúc.

Cần xác định rõ quy ước biên. Một quy ước dễ dùng là **khoảng nửa mở** `[from, to)`:

- Bao gồm điểm bắt đầu.
- Không bao gồm điểm kết thúc.
- Khoảng trước kết thúc đúng lúc khoảng sau bắt đầu thì không chồng lấn.

Ví dụ:

| Phiên bản | Khoảng hiệu lực |
|---|---|
| Giá A | `[2026-01-01, 2026-07-01)` |
| Giá B | `[2026-07-01, 2027-01-01)` |
| Giá C | `[2027-01-01, vô hạn)` |

Tại đúng ngày 1/7, giá B có hiệu lực. Không có thời điểm nào vừa thuộc giá A vừa thuộc giá B.

### 5.1. Vì sao khoảng nửa mở hữu ích?

Nếu dùng cả hai đầu mút đều đóng, hai giai đoạn liền nhau có thể cùng chứa thời điểm ranh giới. Với `[from, to)`, việc đóng giai đoạn cũ và mở giai đoạn mới tại cùng thời điểm trở nên rõ ràng.

### 5.2. NULL ở valid_to có nghĩa gì?

NULL thường được dùng để biểu thị “chưa có ngày kết thúc được xác định”. Không nên diễn giải NULL một cách tùy tiện là “đã hết hiệu lực” hoặc “không biết có hiệu lực hay không”.

Nếu nghiệp vụ cần phân biệt vô thời hạn với chưa biết, hãy mô hình hóa riêng, ví dụ trạng thái hoặc cờ rõ nghĩa. Với PostgreSQL range type, cận trên không giới hạn được biểu diễn bằng khoảng mở.

### 5.3. Không dùng trạng thái thay cho khoảng thời gian

Một hàng `status = 'active'` không đủ trả lời nó có hiệu lực vào ngày trong quá khứ hay không. Ngược lại, một khoảng thời gian không nhất thiết cho biết quy trình phê duyệt hiện tại.

Trạng thái quy trình và khoảng hiệu lực là hai chiều khác nhau; có thể cần cả hai.

## 6. Trạng thái vòng đời và chuyển trạng thái

Một đối tượng nghiệp vụ có thể trải qua các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingReview
    PendingReview --> Active: được duyệt
    PendingReview --> Rejected: bị từ chối
    Active --> Superseded: có phiên bản thay thế
    Active --> Expired: hết hạn
    Active --> Suspended: tạm ngưng
    Suspended --> Active: khôi phục
    Superseded --> Archived
    Expired --> Archived
    Rejected --> Archived
    Archived --> [*]
~~~

Tên trạng thái phụ thuộc nghiệp vụ. Ví dụ:

- `draft`: đang soạn.
- `pending_review`: chờ duyệt.
- `active`: đang được áp dụng.
- `suspended`: tạm ngưng.
- `superseded`: đã được phiên bản mới thay thế.
- `expired`: đã hết hạn.
- `archived`: đã lưu trữ.
- `rejected`: bị từ chối.

### 6.1. Trạng thái không tự quyết định hiệu lực

Một bản ghi có thể đã được duyệt (`status = 'approved'`) nhưng ngày hiệu lực nằm trong tương lai. Nó chưa áp dụng ngay hôm nay.

Một bản ghi có thể có `status = 'expired'` nhưng vẫn là thông tin đúng để giải thích giao dịch trong quá khứ.

Do đó, điều kiện “đang có hiệu lực tại thời điểm T” thường cần xét cả trạng thái và khoảng hiệu lực, theo quy tắc nghiệp vụ.

### 6.2. Chuyển trạng thái cần kiểm soát

Không nên cho phép mọi trạng thái chuyển sang mọi trạng thái khác. Ví dụ một hợp đồng đã `rejected` có thể không được chuyển thẳng sang `active`; cần tạo bản mới hoặc có quy trình phê duyệt lại.

Có thể kiểm soát ở tầng ứng dụng, stored procedure, trigger hoặc bảng transition. Constraint `CHECK` phù hợp để giới hạn tập giá trị nhưng không tự mô tả đầy đủ mọi chuyển trạng thái hợp lệ.

## 7. Mô hình dữ liệu có hiệu lực theo thời gian

Giả sử doanh nghiệp lưu mức phí theo khách hàng. Mỗi khách hàng có thể có nhiều phiên bản mức phí, mỗi phiên bản áp dụng trong một khoảng thời gian.

Một mô hình đơn giản:

~~~sql
CREATE TABLE customer_rates (
    rate_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    rate_amount NUMERIC(12, 2) NOT NULL
        CHECK (rate_amount >= 0),
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
~~~

Truy vấn phiên bản có hiệu lực tại một thời điểm:

~~~sql
SELECT rate_id, customer_id, rate_amount
FROM customer_rates
WHERE customer_id = 42
  AND valid_from <= TIMESTAMPTZ '2026-07-01 00:00:00+07'
  AND (valid_to IS NULL
       OR TIMESTAMPTZ '2026-07-01 00:00:00+07' < valid_to);
~~~

Điều kiện dùng `< valid_to` để thực hiện khoảng `[valid_from, valid_to)`.

### 7.1. Dữ liệu lịch sử phải được giữ lại

Khi mức phí thay đổi, không nên ghi đè `rate_amount` trên cùng một hàng nếu cần trả lời truy vấn lịch sử. Thay vào đó:

1. Đóng khoảng hiệu lực của phiên bản cũ.
2. Thêm một hàng cho phiên bản mới.
3. Ghi hai thay đổi trong cùng transaction.

Nhờ đó, có thể truy vấn mức phí tại bất kỳ thời điểm nào còn nằm trong lịch sử lưu trữ.

### 7.2. Truy vấn hiện tại

Có thể truy vấn tại thời điểm hiện tại:

~~~sql
SELECT customer_id, rate_amount, valid_from, valid_to
FROM customer_rates
WHERE customer_id = 42
  AND valid_from <= CURRENT_TIMESTAMP
  AND (valid_to IS NULL OR CURRENT_TIMESTAMP < valid_to);
~~~

Nếu cho phép nhiều phiên bản hiệu lực đồng thời, truy vấn có thể trả nhiều hàng. Nếu nghiệp vụ yêu cầu mỗi khách hàng chỉ có tối đa một mức phí hiệu lực tại một thời điểm, cần constraint bảo vệ, không chỉ dựa vào code ứng dụng.

## 8. Ngăn khoảng hiệu lực chồng lấn

Một lỗi quan trọng là hai phiên bản cùng có hiệu lực trên một khách hàng tại một thời điểm. Có thể phát sinh khi hai request đồng thời cùng thêm mức phí mới hoặc khi sửa ngày hiệu lực không nhất quán.

PostgreSQL hỗ trợ range type và exclusion constraint để bảo vệ quy tắc không chồng lấn.

### 8.1. Dùng tstzrange

Cài extension `btree_gist` nếu cần so sánh equality trên `customer_id` cùng range overlap trong GiST. Extension cần được cài trong đúng database và có thể yêu cầu quyền quản trị:

~~~sql
CREATE EXTENSION IF NOT EXISTS btree_gist;
~~~

Thiết kế bảng:

~~~sql
CREATE TABLE customer_rates_temporal (
    rate_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    rate_amount NUMERIC(12, 2) NOT NULL
        CHECK (rate_amount >= 0),
    valid_during TSTZRANGE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CHECK (NOT isempty(valid_during)),

    EXCLUDE USING GIST (
        customer_id WITH =,
        valid_during WITH &&
    )
);
~~~

Exclusion constraint ngăn hai hàng có cùng `customer_id` nếu khoảng `valid_during` giao nhau. `&&` là toán tử overlap của range.

### 8.2. Thêm hai khoảng liền nhau

~~~sql
INSERT INTO customer_rates_temporal
    (customer_id, rate_amount, valid_during)
VALUES
    (42, 10.00,
     tstzrange(
        TIMESTAMPTZ '2026-01-01 00:00:00+07',
        TIMESTAMPTZ '2026-07-01 00:00:00+07',
        '[)'
     )),
    (42, 12.00,
     tstzrange(
        TIMESTAMPTZ '2026-07-01 00:00:00+07',
        NULL,
        '[)'
     ));
~~~

Hai khoảng không chồng lấn vì khoảng thứ nhất không chứa cận trên 1/7, còn khoảng thứ hai bắt đầu tại 1/7.

### 8.3. Thử thêm một khoảng chồng lấn

~~~sql
INSERT INTO customer_rates_temporal
    (customer_id, rate_amount, valid_during)
VALUES (
    42,
    11.00,
    tstzrange(
        TIMESTAMPTZ '2026-06-15 00:00:00+07',
        TIMESTAMPTZ '2026-08-01 00:00:00+07',
        '[)'
    )
);
~~~

Lệnh này bị từ chối vì khoảng mới chồng lên một hoặc nhiều khoảng hiện có của customer 42.

### 8.4. Vì sao constraint tốt hơn SELECT kiểm tra trước?

Nếu hai transaction cùng chạy `SELECT` để kiểm tra “chưa có khoảng chồng lấn”, cả hai có thể cùng đọc thấy chưa có hàng rồi cùng INSERT. Kiểm tra ở ứng dụng không tự bảo vệ được trước race condition.

Exclusion constraint được database thực thi khi ghi và bảo vệ quy tắc ở mức dữ liệu. Ứng dụng phải bắt lỗi constraint, rollback hoặc xử lý theo transaction mới.

## 9. Cập nhật phiên bản có hiệu lực trong tương lai

Giả sử mức phí hiện tại của customer 42 có khoảng mở từ đầu năm. Doanh nghiệp muốn áp dụng mức phí mới từ 1/7.

Cần đóng khoảng cũ và thêm khoảng mới trong cùng transaction:

~~~sql
BEGIN;

UPDATE customer_rates_temporal
SET valid_during = tstzrange(
    lower(valid_during),
    TIMESTAMPTZ '2026-07-01 00:00:00+07',
    '[)'
)
WHERE customer_id = 42
  AND upper_inf(valid_during);

INSERT INTO customer_rates_temporal
    (customer_id, rate_amount, valid_during)
VALUES (
    42,
    12.00,
    tstzrange(
        TIMESTAMPTZ '2026-07-01 00:00:00+07',
        NULL,
        '[)'
    )
);

COMMIT;
~~~

Nếu UPDATE không tìm thấy hàng hiện hành, ứng dụng cần xác định đó là trạng thái hợp lệ hay lỗi nghiệp vụ trước khi INSERT. Trong code production, kiểm tra số hàng bị tác động và xử lý trường hợp cập nhật lặp.

### 9.1. Vì sao phải cùng transaction?

Nếu đóng khoảng cũ commit trước nhưng chưa thêm khoảng mới, hệ thống tạm thời không có mức phí cho giai đoạn tiếp theo. Nếu thêm phiên bản mới trước mà chưa đóng cũ, constraint có thể báo chồng lấn.

Một transaction giúp hai thao tác thành công hoặc cùng rollback.

### 9.2. Cập nhật đồng thời

Exclusion constraint ngăn hai phiên bản chồng lấn được commit. Nếu hai request cùng thay đổi lịch hiệu lực, một transaction có thể chờ hoặc thất bại do xung đột constraint. Ứng dụng nên bắt lỗi, đọc lại dữ liệu hiện tại và yêu cầu quyết định lại thay vì ghi đè mù.

## 10. Thay đổi có hiệu lực hồi tố và ghi nhận trễ

Một thay đổi có thể được nhập sau ngày bắt đầu hiệu lực. Ví dụ ngày 5/7 kế toán mới nhận được quyết định cho biết mức phí đã thay đổi từ ngày 15/6.

Đây là **backdated change**: recorded time là 5/7, valid time bắt đầu từ 15/6.

Nếu chỉ lưu bảng hiệu lực, hệ thống có thể truy vấn mức phí đúng theo nghiệp vụ tại 20/6, nhưng không biết trước ngày 5/7 hệ thống đã tin rằng mức phí cũ vẫn còn hiệu lực.

Khi cần trả lời cả hai câu hỏi:

- “Theo thông tin hiện biết hôm nay, giá trị nào có hiệu lực ngày 20/6?”
- “Vào ngày 25/6, hệ thống đã ghi nhận giá trị nào là đúng cho ngày 20/6?”

thì cần lưu cả valid time và recorded/transaction time.

### 10.1. Bitemporal data — dữ liệu thời gian hai chiều

Mô hình bitemporal lưu hai khoảng:

| Trục thời gian | Ý nghĩa |
|---|---|
| Valid time | Khoảng thời gian sự thật nghiệp vụ có hiệu lực |
| Transaction/recorded time | Khoảng thời gian phiên bản thông tin được hệ thống xem là phiên bản đã ghi nhận |

Một hàng có thể mang:

- `valid_during`: khoảng hiệu lực nghiệp vụ.
- `recorded_during`: khoảng thời gian phiên bản đó tồn tại trong lịch sử ghi nhận của hệ thống.

Khi sửa thông tin, không xóa dấu vết phiên bản cũ; đóng khoảng recorded time cũ và tạo phiên bản mới.

### 10.2. Bảng bitemporal minh họa

~~~sql
CREATE TABLE customer_rate_history (
    history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    rate_amount NUMERIC(12, 2) NOT NULL
        CHECK (rate_amount >= 0),
    valid_during TSTZRANGE NOT NULL,
    recorded_during TSTZRANGE NOT NULL,
    CHECK (NOT isempty(valid_during)),
    CHECK (NOT isempty(recorded_during))
);
~~~

Ví dụ ban đầu hệ thống ghi nhận mức phí 10 có hiệu lực từ 1/1 trở đi:

~~~sql
INSERT INTO customer_rate_history
    (customer_id, rate_amount, valid_during, recorded_during)
VALUES (
    42,
    10.00,
    tstzrange(
        TIMESTAMPTZ '2026-01-01 00:00:00+07',
        NULL,
        '[)'
    ),
    tstzrange(
        TIMESTAMPTZ '2026-01-01 08:00:00+07',
        NULL,
        '[)'
    )
);
~~~

Ngày 5/7, hệ thống nhận được quyết định điều chỉnh: mức 10 chỉ có hiệu lực đến 15/6; mức 12 có hiệu lực từ 15/6. Ta đóng phiên bản ghi nhận cũ và thêm hai phiên bản mới trong cùng transaction:

~~~sql
BEGIN;

UPDATE customer_rate_history
SET recorded_during = tstzrange(
    lower(recorded_during),
    TIMESTAMPTZ '2026-07-05 09:00:00+07',
    '[)'
)
WHERE customer_id = 42
  AND upper_inf(recorded_during);

INSERT INTO customer_rate_history
    (customer_id, rate_amount, valid_during, recorded_during)
VALUES
(
    42,
    10.00,
    tstzrange(
        TIMESTAMPTZ '2026-01-01 00:00:00+07',
        TIMESTAMPTZ '2026-06-15 00:00:00+07',
        '[)'
    ),
    tstzrange(
        TIMESTAMPTZ '2026-07-05 09:00:00+07',
        NULL,
        '[)'
    )
),
(
    42,
    12.00,
    tstzrange(
        TIMESTAMPTZ '2026-06-15 00:00:00+07',
        NULL,
        '[)'
    ),
    tstzrange(
        TIMESTAMPTZ '2026-07-05 09:00:00+07',
        NULL,
        '[)'
    )
);

COMMIT;
~~~

### 10.3. Truy vấn theo hai trục thời gian

Giá trị hiện biết ngày 10/7, có hiệu lực nghiệp vụ ngày 20/6:

~~~sql
SELECT rate_amount
FROM customer_rate_history
WHERE customer_id = 42
  AND valid_during @> TIMESTAMPTZ '2026-06-20 12:00:00+07'
  AND recorded_during @> TIMESTAMPTZ '2026-07-10 12:00:00+07';
~~~

Kết quả là 12.

Giá trị mà hệ thống đã ghi nhận ngày 25/6 cho thời điểm nghiệp vụ 20/6:

~~~sql
SELECT rate_amount
FROM customer_rate_history
WHERE customer_id = 42
  AND valid_during @> TIMESTAMPTZ '2026-06-20 12:00:00+07'
  AND recorded_during @> TIMESTAMPTZ '2026-06-25 12:00:00+07';
~~~

Kết quả là 10.

Đó là lợi ích quan trọng của mô hình hai chiều: phân biệt “sự thật nghiệp vụ được hiệu chỉnh” với “những gì hệ thống đã biết tại một thời điểm”.

### 10.4. Bitemporal cần quy tắc cập nhật rõ ràng

Bảng minh họa trên chưa tự động ngăn mọi kiểu chồng lấn theo hai chiều. Hệ thống production cần định nghĩa chính xác bất biến:

- Có được phép nhiều phiên bản valid-time chồng lấn trong các recorded-time khác nhau không?
- Trong cùng một recorded-time, mỗi khách hàng có tối đa một giá trị hiệu lực không?
- Việc sửa hồi tố phải chia khoảng cũ thành những đoạn nào?
- Phiên bản cũ có được giữ vô thời hạn theo yêu cầu kiểm toán không?

Sau đó thiết kế exclusion constraint, trigger hoặc quy trình transaction phù hợp. Không áp một constraint “không chồng lấn” đơn giản lên cả lịch sử hai chiều nếu điều đó vô tình cấm các phiên bản lịch sử hợp lệ.

## 11. Lịch sử thay đổi: ghi đè hay lưu phiên bản?

Không phải mọi bảng đều cần mô hình bitemporal. Cần chọn mức lịch sử theo yêu cầu nghiệp vụ.

| Mô hình | Đặc điểm | Khi phù hợp |
|---|---|---|
| Chỉ giữ trạng thái hiện tại | UPDATE ghi đè hàng | Dữ liệu ít cần truy vết lịch sử |
| Audit log | Ghi ai, lúc nào, hành động và giá trị trước/sau | Cần kiểm toán thay đổi |
| Versioned rows | Mỗi phiên bản là một hàng, có valid_from/to | Cần truy vấn trạng thái theo thời gian |
| Bitemporal | Lưu cả valid time và recorded time | Cần truy vấn lịch sử nghiệp vụ và lịch sử hệ thống đã biết |
| Event log/event sourcing | Lưu sự kiện bất biến, dựng trạng thái từ sự kiện | Nghiệp vụ xoay quanh chuỗi sự kiện và cần tái dựng |

### 11.1. Audit log không tự động là valid-time history

Audit log có thể cho biết hàng bị sửa lúc 10:00 và giá trị cũ/mới là gì. Nhưng nếu không lưu ngày hiệu lực nghiệp vụ, không thể suy ra chính xác thay đổi bắt đầu áp dụng từ khi nào.

### 11.2. Event log khác bảng trạng thái hiện tại

Event log ghi nhận sự kiện như `OrderPlaced`, `PaymentCaptured`, `AddressChanged`. Bảng trạng thái hiện tại có thể là kết quả tổng hợp từ các sự kiện.

Không nhất thiết phải dùng event sourcing cho mọi hệ thống. Một bảng trạng thái cùng audit log có thể đủ nếu yêu cầu nghiệp vụ đơn giản hơn.

## 12. Tự động cập nhật updated_at bằng trigger

Chuẩn bị một bảng lab riêng để các ví dụ trigger, audit và xóa mềm có thể chạy độc lập:

~~~sql
CREATE SCHEMA IF NOT EXISTS lifecycle_lab;

CREATE TABLE lifecycle_lab.customers (
    customer_id BIGINT PRIMARY KEY,
    display_name TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO lifecycle_lab.customers(customer_id, display_name)
VALUES (42, 'Lan')
ON CONFLICT (customer_id) DO NOTHING;
~~~

Có thể dùng trigger để đặt `updated_at` mỗi khi hàng thay đổi:

~~~sql
CREATE OR REPLACE FUNCTION lifecycle_lab.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := clock_timestamp();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_customers_updated_at
BEFORE UPDATE ON lifecycle_lab.customers
FOR EACH ROW
EXECUTE FUNCTION lifecycle_lab.set_updated_at();
~~~

Bảng lab đã có cột `updated_at`; trong schema ứng dụng thực tế, cần thêm cột trước khi tạo trigger.

### 12.1. Trigger không thay thế audit history

`updated_at` chỉ cho biết lần sửa gần nhất. Nó không lưu giá trị trước đó, người thực hiện, lý do sửa hoặc những lần sửa trung gian.

Nếu cần lịch sử, tạo bảng audit/version riêng và ghi thay đổi trong cùng transaction.

## 13. Tạo audit log cho thay đổi

Ví dụ bảng audit lưu hành động, bảng nguồn, khóa hàng, giá trị cũ/mới và thời điểm ghi nhận:

~~~sql
CREATE TABLE lifecycle_lab.data_audit (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    table_name TEXT NOT NULL,
    row_key TEXT NOT NULL,
    operation TEXT NOT NULL
        CHECK (operation IN ('INSERT', 'UPDATE', 'DELETE')),
    old_data JSONB,
    new_data JSONB,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    session_identity TEXT NOT NULL,
    effective_role TEXT NOT NULL
);
~~~

Hàm trigger:

~~~sql
CREATE OR REPLACE FUNCTION lifecycle_lab.audit_row_change()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_old JSONB;
    v_new JSONB;
    v_key TEXT;
BEGIN
    IF TG_OP = 'INSERT' THEN
        v_old := NULL;
        v_new := to_jsonb(NEW);
        v_key := v_new ->> 'customer_id';
    ELSIF TG_OP = 'UPDATE' THEN
        v_old := to_jsonb(OLD);
        v_new := to_jsonb(NEW);
        v_key := v_new ->> 'customer_id';
    ELSE
        v_old := to_jsonb(OLD);
        v_new := NULL;
        v_key := v_old ->> 'customer_id';
    END IF;

    INSERT INTO lifecycle_lab.data_audit (
        table_name,
        row_key,
        operation,
        old_data,
        new_data,
        recorded_at,
        session_identity,
        effective_role
    )
    VALUES (
        TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME,
        COALESCE(v_key, 'unknown'),
        TG_OP,
        v_old,
        v_new,
        clock_timestamp(),
        session_user,
        current_user
    );

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;

    RETURN NEW;
END;
$$;
~~~

Gắn trigger cho bảng:

~~~sql
CREATE TRIGGER trg_customers_audit
AFTER INSERT OR UPDATE OR DELETE
ON lifecycle_lab.customers
FOR EACH ROW
EXECUTE FUNCTION lifecycle_lab.audit_row_change();
~~~

Ví dụ lab chạy bằng role có quyền ghi vào `lifecycle_lab.data_audit`. Hàm trigger mặc định chạy theo quyền invoker, vì vậy role cập nhật bảng cũng cần quyền INSERT trên bảng audit. Trong production, nếu không muốn runtime role ghi trực tiếp vào audit table, có thể thiết kế hàm `SECURITY DEFINER` có owner quyền hẹp, `search_path` cố định an toàn và tên đối tượng được schema-qualify; phải kiểm thử kỹ vì hàm này chạy với quyền của owner.

### 13.1. Audit trigger nằm trong transaction của thao tác nguồn

Nếu UPDATE bảng khách hàng rollback, INSERT audit trong cùng transaction cũng rollback. Đây là tính chất phù hợp khi audit cần phản ánh các thay đổi đã commit của bảng nguồn.

Nếu cần log cả lần thử bị từ chối hoặc sự kiện bảo mật xảy ra ngoài transaction nghiệp vụ, cần hệ thống log/monitoring riêng; trigger transaction không ghi lại được một thay đổi đã rollback.

### 13.2. session_user và current_user

- `session_user` thường phản ánh danh tính đã xác thực ban đầu.
- `current_user` phản ánh role đang có hiệu lực, có thể đổi qua `SET ROLE` hoặc ngữ cảnh function.

Nếu mọi người dùng cuối đều đi qua một login ứng dụng chung, `session_user` chỉ cho biết tài khoản dịch vụ. Muốn ghi actor nghiệp vụ, ứng dụng có thể truyền user ID vào transaction-local context, nhưng phải coi giá trị đó là dữ liệu do ứng dụng khai báo và bảo vệ việc giả mạo theo mô hình tin cậy.

### 13.3. Không lưu dữ liệu nhạy cảm tùy tiện vào audit

Lưu `to_jsonb(OLD)` và `to_jsonb(NEW)` có thể sao chép email, số định danh, token hoặc dữ liệu nhạy cảm sang audit table. Cần:

- Chỉ audit các cột cần thiết.
- Mask/redact dữ liệu nhạy cảm.
- Hạn chế quyền đọc audit.
- Quy định thời hạn lưu audit.
- Kiểm tra log không vô tình chứa secret hoặc dữ liệu cá nhân.

## 14. Xóa mềm, lưu trữ và xóa vật lý

Vòng đời dữ liệu không kết thúc ở trạng thái `inactive`. Hệ thống cần phân biệt:

- **Soft delete:** đánh dấu hàng không còn được dùng trong luồng thông thường.
- **Archive:** chuyển dữ liệu ít truy cập sang vùng lưu trữ phù hợp.
- **Retention:** thời gian dữ liệu phải được giữ theo nghiệp vụ/chính sách.
- **Hard delete:** xóa hàng khỏi bảng/hệ thống chính.
- **Purge:** xóa theo quy trình triệt để khỏi các bản sao/hệ thống thuộc phạm vi chính sách, tùy khả năng và yêu cầu pháp lý.

### 14.1. Xóa mềm

Một cách đơn giản:

~~~sql
ALTER TABLE lifecycle_lab.customers
ADD COLUMN deleted_at TIMESTAMPTZ,
ADD COLUMN deleted_by TEXT;
~~~

Đánh dấu xóa:

~~~sql
UPDATE lifecycle_lab.customers
SET deleted_at = clock_timestamp(),
    deleted_by = 'support_operator'
WHERE customer_id = 42
  AND deleted_at IS NULL;
~~~

Truy vấn nghiệp vụ thông thường lọc:

~~~sql
SELECT customer_id, display_name
FROM lifecycle_lab.customers
WHERE deleted_at IS NULL;
~~~

### 14.2. Xóa mềm không phải biện pháp bảo mật

Hàng đã đánh dấu xóa vẫn tồn tại và có thể đọc được nếu role có quyền SELECT. Nếu cần giới hạn truy cập, phải dùng authorization, view, RLS hoặc cơ chế phù hợp.

Xóa mềm cũng không tự đáp ứng yêu cầu xóa dữ liệu cá nhân. Dữ liệu có thể còn trong audit, replica, backup, cache, search index và kho phân tích.

### 14.3. Lưu trữ dữ liệu

Dữ liệu lịch sử có thể được lưu trong:

- Bảng archive trong cùng database.
- Database lưu trữ riêng.
- Object storage hoặc kho dữ liệu.
- Partition cũ ở chế độ chỉ đọc.
- Hệ thống lưu trữ đáp ứng retention/compliance.

Cần xác định cách truy vấn lại, quyền truy cập, kiểm tra tính toàn vẹn và khả năng khôi phục. Archive không đồng nghĩa dữ liệu đã được xóa.

### 14.4. Retention và purge

Một chính sách retention cần xác định:

1. Loại dữ liệu và mục đích sử dụng.
2. Sự kiện bắt đầu tính thời hạn.
3. Thời gian phải giữ.
4. Điều kiện legal hold hoặc điều tra.
5. Quy trình xóa và phê duyệt.
6. Cách xử lý bản sao, backup, replica và cache.
7. Bằng chứng hoàn thành purge.

Không đặt một thời hạn chung cho mọi bảng. Thời hạn phụ thuộc hợp đồng, pháp luật, nhu cầu vận hành và chính sách tổ chức.

## 15. Dữ liệu sự kiện đến trễ, trùng và sai thứ tự

Trong hệ thống phân tán, event time và ingestion time có thể khác nhau. Một thông điệp có thể:

- Đến sau sự kiện nhiều phút/giờ.
- Được gửi lại nhiều lần.
- Đến sai thứ tự.
- Có timestamp thiết bị không đáng tin.
- Được hiệu chỉnh sau khi đã lưu.

### 15.1. Lưu cả event time và ingestion time

~~~sql
CREATE TABLE telemetry_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_id TEXT NOT NULL,
    source_event_id TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    payload JSONB NOT NULL,
    UNIQUE (source_id, source_event_id)
);
~~~

`occurred_at` là thời điểm nguồn cho biết sự kiện xảy ra; `ingested_at` là lúc hệ thống tiếp nhận. UNIQUE key giúp nhận diện sự kiện được gửi lại từ cùng nguồn nếu định danh nguồn ổn định.

### 15.2. Idempotency khi nạp dữ liệu

Có thể dùng `INSERT ... ON CONFLICT` để xử lý message trùng theo chính sách:

~~~sql
INSERT INTO telemetry_events (
    source_id,
    source_event_id,
    occurred_at,
    payload
)
VALUES (
    'sensor-17',
    'evt-000042',
    TIMESTAMPTZ '2026-07-01 09:15:00+07',
    '{"temperature": 28.4}'::jsonb
)
ON CONFLICT (source_id, source_event_id)
DO NOTHING;
~~~

Không phải mọi duplicate đều nên bỏ qua. Nếu cùng event ID nhưng payload khác, cần phát hiện và xử lý như xung đột dữ liệu thay vì âm thầm coi là bản gửi lại hợp lệ.

### 15.3. Không tin tuyệt đối timestamp từ thiết bị

Nếu timestamp nguồn sai hoặc đồng hồ bị lệch, thứ tự event có thể không phản ánh đúng thứ tự thực tế. Cần xem xét sequence number, source ID, ingestion time, đồng bộ đồng hồ và quy tắc xử lý late-arriving data.

## 16. Lịch sử và chỉ mục theo thời gian

Bảng lưu nhiều phiên bản có thể tăng nhanh. Chỉ mục cần phục vụ dạng truy vấn thường dùng:

- Tra cứu phiên bản theo customer và thời điểm.
- Tìm các phiên bản đang có hiệu lực.
- Lấy lịch sử theo thứ tự recorded_at.
- Tìm dữ liệu đến trễ.
- Lọc dữ liệu cần archive theo ngày.

Ví dụ B-tree:

~~~sql
CREATE INDEX idx_customer_rates_customer_from
ON customer_rates (customer_id, valid_from DESC);
~~~

Nếu dùng range type, GiST index có thể hỗ trợ toán tử range như `@>` và `&&`. Exclusion constraint trong phần 8 đã tạo index GiST liên quan cho ràng buộc.

### 16.1. Partial index cho hàng chưa xóa

~~~sql
CREATE INDEX idx_customers_active
ON lifecycle_lab.customers (customer_id)
WHERE deleted_at IS NULL;
~~~

Partial index chỉ chứa các hàng thỏa điều kiện. Query phải có predicate phù hợp để planner cân nhắc sử dụng.

### 16.2. Partition theo thời gian

Bảng sự kiện lớn có thể partition theo ngày/tháng để hỗ trợ quản lý và retention. Ví dụ:

~~~sql
CREATE TABLE event_log (
    event_id BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL
) PARTITION BY RANGE (occurred_at);

CREATE TABLE event_log_2026_07
PARTITION OF event_log
FOR VALUES FROM ('2026-07-01 00:00:00+00')
TO ('2026-08-01 00:00:00+00');
~~~

Partitioning không tự thay thế index, retention policy hoặc backup. Trước khi detach/drop partition cũ, cần xác nhận retention, legal hold và yêu cầu khôi phục.

## 17. Đồng hồ, thứ tự và độ tin cậy của thời gian

Thời gian trên nhiều máy không hoàn toàn đồng nhất. Đồng hồ có thể lệch do cấu hình NTP, VM pause/resume, thiết bị offline hoặc lỗi đồng bộ.

Các nguyên tắc:

- Dùng đồng hồ server đáng tin cho recorded time nếu cần audit.
- Lưu event time nguồn riêng và không ghi đè nó bằng thời điểm ingest.
- Không dùng timestamp đơn lẻ làm thứ tự tuyệt đối giữa các event phân tán.
- Khi cần thứ tự trong một aggregate, dùng sequence/version hoặc cơ chế ordering theo domain.
- Dùng ID/sequence cho định danh; timestamp không phải khóa duy nhất.
- Ghi rõ timezone và precision của nguồn.

### 17.1. Transaction timestamp không phải commit timestamp

`CURRENT_TIMESTAMP` trong PostgreSQL phản ánh thời điểm bắt đầu transaction, không phải chính xác thời điểm transaction commit. Nếu transaction kéo dài 30 giây, giá trị này có thể sớm hơn thời điểm commit đáng kể.

Nếu nghiệp vụ cần “khi nào ứng dụng nhận dữ liệu”, ghi timestamp ở tầng tiếp nhận. Nếu cần theo dõi thứ tự commit chính xác giữa transaction, phải chọn cơ chế phù hợp với yêu cầu và khả năng hệ thống; không giả định `created_at DEFAULT now()` là commit time.

### 17.2. Thời gian và thứ tự sự kiện

Hai event có thể cùng timestamp do độ phân giải hoặc đồng hồ nguồn. Nếu cần phân định thứ tự, kết hợp timestamp với sequence/event ID hoặc offset nguồn. Không dựa vào `ORDER BY occurred_at` một mình để suy ra thứ tự nhân quả tuyệt đối.

## 18. Phòng thực nghiệm: quản lý phiên bản mức phí theo hiệu lực

Thực hiện trong database lab riêng. Nếu chưa có quyền cài extension, nhờ DBA chuẩn bị `btree_gist` hoặc dùng bảng đơn giản không có exclusion constraint để quan sát phần còn lại.

### Bước 1 — Chuẩn bị extension và bảng

~~~sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

DROP TABLE IF EXISTS lab_customer_rates;

CREATE TABLE lab_customer_rates (
    rate_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    rate_amount NUMERIC(12, 2) NOT NULL
        CHECK (rate_amount >= 0),
    valid_during TSTZRANGE NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CHECK (NOT isempty(valid_during)),
    EXCLUDE USING GIST (
        customer_id WITH =,
        valid_during WITH &&
    )
);
~~~

### Bước 2 — Thêm mức phí ban đầu

~~~sql
INSERT INTO lab_customer_rates
    (customer_id, rate_amount, valid_during)
VALUES (
    42,
    10.00,
    tstzrange(
        TIMESTAMPTZ '2026-01-01 00:00:00+07',
        NULL,
        '[)'
    )
);
~~~

### Bước 3 — Truy vấn tại thời điểm cụ thể

~~~sql
SELECT customer_id, rate_amount
FROM lab_customer_rates
WHERE customer_id = 42
  AND valid_during @> TIMESTAMPTZ '2026-03-15 12:00:00+07';
~~~

Kết quả: mức phí 10.

### Bước 4 — Lên lịch thay đổi trong tương lai

~~~sql
BEGIN;

UPDATE lab_customer_rates
SET valid_during = tstzrange(
    lower(valid_during),
    TIMESTAMPTZ '2026-07-01 00:00:00+07',
    '[)'
)
WHERE customer_id = 42
  AND upper_inf(valid_during);

INSERT INTO lab_customer_rates
    (customer_id, rate_amount, valid_during)
VALUES (
    42,
    12.00,
    tstzrange(
        TIMESTAMPTZ '2026-07-01 00:00:00+07',
        NULL,
        '[)'
    )
);

COMMIT;
~~~

### Bước 5 — Kiểm tra hai thời điểm

~~~sql
SELECT rate_amount
FROM lab_customer_rates
WHERE customer_id = 42
  AND valid_during @> TIMESTAMPTZ '2026-06-30 23:59:59+07';

SELECT rate_amount
FROM lab_customer_rates
WHERE customer_id = 42
  AND valid_during @> TIMESTAMPTZ '2026-07-01 00:00:00+07';
~~~

Kết quả lần lượt là 10 và 12. Điều này thể hiện ranh giới `[from, to)`.

### Bước 6 — Thử chèn khoảng chồng lấn

~~~sql
INSERT INTO lab_customer_rates
    (customer_id, rate_amount, valid_during)
VALUES (
    42,
    11.00,
    tstzrange(
        TIMESTAMPTZ '2026-06-15 00:00:00+07',
        TIMESTAMPTZ '2026-08-01 00:00:00+07',
        '[)'
    )
);
~~~

Kết quả mong đợi: PostgreSQL từ chối do exclusion constraint. Transaction chứa lệnh lỗi sẽ ở trạng thái aborted nếu lỗi xảy ra trong transaction tường minh; rollback trước khi tiếp tục.

### Bước 7 — Quan sát lịch sử

~~~sql
SELECT
    rate_id,
    customer_id,
    rate_amount,
    lower(valid_during) AS valid_from,
    upper(valid_during) AS valid_to,
    recorded_at
FROM lab_customer_rates
WHERE customer_id = 42
ORDER BY lower(valid_during);
~~~

### Bước 8 — Dọn dữ liệu lab

~~~sql
DROP TABLE IF EXISTS lab_customer_rates;
~~~

Chỉ chạy lệnh DROP trong database thực hành.

## 19. Những lỗi thường gặp khi quản lý vòng đời dữ liệu

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng created_at làm ngày hiệu lực | Không trả lời đúng lịch sử nghiệp vụ | Lưu valid_from/valid_to riêng |
| Ghi đè giá trị cũ | Mất khả năng truy vấn lịch sử | Versioned rows hoặc audit history |
| Chỉ lưu event time | Không biết hệ thống nhận dữ liệu khi nào | Lưu received_at/ingested_at |
| Dùng timestamp without time zone cho instant | Mơ hồ khi có nhiều timezone | Dùng timestamptz |
| Dùng now() và nghĩ đó là thời điểm commit | Timestamp là transaction start time | Chọn timestamp theo ngữ nghĩa |
| Dùng khoảng đóng cả hai đầu | Hai phiên bản liền nhau có thể trùng ranh giới | Dùng khoảng nửa mở [from, to) |
| Kiểm tra overlap chỉ ở ứng dụng | Race condition giữa hai transaction | Exclusion constraint/transaction locking |
| Đổi status nhưng không cập nhật hiệu lực | Trạng thái và dữ liệu nghiệp vụ mâu thuẫn | Định nghĩa quy tắc chuyển trạng thái |
| Coi NULL valid_to là hết hạn | Diễn giải sai khoảng mở | Quy định rõ ý nghĩa NULL |
| Chỉ có audit log nhưng không có valid time | Không truy vấn được hiệu lực nghiệp vụ | Lưu cả valid time khi cần |
| Lưu mọi cột vào audit không kiểm soát | Nhân bản dữ liệu nhạy cảm | Mask, giới hạn quyền và retention |
| Coi soft delete là xóa hoàn toàn | Dữ liệu vẫn tồn tại trong DB/bản sao | Quy trình retention/purge riêng |
| Xóa partition cũ không kiểm tra legal hold | Mất dữ liệu cần giữ | Kiểm tra retention và hold trước khi purge |
| Tin timestamp từ thiết bị tuyệt đối | Thứ tự event sai khi clock lệch | Lưu source time và ingestion time riêng |
| Dùng timestamp làm ID duy nhất | Có thể trùng hoặc sai thứ tự | Dùng key/sequence/event ID |

## 20. Bài tập tự luyện có đáp án

### Bài 1 — Thời điểm ghi nhận và hiệu lực

Một hợp đồng được nhập ngày 20/6 nhưng có hiệu lực từ 1/7. Hai cột nào nên thể hiện hai ý nghĩa này?

**Đáp án:** `recorded_at` hoặc `created_at` cho thời điểm hệ thống ghi nhận; `valid_from`/`effective_from` cho thời điểm nghiệp vụ bắt đầu hiệu lực.

### Bài 2 — Event time và ingestion time

Thiết bị phát sinh sự kiện lúc 10:00, server nhận lúc 10:05. Nên lưu thời điểm nào?

**Đáp án:** Lưu cả `occurred_at = 10:00` và `ingested_at = 10:05`, vì chúng trả lời hai câu hỏi khác nhau.

### Bài 3 — created_at

Khai báo `created_at DEFAULT CURRENT_TIMESTAMP` có tự cập nhật khi UPDATE không?

**Đáp án:** Không. DEFAULT chỉ áp dụng khi INSERT; muốn cập nhật cần ứng dụng gán giá trị hoặc trigger.

### Bài 4 — now()

Trong một transaction kéo dài 20 giây, hai lệnh gọi `now()` trả về cùng mốc nào?

**Đáp án:** Cùng thời điểm bắt đầu transaction. `clock_timestamp()` có thể trả thời gian thực khác nhau ở mỗi lần gọi.

### Bài 5 — Chọn kiểu dữ liệu

Một sự kiện thanh toán cần lưu một instant tuyệt đối. Nên dùng `timestamp without time zone` hay `timestamptz`?

**Đáp án:** Thường dùng `timestamptz`; lưu timezone nguồn riêng nếu cần tái hiện múi giờ địa phương.

### Bài 6 — Ngày lịch

Một chính sách có hiệu lực “từ ngày 1/7”, không có ý nghĩa giờ. Kiểu dữ liệu nào có thể phù hợp?

**Đáp án:** `date`, nếu nghiệp vụ thực sự định nghĩa theo ngày lịch và timezone không làm thay đổi ý nghĩa.

### Bài 7 — Khoảng nửa mở

Khoảng `[1/1, 1/7)` có chứa chính xác thời điểm 1/7 không?

**Đáp án:** Không. Khoảng không bao gồm cận trên; phiên bản tiếp theo bắt đầu tại 1/7 có thể nhận thời điểm đó.

### Bài 8 — Khoảng hiệu lực

Hai phiên bản có khoảng `[1/1, 1/7)` và `[1/7, vô hạn)` có chồng lấn không?

**Đáp án:** Không. Chúng liền nhau theo quy ước nửa mở.

### Bài 9 — Trạng thái và hiệu lực

Một hợp đồng đã được duyệt nhưng `valid_from` nằm trong tháng tới. Hôm nay nó có đang áp dụng không?

**Đáp án:** Không nhất thiết. Approved là trạng thái quy trình; hiệu lực phải được xác định theo khoảng thời gian nghiệp vụ.

### Bài 10 — Ghi đè

Một bảng chỉ giữ mức phí hiện tại bằng UPDATE. Có thể trả lời mức phí vào ngày sáu tháng trước không?

**Đáp án:** Không nếu không có audit/version history khác. Cần lưu các phiên bản hoặc sự kiện thay đổi.

### Bài 11 — Exclusion constraint

Hai transaction cùng kiểm tra không có khoảng phí chồng lấn rồi cùng INSERT. Vì sao SELECT kiểm tra trước không đủ?

**Đáp án:** Cả hai có thể cùng thấy chưa có xung đột trước khi ghi. Exclusion constraint được database kiểm tra khi ghi và bảo vệ bất biến dưới concurrency.

### Bài 12 — Extension

Tại sao ví dụ exclusion constraint dùng `btree_gist`?

**Đáp án:** Để hỗ trợ toán tử equality trên `customer_id` cùng range overlap trong GiST. Extension cần được cài trong đúng database.

### Bài 13 — Bitemporal

Valid time và recorded time trả lời hai câu hỏi nào?

**Đáp án:** Valid time trả lời sự thật nghiệp vụ có hiệu lực khi nào; recorded time trả lời hệ thống ghi nhận phiên bản đó trong khoảng nào.

### Bài 14 — Sửa hồi tố

Ngày 5/7 hệ thống biết mức phí mới thực ra có hiệu lực từ 15/6. Chỉ sửa `updated_at` có đủ không?

**Đáp án:** Không. Cần cập nhật khoảng valid time và, nếu cần biết hệ thống từng tin điều gì trước 5/7, lưu recorded-time history.

### Bài 15 — Audit trigger

Nếu UPDATE bị ROLLBACK, bản ghi audit do trigger ghi trong cùng transaction có còn không?

**Đáp án:** Không. Audit row trong cùng transaction cũng rollback. Muốn ghi nhận lần thử thất bại cần cơ chế log ngoài transaction đó.

### Bài 16 — Soft delete

Đặt `deleted_at` khác NULL có xóa dữ liệu khỏi database không?

**Đáp án:** Không. Đây là xóa mềm; hàng vẫn tồn tại và có thể đọc nếu quyền/truy vấn cho phép.

### Bài 17 — Sự kiện gửi trùng

Một thiết bị gửi lại cùng event ID hai lần. Cần bảo vệ điều gì?

**Đáp án:** Dùng khóa duy nhất theo nguồn và event ID, xử lý idempotency, đồng thời phát hiện trường hợp cùng ID nhưng payload khác.

### Bài 18 — Retention

Trước khi xóa một partition cũ, cần kiểm tra những gì?

**Đáp án:** Chính sách retention, legal hold, nhu cầu báo cáo/khôi phục, backup/replica, bản sao dữ liệu và phê duyệt purge.

## 21. Checklist thiết kế vòng đời dữ liệu

1. Mỗi timestamp có tên và ý nghĩa rõ ràng chưa?
2. Đã phân biệt event time, recorded time và valid time chưa?
3. `created_at`/`updated_at` có bị dùng nhầm làm effective time không?
4. Kiểu dữ liệu date/timestamp/timestamptz có phù hợp nghiệp vụ không?
5. Timezone nguồn và timezone hiển thị có được quy định không?
6. Khoảng hiệu lực dùng quy ước biên nào? Có thống nhất `[from, to)` không?
7. NULL ở cận trên có ý nghĩa rõ ràng không?
8. Trạng thái vòng đời có tách biệt với hiệu lực thời gian không?
9. Quy tắc chuyển trạng thái có được kiểm soát không?
10. Có cần giữ lịch sử giá trị cũ không?
11. Có cần truy vấn theo cả valid time và recorded time không?
12. Constraint có ngăn khoảng hiệu lực chồng lấn không?
13. Thay đổi phiên bản cũ/mới có chạy trong cùng transaction không?
14. Audit có lưu đủ actor, operation, old/new và recorded time không?
15. Audit có tránh nhân bản dữ liệu nhạy cảm không?
16. Event đến trễ/trùng/sai thứ tự có được xử lý không?
17. Có idempotency key hoặc unique event identity không?
18. Soft delete, archive, retention và purge có quy trình riêng không?
19. Chỉ mục có phục vụ truy vấn theo thời gian và quy mô dữ liệu không?
20. Có kiểm tra backup, replica, cache và legal hold trước purge không?
21. Đồng hồ nguồn/server có được đồng bộ và giám sát không?
22. Có kiểm thử các thời điểm ranh giới, timezone và transaction đồng thời không?

## 22. Ghi nhớ cốt lõi

**Thời điểm hệ thống ghi nhận một dữ liệu không nhất thiết là thời điểm dữ liệu có hiệu lực trong nghiệp vụ.** `created_at` và `updated_at` mô tả vòng đời bản ghi; `occurred_at` mô tả sự kiện nguồn; `valid_from`/`valid_to` mô tả thời gian hiệu lực. Khi cần biết hệ thống đã tin điều gì ở từng thời điểm, bổ sung recorded-time history hoặc mô hình bitemporal.

Trong PostgreSQL, hãy ưu tiên:

- Dùng `timestamptz` cho instant và `date` cho ngày lịch đúng nghĩa.
- Định nghĩa khoảng hiệu lực nhất quán, thường là `[from, to)`.
- Dùng constraint để bảo vệ khoảng không chồng lấn.
- Đóng phiên bản cũ và tạo phiên bản mới trong cùng transaction.
- Lưu audit/version history khi cần giải thích hoặc truy vấn quá khứ.
- Phân biệt trạng thái quy trình với hiệu lực nghiệp vụ.
- Xử lý event trễ/trùng bằng event identity và idempotency.
- Quy định rõ soft delete, archive, retention và purge.
- Theo dõi timezone, độ lệch đồng hồ và độ chính xác timestamp.

Quản lý vòng đời dữ liệu là thiết kế **dữ liệu đúng vào đúng thời điểm, có thể giải thích được khi nhìn lại**. Khi mô hình hóa rõ thời điểm tạo, cập nhật, ghi nhận và hiệu lực, hệ thống có thể phục vụ nghiệp vụ hiện tại mà vẫn giữ được lịch sử đáng tin cậy cho kiểm toán, báo cáo và ra quyết định.
