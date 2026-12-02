# Thay đổi schema, cấu hình và hành vi giao thức

Nâng cấp Keycloak có thể tác động đồng thời đến dữ liệu danh tính, cấu hình triển khai và cách các ứng dụng trao đổi thông điệp đăng nhập. Tiến trình khởi động thành công chỉ chứng minh một phần rất nhỏ: cơ sở dữ liệu có thể đã được chuyển đổi, nhưng một client OIDC vẫn có thể không refresh được token, hoặc một đối tác SAML không còn chấp nhận assertion.

Để nâng cấp an toàn, cần đánh giá ba lớp tương thích riêng biệt rồi kiểm chứng chúng cùng nhau:

1. **Schema và dữ liệu**: phiên bản mới đọc, chuyển đổi và ghi dữ liệu như thế nào?
2. **Cấu hình**: các tùy chọn, giá trị mặc định và cấu hình lưu trong realm/client còn có cùng ý nghĩa không?
3. **Hành vi giao thức**: bên sử dụng OIDC, OAuth 2.0, SAML và liên kết danh tính còn tương tác đúng và an toàn không?

Bài này áp dụng cho Keycloak như nền tảng danh tính dùng chung, không phụ thuộc vào ngôn ngữ hoặc framework của các ứng dụng kết nối.

## 1. Tương thích phải được mô tả bằng một bộ thành phần

Không thể kết luận tương thích chỉ từ hai số phiên bản Keycloak. Một bộ triển khai còn bao gồm:

```text
Phiên bản Keycloak + phiên bản cơ sở dữ liệu + trạng thái schema
+ tập tính năng được bật + cấu hình triển khai
+ realm/client/luồng xác thực + theme/phần mở rộng
+ proxy/TLS/DNS + nhà cung cấp danh tính
+ các client và resource server tiêu thụ kết quả xác thực
```

Một thay đổi an toàn trong topology một node có thể yêu cầu điều kiện khác trong cụm nhiều node. Một tính năng được bật thử nghiệm có thể tạo thêm ràng buộc nâng cấp. Một client dùng thư viện hiện đại có thể tương thích trong khi một thiết bị cũ vẫn phụ thuộc vào hành vi đã bị loại bỏ.

Trước mỗi lần nâng cấp, phải đọc hướng dẫn nâng cấp, ghi chú phát hành và yêu cầu nền tảng của **đúng phiên bản nguồn, phiên bản đích và lộ trình chuyển đổi**. Không suy ra rằng mọi phiên bản có thể nâng cấp trực tiếp hoặc cùng chạy trong một cụm chỉ vì chúng có cùng số phiên bản lớn.

### 1.1. Bốn câu hỏi khác nhau

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Phiên bản đích có chạy được không? | Khởi động thành công với nền tảng và cấu hình được hỗ trợ |
| Dữ liệu có được chuyển đổi đúng không? | Diễn tập trên bản phục hồi đại diện; kiểm tra schema và dữ liệu nghiệp vụ |
| Các hệ thống kết nối có tương tác đúng không? | Bộ kiểm tra hợp đồng OIDC/SAML và các luồng danh tính thực tế |
| Nếu có lỗi thì có quay về được không? | Phương án quay lui được hỗ trợ, đã thử và tính cả dữ liệu phát sinh sau chuyển đổi |

Bốn câu trả lời này phải được ghi riêng. Không dùng kết quả của một câu để thay thế cho các câu còn lại.

## 2. Lớp thứ nhất: thay đổi schema và dữ liệu

### 2.1. Schema thay đổi những gì?

Schema là cấu trúc và các ràng buộc mà cơ sở dữ liệu dùng để lưu dữ liệu: bảng, cột, chỉ mục, khóa và quan hệ. Một phiên bản Keycloak mới có thể cần cấu trúc khác để lưu cấu hình, người dùng hoặc trạng thái phục vụ một tính năng.

Ngoài DDL, nâng cấp có thể bao gồm chuyển đổi dữ liệu hiện có. Ví dụ về loại chuyển đổi cần quan tâm:

- Bổ sung cấu trúc lưu thông tin mà phiên bản cũ chưa có.
- Chuyển cách biểu diễn một cấu hình hoặc một trạng thái nghiệp vụ.
- Tạo chỉ mục để phục vụ một mẫu truy vấn mới.
- Thay đổi dữ liệu mặc định hoặc quy tắc diễn giải giá trị cũ.

Đây là các nhóm rủi ro cần kiểm tra, không phải khẳng định rằng một bản phát hành cụ thể thực hiện tất cả các thay đổi trên.

### 2.2. Vì sao không được xem schema là chi tiết nội bộ có thể bỏ qua?

Một chuyển đổi có thể giữ khóa cơ sở dữ liệu, chạy lâu trên bảng lớn hoặc tạo tải I/O đáng kể. Thời gian quan sát ở một môi trường ít người dùng thường không phản ánh môi trường thực tế.

Một chuyển đổi khác có thể hoàn thành nhanh nhưng thay đổi dữ liệu theo cách phiên bản cũ không hiểu. Khi đó, đổi image về phiên bản cũ không phải là một phương án quay lui đầy đủ.

Mô hình cần ghi nhớ:

```text
Trước nâng cấp:
  Ứng dụng phiên bản A ↔ schema và dữ liệu trạng thái A

Sau nâng cấp:
  Ứng dụng phiên bản B ↔ schema và dữ liệu trạng thái B

Quay về A:
  phải dùng một tổ hợp A ↔ trạng thái dữ liệu tương thích đã được kiểm chứng
```

Không mặc định chiều `B → A` có thể thực hiện bằng một lệnh đảo ngược. Khả năng chuyển đổi xuống phải được xác định từ hướng dẫn hỗ trợ của phiên bản và kết quả diễn tập. Không tự viết SQL xóa cột hoặc sửa bảng để “hạ schema” trong một sự cố production.

### 2.3. Chuẩn bị cho chuyển đổi cơ sở dữ liệu

Trước cửa sổ nâng cấp, cần biết:

- Phiên bản và loại cơ sở dữ liệu có được phiên bản đích hỗ trợ không.
- Dung lượng dữ liệu, dung lượng trống và tài nguyên cần cho chuyển đổi.
- Quyền nào cần cho chuyển đổi schema và có thể thu hẹp lại sau đó hay không.
- Thời gian chuyển đổi quan sát được trên một bản sao có kích thước đại diện.
- Hành vi khi tiến trình bị dừng giữa chừng và cách xử lý theo quy trình được hỗ trợ.
- Cách phát hiện tiến trình chuyển đổi đang chạy, thất bại hoặc chờ khóa.
- Điều kiện để các node khác được phép khởi động hoặc nhận lưu lượng.

Cơ chế và tham số điều khiển chuyển đổi phụ thuộc vào phiên bản và cách triển khai. Runbook phải ghi chính xác cơ chế đã thử. Không để việc khởi động đồng thời nhiều node tự quyết định trình tự chuyển đổi mà chưa kiểm chứng các bảo đảm phối hợp của phiên bản đó.

### 2.4. Kiểm tra dữ liệu sau chuyển đổi

Các kiểm tra chỉ so sánh số bảng hoặc số người dùng là chưa đủ. Cần kiểm tra ý nghĩa dữ liệu:

| Nhóm dữ liệu | Kiểm tra đại diện |
|---|---|
| Realm | Chính sách đăng nhập, phiên, mật khẩu và cấu hình khóa còn đúng |
| Client | Client authentication, URI chuyển hướng, scope và giao thức còn đúng |
| Người dùng | Trạng thái bật/tắt, thuộc tính, hành động bắt buộc và liên kết danh tính còn đúng |
| Role/group | Thành viên, role tổng hợp và quyền hiệu lực không thay đổi ngoài dự kiến |
| MFA | Phương thức xác thực và chính sách yêu cầu MFA vẫn áp dụng |
| Liên kết danh tính | Nhà cung cấp ngoài, ánh xạ và liên kết tài khoản còn hoạt động |
| Phiên | Hành vi phiên mới, phiên cũ và refresh đúng theo phạm vi được hỗ trợ |

Tránh đọc trực tiếp cơ sở dữ liệu làm giao diện tích hợp lâu dài. Các kiểm tra nghiệp vụ nên đi qua giao diện quản trị hoặc giao thức được hỗ trợ khi có thể. Truy vấn phục vụ chẩn đoán cơ sở dữ liệu phải được kiểm soát và không biến thành thao tác sửa dữ liệu ngoài quy trình.

## 3. Lớp thứ hai: thay đổi cấu hình

### 3.1. Cấu hình không chỉ là biến môi trường

Trong một triển khai Keycloak, cấu hình có thể nằm ở nhiều nơi:

- Tham số khởi động, biến môi trường và tệp cấu hình.
- Cấu hình được cố định trong quá trình chuẩn bị artifact hoặc image.
- Dữ liệu realm, client, user federation, identity provider và luồng xác thực.
- Kho bí mật, chứng chỉ và kho khóa ngoài.
- Proxy, ingress, cân bằng tải, DNS và các chính sách mạng.

Do đó, so sánh hai manifest triển khai là cần thiết nhưng chưa đủ. Phải xem cả dữ liệu cấu hình lưu trong Keycloak và các hệ thống xung quanh.

### 3.2. Các dạng thay đổi cần tìm

| Dạng thay đổi | Rủi ro | Cách xử lý |
|---|---|---|
| Tùy chọn bị đổi tên hoặc loại bỏ | Không khởi động được, hoặc kỳ vọng cấu hình không còn đúng | Chuyển sang tùy chọn được hỗ trợ và kiểm tra giá trị hiệu lực |
| Giá trị mặc định thay đổi | Cùng manifest nhưng hành vi khác | Xác định mặc định có liên quan và cấu hình tường minh khi hợp lý |
| Tùy chọn thay đổi giai đoạn áp dụng | Sửa cấu hình nhưng artifact vẫn giữ hành vi cũ | Chuẩn bị lại artifact theo quy trình và kiểm tra đầu ra |
| Quy tắc kiểm tra đầu vào chặt hơn | URI, hostname hoặc cấu hình cũ bị từ chối | Sửa cấu hình theo yêu cầu bảo mật; cập nhật bên kết nối |
| Tính năng thay đổi trạng thái hỗ trợ | Một khả năng đang dùng không còn cùng bảo đảm | Đánh giá lại rủi ro, điều kiện hỗ trợ và phương án thay thế |
| Cấu hình lưu trong dữ liệu được chuyển đổi | Không thể hiểu kết quả chỉ qua manifest | So sánh cấu hình nghiệp vụ trước/sau và chạy kiểm tra chức năng |

Một tùy chọn không gây lỗi khởi động không có nghĩa nó đang có tác dụng như trước. Kiểm tra cấu hình hiệu lực và hành vi thực tế, đồng thời tránh đưa các giá trị bí mật vào log hoặc báo cáo diff.

### 3.3. Đặc biệt chú ý hostname và proxy

Hostname và xử lý proxy ảnh hưởng đến URL được công bố, issuer, callback và cookie. Một thay đổi ở đây có thể biểu hiện thành lỗi giao thức dù bản thân cơ sở dữ liệu hoàn toàn bình thường.

Ví dụ về chuỗi ảnh hưởng:

```text
Proxy chuyển tiếp header khác trước
→ Keycloak suy ra URL bên ngoài khác
→ discovery công bố issuer hoặc endpoint ngoài dự kiến
→ client hoặc API từ chối token / callback không khớp
```

Kiểm tra qua đường truy cập thực tế của người dùng và ứng dụng. Kết quả truy cập trực tiếp vào node nội bộ không đại diện cho hành vi qua TLS termination, hostname công khai và proxy.

Không sửa lỗi issuer bằng cách tắt kiểm tra issuer trong ứng dụng. Cần xác định URL danh tính chính thức, cấu hình đúng đường proxy và cập nhật hợp đồng nếu tổ chức chủ động thay đổi issuer.

### 3.4. Theme và phần mở rộng cũng là một phần của bộ nâng cấp

Theme, provider và các phần mở rộng có thể phụ thuộc vào giao diện hoặc hành vi của phiên bản đang chạy. Kiểm tra tương thích, luồng lỗi, thông báo MFA, trang đăng nhập và hành động bắt buộc trên phiên bản đích.

Giữ đúng artifact tương ứng trong bộ phục hồi. Một hệ thống đã khôi phục cơ sở dữ liệu nhưng thiếu phần mở rộng phục vụ đăng nhập vẫn chưa phải là một hệ thống khôi phục hoàn chỉnh.

## 4. Lớp thứ ba: thay đổi hành vi OIDC và OAuth 2.0

Hệ thống có thể tiếp tục tuân thủ giao thức trong khi vẫn phá vỡ một ứng dụng phụ thuộc vào hành vi riêng trước đó. Ngược lại, một thay đổi bảo mật có thể chủ động từ chối một cách sử dụng vốn không an toàn.

Mục tiêu kiểm thử là xác định hợp đồng nào cần giữ, hợp đồng nào phải thay đổi và bên nào cần được cập nhật. Không duy trì hành vi yếu chỉ để mọi bài kiểm tra cũ tiếp tục xanh.

### 4.1. Discovery và danh tính của bên phát hành

Với một realm có issuer được quy định, client có thể lấy discovery document tại đường dẫn tương ứng:

```http
GET /realms/example/.well-known/openid-configuration HTTP/1.1
Host: login.example.test
```

Đây là ví dụ với đường dẫn triển khai thông dụng; reverse proxy hoặc cấu hình đường dẫn gốc có thể làm URL thực khác. Sử dụng URL đã công bố của hệ thống đang kiểm tra.

Những điểm cần so sánh trước/sau:

- Giá trị `issuer` khớp với hợp đồng tin cậy của client và API.
- Các endpoint công bố có thể truy cập qua đúng hostname, TLS và đường proxy.
- `jwks_uri` và các khả năng được quảng bá phù hợp với cấu hình thực tế.
- Client có cơ chế cập nhật metadata phù hợp, không chỉ giữ cấu hình lỗi thời vô thời hạn.

So sánh discovery nên theo ý nghĩa từng trường. Thứ tự trường JSON hoặc thứ tự một tập giá trị không nhất thiết tạo khác biệt nghiệp vụ.

### 4.2. Luồng đăng nhập và client authentication

Kiểm tra các luồng thực sự được dùng, ví dụ authorization code với PKCE cho client cần dùng PKCE, cùng các phương thức xác thực client được cấu hình.

Các tình huống cần có:

- Đăng nhập thành công với URI chuyển hướng hợp lệ.
- Từ chối URI chuyển hướng không được phép.
- Kiểm tra liên kết yêu cầu và phản hồi bằng `state`, cùng `nonce` khi được sử dụng trong luồng OIDC.
- Từ chối code đã dùng, code hết hạn và thông tin PKCE không hợp lệ.
- Client được xác thực bằng đúng phương thức đã đăng ký; phương thức sai bị từ chối.
- Luồng lỗi trả về và được ứng dụng xử lý an toàn, không tạo vòng lặp đăng nhập.

Nếu phiên bản mới siết quy tắc redirect URI hoặc yêu cầu một biện pháp bảo vệ, cần sửa client theo hướng dẫn. Không thay URI chính xác bằng một mẫu cho phép rộng chỉ để vượt qua cửa sổ nâng cấp.

### 4.3. Claims và cách ứng dụng diễn giải token

Các trường token chịu ảnh hưởng của loại token, client scope, mapper, chính sách, dữ liệu người dùng và phiên. Cần kiểm tra hợp đồng theo từng client đại diện, không chỉ nhìn một token của tài khoản quản trị.

| Thành phần | Điều cần kiểm tra |
|---|---|
| `iss` | Bên phát hành đúng với hợp đồng tin cậy |
| `aud` | Audience cần thiết xuất hiện theo thiết kế; bên không liên quan không được chấp nhận |
| `sub` | Danh tính chủ thể được ứng dụng diễn giải đúng, kể cả người dùng liên kết ngoài |
| Thời gian | `exp`, `iat`, `nbf` nếu có và dung sai đồng hồ được xử lý đúng |
| Quyền | Role, scope, group hoặc claims tùy chỉnh giữ đúng ý nghĩa cần thiết |
| Ngữ cảnh xác thực | `acr`, `amr`, `auth_time` nếu được sử dụng và phát hành theo cấu hình vẫn đáp ứng hợp đồng |
| Header chữ ký | Thuật toán và `kid` được bên nhận xử lý theo chính sách cho phép |

Không so sánh hai chuỗi token theo từng byte. Thời gian, định danh và chữ ký có thể khác hợp lệ. Giải mã trong môi trường kiểm thử được kiểm soát, xác minh chữ ký và so sánh các điều kiện nghiệp vụ; không dán token thật vào công cụ công khai hoặc ghi nguyên token vào log CI.

Sự hiện diện của một claim cũng chưa chứng minh ứng dụng thực thi nó đúng. Ví dụ, API phải kiểm tra audience theo chính sách của mình; chỉ xác minh chữ ký từ một issuer tin cậy có thể chưa đủ.

### 4.4. Khóa ký và bộ nhớ đệm JWKS

Nâng cấp, phục hồi hoặc thay đổi cấu hình khóa có thể khiến các bên kết nối gặp một `kid` chưa có trong bộ nhớ đệm. Cần kiểm tra:

- Bên nhận có tải lại JWKS theo cơ chế được thiết kế không.
- Các khóa cần thiết cho giai đoạn chuyển tiếp còn được công bố theo kế hoạch không.
- Token còn hạn được xử lý đúng với chính sách thay khóa.
- Thuật toán được cấu hình nằm trong danh sách cho phép của bên nhận.
- Hệ thống không tự hạ mức bảo vệ khi không xác minh được chữ ký.

Luân chuyển khóa định kỳ và thay khóa vì nghi lộ khóa là hai tình huống khác nhau. Không kéo dài tin cậy một khóa nghi bị lộ chỉ để giữ token cũ hoạt động.

### 4.5. Phiên, refresh và đăng xuất

Đây là nhóm lỗi dễ bị bỏ sót nếu chỉ kiểm tra một lần đăng nhập mới. Cần kiểm tra cả trạng thái bắt đầu trước và sau nâng cấp, trong phạm vi được phiên bản và phương án nâng cấp hỗ trợ:

- Người dùng có phiên trước khi nâng cấp tiếp tục sử dụng thế nào.
- Refresh token còn được chấp nhận theo chính sách hay người dùng cần đăng nhập lại.
- Luân chuyển refresh token và xử lý sử dụng lại token có đúng kỳ vọng không.
- Phiên và token dài hạn, bao gồm offline access nếu dùng, còn hành vi phù hợp không.
- Timeout nhàn rỗi và thời gian sống tối đa được áp dụng đúng.
- Các luồng đăng xuất mà ứng dụng sử dụng hoạt động, bao gồm phản hồi và redirect được phép.

Không suy ra việc mọi API ngừng chấp nhận access token từ kết quả đăng xuất ở trình duyệt. Các API xác minh token tại chỗ có thể tiếp tục chấp nhận một token còn hạn theo thiết kế của chúng. Kế hoạch kiểm tra phải phân biệt trạng thái phiên tại Keycloak với hiệu lực token ở bên nhận.

## 5. Thay đổi hành vi SAML và liên kết danh tính

### 5.1. Hợp đồng với service provider SAML

Với SAML, kiểm tra cả metadata và thông điệp thực tế. Các điểm cần xem xét gồm:

- Entity ID của các bên và các giá trị audience liên quan.
- ACS URL, binding và quy tắc chọn điểm nhận.
- NameID format cùng cách ánh xạ người dùng.
- Tên, định dạng và giá trị thuộc tính mà service provider cần.
- Yêu cầu ký, mã hóa và thuật toán được cho phép.
- Chứng chỉ ký cùng kế hoạch chuyển tiếp nếu có thay đổi.
- `Destination`, `Recipient`, `InResponseTo` và ràng buộc thời gian theo luồng được dùng.
- Đăng xuất liên kết nếu nằm trong phạm vi dịch vụ.

Một service provider có thể giữ metadata hoặc chứng chỉ rất lâu. Vì vậy, “metadata mới đã đúng trên Keycloak” chưa chứng minh đối tác đã cập nhật cấu hình. Khi thay chứng chỉ hoặc hợp đồng, cần xác nhận trực tiếp ở từng nhóm đối tác quan trọng.

Không xử lý lỗi chữ ký bằng cách tắt xác minh chữ ký hay mở rộng vô hạn dung sai thời gian. Xác định khác biệt cấu hình, đồng hồ và khả năng hỗ trợ của hai bên.

### 5.2. Keycloak làm bên liên kết nhà cung cấp danh tính

Khi Keycloak nhận danh tính từ một IdP khác, một lần nâng cấp có thể tác động đến:

- Cách ánh xạ thuộc tính và tìm người dùng đã tồn tại.
- Luồng đăng nhập lần đầu và liên kết tài khoản.
- Hành động bắt buộc, xác minh email và chính sách tin cậy dữ liệu ngoài.
- Redirect hoặc endpoint mà IdP ngoài cho phép.
- Cách kết hợp phiên đăng nhập ngoài với phiên tại Keycloak.

Kiểm thử với cả người dùng đã liên kết và người dùng đăng nhập lần đầu. Phải có trường hợp xung đột email hoặc tài khoản theo chính sách tổ chức. Một luồng tự liên kết tài khoản quá rộng có thể tạo ra rủi ro chiếm tài khoản ngay cả khi đăng nhập thành công về mặt giao thức.

Với LDAP hoặc nguồn người dùng ngoài, kiểm tra đăng nhập, tìm kiếm và đồng bộ trong phạm vi được phép. Môi trường diễn tập phải ngăn các tác vụ ghi hoặc đồng bộ ngoài dự kiến vào nguồn production.

## 6. Lập ma trận tác động trước nâng cấp

Thay vì một ghi chú chung “kiểm tra tương thích”, hãy lập bảng có chủ sở hữu và tiêu chí rõ ràng.

| Thành phần | Hợp đồng hiện tại | Thay đổi có thể ảnh hưởng | Kiểm tra bắt buộc | Chủ sở hữu |
|---|---|---|---|---|
| Web khách hàng | Code + PKCE, URI chuyển hướng đã đăng ký | Kiểm tra URI, cookie, phiên | Đăng nhập, refresh, đăng xuất, từ chối URI sai | Đội web |
| API thanh toán | Issuer, audience, khóa và role được chấp nhận | Claims, JWKS, thuật toán | Token đúng được nhận, sai audience bị từ chối | Đội API |
| Đối tác SAML | Metadata, NameID và thuộc tính đã thống nhất | Chữ ký, binding, mapper | Đăng nhập và kiểm tra assertion tại SP | Đội tích hợp |
| Người dùng nội bộ | IdP ngoài và MFA bắt buộc | Luồng broker, ánh xạ, phiên | Người dùng cũ, mới và thiếu MFA | Đội IAM |
| Client tự động | Phương thức xác thực client và scope | Secret/khóa, endpoint, chính sách | Cấp token hợp lệ và từ chối yêu cầu sai | Đội vận hành dịch vụ |
| Tenant độc lập | Realm, domain và quyền tách biệt | Cấu hình chung, template triển khai | Tách biệt danh tính và quyền giữa tenant | Chủ sở hữu tenant |

Bảng này nên phân loại thay đổi thành ba nhóm:

1. Không cần đổi hợp đồng, nhưng phải kiểm chứng giữ nguyên hành vi.
2. Cần đổi cấu hình hoặc cập nhật client trước khi nâng cấp.
3. Chủ động thay đổi chính sách bảo mật, cần kế hoạch chuyển tiếp và thông báo phù hợp.

Nếu phải áp dụng ngoại lệ tương thích tạm thời, cần có chủ sở hữu, phạm vi, lý do, ngày hết hạn và công việc loại bỏ. Ngoại lệ không được trở thành một cách tắt kiểm tra bảo mật vô thời hạn.

## 7. Xây dựng bộ kiểm tra hợp đồng

### 7.1. Chọn fixture đại diện

Fixture kiểm thử nên bao gồm:

- Một người dùng thông thường, một người có nhiều group và một người bị khóa.
- Người dùng phải dùng MFA và người đang có hành động bắt buộc.
- Người dùng liên kết IdP ngoài, bao gồm trường hợp đăng nhập lần đầu.
- Client công khai và client có xác thực, theo những loại thực sự đang dùng.
- Client SAML với mapper và yêu cầu chữ ký tiêu biểu.
- Hai tenant có quyền và dữ liệu khác nhau.
- Phiên và token được tạo trước nâng cấp nếu kịch bản yêu cầu giữ trạng thái đó.

Dữ liệu kiểm thử phải cho phép xác nhận cả cho phép và từ chối. Chỉ dùng tài khoản có quyền cao sẽ bỏ qua phần lớn lỗi phân quyền.

### 7.2. So sánh theo điều kiện, không theo ảnh chụp thô

Một hợp đồng OIDC cho API có thể được mô tả bằng giả mã:

```text
Với access token được cấp cho client đại diện:
  chữ ký xác minh được bằng nguồn khóa tin cậy
  issuer bằng issuer đã thỏa thuận
  audience thỏa điều kiện của API đích
  token còn trong thời hạn hiệu lực
  quyền cần thiết xuất hiện đúng theo chính sách

Với token sai audience, hết hạn hoặc chữ ký không hợp lệ:
  API từ chối truy cập
```

Đối với thông tin động như thời gian và định danh phiên, dùng điều kiện hoặc khoảng chấp nhận hợp lý. Không cố ép mọi token và assertion giống hoàn toàn với bản cũ.

Một thay đổi có chủ đích phải cập nhật cả hợp đồng lẫn kỳ vọng kiểm thử. Báo cáo cần nói rõ việc sửa kỳ vọng là do thay đổi yêu cầu đã được duyệt, tránh sửa bài kiểm tra chỉ để che một sai lệch chưa hiểu.

### 7.3. Chạy ở nhiều góc nhìn

Có ba góc nhìn bổ sung cho nhau:

1. Từ ngoài vào Keycloak: URL công khai, TLS, proxy, cookie, redirect và discovery.
2. Từ ứng dụng đến Keycloak: đổi code, refresh, lấy JWKS hoặc các endpoint đang dùng.
3. Từ tài nguyên được bảo vệ: xác minh token, ánh xạ quyền và quyết định cho phép/từ chối.

Chạy tất cả bài kiểm tra trực tiếp trên Keycloak sẽ không phát hiện một API đang dùng thư viện hoặc cấu hình xác minh lỗi thời.

## 8. Diễn tập nâng cấp trên một bộ phục hồi đại diện

Một quy trình diễn tập hữu ích gồm các bước sau:

1. Chuẩn bị bản sao dữ liệu và cấu hình có kích thước, đặc điểm và tính năng đại diện.
2. Cô lập môi trường; kiểm soát truy cập dữ liệu nhạy cảm và kết nối ra ngoài trước khi khởi động.
3. Dựng phiên bản nguồn với bộ artifact tương ứng, xác nhận bộ kiểm tra nền đang đạt.
4. Tạo mốc dữ liệu và trạng thái phiên cần theo dõi theo kế hoạch.
5. Chạy đúng trình tự nâng cấp dự kiến, ghi thời gian và lỗi ở từng bước.
6. Xác minh schema, dữ liệu và cấu hình hiệu lực.
7. Chạy toàn bộ kiểm tra hợp đồng bắt buộc, gồm các trường hợp từ chối.
8. Đo hiệu năng đủ để phát hiện sai lệch có ý nghĩa với tải dự kiến.
9. Thử phương án quay lui hoặc phục hồi trên một môi trường thích hợp theo kịch bản đã định.
10. Ghi lại sai lệch và sửa runbook trước cửa sổ production.

Không dùng dữ liệu production trong môi trường được mở rộng truy cập hơn production. Các bản sao chứa danh tính, thông tin liên kết và bí mật cần được bảo vệ tương ứng. Khi biến đổi hoặc che dữ liệu để diễn tập, phải hiểu những điều kiện không còn được kiểm tra nguyên trạng, chẳng hạn quan hệ định danh hoặc xác minh khóa.

### 8.1. Các phép đo nên ghi lại

| Phép đo | Mục đích |
|---|---|
| Thời gian chuyển đổi schema và dữ liệu | Ước lượng cửa sổ gián đoạn và nhận diện khóa/tải |
| Thời gian khởi động đến mức sẵn sàng | Phân biệt khởi động tiến trình với sẵn sàng phục vụ |
| Tỷ lệ đăng nhập lỗi theo client/realm | Phát hiện lỗi bị che bởi tỷ lệ thành công tổng |
| Lỗi đổi code, refresh và xác thực client | Nhận diện thay đổi hành vi giao thức |
| Độ trễ đăng nhập và cấp token | Phát hiện suy giảm hiệu năng sau nâng cấp |
| Sai lệch cấu hình và quyền | Phát hiện thay đổi ngoài dự kiến |
| Thời gian và mức mất dữ liệu khi quay lui | Xác nhận khả năng phục hồi thực tế |

## 9. Chọn phương án triển khai theo mức hỗ trợ

### 9.1. Nâng cấp trong cửa sổ bảo trì

Một phương án có thể là dừng nhận thay đổi, dừng các node theo runbook, tạo điểm phục hồi nhất quán, thực hiện nâng cấp, kiểm tra rồi mở lại dịch vụ. Cần xác định chính xác khi nào chặn ghi, khi nào tạo bản sao và dữ liệu nào có thể phát sinh sau đó.

Phương án này có thời gian gián đoạn rõ hơn nhưng vẫn phải tính thời gian chuyển đổi, xác minh và xử lý lỗi. Không dành toàn bộ cửa sổ cho migration rồi mới bắt đầu xem xét kiểm tra giao thức.

### 9.2. Nâng cấp từng node

Chỉ sử dụng khi cặp phiên bản, topology, tính năng và hướng dẫn nâng cấp hiện hành hỗ trợ cách thực hiện đó. Cần đánh giá cả tương thích schema, dữ liệu, phiên, giao tiếp trong cụm và trạng thái dùng chung.

Không mặc định rằng load balancer có thể che mọi khác biệt giữa hai phiên bản. Một node cũ vẫn có thể ghi dữ liệu mà node mới hiểu khác, hoặc ngược lại, dù cả hai cùng trả về HTTP thành công.

### 9.3. Hai môi trường song song và chuyển lưu lượng

Tạo một môi trường mới giúp kiểm tra artifact và cấu hình trước khi chuyển lưu lượng. Tuy nhiên, chiến lược dữ liệu vẫn là vấn đề chính:

- Nếu hai môi trường dùng chung cơ sở dữ liệu, phải có bảo đảm tương thích được hỗ trợ cho đúng tổ hợp.
- Nếu dùng hai bản sao cơ sở dữ liệu, phải giải quyết thời điểm chốt dữ liệu, thay đổi phát sinh và nguồn ghi có thẩm quyền.
- Hai bên cùng nhận ghi rồi gộp lại không phải một giả định an toàn cho dữ liệu danh tính.
- Issuer, cookie, khóa, phiên và các cấu hình liên kết phải có kế hoạch chuyển tiếp rõ ràng.

Chuyển lưu lượng nhanh không tự tạo ra khả năng quay lui nhanh. Sau khi phía mới nhận thay đổi người dùng, mật khẩu hoặc quyền, quay về bản dữ liệu cũ có thể làm mất chính các thay đổi đó.

## 10. Xác định ranh giới quay lui

Nên mô tả các mốc ra quyết định trước khi triển khai:

```text
Mốc A: trước chuyển đổi schema
  → có thể hủy triển khai theo quy trình đã thử

Mốc B: schema đã chuyển đổi, chưa mở nhận thay đổi mới
  → nếu cần phục hồi, dùng bộ phiên bản và dữ liệu tương thích đã chuẩn bị

Mốc C: phiên bản mới đã nhận thay đổi danh tính
  → phục hồi bản cũ có thể mất thay đổi; cần quyết định và đối chiếu bảo mật
```

Đây là mô hình tư duy; khả năng chính xác tại từng mốc phụ thuộc vào phiên bản và phương án được hỗ trợ.

Một kế hoạch quay lui đầy đủ cần nêu:

- Điều kiện kích hoạt: lỗi bảo mật, sai quyền, không đăng nhập được hoặc suy giảm vượt ngưỡng nào.
- Ai có quyền quyết định và hạn cuối để quyết định trong cửa sổ triển khai.
- Bộ dữ liệu, artifact và cấu hình nào sẽ được dùng.
- Dữ liệu phát sinh sau điểm phục hồi được xử lý ra sao.
- Các thay đổi khóa tài khoản, thu hồi quyền, đổi MFA hoặc secret nào phải được đối chiếu lại.
- Hành vi dự kiến với phiên và token đã phát hành.
- Cách xác minh môi trường cũ không còn nhận ghi ngoài dự kiến.

Nếu chỉ một nhóm client có lỗi cấu hình và có bản sửa ít rủi ro, sửa tiến về trước có thể là lựa chọn hợp lý hơn phục hồi toàn bộ dữ liệu. Quyết định phải dựa trên mức độ ảnh hưởng, thời gian sửa, độ tin cậy và rủi ro bảo mật; không áp dụng một khẩu hiệu chung “luôn rollback” hoặc “luôn sửa tiếp”.

## 11. Ví dụ: tiến trình đã chạy nhưng hợp đồng API bị lệch

Giả sử sau một lần nâng cấp:

- Keycloak khởi động thành công.
- Người dùng đăng nhập vào web được.
- Một API trả về lỗi xác thực cho một nhóm client.

Nếu chỉ kiểm tra health và màn hình đăng nhập, lần nâng cấp có thể bị kết luận nhầm là hoàn tất. Cách điều tra có hệ thống:

1. Xác định client và realm bị ảnh hưởng; không thu thập token nhạy cảm vào log chung.
2. Kiểm tra API từ chối ở điều kiện nào: chữ ký, issuer, audience, thời gian hay quyền.
3. So sánh cấu hình scope/mapper và token thử nghiệm trước/sau theo điều kiện hợp đồng.
4. Kiểm tra discovery, JWKS và bộ nhớ đệm của API qua đường mạng thực tế.
5. Đối chiếu các thay đổi đã biết của phiên bản và thay đổi cấu hình triển khai.
6. Chọn sửa cấu hình hoặc ứng dụng phù hợp với hợp đồng bảo mật; chạy lại cả trường hợp được phép và bị từ chối.

Ví dụ, nếu audience cần cho API không còn được phát hành do một sai lệch mapper, giải pháp là sửa cấu hình phát hành đúng với thiết kế. Tắt kiểm tra audience ở API sẽ biến một lỗi tương thích thành một lỗ hổng kiểm soát truy cập.

Một tình huống khác là API chưa tải được khóa mới do chặn truy cập JWKS. Cần sửa đường tin cậy và truy cập khóa theo thiết kế, thay vì cho phép token không xác minh chữ ký.

## 12. Tiêu chí quyết định mở lưu lượng

Các tiêu chí nên được viết trước cửa sổ nâng cấp:

- Chuyển đổi cơ sở dữ liệu hoàn tất, không có lỗi chưa giải thích được.
- Phiên bản nền tảng, tính năng và bộ artifact đúng với bộ đã diễn tập.
- Cấu hình hiệu lực khớp với thay đổi được duyệt; không có secret bị lộ trong bằng chứng.
- Các luồng OIDC/SAML, MFA, liên kết danh tính và client dịch vụ bắt buộc đạt.
- Các trường hợp từ chối quyền, sai tenant, sai issuer/audience và yêu cầu không hợp lệ đạt.
- Hành vi phiên và token được kiểm chứng theo kế hoạch, hoặc yêu cầu đăng nhập lại đã được chấp thuận trước.
- Hiệu năng đáp ứng ngưỡng đã định và hệ thống quan sát hoạt động.
- Phương án phục hồi còn khả thi tại mốc hiện tại; người quyết định biết dữ liệu nào sẽ mất nếu dùng nó.

Theo dõi sau mở lưu lượng phải tách theo realm, client, giao thức và nhóm người dùng khi cần. Một tỷ lệ lỗi tổng thấp có thể che việc toàn bộ một tenant nhỏ không đăng nhập được.

## 13. Những lỗi vận hành thường gặp

| Lỗi | Hậu quả | Thói quen thay thế |
|---|---|---|
| Chỉ thay image tag | Bỏ sót schema, cấu hình và phụ thuộc | Nâng cấp một bộ thành phần đã kiểm chứng |
| Dùng lại cấu hình cũ mà không đọc thay đổi | Mặc định hoặc tùy chọn có ý nghĩa khác | Lập diff cấu hình và xác nhận giá trị hiệu lực |
| Thử trên cơ sở dữ liệu quá nhỏ | Ước lượng sai thời gian migration | Diễn tập với quy mô và đặc điểm đại diện |
| Khởi động hai phiên bản cùng ghi khi chưa có hỗ trợ | Rủi ro dữ liệu và trạng thái cụm không tương thích | Tuân theo phương án của đúng cặp phiên bản |
| Chạy phiên bản cũ trên schema mới để quay lui | Lỗi khởi động hoặc hành vi dữ liệu không được bảo đảm | Phục hồi một bộ phiên bản–dữ liệu tương thích đã thử |
| Chỉ kiểm tra đăng nhập mới | Bỏ sót refresh, phiên cũ và đăng xuất | Có fixture trạng thái trước/sau nâng cấp |
| Sửa client bằng cách bỏ kiểm tra bảo mật | Tạo rủi ro issuer, audience hoặc chữ ký | Sửa hợp đồng và cấu hình đúng nguyên nhân |
| Coi metadata mới là đối tác đã cập nhật | Tích hợp SAML hoặc OIDC vẫn lỗi ở bên nhận | Xác nhận cả phía phát hành và phía tiêu thụ |
| Không tính thay đổi phát sinh sau mở dịch vụ | Phục hồi lại quyền hoặc mật khẩu cũ | Định nghĩa mốc quay lui và đối chiếu bảo mật |

Nâng cấp Keycloak hoàn tất khi dữ liệu được chuyển đổi đúng, cấu hình có ý nghĩa đã xác nhận và các bên kết nối tiếp tục thực hiện hợp đồng danh tính an toàn. Bằng chứng cần bao phủ cả hoạt động thành công và quyết định từ chối, cùng một phương án phục hồi phù hợp với trạng thái dữ liệu thực tế.