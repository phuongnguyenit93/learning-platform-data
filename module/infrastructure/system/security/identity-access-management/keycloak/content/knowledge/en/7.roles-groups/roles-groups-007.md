# Role scope mapping và quyền có thể xuất hiện trong token

Một người dùng có thể sở hữu nhiều role trong Keycloak nhưng mỗi ứng dụng chỉ nên nhận những quyền cần cho công việc của mình. **Role scope mapping xác định phạm vi role mà một client hoặc client scope được phép đưa vào quá trình phát hành token.** Nó là một lớp giới hạn quyền được trình bày cho bên nhận, không phải thao tác cấp role cho người dùng.

Ví dụ, Lan có quyền đọc hóa đơn, duyệt hóa đơn và điều chỉnh tồn kho. Khi Lan mở ứng dụng chỉ đọc báo cáo hóa đơn, token của ứng dụng đó không cần mang cả quyền duyệt lẫn quyền điều chỉnh tồn kho. Muốn đạt kết quả này phải hiểu đồng thời role hiệu lực, role scope mapping, Full Scope Allowed, client scopes và protocol mappers.

Bài này tập trung vào token OIDC trong Keycloak. Các nguyên tắc về phạm vi và tối thiểu hóa dữ liệu vẫn hữu ích với giao thức khác, nhưng không áp dụng nguyên xi cấu trúc claim hoặc tham số OIDC cho SAML.

## 1. Bốn lớp cần phân biệt

Một role xuất hiện trong token thông thường phải đi qua nhiều lớp cấu hình:

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Role tồn tại | Quyền nào đã được định nghĩa? | `billing-api:invoice.approve` |
| Role hiệu lực của chủ thể | Người dùng hoặc service account có quyền đó từ đâu? | Nhận qua nhóm người duyệt |
| Role được phép trong phạm vi client | Client đang đăng nhập có được trình bày quyền đó không? | Role scope mapping chỉ cho phép `invoice.read` |
| Phát hành claim | Mapper đưa những role được chọn vào đâu? | `resource_access.billing-api.roles` |

Sau khi token được phát hành còn một lớp khác: **API xác minh token và quyết định cho phép hành động**. Việc token chứa role không tự làm mọi endpoint trở thành được phép truy cập.

### Role scope mapping không phải role assignment

Hai cấu hình dưới đây có ý nghĩa khác nhau:

```text
Gán role cho Lan:
  Lan có billing-api:invoice.approve

Role scope mapping của finance-web:
  finance-web được phép đưa billing-api:invoice.approve vào token
```

Nếu chỉ làm việc thứ hai, Lan chưa có quyền duyệt. Nếu chỉ làm việc thứ nhất, token do một client có phạm vi hẹp yêu cầu có thể vẫn không chứa quyền duyệt.

Đây là đặc điểm quan trọng khi một nền tảng danh tính tập trung phục vụ nhiều ứng dụng: quyền mà danh tính có và quyền mà một ứng dụng được phép sử dụng cần được quản trị riêng.

## 2. Mô hình phép giao

Với các mapper role chuẩn và một luồng phát hành thông thường, có thể dùng mô hình:

```text
U = tập role hiệu lực của chủ thể, gồm quyền kế thừa và composite
S = tập role được phép bởi scope của client và các client scope đang áp dụng

Role ứng viên để phát hành ≈ U ∩ S
```

Nếu Full Scope Allowed đang bật cho client, giới hạn role scope được mở rộng theo cơ chế đó; mọi role hiệu lực của chủ thể có thể trở thành ứng viên cho mapper. Đây vẫn không phải hành động cấp thêm role cho chủ thể.

Mô hình trên giúp giải thích phần chọn role, nhưng không phải bằng chứng rằng token cuối cùng chỉ có đúng phép giao này. Mapper còn quyết định vị trí, định dạng, loại token và dữ liệu phát hành. Các mapper gán cứng role, mapper đổi tên, extension hoặc logic phát hành riêng có thể làm kết quả khác với role assignment thông thường.

```mermaid
flowchart TD
    U[Role trực tiếp, group và composite của chủ thể] --> I[Chọn role phù hợp với phạm vi]
    C[Scope của client hoặc dedicated scope] --> S[Phạm vi role đang áp dụng]
    D[Default client scopes đủ điều kiện] --> S
    O[Optional client scopes đã yêu cầu và đủ điều kiện] --> S
    S --> I
    I --> M[Protocol mappers]
    M --> T[Claim trong token]
    T --> A[API xác minh token và thực thi policy]
```

Các client scope có thể có điều kiện áp dụng theo cấu hình, bao gồm điều kiện role liên quan. Không coi việc một client scope xuất hiện trong danh sách cấu hình là bằng chứng nó chắc chắn được áp dụng cho mọi người dùng và mọi request.

## 3. Ví dụ xuyên suốt: ứng dụng Finance Web

Realm `workforce` có các client:

- `finance-web`: ứng dụng giao diện mà người dùng đăng nhập.
- `billing-api`: API hóa đơn nhận access token.
- `inventory-api`: API tồn kho khác miền nghiệp vụ.

Lan có role hiệu lực:

```text
billing-api:invoice.read
billing-api:invoice.approve
billing-api:invoice.export
inventory-api:stock.adjust
```

Trong giai đoạn đầu, `finance-web` chỉ cần chức năng đọc. Phạm vi dự kiến:

```text
client yêu cầu token: finance-web
API nhận token: billing-api
role cần trình bày: billing-api:invoice.read
```

Kết quả mong muốn là Lan vẫn giữ các quyền nghiệp vụ của mình trong Keycloak, nhưng token cho luồng đọc không mang những quyền không cần thiết.

| Role hiệu lực của Lan | Trong phạm vi luồng đọc? | Có thể phát hành qua mapper role tương ứng? |
|---|---|---|
| `billing-api:invoice.read` | Có | Có |
| `billing-api:invoice.approve` | Không | Không từ đường chọn role chuẩn này |
| `billing-api:invoice.export` | Không | Không từ đường chọn role chuẩn này |
| `inventory-api:stock.adjust` | Không | Không từ đường chọn role chuẩn này |

Bảng nói về role ứng viên dưới cấu hình giới hạn nêu trên. Nếu một mapper khác tự thêm `invoice.export`, token vẫn có thể mang role đó. Vì vậy phải kiểm tra cả danh sách mapper và token thật, không chỉ màn hình role scope mapping.

## 4. Full Scope Allowed ảnh hưởng thế nào?

Full Scope Allowed là cấu hình quan trọng cần kiểm tra trên client. Khi bật, client không bị giới hạn vào một tập role scope hẹp theo cách mà người quản trị có thể đang kỳ vọng.

### Khi đang bật

Lan có nhiều role thì các role đó có thể đủ điều kiện để mapper phát hành, dù ứng dụng chỉ cần đọc hóa đơn. Token cuối vẫn phụ thuộc mapper, nên “Full Scope Allowed bật” không đồng nghĩa mọi token chắc chắn chứa mọi role.

Rủi ro thực tế gồm:

- Token tiết lộ quyền thuộc những ứng dụng không liên quan.
- Một client có thể nhận khả năng rộng hơn nhu cầu nghiệp vụ.
- Những role được cấp thêm sau này có thể xuất hiện mà đội sở hữu client không chủ động yêu cầu.
- Khó giải thích vì sao cùng một client lại mang role quản trị hoặc role của nhiều API.

### Khi tắt

Client cần được cấu hình role scope mappings phù hợp ở phạm vi trực tiếp/dedicated scope và các client scopes áp dụng. Không nên tắt rồi giả định bộ mapper mặc định sẽ tự biết tập quyền mong muốn.

Một trình tự phù hợp là:

1. Xác định các role mà luồng ứng dụng cần.
2. Cấu hình role scope mapping tương ứng.
3. Tắt Full Scope Allowed tại cấu hình đúng của client.
4. Phát hành token mới bằng luồng thực tế.
5. So sánh quyền mong đợi và quyền xuất hiện.

### Những điều Full Scope Allowed không làm

- Không tạo role mới trong realm hoặc client.
- Không gán role còn thiếu cho người dùng.
- Không thay thế audience validation ở API.
- Không tự cấu hình consent nghiệp vụ hoặc điều kiện truy cập tài nguyên.
- Không phải cam kết rằng token có thể dùng với mọi API.

Không bật lại quyền rộng chỉ để chữa một lỗi thiếu role khi chưa kiểm tra nguồn cấp quyền, client scope và mapper.

## 5. Role scope mapping nằm ở đâu trong mô hình client?

Keycloak hỗ trợ scope liên quan trực tiếp đến client và scope dùng lại qua client scopes. Ở một số giao diện, phần cấu hình dành riêng cho client được hiển thị dưới dạng dedicated scope; ở các giao diện khác có thể thấy khu vực Scope hoặc Role scope mappings trực tiếp.

Điểm cần hiểu là **quyền được chọn cho client nào**, không phải tên tab cụ thể.

### Phạm vi riêng của client

Cấu hình này phù hợp với những role chỉ cần cho một client cụ thể. Ví dụ `finance-web` luôn cần `billing-api:invoice.read` khi hoạt động.

Ưu điểm là dễ nhìn mối quan hệ một client–một tập quyền. Hạn chế là có thể lặp lại nếu nhiều client có cùng nhu cầu.

### Phạm vi dùng lại qua client scope

Một client scope có thể chứa protocol mappers và role scope mappings phục vụ một hợp đồng tích hợp dùng chung.

Ví dụ:

```text
client scope: billing-read
role scope mappings:
  billing-api:invoice.read
```

Client scope này có thể được gắn cho nhiều client được phép đọc Billing. Tuy nhiên, việc sửa nó có thể tác động đồng thời tới tất cả client đang sử dụng. Cần quản trị như một cấu hình chia sẻ, có chủ sở hữu và đánh giá phạm vi ảnh hưởng.

### Default client scope

Default client scope được xét áp dụng theo cấu hình của client mà không cần người dùng ghi riêng tên nó trong request theo cách của optional scope. Nó phù hợp với hợp đồng mà client luôn cần, với điều kiện chủ thể được phép sử dụng scope đó.

Không đặt quyền nhạy cảm vào một default client scope dùng chung cho nhiều ứng dụng chỉ để giảm thao tác cấu hình.

### Optional client scope

Optional client scope phải được client gắn và được yêu cầu đúng trong luồng hỗ trợ, đồng thời đáp ứng điều kiện áp dụng. Việc gửi một chuỗi tùy ý trong tham số `scope` không làm Keycloak tự tạo scope hoặc cấp quyền.

Ví dụ `billing-review` có thể mở rộng tập role được phép phát hành bằng:

```text
billing-api:invoice.approve
```

Nếu client đã được phép dùng optional scope này, request OIDC có thể yêu cầu:

```text
scope=openid billing-review
```

Trong URL thực tế, khoảng trắng phải được mã hóa phù hợp. Ví dụ chỉ minh họa giá trị scope, không phải một authorization request hoàn chỉnh.

Nếu Lan không có `invoice.approve`, yêu cầu `billing-review` không tự cấp role đó. Nếu client chưa được gắn optional scope tương ứng, chuỗi request cũng không tạo ra cấu hình còn thiếu.

## 6. Đừng nhầm các nghĩa của từ scope

Trong một hệ thống OIDC/Keycloak, “scope” có thể chỉ những khái niệm khác nhau:

| Khái niệm | Ý nghĩa |
|---|---|
| OAuth/OIDC scope trong request | Phạm vi mà client yêu cầu trong luồng giao thức, như `openid` hoặc tên optional client scope |
| Client scope trong Keycloak | Cấu hình có thể dùng lại, chứa mapper và role scope mapping |
| Role scope mapping | Tập role mà phạm vi client được phép sử dụng khi chọn quyền phát hành |
| Claim `scope` trong token | Biểu diễn scope do hệ thống phát hành theo cấu hình và luồng |
| Role trong token | Nhãn quyền ở claim role tương ứng |

Một token có:

```json
{
  "scope": "openid billing-review"
}
```

không đủ để kết luận người dùng có `invoice.approve`. API phải đọc và kiểm tra các bằng chứng quyền theo hợp đồng của nó. Ngược lại, một role có thể được phát hành qua cấu hình mặc định mà không có một chuỗi scope cùng tên với role.

Consent cũng không phải thao tác gán role. Người dùng đồng ý một yêu cầu của client không làm họ trở thành quản trị viên hoặc có một role mà quản trị phân quyền chưa cấp.

Không coi tên `billing-review`, `invoice.approve` và audience `billing-api` là ba cách viết tương đương của cùng một thứ. Chúng trả lời ba câu hỏi khác nhau: client yêu cầu cấu hình phạm vi nào, chủ thể có quyền gì và token dành cho bên nhận nào.

## 7. Protocol mapper quyết định hình thức token

Sau bước chọn role, mapper quyết định có phát hành role hay không và phát hành vào đâu.

Những yếu tố cần kiểm tra gồm:

- Mapper cho realm roles hay client roles.
- Mapper có giới hạn vào một client cụ thể hay không.
- Tên claim và đường dẫn claim.
- Dạng danh sách hoặc giá trị đơn.
- Loại token được thêm: access token, ID token hoặc vị trí khác được hỗ trợ.
- Mapper đổi tên, gán cứng role hoặc logic mở rộng.
- Những mapper được thừa hưởng từ default/optional client scopes.

### Ví dụ access token của luồng đọc

Với cấu hình phù hợp, payload có thể tương tự:

```json
{
  "iss": "https://identity.example.test/realms/workforce",
  "sub": "user-lan",
  "azp": "finance-web",
  "aud": "billing-api",
  "scope": "openid",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice.read"]
    }
  }
}
```

Đây là payload minh họa đã lược bỏ nhiều claim, không phải token hoàn chỉnh. Cấu trúc thực tế phụ thuộc mapper; audience cũng có thể là danh sách.

Các role realm, nếu được phát hành theo mapper tương ứng, thường có cấu trúc riêng như:

```json
{
  "realm_access": {
    "roles": ["employee"]
  }
}
```

Không gom mọi role ở mọi namespace rồi so tên. `resource_access["billing-api"].roles` khác role cùng tên của `inventory-api` và khác một realm role trùng tên.

### Mapper có thể tạo ngoại lệ cho mô hình phép giao

Nếu có mapper gán cứng role hoặc extension tự ghi claim, role trong token có thể không đến từ role assignment như người quản trị đang nghĩ. Một hardcoded role có thể phù hợp với một mục đích tích hợp rất cụ thể, nhưng phải được coi là một đường phát hành quyền riêng.

Khi audit, cần tìm cả:

```text
role được cấp ở đâu?
role được phép trong phạm vi nào?
mapper nào ghi role vào claim?
API nào tin claim đó?
```

Chỉ kiểm tra role scope mappings không đủ để chứng minh token không thể mang quyền ngoài dự kiến.

## 8. Audience là điều kiện độc lập

Role scope mapping chọn tập quyền có thể được trình bày. Audience xác định bên nhận mà token dành cho. API phải kiểm tra cả hai theo hợp đồng bảo mật.

Trong ví dụ:

```text
azp = finance-web
    client đã yêu cầu/được phát hành token trong luồng tương ứng

aud = billing-api
    bên nhận API được nêu trong token

role = billing-api:invoice.read
    quyền mà API Billing có thể kiểm tra
```

Không dùng riêng `azp` để thay thế audience validation. Token do `finance-web` nhận không tự động là token hợp lệ cho mọi API.

Keycloak có thể dùng audience mappers, bao gồm cách giải quyết audience dựa trên cấu hình role hoặc audience đặt rõ ràng. Không mặc định cứ thêm role scope mapping là audience của API chắc chắn được thêm đúng. Cần quan sát `aud` thật và cấu hình mapper tương ứng.

Một token có role đúng nhưng sai audience phải bị API từ chối theo chính sách xác minh. Một token đúng audience nhưng không có quyền duyệt cũng phải bị từ chối tại hành động duyệt.

ID token phục vụ client xác nhận kết quả đăng nhập; không dùng nó thay access token để gọi API chỉ vì trong đó tình cờ có claim role. Việc bật mapper vào ID token không biến nó thành token ủy quyền API đúng mục đích.

## 9. Các bước cấu hình một phạm vi đọc tối thiểu

Tên mục trong Admin Console có thể thay đổi theo phiên bản. Trình tự sau tập trung vào trạng thái cấu hình cần đạt.

### Bước 1: Xác định quyền đích

Ghi rõ:

```text
realm: workforce
client yêu cầu token: finance-web
API nhận: billing-api
role cần: billing-api:invoice.read
role không cần: invoice.approve, invoice.export, stock.adjust
```

Đồng thời kiểm tra `invoice.read` là client role của `billing-api`, không phải realm role hoặc role cùng tên thuộc client khác.

### Bước 2: Kiểm tra role hiệu lực của tài khoản thử nghiệm

Dùng một người dùng có quyền đọc và một người dùng không có quyền đọc. Với tài khoản có nhiều quyền, xác định các nguồn direct, group và composite.

Cần cả tài khoản nhiều quyền để chứng minh scope thực sự giới hạn token, lẫn tài khoản ít quyền để chứng minh scope không tự cấp quyền.

### Bước 3: Cấu hình role scope mappings

Trong phần dedicated scope/phạm vi tương ứng hoặc client scope được gắn cho `finance-web`, cho phép đúng role cần thiết. Kiểm tra mọi default và optional client scopes có thể mở rộng phạm vi.

Tắt Full Scope Allowed khi thiết kế yêu cầu giới hạn tường minh. Không để một cấu hình rộng khác vô tình làm role scope mapping hẹp mất tác dụng.

### Bước 4: Cấu hình mapper và audience

Đảm bảo mapper role phát hành vào access token theo hợp đồng API. Đảm bảo audience của Billing được xử lý đúng. Loại bỏ hoặc kiểm soát mapper gán cứng quyền không cần thiết.

### Bước 5: Phát hành token mới bằng luồng thật

Thực hiện đăng nhập hoặc yêu cầu token theo luồng mà ứng dụng đang dùng. Công cụ đánh giá client scopes nếu phiên bản cung cấp có thể giúp xem cấu hình dự kiến, nhưng không thay thế việc xác minh token phát hành thực tế.

Không chỉ giải mã phần payload rồi coi đó là token đã được xác minh. Khi kiểm tra hành vi API, API phải thực hiện xác minh chữ ký, issuer, audience, thời hạn và điều kiện liên quan.

### Bước 6: Kiểm chứng hành vi API

Token của luồng đọc phải đọc được dữ liệu được phép, không duyệt hoặc xuất được dữ liệu. Quy tắc tenant, quyền sở hữu tài nguyên và trạng thái nghiệp vụ tiếp tục được áp dụng.

Đừng kết thúc kiểm tra ở kết luận “claim trông đúng”. Kết quả phân quyền cần được chứng minh tại nơi thực hiện hành động.

## 10. Composite role có thể mở rộng scope ngoài dự kiến

Giả sử có composite:

```text
billing.reviewer
  -> billing-api:invoice.read
  -> billing-api:invoice.approve
```

Nếu dùng composite này trong role scope mappings, phải xem các role thành phần mà nó có thể mở ra. Sau này, nếu ai đó thêm `invoice.export` vào composite, phạm vi ứng viên của các client sử dụng composite cũng có thể thay đổi đối với chủ thể có quyền tương ứng.

Hai chiều cần đánh giá cùng lúc:

- Composite ở phía người dùng quyết định quyền hiệu lực mà họ sở hữu.
- Composite ở phía role scope mapping quyết định tập quyền mà client có thể trình bày.

Không chỉ so các tên role cấp cao rồi bỏ qua việc mở rộng. Một composite có tên `basic-access` vẫn có thể chứa quyền rất rộng nếu cấu trúc của nó thay đổi.

Với scope dùng chung, cần ghi nhận client nào phụ thuộc composite hoặc client scope đó. Thay đổi một cấu hình trung tâm có thể tác động nhiều ứng dụng mà không có thay đổi mã nguồn ở các ứng dụng ấy.

## 11. Service account cũng có hai phía quyền

Với luồng máy–máy sử dụng service account, tránh suy nghĩ rằng client đã được bật service account thì mọi role scope mapping sẽ trở thành quyền của nó.

Cần phân biệt:

```text
Phía danh tính máy:
  service account được gán những role nào?

Phía client/phát hành:
  role scope mappings và client scopes cho phép đưa những role nào vào token?
```

Kết quả qua mapper chuẩn chịu ảnh hưởng của cả hai phía. Một service account có `invoice.read` nhưng scope không cho phép có thể nhận token thiếu role. Scope cho phép `invoice.approve` nhưng service account không được gán role đó cũng không phải một cách cấp quyền duyệt.

Đối với luồng client credentials, các optional scope và điều kiện áp dụng phải được kiểm tra theo request và cấu hình hỗ trợ thực tế. Không sao chép kết quả từ luồng đăng nhập người dùng rồi giả định token máy–máy giống hệt.

Luồng token exchange, impersonation hoặc extension phát hành token có thể có quy tắc riêng. Phạm vi bài này không xem chúng là cách đi vòng qua role scope mapping; nếu sử dụng, phải kiểm tra hợp đồng và chính sách của từng luồng.

## 12. Thay đổi scope không sửa token đã phát hành

Access token thường là một bằng chứng đã được ký tại thời điểm phát hành. Sửa role scope mapping không làm payload của token cũ tự thay đổi.

Ví dụ:

1. Lúc 09:00, token chứa `invoice.approve` được phát hành.
2. Lúc 09:05, người quản trị bỏ quyền này khỏi scope của client.
3. Token cũ có thể vẫn chứa và được chấp nhận với role đó đến khi hết hiệu lực theo cơ chế xác minh/thu hồi của hệ thống.

Token mới cần được kiểm tra dưới cấu hình mới. Refresh có thể phát hành token mới theo ngữ cảnh hiện tại, nhưng không được coi là cơ chế tùy ý tăng phạm vi ngoài quyền đã được cấp cho luồng. Khi thay đổi optional scope, cần dùng luồng phù hợp và xác minh phạm vi thực tế.

Kế hoạch thu hẹp quyền cần xét:

- Token đang lưu hành và thời hạn của chúng.
- Phiên SSO và phiên riêng của ứng dụng.
- Cache phân quyền tại API hoặc gateway.
- Cơ chế thu hồi và hiệu lực thực tế của nó.
- Sự nhất quán cấu hình trong cụm Keycloak có tính sẵn sàng cao.

Không tuyên bố quyền bị thu hồi tức thời chỉ vì màn hình scope đã được cập nhật. Yêu cầu thu hồi khẩn cấp cần một thiết kế cụ thể cho token, phiên và các bên nhận.

## 13. Chẩn đoán token thiếu hoặc thừa role

### Token thiếu role mong muốn

Kiểm tra theo thứ tự:

1. Role có tồn tại đúng realm và đúng client không?
2. Chủ thể có role hiệu lực không, gồm group và composite?
3. Client yêu cầu token có đúng client đang được cấu hình không?
4. Full Scope Allowed đang ở trạng thái nào?
5. Role có trong scope trực tiếp/dedicated scope hoặc client scope đang áp dụng không?
6. Optional scope có được gắn, yêu cầu đúng và đủ điều kiện sử dụng không?
7. Mapper có phát hành role vào access token và đúng namespace không?
8. Token có thật sự mới hay đang xem một token cũ?

Không gán thêm role trực tiếp cho user như một thao tác thử thiếu kiểm soát. Nếu quyền đã có nhưng bị scope chặn, việc gán lại có thể không sửa nguyên nhân và còn làm mất dấu nguồn quyền.

### Token thừa role

Tìm các nguyên nhân:

- Full Scope Allowed vẫn bật.
- Default client scope dùng chung mở rộng tập role.
- Optional scope được yêu cầu ngoài dự kiến.
- Composite role chứa nhiều quyền hơn tên gọi gợi ý.
- Role đến từ group hoặc ancestor chưa được kiểm kê.
- Mapper gán cứng hoặc extension tự thêm claim.
- Ứng dụng đang đọc token của client khác hoặc token cũ.

Nếu token chỉ có tên role đúng nhưng thuộc client khác, đó còn có thể là lỗi đọc namespace tại ứng dụng. Sửa token không thay thế việc sửa logic xác minh ở API.

### Role đúng nhưng API vẫn từ chối

Kiểm tra audience, issuer, thời hạn, chữ ký và hợp đồng claim trước. Sau đó kiểm tra tenant, tài nguyên, trạng thái nghiệp vụ và những chính sách bổ sung. Không coi mọi lần từ chối là lỗi role scope mapping.

## 14. Ma trận kiểm chứng tối thiểu

Giả sử default scope chỉ cho `invoice.read`; optional scope `billing-review` cho `invoice.approve`; không có mapper gán cứng quyền.

| Chủ thể và yêu cầu | Role mong đợi trong token ứng viên |
|---|---|
| Có read, không có approve; chỉ luồng mặc định | Read |
| Có read và approve; chỉ luồng mặc định | Read |
| Có read và approve; yêu cầu optional scope hợp lệ | Read và approve |
| Có read, không có approve; yêu cầu optional scope | Không tự nhận approve |
| Có quyền tồn kho; scope chỉ dành cho Billing | Không mang quyền tồn kho từ đường chọn role chuẩn |
| Có nhiều quyền; Full Scope Allowed bật | Kiểm tra khả năng lộ thêm quyền qua mapper |
| Scope chứa composite vừa được mở rộng | Đánh giá các quyền thành phần mới |
| Token đúng role nhưng sai audience | API từ chối |
| Role cùng tên thuộc client khác | API từ chối quyền không đúng namespace |
| Scope đã thu hẹp nhưng dùng token cũ | Hành vi phù hợp với thời hạn/thu hồi đã thiết kế |

Ngoài kiểm tra token, cần thử endpoint đọc, duyệt, xuất dữ liệu và các trường hợp sai tenant. Đồng thời kiểm tra loại token mà ứng dụng thực sự gửi, tránh trường hợp công cụ thử dùng access token nhưng frontend lại gửi ID token.

Role scope mapping giúp một danh tính có nhiều quyền vẫn tương tác với từng ứng dụng bằng một tập quyền phù hợp. Thiết kế đạt yêu cầu khi có thể giải thích được nguồn role, phạm vi client, mapper phát hành và quyết định của API cho từng quyền xuất hiện trong token.