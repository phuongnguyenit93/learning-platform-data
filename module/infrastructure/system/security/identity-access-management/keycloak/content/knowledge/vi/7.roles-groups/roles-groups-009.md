# Full Scope Allowed và giới hạn phạm vi claims quyền

Một người dùng có thể có quyền ở nhiều ứng dụng, nhưng token cấp cho một ứng dụng thường chỉ cần mang một phần trong số đó. Full Scope Allowed trong Keycloak liên quan đến việc giới hạn những role có hiệu lực được phép đưa vào token theo ngữ cảnh client.

Điểm cần nhớ ngay từ đầu: tắt Full Scope Allowed không thu hồi role của người dùng; bật nó không tự cấp cho người dùng những role mà họ chưa có. Đây là một cơ chế kiểm soát phạm vi biểu diễn quyền, phối hợp với role scope mappings, client scopes và protocol mappers.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt quyền được gán cho chủ thể với quyền được phép xuất hiện trong token của một client.
- Giải thích tác động của Full Scope Allowed khi bật hoặc tắt.
- Thiết kế role scope mappings tối thiểu cho từng ứng dụng và API.
- Phân biệt OAuth scope, Keycloak client scope, role scope mapping và claim quyền.
- Kiểm tra token của người dùng và service account, bao gồm trường hợp composite role.
- Nhận diện giới hạn của cơ chế này đối với audience, mapper tùy biến, group claim và thu hồi token cũ.

Bài học tập trung vào OIDC và access token dạng JWT thường dùng với Keycloak. Những tích hợp khác, bao gồm SAML hoặc các chế độ token đặc thù, cần có kế hoạch kiểm tra riêng theo mapper và cơ chế phát hành thực tế.

## 2. Vấn đề: token mang quá nhiều quyền không liên quan

Giả sử người dùng Linh có quyền tại ba API trong realm `company`:

```text
Linh
  -> realm role: employee
  -> orders-api: order-reader
  -> billing-api: invoice-approver
  -> reporting-api: report-exporter
```

Linh đăng nhập vào ứng dụng `warehouse-web`, ứng dụng này chỉ cần gọi `orders-api` để xem đơn hàng. Nếu token của `warehouse-web` chứa cả quyền phê duyệt hóa đơn và xuất báo cáo, một số hệ quả xuất hiện:

- Ứng dụng nhận thêm thông tin về quyền của Linh ở các hệ thống khác.
- Token lớn hơn và khó kiểm tra hơn.
- Một cấu hình audience hoặc chính sách API sai có thể kết hợp với token nhiều quyền để mở rộng phạm vi tấn công.
- Nhóm vận hành khó xác định ứng dụng thực sự cần những quyền nào.

Mục tiêu không phải làm Linh mất quyền ở các ứng dụng khác. Mục tiêu là token cấp trong ngữ cảnh `warehouse-web` chỉ biểu diễn những quyền phù hợp với nhiệm vụ của nó.

## 3. Bốn lớp cần tách biệt

```text
1. Gán quyền
   Người dùng hoặc service account có role gì?
       |
       v
2. Giới hạn phạm vi role của ngữ cảnh client
   Role nào được phép đưa vào token?
       |
       v
3. Protocol mapper và loại đầu ra
   Role được ghi vào claim nào, trong loại token nào?
       |
       v
4. Thực thi tại API
   Token có hợp lệ và đủ quyền cho tài nguyên này không?
```

| Lớp | Cấu hình hoặc dữ liệu điển hình | Không thể thay thế |
|---|---|---|
| Gán quyền | Role trực tiếp, group, composite, service account roles | Không tự quyết định audience hoặc bảo vệ endpoint |
| Giới hạn role | Full Scope Allowed, role scope mappings, client scopes có hiệu lực | Không tự tạo role cho chủ thể |
| Biểu diễn claim | Protocol mapper, cờ đưa vào loại token hoặc đầu ra tương ứng | Không tự chứng minh dữ liệu hồ sơ là quyền hợp lệ |
| Thực thi | Xác minh token, audience, role và điều kiện tài nguyên | Không nên tin token chỉ vì đọc được JSON |

Một cấu hình đúng phải phối hợp cả bốn lớp. Sửa lỗi ở sai lớp có thể làm triệu chứng tạm biến mất nhưng để lại quyền rộng hoặc lỗ hổng ở đường khác.

## 4. Full Scope Allowed khi bật

Khi Full Scope Allowed được bật cho client, tập role có hiệu lực của chủ thể không bị giới hạn bằng danh sách role scope mappings theo cách hạn chế thông thường của client đó. Điều này tạo điều kiện để các role của người dùng được đưa vào token khi những mapper tương ứng áp dụng.

Không nên diễn đạt thành “mọi role của realm đều được cấp vào token”. Chỉ role mà chủ thể thực sự có hiệu lực mới là nguồn quyền, và dữ liệu đầu ra vẫn phụ thuộc mapper cùng loại token đang phát hành.

Ví dụ:

```text
Người dùng có:
  orders-api: order-reader
  billing-api: invoice-approver

Người dùng không có:
  billing-api: invoice-admin
```

Bật Full Scope Allowed không biến người dùng thành `invoice-admin`. Nhưng nếu mapper client role phù hợp đang áp dụng, token có thể mang cả `order-reader` lẫn `invoice-approver`, dù ứng dụng chỉ cần API đơn hàng.

### Không dựa vào giá trị mặc định

Một realm hoặc client có thể được tạo từ giao diện, mẫu, import hoặc công cụ provisioning khác nhau. Hãy kiểm tra giá trị Full Scope Allowed thực tế của client thay vì suy rằng nó luôn bật hoặc luôn tắt ở mọi phiên bản, mẫu cấu hình.

Client được sao chép từ một cấu hình dùng cho thử nghiệm cũng có thể giữ phạm vi quyền rộng ngoài ý muốn.

## 5. Full Scope Allowed khi tắt

Khi tắt Full Scope Allowed, Keycloak sử dụng các role scope mappings có hiệu lực để hạn chế role được phép thể hiện trong ngữ cảnh cấp token.

Phạm vi có thể đến từ cấu hình riêng của client và các client scope đang áp dụng, bao gồm default client scopes cùng optional client scopes được yêu cầu và được chấp nhận theo cấu hình.

Mô hình khái niệm đơn giản:

```text
Role có hiệu lực của chủ thể
  giao với
Role được cho phép trong phạm vi của client và client scopes
  -> các role đủ điều kiện để mapper đưa vào token
```

Trong mô hình này, các quan hệ composite cần được mở rộng thích hợp. Đây là công cụ suy luận, không phải mô tả đầy đủ thuật toán nội bộ hoặc mọi mapper mở rộng; kết quả token của triển khai vẫn là đối tượng phải kiểm tra.

### Ví dụ giới hạn theo client

Người dùng có:

```text
employee
orders-api: order-reader
billing-api: invoice-approver
reporting-api: report-exporter
```

Role scope của `warehouse-web` cho phép:

```text
employee
orders-api: order-reader
```

Với Full Scope Allowed tắt và các mapper tương ứng, token mong muốn chỉ mang `employee` và `orders-api:order-reader`. Hai quyền còn lại vẫn có thể tồn tại trên người dùng, nhưng không thuộc phạm vi token này.

### Hai điều kiện phải cùng có

| Chủ thể có role? | Phạm vi cho phép role? | Kết quả khái niệm trước lớp mapper |
|---|---|---|
| Có | Có | Role đủ điều kiện được biểu diễn |
| Có | Không | Role bị loại khỏi phạm vi token này |
| Không | Có | Không tự nhận role chỉ vì scope cho phép |
| Không | Không | Không có role để biểu diễn |

Một role “đủ điều kiện” vẫn có thể không xuất hiện nếu mapper không áp dụng hoặc không đưa vào loại đầu ra đang kiểm tra.

## 6. Role scope mapping không phải phép gán role

Giả sử quản trị viên thêm `billing-api:invoice-approver` vào role scope của `warehouse-web`.

Điều đó cho phép role này được xem xét để đưa vào token của ngữ cảnh tương ứng. Nó không gán quyền phê duyệt hóa đơn cho mọi người dùng đăng nhập qua `warehouse-web`.

Nếu Linh có role đó, token của Linh có thể mang nó. Nếu Nam không có role đó, chỉ riêng role scope mapping không tạo ra quyền cho Nam.

Tương tự, xóa role scope mapping khỏi `warehouse-web` không xóa role khỏi Linh. Linh vẫn có thể nhận token chứa role đó qua một client khác được cấu hình phù hợp.

Vì vậy:

- Muốn thu hồi quyền nghiệp vụ: xử lý role mapping, group, composite hoặc nguồn cấp quyền tương ứng.
- Muốn giảm quyền biểu diễn trong token của một ứng dụng: xử lý role scope và mapper của ngữ cảnh client đó.

Hai công việc có thể cần thực hiện cùng nhau nhưng không thay thế nhau.

## 7. OAuth scope, client scope và role scope khác nhau thế nào?

Các tên gọi đều có chữ “scope” nên dễ gây nhầm.

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| OAuth/OIDC scope trong yêu cầu | `scope=openid profile orders-read` | Chuỗi scope client yêu cầu theo giao thức và cấu hình máy chủ |
| Keycloak client scope | Client scope `orders-read` | Một cấu hình có thể tập hợp mapper và role scope mappings |
| Role scope mapping | Cho phép `orders-api:order-reader` | Giới hạn role có hiệu lực nào được phép thể hiện trong token |
| Claim `scope` | `"scope": "openid profile orders-read"` | Biểu diễn scope trong token theo cấu hình |
| Claim role | `resource_access.orders-api.roles` | Danh sách role được mapper đưa vào |

Một client scope có thể chứa protocol mapper, role scope mappings hoặc các cấu hình liên quan. Nó không đơn thuần là một role có tên khác.

### Default client scope

Default client scope được áp dụng theo liên kết mặc định của client, không cần ứng dụng luôn gửi tên scope đó trong yêu cầu.

Việc tên client scope có xuất hiện trong claim `scope` còn phụ thuộc cấu hình liên quan. Vì vậy, thiếu một từ trong chuỗi `scope` không đủ để kết luận mapper hoặc role scope đó chưa được áp dụng.

### Optional client scope

Optional client scope được cấu hình để có thể áp dụng khi được yêu cầu phù hợp. Ví dụ, `orders-read` có thể cho phép biểu diễn `orders-api:order-reader` và thêm mapper cần thiết.

Một ứng dụng gửi `scope=orders-read` vẫn không tự tạo quyền `order-reader` cho người không có role đó. Tập scope được chấp nhận và cách áp dụng còn phụ thuộc liên kết với client cùng chính sách liên quan.

Không tạo client scope `super-admin` rồi cho rằng chỉ một vài người biết tên nên người khác không thể yêu cầu. Tên scope không phải bí mật, và một quyền nhạy cảm phải được bảo vệ bằng phép gán và chính sách đúng.

## 8. Ví dụ cấu hình cho một ứng dụng kho

Giả sử:

```text
Realm: company
Client yêu cầu token: warehouse-web
API đích: orders-api
Client scope tùy chọn: orders-read
```

Mục tiêu:

- Người có `order-reader` có thể nhận token để đọc đơn hàng.
- Token không mang quyền hóa đơn hoặc báo cáo không liên quan.
- Người không có `order-reader` không được tự cấp quyền bằng cách yêu cầu scope.

### Bước 1: tạo role ở API sở hữu quyền

Tạo client role `order-reader` dưới `orders-api`. Gán role cho người dùng hoặc group đã được phê duyệt.

Không gán role đó mặc định cho toàn bộ realm chỉ để làm cho kiểm tra token thành công.

### Bước 2: xác định phạm vi của `warehouse-web`

Tắt Full Scope Allowed của `warehouse-web`. Cấu hình role scope cần thiết trực tiếp theo cơ chế của client hoặc qua client scope được liên kết.

Với thiết kế ví dụ, client scope `orders-read` cho phép role:

```text
orders-api: order-reader
```

Liên kết `orders-read` với `warehouse-web` theo dạng optional nếu ứng dụng chỉ cần quyền này khi thực sự gọi API đơn hàng. Nếu mọi phiên sử dụng ứng dụng đều cần cùng ngữ cảnh, default client scope có thể là lựa chọn phù hợp hơn.

### Bước 3: cấu hình mapper và audience

Đảm bảo mapper client role đưa role được phép vào claim theo hợp đồng của API. Cấu hình audience cho `orders-api` bằng cơ chế phù hợp với kiến trúc và phiên bản đang triển khai.

Không suy rằng audience chắc chắn đúng chỉ vì có role scope mapping. Một mapper tính audience từ client role và một mapper thêm audience cố định có cách hoạt động khác nhau; cần kiểm tra token thực tế.

### Bước 4: yêu cầu token theo luồng phù hợp

Ứng dụng gửi yêu cầu scope thích hợp trong luồng OIDC đã chọn. Với ứng dụng có người dùng, sử dụng luồng và các bảo vệ phù hợp cho loại client đó, thay vì thay đổi grant chỉ để dễ lấy token thử nghiệm.

Sau khi hoàn tất, token minh họa có thể chứa:

```json
{
  "iss": "https://sso.example.internal/realms/company",
  "aud": ["orders-api"],
  "azp": "warehouse-web",
  "scope": "openid profile orders-read",
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    }
  }
}
```

Đây là cấu trúc minh họa. Role hoặc claim khác có thể tồn tại nếu được cấu hình và cần thiết. Tiêu chí là token đáp ứng hợp đồng tối thiểu đã thống nhất, không phải khớp mọi byte với ví dụ.

### Bước 5: kiểm tra trường hợp không có role

Người dùng không có `order-reader` yêu cầu cùng scope. API vẫn phải từ chối thao tác đọc đơn hàng khi không có role và điều kiện cần thiết.

Nếu người đó vẫn đọc được, hãy kiểm tra nguồn role thực tế, mapper tùy biến và chính sách của API. Không vội kết luận scope đã “cấp quyền” nếu chưa phân tích các đường gán khác.

## 9. Composite role và giới hạn phạm vi

Giả sử người dùng nhận composite:

```text
operations-staff
  -> orders-api: order-reader
  -> orders-api: order-editor
  -> reporting-api: report-reader
```

Client chỉ cần đọc đơn hàng. Một role scope được thiết kế tối thiểu có thể cho phép riêng `orders-api:order-reader`, dù người dùng nhận role đó thông qua composite `operations-staff`.

Điều này tách gói quản trị khỏi quyền cần trong token:

```text
Gói cấp quyền cho người dùng:
  operations-staff

Phạm vi token của ứng dụng:
  orders-api: order-reader
```

### Cẩn thận khi cho phép role tổng quá rộng

Nếu role scope cho phép một composite lớn, các quan hệ tổng hợp có thể kéo theo phạm vi role rộng hơn dự kiến. Khi composite được thêm thành phần, tác động cũng có thể lan đến các client đang dùng nó trong cấu hình scope.

Vì thế, kiểm tra composite ở hai nơi:

1. Composite tạo quyền có hiệu lực cho chủ thể.
2. Composite được dùng trong role scope mappings.

Một thay đổi ở đồ thị role có thể ảnh hưởng cả tập người có quyền lẫn tập quyền được biểu diễn trong token. Không chỉ review phép gán của người dùng.

### Không suy ngược từ role con

Chủ thể có role con không tự có role tổng. Nếu API kiểm tra role tổng nhưng scope chỉ đưa role con vào token, kết quả có thể bị từ chối dù các quyền nhỏ dường như đã đầy đủ.

Hãy thống nhất API kiểm tra khả năng cụ thể hay vai trò nghiệp vụ tổng, sau đó cấu hình mapper và scope tương ứng.

## 10. Service account và client credentials

Với một dịch vụ nền, chủ thể của token thường là service account được cấu hình cho client. Tập quyền của service account và phạm vi role của client vẫn là hai lớp khác nhau.

Ví dụ:

```text
Client: stock-sync-service
Service account có:
  orders-api: order-reader
  reporting-api: report-reader

Phạm vi client chỉ cho phép:
  orders-api: order-reader
```

Với Full Scope Allowed tắt và mapper tương ứng, mục tiêu là token chỉ thể hiện `order-reader` của `orders-api`.

Nếu chỉ thêm `order-reader` vào role scope nhưng không cấp role cho service account, token không tự nhận quyền đó. Nếu service account có role nhưng scope không cho phép, role có thể không xuất hiện trong token.

Khi điều tra một dịch vụ bị từ chối, kiểm tra:

- Token có được cấp cho đúng client và service account không.
- Service account có role có hiệu lực nào.
- Full Scope Allowed và role scope mappings của client.
- Client scopes có áp dụng trong luồng thực tế không.
- Mapper và audience có đúng API không.

Không giải quyết bằng cách bật Full Scope Allowed trên mọi client hoặc cấp quyền quản trị rộng cho service account. Hãy xác định chính xác quyền và phạm vi mà dịch vụ cần.

## 11. Full Scope Allowed không lọc mọi claim nhạy cảm

Full Scope Allowed và role scope mappings thuộc cơ chế phạm vi role. Chúng không phải bộ lọc tổng quát cho mọi dữ liệu trong token.

Một token vẫn có thể chứa:

- Group claim được tạo bởi mapper group.
- Thuộc tính hồ sơ do mapper đưa vào.
- Giá trị cố định do hardcoded mapper tạo ra.
- Claim tùy biến do phần mở rộng hoặc nguồn khác cung cấp.

Nếu ứng dụng dùng `groups` hoặc một thuộc tính như `permissions` để cấp quyền, cần kiểm soát riêng mapper và nguồn dữ liệu tương ứng. Tắt Full Scope Allowed không chứng minh những claim đó đã được giới hạn.

### Mapper tùy biến có thể làm sai kỳ vọng

Một mapper có thể tạo claim tên giống role claim mà không dựa vào tập role đã được lọc theo cách bạn đang giả định. Ví dụ, một cấu hình cố định đưa `admin` vào claim quyền sẽ không an toàn chỉ vì Full Scope Allowed đã tắt.

Cần review nguồn dữ liệu, quyền sửa dữ liệu và cách mapper tạo claim. Hợp đồng API phải chỉ rõ claim nào được tin cậy và ý nghĩa của nó.

Không cho người dùng tự chỉnh thuộc tính hồ sơ rồi ánh xạ thuộc tính đó thành quyền đặc biệt mà không có cơ chế xác nhận có thẩm quyền.

## 12. Giới hạn role không thay thế kiểm tra audience và tài nguyên

Một token có ít role hơn vẫn có thể bị sử dụng sai nếu API không xác minh đúng đối tượng nhận.

API cần kiểm tra tối thiểu theo thiết kế giao thức:

```text
Token hợp lệ theo nguồn tin cậy
AND issuer đúng
AND token đáp ứng điều kiện thời gian và chính sách liên quan
AND audience phù hợp với API
AND có quyền thực hiện hành động
AND được phép truy cập tài nguyên cụ thể
```

`azp` nhận diện client liên quan đến việc yêu cầu token; không dùng nó như bản thay thế cho kiểm tra `aud`.

Trong hệ thống đa tenant, `orders-api:order-reader` có thể chỉ cho biết loại hành động được phép. API vẫn cần kiểm tra người dùng hoặc dịch vụ có membership và phạm vi dữ liệu phù hợp với tenant của đơn hàng.

Full Scope Allowed không biến một role chung thành quyền có giới hạn tenant. Cấu hình token và chính sách tài nguyên cần được thiết kế cùng nhau.

## 13. Kiểm tra access token, ID token và đầu ra khác

Một lỗi phổ biến là xem ID token rồi kết luận API sẽ nhận cùng role. Mapper có thể được cấu hình khác nhau cho từng loại đầu ra.

- Access token thường là đối tượng API dùng để quyết định quyền truy cập.
- ID token phục vụ kết quả xác thực của client OIDC theo hợp đồng giao thức.
- UserInfo hoặc đầu ra khác có cấu hình mapper và cách sử dụng riêng.

Không sử dụng ID token làm access token chỉ vì trong đó có role. Cũng không đưa mọi quyền nghiệp vụ vào ID token nếu client không cần dữ liệu đó.

Khi xác minh phạm vi claim, ghi rõ:

```text
Loại token hoặc đầu ra: access token
Client yêu cầu: warehouse-web
Chủ thể: user hoặc service account cụ thể
Grant/luồng: luồng thực tế đang dùng
Client scopes: default và optional có hiệu lực
Role mapper: các mapper đang áp dụng
```

Kiểm tra đúng đối tượng giúp tránh sửa role scope cho một token nhưng lại quan sát một loại token khác.

## 14. Ma trận kiểm tra tối thiểu

Dùng hai tài khoản thử nghiệm: A có `order-reader` cùng một số quyền ở API khác; B không có `order-reader`.

| Trường hợp | Cấu hình hoặc yêu cầu | Kết quả cần kiểm tra |
|---|---|---|
| Full Scope Allowed bật | Mapper role tiêu chuẩn tương ứng áp dụng | Quan sát các role có hiệu lực được thể hiện, gồm quyền không liên quan nếu cấu hình cho phép |
| Full Scope Allowed tắt | Scope chỉ cho phép `order-reader` | Token chỉ mang role phù hợp theo hợp đồng mapper |
| A có role, scope không cho phép | Bỏ đường cho phép role khỏi các scope có hiệu lực | Role không còn được biểu diễn qua cơ chế đó |
| B không có role, scope cho phép | B yêu cầu `orders-read` | Không tự được cấp `order-reader` |
| Optional scope không yêu cầu | Chỉ có liên kết optional | Không giả định nó được áp dụng như default scope |
| Role qua composite | A nhận `order-reader` gián tiếp | Kiểm tra scope và mapper vẫn phản ánh quyền theo thiết kế |
| Service account | Cấp role riêng cho dịch vụ | Phân biệt role được gán và role được phép đưa vào token |
| Mapper group đang bật | Full Scope Allowed tắt | Group claim có thể vẫn tồn tại; kiểm tra giới hạn riêng |
| Token trước thay đổi | Dùng token đã phát hành | Không giả định token cũ tự thay đổi |
| Token có role nhưng sai audience | Gọi API mục tiêu | API từ chối theo hợp đồng xác minh |

Ngoài payload, luôn kiểm tra hành vi API. Token trông đúng nhưng API đọc nhầm namespace hoặc bỏ qua tenant vẫn có thể tạo lỗi phân quyền.

## 15. Quy trình chẩn đoán khi role bị thiếu hoặc quá rộng

### Role bị thiếu

Thứ tự kiểm tra hợp lý:

1. Đúng realm, người dùng hoặc service account chưa?
2. Role có hiệu lực thật sự chưa, bao gồm nguồn group và composite?
3. Đang dùng token mới hay token cũ?
4. Token được cấp cho đúng client và luồng chưa?
5. Full Scope Allowed đang ở trạng thái nào?
6. Role scope mappings trực tiếp và qua client scopes có cho phép role không?
7. Optional client scope có được yêu cầu và áp dụng không?
8. Mapper có đưa đúng loại role vào đúng claim và đúng loại đầu ra không?
9. API có đọc đúng namespace client role không?

Không bật Full Scope Allowed ngay ở bước đầu để “thử cho chạy”. Thao tác đó có thể che khuất nguyên nhân thiếu role và làm token rộng hơn cần thiết.

### Role quá rộng

Kiểm tra:

- Full Scope Allowed có đang bật ngoài dự kiến không.
- Một default client scope có cho phép composite hoặc nhiều role không liên quan không.
- Optional scopes nào được yêu cầu trên thực tế.
- Một composite scope có vừa được thêm role thành phần không.
- Mapper có đưa quyền từ nguồn khác ngoài cơ chế role đang phân tích không.
- Token đang quan sát có thật sự được phát hành sau thay đổi không.

Kết luận cần nêu đường role đi từ nguồn cấp qua scope đến claim, thay vì chỉ ghi “token chứa quá nhiều quyền”.

## 16. Triển khai thay đổi an toàn và xử lý token cũ

Tắt Full Scope Allowed trên một client đang hoạt động có thể làm thiếu role cần thiết nếu chưa thiết lập scope mappings. Cần chuẩn bị cấu hình tối thiểu trước khi áp dụng rộng.

Một kế hoạch thay đổi có thể gồm:

1. Kiểm kê API mà client thực sự gọi và những role từng API cần.
2. Xác định các mapper cùng default, optional client scopes đang áp dụng.
3. Tạo role scope mappings mục tiêu trong môi trường thử nghiệm.
4. Kiểm tra các vai trò người dùng và service account đại diện.
5. Kiểm tra trường hợp quyền không liên quan bị loại và quyền cần thiết vẫn dùng được.
6. Áp dụng cấu hình theo quy trình vận hành.
7. Theo dõi lỗi thiếu quyền, đối chiếu token mới và gọi API thực tế.
8. Loại bỏ cấu hình tạm sau khi đã xác nhận ổn định.

### Token đã phát hành không được viết lại

Thay đổi Full Scope Allowed, role scope hoặc mapper không sửa trực tiếp JWT đã nằm ở client. Token cũ có thể tiếp tục mang claim quyền rộng cho đến khi hết hiệu lực hoặc cơ chế thu hồi của hệ thống có tác dụng.

Nếu đang xử lý sự cố quyền bị lộ, kế hoạch cần xem xét phiên, refresh, offline access nếu có, thời hạn access token và cách API xác minh token. Không coi việc token mới đã nhỏ hơn là bằng chứng rằng mọi token cũ đã bị vô hiệu hóa.

Đồng thời, giới hạn claim trong một client không thu hồi quyền của chủ thể tại các client khác. Nếu bản thân phép gán quyền là sai, phải sửa nguồn cấp quyền nữa.

## 17. Quản trị cấu hình và dữ liệu tối thiểu

Một cấu hình client nên có tài liệu ngắn gọn:

| Thành phần | Nội dung cần ghi |
|---|---|
| Full Scope Allowed | Giá trị mục tiêu và lý do |
| API được gọi | Những audience được phép |
| Role scope mappings | Role cơ sở và composite nếu có |
| Client scopes | Default, optional và bên được phép thay đổi |
| Mappers | Nguồn dữ liệu, claim đích và loại đầu ra |
| Kiểm tra | Trường hợp cho phép, từ chối, người dùng và dịch vụ |
| Thu hồi | Cách xử lý token cũ khi thay đổi nhạy cảm |

Một client scope dùng chung có thể được nhiều client liên kết. Sửa role scope hoặc mapper của nó có thể tác động rộng hơn một ứng dụng. Cần kiểm kê những client đang sử dụng trước khi thay đổi.

Áp dụng nguyên tắc dữ liệu tối thiểu cho cả quyền lẫn hồ sơ. Token không nên trở thành bản sao đầy đủ mọi thuộc tính và mọi quyền của một người. Các ứng dụng chỉ nên nhận dữ liệu cần để thực hiện chức năng đã được cho phép.

Không ghi token thật vào repository hoặc gửi qua công cụ giải mã công khai. Trong quá trình kiểm tra, sử dụng môi trường và tài khoản thử nghiệm phù hợp, che dữ liệu nhạy cảm khi lưu bằng chứng.

## 18. Sai lầm thường gặp

| Sai lầm | Thực tế và hướng điều chỉnh |
|---|---|
| Bật Full Scope Allowed làm người dùng có mọi role | Nó mở phạm vi role có hiệu lực được phép biểu diễn; không tự gán role mới |
| Tắt Full Scope Allowed là đã thu hồi quyền | Role vẫn có thể còn trên chủ thể và được dùng qua client khác |
| Thêm role vào scope là đã cấp quyền | Chủ thể vẫn cần có role tương ứng |
| Scope trong yêu cầu là danh sách role tùy ý | Scope được diễn giải theo cấu hình và giao thức; không tự biến thành phép gán |
| Chỉ cần mapper, không cần role scope | Khi giới hạn scope, role phải thuộc phạm vi cho phép mới được thể hiện theo cơ chế tương ứng |
| Full Scope Allowed lọc mọi claim quyền | Claim group, thuộc tính hoặc mapper tùy biến cần kiểm soát riêng |
| Có role của API thì audience chắc chắn đúng | Audience là điều kiện độc lập phải kiểm tra |
| ID token có role nên API có thể dùng nó | API cần loại token và hợp đồng xác minh phù hợp |
| Bỏ role khỏi scope khiến token cũ mất claim | Token đã phát hành giữ payload cũ |
| Role scope nhỏ giải quyết phân tách tenant | API vẫn phải kiểm tra membership và tài nguyên |

## 19. Câu hỏi tự đánh giá

1. Full Scope Allowed tác động ở lớp gán quyền hay lớp giới hạn role trong token?
2. Người không có `order-reader` có nhận role chỉ vì yêu cầu một client scope cho phép role đó không?
3. Vì sao xóa role khỏi scope của một client chưa phải là thu hồi role của người dùng?
4. Default client scope và optional client scope khác nhau thế nào trong việc áp dụng cấu hình?
5. Tại sao một composite có thể làm role scope rộng hơn dự kiến sau một thay đổi thành phần?
6. Tắt Full Scope Allowed có bảo đảm claim `groups` không còn nhạy cảm không?
7. Service account cần được kiểm tra ở những lớp cấu hình nào khi token thiếu role?
8. Vì sao API phải kiểm tra audience dù token chỉ mang một client role có vẻ đúng?
9. Khi thay đổi cấu hình để giảm claim quyền, cần xử lý gì đối với token đã phát hành?

Full Scope Allowed là một phần của thiết kế token tối thiểu. Hãy xác định quyền có hiệu lực của chủ thể, giới hạn phạm vi phù hợp với từng client, cấu hình mapper rõ ràng và kiểm tra đầu ra thực tế. Sau đó, API vẫn phải xác minh token và thực thi quyền theo tenant, tài nguyên cùng quy tắc nghiệp vụ.