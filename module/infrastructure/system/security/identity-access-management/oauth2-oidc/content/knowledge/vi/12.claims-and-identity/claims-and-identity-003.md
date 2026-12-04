# Public subject và pairwise subject

Trong OpenID Connect (OIDC), claim **`sub` (subject)** là định danh của người dùng cuối do OpenID Provider (OP) phát hành. Relying Party (RP) dùng định danh này để nhận biết chủ thể đã được xác thực. OIDC định nghĩa hai kiểu subject identifier: **public** và **pairwise**. Public subject giữ cùng một giá trị `sub` cho người dùng giữa các client của cùng issuer; pairwise subject tạo giá trị khác nhau theo từng nhóm client (sector), giúp hạn chế việc các ứng dụng không liên quan liên kết hoạt động của cùng một người chỉ bằng `sub`.

Lựa chọn kiểu subject ảnh hưởng trực tiếp đến quyền riêng tư, khả năng liên kết tài khoản và thiết kế tích hợp. Public subject thuận tiện khi nhiều ứng dụng cần nhận ra cùng một người bằng một định danh chung. Pairwise subject giảm khả năng đối chiếu danh tính giữa các ứng dụng độc lập, nhưng đòi hỏi hệ thống có chiến lược liên kết tài khoản và quản lý thay đổi sector rõ ràng.

Chủ đề này thuộc phạm vi bảo mật danh tính và truy cập OAuth 2.0/OIDC tổng quát. Các khái niệm áp dụng cho web server, SPA, native app, API và dịch vụ; không phụ thuộc Java, Spring hay một framework cụ thể. OAuth 2.0 cung cấp cơ chế ủy quyền, còn OIDC bổ sung thông tin xác thực người dùng và subject identifier.

## 1. Subject (`sub`) trong OIDC là gì?

`sub` là claim định danh chủ thể trong ID token. Trong luồng đăng nhập OIDC thông thường, chủ thể là End-User đã được OP xác thực. Giá trị `sub` do OP cấp và được RP sử dụng như một định danh opaque: RP có thể lưu, so sánh và liên kết nó với tài khoản nội bộ, nhưng không nên cố giải mã hoặc suy luận thông tin cá nhân từ chuỗi này.

Ví dụ payload ID token sau khi đã được xác minh:

```json
{
  "iss": "https://identity.example.com",
  "sub": "00u8f31a2b9c",
  "aud": "employee-portal",
  "iat": 1796396400,
  "exp": 1796400000
}
```

Trong ví dụ, `iss` xác định OP đã phát hành token, còn `sub` xác định chủ thể trong miền định danh của OP. RP nên dùng cặp `(iss, sub)` làm khóa định danh bên ngoài. Chỉ dùng `sub` mà bỏ qua issuer có thể khiến hai tài khoản từ hai OP khác nhau bị ghép nhầm nếu chúng tình cờ có cùng chuỗi subject.

Theo OIDC, `sub` là chuỗi phân biệt chữ hoa/chữ thường, có tính duy nhất trong phạm vi issuer và không được tái sử dụng cho một người dùng khác. RP phải coi giá trị này là opaque và không tự chuẩn hóa chữ hoa/thường, cắt bỏ ký tự hoặc diễn giải nó như email/tên đăng nhập.

### 1.1. `sub` không phải email hoặc tên hiển thị

Một số claim khác có thể mô tả người dùng như `email`, `name`, `preferred_username` hoặc `phone_number`. Các giá trị này có thể thay đổi, có thể không duy nhất hoặc có thể chưa được xác minh. Chúng phù hợp để hiển thị hoặc liên hệ theo chính sách, nhưng không phải khóa định danh OIDC thay thế cho `(iss, sub)`.

Ví dụ, người dùng đổi email hoặc được tổ chức cấp lại tên đăng nhập. Tài khoản OIDC vẫn có thể giữ nguyên `sub`. Ngược lại, cùng một email có thể xuất hiện tại hai issuer hoặc được tái sử dụng theo chính sách của tổ chức. Nếu RP tự động ghép tài khoản chỉ bằng email, kẻ tấn công có thể lợi dụng khác biệt về quy trình xác minh email hoặc vòng đời tài khoản để chiếm liên kết.

### 1.2. `sub` trong ID token và UserInfo

RP có thể lấy thêm claim người dùng từ UserInfo endpoint bằng access token. Khi gọi UserInfo, RP phải kiểm tra `sub` trong phản hồi trùng khớp chính xác với `sub` của ID token đã xác minh. Nếu hai giá trị khác nhau, RP phải từ chối phản hồi UserInfo vì dữ liệu có thể thuộc về chủ thể khác.

Quy tắc này đặc biệt quan trọng khi OP hỗ trợ nhiều kiểu subject hoặc nhiều client. RP không được tự ghép dữ liệu UserInfo với tài khoản đang đăng nhập chỉ vì email hoặc tên hiển thị giống nhau.

## 2. Public subject identifier

Với kiểu **public**, OP phát hành cùng một giá trị `sub` cho một End-User đối với mọi client của issuer sử dụng public subject. Vì vậy, các RP khác nhau có thể nhận ra rằng hai lần đăng nhập thuộc cùng một người bằng cách so sánh subject, nếu họ có khả năng trao đổi dữ liệu.

Ví dụ cùng một người đăng nhập vào hai ứng dụng:

| Ứng dụng | Issuer | Subject nhận được |
| --- | --- | --- |
| Cổng nhân sự | `https://identity.example.com` | `user-48291` |
| Cổng đào tạo | `https://identity.example.com` | `user-48291` |
| Cổng dịch vụ | `https://identity.example.com` | `user-48291` |

Các RP có thể đối chiếu cùng `sub` để nhận biết một chủ thể chung trong miền issuer đó. Điều này hữu ích khi nhiều ứng dụng thuộc cùng một tổ chức cần liên kết tài khoản hoặc áp dụng chính sách thống nhất.

### 2.1. Lợi ích của public subject

- **Liên kết tài khoản đơn giản hơn:** các ứng dụng trong cùng hệ sinh thái có thể nhận biết một chủ thể bằng cùng cặp `(iss, sub)`.
- **Hỗ trợ trải nghiệm đa ứng dụng:** hệ thống có thể liên kết hồ sơ hoặc quyền theo một định danh chung, sau khi áp dụng quy trình và chính sách phù hợp.
- **Đơn giản hóa tích hợp nội bộ:** tổ chức có thể dùng một định danh ổn định để đối chiếu tài khoản giữa các RP thuộc cùng miền tin cậy.
- **Hỗ trợ quản trị tập trung:** việc đối chiếu danh tính giữa các ứng dụng có thể thuận tiện hơn khi có nhu cầu nghiệp vụ hợp lệ.

### 2.2. Rủi ro quyền riêng tư

Public subject tạo ra một định danh chung giữa các ứng dụng của cùng issuer. Nếu hai RP chia sẻ dữ liệu hoặc cùng một bên thu thập dữ liệu từ nhiều RP, họ có thể liên kết hoạt động của một người dùng mà không cần dựa vào email. Điều này làm tăng khả năng lập hồ sơ hành vi và theo dõi chéo ứng dụng.

Public subject không có nghĩa là định danh này dùng chung giữa mọi OP trên Internet. Phạm vi của nó vẫn thuộc issuer phát hành. Tuy nhiên, trong hệ sinh thái có nhiều ứng dụng, khả năng liên kết giữa RP vẫn là một rủi ro cần cân nhắc.

Nên chọn public subject khi có yêu cầu nghiệp vụ rõ ràng về định danh chung, các RP thuộc cùng miền quản trị/tin cậy và tổ chức có cơ sở pháp lý, mục đích sử dụng cùng biện pháp quản trị dữ liệu phù hợp. Không chọn chỉ vì cách triển khai đơn giản hơn.

## 3. Pairwise subject identifier

Với kiểu **pairwise**, OP phát hành một giá trị `sub` khác nhau cho cùng một người dùng ở các **sector** khác nhau. Sector là nhóm client được OP xác định theo cấu hình OIDC. Mục tiêu là ngăn các RP không liên quan dễ dàng liên kết cùng một người dùng bằng cách so sánh `sub`.

Ví dụ một người dùng đăng nhập vào ba ứng dụng:

| Ứng dụng | Sector | Subject nhận được |
| --- | --- | --- |
| Cổng nhân sự | `corp.example.com` | `pairwise-A91` |
| Cổng đào tạo | `corp.example.com` | `pairwise-A91` |
| Cửa hàng đối tác | `partner-shop.example.net` | `pairwise-K72` |

Hai ứng dụng đầu thuộc cùng sector nên có thể nhận cùng subject pairwise. Ứng dụng đối tác thuộc sector khác nên nhận một giá trị khác, dù người đăng nhập là cùng một người và issuer giống nhau.

### 3.1. Lợi ích của pairwise subject

- **Giảm liên kết chéo:** hai RP thuộc các sector khác nhau không thể chỉ dựa vào `sub` để kết luận hai tài khoản thuộc cùng một người.
- **Giảm khả năng lập hồ sơ:** một bên thu thập subject từ nhiều ứng dụng khó ghép chúng thành một danh tính duy nhất nếu không có dữ liệu bổ sung.
- **Giới hạn phạm vi chia sẻ định danh:** mỗi sector có một bí danh ổn định riêng thay vì một định danh chung cho toàn bộ client.
- **Hỗ trợ nguyên tắc tối thiểu dữ liệu:** RP chỉ nhận định danh cần thiết trong phạm vi tích hợp của mình.

Pairwise subject là một biện pháp bảo vệ quyền riêng tư ở lớp định danh. Nó không ẩn danh hoàn toàn người dùng và không ngăn mọi hình thức theo dõi. RP vẫn có thể nhận diện hoặc liên kết người dùng thông qua email, số điện thoại, địa chỉ IP, cookie, dữ liệu nghiệp vụ hoặc thông tin người dùng tự cung cấp.

### 3.2. Vì sao cùng sector có thể dùng cùng subject?

Pairwise subject được tạo theo sector, không nhất thiết theo từng `client_id` riêng lẻ. Điều này cho phép một tổ chức có nhiều ứng dụng thuộc cùng miền quản trị nhận cùng một định danh cho người dùng, trong khi các ứng dụng ở sector khác nhận giá trị khác.

Ví dụ, cổng nhân sự và cổng đào tạo có thể cần liên kết tài khoản để cung cấp trải nghiệm nội bộ thống nhất. Nếu cả hai client được cấu hình cùng sector, OP có thể phát hành cùng pairwise `sub` cho người dùng tại hai ứng dụng. Một ứng dụng đối tác ngoài tổ chức nên thuộc sector khác để tránh liên kết định danh ngoài mục đích.

## 4. Sector identifier được xác định như thế nào?

Để tạo pairwise subject, OP cần xác định sector của client. Theo OIDC, nếu client không dùng `sector_identifier_uri`, sector identifier thường được xác định từ host của `redirect_uri` đã đăng ký. Vì vậy, hai client có redirect URI thuộc cùng host có thể thuộc cùng sector theo quy tắc của OP.

Nếu một client có nhiều redirect URI trên các host khác nhau, hoặc nhiều client cần dùng chung một sector dù callback ở nhiều host, client có thể đăng ký **`sector_identifier_uri`**. Đây là URL HTTPS trỏ đến một tài liệu JSON chứa danh sách `redirect_uri` được đăng ký cho nhóm client. OP lấy host của `sector_identifier_uri` làm sector identifier khi áp dụng cơ chế này.

Ví dụ nội dung tài liệu sector identifier:

```json
[
  "https://hr.example.com/oidc/callback",
  "https://learning.example.com/oidc/callback"
]
```

Ví dụ trên cho thấy hai callback khác host được liệt kê trong cùng tài liệu sector. Khi các điều kiện đăng ký và xác minh của OP được đáp ứng, các client liên quan có thể được gom vào cùng sector để nhận pairwise subject nhất quán.

### 4.1. Yêu cầu vận hành đối với `sector_identifier_uri`

- URL phải dùng HTTPS và có thể được OP truy cập để lấy tài liệu JSON.
- Tài liệu phải có định dạng JSON hợp lệ, chứa mảng các redirect URI tương ứng với cấu hình client.
- Các redirect URI được liệt kê phải khớp với những URI mà client đăng ký theo quy tắc của OP.
- Chủ sở hữu domain phải kiểm soát nội dung và quyền truy cập của tài liệu; không để bên không tin cậy sửa danh sách.
- Không thay đổi host hoặc nội dung tài liệu tùy tiện sau khi đã phát hành subject cho người dùng.
- Khi cần thay đổi, phải đánh giá ảnh hưởng đến sector và quy trình liên kết tài khoản trước khi triển khai.

Tên miền trong `sector_identifier_uri` có ý nghĩa đối với việc xác định sector. Thay đổi URL hoặc cách nhóm redirect URI có thể khiến OP tính ra sector khác và từ đó phát hành `sub` khác cho cùng người dùng. Vì vậy, đây là một phần của cấu hình định danh lâu dài, không chỉ là một URL tiện ích.

### 4.2. Ví dụ cấu hình client khái niệm

```json
{
  "client_id": "employee-learning-portal",
  "redirect_uris": [
    "https://hr.example.com/oidc/callback",
    "https://learning.example.com/oidc/callback"
  ],
  "subject_type": "pairwise",
  "sector_identifier_uri": "https://login.example.com/oidc/sector/employee-apps.json"
}
```

Đây là ví dụ metadata đăng ký OIDC ở mức khái niệm. Khả năng hỗ trợ `subject_type`, cách cấu hình sector và quy tắc kiểm tra `sector_identifier_uri` phụ thuộc OP. Cần đối chiếu tài liệu của nhà cung cấp và OIDC Dynamic Client Registration trước khi triển khai.

## 5. So sánh public và pairwise subject

| Tiêu chí | Public subject | Pairwise subject |
| --- | --- | --- |
| Giá trị `sub` | Cùng một giá trị cho người dùng giữa các client dùng public subject của issuer. | Giá trị khác nhau giữa các sector. |
| Khả năng liên kết RP | Dễ liên kết giữa các ứng dụng của cùng issuer nếu chúng chia sẻ dữ liệu. | Hạn chế liên kết giữa các sector chỉ bằng `sub`. |
| Liên kết trong cùng tổ chức | Thuận tiện nếu cần định danh chung. | Có thể giữ liên kết trong nhóm ứng dụng cùng sector. |
| Quyền riêng tư | Thấp hơn trước nguy cơ đối chiếu chéo ứng dụng. | Tốt hơn ở lớp subject identifier. |
| Quản trị cấu hình | Ít phụ thuộc cấu hình sector. | Cần thiết kế và duy trì sector/`sector_identifier_uri`. |
| Tác động khi đổi cấu hình | Thường không đổi chỉ vì redirect host thay đổi, tùy chính sách OP. | Đổi sector có thể làm `sub` thay đổi và ảnh hưởng liên kết tài khoản. |
| Trường hợp phù hợp | Hệ sinh thái RP thuộc cùng miền tin cậy, có nhu cầu định danh chung rõ ràng. | Ứng dụng độc lập, đối tác hoặc tích hợp cần hạn chế khả năng liên kết chéo. |

Không có kiểu subject phù hợp cho mọi hệ thống. Quyết định cần dựa trên mục tiêu tích hợp, mô hình quản trị, yêu cầu quyền riêng tư và khả năng xử lý vòng đời tài khoản.

## 6. Chọn subject type khi đăng ký client

Client OIDC có thể khai báo `subject_type` là `public` hoặc `pairwise` nếu OP hỗ trợ. Một số OP có chính sách mặc định riêng hoặc chỉ cho phép một kiểu subject cho một nhóm client. RP cần kiểm tra cấu hình thực tế thay vì giả định rằng mình có thể tự chọn trong mọi trường hợp.

### 6.1. Khi nào nên chọn public?

Public subject có thể phù hợp khi:

- Nhiều RP thuộc cùng một tổ chức và cần dùng chung định danh tài khoản.
- Các ứng dụng có cùng mục đích, cùng miền quản trị và có quy trình quản trị dữ liệu rõ ràng.
- Hệ thống có yêu cầu liên kết tài khoản liên ứng dụng dựa trên một định danh ổn định.
- Người dùng được thông báo phù hợp về mục đích liên kết và việc chia sẻ dữ liệu giữa các ứng dụng.

Ngay cả trong tổ chức nội bộ, cần giới hạn bên nào được nhận và sử dụng định danh chung. Public subject không phải lý do để mọi ứng dụng tự do chia sẻ dữ liệu cá nhân.

### 6.2. Khi nào nên chọn pairwise?

Pairwise subject thường phù hợp khi:

- RP thuộc các tổ chức hoặc miền quản trị khác nhau.
- Ứng dụng không cần biết người dùng có tài khoản ở RP khác hay không.
- Tổ chức muốn giảm khả năng theo dõi chéo hoặc ghép hồ sơ giữa các dịch vụ.
- Dịch vụ đối tác chỉ cần định danh ổn định trong phạm vi tích hợp của chính nó.
- Yêu cầu bảo vệ quyền riêng tư hoặc chính sách dữ liệu khuyến nghị giảm định danh dùng chung.

Pairwise cũng có thể dùng cho các ứng dụng trong cùng một tổ chức nếu tổ chức muốn giới hạn việc liên kết ở từng nhóm dịch vụ. Ví dụ, ứng dụng chăm sóc sức khỏe nội bộ và cổng phúc lợi có thể được đặt ở các sector riêng dù cùng dùng một OP.

## 7. Ảnh hưởng đến liên kết tài khoản và vòng đời người dùng

Pairwise subject làm giảm khả năng tự động ghép tài khoản giữa các sector. Nếu một người dùng truy cập hai ứng dụng thuộc hai sector khác nhau, RP sẽ nhận hai giá trị `sub` khác nhau. Điều này là chủ đích về quyền riêng tư, không phải lỗi đồng bộ.

Nếu nghiệp vụ cần liên kết hai tài khoản, phải có một quy trình riêng được xác thực và kiểm soát. Không suy ra hai subject thuộc cùng một người chỉ vì tên, email hoặc các thuộc tính hiển thị giống nhau.

### 7.1. Liên kết tài khoản an toàn

Một quy trình liên kết có thể gồm:

1. Người dùng đăng nhập vào tài khoản đang sử dụng tại RP A.
2. Người dùng chủ động chọn liên kết với một danh tính từ OP hoặc RP B.
3. RP yêu cầu xác thực lại hoặc thực hiện một giao dịch OIDC mới cho danh tính B, có state, nonce và PKCE phù hợp.
4. RP xác minh đầy đủ ID token của B, bao gồm issuer, audience, chữ ký, thời hạn và nonce.
5. RP hiển thị rõ tài khoản nào sẽ được liên kết và yêu cầu xác nhận của người dùng.
6. Hệ thống lưu ánh xạ giữa hai định danh `(iss_A, sub_A)` và `(iss_B, sub_B)` sau khi kiểm tra chính sách, quyền sở hữu và chống CSRF.
7. Hệ thống ghi nhận sự kiện liên kết, thời điểm, nguồn xác thực và hỗ trợ quy trình hủy liên kết.

Liên kết tài khoản là một thao tác nhạy cảm vì có thể cho phép truy cập dữ liệu của hai danh tính. Cần yêu cầu xác thực đủ mạnh, chống login CSRF/account swapping và không cho phép người dùng ghi đè liên kết đang tồn tại mà không có quy trình kiểm soát.

### 7.2. Khi sector thay đổi

Nếu một client chuyển từ public sang pairwise, đổi `sector_identifier_uri`, đổi host redirect URI hoặc thay đổi nhóm sector, giá trị pairwise `sub` có thể thay đổi. RP có thể nhìn thấy một subject mới và tưởng đó là người dùng mới.

Trước khi thay đổi cấu hình sector:

- Xác định những client và người dùng bị ảnh hưởng.
- Đánh giá liệu OP có duy trì subject cũ, hỗ trợ migration hoặc cung cấp cơ chế liên kết hay không.
- Lập kế hoạch ánh xạ subject cũ sang subject mới thông qua quy trình xác thực đáng tin cậy.
- Tránh ghép tự động chỉ bằng email hoặc tên người dùng.
- Thông báo cho các RP phụ thuộc và kiểm thử trên môi trường thử nghiệm.
- Theo dõi tỷ lệ đăng nhập tạo subject mới, lỗi tìm tài khoản và sự kiện liên kết bất thường.

Không nên thay đổi sector identifier chỉ để sắp xếp lại domain hoặc làm sạch cấu hình mà chưa đánh giá tác động danh tính.

## 8. Pairwise subject không đồng nghĩa ẩn danh

Pairwise subject làm giảm khả năng liên kết tài khoản bằng một giá trị `sub` dùng chung, nhưng không che giấu mọi dấu vết. Một RP vẫn có thể nhận diện người dùng qua:

- Email hoặc số điện thoại được cung cấp trong claim.
- Tên, địa chỉ, mã nhân viên hoặc thuộc tính hồ sơ khác.
- Cookie, địa chỉ IP, dấu vân tay thiết bị hoặc dữ liệu trình duyệt.
- Thông tin thanh toán, địa chỉ giao hàng hoặc dữ liệu nghiệp vụ.
- Sự kiện đăng nhập và hành vi được chia sẻ qua bên thứ ba.

Do đó, pairwise subject nên được kết hợp với tối thiểu hóa claim, scope phù hợp, giới hạn thời gian lưu trữ, kiểm soát chia sẻ dữ liệu và chính sách consent. Nếu RP không cần email hoặc số điện thoại, đừng yêu cầu scope chỉ để tiện đối chiếu người dùng.

OP cũng cần bảo vệ ánh xạ nội bộ giữa người dùng và pairwise subject. Nếu cơ sở dữ liệu ánh xạ bị lộ, bên tấn công có thể liên kết các bí danh ở nhiều sector với cùng một người. Khóa và dữ liệu ánh xạ cần được giới hạn truy cập, giám sát và bảo vệ như dữ liệu định danh nhạy cảm.

## 9. Ví dụ thực tế: hệ sinh thái dịch vụ doanh nghiệp

Một tổ chức có ba ứng dụng: cổng nhân sự, cổng học tập và dịch vụ mua sắm do đối tác vận hành. Cả ba dùng chung OP của tổ chức.

**Phương án public subject:** cả ba ứng dụng nhận cùng `sub` của một người. Điều này giúp liên kết tài khoản dễ dàng nhưng cũng cho phép các bên có dữ liệu đối chiếu nhận ra cùng người dùng giữa các dịch vụ.

**Phương án pairwise:** cổng nhân sự và cổng học tập có thể cùng sector nội bộ nên nhận cùng pairwise `sub`. Dịch vụ mua sắm đối tác thuộc sector khác nên nhận subject khác. Nhờ đó, đối tác khó liên kết người dùng với tài khoản ở cổng nhân sự chỉ bằng `sub`.

| Ứng dụng | Sector | Subject | Mục đích |
| --- | --- | --- | --- |
| Cổng nhân sự | `internal.example.com` | `p-hr-74A` | Định danh người dùng trong nhóm ứng dụng nội bộ. |
| Cổng học tập | `internal.example.com` | `p-hr-74A` | Liên kết tài khoản với cổng nhân sự trong phạm vi được phép. |
| Mua sắm đối tác | `procurement.partner.net` | `p-vendor-92K` | Dùng bí danh riêng cho tích hợp đối tác. |

Nếu cổng học tập cần truy cập dữ liệu nhân sự, API vẫn phải kiểm tra scope và quyền nghiệp vụ. Cùng pairwise `sub` không tự cấp quyền truy cập dữ liệu. Tương tự, subject khác nhau ở cổng mua sắm không ngăn tổ chức liên kết hai tài khoản qua một quy trình được xác thực và có mục đích hợp lệ.

## 10. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng riêng `sub` làm khóa toàn cục mà bỏ `iss` | Subject từ hai issuer khác nhau có thể bị ghép nhầm. | Dùng cặp `(iss, sub)` làm định danh bên ngoài. |
| Coi `sub` là email hoặc username | Tài khoản có thể mất liên kết khi email/tên đăng nhập thay đổi. | Coi `sub` là opaque và ổn định theo issuer. |
| Cho rằng pairwise tạo một `sub` khác cho từng client | Các client trong cùng sector có thể nhận cùng pairwise subject; thiết kế liên kết có thể bị hiểu sai. | Hiểu và cấu hình sector đúng theo OIDC. |
| Chọn public chỉ vì dễ triển khai | Tăng khả năng liên kết chéo và lập hồ sơ người dùng. | Đánh giá mục đích, miền tin cậy và yêu cầu quyền riêng tư. |
| Chọn pairwise nhưng không quản lý sector | Thay đổi redirect host hoặc sector có thể làm subject thay đổi. | Quản trị `sector_identifier_uri` và kiểm thử migration. |
| Tự động ghép tài khoản pairwise bằng email | Có thể liên kết nhầm hoặc tạo lỗ hổng account takeover. | Dùng quy trình account linking có xác thực và xác nhận rõ ràng. |
| Coi pairwise là ẩn danh hoàn toàn | Claim khác hoặc dữ liệu hành vi vẫn có thể nhận diện người dùng. | Tối thiểu hóa claim và kiểm soát chia sẻ dữ liệu. |
| Bỏ qua kiểm tra `sub` của UserInfo | Dữ liệu UserInfo có thể thuộc chủ thể khác. | Bắt buộc so khớp `sub` với ID token đã xác minh. |
| Đổi sector không có kế hoạch | RP có thể tạo tài khoản mới hoặc mất liên kết tài khoản cũ. | Lập kế hoạch migration và ánh xạ subject an toàn. |

## 11. Checklist thiết kế và vận hành

**Lựa chọn subject type**

- [ ] Xác định RP nào cần định danh chung và RP nào cần tách biệt vì quyền riêng tư.
- [ ] Chọn `public` hoặc `pairwise` theo mục đích, không chỉ theo sự thuận tiện.
- [ ] Xác nhận OP hỗ trợ subject type dự kiến và hiểu chính sách mặc định.
- [ ] Dùng `(iss, sub)` làm khóa định danh OIDC bên ngoài.
- [ ] Không dùng email, username hoặc tên hiển thị làm khóa thay thế cho `sub`.

**Sector và cấu hình**

- [ ] Xác định sector của từng client theo redirect URI hoặc `sector_identifier_uri`.
- [ ] Nếu dùng `sector_identifier_uri`, tài liệu JSON qua HTTPS chứa đúng các redirect URI đã đăng ký.
- [ ] Domain và nội dung tài liệu sector được kiểm soát, giám sát và thay đổi có kế hoạch.
- [ ] Kiểm thử xem client cùng sector có nhận subject nhất quán và client khác sector có subject khác nhau.
- [ ] Đánh giá ảnh hưởng trước khi đổi redirect host, sector hoặc subject type.

**Liên kết và bảo vệ dữ liệu**

- [ ] Không tự động ghép tài khoản giữa các sector bằng email hoặc thuộc tính hiển thị.
- [ ] Quy trình account linking có xác thực, state/nonce, xác nhận người dùng và audit trail.
- [ ] RP kiểm tra `sub` của UserInfo trùng với ID token đã xác minh.
- [ ] Chỉ yêu cầu claim/scope cần thiết; tránh thu thập thuộc tính dùng để liên kết chéo nếu không có mục đích.
- [ ] Bảo vệ bảng ánh xạ subject và dữ liệu định danh theo nguyên tắc least privilege.
- [ ] Có quy trình xử lý khi subject thay đổi do migration hoặc thay đổi sector.

Public subject và pairwise subject là hai cách OP biểu diễn cùng một chủ thể với các phạm vi liên kết khác nhau. Public subject hỗ trợ nhận diện chung giữa các client của issuer; pairwise subject tạo bí danh ổn định theo sector để hạn chế liên kết giữa các nhóm ứng dụng. Hãy chọn theo yêu cầu quyền riêng tư và nghiệp vụ, quản lý sector như một phần của vòng đời danh tính, và luôn coi `(iss, sub)` là định danh opaque thay vì suy luận danh tính từ các trường hồ sơ.
