# SAML sai chữ ký, metadata, audience hoặc thời gian

## 1. Mục tiêu và cách tiếp cận

Một giao dịch SAML có thể thất bại dù người dùng đã xác thực thành công ở nhà cung cấp danh tính. Ứng dụng có thể báo chữ ký không hợp lệ, assertion không dành cho mình, response đã hết hạn hoặc không tìm thấy yêu cầu đăng nhập tương ứng.

Các lỗi này xuất hiện ở những lớp kiểm tra khác nhau. Thay đổi khóa không giải quyết audience sai; tăng sai lệch đồng hồ không sửa được metadata cũ; tắt kiểm tra chữ ký chỉ che lỗi bằng cách phá vỡ quan hệ tin cậy.

Bài học giúp người học:

- Xác định Keycloak đang là Identity Provider hay đang tiếp nhận SAML từ IdP bên ngoài.
- Phân biệt chữ ký Response, chữ ký Assertion, mã hóa và chữ ký theo binding.
- Đối chiếu metadata, entity ID, endpoint và khóa được tin.
- Kiểm tra audience, recipient, destination và liên kết request/response.
- Phân tích thời gian hiệu lực, đồng hồ và chống replay.
- Xây dựng kiểm thử hợp lệ và kiểm thử phải bị từ chối.

Nội dung sử dụng mô hình SAML chung và cấu hình IAM, không phụ thuộc ngôn ngữ lập trình hoặc framework ứng dụng.

## 2. Xác định bên phát và bên kiểm tra

Trong SAML, Identity Provider (IdP) xác thực người dùng và phát hành thông tin xác thực; Service Provider (SP) tiếp nhận bằng chứng đó để tạo phiên của ứng dụng.

Keycloak có thể tham gia theo những vai trò khác nhau:

| Tình huống | Vai trò Keycloak | Bên cần kiểm tra bằng chứng |
|---|---|---|
| Ứng dụng dùng client SAML trong Keycloak | IdP | Ứng dụng SP kiểm tra response/assertion do Keycloak phát hành |
| Keycloak liên kết một IdP SAML bên ngoài | SP trong giao dịch broker | Keycloak kiểm tra response/assertion của IdP bên ngoài |
| SP ký AuthnRequest gửi đến Keycloak | IdP nhận yêu cầu có chữ ký | Keycloak kiểm tra chữ ký request theo cấu hình |
| Keycloak gửi AuthnRequest có chữ ký đến IdP ngoài | SP phát request | IdP ngoài kiểm tra chữ ký request của Keycloak |

Trước khi sửa, ghi rõ: **đối tượng nào bị từ chối, ai phát hành và ai đang kiểm tra?**

Một thông báo “signature invalid” ở ứng dụng không mặc nhiên là lỗi broker của Keycloak. Ngược lại, nếu Keycloak từ chối assertion từ IdP ngoài, thay khóa mà SP ứng dụng dùng để tin Keycloak có thể không liên quan.

## 3. Luồng SAML và các điểm kiểm tra

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant S as Service Provider
    participant I as Identity Provider
    B->>S: Mở tài nguyên cần xác thực
    S-->>B: AuthnRequest và trạng thái giao dịch
    B->>I: Gửi AuthnRequest theo binding
    I->>I: Kiểm tra request và xác thực người dùng
    I-->>B: SAMLResponse chứa Assertion
    B->>S: Gửi response tới ACS
    S->>S: Kiểm tra cấu trúc, trust, chữ ký và điều kiện
    S->>S: Kiểm tra request correlation và chống replay
    S-->>B: Tạo phiên ứng dụng hoặc từ chối
```

ACS là Assertion Consumer Service, endpoint SP nhận response xác thực. Endpoint SSO của IdP và ACS của SP có vai trò khác nhau.

Một SAMLResponse có trạng thái giao thức thành công chưa bảo đảm nó được SP chấp nhận. SP vẫn phải kiểm tra mật mã và toàn bộ điều kiện cần thiết trước khi dùng thông tin trong assertion.

## 4. Thu thập dữ liệu chẩn đoán an toàn

Một response SAML thường chứa thông tin nhận dạng và thuộc tính người dùng. Base64 là cách biểu diễn dữ liệu, không phải mã hóa bảo mật. Không dán response thật vào công cụ giải mã công khai.

Thu thập có giới hạn:

- Phiên bản và bản phân phối Keycloak.
- Realm, client hoặc Identity Provider alias liên quan.
- Entity ID dự kiến của IdP và SP.
- Binding được sử dụng ở từng chiều.
- Endpoint SSO, ACS và URL công khai thực tế.
- Mã giao dịch hoặc request ID đã được xử lý theo chính sách dữ liệu.
- Lỗi đầu tiên từ bên kiểm tra, thời điểm và instance xử lý.
- Metadata tin cậy cùng thời điểm cập nhật gần nhất.
- Dấu vân tay khóa/chứng chỉ dự kiến, không lấy private key.
- Thay đổi gần đây về khóa, proxy, hostname, thời gian hoặc phiên bản.

Công cụ mạng trình duyệt có thể giúp lần theo form POST hoặc redirect. HAR và log có thể chứa assertion, cookie, RelayState và các thuộc tính cá nhân; chỉ chia sẻ bản đã làm sạch trong phạm vi được phép.

Để kiểm tra chữ ký, cần bảo toàn dữ liệu gốc và dùng thư viện/công cụ SAML đã được lựa chọn. Một bản XML đã được chỉnh sửa cho dễ đọc chỉ nên dùng để quan sát, không thay thế bản gốc trong phép kiểm chứng.

## 5. Metadata là hợp đồng liên kết

Metadata mô tả các định danh, vai trò, endpoint, binding và khóa mà hai bên sử dụng để thiết lập trust. Có một file metadata đúng cấu trúc XML chưa chứng minh nội dung của nó đúng hoặc đáng tin.

Các thành phần cần đối chiếu:

| Thông tin | Cần kiểm tra |
|---|---|
| `entityID` | Có đúng thực thể IdP/SP theo hợp đồng không? |
| Vai trò IdP/SP | Metadata có mô tả đúng vai trò đang cấu hình không? |
| Endpoint | Host, scheme, port, path và môi trường có đúng không? |
| Binding | Hai bên có hỗ trợ đúng binding đã chọn không? |
| ACS và lựa chọn endpoint | Có dùng đúng địa chỉ, index hoặc mặc định theo cấu hình không? |
| Khóa ký | Có chứa khóa được phép xác minh chữ ký hiện tại không? |
| Khóa mã hóa | Có đúng khóa dành cho bên nhận cần giải mã không? |
| Hạn hoặc chính sách làm mới metadata | Metadata có còn phù hợp và được cập nhật theo chính sách không? |

### 5.1. Entity ID không phải tên hiển thị

Entity ID là định danh giao thức. Nó có thể trông giống URL nhưng không nên tự suy ra từ tên ứng dụng, URL trang chủ hoặc tên realm.

Khi Keycloak làm IdP cho một client SAML, Client ID thường cần khớp entity ID mà SP sử dụng theo cấu hình liên kết. Khi Keycloak làm SP trong broker, lấy SP entity ID và endpoint từ cấu hình/metadata của chính tích hợp đó.

Không giả định entity ID SAML luôn bằng issuer OIDC hoặc bằng một endpoint đăng nhập cụ thể. Dùng giá trị mà hai bên đã công bố và tin cậy cho giao dịch SAML.

### 5.2. Metadata phải có nguồn tin cậy

Không tải metadata từ một URL do request không tin cậy tự cung cấp rồi dùng ngay khóa bên trong. Quy trình nhập hoặc làm mới metadata cần xác thực nguồn theo cơ chế đã chọn, chẳng hạn kênh quản trị được bảo vệ hoặc chữ ký metadata với khóa tin cậy.

Nếu import metadata chỉ tạo cấu hình tại một thời điểm, thay đổi metadata ở phía phát chưa chắc tự cập nhật cấu hình phía nhận. Cần biết bản triển khai dùng import tĩnh hay làm mới tự động, với chu kỳ và chính sách lỗi nào.

Metadata có nhiều entity cũng cần chọn đúng entity. Không lấy khóa đầu tiên trong file rồi coi đó là khóa của đối tác cần kiểm tra.

## 6. Chữ ký Response và chữ ký Assertion

Một SAMLResponse có thể bao bọc một hoặc nhiều Assertion. Response và Assertion là các đối tượng khác nhau và có thể có chữ ký độc lập.

| Đối tượng có chữ ký | Ý nghĩa cần đánh giá |
|---|---|
| Response | Bảo vệ đối tượng Response theo tham chiếu và quy tắc chữ ký |
| Assertion | Bảo vệ Assertion cụ thể được ký |
| Cả hai | Mỗi chữ ký cần được xử lý theo chính sách và thư viện sử dụng |

Hai bên phải thống nhất đối tượng nào cần ký và bên nhận yêu cầu gì. Nếu SP yêu cầu Assertion có chữ ký nhưng IdP chỉ ký Response, lỗi không nhất thiết do sai khóa; có thể do chính sách ký không khớp.

Ngược lại, “tìm thấy một chữ ký hợp lệ ở đâu đó trong XML” không đủ. Thư viện phải bảo đảm phần dữ liệu mà ứng dụng sử dụng là đúng đối tượng đã được xác minh, tránh nhầm tham chiếu hoặc tấn công chèn/wrapping chữ ký.

Không tự xây bộ kiểm tra XML Signature bằng cách tìm thẻ `Signature` rồi xác minh một chuỗi tùy ý. Sử dụng thư viện SAML được duy trì, cấu hình an toàn và giới hạn kiểu thông điệp được chấp nhận.

### 6.1. Chứng chỉ trong message không tự tạo trust

Một message có thể chứa thông tin khóa trong `KeyInfo`. Điều đó có thể giúp lựa chọn khóa, nhưng không có nghĩa bất kỳ chứng chỉ nào được nhúng cũng được tin.

Bên nhận phải xác định khóa hợp lệ theo metadata hoặc cơ chế trust đã cấu hình. Nếu chỉ dùng khóa do chính message cung cấp mà không kiểm tra quan hệ tin cậy, một bên không được phép cũng có thể tự ký message của mình.

### 6.2. Mã hóa và ký có mục đích khác nhau

Mã hóa assertion nhằm hạn chế bên có thể đọc nội dung. Chữ ký giúp xác thực nguồn và toàn vẹn theo trust đã thiết lập.

Giải mã thành công không thay thế kiểm tra chữ ký và điều kiện assertion. Khóa mã hóa/giải mã cũng không mặc nhiên là khóa ký/xác minh mà cấu hình hiện tại yêu cầu.

## 7. Binding ảnh hưởng cách kiểm tra chữ ký

### 7.1. HTTP-POST

Trong các luồng phổ biến, SAMLResponse được Base64 rồi gửi trong form POST đến ACS. Chữ ký XML bên trong đối tượng được xử lý theo XML Signature và hồ sơ SAML tương ứng.

Việc Base64 decode giúp đọc XML, nhưng không phải bước xác thực. Không chỉnh sửa nội dung, serialize lại rồi dùng bản mới để kết luận chữ ký của bản gốc sai.

XML Signature sử dụng các phép biến đổi và canonicalization đã quy định. Một thay đổi ở nội dung, namespace hoặc cách xử lý XML có thể ảnh hưởng kiểm chứng; một thay đổi hình thức không phải lúc nào cũng có cùng tác động. Hãy dùng dữ liệu gốc cùng công cụ hiểu đúng quy tắc, thay vì suy luận bằng mắt.

### 7.2. HTTP-Redirect

Với thông điệp được ký theo HTTP-Redirect binding, chữ ký liên quan đến các tham số query theo quy tắc binding, bao gồm dữ liệu SAML, `RelayState` nếu có và `SigAlg` theo thứ tự/cách mã hóa quy định.

Ví dụ hình thức dữ liệu tham gia ký:

```text
SAMLRequest=...&RelayState=...&SigAlg=...
```

Đây không phải chuỗi có thể tùy ý giải mã rồi mã hóa lại. Nếu proxy hoặc middleware thay đổi encoding, thay `+`, khoảng trắng, dấu phần trăm hoặc cách chuyển tiếp tham số, chữ ký có thể không còn khớp.

Không dùng quy trình kiểm tra chữ ký XML của POST để thay thế kiểm tra chữ ký query của Redirect. Trước tiên xác định binding và đối tượng thực sự đang bị từ chối.

## 8. Chẩn đoán lỗi chữ ký theo thứ tự

1. **Đúng message và bên phát:** Response có thực sự đến từ IdP đã cấu hình cho giao dịch này không?
2. **Đúng chính sách đối tượng ký:** Bên nhận đòi Response ký, Assertion ký hay yêu cầu khác?
3. **Đúng khóa tin cậy:** Metadata/cấu hình chứa khóa ký hiện tại của bên phát chưa?
4. **Đúng thuật toán được phép:** Thuật toán chữ ký và digest có phù hợp chính sách hai bên không?
5. **Đúng binding:** Đang kiểm tra XML Signature hay chữ ký query theo Redirect?
6. **Dữ liệu không bị biến đổi ngoài giao thức:** Proxy, WAF hoặc middleware có sửa message không?
7. **Thư viện và cấu hình an toàn:** Có hỗ trợ hồ sơ được sử dụng và đã được cập nhật không?

Không bật thuật toán yếu chỉ vì một hệ thống cũ vẫn dùng nó. Nếu có yêu cầu tương thích, phải có đánh giá và kế hoạch thay thế đáp ứng chính sách của tổ chức.

### 8.1. Xoay khóa là nguyên nhân phổ biến

IdP có thể chuyển sang khóa ký mới trong khi SP vẫn giữ chứng chỉ cũ. Ngược lại, metadata mới có thể đã được công bố nhưng cache của một SP hoặc một nút chưa làm mới.

Một kế hoạch xoay khóa cần bảo đảm:

- Bên nhận biết khóa mới trước thời điểm sử dụng theo cơ chế được hỗ trợ.
- Khóa cũ được giữ đủ lâu để xử lý những message còn hợp lệ trong cửa sổ chuyển đổi.
- Tất cả nút và đối tác liên quan đã cập nhật.
- Có cách nhận diện khóa đang được sử dụng mà không lộ private key.
- Việc loại bỏ khóa cũ tuân theo thời hạn và quy trình đã định.

Chứng chỉ ký SAML và chứng chỉ TLS của website phục vụ mục đích khác nhau. Thay chứng chỉ HTTPS không tự cập nhật khóa SAML được đối tác tin.

Thời hạn chứng chỉ và cách kiểm tra chuỗi chứng chỉ còn phụ thuộc mô hình trust và thư viện. Không nhầm thời hạn chứng chỉ với `NotOnOrAfter` của assertion, cũng không giả định mọi triển khai SAML đều sử dụng xác thực PKI giống một trình duyệt HTTPS.

## 9. Audience, issuer, destination và recipient

Các trường này cùng liên quan đến đối tượng nhận nhưng không thể thay thế lẫn nhau.

| Trường | Câu hỏi được kiểm tra |
|---|---|
| Issuer | Ai phát hành Response hoặc Assertion này? |
| AudienceRestriction | Assertion được phép sử dụng bởi audience nào? |
| Destination | Response được gửi đến endpoint nào theo ngữ cảnh giao thức? |
| SubjectConfirmationData Recipient | Bên nhận bằng chứng subject confirmation là endpoint nào? |
| `InResponseTo` | Response hoặc bằng chứng này liên quan đến AuthnRequest nào? |

Trong một liên kết SSO thông thường, audience mong đợi thường là SP entity ID, còn recipient/destination thường liên quan đến ACS. Không điền ACS vào audience chỉ vì đó là URL nhìn thấy trong form POST.

Ví dụ khái niệm:

```text
IdP entity ID:  https://idp.example.com/entity
SP entity ID:   https://portal.example.com/saml/entity
ACS:            https://portal.example.com/saml/acs

Expected issuer:    IdP entity ID
Expected audience:  SP entity ID
Expected recipient: ACS phù hợp với giao dịch
```

Đây là ví dụ giá trị theo hợp đồng, không khẳng định mọi hệ thống phải dùng đường dẫn như trên.

Nếu assertion chứa nhiều `AudienceRestriction`, cần xử lý đúng ngữ nghĩa SAML thay vì coi tất cả audience là một danh sách tùy chọn duy nhất. Thư viện phải thực thi các điều kiện phù hợp; ứng dụng không nên bỏ qua restriction chỉ vì tìm thấy tên mình ở một vị trí nào đó.

### 9.1. Hostname và reverse proxy

Một SP phía sau proxy có thể gửi AuthnRequest với ACS công khai nhưng tự tính expected recipient từ URL nội bộ. Hoặc metadata của Keycloak được tạo với hostname cũ, dẫn đến issuer/endpoint không khớp hợp đồng.

Đối chiếu scheme, host, port và prefix ở cả hai phía. Không sửa bằng cách bỏ kiểm tra destination hoặc cho phép mọi ACS. Sửa cách mỗi bên nhận biết URL công khai và cấu hình endpoint được phép.

## 10. Thời gian hiệu lực có nhiều lớp

Các trường thời gian cần được đọc trong ngữ cảnh của chúng:

| Thông tin | Ý nghĩa |
|---|---|
| `IssueInstant` | Thời điểm thông điệp hoặc assertion được phát hành |
| Conditions `NotBefore` | Chưa được sử dụng trước thời điểm này |
| Conditions `NotOnOrAfter` | Không còn hợp lệ tại hoặc sau thời điểm này |
| SubjectConfirmationData `NotOnOrAfter` | Giới hạn cho cách xác nhận subject tương ứng |
| `SessionNotOnOrAfter` nếu có | Giới hạn phiên được mô tả trong ngữ cảnh liên quan |
| Tuổi request và trạng thái giao dịch tại SP | SP còn chấp nhận response cho request đó không? |

Một assertion có thể còn nằm trong Conditions nhưng đã vượt giới hạn của SubjectConfirmationData. Không chỉ kiểm tra một mốc thời gian rồi chấp nhận toàn bộ message.

Ví dụ:

```text
Conditions:
  NotBefore     = 10:00:00Z
  NotOnOrAfter  = 10:05:00Z

SubjectConfirmationData:
  NotOnOrAfter  = 10:02:00Z

SP nhận lúc 10:03:00Z
```

Không thể kết luận “assertion còn hạn đến 10:05” là đủ cho bearer confirmation đang xét. Các điều kiện tương ứng đều cần được đáp ứng.

### 10.1. Sai lệch đồng hồ

Kiểm tra đồng hồ thực tế trên IdP, SP và các nút liên quan; xác định chúng có đồng bộ với nguồn thời gian tin cậy không. Timestamp SAML được biểu diễn theo quy tắc giao thức, thường có UTC rõ ràng; không lấy múi giờ hiển thị trên màn hình làm bằng chứng đồng hồ hệ thống đúng.

Một khoảng clock skew nhỏ có thể xử lý sai lệch được chấp nhận giữa các hệ thống. Khoảng này phải có chủ đích và được kiểm thử, không dùng để che một đồng hồ lệch nhiều phút hoặc giờ.

Tăng skew làm rộng cửa sổ chấp nhận bằng chứng, nên cần xét cùng chống replay và thời gian hiệu lực. Không tăng hàng giờ chỉ để làm một response cũ được chấp nhận.

### 10.2. Độ trễ và thao tác người dùng

Người dùng có thể để form đăng nhập mở lâu, quay lại tab cũ hoặc gửi lại POST sau khi tải lại trang. Một message được phát hành cho một thời điểm/giao dịch cũ không nên được tái sử dụng tùy ý.

Xác định độ trễ nằm trước hay sau lúc phát assertion. Không phải toàn bộ thời gian người dùng nhập mật khẩu đều nằm trong cùng một cửa sổ assertion, vì thời điểm phát hành phụ thuộc luồng cụ thể.

## 11. Liên kết giao dịch và chống replay

Trong SP-initiated SSO, SP cần giữ trạng thái AuthnRequest và kiểm tra response theo `InResponseTo` cùng các điều kiện liên quan. Nếu request đã hết hạn, đã được sử dụng hoặc không tồn tại ở nút nhận, một response có chữ ký đúng vẫn có thể bị từ chối.

Nguyên nhân thường gặp:

- Callback tới nút SP không có trạng thái giao dịch.
- Kho phiên/giao dịch không được chia sẻ theo kiến trúc cụm.
- Cookie liên kết phiên không được gửi ở POST từ site khác.
- Người dùng gửi lại form hoặc quay lại một response cũ.
- Thời gian sống giao dịch quá ngắn so với yêu cầu thực tế.

IdP-initiated SSO có điều kiện tiếp nhận khác vì có thể không có AuthnRequest trước đó. Chỉ chấp nhận luồng này khi được thiết kế và cấu hình rõ ràng; không tắt kiểm tra correlation cho mọi giao dịch để làm một ca thử hoạt động.

SP cần cơ chế chống sử dụng lại assertion/response theo hồ sơ áp dụng. Trong triển khai nhiều nút, cache chống replay và trạng thái giao dịch phải hoạt động phù hợp trên phạm vi cụm; một message không được chấp nhận lại chỉ vì lần thứ hai đến nút khác.

## 12. Bảng chẩn đoán theo triệu chứng

| Dấu hiệu | Hướng kiểm tra trước |
|---|---|
| Lỗi ngay sau khi IdP xoay khóa | Metadata, khóa tin cậy, cache và tính đồng nhất giữa các nút |
| Lỗi yêu cầu assertion phải có chữ ký | Chính sách ký Response/Assertion ở hai phía |
| Chỉ request Redirect lỗi chữ ký | Query encoding, tham số ký, proxy/WAF và binding |
| Audience không khớp | SP entity ID, Client ID liên quan và realm/môi trường |
| Destination hoặc recipient sai | ACS công khai, proxy headers, hostname và prefix |
| Assertion “not yet valid” | Đồng hồ, NotBefore và skew |
| Assertion hết hạn | Các giới hạn thời gian, độ trễ và message cũ |
| Không tìm thấy request | InResponseTo, cookie, kho giao dịch hoặc response không được yêu cầu |
| Lỗi không đều theo nút | Cấu hình trust, đồng hồ, cache hoặc trạng thái cụm không đồng nhất |
| Giải mã thất bại | Khóa riêng của bên nhận và khóa mã hóa được bên phát sử dụng |

Không chẩn đoán mọi lỗi thành “SAML cấu hình sai”. Chỉ ra trường hoặc điều kiện đầu tiên bị từ chối giúp thu hẹp sửa đổi và kiểm thử.

## 13. Quy trình xử lý có kiểm soát

1. Xác định vai trò Keycloak và đối tượng bị từ chối.
2. Tái hiện một giao dịch mới bằng tài khoản thử nghiệm.
3. Thu bản gốc cần thiết và thông tin lỗi đã giới hạn dữ liệu.
4. Đối chiếu metadata, entity ID, endpoint và binding.
5. Xác minh chính sách ký và khóa được tin theo đúng đối tượng.
6. Kiểm tra issuer, audience, destination và recipient.
7. Kiểm tra thời gian, correlation và replay.
8. Xác nhận mọi nút sử dụng cùng cấu hình phù hợp.
9. Sửa một nguyên nhân đã có bằng chứng, rồi chạy lại luồng mới.
10. Chạy cả ca hợp lệ và các ca phải bị từ chối trước khi mở rộng triển khai.

Không replay một assertion thật nhiều lần để chứng minh đăng nhập “đã ổn”. Assertion có thể chỉ được phép dùng trong điều kiện và số lần nhất định; các lần tiếp theo thất bại có thể là hành vi đúng.

## 14. Ma trận kiểm thử sau khi sửa

| Ca kiểm thử | Kết quả cần có |
|---|---|
| Message đúng khóa, đúng audience, còn hạn | Được chấp nhận khi các điều kiện còn lại đạt |
| Message bị sửa ở phần dữ liệu được ký | Bị từ chối |
| Message ký bằng khóa không được tin | Bị từ chối dù chữ ký mật mã tự thân hợp lệ |
| Thiếu chữ ký ở đối tượng bắt buộc | Bị từ chối |
| Audience thuộc SP hoặc tenant khác | Bị từ chối |
| Recipient/destination ngoài endpoint hợp lệ | Bị từ chối theo hồ sơ và chính sách |
| Chưa đến NotBefore hoặc đã đến NotOnOrAfter | Xử lý đúng giới hạn và skew đã cấu hình |
| InResponseTo không thuộc giao dịch hợp lệ | Bị từ chối trong luồng yêu cầu correlation |
| Gửi lại message đã sử dụng | Bị ngăn theo chính sách chống replay |
| Xoay khóa trong giai đoạn chuyển tiếp | Khóa được phép hoạt động đúng và khóa bị loại không còn được tin |
| Chuyển giữa các nút | Trust, thời gian và trạng thái nhất quán |
| POST từ site khác trong trình duyệt mục tiêu | Cookie/giao dịch được xử lý đúng, không cần bỏ kiểm tra correlation |

Nếu có assertion mã hóa, thêm ca dùng đúng/sai khóa giải mã. Nếu dùng cả POST và Redirect, kiểm thử riêng từng binding nằm trong phạm vi hỗ trợ.

## 15. Bài tập phân tích

Một ứng dụng SAML sử dụng Keycloak làm IdP. Sau khi chuyển sang tên miền mới và xoay khóa, ứng dụng báo lỗi không đều.

Dữ liệu thu được:

```text
SP entity ID đã cấu hình:
  https://portal.example.com/saml/entity

Audience trong assertion mới:
  https://portal-old.example.com/saml/entity

Khóa ký đang dùng tại Keycloak:
  khóa thế hệ mới

Metadata trên SP node A:
  có khóa mới

Metadata trên SP node B:
  chỉ có khóa cũ

Đồng hồ SP:
  lệch trong phạm vi chính sách cho phép
```

Hãy giải thích:

1. Vì sao cập nhật khóa trên node B chưa đủ để mọi đăng nhập thành công?
2. Cần thay đổi hợp đồng entity ID ở phía nào và theo quyết định chuyển đổi nào?
3. Vì sao tăng clock skew không liên quan đến hai sai lệch quan sát được?
4. Làm sao kiểm thử cả hai nút mà không tắt xác minh chữ ký?
5. Cần kế hoạch gì để loại bỏ entity ID và khóa cũ sau giai đoạn chuyển tiếp?

Một cách giải quyết hợp lý là tách hai nguyên nhân: trust key không đồng nhất giữa các nút và audience không còn khớp hợp đồng SP. Sửa từng nguyên nhân theo kế hoạch chuyển đổi, rồi xác nhận giao dịch mới trên toàn cụm với đầy đủ kiểm tra.

## 16. Nguyên tắc ghi nhớ

SAML được chấp nhận khi đúng nguồn tin, đúng đối tượng được ký, đúng bên nhận, đúng giao dịch và đúng thời điểm. Chữ ký hợp lệ là một điều kiện quan trọng nhưng không bao phủ mọi điều kiện còn lại.

Hãy dùng metadata từ nguồn tin cậy, giữ entity ID và endpoint nhất quán, quản lý xoay khóa, đồng bộ thời gian và kiểm tra chống replay trên toàn cụm. Khi có lỗi, sửa điều kiện bị vi phạm thay vì tắt hàng loạt kiểm tra để làm đăng nhập đi qua.