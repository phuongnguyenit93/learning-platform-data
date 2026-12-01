# Label version – Quản lý phiên bản nhãn dữ liệu

**Label version (phiên bản nhãn dữ liệu)** là thông tin cho biết **định nghĩa nhãn, quy tắc xử lý, kết quả gán nhãn hoặc hợp đồng truyền nhãn** đang thuộc phiên bản nào và có hiệu lực trong phạm vi nào. Việc quản lý phiên bản cho phép một tổ chức giải thích tại sao một tài sản được xếp mức nhạy cảm nhất định ở thời điểm trước đây, xác định hệ thống nào đã hiểu quy tắc mới, và tránh để bản sao hoặc dịch vụ cũ áp dụng nhầm chính sách.

Ví dụ, bộ từ vựng nhãn ban đầu có PUBLIC, INTERNAL và CONFIDENTIAL. Sau đó tổ chức bổ sung RESTRICTED cho khóa bí mật và một số hồ sơ có rủi ro cao. Nếu dịch vụ xuất CSV vẫn chạy bộ quy tắc cũ, nó có thể không hiểu RESTRICTED và đưa dữ liệu vào đường chia sẻ thông thường. Một hệ thống chỉ lưu chuỗi nhãn, không lưu phiên bản và không có chính sách xử lý giá trị chưa biết, sẽ khó ngăn tình huống này.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, quản lý Label version giúp duy trì kết quả **kiểm kê, phân loại mức nhạy cảm, xác định mục đích sử dụng và giới hạn chia sẻ** qua nhiều lần thay đổi hệ thống. Điều đó ảnh hưởng trực tiếp đến masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, file xuất, bản sao lưu, dữ liệu kiểm thử trong toàn bộ vòng đời.

> **Ý chính:** phiên bản nhãn không chỉ phục vụ hiển thị hoặc tài liệu. Nó cần được gắn với quyết định bảo vệ có thể kiểm chứng, có chủ sở hữu, trạng thái hiệu lực, phạm vi áp dụng và cơ chế tương thích an toàn.

## 1. Vì sao phiên bản nhãn quan trọng?

Trong thực tế, một tài sản có thể được ghi vào database, phát ra event, sao chép sang cache, chuyển tới kho tìm kiếm, export thành file và tiếp tục được lưu trong backup. Mỗi hệ thống có thể được triển khai vào thời điểm khác nhau, hiểu bộ nhãn khác nhau hoặc lưu một quyết định phân loại cũ.

Nếu không theo dõi version, rất khó trả lời các câu hỏi:

- Tại thời điểm file được xuất, nhãn CONFIDENTIAL có **định nghĩa và yêu cầu bảo vệ** nào?
- Dataset có được đánh giá lại khi một trường nhạy cảm được thêm vào không?
- Consumer đọc event đã biết mã nhãn RESTRICTED hay chỉ hiểu ba mức cũ?
- Một quyết định hạ mức bảo vệ đã được ai duyệt, dựa trên bằng chứng gì?
- Sau sự cố, phải kiểm tra các bản sao được tạo bằng phiên bản chính sách nào?
- Khi rollback ứng dụng, liệu phiên bản cũ có tự nới quyền đối với dữ liệu vừa được xếp mức cao hơn?
- Khi khôi phục backup, nhãn trong snapshot có còn phù hợp với định nghĩa và policy hiện hành?

Quản lý phiên bản cung cấp **khả năng truy vết lịch sử**, **cơ chế triển khai an toàn** và **đầu vào cho rà soát lại**. Nó không tự thay thế phân quyền, encryption, masking hay quy trình xóa.

## 2. Phân biệt các loại phiên bản thường bị gộp chung

Một trường tên "labelVersion" duy nhất thường không đủ để giải thích toàn bộ trạng thái.

| Loại version | Điều gì thay đổi? | Ví dụ | Câu hỏi khi kiểm tra |
| --- | --- | --- | --- |
| **Vocabulary version** | Tập mã chuẩn, tên, định nghĩa, alias, thứ tự mức | DATA_LABELS@2.0 | RESTRICTED có tồn tại và có nghĩa gì? |
| **Handling policy version** | Biện pháp áp dụng theo nhãn: đọc, export, chia sẻ, masking | DATA_HANDLING@4.1 | Với CONFIDENTIAL, ai được phép xuất dữ liệu? |
| **Label assignment revision** | Quyết định gắn nhãn cho **một tài sản/trường/bản sao** | support-ticket-label revision 7 | Tài sản này đang mang mức nào, do ai duyệt? |
| **Asset/schema version** | Nội dung hoặc cấu trúc nguồn, danh sách trường có thể thay đổi | support-ticket schema v3 | Trường mới có làm thay đổi nhãn cần gán không? |
| **Metadata contract version** | Cách truyền và xác minh nhãn qua API/event/file | label-envelope v2 | Consumer có hiểu các trường metadata mới không? |
| **Detector/rule version** | Bộ quy tắc phát hiện tự động tạo đề xuất nhãn | pii-scanner-rules 2026-11 | Nhãn do máy đề xuất dựa trên quy tắc nào? |
| **Decision/evidence revision** | Hồ sơ phê duyệt, đánh giá rủi ro hoặc ngoại lệ | decision DEC-104 revision 2 | Tại sao quyết định cũ được thay thế? |

**Ví dụ:** việc đổi cách hiển thị CONFIDENTIAL từ “Mật” sang “Bảo mật” có thể là thay đổi ở vocabulary display metadata. Nó **không nhất thiết** làm thay đổi quyết định gán nhãn của từng tài sản. Ngược lại, sau khi phát hiện token production trong một file, chính tài sản đó phải được đánh giá lại và phát sinh **assignment revision** mới, dù vocabulary không thay đổi.

### Bốn điều cần lưu riêng

1. **Nhãn là gì?** Canonical ID và phiên bản bộ từ vựng giải thích định nghĩa.
2. **Nhãn đòi hỏi kiểm soát gì?** Phiên bản policy cho biết yêu cầu handling.
3. **Ai và khi nào đã gán nhãn này?** Revision của quyết định áp dụng cho tài sản.
4. **Ứng dụng gửi/nhận nhãn như thế nào?** Phiên bản hợp đồng metadata và các giá trị được hỗ trợ.

Việc tách bạch này làm rõ khi nào chỉ cần cập nhật hiển thị, khi nào phải phát hành policy mới, khi nào cần phân loại lại tài sản và khi nào cần nâng cấp consumer.

## 3. Mã nhãn ổn định, còn định nghĩa phải có phiên bản

Một **canonical label ID** là mã dùng để tích hợp giữa các hệ thống, ví dụ INTERNAL, CONFIDENTIAL hoặc RESTRICTED. Người dùng có thể thấy tên tiếng Việt hoặc tiếng Anh, nhưng code và policy nên dựa vào mã chuẩn được quản trị.

### Không tái sử dụng mã cũ cho một nghĩa khác

Giả sử ở phiên bản đầu, INTERNAL có nghĩa “nội bộ trong tổ chức, chỉ vai trò liên quan được xem”. Nếu phiên bản tiếp theo đổi ngầm thành “mọi nhân viên đều có thể xem” mà vẫn giữ định nghĩa cũ trong các hệ thống khác, quyết định chia sẻ sẽ không nhất quán. Thay đổi ý nghĩa hoặc ranh giới bảo vệ phải được **đánh giá, version và triển khai có kiểm soát**; không chỉ sửa một dòng mô tả.

Ví dụ những thay đổi:

| Thay đổi | Ảnh hưởng thường gặp | Điều cần làm |
| --- | --- | --- |
| Sửa lỗi chính tả ở tên hiển thị | Chỉ giao diện, không thay định nghĩa | Ghi revision và kiểm tra UI; không đổi quyền. |
| Thêm bản dịch tiếng Việt | Metadata hiển thị | Giữ canonical ID; kiểm tra mapping giao diện. |
| Thêm nhãn RESTRICTED | Các consumer cũ có thể không nhận mã | Nâng compatibility, cập nhật policy và xử lý unknown. |
| Đổi tiêu chí từ CONFIDENTIAL sang RESTRICTED cho một loại hồ sơ | Có thể thay đổi tập tài sản phải phân loại và kiểm soát | Đánh giá tác động, migration và xét lại assignment. |
| Gộp PRIVATE cũ vào CONFIDENTIAL | Có thể có nghĩa không tương đương | Lập mapping có bằng chứng, phân biệt trường hợp không chắc. |
| Ngừng sử dụng INTERNAL_ONLY | Các bản ghi cũ vẫn chứa mã | Đặt trạng thái DEPRECATED, có giai đoạn chuyển đổi. |
| Sửa policy cho phép export | Tác động trực tiếp tới quyền và người nhận | Version handling policy, test quyền và phê duyệt riêng. |

Không nên tự suy luận rằng PRIVATE, PROTECTED và CONFIDENTIAL là từ đồng nghĩa. **Alias phải có quyết định ánh xạ** từ nguồn đã xác minh; trường hợp ý nghĩa cũ không rõ cần PENDING_REVIEW.

## 4. Thiết kế mã và chiến lược version

Một tổ chức có thể dùng số tăng tuần tự, ngày phát hành hoặc **Semantic Versioning** cho các artifact cấu hình. Không có yêu cầu rằng mọi label vocabulary bắt buộc dùng SemVer; điều quan trọng là **định nghĩa rõ quy tắc tăng phiên bản và tương thích**.

### Ví dụ quy ước MAJOR.MINOR.PATCH

| Loại thay đổi | Ví dụ | Hướng xử lý tham khảo |
| --- | --- | --- |
| **PATCH** | Sửa mô tả không làm đổi nghĩa hoặc ranh giới áp dụng | Cập nhật tài liệu và kiểm tra diễn giải không đổi. |
| **MINOR** | Bổ sung category mới mà consumer hỗ trợ cơ chế unknown an toàn | Thử tương thích và cập nhật các dịch vụ liên quan. |
| **MAJOR** | Đổi nghĩa nhãn, bỏ mã hoặc đổi mô hình đánh giá | Migration có phê duyệt, nâng cấp producer/consumer, rà soát nhãn cũ. |

Đây là **quy ước gợi ý**, không phải bảo đảm kỹ thuật. Việc “thêm một nhãn” có thể gây thay đổi phá vỡ tương thích đối với một consumer dùng enum đóng. Vì thế **nhãn MINOR không tự chứng minh rollout an toàn**: quyết định dựa trên hành vi thật của hệ thống đích.

### Mỗi phiên bản cần có metadata

Một bản phát hành vocabulary nên có:

- **vocabularyId** ổn định, version riêng và định danh bất biến của artifact nếu hệ thống hỗ trợ.
- **status:** DRAFT, ACTIVE, DEPRECATED hoặc RETIRED theo quy tắc tổ chức.
- **effectiveFrom** và các điều kiện hiệu lực; tránh nhầm ngày phê duyệt với ngày đã triển khai.
- **owner, approver, changeReason**, tham chiếu tới hồ sơ quyết định.
- **changelog** nêu rõ mã được thêm, đổi nghĩa, ngừng dùng hoặc thay alias.
- **compatibility rules** cho producer, consumer và policy engine.
- **migration/rollback reference** nếu thay đổi có tác động đến dữ liệu hoặc quyền.

Một phiên bản đã được dùng để ra quyết định cần **được bảo toàn để truy vết**. Không chỉnh sửa âm thầm artifact cũ rồi vẫn giữ cùng version; nếu cần sửa, ban hành revision mới hoặc bản đính chính có lịch sử.

## 5. Từ vựng nhãn và chính sách xử lý phải có vòng đời riêng

**Vocabulary** trả lời “CONFIDENTIAL có nghĩa gì?”. **Handling policy** trả lời “người có quyền nào được phép đọc, export, gửi sang nhà cung cấp, lưu log hoặc tạo bản sao?”. Mối quan hệ giữa hai phần cần được xác định và kiểm tra.

Giả sử vocabulary vẫn ở phiên bản DATA_LABELS@2.0, nhưng doanh nghiệp siết quyền export đối với CONFIDENTIAL do phát hiện rủi ro chia sẻ. Khi đó:

- Canonical ID có thể **không đổi**.
- Assignment của nhiều dataset có thể **không cần đổi nhãn**.
- **Handling policy phải đổi version** và cập nhật tại mọi điểm enforcement liên quan.
- Test phải xác minh các API, công cụ export và tài khoản service thực thi quy tắc mới.

Nếu hệ thống chỉ kiểm tra vocabularyVersion và cho rằng chính sách không đổi, nó có thể bỏ sót yêu cầu bảo vệ mới.

### Ma trận quan hệ phiên bản

| Vocabulary | Handling policy | Tài sản | Kết luận |
| --- | --- | --- | --- |
| LABELS@1.0 | HANDLING@1.0 | Ticket đã gán CONFIDENTIAL | Hành vi theo quy tắc đang được áp dụng ở giai đoạn đầu. |
| LABELS@1.0 | HANDLING@1.1 | Cùng ticket, cùng nhãn | Quyền export thay đổi mà assignment không đổi. |
| LABELS@2.0 | HANDLING@2.0 | Ticket có trường identityDocument mới | Cần đánh giá mức nhạy cảm mới và cập nhật nhãn khi thích hợp. |
| LABELS@2.0 | HANDLING@2.0 | Bản sao dùng metadata LABELS@1.0 | Cần mapping được duyệt hoặc từ chối chia sẻ rủi ro cao, không tự suy ra tương đương. |

Không nhất thiết ghi phiên bản riêng trên mỗi bản ghi dữ liệu nghiệp vụ nếu hệ thống dùng **catalog và policy registry đáng tin cậy**. Tuy nhiên, phải truy ngược được phiên bản nào đã được dùng cho quyết định và bản sao, đặc biệt với export, audit và dữ liệu lưu lâu.

## 6. Version của lần gán nhãn: lịch sử quyết định trên tài sản

**Assignment revision** là lịch sử nhãn được gán cho một tài sản, không phải lịch sử các nhãn có trong bộ từ vựng. Nó trả lời:

- Tài sản nào, phiên bản nội dung hoặc schema nào được đánh giá?
- Mức nhạy cảm và các category được quyết định là gì?
- Mục đích sử dụng, phạm vi truy cập và người nhận nào đã được xét?
- Ai đề xuất, ai duyệt, dựa trên nguồn bằng chứng nào?
- Quyết định bắt đầu có hiệu lực khi nào, đã bị thay thế chưa?
- Quy trình thực thi nào đã áp dụng nhãn lên các kho và bản sao?

### Ví dụ lịch sử cho một asset

| Assignment revision | Tình huống | Nhãn và lý do | Hành động |
| --- | --- | --- | --- |
| **r1** | Dataset chỉ có loại ticket và thời gian | INTERNAL, không chứa dữ liệu định danh trực tiếp theo đánh giá hiện có | Phê duyệt cho báo cáo vận hành. |
| **r2** | Thêm contactEmail vào dataset | CONFIDENTIAL, có dữ liệu liên hệ cá nhân | Siết quyền đọc/export, xem lại người nhận. |
| **r3** | Phát hiện nội dung ticket có token đang hiệu lực | Cần bảo vệ mức RESTRICTED tại nơi chứa token; xử lý sự cố | Chặn nguồn phát sinh, kiểm tra bản sao, đánh giá thu hồi bí mật. |
| **r4** | Tạo bản tổng hợp không còn nội dung ticket | Mức được đánh giá riêng, không tự động hạ nhãn | Review khả năng liên kết và phê duyệt bản dẫn xuất. |

Trong ví dụ, **DATA_LABELS@2.0** có thể vẫn không đổi xuyên suốt r1–r4. Thay đổi xảy ra ở **nội dung và quyết định gắn nhãn của tài sản**.

Đối với thay đổi làm giảm mức bảo vệ, cần quy trình **downgrade review**: chứng minh nội dung hoặc bối cảnh đã thay đổi đến mức phù hợp, xem còn bản gốc hoặc bảng ánh xạ không, khả năng tái nhận diện thế nào và ai có thẩm quyền phê duyệt. Không dùng “đã mã hóa” hoặc “đã chuyển sang test” làm lý do hạ nhãn.

## 7. Thời gian hiệu lực và truy vết lịch sử

Một thay đổi có thể có nhiều mốc thời gian:

| Trường thời gian | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **decidedAt** | Thời điểm người có thẩm quyền ra quyết định | 09:00 |
| **effectiveFrom** | Thời điểm quyết định được phép áp dụng | 10:00 |
| **deployedAt** | Thời điểm phần mềm hoặc policy được triển khai ở một môi trường | 10:15 |
| **observedAt** | Thời điểm hệ thống giám sát thực sự thấy version mới | 10:20 |
| **supersededAt** | Thời điểm assignment/policy bị thay bởi bản mới | Ngày tiếp theo |
| **recordedAt** | Thời điểm hệ thống ghi metadata vào catalog | 09:03 |

Các mốc có thể khác nhau. Ví dụ decision đã được duyệt lúc 09:00 nhưng consumer cũ chưa cập nhật vào 10:00. Không được dùng một trường updatedAt để mặc nhiên kết luận chính sách đã triển khai đúng ở mọi nơi.

Trong audit, cần phân biệt **quyết định có hiệu lực** với **version thực tế đã được enforcement point sử dụng**. Đây là đầu vào quan trọng khi điều tra một file xuất trái phép hoặc một sự cố do policy rollout không đầy đủ.

### Không chỉnh sửa lịch sử một cách âm thầm

Nếu phát hiện assignment cũ sai, ghi một quyết định sửa có lý do và liên kết tới bản trước. Có thể giữ snapshot metadata hoặc tham chiếu bất biến để giải thích kết luận lịch sử. Điều này không có nghĩa phải lưu toàn bộ dữ liệu cá nhân thô vô thời hạn: audit của quyết định cũng phải được tối thiểu hóa và có retention phù hợp.

## 8. Metadata tham khảo cho label version

Mẫu dưới mô tả **vocabulary**, **handling policy**, **asset assignment** và **enforcement state**. Đây là metadata thiết kế, không phải cú pháp sẵn dùng của một sản phẩm.

~~~yaml
labelGovernance:
  vocabulary:
    id: DATA_LABELS
    version: "2.0.0"
    status: ACTIVE
    effectiveFrom: "2026-11-30T08:00:00Z"
    ownerRole: data_governance
    values:
      - PUBLIC
      - INTERNAL
      - CONFIDENTIAL
      - RESTRICTED
    migrationRef: LABELS_V2_MIGRATION

  handlingPolicy:
    id: DATA_HANDLING
    version: "4.1.0"
    vocabularyRef: "DATA_LABELS@2.0.0"
    status: ACTIVE
    policyDecisionRef: DEC-HANDLING-042

assetLabel:
  assetRef: support-attachments
  sourceSystem: support-service
  assetSchemaRef: "support-attachment-schema@3"
  sensitivity: CONFIDENTIAL
  categories: [DOCUMENT_ATTACHMENT, FREE_TEXT]
  vocabularyRef: "DATA_LABELS@2.0.0"
  assignmentRevision: 7
  reviewStatus: APPROVED
  reasonRef: CLASSIFICATION_ASSESSMENT_051
  assignedByRole: data_owner
  approvedAt: "2026-11-30T08:30:00Z"
  effectiveFrom: "2026-11-30T09:00:00Z"
  supersedesRevision: 6
  handlingPolicyRef: "DATA_HANDLING@4.1.0"
  purposeRefs: [SUPPORT_RESOLUTION]
  retentionPolicyRef: SUPPORT_ATTACHMENT_RETENTION
  reviewTriggers:
    - new_sensitive_field
    - new_processing_purpose
    - new_external_recipient
    - detector_finding_changed

enforcementObservation:
  serviceRef: support-export-service
  metadataContractRef: "LABEL_ENVELOPE@2"
  observedVocabularyRef: "DATA_LABELS@2.0.0"
  observedHandlingPolicyRef: "DATA_HANDLING@4.1.0"
  observationStatus: VERIFIED
  observedAt: "2026-11-30T09:05:00Z"
~~~

**Lưu ý:** reviewStatus=APPROVED trong ví dụ là giá trị giả định cho mô hình. Ở môi trường thực, người được ủy quyền phải xác nhận nội dung, phạm vi và căn cứ. observationStatus=VERIFIED phải được hỗ trợ bằng bằng chứng kiểm tra, không chỉ do service tự khai báo. Phần asset có tài liệu FREE_TEXT cần được xem xét lại nếu phát hiện dữ liệu nhạy cảm ngoài dự kiến.

Metadata catalog và policy registry nên tránh lưu **payload tài liệu hoặc bí mật thực** chỉ để chứng minh nhãn. Sử dụng assetRef, decisionRef, schemaRef, mã kiểm tra và thông tin tổng hợp khi đủ cho truy vết.

## 9. Trao đổi nhãn qua API, event, file và hệ thống bên ngoài

Mỗi đường truyền dữ liệu cần có hợp đồng **producer tạo nhãn như thế nào**, **consumer xác minh ra sao** và **ứng xử thế nào khi không tương thích**.

### Ví dụ event metadata có version

~~~json
{
  "eventType": "SupportTicketChanged",
  "eventId": "evt-9c31",
  "metadataContractVersion": 2,
  "classification": {
    "label": "CONFIDENTIAL",
    "vocabularyRef": "DATA_LABELS@2.0.0",
    "assignmentRevision": 7,
    "policyRef": "DATA_HANDLING@4.1.0"
  },
  "purposeRef": "SUPPORT_RESOLUTION",
  "payload": {
    "ticketRef": "T-84",
    "issueType": "DELIVERY_DELAY"
  }
}
~~~

Event chỉ chứa trường cần thiết cho consumer. Không nên đưa toàn bộ hồ sơ khách hàng vào event rồi hy vọng nhãn CONFIDENTIAL đủ ngăn việc dùng sai mục đích.

**Không tin metadata nhãn do client bên ngoài tự khai báo.** Khi nhận dữ liệu, hệ thống phải xác thực nguồn, kiểm tra quyền gửi, xác minh contract và đối chiếu nhãn với policy/nguồn có thẩm quyền. Nếu metadata được dùng để cấp quyền, cần bảo đảm nó không thể bị sửa tùy ý mà không bị phát hiện.

### Với CSV, PDF hoặc file xuất

Không phải định dạng nào cũng có cơ chế gắn nhãn chuẩn mà mọi công cụ đều giữ lại. Khi export:

- Ghi nhãn và phiên bản trong catalog hoặc bản ghi quản lý file đáng tin cậy.
- Đặt quyền xem, tải, chia sẻ và thời hạn theo **nội dung file thực**.
- Xác minh công cụ đích có giữ nhãn hay cần cơ chế mapping khác.
- Không đặt bí mật hoặc thông tin cá nhân trong tên file chỉ để dễ nhận biết.
- Nếu mất metadata, **không tự coi file là PUBLIC** hoặc áp dụng quyền mặc định rộng.

Với bản sao từ bên thứ ba, phải có quy tắc ánh xạ nhãn và trách nhiệm xử lý dữ liệu được ghi nhận. Việc người gửi dùng từ “internal” không có nghĩa nó tương đương nhãn INTERNAL của tổ chức mình.

## 10. Khả năng tương thích giữa các phiên bản

**Backward compatibility:** hệ thống mới đọc và xử lý được dữ liệu/nhãn của phiên bản cũ theo quy tắc an toàn. **Forward compatibility:** hệ thống cũ có thể gặp dữ liệu/nhãn do phiên bản mới tạo, và phải có cách xử lý đã định nghĩa trước.

| Producer | Consumer | Tình huống | Hướng xử lý |
| --- | --- | --- | --- |
| LABELS@1 | LABELS@1 | Cùng bộ mã và policy được hỗ trợ | Vẫn kiểm tra purpose, trường, quyền, policy version. |
| LABELS@1 | LABELS@2 | Consumer mới đọc nhãn cũ | Mapping theo định nghĩa cũ được phê duyệt; truy vết bản gốc. |
| LABELS@2 | LABELS@1 | Producer phát RESTRICTED nhưng consumer cũ không biết | Không tự quy về INTERNAL/CONFIDENTIAL; chặn đường chia sẻ rủi ro cao hoặc dùng gateway có mapping an toàn. |
| LABELS@2 | LABELS@2 | Cùng vocabulary nhưng policy khác version | Kiểm tra chính sách thực thi; không chỉ kiểm tra ID nhãn. |
| Nhãn bên ngoài | Nội bộ | Mã PRIVATE/SENSITIVE không rõ nghĩa | Chờ xác nhận, có biện pháp bảo vệ thận trọng. |

**Fail-safe khi unknown:** khi gặp nhãn hoặc version không nhận diện được, hệ thống không được mặc định cấp quyền rộng hơn. Tùy luồng, có thể từ chối, đưa vào quarantine hoặc cho phép lưu tối thiểu nhưng chặn đọc/export cho đến khi được review. Chính sách cụ thể cần xét yêu cầu sẵn sàng: một hàng đợi trọng yếu có thể cần lưu tạm thông điệp để xử lý lại, nhưng không được phát tán payload nhạy cảm.

### Phân biệt lỗi hợp đồng và lỗi nghiệp vụ

Một service có thể đọc được chuỗi "RESTRICTED" nhưng vẫn không có quyền trả nội dung đó cho người dùng. **Hiểu được nhãn** khác với **được phép sử dụng dữ liệu**. Bước kiểm tra phải kết hợp actor, purpose, scope, hành động, người nhận và tình trạng phê duyệt của policy.

## 11. Migration có kiểm soát giữa hai phiên bản

Migration không phải chỉ đổi một chuỗi label trong database. Nó có thể ảnh hưởng tới hàng nghìn tài sản, các bản sao, rule DLP, API, data warehouse, công cụ export và đối tác.

~~~mermaid
flowchart TD
    A["Đề xuất phiên bản nhãn hoặc policy mới"] --> B["Phân tích thay đổi và ảnh hưởng"]
    B --> C["Liệt kê asset, producer, consumer và bản sao"]
    C --> D["Duyệt mapping, kiểm soát và rollback"]
    D --> E["Triển khai registry/validator hỗ trợ cả phiên bản cũ"]
    E --> F["Nâng cấp enforcement trước khi nới dữ liệu phát ra"]
    F --> G["Chuyển metadata và assignment có kiểm tra"]
    G --> H["Canary, test quyền và đối soát các đích"]
    H --> I{"Tương thích và bảo vệ đạt yêu cầu?"}
    I -->|Không| J["Chặn chia sẻ rủi ro và khắc phục / rollback an toàn"]
    J --> H
    I -->|Có| K["Kích hoạt phiên bản mới có hiệu lực"]
    K --> L["Theo dõi drift, phiên bản cũ và bản sao"]
    L --> M["Ngừng hỗ trợ cũ theo kế hoạch đã duyệt"]
~~~

### Quy trình triển khai thực tế

1. **Đánh giá phạm vi thay đổi:** đổi định nghĩa, thêm mã, đổi handling, thay assignment hoặc cấu trúc metadata?
2. **Kiểm kê phụ thuộc:** ứng dụng, job, API, message broker, object storage, catalog, DLP, dashboard, file xuất, backup, test và đối tác.
3. **Thiết lập bảng mapping:** mỗi mã cũ tương ứng mã mới nào, trường hợp nào không thể map tự động, ai phê duyệt.
4. **Đặt rào chắn bảo mật:** dịch vụ chưa hiểu version mới không được mở rộng đọc/export; cấu hình rollback không được làm nới quyền.
5. **Triển khai khả năng đọc phiên bản mới:** cập nhật registry, validator, policy decision point và consumer trước khi producer phát rộng giá trị mới.
6. **Gán nhãn lại khi cần:** dùng quy tắc đã duyệt, ghi assignment revision, tránh overwrite lịch sử.
7. **Canary và kiểm tra:** chỉ triển khai cho một phạm vi nhỏ đã được phê duyệt, test cả đường thành công và lỗi.
8. **Backfill, đối soát và xử lý bản sao:** metadata của index, cache, file, bảng dẫn xuất phải được kiểm tra; việc không thể truy cập một nơi phải được ghi là khoảng trống.
9. **Kích hoạt, theo dõi và ngừng bản cũ:** sau khi đã xác nhận không còn consumer phụ thuộc hoặc có ngoại lệ được quản lý.

Thứ tự “consumer có thể hiểu và bảo vệ dữ liệu trước, producer phát nhãn mới sau” là hướng an toàn thường dùng. Tuy nhiên migration cụ thể phải xét kiến trúc, giao dịch và môi trường; các dịch vụ có thể cần **giai đoạn hỗ trợ song song** hoặc gateway chuyển đổi tạm thời.

## 12. Reclassification và downgrade: không làm mất lịch sử bảo vệ

Thay đổi assignment có thể là **upgrade** (tăng mức bảo vệ) hoặc **downgrade** (giảm mức). Cần ghi rõ lý do và tác động đến bản sao.

### Khi tăng mức nhạy cảm

Giả sử một dataset được đánh INTERNAL, sau đó phát hiện có email và nội dung riêng tư:

- Xác định lại nhãn theo nội dung và chính sách; có thể cần CONFIDENTIAL hoặc mức khác theo đánh giá.
- Chặn/giới hạn các đường truy cập hiện tại trước khi tiếp tục export.
- Xem các bản sao đã tạo dưới assignment cũ, gồm cache, CSV, index, log và môi trường test.
- Đánh giá người nhận và thời điểm dữ liệu đã được chia sẻ; thực hiện quy trình sự cố nếu có bằng chứng rò rỉ.
- Lưu revision mới, decisionRef, thời điểm có hiệu lực và kết quả khắc phục.

### Khi giảm mức nhạy cảm

Một bản đã được biến đổi không tự được hạ mức vì xóa tên hoặc dùng hashing. Cần hỏi:

1. Những trường nhạy cảm và khả năng liên kết nào còn lại?
2. Dữ liệu có thể nhận diện lại từ nguồn khác, khóa/bảng ánh xạ hoặc nhóm quá nhỏ không?
3. Bản gốc vẫn tồn tại ở đâu, ai có quyền?
4. Mục đích, đối tượng nhận và quy định áp dụng có cho phép mức bảo vệ mới không?
5. Ai phê duyệt kết luận, có bằng chứng kiểm chứng và phiên bản phép biến đổi không?

Khi đã hạ nhãn cho **một bản dẫn xuất**, không mặc nhiên hạ nhãn của bản gốc, log, backup hoặc bản xuất cũ. Mỗi nơi có thể chứa nội dung khác nhau và cần được đánh giá trong phạm vi của nó.

## 13. Pseudocode enforcement khi gặp version không phù hợp

Mã giả sau minh họa quan hệ giữa registry, assignment và policy. Nó **không phải bản triển khai đầy đủ**; hệ thống thật phải xác thực và ủy quyền, chống giả mạo metadata, kiểm tra quyền trên tài nguyên và bảo vệ nguồn chính sách.

~~~text
function authorizeExport(principal, assetRef, purposeRef,
                         requestedFields, recipientRef):
    assertAuthenticated(principal)

    assignment = trustedCatalog.getActiveAssignment(assetRef)
    if assignment is null or assignment.reviewStatus != "APPROVED":
        deny("No approved classification")

    vocabulary = trustedRegistry.resolve(assignment.vocabularyRef)
    if vocabulary is null or not vocabulary.activeOrSupported:
        deny("Unknown or unsupported label vocabulary")

    label = vocabulary.resolveSensitivity(assignment.sensitivity)
    if label is null:
        deny("Unknown sensitivity label")

    policy = trustedPolicyRegistry.resolve(assignment.handlingPolicyRef)
    if policy is null or not policy.approvedForEnforcement:
        deny("Handling policy not available")

    if not policy.canExport(
        principal = principal,
        asset = assetRef,
        fields = requestedFields,
        purpose = purposeRef,
        recipient = recipientRef,
        label = label
    ):
        deny("Export outside approved scope")

    result = dataService.queryAuthorizedRows(
        assetRef, requestedFields, principal, purposeRef
    )
    output = policy.applyRequiredProjectionAndMasking(
        result, recipientRef
    )
    safeAuditEvent(
        actorRef = principal.reference,
        assetRef = assetRef,
        assignmentRevision = assignment.revision,
        vocabularyRef = assignment.vocabularyRef,
        policyRef = assignment.handlingPolicyRef,
        purposeRef = purposeRef,
        decision = "ALLOW_EXPORT"
    )
    return output
~~~

**Trường hợp race condition:** metadata assignment có thể đổi giữa lúc kiểm tra và khi export hoàn thành. Hệ thống có rủi ro cao cần cơ chế kiểm tra phiên bản/epoch, snapshot nhất quán hoặc xác thực lại chính sách trước bước xuất cuối cùng, tùy kiến trúc.

Kết quả xuất phải mang **label metadata được kiểm soát** và phải được quản lý tiếp sau khi tạo, bao gồm quyền tải, người nhận, thời hạn và xóa. Audit nên lưu tham chiếu và kết quả, không log toàn bộ dữ liệu.

## 14. Rollback và phục hồi sau thay đổi nhãn

Rollback code hoặc registry không đơn giản là đưa mọi thứ về trạng thái cũ. Nếu phiên bản mới đã xác định có dữ liệu RESTRICTED, quay lại policy cũ cho phép export rộng có thể gây lộ dữ liệu.

Phân biệt:

- **Rollback tính năng:** tắt đường phát nhãn/event mới hoặc tính năng dùng nó.
- **Rollback metadata contract:** quay về định dạng đã hỗ trợ khi không làm mất ý nghĩa bảo vệ.
- **Rollback policy enforcement:** chỉ thực hiện nếu vẫn duy trì mức bảo vệ bắt buộc; không được tự nới quyền.
- **Rollback assignment:** một quyết định giảm mức cần review mới, không chỉ sửa revision về giá trị cũ.

### Checklist rollback an toàn

1. Phiên bản đang được dùng bởi producer, consumer và điểm enforcement nào?
2. Quy tắc mới có siết quyền hoặc xác định dữ liệu nhạy cảm cao hơn không?
3. Có thể giữ **quy tắc bảo vệ mới** trong khi tạm ngừng tính năng mới không?
4. Bản sao/event/file đã phát từ version mới có bị consumer cũ đọc sai không?
5. Có queue, DLQ, backup hay cache chứa metadata mới cần chặn xử lý không?
6. Ai phê duyệt phương án rollback và kiểm tra quyền sau rollback?
7. Có bằng chứng về trạng thái hệ thống thực tế và những ngoại lệ chưa xử lý không?

**Phục hồi từ backup** cũng cần cùng nguyên tắc. Snapshot có thể chứa assignment cũ. Khi khôi phục, phải đối chiếu registry và quyết định hiện hành; không lấy nhãn cũ trong snapshot làm lý do mở lại đường chia sẻ mà chính sách mới đã hạn chế.

## 15. Version của nhãn khi dữ liệu qua vòng đời

Một quyết định về nhãn có thể ảnh hưởng đến nhiều loại bản sao và mục đích sử dụng. Bảng sau giúp tránh bỏ sót khi nâng version.

| Điểm trong vòng đời | Rủi ro khi khác version | Kiểm soát |
| --- | --- | --- |
| **Thu thập** | Form hoặc schema mới thêm trường nhưng nhãn chưa cập nhật | Review field, dữ liệu cần thiết, purpose và classification trước release. |
| **Database / SoR** | Assignment cũ không phản ánh schema hiện tại | Trigger reclassification, gắn schemaRef và assignment revision. |
| **API** | Consumer cũ hiểu sai enum hoặc thiếu quyền ở cấp field | Version hợp đồng, validator, purpose-based access, projection. |
| **Event / queue / DLQ** | Message mới có nhãn mới, worker cũ xử lý sai hoặc replay message cũ | Kiểm tra version tại consumer, quarantine khi không hỗ trợ, retention phù hợp. |
| **Cache / read model / index** | Nhãn hoặc quyền của bản sao chưa được cập nhật | Propagation, invalidation và đối soát nhãn/quyền. |
| **CSV / PDF export** | Metadata nhãn bị rơi hoặc alias bị hiểu khác | Catalog tham chiếu, quy tắc chia sẻ riêng và kiểm tra sau export. |
| **Logging / tracing** | Policy cũ ghi thông tin mới nhạy cảm vào log | Schema allowlist, redaction tại nguồn, kiểm tra pipeline log. |
| **Backup / archive** | Phục hồi nhãn cũ hoặc dữ liệu đã hết hạn | Quản trị lịch snapshot, đối chiếu policy hiện hành, restore có kiểm soát. |
| **Dev/test** | Bản production cũ vẫn có dữ liệu nhạy cảm nhưng bị coi là test | Ưu tiên synthetic data; đánh giá nhãn theo nội dung thực. |
| **Retention / xóa** | Policy mới thay đổi phạm vi giữ/xóa nhưng bản sao theo quy tắc cũ | Theo dõi policyRef riêng, xử lý nguồn và bản sao, ghi ngoại lệ. |

**Retention không được suy ra chỉ từ label version**. Thời gian giữ dữ liệu dựa trên mục đích, nghĩa vụ và chính sách retention có phiên bản riêng. Nhãn nhạy cảm có thể ảnh hưởng cách bảo vệ khi lưu, nhưng không tự động quyết định giữ bao lâu.

Tương tự, **thay đổi nhãn không tự xóa dữ liệu thừa**. Khi xác định có dữ liệu liên hệ không cần trong bản xuất, cách tốt hơn thường là bỏ trường không phục vụ mục đích hoặc tạo bản tổng hợp, thay vì chỉ gắn nhãn cao hơn để tiếp tục sao chép toàn bộ.

## 16. Kiểm thử version compatibility và chất lượng triển khai

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Producer phát nhãn RESTRICTED nhưng consumer không hỗ trợ | Không tự hạ xuống INTERNAL/CONFIDENTIAL; chặn xử lý/chia sẻ rủi ro cao hoặc cách ly. |
| Consumer đọc nhãn PRIVATE từ hệ thống cũ nhưng chưa có mapping | Không tự suy luận tương đương; tạo yêu cầu review. |
| Thay displayNameVi của CONFIDENTIAL | Canonical ID và kiểm soát không đổi, UI hiển thị bản dịch đúng. |
| Thay handling policy mà vocabulary giữ nguyên | Quyền export thực sự thay đổi theo policy mới; test xác minh. |
| Thêm trường contactEmail vào dataset báo cáo | Kích hoạt đánh giá assignment mới; không tự lộ trường qua API/export. |
| Tập dữ liệu đã bút danh hóa đề xuất hạ nhãn | Phải có đánh giá liên kết và phê duyệt; không tự giảm mức. |
| Nhận event version mới rồi replay từ DLQ cũ | Validator hỗ trợ phiên bản hoặc xử lý cách ly; không bypass policy. |
| Rollback ứng dụng sau policy siết quyền | Không mở quyền đọc/export đã bị hạn chế. |
| Khôi phục backup chứa nhãn cũ | Đối chiếu dữ liệu và quyết định hiện hành trước khi chia sẻ. |
| Tạo CSV từ nguồn CONFIDENTIAL | File xuất vẫn được bảo vệ theo nội dung; không mất policy chỉ vì thiếu tag. |
| Một asset có reviewStatus=PENDING_REVIEW | Không được coi là PUBLIC hoặc tự cho phép chia sẻ rộng. |
| Scanner đổi phiên bản detector | Chỉ phát sinh đề xuất/rà soát theo quy tắc; không tự thay mọi assignment đã duyệt. |
| API nhận metadata nhãn do client tự chỉnh sửa | Không tin dữ liệu đó để nâng quyền, xác thực qua nguồn registry đáng tin cậy. |
| Quyết định mới có hiệu lực nhưng một service chưa deploy | Cảnh báo không đồng bộ, giới hạn thao tác liên quan; không báo rollout hoàn tất. |

### Chỉ số giám sát

- Tỷ lệ service và policy enforcement đang sử dụng **version được hỗ trợ**.
- Số mã nhãn hoặc vocabularyRef không nhận diện được.
- Số asset còn assignment revision lỗi thời so với schema và quyết định mới.
- Số event trong DLQ do contract/label không tương thích.
- Số export hoặc bản sao **không có metadata và policy liên kết**.
- Số yêu cầu downgrade đang chờ reviewer và số trường hợp bị từ chối.
- Tỷ lệ kiểm thử quyền truy cập thành công sau deploy hoặc rollback.
- Độ trễ propagation nhãn và thay đổi policy đến cache, index, warehouse.
- Tỷ lệ dữ liệu có lineage tới nguồn và quyết định phân loại.

Việc đo lường cần sử dụng mã tham chiếu, trạng thái và số liệu; không tạo thêm log chứa dữ liệu khách hàng hoặc bí mật chỉ để chứng minh trạng thái nhãn.

## 17. Bài tập tình huống: nâng cấp bộ nhãn trong hệ thống hỗ trợ

Một nền tảng hỗ trợ đang có:

~~~text
Vocabulary V1:
  PUBLIC, INTERNAL, CONFIDENTIAL

Handling V1:
  CONFIDENTIAL -> nhân viên hỗ trợ được xem ticket được giao,
                  có thể export khi có quyền chung

Support service:
  ticketId, issueType, customerMessage, contactEmail
  assignment revision r3 = CONFIDENTIAL

Search index:
  tài liệu ticket, snippet, contactEmail

Export worker:
  chỉ hiểu Vocabulary V1; không kiểm tra từng trường

Notification queue:
  có message cũ chứa reference tới ticket

Vocabulary V2 (đề xuất):
  bổ sung RESTRICTED

Handling V2 (đề xuất):
  RESTRICTED -> yêu cầu quyền đặc biệt, không export trực tiếp
  CONFIDENTIAL -> export có phê duyệt theo purpose
~~~

Một đợt quét mới phát hiện một số ticket có **ảnh giấy tờ định danh** và một số ticket chứa **access token bị dán nhầm** trong customerMessage. Nhóm phát triển muốn đổi tất cả ticket thành RESTRICTED ngay rồi triển khai Vocabulary V2 trước, cập nhật các service sau.

### Yêu cầu

1. Phân biệt những phiên bản nào phải thay đổi và lý do.
2. Chỉ ra rủi ro của phương án “phát Vocabulary V2 trước, consumer cập nhật sau”.
3. Thiết kế migration theo giai đoạn, bao gồm policy, dữ liệu cũ, file export và bản sao.
4. Nêu cách gắn assignment revision cho ticket có giấy tờ hoặc token.
5. Xác định điều kiện để một bản báo cáo **chỉ chứa số ticket theo tháng** được đánh nhãn thấp hơn.
6. Nêu các kiểm thử trước release và kiểm tra khi rollback.

### Hướng giải tham khảo

**Câu 1 – Tách các version.** Bổ sung RESTRICTED làm thay đổi vocabulary. Quy tắc export mới làm thay đổi handling policy. Những ticket có ảnh giấy tờ hoặc token phải được đánh giá và có assignment revision mới theo nội dung. Nếu envelope truyền nhãn qua event thay đổi, metadata contract cũng cần version riêng. Detector rule cũng phải ghi version nếu kết quả phát hiện được dùng làm đầu vào quyết định.

**Câu 2 – Rủi ro consumer cũ.** Export worker không biết RESTRICTED có thể bỏ qua nhãn mới hoặc quy về mức thấp, làm lộ dữ liệu. Bắt buộc bổ sung validator/mapping và rào chắn từ chối trước khi nhãn mới được phát rộng. Không dựa chỉ vào lời hứa “sẽ nâng worker trong release sau”.

**Câu 3 – Migration.** Lập bảng phụ thuộc cho support service, search index, export worker, queue, log, backup và công cụ test. Nâng policy enforcement và khả năng hiểu version ở consumer; kiểm tra quyền và export; ghi nhận mapping cũ/mới; gán nhãn lại cho tài sản có rủi ro; rà soát bản sao đã xuất; theo dõi lỗi không tương thích và hoàn tất migration theo bằng chứng.

**Câu 4 – Revision và xử lý sự cố.** Ticket có ảnh giấy tờ có thể cần mức cao hơn theo chính sách; token bị dán vào nội dung phải được kiểm tra như tình huống lộ bí mật, ngừng phát sinh và đánh giá việc thu hồi/đổi token cùng các bản sao. Không tự động xóa chứng cứ cần cho điều tra. Assignment mới ghi lý do, decisionRef và reviewer; giữ lịch sử nhãn cũ để truy vết.

**Câu 5 – Bản tổng hợp.** Chỉ giữ số lượng và kỳ báo cáo, xem khả năng suy luận từ nhóm nhỏ và khả năng kết hợp nguồn. Data owner phê duyệt nhãn bản dẫn xuất. Hạ nhãn bản tổng hợp **không đồng nghĩa** hạ nhãn support ticket gốc hoặc search index.

**Câu 6 – Kiểm thử.** Event RESTRICTED đến consumer cũ phải bị chặn an toàn; export ticket RESTRICTED bị từ chối; export CONFIDENTIAL tuân theo purpose và phê duyệt; index và bản sao có quyền phù hợp; log không ghi token; replay queue không bypass policy; rollback không mở lại export rộng; restore backup không đưa quyết định phân loại cũ thành chính sách hiện hành.

## 18. Những sai lầm cần tránh

| Sai lầm | Vì sao không an toàn hoặc không chính xác | Cách cải thiện |
| --- | --- | --- |
| Chỉ lưu nhãn, không lưu version hay decision | Không tái dựng được ý nghĩa và lý do lịch sử | Lưu vocabularyRef, assignmentRevision, decisionRef. |
| Gộp mọi loại version thành một số | Không biết policy, schema hay assignment nào đã đổi | Tách version cho từng artifact và liên kết chúng. |
| Đổi nghĩa nhãn cũ mà giữ nguyên version | Consumer hiểu khác nhau theo thời gian | Ban hành phiên bản mới và đánh giá compatibility. |
| Cho rằng MINOR luôn tương thích | Enum đóng của consumer có thể lỗi khi thêm nhãn | Kiểm thử tương thích thực tế. |
| Không hiểu nhãn mới thì mặc định INTERNAL | Có thể lộ dữ liệu RESTRICTED | Chặn hoặc cách ly thao tác rủi ro cao, mapping có duyệt. |
| Gắn nhãn RESTRICTED rồi vẫn xuất nguyên bản | Nhãn không tự thực thi kiểm soát | Policy enforcement, field minimization và kiểm tra quyền. |
| Đổi assignment rồi coi mọi bản sao đã đổi | Index, file xuất, backup còn nội dung/metadata cũ | Data map, propagation và đối soát từng đích. |
| Rollback policy để khôi phục chức năng bất chấp quyền | Tái mở đường rò rỉ đã được khắc phục | Rollback tính năng nhưng giữ rào chắn bảo vệ phù hợp. |
| Masking rồi tự động hạ nhãn | Vẫn có thể tái nhận diện hoặc giữ bảng ánh xạ | Đánh giá rủi ro bản dẫn xuất và phê duyệt downgrade. |
| Dùng version nhãn làm retention period | Mục đích/ nghĩa vụ không được xét | Gắn retentionPolicyRef độc lập. |
| Chỉ kiểm tra đường thành công | Lỗi/retry/restore dễ xử lý bằng version cũ | Test DLQ, crash, export, backup và rollback. |

## 19. Checklist tự đánh giá

- Tôi đã phân biệt **vocabulary version, handling policy version, assignment revision, schema version và contract version**?
- Canonical ID có giữ nghĩa ổn định, còn thay đổi ngữ nghĩa có được **version và phê duyệt**?
- Mỗi phiên bản có **owner, trạng thái, ngày có hiệu lực, changelog và tài liệu migration/rollback**?
- Tôi có thể giải thích tại sao một tài sản được gắn nhãn cụ thể ở **một thời điểm trong quá khứ**?
- Dữ liệu đã thay đổi hoặc được ghép nguồn có kích hoạt **reclassification** thay vì chỉ giữ nhãn cũ?
- Nhãn chưa biết hoặc metadata phiên bản lỗi có dẫn đến **cơ chế xử lý an toàn**, không mặc định PUBLIC/INTERNAL?
- Consumer và enforcement point đã hiểu nhãn/policy mới **trước khi producer mở rộng dữ liệu**?
- Có mapping alias cũ được phê duyệt và thời hạn loại bỏ mã deprecated?
- Mọi quyết định downgrade có **đánh giá nội dung, khả năng liên kết và reviewer**?
- API, event, index, cache, CSV, log, backup và test có **truyền và bảo vệ nhãn phù hợp theo nội dung**?
- Retention và xóa được quản lý theo **mục đích và chính sách vòng đời riêng**, không suy từ số version?
- Có test cho **unknown label, event cũ, replay DLQ, rollback, restore và thay đổi quyền export**?
- Có số liệu cho biết **hệ thống nào còn version cũ, asset nào cần review và bản sao nào chưa đối soát**?

**Kết quả học tập mong đợi:** người học phân biệt và quản trị được các loại phiên bản liên quan đến nhãn dữ liệu, thiết kế metadata để truy vết quyết định phân loại, đánh giá tương thích giữa producer/consumer, lập kế hoạch migration và rollback không làm nới quyền trái phép, đồng thời kiểm chứng việc thực thi nhãn trên API, event, log, bản sao, dữ liệu kiểm thử và các quy trình retention, xóa trong toàn bộ vòng đời.
