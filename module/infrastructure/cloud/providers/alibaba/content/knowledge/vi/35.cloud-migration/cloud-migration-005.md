# Di chuyển file, object và kiểm tra tính toàn vẹn

## 1. Bối cảnh: chuyển dữ liệu nhưng không đánh mất ý nghĩa dữ liệu

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học triển khai và vận hành ứng dụng trên Alibaba Cloud bằng tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu, container và các dịch vụ sự kiện; đồng thời thực hành bảo mật, khả năng mở rộng, giám sát và kiểm soát chi phí. Một bước thường gặp trong quá trình **di chuyển hệ thống lên Alibaba Cloud** là chuyển hàng triệu tệp từ NAS/file server trong trung tâm dữ liệu hoặc object từ S3-compatible storage sang **Object Storage Service (OSS)**.

Hoàn thành lệnh upload chưa đồng nghĩa với hoàn thành migration. Một object có thể đúng tên nhưng thiếu byte, sai `Content-Type`, không còn metadata, bị ghi đè bởi một phiên bản cũ hoặc không thể đọc bởi ứng dụng sau khi thay đổi quyền RAM/KMS. Ứng dụng Spring Boot có thể chuyển sang OSS thành công về mặt kết nối nhưng vẫn trả HTTP 403 khi tải hóa đơn, hoặc trả file PDF có hash sai.

**Mục tiêu của bài:** thiết kế và thực hiện quy trình chuyển file/object có **inventory, bằng chứng tính toàn vẹn, delta synchronization, cutover/rollback và kiểm tra ở tầng ứng dụng**. Đây là bài học về dữ liệu file/object, không phải hướng dẫn chuyển toàn bộ database bằng một lệnh copy object.

Sau khi học, người học có thể:

1. Phân biệt **POSIX file**, **object**, object key, metadata, ACL, version và checksum.
2. Chọn phương pháp phù hợp: **ossutil 2.x**, **Data Online Migration**, **SRR/CRR**, **Lightning Cube**, **Jindo DistCp** hoặc backup/restore chuyên dụng.
3. Lập inventory nguồn và quy tắc mapping đường dẫn → object key, xử lý tên Unicode, file rỗng, đường dẫn sâu và tệp đang được ghi.
4. Di chuyển theo hai pha **bulk copy → incremental/delta**, có chặn ghi hoặc phối hợp ứng dụng tại cutover.
5. Kiểm tra **số lượng, tổng dung lượng, nội dung/CRC-64 hoặc SHA-256 và metadata**; giải thích vì sao **ETag không luôn là MD5**.
6. Kiểm tra RAM, private bucket, HTTPS, SSE-KMS, khóa và quyền đọc/ghi sau migration.
7. Thiết kế một runbook có thể audit với ngưỡng go/no-go, phương án rollback, chi phí và hậu kiểm.

Các account, bucket, key, số liệu và lệnh có tên `example` trong bài là **dữ liệu minh họa**, không phải môi trường thật được phép thay đổi. Không chạy lệnh ghi hoặc xóa lên production trước khi có plan, quyền và phê duyệt.

## 2. Hiểu đúng khác biệt giữa file system và OSS

### 2.1. File server/NAS và object storage không có cùng semantics

Trong file system truyền thống, tệp thường có:

- Đường dẫn thư mục, inode, quyền `uid/gid/mode`, ACL, owner, `mtime`, `ctime`.
- Liên kết mềm (symbolic link), hard link, thao tác rename/move, ghi sửa một phần file.
- Cơ chế lock/mount/atomic rename tùy file system.

Trong **Alibaba Cloud OSS**, object được xác định bởi **bucket + object key** và gồm **nội dung byte + metadata**. OSS dùng namespace key dạng phẳng; dấu `/` trong `reports/2026/summary.pdf` là ký tự của key, không chứng minh tồn tại một thư mục POSIX thực. Object thường được thay thế bằng upload một object mới cùng key thay vì chỉnh sửa ngẫu nhiên byte như file trên ổ đĩa.

| Đặc điểm | File system / NAS | OSS |
| --- | --- | --- |
| Định danh | Path và metadata file system | Bucket + object key, có thể kèm version ID |
| Thư mục | Cấu trúc có ngữ nghĩa file system | Prefix của object key; “folder” thường chỉ là quy ước hiển thị |
| Quyền | UNIX mode, ACL, user/group | RAM policy, bucket policy, ACL, signed URL và quyền KMS theo cấu hình |
| Sửa dữ liệu | Ghi một phần/append tùy filesystem | Thường upload object mới, có API append cho loại object tương ứng |
| Metadata | Owner, POSIX timestamps, xattrs | HTTP headers và user metadata; không tự giữ mọi thuộc tính POSIX |
| Link/lock | Symlink/hard link, file lock | Không tự tương đương với POSIX link/lock |
| Liệt kê | Traversal tree | ListObjects theo prefix, phân trang; có versioning nếu bật |
| Toàn vẹn | Có thể tính hash trực tiếp trên file | CRC-64, Content-MD5/ETag theo thao tác, tải lại/so checksum |

**Quy tắc:** nếu ứng dụng cần **POSIX semantics, file lock hoặc random write**, phải đánh giá NAS hoặc OSS-HDFS và độ tương thích thay vì đơn giản thay đường dẫn local bằng `oss://...`. OSS phù hợp cho dữ liệu object, ảnh/video, bản lưu trữ, hóa đơn, static asset, backup và data lake theo cách truy cập object.

### 2.2. Lập quy tắc ánh xạ key

Một quy ước đơn giản:

~~~text
Nguồn:
  /data/shop/invoices/2026/11/inv-0001.pdf

Root cần di chuyển:
  /data/shop

Đích:
  oss://shop-migration-stage/invoices/2026/11/inv-0001.pdf

Quy tắc:
  objectKey = relativePath(sourceFile, sourceRoot)
  không đưa đường dẫn ổ đĩa tuyệt đối vào key
~~~

Kiểm tra các trường hợp: tên viết hoa/thường, khoảng trắng, ký tự có dấu, tên dài, ký tự `#` và `?`, đường dẫn quá sâu, file zero byte, file trùng khi normalize Unicode, symlink và tệp đặc biệt. **OSS key phân biệt chữ hoa/thường**, encoded UTF-8 và có giới hạn độ dài; đối chiếu quy định hiện hành trước khi chuẩn hóa.

Nếu nhiều nguồn cùng có `images/a.png` nhưng đích gộp vào một bucket, cần namespace như `tenant-a/images/a.png` để tránh **collision**. Không tự động chuẩn hóa tên hoặc thay ký tự mà không lưu mapping có thể đảo ngược.

### 2.3. Metadata cũng là dữ liệu nghiệp vụ

| Thuộc tính | Ví dụ | Nếu mất hoặc thay sai |
| --- | --- | --- |
| `Content-Type` | `application/pdf` | Browser hiển thị/tải file không đúng |
| `Content-Encoding` | `gzip` | Ứng dụng có thể giải mã nội dung sai |
| `Cache-Control` | `private, max-age=3600` | Caching quá lâu hoặc lộ dữ liệu |
| `Content-Disposition` | `attachment; filename="invoice.pdf"` | Tên file hoặc cách download sai |
| Custom metadata | `x-oss-meta-origin-id` | Không khôi phục được provenance/audit |
| Object tags | `data-class=internal` | Lifecycle và quản lý theo tag mất hiệu lực |
| ACL/bucket policy | Private / role theo prefix | 403, hoặc tệ hơn: vô tình public |
| Storage class | Standard / IA / Archive | Thời gian đọc và chi phí restore khác |
| Encryption | SSE-OSS / SSE-KMS | Thiếu quyền KMS, dữ liệu không đọc được |
| Versioning | Current version, version ID | Không phục hồi được phiên bản cũ nếu không di chuyển |

Không có công cụ nào mặc định **giữ toàn bộ metadata từ mọi nguồn**. Data Online Migration chỉ giữ **một phần metadata** theo loại nguồn và giới hạn được công bố. Phải lập **metadata mapping** và kiểm tra bằng HeadObject/API ở đích. LastModified ở đích có thể khác nguồn; nếu cần giữ thời gian gốc, ghi vào user metadata/manifest có kiểm soát thay vì giả định thời gian OSS sẽ bằng `mtime` cũ.

## 3. Khảo sát dữ liệu trước migration

### 3.1. Inventory nguồn cần có gì?

| Thuộc tính | Mục đích |
| --- | --- |
| Source system, account, region/endpoint | Xác định ranh giới bảo mật, chi phí egress và đường mạng |
| Root/path, bucket/prefix, số object | Tạo phạm vi di chuyển rõ ràng |
| Object key hoặc relative path | Kiểm tra key mapping và tránh ghi đè |
| Size theo byte, tổng dung lượng | Lập dự toán thời gian, capacity và phí |
| Modification time, version ID | Phát hiện delta, xung đột, file đang được ghi |
| Checksum có thuật toán | So sánh nội dung nguồn–đích, không nhầm MD5/CRC/SHA-256 |
| Metadata/ACL/encryption | Kiểm tra quyền, browser behavior, yêu cầu KMS |
| Storage class, retention/WORM | Xác định có thể đọc nguồn hay phải restore archive |
| Owner, tenant, mức độ nhạy cảm | Quy định truy cập và mức độ kiểm tra toàn vẹn |
| Tần suất ghi/đọc và thay đổi | Chọn thời điểm snapshot/cutover, khả năng delta |

Manifest nên có **snapshot time** và **migration batch ID**. Một bản kê thu lúc 08:00 không tự động phản ánh những file được tạo mới lúc 09:00; phải có cơ chế ghi nhận và đối soát thay đổi.

### 3.2. Mẫu manifest kiểm tra có thể truy vết

~~~json
{
  "schemaVersion": 1,
  "batchId": "shop-files-wave-01",
  "snapshotAtUtc": "2026-12-01T09:00:00Z",
  "source": {
    "type": "LocalFS",
    "root": "/data/shop"
  },
  "destination": {
    "type": "OSS",
    "region": "ap-southeast-1",
    "bucket": "shop-migration-stage",
    "prefix": ""
  },
  "objects": [
    {
      "sourcePath": "invoices/2026/11/inv-0001.pdf",
      "objectKey": "invoices/2026/11/inv-0001.pdf",
      "sizeBytes": 184532,
      "sha256": "<64 hex chars from source>",
      "contentType": "application/pdf",
      "migrationStatus": "DISCOVERED",
      "verificationStatus": "NOT_CHECKED"
    }
  ]
}
~~~

JSON này là **định dạng quản trị do đội dự án tự định nghĩa**, không phải schema bắt buộc của Alibaba Cloud. Không ghi access keys, token, mật khẩu hoặc dữ liệu cá nhân thô vào manifest/log. Có thể lưu manifest tại vị trí chỉ đọc/immutable và gắn hash của manifest với ticket để chứng minh dữ liệu đã được xét duyệt.

### 3.3. Phân loại theo độ khó

- **Nhiều file nhỏ:** overhead ở việc liệt kê, mở file, request count; tối ưu bằng phân nhóm và concurrency hợp lý.
- **Ít object rất lớn:** multipart, checkpoint, băng thông và thời gian checksum chiếm ưu thế.
- **Tệp đang được ghi:** cần snapshot hoặc phối hợp ứng dụng ngừng ghi; không tin `mtime` tại một thời điểm là đủ.
- **Object nhiều phiên bản:** xác định có di chuyển mọi version hay chỉ bản current; delete marker và retention phải xử lý riêng.
- **Dữ liệu ở Archive/Cold Archive:** cần đánh giá khôi phục/tier và phí trước khi đọc hoặc chuyển.
- **Dữ liệu quan trọng:** yêu cầu so nội dung đầy đủ, không chỉ sample theo tỷ lệ.
- **Dữ liệu thay đổi nhanh:** cần delta sync có kiểm soát và một đoạn freeze/ngắt ghi ngắn khi cutover.

## 4. Chọn công cụ di chuyển phù hợp

Theo tài liệu Alibaba Cloud OSS cập nhật năm 2026, có các nhóm công cụ chính:

| Nguồn → Đích | Công cụ hoặc tính năng | Phù hợp khi | Giới hạn quan trọng |
| --- | --- | --- | --- |
| Local file server → OSS, vừa và nhỏ | **ossutil 2.x `cp`** | Cần script, batch upload và resumable transfer | Cần tự quản lý host, kết nối, retry và kiểm tra toàn vẹn |
| Local file server → OSS, lặp theo lịch | **ossutil `sync`** | Cần đồng bộ lần đầu và nhiều đợt delta | Không real-time; có rủi ro xóa đích khi dùng `--delete` |
| LocalFS/NAS on-prem → OSS, quản lý tập trung | **Data Online Migration** với LocalFS/agent khi phù hợp | Cần task, monitoring, report và giới hạn tốc độ | Phạm vi hỗ trợ, quyền nguồn, băng thông và metadata phụ thuộc source |
| S3/Azure Blob/GCS/COS/S3-compatible → OSS | **Data Online Migration** | Data source được hỗ trợ, muốn migration có quản lý | Egress từ cloud nguồn; overwrite, object version/metadata cần kiểm tra |
| OSS bucket → bucket cùng region | **ossutil cp** (mức nhỏ-vừa), **SRR** (theo nhu cầu) | Copy object, đồng bộ bucket | SRR không phải một transaction đồng bộ và cần kiểm tra phạm vi |
| OSS bucket → bucket khác region | **Cross-Region Replication (CRR)** | Cần replicate object liên vùng bất đồng bộ | Lag, rule replication, version/delete semantics và phí |
| HDFS → OSS/OSS-HDFS | **Jindo DistCp** | Phân tán dữ liệu lớn trong hệ Hadoop | Tương thích định dạng, metadata và commit semantics |
| Khối lượng rất lớn, giới hạn Internet | **Lightning Cube (offline migration)** | TB–PB với physical transfer theo chương trình hỗ trợ | Vận chuyển thiết bị, lead time, bảo mật và phí khác |
| Vài file nhỏ | OSS console / SDK `PutObject` | Thử nghiệm, migration đơn giản | Không phù hợp orchestration quy mô lớn |

**Không nhầm Alibaba Cloud CLI `aliyun` với `ossutil`:** cả hai là công cụ CLI nhưng nhóm operation và cấu hình credential khác nhau. OSS migration thường dùng **ossutil 2.x**, SDK OSS hoặc Data Online Migration; cần kiểm tra đúng phiên bản và help command.

### 4.1. Quy tắc lựa chọn theo rủi ro

1. Nguồn và đích có thể được **quét đầy đủ** không? Có list permission và pagination?
2. Dữ liệu **có thể ngừng ghi** trong một khoảng được duyệt không? Nếu không, delta strategy nào bảo đảm không bỏ sót?
3. Có phải giữ **multiple versions, object metadata, ACL, user metadata hoặc retention** không?
4. Có tuyến **Internet, VPC, Express Connect/VPN** và giới hạn băng thông nào?
5. Cần **report theo từng object** và retry có khả năng resume không?
6. Có yêu cầu mã hóa **in transit/at rest**, cross-region hoặc cross-account không?
7. Thời gian migration và chi phí egress/storage/requests có nằm trong kế hoạch không?

## 5. Kiến trúc migration theo nhiều đợt

### 5.1. Luồng dữ liệu và kiểm chứng

~~~mermaid
flowchart LR
  SRC[("File server / S3 / OSS nguồn")]
  INV["Inventory + manifest<br/>size, key, hash, metadata"]
  MOVE["ossutil hoặc<br/>Data Online Migration"]
  STAGE[("OSS staging bucket/prefix")]
  CHECK["Reconcile: key/count/size<br/>checksum + metadata"]
  APP["Ứng dụng Spring Boot<br/>canary read/write"]
  CUT["Cutover có kiểm soát"]
  AUD["SLS / ActionTrail / migration logs"]
  SRC --> INV
  SRC -->|"bulk + delta"| MOVE
  MOVE --> STAGE
  INV --> CHECK
  STAGE --> CHECK
  CHECK -->|"PASS"| APP
  APP -->|"nghiệm thu"| CUT
  MOVE -.-> AUD
  CHECK -.-> AUD
  CUT -.-> AUD
~~~

Giữ **nguồn nguyên vẹn trong cửa sổ rollback** và dùng **bucket/prefix đích riêng** để không vô tình ghi đè object production hiện tại. Bản thiết kế chỉ chuyển traffic/đường đọc sau khi cả kiểm tra dữ liệu và test ứng dụng đạt yêu cầu.

### 5.2. Các pha triển khai

| Pha | Hoạt động | Cổng kiểm soát |
| --- | --- | --- |
| 0 — Discovery | Inventory source, key/metadata mapping, ước lượng tải | Không có tập dữ liệu “không rõ chủ” |
| 1 — PoC | Chuyển một tập mẫu đại diện, so hash/metadata, test app | Chứng minh công cụ và mapping |
| 2 — Bulk | Chuyển khối lượng lịch sử lớn, throttle theo nguồn | Job/report có thể resume và audit |
| 3 — Delta | Chuyển file/object mới hoặc đổi từ lúc bulk bắt đầu | Tập delta được ghi nhận, không bị race |
| 4 — Freeze/cutover | Ngừng ghi hoặc cơ chế nhất quán khác, chạy final delta, xác minh | Go/no-go và quyền switch |
| 5 — Stabilization | App canary, 403/404/5xx, latency, checksums, backlog | SLI đạt, không mất/sai object |
| 6 — Retire source | Chỉ sau retention/rollback được phê duyệt | Owner xác nhận, backup và audit đầy đủ |

**Cảnh báo:** “Migration task completed” chỉ là trạng thái vận chuyển dữ liệu. Theo [hướng dẫn xác minh Data Online Migration](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/how-to-verify-data-consistency-after-migration), dịch vụ **không tự bảo đảm data consistency**; người dùng phải kiểm tra nguồn–đích và xác nhận riêng.

## 6. Chuẩn bị bảo mật và kết nối

### 6.1. Tách danh tính và quyền

| Principal | Quyền thường cần | Tránh |
| --- | --- | --- |
| Migration source reader | List/Get trên đúng bucket/prefix hoặc đọc thư mục nguồn | Full admin source, quyền xóa nguồn |
| Migration destination writer | Put/List và các API multipart trên prefix đích; metadata/tags khi cần | DeleteBucket, public ACL, ghi ra ngoài prefix |
| Verification reader | List/Head/Get của source và destination | Quyền ghi/xóa hoặc đọc dữ liệu không thuộc batch |
| Application cutover role | Quyền đọc/ghi OSS bucket đích theo nghiệp vụ | Tự thay policy toàn account |
| Auditor | Xem job/report và thay đổi cloud API được hỗ trợ | Đọc secret, sửa log, xóa backup |

Sử dụng **RAM role/STS credential ngắn hạn** khi nguồn chạy trên ECS/ACK hoặc có identity federation được hỗ trợ. Data Online Migration có yêu cầu credential/trust theo source type; khi phải sử dụng AccessKey từ third-party source, lưu trong cơ chế được chấp thuận, đặt scope tối thiểu và lên kế hoạch thu hồi/rotate sau migration. Không dùng root AccessKey.

### 6.2. Bucket đích và KMS

- Tạo bucket ở **region đúng yêu cầu lưu trữ và độ trễ**; kiểm tra endpoint từ môi trường chạy tool.
- Bucket **private**, tránh public-read cho hóa đơn, dữ liệu khách hàng và file nội bộ.
- Cân nhắc **SSE-OSS/SSE-KMS** theo mô hình đe dọa và tuân thủ; role upload/download và role xác minh có quyền KMS phù hợp khi dùng CMK.
- Dùng **HTTPS/TLS**; nếu chạy từ ECS cùng region, xem private endpoint để giảm Internet egress trong phạm vi hỗ trợ.
- Kiểm tra **bucket versioning**, lifecycle, retention/WORM, logging và policies **trước** khi chuyển.
- Với dữ liệu đặc biệt nhạy cảm, cân nhắc mã hóa ở tầng ứng dụng; tuy nhiên cần tính khả năng so byte/hash của ciphertext và plaintext tương ứng.

### 6.3. Kiểm tra đường mạng và tác động

Nguồn NAS/file server có thể phục vụ ứng dụng đang chạy. Quét nhiều triệu file hoặc checksum toàn bộ có thể gây IOPS cao. Tăng concurrency đột ngột cũng chiếm network của service khác.

Trước khi migrate, đo throughput, latency, IOPS, CPU và hiệu năng OSS request. Giới hạn `--job`, `--parallel`, `--maxupspeed` theo help của ossutil, bắt đầu nhỏ rồi tăng sau benchmark. Ở Data Online Migration, dùng rate limit/thời gian thấp điểm nếu nguồn có tải nghiệp vụ quan trọng.

## 7. Ví dụ sử dụng ossutil 2.x: upload file và object

### 7.1. Kiểm tra công cụ và quyền

Giả định **Linux shell Bash**, source directory `/data/shop/exports/`, target `oss://shop-migration-stage/exports/`. Chỉ dùng trên môi trường thử nghiệm được phê duyệt:

~~~bash
# Kiểm tra phiên bản và cú pháp trước.
ossutil version
ossutil cp --help
ossutil sync --help

# Đọc bucket/prefix và xác minh có quyền tương ứng.
ossutil ls oss://shop-migration-stage/
~~~

**Không đưa AccessKey literal vào command hoặc tài liệu**. Cấu hình credential của ossutil bằng phương thức RAM/STS/environment được hỗ trợ theo phiên bản. Quyền nhìn thấy bucket không chứng minh có quyền PutObject hoặc KMS Decrypt trên object.

### 7.2. Thử với một file, rồi một thư mục nhỏ

~~~bash
# Ví dụ upload một file thử nghiệm; thao tác này GHI lên bucket đích.
ossutil cp \
  /data/shop/exports/invoices/inv-0001.pdf \
  oss://shop-migration-stage/exports/invoices/inv-0001.pdf

# Upload một tập nhỏ đã được kiểm tra; -r dùng để xử lý cây thư mục.
ossutil cp \
  /data/shop/exports/sample/ \
  oss://shop-migration-stage/exports/sample/ \
  --recursive --job 3
~~~

**Lưu ý:** cú pháp cụ thể và các tham số chịu ảnh hưởng phiên bản ossutil. `cp` hỗ trợ upload/download/copy, multipart tự động khi file lớn, và resumable transfer với checkpoint. Đọc `ossutil cp --help` của bản được cài; không lấy flag của ossutil 1.x áp lên 2.x.

### 7.3. Bulk upload có checkpoint

~~~bash
# Chỉ chạy trong bài thực hành được cấp quyền.
# Không dùng --delete, không tự đổi ACL thành public-read.
ossutil cp \
  /data/shop/exports/ \
  oss://shop-migration-stage/exports/ \
  --recursive \
  --job 6 \
  --checkpoint-dir /var/tmp/ossutil-migration-checkpoints
~~~

Với file lớn, ossutil chọn **resumable/multipart transfer** theo ngưỡng. Sau sự cố mạng, chạy lại với cùng điều kiện phù hợp để resume; phải bảo vệ checkpoint directory khỏi sửa ngoài ý muốn. Các multipart upload bị bỏ dở có thể còn **incomplete parts tính phí**; đặt lifecycle dọn abandoned multipart sau thời hạn được duyệt, tránh xóa các upload đang chạy.

Không mặc định `cp` tự đối chiếu mọi nội dung cũ ở đích. Nếu object target tồn tại, phải xác nhận chiến lược **overwrite/ignore-existing** và metadata trước khi chạy trên tập dữ liệu thật.

### 7.4. Đồng bộ delta bằng `sync`

~~~bash
# Đồng bộ nguồn local sang đích OSS theo lịch/đợt.
# Phạm vi cần được khóa bằng thư mục nguồn và prefix đích chính xác.
ossutil sync \
  /data/shop/exports/ \
  oss://shop-migration-stage/exports/ \
  --job 4
~~~

Khác với `cp`, `sync` quét cả nguồn và đích trước khi chuyển dữ liệu; theo tài liệu 2026, số file nguồn mặc định giới hạn **2 triệu** và cấu hình cao nhất **5 triệu** cho một lần sync. Nếu vượt quy mô đó, cần chia prefix/batch hoặc chọn công cụ khác. Tùy phương thức so sánh, việc dùng `--update` có thể làm phát sinh nhiều HEAD requests và phí request.

**Không dùng `--delete` trong migration/cutover trừ khi đã có plan riêng kiểm tra toàn bộ chênh lệch và phê duyệt xóa.** Flag này khiến `sync` có thể xóa object ở đích không có trong nguồn; nguy hiểm nếu đích chứa file bổ sung bởi ứng dụng sau bulk copy. Xem [tài liệu ossutil sync local-to-OSS](https://www.alibabacloud.com/help/en/oss/developer-reference/sync-synchronize-local-files-to-oss).

### 7.5. Khi nào `cp` và `sync` khác nhau?

| Tiêu chí | `ossutil cp` | `ossutil sync` |
| --- | --- | --- |
| Mục tiêu | Copy/upload/download tài nguyên xác định | Làm hai tập dữ liệu gần đồng bộ hơn |
| Quét nguồn/đích | Có thể bắt đầu copy khi quét nguồn | Quét cả nguồn và đích trước transfer |
| Quy mô | Không có giới hạn số file kiểu `sync` theo mô tả | Mặc định 2 triệu, tối đa 5 triệu nguồn/lần |
| Multipart/resume | Có với file lớn | Có theo workflow |
| Xóa object đích vắng ở nguồn | Không có `--delete` như `sync` | Có tùy chọn `--delete`, rủi ro cao |
| Delta behavior | Cần chọn điều kiện copy/batch | Hỗ trợ thay đổi theo cơ chế so sánh của lệnh |
| Phù hợp | Bulk và batch rõ ràng | Final delta khi đã kiểm soát source/target |

**Không coi `sync` là cơ chế đồng bộ real-time:** nó chỉ chạy khi được gọi hoặc theo scheduler. Để có real-time/near-real-time cho một ứng dụng đang ghi, phải thiết kế luồng ghi đối tượng hoặc replication tính năng nguồn–đích phù hợp; OSS SRR/CRR là cơ chế **giữa các bucket**, không phải tự theo dõi một thư mục local. Xem [scheduled synchronization với ossutil](https://www.alibabacloud.com/help/en/oss/developer-reference/configure-scheduled-synchronization-tasks).

## 8. Data Online Migration: chuyển từ object storage khác sang OSS

### 8.1. Khi nào nên chọn dịch vụ quản lý?

**Data Online Migration** phù hợp khi cần đồng bộ từ AWS S3, Azure Blob, GCS, Tencent COS, S3-compatible object storage, HTTP/HTTPS hoặc LocalFS qua phương thức được hỗ trợ; có console quản lý **source address, destination address, migration task, progress và report**.

Hệ thống tự quản lý không cần script copy trên từng máy, nhưng phải cấp quyền và chọn overwrite mode đúng. Migrating source cloud qua Internet có thể phát sinh **egress charge tại nhà cung cấp nguồn**.

~~~mermaid
flowchart LR
  SOURCE["S3 / GCS / Azure Blob / COS / LocalFS"]
  ADDRESS["Source address<br/>endpoint, scope, credential"]
  TASK["Data Online Migration<br/>task + speed limit"]
  DEST["Alibaba Cloud OSS<br/>bucket/prefix đích"]
  REPORT["Migration report<br/>success/fail, CRC, metadata"]
  VERIFY["Kiểm chứng độc lập<br/>count, hash, metadata"]
  SOURCE --> ADDRESS --> TASK --> DEST
  TASK --> REPORT --> VERIFY
  DEST --> VERIFY
~~~

### 8.2. Quy trình tạo task có kiểm soát

1. Tạo **source data address**: endpoint, source bucket/prefix, mode truy cập, region và credential **read-only** trong giới hạn cho phép.
2. Tạo **destination data address**: bucket/prefix riêng, RAM role cho PutObject và các quyền cần thiết; cấu hình mã hóa, tag và lifecycle.
3. Tạo migration task: chọn nguồn/đích, cách chọn object, **overwrite policy**, cơ chế xử lý file/version và lịch chạy theo tính năng được hỗ trợ.
4. Đặt **bandwidth throttling** hoặc chạy giờ thấp tải để không ảnh hưởng hệ thống nguồn.
5. Theo dõi task progress, throughput, failures, retry và report. Không suy rằng thanh progress 100% là toàn vẹn đã được chứng minh.
6. Kiểm tra **count/content/metadata** nguồn–đích, xem báo cáo thất bại và chạy retry/remediation khi cần.
7. Sau khi xác nhận, hoàn tất trạng thái **Confirm data integrity and consistency** trong console theo hướng dẫn dịch vụ.

Trong trường hợp S3/object store có versioning, phải chọn rõ **chuyển current objects hay cả versions**; quyền liệt kê version và handling delete markers khác quyền ListObjects thông thường. Không mặc định migration phục hồi lịch sử phiên bản giống nguồn.

### 8.3. Giới hạn quan trọng của dịch vụ

- Công cụ đọc từ nguồn qua API chuẩn; hành vi tùy nhà cung cấp và loại storage.
- Phạm vi metadata được copy là **partial**, không bao gồm mọi custom/ACL/ownership/timestamps theo semantics nguồn.
- Nếu object ở đích trùng key và task bật overwrite, **dữ liệu đích bị ghi đè**; vì vậy cần staging prefix riêng.
- Đọc source và ghi đích đồng thời có thể làm kết quả verification thay đổi; cần source snapshot/freeze/cutover rõ.
- Dịch vụ **không tự cam kết data consistency**; kiểm tra và xác nhận là trách nhiệm của đội migration theo [hướng dẫn chính thức](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/how-to-verify-data-consistency-after-migration).

## 9. OSS → OSS: phân biệt copy, SRR và CRR

### 9.1. Copy cùng region

Với object trong cùng region, `ossutil cp` hỗ trợ copy object sang bucket/path khác trong region theo tài liệu hiện hành. Dùng cho tập vừa và có nhu cầu chạy lại theo batch. Khi lượng dữ liệu lớn hoặc cần tự đồng bộ lâu dài, xem **Same-Region Replication (SRR)**.

### 9.2. Cross-Region Replication

`ossutil cp` theo tài liệu mới **không hỗ trợ OSS → OSS cross-region copy trực tiếp**. Với hai bucket khác region, dùng **CRR** hoặc kiến trúc Data Online Migration/download-upload phù hợp. CRR là **replication bất đồng bộ**, vì vậy:

- Kiểm tra thời gian tạo rule và **phạm vi dữ liệu lịch sử** có được replicate hay cần initial sync riêng.
- Kiểm tra replication lag/failed operations; đừng chỉ so trạng thái có rule.
- Versioning và **deletion propagation** có điều kiện riêng; không bật replicate deletion khi chưa có kế hoạch bảo vệ dữ liệu.
- Metadata, encryption/KMS, ownership và policy của bucket đích cần đánh giá riêng.
- Một rule CRR dùng cho DR/backup **không thay thế** quy trình migration có thời điểm cutover và kiểm chứng.

### 9.3. Bảng quyết định

| Tình huống | Lựa chọn đầu tiên | Bổ sung bắt buộc |
| --- | --- | --- |
| Bucket cùng account/region, vài trăm GB | ossutil cp | Integrity manifest, metadata check |
| Nhiều TB giữa bucket cùng region | SRR hoặc Data Online Migration theo workflow | Backfill lịch sử, lag, status và đối chiếu |
| Bucket khác region | CRR | Replica lag, scope/deletes, cutover |
| External S3 → OSS | Data Online Migration | Source egress, MD5/CRC/metadata mapping |
| Local NAS → OSS, đang ghi liên tục | Bulk + delta + freeze/CDC theo nguồn | Quản lý `mtime`/rename/delete, final reconciliation |

## 10. Kiểm tra tính toàn vẹn: count, content và metadata

Alibaba Cloud Data Online Migration định nghĩa ba chiều validation: **file count, file content và partial file metadata**. Một bài kiểm tra nghiêm túc phải tách ba nhóm và ghi kết quả từng nhóm, không kết luận “khớp” chỉ vì tổng byte tương đương. Xem [quy trình validation của Data Online Migration](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/how-to-verify-data-consistency-after-migration).

### 10.1. Count và manifest reconciliation

Đặt:

~~~text
S = tập object keys thuộc phạm vi snapshot nguồn
D = tập object keys thuộc phạm vi snapshot đích

MissingKeys    = S - D
UnexpectedKeys = D - S
CommonKeys     = S ∩ D
~~~

Chỉ khi nguồn/đích đã được khóa theo một **mốc snapshot tương thích**, mới kỳ vọng tập S và D hoàn toàn bằng nhau. Nếu đích có object canary/cutover ngoài batch, UnexpectedKeys cần được **phân loại**, không xóa tự động.

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| MissingKeys không rỗng | Chưa có object nguồn ở đích | Retry đúng ID/key; kiểm tra filter, quyền và report |
| UnexpectedKeys không rỗng | Có object đích không nằm trong manifest | Phân loại new write/collision/đích có dữ liệu cũ; không xóa vội |
| Key trùng nhưng size khác | Nội dung sai, biến đổi hoặc nguồn đã update | Stop cutover cho đối tượng đó; so version và hash |
| Count bằng nhưng key khác | Tập object vẫn sai dù số lượng bằng | So set keys, không chỉ đếm |
| Count và size bằng nhưng hash khác | Lỗi bytes hoặc khác phiên bản | Tải lại kiểm chứng, retry đúng version |

Mọi API liệt kê OSS có **pagination**. Chỉ lấy một trang `ListObjects` rồi so với toàn bộ nguồn sẽ tạo kết luận sai. Manifest cần chuẩn hóa key encoding và mốc version trước khi so.

### 10.2. ETag, MD5, CRC-64 và SHA-256

| Thuật toán/field | Hỗ trợ và mục đích | Giới hạn |
| --- | --- | --- |
| **ETag** | Dùng nhận diện object theo API, hữu ích phát hiện thay đổi | **Không luôn bằng MD5 bytes toàn object**; multipart/copy có thể tạo ETag theo quy tắc khác |
| **Content-MD5** | Client gửi giá trị MD5 qua Base64 cho PutObject/UploadPart; OSS kiểm tra dữ liệu nhận | Không mặc nhiên là checksum SHA-256 end-to-end; với multipart mỗi part khác whole object |
| **CRC-64/ECMA-182** | OSS cung cấp `x-oss-hash-crc64ecma`; so với CRC-64 tính trên bytes nguồn | Cần đúng cùng biến thể CRC; một số object/part cũ có thể không có giá trị |
| **SHA-256 application checksum** | Hash mạnh, độc lập cloud, phù hợp manifest xác minh end-to-end | OSS không mặc định lưu SHA-256 cho mọi object; phải tính/tải byte và lưu riêng |
| **Size và LastModified** | Bộ lọc nhanh, rẻ hơn đọc toàn bộ payload | Không đủ chứng minh byte-level integrity |

**Quy tắc quan trọng:** so sánh checksum **cùng thuật toán, cùng dữ liệu byte và cùng phiên bản object**. Không so một CRC-64 string với SHA-256, hoặc lấy ETag multipart làm MD5 toàn bộ file. Theo [tài liệu OSS Data Verification](https://www.alibabacloud.com/help/en/oss/user-guide/data-verification/), PutObject thường có ETag bằng MD5 bytes, nhưng các cách tạo object khác có thể không có đặc tính này.

### 10.3. CRC-64 được dùng như thế nào?

Với OSS, CRC-64/ECMA-182 xuất hiện trong header `x-oss-hash-crc64ecma` khi operation/object hỗ trợ. Trong quá trình upload, công cụ/SDK có thể đối chiếu CRC-64 của dữ liệu nhận và phía client; khi kiểm tra sau migration, lấy CRC-64 từ **HeadObject/migration report** và so với giá trị CRC-64 tính từ **bytes nguồn**.

Nếu nguồn là S3 và không cung cấp CRC-64 ECMA tương thích, cần **tải/đọc nguồn để tính** theo cùng thuật toán. Nếu muốn kiểm tra SHA-256 trên toàn bộ dữ liệu, có thể tải đối chiếu hoặc dùng một manifest SHA-256 do ứng dụng tạo trước; một field metadata tự ghi `sha256` chỉ là claim cho đến khi đã xác minh bytes thực.

**Không bật `--disable-crc64` chỉ để tăng tốc mà không có phương án kiểm chứng thay thế.** Khi dùng multipart, kiểm tra checksum từng part và cuối object theo API/SDK hỗ trợ; `Content-MD5` trên CompleteMultipartUpload xác minh **request body của thao tác complete**, không chứng minh toàn bộ dữ liệu object.

### 10.4. SHA-256 end-to-end cho đối tượng quan trọng

Với dữ liệu kinh doanh cần mức chứng minh cao, có thể:

1. Tính **SHA-256 của file nguồn** từ snapshot ổn định, lưu cùng source key/size/version vào manifest.
2. Chuyển data qua ossutil hoặc Data Online Migration.
3. Dùng tool/SDK đọc **đúng object version ở đích**, stream bytes để tính SHA-256.
4. So hai SHA-256 và size, ghi status `VERIFIED` nếu khớp; metadata kiểm tra độc lập.
5. Nếu không khớp: giữ nguồn, chặn cutover cho object, điều tra source drift/overwrite/encoding/client transform và retry.

Đối với object lớn, stream hash từng chunk để tránh nạp cả file vào RAM. Với dữ liệu được mã hóa **application-level** trước khi chuyển, phải xác định đang so **ciphertext bytes** hay **plaintext bytes**; không thể so hai lớp khác nhau trực tiếp.

## 11. Mã thực hành: tạo manifest SHA-256 cho file nguồn

Đây là **mã Python minh họa để học**, không cần chạy trong bước biên soạn. Nó chỉ đọc thư mục nguồn và ghi manifest JSON cục bộ; **không kết nối cloud hoặc xóa gì**. Dùng môi trường có quyền đọc dữ liệu giả lập.

~~~python
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def sha256_stream(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(chunk_size):
            digest.update(block)
    return digest.hexdigest()


def build_manifest(root: Path):
    root = root.resolve(strict=True)
    results = []
    keys_seen = set()

    for path in sorted(root.rglob("*")):
        # Không theo symlink để tránh thoát ngoài root hoặc cycle.
        if path.is_symlink() or not path.is_file():
            continue

        rel = path.relative_to(root).as_posix()
        if rel in keys_seen:
            raise ValueError(f"Object key collision: {rel}")
        keys_seen.add(rel)

        before = path.stat()
        checksum = sha256_stream(path)
        after = path.stat()

        # Fail-closed nếu file đổi trong lúc đọc.
        if (before.st_size != after.st_size
                or before.st_mtime_ns != after.st_mtime_ns):
            raise RuntimeError(f"Source file changed during hashing: {rel}")

        results.append({
            "objectKey": rel,
            "sizeBytes": after.st_size,
            "mtimeNs": after.st_mtime_ns,
            "sha256": checksum,
        })

    return {
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "sourceRoot": str(root),
        "count": len(results),
        "items": results,
    }


if __name__ == "__main__":
    source = Path("/data/shop/exports")
    manifest = build_manifest(source)
    output = Path("./migration-source-manifest.json")
    output.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Manifest entries: {manifest['count']}")
~~~

**Giới hạn:** kiểm tra size/mtime trước–sau **không tuyệt đối chứng minh snapshot nhất quán** nếu một ứng dụng ghi lại nội dung mà giữ timestamp; phải dùng **snapshot filesystem, freeze, quiesce app hoặc version-aware source** khi có ghi đồng thời. Mã cũng chưa xử lý hard link/sparse file, file đặc biệt, POSIX ACL và không nên giữ hàng trăm triệu entries trong RAM: với dữ liệu lớn cần xuất manifest **streaming/paginated** và khóa phiên bản nguồn.

### 11.1. Kiểm tra một object bằng cách tải mẫu

Ví dụ thao tác **đọc** object đã chuyển:

~~~bash
# Chạy trên máy kiểm chứng có quyền OSS GetObject.
ossutil cp \
  oss://shop-migration-stage/exports/invoices/inv-0001.pdf \
  ./verification/inv-0001.pdf

# SHA-256 trên file tải về và bản gốc tại cùng snapshot.
sha256sum ./verification/inv-0001.pdf
sha256sum /data/shop/exports/invoices/inv-0001.pdf
~~~

Chỉ kết luận bytes giống nhau khi SHA-256 khớp; nếu source đã thay đổi kể từ snapshot, so với **bản đã đóng băng** hoặc version nguồn đúng. `sha256sum` là ví dụ trên Linux/macOS; trên Windows dùng lệnh hash tương ứng như `Get-FileHash -Algorithm SHA256`.

### 11.2. Chiến lược mẫu và toàn phần

Trong migration quy mô rất lớn, tải lại toàn bộ object để tính hash có thể tốn thời gian và egress. Có thể chia mức:

| Mức | Đối tượng | Cách xác minh |
| --- | --- | --- |
| **Bắt buộc 100%** | Hóa đơn, hợp đồng, dữ liệu không thể tái tạo, file pháp lý | Per-key existence, size và SHA-256/CRC-64 tương thích, metadata quan trọng |
| **100% inventory + selective content** | Asset có thể tạo lại, log lưu trữ dài | Full key/size/count + hash mẫu stratified |
| **Mẫu phân tầng** | Dữ liệu quá lớn với chi phí verification hạn chế | Theo file size, storage class, prefix, Unicode, multipart, hot/cold |

**Sampling không thay thế kiểm tra đầy đủ** nếu yêu cầu pháp lý/tính đúng đắn đòi hỏi đủ 100%. [Tài liệu Data Online Migration](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/how-to-verify-data-consistency-after-migration) cũng khuyến nghị full validation cho core business data.

## 12. Kiểm tra metadata, phiên bản và quyền sau chuyển

### 12.1. Mẫu metadata comparison

~~~json
{
  "objectKey": "invoices/2026/11/inv-0001.pdf",
  "expected": {
    "contentType": "application/pdf",
    "contentDisposition": "attachment",
    "cacheControl": "private, max-age=3600",
    "dataClass": "internal",
    "access": "private"
  },
  "actual": {
    "contentType": "application/pdf",
    "contentDisposition": "attachment",
    "cacheControl": "private, max-age=3600",
    "dataClass": "internal",
    "access": "private"
  },
  "status": "PASS"
}
~~~

Định dạng chỉ minh họa. Với metadata có khả năng thay đổi hợp lệ khi di chuyển (ví dụ LastModified), so theo **mapping rule** đã duyệt chứ không ép tất cả fields phải bằng nhau. Nếu dùng `Cache-Control` khác cho static assets, cần kiểm tra CDN caching/invalidation.

### 12.2. Kiểm thử phiên bản

Với nguồn bật versioning, quyết định rõ:

- Di chuyển **chỉ phiên bản hiện hành** hay toàn bộ lịch sử?
- Quyền nào cần để list/get **version IDs**?
- Cách xử lý **delete marker**, expired versions và legal hold?
- Có cần khôi phục version cũ khi người dùng phát hiện lỗi sau cutover không?

Không suy rằng object key cùng tên bảo đảm nội dung tương ứng **đúng một thời điểm**. Với object có source version ID, lưu version ID trong manifest và khi tải so dùng version cụ thể. Đồng bộ current-only có thể là lựa chọn đúng cho ứng dụng, nhưng **phải có backup nguồn** nếu lịch sử còn giá trị.

### 12.3. Kiểm tra quyền bằng vai trò thật

Kiểm tra ít nhất:

1. **Uploader role:** ghi được object vào prefix được giao, **không** ghi được ngoài prefix.
2. **Reader role/API:** lấy đúng object, có quyền KMS decrypt khi dùng CMK.
3. **Tenant isolation:** người dùng A không lấy được object thuộc tenant B qua signed URL/API.
4. **Anonymous caller:** không truy cập object private.
5. **Auditor:** đọc report và log không đồng nghĩa đọc plaintext tài liệu.

Kiểm thử security trong staging/canary theo quyền được cấp; không cố khai thác production. Nếu có lỗi 403 từ ứng dụng, kiểm tra RAM, bucket policy, signed URL expiry, CORS, endpoint/region và KMS trước khi nới quyền thành `oss:*` trên mọi bucket.

## 13. Delta migration và cutover không mất thay đổi

### 13.1. Vì sao bulk copy chưa đủ?

Giả sử bulk copy bắt đầu 00:00 và kết thúc 05:00, trong thời gian đó khách hàng tải lên 1.000 hóa đơn mới và sửa 50 ảnh. Nếu chỉ chuyển tập nguồn lúc 00:00, **đích thiếu 1.050 thay đổi**. Nếu chạy `sync` khi ứng dụng vẫn ghi liên tục, một object có thể thay đổi giữa lúc list và lúc transfer.

Các lựa chọn:

| Chiến lược | Khi dùng | Rủi ro/cách kiểm soát |
| --- | --- | --- |
| **Write freeze ngắn** | Có thể ngừng upload tạm lúc cutover | Dễ xác nhận snapshot cuối, cần truyền thông downtime |
| **Dual-write qua ứng dụng** | Có thể ghi đồng thời hai nơi có journal | Phải xử lý partial failure, idempotency, replay, conflict |
| **Event-based replication** | Nguồn phát event đáng tin cậy và có recovery scan | Event trễ/duplicate/out-of-order, cần reconciliation định kỳ |
| **Incremental batch sync** | Tốc độ ghi không lớn, lịch rõ | Không real-time; cần final freeze/delta và kiểm chứng |
| **Bucket SRR/CRR** | OSS → OSS trong scope được hỗ trợ | Bất đồng bộ, kiểm tra lag/version/delete semantics |

**Dual-write không tự giải quyết consistency**: nếu ghi thành công ở nguồn nhưng thất bại ở đích, ứng dụng cần durable outbox/queue và quá trình reconcile theo object ID/version. Nếu không có cơ chế này, **đóng băng ghi ngắn + final delta** thường dễ kiểm chứng hơn.

### 13.2. Timeline cutover ví dụ

| Mốc (giả định) | Hoạt động | Go/no-go |
| --- | --- | --- |
| T−7 ngày | PoC, key mapping, mạng/IAM/KMS, initial manifest | Ít nhất một round-trip file thành công |
| T−3 ngày | Bulk transfer, xử lý failed objects, đo throughput | Báo cáo đã ổn định và có source checkpoint |
| T−1 ngày | Incremental sync và 100% inventory reconcile | Không có missing critical files |
| T−30 phút | Snapshot/freeze nguồn hoặc ngừng ghi theo plan | Owner xác nhận trạng thái ghi |
| T | Final delta + checksum/metadata check | 0 mismatch ở dữ liệu bắt buộc |
| T+ | Chuyển cấu hình ứng dụng/canary sang OSS | HTTP 403/404/5xx và business SLI đạt |
| T+24 giờ | So log truy cập, audit, chi phí và residual differences | Quyết định giữ nguồn/rollback hay tiếp tục |

Đây là lịch **minh họa**; cần gắn giờ địa phương, UTC, người chạy và thời điểm rollback an toàn trong change ticket thực tế.

### 13.3. Chuyển cấu hình Spring Boot

Trước cutover, ứng dụng đọc file qua local/NFS; sau cutover, dùng OSS SDK phù hợp, object key lấy từ mapping/business ID. Đường chuyển đổi nên có feature flag:

~~~yaml
# Ví dụ cấu hình khái niệm; không chứa secret.
storage:
  mode: oss
  bucket: shop-migration-stage
  region: ap-southeast-1
  prefix: exports/
  enableFallbackReadToSource: false
  verifyObjectMetadata: true
~~~

Cần kiểm tra nghiệp vụ:

- API upload trả object key/version nhất quán, không ghi thành công giả.
- API download dùng đúng `Content-Type`, `Content-Disposition` và quyền tenant.
- Request range hoặc streaming cho file lớn hoạt động nếu ứng dụng hỗ trợ.
- CORS, signed URL expiry, CDN cache và custom domain được cấu hình đúng.
- Khi object không tồn tại ở đích, log có trace ID để xác định cần retry hay fallback có kiểm soát.

**Không bật fallback đọc nguồn vô thời hạn:** fallback che giấu object thiếu ở đích, khiến migration mãi không hoàn thành. Nếu có fallback, đo tỷ lệ sử dụng, giới hạn TTL và báo động bất thường.

### 13.4. Rollback

Rollback an toàn yêu cầu nguồn vẫn là bản sao có thể phục hồi và không xuất hiện **new writes** chỉ ở đích mà không được ghi ngược. Khi ứng dụng đã bắt đầu ghi OSS đích, rollback không thể chỉ đổi một flag về source; phải:

1. Kiểm kê mọi object tạo/sửa/xóa sau cutover.
2. Quyết định cách replay/merge về nguồn hoặc lưu đích làm nguồn authoritative mới.
3. Xác minh dữ liệu và security ở nguồn rollback.
4. Thay lại cấu hình và thử các luồng nghiệp vụ.
5. Giữ log và snapshot của hai nơi trong thời gian điều tra.

Điểm rollback và ngưỡng **quá giờ rollback** phải được duyệt trước cutover, tránh quyết định vội sau sự cố.

## 14. Tối ưu hiệu năng và chi phí

### 14.1. Ước lượng thời gian truyền

~~~text
Thời gian lý tưởng (giây)
  = tổng số byte cần truyền × 8 / thông lượng thực tế (bit/giây)

Thời gian thực tế
  = thời gian truyền + request overhead + retry + source scanning
    + throttling + checksum verification + delta/cutover
~~~

Ví dụ **1 TiB** với thông lượng hữu dụng **100 Mbit/s** cần khoảng **24,4 giờ lý tưởng** cho một lượt truyền. Nếu băng thông bị chia sẻ, hàng triệu file nhỏ hoặc cần đọc lại 100% dữ liệu để xác minh, tổng thời gian có thể lớn hơn nhiều. Dùng **benchmark 10–100 GiB đại diện** để xác định throughput thực tế, không tin tốc độ lý thuyết của đường truyền.

### 14.2. Phân loại chi phí

| Thành phần | Có thể phát sinh |
| --- | --- |
| Cloud nguồn | Data egress, GET/LIST requests, retrieval Archive, API charges |
| Mạng | Express Connect/VPN, băng thông Internet, transfer acceleration theo cấu hình |
| OSS đích | Storage theo class, PUT/LIST/HEAD/GET, multipart parts bỏ dở, replication |
| Verification | GET data để hash, HEAD per-object, scan/list; data egress nếu tải qua Internet |
| KMS | Encryption/decryption requests và key instance theo loại |
| Công cụ/agent | Compute/VM chạy ossutil, ổ tạm, Data Online Migration hoặc thiết bị offline |
| Cutover | Chạy song song hai nơi, CDN revalidation, cleanup/retention nguồn |

**Đừng tối ưu chi phí verification bằng cách bỏ hoàn toàn kiểm tra toàn vẹn.** Thay vào đó, chọn mức full/sampled theo độ quan trọng dữ liệu, dùng private network khi phù hợp và tối ưu scan/checksum bằng manifest.

### 14.3. Những điểm làm chậm migration

- Số lượng file rất lớn, mỗi file chỉ vài KiB → nhiều requests và filesystem traversal.
- Quá nhiều job/parallel → CPU/memory/context-switch, quota, throttling/EOF.
- Nguồn NAS đang phục vụ workload production → IOPS đọc backup tranh chấp.
- Đọc Archive/ColdArchive chưa restore → không thể truy cập ngay.
- Lỗi credential/role, signed URL hết hạn, KMS permission.
- Tệp thay đổi trong lúc upload → phải retry và đối chiếu lại version.
- Dùng `--update` với hàng triệu key → rất nhiều HEAD requests.
- Tái lập multipart từ đầu do checkpoint bị xóa/mất quyền.

## 15. Giám sát, báo cáo và lỗi thường gặp

### 15.1. Chỉ số phải lưu theo batch

| Chỉ số | Ý nghĩa |
| --- | --- |
| `source_count` / `destination_count` | Số object thuộc snapshot nguồn/đích |
| `missing_keys` / `unexpected_keys` | Chênh lệch namespace |
| `bytes_transferred` / `bytes_verified` | Dung lượng chuyển và xác minh |
| `checksum_mismatches` | Sai bytes đối với các object đã kiểm tra |
| `metadata_mismatches` | Sai Content-Type, tags, ACL… theo mapping |
| `retry_count` / `failed_objects` | Độ tin cậy của transfer và remediation |
| `migration_throughput_mbps` | Tốc độ thực theo thời gian |
| `delta_lag_seconds` | Độ trễ cập nhật thay đổi nguồn sang đích |
| `app_oss_403_404_5xx` | Tác động ứng dụng sau cutover |
| `verification_coverage` | Tỷ lệ object/byte đã kiểm hash đầy đủ |

Đây là **tên metric do nhóm migration đề xuất**, không phải tất cả đều tồn tại sẵn trong console. Data Online Migration report, ossutil logs/checkpoint, OSS access logs/SLS, ARMS và ActionTrail cung cấp các phần bằng chứng khác nhau. Không ghi plaintext file, AccessKey hoặc token vào log.

### 15.2. Bảng chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Hành động |
| --- | --- | --- |
| Count nguồn và đích không khớp | Bỏ trang listing, exclude/filter sai, source đang ghi | List đủ trang, chuẩn hóa snapshot/version, kiểm tra missing set |
| Same ETag nhưng hash không so được | ETag không phải MD5 chuẩn với multipart | Tính SHA-256/CRC-64 trên cùng bytes |
| Size giống nhưng SHA-256 sai | Nội dung bị đổi, object ghi đè, mapping nhầm | Dừng cutover, kiểm tra version/timestamp, retry |
| 403 khi tải object | RAM/bucket policy, signed URL, KMS, endpoint | Test với role thực, trace request ID |
| PDF/ảnh tải về nhưng mở không đúng | Content-Type/Encoding/Disposition sai | HeadObject, so metadata mapping |
| Object key bị đổi ký tự | Unicode normalization, URL encoding, relative path mapping | So manifest encoded/raw key, kiểm tra đặc biệt |
| Upload chậm hoặc nhiều 429/5xx | Concurrency quá lớn, source IO hoặc OSS throttling | Giảm jobs, retry backoff, đo throughput |
| Multipart parts phát sinh phí | Upload bị bỏ dở, checkpoint không resume | Điều tra ListMultipartUploads, lifecycle dọn part theo plan |
| Delta vẫn thiếu khi cutover | Source đang ghi đồng thời, sync không real-time | Freeze, final delta, reconcile snapshot |
| Dữ liệu Archive chưa đọc được | Chưa restore/rehydrate | Lập lịch, ước phí, kiểm tra trạng thái |
| SSR/CRR lag | Replication bất đồng bộ, rule/scope/permission | Theo dõi lag, retry, verify ở đích |
| Task “Completed” nhưng mismatch | Tool không thay người dùng xác minh | So report count/CRC/metadata, chạy remediation |

### 15.3. Trạng thái đối với từng object

~~~text
DISCOVERED
   |
   v
QUEUED --> TRANSFERRING --> TRANSFERRED
                             |
                             v
                        VERIFYING
                       /         \
                     PASS        FAIL
                      |            |
                      v            v
                  VERIFIED      RETRY/REVIEW
                      |
                      v
                   CUTOVER_READY
~~~

Không chuyển batch sang `CUTOVER_READY` khi còn **unresolved mismatch** ở đối tượng bắt buộc. Nếu được phép chấp nhận sai lệch ở dữ liệu ít quan trọng, ghi chính xác **danh sách ngoại lệ, tác động và người phê duyệt**.

## 16. Bài thực hành: chuyển hóa đơn và ảnh từ file server sang OSS

**Tình huống giả định:** ứng dụng Spring Boot lưu hóa đơn PDF và ảnh sản phẩm ở file server tại văn phòng. Dữ liệu gồm **250.000 file** (~2 TiB), có nhiều tệp rỗng, tên có dấu và ảnh lớn; người dùng tiếp tục upload hàng ngày. Mục tiêu là chuyển sang OSS `ap-southeast-1`, bucket private dùng RAM role và có yêu cầu giữ metadata HTTP, hash hóa đơn 100%, hạn chế downtime.

### Nhiệm vụ 1 — Thiết kế source inventory

Lập bảng:

| Thuộc tính | Cần ghi |
| --- | --- |
| Path/source file ID | Đường dẫn gốc và ID nghiệp vụ |
| Proposed object key | Mapping tránh trùng key, Unicode và prefix |
| Size, source version/mtime | Phân biệt file thay đổi và file ổn định |
| SHA-256, loại file | Kiểm chứng bytes |
| Content-Type, Cache-Control | Metadata mapping |
| Business class và owner | Quy tắc full/sampled validation |
| Status | DISCOVERED/TRANSFERRED/VERIFIED/FAILED |

Phân tích những trường hợp symlink, hard link, hidden files, zero byte, file đang mở và tệp vượt ngưỡng multipart.

### Nhiệm vụ 2 — Chọn phương pháp và giải thích

So sánh **ossutil cp + sync** với **Data Online Migration LocalFS/agent**. Chọn theo network topology, số lượng file, thời gian downtime, metadata và nhu cầu report. Nêu lý do không dùng `sync --delete`.

### Nhiệm vụ 3 — Viết kế hoạch bulk/delta

1. Thử 100–1.000 file đại diện và đo tốc độ hash/upload.
2. Tạo bucket private và role hạn chế prefix.
3. Bulk upload bằng công cụ được duyệt.
4. Lưu failures, checkpoint và object list.
5. Chạy delta sync theo lịch và **final delta khi đã ngừng ghi**.
6. Kiểm tra count, bytes, SHA-256 hóa đơn và metadata.
7. Canary API download/upload sau khi đổi cấu hình.

### Nhiệm vụ 4 — Xây dựng bộ test toàn vẹn

| Test | Kỳ vọng |
| --- | --- |
| So key-set đầy đủ | Không thiếu hóa đơn bắt buộc |
| Zero-byte file | Vẫn tồn tại object đúng key/size |
| Unicode name và special chars | Không đổi key ngoài mapping |
| Large multipart file | SHA-256 toàn file khớp; không so ETag với MD5 tùy tiện |
| Content-Type và Content-Disposition | PDF mở/tải đúng |
| Private bucket và tenant isolation | Không truy cập chéo tenant, ẩn danh bị từ chối |
| Final delta | File tạo ngay trước freeze có mặt và đúng version |
| KMS/role | Đọc/ghi đúng role, không nới quyền quá rộng |
| App-level test | API trả đúng byte cho hóa đơn và trạng thái nghiệp vụ |

### Nhiệm vụ 5 — Go/no-go và rollback

Định nghĩa ngưỡng: 0 mismatch cho hóa đơn; tất cả required object keys tồn tại; key metadata quan trọng đạt; log HTTP 403/404/5xx của canary trong ngưỡng; có nguồn dữ liệu rollback. Đưa ra **quy trình bù lại writes sau cutover** nếu cần đổi về file server.

### Nhiệm vụ 6 — Hậu kiểm và báo cáo

Ghi bảng tổng:

| Metric | Kết quả minh họa cần điền |
| --- | --- |
| Source total objects / bytes | Giá trị inventory đã đóng băng |
| Transferred objects / bytes | Giá trị từ tool/report |
| Verified keys / bytes | Phần đã full-check và sampled-check |
| Failed/mismatch/exception | Danh sách ID và owner |
| Delta lag tại cutover | Độ trễ thực |
| Metadata failures | Nội dung, phạm vi và remediate |
| Business SLI | Tải/upload hóa đơn, 403/404/5xx |
| Cost | Egress, storage, request, KMS, overlap |
| Status | PASS/NO-GO và phê duyệt |

**Sản phẩm cần nộp**: `migration-plan.md`, `source-manifest.json`, `key-mapping.md`, `integrity-report.md`, `cutover-runbook.md` và `post-migration-audit.md`. Đây là **artifact minh họa trong bài thực hành**, không phải chỉ thị tạo thêm file trong module khi biên soạn bài này.

## 17. Các sai lầm cần tránh

1. **Xóa nguồn ngay khi job chuyển file báo Completed:** phải có verification và cửa sổ rollback trước. Xem [quy trình migration và hậu kiểm](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/what-to-do-next).
2. **Chỉ so tổng số file:** số lượng bằng nhau nhưng key có thể khác nhau.
3. **Chỉ so size:** hai file cùng size có thể có nội dung khác.
4. **So ETag multipart với MD5 cả file:** không phải cơ chế nhất quán. Xem [quy tắc ETag/MD5/CRC-64](https://www.alibabacloud.com/help/en/oss/user-guide/data-verification/).
5. **Bỏ qua metadata:** sai `Content-Type`, ACL, Cache-Control, storage class hoặc KMS làm ứng dụng hỏng.
6. **Dùng `--delete` không có review:** xóa nhầm object có ở đích nhưng không có ở nguồn.
7. **Không xử lý file đang ghi:** snapshot/mtime không ổn định dẫn tới file bị thiếu hoặc sai version.
8. **Không phân trang inventory:** chỉ chuyển tập dữ liệu đầu tiên trong quá trình list.
9. **Tin sync chạy một lần là real-time:** thay đổi sau lần sync không tự đến đích.
10. **Dùng một nguồn quyền admin cho migration:** tăng phạm vi ảnh hưởng khi credential bị lộ.
11. **Tăng concurrency tối đa từ đầu:** có thể làm nghẽn NAS/network và gây throttling.
12. **Coi SRR/CRR là transaction đồng bộ:** replication cần theo dõi lag và mismatch.
13. **Không có runbook khi bắt đầu ghi ở đích:** rollback không còn đơn giản là đổi URL nguồn.
14. **Bỏ qua chi phí verification:** tải lại để hash có thể tạo egress/GET lớn nhưng là bước cần dự toán.
15. **Tin rằng OSS tương đương file system POSIX:** làm hỏng ứng dụng cần file lock/rename/permission cũ.
16. **Quên versioning, retention và Archive:** file lịch sử hoặc tệp lạnh có thể chưa chuyển được.

## 18. Câu hỏi tự kiểm tra

1. Vì sao OSS object key `a/b/c.pdf` không chứng minh tồn tại thư mục POSIX `a/b`?
2. Với file server chứa symlink và hard link, cần làm gì trước khi chuyển thành OSS object?
3. Một migration task thành công có đủ căn cứ kết luận dữ liệu toàn vẹn không? Ba chiều kiểm chứng là gì?
4. Vì sao ETag của object multipart không thể mặc định dùng làm SHA-256/MD5 cả file?
5. Nêu vai trò của `Content-MD5` và `x-oss-hash-crc64ecma`, điểm khác nhau của hai cơ chế.
6. Nếu source đang tạo file mới khi `sync` chạy, tại sao cần final delta và write freeze/cơ chế replay?
7. Mô tả cách đối chiếu hai tập object keys bằng `S−D` và `D−S`.
8. Một bucket có cả object hiện tại và nhiều version cũ. Bạn sẽ quyết định phạm vi migration thế nào?
9. Nếu OSS đích private nhưng API tải hóa đơn bị 403, cần kiểm tra những quyền và cấu hình nào?
10. Trong trường hợp chuyển S3 ở cloud khác sang OSS, chi phí nào phát sinh từ nhà cung cấp nguồn?
11. Khi nào nên dùng Lightning Cube thay cho Internet upload?
12. Vì sao bật cross-region replication nhưng không theo dõi lag chưa đủ cho cutover?
13. Nếu 5 phút sau cutover có object mới chỉ ở OSS đích, rollback về file server cần bước gì?
14. Với dữ liệu pháp lý bắt buộc toàn vẹn, sampling có đủ không? Vì sao?

## 19. Tài liệu Alibaba Cloud tham khảo

Tài liệu chính thức để kiểm tra cú pháp và giới hạn theo phiên bản OSS/region/source type:

1. [OSS — Data migration overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-migration-overview) — lựa chọn phương pháp, SRR/CRR, Lightning Cube, Jindo DistCp.
2. [Data Online Migration — Product overview](https://www.alibabacloud.com/help/en/data-online-migration/product-overview/what-is-data-online-migration) — managed migration, agent mode và nguồn được hỗ trợ.
3. [Data Online Migration — Background information](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/background-information-for-migration-to-oss) — giới hạn nguồn và đích.
4. [Data Online Migration — Prepare a migration](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/preparations-for-migration-to-oss) — source/destination credentials.
5. [Data Online Migration — Implementation](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/migrate-data-to-oss) — overwrite, scope và throttling.
6. [Data Online Migration — Validate consistency](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/how-to-verify-data-consistency-after-migration) — count/content/metadata; yêu cầu kiểm chứng độc lập.
7. [Data Online Migration — Migration reports](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/what-to-do-next) — failure report, checksum và các trường đã di chuyển.
8. [OSS — Data verification: ETag, MD5, CRC-64](https://www.alibabacloud.com/help/en/oss/user-guide/data-verification/) — đặc điểm từng checksum.
9. [OSS — CRC-64 ECMA verification](https://www.alibabacloud.com/help/en/oss/user-guide/check-data-transmission-integrity-by-using-crc-64) — cách lấy và so CRC-64.
10. [OSS — ossutil cp](https://www.alibabacloud.com/help/en/oss/developer-reference/cp/) — upload, download, same-region copy, multipart/resume.
11. [OSS — ossutil sync local to OSS](https://www.alibabacloud.com/help/en/oss/developer-reference/sync-synchronize-local-files-to-oss) — số file tối đa, các flag và cảnh báo `--delete`.
12. [OSS — Scheduled sync using ossutil](https://www.alibabacloud.com/help/en/oss/developer-reference/configure-scheduled-synchronization-tasks) — không real-time với source local.
13. [OSS — Manage object metadata](https://www.alibabacloud.com/help/en/oss/user-guide/manage-object-metadata-10) — Content-Type, Encoding, Cache và user metadata.
14. [OSS — Product concepts](https://www.alibabacloud.com/help/en/oss/user-guide/what-is-oss) — bucket, key, prefix, object model.
15. [OSS — Object key constraints](https://www.alibabacloud.com/help/en/oss/terms-2) — case sensitivity, UTF-8 và chiều dài tên.
16. [Data Online Migration — Migrate Amazon S3 to OSS](https://www.alibabacloud.com/help/en/data-online-migration/background-information-for-migration-from-amazon-s3-to-oss) — Internet egress và migration report.

**Kết quả mong đợi:** một lần chuyển file/object chỉ được coi là hoàn thành khi có thể chứng minh **đúng tập object → đúng bytes/version → đúng metadata và quyền → ứng dụng đọc/ghi đúng → final delta không thiếu thay đổi → có đường rollback và bằng chứng audit**. Công cụ vận chuyển dữ liệu là phương tiện; **quy trình đối soát và cutover có kiểm soát** mới bảo vệ tính toàn vẹn và sự liên tục của hệ thống.
