# Phục hồi ứng dụng từ image, cấu hình và bản sao dữ liệu đã kiểm chứng

Một máy chủ Docker bị hỏng ổ đĩa sau khi chạy dịch vụ đặt hàng nhiều tháng. Nhóm vận hành đã có `compose.yaml` trong Git, một tag image `company/api:latest` trên registry và một file `data.tar.gz` từ tuần trước. Họ cài lại Docker Engine, chạy `docker compose up -d` và nhận được container `Up`. Nhưng API không đọc được dữ liệu, một số đơn hàng đã mất, phiên bản image khác bản trước sự cố và biến cấu hình trỏ đến database thử nghiệm. Container chạy lại **không có nghĩa ứng dụng đã được phục hồi đúng**.

Phục hồi đáng tin cậy phải tái tạo được **bộ ba đầu vào**: **(1) image đúng artifact đã phê duyệt, (2) cấu hình và các phụ thuộc môi trường đúng phiên bản, (3) dữ liệu được sao lưu ở một điểm nhất quán và kiểm chứng khôi phục được**. Sau khi dựng xong, phải xác minh logic nghiệp vụ, ràng buộc bảo mật, tính toàn vẹn dữ liệu và đường nhận traffic; có mục tiêu RPO/RTO rõ ràng. Image tự thân không chứa mọi dữ liệu; Docker volume tự thân cũng không mô tả đầy đủ ứng dụng.

Bài thuộc chương **Triển khai và phục hồi** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, sử dụng kiến thức Docker Engine, container/image, storage, mạng, Dockerfile/BuildKit, Compose, kiểm soát tài nguyên và bảo mật chuỗi cung ứng để thiết kế và diễn tập một **quy trình restore có bằng chứng**.

Sau bài học, người học có thể:

1. Liệt kê các tài sản cần để tái tạo một ứng dụng containerized.
2. Phân biệt backup bytes, backup nhất quán với ứng dụng, kiểm tra integrity và **restore test**.
3. Chọn chính xác image ID/digest, config revision, volume/DB recovery point và secret/certificate versions.
4. Hiểu RPO/RTO, recovery point, write freeze, crash consistency và PITR.
5. Dựng một bản recovery **trên volume và Compose project mới**, không ghi đè nguồn.
6. Kiểm tra checksum, ownership, schema, record counts, readiness và nghiệp vụ trước chuyển lưu lượng.
7. Thiết kế rollback, access control, backup retention và incident runbook cho Docker/Compose/Swarm.

## 1. “Phục hồi” khác “khởi động lại” như thế nào?

Khi container thoát, `docker start` có thể khởi động lại cùng container object. Khi host bị mất hoàn toàn, không còn container state, writable layer hoặc volume local để đơn giản restart. Lúc này phải **reconstruct** dịch vụ từ các nguồn đủ tin cậy.

| Hành động | Dùng khi | Có giải quyết mất dữ liệu không? |
| --- | --- | --- |
| `docker restart` | Process cần restart, Engine/container vẫn còn | Không |
| `docker compose up -d` | Reconcile project theo cấu hình và image khả dụng | Không tự phục hồi dữ liệu |
| Pull/load đúng image | Khôi phục filesystem ứng dụng/dependencies từ artifact | Không khôi phục database/volume |
| Restore volume hoặc database | Khôi phục state tại recovery point | Cần kiểm tra consistency |
| Phục hồi secret/config/network | Tái tạo môi trường vận hành đúng | Không thay thế data backup |
| Kiểm thử rồi chuyển traffic | Đưa hệ thống đã phục hồi trở lại phục vụ | Cần đạt tiêu chí nghiệp vụ và bảo mật |

**Định nghĩa thực dụng:** recovery hoàn thành khi dịch vụ **đúng phiên bản, đúng cấu hình, đúng dữ liệu được chấp nhận, đáp ứng giao dịch nghiệp vụ và nhận traffic theo kế hoạch**, không chỉ khi Docker báo `running` hay `healthy`.

## 2. Ba cột trụ và các phụ thuộc ẩn

```mermaid
flowchart TD
    INCIDENT["Mất host / lỗi dữ liệu / release thất bại"] --> PLAN["Chọn recovery point và môi trường cách ly"]
    PLAN --> IMG["Image artifact bất biến đã kiểm chứng"]
    PLAN --> CFG["Compose/config/secrets phù hợp"]
    PLAN --> DATA["Backup data nhất quán đã xác minh"]
    IMG --> RESTORE["Dựng candidate recovery"]
    CFG --> RESTORE
    DATA --> RESTORE
    RESTORE --> CHECK["Image ID + config + data integrity + nghiệp vụ"]
    CHECK --> DECIDE{"Đạt recovery gates?"}
    DECIDE -->|Không| HOLD["Giữ cô lập, điều tra/đổi recovery point"]
    DECIDE -->|Có| ROUTE["Chuyển traffic có kiểm soát"]
    ROUTE --> MON["Theo dõi, rollback, đóng incident"]
```

Ba cột trụ còn phụ thuộc những tài nguyên khác:

- Docker Engine/runtime/kernel đủ tương thích.
- Registry, hệ lưu trữ backup và trusted signing keys còn truy cập được.
- Network/IPAM, TLS, firewall, DNS và load balancer.
- External database, queue, object storage, cloud IAM và KMS.
- Volume drivers, UID/GID, filesystem permissions và encryption keys.
- Schema migration, message formats, API contracts giữa nhiều service.
- Monitoring, audit và quyền vận hành tại môi trường recovery.

Nếu image/backup có nhưng **khóa giải mã hoặc secret backend không thể truy cập**, hệ thống vẫn có thể không khôi phục được.

## 3. RPO và RTO quyết định cách sao lưu

Hai chỉ số thường được định nghĩa:

- **RPO — Recovery Point Objective:** giới hạn mất dữ liệu theo thời gian mà doanh nghiệp chấp nhận.
- **RTO — Recovery Time Objective:** thời gian tối đa chấp nhận để khôi phục chức năng sau sự cố.

Ví dụ minh họa:

```text
Sự cố xảy ra:              15:00
Snapshot nhất quán cuối:   14:30
Dịch vụ hoạt động trở lại:  15:20

Mất tối đa ~30 phút cập nhật nếu không có log replay
Thời gian phục hồi ~20 phút trong ví dụ này
```

Đây là kết quả **quan sát**, không tự chứng minh đã đạt mục tiêu. Nếu RPO yêu cầu 5 phút, một bản sao 30 phút tuổi là **không đủ** dù tar file nguyên vẹn. Nếu RTO yêu cầu 10 phút, quá trình kéo image qua mạng yếu mất 40 phút cũng không đạt.

| Mức kỳ vọng | Backup/recovery cần cân nhắc |
| --- | --- |
| Dev/lab chấp nhận mất dữ liệu | Snapshot định kỳ, thao tác thủ công |
| Ứng dụng ít giao dịch, RPO theo giờ | Backup nhất quán theo lịch + offsite |
| Database quan trọng, RPO tính bằng phút | Backup nền + transaction/WAL logs/PITR hoặc replication |
| Dịch vụ yêu cầu RTO ngắn | Standby, warm infrastructure, pre-pulled artifacts, automation |
| Dịch vụ không thể dừng ghi dài | Online-consistent snapshot theo công cụ DB, phối hợp app |
| Khôi phục sau ransomware | Immutable/offline backup, trusted recovery environment và key isolation |

**RPO/RTO phải đo bằng diễn tập**, không chỉ khai báo trong tài liệu vận hành.

## 4. Inventory: dữ liệu nào sống ở đâu trong Docker?

```text
Docker image layers      → Code, runtime, static assets
Container writable layer → State tạm thời của một container
Named volume             → Persistent data ngoài writable layer
Bind mount               → Path thực tế trên Docker host
Tmpfs                    → Data RAM-backed, mất khi container stop/recreate
External DB/queue        → State nằm ngoài Docker Engine
Registry/object storage  → Image artifacts, backups và secrets theo hệ thống riêng
```

| Loại | Đối tượng cần bảo vệ | Sai lầm thường gặp |
| --- | --- | --- |
| Image artifact | Digest/manifest, architecture, layers, provenance | Chỉ ghi tag `latest` |
| Dockerfile/source | Build instructions và commit | Giả định source mới nhất tái tạo đúng image cũ |
| Compose file | Services, networks, volumes, ports, healthchecks | Chỉ lưu file base, quên override/profiles |
| Config | Feature flags, endpoints, schema contract | Khôi phục image mới với config cũ |
| Secrets/keys | DB credentials, TLS certificates, KMS keys | Backup config nhưng mất key giải mã |
| Named volume | Uploaded files, DB files, queues, search indexes | `docker compose down -v` lúc restore |
| Bind mount | Host directory bên ngoài Docker-managed data | Chỉ backup `/var/lib/docker` |
| Database external | Tables, WAL, schema, roles | Chỉ backup Docker named volume không chứa DB |
| Network state | Port allocation, DNS, firewall, ingress routes | Thấy `healthy` là chuyển traffic ngay |

**Container writable layer không nên là nơi duy nhất giữ dữ liệu quan trọng**. Nếu workload trước sự cố ghi vào đó, phục hồi có thể cần phương án image/container export forensic riêng; không được coi `docker image save` là bản sao writable state.

## 5. Recovery manifest: một bản kê xác định tập đầu vào

Nên có **recovery manifest** ghi những yếu tố cần thiết cho một mốc phục hồi. Ví dụ hình thức:

```yaml
application: orders-api
environment: production
recovery_point_utc: "2026-11-30T07:30:00Z"
source_commit: "REPLACE_WITH_VERIFIED_GIT_SHA"
image:
  ref: "registry.example.com/team/orders@sha256:REPLACE_WITH_DIGEST"
  platform: "linux/amd64"
  expected_image_id: "sha256:REPLACE_WITH_IMAGE_ID"
configuration:
  compose_revision: "REPLACE_WITH_VERIFIED_GIT_SHA"
  profile: "production"
  config_bundle_sha256: "REPLACE_WITH_CONFIG_HASH"
data:
  kind: "application-consistent-database-backup"
  backup_id: "REPLACE_WITH_BACKUP_ID"
  checksum_sha256: "REPLACE_WITH_BACKUP_HASH"
  wal_end_lsn: "REPLACE_WITH_ACTUAL_DB_LSN_IF_USED"
security:
  secret_references: "recorded in protected secret manager, not here"
  backup_encryption_key_ref: "restricted-kms-key-reference"
validation:
  restore_drill: "record date, result and approver"
```

Các giá trị `REPLACE_WITH_*` **chỉ là placeholders**, không phải manifest hợp lệ. Không đưa password, private key hoặc access tokens vào manifest công khai.

Manifest phải được lưu **riêng và có quyền bảo vệ phù hợp**, tốt nhất với cơ chế kiểm soát sửa đổi/chữ ký, để không dễ bị thay đồng thời với file backup.

## 6. Image: vì sao tag chưa đủ để khôi phục đúng release?

Một image tag như:

```text
orders-api:latest
orders-api:prod
orders-api:1.8
```

có thể bị ghi lại đến image khác. `docker pull orders-api:prod` sau sự cố **không chứng minh** đó là bytes từng chạy trước sự cố.

Thay vào đó, nhận diện bằng **registry digest** đã được phê duyệt:

```text
registry.example.com/team/orders@sha256:<DIGEST_DA_XAC_MINH>
```

Một image ID trong local Engine thường mang dạng `sha256:...` và liên quan image configuration; **registry manifest digest và local image ID không phải luôn là một giá trị**, đặc biệt với multi-platform manifests. Ghi đúng loại identifier theo mục đích.

Lệnh quan sát:

```bash
docker image inspect IMAGE_REF --format '{{.Id}}'
docker image inspect IMAGE_REF --format '{{json .RepoDigests}}'
docker image inspect IMAGE_REF --format '{{.Os}}/{{.Architecture}}'
```

### Kiểm soát platform

Một multi-platform image reference có thể trỏ tới manifest list/index, còn node sẽ chọn manifest phù hợp CPU/OS. Nếu host recovery khác kiến trúc, phải xác nhận đúng platform và rằng image có binary tương thích. Có image nhưng sai architecture **không phải phục hồi thành công**.

## 7. Hai chiến lược bảo toàn image artifact

### A. Registry được quản trị

- Push release image bằng commit ref và ghi immutable digest.
- Duy trì retention policy tránh xóa image còn cần rollback/DR.
- Bảo vệ registry permissions và chứng chỉ TLS.
- Scan/SBOM/signature/provenance theo chính sách.
- Dự phòng registry outage, authentication/KMS và khả năng truy cập từ recovery site.

### B. Image archive cho trường hợp registry không khả dụng

Trong phạm vi được cấp phép:

```bash
docker image save -o image-backup.tar VERIFIED_IMAGE_REF
```

Khi phục hồi:

```bash
docker image load -i image-backup.tar
```

`docker image save/load` có thể mang image layers/tags/platform content theo Engine và các flags hỗ trợ. Archive **không tự bao gồm** named volumes, database, Docker networks, container writable layer hay runtime secrets. Không dùng nó như full-host backup.

Sau `load`, kiểm tra lại **image ID/manifest/platform** với manifest đã lưu; archive checksum chỉ là một lớp integrity.

**Lưu ý:** một image archive được ký/hash và mã hóa theo chính sách thường an toàn hơn một file tar rời rạc, nhưng phải bảo vệ kho chứa bản kê checksum và signing trust roots.

## 8. Build lại từ Dockerfile có thay thế image backup không?

Không nhất thiết.

Một Dockerfile có thể chứa:

```dockerfile
FROM python:3.12-alpine
RUN pip install some-package
COPY . /app
```

Nếu base tag hoặc package repository đổi, build hôm nay có thể tạo artifact khác hôm qua. Ngay cả khi source commit giữ nguyên, toolchain, build args, network dependency và timestamps có thể ảnh hưởng output.

Để tái tạo image đáng tin:

1. Pin base digest và dependency versions/hashes.
2. Ghi Dockerfile frontend, BuildKit/buildx versions và target platforms.
3. Ghi build args **không nhạy cảm** và source context.
4. Dùng provenance/attestation/SBOM, kiểm tra signature.
5. Tập trung phát hành và giữ **chính artifact đã được kiểm thử**.
6. Có chiến lược air-gapped restore nếu registry unavailable.

**Trong một sự cố khẩn cấp, dùng image artifact đã kiểm chứng thường ít biến số hơn build mới từ Internet.**

## 9. Cấu hình: một phần của trạng thái có thể phục hồi

Image có thể đúng nhưng cấu hình sai sẽ khiến hệ thống chạy trên sai database hoặc phục vụ traffic theo cổng không mong muốn.

Cần bảo quản đúng:

- `compose.yaml` và các file override được dùng khi deploy.
- Tập `-f`, project name, profiles, `--project-directory`.
- Env interpolation **không nhạy cảm**, feature flags và service addresses.
- Ports, networks, volumes và path mapping.
- Resource limits, restart policies, healthchecks, stop grace period.
- Configuration files mount read-only.
- External dependencies và secret **references**, không phải secret values ở tài liệu thường.
- Version của certificates/trust store và dữ liệu kết nối.
- Chính sách logging, locale/timezone và startup ordering khi quan trọng.

Một bản Git của Compose **không luôn đủ** để tái tạo runtime: operator có thể dùng `-f compose.prod.yaml`, `--env-file`, CLI overrides hoặc thay cấu hình ngoài Git.

### Cách kiểm tra

```bash
docker compose -f compose.yaml -f compose.prod.yaml config
```

Lệnh này in model đã nội suy theo môi trường lệnh đang chạy. Nó có thể làm lộ secrets/environment values; **không đẩy nguyên output lên ticket công khai**. Trong recovery, dùng bundle đã được bảo vệ và so với manifest, không phụ thuộc shell environment ngẫu nhiên.

## 10. Secrets và keys phải có phương án phục hồi riêng

Secrets có thể nằm trong:

- Docker Swarm secrets hoặc một secret manager ngoài.
- CI/CD variable store.
- Cloud IAM/KMS/Vault.
- TLS certificate/key pair.
- Database credentials/rotation store.
- Encryption key dùng giải mã backup.
- Object storage access policy.

Một bản backup **đã mã hóa** chỉ phục hồi được nếu hệ thống còn **key material hoặc khả năng truy cập KMS đúng thời điểm**.

Nguyên tắc:

1. Không đưa secrets vào Git `compose.yaml`, image `ENV`, Dockerfile `ARG` hoặc backup manifest công khai.
2. Ghi **secret IDs/versions/paths** trong tài liệu được bảo vệ.
3. Có break-glass procedure, multi-person approval và audit.
4. Xác định secrets nào sẽ **rotate sau sự cố**, nhất là khi nghi ngờ host compromise.
5. Tránh phục hồi credentials đã bị thu hồi hoặc không còn hợp lệ.
6. Kiểm tra TLS certificate hostname/SAN và trust chain ở recovery site.
7. Trước cutover, xác minh candidate truy cập dependency bằng **quyền tối thiểu**.

**Không giải quyết vấn đề secret missing bằng cách tắt TLS verification hoặc dùng privileged containers.**

## 11. Dữ liệu trong volume: nhất quán quan trọng hơn có file tar

Một lệnh như:

```bash
docker run --rm \
  -v my-volume:/data:ro \
  -v "$PWD/backups:/backups" \
  busybox:1.36 \
  tar -czf /backups/data.tar.gz -C /data .
```

có thể copy được các file, nhưng **không tự chứng minh backup nhất quán** nếu ứng dụng/database vẫn đang ghi.

Ví dụ database cập nhật đồng thời:

```text
T1: Copy file dữ liệu A
T2: Database commit transaction và ghi WAL
T3: Copy file WAL ở trạng thái mới
```

Bộ file được sao chép có thể không đại diện **một thời điểm giao dịch duy nhất**. Có checksum khớp chỉ chứng minh archive không đổi từ lúc tạo checksum; nó không chứng minh nội dung file database có thể recovery.

### Các cấp độ consistency

| Cấp | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| File copy trong lúc app ghi | Một tập file thu thập, có thể lệch thời điểm | Chỉ nếu app/documentation hỗ trợ |
| Crash-consistent snapshot | Tương tự trạng thái filesystem sau mất điện tại một thời điểm | DB hỗ trợ crash recovery, kết hợp WAL |
| Application-consistent snapshot | Ứng dụng phối hợp flush/quiesce/transaction boundary | Stateful data quan trọng |
| DB-native logical backup | Dump được DB công cụ hỗ trợ nhất quán theo snapshot semantics | Schema/tables/records phục hồi chọn lọc |
| Physical backup + WAL/binlog | Backup và transaction logs để khôi phục tới mốc | RPO thấp/PITR nếu DB hỗ trợ |

**Không dùng một lệnh `tar` chung để tự kết luận backup nóng của mọi database đều an toàn.**

## 12. Quiesce và snapshot: tạm dừng ghi có mục đích

Với ứng dụng dữ liệu nhỏ có thể tạm dừng:

```text
Chặn hoặc drain request ghi
  ↓
Chờ transactions/in-flight jobs kết thúc
  ↓
Dừng writer có kiểm soát
  ↓
Tạo snapshot/file archive
  ↓
Ghi checksum + recovery point
  ↓
Khởi động lại writer và xác minh
```

Khi đã dừng app process, file dữ liệu đơn giản không còn thay đổi bởi app ấy; vẫn phải xác nhận **không có writer khác** trên cùng volume hoặc external storage.

Đối với database lớn không thể downtime, thay vì stop toàn bộ ứng dụng có thể dùng:

- Database-native backup/dump.
- Filesystem/block snapshot tích hợp đúng với DB.
- Backup replica và log shipping.
- WAL/binlog archiving.
- PITR với mốc thời gian/transaction ID xác định.

Việc chọn cách nào tùy PostgreSQL/MySQL/MongoDB/Redis và topology cụ thể. Đừng suy diễn rằng snapshot bất kỳ có transaction consistency.

## 13. RPO cần gắn với timestamp, LSN và log coverage

Giả sử hệ thống có:

```text
Full backup: 2026-11-29 00:00 UTC
WAL archive: liên tục tới 2026-11-30 12:56 UTC
Sự cố: 2026-11-30 13:00 UTC
```

Nếu PITR được hỗ trợ và log chain đầy đủ đến 12:56, recovery point gần đó có thể tốt hơn full backup ngày trước. Nhưng nếu thiếu một WAL segment, bạn có thể **không khôi phục được tới mốc kỳ vọng**.

Cần ghi:

- Snapshot ID và transaction/LSN tương ứng.
- Recovery target time/LSN.
- Log chain completeness, timeline/history theo database.
- Mốc replication lag và checkpoint.
- Timezone/clock synchronization.
- Điều kiện consistency giữa nhiều stores (DB, object storage, queue).

Một app dùng database và object storage có thể có **đơn hàng ghi vào DB nhưng file attachment chưa copy xong**. RPO của mỗi hệ thống khác nhau dẫn đến dữ liệu lệch; cần thiết kế recovery point có thể đối chiếu.

## 14. Backup integrity khác authenticity và restorable

Ba khái niệm:

1. **Integrity:** bytes không đổi ngoài dự kiến, ví dụ SHA-256 so với bản kê đáng tin cậy.
2. **Authenticity:** artifact đến từ đúng nguồn và chưa bị bên trái phép thay, qua chữ ký, ACL, provenance, trusted storage.
3. **Restorability:** có thể giải nén, nhập, khởi động, kiểm tra dữ liệu và thực hiện giao dịch nghiệp vụ trong môi trường phục hồi.

```text
checksum hợp lệ
       ≠
archive chứa dữ liệu đúng
       ≠
database có thể mở
       ≠
ứng dụng có thể phục vụ nghiệp vụ
```

Một kẻ tấn công có thể sửa **cả file backup lẫn file checksum** nếu hai file nằm cùng nơi không bảo vệ. Nên lưu bản kê/checksum đã ký hoặc trong storage bất biến với quyền hạn độc lập.

### Chuỗi kiểm chứng nên có

```text
Checksum/signature
     ↓
Archive parse/manifest inspection
     ↓
Restore vào môi trường tách biệt
     ↓
DB-native integrity/consistency tests
     ↓
App readiness + dữ liệu mẫu + synthetic transaction
     ↓
RPO/RTO measurement + audit evidence
```

## 15. Kiểm tra archive nhưng không làm hỏng host

Với một archive được tạo theo quy trình tin cậy:

```bash
sha256sum data.tar.gz
tar -tzf data.tar.gz
```

`tar -tzf` liệt kê nội dung mà chưa giải nén. Phải xem có:

- Paths bất thường như parent-directory traversal.
- Symlinks/hardlinks trỏ ra ngoài thư mục đích.
- Thiếu file, mất permission metadata hoặc file count khác dự kiến.
- Dữ liệu nhạy cảm không nên có trong backup.
- Archive không khớp recovery point/backup ID.
- Kích thước bất thường có thể gây cạn disk khi giải nén.

**Không extract một archive không tin cậy vào `/`, `/var/lib/docker`, home directory của admin hoặc volume production**. Đặt mục tiêu restore vào volume/path mới, kiểm tra quyền và dùng công cụ phù hợp để giảm rủi ro path traversal.

`gzip -t` hoặc `tar -tzf` chỉ kiểm tra cấu trúc/CRC ở mức archive, **không thay DB consistency hoặc chữ ký**.

## 16. Kiến trúc backup an toàn: 3-2-1 và quyền tối thiểu

Mô hình 3-2-1 thường được nhắc tới như mục tiêu thiết kế:

- 3 bản sao dữ liệu (bao gồm bản hoạt động).
- 2 loại phương tiện hoặc failure domains lưu trữ.
- 1 bản ngoài site hoặc tách khỏi môi trường sự cố.

Với ransomware, cần thêm **immutable/offline copies**, tách quyền xóa, nhiều lớp bảo vệ và recovery account độc lập.

### Không backup theo kiểu “tự hủy cả hai”

Nếu production host giữ cả database volume và `backups/` trên cùng ổ đĩa, mất ổ ấy có thể mất **cả nguồn và bản sao**. Trong lab ta dùng một folder local để minh họa thủ tục; production cần replication/offsite/retention thật.

### Kiểm soát truy cập

- Backup service có quyền đọc dữ liệu cần thiết, **không tự có quyền xóa mọi backups**.
- Restore service có quyền viết vào **recovery target**, không mặc định overwrite production.
- Secret/key retrieval phải có audit và expiry.
- Lưu hashes/signatures ở nơi không dễ bị sửa cùng archive.
- Sử dụng encryption at rest/in transit cho dữ liệu nhạy cảm.
- Retention theo chính sách pháp lý, privacy và business, có cơ chế xóa an toàn khi hết hạn.

## 17. Phục hồi trực tiếp hay phục hồi cô lập?

| Phương án | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Restore đè lên volume cũ | Ít tài nguyên hơn | Mất khả năng phân tích sự cố/rollback |
| Dựng volume mới trên cùng Engine | Dễ đối chiếu data, giữ nguồn | Host vẫn là failure domain chung |
| Dựng môi trường mới trên VM/host khác | Kiểm chứng disaster recovery thực tế hơn | Cần network, secrets, image và storage độc lập |
| Warm standby/failover site | RTO có thể ngắn | Phức tạp và tốn chi phí |
| Restoring replica/PITR | Có thể RPO thấp | Cần DB-native procedures/logs |

**Ưu tiên recovery vào target mới** để:

1. Giữ bằng chứng của môi trường hỏng.
2. Tránh ghi đè dữ liệu có thể còn giá trị.
3. Cho phép so sánh record counts/hashes.
4. Kiểm thử candidate mà không nhận traffic.
5. Chuyển route có kiểm soát và rollback.
6. Hạn chế blast radius của archive/config sai.

Nếu chỉ có một host và không thể chạy hai bản song song, phải công bố maintenance window và kế hoạch sao lưu trước khi tác động production.

## 18. Docker volume name và Compose project name

Một Compose project có thể tạo named volume `project_data`. Nếu project name thay đổi ở recovery site, `docker compose up` có thể tạo **volume mới rỗng** và app khởi động như thể mất dữ liệu.

Ví dụ:

```yaml
volumes:
  records:
    name: restorelab-recovered
```

Tên volume explicit `restorelab-recovered` có thể khác volume tự đặt theo project.

### Kiểm tra trước khi up

```bash
docker volume ls
docker volume inspect EXPECTED_VOLUME
docker compose config
```

**Không dùng sự tồn tại của volume name làm bằng chứng dữ liệu đúng**. Kiểm tra file list, content hashes, record counts, ownership và DB-native validation.

### Cấm xóa volume tùy tiện

```bash
docker compose down -v
docker volume prune
docker system prune --volumes
```

không phải bước bắt buộc khi restore và có thể xóa dữ liệu đáng giữ. Nếu cần dọn lab, chỉ xóa đúng tên đã xác nhận thuộc lab và không còn phục vụ workload.

## 19. UID/GID, SELinux, ACL và khả năng đọc dữ liệu khôi phục

File backup có thể giữ numeric UID/GID từ host cũ, nhưng image mới chạy với UID khác.

Ví dụ:

```text
File trong backup:  UID 10001, GID 10001
App container:      USER 10001:10001
Recovery mount:     volume root thuộc UID 0
```

App có thể đọc file nhưng không tạo/ghi file mới nếu directory ownership không phù hợp.

Phải kiểm tra:

- Numeric UID/GID của process và data files.
- Directory traversal permissions.
- POSIX ACLs, SELinux/AppArmor labels và xattrs.
- Rootless Docker/user namespace UID mappings.
- Shared volume driver/NFS ownership semantics.
- Read-only mounts trong giai đoạn kiểm chứng.
- Encryption/filesystem support và symlink behavior.

**Không chữa lỗi bằng `chmod -R 777`, `--privileged` hoặc `chown -R` cả volume production khi chưa hiểu ảnh hưởng.** Với recovery vào volume mới, có thể điều chỉnh quyền tối thiểu đúng owner sau khi đã xác minh archive và ảnh hưởng.

## 20. Host, network và resource compatibility

Phục hồi cùng image nhưng trên Engine khác vẫn có thể lỗi:

| Yếu tố | Cần so |
| --- | --- |
| OS/CPU platform | `linux/amd64`, `linux/arm64`, system libraries |
| Docker Engine/runtime | API và containerd/kernel compatibility |
| Cgroup version/driver | Memory/CPU/PID limits |
| Storage driver/filesystem | OverlayFS, inode/space, volumes |
| Docker Desktop vs Linux Engine | VM/host mount paths, data lifecycle |
| Rootless vs rootful | Permissions, ports và cgroup delegation |
| Networking | Docker subnet, DNS, firewall, TLS, ingress |
| External services | DB, queue, object storage, certificate trust |
| Compose plugin | Version/merge behavior, healthchecks |

Ứng dụng khởi động được không chứng minh nó hoạt động đúng dưới tải. Đối với candidate recovery, cần test egress, ingress, resource headroom và các integrations thực sự.

## 21. Recovery runbook tổng quát: chuẩn bị và cách ly

Trước thao tác, xác nhận:

1. **Incident scope:** host mất hoàn toàn, dữ liệu hỏng, image bị mất hay chỉ config sai?
2. **Target:** restore cô lập vào host/project/volume mới hay cần maintenance window?
3. **Recovery point:** RPO chấp thuận, timestamp/LSN, các stores cần khớp nhau.
4. **Artifacts:** image digest/archive, config bundle, data backup, checksums/signatures.
5. **Security:** nguồn backup đáng tin, khóa giải mã, secret rotations và quyền vận hành.
6. **Dependencies:** DNS/TLS, storage drivers, network policy, DB/queue.
7. **Capacity:** đủ disk/RAM/CPU để decompress, replay logs và chạy song song old/new.
8. **Rollback:** giữ state cũ, routing target cũ và backup chain.
9. **Approval:** ai có quyền lựa chọn mất dữ liệu tối đa, thay routes, khôi phục DB writes?
10. **Evidence:** mốc thời gian, commands đã chạy, hashes và test results.

```mermaid
flowchart TD
    B["Incident + RPO/RTO"] --> I["Khoanh vùng và bảo vệ bằng chứng"]
    I --> A["Chọn image/config/backup nhất quán"]
    A --> V{"Verify signature/hash/compatibility?"}
    V -->|Không| STOP["Không restore; điều tra nguồn"]
    V -->|Có| N["Tạo recovery target mới"]
    N --> R["Restore data + image + config"]
    R --> T["Health + data + transaction checks"]
    T --> G{"Gates đạt?"}
    G -->|Không| STOP2["Giữ traffic ở hệ cũ / offline"]
    G -->|Có| C["Cutover có kiểm soát"]
    C --> M["Quan sát SLO + rollback window"]
```

## 22. Bài lab: phục hồi từ image, config và backup trên Docker Engine riêng

Ta xây một ứng dụng API nhỏ bằng **Python standard library** và Docker Compose, lưu records vào **named volume**. Sau đó:

1. Build một image phiên bản xác định và lưu image archive.
2. Tạo config file riêng, mount read-only.
3. Ghi một số records mẫu, xác minh dữ liệu.
4. **Dừng writer** trước khi sao lưu volume.
5. Tạo `data.tar.gz`, lưu cấu hình và bản kê checksums.
6. **Không xóa volume gốc**; restore vào volume **mới**.
7. Chạy một Compose project recovery ở **port khác, read-only**.
8. So checksum và kiểm tra API trả đúng records.
9. Quyết định cutover theo policy và dọn đúng tài nguyên lab.

### Điều kiện an toàn

- Chỉ chạy trên một Linux Docker Engine/VM thử nghiệm được toàn quyền quản trị, không chứa workload production/CI của người khác.
- Docker CLI, Compose plugin, POSIX shell, `curl`, `sha256sum` và `diff` có sẵn.
- Có thể pull `python:3.12-alpine` và helper `busybox:1.36`.
- Host ports `18150`, `18151` chưa được sử dụng.
- Các tên `restorelab-primary`, `restorelab-recovered`, `restorelab-main`, `restorelab-verify`, `restorelab/app:release-001` chưa được người khác dùng.
- Host path `$PWD` trỏ tới **chính Docker host** được phép; Docker bind mount được diễn giải trên daemon host, không phải client từ xa.
- Có đủ disk để lưu image archive và data snapshot.
- Không chứa real credentials, dữ liệu khách hàng hoặc production secrets.
- Mọi lệnh có khả năng thay đổi tài nguyên chỉ dành cho **lab riêng**. Không chạy `volume rm`, `system prune` hay `compose down -v` trên host có dữ liệu quan trọng.

**Không có VM độc lập thì dừng phần thực hành ở mức đọc/thiết kế.** Một named volume mới không cô lập bạn khỏi toàn bộ Docker Engine nếu host đang phục vụ người khác.

## 23. Cấu trúc thư mục lab

Tạo một thư mục mới:

```text
restorelab/
├── Dockerfile
├── app.py
├── compose.yaml
├── .dockerignore
├── config/
│   └── settings.json
└── backups/
    └── (các artifacts tạo khi chạy lab)
```

Tại thư mục lab trên POSIX shell:

```bash
mkdir -p config backups
```

Không đưa `backups` vào Docker build context. `.dockerignore`:

```dockerignore
.git
.env
.env.*
*.pem
*.key
backups/
__pycache__/
*.pyc
```

`backups/` trong lab là bản minh họa lưu trên cùng host. **Production không lưu bản backup duy nhất trên cùng failure domain với dữ liệu nguồn.**

## 24. Cấu hình có version riêng: `config/settings.json`

Nội dung:

```json
{
  "schema_version": 1,
  "id_prefix": "order-",
  "max_records": 1000
}
```

App sẽ từ chối dữ liệu không đúng `schema_version`, thiếu `id_prefix` hoặc vượt giới hạn records. Không đưa secret vào JSON này; nó chỉ là config mẫu có thể lưu cùng release artifact.

Đối với POSIX lab với container chạy UID `10001`, cần cho file JSON **không nhạy cảm** có thể đọc:

```bash
chmod 755 config
chmod 644 config/settings.json
```

Với file secret thật, không cấp quyền đọc cho mọi user; chọn mount/UID permission tối thiểu hoặc secret provider được hỗ trợ. Lệnh `chmod` chỉ áp dụng cho **file lab không có credentials**.

## 25. Ứng dụng Python: `app.py` phân biệt readiness và dữ liệu

File `app.py` dưới đây cung cấp:

- `GET /live`: process HTTP đang phục vụ.
- `GET /ready`: config hợp lệ và có thể parse toàn bộ records.
- `GET /version`: release ID.
- `GET /records`: dữ liệu được khôi phục, số record.
- `POST /records`: tạo bản ghi khi **không ở recovery read-only mode**.
- Không dùng external package, không dùng database thật, chỉ dành cho lab.

```python
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA = Path("/data/records.jsonl")
CONFIG_PATH = Path("/etc/restorelab/settings.json")
RELEASE = os.environ.get("APP_RELEASE", "release-001")
READ_ONLY = os.environ.get("APP_READ_ONLY", "0") == "1"
LOCK = threading.RLock()

CONFIG = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
if CONFIG.get("schema_version") != 1:
    raise ValueError("unsupported config schema")
if not isinstance(CONFIG.get("id_prefix"), str):
    raise ValueError("invalid id_prefix")
if not isinstance(CONFIG.get("max_records"), int):
    raise ValueError("invalid max_records")

# Chỉ tạo file mới khi chưa có data và đây là instance ghi của lab.
if not DATA.is_file() and not READ_ONLY:
    DATA.write_text("", encoding="utf-8")


def load_records():
    if not DATA.is_file():
        raise FileNotFoundError("records file missing")
    result = []
    seen = set()
    for line in DATA.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if not isinstance(item, dict):
            raise ValueError("invalid row")
        identifier = item.get("id")
        amount = item.get("amount")
        if not isinstance(identifier, str):
            raise ValueError("invalid id")
        if not identifier.startswith(CONFIG["id_prefix"]):
            raise ValueError("unexpected id prefix")
        if identifier in seen:
            raise ValueError("duplicate id")
        if type(amount) is not int or amount < 0:
            raise ValueError("invalid amount")
        seen.add(identifier)
        result.append(item)
    if len(result) > CONFIG["max_records"]:
        raise ValueError("record count exceeds config")
    return result


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload):
        data = (
            json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n"
        ).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/live":
            return self.reply(200, {"live": True})
        if path == "/version":
            return self.reply(200, {"release": RELEASE})
        if path in ("/ready", "/records"):
            try:
                with LOCK:
                    records = load_records()
            except (OSError, ValueError, TypeError, KeyError):
                return self.reply(503, {"ready": False})
            if path == "/ready":
                return self.reply(200, {"ready": True})
            return self.reply(
                200,
                {"release": RELEASE, "count": len(records), "records": records},
            )
        return self.reply(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/records":
            return self.reply(404, {"error": "not found"})
        if READ_ONLY:
            return self.reply(403, {"error": "recovery is read-only"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size <= 0 or size > 1024:
                return self.reply(413, {"error": "body out of range"})
            item = json.loads(self.rfile.read(size))
            identifier = item["id"]
            amount = item["amount"]
            if not isinstance(identifier, str):
                raise ValueError("invalid id")
            if not identifier.startswith(CONFIG["id_prefix"]):
                raise ValueError("invalid prefix")
            if type(amount) is not int or amount < 0:
                raise ValueError("invalid amount")
            with LOCK:
                records = load_records()
                if any(x["id"] == identifier for x in records):
                    return self.reply(409, {"error": "duplicate id"})
                if len(records) >= CONFIG["max_records"]:
                    return self.reply(409, {"error": "limit reached"})
                with DATA.open("a", encoding="utf-8") as stream:
                    stream.write(
                        json.dumps(item, sort_keys=True, ensure_ascii=False)
                        + "\n"
                    )
                    stream.flush()
                    os.fsync(stream.fileno())
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
            return self.reply(400, {"error": "invalid request"})
        return self.reply(201, {"created": identifier})


if __name__ == "__main__":
    print(f"boot {RELEASE} read_only={READ_ONLY}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

### Giới hạn của ví dụ

- Lưu JSON Lines, **không phải database transactional thực**.
- `LOCK` chỉ bảo vệ các threads **trong một tiến trình**; không an toàn cho nhiều writers khác hosts.
- `fsync` minh họa flush một file nhưng không tự thay thế transaction log, replication và backup consistency.
- `/ready` đọc toàn bộ file vì dataset lab nhỏ; trong production **không scan toàn DB mỗi lần probe**.
- JSONL có thể bị ghi dở nếu host mất điện giữa thao tác; phải phát hiện, xử lý theo recovery policy.
- Không có authentication/TLS; chỉ publish trên loopback VM thử nghiệm.
- `APP_READ_ONLY=1` kết hợp volume mount read-only để giảm nguy cơ recovery test sửa dữ liệu.

**Ứng dụng thật phải dùng DB-native backup/restore và các controls phù hợp nghiệp vụ; không lấy JSONL lab làm hệ thống lưu trữ production.**

## 26. Đóng gói một image ứng dụng cụ thể

File `Dockerfile`:

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "/app/app.py"]
```

Mẫu này chạy process bằng UID không phải root. Volume lab phải được cấp ownership thích hợp **trước khi** application khởi tạo data file.

Ở hệ thống thật:

- Pin `FROM` theo digest đã được phê duyệt.
- Kiểm tra base image/platform, SBOM và vulnerabilities.
- Không đưa secrets vào image/config layers.
- Nếu đổi image cho recovery, phải so schema/runtime compatibility.
- Đảm bảo đường `/data` có permissions đúng, không chữa bằng `--privileged`.

## 27. Compose: cùng definition, hai project/volume riêng

File `compose.yaml`:

```yaml
services:
  api:
    image: ${APP_IMAGE:-restorelab/app:release-001}
    environment:
      APP_RELEASE: ${APP_RELEASE:-release-001}
      APP_READ_ONLY: ${APP_READ_ONLY:-0}
    ports:
      - "127.0.0.1:${APP_PORT:-18150}:8080"
    volumes:
      - "records:/data:${DATA_ACCESS_MODE:-rw}"
      - type: bind
        source: ${CONFIG_FILE:-./config/settings.json}
        target: /etc/restorelab/settings.json
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1).close()"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 10s
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    pids_limit: 64
    mem_limit: 128m
    networks:
      - internal

networks:
  internal:
    driver: bridge

volumes:
  records:
    name: ${DATA_VOLUME:-restorelab-primary}
```

**Lưu ý:** các trường Compose hỗ trợ tùy plugin/runtime version; xem `docker compose version` và `docker compose config` trước khi dùng. Cấu hình `read_only: true` làm root filesystem read-only; named volume `/data` vẫn writable nếu mount mode `rw`, hoặc read-only nếu `ro`.

### Vì sao cần hai project name?

- Primary: `docker compose -p restorelab-main ...`.
- Recovery: `docker compose -p restorelab-verify ...`.

Project name tách container/network resources. **Volume name được đặt rõ bằng `DATA_VOLUME`**, để không vô tình dùng volume mặc định của project khác.

Biến `CONFIG_FILE` chỉ chọn **file config không bí mật** cho lab. Trong production cần quản lý secrets riêng và kiểm tra đúng file set/override set.

## 28. Lab bước 1: xác minh Engine và chuẩn bị image

Trên Docker Engine VM được phép:

```bash
docker context show
docker version
docker compose version
```

Nếu Docker context trỏ remote daemon hoặc Docker Desktop với đường bind mount khác host, **không chạy lệnh lab khi chưa hiểu đường mount được resolve trên máy nào**.

Build image:

```bash
docker build --pull \
  -t restorelab/app:release-001 \
  .
```

`--pull` giúp lấy base phù hợp ở thời điểm build; không khiến base tag bất biến. Artifact chính của lab là **image đã được tạo**, sau đó sẽ được save và ghi image ID.

Ghi nhận image:

```bash
docker image inspect restorelab/app:release-001 \
  --format 'id={{.Id}} platform={{.Os}}/{{.Architecture}}'
```

**Không ghi thông tin từ lệnh `docker image inspect` ra artifact nhạy cảm không được kiểm soát**. Lab chỉ chứa metadata không có secrets.

## 29. Lab bước 2: tạo volume và cấp quyền ghi tối thiểu

Trước khi tạo, bảo đảm tên `restorelab-primary` **không có dữ liệu sẵn có**:

```bash
docker volume inspect restorelab-primary
```

Nếu volume đã tồn tại mà bạn không chắc chủ sở hữu, **dừng và chọn tên lab mới**. Không xóa để “giải phóng tên”.

Tạo volume mới:

```bash
docker volume create restorelab-primary
```

Chuẩn bị ownership cho UID 10001 trong lab:

```bash
docker run --rm --network none \
  --mount type=volume,src=restorelab-primary,dst=/data \
  busybox:1.36 \
  sh -c 'chown 10001:10001 /data'
```

**Cảnh báo:** thao tác `chown` chỉ được thực hiện trên **volume mới của lab**. Không chạy với volume database production. Không dùng `chmod 777` để tránh xử lý ownership.

## 30. Lab bước 3: chạy primary và tạo dữ liệu mẫu

Preflight config:

```bash
docker compose -p restorelab-main config
```

Tạo container:

```bash
docker compose -p restorelab-main up -d
```

Quan sát:

```bash
docker compose -p restorelab-main ps
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18150/ready
```

App đã tạo file `records.jsonl` rỗng trong volume mới. Nếu healthcheck fail, kiểm tra `docker compose logs api`, ownership và file config; không tiếp tục backup một app chưa hoạt động đúng.

### Tạo hai bản ghi giả

```bash
curl --fail --show-error \
  -H 'Content-Type: application/json' \
  -X POST \
  --data '{"id":"order-001","amount":100}' \
  http://127.0.0.1:18150/records
```

```bash
curl --fail --show-error \
  -H 'Content-Type: application/json' \
  -X POST \
  --data '{"id":"order-002","amount":250}' \
  http://127.0.0.1:18150/records
```

Kiểm tra:

```bash
curl --fail --show-error \
  http://127.0.0.1:18150/records
```

Kỳ vọng `count: 2` với IDs và amounts tương ứng. Nếu gửi request lặp, API có thể trả HTTP `409` để tránh duplicate IDs.

### Không có dữ liệu nhạy cảm

IDs và amounts trên là **dữ liệu tổng hợp của lab**, không phải đơn hàng thật. Không đưa data khách hàng vào lab để “kiểm chứng backup”.

## 31. Lab bước 4: ghi baseline trước khi sao lưu

Ghi image ID được build:

```bash
docker image inspect \
  --format '{{.Id}}' \
  restorelab/app:release-001
```

Xem container runtime state:

```bash
docker inspect \
  "$(docker compose -p restorelab-main ps -q api)" \
  --format 'imageID={{.Image}} status={{.State.Status}}'
```

Xem mounts:

```bash
docker inspect \
  "$(docker compose -p restorelab-main ps -q api)" \
  --format '{{json .Mounts}}'
```

Cần xác nhận:

- Image ID container trùng với image artifact dự kiến.
- Mount `/data` thực sự là **named volume `restorelab-primary`**.
- Config file mount read-only đúng path.
- App trả record count 2.
- Port publish chỉ ở loopback 18150.

`docker inspect` có thể chứa environment values/paths; không đăng toàn bộ output của production lên issue công khai.

## 32. Lab bước 5: dừng writer để tạo backup nhất quán

Ứng dụng lab có một writer. Dừng nó trước khi copy:

```bash
docker compose -p restorelab-main stop api
```

Kiểm tra:

```bash
docker compose -p restorelab-main ps -a
```

Chỉ tiếp tục khi API container đã `Exited` và **không có writer nào khác gắn volume**. Bản sao tar sau đây sẽ có một trạng thái file ổn định trong điều kiện lab này.

**Không áp dụng “stop mọi container database” như thủ tục backup production duy nhất**. Database có thể cần flush/backup hooks/log archiving. Nếu ứng dụng có queue workers, scheduled jobs hay second writers, phải dừng hoặc quiesce cả chúng theo thứ tự an toàn.

### RPO của lab

Recovery point là **thời điểm hai records đã được ghi rồi app dừng**, trước khi tar snapshot. Không có writes mới sau đó; backup không chứa những transaction có thể phát sinh sau recovery point.

## 33. Lab bước 6: xuất image, config và volume snapshot

Trong thư mục `restorelab`:

```bash
mkdir -p backups
```

### A. Export image artifact đã build

```bash
docker image save \
  -o backups/app-release-001.tar \
  restorelab/app:release-001
```

Ghi image ID kỳ vọng:

```bash
docker image inspect \
  --format '{{.Id}}' \
  restorelab/app:release-001 \
  > backups/image-id.txt
```

### B. Sao lưu cấu hình không bí mật

```bash
cp compose.yaml backups/compose.yaml
cp config/settings.json backups/settings.json
```

Cấu hình đã được pin theo file cụ thể; trong ứng dụng thật phải lưu **đúng các override/env-file references và versions** được dùng khi release. Không export plaintext secrets vào thư mục artifacts.

### C. Sao lưu named volume đã quiesce

```bash
docker run --rm --network none \
  --mount type=volume,src=restorelab-primary,dst=/data,readonly \
  --mount type=bind,src="$PWD/backups",dst=/backup \
  busybox:1.36 \
  sh -c 'cd /data && tar -czf /backup/data-001.tar.gz .'
```

Lệnh helper **chỉ đọc volume nguồn**, ghi archive vào thư mục backup của host. Với Docker daemon từ xa, `$PWD/backups` là host bind path mà daemon phải nhìn thấy, không tự được copy từ laptop client.

### D. Ghi hash của chính dữ liệu nghiệp vụ

```bash
docker run --rm --network none \
  --mount type=volume,src=restorelab-primary,dst=/data,readonly \
  busybox:1.36 \
  sha256sum /data/records.jsonl \
  > backups/records.sha256
```

Hash của JSONL giúp so sánh bytes sau restore **ngoài checksum của tar archive**. Khi dùng DB thật, phải có DB-native integrity checks và manifest/LSN.

## 34. Lab bước 7: lập SHA-256 manifest và kiểm tra archive

Từ thư mục project:

```bash
sha256sum \
  backups/app-release-001.tar \
  backups/image-id.txt \
  backups/compose.yaml \
  backups/settings.json \
  backups/data-001.tar.gz \
  backups/records.sha256 \
  > backups/SHA256SUMS
```

Kiểm tra:

```bash
sha256sum -c backups/SHA256SUMS
```

Kỳ vọng mỗi file có kết quả `OK` nếu chưa thay. Sau đó kiểm tra archive structure bằng helper container:

```bash
docker run --rm --network none \
  --mount type=bind,src="$PWD/backups",dst=/backup,readonly \
  busybox:1.36 \
  tar -tzf /backup/data-001.tar.gz
```

Thông thường thấy:

```text
./
./records.jsonl
```

Không extract nếu archive có paths ngoài dự kiến, symlinks đáng ngờ hoặc có dữ liệu bị đưa vào ngoài scope. Với archive được tạo bởi lab và chỉ có JSONL, danh sách ngắn là một bằng chứng thuận tiện.

### Giới hạn của SHA256SUMS

SHA-256 chứng minh bytes khớp một danh sách hash, nhưng nếu attacker sửa **cả archive và `SHA256SUMS`**, phép kiểm có thể vẫn báo OK. Production cần **manifest có chữ ký/trusted store, immutability, ACL và backup audit**. File hash là lớp kiểm chứng cần thiết nhưng chưa đủ.

## 35. Lab bước 8: bảo vệ primary và chọn target phục hồi mới

Đây là điểm quan trọng nhất: **không restore đè `restorelab-primary`**.

Kiểm tra volume recovery chưa tồn tại:

```bash
docker volume inspect restorelab-recovered
```

Nếu tên đã tồn tại, **dừng và chọn tên recovery khác**, không xóa dữ liệu đang có.

Tạo volume đích mới:

```bash
docker volume create restorelab-recovered
```

### Đúng hướng ghi

```text
Nguồn: restorelab-primary   (không thay đổi)
Backup: data-001.tar.gz      (chỉ đọc)
Đích:  restorelab-recovered (volume mới)
```

**Nếu một script restore yêu cầu xóa `restorelab-primary`, đó là dấu hiệu cần dừng lại và review**. Mục tiêu của bài là kiểm thử khả năng phục hồi mà không phá bằng chứng gốc.

## 36. Lab bước 9: phục hồi archive vào volume trống

Trước tiên xác minh checksum manifest **lần nữa**:

```bash
sha256sum -c backups/SHA256SUMS
```

Restore trong helper container không có network:

```bash
docker run --rm --network none \
  --mount type=volume,src=restorelab-recovered,dst=/data \
  --mount type=bind,src="$PWD/backups",dst=/backup,readonly \
  busybox:1.36 \
  sh -eu -c '
    test -z "$(ls -A /data)"
    tar -tzf /backup/data-001.tar.gz
    tar -xzf /backup/data-001.tar.gz -C /data
    test -f /data/records.jsonl
    chown 10001:10001 /data
    chown 10001:10001 /data/records.jsonl
  '
```

Điều kiện `test -z "$(ls -A /data)"` yêu cầu volume đích **trống**. Nếu không trống, script dừng thay vì trộn dữ liệu cũ và mới.

`chown` chỉ sửa **volume mới của lab**, cho app UID 10001 có quyền phù hợp; archive vẫn cần được kiểm tra trust/permissions trước khi dùng. Không extract archive do bên không tin cậy cung cấp. Một restore production phải xử lý ownership, ACL, xattrs, SELinux và storage driver theo policy riêng.

### Vì sao helper không network?

Phục hồi file archive vào local volume không cần truy cập internet; `--network none` giúp giảm khả năng một helper bị lạm dụng để trao đổi dữ liệu ra ngoài. Nó không tự làm một archive độc hại trở nên an toàn; cách ly VM và chỉ dùng trusted artifacts vẫn quan trọng.

## 37. Lab bước 10: so sánh bytes trước khi chạy ứng dụng

Tính hash của file vừa restore:

```bash
docker run --rm --network none \
  --mount type=volume,src=restorelab-recovered,dst=/data,readonly \
  busybox:1.36 \
  sha256sum /data/records.jsonl \
  > backups/recovered-records.sha256
```

So với hash từ volume nguồn:

```bash
diff -u \
  backups/records.sha256 \
  backups/recovered-records.sha256
```

**Không có output từ `diff` và exit code 0** nghĩa là hai file chứa hash với cùng path được ghi theo cùng format, tức bytes JSONL đang so giống nhau.

### Hash khớp vẫn chưa là complete recovery

- File có thể đã hỏng từ **trước khi sao lưu**.
- Một record có thể bị thiếu so với yêu cầu nghiệp vụ.
- Config version có thể không tương thích.
- Archive có thể thiếu index/metadata của một database thật.
- Backup có thể quá cũ so với RPO.
- Sự cố có thể liên quan compromised secrets hoặc image artifact.

Vì vậy bước tiếp theo phải **khởi động app trên recovery target và xác minh logic đọc dữ liệu**.

## 38. Lab bước 11: load image archive và kiểm chứng image ID

Trên Engine lab:

```bash
docker image load -i backups/app-release-001.tar
```

Vì image đã tồn tại trong local Engine, lệnh này **chỉ diễn tập khâu import**, chưa chứng minh khả năng restore khi toàn bộ image store bị mất. Muốn kiểm chứng disaster recovery thực sự, hãy chạy trên **VM/Engine sạch khác** được cấp phép và chuyển bundle qua đường bảo mật.

Kiểm tra image ID so với bản kê:

```bash
expected_id="$(cat backups/image-id.txt)"
actual_id="$(
  docker image inspect \
    --format '{{.Id}}' \
    restorelab/app:release-001
)"

if [ "$expected_id" != "$actual_id" ]; then
  echo "BLOCK: image ID does not match verified artifact" >&2
  exit 1
fi

echo "PASS: image ID matched"
```

**Vì sao không chỉ kiểm tra tag?** Tag có thể được ghi lại; image ID giúp nhận biết local image config/content identity. Production còn cần signature/provenance và registry manifest digest, nhất là multi-platform releases.

## 39. Lab bước 12: dựng project recovery read-only

Dùng **cùng Compose definition đã backup**, chọn config file đã backup, project mới và cổng khác:

```bash
APP_IMAGE=restorelab/app:release-001 \
APP_RELEASE=release-001 \
APP_PORT=18151 \
DATA_VOLUME=restorelab-recovered \
DATA_ACCESS_MODE=ro \
APP_READ_ONLY=1 \
CONFIG_FILE=./backups/settings.json \
docker compose -p restorelab-verify config
```

Đọc model thật: volume phải là `restorelab-recovered`, config source trỏ `backups/settings.json`, port là loopback `18151`, app ở read-only mode.

Khi đã xác nhận:

```bash
APP_IMAGE=restorelab/app:release-001 \
APP_RELEASE=release-001 \
APP_PORT=18151 \
DATA_VOLUME=restorelab-recovered \
DATA_ACCESS_MODE=ro \
APP_READ_ONLY=1 \
CONFIG_FILE=./backups/settings.json \
docker compose -p restorelab-verify up -d
```

**Lưu ý:** các biến môi trường shell ở trên chỉ áp dụng cho **một câu lệnh** trong POSIX shell. Nếu sau đó chạy `docker compose -p restorelab-verify ps` không có các biến, Compose có thể cảnh báo/mô hình mặc định khác, nhưng lệnh `ps` với cùng project vẫn xem containers. Với lệnh **có thể reconcile, tạo, sửa hoặc xóa**, phải truyền cùng file set/env/project mapping để không đụng nhầm tài nguyên.

Recovery app mount data volume `ro` và bật `APP_READ_ONLY=1`: hai lớp ngăn thử nghiệm ghi mới vào bản sao phục hồi.

## 40. Lab bước 13: kiểm tra health, phiên bản và records

Kiểm tra container status bằng project name:

```bash
docker compose -p restorelab-verify ps -a
```

Probe app trên **host port recovery**:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18151/live
```

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18151/ready
```

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18151/version
```

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18151/records
```

Kỳ vọng `ready: true`, `release: release-001`, `count: 2` với IDs `order-001` và `order-002`, amounts 100 và 250.

### Negative test: không được ghi trong recovery verification

```bash
curl --include --max-time 3 \
  -H 'Content-Type: application/json' \
  -X POST \
  --data '{"id":"order-003","amount":999}' \
  http://127.0.0.1:18151/records
```

Kỳ vọng HTTP **403**. Đây là một thử nghiệm an toàn để chứng minh recovery environment **không nhận writes**. Không sử dụng request này vào production API thật.

### Các bằng chứng cần ghi

| Kiểm tra | Điều chứng minh |
| --- | --- |
| `SHA256SUMS` đạt | Các file bundle chưa đổi theo manifest |
| Image ID bằng bản kê | Image artifact đúng local ID đã ghi |
| Config file đúng SHA-256 | Config candidate lấy từ đúng backup |
| File JSONL hash bằng nguồn | Data bytes được restore như snapshot |
| `/ready=200` | App parse dữ liệu theo schema/config hiện tại |
| `/version=release-001` | App thuộc release được ghi |
| `/records` có đúng 2 bản ghi | Dữ liệu nghiệp vụ mẫu có thể đọc |
| `POST` trả 403 | Recovery verification không tạo write mới |
| Port recovery khác port primary | Không chiếm traffic endpoint gốc |

**Bài lab chưa tự xác minh dữ liệu backup trên một host độc lập**. Với hệ thống thật, cần restore drill trên failure domain khác và kiểm tra external dependencies.

## 41. Lab bước 14: bảo toàn nguồn, khởi động lại primary và dọn có kiểm soát

Vì primary đã được dừng để backup, kiểm tra chắc rằng recovery app không dùng cùng volume với primary rồi khởi động lại primary:

```bash
docker compose -p restorelab-main start api
```

Kiểm tra:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18150/records
```

Kỳ vọng primary vẫn có dữ liệu `count: 2`.

### Dọn project recovery

Lệnh không xóa volumes:

```bash
docker compose -p restorelab-verify down
```

Nếu chỉ chạy `down` để xóa containers/network của recovery project, explicit named volume `restorelab-recovered` có thể vẫn tồn tại. Trước khi quyết định xóa nó, phải **xác nhận đúng là volume lab mới, không còn giữ bằng chứng/backup cần thiết và không container nào dùng**.

**Không chạy**:

```bash
docker compose down -v
docker volume prune
docker system prune --all --volumes
```

trong một runbook khôi phục production. Các lệnh ấy có phạm vi dọn dữ liệu rộng và có thể làm mất cả đường rollback.

### Bài lab có cần xóa primary?

Không. Primary volume, project và backup bundle được giữ để chứng minh **không có dữ liệu gốc bị ghi đè trong thử nghiệm**. Chủ sở hữu VM có thể dọn thủ công sau khi đã xác nhận lab kết thúc và không còn cần dữ liệu/artefacts; mọi thao tác xóa nên có phạm vi rõ ràng.

## 42. Một bước sâu hơn: diễn tập trên host hoàn toàn mới

Bài lab trên cùng Engine kiểm chứng logic archive→volume mới→app. Một **disaster recovery drill thực sự** nên dùng một VM/Engine mới:

1. Cấp VM từ infrastructure-as-code được quản lý.
2. Cài Docker Engine/Compose đúng version hỗ trợ.
3. Chuyển **bundle đã ký/mã hóa** qua kênh được bảo vệ.
4. Kiểm tra signature/hash bằng trusted key độc lập.
5. Nạp image archive; xác minh image ID/platform.
6. Khôi phục Compose/config/secrets **đúng recovery environment**.
7. Tạo volume mới và restore data, không trộn với state cũ.
8. Chạy DB-native integrity checks hoặc app-level validations.
9. Xác nhận inbound/outbound network, TLS, DNS và dependencies.
10. Chạy synthetic transaction trên endpoint cô lập.
11. Đo RPO/RTO và ghi lại mọi thao tác còn làm thủ công.
12. Không tự chuyển DNS/LB production trong diễn tập nếu chưa có change approval.

**Mục tiêu:** khi production site mất hoàn toàn, không cần bất kỳ dữ liệu bí mật hoặc cấu hình nào chỉ tồn tại trên host đã mất.

## 43. Bảo mật chuỗi cung ứng khi phục hồi

Recovery là thời điểm rủi ro cao vì operator có thể vội vàng sử dụng artifacts đã lỗi thời hoặc không rõ nguồn.

### Image

- Xác minh digest, signature/provenance theo chính sách.
- Kiểm tra image platform và base/CVE risk.
- Không kéo tag `latest` rồi coi là bản release cũ.
- Nếu có CVE khẩn cấp, đánh giá risk trade-off giữa **khôi phục bản đã xác minh** và **nâng cấp ngay**; không tự thay image mà chưa có kế hoạch data compatibility.

### Cấu hình và secrets

- Không copy secrets từ compromised host nếu nghi ngờ đã lộ.
- Dùng secret manager/KMS có quyền và audit.
- Bảo vệ TLS trust, DB credentials và backup decryption keys.
- Mỗi recovery candidate phải có network least privilege, không mở public port để “test cho nhanh”.
- Giới hạn quyền thay DNS/LB/registry và rollback.

### Backups

- Restore từ trusted immutable store, theo recovery point được phê duyệt.
- Scan backups khi thích hợp (malware/secret leakage), nhưng **không thay DB consistency checks**.
- Đọc archive manifest trước extract, không mount/extract các bytes không tin cậy vào host production.
- Dùng read-only verification và tách môi trường.
- Ghi audit về ai giải mã/xem dữ liệu, bao lâu giữ bản clone.

**Một backup hợp lệ có thể chứa dữ liệu đã bị thao túng trước thời điểm sao lưu**. Khi nghi ngờ intrusion, cần chọn một recovery point *trước thời điểm compromise*, xác minh forensics và rotate credentials.

## 44. Trình tự chuyển traffic sang bản phục hồi

Chỉ sau khi candidate đạt gates:

```mermaid
flowchart TD
    VERIFY["Image + config + data + app checks đạt"] --> DECISION{"RPO/RTO, security và owner approve?"}
    DECISION -->|Không| HOLD["Giữ candidate cách ly"]
    DECISION -->|Có| DRAIN["Freeze writes / bảo đảm replication gap hợp lệ"]
    DRAIN --> ROUTE["Chuyển LB/DNS/ingress có kiểm soát"]
    ROUTE --> TEST["Synthetic transaction qua ingress"]
    TEST --> PASS{"SLO và dữ liệu đạt?"}
    PASS -->|Không| ROLLBACK["Route rollback nếu data compatibility cho phép"]
    PASS -->|Có| OBSERVE["Quan sát, giữ rollback window"]
```

**Một bản recovery được dựng từ backup cũ có thể thiếu các writes phát sinh sau recovery point.** Trước cutover cần xác định:

- Có writer cũ nào vẫn hoạt động tạo **split-brain** không?
- Có thể replay WAL/events để giảm mất dữ liệu không?
- Những requests đã được client nhận ACK nhưng không có trong recovery sẽ xử lý ra sao?
- Có cần chuyển hệ thống sang read-only để đối chiếu không?
- Database schema của restored app có hiểu dữ liệu mới/vừa được ghi không?
- LB/dns/proxy có thể cập nhật và rollback trong thời gian nào?
- Client retry có thể tạo duplicate transactions không?

**Không cho cả primary và restored instance đồng thời ghi vào hai bản độc lập của dữ liệu khi không có cơ chế replication/leader election phù hợp.**

## 45. Rollback sau recovery có khác rollback image không?

Có. Đổi image về release cũ không tự rollback dữ liệu/DB. Sau khi cho restored instance ghi dữ liệu mới, quay route về primary cũ có thể làm mất các writes vừa phát sinh hoặc tạo hai divergent histories.

| Tình huống | Rollback khả thi? | Điều kiện |
| --- | --- | --- |
| Candidate chỉ chạy read-only, chưa nhận traffic | Thường đơn giản | Xóa candidate hoặc giữ để điều tra |
| Đã chuyển read traffic nhưng không ghi | Có thể đổi route về primary | Primary vẫn đúng và đáp ứng SLO |
| Candidate đã nhận writes | Phức tạp | Cần reconcile/replay/merge, chọn authority |
| DB schema migration destructive | Có thể không thể rollback image | Backup, expand-contract hoặc migration reverse an toàn |
| Restore từ snapshot quá cũ | Có nguy cơ mất dữ liệu | RPO approval và log replay |
| Ransomware/data corruption | Không quay về compromised primary | Forensics, clean restore, secret rotation |

**Rollback phải nói rõ “quay lại route/image” và “quay lại dữ liệu” là hai việc khác nhau**. Không hứa khôi phục đầy đủ chỉ vì reverse proxy có thể đổi upstream nhanh.

## 46. Docker Compose, Swarm và dữ liệu đa node

### Compose single-host

- Có thể dùng một hoặc nhiều Compose projects, networks và volumes.
- `docker compose up -d` có thể tạo **volume rỗng** nếu tên chưa tồn tại.
- `docker compose down` có semantics khác `down -v`.
- `depends_on` và Docker healthchecks không tự khôi phục DB hoặc chuyển external traffic.
- Khả năng failover host phải được thiết kế **ngoài Compose standalone**.

### Docker Swarm

- Swarm service tasks có thể được lập lịch trên node khác.
- Overlay network tạo giao tiếp, **không tự replicate local named volumes**.
- Swarm secrets/configs và routing mesh là các đối tượng quản lý riêng; backup/restore cluster state theo quy trình chính thức.
- Chỉ một task mới `Running` không chứng minh nó có đúng data volume và schema.
- Nếu manager quorum/cluster state mất, không tự `swarm init` một cluster mới trên node chưa xác minh vì có thể phá continuity và tạo conflict.

### Kubernetes hoặc platform khác

Các mô hình PVC/snapshots/secrets/controllers có semantics riêng, không thể thay trực tiếp lệnh `docker volume create`/`docker compose up` mà chưa điều chỉnh runbook. Bài này tập trung **Docker Engine/Compose/Swarm**, không giả định một control plane khác.

## 47. Database recovery: những kiểm tra không thể bỏ qua

Với PostgreSQL (ví dụ khái niệm), `pg_dump` và `pg_restore` có semantics khác snapshot filesystem. Một workflow logical backup thường:

```text
Database instance healthy
→ pg_dump theo đúng version/roles/privileges
→ Lưu archive + database version + checksum
→ Restore vào database mới trên instance cô lập
→ Kiểm tra schema, constraints, indexes, row counts
→ App-level transactions và cutover policy
```

Cần xét:

- Database engine/version compatibility.
- Roles/permissions/extensions/collations.
- Large objects, sequences, triggers, stored procedures.
- Physical backup/WAL consistency nếu dùng PITR.
- Point-in-time target/LSN và log chain completeness.
- Tính nhất quán giữa nhiều databases/tables/shards.
- Connection string và TLS credentials.
- Application schema migration history.
- Query performance sau restore (statistics/indexes).

**Không hướng dẫn copy trực tiếp data directory của PostgreSQL/MySQL còn đang hoạt động bằng một lệnh tar rồi xem là backup online hợp lệ.** Dùng DB-native tools và runbook được thử nghiệm trên đúng engine version.

## 48. Giám sát sau phục hồi và đo RTO thực tế

| Chỉ số | Cần quan sát |
| --- | --- |
| Docker/Compose | Containers healthy, no unexpected recreates, image IDs |
| API | HTTP 2xx/4xx/5xx, p95/p99 latency, request timeouts |
| Database | Connection health, query errors, integrity, replication lag |
| Queue/event | Unacked messages, duplicate processing, event replay gaps |
| Storage | Volume mounts, disk/inodes, I/O latency, checksum sample |
| Security | Secrets/TLS valid, image digest/signature, audit anomalies |
| Recovery process | Start/end timestamps, manual steps, blockers, restore rate |
| User-facing | Synthetic transaction từ đường ingress/LB thật |
| Business | Order counts/reconciliation, inventory/payment invariants |

RTO tính theo lúc doanh nghiệp **đủ khả năng phục vụ được yêu cầu**, không theo lúc `docker compose up` trả về thành công. RPO tính theo **mốc dữ liệu được phục hồi so với trạng thái kỳ vọng**, không theo timestamp file tar.

Cần một observation window đủ dài trước khi đóng incident và giải phóng hệ thống cũ.

## 49. Troubleshooting: restore chạy nhưng dữ liệu sai

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra tiếp |
| --- | --- | --- |
| Image tag đúng nhưng hành vi khác | Tag đã thay, platform khác | Digest/image ID và manifest |
| Docker báo `No such image` | Registry unavailable, image archive thiếu | Image save/load và auth |
| `docker compose up` tạo data mới rỗng | Sai project/volume name | `docker volume inspect`, config model |
| Data files đầy đủ nhưng DB không lên | Backup không nhất quán, thiếu WAL | DB-native recovery logs |
| Backup tar checksum đúng nhưng nghiệp vụ thiếu | Recovery point quá cũ, không có logs | RPO/LSN và transaction audit |
| Permission denied trên `/data` | UID/GID/ACL/SELinux khác | `docker inspect .Mounts`, ownership |
| App ready nhưng request lỗi DB | Sai connection string/secrets | Protected config/dependency checks |
| API đọc được nhưng không ghi được | Volume được mount `ro` hoặc ACL | Kiểm tra intended promotion mode |
| Service dùng image CPU khác | Platform mismatch | OS/architecture manifests |
| Certificate validation lỗi | Missing/rotated CA/hostname | TLS chain/SAN, secret versions |
| Restore rất chậm | Disk/IO/network/compression | Resource metrics, archive size |
| Volume restore thiếu file | Archive paths/permissions mismatch | Tar listing/file count |
| Healthcheck pass nhưng count sai | Probe quá nông | Business data checks |
| Candidate trả 200 nhưng LB 502 | Firewall/network/DNS/port sai | Probe từ LB network |
| Project recovery va chạm primary | Trùng project/ports/volume names | Compose config, resource inventory |
| Restored app ghi lên DB production | Env/config bị lệch | Fail closed, network isolation |
| Registry cache còn nhưng release image mất | Nhầm build cache với image | Artifact retention policy |
| Data có duplicate records sau cutover | Retries/replay thiếu idempotency | DB/event reconciliation |
| Key backup bị mất | KMS/secret manager không phục hồi được | Key escrow/break-glass |
| Backup bị hỏng do ransomware | Trusted manifest vẫn bị thay? | Signature/immutable backups/forensics |
| Restore test vượt RTO | Quá nhiều bước thủ công, archive lớn | Automation/capacity/standby |
| Cluster còn tasks nhưng volume trống | Swarm task rescheduled sang node khác | Volume driver/replication design |

### Khi gặp lỗi, đừng sửa nhiều nơi cùng lúc

1. Xác nhận **đúng Docker context, image ref/digest, Compose project, volume name**.
2. Xác minh checksum/signature và archive manifest.
3. Đọc Docker logs/health/cgroup/network.
4. Đối chiếu data hashes/DB-native consistency.
5. So config/secret references/dependency addresses.
6. Chỉ sửa **recovery target**, không phá source/backup.
7. Chạy lại tests và cập nhật decision log.

## 50. Những sai lầm khiến “backup có rồi” nhưng vẫn không thể phục hồi

| Sai lầm | Hậu quả | Cách phòng |
| --- | --- | --- |
| Chỉ lưu image tag | Tag mutable trỏ bản khác | Ghi digest/image ID + provenance |
| Chỉ backup image | Không có DB/volume | Lập inventory state và data backup |
| Chỉ backup volume lúc DB đang ghi | Copy lệch trạng thái | DB-native/application-consistent backup |
| Để backup trên cùng ổ đĩa | Mất host mất cả backup | Offsite/immutable storage |
| Không backup config/secret refs | App phục hồi trỏ sai dependency | Versioned config + key recovery |
| Checksum và archive cùng bị sửa | “OK” giả | Signed manifest, ACL/immutable store |
| Không test restore | Không biết archive có mở được không | Scheduled drills |
| Restore đè volume nguồn | Mất chứng cứ và rollback | Target mới, read-only verification |
| Đổi Compose project name không kiểm tra | Volume mới rỗng | Explicit volume names + inspect |
| Chuyển traffic khi app chỉ `running` | Lỗi user-facing | Readiness + synthetic transactions |
| Quên RPO/LSN | Mất dữ liệu vượt mức cho phép | Recovery point approval |
| Cho hai bản cùng ghi | Split-brain | Single writer/fencing |
| Rollback image sau schema destructive | App cũ không hiểu dữ liệu | Expand-contract/migration plan |
| Backup không gồm khóa giải mã | Data không thể mở | KMS/key recovery drill |
| Dùng `down -v`/prune | Xóa state cần cứu | Chỉ cleanup theo phạm vi duyệt |
| Sao chép nguyên Docker data-root nóng | Metadata có thể hỏng | DB-native backups/official restore |
| Không kiểm tra platform | Image không chạy trên host mới | Multi-platform artifact inventory |
| Chỉ test curl localhost | LB/network bên ngoài lỗi | End-to-end ingress probes |
| Không lưu image/config/data mapping | Khó biết bộ artifact nào đi cùng nhau | Recovery manifest, commit/digest/LSN |

## 51. Checklist trước khi quyết định phục hồi

| Hạng mục | Điều cần có |
| --- | --- |
| Incident type và blast radius | Data loss, host failure, compromise hay deploy error |
| Owner/approval | Ai quyết định RPO, RTO và cutover |
| Target cô lập | New VM/project/volume, no accidental overwrite |
| Image | Approved digest/archive, platform và signature |
| Config | Compose/overrides/env references phiên bản đúng |
| Secrets | Key retrieval/rotation plan, TLS và IAM |
| Data | Application-consistent snapshot/DB backup + recovery point |
| Logs | WAL/binlog chain completeness nếu dùng PITR |
| Integrity | Hashes và trusted signed manifest |
| Availability | Backup store, registry/KMS/network access |
| Capacity | CPU/RAM/disk đủ giải nén/replay và verify |
| Permissions | UID/GID, ACL/SELinux, rootless mappings |
| Security | Scanner, isolation, trusted recovery host |
| Compatibility | DB engine/schema, runtime, image architecture |
| Rollback | Old state giữ nguyên; writers bị fence đúng |
| Evidence | Timestamps, commands và audit record |

**Không bắt đầu extract vào volume production nếu còn nghi ngờ artifact trust, backup consistency hoặc recovery target.**

## 52. Checklist nghiệm thu sau khi dựng candidate

| Kiểm tra | Bằng chứng |
| --- | --- |
| SHA256/signature | Archive/config/image identity match |
| Image identity | Digest hoặc image ID đúng manifest |
| Runtime | Đúng Engine/platform/Compose project |
| Volume | Đúng tên, mount path, mode, ownership |
| Config | Đúng version, dependency endpoints, nonsecret flags |
| Secrets | Đúng references/versions, quyền tối thiểu |
| Data | File hashes/DB consistency/record counts |
| Schema | Migration state, app version compatibility |
| Readiness | `/ready` phản ánh dữ liệu/dependencies thật |
| Business | Synthetic transaction và reconciliation |
| Network | API reachable từ ingress/LB network |
| RPO | Dữ liệu không cũ hơn recovery point được duyệt |
| RTO | Thời gian restore measured và mục tiêu đạt |
| Security | Không dùng compromised credentials hoặc untrusted artifact |
| Writes | Candidate read-only trước approval; single writer khi promote |
| Rollback | Route và data consistency plan kiểm chứng |
| Monitoring | 5xx, latency, CPU/memory, DB errors, audit |
| Documentation | Manifest, evidence, operator actions, follow-up fixes |

**Hoàn thành recovery** chỉ khi **đúng image + đúng config + đúng dữ liệu + đúng nghiệp vụ + đúng mục tiêu thời gian** và các bước thay traffic đã được phê duyệt.

## 53. Câu hỏi tự kiểm tra

1. Vì sao `docker compose up -d` thành công chưa chứng minh ứng dụng đã phục hồi đúng?
2. Ba loại đầu vào không thể thiếu trong quy trình restore của bài là gì?
3. Docker image archive có chứa named volume hoặc container writable layer không?
4. RPO và RTO khác nhau về ý nghĩa như thế nào?
5. Vì sao backup tar 30 phút tuổi không đáp ứng RPO 5 phút dù checksum đúng?
6. Tại sao image tag `latest` không đủ làm định danh release?
7. Registry manifest digest và local image ID có luôn giống nhau không?
8. Khi restore lên ARM64 thay vì AMD64, cần xác minh điều gì?
9. Vì sao build lại cùng Dockerfile chưa chắc tạo image y hệt?
10. Một recovery manifest nên lưu những metadata nào?
11. Vì sao backup cùng checksum file ở một nơi có thể chưa bảo đảm authenticity?
12. Integrity, authenticity và restorability khác nhau ở đâu?
13. Vì sao `tar` volume trong lúc database ghi có thể không nhất quán?
14. Crash-consistent snapshot khác application-consistent backup thế nào?
15. Khi nào cần DB-native logical backup hoặc PITR?
16. WAL/LSN và target time giúp đáp ứng RPO ra sao?
17. Nếu một WAL segment bị thiếu, PITR có thể gặp rủi ro gì?
18. Vì sao cần phân loại writable layer, volume, bind mount và external DB?
19. Config nào thường bị bỏ sót khi chỉ backup một `compose.yaml`?
20. Vì sao secret/key references phải được bảo vệ và diễn tập phục hồi riêng?
21. Tại sao không nên chép plaintext database password vào backup manifest?
22. Vì sao nên restore vào volume mới thay vì ghi đè volume nguồn?
23. Một Compose project name thay đổi có thể khiến dữ liệu “biến mất” như thế nào?
24. Tại sao `docker compose down -v` không nên là bước mặc định khi phục hồi?
25. UID/GID mismatch có thể gây những lỗi gì sau restore?
26. Vì sao SELinux, ACL và rootless mapping có thể ảnh hưởng file restored?
27. Bài lab dùng dữ liệu gì để mô phỏng workload có trạng thái?
28. Vì sao volume primary phải được cấp quyền cho UID 10001 trước khi chạy app?
29. Trong lab, `/ready` kiểm tra những điều gì?
30. Vì sao `/ready` của production không nên đọc toàn bộ dataset?
31. Vì sao phải dừng writer trước khi tạo `data-001.tar.gz` trong lab?
32. Archive và file `records.sha256` kiểm chứng hai khía cạnh nào khác nhau?
33. Khi `sha256sum -c` đạt, vì sao vẫn phải giải nén và chạy app?
34. Vì sao `tar -tzf` cần chạy trước khi extract?
35. Negative test với volume không rỗng giúp tránh loại lỗi gì?
36. Vì sao helper restore dùng `--network none` vẫn không đủ để tin một archive không rõ nguồn?
37. Bài lab dùng cách nào xác định image load có đúng artifact?
38. Vì sao chạy `docker image load` trên cùng Engine chưa chứng minh mất host vẫn khôi phục được?
39. Cách đặt `DATA_VOLUME` và project recovery giúp tách primary thế nào?
40. Vì sao recovery candidate nên có `DATA_ACCESS_MODE=ro` và `APP_READ_ONLY=1`?
41. Những kết quả `/records`, `/ready`, `/version` nào cần khớp trước promotion?
42. Vì sao rollback traffic không tự rollback database writes?
43. Split-brain phát sinh khi cả primary và restored candidate cùng ghi như thế nào?
44. Khi nào cần dùng expand–contract schema migrations?
45. Vì sao Docker Swarm overlay network không thay replication của local volume?
46. Nếu máy phục hồi mới không truy cập KMS, hệ thống có thể khôi phục không?
47. Những metrics nào dùng để xác nhận ứng dụng phục hồi thực sự đã phục vụ users?
48. Vì sao RTO nên đo đến khi giao dịch nghiệp vụ hoàn thành, không dừng ở Docker healthy?
49. Khi nghi ngờ ransomware, vì sao recovery point trước compromise và secret rotation quan trọng?
50. Một restore drill tốt phải ghi lại những bằng chứng nào để lần khôi phục tiếp theo đáng tin hơn?

**Ghi nhớ:** **Phục hồi Docker không phải chỉ chạy lại container**. Một bản phục hồi đáng tin phải có **image artifact đúng digest/ID**, **cấu hình và secret references đúng phiên bản**, **data backup nhất quán và xác minh được**, cộng với recovery manifest bảo vệ RPO/RTO. Phân biệt checksum, authenticity và restore test; **không coi archive đọc được là dữ liệu nghiệp vụ đúng**. Hãy **dựng trên volume/project mới, kiểm chứng image/config/data và chạy thử ở chế độ read-only trước khi nhận traffic**. Giữ original state để điều tra, kiểm soát chỉ một writer, bảo vệ khả năng rollback và đo kết quả từ phía người dùng. **Recovery đạt yêu cầu khi application, dữ liệu, bảo mật và SLO đều được kiểm chứng bằng bằng chứng thực**, không phải chỉ bằng `docker ps` hoặc file backup tồn tại.
