# Protocol mapper chuyển thuộc tính thành claims

Protocol mapper là cấu hình giúp Keycloak lấy dữ liệu từ một nguồn xác định và biểu diễn dữ liệu đó trong thông điệp của giao thức. Với OIDC, đích thường là claim trong access token, ID token hoặc kết quả UserInfo. Với SAML, dữ liệu thường trở thành attribute trong assertion theo mapper tương ứng.

Một mapper không chỉ là thao tác đổi tên trường. Người thiết kế phải quyết định dữ liệu lấy từ đâu, có đáng tin cho mục đích sử dụng không, dùng kiểu gì, có nhiều giá trị không và client nào thực sự cần nhận. Mapper cấu hình sai có thể làm ứng dụng đọc sai dữ liệu hoặc tin một giá trị người dùng tự khai báo như một quyền đã được tổ chức xác nhận.

Bài học thuộc chương **Scopes và mappers**, tập trung vào đường đi từ thuộc tính người dùng tới claim OIDC, đồng thời nêu ranh giới với SAML và các loại mapper khác. Nội dung áp dụng cho nền tảng danh tính tập trung, không phụ thuộc ngôn ngữ hay framework bảo mật của ứng dụng.

## 1. Mô hình nguồn, phép biểu diễn và đích

Có thể đọc một mapper theo ba câu hỏi:

```text
Nguồn: lấy giá trị nào?
Biểu diễn: tên claim, kiểu dữ liệu và cấu trúc ra sao?
Đích: phát dữ liệu ở đâu và cho client nào?
```

Ví dụ:

```text
Nguồn: user attribute department_code
Tên claim: organization.department_code
Kiểu: String
Đa trị: không
Đích: access token cho các client được áp dụng scope tương ứng
```

Kết quả có thể là:

```json
{
  "organization": {
    "department_code": "CONTENT"
  }
}
```

Mapper không tự chứng minh người dùng thuộc phòng ban đó. Mức độ tin cậy đến từ hệ thống nào có quyền cấp và sửa `department_code`.

```mermaid
flowchart LR
    S[Nguồn danh tính hoặc hồ sơ] --> U[Thuộc tính người dùng trong mô hình Keycloak]
    U --> M[Protocol mapper]
    C[Client scope áp dụng] --> M
    M --> A[Access token]
    M --> I[ID token]
    M --> N[UserInfo nếu cấu hình]
    A --> R[API xác minh và sử dụng claim]
```

Không phải mọi mapper đều phát vào cả ba đích. Mỗi đích phải được cấu hình và kiểm tra riêng.

## 2. Phân biệt user property và user attribute

### 2.1. User property là trường có sẵn của mô hình người dùng

Các thông tin như username, email, họ hoặc tên có thể là property tiêu chuẩn của người dùng. Trong Admin API, chúng thường xuất hiện dưới dạng field riêng:

```json
{
  "username": "an",
  "email": "an@example.com",
  "firstName": "An",
  "lastName": "Nguyen"
}
```

Nếu muốn ánh xạ một property, dùng loại mapper phù hợp với property đó hoặc mapper tiêu chuẩn đã có. Không mặc định tạo User Attribute mapper với tên `firstName` sẽ đọc đúng trường property ở mọi cấu hình.

### 2.2. User attribute là thuộc tính mở rộng

Thông tin mở rộng thường nằm trong phần `attributes` của biểu diễn người dùng:

```json
{
  "username": "an",
  "attributes": {
    "preferred_language": ["vi"],
    "department_code": ["CONTENT"],
    "support_regions": ["vn", "sg"]
  }
}
```

Các giá trị thuộc tính trong biểu diễn này là danh sách chuỗi. Claim phát ra không nhất thiết giữ nguyên hình dạng đó: mapper quyết định phát một chuỗi, một danh sách hoặc kiểu khác được hỗ trợ.

### 2.3. Tên nguồn phải đúng

Các tên sau không nên được coi là tự động đồng nghĩa:

```text
preferred_language
preferredLanguage
language
```

Cần xác nhận tên thuộc tính đã được lưu thực sự trong mô hình người dùng. Nếu dữ liệu đến từ LDAP hoặc IdP, phải kiểm tra lớp mapping từ nguồn ngoài vào Keycloak trước khi kiểm tra mapper phát token.

## 3. Khai báo nguồn dữ liệu bằng User Profile

Một thuộc tính tự định nghĩa cần được quản lý cùng cấu hình User Profile và chính sách của realm:

- Thuộc tính có được nhận và lưu trong ngữ cảnh tương ứng không?
- Người dùng có được xem hoặc sửa không?
- Quản trị viên hay hệ thống cấp phát nào được ghi?
- Có validator cho định dạng, số lượng và giá trị hợp lệ không?
- Provider ngoài có hỗ trợ đọc/ghi không?

Nếu realm hạn chế thuộc tính chưa được quản lý và trường chưa được khai báo đúng, việc thêm mapper không tự làm dữ liệu nguồn xuất hiện.

Ví dụ:

| Thuộc tính | Nguồn có thẩm quyền | Cho người dùng tự sửa? | Mục đích claim |
|---|---|---|---|
| `preferred_language` | Người dùng | Có thể | Chọn ngôn ngữ giao diện |
| `department_code` | Hệ thống tổ chức | Thường không | Thông tin phòng ban theo hợp đồng |
| `employee_id` | Hệ thống nhân sự | Không theo luồng tự phục vụ thông thường | Đối chiếu nhân sự |
| `support_regions` | Quy trình cấp quyền nếu dùng để giới hạn tác nghiệp | Theo chính sách cụ thể | Ngữ cảnh hoạt động hoặc đầu vào chính sách |

Ẩn một trường khỏi giao diện không đủ để chứng minh nó không thể bị sửa qua API. Với claim ảnh hưởng quyền, kiểm soát quyền ghi phải ở phía máy chủ.

## 4. Chọn loại mapper phù hợp

Các mapper khác nhau có nguồn và mục đích khác nhau:

| Loại nguồn | Mapper hoặc cơ chế phù hợp | Điều cần chú ý |
|---|---|---|
| Property người dùng | User Property hoặc mapper tiêu chuẩn tương ứng | Dùng đúng property và tránh trùng mapper có sẵn |
| Thuộc tính mở rộng | User Attribute | Tên thuộc tính, kiểu, đa trị và quyền sửa |
| Role | Mapper role | Có xét quyền hiệu lực và phạm vi phát role theo cấu hình |
| Group | Mapper group membership | Cách phát tên/path và phạm vi thông tin |
| Giá trị cố định | Hardcoded claim theo loại được hỗ trợ | Mọi người nhận mapper có thể nhận cùng giá trị |
| Dữ liệu phiên hoặc nguồn đặc thù | Mapper tương ứng nếu hỗ trợ | Độ mới, vòng đời và nguồn tin cậy |

Không dùng một thuộc tính tự nhập để giả lập role chỉ vì dễ phát thành claim. Role, thuộc tính hồ sơ và permission có mô hình quản trị khác nhau.

Mapper tùy biến có thể cần thiết khi có yêu cầu riêng, nhưng làm tăng trách nhiệm về tương thích, xử lý lỗi và kiểm soát nguồn dữ liệu. Trước hết nên xác định mapper tích hợp có đáp ứng đúng hợp đồng hay không.

## 5. Chọn tên và cấu trúc claim

### 5.1. Tên claim là hợp đồng với ứng dụng

Ví dụ:

```text
Nguồn: department_code
Claim: department_code
```

Ứng dụng đọc đúng key này. Nếu đổi thành `department`, đó có thể là thay đổi phá vỡ hợp đồng dù dữ liệu nguồn không thay đổi.

Nên xác định rõ tên, kiểu và ý nghĩa trong tài liệu tích hợp, thay vì chỉ ghi `có thông tin phòng ban trong token`.

### 5.2. Claim lồng nhau

Với mapper hỗ trợ cách đặt tên theo đường dẫn, tên như:

```text
organization.department_code
```

có thể tạo object lồng:

```json
{
  "organization": {
    "department_code": "CONTENT"
  }
}
```

Ứng dụng phải đọc đúng cấu trúc object. Không mặc định đây là một key phẳng có chứa dấu chấm. Khi dùng tên claim có ký tự đặc biệt hoặc yêu cầu cấu trúc phức tạp, phải kiểm tra kết quả mapper thực tế.

### 5.3. Tránh ghi đè claim có nghĩa giao thức

Không dùng mapper thuộc tính tùy ý để thay `iss`, `sub`, `aud`, `exp` hoặc các claim điều khiển khác chỉ vì muốn tích hợp nhanh. Những claim này có ý nghĩa giao thức và cơ chế cấu hình riêng.

Tương tự, không tạo claim `email_verified` từ một trường người dùng tự sửa rồi coi đó là bằng chứng email đã được xác minh. Trạng thái xác minh phải đi từ cơ chế có thẩm quyền.

### 5.4. Tránh nhiều mapper ghi cùng một đích

Một claim có thể vô tình được tạo bởi mapper riêng của client và mapper trong client scope dùng chung. Điều này làm kết quả khó dự đoán hoặc phụ thuộc loại mapper/cấu hình.

Nên có một chủ sở hữu rõ cho mỗi claim. Nếu nhiều nguồn cùng tham gia, quy tắc kết hợp phải được thiết kế và kiểm thử, không dựa vào suy đoán về thứ tự thực thi.

## 6. Kiểu dữ liệu không chỉ là cách hiển thị

### 6.1. Chuỗi khác boolean và số

Các payload sau khác nhau:

```json
{
  "employee": "true",
  "approval_limit": "1000"
}
```

```json
{
  "employee": true,
  "approval_limit": 1000
}
```

Ứng dụng có thể từ chối hoặc xử lý sai nếu đang đợi boolean nhưng nhận chuỗi. Không dựa vào phép ép kiểu ngầm như coi mọi chuỗi không rỗng là `true`.

Tùy mapper và phiên bản, giao diện có thể hỗ trợ kiểu như chuỗi, boolean, số nguyên hoặc JSON. Cần chọn kiểu đúng và xác nhận kết quả bằng token mới.

### 6.2. Validator nguồn và kiểu mapper bổ sung cho nhau

Chọn kiểu boolean không thay thế việc ngăn người dùng ghi giá trị sai hoặc trái quyền. Cần kiểm soát dữ liệu nguồn trước khi chuyển đổi.

Nếu nguồn có `TRUE`, `1`, `yes` hoặc giá trị không hợp lệ, không mặc định mọi mapper sẽ chuyển đổi giống nhau. Xác định định dạng chuẩn, validator và hành vi lỗi mong muốn trong hợp đồng.

### 6.3. Mã có số không nhất thiết là số

Các giá trị như mã nhân viên `00127`, mã bưu chính hoặc mã tổ chức nên được giữ dạng chuỗi nếu số không có ý nghĩa tính toán. Chuyển thành số có thể làm mất số 0 đầu hoặc giới hạn độ lớn theo thư viện phía nhận.

Ngày tháng cũng cần hợp đồng định dạng rõ. Một chuỗi ngày không tự trở thành timestamp chỉ vì tên claim chứa từ `date`.

## 7. Thuộc tính đa trị

Giả sử nguồn có:

```json
{
  "support_regions": ["vn", "sg"]
}
```

Nếu hợp đồng cần nhiều giá trị, cấu hình mapper theo dạng đa trị phù hợp để token có thể chứa:

```json
{
  "support_regions": ["vn", "sg"]
}
```

### 7.1. Không dùng chuỗi phân cách thay cho danh sách nếu không có hợp đồng

Giá trị:

```json
{
  "support_regions": "vn,sg"
}
```

là một chuỗi, không phải hai phần tử. Ứng dụng phải tự tách và xử lý escaping nếu chọn cách này, nên thường khó hơn việc dùng mảng đúng kiểu.

### 7.2. Trường hợp chỉ có một hoặc không có giá trị

Cần xác định rõ:

- Một phần tử vẫn là mảng hay chuyển thành scalar?
- Không có nguồn thì claim bị bỏ, có mảng rỗng hay một giá trị khác?
- Có cho phép giá trị trùng không?
- Thứ tự có ý nghĩa hay chỉ là tập hợp?

Đừng để ứng dụng cấp quyền theo giá trị đầu tiên nếu cấu hình không bảo đảm ý nghĩa của thứ tự. Kiểm thử các trường hợp không có, có một và có nhiều giá trị.

### 7.3. Thuộc tính lớn làm tăng kích thước token

Đưa hàng nghìn mã nhóm hoặc vùng vào access token có thể vượt giới hạn header, proxy hoặc cookie ở những thành phần liên quan. Chỉ phát dữ liệu cần thiết và cân nhắc cơ chế truy vấn riêng khi dữ liệu quá lớn hoặc thay đổi nhanh.

## 8. Chọn đích: access token, ID token và UserInfo

| Đích | Mục đích điển hình | Quyết định cần đưa ra |
|---|---|---|
| Access token | Cung cấp bằng chứng và ngữ cảnh cho API đích | API có thực sự cần claim này không? |
| ID token | Thông tin xác thực người dùng cho OIDC client | Client có cần dùng claim khi thiết lập trải nghiệm/phiên không? |
| UserInfo | Trả thông tin qua endpoint theo token và scope phù hợp | Dữ liệu có nên được truy vấn thay vì luôn nằm trong token không? |

Không bật mọi đích theo thói quen. Một claim chỉ phục vụ giao diện có thể không cần xuất hiện trong mọi access token gửi tới nhiều API.

### 8.1. Dữ liệu trong token là ảnh chụp tại thời điểm phát

Nếu An đổi ngôn ngữ từ `en` sang `vi`, token đã phát trước đó vẫn giữ `en`. Mapper không sửa các JWT đang nằm trên thiết bị.

Ứng dụng cần quy định khi nào lấy token mới, gọi UserInfo hoặc cập nhật bản sao hồ sơ. Với claim ảnh hưởng quyền, phải thiết kế độ trễ và cơ chế thu hồi phù hợp hơn một thay đổi giao diện đơn giản.

### 8.2. UserInfo không tự có mọi claim

Dữ liệu UserInfo phụ thuộc scope, mapper, token và cấu hình tương ứng. Không bật claim ở ID token rồi mặc định UserInfo cũng trả claim ấy.

Nếu so sánh dữ liệu giữa token cũ và UserInfo được gọi sau một thay đổi, cần xét thời điểm và cách nguồn được đọc. Không kết luận hai giá trị khác nhau luôn là lỗi mapper.

### 8.3. Các chế độ token khác cần kiểm tra riêng

Nếu triển khai dùng lightweight token, introspection mở rộng hoặc cơ chế phát hành đặc thù của phiên bản, cần kiểm tra các tùy chọn mapper dành cho chế độ đó. Một claim xuất hiện trong công cụ đánh giá hoặc token thông thường chưa chứng minh nó xuất hiện trong mọi loại phản hồi.

## 9. Đặt mapper ở client hay client scope?

### 9.1. Mapper riêng của client

Phù hợp khi chỉ một client cần một hợp đồng riêng. Cấu hình dễ gắn với chủ sở hữu ứng dụng nhưng có thể bị lặp nếu nhiều client cần cùng dữ liệu.

Tùy phiên bản, giao diện có thể trình bày mapper riêng trong dedicated client scope hoặc khu vực tương ứng của client.

### 9.2. Mapper trong client scope dùng chung

Phù hợp khi nhiều client cần cùng claim với cùng tên, kiểu và nguồn. Có thể gắn scope dưới dạng default hoặc optional theo nhu cầu.

Ví dụ:

```text
Client scope: learning-profile
Mappers:
- preferred_language → preferred_language
- department_code → organization.department_code
```

Chỉ gắn scope cho các client thật sự cần dữ liệu. Thêm một claim nhạy cảm vào scope dùng chung có thể làm lộ dữ liệu cho nhiều ứng dụng mà không cần sửa từng client.

### 9.3. Scope áp dụng là điều kiện để mapper đóng góp

Nếu mapper nằm trong optional client scope, cần kiểm tra scope đã được gắn và được yêu cầu đúng chưa. Nếu client scope có điều kiện role, phải kiểm tra người dùng có đủ điều kiện áp dụng scope đó không.

Không thấy claim chưa chắc là tên thuộc tính sai. Mapper có thể chưa tham gia lần phát token đang kiểm tra.

## 10. Cấu hình ví dụ trong Admin Console

Giả sử cần phát `department_code` cho một API nội bộ:

1. Khai báo và kiểm soát thuộc tính `department_code` trong User Profile hoặc nguồn liên bang phù hợp.
2. Dùng tài khoản thử nghiệm có giá trị `CONTENT`.
3. Tạo hoặc chọn client scope `learning-profile` theo quy trình quản trị.
4. Thêm mapper thuộc loại User Attribute của giao thức OIDC.
5. Đặt nguồn thuộc tính là `department_code`.
6. Đặt claim đích là `organization.department_code`.
7. Chọn kiểu String và không đa trị cho hợp đồng này.
8. Bật phát vào access token nếu API cần; chỉ bật các đích khác khi có nhu cầu.
9. Gắn scope cho client dưới dạng phù hợp.
10. Phát token mới và kiểm tra claim cùng hành vi API.

Tên menu và lựa chọn hiển thị có thể khác giữa phiên bản. Cần đối chiếu ý nghĩa nguồn, đích, kiểu và điều kiện áp dụng thay vì chỉ làm theo vị trí nút trong một ảnh hướng dẫn cũ.

## 11. Ví dụ mapper qua Admin REST API

Đây là hình dạng một yêu cầu thêm User Attribute mapper vào client scope. Các mã trong URL là mã nội bộ đã được xác nhận, không phải mặc định dùng tên scope.

```http
POST /admin/realms/{realm}/client-scopes/{client-scope-id}/protocol-mappers/models HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Content-Type: application/json

{
  "name": "department-code-claim",
  "protocol": "openid-connect",
  "protocolMapper": "oidc-usermodel-attribute-mapper",
  "config": {
    "user.attribute": "department_code",
    "claim.name": "organization.department_code",
    "jsonType.label": "String",
    "multivalued": "false",
    "access.token.claim": "true",
    "id.token.claim": "false",
    "userinfo.token.claim": "false"
  }
}
```

Các giá trị trong `config` của representation này dùng chuỗi theo cấu trúc cấu hình mapper. Đoạn yêu cầu không tạo thuộc tính nguồn, không tự gắn scope với client và không cấp quyền cho người dùng.

Trước khi tạo, kiểm tra mapper hiện tại để tránh thêm một mapper khác cùng ghi vào claim đích. Sau khi lưu, đọc lại cấu hình và phát token theo luồng thật. Công cụ tự động hóa không nên chỉ kiểm tra response ghi thành công rồi kết luận hợp đồng token đã đúng.

## 12. Một hợp đồng claim có thể kiểm tra

Thay vì mô tả chung chung, có thể ghi:

```text
Claim: organization.department_code
Loại: chuỗi
Nguồn: thuộc tính department_code do hệ thống tổ chức cấp
Người dùng tự sửa: không
Đích: access token cho client được gắn learning-profile
Khi không có nguồn: ứng dụng không được suy ra phòng ban mặc định có quyền cao
Ý nghĩa: mã phòng ban để đối chiếu theo hợp đồng, không tự thay thế mọi kiểm tra quyền
Độ mới: theo thời điểm phát token và cơ chế cập nhật của hệ thống
```

Nếu ứng dụng dùng claim để giới hạn dữ liệu, bổ sung quy tắc kiểm tra tài nguyên, cache và hành vi khi giá trị không hợp lệ. Không biến một thông tin mô tả thành giấy phép truy cập toàn bộ dữ liệu cùng mã chỉ vì claim có mặt.

## 13. Kiểm tra và chẩn đoán

Khi claim không xuất hiện hoặc sai kiểu, đi theo thứ tự:

1. Đúng realm và đúng tài khoản chưa?
2. Giá trị nguồn có tồn tại không?
3. Đây là user property hay user attribute?
4. Tên nguồn có đúng tuyệt đối không?
5. User Profile/provider có cho nhận và lưu giá trị không?
6. Mapper có nằm trong scope đang áp dụng không?
7. Đúng default/optional scope và điều kiện sử dụng chưa?
8. Đúng loại token và đúng mapper target chưa?
9. Kiểu, đa trị và tên claim lồng nhau có đúng không?
10. Có mapper khác cùng ghi đích không?
11. Token có được phát sau thay đổi không?
12. Ứng dụng có đang đọc đúng cấu trúc và dùng cache riêng không?

Dùng chức năng đánh giá scope/token nếu phiên bản cung cấp để hỗ trợ quan sát, sau đó kiểm tra luồng thật. Không gửi token production lên công cụ giải mã công khai. Giải mã payload cũng không thay thế xác minh chữ ký và các điều kiện token.

### Các trường hợp nên kiểm thử

| Trường hợp | Kết quả cần xác nhận |
|---|---|
| Thuộc tính có một giá trị hợp lệ | Claim đúng tên và kiểu |
| Thuộc tính không tồn tại | Ứng dụng xử lý thiếu dữ liệu theo hợp đồng |
| Thuộc tính có nhiều giá trị | Không vô tình mất phần tử hoặc đổi mảng thành chuỗi |
| Dữ liệu không chuyển đổi được | Có hành vi lỗi được nhận biết, không tự cấp quyền theo giá trị mặc định nguy hiểm |
| Optional scope không được yêu cầu | Mapper không đóng góp như khi scope được áp dụng |
| Mapper chỉ bật access token | Không mặc định ID token/UserInfo cũng có claim |
| Người dùng sửa trường không được phép | Máy chủ không chấp nhận thay đổi trái quyền |
| Hai mapper cùng đích | Phát hiện và xử lý trùng cấu hình |
| Dữ liệu nguồn đổi sau khi cấp token | Token cũ giữ ảnh chụp; cơ chế cập nhật được hiểu rõ |
| Nhiều client dùng chung scope | Chỉ các client được phép nhận đúng dữ liệu cần thiết |

## 14. Ranh giới bảo mật và dữ liệu cá nhân

Token có chữ ký không mặc định là token có mã hóa. Các bên cầm một JWT có thể đọc payload nếu nó chỉ được ký theo cấu hình thông thường.

Không đưa password, OTP seed, client secret, khóa riêng hoặc dữ liệu không cần thiết vào claim. Với email, mã nhân viên, mã tổ chức hoặc dữ liệu nhạy cảm khác, chỉ phát cho client và tài nguyên cần dùng.

Mapper cũng không phải nơi tốt để nhét toàn bộ hồ sơ người dùng. Token lớn làm tăng chi phí truyền, dễ chạm giới hạn hạ tầng và khó kiểm soát các bản sao dữ liệu ở nhiều hệ thống.

Nếu một claim liên quan đến tenant hoặc quyền phê duyệt, phải kiểm tra nguồn có thẩm quyền và điểm thực thi. Chữ ký Keycloak chứng minh token được phát theo cấu hình của Keycloak, không tự biến một thuộc tính tự khai báo thành thông tin đã được tổ chức xác thực.

## 15. Với SAML và những hợp đồng khác

Mapper SAML có thể chuyển dữ liệu thành attribute trong assertion, với tên attribute, định dạng và quy tắc đa trị phù hợp. Không sao chép cấu hình claim OIDC rồi giả định Service Provider đọc được cùng cấu trúc.

Dù dùng giao thức nào, vẫn cần xác định:

```text
Nguồn có thẩm quyền
→ quy tắc ánh xạ
→ tên và kiểu dữ liệu đầu ra
→ bên được phép nhận
→ cách bên nhận sử dụng và kiểm tra
```

Khi đổi tên hoặc kiểu dữ liệu, đánh giá các ứng dụng đang phụ thuộc. Có thể cần giai đoạn chuyển đổi có kiểm soát, nhưng không nên giữ hai claim mâu thuẫn mà không có quy tắc ưu tiên rõ ràng.

## 16. Bài thực hành

Trong một realm thử nghiệm, tạo ba thuộc tính:

```text
preferred_language: một chuỗi
support_regions: nhiều chuỗi
employee_code: chuỗi có thể bắt đầu bằng số 0
```

Tạo client scope và mapper phù hợp, rồi thực hiện:

1. Phát token với dữ liệu đầy đủ.
2. Kiểm tra kiểu JSON và cách đọc tại ứng dụng.
3. Bỏ một thuộc tính nguồn và kiểm tra hành vi thiếu dữ liệu.
4. Đổi `support_regions` từ một sang nhiều giá trị.
5. Xác nhận `employee_code` không mất số 0 đầu.
6. Phát token khi scope được và không được áp dụng.
7. So sánh access token, ID token và UserInfo theo cấu hình đích.
8. Đổi thuộc tính và so sánh token cũ với token mới.

Kết quả cần đạt là giải thích được từng claim đến từ đâu, vì sao có kiểu đó, client nào nhận và người dùng có được phép ảnh hưởng đến nguồn hay không. Khi đường đi này rõ ràng, protocol mapper trở thành một hợp đồng dữ liệu có thể kiểm chứng thay vì một tập tùy chọn chỉ được chỉnh đến khi token trông có vẻ đúng.