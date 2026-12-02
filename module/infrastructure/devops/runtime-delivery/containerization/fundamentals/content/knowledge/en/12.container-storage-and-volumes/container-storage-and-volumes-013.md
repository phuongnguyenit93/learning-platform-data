# Sao lưu, phục hồi và kiểm chứng tính nhất quán của dữ liệu

Container có thể được tạo lại từ image, nhưng dữ liệu ứng dụng cần tồn tại qua các lần restart, recreate hoặc nâng cấp. Vì vậy, dữ liệu quan trọng phải được lưu trên named volume, bind mount hoặc hệ thống lưu trữ bền vững và có quy trình sao lưu riêng. Một bản backup chỉ hữu ích khi có thể phục hồi được và dữ liệu sau phục hồi nhất quán với trạng thái ứng dụng tại một thời điểm xác định. Quy trình cần xác định phạm vi dữ liệu, cách ngăn ghi trong lúc sao lưu, phương thức backup phù hợp với từng loại dữ liệu và cách kiểm chứng sau restore.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này tập trung vào vòng đời bảo vệ dữ liệu container: xác định nơi dữ liệu được lưu, tạo bản sao lưu, phục hồi vào môi trường sạch, kiểm tra tính toàn vẹn và nhất quán, đặt mục tiêu RPO/RTO và diễn tập khôi phục.

## 1. Xác định dữ liệu cần bảo vệ

Trước khi thiết kế backup, cần biết dữ liệu nằm ở đâu. Container có nhiều lớp lưu trữ với vòng đời khác nhau:

| Nơi lưu dữ liệu | Đặc điểm | Cách bảo vệ |
|---|---|---|
| Image layer | Nội dung đóng gói khi build image, thường bất biến khi container chạy | Lưu image trong registry đáng tin cậy; quản lý tag/digest và Dockerfile |
| Writable layer của container | Dữ liệu phát sinh khi container chạy, gắn với vòng đời container | Không dùng làm nơi lưu dữ liệu quan trọng; chuyển dữ liệu cần giữ sang volume hoặc bind mount |
| Named volume | Docker quản lý vòng đời volume độc lập với container | Backup nội dung volume hoặc dùng snapshot/backup của storage backend |
| Bind mount | Dữ liệu nằm ở đường dẫn cụ thể trên host | Backup source path bằng công cụ filesystem hoặc snapshot của host |
| tmpfs | Lưu trong bộ nhớ, mất khi container dừng hoặc bị xóa | Không xem là nơi lưu dữ liệu bền vững; xuất dữ liệu cần giữ trước khi container kết thúc |
| Storage bên ngoài | Ví dụ object storage, NFS hoặc dịch vụ database | Dùng cơ chế backup và restore phù hợp với hệ thống đó |

Lệnh docker commit tạo image từ filesystem của container nhưng không sao chép dữ liệu trong volume theo cách backup volume. Vì vậy, commit container không thay thế backup dữ liệu.

Kiểm tra các mount của container:

~~~bash
docker inspect --format '{{json .Mounts}}' app
~~~

Liệt kê volume:

~~~bash
docker volume ls
~~~

Xem thông tin một volume:

~~~bash
docker volume inspect app-data
~~~

Không giả định mọi dữ liệu của ứng dụng đều nằm trong một volume. Ví dụ, ứng dụng có thể lưu file upload trong bind mount, dữ liệu giao dịch trong volume database và log trong stdout/stderr. Phải lập danh mục tất cả thành phần cần phục hồi để tránh tình trạng database có bản backup nhưng file đính kèm bị thiếu.

## 2. Backup, restore và tính nhất quán có ý nghĩa gì?

- **Backup:** tạo một bản sao có thể lưu giữ độc lập với hệ thống đang chạy.
- **Restore:** đưa dữ liệu từ bản backup về một volume, filesystem hoặc hệ thống đích để ứng dụng có thể sử dụng.
- **Integrity (tính toàn vẹn):** dữ liệu backup không bị hỏng hoặc thay đổi ngoài dự kiến; có thể kiểm tra bằng checksum, định dạng và công cụ xác minh.
- **Consistency (tính nhất quán):** dữ liệu được phục hồi thỏa mãn các quy tắc của ứng dụng và database, phản ánh một trạng thái hợp lệ.
- **Recoverability (khả năng phục hồi):** có thể hoàn tất quy trình restore trong điều kiện thực tế và đạt được mục tiêu thời gian/dữ liệu.

Một file archive có checksum đúng vẫn có thể chứa dữ liệu không nhất quán nếu bản sao được tạo đúng lúc ứng dụng đang cập nhật nhiều file liên quan. Ngược lại, một database dump hợp lệ vẫn chưa đủ để phục hồi ứng dụng nếu thiếu file upload hoặc cấu hình tương ứng.

Backup cần bảo đảm cả hai mặt: bản sao không bị hỏng và các thành phần của ứng dụng tương ứng với cùng một điểm phục hồi.

## 3. Phân biệt crash-consistent và application-consistent

Tính nhất quán của bản backup phụ thuộc cách tạo bản sao:

| Kiểu backup | Ý nghĩa | Ví dụ |
|---|---|---|
| Crash-consistent | Giống trạng thái filesystem sau một sự cố mất điện; dữ liệu đã flush có thể còn, dữ liệu đang ghi có thể chưa hoàn tất | Snapshot volume khi ứng dụng vẫn đang ghi mà không có cơ chế phối hợp |
| Filesystem-consistent | Filesystem được đóng băng hoặc snapshot theo cơ chế bảo đảm cấu trúc filesystem nhất quán | Snapshot sau khi quiesce filesystem bằng công cụ phù hợp |
| Application-consistent | Ứng dụng được yêu cầu flush, checkpoint hoặc tạm dừng ghi để snapshot phản ánh trạng thái hợp lệ | Database native backup, checkpoint hoặc quy trình pause/quiesce ứng dụng |

Đối với database, sao chép trực tiếp thư mục dữ liệu đang hoạt động bằng tar hoặc copy file thông thường có thể tạo ra bản sao không thể khởi động hoặc không khôi phục được. Database thường có buffer trong RAM, transaction đang mở, WAL/redo log và metadata cần được phối hợp.

Hãy ưu tiên công cụ backup native của database. Nếu sử dụng snapshot ở tầng storage, làm theo quy trình của database và storage backend để flush/checkpoint hoặc freeze dữ liệu phù hợp trước khi chụp snapshot.

Với ứng dụng lưu nhiều file liên quan, ví dụ một file metadata trỏ tới các file upload, cần ngăn thay đổi trong khoảng thời gian tạo backup hoặc dùng snapshot nhất quán cho toàn bộ vùng dữ liệu. Nếu không, metadata có thể tham chiếu đến file chưa được backup hoặc file đã bị xóa sau khi metadata được sao lưu.

## 4. Xác định RPO và RTO

Hai mục tiêu cần được xác định trước khi chọn lịch backup:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường được diễn đạt thành khoảng thời gian. RPO 15 phút nghĩa là tổ chức muốn khôi phục đến điểm không cũ hơn khoảng 15 phút trước sự cố.
- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để đưa dịch vụ trở lại hoạt động sau sự cố.

Ví dụ:

| Loại dữ liệu | RPO mục tiêu | RTO mục tiêu | Cách bảo vệ gợi ý |
|---|---:|---:|---|
| File cấu hình ít thay đổi | 24 giờ | 2 giờ | Backup khi thay đổi và bản sao định kỳ |
| File upload của người dùng | 1 giờ | 4 giờ | Snapshot/backup định kỳ, lưu bản sao ngoài host |
| Database giao dịch | 5 phút | 1 giờ | Full backup kết hợp WAL/archive log hoặc cơ chế native tương ứng |
| Cache có thể tạo lại | Không yêu cầu hoặc theo nghiệp vụ | 2 giờ | Tái tạo từ nguồn dữ liệu chính |

Đây chỉ là ví dụ minh họa. RPO/RTO thực tế phải dựa trên yêu cầu nghiệp vụ, dung lượng, tốc độ thay đổi, chi phí lưu trữ và năng lực phục hồi.

Lịch backup cần đáp ứng RPO. Quy trình restore, dung lượng mạng, tốc độ đọc bản backup, thời gian khởi tạo database và kiểm tra ứng dụng quyết định RTO. Chỉ tăng tần suất backup không tự động giúp restore nhanh hơn.

## 5. Xây dựng chiến lược backup

Một chiến lược phù hợp thường kết hợp nhiều lớp:

1. **Full backup:** tạo bản sao đầy đủ của phạm vi dữ liệu đã chọn.
2. **Incremental backup:** lưu phần thay đổi kể từ lần backup gần nhất theo cơ chế của công cụ.
3. **Differential backup:** lưu thay đổi kể từ lần full backup gần nhất.
4. **Transaction log/WAL archive:** lưu log giao dịch để phục hồi đến một thời điểm cụ thể nếu database hỗ trợ.
5. **Snapshot:** tạo ảnh chụp trạng thái ở tầng filesystem hoặc storage.
6. **Logical export:** xuất dữ liệu ở mức bảng, schema hoặc database bằng công cụ native.

Các loại backup có ưu/nhược điểm khác nhau. Incremental tiết kiệm dung lượng nhưng restore có thể phải ghép nhiều chuỗi backup. Full backup dễ phục hồi hơn nhưng tốn thời gian và dung lượng. Point-in-time recovery cần full/base backup cùng chuỗi log liên tục và đúng thứ tự.

Áp dụng quy tắc 3-2-1 như một nguyên tắc tham khảo:

- Giữ ít nhất ba bản sao dữ liệu.
- Lưu trên ít nhất hai loại phương tiện hoặc hệ thống lưu trữ khác nhau.
- Có ít nhất một bản sao ngoài host/site chính.

Với dữ liệu quan trọng, cân nhắc thêm bản sao immutable hoặc có cơ chế chống xóa/sửa trong thời hạn lưu giữ. Nếu backup luôn nằm trên cùng Docker host với volume gốc, sự cố mất host hoặc ransomware có thể làm mất cả dữ liệu lẫn backup.

## 6. Chuẩn bị backup cho named volume

Named volume có vòng đời độc lập với container. Có thể tạo volume:

~~~bash
docker volume create app-data
~~~

Chạy ứng dụng với volume:

~~~bash
docker run -d --name app \
  --mount type=volume,source=app-data,target=/app/data \
  my-app:1.0
~~~

Khi cần backup dữ liệu file trong volume, có thể dùng một container helper gắn volume vào chế độ chỉ đọc và gắn thư mục backup trên host vào vị trí ghi archive.

Tạo thư mục backup trên host:

~~~bash
mkdir -p ./backups
BACKUP_DIR="$(cd ./backups && pwd)"
~~~

Tạo archive:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data,target=/source,readonly \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup" \
  alpine:3.20 \
  sh -c 'tar -czf /backup/app-data.tar.gz -C /source .'
~~~

Trong ví dụ:

- Volume app-data được gắn tại /source ở chế độ read-only.
- Thư mục backups trên host được gắn tại /backup.
- tar đọc nội dung volume và ghi archive ra host.
- Container helper bị xóa sau khi hoàn tất nhờ --rm; volume gốc vẫn còn.

Đây là cách sao lưu dữ liệu file tổng quát. Nếu volume đang chứa database hoạt động, không coi archive tar đơn thuần là bản backup application-consistent. Hãy dùng native database backup hoặc dừng/quiesce database theo đúng quy trình trước khi copy filesystem.

## 7. Backup bind mount

Với bind mount, dữ liệu gốc nằm ở source path trên host. Có thể dùng công cụ backup của host, snapshot filesystem hoặc container helper tương tự named volume.

Ví dụ source path:

~~~bash
mkdir -p ./app-data ./backups
BACKUP_SOURCE="$(cd ./app-data && pwd)"
BACKUP_DIR="$(cd ./backups && pwd)"
~~~

Tạo archive:

~~~bash
docker run --rm \
  --mount "type=bind,source=$BACKUP_SOURCE,target=/source,readonly" \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup" \
  alpine:3.20 \
  sh -c 'tar -czf /backup/app-files.tar.gz -C /source .'
~~~

Đường dẫn source được hiểu trên máy chạy Docker daemon. Với Docker Desktop hoặc remote context, cần xác nhận thư mục đó được chia sẻ hoặc tồn tại trên đúng host. Không giả định thư mục local của máy chạy CLI tự động có mặt trên remote daemon.

Nếu ứng dụng vẫn đang ghi vào source, archive có thể chứa các file ở những thời điểm khác nhau. Đối với dữ liệu cần tính nhất quán, tạm dừng writer, dùng snapshot phối hợp hoặc backup native của ứng dụng.

## 8. Kiểm tra archive và checksum

Sau khi tạo backup, cần xác nhận archive có thể đọc và không bị thay đổi ngoài dự kiến.

Kiểm tra danh sách file:

~~~bash
tar -tzf ./backups/app-data.tar.gz
~~~

Tạo checksum:

~~~bash
sha256sum ./backups/app-data.tar.gz > ./backups/app-data.tar.gz.sha256
~~~

Kiểm tra checksum:

~~~bash
sha256sum -c ./backups/app-data.tar.gz.sha256
~~~

Checksum phát hiện hỏng hoặc thay đổi so với giá trị đã ghi nhận. Nó không chứng minh nội dung backup đúng về mặt nghiệp vụ hoặc database có thể khởi động. Cần thêm kiểm tra định dạng và restore thử.

Lưu checksum ở vị trí độc lập hoặc bảo vệ cùng metadata backup. Nếu kẻ tấn công có thể sửa cả archive và file checksum, checksum đặt cạnh nhau không đủ để chứng minh nguồn gốc; có thể dùng chữ ký hoặc hệ thống lưu trữ immutable.

## 9. Phục hồi volume vào volume mới

Không nên ghi đè ngay volume production khi chưa kiểm tra backup. Tạo một volume mới để phục hồi thử:

~~~bash
docker volume create app-data-restore
~~~

Giải nén archive vào volume mới:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data-restore,target=/target \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup,readonly" \
  alpine:3.20 \
  sh -c 'tar -xzf /backup/app-data.tar.gz -C /target'
~~~

Kiểm tra dữ liệu đã phục hồi:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data-restore,target=/data,readonly \
  alpine:3.20 \
  find /data -maxdepth 2 -type f -print
~~~

Phục hồi vào volume mới giúp giữ nguyên dữ liệu hiện tại và dễ so sánh kết quả. Khi đã xác minh đầy đủ, có thể cấu hình container thử nghiệm hoặc môi trường phục hồi dùng volume mới.

Nếu restore vào volume đã có dữ liệu, file cũ có thể còn sót lại khi archive không chứa chúng. Để tránh trạng thái pha trộn, ưu tiên volume trống hoặc xóa nội dung đích theo một quy trình có xác nhận rõ ràng trước khi giải nén.

## 10. Phục hồi bind mount

Để phục hồi bind mount, tạo một thư mục đích riêng trên host:

~~~bash
mkdir -p ./restore-data
RESTORE_DIR="$(cd ./restore-data && pwd)"
~~~

Giải nén:

~~~bash
docker run --rm \
  --mount "type=bind,source=$RESTORE_DIR,target=/target" \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup,readonly" \
  alpine:3.20 \
  sh -c 'tar -xzf /backup/app-files.tar.gz -C /target'
~~~

Kiểm tra ownership, permission và nội dung trước khi cấu hình ứng dụng dùng thư mục này. UID/GID trong archive có thể khác user chạy ứng dụng ở môi trường phục hồi; điều chỉnh theo chính sách quyền của host và container, không mở quyền 777 một cách tùy tiện.

## 11. Backup database bằng công cụ native

Database có transaction, buffer, journal hoặc write-ahead log. Copy file trong thư mục dữ liệu khi database đang hoạt động không phải phương pháp backup mặc định an toàn. Dùng công cụ native để tạo bản backup nhất quán theo cơ chế database.

Ví dụ PostgreSQL chạy trong container tên postgres-db. Tạo logical backup định dạng custom:

~~~bash
mkdir -p ./backups
docker exec -i postgres-db \
  pg_dump -U appuser -d appdb -Fc \
  > ./backups/appdb.dump
~~~

Không dùng -t khi chuyển dữ liệu nhị phân qua stdout; TTY có thể làm thay đổi stream. Credential database nên được cấp qua cơ chế phù hợp trong container hoặc secret manager, không đặt password trực tiếp trong câu lệnh được lưu vào history.

Kiểm tra cấu trúc archive:

~~~bash
pg_restore --list ./backups/appdb.dump
~~~

Phục hồi thử vào database mới:

~~~bash
docker exec postgres-db \
  createdb -U appuser appdb_restore

docker exec -i postgres-db \
  pg_restore -U appuser -d appdb_restore --no-owner \
  < ./backups/appdb.dump
~~~

Ví dụ giả định role appuser có quyền tạo database và restore schema/object cần thiết. Trong môi trường thực tế, có thể cần chuẩn bị role, extension, tablespace hoặc quyền sở hữu phù hợp trước khi restore.

Với database lớn hoặc cần point-in-time recovery, cân nhắc physical/base backup và lưu trữ WAL liên tục theo tài liệu chính thức của database. Logical dump phù hợp với nhiều tình huống di chuyển, kiểm tra và phục hồi ở mức schema/database, nhưng có thể chậm và cần nhiều thời gian restore hơn physical backup.

## 12. Tạo backup nhất quán cho ứng dụng nhiều thành phần

Một ứng dụng có thể lưu trạng thái ở nhiều nơi:

- Database lưu metadata, trạng thái giao dịch và quan hệ giữa các bản ghi.
- Volume hoặc bind mount lưu file upload, tài liệu hoặc ảnh.
- Object storage lưu tệp lớn.
- Message broker lưu message chưa xử lý.
- Configuration chứa khóa định danh hoặc tham số ảnh hưởng cách giải mã dữ liệu.

Nếu backup từng thành phần ở các thời điểm khác nhau, trạng thái phục hồi có thể không khớp. Ví dụ database đã ghi bản ghi upload mới nhưng file upload chưa nằm trong backup; hoặc file đã được backup nhưng transaction database tương ứng chưa commit.

Một quy trình có thể gồm:

1. Đưa ứng dụng vào maintenance hoặc ngừng nhận thao tác ghi mới.
2. Chờ các request và transaction đang xử lý hoàn tất theo chính sách.
3. Tạm dừng worker ghi dữ liệu hoặc đưa queue về trạng thái có thể khôi phục.
4. Tạo database backup hoặc checkpoint theo công cụ native.
5. Snapshot/backup file và volume liên quan tại cùng khoảng thời gian nhất quán.
6. Ghi lại timestamp, database position/LSN hoặc metadata cần thiết để ghép các bản sao.
7. Khởi động lại writer sau khi xác nhận backup hoàn tất.
8. Kiểm tra khả năng phục hồi của toàn bộ tập backup.

Nếu nền tảng hỗ trợ snapshot nhất quán cho nhiều volume, vẫn cần hiểu snapshot bảo đảm ở mức filesystem hay application. Một snapshot đồng thời ở storage layer có thể chỉ crash-consistent nếu ứng dụng chưa flush dữ liệu.

## 13. Dừng container hay backup khi ứng dụng đang chạy?

Không có một lựa chọn duy nhất cho mọi loại dữ liệu:

| Phương pháp | Phù hợp khi | Điểm cần chú ý |
|---|---|---|
| Dừng ứng dụng rồi copy volume | Dữ liệu file đơn giản, có thể chấp nhận downtime | Đợi tiến trình thoát sạch và xác nhận không còn writer |
| Backup native khi ứng dụng chạy | Database có công cụ hỗ trợ online backup | Tuân thủ cơ chế snapshot/transaction/log của database |
| Snapshot storage | Backend hỗ trợ snapshot nhanh | Phối hợp flush/quiesce để đạt consistency cần thiết |
| Tạm dừng writer trong thời gian ngắn | Ứng dụng có nhiều file liên quan | Cần xác định điểm bắt đầu/kết thúc và kiểm soát worker |
| Backup không gián đoạn | Hệ thống có cơ chế replication/backup chuyên dụng | Phải kiểm chứng consistency và khả năng phục hồi của giải pháp |

Nếu chọn dừng container, có thể dùng:

~~~bash
docker stop --time 60 app
~~~

Đợi container dừng hoàn toàn trước khi copy dữ liệu. Với database, graceful shutdown thường giúp database flush/checkpoint theo cơ chế của nó. Sau backup, khởi động lại:

~~~bash
docker start app
~~~

Nếu ứng dụng gồm nhiều container, cần điều phối thứ tự dừng và khởi động để không còn worker tiếp tục ghi vào volume trong lúc backup.

## 14. Kiểm chứng tính toàn vẹn sau backup và restore

Kiểm chứng nên thực hiện ở nhiều lớp:

**Lớp file/archive**

- Archive mở được và liệt kê được nội dung.
- Checksum khớp với giá trị đã ghi nhận.
- Số lượng file, tổng dung lượng và các file quan trọng phù hợp.
- Ownership, permission và symlink được giữ đúng theo yêu cầu.

**Lớp database**

- Công cụ restore đọc được backup.
- Database khởi động và hoàn tất recovery.
- Schema, index, constraint và extension cần thiết tồn tại.
- Query kiểm tra nghiệp vụ trả về kết quả hợp lệ.
- Có thể kiểm tra foreign key, số lượng bản ghi hoặc tổng kiểm soát theo nghiệp vụ.

**Lớp ứng dụng**

- Ứng dụng kết nối được database và storage đã phục hồi.
- Người dùng thử nghiệm có thể đọc các bản ghi và file tương ứng.
- Các chức năng tạo/đọc/cập nhật quan trọng hoạt động.
- Log không có lỗi dữ liệu hoặc migration ngoài dự kiến.
- Health check và giám sát trở lại trạng thái bình thường.

Ví dụ kiểm tra một file sau restore:

~~~bash
sha256sum ./restore-data/important-file.bin
~~~

So sánh với checksum đã ghi nhận tại thời điểm backup hoặc manifest dữ liệu. Không thể so sánh với checksum mới tạo từ chính file vừa phục hồi rồi kết luận dữ liệu đúng; cần một giá trị tham chiếu độc lập.

## 15. Kiểm thử restore trong môi trường cô lập

Backup chưa được kiểm chứng bằng restore vẫn là một giả định. Hãy định kỳ phục hồi vào môi trường tách biệt:

1. Chọn một backup theo lịch hoặc một mốc khôi phục.
2. Xác minh checksum và metadata backup.
3. Tạo volume/database mới, không dùng production data.
4. Restore toàn bộ thành phần cần thiết.
5. Chạy kiểm tra filesystem, database và ứng dụng.
6. Đo thời gian từ lúc bắt đầu đến khi dịch vụ sẵn sàng.
7. Ghi lại lỗi, bước thủ công và dung lượng cần thiết.
8. Cập nhật runbook và khắc phục các bước không đạt RPO/RTO.

Không restore thử đè lên volume production. Dùng project Compose, network, database và secret riêng cho môi trường phục hồi để tránh ứng dụng thử nghiệm ghi nhầm vào hệ thống thật.

Một cuộc diễn tập chỉ thành công khi đội vận hành có thể thực hiện theo tài liệu và đạt mục tiêu thời gian, không phụ thuộc vào trí nhớ của người đã tạo backup.

## 16. Lưu trữ, mã hóa và retention

Backup thường chứa dữ liệu nhạy cảm tương đương hệ thống gốc. Cần bảo vệ cả lúc truyền và lúc lưu:

- Mã hóa backup trước khi gửi tới object storage hoặc vị trí ngoài host.
- Dùng TLS cho đường truyền tới kho backup.
- Giới hạn quyền đọc, ghi, xóa theo vai trò.
- Tách credential backup khỏi credential ứng dụng.
- Không lưu secret trong tên file, log hoặc metadata công khai.
- Có bản sao ngoài host/site và cân nhắc immutable retention.
- Theo dõi dung lượng, thời hạn lưu và lỗi job.
- Xóa backup hết hạn theo chính sách được phê duyệt, không xóa nhầm bản cuối cùng có thể phục hồi.

Đặt quy tắc retention rõ ràng, ví dụ giữ backup hàng ngày trong một khoảng thời gian, hàng tuần lâu hơn và hàng tháng theo yêu cầu tuân thủ. Con số cụ thể phụ thuộc nghiệp vụ, dung lượng và quy định dữ liệu.

## 17. Quản lý backup trong Docker Compose

Một volume được khai báo trong Compose có thể được backup bằng helper container hoặc công cụ host. Ví dụ:

~~~yaml
services:
  app:
    image: my-app:1.0
    volumes:
      - app-data:/app/data
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  app-data:
  db-data:
~~~

Tên volume thực tế có thể được Compose gắn prefix theo project. Kiểm tra bằng:

~~~bash
docker compose ps
docker volume ls
docker volume inspect <actual-volume-name>
~~~

Không suy ra tên volume chỉ từ key trong file Compose khi có project name, external volume hoặc cấu hình name tùy chỉnh. Xác định volume thực tế trước khi backup.

Với database, dùng công cụ native như pg_dump/pg_basebackup theo yêu cầu thay vì chỉ tar thư mục data đang hoạt động. Với app-data chứa file, backup volume theo quy trình nhất quán. Nếu hai volume cần khớp với cùng trạng thái database, phối hợp thời điểm backup hoặc dùng cơ chế snapshot/maintenance chung.

## 18. Khôi phục dịch vụ theo trình tự

Một runbook phục hồi tổng quát có thể theo thứ tự:

1. Xác định sự cố, mốc backup cần dùng và phạm vi dữ liệu bị ảnh hưởng.
2. Tạo hạ tầng đích: network, volume, secret và cấu hình.
3. Phục hồi database và transaction log đến điểm mục tiêu nếu có.
4. Phục hồi file/object storage tương ứng với cùng điểm dữ liệu.
5. Kiểm tra schema, dữ liệu, checksum và quan hệ giữa metadata với file.
6. Triển khai ứng dụng với endpoint và credential của môi trường phục hồi.
7. Chạy smoke test, health check và kiểm tra nghiệp vụ.
8. Chuyển traffic khi người phụ trách xác nhận dữ liệu hợp lệ.
9. Theo dõi lỗi và hiệu năng sau cutover.
10. Lưu biên bản thời gian, backup đã dùng và kết quả kiểm chứng.

Nếu cần point-in-time recovery, phải bảo đảm chuỗi WAL/log liên tục đến đúng mốc. Không ghép một database ở thời điểm T với file storage ở thời điểm T+1 nếu nghiệp vụ cần chúng đồng bộ.

## 19. Lỗi thường gặp trong backup và restore

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Archive có nhưng restore thiếu file | Backup sai source hoặc file đang thay đổi khi copy | Kiểm tra mount, manifest và tạo bản backup nhất quán |
| Database không khởi động sau khi copy volume | Copy thư mục dữ liệu khi database đang chạy | Dùng native backup hoặc snapshot theo hướng dẫn database |
| Checksum sai | File bị hỏng hoặc thay đổi sau backup | Lấy bản sao khác, kiểm tra truyền tải và storage |
| Restore xong ứng dụng báo permission denied | UID/GID hoặc ownership không phù hợp | Điều chỉnh owner/mode theo user runtime |
| Database có record nhưng thiếu file đính kèm | Backup database và file storage không cùng mốc | Phối hợp writer, snapshot và metadata thời điểm |
| Restore kéo dài vượt RTO | Dung lượng lớn, nhiều bước thủ công hoặc thiếu tài nguyên | Đo restore, tối ưu chiến lược và diễn tập định kỳ |
| Backup chỉ nằm trên host bị hỏng | Không có bản sao ngoài host | Sao chép sang hệ thống lưu trữ độc lập |
| Volume không tìm thấy khi phục hồi | Nhầm tên volume Compose hoặc project | Inspect volume thực tế và đối chiếu metadata |
| Archive giải nén nhưng database không hợp lệ | Backup file-level không application-consistent | Restore bằng công cụ native và kiểm tra database |
| Không đủ dung lượng đích | Chưa tính dung lượng giải nén và tăng trưởng | Kiểm tra dung lượng trước restore, chuẩn bị capacity |

## 20. Thực hành backup và restore một named volume

### Bước 1: Tạo volume và dữ liệu thử nghiệm

~~~bash
docker volume create lab-data

docker run --rm \
  --mount type=volume,source=lab-data,target=/data \
  alpine:3.20 \
  sh -c 'mkdir -p /data/reports && printf "report-v1\n" > /data/reports/report.txt'
~~~

### Bước 2: Tạo backup

~~~bash
mkdir -p ./backups
BACKUP_DIR="$(cd ./backups && pwd)"

docker run --rm \
  --mount type=volume,source=lab-data,target=/source,readonly \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup" \
  alpine:3.20 \
  sh -c 'tar -czf /backup/lab-data.tar.gz -C /source .'
~~~

### Bước 3: Kiểm tra backup

~~~bash
tar -tzf ./backups/lab-data.tar.gz
sha256sum ./backups/lab-data.tar.gz > ./backups/lab-data.tar.gz.sha256
sha256sum -c ./backups/lab-data.tar.gz.sha256
~~~

### Bước 4: Phục hồi vào volume mới

~~~bash
docker volume create lab-data-restore

docker run --rm \
  --mount type=volume,source=lab-data-restore,target=/target \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup,readonly" \
  alpine:3.20 \
  sh -c 'tar -xzf /backup/lab-data.tar.gz -C /target'
~~~

### Bước 5: Đối chiếu dữ liệu

~~~bash
docker run --rm \
  --mount type=volume,source=lab-data-restore,target=/data,readonly \
  alpine:3.20 \
  cat /data/reports/report.txt
~~~

Kết quả mong đợi là nội dung report-v1. Trong bài lab này dữ liệu không được cập nhật đồng thời, nên copy file là phù hợp. Với database hoặc ứng dụng đang ghi nhiều file, cần thêm cơ chế quiesce hoặc backup native.

### Bước 6: Dọn tài nguyên lab

~~~bash
docker volume rm lab-data lab-data-restore
~~~

Chỉ xóa volume sau khi đã hoàn tất kiểm tra và không còn container sử dụng chúng. Không chạy lệnh prune trên môi trường có dữ liệu thật nếu chưa xác định chính xác phạm vi cần xóa.

## 21. Checklist vận hành backup và restore

Trước khi coi một quy trình backup là hoàn chỉnh, xác nhận:

- Đã lập danh mục writable layer, volume, bind mount, database và storage ngoài.
- Dữ liệu quan trọng không phụ thuộc writable layer hoặc tmpfs.
- RPO và RTO được xác định và đo bằng diễn tập.
- Đã chọn phương thức backup phù hợp: file-level, native database, snapshot hoặc kết hợp.
- Writer được dừng/quiesce hoặc công cụ backup bảo đảm consistency.
- Các thành phần liên quan được backup tại cùng một điểm phục hồi.
- Archive và checksum được kiểm tra.
- Backup được mã hóa, giới hạn quyền và lưu ngoài host.
- Có retention, giám sát job và cảnh báo khi backup thất bại.
- Restore được thử trên volume/database/môi trường cô lập.
- Ownership, permission, schema, constraint và dữ liệu nghiệp vụ được kiểm tra.
- Runbook có thứ tự phục hồi, người chịu trách nhiệm và tiêu chí cutover.
- Có bản sao immutable hoặc cơ chế chống sửa/xóa nếu yêu cầu rủi ro cần.

## Kết luận

Backup dữ liệu container cần bao phủ đúng nơi dữ liệu thực sự tồn tại và tạo ra bản sao có thể phục hồi. Named volume và bind mount có thể được archive hoặc snapshot, nhưng database đang hoạt động cần native backup hoặc cơ chế quiesce phù hợp để bảo đảm tính nhất quán. Sau khi backup, kiểm tra checksum và cấu trúc; sau khi restore, kiểm tra file, database, quan hệ dữ liệu và chức năng ứng dụng trong môi trường cô lập. Xác định RPO/RTO, lưu bản sao ngoài host, mã hóa và diễn tập restore định kỳ giúp biến backup thành khả năng phục hồi thực tế.
