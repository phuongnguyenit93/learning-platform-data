# Đánh giá mất kết nối, đầy dung lượng và lỗi lưu trữ

Một API báo “database unavailable”, nhưng người dùng có thể đang gặp ít nhất ba sự cố rất khác nhau: **đường kết nối tới dữ liệu bị gián đoạn**, **không gian lưu trữ/giới hạn tài nguyên đã cạn**, hoặc **hệ thống lưu trữ không còn đọc/ghi đáng tin cậy**. Các tình huống có thể nối tiếp nhau: một replication slot bị kẹt giữ WAL làm đầy filesystem; database từ chối ghi; connection pool ứng dụng dồn ứ; khách hàng cuối cùng chỉ thấy timeout. Nếu chẩn đoán nhầm là lỗi mạng và tăng retry, đội ứng cứu có thể làm cạn thêm kết nối và dung lượng. Nếu xóa các file WAL để “giải phóng chỗ”, có thể làm hỏng khả năng phục hồi dữ liệu.

Bài thuộc chương **Sự cố dữ liệu** của module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu là phát hiện và phân cấp tác động theo hành trình dịch vụ, tổ chức Incident Command, xác định điểm nghẽn, giảm thiểu an toàn, bảo vệ dữ liệu còn nguyên vẹn, xác nhận khôi phục, truyền thông khẩn cấp, viết postmortem không đổ lỗi, cải tiến runbook và thực hành diễn tập.

> **Nguyên tắc:** “Không kết nối được” **không chứng minh dữ liệu đã mất**. “Ổ đầy” **không cho phép xóa tùy ý**. “Pod Running” hoặc “database trả lời lại” **không chứng minh ghi bền vững, dữ liệu đúng hoặc backlog đã được xử lý**. Phải phân biệt triệu chứng ở ứng dụng, mạng, dịch vụ dữ liệu, filesystem/volume và thiết bị lưu trữ, rồi chọn thao tác có quyền và có khả năng kiểm chứng.

Những mức SEV, ngưỡng, tên dịch vụ, câu lệnh quan sát và tình huống trong bài **chỉ để đào tạo**, không phải chính sách hay hướng dẫn thực thi sản xuất đã được phê duyệt. Mọi thao tác thay đổi đường ghi, xóa dữ liệu, resize disk, restart database, failover, restore hoặc thay đổi quyền phải theo runbook, thẩm quyền, yêu cầu bảo mật và quy trình quản lý thay đổi tương ứng.

## 1. Nhìn từ người dùng xuống tầng lưu trữ

### 1.1. Đường đi của một giao dịch dữ liệu

```mermaid
flowchart TD
    U["Người dùng / Client"] --> G["Gateway / Load Balancer"]
    G --> A["Application / Connection pool"]
    A --> N["DNS / Network / TLS / Auth"]
    N --> P["DB endpoint / Proxy"]
    P --> DB["Database Engine"]
    DB --> FS["Filesystem / Volume / Tablespace"]
    FS --> ST["Block Storage / Device / Cloud"]
    DB --> WAL["WAL / Transaction Log"]
    WAL --> REP["Standby / CDC / Backup"]
    DB --> Q["Outbox / Queue / Search / Warehouse"]
```

Một lỗi tại tầng thấp có thể biểu hiện ở nhiều tầng cao. Ví dụ thao tác ghi dữ liệu chậm do fsync hoặc I/O lỗi có thể làm transaction mở lâu, cạn connection pool, khiến gateway timeout. Khi đó sửa cấu hình gateway không xử lý được nguồn lỗi.

### 1.2. Phân loại theo nơi đứt gãy

| Nhóm | Điểm lỗi có thể có | Triệu chứng | Điều chưa thể kết luận |
|---|---|---|---|
| **Mất kết nối** | DNS, route, network, TLS, proxy, auth, DB listener | Connection refused, connect timeout, reset, handshake lỗi | Tập dữ liệu đã mất hoặc disk hỏng |
| **Cạn kết nối** | Pool ứng dụng, proxy/server session limit | Pending acquisition tăng, pool timeout, quá nhiều client | Mạng có lỗi hoặc DB storage đầy |
| **Đầy dung lượng** | Filesystem bytes, volume, tablespace, WAL, temp, object quota | `ENOSPC`, “No space left”, allocation error, write reject | Toàn bộ DB không còn đọc được hoặc không còn dữ liệu |
| **Hết inode/quota** | Inode, per-user/project quota, container ephemeral storage | Không tạo được file mới dù còn GB, quota exceeded | Disk vật lý hết byte |
| **Lỗi lưu trữ** | Block device, filesystem, cloud volume, controller, object store | `EIO`, read-only remount, fsync error, timeout, corruption | Có thể sửa bằng xóa file hoặc restart |
| **Replica/đường đọc phụ** | Standby, cache, read model, CDC | Đọc cũ, không thấy ghi, replica lag | Ghi đã ACK ở nguồn chuẩn biến mất |

Phân loại **nhiều nhãn khi cần**: primary disk full và standby replication lag tăng có thể đồng thời gây mất write availability lẫn suy giảm freshness.

### 1.3. Bốn chiều tác động luôn phải kiểm tra

- **Availability:** người dùng đọc/ghi qua đường phục vụ có hoàn tất đúng thời hạn không?
- **Durability/completeness:** những thao tác đã được xác nhận commit còn bền vững và có thể phục hồi không?
- **Correctness:** dữ liệu đang đọc/ghi có đúng bất biến, trạng thái, tenant và quan hệ nghiệp vụ không?
- **Freshness:** bản sao, cache, CDC, báo cáo có cập nhật đủ mới cho người sử dụng không?

Không thể dùng một metric như `DB up`, `disk_used_percent` hoặc `pod Ready` để thay toàn bộ bốn câu hỏi.

## 2. Triage đầu tiên: đóng khung thời gian và hậu quả

### 2.1. Mô tả sự cố bằng hành trình người dùng

Một mô tả hữu ích:

> “Từ 10:12 ICT, 14% yêu cầu tạo đơn của tenant nhóm A timeout. Các request bị kẹt khi chờ kết nối tới database. Trên primary, filesystem chứa transaction log đang gần giới hạn; chưa biết các yêu cầu timeout đã commit hay chưa.”

Tốt hơn nhiều so với “DB chết” vì đã phân biệt **hậu quả**, **tín hiệu** và **chưa biết**.

Trong vòng triage đầu, ghi:

1. **Hành trình và deadline:** checkout, chuyển tiền, xác thực, báo cáo, cập nhật tồn kho, ingest event.
2. **Đọc hay ghi:** read-only vẫn dùng được? ghi đã được từ chối hay bị timeout sau commit?
3. **Phạm vi:** tenant, vùng, shard, AZ, phiên bản app, endpoint, loại giao dịch.
4. **Từ khi nào:** first failure, peak impact, latest known good và sự kiện thay đổi gần đó.
5. **Chất lượng telemetry:** tín hiệu còn cập nhật không, sample count và độ bao phủ có đủ không?
6. **Rủi ro dữ liệu:** có commit đã ACK, transaction pending, backup/replica và RPO chưa kiểm chứng?
7. **Đường tác động phụ:** queue, CDC, WAL retention, payment partner, email, billing hoặc job đang chạy.
8. **Người có quyền:** IC, service owner, DBA, storage/SRE, network, business/security khi phù hợp.

### 2.2. Mốc sự cố có thể lệch nhau

Một timeline ví dụ:

| Mốc | Giờ giả định | Ý nghĩa |
|---|---|---|
| Storage dùng 92% | 10:02 | Tín hiệu cảnh báo sớm; chưa chắc đã gây tác động |
| WAL tăng bất thường | 10:07 | Có thể liên quan replication slot/transaction load |
| Ghi đầu tiên thất bại | 10:12 | Bằng chứng availability bị ảnh hưởng |
| Client timeout | 10:13 | Hậu quả người dùng đã xuất hiện |
| IC tiếp nhận | 10:15 | Bắt đầu điều phối incident |
| Tạm dừng batch phụ có quyền | 10:18 | Mitigation không đồng nghĩa disk đã an toàn |
| Chứng minh ghi mới thành công | 10:26 | Cần đối soát pending và độ bền sau thời điểm này |

**Mốc hết 5xx không tự là mốc kết thúc tổn hại dữ liệu**. Một số giao dịch timeout trước đó có thể đã commit; backlog phía sau có thể vẫn đang tăng.

## 3. Phân biệt lỗi kết nối bằng giai đoạn thất bại

### 3.1. Connect, authenticate, acquire và execute khác nhau

```text
Client request
  -> DNS resolution
  -> TCP/network route
  -> TLS negotiation
  -> authentication/authorization
  -> borrow connection from app/proxy pool
  -> send SQL/command
  -> wait for query/transaction
  -> receive result/commit acknowledgement
```

Một hệ thống có thể đo thứ tự khác nhau: pool acquisition có thể xảy ra trước việc tạo connection mới; proxy có thể dùng session pooling, transaction pooling hoặc multiplexing. Điều quan trọng là **instrumentation định nghĩa rõ khoảng thời gian đo**.

| Triệu chứng | Khả năng liên quan | Kiểm tra độc lập |
|---|---|---|
| `name resolution failed` hoặc chỉ một vùng resolve sai | DNS, resolver cache, endpoint failover | Bản ghi DNS tại vùng, TTL, resolver telemetry |
| `connection refused` | Listener/proxy không nhận, firewall reject, endpoint sai | Endpoint thực, listener health, network policy và port |
| `connect timeout` | Route, firewall drop, network partition, saturation hoặc server chưa xử lý accept | Traceroute theo chính sách, TCP telemetry, network flow, server logs |
| `TLS handshake error` | Chứng chỉ, trust chain, phiên bản TLS, clock skew | Cert validity, client/server versions, handshake logs |
| `authentication failed` | Secret/credential, quyền, token expiry, auth backend | Audit xác thực, rotation timeline, không lộ secret |
| `pool acquire timeout` | Connection bị giữ lâu, leak, pool limit, proxy/DB limit | Active/idle/pending, hold time, connection budget |
| `statement timeout` | Query chậm, lock/I/O hoặc DB bị nghẽn | Query/wait events, execution vs lock wait |
| `connection reset after commit attempt` | Mạng/proxy/DB đóng kết nối sau khi lệnh có thể đã commit | Transaction ID/idempotency key, server audit và đối soát |

**Không thay câu “connect timeout” bằng “DB down”.** Có thể database vẫn phục vụ những client khác hoặc sự cố chỉ ở một path mạng.

### 3.2. Cạm bẫy kiểm tra một điểm duy nhất

- Lệnh kết nối từ bastion thành công không chứng minh **pod ứng dụng ở vùng khác** cũng kết nối được.
- DNS resolve được không chứng minh **TLS/auth/SQL** hoạt động.
- Port mở không chứng minh **transaction commit** được.
- Database trả `SELECT 1` không chứng minh tablespace ghi còn dung lượng.
- Một replica đọc thành công không chứng minh primary ghi khỏe.
- Một health check liên tục vẫn xanh dù connection pool phục vụ người dùng đã cạn.

Bài kiểm tra end-to-end nên xuất phát từ **đúng đường mạng, role, tenant, quyền và thao tác nghiệp vụ** đang bị ảnh hưởng, sử dụng dữ liệu kiểm thử an toàn theo policy.

## 4. Cạn connection pool có thể giống hệt lỗi mạng

### 4.1. Ba nơi có thể hết kết nối

| Tầng | Giới hạn | Đo thế nào |
|---|---|---|
| **Application pool** | Số connection mà một process/pod được mượn đồng thời | `active/borrowed`, `idle`, `pending`, acquisition wait, hold time |
| **Connection proxy** | Client sessions, server sessions, queue của proxy | Pool/client/server metrics và wait queue của proxy |
| **DB server** | Session/process/connection capacity, reserved slots | Số session theo app, errors khi mở connection, resource budget |

Một DB có thể có nhiều slot trống nhưng app vẫn hết pool vì **mượn connection quá lâu** hoặc không trả. Ngược lại tăng pool của 20 pod có thể làm server hết slot thực.

### 4.2. Ví dụ tính giới hạn lý thuyết

```text
20 pods x 18 connections/pod = 360 potential app connections

DB max_connections = 300 (giả định)
Còn service khác + admin/reserved connections
=> Trần app > ngân sách server nếu các pool mở đồng thời
```

Đây là **trần lý thuyết**, không phải số đang mở thực tế. Với PgBouncer hoặc proxy, số server sessions có thể khác số client connections, tùy mode. Không mặc định tăng `max_connections`: mỗi session tốn memory/tài nguyên, và thêm concurrency có thể tăng lock/I/O contention.

### 4.3. Cách xác minh

1. Đo acquisition wait và pending trên **các pod đang lỗi**, không chỉ trung bình toàn deployment.
2. So số borrowed/idle với DB session thực và proxy telemetry.
3. Xem các transaction chờ lock hoặc storage I/O giữ connection lâu.
4. Kiểm tra retry storm, autoscale, job/batch mở pool riêng, connection leak.
5. Phân biệt connection đã mượn nhưng **DB ở trạng thái `idle`** với connection thật sự rảnh ở app.
6. Chỉ đổi pool/concurrency/admission control khi đã đánh giá tác động và có người có quyền.

Pool saturation đôi khi là **hậu quả của disk write latency**. Nếu không nhìn đường ghi dưới DB, giảm acquire timeout chỉ làm ứng dụng thất bại sớm hơn.

## 5. “Đầy dung lượng” không chỉ là một tỷ lệ phần trăm

### 5.1. Phân biệt các loại giới hạn

| Tài nguyên | Ví dụ thiếu | Cách biểu hiện |
|---|---|---|
| **Filesystem bytes** | Volume chứa data/WAL/log gần 100% | Không cấp phát thêm block; `ENOSPC` |
| **Inode** | Hàng triệu file nhỏ, hết inode nhưng còn byte | Không tạo thêm file hoặc directory entry |
| **User/project quota** | Quota của user/pod/namespace chạm ngưỡng | `EDQUOT` / quota exceeded, dù filesystem còn dung lượng |
| **Container ephemeral storage** | Local logs/tmp/layers vượt giới hạn | Eviction, crash, write failure, node pressure |
| **Persistent volume/PVC capacity** | Volume của DB không còn free blocks | Ghi DB thất bại, PVC pressure |
| **Tablespace** | Một tablespace riêng đầy, tablespace khác còn trống | Chỉ những bảng/index trên tablespace đó lỗi |
| **WAL/transaction log** | WAL giữ lại do slot/replica/backup lag | Filesystem WAL đầy, commit có thể thất bại |
| **Temp/sort spill** | Query lớn ghi file tạm ở filesystem hạn chế | Query lỗi/tắt, không nhất thiết data volume đầy |
| **Backup/snapshot retention** | Snapshot, local backup, archive giữ quá nhiều | Dung lượng còn lại giảm, khả năng khôi phục phụ thuộc retention |
| **Object storage quota/limit** | Bucket/account limit, request/throttle, multipart upload chưa hoàn thành | Upload/write bị từ chối hoặc chậm, lỗi khác tùy nhà cung cấp |
| **Thin-provisioned storage** | Guest volume thấy còn chỗ nhưng pool backend cạn | I/O/write failure, không thể suy từ `df` trong guest |

**Không lấy filesystem của shell đang đứng làm đại diện cho database.** Đường data, WAL, temp, logs, backups và persistent volumes có thể nằm trên mount/thiết bị khác nhau.

### 5.2. Sự khác nhau giữa dung lượng logic và vật lý

- `df -h` là cách xem dung lượng filesystem theo mount, không cho biết thiết bị backend có đủ physical blocks hay không.
- `df -i` xem inode, không phát hiện quota của cloud provider.
- `du` đo phần dữ liệu có thể đi qua theo đường thư mục và quyền; có thể không trùng với `df` vì file đã bị unlink nhưng process còn giữ handle, snapshots, filesystem metadata hoặc reserved blocks.
- Database statistics có thể cho biết kích thước object logic nhưng **không phải free space của mọi mount**.
- Một Kubernetes PVC hiển thị requested size không tự chứng minh filesystem đã được resize, node backend khỏe, hoặc quota object storage còn.

Nếu `df` báo gần đầy nhưng `du` không giải thích được, **không xóa ngẫu nhiên**. Hỏi storage/DB owner để kiểm tra open handles, mount, snapshots và backend accounting.

## 6. Vì sao WAL, replication slot và temp files gây sự cố

### 6.1. WAL là thành phần phục hồi, không phải log ứng dụng thông thường

Trong các DB dùng write-ahead log, dữ liệu được ghi log bền vững theo cơ chế để hỗ trợ recovery/replication. WAL có thể tăng vì:

- Ghi/update/delete hoặc bulk import tăng đột biến.
- Một replica/CDC subscriber chậm hoặc mất kết nối.
- Replication slot chưa được tiêu thụ, giữ WAL chưa thể thu hồi.
- Archive hoặc backup process bị lỗi làm WAL không được xử lý theo cấu hình.
- Một transaction hoặc snapshot dài ảnh hưởng giữ tài nguyên và maintenance.
- Workload tạo nhiều index/table changes trong một batch/migration.

Khi filesystem chứa WAL đầy, hậu quả có thể lan tới **khả năng commit và khởi động an toàn**. Tuyệt đối **không xóa thủ công file WAL trong thư mục dữ liệu** hoặc chỉnh checkpoint/slot để “giải phóng gấp” khi chưa có runbook và DBA xác nhận hậu quả về durability/RPO.

### 6.2. Sơ đồ chuỗi lan truyền

```mermaid
flowchart TD
    A["Replica / CDC consumer mất tiến độ"] --> B["WAL retention / slot giữ log"]
    B --> C["WAL filesystem free space giảm"]
    C --> D["DB write/fsync fail hoặc chậm"]
    D --> E["Transaction giữ connection lâu / rollback"]
    E --> F["App pool pending và timeout tăng"]
    F --> G["Client retry tăng thêm tải"]
    G --> H["Hậu quả người dùng và nguy cơ mất/nhân đôi thao tác"]
    B --> I["Cần đánh giá RPO, replication, retention"]
```

Đường này **không phải định luật cho mọi DB**, nhưng là một cơ chế thường cần nghĩ tới. Giải quyết chỉ ở connection pool có thể che dấu disk pressure đang tăng.

### 6.3. Temp files và query spills

Một query sort/hash lớn có thể sinh file tạm, nhất là khi thiếu memory hoặc plan/giới hạn không phù hợp. Nếu temp filesystem riêng đầy:

- Truy vấn có thể lỗi trong khi các bảng dữ liệu nguồn còn đầy đủ.
- Batch/report có thể bị gián đoạn, tạo backlog.
- Retry query nặng có thể tiếp tục làm tình trạng tệ hơn.
- Quá tải I/O có thể ảnh hưởng giao dịch trên cùng thiết bị.

Có thể **hoãn workload báo cáo hoặc giảm concurrency theo quyền** để chặn tăng thêm, nhưng không xóa temp files đang được DB quản lý bằng tay. Cần owner xác nhận lifecycle của file và recovery sau query failure.

### 6.4. Inode và quota: tỷ lệ GB không đủ

Filesystem có thể báo 40% dung lượng nhưng đã hết inode vì dữ liệu tạo hàng triệu file nhỏ. Một namespace có thể chạm project quota dù volume vật lý rộng. Do đó cần xem **bytes, inode, quota và nơi thực tế đặt dữ liệu**. Mỗi nguồn có giới hạn, quyền truy cập và cách mở rộng khác nhau.

## 7. Lỗi I/O và filesystem: dấu hiệu cần bảo toàn thay vì retry bừa

### 7.1. Các lỗi lưu trữ không cùng nghĩa

| Hiện tượng | Diễn giải khả dĩ | Điều cần làm trước khi chữa |
|---|---|---|
| `ENOSPC` / “No space left” | Thiếu block/inode hoặc hạn mức tương ứng | Xác định mount/quota và tác nhân tăng dung lượng |
| `EDQUOT` | Quota vượt giới hạn | Kiểm tra policy quota, namespace/project/user |
| `EIO` / I/O error | Thiết bị, filesystem, backend hoặc đường I/O lỗi | Bảo toàn chứng cứ, kiểm tra volume health, data integrity |
| Filesystem **read-only** ngoài ý muốn | Hệ thống có thể tự bảo vệ sau lỗi hoặc cấu hình bị thay đổi | Xác minh nguyên nhân, tránh remount ghi thiếu kiểm tra |
| I/O latency/timeout tăng | Storage throttling, volume/backend quá tải hoặc network storage | Latency, queue depth, IOPS/throughput và error trend |
| Checksum/page corruption | Khả năng dữ liệu vật lý bị hỏng, cần xác minh nguồn chuẩn | DBA/storage owner, snapshot/backup được kiểm chứng |
| Volume detached/unmounted | PVC/device/attach controller hoặc topology trục trặc | Xem trạng thái volume và rủi ro nhiều writer |
| Object store trả lỗi/throttle | Quota, request limit, auth, endpoint hoặc backend | Phân biệt 403/429/5xx, retry policy và trạng thái object |

**Lỗi I/O không phải cứ tăng retry là an toàn.** Với ghi dữ liệu, cần hiểu transaction đã được commit hay chưa; với object upload, có thể có multipart upload hoặc object version đã hình thành một phần theo semantics provider.

### 7.2. Đọc được dữ liệu không chứng minh vẫn ghi bền vững được

Một database có thể vẫn trả SELECT từ cache hoặc dữ liệu đã đọc trước đó, trong khi fsync/ghi WAL thất bại. Kiểm tra availability phải tách **read path** và **write path**; việc thử ghi vào production chỉ thực hiện bằng **synthetic transaction đã được thiết kế sẵn**, có quyền và cleanup được phê duyệt. Không tự tạo bản ghi “test” trên dữ liệu thật rồi xóa thủ công.

### 7.3. Sự khác nhau giữa corruption và không khả dụng

- **Không thể đọc vì I/O timeout** chưa đủ chứng minh dữ liệu trên disk đã hỏng.
- **Có checksum mismatch hoặc page corruption được xác minh** là bằng chứng liên quan tính toàn vẹn vật lý, cần DBA xử lý.
- **Replica còn đọc được** không tự chứng minh replica có toàn bộ commit đã ACK.
- **Backup tồn tại** không chứng minh backup nhất quán/khôi phục được.
- **Disk health xanh** từ một provider vẫn có thể đi kèm lỗi ứng dụng do quota/mount/connection.

Khi nghi corruption, ưu tiên bảo vệ bản có thể dùng được, log và bản sao; không chạy filesystem repair “online” hoặc ghi đè thiết bị mà chưa có kế hoạch được chủ hệ thống phê duyệt.

## 8. Bằng chứng ở hệ điều hành và Kubernetes: chỉ quan sát

### 8.1. Lệnh Linux có tính quan sát

Các lệnh dưới đây chỉ để minh họa cách đặt câu hỏi; **không mặc định môi trường Windows, container hoặc cloud đều có những lệnh này**. Thực thi theo quyền truy cập và runbook, ưu tiên snapshot từ nền tảng giám sát khi lệnh có thể tiêu tốn tài nguyên.

```bash
# Xem filesystem và mount đang gắn, không xóa dữ liệu
df -h
df -i

# Xem thiết bị/volume theo khả năng của host
lsblk

# Xem mount và kiểu filesystem
mount
```

**Cách đọc:** cần biết **mount chính xác của data, WAL, temp, log, snapshot và backup**. `df -h` còn free bytes nhưng `df -i` 100% có thể lý giải lỗi tạo file. Trên môi trường container, mount trong pod và mount node có thể khác; thông tin guest filesystem không thay cho backend cloud capacity.

Nếu công cụ `iostat` và quyền truy cập được cung cấp, có thể xem các chỉ số đọc/ghi, hàng đợi và thời gian chờ theo thiết bị; **không suy ngay một ngưỡng `await` cố định là lỗi** vì đặc điểm volume/SSD/network storage khác nhau.

### 8.2. Quan sát Kubernetes bằng thao tác đọc

```bash
# Chỉ dùng tại cluster và namespace được ủy quyền
kubectl get pods -n <namespace>
kubectl get pvc -n <namespace>
kubectl describe pvc <pvc-name> -n <namespace>
kubectl get events -n <namespace>
```

Trong thực tế phải thay placeholder bằng giá trị được phép và không tự sửa PVC. Các lệnh có thể yêu cầu quyền RBAC, và kết quả `Bound` không chứng minh filesystem đã được mở rộng ở node, app mount đúng, hay volume backend không có lỗi.

Các dấu hiệu cần xem trong dữ liệu nền tảng:

- PVC/volume actual capacity và resize state.
- Events: mount/attach failure, node disk pressure, eviction, write errors.
- Container restart và ephemeral storage usage.
- Storage-class/volume topology và lỗi multi-attach.
- Latency, IOPS/throughput/throttling theo volume.
- Readiness/liveness và log ứng dụng **không được dùng một mình** để kết luận khả năng ghi bền vững.

### 8.3. Lệnh không nên ứng biến trong incident

Không chạy tùy tiện các kiểu thao tác sau chỉ để làm dashboard xanh:

- Xóa file trong **database data directory, WAL, journal, checkpoint**.
- Xóa backup, snapshot, audit log, replication slot hoặc DLQ thiếu phân tích/approval.
- `fsck` hoặc sửa filesystem trên thiết bị đang mount và ghi.
- Format/reinitialize, force attach vào hai writer hoặc remount read-write khi có lỗi I/O.
- Restart/failover hàng loạt trước khi biết durability, leader fencing và RPO.
- Tăng disk quota/pool bằng một cách vượt thẩm quyền hoặc gây cạnh tranh tài nguyên.
- Bỏ qua retry/offset/event đã ACK để làm số backlog giảm.

Mọi thay đổi production cần kế hoạch hậu quả, quyền và xác minh. Các thao tác quan sát cũng nên **giới hạn tải, tần suất và dữ liệu nhạy cảm**.

## 9. PostgreSQL: những truy vấn đọc giúp định vị ảnh hưởng

### 9.1. Phạm vi và hạn chế

Các ví dụ PostgreSQL sử dụng SELECT và view/hàm thống kê, giả định phiên bản có các cột tương ứng và **quyền giám sát hợp lệ**. Chúng không phải script chuẩn cho mọi phiên bản hoặc dịch vụ managed. Dữ liệu `pg_stat_activity` và `pg_replication_slots` có thể cần quyền riêng. Đọc snapshot tại một thời điểm **không đo được trend** và không chứng minh data correctness.

### 9.2. Xem session và transaction chờ đợi

```sql
SELECT
    application_name,
    state,
    wait_event_type,
    wait_event,
    COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state, wait_event_type
ORDER BY sessions DESC
LIMIT 50;
```

Nếu cần xem transaction lâu đang giữ kết nối:

```sql
SELECT
    pid,
    application_name,
    state,
    now() - xact_start AS transaction_age,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start
LIMIT 50;
```

Không kết luận disk đầy chỉ vì session chờ I/O; cũng không kết luận network lỗi chỉ vì session biến mất. Cần đối chiếu app acquisition latency, DB logs, filesystem/volume và sự kiện hạ tầng cùng thời điểm.

### 9.3. Đo kích thước database logic

```sql
SELECT
    current_database() AS database_name,
    pg_database_size(current_database()) AS database_bytes,
    pg_size_pretty(pg_database_size(current_database())) AS database_size;
```

Kích thước database logic **không phải free space của filesystem**. Nó có thể không phản ánh hết WAL, archive, backup, temp files và volume khác. Khi DB không truy cập được, không ép chạy truy vấn này; dùng telemetry từ tầng storage/managed service.

### 9.4. Phát hiện slot có nguy cơ giữ WAL

```sql
SELECT
    slot_name,
    slot_type,
    active,
    restart_lsn,
    confirmed_flush_lsn
FROM pg_replication_slots
ORDER BY slot_name;
```

- `restart_lsn` gợi ý WAL cũ nhất có thể cần giữ cho slot.
- `confirmed_flush_lsn` có ngữ nghĩa với logical slot, có thể NULL ở slot physical.
- `active=false` chỉ là snapshot; cần lịch sử tiến độ, nguồn phụ thuộc và retention.
- Một slot lâu không tiến có thể giữ WAL, nhưng **không được drop slot tùy tiện** để giải phóng dung lượng; sẽ ảnh hưởng khả năng tiếp tục CDC/replication.

### 9.5. Phân biệt primary có standby nào đang nhận WAL

```sql
SELECT
    application_name,
    state,
    sync_state,
    sent_lsn,
    flush_lsn,
    replay_lsn,
    replay_lag
FROM pg_stat_replication
ORDER BY application_name;
```

Một standby mất kết nối có thể **không xuất hiện** trong kết quả. `replay_lag` có thể NULL khi không có hoạt động phù hợp, **không được diễn giải NULL=0**. Lag theo tiến độ WAL **không phải bằng chứng các order đã được nhân bản đúng theo nghiệp vụ**.

### 9.6. Gắn metric DB với storage và người dùng

Đối chiếu theo cùng cửa sổ:

| Nguồn | Dấu hiệu | Điều xác minh tiếp |
|---|---|---|
| App trace | Connect/acquire/query/commit wait | Giai đoạn nào thực sự nghẽn? |
| DB sessions | Wait event, transaction age, số connection | Có lock/I/O, connection holding hoặc capacity pressure? |
| DB/storage logs | fsync/write/ENOSPC/EIO | Mount/volume nào, lỗi mới hay lặp lại? |
| Filesystem/volume | Free bytes/inode/quota, latency/IO errors | Có tăng/giảm, backend capacity có đủ? |
| WAL/replication | Slot progress, backlog, receiver health | Có rủi ro RPO, WAL retention hoặc replica stale? |
| Business SLI | Giao dịch commit, đọc đúng, hậu quả người dùng | Đã phục hồi thực sự chưa? |

## 10. Tính tốc độ cạn dung lượng thay vì chỉ nhìn “% used”

### 10.1. Bài toán dung lượng có yếu tố thời gian

Giả sử WAL filesystem 500 GiB, hiện còn 35 GiB khả dụng; mỗi phút WAL được tạo 2 GiB và được tái sử dụng/archived thực tế 1 GiB trong điều kiện hiện tại.

```text
net_growth_rate = produced_per_minute - reclaimed_per_minute
                = 2 GiB/min - 1 GiB/min = 1 GiB/min

approx_time_to_full = free_space / net_growth_rate
                    = 35 GiB / 1 GiB/min = 35 minutes
```

Đây chỉ là **ước lượng theo tốc độ ổn định**, không phải dự báo chính xác hoặc lời hứa thời điểm hết chỗ. Khi workload thay đổi, backup lỗi tiếp, retention tăng hoặc filesystem reserved space xuất hiện, thời gian có thể ngắn hơn nhiều. Nếu tốc độ tăng ròng không dương, công thức “time to full” không áp dụng.

### 10.2. Những số cần theo dõi song song

- **Free space thực sự có thể cấp phát** bởi DB trên đúng mount, không chỉ total capacity.
- **Rate of growth** và **rate of reclamation** theo cửa sổ ổn định, phân biệt batch/peak.
- **Inode available** và quota còn lại.
- **WAL bytes retained** do các consumers/slots/archiver, và backlog theo thời gian.
- **Volume expansion lead time** và giới hạn provider/storage class đã được phê duyệt.
- **Headroom cho recovery**: restart, checkpoint, repair, compaction hoặc replay có thể cần thêm dung lượng.
- **Nguồn log/metrics còn mới**: dashboard tự đứng khi ingest log thất bại có thể che giai đoạn cuối.

Không chờ filesystem đạt 100% mới chuyển cấp; mức ưu tiên hành động tùy **hậu quả, rủi ro không thể đảo ngược và tốc độ cạn dung lượng**.

## 11. Cây quyết định: tách lỗi kết nối, dung lượng và I/O

```mermaid
flowchart TD
    A["User báo DB/storage unavailable hoặc chậm"] --> B["Xác định read/write journey, tenant, vùng và commit uncertainty"]
    B --> C{"Lỗi trước khi SQL tới DB?"}
    C -->|"Có/khả nghi"| D["Xem DNS, TCP, TLS, Auth, Pool/proxy và DB listener"]
    C -->|"Không/chưa rõ"| E["Xem DB wait, filesystem, volume, WAL và I/O errors"]
    D --> F{"Pool acquire/DB slots cạn?"}
    F -->|"Có"| G["Phân biệt leak, long transaction, retry, connection budget"]
    F -->|"Không"| H["So network/auth/DNS/endpoint theo đúng client path"]
    E --> I{"ENOSPC/EDQUOT hoặc bytes/inodes/quota chạm giới hạn?"}
    I -->|"Có"| J["Khoanh mount, WAL/temp/log/PVC và nguồn tăng; giữ chứng cứ"]
    I -->|"Không"| K{"EIO/read-only/latency bất thường?"}
    K -->|"Có"| L["Kích hoạt DBA/storage owner; bảo vệ dữ liệu và kiểm tra integrity"]
    K -->|"Không"| M["Xem lock/CPU/IO, replica hoặc đường phụ khác"]
    G --> N["IC chọn mitigation nhỏ nhất có quyền"]
    H --> N
    J --> N
    L --> N
    M --> N
    N --> O["Xác minh no new harm, user journey, WAL, integrity và backlog"]
    O --> P{"Các recovery gates đạt?"}
    P -->|"Chưa"| B
    P -->|"Đạt / residual được giao owner"| Q["Monitoring/resolved theo policy, postmortem"]
```

Đây là **cây định hướng**, không phải các nhánh loại trừ nhau. Một disk bị lỗi có thể đồng thời gây query timeout và connection pool saturation. Cần giữ một danh sách **observed / suspected / unknown** và cập nhật khi có bằng chứng.

## 12. Chọn mitigation an toàn theo loại sự cố

### 12.1. Ma trận khống chế

| Nhánh | Điều có thể làm theo runbook được ủy quyền | Rủi ro/trade-off |
|---|---|---|
| DNS/route/proxy lỗi | Kiểm tra endpoint, route dự phòng hoặc failback theo thiết kế | DNS cache, session cũ, split-brain nếu route sai writer |
| Auth/TLS lỗi | Khôi phục credential/cert/config từ nguồn đáng tin theo quyền | Không bỏ qua TLS/auth để “sửa nhanh”; nguy cơ bảo mật |
| Pool saturation | Giới hạn concurrency/retry, kiểm tra leak/long transaction, thay routing có kiểm soát | Giảm throughput, tăng timeout nếu giới hạn sai |
| Filesystem gần đầy do batch | Hoãn/tạm dừng nguồn tăng dung lượng không trọng yếu | Backlog và deadline nghiệp vụ; cần phân biệt job còn chạy |
| WAL retention/slot | Phối hợp DBA/CDC owner sửa consumer và kế hoạch giữ/giải phóng WAL hợp lệ | Drop slot/skip offset có thể mất đường khôi phục dữ liệu |
| Temp/log chiếm chỗ | Xác định nguồn, quản lý retention/rotation theo policy, giảm query lớn | Không xóa DB-managed temp/WAL; snapshot evidence trước cleanup |
| PVC/volume thiếu capacity | Đánh giá resize đã được phê duyệt và giới hạn backend | Resize không sửa corruption; filesystem expansion có bước riêng |
| I/O error/storage degraded | Bảo vệ bản tốt, kiểm tra replica/backup, chuyển workload theo kế hoạch | Failover có thể thiếu commit đã ACK; ghi tiếp có thể tăng hại |
| Object store quota/throttle | Giảm request, backoff có jitter, xử lý quota theo chủ dịch vụ | Retention/multipart uploads, retry/idempotency, deadline |
| Recovery workload gây thêm pressure | Hạn chế tải phụ, xác định cửa sổ an toàn để repair | Dừng quá rộng gây mất availability, cần phối hợp nghiệp vụ |

**Một biện pháp containment có thể làm dịch vụ degraded một cách có chủ đích** để bảo vệ tính đúng đắn hoặc dữ liệu. Cần ghi phạm vi, người phê duyệt, thời điểm và ảnh hưởng khách hàng.

### 12.2. “Tăng dung lượng” chưa đủ để khôi phục

Resize thành công có thể cho DB ghi lại, nhưng:

- Một transaction trước đó đã rollback hoặc dở dang.
- WAL archive/replication vẫn kẹt; disk lại đầy sau một giờ.
- Dữ liệu nhập vào trước lỗi có thể thiếu/trùng do retry.
- Replica/CDC chưa bắt kịp, dashboard vẫn stale.
- Batch phụ đang bị pause có thể chưa được xử lý.
- Filesystem hoặc storage backend có I/O errors tồn dư.

Do đó phải **đo tốc độ tăng sau resize**, kiểm tra nguồn gốc, đối soát giao dịch và xác nhận SLI nghiệp vụ.

### 12.3. Restart/failover không phải nút chữa mọi lỗi

- Restart DB có thể làm gián đoạn thêm và mất ngữ cảnh in-flight nếu chưa thu chứng cứ.
- Failover sang standby async thiếu WAL có thể dẫn đến **mất một phần ghi đã ACK**.
- Cluster leader cũ phải được fence đúng để tránh **hai writer**.
- Failover không giải quyết quota/sai cấu hình đang dùng chung ở mọi node.
- Read-only/degraded mode có thể hữu ích nhưng chưa phục hồi write availability.

Chỉ dùng theo **phương án đã thử, có thẩm quyền và kiểm chứng RPO/RTO**, không chạy chỉ để thay đổi màu health check.

## 13. Bảo toàn dữ liệu, transaction và khả năng khôi phục

### 13.1. Khi client timeout, trạng thái commit có thể chưa biết

Giả sử:

1. Client gửi `CreatePayment` với `payment_intent_id=P-801`.
2. DB commit thành công nhưng network reset trước khi response về client.
3. Client thấy timeout và gửi retry.
4. Nếu ứng dụng không có idempotency đúng, retry có thể tạo giao dịch trùng.

Hoặc request có thể thất bại **trước commit** và cần xử lý lại. Hai trường hợp giống nhau ở client nhưng cần quyết định khác nhau.

Với thao tác nhạy cảm, phải đối soát **transaction ID, idempotency key, source log, outbox và trạng thái đối tác** trước khi cho retry/replay hàng loạt. Không tự nói “mọi request timeout đều rollback” hoặc “mọi request timeout đều commit”.

### 13.2. RPO, RTO và tính nhất quán

- **RPO** là mục tiêu mất dữ liệu tối đa có thể chấp nhận theo thời gian; cần kiểm tra **tập commit đã ACK** so với bản phục hồi.
- **RTO** là mục tiêu khôi phục khả năng phục vụ đã định nghĩa, có thể gồm trạng thái data correctness.
- **Backup present** khác **backup restorable**: cần thử restore theo quy trình và xác minh mốc nhất quán.
- **Replica connected** khác **replica fully caught up**; receive, flush và replay là các mốc khác nhau.
- **Data restored** khác **user journey recovered** nếu index, cache, queue hoặc đối tác còn sai/chậm.

Ví dụ standby đã replay tới 10:10 nhưng primary có ACK ghi đến 10:12 trước khi mất. Promote standby có thể gây rủi ro thiếu các ghi trong khoảng đó nếu không có log để replay; không lấy đồng hồ đơn thuần làm bằng chứng chính xác cho số giao dịch mất.

### 13.3. Điều cần giữ trước khi can thiệp

- Incident ID, timeline và điểm known-good/first failure/last bad commit.
- Ảnh chụp log/metrics app, network, DB, storage, volume health và số mẫu.
- Transaction IDs, commit markers, WAL/CDC positions và queue checkpoints.
- Inventory primary/replica/volume/mount, topology, lease/epoch nếu có.
- Trạng thái backup, snapshot, retention và khả năng restore được thử.
- Những object/bảng/tenant đã xác nhận thiếu hoặc sai, phạm vi nghi ngờ.
- Quyết định dừng job, thay route, resize, failover hoặc restore, người có quyền.
- Các thao tác ảnh hưởng dữ liệu người dùng, billing hoặc quyền truy cập.

Chứng cứ nhạy cảm phải lưu ở kho có quyền hạn; không sao chép database dumps, token hoặc danh sách người dùng vào kênh thông báo rộng.

## 14. Incident Commander: tổ chức các workstream đúng thẩm quyền

### 14.1. Phân vai

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Tác động, severity tạm thời, ưu tiên, người phê duyệt, nhịp cập nhật, quyết định cấp nguồn lực |
| **Application/Service On-call** | Request tracing, pool, retry/idempotency, trải nghiệm người dùng và rollback app nếu phù hợp |
| **DBA/Data Owner** | WAL/transaction, primary/standby, durability, database state, backup/restore và quyền sửa dữ liệu |
| **Storage/Infrastructure SRE** | Filesystem/mount, PVC, volume, quota, I/O errors, capacity và thao tác backend có quyền |
| **Network/Platform Owner** | DNS/TCP/TLS/proxy/routing, endpoint và tác động theo vùng |
| **Impact/Observability Lead** | SLI, mẫu số, thời gian, telemetry coverage, phân nhóm và mức chắc chắn |
| **Business/Security Owner** | Hậu quả giao dịch tiền/quyền/đối tác, deadline, chấp thuận thao tác nhạy cảm |
| **Comms/Scribe** | Timeline, quyết định, thông báo, bằng chứng và handoff |

IC không nhất thiết là người có quyền resize, terminate session hoặc promote replica. Kỹ sư có quyền CLI cũng không tự có thẩm quyền **đổi trạng thái dữ liệu hoặc làm gián đoạn nghiệp vụ toàn vùng**.

### 14.2. Phân biệt khống chế khẩn và phục hồi phá dữ liệu

**Thao tác khống chế** đã được ủy quyền có thể gồm dừng một batch đang ghi sai hoặc giảm retry để bảo vệ hệ thống. **Thao tác khôi phục** như restore DB, drop slot, xóa snapshot, remount, failover hoặc merge dữ liệu cần cổng kỹ thuật, nghiệp vụ và bảo mật phù hợp.

Nếu primary approver không ACK trong cửa sổ cần ngăn hại, chuyển cấp theo **secondary/backup/emergency policy**. Break-glass chỉ được dùng khi **điều kiện, phạm vi và người thực thi đã được cấp quyền trước**, có audit và hậu kiểm.

### 14.3. Quyết định cần ghi trong bridge

- Lựa chọn: giảm concurrency, pause job, mở rộng volume, route qua replica, hay chỉ quan sát thêm?
- Bằng chứng: tại sao biện pháp nhắm đúng nguyên nhân hoặc rủi ro?
- Tác động phụ: người dùng nào bị từ chối, WAL/queue/replica thay đổi thế nào?
- Trạng thái commit: có ghi đã ACK mà chưa xác minh không?
- Người có quyền phê duyệt và người thực thi.
- Tiêu chí thành công và trigger rollback/tái escalation.
- Mốc kiểm tra tiếp, bao gồm **telemetry freshness**.

## 15. Tám tình huống đối chiếu thực tế

### Tình huống A — DNS lỗi một vùng, database vẫn khỏe

**Quan sát:** API vùng A không resolve endpoint DB đúng, vùng B vẫn ghi được. DB primary health bình thường; storage metrics ổn.

**Phân loại:** **Mất kết nối theo vùng**, chưa có chứng cứ mất dữ liệu.

**Kiểm tra:** DNS từ đúng runtime client, resolver/cache/TTL, route và thời điểm thay đổi cấu hình. Không chỉ kiểm tra từ bastion.

**Mitigation:** Network/platform owner phục hồi cấu hình hoặc endpoint theo quyền; không restore DB vì lỗi DNS.

**Xác minh:** Read/write journey từ vùng A thành công; request đã timeout trước đó được đối soát nếu có thể đã commit.

### Tình huống B — Pool đầy vì một transaction giữ connection lâu

**Quan sát:** 16/16 connection pool đang borrowed, pending acquire tăng; database còn server slots, một nhóm request chờ lock hoặc storage I/O.

**Phân loại:** **Cạn pool ứng dụng**, có thể là hậu quả của lock/I/O; không mặc định mạng lỗi.

**Kiểm tra:** Borrow/hold time, DB wait events, transaction age, retry storm và connection budget qua các pods.

**Mitigation:** Giảm tải/retry phù hợp, xử lý transaction gây giữ lâu theo owner; không chỉ tăng pool size.

**Xác minh:** Acquisition wait giảm, journey thành công và không có giao dịch trùng từ retry.

### Tình huống C — WAL đầy vì logical replication slot đứng

**Quan sát:** Primary filesystem chứa WAL từ 88% lên 99%; một logical consumer không còn tiến độ, replication slot vẫn giữ WAL. Ghi bắt đầu báo `ENOSPC`.

**Phân loại:** **Đầy dung lượng làm mất khả dụng ghi**, nguy cơ freshness/durability từ CDC, chưa chứng minh toàn bộ dữ liệu đã mất.

**Kiểm tra:** Mount, free bytes/inodes, slot state, consumer health, rate of WAL generation và khả năng retention.

**Mitigation:** DBA + CDC owner khống chế tải tạo WAL hoặc đưa consumer về trạng thái hoạt động an toàn, cân nhắc capacity theo policy; **không xóa `pg_wal` hoặc drop slot tùy tiện**.

**Xác minh:** Free space ổn định, WAL retention không còn tăng mất kiểm soát, write commits thành công và CDC đối soát đủ event.

### Tình huống D — Đủ GB nhưng hết inode

**Quan sát:** Ổ còn 300 GiB free, nhưng ứng dụng không tạo được file nhỏ mới; `df -i` cho thấy inode cạn.

**Phân loại:** **Hết inode**, không phải thiếu bytes thuần túy.

**Kiểm tra:** Filesystem/mount đúng, inode trend, job tạo hàng triệu file, quota và nguồn có thể giảm tạo file.

**Mitigation:** Tạm dừng nguồn tạo file không trọng yếu theo quyền; quản lý retention/cleanup do owner phê duyệt, giữ chứng cứ và tránh xóa file DB-managed.

**Xác minh:** Inode available, create/write path hợp lệ, không tạo file trùng hoặc mất job sau retry.

### Tình huống E — Container ephemeral storage đầy, PVC database còn chỗ

**Quan sát:** Node eviction tăng vì ứng dụng ghi logs vào local disk; PVC chứa DB vẫn nhiều chỗ. Ứng dụng restart liên tục gây connection resets.

**Phân loại:** **Ephemeral storage pressure ở tầng ứng dụng**, gây mất kết nối tới DB gián tiếp.

**Kiểm tra:** Container ephemeral usage, pod events, volume mounts, logs/rotation và PVC actual capacity.

**Mitigation:** Platform owner khống chế log growth/retention và triển khai capacity/rotation theo policy; không nâng DB PVC sai mục tiêu.

**Xác minh:** Pod ổn định, connection errors giảm, user journey hoạt động; logging/audit vẫn đầy đủ và không bị xóa tùy tiện.

### Tình huống F — Filesystem chuyển read-only sau lỗi I/O

**Quan sát:** DB bắt đầu báo I/O error, mount trở thành read-only; SELECT từ cache có thể còn chạy nhưng ghi thất bại.

**Phân loại:** **Lỗi lưu trữ cần điều tra integrity**, tác động write availability và có nguy cơ dữ liệu.

**Kiểm tra:** Device/volume health, filesystem events, DB durability logs, primary/replica, backup và commit ACK.

**Mitigation:** DBA/storage owner bảo vệ bản tốt và log, đánh giá failover/restore theo quyền. Không ép remount read-write hoặc chạy filesystem repair online thiếu phương án.

**Xác minh:** Storage ổn định, read/write hợp lệ, tính toàn vẹn dữ liệu được đối soát và RPO thực được ghi nhận.

### Tình huống G — Object storage throttle làm ingest backlog

**Quan sát:** API tải file nhận nhiều lỗi quota/rate limit hoặc 5xx từ object store; queue upload tăng, database metadata vẫn cập nhật.

**Phân loại:** Có thể **không hoàn tất lưu object** trong khi metadata/DB đã nhận, tạo nguy cơ completeness; chưa chắc object đã mất.

**Kiểm tra:** Provider error class, object version/ETag theo hợp đồng, multipart state, request rate, source retry/idempotency và backlog retention.

**Mitigation:** Giới hạn concurrency, retry/backoff có jitter, xử lý quota theo chủ dịch vụ; không ghi metadata “đã lưu” trước khi storage success được xác nhận theo semantics thiết kế.

**Xác minh:** Object đủ và đúng hash/size nếu yêu cầu, metadata nhất quán, không duplicate/missing và backlog giảm.

### Tình huống H — Failover lúc mất kết nối nhưng standby thiếu commit

**Quan sát:** Primary mất mạng; standby có vẻ khỏe và có thể promote nhưng lag vài commit. Một commit đã ACK là giao dịch tiền trọng yếu.

**Phân loại:** **Mất khả dụng + rủi ro durability khi failover**; số byte/giây lag nhỏ không bảo đảm hậu quả nhỏ.

**Kiểm tra:** Timeline/epoch, receive/flush/replay, commit semantics, transaction IDs, khả năng lấy WAL còn thiếu và cơ chế fence primary cũ.

**Mitigation:** Quyết định failover theo thẩm quyền và RPO, không chỉ “đổi primary để hết đỏ”. Bảo toàn log/nhánh có thể chứa ghi hợp lệ.

**Xác minh:** Một writer hợp lệ, các ACKed commits được đối soát hoặc có phương án cho phần thiếu, dữ liệu và user journeys đúng.

## 16. Mẫu truyền thông tránh khẳng định vượt chứng cứ

### 16.1. Bảng diễn đạt

| Không nên khẳng định | Cách nói dựa bằng chứng |
|---|---|
| “Database mất dữ liệu” khi network timeout | “Đường kết nối tới database gián đoạn; đang đối soát trạng thái các giao dịch đã được xác nhận” |
| “Đã hết lỗi” khi vừa tăng disk | “Dung lượng khả dụng đã tăng; đang theo dõi tốc độ phát sinh WAL và xác minh giao dịch ghi mới” |
| “Ổ hỏng hoàn toàn” khi có một `EIO` | “Phát hiện lỗi I/O trên đường lưu trữ; đang xác định phạm vi và tính toàn vẹn dữ liệu” |
| “Không mất dữ liệu vì còn replica” | “Replica có dữ liệu ứng viên; đang xác minh tiến độ sao chép và commit ACK trước khi kết luận RPO” |
| “Không còn rủi ro vì DB trả SELECT 1” | “Kết nối đọc đơn giản thành công; vẫn cần kiểm chứng đường ghi, business correctness và backlog” |
| “WAL quá lớn nên xóa là xong” | “WAL đang được giữ lại; DBA đang xác định nguồn giữ và phương án bảo toàn khả năng replay” |
| “Mọi request timeout đều thất bại” | “Một số request timeout có thể đã commit; đang đối soát bằng transaction ID/idempotency key” |

### 16.2. Mẫu cập nhật nội bộ

> **10:24 ICT — Incident dữ liệu đơn hàng — Đang giảm thiểu**
>
> **Đã xác nhận:** Từ 10:12, tỷ lệ lỗi ghi đơn hàng tăng ở vùng A. Filesystem chứa transaction log của primary gần đầy; replication slot liên quan consumer báo cáo chưa tiến triển theo các mẫu gần nhất.
>
> **Đang điều tra:** Có giao dịch đã commit nhưng response timeout không; WAL retention còn phụ thuộc consumer nào; nguy cơ volume backend hoặc replica bị ảnh hưởng.
>
> **Mitigation:** Đã giảm batch không trọng yếu theo quyền và giới hạn retry; DBA và storage owner đang đánh giá capacity/slot mà không xóa WAL. Đường đọc vẫn phục vụ một phần.
>
> **Trạng thái dữ liệu:** Chưa có kết luận toàn bộ dữ liệu an toàn hay mất. Data owner đối soát transaction IDs trong cửa sổ 10:12–10:24.
>
> **Cập nhật tiếp:** Sau khi xác minh dung lượng ổn định, ghi end-to-end và tiến độ consumer.

Với khách hàng, nên nêu **hành trình nào bị gián đoạn**, có hướng dẫn retry đã được nghiệp vụ phê duyệt hay chưa, và **mốc cập nhật tiếp theo**. Không đưa đường dẫn storage nội bộ, secret, thông tin khách hàng hoặc nguyên nhân chưa kiểm chứng ra kênh rộng.

## 17. Hồ sơ incident và runbook minh họa

### 17.1. YAML ghi đủ ba loại tín hiệu và quyền hành động

Ví dụ chỉ để học cách ghi nhận, **không phải schema production**:

```yaml
incident_id: INC-STORAGE-CONNECTIVITY-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: mitigating

classification:
  current_severity: "Theo policy của tổ chức"
  provisional: true
  confidence: medium
  peak_severity: "Lưu khi đã đánh giá"
  data_loss_status: unknown

impact:
  journey: create_order
  region: A
  affected_tenants: "Đang đối chiếu"
  eligible_requests_window: "10:12-10:24 ICT"
  write_failures_confirmed: true
  acked_transactions_reconciled: false
  read_path_status: partially_available

connectivity:
  dns_checked_from_affected_runtime: pending
  tcp_tls_auth_state: under_review
  app_pool_acquisition_wait: elevated
  db_server_connection_limit: unknown

storage:
  primary_volume: "DB WAL filesystem"
  free_bytes: "Theo metric còn mới"
  free_inodes: "Đang kiểm tra"
  quota_status: "Đang kiểm tra"
  backend_io_health: "Đang kiểm tra"
  filesystem_read_only: unknown
  wal_growth_trend: increasing
  wal_retention_cause: "Suspected inactive CDC slot"
  replica_progress: under_review

containment:
  source_of_risky_growth: "Batch/slot đang được điều tra"
  approved_action: "Giảm tải batch không trọng yếu"
  executed_by: authorized-oncall
  approval_ref: "Decision-D019"
  audit_preserved: true
  manual_wal_deletion: prohibited
  next_review: "Khi có số liệu capacity và CDC mới"

response_roles:
  incident_commander: ic-oncall
  database_owner: db-oncall
  storage_owner: storage-oncall
  application_owner: orders-oncall
  data_owner: orders-data-owner
  communications_owner: comms-oncall

recovery_gates:
  network_and_pool_healthy: pending
  storage_headroom_stable: pending
  no_new_io_or_enospc_errors: pending
  acknowledged_transactions_reconciled: pending
  replica_and_cdc_safe: pending
  user_journey_read_write_pass: pending
  residual_work_has_owner: pending
```

Các nhãn `pending` và `unknown` là có chủ ý; không biến thành `false` hoặc `0` khi thiếu nguồn đo. Trong hồ sơ thực cần timestamps tuyệt đối có timezone, ID chứng cứ, giới hạn chia sẻ và trạng thái phê duyệt.

### 17.2. Mã giả triage có cổng dữ liệu

```text
impact = assess_read_write_user_journeys()
evidence = collect_app_network_db_storage_and_replication_signals()

if app_connection_fails_before_sql:
    inspect_dns_tcp_tls_auth_pool_proxy_and_db_listener()

if pool_is_saturated:
    inspect_hold_time_long_transactions_retries_and_server_budget()

if space_or_quota_error_observed:
    identify_exact_mount_inode_quota_and_growth_sources()
    preserve_wal_audit_backups_and_replication_checkpoints()
    request_authorized_load_or_capacity_mitigation()

if io_error_or_unexpected_read_only_observed:
    involve_database_and_storage_owners()
    protect_known_good_copies_and_durability_evidence()
    do_not_force_remount_repair_or_failover_without_approval()

if failover_considered:
    verify_fencing_timeline_candidate_lag_and_rpo_tradeoffs()

reconcile_acked_transactions_and_business_side_effects()
verify_write_read_correctness_and_freshness_end_to_end()
review_severity_communication_and_next_decision_time()
```

Mã giả không tự thực thi một thao tác thay đổi production nào. **Không đặt “số lỗi đã giảm” thay cho “dữ liệu đã phục hồi và đúng”**.

## 18. Cổng phục hồi: xác nhận có thể dùng dữ liệu tin cậy

### 18.1. Bảng kiểm recovery

| Cổng | Cần chứng minh | Không đủ |
|---|---|---|
| **G1 — Connectivity** | Client runtime từng lỗi kết nối/auth/pool tới đúng nguồn và route theo ngưỡng | Một lần telnet/bastion `SELECT 1` |
| **G2 — Capacity headroom** | Free bytes/inode/quota đúng mount đủ dự phòng, tốc độ tăng không vượt khả năng xử lý | Disk percent giảm một lần sau resize |
| **G3 — Storage health** | Không có I/O errors mới, backend/volume ổn định qua cửa sổ phù hợp | Pod Running hoặc cloud volume “available” |
| **G4 — Durability** | Các transaction đã ACK trong cửa sổ được đối soát; backup/replica có bằng chứng RPO | Có sẵn file backup nhưng chưa thử |
| **G5 — Data correctness** | Bất biến nghiệp vụ, key/version, trạng thái và quyền truy cập phù hợp | API trả 200 hoặc SELECT thành công |
| **G6 — Replication/freshness** | WAL/CDC/replica/backlog tiến triển an toàn; consumer đọc dữ liệu đủ mới | Một metric lag bằng 0 |
| **G7 — User journey** | Đọc/ghi end-to-end theo nhóm bị ảnh hưởng thành công ổn định | DB heartbeat xanh trong vài phút |
| **G8 — Handoff** | Những giao dịch pending/khôi phục lâu dài có owner, hạn và trigger tái escalation | Ticket tự động resolved |

Một incident có thể **được khống chế** khi nguồn ghi phá hủy đã dừng nhưng **chưa phục hồi** khi còn giao dịch chưa xác minh hoặc volume tiếp tục báo EIO. Đóng incident và chuyển các việc tồn dư sang remediation dài hạn phải theo chính sách, không giấu bất định.

### 18.2. Điều kiện tăng hoặc giảm mức nghiêm trọng

- **Nâng mức** nếu xác nhận mất commit đã ACK, I/O corruption, primary/replica đều có lỗi, disk đầy gây ngừng ghi trọng yếu, hoặc lỗi lan qua vùng/tenant.
- **Giữ mức** nếu write path đã hoạt động lại nhưng còn tính đúng đắn/durability chưa xác minh.
- **Chuyển monitoring/giảm tác động hiện tại** khi SLI người dùng, storage health, backlog và dữ liệu được kiểm chứng trong phạm vi policy.
- **Tái escalation** nếu WAL lại tăng nhanh, volume quota chạm ngưỡng, EIO trở lại, retry storm tăng hoặc phát hiện giao dịch mất/trùng.

IC ghi lý do, bằng chứng, người có quyền và **mức severity đỉnh** trong lịch sử nếu chính sách yêu cầu.

## 19. Postmortem không đổ lỗi và diễn tập

### 19.1. Sáu bài tabletop

**Bài tập A — Connect timeout theo vùng.** API vùng A không kết nối được DB, vùng B bình thường. Nhóm tách DNS/TLS/network/pool khỏi storage, xác định phép đo ngay từ pod bị ảnh hưởng và cách đối soát những request timeout.

**Bài tập B — WAL disk gần đầy.** CDC subscriber ngừng, replication slot giữ WAL tăng liên tục. Nhóm phải chống phản xạ xóa WAL/slot, tính tốc độ cạn chỗ, chọn containment và kiểm tra RPO.

**Bài tập C — Còn GB nhưng hết inode.** Filesystem báo 200 GiB trống nhưng tạo file thất bại. Nhóm xác minh inode/quota/mount và đánh giá job tạo file, không resize volume sai chỗ.

**Bài tập D — Read-only filesystem vì EIO.** DB đọc được một phần nhưng không commit; standby có thể thiếu giao dịch. Nhóm bảo toàn chứng cứ, đánh giá failover fencing và phục hồi an toàn.

**Bài tập E — Resize xong nhưng retry trùng giao dịch.** Database đã ghi được, nhưng client gửi lại các giao dịch timeout. Nhóm cần idempotency, transaction IDs và đối soát payment state trước khi mở toàn bộ retry.

**Bài tập F — Object quota và backlog.** Upload object bị throttle trong khi metadata DB ghi “đã nhận”. Nhóm phân biệt accepted/committed/visible, lựa chọn retry an toàn và xử lý tính nhất quán metadata–object.

Mỗi nhóm trình bày **hậu quả người dùng, tập đã xác nhận và chưa biết, lớp lỗi, quyền ra quyết định, nguồn chứng cứ, mitigation, điều kiện phục hồi và thông điệp cho stakeholder**. Chấm theo lập luận và sự an toàn, không chỉ tên một lệnh Linux.

### 19.2. Câu hỏi postmortem

- Alert có theo dõi **bytes, inodes, quota, WAL retention và tốc độ tăng** thay vì chỉ `disk_used_percent` không?
- Đội có biết chính xác **mount chứa data/WAL/temp/log/backup**, cả trên container và host không?
- Vì sao connection timeout bị coi là “DB down” trước khi phân đoạn DNS/TLS/pool?
- Có telemetry freshness để tránh dashboard đứng bị hiểu là không còn lỗi?
- Có guardrail/owner cho replication slots và backup archive failure không?
- DB/storage health và write success có được đo end-to-end, không chỉ heartbeat?
- RPO/failover/restore có được diễn tập và đối soát transaction đã ACK không?
- Retry/idempotency có được thiết kế để chịu mất response sau commit không?
- Có thao tác emergency nào thiếu quyền phê duyệt hoặc vô tình xóa chứng cứ?
- Người trực có bị thiếu thông tin tài nguyên vì inventory volume/owner chưa rõ không?
- Handoff có nêu backlog, mount, rủi ro tồn dư và ngưỡng gọi lại?
- Có hành động có **owner, hạn và tiêu chí nghiệm thu** sau postmortem không?

Cải tiến có thể gồm dashboard per-volume/mount, cảnh báo inode/quota/WAL growth, kiểm thử backup restore, replication slot retention monitoring, connection-pool tracing, I/O health checks, capacity forecasting, idempotency drills, runbook lưu chứng cứ và lịch diễn tập. Tập trung vào **điều kiện hệ thống và quá trình quyết định**, không quy lỗi cho cá nhân vì đã thiếu công cụ hoặc thông tin.

## 20. Checklist ứng cứu kết nối, dung lượng và lỗi lưu trữ

- [ ] Xác định **hành trình người dùng, read/write impact, tenant/vùng và thời điểm**.
- [ ] Phân biệt **DNS/TCP/TLS/auth/proxy/pool/DB query** trước khi gọi chung “mất kết nối”.
- [ ] Xác minh từ **đúng runtime bị ảnh hưởng**, không chỉ bastion hoặc health check.
- [ ] Đo **app pool active/idle/pending/hold time** và ngân sách DB/proxy connections.
- [ ] Phân loại **filesystem bytes, inode, quota, PVC, ephemeral storage, WAL, temp và object storage**.
- [ ] Xác định chính xác **mount, volume, tablespace hoặc bucket** đang gặp lỗi.
- [ ] Theo dõi **free headroom và tốc độ tăng ròng**, không chỉ % used một thời điểm.
- [ ] Kiểm tra **EIO, read-only filesystem, volume latency/IOPS, backend health**.
- [ ] Xác định **WAL/CDC/replication slots/backup retention** có đang giữ log không.
- [ ] Không xóa **WAL, DB data, backup/snapshot, replication slot hoặc DLQ** thiếu kế hoạch và quyền.
- [ ] Không tự remount, fsck, format, restart/failover nếu chưa phân tích durability và hậu quả.
- [ ] Bảo toàn **audit, transaction IDs, WAL positions, snapshots, logs và topology**.
- [ ] Kiểm tra **commit uncertainty** với giao dịch timeout, dùng idempotency/đối soát trước retry.
- [ ] Ghi **confirmed/suspected/unknown**, độ tươi telemetry và phần phạm vi chưa kiểm tra.
- [ ] Đã phân cấp SEV theo **hậu quả và khả năng khôi phục**, không theo một metric dung lượng.
- [ ] Giao owner **IC, app, DB, storage, network, business/security và comms** phù hợp.
- [ ] Mọi containment/resize/failover có **người phê duyệt, phạm vi, rủi ro, rollback và bằng chứng hiệu lực**.
- [ ] Sau mitigation, xác minh **read/write end-to-end, free space ổn định, không EIO mới, dữ liệu đúng và đầy đủ**.
- [ ] Đối soát **replication, CDC, queue backlog, RPO và giao dịch pending**.
- [ ] Truyền thông rõ **điều đã xác nhận, rủi ro chưa biết, tác động hiện tại và lần cập nhật tiếp**.
- [ ] Có **owner/hạn cho việc tồn dư, trigger tái escalation**, postmortem và diễn tập không đổ lỗi.

**Ghi nhớ:** Một lỗi kết nối có thể là mạng, pool hoặc hệ quả từ I/O; một disk “còn chỗ” vẫn có thể hết inode hoặc quota; một DB đã trả lời lại vẫn có thể thiếu giao dịch hoặc đang giữ WAL đến mức sắp đầy lần nữa. Hãy xác định **điểm nghẽn, nguồn chuẩn, phạm vi tác động, quyền thao tác và bằng chứng khôi phục**, bảo vệ dữ liệu/WAL trước khi sửa, rồi chỉ tuyên bố phục hồi khi **người dùng có thể đọc và ghi kết quả đúng, đầy đủ, bền vững**.
