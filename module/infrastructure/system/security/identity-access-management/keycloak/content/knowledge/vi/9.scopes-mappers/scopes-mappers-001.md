# Client scope khác với role và scope tài nguyên

Trong Keycloak, từ `scope` xuất hiện ở nhiều nơi nhưng không phải lúc nào cũng mang cùng ý nghĩa. **Client scope** là đơn vị cấu hình phục vụ việc phát dữ liệu và giới hạn phạm vi cho client. **Role** thể hiện một vai trò được cấp cho danh tính. **Scope tài nguyên** mô tả một khả năng hoặc hành động trong mô hình phân quyền trên resource.

Nhầm ba khái niệm này dễ dẫn đến lỗi như tạo client scope tên `admin` rồi tưởng người dùng đã có quyền quản trị, yêu cầu `scope=edit` rồi tưởng API bắt buộc cho sửa mọi tài nguyên, hoặc gán role nhưng không kiểm tra role có thực sự được phát và được ứng dụng sử dụng hay không.

Bài học mở đầu chương **Scopes và mappers**, xây dựng mô hình khái niệm để cấu hình và kiểm tra token trong Keycloak. Nội dung áp dụng cho nền tảng danh tính tập trung và nhiều loại ứng dụng, không phụ thuộc ngôn ngữ hay framework bảo mật.

## 1. Bốn thuật ngữ cần phân biệt

Ngoài ba khái niệm chính, cần tách riêng tham số OAuth `scope` vì đây là nơi người tích hợp thường gặp từ này đầu tiên.

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| Client scope trong Keycloak | Một nhóm cấu hình nào được áp dụng cho client/yêu cầu? | `profile`, `learning-context` |
| Role | Danh tính được cấp vai trò hoặc khả năng nào? | `course-api:course.edit` |
| Scope tài nguyên | Hành động hoặc khả năng nào đang xét trên resource? | `view`, `edit`, `publish` |
| OAuth/OIDC scope trong giao thức | Client đang yêu cầu phạm vi nào theo hợp đồng giao thức? | `scope=openid profile learning-context` |

Các khái niệm có thể được kết nối bằng cấu hình và chính sách, nhưng không tự động tương đương chỉ vì dùng cùng một chuỗi tên.

Ví dụ, ba đối tượng sau có thể cùng tồn tại:

```text
Client scope: editor-context
Client role: course.edit
Resource scope: edit
```

Quan hệ giữa chúng phải được thiết kế rõ. Không có quy tắc chung rằng client scope `editor-context` tự gán role `course.edit`, hoặc role `course.edit` tự cho phép scope `edit` trên mọi khóa học.

## 2. Client scope là nhóm cấu hình

Client scope cho phép tái sử dụng các cấu hình liên quan đến dữ liệu được phát cho client. Những thành phần quan trọng thường gồm:

- **Protocol mapper:** cách lấy dữ liệu và biểu diễn thành claim hoặc attribute.
- **Role scope mapping:** những role được phép tham gia vào phạm vi phát hành theo cơ chế tương ứng.
- **Các thiết lập về hiển thị, consent hoặc cách scope xuất hiện trong token**, tùy giao thức và phiên bản.

Một client scope có thể được gắn với nhiều client. Khi thay đổi scope dùng chung, token của nhiều ứng dụng có thể thay đổi theo.

### 2.1. Ví dụ scope cung cấp dữ liệu hồ sơ

Client scope `learning-context` có mapper đưa ngôn ngữ ưu tiên của người dùng vào claim:

```text
Nguồn: thuộc tính preferred_language
Claim đích: preferred_language
Kiểu dữ liệu: chuỗi
Token nhận claim: theo cấu hình mapper
```

Khi scope được áp dụng và có dữ liệu phù hợp, token có thể chứa:

```json
{
  "preferred_language": "vi"
}
```

Điều đó không cấp quyền xem hoặc sửa khóa học. Nó chỉ bổ sung thông tin theo hợp đồng token.

### 2.2. Có client scope không đồng nghĩa mọi claim luôn được phát

Một mapper có thể chỉ phát vào access token, ID token hoặc UserInfo theo thiết lập được hỗ trợ. Thuộc tính nguồn cũng có thể không có giá trị.

Vì vậy:

```text
Scope đã áp dụng
≠ mọi claim đều tồn tại
≠ mọi loại token đều có cùng claim
≠ dữ liệu trong claim đã được xác minh theo mọi nghĩa nghiệp vụ
```

Phải kiểm tra nguồn dữ liệu, loại dữ liệu, điều kiện áp dụng và nơi mapper phát dữ liệu.

## 3. Default client scope và optional client scope

### 3.1. Default client scope

Default client scope được áp dụng mặc định cho client theo cấu hình, với các điều kiện sử dụng liên quan. Client không cần yêu cầu nó như một optional scope ở từng lần đăng nhập.

Ví dụ, một client có thể được gắn scope cung cấp thông tin hồ sơ cơ bản và scope chứa mapper role.

Cần phân biệt scope được gắn mặc định cho một client cụ thể với cấu hình mặc định ở cấp realm dùng khi đăng ký client. Không suy ra một thay đổi chính sách mặc định luôn cập nhật mọi client đã tồn tại theo cách mong muốn; phải đọc lại trạng thái thực tế.

### 3.2. Optional client scope

Optional client scope được áp dụng khi được yêu cầu phù hợp và đáp ứng điều kiện của hệ thống.

Ví dụ:

```text
scope=openid profile learning-context
```

Client đang yêu cầu chế độ OIDC và các phạm vi được đặt tên theo hợp đồng của hệ thống. Nếu `learning-context` là optional scope đã gắn với client, cấu hình của nó có thể tham gia vào lần phát token này.

Tự thêm tên scope vào URL không tạo quyền sử dụng một scope chưa được cấp cho client. Nếu scope có điều kiện role, cần kiểm tra người dùng có đủ điều kiện để scope được áp dụng hay không.

### 3.3. Tên client scope không nhất thiết nằm trong claim scope

Cấu hình có thể quyết định client scope có được đưa vào claim `scope` hay không. Scope vẫn có thể tham gia cung cấp mapper dù tên của nó không hiện trong chuỗi `scope` như người kiểm tra dự đoán.

Ngược lại, thấy một tên trong claim `scope` không cho biết đầy đủ mọi mapper, role mapping hoặc chính sách tài nguyên đã áp dụng. Claim này cần được đọc theo hợp đồng thực tế của hệ thống.

## 4. Role là quan hệ cấp quyền cho danh tính

Role trả lời câu hỏi danh tính có vai trò hoặc khả năng gì trong mô hình phân quyền.

Keycloak có thể quản lý:

- Realm role, như `employee`.
- Client role, như `course-api:course.edit`.
- Composite role chứa các role thành phần.

Người dùng nhận role trực tiếp hoặc qua group và các quan hệ kế thừa. Service account cũng có tập role phục vụ danh tính máy theo cấu hình.

### 4.1. Role không phải yêu cầu dữ liệu hồ sơ

Gán role `course.edit` không nhất thiết làm token có email, số điện thoại hoặc thông tin tổ chức. Các dữ liệu đó do mapper, scope và nguồn hồ sơ quyết định.

### 4.2. Client scope không tự gán role

Nếu An không có `course.edit`, việc `editor-web` được phép nhận role đó không tự làm An trở thành biên tập viên.

Có thể suy luận theo hai lớp:

```text
Quyền gốc:
An có những role nào?

Phạm vi phát hành:
Trong ngữ cảnh client này, role nào đủ điều kiện được đưa vào token?
```

Cấu hình role scope mapping chủ yếu tham gia lớp thứ hai. Thao tác gán role cho người dùng/group mới trực tiếp tạo ra quan hệ cấp role trong mô hình thông thường.

### 4.3. Role trong token cần được ứng dụng sử dụng đúng

Một cấu trúc OIDC thường gặp khi mapper được cấu hình tương ứng:

```json
{
  "resource_access": {
    "course-api": {
      "roles": ["course.read", "course.edit"]
    }
  }
}
```

API phải xác minh token rồi đọc đúng namespace và kiểm tra các điều kiện tài nguyên. Chỉ có role trong payload không tự thực thi bảo vệ endpoint.

Các mapper hardcoded hoặc tùy biến có thể tạo claim theo quy tắc khác. Vì vậy, phải rà soát toàn bộ đường tạo claim, không mặc định mọi chuỗi nằm trong một mảng tên `roles` đều được sinh từ cùng quan hệ gán role.

## 5. Role scope mapping là cầu nối có giới hạn

Tên `role scope mapping` dễ khiến người đọc nghĩ đây là một loại role mới. Thực tế nó là cấu hình liên quan đến phạm vi role mà client hoặc client scope được phép sử dụng trong quá trình phát token.

Mô hình khái niệm cho đường role tiêu chuẩn:

```text
U = role hiệu lực của người dùng, có xét composite
A = role nằm trong phạm vi client và client scope áp dụng

Role đủ điều kiện để mapper phát ≈ U ∩ A
```

Token thực tế còn phụ thuộc mapper, loại token và cấu hình khác. Với `Full Scope Allowed`, cách giới hạn theo allowlist role cũng khác với khi tắt tính năng này.

Ví dụ:

```text
An có: course.read, course.edit, course.publish
reader-web được nhận: course.read

Token cho reader-web có thể chỉ mang course.read
```

An vẫn có role xuất bản trong mô hình danh tính, nhưng ứng dụng đọc không cần mang quyền đó theo.

### 5.1. Role mapping của client scope còn ảnh hưởng điều kiện áp dụng

Khi client scope có role scope mapping, cần kiểm tra quan hệ giữa role hiệu lực của người dùng và role của scope để xác định scope có được phép áp dụng không.

Do đó, có hai vấn đề riêng:

1. Client scope này có áp dụng cho yêu cầu của người dùng hiện tại không?
2. Nếu có, nó đóng góp mapper và phạm vi role nào?

Thêm role mapping vào một scope dùng chung có thể thay đổi cả điều kiện sử dụng scope, không chỉ nội dung token.

### 5.2. Full Scope Allowed không cấp role mới

Bật `Full Scope Allowed` có thể làm client nhận phạm vi role rộng hơn của người dùng theo mapper và cấu hình tương ứng. Nó không tạo ra role mà người dùng chưa được cấp.

Không dùng công tắc này như giải pháp mặc định cho mọi lỗi thiếu claim hoặc `403`. Cần xác định vấn đề nằm ở role gốc, phạm vi, mapper hay kiểm tra của ứng dụng.

## 6. Scope tài nguyên mô tả khả năng trên resource

Trong mô hình phân quyền tài nguyên, một resource là đối tượng được bảo vệ và scope mô tả khả năng liên quan tới đối tượng đó.

Ví dụ:

```text
Resource: khóa học course-417
Scopes: view, edit, publish
```

Ở Keycloak Authorization Services, resource server có thể định nghĩa resource, scope, policy và permission theo cấu hình. Scope tài nguyên không phải chỉ là một nhãn tùy ý trong yêu cầu đăng nhập.

### 6.1. Scope không tự cho biết ai được phép

Tạo scope `edit` mới chỉ định nghĩa khả năng cần được xét. Cần có chính sách và permission liên kết để quyết định ai được làm gì trong ngữ cảnh cụ thể.

Ví dụ quyết định:

```text
Cho phép edit course-417 nếu:
- danh tính có role course.edit;
- thuộc tổ chức có quyền với khóa học;
- khóa học đang ở trạng thái cho sửa;
- các điều kiện bổ sung của chính sách được đáp ứng.
```

Role là một đầu vào có thể dùng trong chính sách. Resource scope là hành động đang xin phép. Quyết định cho phép là kết quả của việc đánh giá chúng cùng ngữ cảnh.

### 6.2. Quyền trên một resource không tự mở rộng ra mọi resource

Permission cho scope `edit` của `course-417` không đồng nghĩa được sửa `course-999`. Ứng dụng phải kiểm tra đúng định danh tài nguyên, không chỉ tìm một chuỗi `edit` ở bất kỳ đâu trong token.

Tương tự, có role `course.edit` có thể chỉ là điều kiện cần. Giới hạn tenant, chủ sở hữu và trạng thái vẫn phải được thực thi tại nơi đưa ra quyết định.

### 6.3. Ví dụ permission trong token

Trong một luồng Authorization Services được cấu hình phù hợp, token có thể có phần permission như:

```json
{
  "authorization": {
    "permissions": [
      {
        "rsid": "resource-id-for-course-417",
        "rsname": "course-417",
        "scopes": ["view", "edit"]
      }
    ]
  }
}
```

Đây là phần claim minh họa, không phải token hoàn chỉnh. Không phải mọi access token Keycloak đều có cấu trúc này; nó phụ thuộc luồng và cấu hình phân quyền đã triển khai.

API cần xác minh token và đối chiếu đúng resource/scope theo hợp đồng. Không bỏ kiểm tra audience hoặc định danh tài nguyên chỉ vì thấy mảng `permissions`.

## 7. OAuth scope là yêu cầu giao thức với ý nghĩa do hợp đồng quyết định

Trong một authorization request OIDC:

```text
scope=openid profile email
```

`openid` đưa yêu cầu vào ngữ cảnh OIDC. Các scope như `profile` hoặc `email` liên quan đến các nhóm thông tin theo hợp đồng OIDC và mapper đang cấu hình. Chúng không phải role nghiệp vụ như `course.edit`.

Một hệ thống OAuth cũng có thể thiết kế scope API mang tên `courses.read`. Tuy nhiên, tên scope đó phải được gắn với một chính sách và cách thực thi rõ ràng. Không có phép biến đổi chung:

```text
Yêu cầu courses.read
→ tự có role courses.read
→ tự được đọc mọi khóa học
```

### 7.1. Cùng tên không có nghĩa cùng đối tượng

Giả sử hệ thống có đồng thời:

```text
Client scope: edit
Client role: edit
Resource scope: edit
```

Ba đối tượng có thể có định danh, chủ sở hữu và hành vi khác nhau. Một thay đổi vào client scope không tự sửa định nghĩa resource scope hoặc role mapping của người dùng.

Nên dùng tên có ngữ nghĩa rõ và tài liệu chỉ ra loại đối tượng:

```text
Client scope: course-api-context
Client role: course-api:course.edit
Resource scope: edit
```

Không nhất thiết phải đặt tên khác nhau trong mọi hệ thống, nhưng khi trùng tên phải giải thích rõ quan hệ thực sự.

### 7.2. Yêu cầu scope không tự chứng minh quyền

Client có thể gửi một tên scope trong request. Keycloak và tài nguyên phải quyết định yêu cầu đó có hợp lệ, có áp dụng được và có được cấp quyền không.

Nếu một API dựa vào claim `scope` để phân quyền, tổ chức cần bảo đảm quá trình cấp scope đã kiểm tra đúng điều kiện và client không thể nhận scope nhạy cảm chỉ vì nó được gắn mặc định cho mọi người.

## 8. Ví dụ tổng hợp: biên soạn khóa học

### 8.1. Các đối tượng

```text
Client đăng nhập: editor-web
Resource server: course-api

Người dùng An:
  role course-api:course.edit

Client scope:
  profile
  learning-context
  course-api-access

Resource:
  course-417
  scopes: view, edit
```

`learning-context` có mapper thông tin ngôn ngữ hoặc tổ chức theo chính sách hồ sơ. `course-api-access` có thể đóng góp phạm vi role và mapper/audience cần thiết theo thiết kế. Role `course.edit` được gán cho An qua group biên tập viên.

### 8.2. Khi An đăng nhập

1. `editor-web` khởi tạo yêu cầu OIDC.
2. Keycloak xác thực An.
3. Keycloak xác định client scope áp dụng cho yêu cầu.
4. Mapper phát các claim được cho phép vào đúng loại token.
5. Role được lựa chọn theo quyền hiệu lực và phạm vi cấu hình.
6. Ứng dụng nhận token, xác minh và thiết lập trạng thái phù hợp.

Đến đây chưa thể kết luận An được sửa mọi khóa học.

### 8.3. Khi An yêu cầu sửa course-417

API hoặc cơ chế phân quyền được triển khai cần xác định:

```text
Chủ thể: An
Hành động/scope tài nguyên: edit
Resource: course-417
Tenant: tổ chức sở hữu khóa học
Bằng chứng: access token hợp lệ và dữ liệu chính sách liên quan
```

Nếu dùng Authorization Services, policy và permission được đánh giá theo luồng đã thiết kế. Nếu ứng dụng tự thực thi chính sách, ứng dụng phải kiểm tra các điều kiện tương ứng. Hai mô hình không nên bị trộn lẫn một cách ngầm định.

```mermaid
flowchart LR
    R[Role được cấp cho An] --> T[Token cho editor-web]
    C[Client scope áp dụng] --> M[Mapper và phạm vi phát]
    M --> T
    T --> V[Xác minh tại tài nguyên]
    V --> P[Đánh giá quyền]
    S[Resource course-417 và scope edit] --> P
    X[Tenant và điều kiện nghiệp vụ] --> P
    P --> D[Cho phép hoặc từ chối]
```

### 8.4. Khi Bình không có role chỉnh sửa

Bình có thể vẫn nhận `profile` và `learning-context` nếu được phép. Điều đó không tự biến Bình thành biên tập viên.

Nếu token của Bình có claim ngôn ngữ và thông tin tổ chức, API vẫn phải từ chối thao tác sửa khi thiếu quyền. Client scope cung cấp dữ liệu không phải giấy phép thực hiện mọi hành động có thể suy ra từ dữ liệu đó.

## 9. Consent không thay thế cấp quyền nghiệp vụ

Một client scope có thể tham gia cách hiển thị chấp thuận với người dùng theo cấu hình. Người dùng đồng ý chia sẻ email cho client không có nghĩa người đó tự cấp cho mình quyền quản trị ứng dụng.

Cần phân biệt:

- **Chấp thuận chia sẻ dữ liệu:** người dùng đồng ý cho client tiếp cận dữ liệu theo luồng.
- **Quyền của chủ thể:** tổ chức hoặc hệ thống đã cấp vai trò nào.
- **Quyền trên tài nguyên:** chính sách cho phép thao tác cụ thể nào.

Thu hồi consent cũng không tự xóa dữ liệu mà ứng dụng đã nhận trước đó. Tác động tới các lần cấp token và phiên cần được kiểm tra theo thao tác và cấu hình thực tế.

Nhãn hiển thị của scope phải mô tả trung thực tác động. Không dùng một nhãn chung như `Thông tin cơ bản` cho scope đang phát thêm dữ liệu nhạy cảm mà người dùng khó nhận biết.

## 10. Giới hạn dữ liệu và kiểm soát nguồn claim

Client scope là nơi thuận tiện để tái sử dụng mapper, nhưng cũng có thể khiến dữ liệu bị phát rộng hơn cần thiết.

Trước khi thêm mapper vào scope dùng chung, hỏi:

1. Client nào thực sự cần dữ liệu này?
2. Dữ liệu cần ở access token, ID token hay UserInfo?
3. Nguồn thuộc tính có đáng tin cho mục đích sử dụng không?
4. Người dùng có tự sửa thuộc tính đó không?
5. Có làm token lớn hoặc lộ cấu trúc tổ chức ngoài ý muốn không?
6. Thay đổi có ảnh hưởng các client đang dùng chung scope không?

Một claim `tenant_id` từ thuộc tính người dùng có thể chỉnh sửa không nên được tin như quyết định cấp quyền tenant. Tương tự, mapper đưa toàn bộ group path vào token không tự tạo ra chính sách cách ly tenant.

Với claim ảnh hưởng phân quyền, phải kiểm soát nguồn có thẩm quyền và quyền chỉnh sửa ở máy chủ. Ẩn trường khỏi giao diện hồ sơ không đủ để chứng minh người dùng không thể ghi giá trị.

## 11. Kiểm tra cấu hình theo từng lớp

### 11.1. Lớp danh tính

Xác định đúng realm, user-id và role hiệu lực. Kiểm tra mapping trực tiếp, group, composite và nguồn đồng bộ.

### 11.2. Lớp client

Xác định đúng client yêu cầu token. Kiểm tra default/optional scope, điều kiện áp dụng, role scope mapping và `Full Scope Allowed`.

### 11.3. Lớp mapper

Kiểm tra nguồn dữ liệu, kiểu claim, tên claim và loại token nhận dữ liệu. Phân biệt mapper role với mapper thuộc tính người dùng.

### 11.4. Lớp token

Phát token mới với đúng tập scope. Xác minh token trước khi tin payload. Kiểm tra issuer, audience, thời hạn và claim theo hợp đồng.

Token cũ không tự thay đổi khi thêm scope, sửa mapper hoặc thu hồi role. Đừng dùng một token đã phát trước thay đổi để kết luận cấu hình mới chưa có tác dụng.

### 11.5. Lớp tài nguyên

Xác nhận API hoặc Service Provider kiểm tra đúng role, scope hoặc permission và các điều kiện tài nguyên. Nếu dùng dịch vụ phân quyền, đối chiếu đầu vào đánh giá với yêu cầu thật.

Một kết quả introspection cho biết token active không thay thế quyết định người đó được sửa tài nguyên cụ thể.

## 12. Các lỗi nhầm khái niệm thường gặp

| Hiện tượng hoặc cách làm | Nhầm lẫn | Cách xử lý đúng hướng |
|---|---|---|
| Tạo client scope `admin` rồi mong có quyền quản trị | Nhầm nhóm cấu hình với role | Xác định role, quan hệ gán và chính sách thực thi |
| Gửi `scope=edit` rồi cho sửa mọi tài nguyên | Nhầm yêu cầu scope với kết quả cấp quyền | Kiểm tra quy trình cấp scope và quyền trên resource |
| Người có role nhưng token không có | Bỏ qua role scope mapping và mapper | Kiểm tra client scope áp dụng, phạm vi và loại token |
| Claim hồ sơ xuất hiện nên coi là đáng tin để cấp quyền | Nhầm có dữ liệu với dữ liệu có thẩm quyền | Kiểm tra nguồn và quyền sửa thuộc tính |
| Có scope `edit` trên resource A rồi dùng cho B | Bỏ qua định danh tài nguyên | Đối chiếu đúng resource và scope |
| Bật Full Scope Allowed để sửa mọi lỗi | Nhầm mở phạm vi với sửa nguồn quyền | Chẩn đoán từng lớp và giữ token tối thiểu |
| Không thấy tên scope trong claim scope nên kết luận mapper không chạy | Bỏ qua cấu hình biểu diễn scope | Kiểm tra claim đích và cấu hình scope tương ứng |
| Thêm mapper vào scope dùng chung cho một client | Bỏ qua các client khác bị ảnh hưởng | Kiểm kê nơi sử dụng hoặc tách cấu hình phù hợp |
| Consent được chấp nhận nên bỏ kiểm tra role | Nhầm chấp thuận dữ liệu với quyền nghiệp vụ | Giữ hai quyết định riêng và kiểm tra tại tài nguyên |

## 13. OIDC và SAML không dùng cùng biểu diễn giao thức

Client scope là khái niệm cấu hình trong Keycloak với mapper và giao thức liên quan. Khi tích hợp OIDC, tham số `scope` và claim trong token có vai trò cụ thể. Khi tích hợp SAML, dữ liệu thường được biểu diễn bằng attribute trong assertion theo mapper SAML.

Không yêu cầu một SAML Service Provider đọc `resource_access` như JSON OIDC nếu hợp đồng thực tế dùng attribute khác. Cũng không coi tham số OAuth `scope` là một tham số phổ quát của mọi lần đăng nhập SAML.

Mô hình phân biệt vẫn hữu ích cho cả hai: danh tính có quyền gì, cấu hình nào phát dữ liệu và tài nguyên đưa ra quyết định thế nào. Phần giao thức phải được triển khai theo từng chuẩn và cấu hình tương ứng.

## 14. Bài thực hành có đối chiếu

Trong một realm thử nghiệm:

1. Tạo client `editor-web` và client biểu diễn API `course-api` theo kiến trúc phòng thực hành.
2. Tạo client role `course.edit`, gán cho An và không gán cho Bình.
3. Tạo optional client scope `learning-context` với một mapper thuộc tính không nhạy cảm.
4. Phát token khi không yêu cầu scope và khi có yêu cầu scope.
5. So sánh claim hồ sơ; xác nhận thay đổi này không tự gán role cho Bình.
6. Giới hạn role scope của client và quan sát role có thể bị loại khỏi token dù vẫn hiệu lực với An.
7. Kiểm tra mapper và phát token mới để thấy khác biệt với token cũ.
8. Nếu môi trường dùng Authorization Services, thêm một resource với scope `edit` và policy phù hợp, rồi kiểm tra trên hai resource có điều kiện khác nhau.

Ma trận kết quả cần quan sát:

| Danh tính/ngữ cảnh | Dữ liệu từ client scope | Role hiệu lực | Quyền edit resource |
|---|---|---|---|
| An, scope được áp dụng | Theo mapper và dữ liệu nguồn | Có nếu đã được cấp | Còn phụ thuộc policy và resource |
| Bình, scope được áp dụng | Có thể vẫn có | Không tự phát sinh | Không được suy ra từ claim hồ sơ |
| An, scope không áp dụng | Mapper của scope đó không đóng góp như khi áp dụng | Role gốc không vì thế bị xóa | Tùy token và chính sách thực tế |
| An, resource ngoài tenant | Claim có thể vẫn đầy đủ | Có thể vẫn có role edit | Phải từ chối nếu không có quan hệ được cấp |

Kết quả cần đạt là giải thích được vì sao một thay đổi ở client scope làm token đổi nhưng không tự cấp role, hoặc vì sao một role hợp lệ vẫn chưa đủ cho scope thao tác trên tài nguyên cụ thể. Khi ba lớp cấu hình, vai trò và quyết định tài nguyên được tách rõ, thiết kế phân quyền và chẩn đoán tích hợp sẽ có cơ sở kiểm chứng.