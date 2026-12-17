# Kiểm soát khác biệt phương ngữ SQL giữa các engine

Một truy vấn chạy thành công trên hai engine chưa chắc trả cùng kết quả. Khác biệt có thể nằm ở phép chia số nguyên, cách sắp xếp `NULL`, ép kiểu khi dữ liệu lỗi, cách hiểu timestamp hoặc khả năng cập nhật một bảng. Nếu chỉ sửa cú pháp để truy vấn chạy, pipeline có thể thay đổi ý nghĩa mà không phát hiện.

Kiểm soát phương ngữ SQL là quản lý cả cú pháp, kiểu dữ liệu, ngữ nghĩa và khả năng vận hành. Mục tiêu không nhất thiết là viết một đoạn SQL duy nhất dùng ở mọi nơi. Mục tiêu là giữ cùng hợp đồng dữ liệu và chứng minh những cách hiện thực khác nhau tạo ra đầu ra tương đương trong phạm vi cần thiết.

Trong nền tảng warehouse hoặc lakehouse, công việc này xuất hiện khi dùng dbt với nhiều adapter, phối hợp Spark với engine truy vấn, chuyển hệ thống hoặc chạy đối soát giữa hai môi trường.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân loại khác biệt SQL thành cú pháp, kiểu/ngữ nghĩa, năng lực bảng và hành vi vận hành.
- Xác định một hồ sơ engine đủ chi tiết để tái tạo kết quả.
- Viết lớp SQL có chủ đích cho ngày giờ, `NULL`, số, chuỗi, JSON và window function.
- Tách logic nghiệp vụ khỏi một số biểu thức đặc thù của engine.
- Thiết kế bộ dữ liệu và phép đối chiếu để phát hiện thay đổi ý nghĩa.
- Lập kế hoạch chuyển đổi, chạy song song và công bố đầu ra có kiểm soát.

## 2. Phương ngữ khác nhau ở nhiều tầng

| Tầng | Ví dụ khác biệt | Rủi ro nếu chỉ sửa cho chạy |
|---|---|---|
| Cú pháp | Hàm ngày, toán tử JSON, cách giới hạn dòng, quote định danh | Truy vấn không biên dịch hoặc chọn sai đối tượng |
| Kiểu dữ liệu | Số nguyên, decimal, chuỗi, timestamp, mảng | Mất độ chính xác, tràn số hoặc đổi ý nghĩa thời gian |
| Ngữ nghĩa biểu thức | Ép kiểu ngầm, chia, so sánh, xử lý `NULL` | Truy vấn chạy nhưng kết quả thay đổi |
| Khả năng bảng | Merge, giao dịch, xóa, thay schema, snapshot | Ghi dữ liệu không có bảo đảm như mong muốn |
| Thực thi và tối ưu | CTE, sort, join, phân vùng, cache | Hiệu năng khác hoặc giả định vật chất hóa không đúng |
| Vận hành | Session, quyền, commit, retry, công bố | Kết quả không tái lập hoặc chạy lại không an toàn |

Một tiêu chuẩn SQL chung giúp tạo nền tảng, nhưng engine có phần mở rộng, mức hỗ trợ và cấu hình khác nhau. Hai câu lệnh trông giống nhau có thể được đặt trên kiểu đầu vào hoặc thiết lập session khác nhau.

## 3. Ghi hồ sơ engine trước khi so sánh

“Chạy trên Spark” hoặc “chạy trên PostgreSQL” chưa đủ. Nên ghi:

- Tên engine và phiên bản đã kiểm tra.
- Adapter, connector, driver và định dạng/giao thức bảng liên quan.
- Kiểu dữ liệu thật của các cột đầu vào và đầu ra.
- Múi giờ session, quy tắc diễn giải timestamp và định dạng ngày.
- Chế độ xử lý lỗi/ép kiểu, nhất là với dữ liệu không hợp lệ và tràn số.
- Cấu hình phân giải định danh, phân biệt chữ hoa/thường và collation nếu áp dụng.
- Cấu hình có thể ảnh hưởng phép ghi, giao dịch và thay đổi schema.
- Chủ sở hữu cấu hình, cách thiết lập khi chạy tương tác và khi chạy tự động.

Các ví dụ so sánh trong bài dùng những cú pháp phổ biến của **PostgreSQL** và **Spark SQL** để minh họa. Chúng không phải bảng cam kết tính năng cho mọi phiên bản, connector hoặc chế độ. Trước khi đưa vào pipeline, cần xác minh trên hồ sơ môi trường thực tế.

### 3.1. Session của người phát triển có thể khác session của pipeline

Một truy vấn có thể chạy đúng trong notebook vì múi giờ đã được đặt thủ công, nhưng sai khi bộ điều phối mở một kết nối mới. Tương tự, cấu hình ép kiểu hoặc phân giải tên có thể khác giữa giao diện SQL và tác vụ tự động.

Những thiết lập quan trọng cần được quản lý rõ trong cấu hình môi trường hoặc bước khởi tạo được kiểm chứng, thay vì phụ thuộc trí nhớ của người chạy.

## 4. Bắt đầu từ hợp đồng đầu ra và một bộ dữ liệu chuẩn

Bộ dữ liệu học tập dưới đây là giả định. Mỗi dòng là một phiên bản hợp lệ của một thanh toán. Cặp `(payment_id, source_version)` duy nhất; `source_version` tăng đáng tin theo từng thanh toán. Không có xung đột cùng phiên bản trong bộ này.

| payment_id | source_version | status | business_date | customer_id | amount_vnd |
|---|---:|---|---|---|---:|
| P1 | 1 | PENDING | NULL | C1 | 100000 |
| P1 | 2 | SUCCEEDED | 2026-05-01 | C1 | 100000 |
| P2 | 1 | SUCCEEDED | 2026-05-01 | C2 | 200000 |
| P3 | 1 | SUCCEEDED | 2026-05-02 | NULL | 50000 |
| P4 | 1 | FAILED | 2026-05-02 | C1 | 90000 |
| P5 | 1 | SUCCEEDED | 2026-05-02 | C3 | 0 |

Hợp đồng đầu ra:

- Chọn phiên bản mới nhất theo thanh toán trước khi xét trạng thái.
- Chỉ tính `SUCCEEDED`.
- `amount_vnd` là decimal/numeric đủ phạm vi, đơn vị VND nguyên; số 0 hợp lệ trong bài.
- `business_date` đã được chuẩn hóa theo quy tắc nghiệp vụ trước bước tổng hợp.
- Khách chưa được xác định không làm mất thanh toán khỏi tổng tiền.
- Mỗi dòng đầu ra đại diện một ngày, có số thanh toán và tổng tiền.

Truy vấn logic lõi dùng cú pháp window và CTE phổ biến:

```sql
WITH ranked_versions AS (
    SELECT
        payment_id,
        source_version,
        status,
        business_date,
        customer_id,
        amount_vnd,
        ROW_NUMBER() OVER (
            PARTITION BY payment_id
            ORDER BY source_version DESC
        ) AS version_rank
    FROM payment_versions
),
latest_payments AS (
    SELECT
        payment_id,
        status,
        business_date,
        customer_id,
        amount_vnd
    FROM ranked_versions
    WHERE version_rank = 1
)
SELECT
    business_date,
    COUNT(*) AS successful_payment_count,
    SUM(amount_vnd) AS received_amount_vnd
FROM latest_payments
WHERE status = 'SUCCEEDED'
GROUP BY business_date
ORDER BY business_date;
```

Trong ví dụ, `payment_versions` là bảng theo schema và dữ liệu vừa mô tả; người học tạo bảng hoặc fixture tương ứng với engine đang dùng. Các cột khóa và phiên bản phải được kiểm tra dù nền tảng không thực thi ràng buộc khóa chính.

Kết quả chuẩn:

| Ngày | Số thanh toán | Tiền thu, VND |
|---|---:|---:|
| 2026-05-01 | 2 | 300000 |
| 2026-05-02 | 2 | 50000 |

Tổng cộng có bốn thanh toán thành công, tiền thu 350000. Đây là chỉ tiêu của bài tập, chưa phải định nghĩa doanh thu kế toán hoặc dòng tiền thuần có hoàn tiền.

Không đẩy điều kiện `status = 'SUCCEEDED'` vào trước bước chọn phiên bản chỉ để tối ưu. Với dữ liệu có phiên bản sau không còn đủ điều kiện, cách đó có thể làm sống lại phiên bản thành công cũ. Thứ tự logic nghiệp vụ phải được giữ khi chuyển phương ngữ.

## 5. Kiểm soát định danh, literal và alias

### 5.1. Chuỗi và tên cột cần được phân biệt

Dùng dấu nháy đơn cho string literal, chẳng hạn `'SUCCEEDED'`. Cách quote định danh đặc biệt phụ thuộc phương ngữ; PostgreSQL thường dùng nháy kép, Spark SQL thường dùng backtick trong các cấu hình thông dụng.

Để giảm phụ thuộc, nên dùng tên cột và bảng đơn giản, chẳng hạn `payment_id`, `business_date`, tránh khoảng trắng, dấu hoặc từ khóa. Với tên có chữ hoa/thường được quote, cần hiểu quy tắc phân giải thực tế của engine.

Không dùng một phép tìm/thay toàn bộ dấu nháy để chuyển SQL. Nó có thể sửa cả chuỗi, comment hoặc nội dung JSON.

### 5.2. Không dựa vào vị trí hoặc alias ngoài phạm vi hỗ trợ

Một số engine cho tham chiếu alias ở nhiều vị trí hơn engine khác. `GROUP BY 1` có thể ngắn, nhưng đổi thứ tự cột dễ làm thay đổi ý nghĩa.

Khi logic cần dùng một biểu thức vừa đặt tên, có thể đặt nó trong CTE/truy vấn con rồi tham chiếu ở mức ngoài. Cách này giúp làm rõ grain và phạm vi, dù không tự bảo đảm CTE sẽ được lưu vật lý.

### 5.3. Giới hạn dòng phải có thứ tự nếu cần tái lập

Cú pháp `LIMIT`, `FETCH` hoặc các dạng khác tùy engine. Nhưng trên mọi phương án, lấy “10 dòng đầu” mà không có thứ tự không đủ để xác định đúng mười dòng nào.

Nếu cần chọn một tập xác định, dùng thứ tự tổng phù hợp, gồm tiêu chí phụ khi có đồng hạng. Nếu cần giữ đồng hạng, chọn quy tắc `RANK`/`DENSE_RANK` thay vì tùy ý cắt số dòng.

## 6. `NULL`, phép so sánh và thứ tự

### 6.1. Dùng `IS NULL`, không dùng `= NULL`

SQL sử dụng logic ba giá trị trong nhiều phép so sánh. `customer_id = NULL` không phải cách kiểm tra khách thiếu. Dùng `customer_id IS NULL`.

Trong bộ mẫu, `COUNT(*)` trên thanh toán thành công bằng 4, nhưng `COUNT(customer_id)` bằng 3 vì P3 thiếu khách. Đó là hai phép đo khác nhau, không phải một lỗi phương ngữ cần sửa bằng cách điền khách giả.

### 6.2. Nối hai giá trị thiếu cần quy tắc nghiệp vụ

Nếu nghiệp vụ thực sự muốn coi hai giá trị `NULL` là tương đương trong một phép đối chiếu, cú pháp có thể khác:

```sql
-- PostgreSQL
left_value IS NOT DISTINCT FROM right_value
```

```sql
-- Spark SQL
left_value <=> right_value
```

Không thay mọi điều kiện join bằng phép so sánh an toàn với `NULL`. Nhiều bản ghi “chưa biết khách” không tự thuộc cùng một khách. Nối các khóa thiếu với nhau có thể tạo nhiều cặp sai và làm nhân dòng.

### 6.3. Viết rõ vị trí `NULL` khi sắp xếp

Giá trị mặc định của `NULL` trong `ORDER BY` có thể khác giữa engine. Chẳng hạn, các cấu hình PostgreSQL và Spark SQL thông dụng không có cùng mặc định khi sắp tăng dần.

Nếu yêu cầu là ngày có giá trị trước, ngày thiếu sau, viết rõ:

```sql
ORDER BY business_date ASC NULLS LAST, payment_id ASC
```

Với engine không có cú pháp tương ứng, có thể biểu diễn bằng khóa phụ:

```sql
ORDER BY
    CASE WHEN business_date IS NULL THEN 1 ELSE 0 END,
    business_date,
    payment_id
```

Việc đặt `NULL` cũng ảnh hưởng `ROW_NUMBER` và lựa chọn dòng đầu/cuối. Vì vậy, không chỉ xem đây là vấn đề trình bày.

### 6.4. Phân biệt lỗi chung với khác biệt phương ngữ

`NOT IN` khi tập con chứa `NULL` có thể cho kết quả khác trực giác ở nhiều engine. Một phép join nhiều-nhiều làm tăng tổng cũng là lỗi grain, không phải đặc thù cần một hàm riêng của engine.

Trước khi thêm nhánh xử lý phương ngữ, hãy xác định logic nghiệp vụ có đúng ngay trên một engine không. Không sao chép một lỗi giống nhau sang hệ thống mới rồi gọi đó là tương đương đúng.

## 7. Kiểu số, phép chia và ép kiểu

### 7.1. Cùng ký hiệu chia có thể khác kiểu kết quả

Ví dụ với các kiểu số nguyên thông thường:

```sql
SELECT 5 / 2;
```

PostgreSQL thực hiện chia số nguyên và cho 2. Spark SQL có ngữ nghĩa `/` khác trong ví dụ này, thường cho 2.5 với kiểu số tương ứng. Đừng dùng một biểu thức không xác định kiểu để tính tỷ lệ rồi giả định kết quả giống nhau.

Có thể thể hiện ý định bằng kiểu decimal và xử lý mẫu số 0:

```sql
SELECT
    CAST(5 AS DECIMAL(18, 4))
    / NULLIF(CAST(2 AS DECIMAL(18, 4)), 0) AS ratio;
```

Cần kiểm tra kiểu, precision và scale đầu ra của phép chia trên từng engine. Định dạng hiển thị `2.5000` và `2.5` có thể khác dù cùng giá trị; cách so sánh nên theo hợp đồng kiểu/giá trị, không theo chuỗi hiển thị.

### 7.2. Decimal cũng có giới hạn và quy tắc suy ra kiểu

Các engine có thể khác ở precision tối đa, scale suy ra sau nhân/chia, làm tròn và phản ứng khi vượt phạm vi. `DECIMAL(18, 4)` không đồng nghĩa mọi phép tính từ nó đều tiếp tục có đúng kiểu đó.

Với chỉ tiêu tiền:

- Ghi rõ đơn vị, tiền tệ và phạm vi.
- Chọn kiểu đầu vào và đầu ra phù hợp.
- Thống nhất khi nào làm tròn và quy tắc làm tròn.
- Thử số lớn, số thập phân biên và các phép cộng nhiều dòng.
- Không dùng một sai số tùy ý để bỏ qua sai lệch đáng ra phải bằng nhau chính xác.

Với số dấu phẩy động, thứ tự tổng hợp có thể tạo chênh lệch nhỏ do đặc tính biểu diễn và thực thi. Nếu chấp nhận sai số, cần xác định ngưỡng tuyệt đối/tương đối và lý do theo chỉ tiêu. Không dùng phép chuyển sang float để làm hai kết quả tiền “gần nhau”.

### 7.3. Dữ liệu sai kiểu phải có phản ứng rõ

Các đầu vào như `'abc'`, chuỗi rỗng, số vượt phạm vi hoặc timestamp không hợp lệ có thể khiến một engine báo lỗi, trong khi engine/chế độ khác trả `NULL`.

Trong Spark, các thiết lập xử lý lỗi và ép kiểu có thể thay đổi một số hành vi này. Trong PostgreSQL, nhiều phép `CAST` sai định dạng gây lỗi câu lệnh. Các hàm chuyển kiểu an toàn, nếu có, cần được kiểm chứng đúng phiên bản và kiểu dữ liệu.

Hợp đồng nên nói rõ: dữ liệu lỗi bị từ chối, cách ly hay cho phép giá trị thiếu có chỉ báo? Đổi lỗi thành `NULL` mà không đếm sẽ làm pipeline trông thành công nhưng mất dữ liệu.

Không bảo vệ một phép cast nguy hiểm chỉ bằng cách kỳ vọng `WHERE` luôn được thực hiện trước nó. Dùng cơ chế an toàn được hỗ trợ, kiểm tra theo kiểu phù hợp và lưu nguyên nhân lỗi cần thiết.

## 8. Ngày giờ: viết cùng chuỗi chưa chắc cùng thời điểm

### 8.1. Tách ngày nghiệp vụ, thời điểm và giờ địa phương

- `DATE` biểu diễn ngày lịch, không tự là một thời điểm UTC.
- Một timestamp có thể biểu diễn thời điểm hoặc giờ trên đồng hồ tùy kiểu và engine.
- Một chuỗi không có offset cần quy tắc diễn giải múi giờ.
- Ngày nghiệp vụ còn phụ thuộc múi giờ và chính sách của chỉ tiêu.

Không chọn kiểu chỉ vì tên đều có chữ `TIMESTAMP`. Cần kiểm tra cách lưu, hiển thị, chuyển kiểu và cấu hình session của từng môi trường.

### 8.2. Phép cộng ngày có cú pháp và kiểu trả về khác

Ví dụ hai cách hiện thực “ngày tiếp theo”:

```sql
-- PostgreSQL: ép rõ về DATE nếu đầu ra cần DATE
SELECT CAST(
    DATE '2026-05-01' + INTERVAL '1 day'
    AS DATE
) AS next_date;
```

```sql
-- Spark SQL
SELECT date_add(DATE '2026-05-01', 1) AS next_date;
```

Cùng ra 02/05/2026 trong ví dụ, nhưng cần giữ đúng kiểu đầu ra. Không thay mọi `+ INTERVAL` bằng một hàm ngày chung khi biểu thức gốc thực sự đang cộng giờ vào thời điểm.

### 8.3. Dùng khoảng nửa mở cho phạm vi thời gian

Nếu `event_time` đã được chuẩn hóa thành cùng kiểu và cùng quy ước thời gian, lọc một ngày bằng khoảng **[đầu ngày, đầu ngày kế tiếp)**:

```sql
WHERE event_time >= TIMESTAMP '2026-05-01 00:00:00'
  AND event_time <  TIMESTAMP '2026-05-02 00:00:00'
```

Cách này tránh phải đoán độ chính xác của “23:59:59.999...”. Tuy nhiên, các literal trên chỉ đúng khi được diễn giải theo hợp đồng của cột. Nếu cột là thời điểm và ranh giới là ngày địa phương, phải tạo các ranh giới thời điểm đúng múi giờ trước.

Không mặc định một ngày địa phương luôn tương đương 24 giờ trong mọi múi giờ và lịch. Thử những ranh giới thời gian thực sự liên quan đến phạm vi triển khai.

### 8.4. Bộ ca ngày giờ nên có gì?

- Sự kiện ngay trước và đúng đầu ngày nghiệp vụ.
- Cuối tháng, năm nhuận và đổi năm.
- Chuỗi có offset và chuỗi thiếu offset.
- Timestamp theo giây so với mili giây nếu nguồn có dạng số.
- Độ chính xác phần giây của nguồn và đích.
- Cấu hình session khác nhau trong giao diện và tác vụ tự động.
- Các thay đổi giờ theo vùng nếu thuộc phạm vi dữ liệu.

Lưu được cùng chuỗi đầu vào không chứng minh cùng `business_date` đầu ra.

## 9. Chuỗi, collation và phân giải tên

Một phép `LOWER`, so sánh chuỗi hoặc sắp xếp có thể chịu ảnh hưởng của quy tắc ký tự, collation và engine. Cần quyết định nghiệp vụ trước: mã SKU có phân biệt hoa/thường không, khoảng trắng cuối có ý nghĩa không, tên người có cần chuẩn hóa Unicode không?

Các ca nên thử gồm:

- Chữ hoa/thường của mã định danh.
- Khoảng trắng đầu/cuối và chuỗi rỗng.
- Ký tự có dấu, ký tự ngoài ASCII và các biểu diễn Unicode tương đương về mặt hiển thị.
- Kiểu chuỗi cố định so với biến độ dài nếu có sử dụng.
- Các ký tự đặc biệt trong `LIKE` và cơ chế escape.

Không chuyển mọi khóa sang chữ thường hoặc bỏ dấu chỉ để hai engine nối được. Việc đó có thể gộp hai định danh khác nhau. Quy tắc chuẩn hóa phải là một phần hợp đồng dữ liệu.

Đối với nhãn chỉ để hiển thị, có thể chấp nhận thứ tự khác nếu hợp đồng không yêu cầu. Đối với lựa chọn top, loại trùng hoặc chọn bản ghi, khác thứ tự có thể thay kết quả nghiệp vụ và cần được kiểm soát.

## 10. JSON, mảng và dữ liệu lồng nhau

### 10.1. Cú pháp trích xuất khác nhau

Ví dụ lấy `order_id` từ một tài liệu:

```sql
-- PostgreSQL, payload có kiểu jsonb
SELECT payload ->> 'order_id' AS order_id
FROM source_documents;
```

```sql
-- Spark SQL, payload_text là chuỗi JSON
SELECT get_json_object(payload_text, '$.order_id') AS order_id
FROM source_documents;
```

Hai ví dụ bắt đầu từ **hai kiểu đầu vào khác nhau**. Không coi đó là một phép thay chuỗi đơn thuần. Cần kiểm tra tài liệu sai cú pháp, trường thiếu, JSON null, kiểu giá trị và cách phản ứng với cấu trúc không như mong muốn.

Nếu đã phân tích JSON thành struct có schema trong Spark, cách truy cập và kiểm tra kiểu lại khác với đọc đường dẫn từ chuỗi. Nên chọn một hợp đồng chuẩn hóa rõ thay vì để từng báo cáo tự phân tích cùng một trường.

### 10.2. Bung mảng cần kiểm tra cả dòng cha

PostgreSQL có các hàm bảng như `jsonb_array_elements` hoặc `unnest`; Spark SQL có các cơ chế như `explode` và các biến thể. Tên tương đương không bảo đảm cùng hành vi đối với mảng rỗng, SQL `NULL`, phần tử null hoặc giá trị sai kiểu.

Cần kiểm tra:

- Có giữ tài liệu cha khi mảng rỗng không?
- Vị trí phần tử bắt đầu từ đâu và hàm nào trả vị trí?
- Một mảng có phần tử null tạo dòng thế nào?
- Bung hai mảng độc lập có tạo tích số dòng không?
- Sau bung, grain và khóa là gì?

Nếu một engine dùng phép bung có giữ cha, engine kia dùng dạng bỏ cha rỗng, `COUNT(*)` và số đơn có thể khác dù tổng giá trị của các dòng hàng giống nhau.

## 11. Window function và các phần mở rộng

### 11.1. Giữ rõ partition, thứ tự và frame

Một phép tổng lũy kế nên nói rõ frame:

```sql
SUM(amount_vnd) OVER (
    PARTITION BY customer_id
    ORDER BY business_date, payment_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
```

Biểu thức này cần một quy tắc riêng nếu khách thiếu: gom mọi `NULL` vào một partition có thể không phù hợp mục tiêu. Thứ tự phụ `payment_id` giúp xác định trình tự trong ngày theo quy ước đã chọn, nhưng không tự là thứ tự sự kiện thực tế.

Không dựa vào frame mặc định khi có nhiều dòng bằng nhau theo `ORDER BY`. Phân biệt `ROWS` theo vị trí với `RANGE` theo giá trị và kiểm tra kiểu/offset mà từng engine hỗ trợ.

### 11.2. Phần mở rộng nên được thay bằng logic tương đương có kiểm chứng

PostgreSQL có `DISTINCT ON` cho một số bài toán chọn dòng đầu theo nhóm. Một cách dùng được trên nhiều engine là `ROW_NUMBER` trong CTE rồi lọc hạng 1.

Một số engine có `QUALIFY` để lọc kết quả window; những engine khác cần CTE hoặc truy vấn con. Việc thay cấu trúc phải giữ bộ lọc ở đúng giai đoạn: `WHERE` đặt trước window có thể cắt mất lịch sử mà `LAG` hoặc tổng lũy kế cần.

Không xem việc biên dịch thành công là đủ. Thử đồng hạng, `NULL`, lịch sử thưa và dòng ở ranh giới phạm vi để xác nhận cùng kết quả.

## 12. DDL, ghi bảng và giao dịch không chỉ là phương ngữ biểu thức

Một câu `MERGE`, `UPDATE`, `DELETE` hoặc `CREATE TABLE` có thể phụ thuộc phiên bản engine, loại bảng, connector, catalog và giao thức lưu trữ.

Trong lakehouse, Spark thực thi SQL không có nghĩa mọi loại bảng đích đều hỗ trợ cùng thao tác cập nhật hoặc cùng bảo đảm giao dịch. Nhiều engine đọc được cùng tệp cũng chưa chứng minh chúng cùng hiểu các tính năng bảng đang được bật.

Cần kiểm chứng:

- Khóa/ràng buộc được thực thi hay chỉ được ghi như metadata?
- Điều gì xảy ra khi nhiều dòng nguồn cùng khớp một khóa đích?
- Bản cũ đến sau có thể ghi đè bản mới không?
- Ghi có nguyên tử trong phạm vi nào?
- DDL và các lần ghi liên tiếp có nằm trong cùng một giao dịch được hỗ trợ không?
- Khi thất bại giữa chừng, retry hoặc rollback cần làm gì?
- Các reader nhìn thấy snapshot hoặc phiên bản nào?

Không chuyển mô hình dbt sang một adapter khác rồi mặc định kiểu vật chất hóa incremental có cùng hành vi. Chiến lược ghi, cấu hình khóa, xử lý schema và khả năng của bảng đích phải được xem lại.

CTE cũng không tự là bảng tạm vật chất hóa. Optimizer có thể xử lý theo cách khác nhau. Nếu cần giữ một ảnh đầu vào hoặc dùng kết quả như ranh giới công bố, phải chọn cơ chế có bảo đảm phù hợp thay vì suy từ hình thức câu lệnh.

## 13. Tổ chức code để kiểm soát phụ thuộc phương ngữ

### 13.1. Giữ hợp đồng nghiệp vụ ở mức ổn định

Có thể chia mô hình thành:

```text
Lớp nguồn đặc thù
→ chuẩn hóa kiểu, thời gian, khóa
→ mô hình nghiệp vụ dùng tên và kiểu đã thống nhất
→ lớp phục vụ theo engine nếu cần tối ưu
```

Lớp chuẩn hóa giảm việc các mô hình nghiệp vụ tự xử lý lại timestamp hoặc JSON. Tuy vậy, tính di động không phải lý do để loại bỏ các bảo đảm cần thiết của engine.

### 13.2. Chỉ trừu tượng hóa những điểm có nhu cầu thật

Trong dbt, có thể dùng macro và cơ chế theo adapter phù hợp để đóng gói các biểu thức khác phương ngữ, chẳng hạn chuẩn hóa ngày hoặc thao tác lồng. Macro vẫn cần kiểm tra kết quả trên từng adapter đang hỗ trợ.

Một giao diện nội bộ nên có ý nghĩa nghiệp vụ rõ, ví dụ “chuyển thời điểm chuẩn hóa thành ngày nghiệp vụ”, thay vì một hàm mơ hồ “fix_date”. Tham số phải nói rõ kiểu, múi giờ và đầu ra.

Không cần xây lớp trừu tượng cho mọi hàm SQL nếu chỉ có một engine và chưa có nhu cầu chuyển. Có thể ghi các điểm phụ thuộc quan trọng và bổ sung lớp tương thích khi có lý do cụ thể.

### 13.3. Không thay chuỗi SQL mù quáng

Chuyển `IFNULL` thành `COALESCE` hoặc đổi dấu quote có thể là một phần của việc chuyển, nhưng không nên là toàn bộ chiến lược. Kiểu suy ra, số tham số, đánh giá biểu thức và nội dung bên trong chuỗi cần được xem xét.

Khi tạo SQL động, phân biệt giá trị với tên đối tượng. Dùng cơ chế truyền tham số phù hợp cho giá trị và kiểm soát danh sách định danh được phép. Không ghép đầu vào không kiểm soát vào câu lệnh chỉ vì đang xây một lớp tương thích.

## 14. Bộ kiểm tra tương đương giữa các engine

### 14.1. Có fixture tính được bằng tay

Bộ thanh toán ở phần đầu tạo kết quả chuẩn 300000 và 50000 theo hai ngày. Nó kiểm tra chọn phiên bản, trạng thái, khách thiếu và giá trị 0.

Bổ sung các ca độc lập sau, không tự cộng vào tổng chuẩn của fixture ban đầu:

| Ca | Điều phải thống nhất |
|---|---|
| Chia 5 cho 2 | Kết quả và kiểu cần là gì theo hợp đồng? |
| Mẫu số 0 | NULL, lỗi hay quy tắc khác? |
| Chuỗi số sai | Cách ly, từ chối hoặc thiếu có chỉ báo? |
| Decimal ở biên | Phạm vi, scale và quy tắc làm tròn |
| Timestamp sát nửa đêm | Ngày nghiệp vụ theo đúng múi giờ |
| Hai phiên bản cùng thời điểm | Quy tắc chọn dòng phải xác định |
| Mảng rỗng/null | Giữ cha và số dòng con đúng ý nghĩa |
| Khóa có chữ hoa/dấu/khoảng trắng | Quy tắc so sánh và chuẩn hóa |
| Nguồn merge nhiều dòng cùng khóa | Từ chối hoặc chọn phiên bản trước khi ghi |

### 14.2. So schema, tập khóa và giá trị riêng

Một quy trình đối chiếu nên kiểm tra:

1. Kiểu đầu ra, tên, đơn vị và ý nghĩa cột có đáp ứng hợp đồng không?
2. Khóa có duy nhất và không thiếu trong phạm vi cần thiết không?
3. Hai bên có cùng tập khóa không?
4. Các giá trị tương ứng có bằng nhau theo quy tắc không?
5. Những trường chấp nhận sai số có nằm trong ngưỡng đã thống nhất không?
6. Kết quả còn đúng sau chạy lại, cập nhật hoặc backfill không?

Tổng tiền và số dòng chỉ là một phần bằng chứng. Hai sai lệch bù nhau có thể giữ tổng bằng nhau. Checksum cũng cần hiểu cách chuẩn hóa giá trị và khả năng bỏ sót; không thay thế đối chiếu chi tiết khi phạm vi cần bảo đảm yêu cầu cao hơn.

### 14.3. Đối chiếu phải phân biệt NULL đúng cách

Giả sử đầu ra có khóa ngày không NULL. Có thể full outer join hai kết quả theo ngày, phát hiện khóa chỉ có một bên, rồi so giá trị bằng phép so sánh có xử lý `NULL` phù hợp.

Với PostgreSQL, điều kiện phát hiện khác biệt giá trị có thể dùng:

```sql
expected.received_amount_vnd
    IS DISTINCT FROM actual.received_amount_vnd
```

Với Spark SQL, có thể dùng:

```sql
NOT (
    expected.received_amount_vnd
        <=> actual.received_amount_vnd
)
```

Kiểm tra khóa duy nhất trước khi join để chính phép đối chiếu không bị nhân dòng. Chỉ chuẩn hóa những khác biệt biểu diễn được hợp đồng cho phép; không làm tròn hoặc đổi múi giờ tùy ý để che sai lệch.

### 14.4. Hiệu năng được đo sau khi giữ được ý nghĩa

Cùng một truy vấn logic có thể cần cách tổ chức vật lý khác. Kiểm tra kế hoạch, số byte đọc, join, shuffle, sort, spill, phân vùng và cache trên từng engine.

Không buộc hai engine có cùng kế hoạch thực thi. Cần cùng đầu ra và mức phục vụ, trong giới hạn tài nguyên/chi phí chấp nhận. Một cách viết đặc thù có thể hợp lý nếu được cô lập, ghi rõ và kiểm tra tương đương.

## 15. Chuyển đổi và công bố có kiểm soát

Có thể đi theo các bước:

1. Chốt schema, grain, thời gian, chỉ tiêu và các điều kiện vận hành.
2. Ghi hồ sơ nguồn/đích cùng các điểm khác phương ngữ quan trọng.
3. Chuyển lớp chuẩn hóa và chạy fixture nhỏ trước.
4. Đối chiếu dữ liệu đại diện, lịch sử, lỗi và cập nhật.
5. Thử tải, chạy lại, backfill và quyền bằng phạm vi được kiểm soát.
6. Chạy song song có thời hạn nếu cần, ghi rõ bên có thẩm quyền.
7. Công bố sau khi đạt điều kiện và có phương án phục hồi phù hợp.
8. Theo dõi sau chuyển, kết thúc bản sao hoặc hệ thống cũ theo kế hoạch.

Trong DataOps, cần lưu phiên bản code, adapter, cấu hình và kết quả đối chiếu. Nếu cấu hình session thay đổi, các kiểm tra liên quan phải được chạy lại theo ảnh hưởng thực tế.

Không coi rollback chỉ là đổi kết nối về hệ thống cũ. Nếu đã có ghi mới hoặc thay đổi schema, phải biết dữ liệu nào cần đồng bộ hoặc xử lý lại để tránh hai nguồn sự thật khác nhau.

## 16. Bài tập tự kiểm tra

### Bài 1: Truy vấn chạy nhưng tỷ lệ khác

Một chỉ tiêu chia hai cột số nguyên. Engine cũ trả 2 cho 5/2, engine mới trả 2.5. Người chuyển chỉ sửa tên hàm để truy vấn biên dịch được.

Hãy xác định hợp đồng còn thiếu và cách viết/kiểm tra phù hợp. Vì sao không nên tự chọn kết quả của hệ thống cũ làm đúng trong mọi trường hợp?

### Bài 2: Khách thiếu và phép đối chiếu

Hai bảng đều có nhiều dòng `customer_id IS NULL`. Một người dùng phép so sánh null-safe để join tất cả dòng đó với nhau rồi so doanh thu theo khách.

Điều gì có thể sai dù cú pháp null-safe đúng? Cần khóa hoặc quy tắc nghiệp vụ nào trước khi join?

### Bài 3: Chuyển JSON

Nguồn cũ lưu `jsonb`, nguồn mới giữ chuỗi JSON. Một phép chuyển thay `payload ->> 'order_id'` bằng một hàm đường dẫn JSON và không thêm kiểm tra.

Hãy nêu những ca cần thử về cú pháp, hình dạng, kiểu, trường thiếu và null. Vì sao cùng trả cột text chưa đủ chứng minh tương đương?

### Bài 4: Chọn phiên bản và lọc trạng thái

Trong một ca thử riêng, thanh toán P9 có phiên bản 1 `SUCCEEDED` và phiên bản 2 `CANCELLED`; hợp đồng quy định chỉ tính những thanh toán có trạng thái hiện tại là `SUCCEEDED`.

Nếu lọc trạng thái trước `ROW_NUMBER`, kết quả sai thế nào? Đây có phải khác biệt phương ngữ cần một hàm riêng không?

### Bài 5: Đánh giá kết quả chuyển đổi

Hai engine cùng trả hai dòng và tổng 350000 cho fixture. Nhưng một bên gán 310000 vào ngày 01/05 và 40000 vào ngày 02/05.

Có đạt hợp đồng không? Những cấp đối chiếu nào phát hiện lỗi mà tổng toàn kỳ không phát hiện? Nên điều tra những yếu tố thời gian hoặc ngữ nghĩa nào?

## 17. Gợi ý tự đối chiếu

**Bài 1:** Cần xác định chỉ tiêu muốn chia nguyên hay tỷ lệ thập phân, kiểu/phạm vi đầu ra và xử lý mẫu số 0. Sau đó ép kiểu có chủ đích, kiểm tra precision/scale và các ca biên trên từng engine. Hệ thống cũ có thể đã tính sai nhu cầu từ trước; tương đương kỹ thuật phải đi cùng hợp đồng nghiệp vụ đã xác nhận.

**Bài 2:** Các dòng chưa biết khách không tự thuộc cùng một thực thể. Join có thể tạo nhiều-nhiều giữa các dòng NULL và nhân doanh thu. Cần khóa đối tượng đáng tin, phạm vi đối chiếu hoặc một quy tắc riêng cho nhóm chưa xác định; cú pháp null-safe chỉ giải quyết phép so sánh, không tạo danh tính.

**Bài 3:** Cần thử tài liệu sai cú pháp, gốc là string/array thay vì object, trường thiếu, JSON null, chuỗi rỗng, số/object tại order_id và cấu trúc lồng khác. Kiểu lưu trữ và parser có thể khác cách chấp nhận/làm mất thông tin. Cùng kiểu text đầu ra không chứng minh cùng tập giá trị và cùng phản ứng khi lỗi.

**Bài 4:** Lọc trước làm mất phiên bản 2, rồi phiên bản 1 được chọn như mới nhất trong tập còn lại, khiến P9 bị tính nhầm. Cần chọn trạng thái hiện tại trên lịch sử phù hợp rồi mới lọc. Đây là lỗi thứ tự logic, có thể xảy ra trên nhiều engine; đổi hàm không sửa được.

**Bài 5:** Không đạt: hợp đồng cần 300000 cho 01/05 và 50000 cho 02/05. Đối chiếu theo khóa ngày hoặc từng thanh toán sẽ phát hiện. Cần kiểm tra cách tạo ngày nghiệp vụ, múi giờ, kiểu timestamp, phạm vi lọc, phiên bản và phép nối; các dữ kiện chưa đủ kết luận một nguyên nhân duy nhất.

## 18. Ghi nhớ

Kiểm soát phương ngữ SQL là giữ ổn định ý nghĩa đầu ra qua những cú pháp và cơ chế thực thi khác nhau. Cần quản lý kiểu, NULL, ngày giờ, thứ tự, cấu trúc lồng, khả năng ghi bảng và cấu hình session cùng với code.

Dùng hợp đồng và fixture có kết quả chuẩn, đối chiếu schema/tập khóa/giá trị, rồi mới tối ưu theo engine. Cách làm này giúp SQL trong dbt, Spark, warehouse và lakehouse thay đổi có kiểm soát, thay vì chỉ đạt trạng thái “truy vấn đã chạy thành công”.