# Delete backup – Xóa bản sao lưu an toàn, có thể kiểm chứng và không làm hồi sinh dữ liệu

**Delete backup (xóa bản sao lưu)** là việc thực hiện **disposition đối với những bản dữ liệu được tạo nhằm phục hồi**, chẳng hạn backup database, snapshot volume, object versions, archive, bản lưu ngoài vùng chính, bản sao dự phòng tại region khác hoặc các bản sao lưu của ứng dụng SaaS. Mục đích là **không giữ các bản sao lưu lâu hơn mức được phê duyệt**, giảm số nơi có thể truy cập dữ liệu nhạy cảm, đồng thời **không xóa nhầm khả năng phục hồi cần thiết** hoặc làm vi phạm điều kiện giữ hồ sơ hợp lệ.

Giả sử khách hàng yêu cầu xóa thông tin khỏi một ứng dụng bán hàng. Bản ghi nguồn được xóa hợp lệ, nhưng đêm trước database đã được backup. Một tháng sau, đội vận hành phục hồi từ backup cũ để xử lý sự cố. Nếu hệ thống mở dịch vụ ngay sau restore mà **không áp lại quyết định xóa và các ràng buộc hiện hành**, hồ sơ đã xóa có thể xuất hiện trở lại. Ngược lại, nếu lập tức xóa **toàn bộ** bản sao lưu vì một khách hàng, tổ chức có thể đánh mất nhiều hồ sơ phải giữ hoặc khả năng phục hồi trước thảm họa.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chương **Data deletion**, bài **Delete backup** kết nối quyết định xóa với **kiểm kê, phân loại nhạy cảm, tối thiểu hóa dữ liệu, mục đích lưu giữ, masking, retention, quyền truy cập, bản sao, dữ liệu kiểm thử, log và hiệu lực của việc xóa trong toàn bộ vòng đời**. Bài đặt trọng tâm vào một nguyên tắc: **không thể chứng minh đã xóa dữ liệu nếu không biết còn những bản sao nào và chúng có thể được khôi phục hoặc đọc bằng đường nào**.

> **Nguyên tắc trung tâm:** tách ba câu hỏi: **(1) bản backup có đủ điều kiện bị hủy không; (2) một bản ghi cụ thể trong backup có thể và cần được xử lý thế nào; (3) nếu backup còn được giữ, restore có bảo đảm quyết định xóa hiện hành không bị đảo ngược không?** Mỗi câu trả lời cần policy, owner, bằng chứng và trạng thái thực thi cụ thể. Không đồng nhất “đã lập lịch xóa”, “không còn quyền truy cập”, “đã xóa phiên bản hiện hành” và “mọi bản có thể đọc đã bị hủy”.

## 1. Vì sao backup là phạm vi đặc biệt của data deletion?

Backup được tạo để giữ trạng thái cũ, nên có thể **mang theo dữ liệu trước một lần cập nhật hoặc xóa**. Việc backup đúng mục tiêu khôi phục có thể mâu thuẫn với mong muốn loại bỏ dữ liệu khỏi mọi nơi ngay tức thì. Thiết kế đúng phải quản trị cả hai yêu cầu, không mặc định một phía luôn thắng.

| Thuộc tính của backup | Hệ quả đối với xóa |
| --- | --- |
| **Point-in-time copy** | Có thể chứa dữ liệu đã xóa ở source sau thời điểm chụp. |
| **Đóng gói nhiều bản ghi** | Xóa một cá nhân không đồng nghĩa có thể xóa một file mà không ảnh hưởng người khác. |
| **Full + incremental chain** | Xóa một phần của chuỗi có thể làm nhiều điểm restore không hợp lệ. |
| **Immutable/WORM** | Có thể không thể sửa/xóa vật lý trước thời hạn khóa; cần giới hạn access và lifecycle được phê duyệt. |
| **Copy sang region/account khác** | Delete ở primary repository không tự xóa offsite/DR copies. |
| **Object versioning và replication** | Có noncurrent versions, delete markers, delayed replication, bản sao chưa đồng bộ. |
| **TDE hoặc envelope encryption** | Ciphertext vẫn có thể đọc nếu key/grants còn; hủy key sai phạm vi có thể phá dữ liệu hợp lệ. |
| **Retention và legal hold riêng** | Bản backup có thể có nghĩa vụ giữ/hạn chế xóa khác dữ liệu live. |
| **Restore vào môi trường cách ly** | Bản ghi đã xóa có thể quay lại nếu không reapply decisions trước khi đưa vào sử dụng. |

**Backup không phải khu vực miễn trừ quản trị dữ liệu.** Mỗi chính sách phải xác định lý do giữ, thời hạn/trigger, người có quyền restore, bản sao nào tồn tại và cơ chế xử lý khi dữ liệu hết điều kiện lưu. Đồng thời không tự khẳng định một nghĩa vụ pháp lý hay thời hạn xóa cố định áp dụng cho mọi quốc gia và loại dữ liệu.

## 2. Phân biệt xóa một backup với xóa dữ liệu nằm trong backup

| Khái niệm | Đối tượng tác động | Tác động thực |
| --- | --- | --- |
| **Delete backup set** | Một tập full/differential/incremental được xác định | Có thể mất một hoặc nhiều restore points; cần kiểm tra phụ thuộc. |
| **Expire backup** | Thời hạn truy cập/lifecycle của bản backup | Đánh dấu đủ điều kiện xử lý; không chứng minh bytes đã bị xóa. |
| **Physical deletion** | File/object/volume/version trong repository | Loại bỏ vật lưu cụ thể theo khả năng nền tảng; có thể có bản sao khác. |
| **Logical deletion / tombstone** | Metadata đánh dấu bản ghi đã xóa hoặc không được phục vụ | Hỗ trợ chặn hồi sinh sau restore; dữ liệu có thể còn trong bản backup cũ. |
| **Selective record removal** | Bản ghi cụ thể bên trong backup | Có thể không được định dạng backup hỗ trợ; cần xem khả năng reconstruct/rebase. |
| **Crypto-erasure** | Khóa không thể thay thế để giải mã dữ liệu | Có thể làm ciphertext không đọc được theo các giả định; không tự xử lý bản plaintext hay khóa khác. |
| **Revoke restore/read permission** | Principal, role, KMS grant hoặc link | Giảm khả năng đọc mới, không hủy bytes hoặc bản đã giải mã. |
| **Backup rotation/aging out** | Tập lưu theo retention schedule | Xử lý theo chu kỳ, phụ thuộc bản sao và trạng thái hold. |
| **Reapply deletion after restore** | Dữ liệu phục hồi từ thời điểm cũ | Chặn record đã xóa xuất hiện lại trong môi trường hoạt động. |

Ví dụ, một object store hỗ trợ versioning có thể tạo **delete marker** khi xóa tên object: bản current không hiển thị như trước, nhưng **noncurrent versions có thể vẫn tồn tại và truy cập được bằng version ID**. Do đó “Delete API trả success” chưa đủ chứng minh mọi phiên bản đã được xử lý.

## 3. Threat model: dữ liệu backup có thể lộ qua đường nào?

Một chương trình Delete backup cần bảo vệ đồng thời **confidentiality, integrity, availability** và ranh giới xử lý dữ liệu.

| Tình huống | Nguy cơ | Điều cần đánh giá |
| --- | --- | --- |
| Repository backup bị lộ quyền read | File chứa dữ liệu thô số lượng lớn | IAM, KMS, object ACL, vùng lưu, key ownership. |
| Người vận hành restore vào test | Dữ liệu production quay lại môi trường ít bảo vệ | Restore approval, isolation, masking/synthetic, log hygiene. |
| Snapshot đã hết hạn nhưng không xóa | Dữ liệu giữ quá lâu, nhiều bản ngoài inventory | Catalog, retention eligibility, cleanup reconciliation. |
| Một bản ghi đã bị xóa được khôi phục | Trái quyết định xóa hiện hành hoặc hạn chế xử lý | Deletion ledger, tombstone và restore gate. |
| Attacker xóa hàng loạt backup | Mất khả năng khôi phục, làm trầm trọng ransomware | Separation of duties, immutability phù hợp, protected recovery. |
| Operator xóa sai incremental chain | Không thể phục hồi tới các thời điểm cần thiết | Backup dependency graph và thử restore. |
| Hủy KEK dùng chung để xóa một record | Mất khả năng đọc cả dữ liệu phải giữ | Key-scope inventory, hold/retention dependency. |
| Backup được copy sang đối tác/region khác | Primary delete không chạm copy ngoài scope | Copy lineage, recipient contracts, regional inventory. |
| Bản restore chứa credentials cũ | Khôi phục quyền/secret đã bị thu hồi | Secret rotation, ACL/label/decision reconciliation. |

**“Không ai có quyền xem backup”** không phải bằng chứng đã xóa; quyền quản trị có thể thay đổi, vật liệu khóa có thể tồn tại, restore service có thể cấp plaintext. Ngược lại, **xóa backup ngay lập tức** có thể tự tạo rủi ro nghiêm trọng khi một sự cố cần recovery.

## 4. Data inventory bắt buộc cho deletion trong backup

Không thể xác nhận phạm vi xóa nếu danh sách backup chỉ là tên file và ngày tạo. Cần catalog liên kết **bản nguồn, record class, phiên bản, vùng lưu, key, retention và khả năng restore**.

### Thuộc tính catalog nên có

- **backupSetRef/backupArtifactRef:** định danh ổn định của tập và từng artifact.
- **sourceSystemRef/sourceDatasetRef:** SoR, database, bucket, tenant hoặc service đã tạo.
- **backupType:** full, differential, incremental, log backup, snapshot, PITR segment, archive.
- **createdAt, coverageStart, coverageEnd:** thời điểm và khoảng dữ liệu/restore point.
- **chainDependencies:** backup parent/base, transaction log range, required restore order.
- **storageLocationRef/region/account:** primary, DR, offsite, vendor hoặc cold tier.
- **objectGeneration/version:** các bản vật lý có thể phải xử lý độc lập.
- **encryptionKeyRef/keyVersion/cryptoScope:** loại key và các object phụ thuộc vào key.
- **classification/recordClass:** mức nhạy cảm, loại hồ sơ và các ràng buộc tương ứng.
- **retentionPolicyRef/eligibleAfter:** quy tắc và thời điểm có thể đánh giá disposal.
- **legalHoldRefs/exceptionRefs:** hạn chế hiện hành, người cấp và thời điểm xem xét.
- **restoreCapabilityState:** có thể restore tới đâu, kiểm thử khôi phục mới nhất.
- **copyLineageRef:** bản đã replicate, export, download, vendored, media offline.
- **custodian/owner/approvalRefs:** trách nhiệm và quyết định.
- **deletionState/evidenceRef:** kết quả từng nơi, không chỉ trạng thái “đã yêu cầu”.

**Backup catalog cũng có thể chứa thông tin liên kết tới cá nhân hoặc secret trong đường dẫn**. Dùng opaque references, quyền tối thiểu và thời hạn riêng; không đưa plaintext vào catalog để hỗ trợ search.

## 5. Phân biệt backup, replication, archive và export

| Kiểu bản sao | Mục đích chính | Khi thực hiện deletion cần lưu ý |
| --- | --- | --- |
| **Backup** | Phục hồi sau lỗi hoặc mất dữ liệu | Restore points, retention, chain, immutability. |
| **Replica/DR mirror** | Sẵn sàng/phục hồi nhanh | Replication có thể đưa cả deletion sang hoặc không, tùy thiết kế; cần kiểm chứng. |
| **Archive** | Giữ hồ sơ ít truy cập theo recordkeeping | Có thể có nghĩa vụ lưu riêng, thường không được xử lý như backup ngắn hạn. |
| **Export CSV/SQL dump** | Chuyển giao/nhập dữ liệu cho tác vụ | Có thể là plaintext và không được quản trị bởi backup scheduler. |
| **Snapshot** | Chụp trạng thái volume/object/DB tại thời điểm | Cơ chế copy-on-write và references có thể ảnh hưởng thời điểm giải phóng bytes. |
| **Object noncurrent version** | Lịch sử version của object | Xóa tên object chưa chắc xóa phiên bản cũ. |
| **Log/PITR segment** | Khôi phục theo chuỗi transaction/time | Có thể giữ lại giá trị đã xóa trước khi bị overwrite; phụ thuộc recovery window. |
| **Test fixture/QA restore** | Phục vụ kiểm thử | Không được coi là backup chính thức nhưng vẫn là bản copy phải xóa/quản trị. |

Một **file SQL dump được tải xuống laptop** có thể nằm ngoài backup catalog của hệ thống. Vì thế **copy lineage cần bao gồm cả exports, test restores, incident artifacts và side channels**, không chỉ những job do backup software tạo.

### System of Record vẫn là nguồn xác định quyết định xóa

Nếu record trong SoR đã hết purpose hoặc có yêu cầu xóa hợp lệ, phải xác định **record class, trigger, hold và quyết định có thẩm quyền** tại SoR. Backup không nên tự tạo một quyết định “khách hàng được phép lưu tiếp” chỉ vì nó chứa dữ liệu ở thời điểm trước đó.

## 6. Retention policy: eligibility không phải thao tác xóa tức thì

Một backup hết hạn theo lịch có thể **đủ điều kiện đưa vào quá trình deletion** nhưng vẫn còn kiểm tra phụ thuộc, restore objectives, hold hoặc bản copy.

| Điều kiện | Câu hỏi xác minh |
| --- | --- |
| **Purpose** | Backup còn phục vụ recovery/recordkeeping đã được duyệt không? |
| **Retention trigger** | Tính từ khi tạo, sự kiện nghiệp vụ hay mốc đặc thù nào? |
| **Retention schedule** | Khi nào backup đủ điều kiện xem xét xóa; chính sách version nào? |
| **Legal/regulatory hold** | Có hold hợp lệ ngăn disposition cho scope liên quan không? |
| **Disaster recovery objectives** | Xóa backup có phá yêu cầu khôi phục đang có hiệu lực? |
| **Chain dependencies** | Backup còn là base bắt buộc cho điểm restore khác không? |
| **Alternate copies** | Còn region, account, media, vendor hoặc version khác không? |
| **Exceptions** | Có quyết định giữ đặc biệt với owner/expiry/review hay không? |
| **Deletion method** | Nền tảng hỗ trợ xóa vật lý, lifecycle expiration hay chỉ archive? |
| **Evidence** | Cách xác minh trạng thái cuối ở từng bản thực tế? |

**Retention không chỉ là TTL cấu hình trong object store.** TTL có thể dựa ngày tạo object, trong khi record class có trigger từ khi hồ sơ hoàn tất hoặc nghĩa vụ kết thúc. Cần map đúng thời điểm từ rule có thẩm quyền, không tự kéo dài vô hạn mỗi lần backup được copy sang nơi mới.

### Ví dụ kiểm tra trước khi quyết định

~~~text
backupSet = support-db-full-2026-10-01
scheduledEligibility = 2026-11-01
hasActiveHold = true
requiredByUnexpiredIncrementalChain = false

Kết quả:
  đủ hạn theo lịch: có
  được phép xóa ngay: không
  reasonCode: ACTIVE_HOLD
  nextAction: review scope và owner hold
~~~

Không tự ý bỏ qua hold để “đảm bảo xóa đúng hạn”. Nhưng cũng không chấp nhận hold mơ hồ không có owner hoặc không được xem xét theo quy trình, khiến các bản sao giữ mãi.

## 7. Legal hold và nghĩa vụ giữ phải được xác minh theo phạm vi

**Legal hold** là ràng buộc bảo toàn dữ liệu trong một phạm vi/hoàn cảnh cụ thể. Không được mặc định mọi dữ liệu trong toàn bộ backup đều phải giữ mãi chỉ vì một trường hợp có hold; cũng không được xóa một bản sao có chứa dữ liệu thuộc hold hợp lệ mà không đánh giá tác động.

### Ma trận quyết định

| Trạng thái | Cách tiếp cận |
| --- | --- |
| Không có hold, hết retention và không còn dependency | Candidate để delete theo quy trình. |
| Hold áp cho một số record trong backup chung | Đánh giá khả năng tách, scope của backup và phương án giữ an toàn; không xóa bừa. |
| Hold áp toàn bộ backup set | Chặn deletion vật lý tới khi có quyết định được phép. |
| Hold hết hiệu lực | Re-evaluate retention/dependencies; không tự mặc định giữ vĩnh viễn. |
| Record source đã bị xóa hợp lệ nhưng backup có hold khác | Giới hạn access/use; đối soát yêu cầu xóa với nghĩa vụ giữ theo thẩm quyền. |
| Có thông báo “hold” không rõ nguồn | Không tự coi là phê duyệt bất biến; kiểm tra authority và xử lý UNKNOWN theo quy trình. |

**Bài học kiến trúc:** retention/hold là **quy tắc xử lý dữ liệu** cần provenance, phạm vi, approval và audit. Không phải một flag do bất kỳ người dùng API nào có thể đặt để vô hiệu hóa mọi deletion.

## 8. Full, incremental, differential và transaction-log backups

### Phân biệt cơ chế phụ thuộc

| Loại | Ý nghĩa thực tế | Tác động nếu xóa |
| --- | --- | --- |
| **Full backup** | Bản cơ sở cho một hoặc nhiều chuỗi | Xóa có thể làm mất mọi restore point phụ thuộc. |
| **Differential backup** | Thay đổi so với full base theo sản phẩm | Thường cần full base tương ứng khi restore. |
| **Incremental backup** | Thay đổi so với backup trước/trạng thái tham chiếu | Có thể cần nhiều mắt xích; thiếu một đoạn làm chuỗi không đủ. |
| **Transaction/WAL log backup** | Chuỗi log cho PITR | Có thể mất khả năng khôi phục tới một khoảng thời gian. |
| **Synthetic full/merged backup** | Tập tái cấu trúc từ các block hoặc backup cũ | Cần xác minh hợp lệ trước khi xóa bản gốc. |
| **Snapshot theo block** | Một số blocks được chia sẻ/copy-on-write | Xóa snapshot có thể chưa giải phóng mọi block hoặc làm thay đổi reference graph. |

### Sơ đồ phụ thuộc

~~~mermaid
flowchart LR
    F0["Full backup F0"] --> I1["Incremental I1"]
    I1 --> I2["Incremental I2"]
    I2 --> I3["Incremental I3"]
    F0 --> D2["Differential D2"]
    D2 --> R2["Restore point R2"]
    I3 --> R3["Restore point R3"]
    F0 --> R1["Restore point R1"]
~~~

Đây là ví dụ khái niệm; thuật toán backup cụ thể có thể khác. Nếu I2 bị xóa nhưng R3 cần I2, **R3 có thể không còn khôi phục được**. Nếu F0 bị xóa nhưng cả I3 và D2 phụ thuộc F0, nhiều restore points mất hiệu lực.

**Không xóa từng file chỉ vì chúng cũ hơn N ngày** nếu backup chain vẫn cần. Sử dụng dependency graph của công cụ backup và **thử restore** theo yêu cầu, thay vì chỉ kiểm tra thao tác delete trả mã thành công.

## 9. Xóa backup set so với selective record deletion

### Xóa cả backup set

Phù hợp khi toàn bộ set đã hết mục đích/retention, không thuộc hold và không còn dependency ảnh hưởng restore. Tác vụ có thể xóa **từng artifact, object version, replica hoặc media** theo manifest.

### Xóa riêng một cá nhân/record nằm trong backup

Thường khó hơn vì backup được đóng gói và nén; dữ liệu một cá nhân có thể xuất hiện trong nhiều pages, transaction logs, indexes, versions và bản dẫn xuất. **Không phải backup engine nào cũng hỗ trợ xóa chọn lọc một record mà vẫn giữ khả năng restore.**

Các hướng xử lý cần đánh giá:

1. **Không tạo raw bản sao thừa từ đầu:** tối thiểu hóa collection và retention để giảm dữ liệu đi vào backup.
2. **Selective purge natively supported:** nếu engine có cơ chế được chứng minh, cần xác minh integrity và khôi phục.
3. **Rebuild/sanitize backup:** khôi phục ở vùng cách ly, áp deletion/masking được phê duyệt, tạo backup thay thế, xác minh rồi mới cân nhắc dispose bản cũ; chi phí và rủi ro cao.
4. **Retention aging out:** giữ bản cũ trong phạm vi backup ngắn, cách ly quyền, tự động hết hạn khi được phép; tránh sử dụng phục hồi trực tiếp.
5. **Cryptographic erasure theo scope đủ hẹp:** chỉ khi có key dependency riêng và không còn alternate copies/plaintext; không coi là giải pháp mặc định.
6. **Restore-time deletion reapplication:** ngăn record đã xóa tái xuất hiện khi backup cũ vẫn phải tồn tại để phục hồi.

**Không thể chỉ sửa một file binary backup bằng regex/SQL DELETE** rồi giả định checksum và recovery chain còn hợp lệ. Cần sản phẩm/định dạng hỗ trợ, quy trình kiểm thử và bảo đảm không làm tổn hại các record khác.

## 10. Data deletion ledger, tombstone và suppression rule

Khi dữ liệu live được xóa hợp lệ nhưng backup cũ còn được giữ, hệ thống cần **biết những quyết định xóa nào phải được áp lại sau restore**. Có thể dùng **deletion ledger** hoặc các sự kiện xóa có version/timestamp và scope; chúng phải được quản trị để không trở thành một hồ sơ cá nhân mới quá rộng.

### Các thuộc tính nên ghi

| Thuộc tính | Vì sao cần |
| --- | --- |
| **deletionRequestRef** | Tham chiếu yêu cầu/decision đã được xác minh. |
| **subjectScopeRef / recordRefs** | Phạm vi tài sản cần xử lý; ưu tiên opaque ID và nguyên tắc tối thiểu. |
| **dataCategory / recordClass** | Quyết định có thể khác nhau giữa contact data và transaction records. |
| **decisionRef + policyVersion** | Cơ sở xử lý, người có thẩm quyền và rule tại thời điểm phê duyệt. |
| **effectiveAt / sourceRevision** | Đối chiếu trạng thái backup cũ và các thay đổi sau snapshot. |
| **action / purpose restrictions** | Delete, restrict-use, suppress, anonymize hoặc giữ có hạn theo nghĩa vụ. |
| **exception/hold refs** | Quyết định nào không áp dụng hoặc bị trì hoãn hợp lệ. |
| **copyLineageRef** | Bản sao/recipient nào cần xử lý hoặc đánh giá. |
| **propagationState** | Trạng thái áp quyết định ở từng đích. |
| **evidenceRefs** | Bằng chứng thực hiện và kiểm chứng. |

### Sự kiện minh họa

~~~json
{
  "deletionDecisionRef": "dd-opaque-208",
  "subjectScopeRef": "subject-opaque-17",
  "recordClassRef": "SUPPORT_CONTACT_DETAIL",
  "sourceSystemRef": "support-service",
  "sourceRevision": 53,
  "effectiveAt": "2026-11-30T08:00:00Z",
  "decision": "DELETE_WHEN_ELIGIBLE",
  "policyRef": "CONTACT_DISPOSITION@3.0",
  "legalHoldScopeRef": null,
  "lineageRef": "support-contact-copies",
  "restoreReapplyRequired": true
}
~~~

**Ledger là dữ liệu có thể liên kết tới cá nhân**. Không ghi tên, email hoặc số điện thoại chỉ để dễ search. Ledger cần access/retention và cơ chế toàn vẹn riêng; **không xóa ledger sớm đến mức mất khả năng chống hồi sinh dữ liệu** nhưng cũng không giữ vô hạn nếu không còn nhiệm vụ/điều kiện hợp lệ.

### Tombstone không phải vật lý xóa bytes

Một **tombstone** có thể đánh dấu record đã bị xóa hoặc không được phục vụ. Nó giúp query/replication/restore nhận biết trạng thái, nhưng **bản backup vẫn có thể chứa plaintext cũ**. Đừng báo “backup physical deletion = PASS” chỉ dựa vào sự tồn tại của tombstone.

## 11. Restore reconciliation: tránh hồi sinh dữ liệu đã xóa

Khi restore từ snapshot cũ, cần khôi phục **tính đúng nghiệp vụ hiện hành**, không chỉ tính toàn vẹn vật lý của database thời điểm backup.

### Quy trình an toàn

~~~mermaid
flowchart TD
    A["Recovery request + approval"] --> B["Restore backup vào isolated environment"]
    B --> C["Verify integrity, key access và backup chain"]
    C --> D["Load trusted deletion/hold/correction ledger"]
    D --> E["Compare snapshot cutoff với current decisions"]
    E --> F["Reapply eligible deletions + restrictions"]
    F --> G["Reapply ACL, labels, secrets, account state"]
    G --> H["Reconcile derived copies, indexes, caches, queues"]
    H --> I["Test absence/authorization + data quality"]
    I --> J{"Recovery gate PASS?"}
    J -->|Không| K["Keep isolated; investigate without production serving"]
    J -->|Có| L["Promote approved recovered state"]
    L --> M["Audit recovery evidence + resume controlled processing"]
~~~

### Những tình huống restore đặc biệt

- **Xóa sau snapshot:** record có thể xuất hiện lại trong backup; cần áp quyết định xóa.
- **Tạo record mới sau snapshot:** dữ liệu có thể không có trong backup; khôi phục cần quy trình nghiệp vụ riêng, không tự dựng dữ liệu thiếu.
- **Quyền bị thu hồi sau snapshot:** restore có thể mang lại role/token/grants cũ; phải áp IAM/credential hiện hành.
- **Label tăng sau snapshot:** không trả dữ liệu theo nhãn cũ.
- **Legal hold được đặt sau snapshot:** không xóa record thuộc hold khi reconciliation.
- **Thay đổi schema:** policy/ledger cần mapping version để áp vào dữ liệu cũ.
- **Copies bên ngoài DB:** search index, CDN, Redis cache, exports, analytics, vendor storage có thể yêu cầu xử lý độc lập.

**Một restore thành công về mặt kỹ thuật chưa đủ để đưa dịch vụ lên production**. Release gate phải xác minh cả **deletion, correction, access, purpose, classification và retention** đang có hiệu lực.

## 12. Bản backup bất biến (immutable), WORM và object lock

**Immutability** có thể giúp bảo vệ backup trước ransomware hoặc hành vi xóa phá hoại, nhưng nó có thể ngăn xóa vật lý trước thời hạn. Cần nhận diện các chế độ và quyền quản trị cụ thể của sản phẩm đang dùng.

| Cơ chế | Điều cần đánh giá |
| --- | --- |
| **Time-bound immutability** | Đối tượng không thể sửa/xóa trước mốc do policy hoặc storage enforce; sau mốc cần lifecycle disposition. |
| **WORM** | Write once/read many; sửa/xóa có thể bị ràng buộc theo retention mode. |
| **Object lock/retention** | Có version-level retention và quyền đặc biệt nào thay đổi được mốc? |
| **Governance-like mode** | Một số quyền đặc biệt có thể bypass, tùy sản phẩm; phải review separation of duties. |
| **Compliance-like mode** | Có thể không cho rút ngắn retention trước hạn; không xây workflow dựa vào khả năng xóa sớm nếu sản phẩm cấm. |
| **Legal hold riêng** | Có thể độc lập với retention date và chỉ được gỡ bởi người có thẩm quyền. |
| **Air-gapped/offline media** | Không thể truy cập ngay để xóa từng bản, cần inventory/rotation/physical disposal có chứng nhận. |

**Không cố bypass immutability hoặc legal hold** chỉ để đóng một ticket xóa. Nếu deletion từng record hiện không thể thực hiện, cần quản trị giới hạn: hạn chế truy cập, không dùng backup cho mục đích thường ngày, áp deletion khi restore và chứng minh ngày hết hạn/đường xử lý phù hợp.

### Phân biệt hạn chế công nghệ với hạn chế pháp lý

Một hệ thống có thể không xóa được do **cấu hình storage lock**, chứ không hẳn tồn tại nghĩa vụ pháp lý buộc giữ. Phải báo đúng lý do. Nếu retention thiết kế quá dài, sửa **chính sách cho backup mới** theo quyết định được duyệt; không hứa có thể làm biến mất ngay những object đã bị khóa trước đó.

## 13. Backup encryption và crypto-erasure: điều kiện, rủi ro và giới hạn

Mã hóa backup giúp giảm rủi ro khi ai đó có bản bytes nhưng không có khóa. **Crypto-erasure** có thể làm dữ liệu mã hóa không còn giải mã được bằng cách hủy vật liệu khóa **duy nhất còn cần thiết** trong một phạm vi đúng thiết kế, nhưng không tự chứng minh mọi bản của dữ liệu đã hết khả năng truy cập.

### Kiểm tra trước khi đề xuất hủy khóa

1. Các ciphertext nào đang phụ thuộc KEK/DEK này?
2. Có **bản backup khác hoặc wrappedDEK khác** cho cùng plaintext không?
3. Có **plaintext dump, file export, restore copy, cache, vendor copy** nằm ngoài mã hóa đó không?
4. Có bản **key backup, replicated KMS key, HSM recovery material hoặc grant/credential** chưa được xử lý không?
5. Khóa có còn cần cho record dưới legal hold hoặc nghĩa vụ giữ không?
6. Key destruction có thực sự **irreversible** theo sản phẩm và trạng thái lifecycle hay chỉ là scheduled disable?
7. Backup chain có mất khả năng phục hồi dữ liệu khác khi mất key không?
8. Bằng chứng nào chứng minh các bên liên quan không còn giải mã được trong scope đã nêu?

### Ví dụ nguy hiểm với khóa dùng chung

~~~text
KEK-1 bảo vệ DEK của:
  backup-A: chứa contact record đã đủ điều kiện xóa
  backup-B: cần để phục hồi đơn hàng đang hoạt động
  backup-C: đang thuộc scoped legal hold

Hủy KEK-1 chỉ để xóa contact record trong backup-A:
  có thể làm cả B/C không thể phục hồi.

Không được coi "hủy key" là thao tác theo từng record
khi key-scope đang lớn hơn record và nhiều bản còn phụ thuộc.
~~~

**Xóa KEK và rewrap DEK không đồng nghĩa xóa DEK.** Nếu DEK/plaintext từng bị lấy hoặc có alternate wrapped keys, ciphertext có thể vẫn được giải mã ở nơi khác. Phải phân biệt **revocation, disable, rotate, rewrap, destroy**, và xem mỗi thao tác ảnh hưởng gì tới dữ liệu và khả năng phục hồi.

## 14. Chia sẻ backup cho vendor, offsite và multi-region

Một backup có thể được tạo ở nhiều nơi: primary cloud region, DR region, vendor-managed vault, object storage khác account, tape offline, forensic copy và test restore. **Delete API ở một nơi không tự lan sang mọi bản sao**.

| Đích | Thách thức | Kiểm soát |
| --- | --- | --- |
| **DR replica region** | Replication lag, rule khác hoặc region-specific retention | Copy registry, replication status, deletion verification ở từng đích. |
| **Cross-account backup vault** | Key grants, IAM và owner khác production | Inventory theo account, allowlisted actions, scoped approvals. |
| **Third-party backup vendor** | Không có quyền truy cập trực tiếp để kiểm chứng bytes | Hợp đồng, attestations, lifecycle evidence và exception management. |
| **Offline media/tape** | Chậm truy cập, catalog/version khó đối soát | Media inventory, scheduled secure disposal, custody evidence. |
| **Forensic/incident copy** | Có thể giữ theo một mục đích/scope khác | Incident/hold owner, hạn lưu và access riêng. |
| **Dev/test restore** | Raw backup thành database chạy được | Isolation, synthetic/masking, không cấp truy cập production secrets. |
| **Local administrator export** | Không xuất hiện trong backup software | Egress review, restrictions và copy lineage. |

**Một bản backup chuyển sang bên thứ ba vẫn có thể là dữ liệu cần bảo vệ** nếu có thể giải mã hoặc liên kết cá nhân. Encryption, NDA và nhà cung cấp đáng tin không thay thế **data minimization, retention, recipient scope và quyền xóa/thu hồi khi đủ điều kiện**.

### Cross-region và residency

Không giả định dữ liệu sao lưu được chuyển qua vùng địa lý bất kỳ chỉ vì có DR. Data owner cần xét **mục đích, vùng lưu, yêu cầu áp dụng, quyền truy cập, key custody và deletion path** ở mọi region/recipient. Không phát minh thời hạn pháp lý chung; hãy đưa nghĩa vụ theo jurisdiction/record class vào registry được duyệt.

## 15. Các trạng thái deletion: chính xác hơn một boolean deleted=true

| Trạng thái | Ý nghĩa | Có thể khẳng định? |
| --- | --- | --- |
| **DISCOVERED** | Đã nhận diện artifact và vị trí | Biết tồn tại, chưa đánh giá xóa. |
| **NOT_ELIGIBLE** | Còn retention/hold/dependency | Chưa được xóa. |
| **ELIGIBLE_FOR_REVIEW** | Đủ điều kiện sơ bộ | Chưa có phê duyệt/không có bytes bị xóa. |
| **APPROVED_FOR_DELETE** | Phạm vi và phương án được người có thẩm quyền duyệt | Chưa thực thi. |
| **DELETION_SCHEDULED** | Job/lifecycle rule đã được tạo | Chưa xác minh outcome. |
| **DELETE_REQUEST_SENT** | API/action đã được gọi | Không chứng minh replicas/versions đã mất. |
| **PENDING_LOCK_EXPIRY** | Immutable/WORM chưa cho xóa vật lý | Phải hạn chế quyền và theo dõi lịch. |
| **PARTIAL_DELETE** | Một số artifacts/copies đã xử lý | Không báo toàn bộ completed. |
| **PHYSICALLY_DELETED_VERIFIED** | Đã kiểm tra artifact không còn theo semantics phù hợp | Chỉ khẳng định trong scope/điểm kiểm chứng rõ. |
| **CRYPTO_ERASE_VERIFIED** | Key material của scope được xử lý và kiểm chứng theo giả định | Không tự chứng minh plaintext/copies khác biến mất. |
| **RESTORE_SUPPRESSED** | Data cũ không được phục vụ sau khôi phục | Backup vật lý có thể vẫn tồn tại. |
| **EXCEPTION_OR_HOLD** | Có lý do chưa xóa và owner chịu trách nhiệm | Cần expiry/review, không để vô hạn vô căn cứ. |
| **CLOSED_WITH_LIMITATIONS** | Đã xử lý phần có thể; còn giới hạn được mô tả minh bạch | Không tuyên bố mọi bản vật lý đã xóa. |

**Trạng thái phải gắn với artifact, copy, version và phương pháp xác minh**, không chỉ một dòng “customer deleted = true”. Người vận hành cần biết **đã xóa gì, chưa xóa gì, vì sao và điều kiện tiếp theo**.

## 16. State machine quản lý vòng đời yêu cầu xóa backup

Một job xóa backup nên đi qua các trạng thái có thể kiểm tra, thay vì để scheduler gọi Delete API rồi ghi “SUCCESS”.

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> ELIGIBILITY_CHECK
    ELIGIBILITY_CHECK --> BLOCKED_HOLD: Active hold
    ELIGIBILITY_CHECK --> BLOCKED_DEPENDENCY: Required by restore chain
    ELIGIBILITY_CHECK --> BLOCKED_RETENTION: Not yet eligible
    ELIGIBILITY_CHECK --> APPROVAL_PENDING: Eligible candidate
    BLOCKED_HOLD --> ELIGIBILITY_CHECK: Authorized hold release
    BLOCKED_DEPENDENCY --> ELIGIBILITY_CHECK: Dependency resolved
    BLOCKED_RETENTION --> ELIGIBILITY_CHECK: Eligibility trigger
    APPROVAL_PENDING --> APPROVED: Scoped approval
    APPROVAL_PENDING --> REJECTED: Incomplete or unsafe request
    APPROVED --> EXECUTING
    EXECUTING --> VERIFYING: All requested actions returned
    EXECUTING --> PARTIAL_FAILURE: Some copies failed
    PARTIAL_FAILURE --> EXECUTING: Retry after remediation
    VERIFYING --> VERIFIED: Evidence matches scoped manifest
    VERIFYING --> PARTIAL_FAILURE: Residual accessible artifact
    VERIFIED --> CLOSED: Restore coverage and report updated
    REJECTED --> [*]
    CLOSED --> [*]
~~~

Các trạng thái BLOCKED phải có **reasonCode, owner, next-review trigger và thời điểm xem xét lại**, không xóa khỏi queue hoặc tự coi là COMPLETED. Nếu một bản sao đã xóa vật lý, không thể “rollback deletion” bằng cách đảo một trạng thái; chỉ có thể phục hồi từ bản khác hợp lệ nếu có.

### Tách trạng thái ở cấp yêu cầu và cấp artifact

Một yêu cầu bao gồm 10 bản ở 3 region có thể có **8 VERIFIED, 1 PENDING_LOCK_EXPIRY và 1 RETRY_REQUIRED**. Kết quả cấp yêu cầu là **PARTIAL**, không phải completed=8/10 rồi đóng mà không ghi ngoại lệ. Phải định nghĩa thế nào là hoàn thành theo scope được phê duyệt và giới hạn công nghệ/pháp lý đã ghi nhận.

## 17. Runbook xóa backup an toàn: 10 bước

Quy trình sau là **mẫu vận hành**, không phải lệnh xóa áp dụng ngay cho production. Mọi bước phải dựa trên backup platform, quyền và retention được xác nhận của tổ chức.

1. **Nhận yêu cầu có căn cứ:** deletionRequestRef, dữ liệu/tập backup mục tiêu, owner, lý do, purpose và rule liên quan.
2. **Resolve scope:** xác định backup sets, file/object versions, logs, differential/incremental parents, snapshots, replicas, vendor và offline media.
3. **Kiểm tra quyền và eligibility:** retention trigger, legal hold, exception, record class, jurisdiction/contract nếu áp dụng.
4. **Kiểm tra phục hồi:** dependency graph, recovery objectives, những restore points sẽ mất, alternative recovery points đang hợp lệ.
5. **Lập kế hoạch phương pháp:** physical delete, lifecycle expiration, vendor disposition, crypto-erasure được review hoặc defer tới lock expiry.
6. **Phê duyệt theo phạm vi:** tách người yêu cầu/người quyết định/người thực thi khi cần; không mặc định người vận hành backup được tự rút ngắn retention.
7. **Giới hạn quyền trước thực thi:** ngăn đọc/xuất backup hết mục đích khi đủ căn cứ, cô lập tạm nếu deletion bị trì hoãn.
8. **Thực thi theo manifest:** gọi API hoặc workflow chính thức cho đúng artifact/version; xử lý retry/idempotency và error states.
9. **Xác minh và đối soát:** list/get/version inventory theo semantics sản phẩm; kiểm tra remaining copies, key dependencies, restore catalog và recovery chain.
10. **Đóng có bằng chứng:** ghi outcome, giới hạn, exception, owner, next action; cập nhật data map và retention metrics.

### Ví dụ kế hoạch có phân tách

~~~text
deletionRequestRef = bdel-opaque-41
requestedOperation  = DELETE_EXPIRED_BACKUP_SET
backupSetRef        = support-full-2026-09
scope               = primary + DR + noncurrent versions

preflight:
  holdState          = NONE_CONFIRMED
  retentionEligible  = TRUE
  dependencyCheck    = PASS
  recoveryImpact     = APPROVED
  copyInventory      = COMPLETE_FOR_REQUEST_SCOPE

authorization:
  dataOwner          = APPROVED
  recoveryOwner      = APPROVED
  securityReview     = APPROVED

execution:
  primary            = VERIFIED_DELETED
  DR                = PENDING_PROVIDER_CONFIRMATION
  offlineMedia       = NOT_APPLICABLE

overall:
  status             = PARTIAL
  nextAction         = VERIFY_DR_COPY
~~~

Không ghi trạng thái PASS giả. Chỉ chuyển trạng thái khi có dữ liệu từ nguồn có thẩm quyền hoặc thao tác xác minh đã thực hiện.

## 18. Preflight: xác định dependency trước một thao tác phá hủy

**Delete backup là thao tác có thể làm mất dữ liệu không thể phục hồi.** Trước khi thực hiện, phải biết backup đó có còn là mắt xích cho một yêu cầu phục hồi hay không.

| Kiểm tra | Bằng chứng tối thiểu |
| --- | --- |
| **Target identity** | BackupSetRef, artifactRef, version, region/account, checksum/manifest nếu có. |
| **Storage coverage** | Danh sách vị trí physical/logical và external copies theo inventory. |
| **Retention eligibility** | Rule, trigger, effective date, owner và policy version. |
| **Hold/exceptions** | Trạng thái hiện hành từ registry có thẩm quyền. |
| **Backup chain graph** | Parent/base, log ranges, synthetic full, required descendants. |
| **Available restore points** | Điểm phục hồi còn lại sau deletion, phạm vi và thời gian. |
| **RPO/RTO impact** | Recovery point/recovery time objectives còn đáp ứng nếu yêu cầu không? |
| **Recovery test evidence** | Gần nhất đã kiểm chứng, restore version/key scope phù hợp. |
| **Key dependencies** | Artifact nào cần KEK/DEK và key versions nào. |
| **Downstream data decisions** | Delete/correction/suppression/hold cần áp sau restore. |
| **Responsible approvers** | Dữ liệu, vận hành phục hồi, bảo mật hoặc legal theo chính sách. |
| **Fallback/exception handling** | Nếu copy không thể xóa ngay hoặc verification fail thì làm gì? |

### Không dùng backup quota làm lý do duy nhất

Thiếu dung lượng không tự cấp quyền xóa backup còn nghĩa vụ hoặc đang phục vụ recovery objective. Cần xem khả năng **giảm tần suất, lifecycle về tier phù hợp, thay retention đối với backup mới, loại dữ liệu thừa ở nguồn** hoặc cấp thêm capacity theo quyết định quản trị.

## 19. Copy lineage và reconciliation đa vùng

Để xóa backup đáng tin, phải lập **đồ thị các bản sao**; một artifact có thể có nhiều đích và vòng đời riêng.

~~~mermaid
flowchart TD
    S["Support database SoR"] --> F["Full backup F0"]
    S --> W["WAL/PITR segments"]
    F --> V["Primary vault artifact + versions"]
    F --> R["DR region copy"]
    F --> O["Offline tape/media"]
    F --> T["Isolated test restore"]
    V --> A["Archive tier"]
    R --> VR["DR noncurrent versions"]
    T --> E["QA exports / temp / logs"]
    W --> P["PITR restore points"]
    F -.->|KMS key dependency| K["Backup encryption keyRef"]
    R -.->|Key dependency| K
~~~

### Cách đối soát

1. Lấy **manifest nguồn** của backup set và parent-child chain.
2. Liệt kê **primary + DR + archive + versioned objects** bằng quyền chỉ đọc phù hợp.
3. So khớp inventory với **replication jobs, lifecycle rules, restore/test records, media catalog và vendor attestations**.
4. Đối chiếu **artifact/version IDs**, không chỉ cùng filename.
5. Xem các **dangling copies**: file tồn tại ngoài backup set, temp file, manual SQL dump.
6. Khi xóa, ghi kết quả **theo từng locator** và loại xác minh.
7. Lặp reconciliation hoặc đợi provider convergence theo đặc tính dịch vụ nếu cần.

**Object listing và catalog có thể eventual consistency hoặc thiếu ngoài band copy** theo nền tảng. Cần mô tả mức chắc chắn của bằng chứng và kiểm chứng lại khi cần, không dùng một lần list rỗng để kết luận dữ liệu toàn tổ chức đã bị xóa.

## 20. Policy-as-data cho deletion backup

Ví dụ YAML sau là **mẫu quản trị**, không phải một cấu hình hợp lệ sẵn cho cloud provider hoặc backup engine. Các giá trị và trạng thái phụ thuộc phê duyệt/cập nhật của registry có thẩm quyền.

~~~yaml
backupDeletionPolicy:
  policyId: BACKUP_DISPOSITION_BASELINE
  version: "3.0"
  approvalState: APPROVED
  dataGovernanceOwnerRole: data_protection_owner
  recoveryOwnerRole: disaster_recovery_owner
  securityReviewerRole: security_engineering
  legalHoldRegistryRef: APPROVED_HOLD_REGISTRY
  retentionRegistryRef: APPROVED_RETENTION_POLICIES
  sourceClassificationRegistryRef: DATA_LABELS@2.0

  scope:
    sourceSystemRefs: [support-service, order-service]
    requireBackupSetAndArtifactRefs: true
    includeVersionedObjects: true
    includeCrossRegionReplicas: true
    includeOffsiteAndVendorCopies: true
    includeSnapshotAndPitrDependencies: true
    requireCopyLineageEvidence: true

  eligibility:
    requireValidRecordClassAndPurpose: true
    requireRetentionTriggerReview: true
    denyOnActiveLegalHold: true
    denyOnUnresolvedException: true
    denyOnRequiredBackupDependency: true
    requireRemainingRestorePointCoverage: true
    unknownEligibilityAction: BLOCK_AND_REVIEW

  methods:
    - methodRef: PROVIDER_VERSION_AWARE_DELETE
      allowedWhen: ELIGIBLE_AND_APPROVED
      requirePhysicalVersionVerification: true
    - methodRef: PROVIDER_LIFECYCLE_EXPIRATION
      allowedWhen: ELIGIBLE_AND_APPROVED
      requireScheduledAndCompletedEvidence: true
    - methodRef: CRYPTO_ERASURE
      allowedWhen: STRICT_KEY_SCOPE_AND_COPY_DEPENDENCIES_VERIFIED
      requireKeyLifecycleAndHoldApproval: true
      prohibitForSharedKeyWithoutReview: true
    - methodRef: DEFER_UNTIL_IMMUTABILITY_EXPIRY
      allowedWhen: CURRENTLY_LOCKED
      requireAccessRestrictionAndNextReview: true

  authorization:
    requireDistinctDataAndRecoveryApproval: true
    deletionExecutorRoleRef: BACKUP_DISPOSITION_WORKLOAD
    prohibitDirectBroadAdministratorDelete: true
    requireChangeReference: true
    requireScopedResourceAndAction: true

  execution:
    idempotencyKeyScopeRef: REQUEST_ARTIFACT_VERSION
    denyUnknownObjectVersion: true
    prohibitSilentFallbackToKeyDestruction: true
    requirePerCopyOutcome: true
    requireReconciliationAfterAction: true
    requireSafeRetryAndErrorStates: true
    protectAuditFromRawPayload: true

  restoreSafety:
    restorationIsolationRequired: true
    deletionLedgerRef: TRUSTED_DATA_DISPOSITION_LEDGER
    correctionLedgerRef: TRUSTED_DATA_CORRECTION_LEDGER
    reapplyCurrentLabelsAndPermissions: true
    preventServiceBeforeReconciliation: true
    verifyDerivedIndexesAndCaches: true

  completion:
    requireCopyLevelVerification: true
    requireRemainingRecoverabilityReport: true
    prohibitCompletedWhenPartial: true
    supportClosedWithDocumentedLimitations: true

  reapprovalTriggers:
    - new_backup_type_or_dependency_chain
    - new_region_vendor_or_offline_media
    - new_data_category_or_sensitive_field
    - new_hold_or_retention_obligation
    - kms_key_scope_or_rotation_change
    - backup_object_lock_policy_change
    - restore_process_or_dr_objective_change
    - incident_confirming_residual_copy
~~~

**YAML khai báo chính sách không bảo đảm nền tảng đã thực thi.** Cần test từng đường API, object version, role, key, immutability mode và restore. Nếu một backup thuộc UNKNOWN classification hoặc thiếu owner/retention, mặc định không xóa bừa lẫn không cho truy cập rộng; phải xác minh theo quy trình.

## 21. Mô hình catalog và deletion manifest bằng SQL

Ví dụ PostgreSQL dưới đây chỉ xây **catalog quản trị**, không chứa SQL để xóa backup thật. Mỗi artifact và physical copy có trạng thái riêng; dữ liệu nhạy cảm nên được biểu diễn bằng opaque references.

~~~sql
CREATE TABLE backup_artifact_catalog (
    backup_artifact_ref    text PRIMARY KEY,
    backup_set_ref         text NOT NULL,
    source_dataset_ref     text NOT NULL,
    backup_type            text NOT NULL,
    created_at             timestamptz NOT NULL,
    coverage_start         timestamptz,
    coverage_end           timestamptz,
    retention_policy_ref   text NOT NULL,
    eligible_after         timestamptz,
    classification_ref     text NOT NULL,
    key_ref                text,
    manifest_version       bigint NOT NULL
);

CREATE TABLE backup_dependency (
    backup_artifact_ref    text NOT NULL
        REFERENCES backup_artifact_catalog(backup_artifact_ref),
    required_base_ref      text NOT NULL
        REFERENCES backup_artifact_catalog(backup_artifact_ref),
    dependency_type        text NOT NULL,
    PRIMARY KEY (backup_artifact_ref, required_base_ref)
);

CREATE TABLE backup_physical_copy (
    copy_ref               text PRIMARY KEY,
    backup_artifact_ref    text NOT NULL
        REFERENCES backup_artifact_catalog(backup_artifact_ref),
    storage_ref            text NOT NULL,
    region_ref             text NOT NULL,
    object_version_ref     text,
    retention_lock_state   text NOT NULL,
    hold_state             text NOT NULL,
    deletion_state         text NOT NULL,
    last_verified_at       timestamptz,
    evidence_ref           text
);

CREATE TABLE backup_deletion_request (
    deletion_request_ref   text PRIMARY KEY,
    backup_set_ref         text NOT NULL,
    policy_ref             text NOT NULL,
    decision_ref           text,
    request_state          text NOT NULL,
    requested_at           timestamptz NOT NULL
);
~~~

### Kiểm tra candidate nhưng chưa quyết định xóa

~~~sql
-- Xác định các bản đến hạn theo thời điểm catalog;
-- điều kiện hold, dependency và approvals còn phải được đánh giá
-- qua registry/workflow có thẩm quyền.
SELECT a.backup_artifact_ref,
       a.backup_set_ref,
       a.retention_policy_ref,
       count(c.copy_ref) AS known_copy_count
FROM backup_artifact_catalog AS a
LEFT JOIN backup_physical_copy AS c
  ON c.backup_artifact_ref = a.backup_artifact_ref
WHERE a.eligible_after IS NOT NULL
  AND a.eligible_after <= now()
GROUP BY a.backup_artifact_ref, a.backup_set_ref,
         a.retention_policy_ref;

-- Báo cáo dependency: bản nào còn cần base.
SELECT d.required_base_ref,
       count(*) AS dependent_artifact_count
FROM backup_dependency AS d
GROUP BY d.required_base_ref;

-- Tìm artifact có bản copy chưa xác minh hoàn thành.
SELECT a.backup_set_ref,
       c.copy_ref,
       c.storage_ref,
       c.deletion_state,
       c.retention_lock_state
FROM backup_artifact_catalog AS a
JOIN backup_physical_copy AS c
  ON c.backup_artifact_ref = a.backup_artifact_ref
WHERE c.deletion_state <> 'PHYSICALLY_DELETED_VERIFIED';
~~~

**Lưu ý:** câu query cuối trả cả những bản chưa đến hạn/đang còn dùng; mục đích là kiểm kê, **không phải danh sách nên xóa**. Đây cũng không phải chứng minh tình trạng hold mới nhất. Một bảng nội bộ cũ hơn trạng thái cloud thật không đủ để đưa ra quyết định không thể đảo ngược.

## 22. Mã giả: đánh giá eligibility trước khi xóa backup

~~~text
function evaluateBackupDeletion(request, actor):
    assertAuthenticated(actor)
    assertAuthorized(actor, "REQUEST_BACKUP_DELETE", request.backupSetRef)

    policy = trustedPolicyRegistry.getActiveApprovedBackupDeletionPolicy()
    if policy is null:
        return BLOCKED("UNKNOWN_POLICY")

    artifacts = trustedBackupCatalog.resolveAllArtifactsAndDependencies(
        request.backupSetRef
    )
    copies = trustedCopyRegistry.resolveCurrentPhysicalCopies(artifacts)

    if artifacts.incomplete or copies.unknownLocationsExist:
        return BLOCKED("INCOMPLETE_COPY_INVENTORY")

    for artifact in artifacts:
        retention = trustedRetentionRegistry.evaluate(
            artifact.recordClasses,
            artifact.retentionPolicyRef,
            artifact.eligibilityTrigger
        )
        holds = trustedHoldRegistry.resolveActiveScopedHolds(artifact)

        if retention.unknown:
            return BLOCKED("RETENTION_UNKNOWN")
        if not retention.eligible:
            return BLOCKED("RETENTION_NOT_EXPIRED")
        if holds.anyActiveOrUnresolved:
            return BLOCKED("ACTIVE_OR_UNKNOWN_HOLD")

    impact = trustedRecoveryPlanner.simulateDeletionImpact(
        artifacts, copies, existingRecoveryObjectives
    )
    if impact.unapprovedDataLossOrBrokenRestorePoint:
        return BLOCKED("RECOVERY_DEPENDENCY")

    method = approvedMethodSelector.choosePerPhysicalCopy(
        copies, currentStorageLockStates, keyDependencies
    )
    if method.anyUnsupported:
        return REVIEW("METHOD_UNAVAILABLE_OR_LOCKED")

    plan = immutablePlanBuilder.create(
        requestRef = request.reference,
        artifactVersions = artifacts.exactVersions,
        copyLocations = copies.exactLocators,
        methodPerCopy = method,
        recoveryImpact = impact,
        policyVersion = policy.version
    )
    return PENDING_APPROVAL(plan)
~~~

**Mã giả chỉ thể hiện logic kiểm tra; không chạy thao tác xóa.** Nếu một artifact thuộc nhiều nguồn/record classes có retention khác nhau, policy phải xác định rule đúng cho **phạm vi artifact thực tế**, không chỉ chọn ngày sớm nhất để xóa. Các nguồn registry cần chống dữ liệu stale và phải có thời điểm/phiên bản.

## 23. Mã giả: thực thi có giới hạn, idempotency và xác minh

~~~text
function executeApprovedBackupDeletion(planRef, executor):
    assertAuthorized(executor, "EXECUTE_BACKUP_DELETE", planRef)
    plan = trustedPlans.loadApprovedAndUnexpired(planRef)
    if not plan:
        return BLOCKED("PLAN_NOT_APPROVED")

    assertExactManifestStillMatchesProviderInventory(plan)
    assertNoNewHoldOrChangedRetentionDecision(plan)
    assertRecoveryDependenciesStillSafe(plan)
    assertApprovedExecutionIdentityIsScopedToPlan(executor, plan)

    outcomes = []
    for copy in plan.physicalCopies:
        key = stableIdempotencyRef(plan.reference, copy.ref, copy.version)

        if copy.currentLockState == "LOCKED":
            outcomes.add(PENDING_LOCK_EXPIRY(copy.ref))
            continue

        if copy.deletionMethod == "PHYSICAL_DELETE":
            response = trustedBackupProvider.deleteExactVersion(
                copy.storageRef, copy.artifactRef, copy.version,
                idempotencyRef = key
            )
            outcomes.add(verifyProviderDeletionState(
                copy, response, providerVersionSemantics
            ))
        else if copy.deletionMethod == "CRYPTO_ERASURE":
            outcomes.add(
                executeOnlySeparatelyApprovedKeyDisposition(copy)
            )
        else:
            outcomes.add(REVIEW("UNSUPPORTED_OR_CHANGED_METHOD"))

    trustedCatalog.recordAllPerCopyOutcomes(plan, outcomes)
    trustedCopyRegistry.reconcilePlanScopeWithProviders(plan)
    trustedRecoveryPlanner.revalidateRemainingRecoveryCoverage(plan)

    if not allRequiredCopiesVerified(outcomes):
        return PARTIAL_WITH_EXCEPTIONS(outcomes)
    if not allRequiredEvidenceComplete(plan):
        return VERIFYING("EVIDENCE_INCOMPLETE")
    return CLOSED_WITH_SCOPED_EVIDENCE(plan.reference)
~~~

### Vì sao phải kiểm tra lại ngay trước thực thi?

Từ lúc phê duyệt đến lúc chạy, **legal hold có thể được đặt, backup mới có thể phụ thuộc, restore objectives thay đổi hoặc object version bị thay**. Không dùng plan cũ như vé xóa vô hạn. Mọi thao tác thực tế phải sử dụng phiên bản/locator chính xác được phê duyệt.

### Idempotency không bảo đảm mọi delete là an toàn

Retry cùng request có thể phù hợp khi provider hỗ trợ, nhưng phải tránh:

- Giải phóng nhầm một **object path đã được tái sử dụng** cho bản mới.
- Dùng cờ ALREADY_NOT_FOUND để kết luận **mọi version/copy đều đã xóa**.
- Lặp một thao tác **key destruction** cho scope rộng khi chưa đối chiếu phê duyệt.
- Ghi trùng evidence hoặc báo thành công trong khi DR replica chưa xác minh.

## 24. Deletion ledger sau restore: SQL minh họa kỹ thuật

Để ngăn restore từ backup cũ phục hồi dữ liệu đã bị xóa hợp lệ, có thể duy trì một ledger có scope và thời điểm hiệu lực. Sau khi restore vào vùng cách ly, một bước reconciliation áp quyết định phù hợp.

~~~sql
-- Schema minh họa cho record-level suppression;
-- không chứa tên/email/phone của người dùng.
CREATE TABLE data_disposition_ledger (
    decision_ref          text PRIMARY KEY,
    subject_scope_ref     text NOT NULL,
    record_class_ref      text NOT NULL,
    target_resource_ref   text NOT NULL,
    effective_at          timestamptz NOT NULL,
    source_revision       bigint NOT NULL,
    decision_type         text NOT NULL,
    policy_ref            text NOT NULL,
    hold_exception_ref    text,
    approved_state        text NOT NULL
);

-- Liệt kê decisions có hiệu lực SAU snapshot cutoff,
-- chỉ dùng làm input cho reconciliation của vùng restore.
SELECT decision_ref, target_resource_ref, decision_type,
       effective_at, source_revision, policy_ref
FROM data_disposition_ledger
WHERE effective_at > :restored_snapshot_cutoff
  AND approved_state = 'APPROVED';
~~~

### Vì sao không dùng một câu SQL DELETE bất kỳ?

Quyết định có thể là **DELETE, SUPPRESS_USE, RESTRICT_SHARE, APPLY_HOLD, CORRECT_VALUE hoặc RETAIN_WITH_LIMITED_ACCESS**. Một lệnh DELETE bừa theo targetResourceRef có thể vi phạm hold hoặc xóa cả một object chứa hồ sơ khác. Cần **decision interpreter có rule theo record class**, áp idempotent, transaction/rollback nơi phù hợp, và kiểm chứng sau cùng.

Ngoài ra **decisions có hiệu lực trước cutoff cũng phải được đối soát** nếu bản backup không phản ánh trạng thái mong đợi do eventual consistency hoặc backup pipeline lỗi; không nên chỉ dựa mốc thời gian để bỏ qua dữ liệu đã đáng lẽ phải bị loại trước snapshot.

## 25. Restore-time deletion: chống phục hồi bản cũ thành dữ liệu đang hoạt động

Một runbook restore nên tách hai giai đoạn:

**Giai đoạn kỹ thuật:** xác minh backup integrity, key, dependencies, transaction consistency, schema compatibility và restore tới vùng cô lập.

**Giai đoạn governance:** áp quyết định hiện hành về deletion/correction/label/access/retention; kiểm tra quyền, token, secrets, indexes, search caches, event queues và các bản dẫn xuất trước khi phục vụ người dùng.

### Mã giả promotion gate

~~~text
function promoteRestoredEnvironment(restored, recoveryRequest):
    assertRestoredEnvironmentIsIsolated(restored)
    assertAuthorizedRecoveryChange(recoveryRequest)

    snapshotTime = trustedBackupCatalog.getCoveragePoint(restored.backupRef)
    decisions = trustedLedger.getAllDecisionsRelevantToRestoredState(
        restored.sourceDatasetRef,
        snapshotTime,
        trustedCurrentStateRevision
    )

    for decision in decisions:
        if decision.isUnresolved:
            blockProductionPromotion("UNKNOWN_DECISION")
        if decision.hasLegalHoldConflict:
            escalateForAuthorizedResolution(decision)
        trustedReconciliation.applyByRecordClassAndPolicy(
            restored, decision
        )

    trustedAccessRegistry.reapplyCurrentPermissions(restored)
    trustedLabels.reapplyCurrentClassifications(restored)
    trustedSecrets.invalidateOldCredentials(restored)
    trustedDerivedStoreReconciler.rebuildOrInvalidateAsNeeded(restored)

    evidence = trustedVerifier.runRestoreSafetyChecks(restored)
    if not evidence.mandatoryChecksPass:
        blockProductionPromotion("RESTORE_POLICY_GATE_FAILED")
    return approveScopedPromotionWithEvidence(evidence)
~~~

### Quyết định cần sống ngoài backup được phục hồi

Nếu deletion ledger chỉ nằm trong **cùng database backup cũ**, restore có thể làm mất những quyết định xóa xảy ra sau snapshot. Cần giữ ledger hoặc reconciliation feed ở **nguồn đáng tin, độc lập phù hợp với recovery scenario**, có bản dự phòng và integrity protection; không phụ thuộc duy nhất vào trạng thái vừa khôi phục.

**Không áp dụng logic xóa từng record trực tiếp lên production đang phục vụ bằng một script thử nghiệm.** Phải dùng môi trường cách ly, test schema, hold scope, idempotency và kết quả quan sát được trước khi mở traffic.

## 26. Những ngữ nghĩa xóa không được nhầm lẫn

### Object storage versioning

Trong kho hỗ trợ versioning, delete object theo key có thể tạo **delete marker** hoặc thay current version. Noncurrent versions và replicated copies có thể còn. Khi đủ điều kiện cần xem **version-specific deletion** và kiểm tra **version inventory** theo API, quyền và chính sách sản phẩm.

### Database backup và logical dump

Database DROP TABLE hoặc DELETE row không thay đổi một **SQL dump đã xuất trước đó**. Backup physical/transaction logs có thể chứa giá trị cũ; muốn xóa chọn lọc có thể cần engine support, tái tạo backup hay aging out theo policy. Không dùng VACUUM trong primary database như bằng chứng backup đã bị xóa.

### Snapshot và copy-on-write

Delete snapshot có thể loại reference tới block, còn bytes được **garbage collection** theo cơ chế storage backend về sau, hoặc vẫn dùng chung với snapshot khác. Cần phân biệt “snapshot ID không còn accessible” và “media đã được sanitization” theo mức bảo đảm sản phẩm.

### Tầng archive/cold storage

Object được chuyển sang archive tier vẫn là **bản sao đang tồn tại**, không phải đã xóa. Một số tier có thời gian khôi phục dài hoặc charge khi xóa sớm; chính sách phải xét điều đó mà không biến hạn chế chi phí thành lý do bỏ kiểm tra retention.

### Media SSD, tape và physical disposal

Xóa file logic không đồng nghĩa mọi bit đã được ghi đè tại flash cells. **Media sanitization** có thể yêu cầu cơ chế riêng như cryptographic erase hoặc secure disposal theo loại thiết bị. Đừng khẳng định phần mềm backup bảo đảm NIST-level purge cho mọi SSD/tape nếu chưa có bằng chứng sản phẩm và quy trình.

### CDN, cache và bản restore tạm

Ngay cả khi backup bị xóa, **bản đã restore vào test, file export hoặc cached preview** có thể còn. Đó là các bản copy riêng với lifecycle và owner, không tự bị xử lý bởi backup retention job.

## 27. Xóa backup trong SaaS và managed services

Nếu dùng backup do nhà cung cấp SaaS/DBaaS quản lý, tổ chức có thể **không có quyền xóa một snapshot nội bộ riêng** hoặc không thể kiểm chứng mọi vật lưu ở hạ tầng của họ. Không được tự báo physical deletion nếu nhà cung cấp chỉ trả về trạng thái xóa tài khoản/record chính.

### Những câu hỏi cần làm rõ trong hợp đồng/thiết kế

- Backup retention window và cách tính trigger?
- Có selective deletion, account-level deletion hoặc hard-delete backup set hay không?
- Backup logs, point-in-time recovery và replicated regions có cùng lịch không?
- Có cơ chế **logical deletion suppression khi restore** hoặc cam kết tương đương?
- Tenant có quyền tắt restore/disable account với dữ liệu đã xóa không?
- Immutability và legal hold do ai quản lý, ràng buộc tới thời điểm nào?
- Khi xóa dữ liệu/tài khoản, nhà cung cấp xác nhận điều gì và bằng chứng ở mức nào?
- Có subprocessors/offsite copies, mã hóa, key custody và thời hạn xóa riêng không?
- Có cách nhận **deletion attestation** và giải quyết trường hợp provider không hỗ trợ không?
- Khôi phục dịch vụ có thể làm hiện lại dữ liệu khách hàng đã xóa ở tenant khác không?

### Báo cáo trung thực khi không có quyền truy cập hạ tầng

Nếu chỉ có xác nhận “bản backup sẽ hết hạn theo retention schedule”, kết quả nên là **SCHEDULED_FOR_EXPIRATION hoặc PROVIDER_ATTESTED_SCOPE**, không tự nâng thành **PHYSICALLY_DELETED_VERIFIED** nếu không có cơ sở. Đối với một yêu cầu của cá nhân, cần giải thích rõ giới hạn kỹ thuật/hợp đồng và những bảo vệ đang áp dụng, không hứa điều ngoài khả năng xác minh.

## 28. IAM, separation of duties và an toàn chống xóa phá hoại

Backup deletion là thao tác **nhạy cảm về tính sẵn sàng**. Tài khoản có quyền xóa mọi restore point và mọi KMS key có thể khiến một sự cố trở thành mất dữ liệu vĩnh viễn.

| Vai trò | Quyền phù hợp | Không nên mặc định có |
| --- | --- | --- |
| **Data owner** | Xác nhận purpose/record class, eligibility thuộc phạm vi | Quyền gọi delete lên toàn bộ vault. |
| **Retention/legal reviewer** | Xác nhận hold, exception và quy tắc áp dụng | Quyền bypass lock mà không có phê duyệt bổ sung. |
| **Recovery owner** | Đánh giá chain, RPO/RTO, restore viability | Quyền đọc mọi dữ liệu cá nhân thô. |
| **Security reviewer** | Đánh giá IAM/KMS, blast radius, auditable change | Quyền xử lý xóa đơn phương mọi dữ liệu. |
| **Deletion executor** | Xóa đúng artifacts/versions được duyệt | Wildcard delete toàn account/region hoặc KMS admin rộng. |
| **Verifier** | List/describe/check outcome và restore test có scope | Khóa/giải mã production không cần thiết. |
| **Auditor** | Xem manifest/evidence/exception | Raw backup content hoặc secret. |

### Kiểm soát mạnh hơn cho thao tác phá hủy

- **Least privilege** theo vault, backupSetRef, object version và action khi platform hỗ trợ.
- **Two-person approval/separation of duties** theo mức rủi ro và quy trình tổ chức.
- **Just-in-time credential/grant** khi có thể, giới hạn thời gian thực thi.
- **Immutable/audit evidence** độc lập với người xóa và hệ thống target.
- **Change window, rate limit, blast-radius review**, báo động số lượng xóa bất thường.
- **Protected recovery copy** theo yêu cầu chống ransomware, không bị job xóa production routine truy cập vượt quyền.
- **Dry-run/list-only** và verify exact manifest trước khi thực thi.
- **Không ghi plaintext key, signed restore URL hoặc credentials** vào ticket, log hoặc approval.

**Một policy vừa “tự động xóa hết backup theo yêu cầu” vừa “không ai có thể xóa backup trong retention” có thể mâu thuẫn.** Cần làm rõ ưu tiên, phạm vi và cách xử lý được duyệt, thay vì bỏ một kiểm soát khi có áp lực vận hành.

## 29. Bằng chứng xóa: kiểm tra hành động thay vì tin cờ thành công

Một file backup biến mất khỏi giao diện quản trị không tự chứng minh mọi bytes, version, replica và derivative đã bị xử lý. Bằng chứng cần **nêu rõ phạm vi xác minh và giới hạn**.

| Bằng chứng | Điều nó có thể hỗ trợ | Điều nó không tự chứng minh |
| --- | --- | --- |
| **Provider delete response** | API đã nhận hoặc xử lý yêu cầu với locator cụ thể | Mọi replica, version và bytes nằm ngoài API đều không còn. |
| **Version-aware list/describe** | Artifact/version không còn ở locator được kiểm tra | Có thể còn backup khác, export hoặc offline media. |
| **Backup catalog reconciliation** | Inventory đã đồng bộ sau thao tác | Catalog chính xác nếu có shadow copies ngoài pipeline. |
| **Object lock/hold state** | Xác định lý do chưa thể delete | Chưa chứng minh xử lý sau khi lock hết hạn. |
| **Key lifecycle attestation** | Khóa bị disable/scheduled/destroy theo sản phẩm | Tất cả bản plaintext/alternate DEK đều bị xóa. |
| **Vendor deletion attestation** | Nhà cung cấp xác nhận xử lý trong phạm vi cam kết | Quyền tự xác minh từng storage block nếu không có bằng chứng bổ sung. |
| **Restore test** | Recovery vẫn dùng được và/hoặc deletion được reapply | Không chứng minh một artifact vật lý cụ thể đã biến mất. |
| **Negative access check** | Identity không thể đọc/tải tại thời điểm kiểm tra | Không chứng minh không ai từng tải hoặc key/copy khác không tồn tại. |
| **Media disposal certificate** | Vật mang tin được xử lý theo quy trình đã nêu | Không bao phủ bản cloud/replica khác. |
| **Audit log + approval** | Ai quyết định/thực thi, version và lý do | Không tự bảo đảm output kỹ thuật là đầy đủ. |

### Evidence record theo từng copy

~~~json
{
  "deletionRequestRef": "bdel-opaque-41",
  "backupArtifactRef": "support-full-opaque-10",
  "copyRef": "dr-copy-opaque-2",
  "storageRef": "dr-vault-region-b",
  "objectVersionRef": "ver-opaque-18",
  "methodRef": "PROVIDER_VERSION_AWARE_DELETE",
  "executionState": "VERIFYING",
  "providerRequestRef": "provider-operation-opaque",
  "verificationState": "PENDING_CONFIRMATION",
  "verifiedAt": null,
  "retentionDecisionRef": "retention-eligibility-31",
  "holdDecisionRef": "no-active-hold-check-31",
  "recoveryImpactRef": "restore-coverage-check-31",
  "policyRef": "BACKUP_DISPOSITION_BASELINE@3.0"
}
~~~

Một record có executionState=VERIFYING **không phải đã xóa hoàn toàn**. Chỉ đổi verificationState khi đã nhận kết quả từ nguồn tương ứng. ProviderRequestRef là tham chiếu, không phải đường dẫn có credentials hoặc token tải backup.

### Phạm vi lời xác nhận

Thay vì viết “đã xóa mọi dữ liệu khách hàng khỏi hệ thống”, báo cáo có thể nêu rõ: **“Backup artifacts A và B ở primary/DR đã được xác minh không còn qua giao diện phiên bản có thẩm quyền; archive C đang bị lock tới mốc đã định, quyền đọc bị hạn chế, restore gate áp deletion ledger; bản copy vendor D chờ attestation.”** Cách diễn đạt này trung thực, kiểm chứng được và hỗ trợ tiếp tục xử lý.

## 30. Xóa backup và yêu cầu dữ liệu của một cá nhân

Khi có yêu cầu xóa hoặc hạn chế sử dụng dữ liệu, quy trình thường bắt đầu từ **xác thực chủ thể/yêu cầu, phạm vi dữ liệu và điều kiện xử lý**, rồi xác định bản nguồn, bản dẫn xuất và backup. Không nhảy ngay tới thao tác hủy vault.

### Quy trình đánh giá

1. **Xác thực yêu cầu và thẩm quyền** mà không thu thêm dữ liệu xác minh ngoài nhu cầu.
2. **Resolve record classes và purposes**: dữ liệu nào được xử lý, dữ liệu nào phải giữ theo nghĩa vụ hoặc hold hợp lệ.
3. **Xử lý SoR và dữ liệu đang phục vụ** theo quyết định: delete, restrict, correct, anonymize hoặc giữ có điều kiện.
4. **Tìm bản có thể truy cập**: replicas, caches, exports, indexes, analytics, QA, vendors.
5. **Đánh giá backup scope**: selective removal có hỗ trợ không; nếu không, retention/immutability/restore suppression áp dụng thế nào.
6. **Giảm rủi ro trong thời gian chờ**: không cho dùng backup để tra cứu hàng ngày, hạn chế restore/exports và quyền decrypt.
7. **Chống hồi sinh sau restore**: bảo vệ ledger bên ngoài snapshot, áp lại decisions trước khi mở dịch vụ.
8. **Theo dõi lifecycle** của backup cũ tới khi disposition được phép, có evidence và ngoại lệ.
9. **Thông tin kết quả theo yêu cầu áp dụng**: phân biệt dữ liệu live đã xử lý, backup có giới hạn, thời hạn được kỳ vọng và những gì đã/ chưa xác minh.

**Không có một thời hạn xử lý duy nhất đúng cho mọi luật, khách hàng và record class.** Đánh giá căn cứ, ngoại lệ và thời hạn cần do governance/legal owner xác nhận theo quy định áp dụng. Kỹ thuật không nên tự đưa ra lời cam kết không thể thực hiện.

### Khi request đến trước ngày tạo backup tiếp theo

Giảm nguy cơ xuất hiện trong backup mới bằng cách xử lý dữ liệu source hoặc áp restrictions ngay sau decision được phê duyệt. Tuy nhiên bản đang nằm trong WAL/snapshot hiện tại có thể còn đến khi chu kỳ retention kết thúc; phải quản trị các bản đó riêng.

## 31. Sự cố bảo mật, ransomware và nhu cầu giữ backup phục hồi

Backup deletion phải cân bằng giữa **privacy minimization** và **resilience**. Ransomware thường tìm cách phá backup; một hệ thống tự xóa mọi bản sao khi tài khoản ứng dụng yêu cầu có thể làm tăng nguy cơ mất dữ liệu nghiêm trọng.

### Kiểm soát trước delete nhạy cảm

- Tách role quản trị backup, restore và retention/hold.
- Giới hạn key destruction và quyền delete bằng policy và approvals độc lập.
- Giữ recovery copies được bảo vệ theo RPO/RTO và chính sách chống xóa phá hoại.
- Cảnh báo bất thường về volume delete, disabling object lock hoặc key policy changes.
- Định nghĩa quy trình khẩn cấp có thẩm quyền khi có incident, không dùng account/service thường để bypass guardrails.
- Kiểm thử restore định kỳ trong vùng cách ly, **bao gồm deletion reconciliation**, không chỉ mở được database.
- Không đặt bản test restore có raw production data vào mạng/role ít bảo vệ.
- Reconcile những backup vừa được phục hồi và các bản export được tạo cho forensic.

### Phân biệt nội dung bị xóa và backup phục vụ điều tra

Một bản forensic copy có thể được tạo cho incident có purpose/owner/hold riêng. Điều đó không tự cho phép dùng nó làm test fixtures hoặc phân tích sản phẩm. Khi investigation/hold kết thúc, phải đánh giá retention và disposition của bản forensic thay vì để mãi trong một bucket incident.

## 32. Monitoring và các chỉ số đo hiệu quả

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| **Backup inventory completeness** | Tỷ lệ backup sets/copies/versions có owner và location | Offsite/media không được catalog ghi nhận. |
| **Retention policy coverage** | Artifact có rule/trigger hợp lệ | Backup mồ côi không có điểm kết thúc. |
| **Expired but not disposed count** | Số backup đã đến hạn vẫn còn | Hold không rõ, job lỗi, policy drift. |
| **Pending lock expiry count** | Object bất biến chờ hết khóa | Cấu hình lock dài hơn policy cần. |
| **Active hold/exception age** | Hold kéo dài, thiếu review | Dữ liệu bị giữ vô hạn không có owner. |
| **Recovery dependency conflicts** | Số yêu cầu xóa bị chặn bởi backup chain | Chu kỳ backup/retention thiết kế không phù hợp. |
| **Physical copy deletion completion** | Tỷ lệ copies/versions đã xác minh | Chỉ xóa primary, DR còn lại. |
| **Partial/failed deletion requests** | Số yêu cầu chưa hoàn thành theo scope | Lỗi API, vendor chưa xác nhận, permissions. |
| **Provider attestation backlog** | Số bản SaaS/vendor chưa có kết quả | Contract/đường chứng minh chưa đủ. |
| **Unknown copy locations** | Bản không có locator đầy đủ | Manual exports, shadow backups. |
| **Key dependency conflicts** | Khóa chung chặn crypto-erasure an toàn | DEK/KEK scope quá rộng. |
| **Restore tests with current decisions** | Tỷ lệ restore drills reapply deletion/correction/ACL | Recovery có thể hồi sinh record đã xóa. |
| **Restored deleted-record findings** | Dữ liệu đã delete còn được phục vụ sau restore test | Release gate thiếu/bị bypass. |
| **Data subject request backup exceptions** | Yêu cầu xóa liên quan bản backup chưa thể xử lý vật lý | Cần minh bạch và next-review trigger. |
| **Unauthorized delete attempts** | Actor không có thẩm quyền cố xóa vault/key | Nguy cơ ransomware hoặc IAM drift. |
| **Recoverability after deletion** | Restore points còn đáp ứng objectives | Job xóa gây mất khả năng khôi phục. |

**Không lấy “tổng số file backup xóa trong tuần” làm thước đo thành công.** Xóa nhiều có thể là sai nếu phá recovery hoặc hold; không xóa gì cũng sai nếu hàng trăm backup hết hạn vẫn tồn tại không lý do.

### SLO theo mục tiêu đã duyệt

Các mục tiêu nội bộ có thể nói đến **phạm vi inventoried, thời gian xử lý sau eligibility, thời gian xác minh cross-region và tỷ lệ restore gate PASS**. Không tự gán một SLA pháp lý cho mọi dữ liệu. Một bản immutable có thể có trạng thái hợp lệ là **đang chờ hết khóa nhưng quyền đã bị hạn chế và có lịch tự đối soát**.

## 33. Bộ kiểm thử Delete backup từ policy tới restore

| Test scenario | Kết quả mong đợi |
| --- | --- |
| Backup đã quá eligibleAfter nhưng còn active hold | DELETE bị BLOCK, reasonCode và owner rõ. |
| Backup chưa hết retention | Không có thao tác xóa vật lý. |
| Retention registry không sẵn sàng | Fail-safe/REVIEW, không tự suy đủ điều kiện. |
| Xóa full backup còn incremental phụ thuộc | Preflight báo dependency, không phá restore point chưa được duyệt. |
| Differential cần full base cũ | Dependency graph phát hiện. |
| PITR log segment bị chọn xóa | Kiểm tra recovery interval có bị gián đoạn không. |
| Synthetic full tạo xong nhưng chưa restore thử | Không coi bản mới là thay thế an toàn khi thiếu verification. |
| Object store có noncurrent versions | Delete một current key chưa được báo xóa hết backup. |
| Replica ở DR region phản hồi chậm | Yêu cầu PARTIAL/VERIFYING, có retry và reconciliation. |
| Account phụ chứa bản export thủ công | Copy discovery nêu gap, không báo coverage 100%. |
| Immutable lock chưa hết hạn | PENDING_LOCK_EXPIRY, không bypass khi chưa có thẩm quyền/khả năng. |
| Hold đặt mới sau approval | Execution recheck chặn deletion. |
| Target object path được tái sử dụng | Không xóa object generation khác bản phê duyệt. |
| Retry duplicate deletion job | Idempotent, không mở rộng scope hoặc ghi sai outcome. |
| Provider trả 404 cho một locator | Xác minh version/copy registry, không suy toàn bộ dữ liệu đã mất. |
| Thao tác key disable thay vì destruction | Trạng thái không bị nhầm là crypto-erasure hoàn tất. |
| KEK dùng chung với backup đang giữ | Crypto-erasure bị chặn khi có phụ thuộc chưa giải quyết. |
| Backup encrypted nhưng logical dump plaintext còn | Evidence phát hiện dữ liệu ngoài encryption scope. |
| Deletion ledger chỉ nằm trong backup cũ | Restore gate phát hiện thiếu nguồn quyết định hiện hành. |
| Restore trước thời điểm một record bị xóa | Reapply quyết định xóa trước khi phục vụ. |
| Restore trước khi account bị khóa | Không làm account hoạt động lại trái chính sách. |
| Restore có policy label phiên bản cũ | Reapply classification/handling hiện hành. |
| Restore chứa secret đã revoke | Secret không được dùng lại, IAM được đối soát. |
| Restore tới QA để test | Isolated permissions, masking/synthetic khi cần, không tự export raw. |
| Search index/cache dựng từ snapshot cũ | Rebuild/invalidate, record đã xóa không hiển thị. |
| Legal hold chỉ áp một record trong backup chung | Không hủy toàn set khi chưa đánh giá tách phạm vi. |
| Vendor chỉ cung cấp lịch hết hạn | Report đúng trạng thái scheduled/attested, không xác nhận physical deletion. |
| Offline tape chờ vòng xử lý | Có inventory/custody và planned disposition evidence. |
| Backup delete xong làm hỏng RPO/RTO | Kiểm thử phải FAIL và cảnh báo phục hồi trước khi công bố hoàn thành. |
| Catalog thay đổi trong lúc job chạy | Execution fail-safe nếu scope/version không còn đúng. |
| Job log vô tình chứa tên khách hàng/key | Audit safety test phát hiện; không ghi raw refs/secret không cần. |
| Một backup đã hết hạn nhưng media chưa sanitization | Báo rõ logical vs physical/cryptographic trạng thái. |

### Kiểm thử đặc biệt: drill phục hồi sau khi xóa

Tạo **synthetic dataset** gồm các record giả, chạy full + incremental backups trong sandbox. Sau khi tạo một điểm backup, **xóa hoặc hạn chế sử dụng một record ở hệ thống thử nghiệm** với decision ledger; restore về snapshot cũ trong mạng cách ly. Bộ kiểm thử phải chứng minh **record thuộc deletion decision không còn được phục vụ**, trong khi các bản ghi được giữ hợp lệ và recovery point cần thiết vẫn khôi phục thành công.

Không dùng dữ liệu khách hàng thật để kiểm thử xóa/restore hoặc cố tình xóa bản backup production khi chưa có phê duyệt/đánh giá dependency. **Kiểm thử negative cases quan trọng hơn chỉ chạy một chuỗi happy path**.

## 34. Bài tập tình huống: yêu cầu xóa dữ liệu và backup bất biến

Một nền tảng thương mại điện tử có kiến trúc:

~~~text
customer-service:
  customerRef, name, contact, address, accountPreferences

order-service:
  orderRef, customerRef, shipmentStatus, transactionRecords
  some transaction record classes have retention obligations

support-service:
  ticketRef, customerRef, freeText, attachmentRefs

database backup:
  weekly full backup F0
  daily incremental I1 ... I6
  hourly WAL/PITR segments
  backup vault with immutable objects for a defined period

storage copies:
  primary backup vault in region A
  replicated vault in region B
  monthly cold archive snapshot in account C
  older SQL logical dump on vendor-managed storage
  occasional test restores into QA

key management:
  one customer-data KEK shared by several backup sets
  KMS key also used for transaction records with active obligations

restore:
  infrastructure team restores DB and immediately opens support APIs
  current account deletion events are stored only in the live database

new request:
  customer C-17 has a verified deletion request
  eligible contact/profile data may be deleted
  transaction documents associated with the customer remain subject
  to separate retention and a scoped active hold

incident:
  support export from last month contains raw phone and ticket text
  previous QA restore still holds a copy of production data

proposal from developer:
  delete full backup F0 and destroy shared KEK now
  mark request COMPLETED because customer row disappears in live DB
~~~

### Yêu cầu bài tập

1. Vẽ **data map và copy lineage** cho primary, DR, archive, vendor, WAL, QA và exports.
2. Phân biệt **live deletion, backup set deletion, selective record purge, crypto-erasure và restore suppression**.
3. Giải thích vì sao không được tùy tiện xóa **F0** hoặc hủy **shared KEK**.
4. Thiết kế **retention + hold eligibility**, nêu rõ record classes nào còn nghĩa vụ lưu.
5. Thiết kế cách đưa **deletion ledger ra ngoài snapshot cần phục hồi**, gắn policy version và source revision.
6. Tạo **restore gate** không cho mở hỗ trợ trước khi reapply deletion/correction/permissions.
7. Nêu phương án khi vault đang **immutable** và không hỗ trợ xóa từng record.
8. Lập manifest các **physical copies** và cách lấy evidence từ vendor/offline/DR.
9. Đề xuất **IAM, KMS, approvals, break-glass, audit** theo phạm vi.
10. Xây **test matrix/metrics** chứng minh khách không bị hồi sinh sau restore trong khi recovery vẫn hoạt động.

## 35. Hướng giải tham khảo cho tình huống

### Bước 1 – Xác định đúng phạm vi và record class

Khách yêu cầu xử lý thông tin thuộc contact/profile có thể đủ điều kiện, nhưng **không được xóa vô điều kiện transaction records hoặc tài liệu đang có hold hợp lệ**. Data owner đánh giá từng record class, purpose, legal/contract obligations và các quyết định restriction/correction liên quan.

### Bước 2 – Không phá backup chain hoặc khóa chung

F0 còn là base của I1–I6 và có thể phục vụ WAL/PITR. Hủy F0 có thể làm mất nhiều restore points. KEK còn dùng cho transaction records và backup khác, nên hủy để xử lý một contact có thể làm mất dữ liệu phải giữ. Recovery owner phải mô phỏng impact/restore; key administrator xác định full dependency trước bất kỳ đề xuất crypto-erasure nào.

### Bước 3 – Thu hẹp active data và bản sao đang đọc được

Thực thi SoR disposition được duyệt; cập nhật account/service permissions, search index/cache/analytics đúng scope; xem **raw support export và QA clone** có đủ điều kiện xóa/giảm dữ liệu và xử lý riêng. Không coi snapshot immutable là lý do giữ tiếp bản QA đang mở quyền rộng.

### Bước 4 – Backup không thể selective purge ngay

Đánh giá khả năng engine hỗ trợ selective removal an toàn; nếu không, giữ backup theo khoảng retention/immutability đã xác định với **restricted access, purpose-limited restore và scheduled aging out**. Nếu cần giữ một phần vì hold, ghi exception rõ và review lại khi hold kết thúc; không dùng flag “privacy deleted” để che dữ liệu còn nằm trong vault.

### Bước 5 – Restore gate

Chuyển deletion/correction/hold decisions tới **registry đáng tin độc lập với backup cũ**. Restore vào isolated environment, verify chain/keys; áp decision ledger theo record class; reapply IAM/secrets/classification; kiểm tra absence của contact đã xóa và retention của transaction record; chỉ promote sau khi PASS.

### Bước 6 – Evidence theo copy

Ghi trạng thái từng vùng A, B, account C, vendor dump, WAL và QA; theo dõi lock expiry, vendor confirmation và access restrictions. Không báo tất cả bị xóa khi DR còn object hoặc vendor mới hứa sẽ xử lý. Khi mỗi copy đủ điều kiện, thực thi theo exact version/manifest và verify lại.

### Bước 7 – Kết quả có thể báo cáo

Một thông báo nội bộ hợp lệ có thể tách: **live contact records đã xử lý; export QA đã được xử lý nếu có evidence; backup cũ còn theo retention/hold, quyền bị hạn chế và restore gate đã kiểm thử; lịch xử lý từng backup copy đã được gắn owner**. Tùy nghĩa vụ áp dụng, truyền đạt chính xác cho người yêu cầu những giới hạn có thẩm quyền, tránh hứa “không còn một byte nào” khi thực tế chưa xác minh.

### Bước 8 – Test bằng dữ liệu giả

Thử deleted subject C-17 từ snapshot cũ phải bị suppress đúng, còn transaction records thuộc hold không bị xóa; tính đúng của incremental chain và RPO/RTO vẫn được chứng minh. Kiểm thử khi ledger unavailable: **không được mở restored production để phục vụ** như thể không có quyết định xóa.

## 36. Sai lầm phổ biến khi xóa backup

| Anti-pattern | Vì sao sai hoặc nguy hiểm | Hướng cải thiện |
| --- | --- | --- |
| Xóa customer row ở primary là đã hoàn thành mọi nơi | Backup/index/exports/vendor có thể còn | Copy lineage và scoped disposition evidence. |
| Backup không phải dữ liệu cá nhân vì chỉ dùng để restore | Có thể đọc được và chứa hồ sơ cũ | Classification, IAM, retention và access restrictions. |
| Một Delete API success nghĩa là mọi version bị xóa | Noncurrent versions/replicas có thể còn | Version-aware verification và inventory. |
| Đánh dấu completed khi job mới được schedule | Chưa có outcome/evidence | Phân biệt SCHEDULED/EXECUTED/VERIFIED. |
| Xóa full base theo ngày tạo | Phá incremental/differential/PITR chain | Dependency graph và recovery impact test. |
| Xóa mọi backup vì một record có yêu cầu xóa | Mất dữ liệu khác và vi phạm hold | Scoped eligibility và selective/reapply alternatives. |
| Sửa binary backup bằng regex rồi tin còn restore được | Corruption, checksum và chain invalid | Vendor-supported method hoặc rebuild/validate. |
| Hủy KEK shared để crypto-erase một người | Nhiều backup/hồ sơ hợp lệ có thể mất | Key dependency/scope review. |
| Revoke key grant là đã xóa bytes | Ciphertext và alternate access có thể còn | Báo đúng access-revoked, không physical deleted. |
| Rewrap DEK giải quyết tất cả key compromise | DEK cũ có thể vẫn dùng được | Incident/key-specific re-encryption và scope review. |
| Immutable backup không cần retention review | Lock có thể dài quá cần và không có owner | Thiết kế retention/exception/review từ đầu. |
| Bypass WORM/hold để đóng ticket | Có thể trái yêu cầu hoặc phá resilience | Chặn, escalate, document limitation và lifecycle plan. |
| Để hold mãi vì người đặt không rõ | Gây giữ dữ liệu vô thời hạn | Hold authority, scope, review trigger. |
| Xóa primary và quên DR/vendor | Bản copy ngoài vùng vẫn tồn tại | Reconcile every physical locator. |
| Chỉ kiểm tra current object | Noncurrent version vẫn có thể đọc | Version-aware list/delete/verification. |
| Xóa snapshot được coi là secure media purge | Backend GC/flash semantics khác | Phân biệt mức bảo đảm và provider evidence. |
| Backup chuyển sang archive là coi như đã xóa | Vẫn giữ bản đọc được trong điều kiện cho phép | Catalog retention và disposition của archive. |
| Restore xong mở traffic ngay | Dữ liệu đã xóa/ACL cũ xuất hiện lại | Isolated restore + decision reconciliation gate. |
| Ledger quyết định xóa nằm trong backup cũ | Snapshot cũ không biết xóa mới | Independent trusted ledger/replay feed. |
| Quên cache/search/queue sau restore | Dữ liệu cũ còn được phục vụ | Derived copies reconciliation. |
| Kết luận xóa sạch khi vendor mới hứa sẽ làm | Không có bằng chứng thực thi | Provider-attested/scheduled state với next review. |
| Cho test restore truy cập raw backup | Tạo kho dữ liệu nhạy cảm mới | Isolation, synthetic/masking, TTL, owner. |
| Rút ngắn retention chỉ vì thiếu storage | Có thể phá hold/recovery | Governance review và capacity planning. |
| Ghi email/PII vào deletion evidence | Audit trở thành bản sao mới | Opaque refs và metadata-only logs. |
| Cho một admin xóa cả vault và KMS key | Dễ phá toàn bộ recovery, ransomware | Separation of duties và least privilege. |
| Chỉ đếm số backup xóa, bỏ qua restore viability | Có thể thành công về dung lượng nhưng thất bại khôi phục | Theo dõi RPO/RTO và restore drills. |

## 37. Checklist tự đánh giá

- Tôi có phân biệt **xóa backup set** và **xóa record trong một backup**?
- Tôi hiểu **logical deletion, delete marker, physical deletion, crypto-erasure, access revoke và restore suppression** khác nhau?
- Tôi biết tại sao backup có thể giữ dữ liệu sau khi SoR đã xóa hợp lệ?
- Backup catalog có **owner, source, record class, label, versions, regions, policy, keys và dependencies**?
- Có inventory cả **full/incremental/differential/PITR, replicas, archive, offline media, vendor và QA copies**?
- Tôi đã xác định đúng **purpose, retention trigger, legal hold, exception và eligibility** trước khi đề xuất xóa?
- Hold có **thẩm quyền, phạm vi và review trigger**, không phải flag tùy ý?
- Có **dependency graph** và đánh giá xóa ảnh hưởng restore points, RPO/RTO thế nào?
- Tôi không xóa **full base** khi incremental/PITR còn phụ thuộc?
- Tôi biết **selective removal không phải tính năng mặc định** của mọi backup engine?
- Nếu không xóa chọn lọc được, có phương án **restricted backup retention và restore-time suppression** theo quyết định?
- Tôi đã thiết kế **deletion ledger/tombstone** giữ quyết định mới **ngoài backup cũ**?
- Restore có chạy trong **isolated environment**, không đưa lên production trước khi reconciliation PASS?
- Có reapply **deletion, correction, ACL, classification, secret revocation và retention** sau restore?
- Search index/cache/exports/OCR/QA copy có được xem là bản khác cần xử lý không?
- Object versioning và replication được xử lý theo **exact version/generation**, không chỉ path?
- Có phân biệt **API delete accepted, job scheduled, verified physical deletion và provider attested**?
- Tôi có hiểu **immutable/WORM/object lock** và giới hạn xóa trước thời hạn?
- Một đề xuất crypto-erasure có xem **DEK/KEK, key backup, alternate wraps, plaintext copies và key scope**?
- Tôi không hủy **shared KEK** gây mất hồ sơ có retention hoặc hold?
- Có phân quyền riêng cho **request, approve, execute, verify và audit**?
- Có **idempotency, pre-execution recheck và partial failure state** cho từng bản backup/copy?
- Vendor/offline media có **attestations, owner và lịch disposal**, không bị bỏ ngoài scope?
- Evidence có nêu **đã xác minh gì và chưa xác minh gì**, không tuyên bố quá mức?
- Retention hoặc lock expiry có **lịch đối soát** để bản chưa xóa không ở mãi?
- Test có chứng minh **record đã xóa không hồi sinh khi restore**, trong khi dữ liệu phải giữ vẫn hợp lệ?
- Có kiểm thử **recovery availability, cross-region, old policy, new hold, key dependency và tenant isolation**?
- Metrics có phản ánh **expired backups, partial deletions, copy coverage, restore suppression và remaining recoverability**?
- Tôi có thể giải thích cho stakeholder vì sao **backup deletion vừa là bảo vệ quyền dữ liệu vừa là quản trị khả năng phục hồi**, không phải chỉ lệnh remove file?

## 38. Bản ghi nhớ triển khai ngắn

Đối với một hạng mục **Delete backup**, nhóm triển khai nên có **bốn artifact quản trị**:

1. **Backup inventory & dependency manifest:** các tập, phiên bản, vùng, khóa, bản sao và restore dependency.
2. **Eligibility & approval decision:** căn cứ retention/hold, purpose, recovery impact và người phê duyệt.
3. **Execution & verification ledger:** mỗi copy đã làm gì, trạng thái nào, evidence nguồn nào và exception gì.
4. **Restore reconciliation plan:** cách áp xóa/correction/quyền hiện hành nếu bản backup cũ được dùng trước khi hết vòng đời.

Nếu thiếu một trong bốn, tuyên bố “backup đã được xóa an toàn” có thể không đủ cơ sở: hoặc **xóa sai thứ vẫn cần**, hoặc **còn bản sao chưa biết**, hoặc **dữ liệu được khôi phục sau quyết định xóa**.

**Kết quả học tập mong đợi:** người học có thể thiết kế quy trình **Delete backup** theo data inventory, phân loại và retention; đánh giá điều kiện xóa toàn tập so với xóa chọn lọc một record; bảo vệ backup chains và legal holds; hiểu giới hạn của immutability, object versioning, crypto-erasure và SaaS providers; thực thi xóa có phê duyệt, least privilege, idempotency và bằng chứng theo từng bản sao; đồng thời xây dựng deletion ledger và restore reconciliation để **không làm dữ liệu đã xóa hợp lệ hồi sinh và không đánh đổi khả năng phục hồi một cách thiếu kiểm soát**.
