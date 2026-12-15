# Bảo trì dữ liệu, chỉ mục và thống kê: vai trò tổng quan

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao hệ quản trị cơ sở dữ liệu cần bảo trì định kỳ sau các thao tác thêm, sửa và xóa dữ liệu.
2. Mô tả vai trò của MVCC, VACUUM, autovacuum và việc ngăn transaction giữ phiên bản dữ liệu cũ quá lâu trong PostgreSQL.
3. Phân biệt VACUUM, ANALYZE, VACUUM ANALYZE và REINDEX.
4. Giải thích cách thống kê của planner ảnh hưởng đến việc chọn kế hoạch truy vấn.
5. Nhận biết các dấu hiệu cần kiểm tra bảng, index và thống kê qua các view giám sát.
6. Lập quy trình bảo trì có quan sát trước và sau, đánh giá tải, khóa, dung lượng và khả năng phục hồi.

Bài thuộc chương **Vận hành cơ bản** của module DATABASE_FUNDAMENTALS. Cơ sở dữ liệu không chỉ cần được thiết kế đúng và truy vấn đúng; nó còn cần được duy trì khi dữ liệu liên tục thay đổi. Nếu bỏ qua bảo trì, bảng có thể tích lũy phiên bản hàng không còn cần thiết, thống kê trở nên lỗi thời và index có thể tăng kích thước hoặc không còn phục vụ tốt workload.

Các lệnh và ví dụ trong bài tập trung vào PostgreSQL. Những hệ quản trị khác cũng có cơ chế dọn dữ liệu, cập nhật thống kê và bảo trì chỉ mục, nhưng tên lệnh, lịch tự động và cách triển khai có thể khác.

## 1. Bảo trì cơ sở dữ liệu nhằm giải quyết điều gì?

Trong vận hành, dữ liệu thường xuyên thay đổi:

- INSERT thêm hàng mới.
- UPDATE tạo phiên bản mới của hàng.
- DELETE đánh dấu hàng không còn hiển thị với các transaction mới.
- Các thao tác DDL có thể tạo, xóa hoặc thay đổi cấu trúc bảng và index.

Những thay đổi đó làm phát sinh công việc bảo trì. Có thể chia thành ba nhóm chính:

| Nhóm bảo trì | Mục tiêu | Ví dụ PostgreSQL |
| --- | --- | --- |
| **Bảo trì dữ liệu/bảng** | Xử lý phiên bản hàng cũ, duy trì khả năng tái sử dụng không gian và hỗ trợ cơ chế MVCC. | VACUUM, autovacuum |
| **Bảo trì thống kê** | Cung cấp thông tin về phân bố dữ liệu để planner ước lượng chi phí truy vấn. | ANALYZE, autoanalyze |
| **Bảo trì chỉ mục** | Xử lý index cần xây dựng lại hoặc thay đổi khi có dấu hiệu suy giảm hoặc thay đổi workload. | REINDEX, tạo/xóa index có kiểm soát |

Ba nhóm có liên quan nhưng không thay thế nhau. ANALYZE không dọn phiên bản hàng cũ; VACUUM không tự động xây lại mọi index; REINDEX không cập nhật thống kê phân bố dữ liệu cho planner.

## 2. MVCC và vì sao bảng cần VACUUM

PostgreSQL sử dụng **MVCC (Multi-Version Concurrency Control)** để nhiều transaction có thể làm việc đồng thời mà vẫn nhìn thấy một phiên bản dữ liệu phù hợp với snapshot của mình.

Khi một hàng được cập nhật, PostgreSQL thường tạo phiên bản hàng mới. Phiên bản cũ có thể vẫn cần thiết cho transaction đang đọc snapshot cũ. Khi không còn transaction nào cần phiên bản cũ, phiên bản đó trở thành dead tuple và có thể được dọn.

Ví dụ:

```mermaid
flowchart TD
    A["Hàng ban đầu: value = A"] --> B["UPDATE value = B"]
    B --> C["Phiên bản cũ A và phiên bản mới B cùng tồn tại"]
    C --> D{"Còn transaction cần phiên bản A?"}
    D -->|"Có"| E["Giữ phiên bản cũ"]
    E --> D
    D -->|"Không"| F["Phiên bản A có thể được VACUUM dọn"]
    F --> G["Không gian được tái sử dụng"]
```

DELETE cũng không có nghĩa byte của hàng biến mất ngay khỏi file bảng. Hàng được đánh dấu xóa theo cơ chế MVCC; việc dọn vật lý được thực hiện sau khi phiên bản không còn cần thiết.

### 2.1. Dead tuple là gì?

**Dead tuple** là phiên bản hàng không còn cần cho bất kỳ snapshot hợp lệ nào. Dead tuple có thể chiếm không gian trong heap và có liên quan đến index cho đến khi quá trình vacuum xử lý.

Dead tuple xuất hiện tự nhiên trong workload có nhiều UPDATE và DELETE. Có dead tuple không tự động có nghĩa database bị lỗi. Vấn đề xảy ra khi tốc độ phát sinh lớn hơn khả năng dọn dẹp hoặc vacuum không thể thu hồi phiên bản cũ vì transaction giữ snapshot quá lâu.

### 2.2. VACUUM làm gì?

VACUUM thông thường:

- Xác định các phiên bản hàng không còn cần thiết theo quy tắc MVCC.
- Làm cho không gian tương ứng có thể được tái sử dụng bởi các thao tác ghi sau này.
- Cập nhật một số metadata phục vụ quản lý không gian và visibility map.
- Hỗ trợ quá trình freezing để tránh transaction ID wraparound.
- Có thể xử lý index trong quá trình vacuum theo cơ chế của PostgreSQL.

Lệnh ví dụ:

```sql
VACUUM su_kien;
```

VACUUM không được chạy bên trong transaction block tường minh. Khi chạy thủ công qua client, cần bảo đảm chế độ autocommit hoặc thực hiện lệnh ngoài khối BEGIN/COMMIT do ứng dụng quản lý.

Hoặc chạy vacuum và cập nhật thống kê cùng lúc:

```sql
VACUUM (ANALYZE) su_kien;
```

VACUUM thông thường không yêu cầu khóa độc quyền toàn bảng như VACUUM FULL, nên phù hợp hơn với bảo trì định kỳ. Tuy vậy, nó vẫn sử dụng tài nguyên I/O và CPU; cần theo dõi tải khi chạy trên hệ thống lớn.

### 2.3. VACUUM không đồng nghĩa file bảng nhỏ lại

Không gian được vacuum giải phóng thường được PostgreSQL giữ lại để tái sử dụng bên trong relation. Vì vậy:

- Số dead tuple có thể giảm.
- Các thao tác ghi sau có thể tái sử dụng không gian.
- Kích thước file trên hệ điều hành không nhất thiết giảm ngay.

Nếu cần thu hồi không gian vật lý về hệ điều hành, PostgreSQL có VACUUM FULL:

```sql
VACUUM FULL su_kien;
```

VACUUM FULL viết lại bảng và cần khóa ACCESS EXCLUSIVE, có thể chặn đọc/ghi trong thời gian thực hiện và cần thêm dung lượng đĩa tạm thời. Đây không phải lệnh thay thế autovacuum và không nên chạy định kỳ một cách máy móc. Chỉ cân nhắc khi đã đo lường mức phình to, có kế hoạch dung lượng, cửa sổ bảo trì và phương án ảnh hưởng dịch vụ.

## 3. Autovacuum: cơ chế bảo trì tự động

PostgreSQL có **autovacuum** để tự động chạy vacuum và analyze khi các ngưỡng cấu hình được đáp ứng. Cơ chế này giúp database duy trì trạng thái ổn định mà không cần người vận hành tự chạy VACUUM sau mỗi lần ghi dữ liệu.

Autovacuum worker có thể thực hiện hai loại công việc:

- **Autovacuum:** dọn dead tuple, cập nhật metadata và hỗ trợ freezing.
- **Autoanalyze:** cập nhật thống kê cho planner khi dữ liệu thay đổi đủ nhiều.

Các tham số liên quan thường gặp:

| Tham số | Vai trò |
| --- | --- |
| autovacuum | Bật/tắt cơ chế autovacuum tổng thể. |
| autovacuum_vacuum_threshold | Ngưỡng số tuple thay đổi tối thiểu trước khi cân nhắc vacuum. |
| autovacuum_vacuum_scale_factor | Thành phần ngưỡng tỷ lệ dựa trên kích thước bảng. |
| autovacuum_analyze_threshold | Ngưỡng số tuple thay đổi tối thiểu trước khi cân nhắc analyze. |
| autovacuum_analyze_scale_factor | Thành phần ngưỡng tỷ lệ cho autoanalyze. |
| autovacuum_max_workers | Số worker autovacuum tối đa có thể hoạt động đồng thời. |
| autovacuum_naptime | Khoảng thời gian giữa các lần launcher kiểm tra công việc. |

Ngưỡng thực tế được tính theo cấu hình và trạng thái bảng; không nên hiểu một tham số riêng lẻ là thời điểm chính xác mà vacuum chắc chắn chạy.

### 3.1. Vì sao không nên tắt autovacuum tùy tiện?

Tắt autovacuum có thể khiến:

- Dead tuple tích lũy nhanh.
- Bảng và index tăng kích thước.
- Thống kê planner lỗi thời.
- Quá trình freezing bị trì hoãn, tăng nguy cơ transaction ID wraparound.
- Một số thao tác đọc/ghi tốn kém hơn do dữ liệu và metadata không được bảo trì.

Autovacuum có thể cần điều chỉnh cho bảng có tốc độ ghi rất cao, bảng lớn hoặc workload đặc thù. Nhưng điều chỉnh cần dựa trên metric và thử nghiệm. Tắt cơ chế tự động mà không có lịch vacuum/freeze/analyze thay thế sẽ tạo rủi ro vận hành.

### 3.2. Transaction dài có thể cản trở vacuum

Một transaction mở lâu hoặc session ở trạng thái idle in transaction có thể giữ snapshot cũ. Khi đó vacuum không thể dọn một số phiên bản hàng mà transaction đó vẫn có thể cần.

Vì vậy, chẩn đoán vacuum không chỉ xem số dead tuple. Cần kiểm tra:

- Transaction chạy lâu.
- Session idle in transaction.
- Replication slot giữ WAL hoặc xmin.
- Replica bị lag.
- Worker autovacuum có bị quá tải hoặc liên tục bị hủy không.

Giải pháp thường bắt đầu từ việc tìm và xử lý nguyên nhân giữ snapshot, sau đó đánh giá lại tốc độ vacuum.

## 4. Freezing và transaction ID wraparound

PostgreSQL dùng transaction ID (XID) để xác định thứ tự transaction. Vì XID có không gian hữu hạn, database phải freeze các phiên bản hàng đủ cũ để tránh việc so sánh transaction ID trở nên mơ hồ khi hệ thống hoạt động lâu dài.

VACUUM tham gia vào quá trình freezing. Autovacuum có các ngưỡng và cơ chế riêng để ưu tiên bảng cần freeze trước khi tiến gần giới hạn nguy hiểm.

Điểm cần nhớ:

- Vacuum không chỉ nhằm giảm dead tuple; nó còn là một phần của bảo vệ tính đúng đắn lâu dài.
- Không bỏ qua cảnh báo transaction ID age.
- Không tắt autovacuum trên bảng lớn mà không có kế hoạch freezing thay thế.
- Theo dõi các bảng ít được cập nhật nhưng có tuổi XID cao, vì chúng vẫn có thể cần vacuum để freeze.

Có thể xem tuổi XID ước lượng của các bảng:

```sql
SELECT
    n.nspname AS schema_name,
    c.relname AS table_name,
    age(c.relfrozenxid) AS xid_age
FROM pg_class AS c
JOIN pg_namespace AS n
  ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 'm')
ORDER BY xid_age DESC
LIMIT 20;
```

Đây là truy vấn giám sát để xác định bảng cần chú ý, không phải ngưỡng cảnh báo dùng chung cho mọi hệ thống. Ngưỡng vận hành cần dựa trên phiên bản PostgreSQL, cấu hình, quy mô và chính sách cảnh báo của cụm database.

## 5. ANALYZE và thống kê của query planner

PostgreSQL có query planner để chọn cách thực thi SQL. Planner cần ước lượng số hàng, độ chọn lọc điều kiện lọc, phân bố giá trị và chi phí truy cập bảng/index.

Ví dụ, với câu truy vấn:

```sql
SELECT *
FROM don_hang
WHERE trang_thai = 'CHO_XU_LY';
```

Planner cần ước lượng có bao nhiêu hàng mang trạng thái CHO_XU_LY. Nếu số hàng rất ít, index scan có thể phù hợp. Nếu phần lớn bảng có trạng thái đó, sequential scan có thể rẻ hơn.

Các ước lượng này phụ thuộc vào thống kê dữ liệu. ANALYZE lấy mẫu dữ liệu và cập nhật thống kê để planner sử dụng.

### 5.1. Chạy ANALYZE

```sql
ANALYZE don_hang;
```

Hoặc chỉ cập nhật thống kê cho một số cột:

```sql
ANALYZE don_hang (trang_thai, ngay_dat);
```

ANALYZE không xóa dead tuple và không xây lại index. Nó cập nhật thông tin thống kê.

### 5.2. Những loại thống kê quan trọng

PostgreSQL lưu các thống kê như:

- Ước lượng số hàng trong bảng.
- Giá trị phổ biến nhất (most common values).
- Histogram cho phân bố giá trị.
- Tỷ lệ NULL.
- Số lượng giá trị phân biệt ước lượng.
- Thông tin tương quan vật lý với thứ tự giá trị.

Có thể xem thống kê ở view pg_stats:

```sql
SELECT
    tablename,
    attname,
    null_frac,
    n_distinct,
    most_common_vals,
    most_common_freqs
FROM pg_stats
WHERE schemaname = 'public'
  AND tablename = 'don_hang';
```

Các giá trị là ước lượng từ mẫu, không phải phép đếm chính xác từng giá trị. Quyền truy cập và mức độ chi tiết hiển thị có thể phụ thuộc quyền trên bảng.

### 5.3. Khi nào thống kê có thể lỗi thời?

- Bảng vừa nạp một lượng lớn dữ liệu.
- Một cột thay đổi phân bố mạnh, chẳng hạn một trạng thái mới trở nên phổ biến.
- Một đợt xóa hoặc cập nhật lớn vừa hoàn tất.
- Dữ liệu tăng nhanh nhưng autoanalyze chưa chạy.
- Truy vấn lọc theo nhiều cột có tương quan mà thống kê đơn cột không mô tả đủ.

Sau bulk load hoặc thay đổi dữ liệu lớn, cân nhắc chạy ANALYZE để planner có thống kê mới trước khi đánh giá hiệu năng.

### 5.4. Tăng statistics target khi có lý do

Với cột có phân bố phức tạp hoặc nhiều giá trị phổ biến, có thể tăng statistics target:

```sql
ALTER TABLE don_hang
ALTER COLUMN trang_thai
SET STATISTICS 500;

ANALYZE don_hang (trang_thai);
```

Giá trị lớn hơn có thể giúp thống kê chi tiết hơn nhưng làm tăng chi phí analyze và kích thước thống kê. Không nên tăng target cho mọi cột theo cảm tính; hãy dựa trên sai lệch ước lượng và kế hoạch truy vấn.

### 5.5. Thống kê nhiều cột

Nếu hai cột có tương quan, planner có thể ước lượng sai khi chỉ dựa vào thống kê độc lập của từng cột. PostgreSQL hỗ trợ extended statistics:

```sql
CREATE STATISTICS don_hang_status_khuvuc_stats
    (dependencies, mcv)
ON trang_thai, khu_vuc
FROM don_hang;

ANALYZE don_hang;
```

Extended statistics có thể giúp planner hiểu một số quan hệ giữa các cột. Chúng không tự động giải quyết mọi dạng tương quan và chỉ nên tạo khi có truy vấn cụ thể cho thấy ước lượng đang sai.

## 6. VACUUM, ANALYZE và VACUUM ANALYZE khác nhau

| Lệnh | Công việc chính | Không thực hiện |
| --- | --- | --- |
| VACUUM table_name | Dọn phiên bản hàng không còn cần, hỗ trợ tái sử dụng không gian và freezing. | Không cập nhật đầy đủ thống kê planner như ANALYZE. |
| ANALYZE table_name | Cập nhật thống kê phân bố dữ liệu cho planner. | Không dọn dead tuple. |
| VACUUM (ANALYZE) table_name | Thực hiện cả vacuum và analyze. | Không tương đương VACUUM FULL. |
| VACUUM FULL table_name | Viết lại bảng để thu hồi không gian vật lý. | Không phải công việc routine; cần khóa mạnh và thêm dung lượng. |

Ví dụ bảo trì bảng sau một đợt xóa lớn:

```sql
VACUUM (ANALYZE, VERBOSE) don_hang;
```

VERBOSE giúp hiển thị thông tin chi tiết trong output của lệnh. Hãy lưu ý cách client/job thu thập output và không ghi dữ liệu nhạy cảm vào log vận hành.

## 7. Vai trò của index và khi nào cần bảo trì

Index là cấu trúc phụ giúp tìm hàng nhanh hơn cho một số điều kiện truy vấn và phép nối. Index cũng có chi phí:

- Tốn dung lượng lưu trữ.
- Tăng công việc khi INSERT, UPDATE, DELETE.
- Có thể bị phân mảnh hoặc phình to theo workload.
- Có thể trở nên ít hữu ích khi truy vấn hoặc phân bố dữ liệu thay đổi.

Không phải index lớn là index hỏng. Cần phân biệt:

- **Kích thước hợp lý:** index cần lưu nhiều khóa để phục vụ truy vấn.
- **Index bloat:** phần không gian sử dụng kém hiệu quả do lịch sử thay đổi, phân bố page và đặc tính workload.
- **Index không còn hữu ích:** workload hiện tại ít hoặc không dùng index đó.
- **Index invalid:** index không hợp lệ sau một thao tác tạo/bảo trì thất bại hoặc bị gián đoạn.

Các view thống kê chuẩn cho biết kích thước và mức sử dụng index, nhưng không cung cấp một con số bloat chính xác, phổ quát cho mọi loại index. Việc ước lượng bloat thường cần công cụ chuyên dụng hoặc phân tích page; hãy kiểm tra phương pháp, quyền và chi phí của công cụ trước khi dùng trên production.

### 7.1. Quan sát index

Xem index của bảng:

```sql
SELECT
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'don_hang';
```

Xem kích thước index:

```sql
SELECT
    indexrelid::regclass AS index_name,
    pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
FROM pg_stat_user_indexes
WHERE relname = 'don_hang'
ORDER BY pg_relation_size(indexrelid) DESC;
```

Xem thống kê sử dụng:

```sql
SELECT
    indexrelname,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
WHERE relname = 'don_hang'
ORDER BY idx_scan DESC;
```

idx_scan phản ánh số lần index được sử dụng kể từ lần reset thống kê gần nhất hoặc khoảng thời gian thống kê đang theo dõi. Giá trị thấp không đủ để kết luận index vô dụng: index có thể phục vụ báo cáo hàng tháng, ràng buộc uniqueness hoặc workload hiếm gặp nhưng quan trọng. Cần xét thời gian quan sát, reset stats, constraint và truy vấn thực tế trước khi xóa index.

### 7.2. REINDEX làm gì?

REINDEX xây dựng lại index từ dữ liệu hiện có. Có thể cân nhắc khi:

- Có bằng chứng index bị hỏng hoặc không hợp lệ.
- Index bloat đã được đo lường và ảnh hưởng thực tế.
- Có thay đổi hoặc sự cố cần tái tạo cấu trúc index.

Ví dụ:

```sql
REINDEX INDEX idx_don_hang_ngay_dat;
```

Lệnh này có thể cần khóa làm ảnh hưởng thao tác đồng thời trên đối tượng. Với hệ thống đang phục vụ người dùng, cần đánh giá lock và cửa sổ bảo trì.

### 7.3. REINDEX CONCURRENTLY

PostgreSQL hỗ trợ xây lại index đồng thời ở các phiên bản có tính năng này:

```sql
REINDEX INDEX CONCURRENTLY idx_don_hang_ngay_dat;
```

CONCURRENTLY giảm mức chặn thao tác ghi/đọc thông thường so với cách reindex thông thường, nhưng thường tốn thời gian và tài nguyên hơn, có các giai đoạn xây dựng/đối chiếu và có thể để lại index invalid nếu thất bại. Lệnh này không được chạy bên trong transaction block; cần kiểm tra giới hạn theo phiên bản và loại index trước khi dùng.

Không nên chạy reindex đồng loạt chỉ vì đã đến lịch nếu chưa có lý do. Tái tạo index cần thêm I/O, CPU và dung lượng đĩa tạm thời; hãy đo kích thước, mức sử dụng và tác động trước/sau.

### 7.4. Không xóa index chỉ vì chưa thấy sử dụng

Trước khi xóa một index:

1. Kiểm tra thời gian thống kê đã bao phủ chu kỳ workload đủ dài chưa.
2. Xem các truy vấn theo mùa, báo cáo và tác vụ nền.
3. Kiểm tra index có hỗ trợ PRIMARY KEY, UNIQUE hoặc constraint khác không.
4. Đánh giá tác động đến JOIN, ORDER BY, lọc và thao tác xóa/cập nhật khóa ngoại.
5. Thử loại bỏ index trong môi trường staging và chạy bộ truy vấn đại diện trước khi cân nhắc production.

Index phục vụ constraint không nên bị xem là index thừa chỉ vì idx_scan thấp. Việc xóa cần được thực hiện qua thay đổi schema đã kiểm tra.

## 8. Bảo trì index và dữ liệu có quan hệ với nhau

VACUUM và REINDEX xử lý các lớp vấn đề khác nhau:

- Vacuum dọn phiên bản hàng cũ và xử lý một số công việc liên quan đến index trong quá trình đó.
- Reindex xây dựng lại cấu trúc index.
- Analyze cập nhật thống kê cho planner.

Sau một đợt cập nhật/xóa lớn, không nên mặc định rằng phải reindex toàn bộ. Trước hết hãy:

1. Xem dead tuple và hoạt động autovacuum.
2. Chạy hoặc xác nhận vacuum đã hoàn tất nếu cần.
3. Cập nhật thống kê.
4. Đo lại kế hoạch và thời gian truy vấn.
5. Chỉ xem xét reindex nếu có bằng chứng về bloat, corruption hoặc vấn đề index cụ thể.

Thứ tự này tránh thực hiện thao tác tốn kém khi nguyên nhân thực chỉ là thống kê lỗi thời hoặc truy vấn bị chặn.

## 9. Giám sát tình trạng bảng và autovacuum

PostgreSQL cung cấp các view thống kê để quan sát hoạt động trên bảng.

### 9.1. Xem dead tuple và lịch sử bảo trì

```sql
SELECT
    schemaname,
    relname AS table_name,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum,
    last_analyze,
    last_autoanalyze
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT 20;
```

Các giá trị n_live_tup và n_dead_tup là ước lượng thống kê, không phải số đếm tuyệt đối tại mọi thời điểm. Hãy so sánh xu hướng theo thời gian, tỷ lệ dead tuple, tốc độ ghi và lịch sử vacuum thay vì quyết định từ một ảnh chụp duy nhất.

### 9.2. Xem vacuum đang chạy

```sql
SELECT
    pid,
    relid::regclass AS table_name,
    phase,
    heap_blks_total,
    heap_blks_scanned,
    heap_blks_vacuumed,
    index_vacuum_count
FROM pg_stat_progress_vacuum;
```

View này hiển thị tiến độ các thao tác vacuum đang chạy. Không phải mọi công việc bảo trì đều xuất hiện ở đây; ví dụ ANALYZE và REINDEX có view tiến độ riêng hoặc cách theo dõi khác.

### 9.3. Những dấu hiệu nên điều tra

- n_dead_tup tăng liên tục qua nhiều chu kỳ.
- last_autovacuum hoặc last_autoanalyze không cập nhật trên bảng thay đổi thường xuyên.
- Autovacuum thường xuyên chạy nhưng không bắt kịp tốc độ ghi.
- Nhiều transaction mở lâu hoặc idle in transaction.
- Tuổi relfrozenxid tăng cao.
- Kích thước index tăng nhanh hơn dữ liệu và có bằng chứng truy vấn suy giảm.
- Planner ước lượng số hàng khác xa thực tế.

Không có một ngưỡng duy nhất áp dụng cho mọi bảng. Một bảng append-only có thể có hành vi khác bảng cập nhật liên tục; cần đánh giá theo kích thước, tốc độ thay đổi, thời gian snapshot và yêu cầu SLA.

## 10. Đọc kế hoạch truy vấn để xác minh tác động của thống kê

EXPLAIN hiển thị kế hoạch mà planner dự kiến sử dụng:

```sql
EXPLAIN
SELECT *
FROM don_hang
WHERE trang_thai = 'CHO_XU_LY';
```

EXPLAIN ANALYZE thực thi câu truy vấn và hiển thị số liệu thực tế:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM don_hang
WHERE trang_thai = 'CHO_XU_LY';
```

So sánh rows ước lượng với số hàng thực tế để nhận biết sai lệch. BUFFERS cho biết hoạt động buffer liên quan đến kế hoạch.

**Cảnh báo:** EXPLAIN ANALYZE thực sự chạy câu lệnh. Với SELECT thông thường, nó vẫn tiêu tốn tài nguyên; với INSERT, UPDATE, DELETE hoặc câu lệnh có side effect, nó có thể thay đổi dữ liệu hoặc kích hoạt hành vi ngoài dự kiến. Chỉ dùng trên câu lệnh an toàn, dữ liệu thử nghiệm hoặc trong môi trường có transaction/rollback và biện pháp bảo vệ phù hợp. Rollback không thể đảo ngược mọi side effect bên ngoài database.

Nếu thống kê đã cũ, có thể chạy ANALYZE rồi so sánh lại kế hoạch. Nếu ước lượng vẫn sai, xem xét phân bố dữ liệu, tương quan cột, biểu thức lọc, kiểu dữ liệu và khả năng index.

## 11. Quy trình bảo trì định kỳ

Một quy trình tốt bắt đầu bằng quan sát, xác định nguyên nhân, chọn thao tác phù hợp và xác minh kết quả.

### 11.1. Trước khi bảo trì

- Xác định database, schema, bảng hoặc index nằm trong phạm vi.
- Xem kích thước bảng/index và tốc độ thay đổi dữ liệu.
- Kiểm tra trạng thái autovacuum, transaction dài và replication lag.
- Xem backup gần nhất và khả năng phục hồi đã được kiểm tra.
- Đánh giá dung lượng đĩa còn trống, I/O, CPU và thời gian bảo trì.
- Xác định mức khóa và ảnh hưởng của lệnh dự định chạy.
- Ghi nhận metric nền để so sánh sau thao tác.

### 11.2. Trong khi bảo trì

- Chạy lệnh ở phạm vi nhỏ trước nếu phù hợp.
- Theo dõi tiến độ, lock, I/O, CPU và dung lượng.
- Tránh chạy đồng thời nhiều thao tác nặng trên cùng storage.
- Không hủy một thao tác giữa chừng nếu chưa hiểu trạng thái và cách phục hồi.
- Ghi lại thời gian, kết quả, lỗi và người thực hiện.

### 11.3. Sau khi bảo trì

- Xác nhận lệnh hoàn tất và không còn tiến trình bất thường.
- Kiểm tra dead tuple, lịch sử vacuum/analyze và trạng thái index.
- So sánh kế hoạch truy vấn và latency với baseline.
- Kiểm tra replication lag, WAL và dung lượng.
- Ghi lại kết quả và quyết định theo dõi tiếp nếu chưa đạt mục tiêu.

## 12. Ví dụ quy trình sau bulk load

Giả sử một bảng nhận một đợt nạp dữ liệu lớn. Trước khi workload truy vấn chính sử dụng bảng:

**Bước 1 — Kiểm tra số hàng và dữ liệu**

```sql
SELECT COUNT(*) FROM don_hang_moi;
```

**Bước 2 — Cập nhật thống kê**

```sql
ANALYZE don_hang_moi;
```

**Bước 3 — Xem kế hoạch truy vấn đại diện**

```sql
EXPLAIN
SELECT *
FROM don_hang_moi
WHERE trang_thai = 'CHO_XU_LY';
```

**Bước 4 — Đánh giá index**

Kiểm tra index hiện có có phù hợp điều kiện lọc, thứ tự sắp xếp và workload hay không. Không tạo index chỉ dựa trên một truy vấn đơn lẻ nếu chưa cân nhắc chi phí ghi và dung lượng.

**Bước 5 — Theo dõi sau khi đưa vào sử dụng**

Quan sát latency, số lần scan, buffer hit/read, dead tuple và hoạt động autovacuum. Nếu hiệu năng không đạt, xác định nguyên nhân trước khi thay đổi index hoặc tham số.

## 13. Lập lịch và phân công bảo trì

Không phải mọi thao tác cần lịch cố định giống nhau:

| Công việc | Cách vận hành thường gặp |
| --- | --- |
| Vacuum và freezing | Ưu tiên autovacuum; theo dõi bảng có tốc độ thay đổi cao hoặc XID age tăng. |
| Analyze | Dùng autoanalyze; chạy thủ công sau bulk load hoặc thay đổi lớn khi cần. |
| Reindex | Thực hiện khi có lý do đo lường được, lỗi index hoặc kế hoạch bảo trì cụ thể. |
| Kiểm tra index | Theo dõi định kỳ, kết hợp workload, constraint và thời gian thống kê. |
| Kiểm tra backup/restore | Theo lịch kiểm thử phục hồi riêng; không thay thế vacuum/analyze. |
| Kiểm tra dung lượng | Theo dõi xu hướng database, bảng, index, WAL và storage. |

Có thể phân công:

- DBA hoặc nhóm nền tảng quản lý cấu hình, backup, autovacuum và thao tác bảo trì.
- Nhóm phát triển chịu trách nhiệm transaction ngắn, đóng connection đúng cách, migration và truy vấn hiệu quả.
- Nhóm vận hành theo dõi cảnh báo, tải, replication và cửa sổ bảo trì.
- Chủ sở hữu dữ liệu xác nhận yêu cầu lưu giữ, mức độ sẵn sàng và phạm vi thay đổi.

Trong hệ thống nhỏ, một người có thể đảm nhiệm nhiều vai trò; điều quan trọng là trách nhiệm và quy trình được xác định rõ.

## 14. Những sai lầm thường gặp

**Sai lầm 1 — “VACUUM làm file bảng nhỏ lại ngay.”**  
Không. Vacuum thông thường chủ yếu làm không gian có thể tái sử dụng; nó không nhất thiết trả dung lượng về hệ điều hành.

**Sai lầm 2 — “VACUUM FULL là cách vacuum tốt hơn để chạy hằng ngày.”**  
Không. Nó viết lại bảng, cần khóa mạnh và thêm dung lượng; chỉ dùng khi đã đánh giá rõ lợi ích và tác động.

**Sai lầm 3 — “ANALYZE sẽ dọn dead tuple.”**  
Không. Analyze cập nhật thống kê planner; vacuum mới xử lý phiên bản hàng không còn cần.

**Sai lầm 4 — “Có autovacuum thì không cần theo dõi.”**  
Không. Autovacuum có thể không theo kịp workload hoặc bị cản bởi transaction lâu; cần giám sát và điều chỉnh.

**Sai lầm 5 — “Mọi index lớn đều bị bloat.”**  
Không. Kích thước có thể phản ánh dữ liệu thật. Cần đo và xem workload trước khi reindex.

**Sai lầm 6 — “idx_scan bằng 0 nghĩa là có thể xóa index.”**  
Không. Khoảng thời gian thống kê có thể ngắn; index có thể phục vụ constraint hoặc tác vụ định kỳ hiếm gặp.

**Sai lầm 7 — “REINDEX CONCURRENTLY không ảnh hưởng tài nguyên.”**  
Không. Nó giảm mức chặn nhưng vẫn cần I/O, CPU, thời gian và dung lượng; cần theo dõi và kiểm tra điều kiện phiên bản.

**Sai lầm 8 — “Planner chọn kế hoạch sai thì cứ tạo thêm index.”**  
Không. Nguyên nhân có thể là thống kê cũ, ước lượng sai, tương quan cột hoặc điều kiện truy vấn.

**Sai lầm 9 — “Chạy EXPLAIN ANALYZE luôn an toàn.”**  
Không. Lệnh thực thi câu SQL thật; câu lệnh ghi hoặc có side effect có thể thay đổi dữ liệu.

**Sai lầm 10 — “Transaction mở lâu không liên quan đến vacuum.”**  
Không. Snapshot cũ có thể ngăn vacuum dọn một số phiên bản hàng, làm tăng dead tuple và áp lực lưu trữ.

## 15. Bài tập tự kiểm tra

**Câu 1.** Vì sao PostgreSQL tạo nhiều phiên bản hàng khi cập nhật dữ liệu?

*Gợi ý đáp án:* MVCC cho phép transaction khác nhau đọc snapshot phù hợp trong khi dữ liệu đang được cập nhật.

**Câu 2.** VACUUM thông thường làm gì với dead tuple?

*Gợi ý đáp án:* Xác định phiên bản không còn cần và làm không gian có thể được tái sử dụng; không nhất thiết thu nhỏ file vật lý.

**Câu 3.** Autovacuum có những loại công việc chính nào?

*Gợi ý đáp án:* Autovacuum để dọn dữ liệu/freeze và autoanalyze để cập nhật thống kê planner.

**Câu 4.** Vì sao transaction mở lâu có thể làm vacuum kém hiệu quả?

*Gợi ý đáp án:* Snapshot cũ có thể vẫn cần phiên bản hàng cũ, ngăn vacuum dọn chúng.

**Câu 5.** ANALYZE cung cấp thông tin gì cho query planner?

*Gợi ý đáp án:* Ước lượng số hàng, phân bố giá trị, NULL, giá trị phổ biến và các thống kê liên quan để ước lượng chi phí.

**Câu 6.** Khi nào nên cân nhắc chạy ANALYZE thủ công?

*Gợi ý đáp án:* Sau bulk load hoặc thay đổi dữ liệu lớn khi autoanalyze chưa cập nhật kịp và planner cần thống kê mới.

**Câu 7.** REINDEX khác VACUUM ở mục tiêu nào?

*Gợi ý đáp án:* Reindex xây dựng lại cấu trúc index; vacuum dọn phiên bản hàng cũ và hỗ trợ tái sử dụng không gian.

**Câu 8.** Vì sao không thể xóa index chỉ dựa trên idx_scan = 0?

*Gợi ý đáp án:* Thống kê có thể bị reset hoặc chưa bao phủ workload định kỳ; index cũng có thể hỗ trợ constraint.

**Câu 9.** VACUUM FULL có rủi ro vận hành gì?

*Gợi ý đáp án:* Viết lại bảng, cần khóa mạnh, có thể chặn truy cập và cần thêm dung lượng đĩa.

**Câu 10.** Vì sao cần so sánh kế hoạch và metric trước/sau bảo trì?

*Gợi ý đáp án:* Để xác nhận thao tác đạt mục tiêu, phát hiện ảnh hưởng ngoài dự kiến và quyết định có cần bước tiếp theo không.

## Tổng kết

Bảo trì dữ liệu, index và thống kê giữ cho database hoạt động ổn định khi dữ liệu liên tục thay đổi. Trong PostgreSQL, VACUUM xử lý phiên bản hàng cũ và hỗ trợ freezing; autovacuum tự động hóa phần lớn công việc đó. ANALYZE cập nhật thống kê để planner ước lượng và chọn kế hoạch truy vấn. REINDEX xây dựng lại index khi có bằng chứng về hỏng hóc hoặc suy giảm cần xử lý.

Người vận hành cần quan sát dead tuple, transaction dài, tuổi XID, lịch sử autovacuum, thống kê planner, kích thước và mức sử dụng index. Hãy chọn thao tác theo nguyên nhân, đánh giá khóa và tài nguyên, rồi xác minh bằng metric và kế hoạch truy vấn sau bảo trì. Không có một lệnh bảo trì nào thay thế được giám sát, backup và quy trình vận hành có kiểm soát.
