# Chỉ mục giải quyết vấn đề tìm dữ liệu như thế nào

Một bảng đơn hàng có vài chục triệu hàng. Người dùng mở lịch sử mua hàng và chỉ muốn xem 20 đơn gần nhất của một khách. Nếu hệ quản trị phải đọc toàn bộ bảng, kiểm tra từng hàng rồi mới trả 20 kết quả, chi phí có thể rất lớn. **Chỉ mục (index)** là cấu trúc dữ liệu phụ giúp hệ quản trị tìm những hàng phù hợp mà không phải luôn quét toàn bộ bảng.

Có thể hình dung bảng như một cuốn sách và chỉ mục như mục lục: thay vì đọc từ trang đầu đến cuối để tìm một chủ đề, ta tra mục lục để biết vị trí cần đến. Trong cơ sở dữ liệu, chỉ mục lưu các khóa tra cứu cùng thông tin định vị hàng hoặc thông tin hỗ trợ tìm kiếm. Khi câu truy vấn có điều kiện phù hợp, bộ tối ưu có thể chọn chỉ mục để tìm dữ liệu.

Tuy nhiên, **có chỉ mục không có nghĩa mọi truy vấn đều nhanh hơn**. Chỉ mục chiếm dung lượng, cần cập nhật khi dữ liệu thay đổi và có thể khiến thao tác ghi tốn kém hơn. Với bảng nhỏ hoặc truy vấn trả về phần lớn hàng, quét tuần tự đôi khi nhanh hơn đi qua chỉ mục. Thiết kế chỉ mục là bài toán cân bằng giữa **mẫu truy vấn, phân bố dữ liệu, chi phí đọc, chi phí ghi và tài nguyên vận hành**.

Bài thuộc chương **Chỉ mục** của module **DATABASE_FUNDAMENTALS**. Các ví dụ tập trung vào PostgreSQL; nguyên lý chung áp dụng cho hệ quản trị quan hệ, nhưng loại chỉ mục, cú pháp, bộ tối ưu và chi tiết vận hành có thể khác giữa PostgreSQL, MySQL, SQL Server, Oracle và các hệ khác.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vấn đề quét toàn bảng và cách chỉ mục tạo một đường truy cập dữ liệu khác.
2. Phân biệt bảng dữ liệu, khóa chỉ mục, vị trí hàng và kế hoạch thực thi truy vấn.
3. Nhận biết các kiểu truy cập như sequential scan, index scan, bitmap heap scan và index-only scan.
4. Mô tả vai trò và trường hợp sử dụng phổ biến của B-tree, Hash, GIN, GiST, SP-GiST và BRIN trong PostgreSQL.
5. Thiết kế chỉ mục đơn cột, nhiều cột, chỉ mục duy nhất, chỉ mục một phần, chỉ mục biểu thức và chỉ mục có cột INCLUDE.
6. Hiểu selectivity, thống kê, ước lượng chi phí và lý do bộ tối ưu có thể không dùng chỉ mục.
7. Dùng EXPLAIN và EXPLAIN ANALYZE để đánh giá kế hoạch truy vấn.
8. Nhận diện chi phí ghi, dung lượng, bảo trì và những lỗi thiết kế chỉ mục thường gặp.

## 2. Vấn đề khi tìm dữ liệu không có chỉ mục

Giả sử bảng orders có các cột:

| order_id | customer_id | ordered_at | status | total_amount |
|---:|---:|---|---|---:|
| 1001 | 15 | 2026-12-01 | PAID | 500000 |
| 1002 | 28 | 2026-12-02 | NEW | 250000 |
| 1003 | 15 | 2026-12-03 | PAID | 125000 |
| 1004 | 41 | 2026-12-04 | CANCELLED | 80000 |
| 1005 | 15 | 2026-12-05 | PAID | 320000 |

Một truy vấn tìm đơn của khách hàng 15:

```sql
SELECT order_id, ordered_at, status, total_amount
FROM orders
WHERE customer_id = 15;
```

Nếu không có đường truy cập phù hợp, PostgreSQL có thể chọn **quét tuần tự (sequential scan)**: đọc các trang dữ liệu của bảng, kiểm tra điều kiện customer_id = 15 trên các hàng và chỉ giữ hàng khớp.

### 2.1. Sequential scan

Quét tuần tự đọc bảng theo các trang dữ liệu. Đây không phải phương án kém hay lỗi; nó thường hiệu quả khi:

- Bảng nhỏ, số trang cần đọc ít.
- Truy vấn trả về phần lớn hàng.
- Các hàng khớp nằm rải rác khiến truy cập qua chỉ mục phải nhảy tới nhiều trang heap.
- Thống kê cho thấy quét bảng có chi phí thấp hơn.
- Bộ nhớ đệm đã có nhiều trang bảng hoặc cách truy cập tuần tự tận dụng I/O tốt.

Với bảng 100 hàng, việc đọc cả bảng đôi khi đơn giản và nhanh hơn việc đi qua cấu trúc chỉ mục rồi quay lại bảng để lấy từng hàng.

### 2.2. Vì sao bảng lớn gây tốn kém?

Nếu bảng có hàng triệu hàng và truy vấn chỉ cần 10 hàng, quét mọi trang có thể đọc lượng dữ liệu lớn hơn nhiều so với lượng kết quả cần thiết. Chi phí còn tăng nếu:

- Bảng rộng, chứa nhiều cột hoặc dữ liệu lớn.
- Truy vấn chạy thường xuyên.
- Nhiều phiên cùng đọc và cạnh tranh I/O.
- Điều kiện lọc cần được áp dụng lặp lại cho nhiều request.
- Kết quả cần sắp xếp sau khi quét.

Chỉ mục tạo một cấu trúc tra cứu riêng, giúp tìm một vùng khóa hoặc nhóm hàng ứng viên mà không cần kiểm tra toàn bộ bảng trong nhiều trường hợp.

## 3. Chỉ mục là gì và hoạt động ra sao?

**Chỉ mục** là một cấu trúc dữ liệu phụ được xây dựng từ một hoặc nhiều cột, biểu thức hoặc thông tin của hàng. Cấu trúc này cho phép hệ quản trị tra cứu các giá trị khóa và xác định vị trí dữ liệu liên quan.

Một chỉ mục thường chứa:

- **Khóa chỉ mục (index key):** giá trị hoặc tổ hợp giá trị dùng để tìm kiếm, sắp xếp hay kiểm tra duy nhất.
- **Thông tin định vị:** tham chiếu tới hàng hoặc vị trí lưu trữ của hàng theo cơ chế của hệ quản trị.
- **Cấu trúc tổ chức:** ví dụ cây cân bằng, bảng băm, cấu trúc đảo hoặc tóm tắt theo vùng dữ liệu.

Trong PostgreSQL, với chỉ mục B-tree thông thường, mục ở lá liên kết khóa với **TID (tuple identifier)** định vị phiên bản hàng trong heap. TID không phải mã nghiệp vụ của hàng; đó là thông tin nội bộ để tìm tuple trong bảng.

```mermaid
flowchart TD
    Q["Truy vấn: customer_id = 15"] --> P["Bộ tối ưu chọn kế hoạch"]
    P --> I["Tra cứu chỉ mục"]
    I --> K["Các khóa khớp và TID"]
    K --> H["Đọc hàng tương ứng trong heap"]
    H --> R["Lọc/kiểm tra điều kiện còn lại"]
    R --> O["Trả kết quả"]
```

Đây là mô hình đơn giản của một **index scan**. Tùy kiểu chỉ mục, điều kiện và kế hoạch, hệ quản trị có thể không cần đọc heap cho từng hàng, có thể gom truy cập theo bitmap hoặc thậm chí chọn quét tuần tự.

### 3.1. Chỉ mục không phải bản sao đầy đủ của bảng

Một chỉ mục không nhất thiết lưu mọi cột của hàng. Nếu truy vấn cần order_id, status và total_amount nhưng chỉ mục chỉ có customer_id, hệ quản trị thường phải tìm vị trí hàng rồi đọc heap để lấy các cột còn lại.

Một số chỉ mục có thể chứa thêm cột bằng cơ chế như INCLUDE trong PostgreSQL, tạo điều kiện cho **index-only scan** khi các điều kiện khác phù hợp. Tuy nhiên, điều đó không biến chỉ mục thành một bản sao đầy đủ và luôn mới của toàn bộ bảng.

### 3.2. Chỉ mục được duy trì cùng dữ liệu

Khi thêm, sửa hoặc xóa hàng, hệ quản trị phải duy trì những chỉ mục liên quan. Vì vậy, chỉ mục không phải tài nguyên miễn phí:

- INSERT có thể phải thêm khóa vào nhiều chỉ mục.
- UPDATE cột tham gia chỉ mục có thể phải cập nhật cấu trúc chỉ mục.
- DELETE và cập nhật tạo ra công việc dọn dẹp phiên bản cũ theo cơ chế MVCC.
- Chỉ mục chiếm dung lượng đĩa và bộ nhớ đệm.
- Nhiều chỉ mục có thể làm tăng thời gian ghi và chi phí bảo trì.

## 4. Bộ tối ưu chọn đường truy cập như thế nào?

Khi nhận truy vấn, hệ quản trị phân tích cú pháp, kiểm tra kiểu và quyền, sau đó xây dựng các kế hoạch thực thi ứng viên. **Bộ tối ưu truy vấn (query planner/optimizer)** ước lượng chi phí dựa trên thống kê và đặc điểm của truy vấn, rồi chọn kế hoạch có chi phí ước lượng thấp theo mô hình của hệ.

Với cùng một câu SQL, PostgreSQL có thể chọn:

- Sequential scan.
- Index scan.
- Index-only scan.
- Bitmap index scan kết hợp bitmap heap scan.
- Các biến thể kết hợp nhiều đường truy cập và phép nối.

### 4.1. Index scan

Một index scan thường đi qua chỉ mục để tìm khóa phù hợp, sau đó đọc các hàng tương ứng từ heap nếu cần. Nó phù hợp khi:

- Điều kiện chọn được tương đối ít hàng.
- Có chỉ mục khớp với biểu thức lọc hoặc nối.
- Các hàng kết quả không đòi hỏi quá nhiều truy cập heap rời rạc.
- Truy vấn có thể tận dụng thứ tự khóa để tránh một bước sắp xếp.

### 4.2. Bitmap index scan và bitmap heap scan

Nếu điều kiện khớp một số lượng đáng kể hàng nhưng không quá lớn để quét cả bảng, PostgreSQL có thể:

1. Dùng chỉ mục tìm các TID phù hợp.
2. Gom vị trí hàng vào bitmap.
3. Sắp xếp/nhóm việc đọc theo các trang heap.
4. Đọc các trang dữ liệu có liên quan và kiểm tra điều kiện cần thiết.

Cách này có thể giảm việc đọc heap ngẫu nhiên so với index scan từng hàng. Bitmap scan thường hữu ích khi nhiều hàng khớp hoặc nhiều chỉ mục cần kết hợp điều kiện.

### 4.3. Index-only scan

Nếu tất cả cột truy vấn cần có thể lấy từ chỉ mục, PostgreSQL có thể dùng index-only scan. Nhưng do MVCC, chỉ mục không chứa đầy đủ thông tin về khả năng hiển thị của mọi phiên bản hàng cho mọi snapshot.

PostgreSQL dùng **visibility map** để biết trang heap nào có thể được coi là all-visible. Nếu trang chưa được đánh dấu phù hợp, hệ thống vẫn phải kiểm tra heap để xác minh khả năng hiển thị. Vì vậy, kế hoạch có tên Index Only Scan vẫn có thể có Heap Fetches.

### 4.4. Khi nào quét tuần tự tốt hơn?

Giả sử truy vấn cần 80% hàng của bảng. Dùng chỉ mục có thể phải:

- Đọc nhiều khóa.
- Theo nhiều TID tới nhiều trang heap.
- Thực hiện nhiều truy cập ngẫu nhiên.
- Sau đó vẫn phải đọc phần lớn dữ liệu.

Quét tuần tự có thể đọc các trang liên tục hiệu quả hơn. Vì vậy, **bộ tối ưu không dùng chỉ mục không đồng nghĩa chỉ mục hỏng**.

### 4.5. Selectivity (độ chọn lọc)

Selectivity mô tả tỷ lệ hàng đáp ứng điều kiện lọc. Nếu điều kiện customer_id = 15 chỉ khớp 20 trong 1.000.000 hàng, điều kiện có độ chọn lọc cao theo nghĩa chỉ lấy một phần rất nhỏ. Nếu status = 'PAID' khớp 900.000 trong 1.000.000 hàng, nó lấy phần lớn dữ liệu và có thể không đáng dùng index scan đơn giản.

Không có một ngưỡng phần trăm cố định đúng cho mọi hệ. Quyết định còn phụ thuộc kích thước hàng, vị trí dữ liệu, cache, thống kê, kiểu chỉ mục, các cột cần trả về và phần còn lại của kế hoạch.

## 5. Các kiểu chỉ mục phổ biến trong PostgreSQL

PostgreSQL hỗ trợ nhiều loại access method. Chọn kiểu chỉ mục theo **phép toán cần hỗ trợ** và dạng dữ liệu, không chỉ theo tên cột.

| Kiểu | Ý tưởng | Truy vấn thường phù hợp |
|---|---|---|
| **B-tree** | Cấu trúc cây cân bằng, khóa có thứ tự | =, <, <=, >, >=, khoảng, sắp xếp |
| **Hash** | Băm khóa để tra cứu bằng nhau | So sánh bằng = |
| **GIN** | Chỉ mục đảo, một hàng có thể đóng góp nhiều khóa | Mảng, jsonb, full-text search |
| **GiST** | Cấu trúc cây tìm kiếm tổng quát, hỗ trợ toán tử theo operator class | Dữ liệu hình học, khoảng và truy vấn không gian |
| **SP-GiST** | Cây phân vùng không gian, phù hợp dữ liệu có cấu trúc phân nhánh | Một số dữ liệu hình học, prefix, phân vùng |
| **BRIN** | Tóm tắt giá trị theo vùng trang vật lý | Bảng rất lớn, dữ liệu có tương quan với thứ tự lưu |

### 5.1. B-tree: lựa chọn mặc định phổ biến

B-tree là kiểu chỉ mục mặc định khi tạo chỉ mục thông thường trong PostgreSQL. Các khóa được tổ chức có thứ tự trong cấu trúc cây cân bằng, cho phép tìm kiếm và duyệt một vùng khóa.

Ví dụ:

```sql
CREATE INDEX orders_customer_id_idx
ON orders (customer_id);
```

Hỗ trợ các truy vấn:

```sql
-- So sánh bằng.
SELECT *
FROM orders
WHERE customer_id = 15;

-- Điều kiện khoảng.
SELECT *
FROM orders
WHERE customer_id >= 100
  AND customer_id < 200;

-- Sắp xếp theo khóa.
SELECT order_id, customer_id
FROM orders
ORDER BY customer_id;
```

B-tree phù hợp cho nhiều trường hợp lọc bằng, lọc khoảng và sắp xếp. Nó cũng là nền tảng thường dùng cho khóa chính và ràng buộc duy nhất trong PostgreSQL.

### 5.2. Hash: tra cứu bằng nhau

Hash index được thiết kế cho điều kiện bằng nhau. Ví dụ:

```sql
CREATE INDEX orders_customer_hash_idx
ON orders USING HASH (customer_id);
```

Có thể hữu ích cho một số workload chỉ dùng phép so sánh =. Tuy nhiên, B-tree cũng xử lý tốt điều kiện bằng, đồng thời hỗ trợ khoảng và sắp xếp. Vì vậy, không nên mặc định Hash tốt hơn B-tree cho mọi phép bằng; cần đo bằng dữ liệu và workload thật.

Hash index không cung cấp thứ tự khóa để phục vụ ORDER BY hay các điều kiện khoảng như B-tree.

### 5.3. GIN: chỉ mục đảo cho giá trị chứa nhiều phần tử

GIN (Generalized Inverted Index) phù hợp khi một hàng chứa nhiều thành phần có thể tìm kiếm độc lập, ví dụ mảng, tài liệu jsonb hoặc vector từ khóa toàn văn.

Ví dụ bảng bài viết có danh sách nhãn:

```sql
CREATE TABLE articles (
    article_id BIGINT PRIMARY KEY,
    title TEXT NOT NULL,
    tags TEXT[] NOT NULL
);

CREATE INDEX articles_tags_gin_idx
ON articles USING GIN (tags);
```

Truy vấn tìm bài có nhãn database:

```sql
SELECT article_id, title
FROM articles
WHERE tags @> ARRAY['database'];
```

GIN lưu mối liên hệ giữa các khóa thành phần và những hàng chứa chúng. Nó rất hữu ích cho toán tử được operator class hỗ trợ, nhưng chi phí cập nhật có thể cao khi mỗi hàng đóng góp nhiều khóa. Một số thao tác cập nhật GIN có thể dùng cơ chế pending list; hiệu năng phụ thuộc cấu hình và workload.

Với jsonb, PostgreSQL có các operator class GIN khác nhau, chẳng hạn jsonb_ops và jsonb_path_ops; chúng hỗ trợ các nhóm toán tử khác nhau. Phải chọn dựa trên dạng truy vấn thực tế, không chỉ vì cột có kiểu JSON.

### 5.4. GiST: cấu trúc tổng quát cho tìm kiếm theo quan hệ

GiST (Generalized Search Tree) là một framework chỉ mục có thể hỗ trợ các kiểu dữ liệu và phép toán khác nhau thông qua operator class. Nó thường được dùng cho dữ liệu hình học, không gian và khoảng.

Ví dụ lưu khoảng thời gian:

```sql
CREATE TABLE room_reservations (
    reservation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_id BIGINT NOT NULL,
    occupied_period TSRANGE NOT NULL
);

CREATE INDEX room_reservations_period_gist_idx
ON room_reservations USING GIST (occupied_period);
```

Tìm các đặt phòng giao với một khoảng thời gian:

```sql
SELECT reservation_id, room_id, occupied_period
FROM room_reservations
WHERE occupied_period &&
      tsrange(
          TIMESTAMP '2026-12-15 09:00',
          TIMESTAMP '2026-12-15 10:00',
          '[)'
      );
```

Toán tử && của kiểu range kiểm tra hai khoảng có giao nhau hay không. Chỉ mục GiST có thể hỗ trợ điều kiện này với operator class thích hợp.

GiST không có nghĩa mọi truy vấn trên mọi kiểu dữ liệu đều tự động được tăng tốc. Hiệu quả phụ thuộc operator class, tính chất dữ liệu và phép toán được truy vấn.

### 5.5. SP-GiST: phân vùng không gian

SP-GiST (Space-Partitioned GiST) hỗ trợ các cấu trúc phân vùng như cây quad-tree, k-d tree hoặc radix tree tùy operator class. Nó có thể phù hợp với dữ liệu hình học hoặc chuỗi có cấu trúc prefix.

Đây là kiểu chuyên biệt hơn; người thiết kế thường chỉ chọn khi kiểu dữ liệu và phép toán có operator class phù hợp, và thử nghiệm cho thấy lợi ích so với các lựa chọn khác.

### 5.6. BRIN: tóm tắt theo vùng trang

BRIN (Block Range Index) lưu thông tin tóm tắt về giá trị trong các nhóm trang vật lý, thay vì lưu một mục chi tiết cho từng hàng như B-tree thông thường.

BRIN đặc biệt hữu ích khi:

- Bảng rất lớn.
- Dữ liệu được thêm theo thứ tự tương quan với cột tìm kiếm, ví dụ timestamp tăng dần.
- Truy vấn thường lọc theo khoảng trên cột đó.
- Chấp nhận chỉ mục nhỏ và việc đọc lại một số hàng ứng viên để kiểm tra chính xác.

Ví dụ bảng log được ghi theo thời gian:

```sql
CREATE TABLE event_logs (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY,
    occurred_at TIMESTAMPTZ NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB
);

CREATE INDEX event_logs_occurred_at_brin_idx
ON event_logs USING BRIN (occurred_at);
```

Truy vấn:

```sql
SELECT event_id, occurred_at, event_type
FROM event_logs
WHERE occurred_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND occurred_at <  TIMESTAMPTZ '2026-12-02 00:00:00+07';
```

Nếu thời gian sự kiện tương quan tốt với thứ tự lưu trang, BRIN có thể loại bỏ nhiều vùng trang không liên quan. Nếu dữ liệu được chèn ngẫu nhiên theo thời gian, tóm tắt mỗi vùng có thể bao phủ khoảng giá trị rất rộng và chỉ mục kém chọn lọc.

BRIN thường nhỏ hơn B-tree đáng kể nhưng có tính chất **lossy**: nó xác định vùng có thể chứa hàng phù hợp; PostgreSQL vẫn cần đọc và kiểm tra hàng để xác nhận điều kiện.

## 6. Chỉ mục đơn cột và nhiều cột

### 6.1. Chỉ mục đơn cột

Một chỉ mục đơn cột trên customer_id:

```sql
CREATE INDEX orders_customer_id_idx
ON orders (customer_id);
```

Phù hợp với các truy vấn thường lọc theo customer_id:

```sql
SELECT order_id, ordered_at
FROM orders
WHERE customer_id = 15;
```

Nếu workload chủ yếu lọc theo một cột, chỉ mục đơn có thể là lựa chọn đơn giản và dễ bảo trì.

### 6.2. Chỉ mục nhiều cột (composite index)

Giả sử ứng dụng thường hiển thị đơn của một khách theo ngày gần nhất:

```sql
SELECT order_id, ordered_at, status
FROM orders
WHERE customer_id = 15
ORDER BY ordered_at DESC
LIMIT 20;
```

Có thể tạo chỉ mục B-tree nhiều cột:

```sql
CREATE INDEX orders_customer_date_idx
ON orders (customer_id, ordered_at DESC);
```

Chỉ mục tổ chức khóa theo thứ tự customer_id, sau đó ordered_at. Nó phù hợp với truy vấn có điều kiện bằng trên khách và cần thứ tự ngày trong từng khách.

### 6.3. Thứ tự cột rất quan trọng

Với B-tree nhiều cột (a, b, c), quy tắc thực hành là:

- Điều kiện bằng trên các cột dẫn đầu thường giúp thu hẹp vùng tìm kiếm hiệu quả.
- Điều kiện khoảng trên cột tiếp theo có thể giới hạn phần cần quét.
- Điều kiện chỉ trên cột phía sau thường không khai thác cấu trúc hiệu quả như khi có điều kiện trên cột dẫn đầu.
- Thứ tự cột còn ảnh hưởng khả năng phục vụ ORDER BY.

Ví dụ chỉ mục (customer_id, ordered_at) thường phù hợp với:

```sql
WHERE customer_id = 15
  AND ordered_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
```

Nhưng truy vấn chỉ lọc ordered_at có thể không tận dụng chỉ mục này hiệu quả như một chỉ mục bắt đầu bằng ordered_at. Các phiên bản PostgreSQL mới có thể dùng skip scan trong một số phân bố dữ liệu và điều kiện phù hợp; đây không phải lý do để bỏ qua quy tắc thiết kế theo các truy vấn thực tế.

### 6.4. Không tạo mọi hoán vị cột

Nếu tạo cả (customer_id, ordered_at), (ordered_at, customer_id), (customer_id) và (ordered_at), bạn có thể tăng dung lượng và chi phí ghi đáng kể. Một chỉ mục nhiều cột có thể phục vụ một số truy vấn đơn cột dẫn đầu, nhưng không tự thay thế mọi chỉ mục đơn cột.

Hãy lấy workload thực tế làm căn cứ:

- Truy vấn nào xuất hiện thường xuyên?
- Cột nào có điều kiện bằng?
- Cột nào có điều kiện khoảng?
- Có ORDER BY hoặc LIMIT không?
- Cần những cột nào để trả kết quả?
- Một chỉ mục đã có có thể phục vụ nhiều truy vấn hay không?

## 7. Chỉ mục có thứ tự và truy vấn ORDER BY

B-tree lưu khóa có thứ tự, vì vậy có thể giúp tránh bước sort nếu thứ tự truy vấn phù hợp với thứ tự chỉ mục.

Ví dụ:

```sql
CREATE INDEX orders_customer_date_idx
ON orders (customer_id, ordered_at DESC);

SELECT order_id, ordered_at
FROM orders
WHERE customer_id = 15
ORDER BY ordered_at DESC
LIMIT 20;
```

Khi customer_id được cố định, các khóa trong vùng khách đó đã được sắp theo ordered_at DESC. PostgreSQL có thể đọc một phần đầu của vùng khóa và dừng khi đủ 20 hàng.

### 7.1. ASC, DESC và thứ tự nhiều cột

PostgreSQL có thể quét B-tree theo hai hướng. Chỉ mục (a ASC, b ASC) có thể hỗ trợ thứ tự đảo ngược tương ứng (a DESC, b DESC) bằng cách quét ngược. Nhưng thứ tự hỗn hợp như (a ASC, b DESC) có thể cần định nghĩa chỉ mục theo đúng hướng hoặc một thứ tự có thể đáp ứng bằng quét ngược.

Ví dụ:

```sql
CREATE INDEX orders_customer_date_mixed_idx
ON orders (customer_id ASC, ordered_at DESC);
```

Thiết kế thứ tự phải dựa vào ORDER BY thường dùng. Với giá trị NULL, thứ tự NULLS FIRST/NULLS LAST cũng có thể ảnh hưởng khả năng dùng thứ tự chỉ mục.

### 7.2. LIMIT có thể làm chỉ mục hữu ích hơn

Truy vấn trả 20 hàng đầu tiên có thể hưởng lợi từ chỉ mục có thứ tự vì hệ thống không cần đọc và sắp xếp mọi hàng phù hợp trước khi trả kết quả. Nhưng nếu điều kiện không chọn lọc hoặc chỉ mục không khớp thứ tự, lợi ích có thể thấp.

## 8. Chỉ mục duy nhất và ràng buộc toàn vẹn

**Unique index** bảo đảm các giá trị khóa được lập chỉ mục không trùng theo quy tắc của hệ quản trị. Nó vừa có thể hỗ trợ truy vấn vừa cưỡng chế toàn vẹn.

### 8.1. PRIMARY KEY tự tạo chỉ mục duy nhất

Trong PostgreSQL, khai báo:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL
);
```

sẽ tạo một chỉ mục duy nhất để thực thi khóa chính. Không cần tạo thêm một B-tree trùng trên customer_id chỉ để “tăng tốc tìm theo ID”.

### 8.2. UNIQUE constraint

```sql
CREATE TABLE customer_accounts (
    account_id BIGINT PRIMARY KEY,
    account_code TEXT NOT NULL UNIQUE
);
```

UNIQUE tạo cơ chế duy nhất dựa trên chỉ mục phù hợp. Trước khi tạo thêm một unique index trùng với constraint, hãy kiểm tra constraint hiện có.

Trong PostgreSQL, unique constraint mặc định coi các giá trị NULL là khác nhau cho mục đích duy nhất, nên nhiều hàng có thể có NULL ở cột unique nullable. Nếu cần coi các giá trị NULL là trùng, PostgreSQL hỗ trợ NULLS NOT DISTINCT trong các phiên bản hiện đại (PostgreSQL 15 trở lên).

### 8.3. Chỉ mục trên cột khóa ngoại

PostgreSQL tự tạo chỉ mục cho khóa chính và ràng buộc duy nhất, nhưng **không tự động tạo chỉ mục ở phía cột tham chiếu của FOREIGN KEY**.

Ví dụ:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id)
);
```

Chỉ mục trên customers.customer_id đã được tạo nhờ PK. Nhưng orders.customer_id không tự có chỉ mục chỉ vì khai báo FK.

Nếu thường xuyên nối đơn với khách, tìm đơn theo khách hoặc xóa/cập nhật hàng khách và cần kiểm tra các hàng con, hãy cân nhắc:

```sql
CREATE INDEX orders_customer_id_idx
ON orders (customer_id);
```

Không nhất thiết mọi FK đều cần index: nếu bảng nhỏ hoặc quan hệ ít được truy vấn và thao tác cha hiếm khi cần kiểm tra con, chi phí chỉ mục có thể không đáng. Hãy xét workload và kích thước bảng.

## 9. Chỉ mục một phần (partial index)

Partial index chỉ lưu những hàng thỏa một điều kiện. Nó có thể nhỏ hơn chỉ mục toàn bảng khi ứng dụng thường truy vấn một tập con có ý nghĩa.

Ví dụ, hệ thống thường tìm đơn chưa hoàn tất:

```sql
CREATE INDEX orders_open_customer_date_idx
ON orders (customer_id, ordered_at DESC)
WHERE status IN ('NEW', 'PROCESSING');
```

Truy vấn phù hợp:

```sql
SELECT order_id, ordered_at, status
FROM orders
WHERE customer_id = 15
  AND status IN ('NEW', 'PROCESSING')
ORDER BY ordered_at DESC;
```

Chỉ mục không chứa các đơn PAID hoặc CANCELLED. Nếu phần lớn truy vấn chỉ quan tâm đơn mở, chỉ mục có thể nhỏ và hiệu quả hơn chỉ mục bao gồm mọi hàng.

### 9.1. Điều kiện truy vấn phải suy ra được predicate

Bộ tối ưu chỉ có thể dùng partial index khi chứng minh điều kiện truy vấn phù hợp với điều kiện của chỉ mục. Nếu predicate quá khác hoặc bị che khuất bởi biểu thức không tương đương, chỉ mục có thể không được chọn.

Với prepared statement dùng tham số, việc chứng minh predicate có thể phức tạp hơn nếu giá trị tham số chưa biết ở thời điểm lập kế hoạch. Vì vậy, hãy thử kế hoạch trong đúng cách ứng dụng chạy truy vấn, không chỉ với literal trong cửa sổ SQL.

### 9.2. Khi nào partial index hữu ích?

- Chỉ một nhóm nhỏ hàng được truy vấn thường xuyên.
- Các hàng thuộc nhóm đó được xác định bằng predicate ổn định.
- Không cần tra cứu các hàng còn lại bằng chỉ mục này.
- Có thể giữ predicate đơn giản và thống nhất với câu truy vấn.

Partial index không phải cách bỏ qua dữ liệu hoặc thay thế ràng buộc toàn vẹn. Nếu cần bảo đảm duy nhất trong một tập con, unique partial index có thể là một công cụ hữu ích.

## 10. Chỉ mục biểu thức (expression index)

Đôi khi truy vấn tìm kiếm theo một biểu thức, không phải giá trị thô của cột. Nếu chỉ mục chỉ nằm trên cột gốc, hệ quản trị có thể không sử dụng nó cho điều kiện áp dụng hàm lên cột.

Ví dụ tìm email không phân biệt chữ hoa/chữ thường:

```sql
SELECT customer_id, email
FROM customers
WHERE LOWER(email) = LOWER('AN@example.com');
```

Có thể tạo expression index:

```sql
CREATE INDEX customers_lower_email_idx
ON customers (LOWER(email));
```

Khi biểu thức truy vấn khớp biểu thức trong chỉ mục, PostgreSQL có thể dùng chỉ mục đó.

### 10.1. Expression index có chi phí gì?

- Giá trị biểu thức phải được tính khi xây chỉ mục.
- Khi cột liên quan thay đổi, chỉ mục phải được cập nhật.
- Biểu thức phải dùng hàm/toán tử phù hợp với yêu cầu tính ổn định của PostgreSQL.
- Câu truy vấn phải thể hiện biểu thức đủ tương thích để bộ tối ưu nhận diện.
- Nếu nghiệp vụ yêu cầu chuẩn hóa email, còn cần xác định quy tắc Unicode, collation và tính duy nhất; LOWER đơn thuần không phải toàn bộ chính sách chuẩn hóa.

### 10.2. Dùng unique expression index

Nếu muốn email sau khi chuyển chữ thường là duy nhất:

```sql
CREATE UNIQUE INDEX customers_email_ci_unique_idx
ON customers (LOWER(email));
```

Trước khi tạo, cần kiểm tra dữ liệu cũ có hai email khác chữ hoa/thường nhưng cùng giá trị chuẩn hóa hay không. Nếu có, việc tạo unique index sẽ thất bại cho tới khi dữ liệu được xử lý theo quy tắc nghiệp vụ.

## 11. INCLUDE và covering index

Một số truy vấn lọc theo một cột nhưng thường trả thêm vài cột khác. PostgreSQL hỗ trợ INCLUDE để lưu thêm các cột payload trong leaf entry của B-tree mà không coi chúng là khóa sắp xếp.

Ví dụ:

```sql
CREATE INDEX orders_customer_cover_idx
ON orders (customer_id, ordered_at DESC)
INCLUDE (status, total_amount);
```

Truy vấn:

```sql
SELECT ordered_at, status, total_amount
FROM orders
WHERE customer_id = 15
ORDER BY ordered_at DESC
LIMIT 20;
```

Các cột cần đọc đã có trong chỉ mục, vì vậy truy vấn **có cơ hội** dùng index-only scan.

### 11.1. Không phải cứ INCLUDE đủ cột là không đọc heap

PostgreSQL cần xác định hàng có hiển thị theo snapshot hiện tại không. Visibility map cho biết trang heap đã all-visible hay chưa. Nếu chưa, hệ thống có thể phải truy cập heap để kiểm tra MVCC.

Do đó, xem Heap Fetches trong EXPLAIN (ANALYZE, BUFFERS) khi đánh giá index-only scan. Tần suất cập nhật và vacuum ảnh hưởng tới khả năng tận dụng index-only scan.

### 11.2. Đừng đưa mọi cột vào INCLUDE

Cột INCLUDE làm chỉ mục lớn hơn, tăng chi phí ghi và cache. Chỉ thêm các cột thật sự cần cho những truy vấn quan trọng. Không nên sao chép gần như toàn bộ bảng vào chỉ mục chỉ để cố đạt index-only scan.

## 12. LIKE, tìm kiếm chuỗi và chỉ mục

Không phải mọi điều kiện chuỗi đều dùng B-tree như nhau.

### 12.1. Tiền tố bắt đầu bằng chuỗi

Điều kiện:

```sql
SELECT customer_id, full_name
FROM customers
WHERE full_name LIKE 'An%';
```

có thể được hỗ trợ bởi B-tree trong một số collation/operator class và cấu hình phù hợp. Với locale/collation nhất định, PostgreSQL có thể cần operator class như text_pattern_ops để tối ưu so khớp tiền tố.

### 12.2. Chuỗi chứa từ bất kỳ vị trí nào

Điều kiện:

```sql
WHERE full_name LIKE '%An%'
```

thường không thể dùng B-tree thông thường để tìm hiệu quả vì không có tiền tố cố định. Nếu cần tìm kiếm chuỗi con thường xuyên, có thể xem xét extension pg_trgm cùng GIN hoặc GiST:

```sql
-- Cần quyền cài extension phù hợp.
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX customers_name_trgm_idx
ON customers USING GIN (full_name gin_trgm_ops);
```

Trigram index có thể hỗ trợ một số truy vấn LIKE, ILIKE và tìm kiếm tương tự. Chuỗi quá ngắn hoặc mẫu không có đủ trigram có thể không chọn lọc tốt; cần đo với dữ liệu thật.

### 12.3. Full-text search

Nếu cần tìm từ theo ngôn ngữ, tách từ, stemming hoặc xếp hạng tài liệu, tìm kiếm toàn văn thường phù hợp hơn LIKE. PostgreSQL cung cấp tsvector, tsquery và GIN index:

```sql
CREATE INDEX articles_search_idx
ON articles USING GIN (
    to_tsvector('simple', title)
);
```

Truy vấn minh họa:

```sql
SELECT article_id, title
FROM articles
WHERE to_tsvector('simple', title)
      @@ plainto_tsquery('simple', 'database index');
```

Cấu hình simple không thực hiện stemming theo ngôn ngữ như các cấu hình khác. Với nội dung tiếng Việt, cần đánh giá tokenizer, từ điển, chuẩn hóa dấu và chất lượng tìm kiếm; không nên mặc định cấu hình full-text tiếng Anh phù hợp.

## 13. Thiết kế chỉ mục theo truy vấn thực tế

Chỉ mục nên bắt đầu từ câu truy vấn và workload, không phải từ việc nhìn thấy một cột rồi lập chỉ mục ngay.

### 13.1. Xác định mẫu truy vấn

Ví dụ hệ thống đơn hàng có các truy vấn:

1. Tìm đơn theo order_id.
2. Xem đơn của một khách theo thời gian mới nhất.
3. Tìm đơn mở theo khách.
4. Báo cáo đơn đã thanh toán theo ngày.
5. Tìm đơn theo trạng thái và khoảng thời gian.

Có thể lập bảng:

| Truy vấn | Điều kiện lọc | Sắp xếp/nhóm | Cột cần trả |
|---|---|---|---|
| Đơn theo ID | order_id = ? | Không | customer_id, status, total_amount |
| Đơn mới nhất của khách | customer_id = ? | ordered_at DESC | order_id, status, total_amount |
| Đơn đang mở của khách | customer_id = ?, trạng thái mở | ordered_at DESC | order_id, status |
| Đơn PAID theo ngày | status = 'PAID', khoảng ngày | ordered_at | order_id, total_amount |

Từ đó mới đánh giá chỉ mục đơn, composite, partial hoặc covering.

### 13.2. Không lập chỉ mục theo cảm tính

Một cột có nhiều giá trị trùng lặp không tự động là “không nên index”. Chỉ mục trên status có thể hữu ích nếu truy vấn lọc một trạng thái hiếm; nhưng nếu một trạng thái chiếm 95% bảng, chỉ mục B-tree đơn cột có thể ít hiệu quả cho truy vấn đó.

Tương tự, một cột có nhiều giá trị khác nhau cũng không tự động cần chỉ mục nếu không có truy vấn quan trọng dùng nó.

### 13.3. Xét cả workload ghi

Một bảng có nhiều truy vấn đọc nhưng cũng nhận hàng nghìn lần ghi mỗi giây có thể không chịu được quá nhiều chỉ mục. Cần cân nhắc:

- Tần suất INSERT/UPDATE/DELETE.
- Cột nào thay đổi thường xuyên.
- Chỉ mục có được dùng thực tế không.
- Dung lượng index và cache.
- Thời gian xây dựng và bảo trì.
- Độ trễ truy vấn quan trọng mà chỉ mục giúp giảm.

## 14. Thực hành PostgreSQL: từ truy vấn đến chỉ mục

Phần này tạo bảng demo riêng. Chạy trong database thực hành trống hoặc đổi tên bảng nếu đã có đối tượng cùng tên.

### 14.1. Tạo bảng và dữ liệu

```sql
CREATE TABLE orders_index_demo (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);

INSERT INTO orders_index_demo
    (customer_id, ordered_at, status, total_amount)
SELECT
    (g % 10000) + 1,
    TIMESTAMPTZ '2026-01-01 00:00:00+00'
        + (g % 300) * INTERVAL '1 day',
    CASE
        WHEN g % 10 < 6 THEN 'PAID'
        WHEN g % 10 < 9 THEN 'NEW'
        ELSE 'CANCELLED'
    END,
    (1000 + (g % 50000))::NUMERIC(12, 2)
FROM generate_series(1, 100000) AS g;

ANALYZE orders_index_demo;
```

Dữ liệu giả lập gồm 100.000 đơn, 10.000 mã khách và ba trạng thái. Đây là dữ liệu học tập; phân bố thực tế có thể khác hoàn toàn.

### 14.2. Xem kế hoạch trước khi tạo index

```sql
EXPLAIN
SELECT order_id, ordered_at, status, total_amount
FROM orders_index_demo
WHERE customer_id = 42
ORDER BY ordered_at DESC
LIMIT 20;
```

Có thể thấy Seq Scan hoặc kế hoạch khác tùy thống kê, phiên bản, cache và chi phí ước lượng. Không nên ghi nhớ một kế hoạch cụ thể làm kết quả bắt buộc.

### 14.3. Tạo composite index

```sql
CREATE INDEX orders_demo_customer_date_idx
ON orders_index_demo (customer_id, ordered_at DESC);

ANALYZE orders_index_demo;
```

Chạy lại:

```sql
EXPLAIN
SELECT order_id, ordered_at, status, total_amount
FROM orders_index_demo
WHERE customer_id = 42
ORDER BY ordered_at DESC
LIMIT 20;
```

Bộ tối ưu có thêm một đường truy cập có thể phù hợp. Nó có thể chọn Index Scan hoặc một kế hoạch khác nếu chi phí ước lượng cho thấy lựa chọn đó tốt hơn.

### 14.4. Đo thực thi và buffer

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ordered_at, status, total_amount
FROM orders_index_demo
WHERE customer_id = 42
ORDER BY ordered_at DESC
LIMIT 20;
```

EXPLAIN ANALYZE thực thi truy vấn thật rồi báo số liệu thực tế. BUFFERS cho biết hoạt động buffer liên quan. Khi đọc kết quả, chú ý:

- Node nào được dùng: Seq Scan, Index Scan, Bitmap Heap Scan hay Index Only Scan.
- cost là ước lượng của planner, không phải số mili giây.
- actual time và rows là số đo khi chạy.
- rows ước lượng khác actual rows nhiều có thể cho thấy thống kê hoặc phân bố dữ liệu cần xem lại.
- loops cho biết node được thực hiện bao nhiêu lần.
- Buffers: shared hit/read giúp hiểu cache và đọc trang.
- Rows Removed by Filter có thể cho thấy nhiều hàng bị đọc rồi loại.
- Với Index Only Scan, xem Heap Fetches.

Kết quả phụ thuộc môi trường, cache và dữ liệu. Một lần đo không đủ để kết luận; nên chạy nhiều lần trong điều kiện có thể so sánh và kiểm tra cả tải đồng thời.

### 14.5. Partial index cho đơn đã thanh toán

```sql
CREATE INDEX orders_demo_paid_date_idx
ON orders_index_demo (ordered_at DESC)
WHERE status = 'PAID';
```

Truy vấn:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ordered_at, total_amount
FROM orders_index_demo
WHERE status = 'PAID'
  AND ordered_at >= TIMESTAMPTZ '2026-03-01 00:00:00+00'
ORDER BY ordered_at DESC
LIMIT 50;
```

Chỉ mục này có thể phù hợp vì chỉ lưu hàng PAID. Bộ tối ưu vẫn quyết định dựa trên thống kê và chi phí thực tế.

### 14.6. Covering index với INCLUDE

```sql
CREATE INDEX orders_demo_customer_cover_idx
ON orders_index_demo (customer_id, ordered_at DESC)
INCLUDE (status, total_amount);
```

Truy vấn chỉ chọn những cột có trong index:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ordered_at, status, total_amount
FROM orders_index_demo
WHERE customer_id = 42
ORDER BY ordered_at DESC
LIMIT 20;
```

Kế hoạch có thể dùng Index Only Scan khi visibility map và các điều kiện khác cho phép. Chỉ thêm INCLUDE nếu lợi ích đọc xứng đáng với kích thước index và chi phí ghi tăng thêm.

### 14.7. Dọn dữ liệu thực hành

Nếu muốn xóa toàn bộ bảng demo sau khi học:

```sql
DROP TABLE orders_index_demo;
```

Chỉ chạy câu lệnh này trên bảng demo của bài thực hành. Không chạy trên bảng nghiệp vụ thật.

## 15. EXPLAIN và cách đọc kế hoạch thực thi

EXPLAIN là công cụ cơ bản để hiểu PostgreSQL dự định thực hiện truy vấn như thế nào.

### 15.1. EXPLAIN không chạy truy vấn

```sql
EXPLAIN
SELECT *
FROM orders_index_demo
WHERE customer_id = 42;
```

Lệnh hiển thị kế hoạch dự kiến và chi phí ước lượng; nó không thực thi phần truy vấn theo cách của EXPLAIN ANALYZE.

### 15.2. EXPLAIN ANALYZE có thực thi truy vấn

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM orders_index_demo
WHERE customer_id = 42;
```

Lệnh thực sự chạy câu SELECT và đo số liệu. Với câu lệnh ghi (INSERT, UPDATE, DELETE), EXPLAIN ANALYZE **thực thi thay đổi thật**. Không chạy trên production chỉ để xem kế hoạch nếu chưa hiểu tác động; một cách kiểm tra trong môi trường kiểm soát là dùng transaction rồi rollback, nhưng vẫn phải xét trigger, sequence và tác dụng ngoài DB có thể không được hoàn tác.

### 15.3. Những node thường gặp

| Node | Ý nghĩa khái quát |
|---|---|
| Seq Scan | Đọc tuần tự bảng |
| Index Scan | Đi qua chỉ mục rồi đọc hàng cần thiết |
| Index Only Scan | Có thể trả kết quả từ index nếu visibility cho phép |
| Bitmap Index Scan | Tìm các TID phù hợp và tạo bitmap |
| Bitmap Heap Scan | Đọc heap theo bitmap, kiểm tra điều kiện |
| Sort | Sắp xếp kết quả |
| Nested Loop | Với mỗi hàng ngoài, tìm hàng phù hợp ở phía trong |
| Hash Join | Dùng bảng băm để thực hiện phép nối |
| Merge Join | Nối hai đầu vào đã được sắp theo khóa phù hợp |

Một truy vấn có thể dùng index scan ở một node nhưng vẫn tốn chi phí lớn ở node khác. Không đánh giá chỉ mục bằng việc “có thấy chữ Index” trong kế hoạch.

### 15.4. Cost không phải thời gian thực tế

Các trường cost=startup..total là đơn vị chi phí ước lượng nội bộ của planner, không phải mili giây. actual time trong EXPLAIN ANALYZE mới là thời gian đo khi thực thi lần đó, nhưng vẫn bị ảnh hưởng bởi cache, tải hệ thống, trạng thái dữ liệu và môi trường.

### 15.5. So sánh ước lượng với thực tế

Nếu planner dự đoán 100 hàng nhưng thực tế trả 100.000 hàng, lựa chọn index có thể không còn hợp lý. Hãy xem:

- Thống kê có cũ không?
- Dữ liệu có lệch phân bố hoặc tương quan giữa các cột không?
- Tham số truy vấn có làm selectivity thay đổi nhiều không?
- Có cần ANALYZE hoặc thống kê mở rộng không?
- Truy vấn có biểu thức khiến planner khó ước lượng không?

Không ép planner dùng index bằng cách thay đổi cấu hình toàn hệ thống chỉ vì một kế hoạch đơn lẻ trông không như mong đợi. Trước hết hãy hiểu nguyên nhân.

## 16. Thống kê và ANALYZE

Planner cần ước lượng số hàng đáp ứng điều kiện. PostgreSQL lưu thống kê cột như phân bố giá trị, giá trị phổ biến và histogram trong catalog thống kê.

Sau khi nạp lượng dữ liệu lớn hoặc thay đổi phân bố đáng kể, có thể chạy:

```sql
ANALYZE orders_index_demo;
```

ANALYZE thu thập thống kê mẫu để planner ước lượng cardinality. Autovacuum thường cũng có thể kích hoạt analyze theo ngưỡng cấu hình, nhưng sau một lần bulk load lớn, chạy ANALYZE chủ động có thể hữu ích.

### 16.1. Thống kê mở rộng

Một số cột có tương quan hoặc phụ thuộc lẫn nhau. Ví dụ country_code và currency_code có thể phụ thuộc đáng kể; planner nếu giả định độc lập có thể ước lượng sai kết quả của nhiều điều kiện kết hợp.

PostgreSQL hỗ trợ extended statistics cho một số dạng phụ thuộc, giá trị phổ biến đa cột hoặc tương quan:

```sql
CREATE STATISTICS orders_customer_status_stats
    (dependencies, mcv)
ON customer_id, status
FROM orders_index_demo;

ANALYZE orders_index_demo;
```

Thống kê mở rộng không phải chỉ mục và không trực tiếp tạo đường truy cập dữ liệu. Nó giúp planner **ước lượng tốt hơn** trong những truy vấn phù hợp.

## 17. Chi phí của chỉ mục

### 17.1. Dung lượng lưu trữ

Mỗi chỉ mục cần trang dữ liệu riêng. Composite index, INCLUDE nhiều cột và khóa có kích thước lớn có thể chiếm nhiều dung lượng. Nhiều chỉ mục trên cùng bảng có thể làm tăng tổng dung lượng đáng kể.

### 17.2. Chi phí INSERT

Khi thêm hàng, PostgreSQL phải cập nhật mọi chỉ mục có liên quan. Bảng có 10 chỉ mục có thể tốn công ghi nhiều hơn bảng chỉ có 1 hoặc 2 chỉ mục, đặc biệt khi các chỉ mục chứa nhiều cột.

### 17.3. Chi phí UPDATE

Nếu cập nhật cột tham gia index key hoặc INCLUDE payload, chỉ mục tương ứng có thể phải thay đổi. Việc có index trên một cột cũng có thể làm giảm cơ hội dùng HOT update trong PostgreSQL khi cột được cập nhật thuộc phạm vi chỉ mục liên quan.

Điều này không có nghĩa phải xóa hết index trên cột thường sửa; cần cân bằng lợi ích truy vấn với chi phí cập nhật.

### 17.4. Chi phí DELETE và VACUUM

DELETE tạo phiên bản hàng chết theo cơ chế MVCC; chỉ mục cũng cần được dọn phù hợp. VACUUM giúp thu hồi/đánh dấu không gian có thể tái sử dụng và duy trì thông tin visibility. Index lớn và nhiều thay đổi có thể tăng chi phí bảo trì.

### 17.5. Cân bằng đọc và ghi

| Workload | Đặc điểm | Cách tiếp cận |
|---|---|---|
| Read-heavy | Đọc nhiều, ghi ít | Có thể đầu tư thêm chỉ mục cho truy vấn quan trọng |
| Write-heavy | Ghi liên tục, đọc ít | Giữ số chỉ mục cần thiết, tránh index dư thừa |
| Mixed | Đọc và ghi đều đáng kể | Đánh giá từng index theo tổng workload |
| Append-only logs | Ghi nối tiếp, truy vấn theo thời gian | Xem xét BRIN nếu dữ liệu tương quan vật lý tốt |

## 18. Bảo trì chỉ mục

### 18.1. Theo dõi mức sử dụng

PostgreSQL cung cấp các view thống kê như pg_stat_user_indexes và pg_stat_user_tables để quan sát số lần index được dùng và hoạt động trên bảng.

Ví dụ:

```sql
SELECT
    relname AS table_name,
    indexrelname AS index_name,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
ORDER BY idx_scan DESC;
```

Các bộ đếm có thể reset và phải được diễn giải theo thời gian quan sát. idx_scan thấp không tự chứng minh chỉ mục vô dụng: có thể workload theo mùa, truy vấn hiếm nhưng quan trọng, hoặc thống kê mới bắt đầu. Không xóa index chỉ dựa trên một snapshot.

### 18.2. Xem kích thước

```sql
SELECT
    indexrelname AS index_name,
    pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
FROM pg_stat_user_indexes
ORDER BY pg_relation_size(indexrelid) DESC;
```

Dung lượng lớn không tự chứng minh index sai; phải so với số hàng, kiểu khóa, lợi ích truy vấn và chi phí ghi.

### 18.3. CREATE INDEX CONCURRENTLY

Trên bảng đang được ứng dụng ghi, CREATE INDEX thông thường có thể chặn một số thao tác ghi trong thời gian xây dựng. PostgreSQL cung cấp:

```sql
CREATE INDEX CONCURRENTLY orders_customer_date_concurrent_idx
ON orders (customer_id, ordered_at DESC);
```

CONCURRENTLY giảm mức chặn đối với thao tác ghi thông thường trong quá trình xây dựng, nhưng có thêm các giai đoạn quét/kiểm tra, tốn thời gian và tài nguyên hơn. Nó **không thể chạy bên trong transaction block**. Nếu quá trình thất bại, có thể để lại index invalid cần kiểm tra và dọn dẹp trước khi thử lại.

Đây là thao tác vận hành cần kế hoạch: đánh giá tải, dung lượng, thời gian, lock, replication lag và hành vi migration tool. Không thêm index concurrent vào migration transaction tự động mà chưa xác minh cách công cụ chạy migration.

### 18.4. REINDEX

Nếu có lý do cụ thể như index hỏng hoặc cần xây dựng lại, PostgreSQL hỗ trợ REINDEX. Không nên chạy chỉ vì nghe rằng index “cũ”. Cần xác định nguyên nhân, phiên bản, dung lượng trống và mức khóa. REINDEX CONCURRENTLY có những ràng buộc riêng và không dùng được cho mọi đối tượng/tình huống.

## 19. Những lỗi thiết kế chỉ mục thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Tạo index trên mọi cột | Tăng dung lượng và chi phí ghi | Chỉ index theo truy vấn quan trọng |
| Tạo index trùng với PK | Dư thừa cấu trúc và ghi | Nhớ PK đã tự tạo unique index |
| Chỉ nhìn tên cột, không nhìn câu truy vấn | Chọn sai thứ tự composite index | Phân tích WHERE, JOIN, ORDER BY và LIMIT |
| Composite index đặt cột sai thứ tự | Truy vấn không tận dụng được vùng khóa tốt | Ưu tiên cột lọc bằng dẫn đầu theo workload |
| Kỳ vọng B-tree tối ưu LIKE '%text%' | Truy vấn vẫn quét nhiều hàng | Cân nhắc trigram GIN/GiST hoặc full-text search |
| Ép kiểu/hàm trên cột không có expression index phù hợp | Chỉ mục cột gốc có thể không được dùng | Viết điều kiện phù hợp hoặc tạo expression index |
| Tưởng FK tự tạo index ở phía con trong PostgreSQL | JOIN/kiểm tra hàng con có thể chậm | Cân nhắc index trên cột tham chiếu |
| Tin rằng planner luôn phải dùng index | Kế hoạch có thể chậm hơn | Để planner chọn theo cost và đo thực tế |
| INCLUDE quá nhiều cột | Index phình to, ghi tốn kém | Chỉ cover truy vấn có giá trị cao |
| Không chạy ANALYZE sau bulk load | Ước lượng cardinality sai | Thu thập thống kê phù hợp |
| Dùng index BRIN cho dữ liệu ngẫu nhiên không tương quan | Tóm tắt vùng kém chọn lọc | Kiểm tra correlation và workload |
| Xóa index vì idx_scan thấp trong thời gian ngắn | Có thể làm hỏng truy vấn hiếm nhưng quan trọng | Theo dõi đủ chu kỳ và kiểm tra truy vấn |
| Xây index trên production không có kế hoạch | Tăng tải, chặn ghi hoặc thiếu dung lượng | Đánh giá và dùng CONCURRENTLY khi phù hợp |
| Coi index là thay thế constraint | Dữ liệu vẫn có thể vi phạm nghiệp vụ | Dùng PK/UNIQUE/FK/CHECK đúng mục tiêu |

## 20. Quy trình lựa chọn chỉ mục

Một quy trình thực tế có thể đi theo các bước sau:

### Bước 1. Thu thập truy vấn

Lấy những truy vấn thường chạy, truy vấn chậm và truy vấn quan trọng về nghiệp vụ. Xem cả truy vấn đọc, nối, sắp xếp, nhóm và truy vấn cập nhật.

### Bước 2. Xác định mẫu điều kiện

Với mỗi truy vấn, ghi lại:

- Điều kiện WHERE.
- Điều kiện JOIN.
- Thứ tự ORDER BY.
- GROUP BY và LIMIT.
- Cột cần trả về.
- Số hàng ước lượng cần đọc.
- Tần suất chạy và mức độ quan trọng.

### Bước 3. Chọn loại index

- B-tree cho bằng, khoảng, sắp xếp phổ biến.
- GIN cho cấu trúc chứa nhiều khóa như array/JSONB/full-text theo operator class.
- GiST/SP-GiST cho kiểu dữ liệu và phép toán chuyên biệt.
- BRIN cho bảng lớn có tương quan vật lý tốt.
- Hash chỉ khi workload equality và phép đo chứng minh phù hợp.

### Bước 4. Chọn cột và thứ tự

Với composite B-tree, xem các điều kiện bằng ở đầu, điều kiện khoảng tiếp theo, và thứ tự sắp xếp. Chỉ thêm cột INCLUDE nếu truy vấn cần và lợi ích đáng kể.

### Bước 5. Đo trước và sau

Dùng EXPLAIN, EXPLAIN (ANALYZE, BUFFERS), thống kê và dữ liệu đại diện. So sánh thời gian, buffer, số hàng thực tế và kế hoạch. Không chỉ so cost ước lượng.

### Bước 6. Đánh giá chi phí ghi

Đo insert/update/delete, dung lượng và ảnh hưởng tới cache. Một chỉ mục làm SELECT nhanh hơn nhưng làm toàn bộ workload ghi chậm hơn có thể không đáng giữ.

### Bước 7. Triển khai và theo dõi

Xây index theo cách phù hợp với tải, theo dõi trạng thái index, lỗi migration, query latency, lock và replication. Chỉ xóa index sau khi xác minh không còn truy vấn quan trọng phụ thuộc.

## 21. Bài tập tự kiểm tra

### Bài 1. Chọn đường truy cập

Một bảng có 100 hàng. Truy vấn cần trả 90 hàng. Có nên mặc định yêu cầu planner dùng index không?

**Đáp án:** Không. Sequential scan có thể rẻ hơn vì phần lớn bảng vẫn phải được đọc. Planner cần chọn theo cost.

### Bài 2. Chỉ mục cho đơn hàng của khách

Ứng dụng thường chạy:

```sql
SELECT order_id, ordered_at
FROM orders
WHERE customer_id = 15
ORDER BY ordered_at DESC
LIMIT 10;
```

**Hỏi:** Một chỉ mục B-tree nào đáng thử?

**Đáp án:** (customer_id, ordered_at DESC). Cột khách đứng đầu để lọc bằng, ngày đứng sau để hỗ trợ thứ tự trong từng khách. Cần đo với workload thật.

### Bài 3. B-tree hay GIN?

Một cột tags TEXT[] chứa nhiều nhãn trong mỗi hàng; truy vấn tìm các hàng chứa nhãn database.

**Đáp án:** GIN thường là ứng viên phù hợp cho toán tử array containment @>, với operator class phù hợp. B-tree thông thường không phải lựa chọn tự nhiên cho phép tìm thành phần trong mảng.

### Bài 4. BRIN

Một bảng log rất lớn được ghi gần như theo thứ tự thời gian và truy vấn thường lọc khoảng ngày.

**Hỏi:** Vì sao BRIN có thể phù hợp?

**Đáp án:** BRIN lưu tóm tắt theo vùng trang, nhỏ và có thể loại bỏ vùng không liên quan khi thời gian tương quan tốt với thứ tự vật lý. Nó vẫn cần kiểm tra hàng ứng viên và kém hiệu quả nếu dữ liệu thời gian phân bố ngẫu nhiên.

### Bài 5. INCLUDE

Một truy vấn lọc theo customer_id, sắp theo ordered_at, và chỉ trả status, total_amount.

**Hỏi:** Cấu trúc nào có thể hỗ trợ index-only scan?

**Đáp án:** B-tree (customer_id, ordered_at DESC) INCLUDE (status, total_amount). Index-only scan còn phụ thuộc visibility map và điều kiện thực thi; không được bảo đảm chỉ vì đã INCLUDE đủ cột.

### Bài 6. Foreign key

Trong PostgreSQL, tạo orders.customer_id REFERENCES customers(customer_id) có tự tạo index cho orders.customer_id không?

**Đáp án:** Không. PK phía customers có unique index, nhưng phía cột tham chiếu orders.customer_id không tự động có index. Cân nhắc tạo nếu workload JOIN hoặc kiểm tra hàng con cần.

### Bài 7. Partial index

Chỉ 5% đơn có trạng thái PROCESSING, và ứng dụng thường truy vấn các đơn này theo thời gian tạo.

**Đáp án:** Có thể thử partial index trên created_at với predicate WHERE status = 'PROCESSING'. Truy vấn phải có điều kiện tương thích để planner suy ra predicate của index.

### Bài 8. Expression index

Ứng dụng thường tìm email bằng LOWER(email) = LOWER($1).

**Đáp án:** Cân nhắc index trên LOWER(email). Nếu cần duy nhất sau chuẩn hóa, có thể dùng unique expression index sau khi xử lý dữ liệu trùng.

### Bài 9. Tại sao planner không dùng index?

Một bảng nhỏ có index trên status, truy vấn lấy 80% hàng.

**Đáp án:** Sequential scan có thể rẻ hơn vì index scan sẽ đọc nhiều khóa và nhiều trang heap. Chỉ mục vẫn hợp lệ; không cần ép dùng nó.

### Bài 10. Đọc EXPLAIN

EXPLAIN ANALYZE báo Index Only Scan nhưng Heap Fetches lớn.

**Hỏi:** Điều đó có nghĩa gì?

**Đáp án:** Kế hoạch dùng index-only path nhưng vẫn phải truy cập heap để xác minh visibility cho nhiều hàng. Cần xem visibility map, tần suất cập nhật, vacuum và workload.

### Bài 11. Chi phí chỉ mục

Một bảng ghi rất thường xuyên có 15 chỉ mục nhưng phần lớn không được truy vấn dùng.

**Hỏi:** Rủi ro là gì?

**Đáp án:** Tốn dung lượng, tăng chi phí INSERT/UPDATE/DELETE, cache và bảo trì. Cần kiểm tra thống kê trong một chu kỳ workload đủ dài, xác minh index nào thực sự dư thừa rồi mới loại bỏ.

### Bài 12. Đo hiệu năng

Sau khi tạo index, một truy vấn chạy nhanh hơn trong lần đo đầu tiên. Có thể kết luận index chắc chắn cải thiện production không?

**Đáp án:** Chưa. Cần đo nhiều lần với dữ liệu và cache đại diện, xem buffer, tải đồng thời, truy vấn khác và chi phí ghi. Một lần đo không đủ chứng minh lợi ích toàn workload.

## 22. Tổng kết

Chỉ mục là cấu trúc dữ liệu phụ giúp hệ quản trị tìm hàng hoặc kiểm tra điều kiện hiệu quả hơn mà không phải luôn quét toàn bộ bảng. Nó tạo thêm **đường truy cập**, còn bộ tối ưu quyết định đường nào phù hợp dựa trên thống kê, selectivity và chi phí ước lượng.

Cần nhớ các điểm chính:

- **B-tree** là lựa chọn phổ biến cho phép bằng, khoảng và sắp xếp; **Hash** tập trung vào phép bằng; **GIN, GiST, SP-GiST và BRIN** phục vụ các kiểu dữ liệu và truy vấn chuyên biệt.
- **Composite index** phải được thiết kế theo thứ tự cột và mẫu WHERE, JOIN, ORDER BY, LIMIT; không chỉ dựa trên tên cột.
- **Partial index**, **expression index** và **INCLUDE** có thể giải quyết mẫu truy vấn cụ thể, nhưng không miễn phí và cần predicate/biểu thức tương thích.
- **Planner không phải lúc nào cũng dùng index.** Quét tuần tự có thể tốt hơn khi bảng nhỏ hoặc truy vấn lấy phần lớn hàng.
- **EXPLAIN ANALYZE và BUFFERS** giúp đối chiếu ước lượng với thực tế; phải hiểu rằng EXPLAIN ANALYZE thực thi câu lệnh.
- **Mỗi index đều có chi phí ghi, dung lượng và bảo trì.** Hãy giữ những index có lợi ích rõ ràng cho workload, theo dõi chúng và loại bỏ dư thừa sau khi xác minh.

Hãy bắt đầu thiết kế từ **các truy vấn thực tế cần phục vụ**, sau đó chọn kiểu chỉ mục, thứ tự khóa và cột cần bao phủ. Đo hiệu quả trên dữ liệu đại diện và đánh giá cả đọc lẫn ghi. Chỉ mục tốt là chỉ mục giúp workload đạt yêu cầu với tổng chi phí hợp lý, không phải bảng có nhiều index nhất.

