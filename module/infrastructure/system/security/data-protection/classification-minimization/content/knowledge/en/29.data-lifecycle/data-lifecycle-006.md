# Archive data

Trong chương **Data lifecycle** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **archive data** là hoạt động **chuyển dữ liệu ít cần truy cập thường xuyên từ vùng xử lý hoạt động sang một nơi lưu trữ có quản trị**, nhằm giữ lại **đúng phần thông tin cần thiết, trong đúng thời hạn và phạm vi được phép**, với cách truy xuất, bảo vệ, kiểm chứng, hết hạn và xóa có thể vận hành và kiểm toán. Một kho archive không phải “nơi đẩy mọi dữ liệu cũ vào rồi để mãi”: nếu không giới hạn mục đích và vòng đời, archive có thể trở thành bản sao nhạy cảm lớn hơn dữ liệu đang được phục vụ.

Trong hệ thống giao hàng, một đơn đã hoàn tất có thể không còn cần xuất hiện trong màn hình vận hành hằng ngày. Tuy nhiên, tổ chức có thể cần giữ lại một số chứng từ, trạng thái và kết quả đối soát cho mục đích đã được duyệt. Điều đó **không tự động đồng nghĩa** phải lưu toàn bộ số điện thoại, địa chỉ chi tiết, ghi chú hỗ trợ, session token hay tất cả log/debug vào kho archive. Ngược lại, nếu một số dữ liệu cần được bảo toàn theo một nghĩa vụ hoặc vụ việc hợp lệ, xóa quá sớm sẽ làm mất khả năng đối soát. Thiết kế archive phải cân đối **data minimization, classification, confidentiality/integrity/availability (C/I/A), nghĩa vụ, retention, khả năng phục hồi và chi phí**.

Bài học này dùng nhãn, trường dữ liệu và thời hạn minh họa. **Không có thời hạn lưu mặc định áp dụng cho mọi doanh nghiệp, quốc gia hoặc loại dữ liệu**. Các quy định, hợp đồng, căn cứ xử lý, quyền và nghĩa vụ cụ thể phải được các đầu mối có thẩm quyền xác minh cho trường hợp thật.

> **Nguyên tắc:** Archive là **một trạng thái của vòng đời dữ liệu**, không phải lý do thu thập thêm hoặc giữ vô hạn. Mỗi đối tượng được archive phải có **mục đích, owner, nhãn, phạm vi trường, trigger chuyển trạng thái, retention clock, điều kiện truy xuất, nguồn gốc, quy tắc xóa và bằng chứng thực thi**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **archive, backup, snapshot, cold storage, retention, legal hold, deletion và records management**.
2. Xác định các **trạng thái vòng đời**: active, inactive, eligible, archived, on-hold, retrieval, expired và disposed.
3. Thiết kế **archive eligibility** từ business event, data owner, purpose, label và nghĩa vụ, không chỉ dựa trên “đã cũ”.
4. Lập **archive inventory và data map** chứa asset ID, field labels, source, recipients, bản sao và lineage.
5. Chọn **projection tối thiểu** trước archive, tránh sao toàn bảng hoặc toàn payload không cần thiết.
6. Thiết lập **retention triggers, expiration, hold, review và deletion** theo policy được phê duyệt.
7. Giải thích bảo mật archive: IAM/ABAC, tenant scope, encryption/KMS, immutability, metadata và logging.
8. Thiết kế **archive manifest, checksums, integrity verification, schema version và provenance**.
9. Xử lý **restore, temporary retrieval, replay, rehydration**, kèm tái kiểm tra nhãn, quyền, retention và deletion state.
10. Phân biệt các lựa chọn lưu trữ nóng/ấm/lạnh với **phân loại nhạy cảm**; một tier rẻ không tự an toàn.
11. Xây luồng minh họa bằng **SQL, YAML, Java/Spring Boot và Mermaid**, có quyền và idempotency.
12. Thiết kế kiểm thử failure, disaster recovery, legal hold, data subject requests, cost, performance, monitoring và audit.

## 2. Archive là gì?

**Archive** là sự tổ chức và chuyển dữ liệu sang một kho/quy trình **ít được sử dụng trong nghiệp vụ hằng ngày** nhưng vẫn có lý do rõ ràng để lưu, tìm, khôi phục hoặc chứng minh tính toàn vẹn trong thời hạn đã duyệt.

Một hệ thống archive thường có:

- **Eligibility rule:** điều kiện bản ghi/tệp được chuyển.
- **Selection/projection:** dữ liệu thực sự cần lưu.
- **Archive storage:** lớp lưu và bảo vệ.
- **Catalog/index:** metadata đủ để tìm mà không đọc mọi raw payload.
- **Access policy:** ai được yêu cầu đọc hoặc khôi phục.
- **Integrity evidence:** checksum, version, số lượng bản ghi và chain of custody phù hợp.
- **Retention/hold engine:** thời hạn, điều kiện dừng/xóa và ngoại lệ có thẩm quyền.
- **Retrieval workflow:** truy xuất theo purpose, có thời hạn và audit.
- **Disposition workflow:** xóa/tiêu hủy hoặc chuyển bước tiếp theo, kèm xác minh.

### 2.1. Archive không mặc định là bản raw nguyên vẹn

Nhiều bản ghi có thể được archive dưới dạng **bộ chứng từ tối thiểu**, bản export giảm dữ liệu, hoặc record/document pack đã kiểm soát. Nếu mục đích cần giữ nguyên tính chứng cứ, phải xác định dữ liệu/phương thức bảo toàn cần thiết và giới hạn nơi nhận. Không nên tự biến mọi trường raw thành “bắt buộc giữ”.

### 2.2. Archive không phải data warehouse thứ hai

Analytics cần tổng hợp/khai thác thường xuyên, còn archive thường được thiết kế cho tra cứu hiếm, truy xuất có phê duyệt, đối soát hoặc nghĩa vụ. Nếu đội phân tích query archive tự do mỗi ngày, kiến trúc có thể đã sai tầng hoặc quyền.

### 2.3. Archive vẫn là dữ liệu đang được xử lý/lưu

Không hoạt động không có nghĩa hết nhạy cảm. Những bản sao cũ có thể chứa mật khẩu đã vô hiệu, số điện thoại đã đổi, địa chỉ cũ, tài liệu người dùng đã yêu cầu xóa hoặc secret vẫn hiệu lực. Mọi asset archive cần phân loại, kiểm soát và vòng đời.

## 3. So sánh archive, backup, snapshot, retention, legal hold

| Thuật ngữ | Mục đích chính | Tìm/truy xuất | Thời hạn và xóa | Điều không nên suy ra |
|---|---|---|---|---|
| **Archive** | Giữ dữ liệu ít dùng có mục đích được duyệt | Có catalog và retrieval workflow | Theo retention/hold của tài sản | Không tự là bản sao toàn bộ nguồn |
| **Backup** | Khôi phục hệ thống/dữ liệu sau lỗi | Restore theo phạm vi/khả năng backup | Theo backup/rotation và nghĩa vụ áp dụng | Không thay hồ sơ archive dễ tra cứu |
| **Snapshot** | Ghi trạng thái tại thời điểm | Phụ thuộc platform | Snapshot lifecycle | Không bảo đảm bất biến hoặc thời hạn theo luật |
| **Cold storage** | Tối ưu chi phí truy xuất hiếm | Có thể chậm/đắt hơn hot tier | Storage tier không tự định retention | “Cold” không nghĩa dữ liệu đã được phép giữ |
| **Retention policy** | Quyết định giữ bao lâu/vì sao | Áp cho nhiều kho | Đồng hồ/trigger/exception/xóa | Không phải storage mechanism |
| **Legal/approved hold** | Tạm ngưng disposition trong phạm vi có căn cứ | Hạn chế theo vụ việc/quyền | Review và release có thẩm quyền | Không mở quyền đọc cho mọi admin |
| **Deletion/disposition** | Kết thúc việc giữ/xử lý theo policy | Không còn phục vụ khi đã xử lý | Theo quy trình và evidence | Không chỉ ẩn khỏi UI |
| **Records management** | Quản trị hồ sơ, bằng chứng, lịch sử, tiêu hủy | Theo loại hồ sơ | Gắn nghĩa vụ và ownership | Không đồng nghĩa dump mọi database |

### 3.1. Backup không thể mặc định làm archive

Một backup image có thể khó tìm một record, có bản raw đầy đủ, chứa ACL/label cũ, được rotation theo RPO/RTO và cần restore toàn hệ thống để truy xuất. Archive có thể cần truy xuất chính xác record chứng từ, lineage, trạng thái hold và xóa theo policy.

### 3.2. Archive không thay backup

Kho archive có thể bị mất khóa, bị xóa nhầm, corruption hoặc mất vùng. Nếu yêu cầu recovery, vẫn cần chiến lược bảo vệ/bản sao phục hồi cho chính kho archive, không dùng “file đã nằm trên object storage” làm bằng chứng đã có DR.

### 3.3. Retention khác storage lifecycle rule

Một cấu hình tiering tự chuyển file từ hot sang cold sau một khoảng thời gian là **storage lifecycle**, chưa chứng minh đủ tính pháp lý/kinh doanh của retention. Cần mapping riêng tới record category, trigger và obligations.

### 3.4. Legal hold không được dùng bừa

Một hold hợp lệ có thể tạm ngưng xóa đối với tập records nhất định. Nếu áp hold toàn kho vĩnh viễn không review, data minimization thất bại. Phải có owner, scope, basis, event start/release và audit.

## 4. Các trạng thái vòng đời một bản ghi

Mẫu state machine minh họa:

~~~mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Inactive: nghiệp vụ kết thúc
    Inactive --> Eligible: thỏa điều kiện và policy
    Eligible --> ArchivePending: tạo job có phê duyệt
    ArchivePending --> Archived: write, verify, catalog
    ArchivePending --> Inactive: validation failed / retry
    Archived --> TemporarilyRetrieved: quyền tra cứu hợp lệ
    TemporarilyRetrieved --> Archived: hết phiên, dọn bản tạm
    Archived --> Hold: hold được duyệt
    Hold --> Archived: release và reevaluate retention
    Archived --> Expired: retention clock hoàn tất
    Expired --> DispositionReview: kiểm tra nghĩa vụ/hold/copies
    DispositionReview --> Disposed: purge + evidence
    DispositionReview --> Archived: chưa đủ điều kiện
    Disposed --> [*]
~~~

### 4.1. Business state và storage state khác nhau

Đơn DELIVERED chưa chắc đã đóng mọi xử lý: có thể còn hoàn tiền, dispute, đối soát. Bản ghi được archive phải xét **record family và trigger** chứ không chỉ một cờ status.

### 4.2. “Archived” không tự bằng “đã xóa khỏi nguồn”

Có thể phải trải qua copy, verify, commit catalog rồi mới purge bản operational theo policy. Trong giai đoạn song tồn, cả hai bản raw đều cần quyền và retention tạm thời.

### 4.3. “Expired” chưa phải “đã xóa”

Một record đạt ngày hết hạn có thể còn legal hold hoặc phải xử lý bản sao. State Expired là tín hiệu cần disposition; chỉ đánh dấu Disposed sau khi hành động và xác minh đủ theo quy trình.

### 4.4. Temporary retrieval tạo dữ liệu mới

Nếu operator tải file từ cold archive rồi mở trong BI/desktop, xuất hiện bản sao/working data có TTL và quyền riêng. Một retrieval đúng không có nghĩa bản sao đó được giữ vô hạn.

## 5. Xác định mục đích lưu archive

Một archive policy tốt bắt đầu bằng **mục đích giữ**; lưu vì “để có thể dùng sau này” thường quá rộng nếu không được đánh giá.

Ví dụ mục đích có thể được phê duyệt:

- Đối soát chứng từ giao dịch hoặc hoàn tất đơn.
- Giải quyết dispute/complaint trong giới hạn cụ thể.
- Lưu hồ sơ vận hành/chứng cứ được xác định.
- Thực hiện nghĩa vụ lưu trữ theo quy định/hợp đồng áp dụng.
- Bảo toàn bản release/source artifact cho audit được phép.
- Giữ dấu vết thay đổi policy/label đã phê duyệt.
- Phục vụ điều tra sự cố trong case/hold có scope.

### 5.1. Purpose phải đủ cụ thể

“Compliance”, “security” hoặc “business needs” là nhãn quá rộng nếu không xác định asset, phạm vi dữ liệu, trigger, retention, recipients và authority. Một policy “giữ mọi log vì bảo mật” có thể đi ngược minimization.

### 5.2. Purpose không tự phát sinh từ kỹ thuật

Việc object storage rất rẻ hoặc hỗ trợ cold tier không tạo quyền lưu dữ liệu khách thêm nhiều năm. Chọn công nghệ sau khi đã xác định purpose và lifetime.

### 5.3. Phân nhóm record families

Một đơn có thể có:
- Operational contact phục vụ giao hàng.
- Chứng từ trạng thái/đối soát.
- Payment references.
- Support notes.
- Raw debug traces.
- Fraud/security case evidence.

Các nhóm này **không nhất thiết có cùng retention clock, quyền, nhãn hoặc nhu cầu archive**. Không dùng một bảng orders làm đơn vị giữ mọi field đồng loạt nếu mục đích khác nhau.

## 6. Archive eligibility: khi nào bản ghi được chuyển?

Eligibility phải là **quy tắc nghiệp vụ + retention + scope + integrity**, không phải cron “bản ghi trên 90 ngày”.

### 6.1. Tín hiệu thường gặp

- Transaction hoàn tất và bước đối soát cần thiết đã đóng.
- Không còn workflow active phụ thuộc raw fields.
- Data owner phê duyệt loại hồ sơ cần archive.
- Chứng từ/source đã đạt trạng thái cuối phù hợp.
- Record có label/provenance/schema hợp lệ.
- Không có migration hoặc data quality issue nghiêm trọng chưa giải quyết.
- Target tier đáp ứng classification, security, recovery và purpose.
- Retention clock và legal hold status đã xác định.

### 6.2. Mẫu bảng quyết định

| Điều kiện | Ví dụ | Kết quả |
|---|---|---|
| Đơn còn active delivery | Chưa giao | Chưa archive theo luồng này |
| Đã giao nhưng dispute chưa đóng | Có yêu cầu điều tra | Hold/route đúng case policy |
| Đã đóng + chứng từ đối soát đủ | Hoàn tất nghĩa vụ hoạt động | Đánh giá eligible |
| Thiếu label của attachment | Unknown | Review trước chuyển/phát hành |
| Có temporary legal hold hợp lệ | Dữ liệu trong scope case | Chuyển/lưu theo cơ chế hold được duyệt |
| Không có mục đích giữ contact raw | Chỉ cần status/receipt | Omit/purge raw theo policy |
| Record đã được xử lý deletion | Không còn được giữ | Không hồi sinh trong archive |

### 6.3. Eligibility không tạo permission

Một job chạy với credential quản trị không có nghĩa được truy vấn/copy mọi bản ghi. Archive service cần workload identity, scope, field projection và audit.

### 6.4. Job idempotency

Cron có thể chạy lại hoặc mất mạng giữa chừng. Cần stable recordRef/version, manifest ID, staging state và kiểm chứng trước commit để tránh nhân đôi hồ sơ hoặc xóa nguồn trước khi archive bền vững.

## 7. Chọn trường tối thiểu trước khi archive

Data minimization quan trọng nhất **trước khi tạo bản sao lâu dài**.

Một dataset giả lập:

| Trường nguồn | Nhãn ví dụ | Nhu cầu hoạt động | Có cần trong archive chứng từ? |
|---|---|---|---|
| order_ref | Internal | Định vị đơn | Có thể cần |
| delivery_status_final | Internal | Trạng thái cuối | Có thể cần |
| completed_at | Internal | Mốc thời gian | Có thể cần |
| settlement_ref | Confidential theo rubric | Đối soát | Theo mục đích |
| recipient_phone | Confidential | Liên lạc | Thường không cần sau giao hàng, tùy nghĩa vụ |
| full_shipping_address | Confidential | Giao hàng | Có thể chỉ cần khu vực hoặc chứng từ đã duyệt |
| support_free_text | Unknown/mixed | Hỗ trợ | Không tự mang sang archive chung |
| payment_credential | Restricted | Xử lý an toàn riêng | Không đưa vào archive chứng từ thông thường |
| raw_http_payload | Potentially sensitive | Debug tạm | Thường không cần |
| final_receipt_ref | Theo hồ sơ | Chứng minh hoàn tất | Cần nếu policy yêu cầu |

### 7.1. Projection thay vì SELECT *

Một archive package phục vụ đối soát có thể chỉ cần orderRef, final state, timestamp, authorized settlement reference và evidenceRef. Không sao raw contact từ operational table nếu không cần.

### 7.2. Tách tệp có nghĩa vụ khác

Nếu support case cần giữ ghi chú điều tra trong thời hạn được duyệt, đặt trong case archive có access/hold riêng. Đừng trộn trong mọi order archive rồi mở cho nhân viên Finance.

### 7.3. Hash/masked không tự vô danh

Một orderRef, masked phone hoặc HMAC reference vẫn có thể liên kết tới cá nhân theo các nguồn khác. Đánh giá label và retention riêng; không tự coi Public.

### 7.4. Retention rule phải áp cả field, document và copy

Một table-level policy duy nhất có thể giữ lâu cả những field không còn purpose. Nếu hệ thống không thể xóa theo field trong archive, cân nhắc **đóng gói tách record families** để có thể dispose đúng hạn.

## 8. Data classification và nhãn trong archive

Archive phải giữ **effective label hoặc metadata đủ để áp chính sách hiện hành**, không chỉ raw bytes.

### 8.1. Bảo vệ theo C/I/A

- **Confidentiality:** ai được xem raw record/chứng từ, cách chia sẻ và encryption.
- **Integrity:** dữ liệu lưu phải được kiểm tra checksum/provenance, không sửa ngầm.
- **Availability:** dữ liệu cần có khi được phép truy xuất; tier cold có retrieval delay và recovery policy.

### 8.2. Compartment và purpose

Một bản lưu Restricted thuộc compartment fraud không tự mở cho bất cứ ai có “clearance cao”. Need-to-know, case assignment, purpose và legal constraints vẫn có hiệu lực.

### 8.3. Label inheritance và thay đổi nhãn

Khi nguồn được nâng nhãn, bản archive và các exports có thể cần review lại. Khi output đã giảm dữ liệu, có thể đánh giá label mới cho output nhưng không tự hạ nguồn vì đã bỏ một field.

### 8.4. Nhãn Unknown

Một file attachment chưa được phân loại không nên chuyển vào khu vực truy cập rộng chỉ vì cũ. Đánh dấu Unknown/Review và baseline bảo thủ theo policy.

### 8.5. Quyền đọc archive khác quyền quản trị storage

Một operator có thể quản trị bucket, jobs và recovery mà không có nhiệm vụ đọc bản rõ khách hàng. Tách roles/keys và dùng break-glass phù hợp khi cần truy xuất nội dung.

## 9. Cấu trúc archive package và catalog

Một archive tốt không phải tập file đặt tên tùy ý, mà có **catalog và manifest** hỗ trợ tìm, kiểm chứng, hết hạn và xóa.

Ví dụ cấu trúc logic:

~~~text
archive-domain/
  objectRef: opaque-id
  category: completed-order-evidence
  sourceAssetRef: orders
  recordRef: opaque-order-reference
  sourceVersion: 17
  schemaVersion: archive-order-v2
  policyVersion: archive-policy-v4
  classification: CONFIDENTIAL
  retentionTrigger: event:case-closed
  retentionRuleRef: approved-rule-id
  holdRefs: []
  payloadRef: controlled-object-location
  checksum: approved-digest-algorithm-and-value
  createdAt: timestamp-with-timezone
  expiresAt: derived-by-approved-policy
  accessProfile: restricted-evidence-review
  deletionState: active
~~~

### 9.1. Catalog tránh mở raw để tìm dữ liệu

Một reviewer có thể cần tìm hồ sơ theo business key được kiểm soát. Catalog nên chứa **tham chiếu tối thiểu hoặc index được bảo vệ**, không sao toàn số điện thoại/tên vào bảng search công khai.

### 9.2. Manifest và payload phải liên kết an toàn

Manifest nên ghi hash/checksum của payload, version, size, format, số bản ghi khi phù hợp và location ref. Không ghi secret/PII raw vào object key hoặc metadata được gửi ra nhiều logs.

### 9.3. Metadata cũng có classification

Object key tên customer-fullname-phone-... hoặc tags chứa email có thể lộ dữ liệu qua storage console và audit. Dùng opaque IDs và quyền cho catalog.

### 9.4. Referential integrity

Nếu archive nhiều tệp trong một case, cần manifest liệt kê quan hệ và trạng thái hoàn tất. Một payload lẻ không được xem là đã archive đầy đủ nếu thiếu chứng từ bắt buộc.

## 10. Kiến trúc luồng archive an toàn

~~~mermaid
flowchart TD
    A["Operational source / verified data contract"] --> B["Eligibility service"]
    C["Retention policy, labels, legal hold"] --> B
    D["Data owner approved projection"] --> B
    B --> E{"Eligible and authorized?"}
    E -->|No / Unknown| F["Keep in controlled source / review"]
    E -->|Yes| G["Scoped extract / transform / minimize"]
    G --> H["Stage protected archive package"]
    H --> I["Checksum, schema, completeness validation"]
    I --> J{"Verified?"}
    J -->|No| K["Retry / quarantine with audit"]
    J -->|Yes| L["Commit immutable/versioned object"]
    L --> M["Write catalog + manifest + retention state"]
    M --> N["Verify readable authorized retrieval"]
    N --> O{"Source purge allowed?"}
    O -->|No| P["Track two copies and separate expiry"]
    O -->|Yes| Q["Purge operational copy per approved policy"]
    M --> R["Controlled retrieval and audit"]
    R --> S["Temporary scoped release"]
    M --> T["Hold / retention / disposition process"]
    T --> U["Delete or resolve hold with evidence"]
~~~

### 10.1. Commit không đồng nghĩa chuyển thành công nếu chưa verify

Trước khi xóa nguồn cần có **bằng chứng đã ghi, checksum đúng, manifest đủ, metadata trùng scope, khả năng đọc/khôi phục tương ứng**. Không xóa sau mỗi upload HTTP 200 mà không kiểm tra tính đầy đủ.

### 10.2. Không giữ hai bản raw lâu hơn cần thiết

Khi archive thành công và có quyền purge nguồn, vận hành cần thực hiện purge theo policy thay vì để cả operational và archive tồn tại vô hạn. Thời gian song tồn phải rõ.

### 10.3. Transaction vượt hai kho không đơn giản

SQL DB và object storage thường không có một transaction chung. Dùng workflow state/idempotent steps và reconciliation, không giả định atomic move giữa hai hệ thống.

### 10.4. Reconciliation là bắt buộc

Định kỳ so sánh records eligible, staged, archived, cataloged, verified, source-purged và expired. Các bản ghi “staging forever” là bản sao chưa được quản lý.

## 11. Chọn nơi lưu trữ: hot, warm, cold và offline

Tầng lưu trữ thường phân biệt theo **tần suất truy xuất, latency, throughput, chi phí và giới hạn kỹ thuật**; không đồng nghĩa classification.

| Tầng | Đặc điểm khái quát | Bài toán phù hợp | Nguy cơ/điều cần đo |
|---|---|---|---|
| Hot | Truy xuất nhanh, phục vụ thường xuyên | Operational hoặc hồ sơ còn sử dụng | Giữ raw quá lâu |
| Warm | Truy xuất ít nhưng nhanh vừa | Case/đối soát định kỳ | Permission creep |
| Cold | Truy xuất hiếm; có thể có restore delay/cost | Archive ít cần đọc | Không đạt yêu cầu nghiệp vụ khi cần gấp |
| Offline/air-gapped | Tách khỏi một số kênh truy cập | Tình huống recovery/bảo vệ đặc biệt | Quản lý media/key/retrieval phức tạp |
| Immutable/WORM-capable | Hạn chế thay/xóa trong khoảng được cấu hình | Bằng chứng/hồ sơ cần chống sửa | Có thể xung đột nhu cầu xóa nếu thiết kế sai |

### 11.1. Storage tier không là retention

Chuyển file vào cold tier không ngăn dữ liệu bị truy cập trái quyền nếu ACL rộng. Và nó không tạo lý do giữ file thêm 5 năm.

### 11.2. Tham số cần đo

Retrieval lead time, tần suất truy xuất, restore fee, minimum storage duration nếu nền tảng áp dụng, egress, redundancy, region/location, durability và availability cam kết, media refresh và key lifecycle.

### 11.3. Không hard-code giá dịch vụ

Chi phí thay đổi theo thời gian/region/provider. Thiết kế mô hình chi phí bằng thông số thực ở môi trường dùng; tránh coi một mức giá hoặc tier name là thông số vĩnh viễn.

### 11.4. Cold không có nghĩa backup

Nếu archive bị hỏng hoặc object key bị mất mà không có cơ chế recovery, chỉ ở cold tier không cứu được dữ liệu. Cần DR/restore tests cho kho archive.

## 12. Mô hình retention cho dữ liệu archive

Retention nên được xác định bằng **record category + purpose + trigger + duration + exception/hold + disposition action**, với mapping tới nơi dữ liệu thực sự tồn tại.

Ví dụ minh họa:

~~~text
Record category: completed-order-evidence
Purpose: approved financial reconciliation
Trigger: reconciliation case formally closed
Duration: configured in approved retention schedule
Exceptions: authorized hold, correction, active dispute
Disposition: delete payload + indexes/copies as applicable
Evidence: job state, verification, approval references
~~~

### 12.1. Không bịa con số từ nhãn

CONFIDENTIAL hoặc RESTRICTED là nhãn bảo vệ, **không tự xác định 30 ngày, 1 năm hay 7 năm**. Retention có thể khác giữa business records, support notes và logs theo mục đích/nghĩa vụ.

### 12.2. Business event trigger khác creation date

Nếu hồ sơ phải giữ từ ngày dispute đóng, tính từ thời điểm order created có thể xóa sớm. Cần chọn trigger theo loại hồ sơ được phê duyệt.

### 12.3. Đồng hồ retention phải xác định nhất quán

Lưu timestamp có timezone, định nghĩa event source, xử lý backfill, clock skew, late events, sửa trạng thái và policy version. Tránh lệch một ngày do timezone hoặc daylight saving khi dữ liệu xuyên vùng.

### 12.4. Điều kiện giữ nhiều lý do

Một object có thể thuộc nhiều retention obligations. Phải định nghĩa chính sách giải quyết xung đột bởi authority phù hợp; không lấy max(duration) máy móc khi có yêu cầu xóa hoặc hold phức tạp.

### 12.5. Hết hạn chưa xóa ngay trong mọi trường hợp

Có thể có grace/review workflow theo chính sách, nhưng mọi trì hoãn phải có lý do, owner và giới hạn rõ, không tạo “pending deletion” vô hạn.

## 13. Legal hold, điều tra và eDiscovery

**Hold** là tình huống ngoại lệ được phê duyệt để bảo toàn những records có liên quan trong khoảng cần thiết, theo cơ sở/tiến trình cụ thể.

### 13.1. Một hold record cần gì?

~~~yaml
hold_ref: HOLD-SYNTHETIC-2048
status: REQUESTED_NOT_EFFECTIVE
case_ref: controlled-case-reference
requesting_authority_role: authorized_case_counsel
scope:
  asset_categories: [completed_order_evidence]
  record_refs: [opaque-record-ref]
  include_derived_copies: review_required
effective_from: null
expires_or_review_at: null
approval_ref: pending
release_requires_independent_review: true
access_profile: scoped_evidence_team
audit: required
~~~

Một yêu cầu hold chưa phê duyệt không tự là căn cứ giữ/đọc vô hạn; trong trường hợp thực, quy trình pháp lý/điều tra được đánh giá theo thẩm quyền phù hợp.

### 13.2. Hold không tạo quyền đọc đại trà

Một hold có thể làm tạm dừng disposition nhưng chỉ những người cần cho case mới có quyền truy xuất. Storage admin vẫn phải qua cơ chế riêng nếu cần đọc nội dung.

### 13.3. Release hold cần review retention lại

Khi hold hết hiệu lực, không tự chuyển tất cả records sang Active. Đánh giá lại expiration/deletion state và nghĩa vụ khác; một số records có thể đã quá hạn phải đưa vào disposition workflow.

### 13.4. Immutability không tự là legal compliance

WORM/Object Lock có thể hỗ trợ bảo toàn nhưng không xác định phạm vi, lý do, người duyệt hoặc lúc kết thúc hold. Cần policy governance và chứng cứ thực thi.

## 14. WORM, object lock và khả năng bất biến

**Write Once Read Many (WORM)** và cơ chế object retention/immutability có thể hạn chế sửa/xóa một version trong khoảng nhất định. Chúng có ích trong một số hồ sơ cần bảo toàn tính toàn vẹn, nhưng **có thể gây khó cho việc xóa dữ liệu sai hoặc hết mục đích**.

### 14.1. Phân biệt tính năng nền tảng

- **Versioning** giữ các phiên bản object; không tự chặn xóa đúng quyền.
- **Immutability/Object Lock** có thể chặn sửa/xóa theo thời hạn/chế độ.
- **Legal hold flags** ở một số hệ thống có thể giữ object bất kể lịch calendar cho tới khi được gỡ.
- **Replication** tăng bản sao, không tự đồng bộ trạng thái xóa hoặc hold như mong muốn.
- **Encryption** bảo vệ nội dung, không tự chặn deletion/overwrite.

Ngữ nghĩa chính xác, quyền thay đổi retention/hold và khả năng bypass phụ thuộc sản phẩm/chế độ/phiên bản; phải test công cụ thực.

### 14.2. Không dùng immutable tier cho mọi data mặc định

Một trường raw contact bị giữ immutable nhiều năm trong khi policy chỉ cần giữ final receipt có thể tạo xung đột với deletion/minimization. Tách package dữ liệu theo retention và chỉ immutable những phần có căn cứ.

### 14.3. Thay đổi retention cần phê duyệt

Kéo dài retention, đặt legal hold hoặc disable guardrails là thao tác rủi ro cao; dùng separation of duties, approval và audit. Không để một archive job tự set hold vô hạn.

### 14.4. Khi cần correction

Không âm thầm sửa chứng cứ đã lưu nếu policy yêu cầu bản gốc bất biến. Có thể ghi correction record/version và liên kết provenance, đảm bảo người đọc thấy bản mới và lịch sử được quyền xem. Không giả định overwrite là luôn hợp lệ.

## 15. Encryption, keys và crypto-erasure

Dữ liệu archive có thể được mã hóa khi lưu và khi truyền, nhưng mã hóa chỉ bảo vệ khi keys và quyền truy cập được quản trị đúng.

### 15.1. Các chiều cần xem

- Encryption in transit và at rest.
- Key ownership, KMS/HSM/secret management theo yêu cầu.
- Separation of duties giữa storage operator và key operator.
- Key scopes theo domain/tenant/record family khi phù hợp.
- Key rotation và kiểm tra đọc dữ liệu cũ sau rotation.
- Backup/recovery của keys theo policy.
- KMS access logs và alert.
- Provider/region constraints.
- Tình trạng key khi legal hold, retention hoặc deletion được xử lý.

### 15.2. Mất khóa = không truy xuất được

Nếu tài liệu phải giữ làm chứng cứ nhưng encryption key bị mất, bytes còn trong archive có thể vô dụng. Thiết kế durability của payload phải đi với khả năng khôi phục khóa có kiểm soát.

### 15.3. Crypto-erasure có điều kiện

Xóa khóa mã hóa có thể làm dữ liệu không thể đọc được nếu **mọi bản sao đều chỉ có thể giải mã bằng các khóa bị hủy và không còn plaintext/khóa khác**. Thực tế phải xem shared keys, backups, cached plaintext, replication, key escrow và yêu cầu xác minh; không tự tuyên bố xóa hoàn tất chỉ bằng disable một key.

### 15.4. Không trộn credential vào archive package

Access tokens, private keys và passwords không phải chứng từ đơn thông thường. Nếu chúng xuất hiện, cần loại bỏ/route theo chính sách secrets và đánh giá rotation/revoke khi có nguy cơ lộ, không chỉ mã hóa rồi giữ.

## 16. Integrity, checksums và provenance

Khả năng truy xuất một file không đủ chứng minh nó là **đúng version, đúng nội dung và không bị thay đổi**.

### 16.1. Các lớp kiểm chứng

1. **Source selection:** đúng records/version/scope.
2. **Manifest completeness:** đúng số tệp/fields/attachments yêu cầu.
3. **Checksum/content digest:** byte-level integrity với thuật toán được phê duyệt.
4. **Schema/serialization:** parse được theo schema version.
5. **Catalog consistency:** metadata đúng payload.
6. **Access/retrieval test:** principal có quyền có thể đọc, người không có quyền bị từ chối.
7. **Restore/rehydration test:** khi cần, có thể sử dụng dữ liệu theo contract.
8. **Periodic verification:** phát hiện corruption/missing object trong suốt vòng đời.

### 16.2. Checksum không chứng minh nội dung hợp lệ

Một file bị export thiếu một cột có thể có checksum đúng cho chính file sai đó. Cần validate **business completeness và field projection** trước commit.

### 16.3. Không tự tuyên bố tamper-proof

Một checksum lưu cùng object và có cùng quyền sửa có thể bị thay cả hai. Tính bất biến/chứng cứ cần thiết kế trust boundary, independent logs, approvals và quản trị khóa/metadata phù hợp.

### 16.4. Provenance cần giữ đúng nguồn

Ghi source asset, eventRef/transactionRef, schema version, transformation/projection version, actor/workload và policy version (theo scope). Người truy xuất phải biết dữ liệu được tạo từ đâu và bằng điều kiện nào.

## 17. Schema evolution, format và khả năng đọc lâu dài

Một package đúng hôm nay có thể khó đọc nhiều năm sau nếu schema, codec, thư viện hoặc key không còn.

### 17.1. Lưu schema/contract version

Ví dụ archive-order-v2 có thể khác v3 về currency, timestamp, enum hoặc nullable fields. Manifest và parser phải biết version, không giả định cột hiện tại dùng được cho dữ liệu quá khứ.

### 17.2. Chọn format có khả năng duy trì

JSON/CSV/Parquet/PDF/A tùy mục đích, quy mô, công cụ và yêu cầu hồ sơ. Không có một format tốt cho mọi case. Cần đánh giá long-term readability, metadata, encoding, schema, compression và access.

### 17.3. Migration không được làm mất nguồn gốc

Nếu chuyển archive format, ghi conversion lineage, source checksum, result checksum, parser version, quality check và ai phê duyệt. Bản raw gốc được giữ hay dispose phải theo purpose/retention của riêng nó.

### 17.4. Đơn vị thời gian và tiền tệ

Dữ liệu lịch sử có thể chứa currency/locale/timezone. Khi chuyển schema, không tự diễn giải số tiền hoặc thời điểm dựa trên locale hiện tại. Kiểm tra typed fields, scale, offsets và business semantics.

### 17.5. Compatibility test định kỳ

Định kỳ giải mã/parse một bộ hồ sơ synthetic hoặc được cấp quyền từ từng schema/version, trong điều kiện kiểm soát. Không chỉ đo object tồn tại bằng HEAD; object có thể không đọc được vì key hoặc codec.

## 18. Retrieval: truy xuất dữ liệu từ archive có kiểm soát

Truy xuất archive là một **hành động cấp quyền mới**, không phải mở lại mọi ACL từng có khi hồ sơ đang Active.

### 18.1. Luồng truy xuất

~~~mermaid
flowchart TD
    A["Request archive retrieval"] --> B["Verify principal and current purpose"]
    B --> C["Resolve record category, label, tenant, holds"]
    C --> D["Evaluate row/field/action/recipient policy"]
    D --> E{"Authorized?"}
    E -->|No / Unknown| F["Deny / request review"]
    E -->|Yes| G["Fetch object through controlled service"]
    G --> H["Verify integrity and schema"]
    H --> I["Apply approved projection / masking"]
    I --> J["Deliver via time-limited view/reference"]
    J --> K["Audit metadata + register temporary copy"]
    K --> L["Expire session; clean working copies"]
~~~

### 18.2. Truy xuất theo record/field và purpose

Một analyst có thể cần số đơn theo tháng, không được cấp quyền tải full archived order profile. Một finance reviewer có thể cần chứng từ đúng scope; security investigator có thể cần case evidence theo hold.

### 18.3. Signed URLs không thay ABAC

Một pre-signed/bearer URL có thể được chuyển tiếp; nó không tự kiểm tra user hiện hành sau khi được tạo. Nếu dùng, giới hạn scope/TTL/content, channel và recipient theo chính sách; không coi URL lâu hạn là permission an toàn.

### 18.4. Temporary workspace có vòng đời

Một cold restore có thể sinh bản tạm trong hot bucket, temp table hoặc local files. Cần TTL, quyền, logging và cleanup xác thực; không coi xóa session UI là đã xóa working copies.

### 18.5. Không lấy dữ liệu cũ như nguồn hiện hành

Một địa chỉ/điện thoại đã archive có thể lỗi thời. Khi dùng phục vụ nghiệp vụ hiện tại, phải xác định data quality, correction và purpose; không overwrite source of truth bằng stale archive.

## 19. Search/index trên archive và vấn đề data minimization

Archive cần khả năng tìm, nhưng một searchable index chứa raw contact của toàn lịch sử có thể là dữ liệu cá nhân dễ truy xuất hơn chính payload.

### 19.1. Index tối thiểu

Có thể index opaque objectRef, record category, event type, retention state, approved business key reference, createdAt, label và controlled caseRef. Không tự index full phone/address/free text nếu không cần.

### 19.2. Full-text search cần quyền tương ứng

Nếu cần search nội dung, index phải áp tenant/record/field label và context ngay khi query. Search result snippets/highlights có thể rò raw ngay cả khi payload chính đã bị chặn.

### 19.3. Search ACL drift

Khi user/group/label/hold thay đổi, index/document permissions cũng phải cập nhật; không dựa vào snapshot ACL tại thời điểm archive vĩnh viễn.

### 19.4. Xóa index cùng payload

Xóa object nhưng giữ search preview, thumbnails hoặc OCR text không đáp ứng disposition end-to-end. Cần biết các derivative assets và deletion propagation.

## 20. Access control, audit và break-glass

Archive có thể chứa nhiều năm lịch sử và fields nhạy cảm, nên quyền có thể **hẹp hơn** quyền ở hệ thống hoạt động.

### 20.1. Mô hình vai trò

| Vai trò | Nhiệm vụ | Không nên tự có |
|---|---|---|
| Data owner | Quyết định purpose, retention/field scope | Quyền kỹ thuật bypass log mọi lúc |
| Data steward | Metadata/catalog/quality | Raw access ngoài nhiệm vụ |
| Archive operator | Job health, storage lifecycle | Xem raw tất cả khách |
| Authorized reviewer | Xem hồ sơ đúng case | Bulk export toàn domain |
| Security responder | Contain/điều tra theo incident | Declassify hoặc giữ vô hạn |
| Privacy/Legal authority | Review nghĩa vụ/hold khi áp dụng | Truy xuất mọi record không có purpose |
| Key custodian | Quản lý khóa theo scope | Tự động đọc payload không audit |
| Deletion service | Xử lý disposition được phép | Xóa hồ sơ đang hold hoặc tự mở hold |

### 20.2. ABAC theo label và scope

Decision có thể xét verified principal, tenant, case/assignment, label/compartments, action (VIEW/REHYDRATE/EXPORT/DELETE/CHANGE_HOLD), purpose, recipient và session context. Clearance đủ không đồng nghĩa cần xem mọi record.

### 20.3. Audit tối thiểu

Ghi operationRef, actor/workload, objectRef opaque, asset category, policy version, outcome và timestamp; không log raw payload, secret, full contact hoặc complete attachment.

### 20.4. Break-glass

Quy trình emergency phải có case, approval/quyền, resource/action scope, TTL, enhanced audit và retrospective review. Không tạo “emergency=true” do client tự khai.

## 21. Chuyển archive ở quy mô lớn: batch, incremental và CDC

Một hệ thống có hàng triệu records không thể xử lý archive bằng một câu SELECT toàn bảng rồi copy trong một transaction lớn. Cần chiến lược khối lượng và khả năng resume.

### 21.1. Batch theo partition và cursor

Các cách phổ biến:

- Partition theo thời gian/trạng thái với chỉ số truy vấn phù hợp.
- Cursor/keyset pagination theo ID/version có thứ tự ổn định.
- Batch size theo throughput và tài nguyên.
- Chia theo tenant hoặc domain để giữ isolation.
- Theo dõi high-watermark và late events.
- Rate limit để không làm chậm tác vụ trực tuyến.
- Tái đọc scope/hold nếu bản ghi thay đổi trước khi commit/purge.

### 21.2. Snapshot consistency

Một job có thể đọc header lúc 09:00 và line items lúc 09:05 khi transaction đang sửa. Archive package có nguy cơ không nhất quán. Cần thiết kế snapshot, transaction isolation hoặc event-sourced version tương thích dữ liệu cần bảo toàn, thay vì chép nhiều bảng tùy thời điểm.

### 21.3. CDC không tự là archive

Change Data Capture có thể chuyển events sang một kho khác, nhưng thường chứa nhiều phiên bản, field raw và xóa/retention chưa được xử lý. CDC là **nguồn tín hiệu hoặc phương tiện vận chuyển**, không phải archive policy hoàn chỉnh.

### 21.4. Late-arriving records và corrections

Một chứng từ bổ sung xuất hiện sau khi hồ sơ được archive. Cần quy trình append/correction/versioning có lineage và retention được review. Không âm thầm sửa payload bất biến hoặc xóa lịch sử hợp lệ.

### 21.5. Throttle và backpressure

Đặt giới hạn jobs đồng thời, object writes, DB read load và hàng đợi. Nếu storage chậm, job cần pause/retry thay vì ghi thiếu records rồi báo archive thành công.

## 22. Quản lý trạng thái chuyển: prepare, stage, verify, commit, purge

Bởi DB và object storage thường không có transaction phân tán chung, mỗi archive unit cần **state machine và idempotency key**.

~~~text
DISCOVERED
   |
   v
ELIGIBILITY_APPROVED
   |
   v
EXPORTING
   |
   v
STAGED
   |
   v
VALIDATED
   |
   v
COMMITTED_AND_CATALOGED
   |
   v
SOURCE_PURGE_ELIGIBLE
   |
   v
SOURCE_PURGED

Any step failure -> RETRYABLE_ERROR / MANUAL_REVIEW
No source purge before verified archive commit.
~~~

### 22.1. Idempotency key

Một khóa job có thể là (assetRef, recordRef, sourceVersion, archivePolicyVersion), được tính trong vùng tin cậy. Không dùng raw phone/email làm khóa job. Khi retry, kiểm tra manifest/object committed trước khi tạo thêm bản sao.

### 22.2. Stage không phải archive đã hoàn tất

Một tệp được upload vào staging có thể thiếu metadata hoặc checksum. Staging cần quyền hẹp và TTL; không đưa vào catalog tìm kiếm như hồ sơ chính thức cho tới khi validation đạt.

### 22.3. Commit catalog và object

Nếu ghi object thành công nhưng catalog lỗi, reconciliation phải tìm orphan object, hoàn tất catalog hoặc cleanup theo policy. Nếu catalog ghi trước object và object lỗi, catalog phải có state NOT_READY, không trả link lỗi hoặc giả vờ hồ sơ hoàn chỉnh.

### 22.4. Tách source purge

Chỉ purge operational record khi policy cho phép, archive đã verify, không có active relationship/hold cản trở, và job có quyền. Nếu nguồn còn cần cho một use case khác, đánh dấu rõ tại sao vẫn tồn tại.

### 22.5. Audit theo sự kiện trạng thái

Ghi jobRef, recordRef opaque, step, version, outcome, retry count, validation ref và timestamp. Không ghi raw payload trong log thất bại.

## 23. Archive manifest: schema đề xuất

Một manifest **không nên đồng nhất với payload**. Nó mô tả những gì được lưu và cách kiểm soát, ở mức tối thiểu phục vụ vận hành.

~~~json
{
  "archiveRef": "ARC-DEMO-2048",
  "assetRef": "orders.completed_evidence",
  "recordCategory": "COMPLETED_ORDER_EVIDENCE",
  "source": {
    "datasetRef": "orders",
    "recordRef": "OPAQUE-ORDER-REF",
    "sourceVersion": "17"
  },
  "archiveFormat": {
    "name": "JSON",
    "schemaVersion": "archive-order-v2",
    "projectionVersion": "minimized-evidence-v3"
  },
  "classification": {
    "effectiveLevel": "CONFIDENTIAL",
    "compartments": ["APPROVED_ORDER_RECONCILIATION"],
    "policyVersion": "class-policy-v4"
  },
  "lifecycle": {
    "retentionRuleRef": "RETENTION-APPROVED-DEMO",
    "triggerRef": "RECONCILIATION-CLOSED",
    "triggerTime": "2026-11-30T08:00:00Z",
    "expiresAt": null,
    "holdRefs": [],
    "deletionState": "ACTIVE"
  },
  "integrity": {
    "algorithm": "SHA-256",
    "digestRef": "CONTROLLED-VERIFIED-DIGEST",
    "recordCount": 1,
    "payloadBytes": 2350
  },
  "storage": {
    "objectRef": "OPAQUE-STORAGE-REFERENCE",
    "tier": "APPROVED_COLD_TIER",
    "encryptionKeyRef": "MANAGED-KEY-REF"
  },
  "audit": {
    "jobRef": "JOB-SYNTHETIC-2048",
    "verificationState": "VERIFIED",
    "createdByWorkload": "archive-service"
  }
}
~~~

Giá trị ngày, kích thước và mã ở đây là hư cấu. expiresAt=null trong bản minh họa **không có nghĩa giữ vĩnh viễn**: hệ thống thật cần xác định retention rule, ghi trạng thái policy chưa tính được nếu thiếu trigger/duration, và **không commit như hồ sơ hợp lệ** khi thiếu điều kiện bắt buộc.

### 23.1. Digest ở đâu?

Không ghi bytes dữ liệu nhạy cảm vào manifest. Hash được tính trên payload có quy tắc canonical/byte representation rõ. Để chống sửa đổi cả manifest và payload, cần cơ chế bảo vệ/independent audit phù hợp trust model.

### 23.2. Metadata lưu cùng object chưa đủ

Nếu object storage metadata bị thay hoặc mất, catalog ở nơi khác cần cơ chế reconcile. Ngược lại không để catalog tự biến thành nơi lưu raw contact không cần.

### 23.3. Manifest versioning

Manifest schema có thể tiến hóa. Định nghĩa backward compatibility/migration; đừng giả định mọi client hiểu cùng property.

## 24. YAML policy-as-code: minh họa lưu archive theo vòng đời

Mẫu dưới là **cấu hình mang tính thiết kế để học tập**, không phải file YAML metadata của bài và không phải cú pháp chuẩn của object storage hoặc một platform cụ thể.

~~~yaml
policy_id: ARCHIVE-DATA-LIFECYCLE-EXAMPLE
version: 4
state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

governance:
  accountable_owner_role: order_data_owner
  technical_operator_role: archival_platform_team
  steward_role: order_data_steward
  privacy_legal_review: where_applicable
  separation_of_duties:
    - retention_rule_changes
    - legal_hold_override
    - manual_disposition
    - bulk_export_from_archive

record_families:
  - id: completed_order_evidence
    purpose: approved_reconciliation
    source_asset: orders
    eligibility:
      required_business_state: CLOSED_AND_RECONCILED
      active_dispute: must_be_false_or_route_to_case_policy
      current_label: required
      retention_trigger: reconciliation_closed_at
    approved_projection:
      - order_ref
      - delivery_status_final
      - completed_at
      - reconciliation_ref
      - approved_evidence_ref
    exclude_by_default:
      - recipient_phone
      - raw_shipping_address
      - support_free_text
      - payment_secret
      - raw_http_body
      - debug_trace
    classification:
      effective_label: derived_from_approved_catalog
      compartments: preserve_when_applicable
      unknown_label: HOLD_FOR_REVIEW
    retention:
      schedule_ref: APPROVED_RETENTION_SCHEDULE
      clock_start: reconciliation_closed_at
      duration: RESOLVED_FROM_APPROVED_SCHEDULE
      unresolvable: BLOCK_COMMIT_AND_REVIEW
    legal_hold:
      allowed_only_when_authorized: true
      scope: record_family_and_case_refs
      release_requires_review: true
    access:
      normal: restricted_authorized_reconciliation
      temporary_retrieval: case_and_purpose_scoped
      bulk_export: separately_authorized
      service_read_raw: approved_workload_only
    disposition:
      on_expiry: review_holds_and_affected_copies
      approved_action: purge_payload_and_derivatives
      proof: required

storage:
  approved_tier: controlled_cold_storage
  region: selected_by_governance_and_business_requirements
  encryption:
    in_transit: required
    at_rest: required
    key_ref: managed_by_approved_key_policy
  versioning: reviewed
  immutability:
    enabled_only_for_approved_record_families: true
    retention_compatibility_review: required
  object_names:
    must_not_contain_raw_personal_data: true
  metadata_catalog:
    enforce_authorization: true
    no_raw_contact_in_index: true

workflow:
  idempotency_key:
    - asset_ref
    - record_ref
    - source_version
    - policy_version
  states:
    - ELIGIBLE
    - STAGED
    - VALIDATED
    - COMMITTED
    - SOURCE_PURGE_ELIGIBLE
    - SOURCE_PURGED
    - DISPOSITION_PENDING
    - DISPOSED
  stage_ttl: approved_short_duration
  checksum_validation: required
  schema_validation: required
  source_purge_requires_verified_commit: true
  reconciliation_required: true

retrieval:
  requires_current_actor_and_tenant_scope: true
  purpose_and_case_check: true
  field_projection_or_masking: required_when_applicable
  temporary_copy_ttl: approved_by_purpose
  prevent_raw_payload_logging: true
  export_requires_separate_permission: true

recoverability:
  key_recovery_review: required
  periodic_restore_test: synthetic_or_approved_scope
  replay_must_check_current_deletion_state: true
  check_current_labels_and_authorization: true

monitoring:
  - eligible_but_not_archived
  - staged_objects_over_ttl
  - manifest_or_checksum_mismatch
  - orphan_object_or_catalog_record
  - expired_but_not_disposed
  - holds_without_review
  - unauthorized_retrieval_attempts
  - raw_sensitive_data_in_archive_logs
  - archive_restore_failure

review_triggers:
  - source_schema_or_business_trigger_changed
  - new_field_or_data_type
  - new_legal_or_contractual_obligation
  - classification_or_access_policy_change
  - new_storage_vendor_or_region
  - key_rotation_or_kms_change
  - hold_created_or_released
  - deletion_or_correction_request
  - incident_or_integrity_failure
~~~

### 24.1. Tại sao exclude_by_default quan trọng?

Một bảng có thể thêm field sau khi policy được viết. Nếu archive job SELECT * hoặc serialize domain entity, field mới dễ tự lọt vào bản sao dài hạn. Chỉ archive các trường trong **approved projection allowlist**; unknown fields cần review.

### 24.2. Không dùng scheduleRef không tồn tại

Trường "RESOLVED_FROM_APPROVED_SCHEDULE" minh họa sự phụ thuộc vào policy. Production phải validate được duration/clock start/exceptions; nếu thiếu thì job không được tự tính một mặc định tùy tiện.

### 24.3. Hold và immutability cần tách

Hold là quyết định có căn cứ và authority; WORM là cơ chế kỹ thuật. Việc một object bị khóa không đủ ghi nhận căn cứ hold, và một case hold không đương nhiên yêu cầu khóa mọi object vĩnh viễn.

## 25. SQL: xác định eligibility theo scope có kiểm soát

Ví dụ SQL giả định hệ thống đơn, reconciliation và dispute. Cần điều chỉnh tên bảng, transaction isolation, query plan và indexing cho database thực.

### 25.1. Chỉ chọn ứng viên đủ điều kiện

~~~sql
SELECT
    o.id,
    o.tenant_id,
    o.order_ref,
    o.version,
    r.closed_at AS retention_trigger_at
FROM orders o
JOIN reconciliations r
  ON r.order_id = o.id
WHERE o.tenant_id = :verified_tenant_id
  AND o.business_state = 'CLOSED'
  AND r.state = 'CLOSED'
  AND r.closed_at < :approved_archive_cutoff
  AND NOT EXISTS (
      SELECT 1
      FROM active_disputes d
      WHERE d.order_id = o.id
        AND d.state = 'OPEN'
  )
  AND NOT EXISTS (
      SELECT 1
      FROM deletion_registry x
      WHERE x.record_ref = o.order_ref
        AND x.state IN ('DISPOSED', 'DELETION_PENDING')
  )
ORDER BY o.id
LIMIT :approved_batch_size;
~~~

Đây mới là **candidate query**; nó chưa xác minh data label, hold, retention obligations, fields hay business consistency. Các checks còn lại phải thực hiện trước extract/commit/purge.

### 25.2. Tránh offset pagination khi bảng thay đổi

OFFSET lớn có thể tốn kém và records có thể bị bỏ/lặp khi bảng được sửa/xóa. Keyset/cursor với stable sorting hoặc snapshot theo phương án được duyệt thường phù hợp hơn cho batch dài.

### 25.3. Không dựa vào client tenant ID

:verified_tenant_id phải đến từ workload identity/job scope được phê duyệt, không chỉ từ input query gửi vào. Nếu job được phép xử lý nhiều tenants, dùng các partitions/credentials rõ và audit.

### 25.4. Không tự archive mọi bản CLOSED

CLOSED chỉ là tín hiệu nghiệp vụ. Có thể còn case hold, pending refunds, data subject request, label Unknown hoặc correction. Eligibility cần hội đủ conditions, không biến một câu SQL thành toàn bộ governance.

## 26. SQL: projection tối thiểu và ghi trạng thái

Với record đủ điều kiện, chọn **đúng trường sẽ archive**:

~~~sql
SELECT
    o.order_ref,
    o.delivery_status_final,
    o.completed_at,
    r.reconciliation_ref,
    r.evidence_ref
FROM orders o
JOIN reconciliations r
  ON r.order_id = o.id
WHERE o.tenant_id = :verified_tenant_id
  AND o.id = :approved_order_id
  AND o.version = :verified_source_version
  AND o.business_state = 'CLOSED'
  AND r.state = 'CLOSED';
~~~

### 26.1. Không SELECT * để rồi xóa ở frontend

Raw source và archive job thường chạy trong backend, nhưng vẫn có nguy cơ raw phone lọt vào buffer, logs, error report hoặc staging. Projection tại nguồn giảm bề mặt phơi nhiễm.

### 26.2. Ghi trạng thái bằng compare-and-set

Một bảng job có thể lưu trạng thái cùng sourceVersion để tránh hai worker commit cùng record:

~~~sql
UPDATE archive_jobs
SET state = 'VALIDATED',
    verified_at = :verification_time,
    manifest_ref = :controlled_manifest_ref
WHERE job_ref = :job_ref
  AND state = 'STAGED'
  AND source_version = :expected_source_version;
~~~

Ứng dụng phải kiểm tra số hàng được update, transaction boundaries và optimistic locking; không coi một UPDATE trả về không lỗi là chắc chắn chuyển được trạng thái.

### 26.3. Không xóa nguồn qua một điều kiện thời gian đơn độc

Không viết DELETE FROM orders WHERE created_at < cutoff mà thiếu owner/purpose/hold/catalog verification và retention. Khi purge source, kiểm tra **verified commit + current eligibility + hold/deletion/relationships** ngay tại thời điểm thực thi.

### 26.4. Xóa dữ liệu trong DB và trên object storage khác nhau

Nếu archive workflow copy rồi purge operational row, phải bảo đảm foreign keys, caches, search indexes, CDC và backup state được xử lý theo lifecycle. Database DELETE thành công chưa có nghĩa mọi bản sao đã được kiểm soát.

## 27. Java/Spring Boot: các hợp đồng archive

Một thiết kế nên tách **eligibility/authorization**, **approved projection**, **archive writing**, **verification/catalog**, **source disposition**.

Các đoạn Java sau là mô phỏng kiến trúc, không phải dự án production hoàn chỉnh; chúng dùng interfaces để tránh giả định SDK/cloud provider cụ thể.

### 27.1. Các kiểu dữ liệu

~~~java
import java.time.Instant;
import java.util.List;

public record ArchiveWorkload(
    String workloadId,
    String approvedTenantScope,
    String purposeRef
) {}

public record ArchiveCandidate(
    String sourceAssetRef,
    String recordRef,
    String tenantRef,
    long sourceVersion,
    Instant retentionTriggerAt
) {}

public record MinimalOrderEvidence(
    String orderRef,
    String finalStatus,
    Instant completedAt,
    String reconciliationRef,
    String evidenceRef
) {}

public record ArchiveDecision(
    boolean eligible,
    String classification,
    String recordFamily,
    String policyVersion,
    String approvedProjectionVersion,
    String approvedRetentionRuleRef,
    List<String> activeHoldRefs
) {}

public record ArchiveCommit(
    String archiveRef,
    String manifestRef,
    String objectRef,
    String verifiedDigestRef,
    boolean fullyVerified
) {}
~~~

### 27.2. Không mang raw entity vào hàm archive

MinimalOrderEvidence cố ý không chứa recipient_phone, full_shipping_address, payment_secret hoặc free text. Trong production, field projection phải dựa vào data owner/purpose và được enforce ở repository, không chỉ dựa vào type declaration.

### 27.3. Decision phải đủ điều kiện

ArchiveDecision.eligible không nên là một boolean lấy từ client. Quyết định cần nguồn policy có thẩm quyền và kiểm tra tenant/record/hold, label, retention và schema. Một bản ghi thiếu retention rule không được commit bình thường vì ghi "eligible=true" trong job payload.

## 28. Java/Spring Boot: service archive có verify trước purge

~~~java
import org.springframework.stereotype.Service;

@Service
public final class OrderEvidenceArchiveService {
    private final ArchiveEligibilityPolicy eligibility;
    private final ApprovedEvidenceReader reader;
    private final VerifiedArchiveWriter writer;
    private final ArchiveCatalog catalog;
    private final OperationalDisposition disposition;
    private final SafeArchiveAudit audit;

    public OrderEvidenceArchiveService(
        ArchiveEligibilityPolicy eligibility,
        ApprovedEvidenceReader reader,
        VerifiedArchiveWriter writer,
        ArchiveCatalog catalog,
        OperationalDisposition disposition,
        SafeArchiveAudit audit
    ) {
        this.eligibility = eligibility;
        this.reader = reader;
        this.writer = writer;
        this.catalog = catalog;
        this.disposition = disposition;
        this.audit = audit;
    }

    public ArchiveCommit archive(
        ArchiveWorkload actor,
        ArchiveCandidate candidate
    ) {
        ArchiveDecision decision =
            eligibility.evaluate(actor, candidate);

        if (!decision.eligible()
            || decision.approvedRetentionRuleRef() == null
            || decision.approvedProjectionVersion() == null) {
            throw new SecurityException("ARCHIVE_NOT_ELIGIBLE");
        }

        MinimalOrderEvidence evidence =
            reader.readWithinApprovedScope(
                actor, candidate,
                decision.approvedProjectionVersion()
            );

        if (evidence == null) {
            throw new IllegalStateException("SOURCE_NOT_AVAILABLE");
        }

        // Writer is responsible for serialization, staging,
        // schema validation, checksum verification and commit.
        ArchiveCommit commit = writer.writeAndVerify(
            candidate, decision, evidence
        );

        if (!commit.fullyVerified()) {
            throw new IllegalStateException("ARCHIVE_NOT_VERIFIED");
        }

        catalog.registerVerified(
            actor, candidate, decision, commit
        );

        audit.recordMetadataOnly(
            actor.workloadId(),
            candidate.recordRef(),
            commit.archiveRef(),
            decision.policyVersion(),
            "ARCHIVE_VERIFIED_AND_CATALOGED"
        );

        // Intentionally separate: source purge requires its own
        // current authorization/hold/retention/relation checks.
        // Do NOT delete source here unconditionally.
        disposition.markPurgeCandidateForSeparateReview(
            actor, candidate, commit
        );

        return commit;
    }
}

interface ArchiveEligibilityPolicy {
    ArchiveDecision evaluate(
        ArchiveWorkload actor,
        ArchiveCandidate candidate
    );
}

interface ApprovedEvidenceReader {
    MinimalOrderEvidence readWithinApprovedScope(
        ArchiveWorkload actor,
        ArchiveCandidate candidate,
        String approvedProjectionVersion
    );
}

interface VerifiedArchiveWriter {
    ArchiveCommit writeAndVerify(
        ArchiveCandidate source,
        ArchiveDecision decision,
        MinimalOrderEvidence evidence
    );
}

interface ArchiveCatalog {
    void registerVerified(
        ArchiveWorkload actor,
        ArchiveCandidate source,
        ArchiveDecision decision,
        ArchiveCommit commit
    );
}

interface OperationalDisposition {
    void markPurgeCandidateForSeparateReview(
        ArchiveWorkload actor,
        ArchiveCandidate source,
        ArchiveCommit commit
    );
}

interface SafeArchiveAudit {
    void recordMetadataOnly(
        String workloadId,
        String sourceRecordRef,
        String archiveRef,
        String policyVersion,
        String outcome
    );
}
~~~

### 28.1. Vì sao không xóa nguồn trực tiếp?

Writer có thể verified nhưng catalog commit lỗi; một legal hold có thể xuất hiện; quan hệ nghiệp vụ có thể thay đổi. Purge cần **step riêng và revalidation ngay trước xóa**, không đánh đồng archive successful với delete permission.

### 28.2. Bổ sung production concerns

- Authentication của workload từ infrastructure identity.
- Transaction isolation/snapshot consistency.
- Idempotency keys và version check.
- Retention/hold policy resolution có authority.
- Blob streaming và memory bounds.
- Retry/saga state, orphan cleanup và monitoring.
- Encryption/key management, schema compatibility.
- Raw-data-free logs, tracing, exception mapping.
- Catalog reconciliation và checksum periodic verify.
- Tenant isolation và access audits.
- Correct disposal/correction/deletion propagation.

### 28.3. Không giả định Annotation @Service tạo security

Spring annotation chỉ hỗ trợ wiring component. Field-level/row-level authorization, secure storage, policy/hold enforcement, restricted raw access và incident handling vẫn phải được thiết kế/thực thi.

## 29. Pseudocode: disposition sau khi hết retention

~~~text
function disposeArchive(dispositionJob):
    actor = verifyApprovedDispositionWorkload(dispositionJob.actor)
    entry = catalog.load(dispositionJob.archiveRef)
    currentPolicy = retentionRegistry.loadEffectivePolicy(entry.category)

    if not actor.authorizedFor(entry, DELETE):
        return DENY

    if entry.state == DISPOSED:
        return ALREADY_COMPLETED_WITH_EVIDENCE

    if currentPolicy.unresolved() or entry.holdStateUnknown():
        return HOLD_FOR_REVIEW

    if legalHoldRegistry.hasEffectiveHold(entry):
        return RETAIN_WITH_HOLD_REFERENCE

    if not currentPolicy.isExpired(entry.triggerTime):
        return NOT_EXPIRED

    dependencies = lineage.findManagedCopies(entry)
    if dependencies.incomplete() or dependencies.hasPendingExceptions():
        return REVIEW_COPY_SCOPE

    plan = dispositionPlanner.createApprovedPlan({
        payloadObject,
        manifestAndCatalog,
        searchIndexAndOCRCache,
        retrievalWorkingCopies,
        approvedReplicaAndBackupHandling,
        evidenceRetention
    })

    if not plan.hasRequiredApprovals():
        return PENDING_APPROVAL

    result = dispositionExecutor.executeIdempotently(plan)
    verification = dispositionVerifier.verify(result, plan)

    if not verification.passes():
        return DISPOSITION_PARTIAL_WITH_INCIDENT

    catalog.recordDisposedWithMinimalProof(verification)
    return DISPOSED
~~~

### 29.1. Không xóa trước khi biết scope

Một DELETE trên object storage có thể xóa current version nhưng để lại version cũ. Cần hiểu versioning, replication, locked versions, retention/hold và derivative objects theo nền tảng.

### 29.2. Bằng chứng disposition không phải giữ raw vô hạn

Có thể lưu jobRef, archiveRef opaque, policy version, approval, actions/outcomes/timestamps mà không giữ toàn payload đã hết hạn. Evidence retention tự có lịch và quyền.

### 29.3. Một số bản sao không thể xóa ngay

Backups/immutable versions có thể được xử lý bằng rotation/hạn chế restore theo policy và nghĩa vụ đã đánh giá; không được tuyên bố physical deletion tức thời nếu chưa có bằng chứng.

### 29.4. Revalidation cần chống race

Hold được tạo trong lúc job dispose hoặc quyền thay đổi có thể làm hành động không hợp lệ. Thiết kế transaction/lock/version recheck cho state nguy cơ cao, và xử lý partial failures minh bạch.

## 30. Disposition: object versioning, indexes và bản sao

Một archive object có thể xuất hiện ở nhiều nơi sau khi tạo:

| Bản sao/dẫn xuất | Có thể chứa | Khi dispose cần |
|---|---|---|
| Object current version | Archive payload | Delete theo đúng version và policy |
| Object previous versions | Bản cũ sau correction | Review/version-specific disposition |
| Replicas ở vùng khác | Payload và metadata | Propagate delete/verify theo khả năng |
| Search index | Metadata, tokens, snippets | Xóa tài liệu/index entries |
| OCR/preview cache | Text/image trích xuất | Cleanup và kiểm tra TTL |
| Analytics/export copies | Dữ liệu đọc từ archive | Track recipients, scope, retention |
| Retrieval temp tables | Working copy raw | Expire/revoke/verify cleanup |
| Logs/APM | Có thể chứa raw nếu instrumentation sai | Sửa nguồn và xử lý copies |
| Backup/archive backups | Snapshot lịch sử | Rotation/restore policy và evidence |
| AI/vector index | Embeddings và document refs | Data lineage/delete pipeline |

### 30.1. Delete marker không tự xóa bytes

Trong object storage có versioning, một delete marker hoặc việc ẩn object khỏi listing không nhất thiết xóa mọi version. Cần hiểu API của nền tảng và bằng chứng disposition.

### 30.2. Rehydrate làm phát sinh lifecycle mới

Nếu người dùng restore archive vào temp data mart để phân tích, phải track bản sao và TTL riêng. Không coi đây là phần “không liên quan” của archive.

### 30.3. Người nhận bên ngoài

Nếu archive evidence được xuất cho đối tác hoặc đơn vị điều tra có thẩm quyền, việc xóa tại nguồn không xóa tự động bản được người nhận giữ. Theo dõi scope, điều kiện hợp đồng/nghĩa vụ, sự xác nhận xóa khi phù hợp và giới hạn kiểm chứng.

### 30.4. Disposition là trạng thái có điều kiện

Không đánh dấu tất cả copies Disposed nếu chỉ xóa payload chính. Có thể cần trạng thái Partial, PendingExternalConfirmation, Held hoặc BackupRotationPending.

## 31. Restore, replay và rehydration không được hồi sinh dữ liệu đã xóa

Kho archive có thể được đọc để phục vụ truy xuất, DR hoặc rebuild index. Đây là điểm rủi ro vì **dữ liệu cũ có quyền/label/deletion state cũ**.

### 31.1. Kiểm tra trước khi publish sau restore

1. Xác minh mục đích restore và người thực hiện.
2. Verify checksum, schema và key.
3. Tải current classification, approved obligations và tenant scope.
4. Tải deletion registry/tombstones và các corrections.
5. Loại records đã không còn được phép phục vụ.
6. Áp field projection và masking hiện hành.
7. Không khôi phục ACL/group assignments cũ làm quyền hiện tại.
8. Rebuild index theo current permissions và labels.
9. Track temporary/derived copies và TTL.
10. Test kết quả trước mở truy cập.

### 31.2. Deletion registry phải đáng tin

Nếu một record được xử lý xóa ở source nhưng archive backup không cập nhật, replay không thể dựa vào snapshot cũ. Cần nguồn trạng thái deletion hiện hành và cơ chế reconciliation.

### 31.3. DR khác retrieval theo user

Khôi phục để hệ thống sống lại có thể cần đọc rộng trong vùng tin cậy; điều đó không cho phép mọi user đọc tất cả hồ sơ sau restore. Tách quyền disaster recovery operator với business access.

### 31.4. RTO/RPO cho archive phải đo

Một cold tier có thể mất thời gian rehydrate và key recovery. Xác định RTO/RPO cho những nhu cầu thật (audit, case, DR) và kiểm thử, không đoán từ brochure.

## 32. Giám sát độ tin cậy của archive

Một hệ thống archive có thể “ít được đụng tới” nhiều năm và chỉ thất bại khi cần đối soát. Cần quan sát kỹ thuật lẫn governance.

| Chỉ số | Câu hỏi |
|---|---|
| Số eligible records chưa archive | Pipeline backlog ra sao? |
| Staged objects quá TTL | Có bản sao raw lạc lõng? |
| % successful verified commits | Archive có đủ checksum/catalog? |
| Source purge lag sau commit | Có đang giữ hai bản quá lâu? |
| Orphan objects/catalog entries | Metadata và payload có đồng bộ? |
| % integrity checks đạt | Có corruption/thiếu object? |
| Khoá không thể truy xuất theo policy | Có mất khả năng đọc archive? |
| Retrieval success/latency theo tier | Có đáp ứng business needs? |
| Unauthorized retrieval attempts | Access control hoạt động? |
| Pending legal holds/expired holds | Có review và release đúng hạn? |
| Expired not disposed | Retention execution có backlog? |
| Copies chưa kiểm kê | Lineage bị đứt? |
| Backup restore revalidation failures | Có nguy cơ hồi sinh dữ liệu? |
| Archive cost theo record family | Có over-retention hoặc thiết kế tier sai? |
| Raw sensitive content trong logs | Archive tooling có tự gây rò? |
| Policy/schema versions chưa được test | Có nguy cơ đọc dữ liệu cũ thất bại? |

### 32.1. “0 retrieval” không tự là thành công

Có thể hồ sơ không cần đến, hoặc người có quyền không biết cách tìm, hoặc retrieval bị lỗi. Kết hợp availability tests, nghĩa vụ và business usability.

### 32.2. “0 deletion events” có thể là dấu hiệu retention không chạy

Nếu nhiều records đã hết hạn nhưng không có disposition, có thể clock/hold/engine lỗi. Theo dõi expiration cohorts, pending decisions và execution evidence.

### 32.3. Đo theo record family và policy

Không trộn orders, debug logs, investigation evidence và regulated records vào một chỉ số trung bình; retention và access khác nhau.

## 33. Bảo vệ archive trước các mối đe dọa và lỗi cấu hình

Một kho archive có thể chứa nhiều năm hồ sơ ở một nơi, khiến nó hấp dẫn đối với truy cập không hợp lệ và thao tác nhầm.

### 33.1. Threat scenarios cần đánh giá

- Storage bucket/listing bị public hoặc chia sẻ anonymous.
- Archive service account có quyền đọc/xóa toàn domain không giới hạn.
- Pre-signed retrieval URL quá dài hạn hoặc bị chuyển tiếp.
- Keys được cấp chung cho nhiều tenant/record families, gây ảnh hưởng lan rộng.
- Administrator có thể tắt versioning/immutability mà không review.
- Object key chứa email/phone và bị ghi vào logs.
- Job SELECT * gây sao raw payment_secret, contact và free text.
- Staging/quarantine giữ orphan objects vô hạn.
- Search index có preview/OCR text không có ACL.
- Replication không truyền label/retention/deletion state đúng.
- Backup restore mở lại quyền cũ hoặc hồi sinh records đã xóa.
- Internal user clearance cao nhưng không có case vẫn truy xuất hàng loạt.
- Ransomware hoặc operator mistake thay/xóa payload/manifest.
- Quyền sẵn có sau offboarding không được revoke.
- Cold tier có recovery delay vượt thời hạn cần xuất trình chứng từ.

### 33.2. Defense in depth

Áp private by default, workload identity, scoped policies, key management, immutable controls nơi có căn cứ, checksum, independent audit, retention/hold governance, network egress restrictions khi thích hợp và controlled retrieval. Không coi một cơ chế như encryption hoặc WORM thay mọi lớp khác.

### 33.3. DLP không thay source minimization

DLP có thể phát hiện archive CSV chứa contact ngoài phạm vi, nhưng nếu pipeline vẫn SELECT * rồi upload raw, đã tạo bản sao không cần. Cần sửa field projection tại extract; DLP là lớp bảo vệ bổ sung ở các kênh.

### 33.4. Backup archive store và vòng đời bản sao

Nếu archive có replicas/DR backups, áp security, ownership và key management tương ứng; không sao raw sang môi trường test hoặc provider mới không review.

## 34. Chi phí archive và tối ưu mà không giảm an toàn

Chuyển sang cold tier có thể giảm storage cost nhưng tăng chi phí retrieval, request, egress, metadata và vận hành; archive quá rộng có thể làm tổng chi phí lớn hơn.

### 34.1. Thành phần chi phí

~~~text
Total archive cost over period =
    stored_bytes * applicable_storage_rate
  + write/transition/request charges
  + retrieval and rehydration charges
  + data transfer/egress
  + replication/redundancy costs
  + indexing/catalog/metadata costs
  + encryption/key management costs
  + validation/restoration test costs
  + labor: governance, incident, disposition
~~~

Công thức mang tính cấu trúc; một số nhà cung cấp có thời hạn tối thiểu hoặc mức phí riêng. Dùng giá hiện hành và mô hình theo region/provider của môi trường thật.

### 34.2. Giảm dữ liệu trước khi archive

Bỏ raw request payload, contact thừa, duplicate attachments, debug logs không cần và các derived copies không có purpose có thể giảm cả chi phí và rủi ro. **Compression không thay minimization**: dữ liệu nén vẫn là dữ liệu được giữ.

### 34.3. Hot vs cold theo nhu cầu thực

Nếu hồ sơ cần tra cứu hàng ngày, cold tier có thể tạo latency và phí retrieval cao. Nếu ít bao giờ dùng, hot tier có thể lãng phí. Chọn dựa trên access pattern đã xác minh và nghĩa vụ bảo toàn.

### 34.4. Không tối ưu chi phí bằng cách xóa sai

Bản ghi phải giữ theo nghĩa vụ đang có không được tự xóa vì cold storage đắt. Tương tự, giá lưu rẻ không tạo căn cứ giữ dữ liệu sau expiration.

### 34.5. Đánh giá chi phí disposal

Khi dữ liệu hết hạn, versioning/replicas/locked objects có thể làm chi phí tiếp tục phát sinh. Theo dõi expired-not-disposed và hiểu ràng buộc nền tảng trước khi chọn chế độ immutable.

## 35. Kết nối archive với data subject requests và correction

Yêu cầu liên quan đến dữ liệu cá nhân có thể đòi tra cứu, sửa, hạn chế hoặc xóa tùy căn cứ và phạm vi áp dụng. Một archive phải có **locator, ownership và lifecycle** đủ để xử lý yêu cầu được xác minh.

### 35.1. Tìm dữ liệu mà không mở quyền quá rộng

Không tạo bảng search toàn bộ personal identifiers rồi cho mọi support agent truy vấn. Một request case có thể dùng service có quyền hẹp, controlled identifier matching và kết quả chỉ về asset/object refs được duyệt.

### 35.2. Xử lý correction

Nếu thông tin archive sai, có thể cần lưu correction/addendum với provenance mà không sửa im lặng lịch sử chứng cứ. Cách thức phụ thuộc records policy và nghĩa vụ thực.

### 35.3. Xóa hay giữ theo ngoại lệ

Một yêu cầu xóa có thể gặp các obligations/holds đang áp dụng. Quy trình phải xác minh thẩm quyền, scope và căn cứ, ghi lý do khi chưa thể dispose, giảm quyền sử dụng trong thời gian chờ; **không tự chọn luôn xóa hoặc luôn giữ**.

### 35.4. Copy discovery và lineage

Khi tìm bản sao, xem source, archive, search index, export, BI, test, cache, backups và recipients. Chỉ xử lý được những nơi trong phạm vi quản trị; phải trung thực về phần chưa kiểm chứng.

### 35.5. Người được truy cập hồ sơ request

Yêu cầu và kết quả tra cứu có thể chứa định danh nhạy cảm; audit/ticket phải có quyền, retention và dữ liệu tối thiểu, không forward full hồ sơ vào chat chung.

## 36. Data quality, completeness và tính đúng của archive

Một hồ sơ archive có checksum đúng nhưng thiếu bằng chứng hoặc dữ liệu không nhất quán vẫn không đáp ứng purpose.

### 36.1. Quality dimensions

| Dimension | Câu hỏi |
|---|---|
| **Completeness** | Đủ các field/chứng từ được duyệt chưa? |
| **Accuracy** | Giá trị có khớp source authoritative tại snapshot không? |
| **Consistency** | Header/line items/status/currency/time có nhất quán? |
| **Validity** | Format/schema/parser đáp ứng contract? |
| **Uniqueness** | Một record-version có bị archive trùng? |
| **Timeliness** | Chuyển đúng thời điểm, không sớm/ quá trễ? |
| **Provenance** | Có nguồn, version và transformation evidence? |
| **Retrievability** | Có đọc/giải mã/truy xuất đúng scope được không? |
| **Integrity** | Payload/manifest không thay đổi ngoài quy trình? |

### 36.2. Không che lỗi nguồn bằng archive

Nếu receipt thiếu hoặc status mâu thuẫn, đưa vào quarantine/review trước commit; không “archive cho xong rồi sửa sau” nếu tạo chứng từ sai.

### 36.3. Không sửa dữ liệu gốc âm thầm

Dữ liệu lịch sử được correction nên có version/addendum theo policy, đặc biệt khi hồ sơ có giá trị chứng cứ. Data quality không phải lý do tự thay lịch sử không có dấu vết.

### 36.4. Kiểm tra số lượng và completeness theo record family

Một package hóa đơn có thể yêu cầu 1 header và N detail lines; không chỉ so byte length. Định nghĩa contract fields, relationships và mandatory references; test với dữ liệu giả.

## 37. Kiểm thử an toàn cho archive workflow

Một test suite cần bao gồm **đường hợp lệ, quyền bị từ chối, dữ liệu thiếu, lỗi hệ thống và trường hợp thay đổi trạng thái**.

### 37.1. Unit tests

- Eligibility theo business state và trigger.
- Retention clock, timezone, leap day, event lateness.
- Field projection allowlist loại raw phone/secret.
- Label/Unknown/compartment handling.
- Hold lookup và release.
- Idempotency key/dedup state.
- Payload schema và digest calculation.
- Policy version validation.
- Disposition conditions và copy references.

### 37.2. Integration tests

- Object write thành công nhưng catalog lỗi.
- Catalog thành công nhưng object checksum sai.
- Retry cùng archiveRef/sourceVersion.
- Concurrent workers xử lý cùng một record.
- Source version đổi giữa extract và commit.
- User offboard/assignment revoked trước retrieval.
- KMS key unavailable/rotated.
- Staging object vượt TTL.
- Search index chưa nhận label mới.
- Backup restore có stale ACL/deletion state.
- WORM/hold ngăn xóa; job không báo Disposed sai.

### 37.3. E2E tests

Từ source có data synthetic: chuyển đúng records/fields, verify catalog/payload, test quyền retrieve, field masking, source purge sau approved event, expiry/disposition, search index cleanup, temporary copy TTL và restore revalidation. Không dùng hồ sơ thật để demo.

### 37.4. Không test bằng delete production tùy tiện

Muốn chứng minh disposition nên dùng synthetic fixtures hoặc môi trường thử có topology giống thực; các bước production destructive phải theo authorization/change control riêng.

## 38. Ma trận kiểm thử archive, hold, restore và deletion

| Tình huống | Kết quả mong đợi |
|---|---|
| Order vẫn đang giao | Không eligible |
| Order đã đóng nhưng reconciliation chưa xong | Chưa archive theo rule này |
| Order đã đóng nhưng dispute active | Route policy case/hold, không purge |
| Record đã được delete hợp lệ | Không hồi sinh khi archive/replay |
| Thiếu label của attachment | Unknown/Review, không phát hành rộng |
| Field mới emergency_contact xuất hiện | Không tự vào archive projection |
| payment_secret trong raw entity | Không có trong archive evidence package |
| support_note có phone ngoài purpose | Không đưa vào default package |
| Staging upload incomplete | Không commit như verified |
| Checksum sai sau copy | Reject/retry, không purge nguồn |
| Schema incompatible | Hold/migrate có provenance |
| Catalog write lỗi sau object commit | Reconcile orphan, không báo hoàn tất |
| Object write lỗi sau catalog state pending | Không trả retrieval link |
| Hai jobs đồng thời cùng record | Idempotent, không nhân bản không quản lý |
| Source version thay đổi sau extract | Re-evaluate/retry theo contract |
| Job crash giữa stage và verify | Resume/cleanup theo TTL |
| Data owner chưa phê duyệt retention | Không tính mặc định tùy tiện |
| Không có trigger time đáng tin | Hold/review |
| Timestamp lệch timezone | Clock policy xử lý đúng |
| Retention chưa hết | Không dispose |
| Legal hold active | Không dispose trong scope |
| Legal hold release, retention đã hết | Reevaluate rồi disposition |
| Hold được tạo khi purge đang chạy | Recheck/concurrency control |
| Object current version xóa nhưng previous còn | Không tự báo fully disposed |
| Search index có OCR text từ object đã xóa | Cleanup needed |
| Retrieval user sai tenant | Deny record |
| Admin storage không có purpose business | Không tự được raw download |
| Pre-signed URL bị forward | Scope/TTL/recipient risk được kiểm tra |
| Raw retrieval được copy sang temp analytics | Track copy/TTL, field controls |
| KMS key không truy cập | Retrieval fails và alert; không giả định recoverable |
| Key rotation xong không đọc được old archive | Recovery test fail |
| Restore backup có ACL cũ | Reapply hiện hành |
| Restore backup có deleted record | Tombstone/deletion state ngăn phục vụ |
| Rebuild search index sau retention expiry | Không index expired/disposed records |
| Archive object ở cold tier cần rehydrate | Latency/cost nằm trong mục tiêu đã duyệt |
| WORM lock dài hơn retention không review | Design/policy risk |
| Log job ghi phone raw | Sentinel security test fail |
| CSV export từ archive có fields ngoài scope | Deny/field projection test fail |
| BI reader được view aggregate | Không raw drill-down ngoài quyền |
| External vendor nhận archive package | Recipient/purpose/contract controls |
| Disposition partial do replica lỗi | Không báo fully disposed |
| Evidence log chứa raw attachment | Test fail; giảm evidence |
| Synthetic file export với checksum đúng, đủ fields | PASS archive verified |

### 38.1. Test đường hợp lệ

Một hệ thống luôn từ chối archive/retrieve có thể trông an toàn nhưng không hoàn thành nhiệm vụ. Test người có quyền truy xuất hồ sơ đúng scope, đúng thời hạn, đúng field, và khôi phục được khi cần.

### 38.2. Test đường bị từ chối

Phải bao gồm cross-tenant, thiếu clearance/compartment, no-purpose, expired assignment, denied export, legal hold scope và unknown classification. Không chỉ test login role.

### 38.3. Test payload thật được tạo

Một unit test tính checksum đúng không chứng minh file export đúng fields. Test schema, serialized payload, manifest, object versions, temporary copies và log sinks.

## 39. Observability, cảnh báo và runbook của archive

Vận hành cần phân biệt **lỗi công nghệ** và **lỗi chính sách**.

### 39.1. Nhóm cảnh báo

| Loại | Ví dụ | Xử lý |
|---|---|---|
| Eligibility drift | Tăng backlog không giải thích | Review job/data state |
| Integrity failure | Digest mismatch | Quarantine, verify source/replica |
| Retention gap | Expired not disposed | Owner/hold review |
| Access violation | Cross-tenant retrieval attempt | Security triage |
| Key outage | Không giải mã archive | KMS/recovery procedure |
| Orphan object | Blob không có catalog | Reconcile/cleanup |
| Policy conflict | Hold và disposition cùng kích hoạt | Dừng destructive step, review |
| Recovery gap | Restore test fail | DR remediation |
| Data leak | Raw phone vào log/metadata | Contain và sửa nguồn |
| Cost anomaly | Retrieval/replica tăng đột biến | Investigate usage, không hạ controls tùy tiện |

### 39.2. Runbook truy xuất gấp

1. Xác minh yêu cầu, actor, purpose/case và scope.
2. Xác định exact archiveRef qua catalog được phân quyền.
3. Xác minh label, hold, retention/deletion state.
4. Kiểm tra mức dữ liệu tối thiểu cần.
5. Thực hiện retrieval với role phù hợp, ghi metadata audit.
6. Kiểm tra integrity/schema, không xuất raw thêm ngoài yêu cầu.
7. Cấp access có TTL hoặc workspace tạm.
8. Dọn bản tạm và xác minh sau thao tác.
9. Ghi kết quả và giới hạn.

### 39.3. Runbook khi không đọc được dữ liệu

Phân biệt object không tồn tại, key unavailable, policy deny, archive corrupt, parser incompatibility và cold tier chưa rehydrate. Không tìm đường bypass quyền chỉ để “xem file có mở được không”.

### 39.4. Báo cáo không chứa raw

Dashboard nên dùng counts, state, policy version, record family, tenant category/controlled refs. Không đưa customer phone/email/notes vào time-series labels hoặc alert.

## 40. Sự cố: archive bị chia sẻ sai hoặc dữ liệu không thể xóa

Giả sử một bucket chứa archive chứng từ bị cấp quyền read cho nhóm rộng; trong đó có tệp cũ chứa contact raw chưa được loại bỏ.

### 40.1. Quy trình ứng phó

1. **Contain:** thu hẹp IAM/ACL/link, tạm dừng export/retrieval nếu cần.
2. **Xác minh thực tế:** policy effective, principals, nhóm/guest, object versions, thời gian.
3. **Đánh giá dữ liệu:** nhãn, fields raw, số records, khả năng liên kết và mức C/I/A.
4. **Kiểm tra access logs:** ai có thể truy cập, tải/download thực tế theo evidence có sẵn.
5. **Tìm bản sao:** replicas, exports, screenshots, search index, logs, backup, partner copies.
6. **Phối hợp đầu mối:** Data owner, Security, Privacy/Legal và platform custodian.
7. **Khắc phục:** projection, ACL, key/secret review, retention/hold reconciliation, cleanup/copy handling.
8. **Nếu có secrets thực:** xem xét revoke/rotate theo incident procedure.
9. **Verify:** test deny/allow, metadata không raw, restore/retention không bị phá.
10. **Hậu kiểm:** bổ sung CI, policy guardrails, drift monitoring, data map.

### 40.2. Không coi thu hồi ACL là xóa bản đã tải

Những files đã download có thể tiếp tục tồn tại ngoài hệ thống. Cần tracking, requests và giới hạn xác minh theo scope. Báo cáo không được tuyên bố tất cả copies đã biến mất nếu chưa có bằng chứng.

### 40.3. Khi object bị WORM khóa

Nếu có dữ liệu không được phép giữ trong immutable object, cần đánh giá loại khóa, expiry, nghĩa vụ, người có thẩm quyền và khả năng xử lý được nền tảng hỗ trợ. **Không khuyến nghị bypass trái phép một retention lock**; cần hạn chế access/processing và xử lý theo policy/authority được duyệt.

### 40.4. Bằng chứng sự cố cũng cần retention

Log, forensic snapshot và incident ticket có thể chứa chính dữ liệu bị lộ. Không để evidence collection tái tạo một kho raw mới không có owner/hạn lưu.

## 41. Case study: archive dữ liệu đơn hàng sau giao hàng

### 41.1. Bối cảnh

Doanh nghiệp có Order Service, Support Portal, Delivery App, Finance Reconciliation, Search, Log/APM, BI và cold archive. Bảng operational có:

~~~text
order_ref                  INTERNAL
final_delivery_status      INTERNAL
completed_at               INTERNAL
reconciliation_ref         CONFIDENTIAL by local rubric
recipient_phone            CONFIDENTIAL
shipping_address           CONFIDENTIAL
payment_credential         RESTRICTED
customer_note              UNKNOWN / mixed unstructured
raw_http_debug             POTENTIALLY SENSITIVE
receipt_evidence_ref       classification per content
~~~

Nhãn ở đây là giả lập.

### 41.2. Thiết kế sai

Một cron chạy hằng đêm:

~~~text
SELECT *
FROM orders
WHERE created_at < cutoff

Serialize whole entity into JSON,
upload to public-indexed cold bucket,
then delete source rows immediately.
~~~

Hậu quả có thể xảy ra:

- Tạo bản sao raw contact, secret và debug không cần.
- Dùng created_at thay business retention trigger.
- Xóa nguồn khi giao dịch/dispute chưa xong.
- Chưa xác minh archive readable, checksum/schema.
- Bucket/index quyền quá rộng hoặc metadata có PII.
- Mọi record family dùng cùng retention.
- Không có legal hold/correction/deletion state.
- Restore sau này có thể hồi sinh dữ liệu đã xóa.
- Archive không có owner/kế hoạch disposition.

### 41.3. Thiết kế cải tiến

1. **Governance:** data owner phê duyệt record family "completed-order-evidence" và purpose đối soát, trường bắt buộc, trigger và retention schedule.

2. **Eligibility:** chỉ records closed/reconciled, không còn workflow active ảnh hưởng scope; xem hold, correction, deletion và label.

3. **Projection:** chọn final status, timestamp, reconciliationRef và approved receiptRef; omit raw phone/address/credential/debug nếu không cần.

4. **Archive write:** staging có quyền hẹp, manifest/checksum/schema validation, commit và catalog.

5. **Source cleanup:** sau verified commit và current policy check, purge những field/records operational được phép; track bản song tồn.

6. **Access:** Finance reviewer đọc đúng chứng từ qua case, support không có quyền đọc archive raw toàn tenant.

7. **Lifecycle:** expiration clock/hold review, disposal theo object versions/derived copies và deletion registry.

8. **Recovery:** restore synthetic tests, kiểm tra KMS/schema/labels và không reintroduce deleted records.

### 41.4. Bảng kết quả thiết kế

| Mục tiêu | Cơ chế | Cần kiểm chứng |
|---|---|---|
| Giảm dữ liệu giữ lâu | Approved field projection | Không có raw phone/secret/debug |
| Chuyển đúng lúc | Eligibility + business event trigger | Không archive record active |
| Bảo vệ hồ sơ | Label/ABAC/encryption | Sai tenant/purpose bị deny |
| Không mất chứng từ | Checksum, manifest, retrieval test | Đọc đúng version |
| Không giữ vô hạn | Retention clock, disposition | Expired records được xử lý |
| Không xóa nhầm | Hold/current state checks | Không purge case đang hold |
| Không hồi sinh dữ liệu | Deletion registry before replay | Restore không phục vụ deleted records |
| Có thể vận hành | Job states, metrics, runbooks | Retry và orphan cleanup |

### 41.5. Bài học

Archive tốt không phải chuyển dữ liệu càng nhiều càng tốt. Nó tạo **bộ hồ sơ tối thiểu và có trách nhiệm**, có thể truy xuất, kiểm chứng, bảo vệ và hết hạn.

## 42. Anti-patterns cần tránh

| Anti-pattern | Hậu quả | Cách cải thiện |
|---|---|---|
| Xem archive là backup | Thiếu khả năng tra cứu/records governance | Phân biệt mục tiêu và thiết kế riêng |
| Xem cold tier là retention | Giữ quá lâu hoặc xóa sai | Approved retention schedule |
| Chuyển mọi record “trên 90 ngày” | Sai trigger, case chưa đóng | Business eligibility |
| SELECT * làm archive package | Sao data thừa và secrets | Approved field projection |
| Archive nguyên full customer profile | Quá purpose | Tách record families |
| Giữ raw logs/debug cùng chứng từ | Lộ dữ liệu không cần | Debug minimization + log lifecycle |
| Không phân loại attachments | Đưa Unknown vào share rộng | Label/review trước |
| Copy xong xóa nguồn ngay | Mất dữ liệu khi object incomplete | Verify + catalog trước purge |
| Không có state/idempotency | Nhân bản hoặc bỏ sót | Saga/state machine |
| Manifest chứa phone/email | Metadata rò | Opaque refs |
| Hash dùng làm ẩn danh | Linkability/brute force | Output risk assessment |
| Chỉ có checksum không check fields | File sai vẫn có hash đúng | Schema/business validation |
| Không lưu schema version | Không đọc được về lâu dài | Version/compatibility tests |
| Storage operator đọc mọi raw | Privilege quá rộng | Separation of duties |
| Signed URL có hạn quá dài | Bearer link bị chia sẻ | Short TTL + scoped access |
| WORM mọi data vô hạn | Xung đột deletion/minimization | Record family/retention review |
| Hold toàn domain không expiry/review | Over-retention | Scoped hold governance |
| Release hold không xử lý expired | Records giữ thừa | Reevaluate disposition |
| Mất KMS key | Bytes tồn nhưng vô dụng | Key recovery controls |
| Xóa một object version tưởng đủ | Previous versions vẫn còn | Version-specific disposition |
| Xóa payload bỏ quên index | Snippets/OCR còn | Lineage/deletion propagation |
| Rehydrate rồi giữ temp mãi | Bản raw tăng | TTL + cleanup verification |
| Replay từ snapshot không xem tombstones | Hồi sinh records đã xóa | Current deletion registry |
| Khôi phục ACL cũ | Người đã mất quyền được đọc | Reapply current IAM/ABAC |
| Không test retrieval | Archive giả an toàn nhưng không dùng được | Periodic restore tests |
| Không log trạng thái actual | Không chứng minh archive/xóa | Metadata audit |
| Dashboard index all contacts | Tạo kho PII mới | Minimum catalog |
| Mã hóa nhưng public bucket | Rủi ro truy cập/key | Layered IAM/encryption |
| Lưu vì “có thể cần sau” | Retention vô hạn | Specific purpose/owner |
| Chỉ tính storage cost | Bỏ fees, key, DR, compliance | TCO và data reduction |

## 43. Bài tập tình huống

### Tình huống A — Đã giao hàng nhưng đang dispute

Order đã DELIVERED 120 ngày trước, nhưng khách đang có dispute mở; cron muốn archive và xóa toàn record.

**Câu hỏi:** Eligibility có đủ chưa?

**Gợi ý:** Chưa. Cần business state, dispute/case policy, legal hold nếu áp dụng, retention trigger đúng, projected fields và quyền xóa nguồn.

### Tình huống B — Cold bucket chứa credentials

Archive service dùng SELECT * và sao payment_credential vào JSON. Tệp đã ở encrypted cold storage.

**Câu hỏi:** Mã hóa đã giải quyết minimization chưa?

**Gợi ý:** Không. Dữ liệu thừa vẫn được giữ; sửa projection, xử lý bản sao đã tạo và rủi ro credential theo incident workflow.

### Tình huống C — Object storage thông báo upload thành công

HTTP 200 nhưng file thiếu phần detail; job xóa dữ liệu operational ngay.

**Câu hỏi:** Cần verify gì?

**Gợi ý:** Manifest completeness, record counts/relations, schema, checksum, retrieval/commit catalog; đừng purge sau upload response đơn lẻ.

### Tình huống D — Hold và retention expiry

Một object đã đến hạn xóa nhưng đang có hold được phê duyệt; job disposition vẫn xóa.

**Câu hỏi:** Sai bước nào?

**Gợi ý:** Current hold check/authorization, concurrency control và policy exception. Expired khác Disposed; hold không tự cấp read.

### Tình huống E — Tìm dữ liệu từ archive bằng số điện thoại

Đội hỗ trợ muốn index toàn bộ phone raw trong catalog để tìm nhanh, dù chỉ cần chứng từ theo case.

**Câu hỏi:** Có lựa chọn an toàn hơn không?

**Gợi ý:** Opaque references/controlled lookup, scope-checked search, giảm raw index và quyền theo purpose; không tạo kho contact mới.

### Tình huống F — Mất key

Object và manifest còn đủ nhưng KMS key bị xóa do quy trình rotation nhầm.

**Câu hỏi:** Archive có còn đáp ứng availability không?

**Gợi ý:** Chưa chắc. Test key recovery, cách rotation/escrow được phê duyệt và restore, không chỉ checksum bytes.

### Tình huống G — Rehydration không được xóa

Một reviewer tải record Restricted từ cold storage vào temp analytics bucket. Vài tháng sau bản này vẫn còn ở tier hot.

**Câu hỏi:** Đó có phải archive đúng vòng đời?

**Gợi ý:** Temporary retrieval tạo bản sao cần owner, TTL, quyền, cleanup và tracking.

### Tình huống H — Object đã xóa nhưng search index còn

Deletion service xóa current object, nhưng previous version và OCR text vẫn tìm thấy.

**Câu hỏi:** Có thể báo DISPOSED không?

**Gợi ý:** Không; phải kiểm tra versioning và derived copies, ghi partial status, xử lý theo policy.

### Tình huống I — Copy từ archive sang AI model

Analyst được quyền xem tổng hợp đơn hàng, nhưng retrieval tool cấp full archived customer JSON cho AI external để tạo báo cáo.

**Câu hỏi:** Ranh giới nào bị vượt?

**Gợi ý:** Field-level/purpose/recipient policy; dữ liệu đã vào model trước khi output mask. Cần minimal projection, ACL và provider review.

### Tình huống J — Storage rẻ nên giữ vô hạn

Đội platform lập luận cold storage rất rẻ nên không cần xóa dữ liệu cũ.

**Câu hỏi:** Điều gì thiếu?

**Gợi ý:** Purpose/retention obligations, data minimization, lifecycle cho copies, security cost và deletion governance.

### Tình huống K — Restore từ snapshot cũ

Bản backup chứa khách đã được xóa ở source và ACL của nhân viên đã rời công ty. Sau restore, BI index toàn bộ.

**Câu hỏi:** Cần bước nào trước khi mở truy cập?

**Gợi ý:** Reconcile deletion/tombstones, current labels, IAM/ABAC, retention/hold, field scope và search index.

### Tình huống L — Archive file có label Unknown

Một PDF đính kèm chưa phân loại được tự đưa vào kho shared Internal sau khi ticket đóng.

**Câu hỏi:** Điều kiện nào sai?

**Gợi ý:** Unknown không mặc định Internal/Public; cần review/conditional holding theo policy và quyền hẹp.

### Tình huống M — Metadata về đối tượng cụ thể

Archive catalog không chứa payload nhưng object name bằng email/phone của khách.

**Câu hỏi:** Có rò không?

**Gợi ý:** Có thể. Object metadata/index/log được nhiều nơi đọc, cần opaque IDs và phân quyền catalog.

### Tình huống N — Chuyển định dạng làm mất thông tin

Một số tiền từ source decimal bị serialize thành float, gây lệch đối soát, trong khi checksum vẫn khớp file mới.

**Câu hỏi:** Vì sao checksum chưa đủ?

**Gợi ý:** Integrity bytes của file không chứng minh dữ liệu đúng; cần source comparison/schema/precision checks và versioning.

## 44. Checklist xây dựng và vận hành Archive data

### 44.1. Mục đích và phạm vi

- [ ] Có asset inventory, owner, steward, custodian và business purpose.
- [ ] Phân biệt archive, backup, snapshot, retention và legal hold.
- [ ] Định nghĩa record families và trường cần lưu theo mục đích.
- [ ] Có classification/C/I/A, compartments và obligation tags phù hợp.
- [ ] Retention rule/trigger được phê duyệt, không bịa thời hạn theo nhãn.
- [ ] Có cách xử lý hồ sơ Unknown, dispute, correction, pending deletion.
- [ ] Không SELECT * hoặc serialize raw entity nếu không cần.
- [ ] Tách support notes, logs, contact và secrets theo lifecycle riêng.

### 44.2. Quy trình archive

- [ ] Eligibility kiểm tra current business state và policy.
- [ ] Archive job có workload identity và tenant/asset scope.
- [ ] Có idempotency key, retry/reconciliation và batch controls.
- [ ] Có approved projection theo field/version.
- [ ] Staging có quyền, TTL và cleanup.
- [ ] Payload + manifest có schema/version, checksum và provenance.
- [ ] Verify nội dung, business completeness, manifest trước commit.
- [ ] Catalog phản ánh chính xác object/verified state.
- [ ] Chỉ purge operational copy sau verified commit và permission mới.
- [ ] Theo dõi orphan objects, duplicate versions và source purge backlog.

### 44.3. Lưu trữ và quyền

- [ ] Tier được chọn theo mục tiêu truy xuất, chi phí và availability.
- [ ] Bucket/object private by default; không raw PII trong object keys.
- [ ] Key management có role separation, rotation và recovery tests.
- [ ] WORM/immutability chỉ dùng khi phù hợp retention/deletion review.
- [ ] Legal hold được gắn có scope, authority, review/release.
- [ ] Catalog/search index có ABAC và tối thiểu hóa metadata.
- [ ] Retrieval yêu cầu principal, purpose, label, tenant/case và action.
- [ ] Bulk export và break-glass có quyền/approval riêng.
- [ ] Không tạo bearer URLs dài hạn hoặc copy raw vào tool khác mặc định.

### 44.4. Vòng đời, xóa và restore

- [ ] Expiration clock có trigger/timezone/version rõ.
- [ ] Disposition xem current holds, copy registry và nghĩa vụ.
- [ ] Xử lý object versions, replicas, indexes, caches và working copies.
- [ ] Evidence disposition tối thiểu, không giữ raw đã hết purpose.
- [ ] Khi archive được restore/replay, kiểm tra deletion/tombstones hiện hành.
- [ ] Reapply current classification, IAM/ABAC, output field profile.
- [ ] Search indexes và derivatives có delete propagation.
- [ ] Backups/immutable versions được xử lý theo policy và hạn chế thực tế.
- [ ] Retention/deletion và data subject request có owner và audit.
- [ ] Temporary rehydration có TTL và cleanup validation.

### 44.5. QA và vận hành

- [ ] Có test synthetic cho archive, retrieval, hold và deletion.
- [ ] Có test checksum/schema/business completeness và parser compatibility.
- [ ] Có test key rotation/unavailable và restore success/latency.
- [ ] Có test cross-tenant, label/compartment và no-purpose denial.
- [ ] Có test concurrent jobs, staging crash, orphan cleanup và retries.
- [ ] Có test không raw contact/secret trong logs, metadata, exports.
- [ ] Có metric integrity, backlog, expired-not-disposed và copy coverage.
- [ ] Có runbook khi object không đọc được, giữ sai hoặc lộ quyền.
- [ ] Có cost review nhưng không dùng chi phí làm quyền giữ/xóa.
- [ ] Có evidence readback, vận hành và review khi policy/schema/vender thay đổi.
- [ ] Có phân biệt STEP 4 viết tài liệu với QA chuyên môn và triển khai production.

---

**Điểm cần ghi nhớ:** **Archive data** không phải cất mọi dữ liệu cũ vào một nơi rẻ hoặc bất biến mãi mãi. Đây là **quy trình có mục đích và vòng đời**: xác định records cần giữ, chọn đúng field, kiểm tra eligibility, ghi/verify payload và manifest, áp classification/ABAC, quản lý keys, retention và holds, cho retrieval theo quyền, rồi dispose có bằng chứng. **Archive khác backup, storage tier khác retention, expired khác disposed, xóa object hiện hành khác xóa mọi bản sao**. Muốn archive có thể tin cậy, phải giữ **provenance, schema, checksums và recovery khả dụng**, đồng thời đảm bảo restore/replay không hồi sinh dữ liệu đã được xử lý xóa hoặc mở lại quyền cũ. **Minimization, retention, deletion, bảo vệ log, test data và downstream copies** phải đi cùng archive từ đầu đến cuối.


