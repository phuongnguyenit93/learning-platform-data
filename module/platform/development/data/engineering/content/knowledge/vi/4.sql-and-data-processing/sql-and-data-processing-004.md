# Làm việc với ngày giờ, múi giờ và khoảng thời gian

Một đơn được tạo lúc 00:10 theo giờ cửa hàng có thể mang ngày hôm trước khi biểu diễn bằng UTC. Một bộ lọc “đến hết ngày” có thể bỏ sót phần giây lẻ hoặc đếm trùng lúc nửa đêm. Một tác vụ nạp bù có thể cho kết quả khác lần chạy cũ nếu nó phụ thuộc vào ngày hiện tại của phiên SQL.

Trong Data Engineering, ngày giờ tham gia gần như mọi công đoạn: chia phạm vi nạp, quản lý tiến độ, phân vùng kho dữ liệu hoặc lakehouse, tính chỉ số, xử lý dữ liệu trễ và đo mức phục vụ. Các phép biến đổi SQL quản lý bằng dbt hay chạy trên engine như Spark cần cùng quy ước thời gian với nguồn và đầu ra. Điều phối, kiểm tra chất lượng, lineage và DataOps giúp giữ các quy ước đó nhất quán khi chạy thường kỳ, thử lại và tính lại lịch sử.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt ngày lịch, giờ địa phương, thời điểm tuyệt đối và thời lượng.
- Chọn cách biểu diễn thời gian có đủ thông tin về múi giờ và độ chính xác.
- Tính ngày nghiệp vụ từ một thời điểm theo múi giờ được chỉ định.
- Lọc dữ liệu bằng khoảng nửa mở, tránh lỗi ở ranh giới ngày.
- Phân biệt cộng một ngày lịch với cộng một thời lượng cố định.
- Xây phép biến đổi thời gian có thể chạy lại và kiểm chứng.

## 2. Bốn khái niệm khác nhau thường cùng được gọi là thời gian

| Khái niệm | Ý nghĩa | Ví dụ | Thông tin không tự có |
|---|---|---|---|
| Ngày lịch | Một ngày trong lịch | `2025-05-01` | Giờ, múi giờ và một thời điểm cụ thể |
| Giờ trên đồng hồ | Một giờ trong ngày | `08:30:00` | Ngày, múi giờ và sự kiện cụ thể |
| Ngày giờ địa phương | Các thành phần năm, tháng, ngày, giờ | `2025-05-01 08:30:00` | Độ lệch UTC hoặc múi giờ cần để xác định thời điểm |
| Thời điểm tuyệt đối — instant | Một vị trí trên dòng thời gian | `2025-05-01T01:30:00Z` | Tên múi giờ gốc hoặc ngày nghiệp vụ mong muốn |
| Thời lượng hoặc khoảng lịch | Một độ dài hoặc phép dịch chuyển theo lịch | 3.600 giây; 1 tháng lịch | Hai cách biểu diễn này không luôn có cùng nghĩa |

Ký hiệu `Z` trong biểu diễn thời điểm chỉ UTC. Chuỗi có độ lệch như `2025-05-01T08:30:00+07:00` biểu diễn cùng thời điểm với `2025-05-01T01:30:00Z`.

Chuỗi `2025-05-01 08:30:00` không có độ lệch hoặc quy ước múi giờ thì chưa đủ để xác định một thời điểm duy nhất. Không nên tự hiểu nó là UTC chỉ vì hệ thống đích thường dùng UTC.

## 3. Phân biệt độ lệch UTC và tên múi giờ

### 3.1. Độ lệch mô tả quan hệ tại một thời điểm

`+07:00` cho biết giờ địa phương đang đi trước UTC 7 giờ. Nếu đầu vào đã có độ lệch chính xác, có thể chuyển nó sang thời điểm UTC tương ứng.

Nhưng độ lệch không xác định duy nhất tên múi giờ. Nhiều khu vực có thể cùng độ lệch tại một thời điểm. Cũng không nên dùng một độ lệch cố định để thay toàn bộ quy tắc lịch sử hoặc tương lai của một khu vực có thay đổi giờ.

### 3.2. Tên múi giờ xác định tập quy tắc

Các định danh như `Asia/Ho_Chi_Minh` hoặc `America/New_York` mô tả múi giờ theo cơ sở dữ liệu quy tắc thời gian của nền tảng. Tên múi giờ hỗ trợ chuyển đổi theo ngày đang xét, bao gồm các thay đổi lịch sử hoặc giờ mùa hè nếu có.

Tại một số nơi áp dụng đổi giờ theo mùa:

- Có ngày đồng hồ nhảy qua một khoảng giờ, khiến một số giờ địa phương không tồn tại.
- Có ngày đồng hồ lùi lại, khiến cùng một ngày giờ địa phương xuất hiện hai lần với hai độ lệch khác nhau.
- Một ngày lịch có thể không tương đương 24 giờ trôi qua.

Nếu nguồn chỉ gửi giờ địa phương trong khoảng bị lặp, có thể cần thêm độ lệch hoặc thông tin phân biệt lần xuất hiện để biết đúng thời điểm. Chính sách chuyển giờ không tồn tại hoặc không rõ phải được thỏa thuận; không để engine âm thầm chọn thay cho quy tắc nghiệp vụ.

Quy tắc múi giờ là dữ liệu phụ thuộc phiên bản. Khi cần tái hiện nghiêm ngặt, nhóm nên ghi quy ước và phiên bản môi trường liên quan. Dùng một tên múi giờ không có nghĩa kết quả chuyển đổi được tách khỏi mọi thay đổi của môi trường.

## 4. Chọn kiểu dữ liệu theo nghĩa cần giữ

### 4.1. Nguyên tắc chung

| Nhu cầu | Biểu diễn nên cân nhắc |
|---|---|
| Ngày sinh hoặc ngày kỳ kế toán đã được định nghĩa | Kiểu ngày lịch |
| Giờ mở cửa định kỳ | Giờ địa phương, đi kèm lịch và múi giờ nơi áp dụng |
| Thời điểm đơn được nguồn xác nhận | Kiểu biểu diễn instant hoặc quy ước UTC rõ ràng |
| Giờ hẹn tại một địa điểm trong tương lai | Ngày giờ địa phương, tên múi giờ và chính sách khi quy tắc thay đổi |
| Thời gian xử lý thực tế | Hiệu giữa hai instant hoặc đơn vị thời lượng được quy định |
| Kỳ một tháng | Khoảng lịch và quy tắc ranh giới tháng |

Không biến mọi ngày thành nửa đêm UTC nếu đối tượng nghiệp vụ chỉ là một ngày lịch. Một ngày sinh không cần bị đổi sang ngày khác khi người dùng xem ở múi giờ khác.

### 4.2. Quy ước SQL của bài

Các ví dụ SQL từ đây dùng **PostgreSQL** để làm rõ hành vi của kiểu thời gian và `AT TIME ZONE`. Không sao chép nguyên cú pháp sang engine khác khi chưa kiểm tra. Tên kiểu, phép cộng khoảng thời gian, cách phân tích chuỗi và quy tắc phiên có thể khác.

Trong PostgreSQL:

- `DATE` giữ ngày lịch.
- `TIME WITHOUT TIME ZONE` giữ giờ trong ngày, không xác định một instant.
- `TIMESTAMP WITHOUT TIME ZONE` giữ ngày giờ không có thông tin múi giờ.
- `TIMESTAMP WITH TIME ZONE`, thường viết `TIMESTAMPTZ`, biểu diễn một instant; cách hiển thị phụ thuộc múi giờ phiên.

`TIMESTAMPTZ` không giữ nguyên tên múi giờ hoặc độ lệch gốc của đầu vào. Nếu cần truy vết biểu diễn nguồn, nên giữ trường nguồn phù hợp cùng metadata được phép lưu, ngoài cột instant đã chuẩn hóa.

Cùng một instant có thể được hiển thị bằng nhiều giờ địa phương. Việc hiển thị khác không có nghĩa instant lưu trong cột đã thay đổi.

### 4.3. Không dựa vào định dạng mơ hồ hoặc ép kiểu ngầm

Chuỗi `05/06/2025` có thể được hiểu theo nhiều thứ tự ngày/tháng. Nên dùng định dạng rõ, chẳng hạn `2025-06-05` cho ngày và biểu diễn có độ lệch cho thời điểm.

```sql
SELECT
    DATE '2025-06-05' AS calendar_date,
    TIMESTAMPTZ '2025-06-05 08:30:00+07:00' AS confirmed_at;
```

Nếu một chuỗi không có độ lệch được đưa vào kiểu có múi giờ, engine có thể diễn giải theo cấu hình phiên hoặc một quy tắc mặc định. Kết quả khi đó phụ thuộc môi trường. Hãy chỉ định múi giờ hoặc độ lệch theo hợp đồng nguồn, đồng thời phân loại đầu vào không đủ thông tin.

## 5. Chuẩn hóa và chuyển đổi múi giờ

### 5.1. Gán ngữ cảnh cho ngày giờ chưa có múi giờ

Giả sử nguồn xác nhận `2025-05-01 08:30:00` là giờ địa phương tại `Asia/Ho_Chi_Minh`. Có thể chuyển nó thành instant:

```sql
SELECT
    TIMESTAMP '2025-05-01 08:30:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS event_at;
```

Trong PostgreSQL, thao tác này diễn giải giá trị `TIMESTAMP WITHOUT TIME ZONE` theo múi giờ được chỉ định và trả giá trị `TIMESTAMPTZ`. Khi hiển thị theo UTC, instant tương ứng là `2025-05-01 01:30:00+00`.

Đây là **diễn giải giờ địa phương thành instant**, không phải đổi cách hiển thị một instant đã biết. Nếu giờ nguồn thực ra là UTC, gán `Asia/Ho_Chi_Minh` sẽ làm lệch 7 giờ trong ví dụ.

### 5.2. Biểu diễn instant theo giờ địa phương

```sql
SELECT
    TIMESTAMPTZ '2025-05-01 01:30:00+00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS local_event_time;
```

Ở chiều này, đầu vào là `TIMESTAMPTZ`; kết quả là ngày giờ địa phương không có múi giờ: `2025-05-01 08:30:00`.

Cùng cú pháp `AT TIME ZONE` có ý nghĩa phụ thuộc kiểu đầu vào. Cần biết kiểu hiện tại của biểu thức, không chỉ nhìn tên hàm. Chuyển hai lần trong khi tưởng dữ liệu vẫn chưa chuẩn hóa là nguyên nhân phổ biến gây lệch giờ.

### 5.3. Tính ngày nghiệp vụ

Với instant `event_at`, ngày theo giờ nghiệp vụ có thể được tính:

```sql
SELECT
    (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date
FROM events;
```

Trong PostgreSQL, ép trực tiếp `event_at::date` khi `event_at` là `TIMESTAMPTZ` chịu ảnh hưởng múi giờ phiên. Nếu ngày nghiệp vụ phải cố định theo một khu vực, hãy chỉ định khu vực trong biểu thức hoặc tính trong một lớp biến đổi có quy ước rõ ràng.

Nếu mỗi cửa hàng có múi giờ khác nhau, cần nối tới múi giờ đúng của cửa hàng. Có thể cần lịch sử múi giờ có hiệu lực nếu thông tin cửa hàng thay đổi. Không nên mặc định múi giờ của máy chạy job là múi giờ nghiệp vụ của mọi bản ghi.

## 6. Bộ dữ liệu kiểm tra ranh giới ngày

### 6.1. Dữ kiện

Xét bốn sự kiện trong ngày giả định, hiển thị `event_at` theo UTC:

| Sự kiện | `event_at` UTC | Giờ tại `Asia/Ho_Chi_Minh` | Giá trị VND |
|---|---|---|---:|
| A | 2025-04-30 16:59:59+00 | 2025-04-30 23:59:59 | 100.000 |
| B | 2025-04-30 17:00:00+00 | 2025-05-01 00:00:00 | 200.000 |
| C | 2025-05-01 16:59:59.500000+00 | 2025-05-01 23:59:59.500000 | 300.000 |
| D | 2025-05-01 17:00:00+00 | 2025-05-02 00:00:00 | 400.000 |

Có thể khai báo bảng dữ kiện dưới dạng CTE để tự thử:

```sql
WITH events (event_id, event_at, amount_vnd) AS (
    VALUES
        ('A', TIMESTAMPTZ '2025-04-30 16:59:59+00', 100000),
        ('B', TIMESTAMPTZ '2025-04-30 17:00:00+00', 200000),
        ('C', TIMESTAMPTZ '2025-05-01 16:59:59.500000+00', 300000),
        ('D', TIMESTAMPTZ '2025-05-01 17:00:00+00', 400000)
)
SELECT
    event_id,
    event_at AT TIME ZONE 'UTC' AS utc_clock,
    event_at AT TIME ZONE 'Asia/Ho_Chi_Minh' AS local_clock,
    (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    amount_vnd
FROM events
ORDER BY event_at;
```

Các cột `utc_clock` và `local_clock` là cách hiển thị ngày giờ không múi giờ của cùng instant, không phải hai sự kiện khác nhau.

### 6.2. Ngày nghiệp vụ không giống ngày UTC

Theo ngày nghiệp vụ 01/05, phải chọn B và C, tổng **500.000 VND**. Nếu chọn theo ngày UTC 01/05, C và D được chọn, tổng **700.000 VND**.

Cả hai phép nhóm đều có thể là phép tính đúng nếu yêu cầu tương ứng là ngày nghiệp vụ hoặc ngày UTC. Lỗi xuất hiện khi dùng một quy tắc nhưng đặt tên chỉ số theo quy tắc khác.

## 7. Lọc bằng khoảng nửa mở

### 7.1. Mẫu [bắt đầu, kết thúc)

Một khoảng nửa mở giữ điểm bắt đầu và loại điểm kết thúc:

```sql
WHERE event_at >= :start_at
  AND event_at <  :end_at
```

Nếu hai kỳ liên tiếp là `[a, b)` và `[b, c)`, sự kiện đúng tại `b` chỉ thuộc kỳ thứ hai. Không cần đoán độ chính xác lớn nhất của timestamp.

`BETWEEN` bao gồm cả hai đầu trong SQL thông thường. Dùng `BETWEEN` cho hai kỳ có chung mốc nửa đêm có thể đếm sự kiện đó hai lần. Điều kiện đến `23:59:59` có thể bỏ sót phần giây lẻ như sự kiện C.

### 7.2. Tạo ranh giới ngày nghiệp vụ rồi so instant

Với ngày nghiệp vụ 01/05 tại `Asia/Ho_Chi_Minh`:

```sql
WITH bounds AS (
    SELECT
        TIMESTAMP '2025-05-01 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS start_at,
        TIMESTAMP '2025-05-02 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS end_at
)
SELECT e.*
FROM events AS e
CROSS JOIN bounds AS b
WHERE e.event_at >= b.start_at
  AND e.event_at <  b.end_at;
```

Trong bộ dữ kiện, khoảng instant tương ứng là:

```text
[2025-04-30 17:00:00+00, 2025-05-01 17:00:00+00)
```

Kết quả chỉ gồm B và C. CTE `bounds` có đúng một dòng nên cross join chỉ gắn cùng ranh giới cho mỗi sự kiện. Khi áp dụng các truy vấn trong bài, dùng bảng học tập `events` hoặc ghép CTE dữ kiện ở phần 6 vào cùng câu lệnh.

### 7.3. Vì sao nên tính từng mốc ngày địa phương?

Ở một múi giờ có đổi giờ theo mùa, hai nửa đêm địa phương liên tiếp có thể cách nhau khác 24 giờ. Muốn lấy một ngày lịch, hãy xác định ngày bắt đầu và ngày tiếp theo theo lịch, rồi chuyển từng mốc sang instant.

Không nên mặc định `end_at = start_at + 24 giờ` là ranh giới ngày nghiệp vụ đúng trong mọi múi giờ. Nếu yêu cầu thực sự là một khoảng 24 giờ trôi qua, dùng thời lượng cố định là phù hợp; đó là một câu hỏi khác.

### 7.4. Tác động tới truy vấn và phân vùng

So trực tiếp cột thời điểm với hai ranh giới có thể thuận lợi cho chỉ mục, lọc xuống nguồn hoặc cắt giảm phạm vi đọc, tùy engine và cách tổ chức dữ liệu. Bọc cột trong phép chuyển đổi ngày trên mọi dòng có thể khiến một số tối ưu không áp dụng; cần xem kế hoạch thực thi thay vì kết luận tuyệt đối.

Nếu dữ liệu vật lý phân vùng theo ngày UTC còn báo cáo theo ngày địa phương, một ngày nghiệp vụ có thể chạm nhiều phân vùng UTC. Có thể lọc cả phạm vi phân vùng phù hợp và điều kiện instant chính xác. Điều kiện phân vùng chỉ là bước giảm dữ liệu đọc, không thay thế điều kiện nghiệp vụ ở ranh giới.

## 8. Tổng hợp theo ngày, giờ và tuần

### 8.1. Theo ngày nghiệp vụ

```sql
SELECT
    (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    COUNT(*) AS event_count,
    SUM(amount_vnd) AS amount_vnd
FROM events
GROUP BY
    (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
ORDER BY business_date;
```

Bộ dữ kiện tạo ba ngày: 30/04 có 100.000 VND, 01/05 có 500.000 VND, 02/05 có 400.000 VND.

### 8.2. Theo giờ và khoảng bị lặp

Có thể dùng `date_trunc` sau khi chuyển sang giờ nghiệp vụ:

```sql
SELECT
    date_trunc(
        'hour',
        event_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    ) AS local_hour,
    COUNT(*) AS event_count
FROM events
GROUP BY
    date_trunc(
        'hour',
        event_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    );
```

Ở múi giờ có giờ bị lặp, một nhãn địa phương như `01:00` có thể đại diện hai khoảng instant khác nhau. Nếu cần giữ hai giờ đó riêng, khóa nhóm phải bao gồm ranh giới instant hoặc thông tin phân biệt phù hợp. Nếu nghiệp vụ muốn gộp chúng, phải công bố rõ cách gộp.

Một nhãn đẹp để hiển thị không nhất thiết là khóa thời gian đủ duy nhất.

### 8.3. Tuần, tháng và lịch nghiệp vụ

Tuần ISO có năm-tuần riêng; số tuần cần đi cùng ISO year tương ứng. Ghép năm lịch thông thường với tuần ISO có thể gán sai những ngày gần ranh giới năm.

Trong PostgreSQL có thể lấy cặp theo cùng quy tắc:

```sql
SELECT
    EXTRACT(ISOYEAR FROM business_date) AS iso_year,
    EXTRACT(WEEK FROM business_date) AS iso_week
FROM daily_metrics;
```

Lịch tài chính, tuần bán lẻ, ngày nghỉ hoặc phiên làm việc qua nửa đêm cần một bảng lịch hoặc quy tắc nghiệp vụ riêng. Không nên suy “ngày làm việc” chỉ từ thứ trong tuần khi tổ chức có ngày lễ hoặc ca đặc biệt.

## 9. Thời lượng trôi qua và khoảng lịch

### 9.1. Hiệu giữa hai instant

Để đo từ khi sự kiện xảy ra đến khi nền tảng nhận được:

```sql
SELECT
    event_id,
    ingested_at - event_at AS arrival_delay,
    EXTRACT(EPOCH FROM (ingested_at - event_at))
        AS arrival_delay_seconds
FROM events_with_ingestion;
```

Giả sử cả hai cột là `TIMESTAMPTZ`. Đây là khoảng chênh giữa hai instant, không phụ thuộc việc chúng được hiển thị theo múi giờ nào.

Không vội lấy giá trị tuyệt đối khi hiệu âm. Nguyên nhân có thể là đồng hồ nguồn lệch, parse sai múi giờ, dùng nhầm cột hoặc định nghĩa thời điểm chưa thống nhất. Chuyển thành số dương sẽ che mất dấu hiệu chất lượng.

### 9.2. Một tháng không phải 30 ngày cố định

Khoảng theo tháng phụ thuộc ngày bắt đầu và lịch. Với PostgreSQL:

```sql
SELECT
    DATE '2025-01-31' + INTERVAL '1 month' AS next_month,
    DATE '2025-01-31' + INTERVAL '30 days' AS after_30_days;
```

Kết quả tương ứng là `2025-02-28 00:00:00` và `2025-03-02 00:00:00`. Không dùng số giây cố định để thay tháng lịch nếu yêu cầu là kỳ tháng.

Nếu cần các kỳ tháng liên tiếp, nên xác định mốc đầu tháng rồi lấy mốc đầu tháng tiếp theo, thay vì liên tục cộng một tháng từ ngày cuối kỳ và để ngày bị trôi. Chính sách cho ngày kỷ niệm hoặc ngày thanh toán rơi vào cuối tháng cần được nghiệp vụ xác định rõ.

### 9.3. Một ngày lịch và 24 giờ

Với kiểu có múi giờ trong PostgreSQL, phép cộng khoảng ngày lịch có thể phụ thuộc múi giờ phiên và quy tắc đổi giờ. Khoảng `1 day` và `24 hours` không nên được coi là luôn tương đương ở mọi thời điểm.

Để báo cáo theo ngày nghiệp vụ, dùng ranh giới ngày trong múi giờ được chỉ định. Để đo 24 giờ trôi qua trước một instant, dùng ranh giới instant với thời lượng cố định. Viết rõ ý nghĩa ngay trong tên tham số và tài liệu.

### 9.4. Số giờ làm việc là bài toán lịch

Khoảng từ chiều thứ Sáu đến sáng thứ Hai có một thời lượng trôi qua, nhưng số giờ làm việc có thể nhỏ hơn. Muốn tính thời gian xử lý theo giờ làm việc, cần lịch ngày làm việc, giờ bắt đầu/kết thúc, ngày nghỉ và quy tắc từng khu vực.

Không thể lấy hiệu timestamp rồi trừ một số ngày cuối tuần cố định cho mọi trường hợp. Cần xét giao của khoảng công việc với các phiên làm việc trong lịch được quản lý.

## 10. Thời gian trong pipeline và dữ liệu đến trễ

### 10.1. Giữ các mốc có nghĩa riêng

| Trường minh họa | Nghĩa |
|---|---|
| `event_at` | Thời điểm nghiệp vụ xảy ra theo nguồn |
| `source_committed_at` | Thời điểm nguồn xác nhận ghi, nếu nguồn cung cấp đúng nghĩa này |
| `ingested_at` | Thời điểm nền tảng tiếp nhận |
| `published_at` | Thời điểm đầu ra được công bố |
| `business_date` | Ngày nghiệp vụ được tính theo quy tắc đã xác định |

Một thời điểm nhận hôm nay không làm sự kiện hôm qua trở thành sự kiện hôm nay. Có thể phân vùng lớp gốc theo ngày nhận để vận hành, nhưng báo cáo theo ngày xảy ra vẫn phải dùng quy tắc phù hợp.

Các timestamp lấy từ những đồng hồ khác nhau cần được đánh giá độ tin cậy khi đo độ trễ. Một số đo âm hoặc tăng đột biến không tự chứng minh mạng có vấn đề.

### 10.2. Chốt dữ liệu và điều chỉnh

Một báo cáo ngày có thể được chốt tại một thời điểm tiếp nhận. Cần mô tả cả hai trục:

```text
Phạm vi nghiệp vụ: sự kiện thuộc ngày nào?
Phạm vi dữ liệu đã biết: nhận hoặc xác nhận đến mốc nào?
```

Sự kiện đến sau mốc chốt cần được đưa vào kỳ điều chỉnh, tính lại ngày cũ hoặc xử lý theo phương án đã thống nhất. Không nên tự bỏ nó chỉ vì ngày nhận không bằng ngày báo cáo.

Trong xử lý luồng, cửa sổ event time và watermark có thể giúp giới hạn trạng thái và chính sách xử lý trễ. Cách tính và hành vi phụ thuộc engine; một khoảng watermark không đơn giản là thời gian đồng hồ thực phải đợi trong mọi tình huống.

### 10.3. Tiến độ tăng dần không chỉ là timestamp lớn nhất

Nếu nạp dựa vào `updated_at`, cần hiểu độ chính xác, thứ tự commit, khả năng bằng nhau và các đường cập nhật. Điều kiện `updated_at > last_value` có thể bỏ sót khi nhiều dòng có cùng mốc hoặc có commit muộn mang timestamp cũ.

Một thiết kế có thể cần cursor nguồn, số thứ tự thay đổi, khóa bổ sung hoặc vùng đọc chồng có chống trùng, tùy semantics nguồn. Vùng đọc chồng chỉ hữu ích trong giới hạn được thiết kế; nó không tự bảo đảm thu đủ mọi thay đổi bị trễ vô hạn.

## 11. Làm cho phép biến đổi có thể chạy lại

### 11.1. Truyền mốc đánh giá thay vì phụ thuộc hiện tại

Nếu yêu cầu là “24 giờ trước một mốc chốt”, truyền mốc đó như tham số có kiểu instant. Ví dụ:

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2025-05-02 03:00:00+00' AS as_of_at
)
SELECT e.*
FROM events AS e
CROSS JOIN params AS p
WHERE e.event_at >= p.as_of_at - INTERVAL '24 hours'
  AND e.event_at <  p.as_of_at;
```

Khoảng được chọn cố định là `[2025-05-01 03:00:00+00, 2025-05-02 03:00:00+00)`. Khi chạy lại với cùng tham số và cùng snapshot đầu vào, phạm vi thời gian không tự trượt sang ngày hiện tại.

Trong PostgreSQL, `CURRENT_TIMESTAMP` gắn với thời điểm bắt đầu giao dịch, còn thời điểm chạy được ghi theo các hàm khác có thể mang nghĩa khác. Dù dùng hàm nào, cần quyết định mốc nghiệp vụ một cách có chủ đích. Một pipeline nạp bù không nên đổi ngày báo cáo chỉ vì được khởi chạy vào hôm khác.

### 11.2. Ghi metadata có ích

Nên lưu hoặc liên kết được:

- Phạm vi `start_at` và `end_at`, kèm quy tắc bao gồm/loại ranh giới.
- Ngày nghiệp vụ và tên múi giờ được áp dụng.
- Mốc chốt, phiên bản đầu vào hoặc tiến độ nguồn.
- Phiên bản mã và cấu hình liên quan.
- Mã lần chạy, thời điểm công bố và kết quả kiểm tra.

Lineage cho biết đầu ra đến từ nguồn nào; metadata thời gian giúp giải thích nguồn thuộc phạm vi và phiên bản nào. Kết hợp cả hai mới thuận lợi cho đối soát và điều tra.

### 11.3. Giữ nhất quán giữa các engine

Khi một phần chạy trên Spark, phần khác chạy trong warehouse và được quản lý bằng dbt, cần kiểm tra:

- Kiểu timestamp được truyền qua kết nối là instant hay giờ không múi giờ?
- Phiên xử lý dùng múi giờ nào khi parse, cast và nhóm ngày?
- Độ chính xác có bị giảm khi ghi hoặc đọc không?
- Đơn vị epoch là giây, mili giây hay micro giây?
- Định dạng đầu ra có giữ độ lệch hay làm mất thông tin không?

Số epoch `1.000` theo giây và `1.000` theo mili giây mô tả những thời điểm khác nhau. Hợp đồng dữ liệu phải ghi đơn vị, không suy từ độ dài chuỗi bằng một quy tắc thiếu kiểm chứng.

## 12. Kiểm tra chất lượng và trường hợp biên

Một bộ kiểm tra thời gian có ý nghĩa nên bao gồm:

| Trường hợp | Điều cần kiểm chứng |
|---|---|
| Đúng mốc bắt đầu | Được chọn vào kỳ |
| Đúng mốc kết thúc | Thuộc kỳ tiếp theo, không kỳ trước |
| Có phần giây lẻ | Không bị bỏ do giới hạn `23:59:59` |
| UTC khác ngày địa phương | Ngày nghiệp vụ được tính đúng múi giờ |
| Null hoặc chuỗi lỗi | Không bị thay bằng thời điểm hiện tại hoặc một ngày mặc định ngoài chính sách |
| Epoch khác đơn vị | Đơn vị được kiểm tra và chuyển đổi đúng |
| Giờ bị lặp hoặc không tồn tại | Áp đúng chính sách nguồn và engine |
| Cuối tháng và năm nhuận | Ranh giới kỳ theo lịch đúng |
| Dữ liệu đến trễ | Áp đúng quy tắc điều chỉnh hoặc cách ly |
| Chạy lại ở ngày khác | Phạm vi không đổi khi tham số và đầu vào không đổi |

Ngày thiếu hoặc lỗi có thể được cách ly để xử lý, nhưng cần theo dõi số lượng và ảnh hưởng. Không gán `1970-01-01` hay ngày hiện tại chỉ để tránh null nếu nghiệp vụ không định nghĩa như vậy.

Không cần kiểm tra mọi năm có thể tưởng tượng. Chọn các trường hợp biên liên quan múi giờ, nguồn, độ chính xác và lịch mà sản phẩm thực sự sử dụng.

## 13. Bài tập thực hành

### 13.1. Đề bài

Dùng bốn sự kiện A, B, C, D ở phần 6, với quy tắc ngày nghiệp vụ tại `Asia/Ho_Chi_Minh`.

1. Viết hai instant ranh giới để lấy ngày nghiệp vụ 01/05/2025.
2. Liệt kê sự kiện và tổng tiền được chọn bằng khoảng nửa mở đúng.
3. Nếu lọc ngày UTC 01/05/2025, sự kiện và tổng tiền thay đổi thế nào?
4. Nếu mốc kết thúc được đặt ở `2025-05-01 23:59:59` theo giờ địa phương và dùng điều kiện nhỏ hơn hoặc bằng, dữ liệu nào bị bỏ sót?
5. Vì sao không dùng `BETWEEN start_at AND end_at` cho hai ngày có chung mốc nửa đêm?
6. Một bản ghi nguồn mới có chuỗi `2025-05-01 08:30:00` nhưng chưa biết múi giờ. Có thể chuyển ngay sang UTC không? Cần làm rõ điều gì?
7. Nêu ít nhất ba thông tin cần lưu để nạp bù cho cùng một ngày trong tương lai.

Các câu hỏi chỉ dùng dữ kiện đã cho; không tự gán giá trị mới cho sự kiện.

### 13.2. Phần tự đối chiếu

**Câu 1:** Ngày 01/05 theo múi giờ được chỉ định tương ứng:

```text
start_at = 2025-04-30 17:00:00+00
end_at   = 2025-05-01 17:00:00+00
```

**Câu 2:** Chọn `event_at >= start_at AND event_at < end_at`, được B và C, tổng `200.000 + 300.000 = 500.000 VND`.

**Câu 3:** Khoảng ngày UTC là `[2025-05-01 00:00:00+00, 2025-05-02 00:00:00+00)`, chọn C và D, tổng 700.000 VND. Đây là phạm vi khác với ngày nghiệp vụ trong đề.

**Câu 4:** C có giờ địa phương `23:59:59.500000`, lớn hơn `23:59:59`, nên bị bỏ sót. Khoảng nửa mở tới nửa đêm ngày tiếp theo tránh lỗi này mà không cần đoán độ chính xác phần giây.

**Câu 5:** `BETWEEN` gồm cả hai đầu, nên sự kiện đúng tại mốc chung có thể nằm trong cả hai ngày. Trong bộ dữ kiện, D phải thuộc ngày 02/05, không được đồng thời tính vào ngày 01/05.

**Câu 6:** Chưa đủ thông tin. Cần biết chuỗi là UTC, một độ lệch cụ thể hay giờ địa phương của khu vực nào; định nghĩa trường và chính sách với giờ mơ hồ nếu có. Chỉ sau đó mới diễn giải thành instant. Việc phiên SQL có múi giờ mặc định không thay thế xác nhận từ nguồn.

**Câu 7:** Cần giữ ngày nghiệp vụ, tên múi giờ và ranh giới instant; mốc chốt hoặc phiên bản nguồn; phiên bản mã/cấu hình; các quy tắc dữ liệu trễ và kết quả kiểm tra. Để tái hiện đúng còn cần đầu vào phù hợp trong thời hạn được phép lưu, không chỉ metadata.

## 14. Câu hỏi tự kiểm tra

- Khi nào một giá trị `DATE` không nên được đổi qua múi giờ?
- Trong PostgreSQL, hai chiều sử dụng `AT TIME ZONE` khác nhau như thế nào theo kiểu đầu vào?
- Vì sao một tên giờ địa phương có thể không đủ làm khóa nhóm theo giờ?
- Phép cộng một tháng lịch khác cộng 30 ngày như thế nào ở cuối tháng?
- Tại sao chênh lệch thời gian âm nên được điều tra trước khi đổi thành số dương?
- Nếu phân vùng lưu theo ngày nhận nhưng báo cáo theo ngày xảy ra, cần kiểm soát những phạm vi nào?

Xử lý ngày giờ đúng bắt đầu từ nghĩa của từng trường và ranh giới được công bố. Khi instant, ngày nghiệp vụ, múi giờ và khoảng thời gian được tách rõ, Data Engineer có thể viết truy vấn nhất quán, kiểm tra các trường hợp biên và tính lại lịch sử mà không làm phạm vi dữ liệu thay đổi ngoài chủ đích.