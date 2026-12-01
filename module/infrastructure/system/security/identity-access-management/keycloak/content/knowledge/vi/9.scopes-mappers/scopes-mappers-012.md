# Ngăn người dùng tự sửa thuộc tính dùng để cấp quyền

Một claim có chữ ký Keycloak chỉ đáng tin cho mục đích phân quyền khi dữ liệu nguồn và đường ghi dữ liệu được kiểm soát đúng. Nếu người dùng tự sửa được thuộc tính `tenant_id`, `approval_level` hoặc `is_admin`, còn mapper phát thuộc tính ấy vào token để API tin dùng, người dùng có thể tự nâng quyền mà không cần giả mạo chữ ký.

Vấn đề nằm ở ranh giới giữa **dữ liệu người dùng tự khai báo** và **dữ liệu do hệ thống có thẩm quyền cấp**. Protocol mapper chuyển dữ liệu sang token; nó không tự xác minh rằng người dùng có quyền sở hữu giá trị đó.

Bài học thuộc chương **Scopes và mappers**, tập trung vào bảo vệ nguồn thuộc tính, quyền ghi tại Keycloak và các API trung gian. Nội dung áp dụng cho hệ thống danh tính tập trung, OIDC/SAML và nhiều nền tảng ứng dụng, không phụ thuộc ngôn ngữ hay framework bảo mật.

## 1. Một đường nâng quyền không cần sửa token

Giả sử hệ thống có:

```text
User attribute: tenant_id
Mapper: tenant_id → app_context.tenant_id trong access token
API: dùng app_context.tenant_id để chọn dữ liệu tổ chức
```

Người dùng An thuộc tổ chức A. Nếu Account Console hoặc API hồ sơ cho An sửa `tenant_id` thành B, lần cấp token tiếp theo có thể phát ra claim B theo đúng mapper đã cấu hình.

```mermaid
flowchart LR
    U[Người dùng sửa thuộc tính] --> P[Hồ sơ lưu tenant_id của tổ chức khác]
    P --> M[Mapper đọc giá trị]
    M --> T[Keycloak ký token]
    T --> A[API tin claim để chọn dữ liệu]
    A --> E[Truy cập ngoài quyền nếu thiếu kiểm tra nguồn và membership]
```

Token có thể hoàn toàn hợp lệ về chữ ký, issuer và thời hạn. API vẫn sai nếu tin một giá trị mà chủ thể có thể tự cấp cho mình.

Do đó, xác minh token và bảo vệ nguồn claim là hai yêu cầu bổ sung cho nhau.

## 2. Phân loại thuộc tính theo mức tin cậy

Không phải mọi trường hồ sơ đều cần khóa như nhau.

| Nhóm dữ liệu | Ví dụ | Chính sách ghi tham khảo |
|---|---|---|
| Tùy chọn trải nghiệm | Ngôn ngữ, tên hiển thị | Người dùng có thể sửa trong giới hạn phù hợp |
| Thông tin cần xác minh | Email dùng cho khôi phục, trạng thái xác minh | Theo quy trình xác minh và nguồn có thẩm quyền |
| Liên kết tổ chức | Mã nhân viên, mã tổ chức, tư cách thành viên | Hệ thống nhân sự, quản trị tổ chức hoặc bộ cấp phát đáng tin |
| Dữ liệu ảnh hưởng quyền | Cấp phê duyệt, phạm vi tác nghiệp, cờ quản trị | Quy trình cấp quyền có kiểm soát |
| Dữ liệu chỉ là yêu cầu | Tổ chức muốn gia nhập, quyền muốn xin | Có thể do người dùng gửi, nhưng không coi là quyền đã được cấp |

Tên trường không quyết định mức bảo vệ. Một trường tên `department` tưởng như chỉ để hiển thị có thể trở thành trường nhạy cảm nếu API dùng nó để cho xem dữ liệu lương.

Cần kiểm kê **cách dữ liệu được sử dụng**, không chỉ phân loại theo tên.

## 3. Xác định nguồn có thẩm quyền

Mỗi thuộc tính ảnh hưởng quyền nên có một nguồn ghi được xác định rõ:

```text
employee_id → hệ thống nhân sự
organization_id → hệ thống quản trị tổ chức
approval_level → quy trình phê duyệt quyền
preferred_language → người dùng
```

Với mỗi trường, cần trả lời:

1. Ai được tạo giá trị đầu tiên?
2. Ai được thay đổi và theo quy trình nào?
3. Keycloak là nơi sở hữu dữ liệu hay bản sao từ hệ thống khác?
4. Đồng bộ xảy ra khi nào?
5. Nếu có xung đột, nguồn nào thắng?
6. Claim nào và ứng dụng nào sử dụng giá trị này?
7. Hành vi khi giá trị thiếu hoặc sai là gì?

Không để đồng thời người dùng tự sửa, quản trị viên sửa và IdP ghi đè cùng một thuộc tính cấp quyền mà không có quy tắc rõ ràng.

## 4. Bảo vệ bằng User Profile permissions

### 4.1. Quyền xem khác quyền sửa

Trong cấu hình User Profile, thuộc tính có thể có quyền xem và chỉnh sửa theo ngữ cảnh. Một trường có thể cho người dùng xem để đối chiếu nhưng chỉ cho ngữ cảnh quản trị sửa.

Ví dụ minh họa một phần cấu hình thuộc tính:

```json
{
  "name": "department_code",
  "displayName": "Mã phòng ban",
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin"]
  },
  "validations": {
    "pattern": {
      "pattern": "^[A-Z][A-Z0-9_]{1,31}$"
    }
  },
  "multivalued": false
}
```

Đoạn trên minh họa một định nghĩa thuộc tính, không phải toàn bộ cấu hình User Profile để ghi đè lên realm. Tên field và cấu trúc phải được đối chiếu với phiên bản đang dùng.

Với ý nghĩa này, người dùng có thể nhìn thấy mã phòng ban nhưng không được tự sửa qua các luồng người dùng tuân theo chính sách hồ sơ.

### 4.2. admin và user là ngữ cảnh, không phải tên role tùy ý

Trong phần permission của User Profile, các giá trị như `admin` và `user` biểu diễn ngữ cảnh quản lý thuộc tính theo cơ chế của Keycloak. Chúng không có nghĩa cứ tạo một role tên `admin` là người dùng có quyền ghi trường đó.

Quyền của người gọi Admin API hoặc quản trị viên vẫn phải được kiểm soát riêng. Nếu một API trung gian dùng management token có quyền rộng để ghi dữ liệu thay người dùng, việc field chỉ cho ngữ cảnh quản trị sửa không tự bảo vệ API trung gian đó khỏi chuyển tiếp dữ liệu trái quyền.

### 4.3. Validator không thay thế quyền ghi

Regex trên giúp giới hạn định dạng, nhưng cả `CONTENT` và `FINANCE` đều có thể hợp lệ về cú pháp. Người thuộc phòng nội dung vẫn không được tự chuyển sang phòng tài chính chỉ vì chuỗi đúng định dạng.

Cần đồng thời:

```text
Đúng quyền ghi
+ đúng nguồn có thẩm quyền
+ dữ liệu đúng định dạng
+ giá trị phù hợp quan hệ nghiệp vụ
```

### 4.4. Không bảo vệ bằng cách giấu trường

Các cách sau không đủ:

- Ẩn input bằng CSS.
- Không render trường trong frontend.
- Đặt input thành disabled nhưng máy chủ vẫn chấp nhận giá trị.
- Chặn nút lưu trong JavaScript.

Người dùng có thể gửi HTTP request trực tiếp. Máy chủ phải từ chối hoặc không chấp nhận cập nhật trái quyền theo hợp đồng, và trạng thái sau yêu cầu phải giữ nguyên.

## 5. Kiểm soát thuộc tính chưa được quản lý

Realm có thể có chính sách xử lý các thuộc tính chưa được khai báo trong User Profile, tùy phiên bản và cấu hình. Không nên mặc định mọi tên thuộc tính tùy ý đều được nhận từ người dùng.

Nếu cho phép thuộc tính chưa được quản lý, cần đánh giá:

- Người dùng có thể tạo một tên trùng với nguồn mà mapper đọc không?
- API trung gian có nhận mọi key trong `attributes` không?
- Một thay đổi mapper tương lai có vô tình bắt đầu tin trường từng do người dùng tự tạo không?
- Có alias, khác biệt chữ hoa/thường hoặc nhiều đường ánh xạ cùng ý nghĩa không?

Ưu tiên quản lý rõ các thuộc tính được phép thay vì chỉ cấm một vài tên nhạy cảm. Chính sách cho thuộc tính chưa khai báo phải phù hợp nhu cầu, không mở rộng toàn bộ để giải quyết một lỗi nhập liệu nhỏ.

Không trông chờ việc mapper chưa tồn tại hôm nay sẽ bảo vệ một thuộc tính người dùng có thể tự ghi mãi về sau. Trước khi dùng một trường cũ để phân quyền, phải kiểm tra lịch sử và nguồn dữ liệu của nó.

## 6. Kiểm kê mọi đường có thể ghi dữ liệu

Một trường chỉ đọc trong Account Console vẫn có thể bị sửa qua một API khác nếu API đó dùng quyền mạnh hơn.

| Đường ghi | Điểm cần kiểm tra |
|---|---|
| Account Console | User Profile permissions được thực thi ở máy chủ |
| Form tự đăng ký | Thuộc tính cấp quyền không được tự nhận như dữ liệu đã phê duyệt |
| Required action cập nhật hồ sơ | Không mở thêm quyền ghi cho trường nhạy cảm ngoài chính sách |
| API hồ sơ của ứng dụng | Allowlist field và kiểm tra đúng chủ thể |
| Admin API qua backend | Không chuyển tiếp payload tùy ý bằng management token |
| Đồng bộ LDAP/nguồn liên bang | Đúng nguồn, khả năng ghi và quy tắc đồng bộ |
| Broker login từ IdP | Claim đầu vào có nguồn tin cậy và mapping đúng mục đích |
| Import hoặc tác vụ cấp phát | Schema, quyền thao tác và dữ liệu nguồn được kiểm tra |
| Extension tùy chỉnh | Không bỏ qua chính sách hoặc trực tiếp ghi dữ liệu ngoài ranh giới đã thiết kế |

Mục tiêu là không có một đường ít được chú ý biến dữ liệu tự khai báo thành dữ liệu quản trị.

## 7. Ngăn mass assignment trong API trung gian

### 7.1. Mẫu nguy hiểm

Giả sử ứng dụng có endpoint cập nhật hồ sơ. Backend nhận một object từ trình duyệt rồi chuyển toàn bộ sang Admin API bằng management token.

Payload người dùng gửi:

```json
{
  "display_name": "An",
  "preferred_language": "vi",
  "tenant_id": "company-b",
  "approval_level": "senior"
}
```

Nếu backend tự động ánh xạ mọi field vào hồ sơ, nó đã dùng quyền quản trị của mình để thực hiện thay đổi mà người dùng không được phép làm trực tiếp.

Đây là lỗi kiểm soát dữ liệu đầu vào, không được giải quyết chỉ bằng việc ẩn trường trong Account Console.

### 7.2. Dùng allowlist theo tác vụ

Ví dụ logic cho một API tự phục vụ:

```text
allowedFields = {display_name, preferred_language}

principal = authenticatedPrincipal()
userId = resolveAccountFromTrustedIdentity(principal)

reject fields outside allowedFields
validate each allowed field
update only the approved fields for userId
record outcome without sensitive values
```

Mã đích được xác định từ phiên/danh tính đã xác thực, không lấy nguyên từ một field `user_id` mà người dùng tự gửi.

Nếu endpoint cho quản trị viên sửa thuộc tính nhạy cảm, đó nên là tác vụ quản trị riêng với quyền, kiểm tra đối tượng và audit tương ứng. Không dùng một endpoint chung rồi hy vọng frontend chỉ gửi dữ liệu phù hợp.

### 7.3. Không dựa vào blacklist ngắn

Chỉ xóa `is_admin` khỏi payload có thể bỏ sót `tenant_id`, `approvalLevel` hoặc một key mới được thêm vào mapper sau này. Allowlist mô tả rõ dữ liệu mà tác vụ thực sự được quyền sửa và an toàn hơn trước sự mở rộng schema ngoài ý muốn.

Cần xử lý cả cấu trúc lồng, đa trị và các alias mà ứng dụng hỗ trợ. Một kiểm tra ở field ngoài cùng không bảo vệ được mọi dữ liệu bên trong object `attributes`.

## 8. Mapping từ IdP và nguồn liên bang cũng là đường cấp dữ liệu

### 8.1. Chữ ký của IdP không tự xác nhận mọi giá trị là do quản trị viên cấp

Một IdP đáng tin có thể ký một claim lấy từ hồ sơ mà người dùng của IdP được tự sửa. Nếu Keycloak ánh xạ claim đó vào `tenant_id` rồi API coi là quan hệ tổ chức đã được cấp, ranh giới tin cậy vẫn sai.

Cần hiểu nguồn gốc từng claim ở IdP, không chỉ xác minh issuer của token đầu vào.

### 8.2. Đồng bộ có thể khôi phục giá trị cũ hoặc sai

Nếu sửa `department_code` cục bộ nhưng nguồn LDAP vẫn có giá trị khác, lần đồng bộ có thể cập nhật lại theo cấu hình. Nếu nguồn ngoài là nơi có thẩm quyền, thay đổi cần được thực hiện tại đó.

Ngược lại, nếu nguồn ngoài không được phép quyết định một thuộc tính cấp quyền, mapper từ nguồn đó không được ghi đè giá trị quản trị đáng tin cậy.

### 8.3. Kiểm tra cả lần đăng nhập đầu và các lần sau

Một mapping có thể chỉ chạy lúc tạo tài khoản hoặc tiếp tục cập nhật ở những lần đăng nhập/đồng bộ sau, tùy chế độ. Phải kiểm thử cả hai giai đoạn để tránh việc tài khoản ban đầu đúng nhưng về sau bị ghi đè từ nguồn kém tin cậy hơn.

## 9. Không thay role bằng một cờ hồ sơ tùy ý

Nếu quyền thực chất là một vai trò, dùng role/group và quy trình cấp quyền phù hợp thường dễ kiểm toán hơn một thuộc tính tự đặt.

Ví dụ cần thận trọng:

```text
User attribute is_admin = true
Mapper phát app_context.is_admin
API cho phép mọi thao tác nếu claim truthy
```

Rủi ro gồm quyền sửa nguồn, ép kiểu chuỗi và cách xử lý giá trị thiếu. Chuỗi `"false"` vẫn có thể bị một ứng dụng xử lý như giá trị đúng nếu dùng phép kiểm tra không chặt.

Không phải mọi chính sách đều phải chuyển thành role. Thuộc tính có thể là đầu vào hợp lệ cho phân quyền theo ngữ cảnh, nhưng cần nguồn có thẩm quyền, schema rõ và điểm thực thi chính sách có kiểm tra kiểu/giá trị.

Role cũng cần được bảo vệ: người dùng không được tự tham gia group cấp quyền hoặc dùng API quản trị mở rộng để gán role cho mình. Khóa thuộc tính chỉ xử lý một phần bề mặt nâng quyền.

## 10. Cho phép chọn tenant khác với cho phép tự cấp membership

Một người có thể hợp lệ thuộc nhiều tổ chức và cần chọn tổ chức đang làm việc. Không nên giải quyết bằng cách cấm mọi thao tác chọn tenant, cũng không cho phép viết tự do quan hệ tổ chức.

Mô hình phù hợp:

```text
1. Người dùng gửi tenant muốn sử dụng.
2. Máy chủ kiểm tra membership từ nguồn có thẩm quyền.
3. Chỉ khi được phép, hệ thống thiết lập ngữ cảnh tenant theo thiết kế.
4. API tiếp tục đối chiếu tài nguyên với tenant và quyền của chủ thể.
```

Giá trị người dùng chọn là một **yêu cầu chuyển ngữ cảnh**. Nó không tự tạo ra tư cách thành viên mới.

Nếu token mang active tenant, phải bảo đảm giá trị được tạo sau bước kiểm tra và ràng buộc đúng phiên/client. Không phát lại nguyên một tham số từ trình duyệt như claim đã được phê duyệt.

## 11. Rà soát mapper và mọi đích phát claim

Khi một thuộc tính ảnh hưởng quyền, kiểm tra:

- Mapper nào đọc thuộc tính đó?
- Mapper nằm ở client hay client scope dùng chung?
- Claim phát vào access token, ID token, UserInfo hay SAML assertion?
- Có mapper khác đọc alias hoặc bản sao của cùng thông tin không?
- Có hardcoded/custom mapper tạo quyền theo đường khác không?
- Những client và API nào đang tin claim này?

Một sửa đổi quyền ghi có thể không xử lý được dữ liệu đã sao chép vào ứng dụng hoặc session note trước đó. Cần hiểu toàn bộ đường dữ liệu.

Không mặc định giới hạn role scope mapping sẽ ngăn mọi mapper thuộc tính phát một claim có tên giống role. Role mapper và user attribute mapper có nguồn và quy tắc riêng.

## 12. Token cũ và dữ liệu đã bị sửa

Khóa quyền ghi chỉ ngăn thay đổi tiếp theo theo đường đã bảo vệ. Nó không tự sửa dữ liệu sai đang lưu và không viết lại JWT đã phát.

Ví dụ:

```text
09:00  Người dùng ghi tenant_id trái quyền
09:01  Token chứa tenant_id đó được phát
09:05  Quản trị viên khóa quyền sửa thuộc tính
09:06  Token cũ vẫn giữ claim đã phát
```

Khi xử lý một lỗi đã được khai thác hoặc có khả năng làm dữ liệu sai, cần:

1. Chặn đường ghi không hợp lệ.
2. Xác định các tài khoản và giá trị cần đối soát.
3. Khôi phục dữ liệu từ nguồn có thẩm quyền, không đoán chỉ từ giá trị hiện tại.
4. Xử lý phiên, refresh token, access token cũ và cache theo yêu cầu thu hồi.
5. Kiểm tra tác động lên dữ liệu nghiệp vụ và các bản sao hồ sơ.

API chỉ xác minh JWT cục bộ có thể tiếp tục tin claim cũ tới khi token hết hạn hoặc biện pháp thu hồi bổ sung có hiệu lực. Kế hoạch khắc phục phải bao phủ giai đoạn này.

## 13. Kiểm thử bằng yêu cầu trực tiếp

Không chỉ mở Account Console để thấy trường không có nút sửa. Cần dùng tài khoản thử nghiệm và gửi yêu cầu qua từng đường tự phục vụ mà hệ thống hỗ trợ.

Với mỗi đường, kiểm tra:

```text
Người không có quyền cố đổi trường nhạy cảm
→ máy chủ không chấp nhận thay đổi
→ đọc lại nguồn xác nhận giá trị giữ nguyên
→ token mới không mang giá trị trái quyền
```

Chỉ thấy response báo lỗi chưa đủ nếu dữ liệu vẫn bị ghi trước khi lỗi xảy ra. Ngược lại, một hệ thống có thể bỏ qua field không được phép thay vì trả lỗi; tiêu chí cốt lõi là thay đổi trái quyền không xảy ra và hành vi khớp hợp đồng.

### Ma trận kiểm tra tham khảo

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Người dùng sửa ngôn ngữ hợp lệ | Cho phép theo chính sách |
| Người dùng sửa department_code | Không thay đổi nếu chỉ nguồn quản trị được ghi |
| Người dùng gửi thêm tenant_id vào API hồ sơ | Không được chuyển tiếp thành cập nhật quản trị |
| Payload lồng trong attributes chứa field nhạy cảm | Vẫn bị kiểm soát đúng |
| Form đăng ký có field quyền ngoài schema | Không tự tạo giá trị cấp quyền |
| Required action cập nhật hồ sơ | Không mở quyền ghi ngoài User Profile policy |
| Broker trả claim từ trường upstream tự sửa | Không được coi là nguồn thẩm quyền ngoài chính sách |
| Đồng bộ LDAP chạy lại | Giá trị theo đúng nguồn và chế độ đã định |
| Người dùng chọn tenant không có membership | Bị từ chối chuyển ngữ cảnh |
| Admin đúng thẩm quyền cập nhật giá trị hợp lệ | Thành công và có bằng chứng quản trị |
| Admin nhập giá trị sai định dạng | Validator hoặc lớp nghiệp vụ xử lý theo hợp đồng |
| Token phát sau khi sửa nguồn hợp lệ | Có claim đúng kiểu và giá trị |
| Token cũ chứa claim trước khắc phục | Hành vi truy cập khớp kế hoạch thu hồi |
| API nhận token có role nhưng sai tenant tài nguyên | Không cho vượt ranh giới dữ liệu |

## 14. Quan sát và kiểm toán thay đổi

Nên ghi nhận metadata đủ để truy vết cập nhật nhạy cảm:

- Chủ thể hoặc hệ thống thực hiện.
- Người dùng đích và phạm vi realm/tenant.
- Tên thuộc tính bị tác động.
- Nguồn yêu cầu và mã phê duyệt nếu có.
- Kết quả, thời điểm và mã tương quan.

Cần cấu hình sự kiện và log theo khả năng phiên bản. Không mặc định mọi thay đổi qua mọi provider đều có cùng lịch sử sẵn dùng.

Không ghi password, token, bí mật credential hoặc toàn bộ hồ sơ vào log để thuận tiện điều tra. Với giá trị thuộc tính nhạy cảm, quyết định cách ghi nhận theo mục đích và quyền truy cập log.

Một lỗi lặp lại từ người dùng thường có thể là thao tác không hợp lệ hoặc ứng dụng gửi nhầm payload. Điều tra theo bằng chứng trước khi kết luận ý định, nhưng vẫn phải chặn thay đổi trái quyền.

## 15. Quy trình triển khai thay đổi bảo vệ thuộc tính

Khi một trường đang được tự sửa nhưng sắp được dùng để phân quyền, không chỉ thêm mapper rồi khóa giao diện.

Quy trình tham khảo:

1. Xác định ý nghĩa quyền mới và nguồn có thẩm quyền.
2. Kiểm kê mọi đường ghi và mọi nơi đọc thuộc tính.
3. Đối soát dữ liệu hiện có để loại bỏ giá trị tự khai không đủ tin cậy.
4. Cấu hình User Profile permissions, validators và chính sách thuộc tính chưa quản lý.
5. Sửa API trung gian bằng allowlist và kiểm tra đối tượng.
6. Kiểm tra mapping từ IdP/federation và các tác vụ import.
7. Cấu hình mapper cùng hợp đồng claim rõ ràng.
8. Kiểm thử quyền ghi, token mới và quyền tài nguyên.
9. Xử lý token/cache cũ nếu việc chuyển đổi thay đổi mức tin cậy hoặc quyền.
10. Theo dõi sau triển khai và có chủ sở hữu dữ liệu lâu dài.

Nếu nhiều client dùng chung scope, đánh giá phạm vi ảnh hưởng trước khi phát một claim mới mang ý nghĩa cấp quyền.

## 16. Bài thực hành

Trong realm thử nghiệm, tạo:

```text
preferred_language: người dùng có thể sửa
department_code: người dùng có thể xem, chỉ ngữ cảnh quản trị được sửa
tenant_id: lấy từ nguồn quản trị hoặc membership đáng tin cậy
```

Thêm mapper để quan sát claim trong token, rồi thực hiện:

1. Đổi ngôn ngữ qua luồng tự phục vụ và xác nhận thành công.
2. Thử sửa department_code qua giao diện và yêu cầu trực tiếp.
3. Đọc lại hồ sơ và phát token mới để xác nhận không có thay đổi trái quyền.
4. Thử gửi tenant_id qua một API hồ sơ minh họa có allowlist.
5. Dùng tác vụ quản trị được phép cập nhật department_code hợp lệ.
6. Kiểm tra token mới có giá trị đúng và token cũ giữ ảnh chụp trước đó.
7. Thử truy cập tài nguyên tenant khác dù token có claim tổ chức.

Kết quả cần đạt là chứng minh người dùng chỉ sửa được dữ liệu họ được quyền kiểm soát, còn thuộc tính cấp quyền đi từ nguồn có thẩm quyền qua mapper tới điểm thực thi đã được kiểm tra. Bảo vệ chữ ký token chỉ có ý nghĩa đầy đủ khi bảo vệ cả dữ liệu mà máy chủ ký.