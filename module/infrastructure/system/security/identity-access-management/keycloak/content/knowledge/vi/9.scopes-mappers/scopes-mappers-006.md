# Kiểu dữ liệu, tên claim và vị trí xuất hiện

Một mapper có thể lấy đúng thuộc tính nhưng vẫn tạo ra một hợp đồng tích hợp sai: mã nhân viên bị mất số 0 đầu, chuỗi `"false"` bị ứng dụng hiểu là đúng, danh sách tenant biến thành chuỗi phân cách bằng dấu phẩy hoặc claim chỉ xuất hiện trong ID token trong khi API đang đọc access token.

Trong Keycloak, thiết kế mapper phải xác định đồng thời ba yếu tố: **claim tên gì, có kiểu dữ liệu nào và được phát hành ở đâu**. Bên nhận còn phải biết nguồn dữ liệu, cách xử lý giá trị thiếu và thời điểm dữ liệu có thể thay đổi.

Bài này dùng OIDC/JWT làm ví dụ chính. Các nguyên tắc về hợp đồng dữ liệu cũng áp dụng cho SAML, nhưng kiểu biểu diễn, tên attribute và vị trí phát hành phải được thiết kế theo đúng giao thức.

## 1. Claim là hợp đồng giữa bên phát hành và bên nhận

Claim là một thông tin được phát hành về chủ thể hoặc ngữ cảnh token. Nó không chỉ là một field được thêm vào JSON để ứng dụng tiện sử dụng.

Một hợp đồng claim cần trả lời:

| Thành phần | Câu hỏi |
|---|---|
| Tên và đường dẫn | Bên nhận đọc field nào, có phân biệt hoa thường không? |
| Kiểu dữ liệu | Chuỗi, boolean, số, mảng hay object? |
| Số lượng giá trị | Không có, một hay nhiều? |
| Nguồn | User attribute, group, role, session hay nguồn được quản trị khác? |
| Thẩm quyền | Ai được sửa dữ liệu nguồn? |
| Vị trí | Access token, ID token, UserInfo hoặc nơi hỗ trợ khác? |
| Chủ thể nhận | Client/API nào thực sự cần thông tin? |
| Giá trị thiếu/sai | Bỏ claim, từ chối hay áp dụng mặc định nào? |
| Độ mới | Bản chụp tại lúc phát hành hay cần truy vấn dữ liệu hiện tại? |
| Giới hạn | Kích thước, số phần tử và tập giá trị hợp lệ là gì? |

Ví dụ một đặc tả ngắn:

```text
claim: platform.tenant_ids
kiểu: array<string>
nguồn: danh sách tenant được cấp từ quy trình quản trị tin cậy
vị trí: access token cho API cần kiểm tra tenant
khi thiếu: không được suy ra quyền truy cập toàn bộ tenant
thay đổi dữ liệu: có thể chưa phản ánh trong token đã phát hành
```

Tên đúng và chữ ký hợp lệ chưa đủ để chứng minh dữ liệu đúng với nghiệp vụ. Nếu người dùng tự sửa được thuộc tính dùng làm `tenant_ids`, mapper có thể ký và phát hành chính dữ liệu không đáng được tin cho mục đích đó.

## 2. Phân biệt nguồn dữ liệu và kiểu dữ liệu phát hành

Nhiều thuộc tính người dùng/nhóm trong mô hình quản trị Keycloak được biểu diễn như key với danh sách các giá trị chuỗi. Mapper có thể chuyển đổi những chuỗi đó thành kiểu JSON khác nếu loại mapper và cấu hình hỗ trợ.

Ví dụ nguồn quản trị:

```json
{
  "attributes": {
    "user_code": ["001245"],
    "support_enabled": ["false"],
    "max_active_jobs": ["5"],
    "tenant_ids": ["tenant-a", "tenant-b"]
  }
}
```

Payload đích theo hợp đồng có thể là:

```json
{
  "platform": {
    "user_code": "001245",
    "support_enabled": false,
    "max_active_jobs": 5,
    "tenant_ids": ["tenant-a", "tenant-b"]
  }
}
```

Ví dụ này mô tả kết quả mong muốn khi cấu hình mapper phù hợp, không phải hành vi tự xảy ra chỉ vì tên thuộc tính giống tên claim.

Cần phân biệt:

```text
kiểu lưu tại nguồn
    -> cách mapper chuyển đổi
    -> kiểu JSON được phát hành
    -> kiểu mà ứng dụng xác minh và sử dụng
```

Không dùng kiểu dữ liệu trong một hệ thống làm bằng chứng rằng mọi bước còn lại đều hiểu giống nhau.

## 3. Chọn chuỗi, boolean hoặc số

### Chuỗi cho định danh và mã

Những giá trị như mã nhân viên, số tài khoản nội bộ, mã tenant hoặc mã vùng thường là định danh, không phải số để tính toán.

```json
{
  "user_code": "001245"
}
```

Nếu chuyển thành số:

```json
{
  "user_code": 1245
}
```

thì số 0 đầu bị mất. Một số định danh lớn cũng có thể bị làm tròn ở consumer không biểu diễn chính xác mọi số nguyên lớn.

Không dùng kiểu số chỉ vì dữ liệu hiện tại chỉ có chữ số. Hỏi xem giá trị có cần thực hiện phép tính hay không và số 0 đầu có ý nghĩa không.

### Boolean phải là boolean theo hợp đồng

Hai giá trị này khác nhau:

```json
{
  "support_enabled": false
}
```

```json
{
  "support_enabled": "false"
}
```

Ở một số ngôn ngữ, chuỗi không rỗng có thể được coi là đúng trong điều kiện. Ví dụ JavaScript:

```javascript
Boolean("false") // true
```

Nếu `support_enabled` là đầu vào cho một quyết định có tác động, consumer không nên dựa vào truthiness. Nó cần yêu cầu kiểu boolean và so sánh rõ ràng theo hợp đồng.

Cách mapper xử lý chuỗi nguồn không hợp lệ như `"yes"`, `"0"` hoặc chuỗi rỗng phải được kiểm tra. Không giả định mọi loại mapper đều chuyển đổi giống nhau.

### Số cho đại lượng có phạm vi rõ ràng

Một giá trị như số tác vụ tối đa có thể dùng số nguyên:

```json
{
  "max_active_jobs": 5
}
```

Hợp đồng vẫn phải quy định:

- Có chấp nhận số âm hoặc bằng 0 không?
- Giới hạn lớn nhất là bao nhiêu?
- Có bắt buộc số nguyên không?
- Giá trị thiếu có làm mất quyền hay dùng một mức nền đã xác định?

Keycloak có các lựa chọn kiểu JSON cho những mapper hỗ trợ, chẳng hạn chuỗi, boolean và một số dạng số nguyên. Tập lựa chọn chính xác phụ thuộc mapper/phiên bản. Không suy ra mọi kiểu của một ngôn ngữ lập trình đều có một lựa chọn tương ứng trên giao diện.

Với số nguyên lớn, cần kiểm tra độ chính xác ở tất cả consumer. JavaScript Number chẳng hạn không biểu diễn chính xác mọi số nguyên vượt phạm vi an toàn của nó. Định danh dài nên được giữ dưới dạng chuỗi.

## 4. Đơn trị và đa trị là một quyết định độc lập

Kiểu phần tử và số lượng phần tử là hai chiều khác nhau.

```text
string                 -> một chuỗi
array<string>          -> danh sách chuỗi
integer                -> một số nguyên
array<integer>         -> danh sách số nguyên
object                 -> một cấu trúc
array<object>          -> danh sách cấu trúc
```

Một mapper có tùy chọn multivalued thường ảnh hưởng cách biểu diễn mảng. Không bật/tắt chỉ dựa vào số giá trị đang có ở một tài khoản thử nghiệm.

### Giữ hình thức ổn định khi chỉ có một giá trị

Nếu hợp đồng là danh sách tenant, nên giữ:

```json
{
  "tenant_ids": ["tenant-a"]
}
```

thay vì lúc một giá trị thì chuỗi, lúc nhiều giá trị thì mảng:

```json
{
  "tenant_ids": "tenant-a"
}
```

Việc biến đổi theo số phần tử làm consumer phải đoán kiểu và dễ tạo lỗi phân quyền.

### Chuỗi phân cách không tự là mảng

Hai giá trị sau không tương đương:

```json
{
  "tenant_ids": ["tenant-a", "tenant-b"]
}
```

```json
{
  "tenant_ids": "tenant-a,tenant-b"
}
```

Nếu nguồn lưu cả danh sách thành một chuỗi có dấu phẩy, bật multivalued không nhất thiết tự tách chuỗi theo ý muốn. Cần chuyển đổi được định nghĩa rõ ràng hoặc sửa cách quản lý dữ liệu nguồn.

### Không chọn phần tử đầu tiên làm chính sách

Nếu nguồn có nhiều giá trị nhưng mapper được cấu hình đơn trị, hành vi chọn giá trị cần được xác nhận. Không dựa vào một thứ tự ngẫu nhiên hoặc không được bảo đảm để xác định tenant chính, vùng hoạt động hay mức quyền.

Nếu nghiệp vụ chỉ cho phép một giá trị, phải kiểm tra ràng buộc đó tại nguồn và xác định hành vi khi có xung đột. Nếu nghiệp vụ cho phép nhiều giá trị, dùng cấu trúc đa trị và để ứng dụng xác minh lựa chọn hiện tại thuộc tập được phép.

## 5. Object và dữ liệu JSON có cấu trúc

Một số mapper/cấu hình hỗ trợ kiểu JSON hoặc tạo object lồng nhau. Cấu trúc có thể hữu ích khi nhiều claim cùng thuộc một miền ứng dụng:

```json
{
  "platform": {
    "schema_version": 1,
    "tenant_ids": ["tenant-a"],
    "support_regions": ["apac", "emea"]
  }
}
```

Không coi một chuỗi chứa dấu ngoặc nhọn tự là object:

```json
{
  "platform": "{\"tenant_ids\":[\"tenant-a\"]}"
}
```

Ở ví dụ thứ hai, `platform` vẫn là một chuỗi JSON theo hợp đồng ngoài cùng. Consumer phải parse thêm mới có object, làm tăng độ phức tạp và nguy cơ xử lý không thống nhất.

Nếu dùng dữ liệu JSON từ thuộc tính nguồn, cần kiểm tra:

- JSON có hợp lệ không.
- Field nào được cho phép và có bắt buộc không.
- Kiểu dữ liệu và giới hạn độ sâu/kích thước.
- Người sửa nguồn có thể chèn những field mang ý nghĩa quyền hay không.
- Giá trị lỗi làm phát hành thất bại, bị bỏ qua hay được xử lý thế nào.

Không đưa một object tự do do người dùng khai báo vào token rồi tin mọi field bên trong là quyền do tổ chức cấp. Chữ ký bảo vệ dữ liệu sau khi phát hành, không thay quy trình xác thực tính đúng của nguồn.

## 6. Thiết kế tên claim và namespace

Tên claim là một phần của hợp đồng, phân biệt chính xác theo quy tắc JSON/JWT và consumer. `tenant_id`, `tenantId` và `TenantId` không nên được coi là cùng một key.

Một quy ước tổ chức có thể chọn:

```text
user_code
tenant_ids
support_enabled
```

hoặc gom dưới namespace:

```text
platform.user_code
platform.tenant_ids
platform.support_enabled
```

Quy ước cần nhất quán với cách mapper diễn giải tên.

### Dấu chấm có thể biểu diễn đường dẫn lồng nhau

Với những mapper Keycloak hỗ trợ đường dẫn claim, cấu hình:

```text
Token Claim Name = platform.tenant_ids
```

có thể tạo:

```json
{
  "platform": {
    "tenant_ids": ["tenant-a"]
  }
}
```

Nó khác một key literal chứa dấu chấm:

```json
{
  "platform.tenant_ids": ["tenant-a"]
}
```

Cách escape dấu chấm hoặc xử lý tên đặc biệt phụ thuộc mapper. Nếu muốn key literal, kể cả tên dạng URI có dấu chấm trong host, phải kiểm tra quy tắc đặt tên/escape và payload thật. Không chỉ nhìn chuỗi trong màn hình cấu hình để kết luận cấu trúc JSON.

### Tránh xung đột giữa object và scalar

Nếu một mapper ghi `platform` dưới dạng chuỗi, còn mapper khác ghi `platform.tenant_ids`, hai cấu hình đang tranh chấp cấu trúc.

Tương tự, hai mapper cùng ghi một claim có thể tạo hành vi ghi đè hoặc tổng hợp tùy implementation. Không dùng thứ tự hiển thị như một cam kết ưu tiên.

Mỗi claim hoặc nhánh object nên có chủ sở hữu rõ ràng. Nếu cần hợp nhất, phải thiết kế và kiểm chứng cách hợp nhất, không để nó là kết quả tình cờ của nhiều mapper.

## 7. Không ghi tùy tiện lên claim giao thức

Những claim như `iss`, `sub`, `aud`, `exp`, `iat`, `nbf`, `azp`, `nonce`, `auth_time`, `acr`, `amr` hoặc `cnf` có ý nghĩa trong giao thức hoặc hồ sơ bảo mật tương ứng.

Không lấy một user attribute cùng tên rồi phát hành để thay giá trị mà cơ chế giao thức đang quản lý. Ví dụ:

- `aud` phải phản ánh bên nhận được cấu hình đúng, không phải chuỗi user tự chọn.
- `sub` nhận diện chủ thể theo hợp đồng issuer, không phải tên hiển thị.
- `exp` là thời điểm hết hiệu lực token, không phải ngày hết hạn hợp đồng lao động.
- `amr`/`acr` không nên được khai báo tùy ý để tạo cảm giác người dùng đã hoàn thành MFA.
- `cnf` không có tác dụng ràng buộc token nếu bên nhận không kiểm tra bằng chứng tương ứng.

Khi cần thay đổi audience hoặc một giá trị giao thức, dùng cơ chế chuyên biệt được hỗ trợ và kiểm tra toàn bộ bên nhận. Giữ thông tin nghiệp vụ riêng dưới một tên không gây nhầm lẫn, chẳng hạn `platform.contract_end_date`.

Các claim chuẩn thời gian như `exp` và `iat` sử dụng quy ước NumericDate tương ứng, thường là giây chứ không phải mili giây. Không dùng đơn vị của hệ thống khác để ghi đè chúng.

## 8. Chọn đúng vị trí phát hành

Một mapper có thể có các lựa chọn thêm vào những loại token/response khác nhau. Tập cờ thực tế phụ thuộc mapper và phiên bản.

| Vị trí | Bên nhận và mục đích | Điều cần tránh |
|---|---|---|
| ID token | Client OIDC xác nhận kết quả đăng nhập và nhận thông tin cần thiết | Dùng thay access token gọi API |
| Access token | API/resource server theo audience | Nhồi toàn bộ hồ sơ chỉ vì tiện truy cập |
| UserInfo | Client gọi endpoint theo luồng và scope phù hợp | Coi là API trả mọi thuộc tính user |
| Introspection khi có hỗ trợ cấu hình tương ứng | Bên nhận được phép hỏi trạng thái và metadata token | Coi response giống hệt JWT payload |
| Biến thể token giảm claim khi deployment sử dụng | Theo hợp đồng riêng của hệ thống | Giả định mọi cờ access token tác động giống nhau tới mọi biến thể |

### ID token

ID token phục vụ client xác nhận thông tin đăng nhập. Một claim tên hiển thị có thể cần ở đây nếu client có nhu cầu và chính sách cho phép.

Một API không được chấp nhận ID token chỉ vì nó chứa role hoặc tenant. Audience và mục đích của token phải phù hợp API.

### Access token

Access token dành cho bên nhận được xác định theo audience và cấu hình. Những claim phục vụ phân quyền phải có nguồn đáng tin, kiểu ổn định và được API xác minh cùng token.

Không yêu cầu backend dùng một claim chỉ có trong ID token rồi chữa bằng cách gửi thêm ID token thay bằng chứng truy cập phù hợp. Cần sửa hợp đồng phát hành hoặc thiết kế truy xuất dữ liệu.

### UserInfo

UserInfo có thể trả claim theo scope và mapper. Bên nhận phải xử lý response từ endpoint tin cậy theo luồng OIDC, bao gồm kiểm tra sự phù hợp của subject với danh tính đăng nhập theo yêu cầu giao thức.

Không coi việc gọi UserInfo là cách tự động có dữ liệu mới nhất của mọi hệ thống nguồn. Độ mới còn phụ thuộc đồng bộ, lưu trữ và cách triển khai.

### Introspection

Introspection có kiểm soát truy cập riêng. Nếu token không active, không sử dụng các field phụ như một bằng chứng quyền hợp lệ.

Một claim bật vào access token không mặc định được trả trong introspection hoặc ngược lại. Cần kiểm tra các tùy chọn mapper và response thực tế của phiên bản.

## 9. Tối thiểu hóa dữ liệu theo từng bên nhận

JWT có chữ ký không đồng nghĩa nội dung được mã hóa. Bên có token thường có thể đọc payload. Token còn có thể xuất hiện tại client, gateway, API hoặc công cụ quan sát nếu vận hành không đúng.

Trước khi bật một claim ở nhiều vị trí, cần hỏi:

```text
bên nhận nào cần?
cần để hiển thị hay ra quyết định quyền?
có thể dùng định danh thay thông tin cá nhân không?
có cần đưa vào mọi request không?
client scope nào phân phối nó?
```

Ví dụ, mã trung tâm chi phí có thể cần cho một ứng dụng nội bộ nhưng không cần cho mọi API. Danh sách đầy đủ group có thể tiết lộ dự án, tổ chức hoặc tenant không liên quan.

Một scope dùng chung chứa mapper mới có thể mở rộng dữ liệu cho nhiều client đang liên kết. Vì vậy thay đổi vị trí phát hành là thay đổi quyền phân phối thông tin, không chỉ là bật thêm một checkbox.

Không thêm secret, private key, cookie hoặc credential hệ thống khác vào claim để ứng dụng tiện sử dụng. Token không phải kho bí mật được phân phối an toàn cho mọi consumer.

## 10. Giá trị thiếu, rỗng và null cần được phân biệt

Các trường hợp sau khác nhau:

```json
{}
```

```json
{"tenant_ids": null}
```

```json
{"tenant_ids": []}
```

```json
{"tenant_ids": ""}
```

Không mặc định mapper sẽ phát hành `null` khi thiếu nguồn; nó có thể bỏ claim hoặc có hành vi khác theo loại mapper. Hợp đồng phải chọn cách xử lý mà hai phía có thể kiểm chứng.

Với dữ liệu phân quyền, một nguyên tắc phù hợp thường là thiếu hoặc sai kiểu không được mở rộng quyền. Ví dụ danh sách tenant thiếu không có nghĩa “mọi tenant”.

Nếu dùng giá trị mặc định, phải chứng minh nó không tạo quyền ngoài ý muốn. Một fallback như `role = admin` khi thiếu claim rõ ràng là nguy hiểm; một quota nền cũng phải được chủ nghiệp vụ xác định, không tự suy đoán trong code.

Nguồn có dữ liệu lỗi có thể làm quá trình phát hành thất bại, làm claim bị bỏ hoặc tạo giá trị không mong muốn tùy mapper. Cần chuẩn bị cách phát hiện và sửa dữ liệu nguồn thay vì chỉ thêm fallback ở consumer.

## 11. Consumer phải xác minh schema sau khi xác minh token

Giải mã payload không phải xác minh token. API cần kiểm tra chữ ký, issuer, audience, thời hạn và các điều kiện theo hồ sơ trước khi sử dụng claim.

Sau đó vẫn cần kiểm tra kiểu và giá trị. Mã giả:

```text
claims = verifyAccessToken(request.token)
context = requireObject(claims["platform"])
tenants = requireArrayOfNonEmptyStrings(context["tenant_ids"])

if request.tenantId not in tenants:
    deny

if action requires support mode:
    require context["support_enabled"] is exactly boolean true

apply resource and business rules
```

Mã giả không phải API của một thư viện. Nó thể hiện hai bước độc lập: xác minh bằng chứng và xác minh hợp đồng dữ liệu.

Không ép mọi thứ sang chuỗi rồi so sánh bằng tiền tố. Không tự tách mảng từ một chuỗi nếu hợp đồng yêu cầu mảng. Nếu cần hỗ trợ schema cũ trong migration, việc chuẩn hóa phải được định nghĩa rõ ràng và có thời hạn.

API cũng không nên chỉ dựa vào việc claim tồn tại. Một mảng rỗng, một chuỗi rỗng hoặc giá trị ngoài tập cho phép cần hành vi xác định.

## 12. Quy trình cấu hình mapper có thể kiểm chứng

### Bước 1: Viết hợp đồng ngắn

Ví dụ:

| Field | Giá trị |
|---|---|
| Nguồn | Thuộc tính `tenant_ids` từ quy trình quản trị |
| Claim | `platform.tenant_ids` dạng object lồng |
| Kiểu | Danh sách chuỗi |
| Vị trí | Access token cho API có nhu cầu |
| Thiếu/xung đột | Không cấp phạm vi tenant ngoài bằng chứng hợp lệ |
| Consumer | Billing API |

### Bước 2: Chọn đúng nơi chứa mapper

Dùng dedicated scope/cấu hình riêng nếu chỉ một client cần. Dùng client scope chia sẻ nếu nhiều client dùng cùng hợp đồng và có quản trị phạm vi thay đổi.

Xem những mapper đã tồn tại để tránh ghi trùng claim. Xác nhận client scope được liên kết đúng kiểu default/optional và request thực tế có áp dụng nó.

### Bước 3: Cấu hình kiểu và số lượng giá trị

Chọn JSON type được mapper hỗ trợ, cấu hình multivalued nếu cần và đặt tên claim đúng quy tắc đường dẫn. Nếu lấy dữ liệu từ group/ancestor hoặc nhiều nguồn, kiểm tra cách tổng hợp và ưu tiên thực tế.

### Bước 4: Chọn vị trí phát hành tối thiểu

Bật đúng access token, ID token, UserInfo hoặc vị trí hỗ trợ cần thiết. Không bật tất cả để tránh phải quyết định.

### Bước 5: Phát hành và quan sát dữ liệu thực

Dùng tài khoản có dữ liệu đại diện và token mới. Kiểm tra hình thức JSON thật, không chỉ xem màn hình cấu hình hoặc kiểu lưu ở user attributes.

Nếu môi trường có công cụ đánh giá mapper/token, dùng để hỗ trợ chẩn đoán rồi kiểm chứng lại bằng luồng ứng dụng thật.

### Bước 6: Kiểm tra tại bên nhận

Chứng minh consumer đọc đúng key, kiểm tra đúng kiểu và xử lý thiếu/sai theo hợp đồng. Với claim bảo mật, thử cả request phải bị từ chối.

Không dùng công cụ giải mã token công khai để phân phối token production cho bên ngoài. Quan sát payload bằng công cụ nội bộ phù hợp và tránh lưu credential vào bằng chứng.

## 13. Thay đổi schema mà không mở rộng quyền vô tình

Những thay đổi sau có thể phá vỡ consumer:

- Đổi `tenant_id` từ chuỗi thành `tenant_ids` dạng mảng.
- Đổi boolean thành chuỗi.
- Chuyển claim từ top-level vào object lồng nhau.
- Đổi đơn vị số hoặc đơn vị thời gian.
- Chỉ phát hành trong ID token thay vì access token.
- Thêm mapper khác ghi lên cùng key.

Có thể dùng version hợp đồng, chẳng hạn `platform.schema_version`, nếu các bên thực sự quản lý và kiểm tra nó. Một số version trong token tự nó không bảo đảm tương thích.

Một kế hoạch migration cần:

1. Kiểm kê client scope, mapper và consumer đang dùng schema cũ.
2. Chuẩn bị consumer hiểu schema mới theo quy tắc rõ ràng.
3. Xác định giai đoạn phát hành song song nếu cần, tránh hợp quyền cũ/mới ngoài dự kiến.
4. Kiểm tra token cũ, phiên và cache trong thời gian chuyển tiếp.
5. Dừng schema cũ sau thời hạn và xác minh không còn phụ thuộc.

Không sửa claim dùng chung để đáp ứng một ứng dụng mà chưa đánh giá các client khác. Không dựa vào “JSON dễ thêm field” để coi mọi thay đổi là không phá vỡ hợp đồng.

Token đã ký vẫn mang dữ liệu tại thời điểm phát hành. Thay thuộc tính hoặc mapper không sửa payload token cũ. Với điều kiện thay đổi nhanh và nhạy cảm, cần đánh giá liệu claim là nguồn quyết định phù hợp hay phải tra cứu trạng thái hiện tại.

## 14. Ranh giới với SAML

SAML truyền thông tin qua assertion và các attribute, không qua cùng cấu trúc JSON như JWT.

| Yêu cầu | OIDC/JWT | SAML |
|---|---|---|
| Tên dữ liệu | Claim name/JSON path theo mapper | Attribute Name và cấu hình liên quan |
| Nhiều giá trị | JSON array | Nhiều AttributeValue theo hợp đồng |
| Kiểu dữ liệu | JSON string/boolean/number/object | Biểu diễn và kiểu theo assertion/parser |
| Vị trí | ID token, access token, UserInfo... | Assertion/attribute theo luồng |

Không coi dấu chấm trong tên SAML attribute tự tạo object lồng như một mapper JSON. Cũng không giả định chuỗi `"false"` trong assertion sẽ được mọi thư viện trả về boolean.

Mỗi tích hợp cần hợp đồng và kiểm chứng parser thực tế. Subject, audience, chữ ký và thời hạn assertion vẫn phải được xác minh trước khi sử dụng attribute.

## 15. Ma trận kiểm chứng kiểu, tên và vị trí

| Trường hợp | Điều cần xác nhận |
|---|---|
| Mã `001245` | Giữ dạng chuỗi và không mất số 0 |
| Giá trị nguồn `false` | Đầu ra là boolean nếu hợp đồng yêu cầu |
| Boolean bị phát hành thành chuỗi | Consumer không coi chuỗi không rỗng là quyền được bật |
| Một và nhiều tenant | Cùng một hình thức mảng ổn định |
| Nguồn nhiều giá trị nhưng cấu hình đơn trị | Không chọn một giá trị ngoài chính sách |
| Object JSON và chuỗi chứa JSON | Không bị nhầm thành cùng một kiểu |
| Claim dùng dấu chấm | Payload lồng/literal đúng với hợp đồng |
| Mapper tranh chấp cùng key | Có một kết quả chủ đích, không phụ thuộc thứ tự mơ hồ |
| Dữ liệu thiếu, null, rỗng hoặc sai kiểu | Không mở rộng quyền ngoài bằng chứng |
| Claim chỉ bật vào ID token | API không tự có claim trong access token |
| UserInfo/introspection | Response được kiểm tra riêng, không suy từ JWT payload |
| Shared scope được sửa | Consumer khác không nhận dữ liệu hoặc schema ngoài dự kiến |
| Thuộc tính bảo mật do user tự sửa | Không được tin để cấp quyền nếu nguồn không có thẩm quyền |
| Token trước và sau thay đổi | Độ mới và hiệu lực được hiểu rõ |
| Consumer SAML | Kiểu và số lượng giá trị đúng với assertion/parser |

Mapper đạt yêu cầu khi bên phát hành và bên nhận cùng hiểu một cấu trúc, một ý nghĩa và một phạm vi sử dụng. Kiểu dữ liệu, tên claim và vị trí xuất hiện phải được thiết kế như hợp đồng bảo mật có vòng đời, thay vì các tùy chọn chỉ cần bật cho token có thêm thông tin.