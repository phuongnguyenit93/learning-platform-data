# Khóa dữ liệu, thời gian chạy và tác động của thao tác thay đổi lược đồ

Một thay đổi database có thể chỉ gồm một lệnh thêm cột, tạo index hoặc đổi kiểu dữ liệu, nhưng tác động của nó có thể lớn hơn nhiều so với thời gian chạy của câu lệnh trên môi trường thử nghiệm. Khi thao tác DDL cần khóa bảng, quét hoặc ghi lại dữ liệu, các request đang chạy có thể phải chờ; connection pool có thể cạn; replication lag có thể tăng; và một lần migration kéo dài có thể làm rollout ứng dụng bị đình trệ.

Trong vòng đời triển khai của **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, migration cần được đánh giá như một thay đổi vận hành có ảnh hưởng trực tiếp đến lưu lượng và tính sẵn sàng. Nhóm phải hiểu loại khóa mà database sử dụng, thời gian thao tác có thể chiếm tài nguyên, cách migration tương tác với transaction đang mở và khả năng tương thích giữa schema cũ với mã mới. Một kế hoạch an toàn cần dự đoán tác động, giới hạn thời gian chờ, quan sát trong khi chạy và có phương án xử lý nếu thao tác không tiến triển.

## 1. Vì sao thay đổi lược đồ có thể ảnh hưởng đến ứng dụng đang chạy?

Database thường được nhiều replica của ứng dụng cùng truy cập. Khi migration thay đổi cấu trúc bảng hoặc index, database có thể cần lấy khóa để bảo vệ tính nhất quán của metadata và dữ liệu. Trong thời gian khóa được giữ, một số truy vấn khác có thể bị chặn, phải chờ hoặc không thể thực hiện thao tác tương ứng.

Ngay cả thao tác được gọi là “online” cũng có thể cần khóa ngắn ở đầu hoặc cuối, tiêu thụ CPU và I/O, tạo tải lên replication hoặc làm thay đổi kế hoạch thực thi truy vấn. Online không có nghĩa là không có tác động.

Các tình huống thường gặp:

- Lệnh ALTER TABLE chờ transaction đang sử dụng bảng kết thúc.
- Một thao tác thay đổi kiểu dữ liệu phải quét hoặc ghi lại phần lớn bảng.
- Tạo index tiêu tốn CPU và I/O, làm truy vấn nghiệp vụ chậm hơn.
- Backfill cập nhật hàng triệu dòng, gây tăng WAL/binlog, dead tuples hoặc replication lag.
- Migration giữ transaction quá lâu, khiến vacuum, purge hoặc giải phóng phiên bản dữ liệu bị trì hoãn.
- Khóa metadata làm các truy vấn mới xếp hàng phía sau một DDL đang chờ.

Vì vậy, thời gian chạy migration không chỉ là thời gian câu lệnh hoàn tất. Cần tính cả thời gian chờ khóa, thời gian thực thi, tải phát sinh và thời gian để hệ thống trở lại trạng thái ổn định.

## 2. Phân biệt các loại khóa trong database

Database dùng khóa để điều phối truy cập đồng thời và bảo đảm các thao tác không làm dữ liệu hoặc cấu trúc bị quan sát ở trạng thái không hợp lệ. Tên gọi và mức khóa khác nhau giữa các hệ quản trị, nhưng có thể phân biệt một số nhóm khái niệm:

- **Row-level lock:** khóa một hoặc một nhóm dòng, thường xuất hiện trong UPDATE, DELETE hoặc SELECT ... FOR UPDATE.
- **Page-level lock:** khóa một trang dữ liệu hoặc cấu trúc lưu trữ; cách sử dụng tùy engine.
- **Table-level lock:** khóa ở phạm vi bảng, có thể chặn một số thao tác đọc hoặc ghi khác.
- **Metadata/schema lock:** bảo vệ định nghĩa bảng, cột, index và metadata khi cấu trúc được sử dụng hoặc thay đổi.
- **Advisory lock:** khóa do ứng dụng hoặc migration tool sử dụng để phối hợp công việc; database không nhất thiết tự áp dụng nó cho mọi truy vấn nghiệp vụ.

Không nên suy luận rằng một câu lệnh DDL luôn lấy cùng một loại khóa trên mọi database. PostgreSQL, MySQL/InnoDB, SQL Server và các dịch vụ database được quản lý có cơ chế khóa, mức đồng thời và giới hạn riêng. Cần tra cứu đúng phiên bản engine và kiểm thử trên cấu trúc dữ liệu tương tự production.

Khóa cũng có thể được yêu cầu ở nhiều thời điểm. Một migration có thể chờ khóa trước khi bắt đầu, giữ khóa trong lúc thay đổi và cần một khóa mạnh hơn ở bước cuối. Nếu chỉ quan sát thời gian thực thi sau khi đã lấy được khóa, nhóm có thể bỏ qua phần chờ nguy hiểm nhất.

## 3. Metadata lock và transaction đang mở

Một số hệ quản trị sử dụng metadata lock để bảo vệ định nghĩa đối tượng trong lúc truy vấn hoặc DDL đang sử dụng đối tượng đó. Ví dụ, MySQL có metadata locking cho bảng. Một transaction đang giữ tham chiếu đến bảng có thể khiến DDL phải chờ đến khi transaction kết thúc.

Điều đáng chú ý là DDL đang chờ có thể ảnh hưởng đến các truy vấn đến sau. Nếu một lệnh ALTER TABLE xếp hàng chờ metadata lock, các truy vấn mới cũng có thể phải chờ phía sau tùy cơ chế và thứ tự cấp khóa của engine. Khi đó, một transaction dài vốn ít gây chú ý có thể biến thành điểm nghẽn cho cả dịch vụ.

Các nguyên nhân thường khiến transaction mở lâu:

- Ứng dụng mở transaction trước khi gọi dịch vụ bên ngoài rồi mới commit.
- Một luồng xử lý quên commit hoặc rollback khi gặp exception.
- Job batch giữ transaction trong suốt quá trình xử lý lớn.
- Connection được trả về pool khi transaction chưa được đóng đúng cách.
- Một truy vấn bị treo hoặc chờ lock khác trong thời gian dài.

Để giảm rủi ro, transaction nên có phạm vi ngắn và không bao quanh các thao tác mạng không cần thiết. Trước migration, nhóm cần kiểm tra transaction lâu nhất, session idle in transaction và lock đang tồn tại. Khi DDL bị chặn, cần xác định blocker thay vì chỉ tăng timeout.

## 4. Lock wait, deadlock và thời gian chờ

**Lock wait** xảy ra khi một thao tác cần khóa đang được giữ bởi transaction hoặc thao tác khác. Request có thể nằm chờ cho đến khi khóa được giải phóng hoặc timeout.

**Deadlock** xảy ra khi các transaction chờ lẫn nhau theo một chu trình. Database thường phát hiện deadlock và hủy một transaction để phá vòng chờ. Ứng dụng hoặc migration tool cần xử lý lỗi này theo cách phù hợp, có thể retry transaction nếu thao tác an toàn và có giới hạn.

Thời gian chờ khóa cần được kiểm soát riêng với thời gian chạy tổng. Một DDL có thể chờ lâu mà chưa thực hiện thay đổi nào; nếu không đặt lock timeout, nó có thể giữ hàng đợi và làm gián đoạn traffic.

Các nguyên tắc hữu ích:

1. Đặt lock timeout ngắn, có chủ đích cho thao tác cần khóa mạnh.
2. Nếu không lấy được khóa trong cửa sổ cho phép, hủy migration và thử lại vào thời điểm phù hợp.
3. Đặt statement timeout hoặc deadline tổng để thao tác không chạy vô hạn.
4. Quan sát blocker và wait event để tìm transaction đang giữ khóa.
5. Không tự động retry liên tục với chu kỳ ngắn vì có thể tạo thêm áp lực khóa.

Timeout là cơ chế bảo vệ, không phải cách giải quyết blocker. Nếu transaction giữ khóa chưa kết thúc, migration sẽ tiếp tục thất bại cho đến khi nguyên nhân được xử lý.

## 5. DDL có thể nhanh, chậm hoặc cần viết lại dữ liệu

Tác động của DDL phụ thuộc vào engine, phiên bản, kiểu dữ liệu, kích thước bảng, index và tùy chọn thực thi. Một số thay đổi chỉ cập nhật metadata; một số phải quét dữ liệu; một số tạo cấu trúc mới rồi sao chép hoặc ghi lại phần lớn bảng.

Ví dụ các thao tác:

| Thao tác | Công việc có thể phát sinh | Rủi ro cần đánh giá |
|---|---|---|
| Thêm cột nullable | Có thể chỉ cập nhật metadata trong một số engine/phiên bản | Khóa metadata ngắn, thay đổi hành vi ứng dụng |
| Thêm cột có default | Có thể cập nhật metadata hoặc ghi lại dữ liệu tùy engine và phiên bản | Thời gian chạy và I/O thay đổi đáng kể giữa các phiên bản |
| Đổi kiểu dữ liệu | Có thể phải quét hoặc rewrite bảng | Khóa, dung lượng tạm, thời gian và rollback |
| Xóa cột | Có thể cập nhật metadata hoặc cần thao tác vật lý tùy engine | Ứng dụng cũ có thể còn truy cập cột |
| Tạo index | Quét dữ liệu và ghi index mới | CPU, I/O, lock và replication load |
| Thêm constraint | Có thể phải kiểm tra dữ liệu hiện có | Scan bảng, lỗi dữ liệu, khóa ở bước xác nhận |

Không nên ghi trong runbook rằng “ALTER TABLE luôn nhanh” hoặc “thêm cột luôn không khóa”. Hành vi có thể thay đổi theo phiên bản PostgreSQL, MySQL, SQL Server hoặc dịch vụ cloud. Cần xác minh tài liệu của đúng engine, tùy chọn DDL và kích thước dữ liệu thực tế.

## 6. Online DDL và giới hạn của nó

Một số database cung cấp cách thực hiện DDL với mức chặn truy cập thấp hơn. Ví dụ, PostgreSQL có CREATE INDEX CONCURRENTLY để tạo index trong khi vẫn cho phép thao tác ghi thông thường; MySQL/InnoDB hỗ trợ các algorithm và lock mode cho một số thao tác ALTER TABLE; SQL Server có các tùy chọn online index operation tùy phiên bản và loại index.

Các cơ chế này có giới hạn:

- Không phải mọi loại thay đổi đều hỗ trợ online.
- Có thể vẫn cần khóa ngắn khi bắt đầu hoặc kết thúc.
- Có thể chạy lâu hơn vì phải duy trì đồng thời cấu trúc cũ và mới.
- Có thể tạo tải I/O, CPU và transaction log lớn.
- Có thể thất bại do transaction đồng thời hoặc điều kiện dữ liệu.
- Một số thao tác online có giới hạn theo edition, loại index hoặc phiên bản dịch vụ.

Vì thế, trước khi chọn online DDL, cần xác nhận engine thực sự hỗ trợ thao tác cụ thể, biết lock mode ở từng giai đoạn và thử nghiệm với dữ liệu có kích thước đại diện. Online DDL giảm một số loại gián đoạn nhưng không loại bỏ yêu cầu capacity, quan sát và kế hoạch phục hồi.

## 7. Tạo index có thể ảnh hưởng đến tải production

Index giúp truy vấn đọc nhanh hơn nhưng quá trình tạo index có thể tiêu thụ nhiều tài nguyên. Database phải đọc dữ liệu, sắp xếp hoặc xây dựng cấu trúc index và ghi kết quả xuống storage. Trên bảng lớn, công việc có thể kéo dài và làm tăng độ trễ của truy vấn nghiệp vụ.

Với PostgreSQL, CREATE INDEX CONCURRENTLY cho phép tránh khóa ghi thông thường trong phần lớn quá trình, nhưng thực hiện nhiều bước quét và có thể để lại index INVALID nếu thất bại. Lệnh này không chạy bên trong transaction block thông thường. Cần kiểm tra trạng thái index và xử lý index lỗi trước khi chạy lại.

Với MySQL, mức độ online phụ thuộc thao tác, engine và tùy chọn ALGORITHM/LOCK. Không nên chỉ thêm từ khóa LOCK=NONE rồi giả định mọi thay đổi đều được hỗ trợ; engine có thể từ chối hoặc chọn algorithm khác tùy cấu hình.

Trước khi tạo index, nhóm nên:

- Xác định truy vấn và cột cần index bằng kế hoạch thực thi.
- Kiểm tra index trùng lặp hoặc không còn được sử dụng.
- Ước lượng kích thước index và dung lượng đĩa tạm.
- Chọn phương thức online/concurrent phù hợp với engine.
- Theo dõi CPU, I/O, latency, transaction log và replication lag.
- Xác minh index đã VALID/usable trước khi ứng dụng phụ thuộc vào nó.

Tạo index không cần thiết cũng có chi phí lâu dài: mỗi lần INSERT, UPDATE hoặc DELETE có thể phải duy trì thêm cấu trúc index. Vì vậy, cần có lý do truy vấn rõ ràng thay vì tạo index theo cảm tính.

## 8. Transaction dài và migration lớn

Một transaction lớn có thể giữ khóa lâu, tăng lượng log cần ghi và khiến database phải giữ lại phiên bản dữ liệu cũ lâu hơn. Trong PostgreSQL, transaction lâu có thể cản trở vacuum thu hồi dead tuples; trong MySQL/InnoDB, transaction lâu có thể làm undo history tồn tại lâu và ảnh hưởng purge. Cơ chế cụ thể khác nhau, nhưng nguyên tắc chung là transaction càng dài thì chi phí và phạm vi ảnh hưởng càng khó kiểm soát.

Ví dụ, cập nhật một bảng có hàng chục triệu dòng trong một transaction duy nhất có thể:

- Giữ row lock trên nhiều dòng trong thời gian dài.
- Tạo lượng lớn WAL hoặc binlog.
- Làm tăng replication lag.
- Tăng dung lượng undo hoặc dead tuples.
- Làm rollback transaction rất lâu nếu lỗi xảy ra gần cuối.
- Cản trở các thao tác bảo trì hoặc truy vấn khác.

Với backfill lớn, thường nên xử lý theo batch có giới hạn, commit từng phần và có thể tiếp tục từ checkpoint. Cần chọn kích thước batch theo tải thực tế, không đặt quá lớn chỉ để giảm số vòng lặp.

## 9. Backfill theo batch và khả năng tiếp tục

Backfill là quá trình cập nhật dữ liệu cũ để đáp ứng cấu trúc hoặc logic mới. Thay vì cập nhật toàn bảng trong một transaction, có thể chia dữ liệu thành các nhóm nhỏ.

Ví dụ giả định bảng orders có cột mới cần được điền từ dữ liệu hiện có. Một quy trình batch có thể:

1. Chọn một dải khóa chính chưa xử lý.
2. Cập nhật các dòng trong dải đó.
3. Commit batch.
4. Ghi nhận checkpoint hoặc dải khóa đã hoàn tất.
5. Nghỉ hoặc giảm tốc nếu latency hay replication lag vượt ngưỡng.
6. Tiếp tục đến khi không còn dòng phù hợp.

Ví dụ SQL minh họa theo dải ID:

~~~sql
UPDATE orders
SET normalized_status = status
WHERE id > :last_id
  AND id <= :next_id
  AND normalized_status IS NULL;
~~~

Đây là ví dụ khái quát; cách phân trang và khóa dòng cần được điều chỉnh theo database, index, thứ tự khóa và dữ liệu thực tế. Không nên dùng OFFSET lớn trên bảng lớn nếu việc đó khiến database phải quét và bỏ qua nhiều dòng ở mỗi batch.

Batch cần có các đặc tính:

- **Idempotent:** chạy lại không làm dữ liệu sai hoặc nhân đôi tác động.
- **Resumable:** có thể tiếp tục từ checkpoint sau khi job dừng.
- **Bounded:** giới hạn số dòng, thời gian hoặc tài nguyên cho mỗi batch.
- **Observable:** ghi nhận tiến độ, tốc độ, lỗi và thời gian xử lý.
- **Throttled:** giảm tốc khi hệ thống chịu tải cao.

Khi cập nhật đồng thời với traffic, cần xử lý race condition. Một dòng có thể được ứng dụng sửa trong lúc backfill đang đọc. Cần xác định giá trị nào là nguồn chuẩn, dùng điều kiện cập nhật an toàn hoặc cơ chế đồng bộ hai chiều trong giai đoạn chuyển tiếp.

## 10. Replication lag và transaction log

Trong hệ thống có replica đọc hoặc standby, thay đổi dữ liệu lớn có thể làm tăng lượng log cần truyền và áp dụng. Nếu primary tạo WAL/binlog nhanh hơn replica có thể xử lý, replication lag tăng.

Hệ quả có thể gồm:

- Truy vấn đọc từ replica trả dữ liệu cũ lâu hơn.
- Failover khó dự đoán vì replica chưa bắt kịp.
- Dung lượng lưu log tăng nếu replica hoặc consumer log chậm.
- Backup hoặc CDC pipeline bị trễ.
- Ứng dụng có read-after-write qua replica nhìn thấy dữ liệu chưa cập nhật.

Trước migration lớn, cần xác định replica nào phục vụ truy vấn, mức lag tối đa có thể chấp nhận và cách hệ thống xử lý khi lag vượt ngưỡng. Trong khi chạy, theo dõi lag theo thời gian và giảm tốc backfill nếu cần.

Không nên chỉ theo dõi CPU của primary. Một migration có thể chạy ổn ở primary nhưng làm replica chậm dần, gây tác động tới các dịch vụ đọc dữ liệu hoặc khả năng phục hồi.

## 11. Dung lượng đĩa và tài nguyên tạm

Một thao tác rewrite bảng hoặc tạo index có thể cần thêm dung lượng để lưu cấu trúc mới trước khi cấu trúc cũ được giải phóng. Transaction log, temp file, sort file, snapshot và backup cũng có thể làm dung lượng tăng trong cùng thời gian.

Nếu hết dung lượng giữa migration, database có thể không hoàn tất thao tác hoặc không thể ghi thêm transaction. Phục hồi có thể phức tạp hơn nhiều so với việc dừng một lệnh ứng dụng thông thường.

Trước khi chạy, cần ước lượng:

- Dung lượng bảng và index hiện tại.
- Kích thước cấu trúc mới dự kiến.
- Dung lượng temporary space cần thiết cho thao tác.
- WAL/binlog hoặc transaction log phát sinh.
- Tăng trưởng dữ liệu bình thường trong cửa sổ migration.
- Dung lượng backup, snapshot và khả năng lưu giữ.

Ước lượng nên dựa trên số đo hoặc thử nghiệm với bản sao dữ liệu đại diện. Không nên giả định index mới có kích thước bằng chính xác một tỷ lệ cố định của bảng vì nó phụ thuộc kiểu dữ liệu, độ chọn lọc, fill factor, compression và engine.

## 12. Expand–migrate–contract giảm rủi ro khi đổi schema

Với ứng dụng cần duy trì hoạt động trong khi triển khai, thay đổi schema nên được chia thành các bước tương thích:

1. **Expand:** thêm cấu trúc mới theo cách mã cũ vẫn hoạt động. Ví dụ thêm cột nullable hoặc bảng mới.
2. **Deploy:** đưa mã có khả năng đọc dữ liệu cũ và mới vào môi trường; chưa xóa cấu trúc cũ.
3. **Migrate:** backfill dữ liệu cũ theo batch và xác minh kết quả.
4. **Switch:** chuyển luồng đọc/ghi sang cấu trúc mới, có thể theo feature flag hoặc cohort.
5. **Observe:** theo dõi lỗi, dữ liệu thiếu, chênh lệch và tải database.
6. **Contract:** chỉ xóa cột, index hoặc bảng cũ khi không còn phiên bản hay consumer nào phụ thuộc.

Ví dụ, để đổi cột **full_name** thành **display_name**, không nên đổi tên cột ngay khi deploy mã mới nếu phiên bản cũ còn truy vấn **full_name**. Có thể thêm **display_name**, triển khai mã đọc cả hai và ghi theo chính sách chuyển tiếp, backfill dữ liệu, chuyển truy vấn, rồi mới xóa **full_name** ở một lần phát hành sau.

Expand–migrate–contract không làm mọi migration trở nên không khóa. Nó giúp chia tác động thành các bước nhỏ, có thể quan sát và tương thích hơn. Mỗi bước vẫn cần đánh giá lock, thời gian chạy, dung lượng và khả năng rollback.

## 13. Migration chạy cùng lúc với rolling deployment

Nếu pipeline triển khai mã và migration cùng một thời điểm, cần xác định thứ tự. Một số thay đổi cần schema mới trước khi mã mới khởi động; một số thay đổi cần triển khai mã tương thích trước rồi mới chạy migration.

Một quy trình có thể gồm:

- Chạy preflight để xác minh đúng database, schema và phiên bản hiện tại.
- Kiểm tra migration đã được áp dụng hay chưa để tránh chạy lặp ngoài ý muốn.
- Áp dụng thay đổi mở rộng tương thích với mã cũ.
- Triển khai mã mới theo rolling update.
- Chạy backfill độc lập hoặc theo job có giới hạn.
- Xác minh dữ liệu và hành vi ứng dụng.
- Chỉ thực hiện bước contract ở release sau khi cửa sổ rollback kết thúc.

Không nên để mọi replica tự chạy cùng một migration lúc khởi động nếu migration không được thiết kế để phối hợp đồng thời. Có thể dùng migration job riêng, advisory lock hoặc cơ chế serialization của công cụ. Cần biết lock đó chỉ bảo vệ các job dùng cùng cơ chế, không tự ngăn thao tác thủ công hay công cụ khác.

Migration nên có lịch sử phiên bản và trạng thái rõ ràng. Tuy nhiên, bản ghi migration thành công không thay thế việc xác minh dữ liệu thực tế; một job có thể hoàn tất nhưng chỉ cập nhật được một phần nếu logic migration được chia batch.

## 14. Lock timeout và statement timeout: ví dụ thực hành

Với PostgreSQL, có thể đặt giới hạn thời gian chờ khóa và thời gian thực thi câu lệnh trong phạm vi session hoặc transaction:

~~~sql
SET lock_timeout = '3s';
SET statement_timeout = '15min';

ALTER TABLE orders
ADD COLUMN delivery_note text;
~~~

Các giá trị trên chỉ minh họa. Thời gian phù hợp cần được chọn theo engine, kích thước bảng và cửa sổ thay đổi. Nếu không lấy được khóa trong ba giây, câu lệnh thất bại thay vì chờ lâu và giữ hàng đợi. Statement timeout giới hạn tổng thời gian thực thi theo cấu hình của PostgreSQL.

Với MySQL, có các cơ chế như **lock_wait_timeout** cho metadata lock và các thiết lập timeout liên quan đến statement hoặc transaction tùy phiên bản. Cần phân biệt metadata lock wait với InnoDB row lock wait; chúng không phải cùng một loại chờ và không nhất thiết dùng chung một tham số.

Không sao chép nguyên câu lệnh hoặc tham số giữa các hệ quản trị. Hãy kiểm tra đúng tài liệu phiên bản đang chạy, xác minh phạm vi session/global và thử hành vi khi timeout trên môi trường tương đương.

## 15. Quan sát lock và tiến độ migration

Một migration cần có khả năng quan sát trước, trong và sau khi chạy. Chỉ nhìn log “migration started” và “migration completed” không đủ để biết tác động.

Nên theo dõi:

- Thời điểm bắt đầu, thời gian chờ lock và thời gian thực thi.
- Session đang chặn và session đang bị chặn.
- Lock mode hoặc wait event nếu engine cung cấp.
- Số dòng đã xử lý, batch hiện tại và tốc độ backfill.
- CPU, memory, disk I/O và temporary space.
- Transaction log, WAL/binlog và replication lag.
- Query latency, connection pool usage và tỷ lệ timeout của ứng dụng.
- Deadlock, lock timeout và lỗi constraint.
- Tiến độ index build hoặc trạng thái index sau khi tạo.

Với PostgreSQL, các view như pg_stat_activity, pg_locks và các view tiến độ phù hợp có thể hỗ trợ điều tra. Với MySQL, Performance Schema, metadata_locks, process list và InnoDB status có thể cung cấp thông tin. Tên view và trường cụ thể phụ thuộc phiên bản.

Dashboard nên phân biệt tải do migration với tải nghiệp vụ. Gắn migration ID hoặc job identity vào log giúp người vận hành nhận diện truy vấn nào thuộc công việc thay đổi dữ liệu. Không ghi dữ liệu nhạy cảm hoặc giá trị bí mật trong log SQL.

## 16. Dừng hoặc hủy migration có an toàn không?

Hủy một lệnh migration không đồng nghĩa database luôn trở về trạng thái ban đầu. Khả năng rollback phụ thuộc engine, loại DDL, transaction boundary và trạng thái thao tác.

Một số DDL trong PostgreSQL có thể nằm trong transaction và được rollback cùng transaction; một số thao tác như CREATE INDEX CONCURRENTLY không chạy trong transaction block thông thường. Với MySQL, nhiều DDL có implicit commit hoặc atomic DDL theo phạm vi và phiên bản; không nên giả định có thể rollback bằng ROLLBACK như một UPDATE thông thường.

Trước khi chạy, cần xác định:

- DDL có transactional hay không trên engine và phiên bản hiện tại?
- Nếu client mất kết nối, thao tác phía database có tiếp tục không?
- Có thể hủy bằng lệnh nào và trạng thái sau khi hủy là gì?
- Nếu index hoặc bảng trung gian được tạo một phần, cách nhận diện và dọn dẹp ra sao?
- Nếu backfill dừng giữa chừng, checkpoint có cho phép tiếp tục an toàn không?
- Nếu schema đã thay đổi nhưng ứng dụng chưa deploy, phiên bản hiện tại có tiếp tục hoạt động không?

Với thao tác không thể rollback trực tiếp, phương án phục hồi có thể là chạy migration bù, xóa cấu trúc trung gian sau khi xác minh, hoặc forward fix. Không xóa đối tượng ngay khi thấy job thất bại; trước hết cần xác định database đã hoàn tất đến bước nào.

## 17. Lập kế hoạch cửa sổ thay đổi và điều kiện dừng

Một migration có tác động đáng kể cần kế hoạch vận hành:

1. **Đánh giá trước:** kích thước dữ liệu, truy vấn phụ thuộc, lock cần lấy, dung lượng và thời gian dự kiến.
2. **Thử nghiệm:** chạy trên bản sao dữ liệu đại diện, đo thời gian, lock và tải.
3. **Chọn cửa sổ:** tránh thời điểm tải cao hoặc batch nghiệp vụ quan trọng nếu migration có thể gây tranh chấp.
4. **Chuẩn bị phục hồi:** backup phù hợp, checkpoint, migration bù hoặc forward fix.
5. **Đặt ngưỡng:** lock wait, query latency, replication lag, disk usage và connection pool.
6. **Chạy có giám sát:** theo dõi người chịu trách nhiệm và điều kiện dừng.
7. **Xác minh:** kiểm tra schema, số dòng, constraint, index và hành vi ứng dụng.
8. **Đóng thay đổi:** ghi nhận kết quả, thời gian thực tế và bài học cho lần sau.

Điều kiện dừng nên được xác định trước. Ví dụ: replication lag vượt ngưỡng trong thời gian liên tục, dung lượng đĩa xuống dưới mức an toàn, latency nghiệp vụ tăng mạnh hoặc migration không lấy được khóa trong deadline. Khi điều kiện dừng xuất hiện, cần biết thao tác có thể hủy an toàn hay phải để hoàn tất; quyết định không nên chỉ dựa vào một cảnh báo đơn lẻ.

## 18. Ví dụ: thêm index cho bảng orders lớn

Một dịch vụ order API cần index trên **created_at** để cải thiện truy vấn báo cáo. Bảng orders có hàng chục triệu dòng và vẫn nhận INSERT liên tục.

**Trước khi chạy:** nhóm xem query plan để xác nhận index cần thiết, ước lượng dung lượng, kiểm tra transaction dài, xác định replication lag baseline và thử tạo index trên bản sao dữ liệu tương đương. Nhóm chọn phương thức online/concurrent được engine hỗ trợ.

**Trong khi chạy:** migration có lock timeout phù hợp, được theo dõi CPU, I/O, disk, latency và replication lag. Nếu database quá tải hoặc replica tụt quá xa, nhóm có thể dừng hoặc giảm tải theo cách đã xác minh cho thao tác đó.

**Sau khi chạy:** nhóm xác nhận index tồn tại và ở trạng thái hợp lệ, kiểm tra query plan có sử dụng index khi phù hợp, so sánh latency truy vấn và xác nhận replication đã bắt kịp. Nếu index tạo thất bại, nhóm kiểm tra trạng thái đối tượng trước khi chạy lại để tránh tạo trùng hoặc để lại index không hợp lệ.

Ví dụ này cho thấy tạo index là thay đổi có tác động đến tài nguyên và luồng ghi, dù không thay đổi logic nghiệp vụ trực tiếp. Chỉ kiểm tra rằng câu lệnh DDL trả về thành công là chưa đủ.

## 19. Checklist đánh giá lock và thời gian chạy migration

Trước khi áp dụng DDL hoặc backfill lên môi trường production, nhóm có thể rà soát:

- [ ] Đã xác định database engine, phiên bản và hành vi DDL tương ứng.
- [ ] Đã biết loại khóa và các giai đoạn có thể cần khóa mạnh.
- [ ] Đã kiểm tra transaction dài, session idle in transaction và blocker.
- [ ] Đã đánh giá thao tác có rewrite bảng, scan dữ liệu hoặc tạo cấu trúc tạm không.
- [ ] Đã kiểm tra hỗ trợ online/concurrent và giới hạn cụ thể của engine.
- [ ] Lock timeout, statement timeout và deadline tổng được cấu hình có chủ đích.
- [ ] Backfill được chia batch, idempotent, resumable và có throttling.
- [ ] Đã tính WAL/binlog, replication lag, dung lượng đĩa và temporary space.
- [ ] Đã xác minh ứng dụng cũ và mới tương thích với trạng thái schema trung gian.
- [ ] Có migration job được serialize, không để nhiều replica chạy DDL đồng thời.
- [ ] Có metrics và logs để quan sát blocker, wait time, tiến độ và tải database.
- [ ] Đã xác định DDL có thể rollback hay cần forward fix/migration bù.
- [ ] Có ngưỡng dừng và người chịu trách nhiệm trong cửa sổ thay đổi.
- [ ] Sau migration đã xác minh schema, dữ liệu, index, constraint và hành vi ứng dụng.

Thay đổi lược đồ có thể ảnh hưởng đến production thông qua khóa, thời gian chờ, rewrite dữ liệu và tải phát sinh. Nhóm cần đánh giá đúng hành vi của database engine, giữ transaction ngắn, đặt timeout, chia backfill thành batch và theo dõi replication cùng tài nguyên. Khi migration được triển khai theo các bước tương thích, có điều kiện dừng và có bằng chứng xác minh sau khi chạy, thay đổi dữ liệu sẽ ít gây bất ngờ hơn và dễ phối hợp với rollout ứng dụng.
