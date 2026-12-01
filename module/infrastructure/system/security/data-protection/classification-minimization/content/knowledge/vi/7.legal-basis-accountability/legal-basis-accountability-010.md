# Document decision: ghi nhận quyết định xử lý dữ liệu

**Document decision (ghi nhận quyết định)** là việc lưu lại có cấu trúc **quyết định xử lý dữ liệu**, lý do của quyết định, người chịu trách nhiệm, bằng chứng đã xem xét, những điều kiện được phép thực hiện và thời điểm cần đánh giá lại. Trong bảo vệ dữ liệu, quyết định có thể liên quan đến thu thập một trường, chọn mức phân loại, xác định mục đích và căn cứ xử lý, chia sẻ cho bên nhận, thiết kế masking, retention, xóa hoặc cho phép dùng dữ liệu thật trong môi trường thử nghiệm.

Ví dụ, nhóm sản phẩm đề xuất bổ sung ngày sinh vào biểu mẫu báo lỗi giao hàng. Một hồ sơ quyết định tốt không chỉ ghi “không cho phép”. Nó giải thích rằng mục đích hiện tại là xác định đơn và khắc phục sự cố giao nhận, ngày sinh chưa chứng minh được sự cần thiết; người sở hữu dữ liệu đã xem xét phương án dùng mã đơn và phiên đăng nhập; kết quả là loại trường ngày sinh khỏi schema biểu mẫu. Hồ sơ còn cho biết ai phê duyệt, quyết định có hiệu lực ở phiên bản nào và trường hợp nào phải đánh giá lại.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, ghi nhận quyết định là cầu nối giữa **kiểm kê dữ liệu, phân loại nhạy cảm, mục đích xử lý và tối thiểu hóa** với việc thực thi thực tế. Nó giúp chứng minh vì sao hệ thống dùng từng loại dữ liệu, giới hạn ai được đọc và chia sẻ, sử dụng masking khi phù hợp, quản lý retention và xóa, đồng thời bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời.

> Hồ sơ quyết định là **bằng chứng về quá trình đánh giá và trách nhiệm**. Việc có tài liệu không tự tạo ra căn cứ xử lý hợp lệ, không thay thế kiểm soát kỹ thuật và không mặc nhiên chứng minh rằng tổ chức đã tuân thủ mọi nghĩa vụ áp dụng.

## 1. Vì sao phải ghi nhận quyết định?

Nếu chỉ trao đổi miệng hoặc ghi “đã duyệt” trong một tin nhắn rời rạc, sau vài tháng thường khó trả lời tại sao một trường dữ liệu được thu thập, ai cho phép xuất file khách hàng, quyết định đã xét những rủi ro nào và có còn phù hợp với mục đích hiện tại hay không.

Ghi nhận quyết định giúp:

- **Giải thích được:** người rà soát biết yêu cầu ban đầu, lựa chọn được cân nhắc, lý do chấp thuận hay từ chối.
- **Quy trách nhiệm được:** có chủ sở hữu dữ liệu, người đề xuất, người xem xét chuyên môn và người phê duyệt trong phạm vi thẩm quyền.
- **Triển khai được:** đầu ra quyết định được chuyển thành schema API, phân quyền, giới hạn trường, quy tắc log, retention và xóa.
- **Kiểm tra được:** biết hệ thống nào phải đáp ứng điều kiện, bằng chứng vận hành nào cho thấy kiểm soát đang hoạt động.
- **Cập nhật được:** khi mục đích, loại dữ liệu, người nhận, công nghệ hay quy định thay đổi, hồ sơ chỉ ra ai phải đánh giá lại.
- **Đối soát được:** hỗ trợ giải quyết sự cố, yêu cầu về dữ liệu, kiểm toán hoặc tranh chấp về phạm vi sử dụng.

Tài liệu hiệu quả nên đủ **cụ thể để người triển khai thực hiện và người kiểm tra đối chiếu**, đồng thời không chứa bản sao dữ liệu nhạy cảm chỉ để minh họa.

## 2. Những quyết định nào cần có hồ sơ?

Mức độ chi tiết phụ thuộc rủi ro và chính sách tổ chức. Những thay đổi tác động đến mục đích, dữ liệu, quyền truy cập, người nhận hoặc vòng đời thường đáng ghi nhận.

| Quyết định | Câu hỏi cần ghi lại | Ví dụ |
| --- | --- | --- |
| **Thu thập** | Tại sao cần trường này, có phương án ít dữ liệu hơn không? | Có cần ngày sinh trên form hỗ trợ hay không? |
| **Mục đích xử lý** | Kết quả cụ thể là gì, có nằm trong phạm vi đã được phê duyệt? | Dùng email để phản hồi ticket. |
| **Reuse cho mục đích mới** | Mục đích mới khác gì, có điều kiện xử lý phù hợp không? | Dùng nội dung ticket để huấn luyện mô hình. |
| **Căn cứ xử lý và nghĩa vụ** | Căn cứ nào áp dụng và bằng chứng kiểm tra điều kiện ở đâu? | Xử lý dữ liệu để hoàn thành dịch vụ hay theo nghĩa vụ cụ thể. |
| **Classification** | Dữ liệu có thể gây tác động gì nếu bị lộ hoặc bị sửa sai? | Nhãn cho kho file định danh khách hàng. |
| **Quyền và phạm vi chia sẻ** | Ai cần đọc, trường nào được chuyển, vì sao? | Gửi một phần dữ liệu giao hàng cho đối tác. |
| **Masking hoặc biến đổi** | Phương án giảm nhạy cảm có đáp ứng mục đích và ngăn tái nhận diện đến đâu? | Hiển thị email đã che một phần trên dashboard. |
| **Retention và xóa** | Giữ trong bao lâu, dựa vào mục đích/nghĩa vụ nào, xóa ở đâu? | Thời hạn cho file báo cáo trung gian. |
| **Log và audit** | Sự kiện nào cần ghi, trường nào được phép, ai được đọc? | Không ghi request body chứa thông tin khách hàng. |
| **Backup và dữ liệu kiểm thử** | Bản sao ở đâu, cần dữ liệu thật không, khi nào kết thúc? | Dùng dữ liệu giả thay cho bản sao production. |
| **Ngoại lệ** | Tại sao cần ngoại lệ, trong phạm vi nào, bao lâu, ai chấp nhận rủi ro còn lại? | Mở quyền truy cập tạm cho điều tra sự cố. |

Không nhất thiết tạo một biểu mẫu riêng cho mọi thay đổi nhỏ. Tổ chức có thể chuẩn hóa **một decision record cho mỗi thay đổi đáng kể**, gắn tham chiếu tới data catalog, yêu cầu tính năng, hồ sơ rủi ro, policy và phiên bản triển khai.

## 3. Phân biệt căn cứ xử lý, mục đích và bằng chứng quyết định

Ba khái niệm thường bị gộp lại:

| Thành phần | Trả lời câu hỏi | Điều nó không tự chứng minh |
| --- | --- | --- |
| **Processing purpose – Mục đích** | Dữ liệu dùng để tạo kết quả hoặc thực hiện nghiệp vụ gì? | Một mục đích hữu ích không tự làm hoạt động xử lý hợp lệ. |
| **Legal basis hoặc điều kiện xử lý áp dụng** | Theo khuôn khổ áp dụng, tổ chức được phép xử lý dựa trên căn cứ/điều kiện nào? | Nêu tên căn cứ không tự chứng minh các điều kiện cụ thể đã thỏa mãn. |
| **Decision evidence – Bằng chứng quyết định** | Ai đã kiểm tra những điều kiện, nguồn và rủi ro nào để đi đến kết luận? | Hồ sơ đầy đủ không thay thế việc thực thi yêu cầu pháp lý và kỹ thuật. |

Ví dụ, “phân tích cải thiện sản phẩm” là mô tả mục đích còn rộng. Hồ sơ cần nêu rõ loại phân tích, dữ liệu và đầu ra. Nếu việc xử lý chịu một khuôn khổ yêu cầu căn cứ hoặc điều kiện riêng, người có chuyên môn phải xác định, đánh giá và ghi nhận **căn cứ theo chính khuôn khổ đó**.

Trong một số chế độ bảo vệ dữ liệu, các nhóm căn cứ có thể được gọi là sự đồng ý, thực hiện hợp đồng, nghĩa vụ pháp lý, lợi ích hợp pháp hoặc các căn cứ khác. **Tên gọi, điều kiện, phạm vi và khả năng áp dụng của chúng không giống nhau giữa các hệ thống pháp luật.** Không lấy danh sách ví dụ này làm kết luận pháp lý cho dự án cụ thể. Dữ liệu thuộc loại đặc biệt, xử lý xuyên biên giới, người chưa thành niên hoặc quyết định tự động có thể phát sinh yêu cầu đánh giá bổ sung tùy bối cảnh.

### Một quyết định có thể cần nhiều lớp đánh giá

Với hoạt động chia sẻ dữ liệu cho đối tác, các lớp thường cần được làm rõ gồm:

1. Mục đích cụ thể và phần việc đối tác thực hiện.
2. Căn cứ/điều kiện xử lý và chia sẻ theo quy định áp dụng.
3. Tập trường phù hợp, phạm vi dữ liệu và mức phân loại.
4. Vai trò và trách nhiệm giữa các bên; điều kiện hợp đồng và địa điểm xử lý khi có liên quan.
5. Biện pháp bảo vệ khi truyền, lưu, truy cập, ghi log và tạo bản sao.
6. Thời hạn, cách kết thúc chia sẻ, xử lý yêu cầu sửa/xóa và bằng chứng hoàn tất.

Đánh dấu một ô “đã duyệt pháp lý” không thay thế mô tả các điều kiện thực tế mà nhóm triển khai cần áp dụng.

## 4. Một decision record cần những trường nào?

Một hồ sơ có thể dùng cấu trúc sau. Với quyết định rủi ro thấp, tổ chức có thể sử dụng phiên bản rút gọn; với quyết định tác động lớn, cần bằng chứng và xem xét bổ sung.

| Nhóm thông tin | Các trường nên có | Mục đích |
| --- | --- | --- |
| **Định danh** | decisionId, phiên bản, trạng thái, thời điểm tạo/có hiệu lực | Tránh nhầm quyết định cũ và mới. |
| **Bối cảnh** | Yêu cầu nghiệp vụ, hệ thống, dataset, SoR, tác nhân khởi tạo | Biết quyết định áp dụng ở đâu. |
| **Mục đích** | Mục đích nguồn, mục đích đề xuất, đầu ra cụ thể | Đánh giá sự cần thiết và reuse. |
| **Dữ liệu** | Loại dữ liệu, trường, nhóm đối tượng, phạm vi bản ghi | Không duyệt chung chung “toàn bộ dữ liệu”. |
| **Phân loại** | Nhãn, lý do phân loại, rủi ro kết hợp/tái nhận diện | Quy định mức bảo vệ tương ứng. |
| **Căn cứ/điều kiện áp dụng** | Quy định/chính sách được xác định, đánh giá điều kiện, tham chiếu kiểm tra | Truy vết lý do được phép xử lý. |
| **Phương án và đánh đổi** | Cách làm ít dữ liệu hơn, phương án bị loại và lý do | Chứng minh đã xem xét minimization. |
| **Người nhận và luồng** | Vai trò, service, đối tác, môi trường, data map | Biết dữ liệu được chuyển đi đâu. |
| **Kiểm soát** | Truy cập, masking, mã hóa phù hợp, log, audit, monitoring | Biến kết luận thành yêu cầu thực thi. |
| **Vòng đời** | Retention policy, bản sao, backup, xóa, thu hồi quyền | Không bỏ sót dữ liệu phát sinh. |
| **Phê duyệt** | Người đề xuất, owner, reviewer, approver, kết quả/điều kiện | Có trách nhiệm và phạm vi quyền hạn. |
| **Bằng chứng** | Tham chiếu thiết kế, đánh giá rủi ro, kiểm thử, policy version | Có thể kiểm tra lại mà không chép dữ liệu gốc. |
| **Rà soát** | Sự kiện kích hoạt, ngày rà soát, người nhận việc, trạng thái mới | Tránh để phê duyệt tồn tại vô hạn. |

Tối thiểu, một quyết định phải trả lời được: **ai quyết định, cho mục đích gì, dựa trên căn cứ và thông tin nào, được phép xử lý chính xác dữ liệu nào, trong điều kiện gì và bao giờ xem lại**.

## 5. Trách nhiệm: ai đề xuất, ai đánh giá, ai phê duyệt?

**Accountability (trách nhiệm giải trình)** cần được thể hiện bằng vai trò và bằng chứng thực tế, không chỉ một tên người ở cuối biểu mẫu.

| Vai trò | Trách nhiệm điển hình | Đầu ra cần có |
| --- | --- | --- |
| **Request owner / nhóm đề xuất** | Mô tả kết quả nghiệp vụ, trường dữ liệu và phương án sử dụng | Đề xuất có thể kiểm chứng và lý do cần thiết. |
| **Data owner** | Xác nhận phạm vi dữ liệu, mục đích, nhãn và người nhận | Quyết định nghiệp vụ trong thẩm quyền. |
| **Privacy/legal reviewer khi áp dụng** | Đánh giá căn cứ, nghĩa vụ, quyền liên quan và điều kiện hạn chế | Ý kiến có kết luận, điều kiện hoặc vấn đề chưa giải quyết. |
| **Security reviewer** | Đánh giá rủi ro lộ dữ liệu, quyền truy cập, log, sao lưu, chia sẻ | Biện pháp bảo vệ và tiêu chí kiểm tra. |
| **Technical owner** | Chuyển điều kiện thành schema, API, query, cấu hình, kiểm thử | Kế hoạch triển khai và bằng chứng kiểm tra. |
| **Approver được ủy quyền** | Chấp nhận/từ chối hoặc cho phép có điều kiện trong thẩm quyền | Trạng thái, thời điểm, phạm vi phê duyệt. |
| **Data steward hoặc control owner** | Duy trì catalog, theo dõi phiên bản, rà soát và ngoại lệ | Hồ sơ hiện hành có liên kết tới tài sản và kiểm soát. |

Một người có thể giữ nhiều vai trò ở tổ chức nhỏ, nhưng vẫn cần xác định **quyền quyết định**. Người viết code không mặc nhiên được tự duyệt mục đích pháp lý mới; người có trách nhiệm bảo mật cũng không tự động thay data owner quyết định mọi mục tiêu nghiệp vụ.

Đối với quyết định nhạy cảm, có thể yêu cầu người xem xét độc lập hoặc tách quyền giữa đề xuất và phê duyệt theo chính sách. Nếu có bất đồng, ghi lại kết luận, người chịu trách nhiệm xử lý và các điều kiện chưa hoàn tất; tránh biến sự im lặng thành phê duyệt.

## 6. Quy trình từ đề xuất đến quyết định có hiệu lực

~~~mermaid
flowchart TD
    A["Đề xuất xử lý hoặc thay đổi dữ liệu"] --> B["Tìm asset, SoR và purpose trong inventory"]
    B --> C["Xác định dữ liệu, mục đích, người nhận, vòng đời"]
    C --> D["Đánh giá căn cứ và nghĩa vụ áp dụng"]
    D --> E["Đánh giá phân loại, minimization và rủi ro"]
    E --> F{"Có đủ thông tin và điều kiện?"}
    F -->|Thiếu| G["Yêu cầu làm rõ / thiết kế lại"]
    G --> C
    F -->|Không phù hợp| H["Từ chối và ghi lý do"]
    F -->|Đủ / có điều kiện| I["Ghi quyết định, reviewer và bằng chứng"]
    I --> J["Phê duyệt trong thẩm quyền"]
    J --> K["Triển khai chính sách và kiểm soát kỹ thuật"]
    K --> L["Kiểm tra hiệu lực và lưu bằng chứng"]
    L --> M["Giám sát, rà soát, hết hạn hoặc thu hồi"]
    M -->|Thay đổi đáng kể| C
~~~

### Trạng thái hồ sơ nên có ý nghĩa rõ

- **DRAFT:** đang soạn hoặc thiếu bằng chứng; không cấp quyền xử lý mới chỉ dựa trên hồ sơ này.
- **IN_REVIEW:** đã gửi cho các vai trò chuyên môn; còn phải kết luận và phê duyệt.
- **APPROVED:** được phép trong **phạm vi và điều kiện đã ghi**, sau khi kiểm soát bắt buộc được đáp ứng.
- **APPROVED_WITH_CONDITIONS:** chỉ được thực hiện khi những điều kiện tiên quyết đã hoàn tất; có người kiểm tra việc hoàn tất.
- **REJECTED:** không thực hiện đề xuất; ghi lý do và phương án thay thế nếu có.
- **EXPIRED / REVOKED / SUPERSEDED:** hết hạn, bị thu hồi hoặc được thay bằng quyết định khác; quyền và pipeline liên quan phải được xem xét tương ứng.

Không nên dùng nhãn APPROVED như một quyền vô thời hạn. Hồ sơ cần chứa **phạm vi hiệu lực** và điều kiện làm quyết định không còn phù hợp.

## 7. Ghi bằng chứng mà không tạo thêm dữ liệu nhạy cảm

Tài liệu ra quyết định cũng là một tài sản dữ liệu. Nếu đính kèm email, token, giấy tờ tùy thân, nguyên request body hoặc bảng khách hàng thật để “làm bằng chứng”, tổ chức đang tạo thêm một bản sao cần bảo vệ.

Các thực hành hữu ích:

1. **Lưu tham chiếu thay vì dữ liệu nguồn:** decisionId, assetId, schema version, đường dẫn nội bộ có phân quyền đến báo cáo đánh giá.
2. **Dùng mẫu giả đã kiểm soát:** mô tả các loại trường và cấu trúc thay vì dán hồ sơ người thật.
3. **Ghi nguồn và phiên bản:** tài liệu yêu cầu, data catalog, chính sách, đánh giá rủi ro, cấu hình triển khai và thời điểm kiểm tra.
4. **Bảo vệ chính hồ sơ:** quyền xem, quyền sửa, lịch sử phiên bản, phân loại và retention riêng.
5. **Phân biệt kết luận và bằng chứng:** “đã áp dụng masking” cần liên kết tới cơ chế và kết quả kiểm tra, không chỉ lời khẳng định.
6. **Không dùng dữ liệu giả để giả lập phê duyệt:** trường owner/approver trong ví dụ chỉ minh họa cấu trúc, còn môi trường thật phải ghi người được ủy quyền thực tế.

### Thế nào là bằng chứng tốt?

| Khẳng định | Bằng chứng phù hợp | Bằng chứng yếu |
| --- | --- | --- |
| API chỉ nhận các trường được duyệt | Schema/contract version, test từ chối field thừa | Chú thích “API bảo mật”. |
| Dataset chỉ phục vụ báo cáo tổng hợp | Query/view được kiểm soát và kiểm tra output | Ảnh chụp dashboard không cho thấy nguồn. |
| Người không có quyền không xem được dữ liệu | Policy và kết quả kiểm tra phân quyền | Ghi “chỉ team A được xem” trong ticket. |
| Không ghi token vào log | Log schema, cấu hình và kiểm tra marker giả qua pipeline | Nhận xét “chắc không có token”. |
| Bản tạm hết hạn đúng chính sách | TTL/lifecycle config, metric, kiểm tra đường lỗi | Chỉ ghi “xóa sau khi dùng”. |
| Quyết định đã được phê duyệt | Chủ thể, thẩm quyền, timestamp, version và phạm vi | Tin nhắn “OK” không rõ nội dung đang được duyệt. |

Không nhất thiết phải chụp mọi màn hình hoặc lưu toàn bộ log kiểm thử. Bằng chứng cũng cần được tối thiểu hóa để tránh tăng thêm tập dữ liệu nhạy cảm.

## 8. Ví dụ hồ sơ quyết định: báo cáo giao hàng trễ

Một đội phân tích muốn dùng dữ liệu đơn hàng để tính tỷ lệ giao trễ theo tuần. Data owner xác định mục đích báo cáo, nhóm phát triển đề xuất truy vấn tổng hợp, và bộ phận liên quan rà soát căn cứ/điều kiện theo chính sách áp dụng.

### Bản ghi YAML minh họa

Đây là **mẫu logic** cho hồ sơ quyết định, không phải cấu hình được một hệ thống tự thi hành. Không sử dụng dữ liệu cá nhân thật trong ví dụ.

~~~yaml
decisionId: DEC-DELIVERY-METRICS-001
version: 1
status: IN_REVIEW
title: "Tổng hợp tỷ lệ đơn giao trễ theo tuần"
request:
  requesterTeam: analytics
  businessOutcome: "Tính số đơn và số đơn giao trễ theo tuần"
context:
  sourceAssets:
    - orders-sor
  existingPurpose: order_fulfilment
  proposedPurpose: delivery_metrics
  dataOwnerRole: order_operations
dataScope:
  inputFields:
    - createdAt
    - deliveryStatus
  inputFilters:
    - approved_date_range
  outputFields:
    - reportWeek
    - totalOrders
    - delayedOrders
  explicitlyExcluded:
    - customerEmail
    - shippingAddress
    - paymentDetails
classification:
  source: CONFIDENTIAL
  output: REVIEW_REQUIRED
  rationale: "Báo cáo phải được đánh giá rủi ro suy luận nhóm nhỏ"
legalAssessment:
  applicableFrameworkRef: REQUIRE_REVIEW
  basisOrConditionRef: REQUIRE_REVIEW
  evidenceRefs: []
  reviewerRole: privacy_legal
minimization:
  selectedApproach: "Aggregate in approved environment"
  rejectedApproach: "Export full customer records"
  rationale: "Mục đích không cần danh tính, địa chỉ, nội dung cá nhân"
recipients:
  - reporting_dashboard
controls:
  requireApprovedPurpose: true
  readOnlyView: delivery_metrics_view
  prohibitRawExport: true
  redactSensitiveLogs: true
  verifyAccessChecks: true
retention:
  outputPolicyRef: DELIVERY_METRICS_RETENTION
  temporaryCopyPolicyRef: REPORT_STAGING_RETENTION
deletion:
  propagationPlanRef: DELIVERY_METRICS_DELETE_FLOW
reviewTriggers:
  - new_purpose
  - new_data_field
  - new_recipient
  - retention_change
approvals:
  businessOwner: PENDING
  privacyLegal: PENDING
  security: PENDING
  releaseGate: BLOCKED
evidenceRefs:
  - DATA_CATALOG_ORDERS
  - DELIVERY_METRICS_DESIGN
  - DELIVERY_METRICS_TEST_PLAN
~~~

Hồ sơ đang có trạng thái IN_REVIEW và releaseGate BLOCKED vì **chưa có kết luận về căn cứ/điều kiện áp dụng và phê duyệt cần thiết**. Việc xuất hiện một policy ref hoặc tên người rà soát trong YAML không có nghĩa hoạt động được phép thực thi.

### Cách diễn giải quyết định sau khi đã hoàn tất đánh giá

Một quyết định chỉ có ý nghĩa vận hành khi nêu rõ kết quả, chẳng hạn: được phép tạo báo cáo tổng hợp từ những trường đã định, trong phạm vi kỳ thống kê được duyệt, chỉ gửi tới dashboard đã chỉ định, cấm xuất hồ sơ thô; trước khi triển khai phải kiểm tra quyền, phân loại output, cấu hình retention và đường xử lý bản tạm. Nếu một điều kiện chưa đạt, release gate phải tiếp tục chặn triển khai.

Với quyết định từ chối, cần nêu yêu cầu nào không có cơ sở phù hợp và phương án được đề xuất thay thế. Ghi “không duyệt vì rủi ro” quá chung chung sẽ không đủ hướng dẫn thiết kế lại.

## 9. Từ decision record tới kiểm soát kỹ thuật

Lý do lớn nhất để chuẩn hóa hồ sơ là **tránh khoảng cách giữa điều được phê duyệt và điều hệ thống thực sự làm**. Sau quyết định, nhóm phát triển phải liên kết từng điều kiện với cấu hình, API, truy vấn, quyền và kiểm tra tương ứng.

| Điều kiện quyết định | Cơ chế thực thi minh họa | Bằng chứng kiểm tra |
| --- | --- | --- |
| Chỉ dùng các trường cần cho báo cáo | View/projection chỉ gồm thời gian và trạng thái | Schema và kiểm thử output |
| Chỉ nhóm phân tích được duyệt sử dụng | Service account riêng và policy theo purpose | Kiểm thử vai trò có/không có quyền |
| Không xuất hồ sơ khách hàng thô | API tổng hợp cố định, quyền export giới hạn | Thử yêu cầu export trái phép |
| Không đưa PII vào log | Event schema và kiểm soát logger/collector | Test marker giả không xuất hiện trong log |
| Bản staging có vòng đời hữu hạn | TTL, cleanup khi thành công/lỗi, sweeper độc lập | Metric bản quá hạn và test crash |
| Xử lý yêu cầu sửa/xóa hợp lệ | Data lineage và luồng xử lý từng consumer | Kết quả đối soát các đích |
| Quyết định hết hiệu lực thì ngừng reuse | Thu hồi quyền, vô hiệu job, chặn request mới | Test trạng thái EXPIRED/REVOKED |

### Mã giả cho cổng kiểm soát mục đích

~~~text
function executeApprovedDataUse(request, principal):
    decision = decisionRegistry.getActive(request.decisionId)

    if decision is null or decision.status != "APPROVED":
        deny("Decision is not active")

    if decision.releaseGate != "PASSED":
        deny("Required controls have not been verified")

    if not policy.canUse(
        principal = principal,
        purpose = decision.proposedPurpose,
        dataset = decision.sourceAssets,
        fields = request.fields,
        recipient = request.recipient,
        scope = request.scope
    ):
        deny("Requested scope exceeds approval")

    result = executeBoundedQuery(
        approvedQueryId = decision.controls.readOnlyView,
        scope = request.scope
    )

    audit.logEvent(
        actorRef = principal.stableReference,
        decisionId = decision.decisionId,
        purposeRef = decision.proposedPurpose,
        action = "AGGREGATE",
        outcome = "ALLOWED"
    )
    return result
~~~

Đây là **mã giả**, không phải hệ thống kiểm soát truy cập hoàn chỉnh. Trong thực tế phải xác thực chủ thể, bảo vệ decision registry khỏi sửa trái phép, kiểm tra thẩm quyền phê duyệt, ràng buộc role và tài sản, giới hạn query, xử lý thay đổi chính sách khi job đang chạy và lưu audit log an toàn. Không nên tin purpose ID hoặc trạng thái APPROVED do client tự gửi.

Một hệ thống có thể được kiểm soát bằng policy-as-code hoặc workflow thủ công tùy quy mô. Điều kiện quan trọng là **truy vết được từ decisionId tới phiên bản chính sách và kết quả xác minh thực tế**.

## 10. Ghi nhận lý do tối thiểu hóa và phân loại

Khi xem một trường dữ liệu, hồ sơ nên thể hiện **vì sao cần** hoặc **vì sao bị loại**, thay vì chỉ liệt kê danh sách.

| Trường đề xuất | Mục đích | Quyết định minh họa | Lý do |
| --- | --- | --- | --- |
| orderId | Xác định đơn trong luồng hỗ trợ | Cho phép trong phạm vi người được giao | Cần tham chiếu đúng giao dịch; phải kiểm tra quyền trên đơn. |
| issueType | Phân luồng lỗi | Cho phép | Hỗ trợ phân loại nhóm xử lý. |
| customerEmail | Liên hệ khi không có kênh sẵn có | Có điều kiện | Chỉ cần trong nhánh phản hồi cụ thể. |
| dateOfBirth | Báo giao hàng chậm thông thường | Từ chối | Chưa có thao tác nghiệp vụ nào cần trường này. |
| identityDocument | Xử lý giao chậm thông thường | Từ chối | Thu thập quá mức; nếu có xác minh đặc biệt phải lập quyết định riêng. |
| requestBody trong log | Chẩn đoán lỗi API | Từ chối ghi mặc định | Có thể chứa nhiều thông tin cá nhân; dùng mã lỗi và correlation ID thay thế. |

Một nhãn phân loại như CONFIDENTIAL không tự chứng minh rằng dữ liệu **cần được thu thập**; nó cho biết mức bảo vệ khi dữ liệu tồn tại. Ngược lại, một trường ít nhạy cảm vẫn có thể không phù hợp với mục đích. Hồ sơ phải ghi cả **tính cần thiết** và **rủi ro/mức bảo vệ**.

Khi masking, bút danh hóa hoặc tổng hợp được chọn, ghi rõ:

- **Biến đổi ở đâu:** tại nguồn, API, pipeline, dashboard hay bản xuất.
- **Còn giữ dữ liệu gốc không:** lưu ở đâu, ai có quyền và retention thế nào.
- **Có thể liên kết lại không:** tồn tại bảng ánh xạ, mã tham chiếu, nguồn phụ hoặc nhóm nhỏ hay không.
- **Nhãn của bản dẫn xuất:** ai đánh giá và điều kiện nào cho phép thay đổi mức phân loại.

Không nên ghi “đã ẩn danh” chỉ vì xóa trường tên hoặc băm ID. Khả năng tái nhận diện cần được đánh giá trong bối cảnh cụ thể và lưu lại cơ sở của kết luận.

## 11. Document decision cho retention, xóa và bản sao

Quyết định lưu giữ cần ghi **mục đích, nghĩa vụ, điều kiện hết hạn, nơi áp dụng và quy trình xử lý ngoại lệ**. Không thể suy ra thời hạn lưu chỉ từ mức phân loại. Dữ liệu ít nhạy cảm không mặc nhiên được giữ vô hạn; dữ liệu nhạy cảm có thể có nghĩa vụ phải giữ một số thông tin trong một khoảng thời gian xác định.

| Thành phần | Điều cần ghi | Ví dụ minh họa |
| --- | --- | --- |
| **Nguồn dữ liệu** | Asset/SoR và dữ liệu thuộc phạm vi | support-tickets-sor |
| **Mục đích lưu giữ** | Xử lý ticket, hỗ trợ khiếu nại hoặc nghĩa vụ hợp lệ | SUPPORT_RESOLUTION |
| **Retention policy** | Tham chiếu chính sách được phê duyệt và điều kiện áp dụng | SUPPORT_RETENTION_POLICY |
| **Sự kiện bắt đầu/kết thúc** | Tạo ticket, đóng ticket, hết thời hạn hoặc yêu cầu hợp lệ | Khi ticket được đóng và hết nghĩa vụ áp dụng |
| **Các bản sao** | Cache, file xuất, staging, log, backup, đối tác | DATA_MAP_SUPPORT_01 |
| **Hành động khi kết thúc** | Xóa, ẩn, giảm chi tiết, ngừng chia sẻ hoặc tiếp tục giữ có căn cứ | Xóa bản staging quá hạn |
| **Bằng chứng** | Job xóa, đối soát, trường hợp lỗi, phạm vi đã xác minh | DELETION_CONTROL_RUN |

Khi có yêu cầu xóa hoặc sửa dữ liệu hợp lệ, hồ sơ quyết định giúp xác định **người chịu trách nhiệm và các hệ thống đích**. SoR có thể là nơi thực hiện thay đổi chính thức nhưng không thể mặc định rằng cache, queue, log, bản xuất, archive và backup tự cập nhật cùng lúc.

Với backup bất biến hoặc audit log cần giữ theo nghĩa vụ, phải ghi cơ chế hết hạn/luân chuyển và kiểm soát khôi phục phù hợp. Nếu có ngoại lệ tiếp tục giữ dữ liệu, lưu **lý do, phạm vi, người phê duyệt, thời điểm rà soát và biện pháp giới hạn sử dụng**, thay vì tuyên bố đã xóa mọi bản sao khi chưa có bằng chứng.

## 12. Quản lý ngoại lệ và thay đổi quyết định

Một hoạt động có thể được duyệt ở thời điểm thiết kế nhưng trở nên không phù hợp khi thêm trường dữ liệu, đổi đối tác hoặc mở rộng mô hình sử dụng. Decision record cần có **sự kiện kích hoạt review** thay vì chỉ dựa vào lịch định kỳ.

Các sự kiện thường cần xem xét:

1. Bổ sung trường hoặc loại dữ liệu nhạy cảm mới.
2. Sử dụng lại dữ liệu cho một mục đích khác.
3. Thêm người nhận, đối tác, công cụ AI hoặc vị trí lưu trữ mới.
4. Mở rộng quyền truy cập, cho phép export hoặc thay đổi cơ chế masking.
5. Tăng thời hạn retention hoặc tạo bản sao lâu dài từ dữ liệu tạm.
6. Phát hiện nguồn dữ liệu có khả năng tái nhận diện cao hơn đánh giá ban đầu.
7. Có thay đổi quy định/hợp đồng/chính sách áp dụng hoặc ý kiến xem xét mới.
8. Xảy ra sự cố bảo mật, không hoàn thành xóa dữ liệu hoặc vi phạm điều kiện phê duyệt.

### Hồ sơ ngoại lệ có thời hạn

Ví dụ đội vận hành cần quyền xem một phần log nhạy cảm để điều tra lỗi production. Hồ sơ ngoại lệ nên ghi:

- Sự cố hoặc yêu cầu cụ thể, tác vụ cần thực hiện.
- Dữ liệu và phạm vi truy cập chính xác; có thể dùng log đã redaction không.
- Người được cấp quyền, người phê duyệt, thời điểm bắt đầu và hết hiệu lực.
- Kiểm soát bù đắp: giới hạn export, ghi nhật ký truy cập, giám sát thao tác.
- Điều kiện đóng ngoại lệ: thu hồi quyền, kiểm tra dữ liệu bản xuất, cập nhật decision record nếu phát hiện nhu cầu lâu dài.

Không nên biến ngoại lệ khẩn cấp thành quyền vĩnh viễn sau khi sự cố kết thúc. Nếu ngoại lệ bị gia hạn nhiều lần, cần đánh giá giải pháp kỹ thuật hoặc quy trình gốc.

### Phiên bản và lịch sử

Không ghi đè toàn bộ một quyết định cũ làm mất lý do lịch sử. Tùy công cụ, có thể lưu phiên bản hoặc bản ghi thay thế có liên kết:

~~~yaml
decisionHistory:
  decisionId: DEC-SUPPORT-LOGGING-001
  revision: 3
  replacesRevision: 2
  changeReason: "Bổ sung người nhận log mới"
  status: IN_REVIEW
  effectiveFrom: null
  reviewRequired:
    - data_owner
    - security
    - privacy_legal_when_applicable
~~~

Phiên bản mới đang IN_REVIEW không tự thay thế quyết định đang có hiệu lực. Cần quy tắc xác định bản hiện hành và cách tạm dừng thay đổi nếu điều kiện chưa đạt.

## 13. Những sai lầm thường gặp

| Sai lầm | Vì sao chưa đủ | Cách cải thiện |
| --- | --- | --- |
| “Có ticket APPROVED là đã tuân thủ.” | Không biết ai duyệt, duyệt nội dung nào, kiểm soát nào đã chạy. | Ghi scope, decision version, approver, bằng chứng triển khai. |
| “Mục đích là để phục vụ kinh doanh.” | Không thể chứng minh từng trường cần thiết. | Mô tả thao tác và đầu ra cụ thể. |
| “Có người đồng ý là đủ trong mọi trường hợp.” | Điều kiện xử lý khác nhau theo khuôn khổ và loại dữ liệu. | Ghi căn cứ/điều kiện thực sự áp dụng và bằng chứng kiểm tra. |
| “Dữ liệu được mã hóa nên có thể chia sẻ rộng.” | Mã hóa không tự mở rộng mục đích hoặc giảm quyền truy cập cần thiết. | Đánh giá riêng mục đích, người nhận, khóa, phân loại và retention. |
| “Đã mask nên là dữ liệu ẩn danh.” | Có thể tái nhận diện qua bảng ánh xạ hoặc dữ liệu khác. | Lưu cơ sở đánh giá, rủi ro còn lại và người phê duyệt. |
| “Chỉ cần ghi quyết định cho database chính.” | Log, cache, export, backup và test có thể chứa bản sao. | Liên kết với data map và kế hoạch xử lý từng đích. |
| “Duyệt một lần là mãi mãi.” | Mục đích, người nhận, công nghệ hoặc nghĩa vụ có thể đổi. | Trạng thái có thời hạn và review trigger. |
| “Lưu cả dữ liệu thật vào ticket để làm chứng.” | Tạo thêm bản sao nhạy cảm với quyền đọc có thể rộng. | Dùng tài sản tham chiếu và dữ liệu giả khi minh họa. |
| “Ghi policy vào YAML thì hệ thống tự tuân theo.” | Tài liệu không tự chặn truy vấn hoặc xóa dữ liệu. | Gắn điều kiện với enforcement, test, metric và kiểm tra định kỳ. |

## 14. Bài tập tình huống: có nên lưu ảnh giấy tờ khách hàng?

Một nhóm hỗ trợ thương mại điện tử muốn yêu cầu tất cả khách hàng tải ảnh giấy tờ tùy thân khi báo lỗi “đơn giao trễ”. Lý do đưa ra là giảm thời gian xác minh, thuận tiện nếu sau này xảy ra tranh chấp. Hiện biểu mẫu đã có mã đơn hàng, phiên đăng nhập và loại sự cố.

### Nhiệm vụ

1. Mô tả **mục đích xử lý hiện tại** và mục đích mà nhóm đang kỳ vọng trong tương lai.
2. Xác định những trường có liên quan và phương án thay thế việc thu thập ảnh giấy tờ.
3. Liệt kê nội dung cần ghi nhận về mức nhạy cảm, căn cứ/điều kiện áp dụng và rủi ro.
4. Đề xuất quyết định có điều kiện hoặc từ chối; chỉ ra vai trò cần tham gia.
5. Giả sử có luồng xác minh đặc biệt được duyệt: cần quản lý file upload tạm, log, bản sao và retention ra sao?

### Gợi ý lời giải

**Bước 1 – Tách hai mục đích.** Mục đích đang xét là nhận diện đúng đơn và xử lý chậm giao. “Có thể xảy ra tranh chấp sau này” cần được mô tả thành tình huống và nghĩa vụ cụ thể, không dùng làm lý do chung để thu thập giấy tờ của toàn bộ khách hàng.

**Bước 2 – Tối thiểu hóa.** Với luồng thông thường, mã đơn và phiên xác thực có thể đủ để xác minh quyền gửi yêu cầu. Nếu cần xác minh bổ sung, thiết kế một nhánh riêng có điều kiện kích hoạt rõ thay vì bắt mọi người tải ảnh.

**Bước 3 – Đánh giá và ghi bằng chứng.** Ảnh giấy tờ có mức nhạy cảm cao theo ngữ cảnh; việc xử lý phải được đánh giá căn cứ/điều kiện phù hợp theo luật và chính sách áp dụng, người truy cập, tác động khi rò rỉ, thời hạn và cơ chế xóa. Decision record phải tham chiếu ý kiến của các vai trò có trách nhiệm.

**Bước 4 – Quyết định minh họa.** Với yêu cầu “thu thập mặc định cho tất cả ticket giao trễ” khi chưa có sự cần thiết được chứng minh, quyết định hợp lý trong tình huống học tập là **từ chối hoặc yêu cầu thiết kế lại**. Data owner và các bộ phận chuyên môn cần xem xét đề xuất về một luồng đặc biệt nếu thực sự có cơ sở.

**Bước 5 – Nếu có luồng được chấp thuận.** File upload phải dùng nơi lưu giới hạn quyền, kênh truyền bảo vệ, tránh log ảnh hoặc tên file chứa PII, kiểm kê bản staging và backup, thiết lập retention/xóa theo mục đích và kiểm tra đường lỗi, crash, restore. Mức phân loại của bản sao phải phản ánh nội dung thực tế; không tự hạ mức vì đã chuyển vào môi trường thử nghiệm.

### Mẫu tóm tắt quyết định bằng ngôn ngữ nghiệp vụ

~~~text
Decision: REJECT_CURRENT_DESIGN
Scope: Biểu mẫu báo giao hàng trễ thông thường
Reason: Không chứng minh được ảnh giấy tờ là dữ liệu cần thiết.
Alternative: Dùng mã đơn + phiên đã xác thực; xác minh bổ sung theo
             tình huống có quy trình và đánh giá riêng.
Owner: Data owner của nghiệp vụ hỗ trợ
Required review: Privacy/legal và security khi đề xuất luồng mới
Implementation: Loại trường upload khỏi form và API thông thường.
Verification: Test request có trường thừa bị từ chối; log không
              ghi ảnh hoặc body chứa nội dung nhạy cảm.
Review trigger: Thay đổi mục đích, nghĩa vụ hoặc quy trình xác minh.
~~~

Đây là bài tập mô phỏng; tên vai trò và kết luận phải được xác định lại theo hệ thống và các quy định thật khi áp dụng.

## 15. Checklist tự đánh giá

- Quyết định có **định danh, phiên bản, phạm vi, trạng thái và thời điểm** rõ ràng?
- Mục đích xử lý được mô tả bằng **kết quả cụ thể**, phân biệt mục đích ban đầu và mục đích mới?
- Có ghi **căn cứ/điều kiện áp dụng và bằng chứng đánh giá**, không chỉ tên căn cứ chung chung?
- Từng trường hoặc nhóm dữ liệu được giải thích **sự cần thiết**, có xét phương án dùng ít dữ liệu hơn?
- Phân loại có dựa trên **nội dung, tác động và khả năng liên kết**, bao gồm dữ liệu phát sinh?
- Người nhận, hệ thống, môi trường, quyền truy cập, masking và logging có được giới hạn rõ?
- Retention, xóa, backup, file xuất và dữ liệu kiểm thử có **owner, chính sách và đường xử lý**?
- Có **người đề xuất, reviewer, approver** đúng thẩm quyền cùng điều kiện phê duyệt?
- Có tham chiếu tới **cấu hình, code, schema, kiểm thử hoặc số liệu** xác minh việc thực hiện?
- Khi mục đích, trường, đối tác hoặc nghĩa vụ thay đổi, có **trigger rà soát, thu hồi và lịch sử phiên bản**?
- Hồ sơ ra quyết định có được bảo vệ và tối thiểu hóa, tránh chứa dữ liệu cá nhân/bí mật thật?

**Kết quả học tập mong đợi:** người học có thể lập một decision record tự giải thích cho hoạt động thu thập, phân loại, sử dụng lại hoặc chia sẻ dữ liệu; phân biệt mục đích với căn cứ xử lý và bằng chứng đánh giá; ghi nhận trách nhiệm, phương án tối thiểu hóa, mức bảo vệ, retention và xóa; sau đó ánh xạ quyết định thành kiểm soát kỹ thuật có thể kiểm chứng và cơ chế rà soát xuyên suốt vòng đời dữ liệu.
