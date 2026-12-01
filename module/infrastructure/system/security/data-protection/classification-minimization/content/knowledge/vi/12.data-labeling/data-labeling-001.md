# Label vocabulary – Bộ từ vựng nhãn dữ liệu

**Label vocabulary (bộ từ vựng nhãn)** là tập hợp **thuật ngữ, mã định danh, định nghĩa và quy tắc sử dụng nhãn** đã được tổ chức thống nhất. Nhãn dùng để mô tả một đặc tính của dữ liệu, chẳng hạn mức nhạy cảm, nhóm thông tin, mục đích sử dụng, điều kiện chia sẻ hoặc tình trạng đã được đánh giá. Bộ từ vựng tốt giúp các nhóm phát triển, bảo mật, vận hành, quản trị dữ liệu và đối tác trao đổi thông tin bằng những khái niệm có nghĩa rõ ràng, thay vì mỗi nơi tự đặt tên riêng.

Ví dụ, nhóm ứng dụng gắn trường email là CONFIDENTIAL, công cụ quản lý tài liệu gọi nó là SENSITIVE, còn dashboard xuất khẩu dữ liệu lại ghi PRIVATE. Nếu không có từ vựng và quy tắc ánh xạ chung, tổ chức khó biết đây là ba mức khác nhau hay ba cách gọi cho cùng một mức. Hệ quả có thể là quyền truy cập, masking và chính sách chia sẻ không nhất quán.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, Label vocabulary hỗ trợ thiết kế chính sách từ **kiểm kê, phân loại dữ liệu, xác định mục đích và phạm vi chia sẻ** đến thực thi các biện pháp **hạn chế thu thập, masking, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử**. Nhãn không thay thế những quyết định này: nó là ngôn ngữ chuẩn để mô tả và truyền đạt quyết định tới các hệ thống thực thi.

## 1. Vì sao cần một bộ từ vựng nhãn thống nhất?

Một hệ thống có thể lưu dữ liệu ở database, object storage, hệ thống ticket, cache, data warehouse, file xuất, log và kho backup. Các hệ thống có thể dùng từ ngữ và kiểu dữ liệu khác nhau để đánh dấu nhãn. Nếu không có định nghĩa chuẩn, một tài sản được coi là “mật” tại nguồn có thể biến thành “nội bộ” khi được xuất thành CSV chỉ vì bộ công cụ nhận nhãn không nhận ra mã nguồn.

Label vocabulary giải quyết những vấn đề sau:

1. **Giảm mơ hồ:** phân biệt nhãn thực sự có nghĩa gì và trường hợp nào được áp dụng.
2. **Đảm bảo tính nhất quán:** cùng một giá trị chuẩn được hiểu giống nhau ở API, catalog, kho dữ liệu và chính sách.
3. **Hỗ trợ tự động hóa:** hệ thống có thể xác thực mã nhãn, từ chối mã lạ và liên kết nhãn với bộ quy tắc truy cập.
4. **Hỗ trợ giải trình:** mỗi nhãn có chủ sở hữu, phiên bản chính sách, lý do gán và lịch sử thay đổi.
5. **Giảm rủi ro do bản sao:** nhãn phù hợp được truyền tới file xuất, bảng dẫn xuất, log hay tài sản mới.
6. **Hỗ trợ phân tích khoảng trống:** nhận diện asset không có nhãn, nhãn cũ, nhãn mâu thuẫn hoặc đối tượng chưa qua review.

**Một nhãn là metadata, không phải bản thân biện pháp bảo vệ.** Việc ghi label=RESTRICTED trong YAML không tự mã hóa dữ liệu, đóng quyền export hoặc xóa file quá hạn. Giá trị của bộ từ vựng xuất hiện khi tổ chức định nghĩa được cách kiểm tra và thực thi những quyết định gắn với nhãn.

## 2. Phân biệt các trục nhãn: không trộn mọi ý nghĩa vào một trường

Nhiều hệ thống dùng một trường tên label để chỉ những khái niệm hoàn toàn khác nhau. Một bản ghi có thể vừa chứa contact data, vừa ở mức CONFIDENTIAL, vừa được xử lý để giao hàng. Đây **không phải ba mức của một thang phân loại**.

| Trục nhãn | Câu hỏi trả lời | Giá trị tham khảo | Vai trò |
| --- | --- | --- | --- |
| **Sensitivity / confidentiality** | Tiết lộ hoặc sử dụng sai dữ liệu có tác động thế nào? | PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED | Chọn mức bảo vệ và giới hạn đọc/chia sẻ. |
| **Data category** | Dữ liệu thuộc nhóm nội dung nào? | CONTACT_DATA, IDENTITY_DATA, FINANCIAL_DATA, AUTH_SECRET, FREE_TEXT | Hỗ trợ kiểm kê, phát hiện và quy tắc xử lý theo loại. |
| **Processing purpose** | Dữ liệu được dùng để thực hiện mục tiêu nào? | ORDER_FULFILLMENT, SUPPORT_RESPONSE, SECURITY_INVESTIGATION | Giới hạn sử dụng và chứng minh tính cần thiết. |
| **Handling restriction** | Có ràng buộc xử lý bổ sung nào? | NO_EXTERNAL_SHARE, EXPORT_REVIEW_REQUIRED | Định nghĩa những điều kiện riêng, không thay mức nhạy cảm. |
| **Review state** | Nhãn đã được đánh giá/phê duyệt đến đâu? | PENDING_REVIEW, APPROVED, EXPIRED | Trạng thái quy trình, không phải cấp nhạy cảm. |
| **Origin / evidence** | Nhãn đến từ đâu và độ chắc chắn ra sao? | AUTO_DETECTED, OWNER_ASSIGNED, REVIEWER_APPROVED | Phân biệt tín hiệu tự động với quyết định đã xác nhận. |

Ví dụ metadata của một trường email có thể biểu diễn:

~~~json
{
  "field": "contactEmail",
  "sensitivity": "CONFIDENTIAL",
  "categories": ["CONTACT_DATA", "PERSONAL_DATA"],
  "allowedPurposeRefs": ["SUPPORT_RESPONSE"],
  "reviewStatus": "APPROVED",
  "origin": "DATA_OWNER_REVIEWED"
}
~~~

Những giá trị trên chỉ mang tính minh họa. Các nhãn phải được xác định theo chính sách thực tế, và trường allowedPurposeRefs cần được liên kết với **quyền thực thi có thể kiểm chứng**, không chỉ là danh sách dùng để hiển thị.

### Ba nhầm lẫn cần tránh

- **CONTACT_DATA không phải một mức bảo mật:** loại dữ liệu mô tả nội dung; mức nhạy cảm cần xét thêm đối tượng, phạm vi công bố và ngữ cảnh.
- **PENDING_REVIEW không phải mức thấp nhất:** nó báo chưa đủ cơ sở phê duyệt, nên các hoạt động chia sẻ phải được xử lý thận trọng.
- **RESTRICTED không phải mục đích sử dụng:** dữ liệu dù được bảo vệ ở mức cao vẫn có thể bị dùng sai mục đích nếu hệ thống không kiểm tra quyền xử lý.

## 3. Từ vựng nhãn nhạy cảm bốn mức – một ví dụ chuẩn hóa

Tổ chức có thể có ba, bốn hoặc nhiều mức. Bộ từ vựng sau chỉ nhằm minh họa cách đặt mã và mô tả, **không phải quy định bắt buộc**.

| Canonical ID | Tên hiển thị | Định nghĩa ngắn | Ví dụ | Lưu ý |
| --- | --- | --- | --- | --- |
| **PUBLIC** | Công khai | Đã được chấp thuận công bố đối với nội dung và phiên bản cụ thể. | FAQ đã xuất bản, tài liệu công khai được duyệt. | Vẫn cần bảo vệ toàn vẹn và quyền sửa. |
| **INTERNAL** | Nội bộ | Không dành cho công chúng; chỉ dùng trong phạm vi nội bộ có nhu cầu hợp lệ. | Hướng dẫn vận hành, thông tin quy trình thường. | Không có nghĩa mọi nhân viên đều được truy cập. |
| **CONFIDENTIAL** | Mật | Tiết lộ hoặc sử dụng sai có thể gây tác động đáng kể. | Hồ sơ hỗ trợ chứa dữ liệu cá nhân, thông tin kinh doanh chưa công bố. | Giới hạn theo vai trò và mục đích; bảo vệ cả bản sao. |
| **RESTRICTED** | Hạn chế nghiêm ngặt | Tiết lộ hoặc lạm dụng có thể gây hậu quả đặc biệt nghiêm trọng. | Khóa bí mật production, một số hồ sơ định danh rất nhạy cảm. | Quyền và đường chia sẻ rất hạn chế, kiểm soát đặc biệt. |

Mỗi định nghĩa cần có **tiêu chí ranh giới**: khi nào một đối tượng chuyển từ INTERNAL sang CONFIDENTIAL, khi nào cần RESTRICTED, ai có quyền quyết định trường hợp chưa rõ. Nên có cả ví dụ phù hợp và ví dụ **không phù hợp** để tránh gắn nhãn quá mức hoặc quá thấp.

Một số chính sách còn đánh giá riêng **integrity** và **availability**. Chẳng hạn tài liệu PUBLIC vẫn có thể yêu cầu tính toàn vẹn cao; hệ thống tính tiền cần độ chính xác cao dù một phần thông tin được hiển thị cho khách. Không nên ép cả bí mật, toàn vẹn và sẵn sàng thành một thang duy nhất nếu như vậy làm mất ý nghĩa kiểm soát.

## 4. Từ vựng data category: đặt tên theo đặc tính nội dung

Data category mô tả **dữ liệu là gì**, hỗ trợ người kiểm kê, bộ phát hiện và người quyết định mục đích chọn đúng quy tắc. Một trường có thể thuộc nhiều category.

| Canonical ID tham khảo | Phạm vi | Ví dụ trường hoặc tài liệu | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **CONTACT_DATA** | Kênh dùng để liên hệ | Email, số điện thoại, địa chỉ bưu chính | Mục đích liên lạc, người nhận, thay đổi kênh. |
| **IDENTITY_DATA** | Thuộc tính xác định hoặc liên kết danh tính | Tên, accountId, số định danh theo ngữ cảnh | Khả năng nhận diện và liên kết với hệ thống khác. |
| **AUTH_SECRET** | Bí mật dùng xác thực/ủy quyền | Mật khẩu, access token, API key | Tránh ghi vào log, hạn chế xuất; xử lý sự cố nếu lộ. |
| **FINANCIAL_DATA** | Thông tin giao dịch hoặc tài chính | Giá trị thanh toán, tài khoản, chứng từ | Loại dữ liệu, nghĩa vụ và mức chi tiết. |
| **TRANSACTION_DATA** | Dữ liệu nghiệp vụ của giao dịch | Mã đơn, trạng thái, lịch sử xử lý | Có thể liên kết với cá nhân dù không chứa tên. |
| **LOCATION_DATA** | Thông tin vị trí | Tọa độ, địa chỉ hoặc khu vực di chuyển | Độ chính xác, lịch sử và khả năng suy luận. |
| **FREE_TEXT** | Văn bản do người dùng hoặc nhân viên nhập | Mô tả ticket, ghi chú, hội thoại | Có thể chứa nhiều nhóm dữ liệu bất ngờ. |
| **DOCUMENT_ATTACHMENT** | Tài liệu được đính kèm | PDF, ảnh, file nén, bảng tính | Cần kiểm tra nội dung, quyền, thành phần nhúng. |
| **AUDIT_EVENT** | Sự kiện phục vụ truy vết | Actor ref, hành động, kết quả, thời gian | Tính toàn vẹn, quyền đọc, retention. |
| **OPERATIONS_TELEMETRY** | Dữ liệu vận hành và hiệu năng | Duration, error code, trace metadata | Tránh copy payload, token hoặc định danh không cần thiết. |

Không nên diễn giải category như một danh sách đầy đủ mọi trường hợp pháp lý. Tên category kỹ thuật và khái niệm pháp lý có thể không trùng hoàn toàn. Nếu cần nhóm đặc biệt theo quy định áp dụng, định nghĩa phải được người có trách nhiệm rà soát và liên kết với khuôn khổ tương ứng.

### Multi-label là bình thường

Trường contactEmail có thể mang CONTACT_DATA và IDENTITY_DATA vì được dùng để liên hệ lẫn đăng nhập. Một ticket dạng FREE_TEXT có thể chứa CONTACT_DATA, FINANCIAL_DATA hoặc AUTH_SECRET do người dùng nhập vào. Vì thế **category có thể là tập nhiều giá trị**; mức nhạy cảm vẫn được đánh giá theo nội dung thực và các rủi ro kết hợp.

Khi chưa biết nội dung, dùng trạng thái chờ kiểm tra. Không đặt category NONE chỉ vì detector không tìm thấy pattern: kết quả âm tính có thể do file scan, ngôn ngữ, lỗi parser hoặc quy tắc phát hiện thiếu.

## 5. Quy tắc đặt mã: canonical ID, display name và alias

Một bộ từ vựng ổn định cần tách **mã dành cho máy** khỏi **tên hiển thị cho người dùng**.

| Thành phần | Ví dụ | Nguyên tắc |
| --- | --- | --- |
| **Canonical ID** | CONFIDENTIAL | Mã ổn định, duy nhất trong namespace, không phụ thuộc ngôn ngữ hiển thị. |
| **Display name tiếng Việt** | Mật | Có thể bản địa hóa và diễn giải dễ hiểu. |
| **Display name tiếng Anh** | Confidential | Phục vụ nhóm và công cụ đa ngôn ngữ. |
| **Description** | Tiết lộ trái phép có tác động đáng kể | Định nghĩa có điều kiện áp dụng và ví dụ. |
| **Namespace** | sensitivity | Không nhầm CONFIDENTIAL với category hoặc trạng thái. |
| **Alias cũ** | PRIVATE | Chỉ dùng để hỗ trợ chuyển đổi sau khi đã xác minh ý nghĩa cũ. |
| **Version / trạng thái** | v1 / ACTIVE | Cho biết bộ từ vựng nào đang được áp dụng. |
| **Owner** | data-governance | Vai trò duy trì định nghĩa, review và deprecation. |

Khuyến nghị:

1. Dùng ID ngắn, ổn định, không trùng nghĩa; ví dụ ký tự in hoa và dấu gạch dưới theo quy ước.
2. Không đưa nghĩa pháp lý cụ thể vào tên khi chưa được xác định; mô tả cần theo chính sách.
3. **Không tái sử dụng ID cũ cho ý nghĩa mới.** Nếu thay đổi làm khác điều kiện áp dụng, cần phiên bản hoặc mã mới và kế hoạch migration.
4. Tránh sử dụng trực tiếp tên hiển thị được dịch như giá trị so sánh trong code.
5. Alias phải có **ánh xạ rõ ràng và thời hạn chuyển đổi**; nếu PRIVATE từng mang hai nghĩa, không tự động map tất cả sang CONFIDENTIAL.
6. Có mô tả trường hợp sử dụng, trường hợp không sử dụng và liên kết tới handling policy.

### Ví dụ lỗi khi không chuẩn hóa

Một API trả về:

~~~json
{
  "classification": "Mật"
}
~~~

Ứng dụng nhận dữ liệu từ nước khác chỉ hiểu giá trị PRIVATE hoặc CONFIDENTIAL. Khi không nhận ra chuỗi “Mật”, nó có thể bỏ qua quy tắc chia sẻ. Hợp đồng API nên dùng **mã canonical có kiểm tra schema**, chẳng hạn:

~~~json
{
  "classification": "CONFIDENTIAL",
  "vocabularyVersion": "DATA_LABELS_V1"
}
~~~

Giao diện có thể hiển thị “Mật”, “Confidential” hoặc tên khác theo ngôn ngữ, nhưng quyết định phân quyền không được phụ thuộc vào chuỗi bản địa hóa.

## 6. Mô hình metadata cho một nhãn chuẩn

Một vocabulary entry cần đủ thông tin để người dùng hiểu nhãn và hệ thống sử dụng được. Ví dụ cấu trúc YAML logic:

~~~yaml
vocabulary:
  id: DATA_LABELS
  version: "1.0"
  ownerRole: data_governance
  namespaces:
    sensitivity:
      cardinality: ONE
      values:
        - id: PUBLIC
          displayNameVi: "Công khai"
          definition: "Nội dung đã được duyệt để công bố"
          handlingPolicyRef: PUBLIC_HANDLING
        - id: INTERNAL
          displayNameVi: "Nội bộ"
          definition: "Giới hạn trong phạm vi công việc nội bộ"
          handlingPolicyRef: INTERNAL_HANDLING
        - id: CONFIDENTIAL
          displayNameVi: "Mật"
          definition: "Tiết lộ có thể gây tác động đáng kể"
          handlingPolicyRef: CONFIDENTIAL_HANDLING
        - id: RESTRICTED
          displayNameVi: "Hạn chế nghiêm ngặt"
          definition: "Tiết lộ có thể gây hậu quả rất nghiêm trọng"
          handlingPolicyRef: RESTRICTED_HANDLING
    categories:
      cardinality: MANY
      values:
        - CONTACT_DATA
        - IDENTITY_DATA
        - AUTH_SECRET
        - FINANCIAL_DATA
        - FREE_TEXT
    reviewState:
      cardinality: ONE
      values:
        - PENDING_REVIEW
        - APPROVED
        - EXPIRED
  compatibility:
    unknownSensitivity: DENY_HIGH_RISK_SHARING
    aliasesRequireExplicitMapping: true
    downgradeRequiresReview: true
~~~

Đây là **mẫu mô tả** để thiết kế policy registry hoặc data catalog; không phải cấu hình sẽ được mọi sản phẩm hiểu và áp dụng tự động. Mỗi tổ chức cần định nghĩa cách ánh xạ tới policy engine, schema validator, storage metadata và audit. Cũng cần tránh coi cách viết ONE/MANY trong YAML ví dụ là một tiêu chuẩn kỹ thuật độc lập.

## 7. Gán nhãn cho tài sản, trường và bản sao

Nhãn có thể gắn ở cấp repository, bucket, database, bảng, cột, tài liệu, file, event hoặc bản ghi. Cấp gắn nhãn phải tương ứng với **đường truy cập thực tế** và khả năng áp dụng kiểm soát ở cấp đó.

| Đơn vị được gắn | Ví dụ | Cách dùng và giới hạn |
| --- | --- | --- |
| **Repository/bucket** | support-attachments | Là baseline cho cả vùng; một file có thể đòi hỏi mức cao hơn. |
| **Bảng/dataset** | support_tickets | Giúp quản lý truy cập ở cấp tập; không thay thế nhãn cấp trường nếu có nhiều mức. |
| **Trường/cột** | contactEmail | Có thể giới hạn/masking riêng nếu hạ tầng hỗ trợ enforcement ở cấp trường. |
| **Document/file** | scan-identity-doc | Phân loại theo nội dung và phiên bản, kể cả file nhúng. |
| **Event/payload** | OrderStatusChanged | Chỉ công bố các trường cần cho consumer; kiểm tra có token/PII hay không. |
| **Dẫn xuất/export** | support-summary.csv | Phải được đánh giá theo nội dung kết quả, không mặc nhiên kế thừa mức thấp. |
| **Log/trace** | audit event hoặc error log | Có thể chứa định danh hoặc bí mật; bảo vệ theo nội dung thực. |

### Quy tắc kế thừa thận trọng

Giả sử bảng ticket có issueType mức INTERNAL, contactEmail mức CONFIDENTIAL và file identityDocument mức RESTRICTED.

- **Bản sao nguyên bảng:** cần mức bảo vệ đủ cho trường nhạy cảm nhất mà tài khoản đọc được.
- **API chỉ trả issueType:** có thể đánh giá output riêng, nhưng phải xét khả năng liên kết qua ticketId và nguồn bên ngoài.
- **Cache chứa toàn bộ hồ sơ:** không được coi là INTERNAL chỉ vì là cache ngắn hạn.
- **Tài liệu đã che thông tin:** phải đánh giá nội dung còn lại, khả năng nhận diện và nơi giữ bản gốc/bảng ánh xạ trước khi cân nhắc hạ nhãn.
- **Dataset ghép nhiều nguồn:** có thể có rủi ro lớn hơn từng nguồn, nên cần review nhãn cuối cùng.

Nếu tổ chức thiết kế một thứ tự nhạy cảm PUBLIC → INTERNAL → CONFIDENTIAL → RESTRICTED, quy tắc bảo vệ ở cấp tập có thể bắt đầu từ **mức cao nhất của nội dung có thể truy cập**. Đây không phải thuật toán đầy đủ để phân loại mọi bản biến đổi; một phép tổng hợp hoặc kết hợp vẫn đòi hỏi đánh giá ngữ cảnh.

### Khi nhãn mâu thuẫn

Ví dụ file do data owner đánh CONFIDENTIAL nhưng pipeline phát hiện token có thể đang còn hiệu lực. Không được tự chọn mức thấp để giúp luồng chạy tiếp. Nên giữ biện pháp bảo vệ thận trọng, gắn trạng thái cần review, báo người có thẩm quyền và cân nhắc quy trình sự cố nếu phát hiện bí mật thật.

## 8. Label vocabulary và policy enforcement

Nhãn phải được nối với quyết định **ai được làm gì**, nhưng không nên lấy riêng nhãn để quyết định toàn bộ quyền sử dụng. Một tài liệu CONFIDENTIAL có thể được nhân viên hỗ trợ đọc để giải quyết ticket, song không được tự dùng để quảng cáo hoặc gửi ra công cụ AI ngoài phạm vi.

| Nhãn hoặc thuộc tính | Ý nghĩa đối với policy | Ví dụ |
| --- | --- | --- |
| sensitivity=PUBLIC | Có thể công bố nội dung đã duyệt, vẫn bảo vệ quyền sửa và tính toàn vẹn | FAQ phát hành chính thức |
| sensitivity=CONFIDENTIAL | Hạn chế đọc, tìm kiếm và export theo role, scope, purpose | Ticket có email, nội dung riêng tư |
| sensitivity=RESTRICTED | Kiểm soát đặc biệt, thu hẹp người nhận và giám sát truy cập | Khóa bí mật hoặc tài liệu định danh nhạy cảm |
| category=AUTH_SECRET | Không đưa bí mật vào log, URL, ticket hoặc file test | Access token production |
| category=CONTACT_DATA | Kiểm tra mục đích liên hệ và danh sách người nhận | Email/điện thoại phục vụ thông báo |
| purpose=DELIVERY_CONTACT | Chỉ những trường cần giao nhận được truy cập | Số điện thoại người nhận đang được giao đơn |
| reviewState=PENDING_REVIEW | Không mở rộng quyền truy cập/chia sẻ do chưa có kết luận | File đính kèm chưa đọc hết nội dung |

**Thứ tự kiểm tra hợp lý:** xác thực người dùng hoặc service → giải quyết policy đã phê duyệt → kiểm tra nhãn, purpose, tài nguyên, hành động, recipient và phạm vi → trả trường phù hợp → ghi sự kiện kiểm toán an toàn.

~~~mermaid
flowchart TD
    A["Yêu cầu đọc / export dữ liệu"] --> B["Xác thực chủ thể và ngữ cảnh mục đích"]
    B --> C["Lấy nhãn chuẩn + phiên bản từ catalog"]
    C --> D["Kiểm tra mã, trạng thái review và policy"]
    D --> E{"Đã phê duyệt và đủ quyền?"}
    E -->|Không| X["Từ chối / chuyển review"]
    E -->|Có| F["Giới hạn trường, bản ghi và người nhận"]
    F --> G["Masking / biến đổi nếu cần"]
    G --> H["Trả dữ liệu và ghi audit metadata an toàn"]
    H --> I["Theo dõi bản sao, retention và xóa"]
~~~

Ma trận xử lý theo nhãn phải được quản trị như chính sách độc lập và có phiên bản; việc thay đổi từ vựng không nên tự động nới quyền. Nếu một connector không hiểu nhãn hoặc nhận mã lạ, hành vi an toàn là **không tự hạ nhãn và không mở rộng chia sẻ** cho đến khi có ánh xạ được phê duyệt.

## 9. Gắn nhãn với data inventory và mục đích xử lý

Một bản ghi catalog có thể mô tả nhiều trục nhãn nhưng cần giữ rõ **dữ liệu nguồn, phạm vi và người chịu trách nhiệm**.

~~~yaml
asset:
  assetId: support-tickets
  sourceSystem: support-service
  dataOwner: support_operations
  technicalOwner: support_platform
  environment: production
  vocabularyRef: DATA_LABELS@1.0
  sensitivity: CONFIDENTIAL
  reviewState: APPROVED
  purposeRefs:
    - SUPPORT_RESPONSE
  categories:
    - FREE_TEXT
    - CONTACT_DATA
  fields:
    issueType:
      sensitivity: INTERNAL
      categories: [TRANSACTION_DATA]
    contactEmail:
      sensitivity: CONFIDENTIAL
      categories: [CONTACT_DATA, IDENTITY_DATA]
    customerMessage:
      sensitivity: CONFIDENTIAL
      categories: [FREE_TEXT]
  retentionPolicyRef: SUPPORT_TICKET_RETENTION
  sharingPolicyRef: SUPPORT_DATA_SHARING
  reviewTriggers:
    - new_data_field
    - new_purpose
    - new_recipient
    - data_combination
    - access_boundary_change
~~~

Trong ví dụ, nhãn cấp bảng và trường thống nhất khi mọi trường đã được đánh giá. Nếu một trường mới có dữ liệu RESTRICTED nhưng API vẫn dùng quyền đọc toàn bảng, cấu hình cần được cập nhật trước khi mở truy cập. Catalog nên tham chiếu tới **quyết định phân loại và kết quả kiểm tra**, không chỉ chứa các chuỗi nhãn.

### Nhãn có thay thế được mục đích xử lý?

Không. Một tập dữ liệu CONFIDENTIAL có thể được dùng cho SUPPORT_RESPONSE và có thể không phù hợp cho MARKETING. Việc một người có quyền đọc dữ liệu nhạy cảm để làm hỗ trợ không suy ra họ có quyền tái sử dụng cho mọi mục đích. Bộ từ vựng cần cho phép thể hiện **trục purpose riêng biệt** và liên kết với kết luận xử lý/điều kiện áp dụng.

### Nhãn có quyết định retention không?

Không. Nhãn có thể làm tăng yêu cầu bảo vệ khi lưu, nhưng **thời gian giữ dữ liệu** phụ thuộc mục đích, nghĩa vụ và chính sách cụ thể. Có thể có dữ liệu công khai không cần giữ lâu và hồ sơ mật phải giữ theo nghĩa vụ trong một khoảng thời gian được phê duyệt. Retention cần được gắn qua policyRef, không suy từ một enum nhạy cảm.

## 10. Chuẩn hóa nhãn trên API, event và file export

Những vị trí truyền dữ liệu cần thống nhất mã và cách xử lý phiên bản.

### Ví dụ schema sự kiện có nhãn

~~~json
{
  "eventType": "SupportTicketCreated",
  "eventId": "evt-742",
  "vocabularyRef": "DATA_LABELS@1.0",
  "metadata": {
    "sensitivity": "CONFIDENTIAL",
    "categories": ["FREE_TEXT"],
    "purposeRef": "SUPPORT_RESPONSE"
  },
  "payload": {
    "ticketRef": "T-91",
    "issueType": "DELIVERY_DELAY"
  }
}
~~~

Event được thiết kế để truyền **ít trường cần thiết**; nhãn phải được xác định theo nội dung mà consumer thực sự nhận, không chỉ theo tên event. Nếu một service thêm email hoặc nội dung khách hàng vào payload, cần đánh giá lại schema và quyền các consumer.

### Ví dụ kiểm tra mã nhãn

~~~text
function validateLabelMetadata(metadata, registry):
    vocabulary = registry.resolve(metadata.vocabularyRef)
    if vocabulary is null or not vocabulary.active:
        reject("Unknown vocabulary version")

    if not vocabulary.sensitivity.contains(metadata.sensitivity):
        reject("Unknown sensitivity label")

    for category in metadata.categories:
        if not vocabulary.categories.contains(category):
            reject("Unknown data category")

    if metadata.reviewState != "APPROVED":
        denyHighRiskSharing()

    return validatedCanonicalMetadata(metadata)
~~~

Đây là mã giả kiểm tra schema, **chưa phải toàn bộ hệ thống phân quyền**. Một client không được tự đánh dấu APPROVED hoặc tự thay sensitivity để có thêm quyền: server phải lấy nhãn được quản trị từ nguồn đáng tin cậy, kiểm tra actor, purpose, phạm vi tài nguyên và người nhận trước khi cho truy cập.

### Metadata trên file và object storage

Nhãn có thể được lưu trong data catalog, metadata object, cơ chế tag riêng của nền tảng hoặc sidecar được quản lý. Phải kiểm tra:

- Công cụ sao chép hoặc export có **giữ lại nhãn hay không**.
- Khi chuyển từ object storage sang ZIP/CSV/email, nhãn có **bị mất hoặc đổi nghĩa** không.
- Có thể **giả mạo hoặc tự sửa tag** khi chưa được ủy quyền hay không.
- Cơ chế **enforcement** có đọc nhãn từ nguồn tin cậy và xử lý đúng phiên bản không.
- Metadata label có làm lộ **tên tài liệu, chủ thể hoặc thông tin nội bộ** khi bị công bố không.

Nếu hệ thống đích không hỗ trợ metadata nhãn, cần một **mapping có kiểm soát hoặc biện pháp bảo vệ mặc định phù hợp**, không tự bỏ nhãn rồi coi file là công khai.

## 11. Quản lý synonym, label drift và phiên bản

Những từ như PRIVATE, SENSITIVE, PROTECTED, SECRET hoặc INTERNAL_ONLY có thể xuất hiện ở các công cụ cũ. Không thể tự khẳng định chúng tương đương chỉ dựa vào tên.

| Tình huống | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Hệ thống A dùng PRIVATE, B dùng CONFIDENTIAL | Nghĩa và mức bảo vệ có thể khác | Đọc định nghĩa nguồn, lập bảng mapping được phê duyệt. |
| Bộ từ vựng đổi tên tiếng Việt | Code dựa trên tên hiển thị bị lỗi | Giữ canonical ID ổn định, chỉ đổi display name. |
| Thêm một mức nhạy cảm mới | Consumer cũ không nhận mã | Version schema, mặc định không nới quyền, kế hoạch nâng cấp. |
| Một label cũ bị ngừng dùng | Tài sản vẫn lưu label deprecated | Gắn cảnh báo, thời hạn migration và quy tắc chuyển đổi rõ. |
| Công cụ quét tự gắn label khi chưa review | Nhãn máy bị hiểu là quyết định cuối | Phân biệt origin, confidence và review state. |
| Nhãn không theo bản sao/export | File thoát khỏi phạm vi kiểm soát | Kiểm tra propagation, áp dụng mapping hoặc cô lập bản xuất. |
| Một team tạo nhãn tùy ý | Taxonomy phình to, khó tự động hóa | Quy trình đề xuất nhãn mới, kiểm tra trùng nghĩa và owner. |

**Label drift** xảy ra khi cách gắn nhãn trên thực tế dần khác định nghĩa hoặc chính sách. Ví dụ một nhóm gắn mọi báo cáo INTERNAL vì tiện chia sẻ, trong khi báo cáo chứa email và dữ liệu khách hàng. Drift có thể được phát hiện bằng so sánh catalog với kết quả quét nội dung, chính sách truy cập và các quyết định phê duyệt.

### Quy trình thay đổi bộ từ vựng

1. Ghi yêu cầu đổi tên, thêm, gộp, tách hoặc ngừng một nhãn.
2. Xác định tài sản, API, event, rule DLP, dashboard, tài liệu và bản xuất đang sử dụng mã liên quan.
3. Đánh giá tác động tới quyền, mục đích, bản sao và nghĩa vụ; ghi lý do nghiệp vụ/bảo mật.
4. Phê duyệt phiên bản mới cùng chính sách mapping và thời hạn chuyển đổi.
5. Cập nhật schema, validator, policy engine và công cụ phát hiện; kiểm tra tương thích trước khi triển khai.
6. Theo dõi mã cũ hoặc không nhận diện được; không dỡ biện pháp bảo vệ trước khi migration hoàn tất.
7. Lưu lịch sử thay đổi và cách khôi phục nếu phát sinh lỗi.

Không nên viết lại âm thầm định nghĩa của CONFIDENTIAL để phù hợp mục tiêu tạm thời. Điều đó khiến các quyết định cũ trở nên khó giải thích hoặc không còn an toàn.

## 12. Gắn nhãn ở các giai đoạn vòng đời dữ liệu

| Giai đoạn | Label vocabulary giúp gì? | Điều phải làm ngoài việc gắn nhãn |
| --- | --- | --- |
| **Thu thập** | Nhận diện CONTACT_DATA, IDENTITY_DATA, AUTH_SECRET và mức dự kiến | Xác minh mục đích; bỏ trường không cần; bảo vệ nhập liệu. |
| **Lưu trữ** | Chọn mức bảo vệ và vùng truy cập phù hợp | Phân quyền, mã hóa khi thích hợp, giám sát thay đổi. |
| **API, event và chia sẻ** | Truyền mã nhãn nhất quán giữa các bên | Giới hạn field, bản ghi, purpose và recipient; kiểm tra quyền. |
| **Masking và hiển thị** | Biết trường nào cần che hoặc không cho xem | Áp dụng phép biến đổi đúng chỗ và bảo vệ dữ liệu gốc. |
| **Log và tracing** | Nhận diện category không nên lọt vào event log | Không ghi token, payload thừa; dùng schema cho phép. |
| **Cache, queue, file tạm** | Truyền nhãn và nhận diện bản sao nhạy cảm | TTL, cleanup, quyền đọc, xử lý retry/DLQ và snapshot. |
| **Data warehouse và phân tích** | Ghi nhãn của dataset dẫn xuất và khả năng liên kết | Tổng hợp tối thiểu, giới hạn export, đánh giá nhóm nhỏ. |
| **Dev/test** | Không tự giảm nhãn khi sao chép từ production | Ưu tiên dữ liệu giả; quản lý ngoại lệ và thời hạn xóa. |
| **Retention và xóa** | Liên kết asset với chính sách vòng đời | Áp dụng theo mục đích/nghĩa vụ; tìm nguồn và bản sao để xử lý. |
| **Backup/restore** | Biết dữ liệu được khôi phục cần mức bảo vệ nào | Kiểm soát restore, quyền đọc, lịch hết hạn và tái áp dụng yêu cầu hợp lệ. |

Ví dụ, một file export gồm contactEmail và nội dung ticket cần được bảo vệ theo nội dung thực. Nếu file được đặt trong thư mục tạm hoặc gửi sang công cụ kiểm thử, nhãn không tự thay đổi. Nếu cần báo cáo số lượng ticket, cách tốt hơn thường là **không đưa email và nội dung gốc vào bản xuất**, thay vì chỉ gắn mức bảo vệ cao cho dữ liệu thừa.

## 13. Vai trò và trách nhiệm quản trị vocabulary

Một label vocabulary dùng được lâu dài cần có người duy trì, quy trình phê duyệt và kênh hỗ trợ các hệ thống tiêu thụ.

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data governance / policy owner** | Duy trì ID, định nghĩa, version, alias và quy trình thay đổi. |
| **Data owner** | Phê duyệt nhãn của tài sản và trường theo nội dung/mục đích thuộc phạm vi quản lý. |
| **Data steward** | Duy trì metadata, trạng thái review, mapping và chất lượng nhãn trong catalog. |
| **Security/privacy reviewer** | Đánh giá mức nhạy cảm, yêu cầu kiểm soát và nghĩa vụ phù hợp với bối cảnh. |
| **Technical owner** | Tích hợp validator, API, storage tags, masking, access policy, log và vòng đời. |
| **Consumer owner** | Bảo đảm bản sao, báo cáo, export và tích hợp hiểu đúng mã nhãn và purpose. |
| **Auditor/control reviewer** | Kiểm tra căn cứ, trạng thái và bằng chứng enforcement theo chính sách. |

Đối với tổ chức nhỏ, một người có thể giữ nhiều vai trò; vẫn cần phân biệt **ai đề xuất, ai có thẩm quyền phê duyệt và ai triển khai**.

### Những thông tin nên ghi trong quyết định gán nhãn

- Asset/field/document hoặc phạm vi bản ghi áp dụng.
- Canonical ID và phiên bản vocabulary/policy.
- Mục đích, danh mục dữ liệu, mức nhạy cảm, giới hạn chia sẻ.
- Lý do dựa trên nội dung và tác động, không dựa riêng vào tên file.
- Nguồn nhãn: máy phát hiện, owner đề xuất, reviewer xác nhận.
- Ngày/phạm vi hiệu lực, người phê duyệt và trạng thái cần rà soát.
- Điều kiện thay đổi: thêm field, mục đích, consumer, địa điểm, bản sao hoặc dữ liệu kết hợp.

Hồ sơ gán nhãn cũng cần được bảo vệ và tối thiểu hóa. Không đính kèm token hoặc hồ sơ khách hàng thật vào ticket phân loại khi chỉ cần mô tả loại dữ liệu và mã tham chiếu.

## 14. Kiểm thử và theo dõi chất lượng bộ từ vựng

| Ca kiểm tra | Kết quả mong đợi |
| --- | --- |
| Gửi nhãn không nằm trong vocabulary | Validator từ chối hoặc đánh dấu cần review; không tự coi là PUBLIC. |
| Thay tên hiển thị từ “Mật” sang “Confidential” | API/policy vẫn dùng canonical ID và hoạt động nhất quán. |
| Dùng alias PRIVATE chưa được mapping | Không tự chuyển sang mức thấp hơn; ghi lỗi cần xử lý. |
| Thêm cột chứa AUTH_SECRET vào bảng INTERNAL | Kích hoạt phân loại lại và không mở quyền xem rộng. |
| Export file từ bucket có nhãn | Nhãn hoặc chính sách tương đương được bảo toàn/áp dụng ở đích. |
| Dataset tổng hợp chỉ còn số lượng | Không tự công bố; kiểm tra khả năng suy luận rồi duyệt mức mới. |
| Nhãn sensitivity đã APPROVED nhưng purpose chưa hợp lệ | Từ chối truy cập ngoài mục đích, không coi nhãn là đủ. |
| Event chứa mã nhãn phiên bản mới mà consumer cũ không hiểu | Không bỏ qua nhãn; hệ thống áp dụng chiến lược tương thích an toàn. |
| Dữ liệu production được sao chép sang test | Không tự hạ nhãn; bảo vệ hoặc ưu tiên thay bằng synthetic data. |
| Thời hạn retention kết thúc | Thực hiện chính sách xóa/giữ có căn cứ, không suy đoán từ nhãn. |
| Scanner phát hiện token trong log | Chặn nguồn phát sinh, đánh giá sự cố và nơi lưu bản sao. |
| Nhãn chỉ do AI/detector gợi ý | Được phân biệt với nhãn đã có reviewer và bằng chứng phê duyệt. |

Các chỉ số quản trị hữu ích: tỷ lệ tài sản có nhãn hợp lệ và owner, số nhãn PENDING_REVIEW, số mã lạ/deprecated, số trường nhạy cảm không được truyền nhãn sang export, tỷ lệ tài sản có nhãn lệch với nội dung, thời gian hoàn tất migration và số policy thực thi chưa nhận diện phiên bản mới.

Không nên tạo một log chứa nguyên dữ liệu nhạy cảm chỉ để thống kê chất lượng phân loại. Số liệu có thể dựa trên mã asset, loại finding, nhãn và trạng thái không chứa payload.

## 15. Tình huống thực hành: đồng bộ từ vựng nhãn giữa ba hệ thống

Một tổ chức có các hệ thống và bộ nhãn riêng:

~~~text
customer-profile:
  contactEmail      -> "PRIVATE"
  mobilePhone       -> "PRIVATE"
  preferredChannel  -> "INTERNAL"

support-service:
  customerMessage   -> "SENSITIVE"
  ticketId          -> "INTERNAL"
  accessToken (log) -> không có nhãn

analytics-platform:
  tickets-export    -> "LOW"
  count-by-month    -> "PUBLIC"

shared vocabulary dự kiến:
  sensitivity = PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED
  categories  = CONTACT_DATA, IDENTITY_DATA, AUTH_SECRET,
                FREE_TEXT, TRANSACTION_DATA
~~~

Nhóm vận hành muốn gộp mọi nhãn cũ vào bộ chuẩn và cho phép chia sẻ dữ liệu giữa ba hệ thống.

### Yêu cầu thực hành

1. Xác định những nhãn cũ **không thể tự ánh xạ** nếu thiếu định nghĩa và bằng chứng.
2. Đề xuất canonical ID, category và review state cho email, phone, nội dung ticket và token.
3. Thiết kế cách xử lý dataset xuất từ support-service sang analytics để giảm dữ liệu.
4. Mô tả điều kiện để báo cáo đếm ticket theo tháng có thể được chia sẻ rộng.
5. Nêu cách xử lý khi consumer không hiểu một nhãn mới và khi phát hiện token trong log.
6. Lập danh sách metadata và ca kiểm tra cần có trước khi chuyển đổi.

### Hướng giải tham khảo

**Bước 1 – Đánh giá alias.** PRIVATE có thể tương đương CONFIDENTIAL trong một hệ thống, nhưng cũng có thể mang nghĩa khác. SENSITIVE chưa cho biết là mức CONFIDENTIAL hay RESTRICTED. LOW không chứng minh bản export ít nhạy cảm. Cần đọc định nghĩa cũ do owner xác nhận; nếu thiếu, gắn PENDING_REVIEW và giữ biện pháp hạn chế thích hợp.

**Bước 2 – Phân loại dữ liệu gốc.** Email và số điện thoại có thể mang CONTACT_DATA, kèm IDENTITY_DATA nếu được dùng nhận diện. customerMessage có FREE_TEXT và có thể chứa nhiều category khác sau kiểm tra. Token là AUTH_SECRET và cần bảo vệ đặc biệt. Mức nhạy cảm cụ thể phải do owner/reviewer quyết định theo chính sách và nội dung thật.

**Bước 3 – Giảm dữ liệu khi export.** Nếu analytics chỉ cần số ticket theo tháng, nên lấy kết quả tổng hợp gồm tháng và số lượng thay vì email, số điện thoại, nội dung ticket hay access token. Bản tổng hợp được đánh giá lại độ nhạy cảm, nhất là với nhóm rất nhỏ và khả năng kết hợp nguồn.

**Bước 4 – Công bố báo cáo.** Giá trị PUBLIC chỉ phù hợp sau khi xác nhận nội dung được phép công bố, không tiết lộ cá nhân hoặc hoạt động không được phép, và có chủ sở hữu phê duyệt. Tên file count-by-month không đủ để coi dữ liệu là PUBLIC.

**Bước 5 – Nhãn không hiểu và bí mật bị lộ.** Consumer gặp mã mới phải áp dụng hành vi không mở rộng quyền và phát cảnh báo cần mapping/upgrade. Token trong log cần ngăn ghi tiếp, xác định bản sao/index, giới hạn truy cập và đánh giá việc thu hồi/đổi bí mật theo quy trình sự cố.

**Bước 6 – Kiểm chứng.** Ghi vocabularyVersion, originalLabel, canonicalLabel, mappingDecisionRef, assetId, owner, reviewStatus, purposeRefs và handlingPolicyRef. Thử các ca mã lạ, alias mơ hồ, đổi ngôn ngữ, phân quyền và export, bản sao test, log, retention và rollback migration.

## 16. Checklist cuối bài

- Tôi có thể giải thích **Label vocabulary** khác **ma trận phân loại** và **cơ chế bảo vệ** như thế nào?
- Bộ từ vựng đã tách **sensitivity, category, purpose, restriction và review state** thay vì gộp một trường?
- Mỗi nhãn có **canonical ID, định nghĩa, ví dụ, owner, phiên bản và quy tắc sử dụng**?
- Có khả năng **hiển thị đa ngôn ngữ** mà không làm đổi mã máy sử dụng?
- Có quy tắc xử lý **nhãn chưa rõ, alias mơ hồ, mã không hợp lệ và nhãn deprecated**?
- Có phân biệt **nhãn đề xuất bởi scanner** và **nhãn đã được người có thẩm quyền phê duyệt**?
- Việc gắn nhãn ở cấp trường, tài sản, file và bản sao có khớp **đường truy cập thực tế**?
- Khi ghép, trích xuất, masking hoặc tổng hợp, có **đánh giá lại mức nhạy cảm và rủi ro liên kết**?
- Mục đích sử dụng và retention được kiểm soát bằng **policy riêng**, không chỉ một nhãn?
- API, event, catalog, storage, log, export và test có **truyền đạt nhãn đúng phiên bản**?
- Khi vocabulary đổi, có **migration plan, thử nghiệm tương thích, rollback và theo dõi drift**?
- Các biện pháp như masking, chặn export, quyền đọc, cleanup và xóa có **bằng chứng thực thi**, chứ không chỉ metadata?

**Kết quả học tập mong đợi:** người học thiết kế được bộ từ vựng nhãn dữ liệu nhất quán, phân biệt rõ cấp nhạy cảm với nhóm dữ liệu và mục đích xử lý, xác định canonical ID và metadata cần thiết, quản trị ánh xạ/phiên bản, đưa nhãn vào data catalog và hợp đồng trao đổi dữ liệu, đồng thời kiểm chứng các kiểm soát về quyền truy cập, masking, chia sẻ, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử.
