# Lưu trữ theo hàng và theo cột: nhu cầu truy cập khác nhau

> **Chương:** Lưu trữ dữ liệu  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn; người học hiểu chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành kho dữ liệu.

## 1. Cùng một bảng logic, hai cách tổ chức dữ liệu vật lý

Một hệ thống bán hàng có bảng `sales_orders` gồm các cột:

- `order_id`: mã đơn.
- `customer_id`: mã khách hàng.
- `created_at`: thời điểm tạo đơn.
- `status`: trạng thái.
- `total_amount`: tổng tiền.
- `shipping_region`: khu vực giao hàng.

Một API thường xuyên cần tìm **một đơn theo mã**, hiển thị tất cả thông tin của đơn. Một báo cáo khác cần tính **tổng doanh thu theo tháng và khu vực**, chỉ đọc ba cột `created_at`, `shipping_region` và `total_amount` trên hàng trăm triệu đơn.

Cùng một lược đồ logic nhưng hai kiểu truy cập rất khác nhau:

- API thường đọc một số hàng, sau đó cần nhiều cột của mỗi hàng.
- Báo cáo thường đọc rất nhiều hàng, nhưng chỉ cần một vài cột.

Đây là lý do các hệ quản trị cơ sở dữ liệu và định dạng lưu trữ phát triển hai cách tổ chức phổ biến:

1. **Lưu trữ theo hàng (row-oriented storage / row store):** các giá trị của cùng một hàng được tổ chức gần nhau.
2. **Lưu trữ theo cột (column-oriented storage / column store):** các giá trị của cùng một cột được tổ chức gần nhau theo từng tập hàng.

Sự khác nhau không nằm ở việc bảng có còn hàng và cột theo mô hình quan hệ hay không. Cả hai vẫn có thể biểu diễn cùng một bảng logic. Khác biệt chính là **cách dữ liệu được bố trí và đọc/ghi trên tầng lưu trữ hoặc trong định dạng vật lý**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả cách row store và column store tổ chức dữ liệu.
2. Giải thích vì sao lưu theo hàng thường phù hợp với nhiều thao tác OLTP, còn lưu theo cột thường phù hợp với phân tích OLAP.
3. Phân tích ảnh hưởng của projection, predicate filtering, compression và data pruning.
4. Nhận diện chi phí của việc ghi, cập nhật và xóa trong từng mô hình.
5. Phân biệt row store, column store và định dạng file columnar như Parquet.
6. Hiểu rằng SQL, mô hình quan hệ và bố trí vật lý là các lớp khác nhau.
7. Đánh giá các lựa chọn bằng workload, kế hoạch truy vấn, độ trễ, thông lượng và chi phí lưu trữ.
8. Biết vì sao một hệ thống có thể kết hợp nhiều kiểu lưu trữ thay vì dùng duy nhất một mô hình.

## 2. Mô hình logic và bố trí vật lý

Trong mô hình quan hệ, ta mô tả dữ liệu bằng quan hệ, thuộc tính và bộ. Một bảng có thể được nhìn như:

| order_id | customer_id | status | total_amount |
|---:|---:|---|---:|
| 1001 | 42 | PAID | 350.000 |
| 1002 | 17 | DRAFT | 120.000 |
| 1003 | 42 | PAID | 80.000 |

Đây là **cách biểu diễn logic**. Người viết SQL thường không cần biết DBMS lưu các byte của hàng theo cách nào.

### 2.1. Row store: các cột của một hàng gần nhau

Về khái niệm, row store có thể tổ chức dữ liệu như:

```text
Hàng 1001: [1001 | 42 | PAID | 350000]
Hàng 1002: [1002 | 17 | DRAFT | 120000]
Hàng 1003: [1003 | 42 | PAID |  80000]
```

Khi đọc một hàng, hệ thống có thể lấy nhiều thuộc tính của hàng đó từ một vùng dữ liệu tương đối gần nhau. Điều này hữu ích với các truy vấn:

```sql
SELECT *
FROM sales_orders
WHERE order_id = 1001;
```

Truy vấn cần gần như toàn bộ thông tin của một đơn. Với chỉ mục phù hợp, DBMS có thể tìm vị trí hàng rồi đọc các cột của hàng đó.

### 2.2. Column store: các giá trị cùng cột gần nhau

Về khái niệm, column store có thể tổ chức dữ liệu như:

```text
order_id:      [1001 | 1002 | 1003]
customer_id:   [42   | 17   | 42  ]
status:        [PAID | DRAFT| PAID]
total_amount:  [350000|120000|80000]
```

Nếu báo cáo chỉ cần `total_amount` và `status`, hệ thống có thể đọc các vùng dữ liệu tương ứng mà không phải giải mã/đọc toàn bộ các cột không liên quan.

Ví dụ:

```sql
SELECT SUM(total_amount)
FROM sales_orders
WHERE status = 'PAID';
```

Đây là một phép tổng hợp trên nhiều hàng, nhưng chỉ cần hai cột. Lưu trữ theo cột thường có lợi cho kiểu workload này.

### 2.3. Sơ đồ khái niệm

```mermaid
flowchart TB
    A["Bảng logic: order_id, customer_id, status, total_amount"]
    A --> B["Row store"]
    A --> C["Column store"]
    B --> D["Hàng 1001: các giá trị gần nhau"]
    B --> E["Hàng 1002: các giá trị gần nhau"]
    C --> F["Cột order_id: nhiều giá trị liên tiếp"]
    C --> G["Cột status: nhiều giá trị liên tiếp"]
    C --> H["Cột total_amount: nhiều giá trị liên tiếp"]
```

Sơ đồ chỉ mô tả ý tưởng. Cách phân trang, block, tuple header, encoding, dictionary, segment và compression thực tế phụ thuộc DBMS hoặc định dạng file.

## 3. Row store hoạt động như thế nào?

Trong row store, dữ liệu thường được lưu trong các page/block chứa nhiều bản ghi. Một hàng có header/metadata và các giá trị thuộc tính theo cấu trúc của DBMS. Khi truy vấn, hệ thống xác định trang có hàng cần đọc, sau đó giải mã các trường cần thiết.

### 3.1. Đọc một bản ghi đầy đủ

Ví dụ API hiển thị trang chi tiết đơn:

```sql
SELECT
    order_id,
    customer_id,
    created_at,
    status,
    total_amount,
    shipping_region
FROM sales_orders
WHERE order_id = 1001;
```

Nếu `order_id` là khóa chính và có chỉ mục, DBMS có thể:
1. Tìm khóa trong chỉ mục.
2. Tìm vị trí hàng tương ứng.
3. Đọc trang chứa hàng.
4. Lấy các trường cần trả về.

Đây là dạng truy vấn thường gặp trong ứng dụng giao dịch: chọn một hoặc một số hàng cụ thể, rồi thao tác hoặc trả nhiều thuộc tính.

### 3.2. Thêm và cập nhật một hàng

Row store thường thuận lợi khi ứng dụng thêm hoặc cập nhật một bản ghi gồm nhiều cột:

```sql
INSERT INTO sales_orders (
    order_id, customer_id, created_at,
    status, total_amount, shipping_region
)
VALUES (
    1004, 17, CURRENT_TIMESTAMP,
    'DRAFT', 250000, 'HCM'
);
```

Nếu cập nhật trạng thái của một đơn:

```sql
UPDATE sales_orders
SET status = 'PAID'
WHERE order_id = 1004;
```

DBMS có thể định vị hàng và ghi phiên bản/biến đổi dữ liệu tương ứng. Với mô hình vật lý cụ thể, việc cập nhật có thể tạo tuple version mới, ghi WAL, cập nhật chỉ mục hoặc thực hiện cơ chế copy-on-write.

### 3.3. Ưu điểm thường gặp

- Đọc một hàng đầy đủ tương đối hiệu quả.
- Thêm, sửa hoặc xóa một bản ghi có thể cập nhật một đơn vị dữ liệu rõ ràng.
- Phù hợp nhiều thao tác giao dịch nhỏ, có độ chọn lọc cao.
- Dễ gắn với chỉ mục khóa chính/khóa phụ để định vị bản ghi.
- Thường phù hợp làm hệ thống ghi nhận nghiệp vụ chính (OLTP).

### 3.4. Giới hạn với truy vấn quét nhiều hàng, ít cột

Giả sử bảng có 80 cột, báo cáo chỉ đọc 3 cột và cần quét 200 triệu hàng. Trong row store, dữ liệu của các cột không cần dùng có thể nằm xen kẽ với cột cần dùng trong các trang hàng.

Một số DBMS vẫn có thể bỏ qua việc giải mã một phần thuộc tính hoặc dùng chỉ mục bao phủ, nhưng row layout thường không tối ưu bằng column layout cho workload quét cột rộng.

**Điểm quan trọng:** row store không có nghĩa mọi truy vấn đều phải đọc mọi byte của mọi cột. Cơ chế page, compression, index-only scan, column pruning ở storage engine hoặc format cụ thể có thể giảm I/O. Cần đánh giá theo sản phẩm thực tế.

## 4. Column store hoạt động như thế nào?

Trong column store, dữ liệu được tổ chức theo cột hoặc theo nhóm cột. Các giá trị cùng cột của nhiều hàng được lưu liên tiếp trong một hoặc nhiều segment/block.

### 4.1. Đọc một vài cột trên nhiều hàng

Ví dụ báo cáo:

```sql
SELECT
    shipping_region,
    SUM(total_amount) AS revenue
FROM sales_orders
WHERE status = 'PAID'
GROUP BY shipping_region;
```

Truy vấn chỉ cần:
- `status` để lọc.
- `shipping_region` để nhóm.
- `total_amount` để cộng.

Column store có thể chỉ đọc các column segment tương ứng. Các cột như `customer_id` hoặc `created_at` có thể không cần được đọc nếu không tham gia điều kiện, nhóm hoặc kết quả.

Đây gọi là **column pruning** hoặc projection pushdown ở các tầng thực thi/lưu trữ liên quan.

### 4.2. Nén hiệu quả hơn trong nhiều workload

Các giá trị trong cùng một cột thường có kiểu dữ liệu giống nhau và có thể có phân bố tương tự. Điều này tạo cơ hội dùng các kỹ thuật nén:

- Dictionary encoding.
- Run-length encoding (RLE).
- Bit packing.
- Delta encoding.
- Frame-of-reference.
- Compression codec tổng quát như Zstandard hoặc Snappy trong một số định dạng.

Ví dụ cột trạng thái có nhiều giá trị lặp:

```text
status:
PAID
PAID
PAID
DRAFT
DRAFT
CANCELED
PAID
```

Có thể biểu diễn bằng dictionary:

```text
Dictionary:
0 = PAID
1 = DRAFT
2 = CANCELED

Encoded values:
0, 0, 0, 1, 1, 2, 0
```

Nếu giá trị lặp thành các đoạn dài, RLE có thể lưu kiểu:

```text
(PAID, 3), (DRAFT, 2), (CANCELED, 1), (PAID, 1)
```

Không phải mọi cột đều nén tốt. Cột chứa dữ liệu ngẫu nhiên, văn bản dài không lặp hoặc giá trị entropy cao có thể cho tỷ lệ nén thấp hơn.

### 4.3. Vectorized execution

Một số hệ thống columnar xử lý một nhóm giá trị của cột cùng lúc thay vì gọi thao tác riêng cho từng hàng. Cách xử lý theo vector/batch có thể:
- Giảm overhead gọi hàm theo từng tuple.
- Tận dụng cache CPU.
- Tận dụng SIMD khi phù hợp.
- Kết hợp lọc, chuyển đổi và tổng hợp trên một batch.

Đây là một kỹ thuật thực thi thường đi cùng kiến trúc phân tích theo cột, không phải định nghĩa bắt buộc của mọi column store.

### 4.4. Ưu điểm thường gặp

- Đọc hiệu quả một số ít cột trên nhiều hàng.
- Nén tốt khi giá trị có tính lặp hoặc mẫu có cấu trúc.
- Hỗ trợ scan, filter, aggregate và group by trên tập dữ liệu lớn.
- Có thể giảm I/O và bộ nhớ cần thiết cho workload phân tích.
- Phù hợp nhiều hệ thống OLAP/data warehouse.

### 4.5. Chi phí với cập nhật từng hàng nhỏ

Nếu ứng dụng liên tục sửa một ô hoặc một hàng, column store có thể cần cập nhật nhiều vùng cột, ghi delta hoặc dùng cơ chế write buffer/delta store. Một số hệ thống giải quyết bằng cách:
- Ghi trước vào delta store dạng hàng.
- Gom batch rồi merge vào column segments.
- Dùng immutable data files và compaction.
- Dùng delete bitmap hoặc tombstone cho xóa.
- Xây dựng lại segment khi cần.

Những cơ chế này giúp hỗ trợ ingestion/update, nhưng làm kiến trúc vận hành phức tạp hơn so với suy nghĩ “một giá trị nằm ngay trong hàng”.

## 5. So sánh theo nhu cầu truy cập

Không có một mô hình thắng trong mọi tình huống. Câu hỏi chính là **ứng dụng đọc và ghi dữ liệu theo cách nào**.

| Đặc điểm | Row store | Column store |
|---|---|---|
| Đơn vị tổ chức chính | Các giá trị của một hàng | Các giá trị của một cột hoặc segment cột |
| Truy vấn thường phù hợp | Đọc/ghi một số hàng, nhiều cột | Quét nhiều hàng, ít cột |
| Thêm một bản ghi | Thường thuận lợi | Có thể cần append vào nhiều cột/segment hoặc buffer |
| Cập nhật một hàng | Thường thuận lợi trong OLTP | Có thể cần delta/merge/delete bitmap |
| Tổng hợp hàng triệu hàng | Có thể phải đọc nhiều trang hàng | Thường có lợi nhờ column pruning và compression |
| Nén | Có thể nén page/row | Thường có cơ hội nén theo cột tốt |
| Giao dịch nhỏ, thường xuyên | Thường phù hợp | Phụ thuộc thiết kế, thường không phải ưu tiên chính |
| Báo cáo phân tích | Có thể chạy được, nhưng tốn I/O hơn trong một số workload | Thường phù hợp |
| Độ trễ ghi từng hàng | Thường thấp hơn ở hệ thống OLTP | Có thể cao hơn do buffer/merge/compaction |
| Quét toàn bảng | Đọc dữ liệu theo trang hàng | Có thể chỉ đọc các cột được chọn |

Các dòng “thường” là xu hướng kiến trúc, không phải định luật. Một hệ row store có chỉ mục và cache tốt có thể nhanh hơn column store trên một truy vấn nhất định; một column store có delta mechanism tốt có thể nhận cập nhật với thông lượng cao.

## 6. OLTP và OLAP: hai kiểu workload điển hình

### 6.1. OLTP — xử lý giao dịch trực tuyến

OLTP (Online Transaction Processing) thường có:
- Nhiều request đồng thời.
- Transaction ngắn.
- Đọc/ghi một số ít hàng.
- Cần phản hồi nhanh.
- Có ràng buộc toàn vẹn và truy cập đồng thời.
- Nhiều thao tác INSERT/UPDATE/DELETE.

Ví dụ:
- Tạo đơn hàng.
- Cập nhật địa chỉ giao hàng.
- Ghi nhận thanh toán.
- Đặt chỗ hoặc giữ tồn kho.
- Tra cứu hồ sơ khách hàng.

Row store thường phù hợp vì ứng dụng hay cần lấy hoặc cập nhật **một hàng đầy đủ**.

### 6.2. OLAP — xử lý phân tích trực tuyến

OLAP (Online Analytical Processing) thường có:
- Quét hàng triệu hoặc hàng tỷ bản ghi.
- Đọc một số cột.
- Tổng hợp, group by, join dữ liệu lớn.
- Truy vấn phức tạp và báo cáo lịch sử.
- Nạp dữ liệu theo batch/stream và đọc phân tích nhiều lần.

Ví dụ:
- Doanh thu theo tháng, vùng, sản phẩm.
- Phân tích xu hướng mua hàng.
- Phân khúc khách hàng.
- Đo lường hiệu quả chiến dịch.
- Dashboard KPI.

Column store thường phù hợp vì chỉ cần đọc một số cột trên tập hàng lớn, và có thể tận dụng nén cùng vectorized execution.

### 6.3. Ma trận workload

| Workload | Ví dụ câu hỏi | Mô hình thường cân nhắc |
|---|---|---|
| Tra một đơn | `WHERE order_id = ?` và lấy nhiều cột | Row store |
| Cập nhật trạng thái | `UPDATE ... WHERE order_id = ?` | Row store |
| Tổng doanh thu theo vùng | Scan `status, region, amount` rồi GROUP BY | Column store |
| Phân tích 3 năm giao dịch | Quét nhiều partition, vài cột | Column store/data warehouse |
| Đọc một hồ sơ đầy đủ | Nhiều thuộc tính một khách | Row store |
| Tính phân vị trên hàng tỷ sự kiện | Scan cột số và aggregate | Column store/engine phân tích |

### 6.4. Không phải cứ SQL là OLTP hoặc OLAP

SQL là ngôn ngữ truy vấn. Cùng một câu SQL có thể chạy trên row store, column store hoặc engine lai. Việc xác định OLTP/OLAP dựa trên:
- Quy mô và mẫu truy cập.
- Số hàng/cột được đọc.
- Tỷ lệ đọc/ghi.
- Độ trễ và thông lượng mong muốn.
- Độ phức tạp transaction.
- Mức độ cập nhật dữ liệu.

Không nên phân loại chỉ dựa trên việc truy vấn có `GROUP BY` hay không.

## 7. Ví dụ định lượng: đọc một hàng hay quét nhiều cột?

Giả sử một bảng sự kiện có:
- 500 triệu hàng.
- 60 cột.
- Mỗi hàng logic có trung bình 500 byte dữ liệu chưa tính overhead.
- Báo cáo cần 3 cột, tổng kích thước chưa nén khoảng 24 byte mỗi hàng.

Một phép quét toàn bộ dữ liệu logic có thể phải xử lý:
- Row store: vùng dữ liệu hàng có kích thước lớn, trong đó nhiều cột không cần thiết.
- Column store: ba cột được đọc, có thể nén và bỏ qua segment không thỏa điều kiện.

Đây chỉ là mô hình ước tính. Dung lượng vật lý thực tế còn phụ thuộc:
- Header, alignment và null bitmap.
- Compression.
- Page/segment metadata.
- Index và dictionary.
- Partitioning.
- Predicate selectivity.
- Cache hit.
- Kiểu dữ liệu và encoding.

Không nên lấy phép tính kích thước đơn giản rồi kết luận column store luôn nhanh hơn. Cần đo trên workload và dữ liệu thật.

## 8. Column pruning, predicate pushdown và data skipping

Column store phát huy lợi thế khi engine tránh đọc dữ liệu không cần thiết.

### 8.1. Column pruning

Ví dụ:

```sql
SELECT
    shipping_region,
    SUM(total_amount)
FROM sales_orders
GROUP BY shipping_region;
```

Các cột như `customer_id`, `status` hoặc `created_at` không được dùng, nên engine có thể không đọc chúng.

Nếu truy vấn thay đổi:

```sql
SELECT
    shipping_region,
    SUM(total_amount)
FROM sales_orders
WHERE status = 'PAID'
  AND created_at >= DATE '2026-01-01'
GROUP BY shipping_region;
```

Engine cần thêm `status` và `created_at`. Column pruning phụ thuộc toàn bộ biểu thức truy vấn: cột trong SELECT, WHERE, JOIN, GROUP BY, ORDER BY và biểu thức tính toán đều có thể cần đọc.

### 8.2. Predicate pushdown

Nếu bộ lọc có thể được áp dụng sớm ở storage scan, engine tránh đọc hoặc giải mã những dữ liệu không thỏa điều kiện.

Ví dụ:

```sql
SELECT SUM(total_amount)
FROM sales_orders
WHERE status = 'PAID';
```

Nếu storage metadata hoặc encoding cho biết một segment chỉ chứa `DRAFT`, engine có thể bỏ qua segment đó. Khả năng này phụ thuộc loại lưu trữ, metadata, thứ tự dữ liệu và DBMS.

### 8.3. Zone map và min/max metadata

Một file columnar có thể lưu min/max cho từng row group hoặc segment. Nếu truy vấn yêu cầu:

```sql
WHERE created_at >= DATE '2026-12-01'
  AND created_at <  DATE '2027-01-01'
```

một segment có max date trước 2026-12-01 có thể bị bỏ qua mà không đọc toàn bộ dữ liệu trong segment. Cơ chế này thường được gọi là min/max pruning, zone map hoặc data skipping tùy hệ thống.

Nếu dữ liệu được ghi ngẫu nhiên theo thời gian, min/max của mỗi segment có thể trải rộng và ít giúp bỏ qua. Sắp xếp/cluster dữ liệu theo cột lọc thường có thể tăng hiệu quả pruning, nhưng có chi phí khi ingest/compaction.

### 8.4. Partition pruning khác column pruning

- **Column pruning:** bỏ qua cột không cần.
- **Partition pruning:** bỏ qua partition không phù hợp với điều kiện.
- **Data skipping:** bỏ qua block/segment dựa trên metadata như min/max hoặc bloom filter.
- **Predicate pushdown:** đẩy bộ lọc xuống tầng thực thi/lưu trữ sớm hơn.

Các cơ chế này có thể phối hợp nhưng không đồng nghĩa với nhau.

## 9. Nén dữ liệu theo cột

Nén là một lý do quan trọng khiến column store thường tiết kiệm lưu trữ và giảm I/O.

### 9.1. Dictionary encoding

Cột có số lượng giá trị phân biệt nhỏ (*low cardinality*) như trạng thái, vùng, loại giao dịch có thể dùng dictionary:

```text
Giá trị gốc: PAID, DRAFT, PAID, CANCELED, PAID
Dictionary:
0 = PAID
1 = DRAFT
2 = CANCELED
Dãy mã: 0, 1, 0, 2, 0
```

Thay chuỗi lặp bằng mã nhỏ có thể giảm dung lượng. Khi lọc `status = 'PAID'`, engine có thể so sánh mã dictionary hoặc dùng metadata phù hợp.

### 9.2. Run-length encoding

Nếu dữ liệu cùng giá trị xuất hiện thành chuỗi dài:

```text
PAID, PAID, PAID, PAID, DRAFT, DRAFT, CANCELED
```

RLE có thể biểu diễn:

```text
(PAID, 4), (DRAFT, 2), (CANCELED, 1)
```

RLE hiệu quả hơn khi dữ liệu được sắp xếp/cluster theo cột đó hoặc giá trị lặp liên tục. Nếu dữ liệu xen kẽ ngẫu nhiên, hiệu quả giảm.

### 9.3. Delta encoding và bit packing

Với cột số tăng đều hoặc timestamp gần nhau:

```text
Giá trị: 1000, 1001, 1002, 1003, 1004
Delta:       1,    1,    1,    1
```

Thay vì lưu mỗi giá trị đầy đủ, engine có thể lưu giá trị nền và chênh lệch. Bit packing có thể dùng số bit tối thiểu để mã hóa một nhóm giá trị nếu miền giá trị nhỏ.

### 9.4. Compression codec

Sau encoding theo cột, hệ thống có thể dùng codec tổng quát như Snappy, Zstandard, LZ4 hoặc gzip tùy sản phẩm/định dạng. Lựa chọn thường đánh đổi:
- Tỷ lệ nén.
- CPU khi nén/giải nén.
- Tốc độ đọc ngẫu nhiên.
- Khả năng streaming.
- Mức tương thích với công cụ.

Nén mạnh hơn không luôn tốt hơn nếu làm tăng CPU hoặc độ trễ truy vấn vượt mục tiêu.

## 10. Ghi và cập nhật trong column store

Một câu hỏi thường gặp: nếu dữ liệu được lưu theo cột, khi thêm một hàng mới có phải ghi vào nhiều cột không?

Câu trả lời tùy kiến trúc. Một số hệ columnar dùng:
- Append-only segments.
- Delta store dạng hàng.
- Write-ahead log.
- Buffer theo batch.
- Delete bitmap/tombstone.
- Compaction để hợp nhất dữ liệu mới vào segment tối ưu.

### 10.1. Append theo batch

Thay vì cập nhật từng hàng liên tục, hệ phân tích có thể nhận hàng nghìn hoặc hàng triệu bản ghi rồi ghi thành batch. Khi đó engine có thể:
1. Gom dữ liệu.
2. Sắp xếp/encode theo cột.
3. Nén.
4. Ghi thành row group/segment.
5. Cập nhật metadata.

Cách này thường hợp với ingestion phân tích theo luồng hoặc lô.

### 10.2. Delta store

Một số kiến trúc dùng vùng ghi tạm theo hàng hoặc cấu trúc tối ưu cho insert/update nhỏ. Truy vấn phải đọc cả delta và các segment columnar chính, hoặc dùng cơ chế merge để đưa delta vào định dạng columnar sau.

Điều này giúp hỗ trợ ghi nhanh nhưng làm query engine phải quản lý nhiều vùng dữ liệu và compaction.

### 10.3. Xóa và cập nhật

Trong một file columnar bất biến, sửa một giá trị giữa file có thể không đơn giản như ghi đè một ô trong row page. Hệ thống có thể ghi phiên bản mới, tombstone hoặc delete bitmap, sau đó compact/rewrite row group.

Vì thế:
- Cập nhật từng hàng thường xuyên có thể tốn kém.
- Batch update hoặc append-only có thể phù hợp hơn.
- Cần xem khả năng UPDATE/DELETE thực tế của sản phẩm.
- Một số data lake table formats hỗ trợ mutation bằng metadata và file rewrite, nhưng chi phí vẫn cần quản lý.

## 11. Row group, segment và file columnar

Các định dạng file như **Apache Parquet** và **ORC** tổ chức dữ liệu theo cột nhưng thường chia thành các nhóm hàng (*row group/stripe*) để cân bằng scan, parallelism và metadata.

### 11.1. Parquet ở mức khái niệm

Một file Parquet thường có:
- File metadata/footer.
- Một hoặc nhiều row group.
- Mỗi row group chứa các column chunk.
- Mỗi column chunk chia thành page.
- Metadata thống kê như min/max có thể hỗ trợ pruning.

```mermaid
flowchart TB
    F["Parquet file"]
    F --> RG1["Row group 1"]
    F --> RG2["Row group 2"]
    RG1 --> C1["Column chunk: order_id"]
    RG1 --> C2["Column chunk: status"]
    RG1 --> C3["Column chunk: total_amount"]
    RG2 --> C4["Column chunk: order_id"]
    RG2 --> C5["Column chunk: status"]
    RG2 --> C6["Column chunk: total_amount"]
```

Row group là tập hàng logic; bên trong dữ liệu được tổ chức theo column chunk. Do đó file vẫn bảo toàn quan hệ giữa các giá trị của một hàng thông qua vị trí/định nghĩa và metadata, dù các cột được lưu riêng.

### 11.2. Row group size là một quyết định quan trọng

- Row group quá nhỏ: nhiều metadata, ít hiệu quả nén và scan tuần tự.
- Row group quá lớn: giảm khả năng song song/pruning chi tiết, tăng bộ nhớ và chi phí xử lý.
- Kích thước phù hợp phụ thuộc engine, bộ nhớ, kích thước file, số cột và workload.

Không có một con số tối ưu cho mọi hệ thống. Hãy theo khuyến nghị của công cụ tạo/đọc file và đo trên dữ liệu thực tế.

### 11.3. ORC

Apache ORC cũng là định dạng lưu trữ columnar phổ biến trong hệ sinh thái phân tích dữ liệu. Nó có stripe, stream, metadata và các kỹ thuật encoding/compression riêng.

Parquet và ORC không phải DBMS; chúng là **định dạng lưu trữ** được nhiều query engine có thể đọc/ghi. Cần phân biệt:
- File format: Parquet, ORC, Avro, CSV.
- Query engine: Spark SQL, Trino, DuckDB, Hive, ...
- Table format/catalog: Iceberg, Delta Lake, Hudi hoặc catalog phù hợp.
- Database engine: PostgreSQL, SQL Server, ClickHouse, ...

## 12. Hệ thống lai: row store và column store cùng tồn tại

Nhiều kiến trúc hiện đại không buộc phải chọn duy nhất một layout.

### 12.1. Hybrid transactional/analytical processing (HTAP)

HTAP hướng tới kết hợp giao dịch và phân tích trên cùng hệ sinh thái dữ liệu hoặc cùng nền tảng. Một số DBMS dùng row store cho dữ liệu giao dịch và columnar index/replica/engine cho truy vấn phân tích; cách triển khai cụ thể rất khác nhau.

Mục tiêu:
- Giao dịch ghi và đọc bản ghi có độ trễ thấp.
- Báo cáo đọc dữ liệu theo cột hiệu quả.
- Giảm độ trễ đồng bộ giữa OLTP và OLAP.
- Hạn chế ETL hoặc bản sao dữ liệu không cần thiết.

Đánh đổi:
- Thêm chi phí duy trì hai cấu trúc.
- Cập nhật phải phản ánh vào cả hai hoặc có pipeline đồng bộ.
- Quản lý transaction, consistency và resource contention phức tạp hơn.
- Truy vấn phân tích nặng có thể cạnh tranh CPU/I/O với giao dịch.

### 12.2. Row store cho nguồn sự thật, column store cho phân tích

Một kiến trúc phổ biến:

```mermaid
flowchart LR
    A["Ứng dụng OLTP"] --> R[("Row-oriented database")]
    R --> C["CDC / ETL / streaming"]
    C --> W[("Columnar warehouse / lake")]
    W --> D["BI / analytics"]
```

- DB giao dịch là nơi ứng dụng ghi dữ liệu nghiệp vụ.
- CDC/ETL/streaming chuyển các thay đổi sang hệ phân tích.
- Kho dữ liệu columnar lưu bản sao/tập dữ liệu được biến đổi để đọc phân tích.
- Dashboard và truy vấn phân tích đọc từ warehouse/lake.

Đây là kiến trúc tách workload. Nó có độ trễ đồng bộ và cần xử lý schema evolution, dữ liệu đến muộn, delete/update và đối soát.

### 12.3. Read replica không đồng nghĩa column store

Read replica có thể chỉ là bản sao của DB row-oriented để chia tải đọc. Nó không tự đổi layout thành columnar. Một hệ columnar warehouse là một kiến trúc lưu trữ/compute khác hoặc một bản sao được nạp vào engine khác.

## 13. Chỉ mục và lưu trữ theo hàng/cột

Chỉ mục là cấu trúc bổ sung giúp tìm dữ liệu; nó không đồng nghĩa với cách bảng chính được lưu.

### 13.1. Row store và B-tree index

Trong PostgreSQL, bảng heap lưu tuple theo page; chỉ mục B-tree có thể ánh xạ khóa tới vị trí tuple. Ví dụ:

```sql
CREATE INDEX idx_orders_customer
    ON sales_orders(customer_id);
```

Truy vấn:

```sql
SELECT *
FROM sales_orders
WHERE customer_id = 42;
```

DBMS có thể dùng index scan hoặc bitmap scan tùy selectivity và cost. Nếu cần nhiều cột không nằm trong index, nó có thể phải truy cập heap để lấy tuple.

### 13.2. Covering index và index-only scan

Một chỉ mục có thể chứa thêm cột để hỗ trợ truy vấn mà không cần đọc heap trong một số điều kiện:

```sql
CREATE INDEX idx_orders_customer_status_amount
    ON sales_orders(customer_id, status)
    INCLUDE (total_amount);
```

Cú pháp `INCLUDE` là ví dụ PostgreSQL. Index-only scan còn phụ thuộc visibility map và điều kiện DBMS; không phải cứ có mọi cột trong index là chắc chắn không đọc heap.

Đây là một cách row store cải thiện truy vấn chỉ cần ít cột. Tuy nhiên, index làm tăng dung lượng và chi phí ghi/cập nhật.

### 13.3. Column store không loại bỏ mọi chỉ mục

Columnar engine có thể dùng metadata min/max, bloom filter, dictionary, zone map hoặc cấu trúc chỉ mục riêng. Những cơ chế này khác B-tree truyền thống nhưng cùng mục tiêu giảm lượng dữ liệu cần đọc.

Khi nói “column store không cần index” hoặc “row store luôn cần B-tree”, đó là khái quát quá mức. Cần xem engine và mẫu truy vấn.

## 14. Cách chọn dựa trên workload

### 14.1. Bắt đầu từ mẫu truy vấn

Liệt kê:
- Tỷ lệ SELECT/INSERT/UPDATE/DELETE.
- Số hàng trung bình mỗi truy vấn.
- Số cột cần đọc.
- Tần suất truy vấn.
- Độ trễ P95/P99.
- Thông lượng ghi.
- Kích thước dữ liệu và tốc độ tăng.
- Mức cập nhật dữ liệu cũ.
- Độ mới dữ liệu phân tích cần có.

Ví dụ:

| Nhu cầu | Đặc điểm | Hướng cân nhắc |
|---|---|---|
| API chi tiết đơn | Một hàng, nhiều cột, lookup bằng ID | Row store |
| Cập nhật trạng thái đơn | Một hàng, transaction ngắn | Row store |
| Dashboard 12 tháng | Quét nhiều hàng, ít cột, aggregate | Column store |
| Lưu sự kiện append-only | Ghi batch, đọc phân tích theo cột | Columnar lake/warehouse |
| Chỉnh sửa hồ sơ người dùng thường xuyên | Nhiều thao tác cập nhật nhỏ | Row store |
| Báo cáo kết hợp nhiều năm | Scan/aggregate/join lớn | Column store, partitioning, pruning |

### 14.2. Cân nhắc tính mới dữ liệu

Một báo cáo có thể chấp nhận dữ liệu chậm 5 phút hoặc 1 giờ. Khi đó pipeline CDC/ETL sang column store có thể phù hợp.

Ngược lại, màn hình số dư hoặc tồn kho cần phản ánh thay đổi vừa commit; đọc bản sao phân tích có độ trễ có thể không phù hợp cho quyết định nghiệp vụ quan trọng.

Không chỉ hỏi “row hay column nhanh hơn”, mà còn phải hỏi **dữ liệu ở đó mới đến mức nào**.

### 14.3. Tính chất ghi

- Ghi từng hàng nhỏ, cập nhật liên tục: row store thường thuận lợi.
- Nạp batch lớn, append-only: columnar có thể hiệu quả.
- Cập nhật/xóa nhiều dữ liệu cũ: phải kiểm tra delta store, compaction, rewrite và chi phí.
- Dữ liệu bất biến hoặc gần bất biến: columnar thường có lợi thế rõ hơn cho phân tích.

### 14.4. Chi phí tổng thể

Cần tính cả:
- Storage.
- CPU nén/giải nén.
- I/O đọc/ghi.
- Memory và cache.
- Chi phí ETL/CDC.
- Độ trễ đồng bộ.
- Chi phí vận hành hai hệ thống.
- Khả năng backup/restore.
- Chi phí migration và schema evolution.

Một warehouse columnar có thể làm truy vấn phân tích rẻ hơn, nhưng nếu cần vận hành thêm pipeline, catalog, storage object và engine, tổng chi phí hệ thống có thể cao hơn.

## 15. Ví dụ thực hành trên PostgreSQL

PostgreSQL mặc định dùng heap row-oriented storage cho bảng thông thường. Phần này minh họa cách thiết kế bảng giao dịch và truy vấn phân tích, sau đó giải thích khi nào nên chuyển dữ liệu sang engine columnar.

### 15.1. Tạo bảng row store

```sql
CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(16) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL,
    shipping_region VARCHAR(30) NOT NULL
);

CREATE INDEX idx_sales_orders_customer
    ON sales_orders(customer_id);
```

Thiết kế này phù hợp làm bảng nguồn giao dịch đơn giản:
- PK hỗ trợ tra cứu theo ID.
- Index customer hỗ trợ tra đơn theo khách.
- Cột trạng thái và tiền được lưu cùng tuple logic của đơn.

### 15.2. Truy vấn OLTP

```sql
SELECT
    order_id,
    customer_id,
    created_at,
    status,
    total_amount,
    shipping_region
FROM sales_orders
WHERE order_id = 1001;
```

Đây là truy vấn tra cứu một đơn, thường tận dụng PK index.

### 15.3. Truy vấn OLAP

```sql
SELECT
    shipping_region,
    DATE_TRUNC('month', created_at) AS month,
    SUM(total_amount) AS revenue
FROM sales_orders
WHERE status = 'PAID'
GROUP BY
    shipping_region,
    DATE_TRUNC('month', created_at)
ORDER BY month, shipping_region;
```

PostgreSQL có thể chạy truy vấn này trên row store. Tuy nhiên, với hàng trăm triệu hoặc hàng tỷ dòng, truy vấn quét nhiều hàng và chỉ dùng một vài cột có thể tốn I/O/CPU hơn so với engine columnar được tối ưu cho analytics.

### 15.4. Dùng EXPLAIN để đo

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    shipping_region,
    SUM(total_amount)
FROM sales_orders
WHERE status = 'PAID'
GROUP BY shipping_region;
```

Trong môi trường kiểm thử, `EXPLAIN ANALYZE` chạy truy vấn thật và cho biết:
- Thời gian thực thi.
- Số hàng ước tính/thực tế.
- Node scan/aggregate.
- Buffer hit/read.
- Các bước join/filter nếu có.

Không nên chạy benchmark trên production với tải lớn mà chưa đánh giá tác động; truy vấn quét toàn bảng có thể gây áp lực I/O/CPU.

### 15.5. PostgreSQL có phải column store không?

Bảng heap PostgreSQL thông thường là row-oriented. PostgreSQL có hệ sinh thái extension và giải pháp bên ngoài để lưu/truy vấn theo cột, nhưng không nên mặc định mọi bảng PostgreSQL đều có layout columnar.

Một lựa chọn phổ biến là xuất dữ liệu sang Parquet và truy vấn bằng engine phân tích như DuckDB, Trino hoặc Spark; hoặc dùng warehouse columnar chuyên dụng. Khi đó cần thiết kế ingestion, cập nhật, schema evolution và độ mới dữ liệu.

## 16. Định dạng file: row-oriented và columnar

Ngoài cách DBMS lưu bảng, dữ liệu còn có thể được trao đổi/lưu dưới dạng file.

| Định dạng | Tổ chức phổ biến | Đặc điểm |
|---|---|---|
| CSV | Văn bản theo hàng, phân tách trường | Dễ trao đổi, ít metadata kiểu/encoding, scan cột có thể tốn |
| JSON Lines | Mỗi dòng là một document JSON | Linh hoạt, dữ liệu có thể không đồng nhất, overhead parsing |
| Avro | Row-oriented record/container với schema | Phù hợp serialization và trao đổi sự kiện |
| Parquet | Columnar, row group và column chunk | Tốt cho scan cột, compression và analytics |
| ORC | Columnar, stripe/stream | Tối ưu nhiều workload phân tích trong hệ sinh thái hỗ trợ |

### 16.1. Vì sao Parquet phù hợp phân tích?

Một truy vấn chỉ đọc ba trường trong file Parquet có thể đọc metadata rồi chọn các column chunk tương ứng, thay vì parse toàn bộ mọi trường của từng dòng JSON/CSV.

Ngoài ra, metadata thống kê có thể giúp engine bỏ qua row group không phù hợp điều kiện. Hiệu quả thực tế phụ thuộc:
- Row group size.
- Cột được chọn.
- Predicate selectivity.
- Dữ liệu có được sắp xếp/cluster hay không.
- Codec và encoding.
- Engine đọc file.

### 16.2. Avro không phải columnar

Avro thường tổ chức record theo kiểu row-oriented serialization. Nó phù hợp trao đổi sự kiện có schema, schema evolution và streaming. Không nên nhầm “file có schema” với “file lưu theo cột”.

### 16.3. CSV không phải định dạng tối ưu cho mọi báo cáo

CSV đơn giản và phổ biến, nhưng:
- Không có schema kiểu dữ liệu đầy đủ.
- Cần parse text.
- Không có column chunk metadata chuẩn để pruning như Parquet.
- Cột nullable, dấu phân tách, quote, timezone và decimal có thể gây lỗi diễn giải.

CSV tốt cho trao đổi đơn giản; Parquet/ORC thường phù hợp hơn cho dữ liệu phân tích lớn.

## 17. Các hệ quản trị và công cụ columnar phổ biến

Một số sản phẩm/engine được thiết kế hoặc tối ưu cho phân tích theo cột:

- **ClickHouse:** DBMS column-oriented cho phân tích, scan và aggregate lớn.
- **DuckDB:** engine phân tích nhúng, xử lý vectorized và đọc file columnar.
- **Snowflake:** data warehouse cloud với kiến trúc lưu trữ/compute riêng và tổ chức dữ liệu theo cột ở tầng lưu trữ.
- **BigQuery:** data warehouse serverless, tối ưu truy vấn phân tích quy mô lớn.
- **Amazon Redshift:** data warehouse với lưu trữ theo cột.
- **Apache Spark SQL:** engine phân tích có thể đọc/ghi Parquet và nhiều định dạng khác.
- **Trino:** distributed SQL query engine có connector tới nhiều hệ lưu trữ/warehouse.

Tên sản phẩm không đủ để kết luận chi tiết về layout, transaction hay hiệu năng của từng phiên bản. Khi chọn công cụ, hãy kiểm tra tài liệu chính thức, giới hạn ghi/cập nhật, mô hình consistency, indexing, partitioning, concurrency, pricing và vận hành.

## 18. Những hiểu lầm thường gặp

**“Row store lưu bảng theo dòng nên mỗi truy vấn phải đọc tất cả cột.”** Không tuyệt đối. Index-only scan, projection, page layout và tối ưu của DBMS có thể giảm lượng dữ liệu đọc.

**“Column store không có hàng.”** Bảng logic vẫn có hàng. Dữ liệu vật lý được tổ chức theo cột/segment; engine giữ cách tái tạo các bộ theo vị trí và metadata.

**“Column store luôn nhanh hơn row store.”** Không. Tra một hàng đầy đủ hoặc cập nhật từng hàng có thể phù hợp hơn với row store.

**“Row store không chạy được OLAP.”** Có. Nhiều DBMS quan hệ row-oriented chạy báo cáo; vấn đề là chi phí và khả năng mở rộng theo workload.

**“Column store không hỗ trợ UPDATE/DELETE.”** Một số hệ hỗ trợ thông qua delta store, versioning, delete bitmap hoặc compaction. Nhưng chi phí và semantics khác nhau.

**“Columnar file là database.”** Parquet/ORC là định dạng file; cần query engine/catalog hoặc hệ thống quản lý bảng phù hợp để truy vấn và quản lý vòng đời dữ liệu.

**“CSV và Parquet chỉ khác phần mở rộng.”** Khác cách lưu, schema, metadata, encoding, compression và khả năng pruning.

**“Chỉ cần lưu theo cột là tự động nén tốt.”** Tỷ lệ nén phụ thuộc cardinality, phân bố, sắp xếp, encoding và codec.

**“Column pruning giống partition pruning.”** Column pruning bỏ cột; partition pruning bỏ partition; data skipping bỏ block/segment theo metadata.

**“Read replica là column store.”** Replica có thể giữ nguyên layout row store; sao chép dữ liệu không tự thay đổi cách tổ chức vật lý.

**“OLTP luôn row, OLAP luôn column.”** Đây là xu hướng, không phải ranh giới cứng. Có hệ hybrid, workload hỗn hợp và engine hỗ trợ nhiều layout.

**“Chọn kiến trúc chỉ cần benchmark một câu SELECT.”** Phải đo nhiều kiểu truy vấn, concurrency, ingestion, update/delete, độ tươi, chi phí và vận hành.

## 19. Bài tập thực hành

### Bài 1. Phân loại workload

Một API đọc một đơn theo ID và trả 20 cột. Một báo cáo tính tổng doanh thu 5 năm từ 3 cột. Workload nào thường phù hợp row store và workload nào thường phù hợp column store?

*Đáp án:* API chi tiết một đơn thường phù hợp row store; báo cáo quét nhiều hàng, ít cột thường phù hợp column store.

### Bài 2. Tổ chức dữ liệu

Viết lại ba hàng dữ liệu mẫu theo cách minh họa row store và column store.

*Đáp án:* Row store nhóm các cột trong từng hàng; column store nhóm các giá trị cùng cột theo thứ tự hàng. Cần giữ ánh xạ để tái tạo đúng bộ.

### Bài 3. Column pruning

Truy vấn `SELECT SUM(total_amount) FROM sales_orders WHERE status='PAID'` cần đọc những cột nào?

*Đáp án:* Tối thiểu cần `total_amount` và `status` cho phép tính và lọc. Các cột không tham gia truy vấn có thể được bỏ qua nếu engine hỗ trợ pruning.

### Bài 4. Phân biệt pruning

Điều kiện `created_at >= DATE '2026-01-01'` khiến engine bỏ các partition cũ là cơ chế nào? Nếu bỏ một column không dùng thì là gì?

*Đáp án:* Bỏ partition là partition pruning; bỏ cột không dùng là column pruning.

### Bài 5. Nén dictionary

Cột trạng thái có 1 triệu hàng nhưng chỉ có 3 giá trị PAID, DRAFT, CANCELED. Vì sao dictionary encoding có thể hữu ích?

*Đáp án:* Thay chuỗi lặp bằng mã nhỏ; cardinality thấp làm dictionary gọn và giảm dữ liệu cần đọc/giải nén.

### Bài 6. RLE

Một cột được sắp xếp thành 10.000 giá trị A liên tiếp rồi 5.000 giá trị B. RLE có lợi thế gì?

*Đáp án:* Có thể lưu hai cặp giá trị/số lần lặp thay vì lưu từng giá trị. Nếu dữ liệu xen kẽ ngẫu nhiên, hiệu quả thấp hơn.

### Bài 7. Cập nhật columnar

Một hệ thống cập nhật một ô trong file columnar bất biến. Những kỹ thuật nào có thể được dùng?

*Gợi ý đáp án:* Delta store, append version mới, tombstone/delete bitmap và compaction/rewrite segment. Cơ chế cụ thể tùy engine.

### Bài 8. Row group

Vì sao row group quá nhỏ hoặc quá lớn đều có thể bất lợi?

*Đáp án:* Quá nhỏ làm tăng metadata và giảm hiệu quả nén/scan; quá lớn có thể tăng memory, giảm pruning/parallelism chi tiết. Cần benchmark.

### Bài 9. Chọn file format

Một pipeline sự kiện cần serialization có schema và truyền qua streaming. Một kho phân tích cần scan một vài cột trên hàng tỷ bản ghi. Avro và Parquet phù hợp thế nào?

*Đáp án:* Avro thường phù hợp record/event serialization; Parquet phù hợp lưu trữ columnar cho analytics. Pipeline có thể dùng Avro khi vận chuyển và Parquet khi lưu phân tích.

### Bài 10. Read replica

Một PostgreSQL primary có heap row store và một read replica sao chép WAL. Replica có tự trở thành column store không?

*Đáp án:* Không. Nó thường giữ cùng kiểu tổ chức dữ liệu row-oriented; replication không tự chuyển layout.

### Bài 11. Workload hỗn hợp

Một ứng dụng cần cập nhật đơn theo thời gian thực và dashboard tổng hợp doanh thu theo năm. Hãy đề xuất kiến trúc cơ bản.

*Gợi ý đáp án:* Row-oriented OLTP làm nguồn sự thật; CDC/ETL/streaming đưa dữ liệu sang columnar warehouse/lake cho báo cáo. Cần chấp nhận và giám sát độ trễ đồng bộ.

### Bài 12. EXPLAIN

Vì sao nên chạy `EXPLAIN (ANALYZE, BUFFERS)` trên dữ liệu đại diện thay vì kết luận row store chậm chỉ từ mô hình lý thuyết?

*Đáp án:* Hiệu năng phụ thuộc index, cache, selectivity, partition, thống kê, phần cứng và plan. Đo thực tế cho biết số hàng, thời gian và I/O của truy vấn.

### Bài 13. Data skipping

Một row group có min(created_at)=2025-01-01 và max(created_at)=2025-03-31. Truy vấn chỉ lấy tháng 12/2026. Có thể bỏ qua row group không?

*Đáp án:* Có thể, nếu engine dùng min/max metadata và biết khoảng dữ liệu không giao với điều kiện. Đây là data skipping/zone map pruning.

### Bài 14. Nén không phải lúc nào cũng tốt

Một cột chứa UUID ngẫu nhiên gần như duy nhất mỗi hàng. Dictionary encoding có thể kém hiệu quả vì sao?

*Đáp án:* Cardinality cao, ít lặp; dictionary gần bằng hoặc lớn hơn dữ liệu gốc và thêm overhead. Cần chọn encoding/codec theo phân bố thực tế.

### Bài 15. Tính tổng chi phí

Một column store làm báo cáo nhanh hơn 10 lần nhưng cần pipeline CDC, warehouse riêng, giám sát lag và thêm chi phí lưu trữ. Quyết định có nên chỉ dựa vào tốc độ truy vấn không?

*Đáp án:* Không. Cần so tổng chi phí sở hữu, freshness, độ phức tạp, độ tin cậy, vận hành và lợi ích kinh doanh.

## 20. Checklist lựa chọn lưu trữ theo hàng hay theo cột

- [ ] Đã thống kê workload đọc/ghi thực tế.
- [ ] Đã xác định một truy vấn đọc ít hàng/nhiều cột hay nhiều hàng/ít cột.
- [ ] Đã xác định yêu cầu P95/P99 latency và throughput.
- [ ] Đã xem tỷ lệ INSERT/UPDATE/DELETE và dữ liệu append-only.
- [ ] Đã đánh giá compression/cardinality và chi phí CPU.
- [ ] Đã kiểm tra column pruning, predicate pushdown, partition pruning và data skipping.
- [ ] Đã xem xét index và covering index ở row store.
- [ ] Đã đánh giá delta store, compaction, delete bitmap hoặc rewrite trong column store.
- [ ] Đã chọn row group/segment/partition theo engine và workload.
- [ ] Đã xác định yêu cầu freshness và độ trễ CDC/ETL.
- [ ] Đã đo trên dữ liệu có quy mô và phân bố đại diện.
- [ ] Đã tính chi phí storage, compute, pipeline, backup/restore và vận hành.
- [ ] Đã xác định nguồn sự thật và quy trình đối soát giữa OLTP và OLAP.
- [ ] Đã có kế hoạch schema evolution và xử lý update/delete.
- [ ] Không giả định một mô hình tối ưu cho mọi truy vấn.

## 21. Ghi nhớ

- **Row store** tổ chức các giá trị của cùng một hàng gần nhau, thường phù hợp đọc/ghi một số hàng với nhiều cột và workload OLTP.
- **Column store** tổ chức giá trị cùng cột theo segment, thường phù hợp quét nhiều hàng nhưng chỉ đọc một số cột trong workload OLAP.
- **Mô hình logic quan hệ không thay đổi** chỉ vì bố trí vật lý chuyển từ hàng sang cột.
- **Column pruning** bỏ cột không cần; **predicate pushdown** áp dụng lọc sớm; **partition pruning** bỏ partition; **data skipping** bỏ block/segment nhờ metadata.
- **Compression theo cột** có thể hiệu quả nhờ dictionary, RLE, delta encoding, bit packing và codec, nhưng phụ thuộc cardinality và phân bố dữ liệu.
- **Ghi/cập nhật trong column store** có thể dùng delta store, append batch, tombstone, delete bitmap và compaction; không nên giả định thao tác nhỏ luôn rẻ.
- **Parquet/ORC** là định dạng file columnar, không phải DBMS; **Avro** thường là record-oriented serialization.
- **OLTP thường dùng row store, OLAP thường dùng column store**, nhưng đây là xu hướng; kiến trúc hybrid và workload hỗn hợp rất phổ biến.
- **Read replica không tự biến row store thành column store**; cần engine hoặc layout phân tích riêng nếu muốn tận dụng columnar.
- **Chọn dựa trên workload và số đo**: latency, throughput, I/O, compression, freshness, chi phí cập nhật và tổng chi phí vận hành.

Khi hiểu cách lưu trữ theo hàng và theo cột, bạn có thể giải thích vì sao cùng một bảng SQL có hiệu năng rất khác tùy kiểu truy cập. Quyết định tốt bắt đầu từ việc xác định dữ liệu được đọc, ghi và phân tích ra sao, rồi chọn layout, chỉ mục, định dạng file và pipeline phù hợp với yêu cầu thực tế.
