# Ký yêu cầu, ký phản hồi, ký assertion và cấu hình tin cậy

Trong SAML, chữ ký chỉ có giá trị khi bên nhận biết chính xác ai được phép ký, khóa nào được tin cậy và phần dữ liệu nào đã được bảo vệ. Một thông điệp có thẻ `Signature` hoặc mang theo một chứng thư không tự trở thành kết quả đăng nhập đáng tin.

Với Keycloak, cần tách ba quyết định: Service Provider có ký `AuthnRequest` không, Keycloak có ký `Response` không và Keycloak có ký `Assertion` không. Khi Keycloak làm broker tới IdP bên ngoài, hướng phát hành và xác minh lại thay đổi theo vai trò của Keycloak trên kết nối đó.

Bài học này giải thích phạm vi của từng loại chữ ký, cách thiết kế cấu hình tin cậy và cách vận hành khóa trong hệ thống SSO. Nội dung áp dụng độc lập với ngôn ngữ lập trình của ứng dụng.

## 1. Chữ ký SAML bảo vệ điều gì?

Một chữ ký số hợp lệ giúp bên nhận xác minh:

- Phần dữ liệu được ký chưa bị sửa theo phép kiểm tra mật mã tương ứng.
- Chữ ký được tạo bằng khóa riêng tương ứng với khóa công khai đang dùng để xác minh.

Để kết luận “dữ liệu đến từ IdP/SP mà hệ thống tin cậy”, bên nhận còn phải có một ánh xạ tin cậy từ issuer/kết nối đến khóa công khai đó.

Chữ ký không tự bảo đảm:

- Assertion dành cho đúng ứng dụng.
- Thông điệp còn trong thời hạn sử dụng.
- Response đang trả lời một request hợp lệ.
- Người dùng có quyền truy cập mọi tài nguyên.
- Nội dung được giữ bí mật.
- Kết quả chưa từng bị sử dụng lại.

Vì vậy, cấu hình chữ ký phải đi cùng kiểm tra issuer, audience, recipient, destination, thời gian, tương quan request và chống replay.

## 2. Xác định hướng ký theo vai trò

### 2.1. Keycloak là Identity Provider

```mermaid
flowchart LR
    S[Ứng dụng SP] -->|AuthnRequest: SP ký khi được yêu cầu| K[Keycloak IdP]
    K -->|Response và/hoặc Assertion: Keycloak ký| S
    SC[Khóa công khai SP đã đăng ký] -.-> K
    KC[Khóa công khai Keycloak đã phân phối] -.-> S
```

| Thông điệp/phần dữ liệu | Ai giữ khóa riêng ký? | Ai xác minh? | Bên nhận cần tin khóa nào? |
|---|---|---|---|
| AuthnRequest | SP | Keycloak | Khóa ký của SP đã đăng ký |
| Response | Keycloak | SP | Khóa ký của Keycloak IdP |
| Assertion | Keycloak | SP | Khóa ký của Keycloak IdP |

Không đưa khóa riêng của Keycloak cho SP. SP chỉ cần khóa công khai/chứng thư để xác minh. Tương tự, Keycloak không cần khóa riêng của SP để kiểm tra request.

### 2.2. Keycloak là broker tới IdP SAML bên ngoài

Trên kết nối nguồn ngoài, Keycloak là SP:

| Thông điệp/phần dữ liệu | Ai ký? | Ai xác minh? |
|---|---|---|
| AuthnRequest gửi đến nguồn ngoài | Keycloak, nếu cấu hình yêu cầu | IdP bên ngoài |
| Response từ nguồn ngoài | IdP bên ngoài theo hợp đồng | Keycloak |
| Assertion từ nguồn ngoài | IdP bên ngoài theo hợp đồng | Keycloak |

Nếu ứng dụng phía sau cũng dùng SAML, Keycloak lại phát hành response/assertion riêng cho ứng dụng đó. Hai kết nối có issuer, audience, endpoint, chính sách chữ ký và quan hệ tin cậy riêng. Không chuyển nguyên response của nguồn ngoài thành kết quả cho ứng dụng.

## 3. Ký AuthnRequest: bảo vệ yêu cầu từ SP

AuthnRequest có thể chứa issuer, request ID, destination, yêu cầu về ACS, NameID hoặc ngữ cảnh xác thực. Khi được ký đúng cách, IdP có thể xác minh yêu cầu đến từ SP sở hữu khóa đã đăng ký và các phần được ký không bị sửa.

Ví dụ hợp đồng:

```text
SP Entity ID: https://reports.example.org/saml/metadata
IdP: Keycloak realm workforce
Request binding: HTTP-Redirect
SP ký AuthnRequest: có
Keycloak yêu cầu chữ ký client: có
Khóa công khai SP: lấy từ metadata SP đã được xác nhận
ACS hợp lệ: https://reports.example.org/saml/acs
```

Ngay cả khi chữ ký hợp lệ, Keycloak vẫn phải kiểm tra ACS và các giá trị khác theo cấu hình client. Một SP có khóa đúng không được phép yêu cầu gửi assertion đến URL bất kỳ.

### Khi nào nên yêu cầu ký request?

Cần dựa vào hợp đồng bảo mật và khả năng của SP. Ký request đặc biệt hữu ích khi cần bảo vệ các tham số yêu cầu, xác thực nguồn phát yêu cầu và hạn chế request bị sửa trong quá trình truyền.

Tuy nhiên, chữ ký request không thay thế:

- Đăng ký endpoint được phép.
- Giới hạn client và binding được hỗ trợ.
- Xác thực người dùng tại IdP.
- Kiểm tra response tại SP.

Nếu đối tác không hỗ trợ ký request, phải đánh giá riêng cấu hình và các ràng buộc cần thiết. Không dùng việc một SP không ký request làm lý do tắt xác minh chữ ký response/assertion ở chiều ngược lại.

## 4. Ký Response: bảo vệ thông điệp kết quả bao ngoài

Response là phong bì giao thức, thường có:

- ID và issuer của response.
- `Destination`.
- `InResponseTo`.
- `Status`.
- Assertion hoặc encrypted assertion bên trong.

Khi response được ký, phạm vi bảo vệ phụ thuộc reference và transforms của chữ ký. Với cấu trúc được phát hành và xử lý đúng, chữ ký response bảo vệ nội dung của response theo phạm vi đó, bao gồm phần dữ liệu bên trong được bao phủ.

Bên nhận phải dùng đúng response đã được xác minh để xử lý tiếp. Không xác minh một phần tử rồi đọc một phần tử khác có nội dung tương tự.

Ký response hữu ích khi SP yêu cầu kiểm tra tính toàn vẹn của lớp bao ngoài. Tuy nhiên, SP vẫn phải kiểm tra audience, thời gian và các điều kiện của assertion; một response được ký không làm các điều kiện đó trở nên không cần thiết.

## 5. Ký Assertion: bảo vệ khẳng định về chủ thể

Assertion có issuer, subject, conditions và các statement như thông tin xác thực hoặc thuộc tính. Chữ ký assertion bảo vệ chính khẳng định này theo reference của chữ ký.

Điều đó cho phép bên nhận kiểm tra dữ liệu chủ thể và thuộc tính do IdP phát hành. Nhưng nếu chỉ assertion được ký, không được mặc nhiên coi mọi trường của response bao ngoài cũng được chữ ký ấy bảo vệ.

Ví dụ:

```text
Response
├── Destination
├── InResponseTo
├── Status
└── Assertion  ← phần được ký trong mô hình chỉ ký assertion
    ├── Issuer
    ├── Subject và SubjectConfirmationData
    ├── Conditions và AudienceRestriction
    └── AuthnStatement / AttributeStatement
```

Bên nhận vẫn phải áp dụng quy tắc Web Browser SSO phù hợp. Các ràng buộc recipient, request và thời gian trong subject confirmation cũng rất quan trọng, đặc biệt với bearer assertion.

### Ký Response, Assertion hay cả hai?

| Chính sách | Có thể phù hợp khi | Điều phải xác nhận |
|---|---|---|
| Ký Response | SP chấp nhận mô hình ký response và xử lý assertion nằm trong phạm vi được bảo vệ | SP thực sự xác minh đúng response và mọi điều kiện assertion |
| Ký Assertion | SP yêu cầu assertion có chữ ký riêng | Cách xử lý lớp bao ngoài và mọi ràng buộc profile vẫn an toàn |
| Ký cả hai | Hợp đồng SP yêu cầu hoặc cần đáp ứng rõ cả hai dạng kiểm tra | Hai bên tương thích và xác minh đúng theo chính sách |

Không tồn tại quy tắc “có bất kỳ một chữ ký nào là đủ” cho mọi SP. Cũng không nên kết luận mọi triển khai bắt buộc ký cả hai mà bỏ qua profile và hợp đồng đã chọn.

## 6. XML Signature làm việc theo reference

Chữ ký XML không đơn giản là ký toàn bộ chuỗi XML như nó xuất hiện trên màn hình. Một cấu trúc khái niệm gồm:

```xml
<ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <ds:SignedInfo>
    <ds:CanonicalizationMethod Algorithm="..."/>
    <ds:SignatureMethod Algorithm="..."/>
    <ds:Reference URI="#ID_CUA_PHAN_TU_CAN_BAO_VE">
      <ds:Transforms>...</ds:Transforms>
      <ds:DigestMethod Algorithm="..."/>
      <ds:DigestValue>...</ds:DigestValue>
    </ds:Reference>
  </ds:SignedInfo>
  <ds:SignatureValue>...</ds:SignatureValue>
  <ds:KeyInfo>...</ds:KeyInfo>
</ds:Signature>
```

Đây là sơ đồ cấu trúc, không phải chữ ký có thể xác minh.

Quá trình kiểm tra phải bao phủ cả hai mặt:

1. Reference phải trỏ đến đúng dữ liệu được xử lý, với biến đổi và digest hợp lệ.
2. Chữ ký trên `SignedInfo` phải hợp lệ với thuật toán và khóa tin cậy được cho phép.

Canonicalization đưa XML về biểu diễn theo quy tắc trước các phép kiểm tra tương ứng. Nó không làm mọi thay đổi văn bản trở nên vô hại. Việc pretty-print, thay đổi namespace, chuyển đổi tài liệu hoặc xử lý XML qua một lớp trung gian có thể ảnh hưởng đến kết quả.

### Nguy cơ xác minh một phần, sử dụng phần khác

Một bên nhận có thể gặp lỗi nếu nó:

```text
Tìm chữ ký đầu tiên → xác minh thành công
Tìm Assertion đầu tiên theo một truy vấn khác → dùng để tạo tài khoản
```

Hai truy vấn có thể không chọn cùng phần tử được bảo vệ. Đây là nhóm vấn đề liên quan đến XML signature wrapping và cách xử lý ID/cấu trúc XML không an toàn.

Giải pháp không phải tự bổ sung vài điều kiện tìm kiếm vào parser tùy biến. Cần dùng triển khai SAML được duy trì, cập nhật bản vá và cấu hình để nó xác minh đúng profile, reference và phần tử dùng tạo danh tính.

## 7. HTTP-Redirect và HTTP-POST có cách ký khác nhau

### 7.1. Redirect binding

Với HTTP-Redirect, chữ ký binding thường nằm trong các tham số URL, cùng các trường như:

```text
SAMLRequest=...
RelayState=...        (nếu có)
SigAlg=...
Signature=...
```

Chữ ký được tính theo chuỗi tham số và quy tắc encoding của binding. Không được lấy XML đã giải nén rồi kiểm tra như thể đây luôn là chữ ký XML nằm trong tài liệu.

Các lỗi thường gặp:

- Proxy hoặc một lớp trung gian thay đổi encoding query.
- Thư viện tái sắp xếp hoặc dựng lại tham số không đúng quy tắc.
- Hai bên không thống nhất thuật toán.
- Chỉ nhìn XML giải mã và kết luận request “không được ký” vì không thấy thẻ `Signature`.

Do đó, khi chẩn đoán Redirect binding, phải xem cả tham số binding theo cách được kiểm soát, không chỉ nội dung XML.

### 7.2. POST binding

Với HTTP-POST thường dùng trong Web Browser SSO, XML được mã hóa Base64 trong một form; chữ ký XML có thể nằm trong response hoặc assertion theo chính sách đã chọn.

Base64 không bảo vệ dữ liệu và không chứng minh nguồn phát hành. Trình duyệt gửi form đến ACS không thay thế việc SP xác minh SAML.

Không lấy cách ký của Redirect binding áp dụng cho một POST message hoặc ngược lại. Hãy để thư viện SAML xử lý binding đúng chuẩn.

## 8. Cấu hình phía Keycloak khi làm IdP

Với SAML client, các lựa chọn thường gặp liên quan đến:

| Mục tiêu | Nhãn cấu hình thường gặp | Hướng tác động |
|---|---|---|
| Yêu cầu SP ký request | Client Signature Required | Keycloak xác minh thông điệp từ client theo yêu cầu tương ứng |
| Ký response/tài liệu gửi cho SP | Sign Documents | Keycloak phát hành tài liệu có chữ ký theo luồng hỗ trợ |
| Ký riêng assertion | Sign Assertions | Keycloak ký assertion trước khi gửi cho SP |
| Mã hóa assertion | Encrypt Assertions | Keycloak dùng khóa công khai mã hóa của SP khi được cấu hình |
| Chọn thuật toán ký và định dạng khóa/chữ ký liên quan | Các trường thuật toán, chứng thư và khóa của cấu hình đang dùng | Thống nhất khả năng tương thích và chính sách |

Tên nhãn hoặc vị trí có thể thay đổi theo phiên bản; cần đọc chúng theo hướng thông điệp. Ví dụ, yêu cầu chữ ký client là kiểm tra chiều vào, không tự bật chữ ký chiều ra của Keycloak.

Một cấu hình minh họa về mặt chính sách:

```text
Client: reports-saml
Keycloak là: IdP
SP phải ký AuthnRequest: có
Khóa xác minh SP: chứng thư ký đã đăng ký
Keycloak ký Response: có
Keycloak ký Assertion: theo hợp đồng SP
Thuật toán: chọn từ tập được hai bên hỗ trợ và tổ chức cho phép
ACS: giới hạn đúng endpoint của ứng dụng
```

Đây không phải payload API. Cấu hình thực tế cần đối chiếu với metadata và khả năng của SP.

## 9. Cấu hình phía Keycloak khi làm SAML broker

Trong Identity Provider SAML, cần tách các yêu cầu:

| Mục tiêu | Hướng tin cậy |
|---|---|
| Ký AuthnRequest do Keycloak gửi đi | IdP ngoài tin cậy khóa công khai của Keycloak SP |
| Xác minh chữ ký nguồn ngoài | Keycloak tin cậy khóa ký của IdP ngoài |
| Yêu cầu assertion có chữ ký theo hợp đồng | Keycloak chỉ chấp nhận kết quả đáp ứng chính sách tương ứng |
| Yêu cầu/cho phép assertion được mã hóa | IdP dùng khóa công khai của Keycloak; Keycloak giữ khóa riêng giải mã |

Các nhãn như yêu cầu ký AuthnRequest, Validate Signature hoặc yêu cầu assertion được ký phải được hiểu theo vai trò Keycloak đang là SP. Không sao chép nguyên giá trị từ một SAML client rồi coi chúng có cùng chiều tác động.

Khi cần mã hóa, khóa giải mã và khóa xác minh chữ ký phục vụ hai mục đích khác nhau. Một số triển khai có thể sử dụng cùng vật liệu khóa theo cấu hình, nhưng không vì vậy mà nhầm chúng thành một quyền hoặc một thao tác.

Nếu nguồn ngoài ký response nhưng hợp đồng yêu cầu ký assertion, hai bên phải thống nhất lại cấu hình. Không khắc phục bằng cách chấp nhận bất kỳ dữ liệu nào sau khi tắt xác minh.

## 10. Chứng thư công khai không tự tạo ra quan hệ tin cậy

Một chứng thư X.509 thường được dùng để đóng gói khóa công khai trong metadata hoặc cấu hình SAML. Cần phân biệt:

| Đối tượng | Chức năng |
|---|---|
| Khóa riêng ký | Tạo chữ ký; phải được bảo vệ và chỉ bên phát hành được sử dụng |
| Chứng thư/khóa công khai ký | Cho bên nhận xác minh chữ ký |
| Khóa riêng giải mã | Đọc nội dung đã mã hóa cho bên nhận |
| Chứng thư/khóa công khai mã hóa | Cho bên gửi mã hóa dữ liệu dành cho bên nhận |
| Chứng thư TLS | Xác thực và bảo vệ kết nối HTTPS theo cơ chế TLS |

Chứng thư SAML và TLS không bắt buộc là cùng một chứng thư. Chúng cũng có thể có lịch xoay và nguồn tin cậy khác nhau.

### 10.1. KeyInfo là gợi ý, không phải quyền tự khai báo tin cậy

Một message có thể mang `KeyInfo`, chứng thư hoặc thông tin giúp chọn khóa. Bên nhận không được chấp nhận mọi khóa do message tự đưa vào.

Nếu làm như vậy, người gửi không được tin cậy có thể tự tạo khóa, tự ký dữ liệu và kèm khóa công khai của mình. Chữ ký sẽ đúng về mặt mật mã nhưng không chứng minh danh tính của đối tác đã đăng ký.

Khóa phải khớp nguồn tin cậy đã cấu hình: metadata được xác thực, chứng thư được đăng ký hoặc một cơ chế xác minh tin cậy được tổ chức phê duyệt.

### 10.2. Tự ký không đồng nghĩa không thể dùng cho SAML

Trong mô hình pin khóa/chứng thư từ metadata đã xác nhận, một chứng thư tự ký có thể phục vụ xác minh SAML. Điểm quyết định là cách phân phối và ràng buộc khóa với đúng bên tin cậy, không chỉ việc nó có chuỗi CA công cộng giống HTTPS hay không.

Ngược lại, một chứng thư được CA công cộng cấp cũng không tự cấp cho chủ sở hữu quyền phát hành assertion cho realm hoặc SP của tổ chức.

Cách kiểm tra hạn chứng thư và chuỗi chứng thư có thể khác nhau giữa các sản phẩm SAML. Không mặc nhiên suy ra hành vi từ trình duyệt HTTPS; cần có chính sách và kiểm chứng cụ thể về hết hạn, thay khóa và thu hồi tin cậy.

## 11. Metadata là tài liệu cấu hình bảo mật

Metadata có thể cung cấp entity ID, endpoint và các khóa dùng ký hoặc mã hóa. Import metadata giúp giảm lỗi nhập tay, nhưng cần kiểm tra:

1. Nguồn metadata có thực sự là đối tác đã xác nhận không.
2. Entity ID và endpoint có thuộc đúng môi trường không.
3. Khóa nào dùng để ký, khóa nào dùng để mã hóa.
4. Có nhiều khóa do đang xoay hay do cấu hình ngoài dự kiến.
5. Metadata có được ký và chữ ký metadata có được xác minh theo nguồn tin cậy phù hợp không.
6. Việc cập nhật là thủ công hay tự động, có cache và độ trễ nào.

HTTPS khi tải metadata bảo vệ kênh theo cấu hình TLS, nhưng không thay thế việc biết URL đó thuộc đúng đối tác và đúng mục đích. Tương tự, metadata có chữ ký chỉ hữu ích khi khóa ký metadata đã được thiết lập tin cậy.

Nhập metadata một lần không có nghĩa khóa mới của đối tác sẽ tự được chấp nhận về sau. Phải biết cơ chế thực tế của cả Keycloak và SP/IdP bên kia.

## 12. Thuật toán và chính sách tương thích

Chính sách nên chỉ cho phép các thuật toán đang được tổ chức chấp nhận và được cả hai bên triển khai đúng. Thuật toán ký, digest, canonicalization và cơ chế nhận diện khóa đều có thể gây lỗi tương thích.

Một nguyên tắc thực hành:

```text
Đối tác đề xuất thuật toán
→ kiểm tra chính sách được phép
→ kiểm tra Keycloak và sản phẩm đối tác hỗ trợ
→ kiểm thử hai chiều thông điệp cần ký
→ ghi lại hợp đồng
```

Không hạ xuống thuật toán yếu chỉ vì một cấu hình cũ đang dùng nó hoặc một bài hướng dẫn cũ có ví dụ như vậy. Nếu có ràng buộc hệ thống cũ, cần giải quyết rõ khả năng nâng cấp hoặc phạm vi tích hợp thay vì âm thầm giảm chính sách chung của realm.

Chữ ký và digest là hai phép kiểm tra khác nhau. Đổi một trường thuật toán không có nghĩa toàn bộ cấu hình mật mã đã thống nhất.

## 13. Xoay khóa có kế hoạch

Xoay khóa là thay đổi đồng thời ở bên phát hành và bên xác minh. Một kế hoạch hợp lý thường có các pha:

### Pha 1: chuẩn bị khóa mới

- Tạo hoặc đưa khóa mới vào hệ thống quản lý khóa được sử dụng.
- Xác định khóa nào sẽ dùng ký và phạm vi các client/provider chịu ảnh hưởng.
- Phân phối khóa công khai mới qua kênh tin cậy hoặc metadata theo cơ chế đã thống nhất.
- Kiểm tra bên nhận đã nạp khóa mới, bao gồm cache và nhiều nút của ứng dụng.

### Pha 2: chuyển sang phát hành bằng khóa mới

- Chuyển khóa ký theo cấu hình triển khai.
- Thực hiện các luồng đăng nhập và logout có chữ ký liên quan.
- Kiểm tra log lỗi và các SP/IdP quan trọng, không chỉ một client thử nghiệm.

### Pha 3: kết thúc thời gian chuyển tiếp

- Giữ khả năng xác minh khóa cũ trong thời gian cần thiết theo vòng đời thông điệp và chính sách.
- Với khóa giải mã, xem riêng khả năng còn nhận nội dung mã hóa cho khóa cũ trong thời gian chuyển tiếp.
- Gỡ khóa cũ khi đã đáp ứng điều kiện ngừng sử dụng.
- Lưu bằng chứng và cập nhật kiểm kê.

Không nhầm “khóa không còn dùng để ký mới” với “khóa công khai cũ phải bị xóa ngay khỏi mọi bên nhận”. Trong trường hợp lộ khóa, quy trình khẩn cấp có thể yêu cầu cắt tin cậy nhanh hơn và chấp nhận tác động dịch vụ; cần đánh giá riêng.

## 14. Khi nghi ngờ lộ khóa riêng

Khóa riêng ký bị lộ có thể cho phép phát hành thông điệp giả dưới danh tính bên sở hữu khóa nếu bên nhận vẫn tin khóa đó.

Ứng phó cần bao gồm:

- Ngừng sử dụng khóa bị nghi ngờ và tạo khóa thay thế.
- Cập nhật tin cậy tại các đối tác chịu ảnh hưởng.
- Đánh giá thông điệp, tài khoản, phiên và quyền có thể đã bị lạm dụng.
- Xử lý phiên/token theo phạm vi sự cố; đổi khóa không tự xóa mọi phiên ứng dụng đã được tạo trước đó.
- Xác định nguyên nhân lộ khóa và sửa đường quản lý khóa.

Không gửi khóa riêng trong email, ticket hoặc log để hỗ trợ bên kia xác minh. Một yêu cầu như vậy thể hiện nhầm lẫn về hướng sử dụng khóa và cần được sửa bằng việc phân phối khóa công khai đúng cách.

## 15. Ma trận kiểm chứng chữ ký và tin cậy

Bảng dưới là kế hoạch kiểm thử, không phải kết quả đã chạy:

| Trường hợp | Kết quả cần xác nhận |
|---|---|
| Request được ký đúng bằng khóa SP đã đăng ký | Keycloak chấp nhận nếu các điều kiện khác hợp lệ |
| Thiếu chữ ký khi yêu cầu chữ ký client | Bị từ chối |
| Request bị sửa sau khi ký | Bị từ chối |
| Response/assertion được ký bằng khóa IdP không tin cậy | Bị từ chối |
| Message kèm chứng thư tự chọn trong KeyInfo | Không được tự động chấp nhận như một bên tin cậy mới |
| Chữ ký đúng nhưng audience sai | Bị từ chối |
| Chữ ký đúng nhưng assertion hết hạn | Bị từ chối |
| Chỉ ký response trong khi SP yêu cầu assertion có chữ ký | Không được coi là đáp ứng hợp đồng |
| Redirect binding bị thay encoding tham số | Phát hiện lỗi xác minh, không chuyển sang bỏ kiểm tra |
| Khóa mới đã được phân phối | Cả hai phía và các nút liên quan xác minh đúng |
| Gỡ khóa cũ sau thời gian chuyển tiếp | Không còn chấp nhận thông điệp theo khóa đã bị loại khỏi tin cậy |
| Logout có chữ ký | Luồng logout tuân thủ chính sách riêng đã thống nhất |

Các thử nghiệm chỉnh sửa hoặc thiếu chữ ký nên thực hiện bằng tài khoản và môi trường thử nghiệm, với dữ liệu được kiểm soát. Không cần ghi nguyên assertion có dữ liệu cá nhân vào báo cáo để chứng minh một lỗi chữ ký.

## 16. Chẩn đoán lỗi mà không làm yếu cấu hình

| Triệu chứng | Kiểm tra ưu tiên |
|---|---|
| Không thấy Signature trong XML request | Request có dùng chữ ký Redirect binding qua query không? |
| Invalid signature sau khi thay khóa | Bên nhận đã có khóa mới chưa, có cache hoặc nhiều nút chưa cập nhật không? |
| Chữ ký đúng ở công cụ nhưng sản phẩm từ chối | Có khác chính sách thuật toán, reference, cấu trúc hoặc trust issuer không? |
| Ký response nhưng SP báo assertion chưa ký | SP yêu cầu chữ ký ở cấp assertion, không chỉ lớp response |
| Metadata tải được nhưng khóa không được dùng | Kiểm tra cơ chế cập nhật, key usage và cấu hình chọn khóa |
| Lỗi chỉ qua proxy | Query encoding, URL công khai và thay đổi thông điệp trên đường truyền |
| Chữ ký hợp lệ nhưng đăng nhập vẫn lỗi | Audience, recipient, request correlation, thời gian và NameID |

Trong quá trình chẩn đoán, thay đổi từng yếu tố có giả thuyết rõ ràng và giữ bằng chứng trước/sau. Tắt xác minh chữ ký chỉ làm mất một ranh giới tin cậy, không chứng minh đã sửa nguyên nhân tích hợp.

Một cấu hình SAML đáng tin cậy mô tả được cả hai chiều: ai ký bằng khóa nào và bên nào được phép tin khóa đó cho loại thông điệp nào. Ký request, ký response và ký assertion là các quyết định riêng, phải khớp vai trò Keycloak, binding, hợp đồng của đối tác và vòng đời quản lý khóa.