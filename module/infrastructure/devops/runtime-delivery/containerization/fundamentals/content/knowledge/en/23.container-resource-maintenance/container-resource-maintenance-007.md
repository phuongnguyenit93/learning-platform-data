# Kiểm tra backup và quyền sở hữu dữ liệu trước khi xóa volume

Xóa Docker volume có thể làm mất dữ liệu lâu dài của ứng dụng. Trước khi thực hiện, cần xác định volume chứa dữ liệu gì, service nào đang hoặc từng sử dụng nó, ai chịu trách nhiệm về dữ liệu, backup có nhất quán và phục hồi được hay không, cùng các yêu cầu lưu trữ và retention. Một volume không còn được container sử dụng chưa chắc đã là dữ liệu rác; container đã dừng vẫn có thể tham chiếu volume, và một volume không còn tham chiếu có thể vẫn chứa dữ liệu cần giữ để audit, rollback hoặc khôi phục.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này trình bày cách kiểm kê volume, xác định quyền sở hữu dữ liệu, tạo và xác minh backup, thử phục hồi, rồi mới quyết định xóa volume theo phạm vi đã xác nhận.

## 1. Vì sao phải kiểm tra trước khi xóa volume?

Container có thể được tạo lại từ image, nhưng dữ liệu trong volume thường tồn tại độc lập với vòng đời container. Database files, uploaded documents, queue state, application state, certificates hoặc dữ liệu người dùng có thể nằm trong volume.

Các thao tác có thể gây mất dữ liệu:

- Xóa named volume bằng docker volume rm.
- Xóa container kèm anonymous volume bằng docker rm -v.
- Dùng docker compose down -v để xóa các volume được Compose quản lý trong project.
- Dùng docker volume prune để xóa volume không được container tham chiếu.
- Xóa thủ công thư mục host được bind mount.
- Xóa volume trên storage backend hoặc volume plugin.

Không thể dựa vào tên volume, tuổi volume hoặc việc container hiện không chạy để kết luận dữ liệu có thể xóa. Trước hết phải xác định mục đích, chủ sở hữu và khả năng khôi phục.

## 2. Phân biệt container lifecycle và volume lifecycle

Container và volume có lifecycle khác nhau:

- Container là instance được tạo từ image, có writable layer và cấu hình runtime.
- Named volume có vòng đời riêng do Docker quản lý hoặc do volume driver bên ngoài quản lý.
- Anonymous volume được tạo mà không có tên do người dùng chọn; nó vẫn có thể tồn tại sau khi container bị xóa.
- Bind mount ánh xạ trực tiếp một đường dẫn host; dữ liệu nằm trên filesystem host chứ không phải Docker-managed volume.
- tmpfs là vùng lưu trữ tạm trong memory, không có mục đích giữ dữ liệu bền vững qua vòng đời host.

Xóa container không đồng nghĩa xóa named volume. Ngược lại, một số lệnh có tùy chọn xóa volume có thể làm mất dữ liệu ngay cả khi người vận hành chỉ định dọn project.

## 3. Các loại mount và phạm vi xóa

| Loại mount | Dữ liệu nằm ở đâu | Cách quản lý/xóa |
|---|---|---|
| Named volume | Docker volume store hoặc storage driver | Kiểm kê và xóa bằng Docker volume command hoặc driver |
| Anonymous volume | Docker volume store, tên do Docker tạo | Có thể bị xóa qua docker rm -v hoặc prune tùy trạng thái |
| Bind mount | Đường dẫn cụ thể trên host | Docker volume rm không xóa; cần quản lý file trên host |
| tmpfs | Memory của host | Biến mất khi mount/container kết thúc; không dùng như backup bền vững |
| Volume plugin | Storage bên ngoài như NFS hoặc hệ thống chuyên dụng | Tuân theo lifecycle và snapshot policy của driver/backend |

Trước khi thao tác, xác định đúng loại mount. Không dùng lệnh xóa volume cho bind mount và không xóa thư mục host chỉ vì nó có tên giống volume.

## 4. Kiểm kê volume trước khi quyết định

Liệt kê volume:

~~~bash
docker volume ls
~~~

Xem chi tiết một volume:

~~~bash
docker volume inspect app-data
~~~

Thông tin cần xem:

- Name: tên volume.
- Driver: local hoặc volume driver khác.
- Mountpoint: vị trí mount do Docker/driver cung cấp nếu có.
- Scope: phạm vi local hoặc global tùy driver.
- Labels: metadata do Compose, pipeline hoặc người vận hành gắn.
- Options: tùy chọn cấu hình driver.

Có thể in một số trường:

~~~bash
docker volume inspect --format 'name={{.Name}} driver={{.Driver}} scope={{.Scope}} mountpoint={{.Mountpoint}} labels={{json .Labels}}' app-data
~~~

Mountpoint có thể không có ý nghĩa hoặc không được hiển thị với volume plugin từ xa. Không truy cập hoặc sửa trực tiếp thư mục nội bộ của Docker data root để thay thế giao diện quản lý volume.

## 5. Tìm container đang hoặc đã sử dụng volume

Container ở trạng thái stopped vẫn có thể giữ tham chiếu tới volume. Vì vậy, phải kiểm tra cả container đang chạy lẫn container đã dừng.

~~~bash
docker ps -a --filter volume=app-data
~~~

Xem danh sách container:

~~~bash
docker ps -a
~~~

Kiểm tra mount của một container:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Hoặc đọc toàn bộ cấu hình:

~~~bash
docker inspect api
~~~

Ghi lại container name/ID, service, project, mount source, mount destination, read/write mode và thời điểm hoạt động gần nhất. Không xóa container trước khi biết volume nào đang được gắn và dữ liệu nào nằm trong writable layer của container.

## 6. Nhận diện volume do Docker Compose quản lý

Compose thường gắn nhãn để nhận diện project và resource. Xem container:

~~~bash
docker inspect --format '{{json .Config.Labels}}' api
~~~

Xem labels của volume:

~~~bash
docker volume inspect --format '{{json .Labels}}' app-data
~~~

Các label thường gặp có thể chứa project name, volume key hoặc Compose version. Tên volume có thể được Compose tạo bằng cách ghép project name và logical volume name.

Không suy ra volume thuộc project nào chỉ từ tiền tố tên. Kiểm tra labels, Compose configuration và container mounts để xác nhận.

Liệt kê project Compose:

~~~bash
docker compose ls
~~~

Nếu có file cấu hình của project, render cấu hình trước khi thao tác:

~~~bash
docker compose config
~~~

Không chạy down -v chỉ để xem project còn hoạt động hay không. Lệnh đó có thể xóa dữ liệu.

## 7. Xác định quyền sở hữu dữ liệu

Quyền sở hữu dữ liệu có ít nhất hai nghĩa cần phân biệt:

1. **Data ownership về nghiệp vụ:** team/service hoặc người chịu trách nhiệm về nội dung, retention, quyền truy cập và quyết định xóa.
2. **Filesystem ownership:** UID/GID, Windows SID/ACL hoặc identity mà hệ điều hành dùng để kiểm soát truy cập file.

Hai loại ownership này không thay thế nhau. Một thư mục có owner UID 10001 không chứng minh team nào được quyền xóa dữ liệu. Ngược lại, team sở hữu ứng dụng có thể không có quyền đọc file nếu filesystem permission không cho phép.

Trước khi xóa, xác định:

- Ứng dụng hoặc service tạo dữ liệu.
- Team chịu trách nhiệm dữ liệu.
- Data owner hoặc người có thẩm quyền phê duyệt retention/deletion.
- Loại dữ liệu và mức độ nhạy cảm.
- Môi trường: development, test, staging hay production.
- Backup owner và nơi lưu backup.
- Yêu cầu pháp lý, audit, retention hoặc legal hold nếu có.

Nếu không xác định được chủ sở hữu nghiệp vụ, coi volume là chưa đủ điều kiện xóa và chuyển cho người phụ trách xác minh.

## 8. Kiểm tra filesystem ownership và permission

Với local volume trên Linux host, có thể xem metadata thông qua container helper được kiểm soát:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data,target=/data,readonly \
  alpine:3.20 \
  sh -c 'ls -lan /data; stat -c "%u:%g %a %n" /data'
~~~

UID/GID số quan trọng hơn username hiển thị vì tên user trong host và container có thể khác nhau. Nếu cần kiểm tra file con, dùng find/stat phù hợp với kích thước dữ liệu và không thực hiện thao tác ghi.

Với volume driver từ xa, helper container có thể không phản ánh đầy đủ ACL hoặc metadata phía storage server. Cần dùng công cụ quản trị của backend.

Trên Windows host, kiểm tra ACL bằng:

~~~powershell
Get-Acl C:\data\app | Format-List
icacls C:\data\app
~~~

Không đổi owner hoặc ACL trong bước kiểm kê. Chỉ thu thập thông tin và ghi nhận identity cần thiết để restore có thể khôi phục quyền truy cập.

## 9. Xác định dữ liệu nào cần backup

Không phải mọi volume đều có cùng giá trị. Phân loại trước:

| Nhóm dữ liệu | Ví dụ | Cách bảo vệ thường dùng |
|---|---|---|
| Database | PostgreSQL, MySQL, SQL Server data | Backup native của database hoặc physical backup được hỗ trợ |
| File người dùng | Upload, document, media | File backup, snapshot hoặc object storage replication |
| Application state | Index, queue, cache bền vững | Theo khả năng tái tạo và yêu cầu mất dữ liệu |
| Configuration | Config, certificate, key | Backup có mã hóa và access control chặt |
| Temporary/cache | Cache có thể tái tạo | Xác nhận có thể tạo lại và không chứa state duy nhất |
| Audit/log | Audit trail, event archive | Tuân thủ retention và immutability nếu yêu cầu |

Một volume có thể chứa nhiều loại dữ liệu. Không xóa toàn bộ volume chỉ vì một phần là cache.

## 10. Kiểm tra chính sách backup và retention

Trước khi tạo backup, xác nhận:

- RPO: lượng dữ liệu tối đa có thể chấp nhận mất.
- RTO: thời gian mục tiêu để khôi phục.
- Tần suất backup và thời điểm backup thành công gần nhất.
- Retention period và các bản backup phải giữ.
- Mã hóa khi truyền và khi lưu.
- Quyền đọc/restore backup.
- Backup có nằm ở failure domain khác với volume nguồn không.
- Có bản sao off-host/off-site hoặc immutable nếu yêu cầu không.
- Ai chịu trách nhiệm kiểm tra và restore.

Backup lưu cùng filesystem hoặc cùng host với volume nguồn không bảo vệ được khi host/storage bị hỏng hoặc bị xóa nhầm. Chọn đích backup độc lập theo chính sách của tổ chức.

Không suy ra backup tồn tại chỉ từ việc có một file archive mang tên giống volume. Phải kiểm tra metadata, checksum, thời điểm, nguồn và khả năng restore.

## 11. Tính nhất quán của backup

Backup file-level đơn giản có thể tạo archive trong lúc ứng dụng vẫn ghi dữ liệu. Với dữ liệu đang thay đổi, bản backup có thể chứa trạng thái không nhất quán.

Các cách tạo backup:

- **Cold backup:** dừng ứng dụng một cách có kiểm soát rồi sao lưu dữ liệu khi không còn ghi.
- **Quiesced backup:** yêu cầu ứng dụng flush hoặc tạm ngừng ghi trước khi snapshot/copy.
- **Application-native backup:** dùng công cụ backup của database hoặc ứng dụng để tạo bản sao nhất quán.
- **Storage snapshot:** snapshot ở tầng storage với cơ chế consistency được nhà cung cấp hỗ trợ.
- **Filesystem copy nóng:** chỉ dùng khi ứng dụng/filesystem đảm bảo cách copy đó an toàn.

Docker không tự làm cho file copy từ một volume đang được ghi trở thành backup nhất quán. Việc mount volume read-only trong helper container chỉ ngăn helper ghi vào volume; nó không dừng writer khác.

## 12. Backup database bằng công cụ native

Với database, ưu tiên phương pháp backup được database engine hỗ trợ. Ví dụ PostgreSQL logical backup:

~~~bash
mkdir -p backups
docker exec postgres \
  pg_dump -U app -d appdb -Fc \
  > backups/appdb.dump
~~~

Lệnh ví dụ cần điều chỉnh user/database và authentication theo môi trường. Không dùng TTY cho output archive nhị phân vì TTY có thể làm biến đổi luồng dữ liệu. Bảo vệ file backup vì nó có thể chứa toàn bộ dữ liệu ứng dụng.

Với PostgreSQL, cần phân biệt logical dump và physical backup. Physical backup/WAL có yêu cầu riêng về phiên bản, checkpoint, consistency và quy trình restore.

Với MySQL/MariaDB, chọn mysqldump hoặc công cụ physical backup phù hợp engine, storage engine và yêu cầu consistency. Với SQL Server, dùng backup command/tool được hỗ trợ. Không copy trực tiếp thư mục data đang hoạt động như thể đó là một backup native hợp lệ.

Sau backup, kiểm tra exit code, kích thước file, log của công cụ và khả năng restore vào database test.

## 13. Backup file volume bằng helper container

Với dữ liệu file không có cơ chế native riêng, có thể dùng helper container để đọc named volume và ghi archive ra một thư mục backup trên host.

Ví dụ trên Linux host, với thư mục backup đã được tạo và có đủ dung lượng:

~~~bash
mkdir -p backups

docker run --rm --user 0:0 \
  --mount type=volume,source=app-data,target=/source,readonly \
  --mount type=bind,source="$PWD/backups",target=/backup \
  debian:bookworm-slim \
  sh -ceu 'tar --numeric-owner --acls --xattrs --sparse -czpf /backup/app-data-2026-12-01.tar.gz -C /source .'
~~~

Ví dụ dùng GNU tar trong Debian để giữ numeric owner, ACL, extended attributes và sparse file khi filesystem/công cụ hỗ trợ. Trong môi trường thực tế, nên pin helper image bằng digest và lấy từ registry tin cậy.

Lệnh chạy helper bằng UID 0 bên trong container để đọc được các file bị hạn chế quyền. Nếu Docker dùng rootless mode hoặc user namespace remapping, UID 0 trong container không nhất thiết là root host và quyền đọc có thể khác. Không bật privileged chỉ để backup; xử lý quyền theo mô hình runtime và storage.

Với volume rất lớn, cân nhắc snapshot hoặc công cụ backup chuyên dụng để tránh tạo archive quá lớn, thời gian đọc kéo dài hoặc ảnh hưởng I/O của ứng dụng.

## 14. Backup bind mount

Bind mount là một đường dẫn host, không phải named volume. Trước tiên xác định đúng source path từ container inspect:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Sau đó dùng công cụ backup của host hoặc storage platform. Ví dụ archive thư mục trên Linux:

~~~bash
tar --numeric-owner --acls --xattrs --sparse \
  -czpf backups/app-config-2026-12-01.tar.gz \
  -C /srv/app config
~~~

Lệnh phải chạy trên host có source path thật. Với remote Docker context, path ở máy chạy CLI có thể không phải source path trên daemon host.

Không xóa thư mục bind mount bằng docker volume rm. Docker không quản lý lifecycle của thư mục host đó.

## 15. Lưu metadata ownership cùng backup

Một backup chỉ chứa nội dung file có thể chưa đủ để khôi phục ứng dụng. Cần giữ metadata liên quan:

- UID/GID số của file và thư mục.
- Mode bits.
- ACL.
- Extended attributes.
- SELinux labels nếu cần và công cụ backup hỗ trợ.
- Symbolic links và hard links.
- Sparse file metadata nếu có.
- Volume name, driver và options.
- Source application/version và thời điểm backup.

Đối với Windows volume, lưu ACL/SID và metadata theo khả năng của công cụ backup Windows/storage. Không chuyển đổi ACL thành POSIX mode bits một cách tùy tiện.

Tạo manifest backup ghi rõ:

| Trường | Ví dụ nội dung |
|---|---|
| Backup ID | mã định danh duy nhất |
| Source volume | app-data |
| Volume driver | local hoặc tên driver |
| Application | service và version |
| Source image | repository@digest |
| Backup method | native dump, tar, snapshot |
| Consistency | cold, quiesced, native, crash-consistent |
| Created at | timestamp và timezone |
| Data owner | team/service chịu trách nhiệm |
| Filesystem owner | UID/GID hoặc ACL/SID |
| Checksum | SHA-256 hoặc checksum theo policy |
| Encryption | thuật toán/key reference theo policy |
| Retention | ngày hết hạn hoặc chính sách giữ |

Không ghi secret, private key hoặc nội dung nhạy cảm vào manifest.

## 16. Kiểm tra checksum và tính toàn vẹn

Sau khi tạo archive, tạo checksum:

~~~bash
sha256sum backups/app-data-2026-12-01.tar.gz \
  > backups/app-data-2026-12-01.tar.gz.sha256
~~~

Kiểm tra lại:

~~~bash
sha256sum -c backups/app-data-2026-12-01.tar.gz.sha256
~~~

Checksum giúp phát hiện thay đổi hoặc hỏng dữ liệu trong quá trình lưu/chuyển. Nó không chứng minh backup có thể phục hồi thành công hoặc dữ liệu ứng dụng nhất quán.

Kiểm tra cấu trúc archive:

~~~bash
tar -tzf backups/app-data-2026-12-01.tar.gz
~~~

Đối chiếu kích thước, số file, log backup và manifest với kỳ vọng. Nếu backup mã hóa, xác nhận key có thể truy cập theo quy trình khôi phục và không lưu key cạnh archive theo cách làm mất tác dụng mã hóa.

## 17. Kiểm thử restore trước khi xóa nguồn

Một backup chỉ được xem là có thể sử dụng khi đã kiểm tra khả năng phục hồi. Tạo volume thử nghiệm riêng:

~~~bash
docker volume create app-data-restore-test
~~~

Khôi phục archive vào volume mới:

~~~bash
docker run --rm --user 0:0 \
  --mount type=volume,source=app-data-restore-test,target=/restore \
  --mount type=bind,source="$PWD/backups",target=/backup,readonly \
  debian:bookworm-slim \
  sh -ceu 'tar --numeric-owner --same-owner --acls --xattrs -xzpf /backup/app-data-2026-12-01.tar.gz -C /restore'
~~~

Việc giữ numeric ownership phụ thuộc filesystem, user namespace, quyền helper và hỗ trợ của tar. Nếu restore chạy không phải root hoặc qua user namespace, owner có thể được ánh xạ khác; cần kiểm tra kết quả và điều chỉnh theo runtime target.

Không restore thử đè lên volume production. Dùng volume mới hoặc môi trường cô lập có cùng phiên bản ứng dụng/database.

## 18. Kiểm tra dữ liệu sau restore

Sau khi giải nén:

- So sánh checksum file hoặc manifest nếu có.
- Kiểm tra số lượng file và tổng dung lượng.
- Kiểm tra UID/GID, mode, ACL và xattrs.
- Kiểm tra symbolic link và cấu trúc thư mục.
- Khởi chạy ứng dụng thử trong network cô lập.
- Chạy database integrity check hoặc query kiểm chứng.
- Kiểm tra khả năng đọc/ghi theo đúng user của ứng dụng.
- Xác nhận dữ liệu nghiệp vụ quan trọng hiện diện.

Restore thành công ở mức tar exit code chưa chứng minh ứng dụng có thể sử dụng dữ liệu. Phải có test theo loại workload. Với database, chạy restore bằng database engine đúng version và xác minh truy vấn/consistency.

## 19. Xác minh backup ở nơi lưu độc lập

Trước khi xóa volume nguồn, xác nhận backup:

- Đã được upload tới đích lưu trữ đã phê duyệt.
- Không chỉ nằm trong cùng Docker host hoặc cùng filesystem.
- Có mã hóa và quyền truy cập phù hợp.
- Có checksum sau upload.
- Có retention/immutability nếu yêu cầu.
- Có người/team chịu trách nhiệm restore.
- Có key hoặc credential cần thiết để giải mã.
- Có bản restore test hoặc bằng chứng restore gần đây phù hợp.

Nếu volume thuộc production hoặc chứa dữ liệu không thể tái tạo, cần có bản backup đã kiểm chứng theo chính sách. Nếu chưa có, dừng bước xóa.

## 20. Kiểm tra container đang sử dụng volume

Docker thường từ chối xóa volume còn được container tham chiếu. Dù vậy, không nên dựa vào lỗi đó làm biện pháp kiểm soát duy nhất.

Kiểm tra:

~~~bash
docker ps -a --filter volume=app-data
~~~

Nếu có kết quả, xác định container/service còn cần volume hay không. Một container exited có thể được giữ để điều tra hoặc khởi động lại.

Kiểm tra tất cả mount của container:

~~~bash
docker inspect --format '{{.Name}} {{json .Mounts}}' api
~~~

Với Compose, kiểm tra service và project đang tham chiếu volume trước khi dùng lệnh down. Với volume plugin, kiểm tra consumer trên các host hoặc cluster khác theo khả năng của driver; phạm vi tham chiếu có thể vượt ra ngoài Docker daemon hiện tại.

## 21. Phân biệt unused với disposable

Volume unused nghĩa là Docker không thấy container hiện tại tham chiếu nó theo phạm vi mà daemon quản lý. Disposable nghĩa là chủ sở hữu dữ liệu đã xác nhận có thể xóa.

Hai khái niệm không giống nhau:

- Volume của container đã xóa có thể là dữ liệu cần restore.
- Volume thuộc ứng dụng tạm thời có thể vẫn cần giữ theo retention.
- Volume orphan sau migration có thể là bản rollback.
- Volume không được mount trong daemon hiện tại có thể đang được quản lý bởi storage backend hoặc host khác.
- Volume mang label cũ có thể vẫn chứa dữ liệu audit.

Không dùng docker volume prune làm cách xác định dữ liệu rác. Prune là thao tác xóa, không phải công cụ phân loại ownership.

## 22. Xóa named volume có kiểm soát

Chỉ sau khi xác minh data owner, backup, restore, retention và consumer, mới xóa đúng volume:

~~~bash
docker volume rm app-data
~~~

Nếu volume còn được sử dụng, Docker có thể từ chối. Không cố vượt qua bằng cách xóa thư mục nội bộ trong Docker Root Dir.

Sau lệnh xóa, kiểm tra:

~~~bash
docker volume inspect app-data
~~~

Lệnh inspect sẽ báo không tìm thấy nếu volume đã bị xóa. Đồng thời ghi nhận thời điểm, người thực hiện, volume name/driver, backup ID và lý do xóa theo quy trình vận hành.

Không dùng wildcard hoặc lệnh xóa hàng loạt khi mục tiêu chỉ là một volume.

## 23. Hiểu tác động của docker rm và docker rm -v

Xóa container:

~~~bash
docker rm api
~~~

Lệnh này xóa container đã dừng; named volume được mount vào container không tự động bị xóa.

Xóa container cùng anonymous volume gắn với nó:

~~~bash
docker rm -v api
~~~

Tùy chọn -v loại bỏ anonymous volume được gắn với container. Named volume không bị xóa theo cách này.

Trước khi xóa container, kiểm tra:

- Container có đang dừng không.
- Writable layer có dữ liệu chưa được đưa vào volume không.
- Anonymous volume có dữ liệu cần giữ không.
- Named volume nào được mount.
- Logs/inspect cần lưu cho audit hoặc troubleshooting.

Nếu cần giữ anonymous volume, chuyển dữ liệu sang named volume hoặc backup trước khi xóa container.

## 24. Hiểu tác động của docker compose down -v

Lệnh:

~~~bash
docker compose down -v
~~~

có thể xóa named volumes được khai báo trong Compose project và anonymous volumes gắn với container của project. External volumes không bị xóa bởi Compose down -v, nhưng vẫn phải xác minh external volume thực tế và backend policy.

Lệnh down không phải chỉ là dừng service. Thêm -v thay đổi dữ liệu bền vững và có thể làm mất database hoặc file người dùng.

Trước khi chạy:

1. Xác định project name và đúng file Compose.
2. Render cấu hình với đúng override/profile.
3. Kiểm tra danh sách volume được khai báo và volume thực tế.
4. Kiểm tra external volumes và named volumes.
5. Xác nhận backup/restore và retention.
6. Chỉ dùng -v khi mục tiêu thật sự là xóa các volume thuộc project.

Nếu chỉ cần dừng và xóa container/network nhưng giữ volume, dùng docker compose down không kèm -v.

## 25. Rủi ro của docker volume prune

Lệnh prune xóa volume không được container tham chiếu theo phạm vi của daemon:

~~~bash
docker volume prune
~~~

Trên các phiên bản Docker hỗ trợ tùy chọn all, lệnh:

~~~bash
docker volume prune -a
~~~

có thể xóa tất cả volume không được container sử dụng, bao gồm cả named volume. Cần kiểm tra phiên bản Docker và semantics của lệnh trước khi vận hành.

Prune không biết data owner, retention, backup status hay mục đích rollback của volume. Một volume production orphan có thể bị xóa dù vẫn cần giữ.

Không chạy prune trong quy trình xóa một volume cụ thể. Kiểm kê và xóa đúng volume sau khi có bằng chứng.

## 26. Bind mount không được quản lý bằng docker volume rm

Với bind mount, source là path trên host. Docker volume ls không liệt kê nó như named volume và docker volume rm không xóa dữ liệu source.

Kiểm tra source:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Sau đó xác minh path trên đúng host Docker daemon:

~~~bash
stat -c '%u:%g %a %n' /srv/app/data
findmnt -T /srv/app/data
~~~

Nếu cần xóa bind mount, thao tác file trên host phải tuân theo quy trình data deletion riêng. Không chạy rm -rf chỉ vì container đã bị xóa. Xác minh path canonical, filesystem, symlink, mountpoint và owner trước khi thực hiện.

## 27. Volume driver và storage bên ngoài

Với NFS, CIFS, cloud disk hoặc volume plugin:

- Docker volume inspect có thể chỉ cung cấp một phần metadata.
- Volume có thể được mount từ storage server dùng chung nhiều host.
- Snapshot/backup thường do storage backend quản lý.
- Xóa volume object có thể khác với xóa dữ liệu trên backend.
- Driver có thể có semantics riêng về detach, delete, retain hoặc snapshot.

Trước khi xóa, kiểm tra tài liệu và policy của driver. Xác nhận volume không được host/container khác sử dụng. Đừng giả định Docker daemon local biết mọi consumer trên storage cluster.

Với storage quan trọng, tạo snapshot/backup qua API hoặc công cụ được nhà cung cấp hỗ trợ, sau đó kiểm tra restore trên một volume mới.

## 28. Kiểm tra backup có cùng phiên bản ứng dụng/database

Khả năng restore phụ thuộc tương thích phiên bản:

- Database major version.
- Schema migration level.
- Application version.
- Extension/plugin.
- Encoding, collation và locale.
- Encryption key version.
- Format của backup tool.

Ghi các phiên bản này vào backup manifest. Nếu restore cần image cũ, lưu image digest hoặc tài liệu cách lấy image đó.

Không chỉ giữ file backup mà bỏ mất key giải mã, credential hoặc phiên bản phần mềm cần để phục hồi. Backup phải đi cùng hướng dẫn khôi phục.

## 29. Mã hóa và bảo vệ backup

Backup có thể chứa dữ liệu nhạy cảm tương đương dữ liệu production. Bảo vệ:

- Mã hóa khi truyền và khi lưu.
- Quyền đọc/ghi tối thiểu cho backup operator.
- Key management độc lập với archive.
- Audit access và restore.
- Immutable/WORM retention nếu cần chống xóa/sửa.
- Phân tách môi trường và tenant.
- Không ghi secret vào tên file, command log hoặc manifest.

Không tự đặt mật khẩu đơn giản cho archive rồi coi đó là cơ chế mã hóa đủ mạnh. Dùng giải pháp mã hóa được tổ chức quản lý, có quy trình rotate và recovery key.

## 30. Lập kế hoạch rollback trước khi xóa

Volume có thể là điểm rollback khi nâng phiên bản ứng dụng hoặc database. Trước khi xóa, xác định:

- Bản release mới đã hoạt động ổn định chưa.
- Có cần quay lại image/schema cũ không.
- Backup có tương thích với version cũ không.
- Migration có khả năng downgrade hay cần restore.
- Thời gian giữ bản dữ liệu cũ.
- Ai quyết định kết thúc thời gian rollback.

Không xóa volume cũ ngay sau deploy chỉ vì service mới healthy. Hãy tuân thủ thời gian quan sát và retention đã định.

## 31. Quy trình end-to-end trước khi xóa volume

~~~text
Xác định volume cần xem xét
          |
          v
Kiểm tra driver, labels, mounts
          |
          v
Tìm mọi container/service consumer
          |
          v
Xác định data owner và retention
          |
          v
Phân loại dữ liệu và consistency need
          |
          v
Tạo backup/snapshot phù hợp
          |
          v
Kiểm tra checksum và metadata
          |
          v
Restore thử trên volume riêng
          |
          v
Data owner xác nhận có thể xóa
          |
          v
Xóa đúng volume hoặc giữ lại
          |
          v
Ghi nhận kết quả và backup reference
~~~

Nếu một bước quan trọng không đạt, giữ volume và chuyển vấn đề cho owner xử lý.

## 32. Ví dụ: backup, xác minh và xóa named volume

Giả sử volume app-data được dùng cho file upload. Trước tiên kiểm tra:

~~~bash
docker volume inspect app-data
docker ps -a --filter volume=app-data
~~~

Sau khi xác nhận ứng dụng đã dừng ghi và backup policy cho phép, tạo archive:

~~~bash
mkdir -p backups
docker run --rm --user 0:0 \
  --mount type=volume,source=app-data,target=/source,readonly \
  --mount type=bind,source="$PWD/backups",target=/backup \
  debian:bookworm-slim \
  sh -ceu 'tar --numeric-owner --acls --xattrs --sparse -czpf /backup/app-data.tar.gz -C /source .'
~~~

Tạo và kiểm tra checksum:

~~~bash
sha256sum backups/app-data.tar.gz > backups/app-data.tar.gz.sha256
sha256sum -c backups/app-data.tar.gz.sha256
tar -tzf backups/app-data.tar.gz
~~~

Tạo volume restore riêng và kiểm tra khả năng giải nén:

~~~bash
docker volume create app-data-restore-test
docker run --rm --user 0:0 \
  --mount type=volume,source=app-data-restore-test,target=/restore \
  --mount type=bind,source="$PWD/backups",target=/backup,readonly \
  debian:bookworm-slim \
  sh -ceu 'tar --numeric-owner --same-owner --acls --xattrs -xzpf /backup/app-data.tar.gz -C /restore'
~~~

Chạy ứng dụng test với volume restore, xác nhận file và quyền. Sau khi data owner xác nhận retention và backup, kiểm tra lại consumer:

~~~bash
docker ps -a --filter volume=app-data
~~~

Nếu không còn consumer và đủ điều kiện xóa:

~~~bash
docker volume rm app-data
~~~

Ví dụ không thay thế backup native cho database đang hoạt động. Với database, tạo backup theo công cụ của database và thực hiện restore test phù hợp.

## 33. Những tình huống cần dừng thao tác xóa

Dừng và giữ volume khi:

- Không xác định được data owner hoặc service tạo dữ liệu.
- Volume còn consumer hoặc có container stopped cần giữ.
- Backup chưa hoàn tất hoặc checksum không khớp.
- Chưa thử restore trong khi dữ liệu quan trọng cần bảo toàn.
- Backup nằm cùng failure domain với nguồn.
- Thiếu encryption key hoặc credential restore.
- Backup không nhất quán với database/application.
- Có retention, audit hoặc legal hold chưa hết hạn.
- Storage driver chưa xác nhận semantics xóa.
- Volume có thể là điểm rollback cho migration/deployment.
- Không xác định được path thật của bind mount.

Không dùng thao tác xóa để thử xem Docker có cho phép hay không. Khả năng xóa về mặt kỹ thuật không chứng minh quyết định xóa đúng về mặt dữ liệu.

## 34. Ghi nhận sau khi xóa

Sau khi volume được xóa hợp lệ, lưu:

- Volume name và driver.
- Labels/project/service liên quan.
- Data owner và người xác nhận.
- Lý do và thời điểm xóa.
- Backup ID, vị trí lưu và checksum.
- Kết quả restore test.
- Retention đã kiểm tra.
- Lệnh hoặc ticket thực hiện.
- Trạng thái volume sau thao tác.

Không lưu nội dung nhạy cảm trong audit record. Chỉ giữ metadata đủ để truy vết và khôi phục.

## 35. Checklist trước khi xóa volume

### Nhận diện và ownership

- Đã xác định đúng loại mount.
- Đã kiểm tra volume inspect, driver, labels và options.
- Đã tìm container đang chạy và đã dừng có tham chiếu.
- Đã xác định project/service sử dụng volume.
- Đã xác định data owner về nghiệp vụ.
- Đã ghi nhận UID/GID hoặc Windows ACL cần cho restore.
- Đã kiểm tra retention, audit và legal hold.

### Backup và restore

- Đã chọn backup method phù hợp với loại dữ liệu.
- Ứng dụng/database đã được quiesce hoặc dùng native backup khi cần.
- Backup lưu ở failure domain độc lập.
- Archive/snapshot có checksum hoặc integrity evidence.
- Metadata ownership/ACL/xattrs được giữ theo yêu cầu.
- Encryption key và credential restore còn khả dụng.
- Đã thử restore vào volume/môi trường riêng.
- Ứng dụng/database đọc được dữ liệu sau restore.
- Backup ID, version và retention được ghi nhận.

### Xóa và hậu kiểm

- Data owner xác nhận dữ liệu được phép xóa theo policy.
- Không còn consumer cần volume.
- Lệnh xóa đúng đối tượng, không dùng prune rộng.
- Hiểu rõ tác động của docker rm -v hoặc compose down -v nếu dùng.
- Bind mount được xử lý theo quy trình host path riêng.
- Volume driver/backend đã xác nhận semantics xóa.
- Đã ghi audit record và backup reference.

## Kết luận

Trước khi xóa Docker volume, phải xác định đúng mount type, volume driver, consumer, data owner và filesystem ownership; sau đó chọn backup method phù hợp, bảo đảm consistency, lưu metadata quyền truy cập, kiểm tra checksum và thử restore trên một volume riêng. Named volume, anonymous volume, bind mount và volume plugin có lifecycle khác nhau; docker rm -v, compose down -v và volume prune có phạm vi xóa khác nhau. Chỉ xóa đúng volume sau khi dữ liệu được xác nhận có thể loại bỏ, backup có thể phục hồi và retention đã được đáp ứng. Một volume unused chưa chắc là disposable.
