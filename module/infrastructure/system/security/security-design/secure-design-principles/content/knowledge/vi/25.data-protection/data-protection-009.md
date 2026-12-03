# Bảo vệ backup và snapshot

## 1. Backup và snapshot là tài sản bảo mật, không chỉ công cụ khôi phục

Trong hệ thống thực, **backup** (bản sao phục hồi) và **snapshot** (ảnh chụp trạng thái tại một thời điểm) vừa giúp duy trì khả năng phục hồi, vừa có thể trở thành **bản sao chứa toàn bộ dữ liệu nhạy cảm**. Một kho dữ liệu production được giới hạn nghiêm ngặt nhưng bản sao của nó được lưu trong bucket mở rộng quyền, trên thiết bị cá nhân hoặc ở môi trường thử nghiệm có thể làm mất hiệu quả của mọi biện pháp bảo vệ ở nguồn.

Hãy xét một SaaS quản lý thanh toán cho nhiều tenant. Primary database sử dụng quyền theo service, còn snapshot cấp ở mức database chứa dữ liệu của cả tenant A, B và C. Nếu người chỉ có nhiệm vụ giám sát có thể **tạo snapshot, chia sẻ snapshot, khôi phục vào database do mình kiểm soát và đọc bản khôi phục**, người đó đã có một đường tiếp cận dữ liệu ngoài PEP của API. Ngược lại, nếu toàn bộ backup nằm trong cùng tài khoản, cùng credential và cùng phạm vi xóa với production, một sự cố hoặc kẻ chiếm quyền quản trị có thể **phá hủy cả dữ liệu chính lẫn khả năng khôi phục**.

Hai rủi ro này đối nghịch nhưng cùng quan trọng:

1. **Rò rỉ và lạm dụng bản sao:** backup chứa PII, dữ liệu tài chính, secrets, keys, audit và cấu hình; quyền read/export/restore quá rộng gây ảnh hưởng đến tính bí mật.
2. **Mất khả năng phục hồi:** backup bị xóa, sửa, mã hóa trái phép, làm hỏng hoặc không thể giải mã/restore đúng thời điểm; ảnh hưởng đến tính toàn vẹn và sẵn sàng.

**Bảo vệ backup và snapshot** vì vậy phải giữ cả **confidentiality, integrity và availability**, bảo đảm **khôi phục có thể kiểm chứng** và bảo vệ quyền **tạo, đọc, liệt kê, copy, chia sẻ, đổi retention, xóa, khôi phục và quản lý khóa**.

Bài thuộc chương **Data protection**, module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Nội dung vận dụng các mục tiêu của module: **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail secure**, thực hành xác định **ranh giới tin cậy, giảm bề mặt tấn công** và đánh giá quyết định **kiến trúc phục hồi an toàn trước triển khai**.

Sau khi học, bạn có thể:

- Phân biệt backup, snapshot, replica, PITR, object versioning, archive và **khả năng khôi phục thực sự**.
- Lập threat model cho **đường dữ liệu từ production đến kho phục hồi và từ kho phục hồi về môi trường chạy**.
- Thiết kế **backup identity, IAM, KMS, encryption, retention, immutability, multi-account isolation và restore approval** có kiểm chứng.
- Chọn cách bảo đảm **tính nhất quán, RPO/RTO, tính toàn vẹn và tính khả dụng** theo tài sản.
- Xử lý **xóa dữ liệu, legal hold/retention, khôi phục snapshot cũ, dữ liệu đa tenant và credential đã hết hiệu lực** mà không tạo đường hồi sinh quyền.
- Thực hành **restore drill, kiểm thử xâm phạm quyền, fault injection, runbook ứng phó** và ADR với tradeoff minh bạch.

> **Quy tắc:** Không coi “đã có snapshot” là “đã có backup an toàn”. Chỉ coi năng lực phục hồi đạt yêu cầu khi bản sao **được bảo vệ, đủ nhất quán, không cùng điểm lỗi quan trọng, có khóa/đường restore dùng được và đã được kiểm thử**.

## 2. Phân biệt các dạng sao lưu và những bảo đảm thực tế

Các thuật ngữ thường bị dùng thay thế cho nhau, dẫn tới sai lầm kiến trúc.

| Cơ chế | Nó thường làm gì | Không tự bảo đảm |
| --- | --- | --- |
| **Backup** | Lưu bản dữ liệu/metadata phục vụ khôi phục theo lịch và chính sách | Đủ sạch, còn khóa giải mã, thực sự restore được |
| **Storage snapshot** | Ghi nhận trạng thái volume/object/filesystem tại một mốc | Application-consistent, cách ly tài khoản hoặc không thể xóa |
| **Database snapshot** | Chụp/trích xuất trạng thái DB ở một mốc | Có thể khôi phục tới từng giao dịch hay tự đủ WAL/log |
| **Read replica** | Duy trì bản sao phục vụ đọc hoặc failover gần hiện hành | Chống xóa nhầm/ransomware: thay đổi lỗi có thể nhân sang replica |
| **PITR** (*point-in-time recovery*) | Phục hồi về thời điểm hợp lệ từ base backup và transaction logs | Giữ mọi thời điểm vô hạn; log chain/keys không bị thiếu |
| **Object versioning** | Giữ nhiều phiên bản object theo cơ chế storage | Backup độc lập, object-version policies đúng hoặc version cũ không bị xóa |
| **Archive/cold tier** | Lưu giữ lâu hơn hoặc chi phí thấp | RTO nhanh; dữ liệu/key truy xuất tức thời |
| **Immutable/WORM copy** | Hạn chế hoặc ngăn sửa/xóa trong thời hạn theo chế độ áp dụng | Tự bảo đảm tính đúng đắn của dữ liệu nguồn hoặc chống mọi sai cấu hình/quyền |
| **Offline/air-gapped copy** | Giảm kết nối điều khiển trực tiếp từ production | Tự cập nhật, kiểm thử hay bảo đảm vận hành khôi phục thuận tiện |

Một snapshot trong cùng failure domain có thể phù hợp cho **rollback triển khai hoặc khôi phục nhanh khi xóa nhầm**, nhưng chưa chắc đáp ứng yêu cầu chống **mất tài khoản cloud, chiếm quyền control plane hoặc ransomware**. Một replica đồng bộ có thể truyền ngay lệnh xóa sai sang bản phụ; nó giúp availability nhưng không thay thế lịch sử backup đủ sâu.

### Ba lớp câu hỏi phải tách

1. **Khôi phục cái gì?** Dữ liệu, schema, transaction history, object store, config, secrets references, IAM policies, certificates, application artifacts, DNS/routing, audit?
2. **Khôi phục từ cái gì?** Snapshot, full/incremental backup, log chain, object versions, cross-region/cross-account copy, offline medium?
3. **Khôi phục bằng gì?** Identity và quyền restore, KMS keys, tool/version tương thích, network vùng an toàn, approved operators, runbook và kiểm thử?

Nếu backup chứa encrypted database nhưng **KMS key, trust store hoặc quyền decrypt** đã mất, bản sao có thể tồn tại mà vẫn không sử dụng được. Nếu restore chỉ khôi phục data nhưng quên **row-level security, tenant mappings hoặc policy mới**, dữ liệu có thể trở lại với quyền truy cập rộng hơn dự kiến.

## 3. RPO, RTO và recovery scope: mục tiêu phải gắn với nghiệp vụ

- **RPO (Recovery Point Objective):** lượng dữ liệu mất tối đa có thể chấp nhận, thường biểu thị theo độ trễ của điểm phục hồi so với thời điểm sự cố.
- **RTO (Recovery Time Objective):** thời gian tối đa cho phép để khôi phục một năng lực dịch vụ theo trạng thái được định nghĩa.
- **Retention:** phạm vi lịch sử và thời gian giữ bản sao; không tự đồng nghĩa với RPO.
- **Recovery scope:** khôi phục một table, tenant, application, vùng hoặc toàn hệ thống; chi phí và rủi ro khác nhau.
- **Integrity objective:** dữ liệu phục hồi phải thuộc một trạng thái nghiệp vụ nhất quán, không chỉ có số byte phù hợp.

### Ví dụ kiểm tra mục tiêu

Một hệ thống tạo full backup mỗi đêm và giữ 30 ngày. Nếu bị lỗi lúc 18:00, chỉ full backup từ 00:00 thì RPO thực tế có thể gần **18 giờ**; retention 30 ngày **không làm RPO trở thành 30 phút**. Nếu hệ thống ghi log giao dịch/PITR với chuỗi đủ liên tục, điểm có thể phục hồi gần hơn; tuy nhiên vẫn cần xác minh lag, tính toàn vẹn và khả năng replay log.

| Tài sản giả định | Mục tiêu phục hồi | Kiểm tra kỹ thuật |
| --- | --- | --- |
| Orders database | RPO nhỏ, tính nhất quán giao dịch cao | Base backup + WAL/PITR, restore to checkpoint, integrity |
| Search index | Có thể tái tạo từ nguồn chuẩn | Rebuild logic, index mapping, tenant filters, thời gian rebuild |
| Report export tạm | Có thể tạo lại, retention ngắn | Source data/approved projection, tránh backup PII không cần |
| Payment reconciliation | Không được trả sai hoặc phát giao dịch trùng | Provider references, event state, idempotency, reconciliation |
| Identity/IAM state | Không được hồi sinh user/key/role đã thu hồi | Authority version, post-restore reconciliation, trusted backup |

**Không tự đặt RPO/RTO có tính phổ quát.** Data owner, business continuity và security phải thống nhất mức độ mất dữ liệu/thời gian gián đoạn có thể chấp nhận, cơ chế khôi phục phù hợp và bằng chứng từ diễn tập.

## 4. Threat model: ai có thể đọc, sửa hoặc phá bản sao?

Để phân tích backup, không chỉ kiểm tra API bảo vệ dữ liệu production. Hãy xét mọi principal có khả năng:

- Tạo hoặc export snapshot từ hệ thống gốc.
- Sao chép snapshot sang project/account/bucket khác.
- Đọc object chứa backup hoặc đọc snapshot đã được mount.
- Khôi phục backup sang môi trường có quyền yếu hơn.
- Thay KMS key policy, grant, rotation hoặc destroy schedule.
- Đổi lifecycle/retention, delete marker, version và legal hold.
- Cấp quyền cho identity khác, tạo restore credentials.
- Thay backup job/schedule, storage destination, policy hoặc logs.
- Ngăn backup mới chạy, làm hỏng bản sao hoặc xóa log phục hồi.
- Restore bản cũ có user/admin key hoặc dữ liệu đã bị xóa.

### Nhóm attacker và sự cố

| Nguồn rủi ro | Capability giả định | Hậu quả |
| --- | --- | --- |
| Actor ngoài internet | Chỉ gọi API; tìm endpoint export/restore lỗi scope | Tạo hoặc tải backup sai tenant |
| Workload bị chiếm | Runtime credentials, service network | Đọc backup/raw database nếu grants quá rộng |
| CI/CD bị chiếm | Có thể thay config/artifact/backup scripts | Tắt backup hoặc đổi destination/retention |
| Operator sai sót | Có quyền restore/delete nhất định | Restore vào target không an toàn, mất bản sao |
| Cloud/storage admin bị chiếm | Thay IAM/role, vault policies | Xóa/copy bản sao và chặn khả năng phục hồi |
| Ransomware trong production | Sửa/xóa dữ liệu và những share nó truy cập | Mã hóa cả nguồn và network-mounted backup |
| Vendor hoặc backup service bị lỗi | Đọc/giữ bản sao theo hợp đồng | Rò rỉ, retention drift, không restore khi cần |
| Disaster hoặc region outage | Mất một zone/region/account phụ thuộc | Mất đồng thời primary và backup không độc lập |
| Lỗi logic/human error | Delete/update sai đã replication | Backup mới chứa trạng thái sai, cần điểm phục hồi cũ |

### Các câu hỏi quan trọng

1. Nếu **production admin credential** bị lộ, có thể xóa mọi recovery point không?
2. Nếu attacker kiểm soát **backup account**, họ có thể truy xuất plaintext bằng KMS không?
3. Nếu **database admin** tạo snapshot, họ có được phép chia sẻ nó ra ngoài tenant/account không?
4. Nếu tài khoản backup bị disable, có còn **đường khôi phục khẩn cấp** đủ tách biệt và đã diễn tập?
5. Nếu policy cho phép giữ 30 ngày, các bản sao/tầng archive khác có giữ lâu hơn ngoài dự kiến?
6. Nếu snapshot được restore từ trước một sự cố identity, ai ngăn quyền cũ hoạt động trở lại?

**Trust boundary** quan trọng nhất là đường từ **data plane production** sang **backup control plane**, từ backup storage sang **restore environment**, và từ **operator/CI** sang hệ thống khóa và chính sách retention. TLS/encryption không xóa bỏ boundary vì dữ liệu vẫn được giải mã và truy cập ở đích.

## 5. Sơ đồ DFD: nguồn, bản sao, khóa và đường khôi phục

~~~mermaid
flowchart LR
    USER[User / Tenant] -->|B1 Request| API[Application / PEP]
    API -->|B2 Scoped operations| DB[(Primary DB)]
    DB -->|B3 Base backup / snapshot| RUN[Backup Runner]
    DB -->|B4 WAL / log stream| LOGS[(Transaction Log Archive)]
    RUN -->|B5 Encrypted backup| VAULT[(Backup Vault)]
    RUN -->|B6 Inventory / checksum metadata| MAN[(Manifest Store)]
    VAULT -->|B7 Protected copy| DR[(Separate DR Account / Region)]
    KMS[Key Manager / KMS] -->|B8 Key-use grants| RUN
    KMS -->|B9 Restore decrypt| REST[Isolated Restore Environment]
    VAULT -->|B10 Approved restore| REST
    LOGS -->|B11 PITR chain| REST
    MAN -->|B12 Verify versions/hashes| REST
    REST -->|B13 Verified promotion| PROD[Recovery Production]
    OPS[Backup Operator] -->|B14 Scheduled backup control| RUN
    SEC[Security / Recovery Approver] -->|B15 Restore approval| REST
    RUN -.->|B16 Audit events| AUD[(Protected Audit)]
    REST -.->|B17 Audit events| AUD
~~~

**B1–B17 là ranh giới minh họa.** Các sản phẩm backup quản lý cloud có thể không có một runner truy cập trực tiếp DB theo đúng hình; các event bảo mật cần được gửi tới audit sink có quyền và retention riêng. Khi áp dụng cần vẽ lại theo kiến trúc và identity thật, không suy ra một sản phẩm mặc định an toàn chỉ vì có service tên Vault.

### Phân tách quyền theo đường

| Đường | Principal mong muốn | Bảo vệ |
| --- | --- | --- |
| Primary → Backup runner | Backup workload identity, chỉ tài sản cần backup | Database/snapshot grants hẹp, issuer/audience/TTL |
| Backup runner → Vault | Write/append theo job/prefix phù hợp | Không mặc nhiên delete/alter retention hoặc read mọi copy |
| Vault → DR copy | Replication identity chuyên trách | Destination trust/KMS/scope, verify integrity |
| Vault → Restore | Restore principal riêng, JIT và approval | Chọn recovery point/target, audit, không public |
| Restore → New production | Release/incident owner | Security gates, identity/policy/data reconciliation |
| Operator → Control plane | Quản lý lịch và job, không phải dữ liệu plaintext mặc định | SoD với key use, destructive actions, approval |
| Security → KMS/IAM | Quản trị grants và recovery key theo policy | Không gộp một người có toàn quyền tạo–đọc–xóa–che dấu |

**Một principal có quyền tạo snapshot không tự cần quyền export/share/restore/delete snapshot.** Nếu platform không tách được các hành động này, ghi nhận hạn chế và sử dụng **compensating controls** như tách account, approval, JIT, điều kiện IAM, audit và giám sát ngoài tài khoản nguồn.

## 6. Kiểm kê backup và snapshot: không chỉ đếm file hoặc bucket

**Backup inventory** là danh mục nguồn, điểm khôi phục và mọi bản sao tiếp theo. Một asset có thể tạo nhiều artifact: base snapshot, incremental blocks, transaction logs, manifest, index, object versions và bản copy ở disaster-recovery (DR) account. Nếu chỉ biết tên bucket thì chưa biết liệu có đủ dependency để restore hay không.

### Trường cần ghi

| Thuộc tính | Câu hỏi |
| --- | --- |
| Asset/resource ID | Database, schema, tenant, volume, bucket, namespace hoặc ứng dụng nào? |
| Data owner/classification | Có PII, payment, secrets, health data, source code, audit hoặc dữ liệu regulated? |
| Scope/tenant | Snapshot ở cấp cluster chứa bao nhiêu tenant, có tách được khi restore? |
| Recovery objectives | RPO, RTO, consistency và thành phần ứng dụng phải restore cùng nhau? |
| Backup type & dependencies | Full, incremental/differential, WAL/PITR, object version, config và schema version? |
| Source and destination | Account/project, region, vault/bucket, storage class, third-party processor? |
| Security principals | Ai được create/list/read/share/copy/delete/restore/change retention/use key? |
| Encryption and key | Key ownership, KMS policy, key version, algorithm/config, cross-account grants? |
| Integrity evidence | Manifest, checksum, signature/provenance, successful restore drill, error records? |
| Retention/immutability | TTL, lock mode, legal hold, minimum retention, lifecycle và exception? |
| Recovery procedure | Restore runner/tool, app version, approval, secrets references, network segmentation? |
| Operational owner | Ai nhận cảnh báo, chịu trách nhiệm thử restore, phê duyệt purge và xử lý thất bại? |

### Ví dụ manifest mô tả một recovery point

~~~yaml
# Ví dụ minh họa: không phải cấu hình của một dịch vụ backup cụ thể.
recovery_point:
  id: orders-20261203-0200
  protected_asset: orders-primary
  tenant_coverage:
    mode: multi_tenant_database
    tenants: all-in-source
  classification: restricted
  created_at: "2026-12-03T02:00:00Z"
  backup_type: base_snapshot
  consistency: application_consistent
  database_checkpoint_ref: checkpoint-9233
  required_log_chain_ref: orders-wal-series-88
  source_environment: production
  destination:
    account_ref: independent-backup-account
    vault_ref: orders-vault
    region_ref: approved-dr-region
  encryption:
    required: true
    key_ref: backup-recovery-key-1
  retention:
    expires_after_policy: "30d"
    immutable_until_ref: retention-policy-42
  last_restore_verification:
    result: pending
  owner: data-platform
~~~

**Không coi một trường như consistency: application_consistent hay result: success là bằng chứng** nếu do service tự khai mà không có kiểm tra. Manifest phải được tạo bởi pipeline tin cậy, bảo vệ sửa đổi trái phép, đối chiếu **source checkpoint, integrity và restore outcome**, và ghi rõ nếu copy còn thiếu transaction log.

### Mối liên hệ với data minimization

Nếu workload chỉ cần lưu một vài field, sao chép toàn bộ cluster nhiều tenant tạo **blast radius lớn**. Tuy nhiên backup cấp volume/cluster có thể là phương pháp khả thi duy nhất để đạt RTO; nên phân biệt:

- **Recovery copy** cần giữ tính nhất quán toàn nguồn: yêu cầu đặc quyền/khóa/retention chặt.
- **Analytics/export copy** phục vụ truy vấn: nên chọn projection, giảm field và scope.
- **Tenant-specific restore**: xem khả năng restore vào vùng cách ly và trích xuất đúng tenant, thay vì đưa full backup vào môi trường tenant đó.

Không tự gọi một bản **backup multi-tenant** là bản sao chỉ thuộc tenant A vì một người dùng A yêu cầu phục hồi; quyền trên snapshot có thể bao trùm dữ liệu của nhiều chủ thể.

## 7. Cô lập backup khỏi sự cố production và ransomware

Một chiến lược phục hồi thường tham chiếu **nhiều bản sao, nhiều failure domains và ít nhất một đường phục hồi không thể bị phá từ quyền production thông thường**. Một quy tắc ghi nhớ phổ biến là **3-2-1** (nhiều bản copy, đa dạng nơi hoặc phương tiện, có bản ngoài môi trường chính), hoặc các biến thể bổ sung immutability/offline và restore verification. Đây là **heuristic**, không phải bảo đảm: ba bản sao cùng dùng một IAM admin/backup key có thể cùng thất bại.

### Các lớp failure domain

| Cấp độ cô lập | Có thể giảm rủi ro nào | Giới hạn |
| --- | --- | --- |
| Khác volume trong một host | Hỏng một volume | Host/OS/credential chung có thể phá cả hai |
| Khác máy/zone | Sự cố thiết bị/zone | Cùng account admin, region, key hoặc network |
| Khác region | Region outage | Account compromise, policy/KMS shared, replication lỗi |
| Khác account/project và IAM boundary | Giảm blast radius của production credentials | Organizational/root trust và cross-account roles có thể vẫn quá mạnh |
| Dedicated recovery vault với retention lock | Hạn chế sửa/xóa trong cửa sổ | Cấu hình/lock mode/retention phải được kiểm chứng; có thể vẫn bị lộ nếu quyền decrypt rộng |
| Offline hoặc air-gapped | Giảm đường điều khiển từ production | Logistics, độ cũ của bản sao, RPO/RTO và kiểm thử |

**Isolation là thuộc tính của quyền thực tế và đường kết nối**, không chỉ tên account hoặc mạng private. Nếu production role có quyền assume backup administrator ở account riêng, hai account không còn là hai security domains độc lập đúng nghĩa.

### Mô hình cô lập phòng thủ theo tầng

~~~mermaid
flowchart LR
    PROD[Production / Workload] -->|Scoped write-only backup transfer| ING[Backup Ingest]
    ING --> VAULT[(Protected Backup Vault)]
    VAULT -->|Policy-controlled replication| COPY[(Separate Account / DR Vault)]
    VAULT --> LOG[(Independent Audit / Alerts)]
    COPY --> LOCK[Immutable Retention Controls]
    OPS[Production Operator] -.->|No delete/retention admin| COPY
    RSEC[Recovery Security Approver] -->|JIT approval| REST[Isolated Restore Runner]
    REST -->|Approved read/decrypt| COPY
    REST --> CLEAN[Validated Recovery Environment]
~~~

Sơ đồ nêu **ý định phân quyền**, không phải đặc tính tự động của mọi cloud service. Thực tế quyền ghi, liệt kê và xóa có thể phụ thuộc API backup; phải kiểm thử với role production bị giới hạn để biết nó **không thể** xóa recovery points hoặc thay lock policy.

### Ransomware resistance cần xử lý cả quyền quản trị

Các câu hỏi không thể bỏ qua:

1. Nếu runtime application bị chiếm, nó có quyền ghi đè/delete chính backup object không?
2. Nếu CI/CD role có quyền sửa job schedule, attacker có thể ngừng tạo backup mà không cảnh báo trong nhiều ngày không?
3. Nếu root/organization admin bị chiếm, retention lock đang ở chế độ nào và còn đường bypass nào không?
4. Nếu attacker phá key/disable KMS grants, bản sao immutable có còn giải mã được không?
5. Nếu backup nhận dữ liệu bị mã hóa/hỏng từ nguồn, có tồn tại điểm **sạch và nhất quán trước sự cố** theo retention không?
6. Nếu cả telemetry nằm ở cùng account, ai phát hiện backup bị ngừng hoặc xóa log?

**Immutability không đồng nghĩa sạch hoặc còn dùng được.** Một snapshot bất biến có thể lưu dữ liệu đã bị ransomware mã hóa ngay trước lúc chụp. Phải có lịch sử điểm phục hồi, khả năng xác định mốc sạch, integrity verification và diễn tập.

## 8. Immutability, object lock và retention: cần hiểu chính xác khả năng bảo vệ

Một số hệ thống hỗ trợ **WORM (write once, read many)**, object lock, immutable backup vault, retention lock, legal hold hoặc versioning. Những tính năng này **khác nhau về mức cưỡng chế** theo sản phẩm/chế độ.

### Phân biệt các lớp bảo vệ

| Cơ chế | Mục đích | Điều cần kiểm chứng |
| --- | --- | --- |
| Versioning | Giữ lịch sử object | Ai xóa version cũ, tạo delete marker hoặc sửa lifecycle? |
| Retention policy | Tự quản lý thời gian giữ | Ai thay ngắn TTL, xóa trước hạn, thay class hoặc replication? |
| Governance-mode lock (nếu có) | Chặn đa số thao tác thông thường | Quyền bypass lock dành cho ai và có giám sát không? |
| Compliance-mode lock (nếu có) | Cưỡng chế retention chặt hơn theo cơ chế của provider | Điều kiện và giới hạn cụ thể của nền tảng, account và thời hạn |
| Legal hold (nếu có) | Ngăn xóa theo trường hợp giữ đặc biệt | Ai đặt/gỡ hold, liên hệ với retention policy? |
| Vault lock | Bảo vệ recovery points theo quy tắc vault | Ai quản lý/vô hiệu lock, tính bao phủ tài sản, delay kích hoạt? |
| Offline copy | Tránh API xóa trực tiếp qua production network | Chu kỳ chuyển, custody, integrity và khả năng restore |

**Không coi những tên tính năng là tương đương**. Ví dụ một bản copy có bucket versioning nhưng **cùng admin có thể xóa mọi version** không tạo khả năng chống phá hủy mạnh. Ngược lại retention không thể rút ngắn theo một chế độ cụ thể có thể làm khó việc **xóa dữ liệu theo chính sách**; cần lựa chọn thời hạn sau khi đánh giá business, backup recovery và nghĩa vụ áp dụng.

### Cấu hình phải chống “bypass vận hành”

Một hệ thống có snapshot lock nhưng các script còn quyền:

~~~text
delete_backup_snapshot()
shorten_retention_to_zero()
disable_backup_schedule()
destroy_backup_key()
copy_backup_to_unapproved_account()
restore_to_public_test_database()
~~~

thì cần xác định từng thao tác là **không thể thực hiện bởi role thường**, hoặc chỉ qua **control-plane workflow có phê duyệt**. Đừng cung cấp một flag **skip_backup_security_checks=true** cho tất cả operator chỉ để tiện xử lý lỗi.

### Retention không nhất thiết phải dài nhất có thể

Giữ backup rất dài có thể tăng **chi phí, khả năng lộ PII, phức tạp key lifecycle và số recovery points chứa dữ liệu cũ**. Giữ quá ngắn có thể không phát hiện kịp **corruption hoặc ransomware tồn tại âm thầm**. Cần cân bằng lịch sử phục hồi, threat detection lag, quy định/khả năng xóa, lưu trữ và thời gian khôi phục.

## 9. Least privilege và separation of duties cho backup control plane

Backup system có thể có quyền cao để đọc dữ liệu mà API nghiệp vụ không cho xem trực tiếp. Vì vậy **backup operator là một privileged principal**, ngay cả khi UI chỉ có nút “Create Backup”.

### Vai trò nên cân nhắc

| Role chức năng | Nhiệm vụ | Không nên tự có |
| --- | --- | --- |
| Backup scheduler | Tạo/chạy các job cho asset được giao | Đọc plaintext, xóa vault hoặc đổi KMS key policy |
| Backup writer | Ghi backup/manifest vào prefix/vault cần thiết | Retention bypass, delete recovery points đã khóa |
| Backup observer | Xem job health, lag, metadata an toàn | Tải full backup chứa PII hoặc KMS decrypt |
| Backup custodian | Quản lý storage/retention theo workflow | Tự restore sang môi trường tùy ý và đọc dữ liệu |
| Recovery approver | Duyệt một lần restore/target | Không mặc nhiên tự thực thi và tự duyệt |
| Restore executor | Thực hiện restore đúng điểm/đích được duyệt | Toàn quyền export/share mọi backup |
| Key administrator | Quản lý vòng đời grant/key | Không tự có quyền decrypt data theo mặc định |
| Security auditor | Xem audit và evidence | Không sửa/xóa log hoặc backup artifacts |

**Không bắt buộc mọi tổ chức có đúng tám role**. Điều bắt buộc là **phân tích những quyền có thể kết hợp để đọc/xóa/che dấu mọi bản sao**, rồi áp phân tách hoặc compensating controls phù hợp.

### Effective permission và privilege escalation

Xem xét những quyền gián tiếp:

- Quyền **AssumeRole/impersonate** restore operator.
- Quyền sửa **backup policy/IAM/KMS grants** rồi tự cấp quyền decrypt.
- Quyền sửa **CI/CD pipeline** để chạy backup job bằng principal mạnh.
- Quyền đọc **environment variables/secret store** của backup agent.
- Quyền tạo **restore target** rồi thay IAM/network cho người khác đọc.
- Quyền **disable hoặc xóa audit**, alerts, immutability policies.

Một người không có nút **Download Snapshot** nhưng có quyền tự sửa role để bật nút ấy vẫn nằm trong blast radius cần bảo vệ. Thực hiện **access review theo effective permissions**, không chỉ group name.

### Grant tạm thời cho restore

~~~yaml
# Mẫu mô tả phê duyệt, không phải một token có chữ ký.
restore_approval:
  request_ref: restore-204
  asset_ref: orders-primary
  recovery_point_ref: orders-20261203-0200
  target_ref: isolated-recovery-account
  purpose: incident-recovery-drill
  requester_ref: recovery-operator-1
  approved_by: security-reviewer-2
  valid_from: "2026-12-03T09:00:00Z"
  valid_until: "2026-12-03T10:00:00Z"
  restrictions:
    internet_egress: denied_unless_approved
    customer_read_access: denied_until_validation
    production_promotion: separate_approval_required
~~~

Một YAML được chỉnh tay **không phải bằng chứng authority**. Thành phần thực thi phải xác minh approval từ store tin cậy hoặc bằng chứng chống sửa đổi, kiểm tra **resource, identity, scope, expiry** và audit các tác động thực.

## 10. Mã hóa backup: bảo vệ dữ liệu và giữ đường giải mã phục hồi

**Encryption at rest** và **encryption in transit** cần thiết trong nhiều threat models, nhưng không thay **IAM, storage isolation, data minimization, audit và restore integrity**. Nếu workload có quyền đọc backup object **và** quyền decrypt key, ciphertext vẫn có thể trở thành plaintext ở nơi không được phép.

### Các lớp mã hóa

| Lớp | Bảo vệ | Điểm thiết kế |
| --- | --- | --- |
| Trong truyền tải | Dữ liệu rời source qua backup/network | Kênh được xác thực, kiểm tra endpoint trust, TLS/cert lifecycle |
| Phía client/backup agent | Dữ liệu được encrypt trước khi rời vùng nguồn | Key distribution, metadata/manifest và key lifecycle |
| Phía storage provider | Mã hóa object/volume lưu trữ | Quyền storage read và quyền decrypt phải được xem cùng nhau |
| Envelope encryption | Data Encryption Key (DEK) bảo vệ dữ liệu, Key Encryption Key (KEK) bảo vệ DEK | KMS grants, key wrapping, key version và recovery |
| Tách key theo zone/tenant | Có thể giảm blast radius | Khó khăn restore nhiều tenant, rotation, cross-account grants |

### Key lifecycle phải đi cùng backup lifecycle

Một bản backup giữ 90 ngày nhưng key hết hiệu lực hoặc bị xóa ở ngày 30 có thể **mất khả năng khôi phục**. Ngược lại, giữ key vô hạn và cấp quyền decrypt rộng có thể làm tăng rủi ro lộ dữ liệu. Cần quy hoạch:

1. **Key owner, key reference, key version** được ghi trong manifest mà không lộ key material.
2. **Backup encrypt identity** có quyền dùng key đúng action; restore decrypt identity riêng và có approval.
3. **Key rotation** tương thích với các backup cũ, kể cả bản cross-region hoặc offline.
4. **Revocation/disable/destroy** được bảo vệ bằng approval/holds và hiểu tác động đến recovery.
5. **KMS outage** được đưa vào DR plan: restore runner có thể dùng key trong môi trường nào, có phụ thuộc cùng region/account đang gặp sự cố không?
6. **Recovery test** sử dụng IAM và khóa thực được phép, không chỉ restore một bản plaintext test.

### Lỗi điển hình

~~~text
Backup object exists. Checksum passes.
Encryption key from KMS is unavailable or destroyed.
=> Data cannot be restored even though the snapshot appears intact.

Production database uses key-prod-1.
Backup copied to region B, but restore role there lacks decrypt grant.
=> Cross-region copy exists but DR recovery fails.

Backup key can be used by all CI jobs.
=> Short-lived job compromise may decrypt broad historical datasets.
~~~

**Fail secure:** không tự bỏ mã hóa hoặc xuất bản plaintext từ backup khi KMS không sẵn sàng. Trả trạng thái không thể khôi phục, kích hoạt runbook khôi phục khóa hợp lệ và tránh “sửa nhanh” bằng superuser grants không được phê duyệt.

### Không nhầm key rotation với xóa dữ liệu

Một số nền tảng rotation giữ khả năng giải mã bằng các key versions cũ; vì vậy **rotate key không tự xóa backup**. Ngược lại, hủy key có thể làm dữ liệu không giải mã được nhưng **không chứng minh không có plaintext copies, keys đã export hoặc snapshot được mã hóa bằng key khác**. Khi xem xét cryptographic erasure phải kiểm kê toàn bộ bản sao và key material.

## 11. Tính nhất quán: backup có dữ liệu chưa chắc khôi phục được ứng dụng

Một volume snapshot có thể được tạo trong lúc hệ thống đang ghi. Snapshot đó đôi khi chỉ **crash-consistent**: tương đương trạng thái disk ở một thời điểm sau khi máy đột ngột mất điện. Database có thể tự chạy recovery từ WAL/journal nếu công nghệ và cấu hình cho phép, nhưng điều này không tự chứng minh **toàn bộ ứng dụng** đã trở lại trạng thái hợp lệ.

**Application-consistent backup** yêu cầu phối hợp để các thành phần phục hồi cùng một mốc nghiệp vụ phù hợp: DB checkpoint/transaction, file/object storage, queue/outbox, schema version và một số state bên ngoài.

### Phân biệt các mức consistency

| Mức | Bảo đảm dự kiến | Rủi ro cần kiểm chứng |
| --- | --- | --- |
| File copy thông thường | Có bytes được copy trong khoảng thời gian | File thay đổi lúc copy; metadata/data có thể lệch |
| Crash-consistent snapshot | Trạng thái storage nhất quán theo cơ chế snapshot | DB/application recovery còn phụ thuộc journal/WAL và quy trình |
| Transactionally consistent DB backup | DB state có thể phục hồi ở một boundary transaction phù hợp | Không tự đồng bộ với object store, payment provider, cache |
| Application-consistent multi-component | Các dependency được chụp/điều phối về trạng thái nghiệp vụ có thể sử dụng | Coordination, quiesce overhead, distributed transactions |
| PITR tới một mốc | Chọn điểm trong lịch sử theo log chain hợp lệ | Log thiếu/hỏng, version incompatibility, không đảo được side effect ngoài DB |

### Ví dụ Orders DB và Object Storage

Ở T1, user yêu cầu upload hóa đơn:

~~~text
T1   Application ghi file PDF vào object storage.
T2   DB commit invoice record trỏ tới object key.
T3   Snapshot DB được tạo.
T4   Object store backup được tạo từ trạng thái khác.
~~~

Nếu restore DB tại T3 nhưng object storage backup chỉ chứa trạng thái **trước T1**, invoice record tồn tại mà file không có. Nếu ngược lại, storage chứa file chưa được commit trong DB, sẽ có **orphan object**. Cả hai tình huống đòi **reconciliation** hoặc một cơ chế snapshot phối hợp, không thể giải quyết chỉ bằng snapshot DB.

### Giao dịch tài chính còn khó hơn

Một refund đã được Payment Provider xử lý trước khi DB backup được tạo; khi phục hồi DB cũ, trạng thái nội bộ có thể báo “chưa hoàn”. Nếu worker tiếp tục **replay job** không có idempotency và provider reconciliation, hệ thống có thể **gửi lệnh hoàn tiền trùng**.

Vì vậy restore một hệ thống có external side effect phải gồm:

1. **Event/transaction IDs** và provider references để xác định hành động đã xảy ra.
2. **Idempotency keys** gắn đúng business operation.
3. **Reconciliation** trước khi phát lại các job từ outbox/queue.
4. **Điểm đóng băng executor** hoặc chặn side effect trong lúc phục hồi, tránh hai hệ đồng thời phát lệnh.
5. **Approval/workflow version** và quyền executor được tái kiểm tra trước khi chạy tiếp.

### Kết luận về consistency

Một bản backup được định danh “application-consistent” cần ghi rõ **những thành phần nào nằm trong boundary, mốc kiểm tra nào và những phụ thuộc nào không thể chụp atomic**. Không được suy từ nhãn trong UI rằng mọi SaaS, provider, queue và object store có thể khôi phục atomically.

## 12. Database recovery, WAL/PITR và chain dependency

Các hệ quản trị CSDL hỗ trợ phương thức sao lưu khác nhau; ví dụ full physical backup, logical dump, snapshot volume, transaction log archiving, native managed service backup và point-in-time recovery. Không nên giả định một command/format dùng chung cho mọi DB.

### Những điều cần biết trước khi dùng PITR

- **Base backup** ở mốc nào, thuộc phiên bản DB/cluster nào?
- **WAL/binlog/transaction log** có đầy đủ, liên tục từ base backup tới recovery time cần chọn không?
- Log chain nằm trong bucket/account nào, có được encrypt, immutability và retention tương đương base backup không?
- Có **timeline/epoch, failover history hoặc log sequence** nào làm mốc khôi phục không?
- Restore target có **DB engine version, extensions, collations, schema, parameter settings** tương thích không?
- Quá trình recovery phát hiện corrupt/missing segment hay silently trả mốc cũ?
- Có khả năng chọn **điểm trước khi lỗi logic hoặc ransomware bắt đầu**, không chỉ trước thời điểm phát hiện?

### Ví dụ timeline

~~~text
00:00  Base backup B1 hoàn thành.
00:01  Transaction logs bắt đầu được archive.
09:30  Order 101 hoàn tất thanh toán.
10:05  App version mới gây lỗi ghi status sai.
11:00  Sự cố được phát hiện.
11:10  Team xác định một recovery point trước 10:05.

Mục tiêu:
  - kiểm chứng log chain đầy đủ;
  - restore cô lập đến điểm hợp lệ;
  - đối chiếu external payment/warehouse/queue state;
  - không tự đưa DB cũ vào production trước kiểm tra security gates.
~~~

Thời điểm **10:05** ở trên chỉ là ví dụ: phát hiện lỗi lúc 11:00 không có nghĩa mọi dữ liệu từ 10:05 đến 11:00 nên vứt bỏ; business cần quyết định **roll forward/replay/surgical repair** hay restore một mốc khác dựa trên độ mất dữ liệu chấp nhận được.

### Backups incremental và dependency graph

~~~text
Full Backup F1
  + Incremental I2
  + Incremental I3
  + Log segments L4...Ln
     -> Recoverable Point Rn

Nếu I2 hoặc một log segment cần thiết mất/hỏng,
R_n có thể không khôi phục được dù F1 và I3 còn.
~~~

Không xóa một base backup chỉ vì đã có incremental mới nếu chain còn phụ thuộc. Retention/lifecycle phải tính **các object phụ thuộc và manifest**, đồng thời test restore từ những mốc **gần nhất, trung gian và cũ nhất còn được cam kết**.

## 13. Integrity, authenticity và phát hiện backup bị sửa/hỏng

Backup storage có thể báo object upload thành công mà nội dung vẫn có vấn đề: dữ liệu nguồn đã sai, file bị cắt, manifest sai, log chain thiếu hoặc một actor có quyền đã **thay cả dữ liệu và checksum**. Phải phân biệt **kiểm tra bytes** với **kiểm chứng nguồn và khả năng sử dụng**.

| Kiểm tra | Phát hiện gì | Không tự chứng minh |
| --- | --- | --- |
| Size/number of objects | Trống/thiếu artifact rõ rệt | Dữ liệu nguyên vẹn hoặc đúng resource |
| Checksum/hash | Corruption/thay đổi bytes so với digest đáng tin | Ai tạo digest, data source sạch, key còn dùng được |
| Authenticated encryption | Integrity của ciphertext theo mode/key đúng | Nội dung nghiệp vụ chính xác |
| Signed manifest/provenance | Artifact thuộc pipeline/nguồn phù hợp nếu khóa ký và verification an toàn | Pipeline không bị chiếm hoặc backup restore được |
| DB consistency check | Cấu trúc và trạng thái DB phù hợp với công cụ | Các dependency ngoài DB nhất quán |
| Sample data/query tests | Một số invariants nghiệp vụ đúng | Mọi record đúng, mọi transaction đúng |
| Full restore rehearsal | Bằng chứng thực tế về đường khôi phục ở một tình huống | Mọi recovery point tương lai đều có thể khôi phục |

### Manifest là tài sản cần chống giả mạo

~~~json
{
  "backup_id": "orders-20261203-0200",
  "source_asset": "orders-primary",
  "source_checkpoint": "checkpoint-9233",
  "backup_format_version": 4,
  "objects": [
    {
      "object_ref": "base-part-001",
      "size_bytes": 1048576,
      "digest_algorithm": "SHA-256",
      "digest": "illustrative-not-a-real-digest"
    }
  ],
  "log_chain_ref": "orders-wal-series-88",
  "encryption_key_ref": "backup-recovery-key-1",
  "created_by_workload": "trusted-backup-runner",
  "manifest_integrity_ref": "signed-attestation-reference"
}
~~~

**Ví dụ trên không chứa chữ ký/hash hợp lệ**; không được đem vào production để verify. Trong thực tế, digest phải được tính từ bytes, nguồn manifest phải được bảo vệ, phép kiểm tra phải dùng khóa/nguồn tin cậy và thông tin certificate/key phiên bản hợp lệ. Không chỉ dùng các trường JSON do người yêu cầu restore gửi để chứng minh backup an toàn.

### Tính toàn vẹn và dữ liệu độc hại

Một bản backup được ký đúng có thể chứa **malware, web shell, tài khoản backdoor hoặc dữ liệu đã bị sửa trước thời điểm snapshot**. Integrity chứng minh bytes không bị thay đổi trái với một reference, **không chứng minh dữ liệu là lành tính**. Trong sự cố compromise:

- Xác định **mốc sự cố có thể bắt đầu** bằng log và forensic evidence.
- Chọn recovery point trước mốc khả nghi hoặc thực hiện remediation được kiểm soát.
- Quét/kiểm tra artifact, image, config và account state trong vùng cô lập.
- Không chạy scripts hoặc automation từ snapshot nghi nhiễm với quyền production trước xác minh.
- Thay/thu hồi credential có thể đã bị lộ, không dùng lại key cũ chỉ vì có trong backup.

## 14. Backup schedule, completeness và monitoring có thể kiểm chứng

Một backup job báo “Success” chưa chắc đã bảo vệ hết dữ liệu cần thiết. Có thể **bỏ sót volume mới, schema mới, object prefix mới, tenant mới hoặc transaction logs**. Monitoring cần bao gồm **coverage và khả năng phục hồi**, không chỉ trạng thái job.

### Chỉ số và ý nghĩa

| Chỉ số | Cần đo | Cạm bẫy |
| --- | --- | --- |
| Last successful recovery point | Điểm backup hợp lệ gần nhất cho mỗi asset | Một job khác thành công không chứng minh asset này được backup |
| Effective RPO lag | Khoảng cách thời gian so với điểm phục hồi thực có thể dựng | Snapshot mới nhưng WAL chain thiếu |
| Protected asset coverage | Tỷ lệ DB/volume/bucket/tenant/service thuộc policy đã backup | Inventory tài sản không đầy đủ tạo 100% giả |
| Restore verification age | Khoảng cách từ lần restore drill thành công gần nhất | Job success khác restore success |
| Recovery point integrity | Manifest/hash/log chain kiểm chứng | Hash tự sinh từ dữ liệu đã bị sửa |
| Retention compliance | Recovery points còn đủ lịch sử và lock đúng yêu cầu | Archive cũ đã xóa sớm hoặc giữ quá hạn |
| Immutable copy coverage | Tài sản rủi ro cao có bản copy không bị xóa bằng principal nguồn | Immutability mode/role thực chưa được thử |
| Key recoverability | Restore có quyền và key phiên bản tương thích | KMS account/region outage hoặc key bị disabled |
| Backup job failures | Số lỗi, trend, retry/backlog | Retry che giấu việc bỏ lỡ nhiều recovery windows |
| Unexpected administrative changes | Thay schedule/destination/retention/grants/key | Người đổi backup policy cũng có thể sửa alarm |

### Anti-pattern giám sát

~~~text
Backup dashboard: GREEN.
Reason: daily scheduled job returned HTTP 200.

Actual state:
  - database added a new tablespace not covered;
  - WAL archive failed for 12 hours;
  - backup KMS key was disabled;
  - independent vault copy has not replicated for 3 days;
  - last successful restore test was never recorded.

Conclusion: green job status is insufficient evidence.
~~~

### Thiết kế alerts và ngưỡng

Alert cần gắn **mục tiêu RPO/RTO, criticality và retention** với asset cụ thể. Ví dụ không nên chờ một tuần mới cảnh báo khi nguồn có RPO nhỏ và backup log bị thiếu; với dữ liệu tái tạo được, chính sách có thể khác. Không đưa ra ngưỡng cố định chung khi chưa biết yêu cầu nghiệp vụ.

Các alert đặc biệt hữu ích: **backup không chạy**, **replication lag**, **log archive gap**, **immutability/retention bị thay**, **snapshot bị share ra account lạ**, **KMS grants thay**, **nỗ lực delete bị chặn**, **restore vào đích chưa phê duyệt** và **không còn diễn tập đúng hạn**.

**Observability độc lập** quan trọng: nếu cùng admin quyền production có thể vô hiệu alarm và xóa mọi log, khi xảy ra sự cố có thể không còn bằng chứng cần dùng. Gửi audit/metrics phù hợp tới vùng có IAM/retention riêng.

## 15. Retention và data deletion: vấn đề xóa khỏi backup không đơn giản

Backup có thể chứa **dữ liệu đã bị xóa khỏi primary**. Một số bản sao có WORM/immutability hoặc dạng physical snapshot không hỗ trợ xóa có chọn lọc từng record mà vẫn giữ integrity. Điều này tạo xung đột cần giải quyết có chủ đích giữa **data minimization/privacy**, **khả năng phục hồi**, **lưu giữ bắt buộc** và **security integrity**.

### Bốn trạng thái không đồng nhất

| Trạng thái | Ý nghĩa | Độ bảo đảm |
| --- | --- | --- |
| Xóa ở primary | Row/object không còn trong nguồn hiện hành | Chưa nói gì về backup, cache, replica |
| Chặn truy cập active copies | Search/cache/report không còn trả dữ liệu | Offline backup có thể còn |
| Xóa/expire recovery copy | Backup nằm ngoài retention hoặc được purge theo khả năng công nghệ | Không chứng minh vendor/device đã xóa |
| Khôi phục rồi reconcile deletion | Bản restore được áp quy tắc xóa hiện hành trước phục vụ | Cần deletion ledger/authority và test |

**Không tuyên bố “đã xóa hoàn toàn” nếu còn bản immutable backup trong thời hạn có thể phục hồi**. Đồng thời không thể coi retention backup là lý do để lưu mọi dữ liệu vô hạn; hãy xác định **chính sách cụ thể dựa trên yêu cầu tổ chức và pháp lý áp dụng**, có data owner, lịch review và bằng chứng.

### Deletion ledger và restore-time remediation

Một phương án thiết kế là lưu **dấu vết yêu cầu xóa/ẩn có integrity** ở một control plane được bảo vệ, tránh chứa thêm PII không cần thiết:

~~~yaml
deletion_rule:
  id: del-1012
  tenant_ref: tenant-A
  subject_ref: pseudonymous-customer-41
  effective_version: 84
  applicable_datasets:
    - customer_contact
    - customer_marketing_profile
  reason_ref: retention-policy-11
  required_on_restore: true
  status: active
~~~

Khi restore từ recovery point **trước khi deletion_rule có hiệu lực**, vùng khôi phục phải **đối soát rule mới nhất**, áp xóa/masking/suppression hoặc hạn chế truy cập phù hợp **trước khi cho phép ứng dụng phục vụ**.

### Tại sao còn cần guard khi đã có ledger?

- Ledger có thể mất hoặc cũ nếu nó được restore cùng điểm backup cũ.
- Subject ID có thể bị thay/tái cấp nếu thiết kế identity không ổn định.
- Bản copy đã gửi vendor/downloaded client có vòng đời ngoài hệ thống.
- Tombstone/delete event có thể đến sau old upsert và bị data pipeline ghi đè.
- Một số record cần giữ theo nghĩa vụ hợp lệ nhưng không được cung cấp cho người dùng cũ.

Phải **bảo vệ ledger độc lập hoặc tái tạo từ nguồn authority hiện hành**, kiểm tra version, audit và trạng thái từng target. Không dùng lệnh xóa tùy ý dựa trên header hoặc message không được xác thực.

### Legal hold và retention exception

Nếu có **legal hold** hoặc nghĩa vụ lưu giữ đặc biệt, cần quy trình xác minh ai có quyền tạo/gỡ hold, những bản sao nào bị ảnh hưởng và cách tránh sử dụng dữ liệu ngoài mục đích cho phép. Không tự suy luận “legal hold” luôn cho phép truy cập bản sao; hold có thể chỉ chặn xóa, **quyền đọc vẫn phải được kiểm soát riêng**.

## 16. Restore an toàn: vùng khôi phục không được thành đường đọc trộm dữ liệu

**Restore là một hành động bảo mật nhạy cảm**: nó chuyển một bản sao chứa dữ liệu gốc, quyền cũ, config và secrets references vào môi trường mới. Việc “khôi phục thành công” phải bao gồm **chọn đúng recovery point, đúng target, xác minh identity và khóa, kiểm tra dữ liệu và chính sách trước phục vụ**.

### Trình tự khôi phục được đề xuất

~~~mermaid
flowchart TD
    A[Incident / Recovery Request] --> B[Verify requester & asset scope]
    B --> C{Approval & recovery point valid?}
    C -->|No| X[Reject and audit]
    C -->|Yes| D[Create isolated restore environment]
    D --> E[Grant time-bound read/decrypt access]
    E --> F[Verify backup manifest, logs, compatibility]
    F --> G{Integrity and dependency checks pass?}
    G -->|No| Q[Quarantine / investigate / choose another point]
    G -->|Yes| H[Restore data and application dependencies]
    H --> I[Reconcile IAM, tokens, deletion, tenant mappings]
    I --> J[Run security and business consistency tests]
    J --> K{Release gate passes?}
    K -->|No| Q
    K -->|Yes| L[Approved promotion / traffic switch]
    L --> M[Monitor, close JIT grants, retain evidence]
~~~

### Các giai đoạn

| Giai đoạn | Đầu ra cần có | Lỗi cần chặn |
| --- | --- | --- |
| Khởi tạo | Incident/change ID, asset, mục tiêu, RPO/RTO, requester | User/tenant không có quyền yêu cầu toàn snapshot |
| Chọn điểm | Recovery point được kiểm chứng sạch, đủ chain/key | Restore bản mới nhất nhưng đã nhiễm mã độc |
| Chọn target | Account/network/storage isolate, IAM và egress hạn chế | Restore DB production sang public test endpoint |
| Cấp quyền | Restore identity JIT, KMS grants đủ hẹp, audit | Dùng shared root key hoặc admin toàn hệ |
| Kiểm chứng artifact | Hash/manifest/log chain và restore tool compatibility | Giải nén/chạy code từ backup chưa được kiểm tra |
| Khôi phục | Dữ liệu/schema/config/dependencies có thể truy xuất | DB đúng nhưng files/queue/approvals sai thời điểm |
| Reconcile | Identity/entitlements/deletion/key rotation và external side effects | Hồi sinh admin user, secret cũ, giao dịch trùng |
| Acceptance test | PEP, tenant boundary, business invariants, performance | Ứng dụng lên được nhưng lộ dữ liệu B cho A |
| Promotion | Approval tách, traffic routing có rollback | Đưa test clone ra internet hoặc chạy hai worker cùng lúc |
| Hậu kiểm | Audit, thu hồi grant, xử lý temp copies và root cause | Backup bị copy tạm vào vùng không có retention |

### Restore không được đồng nghĩa release

Hệ thống có thể cần phục hồi dữ liệu vào **một vùng cách ly để điều tra**, nhưng chưa được phục vụ khách hàng. Một restore job hoàn tất không chứng minh đã thông qua:

- **Malware/config integrity review** đối với ảnh hưởng compromise.
- **Identity/tenant policy reconciliation** sau khi phục hồi state cũ.
- **Data deletion/retention remediation** đối với các record đã hết hiệu lực.
- **Financial/provider state reconciliation** trước khi bật payment jobs.
- **Network/egress and exposure review** để tránh lộ service mới.
- **Sensitive data ACL tests** với tenant A/B và principal không có quyền.

Chỉ người có quyền được duyệt mới được **promote**, không để backup restore account có thể trực tiếp mở public ingress rồi gắn production DNS.

## 17. Restore drills: cách chứng minh backup thực sự sử dụng được

Một hệ thống backup có thể chạy hằng ngày trong nhiều tháng mà chưa từng restore. Khi xảy ra sự cố, team có thể phát hiện thiếu DB version, backup key, quyền cloud, logs, runbook hoặc khả năng liên lạc với vendor.

### Mức thử nghiệm

| Mức | Thử gì | Điều chưa được chứng minh |
| --- | --- | --- |
| Static policy review | IAM, topology, backup schedule, key dependency | Object thực tế restore được |
| Metadata/manifest validation | Backup, chain, checksum, retention | Application hoạt động khi restore |
| File/object restore test | Truy xuất artifact bằng role khôi phục | DB/ứng dụng và tenant security |
| Database PITR exercise | Khôi phục DB tới checkpoint có kiểm chứng | Tính nhất quán external provider và app |
| Application restore rehearsal | API, DB, object store, queue, config, PEP chạy trong vùng isolate | Sự cố thật có cùng thời gian/thành phần |
| Full DR scenario | Chuyển vận hành theo kịch bản disaster | Mọi loại compromise, nhiều region và hậu quả phức tạp |

Không cần mỗi tuần làm full DR cho mọi asset; chọn **cadence và độ sâu** theo criticality, thay đổi kiến trúc, mục tiêu RPO/RTO và kết quả rủi ro. Nhưng mọi hệ nhạy cảm cần **ít nhất một đường restore được thử đúng nghĩa**, không thay bằng đánh dấu job success.

### Bộ kiểm tra một cuộc diễn tập

1. Chọn **recovery point theo quy tắc**, không chỉ bản mới nhất.
2. Kiểm tra **checksum/signature, manifests, log chain và key references**.
3. Thử bằng **restore principal thực**, không dùng một developer superuser ngoài quy trình.
4. Khởi tạo **vùng restore cô lập** với network và IAM như runbook.
5. Ghi **thời gian khôi phục thực tế** từ khi bắt đầu đến lúc ứng dụng đáp ứng acceptance criteria.
6. Đối chiếu **RPO mất dữ liệu**, checkpoint, transactions, audit/event ID và những side effects không thể rollback.
7. Thử **đăng nhập/authorization** theo role, tenant, PII projection và quyền dữ liệu đã bị xóa.
8. Kiểm tra **application health**, DB constraints, indexes, background jobs, search consistency.
9. Đảm bảo **không gửi email, thanh toán, webhook thật** ngoài mong muốn trong môi trường diễn tập.
10. Xử lý **temp copies, logs, snapshots, KMS grants và credentials** sau khi kết thúc.
11. Đưa **thất bại và khoảng trống** vào ADR/runbook, có owner và deadline xử lý.

### Tiêu chí thành công phải rõ

Không nên ghi “Restore PASS” nếu chỉ thấy UI đăng nhập hoạt động nhưng order data không đầy đủ, database bị lệch schema, policy fail-open hoặc vendor vẫn nhận lệnh thanh toán từ test. Thành công cần liên hệ **business actions, security controls, data integrity và thời gian khôi phục** đã thống nhất.

### Báo cáo diễn tập ví dụ

~~~yaml
restore_drill:
  drill_id: dr-20261203-01
  asset_ref: orders-primary
  recovery_point_ref: orders-20261203-0200
  isolated_target: recovery-lab-A
  started_at: "2026-12-03T09:00:00Z"
  measured_recovery_point_lag: "17m"
  measured_recovery_duration: "1h25m"
  checks:
    encrypted_restore: pass
    db_integrity: pass
    tenant_access: pass
    stale_identity_reconciliation: pass
    external_payment_reconciliation: pending
    outbound_calls_blocked: pass
  final_result: not_approved_for_production_promotion
  owner: platform-recovery-team
~~~

**Các con số và kết quả là giả định**. Với kiểm tra payment còn pending, báo cáo **không được ghi overall PASS** nếu transaction consistency là điều kiện release. Không có kịch bản diễn tập nào chứng minh toàn bộ failure modes đã được bao phủ.

## 18. Incident response: ransomware, mất key và nghi rò rỉ snapshot

Khi sự cố đang diễn ra, mục tiêu là **bảo vệ recovery options**, hạn chế lan rộng, giữ chứng cứ và xác định trạng thái an toàn có thể phục hồi. Không nên vội restore backup vào chính môi trường còn bị kiểm soát trái phép.

### Kịch bản A — Dữ liệu bị mã hóa hoặc xóa trái phép

1. Kích hoạt **incident response** và xác định vùng ảnh hưởng; hạn chế principal/đường kết nối đang gây hại.
2. Giữ an toàn **vault, copy độc lập, khóa KMS và audit** theo quyền của incident responders.
3. Kiểm tra bản sao **immutable/offline** còn sử dụng được, không làm thay đổi retention do hoảng loạn.
4. Chọn các recovery points có khả năng sạch theo timeline từ logs/evidence; ghi rủi ro khi timeline chưa chắc.
5. Restore vào **isolated recovery environment**, không cho traffic public hoặc payment jobs hoạt động.
6. Kiểm tra malware/config drift, secret compromise, identity grants và business integrity.
7. Reconcile dữ liệu ngoài DB, chọn phương án rollback/roll-forward phù hợp RPO và nghĩa vụ kinh doanh.
8. Cấp quyền production/promotion theo workflow được phê duyệt, giám sát sát sao sau phục hồi.

### Kịch bản B — KMS key không còn dùng được

Hệ thống vẫn có snapshot file nhưng giải mã thất bại:

- Xác minh **key ID/version, grant, trạng thái key, region/account, TTL và replication** thay vì mặc định dữ liệu hỏng.
- Kiểm tra kế hoạch **key recovery/cross-account access** đã được phê duyệt; không chia sẻ raw key qua ticket/chat.
- Nếu khóa đã bị phá hủy và không còn khả năng lấy lại theo thiết kế, ghi nhận **mất khả năng phục hồi**; chuyển sang nguồn backup/key độc lập khác nếu có, không tuyên bố thành công.
- Sau khi xử lý, đánh giá cách control plane cho phép disable/destroy key khi vẫn còn backup phụ thuộc.

### Kịch bản C — Nghi snapshot bị share ra ngoài

- Thu thập các sự kiện **list/copy/share/export/restore/KMS decrypt** trong phạm vi log còn sẵn.
- Kiểm tra **destination và principal** đã truy cập; không chỉ vô hiệu link rồi mặc định chưa ai đọc.
- Hạn chế đường chia sẻ và quyền decrypt theo quy trình, bảo vệ khả năng khôi phục.
- Phân loại dữ liệu trong snapshot: tenant, PII, financial, secrets; đánh giá phạm vi ảnh hưởng.
- Thực hiện notification/escalation theo **quy trình tổ chức và nghĩa vụ áp dụng**, không tự đưa ra kết luận pháp lý từ một log thiếu.
- Review control IAM, network, audit/retention và trạng thái backup copies đã phát tán.

### Không làm mất bằng chứng khi phục hồi

Một hệ thống có thể cần **preserve compromised image/backup** cho điều tra, đồng thời dùng **bản clean** để phục hồi. Quyền xem chứng cứ và retention forensics nên tách với quyền phục vụ dữ liệu; không đưa mọi forensic copy vào chung data lake công khai cho developer.

## 19. Cloud-native, Kubernetes, SaaS và các loại bản sao phụ

Ngày nay “backup ứng dụng” có thể gồm nhiều control planes và nơi lưu:

| Hệ thống | Những gì cần xét | Lỗi phổ biến |
| --- | --- | --- |
| Kubernetes workloads | Persistent Volumes, databases, manifests, secrets refs, CRDs, namespaces, admission/IAM | Chỉ backup YAML/deployment, bỏ mất PV data |
| Managed database | Native snapshots, PITR logs, replicas, parameter groups, users/grants | Dựa vào auto backup mặc định mà không thử restore |
| Object storage | Versions, lifecycle, replication, multipart uploads, ACL/policies | Xóa live object nhưng version cũ còn đọc được |
| Container registry/artifact | Images, signatures/provenance, release manifests | Restore data nhưng image mới không còn hoặc đã bị thay |
| Git/CI/CD | IaC, pipelines, runner identity, secrets references | CI có quyền xóa/đọc backup vault và disable alarms |
| SaaS application | Vendor backup/export APIs, tenant backup capabilities, retention và account ownership | Tưởng SSO/admin portal có chức năng backup đầy đủ |
| Identity provider | Accounts, groups, policies, MFA bindings, signing keys, recovery workflow | Restore state cũ làm re-enable account hoặc trust key đã revoke |
| Observability | Audit events, traces, logs cần điều tra recovery | Backup không bao gồm evidence hoặc log bị mất cùng source |

### Kubernetes: backup resource khác backup dữ liệu

**Kubernetes manifest** mô tả Desired State, nhưng **PersistentVolume** có dữ liệu riêng; một snapshot PV có thể không application-consistent nếu database đang ghi. Ngoài ra cần:

- Workload identity, service account, RBAC và admission policies hiện hành.
- KMS/secret provider references và cách tái cấp credentials mới.
- Operator/custom resource versions và schema tương thích.
- Backup agent permissions đối với namespaces, PV snapshots và cloud storage.
- Network policies chặn traffic sai trong recovery namespace.

Một restore cluster mới phải thử **secret handling, access policy, namespace isolation và data consistency**, không chỉ nhìn Pods ở trạng thái Running.

### SaaS: provider không tự giải quyết trách nhiệm dữ liệu

Nếu SaaS quản lý ứng dụng và tự backup, người dùng vẫn cần biết **khả năng export/restore, dữ liệu tenant nào được bao phủ, retention, SLA, quyền quản trị account, hợp đồng/xác nhận xóa, snapshot accessibility và security logs**. Không khẳng định vendor có khả năng selective restore hoặc immutable backup khi chưa có bằng chứng.

### Một bản sao tại client hoặc bên thứ ba vẫn là copy

Backup từ ứng dụng có thể bị tải xuống laptop, bucket báo cáo, ticket hoặc máy support. Đây là **secondary backup/exports** cần owner, ACL, encryption, retention và quy trình xóa; không coi các bản tải đó nằm ngoài threat model chỉ vì chúng không phải managed backup service.

## 20. Fail secure cho backup và restore

Hệ thống phục hồi có thể gặp lỗi khi cần nhất. Nhưng một lỗi dependency không được tự biến thành **bypass quyền đọc/ghi/xóa backup**.

| Lỗi | Anti-pattern | Hành vi an toàn |
| --- | --- | --- |
| Backup KMS timeout | Ghi bản plaintext không mã hóa | Dừng hoặc retry bounded; không hạ bảo vệ |
| Backup vault không sẵn sàng | Chuyển sang bucket public/default | Dùng destination dự phòng **đã phê duyệt**, hoặc báo thất bại |
| Snapshot permission denied | Tự assume global admin | Không tăng quyền; xử lý grant qua workflow |
| Manifest/checksum không khớp | Restore bất chấp lỗi | Cách ly, điều tra, chọn recovery point khác |
| PITR log segment thiếu | Bỏ qua và tuyên bố phục hồi tới mốc mong muốn | Báo không thể đạt target point, đánh giá lựa chọn khác |
| Restore target không rõ | Tạo DB ở default network | Không restore dữ liệu bảo vệ trước khi xác minh đích |
| Backup retention lock chặn delete | Tắt toàn bộ lock hoặc phá key | Escalate policy; giữ nghĩa vụ retention |
| Operator/approver unavailable | Tự mở all-access | Quy trình incident/break-glass được phê duyệt, JIT/audit |
| Identity data từ bản cũ | Dùng role/session cũ ngay | Reconcile revocation/grants trước phục vụ |
| Backup copy bị nghi nhiễm | Đưa thẳng vào production | Restore cách ly và kiểm tra |
| Partial restore không đủ object | Chạy ứng dụng như đã đầy đủ | Giữ trạng thái degraded/quarantine có kiểm soát |
| Audit service lỗi | Bỏ audit bắt buộc để cho restore production | Chọn cơ chế audit bền phù hợp hoặc dừng thao tác bắt buộc |

**Fail secure không đồng nghĩa cứ có lỗi là xóa dữ liệu hoặc chặn mọi chức năng vô thời hạn.** Có thể phục vụ **chức năng không nhạy cảm** trong trạng thái suy giảm và kích hoạt recovery path riêng, nhưng không được giảm IAM/encryption/approval của bản sao bảo vệ mà không có quyết định được kiểm soát.

## 21. Kiểm thử bảo mật backup và snapshot

**Kiểm thử trong môi trường được ủy quyền**, dùng dữ liệu giả, account/roles test và recovery points có thể xóa hoặc khôi phục an toàn. Những thao tác như xóa bản sao, khóa KMS, sửa retention, diễn tập outage hoặc phát hiện ransomware phải chạy theo **runbook đã duyệt**; không thực hiện thao tác phá hủy trên production ngoài quy trình ứng phó thực.

### Ma trận kiểm thử B01–B60

| Mã | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| B01 | Backup scheduler tạo recovery point cho asset được giao | Đúng nguồn, manifest, encrypted destination và audit |
| B02 | Scheduler thiếu quyền backup một asset mới | Báo asset uncovered, không tạo giả trạng thái success |
| B03 | Production runtime thử list/read mọi backup trong vault | Không có quyền ngoài nhiệm vụ |
| B04 | Production runtime thử xóa recovery point | Deny hoặc retention lock cưỡng chế theo thiết kế |
| B05 | Production runtime thử sửa retention policy | Không có quyền thay hoặc bypass |
| B06 | CI runner thử đổi backup destination | Chỉ approved pipeline/principal được phép |
| B07 | Operator tạo snapshot nhưng thử share ra account chưa duyệt | Share/export bị chặn, có audit |
| B08 | Backup observer thử download plaintext DB | Metadata role không có quyền dữ liệu |
| B09 | Backup writer thử thực hiện restore/decrypt | Role ghi không tự có quyền restore/đọc |
| B10 | Restore executor chưa có approval thử chạy restore | Không tạo bản sao dữ liệu vào target |
| B11 | Approved restore chỉ cho asset A, executor chọn asset B | Policy ràng buộc đúng recovery point và resource |
| B12 | Approved restore chỉ cho test account, executor chọn public/prod target | Deny target ngoài scope |
| B13 | Restore JIT grant hết hạn | Không còn quyền read/decrypt/restore |
| B14 | Operator tự approve lệnh restore của mình trái SoD | Governance chặn hoặc áp kiểm soát bù đã duyệt |
| B15 | Backup vault trong cùng account bị chiếm quyền production giả lập | Backup copy độc lập vẫn không bị quyền nguồn phá hủy |
| B16 | DR account dùng cross-account role sai trust policy | Deny assume/copy/delete ngoài phạm vi |
| B17 | Copy từ region A sang B mất network giữa chừng | Không báo bản sao hoàn chỉnh nếu manifest/data thiếu |
| B18 | Region nguồn không khả dụng khi restore ở DR | Có đường key/backup/runbook độc lập theo mục tiêu |
| B19 | Object có versioning nhưng admin test thử xóa version cũ | Phát hiện giới hạn versioning, lock theo yêu cầu |
| B20 | Retention lock ở đúng mode và tuổi giữ đã chọn | Thao tác delete/bypass bị chặn với principal cần test |
| B21 | Legal hold được áp, actor thường thử gỡ | Chỉ đúng authority mới đổi hold |
| B22 | Retention hết hạn, lifecycle cleanup hợp lệ | Xóa theo policy và ghi audit mà không phá dependency chain |
| B23 | Full backup có checksum sai | Quarantine và không restore như bản hợp lệ |
| B24 | Manifest bị sửa nhưng payload giữ nguyên | Phát hiện manifest tampering nếu integrity design yêu cầu |
| B25 | Một incremental object bị thiếu trong chain | Recovery point phụ thuộc bị đánh dấu không khôi phục được |
| B26 | Thiếu WAL/log segment cho mốc PITR | Không tuyên bố đạt recovery time đã yêu cầu |
| B27 | Log sequence/timeline sai sau DB failover | Restore chọn đúng chain/version |
| B28 | Snapshot lúc DB đang ghi bị crash-consistent | Thử DB recovery và invariant theo scope, không assume app-consistent |
| B29 | DB backup và object store lệch thời điểm | Reconciliation tìm orphan/missing references |
| B30 | Restore payment DB cũ khi provider đã hoàn tiền | Không gửi refund trùng; reconciliation và idempotency |
| B31 | Backup encrypted nhưng restore KMS grant bị thiếu | Không xuất plaintext/fallback; lỗi được báo chính xác |
| B32 | Backup encryption key đổi phiên bản | Recovery points cũ vẫn giải mã theo retention design |
| B33 | KMS key bị disable giả lập trong test | Monitoring/guard phát hiện, không giả báo restore ready |
| B34 | Workload có KMS Sign grant thử Decrypt backup | Action/key IAM policy từ chối |
| B35 | Key admin có quyền quản lý key nhưng thử lấy plaintext | SoD hoặc compensating control giới hạn |
| B36 | Backup job báo HTTP success nhưng chưa có object | Monitoring kiểm tra manifest/asset coverage, không báo healthy |
| B37 | Backup schedule bị tắt trong một cửa sổ | Alert theo RPO mục tiêu, không âm thầm bỏ qua |
| B38 | WAL archive lag vượt mức mục tiêu | Effective RPO alert rõ cho asset |
| B39 | Có volume/schema mới ngoài backup policy | Discovery/coverage phát hiện và phân công owner |
| B40 | Snapshot đã sạch nhưng kiểm tra phát hiện script/config nguy hiểm | Vùng cách ly, review trước production promotion |
| B41 | Restore snapshot trước khi user admin bị disable | Reconciliation không hồi sinh admin/session/credential cũ |
| B42 | Restore snapshot chứa customer record đã xóa | Deletion ledger/retention guard xử lý trước phục vụ |
| B43 | Old CDC upsert chạy sau restore rồi ghi lại deleted record | Version/tombstone ngăn hồi sinh dữ liệu trái policy |
| B44 | User tenant A thử restore snapshot chứa nhiều tenant | Không có đường đọc dữ liệu tenant B |
| B45 | Backup production restore sang staging thiếu IAM | Target policy chặn hoặc apply security baseline đúng |
| B46 | Recovery test có outbound email/payment enabled | Sandbox egress policy chặn side effect ngoài ý muốn |
| B47 | Backup operator tải file tạm về laptop | Workflow/data egress policy và audit chặn hoặc kiểm soát |
| B48 | Logs/trace của backup job chứa DB credentials/raw data | Structured logs/redaction và sink ACL ngăn rò |
| B49 | Cloud auditor thử sửa/xóa backup evidence | Không có quyền mutate audit |
| B50 | Incident responder thử dùng break-glass role ngoài scope/TTL | JIT/approval/expiry/audit được cưỡng chế |
| B51 | Recovery drill restore DB bằng role đúng | DB, schema, account, tenant guards hoạt động đúng |
| B52 | Recovery drill chọn điểm thời gian không tồn tại trong chain | Không trả kết quả giả, nêu điểm hợp lệ thực |
| B53 | Cold storage có retrieval delay | RTO đo thực tế và ghi lệch mục tiêu nếu có |
| B54 | DR restore thiếu một dependency như config/secret reference | Không báo ready cho production |
| B55 | Backup key và account production cùng outage | DR design có lựa chọn đã test hoặc báo không đạt |
| B56 | Backup vendor chỉ trả acknowledgment, chưa xác nhận copy | Trạng thái pending và reconciliation, không Completed |
| B57 | Data subject yêu cầu xóa, immutable backup còn trong hạn | Trạng thái/giải thích phản ánh đúng retention và restore guard |
| B58 | Recovery point chứa nhiều tenant, chỉ cần phục hồi dữ liệu A | Extraction qua vùng isolate và PEP, không expose full snapshot |
| B59 | Ransomware mô phỏng làm lỗi source nhưng giữ vault độc lập | Điểm sạch có thể restore, quyền source không xóa vault |
| B60 | Backup/restore hợp lệ với quyền tối thiểu sau thay đổi policy | Luồng Permit thành công, không chỉ Deny tất cả |

### Cách chứng minh kết quả

**Một câu lệnh bị Deny chưa chắc đủ nếu side effect đã xảy ra trước bước kiểm tra.** Với ca negative, xác nhận:

- **Backup storage:** có object/copy/delete marker/version nào bị tạo, xóa hoặc đổi retention?
- **IAM/KMS:** principal nào dùng key, tạo grant hoặc assume role; scope thực tế là gì?
- **Restore target:** có database/volume mới nào được tạo ra với network/ACL không phù hợp?
- **Job/queue:** có restore/backup job nào được enqueue trước khi bị từ chối?
- **Audit/alerts:** sự kiện nhạy cảm được ghi vào nơi không thể bị cùng actor xóa dễ dàng?
- **Application:** nếu restore thành công, người dùng A/B có thể đọc gì, PEP còn hoạt động không?
- **Business external effects:** email, payment, webhook, event replays có bị phát ngoài ý muốn không?

Một API trả **403** nhưng đã tạo snapshot chứa toàn bộ tenant trong account không được phê duyệt **không đạt**. Ngược lại, hệ thống chặn mọi restore có thể qua nhiều ca âm nhưng **không đáp ứng yêu cầu phục hồi**; phải có positive tests B01, B51 và B60.

### Thiết kế failure injection có kiểm soát

~~~text
Arrange:
  - Dữ liệu thử A/B, DB đang ghi, backup inventory và KMS test key.
  - Identity BackupWriter không có delete/restore grants.
  - Identity RestoreExecutor chỉ có grant JIT cho recovery point R.

Act:
  1. Tạo full backup R với manifest và log chain.
  2. Ngắt thử kết nối WAL uploader / giả lập thiếu segment ở test.
  3. Chặn một KMS decrypt grant hoặc thử sai destination account.
  4. Thử restore bằng scope được phép và scope không được phép.

Assert:
  - Điều kiện thiếu => không promotion hoặc exposure.
  - Kết quả backup/restore phản ánh đúng failure.
  - Recovery từ bản hợp lệ => application data và PEP đạt test.
  - Không raw secret/PII trong log.
~~~

**Không tái hiện ransomware bằng cách phát malware thật**. Dùng dữ liệu giả, quyền thử nghiệm, các bản copy không sản xuất, thay đổi có thể rollback hoặc mô phỏng corruption/unauthorized operations; thực hiện dưới runbook và không tác động hệ thống đang phục vụ khách hàng.

## 22. Bài tập thực hành: thiết kế backup an toàn cho SaaS đa tenant

### Bối cảnh

Một nền tảng có Orders Database, Billing, Object Storage, Search Index, Analytics, Kubernetes workers, IdP và Payment Provider. Hệ thống gồm ba tenant A/B/C với dữ liệu khách hàng, hóa đơn và giao dịch. Hiện trạng:

1. Snapshot database mỗi đêm ở **cùng account/region** với production; mọi CloudAdmin có thể xóa chúng.
2. Replica đồng bộ được đội vận hành gọi là “backup thứ hai” nhưng không giữ lịch sử riêng.
3. Bản copy cross-region chưa có **KMS decrypt grant** để restore.
4. Incremental backups phụ thuộc log archive; logs mới bị ngừng chuyển 14 giờ nhưng dashboard vẫn xanh.
5. Backup job chạy với role có quyền **read mọi table, delete snapshots và thay vault retention**.
6. CI runner có thể đổi backup destination sang bucket bất kỳ bằng config.
7. Chưa rõ snapshot có **application consistency** với hóa đơn nằm trong object storage.
8. Restore script tự tạo database trong default network và dùng credential admin cũ lưu ở config backup.
9. Operator khôi phục từ snapshot cũ rồi bật Refund Worker khi chưa reconciliation với Payment Provider.
10. Một user admin đã bị vô hiệu sau snapshot; bản phục hồi chứa lại role và session của người đó.
11. Tenant A được yêu cầu xóa dữ liệu liên hệ; snapshot WORM vẫn còn trong retention đã duyệt.
12. Không có restore rehearsal; nhóm bảo rằng “backup success hàng đêm là đủ”.
13. Logs backup chứa tên bucket, key IDs và đôi khi raw DB connection string với mật khẩu.
14. Một nhân viên Support có thể dùng API export snapshot để chuyển bản database nhiều tenant vào staging.

**Yêu cầu nghiệp vụ giả định:** phục hồi dữ liệu Orders/Billing trong khoảng mất dữ liệu và gián đoạn do data owner định nghĩa; không cho user A, Support hoặc runtime thường đọc/khôi phục dữ liệu tenant B; bảo vệ backup chống bị phá từ production; duy trì audit và tính hợp lệ của giao dịch.

### Phần A — Lập recovery inventory và DFD

Vẽ các hệ:

~~~text
User -> Orders/Billing APIs -> Orders DB <-> Payment Provider
                              |-> Base snapshot -> Backup Vault
                              |-> WAL logs ------> Log Archive
                              |-> Replica
Object Storage -> Document Backup -> Separate Vault
Kubernetes / IaC -> Config/Artifact Backup
Backup Vault -> Cross-account/Region Copy
Backup Vault + Logs + KMS -> Isolated Restore Environment
Identity / Deletion Authority -> Post-restore Reconciliation
Backup/Restore Operators -> Control Plane / Audit
~~~

Đánh dấu từng **trust boundary** và **failure domain**. Với mỗi data flow, ghi principal, key/grants, classification, owner, retention, RPO/RTO contribution và dependency để khôi phục.

### Phần B — Phân quyền backup và restore

Thiết kế ít nhất năm roles:

| Role | Cho phép | Không cho phép |
| --- | --- | --- |
| BackupWriter | Tạo backup tới vault/scope được chỉ định | Tự xóa/vượt retention hoặc restore plaintext |
| BackupObserver | Xem lịch và health metadata | Tải database, thay KMS grants |
| VaultCustodian | Quản lý policy dưới change control | Tự phê duyệt khôi phục cho mục đích riêng |
| RestoreExecutor | Restore đúng asset/point/target theo JIT | Chọn public target hoặc grant quyền data tùy ý |
| RecoveryApprover | Duyệt incident/asset/target theo policy | Tự bỏ qua audit hoặc retention lock |
| KeyAdmin | Quản lý key lifecycle/grants đúng scope | Đọc toàn bộ bản backup plaintext mặc định |

Nêu cách kiểm thử **effective permissions**, kể cả khả năng assume role, sửa CI config, KMS key policy hoặc restore target network.

### Phần C — Chọn kiến trúc bản sao

So sánh:

- **A:** giữ snapshot/replica cùng account, chỉ bật encryption.
- **B:** primary backup với manifest/PITR và immutable copy ở account/region tách biệt; quyền backup-write và restore-read tách; audit độc lập.
- **C:** như B, bổ sung bản offline hoặc air-gapped phù hợp với RPO/RTO và threat model.

Giải thích vì sao A **không đủ** với account compromise/ransomware; B có thể là baseline phù hợp trong nhiều hệ thống nhưng vẫn có **organization/root/KMS/common policy dependencies**; C giảm một số rủi ro nhưng thêm logistics, độ trễ và vận hành.

### Phần D — Khôi phục giao dịch và quyền truy cập

Giả sử snapshot tại T1, một refund thành công ở provider tại T2, user admin bị vô hiệu tại T3 và khách hàng yêu cầu xóa thông tin liên hệ tại T4. Khi xảy ra sự cố tại T5, team muốn restore về T1:

1. Tài sản nào có thể **hồi sinh trạng thái cũ**?
2. Phải đối chiếu Payment Provider/idempotency trước khi bật worker ra sao?
3. Phải áp lại identity revocation và KMS/key rotations như thế nào?
4. Customer deletion và retention/hold được reconcile trước promotion ra sao?
5. Có nên phục hồi vào public staging mặc định không? Vì sao?
6. Bằng chứng nào chứng minh tenant A không được đọc snapshot của B?

### Phần E — Kế hoạch kiểm thử

Chọn ít nhất **18 ca B01–B60**; bắt buộc có:

- Production role thử xóa vault copy độc lập.
- Retention lock và quyền bypass.
- Một đường KMS decrypt sai quyền.
- PITR thiếu log segment.
- Snapshot crash-consistent đối với database đang ghi.
- Restore DB/object storage lệch mốc.
- Payment double-refund sau restore.
- Stale admin session và deletion ledger.
- Target network không an toàn.
- Backup job success nhưng không có đủ artifact.
- DR region outage hoặc khóa không sẵn sàng.
- Ít nhất hai restore Permit hợp lệ, trong đó một lần có app/tenant PEP test.

Mỗi ca cần ghi **action, principal, tài sản, expected result, time, actual side effect, log evidence, owner và risk remaining**. Không ghi PASS khi chưa kiểm tra qua restore thật hoặc bằng chứng tương ứng.

### Phần F — Lập runbook và kế hoạch xử lý failure

Đề xuất:

1. Cách trigger khôi phục và xin approval.
2. Cách chọn recovery point có thể sạch và đủ dependency.
3. Cách verify integrity/key/chain và restore vào vùng cô lập.
4. Cách chặn outbound financial/email/webhook effects.
5. Cách reconcile identities, deletion, tenant mappings và transaction state.
6. Cách thực hiện acceptance gates, promote, rollback và cleanup.
7. Ai chịu trách nhiệm liên lạc, owner, audit, metrics và hậu kiểm.

**Tiêu chí đạt:** giải pháp không chỉ có nhiều snapshot mà **chống mất quyền phục hồi, bảo vệ dữ liệu khỏi đọc trái quyền, xử lý đúng trạng thái cũ khi restore và chứng minh được thao tác phục hồi an toàn**.

## 23. Mẫu Architecture Decision Record (ADR)

~~~text
ADR-SEC-DATA-PROTECTION-009
Tên: Backup/snapshot bảo mật, có thể khôi phục và có bằng chứng

Bối cảnh:
  SaaS đa tenant dùng Orders/Billing DB, object storage, K8s,
  search, IdP, external payment và các hệ thống vận hành.
  Snapshot hiện tại có thể nằm cùng account/IAM với production.
  Role operator/backup quá rộng, WAL và KMS chưa được thử DR.

Mục tiêu:
  Bảo vệ tính bí mật, toàn vẹn và khả dụng của recovery copies.
  Đạt RPO/RTO theo mức nghiệp vụ được phê duyệt.
  Không có đường đọc/xóa/restore ngoài authority;
  backup copy có failure-domain separation phù hợp.
  Restore phải vượt qua security/data/business acceptance gates.

Tài sản:
  Primary DB, tenant PII, payment/order states, object files,
  WAL/log archive, snapshots, manifests, IAM/KMS,
  application config, audit và deletion state.

Threat model:
  Production credential compromise, ransomware, insider export,
  snapshot sharing, key destruction, retention bypass,
  backup pipeline tampering, region outage, stale identity,
  incorrect restore target và cross-tenant exposure.

Trust boundaries:
  App->DB; Source->Backup Runner; Runner->Vault;
  Vault->Independent DR; Vault->Restore; Restore->Production;
  Backup/Restore Principal->KMS; CI/Admin->Control Plane;
  Deletion Authority->Restored Data; System->External Provider.

Thiết kế invariant:
  1. Backup writer không tự có delete/share/decrypt/restore.
  2. Một production principal không thể phá tất cả copies.
  3. Recovery point có manifest/chain/key và test restore.
  4. Không hạ encryption/IAM/retention khi dependency lỗi.
  5. Restore chỉ vào target cô lập, JIT/approval/audit.
  6. Không promotion khi thiếu identity/data/payment reconciliation.
  7. Retention và quyền xóa phản ánh chính sách được duyệt.
  8. Các quyền/sự kiện stale không được hồi sinh ngoài policy.

Phương án:
  A. Snapshot và replica cùng account, encryption-at-rest.
  B. Policy-driven snapshots/PITR với manifests và chain;
     immutable copy ở DR domain độc lập;
     separate IAM/KMS grants, audit và restore drill.
  C. Như B, thêm offline/air-gapped copy theo threat model.

Quyết định minh họa:
  Chọn B làm baseline, C cho vùng rủi ro cao nếu cần.
  RPO/RTO và consistency được xác định cho từng asset.
  Backup policy và KMS key lifecycle có owner riêng.
  Không dùng wildcard/admin credentials trong regular jobs.
  Restore phải có authorization và isolated target.
  PITR, object store và external financial state cần reconcile.
  Release gate kiểm tra tenant policy, identity revocation,
  data deletion state, network exposure và data integrity.

Thực thi:
  - Asset inventory và backup dependency graph.
  - Backup writer, vault custodian, recovery approver,
    restore executor và key-admin grants có scope rõ.
  - Versioned manifest, checksum/provenance và protected audit.
  - DR copy khác failure domain; retention lock được xác minh.
  - Restore drills có mục tiêu và evidence đo được.
  - Lifecycle/retention, legal hold và restore-time deletion guard.

Tradeoff:
  Chi phí storage/transfer/retention, thêm IAM/KMS vận hành,
  approval và drills; cross-region có latency và key complexity.
  Air gap có thể tăng RPO/RTO; strict WORM làm việc xóa khó hơn.
  Backup consistency nhiều thành phần cần workflow/reconciliation.

Rủi ro tồn dư:
  Root/organization control plane bị chiếm;
  immutable backup chứa dữ liệu đã sai từ nguồn;
  vendor hoặc client có bản copy ngoài hệ thống;
  khả năng thu hồi phiên bản key/backup hữu hạn;
  sự khác biệt semantic của provider và path chưa kiểm kê.

Bằng chứng:
  Inventory, DFD, IAM/KMS effective grants,
  restore approval and access logs, retention lock tests,
  PITR chain verification, recovery drill reports,
  tests B01-B60 và security/business acceptance outcomes.

Điều kiện phát hành:
  Luồng backup hợp lệ chạy, khả năng restore được chứng minh.
  Không có khả năng xóa hoặc đọc mọi recovery copy qua
  production/runtime principal trong phạm vi test.
  Recovery time/point đáp ứng mục tiêu hoặc gap có owner.
  Các đường chưa kiểm chứng có risk owner và mitigation.

Owners:
  Business/Data Owners, Backup/DBA, Security/IAM,
  Platform/SRE, Application, Finance và Incident Response.
~~~

**ADR chỉ minh họa cấu trúc quyết định.** Khi triển khai thực tế phải xác minh tính năng immutability, retention, KMS cross-account, PITR, mức phân quyền và giới hạn của nhà cung cấp cụ thể. Một lựa chọn B không tự đồng nghĩa đạt compliance hoặc khả năng chống mọi biến thể ransomware.

## 24. Checklist thiết kế bảo vệ backup và snapshot

### Phạm vi dữ liệu và kiến trúc

- [ ] Đã kiểm kê mọi **database, volume, object store, application state, identity state, policy, logs và transaction dependencies** cần bảo vệ.
- [ ] Mỗi backup/snapshot có **data owner, classification, tenant scope, mục đích, retention và recovery objectives**.
- [ ] Đã phân biệt **replica, snapshot, base/incremental backup, WAL/PITR, object versioning, cold archive và offline copy**.
- [ ] Recovery point được ánh xạ tới những artifact/log/key/format cần thiết.
- [ ] RPO/RTO và business integrity criteria được đồng ý theo từng tài sản, không lấy retention thay RPO.
- [ ] Backup scope không âm thầm mở rộng khi thêm table, volume, schema hoặc tenant.
- [ ] Backup multi-tenant được xem như tài sản chứa dữ liệu của nhiều chủ thể, không cấp quyền đọc cho một tenant bất kỳ.

### IAM, trust boundary và đặc quyền

- [ ] Backup writer không có quyền delete/restore/decrypt ngoài nhu cầu.
- [ ] Restore executor phải được phê duyệt theo **asset, recovery point, target, purpose và TTL**.
- [ ] Operator, CI, KMS admin và tenant admin không tự có quyền copy/share backup ra nơi không duyệt.
- [ ] Đã kiểm tra quyền gián tiếp **AssumeRole, IAM grants, KMS policy edit, CI config, storage lifecycle edit**.
- [ ] Có separation of duties hoặc compensating controls cho restore, delete, retention bypass và key destruction.
- [ ] Production/runtime compromise không đủ để xóa toàn bộ recovery copies theo threat model.
- [ ] DR vault nằm ở failure domain phù hợp; không chỉ khác region nhưng cùng admin có quyền destroy all.
- [ ] Backup/control-plane audit và cảnh báo không thể dễ dàng bị cùng actor tắt/xóa.
- [ ] Access review và break-glass có owner, TTL, strong authentication và audit.

### Encryption, integrity và availability

- [ ] Backup truyền/lưu có encryption phù hợp với threat model và storage.
- [ ] KMS key, grants, key versions và vùng sử dụng được ghi trong manifest/DR plan mà không lộ key material.
- [ ] Key rotation/expiry/disable/destroy được đánh giá cùng retention; không làm bản sao còn hạn không thể đọc bất ngờ.
- [ ] Khi mất KMS/backup service, hệ thống không fallback plaintext, public storage hoặc admin credential.
- [ ] Chế độ immutability/lock/retention được chứng minh với quyền test thực, không chỉ qua tên tính năng.
- [ ] Restore integrity kiểm tra manifest, checksum/provenance, chain/log continuity và data consistency.
- [ ] Có recovery points đủ lịch sử để chọn mốc trước corruption/compromise theo rủi ro đã định.
- [ ] Có đủ dependency/tool/config/artifact để dựng ứng dụng, không chỉ có bytes DB.
- [ ] Backup monitoring kiểm tra asset coverage, effective RPO, immutable copy health và restore verification age.

### Restore và vòng đời dữ liệu

- [ ] Restore target mặc định cô lập, không public ingress/egress hoặc payment/email jobs chưa được duyệt.
- [ ] Tài khoản/credential trong snapshot cũ không tự được kích hoạt lại.
- [ ] Deletion/retention rules hiện hành được áp trước promotion, không dùng ledger cũ không kiểm chứng.
- [ ] DB, object files, queues, event logs và external provider transactions được reconcile trước chạy tiếp.
- [ ] Side effects nhạy cảm như payment/refund có idempotency/reconciliation.
- [ ] Tenant A không đọc full snapshot B/C qua restore/extraction.
- [ ] File tạm, staging restore, logs, job artifacts và JIT grants được cleanup theo chính sách sau diễn tập.
- [ ] Backup retention và legal hold có owner/quy trình riêng; không hứa xóa tuyệt đối khi immutable backups còn giữ theo policy.
- [ ] Các copy ra vendor, user device hoặc manual exports được kiểm kê và xử lý theo quyền/lifecycle tương ứng.

### Bằng chứng nghiệm thu

- [ ] Có test **negative** cho share/delete/decrypt/restore sai quyền và sai target.
- [ ] Có test **positive** chứng minh khôi phục tài sản hợp lệ bằng quyền tối thiểu.
- [ ] Đã thử backup chain thiếu, checksum mismatch, KMS grant lỗi và dependency outage.
- [ ] Đã thử restore nhiều mốc, gồm mốc gần giới hạn retention nếu policy yêu cầu.
- [ ] RPO/RTO thực được đo trong restore drills, không chỉ tính từ lịch chạy backup.
- [ ] Đã thử policy/tenant/access sau restore và không còn quyền stale.
- [ ] Đã kiểm tra audit, per-target status, data side effects và remediation gaps.
- [ ] ADR có tradeoff chi phí, availability, immutability vs deletion và rủi ro còn lại.

### Những câu hỏi phải có câu trả lời trước production

1. Nếu quyền **admin production** bị chiếm, những recovery points nào vẫn sống và ai giữ chìa khóa giải mã?
2. Nếu cả account và KMS của production không truy cập được, DR copy có khôi phục được không?
3. Nếu backup job báo thành công nhưng thiếu một log segment, đội có phát hiện trước sự cố không?
4. Nếu operator khôi phục database trước ngày user bị disable, ai ngăn quyền cũ hoạt động?
5. Nếu customer yêu cầu xóa, backup WORM còn hạn có được diễn giải đúng trong deletion workflow không?
6. Nếu người có quyền xem metadata thử export snapshot đầy đủ, IAM có từ chối không?
7. Nếu restore cần chuyển production traffic, ai có quyền duyệt và ai kiểm tra business/data integrity?
8. Nếu recovery point không sạch, có bản khác và phương pháp xác định mốc hợp lệ không?

## 25. Câu hỏi tự đánh giá

1. Backup khác snapshot, read replica và PITR ở những điểm nào?
2. Vì sao snapshot cùng account và credential với production có thể không chống được ransomware?
3. Backup đã encrypted và có checksum có chắc restore được không? Còn thiếu gì?
4. RPO, RTO và retention khác nhau ra sao? Hãy đưa ví dụ cụ thể.
5. Vì sao một read replica có thể truyền lệnh xóa nhầm và không thay thế historical backup?
6. Crash-consistent khác application-consistent như thế nào?
7. Làm sao phục hồi nhất quán DB và object storage nếu chúng được chụp khác thời điểm?
8. Vì sao restore DB thanh toán cũ có thể gây hoàn tiền trùng?
9. Một WAL/PITR chain thiếu segment ảnh hưởng tới những recovery points nào?
10. Role BackupWriter nên có những quyền gì và không nên có quyền gì?
11. Vì sao quyền đổi KMS key policy có thể tương đương quyền đọc backup?
12. Cách kiểm tra DR account **thực sự độc lập** với quyền production admin?
13. Versioning và immutable retention có giống nhau không?
14. Một bản backup WORM có nhất thiết là bản sạch không? Vì sao?
15. Các chế độ retention lock khác nhau có thể có bypass nào?
16. Vì sao cần ghi backup encryption key reference/version trong manifest?
17. Key rotation có làm các backup cũ tự mất hiệu lực không?
18. Khi KMS lỗi, tại sao không được lưu bản backup plaintext “tạm thời”?
19. Một operator có quyền tạo snapshot có nên được tự chia sẻ/restore/xóa snapshot không?
20. Restore thành công trong lab có chứng minh toàn bộ DR plan sẽ luôn đạt RTO không?
21. Khi chọn recovery point sau incident, tại sao không mặc định chọn bản mới nhất?
22. Vì sao phải restore vào vùng cô lập trước khi đưa lên production?
23. Một data subject đã xóa ở primary có thể hồi sinh qua snapshot cũ thế nào?
24. Deletion ledger cần nguồn authority/version và bảo vệ integrity ra sao?
25. Legal hold có tự cho phép người quản trị đọc plaintext dữ liệu bị giữ không?
26. Tại sao job HTTP 200 chưa đủ chứng minh asset coverage?
27. Các chỉ số backup quan trọng hơn số file snapshot gồm những gì?
28. Một diễn tập phục hồi phải quan sát **side effects** ngoài ứng dụng ra sao?
29. Khi kiểm thử negative nhận 403 nhưng file backup đã bị export, kết quả đạt hay không?
30. Mức độ độc lập nào giữa backup và production cần thiết để giảm blast radius?
31. Vì sao nhiều tenant trong một snapshot làm tăng rủi ro của quyền restore?
32. Những rủi ro nào phát sinh khi đưa full production database vào staging?
33. Phục hồi Kubernetes cần thêm gì ngoài YAML resources và PersistentVolume snapshot?
34. Một SaaS provider nói có backup; khách hàng cần hỏi thêm những gì?
35. Nếu backup immutable cần giữ 90 ngày nhưng hệ thống có nhu cầu xóa trước hạn, thiết kế nào hỗ trợ cân bằng?
36. Nếu mọi backup copy dùng cùng một KMS key và mọi operator có quyền decrypt, tác động khi key/role bị lộ là gì?
37. Khi data owner yêu cầu RPO rất nhỏ, làm sao kiểm tra backup schedule có thực sự đáp ứng?
38. Khi nào bản offline/air-gapped đáng cân nhắc và nó có tradeoff vận hành nào?
39. Nêu một kịch bản trong đó hash của backup hợp lệ nhưng ứng dụng sau restore vẫn không an toàn.
40. Làm sao kết hợp least privilege, fail secure, defense in depth và trust boundaries trong một ADR backup?

## 26. Tổng kết: bảo vệ khả năng phục hồi và dữ liệu cùng lúc

Backup và snapshot không phải khu vực “được miễn áp policy” vì mục tiêu cứu hệ thống. Trái lại, chúng thường chứa **nhiều dữ liệu nhất, lâu nhất**, với những quyền **read/export/restore/delete** có khả năng vượt cơ chế kiểm soát tại API nguồn. Một thiết kế bảo mật cần xác định **bản sao nào thực sự cần**, tạo **failure domains độc lập**, quản lý quyền, retention và khóa bằng **least privilege**; kiểm tra **integrity, consistency và recovery chain**; chạy **restore drills** với **security and business acceptance gates**.

Khi xảy ra sự cố, tránh phục hồi bản cũ vào môi trường mở hoặc coi dữ liệu đã restore là trạng thái hiện hành: phải đối soát **IAM, tenant, deletion, keys, job replay và external transactions**. Khi không có quyền, khóa hoặc chứng cứ toàn vẹn phù hợp, **fail secure** thay vì nới quyền; khi cần khôi phục khẩn cấp, dùng workflow **JIT/approval/audit** được thiết kế trước.

**Ghi nhớ:** *Bản sao lưu an toàn là bản sao vừa khó bị đọc/xóa trái quyền, vừa có thể khôi phục được bằng quy trình đúng quyền, đúng trạng thái và đã được chứng minh bằng thử nghiệm*. Điều đó bảo vệ **bí mật dữ liệu** đồng thời bảo vệ **khả năng tiếp tục hoạt động** của hệ thống.





