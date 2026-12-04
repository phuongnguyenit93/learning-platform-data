# Claim tùy chỉnh và hợp đồng dữ liệu

Trong OpenID Connect (OIDC), **claim** là một thuộc tính mô tả chủ thể, phiên xác thực hoặc ngữ cảnh phát hành token. Các claim chuẩn như `sub`, `name`, `email`, `email_verified` có ý nghĩa được tiêu chuẩn quy định. Khi ứng dụng cần thêm dữ liệu riêng như mã tổ chức, mã nhân viên, nhóm nghiệp vụ hoặc cấp thành viên, OpenID Provider (OP) có thể cung cấp **custom claim**.

Custom claim chỉ hữu ích khi client và provider thống nhất một **hợp đồng dữ liệu**: tên claim, ý nghĩa, kiểu dữ liệu, nguồn phát hành, điều kiện xuất hiện, nơi chuyển claim, cách cập nhật, phạm vi tin cậy và chính sách riêng tư. Nếu hai bên chỉ thống nhất tên mà không thống nhất ngữ nghĩa, một giá trị như `role: "admin"` có thể bị hiểu khác nhau và dẫn đến cấp quyền sai.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, claim kết nối xác thực danh tính với việc trao đổi thông tin giữa ứng dụng và provider. Module phân biệt OAuth 2.0 dùng cho ủy quyền với OIDC dùng cho xác thực, đồng thời áp dụng cho web, mobile và dịch vụ. Vì đây là nội dung security chung, ví dụ và nguyên tắc dưới đây không phụ thuộc Java, Spring hay Spring Security.

## 1. Claim là gì và nằm ở đâu?

Claim là một cặp tên/giá trị trong tập thông tin được phát hành hoặc trả về bởi OP. Với OIDC, claim thường xuất hiện trong:

- **ID token:** chứa các claim về issuer, chủ thể, client nhận token và sự kiện xác thực. Client OIDC xác minh ID token trước khi dùng claim để thiết lập danh tính hoặc phiên.
- **UserInfo response:** endpoint OIDC trả về các claim về người dùng khi client gửi access token phù hợp. Client phải kiểm tra `sub` trong UserInfo khớp với `sub` của ID token đã xác minh.
- **Access token:** có thể chứa claim phục vụ resource server, đặc biệt khi access token là JWT. Những claim này phục vụ quyết định truy cập API; client không được mặc định mọi access token đều là JWT hoặc có cùng cấu trúc.
- **Dữ liệu hồ sơ từ API riêng:** ứng dụng có thể lấy thông tin nghiệp vụ từ API sau khi nhận access token. Dữ liệu đó không tự động trở thành claim OIDC.

Một claim không có cùng ý nghĩa chỉ vì nó xuất hiện trong một JWT. Bên nhận và mục đích của token quyết định thành phần nào được phép sử dụng dữ liệu. Client dùng ID token để xác minh đăng nhập; resource server dùng access token để kiểm tra quyền truy cập tài nguyên.

## 2. Claim chuẩn và custom claim

OIDC định nghĩa các claim chuẩn để các provider và client có thể trao đổi thông tin theo ngữ nghĩa thống nhất. Ví dụ:

| Claim chuẩn | Kiểu thường gặp | Ý nghĩa |
|---|---|---|
| `iss` | string | Issuer phát hành token |
| `sub` | string | Định danh chủ thể trong phạm vi issuer |
| `aud` | string hoặc array | Bên nhận token |
| `exp`, `iat`, `auth_time` | number | Thời hạn, thời điểm phát hành và thời điểm xác thực |
| `name` | string | Tên hiển thị đầy đủ |
| `given_name`, `family_name` | string | Tên và họ |
| `preferred_username` | string | Tên người dùng ưu tiên hiển thị |
| `profile`, `picture`, `website` | string | URI hồ sơ, ảnh và website |
| `email` | string | Địa chỉ email |
| `email_verified` | boolean | Provider đã xác minh quyền kiểm soát email theo quy trình của mình |
| `phone_number` | string | Số điện thoại theo định dạng được thống nhất |
| `phone_number_verified` | boolean | Provider đã xác minh số điện thoại |
| `birthdate` | string | Ngày sinh theo định dạng OIDC quy định |
| `locale`, `zoneinfo` | string | Ngôn ngữ/khu vực và múi giờ |
| `address` | object | Địa chỉ có các trường con như `street_address`, `locality`, `region`, `postal_code`, `country` |
| `updated_at` | number | Thời điểm cập nhật thông tin hồ sơ, biểu diễn theo Unix time |

**Custom claim** là claim bổ sung do provider và client thống nhất để phục vụ một nhu cầu cụ thể. Ví dụ trong một nền tảng học tập:

```json
{
  "https://claims.example.org/learning/tenant_id": "org-482",
  "https://claims.example.org/learning/member_type": "instructor",
  "https://claims.example.org/learning/course_groups": ["networking", "security"],
  "https://claims.example.org/learning/account_status": "active"
}
```

Tên có dạng URI trong ví dụ là định danh namespace nhằm giảm nguy cơ trùng tên giữa các tổ chức. URI này không nhất thiết là endpoint để client truy cập. Các giá trị chỉ minh họa; provider cần xác định nguồn dữ liệu và ý nghĩa chính thức của từng claim.

### Không tự đặt lại ý nghĩa claim chuẩn

Không dùng tên claim chuẩn cho dữ liệu riêng có ngữ nghĩa khác. Ví dụ, không dùng `email_verified` để biểu diễn việc quản trị viên đã phê duyệt tài khoản, vì client có thể hiểu sai đó là trạng thái xác minh email. Hãy tạo custom claim có tên riêng, mô tả rõ ý nghĩa.

## 3. Phân biệt scope và claim

Scope và claim liên quan nhưng không đồng nghĩa:

- **Scope** là quyền hoặc nhóm quyền mà client yêu cầu và AS có thể cấp. Scope thường được dùng để xác định loại dữ liệu hoặc thao tác client được phép truy cập.
- **Claim** là dữ liệu cụ thể được trả về trong ID token, UserInfo hoặc access token theo hợp đồng của provider.

Ví dụ, scope `profile` có thể cho phép client yêu cầu một nhóm claim hồ sơ chuẩn như `name`, `family_name`, `given_name`, `picture` hoặc `locale`. Scope `email` liên quan đến `email` và `email_verified`. Tuy nhiên, việc yêu cầu scope không bảo đảm provider sẽ trả mọi claim trong mọi tình huống; dữ liệu có thể thiếu, chưa được người dùng cung cấp, bị giới hạn bởi consent hoặc chính sách provider.

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Scope | Client được yêu cầu/cấp nhóm quyền nào? | `openid profile email courses.read` |
| Claim | Giá trị thuộc tính cụ thể là gì? | `email_verified: true`, `tenant_id: "org-482"` |
| Consent | Người dùng hoặc chính sách đã chấp thuận quyền nào? | Cho phép ứng dụng đọc hồ sơ cơ bản |
| Authorization policy | Chủ thể có được thực hiện hành động trên tài nguyên cụ thể không? | Giảng viên được sửa nội dung khóa học do mình phụ trách |

Không suy ra quyền quản trị chỉ từ việc một claim xuất hiện. Resource server vẫn phải kiểm tra access token, scope, tenant, quan hệ với tài nguyên và chính sách nghiệp vụ.

## 4. Hợp đồng dữ liệu cho custom claim

Trước khi phát hành custom claim, provider và client cần mô tả hợp đồng đủ rõ để hai bên diễn giải cùng một cách. Hợp đồng nên ghi nhận ít nhất các nội dung sau:

| Thuộc tính hợp đồng | Nội dung cần thống nhất | Ví dụ |
|---|---|---|
| Tên claim | Tên duy nhất, có namespace nếu cần | `https://claims.example.org/learning/tenant_id` |
| Định nghĩa | Ý nghĩa nghiệp vụ chính xác | Mã tenant mà danh tính đang hoạt động thuộc về |
| Kiểu dữ liệu | string, boolean, number, array hoặc object | `string` |
| Cấu trúc | Định dạng, trường con, cardinality và giới hạn | Một mã tenant, không phải danh sách |
| Nguồn dữ liệu | Hệ thống có thẩm quyền tạo giá trị | Directory của tổ chức |
| Chủ thể chịu trách nhiệm | Đội quản lý dữ liệu và đội vận hành provider | Identity team |
| Điều kiện xuất hiện | Khi nào claim có mặt, rỗng hoặc bị lược bỏ | Chỉ xuất hiện khi tài khoản thuộc tenant đã xác minh |
| Kênh phát hành | ID token, UserInfo, access token hay API riêng | UserInfo và access token dành cho API tổ chức |
| Audience và mục đích | Thành phần nào được phép dùng claim | API học tập của đúng tenant |
| Scope/consent | Quyền nào cần có để nhận claim | `tenant.profile.read` |
| Độ mới | Khi nào giá trị được cập nhật và token phản ánh thay đổi ra sao | Đồng bộ trong vài phút; token cũ giữ giá trị đến khi hết hạn |
| Độ tin cậy | Cách xác minh issuer, chữ ký và nguồn dữ liệu | Chỉ chấp nhận từ issuer tổ chức đã đăng ký |
| Riêng tư | Mục đích, phân loại và thời hạn lưu | Không dùng mã tenant để theo dõi ngoài mục đích dịch vụ |
| Phiên bản | Cách thay đổi mà không phá client cũ | Bổ sung claim mới trước khi ngừng claim cũ |
| Lỗi | Hành vi khi dữ liệu không có hoặc nguồn bị lỗi | Bỏ claim tùy chọn; từ chối thao tác cần tenant nếu không xác định được |

Hợp đồng cần trả lời rõ: “Ai phát hành?”, “Ai được dùng?”, “Giá trị có nghĩa gì?”, “Giá trị được cập nhật khi nào?” và “Ứng dụng phải làm gì nếu claim không có?”. Đây là các câu hỏi quan trọng hơn việc chỉ thống nhất một chuỗi JSON.

## 5. Quy tắc đặt tên và namespace

Tên claim nên ổn định, có ý nghĩa, tránh trùng với claim chuẩn và claim do hệ thống khác định nghĩa. Với custom claim có khả năng được nhiều ứng dụng sử dụng, có thể dùng URI thuộc namespace do tổ chức kiểm soát, ví dụ:

```text
https://claims.example.org/identity/employee_id
https://claims.example.org/organization/tenant_id
https://claims.example.org/learning/member_type
```

Không nên dùng các tên quá chung như `role`, `type`, `status`, `group` hoặc `id` nếu không có namespace và định nghĩa cụ thể. Hai provider có thể dùng `role` với ý nghĩa khác nhau: một bên mô tả vai trò trong tổ chức, bên kia mô tả vai trò trong ứng dụng. Client không nên đoán ngữ nghĩa theo tên.

Quy ước đặt tên nên nhất quán về chữ thường, dấu gạch dưới hoặc quy tắc đã thống nhất. Không thay đổi tên claim tùy tiện sau khi client đã tích hợp. Nếu cần thay đổi, dùng giai đoạn tương thích: phát hành tên mới, hỗ trợ cả hai trong thời gian chuyển đổi, cập nhật client, đo mức sử dụng rồi mới ngừng tên cũ.

## 6. Kiểu dữ liệu, cấu trúc và giá trị hợp lệ

Hợp đồng phải quy định kiểu dữ liệu chính xác. Không chuyển kiểu ngầm giữa string, boolean và number.

Ví dụ hợp lệ theo hợp đồng:

```json
{
  "https://claims.example.org/learning/active": true,
  "https://claims.example.org/learning/seat_limit": 120,
  "https://claims.example.org/learning/member_type": "instructor",
  "https://claims.example.org/learning/course_groups": ["security", "networking"]
}
```

Nếu claim được định nghĩa là boolean, client không nên chấp nhận các giá trị chuỗi như `"true"`, `"yes"` hoặc `"1"`. Nếu là number, cần xác định có cho phép số âm, số thập phân và giới hạn tối đa hay không. Với array, cần xác định phần tử có trùng nhau không, thứ tự có ý nghĩa không và số lượng tối đa. Với object, cần mô tả schema của từng trường con.

Ví dụ schema khái niệm cho claim thành viên:

```json
{
  "type": "object",
  "required": ["member_type", "active"],
  "properties": {
    "member_type": {
      "type": "string",
      "enum": ["learner", "instructor", "administrator"]
    },
    "active": { "type": "boolean" },
    "organization_id": { "type": "string", "minLength": 1 }
  },
  "additionalProperties": false
}
```

Đây là ví dụ schema để minh họa hợp đồng, không phải quy định rằng mọi custom claim OIDC phải dùng JSON Schema. Có thể đặt mỗi thuộc tính thành claim riêng hoặc nhóm trong object; lựa chọn cần nhất quán với provider, client và khả năng kiểm tra của hệ thống.

### Thiếu, null và rỗng có ý nghĩa khác nhau

Hợp đồng phải xác định cách diễn giải các trạng thái:

- Claim không xuất hiện: provider không cung cấp, client không có quyền, dữ liệu không áp dụng hoặc chính sách đã lược bỏ.
- Claim có giá trị `null`: chỉ dùng nếu hợp đồng cho phép và định nghĩa ý nghĩa cụ thể.
- Claim là chuỗi rỗng hoặc array rỗng: có thể mang nghĩa “đã biết nhưng không có giá trị”, khác với không được cung cấp.
- Claim có giá trị mặc định: chỉ dùng khi provider bảo đảm giá trị đó đúng về nghiệp vụ; không tự mặc định trạng thái thiếu thành `active` hoặc quyền cao.

Với claim quyết định tenant, trạng thái tài khoản hoặc quyền truy cập, thiếu dữ liệu thường phải dẫn đến từ chối thao tác cần dữ liệu đó. Không tự suy ra tenant hoặc quyền mặc định khi claim vắng mặt.

## 7. Chọn nơi phát hành claim: ID token, UserInfo hay access token

Không nên đưa mọi claim vào mọi token. Chọn kênh dựa trên bên nhận và mục đích sử dụng.

| Kênh | Khi nào phù hợp | Lưu ý |
|---|---|---|
| ID token | Claim cần cho client xác lập danh tính hoặc ngữ cảnh đăng nhập | Token dành cho client; có thể được lưu trong phiên; hạn chế dữ liệu cá nhân không cần thiết |
| UserInfo | Claim hồ sơ cần lấy theo yêu cầu và access token phù hợp | Kiểm tra `sub` khớp ID token; chỉ yêu cầu dữ liệu cần thiết |
| Access token | Claim cần cho resource server thực thi quyền hoặc định tuyến an toàn | Audience phải là API; tránh đưa dữ liệu cá nhân dư thừa; không giả định opaque token có claim đọc được |
| API hồ sơ riêng | Dữ liệu nghiệp vụ lớn, thay đổi thường xuyên hoặc cần phân trang | Dùng access token phù hợp; áp dụng authorization và kiểm soát dữ liệu tại API |

Ví dụ, `name` hoặc `preferred_username` có thể hữu ích cho giao diện client; `tenant_id` hoặc quyền API có thể cần cho resource server; danh sách khóa học dài nên lấy từ API thay vì nhồi vào ID token. ID token thường cần gọn và ổn định để client xác minh đăng nhập.

### Claims request trong OIDC

OIDC hỗ trợ tham số `claims` để client yêu cầu một số claim cụ thể trong ID token hoặc UserInfo, nếu OP hỗ trợ. Ví dụ khái niệm:

```json
{
  "userinfo": {
    "https://claims.example.org/learning/member_type": {
      "essential": true
    },
    "https://claims.example.org/learning/organization_id": null
  },
  "id_token": {
    "auth_time": { "essential": true }
  }
}
```

`essential` biểu thị claim được client đánh dấu là cần thiết cho yêu cầu theo khả năng của OP; nó không buộc OP tiết lộ dữ liệu hoặc vượt qua consent/chính sách. OP có thể không hỗ trợ claim tùy chỉnh hoặc không thể cung cấp giá trị. Client phải xử lý trường hợp claim không được trả về theo đúng hợp đồng, không coi việc gửi yêu cầu là bảo đảm dữ liệu sẽ có.

Metadata Discovery có thể công bố `claims_supported`, nhưng đây là thông tin khả năng provider công bố, không thay thế client registration, scope, consent hoặc kiểm tra quyền truy cập thực tế.

## 8. Nguồn phát hành và độ tin cậy của claim

Claim chỉ đáng tin khi client xác minh được nguồn phát hành và ngữ cảnh của nó. Với ID token, client phải xác minh chữ ký, issuer, audience, thời hạn và các điều kiện OIDC khác trước khi tin claim. Với UserInfo, client phải gọi đúng endpoint của issuer tin cậy bằng access token phù hợp và kiểm tra `sub` khớp ID token. Với access token, resource server phải xác minh token theo loại token và chính sách đã cấu hình.

Một số quy tắc quan trọng:

- Không nhận custom claim từ query parameter, form, header tùy ý hoặc dữ liệu do người dùng tự khai rồi coi như claim đã được OP xác minh.
- Không lấy issuer từ token chưa xác minh để tự chọn metadata/JWKS.
- Không coi claim trong một token dành cho client khác là dữ liệu có thể dùng tại ứng dụng hiện tại.
- Không tin `role`, `groups` hoặc `tenant_id` chỉ vì tên claim có vẻ quen thuộc; phải xác định issuer và semantics.
- Không dùng claim cũ vô thời hạn khi dữ liệu nguồn đã thay đổi; hiểu thời hạn token, cache và độ trễ đồng bộ.
- Khi cần kiểm tra quyền tức thời hoặc trạng thái có thể thay đổi nhanh, dùng cơ chế tra cứu/ủy quyền phù hợp thay vì chỉ dựa vào claim tĩnh trong token dài hạn.

### Claim không tự động là quyền

Một custom claim `member_type: "instructor"` mô tả loại thành viên theo nguồn phát hành. Nó không tự động có nghĩa người đó được sửa mọi khóa học. API vẫn cần kiểm tra người đó có thuộc đúng tenant, khóa học có nằm trong phạm vi phụ trách, trạng thái tài khoản còn hoạt động và hành động có được cho phép hay không.

Claim có thể là một đầu vào của authorization policy, nhưng quyết định cuối cùng cần xét tài nguyên, hành động, tenant, trạng thái hiện tại và các quy tắc nghiệp vụ.

## 9. Mapping claim giữa provider và ứng dụng

Trong thực tế, tên claim từ IdP có thể khác tên trường trong hệ thống ứng dụng. Cần một lớp mapping có tài liệu thay vì để từng thành phần tự đoán.

Ví dụ:

| Claim từ provider | Trường chuẩn hóa nội bộ | Quy tắc mapping |
|---|---|---|
| `sub` | `external_subject` | Giữ nguyên theo issuer; không đổi thành email |
| `email` | `email_address` | Chuẩn hóa theo chính sách; không coi là khóa định danh bất biến |
| `email_verified` | `email_is_verified` | Chỉ nhận boolean; không tự chuyển chuỗi |
| `https://claims.example.org/learning/tenant_id` | `tenant_id` | Chỉ nhận từ issuer được tenant tin cậy |
| `https://claims.example.org/learning/member_type` | `membership_type` | Ánh xạ enum đã thống nhất; giá trị lạ phải xử lý an toàn |
| `https://claims.example.org/learning/course_groups` | `course_groups` | Kiểm tra array, giới hạn phần tử và tenant context |

Mapping cần ghi rõ hành vi khi claim không có, sai kiểu hoặc có giá trị chưa biết. Không âm thầm chuyển giá trị lạ thành vai trò mặc định có quyền cao. Nếu provider thay đổi cấu trúc, client nên phát hiện bằng validation và ghi lỗi đã làm sạch.

### Danh tính ổn định

Trong OIDC, khóa định danh bên ngoài nên dựa trên cặp `(iss, sub)`. `sub` chỉ duy nhất trong phạm vi issuer và có thể là pairwise subject, nghĩa là cùng một người có thể có `sub` khác nhau giữa các client/sector. Không dùng email hoặc tên hiển thị làm khóa liên kết duy nhất. Nếu cần liên kết nhiều danh tính, phải có quy trình chứng minh quyền kiểm soát từng danh tính.

## 10. Phiên bản hóa và thay đổi hợp đồng

Custom claim có thể được nhiều ứng dụng sử dụng. Thay đổi tên, kiểu hoặc ý nghĩa claim có thể phá vỡ client đang hoạt động hoặc tạo lỗ hổng quyền. Cần quy trình versioning và tương thích.

### Thay đổi tương thích

Thường ít rủi ro hơn khi:

- Bổ sung một claim tùy chọn mới mà client cũ có thể bỏ qua.
- Bổ sung một giá trị enum mới nếu client đã được thiết kế để từ chối hoặc xử lý an toàn giá trị chưa biết.
- Bổ sung trường tùy chọn trong object khi schema/client cho phép mở rộng.
- Cải thiện mô tả hoặc tài liệu mà không thay đổi ngữ nghĩa.

### Thay đổi có nguy cơ phá vỡ

- Đổi tên claim mà không phát hành tên cũ trong giai đoạn chuyển tiếp.
- Đổi kiểu dữ liệu, ví dụ string thành array hoặc boolean thành string.
- Thay ý nghĩa của `active`, `role`, `tenant_id` hoặc một claim quyền.
- Thay nguồn dữ liệu có thẩm quyền hoặc điều kiện phát hành mà không thông báo.
- Bỏ claim bắt buộc mà client dựa vào để quyết định truy cập.
- Thay đổi quy tắc `sub` hoặc issuer khiến liên kết tài khoản không còn đúng.

### Quy trình thay đổi an toàn

1. Xác định client/API sử dụng claim và mức độ ảnh hưởng.
2. Định nghĩa tên, kiểu, semantics và phiên bản mới trong hợp đồng.
3. Nếu đổi tên hoặc cấu trúc, phát hành claim mới song song với claim cũ trong thời gian chuyển tiếp.
4. Cập nhật client để đọc claim mới, ghi nhận telemetry và kiểm thử cả hai dạng.
5. Theo dõi tỷ lệ sử dụng claim cũ và xác nhận các client đã chuyển đổi.
6. Thông báo thời điểm ngừng claim cũ, sau đó loại bỏ theo kế hoạch.
7. Lưu lịch sử thay đổi và khả năng rollback.

Không thay đổi ý nghĩa của claim hiện có tại chỗ chỉ vì tên vẫn giữ nguyên. Nếu semantics thay đổi đáng kể, hãy tạo claim mới hoặc phiên bản hợp đồng mới.

## 11. Quyền riêng tư và tối thiểu hóa dữ liệu

Claim có thể chứa dữ liệu cá nhân, dữ liệu công việc hoặc thông tin nhạy cảm. Một khi claim được đưa vào ID token/access token, nó có thể tồn tại trong log, bộ nhớ, cache, backup hoặc thiết bị người dùng cho đến khi hết hạn và bị xóa theo vòng đời dữ liệu.

Áp dụng các nguyên tắc:

- Chỉ phát hành claim thực sự cần cho chức năng và mục đích đã thông báo.
- Dùng scope và consent phù hợp; không yêu cầu `profile`, `email` hoặc quyền riêng tư rộng nếu không cần.
- Tránh đưa ngày sinh, địa chỉ, số điện thoại, mã nhân viên hoặc thông tin nhạy cảm vào ID token chỉ để tiện hiển thị.
- Với dữ liệu lớn hoặc thay đổi thường xuyên, dùng API riêng có kiểm soát thay vì nhồi vào token.
- Không ghi token/claim nhạy cảm đầy đủ vào log, analytics, crash report hoặc ticket.
- Đặt thời hạn token và chính sách lưu claim phù hợp; xóa dữ liệu khi hết mục đích lưu giữ.
- Hạn chế chia sẻ claim giữa tenant hoặc ứng dụng không có quan hệ tin cậy.
- Cung cấp cơ chế cập nhật hoặc thu hồi dữ liệu khi nguồn dữ liệu thay đổi.

Consent của người dùng không thay thế nghĩa vụ tuân thủ chính sách bảo vệ dữ liệu và quyền tối thiểu. Provider có thể từ chối phát hành claim nếu không có cơ sở hoặc chính sách cho phép.

## 12. Ví dụ hợp đồng claim cho nền tảng học tập

Giả sử một tổ chức muốn client biết người dùng thuộc tenant nào và có loại thành viên nào. Hợp đồng có thể định nghĩa:

| Claim | Kiểu | Bắt buộc | Nguồn | Kênh |
|---|---|---|---|---|
| `https://claims.example.org/learning/tenant_id` | string | Có cho API tenant | Directory tổ chức đã xác minh | Access token dành cho API tenant hoặc UserInfo theo chính sách |
| `https://claims.example.org/learning/member_type` | enum string | Có cho chức năng theo vai trò | Hệ thống quản lý thành viên | Access token dành cho API cần dùng |
| `https://claims.example.org/learning/course_groups` | array of string | Không | Hệ thống phân công khóa học | API riêng nếu danh sách dài; claim chỉ khi nhỏ và ổn định |
| `email` | string | Không | Hồ sơ danh tính | UserInfo hoặc ID token theo scope/chính sách |
| `email_verified` | boolean | Không | Quy trình xác minh email của OP | UserInfo hoặc ID token theo scope/chính sách |

Client yêu cầu scope `openid` để dùng OIDC và scope riêng được tổ chức định nghĩa để truy cập API tenant. OP chỉ phát hành claim theo client, scope, consent và chính sách. API kiểm tra chữ ký/issuer/audience của access token, sau đó kiểm tra tenant ID và quyền trên khóa học cụ thể.

Một token minh họa có thể chứa:

```json
{
  "iss": "https://id.example.org",
  "sub": "pairwise-subject-72a1",
  "aud": "https://api.example.org/learning",
  "exp": 1796375100,
  "scope": "courses.read",
  "https://claims.example.org/learning/tenant_id": "org-482",
  "https://claims.example.org/learning/member_type": "instructor"
}
```

Đây là access token JWT minh họa, không phải ID token. API mới là bên nhận audience trong ví dụ. Không dùng payload này nếu chữ ký, issuer, audience, thời hạn và chính sách token chưa được xác minh.

## 13. Luồng trao đổi claim và kiểm tra hợp đồng

```mermaid
sequenceDiagram
    participant C as OIDC Client
    participant OP as OpenID Provider
    participant API as Resource Server
    C->>OP: Authorization request: openid + scope + claims (nếu cần)
    OP->>OP: Xác thực người dùng, consent và chính sách claim
    OP-->>C: Authorization code
    C->>OP: Token request: code + PKCE verifier
    OP-->>C: ID token và access token
    C->>C: Xác minh ID token và đọc claim dành cho client
    C->>API: Request với access token dành cho API
    API->>API: Xác minh token, audience, scope và custom claim theo hợp đồng
    API->>API: Kiểm tra quyền trên tenant/tài nguyên cụ thể
    API-->>C: Kết quả hoặc từ chối truy cập
```

Luồng này tách trách nhiệm: OP xác thực và phát hành claim; client xác minh ID token và dùng claim đúng mục đích; resource server xác minh access token và quyết định quyền trên tài nguyên. Không thành phần nào được bỏ qua kiểm tra chỉ vì claim có vẻ hợp lệ.

## 14. Lỗi thường gặp khi thiết kế custom claim

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng tên claim chung, không namespace | Trùng tên hoặc khác ngữ nghĩa giữa provider | Dùng tên ổn định và namespace thuộc tổ chức |
| Dùng claim chuẩn cho ý nghĩa riêng | Client hiểu sai theo tiêu chuẩn | Tạo custom claim riêng, không tái định nghĩa claim chuẩn |
| Không định nghĩa kiểu dữ liệu | Client xử lý sai string, boolean, number hoặc array | Ghi kiểu, cardinality, giới hạn và validation trong hợp đồng |
| Đưa mọi claim vào ID token | Token lớn, lộ dữ liệu và tăng rủi ro lưu trữ | Chọn ID token, UserInfo, access token hoặc API theo audience/mục đích |
| Coi claim là quyền tuyệt đối | API có thể cho phép truy cập sai tài nguyên | Kiểm tra scope, tenant, quan hệ tài nguyên và policy tại API |
| Tin claim từ token chưa xác minh | Dữ liệu có thể bị sửa hoặc đến từ issuer khác | Xác minh chữ ký, issuer, audience, thời hạn và token type |
| Dùng email làm định danh ổn định | Liên kết nhầm khi email thay đổi hoặc được tái sử dụng | Dùng cặp `(iss, sub)` |
| Giả định claim luôn có mặt | Ứng dụng lỗi hoặc cấp quyền mặc định khi thiếu dữ liệu | Định nghĩa optional/required và hành vi khi vắng mặt |
| Đổi kiểu/ý nghĩa claim mà không versioning | Client cũ xử lý sai hoặc mở quyền ngoài dự kiến | Thay đổi tương thích, phát hành song song và deprecation |
| Đưa dữ liệu nhạy cảm không cần thiết vào token | Lộ dữ liệu qua thiết bị, log hoặc backup | Data minimization và dùng API có kiểm soát |
| Dùng claim array lớn cho dữ liệu thay đổi liên tục | Token phình to và nhanh lỗi thời | Lấy dữ liệu từ API hoặc kiểm tra quyền trực tuyến |
| Coi `claims_supported` là cam kết cấp dữ liệu | Client giả định sai khả năng provider | Kiểm tra scope, consent, client policy và response thực tế |

## 15. Danh sách kiểm tra hợp đồng custom claim

- Tên claim có namespace, ổn định và không trùng claim chuẩn không?
- Định nghĩa nghiệp vụ có đủ rõ để hai đội hiểu giống nhau không?
- Kiểu dữ liệu, cardinality, enum, giới hạn kích thước và format có được ghi rõ không?
- Nguồn dữ liệu có thẩm quyền, chủ sở hữu và quy trình cập nhật có xác định không?
- Điều kiện claim xuất hiện, vắng mặt, null hoặc rỗng có được mô tả không?
- Claim có được phát hành đúng nơi: ID token, UserInfo, access token hoặc API riêng không?
- Audience, issuer, client, tenant và mục đích sử dụng có được giới hạn không?
- Scope/consent nào cho phép nhận claim đã được thống nhất chưa?
- Client/resource server có xác minh token trước khi tin claim không?
- Claim quyền có được dùng như một đầu vào của policy thay vì thay thế kiểm tra tài nguyên không?
- UserInfo `sub` có được kiểm tra khớp ID token không?
- Danh tính có được liên kết theo `(iss, sub)` thay vì email không?
- Quy trình versioning, tương thích ngược, deprecation và rollback có được xác định không?
- Dữ liệu cá nhân có được tối thiểu hóa, bảo vệ và xóa theo mục đích lưu giữ không?
- Có test cho claim thiếu, sai kiểu, giá trị lạ, issuer sai, audience sai và dữ liệu cũ không?

## 16. Tài liệu chuẩn nên tham khảo

- **OpenID Connect Core 1.0:** standard claims, UserInfo, claims request parameter và quy tắc xử lý claim.
- **OpenID Connect Discovery 1.0:** metadata như `claims_supported`, endpoint và khả năng provider công bố.
- **JSON Web Token (JWT) – RFC 7519:** cấu trúc claim, registered/public/private claim names và cách diễn giải token.
- **OAuth 2.0 – RFC 6749:** scope và quyền truy cập trong authorization framework.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** nguyên tắc bảo vệ token và giới hạn quyền trong triển khai OAuth hiện đại.

Custom claim là một phần của hợp đồng tin cậy giữa provider và ứng dụng. Khi tên, kiểu, nguồn phát hành, audience, mục đích, độ mới và hành vi khi thiếu dữ liệu được thống nhất, các hệ thống có thể mở rộng thông tin danh tính mà vẫn giữ được khả năng tương thích, quyền riêng tư và kiểm soát truy cập.
