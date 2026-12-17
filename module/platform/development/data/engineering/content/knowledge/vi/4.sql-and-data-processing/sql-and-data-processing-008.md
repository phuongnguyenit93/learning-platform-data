# Nhận diện full scan, join phình dữ liệu và tính toán dư thừa

Một truy vấn đọc hàng tỷ dòng có thể hợp lý nếu yêu cầu là tính lại toàn bộ lịch sử. Một truy vấn chỉ cần vài đơn hàng nhưng vẫn đọc phần lớn dữ liệu lại là dấu hiệu cần điều tra. Tương tự, số dòng tăng sau join có thể là chuyển mức chi tiết có chủ đích, hoặc là lỗi khiến tổng tiền sai và chi phí xử lý tăng mạnh.

Trong Data Engineering, tối ưu SQL phải giữ đúng ngữ nghĩa dữ liệu. Mục tiêu là giảm công việc không cần thiết để các pipeline thu thập và biến đổi, kho dữ liệu hoặc lakehouse đáp ứng nhu cầu với chi phí và độ trễ phù hợp. dbt giúp quản lý các mô hình; Spark và các engine SQL thực hiện tính toán; điều phối, kiểm tra chất lượng, lineage và DataOps giúp phát hiện thay đổi và vận hành ổn định. Không thành phần nào tự chứng minh rằng một truy vấn đang đọc hoặc tính đúng phạm vi.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt full scan cần thiết với đọc dữ liệu vượt phạm vi cần dùng.
- Nhận diện dấu hiệu lọc không được đẩy xuống, không loại được phân vùng hoặc đọc quá nhiều cột.
- Dự đoán số dòng join và tìm fan-out theo khóa.
- Giải thích vì sao dùng `DISTINCT` sau join không phải cách sửa mọi lỗi phình dữ liệu.
- Nhận diện scan lặp, tổng hợp lặp và tính lại lịch sử không cần thiết.
- Đánh giá phương án sửa bằng tính đúng, kế hoạch và số đo thực thi có cùng điều kiện.

## 2. Ba dạng vấn đề có thể xuất hiện cùng nhau

| Vấn đề | Dấu hiệu | Hậu quả |
|---|---|---|
| Đọc dư thừa | Cần một ngày nhưng đọc nhiều tháng; chỉ dùng vài cột nhưng lấy cả bản ghi | Tăng I/O, byte quét và chi phí |
| Join phình dữ liệu | Nhiều dòng cùng khóa ở hai phía; số dòng sau join tăng ngoài dự kiến | Tăng bộ nhớ, shuffle, thời gian và có thể sai chỉ số |
| Tính toán dư thừa | Cùng tập dữ liệu bị đọc hoặc tổng hợp nhiều lần; lịch sử cũ bị tính lại thường xuyên | Tăng công việc và thời gian chạy |

Một lỗi mức chi tiết có thể gây cả ba. Ví dụ, join chi tiết hàng và lịch sử thanh toán tạo rất nhiều dòng, sau đó truy vấn phải sort để `DISTINCT`, rồi tiếp tục tổng hợp lại. Tối ưu tài nguyên trước khi sửa quan hệ có thể chỉ làm truy vấn sai chạy nhanh hơn.

Trình tự hữu ích là: hiểu đầu ra cần gì, xác nhận mức chi tiết và phạm vi, đọc kế hoạch, đo công việc thực tế rồi chọn thay đổi.

## 3. Full scan không tự động là lỗi

### 3.1. Full scan có thể có nghĩa khác nhau theo hệ thống

Trong cơ sở dữ liệu lưu theo hàng, một kế hoạch quét tuần tự có thể đọc phần lớn hoặc toàn bộ bảng. Trong hệ phân tích dạng cột, một lần scan có thể chỉ đọc một số cột, phân vùng, tệp hoặc khối đã được chọn.

Cần xem:

- Đã đọc bao nhiêu phân vùng, tệp hoặc khối so với tổng số?
- Những cột nào được đọc?
- Byte đọc vật lý, byte quét tính phí và dữ liệu giải nén là các số đo nào?
- Bao nhiêu dòng qua bộ lọc và bao nhiêu dòng bị loại?
- Bộ lọc được áp dụng tại nguồn đọc hay sau một bước trung gian?

Tên node `Scan` trong kế hoạch chưa đủ để kết luận đang đọc tất cả dữ liệu. Ngược lại, một truy vấn trả 10 dòng vẫn có thể phải đọc rất nhiều dữ liệu trước đó.

### 3.2. Khi quét rộng có thể hợp lý

- Tính lại toàn bộ lịch sử theo một quy tắc mới.
- Đối soát trên toàn bộ một phạm vi đã được yêu cầu.
- Truy vấn cần phần lớn dữ liệu và đọc tuần tự hiệu quả hơn nhiều lần truy cập rời rạc.
- Bảng rất nhỏ, chi phí lập kế hoạch hoặc truy cập chỉ mục không mang lại lợi ích.
- Engine dạng cột đọc ít cột và có cách quét phù hợp với tải phân tích.

Không nên đặt mục tiêu “không còn full scan” cho mọi truy vấn. Câu hỏi đúng là liệu lượng dữ liệu phải đọc có phù hợp với câu hỏi và cách tổ chức dữ liệu hay không.

## 4. Những nguyên nhân khiến scan đọc quá nhiều

### 4.1. Bộ lọc không khớp cách tổ chức dữ liệu

Giả sử cần đơn của một ngày nghiệp vụ, nhưng dữ liệu phân vùng theo thời điểm UTC. Cần chuyển ngày nghiệp vụ thành các ranh giới instant phù hợp; một ngày địa phương có thể chạm hai ngày UTC.

Ví dụ SQL dưới đây dùng PostgreSQL để làm rõ kiểu thời gian:

```sql
SELECT order_id, customer_id, order_amount
FROM orders
WHERE ordered_at >= TIMESTAMPTZ '2025-04-30 17:00:00+00'
  AND ordered_at <  TIMESTAMPTZ '2025-05-01 17:00:00+00';
```

Khoảng trên lấy ngày 01/05/2025 tại `Asia/Ho_Chi_Minh`. Trong nền tảng phân vùng bằng một cột ngày riêng, có thể cần thêm điều kiện trên cột phân vùng đúng với phạm vi này. Điều kiện hỗ trợ pruning không thay thế ranh giới nghiệp vụ chính xác.

### 4.2. Hàm trên cột và ép kiểu ngầm

Cách viết sau có thể khiến chỉ mục thông thường trên `ordered_at` khó được dùng để lọc phạm vi trong một số kế hoạch:

```sql
WHERE (ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
      = DATE '2025-05-01'
```

So sánh trực tiếp với hai ranh giới thường dễ biểu đạt phạm vi đọc hơn. Tuy nhiên, engine có thể hỗ trợ biến đổi bộ lọc, chỉ mục biểu thức hoặc cơ chế khác. Phải xem kế hoạch, không khẳng định mọi hàm trên cột luôn gây full scan.

Ép kiểu khóa hoặc so sánh cột số với tham số chữ cũng có thể gây chuyển đổi trên nhiều dòng, làm khác ngữ nghĩa hoặc giảm khả năng dùng cấu trúc truy cập. Nên thống nhất kiểu tại giao diện dữ liệu và dùng tham số có kiểu phù hợp.

### 4.3. Đọc các cột không cần thiết

`SELECT *` có thể kéo theo chuỗi lớn, JSON hoặc các cột không dùng ở đầu ra. Trên engine dạng cột, chọn đúng cột giúp hạn chế dữ liệu cần đọc và truyền qua các bước, nếu optimizer chưa tự loại được.

Không phải cứ viết `SELECT *` ở một CTE là toàn bộ cột chắc chắn được đọc: optimizer có thể loại cột thừa. Nhưng danh sách cột rõ giúp kiểm soát giao diện và tránh đầu ra thay đổi khi nguồn thêm trường.

### 4.4. Bộ lọc đặt quá muộn hoặc bị ngăn tối ưu

Một số phép tính, UDF, ranh giới nguồn ngoài hoặc cách materialize có thể ngăn đẩy bộ lọc xuống nơi đọc. Khi đó hệ thống đọc nhiều dữ liệu rồi mới loại.

Lọc sớm thường hữu ích nếu giữ nguyên nghĩa. Không được tùy tiện di chuyển điều kiện qua outer join, tổng hợp hoặc phép tính cửa sổ: kết quả có thể thay đổi. Cần chứng minh tương đương trước khi tối ưu vị trí bộ lọc.

### 4.5. Tổ chức tệp hoặc thống kê không phù hợp

Quá nhiều tệp nhỏ có thể làm chi phí lập kế hoạch, mở tệp và metadata tăng. Phân vùng quá thô có thể khiến đọc nhiều dữ liệu; phân vùng quá chi tiết có thể tạo gánh nặng quản lý. Thống kê cũ hoặc không đại diện có thể làm optimizer ước lượng sai số dòng.

Với lakehouse, gộp tệp và bảo trì bảng cần dùng cơ chế được hỗ trợ. Với warehouse hoặc cơ sở dữ liệu, cần xem cách nền tảng tổ chức dữ liệu và thu thập thống kê. Không áp một quy tắc số lượng phân vùng hay kích thước tệp cố định cho mọi nguồn và tải.

### 4.6. LIMIT không bảo đảm đọc ít

`LIMIT 10` có thể dừng sớm trong một số kế hoạch. Nhưng nếu cần sort, tổng hợp, `DISTINCT` hoặc xác định top theo một giá trị tính toán, engine có thể phải đọc và xử lý phạm vi lớn trước khi trả 10 dòng.

Muốn lấy mẫu hoặc kiểm tra nhanh, hãy hiểu cơ chế lấy mẫu của nền tảng. Không dùng số dòng trả về làm đại diện cho byte đã quét.

## 5. Join phình dữ liệu: phân tích bằng mức chi tiết và khóa

### 5.1. Công thức fan-out theo khóa

Nếu một giá trị khóa xuất hiện `m` lần bên trái và `n` lần bên phải, inner join theo khóa có thể tạo `m × n` cặp cho khóa đó.

Số dòng tăng có thể đúng, chẳng hạn từ một đơn sang nhiều dòng hàng. Nó trở thành lỗi khi đầu ra đáng lẽ một dòng/đơn nhưng truy vấn giữ nhiều dòng và tiếp tục cộng giá trị đầu đơn.

Trước mỗi join, ghi:

```text
Bên trái: một dòng đại diện cho gì, khóa nào duy nhất?
Bên phải: một dòng đại diện cho gì, khóa nào duy nhất?
Điều kiện nối: có đủ phạm vi khóa và điều kiện hiệu lực không?
Đầu ra: muốn giữ mức chi tiết nào?
```

### 5.2. Những nguyên nhân hay gặp

- Thiếu một phần khóa ghép như chi nhánh, nguồn hoặc vùng.
- Join đơn hàng với cả dòng hàng và các lần thanh toán mà không tổng hợp từng nhánh.
- Join bảng chiều có lịch sử nhưng không chọn phiên bản có hiệu lực.
- Trùng khóa do nạp lại hoặc dữ liệu nguồn vi phạm hợp đồng.
- Điều kiện join theo khoảng thời gian bị chồng lấn.
- Thiếu điều kiện nối, tạo tích Descartes.

Một join nhiều-nhiều có thể là yêu cầu đúng. Khi đó cần mô hình phân bổ hoặc quy tắc rõ để chỉ số không bị hiểu sai. Không tự thêm `DISTINCT` chỉ vì thấy nhiều dòng.

## 6. Ví dụ: hai nhánh chi tiết nhân lẫn nhau

### 6.1. Dữ kiện

Ví dụ có ba bảng đã được chốt cùng phạm vi. Tiền dùng VND. Các giá trị trong bộ dữ kiện đều đã biết.

`orders` — một dòng/đơn:

| `order_id` | `order_amount` |
|---:|---:|
| 101 | 100.000 |
| 102 | 200.000 |

`order_items` — một dòng/dòng hàng:

| `order_id` | `line_no` | `line_amount` |
|---:|---:|---:|
| 101 | 1 | 60.000 |
| 101 | 2 | 40.000 |
| 102 | 1 | 200.000 |

`payment_attempts` — một dòng/lần thử thanh toán:

| `order_id` | `attempt_id` | `status` | `amount` |
|---:|---|---|---:|
| 101 | P1 | failed | 100.000 |
| 101 | P2 | settled | 100.000 |
| 102 | P3 | settled | 200.000 |

`settled` trong bài biểu thị khoản thanh toán được tính. Một lần thử thất bại không đóng góp tiền đã thanh toán. Ví dụ không có trả tiền, hoàn tiền hoặc nhiều loại tiền tệ.

### 6.2. Truy vấn có vẻ tiện nhưng sai mức chi tiết

```sql
SELECT
    SUM(o.order_amount) AS order_amount,
    SUM(i.line_amount) AS item_amount,
    SUM(CASE
        WHEN p.status = 'settled' THEN p.amount
        ELSE 0
    END) AS settled_amount
FROM orders AS o
JOIN order_items AS i
    ON i.order_id = o.order_id
JOIN payment_attempts AS p
    ON p.order_id = o.order_id;
```

Đơn 101 có 2 dòng hàng và 2 lần thử thanh toán, tạo 4 dòng. Đơn 102 tạo 1 dòng. Tổng đầu ra trung gian là 5 dòng:

| Đơn | Dòng hàng | Lần thử |
|---:|---:|---|
| 101 | 1 | P1 |
| 101 | 1 | P2 |
| 101 | 2 | P1 |
| 101 | 2 | P2 |
| 102 | 1 | P3 |

Kết quả truy vấn:

- Tổng giá trị đầu đơn: `4 × 100.000 + 200.000 = 600.000 VND`.
- Tổng dòng hàng: `2 × (60.000 + 40.000) + 200.000 = 400.000 VND`.
- Tổng thanh toán `settled`: `2 × 100.000 + 200.000 = 400.000 VND`.

Trong khi tổng đúng ở từng bảng theo quy tắc bài đều là **300.000 VND**. Truy vấn không chỉ tốn công; nó tạo ba chỉ số sai.

### 6.3. Lọc thanh toán thành công chưa sửa hết lỗi

Nếu đưa `p.status = 'settled'` vào điều kiện join, đơn 101 còn 2 dòng do hai dòng hàng, đơn 102 còn 1 dòng. Giá trị đầu đơn vẫn bị nhân: `2 × 100.000 + 200.000 = 400.000 VND`.

Lọc có thể giảm fan-out nhưng không sửa mức chi tiết cần thiết. `SUM(DISTINCT o.order_amount)` cũng không đúng tổng quát: hai đơn khác nhau có cùng giá trị vẫn phải được tính riêng.

## 7. Sửa quan hệ trước khi tối ưu tài nguyên

### 7.1. Tổng hợp từng nhánh về cùng mức chi tiết

```sql
WITH item_totals AS (
    SELECT
        order_id,
        COUNT(*) AS item_count,
        SUM(line_amount) AS item_amount
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(CASE
            WHEN status = 'settled' THEN amount
            ELSE 0
        END) AS settled_amount
    FROM payment_attempts
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_amount,
    i.item_count,
    i.item_amount,
    COALESCE(p.settled_amount, 0) AS settled_amount
FROM orders AS o
LEFT JOIN item_totals AS i
    ON i.order_id = o.order_id
LEFT JOIN payment_totals AS p
    ON p.order_id = o.order_id
ORDER BY o.order_id;
```

Mỗi nhánh tổng hợp có một dòng/đơn. Join trở thành nhiều-một từ phía đơn nếu `orders.order_id` duy nhất và các tổng hợp đúng phạm vi. Đầu ra có hai dòng, tổng mỗi loại tiền là 300.000 VND theo dữ kiện.

`COALESCE` ở đây biểu diễn “không có lần thanh toán settled trong tập dữ liệu đầy đủ của phạm vi” thành 0. Nếu dữ liệu thanh toán chưa đầy đủ hoặc giá trị thanh toán bị thiếu, không được tự coi đó là 0. Cần thêm kiểm tra và trạng thái đầy đủ.

Nếu chỉ cần tổng của đầu đơn, không cần join các bảng khác. Nếu cần nhiều loại chỉ số nhưng không cần cùng một dòng chi tiết, các phép tổng hợp độc lập có thể phù hợp hơn. Chọn cách biểu đạt theo đầu ra thực sự cần.

### 7.2. Dùng EXISTS khi chỉ cần kiểm tra tồn tại

Muốn tìm các đơn có ít nhất một lần thanh toán `settled` mà vẫn giữ một dòng/đơn:

```sql
SELECT
    o.order_id,
    o.order_amount
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM payment_attempts AS p
    WHERE p.order_id = o.order_id
      AND p.status = 'settled'
);
```

`EXISTS` không ghép mọi lần thanh toán vào đầu ra. Nó diễn đạt trực tiếp câu hỏi tồn tại và tránh việc join rồi `DISTINCT` để bỏ những dòng vừa tạo ra. Optimizer có thể chọn nhiều kế hoạch; lợi ích ngữ nghĩa là rõ ràng ngay cả trước khi đo tốc độ.

### 7.3. Kiểm tra duy nhất và phạm vi hiệu lực

Trước khi coi một bảng là phía một của join, kiểm tra khóa kỳ vọng:

```sql
SELECT customer_id, COUNT(*) AS row_count
FROM customer_current
GROUP BY customer_id
HAVING COUNT(*) > 1;
```

Nếu bảng chứa lịch sử, nhiều dòng/khách hàng có thể đúng. Khi đó cần điều kiện hiệu lực tương ứng sự kiện và bảo đảm các khoảng không chồng lấn ngoài thiết kế. Không xóa các phiên bản bằng `DISTINCT` rồi coi đó là sửa dữ liệu.

## 8. Nhận diện tính toán dư thừa

### 8.1. Nhiều lần đọc cùng bảng cho các chỉ số tương tự

Ba truy vấn con riêng đếm đơn `paid`, đơn `canceled` và đơn thiếu giá trị có thể khiến cùng bảng bị đọc nhiều lần, tùy kế hoạch. Có thể diễn đạt bằng một lần tổng hợp có điều kiện:

```sql
SELECT
    order_date,
    SUM(CASE WHEN status = 'paid' THEN 1 ELSE 0 END)
        AS paid_count,
    SUM(CASE WHEN status = 'canceled' THEN 1 ELSE 0 END)
        AS canceled_count,
    SUM(CASE WHEN order_amount IS NULL THEN 1 ELSE 0 END)
        AS missing_amount_count
FROM orders
WHERE order_date >= DATE '2025-05-01'
  AND order_date <  DATE '2025-06-01'
GROUP BY order_date;
```

Cần xác nhận các chỉ số có cùng phạm vi và mức chi tiết. Nếu mỗi chỉ số dùng thời điểm chốt khác nhau, gộp chỉ để giảm scan có thể làm thay đổi nghĩa.

### 8.2. CTE được tham chiếu nhiều lần

CTE giúp tổ chức mã, nhưng không tự bảo đảm kết quả được tính một lần và dùng lại. Tùy engine, CTE có thể được inline, materialize hoặc xử lý theo điều kiện cụ thể.

Nếu cùng phép biến đổi nặng thực sự được dùng nhiều lần, có thể cân nhắc vật hóa, cache hoặc mô hình dùng chung. Phải tính cả chi phí ghi, lưu, làm mới, quản lý quyền và nguy cơ dữ liệu cũ. Dùng bảng trung gian cho mọi biểu thức nhỏ có thể tạo thêm công việc hơn lợi ích đạt được.

### 8.3. Tổng hợp hoặc sort nhiều lần

Một chuỗi truy vấn có thể sort để chọn một dòng, sort lại để tổng hợp, rồi sort toàn bộ trước khi ghi dù người dùng không cần thứ tự vật lý đó. `DISTINCT` dư thừa cũng có thể tạo thêm bước trao đổi hoặc sắp xếp.

Chỉ bỏ thao tác khi có bằng chứng không cần theo ngữ nghĩa. Nếu `DISTINCT` đang che bản sao ngoài dự kiến, bỏ nó sẽ làm lỗi lộ ra nhưng chưa sửa nguyên nhân. Cần xử lý nguồn bản sao hoặc mức chi tiết.

### 8.4. Tính lại lịch sử không thay đổi

Một pipeline mỗi giờ đọc lại toàn bộ hai năm dữ liệu có thể làm nhiều công việc dư thừa nếu thay đổi chỉ tác động phạm vi nhỏ. Xử lý tăng dần có thể giảm dữ liệu đọc và ghi.

Tuy nhiên, phạm vi thay đổi không luôn bằng “dòng mới”. Cập nhật đơn cũ, sửa bảng tham chiếu, dữ liệu trễ hoặc thay logic có thể làm kết quả lịch sử đổi. Thiết kế tăng dần cần biết những đầu ra nào bị ảnh hưởng, cách phản ánh xóa, chống trùng và nạp bù.

Một `WHERE updated_at > mốc_cũ` không tự bảo đảm đủ dữ liệu. Cần kiểm tra semantics tiến độ của nguồn. Giảm scan bằng cách bỏ qua thay đổi hợp lệ là làm sai kết quả, không phải tối ưu.

### 8.5. UDF, parse và chuyển đổi lặp

Cùng một JSON lớn có thể bị parse nhiều lần; cùng một chuỗi được chuẩn hóa ở nhiều mô hình; một UDF đắt được gọi trên những dòng cuối cùng bị loại. Có thể tách bước chuẩn hóa dùng chung hoặc lọc phạm vi trước khi tính nếu giữ nguyên nghĩa.

Không giả định viết cùng biểu thức một lần trong CTE chắc chắn khiến engine chỉ tính một lần. Dùng kế hoạch và metric để xác định thực tế. Nếu tạo cột chuẩn hóa hoặc bảng trung gian, cần có hợp đồng và quy trình làm mới rõ ràng.

## 9. Đọc kế hoạch thực thi và số đo

### 9.1. Những câu hỏi nên trả lời từ kế hoạch

1. Dữ liệu được đọc từ đâu và phạm vi nào?
2. Bộ lọc áp ở bước nào, đã loại được phân vùng hoặc cột không?
3. Ước lượng bao nhiêu dòng trước và sau từng join?
4. Số dòng thực tế khác ước lượng ở đâu?
5. Có bước sort, hash, trao đổi dữ liệu hoặc ghi tạm lớn không?
6. Cùng một nguồn hoặc phép tính có xuất hiện nhiều lần không?
7. Thời gian chủ yếu ở đọc, tính toán, chờ hay ghi?

Một node có thời gian lớn có thể đang chờ dữ liệu từ trước đó. Cách tính thời gian, số vòng lặp và giá trị cộng dồn phụ thuộc công cụ; không cộng mọi con số trong cây một cách máy móc.

### 9.2. Ước lượng và thực tế không giống nhau

Trong PostgreSQL, có thể xem kế hoạch ước lượng:

```sql
EXPLAIN
SELECT order_id, order_amount
FROM orders
WHERE order_date = DATE '2025-05-01';
```

Để lấy số đo thực thi cho một câu `SELECT` trong môi trường phù hợp:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, order_amount
FROM orders
WHERE order_date = DATE '2025-05-01';
```

`ANALYZE` trong câu lệnh trên thực sự chạy truy vấn; nó không chỉ hiển thị một dự đoán. Khối lượng đọc và tải tạo ra vẫn là công việc thật. Các engine warehouse hoặc Spark có cách hiển thị kế hoạch và hồ sơ thực thi riêng; cần đọc đúng ý nghĩa metric của chúng.

Nếu optimizer ước lượng một join trả rất ít dòng nhưng thực tế trả nhiều hơn nhiều lần, hãy điều tra khóa, phân bố và thống kê. Cập nhật thống kê có thể cải thiện lựa chọn kế hoạch, nhưng không sửa một join sai nghĩa.

### 9.3. Dùng số đo có thể so sánh

Một lần chạy nhanh hơn có thể do cache, dữ liệu ít hơn hoặc tài nguyên rảnh hơn. Khi so trước/sau, cần giữ hoặc ghi:

- Phiên bản và phạm vi dữ liệu.
- Tham số, mốc chốt và mức đồng thời.
- Cấu hình tài nguyên, engine và phiên bản logic.
- Trạng thái cache hoặc điều kiện môi trường có ảnh hưởng.
- Byte đọc, số dòng qua bước chính, dữ liệu trao đổi và ghi tạm.
- Thời gian đầu cuối, phân vị nếu có nhiều lần đo và chi phí liên quan.

Không cần lặp vô hạn khi đã có bằng chứng đủ cho quyết định. Nhưng một kết quả duy nhất trong điều kiện khác nhau không đủ để quy toàn bộ chênh lệch cho cách viết SQL.

## 10. Quy trình xử lý một truy vấn chậm hoặc đắt

### Bước 1: Xác nhận đầu ra và bất biến

Nêu một dòng đầu ra đại diện cho gì, các khóa, phạm vi và chỉ số phải giữ. Giữ kết quả đối chiếu hoặc fixture đại diện để phát hiện thay đổi nghĩa.

### Bước 2: Tìm công việc lớn nhất

Xem scan, join, sort, tổng hợp, shuffle, ghi và các bước lặp. Phân biệt nút nghẽn chính với bước chỉ xuất hiện trong kế hoạch nhưng không đáng kể.

### Bước 3: Điều tra nguyên nhân

Nếu đọc quá rộng, xem phạm vi, cột, bộ lọc và tổ chức dữ liệu. Nếu join tăng mạnh, xem cardinality và khóa. Nếu tính lặp, xem các tham chiếu và cách materialize. Nếu trạng thái hoặc một phân vùng rất lớn, xem skew và dữ liệu đến trễ.

### Bước 4: Chọn thay đổi nhỏ có cơ sở

Ví dụ: chuyển bộ lọc sang ranh giới có kiểu rõ, tổng hợp từng nhánh trước join, thay join bằng `EXISTS`, hợp nhất tổng hợp có điều kiện hoặc vật hóa một phần thực sự được dùng lại.

### Bước 5: Xác nhận tính đúng rồi so công việc

So khóa, số dòng và giá trị quan trọng trong cùng phạm vi; kiểm tra dữ liệu thiếu và các trường hợp biên. Sau đó xem kế hoạch, byte, thời gian và chi phí. Một truy vấn trả ít dữ liệu hơn vì bỏ sót không được tính là cải thiện.

### Bước 6: Đưa vào vận hành

Ghi lý do thay đổi, điều kiện thử và giới hạn. Với dbt, kiểm tra các mô hình phụ thuộc và cấu hình materialization. Với Spark, xem dữ liệu trao đổi, skew và tài nguyên theo tác vụ. Metric và lineage giúp nhận ra khi nguồn hoặc tải thay đổi làm hiệu quả tối ưu không còn như trước.

## 11. Bài tập phân tích

### 11.1. Đề bài

Xét hai tình huống độc lập.

**A — Join hai nhánh.** Trong một phạm vi đã chốt có 1.000 đơn. Mỗi đơn có đúng 5 dòng hàng và đúng 2 lần thử thanh toán. Giả sử khóa đơn duy nhất ở bảng đầu đơn, mọi khóa khớp và chưa có bộ lọc. Truy vấn join trực tiếp cả hai bảng chi tiết rồi cộng giá trị đầu đơn.

**B — Scan phạm vi.** Một bảng được lưu trong 120 phân vùng ngày UTC, mỗi phân vùng tương đương 2 GB dữ liệu theo số đo quét đang dùng trong bài. Một truy vấn chỉ cần một ngày nghiệp vụ tại `Asia/Ho_Chi_Minh`, nhưng hồ sơ thực thi cho biết đọc cả 120 phân vùng. Nếu xác định đúng ranh giới, ngày nghiệp vụ đang xét chạm đúng 2 phân vùng UTC, mỗi phân vùng vẫn phải đọc đủ 2 GB theo giả định đơn giản của bài. Chưa có thêm khả năng loại cột hoặc khối được tính trong mô hình.

Trả lời:

1. Ở A, có bao nhiêu dòng sau join? Giá trị của mỗi đơn bị lặp bao nhiêu lần?
2. Đưa bộ lọc để chỉ giữ một lần thanh toán hợp lệ cho mỗi đơn đã đủ để giữ mức một dòng/đơn chưa?
3. Đề xuất cách sửa để đầu ra một dòng/đơn mà vẫn có tổng dòng hàng và thanh toán.
4. Ở B, byte quét trước và sau theo mô hình là bao nhiêu? Tỷ lệ giảm là bao nhiêu?
5. Vì sao không thể suy trực tiếp tỷ lệ giảm thời gian chạy bằng tỷ lệ giảm byte?
6. Nêu ba bằng chứng cần kiểm tra để biết việc sửa không làm sai phạm vi nghiệp vụ.

### 11.2. Phần tự đối chiếu

**Câu 1:** Mỗi đơn tạo `5 × 2 = 10` dòng; toàn bộ join tạo `1.000 × 10 = 10.000` dòng. Giá trị đầu đơn xuất hiện 10 lần. Nếu cộng trực tiếp, tổng giá trị đầu đơn bị nhân 10 trong đúng các giả định của đề.

**Câu 2:** Chưa đủ. Mỗi đơn còn 5 dòng do dòng hàng. Giá trị đầu đơn vẫn bị lặp 5 lần. Bộ lọc thanh toán giảm công việc nhưng chưa đưa kết quả về mức đơn.

**Câu 3:** Tổng hợp dòng hàng về một dòng/đơn, tổng hợp hoặc chọn dữ liệu thanh toán theo đúng quy tắc về một dòng/đơn, rồi join với bảng đầu đơn. Kiểm tra khóa duy nhất của từng đầu vào sau tổng hợp và đầu ra. Nếu chỉ cần biết có thanh toán hợp lệ, dùng `EXISTS` thay vì đưa các dòng thanh toán vào đầu ra.

**Câu 4:**

```text
Trước = 120 × 2 = 240 GB
Sau   =   2 × 2 =   4 GB
Giảm  = 236 GB
Tỷ lệ giảm = 236 / 240 × 100% ≈ 98,33%
```

Đây là ước lượng theo ranh giới số đo và giả định đã cho. Không gọi nó là dung lượng vật lý tiết kiệm vì bài không xóa dữ liệu lưu trữ.

**Câu 5:** Thời gian còn gồm khởi tạo, lập kế hoạch, CPU, join, shuffle, ghi, đồng thời và chờ tài nguyên. Cache và mức song song cũng ảnh hưởng. Giảm 98,33% byte quét không tự bảo đảm giảm 98,33% thời gian hay tổng chi phí.

**Câu 6:** Kiểm tra ranh giới instant đúng ngày/múi giờ; sự kiện đúng mốc bắt đầu và kết thúc; đối chiếu tập khóa và chỉ số với phạm vi tham chiếu. Xác nhận hai phân vùng UTC chỉ là phạm vi đọc hỗ trợ; vẫn có điều kiện instant chính xác để loại phần nằm ngoài ngày nghiệp vụ.

## 12. Câu hỏi tự kiểm tra

- Vì sao một quét tuần tự có thể hợp lý hơn dùng chỉ mục?
- Số dòng đầu ra ít có thể cùng tồn tại với byte quét rất lớn như thế nào?
- Nếu join tăng từ 1 triệu lên 20 triệu dòng, cần biết gì trước khi kết luận đó là lỗi?
- Khi nào CTE hoặc cache có thể giảm tính toán, và khi nào tạo thêm chi phí?
- Vì sao thống kê tốt hơn không sửa được chỉ số sai do quan hệ nhiều-nhiều?
- Khi chuyển sang tăng dần, những loại thay đổi lịch sử nào có thể khiến chỉ đọc dòng mới là không đủ?

Tối ưu phép biến đổi cần giảm đúng công việc dư thừa trong khi giữ nguyên phạm vi và nghĩa của dữ liệu. Khi scan, cardinality và các bước lặp được giải thích bằng bằng chứng, Data Engineer có thể sửa nguyên nhân, đo cải thiện và vận hành pipeline với chi phí phù hợp hơn.