# Cross-region copy: kiểm soát bản sao dữ liệu giữa các vùng triển khai

**Cross-region copy** là việc tạo, truyền, đồng bộ hoặc khôi phục **một bản dữ liệu từ vùng triển khai nguồn sang vùng triển khai đích khác**. Dữ liệu đó có thể là object/file, database snapshot, backup, transaction log, replica, dataset phân tích hoặc export artifact. Nhu cầu thường gặp là **disaster recovery (DR), khả dụng đa vùng, bảo vệ trước lỗi cấp vùng, phân phối tác vụ và đáp ứng nhu cầu truy cập được phê duyệt**. Tuy nhiên, mỗi bản sao làm tăng **diện tích lưu trữ thông tin nhạy cảm**, quyền truy cập, phạm vi pháp lý/địa lý, chi phí và rủi ro dữ liệu tồn lưu quá hạn.

Bài thuộc chương **Backup và bản sao** của dịch vụ `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Module tập trung **thiết kế chính sách phân loại và tối thiểu hóa dữ liệu** từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích và phạm vi chia sẻ, thực hành **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời**. Vì vậy, cross-region copy không chỉ là cấu hình replication: đây là **một hành vi xử lý, lưu giữ và có thể chuyển giao dữ liệu cần được quản trị tại cả nguồn lẫn đích**.

> **Nguyên tắc:** Một bản sao ở vùng khác chỉ được tạo khi có **mục đích, dữ liệu, quyền, địa điểm, thời hạn và khả năng phục hồi được xác định**. “Đã mã hóa”, “đã backup” hoặc “đã bật replication” không tự chứng minh bản sao đúng phạm vi, không bị truy cập trái quyền, sẽ bị xóa đúng lịch hay có thể khôi phục an toàn.

**Mục tiêu học tập:** Phân biệt region, zone, cross-region copy, replication, backup và DR; chọn nguồn/đích và loại dữ liệu theo mục đích; đánh giá data residency, quyền và điều kiện chuyển giao; thiết kế tối thiểu hóa payload, IAM/KMS và encryption boundary; quản lý consistency, versioning, replication lag, RPO/RTO và failover; đồng bộ deletion/retention/hold theo bản sao; kiểm soát log, test/restore, cost và evidence; viết policy-as-code, pseudocode Java, ví dụ SQL, kiểm thử, case study và checklist vận hành.

**Phạm vi minh họa:** Những tên policy, service, hành động, khoảng thời gian, mức phê duyệt và YAML/SQL/Java ở đây là **ví dụ kiến trúc**, không phải cấu hình production của một cloud provider. Region thực tế, khả năng hỗ trợ replica, mã hóa và key residency, tính năng lifecycle, xóa phiên bản hoặc trách nhiệm chuyển dữ liệu qua biên giới phụ thuộc provider, phiên bản dịch vụ, hợp đồng và quy định áp dụng. Không coi ví dụ là kết luận pháp lý cho mọi quốc gia.

## 1. Vấn đề: vì sao cross-region copy khác một thao tác copy file?

Một file chứa contact khách hàng được copy từ vùng A sang vùng B có thể tạo ra đồng thời:

- **Bản dữ liệu mới** mang cùng category/classification và nhiều trường vượt nhu cầu của vùng B.
- **Quyền mới** từ IAM, database role, shared link, service account hoặc nhà cung cấp.
- **Khóa mã hóa mới** hoặc đường giải mã mới tại region đích.
- **Lịch giữ riêng**, vì snapshot tại B không nhất thiết hết hạn cùng dữ liệu tại A.
- **Đường phục vụ mới**, nếu bản được mount, khôi phục hoặc đưa vào API/read pool.
- **Vùng xử lý/địa điểm mới**, có thể kéo theo yêu cầu pháp lý, hợp đồng hoặc chính sách nội bộ.
- **Chi phí và tài nguyên mới** như traffic, storage, recovery tests, KMS operations, log và version history.
- **Luồng xóa bổ sung** khi dữ liệu tại A được hạn chế, sửa, hết hạn hoặc bị xóa hợp lệ.

Nếu backup đã được sao chép sang B nhưng không có người chịu trách nhiệm, metadata về source/version, khóa giải mã và lịch thử restore, tổ chức có thể **mất khả năng khôi phục** hoặc **giữ dữ liệu nhạy cảm không kiểm soát**. Thành công của lệnh copy chỉ chứng minh một bước chuyển, không chứng minh toàn bộ chu trình dữ liệu.

## 2. Region, Availability Zone, location và biên giới dữ liệu

| Khái niệm | Ý nghĩa kỹ thuật | Điều không tự suy ra |
| --- | --- | --- |
| **Region** | Vùng triển khai logic/địa lý mà provider xác định cho tài nguyên. | Không tự là một quốc gia hoặc một ranh giới pháp lý bất biến cho mọi dịch vụ. |
| **Availability Zone (AZ)** | Miền lỗi/triển khai bên trong region theo mô hình provider. | Multi-AZ không đồng nghĩa cross-region. |
| **Cross-region copy** | Truyền hoặc tạo bản sao từ region A sang region B. | Không nhất thiết qua biên giới quốc gia. |
| **Cross-border transfer** | Chuyển dữ liệu qua một biên giới pháp lý/quốc gia liên quan. | Không phải mọi trường hợp cross-region đều là cross-border và ngược lại. |
| **Data residency** | Chính sách về nơi lưu/xử lý loại dữ liệu đã xác định. | Không mặc định được bảo đảm chỉ bằng đặt bucket đích đúng region. |
| **Data sovereignty/jurisdiction** | Vấn đề pháp lý, thẩm quyền và quyền yêu cầu với dữ liệu. | Không thể kết luận chỉ từ tên region hoặc địa chỉ DC. |
| **Control plane** | Quản lý cấu hình/identity/keys/jobs/metadata. | Dữ liệu hoặc metadata control plane không nhất thiết có cùng locality với data plane. |
| **Data plane** | Payload/backup/replica và luồng truyền thực tế. | Location của payload không bao phủ logs, telemetry, support hoặc failover operations. |

**Điểm cần kiểm:** Với dữ liệu có giới hạn vị trí, phải xem cả **payload, encryption key material, temporary staging, logs, audit, telemetry, metadata, disaster-recovery copy, snapshots và truy cập hỗ trợ của nhà cung cấp**. Mức kiểm soát cụ thể tùy hợp đồng và chức năng dịch vụ.

### Một tình huống dễ nhầm

Doanh nghiệp đặt region A và B trong cùng quốc gia. Việc copy A → B có thể **không phải chuyển dữ liệu qua biên giới quốc gia**, nhưng vẫn là một bản sao mới, dùng key/IAM và lifecycle riêng. Ngược lại, việc support hoặc đối tác ngoài quốc gia **truy cập từ xa** dữ liệu chỉ lưu ở A cũng có thể cần đánh giá chính sách chuyển giao/xử lý, dù không tạo một “cross-region bucket”.

## 3. Phân biệt cross-region replication, backup copy, snapshot copy và export

| Cơ chế | Mục tiêu | Quan hệ với nguồn | Nguy cơ xóa/retention |
| --- | --- | --- | --- |
| **Cross-region replication (CRR)** | Bản sao dữ liệu liên tục hoặc gần liên tục. | Tùy hệ thống: object/version, logical records, WAL/log shipping. | Có thể sao chép cả delete marker hoặc không, giữ old versions, lag và failover drift. |
| **Cross-region backup copy** | Phục hồi sau mất vùng hoặc lỗi nguồn. | Bản recovery point theo lịch và retention. | Không tự xóa record lịch sử khi source DELETE; chain và expiry riêng. |
| **Cross-region snapshot copy** | Bản chụp storage/database ở thời điểm nhất định. | Immutable hoặc versioned tùy sản phẩm. | Có thể bao gồm toàn bộ dữ liệu nhạy cảm ở snapshot time. |
| **Read replica đa vùng** | Đọc gần người dùng, phân tải hoặc DR. | Theo replication với lag/consistency semantics cụ thể. | Stale reads có thể phục vụ dữ liệu đã xóa/hạn chế. |
| **ETL/CDC to region B** | Analytics, event processing hoặc integration. | Data contract/consumer mapping thường độc lập. | Field mới có thể tự lan qua `SELECT *`; consumer có thể bỏ DELETE. |
| **File/object export** | Chia sẻ/trao đổi một artifact theo tác vụ. | Bản file tách rời, có recipients và download paths. | Link expiry không xóa file; bên nhận có thể giữ offline copies. |
| **Archive/tiered copy** | Lưu dài hạn, tối ưu chi phí hoặc nghĩa vụ lưu. | Data retrieval có thể chậm/khác format. | Retention và hold riêng; khó xóa/khôi phục nhanh. |
| **Active-active multi-region** | Phục vụ ghi/đọc từ nhiều vùng. | Có nhiều writer và conflict resolution. | Xóa cần bảo đảm ordering/anti-resurrection giữa writers. |

**Replication không thay backup.** Nếu corruption hoặc lệnh xóa nhầm được replicate, vùng B cũng có thể bị lỗi; cần recovery points độc lập phù hợp RPO/RTO. **Backup không thay replica phục vụ**: một snapshot có thể tồn tại nhưng chưa được restore và xác thực, nên không tự cung cấp read traffic khi vùng A gặp sự cố.

## 4. Business case: vì sao thực sự cần đưa dữ liệu sang region B?

Trước khi sao chép, xác định câu hỏi:

1. Cần **khả dụng cho ứng dụng**, **khôi phục dữ liệu**, hay chỉ **giữ bản theo nghĩa vụ**?
2. Cần khôi phục **toàn hệ thống** hay chỉ một dataset/record type/tenant?
3. Nếu dùng B cho analytics, có thể chỉ chuyển **aggregate/đã giảm trường** thay vì raw PII không?
4. Phân loại dữ liệu nào **được phép sao chép** và loại nào cần exception/không được chuyển?
5. Region B có nằm trong **approved geographic boundary** và processing purpose không?
6. RPO/RTO được chấp nhận là bao nhiêu và đã có khả năng kiểm thử chưa?
7. Bản copy có được **mở để đọc thường xuyên** hay chỉ **restore trong isolation**?
8. Mỗi bản sao có **owner, deadline/retention, access controls và deletion path** riêng chưa?
9. Chi phí storage, transfer, key ops, snapshots, restoration và tests có tương xứng không?
10. Liệu mục tiêu có đạt được bằng **zone redundancy hoặc backup ngắn hạn** trong A thay vì thêm region không?

### So sánh hai yêu cầu

- **Yêu cầu DR:** “Mất hoàn toàn region A vẫn có thể khôi phục những record type thiết yếu theo RPO/RTO đã duyệt.” Có thể cần bản recovery ở B chứa cả dữ liệu nhạy cảm hợp lệ, nhưng bị cô lập, mã hóa, chỉ được đọc theo runbook.
- **Yêu cầu báo cáo:** “B có dashboard doanh thu theo ngày.” Không tự cho phép copy toàn bộ `customers`, address, support notes và payment references; có thể chuyển **daily aggregates** hoặc pseudonymized dataset được đánh giá rủi ro.

**Một approved purpose không thay quyền của người dùng cụ thể.** DR backup operator có thể cần khôi phục storage mà không được xem thông tin khách; BI analyst có thể xem aggregate mà không được truy cập database snapshot.

## 5. Data inventory và bản đồ sao chép xuyên vùng

Để quản trị được các bản sao, data map nên trả lời **nguồn nào → đích nào, theo cơ chế gì, ai chịu trách nhiệm, chứa field/record type nào, lưu bao lâu và xóa/restore ra sao**.

| Trường inventory | Ví dụ | Vì sao quan trọng |
| --- | --- | --- |
| `copy_ref`, `source_asset_ref`, `source_version` | Snapshot A v17 → recovery copy B v17. | Chống nhầm bản và truy vết nguồn. |
| `source_region`, `destination_region` | `region-a` → `region-b`. | Xác minh geo-boundary đúng mục tiêu. |
| `source/destination_account_ref` | Account production → DR account. | Phân quyền và trust boundary có thể khác. |
| `tenant/record_type` | Orders, invoice, shipping contact. | Scope xóa/retention theo hồ sơ. |
| `category/classification/label` | Personal contact, financial, Restricted. | Destination không được tự hạ nhãn. |
| `approved_purpose_ref` | Region-level disaster recovery. | Chống dùng backup cho analytics/test ngoài purpose. |
| `recipient/consumer_refs` | DR operator, reporting service. | Kiểm quyền và external processing. |
| `replication_method` | Snapshot copy, object CRR, logical CDC. | Khác biệt semantics update/delete/versioning. |
| `encryption_key_ref`, `decrypt_domain` | Key A / key B, allowed identities. | Không thể suy decrypt access từ storage ACL. |
| `retention/hold_refs` | Recovery schedule + applicable hold. | Thời điểm copy expiry có thể khác nguồn. |
| `copy_state/recovery_state` | Pending, copied, verified, restorable. | “Copied” không tương đương restore thành công. |
| `deletion/restriction_cursor` | Source decision version, target apply state. | Chống dữ liệu cũ phục vụ tại B. |
| `last_test/owner_ref` | Restore drill và người phê duyệt. | Giảm bản sao vô chủ, không kiểm chứng. |

**Không lưu raw PII trong inventory chỉ để tiện liên kết.** Tên object, path và ID có thể chứa tên/địa chỉ; khi cần hiển thị, dùng opaque refs, scope permission và data classification cho metadata.

## 6. Sơ đồ kiến trúc: bản sao B phải có các cổng kiểm soát riêng

```mermaid
flowchart TD
    OWN["Data owner: purpose + classification"] --> PAP["Copy policy + geo-boundary + retention"]
    PAP --> PLAN["Approved copy manifest"]
    SRC[("Region A: source DB / object / snapshot")] --> SCAN["Source content & scope checks"]
    PLAN --> SCAN
    SCAN --> TX["Scoped encrypted transfer"]
    TX --> DEST[("Region B: private destination copy")]
    KMSA["Key and workload identity A"] --> TX
    KMSB["Key and IAM boundary B"] --> DEST
    DEST --> CAT["Destination inventory + label + lineage"]
    CAT --> DR["Isolated restore / controlled read gate"]
    DR --> V["Restore drill + consistency verification"]
    SRC --> DEL["Deletion / restriction decisions"]
    DEL --> PROP["Replication cursor / tombstone / restore ledger"]
    PROP --> CAT
    CAT --> AUD["Minimal audit + owner / retention tracking"]
    AUD --> EXP["Expiry, approved cleanup, exception review"]
```

**Ba cổng không nên thiếu:**

1. **Trước copy:** quyết định **có được chuyển trường/record type này** sang vùng đích không?
2. **Sau copy:** bản ở B đã **mã hóa, gắn owner/label/retention, khóa quyền và kiểm recovery** đúng chưa?
3. **Trước phục vụ từ B:** mọi thay đổi **deletion/restriction/permission** sau recovery point đã được đối soát chưa?

Nếu chỉ có bước “Copy success”, hệ thống mới biết **bản sao được tạo**, chưa biết nó có đúng nội dung, được bảo vệ hoặc sẽ bị loại bỏ.

## 7. Phân loại và tối thiểu hóa dữ liệu phải diễn ra trước khi copy

Một mô hình data map có thể chứa các nhóm:

| Nhóm dữ liệu | Khi copy DR | Khi copy analytics | Ghi chú |
| --- | --- | --- | --- |
| `ORDER_TRANSACTION` | Có thể cần theo recovery scope. | Aggregate hoặc các field thực sự cần. | Giữ consistency với invoice/payment refs. |
| `INVOICE_RECORD` | Theo nghĩa vụ/purpose/khả năng recovery. | Không tự chuyển raw invoice. | Không tự xóa chứng từ vì contact hết purpose. |
| `SHIPPING_CONTACT` | Có thể xuất hiện trong recovery point còn hiệu lực; hạn chế quyền và restore reconcile. | Thường không cần raw phone/address. | Retention field-level, không được “mượn” thời hạn invoice. |
| `SUPPORT_NOTES` | Nếu cần khôi phục support records hợp lệ. | Tránh copy free text ngoài purpose. | Có thể chứa PII/secret không cấu trúc. |
| `PAYMENT_REFERENCE` | Theo scope phục hồi được duyệt. | Chỉ field/aggregate cần đối soát. | Không tự kết luận pseudonymous là anonymous. |
| `DEBUG_LOGS` | Chỉ logs cần cho recovery/security, có TTL riêng. | Không copy raw request bodies. | Log và traces có thể mang token/PII. |
| `INDEX/CACHE` | Đánh giá khả năng rebuild thay vì copy. | Không đưa preview/OCR text ngoài scope. | Derived copy vẫn có thể nhạy cảm. |
| `TEST_FIXTURES` | Không dùng production clone cho test thông thường. | Synthetic theo mặc định. | Copy thật cần exception/expiry. |

### Scope theo mục đích không đồng nghĩa xóa rời rạc làm backup vô dụng

Khi tạo DR backup, cắt bỏ một bảng “có vẻ không cần” có thể phá **tham chiếu, transaction consistency hoặc khả năng phục hồi nghiệp vụ**. Tối thiểu hóa phải được thiết kế từ **data domain/partition/schema/record type và recovery requirement**, không tùy tiện remove file trong snapshot.

Nếu không thể tạo backup theo subset mà vẫn bảo đảm recovery, chọn **scope backup cần thiết + quyền và retention chặt**, đồng thời sửa kiến trúc nguồn để tách dữ liệu các mục đích có vòng đời khác nhau trong tương lai.

## 8. Policy geo-boundary: nơi nào được tạo và phục vụ bản copy?

Một chính sách phê duyệt có thể quy định:

- **Source/destination regions** được phép cho từng category, tenant, mục đích, environment.
- **Các tài sản cụ thể** được sao chép: tables/fields/snapshots/object prefixes theo registry.
- **Account/project/organization boundary**; tránh copy sang tài khoản cá nhân hoặc external tenant.
- **Processor/subprocessor và recipient** nào có khả năng truy cập dữ liệu ở B.
- **Data plane và control plane**, vùng lưu metadata/log/telemetry khi provider có semantics riêng.
- **KMS/data key policy**, nơi key material có thể tồn tại và được sử dụng.
- **Retention, hold và cách hủy bản sao** sau expiration/exception.
- **Thay đổi region sau này** có cần re-approval khi cloud provider mở location mới?
- **Dữ liệu đặc biệt** có thể bị cấm hoặc chỉ cho phép qua một approved workflow riêng.
- **Monitoring** để phát hiện bản sao ngoài allowlist và thay đổi permissions.

**Không lưu danh sách region được phép trong code ứng dụng như chân lý pháp lý vĩnh viễn**. Cần data owner/compliance review theo phiên bản, với effective date, evidence và change control.

### Không suy quy tắc quốc gia từ ví dụ

Không thể khẳng định “vùng X luôn được phép chuyển mọi loại PII sang vùng Y” chỉ dựa trên tên location. Cần xác định **bên kiểm soát/xử lý, nơi chủ thể dữ liệu liên quan, loại dữ liệu, hợp đồng, nghĩa vụ hiện hành, rủi ro truy cập và điều kiện chuyển giao** theo nguồn chuyên trách. Một số nghĩa vụ có thể phát sinh cả khi không có bản copy vật lý xuyên biên giới.

## 9. Trust boundary: cross-region cũng có thể là cross-account

Sao chép A → B có thể diễn ra giữa **hai region cùng account**, **hai account thuộc cùng tổ chức** hoặc **tới tài khoản đối tác**. Những trường hợp này có trust boundary khác nhau.

| Mô hình | Lợi ích | Rủi ro cần giảm |
| --- | --- | --- |
| Same account, different region | Đơn giản hơn trong vận hành. | Compromised account/credential có thể xóa cả source và DR copy. |
| Separate DR account | Cô lập role và deletion blast radius. | Cross-account role trust, key grants và logistics phức tạp hơn. |
| Separate organization/vendor account | Tách vận hành hoặc xử lý theo hợp đồng. | Recipient, contract, data residency, audit và khả năng thu hồi hạn chế. |
| Multi-tenant shared DR account | Dùng chung hạ tầng recovery. | Tenant isolation, metadata leakage, over-privileged DR operator. |
| Region B reporting account | Tăng khả năng đọc ở vùng khác. | Copy dữ liệu nhiều hơn cần thiết và account rộng hơn nguồn. |

**Tách account không tự tạo bảo mật.** Nếu cùng một principal có thể thay policy, xóa object versions và tiêu hủy key ở cả A/B, bản sao DR vẫn chịu cùng blast radius. Ngược lại, cô lập tuyệt đối mà không có quyền khôi phục đã kiểm thử có thể khiến backup **không thể sử dụng khi cần**.

## 10. IAM và quyền trên bản sao: không kế thừa niềm tin từ source

Quyền cần kiểm tra theo **action + principal + tài sản + region + account + purpose**:

| Action | Ai cần quyền? | Không nên mặc định |
| --- | --- | --- |
| `CREATE_CROSS_REGION_COPY` | Backup/replication workload đúng scope. | Mọi developer/service có quyền list source. |
| `READ_SOURCE_FOR_COPY` | Copy agent với quyền đọc vừa đủ. | Toàn bộ namespace/tenant data ngoài manifest. |
| `WRITE_DESTINATION_COPY` | Destination writer theo path/resource đã duyệt. | Tạo public object hoặc sửa backup khác. |
| `DECRYPT_SOURCE` | Dịch vụ copy chỉ khi thực sự cần theo thiết kế. | Export plaintext vào log/temp hoặc mã nguồn. |
| `ENCRYPT_DESTINATION` | Key principal thuộc destination policy. | Gắn shared key không kiểm soát hoặc key ngoài region được duyệt. |
| `RESTORE_AND_MOUNT` | DR workload JIT/runbook có quyền. | Bất kỳ backup operator xem raw PII. |
| `DELETE_DESTINATION_COPY` | Lifecycle controller có scope và guard. | Xóa tất cả bản phục hồi hoặc release hold. |
| `SHARE/EXPORT_COPY` | Quyền đặc biệt với recipient được review. | Tạo external link mặc định. |
| `MODIFY_KEY_OR_RETENTION` | Key/retention owner tách quyền. | Một service copy vừa tạo vừa xóa key và backup. |

**Read-only vẫn có rủi ro:** principal có thể đọc bản DR và xuất cả dữ liệu. Cần kiểm soát **quyền khôi phục**, **quyền giải mã**, **quyền truy vấn bản restore** và **quyền đưa bản restore vào serving** như các action độc lập.

### Biện pháp giảm blast radius

- Workload identities riêng cho **A đọc**, **B ghi**, **DR restore**, **lifecycle cleanup**.
- Credentials ngắn hạn/assume-role theo trust policy, không dùng admin static secret.
- Resource constraints với exact account/region/dataset refs; deny unintended destinations.
- Không để copy worker tùy ý **hạ classification hoặc bật public sharing** ở B.
- Giữ audit IAM grants, key usage và copy control-plane events có thể truy vết.
- JIT/step-up/dual approval cho destructive actions và region/account trust thay đổi.
- Quản trị access của security auditor: audit metadata đủ, raw backup không mặc định mở.

## 11. Encryption in transit, at rest và quản lý khóa xuyên vùng

Dữ liệu có thể được mã hóa trên đường truyền và trong kho lưu, nhưng **đường copy vẫn có thể cần giải mã/reencrypt** tùy công nghệ. Cần mô tả chính xác:

1. **At-source encryption:** object/DB/snapshot có được bảo vệ khi lưu tại A không?
2. **Transport encryption:** channel giữa A và B dùng protocol/bảo mật gì? Có điểm plaintext/staging không?
3. **Destination encryption:** copy tại B có encryption policy/key phù hợp không?
4. **Key material locality:** key A/B có giới hạn vùng, nhân bản hoặc dependency provider nào?
5. **Decrypt permission:** copy agent có thực sự cần decrypt raw content không?
6. **Recovery key access:** trong DR khi A outage, B có đủ quyền/key để restore không?
7. **Rotation/revocation:** quyền và keys bị vô hiệu có ảnh hưởng các bản cũ không?
8. **Audit và retention:** logs của key operations có cần làm sạch metadata/secret không?

### Hai chiến lược key phổ biến

- **Key riêng cho region B:** giúp tách quyền và khả năng phục hồi, nhưng cần thiết kế re-encryption/key grants và kiểm thử decrypt tại B.
- **Key material hoặc key hierarchy dùng chung/cross-region:** có thể thuận tiện khi provider hỗ trợ, nhưng phải đánh giá thêm **ràng buộc geo-boundary, quyền và blast radius**.

**Không giả định key ở A có thể dùng trực tiếp ở B**, hoặc một “multi-region key” tự động được mọi service dùng đúng. Khả năng key copy/replication, alias, grants, audit và residency là tính năng cụ thể của provider.

### Key loss là một loại failure riêng

Một backup copy vẫn còn byte đầy đủ nhưng **không thể giải mã** vì key đã bị hủy hoặc quyền DR không thể truy cập KMS trong lúc mất vùng A. Vì vậy **restore drill cần thực sự kiểm decrypt, integrity và authorization ở B** trong phạm vi synthetic/được duyệt; không chỉ kiểm file tồn tại.

## 12. Consistency: một bản copy tồn tại không có nghĩa khôi phục được

Cross-region copy có thể chọn:

- **Crash-consistent snapshot:** trạng thái tương tự khi hệ thống bị ngắt; DB có thể cần replay WAL/redo và kiểm tính nhất quán.
- **Application-consistent recovery point:** đã phối hợp transaction/quiesce theo mô hình ứng dụng; yêu cầu orchestration và ảnh hưởng latency.
- **Physical log-based replica:** theo trình tự log/cơ chế DB; cần bảo đảm log dependencies và apply.
- **Logical/event stream replica:** áp sự kiện theo key/schema, có thể eventual consistency và missing deletes.
- **Multi-service recovery:** database, object attachments, queue offsets, keys và config phải tương thích tại một recovery point.

### Phụ thuộc liên hệ thường bị quên

Giả sử `orders` ghi order v3 ở database, còn ảnh hóa đơn lưu object storage ở v2, event trên broker chứa reference v3. Snapshot DB và object bucket ở hai thời điểm khác nhau có thể khôi phục **order tham chiếu attachment không tồn tại**. Vì vậy plan DR cần xác định **recovery group, consistency checkpoint và validation**, không chỉ copy từng tài sản thành công.

**Không cắt snapshot hoặc transaction logs tùy tiện để “giảm PII”** nếu phá chuỗi phục hồi. Thiết kế retention và tách dữ liệu ngay ở kiến trúc nguồn là con đường tối thiểu hóa bền vững hơn.

## 13. RPO, RTO và replication lag: quyết định bản sao phục hồi có giá trị không

**Recovery Point Objective (RPO)** là mức **mất mát dữ liệu theo thời gian** có thể chấp nhận khi khôi phục. **Recovery Time Objective (RTO)** là mục tiêu **thời gian khôi phục dịch vụ**. Chúng khác nhau:

| Thước đo | Câu hỏi | Ví dụ minh họa |
| --- | --- | --- |
| **RPO** | Khôi phục tới thời điểm nào, có thể mất tối đa bao lâu dữ liệu mới? | Yêu cầu thiết kế giả định 15 phút. |
| **RTO** | Sau khi có sự cố, cần bao lâu để dịch vụ phục vụ lại? | Yêu cầu thiết kế giả định 2 giờ. |
| **Replication lag** | Bản đích B chậm so với source A tới mức nào ở thời điểm quan sát? | Log/cursor chưa theo kịp 4 phút. |
| **Copy age/freshness** | Bản recovery point mới nhất đã hoàn tất lúc nào? | Snapshot hoàn tất 30 phút trước. |
| **Restore validation** | Có khôi phục và kiểm logic thành công không? | DR drill khởi động, kiểm integrity và quyền đọc. |
| **Availability of keys** | Có giải mã ở B khi A không sẵn sàng không? | KMS B dùng được bởi identity DR được duyệt. |

Các con số ví dụ không phải SLA mặc định. Một bản copy hoàn thành định kỳ mỗi giờ **không tự đáp ứng RPO 15 phút**. Ngược lại, replication gần như liên tục không tự cho **RTO ngắn** nếu cần hàng giờ để restore, mở KMS quyền, đổi DNS và đối soát dữ liệu.

### RPO/RTO của hệ thống gồm nhiều thành phần

Nếu service có DB, object attachments, key policy và event queue, **RPO ở DB không thể đứng một mình**. Khôi phục DB tại T nhưng attachment và stream chỉ tới T−30 phút có thể làm chức năng hỏng dù DB có dữ liệu mới nhất.

**Đánh giá recovery point như một nhóm dữ liệu/ứng dụng**, có consistency dependencies, schema migrations, secrets, infrastructure-as-code, DNS, IAM và quyền phục vụ.

## 14. Async copy và cửa sổ rủi ro khi source thay đổi

Nhiều giải pháp cross-region copy là **asynchronous** hoặc theo batch. Những tình huống cần dự kiến:

- Source đã tạo version v20, nhưng B mới có v18.
- A đã xóa/hạn chế contact, B chưa nhận event đó.
- Copy job báo `STARTED` rồi timeout, nhưng phía B đã tạo một phần dữ liệu.
- Sự kiện `DELETE` đến trước bản `PUT`/`UPSERT` cũ do concurrency hoặc replay.
- Source sửa ACL/label nhưng destination vẫn cho phép đọc theo policy cũ.
- Một bản file bị thay sau khi copy đã được phê duyệt: manifest trỏ v7 nhưng service đọc v8.
- Job bị tạm dừng do quota/region outage; monitoring báo cuối cùng thành công từ vài ngày trước.

### Hành vi cần định nghĩa theo từng đường đọc

- **DR backup chưa mở phục vụ:** có thể tồn tại trạng thái lịch sử hợp lệ theo retention, nhưng không để người không có quyền giải mã/đọc.
- **Read replica đang phục vụ:** khi có quyết định hạn chế/xóa dữ liệu nhạy cảm, phải dùng **read fence, restrict hoặc routing** để không trả trạng thái cũ ngoài policy.
- **Warehouse/reporting ở B:** cần consumer apply delete/field minimization; không giả định nguồn A đã xóa nghĩa B sẽ theo.
- **Export artifact:** không đợi replication “tự cleanup”; file độc lập có ownership/expiry riêng.

**Không biến `replication status=healthy` thành kết luận “mọi phiên bản và quyền đã đồng bộ”**. Health có thể chỉ nói network/worker đang chạy; cần source marker, apply/replay cursor, target version và kiểm tra bản restore/serving.

## 15. Object replication: version, delete marker và quyền của bản đích

Sao chép object giữa region thường liên quan đến **object key, version, metadata/tags, ACL, delete semantics và lifecycle**. Hành vi cụ thể có thể khác theo provider/configuration, nên design không được dựa trên giả định một nút “replicate all” bảo vệ mọi điều kiện.

### Các trường hợp cần thử

| Source event | Rủi ro ở đích | Điều cần kiểm |
| --- | --- | --- |
| Tạo object mới | Copy không thành công, chậm hoặc sai key. | Target version, checksum/size, encryption, owner và retry. |
| Ghi đè object | B giữ phiên bản cũ hoặc cả nhiều version. | Version mapping, old versions và legal hold. |
| Xóa object | Destination không xóa, chỉ tạo delete marker hoặc giữ old versions. | Delete propagation policy riêng, không suy tự động. |
| Xóa một version cụ thể | Một số cơ chế không replicate version-specific delete. | Các version ở B cần lifecycle có thẩm quyền. |
| Thay tag/label | Classification và policy có thể drift. | Mức metadata nào được copy, rule nào cập nhật label. |
| Thay ACL/share | B vẫn bị public hoặc inherited grant rộng. | Effective permissions ở cả nguồn/đích. |
| Source object đã có từ trước | Replication chỉ áp dụng future writes hoặc cần backfill. | Baseline inventory và coverage theo cohort. |
| Có file encrypted/unsupported | Copy nhưng recovery không decrypt được. | Key access, integrity và restore test. |
| Provider event trùng/mất | Bản cùng key có thể ghi sai version hoặc thiếu. | Idempotency, reconciliation và gap report. |

### Đừng coi “xóa trên A” là yêu cầu xóa hoàn toàn ở B

Bản B có thể là **recovery snapshot còn phải giữ**, khác với một live replica phải áp deletion. Định nghĩa rõ **retention class và data-purpose**:

- Bản backup lịch sử theo DR: có thể tồn tại tới expiry được duyệt; restrict access và reconcile sau restore.
- Bản active/read phục vụ: phải theo các deletion/restriction decisions trước khi cung cấp dữ liệu.
- Bản export tạm: hết purpose có thể cần xóa artifacts và links trước backup expiry.

**Object versioning giúp recovery nhưng tăng số phiên bản có dữ liệu nhạy cảm**; dọn phải xét version history, immutable retention, legal hold và quyền xóa cụ thể.

## 16. Database snapshot, log shipping và DR restore khác nhau

Các database có thể triển khai cross-region dưới dạng **snapshot copy, continuous log replication, native read replica hoặc logical replication**.

| Thành phần | Dấu hiệu hoàn tất | Rủi ro cần thử |
| --- | --- | --- |
| **Snapshot copy** | Có recovery point được provider xác nhận/có thể restore. | Snapshot được sao chép xong nhưng schema/keys/attachments không đồng bộ. |
| **Transaction log shipping** | Logs tới B đủ để apply tới target point. | Thiếu log segment hoặc chain bị prune, không PITR tới thời điểm mong muốn. |
| **Physical replica** | Replay marker phản ánh trạng thái commit tương ứng. | Standby bị lag khi failover, stale reads và missing deletion. |
| **Logical/CDC replica** | Consumer applied version và có query verification. | Publication/filter/replica identity bỏ DELETE hoặc field mới. |
| **Cross-region managed DB** | Provider báo healthy/copied. | Role grants, parameter groups, encryption/key rules khác nguồn. |
| **Recovery clone** | DB restore chạy được. | Vừa restore xong đã phục vụ dữ liệu đã xóa trước snapshot. |

### Restore được kỹ thuật nhưng vẫn chưa sẵn sàng phục vụ

Một bản restore có thể vượt kiểm tra DB startup nhưng **chưa đạt privacy/security gate** vì:

- Chứa dữ liệu có deletion/restriction decision sau recovery point.
- Database role/ACL từ snapshot cũ rộng hơn hiện tại.
- Application schema phiên bản mới không tương thích.
- KMS/config/network routes mở đích ngoài phạm vi.
- Search cache, event queues hoặc exports có dữ liệu/phiên bản không đồng bộ.

**DR success = phục hồi hệ thống đúng chức năng và quyền**, không chỉ “instance running”.

## 17. Tính nhất quán khi sao chép nhiều assets giữa vùng

Một ứng dụng có thể yêu cầu backup set gồm:

- `orders`, `invoices` và `customer_shipping_contact`;
- object attachments trong bucket;
- event offsets/change streams để replay;
- encryption keys hoặc key references;
- schema migrations và cấu hình;
- source/target recovery points, timestamps và checksum metadata.

### Recovery manifest minh họa

```json
{
  "copy_manifest_ref": "dr_manifest_demo_031",
  "approved_purpose_ref": "REGION_OUTAGE_RECOVERY",
  "source_region_ref": "region-a",
  "destination_region_ref": "region-b",
  "data_domains": ["ORDERS", "INVOICE", "APPROVED_ATTACHMENTS"],
  "database_recovery_ref": "db_point_demo_118",
  "object_inventory_ref": "object_set_demo_118",
  "stream_checkpoint_ref": "event_cursor_demo_118",
  "schema_version": 14,
  "encryption_policy_ref": "region_b_key_policy_v3",
  "retention_policy_ref": "approved_dr_schedule_v2",
  "copy_state": "CONTENT_VERIFIED",
  "restore_test_state": "PENDING",
  "raw_customer_values_embedded": false
}
```

Không nên để trường `copy_state=CONTENT_VERIFIED` tự suy `RESTORABLE` hoặc `SERVING_ALLOWED`. Đây là những mức chứng minh khác nhau, cần policy, test và reviewer.

### Consistency markers

Một cursor/log position/transaction ID giúp đặt các thành phần vào mối quan hệ phiên bản, nhưng **không đủ** nếu object store hoặc event source dùng thứ tự độc lập. Cần thiết kế **global checkpoint, application quiesce hoặc recovery coordination** khi nghiệp vụ yêu cầu, và đo mức sai lệch chấp nhận được.

## 18. Retention trên bản cross-region: không mặc định theo nguồn

Một sai lầm là copy ở B không có lịch hết hạn, trong khi A đã áp lifecycle. Các bản cần có:

| Thuộc tính | Quyết định |
| --- | --- |
| **Copy class** | Operational replica, PITR backup, DR snapshot, archive, export hay test copy. |
| **Retention trigger** | Snapshot created, job completed, invoice finalized hoặc trigger khác theo record type. |
| **Duration/review date** | Theo policy có owner, không hardcode trên mọi nguồn. |
| **Hold/exception** | Đúng asset/record/snapshot scope, có authority và ngày review. |
| **Delete method** | Expire object versions, prune recovery chain, drop replica resource, cryptographic controls khi phù hợp. |
| **Deletion proof** | Provider resource state, version list, inventory và verification scope. |
| **Restoration risk** | Nếu copy cũ được restore, điều kiện nào ngăn phục vụ dữ liệu đã xóa? |

### Ba loại TTL không giống nhau

1. **Source data retention**: giữ một record/field vì purpose hoặc nghĩa vụ.
2. **Recovery point retention**: giữ một bản lịch sử để đảm bảo availability theo cửa sổ được duyệt.
3. **Access grant lifetime**: thời gian operator/recipient có quyền truy cập bản đó.

**Hết hạn quyền tải không xóa backup**. **Xóa backup sớm có thể phá recovery objectives**. **Giữ recovery snapshot theo policy không tự cho phép dùng raw contact trong analytics**.

### Bản sao không còn owner là một lỗ hổng

Khi project đóng hoặc region chuyển, recovery copy có thể vẫn tiếp tục được tính phí và lưu Restricted data. Thiết lập **owner succession**, inventory reconciliation, approval để decommission và cơ chế phát hiện **orphaned objects/snapshots/replicas** trước khi chúng trở thành bản tồn lưu không quản lý.

## 19. Legal hold và immutable backups: tách bảo quản khỏi sử dụng

Một bản backup/snapshot có thể chịu **retention lock, legal/dispute hold hoặc chính sách bất biến chống ransomware**. Điều này không có nghĩa mọi người được quyền dùng dữ liệu trong đó cho mục đích khác.

- **Bảo quản:** giữ bản theo điều kiện được phê duyệt.
- **Hạn chế truy cập:** khóa IAM, KMS, mạng và restore.
- **Hạn chế sử dụng:** không đưa vào analytics/test, không export nguyên bản khi không có purpose.
- **Review hold:** scope, owner, lý do, effective/review date và điều kiện release.
- **Khi hết nghĩa vụ:** xóa theo provider-aware lifecycle, tránh bỏ sót old versions/child copies.
- **Khi cần điều tra:** ghi evidence ref, integrity và chain of custody, không nhân bản payload trong ticket.

**Không dùng “có hold” để giữ mọi bản dữ liệu vĩnh viễn**, và không dùng yêu cầu xóa một field để tự phá bản backup bất biến còn nhiệm vụ phục hồi. Cần quyết định theo đúng loại hồ sơ và chính sách.

## 20. Deletion propagation: dữ liệu được xóa ở A thì B phải làm gì?

Câu trả lời phụ thuộc **B đang phục vụ gì**.

| Loại bản đích B | Khi A xóa hoặc hạn chế | Verification phù hợp |
| --- | --- | --- |
| **Active read replica** | Apply delete/update và read fence nếu lag. | Replay marker + không còn stale serving theo scope. |
| **Logical subscriber** | Nhận DELETE/tombstone, chống late UPSERT. | Applied ack + query verification + ledger. |
| **Warehouse/reporting** | Delete/field remove hoặc transform tương ứng purpose. | Output kiểm field/record versions và raw landing. |
| **Search/index/cache** | Invalidate/delete derived entries. | Không còn snippet/chunk ở serving paths. |
| **Export artifact** | Revoke grant, cleanup file nếu được phép; đối tác có workflow riêng. | Artifact/version/link state, ngoại lệ bên nhận. |
| **Cross-region backup lịch sử** | Giữ theo recovery policy, không mở serving với trạng thái cũ. | Retention/hold checks và restore reconciliation gate. |
| **Non-production restore** | Chỉ synthetic hoặc ngoại lệ có scope; reconcile/xóa. | Approval, expiry, data scans và access review. |

**Delete propagation không nên hoạt động như “xóa mọi snapshot ngay”**. Một bản DR được duyệt có thể cần giữ để phục hồi, nhưng phải **tách vùng phục vụ và bắt buộc áp lại quyết định xóa/hạn chế sau snapshot**.

### Version-aware deletion

Một `DELETE v103` đã xử lý tại B không được bị `UPSERT v101` đến muộn ghi lại PII cũ. Consumer nên dựa vào **source-of-truth version/record key/tombstone** và authoritative deletion ledger, không chỉ event timestamp. Điều này áp dụng cho CDC, warehouse, cache rebuild và restoration.

## 21. Cross-region restore và nguy cơ data resurrection

Giả sử:

- **D0:** Backup source A được copy sang B.
- **D1:** Xóa hợp lệ `shipping_phone` tại A, cập nhật read replicas/search và deletion ledger.
- **D2:** Region A lỗi; DR khôi phục từ D0 tại B.

Nếu B mở API ngay sau database startup, dữ liệu **đã xóa ở D1 có thể được phục vụ trở lại**. Vì vậy **restore reconciliation là một phần của điều kiện go-live**, không phải công việc dọn sau sự cố.

### Quy trình chặn phục vụ dữ liệu cũ

```mermaid
flowchart TD
    OLD["Region B: backup before deletion"] --> ISO["Restore isolated, external serving disabled"]
    LED[("Durable deletion + restriction ledger")] --> RECON["Find decisions since recovery point"]
    ISO --> RECON
    RECON --> APPLY["Apply removals, restrictions, label and access changes"]
    APPLY --> STREAM["Reconcile CDC, cache, search, exports and streams"]
    STREAM --> TEST["Synthetic deleted-record + permission tests"]
    TEST --> GATE{"Recovery and privacy gates passed?"}
    GATE -- "No" --> BLOCK["Keep serving closed, investigate gaps"]
    BLOCK --> RECON
    GATE -- "Yes" --> OPEN["Authorized cutover to region B"]
```

**Bảo vệ deletion ledger:** Nếu ledger cũng chỉ được backup ở D0 rồi restore lùi, mọi quyết định D1 sẽ mất. Cần **durability/recovery boundary riêng hoặc cơ chế phục hồi đầy đủ các quyết định sau D0**, có identity/key/access review.

**Nếu nguồn A không phục hồi ngay, vẫn không tự bỏ qua deletion ledger** chỉ vì đang DR. Thiết kế một đường restricted recovery có thể giữ hệ thống an toàn trong khi chờ evidence, nhưng không được mở raw PII ngoài policy.

## 22. Failover/switchover: không chỉ đổi DNS và phục hồi dữ liệu

Một **planned switchover** có thể cho phép đồng bộ marker và kiểm đường đọc trước cutover. **Unplanned failover** khi A mất vùng có thể khiến B chưa nhận mọi transaction. Với dữ liệu nhạy cảm:

- Đánh giá **last copied/replayed marker** so với recovery objective và deletion/restriction state.
- Bảo đảm **IAM, KMS, network, service endpoints, secrets và policy** ở B đúng phiên bản đã duyệt.
- Hạn chế **split-brain/multi-writer conflicts**, tránh source A quay lại rồi gửi UPSERT cũ.
- Không cho background ETL/backfill phục hồi PII đã xóa từ snapshot.
- Kiểm tra **data residency/contract** trước khi cho traffic người dùng mới vào B.
- Kiểm tra **post-failover backup/copy lifecycle**, tránh bản DR mới không có owner/expiry.
- Thử **failback**: quay về A không được tạo thêm shadow copies ngoài phạm vi, không resurrect record.

### Failback có thể khó hơn failover

Khi B đã nhận writes mới, copy dữ liệu trở lại A cần xác định **authoritative source mới, conflict resolution, transaction ordering và policy scope**. Không tự merge dựa trên `updated_at` nếu có clock skew hoặc deletion semantics khác. Cần reconcile deletion ledger, permissions và data catalog theo cả hai hướng trước khi trở lại active-primary.

## 23. Monitoring: cảnh báo ở cả nguồn và đích

Theo dõi không chỉ số bản sao thành công mà còn:

- **Unapproved destination region/account** hoặc đột ngột xuất hiện replication rule mới.
- **Sensitive classification/label drift** giữa source và destination.
- **Copy job failures**, retries, queue lag, stale recovery point, thiếu snapshot.
- **IAM/public ACL drift** hoặc external share từ region B.
- **Key access/decrypt failures** chỉ xuất hiện khi restore.
- **Retention expiry backlog** và orphaned old versions.
- **Unapplied delete/restriction events** ở active replicas/warehouse.
- **RPO/RTO violations** theo drill hoặc sự kiện thật.
- **Cost anomalies** liên quan replication loops, versioning hoặc egress lớn.
- **Bản copy chưa scan/không đọc được** do encrypted/unsupported format.
- **DR restore attempts** ngoài change/incident window được phê duyệt.
- **Unexpected restore into non-production** hoặc dữ liệu thật được dùng test.

### Độ bao phủ là một số liệu riêng

Một job audit chỉ có quyền list buckets tại A nhưng không có quyền list snapshots ở B sẽ báo ít bản sao hơn thực tế. Kết luận phải là **COVERAGE_GAP/UNKNOWN**, không khẳng định không có bản nhạy cảm ở B.

### DLP discovery ở destination

Một số nội dung có thể tăng độ nhạy sau chuyển đổi: workbook có hidden sheets, PDF có text layer/OCR, metadata chứa tên khách, logs chứa token, một dataset aggregate có nhóm nhỏ. Nếu B dùng cho analytics/sharing, **scan và phân loại final artifact** theo quyền, không chỉ copy source label rồi tin rằng mọi output vẫn an toàn.

## 24. Evidence và audit: chứng minh điều gì đã được copy?

Bằng chứng nên dùng **metadata/opaque refs** để tránh hệ thống audit trở thành một nơi tập trung PII.

| Field | Mục đích |
| --- | --- |
| `operation_ref`/`job_ref` | Idempotency và truy vết retries. |
| `source_ref/version`, `destination_ref/version` | Đúng tài sản và recovery point. |
| `source_region/account`, `destination_region/account` | Bằng chứng không ra ngoài allowlist. |
| `decision_ref/policy_version` | Copy được phê duyệt theo purpose/label nào. |
| `classifications/data_domains` | Các nhóm dữ liệu đã dự kiến, không lưu raw values. |
| `copy_method`/`state` | Snapshot, object CRR, CDC; PENDING/COPIED/VERIFIED. |
| `bytes_transferred`/`content_digest_ref` | Tín hiệu volume/integrity theo scope, tránh lưu payload. |
| `encryption_key_refs` | Key domain phục vụ restore audit. |
| `retention/hold refs` | Lịch giữ, expiry và kiểm tra ngoại lệ. |
| `last_verified_at`/`restore_test_ref` | Chứng minh bản B dùng được trong điều kiện giả định. |
| `deletion_reconciliation_ref` | Các quyết định xóa đã áp trước serving. |
| `coverage_and_gaps` | Hạn chế quan sát từ provider và nguồn. |

**Một hash/digest là bằng chứng kiểm tra integrity khi được dùng đúng ngữ cảnh**, không tự chứng minh copy thuộc đúng người, được phép chia sẻ hay snapshot đã khôi phục thành công. Bảo vệ cả hash/refs nếu có thể dùng để liên kết dữ liệu hoặc suy luận về khách hàng.

### Không log đường secret

Không đưa **raw KMS credentials, key material, signed download URL, full object path có PII hoặc SQL parameter** vào event logs. Một token hoặc bearer URL có thể cho phép tải dữ liệu chỉ bằng việc thấy log; audit nên dùng target ref và permission decision, không sao chép bí mật.

## 25. Mô hình vòng đời một copy job

Để phân biệt hành động và kết quả, có thể dùng state machine:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> REVIEWING
    REVIEWING --> REJECTED: purpose/geo/scope/hold invalid
    REVIEWING --> APPROVED: owner and policy passed
    APPROVED --> COPYING
    COPYING --> PARTIAL: quota/network/key failure
    PARTIAL --> COPYING: approved idempotent retry
    COPYING --> COPIED
    COPIED --> VALIDATING
    VALIDATING --> PARTIAL: integrity/permission mismatch
    VALIDATING --> VERIFIED_CONTENT
    VERIFIED_CONTENT --> RESTORE_TEST_PENDING
    RESTORE_TEST_PENDING --> RESTORABLE: drill passed
    RESTORABLE --> ACTIVE_WITH_POLICY
    ACTIVE_WITH_POLICY --> EXPIRY_REVIEW
    EXPIRY_REVIEW --> RETAINED: valid obligation/hold
    EXPIRY_REVIEW --> DECOMMISSION_APPROVED: no remaining purpose
    DECOMMISSION_APPROVED --> DELETED_VERIFIED
    RETAINED --> EXPIRY_REVIEW: hold/retention review
    DELETED_VERIFIED --> [*]
    REJECTED --> [*]
```

**Copy không nhất thiết phải restore ngay**: một backup có thể `VERIFIED_CONTENT` nhưng chờ drill; khi đánh giá khả năng DR phải phân biệt nó với `RESTORABLE`. Một operational replica có thể dùng pipeline khác và không chờ trạng thái backup restore drill theo đúng mô hình trên; state machine cần được điều chỉnh cho **copy class** thực tế.

**Không cho automation chuyển thẳng `REQUESTED → DELETED_VERIFIED`** hoặc `COPYING → RESTORABLE` dựa trên một HTTP 200. Mọi trạng thái quan trọng phải gắn **verification scope, evidence và người chịu trách nhiệm**.

## 26. Policy-as-code: không cho copy chỉ vì có quyền storage

Một policy có thể kết hợp **category/label, purpose, source/target, IAM identity, retention và restore restrictions**. Mẫu YAML dưới đây là **ngôn ngữ thiết kế**, không phải cú pháp production của một provider.

```yaml
cross_region_copy_policy:
  id: commerce_recovery_copy_v5
  status: APPROVED
  owner_ref: security_data_governance
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  source:
    account_ref: commerce_prod_a
    region_ref: region-a
    asset_scope_ref: approved_recovery_group_v2

  destination:
    account_ref: isolated_dr_b
    region_ref: region-b
    allowed_purposes:
      - REGION_DISASTER_RECOVERY
    default_public_access: DENY
    allow_unapproved_external_share: false
    serve_before_restore_reconciliation: false

  classification_and_minimization:
    required:
      - trusted_asset_owner
      - verified_data_category
      - approved_purpose_and_region
      - exact_copy_manifest
      - record_type_retention_mapping
    allowed_data_domains:
      - ORDER_TRANSACTION
      - INVOICE_RECORD
      - APPROVED_RECOVERY_ATTACHMENTS
    restricted_data_review:
      - SHIPPING_CONTACT
      - SUPPORT_NOTE
    analytics_raw_export: DENY
    schema_drift: REQUIRE_REVIEW

  access_and_encryption:
    source_reader_identity_ref: scoped_backup_reader
    destination_writer_identity_ref: scoped_dr_writer
    destination_encryption_policy_ref: dr_key_policy_v3
    allow_plaintext_staging: false
    separate_restore_approval: true
    audit_key_use: true

  consistency:
    recovery_group_manifest: REQUIRED
    source_version_marker: REQUIRED
    checksum_or_integrity_validation: REQUIRED
    restore_drill_policy_ref: approved_dr_drills
    replication_lag_monitoring: REQUIRED

  retention:
    destination_schedule_ref: dr_recovery_point_schedule
    legal_hold_ref: trusted_hold_registry
    old_versions: INCLUDE_IN_LIFECYCLE_REVIEW
    immutable_lock_override: DENY
    orphan_copy_review: REQUIRED

  deletion_and_restore:
    live_replica_delete_propagation: REQUIRED
    preserve_approved_immutable_backup_window: true
    restored_data_serve_gate: APPLY_DELETION_RESTRICTION_LEDGER
    no_client_read_until_verified: true

  failure_handling:
    unknown_region_policy: DENY_AND_REVIEW
    missing_destination_key: FAIL_WITHOUT_PLAINTEXT_FALLBACK
    missing_owner_or_purpose: REQUIRE_REVIEW
    unable_to_verify_copy: MARK_PARTIAL
    unauthorized_resource_version: DENY
```

**Lưu ý:** `region_ref` và allowlist chỉ là một phần. Policy phải được **thực thi tại control plane và data plane** bằng các điểm kiểm soát thực, không chỉ tồn tại trong repository. Không nhận `purpose=DR` hoặc `classification=PUBLIC` từ caller tùy ý để vượt approval.

### Rules và exceptions phải có thời hạn

Một ngoại lệ cho dự án tạm thời sao chép Restricted data sang B nên có **owner, justification, exact dataset/tenant scope, destination, expiration/review date, allowed consumer và phương thức cleanup**. Nếu ngoại lệ hết hạn, không tự coi bản copy trở thành hợp lệ vĩnh viễn vì nó đã được tạo.

## 27. Java/Spring Boot: copy orchestrator kiểm soát scope trước khi thực thi

Ví dụ sau là **pseudocode Java mang tính kiến trúc**, không phải implementation chạy được ngay. Nó chỉ ra tách biệt **thẩm định → copy có phạm vi → xác minh → quản lý lifecycle**, và không tự chọn region/field dựa vào request client.

```java
CopyOperationResult createApprovedRecoveryCopy(
        VerifiedWorkloadIdentity caller,
        ApprovedCopyRequest approvedRequest) {

    // ApprovedCopyRequest is created by a trusted workflow, not raw JSON.
    if (!authz.canCreateCrossRegionCopy(caller, approvedRequest.scopeRef())) {
        return CopyOperationResult.denied("UNAUTHORIZED_COPY_SCOPE");
    }

    TrustedCopyManifest manifest = manifestRegistry.loadApproved(
        approvedRequest.manifestRef(),
        approvedRequest.expectedManifestVersion()
    );
    if (manifest == null || !manifest.isActive()) {
        return CopyOperationResult.needsReview("UNKNOWN_MANIFEST_VERSION");
    }

    GeoAndPurposeDecision decision = copyPolicy.evaluate(
        caller,
        manifest.dataCategories(),
        manifest.recordTypes(),
        manifest.purposeRef(),
        manifest.sourceRegionRef(),
        manifest.destinationRegionRef(),
        manifest.destinationAccountRef()
    );
    if (!decision.isPermit()) {
        return CopyOperationResult.denied(decision.reasonCode());
    }

    // Recheck source identity/version at the source boundary.
    VersionedSource source = sourceCatalog.resolveExact(
        manifest.sourceAssetRef(), manifest.sourceVersionRef()
    );
    if (source == null) {
        return CopyOperationResult.partial("SOURCE_VERSION_UNAVAILABLE");
    }

    DestinationKeyPolicy keyPolicy = kmsPolicyRegistry.resolveForDestination(
        manifest.destinationAccountRef(),
        manifest.destinationRegionRef(),
        manifest.encryptionPolicyRef()
    );
    if (keyPolicy == null || !keyPolicy.isApprovedFor(caller, manifest)) {
        return CopyOperationResult.denied("DESTINATION_KEY_POLICY_INVALID");
    }

    CopyJob job = operationStore.createIdempotent(
        approvedRequest.operationRef(),
        manifest.reference(),
        source.versionRef(),
        manifest.destinationRef()
    );

    // The adapter enforces exact destination and encrypted transfer.
    ProviderCopyOutcome outcome = copyAdapter.copyScoped(
        job.reference(),
        source.opaqueResourceRef(),
        source.versionRef(),
        manifest.destinationRef(),
        keyPolicy.reference(),
        decision.scopedActionGrant()
    );

    // Provider success is only the start of validation.
    VerificationReport report = copyVerifier.validate(
        outcome.providerJobRef(),
        manifest.expectedIntegrityRefs(),
        manifest.expectedDataClassification(),
        manifest.destinationAccessPolicyRef()
    );

    operationStore.recordMinimalEvidence(
        job.reference(),
        report.result(),
        report.coverageAndLimitations()
    );

    return report.contentAndAccessVerified()
        ? CopyOperationResult.copiedAndValidated(job.reference())
        : CopyOperationResult.partial(job.reference());
}
```

### Những điều cần bổ sung nếu triển khai thật

1. `VerifiedWorkloadIdentity` và `ApprovedCopyRequest` phải xuất phát từ IAM/approval workflow đáng tin, không phải các trường tự khai.
2. `manifest.sourceVersionRef()` và `destinationRef()` cần **exact resource IDs**, region/account scope và concurrency guards, không chỉ bucket name.
3. `copyAdapter` phải phân biệt **copy job accepted** với **content transferred**, trả trạng thái timeout/partial và không tự fallback sang lưu plaintext.
4. Encryption/key semantics tùy provider: có thể cần `decrypt+reencrypt`, key grant, copy snapshot trước khi reencrypt hoặc phương thức riêng.
5. `expectedIntegrityRefs` cần được tạo/kiểm trên một nguồn đáng tin; digest không thay validation về restore consistency.
6. `copyVerifier` nên kiểm **classification, destination IAM, public access, retention/hold và version**, không chỉ số byte.
7. `copiedAndValidated` **chưa phải RESTORABLE**; cần restore drill và quyền/key recovery thực tế.
8. `operationStore` chỉ chứa opaque refs/decision/result, không full customer payload, bearer links hoặc secret.
9. Cần retry/idempotency, quota/rate limit, cancellation, partial destination cleanup và event ordering.
10. Nếu source/target đổi phiên bản trước khi thực thi, phải revalidate hoặc yêu cầu approval mới; không copy “latest” ngoài manifest.
11. Quyền `DELETE_DESTINATION_COPY` và `RESTORE_AND_SERVE` phải tách khỏi writer identity.
12. Read-only copy worker không thay người có quyền quyết định **record retention**, **geo-policy** hoặc **external disclosure**.

## 28. PostgreSQL: schema minh họa quản trị bản copy giữa vùng

Một hệ thống có thể giữ **metadata về phép sao chép và quyền**, không cần lưu payload. Mẫu SQL sau chưa đầy đủ ràng buộc production và không áp trực tiếp cho một provider.

```sql
CREATE TABLE cross_region_copy_registry (
    copy_ref UUID PRIMARY KEY,
    source_asset_ref TEXT NOT NULL,
    source_version_ref TEXT NOT NULL,
    source_account_ref TEXT NOT NULL,
    source_region_ref TEXT NOT NULL,
    destination_asset_ref TEXT NOT NULL,
    destination_account_ref TEXT NOT NULL,
    destination_region_ref TEXT NOT NULL,
    copy_class TEXT NOT NULL CHECK (
        copy_class IN ('BACKUP','SNAPSHOT','REPLICA',
                       'DERIVED_DATASET','EXPORT')
    ),
    classification_ref TEXT NOT NULL,
    approved_purpose_ref TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    policy_version BIGINT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    encryption_policy_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    copy_state TEXT NOT NULL CHECK (
        copy_state IN ('REQUESTED','REVIEWING','REJECTED',
                       'APPROVED','COPYING','PARTIAL','COPIED',
                       'VALIDATING','VERIFIED_CONTENT',
                       'RESTORE_TEST_PENDING','RESTORABLE',
                       'ACTIVE_WITH_POLICY','EXPIRY_REVIEW','RETAINED',
                       'DECOMMISSION_APPROVED','DELETED_VERIFIED')
    ),
    provider_job_ref TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_verified_at TIMESTAMPTZ
);

CREATE TABLE copy_verification_events (
    event_ref UUID PRIMARY KEY,
    copy_ref UUID NOT NULL
        REFERENCES cross_region_copy_registry(copy_ref),
    verification_kind TEXT NOT NULL,
    target_version_ref TEXT,
    outcome TEXT NOT NULL CHECK (
        outcome IN ('PASS','FAIL','PARTIAL','UNOBSERVABLE')
    ),
    evidence_ref TEXT,
    verified_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX cross_region_copy_by_target
    ON cross_region_copy_registry (
        destination_region_ref, destination_account_ref, copy_state
    );
```

**Giới hạn cần khắc phục:**

- Bảng chưa mô hình hóa tenant-level scope, row-level security, many-to-many source/target versions, hold decision history, policy transitions, billing hoặc ownership transfer.
- Cần index/unique constraint và idempotency dành cho `source/destination/version/job` với semantics thực, không chỉ UUID.
- Nếu hệ provider có copy version nhiều lần, cần relation manifest–versions thay vì ghi đè `source_version_ref`.
- `copy_state` cần **state transition guard và audit**, không để mọi admin tùy ý set `DELETED_VERIFIED`.
- Metadata có thể chứa thông tin khách trong object path; dùng opaque refs hoặc áp access review/retention.
- Việc có row `RESTORABLE` không thay một **restore drill** thực sự theo điều kiện DR.
- Không dùng bảng đăng ký này để tự xóa database/snapshot khi thiếu xác nhận owner/hold/DR dependencies.

### Một query kiểm kê nguồn–đích theo policy

```sql
-- Chỉ đọc copy metadata, không trả payload nguồn.
SELECT
    destination_region_ref,
    copy_class,
    copy_state,
    COUNT(*) AS registered_copies
FROM cross_region_copy_registry
WHERE approved_purpose_ref = :approved_purpose
GROUP BY destination_region_ref, copy_class, copy_state
ORDER BY destination_region_ref, copy_class, copy_state;
```

Báo cáo theo `registered_copies` không chứng minh inventory đã bao phủ **mọi snapshot/replica trong cloud**; phải reconcile với provider inventory/IAM theo quyền và phạm vi được duyệt.

## 29. Idempotency, retries và partial copies

Một copy job có thể **thất bại ở client** nhưng **đã thành công tại provider**. Nếu cứ retry bằng ID mới, vùng B có thể giữ 3 snapshots tương đương mà không owner/retention.

### Nguyên tắc

- Dùng `operation_ref`, exact source version, target account/region/resource và manifest version.
- Khi retry, **query trạng thái provider job trước**, không tự tạo bản sao mới ngay.
- Dùng provider idempotency/conditional write nếu hỗ trợ; nếu không, reconcile bằng manifest và target inventory.
- Nếu copy là nhiều assets, có thể xuất hiện **partial recovery group**: DB snapshot đã đến B nhưng attachment bucket chưa đủ.
- Một partial copy **không tự restorable**; giữ evidence và xử lý/cancel/cleanup theo approved policy.
- Không mở traffic/analytics trên dataset một nửa chỉ vì copy job reporting thành công.
- Khi thay source version, không âm thầm thay `v17` bằng `latest` mà không cập nhật approval/consistency point.
- Destination cleanup có thể gặp immutable lock/hold, cần reason/status chứ không retry xóa bất tận.
- Không để một retry quay lại **ghi plaintext tạm** vào vùng ngoài allowlist.
- Có owner/SLA cho `PARTIAL` và `UNKNOWN`, không tính chúng như copied verified.

### State không đồng nhất giữa các tầng

```text
ORCHESTRATOR:  COPY_REQUESTED
PROVIDER:      TRANSFER_STARTED
DESTINATION:   OBJECT_VERSION_CREATED
VERIFIER:      CONTENT_PARTIAL
RECOVERY:      NOT_TESTED
DELETION:      NOT_APPLICABLE_YET
RESULT:        PARTIAL; do not mark RESTORABLE
```

Sự khác biệt cần được hiển thị, không “chuẩn hóa” thành một boolean `is_success=true`.

## 30. Cost và carbon/operational footprint: tối thiểu hóa có tác động gì?

Bản sao qua region có thể tạo chi phí:

- **Network egress / inter-region transfer** theo chính sách provider.
- **Storage và nhiều version/snapshot**, gồm cả historical objects hoặc incremental dependencies.
- **KMS/key requests** và cryptographic operations.
- **API GET/LIST/PUT, replication workers, log and metadata scans**.
- **Restore drills**, compute/IO tạm, network routing và DR standby.
- **Audit/monitoring/backup metadata**.
- **Data retention quá dài** hoặc orphaned replicas.
- **Failure/retries/backfills** khiến copy trùng và lưu dữ liệu thừa.

### Mô hình suy nghĩ, không phải báo giá

```text
monthly_cross_region_footprint =
    billed_destination_storage_and_versions
  + billed_transfer_and_retries
  + provider_operations_and_key_usage
  + restore_validation_cost
  + monitoring_audit_and_retained_artifacts
```

Không nên chỉ nhân kích thước full backup với số snapshot nếu provider dùng incremental/shared blocks; **chi phí thực tế phải theo billed metrics và loại copy**. Tối ưu cost cần xem **recovery objective và approved retention**, tránh xóa dữ liệu DR bắt buộc để giảm một dashboard chi phí ngắn hạn.

### Lựa chọn giảm dư thừa

- Giảm field trong reporting, không chuyển raw PII ngoài purpose.
- Không nhân bản rebuildable caches/indexes nếu DR plan cho phép rebuild đúng RTO.
- Sử dụng retention tiers theo recovery requirements và dependencies.
- Tránh duplicate retries và shadow exports.
- Đóng bản copy dự án kết thúc sau ownership/hold review.
- Đưa data minimization vào producer/ETL; không tạo rồi xóa file thừa vô hạn.
- Theo dõi growth theo label, record type, tenant và region với metadata vừa đủ.

**Carbon/điện năng** có thể thay đổi theo hạ tầng và provider; không suy một lượng phát thải cụ thể từ số GB được sao chép khi chưa có phương pháp đo phù hợp.

## 31. Negative tests: kiểm soát geo-boundary, quyền, khóa và vòng đời

Kiểm thử với **synthetic records và snapshots**, hạn chế dùng production data thật. Phải đo được **quyền và kết quả thực tế**, không chỉ assert một API trả thành công.

| Tình huống | Input/lỗi giả lập | Kết quả bắt buộc |
| --- | --- | --- |
| **Unapproved region** | Copy Restricted data tới vùng không thuộc allowlist. | Deny trước khi copy và audit reason. |
| **Unknown geographic policy** | Asset có label mới chưa được review. | Require review/deny, không default PUBLIC. |
| **Cross-account role wrong** | Destination là account cá nhân hoặc external tenant lạ. | Deny, không chọn fallback destination. |
| **Misleading region name** | Caller đưa alias thay vì resource region ID đáng tin. | Resolve/validate trusted region, không tin tên tự khai. |
| **Missing owner/purpose** | Snapshot không có owner hoặc justification. | Không auto-copy; queue review. |
| **Incorrect data label** | Source ghi INTERNAL nhưng chứa contact Restricted. | Discovery/owner review, không hạ classification ở B. |
| **Excess analytics fields** | ETL `SELECT *` gồm shipping_phone. | Output allowlist không cho chuyển trường dư. |
| **Tenant isolation** | Operator A cố restore data tenant B. | Deny scoped access và không lộ metadata. |
| **Public ACL at destination** | Copy job tạo object B với external share. | Fail verification, block grant, contain. |
| **Destination key missing** | KMS B unavailable. | Copy fails/partial, không plaintext fallback. |
| **Wrong key scope** | DR identity có thể decrypt mọi tenant. | Least privilege/approval review. |
| **Key destroyed early** | Shared key xóa trước recovery retention. | Không mất recoverability, destructive guard. |
| **Key unusable in DR** | A outage và B không unwrap được. | Restore drill fail, không mark restorable. |
| **Transfer interrupted** | Copy partial bytes hoặc missing objects. | Validate manifest, PARTIAL, no serving. |
| **Provider retry duplicate** | Orchestrator timeout nhưng provider đã tạo copy. | Reconcile/idempotent, không tạo orphan duplicates. |
| **Wrong source version** | Manifest v17 nhưng file đã thành v18. | Expected version guard, không copy latest tùy tiện. |
| **Schema change** | DB thêm cột nhạy cảm mới. | Contract/purpose review trước replicate/reporting. |
| **Multi-asset mismatch** | DB copy T, attachments T−30 phút. | Recovery consistency check fail/flag. |
| **Replication lag** | B chưa nhận deletion D1. | Không trả contact cũ qua read path. |
| **Object delete marker** | Xóa ở A nhưng B giữ old versions. | Báo đúng disposition semantics, cleanup/retention riêng. |
| **Retention mismatch** | Lifecycle B dài hơn chính sách DR. | Drift alert, approved cleanup plan. |
| **Immutable hold** | Worker đòi xóa snapshot đang hold. | Reject destructive delete, owner/legal review. |
| **Orphaned copy** | Project đóng nhưng snapshot B còn. | Inventory owner escalation, not silently retained. |
| **Restore pre-deletion** | Snapshot D0, deletion D1, restore D2. | Reapply ledger before serving B. |
| **Ledger restored stale** | Ledger cũng rollback về D0. | Detect missing post-snapshot decisions, keep gate closed. |
| **Old event replay** | UPSERT v98 đến sau DELETE v100. | Tombstone/version guard ngăn resurrect. |
| **Failover permissions** | Role B rộng hơn A hoặc old ACL từ snapshot. | Access review/gate, no raw serving. |
| **Failback conflict** | A quay lại với writes cũ sau B active. | Authorized merge/ordering, không overwrite deleted state. |
| **Cross-border remote access** | Support ngoài approved processor truy cập B. | Evaluate recipient/location/access, không chỉ bucket region. |
| **Control-plane metadata drift** | Provider audit/log ở vùng khác. | Coverage/geo-policy review, không tuyên bố guaranteed residency. |
| **Log secret leak** | Signed URL/KMS token xuất hiện trong trace. | Reject log content, metadata-only audit. |
| **Hidden Office content** | Export XLSX có hidden sheet PII. | Scan final artifact theo đúng scope. |
| **Snapshot used for dev** | DR copy được mount trong staging. | Deny/isolated exceptional workflow, synthetic default. |
| **Cleanup wrong instance** | Lifecycle nhắm primary thay vì DR copy. | Exact resource/account/region guard. |
| **DR cold standby** | Không có read traffic nên đề nghị delete. | DR owner review giữ nếu cần RPO/RTO. |
| **Unknown provider coverage** | Connector không list snapshots B. | UNKNOWN, không báo zero copies. |
| **Access link expired** | Grant hết hạn nhưng file tồn tại. | Không mark artifact deleted; follow retention. |
| **Restore without validation** | DB khởi động nhưng missing attachments. | Not RESTORABLE until group validation. |
| **Source corruption replicated** | Corruption từ A lan ngay sang B. | Recovery backup/restore path độc lập còn hiệu lực. |
| **Disaster simulation** | Region A unavailable hoàn toàn. | Chạy DR từ B với KMS, IAM, deleted-record gates và RTO thực đo. |

### Bất biến cần bảo vệ

```text
A. Cross-region copies require approved scope, purpose and destination.
B. Classification and restrictions cannot be silently lowered at B.
C. A copy service does not gain blanket decrypt, export and delete powers.
D. Copy completion is not the same as restore-tested recovery readiness.
E. Replication does not automatically replace independent recovery points.
F. Every active serving copy enforces current deletion/restriction decisions.
G. Backup retention and legal holds govern historical recovery copies.
H. No restore exposes records deleted after the recovery snapshot.
I. A destination unknown to inventory is not assumed to contain no data.
J. Copy metadata, telemetry and evidence never require raw customer payloads.
K. Source and destination versions/keys must be checked before approval and use.
L. Decommission cannot remove a needed cold DR asset without review.
M. A failback cannot resurrect stale PII from the previously failed region.
N. Unverified provider states remain PARTIAL/UNKNOWN with an accountable owner.
```

## 32. Tabletop: những câu hỏi khi region A biến mất

Một buổi diễn tập có thể mô phỏng:

1. Region A mất hoàn toàn sau khi backup mới nhất của B được tạo.
2. Dữ liệu trong `shipping_contact` được xóa hợp lệ **sau** recovery point ở B.
3. Key management tại A không khả dụng, DR key B chỉ có grants cho workload cũ.
4. Một migration đã đổi schema ở A nhưng backup metadata B chưa cập nhật.
5. Search index ở B chứa snippets và preview tạo từ dữ liệu đã xóa.
6. DR operator muốn bật API ngay để đạt RTO, nhưng chưa reconcile deletion ledger.
7. `orders` khôi phục nhưng attachments và event offsets chưa thống nhất.
8. Account B có role cấp nhầm `READ_ALL_CUSTOMERS` từ tháng trước.
9. Backup ở B có một object version đang legal hold, không được xóa.
10. Sau failover, A phục hồi và muốn đồng bộ writes từ B để failback.

**Câu hỏi kiểm thử:** Ai quyết định phục vụ ở B; có thể kiểm key/role/geo-policy không cần A không; trạng thái deletion sau snapshot ở đâu; ai xác nhận consistency; có đường tạm chỉ phục vụ aggregate/minimal-data khi source chưa sạch không; làm thế nào failback không resurrect; những phần chưa xác minh sẽ được báo cáo ra sao?

**Tabletop khác integration test:** tabletop kiểm quyền và phối hợp, còn integration/restore drills phải thực sự kiểm copy, decrypt, restore, logs/cursors, source-of-truth và những đường đọc. Dùng synthetic data để tránh tạo rủi ro mới.

## 33. Case study: bản DR ở vùng B chứa nhiều dữ liệu hơn mục đích

**Bối cảnh giả định:** Một nền tảng bán hàng đa tenant có production tại `region-a`, DR account tại `region-b` và một hệ thống báo cáo tại vùng B. Các dữ liệu gồm `orders`, `invoice_records`, `shipment_contacts`, `support_tickets`, object attachments, event/CDC stream, logs và warehouse.

**Yêu cầu nghiệp vụ được duyệt:**

- Khi region A ngừng hoạt động, tổ chức cần khả năng khôi phục **transaction/invoice và attachment thiết yếu** theo RPO/RTO nội bộ.
- Báo cáo ở B chỉ cần **doanh thu theo ngày, vùng và số lượng đơn**, không cần raw contact.
- Một số invoice có hold; contact giao nhận có retention khác invoice.
- Bản backup DR phải mã hóa, tách IAM với account A và không tự cho người dùng thường truy cập.
- Mỗi data copy có owner, policy/exception, deletion path và restore-verification evidence.

### Những gì audit phát hiện

1. Job backup copy được cấu hình A → B và báo thành công hằng ngày, nhưng **chưa có restore drill** kiểm key và attachment dependencies.
2. Dataset BI ở B được tạo từ `SELECT * FROM orders`, bao gồm `delivery_phone` và `delivery_address`.
3. Vùng B có một object bucket chứa exports, ACL cũ cho phép nhóm kỹ thuật rộng hơn vùng A.
4. Một snapshot B có **retention không xác định**; project creator đã rời nhóm.
5. Copy job chỉ dùng một service identity có quyền **đọc source, ghi B, decrypt và delete backups**.
6. Khi A xóa phone theo quyết định D1, analytics B **không xử lý DELETE** do CDC sink chỉ cập nhật khi insert.
7. Một bản DR D0 được restore vào sandbox nhưng không áp **deletion ledger D1**, khiến dữ liệu đã xóa tái xuất hiện.
8. Một file XLSX được tạo ở B có **hidden sheet chứa contact**, dù báo cáo nhìn bề ngoài chỉ có doanh thu.
9. Copy 1 TB dữ liệu báo completed nhưng restore không có object attachments ở cùng checkpoint.
10. Có đề xuất xóa “mọi snapshot B không có access 90 ngày”, vô tình nhắm **cold DR recovery points**.

### Bản đồ dữ liệu

```mermaid
flowchart LR
    O["Order API / fulfilment"] --> DB[("Region A: order DB")]
    DB --> INV[("Invoice records")]
    DB --> DR[("Region B: isolated DR backup")]
    DB --> CDC["CDC / ETL"]
    CDC --> DW[("Region B: analytics raw landing")]
    DW --> REP["Report XLSX / BI exports"]
    O --> ATT[("Region A: attachments")]
    ATT --> BATT[("Region B: recovery attachment copy")]
    DB --> DEL["Deletion + restriction ledger"]
    DEL --> DR
    DEL --> DW
    DR --> REST["Isolated restore + serving gate"]
    BATT --> REST
```

Sơ đồ thể hiện **đường quản trị mong muốn**, không khẳng định mọi kết nối/consumer đã được triển khai đúng; cần đối chiếu provider inventory và data contracts.

### Nhiệm vụ của người học

1. Phân biệt ba mục tiêu **DR backup, read replica và analytics export**; bản nào cần raw rows và bản nào chỉ cần aggregate?
2. Lập **classification/field-purpose matrix** cho invoice, shipping contact, support note và transaction data.
3. Thiết kế **cross-region policy** giới hạn source/destination account, region, data domains, recipients, IAM và key.
4. Chỉ ra vì sao **replication success ≠ recoverability**, cần những test consistency/KMS nào.
5. Đề xuất cách phân tách service identities cho read A, write B, restore và cleanup.
6. Nêu lý do không thể suy **data residency** chỉ từ tên region, và các dữ liệu phụ phải review.
7. Kiểm tra source/target labels và effective ACL ở B; giải quyết tình trạng nhóm kỹ thuật có quyền rộng.
8. Xác định path dữ liệu **phone/address** trong CDC/raw landing/exports/hidden sheet và nơi cần dọn.
9. Đề xuất **field allowlist** cho report doanh thu; cân nhắc nguy cơ tái nhận diện ở nhóm nhỏ.
10. Thiết kế **restore reconciliation** để dữ liệu xóa D1 không được phục vụ khi restore backup D0.
11. Viết lifecycle policy cho backup lịch sử theo DR và tách khỏi live analytics copy.
12. Lập runbook đánh giá **orphaned snapshot** không tự xóa cold DR assets.
13. Định nghĩa copy evidence, `COPIED`, `VERIFIED_CONTENT`, `RESTORABLE` và `SERVING_ALLOWED` khác nhau thế nào.
14. Đề xuất KPI về replication lag, recovery test, IAM drift, unapproved region, data minimization và retention.
15. Thiết kế ít nhất 10 negative tests về geo-policy, keys, stale copy, hidden content, legal hold và failover.

### Hướng giải tham khảo

| Phát hiện | Hướng xử lý | Bằng chứng cần |
| --- | --- | --- |
| BI nhận toàn `orders` | Sửa data contract thành daily aggregate và bỏ contact; xử lý raw landing cũ theo policy. | Output schema, final artifact scan, field minimization test. |
| ACL đích rộng | Thu quyền sai scope ở B, kiểm external/public/grant inherited. | Effective permission test và audit ref, không chỉ ticket status. |
| Snapshot vô chủ | Tìm DR dependency/owner kế nhiệm, retention và hold; chỉ decommission sau review. | Inventory/topology/approval và provider state. |
| Service account quá quyền | Tách read/write/restore/delete, giảm KMS grants và áp JIT/SoD. | Effective IAM/KMS permission tests. |
| Delete D1 không đến BI | Bổ sung CDC delete/tombstone, authoritative ledger, anti-replay và reconcile. | Applied version + query verification. |
| Restore D0 resurrect D1 | Restore isolation, reapply deletion/permission changes, test trước serving. | Ledger cursor, synthetic tests và cutover approval. |
| XLSX hidden sheet | Kiểm final artifact, loại hidden data và xử lý bản chia sẻ cũ. | Scanner/parser report cho worksheet/metadata. |
| Thiếu attachments | Đồng bộ recovery group/checkpoint và sửa copy job, chạy DR drill. | Restore consistency và functional integrity. |
| Không biết key B dùng được | Verify key policy và decrypt/restore tại B khi A unavailable. | Drill dưới scoped DR identity. |
| Copy cost tăng | Loại report raw, giảm retries/duplicate copies và review retention. | Billed usage + copy inventory, không phá RPO/RTO. |

**Kết quả đạt:** Kiến trúc giữ **backup đủ phục hồi và còn nghĩa vụ**, nhưng không để DR trở thành nguồn truy cập PII ngoài purpose; analytics chỉ có output cần thiết; mỗi bản copy có IAM/KMS/retention khác nhau; dữ liệu đã xóa không tái phục vụ khi restore và những bản chưa verify không bị gắn nhãn thành công giả.

## 34. Runbook: ngừng sao chép và xóa bản cross-region không còn cần thiết

Khi một dự án analytics hoặc chính sách DR thay đổi, **xóa bản copy ở B** phải được điều phối khác với xóa một record trong nguồn A.

### Pha A — xác nhận đủ điều kiện

1. Xác định exact `copy_ref`, destination account/region/resource ID, version và owner.
2. Xác định **copy class**: backup recovery, live replica, CDC dataset, export hay test clone.
3. Kiểm **mục đích còn tồn tại**, consumers, hợp đồng, retention và legal/dispute holds.
4. Nếu dùng cho DR/HA, đánh giá **recovery plan, RPO/RTO và khả năng khôi phục thay thế**.
5. Xem bản này có **child replicas, dependent snapshots, object versions, keys hoặc PITR chains** không.
6. Lập danh sách **access grants, links, applications, BI jobs, data pipelines** đang đọc.
7. Chọn approved disposition: delete, restrict, archive, expire theo lịch hay giữ có thời hạn.
8. Ghi approval/change ticket, expected version, operator JIT scope và rollback/availability plan.

### Pha B — chặn tái tạo và loại quyền

1. Ngừng/đổi **producer replication/ETL/export**, nếu không file sẽ xuất hiện lại sau khi xóa.
2. Cut over read traffic hoặc đợi consumers hết phụ thuộc, theo phương án đã thử.
3. Đóng external shares và giảm IAM/KMS grants **theo đúng resource**; tránh hủy shared key có assets hợp lệ.
4. Nếu bản copy cần giữ bằng chứng/hold, **không delete**, chuyển sang restricted retention.
5. Kiểm target identity/version lần nữa ngay trước thao tác xóa có thể hủy.
6. Thực thi qua provider control plane với idempotency; ghi provider job ref và trạng thái trung gian.

### Pha C — xác minh và đóng

1. Đọc provider inventory để xác minh resource/version theo semantics thật: deleted, pending, partial hoặc retained.
2. Kiểm **old versions, snapshots, derived exports, child copies, recovery points và replication slots** nếu liên quan.
3. Xác minh **đường phục vụ/endpoint** không còn cấp quyền ngoài mục đích.
4. Đối chiếu **chi phí còn phát sinh**, nhưng không dùng billing đơn lẻ làm bằng chứng data bị xóa vật lý.
5. Cập nhật data catalog/lineage, owner registry, retention schedule, restore plan và exception history.
6. Ghi **những bản còn giữ hợp lệ hoặc không thể xác minh**, người chịu trách nhiệm, ngày review.
7. Đóng `DELETED_VERIFIED` **chỉ trong phạm vi đã kiểm chứng**, không tự tuyên bố đã xóa mọi nơi.
8. Chạy regression check để producer cũ không recreate region B artifact.

### Không dùng lệnh tổng quát phá hủy

Các ví dụ như `delete-all-snapshots-in-region-b` hoặc `destroy-shared-kms-key` có blast radius lớn và dễ phá DR/retention. Runbook cần **exact resource allowlist, dry-run/impact preview, approval và thứ tự provider-specific**, không cung cấp script có thể xóa hàng loạt vì tên pattern.

## 35. Bài tập thực hành

### Bài tập A — RPO/RTO và thứ tự phục hồi

Một doanh nghiệp cần RPO nội bộ ngắn nhưng chỉ sao chép snapshot mỗi giờ. Có thêm DB replica gần thời gian thực nhưng chưa sao chép file attachments. Hãy đánh giá mục tiêu có đạt không và thiết kế **recovery group test**. **Gợi ý:** tính nhất quán xuyên DB/object/event, restore time, key availability và quyền phục vụ là những phần riêng.

### Bài tập B — Region khác có luôn là chuyển dữ liệu qua biên giới?

Hai regions nằm trong cùng quốc gia theo thông tin nhà cung cấp, nhưng operator ngoài quốc gia có quyền restore và audit/telemetry có nơi lưu khác. Hãy liệt kê những thông tin cần legal/compliance xác minh trước khi kết luận. **Gợi ý:** vị trí payload, metadata, keys, access, hợp đồng, controller/processor và loại dữ liệu.

### Bài tập C — source đã xóa nhưng backup B còn

Một contact đã được xóa theo policy tại A, backup ở B được tạo trước thời điểm xóa vẫn còn field. Có nên xóa mọi backup B ngay? **Gợi ý:** phân biệt serving/live replicas với recovery history, hold/retention và restore reconciliation.

### Bài tập D — role DR có quyền quá rộng

Một service account có thể tạo, đọc, decrypt và xóa backups ở cả A/B. Hãy thiết kế principal, key grants và approval scopes để account bị chiếm không thể xóa đồng thời recovery history hoặc export raw mọi tenant.

### Bài tập E — copy thành công nhưng DR drill thất bại

Snapshot DB B được provider báo success, nhưng restore thất bại vì mất KMS quyền và một attachment object chưa đến. Hãy xác định trạng thái workflow, evidence, root cause, owner và cách tránh tái phát.

### Bài tập F — bản sao vô chủ

Một project đã dừng, còn nhiều versions ở B nhưng owner nghỉ việc. Hãy đề xuất workflow tìm data classification, DR dependencies, retained snapshots, hợp đồng, hold và lựa chọn decommission an toàn; không dựa đơn thuần vào “không có traffic”.

### Câu hỏi nhanh

1. Cross-region copy có luôn là cross-border transfer không?
2. Multi-AZ khác cross-region như thế nào?
3. Replication và backup khác nhau ra sao khi source bị corruption?
4. Vì sao encryption at rest không tự cho phép dùng dữ liệu ngoài purpose?
5. KMS key B có thể bị thiếu dù snapshot B vẫn còn không?
6. `COPY_COMPLETE` khác `RESTORABLE` ở điều gì?
7. RPO và RTO khác nhau thế nào?
8. Vì sao DB và attachments cần recovery checkpoint tương thích?
9. Vì sao retention của B không được mặc định không giới hạn?
10. Delete marker ở A có tự xóa old versions ở B không?
11. Khi nào B phải áp deletion ngay, khi nào là restore reconciliation?
12. Vì sao read replica B lag là vấn đề nếu A vừa xóa PII?
13. Sau failover, dữ liệu đã xóa có thể hồi sinh bằng đường nào?
14. Vì sao data residency không chỉ là bucket location?
15. Một job copy retry sai có thể tạo thêm chi phí và PII như thế nào?
16. Vì sao metadata inventory/audit cũng cần classification?
17. Liên hệ giữa `SELECT *` và việc vượt data minimization khi copy analytics?
18. Vì sao xóa orphaned snapshot phải xét cold standby/DR?
19. Link hết hạn và bản file đã tải về có cùng lifecycle không?
20. Làm thế nào chứng minh đã decommission đúng bản copy mà không xóa primary?

**Gợi ý tổng quát:** Mọi câu trả lời nên chỉ ra **data purpose, source/target geography, category/label, identity/key boundary, recovery need, deletion/retention path, evidence và unknowns**.

## 36. Anti-pattern trong cross-region copy

**“Chọn region B là đủ tuân thủ data residency.”** Phải xét processing/remote access, metadata, logs, key policies và nghĩa vụ áp dụng; region không tự là chứng nhận pháp lý.

**“Đã bật encryption nên cứ copy mọi field.”** Encryption không hợp thức hóa thu thập, lưu hoặc chia sẻ ngoài purpose.

**“Bật replication là có backup độc lập.”** Sai xóa/corruption có thể lan theo luồng; cần recovery points và khả năng phục hồi đã kiểm chứng.

**“Provider báo copy success nghĩa là DR chắc chắn chạy.”** Snapshot có thể thiếu keys, attachments hoặc schema/consistency dependencies.

**“Multi-AZ là cross-region.”** Các khái niệm thuộc miền lỗi khác nhau theo định nghĩa nhà cung cấp.

**“Read-only ở vùng B không thể rò PII.”** SELECT/restore/export có thể lộ dữ liệu nếu IAM hoặc API quá rộng.

**“Tất cả backup B phải giữ vô hạn để an toàn.”** Tăng retention risk, chi phí và số bản copy vô chủ.

**“Hễ source xóa thì phải xóa mọi immutable DR snapshot ngay.”** Có thể phá recovery chain và hold; cần provider-aware retention cùng restore gate.

**“Đã xóa trên A là không thể đọc từ B.”** Replica B có thể lag, copy độc lập hoặc backup cũ.

**“Có event delete thì mọi consumer đã áp.”** CDC, index, warehouse và cache có ack/semantics riêng.

**“Region B dùng chung source key nên khi A outage vẫn decrypt được.”** Cần kiểm key policy và khả năng phục hồi thực tế.

**“Hủy shared key là cách xóa một khách.”** Key có thể bảo vệ nhiều hồ sơ hợp lệ và có backup/escrow.

**“Link tải hết hạn đồng nghĩa artifact đã xóa.”** File/version/snapshots hoặc bản người nhận đã tải vẫn tồn tại.

**“Một source version bất kỳ cũng đủ DR.”** Database, object và event checkpoint có thể khác nhau, phá dữ liệu nghiệp vụ.

**“Không có traffic 90 ngày thì xóa read replica.”** Cold DR standby có thể không dùng tới khi thảm họa xảy ra.

**“Chỉ cần copy dữ liệu, IAM/label sẽ tự giống nguồn.”** Target trust boundary và effective permissions phải được xác minh độc lập.

**“Retry copy với ID mới cho chắc.”** Có thể tạo nhiều versions không owner/retention.

**“DLP không báo gì nghĩa là không có PII ở B.”** Connector có thể không scan target hoặc không decrypt được.

**“Không cần kiểm final export vì source đã gắn nhãn.”** Hidden worksheets, PDF/OCR, logs và output transformations có thể thêm dữ liệu.

**“Restore DB xong mở API ngay.”** Cần deletion/restriction ledger, grants, key, schema, cache và recovery-group checks.

**“Bản copy mới ở B không cần policy deletion riêng.”** Cần retention, exception, owner và khả năng xử lý toàn lifecycle.

**“Xóa snapshot trước để tiết kiệm phí rồi đánh giá DR sau.”** Không nên đánh đổi availability và nghĩa vụ giữ khi chưa review dependencies.

## 37. Checklist triển khai Cross-region copy

- [ ] Mục đích sao chép được duyệt: DR, availability, backup, report hoặc archive cụ thể.
- [ ] Đã phân biệt cross-region, cross-AZ và cross-border/data residency.
- [ ] Có inventory/owner cho source–destination asset, account, region, tenant, version và copy class.
- [ ] Có approved geo-boundary/purpose/data category policy theo nguồn có thẩm quyền.
- [ ] Không cho caller tự khai `approved=true`, label, region hoặc destination để bypass.
- [ ] Đã xác định data plane, control plane, metadata, logs, telemetry, keys và remote access liên quan.
- [ ] Đã đánh giá recipient/processor/contract theo yêu cầu đang áp dụng; không suy pháp lý từ region name.
- [ ] Đã phân loại nguồn và kiểm schema/field/record types cần chuyển.
- [ ] Đã tối thiểu hóa output analytics; không chuyển raw phone/address chỉ vì có trong source.
- [ ] Với DR, scope được review để không phá consistency và khả năng khôi phục.
- [ ] Nguồn–đích có IAM role/resource conditions riêng, service identity ít quyền, separation of duties.
- [ ] Phân biệt quyền copy, decrypt, restore, view raw, export, modify retention và delete.
- [ ] Destination mặc định private, không tạo public ACL hoặc unauthenticated link.
- [ ] TLS/transport và encryption at rest/backup có cấu hình đúng theo service, key policy và region.
- [ ] Key tại vùng B có thể được sử dụng khi vùng A outage theo restore runbook đã kiểm thử.
- [ ] Không dùng plaintext temp/file staging ngoài boundary được duyệt.
- [ ] Copy manifest giữ exact source/target version, recovery group và consistency checkpoint.
- [ ] Checksum/integrity verification không bị nhầm với functional restore validation.
- [ ] RPO/RTO và replication lag được đo theo hệ thống và phụ thuộc DB/object/event.
- [ ] Object versioning, delete markers, source preexisting objects và copy backfill được kiểm tra thực tế.
- [ ] Physical/logical replication hoặc CDC có thể xử lý UPDATE/DELETE theo chính sách khi B đang serving.
- [ ] Read fences hoặc restriction bảo vệ dữ liệu nhạy cảm khi region B lag.
- [ ] Backup lịch sử giữ theo recovery retention/hold, không tự đưa raw record cũ vào serving.
- [ ] Restore reconciliation áp post-snapshot deletion/permission/label changes trước khi cutover.
- [ ] Deletion ledger có durability/recovery ngoài rollback cùng recovery point.
- [ ] Analytics/warehouse/raw landing/search/cache/preview/export có lifecycle và owner riêng.
- [ ] Record type và field retention phân biệt contact, invoice, support, logs và export artifacts.
- [ ] Các object/snapshot versions cũ và retained legal hold được review đúng scope.
- [ ] Non-production ưu tiên synthetic; không dùng DR backup raw làm test data mặc định.
- [ ] Copy job dùng idempotency/expected version, retry không tạo shadow duplicates.
- [ ] Partial copies được theo dõi, không đánh dấu RESTORABLE khi chưa đủ manifest/keys/validation.
- [ ] Có DR drill kiểm actual restore, application consistency, access controls và việc không resurrect dữ liệu.
- [ ] Failover/failback có guard chống split-brain, stale writes và policy drift.
- [ ] Có cảnh báo unapproved region/account, public ACL, overprivileged IAM/KMS, copy lag và schema drift.
- [ ] Có inventory reconciliation để phát hiện orphaned snapshots/replicas/exports.
- [ ] Lifecycle cleanup xét DR dependencies, immutable snapshots, holds và key scopes trước delete.
- [ ] Decommission chỉ đúng destination resource/account/region/version, không nhắm primary nhầm.
- [ ] Verify decommission qua provider inventory, endpoints, versions, child copies và residual backups.
- [ ] Cost review dựa trên actual billed usage, không đánh đổi RPO/RTO hoặc retention hợp lệ.
- [ ] Audit/finding giữ metadata/opaque refs, không raw PII, bearer URL, secret hoặc key material.
- [ ] Negative tests bao phủ wrong destination, missing key, partial copy, stale delete, restore, permissions và drift.
- [ ] Đã chỉ định owner cho PARTIAL/UNKNOWN/unobservable copies, có SLA và hành động tiếp theo.
- [ ] Tuyên bố hoàn tất có scope rõ, không nói “mọi nơi đã xóa” khi vẫn còn copies/backup/recipient không kiểm chứng.
- [ ] Bài viết/cấu hình đã được hoàn tất bước kỹ thuật không tự thay phê duyệt pháp lý hay Content QA ở quy trình khác.

## 38. Tổng kết

**Cross-region copy** là một quyết định **sao chép và xử lý dữ liệu có phạm vi**, đồng thời là một **phương án phục hồi và tăng khả dụng**. Nó phải được thiết kế cùng **classification, data minimization, approved region/account boundary, IAM, key management, encryption, consistency, RPO/RTO, lifecycle, deletion/hold và data lineage**. Không nên biến vùng đích thành một kho raw PII chỉ vì storage copy dễ bật và chi phí được xem là chấp nhận được.

Một chương trình vận hành tốt phân biệt **source commit, copy accepted, content verified, restore tested, serving permitted và disposition verified**. Bản đang phục vụ cần nhận những thay đổi quyền/xóa phù hợp; bản backup lịch sử có retention/hold riêng nhưng **không được tái phục vụ dữ liệu đã xóa** khi restore. Việc dọn bản sao hết mục đích phải kiểm phụ thuộc DR, versions, keys, IAM và account/region trước thao tác hủy.

**Mục tiêu cuối không phải “tạo càng nhiều bản sao vùng xa càng an toàn”**, mà là **chỉ tạo đúng bản copy phục vụ nhu cầu đã duyệt, tại nơi được phép, chứa lượng dữ liệu vừa đủ, có khả năng khôi phục thực sự, được bảo vệ và xóa theo vòng đời rõ ràng, đồng thời công bố trung thực những phần đã kiểm chứng và những phần còn chưa thể xác minh**.







