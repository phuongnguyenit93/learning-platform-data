# Retention policy theo label – Chính sách lưu giữ dữ liệu dựa trên nhãn

**Retention policy theo label** là cách dùng **nhãn phân loại dữ liệu (data label)** làm một đầu vào để xác định, áp dụng và kiểm chứng các quy tắc lưu giữ, giới hạn truy cập, xử lý khi hết hạn và xóa dữ liệu trong suốt vòng đời. Nhãn giúp hệ thống biết đối tượng cần bảo vệ ở mức nào, có loại dữ liệu đặc biệt gì và đường xử lý nào cần kiểm soát nghiêm ngặt. Tuy nhiên, **nhãn nhạy cảm không tự quyết định số ngày, tháng hoặc năm được phép lưu giữ**.

Ví dụ, một token xác thực có thể được gắn RESTRICTED và chỉ cần tồn tại trong thời gian rất ngắn theo cơ chế vận hành. Một chứng từ tài chính cũng có thể mang nhãn bảo vệ cao nhưng phải được lưu trong một khoảng thời gian có căn cứ từ nghiệp vụ hoặc nghĩa vụ áp dụng. Ngược lại, bản tin PUBLIC đã được công bố không mặc nhiên phải lưu mãi. Muốn xác định thời hạn, cần xét **mục đích, loại hồ sơ, thời điểm phát sinh sự kiện, căn cứ/nghĩa vụ, trạng thái yêu cầu xóa và chính sách của hệ thống**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, retention theo label nối chính sách **kiểm kê, phân loại, tối thiểu hóa, mục đích sử dụng và phạm vi chia sẻ** với các hành động cụ thể: giới hạn sao chép, masking/redaction, TTL, archive, chặn truy cập, xóa, ghi bằng chứng và quản lý log, cache, backup, bản xuất, dữ liệu kiểm thử.

> **Nguyên tắc cốt lõi:** dùng label để lựa chọn **kiểm soát bảo vệ và luồng xử lý**, nhưng chọn thời hạn giữ/xóa dựa trên **mục đích, loại dữ liệu, nghĩa vụ và quyết định đã được phê duyệt**. Không được dùng nhãn làm lý do tự động giữ dữ liệu vô hạn hoặc xóa dữ liệu đang có nghĩa vụ lưu giữ hợp lệ.

## 1. Retention policy giải quyết câu hỏi nào?

**Data retention** là việc giữ dữ liệu trong phạm vi và thời gian cần thiết theo mục đích hoặc nghĩa vụ phù hợp. **Data disposal/deletion** là các hành động khi dữ liệu không còn cần được giữ, có thể là xóa, hết hạn, hủy bản sao, vô hiệu hóa quyền, hoặc biến đổi theo chính sách nếu hành động đó đáp ứng mục đích và quy định.

Một retention policy cần trả lời ít nhất:

1. **Dữ liệu nào?** Asset, field, document, bản ghi, log, file xuất hay bản sao nào thuộc phạm vi?
2. **Mục đích nào?** Dùng cho giao dịch, hỗ trợ, vận hành, điều tra an ninh, kiểm toán, thử nghiệm hay mục đích khác?
3. **Tại sao được giữ?** Căn cứ xử lý, nhu cầu thực tế hoặc nghĩa vụ nào áp dụng?
4. **Bắt đầu tính từ đâu?** Ngày tạo, đóng ticket, giao hàng hoàn tất, hợp đồng kết thúc hoặc một sự kiện xác nhận khác?
5. **Khi nào xem xét hết hạn?** Một khoảng thời gian, một mốc nghiệp vụ, điều kiện thay đổi hoặc việc kết thúc mục đích?
6. **Dữ liệu hết hạn sẽ ra sao?** Xóa, chuyển archive có kiểm soát, giảm chi tiết, hoặc giữ lại phần tối thiểu vì nghĩa vụ khác?
7. **Có ngoại lệ nào?** Legal hold, điều tra đã được ủy quyền, tranh chấp hoặc thời hạn theo nghĩa vụ cụ thể?
8. **Ai và hệ thống nào thực thi?** Owner, policy engine, TTL job, kho đối tượng, consumer hoặc đối tác?
9. **Làm sao kiểm chứng?** Báo cáo job, kết quả đối soát, audit event, trạng thái các bản sao và ngoại lệ?

Một nhãn như CONFIDENTIAL có thể cảnh báo rằng cần **giới hạn quyền đọc và log về tác vụ xóa**, nhưng không trả lời đầy đủ bất kỳ câu hỏi nào về thời điểm tính hạn và căn cứ giữ dữ liệu.

## 2. Phân biệt sensitivity label, data category, purpose và retention class

Nhiều tổ chức dùng chung một trường label để biểu diễn các loại metadata khác nhau. Điều này làm hệ thống dễ áp dụng sai quy tắc vòng đời.

| Thành phần | Câu hỏi | Ví dụ | Vai trò trong retention |
| --- | --- | --- | --- |
| **Sensitivity label** | Tiết lộ dữ liệu gây hậu quả gì? | PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED | Quy định biện pháp bảo vệ khi lưu, chuyển, xóa và kiểm tra. |
| **Data category** | Nội dung dữ liệu thuộc nhóm gì? | CONTACT_DATA, AUTH_SECRET, FINANCIAL_DATA, FREE_TEXT | Giúp chọn loại hồ sơ và các quy tắc chuyên biệt. |
| **Processing purpose** | Dữ liệu được dùng để làm gì? | ORDER_FULFILLMENT, SUPPORT_RESOLUTION | Xác định tính cần thiết và khi nào mục đích kết thúc. |
| **Record/retention class** | Hồ sơ thuộc lớp vòng đời nào? | SUPPORT_TICKET, REPORT_STAGING, SECURITY_AUDIT | Liên kết thời hạn, retention trigger và hành động kết thúc. |
| **Legal/contractual obligation** | Có nghĩa vụ được xác định nào buộc giữ/giới hạn? | Obligation reference đã review | Có thể đặt yêu cầu riêng; phải đối chiếu quy định áp dụng. |
| **Review state** | Quyết định đã được duyệt chưa? | PENDING_REVIEW, APPROVED, EXPIRED | Quyết định có được phép thực thi tự động không. |
| **Hold state** | Có yêu cầu tạm dừng xóa hợp lệ không? | ACTIVE_HOLD, NONE | Có thể hoãn một số hành động xóa trong phạm vi được duyệt. |

**Retention class** không nên được nhầm với **sensitivity class**. Một tài liệu RESTRICTED có thể thuộc lớp hồ sơ cần giữ lâu trong phạm vi được phép; một token RESTRICTED có thể có thời hạn rất ngắn. Cùng nhãn nhạy cảm, hai chính sách retention vẫn có thể khác nhau hoàn toàn.

Tương tự, nhãn PUBLIC có thể khiến việc công bố được cho phép theo quy trình, nhưng không cho phép tự lưu vô hạn một bản gốc, một hồ sơ xử lý hoặc metadata dùng tạo tài liệu đó.

## 3. Ma trận nhãn và biện pháp xử lý vòng đời

Ma trận sau **minh họa biện pháp bảo vệ**, không đưa ra số ngày lưu giữ cố định cho từng nhãn.

| Biện pháp | PUBLIC | INTERNAL | CONFIDENTIAL | RESTRICTED |
| --- | --- | --- | --- | --- |
| **Quyền đọc khi còn lưu** | Theo phạm vi công bố đã duyệt | Người có nhu cầu nội bộ | Vai trò và mục đích được ủy quyền | Nhóm được chỉ định rất hạn chế |
| **Cách bảo vệ khi lưu** | Bảo vệ tính toàn vẹn và nguồn phát hành | Kiểm soát quyền và vùng lưu nội bộ | Quyền hẹp, mã hóa khi phù hợp, giám sát truy cập | Biện pháp bảo vệ đặc biệt, quản trị đặc quyền/khóa chặt |
| **Bản sao tạm và export** | Giới hạn theo mục đích của bản sao | Theo chính sách nội bộ | Cần xét trường, người nhận, TTL và vị trí | Tránh tạo bản sao; ngoại lệ phải được phê duyệt và kiểm soát chặt |
| **Xử lý hết hạn** | Theo record class và purpose | Theo record class và purpose | Theo record class và purpose, kiểm chứng nghiêm ngặt | Theo record class và purpose, kiểm chứng/giám sát tăng cường |
| **Audit xóa** | Theo rủi ro và chính sách | Ghi event cần thiết | Ghi đủ tham chiếu/khối lượng/kết quả, không log nội dung | Kiểm tra quyền, người duyệt và đối soát có thẩm quyền khi cần |
| **Backup/restore** | Bảo đảm tính toàn vẹn phù hợp | Vòng đời backup được quản trị | Bảo vệ theo nội dung, kiểm soát restore | Kiểm soát restore đặc biệt, tránh phát tán bản nhạy cảm |

Các ví dụ không thay thế ma trận phân loại thực tế của tổ chức. Chẳng hạn, một file PUBLIC dùng trong vận hành trọng yếu có thể cần tính toàn vẹn và sẵn sàng cao; nhãn PUBLIC không có nghĩa có thể xóa tùy tiện hoặc không cần backup.

**Quy tắc thực hành:** sensitivity càng cao thường càng cần giới hạn bản sao và quyền, nhưng thời hạn lưu **không có quan hệ tuyến tính bắt buộc** với độ nhạy cảm. Thời gian lưu có thể ngắn hoặc dài tùy mục đích và nghĩa vụ cụ thể.

## 4. Mô hình quyết định thời hạn theo nhiều điều kiện

Một chính sách retention nên liên kết nhiều nguồn thông tin đã được duyệt:

~~~text
Retention decision =
    mục đích xử lý
  + loại hồ sơ / nhóm dữ liệu
  + nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu hợp lệ
  + sự kiện bắt đầu tính hạn
  + trạng thái sử dụng và vòng đời
  + hold/ngoại lệ có thẩm quyền
  + vị trí bản sao và giới hạn hệ thống
  + yêu cầu bảo vệ theo label
~~~

Đây là **mô hình suy nghĩ**, không phải công thức cộng số học. Một số điều kiện quyết định **được giữ bao lâu**, một số quyết định **được giữ ở đâu và ai đọc được**, số khác quyết định **có được xóa tại thời điểm kiểm tra không**.

### Ví dụ cùng một sensitivity nhưng khác retention

| Asset | Sensitivity minh họa | Mục đích/loại hồ sơ | Trigger phù hợp | Cách xác định thời hạn |
| --- | --- | --- | --- | --- |
| File log có token bị ghi nhầm | RESTRICTED | Sự cố an ninh và xử lý bí mật lộ | Thời điểm phát hiện/sự cố | Theo quy trình sự cố, nghĩa vụ và nhu cầu chứng cứ; ngăn lưu thừa. |
| Hồ sơ xác minh có giấy tờ | RESTRICTED | Xác minh được phép trong trường hợp cụ thể | Hoàn thành hoặc đóng hồ sơ | Theo nghĩa vụ và mục đích xác minh đã xác định. |
| Ticket hỗ trợ chứa email | CONFIDENTIAL | Xử lý và theo dõi yêu cầu khách hàng | Ticket đóng/giải quyết | Theo chính sách hồ sơ hỗ trợ đã phê duyệt. |
| Cache kênh liên hệ | CONFIDENTIAL | Tăng tốc truy xuất tạm | Tạo cache, cập nhật hoặc hết hiệu lực | Theo TTL và invalidation phù hợp với mục đích cache. |
| Thống kê tổng hợp đã duyệt | INTERNAL hoặc mức đã đánh giá | Báo cáo hoạt động | Kỳ báo cáo/kết thúc nhu cầu | Theo mục đích báo cáo, không mặc định bằng dữ liệu gốc. |
| Tài liệu FAQ công bố | PUBLIC | Cung cấp thông tin chính thức | Thay phiên bản hoặc ngừng công bố | Theo chính sách xuất bản/lưu trữ tài liệu. |

Không nên suy ra thời hạn cụ thể từ ví dụ này. Nếu hoạt động xử lý chịu quy định về lưu trữ hồ sơ, kế toán, bảo vệ dữ liệu hoặc chứng cứ, người có trách nhiệm cần **xác minh khuôn khổ áp dụng** và ghi bằng chứng lựa chọn chính sách.

## 5. Retention clock: khi nào bắt đầu tính hạn?

Một lỗi phổ biến là dùng **createdAt** cho mọi bản ghi, bất kể bản ghi còn đang phục vụ công việc. Chính sách tốt cần ghi **retention trigger** rõ ràng.

| Trigger | Dùng khi | Câu hỏi cần xác định |
| --- | --- | --- |
| **CREATED_AT** | File tạm, cache, event có TTL tính từ lúc tạo | Thời điểm tạo có thống nhất giữa các hệ thống? |
| **LAST_ACTIVITY_AT** | Một số dữ liệu phụ thuộc vào lần hoạt động cuối | Hành động nào được tính là activity, có bị kéo dài vô hạn? |
| **TICKET_CLOSED_AT** | Hồ sơ hỗ trợ có vòng đời từ lúc giải quyết | Ticket mở lại thì đồng hồ có được đặt lại không? |
| **ORDER_COMPLETED_AT** | Bản ghi giao dịch cần xét sau hoàn tất | Trạng thái “hoàn tất” do SoR nào xác nhận? |
| **CONTRACT_TERMINATED_AT** | Hồ sơ phụ thuộc kết thúc quan hệ | Có nhiều hợp đồng hoặc nghĩa vụ nối tiếp không? |
| **PURPOSE_ENDED_AT** | Dataset reuse hoặc thử nghiệm kết thúc mục tiêu | Ai xác nhận mục đích đã kết thúc và người nhận đã được thông báo? |
| **EXPLICIT_EXPIRY_AT** | Token, liên kết tạm hoặc phiên xử lý có hạn tự xác định | Expiry được ghi từ nguồn có thẩm quyền và không bị client tự nới? |

**TTL** chỉ là một công cụ thực thi; nó không chứng minh thời gian lưu hợp lệ. Nếu một object store đặt TTL 30 ngày nhưng mục đích yêu cầu xóa ngay sau khi xử lý, cấu hình đó có thể giữ dữ liệu thừa. Ngược lại, đặt TTL quá ngắn đối với tài sản đang có nghĩa vụ lưu giữ có thể làm mất chứng cứ.

### Ví dụ về ticket được mở lại

Giả sử retention bắt đầu từ lần đóng cuối cùng theo chính sách. Ticket đóng ngày A, mở lại ngày B và đóng lại ngày C. Hệ thống phải phân biệt **ngày đóng đầu**, **ngày đóng cuối** và phiên bản quyết định. Không tự chọn MAX(createdAt, updatedAt) nếu updatedAt cũng thay đổi do đồng bộ hoặc thao tác kỹ thuật không liên quan đến mục đích.

Khi trigger chưa rõ, trạng thái cần được đưa vào review thay vì tùy tiện tính thời hạn từ đồng hồ hệ thống của một bản sao.

## 6. Policy precedence: xử lý nhiều quy tắc cùng áp dụng

Một asset có thể thuộc nhiều mục đích và nhiều quy tắc, ví dụ ticket phục vụ hỗ trợ, đồng thời có phần audit để điều tra sự cố. Không thể đơn giản chọn thời hạn dài nhất hoặc ngắn nhất mà không biết **phạm vi dữ liệu và nghĩa vụ**.

Quy trình đánh giá xung đột:

1. **Xác định mục đích và nghĩa vụ đã được phê duyệt** cho từng loại hồ sơ hoặc trường.
2. **Tách dữ liệu có phạm vi khác nhau:** ticket nội dung đầy đủ, audit event rút gọn, thống kê tổng hợp có thể cần retention riêng.
3. **Kiểm tra nghĩa vụ giữ lại hoặc giới hạn lưu**, điều kiện bắt đầu và thời hạn hiệu lực.
4. **Xem legal hold/ngoại lệ** có áp dụng đúng tài sản và khoảng thời gian không.
5. **Tối thiểu hóa phần được tiếp tục giữ:** nếu chỉ cần chứng minh một sự kiện, không mặc nhiên giữ nguyên toàn bộ file nhạy cảm.
6. **Ghi quyết định có owner, reviewer, reasonRef và policy version** khi phải xử lý ngoại lệ/xung đột.
7. **Áp dụng ở từng bản sao** và xác minh không có đường restore làm lặp dữ liệu đã được xử lý.

Ví dụ, một tổ chức có thể giữ **metadata audit tối thiểu** vì nhu cầu hợp lệ sau khi xóa bản nháp ticket không còn cần thiết. Nhưng phải tránh suy luận rằng “còn audit” là lý do để giữ mọi attachment.

### Trạng thái policy nên có ý nghĩa rõ

- **ACTIVE:** chính sách đã được phê duyệt và đủ điều kiện thực thi.
- **PENDING_REVIEW:** thiếu căn cứ/trigger/owner hoặc có xung đột; không tự động xóa hay nới thời hạn.
- **EXPIRED:** policy cũ đã hết hiệu lực và có version thay thế theo quy trình.
- **HOLD_ACTIVE:** một tập tài sản cụ thể đang có hold hợp lệ.
- **EXCEPTION_APPROVED:** ngoại lệ đã được phê duyệt về phạm vi, thời điểm và biện pháp kiểm soát.
- **DELETION_PENDING/COMPLETED/FAILED:** trạng thái thực thi, không phải nhãn nhạy cảm.

Không đồng nhất **policy đã duyệt** với **job đã chạy thành công**. Đó là hai loại bằng chứng khác nhau.

## 7. Kiến trúc retention policy theo label

~~~mermaid
flowchart TD
    A["Data inventory + SoR + lineage"] --> B["Nhãn sensitivity/category + version"]
    C["Purpose registry + record class"] --> D["Retention policy decision point"]
    B --> D
    E["Nghĩa vụ/hold/ngoại lệ đã được duyệt"] --> D
    F["Sự kiện vòng đời từ nguồn có thẩm quyền"] --> D
    D --> G{"Đã đủ thông tin và đến hạn?"}
    G -->|Chưa rõ| H["PENDING_REVIEW và giới hạn thao tác"]
    G -->|Chưa đến hạn| I["Tiếp tục bảo vệ, giám sát và đánh giá lại"]
    G -->|Có hold hợp lệ| J["Giữ trong phạm vi hold + review định kỳ"]
    G -->|Đến hạn, được phép xử lý| K["Policy enforcement: xóa / biến đổi / archive có điều kiện"]
    K --> L["Xử lý nguồn và các bản sao liên quan"]
    L --> M["Đối soát, audit tối thiểu, retry và ngoại lệ"]
    M --> N["Đóng hồ sơ khi kiểm chứng hoàn tất"]
~~~

Các thành phần chính:

| Thành phần | Vai trò |
| --- | --- |
| **Data catalog / inventory** | Tài sản, owner, nhãn, loại hồ sơ, SoR, bản sao, người nhận. |
| **Purpose/obligation registry** | Cơ sở xác định thời hạn và điều kiện lưu/giữ theo nghiệp vụ, nghĩa vụ. |
| **Policy decision point (PDP)** | Đánh giá quy tắc, trigger, hold, version và quyết định hành động phù hợp. |
| **Policy enforcement point (PEP)** | Thực thi TTL, delete, lifecycle, export restriction hoặc archive theo quyền. |
| **Lineage/consumer registry** | Xác định cache, index, queue, file xuất, backup, đối tác có dữ liệu liên quan. |
| **Evidence/audit store** | Lưu tham chiếu, policy version, actor/job, thời điểm, phạm vi, trạng thái. |
| **Exception/review workflow** | Giải quyết tài sản chưa đủ metadata, hold hoặc xử lý thất bại. |

**Policy engine không nên tin nhãn, purpose hay expiry do client tự gửi** nếu các giá trị này có thể làm giảm mức bảo vệ hoặc dẫn đến xóa. Phải truy xuất nguồn có thẩm quyền, xác thực thay đổi và ghi revision của quyết định.

## 8. Ví dụ cấu hình retention policy có version

YAML sau là **mô hình học tập**, không phải cú pháp tiêu chuẩn mà một nền tảng tự thực thi. Những thời hạn cụ thể cần được thay bằng policy đã được tổ chức phê duyệt.

~~~yaml
retentionGovernance:
  policyRegistryRef: DATA_RETENTION_POLICIES
  version: "2.0"
  ownerRole: data_governance
  defaultWhenUnknown: PENDING_REVIEW
  unknownLabelAction: RESTRICT_SHARING_AND_REVIEW
  denyClientControlledExpiryExtension: true

  labelVocabularyRef: DATA_LABELS@2.0
  protectionBySensitivity:
    PUBLIC:
      handlingPolicyRef: PUBLIC_HANDLING
    INTERNAL:
      handlingPolicyRef: INTERNAL_HANDLING
    CONFIDENTIAL:
      handlingPolicyRef: CONFIDENTIAL_HANDLING
      deletionAuditRequired: true
    RESTRICTED:
      handlingPolicyRef: RESTRICTED_HANDLING
      deletionAuditRequired: true
      privilegedActionReviewRef: RESTRICTED_DELETION_REVIEW

  retentionClasses:
    - id: SUPPORT_TICKET
      purposeRef: SUPPORT_RESOLUTION
      dataCategoryRefs: [CONTACT_DATA, FREE_TEXT]
      startTrigger: TICKET_CLOSED_AT
      durationPolicyRef: SUPPORT_RECORD_RETENTION
      onExpiry: DELETE_OR_REDUCE_AS_APPROVED
      copyPropagationRef: SUPPORT_DATA_LINEAGE
    - id: DELIVERY_REPORT_STAGING
      purposeRef: DELIVERY_METRICS
      startTrigger: CREATED_AT
      durationPolicyRef: APPROVED_REPORT_STAGING_TTL
      onExpiry: DELETE_TEMPORARY_COPY
      copyPropagationRef: REPORT_STAGING_LINEAGE
    - id: SECURITY_AUDIT
      purposeRef: SECURITY_INVESTIGATION
      startTrigger: EVENT_AT
      durationPolicyRef: SECURITY_AUDIT_RETENTION
      onExpiry: DISPOSE_IF_NO_VALID_HOLD
      copyPropagationRef: SECURITY_LOG_LINEAGE

  holdPolicy:
    requiresApprovedDecision: true
    requiresScopeAndReviewDate: true
    holdDecisionRegistryRef: DATA_HOLDS

  evidence:
    recordPolicyVersion: true
    recordActionAndOutcome: true
    prohibitRawSensitivePayload: true
~~~

Giá trị durationPolicyRef là **tham chiếu đến chính sách đã được phê duyệt**, không phải một thời lượng ngầm định. Label vocabulary và retention policy có version riêng; sửa handlingPolicyRef cũng không tự đồng nghĩa thay thời gian lưu.

### Ví dụ metadata của một tài sản

~~~yaml
dataAsset:
  assetRef: support-ticket-attachment
  dataOwner: support_operations
  technicalOwner: support_platform
  sourceOfRecordRef: support-service
  label:
    sensitivity: CONFIDENTIAL
    categories: [DOCUMENT_ATTACHMENT, CONTACT_DATA]
    vocabularyRef: DATA_LABELS@2.0
    reviewStatus: APPROVED
  purposes:
    - SUPPORT_RESOLUTION
  retention:
    classRef: SUPPORT_TICKET
    policyRef: DATA_RETENTION_POLICIES@2.0
    startTrigger: TICKET_CLOSED_AT
    triggerSourceRef: support-ticket-workflow
    expireAt: PENDING_APPROVED_TRIGGER
    holdState: NONE
    enforcementStatus: NOT_DUE
  lineageRef: SUPPORT_ATTACHMENT_COPIES
  reviewTriggers:
    - purpose_change
    - new_data_category
    - retention_policy_change
    - hold_change
    - copy_location_change
~~~

Không nên coi trạng thái APPROVED trong ví dụ là phê duyệt thật. Một workflow triển khai phải kiểm tra thẩm quyền, phạm vi asset, căn cứ và phiên bản chính sách trước khi cho phép tự động xử lý.

## 9. Retention theo field, record và dataset

Tài sản có thể chứa nhiều loại dữ liệu với các mục đích và nghĩa vụ khác nhau. Nếu áp dụng một thời hạn chung cho cả database, hệ thống có thể giữ thừa hoặc xóa thiếu.

| Cấp độ | Ưu điểm | Điểm cần thận trọng |
| --- | --- | --- |
| **Field/attribute** | Có thể loại địa chỉ/email không cần mà vẫn giữ metadata hợp lệ | Cần tránh truy cập bản gốc qua endpoint khác và cập nhật index/bản sao. |
| **Record** | Phù hợp khi từng đơn, ticket hay phiên có trigger riêng | Phải xác định owner, trạng thái nghiệp vụ và thời điểm bắt đầu. |
| **Dataset/table** | Dễ cấu hình lifecycle đồng nhất | Có thể chứa nhiều purpose, sensitivity hoặc bản ghi chưa đến hạn. |
| **Document/file** | Dễ theo dõi object, version, ACL và deletion | Tài liệu có thể chứa nhiều trường/dữ liệu bên thứ ba; xóa toàn file có thể không phù hợp. |
| **Partition/bucket** | Hỗ trợ xóa theo nhóm/TTL ở quy mô lớn | Các dữ liệu trong cùng partition phải thực sự có quy tắc tương thích. |

Ví dụ hệ thống ticket lưu contactEmail, customerMessage, loại lỗi và audit trạng thái. Khi mục đích hỗ trợ kết thúc, có thể cần xóa nội dung hoặc file đính kèm trước một số metadata đã được xét riêng. Nhưng điều đó phải được xác định bởi **retention policy hợp lệ**, không chỉ vì contactEmail có sensitivity cao.

Để thiết kế được granularity phù hợp, cần kiểm kê **phạm vi quyền và khả năng xóa thực tế**: với một file PDF hỗn hợp không hỗ trợ xóa từng phần, có thể cần biến đổi và lưu bản đã redaction có kiểm soát thay vì xóa một trường trực tiếp.

## 10. Thực thi expiry, deletion và evidence

Việc có trường expireAt chưa bảo đảm dữ liệu sẽ được xóa. Pipeline cần xử lý các trạng thái và lỗi:

~~~mermaid
flowchart LR
    A["Scheduler nhận asset đến hạn"] --> B["Đối chiếu policy, purpose, version và hold"]
    B --> C{"Quyết định xử lý"}
    C -->|Chưa đủ dữ kiện| R["Đưa vào review"]
    C -->|Hold hợp lệ| H["Hoãn tác vụ trong phạm vi hold"]
    C -->|Được xóa/biến đổi| D["Thực thi trên SoR"]
    D --> E["Lan truyền tới consumer, cache, index, export"]
    E --> F{"Các đích đã xác nhận?"}
    F -->|Chưa| G["Retry, báo lỗi và đối soát"]
    G --> E
    F -->|Rồi| I["Lưu audit tối thiểu và đóng tác vụ"]
~~~

Một số nguyên tắc:

- **Idempotency:** chạy lại một job xóa không được làm hỏng dữ liệu khác hoặc tạo lại bản cũ.
- **Kiểm tra lại tại thời điểm thực thi:** hold/policy có thể đổi từ lúc scheduler chọn tác vụ đến lúc xóa.
- **Tính nhất quán theo phạm vi:** chỉ xóa đúng tài sản, bản ghi và version được duyệt; hạn chế lỗi nhầm tenant/tài khoản.
- **Retry có kiểm soát:** thất bại cần trạng thái và cảnh báo, không được tự coi là đã hoàn tất.
- **Hạn chế quyền:** account thực thi xóa chỉ có quyền đúng phạm vi, không dùng tài khoản toàn quyền khi không cần.
- **Không ghi payload:** audit lưu assetRef, retentionPolicyRef, thời điểm, loại hành động, kết quả, đích, số lượng; không log dữ liệu đã xóa.
- **Đối soát:** có bằng chứng từng nguồn và consumer đã xử lý, hoặc ghi rõ ngoại lệ còn tồn tại.

### Mã giả đánh giá có hold và policy

~~~text
function processRetentionCandidate(assetRef, authenticatedJob):
    assertAuthorizedRetentionWorker(authenticatedJob)

    asset = trustedCatalog.getAsset(assetRef)
    if asset is null:
        recordSafeError(assetRef, "ASSET_NOT_FOUND")
        return

    decision = trustedRetentionPolicy.evaluate(
        assetRef = assetRef,
        sensitivityRef = asset.approvedLabelRef,
        purposes = asset.approvedPurposes,
        recordClass = asset.retentionClass,
        lifecycleEvents = trustedSoR.getEvents(assetRef),
        policyVersion = asset.retentionPolicyRef,
        holdState = trustedHoldRegistry.getActiveHold(assetRef)
    )

    if decision.status == "UNKNOWN" or decision.status == "REVIEW_REQUIRED":
        queueForAuthorizedReview(assetRef, decision.reasonCode)
        return

    if decision.status == "HOLD_ACTIVE" or not decision.isDue:
        recordSafeRetentionState(assetRef, decision.status)
        return

    assert decision.action in approvedDeletionActions
    assertPolicyAndHoldStillValid(assetRef, decision)

    result = trustedSoR.applyRetentionAction(
        assetRef = assetRef,
        action = decision.action,
        expectedAssetRevision = asset.revision
    )

    if result.success:
        propagateActionToApprovedCopies(
            sourceRef = assetRef,
            lineageRef = asset.lineageRef,
            decisionRef = decision.reference
        )

    reconcileOutcomesAndAuditWithoutPayload(assetRef, decision)
~~~

Mã giả không thay thế cơ chế phân quyền, giao dịch phân tán hoặc xử lý hold của tổ chức. Trong môi trường thật cần xem xét concurrency, nhiều bản ghi, callback bất đồng bộ, cache invalidation, retry/DLQ và kiểm tra sao lưu. **Không được chỉ xóa vì một nhãn bị client sửa thành mức thấp hoặc retention period bị thay đổi trái phép.**

## 11. Retention cho log và audit event

Log là nơi dễ phát sinh bản sao dữ liệu ngoài dự kiến. Một log được tạo để gỡ lỗi hoặc điều tra **không nên tự chứa toàn bộ request body, email, địa chỉ, OTP, token hoặc file đính kèm** nếu không cần cho mục đích.

| Loại log | Mục đích minh họa | Nhãn và vòng đời cần xem xét |
| --- | --- | --- |
| **Application event log** | Quan sát hoạt động chức năng | Ghi mã sự kiện/trạng thái thay vì payload; retention theo mục đích vận hành. |
| **Security audit log** | Điều tra và truy vết hành động bảo mật | Bảo vệ tính toàn vẹn, quyền đọc đặc biệt và retention theo nghĩa vụ/mục đích. |
| **HTTP access log** | Theo dõi lỗi và lưu lượng | URL/query có thể chứa định danh hoặc token; cần redaction trước khi ghi. |
| **Debug/trace** | Phân tích sự cố ngắn hạn | Chỉ bật có kiểm soát, giới hạn phạm vi, quyền và thời hạn. |
| **Job/deletion audit** | Chứng minh retention action đã thực thi | Lưu tham chiếu, policy version, kết quả; không tái lưu dữ liệu đã xóa. |

Ví dụ audit an toàn hơn:

~~~json
{
  "event": "retention_action_completed",
  "assetRef": "opaque-asset-ref",
  "retentionPolicyRef": "SUPPORT_RECORD_RETENTION",
  "labelRef": "CONFIDENTIAL",
  "action": "DELETE_TEMPORARY_COPY",
  "outcome": "SUCCESS",
  "processedItems": 1,
  "correlationId": "retention-job-081"
}
~~~

Dù chỉ chứa mã tham chiếu, sự kiện vẫn có thể liên kết tới hồ sơ thật thông qua catalog; cần bảo vệ theo bối cảnh. Không nên xóa audit một cách vô điều kiện ngay cùng dữ liệu nguồn nếu nghĩa vụ kiểm tra cần giữ metadata hợp lệ trong phạm vi khác. Tuy nhiên cũng không dùng lý do audit để giữ mã định danh và nội dung thô vô hạn.

## 12. Cache, queue, file tạm, export và search index

Các đích phụ thường có TTL riêng, nhưng **không có nghĩa TTL đã đúng với mục đích nguồn**. Data map phải mô tả chúng như những bản sao có owner và lifecycle.

| Vị trí | Rủi ro đặc trưng | Biện pháp |
| --- | --- | --- |
| **Cache** | Giữ email/địa chỉ sau khi profile thay đổi hoặc yêu cầu xóa | Giảm field, TTL phù hợp, invalidation theo sự kiện. |
| **Queue/retry/DLQ** | Payload nhạy cảm tồn lâu khi worker lỗi | Chỉ gửi trường cần, giới hạn retry/tuổi, kiểm soát quyền DLQ. |
| **Staging/temporary file** | CSV/OCR text nằm trong thư mục tạm không có owner | Cleanup cả đường thành công/lỗi, sweeper độc lập, cảnh báo orphan. |
| **Search index** | Snippet hoặc toàn văn vẫn tìm được sau khi nguồn xóa | Đồng bộ delete/update, kiểm tra quyền ở kết quả tìm kiếm. |
| **Dashboard/export** | Người dùng tải file ra nơi khác, nhãn/metadata bị mất | Hạn chế export, ghi người nhận, expiry của link và file, theo dõi bản sao. |
| **Derived dataset** | Báo cáo hoặc bảng tổng hợp bị giữ theo thời hạn nguồn không phù hợp | Xét mục đích và khả năng nhận diện của bản dẫn xuất riêng. |
| **External processor** | Bên nhận giữ bản sao sau khi hợp đồng hoặc mục đích kết thúc | Ràng buộc xử lý, yêu cầu trả/xóa, bằng chứng và ngoại lệ phù hợp. |

**Việc xóa SoR không đồng nghĩa đã xóa khỏi toàn bộ consumer.** Hệ thống cần phân biệt bản sao do mình kiểm soát, bản được giao cho nhà cung cấp, snapshot giao dịch đang cần giữ, bản lưu không thể xóa từng mục và bản đã được công bố hợp lệ.

Nếu dữ liệu được phân loại RESTRICTED thì một file staging chứa nguyên payload vẫn phải được bảo vệ phù hợp dù thời gian tồn tại dự kiến chỉ vài phút.

## 13. Backup, archive và restore

Backup nhằm phục hồi sự cố, còn archive có thể nhằm giữ hồ sơ theo mục đích hoặc nghĩa vụ. Chúng có thể dùng cùng công nghệ lưu trữ nhưng có **chính sách và khả năng xử lý xóa khác nhau**.

### Những quyết định cần ghi

1. **Backup có chứa nhóm dữ liệu nào?** Nhãn, nguồn, thời điểm snapshot và khả năng liên kết.
2. **Vòng đời luân chuyển:** theo backup policy nào, ai phê duyệt và khi nào hết hạn?
3. **Khả năng xóa chọn lọc:** công nghệ có cho phép xóa từng bản ghi hay chỉ cả snapshot?
4. **Hold/ngoại lệ:** nếu phải giữ một bản vì nghĩa vụ, phạm vi và ngày rà soát là gì?
5. **Restore:** ai được thực hiện, có cách áp dụng lại yêu cầu sửa/xóa đã hoàn thành không?
6. **Bảo vệ:** quyền đọc, mã hóa, quản lý khóa, bản sao ở địa điểm khác, logging thao tác restore.

Không nên tuyên bố “đã xóa khỏi mọi backup” nếu công nghệ chỉ hỗ trợ vòng đời luân chuyển. Cần mô tả rõ **hạn chế hiện tại**, điều kiện hết hạn snapshot, cách ngăn truy cập và cách bảo đảm dữ liệu đã được xử lý hợp lệ không tự xuất hiện trở lại khi phục hồi.

Khi backup chứa dữ liệu CONFIDENTIAL hoặc RESTRICTED, quy tắc quyền và bảo vệ phải dựa trên **nội dung có thể khôi phục**, không dựa vào một nhãn “backup-internal” chung.

## 14. Retention của dữ liệu kiểm thử và huấn luyện

Một lỗi thường gặp là dùng dữ liệu production thật trong development/test rồi cho rằng nhãn môi trường **TEST** đã làm dữ liệu ít nhạy cảm hơn. Nhãn môi trường và sensitivity là hai trục riêng.

| Loại dữ liệu | Khuyến nghị thiết kế | Điều cần đánh giá |
| --- | --- | --- |
| **Synthetic data** | Ưu tiên khi có thể tái hiện hành vi mà không cần dữ liệu thật | Không vô tình giống dữ liệu cá nhân thật; không nhúng token thật. |
| **Sample đã redaction** | Giảm trường và bản ghi theo tình huống | Còn khả năng nhận diện/liên kết không, bản gốc giữ ở đâu? |
| **Copy production theo ngoại lệ** | Chỉ trong phạm vi được duyệt, quyền hạn chế, TTL và cleanup | Mục đích, người duyệt, môi trường, backup, log và đích bên thứ ba. |
| **Train/evaluation dataset** | Kiểm kê nguồn, phiên bản, purpose, model artifact và retention | Bản sao, checkpoint, notebook, embedding, nhà cung cấp. |
| **Build artifact / test log** | Không nhúng hồ sơ thật hoặc secret vào báo cáo build | Lưu trữ CI, quyền người dùng, cache và các bản công bố. |

**Không mặc định rằng hashing, masking, bút danh hóa hoặc embedding biến dữ liệu thành ẩn danh.** Nhãn và retention của bản dẫn xuất cần dựa trên nội dung còn lại, khả năng tái nhận diện, mục đích sử dụng và quyết định đã được đánh giá.

Khi test kết thúc, cần xử lý cả dataset, file tạm, search index, notebook, container volume, test log và backup liên quan nếu nằm trong phạm vi. Không chỉ xóa một folder được nhóm phát triển nhìn thấy.

## 15. Legal hold và ngoại lệ có thời hạn

**Hold** là cơ chế được phê duyệt để tạm ngừng hoặc điều chỉnh một số hành động xóa đối với **phạm vi dữ liệu xác định** khi có lý do hợp lệ như điều tra, tranh chấp hoặc nghĩa vụ bảo toàn. Hold không tự động cho phép giữ toàn bộ dữ liệu của tổ chức vô hạn.

Một hồ sơ hold cần:

- **holdId** và lý do/căn cứ được xem xét.
- **Phạm vi:** asset, loại hồ sơ, người/đơn/ticket hoặc khoảng thời gian áp dụng.
- **Người yêu cầu, người phê duyệt và người chịu trách nhiệm rà soát.**
- **Thời điểm hiệu lực, điều kiện kết thúc và lịch rà soát.**
- **Kiểm soát bổ sung:** quyền truy cập, giới hạn xử lý, chia sẻ và bảo vệ dữ liệu giữ lại.
- **Kết quả sau khi dỡ hold:** đánh giá lại retention theo chính sách hiện hành, không mặc định xóa tức thì hoặc giữ mãi.

### Luồng xử lý hold

~~~text
Retention candidate is due
       |
       v
Check authorized active hold in trusted registry
       |
       +-- Hold covers this asset and action --> Defer scoped action
       |                                   Log reasonRef and review date
       |
       +-- No applicable hold --> Recheck retention policy and permissions
                                         |
                                         v
                                  Apply approved action
~~~

Khi một hold được gỡ, hệ thống phải **đánh giá lại từ đầu**: còn mục đích nào, còn nghĩa vụ nào, chính sách và bản sao nào đang áp dụng? Không dùng ngày tạo hold làm điểm bắt đầu tính hạn mới nếu không có quy tắc đã được phê duyệt.

## 16. Policy versioning, label change và migration

Nhãn, retention policy, schema và quyết định gán nhãn có thể thay đổi ở các thời điểm khác nhau.

| Thành phần | Ví dụ version | Khi đổi cần kiểm tra |
| --- | --- | --- |
| **Label vocabulary** | DATA_LABELS@2.0 | Mã nào hợp lệ, có alias hoặc mức mới không? |
| **Assignment revision** | support-file revision 5 | Nội dung/sensitivity/category của tài sản có thay đổi? |
| **Retention policy** | DATA_RETENTION@3.1 | Trigger, điều kiện giữ/xóa hoặc cách xử lý bản sao có đổi? |
| **Handling policy** | DATA_HANDLING@4.0 | Quyền, masking, export, chia sẻ và kiểm soát xóa có đổi? |
| **Schema / record class** | SUPPORT_RECORD@2 | Có trường mới với mục đích/vòng đời khác không? |
| **Enforcement deployment** | retention-worker@6 | Service thực sự dùng policy nào ở production? |

**Đổi nhãn không tự đổi thời hạn.** Ví dụ khi một file ticket được nâng từ INTERNAL lên CONFIDENTIAL vì phát hiện email, mức bảo vệ và các bản sao phải được rà soát; retention vẫn cần dựa vào record class, mục đích và nghĩa vụ hiện hành. Nếu chính những yếu tố này thay đổi, cần sửa retention policy thông qua quy trình riêng.

### Triển khai an toàn khi thay policy

1. Xác định các policy và asset bị ảnh hưởng; có bản sao tại đâu.
2. Kiểm tra nghĩa vụ, mục đích, trigger, phiên bản nhãn và khả năng xóa thực tế.
3. Phê duyệt thay đổi cùng người chịu trách nhiệm và bằng chứng.
4. Kiểm thử ở môi trường có dữ liệu giả để xác minh **không xóa nhầm** và **không giữ thừa**.
5. Triển khai có phân đoạn/canary; kiểm tra job đang chạy và trạng thái HOLD.
6. Đối soát policy version được dùng bởi scheduler, SoR, object storage và consumer.
7. Ghi migration, kết quả xử lý, ngoại lệ và phương án khôi phục an toàn.

**Rollback không được tự phục hồi dữ liệu đã xóa hoặc nới quyền đã được siết hợp lệ.** Nếu bản policy cũ có thời hạn khác, rollback cần kiểm tra dữ liệu và các nghĩa vụ hiện tại thay vì chỉ thay file cấu hình.

## 17. Kiểm thử và giám sát retention policy theo label

Một chính sách chỉ đáng tin khi có kiểm chứng từ đầu vào đến các bản sao sau xử lý.

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Asset có sensitivity=RESTRICTED nhưng record class khác nhau | Thời hạn lấy theo class/purpose/obligation; mức bảo vệ cao được giữ phù hợp. |
| Một file PUBLIC hết mục đích | Không mặc định giữ vô hạn vì nhãn PUBLIC. |
| Asset thiếu purpose hoặc retention trigger | Không tự tạo expiry tùy tiện; chuyển review có owner. |
| Nhãn không nhận diện được | Không coi là PUBLIC và không mở chia sẻ. |
| Token mới hết hạn và hồ sơ audit có nghĩa vụ riêng | Xử lý bí mật và audit theo hai policy khác nhau. |
| Ticket mở lại sau khi đóng | Tính lại thời điểm theo trigger được định nghĩa, không chỉ theo updatedAt. |
| Legal hold đang có hiệu lực trên một phạm vi | Không xóa đối tượng thuộc hold; đối tượng ngoài phạm vi vẫn xử lý đúng. |
| Hold được gỡ | Đánh giá lại policy/expiry và tiếp tục đúng quy trình. |
| Job xóa chạy lại sau lỗi mạng | Idempotent, không xóa nhầm đối tượng khác. |
| SoR xóa nhưng search index hoặc cache vẫn có dữ liệu | Có phát hiện mismatch, retry/đối soát và báo trạng thái chưa hoàn tất. |
| Queue và DLQ quá retention | Có cleanup và giám sát, không giữ payload nhạy cảm vô hạn. |
| File export không có label metadata | Không tự coi PUBLIC; có kiểm soát và gắn policy tại đích. |
| Restore backup cũ | Không tự phục hồi trái phép dữ liệu đã xóa/ẩn và quyền đã thu hồi. |
| Test kết thúc | Dataset, log, cache và các bản sao trong phạm vi được xử lý. |
| Policy thay version khi scheduler đang chạy | Worker kiểm tra lại policy/hold và giới hạn hành động. |

### Chỉ số theo dõi

- Tỷ lệ asset có owner, label, retention class, purpose, trigger và policyRef hợp lệ.
- Số asset **PENDING_REVIEW** do thiếu retention rule hoặc có xung đột.
- Số bản ghi quá hạn theo nguồn và độ trễ thực thi xử lý.
- Số job xóa thất bại, số lần retry và dữ liệu bản sao chưa đối soát.
- Số file staging, cache, DLQ, export hoặc test dataset còn tồn tại vượt phạm vi phê duyệt.
- Số hold đang mở, quá ngày review hoặc không rõ chủ sở hữu.
- Tỷ lệ consumer, object storage và backup policy dùng version đã duyệt.
- Số trường hợp restore tái tạo dữ liệu không còn nên sử dụng.

Metric cũng phải được tối thiểu hóa: dùng tham chiếu, trạng thái và số lượng; không tạo thêm bản sao PII hoặc token trong dashboard kiểm toán retention.

## 18. Bài tập thực hành: thiết kế retention theo nhãn cho hệ thống hỗ trợ

Một nền tảng thương mại điện tử có các tài sản:

~~~text
customer-profile:
  contactEmail, mobilePhone, preferredChannel
  sensitivity = CONFIDENTIAL

support-tickets:
  ticketId, customerMessage, issueType, createdAt, closedAt
  sensitivity = CONFIDENTIAL

support-attachments:
  PDF/ảnh có thể chứa giấy tờ, thông tin liên hệ
  sensitivity = CONFIDENTIAL hoặc RESTRICTED theo nội dung

delivery-report-staging:
  CSV tổng hợp theo tuần, đôi khi còn email do export sai
  sensitivity = PENDING_REVIEW

application-debug-log:
  trạng thái và correlationId, đôi khi có request body
  sensitivity = cần đánh giá theo nội dung thực

security-audit:
  actorRef, eventRef, action, timestamp
  sensitivity = CONFIDENTIAL theo ví dụ

backup-and-test:
  snapshot và bản sao phục vụ khôi phục/kiểm thử
  sensitivity = phụ thuộc dữ liệu được sao chép
~~~

Đội sản phẩm đề xuất: “Cứ giữ tất cả dữ liệu RESTRICTED 7 năm cho an toàn, CONFIDENTIAL 1 năm, INTERNAL 90 ngày và PUBLIC vô hạn”. Đây là **cách suy luận không đủ căn cứ**: thời hạn phụ thuộc mục đích, loại hồ sơ và nghĩa vụ, không thể tính chỉ từ sensitivity.

### Nhiệm vụ

1. Chỉ ra vì sao bảng thời hạn gắn cứng theo bốn nhãn có thể vừa giữ thừa vừa xóa sai.
2. Đề xuất **retention class, purpose, trigger và policy owner** cho từng tài sản.
3. Chọn những dữ liệu cần tối thiểu hóa trước khi áp dụng retention.
4. Thiết kế luồng xử lý khi ticket đã đóng, có yêu cầu xóa hợp lệ nhưng đang tồn tại hold cho một tập bản ghi.
5. Nêu cách xử lý bản sao trong cache, index, queue, export, log, backup và test.
6. Đề xuất kiểm thử, metric và bằng chứng để chứng minh retention job hoạt động.

### Gợi ý lời giải

**Câu 1 – Nhãn không phải đồng hồ.** Một token RESTRICTED có thể cần hết hạn nhanh, còn một hồ sơ bảo vệ cao có thể có nghĩa vụ lưu giữ riêng. Một file PUBLIC hết mục đích cũng không mặc nhiên tồn tại mãi. Không chọn thời hạn từ độ nhạy cảm mà thiếu mục đích và nghĩa vụ.

**Câu 2 – Ma trận chính sách.** customer-profile cần policy cho vòng đời kênh liên hệ; ticket cần trigger từ trạng thái đóng; attachment cần xét loại nội dung và nghĩa vụ riêng; staging cần expiry ngắn theo mục đích tạm; audit cần rule riêng theo mục đích truy vết; backup/test cần quản lý bản sao và vòng đời riêng. Thời hạn cụ thể chỉ được nhập khi có chính sách/nguồn xác định được phê duyệt.

**Câu 3 – Tối thiểu hóa trước.** Nếu báo cáo chỉ cần số ticket theo tuần, không đưa email hay customerMessage vào staging. Log chỉ giữ metadata cần để gỡ lỗi; không ghi request body chứa dữ liệu cá nhân hoặc token. Với test, ưu tiên dữ liệu giả.

**Câu 4 – Hold có phạm vi.** Xác minh yêu cầu xóa và nghĩa vụ áp dụng, kiểm tra hold đã được phê duyệt cho những ticket nào. Chỉ hoãn hành động bị hold, bảo vệ dữ liệu trong thời gian giữ; xử lý phần không chịu hold theo policy. Khi dỡ hold, đánh giá lại retention và các bản sao, không mặc định xóa hoặc giữ vô hạn.

**Câu 5 – Vòng đời bản sao.** Data map phải liệt kê cache, search index, retry/DLQ, report CSV, debug log, kho đối tác, backup và test. Mỗi bản có owner, quyền, policy version, expiry/invalidation và kết quả đối soát; backup theo vòng đời riêng, restore có kiểm soát.

**Câu 6 – Kiểm chứng.** Thử asset chưa đủ metadata, nhiều mục đích, hold, mở lại ticket, xóa idempotent, lỗi consumer, thay đổi policy trong lúc job chạy, dữ liệu phục hồi từ backup. Audit dùng assetRef và outcome; metric phản ánh phần chưa hoàn tất, không tuyên bố xóa toàn bộ khi còn đích không xác minh.

## 19. Những sai lầm thường gặp

| Sai lầm | Vì sao không đúng | Cách cải thiện |
| --- | --- | --- |
| RESTRICTED luôn giữ lâu nhất | Nhãn phản ánh rủi ro tiết lộ, không mặc định thời gian | Dựa vào purpose, record class và nghĩa vụ. |
| PUBLIC giữ vô hạn | Công khai không đồng nghĩa nhu cầu lưu vô hạn | Áp dụng vòng đời theo mục đích. |
| Nhãn CONFIDENTIAL là đủ để quyết định xóa | Thiếu trigger, chủ sở hữu và căn cứ | Kết hợp metadata nhiều trục. |
| Chỉ gắn TTL vào database chính | Log/cache/export/index/backup còn dữ liệu | Kiểm kê, data map và xử lý bản sao. |
| Legal hold áp dụng cho toàn bộ hệ thống | Dễ giữ thừa thông tin không liên quan | Hold có phạm vi, quyết định, ngày review. |
| Job trả success nghĩa là đã xóa hết | Có thể còn consumer lỗi hoặc backup chưa hết hạn | Audit từng đích, đối soát và báo ngoại lệ. |
| Dùng updatedAt để tính hạn của mọi bản ghi | Giá trị này có thể đổi do sync không liên quan | Xác định trigger nghiệp vụ từ SoR. |
| Mã hóa xong có thể giữ lâu tùy ý | Mã hóa không làm mất yêu cầu tối thiểu hóa | Giới hạn thời gian và mục đích độc lập. |
| Masking luôn làm dữ liệu ẩn danh | Có thể còn liên kết và bảng ánh xạ | Đánh giá bản dẫn xuất và người nhận. |
| Test/log được coi ít nhạy cảm mặc định | Có thể chứa dữ liệu production hoặc token | Phân loại theo nội dung, TTL và cleanup. |
| Rollback policy bằng cách khôi phục snapshot | Có thể mở lại dữ liệu/quyền đã thu hồi | Đối chiếu chính sách và yêu cầu hiện hành sau restore. |
| Lưu nguyên payload trong deletion audit | Tái tạo một bản sao dữ liệu đã xử lý | Log metadata tối thiểu và quyền phù hợp. |

## 20. Checklist tự đánh giá

- Tôi có phân biệt **sensitivity label, data category, processing purpose, record class và retention policy**?
- Tôi hiểu vì sao **label không tự xác định số ngày lưu giữ**?
- Chính sách có ghi **trigger, owner, căn cứ/nghĩa vụ và cách tính hạn** phù hợp?
- Có quy tắc xử lý khi dữ liệu phục vụ **nhiều mục đích** hoặc có nghĩa vụ/hold xung đột?
- Việc gắn nhãn mức cao có làm **chặt quyền và kiểm soát bản sao**, không tự kéo dài thời hạn?
- Có chính sách riêng cho **source, staging, cache, queue, DLQ, index, export, log, backup và test**?
- Có **hold theo phạm vi**, phê duyệt, ngày review và xử lý khi dỡ hold?
- Policy engine có dùng **metadata từ nguồn tin cậy**, không tin client tự thay expireAt hay label?
- Job xóa có **idempotency, kiểm tra policy tại thời điểm thực thi, retry, reconciliation và audit tối thiểu**?
- Khi file thay label hoặc tạo bản dẫn xuất, có **đánh giá lại purpose và retention** thay vì tự kế thừa thời hạn?
- Khi restore backup, có cơ chế tránh **phục hồi trái phép dữ liệu đã được xử lý hợp lệ**?
- Có quản lý **vocabulary, retention policy, assignment và enforcement version** riêng?
- Metric có phản ánh **quá hạn, thất bại, bản sao chưa xử lý và hold chưa được rà soát**, không chỉ số job thành công?
- Có thể giải thích **ai duyệt chính sách, vì sao giữ/xóa và bằng chứng từng đích đã xử lý**?

**Kết quả học tập mong đợi:** người học thiết kế được retention policy có sử dụng nhãn phân loại như một trục kiểm soát, nhưng xác định thời hạn bằng mục đích, loại hồ sơ, nghĩa vụ và trigger cụ thể; xây dựng metadata và policy version phù hợp; thực thi xóa/giảm dữ liệu có hold, phân quyền, audit và đối soát; đồng thời quản trị log, bản sao, backup, dữ liệu kiểm thử và mọi đích liên quan trong vòng đời bảo vệ dữ liệu.
