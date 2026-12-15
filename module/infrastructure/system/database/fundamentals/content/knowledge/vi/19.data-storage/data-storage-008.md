# Xóa logic bên trong hệ quản trị, phiên bản cũ và thu hồi dung lượng

Khi ứng dụng xóa một đăng ký lớp học, người dùng thường nghĩ hàng dữ liệu đã biến mất ngay khỏi ổ đĩa. Nhưng bên trong hệ quản trị cơ sở dữ liệu, **xóa khỏi kết quả truy vấn**, **dọn phiên bản dữ liệu cũ** và **trả dung lượng cho hệ điều hành** là ba việc khác nhau, có thể diễn ra ở những thời điểm khác nhau.

Sự khác biệt này đặc biệt rõ trong DBMS dùng **MVCC (Multi-Version Concurrency Control)**. Khi một giao dịch cập nhật hoặc xóa hàng, DBMS có thể giữ lại phiên bản cũ để những giao dịch khác đang đọc theo snapshot vẫn nhìn thấy dữ liệu nhất quán. Sau khi không còn giao dịch nào cần phiên bản đó, bộ dọn dẹp mới có thể thu hồi nó. Dung lượng thu hồi thường được tái sử dụng bên trong bảng hoặc tệp dữ liệu trước khi có thể trả lại cho hệ điều hành.

Bài học thuộc chương **Lưu trữ dữ liệu** của module **DATABASE_FUNDAMENTALS**. Nội dung dùng PostgreSQL làm ví dụ chính, đồng thời so sánh một số cách triển khai ở InnoDB, SQL Server, Oracle và các hệ lưu trữ dạng LSM. Mục tiêu là hiểu vòng đời dữ liệu sau khi xóa và lựa chọn thao tác bảo trì phù hợp.

Sau bài học, bạn có thể:

- Phân biệt xóa logic ở tầng ứng dụng với xóa một hàng theo cơ chế lưu trữ của DBMS.
- Giải thích vì sao DELETE hoặc UPDATE có thể tạo phiên bản cũ chưa được thu hồi ngay.
- Mô tả vai trò của MVCC, snapshot, VACUUM và autovacuum trong PostgreSQL.
- Phân biệt dung lượng được đánh dấu có thể tái sử dụng với dung lượng đã trả về hệ điều hành.
- Chọn giữa DELETE, TRUNCATE, DROP, soft delete và các thao tác bảo trì.
- Nhận diện giao dịch dài, replication slot và các yếu tố làm chậm việc dọn phiên bản cũ.
- Theo dõi dead tuples, kích thước bảng/chỉ mục và tiến trình vacuum.
- Hiểu khái quát cách InnoDB, SQL Server, Oracle và hệ LSM dọn dữ liệu đã xóa.

## 1. Ba ý nghĩa khác nhau của “xóa dữ liệu”

Câu “đã xóa dữ liệu” có thể đang nói về ba trạng thái khác nhau:

1. **Không còn nhìn thấy theo ngữ nghĩa nghiệp vụ:** ứng dụng đánh dấu bản ghi đã xóa, ví dụ đặt cột **deleted_at**.
2. **Không còn hiển thị cho các truy vấn mới:** DBMS đã ghi nhận thao tác **DELETE** hoặc phiên bản mới khiến hàng cũ không còn hợp lệ với snapshot mới.
3. **Không còn chiếm dung lượng vật lý:** storage engine đã dọn phiên bản cũ, tái sử dụng trang hoặc viết lại tệp để trả dung lượng cho hệ điều hành.

Ba trạng thái không nhất thiết xảy ra cùng lúc.

| Khái niệm | Điều gì thay đổi? | Có chắc trả dung lượng cho hệ điều hành? |
| --- | --- | --- |
| Soft delete | Trạng thái nghiệp vụ của hàng thay đổi; hàng vẫn tồn tại. | Không. |
| DELETE trong DBMS | Hàng không còn hiển thị với các snapshot phù hợp sau khi xóa commit. | Không ngay lập tức. |
| Dọn phiên bản cũ | Phiên bản không còn cần được đọc được loại bỏ hoặc đánh dấu có thể tái sử dụng. | Thường chưa. |
| Tái sử dụng trang trống | DBMS dùng vùng trống cho hàng hoặc chỉ mục mới. | Không cần trả lại hệ điều hành. |
| Viết lại/thu gọn tệp | Dữ liệu được sắp xếp lại để giảm kích thước tệp. | Có thể, tùy DBMS và thao tác. |

**Điểm cốt lõi:** dữ liệu không còn xuất hiện trong truy vấn SELECT không đồng nghĩa byte tương ứng đã bị xóa khỏi tệp dữ liệu.

## 2. Ví dụ xuyên suốt: bảng đăng ký khóa học

Giả sử hệ thống có bảng:

```sql
CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL,
    course_code VARCHAR(20) NOT NULL,
    status VARCHAR(12) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Một đăng ký có thể được thêm, đổi trạng thái, hoặc xóa. Trong ví dụ, enrollment_id là khóa định danh duy nhất; status thể hiện trạng thái nghiệp vụ.

Chèn dữ liệu:

```sql
INSERT INTO enrollments (student_id, course_code, status)
VALUES
    (101, 'SQL101', 'active'),
    (102, 'SQL101', 'active'),
    (103, 'DB201', 'cancelled');
```

Truy vấn:

```sql
SELECT enrollment_id, student_id, course_code, status
FROM enrollments
ORDER BY enrollment_id;
```

Kết quả hiện có ba hàng. Khi xóa đăng ký 102:

```sql
DELETE FROM enrollments
WHERE enrollment_id = 2;
```

Một truy vấn mới sau khi thao tác xóa commit sẽ không còn thấy đăng ký đó. Tuy nhiên, cơ chế lưu trữ có thể vẫn giữ phiên bản cũ trong tệp để phục vụ snapshot đang tồn tại hoặc chờ tác vụ dọn dẹp.

## 3. Xóa logic ở tầng ứng dụng (soft delete)

Một số ứng dụng không xóa hàng ngay mà thêm cột đánh dấu:

```sql
ALTER TABLE enrollments
ADD COLUMN deleted_at TIMESTAMPTZ;
```

Khi muốn “xóa” đăng ký:

```sql
UPDATE enrollments
SET deleted_at = CURRENT_TIMESTAMP
WHERE enrollment_id = 2;
```

Ứng dụng quy ước:

- deleted_at IS NULL: bản ghi đang hoạt động.
- deleted_at IS NOT NULL: bản ghi đã bị xóa logic.

Truy vấn thông thường cần lọc:

```sql
SELECT enrollment_id, student_id, course_code, status
FROM enrollments
WHERE deleted_at IS NULL;
```

Đây là **soft delete**. Hàng vẫn là một hàng hợp lệ trong bảng. Nó còn chiếm dung lượng, còn có thể được đọc bởi truy vấn không lọc deleted_at, và các chỉ mục thông thường vẫn có thể chứa khóa của hàng đó.

### Lợi ích và đánh đổi

Lợi ích thường gặp:

- Có thể khôi phục bản ghi do thao tác nhầm.
- Giữ dấu vết nghiệp vụ hoặc lịch sử.
- Có thể hỗ trợ yêu cầu lưu trữ theo thời hạn.
- Giảm rủi ro mất ngay dữ liệu tham chiếu khi cần điều tra.

Đánh đổi:

- Mọi truy vấn nghiệp vụ phải xử lý trạng thái đã xóa.
- Khóa duy nhất có thể ngăn tạo bản ghi mới cùng giá trị nếu hàng soft-deleted vẫn nằm trong unique constraint.
- Các báo cáo, API và tác vụ nền có thể vô tình tính cả hàng đã xóa.
- Dữ liệu đánh dấu xóa vẫn tiêu thụ dung lượng và cần chính sách lưu trữ/thu hồi riêng.

Soft delete là một **quy ước nghiệp vụ**, không phải cơ chế dọn phiên bản MVCC. Khi cập nhật deleted_at, PostgreSQL vẫn tạo phiên bản hàng mới và phiên bản cũ có thể cần được vacuum sau này.

## 4. Khóa duy nhất khi dùng soft delete

Giả sử mỗi học viên chỉ được có một đăng ký đang hoạt động cho cùng một khóa học. Nếu tạo unique constraint trên student_id và course_code, một hàng đã soft delete vẫn có thể ngăn chèn lại cặp đó.

Trong PostgreSQL, có thể dùng **partial unique index** để chỉ áp dụng cho hàng chưa bị xóa logic:

```sql
CREATE UNIQUE INDEX uq_active_enrollment
ON enrollments (student_id, course_code)
WHERE deleted_at IS NULL;
```

Khi đó, các hàng có deleted_at IS NOT NULL không tham gia tính duy nhất của chỉ mục này.

Cách thiết kế cần dựa trên yêu cầu nghiệp vụ:

- Nếu phải lưu lịch sử và chỉ cho một đăng ký đang hoạt động, partial unique index có thể phù hợp.
- Nếu mọi đăng ký, kể cả đã xóa, phải có mã duy nhất toàn thời gian, cần khóa khác hoặc bảng lịch sử riêng.
- Nếu bản ghi đã xóa phải được khôi phục, thao tác khôi phục có thể xung đột với một đăng ký mới được tạo sau đó; ứng dụng cần quy định cách giải quyết.

**Soft delete không tự giải quyết toàn vẹn dữ liệu.** Khóa, chỉ mục, khóa ngoại và chính sách khôi phục vẫn phải được thiết kế rõ ràng.

## 5. DELETE trong DBMS MVCC không đồng nghĩa xóa byte ngay lập tức

Trong PostgreSQL, dữ liệu bảng thường được lưu theo các phiên bản hàng. MVCC cho phép giao dịch đọc một snapshot nhất quán mà không phải chặn mọi giao dịch ghi.

Khi chạy:

```sql
DELETE FROM enrollments
WHERE enrollment_id = 2;
```

PostgreSQL ghi nhận phiên bản hàng cũ không còn hợp lệ với các snapshot bắt đầu sau khi thao tác xóa được commit. Phiên bản cũ vẫn có thể cần thiết cho giao dịch đã bắt đầu trước đó.

Nói cách khác:

- Hàng bị xóa khỏi góc nhìn của giao dịch mới sau commit.
- Phiên bản cũ có thể vẫn còn trong heap (tệp lưu hàng).
- Khi không còn snapshot nào cần phiên bản đó, vacuum mới có thể dọn.
- Vùng trống thường được tái sử dụng bởi DBMS.

Đây là một phần của cách PostgreSQL duy trì **đọc nhất quán** và hỗ trợ giao dịch đồng thời.

## 6. MVCC và phiên bản hàng cũ

Trong PostgreSQL, một hàng vật lý có thông tin quản lý phiên bản như transaction ID tạo hàng và transaction ID đánh dấu kết thúc hiệu lực. Tên trường nội bộ thường được nhắc tới là xmin và xmax.

Có thể hình dung:

```text
Trước UPDATE:
  Phiên bản V1: status = 'active'

Sau UPDATE:
  Phiên bản V1: không còn hợp lệ với snapshot mới
  Phiên bản V2: status = 'completed'

Sau khi snapshot cũ kết thúc và VACUUM dọn:
  V1 có thể được loại bỏ/tái sử dụng
  V2 vẫn là phiên bản hiện hành
```

Các trường xmin/xmax là chi tiết triển khai của PostgreSQL; không nên dùng chúng như cột nghiệp vụ hoặc giả định giá trị thô của chúng là timestamp.

### Vì sao cần giữ phiên bản cũ?

Giả sử:

1. Giao dịch A bắt đầu và đọc một hàng theo snapshot cũ.
2. Giao dịch B cập nhật hàng rồi commit.
3. A tiếp tục đọc trong khi vẫn dùng snapshot của mình.

A cần nhìn thấy phiên bản phù hợp với snapshot đã có, ngay cả khi B đã ghi phiên bản mới. Vì vậy, DBMS không thể tùy tiện ghi đè vật lý lên phiên bản cũ ngay khi B cập nhật.

Với DELETE, nguyên tắc tương tự: phiên bản bị xóa vẫn có thể được giao dịch cũ cần đọc.

## 7. UPDATE cũng tạo phiên bản cũ

Một nhầm lẫn thường gặp là chỉ DELETE mới tạo dữ liệu cũ. Trong MVCC của PostgreSQL, UPDATE thường tạo phiên bản hàng mới và đánh dấu phiên bản trước đó không còn hiện hành.

Ví dụ:

```sql
UPDATE enrollments
SET status = 'completed',
    updated_at = CURRENT_TIMESTAMP
WHERE enrollment_id = 1;
```

Về mặt logic, ứng dụng thấy một hàng được sửa. Về mặt lưu trữ, DBMS có thể có:

- Phiên bản cũ với status = active.
- Phiên bản mới với status = completed.

Phiên bản cũ chỉ được dọn khi không còn snapshot cần nó. Do đó, bảng có nhiều cập nhật liên tục cũng có thể tạo nhiều **dead tuples** (bộ dữ liệu chết) ngay cả khi không có câu DELETE.

Một số cập nhật trong PostgreSQL có thể dùng **HOT (Heap-Only Tuple) update** khi điều kiện phù hợp, chẳng hạn không phải cập nhật cột được chỉ mục phụ thuộc theo cách ngăn HOT. HOT có thể giảm việc tạo mục chỉ mục mới, nhưng vẫn không có nghĩa phiên bản hàng cũ biến mất ngay.

## 8. Snapshot cũ và điều kiện được phép dọn phiên bản

Một phiên bản cũ chỉ an toàn để thu hồi khi không còn giao dịch hoặc cơ chế đọc nào cần nó.

Những yếu tố có thể giữ lại phiên bản cũ:

- Giao dịch đang mở từ lâu.
- Giao dịch REPEATABLE READ hoặc SERIALIZABLE còn dùng snapshot cũ.
- Prepared transaction chưa được commit/rollback.
- Replication slot giữ xmin hoặc catalog_xmin.
- Standby feedback trong một số cấu hình sao chép.
- Các cơ chế logical decoding cần giữ dữ liệu cũ để đọc thay đổi.

Một transaction bị bỏ quên trong trạng thái idle in transaction có thể giữ snapshot lâu hơn dự kiến, khiến vacuum không dọn được nhiều phiên bản cũ.

**Đây là lý do xóa nhiều dữ liệu không đảm bảo dung lượng được thu hồi ngay.** Trước khi tìm cách chạy vacuum mạnh hơn, cần xác định có snapshot hoặc replication consumer nào đang chặn quá trình dọn hay không.

## 9. Dead tuple là gì?

Trong PostgreSQL, **dead tuple** là phiên bản hàng không còn cần cho các snapshot hợp lệ, hoặc phiên bản không còn hiện hành do thao tác cập nhật/xóa đã hoàn tất và có thể được thu hồi.

Không phải mọi tuple cũ đều đã là dead tuple có thể dọn ngay. Một phiên bản có thể đã bị đánh dấu hết hiệu lực đối với giao dịch mới nhưng vẫn cần cho một snapshot cũ.

Phân biệt:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Phiên bản hiện hành | Được snapshot phù hợp nhìn thấy. |
| Phiên bản cũ còn cần | Đã hết hiệu lực với snapshot mới nhưng snapshot cũ vẫn có thể đọc. |
| Dead tuple có thể dọn | Không còn snapshot hợp lệ nào cần phiên bản. |
| Vùng trống có thể tái sử dụng | DBMS đã thu hồi/đánh dấu vùng lưu trữ để ghi dữ liệu mới. |

Một bảng có số lượng dead tuples cao có thể cần vacuum. Nhưng số liệu thống kê thường là ước lượng và không nên chỉ nhìn một con số để quyết định chạy thao tác bảo trì nặng.

## 10. VACUUM: dọn phiên bản cũ và cho phép tái sử dụng dung lượng

Trong PostgreSQL, VACUUM là thao tác bảo trì quan trọng để thu hồi không gian do các phiên bản hàng chết chiếm giữ.

Câu lệnh cơ bản:

```sql
VACUUM enrollments;
```

Hoặc vacuum và cập nhật thống kê:

```sql
VACUUM (ANALYZE) enrollments;
```

Ở mức khái quát, VACUUM:

- Xác định phiên bản hàng không còn cần.
- Dọn hoặc đánh dấu vùng lưu trữ có thể tái sử dụng.
- Thực hiện dọn các mục chỉ mục liên quan khi cần.
- Cập nhật thông tin hỗ trợ quản lý khả năng hiển thị và tái sử dụng trang.
- Giúp tránh tình trạng transaction ID tiến gần ngưỡng wraparound.

VACUUM thông thường không viết lại toàn bộ bảng. Nó thường cho phép DBMS **tái sử dụng vùng trống bên trong quan hệ** cho dữ liệu mới.

### VACUUM ANALYZE

ANALYZE thu thập thống kê để bộ tối ưu truy vấn ước lượng số hàng và chọn kế hoạch phù hợp. Vì vậy:

- VACUUM: dọn phiên bản cũ và quản lý không gian.
- ANALYZE: cập nhật thống kê dữ liệu.
- VACUUM (ANALYZE): thực hiện cả hai.

Sau một đợt xóa/cập nhật lớn, cập nhật thống kê có thể giúp bộ tối ưu phản ánh phân bố dữ liệu mới. Tuy nhiên, ANALYZE không phải thao tác thu gọn tệp dữ liệu.

## 11. Dung lượng tái sử dụng bên trong và dung lượng trả về hệ điều hành

Đây là khác biệt quan trọng nhất khi vận hành PostgreSQL.

Giả sử một bảng chiếm 10 GB. Sau khi xóa nhiều hàng và chạy VACUUM, có thể:

- Số hàng đang sống giảm mạnh.
- Dead tuples giảm.
- Nhiều trang bên trong bảng có vùng trống.
- Tệp bảng trên filesystem vẫn xấp xỉ 10 GB.

Điều đó không nhất thiết là vacuum thất bại. DBMS có thể giữ các trang trống để **dùng lại cho INSERT/UPDATE tiếp theo**, tránh phải xin thêm dung lượng từ hệ điều hành.

### Ba mức thu hồi

| Mức | Điều gì xảy ra? | Ví dụ |
| --- | --- | --- |
| Dọn phiên bản | Phiên bản cũ không còn được giữ. | Vacuum loại dead tuples. |
| Tái sử dụng nội bộ | Vùng trống được dùng cho hàng mới. | INSERT mới chiếm chỗ đã giải phóng. |
| Trả dung lượng cho OS | Tệp quan hệ giảm kích thước vật lý. | Rewrite/compact hoặc truncate trang trống cuối tệp. |

VACUUM thường chủ yếu phục vụ hai mức đầu. Trong một số trường hợp, PostgreSQL có thể cắt bớt các trang trống ở cuối tệp và trả lại phần đó cho hệ điều hành; việc này cần điều kiện phù hợp và có thể cần khóa bảng ngắn. Các vùng trống nằm rải rác ở giữa tệp thường vẫn được giữ để tái sử dụng.

**Không đánh giá thành công của vacuum chỉ bằng kích thước tệp trước và sau.** Hãy xem dead tuples, khả năng tái sử dụng và tốc độ tăng trưởng về sau.

## 12. VACUUM FULL: viết lại bảng để thu gọn tệp

Nếu cần giảm kích thước tệp vật lý đáng kể, PostgreSQL có:

```sql
VACUUM FULL enrollments;
```

VACUUM FULL viết lại bảng thành một phiên bản gọn hơn, loại bỏ phần lớn vùng trống phân tán và sau đó xây dựng lại các chỉ mục liên quan.

Đánh đổi:

- Cần khóa ACCESS EXCLUSIVE trên bảng trong thời gian thực hiện, chặn cả đọc và ghi thông thường vào bảng.
- Cần thêm dung lượng đĩa tạm thời để chứa bản viết lại.
- Có thể kéo dài với bảng lớn.
- Có thể gây ảnh hưởng đáng kể tới độ sẵn sàng của ứng dụng.
- Sau khi hoàn tất, kích thước tệp có thể giảm và phần dung lượng được trả lại filesystem.

Vì vậy, VACUUM FULL **không phải** phiên bản “tốt hơn” để chạy thường xuyên. Nó là thao tác rewrite có tác động vận hành lớn, cần cửa sổ bảo trì và dự trù dung lượng.

### Khi nào cân nhắc?

- Bảng đã xóa lượng dữ liệu rất lớn và không dự kiến tái sử dụng vùng trống.
- Tệp vật lý quá lớn so với dữ liệu còn sống.
- Có cửa sổ bảo trì đủ dài.
- Có đủ dung lượng tạm và phương án theo dõi/khôi phục.

Nếu bảng vẫn tiếp tục tăng và vùng trống sẽ sớm được dùng lại, rewrite có thể chỉ tạo chi phí và gián đoạn không cần thiết.

## 13. Autovacuum: cơ chế dọn dẹp tự động

PostgreSQL có **autovacuum** để tự động chạy vacuum và analyze khi các ngưỡng phù hợp được đạt tới.

Autovacuum thường gồm:

- Tiến trình giám sát xác định bảng cần bảo trì.
- Worker thực hiện vacuum/analyze.
- Thống kê số hàng thay đổi và dead tuples được dùng để quyết định thời điểm.
- Cấu hình ở cấp hệ thống và có thể điều chỉnh theo từng bảng.

Ngưỡng vacuum cơ bản có dạng khái niệm:

```text
ngưỡng = vacuum_threshold
       + vacuum_scale_factor × số hàng ước lượng
```

Khi số hàng bị cập nhật/xóa đủ lớn so với ngưỡng, autovacuum có thể lên lịch vacuum. Các phiên bản PostgreSQL có thêm ngưỡng cho insert và các điều kiện khác; hãy xem tài liệu đúng phiên bản.

### Vì sao autovacuum quan trọng?

- Giảm dead tuples trước khi chúng tích tụ quá nhiều.
- Hạn chế tăng trưởng bảng và chỉ mục không cần thiết.
- Cập nhật thống kê cho bộ tối ưu.
- Ngăn rủi ro transaction ID wraparound.
- Giảm nhu cầu chạy các thao tác rewrite lớn vào giờ cao điểm.

Không nên tắt autovacuum chỉ để tránh một đợt tải ngắn mà không có kế hoạch bảo trì thay thế. Nếu bảng ghi/xóa rất lớn, cần **điều chỉnh** thông số và giám sát thay vì bỏ mặc việc dọn dẹp.

## 14. Vì sao autovacuum có thể không theo kịp?

Một số nguyên nhân:

- Tốc độ cập nhật/xóa cao hơn năng lực worker.
- Nhiều bảng lớn cùng lúc cần vacuum.
- Giao dịch dài giữ snapshot cũ.
- Replication slot giữ xmin hoặc WAL quá lâu.
- Worker bị giới hạn bởi cost delay hoặc tài nguyên I/O.
- Cấu hình scale factor chưa phù hợp với bảng rất lớn.
- Bảng có tỷ lệ cập nhật cao hoặc nhiều chỉ mục cần cleanup.
- Autovacuum bị tắt ở cấp hệ thống hoặc bị vô hiệu hóa cho bảng.

Với bảng hàng triệu hoặc hàng tỷ hàng, scale factor mặc định có thể dẫn đến số lượng dead tuples lớn trước khi đạt ngưỡng. Có thể đặt storage parameters riêng cho bảng sau khi đo đạc.

Ví dụ cấu hình minh họa:

```sql
ALTER TABLE enrollments
SET (
    autovacuum_vacuum_scale_factor = 0.02,
    autovacuum_vacuum_threshold = 1000,
    autovacuum_analyze_scale_factor = 0.02
);
```

Các con số trên **không phải giá trị khuyến nghị chung**. Cần dựa vào tốc độ ghi, kích thước bảng, I/O, dung lượng, thời gian bảo trì và phiên bản PostgreSQL.

## 15. Giao dịch dài và replication slot có thể giữ phiên bản cũ

Trước khi ép vacuum chạy mạnh, hãy tìm giao dịch giữ snapshot quá lâu.

### Xem giao dịch và snapshot đang mở

```sql
SELECT
    pid,
    usename,
    state,
    xact_start,
    backend_xmin,
    age(backend_xmin) AS xmin_age,
    query
FROM pg_stat_activity
WHERE backend_xmin IS NOT NULL
ORDER BY xact_start NULLS LAST;
```

Cần xem những phiên idle in transaction, truy vấn chạy lâu hoặc giao dịch có xmin cũ. Cột age(backend_xmin) giúp nhận diện snapshot cũ tương đối theo transaction ID.

### Xem replication slot

```sql
SELECT
    slot_name,
    slot_type,
    active,
    xmin,
    catalog_xmin,
    restart_lsn
FROM pg_replication_slots;
```

Một replication slot không được consumer đọc tiến lên có thể giữ lại WAL; tùy loại slot và trạng thái, xmin/catalog_xmin còn có thể ngăn dọn một số phiên bản dữ liệu.

### Hướng xử lý

- Xác định ứng dụng nào mở transaction quá lâu.
- Sửa connection pool hoặc luồng ứng dụng để kết thúc transaction sớm.
- Theo dõi logical replication consumer và slot không hoạt động.
- Không xóa replication slot tùy tiện: có thể làm mất khả năng tiếp tục replication hoặc buộc phải tạo lại bản sao.
- Kiểm tra hot_standby_feedback nếu standby giữ snapshot lâu và làm vacuum ở primary bị trì hoãn.
- Kiểm soát prepared transaction chưa được hoàn tất.

**Không dùng VACUUM FULL để chữa nguyên nhân snapshot bị giữ.** Nếu giao dịch cũ còn cần dữ liệu, phải xử lý nguồn giữ snapshot trước.

## 16. Bảng và chỉ mục đều có thể tích tụ dung lượng dư thừa

Xóa hàng không chỉ ảnh hưởng heap (bảng lưu hàng). Các chỉ mục cũng có mục tham chiếu tới phiên bản hàng cũ.

Trong PostgreSQL, vacuum có thể dọn mục chỉ mục chết khi điều kiện cho phép. Tuy nhiên, dọn mục không đồng nghĩa tệp chỉ mục luôn co lại đáng kể. Cấu trúc B-tree có thể giữ các trang để tái sử dụng cho lần chèn sau.

Theo dõi kích thước:

```sql
SELECT
    pg_size_pretty(pg_relation_size('enrollments')) AS table_size,
    pg_size_pretty(pg_indexes_size('enrollments')) AS indexes_size,
    pg_size_pretty(pg_total_relation_size('enrollments')) AS total_size;
```

Các hàm:

- pg_relation_size: kích thước quan hệ chính, thường là heap của bảng.
- pg_indexes_size: tổng kích thước chỉ mục gắn với bảng.
- pg_total_relation_size: tổng kích thước bảng và các đối tượng phụ liên quan theo định nghĩa hàm.

Nếu chỉ nhìn kích thước heap mà bỏ qua chỉ mục, bạn có thể đánh giá thấp dung lượng thực tế.

### Khi nào cần rebuild chỉ mục?

Nếu có bằng chứng chỉ mục phình lớn và không thể tái sử dụng hiệu quả, có thể cân nhắc REINDEX hoặc REINDEX CONCURRENTLY tùy DBMS/phiên bản và yêu cầu sẵn sàng. Rebuild chỉ mục có chi phí I/O, CPU và dung lượng tạm; không nên chạy định kỳ mà không có số liệu.

## 17. Theo dõi dead tuples và tiến trình vacuum trong PostgreSQL

View thống kê giúp theo dõi bảng:

```sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum,
    vacuum_count,
    autovacuum_count
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC;
```

Các giá trị n_live_tup và n_dead_tup là **ước lượng thống kê**, không phải phép đếm chính xác tại mọi thời điểm. Hãy kết hợp với tốc độ thay đổi, kích thước bảng và lịch sử autovacuum.

Theo dõi vacuum đang chạy:

```sql
SELECT
    pid,
    relid::regclass AS relation,
    phase,
    heap_blks_total,
    heap_blks_scanned,
    heap_blks_vacuumed,
    index_vacuum_count
FROM pg_stat_progress_vacuum;
```

Khi điều tra, nên đặt các câu hỏi:

- Dead tuples tăng nhanh hay chỉ là một đỉnh ngắn?
- Autovacuum có chạy gần đây không?
- Vacuum bị giữ lại do snapshot cũ không?
- Kích thước bảng và chỉ mục có tăng không?
- Tốc độ INSERT mới có tái sử dụng vùng trống không?
- Bảng có cần điều chỉnh autovacuum theo workload không?

## 18. DELETE, TRUNCATE và DROP khác nhau thế nào?

Ba lệnh đều có thể làm dữ liệu không còn xuất hiện, nhưng phạm vi và tác động rất khác nhau.

| Lệnh | Tác động | Có thể lọc hàng? | Đối tượng còn lại? |
| --- | --- | --- | --- |
| DELETE | Xóa các hàng thỏa điều kiện. | Có WHERE. | Bảng còn lại. |
| TRUNCATE | Làm rỗng toàn bộ bảng theo cơ chế nhanh hơn xóa từng hàng. | Không có WHERE. | Bảng còn lại. |
| DROP TABLE | Xóa đối tượng bảng khỏi schema. | Không. | Bảng không còn. |

### 18.1. DELETE

```sql
DELETE FROM enrollments
WHERE status = 'cancelled';
```

Có thể xóa một phần dữ liệu. Trigger ON DELETE theo hàng/câu lệnh có thể được kích hoạt; khóa ngoại và các hành động tham chiếu cũng được áp dụng.

Trong PostgreSQL, các phiên bản hàng cũ vẫn cần được vacuum dọn sau khi an toàn.

### 18.2. TRUNCATE

```sql
TRUNCATE TABLE enrollments;
```

TRUNCATE loại bỏ toàn bộ hàng nhanh hơn cách DELETE từng hàng trong nhiều trường hợp, nhưng:

- Không nhận WHERE.
- Lấy khóa bảng ACCESS EXCLUSIVE trong PostgreSQL.
- Không kích hoạt trigger ON DELETE; có thể kích hoạt trigger ON TRUNCATE.
- Có thể bị ngăn bởi khóa ngoại tham chiếu từ bảng khác, trừ khi xử lý đúng tập bảng hoặc dùng CASCADE.
- Có tùy chọn xử lý lại identity/sequence trong PostgreSQL.
- Có thể rollback trong giao dịch PostgreSQL, nhưng có đặc tính MVCC riêng: TRUNCATE không MVCC-safe đối với snapshot cũ chưa truy cập bảng trước thao tác truncate.

Không dùng TRUNCATE thay DELETE nếu cần trigger theo hàng, lọc một tập con hoặc giữ hành vi tham chiếu tương tự từng hàng.

### 18.3. DROP TABLE

```sql
DROP TABLE enrollments;
```

Lệnh này xóa định nghĩa bảng và dữ liệu thuộc bảng. Nó là thao tác thay đổi schema, không phải cách “xóa hàng cũ” trong một bảng còn tiếp tục sử dụng.

Dùng DROP khi thật sự loại bỏ đối tượng khỏi mô hình dữ liệu và đã kiểm tra phụ thuộc, quyền, view, trigger, khóa ngoại và ứng dụng liên quan.

## 19. Vì sao DELETE hàng loạt có thể tạo áp lực lớn?

Một câu DELETE tác động hàng triệu hàng có thể:

- Tạo lượng lớn WAL (Write-Ahead Log) trong PostgreSQL.
- Đánh dấu nhiều phiên bản hàng đã xóa.
- Cần cập nhật/dọn các chỉ mục.
- Tăng tải I/O và replication lag.
- Làm autovacuum phải xử lý lượng dead tuples lớn.
- Giữ khóa hoặc tạo xung đột với giao dịch khác.
- Tạo giao dịch dài và làm chậm khả năng dọn dữ liệu cũ.

Nếu xóa một tập lớn, có thể cân nhắc chia thành các batch nhỏ theo khóa hoặc thời gian:

```sql
DELETE FROM event_logs
WHERE created_at < TIMESTAMPTZ '2025-01-01 00:00:00+07:00'
  AND event_id IN (
      SELECT event_id
      FROM event_logs
      WHERE created_at < TIMESTAMPTZ '2025-01-01 00:00:00+07:00'
      ORDER BY event_id
      LIMIT 5000
  );
```

Ví dụ này minh họa một batch; ứng dụng hoặc job vận hành lặp lại có kiểm soát đến khi không còn hàng phù hợp. Cần có chỉ mục và thứ tự ổn định phù hợp, đồng thời ghi nhận tiến độ.

Batch nhỏ có thể giảm thời gian giữ khóa và kích thước mỗi giao dịch, nhưng có overhead lặp và không bảo đảm tổng chi phí thấp hơn trong mọi trường hợp. Cần đo theo workload.

## 20. Bảo trì sau xóa: không phải lúc nào cũng cần rewrite

Một quy trình hợp lý thường là:

1. Xác nhận chính sách lưu trữ và tập hàng cần xóa.
2. Chạy DELETE theo điều kiện và batch phù hợp.
3. Kết thúc giao dịch để các snapshot mới không còn thấy hàng cũ.
4. Theo dõi autovacuum và dead tuples.
5. Chạy VACUUM (ANALYZE) khi cần và có cửa sổ phù hợp.
6. Theo dõi kích thước heap/chỉ mục và khả năng tái sử dụng.
7. Chỉ cân nhắc VACUUM FULL/rewrite/reindex khi số liệu cho thấy cần trả dung lượng vật lý hoặc sửa bloat đáng kể.

**Không nên chạy VACUUM FULL sau mọi lần xóa.** Với workload tiếp tục thêm dữ liệu, vùng trống mà VACUUM giữ lại có thể được dùng lại rất hiệu quả.

## 21. Freeze và transaction ID wraparound trong PostgreSQL

PostgreSQL dùng transaction ID để xác định phiên bản nào nhìn thấy được. Transaction ID có không gian hữu hạn; nếu hệ thống không quản lý tuổi transaction ID, có nguy cơ **wraparound** làm các giao dịch cũ bị hiểu sai về khả năng nhìn thấy dữ liệu.

Vacuum có vai trò quan trọng trong việc **freeze** các tuple đủ cũ, giúp PostgreSQL quản lý an toàn vòng đời transaction ID.

Điều này có nghĩa vacuum không chỉ là “dọn rác để giảm dung lượng”. Nó còn là công việc bảo đảm tính đúng đắn lâu dài của hệ thống.

PostgreSQL có autovacuum chống wraparound và cơ chế cảnh báo khi transaction ID tiến gần giới hạn nguy hiểm. Không nên tắt autovacuum hoặc bỏ qua cảnh báo wraparound. Khi hệ thống cảnh báo, cần xử lý ngay theo hướng dẫn vận hành và tài liệu chính thức của phiên bản đang dùng.

## 22. Cách các DBMS khác dọn dữ liệu đã xóa

Khái niệm phiên bản cũ và dọn dẹp có ở nhiều hệ quản trị, nhưng cơ chế nội bộ khác nhau.

### 22.1. MySQL InnoDB: undo log và purge

InnoDB dùng MVCC và undo log để hỗ trợ consistent read. Khi một hàng bị cập nhật hoặc xóa:

- Thông tin cũ có thể được lưu trong undo log để giao dịch đọc cũ nhìn thấy phiên bản phù hợp.
- Hàng bị xóa có thể được đánh dấu delete-marked.
- Purge thread dọn các thông tin cũ khi không còn read view cần.
- Trang đã giải phóng có thể được dùng lại bên trong tablespace.

DELETE không đồng nghĩa tệp .ibd lập tức co lại. OPTIMIZE TABLE hoặc thao tác rebuild có thể cần thiết để thu gọn tablespace tùy cấu hình innodb_file_per_table, phiên bản và loại tablespace. Với shared system tablespace, việc trả dung lượng cho filesystem có những giới hạn riêng.

### 22.2. SQL Server: ghost records và row versioning

SQL Server có thể đánh dấu bản ghi đã xóa thành **ghost record** trước khi background ghost cleanup dọn chúng. Nếu bật row versioning như Read Committed Snapshot hoặc Snapshot Isolation, phiên bản cũ còn có thể được lưu trong version store; với Accelerated Database Recovery, cơ chế lưu phiên bản có những đặc điểm riêng.

Sau khi dọn, không phải mọi trang trống đều lập tức làm tệp database nhỏ đi. Trang trống có thể được tái sử dụng; shrink file là thao tác riêng và có đánh đổi phân mảnh/hiệu năng.

### 22.3. Oracle Database: undo và không gian segment

Oracle dùng undo data để hỗ trợ read consistency và rollback. Khi hàng bị xóa hoặc cập nhật, undo có thể giữ thông tin cũ trong thời gian cần thiết. Không gian trong block/segment có thể được tái sử dụng cho dữ liệu mới; việc giảm kích thước segment hoặc datafile là thao tác quản trị riêng, phụ thuộc cấu hình tablespace và High Water Mark.

### 22.4. Hệ lưu trữ LSM và tombstone

Một số NoSQL/LSM-based store ghi dữ liệu theo dạng log-structured. Xóa có thể tạo một **tombstone** (dấu xóa) thay vì ngay lập tức sửa/xóa mọi bản sao trong các SSTable.

Tombstone cần tồn tại đủ lâu để ngăn dữ liệu cũ xuất hiện lại khi các file được hợp nhất. Compaction sau đó mới có thể loại bỏ tombstone và phiên bản cũ khi điều kiện an toàn được đáp ứng. Cơ chế và thời gian giữ tombstone phụ thuộc sản phẩm, replication và chính sách repair.

**Không có một lệnh vacuum chung cho mọi DBMS.** Phải dùng đúng cơ chế purge, vacuum, ghost cleanup, compaction hoặc segment maintenance của hệ thống đang vận hành.

## 23. Sao lưu, WAL và bản sao dữ liệu

Xóa dữ liệu trong database không có nghĩa dữ liệu biến mất ngay khỏi mọi nơi:

- Backup cũ có thể vẫn chứa hàng đã xóa cho đến khi hết thời hạn lưu.
- WAL hoặc transaction log có thể lưu thông tin cần cho recovery/replication.
- Read replica có thể áp dụng thao tác xóa chậm hơn primary.
- Logical replication hoặc CDC consumer có thể cần nhận sự kiện xóa.
- Snapshot storage hoặc bản sao lưu ở cấp hạ tầng có thể giữ block cũ.

Điều này quan trọng với chính sách bảo vệ dữ liệu và yêu cầu xóa theo quy định. Cần xác định **phạm vi xóa** gồm primary, replica, backup, data lake, cache, search index, log và bản xuất dữ liệu hay không.

Vacuum chỉ dọn dữ liệu trong cơ chế lưu trữ của DBMS; nó không tự xóa bản ghi khỏi backup, hệ thống phân tích hoặc dịch vụ ngoài.

## 24. Thực hành: xóa, quan sát dead tuples và vacuum

Phần này dùng PostgreSQL trên bảng thử nghiệm riêng. Không chạy trên bảng production nếu chưa đánh giá tác động.

Tạo bảng lớn hơn để quan sát:

```sql
CREATE TABLE storage_lab (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payload TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO storage_lab (payload)
SELECT repeat('x', 500)
FROM generate_series(1, 100000);
```

Xem kích thước:

```sql
SELECT
    pg_size_pretty(pg_relation_size('storage_lab')) AS heap_size,
    pg_size_pretty(pg_indexes_size('storage_lab')) AS index_size,
    pg_size_pretty(pg_total_relation_size('storage_lab')) AS total_size;
```

Xóa một phần:

```sql
DELETE FROM storage_lab
WHERE id <= 60000;
```

Xem thống kê bảng:

```sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_autovacuum
FROM pg_stat_user_tables
WHERE relname = 'storage_lab';
```

Các con số thống kê có thể cập nhật trễ và là ước lượng. Sau khi đủ điều kiện, chạy:

```sql
VACUUM (ANALYZE) storage_lab;
```

Kiểm tra lại thống kê và kích thước. Có thể dead tuples giảm nhưng kích thước heap không giảm tương ứng; phần trống có thể được giữ để tái sử dụng.

### Thử chèn dữ liệu lại

```sql
INSERT INTO storage_lab (payload)
SELECT repeat('y', 500)
FROM generate_series(1, 50000);
```

DBMS có thể tái sử dụng một phần vùng trống do vacuum để lại. Kết quả cụ thể phụ thuộc cách bố trí trang, kích thước hàng, chỉ mục và hoạt động đồng thời.

### Dọn môi trường thử nghiệm

```sql
DROP TABLE storage_lab;
```

Chỉ thực hiện lệnh này với bảng lab vừa tạo, không dùng tên bảng của dữ liệu thật.

## 25. Những lỗi thường gặp khi vận hành

| Nhầm lẫn | Thực tế | Cách xử lý |
| --- | --- | --- |
| Xóa một hàng là byte biến mất ngay. | MVCC có thể giữ phiên bản cũ cho snapshot. | Theo dõi vacuum/purge và vòng đời snapshot. |
| VACUUM luôn làm file nhỏ đi. | Vacuum thường cho phép tái sử dụng vùng trống nội bộ. | Phân biệt reuse với trả dung lượng OS. |
| Soft delete giúp thu hồi dung lượng. | Hàng vẫn tồn tại, chỉ thay trạng thái nghiệp vụ. | Xây dựng retention và purge policy riêng. |
| Chạy VACUUM FULL thường xuyên là tốt. | Rewrite khóa bảng mạnh, cần thêm dung lượng và thời gian. | Chỉ dùng khi có số liệu và kế hoạch bảo trì. |
| Dead tuples chỉ sinh từ DELETE. | UPDATE, rollback và các phiên bản cũ cũng góp phần. | Xem workload ghi tổng thể. |
| Giao dịch dài không ảnh hưởng vacuum. | Snapshot cũ có thể ngăn dọn phiên bản. | Theo dõi pg_stat_activity, prepared transactions. |
| Replication slot không hoạt động vô hại. | Slot có thể giữ WAL và xmin. | Giám sát slot và consumer; không xóa slot tùy tiện. |
| TRUNCATE tương đương DELETE không có WHERE. | Khóa, trigger, FK và MVCC behavior khác. | Chọn theo yêu cầu nghiệp vụ. |
| Bảng nhỏ nhưng index lớn không thể xảy ra. | Chỉ mục cũng có thể bloat và cần bảo trì. | Theo dõi heap và index riêng. |
| Vacuum xóa cả backup và replica. | Vacuum chỉ quản lý storage của DBMS tại nơi chạy. | Có chính sách retention cho backup/replication/CDC. |
| Mọi DBMS đều có VACUUM. | Mỗi storage engine có cơ chế riêng. | Dùng công cụ purge, ghost cleanup, compaction hoặc shrink phù hợp. |

## 26. Quy trình lập chính sách xóa và thu hồi dung lượng

Khi thiết kế vòng đời dữ liệu, hãy trả lời lần lượt:

1. **Xóa có nghĩa gì với nghiệp vụ?** Ẩn tạm thời, hủy đăng ký, xóa vĩnh viễn hay hết hạn lưu trữ?
2. **Có cần khôi phục không?** Nếu có, soft delete hoặc lịch sử sự kiện có thể phù hợp.
3. **Dữ liệu phụ thuộc là gì?** Khóa ngoại, audit, hóa đơn, báo cáo và bản sao có bị ảnh hưởng không?
4. **Có cần giữ snapshot/lịch sử?** Xác định thời hạn và người có quyền truy cập.
5. **DBMS dọn phiên bản thế nào?** PostgreSQL vacuum, InnoDB purge, SQL Server ghost cleanup, Oracle undo hoặc LSM compaction.
6. **Yếu tố nào giữ dữ liệu cũ?** Giao dịch dài, replication slot, snapshot, backup hoặc consumer.
7. **Mục tiêu thu hồi là gì?** Dọn dead tuples, tái sử dụng nội bộ hay giảm file trên filesystem?
8. **Tác động vận hành ra sao?** Khóa, I/O, WAL, replication lag, dung lượng tạm và thời gian.
9. **Làm sao xác minh?** Theo dõi dead tuples, kích thước heap/index, vacuum progress và tốc độ tăng trưởng.
10. **Có phương án rollback/khôi phục không?** Kiểm tra backup, retention và migration trước thao tác rewrite hoặc truncate.

### Checklist trước khi xóa hàng loạt

- [ ] Đã xác nhận điều kiện WHERE bằng truy vấn SELECT tương ứng.
- [ ] Đã kiểm tra số hàng và quan hệ khóa ngoại bị ảnh hưởng.
- [ ] Đã xác định có cần soft delete hay xóa vật lý.
- [ ] Đã kiểm tra trigger, cascade và CDC/replication.
- [ ] Đã chia batch nếu lượng xóa lớn và phù hợp.
- [ ] Đã kiểm tra transaction dài và replication slot.
- [ ] Đã có dung lượng WAL/backup cần thiết.
- [ ] Đã xác định vacuum/autovacuum có thể xử lý khối lượng thay đổi.
- [ ] Không dùng VACUUM FULL hoặc shrink nếu chưa có cửa sổ bảo trì.
- [ ] Đã đo heap, index và tổng kích thước trước/sau.
- [ ] Đã xác minh chính sách backup và yêu cầu xóa trên hệ thống liên quan.

## 27. Bài tập tự kiểm tra

### Bài 1 — Phân biệt ba trạng thái xóa

Một ứng dụng đặt deleted_at nhưng không chạy DELETE. Bản ghi có biến mất khỏi file dữ liệu không?

**Gợi ý:** Không. Đây là soft delete; hàng vẫn tồn tại. Truy vấn phải lọc deleted_at IS NULL nếu chỉ muốn bản ghi đang hoạt động.

### Bài 2 — Vì sao DELETE chưa giảm file?

PostgreSQL chạy DELETE và commit, nhưng kích thước file bảng không đổi. Có phải lệnh xóa thất bại?

**Gợi ý:** Không nhất thiết. Phiên bản cũ có thể còn chờ snapshot hoặc vacuum; sau vacuum, vùng trống thường được tái sử dụng nội bộ thay vì trả ngay cho filesystem.

### Bài 3 — UPDATE có tạo phiên bản cũ không?

Một câu UPDATE thay đổi status của 100.000 hàng. Có cần quan tâm vacuum không?

**Gợi ý:** Có. Trong MVCC, update thường tạo phiên bản mới và làm phiên bản cũ hết hiệu lực; vacuum cần dọn các phiên bản không còn được snapshot nào cần.

### Bài 4 — Giao dịch dài

Một transaction REPEATABLE READ đã mở nhiều giờ. Vì sao autovacuum có thể không dọn được nhiều phiên bản cũ?

**Gợi ý:** Snapshot cũ có thể vẫn cần những phiên bản đó để đọc nhất quán; vacuum không thể thu hồi phiên bản còn cần.

### Bài 5 — VACUUM và VACUUM FULL

Khác biệt chính giữa VACUUM và VACUUM FULL trong PostgreSQL là gì?

**Gợi ý:** VACUUM chủ yếu dọn dead tuples và cho phép tái sử dụng vùng trống; VACUUM FULL viết lại bảng để thu gọn tệp, cần ACCESS EXCLUSIVE và dung lượng tạm.

### Bài 6 — Soft delete và unique

Một học viên soft delete đăng ký SQL101. Unique constraint trên student_id và course_code vẫn ngăn tạo đăng ký mới. Vì sao?

**Gợi ý:** Hàng cũ vẫn tồn tại và vẫn tham gia unique constraint. Có thể dùng partial unique index chỉ áp dụng cho hàng deleted_at IS NULL, nếu đúng nghiệp vụ.

### Bài 7 — TRUNCATE hay DELETE?

Cần xóa các đăng ký cancelled nhưng giữ đăng ký active. Nên dùng lệnh nào?

**Gợi ý:** DELETE ... WHERE status = 'cancelled'. TRUNCATE không lọc hàng và làm rỗng toàn bảng.

### Bài 8 — Replication slot

Một logical replication slot không được consumer đọc trong thời gian dài. Nó có thể ảnh hưởng gì?

**Gợi ý:** Slot có thể giữ WAL và xmin/catalog_xmin, làm tăng dung lượng WAL và trì hoãn dọn một số phiên bản cũ. Cần xử lý consumer/slot theo kế hoạch, không xóa tùy tiện.

### Bài 9 — Index bloat

Sau khi xóa nhiều hàng, heap giảm dead tuples nhưng kích thước chỉ mục vẫn lớn. Có phải vacuum không làm việc?

**Gợi ý:** Không nhất thiết. Vacuum dọn mục chết và cho phép tái sử dụng, nhưng không luôn thu nhỏ tệp chỉ mục. Cần đo và chỉ rebuild khi có bằng chứng.

### Bài 10 — So sánh InnoDB và PostgreSQL

Cơ chế nào trong InnoDB dọn các phiên bản cũ sau khi không còn read view cần?

**Gợi ý:** Purge thread dọn thông tin cũ liên quan undo/delete-marked records. Không dùng lệnh PostgreSQL VACUUM cho InnoDB.

### Bài 11 — Tombstone trong LSM

Vì sao một hệ lưu trữ LSM không loại bỏ ngay mọi bản sao dữ liệu khi nhận yêu cầu xóa?

**Gợi ý:** Tombstone cần ngăn phiên bản cũ xuất hiện lại khi các SSTable được hợp nhất/replicate. Compaction chỉ loại tombstone và dữ liệu cũ khi điều kiện an toàn đáp ứng.

### Bài 12 — Mục tiêu thu hồi

Một bảng 20 GB đã vacuum; chỉ còn 4 GB dữ liệu đang sống và 16 GB vùng trống bên trong. Ứng dụng vẫn ghi thêm hàng hằng ngày. Có nên lập tức chạy VACUUM FULL?

**Gợi ý:** Chưa chắc. Nếu vùng trống có thể được tái sử dụng, rewrite có thể gây khóa và I/O không cần thiết. Cần xem tăng trưởng, bloat, mục tiêu filesystem và cửa sổ bảo trì.

---

**Ghi nhớ:** **Xóa khỏi góc nhìn truy vấn, dọn phiên bản cũ và trả dung lượng cho hệ điều hành là ba giai đoạn khác nhau.** Soft delete giữ nguyên hàng theo quy ước nghiệp vụ; DELETE trong DBMS MVCC có thể để lại phiên bản cũ cho snapshot; VACUUM dọn phiên bản không còn cần và thường cho phép tái sử dụng không gian nội bộ. Muốn thu nhỏ tệp, cần thao tác rewrite hoặc cơ chế riêng của storage engine, với chi phí khóa, I/O và dung lượng tạm. Hãy tìm giao dịch dài, replication slot và nguồn giữ snapshot trước khi ép dọn dẹp; đồng thời chọn chính sách retention phù hợp cho bảng, chỉ mục, backup và bản sao dữ liệu.
