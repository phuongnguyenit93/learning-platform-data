# Gán role cho service account theo quyền tối thiểu

Service account cho phép một dịch vụ, tác vụ nền hoặc công cụ tự động nhận access token mà không có người dùng tương tác. Khi dùng client credentials, bên gọi đang hành động với danh tính của chính workload đó.

Một sai lầm phổ biến là cấp một role quản trị rộng để tác vụ chạy được rồi xem việc lấy token thành công là đã cấu hình xong. Trên thực tế, quyền cần được giới hạn từ role gán cho service account, role được phép đưa vào token cho đến cách API thực thi quyền trên từng tài nguyên.

Bài học trình bày cách thiết kế và gán role tối thiểu trong Keycloak, kiểm tra quyền hiệu lực và vận hành thay đổi quyền. Nội dung áp dụng cho các dịch vụ và API nói chung, không phụ thuộc ngôn ngữ hay framework.

## 1. Service account đại diện cho ai?

Giả sử một tác vụ `stock-report-job-prod` cần đọc dữ liệu tồn kho mỗi giờ. Nó không cần đăng nhập thay nhân viên và không cần thay đổi số lượng hàng.

Trong Keycloak, tác vụ có thể sử dụng một client được bật xác thực client và khả năng service account phù hợp. Keycloak quản lý một danh tính service account gắn với client đó.

Luồng khái niệm:

```mermaid
sequenceDiagram
    participant J as Tác vụ báo cáo tồn kho
    participant K as Keycloak
    participant A as Warehouse API
    J->>K: Client credentials và xác thực client
    K->>K: Xác định service account và quyền hiệu lực
    K-->>J: Access token
    J->>A: Bearer access token
    A->>A: Xác minh token, audience và quyền đọc
    A-->>J: Dữ liệu trong phạm vi được phép
```

Danh tính này khác với:

- Người dùng quản trị đang thao tác trong Admin Console.
- Một tài khoản LDAP dùng để tìm kiếm thư mục.
- Tài khoản hệ điều hành chạy tiến trình.
- Client đại diện API nhận token.

Tên của service account trong giao diện có thể mang tiền tố như `service-account-...`, nhưng không nên dùng một chuỗi tên hiển thị làm bằng chứng phân quyền. API cần dựa vào token đã được xác minh và chính sách đã định.

## 2. Chuyển yêu cầu nghiệp vụ thành danh sách quyền

Trước khi gán role, hãy mô tả những thao tác workload thực sự cần làm.

| Workload | Thao tác cần | Tài nguyên | Thao tác không cần |
|---|---|---|---|
| Tác vụ báo cáo tồn kho | Xem danh sách và chi tiết | Kho thuộc phạm vi báo cáo | Điều chỉnh tồn kho, xóa sản phẩm |
| Dịch vụ nhập hàng | Tạo phiếu nhập theo quy trình | Đơn vị hoặc kho được giao | Quản trị người dùng Keycloak |
| Công cụ đối soát tài khoản | Đọc dữ liệu định danh được duyệt | Realm hoặc tập tài khoản được giao | Tự cấp role quản trị cho mình |

Một yêu cầu như “gọi Warehouse API” quá rộng. Cần biết endpoint nào, thao tác nào và giới hạn dữ liệu nào.

Role mô tả khả năng nghiệp vụ, còn giới hạn theo tenant, chủ sở hữu hoặc từng kho có thể cần chính sách bổ sung tại API. Một role `stock.read` không tự giải quyết việc service account được đọc kho nào.

Khi hai nhiệm vụ có yêu cầu khác nhau, nên cân nhắc tách client hoặc danh tính workload. Không bắt một tác vụ chỉ đọc giữ luôn quyền ghi chỉ vì nó được triển khai cùng một hệ thống.

## 3. Chọn realm role hay client role

Keycloak có hai nhóm role quan trọng:

| Loại role | Phạm vi định nghĩa | Trường hợp phù hợp |
|---|---|---|
| Realm role | Thuộc realm | Khái niệm quyền chung được nhiều thành phần hiểu và quản trị thống nhất |
| Client role | Thuộc một client cụ thể | Quyền riêng của một API hoặc ứng dụng |

Với một API cụ thể, client role thường giúp làm rõ chủ sở hữu và tránh nhầm role cùng tên ở các hệ thống khác nhau.

Ví dụ:

```text
Client đại diện API:
warehouse-api

Client roles của warehouse-api:
stock.read
stock.adjust
product.manage
```

Client của tác vụ báo cáo là `stock-report-job-prod`. Service account của client này được gán role `stock.read` thuộc **warehouse-api**.

Không nhất thiết định nghĩa role ở client của bên gọi chỉ vì service account gắn với client đó. Điều quan trọng là API và bên quản trị thống nhất role thuộc không gian tên nào.

Hai role tên `read` thuộc hai client khác nhau không phải cùng một quyền. API không nên tìm một chuỗi `read` ở bất kỳ đâu trong token rồi chấp nhận.

### 3.1. Realm role không mặc nhiên nguy hiểm

Realm role có thể được thiết kế rất hẹp và rõ nghĩa. Ngược lại, một client role cũng có thể cực kỳ rộng nếu ứng dụng diễn giải nó là toàn quyền.

Quyền tối thiểu phụ thuộc ý nghĩa thực tế và tập thao tác được mở, không chỉ phụ thuộc loại role. Cần chọn loại giúp quản trị và kiểm tra chính sách rõ nhất.

## 4. Role được gán chưa chắc là role xuất hiện trong token

Đối với service account, cần phân biệt ít nhất ba tập:

1. Role gán cho danh tính service account, bao gồm quyền hiệu lực qua composite hoặc kế thừa áp dụng.
2. Role được scope mappings của client và client scopes cho phép sử dụng trong ngữ cảnh cấp token.
3. Role mà protocol mapper thực sự biểu diễn trong token hoặc dữ liệu liên quan.

Có thể dùng mô hình khái niệm:

```text
Role có hiệu lực để đưa vào ngữ cảnh token
  = role service account có
    ∩ role scope cho phép

Role quan sát được trong token
  = kết quả được các mapper đang áp dụng biểu diễn
```

Mô hình này giúp điều tra lỗi nhưng không thay thế tài liệu của phiên bản cụ thể, nhất là khi dùng composite, mapper tùy chỉnh hoặc client scope tùy chọn.

### 4.1. Tác động của Full Scope Allowed

Khi `Full Scope Allowed` cho phép phạm vi rộng, nhiều role đã gán cho service account có thể được đưa vào ngữ cảnh token mà không bị thu hẹp theo danh sách role scope như thiết kế hạn chế.

Với một workload có nhiệm vụ rõ ràng, nên xác định role cần dùng và cấu hình role scope hẹp thay vì mặc định cho phép mọi role đã có.

Tuy nhiên, tắt Full Scope Allowed không đủ nếu các scope mappings hoặc client scopes liên quan vẫn cho phép quyền rộng. Phải kiểm tra kết quả hiệu lực.

### 4.2. Scope không tự tạo ra role

Một request có tham số:

```text
scope=stock.adjust
```

không tự làm service account nhận quyền điều chỉnh tồn kho. OAuth scope, tên client scope trong Keycloak và role là các khái niệm liên quan nhưng không đồng nhất.

Nếu có client scope tùy chọn, nó vẫn phải được cấu hình và được client phép sử dụng. Các mapper hoặc role scope của nó cần được kiểm tra. Không để API hiểu mọi chuỗi do bên gọi yêu cầu là quyền đã được cấp.

### 4.3. Mapper không thay thế quyết định cấp quyền

Một mapper có thể đưa giá trị vào claim, nhưng việc tạo ra một chuỗi trông như role không chứng minh quyền đó đã được xét đúng qua mô hình phân quyền mong muốn.

Cần kiểm tra mapper có đang phát hành claim cố định, dùng nguồn dữ liệu tùy chỉnh hoặc mở rộng quyền ngoài role mappings không. Tất cả claim được API dùng để phân quyền đều là một phần của thiết kế an ninh.

## 5. Composite role có thể che quyền rộng

Giả sử có composite role:

```text
warehouse.operator
├── stock.read
├── stock.adjust
└── product.manage
```

Nếu gán `warehouse.operator` cho tác vụ báo cáo, tác vụ có thể nhận quyền vượt nhu cầu dù giao diện chỉ thấy một role được gán trực tiếp.

Cần kiểm tra role hiệu lực sau khi mở rộng composite, không chỉ danh sách trực tiếp. Cũng cần rà soát các quyền mặc định hoặc kế thừa nếu chúng có mặt trong thiết kế.

Một rủi ro khác là composite thay đổi sau này. Khi người quản trị thêm `stock.adjust` vào composite mà nhiều service account đang dùng, quyền của chúng có thể mở rộng mà không ai trực tiếp sửa từng tài khoản.

Đối với workload chỉ có một chức năng, gán role chuyên biệt thường dễ đánh giá hơn một composite theo chức danh hoặc vai trò vận hành rộng.

Không nên giữ role quản trị rộng ở service account rồi chỉ dựa vào scope để che nó khỏi token hiện tại. Nếu scope được mở lại hoặc client scope khác được áp dụng, quyền đang nằm sẵn có thể xuất hiện. Hãy thu hẹp cả tập quyền được gán và tập quyền được phép phát hành.

## 6. Ví dụ cấu hình quyền chỉ đọc cho tác vụ báo cáo

Thiết kế mục tiêu:

| Thành phần | Giá trị minh họa |
|---|---|
| Realm | `workforce` |
| Client bên gọi | `stock-report-job-prod` |
| Client đại diện API | `warehouse-api` |
| Role được gán | Client role `warehouse-api:stock.read` |
| Role không gán | `stock.adjust`, `product.manage`, mọi quyền quản trị Keycloak không liên quan |
| Audience token | Bao gồm `warehouse-api` theo thiết kế của API |
| Phạm vi dữ liệu | Các kho được tác vụ báo cáo phép đọc |

### Bước 1: Xác nhận client và khả năng service account

Tạo hoặc chọn đúng client của workload. Bật phương thức xác thực client và khả năng service account theo giao diện phiên bản đang sử dụng.

Không dùng client của một ứng dụng trình duyệt công khai làm danh tính giữ bí mật cho tác vụ nền. Danh tính workload cần có phương thức xác thực phù hợp và chủ sở hữu vận hành rõ ràng.

### Bước 2: Định nghĩa role ở API

Trong client `warehouse-api`, tạo hoặc xác nhận role `stock.read` có ý nghĩa cụ thể và được API thực thi.

Tài liệu quyền cần mô tả role này mở những thao tác nào. Một tên role tốt không đủ nếu mọi endpoint ở backend vẫn cho phép tùy ý.

### Bước 3: Gán role cho đúng service account

Mở phần service account role mappings của `stock-report-job-prod` theo giao diện thực tế. Chọn role thuộc `warehouse-api` và chỉ gán `stock.read`.

Kiểm tra cả các role đã có, composite và quyền hiệu lực. Không cộng thêm role cần thiết lên một danh sách quyền rộng rồi xem là đã đạt tối thiểu.

### Bước 4: Thu hẹp role scope

Kiểm tra Full Scope Allowed, scope mappings và các client scopes được liên kết. Chỉ cho phép tập role cần dùng trong ngữ cảnh cấp token của tác vụ.

Vị trí thao tác có thể nằm ở client hoặc dedicated client scope tùy phiên bản. Điều cần xác minh là kết quả hiệu lực, không chỉ tên menu.

### Bước 5: Cấu hình audience và mapper phù hợp

API cần biết token được dành cho nó. Kiểm tra cách claim `aud` được tạo bởi các mapper đang áp dụng; cấu hình audience rõ ràng khi cần.

Không mặc định `azp` hoặc tên client bên gọi thay thế được audience. Một token hợp lệ do Keycloak phát hành không có nghĩa mọi API trong tổ chức đều phải nhận nó.

### Bước 6: Cấp token mới và kiểm tra

Dùng luồng client credentials với phương thức xác thực đã cấu hình. Ví dụ HTTP khái niệm với client secret basic:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.example.org
Authorization: Basic <client-credential-encoded>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

Giá trị header là chỗ trống minh họa, không phải credential thật. Base64 trong Basic authentication không phải mã hóa bảo mật; phải dùng HTTPS và bảo vệ bí mật ở phía workload.

Không ghi request chứa credential hoặc access token vào log. Đọc role từ access token dành cho API, không dùng một loại token khác chỉ vì nó dễ giải mã.

## 7. Đọc token để kiểm tra quyền hiệu lực

Một payload JWT đã được rút gọn và thay dữ liệu có thể có dạng:

```json
{
  "iss": "https://sso.example.org/realms/workforce",
  "sub": "opaque-service-account-subject",
  "aud": "warehouse-api",
  "azp": "stock-report-job-prod",
  "exp": 1796011500,
  "resource_access": {
    "warehouse-api": {
      "roles": ["stock.read"]
    }
  }
}
```

Đây là minh họa cấu trúc, không phải token để sử dụng. `aud` cũng có thể được biểu diễn như một mảng tùy nội dung và cấu hình.

Cần kiểm tra:

- Issuer có đúng realm và môi trường không?
- Audience có bao gồm đúng API không?
- Bên gọi có phải client dự kiến không, nếu chính sách dùng thông tin này?
- Role có nằm đúng `resource_access` của API không?
- Có role không cần thiết xuất hiện ở client khác hoặc `realm_access` không?
- Thời hạn token có phù hợp rủi ro và vận hành không?

`sub` và các claim danh tính khác cần được hiểu theo cấu hình thực tế. Không suy ra mọi giá trị subject luôn bằng một tên service account hiển thị trong giao diện.

### 7.1. Giải mã JWT không phải xác minh JWT

Việc đọc payload chỉ giúp quan sát. API phải xác minh chữ ký, khóa tin cậy, issuer, audience, thời gian hiệu lực và các yêu cầu khác theo thiết kế.

Một payload tự tạo có chứa `stock.read` không được phép vượt qua kiểm tra chỉ vì chuỗi role nhìn đúng. Tương tự, một ID token hoặc một token của realm khác không trở thành access token hợp lệ cho API này.

Nếu deployment sử dụng cách xử lý token khác, chẳng hạn introspection, cần kiểm tra hợp đồng và độ mới dữ liệu theo cơ chế đó. Không suy ra mọi kiểu token đều có cùng cấu trúc JWT hoặc cùng hành vi thu hồi.

## 8. API vẫn phải thực thi quyền theo thao tác và dữ liệu

Keycloak phát hành thông tin quyền theo cấu hình. API là nơi phải quyết định request cụ thể có được thực hiện không.

Ví dụ hợp đồng quyền:

| Thao tác API | Role cần | Giới hạn bổ sung |
|---|---|---|
| Xem tồn kho | `warehouse-api:stock.read` | Chỉ kho và tenant được phép |
| Điều chỉnh tồn kho | `warehouse-api:stock.adjust` | Quy tắc nghiệp vụ và phạm vi ghi |
| Quản lý danh mục | `warehouse-api:product.manage` | Phạm vi quản trị sản phẩm |

API không nên:

- Chấp nhận role cùng tên từ một client khác mà không có chủ đích.
- Chỉ kiểm tra token hợp lệ rồi cho phép mọi endpoint.
- Cho phép bên gọi tự chọn tenant chỉ bằng một header chưa được ràng buộc với quyền.
- Dùng tên service account như một ngoại lệ bỏ qua toàn bộ kiểm tra.
- Trả về toàn bộ dữ liệu rồi trông chờ tác vụ tự bỏ phần không được phép xem.

Nếu role chỉ giải quyết loại thao tác, phạm vi đối tượng vẫn phải được kiểm soát bằng chính sách hoặc dữ liệu phân quyền phù hợp. Một danh tính chỉ đọc vẫn có thể gây rò rỉ lớn nếu được đọc mọi tenant.

## 9. Khi service account gọi Admin REST API của Keycloak

Một số tác vụ cần quản trị danh tính, ví dụ đọc người dùng để đối soát. Những quyền này khác role nghiệp vụ của Warehouse API.

Trong một realm, các role quản trị thường liên quan client quản trị như `realm-management`. Những role như xem, truy vấn hoặc quản lý người dùng có mức quyền và hành vi riêng; cần đối chiếu tài liệu và kiểm thử của phiên bản đang dùng.

Không gán `realm-admin` chỉ để chạy một thao tác đọc. Không coi một role có tên “manage” là quyền chỉ sửa một thuộc tính cụ thể.

Quy trình phù hợp là:

1. Liệt kê chính xác Admin REST endpoint và phương thức cần dùng.
2. Xác định role hoặc cơ chế quyền quản trị chi tiết được phiên bản hỗ trợ.
3. Gán quyền đủ cho các thao tác đã được duyệt.
4. Kiểm tra cả đọc thành công và thao tác ngoài phạm vi bị từ chối.
5. Rà soát khả năng tự cấp quyền, quản lý client hoặc sửa những tài khoản đặc quyền.

Nếu yêu cầu là “chỉ cập nhật email cho một tập người dùng”, một role quản lý người dùng rộng có thể không đáp ứng quyền tối thiểu đó. Cần kiểm tra khả năng phân quyền quản trị chi tiết, phạm vi áp dụng và đường thực thi được hỗ trợ, hoặc thiết kế một lớp nghiệp vụ có kiểm soát phù hợp.

Tách service account quản trị danh tính khỏi service account nghiệp vụ thông thường giúp giảm phạm vi ảnh hưởng và làm rõ trách nhiệm kiểm toán.

## 10. Bộ kiểm thử quyền tối thiểu

Kiểm thử nên chứng minh quyền cần thiết hoạt động và quyền ngoài phạm vi bị chặn. Thực hiện các thao tác ghi trên môi trường và dữ liệu thử được phép, không dùng một request điều chỉnh tồn kho thật trong production để “thử quyền”.

| Kịch bản | Kết quả mong đợi cho tác vụ chỉ đọc |
|---|---|
| Lấy token bằng credential hợp lệ | Thành công theo cấu hình client |
| Lấy token bằng credential sai | Thất bại |
| Gọi endpoint đọc trong phạm vi | Thành công |
| Gọi endpoint ghi | Bị từ chối vì thiếu quyền |
| Đọc tài nguyên tenant ngoài phạm vi | Bị từ chối theo chính sách |
| Token không có audience của API | Bị từ chối |
| Token hết hiệu lực | Bị từ chối |
| Token có role `read` ở một client không liên quan | Không được xem là quyền đọc của Warehouse API |
| Yêu cầu scope không được phép | Không tự xuất hiện quyền mới |
| Thay đổi composite liên quan | Không âm thầm mở quyền ngoài thiết kế đã duyệt |

API thường phân biệt lỗi xác thực và thiếu quyền bằng các trạng thái như 401 và 403 theo hợp đồng của nó. Điều quan trọng là request không được thực hiện trái phép; chính sách che giấu tài nguyên hoặc giao thức có thể làm mã trạng thái chi tiết khác nhau.

Sau thay đổi role hoặc scope, cấp access token mới để kiểm tra. Một token cũ không phản ánh tự động danh sách role vừa được sửa.

## 11. Điều tra khi thiếu role hoặc có quá nhiều role

### 11.1. Đã gán role nhưng token không có

Kiểm tra theo thứ tự:

1. Có đang cấp token cho đúng realm và đúng client không?
2. Role có được gán cho service account của client đó không?
3. Role thuộc realm hay thuộc client nào?
4. Composite hoặc phạm vi kế thừa có được hiểu đúng không?
5. Full Scope Allowed và role scope mappings cho phép role đó không?
6. Client scope liên quan có được áp dụng không?
7. Protocol mapper có đưa role vào claim mà API đọc không?
8. Có đang xem một access token mới không?

Không tăng lên role quản trị rộng để che việc mapper hoặc scope đang sai.

### 11.2. Token có role ngoài nhu cầu

Kiểm tra:

- Role trực tiếp còn thừa từ giai đoạn thử.
- Composite role mở rộng quá lớn.
- Role mặc định hoặc kế thừa áp dụng ngoài dự kiến.
- Full Scope Allowed quá rộng.
- Scope mappings và client scopes chung mang nhiều quyền.
- Mapper phát hành claim cố định hoặc tùy chỉnh vượt thiết kế.

Gỡ quyền thừa ở nguồn phù hợp và cấp token mới để xác nhận. Chỉ xóa một claim khỏi token không thu hồi role mà danh tính vẫn đang giữ cho những ngữ cảnh khác.

## 12. Thay đổi và thu hồi quyền trong vận hành

Mỗi service account nên có:

- Chủ sở hữu nghiệp vụ và kỹ thuật.
- Mục đích, môi trường và các API được gọi.
- Danh sách role cần thiết cùng lý do.
- Cách xác thực client và quản lý credential.
- Thời hạn rà soát hoặc điều kiện ngừng sử dụng.
- Quy trình khẩn cấp khi credential bị lộ.

Không dùng chung một client giữa phát triển, thử nghiệm và production. Cũng không nên chia sẻ một danh tính toàn quyền cho nhiều tác vụ không cùng mục đích chỉ để giảm số client cần quản lý.

Các bản sao của cùng một workload có thể dùng chung danh tính nếu phù hợp thiết kế. Cần tách danh tính theo ranh giới trách nhiệm và rủi ro, không máy móc tạo một client cho từng tiến trình nếu điều đó không có giá trị quản trị.

### 12.1. Gỡ role không sửa token đã phát hành

Với access token tự chứa đã được API xác minh cục bộ, những claim cũ có thể vẫn được chấp nhận đến khi token hết hạn theo chính sách của API.

Vì thế, quy trình thu hồi cần xét:

- Role và scope của các token mới.
- Thời gian sống token đang tồn tại.
- Cách API kiểm tra trạng thái hoặc chính sách bổ sung nếu có.
- Phiên, cache hoặc credential khác liên quan.
- Khả năng ngăn bên gọi tiếp tục lấy token mới.

Không mặc định mọi API sẽ hỏi lại Keycloak cho mỗi request hoặc mọi kiểu introspection đều cập nhật lại ý nghĩa role theo cùng cách. Phải kiểm tra cơ chế triển khai thực tế.

### 12.2. Bảo vệ credential không thay thế quyền tối thiểu

Secret store, private key và phương thức xác thực client mạnh giúp giảm khả năng lộ danh tính. Tuy nhiên, nếu credential bị lộ, quyền của service account vẫn quyết định phạm vi bị ảnh hưởng.

Cần thực hiện cả hai: xác thực workload phù hợp và gán quyền hẹp. Luân chuyển credential không tự thu hẹp những role được cấp quá rộng.

## 13. Mẫu hồ sơ cấp quyền để kiểm tra

Một hồ sơ ngắn có thể ghi:

```text
Workload: stock-report-job-prod
Mục đích: tạo báo cáo tồn kho theo giờ
Chủ sở hữu: nhóm báo cáo vận hành
API đích: warehouse-api
Role được phép: warehouse-api:stock.read
Phạm vi dữ liệu: các kho của đơn vị được duyệt
Quyền không được cấp: điều chỉnh tồn kho, quản lý sản phẩm, quản trị realm
Role scope: chỉ phục vụ quyền đọc đã duyệt
Audience: warehouse-api
Bằng chứng: token mới đúng claim; đọc được; ghi và đọc ngoài phạm vi bị từ chối
Rà soát lại: khi đổi nhiệm vụ, API, composite hoặc client scope liên quan
```

Đây là mẫu hồ sơ quản trị, không phải cấu trúc import của Keycloak. Không đặt secret hoặc access token vào hồ sơ.

Việc quản lý cấu hình bằng công cụ tự động có thể giúp phát hiện chênh lệch, nhưng bản cấu hình được kiểm tra phải mô tả cả role, scope, mapper và audience có ảnh hưởng. Chỉ theo dõi role gán trực tiếp có thể bỏ qua các đường mở rộng quyền khác.

## 14. Bài tập thiết kế

Một tác vụ tổng hợp báo cáo đang dùng service account có composite `warehouse.operator`. Composite chứa `stock.read`, `stock.adjust` và `product.manage`. Full Scope Allowed đang bật. Tác vụ chỉ cần đọc dữ liệu của hai kho, nhưng API hiện chỉ kiểm tra có bất kỳ role nào tên `read` trong token rồi trả về mọi kho.

Hãy đề xuất thay đổi với các nội dung:

1. Danh sách role nên giữ và role nên gỡ khỏi service account.
2. Cách thu hẹp role scope và kiểm tra composite.
3. Vị trí claim role mà API cần kiểm tra.
4. Audience cần có và cách chứng minh token dành cho API.
5. Cách giới hạn dữ liệu về đúng hai kho.
6. Những kiểm thử đọc, ghi và truy cập ngoài phạm vi.
7. Ảnh hưởng đến token đã phát hành trước thay đổi.
8. Chủ sở hữu và điều kiện phải rà soát lại quyền.

Một thiết kế đạt yêu cầu phải làm rõ quyền được cấp, quyền được phát hành và quyền được API thực thi. Service account chỉ nên làm được đúng công việc đã được giao, với phạm vi dữ liệu và vòng đời quyền có thể kiểm tra được.