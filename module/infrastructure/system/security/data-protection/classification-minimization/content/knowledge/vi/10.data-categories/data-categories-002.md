# Contact data – Dữ liệu liên hệ

**Contact data (dữ liệu liên hệ)** là thông tin được dùng để **liên lạc với một người, tổ chức hoặc đầu mối cụ thể** qua các kênh như email, điện thoại, địa chỉ bưu chính, ứng dụng nhắn tin hoặc kênh liên hệ đã đăng ký. Trong hệ thống nghiệp vụ, nhóm dữ liệu này thường bao gồm cả **điểm liên hệ (contact point)**, **vai trò của đầu mối**, trạng thái xác minh kênh và **tùy chọn liên lạc**. Một trường chỉ nên được thu thập nếu có mục đích xử lý rõ ràng và có cơ sở để chứng minh mức độ cần thiết.

Ví dụ, ứng dụng bán hàng cần thông báo cho khách về trạng thái giao hàng. Nó có thể dùng kênh liên hệ đã được người dùng chọn; nếu cần giao hàng vật lý thì địa chỉ nhận và đôi khi số điện thoại của người nhận có thể cần cho đơn vị giao vận. Tuy nhiên, việc có email, số điện thoại và địa chỉ trong hồ sơ **không đồng nghĩa** mỗi hệ thống, nhân viên hay đối tác đều cần cả ba.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, việc nhận diện đúng contact data giúp **kiểm kê tài sản, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ, tối thiểu hóa** các trường được thu thập. Quyết định ấy tiếp tục chi phối masking, retention, xóa dữ liệu, và cách bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Phạm vi của contact data

Contact data là một **nhóm theo công dụng**: thông tin giúp một bên có thể liên hệ hoặc định tuyến thông tin đến bên khác. Nó có thể thuộc về cá nhân, người đại diện doanh nghiệp, người nhận hàng, đầu mối khẩn cấp hoặc tài khoản vận hành.

| Nhóm | Ví dụ | Mục đích thường gặp | Điểm cần chú ý |
| --- | --- | --- | --- |
| **Email** | Email cá nhân, email công việc, email nhóm hỗ trợ | Thông báo, xác nhận giao dịch, phản hồi ticket | Email thường có thể nhận diện hoặc liên kết tới cá nhân; email nhóm cũng có thể chứa tên người. |
| **Số điện thoại** | Di động, số bàn, số tổng đài | Liên hệ giao nhận, hỗ trợ, xác minh kênh | Số di động có thể được dùng để tìm hoặc liên kết nhiều tài khoản. |
| **Địa chỉ liên hệ** | Địa chỉ giao hàng, nhận thư, địa chỉ lập hóa đơn | Giao nhận, thông báo bằng thư, một số nghĩa vụ giao dịch | Mức chi tiết cần thiết thay đổi theo thao tác; địa chỉ nhà có thể có rủi ro riêng tư cao. |
| **Tài khoản kênh nhắn tin** | ID nền tảng nhắn tin, tài khoản liên hệ doanh nghiệp | Gửi cập nhật qua kênh đã chọn | Mã tài khoản có thể liên kết danh tính; việc dùng API của bên thứ ba là một luồng chia sẻ cần đánh giá. |
| **Contact preference** | Kênh ưa thích, ngôn ngữ, giờ được liên hệ, từ chối nhận thông tin tiếp thị | Chọn cách và thời điểm liên lạc | Có thể phản ánh lựa chọn hoặc quyền của người liên quan; cần đồng bộ và tuân thủ theo mục đích. |
| **Trạng thái kênh** | Email đã xác minh, điện thoại đã đổi, địa chỉ bị trả thư | Chọn kênh còn hiệu lực, tránh gửi nhầm | Trạng thái xác minh không phải bằng chứng mọi hoạt động liên lạc đều được phép. |
| **Đầu mối bên thứ ba** | Số người nhận hộ, email người giám hộ, liên hệ khẩn cấp | Hỗ trợ tình huống có mục đích đặc biệt | Thông tin thuộc về người không trực tiếp sử dụng dịch vụ; cần xem xét cơ sở, thông báo và giới hạn dùng. |

Không phải mọi trường có tên chứa từ “contact” đều là một địa chỉ có thể liên lạc. Ngược lại, một URL hồ sơ, định danh ứng dụng nhắn tin hoặc tài khoản doanh nghiệp có thể đóng vai trò contact data dù không phải email hay số điện thoại.

### Phân biệt contact data với các nhóm dữ liệu khác

| Nhóm khác | Mối liên hệ với contact data | Phân biệt quan trọng |
| --- | --- | --- |
| **Identity data** | Email hoặc số điện thoại có thể đồng thời là định danh đăng nhập | Dùng làm định danh không mặc nhiên cho phép gửi quảng cáo hoặc chia sẻ với đối tác. |
| **Authentication data** | Số điện thoại/email có thể nhận mã xác minh | Mật khẩu, mã OTP, token phiên và khóa khôi phục là bí mật xác thực, **không phải** dữ liệu liên hệ thông thường. |
| **Location data** | Địa chỉ có thể cho biết vị trí; vị trí GPS có thể dùng hỗ trợ giao nhận | Tọa độ chính xác và lịch sử di chuyển không nên được gộp mặc định vào mục đích “liên hệ”. |
| **Transaction data** | Thông tin liên hệ gắn với đơn hàng hoặc hóa đơn | Không cần lấy toàn bộ lịch sử đơn để gửi một thông báo đơn cụ thể. |
| **Preference/consent records** | Lưu lựa chọn kênh, trạng thái đăng ký hoặc từ chối thông báo | Bằng chứng lựa chọn và căn cứ xử lý cần được quản lý riêng, không chỉ là một cờ trong profile. |
| **Organization directory** | Email công việc, số máy nhánh, chức vụ và đầu mối | Dữ liệu về nhân viên có thể vẫn thuộc phạm vi bảo vệ, dù người dùng gọi là “danh bạ nội bộ”. |

Một trường có thể thuộc **nhiều nhóm phân loại chức năng**. Chẳng hạn email vừa là contact data, vừa có thể là định danh tài khoản. Hệ thống data catalog nên ghi nhận các vai trò sử dụng đó thay vì ép mỗi trường vào đúng một nhóm rồi bỏ qua các luồng liên quan.

## 2. Độ nhạy cảm của dữ liệu liên hệ

Không có quy tắc rằng tất cả contact data đều ở một mức nhạy cảm cố định. Cần đánh giá **nội dung, chủ thể, khả năng liên kết, mục đích, phạm vi chia sẻ và tác động nếu bị sử dụng sai hoặc tiết lộ**.

| Tình huống | Đánh giá rủi ro minh họa | Hướng kiểm soát |
| --- | --- | --- |
| Email hỗ trợ chung đã công bố | Có thể PUBLIC đối với chính địa chỉ được công bố | Bảo vệ quyền thay đổi danh bạ và chống giả mạo thông tin liên hệ. |
| Email công việc gắn với một nhân viên | Có thể INTERNAL hoặc CONFIDENTIAL tùy bối cảnh và chính sách | Chỉ chia sẻ theo nhu cầu; không tự đưa vào chiến dịch ngoài phạm vi. |
| Email và điện thoại cá nhân của khách hàng | Thường cần bảo vệ, ví dụ CONFIDENTIAL trong ma trận tham khảo | Giới hạn người đọc, xuất dữ liệu, tìm kiếm, ghi log và chia sẻ. |
| Địa chỉ giao hàng đầy đủ gắn với tên người nhận | Có thể gây rủi ro cao khi tiết lộ | Chỉ chuyển cho bên cần giao hàng và trong thời gian cần thiết. |
| Liên hệ khẩn cấp hoặc người thứ ba | Có thông tin về người khác ngoài người dùng chính | Giới hạn mục đích, vai trò, người nhận và cách sử dụng. |
| Tập dữ liệu hàng triệu số điện thoại | Khối lượng và khả năng liên kết làm tăng hậu quả lộ dữ liệu | Quản lý quyền truy vấn/xuất toàn tập, giám sát truy cập và hạn chế sao chép. |
| Email kèm token khôi phục mật khẩu trong URL/log | Có bí mật cho phép kiểm soát tài khoản | Xử lý như nội dung đặc biệt nhạy cảm; không coi chỉ là “email liên hệ”. |

Các nhãn PUBLIC, INTERNAL, CONFIDENTIAL và RESTRICTED chỉ là **mô hình tham khảo**, không phải hệ thống phân loại bắt buộc. Số điện thoại có thể được công bố để phục vụ khách hàng nhưng cũng có thể là thông tin cá nhân riêng tư của người khác. Cần quyết định theo **tài sản và ngữ cảnh thực tế**.

### Rủi ro xuất hiện khi kết hợp dữ liệu

Email đứng riêng đã có thể liên kết tới danh tính. Khi kết hợp với thời gian giao hàng, số điện thoại, địa chỉ nhà, lịch sử mua sắm hoặc ticket hỗ trợ, tập dữ liệu có thể cho phép dựng lại hành vi và mối quan hệ của một người. Vì thế:

1. Đánh giá **tập dữ liệu hợp nhất**, không chỉ nhãn từng cột.
2. Giới hạn quyền tra cứu hàng loạt và quyền tải toàn bộ danh sách liên hệ.
3. Không xem email được băm hoặc số điện thoại đã che vài chữ số là chắc chắn ẩn danh.
4. Xem xét rủi ro suy luận/tái nhận diện khi xuất danh sách liên hệ kèm thuộc tính vùng, độ tuổi hoặc lịch sử giao dịch.

## 3. Xác định mục đích xử lý trước khi thu thập

Một mục đích cần đủ cụ thể để trả lời **vì sao mỗi điểm liên hệ được sử dụng**. Mô tả “để liên lạc” là chưa đủ khi hệ thống có nhiều loại liên lạc và bên nhận khác nhau.

| Mục đích cụ thể | Dữ liệu có thể cần | Dữ liệu thường không cần |
| --- | --- | --- |
| **Gửi trạng thái đơn hàng** | Mã đơn, kênh liên hệ được chọn hoặc đã đăng ký, trạng thái cần thông báo | Ngày sinh, ảnh giấy tờ, danh sách toàn bộ số điện thoại cũ |
| **Giao hàng vật lý** | Địa chỉ giao đủ chi tiết; tên/số liên hệ người nhận khi thực sự cần cho giao nhận | Email đăng nhập, nội dung ticket, lịch sử mua hàng toàn bộ |
| **Phản hồi ticket hỗ trợ** | Mã ticket, kênh phản hồi phù hợp và nội dung cần xử lý | Địa chỉ nhà hoặc giấy tờ nếu không liên quan đến ticket |
| **Xác minh quyền kiểm soát email** | Địa chỉ email đang xác minh và thử thách xác minh được quản lý an toàn | Toàn bộ hồ sơ khách hàng hay danh sách liên hệ khác |
| **Lập báo cáo số lượng liên hệ thất bại** | Thời điểm, loại kênh, số lần thành công/thất bại ở mức tổng hợp | Nguyên email, số điện thoại và nội dung tin nhắn nếu không cần |
| **Gửi thông tin tiếp thị** | Kênh được phép theo căn cứ và lựa chọn áp dụng, phạm vi người nhận | Toàn bộ danh bạ, dữ liệu ticket nhạy cảm, liên hệ người thứ ba không liên quan |

**Transactional messaging** (thông báo phục vụ giao dịch) và **marketing** (thông tin quảng bá) không nên được gộp thành một mục đích. Người dùng cung cấp số điện thoại để giao hàng không tự động có nghĩa số đó được phép dùng cho chiến dịch tiếp thị.

Đối với quy định pháp lý về thông báo, sự đồng ý, quyền từ chối hoặc nghĩa vụ lưu giữ, tổ chức cần đối chiếu **khuôn khổ thực tế đang áp dụng**. Không có một danh sách căn cứ hoặc thời hạn lưu giữ chung phù hợp cho mọi quốc gia và loại dữ liệu.

### Checklist trước khi thêm trường liên hệ vào form

- Có thể dùng **kênh đã tồn tại** thay vì yêu cầu người dùng nhập lại?
- Mục đích này cần **email, điện thoại hay cả hai**? Nếu cả hai, vì sao?
- Trường liên hệ chỉ cần ở **một nhánh nghiệp vụ** hay cần ngay từ lúc đăng ký?
- Có thể dùng **mã tham chiếu, lựa chọn kênh hoặc trạng thái đã xác minh** thay cho giá trị gốc?
- Ai được phép xem giá trị đầy đủ, và ai chỉ cần bản masking?
- Người liên hệ là **chủ tài khoản, người nhận hộ hay người thứ ba**?
- Có quy tắc thay đổi, xác minh, hết hiệu lực và xóa kênh không?

Nếu không chứng minh được nhu cầu cụ thể của một trường, nên xem xét bỏ trường đó thay vì mặc định đánh dấu bắt buộc.

## 4. Ví dụ: từ biểu mẫu thu thập quá mức đến vừa đủ

Giả sử ứng dụng có tính năng “Báo đơn giao chậm”. Người dùng đã đăng nhập và hệ thống biết tài khoản liên quan tới mã đơn.

**Thiết kế ban đầu – thu thập dư dữ liệu:**

~~~json
{
  "orderId": "ORD-1024",
  "issueType": "DELIVERY_DELAY",
  "fullName": "Khach Hang A",
  "personalEmail": "customer@example.test",
  "mobilePhone": "+84xxxxxxxxx",
  "homeAddress": "<dia-chi-day-du>",
  "emergencyContactPhone": "+84yyyyyyyyy",
  "preferredChannel": "EMAIL"
}
~~~

Nếu chỉ cần gắn ticket với đơn và phản hồi qua kênh đã có, biểu mẫu trên sao chép quá nhiều contact data, đặc biệt là địa chỉ nhà và số liên hệ khẩn cấp.

**Thiết kế theo nhánh thông thường:**

~~~json
{
  "orderId": "ORD-1024",
  "issueType": "DELIVERY_DELAY",
  "replyChannel": "IN_APP"
}
~~~

Hệ thống có thể lấy thông tin liên hệ đã lưu **chỉ khi cần gửi thông báo ngoài ứng dụng**, sau khi kiểm tra quyền với đơn hàng và kênh đó còn phù hợp. Nếu người dùng muốn chọn email khác, chỉ hỏi email mới trong nhánh tương ứng; nếu cần giao lại hàng, mới xem xét địa chỉ giao hàng.

Quyết định **không hiển thị email trong request** không có nghĩa email được tự do truy xuất từ mọi service. Mỗi lần đọc vẫn phải gắn với mục đích, quyền, trường cần thiết và thời gian sử dụng.

## 5. System of record và kiểm kê contact data

Dữ liệu liên hệ thường xuất hiện ở nhiều nơi: tài khoản, hồ sơ khách hàng, đơn hàng, nền tảng thông báo, CRM, dịch vụ hỗ trợ, kho phân tích và nhà cung cấp gửi tin. Vì thế cần chỉ rõ **System of record (SoR)** đối với từng thuộc tính và bản sao nào được phép sử dụng cho từng mục đích.

| Thuộc tính | SoR minh họa | Consumer hợp lý | Câu hỏi vòng đời |
| --- | --- | --- | --- |
| Email liên hệ mặc định | Customer profile service | Notification service, support service theo mục đích | Khi người dùng đổi email, consumer nào cần cập nhật? |
| Email đăng nhập/xác minh | Identity service | Dịch vụ xác thực | Có được phép dùng cho thông báo tiếp thị không? Không suy luận mặc định. |
| Số điện thoại nhận hàng của một đơn | Order/fulfilment service hoặc nguồn được xác định theo nghiệp vụ | Đối tác giao nhận được phân công | Đây là snapshot theo đơn hay bản sao của profile? |
| Địa chỉ giao hàng đang hiệu lực | Hệ thống đặt hàng/giao vận theo phạm vi thẩm quyền | Dịch vụ giao hàng và xử lý sự cố | Khi đổi địa chỉ profile, địa chỉ trên đơn cũ có thay đổi không? |
| Ưu tiên kênh liên hệ | Preference service | Notification router | Có đồng bộ trạng thái từ chối hoặc đổi kênh không? |
| Danh sách không nhận tiếp thị | Consent/preference management theo chính sách | Hệ thống gửi thông tin tiếp thị | Cần giữ bằng chứng hạn chế gửi trong phạm vi và thời gian nào? |

Không thể xác định SoR chỉ từ **tên database**. Cần biết hệ thống nào có thẩm quyền xác nhận giá trị, ai được sửa, trường nào là snapshot giao dịch và cơ chế xử lý xung đột.

### Metadata inventory tham khảo

~~~yaml
assetId: customer-contact-profile
logicalCategory: CONTACT_DATA
sourceSystem: customer-profile-service
dataOwner: customer_operations
technicalOwner: customer_platform
environment: production
classification: CONFIDENTIAL
fields:
  - name: contactEmail
    purposeRefs: [ACCOUNT_COMMUNICATION, SUPPORT_RESPONSE]
    classification: CONFIDENTIAL
    verifiedStateSource: email_verification_service
  - name: contactPhone
    purposeRefs: [DELIVERY_CONTACT]
    classification: CONFIDENTIAL
  - name: preferredChannel
    purposeRefs: [NOTIFICATION_ROUTING]
    classification: INTERNAL
consumers:
  - system: notification-service
    allowedFields: [contactEmail, preferredChannel]
    purposeRef: ACCOUNT_COMMUNICATION
  - system: delivery-service
    allowedFields: [contactPhone]
    purposeRef: DELIVERY_CONTACT
retentionPolicyRef: CONTACT_PROFILE_RETENTION
deletePropagationRef: CONTACT_DATA_DELETE_FLOW
reviewTriggers:
  - new_contact_channel
  - new_consumer
  - new_processing_purpose
  - retention_change
~~~

Ví dụ này chỉ là **metadata mô tả**, không phải cấu hình được một sản phẩm tự hiểu. Một trường như preferredChannel có vẻ ít nhạy cảm khi đứng riêng, nhưng mức của bản ghi tổng thể còn phụ thuộc định danh và những dữ liệu đi cùng. Trạng thái đã xác minh cần gắn với **kênh cụ thể**, không được suy ra rằng toàn bộ tài khoản hoặc tất cả số điện thoại đã được xác minh.

## 6. Data map: contact data di chuyển đến đâu?

Một địa chỉ email có thể đi từ biểu mẫu đến SoR rồi được truyền qua queue, notification provider, audit log, cache và file xuất. Sơ đồ phải bao gồm cả các nhánh lỗi, bản sao tạm và nơi lưu của đối tác.

~~~mermaid
flowchart TD
    U["Người dùng cập nhật kênh liên hệ"] --> API["Profile API: xác thực và validation"]
    API --> SOR["SoR contact profile"]
    SOR --> PREF["Preference / notification routing"]
    PREF --> QUEUE["Queue gửi thông báo"]
    QUEUE --> PROVIDER["Nhà cung cấp gửi tin được duyệt"]
    QUEUE --> DLQ["Retry / dead-letter queue"]
    API --> AUDIT["Audit event tối thiểu"]
    SOR --> BACKUP["Backup theo chính sách"]
    SOR --> SUPPORT["Support view có masking"]
    PROVIDER --> DELIVERY["Kết quả gửi / trạng thái"]
    DELIVERY --> PREF
~~~

Với từng nút và luồng, data map cần mô tả:

1. **Trường được truyền:** giá trị email, số điện thoại, ID tham chiếu, trạng thái xác minh, nội dung thông báo hay metadata kết quả gửi.
2. **Mục đích và người nhận:** thông báo giao dịch, hỗ trợ, tiếp thị hoặc xác minh kênh; service và đối tác cụ thể.
3. **Mức nhạy cảm và yêu cầu bảo vệ:** nơi lưu, quyền đọc, API, biện pháp khi truyền và khi xuất.
4. **Bản sao phát sinh:** queue, retry/DLQ, cache, template render, log, backup, file đính kèm và môi trường kiểm thử.
5. **Retention/xóa:** thời hạn theo mục đích, cơ chế hết hạn, cập nhật khi đổi kênh hoặc thu hồi sự lựa chọn.
6. **Người quản trị:** data owner, technical owner, consumer owner và nhà cung cấp nhận dữ liệu khi áp dụng.

**Đã xóa email khỏi profile** không bảo đảm email biến mất khỏi message đang chờ trong queue, log, file export hoặc nền tảng gửi thư. Tương tự, cập nhật số điện thoại trong profile không mặc nhiên thay đổi số người nhận được lưu như snapshot của một đơn hàng cũ. Những khác biệt đó cần được ghi thành quy tắc nghiệp vụ và vòng đời.

## 7. Kiểm tra, chuẩn hóa và xác minh contact data

Liên hệ sai có thể khiến hệ thống **gửi thông tin tới nhầm người** hoặc không thể hoàn thành nghiệp vụ. Vì vậy cần phân biệt ba khái niệm:

- **Validation:** kiểm tra giá trị đúng kiểu/định dạng, đủ dài, hợp lệ theo cú pháp hoặc quy tắc nghiệp vụ.
- **Normalization:** lưu theo dạng nhất quán để truy vấn, hiển thị và tránh sai lệch (ví dụ định dạng số điện thoại quốc tế).
- **Verification:** xác nhận người dùng kiểm soát hoặc có quyền sử dụng một điểm liên hệ tại thời điểm xác minh, theo cách và mức tin cậy cụ thể.

**Hợp lệ về cú pháp không có nghĩa địa chỉ tồn tại**, và một email đã xác minh hôm qua không chứng minh quyền kiểm soát vĩnh viễn. Kênh có thể bị thay đổi, tái cấp phát hoặc không còn thuộc người dùng.

### Email

- Kiểm tra cú pháp bằng thư viện phù hợp và giới hạn kích thước/kiểu ký tự; không dùng regex đơn giản làm bằng chứng email tồn tại.
- Xác minh qua quy trình phù hợp khi mục đích cần chứng minh khả năng nhận email; có giới hạn thử lại và thời hạn thử thách.
- Tránh chuẩn hóa quá mức: không tùy ý xóa dấu chấm, phần sau dấu cộng hoặc biến đổi local-part cho mọi nhà cung cấp email.
- Tách **địa chỉ dùng liên hệ** khỏi thông tin xác thực hoặc token gửi qua email.
- Khi đổi email đăng nhập, cân nhắc cơ chế xác minh, thông báo an ninh và cập nhật hệ thống tiêu thụ theo chính sách.

### Số điện thoại

- Dùng thư viện xử lý số điện thoại theo khu vực/ngữ cảnh; dạng chuẩn hóa như E.164 có thể hỗ trợ lưu và trao đổi nhưng vẫn cần xác minh có thể liên hệ.
- Không xem số điện thoại là định danh bất biến: số có thể đổi người dùng hoặc được tái cấp phát.
- Nếu dùng OTP để xác minh số, giới hạn thời gian, số lần thử và tần suất gửi; không ghi OTP hoặc thông tin xác thực vào log.
- Tránh đặt số điện thoại vào cache key, URL, tên file hoặc ID công khai khi không cần thiết.

### Địa chỉ bưu chính

- Phân biệt **địa chỉ giao nhận**, **địa chỉ hóa đơn** và **địa chỉ liên lạc**; chúng không phải lúc nào cũng giống nhau.
- Chỉ yêu cầu độ chi tiết cần cho tác vụ: báo cáo theo vùng có thể không cần số nhà hoặc tên người nhận.
- Chuẩn hóa định dạng theo khu vực nhưng tránh tự động ghi đè dữ liệu gốc bằng phỏng đoán có thể khiến giao sai.
- Nếu dùng dịch vụ xác minh/geocoding ngoài, đánh giá trường được gửi đi, người nhận, mục đích và thời gian lưu của bên cung cấp.
- Với người nhận bên thứ ba, xác định điều kiện được phép sử dụng địa chỉ và hạn chế liên lạc ngoài mục đích giao nhận.

## 8. Contact data và quyền liên lạc theo mục đích

**Có địa chỉ liên hệ, đã xác minh địa chỉ và được phép gửi một loại thông điệp** là ba trạng thái khác nhau. Thiết kế cần thể hiện rõ chính sách và lựa chọn áp dụng cho từng mục đích.

| Tình huống | Dữ liệu cần xét | Rủi ro nếu gộp tất cả |
| --- | --- | --- |
| Gửi thông báo đơn hàng | Kênh giao dịch và trạng thái liên hệ phù hợp | Gửi nhầm hoặc không thông báo được |
| Gửi quảng bá | Điều kiện xử lý và trạng thái lựa chọn tiếp thị theo chính sách áp dụng | Dùng dữ liệu giao hàng cho mục đích tiếp thị không được duyệt |
| Xác minh email/số điện thoại | Kênh cụ thể, phiên xác minh, thử thách có thời hạn | Xem một lần xác minh là quyền sử dụng mọi kênh |
| Người dùng yêu cầu ngừng tiếp thị | Trạng thái hạn chế gửi và bằng chứng cập nhật | Hệ thống cũ tiếp tục gửi do không nhận được thay đổi |
| Liên hệ người nhận hộ | Kênh và mục đích giao nhận được xác định | Sử dụng số người nhận hộ để mở tài khoản/tiếp thị |
| Xử lý liên hệ khẩn cấp | Điều kiện kích hoạt rõ, quyền sử dụng và mức cần thiết | Lạm dụng dữ liệu người thứ ba cho hoạt động khác |

Một yêu cầu **không nhận quảng bá** không nhất thiết yêu cầu xóa mọi dấu vết của lựa chọn; tùy quy định và chính sách, hệ thống có thể cần lưu **bằng chứng tối thiểu về việc không được gửi** trong thời hạn phù hợp để tránh liên hệ lại sai. Ngược lại, không nên dùng lý do lưu trạng thái từ chối để giữ toàn bộ lịch sử tương tác hoặc nội dung nhạy cảm vô thời hạn.

### Mô hình metadata tùy chọn liên lạc

~~~json
{
  "contactPointRef": "cp-481",
  "channel": "EMAIL",
  "verificationStatus": "VERIFIED",
  "verifiedAt": "2026-11-30T09:30:00Z",
  "preferences": {
    "transactional": "ENABLED_WHEN_APPLICABLE",
    "marketing": "DISABLED"
  },
  "policyVersionRef": "CONTACT_PREF_POLICY_V1"
}
~~~

Ví dụ không chứa email gốc. Trong thực tế, ý nghĩa và căn cứ của các trạng thái cần được định nghĩa, liên kết với bằng chứng và quy tắc áp dụng. Không nên suy ra từ một trường marketing=DISABLED rằng mọi liên hệ, kể cả thông báo cần cho giao dịch, đều có cùng cách xử lý.

## 9. Chỉ trả contact data cần thiết trong API và giao diện

Giả sử màn hình hỗ trợ cần hiển thị kênh nào đang được chọn và cho phép nhân viên gửi một thông báo liên quan đến ticket. Nó có thể không cần địa chỉ email/số điện thoại đầy đủ nếu thao tác gửi được thực hiện qua service có kiểm soát.

**Response quá rộng:**

~~~json
{
  "customerId": "C-42",
  "fullName": "Khach Hang A",
  "primaryEmail": "customer@example.test",
  "allPhones": ["+84xxxxxxxxx", "+84yyyyyyyyy"],
  "shippingAddresses": ["<address-1>", "<address-2>"],
  "marketingPreference": "DISABLED",
  "ticketStatus": "OPEN"
}
~~~

**Response được giới hạn cho màn hình điều phối ticket:**

~~~json
{
  "ticketRef": "T-42",
  "ticketStatus": "OPEN",
  "replyChannel": "EMAIL",
  "contactDisplay": "c***@example.test",
  "canSendTicketReply": true
}
~~~

Giá trị đã che chỉ hỗ trợ hiển thị; **bản gốc vẫn nằm trong nơi có thẩm quyền** và phải được bảo vệ. Nếu nhân viên cần sửa kênh liên hệ, hành động đó nên qua quy trình được cấp quyền và xác minh phù hợp, không phải cập nhật tùy ý bản copy của ticket.

### Mã giả kiểm soát tại ranh giới

~~~text
function sendSupportReply(actor, ticketRef, message):
    ticket = supportService.findAuthorizedTicket(actor, ticketRef)
    if ticket is null:
        deny()

    purpose = "SUPPORT_RESPONSE"
    contact = contactService.resolveAllowedChannel(
        accountRef = ticket.accountRef,
        purpose = purpose
    )
    if contact is null:
        return "NO_ALLOWED_CHANNEL"

    notificationService.sendToContactReference(
        contactRef = contact.reference,
        template = "SUPPORT_TICKET_REPLY",
        content = validateReplyContent(message)
    )

    auditEvent(
        actorRef = actor.reference,
        purposeRef = purpose,
        ticketRef = ticketRef,
        result = "SEND_REQUESTED"
    )
    return "ACCEPTED"
~~~

Mã giả nhấn mạnh việc service **gửi theo contact reference** thay vì đẩy giá trị email/số điện thoại vào mọi tầng. Ứng dụng thật phải xác thực và ủy quyền trên ticket, kiểm tra giới hạn gửi và chính sách liên hệ, bảo vệ nội dung thông báo, xử lý lỗi và đánh giá nhà cung cấp gửi tin.

## 10. Masking, tokenization và cách lưu contact data an toàn

| Biện pháp | Phù hợp khi | Hạn chế |
| --- | --- | --- |
| **Không thu thập hoặc không sao chép** | Tác vụ không cần giá trị liên hệ | Là lựa chọn ưu tiên nếu có thể hoàn thành mục đích mà không có dữ liệu. |
| **Masking** | Cần hiển thị một phần để người dùng/nhân viên nhận biết kênh | Có thể vẫn liên kết được; không làm dữ liệu gốc biến mất. |
| **Redaction** | Log, bản xuất hoặc thông báo không cần thông tin gốc | Phải nhận diện đúng trường và áp dụng trước khi truyền đi. |
| **Contact reference/token** | Service chỉ cần tham chiếu một kênh mà không xem giá trị gốc | Hệ thống ánh xạ cần được bảo vệ; nếu có thể liên kết lại thì chưa phải ẩn danh. |
| **Mã hóa** | Lưu/truyền giá trị liên hệ có yêu cầu bảo vệ | Phải quản lý khóa và quyền giải mã; không thay thế phân quyền hay purpose limitation. |
| **Tổng hợp** | Cần báo cáo số lần liên hệ, tỷ lệ gửi thành công | Nhóm nhỏ hoặc dữ liệu kết hợp vẫn có thể gây suy luận. |

**Không dùng hàm băm đơn giản làm biện pháp duy nhất để ẩn danh email hoặc số điện thoại.** Không gian số điện thoại và tập email phổ biến có thể bị dò đoán; ngay cả giá trị băm có khóa hoặc token cũng cần đánh giá nguy cơ liên kết, quản lý khóa và mục đích sử dụng.

Ví dụ, khi dashboard chỉ cần tỷ lệ email gửi thất bại theo ngày, nó thường không cần danh sách địa chỉ email gốc. Hãy tổng hợp tại vùng xử lý đã có quyền rồi xuất số lượng thay vì email đã che một phần.

## 11. Contact data trong log, cache, queue và bản sao

Các trường liên hệ dễ xuất hiện trong hệ thống phụ vì thường được truyền qua nhiều dịch vụ. Việc phân loại contact data chỉ có ý nghĩa khi biện pháp bảo vệ đi theo các bản sao.

| Nơi phát sinh | Ví dụ rò rỉ | Biện pháp cần áp dụng |
| --- | --- | --- |
| **HTTP access log** | Địa chỉ email hoặc token nằm trong URL/query string | Dùng route template, không đưa bí mật hoặc email vào URL; redaction các trường nhạy cảm. |
| **Application log** | In toàn bộ profile hoặc request liên hệ | Chỉ ghi event, mã tương quan, loại kênh và kết quả cần thiết. |
| **Notification provider log** | Địa chỉ người nhận, nội dung tin và thông tin delivery | Đánh giá quyền, retention và phạm vi dữ liệu của nhà cung cấp. |
| **Queue/retry/DLQ** | Message chứa toàn bộ hồ sơ liên hệ, giữ lâu khi lỗi | Payload tối thiểu, quyền đọc riêng, giới hạn tuổi, quy trình retry/purge. |
| **Cache** | Cache key là email hoặc toàn bộ profile nằm trong object | Dùng ID tham chiếu, TTL và invalidation, xét snapshot/persistence. |
| **File export** | CSV chứa hàng loạt email/số điện thoại | Hạn chế field, người nhận, quyền tải, thời hạn và theo dõi file đã chia sẻ. |
| **Backup** | Snapshot giữ bản liên hệ đã thay đổi hoặc bị xóa | Bảo vệ theo nội dung, retention, kiểm soát restore và chống khôi phục lại dữ liệu hết hiệu lực. |
| **Dev/test** | Sao chép contact list production để thử gửi tin | Dùng dữ liệu giả và chặn gửi thực; ngoại lệ phải được đánh giá, bảo vệ, xóa. |

### Sự kiện log phù hợp hơn

~~~json
{
  "event": "notification_delivery_attempt",
  "correlationId": "req-9b73",
  "channel": "EMAIL",
  "templateRef": "ORDER_UPDATE",
  "providerResult": "ACCEPTED",
  "durationMs": 58
}
~~~

Log này không chứa địa chỉ liên hệ gốc hay nội dung thông báo. Dù vậy, correlationId có thể liên kết tới người dùng qua hệ thống khác, nên vẫn cần phân loại và giới hạn quyền, thời hạn lưu phù hợp. Không log OTP, mật khẩu, recovery link, Authorization header hoặc mã xác minh chỉ để chẩn đoán một yêu cầu gửi tin.

### Không bỏ qua lỗi và retry

Khi nhà cung cấp gửi tin bị lỗi, message có thể bị lặp trong retry queue hoặc chuyển sang DLQ. Nếu message giữ nguyên giá trị liên hệ, bản sao có thể tồn tại lâu hơn dự kiến, người đọc DLQ có thể thấy dữ liệu gốc, và liên hệ đã thay đổi có thể tiếp tục được gửi từ message cũ.

Thiết kế cần xét khi nào dùng **snapshot theo giao dịch** và khi nào phải **tra cứu kênh đang hiệu lực tại thời điểm gửi**. Quyết định này phụ thuộc mục đích, nghĩa vụ và cách đảm bảo đúng người nhận; không nên áp dụng một quy tắc chung cho mọi loại thông báo.

## 12. Retention, cập nhật và xóa contact data

Dữ liệu liên hệ có thể thay đổi thường xuyên. Một số bản ghi cũ cần được giữ trong phạm vi giao dịch hoặc nghĩa vụ riêng, nhưng các bản sao phục vụ gửi thông báo có thể hết mục đích sớm hơn. Chính sách cần phân biệt:

- **Contact profile đang hoạt động:** điểm liên hệ còn phù hợp với tài khoản và mục đích đã xác định.
- **Lịch sử thay đổi:** chỉ giữ khi có nhu cầu kiểm toán, tranh chấp hoặc nghĩa vụ cụ thể và giới hạn người đọc.
- **Thông tin trên giao dịch:** có thể là snapshot cần cho chứng từ/giao nhận hoặc giải quyết khiếu nại; không đồng nhất với profile hiện tại.
- **Bằng chứng lựa chọn liên lạc:** có thể cần trong phạm vi đủ để tôn trọng việc từ chối hoặc chứng minh một hành động, theo quy định áp dụng.
- **Message/log và bản sao:** có vòng đời riêng của notification, queue, nhà cung cấp, backup và dữ liệu kiểm thử.

### Khi người dùng đổi email hoặc số điện thoại

1. Xác định **SoR và chủ thể** có quyền sửa kênh.
2. Thực hiện xác minh theo mức tin cậy cần cho mục đích.
3. Ghi nhận thay đổi và cập nhật/thu hồi kênh cũ theo chính sách.
4. Thông báo cho consumer qua API/event được bảo vệ; xem xét trạng thái các message đang chờ.
5. Kiểm tra cache, search index, nhà cung cấp gửi tin và bản xuất liên quan.
6. Tránh ghi giá trị cũ và mới đầy đủ vào log/audit nếu chỉ cần tham chiếu và loại hành động.

### Khi có yêu cầu xóa hợp lệ hoặc hết mục đích

1. Xác định căn cứ xử lý và phạm vi dữ liệu được yêu cầu.
2. Tra inventory/data map để nhận diện SoR, queue, cache, notification provider, file export, log, backup và test.
3. Áp dụng xóa, vô hiệu, giảm chi tiết hoặc giữ lại phần có nghĩa vụ hợp lệ tại từng đích theo quy trình.
4. Xử lý bản sao thông tin liên hệ trong các môi trường phụ và ghi nhận ngoại lệ có căn cứ.
5. Kiểm tra dữ liệu không được khôi phục sai từ backup hoặc replay message cũ.
6. Lưu bằng chứng tối thiểu về yêu cầu và kết quả trong phạm vi retention phù hợp.

**Không có một thời hạn retention chung cho mọi email, số điện thoại hoặc địa chỉ.** Thời hạn phải gắn với mục đích, nghĩa vụ và chính sách. Xóa ở profile không có nghĩa mọi dữ liệu trên hóa đơn, giao dịch, log hoặc backup được xử lý cùng một cách; cần nêu rõ kết quả thực tế ở từng phạm vi.

## 13. Tình huống đặc biệt: liên hệ của người khác và liên hệ doanh nghiệp

### Số điện thoại người nhận hộ

Người mua đặt hàng cho người thân, cung cấp số điện thoại người nhận. Đây là **contact data của người thứ ba**. Hệ thống giao nhận có thể cần liên hệ người nhận trong quá trình thực hiện đơn, nhưng không nên tự động đưa số này vào danh bạ tiếp thị, hồ sơ khách hàng mới hoặc hệ thống phân tích ngoài mục đích.

Phải xem xét cách người mua cung cấp thông tin, phạm vi hợp lệ để xử lý, người nhận dữ liệu và cách giải quyết yêu cầu sửa/xóa liên quan. Những điều kiện cụ thể phụ thuộc quy định áp dụng.

### Liên hệ khẩn cấp

Một biểu mẫu nhân sự có thể thu thập đầu mối khẩn cấp. Mục đích hẹp này không tự động cho phép dùng số đó cho khảo sát, quảng cáo hoặc tạo tài khoản. Chỉ nên kích hoạt liên hệ trong tình huống phù hợp với chính sách đã xác định và có cơ chế bảo vệ hồ sơ.

### Danh bạ công việc

Email công việc và số máy bàn có thể được chia sẻ trong tổ chức để phối hợp. Tuy nhiên, không nên suy luận mọi số di động của nhân viên đều công khai. Danh bạ cần phân biệt những trường đã được phép xuất bản, trường chỉ dùng nội bộ và trường có hạn chế riêng.

### Liên hệ không còn thuộc chủ cũ

Email có thể bị thu hồi và số điện thoại có thể tái cấp phát. Việc gửi thông tin nhạy cảm đến kênh cũ có thể làm lộ dữ liệu cho người mới kiểm soát. Với hành động có tác động cao, cần thiết kế lại bước xác minh và giới hạn nội dung thông báo thay vì dựa mãi vào trạng thái xác minh cũ.

## 14. Kiểm thử và giám sát chính sách contact data

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Người dùng tạo ticket khi đã đăng nhập | Không bắt nhập email, số điện thoại, địa chỉ nếu chưa cần cho nhánh nghiệp vụ. |
| Người dùng gửi thêm trường contact ngoài schema | API từ chối hoặc xử lý theo chính sách mà không lưu trường thừa. |
| Nhân viên không phụ trách yêu cầu đọc email khách hàng | Truy cập bị từ chối; không thể bypass bằng endpoint khác. |
| Màn hình chỉ cần xác nhận kênh | Chỉ hiển thị bản masking hoặc trạng thái phù hợp. |
| Người dùng đổi email/số điện thoại | Kênh mới được xác minh khi cần; consumer nhận cập nhật theo quy trình. |
| Kênh cũ không còn hợp lệ | Message đang chờ và retry không tiếp tục gửi dữ liệu nhạy cảm một cách không kiểm soát. |
| Người dùng từ chối tiếp thị | Hệ thống tiếp thị tuân thủ trạng thái áp dụng, không ảnh hưởng sai đến loại thông báo khác. |
| Kết xuất báo cáo vận hành | Không xuất danh sách email/số điện thoại nếu chỉ cần số lượng. |
| Gây lỗi gửi thông báo | Log/trace không chứa OTP, token, email đầy đủ hoặc nội dung không cần thiết. |
| Message vào DLQ | Có quyền đọc, retention và cleanup phù hợp. |
| Chạy test với dữ liệu giả | Không gửi thư/SMS ra số hoặc email thật ngoài phạm vi kiểm thử. |
| Hết hạn hoặc có yêu cầu xóa | Các bản sao được xử lý và đối soát theo data map. |

Có thể theo dõi các chỉ báo như tỷ lệ message gửi sai kênh, contact point chưa được xác minh cho những tác vụ cần xác minh, queue/DLQ quá hạn, export chứa quá nhiều trường, số truy cập bị từ chối và số yêu cầu cập nhật/xóa chưa đồng bộ. Việc đo lường **không nên vô tình tạo thêm log chứa contact data đầy đủ**.

## 15. Bài tập tình huống: ứng dụng giao hàng và chăm sóc khách hàng

Một nền tảng bán hàng có các hệ thống:

~~~text
customer-profile: accountId, email, mobilePhone, preferredChannel
orders: orderId, accountId, recipientName, recipientPhone, deliveryAddress
support: ticketId, accountId, customerMessage, replyEmail
notification-queue: orderId, email, mobilePhone, messageBody
marketing-export: accountId, email, mobilePhone, purchaseHistory
analytics: orderId, deliveryStatus, city, email
test-db: bản sao customer-profile đã che một phần email
~~~

Nhóm sản phẩm đề xuất ba công việc:

1. Gửi thông báo đơn hàng giao chậm đến người mua qua kênh phù hợp.
2. Đếm số đơn giao trễ theo thành phố và tuần.
3. Gửi chiến dịch quảng bá cho toàn bộ số điện thoại có trong hệ thống, kể cả số người nhận hộ.

**Yêu cầu:** xác định contact data theo từng nơi, đề xuất trường cần thiết cho mỗi công việc, chọn mức phân loại theo bối cảnh, nêu những nơi tạo bản sao và thiết kế cơ chế cập nhật/xóa.

### Gợi ý lời giải

**Công việc 1 – Thông báo giao chậm.** Có thể dùng mã đơn và kênh đã được chọn, thông qua notification service có quyền. Không cần gửi cả email lẫn số điện thoại hoặc toàn bộ địa chỉ nếu chỉ dùng một kênh. Kiểm tra người nhận, trạng thái kênh, nội dung không tiết lộ thừa và cách xử lý queue/retry.

**Công việc 2 – Báo cáo theo tuần/thành phố.** Dữ liệu nguồn có thể cần trạng thái, thời gian và thành phố ở độ chi tiết phù hợp; đầu ra chỉ cần tuần, thành phố, tổng đơn và số đơn trễ. Email, điện thoại và địa chỉ đầy đủ không phục vụ mục đích. Cân nhắc nhóm có số đơn quá nhỏ và quyền xuất dữ liệu.

**Công việc 3 – Tiếp thị.** Không thể suy luận số người nhận hộ được phép dùng cho quảng bá chỉ vì đã xuất hiện trong đơn hàng. Cần đánh giá mục đích, căn cứ và điều kiện liên lạc theo quy định áp dụng, quyền lựa chọn/từ chối và phạm vi người nhận. Thiết kế hợp lý có thể là không chuyển số người nhận hộ sang hệ thống tiếp thị; chỉ xem xét liên hệ được phép trong phạm vi cụ thể sau khi hoàn tất đánh giá.

**Data map và phân loại.** Bản sao trong notification queue, marketing export, analytics và test-db phải được đánh giá theo nội dung và khả năng liên kết. Hệ thống test che một phần email **chưa chắc là dữ liệu ẩn danh**; cần đánh giá liệu accountId và dữ liệu phụ có cho phép nhận diện lại hay không.

**Vòng đời.** Khi đổi email hoặc số điện thoại, SoR thực hiện cập nhật và các consumer cần xử lý trạng thái kênh đã cũ. Khi hết mục đích hoặc có yêu cầu xử lý hợp lệ, xem xét dữ liệu trong profile, snapshot đơn hàng, support, queue, export, nhà cung cấp gửi tin, log, backup và test theo chính sách tương ứng.

### Checklist tự đánh giá

- Tôi có phân biệt **contact data, identity data và authentication secret**?
- Từng email, số điện thoại, địa chỉ hoặc kênh nhắn tin được thu thập với **mục đích rõ ràng**?
- Có xác định dữ liệu thuộc về **chủ tài khoản hay người thứ ba**?
- Tôi có phân biệt **validation, normalization và verification**, không nhầm xác minh một lần với quyền dùng vĩnh viễn?
- Quyền gửi thông báo giao dịch và thông báo tiếp thị có được **đánh giá riêng**?
- Có thể gửi qua **contact reference** hoặc bản hiển thị masking thay vì sao chép giá trị gốc?
- API, log, queue, DLQ, cache, export, backup và test có **field allowlist, quyền truy cập và retention** phù hợp?
- Khi điểm liên hệ thay đổi hoặc hết hiệu lực, có cơ chế **cập nhật, thu hồi, xử lý bản sao và đối soát**?
- Việc xóa/giữ dữ liệu dựa trên **mục đích, nghĩa vụ và bằng chứng thực tế**, không áp dụng một thời hạn chung tùy tiện?

**Kết quả học tập mong đợi:** người học có thể nhận diện và phân nhóm contact data, giải thích mức nhạy cảm theo ngữ cảnh, chọn trường liên hệ cần thiết cho một mục đích, kiểm soát truy cập và chia sẻ theo vai trò, áp dụng masking và các biện pháp giảm dữ liệu, đồng thời thiết kế và kiểm chứng quy trình cập nhật, retention và xóa xuyên suốt SoR, log, bản sao, nhà cung cấp và môi trường kiểm thử.
