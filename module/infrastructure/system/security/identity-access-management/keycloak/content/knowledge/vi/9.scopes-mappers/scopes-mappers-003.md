# Liên kết client scope với client

Client scope trong Keycloak là một đơn vị cấu hình có thể dùng lại, thường chứa protocol mappers và role scope mappings. Tạo một client scope mới chưa làm mọi ứng dụng sử dụng nó. **Liên kết client scope với client xác định ứng dụng nào được áp dụng cấu hình đó và áp dụng theo kiểu mặc định hay tùy chọn.**

Ví dụ, nền tảng có scope `profile-minimal` để phát hành thông tin hiển thị tối thiểu và scope `tenant-context` để phát hành ngữ cảnh tenant theo một hợp đồng được quản trị. Ứng dụng nào cần thông tin gì phải được quyết định tại liên kết của chính ứng dụng đó.

Bài này hướng dẫn cách chọn kiểu liên kết, thực hiện qua Admin Console hoặc Admin REST API, kiểm chứng dữ liệu phát hành và quản lý thay đổi. Ví dụ chính dùng OIDC; khi tích hợp SAML cần giữ đúng protocol và cơ chế mapper tương ứng.

## 1. Ba đối tượng cần nhận diện

| Đối tượng | Ví dụ | Vai trò |
|---|---|---|
| Realm | `workforce` | Phạm vi quản lý danh tính và cấu hình |
| Client | `finance-web` | Ứng dụng tham gia giao thức |
| Client scope | `tenant-context` | Gói cấu hình được liên kết cho client |

Một client scope có thể được nhiều client sử dụng. Cùng một scope cũng có thể được gắn kiểu default cho client này và optional cho client khác.

```mermaid
flowchart LR
    S[Client scope: tenant-context] -->|default| A[Client: tenant-console]
    S -->|optional| B[Client: finance-web]
    P[Client scope: profile-minimal] -->|default| B
```

Trong sơ đồ, việc sửa mapper bên trong `tenant-context` có thể tác động cả hai client. Nhưng thay kiểu liên kết của `finance-web` không tự đổi kiểu liên kết của `tenant-console`.

### Tên và ID phục vụ mục đích khác nhau

Với OIDC, tên optional client scope được dùng trong tham số `scope` khi yêu cầu phù hợp. Admin REST API thường yêu cầu ID nội bộ của client và client scope.

```text
clientId: finance-web
client internal ID: định danh quản trị của đối tượng client

client scope name: tenant-context
client scope ID: định danh quản trị của đối tượng scope
```

Không dùng tên scope thay cho ID trong endpoint liên kết nếu endpoint yêu cầu ID. Không dùng ID nội bộ làm chuỗi scope OIDC chỉ vì đã lấy được nó từ API.

## 2. Default client scope

Default client scope được xét áp dụng theo cấu hình liên kết của client mà không cần yêu cầu riêng tên nó như optional scope. Nó phù hợp với dữ liệu hoặc quy tắc mà client luôn cần trong những luồng tương ứng.

Ví dụ:

```text
finance-web
  default client scopes:
    profile-minimal
```

Nếu `profile-minimal` có mapper cho tên hiển thị, mapper đó có thể tham gia phát hành khi đủ điều kiện. Kết quả còn phụ thuộc cấu hình mapper, loại token, dữ liệu nguồn và điều kiện sử dụng scope.

**Default không có nghĩa cấp cho người dùng một quyền mới.** Một role scope mapping bên trong default scope chỉ ảnh hưởng phạm vi role được phép trình bày theo cơ chế đó; nó không thay role assignment.

### Chọn nội dung mặc định có chủ đích

Các thông tin được áp dụng thường xuyên cần đáp ứng nhu cầu rõ ràng. Không đưa toàn bộ hồ sơ, cây group hoặc metadata nội bộ vào scope default chỉ để các đội khỏi phải hỏi xin sau này.

Nếu client chỉ cần một định danh ổn định và vài thuộc tính, scope mặc định nên phản ánh nhu cầu đó. Dữ liệu nhạy cảm hoặc chỉ cần ở một chức năng có thể cần scope tùy chọn hoặc một thiết kế truy xuất khác.

Default cũng không đồng nghĩa bỏ qua consent khi realm/client yêu cầu consent. Consent và kiểu liên kết là hai cấu hình liên quan nhưng có trách nhiệm khác nhau.

## 3. Optional client scope

Optional client scope được liên kết để client có thể yêu cầu trong luồng hỗ trợ. Với OIDC, client thường yêu cầu bằng tên scope trong tham số `scope`.

Ví dụ:

```text
finance-web
  optional client scopes:
    tenant-context
```

Request có thể yêu cầu giá trị:

```text
scope=openid tenant-context
```

Trong URL, khoảng trắng được mã hóa phù hợp. Đây chỉ là một phần của request; luồng thực tế vẫn cần những tham số như redirect URI, state và PKCE theo hồ sơ của ứng dụng.

### Cần đủ ba điều kiện

Một optional scope không được áp dụng chỉ vì tên nó xuất hiện trong URL. Cần kiểm tra:

1. Scope tồn tại trong đúng realm và đúng protocol.
2. Scope đã được liên kết optional với đúng client.
3. Request và chủ thể đáp ứng điều kiện sử dụng scope theo cấu hình.

Nếu scope có role scope mappings hoặc điều kiện liên quan, việc chủ thể được phép sử dụng cần được xét theo cơ chế thực tế. Không suy ra mọi người dùng đều nhận cùng dữ liệu chỉ vì cùng gửi một tên scope.

### Optional không tự tạo ra một ranh giới chống client đã được phép

Chuyển một scope từ default sang optional có thể giảm dữ liệu trong các request không yêu cầu nó. Tuy nhiên, client vẫn có thể yêu cầu scope đó nếu liên kết optional và các điều kiện còn cho phép.

Nếu mục tiêu là client không còn được sử dụng scope, cần gỡ quyền liên kết phù hợp hoặc thay chính sách, rồi đánh giá token/phiên đã tồn tại. Chỉ đổi kiểu liên kết không phải thu hồi hoàn toàn.

## 4. Dedicated scope không phải scope dùng lại tùy ý

Trong một số phiên bản giao diện, client có dedicated scope thể hiện cấu hình mapper và scope riêng cho chính client. Có thể thấy tên hiển thị liên quan tới Client ID.

Cần phân biệt:

| Loại cấu hình | Mục đích |
|---|---|
| Client scope dùng lại | Chia sẻ một hợp đồng mapper/role scope cho nhiều client |
| Dedicated scope/cấu hình riêng của client | Lưu cấu hình đặc thù của một client theo mô hình giao diện tương ứng |

Không coi dedicated scope là một client scope độc lập cần gắn sang mọi client khác. Không suy ra có thể yêu cầu tên dedicated scope trong tham số `scope` như một optional scope bình thường.

Khi chỉ một ứng dụng cần một claim đặc thù, cấu hình riêng có thể phù hợp. Khi nhiều ứng dụng cùng dùng một hợp đồng ổn định, scope dùng lại có thể giảm trùng lặp. Lựa chọn cần tính đến phạm vi thay đổi và chủ sở hữu dữ liệu.

## 5. Phân biệt mặc định cấp realm và liên kết tại client

Keycloak có thể có cấu hình các client scope mặc định ở cấp realm, phục vụ việc gán scope cho client mới theo kiểu default hoặc optional.

Đây không phải cùng một khái niệm với liên kết đang có trên một client cụ thể.

```text
Mặc định cấp realm:
  quy tắc/cấu hình dùng khi tạo client theo đường hỗ trợ

Liên kết tại finance-web:
  tập default và optional scopes thực tế của finance-web
```

Khi sửa danh sách mặc định cấp realm, không mặc định mọi client cũ đã được đồng bộ hồi tố theo mong muốn. Kiểm tra hành vi của phiên bản/đường tạo client và đọc lại liên kết của các client hiện hữu.

Một sai lầm phổ biến là đổi loại của scope trên danh sách quản trị realm rồi chỉ nhìn tên client scope để kết luận ứng dụng cũ đã áp dụng. Bằng chứng cần là liên kết thực tế và token/request của chính client đó.

Nếu tổ chức muốn tất cả client đáp ứng một baseline mới, cần một kế hoạch cập nhật và kiểm chứng client hiện có, không chỉ thay mặc định dành cho lần tạo mới.

## 6. Chuẩn bị hợp đồng trước khi liên kết

Với mỗi scope, nên biết rõ:

| Câu hỏi | Ví dụ câu trả lời |
|---|---|
| Scope dùng cho việc gì? | Phát hành ngữ cảnh tenant cho Billing |
| Ai sở hữu? | Đội nền tảng danh tính cùng chủ dữ liệu tenant |
| Mapper phát hành gì? | `tenant_ids` dạng danh sách |
| Nguồn dữ liệu là gì? | Nguồn membership/thuộc tính đã được quản trị |
| Phát hành ở đâu? | Access token hoặc vị trí được chọn theo nhu cầu |
| Có ảnh hưởng role không? | Có/không, liệt kê role scope mappings |
| Có ảnh hưởng audience không? | Xác định mapper liên quan |
| Client nào được dùng? | Danh sách/nhóm client đã được duyệt |
| Kiểu liên kết nào? | Default hoặc optional theo từng client |

Một tên như `tenant-context` không tự chứng minh claim đáng tin. Nếu dữ liệu nguồn có thể bị người dùng tự sửa, liên kết scope có thể phát hành dữ liệu không phù hợp cho phân quyền.

Với những thuộc tính có nhiều nguồn hoặc nhiều giá trị, cần quy tắc xử lý xung đột. Không phát hành một `tenant_id` đơn trị bằng cách chọn tùy tiện giá trị đầu tiên từ nhiều group.

Không đưa secret, private key, token của hệ thống khác hoặc dữ liệu nội bộ không cần thiết vào mapper. Client scope không phải cơ chế phân phối bí mật đến trình duyệt.

## 7. Liên kết bằng Admin Console

Tên tab và bố cục có thể khác theo phiên bản Keycloak. Trình tự sau mô tả trạng thái cần đạt.

### Bước 1: Chọn realm và client

Chọn đúng realm, mở Clients và chọn `finance-web`. Xác nhận đây là client của môi trường cần cấu hình, không phải client cùng tên ở realm khác.

### Bước 2: Xem các liên kết hiện tại

Mở khu vực Client scopes của client. Ghi nhận scope đã được gắn, kiểu default/optional và cấu hình dedicated nếu có.

Không chỉ xem những scope sắp thêm. Một default scope hiện hữu có thể đã phát hành cùng claim hoặc mở rộng role/audience ngoài dự kiến.

### Bước 3: Chọn scope phù hợp protocol

Chọn scope đúng realm và protocol. Một scope OIDC có mapper JSON không thể được coi là cùng hợp đồng với scope SAML chỉ vì tên giống nhau.

Với realm có nhiều scope gần giống nhau, kiểm tra description, mapper, role mappings và chủ sở hữu thay vì chọn theo tên có vẻ phù hợp nhất.

### Bước 4: Gắn theo kiểu mong muốn

Ví dụ:

```text
profile-minimal -> default
tenant-context  -> optional
```

Nếu thay kiểu của một liên kết cũ, kiểm tra trạng thái cuối cùng rõ ràng. Không để công cụ tự động hóa hoặc thao tác giao diện tạo một kết quả không đúng với kế hoạch vì hiểu sai việc chuyển kiểu.

### Bước 5: Đọc lại và kiểm chứng

Xác nhận danh sách gắn của client sau khi lưu. Dùng tính năng đánh giá client scopes nếu phiên bản có để xem cấu hình dự kiến, sau đó phát hành token bằng luồng ứng dụng thật.

Công cụ đánh giá hỗ trợ chẩn đoán, không thay thế kiểm chứng API với token thực tế.

## 8. Liên kết bằng Admin REST API

Các ví dụ chỉ minh họa tài nguyên quản trị. Token quản trị cần quyền phù hợp và không được ghi vào log hoặc mã nguồn.

### Tìm client và scope

Tra cứu client theo Client ID rồi lấy ID nội bộ:

```http
GET /admin/realms/{realm}/clients?clientId=finance-web
Authorization: Bearer <admin-access-token>
```

Đọc danh sách scope và xác định đúng đối tượng theo tên cùng protocol:

```http
GET /admin/realms/{realm}/client-scopes
Authorization: Bearer <admin-access-token>
```

Không lấy một phần tử chỉ vì nó xuất hiện đầu tiên. Kiểm tra field `id`, `name`, `protocol` và nội dung cấu hình cần thiết theo response/hợp đồng API thực tế.

### Gắn default scope

```http
PUT /admin/realms/{realm}/clients/{client-internal-id}/default-client-scopes/{client-scope-id}
Authorization: Bearer <admin-access-token>
```

### Gắn optional scope

```http
PUT /admin/realms/{realm}/clients/{client-internal-id}/optional-client-scopes/{client-scope-id}
Authorization: Bearer <admin-access-token>
```

Các endpoint trên dùng ID nội bộ của hai đối tượng. Trong request OIDC, ứng dụng vẫn dùng Client ID và tên scope, không dùng những ID quản trị này.

### Đọc lại liên kết

```http
GET /admin/realms/{realm}/clients/{client-internal-id}/default-client-scopes
Authorization: Bearer <admin-access-token>
```

```http
GET /admin/realms/{realm}/clients/{client-internal-id}/optional-client-scopes
Authorization: Bearer <admin-access-token>
```

Đối chiếu trạng thái sau ghi với cấu hình mong muốn. Việc request cập nhật không trả lỗi chưa đủ để chứng minh đã chọn đúng client và scope.

### Gỡ liên kết

```http
DELETE /admin/realms/{realm}/clients/{client-internal-id}/optional-client-scopes/{client-scope-id}
Authorization: Bearer <admin-access-token>
```

Tương tự, liên kết default có tài nguyên tương ứng theo kiểu đó. Gỡ liên kết ở client không đồng nghĩa xóa đối tượng client scope dùng chung trong realm.

Không xóa scope toàn cục chỉ để một ứng dụng ngừng sử dụng. Các client khác có thể vẫn phụ thuộc vào mapper và role scope mappings của nó.

## 9. Tự động hóa theo trạng thái mong muốn

Một pipeline có thể quản lý liên kết theo mô hình:

```text
đọc trạng thái default/optional hiện tại
đọc cấu hình mong muốn đã được duyệt
phân giải đúng client ID nội bộ và scope ID
xác định liên kết cần thêm, chuyển kiểu hoặc bỏ
áp dụng thay đổi theo hợp đồng API
đọc lại và so sánh
kiểm chứng token/request đại diện
```

Cần xác định pipeline quản lý toàn bộ tập liên kết hay chỉ một phần. Nếu chỉ sở hữu vài scope, không được xóa các scope khác đơn giản vì không xuất hiện trong file của pipeline đó.

Khi chuyển từ default sang optional hoặc ngược lại, kiểm tra cách API của phiên bản xử lý quan hệ và đọc lại cả hai danh sách. Không dựa vào giả định một PUT luôn tự dọn sạch kiểu liên kết trước đó.

Giữ bằng chứng về client, scope, kiểu liên kết trước–sau, người/thành phần thực hiện và yêu cầu thay đổi. Không cần lưu token đầy đủ để chứng minh thao tác quản trị đã hoàn thành.

## 10. Liên kết ảnh hưởng những gì trong token?

Một client scope có thể tác động nhiều hơn một claim hiển thị:

- Thêm hoặc thay đổi mapper thông tin hồ sơ.
- Cho phép một tập role tham gia quá trình phát hành.
- Tác động audience qua mapper tương ứng.
- Phát hành group hoặc thuộc tính nhiều giá trị.
- Thay đổi dữ liệu trên access token, ID token hoặc UserInfo theo lựa chọn mapper.
- Tác động giao diện consent theo cấu hình.

### Ví dụ optional scope được yêu cầu

Giả sử `tenant-context` được liên kết optional, request hợp lệ yêu cầu nó và mapper lấy dữ liệu từ nguồn tin cậy. Access token có thể có payload rút gọn:

```json
{
  "sub": "user-lan",
  "azp": "finance-web",
  "aud": "billing-api",
  "scope": "openid tenant-context",
  "tenant_ids": ["tenant-a"]
}
```

Đây là ví dụ hợp đồng, không phải kết quả mặc định khi tạo scope cùng tên. Claim, audience và việc tên scope xuất hiện trong `scope` đều phải có cấu hình phù hợp.

### Claim `scope` không phải danh sách đầy đủ của mọi cấu hình áp dụng

Một client scope có thể được cấu hình không đưa tên vào token scope string, trong khi mapper của nó vẫn được áp dụng. Vì vậy:

```text
không thấy tên trong claim scope
  không tự chứng minh mapper của client scope không chạy
```

Ngược lại, thấy một chuỗi scope không đủ để kết luận một role nghiệp vụ đã được cấp. Role assignment, role scope mappings, Full Scope Allowed và mapper role cần được kiểm tra riêng.

### Role scope mapping không gán quyền

Nếu scope cho phép `billing-api:invoice.approve` nhưng Lan không có role đó từ nguồn cấp quyền, liên kết scope không tự biến Lan thành người duyệt trong đường phát hành role chuẩn.

Nếu Full Scope Allowed đang bật hoặc scope khác mở rộng tập role, kết quả có thể rộng hơn dự kiến từ scope vừa thêm. Cần xem cấu hình hiệu lực của toàn client, không đánh giá một scope độc lập.

## 11. Tránh xung đột và lan truyền cấu hình dùng chung

### Hai mapper cùng ghi một claim

Giả sử một mapper riêng của client và một mapper trong shared scope cùng ghi `tenant_ids`. Không dựa vào thứ tự mà hy vọng mapper mong muốn sẽ luôn ghi đè mapper còn lại.

Cần xác định một chủ sở hữu cho claim hoặc tách namespace/hợp đồng. Hành vi tổng hợp và ưu tiên phải được kiểm tra theo loại mapper và phiên bản, không theo thứ tự hiển thị trên giao diện.

### Sửa shared scope tác động nhiều client

Trước khi sửa mapper hoặc role mappings của một client scope dùng lại, tìm các client đang liên kết và kiểu liên kết. Optional scope vẫn có consumer thực sự nếu ứng dụng đang yêu cầu nó.

Một thay đổi từ chuỗi sang mảng, thêm dữ liệu nhạy cảm hoặc thêm audience có thể làm hỏng hợp đồng hoặc mở rộng nơi token được chấp nhận.

Nếu hai nhóm ứng dụng cần hợp đồng khác nhau, có thể cần scope khác hoặc cấu hình riêng thay vì sửa shared scope để phục vụ một ngoại lệ.

### Xóa scope là thay đổi toàn realm

Gỡ một liên kết chỉ tác động ứng dụng đó theo những luồng sau thay đổi. Xóa đối tượng scope có thể làm nhiều ứng dụng mất dữ liệu hoặc quyền được phát hành.

Không dùng xóa–tạo lại cùng tên như một thao tác cập nhật thông thường. ID có thể thay đổi và các liên kết hoặc công cụ quản trị có thể không còn trỏ tới đối tượng cũ.

## 12. Token, consent và phiên sau thay đổi

Token đã phát hành không tự đổi payload khi liên kết scope thay đổi. Ứng dụng có thể tiếp tục giữ access token, ID token hoặc phiên riêng mang dữ liệu cũ trong thời hạn của chúng.

Khi kiểm chứng, cần phân biệt:

```text
token cũ trước thay đổi
refresh của một luồng đã được cấp trước đó
một authorization request mới yêu cầu tập scope mới
```

Không dùng refresh như một cách tùy ý xin thêm optional scope ngoài phạm vi đã được cấp. Luồng cần quyền/dữ liệu mới phải dùng cơ chế phù hợp và được kiểm chứng theo thiết kế ứng dụng.

Nếu consent được yêu cầu, việc thay nội dung scope có thể ảnh hưởng những gì người dùng đang đồng ý hoặc cần được hỏi lại theo cơ chế hỗ trợ. Một dòng mô tả consent không tự là kiểm soát quyền; role và API policy vẫn độc lập.

Khi cần thu hồi khẩn cấp quyền hoặc dữ liệu đã phát hành, việc unlink scope chỉ là một phần. Phải đánh giá token đang lưu hành, phiên Keycloak, phiên ứng dụng và cache theo yêu cầu thu hồi thực tế.

## 13. Chẩn đoán scope không tạo ra kết quả mong muốn

### Scope đã tạo nhưng token không có claim

Kiểm tra:

1. Scope được tạo trong đúng realm chưa?
2. Scope đúng protocol và được gắn cho đúng client chưa?
3. Kiểu liên kết là default hay optional?
4. Nếu optional, ứng dụng có yêu cầu tên scope chính xác không?
5. Chủ thể có đủ điều kiện sử dụng scope không?
6. Mapper có lấy được dữ liệu nguồn không?
7. Mapper có bật vào loại token/response đang xem không?
8. Có đang đọc token mới của đúng client không?

Không thêm cùng mapper vào nhiều chỗ như cách sửa nhanh. Có thể tạo claim trùng hoặc phát hành dữ liệu cho những ứng dụng không cần.

### Thấy scope string nhưng thiếu role

Kiểm tra role hiệu lực, role scope mappings, composite, Full Scope Allowed và mapper role. Scope name không thay thế role assignment.

### Claim có trong ID token nhưng API không thấy

Xem ứng dụng đang gửi token nào và mapper được bật ở đâu. API thường cần access token đúng audience; không đổi sang gửi ID token chỉ vì ID token đang chứa claim mong muốn.

### Một client hoạt động, client khác không

Cùng tồn tại trong một realm không có nghĩa có cùng liên kết. So sánh default/optional, request scope, mapper riêng, audience, role scope và dữ liệu của chủ thể.

### Bỏ liên kết nhưng ứng dụng vẫn thấy claim

Có thể đang dùng token cũ, phiên/cache ứng dụng cũ hoặc một mapper khác vẫn phát hành cùng claim. Cần truy nguồn thay vì tiếp tục xóa thêm cấu hình không liên quan.

## 14. Liên kết trong nền tảng nhiều ứng dụng và tenant

Một shared scope cần được quản lý như hợp đồng dùng chung. Nên có chủ sở hữu và danh sách consumer để đánh giá thay đổi.

Với tenant:

- Không để tenant tự liên kết một scope chứa dữ liệu toàn realm nếu họ không được phép nhận dữ liệu đó.
- Quyền quản trị liên kết và sửa mapper cần được giới hạn phù hợp.
- Một claim `tenant_ids` phải dựa trên nguồn dữ liệu đáng tin cậy.
- API phải xác minh tenant của tài nguyên với phạm vi được cấp, không chỉ tin tenant do trình duyệt lựa chọn.

Liên kết `tenant-context` không tự tạo cách ly tenant. Tên scope và vị trí client trong danh mục cũng không thay thế policy dữ liệu tại API.

Với SAML, cần kiểm tra client scope và mapper cùng protocol, hình thức attribute và điều kiện assertion. Không gửi tham số `scope=...` theo OIDC rồi kỳ vọng một ứng dụng SAML xử lý tương tự.

## 15. Ma trận kiểm chứng liên kết

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Scope default đủ điều kiện, không yêu cầu riêng tên | Cấu hình được áp dụng theo hợp đồng |
| Scope optional đã gắn nhưng không yêu cầu | Không tự áp dụng như một default scope |
| Optional scope được yêu cầu hợp lệ | Mapper/role scope tương ứng được xét áp dụng |
| Gửi tên scope chưa liên kết | Không tự tạo quyền sử dụng scope |
| Chủ thể không có role cần thiết | Scope không tự cấp role còn thiếu |
| Mapper chỉ bật cho ID token | Không mặc định xuất hiện trong access token |
| Tên scope bị ẩn khỏi scope string | Không suy ra mapper không được áp dụng |
| Hai mapper cùng ghi một claim | Không có kết quả ngoài hợp đồng hoặc phụ thuộc thứ tự mơ hồ |
| Đổi mặc định cấp realm | Kiểm tra riêng liên kết của client cũ và mới |
| Chuyển default thành optional | Client vẫn có thể yêu cầu nếu còn được phép; không coi là thu hồi hoàn toàn |
| Unlink một client | Scope dùng chung vẫn phục vụ client khác đúng dự kiến |
| Thay shared scope | Các consumer được đánh giá về schema, dữ liệu và audience |
| Token cũ sau thay đổi | Hiệu lực được xử lý theo vòng đời token/phiên |
| API nhận claim tenant | Vẫn kiểm tra chữ ký, issuer, audience và phạm vi tài nguyên |

Liên kết client scope là một quyết định về hợp đồng dữ liệu và quyền được trình bày cho từng ứng dụng. Khi default, optional, cấu hình riêng và mặc định cấp realm được phân biệt rõ, đội vận hành có thể thay đổi tập ứng dụng nhận dữ liệu mà không làm mất kiểm soát toàn bộ realm.