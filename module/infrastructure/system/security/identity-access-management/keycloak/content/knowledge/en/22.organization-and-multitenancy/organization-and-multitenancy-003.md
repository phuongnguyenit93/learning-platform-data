# Tên miền tổ chức và định tuyến đăng nhập

## 1. Tên miền giúp tìm đường đăng nhập, nhưng chưa chứng minh quyền tenant

Một nền tảng B2B phục vụ nhiều doanh nghiệp có thể nhận địa chỉ `lan@acme.example` và đề xuất đăng nhập qua nhà cung cấp danh tính của Acme. Cách này giúp người dùng không phải tự chọn giữa nhiều nút đăng nhập.

Tuy nhiên, chuỗi email mà người dùng nhập là một **gợi ý định tuyến**, không phải bằng chứng rằng người đó đã được xác thực hoặc là thành viên của tổ chức.

Ba quyết định cần tách riêng:

| Quyết định | Câu hỏi | Bằng chứng cần thiết |
| --- | --- | --- |
| Định tuyến | Nên đưa người dùng tới luồng hoặc IdP nào? | Cấu hình domain, tổ chức và ngữ cảnh được chấp nhận |
| Xác thực | Người quay về là ai? | Kết quả OIDC/SAML hợp lệ từ nguồn tin cậy |
| Phân quyền tenant | Người đó được làm gì trong tổ chức nào? | Membership, role, permission và dữ liệu tenant được kiểm tra |

Keycloak Organizations có thể tham gia mô hình tổ chức, domain và liên kết identity provider. Khả năng, tên trường và hành vi identity-first login phải được đối chiếu với phiên bản và authentication flow đang triển khai.

Bài học tập trung vào thiết kế định tuyến có ranh giới rõ ràng, tránh biến một tiện ích đăng nhập thành đường cấp quyền ngoài dự kiến.

## 2. Những loại tên miền dễ bị nhầm lẫn

Trong một hệ thống có nhiều tổ chức, từ “domain” có thể chỉ những thứ khác nhau:

| Loại | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Domain email của tổ chức | `acme.example` | Dùng nhận diện hoặc định tuyến theo miền email đã cấu hình |
| Hostname Keycloak | `sso.platform.example` | Địa chỉ dịch vụ xác thực được ứng dụng tin cậy |
| Hostname portal tenant | `acme.portal.example` | Điểm vào ứng dụng gắn với một tenant theo cấu hình |
| Hostname IdP doanh nghiệp | `identity.acme.example` | Máy chủ danh tính upstream của khách hàng |
| Issuer của realm | `https://sso.platform.example/realms/b2b` | Định danh nguồn phát hành token OIDC |

Thêm `acme.example` vào domain của một organization không tự tạo DNS, chứng thư TLS, hostname đăng nhập riêng hoặc một realm mới.

Tương tự, mở portal bằng `acme.portal.example` không tự chứng minh caller là thành viên Acme. Hostname có thể cung cấp ngữ cảnh tenant, nhưng ứng dụng vẫn phải kiểm tra membership sau xác thực.

Nếu nhiều organization nằm trong cùng realm, chúng thường dùng cùng issuer của realm theo cấu hình đó. Organization không tự trở thành một issuer độc lập chỉ vì có domain riêng.

## 3. Mô hình ánh xạ domain, organization và IdP

Một tổ chức có thể sở hữu nhiều domain và có một hoặc nhiều đường đăng nhập được chấp nhận.

Ví dụ thiết kế:

```text
Organization: Acme
  ID ổn định: org-acme
  Domain:
    acme.example
    acme.vn
  Identity provider đã liên kết:
    acme-oidc

Organization: Northwind
  ID ổn định: org-northwind
  Domain:
    northwind.example
  Identity provider đã liên kết:
    northwind-saml
```

`org-acme` và các alias ở đây chỉ là tên minh họa. Cần phân biệt ID tổ chức ổn định với tên hiển thị hoặc alias có thể thay đổi.

Một bảng định tuyến có thể được mô tả về mặt logic như sau:

```json
{
  "domainRoutes": [
    {
      "domain": "acme.example",
      "organizationId": "org-acme",
      "identityProviderAliases": ["acme-oidc"]
    },
    {
      "domain": "northwind.example",
      "organizationId": "org-northwind",
      "identityProviderAliases": ["northwind-saml"]
    }
  ]
}
```

Đây là mô hình thiết kế, không phải schema request quản trị Keycloak. Một phần hoặc toàn bộ ánh xạ có thể nằm trong cấu hình Organizations và flow phù hợp thay vì một file riêng của ứng dụng.

Nên thiết kế domain có chủ thể chịu trách nhiệm rõ ràng và xử lý xung đột đăng ký theo chính sách. Không để hai khách hàng độc lập cùng được tự động chọn từ một domain mà không có cách phân biệt đáng tin cậy. Kiểm tra cả ràng buộc của phiên bản Keycloak lẫn quy trình quản trị của nền tảng.

## 4. Cấu hình và kiểm chứng quyền kiểm soát domain

Trước khi dùng một domain để định tuyến đăng nhập doanh nghiệp, cần xác định ai được phép khai báo domain cho organization.

Một quy trình onboarding có thể gồm:

1. Xác nhận quản trị viên khách hàng có thẩm quyền với tổ chức.
2. Kiểm tra domain chưa thuộc một đăng ký xung đột theo chính sách.
3. Thu thập bằng chứng quyền kiểm soát domain, chẳng hạn một thử thách DNS hoặc quy trình xác minh doanh nghiệp phù hợp.
4. Xác minh độc lập cấu hình IdP và nguồn danh tính được tin cậy.
5. Thêm domain vào organization và bật quy tắc định tuyến cần thiết.
6. Chạy kiểm thử với người dùng được phép, người dùng ngoài tổ chức và trường hợp lỗi.
7. Ghi dấu vết người thực hiện, thời điểm và cơ sở chấp thuận.

Nếu giao diện hoặc API có trạng thái như domain đã xác minh, phải hiểu cơ chế thật của trạng thái đó trên phiên bản đang dùng. Không mặc định một dấu chọn quản trị đồng nghĩa Keycloak đã tự thực hiện thử thách DNS và xác minh quyền sở hữu bên ngoài.

Chứng minh kiểm soát DNS cũng chưa chứng minh mọi địa chỉ cùng domain đều là người dùng được cấp quyền. Nó phục vụ quản trị tên miền; membership và quyền vẫn cần được thiết lập theo chính sách.

Một hộp thư như `admin@acme.example` hoặc một email đã được xác minh có thể là dữ liệu của quy trình, nhưng không nên tự trở thành quyền quản trị toàn bộ organization nếu chưa có cơ chế cấp quyền phù hợp.

## 5. Chuẩn hóa domain trước khi đối chiếu

Đối chiếu domain cần rõ ràng và nhất quán giữa onboarding, đăng nhập và các thành phần quản trị.

Các nguyên tắc thực tế:

- Phân tích địa chỉ theo quy tắc email mà ứng dụng chấp nhận, không suy domain từ một URL bất kỳ.
- Chuẩn hóa phần domain theo quy tắc DNS/IDNA phù hợp; thống nhất cách lưu và so sánh tên miền quốc tế hóa.
- Xử lý khoảng trắng, dấu chấm cuối và dữ liệu không hợp lệ theo chính sách xác định trước.
- Không tự thay đổi ý nghĩa phần local của địa chỉ email chỉ để đơn giản hóa định tuyến.
- Đặt giới hạn độ dài và xử lý đầu vào có kiểm soát.

Ví dụ khi domain được đăng ký là `acme.example`:

| Đầu vào | Cách xử lý cần cân nhắc |
| --- | --- |
| `lan@acme.example` | Khớp domain đã đăng ký |
| `lan@ACME.EXAMPLE` | Có thể khớp sau chuẩn hóa phần domain |
| `lan@dept.acme.example` | Không tự khớp nếu chưa có chính sách cho subdomain |
| `lan@acme.example.attacker.example` | Không được khớp `acme.example` |
| `lan@notacme.example` | Không được khớp bằng phép tìm chuỗi con |
| Một domain Unicode nhìn gần giống | Phải đối chiếu giá trị đã chuẩn hóa, không dựa vào hình thức hiển thị |

Không dùng điều kiện kiểu:

```text
email contains "acme.example"
```

Nếu cho phép subdomain, phải có quy tắc ranh giới nhãn DNS chính xác và quy trình xác nhận phạm vi. Một phép so sánh hậu tố thiếu dấu phân cách có thể khớp cả domain không liên quan.

Không mặc định đăng ký domain gốc tự cấp quyền cho mọi subdomain, cũng không coi một wildcard được hỗ trợ ở nơi khác là wildcard domain của Organizations.

## 6. Luồng identity-first login

Identity-first login thường bắt đầu bằng một thông tin nhận diện như email hoặc username, rồi xác định cách đăng nhập tiếp theo.

```mermaid
flowchart TD
    START[Người dùng mở ứng dụng] --> CTX[Xác định ngữ cảnh tổ chức nếu có]
    CTX --> EMAIL[Nhận thông tin đăng nhập ban đầu]
    EMAIL --> LOOKUP[Đối chiếu domain với cấu hình tin cậy]
    LOOKUP --> MATCH{Có tuyến phù hợp?}
    MATCH -->|Có| IDP[Chọn IdP hoặc bước đăng nhập được cấu hình]
    MATCH -->|Không| FALLBACK[Luồng chung hoặc lựa chọn có kiểm soát]
    IDP --> AUTH[Xác thực tại nguồn tin cậy]
    FALLBACK --> AUTH
    AUTH --> MEMBER[Kiểm tra danh tính và membership]
    MEMBER --> TENANT[Thiết lập tenant được phép cho ứng dụng]
```

Trong Keycloak, việc dùng domain tổ chức, identity provider liên kết và các tùy chọn tự động redirect cần đúng với authentication flow đã cấu hình. Không chỉ thêm một domain rồi giả định mọi client và mọi flow sẽ tự có cùng hành vi.

Những thông tin như `login_hint` có thể giúp điền hoặc định tuyến, nhưng không xác thực người dùng. Nếu dùng `kc_idp_hint`, đó là gợi ý tới alias IdP được cấu hình trong Keycloak, không phải một URL IdP tùy ý do caller cung cấp.

Không tự tạo tên tham số như `tenant_hint` rồi coi nó là tính năng chuẩn tự được Keycloak thực thi. Ứng dụng có thể có tham số riêng, nhưng phải mô tả rõ nơi xử lý và kiểm tra.

## 7. Giữ ngữ cảnh tổ chức qua giao dịch đăng nhập

Người dùng có thể bắt đầu tại portal của Acme hoặc từ một lời mời vào Acme. Ngữ cảnh ban đầu cần được lưu trong giao dịch đăng nhập phía đáng tin cậy.

Ví dụ:

```text
Giao dịch đăng nhập:
  issuer được chấp nhận
  client ID
  organization ID dự kiến
  state và nonce
  dữ liệu PKCE
  đích quay về đã kiểm tra
  thời hạn
```

Không giữ organization ID chỉ trong một tham số mà callback nhận lại rồi tin nguyên trạng. `state` và kho giao dịch cần ràng buộc callback với ngữ cảnh đã khởi tạo theo khả năng của thư viện.

Sau khi xác thực:

1. Xác minh kết quả OIDC/SAML theo giao thức.
2. Xác định danh tính ổn định, không chỉ đọc email hiển thị.
3. Kiểm tra membership hoặc quy trình chấp nhận lời mời phù hợp.
4. Xác nhận organization được chọn là một organization mà chủ thể được phép sử dụng.
5. Chỉ sau đó mới thiết lập ngữ cảnh tenant cho phiên ứng dụng.

Nếu token chứa thông tin organization theo client scope hoặc mapper đã cấu hình, ứng dụng phải hiểu đúng hợp đồng của claim đó. Không mặc định mọi token đều có cùng cấu trúc hoặc chứa đúng organization mà caller tự chọn trên URL.

Nếu claim không đủ cho quyết định, dùng một nguồn membership đáng tin cậy hoặc bước kiểm tra được thiết kế rõ. Không tự điền organization vào principal chỉ từ domain của email vừa nhập.

## 8. Người ngoài domain và người thuộc nhiều tổ chức

Domain routing không bao phủ mọi quan hệ B2B.

### Khách mời dùng email khác domain

Một chuyên gia dùng `consultant@partner.example` có thể được mời vào Acme. Nếu chính sách cho phép, việc email không thuộc `acme.example` không tự phủ nhận membership đã được thiết lập hợp lệ.

Cần có đường vào phù hợp như lời mời hoặc lựa chọn organization sau xác thực. Đường này vẫn phải kiểm tra quyền, không phải ngoại lệ “bỏ qua tenant”.

### Một người thuộc nhiều organization

Một tài khoản có thể có nhiều membership theo mô hình triển khai. Domain email có thể gợi ý một organization nhưng không tự xác định toàn bộ các organization mà người đó được phép làm việc.

Ứng dụng có thể cho chọn một organization trong tập được phép sau xác thực. Khi đổi organization, kiểm tra lại membership và quyền; không chỉ thay một biến `tenantId` ở trình duyệt.

### Domain công cộng hoặc dùng chung

Không dùng một domain email công cộng làm căn cứ tự động đưa mọi người dùng vào cùng một khách hàng. Những domain chia sẻ cần một cơ chế phân biệt khác, chẳng hạn invitation hoặc ngữ cảnh organization được xác minh.

Nếu không có tuyến duy nhất, hiển thị lựa chọn có kiểm soát hoặc dùng luồng chung. Không chọn một khách hàng ngẫu nhiên hoặc lấy bản ghi đầu tiên trong kết quả.

## 9. Liên kết IdP không đồng nghĩa tin mọi email upstream

Một IdP doanh nghiệp phải được cấu hình và kiểm chứng riêng: issuer hoặc entity ID, khóa/chứng thư, endpoint, audience và các quy tắc xác minh của giao thức.

Sau đó cần quyết định claim nào được dùng cho liên kết tài khoản, email và membership. Không coi mọi giá trị `email` trong một assertion hoặc token là bằng chứng tổ chức nếu nguồn phát hành chưa được xác minh đúng.

Ngay cả email đã được xác minh cũng không tự mô tả role nghiệp vụ. Một người kiểm soát hộp thư thuộc domain không nhất thiết là quản trị viên hay người phê duyệt của tenant.

Việc liên kết tài khoản cần dựa trên quan hệ định danh đáng tin cậy theo mô hình broker. Không tự gộp tài khoản khác nhau chỉ vì email trùng, đặc biệt khi thay IdP hoặc chuyển domain.

Nếu một organization có nhiều IdP, định nghĩa khi nào chọn từng IdP hoặc cho người dùng lựa chọn. Không để một hint do caller tự sửa chuyển sang IdP không được chấp nhận cho ngữ cảnh đó rồi tự động giữ nguyên quyền tenant.

Ứng dụng cũng không nên tự khám phá issuer từ domain email bằng cách gọi tới mọi URL suy đoán. Cấu hình IdP tin cậy phải được quản lý, tránh gửi người dùng hoặc dữ liệu xác thực tới nơi không được kiểm soát.

## 10. Định tuyến lỗi phải có điểm dừng

Những tình huống sau cần hành vi rõ ràng:

| Tình huống | Hướng xử lý |
| --- | --- |
| Domain không được biết | Luồng chung, lựa chọn tổ chức hoặc thông báo phù hợp |
| Organization bị vô hiệu hóa | Dừng theo chính sách, không dùng tuyến cũ để tiếp tục |
| Nhiều IdP có thể phù hợp | Lựa chọn hoặc quy tắc đã xác định, không chọn tùy tiện |
| Người xác thực không có membership | Từ chối tenant hoặc xử lý invitation, không tự cấp quyền |
| IdP upstream lỗi | Thông báo hoặc fallback đã được phê duyệt, không mở một đường đăng nhập yếu hơn mặc định |
| Context organization mất hoặc không khớp | Kết thúc giao dịch hoặc yêu cầu chọn lại có kiểm soát |

Một lỗi thiếu membership không nên tự động redirect tới cùng IdP mãi. Người dùng có thể đã xác thực thành công nhưng không được phép vào organization đang chọn.

Nếu cho phép fallback từ IdP doanh nghiệp sang tài khoản cục bộ, phải đánh giá ảnh hưởng tới chính sách xác thực của khách hàng. Fallback không được vô tình bỏ MFA, yêu cầu nguồn danh tính hoặc quy tắc bắt buộc khác.

Thông báo và tốc độ phản hồi cũng cần được thiết kế để hạn chế việc dò tên khách hàng hoặc tài khoản ngoài nhu cầu sản phẩm. Có thể dùng thông báo chung và giới hạn tần suất thay vì trả toàn bộ ánh xạ domain/IdP cho mọi caller.

## 11. Domain thay đổi là một sự kiện vòng đời

Doanh nghiệp có thể đổi tên, mua thêm domain, tách công ty hoặc ngừng sử dụng một miền email. Thay domain routing không tự tương đương việc di chuyển hoặc xóa membership hiện có.

Quy trình thay đổi nên xem xét:

1. Bằng chứng quyền kiểm soát domain mới.
2. Xung đột với organization khác.
3. Ánh xạ tới IdP cũ hay IdP mới.
4. Tài khoản và liên kết danh tính hiện có.
5. Invitation chưa sử dụng và những link chứa ngữ cảnh cũ.
6. Phiên ứng dụng, token và cache đã được tạo trước thay đổi.
7. Thời điểm ngừng tuyến cũ và khả năng quay lại khi có lỗi.

Không tự chuyển tenant của người dùng chỉ vì thuộc tính email thay đổi. Membership phải được quản lý bằng chính sách và quy trình riêng.

Khi domain rời khỏi một organization, cần quyết định cách ngăn người khác nhận lại domain rồi kế thừa một ánh xạ cũ không còn phù hợp. Xác minh lại quyền kiểm soát, rà soát liên kết và giữ dấu vết thay đổi.

Thay hoặc tạo lại một IdP dưới alias quen thuộc cũng là thay đổi tin cậy. Không coi tên alias giống nhau là bằng chứng nguồn danh tính không đổi.

## 12. API không được dùng định tuyến làm phân quyền dữ liệu

Sau đăng nhập, một request có thể mang:

```http
GET /invoices/INV-1042 HTTP/1.1
Host: api.platform.example
Authorization: Bearer <access-token>
X-Tenant-Id: org-acme
```

Header tenant do caller gửi chỉ là một lựa chọn hoặc yêu cầu ngữ cảnh. API phải xác minh token, kiểm tra chủ thể có quyền trong organization đó và đối chiếu tenant của hóa đơn.

Không suy rằng người dùng đã đi qua `acme.portal.example` nên mọi request sau đó đều thuộc Acme. Không tin header proxy hoặc hostname do caller tự tạo nếu chúng không đến từ một chuỗi tin cậy được cấu hình đúng.

Nếu ứng dụng dùng claim organization trong token, phải kiểm tra issuer, audience và ý nghĩa claim theo hợp đồng trước khi dùng. Một role trùng tên ở hai tenant không nhất thiết có cùng phạm vi.

Các endpoint danh sách, export, job nền và dịch vụ gọi tiếp cũng phải giữ đúng ngữ cảnh tenant. Domain routing chỉ giúp chọn điểm vào, không tạo cách ly dữ liệu tự động trên toàn hệ thống.

## 13. Ma trận kiểm thử định tuyến đăng nhập

| Ca thử | Kết quả mong muốn |
| --- | --- |
| Email thuộc domain Acme đã cấu hình | Chọn đúng luồng hoặc IdP của Acme |
| Domain viết hoa hoặc dạng IDNA tương đương theo chính sách | Đối chiếu nhất quán |
| Domain chứa chuỗi giống Acme nhưng khác nhãn DNS | Không nhận nhầm |
| Subdomain chưa được cho phép | Không tự khớp domain gốc |
| Domain không biết | Có fallback rõ ràng, không cấp membership tùy tiện |
| Khách mời khác domain nhưng có membership hợp lệ | Vào được theo chính sách khách mời |
| Người cùng domain nhưng chưa được cấp quyền | Không tự có role hoặc dữ liệu tenant ngoài chính sách |
| Người thuộc nhiều organization | Chỉ chọn được organization trong tập được phép |
| Caller sửa organization hoặc IdP hint | Không vượt qua các ràng buộc membership và nguồn tin cậy |
| Context Acme nhưng xác thực về một danh tính không thuộc Acme | Không tự tạo phiên tenant Acme |
| IdP trả claim không đáp ứng hợp đồng | Bị từ chối hoặc xử lý lỗi theo chính sách |
| Domain hoặc organization bị ngừng sử dụng | Tuyến cũ và quyền còn hiệu lực được xử lý theo kế hoạch |
| Callback bị phát lại hoặc state sai | Không tạo phiên hợp lệ |
| Đăng nhập đúng nhưng gọi API tenant khác | API từ chối truy cập chéo tenant |
| Thay domain trong lúc token hoặc cache cũ còn tồn tại | Hiệu lực thực tế khớp chính sách thời hạn |

Kiểm tra từ trình duyệt thật để quan sát identity-first login, chuyển hướng IdP và callback. Đồng thời gọi API trực tiếp để chứng minh rằng thay đổi URL, hint hoặc header không làm tăng quyền.

## 14. Tiêu chí vận hành một tuyến domain đáng tin cậy

Với mỗi tuyến, nên có:

| Thông tin | Mục đích |
| --- | --- |
| Domain chuẩn hóa và organization ID | Tránh nhầm tên hiển thị hoặc domain gần giống |
| Cơ sở xác minh và người chịu trách nhiệm | Quản lý quyền khai báo tên miền |
| IdP alias cùng định danh nguồn tin cậy | Giữ đúng liên kết xác thực |
| Chính sách khách mời và nhiều membership | Xử lý trường hợp ngoài email doanh nghiệp |
| Fallback được phép | Tránh tự mở đường xác thực yếu hơn |
| Ngày kiểm thử và phiên bản cấu hình | Tái hiện hành vi sau nâng cấp |
| Quy trình đổi hoặc thu hồi domain | Quản lý vòng đời và ánh xạ cũ |

Log nên ghi kết quả định tuyến, mã tổ chức hoặc mã liên kết phù hợp mà không phát tán token, assertion hoặc toàn bộ dữ liệu cá nhân không cần thiết.

Tên miền tổ chức là công cụ tổ chức trải nghiệm đăng nhập. Nó có giá trị khi được gắn với cấu hình và nguồn danh tính đã xác minh, trong khi membership và quyền tenant vẫn được kiểm tra độc lập sau xác thực và tại API sở hữu dữ liệu.