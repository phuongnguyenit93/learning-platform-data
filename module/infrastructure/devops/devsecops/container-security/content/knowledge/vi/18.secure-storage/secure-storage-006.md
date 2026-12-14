# Mã hóa dữ liệu lưu trữ và quản lý khóa

> **Chương:** Lưu trữ an toàn  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Phạm vi:** Container image, Docker writable layer, bind mounts/named volumes, Kubernetes PersistentVolume/PersistentVolumeClaim/CSI, Kubernetes Secrets/etcd, cloud/on-prem storage, object store, backup/snapshot, KMS/HSM và vòng đời khóa mã hóa.  
> **Nguyên tắc học tập:** Dùng dữ liệu giả định và môi trường lab được cấp; không format/xóa thiết bị thật, không in khóa, không sửa cấu hình KMS/etcd production khi thực hành.

Mã hóa dữ liệu lưu trữ (*encryption at rest*) bảo vệ bản sao dữ liệu khi nó nằm trên phương tiện lưu trữ, bản snapshot, backup hoặc hệ thống lưu trữ được kiểm soát bởi một bên khác. Tuy nhiên, một container đang chạy thường đọc/ghi **dữ liệu đã được giải mã** qua filesystem hoặc API. Vì vậy, chỉ bật cờ “encrypted” cho volume là chưa đủ: cần biết **ai kiểm soát khóa**, khóa được cấp cho workload như thế nào, dữ liệu nào nằm ngoài phạm vi mã hóa và điều gì xảy ra khi credentials hoặc node bị chiếm quyền.

Bài học này gắn bảo mật lưu trữ vào toàn bộ DevSecOps: thiết kế image không để lộ bí mật; giới hạn quyền Linux và đường mount; lựa chọn Docker volume hoặc Kubernetes CSI storage an toàn; tổ chức khóa qua KMS/HSM; xác minh mã hóa trong CI/CD và môi trường triển khai; giám sát, xoay vòng và ứng phó sự cố.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt dữ liệu **at rest**, **in transit** và **in use**, đồng thời xác định đối thủ mà từng lớp mã hóa bảo vệ được hoặc không bảo vệ được.
2. So sánh mã hóa cấp ổ/khối (LUKS/dm-crypt, cloud block-volume encryption), cấp filesystem, TDE database, cấp ứng dụng/trường dữ liệu và object-store encryption.
3. Kiểm kê đầy đủ các vị trí lưu dữ liệu của Docker/Kubernetes: image layers, container writable layer, named/bind volumes, node ephemeral storage, logs, image/build cache, PVC, snapshots, backup và registry.
4. Thiết kế Docker Compose dùng **mount của host đã được mã hóa và mở khóa bởi operator**, rootfs chỉ đọc, writable paths tối thiểu, quyền non-root và tmpfs phù hợp.
5. Hiểu rằng Kubernetes PVC/StorageClass/CSI **không tự bảo đảm mã hóa**; cần xác minh bằng chứng cấu hình và trạng thái backend, driver, key policy, snapshot và node.
6. Phân biệt Kubernetes Secret dạng Base64 với **Encryption at Rest** của API server/etcd, Secret manager và mã hóa volume.
7. Giải thích khóa mã hóa dữ liệu (**DEK**), khóa bao bọc (**KEK**), envelope encryption, KMS/HSM, key identifiers, AAD, nonce, key version và identity-based access.
8. Thiết kế key lifecycle: tạo, lưu, dùng, phân quyền, backup/recovery, rotate/rewrap/re-encrypt, revoke/disable, hủy khóa và audit.
9. Thực hiện kiểm tra **không phá hủy** trên Docker/Kubernetes trong môi trường được cấp và phân biệt evidence “đã bật encryption” với evidence “đã kiểm tra khả năng khôi phục”.
10. Soạn runbook khi lộ khóa, mất KMS, mất volume hoặc snapshot bị sao chép; xác định giới hạn của crypto-erasure và rollback.
11. Xây security gates, checklist vận hành, bài tập threat modeling và kế hoạch disaster recovery dựa trên RPO/RTO và khả năng truy cập khóa.

## 1. Mã hóa ở trạng thái nào? Bắt đầu từ threat model

### 1.1. Ba trạng thái của dữ liệu

| Trạng thái | Ví dụ trong container | Control tiêu biểu | Giới hạn thường gặp |
|---|---|---|---|
| **At rest** | Blocks của database PVC, volume trên host, snapshot, backup, log files | LUKS/dm-crypt, storage encryption, TDE, application encryption | Workload hợp lệ vẫn có thể đọc plaintext sau khi mở khóa |
| **In transit** | API ↔ DB, app ↔ object storage, node ↔ remote storage | TLS/mTLS, network encryption, authenticated protocols | Không bảo vệ file plaintext đã lưu |
| **In use** | Bộ nhớ process, page cache, dữ liệu đang được query | Least privilege, memory isolation, confidential computing tùy môi trường, app security | Disk encryption không làm RAM thành ciphertext |

**Mã hóa ổ đĩa không thay thế TLS**, và TLS không thay mã hóa backup. Một dịch vụ có thể dùng TLS khi gửi dữ liệu lên object store nhưng lưu plaintext trên một ổ không mã hóa, hoặc mã hóa PVC nhưng gửi credential qua HTTP nội bộ.

### 1.2. Đối thủ nào nằm trong phạm vi kiểm soát?

| Tình huống đe dọa | Mã hóa at-rest có thể giúp? | Điều kiện/giới hạn |
|---|---|---|
| Mất/đánh cắp ổ đĩa đã tắt, volume chưa unlock | **Có**, nếu thuật toán, key protection và coverage đúng | Khóa không nằm cùng ổ theo cách attacker truy cập được |
| Snapshot/copy raw block bị lộ | **Có thể**, nếu snapshot chứa ciphertext và khóa được giữ riêng | Tùy backend/snapshot format; xác minh provider |
| Media được tái sử dụng hoặc trả lại | **Có thể** | Key lifecycle, secure erase/crypto erase và dữ liệu còn bản sao |
| Kẻ xấu đọc một backup chưa có quyền key | **Có** | Backup được mã hóa riêng; không lưu plaintext/key cạnh nhau |
| Container bị RCE, app đang mount volume đã unlock | **Không đủ** | Process có quyền filesystem/API thường đọc được plaintext |
| Docker daemon/root host bị compromise | **Không đủ** | Host có thể đọc mount đã mở khóa, process memory hoặc lấy key qua runtime |
| App DB account bị đánh cắp | **Không đủ** | Account hợp lệ có thể query plaintext qua DB/TDE |
| KMS principal có decrypt permission bị lạm dụng | **Không đủ** | IAM/KMS audit, context constraints, rate limits, separation of duties |
| Xóa dữ liệu hoặc ransomware trên mounted volume | **Không** | Backup versioning/immutability, RBAC và recovery vẫn bắt buộc |

**Câu hỏi trung tâm:** “Dữ liệu là ciphertext ở đâu, trở thành plaintext ở đâu, ai có thể làm điều đó và bằng chứng ở đâu?”. Một nhãn “encrypted” không trả lời được toàn bộ.

### 1.3. Bốn miền tin cậy

```mermaid
flowchart LR
  APP["Container process / application"]
  FS["Mounted filesystem / page cache"]
  BLK["Encrypted block or storage service"]
  DISK["Physical disk / snapshot / backup"]
  KMS["KMS/HSM + identity policy"]
  APP -->|"plaintext read/write"| FS
  FS -->|"kernel/storage encryption"| BLK
  BLK -->|"ciphertext at rest"| DISK
  KMS -->|"key unwrap/authorize"| BLK
```

Sơ đồ mang tính khái niệm. Với cloud storage, DEK/KEK có thể do storage service xử lý ở backend; với LUKS, kernel device-mapper quản lý encryption sau khi thiết bị được mở khóa; với application-level encryption, ciphertext có thể được tạo ngay trong app trước khi ghi xuống filesystem. Vị trí chuyển plaintext↔ciphertext **quyết định** đối thủ nào bị chặn.

### 1.4. Viết threat model tối thiểu

Trước khi chọn công nghệ, ghi:

1. **Dữ liệu:** PII, secret, log, backup, cache, database, artifact hay dữ liệu công khai?
2. **Nơi lưu:** Docker volume, host bind, Kubernetes PVC, ephemeral volume, node local disk, snapshot, object store?
3. **Người truy cập:** app UID, DBA, node root, cluster admin, cloud storage operator, backup service, KMS admin?
4. **Nguy cơ:** mất media, snapshot leak, compromised container, malicious insider, ransomware, key loss, region outage?
5. **Biên giải mã:** app, DB engine, kernel, storage controller hay cloud provider?
6. **Bảo đảm cần có:** confidentiality, integrity, authenticity, availability, deletion/recovery, residency/audit?
7. **Khả năng phục hồi:** RPO, RTO, key backup, restores, rollback, cross-region policies?

Một yêu cầu “mã hóa PVC” chưa hoàn chỉnh nếu chưa xác định dữ liệu, key owner, cách backup, khả năng mở lại sau node restart và quyền của service account.

## 2. Các tầng mã hóa: không có một lựa chọn đúng cho mọi dữ liệu

### 2.1. Mã hóa toàn ổ/khối

Ví dụ: Linux dm-crypt/LUKS2, cloud-managed block-volume encryption, encrypted SAN/storage array.

**Ưu điểm:** Minh bạch với ứng dụng sau mount, có thể bao phủ filesystem, data files và nhiều bản sao block theo backend. Thường ít phải sửa code.

**Giới hạn:** Khi hệ thống đã unlock/mount, người có quyền đọc trong filesystem hoặc root host có thể đọc plaintext. Sector-level XTS encryption thường bảo vệ confidentiality của blocks, **không tự cung cấp xác thực/toàn vẹn chống sửa dữ liệu**. Cần filesystem integrity, backups, access control hoặc các cơ chế authenticated storage khác nếu threat model yêu cầu.

### 2.2. Mã hóa ở filesystem

Một số filesystem/lớp filesystem có khả năng mã hóa theo file/directory hoặc làm việc trên block device đã mã hóa. Khả năng bảo vệ metadata, filename, key eviction, snapshot và mount semantics phụ thuộc implementation. Không suy rằng toàn bộ host disk/log/cache cũng được bao phủ chỉ vì một thư mục có encryption flag.

### 2.3. Database Transparent Data Encryption (TDE)

TDE có thể mã hóa database files/logs/temp data theo cơ chế của DB engine, thường trong suốt với queries.

**Giới hạn quan trọng:** User/role có quyền query dữ liệu thường vẫn nhận plaintext; TDE không thay database authorization, SQL injection prevention, audit, TLS hoặc encryption của exports/backups nếu sản phẩm không tự bao phủ chúng. Các bản backup, WAL, binlog và replication streams cần kiểm tra riêng theo DB/vendor.

### 2.4. Application-level hoặc field-level encryption

Ứng dụng mã hóa dữ liệu trước khi gửi đến DB/object store:

- Có thể giúp giảm niềm tin đặt vào storage/DB administrators khi app giữ key riêng.
- Có thể bảo vệ một số trường nhạy cảm trước khi dữ liệu vào search index/backup.
- Cần thiết kế AAD, nonce, key versions, indexes/search, migration và quyền decrypt.

**Đánh đổi:** Sorting/search/deduplication khó hơn; lỗi quản lý nonce/key hoặc tự thiết kế crypto có thể gây mất bảo mật. Nên dùng thư viện/vault/KMS SDK đã được review và chế độ mã hóa xác thực (AEAD) phù hợp; không tự viết thuật toán.

### 2.5. Object-store encryption

Object stores có thể có server-side encryption bằng provider-managed keys hoặc customer-managed keys, hoặc client-side encryption trước upload.

Khi review cần biết:

- Bucket/object/key version nào bật encryption?
- Default encryption có áp cho **objects cũ** không, hay chỉ writes mới?
- Snapshots/replicas/cross-region copies dùng key và region nào?
- IAM cho get/decrypt/key use có tách khỏi IAM read object không?
- Object versioning, retention/immutability và deletion có kiểm soát?
- Metadata, logs và object names có thể vẫn bị lộ hay không?

Không coi “SSE enabled” đồng nghĩa client không cần TLS hoặc ứng dụng bị compromise không thể đọc plaintext qua API.

### 2.6. So sánh quyết định nhanh

| Lựa chọn | Thường phù hợp | Bảo vệ chính | Không tự bảo vệ |
|---|---|---|---|
| Host LUKS/dm-crypt | On-prem Docker volumes, node local storage | Raw disk/media offline | Host root hoặc app đã mount |
| Cloud encrypted block PVC | StatefulSet/PVC qua cloud CSI | Volume/snapshot theo provider | Pod có quyền đọc mounted data |
| TDE DB | DB data files và engine-specific backups | Storage ngoài engine | SQL user có quyền query |
| App/field encryption | Trường dữ liệu cực nhạy cảm, shared DB | Storage/DB access không có key | App compromise khi decrypt |
| Object-store SSE | Artifacts, backups, uploads | Object bytes at rest | API principal có decrypt/read |
| Client-side object encryption | Dữ liệu cần key tách khỏi provider | Provider chỉ thấy ciphertext | Client/app có key bị chiếm |

Đa số hệ thống có giá trị cao dùng **nhiều lớp**: encrypted PVC + database authentication/TDE nếu cần + TLS + KMS IAM + backups encrypted + workload least privilege.

## 3. Các khái niệm crypto cần hiểu trước khi quản lý khóa

### 3.1. Encryption không có nghĩa “mọi thứ đều bí mật”

Một hệ thống mã hóa cần quan tâm:

- **Confidentiality:** Người không có khóa không đọc được nội dung.
- **Integrity:** Phát hiện dữ liệu bị thay đổi trái phép.
- **Authenticity:** Kiểm chứng dữ liệu và metadata gắn với đúng ngữ cảnh/nguồn.
- **Availability:** Khóa/khôi phục còn dùng được khi sự cố.
- **Key separation:** Không dùng một khóa toàn cục cho mọi tenant/dataset/region.

Mã hóa khối bằng AES-XTS là lựa chọn phổ biến cho disk confidentiality, nhưng không cung cấp authenticated encryption như AES-GCM. Nếu attacker có khả năng thay đổi raw blocks, cần threat model riêng về integrity/tampering. Với application messages/records, ưu tiên AEAD phù hợp cùng quản lý nonce/AAD đúng theo thư viện.

### 3.2. Khóa đối xứng, KEK và DEK

- **DEK (Data Encryption Key):** Khóa dùng để mã hóa dữ liệu thực tế; có thể riêng theo volume, object, record hoặc dataset.
- **KEK (Key Encryption Key):** Khóa bao bọc/bảo vệ DEK. Thường do KMS/HSM quản lý hoặc bảo vệ.
- **CMK/KMS key:** Tên gọi tùy nhà cung cấp cho key do customer quản lý; không mặc nhiên là khóa trực tiếp mã hóa mọi byte dữ liệu.
- **Key version/identifier:** Metadata giúp xác định đúng khóa để decrypt hoặc rewrap về sau.

Với **envelope encryption**, thường:

1. Sinh DEK bằng bộ tạo số ngẫu nhiên mã hóa an toàn hoặc KMS data-key API.
2. Mã hóa dữ liệu bằng DEK với chế độ đúng.
3. Bao bọc DEK bằng KEK/KMS, lưu **wrapped DEK** cùng metadata ciphertext nếu được kiến trúc cho phép.
4. Khi đọc, workload hợp lệ được KMS cho phép unwrap DEK và giải mã dữ liệu.
5. Không lưu **plaintext DEK** bên cạnh ciphertext hoặc trong image/config/log.

### 3.3. Mô hình envelope encryption

```mermaid
flowchart TD
  APP["Authorized workload identity"]
  KMS["KMS/HSM-managed KEK"]
  DATA["Dataset / file / object"]
  DEK["Random DEK (temporary in memory)"]
  CT["Ciphertext + metadata + wrapped DEK"]
  APP -->|"authorized generate/unwrap"| KMS
  KMS -->|"wrapped DEK/key operation"| DEK
  DATA -->|"AEAD encrypt with DEK"| CT
  DEK -->|"encrypt/decrypt data"| CT
```

Sơ đồ minh họa vai trò; API thực có thể trả plaintext data key vào process memory, chỉ trả cryptographic operation, hoặc cung cấp hardware-backed execution theo provider. KMS quản lý KEK **không bảo đảm** plaintext DEK không đi qua process nếu ứng dụng thực hiện encryption locally.

### 3.4. AEAD, nonce và AAD

Với application-level encryption:

- Sử dụng AEAD như AES-GCM hoặc ChaCha20-Poly1305 qua **thư viện đã được review**, không tự viết AES/nonce logic.
- Nonce phải tuân thủ yêu cầu uniqueness của chế độ mã hóa **dưới cùng một khóa**; reuse nonce trong nhiều AEAD schemes có thể phá confidentiality/integrity.
- AAD (Associated Authenticated Data) có thể ràng buộc ciphertext với tenant ID, record type, schema/version hoặc object context mà không mã hóa các trường đó.
- Lưu metadata cần giải mã: algorithm, key ID/version, nonce, tag, encoding và AAD context tham chiếu.
- Không lưu plaintext secret/key trong metadata, logs hoặc backup manifest.
- Xác minh lỗi authentication/tag phải làm giải mã thất bại; không fallback sang plaintext.

Để tránh lỗi, ưu tiên envelope-encryption SDK/provider áp đặt format và nonce management thay vì thiết kế ciphertext format tùy tiện.

### 3.5. Key storage khác key use

Một khóa được lưu trong HSM/KMS có thể không export được dưới dạng plaintext, nhưng identity có quyền gọi `Decrypt`/`UnwrapKey` vẫn có thể đọc dữ liệu (trực tiếp hoặc gián tiếp). Vì vậy cần kiểm soát **quyền sử dụng khóa**, không chỉ “khóa có rời HSM không”.

Nếu workload được cấp cả `read ciphertext` và `decrypt`, attacker chiếm workload có thể đọc plaintext. Nếu storage administrator chỉ có snapshot mà không có quyền decrypt, encryption có thể là lớp giảm rủi ro đáng kể.

### 3.6. Không tự tạo crypto “demo” bằng XOR/Base64

Base64/hex/compression/obfuscation **không phải mã hóa**. Không dùng XOR với password, hash password làm AES key một cách trực tiếp, hoặc chia khóa thành nhiều env vars để “tăng an toàn”. Lab trong bài dùng **metadata simulation và quan sát read-only**; nếu cần mã hóa dữ liệu thật, sử dụng công cụ/thư viện chính thức được cấp và dữ liệu không nhạy cảm.

## 4. Kiểm kê bề mặt lưu trữ của Docker và container runtime

### 4.1. Container không chỉ ghi vào một volume

| Nơi dữ liệu tồn tại | Ví dụ | Có thể chứa dữ liệu nhạy cảm? | Kiểm soát mã hóa cần đánh giá |
|---|---|---|---|
| Image layers và registry | Artifact chứa config/cert/token bị COPY | Có, nếu build hygiene kém | Registry backend/storage encryption, không nhúng secret từ đầu |
| Builder/cache | BuildKit cache mounts, intermediate layers, context | Có: source, package credentials, temp artifacts | Builder disk, remote cache, lifecycle và access |
| Container writable layer | File ứng dụng ghi ngoài mount | Có: temp data/crash dumps | Docker data-root/host disk encryption, rootfs read-only nếu được |
| Named Docker volume | DB files, uploads, queue data | Có | Volume driver/backend/host mount encryption |
| Bind mount | `/srv/app-data`, `/var/log/app` | Có | **Host path** nằm trên encrypted filesystem/device nào |
| tmpfs mount | `/tmp`, IPC/secret file tạm | Có | Dữ liệu ở RAM; xem swap/core dumps/page cache/snapshot |
| Container logs | stdout/stderr qua Docker log driver | Có nếu app log PII/token | Host log storage hoặc remote logging encryption/retention |
| Host journal/audit | Kernel/runtime/daemon logs | Có | Host filesystem, log pipeline và quyền truy cập |
| Registry/remote artifact store | Image, SBOM, provenance, backup | Có, kể cả metadata | Backend/object store encryption, identity và retention |
| Host OS/daemon metadata | Docker state, mounts, snapshots | Có | Host disk encryption, RBAC và audit |

Nếu chỉ mã hóa named volume của database, các bản export CSV trong `/tmp`, debug log chứa token hoặc BuildKit cache vẫn có thể nằm trên nơi lưu trữ khác không mã hóa.

### 4.2. Docker named volume không tự động được mã hóa

Ví dụ:

```yaml
services:
  database:
    image: registry.example.invalid/team/db@sha256:REPLACE_WITH_REAL_DIGEST
    volumes:
      - db-data:/var/lib/database

volumes:
  db-data:
```

`db-data` là một **named volume**, không phải cờ bật encryption. Với driver `local` mặc định trên Linux, dữ liệu thường nằm trong vùng lưu trữ do Docker quản lý trên host; mức bảo vệ at-rest phụ thuộc nơi Docker data-root/volume directory được đặt và cơ chế mã hóa của host/backend. Với volume plugin/network storage, behavior khác theo driver.

**Kết luận cần có evidence:** Volume driver gì? Dữ liệu physical/logical được lưu ở đâu? Host filesystem nằm trên encrypted block device không? Snapshots/backups có giữ mã hóa và key policy không?

### 4.3. Docker container writable layer

Ứng dụng chạy trong container thường có một writable layer tạm. Nếu file không nằm trong volume, nó có thể tồn tại trong storage của Docker runtime cho đến khi container bị xóa, tùy storage driver và lifecycle. Không giả định nó đã mã hóa vì volume DB được mã hóa.

Giảm dữ liệu nhạy cảm rơi vào writable layer bằng:

- `read_only: true` khi ứng dụng hỗ trợ.
- Dùng scoped writable volume cho durable data.
- Dùng tmpfs cho dữ liệu tạm phù hợp, giới hạn size.
- Ghi application logs qua pipeline được mã hóa/kiểm soát retention.
- Không ghi token/private key vào crash dump, stacktrace hoặc temporary artifact.

### 4.4. Docker host-root quyền rất quan trọng

Ngay cả khi bind mount chứa encrypted data và container chạy với UID không root:

- Docker daemon rootful hoặc host admin có thể tạo container khác mount cùng path.
- Host root thường có khả năng quan sát nội dung của **mounted unlocked filesystem**.
- Một attacker chiếm app với quyền đọc DB files có thể đọc plaintext từ mount hoặc qua DB query.

Disk encryption chủ yếu chặn raw-media/snapshot attacker **không có key**, không tự giảm quyền của host root. Cần host hardening, giới hạn Docker socket, user namespaces/rootless khi phù hợp và separation of duties.

### 4.5. Tmpfs không thay thế mọi kiểm soát at-rest

`tmpfs` là bộ nhớ tạm, thường không ghi trực tiếp lên filesystem volume như một named volume. Nhưng:

- Nội dung ở RAM của node và có thể có rủi ro qua memory dump/core dump.
- Kernel swap có thể ghi dữ liệu ra disk tùy cấu hình và behavior.
- Hibernation, crash dumps hoặc hypervisor snapshots là ranh giới khác cần xem.
- Dữ liệu mất khi mount/container dừng; không phù hợp persistent DB.
- Dùng tmpfs quá lớn gây memory pressure/OOM.

Nếu dữ liệu tạm chứa secrets, kiểm tra host swap encryption, core dump policy, memory limits, lifecycle và quyền truy cập.

### 4.6. Logs, backups và shadow copies

Ví dụ một database được mã hóa nhưng tiến trình chạy:

```text
Database data files: encrypted PVC
Nightly export: /tmp/customers.csv        (plaintext?)
Backup agent cache: /var/cache/backup      (encrypted?)
Remote backup: bucket A / replica bucket B
App logs: json-file driver on node disk
CI fixture: test-data.csv in build context
```

Muốn khẳng định “dữ liệu được mã hóa khi lưu”, phải theo dõi **mọi bản sao** trong data flow. Chỉ nhìn StorageClass/PVC là chưa đủ.

## 5. Mã hóa trên host Linux: LUKS2/dm-crypt và các lớp bảo vệ

### 5.1. Mô hình hoạt động

Một cách triển khai on-prem phổ biến là tạo encrypted block device bằng dm-crypt/LUKS2, mở khóa/mount filesystem ở một path do host quản lý, rồi cho Docker bind mount path ấy.

```mermaid
flowchart TD
  DISK["Physical disk / virtual block device"]
  LUKS["LUKS2 header + encrypted data sectors"]
  MAP["Open dm-crypt mapped device"]
  FS["Filesystem mounted at /srv/secure/app-data"]
  VOL["Docker bind mount or volume path"]
  PROC["Container process UID 10001"]
  KMS["Passphrase / TPM / KMS unlock policy"]
  DISK --> LUKS --> MAP --> FS --> VOL --> PROC
  KMS -->|"authorized unlock"| MAP
```

Docker/Compose không cần biết passphrase nếu host đã mount filesystem; đó là **thuận lợi vận hành** nhưng cũng xác định rõ ranh giới: host admin và process được quyền đọc mount thấy plaintext sau khi unlock.

### 5.2. Phạm vi LUKS và những gì không tự mã hóa

- Chỉ block device/partition/file-backed device nằm **bên dưới mapping** mới được bao phủ.
- Docker data-root, container logs hoặc swap trên **một device khác** không mặc nhiên được mã hóa.
- Dữ liệu đã copy ra hệ thống khác có thể là plaintext.
- LUKS header/keyslots có metadata; key backup/recovery phải được bảo vệ.
- AES-XTS thường dùng cho sector confidentiality, không tự cung cấp authenticated integrity.
- Mount đã mở khóa không tự chặn container có UID/permission hợp lệ đọc dữ liệu.

### 5.3. Quy tắc an toàn khi tạo LUKS device

Các lệnh như `cryptsetup luksFormat`, `mkfs`, `wipefs`, `dd` và thao tác partition có thể **xóa dữ liệu không thể phục hồi** nếu nhầm đường dẫn. **Bài lab này không yêu cầu và không cung cấp quy trình format thiết bị thật.**

Trong môi trường doanh nghiệp, platform/storage administrator phải:

1. Xác định đúng device bằng identity/hardware metadata, không dựa vào tên `/dev/sdX` biến động.
2. Phân loại môi trường, owner, backup và xác nhận device không chứa dữ liệu cần giữ.
3. Quản lý passphrase/keyslots/TPM/KMS unlock policy qua change process.
4. Tạo filesystem/mount và bảo vệ boot-unlock path.
5. Kiểm tra restore/unlock sau reboot và khả năng recovery.
6. Bàn giao **mount path được phép** cho Docker workload owner.

Học viên chỉ review evidence trên một máy ảo lab đã được quản trị viên chuẩn bị; không thay đổi device mappings.

### 5.4. Quan sát không phá hủy trên host đã được cấp quyền

Các lệnh chỉ đọc (không in khóa) trên Linux lab:

```bash
# Xem filesystem nào chứa mount path được phép.
findmnt -T /srv/secure/app-data -o TARGET,SOURCE,FSTYPE,OPTIONS

# Liệt kê block devices, mountpoints và types (không sửa gì).
lsblk -o NAME,TYPE,FSTYPE,MOUNTPOINTS

# Chỉ xem các mapper names nếu platform owner cho phép.
ls /dev/mapper
```

Đầu ra `findmnt`/`lsblk` chỉ cung cấp **dấu vết**. Nó chưa đủ để khẳng định volume/snapshot/backup encryption policy hoặc key protection. Nếu có một `crypt` mapping, đối chiếu với storage administrator và cấu hình đã review.

**Không chạy:** `cryptsetup luksDump --dump-master-key`, các lựa chọn export raw key, `luksFormat`, `luksErase`, `luksRemoveKey` hoặc thao tác disk destructive. Không yêu cầu học viên in passphrase/master key để làm bằng chứng.

### 5.5. Mã hóa data-root và bind mount khác nhau

Nếu Docker data-root đặt trên filesystem đã mã hóa nhưng ứng dụng bind `/data-plain` ngoài phạm vi đó, bind mount vẫn có thể lưu plaintext. Ngược lại, một bind mount vào encrypted path không bao phủ writable layer ở Docker data-root khác.

**Khi review Docker deployment, lập bảng từng path** và xác định nó nằm trên device/backend mã hóa nào.

### 5.6. Unlock khi khởi động lại

Vấn đề vận hành thường gặp:

- KMS/TPM không sẵn sàng khi host boot → filesystem không mount.
- Docker service start trước khi encrypted mount sẵn sàng → service tạo directory trên underlying plaintext path (nếu không kiểm soát).
- Key passphrase được nhúng trong boot script/cloud-init hoặc log.
- Node được clone và cùng identity mở khóa nhiều volume ngoài scope.

Thiết kế startup dependencies để dịch vụ chỉ chạy khi **encrypted mount đã thực sự sẵn sàng**; kiểm tra mount source và key authorization, không chỉ directory tồn tại. Có health/alert nếu mount unavailable; fail closed thay vì ghi nhầm plaintext vào directory trống.

### 5.7. Keyslots và khả năng recovery

LUKS có cơ chế keyslots/metadata cho phép quản lý nhiều credential mở khóa trong giới hạn thiết kế. Khi rotate passphrase/credential:

- Cần phân biệt credential mở khóa với volume master key; đổi passphrase không tự re-encrypt toàn bộ data sectors.
- Có kế hoạch backup header/recovery theo tài liệu cryptsetup và chính sách bảo mật.
- Không giữ recovery key cùng disk/backup mà key bảo vệ.
- Không remove keyslot cũ trước khi kiểm chứng credential mới có thể unlock và restore trên lab.
- Nếu nghi master key bị lộ, chỉ rotate passphrase/keyslot có thể **không đủ**; cần data re-encryption/migration và incident review.

Không thực hiện thao tác keyslot trên production trong bài thực hành. Owner storage phải cung cấp evidence đã review mà không tiết lộ khóa.

## 6. Cloud block volumes và object storage: dịch vụ có mã hóa nhưng IAM vẫn là then chốt

### 6.1. Provider-managed encryption và customer-managed keys

Nhiều cloud cung cấp block volume encryption ở storage service:

- **Provider-managed keys:** Nhà cung cấp quản lý key lifecycle trong phạm vi dịch vụ.
- **Customer-managed keys (CMK/CMEK):** Tổ chức quản lý key policy, rotation, enable/disable và audit trong KMS theo mô hình provider hỗ trợ.
- **External/HYOK variants:** Trong một số môi trường, key hoặc key authorization phụ thuộc hệ thống bên ngoài; tính năng/availability khác nhau theo provider.

Không coi CMK đồng nghĩa provider không thể xử lý plaintext trong mọi tình huống: vẫn phải đọc security model, trust boundary, service integration và API operations.

### 6.2. Những điều phải xác minh về cloud volume

| Câu hỏi | Bằng chứng cần |
|---|---|
| Volume đã bật encryption thật chưa? | Provider volume/storage API, trạng thái encryption, volume ID |
| Dùng key nào? | Key ARN/URI/ID/version/region (không phải key material) |
| Ai tạo/attach volume? | Cloud IAM/service principal và audit trail |
| Snapshot có encryption không? | Snapshot metadata, key mapping, account/region copy policy |
| Cross-region replication có key tương ứng không? | Replica configuration và KMS policies ở region đích |
| Node/CSI identity có thể decrypt/attach không? | Effective IAM/KMS authorization và service integration |
| Key bị disable thì chuyện gì xảy ra? | Provider behavior đã được kiểm tra trong lab và DR plan |
| Backup restore có hoạt động? | Restore test vào môi trường cô lập, quyền và key availability |
| Delete có xóa mọi bản copy không? | Retention, backup lifecycle, legal hold, replicas |

Một StorageClass tên `encrypted`, tag `kms: enabled` hoặc biến `ENCRYPTION=true` **không** tự chứng minh backend volume đã mã hóa. Cần trạng thái thực từ provider.

### 6.3. Ví dụ theo nhóm nền tảng (không giả định flag)

- AWS EBS/EBS CSI: đánh giá EBS volume encryption, KMS key policy, CSI driver IAM và snapshot-copy key semantics.
- GCP Persistent Disk/PD CSI: đánh giá disk encryption, CMEK nếu sử dụng, service agent/identity và region/snapshot.
- Azure Managed Disks/Disk CSI: đánh giá encryption options/disk encryption sets/Key Vault identity và restore behavior.
- Ceph/RBD/Longhorn/OpenEBS/on-prem SAN: kiểm tra **chính xác backend và driver version** hỗ trợ encryption at-rest ở lớp nào; không suy từ tên CSI.

Các ví dụ là nhóm tính năng cần xem, không phải câu khẳng định tất cả tính năng có ở mọi region/version/tier.

### 6.4. Object storage cho backup và exports

Data flow tiêu biểu:

```text
Application -> export file -> uploader -> object bucket -> replica bucket
                     |             |              |
                   local disk?   TLS?         SSE/KMS + IAM?
```

Review từng bước:

1. Export được tạo ở disk/tmpfs nào, có bị log/debug lộ không?
2. Uploader có truyền qua TLS và xác minh identity đúng endpoint?
3. Bucket có default encryption, deny insecure transport, IAM least privilege?
4. Objects mới/cũ và versions/replicas có cùng mức bảo vệ không?
5. KMS decrypt permission có được tách khỏi bucket read permission?
6. Backup object có retention/immutability để chống ransomware?
7. Khôi phục kiểm tra được trên account/region độc lập nhưng đúng quyền?

### 6.5. Không dùng encryption làm lý do bỏ qua access control

Một actor có `storage:Read` và `kms:Decrypt` hoặc quyền truy cập ứng dụng có thể được trả plaintext qua API. Do đó cần đồng thời:

- IAM least privilege, workload identity và audit.
- Network restriction/private endpoints nơi phù hợp.
- Secrets management/credential rotation.
- Bucket/volume versioning, immutable backups và anomaly alerts.
- Key policy tách người quản lý khóa khỏi người quản lý dữ liệu khi yêu cầu.

## 7. Docker Compose: dùng encrypted host storage mà không để app giữ disk key

### 7.1. Compose không có cờ mã hóa volume phổ quát

Không có một thuộc tính Compose chung như:

```yaml
# KHÔNG PHẢI CÚ PHÁP MÃ HÓA CHUNG CỦA COMPOSE.
volumes:
  app-data:
    encrypted: true
```

Đừng tự thêm field này rồi tuyên bố dữ liệu đã được mã hóa. Compose chỉ mô tả mount, volume driver và options được driver/Engine hỗ trợ; encryption được quyết định ở host/filesystem/volume plugin/storage backend hoặc ứng dụng.

### 7.2. Kiến trúc Docker lab được phép

Host storage owner đã chuẩn bị:

```text
Pre-provisioned encrypted host filesystem
    /srv/secure/app-data     # đã mount từ encrypted device
    owner UID:GID 10001:10001
    readable/writable chỉ theo policy
Docker/Compose:
    app container UID 10001
    read_only rootfs
    RW bind chỉ /var/lib/app
    tmpfs cho /tmp
```

**Không triển khai nếu host path chỉ là một directory trống trên filesystem plaintext.** Trước khi chạy Compose, platform phải xác nhận mount source đúng. Nếu encrypted device chưa unlock/mount nhưng thư mục tồn tại, container có thể vô tình ghi dữ liệu vào underlying unencrypted filesystem.

### 7.3. Compose manifest tham khảo

```yaml
name: secure-storage-lab

services:
  app:
    image: registry.example.invalid/team/app@sha256:REPLACE_WITH_REAL_DIGEST
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: bind
        source: /srv/secure/app-data
        target: /var/lib/app
        read_only: false
        bind:
          create_host_path: false
    tmpfs:
      - /tmp:size=33554432,mode=1777
    mem_limit: 256m
    pids_limit: 128
    logging:
      driver: local
    networks:
      - app-net

networks:
  app-net: {}
```

**Điều kiện bắt buộc trước khi chạy:**

- `REPLACE_WITH_REAL_DIGEST` phải là digest thật từ registry được duyệt; bản ví dụ không deploy được.
- Host path đã mount trên encrypted storage **và có preflight/boot dependency** ngăn container start khi mount chưa sẵn sàng.
- Docker Compose/Engine hỗ trợ `bind.create_host_path: false` theo phiên bản; cờ này tránh một dạng tự tạo source path nhưng **không chứng minh mount đã encrypted**.
- Image hỗ trợ UID 10001, read-only rootfs và writable data path, không yêu cầu root.
- `logging: driver: local` vẫn ghi log lên Docker host. Phải mã hóa, kiểm soát retention và tránh secret trong logs tại host; không coi log driver này tự làm mã hóa.
- Volume có backup, restore, permission/SELinux labeling và key recovery plan.
- Service cần network egress/ingress được review; ví dụ chưa mô tả TLS/auth/app routing.

Đây là **bản mẫu để review**, không phải triển khai production-ready.

### 7.4. Fail closed khi mount không sẵn sàng

Không chỉ kiểm tra:

```text
test -d /srv/secure/app-data
```

Một directory tồn tại **không có nghĩa** encrypted filesystem đã mount. Preflight cần đọc mount topology, device mapping và mountpoint identity đã được storage owner công bố:

- Source của `findmnt -T /srv/secure/app-data` có đúng encrypted mapping đã duyệt?
- Nếu Docker data-root dùng bind path nested, liệu bind source có nằm trên đúng filesystem?
- Systemd/service orchestration đảm bảo mount readiness trước Docker/Compose app start?
- Nếu KMS/unlock fail, service có dừng thay vì ghi plaintext ở underlying directory?
- Khi host reboot, encrypted storage mount và backup schedule có được kiểm chứng?

Nếu không xác minh được, kết luận `STORAGE_NOT_VERIFIED` và không phát hành stateful workload.

### 7.5. Named volume với local driver

Nếu sử dụng:

```yaml
volumes:
  app-data:
    driver: local
```

`driver: local` không có nghĩa volume được mã hóa. Có thể Docker data-root đã nằm trên encrypted filesystem hoặc volume driver được cấu hình tới encrypted backend, nhưng phải xác minh mountpoint/device/backend. Không tự giả định tất cả Docker named volumes đều nằm trên cùng một ổ.

### 7.6. Tách ứng dụng khỏi disk unlock material

Ứng dụng container chỉ cần **quyền đọc/ghi dữ liệu** ở mount path; thông thường không cần:

- LUKS passphrase.
- Root key hoặc keyslot credentials.
- Quyền gọi host `cryptsetup`.
- Quyền truy cập `/dev/mapper` hoặc block devices.
- `privileged: true` hay `CAP_SYS_ADMIN` để unlock volume.

Host/platform owner hoặc storage controller chịu trách nhiệm unlock/mount; app owner nhận storage path/quota có owner/permission cụ thể. Việc đưa passphrase vào Compose `environment` vừa lộ credential vừa sai ranh giới trách nhiệm.

### 7.7. Docker rootless là lớp bảo vệ khác

Docker rootless hoặc Podman rootless có thể giảm quyền của engine/workload trên host, nhưng **không tự bật at-rest encryption** cho named volumes. Ngược lại, một host encrypted volume không ngăn daemon rootful có quyền mount/đọc data sau unlock. Các lớp kiểm soát hỗ trợ nhau, không thay thế.

## 8. Kubernetes PV/PVC, CSI và StorageClass

### 8.1. PV/PVC không phải thuật toán mã hóa

- **PersistentVolume (PV):** Tài nguyên storage trong cluster, được provision tĩnh hoặc động.
- **PersistentVolumeClaim (PVC):** Yêu cầu dung lượng/access mode/storage class của workload.
- **StorageClass:** Mô tả provisioner và tham số provision storage; semantics của các tham số encryption **phụ thuộc CSI driver/backend**.
- **CSI driver:** Tích hợp Kubernetes với storage implementation, có thể dùng cloud block API, distributed storage, filesystem hoặc driver riêng.
- **Snapshot/VolumeSnapshot:** Tài nguyên chụp trạng thái volume nếu CSI/snapshot controller hỗ trợ; encryption của snapshot phụ thuộc backend.

**Sai lầm cần tránh:** `storageClassName: encrypted-gold` chỉ là tên. Không có chuẩn Kubernetes đảm bảo mọi StorageClass chứa chữ “encrypted” thực sự cấp encrypted volume.

### 8.2. Luồng cấp PVC có kiểm chứng

```mermaid
flowchart TD
  POD["Pod / StatefulSet"]
  PVC["PVC requests storageClassName"]
  SC["StorageClass"]
  CSI["CSI controller / node plugin"]
  BACK["Cloud/SAN/Ceph backend volume"]
  KMS["KMS + IAM / key policy"]
  SNAP["Snapshot / backup / replica"]
  POD --> PVC --> SC --> CSI --> BACK
  CSI -->|"backend key operation"| KMS
  BACK --> SNAP
```

Các câu hỏi quan trọng:

1. StorageClass có provisioner CSI nào, phiên bản nào và tham số encryption hợp lệ?
2. Backend volume ID thực có encryption enabled không?
3. KMS key ID/region/policy nào được sử dụng?
4. CSI controller/node service identity có quyền gì và key grants được cấp cho actor nào?
5. Data plaintext có xuất hiện ở node filesystem, ephemeral cache hoặc filesystem khác không?
6. Snapshot clone, volume expansion, restore và cross-region copy giữ encryption/key semantics nào?
7. Khi node/cluster restart hoặc KMS unavailable, volume mount/attach sẽ fail ra sao?

### 8.3. StorageClass mẫu là *hợp đồng* với platform, không tự bật encryption

Giả định platform owner đã cấp một StorageClass thực tế có tên `encrypted-gold` và cung cấp tài liệu/attestation backend:

```yaml
# KHÔNG tự tạo StorageClass: nó do platform owner quản lý.
# Đây chỉ là PVC mẫu tham chiếu tới StorageClass đã được chứng thực.
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: storage-lab
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: encrypted-gold
  resources:
    requests:
      storage: 2Gi
```

**Giới hạn:** PVC request không xác minh encryption. `ReadWriteOnce` là access mode về mount/attach semantics, không phải quyền bảo mật RBAC ở filesystem. Tùy driver/nodes, nhiều Pods trên một node có thể cùng truy cập volume RWO; nếu cần exclusivity chặt, tìm hiểu `ReadWriteOncePod` và CSI support, đồng thời vẫn cần OS/file permissions.

### 8.4. Pod tham chiếu PVC và securityContext

```yaml
# MANIFEST THAM KHẢO; chỉ deploy trong cluster lab được cấp khi
# image digest, PVC, namespace và image behavior đã được xác minh.
apiVersion: v1
kind: Pod
metadata:
  name: storage-demo
  namespace: storage-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: durable
          mountPath: /var/lib/app
          readOnly: false
  volumes:
    - name: durable
      persistentVolumeClaim:
        claimName: app-data
```

Các controls `runAsUser`, `fsGroup`, `readOnlyRootFilesystem`, capabilities và `allowPrivilegeEscalation` là **runtime access controls**, không phải encryption flags. `fsGroup` và volume ownership behavior phụ thuộc CSI driver/`fsGroupPolicy` và filesystem; việc sửa ownership có thể tốn thời gian hoặc bị driver bỏ qua. Kiểm tra hiệu lực thực và không nâng quyền để vượt lỗi mount.

### 8.5. StorageClass của nhà cung cấp

Một số CSI drivers hỗ trợ tham số provider-specific để yêu cầu encrypted volume hoặc customer-managed key. **Không tự tạo tham số giả** như `encrypted: true` cho mọi CSI driver: driver có thể bỏ qua, báo lỗi hoặc dùng default khác. Khi review:

- Đọc tài liệu phiên bản của driver và storage backend.
- Xác minh StorageClass/parameters do platform owner quản lý.
- Kiểm tra actual provisioned volume metadata qua API của backend.
- Kiểm tra KMS key policy, role binding và audit events.
- Kiểm tra snapshot/restore bằng thử nghiệm độc lập, không từ tên StorageClass.

### 8.6. Bound không đồng nghĩa Encrypted

PVC có phase `Bound` nghĩa là claim đã liên kết với PV phù hợp, **không** chứng minh các blocks đã được mã hóa. Pod có phase `Running` cũng không chứng minh storage encrypted. Evidence mã hóa phải đến từ provider/backend, CSI documentation/config và kiểm thử chính sách thực tế.

### 8.7. Volume snapshots và clones

Đối với `VolumeSnapshot`, clone hoặc restore:

- Snapshot có cùng encryption key hay một key khác?
- Có encrypted copy trong cross-account/cross-region?
- Có user nào được `get/list/watch` snapshot metadata hoặc tạo restore PVC?
- Snapshot mới có thể trở thành plaintext export không?
- KMS key cần cho restore còn khả dụng trong thời gian retention?
- Có immutability/retention/backup policy độc lập với snapshot bình thường?

Không suy “source PV encrypted ⇒ mọi bản copy encrypted cùng policy”. Các tính năng snapshot/replica theo backend cần xác minh từng loại.

### 8.8. CSI node plugin và nơi plaintext xuất hiện

Với server-side storage encryption, node plugin có thể mount filesystem đã được storage service giải mã khi truy cập, trong khi raw media phía backend mã hóa. Với host-side encryption, key/mapper có thể tồn tại trên node. Ranh giới khác nhau:

- Node root có thể có quyền đọc mounted filesystem.
- Pod với `volumeMount` và đủ filesystem permissions đọc được plaintext.
- CSI node plugin thường là thành phần có quyền cao; phải patch, kiểm soát plugin image và service identity.
- Secrets truyền cho CSI driver (nếu có) cần được bảo vệ và không được ghi logs.
- Volume mount cleanup, node detach và node replacement có thể để lại caches/temp data ngoài phạm vi mã hóa.

**Cần review node/CSI/control plane** cùng với volume encryption.

### 8.9. CSI inline ephemeral volumes và emptyDir

`emptyDir` disk-backed thường dùng node ephemeral storage, **không mặc nhiên hưởng encryption của persistent PVC**. `emptyDir.medium: Memory` dùng tmpfs, có giới hạn memory/swap như đã nêu. CSI ephemeral volumes có lifecycle/driver và encryption khác theo implementation.

Đối với workloads chứa secrets/temp sensitive data, cần đánh giá:

- `emptyDir` disk hay memory?
- Node ephemeral disk/swap có encrypted không?
- Container logs/crash dumps có chứa plaintext không?
- Ephemeral volume/CSI driver có key policy phù hợp?
- TTL, quota và cleanup sau Pod reschedule/restart?

Không dùng `emptyDir` cho dữ liệu cần duy trì sau khi Pod bị xóa; nó gắn với vòng đời Pod.

## 9. Kubernetes Secrets và encryption at rest của API server/etcd

### 9.1. Vì sao Kubernetes Secret dạng Base64 chưa đủ?

Kubernetes Secret thường có `data` được Base64 encode. Base64 chỉ thay đổi biểu diễn, không phải mã hóa. Người có quyền đọc Secret qua API có thể decode data, dù etcd encryption at rest được bật.

Mã hóa at-rest cho Kubernetes API resources nhằm bảo vệ dữ liệu **trong etcd/storage backend** (tùy cấu hình của API server). Nó không thay thế:

- RBAC `get/list/watch secrets`.
- Workload isolation và quyền tạo Pod/mount Secret.
- Node protection và process memory access.
- Secret manager/workload identity/rotation.
- Audit log và network TLS tới API server/etcd.

### 9.2. EncryptionConfiguration là control của cluster admin

Kubernetes API server có thể cấu hình encryption-at-rest providers cho các resource như Secrets. Ví dụ các loại provider hỗ trợ tùy phiên bản:

- `identity`: không mã hóa dữ liệu, có thể dùng để đọc legacy data khi migration.
- `aescbc`: phương án mã hóa đối xứng do API server quản lý; cần bảo vệ key material và kế hoạch rotation.
- `secretbox`: một phương án mã hóa đối xứng tùy implementation/version.
- `kms`: tích hợp plugin KMS; lựa chọn phiên bản giao thức/provider tùy release Kubernetes, có cơ chế key wrapping và external key control.

Các chi tiết provider order, migration và API availability thay đổi theo Kubernetes version. Luôn tham khảo tài liệu chính thức và hướng dẫn của distribution đang dùng. **Không tự sửa encryption-provider-config trên control plane trong lab bài này.**

### 9.3. Provider order và dữ liệu cũ

Khi bật encryption at rest:

1. Cần xác minh API server thực đã load config từ đúng source và mọi API server instances nhất quán.
2. Provider đầu tiên trong danh sách thường dùng cho **ghi mới**, các provider khác có thể hỗ trợ đọc dữ liệu cũ theo thiết kế.
3. Dữ liệu Secret đã tồn tại trước khi bật encryption **không tự được mã hóa lại chỉ vì file config thay đổi**; cần quy trình migration/rewrite an toàn theo hướng dẫn version.
4. Phải có backup etcd được mã hóa, cùng key recovery plan và kiểm thử restore.
5. Không hủy/deactivate old key/provider trước khi các bản sao/etcd backups cần thiết đã được xử lý hoặc có strategy restore.

Đừng chạy lệnh bulk rewrite tất cả Secrets trên production chỉ để thử encryption: có thể tác động rất lớn tới API server, controllers, key access và audit. Việc migration là trách nhiệm platform owner với change/rollback plan.

### 9.4. KMS v2 và external key management

Với KMS integration:

- External KMS/plugin được triển khai và quản trị có tính sẵn sàng cao phù hợp control plane.
- API server có identity/quyền đúng để mã hóa/giải mã tài nguyên.
- KMS permissions/requests được log và monitor, không ghi plaintext keys hoặc Secret values.
- Key rotation/disable phụ thuộc khả năng đọc resource và restore snapshot cũ.
- KMS outage có thể làm API operations gặp lỗi; cần DR plan và tests.
- KMS integration bảo vệ etcd ciphertext, **không ngăn principal có RBAC đọc Secret qua API**.

Một cụm cluster có etcd encrypted nhưng Secrets được mount vào container hoặc exported thành CI artifacts vẫn có nguy cơ rò rỉ ở các điểm đó.

### 9.5. Encryption ở etcd khác encryption ở PVC

| Loại dữ liệu | Lớp lưu | Cấu hình bảo vệ chính |
|---|---|---|
| Kubernetes Secret object `data` | Kubernetes API/etcd | API server Encryption at Rest, RBAC, audit, KMS |
| PVC chứa database data files | Block/file storage backend | CSI/backend storage encryption, KMS, filesystem permissions |
| Secret được ứng dụng ghi ra database | PVC/DB | DB/field/PVC encryption tùy thiết kế |
| Pod logs chứa password | Node log storage / log collector | Secret redaction, log storage encryption, RBAC/retention |
| Docker image chứa leaked API token | Registry/image layers | **Bỏ token, rotate**, registry encryption không giải quyết leak qua image pull |

Một tổ chức có thể bật encryption cho Secrets ở etcd nhưng PVC vẫn plaintext, hoặc ngược lại. Cả hai phải kiểm tra độc lập.

### 9.6. Secret access là vấn đề lớn hơn encoding

Trong Kubernetes, quyền `list` hoặc `watch` Secrets trên namespace có thể làm lộ nhiều secret values; quyền tạo workload/mount Secret cũng có thể dẫn đến truy cập gián tiếp. Giảm:

- RBAC per namespace/service account.
- Không tự động mount ServiceAccount token nếu không cần; xem `automountServiceAccountToken` và workload identity.
- Admission/policy hạn chế privileged Pods, host access, volume mount và namespace escalation.
- Secret manager/external secrets/CSI secret store khi phù hợp, nhưng vẫn phải đánh giá node exposure.
- Rotate credentials khi container/namespace bị compromise.

### 9.7. Cách kiểm chứng không tiết lộ dữ liệu Secret

Platform owner có thể cung cấp **sanitized attestations**:

```text
Cluster: lab-cluster
Kubernetes version: <recorded>
Encrypted resources: secrets (and others if configured)
Provider: KMS-backed, supported version
Key reference: non-secret key ID
API server instances checked: all
Existing-data migration completed: yes/no/unknown
etcd backup encryption + restore test: pass/fail
Evidence owner, timestamp, config revision, audit link
```

Không yêu cầu `kubectl get secrets --all-namespaces -o yaml`, không in etcd key material hoặc `EncryptionConfiguration` chứa khóa đối xứng vào ticket/PR. Một lệnh `kubectl get secret NAME` có thể tiết lộ metadata/key names; chỉ kiểm tra khi có quyền và nhu cầu rõ.

## 10. KMS, HSM và kiến trúc phân quyền khóa

### 10.1. KMS khác HSM như thế nào?

- **KMS (Key Management Service):** Lớp API/quản trị key policy, identity, authorization, versions, lifecycle, auditing và cryptographic operations. KMS có thể dựa vào HSM để bảo vệ key material.
- **HSM (Hardware Security Module):** Thiết bị/mô-đun phần cứng bảo vệ khóa và thực hiện operations với các bảo đảm cụ thể tùy sản phẩm/chứng nhận. Không phải mọi tính năng KMS đều thực hiện trong cùng một HSM.
- **Secrets manager:** Quản lý secret values/credentials, rotation, leases; không nhất thiết là API quản lý cryptographic keys/data-key wrapping.
- **TPM:** Phần cứng cung cấp key/sealing/attestation cho một host; không tự tương đương KMS liên vùng hay HSM cluster.

Chọn loại nào phải dựa trên threat model, key custody requirements, latency, availability, jurisdiction và support của storage driver.

### 10.2. Phân quyền thành vai trò riêng

| Vai trò | Quyền cần | Không nên có |
|---|---|---|
| Application workload | Decrypt/unwrap **chỉ key/context của app** | Admin KMS, key export, xóa keys |
| Storage controller/CSI | Key-use/grant cần cho attach/provision | Admin toàn tổ chức hoặc quyền mọi tenant |
| KMS key admin | Key policy/rotation và metadata | Mặc định đọc mọi dữ liệu ứng dụng |
| Security auditor | Read-only key metadata/audit | Decrypt plaintext hoặc thay policy |
| Backup operator | Tạo snapshot/restore theo policy | Xóa master key, dùng prod decrypt tùy ý |
| Break-glass operator | Quyền khẩn cấp có kiểm soát, MFA/approval/time bound | Secret/API key tồn tại lâu hoặc dùng hàng ngày |

**Separation of duties**: Người có quyền copy ciphertext không mặc nhiên có quyền decrypt, và người quản trị key không mặc nhiên có quyền đọc toàn bộ storage. Tùy sản phẩm, quyền admin có thể gián tiếp cấp quyền cho chính mình; cần guardrails, policy boundaries và audit độc lập.

### 10.3. Workload identity tốt hơn static cloud key

Khi ứng dụng trong Kubernetes cần gọi KMS:

1. Workload dùng identity được nhà cung cấp cloud hoặc hệ thống nội bộ cấp (service account federation, workload identity, SPIFFE/SPIRE, v.v. theo support).
2. Identity được ràng buộc với cluster, namespace, service account và workload trust conditions.
3. KMS policy chỉ cho phép các operations như `Decrypt`/`GenerateDataKey` trên key thích hợp.
4. Encryption context/AAD hoặc resource claims được kiểm tra nếu service hỗ trợ.
5. API calls có audit và alert bất thường; credentials ngắn hạn được refresh.

Không đặt một permanent cloud access key vào Kubernetes Secret rồi mount cho mọi Pod chỉ để gọi KMS. Nếu không thể dùng federation, phải bảo vệ short-lived/rotated credential bằng secret manager và hạn chế blast radius.

### 10.4. Key policy và identity policy đều cần review

Một workload có IAM permission `kms:Decrypt` nhưng key policy từ chối vẫn có thể không dùng được key (hoặc ngược lại tùy mô hình provider). Không lấy một dòng role assignment làm bằng chứng quyền thực. Cần kiểm tra:

- Effective IAM/resource-based key policy/grants.
- KMS key ARN/URI/ID, state và region.
- Allowed principals, actions, encryption context và service conditions.
- Cross-account/cross-region permissions.
- Key admin và security auditor separation.
- Logging/audit events và lockout prevention.

### 10.5. Key identifier không phải key material

Có thể ghi trong deployment metadata:

```yaml
# MẪU METADATA KHÔNG CHỨA KHÓA
encryption:
  mode: envelope
  key_reference: "kms://tenant-a/region-x/key/app-data"
  key_version_policy: "provider-managed"
  owner: "team-app-data"
  review_due: "2027-03-31"
```

**Đây không phải cấu hình KMS thực**, chỉ là mẫu tài liệu. Key ID/URI thường không phải bí mật cryptographic material nhưng có thể là metadata nhạy cảm về hạ tầng, nên kiểm soát chia sẻ. Không ghi plaintext DEK, KEK, KMS bearer token, private key hoặc HSM PIN.

### 10.6. KMS encryption context và tenant isolation

Khi provider hỗ trợ encryption context/AAD, ràng buộc key use theo các thuộc tính phù hợp như:

```text
Tenant = tenant-a
Dataset = customer-profile
Environment = production
Region = region-x
Key ref = app-data-key
```

**Lưu ý:** Encryption context thường là metadata không bí mật, có thể xuất hiện trong audit logs. Không đặt password, PII hoặc token vào context. Một context chỉ có tác dụng bảo mật khi được gắn cryptographically và authorization policy **thực sự kiểm tra** nó; một string được ghi trong app log không tự giới hạn quyền decrypt.

### 10.7. Hạn chế key sprawl

Không tạo hàng nghìn khóa mà không có owner, inventory, rotation/retention và recovery. Cũng không dùng một KEK toàn cục cho mọi dữ liệu chỉ để vận hành đơn giản.

Thực hành cân bằng:

- Key theo data classification/tenant/environment/region theo threat model.
- DEK theo volume/object/dataset khi phù hợp; KEK chung ở cấp miền tin cậy hợp lý.
- Key names/aliases giúp quản lý, nhưng alias mutable không thay immutable key-version reference khi decrypt dữ liệu lịch sử.
- Key inventory liên kết datasets, PVC/volume IDs, snapshots, backups và workloads.
- Limits/quota/monitoring cho decrypt calls, key states và latency.

## 11. Vòng đời khóa: tạo, dùng, rotate, revoke, hủy

### 11.1. Key lifecycle là một state machine

```mermaid
stateDiagram-v2
  [*] --> Proposed
  Proposed --> Approved
  Approved --> Created
  Created --> Active
  Active --> RotationPending
  RotationPending --> Active
  Active --> DecryptOnly
  DecryptOnly --> Retired
  Active --> Suspended
  Suspended --> Active
  Retired --> DestroyScheduled
  DestroyScheduled --> Destroyed
  Destroyed --> [*]
```

Đây là mô hình nội bộ minh họa; mỗi KMS/HSM có trạng thái và hành vi khác nhau (enabled/disabled, pending deletion, scheduled destroy, imported key material, replicas). **Không thực hiện key deletion trong lab.**

### 11.2. Quy tắc theo từng giai đoạn

| Giai đoạn | Control | Bằng chứng |
|---|---|---|
| Request/approval | Data classification, owner, jurisdiction, usage scope | Change record, approver |
| Generate | CSPRNG/KMS-approved key creation, algorithm/strength phù hợp | KMS key ID/version, không xuất material |
| Store | KMS/HSM/secret store phù hợp, access boundary | Key protection attestation, policy |
| Distribute/use | Workload identity, least privilege, TLS, key-use audit | Allowed principal/context/operations |
| Rotate | New key version, rewrap/new writes/reencrypt theo kế hoạch | Migration scope, test decrypt old/new |
| Suspend/revoke | Disable/deny key operations theo incident/risk | Audit, impact, recovery |
| Retire | Không dùng cho encrypt mới nhưng có thể cần decrypt cũ | Retention map, backup inventory |
| Destroy | Sau khi xét backup/replica/legal hold và approval | Deletion schedule, recovery/crypto erase evidence |

### 11.3. Các loại “rotation” dễ bị lẫn

**Loại A — Rotate wrapping KEK / rewrap DEKs**

- Phát hành KEK version mới hoặc thay cơ chế bao bọc DEKs.
- Unwrap/re-encrypt wrapped DEKs dưới KEK mới nếu kiến trúc yêu cầu.
- Data ciphertext có thể **không đổi**, vì DEK cũ tiếp tục mã hóa dữ liệu.
- Nếu DEK bị lộ, chỉ rewrap dưới KEK mới **không sửa được** sự lộ đó.

**Loại B — Rotate DEK cho dữ liệu mới**

- New writes dùng DEK mới.
- Old records/blocks vẫn có thể được decrypt bằng DEK cũ; cần giữ old key version.
- Đây là thường gặp khi KMS automatic key rotation không re-encrypt mọi old data.

**Loại C — Re-encrypt dữ liệu hiện có bằng DEK/key mới**

- Đọc dữ liệu cũ, giải mã rồi mã hóa lại bằng key/nonce mới trong quy trình có kiểm soát.
- Có thể đòi hỏi migration, storage space, crash consistency, checksums và rollback.
- Cần bảo vệ plaintext trong pipeline, process memory, temp files, logs và backup.
- Nếu nghi plaintext đã bị đánh cắp, re-encrypt **không thu hồi được bản sao đã lộ**.

**Loại D — Rotate credential mở khóa LUKS/keyslot**

- Thay passphrase hoặc keyslot credential để mở cùng volume key, tùy thiết kế.
- Không đồng nghĩa rotate volume master key hoặc re-encrypt dữ liệu.
- Cần test credential mới trước khi retire cũ; có header/recovery key backup policy.

### 11.4. Bảng so sánh rotation

| Tình huống | Cần làm gì? | Điều không nên kết luận |
|---|---|---|
| KEK version cũ sắp hết lifecycle | Tạo/activate version mới, rewrap khi cần, giữ khả năng decrypt old | “Mọi data bytes đều đã mã hóa lại” |
| DEK của một tenant bị lộ | Cô lập, rotate DEK, re-encrypt affected datasets, điều tra truy cập | “Chỉ đổi KMS alias đã đủ” |
| LUKS passphrase nhân viên nghỉ việc | Thay credential/keyslot có kiểm soát và kiểm tra master key threat | “Passphrase rotation bảo vệ trước master key leak” |
| Key admin access bị chiếm quyền | Khóa/thu hồi principal, kiểm tra key-policy changes, audit key-use | “Không có key export nên không có data leak” |
| Cloud CMEK được disable | Đánh giá provider attach/read behavior, snapshot recovery, restore | “Mọi volume đã ngay lập tức thành unreadable ở RAM” |
| Backup cần restore sau 2 năm | Giữ old decrypt capability được quản lý đến hết retention | “Xóa old key giúp tiết kiệm là vô hại” |

### 11.5. Mẫu rotation plan

```yaml
# DOCUMENTATION MODEL — không phải KMS API hoặc manifest triển khai.
rotation_id: KEYROT-LAB-2027-001
dataset: "customer-profile"
environment: "lab"
current_key_ref: "kms://lab/key/app-data/v1"
target_key_ref: "kms://lab/key/app-data/v2"
strategy: "rewrap-DEK-and-new-writes"
owner: "team-platform"
security_reviewer: "team-security"
scope:
  - "volume-lab-a"
  - "snapshot-lab-a"
prechecks:
  - "backup-restore-tested"
  - "key-v2-permissions-reviewed"
  - "decrypt-old-record-test-passed"
  - "rollback-plan-reviewed"
postchecks:
  - "new-writes-use-v2"
  - "legacy-ciphertext-still-readable"
  - "key-use-audit-correct"
retire_v1_when: "all-dependent-data-migrated-and-retention-cleared"
```

Tên key/volume chỉ là fixture. Rewrap DEK/new writes **không** mô tả re-encrypt all old ciphertext; nếu dữ liệu thuộc key compromise scope, migration plan phải thay đổi tương ứng.

### 11.6. Rotation có thể cần zero-downtime, nhưng không mặc định

Một kế hoạch không gián đoạn thường:

1. Kiểm kê tất cả consumers/data records/volumes/snapshots/regions dùng key cũ.
2. Tạo key version mới và cập nhật IAM/grants.
3. Deploy code/driver hỗ trợ **đọc cả key cũ và mới**, ghi mới bằng key mới.
4. Canary test encrypt/decrypt và restore trên dữ liệu lab.
5. Rewrap hoặc background re-encrypt old data theo batch có checkpoint.
6. Giám sát KMS latency/errors, failed decrypt, app availability và storage usage.
7. Chỉ retire old key khi mọi data/snapshot/backup phụ thuộc được xử lý hoặc có policy giữ decrypt-only.
8. Kiểm tra tài liệu recovery sau hoàn tất.

Hạn chế KMS hoặc storage driver có thể buộc maintenance window. Không hứa zero-downtime khi chưa kiểm tra support của backend.

### 11.7. Thu hồi/disable key khi có sự cố

Disable KMS key có thể làm ngừng writes, mount, restore hoặc decrypt tùy nơi key được dùng và cache của provider/workload. Không dùng việc disable key như một “kill switch an toàn tuyệt đối” mà chưa có test; một volume đã mở hoặc dữ liệu đã được cache có thể vẫn readable trong một thời gian hoặc từ process có plaintext.

Phải phối hợp incident commander, application/DB owner, platform/KMS team và backup operator; cân nhắc containment, forensic preservation và business continuity.

### 11.8. Crypto-erasure và giới hạn

*Cryptographic erasure* là cách làm cho ciphertext không thể giải mã bằng việc xóa hoặc vô hiệu hóa khóa theo một mô hình được kiểm chứng. Nó chỉ có ý nghĩa nếu:

- **Mọi** bản sao dữ liệu trong scope đều thực sự được mã hóa dưới key bị hủy/không còn recover được.
- Không có plaintext export, log, cache, snapshot hoặc backup ngoài scope.
- Không còn key replicas, old key versions, escrow/recovery copies hoặc previously unwrapped DEKs.
- Có quy trình xóa/disable được provider xác nhận, bao gồm độ trễ propagations/retention.
- Không vi phạm retention/legal hold và disaster recovery obligations.

Chỉ xóa key alias, xóa Kubernetes Secret hoặc tắt app **không tự chứng minh crypto-erasure**. Nếu key là KEK chung cho nhiều datasets, hủy key có thể làm mất cả dữ liệu không thuộc phạm vi cần xóa.

## 12. Backup, snapshot, replication và disaster recovery

### 12.1. Backup encrypted không có nghĩa restore được

Một backup bảo mật phải đáp ứng **confidentiality, integrity và recoverability**. Nếu ciphertext còn nhưng KMS key bị hủy, account bị khóa hoặc region chứa key không khả dụng, dữ liệu có thể không thể khôi phục.

Các câu hỏi:

- Snapshot encrypted bằng key nào; key còn active/decrypt-only không?
- Backup pipeline có xuất plaintext tạm ra disk hoặc logs?
- Key policies có cho restore identity ở region/account DR không?
- Old key versions được giữ bao lâu so với backup retention?
- Có immutable backup chống ransomware/delete không?
- Có test restore độc lập theo RPO/RTO và data validation?

### 12.2. Luồng backup tham chiếu

```mermaid
flowchart LR
  DB["Database on encrypted PVC"]
  SNAP["Encrypted snapshot/backup"]
  REPL["Replica store / second region"]
  KMS1["Primary KMS key"]
  KMS2["DR-region key + grants"]
  REST["Isolated restore validation"]
  DB --> SNAP --> REPL --> REST
  KMS1 --> SNAP
  KMS2 --> REPL
  KMS2 --> REST
```

Một provider có thể hỗ trợ copy encrypted snapshot với re-encryption key ở region/account đích; provider khác có quy tắc khác. Sơ đồ mô tả **các điểm kiểm soát**, không phải cam kết tính năng của mọi backend.

### 12.3. Kiểm soát bản sao và export

| Bản sao | Lỗ hổng thường gặp | Kiểm soát |
|---|---|---|
| Local snapshot | Snapshot kế thừa key/shared privilege quá rộng | Snapshot IAM, encryption/key identity, retention |
| Cross-region copy | Không có key/grant ở region đích | Per-region KMS policy và restore test |
| DB dump | Dump plaintext vào temporary disk | Encrypted output/path, protected pipeline, cleanup |
| Log archive | Logs chứa token/PII, bucket mặc định public | Redaction, SSE/CMEK, access policy, retention |
| Developer export | Prod data copy về laptop không mã hóa | Data masking, DLP, access controls, policy |
| CI artifact | Test fixtures/data snapshots tồn tại lâu | Sanitization, encryption, deletion policy |
| ETL/data lake | File trung gian mất owner/key lineage | Per-dataset KMS context, access audit |

### 12.4. RPO/RTO đi cùng khóa

Giả sử DB backup có RPO 15 phút, RTO 4 giờ nhưng KMS admin approval mất 8 giờ. Về mặt kỹ thuật backup có thể đúng, nhưng **mục tiêu phục hồi toàn hệ thống không đạt**. Phải đưa key acquisition/authorization, KMS endpoint, IAM, network và operator availability vào bài kiểm tra DR.

### 12.5. Diễn tập khôi phục

Trong môi trường lab được phép:

1. Tạo/nhận backup giả, không có dữ liệu sản xuất.
2. Xác nhận snapshot/backup encrypted theo metadata từ backend.
3. Đảm bảo restore identity có permissions chỉ cho DR scope.
4. Restore vào namespace/account/region cô lập theo tài liệu provider.
5. Kiểm tra checksums/integrity và app có đọc được data đúng schema.
6. Ghi thời gian, KMS audit events và key versions thực được dùng.
7. Xóa tài nguyên lab bằng change process đúng owner (không xóa resource production).

Lab bài này không yêu cầu thao tác thực trên storage backend; bảng kiểm tra có thể thực hiện dạng tabletop nếu không có sandbox.

### 12.6. Không cho attacker xóa cả khóa lẫn backup

Nếu một principal có đồng thời quyền xóa volume, xóa backups và schedule key deletion, ransomware hoặc insider có thể tạo data loss không thể phục hồi. Tách các quyền:

- Application identity chỉ cần read/write data và key-use operations.
- Backup service tạo/đọc backup, không xóa key.
- KMS admin có quyền quản lý key nhưng cần approval và audit cho disable/delete.
- Security auditor có quyền read logs, không decrypt/delete.
- Break-glass có MFA, approval và nhật ký bất biến.

### 12.7. Giữ đủ thời gian để decrypt dữ liệu lịch sử

Một key version được retire khỏi **encryption mới** không nhất thiết được xóa ngay. Nó có thể cần cho:

- Backup chưa hết retention.
- Snapshot không được rewrapped.
- Data cũ chưa được re-encrypt.
- Legal hold hoặc forensic evidence.
- Cross-region DR copy có key mapping khác.

Key retention phải được thiết kế theo **data retention**, không chỉ lịch rotation 90 ngày hoặc một con số mặc định.

## 13. Secrets, identity và đường đi của khóa vào workload

### 13.1. Những chỗ không được giữ plaintext key

| Nơi | Rủi ro |
|---|---|
| Git repository / Compose YAML | Lộ qua clone, history, PR/fork |
| Dockerfile `ARG`/`ENV`/`RUN` | Lộ qua layers, history, build cache, logs |
| Container image label | Có thể được inspect bởi registry pull user |
| Kubernetes ConfigMap | Không thiết kế để lưu secret; Base64 cũng không cứu được |
| CI variable xuất ra logs | Secret bị sao chép tới log collector |
| Named volume cùng ciphertext | Nếu lưu raw DEK bên cạnh ciphertext, mất key separation |
| App exception/crash report | Key/token/record plaintext có thể xuất hiện |
| Shell history/CLI argument | Process argv hoặc history bị đọc |
| Development laptop | Không có chính sách disk encryption/MDM/retention phù hợp |

**Wrapped DEK** được thiết kế để lưu gần ciphertext theo envelope-encryption format có thể phù hợp, vì nó cần KMS KEK để unwrap. **Plaintext DEK/KEK** thì không.

### 13.2. Mô hình cấp quyền KMS cho ứng dụng

```text
Pod with service account identity
   |
   | identity federation / short-lived credential
   v
KMS policy verifies principal, key and context
   |
   | returns authorized cryptographic result
   v
Application AEAD decrypts only needed records
   |
   v
Plaintext held briefly, avoid logs/exports
```

Tối ưu hóa thời gian plaintext DEK ở memory theo thư viện/KMS provider, nhưng không tự tin rằng zeroization luôn khả thi trong runtime có garbage collector. Mục tiêu là giảm quyền, vòng đời và bề mặt rò rỉ; không tuyên bố không thể memory dump.

### 13.3. Kubernetes ServiceAccount và node identity

Tùy cloud/cluster, có thể dùng identity federation để Pod gọi KMS theo namespace/service account hoặc node identity. Phải kiểm tra ai thật sự nhận quyền:

- Node/CSI driver cần KMS rights cho attach/provision encrypted disks, nhưng ứng dụng Pod có thể **không** cần KMS decrypt permission nếu backend giải mã dữ liệu trước khi mount.
- Ứng dụng dùng field-level encryption mới cần KMS cryptographic operations trực tiếp.
- Không cấp mọi Pods trên node cùng broad node KMS role chỉ vì tiện.
- Giới hạn `automountServiceAccountToken` nếu Pod không dùng Kubernetes API.
- Admission/RBAC tránh Pod lạ mượn service account có quyền decrypt.

### 13.4. Secret manager cho credentials, KMS cho cryptographic keys

Một hệ thống có thể cần:

- Secret manager lưu database password, API token và credential cấp ngắn hạn.
- KMS/HSM quản lý KEK và API wrapping/unwrapping hoặc encrypt/decrypt.
- Storage backend mã hóa PVC bằng service-specific data keys.
- App dùng SDK tạo DEK và record-level encryption cho dữ liệu đặc biệt.

Không dùng Kubernetes Secret chứa raw KMS master key để “tiện mount” cho mọi workload. Nếu ứng dụng phải đọc secret, hạn chế scope, rotation và audit; encryption at rest của Kubernetes không thay workload RBAC.

### 13.5. Không gửi plaintext data keys qua network không kiểm soát

KMS API phải được gọi qua TLS và endpoint/service identity đúng, thường với SDK được provider duy trì. Không gọi một script HTTP tự viết trả raw key qua log hoặc environment. Nếu app cần plaintext DEK từ KMS GenerateDataKey, xử lý trong memory, tránh serialization vào logs/cache và minimize thời gian sử dụng.

### 13.6. Token, key và certificate là ba loại khác nhau

- Token là credential để truy cập API; rotate/revoke theo issuer/access policy.
- Symmetric data key bảo vệ ciphertext; mất key có thể mất data, lộ key có thể lộ nhiều bản sao.
- TLS private key/certificate bảo vệ transport identity; rotation theo PKI/TLS policy.

Một “rotation job” không nên dùng một quy trình duy nhất để xóa tất cả. Mỗi loại có semantics, backup và recovery khác nhau.

### 13.7. Key use cần audit nhưng không log key

Ghi:

- Principal/workload identity.
- Key ID/version, operation, timestamp, region.
- Encryption context đã được phân loại không nhạy cảm.
- Source service/cluster/namespace/CI run nếu có.
- Allow/deny, latency/error rates và correlation ID.

Không ghi raw key bytes, plaintext DEK, decrypted data, secret value hay toàn bộ request body chứa PII. Một số KMS audit logs có thể không ghi đầy đủ cryptographic activity tùy provider/config; cần kiểm tra phạm vi và retention.

## 14. Kiểm chứng mã hóa: trạng thái phải dựa vào bằng chứng

### 14.1. Ba mức bảo đảm cần phân biệt

| Mức | Nội dung xác minh | Có thể kết luận gì? |
|---|---|---|
| **Declared** | YAML/StorageClass/Compose/config ghi `encryption` hoặc key reference | Có ý định/mẫu cấu hình; **chưa chứng minh** backend đã mã hóa |
| **Provisioned/attested** | Backend API xác nhận actual volume/object/snapshot encrypted + key ID, đúng resource | Đã có bằng chứng trạng thái mã hóa tại storage |
| **Operationally verified** | IAM/KMS policy, consumer access, restore, key rotation và failure-mode test trong lab | Hệ thống đáp ứng một tập yêu cầu bảo mật/vận hành đã kiểm tra |

Không có mức nào chứng minh mã hóa sẽ chặn RCE trong app khi filesystem đã mount. Luôn gắn claim với **phạm vi, key, đối thủ và thời điểm**.

### 14.2. Bằng chứng tối thiểu cho encrypted Docker volume

- Docker project, service, volume name/driver và host mount path.
- `docker volume inspect` (chọn fields cần, không in config/auth) trong lab khi được cấp.
- Host filesystem/block mapping hoặc encrypted backend attestation do platform owner cung cấp.
- Key identifier/owner (không raw key), phương thức unlock và trạng thái backup header/recovery.
- Quyền filesystem, mount read-only/RW và process UID.
- Node disk/swap/log storage paths có được bao phủ không.
- Snapshot/backup encryption và restore test.
- Preflight fail-closed khi encrypted mount chưa sẵn sàng.

### 14.3. Bằng chứng tối thiểu cho encrypted Kubernetes PVC

- Cluster/namespace, PVC, PV, StorageClass, CSI driver và version.
- Actual backend volume ID và encrypted state từ provider API/console có audit.
- KMS key reference/region/grants và identity của CSI controller/node.
- Volume mount identity/permissions, Pod security context.
- Snapshot/clone/replica encryption state, DR key mapping.
- Backup/restore evidence, RPO/RTO và alerts.
- Control plane/etcd Secrets encryption được đánh giá **riêng**.

### 14.4. Evidence về key lifecycle

```text
DATASET_ID: <non-sensitive identifier>
STORAGE_RESOURCE: <volume/PVC/bucket identifier>
CLASSIFICATION: <internal/confidential/restricted>
ENCRYPTION_LAYER: <block/filesystem/DB/app/object>
ALGORITHM/MODE: <from provider documentation/attestation>
KEY_REFERENCE: <non-secret KMS key ID/version>
KEY_OWNER: <team>
AUTHORIZED_PRINCIPALS: <role identifiers>
ROTATION_STRATEGY: <key/DEK/rewrap/re-encrypt>
LAST_REVIEW: <timestamp>
BACKUP_ENCRYPTION: <verified/unknown/failed>
RESTORE_TEST: <date/result>
EXCEPTIONS: <ID/owner/expiry>
```

Không upload encryption provider config có plaintext keys, KMS tokens hoặc raw backup data làm bằng chứng. Chỉ lưu metadata/redacted audit links theo quyền nội bộ.

### 14.5. Fail-closed conditions

Nếu workload lưu dữ liệu restricted và policy yêu cầu encryption:

- Không biết StorageClass/backend có mã hóa → `ENCRYPTION_UNVERIFIED`, không suy PASS.
- KMS key reference sai hoặc key disabled → chặn tạo/attach/writes theo failure mode được review.
- Snapshot tạo plaintext ngoài ý muốn → chặn export/replication, điều tra và xử lý bản copy.
- Encrypted host mount không sẵn sàng → không cho Docker ghi vào underlying plaintext path.
- Backup encrypted nhưng không restore được do key policy → `DR_FAILED`, không coi compliance PASS.
- Secret encryption của API server chưa được xác minh → `CONTROL_PLANE_ENCRYPTION_UNKNOWN`.

### 14.6. Phân biệt kiểm tra quyền truy cập và kiểm tra mã hóa

Một Pod không đọc được file vì `Permission denied` có thể do Unix permission, SELinux hoặc RBAC, **không chứng minh ciphertext**. Một volume đã mã hóa nhưng app UID đọc được file là hành vi bình thường sau khi mount. Cần cả **backend encryption evidence** và **runtime access checks**.

## 15. CI/CD, policy-as-code và continuous compliance

### 15.1. Kiểm tra ở đúng tầng

```mermaid
flowchart TD
  SRC["Source/IaC + data classification"]
  POL["Static policy checks"]
  BUILD["Build image + SBOM + scan"]
  PROV["Provision encrypted storage + backend evidence"]
  KEY["KMS key-use policy + identity"]
  RUN["Staging mount/app/restore tests"]
  GATE{"Security and DR gates pass?"}
  PROD["Approved deployment"]
  MON["Audit, anomaly detection and drift"]
  SRC --> POL --> BUILD --> PROV --> KEY --> RUN --> GATE
  GATE -->|"Yes"| PROD --> MON
  GATE -->|"No"| SRC
```

Static policy có thể kiểm tra PVC có `storageClassName` thuộc allowlist hoặc Compose dùng path được cấp, nhưng không thể tự xác minh backend mã hóa. Vì vậy cần **reconciliation với provider attestation** sau provisioning.

### 15.2. Policy checks theo loại dữ liệu

| Policy ID | Đối tượng | Kiểm tra | Thất bại khi |
|---|---|---|---|
| STORAGE-001 | Docker persistent path | Path nằm trên encrypted backend đã attested | Chỉ là directory plaintext hoặc không có evidence |
| STORAGE-002 | K8s PVC | StorageClass approved + actual PV/backend encrypted | Chỉ tên StorageClass, không có backend status |
| STORAGE-003 | K8s Secrets | API server/etcd encryption + RBAC/access | Chỉ Base64, encryption chưa bật/unknown |
| STORAGE-004 | KMS keys | Owner, least privilege, key state, audit | Key admin+data admin chung không review, broad decrypt |
| STORAGE-005 | Backup/snapshot | Encrypted copies + independent restore test | Backup plaintext/unknown hoặc restore fail |
| STORAGE-006 | App runtime | Không hardcode keys, non-root, mounts scoped | Key ở Dockerfile/env/log, privileged không cần |
| STORAGE-007 | DR | Key access và restore đáp ứng RPO/RTO | Key ở region mất, decrypt không được |
| STORAGE-008 | Rotation | Có plan và metadata key versions | Xóa old key trước khi rewrap/retention xong |
| STORAGE-009 | Ephemeral | Temp/log/cache/swap được kiểm kê | Sensitive data rơi vào uncontrolled plaintext |
| STORAGE-010 | Audit | Key-use anomalies, unauthorized access alerts | Không trace được decrypt/provision/delete |

Rule IDs là ví dụ nội bộ, không phải controls có sẵn trong Docker/Kubernetes. Tổ chức cần chuyển thành OPA/Conftest, admission policy, cloud configuration rules hoặc platform-specific checks đã kiểm thử.

### 15.3. Tách người phê duyệt

- Developer/app owner: xác định data fields, access path, latency và retention.
- Storage/platform owner: triển khai encrypted backend, CSI/host, snapshots và recovery.
- KMS/security owner: key policy, key lifecycle, audit và separation of duties.
- Compliance/data owner: classification, residency, retention/deletion.
- Release reviewer: kiểm tra evidence và exceptions trước promotion.

Một PR tự khai “encrypted: true” không thể tự phê duyệt backend evidence nếu người viết PR cũng quản trị các controls không có review độc lập.

### 15.4. Những thay đổi cần đánh giá lại

- PVC được clone, rescheduled, migrated sang StorageClass/zone/region mới.
- Docker volume moved khỏi encrypted host mount.
- Object storage bucket policy/replication/retention thay đổi.
- KMS key alias target, policy, principal hoặc service grant thay đổi.
- DB migration tạo file dump hoặc analytics export mới.
- CSI driver/cluster version upgrade.
- Thay đổi backup schedule, snapshot class hoặc DR region.
- App bật core dumps, debug logs hoặc cache local.

Continuous compliance cần so sánh **actual provider state** với approved baseline, không chỉ nguồn IaC/Git.

### 15.5. Các cảnh báo cần theo dõi

| Tín hiệu | Hướng xử lý |
|---|---|
| KMS decrypt spike/anomaly | Xác minh actor, key/context, data access pattern, incident nếu cần |
| Key disabled/pending deletion ngoài change | Escalate KMS owner, bảo vệ recovery và backups |
| PVC mới không encrypted | Block promotion, tìm mapping StorageClass/backend |
| Backup/restore thất bại | DR alert, sửa key grants/copy policy và test lại |
| New plaintext export | Xác định creator/path/retention, mã hóa/xử lý bản copy |
| Disk/tmpfs/swap growth | Capacity/inode/memory pressure, tránh data leak |
| Service mất quyền KMS sau rotation | Kiểm tra identity/grants, rollback có kiểm soát |
| Snapshot copied cross-account | Audit who/why, key and access policies |
| Secret printed to logs/CI | Revoke/rotate và incident investigation |
| Unknown encryption state | Chuyển `NEEDS_REVIEW`, không báo compliance 100% |

### 15.6. Tại sao không dùng compliance % duy nhất?

Một dashboard “100% encrypted PVCs” có thể bỏ qua log storage, DB exports và k8s Secrets. Nên tách:

- Persistent PVC/volume encryption coverage.
- Host ephemeral/log/swap encryption coverage.
- Backup/snapshot/replica encryption coverage.
- Application/TDE field encryption coverage (nếu yêu cầu).
- KMS key/identity-policy review coverage.
- Restore-test/DR readiness.
- Encryption unknown/unverified inventory.

**Không tính unknown = encrypted.** Đặt denominator rõ: theo volume, dataset, byte, workload hay bản sao.

## 16. Runbook review theo từng lớp

### 16.1. Bước 0 — phân loại dữ liệu

Trước khi mở ticket storage:

1. Xác định data owner và classification.
2. Vẽ data flow, nơi tạo plaintext và tất cả copies.
3. Chỉ rõ dữ liệu trong database, log, cache, export, backups, registry và object store.
4. Xác định retention, deletion/legal hold và residency.
5. Xác định ai có quyền đọc plaintext và ai cần chỉ thấy ciphertext.

### 16.2. Bước 1 — chọn encryption layer

| Mục tiêu | Lớp ưu tiên xem xét |
|---|---|
| Mất media hoặc raw snapshot | Encrypted block volume/LUKS/backend SSE |
| DB operator không nên đọc trường PII | Application/field encryption với key tách khỏi DB |
| Ngăn đọc file backup đã tải | Backup/object encryption và key separation |
| Bảo vệ Secret bytes trong etcd | API server Encryption at Rest + KMS, RBAC |
| Ngăn lộ qua network | TLS/mTLS và endpoint identity |
| Chống ransomware hoặc xóa data | Immutable/versioned backups, ACL, DR; **không chỉ encryption** |

### 16.3. Bước 2 — thiết kế key trust

- Khóa nằm ở KMS/HSM/TPM hay do host quản lý?
- Workload nào cần decrypt/unwrap trực tiếp?
- Có thể dùng backend-managed data keys để app không nhận disk key?
- Key use có context ràng buộc dataset/tenant/environment?
- Ai có quyền đổi policy/disable/delete và ai giám sát?
- Key version/rotation và backup retention có khớp?

### 16.4. Bước 3 — provision và kiểm chứng

- IaC/StorageClass/Compose xác định ý định.
- Backend API/storage owner cung cấp actual encrypted state.
- Host/pod mount kiểm chứng đúng volume/device.
- Key grants test bằng authorized workload trong sandbox.
- Negative test: unauthorized identity không thể dùng KMS key.
- Snapshot backup encryption và restore identity được test.
- Logs/audit không chứa keys/plaintext.

Negative tests **không yêu cầu phá dữ liệu production**, delete KMS key, chặn KMS API thật hoặc cố đọc secrets vượt quyền. Chỉ mô phỏng hoặc thử ở sandbox đã được phê duyệt.

### 16.5. Bước 4 — approve và deploy

```text
APPROVED only if:
  data scope and replicas inventoried
  encryption at rest attested for each required storage path
  key owner and authorized principals reviewed
  no plaintext DEK/KEK embedded in app/image/log
  recovery key/version retention documented
  backups encrypted and restore tested as required
  exception owner/expiry explicit if something remains unknown
```

### 16.6. Bước 5 — theo dõi và rà soát lại

Theo dõi inventory drift, KMS audit, key expiration/disable, new snapshots, backend migration, data exports và restore test. Tái đánh giá khi có thay đổi lớn trong image, cluster/CSI, host kernel, storage provider, KMS policy hoặc data classification.

## 17. Lab A — Kiểm tra Docker storage **không phá hủy**

### 17.1. Điều kiện

Lab này dành cho **VM Linux/Docker sandbox được cấp phép** mà platform owner đã tạo trước:

- Một encrypted mount path, ví dụ `/srv/secure/app-data`.
- Một Docker container/volume phục vụ demo nếu có; không bắt buộc.
- Account chỉ có quyền quan sát phù hợp.
- Dữ liệu thử nghiệm giả, không chứa secrets/PII thật.

**Không yêu cầu** tạo partition, mount device, format LUKS, chạy container đặc quyền, chỉnh KMS hoặc xóa volume. Nếu không có sandbox, hoàn thành phần bảng phân tích bằng metadata giả định.

### 17.2. Bước A1 — Xác định storage topology

Trong VM lab, đọc metadata:

```bash
# Chỉ đọc filesystem mapping.
findmnt -T /srv/secure/app-data -o TARGET,SOURCE,FSTYPE,OPTIONS
lsblk -o NAME,TYPE,FSTYPE,MOUNTPOINTS
```

Ghi lại:

| Trường | Ví dụ dữ liệu cần ghi |
|---|---|
| Host path | `/srv/secure/app-data` |
| Mounted filesystem source | Tên mapper/device từ output lab |
| Filesystem type | ext4/xfs/... |
| Volume driver | Docker local/plugin/backend |
| Encryption evidence | Attestation của platform owner hoặc mapping đã xác minh |
| Key management owner | Platform/KMS owner; không ghi passphrase |
| Unlock failure behavior | Service fail closed hay ghi nhầm plaintext path? |

**Nhận định:** `FSTYPE=ext4` không có nghĩa “không mã hóa”; ext4 có thể nằm trên dm-crypt. Ngược lại, thấy directory có tên `secure` không có giá trị chứng minh. Cần kết hợp mapping đúng với bằng chứng quản trị.

### 17.3. Bước A2 — Xem Docker volume metadata (nếu đã được tạo)

```bash
# Chỉ khi lab đã có volume tên chính xác do platform owner cung cấp.
docker volume inspect LAB_VOLUME_NAME
```

Lệnh chỉ đọc metadata của một volume đã tồn tại. Có thể trả tên driver, mountpoint, labels/options. **Không suy** volume encrypted từ tên hoặc labels. Phải đối chiếu mountpoint/backend encryption state. Không chạy `docker volume create` nếu lab chưa có volume; không dùng `docker volume rm` hoặc `docker compose down -v`.

### 17.4. Bước A3 — Review Compose trước khi triển khai

Người học tự sao chép manifest ở mục 7.3 vào thư mục lab riêng sau khi thay digest placeholder bằng một digest **dummy phù hợp môi trường validation** hoặc chỉ review bằng mắt. Chỉ sử dụng lệnh sau với file không chứa credential và cú pháp hợp lệ:

```bash
docker compose -f compose.storage.lab.yaml config --quiet
```

Đây là syntax validation, không tạo container. Nếu fail vì image reference chưa được thay hoặc Compose version khác, ghi rõ nguyên nhân; không “fix” bằng cách dùng image không tin cậy hoặc nâng quyền host.

### 17.5. Bước A4 — Checklist các đường thoát dữ liệu

Với ứng dụng dùng encrypted bind mount:

- [ ] Writable layer của container cũng nằm trên encrypted host disk hoặc không lưu data nhạy cảm?
- [ ] App logs/crash dumps không chứa plaintext PII/token?
- [ ] `/tmp` có tmpfs, size/memory policy và swap/core dump controls?
- [ ] Named volume khác được kiểm kê?
- [ ] Backup/export ở encrypted destination và có restore test?
- [ ] Host bind source fail closed nếu encrypted mount chưa sẵn sàng?
- [ ] Docker socket không được mount vào app?
- [ ] Process UID/GID và directory permissions phù hợp?

### 17.6. Bài thử âm tính bằng phân tích, không phá thiết bị

**Tình huống:** Encrypted mount không sẵn sàng sau reboot; `/srv/secure/app-data` vẫn tồn tại là directory trên host root filesystem.

Yêu cầu học viên viết preflight rule:

```text
IF expected host storage mapping cannot be verified:
    BLOCK container start
    alert platform owner
    DO NOT create/write application data to fallback path
ELSE:
    allow staging smoke test
```

Không cố ý unmount encrypted filesystem trên production để thử. Có thể mô phỏng bằng hai báo cáo `findmnt` giả định.

### 17.7. Bằng chứng nộp

1. Data flow và host mount topology đã redacted.
2. Bảng coverage của container layer, logs, tmpfs, volume và backup.
3. Cảnh báo về key access/host root/docker.sock.
4. Một quyết định `PASS`/`NEEDS_REVIEW`/`BLOCK` có lý do.
5. Mô tả kiểm tra có thể thực hiện trên staging nếu lab được cấp quyền.

## 18. Lab B — Review Kubernetes PVC/CSI và encryption-at-rest

### 18.1. Điều kiện

Chỉ dùng namespace lab và quyền **read-only** được cấp. Không tạo/sửa PV/PVC, không xóa StorageClass, không truy cập etcd trực tiếp, không đọc giá trị Secrets hoặc disable KMS key.

Giả định platform cung cấp:

```text
Cluster: training-cluster
Namespace: storage-lab
PVC: app-data
StorageClass: encrypted-gold
CSI driver: do platform owner xác nhận
Backend encrypted volume: cần xác minh bằng attestation
```

Các tên chỉ là ví dụ. Nếu không có cluster lab, dùng manifest mẫu mục 8 và bảng dữ liệu giả định.

### 18.2. Bước B1 — Quan sát resource metadata

Trong một kubeconfig chỉ có quyền lab:

```bash
kubectl get pvc app-data -n storage-lab -o wide
kubectl get storageclass encrypted-gold -o yaml
kubectl get pods -n storage-lab -o wide
```

Output StorageClass có thể chứa internal names/URLs/secret references (thường không phải secret values), nên xử lý như infrastructure metadata và không đăng công khai.

Nếu thiếu quyền đọc StorageClass, xin sanitized output từ platform owner; không nâng RBAC. Một PVC `Bound` hoặc StorageClass tên encrypted không đủ xác minh mã hóa.

### 18.3. Bước B2 — Ghép PVC với PV và backend

Trong bảng review:

| Thành phần | Giá trị cần xác minh | Nguồn evidence |
|---|---|---|
| PVC | Namespace/name, StorageClass, requested size, phase | Kubernetes API |
| PV | PV name, volume handle, CSI driver, reclaim policy | Kubernetes API/metadata được cấp |
| Backend | Actual volume ID, encryption state | Cloud/storage API hoặc platform attestation |
| KMS | Key ID, region, state, service identity/grants | KMS owner/policy evidence |
| Snapshot | Snapshot class, copies, encryption/key | CSI/backend documentation + attestation |
| Runtime | Pod service account, volumeMount, UID/GID | Pod spec/approved audit |
| Backup/DR | Encryption, restore test, retention | Backup operator evidence |

Không dùng `kubectl get pv -o yaml` để dump toàn bộ tài nguyên cluster khi không cần; xin metadata cụ thể trong phạm vi lab. Một số PV có CSI secret references nhưng không chứa actual secret values; vẫn cần hạn chế chia sẻ.

### 18.4. Bước B3 — Phân biệt Secret encryption

Yêu cầu platform owner cung cấp trạng thái:

```text
Kubernetes Secrets at-rest:
  API server encryption enabled: YES / NO / UNKNOWN
  Provider type: <sanitized>
  Existing objects migrated: YES / NO / UNKNOWN
  etcd backups encrypted: YES / NO / UNKNOWN
  KMS recovery/restore tested: YES / NO / UNKNOWN
```

Một đáp án `YES` với `Encrypted PVC` **không tự suy ra** `Secrets at-rest YES`. Nếu platform owner không thể cung cấp evidence, đánh dấu UNKNOWN, không tự kiểm tra bằng cách export mọi Secret.

### 18.5. Bước B4 — Coverage theo data path

Cho service giả định có:

- Database files trên PVC.
- Cache ở `emptyDir` disk-backed.
- Temp secret ở `emptyDir.medium: Memory`.
- Container logs ở node disk và remote log collector.
- Backup trên object store ở region thứ hai.

Lập bảng:

| Data path | Encryption layer | Key owner | Copy/backup | Status |
|---|---|---|---|---|
| PVC DB | Backend/CSI | ... | Snapshot | Verified / Unknown |
| emptyDir disk | Node disk | ... | Không | Verified / Unknown |
| tmpfs | RAM; xem swap/dump | ... | Không | Needs review |
| Logs node | Host/storage/log driver | ... | Remote logs | Verified / Unknown |
| Object backup | SSE/CMEK/client-side | ... | Replica | Verified / Unknown |

### 18.6. Bước B5 — Failure-mode tabletop

Với dữ liệu **giả định**, hãy mô tả:

1. CSI controller không có quyền use key → PVC provision/attach có thể fail theo backend behavior.
2. KMS region outage → volume attach/recovery có thể bị ảnh hưởng.
3. Backup ở region B nhưng key chỉ ở region A → DR có thể không đạt.
4. Pod chạy `runAsUser` non-root nhưng PVC owner không cho ghi → permission denied, không phải encryption failure.
5. Snapshot clone vào cluster khác không có key grant → restore error có thể là **đúng access policy**.

Không gây các lỗi này trên production; dùng expected results từ tài liệu provider, lab isolated test hoặc tabletop.

### 18.7. Điều kiện PASS

PASS chỉ khi:

- PVC→PV→backend volume mapping đã đối chiếu.
- Backend encrypted state có evidence độc lập.
- KMS key ID/authorization đúng scope và có audit.
- Data copies/logs/backup được bao phủ hoặc có exception.
- Restore test/DR requirements đạt.
- Runtime Pod mount/access controls được review.
- Kubernetes Secrets/etcd encryption được đánh giá riêng.

## 19. Lab C — Kiểm tra coverage bằng dữ liệu tổng hợp và Python

### 19.1. Mục tiêu

Lab này kiểm tra **metadata review**, không thực hiện mã hóa hoặc gọi cloud API. Nó giúp người học không nhầm:

- `encryption: verified` là một **trạng thái được khai báo trong fixture**, phải có backend evidence thật khi áp production.
- `unknown` không phải true/yes.
- Backup có encryption nhưng chưa restore test vẫn là điểm chưa đạt.
- Key reference và owner không được để trống.

Người học có thể chạy Python 3 standard library trên máy lab cá nhân, hoặc làm thủ công. **Không dùng secrets thật**, không kết nối registry, KMS, Docker, Kubernetes hoặc network.

### 19.2. Fixture

| Asset | Classification | Encryption | Key ref | Backup | Restore |
|---|---|---|---|---|---|
| db-pvc | Sensitive | Verified (giả định) | Có | Encrypted | Tested |
| db-export | Sensitive | None | Không | Không yêu cầu | Không yêu cầu |
| node-logs | Sensitive | Unknown | Không | Không yêu cầu | Không yêu cầu |
| db-snapshot | Sensitive | Verified (giả định) | Có | Encrypted | **Chưa test** |
| old-archive | Restricted | Verified (giả định) | **Thiếu** | **Chưa xác minh** | **Chưa test** |

### 19.3. Script kiểm tra metadata (chỉ dùng standard library)

Lưu đoạn dưới thành `storage_review_lab.py` trong thư mục lab riêng, không phải thư mục bài học:

```python
#!/usr/bin/env python3
"""Fixture tổng hợp: KHÔNG mã hóa dữ liệu, KHÔNG gọi KMS, KHÔNG đọc disk."""

ASSETS = [
    dict(id="db-pvc", classification="sensitive",
         encryption="verified", key_ref="kms://lab/db-key",
         owner="platform", backup_required=True,
         backup_encrypted=True, restore_tested=True),
    dict(id="db-export", classification="sensitive",
         encryption="none", key_ref="", owner="app",
         backup_required=False,
         backup_encrypted=False, restore_tested=False),
    dict(id="node-logs", classification="sensitive",
         encryption="unknown", key_ref="", owner="platform",
         backup_required=False,
         backup_encrypted=False, restore_tested=False),
    dict(id="db-snapshot", classification="sensitive",
         encryption="verified", key_ref="kms://lab/db-key",
         owner="backup", backup_required=True,
         backup_encrypted=True, restore_tested=False),
    dict(id="old-archive", classification="restricted",
         encryption="verified", key_ref="", owner="",
         backup_required=True,
         backup_encrypted=False, restore_tested=False),
]

def assess(asset):
    problems = []
    if not asset["owner"]:
        problems.append("OWNER_MISSING")
    if asset["encryption"] == "none":
        problems.append("ENCRYPTION_DISABLED")
    elif asset["encryption"] != "verified":
        problems.append("ENCRYPTION_UNVERIFIED")
    elif not asset["key_ref"]:
        problems.append("KEY_REFERENCE_MISSING")
    if asset["backup_required"]:
        if not asset["backup_encrypted"]:
            problems.append("BACKUP_NOT_ENCRYPTED")
        if not asset["restore_tested"]:
            problems.append("RESTORE_NOT_TESTED")
    return problems

findings = {asset["id"]: assess(asset) for asset in ASSETS}
for asset_id, rules in findings.items():
    print(asset_id, "=>", ",".join(rules) or "METADATA_PASS")

assert findings["db-pvc"] == []
assert findings["db-export"] == ["ENCRYPTION_DISABLED"]
assert findings["node-logs"] == ["ENCRYPTION_UNVERIFIED"]
assert findings["db-snapshot"] == ["RESTORE_NOT_TESTED"]
assert findings["old-archive"] == [
    "OWNER_MISSING", "KEY_REFERENCE_MISSING",
    "BACKUP_NOT_ENCRYPTED", "RESTORE_NOT_TESTED",
]
assert sum(map(len, findings.values())) == 7
print("LAB PASS")
```

### 19.4. Kết quả kỳ vọng

| Asset | Kết quả |
|---|---|
| db-pvc | METADATA_PASS |
| db-export | ENCRYPTION_DISABLED |
| node-logs | ENCRYPTION_UNVERIFIED |
| db-snapshot | RESTORE_NOT_TESTED |
| old-archive | OWNER_MISSING, KEY_REFERENCE_MISSING, BACKUP_NOT_ENCRYPTED, RESTORE_NOT_TESTED |

Tổng cộng **7 flags** và dòng `LAB PASS`. Kết quả này chỉ xác minh các quy tắc trên fixture; script **không thể xác minh thực trạng encrypted volume**, không có chức năng KMS và không thay bên storage owner cung cấp evidence.

### 19.5. Negative tests

Người học có thể thay đổi **bản sao** script trong lab rồi sửa các expected assertions tương ứng:

1. Đổi `db-pvc.encryption` thành `unknown` → phải phát hiện ENCRYPTION_UNVERIFIED.
2. Thêm backup/restore test thành công cho db-snapshot → bỏ RESTORE_NOT_TESTED.
3. Điền owner cho old-archive → bỏ OWNER_MISSING, nhưng vẫn thiếu key/backup/recovery.
4. Đổi `old-archive.encryption` thành `none` → thay kiểm tra key ref bằng ENCRYPTION_DISABLED, không được báo METADATA_PASS.
5. Thêm một data export chứa PII nhưng không có encrypted destination → phải xác định scope và chặn trước khi upload.

### 19.6. Câu hỏi diễn giải

- Vì sao asset db-pvc có METADATA_PASS vẫn cần actual backend attestation?
- Tại sao encryption không tự chứng minh backup recoverability?
- Nếu đã hủy key cho old-archive, retention/legal hold và bản sao nào có thể vẫn tồn tại?
- Vì sao DB user có quyền query plaintext dù DB volume encrypted?
- Ai approve việc chuyển `ENCRYPTION_UNVERIFIED` sang `verified`, và dựa trên loại bằng chứng nào?

## 20. Lab D — Tabletop key rotation và incident không chạm dữ liệu thật

### 20.1. Bối cảnh

Một dịch vụ có ba loại dữ liệu:

```text
Dataset A: encrypted PVC / key reference K-A / production
Dataset B: object backups / key reference K-B / DR region
Dataset C: field-level encrypted PII / KEK K-C / DEKs per tenant
```

Team muốn thay K-C vì lo ngại một principal có quyền decrypt quá rộng, nhưng chưa phát hiện key bytes bị lộ. Đồng thời backup B chưa được kiểm thử restore gần đây.

### 20.2. Yêu cầu người học lập bảng

| Câu hỏi | Trả lời cần có |
|---|---|
| Mức độ sự cố | Misconfiguration/policy concern hay confirmed compromise? |
| Ai cần phối hợp? | KMS/security owner, app owner, storage/DR owner |
| Nguy cơ chính | Unauthorized decrypt, data exposure, DR failure |
| Xử lý trước | Thu hẹp principal grants, audit historical key use |
| Rotation strategy | KEK rewrap, new writes, hoặc full re-encryption theo compromise scope |
| Backup dependency | K-B và old K-C có cần cho recovery? |
| Canaries | Test encrypt/decrypt dữ liệu giả, restore isolated |
| Cutover | Dual-read/new-write hoặc maintenance path được duyệt |
| Audit evidence | Policy diff, grants, KMS operations, success/failure |
| Exit criteria | Không còn unauthorized key-use, data accessible/recoverable |

### 20.3. Không dùng disable/delete key làm bài test

Nếu muốn mô phỏng KMS outage, hãy dùng tabletop hoặc một **isolated lab key** có dữ liệu giả và được platform owner cấp. Không disable KMS production key, không khóa shared IAM principal hoặc thu hồi node grants đang phục vụ workloads thật.

### 20.4. Bài kiểm tra tình huống bất lợi

1. New KEK đã active nhưng old backup vẫn tham chiếu old key version.
2. Rewrap hoàn tất nhưng plaintext DEK cũ đã bị leak.
3. Object store backup encrypted, nhưng service DR không có KMS permission.
4. Một record encryption migration fail giữa chừng, app phải dual-read.
5. KMS audit log bị thiếu một số operations; đánh giá confidence và không tuyên bố “không ai decrypt”.
6. Key policy được sửa nhưng principal vẫn giữ cached credentials/session.

Với mỗi tình huống, nêu **evidence, owner, mitigation, recovery và điều kiện không được retire key**.

## 21. Incident response: mất khóa, lộ khóa và mất tính toàn vẹn dữ liệu

### 21.1. Phân biệt bốn loại sự cố

| Loại | Ví dụ | Tác động chính |
|---|---|---|
| **Key compromise** | Identity KMS decrypt bị lạm dụng, plaintext DEK lộ qua log | Confidentiality bị đe dọa; có thể cần re-encrypt và điều tra data access |
| **Key unavailability/loss** | KMS region outage, key bị delete/disable, keyslot recovery bị mất | Availability/recovery bị đe dọa, có thể mất data vĩnh viễn |
| **Plaintext data exposure** | DB export/backup/log không mã hóa bị tải xuống | Lộ dữ liệu dù key encryption không hỏng |
| **Storage integrity/destruction** | Attacker xóa volume/snapshot, ransomware trong mounted filesystem | Data tampering/availability, cần immutable backup và restore |

Một incident có thể thuộc nhiều loại. Ví dụ attacker có key-use permission, dùng nó đọc dữ liệu rồi xóa KMS key: vừa confidentiality vừa availability. Không sử dụng một playbook “rotate key” cho tất cả.

### 21.2. Quy trình chung trong 10 bước

1. **Phát hiện và xác nhận:** Từ audit, alerts, error rates, backup failures, data leak report hoặc key policy change.
2. **Đánh giá phạm vi:** Dataset, tenants, volume/PVC IDs, backup/snapshots, KMS key versions, affected workloads.
3. **Phân loại:** Lộ plaintext, lộ DEK/KEK, unauthorized decrypt API, KMS outage hay corruption.
4. **Containment:** Thu hẹp principal grants, tạm dừng export/replication không an toàn, cách ly job/identity bị compromise theo incident plan.
5. **Bảo toàn evidence:** Logs về key operations, storage access, IAM changes, image/pod IDs, timestamps và file/hash metadata; không ghi raw keys.
6. **Đánh giá khả năng phục hồi:** Key còn dùng để decrypt backups không, hệ thống có RPO/RTO khả thi không?
7. **Sửa nguyên nhân:** IAM least privilege, key policy, secret rotation, patch app/host/CSI, encryption coverage.
8. **Key/data migration nếu cần:** Rewrap, rotate DEK, re-encrypt affected datasets, xử lý plaintext copies theo policy.
9. **Xác minh:** New key operations đúng scope, old compromised access bị từ chối, dữ liệu đã re-encrypt/restore test đạt theo scope.
10. **Hậu kiểm:** Cập nhật incident report, compliance inventory, tests, alerts và retention/notification obligations.

### 21.3. Khi nghi principal `kms:Decrypt` bị lạm dụng

Không tự kết luận KEK material đã bị đánh cắp. Có thể attacker chỉ có **quyền gọi Decrypt**:

- Thu thập audit identity/key/context và request patterns.
- Xác định app/service nào đã dùng credential ấy.
- Kiểm tra ciphertext storage read permissions; attacker có cả hai quyền không?
- Thu hồi/giới hạn principal, session và federation trust theo policy.
- Xem key-use events có biểu hiện đọc trái phép không; log thiếu không chứng minh không có hành vi.
- Xem có phải rotate/re-encrypt key/data hay chỉ thu hồi permission, dựa trên evidence và threat model.

Nếu attacker đã có plaintext copies, key rotation **không làm các bản sao đã lộ biến mất**.

### 21.4. Khi plaintext DEK bị lộ

Một DEK đã lộ có thể decrypt ciphertext được mã hóa dưới DEK ấy, kể cả khi wrapped DEK sau đó đã được chuyển sang KEK mới. Vì vậy:

1. Xác định datasets/records/objects theo key ID/version.
2. Giới hạn quyền đọc ciphertext và khóa đường lộ.
3. Tạo DEK mới và re-encrypt affected data với nonce/AAD mới theo thư viện review.
4. Kiểm tra old ciphertext copies/snapshots/backups; nếu chúng vẫn lưu, attacker có thể tiếp tục đọc bản sao nếu đã lấy.
5. Cân nhắc data breach assessment và thông báo theo policy.
6. Retire old DEK chỉ sau khi xét recovery/retention/legal hold; đừng gây data loss vì xóa vội.

### 21.5. Khi mất hoặc disable key

- Xem key state, key deletion schedule, key replicas/grants và provider recovery window.
- Không tạo key mới cùng alias rồi nghĩ tự decrypt dữ liệu cũ; key material khác thường không thể thay thế old key.
- Kích hoạt DR theo process; key escrow/recovery phải có authorization/audit.
- Đánh giá volumes có đang mount hay app đã cache plaintext DEK; đừng suy dữ liệu sẽ luôn accessible.
- Bảo vệ snapshots/backups hiện có khỏi thao tác xóa trong lúc xử lý.
- Chỉ sửa key state/policy với owner/approver, tránh phá audit/forensic evidence.

### 21.6. Khi phát hiện snapshot/backup plaintext

Điều tra:

1. Snapshot/backup nào, storage location, version/replica và thời gian tạo.
2. Có bị đọc/tải/chia sẻ trái phép không; audit coverage ra sao?
3. Có bản plaintext local/temp/export khác không?
4. Ai có quyền truy cập bucket/volume đó và credential đã sử dụng?
5. Có thể tạo encrypted replacement và xử lý bản cũ theo retention/legal hold không?
6. Các pipeline có cần thay encryption settings/defaults, admission hoặc policy checks?

Nếu dữ liệu đã bị đánh cắp, mã hóa bản copy mới không sửa sự cố confidentiality của bản cũ.

### 21.7. Khi ransomware mã hóa lại dữ liệu trên encrypted volume

Disk encryption at rest không chặn malware/app có quyền filesystem **ghi ciphertext độc hại vào volume đã mở khóa**. Ưu tiên containment, revoke write access, bảo vệ immutable backup, xác minh integrity và restore ở môi trường cô lập. Không xóa volumes/snapshots theo cảm tính; cần incident commander và forensic retention.

### 21.8. Khi KMS outage gây production incident

- Xác định failure mode: service nào không attach/mount/read/write/restore được.
- Kiểm tra KMS regional availability, plugin/controller health, IAM token expiry, DNS/TLS.
- Ưu tiên fail-safe behavior không ghi plaintext sang một storage fallback không được duyệt.
- Không “chữa” bằng hardcoded key trong Dockerfile/Secret YAML hoặc disable encryption.
- Nếu provider hỗ trợ cross-region recovery, kích hoạt theo DR plan đã kiểm thử và đúng key grants.
- Giữ nguyên audit timeline, theo dõi recovery và kiểm tra data consistency sau khôi phục.

### 21.9. Post-incident evidence mẫu

```yaml
# MẪU BÁO CÁO KHÔNG CÓ KHÓA; KHÔNG PHẢI INCIDENT SCHEMA CHUẨN.
incident_id: STORAGE-LAB-IR-001
classification: "suspected-key-use-abuse"
affected_assets:
  - "dataset-a"
key_references:
  - "kms://lab/app-data-key"
scope_status: "under-investigation"
containment:
  - "restricted-suspect-principal"
  - "paused-unauthorized-data-export"
forensics:
  - "kms-audit-reference"
  - "storage-read-audit-reference"
remediation:
  - "review-key-policy"
  - "evaluate-dek-rotation"
recovery:
  restore_test: "pending"
owner: "security-incident-lead"
review_trigger: "new-evidence-or-key-policy-change"
```

Không đặt raw token/private key/DEK/backup plaintext trong incident record. Một case `under-investigation` cần owner, thời hạn và câu hỏi chưa giải quyết; không tự ghi `fixed` vì đã tắt một credential.

## 22. Mười bốn tình huống thực tế để phân tích

### Tình huống A — Named volume Docker được gọi là “encrypted”

Compose khai báo `volumes: db-data:`. Team kết luận đã mã hóa vì tên thư mục chứa chữ `secure`.

**Phân tích:** Tên volume và Docker `local` driver không tự cung cấp encryption. Cần xác định Docker data-root/backend thực và key policy.

**Xử lý:** Lấy volume metadata, host filesystem mapping và backend attestation. Nếu chưa xác minh, ghi `ENCRYPTION_UNVERIFIED`, không PASS.

### Tình huống B — LUKS mount chưa mở sau reboot

Host filesystem `/srv/secure/app-data` chưa mount; Docker start service và ghi vào directory trống trên host root partition.

**Phân tích:** Directory tồn tại không bảo đảm encrypted mount. Các file mới có thể nằm trên plaintext disk, gây rò rỉ.

**Xử lý:** Stop writes theo change plan, bảo vệ dữ liệu vừa ghi, xác minh mapping, bổ sung preflight fail-closed/systemd dependencies. Không tự chạy disk formatting/unmount trên production.

### Tình huống C — PVC mang tên encrypted-gold nhưng backend plaintext

Kubernetes Pod/PVC đều Running/Bound; cloud volume thực không bật encryption vì StorageClass parameter sai.

**Phân tích:** Kubernetes resources mô tả intent, không chứng minh backend implementation.

**Xử lý:** Kiểm tra CSI driver/version, StorageClass parameters và actual encrypted volume state; migration sang encrypted backend có backup/restore và rollout plan. Không sửa trong cluster production bằng cách xóa PVC.

### Tình huống D — K8s Secret Base64 bị coi là “encrypted”

Team giữ credentials trong Secret object Base64 và chưa bật API server Encryption at Rest.

**Phân tích:** Base64 không bảo mật; etcd có thể lưu bytes không mã hóa tùy provider config. Người có RBAC vẫn đọc Secret qua API kể cả khi bật encryption.

**Xử lý:** Bảo vệ RBAC, bật/configure encryption via platform change, migrate existing data theo tài liệu, test etcd backup/restore và rotate exposed secrets khi cần.

### Tình huống E — Key và encrypted backup nằm cùng bucket

Backup được mã hóa client-side nhưng raw DEK được lưu trong cùng object prefix với ciphertext, cùng IAM principal đọc cả hai.

**Phân tích:** Key separation thất bại; storage leak có thể cung cấp cả key và ciphertext.

**Xử lý:** Dùng envelope encryption với wrapped DEK và KEK/KMS policy riêng; hạn chế raw key exports, migrate backups theo kế hoạch.

### Tình huống F — Đã rotate KEK nhưng DEK cũ bị lộ

KMS rewrap thành công, dashboard báo rotation PASS. Forensics cho thấy plaintext DEK từng xuất hiện trong logs.

**Phân tích:** Rewrap không đổi ciphertext/data key. Attacker có DEK vẫn có thể giải mã bản ciphertext liên quan.

**Xử lý:** Xác định blast radius, rotate DEK + re-encrypt dữ liệu, kiểm tra snapshots/backups và breach assessment.

### Tình huống G — Encrypted PVC, plaintext database export

Database files lưu trên cloud encrypted PVC, nhưng nightly export viết `/tmp/customers.csv` vào node ephemeral disk không được mã hóa.

**Phân tích:** Encryption chỉ bao phủ một bản sao; export tạo điểm yếu mới.

**Xử lý:** Thay pipeline export sang encrypted staging/temp, restrict permissions, cleanup/retention, backup/object encryption, node disk policy và audit.

### Tình huống H — KMS key bị disable trước khi backup hết hạn

Một team xóa/disable old key version sau 90 ngày rotation, nhưng backup 1 năm cũ vẫn cần nó.

**Phân tích:** Lịch key rotation khác thời gian cần decrypt historical data. Restore có thể thất bại.

**Xử lý:** Kéo dài decrypt-only retention hoặc migrate/rewrap backups theo cơ chế provider, thực hiện restore test trước khi retire key.

### Tình huống I — Cloud snapshot sang region khác

Primary volume mã hóa bằng key ở region A. Snapshot được copy sang region B, nhưng DR account không được cấp key/grant phù hợp.

**Phân tích:** Metadata “encrypted” không chứng minh recoverability. Key/resource policy có thể khác ở region đích.

**Xử lý:** Kiểm tra encryption state/key mapping của snapshot copy và restore permissions; diễn tập DR trong account/region cô lập.

### Tình huống J — Pod ứng dụng có quyền decrypt mọi tenants

Ứng dụng field-level encryption dùng một service account có quyền KMS decrypt đối với KEK của mọi tenant.

**Phân tích:** Một RCE trong container có thể giải mã nhiều tenants; disk encryption vẫn không ngăn authorized decrypt.

**Xử lý:** Phân tách key/context/tenant identity, giới hạn decrypt grants và rate, audit, reduce plaintext lifetime, theo dõi anomaly.

### Tình huống K — Mã hóa ổ đĩa nhưng logs chứa password

Container DB/PVC encrypted, nhưng application logger vô tình ghi access token lên stdout. Remote log collector cho phép nhiều team đọc logs.

**Phân tích:** Một bản sao plaintext mới đã xuất hiện ngoài encrypted PVC; log encryption at rest không ngăn authorized readers nhìn thấy token.

**Xử lý:** Redact secrets trước logging, rotate token đã lộ, review log access/retention và alert for sensitive values.

### Tình huống L — `emptyDir.medium: Memory` bị hiểu là không có rủi ro at-rest

Một Pod lưu temp PII trên tmpfs nhưng node bật swap/hibernation/core dumps không được review.

**Phân tích:** tmpfs giảm disk files nhưng không đảm bảo mọi copy trong memory/swap/dumps biến mất hoặc được mã hóa.

**Xử lý:** Xem kernel/kubelet/runtime/swap policies, giới hạn tmpfs size, core dumps và lifecycle, tránh ghi sensitive payload vào logs.

### Tình huống M — Key-use audit tăng đột biến

Một service account gọi KMS Decrypt hàng nghìn lần vào thời điểm không có batch job. App vẫn chạy bình thường.

**Phân tích:** Có thể là cache bị vô hiệu, retry storm hoặc credential misuse. Không thể kết luận attacker chỉ từ một metric.

**Xử lý:** Xác minh actor, key/context, source workload, storage reads, deployment changes và incident indicators; thu hẹp quyền nếu nghi abuse.

### Tình huống N — Ransomware trên encrypted filesystem

Một container với RW access ghi đè dữ liệu quan trọng, dù volume được mã hóa đúng chuẩn và khóa nằm trong KMS.

**Phân tích:** Mã hóa at-rest không ngăn authorized writes/tampering. Cần access control, backup immutability và detection.

**Xử lý:** Cô lập workload, bảo vệ snapshots/forensics, dùng immutable backup restore và sửa quyền RW/least privilege, không chỉ thay encryption algorithm.

## 23. Bài tập tự đánh giá và ứng dụng

### Bài tập 1 — Lập data flow và xác định bản sao plaintext

Một API nhận ảnh khách hàng, lưu file tạm trong `/tmp`, ghi metadata vào Postgres PVC, tạo thumbnail trong Redis cache và backup sang object bucket.

Yêu cầu:

1. Vẽ sơ đồ data flow.
2. Đánh dấu nơi nào là plaintext/ciphertext trong từng giai đoạn.
3. Liệt kê tất cả storage surfaces: tmp, logs, DB, cache, backup, snapshots.
4. Chọn lớp mã hóa cho mỗi nơi và xác định key owner.
5. Nêu threat actor nào vẫn đọc được dữ liệu sau khi mount/decrypt.

**Gợi ý:** Không chỉ xem PVC; export và log paths có thể tạo bản sao ngoài phạm vi.

### Bài tập 2 — LUKS đã mở khóa thì ai đọc được?

Host có dm-crypt/LUKS2 volume đã mount ở `/srv/secure`. Một container bị chiếm quyền đọc file trong bind mount theo UID được cấp.

Phân tích:

- Disk encryption đã ngăn loại tấn công nào?
- Vì sao không chặn read trong container?
- Linux permissions/SELinux, read-only mount và app authorization hỗ trợ ra sao?
- Có cần app-level encryption để tách quyền DB/storage operator không?

### Bài tập 3 — Review Docker Compose storage

```yaml
services:
  db:
    image: example.invalid/db:latest
    privileged: true
    volumes:
      - "/srv/secure/db:/var/lib/database"
      - "/var/run/docker.sock:/var/run/docker.sock"
    environment:
      MASTER_KEY: "EXAMPLE_NOT_A_REAL_KEY"
volumes: {}
```

Hãy nêu ít nhất tám câu hỏi review. Phân biệt vấn đề image trust, privileged/socket, path encryption evidence, key exposure, rootfs/writable layer và backup. Không chạy mẫu này.

### Bài tập 4 — PVC Bound có phải encrypted không?

Một PVC tên `db-encrypted` đã Bound vào PV, nhưng không có provider encryption evidence.

Hãy lập checklist đối chiếu PVC/PV/CSI driver/backend volume/KMS key/region/driver version. Nêu những trạng thái có thể kết luận và vì sao chưa thể PASS.

### Bài tập 5 — StorageClass provider-specific

Một tổ chức có hai CSI drivers: cloud block storage và on-prem distributed storage. Cả hai dùng StorageClass có tên “encrypted”.

Hãy giải thích vì sao không copy cùng tham số `encrypted: true` một cách mù quáng. Nêu cách đọc driver documentation, verify actual backend state và tests cần làm.

### Bài tập 6 — K8s Secrets và etcd

Team khẳng định Secrets an toàn vì Base64 và PVC encrypted.

Yêu cầu:

- Giải thích sự khác nhau giữa Base64 và encryption.
- Mô tả API server EncryptionConfiguration/KMS concept.
- Vì sao RBAC, Pod mounting và Secret manager vẫn cần?
- Cần migration data cũ và restore test trong tình huống nào?
- Nêu cách lấy sanitized evidence mà không dump Secret values.

### Bài tập 7 — DEK và KEK

Thiết kế envelope encryption cho 1000 objects thuộc hai tenants:

- Ai sinh DEK? KEK nằm ở đâu?
- Wrapped DEK được lưu ở đâu, có được lưu cạnh ciphertext?
- Key identifier/nonce/AAD cần metadata nào?
- Cách hạn chế tenant A không decrypt dữ liệu tenant B?
- Nếu KEK được rotate nhưng DEK không đổi, ciphertext có đổi không?

### Bài tập 8 — Rewrap khác re-encrypt

Một team phát hiện plaintext DEK của dataset A bị leak, nhưng đã rotate KEK bằng KMS.

Hãy xác định:

1. Vì sao rủi ro còn tồn tại?
2. Cần xử lý datasets/snapshots/backups nào?
3. Khi nào cần re-encrypt và thay nonce/key version?
4. Vai trò của incident response và breach assessment?
5. Old keys có thể hủy ngay không nếu backup còn retention?

### Bài tập 9 — KMS IAM và data access

Storage admin đọc được object ciphertext nhưng không có quyền KMS decrypt. App workload có read ciphertext và decrypt permission.

Nêu rủi ro của từng actor, cách dùng encryption context/least privilege, audit và separation of duties. Giải thích vì sao “key không exportable” không chặn một principal có quyền Decrypt.

### Bài tập 10 — Thiết kế DR

DB backup encrypted ở region A, DR muốn restore ở region B. Hãy viết test plan xác minh:

- Backup encryption/key state.
- Cross-region snapshot copy semantics.
- Key grants ở region B.
- RPO/RTO bao gồm KMS availability.
- Integrity và app smoke tests sau restore.
- Không lộ plaintext trong restore staging/logs.

### Bài tập 11 — Crypto erasure

Một team muốn xóa dữ liệu khách hàng chỉ bằng cách xóa KMS key alias.

Hãy phản biện: key alias khác key material thế nào, old versions/replicas/backups nào còn, DEK có tồn tại bản sao không, ai cùng dùng KEK và legal hold/retention ảnh hưởng ra sao.

### Bài tập 12 — Node ephemeral storage và tmpfs

Một app chạy trên Kubernetes ghi temp PII vào `emptyDir`, logs trên node và upload vào bucket.

Thiết kế coverage matrix phân biệt disk-backed emptyDir, memory-backed emptyDir, swap, core dump, log collector và backup. Không dùng “emptyDir tự xóa sau Pod” làm lý do bỏ qua dữ liệu đã được copy.

### Bài tập 13 — Lab Python

Sử dụng fixture ở mục 19:

1. Chạy script chuẩn hoặc tính bằng tay để được 7 flags.
2. Chuyển db-pvc thành `unknown`, giải thích vì sao chưa PASS.
3. Đánh dấu db-snapshot restore tested, xác minh giảm một flag.
4. Bổ sung object export mới không encryption.
5. Nêu vì sao script không thay provider attestation thật.

### Bài tập 14 — Key compromise tabletop

Một audit alert cho thấy KMS Decrypt tăng bất thường, Pod service account bị dùng từ workload lạ. Hãy lập incident runbook: containment, logs, access graph, key/data blast radius, revocation, re-encryption decision, recovery và postmortem.

### Bài tập 15 — Phê duyệt trước triển khai

Bạn là security reviewer cho một hệ thống Compose + Kubernetes hybrid. Viết report gồm:

- Dataset classification/data flow.
- Docker encrypted mount mapping và fail-closed startup.
- PVC/CSI/backend encryption evidence.
- Kubernetes Secrets/etcd encryption và RBAC.
- DEK/KEK KMS access policy, rotation strategy.
- Snapshot/backup DR/RPO/RTO.
- Logs/ephemeral storage coverage.
- Exceptions có owner/expiry.
- Tiêu chí release PASS/BLOCK/NEEDS_REVIEW và post-deploy audit.

**Yêu cầu:** Không tuyên bố PASS chỉ từ tên encrypted volume/StorageClass hoặc trạng thái `Bound`. Mọi kết luận phải nêu evidence và giới hạn.

## 24. Checklist vận hành: dữ liệu, storage, khóa, phục hồi

Checklist này áp dụng **cho từng dataset và mọi bản sao**. Các mục “không áp dụng” phải có lý do; một item `UNKNOWN` không được tính như `PASS`.

### 24.1. Threat model và data flow

- [ ] Dataset owner, classification (public/internal/confidential/restricted) và retention đã xác định.
- [ ] Data flow chỉ ra nơi plaintext xuất hiện và nơi nó trở thành ciphertext.
- [ ] Đã kiểm kê primary DB/volume, logs, temp files, cache, exports, snapshots, backups, replicas, CI artifacts.
- [ ] Xác định đúng threat actor: mất media, snapshot leak, host compromise, app RCE, insider, ransomware.
- [ ] Quy định yêu cầu confidentiality/integrity/availability, không chỉ encryption checkbox.
- [ ] Đã chọn đúng encryption layer và biết đối thủ nào **không** bị chặn bởi layer đó.
- [ ] Có RPO/RTO/backup retention và data-deletion/legal hold requirements.

### 24.2. Docker và host

- [ ] Mọi Docker volumes/bind mounts có owner, driver, mount source và storage backend rõ.
- [ ] Encrypted host disk/mount đã được storage owner attested, không chỉ đặt tên directory `secure`.
- [ ] Docker data-root/writable layer/cache/logs được kiểm kê và bảo vệ nếu chứa dữ liệu nhạy cảm.
- [ ] Compose không tự dùng thuộc tính giả `encrypted: true`.
- [ ] Source bind path đã được resolve chính xác, tránh symlink/unmounted-path fallback.
- [ ] Khi encrypted mount chưa sẵn sàng, ứng dụng **fail closed**, không ghi plaintext vào directory nền.
- [ ] App không được cấp LUKS passphrase/host block device/Docker socket không cần thiết.
- [ ] Rootfs read-only khi phù hợp, writable paths scoped, UID/GID non-root và permissions đúng.
- [ ] Tmpfs size/swap/core dump policy có review; không dùng làm persistent storage.
- [ ] Volume backup/restore test có evidence, không dùng lệnh `down -v` để dọn production.

### 24.3. Kubernetes và CSI

- [ ] PVC/PV/StorageClass/CSI driver mapping đầy đủ; CSI version và backend được biết.
- [ ] Tên StorageClass hoặc PVC Bound **không bị coi là bằng chứng mã hóa**.
- [ ] Actual encrypted volume status và key ID/region được xác minh qua backend/provider.
- [ ] CSI controller/node identity có quyền chỉ cần thiết, có audit.
- [ ] Volume mount semantics, accessModes/`ReadWriteOncePod` support và filesystem permissions được kiểm tra.
- [ ] Pod `securityContext` non-root/read-only/capabilities áp đúng, không bị nhầm là encryption.
- [ ] Node ephemeral storage/`emptyDir`/logs/swap được kiểm kê riêng.
- [ ] Volume snapshots, clones, replicas và cross-region copies được đánh giá encryption/key.
- [ ] Có DR restore tests, đặc biệt khi chuyển cluster/account/region.
- [ ] CSI/storage driver upgrades có regression tests về encryption/permissions.

### 24.4. Kubernetes Secrets và control plane

- [ ] Không coi Base64 trong Secret là mã hóa.
- [ ] API server encryption-at-rest configuration đã được platform owner xác nhận trên **mọi API server instances**.
- [ ] Provider/KMS key state/versions và data migration cũ có evidence.
- [ ] etcd backups encrypted, retention và restore key availability đã được kiểm tra.
- [ ] RBAC get/list/watch Secrets, tạo Pod và mount Secret được giới hạn.
- [ ] Application credentials được rotate và không ghi vào logs, ConfigMap hoặc source repo.
- [ ] Không đưa encryption provider config chứa raw keys vào ticket/CI artifact.
- [ ] Secret manager/CSI secret store nếu sử dụng có quyền, cache, rotation và audit riêng.

### 24.5. Crypto design

- [ ] Thuật toán/chế độ được lựa chọn theo use case: block confidentiality vs authenticated record encryption.
- [ ] Không dùng Base64/XOR/tự chế encryption như một control bảo mật.
- [ ] Với application-level AEAD, nonce uniqueness, tag verification, AAD và key-version metadata đã được review.
- [ ] DEK sinh từ CSPRNG/KMS-approved API; plaintext DEK không ghi disk/log.
- [ ] KEK được bảo vệ bởi KMS/HSM phù hợp, workload chỉ nhận quyền cần.
- [ ] Wrapped DEK và plaintext DEK được phân biệt; key IDs không bị hiểu là secret material.
- [ ] Không dùng một key/tenant scope toàn cục nếu threat model đòi tách miền tin cậy.
- [ ] Không coi AES-XTS toàn ổ là control integrity/authenticity đầy đủ.

### 24.6. KMS/identity/authorization

- [ ] Key owner và data owner được xác định, separation of duties có review.
- [ ] Workload identity/federation ưu tiên thay static cloud keys khi hỗ trợ.
- [ ] Effective IAM, key policy/grants, audience, encryption context và regions đã được xác minh.
- [ ] Quyền `Decrypt`/`GenerateDataKey` chỉ cho đúng workload/dataset, không admin toàn bộ.
- [ ] Không lưu raw KEK/DEK ở Kubernetes Secret/Compose env/image nếu không có mô hình bảo vệ phù hợp.
- [ ] KMS requests dùng TLS/SDK chính thức, logs không chứa plaintext key/context nhạy cảm.
- [ ] Key-use audit, anomalies, denied operations và rotation events được monitor.
- [ ] Break-glass có MFA/approval/expiry/audit, không dùng hàng ngày.

### 24.7. Rotation và key retirement

- [ ] Phân biệt KEK rewrap, DEK for new writes, full data re-encryption và LUKS credential rotation.
- [ ] Key rotation plan có owner, phạm vi dữ liệu, canary, expected downtime và rollback.
- [ ] Old key versions còn decrypt được backups/records chưa migrate đến hết retention cần thiết.
- [ ] Key compromise có phương án đánh giá blast radius và re-encrypt khi cần.
- [ ] Không disable/delete old key khi chưa kiểm tra DR/recovery dependencies.
- [ ] Crypto-erasure không được tuyên bố nếu còn plaintext copies/key replicas/decrypted caches chưa xử lý.
- [ ] Có bằng chứng key policies, new/old data reads, KMS audit và restore tests sau rotation.

### 24.8. Backup và disaster recovery

- [ ] Primary volume, snapshots, backups và remote replicas đều có encryption evidence.
- [ ] Export pipeline không ghi plaintext nhạy cảm vào temp disk/logs ngoài scope.
- [ ] Backup object store có IAM, retention, immutability/versioning và audit thích hợp.
- [ ] Cross-region/account KMS key/grants đã được provision/test.
- [ ] RPO/RTO tính cả KMS outage, identity approval và key recovery.
- [ ] Restore tests thực sự giải mã/đọc được data và xác minh integrity, không chỉ “snapshot created”.
- [ ] Data deletion/retention/legal hold đã được đánh giá trước key destruction.
- [ ] Backup operator không tự có quyền xóa mọi backup lẫn keys.

### 24.9. Incident và continuous validation

- [ ] Có runbook cho key exposure, plaintext leak, KMS outage, unauthorized decrypt và data tampering.
- [ ] KMS/storage/CSI/etcd logs có retention, redaction và kiểm soát quyền.
- [ ] Alert có triggers theo key policy changes, decrypt anomalies, unencrypted volumes và backup restore failures.
- [ ] Runtime container/K8s permission checks bổ sung, không thay encryption evidence.
- [ ] CI/CD kiểm tra metadata, policy và backend attestation gắn với resource thực.
- [ ] New volumes/snapshots/exports được phát hiện tự động và review.
- [ ] Exception có owner/approver/expiry/compensating controls và tái đánh giá.
- [ ] Unknown coverage được báo riêng, không làm đẹp dashboard bằng cách giả định encrypted.

### 24.10. Bảng quyết định release

| Quyết định | Điều kiện | Hành động |
|---|---|---|
| **BLOCK** | Dữ liệu restricted lưu trên plaintext backend, plaintext DEK trong Git/image, backup critical không decrypt được | Chặn triển khai, xử lý nguyên nhân trước |
| **NEEDS_REVIEW** | Có tên StorageClass encrypted nhưng chưa có backend evidence; key owner/region chưa xác định | Giao owner và yêu cầu evidence |
| **CONDITIONAL_APPROVAL** | Có exception có hạn, threat model/mitigation và approver hợp lệ | Theo dõi expiry, không coi rủi ro đã biến mất |
| **PASS_CONFIG** | IaC/Compose/PVC và key-policy metadata hợp lệ | Chuyển sang backend/runtime kiểm chứng |
| **PASS_STORAGE** | Actual backend encrypted state, key grants và mount boundary được xác minh | Chuyển sang backup/restore/DR |
| **PASS_OPERATIONAL** | Restore/key lifecycle/monitoring requirements đạt | Cho phép release theo change control |

Không gọi `PASS_CONFIG` là “all data encrypted”. Kết luận cuối phải nêu rõ những dataset, bản sao và thời điểm được kiểm chứng.

## 25. Câu hỏi thường gặp

**1. Docker named volume có được mã hóa mặc định không?**

Không có bảo đảm chung. Docker volume driver hoặc host filesystem/backend quyết định. Volume mặc định nằm trên data-root chưa chắc mã hóa; cần actual mount/backend evidence.

**2. Thêm `encrypted: true` vào Compose volume có hoạt động không?**

Không có một thuộc tính mã hóa phổ quát được Compose hỗ trợ theo cách đó. Một driver có thể có options riêng, nhưng phải đọc tài liệu và kiểm tra backend thực.

**3. LUKS/dm-crypt có ngăn container đã mount volume đọc dữ liệu không?**

Không. Khi volume được mở khóa và mount, app có quyền filesystem thường thấy plaintext. LUKS chủ yếu bảo vệ raw media/snapshot không có key.

**4. Dùng rootless Docker có tự mã hóa volumes không?**

Không. Rootless giảm quyền daemon/process trên host; encryption là cơ chế storage/key riêng.

**5. Disk encryption có thay thế TLS không?**

Không. Disk encryption bảo vệ data at rest, TLS bảo vệ in transit. Dữ liệu có thể bị lộ ở cả hai ranh giới nếu một lớp bị thiếu.

**6. AES-XTS có bảo vệ dữ liệu khỏi bị sửa trái phép không?**

Không tự cung cấp authenticated integrity. Nó phổ biến cho block confidentiality; cần giải pháp bổ sung nếu threat model đòi phát hiện tampering.

**7. Có nên tự viết AES-GCM để mã hóa field không?**

Không. Sử dụng thư viện/SDK được review với quản lý key/nonce/AAD/tag phù hợp. Lỗi nonce reuse hoặc thiết kế format có thể nghiêm trọng.

**8. Kubernetes PVC Bound có chứng minh volume encrypted không?**

Không. Bound chỉ là liên kết claim/PV. Cần actual volume encryption state và key evidence từ CSI/backend/provider.

**9. Tên StorageClass `encrypted-gold` đủ không?**

Không. Tên là metadata. Các tham số encryption phụ thuộc CSI driver; phải xác minh actual volume và snapshot behavior.

**10. Kubernetes Secret Base64 có an toàn khi lưu etcd không?**

Base64 là encoding. Cần API server Encryption at Rest/KMS, RBAC, audit, etcd backup encryption và secret management đúng cách.

**11. Bật etcd encryption có làm tất cả Secret cũ lập tức encrypted không?**

Không nhất thiết. Cần xem provider order/migration và hướng dẫn Kubernetes version, có thể phải rewrite existing resources có kiểm soát. Không chạy bulk migration thử trên production.

**12. Secret đã mã hóa trong etcd có bị đọc qua Kubernetes API không?**

Có, nếu caller được RBAC cho phép; API server giải mã khi phục vụ request. Mã hóa etcd không thay RBAC và quyền tạo Pod/mount Secret.

**13. Pod không có quyền KMS decrypt vẫn đọc được encrypted PVC không?**

Có thể. Nếu storage backend/node đã thực hiện encryption/decryption ở tầng thấp, Pod đọc mounted plaintext qua filesystem permission; KMS permissions thuộc CSI/storage identity. Với application-level encryption thì Pod có thể cần KMS.

**14. KMS và HSM có giống nhau không?**

Không. KMS là hệ thống quản lý/API/policy cho khóa; HSM là hardware security boundary/cryptographic module, có thể là thành phần bên dưới KMS.

**15. DEK và KEK khác nhau thế nào?**

DEK mã hóa dữ liệu, KEK dùng bảo vệ/wrap DEK. Với envelope encryption, wrapped DEK có thể lưu cùng ciphertext nhưng plaintext DEK không nên.

**16. Rotate KEK có tự re-encrypt toàn bộ database không?**

Thường không. KEK rotation/rewrap có thể chỉ thay cách bảo vệ DEK; data ciphertext vẫn dùng DEK cũ. Phải biết semantics provider.

**17. Nếu DEK đã bị lộ thì chỉ rotate KEK có đủ không?**

Không. Attacker có DEK cũ có thể decrypt ciphertext tương ứng. Cần đánh giá re-encrypt affected data/DEK rotation, backups/snapshots và breach scope.

**18. Nếu xóa KMS key, dữ liệu có biến mất hoàn toàn không?**

Không tự động. Ciphertext vẫn có thể tồn tại, còn plaintext copies/backup/key replicas; hủy key còn có nguy cơ mất data hợp lệ. Crypto-erasure cần bằng chứng toàn bộ scope.

**19. Backup được mã hóa có chắc chắn restore được không?**

Không. KMS key, identity/grants, region/availability, versions và backup integrity đều cần thiết. Restore test là yêu cầu độc lập.

**20. Object-store SSE có ngăn principal hợp lệ đọc plaintext không?**

Không. Principal đủ object-read và decrypt rights theo service policy thường được trả nội dung đã giải mã. Cần least privilege và audit.

**21. Có thể đặt LUKS passphrase trong Compose env để tự unlock không?**

Không nên. Nó đưa disk unlock credential vào ứng dụng/container và có nguy cơ lộ qua config/inspect/logs. Host/storage controller nên quản lý unlock riêng.

**22. `emptyDir.medium: Memory` có bảo đảm dữ liệu không ra disk không?**

Không thể tuyên bố tuyệt đối nếu chưa xem swap/core dumps/hypervisor/host policy. Nó là tmpfs, có đặc điểm vòng đời và memory pressure riêng.

**23. Vì sao disk encryption không ngăn ransomware?**

Malware hoặc process có quyền write trên mounted filesystem có thể sửa/xóa dữ liệu đã được giải mã. Cần immutable backups, access controls, monitoring và DR.

**24. Có cần mã hóa logs không nếu database đã encrypted?**

Có thể cần, nhất là khi logs chứa PII, metadata nhạy cảm, stacktrace hoặc secrets. Ưu tiên không log sensitive data; sau đó áp encryption/RBAC/retention theo classification.

**25. Key version cũ có được xóa sau rotation theo lịch không?**

Chỉ sau khi kiểm tra old data/backups/DR/legal hold không còn phụ thuộc hoặc đã migrated. Một lịch rotation không tự xác định key retention.

**26. Có thể kiểm tra encryption mà không lấy khóa không?**

Có. Dùng sanitized backend/volume metadata, KMS key references, audit, storage mapping và restore tests. Không bao giờ yêu cầu raw KEK/DEK/passphrase làm bằng chứng.

**27. `kubectl get secret -o yaml` có nên dùng để xác minh etcd encryption không?**

Không. Nó có thể trả Base64-encoded secret values qua API; không chứng minh etcd encrypted. Yêu cầu platform owner cung cấp encryption config status và attestation đã redacted.

**28. Làm thế nào xử lý khi backend encrypted nhưng KMS key mất?**

Kích hoạt DR/key recovery theo policy. Đừng tạo key mới cùng tên và giả định có thể giải mã ciphertext cũ. Cần key material/key-version tương ứng.

**29. Khi nào cần application-level encryption?**

Khi muốn tách trust với storage/DB operators hoặc bảo vệ những fields có classification cao hơn volume-level controls. Cần cân nhắc indexing/search, identity, nonce/AAD và lifecycle.

**30. Tiêu chí tốt nhất để nói “mã hóa dữ liệu lưu trữ đã đạt” là gì?**

Phạm vi data/copies rõ, backend/cryptography đúng, key/identity policies có evidence, storage/snapshot/log/backup coverage đủ, restore tested và trạng thái unknown được xử lý. Một dấu check duy nhất không đủ.

## 26. Tài liệu tham khảo chính thức

Tài liệu có thể thay đổi theo phiên bản kernel, Docker/Compose, Kubernetes/CSI, KMS và cloud provider. Khi áp dụng, xác minh release đang dùng, quyền/trust model của backend và sự phù hợp với chính sách doanh nghiệp.

### 26.1. Mã hóa và quản lý khóa

- [NIST SP 800-57 Part 1 Revision 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): nguyên tắc key lifecycle, cryptoperiod và quản trị.
- [NIST SP 800-38D — Galois/Counter Mode (GCM)](https://csrc.nist.gov/pubs/sp/800/38/d/final): authenticated encryption/nonce/tag.
- [NIST SP 800-38E — XTS-AES Mode for Storage Devices](https://csrc.nist.gov/pubs/sp/800/38/e/final): lưu ý về mã hóa storage blocks.
- [NIST SP 800-88 Rev. 1 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r1/final): tham khảo sanitization và cryptographic erase, cần kiểm tra phiên bản/hướng dẫn hiện hành trước khi áp dụng.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): lựa chọn cryptography và key/data handling.
- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html): quản lý khóa và bảo vệ key material.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): vòng đời secrets, rotation/revocation.

### 26.2. Linux và Docker storage

- [cryptsetup documentation](https://gitlab.com/cryptsetup/cryptsetup): dm-crypt/LUKS tooling, format/header/keyslot concepts.
- [Linux kernel device mapper / dm-crypt](https://docs.kernel.org/admin-guide/device-mapper/dm-crypt.html): mô hình encrypted block layer.
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/): named volumes và volume drivers.
- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host path mounts và security implications.
- [Docker — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): memory-backed storage.
- [Docker — Storage drivers](https://docs.docker.com/engine/storage/drivers/): container writable layers/storage paths.
- [Docker Compose file reference](https://docs.docker.com/reference/compose-file/): volumes, secrets, read_only, user, resources.
- [Docker Engine security](https://docs.docker.com/engine/security/): daemon/rootless/host security.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts trong build pipeline.
- [Docker — Logging](https://docs.docker.com/engine/logging/configure/): log driver/retention và storage.

### 26.3. Kubernetes, etcd và CSI

- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, access modes và lifecycle.
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/): storage provisioner và parameters.
- [Kubernetes — CSI](https://kubernetes-csi.github.io/docs/): CSI drivers/spec và integration.
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/): snapshot controller/CSI integration.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): emptyDir/tmpfs, CSI ephemeral volume và mount semantics.
- [Kubernetes — Encrypting Confidential Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/): EncryptionConfiguration, providers và migration.
- [Kubernetes — KMS Provider for Data Encryption](https://kubernetes.io/docs/tasks/administer-cluster/kms-provider/): KMS v2/provider integration theo phiên bản.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret object scope, data encoding và bảo vệ.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): giới hạn quyền đọc Secrets và quyền truy cập cluster.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID/fsGroup, read-only rootfs và privilege controls.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit events cho hoạt động API.

### 26.4. Cloud storage/KMS theo nền tảng

- [AWS EBS Encryption](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-encryption.html): volume/snapshot encryption và KMS integration.
- [AWS KMS Developer Guide](https://docs.aws.amazon.com/kms/latest/developerguide/overview.html): keys, policies, grants và encryption context.
- [Google Cloud Persistent Disk Encryption](https://cloud.google.com/compute/docs/disks/customer-managed-encryption): CMEK/PD controls theo product.
- [Google Cloud KMS](https://cloud.google.com/kms/docs): key lifecycle, IAM và encryption operations.
- [Azure Managed Disk Encryption](https://learn.microsoft.com/en-us/azure/virtual-machines/disk-encryption-overview): storage encryption options theo dịch vụ.
- [Azure Key Vault](https://learn.microsoft.com/en-us/azure/key-vault/general/overview): key protection, access/audit và lifecycle.
- [S3 Server-Side Encryption](https://docs.aws.amazon.com/AmazonS3/latest/userguide/serv-side-encryption.html): object encryption models.

### 26.5. Container security và recovery

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): image/runtime/registry/host risks.
- [CIS Docker Benchmark](https://www.cisecurity.org/benchmark/docker): host/daemon/container controls và review checklists.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): control-plane/worker/K8s controls.
- [SLSA](https://slsa.dev/): build provenance/integrity, tránh key/secret leak trong supply chain.
- [Open Policy Agent](https://www.openpolicyagent.org/docs/latest/): policy-as-code cho configuration/security gates.

**Lưu ý:** Những đường dẫn trên là nguồn để tra cứu chính xác theo môi trường, không phải bằng chứng rằng một cluster/volume cụ thể đã được mã hóa. Proof cho production phải đến từ **actual resource/backend, key ownership, audit và restore tests** ở thời điểm kiểm tra.

## Tổng kết

**Mã hóa dữ liệu lưu trữ không chỉ là bật một flag trên Docker volume, Kubernetes PVC hay cloud dashboard.** Người thiết kế cần phân loại dữ liệu, lập bản đồ mọi bản sao và chọn lớp mã hóa đúng threat model. Disk/volume encryption giảm rủi ro khi raw media/snapshot bị lộ, nhưng process/host đã mở khóa có thể vẫn đọc plaintext; vì vậy cần non-root, filesystem permissions, seccomp/LSM, host hardening, identity và audit.

**Quản lý khóa là một hệ thống vận hành:** DEK mã hóa dữ liệu; KEK/KMS/HSM bảo vệ/kiểm soát việc dùng DEK; workload identity và policies quyết định ai có thể decrypt. Rotate KEK không tự re-encrypt dữ liệu; xóa key không tự xóa mọi bản sao; backup encrypted không tự chứng minh restore được. Key lifecycle phải gắn với data retention, disaster recovery, sự cố và quyền của con người/máy.

Một kiểm soát trưởng thành có **bằng chứng theo từng tầng**: cấu hình đã duyệt → backend encrypted state → key use policy → container/Pod mount behavior → snapshot/backup coverage → restore test → monitoring/drift detection. Luôn ghi rõ phạm vi đã kiểm tra, unknowns và exceptions. Kết quả cuối cùng phải là **dữ liệu được bảo vệ, sử dụng có kiểm soát và khôi phục được khi cần**, không phải chỉ có nhãn “encrypted”.



