# Sao lưu cấu hình, phục hồi sự cố và xây dựng runbook vận hành

## 1. Mục tiêu và phạm vi

Nginx thường là điểm vào của nhiều website và API. Một lỗi nhỏ trong virtual host, TLS certificate, upstream hoặc DNS có thể làm gián đoạn nhiều dịch vụ phía sau. Sao lưu cấu hình và chuẩn bị quy trình phục hồi giúp đội vận hành khôi phục dịch vụ có kiểm soát khi máy chủ hỏng, cấu hình sai, certificate hết hạn, dữ liệu bị xóa hoặc một lần triển khai gây lỗi.

Trong module **NETWORK_PROXY_NGINX**, bài này tập trung vào các thành phần cần bảo vệ khi vận hành Nginx làm web server và reverse proxy: cấu hình Nginx, cấu hình triển khai, certificate/key, secret, image/version, dữ liệu persistent của backend, log và tài liệu phụ thuộc. Nội dung cũng hướng dẫn xác định RPO/RTO, lập kế hoạch backup, kiểm tra khả năng restore và viết runbook để người trực có thể thực hiện theo từng bước.

Sau bài học, người học có thể:

- Xác định dữ liệu nào cần backup, dữ liệu nào có thể tái tạo.
- Thiết kế lịch backup, retention, mã hóa và bản sao offsite.
- Sao lưu cấu hình Nginx/Compose, certificate, secret và dữ liệu persistent theo cách nhất quán.
- Phục hồi Nginx trên host/container mới và xác minh traffic.
- Xử lý các sự cố phổ biến như cấu hình lỗi, certificate hết hạn, host mất, volume hỏng và upstream không sẵn sàng.
- Xây dựng runbook có điều kiện kích hoạt, mức độ ưu tiên, lệnh kiểm tra, bước rollback và tiêu chí đóng sự cố.

## 2. Phân biệt backup, restore, disaster recovery và runbook

| Khái niệm | Ý nghĩa | Ví dụ với Nginx |
| --- | --- | --- |
| Backup | Tạo bản sao có thể sử dụng để khôi phục | Lưu Nginx config, Compose file, certificate và volume backend |
| Restore | Đưa dữ liệu/cấu hình từ backup về môi trường đích | Khôi phục /etc/nginx và kiểm tra nginx -t |
| Disaster recovery (DR) | Khôi phục dịch vụ sau sự cố nghiêm trọng ảnh hưởng host/site/vùng | Dựng host mới, phục hồi secret và chuyển traffic |
| Runbook | Hướng dẫn thao tác có thứ tự cho một tác vụ/sự cố cụ thể | Quy trình xử lý 502 hàng loạt hoặc certificate hết hạn |
| Playbook | Quy trình ứng phó rộng hơn, thường có nhiều vai trò và nhánh quyết định | Điều phối sự cố mất toàn bộ reverse proxy cluster |

Backup chỉ có giá trị khi có thể đọc và restore. Một file archive tạo thành công nhưng không có key giải mã, thiếu manifest hoặc thiếu dependency không phải là một phương án phục hồi hoàn chỉnh.

Runbook cần được viết cho người trực có thể chưa từng triển khai hệ thống. Mỗi bước phải nêu mục đích, lệnh hoặc thao tác, kết quả mong đợi và hành động tiếp theo nếu kiểm tra thất bại.

## 3. Xác định RPO và RTO

Hai mục tiêu quan trọng của kế hoạch DR:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, tính theo thời gian. RPO 1 giờ nghĩa là trong kịch bản xấu nhất, dữ liệu mới hơn điểm backup gần nhất có thể mất tối đa khoảng 1 giờ.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ về mức hoạt động được chấp nhận.

Ví dụ minh họa:

| Thành phần | RPO tham khảo | RTO tham khảo | Ghi chú |
| --- | --- | --- | --- |
| Nginx config và Compose file | Gần 0 nếu quản lý bằng Git | 15–30 phút | Có thể checkout revision đã biết tốt |
| TLS certificate và private key | Theo quy trình cấp/renew; phải có bản phục hồi an toàn | 30–60 phút | Có thể cấp lại certificate nếu CA và domain validation sẵn sàng |
| Backend database | Theo chính sách backup/WAL/binlog | Theo mức dịch vụ | Cần backup nhất quán và diễn tập PITR nếu yêu cầu |
| Upload/file persistent | Theo tần suất thay đổi dữ liệu | Theo dung lượng và tốc độ restore | Snapshot hoặc backup incremental |
| Cache Nginx | Thường không yêu cầu RPO | Có thể tái tạo sau khi phục hồi | Cần tính tới tải backend trong lúc cache warm-up |

Các con số chỉ là ví dụ để thảo luận. Chủ dịch vụ và người phụ trách nghiệp vụ phải thống nhất RPO/RTO theo mức độ ảnh hưởng, yêu cầu pháp lý, chi phí và khả năng kỹ thuật.

### 3.1. Ước lượng thời gian phục hồi

RTO không chỉ là thời gian chép file. Tổng thời gian có thể gồm:

1. Phát hiện và xác nhận sự cố.
2. Quyết định chuyển sang phương án DR.
3. Cấp phát host/network/firewall/DNS.
4. Lấy backup và giải mã.
5. Cài runtime hoặc khởi chạy container image.
6. Phục hồi config, secret, certificate và dữ liệu.
7. Kiểm tra Nginx, backend, TLS và health endpoint.
8. Chuyển traffic, theo dõi lỗi và thông báo khôi phục.

Đo các khoảng thời gian này trong diễn tập để biết RTO thực tế. Không lấy thời gian backup hoàn tất làm thời gian khôi phục.

### 3.2. Chọn RPO theo loại dữ liệu

Nginx config ít thay đổi có thể được commit sau mỗi lần chỉnh sửa và backup repository hằng ngày. Database backend có thể thay đổi liên tục nên cần backup native và transaction log/WAL nếu RPO nhỏ. Cache có thể được tạo lại; không nên dùng cùng tần suất backup database cho cache nếu cache không chứa dữ liệu gốc.

## 4. Kiểm kê những gì cần sao lưu

Trước khi thiết kế lịch backup, lập inventory theo từng môi trường và ghi rõ chủ sở hữu, vị trí, dependency, mức độ nhạy cảm và cách restore.

### 4.1. Cấu hình Nginx

Các thành phần thường cần lưu:

- /etc/nginx/nginx.conf.
- Các file conf.d/, sites-available/, sites-enabled/ hoặc thư mục include thực tế của bản phân phối.
- Virtual host, location, upstream, rewrite, map và policy access/rate limit.
- Các file snippet được include từ ngoài thư mục Nginx.
- Cấu hình log format, access/error log destination và logrotate.
- Cấu hình systemd/service, PID path, user/group và các giới hạn OS liên quan nếu đã tùy chỉnh.

Không giả định mọi hệ thống dùng cùng một layout. Ghi lại output nginx -V, nginx -T và package version để biết binary được build với module nào và cấu hình đang include file nào.

nginx -T hữu ích để kiểm kê cấu hình hiệu lực, nhưng output có thể chứa thông tin nội bộ hoặc secret được nhúng nhầm. Lưu và chia sẻ nó như một artifact nhạy cảm; ưu tiên lưu source config đã review trong version control.

### 4.2. Cấu hình triển khai và runtime

Với Docker/Compose hoặc nền tảng container, kiểm kê:

- compose.yaml và các file override.
- Dockerfile, build scripts và file cấu hình image.
- Image registry, tag và digest đã deploy.
- Environment variable names và nguồn cấp giá trị.
- Network, port mapping, volume, health check và restart policy.
- Phiên bản Docker Engine, Compose plugin và Nginx.
- Firewall/security group, DNS record, load balancer và routing bên ngoài.

Không coi container writable layer là bản backup. Container có thể được tạo lại từ image; dữ liệu cần giữ phải nằm trong volume hoặc hệ thống lưu trữ bền vững đã được backup riêng.

### 4.3. Certificate, private key và secret

Kiểm kê certificate chain, private key, file DH parameters nếu có, ACME account/config, API token cấp certificate, credentials truy cập registry và các secret backend mà Nginx/app cần.

Private key và secret phải được backup riêng với mức bảo vệ cao:

- Mã hóa trước khi gửi tới nơi lưu trữ backup.
- Giới hạn quyền đọc theo vai trò và audit việc truy cập.
- Không đưa private key vào Git, image layer, ticket hoặc log.
- Lưu khóa giải mã ở secret manager/KMS hoặc quy trình escrow độc lập với kho backup.
- Có quy trình thu hồi và cấp lại credential nếu nghi ngờ bị lộ.

Nếu certificate có thể cấp lại nhanh từ CA, cân nhắc ưu tiên quy trình re-issue có kiểm soát thay vì lưu nhiều bản private key lâu dài. Nếu cần khôi phục đúng private key (ví dụ certificate pinning hoặc phụ thuộc tích hợp), phải bảo vệ backup tương ứng.

### 4.4. Dữ liệu ứng dụng và backend

Nginx thường không sở hữu dữ liệu nghiệp vụ. Xác định dữ liệu nằm ở database, object storage, file upload, message queue hay volume của backend. Làm việc với chủ sở hữu từng hệ thống để chọn công cụ backup native, retention và quy trình restore.

Ví dụ:

- PostgreSQL: logical backup bằng pg_dump, physical backup và WAL archiving theo yêu cầu PITR.
- MySQL: logical dump hoặc physical backup cùng binlog nếu cần point-in-time recovery.
- File upload: snapshot/backup incremental có kiểm tra checksum.
- Object storage: versioning, replication và lifecycle policy.
- Redis/cache: quyết định rõ dữ liệu là cache tái tạo được hay có trạng thái nghiệp vụ cần persistence.

Không dùng tar để copy thư mục dữ liệu database đang chạy nếu chưa có cơ chế snapshot/backup nhất quán của database engine.

### 4.5. Dữ liệu thường không cần backup

Một số dữ liệu có thể tái tạo:

- Nginx proxy cache nếu origin là nguồn dữ liệu chuẩn.
- Container image layer có thể pull lại từ registry, miễn digest và quyền truy cập được lưu.
- Container runtime state và temporary files.
- Socket, PID file và cache DNS trong runtime.

Chỉ loại trừ sau khi xác nhận không chứa dữ liệu gốc hoặc trạng thái duy nhất. Nếu cache warm-up có thể gây tải đột biến lên backend, ghi điều đó trong kế hoạch phục hồi.

## 5. Thiết kế chính sách backup

### 5.1. Quy tắc 3-2-1

Một nguyên tắc phổ biến:

- Có ít nhất 3 bản dữ liệu.
- Lưu trên ít nhất 2 loại phương tiện/hệ thống lưu trữ khác nhau.
- Có ít nhất 1 bản ở vị trí offsite hoặc vùng lỗi độc lập.

Với hệ thống quan trọng, bổ sung bản backup immutable hoặc object lock để giảm nguy cơ ransomware/xóa nhầm xóa luôn backup. Tài khoản backup không nên dùng chung quyền quản trị với host Nginx.

### 5.2. Lịch và retention

Ví dụ một chính sách ban đầu:

| Artifact | Tần suất | Retention minh họa | Cách kiểm tra |
| --- | --- | --- | --- |
| Nginx/Compose source | Mỗi lần thay đổi và backup repository hằng ngày | Theo chính sách Git và backup | Checkout, diff và nginx -t |
| TLS/secret | Khi cấp mới/renew/rotate | Theo chính sách secret | Kiểm tra metadata, quyền và khả năng giải mã trong môi trường kiểm thử |
| Database | Hằng ngày + log liên tục nếu cần PITR | 30 ngày hoặc theo yêu cầu | Restore thử và kiểm tra dữ liệu |
| File persistent | Incremental hằng ngày, full định kỳ | Theo RPO/RTO | Restore sample và checksum |
| Inventory/runbook | Mỗi lần thay đổi | Giữ lịch sử version | Review trong diễn tập |

Retention thực tế cần tuân thủ quy định lưu trữ, quyền riêng tư và chi phí. Xóa bản backup cũ phải được kiểm soát; tránh retention quá ngắn khiến không thể quay về trước thời điểm phát hiện sự cố bảo mật.

### 5.3. Mã hóa và kiểm soát truy cập

Mã hóa dữ liệu khi truyền và khi lưu trữ. Quản lý encryption key độc lập với backup data; nếu cả backup và key cùng mất, dữ liệu không thể restore. Bật audit log cho thao tác tạo, đọc, xóa và thay đổi retention.

Áp dụng nguyên tắc least privilege:

- Tài khoản backup chỉ đọc dữ liệu nguồn và ghi vào repository backup.
- Tài khoản restore có quyền riêng, chỉ được cấp khi cần.
- Quản trị Nginx không mặc nhiên có quyền xóa bản backup offsite.
- Có MFA cho console quản trị kho backup và KMS khi nền tảng hỗ trợ.

### 5.4. Kiểm tra tính toàn vẹn

Mỗi backup cần metadata tối thiểu: timestamp, host/environment, revision cấu hình, image digest, danh sách artifact, kích thước, checksum, encryption/key reference và kết quả job.

Sau khi tạo backup:

1. Kiểm tra job exit code.
2. Kiểm tra file/repository có dữ liệu và kích thước hợp lý.
3. Tạo hoặc xác minh checksum.
4. Kiểm tra khả năng list/đọc nội dung bằng quyền restore.
5. Thử giải mã trong môi trường kiểm thử theo lịch.
6. Ghi nhận kết quả và cảnh báo nếu job không hoàn tất.

Backup thành công về mặt truyền file không đồng nghĩa dữ liệu có thể khởi động được. Restore test là bằng chứng quan trọng hơn việc chỉ nhìn dashboard job màu xanh.

## 6. Sao lưu cấu hình Nginx và deployment artifacts

### 6.1. Lưu source trong version control

Quản lý các file không chứa secret trong Git:

~~~text
deployment/
├── compose.yaml
├── nginx/
│   ├── nginx.conf
│   └── conf.d/
├── app/
│   └── Dockerfile
├── scripts/
│   ├── backup-config.sh
│   └── restore-config.sh
└── runbooks/
    ├── nginx-config-rollback.md
    └── site-recovery.md
~~~

Mỗi lần triển khai cần liên kết với commit ID, image digest và môi trường. Review thay đổi cấu hình qua pull request hoặc cơ chế phê duyệt tương đương; tránh chỉnh sửa thủ công trên production mà không đưa thay đổi trở lại repository.

### 6.2. Tạo archive cấu hình có metadata

Trên Linux, ví dụ tạo archive cấu hình Nginx và Compose:

~~~bash
sudo tar --acls --xattrs --numeric-owner -czf nginx-config-2026-12-06.tar.gz \
  /etc/nginx \
  /opt/my-stack/compose.yaml \
  /opt/my-stack/nginx

sha256sum nginx-config-2026-12-06.tar.gz \
  > nginx-config-2026-12-06.tar.gz.sha256
~~~

Thay đường dẫn và tên archive theo môi trường thực tế. Các tùy chọn --acls, --xattrs và --numeric-owner giúp giữ metadata file trên hệ thống hỗ trợ; khi restore cần quyền phù hợp và cùng lưu ý về UID/GID. Không đưa thư mục chứa secret vào archive này nếu chưa áp dụng chính sách mã hóa và kiểm soát truy cập riêng.

Lưu archive vào kho backup đã mã hóa/offsite, không chỉ ở cùng filesystem với Nginx. Nếu disk host hỏng, archive cùng disk cũng có thể mất.

### 6.3. Lưu manifest triển khai

Manifest giúp biết chính xác cần khôi phục thành phần nào:

~~~yaml
environment: production
captured_at: "2026-12-06T02:00:00Z"
nginx:
  version: "1.28.x"
  config_revision: "git:4f8c2a1"
  image: "nginx:stable-alpine@sha256:REPLACE_WITH_REAL_DIGEST"
application:
  image: "registry.example.com/team/app@sha256:REPLACE_WITH_REAL_DIGEST"
compose_revision: "git:4f8c2a1"
backup:
  archive: "nginx-config-2026-12-06.tar.gz"
  checksum_file: "nginx-config-2026-12-06.tar.gz.sha256"
~~~

Các giá trị digest trong ví dụ là placeholder, phải thay bằng digest thật trước khi dùng. Manifest không lưu mật khẩu, private key hoặc token; chỉ tham chiếu tới secret version trong secret manager.

### 6.4. Kiểm tra cấu hình trước khi backup

Trước khi chụp trạng thái:

~~~bash
sudo nginx -t
sudo nginx -T > nginx-effective-config.txt
nginx -v 2>&1
nginx -V 2>&1
~~~

Lưu output kiểm kê ở kho hạn chế quyền vì nginx -T có thể in nội dung file include. Nếu lệnh nginx -t thất bại, không đánh dấu cấu hình hiện tại là baseline tốt; cần lưu trạng thái lỗi riêng để phục vụ điều tra và giữ bản cấu hình trước đó đã biết tốt.

## 7. Sao lưu dữ liệu persistent nhất quán

### 7.1. Phân loại volume

Trước khi backup Docker volume, xác định volume chứa loại dữ liệu nào:

| Loại volume | Cách xử lý |
| --- | --- |
| Database data directory | Dùng công cụ backup native hoặc snapshot nhất quán theo hướng dẫn database |
| File upload | Dừng ghi hoặc dùng filesystem/storage snapshot nhất quán |
| Nginx cache | Thường có thể tái tạo; chỉ backup nếu có lý do nghiệp vụ |
| Temporary files/socket/PID | Không backup như dữ liệu persistent |
| Certificate/secret mount | Backup riêng, mã hóa và kiểm soát quyền |

Không snapshot tùy tiện một volume đang được database ghi. Snapshot ở mức filesystem có thể chỉ nhất quán theo crash; để đạt application consistency cần phối hợp database engine, freeze/snapshot hooks hoặc backup native.

### 7.2. Ví dụ backup PostgreSQL bằng pg_dump

Với PostgreSQL trong Compose, tạo logical backup bằng công cụ của database:

~~~bash
mkdir -p backup
docker compose exec -T db pg_dump -U appuser -d appdb -Fc \
  > backup/appdb-2026-12-06.dump
test -s backup/appdb-2026-12-06.dump
sha256sum backup/appdb-2026-12-06.dump \
  > backup/appdb-2026-12-06.dump.sha256
~~~

Thay tên service, database, user và đường dẫn theo môi trường. Lệnh này giả định service database tên db và thông tin xác thực đã được cấu hình an toàn trong container hoặc qua cơ chế phù hợp. Không ghi password trực tiếp vào command line, shell history hoặc tài liệu runbook.

pg_dump tạo snapshot nhất quán cho một database đang hoạt động, nhưng không tự backup roles/global objects. Nếu cần, backup globals riêng bằng pg_dumpall --globals-only và bảo vệ file đó như dữ liệu nhạy cảm. Với database lớn hoặc RPO nhỏ, cân nhắc physical backup cùng WAL archiving để hỗ trợ point-in-time recovery.

### 7.3. Ví dụ backup Docker named volume chứa file

Nếu volume chỉ chứa file upload và có thể dừng ghi trong thời gian backup:

~~~bash
docker compose stop app
mkdir -p backup
docker run --rm \
  -v app_uploads:/source:ro \
  -v "$PWD/backup:/backup" \
  alpine:3.21 \
  tar -czf /backup/app-uploads-2026-12-06.tar.gz -C /source .
sha256sum backup/app-uploads-2026-12-06.tar.gz \
  > backup/app-uploads-2026-12-06.tar.gz.sha256
docker compose start app
~~~

Thay app_uploads bằng tên volume thật. Dừng application writer trước khi archive để tránh file thay đổi giữa lúc đọc. Với volume lớn hoặc yêu cầu downtime thấp, dùng snapshot/storage backup có tính nhất quán thay vì dừng ứng dụng lâu.

Không chạy ví dụ này lên volume database đang hoạt động. Dùng công cụ database-native hoặc snapshot được database hỗ trợ.

### 7.4. Khôi phục volume vào volume mới

Khôi phục thử vào volume đích rỗng, không ghi đè volume production:

~~~bash
docker volume create app_uploads_restore
docker run --rm \
  -v app_uploads_restore:/target \
  -v "$PWD/backup:/backup:ro" \
  alpine:3.21 \
  tar -xzf /backup/app-uploads-2026-12-06.tar.gz -C /target
~~~

Sau đó kiểm tra file count, ownership, permission và checksum của các file quan trọng. Chỉ chuyển volume phục hồi vào service sau khi chủ sở hữu dữ liệu xác nhận nội dung hợp lệ.

### 7.5. Kiểm tra database backup bằng restore thử

Khôi phục vào database/schema thử nghiệm:

~~~bash
createdb -U appuser appdb_restore_test
pg_restore -U appuser -d appdb_restore_test \
  backup/appdb-2026-12-06.dump
~~~

Kiểm tra schema, số bản ghi mẫu, constraint và truy vấn nghiệp vụ đại diện. Không restore dump lên database production đang hoạt động nếu chưa có kế hoạch migration/replace được phê duyệt. Ghi lại phiên bản database, thời gian restore và lỗi gặp phải.

## 8. Backup certificate và secret

### 8.1. Certificate lifecycle

Certificate có thời hạn. Runbook cần ghi rõ:

- Domain/SAN và certificate issuer.
- Vị trí full chain và private key.
- Hệ thống cấp/renew certificate (ACME, CA nội bộ hoặc managed certificate).
- Owner của DNS challenge/API credential.
- Cảnh báo trước ngày hết hạn.
- Cách nạp certificate mới vào Nginx và cách xác minh sau reload.

Nếu dùng ACME, kiểm kê cả account metadata, renewal configuration và credential cho DNS challenge. Không mặc định chỉ cần copy certificate hiện tại là đủ để renew trong tương lai.

### 8.2. Lưu secret riêng biệt

Secret backup phải có mã hóa và phân quyền riêng. Ghi version/reference của secret trong manifest, không ghi giá trị secret. Kiểm tra có thể lấy secret bằng tài khoản khẩn cấp khi secret manager chính bị gián đoạn.

Nếu private key hoặc API token nghi bị lộ, ưu tiên revoke/rotate theo quy trình bảo mật. Restore lại một secret đã bị compromise có thể tái tạo chính sự cố đang xử lý.

### 8.3. Xác minh certificate sau restore

Ví dụ kiểm tra certificate và private key:

~~~bash
openssl x509 -in /etc/nginx/certs/fullchain.pem \
  -noout -subject -issuer -dates -ext subjectAltName
openssl pkey -in /etc/nginx/certs/privkey.pem -check -noout
~~~

Kiểm tra private key có khớp public key trong certificate bằng cách so sánh public key đã trích xuất từ mỗi file. Sau đó kiểm tra chain/hostname từ client test và chạy nginx -t. Không in nội dung private key ra terminal log.

Ví dụ so sánh fingerprint của public key từ certificate và private key:

~~~bash
openssl x509 -in /etc/nginx/certs/fullchain.pem -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | sha256sum
openssl pkey -in /etc/nginx/certs/privkey.pem -pubout -outform DER \
  | sha256sum
~~~

Hai fingerprint phải giống nhau. Bảo vệ output và không thay lệnh kiểm tra này bằng cách in private key ra màn hình.

## 9. Tự động hóa backup

### 9.1. Nguyên tắc cho job backup

Một job backup có trách nhiệm:

1. Xác nhận nguồn dữ liệu và đích backup sẵn sàng.
2. Kiểm tra cấu hình hoặc database ở trạng thái phù hợp.
3. Tạo backup bằng công cụ phù hợp với từng loại dữ liệu.
4. Mã hóa và truyền tới repository offsite.
5. Kiểm tra checksum và khả năng đọc.
6. Ghi log kết quả, dung lượng, thời gian và revision.
7. Gửi cảnh báo khi job lỗi hoặc quá hạn.

Không để job âm thầm thất bại. Theo dõi cả backup age và thời gian hoàn tất; một job chạy thành công nhưng quá chậm có thể khiến RPO bị vi phạm.

### 9.2. Ví dụ dùng Restic

Restic có thể backup thư mục cấu hình tới repository đã mã hóa. Ví dụ dưới đây giả định repository và mật khẩu được cấp qua secret/environment an toàn từ bên ngoài:

~~~bash
restic snapshots
restic backup /etc/nginx /opt/my-stack
restic check
restic forget --keep-daily 7 --keep-weekly 4 --keep-monthly 12 --prune
~~~

Khởi tạo repository một lần bằng restic init trước lần backup đầu tiên. Trước khi chạy, cấu hình RESTIC_REPOSITORY và RESTIC_PASSWORD_FILE theo môi trường. Không đặt mật khẩu trực tiếp trong script hoặc command history. Lệnh restic check kiểm tra cấu trúc repository; có thể lên lịch restic check --read-data để đọc và xác minh dữ liệu backup đầy đủ, nhưng thao tác này tốn I/O và thời gian hơn. Lệnh forget/prune xóa snapshot không còn thuộc retention; chỉ chạy sau khi đã xác nhận repository, retention policy và bản backup offsite hợp lệ.

### 9.3. Lập lịch và giám sát

Có thể chạy job bằng systemd timer, scheduler của nền tảng hoặc pipeline CI. Dù dùng công cụ nào, cần:

- Khóa chống chạy trùng nếu job trước chưa kết thúc.
- Timeout và retry có giới hạn.
- Log riêng, không ghi secret.
- Cảnh báo khi không có backup mới hơn ngưỡng RPO.
- Kiểm tra repository định kỳ và diễn tập restore.
- Không cho job tự xóa backup tốt gần nhất khi backup mới chưa được xác minh.

## 10. Restore test và kiểm thử DR

### 10.1. Vì sao phải diễn tập?

Restore test phát hiện những vấn đề mà backup job không thấy: thiếu file include, thiếu module Nginx, sai permission, mất secret, certificate không khớp, image không còn trong registry, DNS/firewall chưa được mở hoặc volume backup không nhất quán.

Thực hiện test trong môi trường cô lập để tránh thay đổi traffic production hoặc ghi đè dữ liệu thật.

### 10.2. Các mức kiểm thử

| Mức | Nội dung | Tần suất gợi ý |
| --- | --- | --- |
| File verification | Kiểm tra checksum, list archive, giải mã | Sau mỗi backup hoặc theo lịch |
| Config restore | Khôi phục Nginx config và chạy nginx -t | Hằng tháng |
| Service restore | Dựng stack Nginx/backend trong môi trường test | Hằng quý |
| Data restore | Restore database/file volume và kiểm tra dữ liệu | Theo RPO/RTO và mức độ quan trọng |
| DR exercise | Mô phỏng mất host/site, chuyển traffic và đo RTO | Hằng quý hoặc sau thay đổi lớn |

Tần suất là gợi ý. Hệ thống quan trọng hoặc thay đổi nhanh có thể cần kiểm thử thường xuyên hơn.

### 10.3. Tiêu chí PASS

Một bài restore test chỉ PASS khi:

- Backup được tìm thấy, checksum đúng và giải mã được.
- Đủ config, secret, certificate, image và dependency.
- Nginx config test thành công.
- Backend health/readiness đạt.
- Request qua Nginx trả status và response đúng.
- TLS chain, hostname và expiry hợp lệ nếu dùng HTTPS.
- Dữ liệu nghiệp vụ được kiểm tra bởi owner.
- Thời gian hoàn thành nằm trong RTO và điểm dữ liệu nằm trong RPO.

Nếu chỉ restore được file nhưng không chạy được service, kết quả là FAIL hoặc PARTIAL, không ghi nhận là DR thành công.

## 11. Phục hồi cấu hình Nginx

### 11.1. Điều kiện trước khi restore

Trước khi thay file trên host:

1. Xác nhận đúng môi trường, host và virtual host bị ảnh hưởng.
2. Ghi lại thời điểm, triệu chứng, revision hiện tại và thay đổi gần nhất.
3. Giữ bản cấu hình lỗi để điều tra, không xóa bằng chứng.
4. Chọn revision backup đã biết tốt và xác minh checksum.
5. Xác nhận secret/certificate tương ứng vẫn còn hiệu lực.
6. Thông báo cho incident owner và người phụ trách dịch vụ theo quy trình.

Không restore mù quáng toàn bộ thư mục /etc/nginx nếu chỉ một file virtual host lỗi. Chọn phạm vi nhỏ nhất có thể để tránh ghi đè thay đổi hợp lệ khác.

### 11.2. Restore trên Nginx cài trực tiếp trên host

Ví dụ khôi phục archive vào thư mục tạm:

~~~bash
sha256sum -c nginx-config-2026-12-06.tar.gz.sha256
mkdir -p /tmp/nginx-restore
sudo tar -xzf nginx-config-2026-12-06.tar.gz -C /tmp/nginx-restore
~~~

Kiểm tra nội dung trước khi chép vào vị trí hoạt động. Archive tạo từ đường dẫn tuyệt đối có thể được tar lưu với cấu trúc thư mục khác nhau tùy tùy chọn và phiên bản; đọc danh sách bằng tar -tzf và xác định chính xác đường dẫn đích.

Sau khi đặt file vào vị trí đúng:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo systemctl status nginx --no-pager
~~~

Không áp dụng lệnh chown/mode đồng loạt nếu hệ thống có include, certificate hoặc file được chủ sở hữu khác quản lý. Phục hồi ownership/permission theo manifest và chính sách của từng file; private key phải có quyền đọc hạn chế.

### 11.3. Restore cấu hình trong Docker Compose

Đối với cấu hình bind mount từ host:

1. Checkout revision đã biết tốt của Compose và Nginx config.
2. Khôi phục secret/certificate vào mount path an toàn.
3. Kiểm tra file mount tồn tại và có permission phù hợp.
4. Validate Compose model và Nginx config.
5. Reload Nginx hoặc recreate container nếu image/config mount yêu cầu.

~~~bash
docker compose config
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
docker compose ps
~~~

Nếu Nginx container đang không chạy, có thể chạy lệnh kiểm tra bằng container one-off theo image/Compose config phù hợp, sau đó khởi động service và xác minh lại. Không giả định lệnh exec hoạt động khi container chưa running.

### 11.4. Xác minh sau restore

- Nginx process/container ở trạng thái running/healthy.
- nginx -t thành công.
- Các virtual host quan trọng trả đúng status.
- Upstream address và response hợp lệ.
- TLS certificate đúng hostname, chain và thời hạn.
- Access/error logs không phát sinh lỗi mới bất thường.
- Metrics và health checks trở lại bình thường.

Chỉ chuyển traffic trở lại khi các kiểm tra bắt buộc đạt và incident owner xác nhận.

## 12. Phục hồi toàn bộ host hoặc site

### 12.1. Chuẩn bị môi trường thay thế

Khi host không thể sửa nhanh, dựng host mới theo baseline đã kiểm thử:

1. Cấp máy/VM hoặc node mới trong vùng mạng được phê duyệt.
2. Cài hệ điều hành và security updates theo baseline.
3. Cấu hình hostname, time synchronization, firewall và DNS.
4. Cài Docker Engine/Compose hoặc Nginx package đúng phiên bản được hỗ trợ.
5. Cấp quyền truy cập registry, secret manager và kho backup.
6. Lấy manifest release để biết image digest, config revision và dependency.

Không tái sử dụng credential của host nghi bị compromise cho tới khi xác định phạm vi ảnh hưởng. Có thể cần rotate key, token, SSH credentials và API secrets trước khi đưa host mới vào production.

### 12.2. Khôi phục theo thứ tự dependency

Thứ tự thường gặp:

1. Network, DNS, firewall, routing và load balancer.
2. Secret manager/KMS hoặc cơ chế cấp secret khẩn cấp.
3. Database/object storage/backend persistent data.
4. Application services và health checks.
5. Nginx config, certificate và reverse proxy.
6. Monitoring, log shipping và alerting.
7. Chuyển traffic và xác minh end-to-end.

Thứ tự cụ thể phụ thuộc kiến trúc. Không bật Nginx public trước khi backend, certificate và access policy sẵn sàng.

### 12.3. Phục hồi stack Compose

Sau khi checkout đúng revision và chuẩn bị secret:

~~~bash
docker compose config
docker compose pull
docker compose up -d
docker compose ps
docker compose logs --tail=200 nginx app
~~~

Nếu service dùng local build, cần build từ source đã được xác minh và scan theo quy trình. Với image production, pull đúng digest đã ghi trong manifest; tag mutable có thể đã trỏ tới image khác so với thời điểm backup.

### 12.4. Chuyển traffic

Trước khi đổi DNS hoặc load balancer:

- Xác minh probe từ mạng nội bộ và từ vị trí bên ngoài.
- Kiểm tra TLS/SNI, hostname, chain và redirect.
- Kiểm tra route chính, route có auth, WebSocket/gRPC nếu dịch vụ sử dụng.
- Kiểm tra backend capacity để chịu traffic tăng khi cache lạnh.
- Xác nhận log/metrics được thu thập và alert hoạt động.

Chuyển traffic theo từng bước nếu hạ tầng hỗ trợ. Giữ host cũ ở trạng thái cô lập hoặc chỉ đọc trong thời gian điều tra; không xóa ổ đĩa/log trước khi incident owner cho phép.

### 12.5. Sau khi dịch vụ hoạt động lại

Ghi nhận RTO thực tế, điểm backup được dùng, dữ liệu bị mất (nếu có), các thao tác thủ công, lỗi phát sinh và việc cần làm để giảm thời gian phục hồi lần sau. Cập nhật inventory, manifest và runbook nếu có thay đổi môi trường.

## 13. Cấu trúc một runbook vận hành

Một runbook hữu ích nên có những trường sau:

| Trường | Nội dung |
| --- | --- |
| Tên runbook | Tên ngắn, nhận diện được sự cố/tác vụ |
| Mục đích | Dịch vụ nào được bảo vệ và kết quả cần đạt |
| Điều kiện kích hoạt | Alert, ticket hoặc triệu chứng cụ thể |
| Phạm vi | Host, environment, virtual host, upstream và dependency |
| Mức độ ưu tiên | Severity và tiêu chí nâng cấp |
| Người chịu trách nhiệm | Incident commander, operator, app/data owner |
| Quyền truy cập cần có | SSH, registry, secret manager, backup repository |
| Điều kiện an toàn | Những gì phải xác nhận trước khi thay đổi |
| Các bước thao tác | Lệnh, thứ tự và kết quả mong đợi |
| Nhánh lỗi | Hành động nếu bước kiểm tra thất bại |
| Tiêu chí phục hồi | Health, status, TLS, metrics và smoke test |
| Rollback | Cách quay lại trạng thái trước |
| Escalation | Khi nào và liên hệ vai trò nào |
| Bằng chứng | Log, timestamp, revision và backup ID |
| Cập nhật | Owner, ngày review và lịch diễn tập tiếp theo |

### 13.1. Mức độ sự cố

Ví dụ phân loại:

- **SEV1:** toàn bộ dịch vụ public không truy cập được hoặc có nguy cơ mất dữ liệu/bảo mật nghiêm trọng.
- **SEV2:** một nhóm virtual host hoặc API quan trọng bị gián đoạn, ảnh hưởng đáng kể người dùng.
- **SEV3:** lỗi cục bộ, có workaround và chưa ảnh hưởng rộng.
- **SEV4:** vấn đề nhỏ hoặc yêu cầu vận hành không gây gián đoạn.

Tên severity và thời gian phản hồi phải theo chính sách tổ chức. Khi chưa rõ phạm vi, chọn mức bảo thủ và nâng/hạ severity khi có bằng chứng.

### 13.2. Quy tắc khi thao tác

- Chỉ một người điều phối quyết định thay đổi production trong sự cố.
- Ghi timestamp và người thực hiện cho từng thao tác quan trọng.
- Chụp lại trạng thái trước thay đổi khi có thể.
- Thực hiện một thay đổi mỗi lần và kiểm tra kết quả trước bước kế tiếp.
- Không xóa backup/log hoặc rotate secret tùy tiện khi chưa đánh giá ảnh hưởng.
- Nếu kết quả khác mong đợi, dừng và escalation; không tiếp tục chuỗi lệnh mù.

## 14. Runbook mẫu: Nginx trả 502/504 hàng loạt

### 14.1. Điều kiện kích hoạt

Alert cho thấy tỷ lệ 502/504 vượt SLO, nhiều virtual host cùng lỗi hoặc người dùng báo không truy cập được API qua Nginx.

### 14.2. Xác định phạm vi

1. Kiểm tra alert, thời điểm bắt đầu và environment.
2. Xác định tất cả virtual host hay chỉ một upstream pool bị ảnh hưởng.
3. Kiểm tra deploy/config change gần nhất.
4. Ghi request ID và mẫu lỗi để điều tra.

### 14.3. Kiểm tra Nginx và upstream

~~~bash
sudo nginx -t
sudo systemctl status nginx --no-pager
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/access.log
~~~

Với Compose:

~~~bash
docker compose ps
docker compose logs --tail=200 nginx app
docker compose exec nginx nginx -t
~~~

Đối chiếu upstream address/status/timing. Phân biệt connection refused, DNS failure, timeout và backend tự trả 5xx. Không kết luận Nginx là nguyên nhân chỉ từ status cuối cùng.

### 14.4. Khôi phục

- Nếu lỗi bắt đầu ngay sau thay đổi Nginx, rollback config về revision đã biết tốt, chạy config test rồi reload.
- Nếu backend down, phục hồi backend theo runbook của application owner và kiểm tra readiness.
- Nếu DNS/network lỗi, xác minh resolver, route và firewall trước khi thay upstream.
- Nếu lỗi do quá tải, kiểm tra capacity, retry amplification và rate limiting; không tăng retry vô hạn.

### 14.5. Tiêu chí đóng

Request thành công qua các virtual host quan trọng, 5xx ratio và latency trở lại baseline/SLO, health check upstream đạt, log không còn lỗi mới bất thường và incident owner xác nhận.

## 15. Runbook mẫu: cấu hình Nginx mới gây lỗi

### 15.1. Điều kiện kích hoạt

Sau khi deploy, nginx -t thất bại, reload không thành công, virtual host trả 404/5xx ngoài dự kiến hoặc một số route bị sai behavior.

### 15.2. Bảo toàn trạng thái

1. Dừng các thay đổi cấu hình tiếp theo.
2. Ghi commit/revision vừa triển khai và thời điểm.
3. Lưu error log, output nginx -t và diff cấu hình.
4. Xác định host/instance bị ảnh hưởng và có thể chuyển traffic sang instance khỏe khác không.

### 15.3. Rollback

Khôi phục revision đã biết tốt từ version control hoặc backup đã xác minh. Kiểm tra file include, certificate path và permission trước khi test.

~~~bash
sudo nginx -t
sudo systemctl reload nginx
curl -sS -o /dev/null -w '%{http_code}\n' https://app.example.test/health
~~~

Thay hostname và endpoint bằng giá trị thật. Nếu chạy trong Compose, dùng lệnh exec phù hợp với service đang running. Không reload nếu nginx -t còn lỗi.

### 15.4. Xác minh và đóng sự cố

- Virtual host/route bị ảnh hưởng trả đúng status.
- Upstream status và latency trở lại bình thường.
- Error log không lặp lại lỗi cấu hình.
- Metrics và synthetic probe xác nhận dịch vụ hoạt động.
- Incident owner ghi nhận revision đã rollback và quyết định bước sửa tiếp theo.

Nếu rollback không khôi phục được, dừng thay đổi tiếp theo và escalation tới người phụ trách Nginx/application; tránh sửa nhiều directive cùng lúc khiến khó xác định nguyên nhân.

## 16. Runbook mẫu: certificate sắp hết hạn hoặc đã hết hạn

### 16.1. Xác nhận certificate đang được phục vụ

Kiểm tra ngày hết hạn trên endpoint công khai:

~~~bash
echo | openssl s_client -connect app.example.test:443 \
  -servername app.example.test 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates
~~~

Kiểm tra certificate file trên host:

~~~bash
openssl x509 -in /etc/nginx/certs/fullchain.pem \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

Xác minh hostname nằm trong SAN, chain hợp lệ và thời gian hệ thống chính xác. Một certificate mới nằm trên disk nhưng Nginx chưa reload vẫn có thể khiến client nhận certificate cũ.

### 16.2. Renew và triển khai

1. Xác định CA/ACME account và phương thức domain validation.
2. Kiểm tra DNS challenge credential hoặc HTTP challenge route.
3. Renew/re-issue certificate theo công cụ quản lý certificate của môi trường.
4. Kiểm tra certificate/key pair, chain, hostname và thời hạn.
5. Đặt file mới vào mount/path đúng với permission an toàn.
6. Chạy nginx -t.
7. Reload Nginx.
8. Kiểm tra certificate từ endpoint public bằng SNI.
9. Theo dõi TLS handshake errors và synthetic HTTPS probe.

Không xóa certificate cũ trước khi certificate mới được xác minh và được Nginx phục vụ thành công. Giữ bản cũ ở vùng hạn chế quyền trong khoảng thời gian rollback phù hợp.

### 16.3. Nếu private key bị lộ

Xử lý như sự cố bảo mật:

- Thông báo security owner và incident commander.
- Revoke certificate/credential nếu quy trình CA hỗ trợ và đánh giá phạm vi sử dụng.
- Tạo key pair mới và cấp certificate mới.
- Cập nhật secret store, Nginx mount và các service phụ thuộc.
- Reload, xác minh certificate mới và rotate các token liên quan.
- Giữ bằng chứng truy cập và log; không đưa key bị lộ trở lại từ backup.

## 17. Runbook mẫu: mất host Nginx

### 17.1. Điều kiện kích hoạt

Host/VM không thể khởi động hoặc không thể khôi phục trong RTO; storage/network của host hỏng; hoặc host bị cô lập vì nghi ngờ compromise.

### 17.2. Điều phối

1. Mở incident và chỉ định incident commander.
2. Xác định virtual host, API và người dùng bị ảnh hưởng.
3. Xác nhận backup gần nhất, image digest và secret/certificate reference.
4. Cấp host thay thế và network policy.
5. Nếu nghi ngờ compromise, giữ host cũ để điều tra và rotate credential theo quyết định security.

### 17.3. Phục hồi

- Cài baseline OS/runtime đã được phê duyệt.
- Checkout deployment revision đã biết tốt.
- Pull image theo digest từ registry.
- Restore persistent data theo runbook của từng data owner.
- Restore secret/certificate bằng cơ chế bảo mật.
- Chạy config validation và khởi động backend trước Nginx.
- Smoke test liveness/readiness, virtual host, TLS và upstream.
- Bật log shipping, metrics và alert trước khi chuyển traffic.

### 17.4. Chuyển traffic và kết thúc

Chuyển một phần traffic nếu có thể, quan sát status/latency/error rate, rồi mới chuyển toàn bộ. Cập nhật DNS/load balancer theo TTL và quy trình đã chuẩn bị. Ghi lại thời điểm traffic được chuyển và RTO thực tế.

Không xóa host cũ, volume hoặc snapshot trước khi incident/security owner xác nhận đã hoàn tất điều tra và bảo toàn bằng chứng.

## 18. Runbook mẫu: nghi ngờ backup hoặc secret bị xâm phạm

### 18.1. Dấu hiệu

- Backup repository có thao tác xóa/đổi retention không được phê duyệt.
- Có đăng nhập bất thường vào secret manager/KMS.
- Private key/token xuất hiện trong log, ticket hoặc repository.
- Host/backup agent bị compromise.

### 18.2. Hành động

1. Mở security incident và giới hạn người truy cập.
2. Bảo toàn audit log, snapshot và bằng chứng.
3. Cô lập tài khoản/host bị nghi ngờ theo hướng dẫn security.
4. Xác định backup nào còn đáng tin cậy và thời điểm compromise có thể bắt đầu.
5. Rotate/revoke credential và key bị ảnh hưởng.
6. Khôi phục từ bản backup bất biến hoặc bản được xác minh trước thời điểm compromise.
7. Kiểm tra host, image, config và dữ liệu trước khi đưa trở lại production.

Không restore secret từ backup cũ nếu chưa xác nhận secret đó chưa bị lộ. Không tự xóa repository bị nghi xâm nhập vì có thể phá hủy bằng chứng hoặc các bản backup còn sạch.

## 19. Diễn tập DR và quản lý bằng chứng

### 19.1. Kịch bản diễn tập

Chọn một hoặc nhiều kịch bản:

- Nginx config lỗi sau release và cần rollback.
- Certificate hết hạn hoặc renewal automation thất bại.
- App backend mất kết nối khiến Nginx trả 502/504.
- Mất host và phải dựng host thay thế.
- Database/file volume cần restore về điểm thời gian đã chọn.
- Secret manager không truy cập được hoặc credential bị rotate.

Diễn tập trên staging hoặc môi trường cô lập trước. Khi diễn tập production, phải có phê duyệt, giới hạn phạm vi và kế hoạch dừng rõ ràng.

### 19.2. Ghi lại bằng chứng

Mỗi lần diễn tập/restore cần ghi:

| Bằng chứng | Nội dung |
| --- | --- |
| Backup ID | Snapshot/archive/repository ID được sử dụng |
| Revision | Git commit, Compose revision và image digest |
| Thời gian | Bắt đầu, từng checkpoint, hoàn tất |
| Kết quả kiểm tra | Checksum, nginx -t, health, TLS, smoke test |
| Dữ liệu | Điểm phục hồi, số record/file mẫu được xác minh |
| RPO/RTO | Mục tiêu và giá trị đo thực tế |
| Sai lệch | Bước thất bại, dependency thiếu, quyền hoặc secret không đúng |
| Hành động | Owner, deadline và cách khắc phục |

### 19.3. Cải tiến sau diễn tập

Nếu restore lâu hơn RTO, xác định bước tốn thời gian nhất: cấp host, tải image, giải mã backup, phục hồi database, certificate validation hay chuyển DNS. Cải tiến đúng bottleneck và diễn tập lại để xác nhận.

Runbook phải có owner và ngày review. Review sau thay đổi lớn như đổi layout Nginx, chuyển từ host sang Compose, thay CA, đổi secret manager, đổi registry hoặc thay chiến lược DNS/load balancing.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Backup chỉ nằm trên cùng host | Host hỏng thì backup cũng mất | Có bản offsite và vùng lỗi độc lập |
| Backup có file nhưng không có encryption key | Không thể giải mã khi restore | Lưu key reference/escrow độc lập và thử giải mã |
| Chỉ backup Nginx config | Thiếu certificate, secret, image hoặc backend data | Dùng inventory và manifest đầy đủ |
| Copy trực tiếp database data directory đang chạy | Backup có thể không nhất quán | Dùng database-native backup hoặc snapshot được hỗ trợ |
| Coi container là nơi lưu dữ liệu | Dữ liệu mất khi recreate container | Lưu dữ liệu vào volume/storage có backup |
| Không lưu image digest | Khó dựng lại đúng phiên bản | Ghi digest và giữ image trong registry |
| Ghi password/private key vào script | Secret bị lộ qua Git, log hoặc process list | Dùng secret manager và quyền tối thiểu |
| Không kiểm tra checksum | Không biết archive bị hỏng trong truyền/lưu trữ | Tạo và xác minh checksum |
| Chỉ xem backup job xanh | Không chứng minh có thể khởi động dịch vụ | Restore test và DR exercise định kỳ |
| Restore đè trực tiếp production để thử | Có thể phá dữ liệu đang hoạt động | Restore vào host/volume/database thử nghiệm |
| Restore toàn bộ /etc/nginx cho lỗi một vhost | Ghi đè thay đổi hợp lệ khác | Chọn phạm vi restore nhỏ nhất |
| Quên DNS/firewall/load balancer | Host mới chạy nhưng người dùng vẫn không truy cập được | Kiểm kê dependency và kiểm tra end-to-end |
| Dùng lại secret của host compromise | Sự cố bảo mật có thể tái diễn | Rotate/revoke trước khi đưa host mới vào hoạt động |
| Không đo RTO thực tế | Kế hoạch không đáp ứng mục tiêu đã cam kết | Đo từng checkpoint trong diễn tập |
| Runbook chỉ có lệnh, không có kết quả mong đợi | Người trực không biết khi nào nên dừng | Ghi expected result, nhánh lỗi và escalation |

## 21. Bài tập tình huống và lời giải

### Bài 1 — Backup Nginx thành công nhưng host bị mất

Backup archive nằm trong cùng filesystem với host Nginx.

**Đáp án:** đây chưa phải backup chống mất host. Cần sao chép sang repository offsite hoặc vùng lỗi độc lập, xác minh checksum và khả năng truy cập bằng tài khoản restore.

### Bài 2 — Restore config nhưng Nginx không khởi động

**Đáp án:** kiểm tra nginx -t, file include, module, version, permission, certificate path và secret. So sánh manifest với binary đang cài; không chỉ copy lại thư mục config rồi giả định runtime tương thích.

### Bài 3 — Database volume đã được tar khi database đang chạy

**Đáp án:** không mặc định archive đó nhất quán. Dùng pg_dump/backup native, physical backup cùng WAL hoặc snapshot được database hỗ trợ; restore thử và kiểm tra dữ liệu.

### Bài 4 — Certificate được restore nhưng client vẫn thấy certificate cũ

**Đáp án:** kiểm tra Nginx đã reload chưa, listener/SNI có đúng server block không và load balancer phía trước có terminate TLS hay không. Xem certificate thực tế qua openssl s_client từ client test.

### Bài 5 — Host mới chạy Nginx nhưng domain vẫn không truy cập được

**Đáp án:** kiểm tra DNS, TTL, firewall/security group, load balancer target, routing và certificate. Test từ mạng nội bộ lẫn bên ngoài trước khi chuyển toàn bộ traffic.

### Bài 6 — Backup mã hóa được nhưng không tìm thấy key

**Đáp án:** restore không thể tiếp tục nếu thiếu encryption key. Dùng quy trình key escrow/secret manager độc lập; kiểm thử khôi phục key trong DR exercise và hạn chế quyền truy cập.

### Bài 7 — RTO cam kết 30 phút nhưng restore mất 2 giờ

**Đáp án:** đo từng checkpoint để tìm bottleneck: cấp host, image pull, database restore, certificate, DNS hoặc smoke test. Cải thiện bước tốn thời gian và diễn tập lại; không giảm RTO trên giấy khi chưa có bằng chứng.

### Bài 8 — Private key nghi đã lộ, backup gần nhất chứa cùng key

**Đáp án:** không restore key cũ. Mở security incident, revoke/rotate credential, tạo key pair và certificate mới, cập nhật Nginx, rồi xác minh TLS và audit log.

### Bài 9 — Chỉ một virtual host bị lỗi sau deploy

**Đáp án:** lưu bằng chứng và diff, xác định file liên quan, restore revision của vhost đó nếu độc lập, chạy nginx -t rồi reload. Tránh restore toàn bộ cấu hình nếu các virtual host khác vẫn hợp lệ.

### Bài 10 — Restore test thành công nhưng không kiểm tra dữ liệu nghiệp vụ

**Đáp án:** kết quả mới chỉ chứng minh service có thể khởi động. Data owner cần xác minh schema, record/file mẫu, tính toàn vẹn và khả năng đọc/ghi theo nghiệp vụ trước khi đánh dấu PASS.

## 22. Checklist backup và disaster recovery

- [ ] Có inventory Nginx config, Compose, image, certificate, secret, backend data và dependency.
- [ ] Xác định RPO/RTO được service owner chấp thuận.
- [ ] Nginx/Compose source được quản lý bằng version control.
- [ ] Manifest ghi image digest, config revision, version và môi trường.
- [ ] Có bản backup offsite hoặc vùng lỗi độc lập.
- [ ] Có bản backup immutable/retention protection cho hệ thống quan trọng.
- [ ] Certificate/private key/secret được mã hóa và phân quyền riêng.
- [ ] Encryption key có quy trình escrow/khôi phục độc lập.
- [ ] Database backup dùng công cụ native hoặc snapshot nhất quán.
- [ ] File volume được backup khi dừng ghi hoặc qua snapshot phù hợp.
- [ ] Cache và temporary data được phân loại rõ có cần backup hay tái tạo.
- [ ] Job backup có checksum, log, cảnh báo và theo dõi backup age.
- [ ] Retention policy được review theo yêu cầu nghiệp vụ/pháp lý.
- [ ] Đã restore thử config và chạy nginx -t.
- [ ] Đã restore thử database/file data và kiểm tra bởi data owner.
- [ ] Đã diễn tập dựng host/site mới và chuyển traffic.
- [ ] Runbook có trigger, owner, quyền cần có, bước thao tác và expected result.
- [ ] Có runbook cho config rollback, certificate, 502/504, host loss và secret compromise.
- [ ] Đã đo RTO thực tế và xác nhận điểm phục hồi nằm trong RPO.
- [ ] Ghi lại bằng chứng, sai lệch và action owner sau mỗi lần diễn tập.
- [ ] Runbook và inventory có owner cùng ngày review tiếp theo.

## 23. Kết luận

Sao lưu cho Nginx phải bao gồm toàn bộ thành phần cần để dựng lại đường đi từ client tới backend: cấu hình Nginx, deployment artifacts, image digest, certificate/secret, network/DNS và dữ liệu persistent do backend sở hữu. Mỗi loại dữ liệu cần phương pháp backup phù hợp; đặc biệt database phải được backup nhất quán bằng công cụ native hoặc snapshot được hỗ trợ.

RPO xác định mức dữ liệu có thể mất, còn RTO xác định thời gian cần để dịch vụ trở lại hoạt động. Chính sách backup cần có bản offsite, mã hóa, retention, kiểm tra checksum và quyền restore độc lập. Backup chỉ được xem là đáng tin khi đã giải mã, restore và kiểm tra bằng một kịch bản thực tế.

Runbook biến kế hoạch DR thành các bước vận hành có thể thực hiện: xác định phạm vi, bảo toàn bằng chứng, khôi phục dependency theo thứ tự, kiểm tra Nginx/backend/TLS, chuyển traffic và ghi lại kết quả. Diễn tập định kỳ giúp phát hiện thiếu sót trước khi có sự cố thật và cho biết RTO/RPO có đạt được hay không.

## 24. Tài liệu tham khảo

- [Nginx — Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html): cấu trúc cấu hình, kiểm tra và điều khiển Nginx.
- [Nginx — Controlling Nginx](https://nginx.org/en/docs/control.html): reload cấu hình và graceful shutdown.
- [Nginx — SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): certificate, private key và TLS configuration.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): service discovery và network khi recreate container.
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/): quản lý volume và vòng đời dữ liệu.
- [Docker — Backup, restore, or migrate data volumes](https://docs.docker.com/engine/storage/volumes/#back-up-restore-or-migrate-data-volumes): mẫu backup/restore volume.
- [PostgreSQL — pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html): logical backup nhất quán.
- [PostgreSQL — Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html): WAL archiving và PITR.
- [Restic Documentation](https://restic.readthedocs.io/): repository mã hóa, backup, check và retention.
- [NIST SP 800-34 Rev. 1](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final): contingency planning và kiểm thử phục hồi hệ thống.

