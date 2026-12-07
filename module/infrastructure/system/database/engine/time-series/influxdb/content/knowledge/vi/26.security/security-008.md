# Bảo vệ object storage, ổ đĩa và bản sao lưu

> **Chương:** Bảo mật  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian trong InfluxDB cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp, các thế hệ InfluxDB và ngôn ngữ truy vấn phù hợp; thực hành thu thập bằng Telegraf, lưu giữ dữ liệu, cảnh báo và tối ưu vận hành.

## 1. Mục tiêu bảo vệ dữ liệu ở lớp lưu trữ

Dữ liệu InfluxDB có thể chứa địa chỉ IP, mã thiết bị, vị trí, nhịp vận hành, lịch sử truy cập, chỉ số sản xuất hoặc dữ liệu cảm biến có giá trị kinh doanh. Khi bảo vệ hệ thống, không chỉ API và token cần được bảo vệ. Bản sao của tệp TSM, WAL, Parquet, catalog hoặc thư mục backup cũng có thể tiết lộ gần như toàn bộ dữ liệu và metadata của hệ thống.

Bài học này tập trung vào ba lớp:

1. **Object storage:** bucket/container hoặc object store tương thích S3 nơi InfluxDB 3 lưu Parquet và metadata.
2. **Ổ đĩa:** thư mục TSM/WAL/meta của InfluxDB 1.x/2.x, thư mục data cục bộ của InfluxDB 3 Core, volume container và vùng staging backup.
3. **Bản sao lưu:** quyền truy cập, mã hóa, tính nhất quán, thời gian lưu, bản sao ngoài miền lỗi và khả năng khôi phục.

Mục tiêu không phải là tạo thêm một bản sao dữ liệu đơn thuần. Một chiến lược an toàn phải trả lời được: ai có thể đọc hoặc xóa dữ liệu, dữ liệu được mã hóa ở đâu, bản backup có nhất quán không, khóa giải mã được giữ ở đâu, và đội vận hành có thể phục hồi trong thời gian cam kết hay không.

### 1.1. Tình huống đe dọa

| Tình huống | Hậu quả | Biện pháp trọng tâm |
| --- | --- | --- |
| Bucket bị public hoặc policy quá rộng | Người ngoài đọc hoặc tải toàn bộ Parquet | Block public access, IAM least privilege, kiểm tra bucket policy |
| Access key của object store bị lộ | Kẻ tấn công đọc, ghi đè hoặc xóa dữ liệu | IAM role ngắn hạn, xoay vòng credential, audit và giới hạn quyền |
| Máy chủ hoặc ổ đĩa bị lấy cắp | Tệp TSM/WAL/meta hoặc Parquet local bị đọc offline | Mã hóa volume, hạn chế filesystem permission, bảo vệ khóa |
| Ransomware xóa cả data lẫn backup gắn cùng quyền | Mất khả năng phục hồi | Backup ở account/bucket riêng, credential riêng, versioning/immutability |
| Backup đang chạy nhưng file thay đổi | Bộ backup chứa catalog và data không cùng trạng thái | Dùng quy trình backup đúng theo phiên bản và storage engine |
| Restore dùng sai phiên bản hoặc sai thứ tự | Node không khởi động hoặc catalog không khớp Parquet | Ghi lại version, node/cluster ID và kiểm thử restore |
| Bản backup chứa token hoặc cấu hình nhạy cảm | Lộ quyền truy cập sau khi lấy được backup | Mã hóa backup, giới hạn người đọc, quản lý secret riêng |

### 1.2. Phân biệt bảo vệ dữ liệu và tính sẵn sàng

Replication, high availability và backup giải quyết các vấn đề khác nhau. Replica giúp tiếp tục phục vụ khi một node lỗi; nó có thể đồng bộ cả dữ liệu bị xóa nhầm hoặc dữ liệu sai. Backup giữ một điểm phục hồi độc lập. Mã hóa bảo vệ tính bí mật khi dữ liệu nằm trên đĩa hoặc object store; nó không ngăn người có quyền hợp lệ truy vấn dữ liệu.

Vì vậy, cần phối hợp phân quyền, mã hóa, backup độc lập và diễn tập restore. Không coi một trong các cơ chế đó là thay thế hoàn toàn cho các cơ chế còn lại.

## 2. Mô hình lưu trữ theo thế hệ InfluxDB

Các thế hệ InfluxDB có layout vật lý và công cụ backup khác nhau. Không dùng lệnh backup của một thế hệ để xử lý trực tiếp file nội bộ của thế hệ khác.

| Thế hệ | Thành phần lưu trữ chính | Vị trí cần bảo vệ | Cách backup tiêu biểu |
| --- | --- | --- | --- |
| InfluxDB 1.x / TSM | TSM shard files, WAL, metastore | `data.dir`, `wal-dir`, `meta.dir` và backup directory | `influxd backup -portable` / `influxd restore -portable` |
| InfluxDB 2.x / TSM | TSM engine, BoltDB metadata, engine data/WAL | Data directory, BoltDB, backup directory và token/secret vận hành | `influx backup` / `influx restore` |
| InfluxDB 3 Core | Parquet objects và catalog/WAL/snapshots trong object store hoặc local file object store | Bucket/container, node prefix, credential và data directory nếu dùng `file` | Backup thủ công theo thứ tự object-store; không có built-in backup/restore CLI trong Core |
| InfluxDB 3 Enterprise | Object storage dùng chung cho cluster và node state | Cluster prefix, node prefixes, compactor state, license/config và bucket credentials | CLI backup/restore khi storage engine đã nâng cấp; manual procedure cho Parquet engine cũ |

### 2.1. InfluxDB 1.x và 2.x dùng TSM

TSM lưu shard data theo tệp tối ưu đọc; WAL giữ các write mới trước khi chúng được compact vào TSM. Metastore hoặc metadata database chứa thông tin về database, retention policy, shard và cấu hình. Nếu chỉ sao chép thư mục TSM mà bỏ WAL hoặc metadata, bản sao có thể thiếu write gần nhất hoặc không đủ thông tin để mở shard.

InfluxDB 1.x thường có ba đường dẫn cấu hình riêng: `data.dir`, `data.wal-dir` và `meta.dir`. InfluxDB 2.x quản lý data directory và metadata database theo layout của phiên bản cài đặt. Xác định chính xác thư mục thực tế từ cấu hình của node trước khi thiết kế snapshot hoặc filesystem backup. <sup>[1], [2]</sup>

### 2.2. InfluxDB 3 dùng object storage và Parquet

InfluxDB 3 Core có thể dùng object store kiểu `file` trên local disk, `s3` (bao gồm dịch vụ tương thích S3 như MinIO), Google Cloud Storage hoặc Azure Blob Storage. Data được lưu thành Parquet; catalog, WAL và snapshot cũng nằm trong cấu trúc object storage. Object store là nguồn sự thật cho catalog state, không chỉ là một thư mục export để tùy ý đồng bộ. <sup>[3], [4]</sup>

InfluxDB 3 Enterprise dùng object storage cho dữ liệu và metadata của cluster. Tùy storage engine, quy trình backup có thể là lệnh built-in hoặc sao chép thủ công các object theo thứ tự. Vì thế, phải ghi nhận cả edition, version, storage engine, cluster ID và node ID trong runbook. <sup>[5]</sup>

## 3. Xây dựng ranh giới tin cậy cho object storage

Object store thường chứa dữ liệu bền vững và catalog. Credential có quyền truy cập bucket vì vậy tương đương một quyền rất lớn trên dữ liệu InfluxDB. Tạo danh tính riêng cho mỗi cluster hoặc workload; không dùng chung một access key với ứng dụng khác, công cụ phân tích và job backup.

### 3.1. Phân tách bucket dữ liệu và bucket backup

Thiết kế tham khảo:

```mermaid
flowchart TD
    A["InfluxDB 3 node / cluster"] -->|"IAM role: read/write/delete prefix"| B["Primary object bucket"]
    B --> C["Parquet, WAL, snapshots, catalog"]
    D["Backup job / Enterprise backup engine"] -->|"read source"| B
    D -->|"write only"| E["Backup bucket / account riêng"]
    F["Restore operator"] -->|"temporary read access"| E
    F -->|"controlled restore"| G["Recovery environment"]
    H["KMS / key management"] --> B
    H --> E
```

Bucket backup nên ở account hoặc project riêng, có quyền quản trị tách biệt và không được ghi/xóa bởi credential đang chạy InfluxDB. Nếu cùng một IAM role có thể xóa cả bucket dữ liệu và backup, ransomware hoặc access key bị lộ có thể phá hủy cả hai.

### 3.2. Quyền tối thiểu cho S3

Tài liệu InfluxDB 3 Core đưa ví dụ quyền tối thiểu cơ bản cho object store S3:

- Trên bucket: `s3:GetBucketLocation` và `s3:ListBucket`.
- Trên object trong bucket: `s3:PutObject`, `s3:GetObject` và `s3:DeleteObject`.

Đây là quyền của tiến trình InfluxDB để đọc/ghi/quản lý object trong bucket. Không cấp `s3:*` trên mọi bucket của tài khoản. Giới hạn Resource vào đúng bucket và prefix của cluster/node. Trong production, ưu tiên IAM role (ví dụ instance profile hoặc workload identity/IRSA trên EKS) thay cho access key dài hạn nếu nền tảng hỗ trợ. <sup>[6]</sup>

Ví dụ policy tối giản minh họa phạm vi tài nguyên:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "BucketMetadata",
      "Effect": "Allow",
      "Action": [
        "s3:GetBucketLocation",
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::influxdb-prod"
    },
    {
      "Sid": "InfluxObjects",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:DeleteObject"
      ],
      "Resource": "arn:aws:s3:::influxdb-prod/cluster-a/*"
    }
  ]
}
```

Policy thực tế phải phù hợp cách triển khai, prefix, provider và thao tác backup/restore. Nếu bật SSE-KMS bằng customer-managed key, bổ sung quyền KMS cần thiết cho role (thường gồm encrypt/data key khi ghi và decrypt khi đọc) và giới hạn key policy theo đúng principal. Không cấp quyền quản trị key cho tiến trình InfluxDB nếu không cần.

### 3.3. Không công khai bucket

Với S3, bật Block Public Access ở cấp account và bucket; không tạo public ACL hoặc policy cho phép anonymous principal. Dùng bucket policy để từ chối request không qua TLS và chỉ cho phép principal thuộc workload được phê duyệt. Với Azure Blob hoặc GCS, tắt anonymous/public access và dùng managed identity/service account.

Đừng nhầm endpoint riêng (private endpoint/VPC endpoint) với mã hóa. Private networking giảm bề mặt truy cập; TLS vẫn cần để bảo vệ dữ liệu trên đường truyền.

### 3.4. Object store phải có consistency semantics phù hợp

InfluxDB 3 Core yêu cầu object store có:

1. Strong read-after-write: GET ngay sau PUT thành công phải thấy object vừa ghi.
2. Strong list-after-write: LIST ngay sau PUT phải thấy key mới.
3. Conditional PUT (PUT-if-not-exists): hai thao tác tạo cùng key phải được tuần tự hóa; chỉ một thao tác thành công.

Backend không đáp ứng các semantics này có thể gây catalog split-brain, đọc dữ liệu cũ khi node khởi động hoặc cảnh báo node state. Không thay S3 bằng một dịch vụ “S3-compatible” chỉ dựa trên tên giao thức; phải kiểm tra semantics và yêu cầu hỗ trợ của nhà cung cấp. <sup>[4]</sup>

## 4. Mã hóa object storage và quản lý khóa

Mã hóa at-rest ở object store thường do nhà cung cấp lưu trữ thực hiện. Với S3, cấu hình default bucket encryption (SSE-S3 hoặc SSE-KMS); với Azure Blob và Google Cloud Storage, dùng cơ chế mã hóa phía dịch vụ hoặc customer-managed key theo yêu cầu tổ chức. InfluxDB 3 ghi Parquet vào object store, nhưng không nên suy ra rằng việc bật token/auth của InfluxDB tự động mã hóa object ở bucket.

### 4.1. Chọn khóa do provider quản lý hay customer-managed

| Cơ chế | Khi phù hợp | Điểm cần kiểm soát |
| --- | --- | --- |
| Provider-managed key | Cần mã hóa at-rest cơ bản, vận hành đơn giản | Xác nhận dịch vụ đã bật mặc định và phạm vi áp dụng |
| Customer-managed key (KMS/Key Vault/Cloud KMS) | Cần kiểm soát key policy, audit, rotation và thu hồi | Quyền encrypt/decrypt, key availability, rotation và khôi phục key |
| Mã hóa volume/ổ đĩa | Object store là local filesystem hoặc TSM nằm trên disk | Khóa mở volume, snapshot và bản backup phải được bảo vệ cùng chuẩn |
| Mã hóa backup riêng | Bản sao lưu được tải về NAS, ổ rời hoặc vùng lưu trữ độc lập | Khóa backup tách khỏi bucket và account đang chạy database |

Nếu dùng customer-managed key, backup không thể giải mã khi key bị xóa hoặc quyền KMS bị thu hồi. Không xóa key cũ ngay sau rotation; giữ key version cần thiết cho toàn bộ thời hạn lưu backup. Diễn tập restore phải kiểm tra quyền decrypt bằng chính danh tính sẽ dùng trong sự cố.

### 4.2. Mã hóa TLS tới object store

InfluxDB 3 Core có tùy chọn `--object-store-tls-allow-insecure` cho một số môi trường object store có chứng chỉ không hợp lệ. Tùy chọn này tắt xác minh chứng chỉ TLS và chỉ nên dùng thử nghiệm; production phải cài CA/certificate hợp lệ, dùng HTTPS và xác minh hostname. <sup>[7]</sup>

Không truyền access key trong command line nếu hệ thống ghi lại process arguments hoặc shell history. Ưu tiên workload identity/role; nếu buộc dùng secret, nạp từ secret manager hoặc file cấu hình chỉ service account đọc được.

### 4.3. Versioning, soft delete và Object Lock

Object versioning/soft delete có thể giúp khôi phục object bị ghi đè hoặc xóa nhầm. Tài liệu Core gợi ý cân nhắc versioning ngắn hạn, thường khoảng 1–2 ngày, trên bucket dữ liệu. InfluxDB 3 chủ yếu ghi Parquet immutable và compaction tạo object mới, nên versioning hữu ích nhất khi cần phục hồi một số object bị xóa nhầm; giữ version lâu làm tăng chi phí. Versioning không thay thế backup định kỳ sang bucket/account riêng. <sup>[8]</sup>

Object Lock/WORM có thể phù hợp với bucket backup nhằm chống xóa trái phép, nhưng phải thiết kế retention và quyền xóa phù hợp. Không áp retention lock một cách máy móc lên bucket dữ liệu đang hoạt động: compaction và lifecycle của InfluxDB cần quản lý object cũ. Thử nghiệm với nhà cung cấp và InfluxData trước khi áp dụng policy bất biến lên primary object store.

## 5. Bảo vệ ổ đĩa và filesystem

Đối với InfluxDB 1.x/2.x, data, WAL và metadata thường nằm trên filesystem của máy chủ. Với InfluxDB 3 Core dùng `--object-store file`, Parquet, catalog, WAL và snapshots cũng được ghi xuống local data directory. Quyền đọc filesystem có thể vượt qua lớp API/token của InfluxDB; vì vậy chỉ process và operator được ủy quyền mới nên đọc các thư mục này.

### 5.1. Quyền sở hữu và permission

- Chạy InfluxDB bằng service account riêng, không chạy bằng `root` hoặc tài khoản người dùng tương tác.
- Chỉ service account và nhóm vận hành được phê duyệt mới có quyền đọc/ghi data, WAL, meta, cấu hình và log.
- Đặt permission mặc định hạn chế (ví dụ directory `0750`, file chứa secret/private key `0600`); điều chỉnh theo user/group và cách triển khai thực tế.
- Không đặt thư mục data dưới web root, thư mục chia sẻ chung hoặc home directory người dùng.
- Hạn chế quyền đọc trên file cấu hình chứa object-store credentials, TLS private key và token khởi tạo.
- Dùng ACL, audit filesystem và quản lý quyền sudo để tránh operator không liên quan sao chép database directory.

Ví dụ kiểm tra ownership trên Linux:

```bash
sudo install -d -o influxdb -g influxdb -m 0750 /var/lib/influxdb/data
sudo install -d -o influxdb -g influxdb -m 0750 /var/lib/influxdb/wal
sudo install -d -o influxdb -g influxdb -m 0750 /var/lib/influxdb/meta

sudo chown -R influxdb:influxdb /var/lib/influxdb
sudo chmod 0750 /etc/influxdb
```

Các đường dẫn và tên user ở ví dụ phù hợp một kiểu cài đặt InfluxDB 1.x trên Linux; không áp nguyên xi sang container, InfluxDB 2.x hoặc gói InfluxDB 3 Core. Trước khi thay ownership/permission trên node đang chạy, xác minh service user và mount thực tế để không làm database mất quyền truy cập.

### 5.2. Mã hóa volume và snapshot

InfluxDB OSS v1 không cung cấp mã hóa dữ liệu at-rest tích hợp; tài liệu InfluxData khuyến nghị dùng mã hóa ở lớp đĩa. Với TSM/WAL/meta trên máy ảo hoặc máy vật lý, dùng encrypted block volume của cloud hoặc full-disk encryption như LUKS/dm-crypt. Với local object store của InfluxDB 3 Core, mã hóa volume chứa data directory. <sup>[9]</sup>

Token hashing trong InfluxDB OSS 2.9.0 bảo vệ token được lưu trong metadata; nó không mã hóa các file TSM/WAL hoặc toàn bộ data directory. Vì vậy, vẫn áp dụng mã hóa volume ở lớp hệ điều hành/cloud cho dữ liệu InfluxDB 2.x và bảo vệ khóa giải mã độc lập.

Mã hóa volume chỉ bảo vệ khi dữ liệu nằm trên thiết bị/volume bị tháo hoặc snapshot bị truy cập trái phép. Khi volume đã được mount và service đang chạy, tiến trình có quyền đọc vẫn đọc được dữ liệu. Do đó vẫn phải hạn chế filesystem permission, process privilege và quyền snapshot.

Snapshot của volume cũng là một bản sao dữ liệu. Kiểm tra snapshot có kế thừa encryption key, retention, IAM policy và vị trí lưu trữ an toàn hay không. Không coi snapshot trong cùng account và cùng quyền xóa là bản backup độc lập.

### 5.3. Tách mount và bảo vệ WAL

Với TSM, có thể đặt data và WAL trên volume riêng theo yêu cầu hiệu năng/IOPS. Điều này giúp quản lý dung lượng và phục hồi, nhưng backup phải giữ được quan hệ giữa WAL, TSM và metadata. Khi chụp snapshot nhiều volume, dùng cơ chế snapshot group nhất quán hoặc dừng/flush database theo quy trình; snapshot từng volume tại các thời điểm khác nhau có thể tạo trạng thái không tương thích.

Không xóa WAL bằng thao tác filesystem để giải phóng dung lượng. WAL là một phần đường durability; nếu filesystem đầy, xử lý theo runbook dung lượng và quy trình InfluxDB thay vì xóa file đang được tiến trình sử dụng.

### 5.4. Sandbox mặc định của InfluxDB 3 Core

Trên Linux cài bằng DEB/RPM với systemd 248 trở lên, InfluxDB 3 Core có unit service được cấu hình sandbox: chạy bằng user không đặc quyền `influxdb3`, `UMask=0027`, `ProtectSystem=strict`, `ProtectHome=true`, `PrivateTmp=true`, `NoNewPrivileges=true` và một số giới hạn syscall/namespace. Đây là lớp giảm thiểu tác động nếu process bị xâm nhập; nó không thay thế permission trên bucket hoặc mã hóa volume. <sup>[10]</sup>

Thư mục cấu hình mặc định là `/etc/influxdb3`; nếu đặt credentials nhạy cảm ở đây, tài liệu khuyến nghị điều chỉnh permission xuống `0750`. Data directory mặc định cho object store `file` của gói DEB/RPM là `/var/lib/influxdb3/data`. Chỉ chỉnh unit bằng `systemctl edit influxdb3-core`, không sửa trực tiếp unit do package cài đặt. Full sandbox yêu cầu systemd 248 trở lên; trên phiên bản cũ, một số directive có thể không được áp dụng. <sup>[10]</sup>

### 5.5. Container và volume mount

- Mount data directory vào persistent volume; không dựa vào writable layer của container.
- Chỉ mount backup volume vào container khi job backup cần truy cập; không để container database ghi/xóa bản backup.
- Chạy container bằng UID/GID không đặc quyền và đồng bộ ownership của volume.
- Hạn chế quyền Docker socket; quyền điều khiển Docker gần tương đương quyền root trên host.
- Bảo vệ file compose, Kubernetes Secret, environment file và manifest có object-store credential.
- Khi restore, xác minh user trong container có thể đọc file và permission không mở rộng hơn cần thiết.

## 6. Mã hóa đường truyền và vùng trung gian

Mã hóa at-rest không bảo vệ dữ liệu trong lúc truyền từ Telegraf, ứng dụng, InfluxDB, object store hoặc backup target. Bật TLS trên các kết nối đi qua mạng và xác minh chứng chỉ ở cả client lẫn server.

### 6.1. Kết nối client tới InfluxDB

Với InfluxDB 3 Core/Enterprise, cấu hình chứng chỉ và private key bằng `--tls-cert` và `--tls-key`; đặt minimum TLS version là `tls-1.2` hoặc `tls-1.3` theo yêu cầu môi trường. Với InfluxDB 1.x/2.x, bật HTTPS/TLS bằng cấu hình tương ứng của phiên bản. Telegraf, CLI, Java client và proxy phải tin cậy CA và xác minh hostname; không dùng chế độ bỏ qua xác minh chứng chỉ trong production. <sup>[11], [12]</sup>

### 6.2. Mạng nội bộ và cổng backup

Chỉ mở cổng cần thiết từ các subnet/client được phê duyệt. InfluxDB 1.x dùng port `8088` cho backup/restore RPC; không expose port này ra Internet, và nếu cần remote backup thì chỉ allowlist máy backup. API query/write cần được giới hạn bằng firewall, security group hoặc private endpoint. <sup>[9]</sup>

Đối với InfluxDB 3, tránh bind API công khai trước khi cấu hình authentication và network policy. Ưu tiên private network, reverse proxy/API gateway có TLS và access control, giới hạn egress tới đúng object-store endpoint.

### 6.3. Bảo vệ vùng staging và file backup

Backup thường đi qua một vùng tạm trước khi được đẩy lên kho lưu trữ khác. Thư mục staging phải có permission tương đương hoặc chặt hơn data directory, được mã hóa, có dung lượng/quota riêng và được dọn theo retention. Không để file backup trong thư mục web server, shared drive mở rộng hoặc thư mục người dùng không được kiểm soát.

Sau khi upload, xác minh object/manifest và checksum nếu quy trình tạo checksum; sau đó xóa staging an toàn theo chính sách media. Trên SSD/cloud block storage, lệnh xóa file không nhất thiết ghi đè vật lý; mã hóa volume và hủy quyền/key là biện pháp bảo vệ quan trọng hơn.

## 7. Thiết kế chiến lược backup có thể phục hồi

Backup phải được thiết kế từ mục tiêu khôi phục, không chỉ từ lịch chạy cron.

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, tính theo thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ sau sự cố.
- **Retention:** thời gian giữ các bản full/incremental và bản sao lưu bất biến.
- **Restore scope:** một bucket/database, một node, một cluster hay toàn bộ môi trường.
- **Dependency:** binary/version InfluxDB, storage engine, node/cluster ID, credentials, TLS certificates, KMS key và cấu hình cần để mở lại dữ liệu.

Ví dụ: nếu RPO là 15 phút và RTO là 2 giờ, lịch backup mỗi ngày một lần không đáp ứng RPO. Phải chọn cơ chế snapshot/backup hoặc persistence phù hợp, rồi đo thời gian restore thực tế. Không suy RPO chỉ từ tần suất chạy backup; với InfluxDB 3, dữ liệu mới ghi có thể vẫn còn trong memory/WAL và chưa được đưa vào điểm backup tùy loại engine.

### 7.1. Mô hình 3-2-1 và bản sao chống xóa

Một thiết kế tham khảo:

1. Bản dữ liệu chính trên object store hoặc volume production.
2. Bản backup định kỳ ở bucket khác, khác account/project hoặc vùng lỗi.
3. Một bản sao thứ ba ở vị trí độc lập hoặc offline theo yêu cầu phục hồi.
4. Credential backup khác credential InfluxDB; database process không có quyền xóa bản backup.
5. Có versioning/immutability và retention lock trên backup target nếu phù hợp.

Mô hình 3-2-1 là nguyên tắc vận hành; không bắt buộc mọi môi trường phải dùng đúng một nhà cung cấp. Điều quan trọng là sự cố hoặc credential của primary không thể đồng thời phá hủy mọi bản backup.

### 7.2. Nội dung cần sao lưu

| Thành phần | Vì sao cần | Lưu ý |
| --- | --- | --- |
| Time-series data | Metrics, sensor readings và events | Dùng công cụ backup đúng phiên bản |
| Metadata/catalog | Database, bucket, schema, retention, catalog state | Không tách khỏi data files khi backup thủ công |
| WAL/snapshot | Write chưa compact và mốc nhất quán | Không bỏ qua nếu quy trình phiên bản yêu cầu |
| Cấu hình server | Endpoint, storage path, TLS, node/cluster ID | Lưu bản đã redaction secret |
| Token/credential | Xác thực khi restore và khởi động | Quản lý bằng secret manager, không lưu plaintext tùy tiện trong backup |
| TLS certificate/private key | Khôi phục kênh TLS | Bảo vệ private key riêng và kiểm soát expiry |
| KMS key metadata/policy | Giải mã object/volume đã mã hóa | Key không được xóa trước khi hết retention backup |
| License/Enterprise config | Khởi động Enterprise cluster | Sao lưu theo yêu cầu edition và quy trình chính thức |

### 7.3. Bảo vệ backup

- Mã hóa backup khi truyền và khi lưu.
- Tách quyền tạo backup, đọc backup, xóa backup và restore.
- Dùng tên backup duy nhất; lưu manifest, version và checksum.
- Lưu runbook restore cùng backup nhưng không lưu token/secret dạng plaintext trong runbook.
- Bật audit cho thao tác đọc, xóa, thay đổi retention và thay đổi key policy.
- Thiết lập lifecycle để xóa theo retention đã duyệt; kiểm tra không xóa nhầm backup incremental parent khi còn child phụ thuộc.
- Thường xuyên khôi phục thử vào môi trường cô lập và kiểm tra dữ liệu, không chỉ kiểm tra file có tồn tại.

### 7.4. Vì sao snapshot/replica không thay thế backup?

Snapshot có thể cùng account, cùng key và cùng quyền xóa với primary. Replica thường đồng bộ cả thao tác xóa hoặc dữ liệu hỏng. Versioning giúp phục hồi object bị xóa/ghi đè trong một khoảng ngắn nhưng không phải lúc nào cũng phục hồi được cả dataset về một thời điểm nhất quán. Backup tách biệt và restore được kiểm thử mới là cơ chế phục hồi có thể dự đoán.

## 8. Backup và restore InfluxDB 1.x

InfluxDB 1.x dùng TSM và có công cụ riêng `influxd backup`/`influxd restore`. Với InfluxDB OSS 1.5 trở lên, ưu tiên portable format nếu cần khả năng tương thích trong dải phiên bản được hỗ trợ. Legacy format chỉ dùng khi có yêu cầu tương thích với phiên bản rất cũ. <sup>[13]</sup>

### 8.1. Backup portable

Ví dụ backup tất cả database:

```bash
influxd backup -portable /secure-backups/influxdb-1/full-2026-12-07
```

Backup một database hoặc một khoảng thời gian có thể dùng thêm cờ `-db`, `-start`, `-stop` theo tài liệu của phiên bản. Cần nhớ time-based backup chọn shard có điểm nằm trong khoảng thời gian, không cắt từng point chính xác theo ranh giới; khi restore có thể xuất hiện dữ liệu nằm ngoài khoảng thời gian yêu cầu. <sup>[13]</sup>

### 8.2. Yêu cầu nhất quán và giới hạn

- InfluxDB service phải chạy khi dùng backup utility thông thường; ngoại lệ là một số offline legacy restore.
- Source và target restore phải cùng version hoặc khác nhau trong phạm vi minor version được tài liệu hỗ trợ.
- Portable backup utility bỏ qua WAL và in-memory cache; nó không phải bản sao byte-for-byte của mọi file đang hoạt động.
- Không tự sao chép riêng `data/` trong lúc server đang ghi rồi coi đó là backup hoàn chỉnh.
- Backup/restore RPC mặc định dùng port `8088`; giới hạn port này trong mạng riêng và chỉ cấp quyền cho host backup được phép.

### 8.3. Restore

Ví dụ restore portable backup:

```bash
influxd restore -portable /secure-backups/influxdb-1/full-2026-12-07
```

Trước khi restore vào production, xác minh phiên bản đích, format, dung lượng và phạm vi database. Nếu thao tác offline legacy restore, lưu ý đây là thao tác ghi đè dữ liệu đích. Chạy thử trên node/volume mới và xác minh database, retention policy, shard, query mẫu trước khi chuyển traffic.

### 8.4. Bảo vệ metadata và backup RPC

Metastore có thể chứa thông tin database, retention policy, shard và continuous query; backup metadata quan trọng tương đương backup dữ liệu. Không mở port `8088` ra Internet. Nếu backup qua host khác, firewall chỉ cho phép địa chỉ máy backup; bảo vệ thư mục backup và file metadata theo cùng phân loại dữ liệu của database. <sup>[2], [9], [13]</sup>

## 9. Backup và restore InfluxDB 2.x

InfluxDB OSS 2.x cung cấp `influx backup` và `influx restore` để sao lưu dữ liệu cùng metadata từ instance OSS. Backup được ghi thành một bộ file trong thư mục đích. CLI yêu cầu quyền/token phù hợp với instance và tổ chức. <sup>[14]</sup>

### 9.1. Backup toàn bộ instance OSS

Ví dụ dùng CLI config hoặc biến môi trường đã thiết lập host, org và token:

```bash
influx backup /secure-backups/influxdb-2/full-2026-12-07
```

Có thể truyền `--host`, `--org` hoặc `--org-id`, `--token` theo yêu cầu. Không đặt token trực tiếp vào script đã commit, log CI hoặc lịch sử shell. Ưu tiên secret manager và danh tính backup có quyền tối thiểu cần thiết.

### 9.2. Restore và giới hạn bucket

Ví dụ restore backup vào instance OSS:

```bash
influx restore /secure-backups/influxdb-2/full-2026-12-07
```

Lệnh restore không thể restore trực tiếp vào bucket đã tồn tại. Có thể dùng `--new-bucket` để tạo bucket mới, hoặc xóa bucket đích trước khi restore nếu quy trình đã phê duyệt và dữ liệu cũ đã được bảo vệ. Cẩn trọng với `--full`: nó thay thế toàn bộ time-series data và key-value data như token, dashboard, user và metadata khác. <sup>[15]</sup>

### 9.3. Token hashing từ InfluxDB OSS 2.9.0

Từ InfluxDB OSS 2.9.0, token hashing được bật mặc định: token được lưu dạng hash trên disk; bản sao database file không chứa token plaintext có thể dùng trực tiếp. Token gốc không thể khôi phục ngược sau khi hash. Backup tạo từ instance 2.9.0+ mặc định không chứa plaintext operator token; full restore cần cung cấp operator token bằng `influx restore --operator-token` với influx CLI 2.8.0 trở lên. Ghi nhận operator token dùng cho restore trước lần khởi động đầu tiên khi nâng cấp lên 2.9.0. <sup>[14], [15]</sup>

### 9.4. Những điều không được nhầm lẫn

- `influx backup` là lệnh của InfluxDB OSS v2; không dùng cho InfluxDB Cloud hoặc để backup file nội bộ của InfluxDB 1.x.
- Backup v2 không tự thay thế bản sao của cấu hình hệ điều hành, TLS private key, secret manager hay KMS policy.
- Backup v2.9+ và quy trình restore phải tính đến token hashing; giữ operator token trong secret vault có kiểm soát.
- Nếu cần khôi phục vào bucket mới để kiểm tra, dùng `--new-bucket` và xác minh dữ liệu trước khi chuyển ứng dụng sang bucket đó.

## 10. Backup và restore InfluxDB 3 Core

InfluxDB 3 Core lưu dữ liệu và metadata trong object storage. Theo tài liệu Core hiện hành, Core **không có built-in backup/restore commands**; cần sao chép các object theo thứ tự được công bố. Quy trình này áp dụng cho object store bền vững như local file, S3/S3-compatible (MinIO), Azure Blob và Google Cloud Storage; không áp dụng cho object store kiểu memory vì dữ liệu không được persist. <sup>[8]</sup>

### 10.1. Cấu trúc object cần hiểu

| Đường dẫn dưới node prefix | Nội dung | Vai trò khi phục hồi |
| --- | --- | --- |
| `<node_id>/_catalog_checkpoint` | Catalog checkpoint | Điểm checkpoint của trạng thái catalog |
| `<node_id>/catalog/` | Catalog log | Các thay đổi metadata kể từ checkpoint |
| `<node_id>/wal/` | Write-ahead log | Các write chưa nằm hoàn toàn trong snapshot/Parquet |
| `<node_id>/snapshots/` | Snapshot files | Manifest/summary tham chiếu Parquet đã persist |
| `<node_id>/dbs/<db>/<table>/<date>/` | Parquet files | Dữ liệu theo database, table và thời gian |
| `<node_id>/table-snapshots/` | Table snapshot cache | Có thể tái tạo sau restart; không bắt buộc trong backup Core |

Tên node ID và prefix là một phần của layout. Khi sao chép sang backup bucket, giữ nguyên cấu trúc thư mục và lưu node ID, object-store type, version InfluxDB cùng thời điểm backup trong manifest/runbook. <sup>[8]</sup>

### 10.2. Thứ tự backup thủ công

Tài liệu Core khuyến nghị sao chép theo thứ tự:

1. `snapshots/`
2. `dbs/`
3. `wal/`
4. `catalog/`
5. `_catalog_checkpoint`

Thực hiện trong downtime hoặc giai đoạn tải thấp nếu có thể. Sao chép file khi server đang hoạt động là quá trình transient; nếu file thay đổi trong lúc copy, bộ backup có thể không phản ánh một trạng thái nhất quán. Dùng storage/filesystem snapshot nếu nền tảng hỗ trợ và đã kiểm chứng semantics. <sup>[8]</sup>

Ví dụ với local file object store:

```bash
set -euo pipefail

: "$DATA_DIR"
: "$NODE_ID"
: "$BACKUP_DIR"

SOURCE="$DATA_DIR/$NODE_ID"
DEST="$BACKUP_DIR/$NODE_ID"

mkdir -p "$DEST"
cp -a "$SOURCE/snapshots" "$DEST/"
cp -a "$SOURCE/dbs" "$DEST/"
cp -a "$SOURCE/wal" "$DEST/"
cp -a "$SOURCE/catalog" "$DEST/"
cp -a "$SOURCE/_catalog_checkpoint" "$DEST/"

printf 'Backup copied to %s\n' "$DEST"
```

Đây là ví dụ thao tác sao chép theo thứ tự tài liệu, không phải công cụ tạo snapshot giao dịch. Hãy chạy trong maintenance window hoặc sau khi đã tạo một storage snapshot nhất quán. Destination phải nằm ngoài data directory và được mã hóa/giới hạn quyền riêng.

### 10.3. Sao chép từ S3 sang backup bucket

Ví dụ lệnh minh họa thứ tự object prefix:

```bash
set -euo pipefail

SOURCE_BUCKET="influx-primary"
BACKUP_BUCKET="influx-backups"
NODE_ID="node-a"
BACKUP_PREFIX="backup-20261207"

aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/snapshots/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/snapshots/"
aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/dbs/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/dbs/"
aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/wal/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/wal/"
aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/catalog/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/catalog/"
aws s3 cp "s3://$SOURCE_BUCKET/$NODE_ID/_catalog_checkpoint" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/_catalog_checkpoint"
```

Trong production, thay bucket/node ID bằng cấu hình thật lấy từ secret/config store; không ghi credential vào script. Backup role chỉ cần đọc primary và ghi backup prefix. Không cấp quyền xóa primary cho job backup nếu không cần.

### 10.4. Restore Core

Restore là thao tác ghi đè trạng thái hiện có. Ưu tiên khôi phục vào data directory/bucket mới hoặc recovery environment; chỉ thay thế production sau khi đã xác minh backup và có phương án rollback. Tài liệu Core đề xuất thứ tự restore:

1. Catalog checkpoint file.
2. Catalog directory.
3. WAL directory.
4. Database (`dbs`) directory.
5. Snapshots directory.

Ví dụ restore vào local data directory mới:

```bash
set -euo pipefail

: "$BACKUP_DIR"
: "$DATA_DIR"
: "$NODE_ID"

DEST="$DATA_DIR/$NODE_ID"
mkdir -p "$DEST"

cp -a "$BACKUP_DIR/$NODE_ID/_catalog_checkpoint" "$DEST/"
cp -a "$BACKUP_DIR/$NODE_ID/catalog" "$DEST/"
cp -a "$BACKUP_DIR/$NODE_ID/wal" "$DEST/"
cp -a "$BACKUP_DIR/$NODE_ID/dbs" "$DEST/"
cp -a "$BACKUP_DIR/$NODE_ID/snapshots" "$DEST/"
```

Trước khi start server, bảo đảm process InfluxDB đã dừng nếu đang thay data directory hiện hữu, ownership đúng service account và cấu hình trỏ đúng object store/node ID. Không chạy lệnh xóa đệ quy trên bucket hoặc data directory production nếu chưa có phê duyệt và bản sao xác minh.

### 10.5. Recovery point và giới hạn

Recovery của Core đạt tới một thời điểm nhất quán theo snapshot mới nhất có trong backup. Dữ liệu được ghi sau snapshot có thể không còn nếu WAL tương ứng đã bị xóa sau thời điểm backup. Parquet files không có snapshot reference sẽ bị bỏ qua. Thư mục `table-snapshots/` có thể loại khỏi backup vì được tái tạo khi restart; đưa vào chỉ làm tăng kích thước. <sup>[8]</sup>

Tài liệu Core khuyến nghị versioning ngắn hạn, thường 1–2 ngày, như một lớp bảo vệ bổ sung cho object bị xóa nhầm; backup định kỳ sang object store riêng vẫn cần thiết để chống corruption, compromise hoặc xóa hàng loạt ở primary. <sup>[8]</sup>

## 11. Backup và restore InfluxDB 3 Enterprise

InfluxDB 3 Enterprise có hai đường backup tùy storage engine:

- Cluster trên upgraded storage engine (mặc định cho cluster mới hoặc sau khi chạy upgrade `--upgrade-pacha-tree`): dùng built-in `influxdb3` backup/restore CLI.
- Cluster còn chạy Parquet engine (ví dụ cluster khởi tạo từ 3.10 trở xuống chưa nâng cấp): dùng manual object-storage procedure.

Không chạy built-in backup CLI trên cluster Parquet engine cũ; endpoint backup có thể trả 404. Built-in backup/restore chạy trên node thực hiện compaction và yêu cầu admin token hoặc admin user. Query-only node và ingest-only node không đáp ứng vai trò này. <sup>[5]</sup>

### 11.1. Full backup và incremental backup trên upgraded engine

Ví dụ tạo full backup:

```bash
influxdb3 create backup --name base --token "$ADMIN_TOKEN"
influxdb3 status backup --name base --token "$ADMIN_TOKEN"
```

Lệnh trả về khi backup bắt đầu, không có nghĩa backup đã hoàn tất. Chỉ tạo incremental child sau khi parent có status `completed`.

```bash
influxdb3 create backup --name inc-1 \
  --incremental --parent base --token "$ADMIN_TOKEN"

influxdb3 status backup --name inc-1 --token "$ADMIN_TOKEN"

influxdb3 create backup --name inc-2 \
  --incremental --parent inc-1 --token "$ADMIN_TOKEN"
```

Incremental chỉ chứa thay đổi kể từ parent; khi restore một incremental, InfluxDB đi ngược chuỗi parent về full backup để tạo restore hoàn chỉnh. Xóa một incremental với cờ `--incremental` cũng xóa các backup con phụ thuộc nó; kiểm tra dependency chain trước khi dọn retention. <sup>[5]</sup>

### 11.2. Restore là point-in-time rollback

Ví dụ restore từ full hoặc incremental:

```bash
influxdb3 create restore --backup inc-2 --token "$ADMIN_TOKEN"
influxdb3 show restores --token "$ADMIN_TOKEN"
```

Restore chạy bất đồng bộ và chỉ một restore được chạy tại một thời điểm trên toàn cluster. Đây là point-in-time rollback, không phải merge bổ sung: catalog được đưa về checkpoint của backup và WAL được cắt về watermark tương ứng. Các write sau điểm backup có thể bị loại khỏi trạng thái phục hồi. <sup>[5]</sup>

Trước khi chạy restore production, thông báo downtime/ảnh hưởng dữ liệu, xác minh tên backup và thời điểm, chụp thêm trạng thái hiện tại nếu có thể, rồi kiểm tra các consumer downstream. Không coi restore là thao tác “undo” an toàn có thể chạy tùy ý.

### 11.3. Dữ liệu chưa persist và version 3.12.3+

Backup chỉ bao gồm dữ liệu đã persist vào object storage. Write còn ở memory và chưa flush vào WAL sẽ không được đưa vào backup. Hành vi mặc định `no_sync=false` xác nhận write sau khi WAL persistence hoàn tất, giúp giảm khoảng dữ liệu chưa persist trước backup. <sup>[5]</sup>

Ở InfluxDB 3.12.3 trở lên, compactor giữ các file delete trong khi backup chạy để tránh xóa file mà backup vẫn cần sao chép; metric `influxdb3_compactor_backup_deletes_held` có giá trị 1 khi hold đang hoạt động. Dù vậy, cần theo dõi trạng thái backup tới `completed`, kiểm tra lỗi `backup hold lapsed` và giám sát dung lượng/chi phí object store. <sup>[5], [16]</sup>

### 11.4. Phục hồi sang object store mới

Với disaster recovery sang object store khác, quy trình Enterprise yêu cầu sao chép thư mục backup dưới cluster prefix sang object store đích rỗng, giữ nguyên cluster ID và node ID của deployment gốc, sau đó khởi động node theo runbook. Đây là thao tác ở cấp cluster; không tự đổi node ID hoặc cluster ID để “đơn giản hóa” nếu chưa có quy trình migration được hỗ trợ. <sup>[5]</sup>

### 11.5. Bảo vệ quyền backup/restore

- Chỉ compactor node và admin identity được phép tạo/restore backup.
- Credential backup nên có quyền ghi backup prefix riêng; operator restore chỉ được cấp quyền đọc backup và thực hiện restore trong thời gian bảo trì.
- Không để token admin trong script hoặc shell history; dùng secret manager và thu hồi/rotate sau sự cố.
- Theo dõi audit cho create, cancel, delete backup và restore.
- Bảo vệ cluster catalog, Enterprise configuration và license files theo tài liệu phiên bản.

## 12. Enterprise còn chạy Parquet engine: backup thủ công

Cluster Enterprise bắt đầu trên InfluxDB 3.10 hoặc cũ hơn và chưa chạy storage engine upgrade tiếp tục dùng manual object-storage procedure. Không giả định cluster Enterprise nào cũng có built-in backup CLI. Xác minh trạng thái engine trước khi chọn runbook. <sup>[5]</sup>

### 12.1. Các thành phần phải giữ lại

| Phạm vi | Object/đường dẫn | Ý nghĩa |
| --- | --- | --- |
| Cluster | `<cluster_id>/_catalog_checkpoint`, `<cluster_id>/catalog/` | Catalog và metadata của cluster |
| Cluster | `<cluster_id>/enterprise` | Enterprise configuration |
| Cluster | `commercial_license`, `trial_or_home_license` | License file nếu có |
| Mỗi node | `<node_id>/snapshots/`, `dbs/`, `wal/` | Data và WAL theo node |
| Compactor node | `<node_id>/cs`, `cd`, `c` | Compaction summary/detail và generation/Parquet files |

### 12.2. Thứ tự backup và restore

Tài liệu Enterprise cho Parquet engine cũ khuyến nghị:

| Thao tác | Thứ tự |
| --- | --- |
| Backup | 1) Compactor directories (`cs`, `cd`, `c`); 2) `snapshots`, `dbs`, `wal` của tất cả node; 3) cluster catalog và checkpoint; 4) license files |
| Restore | 1) Cluster catalog và checkpoint; 2) license files; 3) `snapshots`, `dbs`, `wal` của tất cả node; 4) compactor directories (`cs`, `cd`, `c`) |

Backup thủ công nên chạy trong downtime hoặc tải thấp để giảm rủi ro copy một tập object không nhất quán. Restore ghi đè trạng thái hiện có; dừng toàn bộ node theo runbook, khôi phục vào bucket/cluster đúng ID, xác minh object count/permission rồi mới khởi động theo thứ tự cluster đã thiết kế. <sup>[5]</sup>

Đối với cluster nhiều node, không chỉ backup node đang nhận query. Phải lập danh sách đầy đủ node ID, compactor node, cluster ID, license và object prefix. Thiếu compactor state hoặc catalog có thể khiến cluster không thể tái dựng đầy đủ metadata/generation.

## 13. Diễn tập restore và quy trình disaster recovery

Backup chỉ được coi là đạt yêu cầu khi có thể khôi phục. Một job báo thành công hoặc một bucket có đủ object chưa chứng minh dữ liệu khôi phục được.

### 13.1. Quy trình diễn tập định kỳ

1. Chọn một backup theo lịch và ghi lại version InfluxDB, edition, storage engine, cluster/node ID, thời điểm backup và RPO dự kiến.
2. Kiểm tra manifest, file count, kích thước, checksum nếu có, trạng thái backup và chain parent nếu là incremental.
3. Tạo môi trường recovery cô lập; dùng object store/bucket mới hoặc volume mới.
4. Cấp credential đọc backup và KMS decrypt bằng danh tính restore riêng; không tái sử dụng credential production rộng quyền.
5. Restore theo đúng công cụ và thứ tự của phiên bản; không trộn CLI 1.x, 2.x và 3.x.
6. Khởi động InfluxDB bằng binary/storage engine tương thích; kiểm tra log, catalog, WAL replay và quyền đọc file.
7. Xác minh database/bucket, table/measurement, schema, retention, time range, điểm đầu/cuối và một số truy vấn nghiệp vụ.
8. Kiểm tra Telegraf/ứng dụng kết nối bằng token/secret được cấp lại; không phụ thuộc credential plaintext tình cờ có trong backup.
9. Đo thời gian từ lúc bắt đầu đến lúc query và write thử thành công; ghi RTO thực tế.
10. Ghi nhận dữ liệu mất so với thời điểm sự cố mô phỏng để xác minh RPO; cập nhật runbook và lịch backup.

### 13.2. Checklist trước khi restore production

- Xác nhận đúng backup name, timestamp, version, edition và storage engine.
- Xác nhận backup đã hoàn tất, incremental parent chain đầy đủ.
- Kiểm tra bucket/volume đích và dung lượng.
- Kiểm tra quyền IAM/KMS và TLS certificate.
- Có snapshot/bản sao trạng thái hiện tại trước thao tác destructive.
- Có kế hoạch dừng node, chuyển traffic và quay lui.
- Xác định người phê duyệt thao tác restore và người xác nhận dữ liệu.
- Kiểm tra dashboard, alert, Telegraf, API và consumer sau restore.

### 13.3. Nâng cấp và tương thích version

Không giả định backup của một major version có thể restore trực tiếp vào major version khác. InfluxDB 1.x portable format có phạm vi tương thích riêng; InfluxDB 2.x có token hashing và CLI version requirement; InfluxDB 3 có catalog/storage-engine format thay đổi theo release. Có hai mốc cần kiểm tra:

- **InfluxDB 3.10:** lần khởi động đầu tiên tự nâng catalog format từ v2 lên v3; binary 3.9.x trở xuống không đọc được catalog mới. Backup đúng catalog path trước nâng cấp là đường rollback về 3.9.x.
- **InfluxDB 3.12:** catalog bổ sung feature-level record mà binary 3.11.x không đọc được sau khi cluster commit feature level mới. Backup toàn bộ catalog snapshot/log theo hướng dẫn 3.12 trước khi nâng cấp; khôi phục catalog đó là điều kiện rollback về 3.11.x.

Với các phiên bản trước 3.10, catalog path có thể khác theo version nguồn; không dùng một đường dẫn chung cho mọi release. <sup>[13], [14], [15], [17]</sup>

Lưu binary/container image hoặc package version đã chạy cùng thời điểm backup, cấu hình object store và migration notes. Khi khôi phục để rollback, dùng quy trình rollback được tài liệu hỗ trợ thay vì chỉ thay binary xuống version cũ.

### 13.4. Khôi phục khi mất object store hoặc credential

Nếu primary bucket bị xóa/compromise, không restore ngược lên bucket đó ngay. Tạo bucket recovery mới, kiểm tra encryption/key policy, IAM và consistency semantics, sau đó phục hồi vào namespace/bucket riêng. Khi đã xác minh dữ liệu, cập nhật cấu hình InfluxDB trỏ tới recovery store và mới chuyển traffic.

Nếu mất access key nhưng bucket còn nguyên, tạo role/credential mới với quyền tối thiểu; không tái sử dụng key nghi bị lộ. Nếu mất KMS key, việc có file backup không đủ để phục hồi; xử lý key recovery là một phần của DR plan.

## 14. Sự cố thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| InfluxDB 3 Core không có lệnh `influxdb3 create backup` | Core dùng manual object-storage procedure | Xác minh edition; dùng quy trình Core snapshots/dbs/WAL/catalog/checkpoint |
| Enterprise backup CLI trả 404 | Cluster còn Parquet engine hoặc chưa upgrade storage engine | Xác minh `--upgrade-pacha-tree`/engine state; dùng manual procedure nếu chưa upgrade |
| Enterprise backup trả 503 | Gọi từ query-only node hoặc không có compactor service | Chạy command trên node có compaction và dùng admin identity |
| Object store trả AccessDenied | IAM role thiếu bucket/object action hoặc KMS key permission | Kiểm tra bucket policy, prefix, role trust và KMS key policy |
| Node báo catalog stale/split-brain sau khi dùng MinIO | Object store không đáp ứng read-after-write/list-after-write/conditional PUT | Xác minh consistency semantics của backend; dùng backend được hỗ trợ |
| Restore Core khởi động nhưng thiếu dữ liệu mới | Snapshot/WAL trong backup không bao phủ write gần nhất | Kiểm tra snapshot watermark và thời điểm WAL; xác định RPO thực tế |
| Restore Core không đọc được Parquet | Bỏ sót snapshots/dbs hoặc sai thứ tự/đường dẫn node prefix | So sánh cấu trúc backup với node ID và restore order chính thức |
| Enterprise restore chạy xong nhưng kết quả khác kỳ vọng | Restore là point-in-time rollback, không phải additive merge | Kiểm tra watermark và thời điểm backup; xác nhận các write sau backup có bị rollback |
| InfluxDB 2 restore báo bucket đã tồn tại | CLI không restore trực tiếp vào bucket hiện hữu | Dùng `--new-bucket` hoặc quy trình xóa bucket đích đã phê duyệt |
| Operator token không hoạt động sau full restore v2.9+ | Backup chứa token hash, không có plaintext operator token | Cung cấp `--operator-token` bằng influx CLI 2.8+ và secret đã lưu trước upgrade |
| InfluxDB 1 restore lỗi version | Source/target vượt phạm vi version tương thích | Dùng version đích được hỗ trợ, kiểm tra portable/legacy format |
| Filesystem đầy do WAL | Dung lượng/retention/IOPS không đủ | Mở rộng volume hoặc xử lý theo runbook; không xóa WAL thủ công |
| Backup object store không đầy đủ | Copy khi dữ liệu đang thay đổi hoặc copy sai thứ tự | Chạy ở maintenance window/storage snapshot; kiểm tra manifest và object list |
| Restore mất quyền đọc file | Ownership/permission khác service account trong container/systemd | Sửa owner/group/mode đúng service identity, không mở permission world-readable |

## 15. Checklist bảo vệ object storage, ổ đĩa và backup

- [ ] Ghi rõ edition, version, storage engine, cluster ID, node ID và object-store type cho từng môi trường.
- [ ] Dùng object store có consistency semantics được InfluxDB 3 yêu cầu; không thay backend chỉ vì tương thích API S3.
- [ ] Tắt public access; giới hạn bucket/container vào private network khi có thể.
- [ ] Dùng IAM role/workload identity và quyền tối thiểu theo bucket/prefix; tránh access key dài hạn.
- [ ] Tách primary bucket và backup bucket; dùng account/project và credential riêng.
- [ ] Bật server-side encryption hoặc customer-managed key theo chính sách; bảo vệ key và giữ key version cho hết thời hạn backup.
- [ ] Bật TLS cho client/server và object-store connection; không tắt certificate verification trong production.
- [ ] Mã hóa volume chứa TSM, WAL, meta, local object store và vùng staging backup.
- [ ] Chạy database bằng service account không đặc quyền; giới hạn quyền đọc data directory và file secret.
- [ ] Không xóa WAL hoặc Parquet bằng thao tác filesystem/object store thủ công.
- [ ] Chọn công cụ backup đúng thế hệ: `influxd backup`, `influx backup`, Core manual procedure hoặc Enterprise upgraded-engine CLI.
- [ ] Ghi RPO/RTO, retention, lịch full/incremental và quy trình giữ parent backup.
- [ ] Bảo vệ backup bằng encryption, versioning/immutability phù hợp và audit thao tác xóa.
- [ ] Kiểm tra backup status, manifest, object count và checksum khi có.
- [ ] Diễn tập restore định kỳ trong môi trường cô lập; đo RTO và xác minh RPO.
- [ ] Bảo vệ operator token, TLS private key, KMS policy, license và cấu hình cần cho restore.
- [ ] Lưu runbook có version, node/cluster IDs, thứ tự backup/restore và người phê duyệt.

### Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/): metastore, data directory và WAL directory.
2. [InfluxDB 1 OSS — File system layout](https://docs.influxdata.com/influxdb/v1/concepts/file-system-layout/): TSM, WAL và metastore trên filesystem.
3. [InfluxDB 3 Core — Install InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/install/): Parquet và các object-store backend.
4. [InfluxDB 3 Core — Object store requirements](https://docs.influxdata.com/influxdb3/core/object-storage/): consistency và conditional PUT.
5. [InfluxDB 3 Enterprise — Back up and restore data](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/): upgraded engine, CLI backup/restore và manual Parquet-engine procedure.
6. [InfluxDB 3 Core — Use Amazon S3 for object storage](https://docs.influxdata.com/influxdb3/core/object-storage/s3/): IAM policy và S3 configuration.
7. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): object-store TLS options.
8. [InfluxDB 3 Core — Back up and restore data](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): manual backup/restore order và recovery expectations.
9. [InfluxDB 1 OSS — Manage InfluxDB security](https://docs.influxdata.com/influxdb/v1/administration/security/): HTTPS, host hardening và disk encryption.
10. [InfluxDB 3 Core — Security](https://docs.influxdata.com/influxdb3/core/admin/security/): systemd sandbox, service account, umask và filesystem layout.
11. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): TLS certificate/key và TLS minimum version.
12. [InfluxDB OSS v2 — Enable TLS encryption](https://docs.influxdata.com/influxdb/v2/admin/security/enable-tls/): HTTPS/TLS cho InfluxDB 2.x và client.
13. [InfluxDB 1 OSS — Back up and restore data](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/): portable/legacy backup, version compatibility và restore.
14. [InfluxDB OSS v2 — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/): `influx backup` và token hashing từ 2.9.0.
15. [InfluxDB OSS v2 — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/): `influx restore`, `--full` và bucket conflict.
16. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/): thay đổi v3.12.3 liên quan backup và compactor.
17. [InfluxDB 3 Core — Upgrade](https://docs.influxdata.com/influxdb3/core/admin/upgrade/): catalog migration và backup trước nâng cấp.

**Ghi nhớ:** Bảo vệ storage cần kết hợp IAM least privilege, encryption ở object store/volume, TLS, permission filesystem và backup độc lập. Chọn đúng quy trình theo generation/edition/storage engine; một bản backup chỉ có giá trị khi restore đã được diễn tập và đạt RPO/RTO đã cam kết.
