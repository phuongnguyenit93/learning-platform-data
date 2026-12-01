# Audience của token dành cho dịch vụ đích

Một service account lấy được access token từ Keycloak chưa có nghĩa token đó được phép dùng với mọi API cùng tin cậy realm. Chữ ký cho biết bên phát hành và tính toàn vẹn; audience cho biết token được phát hành dành cho bên nhận nào. API phải kiểm tra cả hai trước khi xét quyền thao tác.

Trong kiến trúc nhiều dịch vụ, thiết kế audience rõ ràng giúp tránh việc token dành cho dịch vụ A bị sử dụng tại dịch vụ B. Đây là một phần của hợp đồng bảo mật giữa Keycloak, bên xin token và API đích, độc lập với ngôn ngữ triển khai API.

## 1. Từ “ai xin token?” đến “token dành cho ai?”

Giả sử một tác vụ máy cần đọc dữ liệu tồn kho:

```text
Bên xin token: inventory-sync-worker
Bên phát hành: Keycloak realm automation
Bên nhận token: inventory-api
Quyền cần có: stock-read
```

Luồng mong muốn:

```mermaid
sequenceDiagram
    participant W as inventory-sync-worker
    participant K as Keycloak
    participant A as inventory-api
    W->>K: client_credentials theo cấu hình được phép
    K-->>W: Token có aud=inventory-api
    W->>A: Bearer token
    A->>A: Kiểm tra issuer, chữ ký, thời gian và audience
    A->>A: Kiểm tra quyền stock-read
    A-->>W: Dữ liệu được phép
```

Client của worker và danh tính audience của API không phải cùng một khái niệm. Worker chứng minh danh tính để lấy token; API xác nhận token được phát hành cho mình.

## 2. Phân biệt aud, azp, sub, scope và role

| Trường/khái niệm | Câu hỏi trả lời | Ví dụ | Không thay thế cho |
|---|---|---|---|
| `iss` | Ai phát hành token? | Realm `automation` | Audience hoặc quyền nghiệp vụ |
| `aud` | Token dành cho bên nhận nào? | `inventory-api` | Danh tính bên xin token hoặc role |
| `azp`, nếu có theo hợp đồng token | Client được nhận diện trong ngữ cảnh cấp token là ai? | `inventory-sync-worker` | Audience của API |
| `sub` | Chủ thể mà token đại diện là ai? | Định danh service account | Client ID hoặc danh sách API được phép |
| `scope` | Các scope được cấp theo hợp đồng OAuth | `inventory-read` | Tự động tạo role hoặc audience |
| Role | Chủ thể có quyền gì theo mô hình quyền? | `inventory-api:stock-read` | Kiểm tra token có dành cho API hay không |

Trong Client Credentials Flow, chủ thể thường là service account gắn với client. Không coi `sub` là một nhân viên đang đăng nhập.

Một lỗi thường gặp là API thấy:

```json
{
  "azp": "inventory-sync-worker"
}
```

rồi kết luận token dùng được với API tồn kho. Trường đó giúp nhận diện phía client theo hợp đồng, nhưng không chứng minh token dành cho API. Cần kiểm tra `aud` riêng.

Nếu API muốn chỉ cho một số client gọi, đó là một chính sách bổ sung về bên gọi, thực hiện sau khi token đã được xác minh đầy đủ. Nó không thay thế audience.

## 3. Audience không phải URL bắt buộc

Audience là một định danh được hai bên thống nhất. Trong Keycloak, thường có thể sử dụng Client ID đại diện cho API:

```text
inventory-api
```

Một thiết kế khác có thể dùng định danh URI theo hợp đồng:

```text
https://api.example.org/inventory
```

Không có yêu cầu chung rằng audience phải là URL của endpoint HTTP đang được gọi hoặc một URL có thể tải được. Điều quan trọng là tính ổn định, phạm vi và sự thống nhất giữa bên phát hành với bên xác minh.

Tránh dùng các giá trị quá chung như `api` cho mọi dịch vụ nếu chúng cần ranh giới tiếp nhận token riêng. Ngược lại, không cần tạo audience cho từng URL tài nguyên nếu các tài nguyên thuộc cùng một ranh giới API và cùng hợp đồng bảo mật.

Cần so sánh audience theo giá trị chính xác. Không tự bỏ dấu gạch chéo cuối, đổi chữ hoa/chữ thường hoặc so chuỗi con để làm cấu hình “khớp hơn”. Nếu muốn hỗ trợ nhiều alias, phải khai báo từng giá trị được chấp nhận rõ ràng.

## 4. Vì sao chữ ký hợp lệ chưa đủ?

Giả sử hai API cùng xác minh token do realm `automation` phát hành:

```text
catalog-api
billing-api
```

Một token chỉ dành cho `catalog-api` có thể có chữ ký Keycloak hợp lệ. Nếu `billing-api` chỉ kiểm tra chữ ký và bỏ qua audience, nó có thể tiếp nhận token vốn không được phát hành cho mình.

Ví dụ token không dành cho billing:

```json
{
  "iss": "https://sso.example.org/realms/automation",
  "aud": "catalog-api",
  "azp": "catalog-indexer",
  "sub": "service-account-subject",
  "exp": 1796000000
}
```

Dù chữ ký đúng, `billing-api` phải từ chối token theo hợp đồng audience của nó. Không nên tiếp tục xét role rồi chấp nhận chỉ vì tìm thấy một tên quyền giống nhau.

Audience giảm nguy cơ sử dụng token sai dịch vụ; role và chính sách tài nguyên tiếp tục giới hạn thao tác trong dịch vụ đúng.

## 5. Các cách đưa audience vào token tại Keycloak

Có hai cách thường được thiết kế rõ ràng: mapper audience tường minh và mapper giải quyết audience dựa trên role.

### 5.1. Audience mapper tường minh

Một protocol mapper có thể thêm audience đã chọn vào access token. Các trường thường gặp gồm:

- **Included Client Audience:** chọn client đại diện cho API.
- **Included Custom Audience:** dùng một giá trị audience tùy chỉnh theo hợp đồng.
- Lựa chọn thêm vào **access token**.

Tên nhãn hoặc vị trí có thể thay đổi theo phiên bản. Hãy xác nhận mapper thuộc đúng client/client scope của bên xin token và thực sự tác động đến access token mà workload sử dụng.

Ví dụ logic:

```text
Client scope: inventory-api-access
Mapper type: Audience
Included Client Audience: inventory-api
Add to access token: có
```

Sau đó client scope này được gán cho `inventory-sync-worker` theo chế độ default hoặc optional phù hợp.

Nếu dùng custom audience, API phải kiểm tra đúng chuỗi tùy chỉnh. Không tự kỳ vọng một giá trị custom sẽ tạo client, role hoặc chính sách API tương ứng.

### 5.2. Audience Resolve dựa trên client role

Keycloak có mapper thường được gọi là **Audience Resolve**. Cơ chế này có thể đưa client audience vào token dựa trên các client role hiệu lực được xử lý trong quá trình phát hành token.

Ví dụ, service account có role của `inventory-api`, và mapper/cấu hình scope thích hợp khiến role đó được xử lý, thì audience của API có thể được bổ sung theo cơ chế này.

Không biến ví dụ đó thành quy tắc “gán một role ở đâu đó là mọi token tự có audience đúng”. Kết quả còn phụ thuộc:

- Mapper có được gắn và hoạt động trong cấu hình hiệu lực không.
- Role nào của service account có hiệu lực.
- Role scope mappings/client scopes và các lựa chọn liên quan.
- Role thuộc client nào, thay vì chỉ là một realm role không xác định API đích.

Nếu cơ chế mặc định đã được sửa hoặc client scope liên quan bị gỡ, token có thể khác kỳ vọng. Luôn đọc token thực tế sau khi cấu hình.

### 5.3. Chọn cách nào?

| Cách | Điểm thuận lợi | Điều cần quản lý |
|---|---|---|
| Audience tường minh | Hợp đồng đích dễ nhìn và tách khỏi việc đổi tên role | Gán mapper/client scope đúng phạm vi, tránh thêm cho client không cần |
| Audience Resolve | Gắn audience với mô hình client role đã được thiết kế | Hiểu role hiệu lực, mapper và các thay đổi có thể làm audience mở rộng/thu hẹp |

Có thể có nhiều mapper cùng thêm audience. Vì vậy cần kiểm tra toàn bộ tập `aud`, không chỉ xác nhận một giá trị mong muốn có xuất hiện.

## 6. Gán mapper qua default hoặc optional client scope

### 6.1. Default client scope

Nếu `inventory-sync-worker` chỉ phục vụ `inventory-api`, có thể gắn client scope chứa audience như một scope mặc định cho client đó.

Khi xin token, workload không cần gửi thêm tên optional scope để kích hoạt mapper này. Tuy nhiên, không nên gắn scope audience đó mặc định cho mọi client trong realm chỉ để tiện cấu hình.

### 6.2. Optional client scope

Nếu một workload có nhiều nhu cầu đã được phê duyệt, có thể thiết kế optional client scope riêng:

```text
inventory-api-access → aud có inventory-api
reporting-api-access → aud có reporting-api
```

Một yêu cầu minh họa:

```http
POST /realms/automation/protocol/openid-connect/token HTTP/1.1
Host: sso.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=inventory-sync-worker&client_secret=<credential>&scope=inventory-api-access
```

Các trường phải được form-encode và gửi bằng phương thức xác thực client được hỗ trợ. Ví dụ chỉ trình bày cấu trúc, không chứa credential sử dụng thật.

Tên client scope không tự trở thành audience chỉ vì nó xuất hiện trong tham số `scope`. Chính mapper và cấu hình được cho phép mới tạo ra audience mong muốn.

Optional scope cũng không cho client tùy ý nhận mọi quyền: nó phải được gán/cho phép theo cấu hình, và role nghiệp vụ vẫn phải được cấp theo chính sách.

### 6.3. Không tự giả định tham số audience ở token endpoint

Không mặc định rằng gửi thêm:

```text
audience=inventory-api
```

vào mọi yêu cầu `client_credentials` sẽ tự thay đổi `aud`. Các tham số và khả năng liên quan đến resource/audience phụ thuộc grant, tính năng và phiên bản được triển khai.

Với mô hình trong bài, hãy cấu hình mapper/client scope rõ ràng và kiểm chứng token. Nếu dùng một tính năng chọn đích khác, phải dựa trên khả năng thực sự được hỗ trợ và chính sách cấp token tương ứng.

## 7. Audience và role phải cùng đúng

Xét bốn tình huống:

| Audience | Role cần cho thao tác | Kết quả mong muốn |
|---|---|---|
| Đúng API | Có | Có thể được phép sau khi các kiểm tra khác đạt |
| Đúng API | Không | Xác thực có thể hợp lệ, thao tác bị từ chối do thiếu quyền |
| Sai API | Có chuỗi role trông giống quyền cần | Từ chối token theo audience |
| Sai API | Không | Từ chối |

Thêm audience không phải cấp role. Gán role cũng không thay thế kiểm tra audience.

Ví dụ một token dành cho API tồn kho nhưng không có quyền sửa:

```json
{
  "aud": "inventory-api",
  "resource_access": {
    "inventory-api": {
      "roles": ["stock-read"]
    }
  }
}
```

API có thể cho phép đọc tồn kho, nhưng phải từ chối điều chỉnh số lượng nếu cần role khác. Không dùng `aud=inventory-api` như một quyền “truy cập tất cả endpoint của inventory”.

## 8. Token có nhiều audience

JWT có thể biểu diễn `aud` bằng một chuỗi hoặc một mảng:

```json
{
  "aud": ["inventory-api", "reporting-api"]
}
```

Một thư viện xác minh nên xử lý đúng cả hai dạng theo hợp đồng JWT và cấu hình của API. Không so sánh payload thô bằng một phép kiểm tra chỉ hoạt động khi `aud` là chuỗi.

Chính sách thông thường là API xác nhận định danh audience của mình thuộc tập audience được cấp, cùng mọi điều kiện khác. Nếu API có chính sách chặt hơn về tập đích được phép, phải cấu hình rõ chính sách đó.

### Nhiều audience làm phạm vi sử dụng rộng hơn

Token có hai audience không “an toàn hơn vì nhiều điều kiện hơn”. Nó được phát hành để có thể được tiếp nhận bởi nhiều bên nhận theo hợp đồng.

Nếu token bị lộ, phạm vi dịch vụ mà token có thể dùng cũng cần được xét rộng hơn. Vì vậy:

- Chỉ thêm các audience workload thực sự cần.
- Tránh mặc định đưa toàn bộ API trong hệ thống vào mọi token.
- Cân nhắc token riêng theo mục đích khi cần ranh giới rõ hơn.

Một mapper dựa trên role có thể thêm nhiều audience nếu service account có role ở nhiều client. Đây là lý do cần rà soát cả role hiệu lực và tập audience sau thay đổi quyền.

## 9. Cấu hình xác minh ở API

Một hợp đồng tối thiểu có thể như sau:

```text
API: inventory-api
Issuer được phép:
  https://sso.example.org/realms/automation
Audience mong đợi:
  inventory-api
Kiểm tra:
  chữ ký hoặc cơ chế kiểm tra token tin cậy
  issuer
  thời hạn và điều kiện thời gian liên quan
  audience
  quyền cho từng thao tác
```

Nếu API dùng JWT, giải mã payload không phải xác minh token. API cần chọn khóa tin cậy của issuer theo cơ chế phù hợp và thực thi các kiểm tra bắt buộc.

Nếu API dùng introspection hoặc token có cách biểu diễn khác, yêu cầu kiểm tra audience vẫn cần nằm trong hợp đồng xác thực/phân quyền, theo dữ liệu và cơ chế mà triển khai sử dụng. Không dùng việc đổi cách xác minh làm lý do bỏ kiểm tra bên nhận.

Một biểu diễn logic:

```text
Nếu token không được xác minh → từ chối.
Nếu issuer không được phép → từ chối.
Nếu thời gian không hợp lệ → từ chối.
Nếu audience của API không được cấp → từ chối.
Nếu thiếu quyền thao tác → từ chối.
Nếu mọi điều kiện phù hợp → xử lý tài nguyên theo chính sách.
```

Đây là mô hình trách nhiệm, không phải hướng dẫn tự viết thư viện JWT. Nên cấu hình thư viện/bộ xác minh được duy trì để thực thi hợp đồng đó.

### Nhiều realm hoặc tenant

Cùng một chuỗi `inventory-api` xuất hiện trong token từ realm khác không tự làm token được chấp nhận. API cần ràng buộc đúng cặp issuer–audience và chính sách tenant.

Không dùng audience riêng lẻ để suy ra nguồn phát hành hoặc quyền truy cập dữ liệu của một tenant.

## 10. Gọi dịch vụ tiếp theo không được tự đổi đích token

Giả sử:

```text
Worker → inventory-api → reporting-api
```

Nếu token ban đầu chỉ có `aud=inventory-api`, `reporting-api` không được chấp nhận nó chỉ vì inventory chuyển tiếp request.

Một số hướng thiết kế cần đánh giá riêng:

1. Inventory dùng danh tính dịch vụ của chính nó để xin token dành cho reporting. Khi đó reporting nhận danh tính dịch vụ inventory, không tự coi là danh tính worker/người dùng ban đầu.
2. Token ban đầu có nhiều audience nếu thực sự được thiết kế và phê duyệt cho các bên nhận đó.
3. Sử dụng cơ chế ủy quyền/token exchange được hệ thống hỗ trợ và cấu hình theo chính sách, nếu cần bảo toàn ngữ cảnh phù hợp.

Không sửa trường `aud` trong JWT rồi chuyển tiếp. Việc sửa payload phá chữ ký và không phải cách nhận một quyền cấp token mới.

Cũng không yêu cầu reporting bỏ kiểm tra audience để một token dành cho inventory có thể đi qua.

## 11. Quản lý cache token theo đích

Nếu workload xin token khác nhau cho các API khác nhau, cache token phải phản ánh khác biệt đó.

Ví dụ:

```text
Cache key cho token tồn kho:
  issuer + client + cấu hình/scope tạo token cho inventory

Cache key cho token báo cáo:
  issuer + client + cấu hình/scope tạo token cho reporting
```

Không chỉ giữ một biến “token hiện tại” cho mọi đích nếu các yêu cầu token có phạm vi khác nhau. Một token còn hạn nhưng sai audience vẫn phải bị API từ chối.

Khi cấu hình audience hoặc role thay đổi, cần xin token mới để quan sát kết quả. JWT đã phát hành không tự được sửa payload. Việc rút một audience khỏi mapper chủ yếu ảnh hưởng token phát hành sau thay đổi; token cũ cần được xử lý theo thời hạn và cơ chế thu hồi của hệ thống.

## 12. Quy trình cấu hình và kiểm chứng

### Bước 1: xác định hợp đồng API

Ghi issuer, audience chính xác và quyền cần cho từng thao tác. Chọn định danh API ổn định thay vì lấy ngẫu nhiên một URL đang dùng ở môi trường thử nghiệm.

### Bước 2: kiểm tra client của workload

Client phải được phép dùng service account và xác thực client theo cấu hình. Gán đúng role cho service account nếu API dùng role.

### Bước 3: chọn cơ chế audience

Dùng mapper tường minh hoặc Audience Resolve theo mô hình đã thiết kế. Kiểm tra các mapper khác có thể làm tập audience rộng hơn dự kiến.

### Bước 4: giới hạn phạm vi client scope

Gán default hoặc optional client scope đúng cho workload cần dùng. Không mở rộng toàn realm để xử lý một client riêng.

### Bước 5: lấy token mới và kiểm tra

Quan sát `iss`, `aud`, `azp` khi có, subject và quyền. Không in token thật vào log chia sẻ. Payload được giải mã chỉ là dữ liệu chẩn đoán; API vẫn cần xác minh mật mã và hợp đồng.

### Bước 6: thử cả được phép và bị từ chối

API đích phải nhận token phù hợp, từ chối token sai audience và tiếp tục từ chối thao tác thiếu quyền. Đây là bằng chứng ranh giới audience đang được thực thi.

## 13. Ma trận kiểm chứng

Bảng dưới là kế hoạch kiểm thử, không phải kết quả đã chạy:

| Trường hợp | Kỳ vọng tại inventory-api |
|---|---|
| Issuer đúng, chữ ký đúng, aud có inventory-api, đủ role | Cho phép thao tác tương ứng |
| Chữ ký đúng nhưng aud chỉ có reporting-api | Từ chối token |
| Aud có inventory-api nhưng chữ ký sai | Từ chối |
| Aud đúng nhưng token hết hạn | Từ chối |
| Aud đúng nhưng thiếu stock-read | Từ chối thao tác đọc theo chính sách |
| Aud là mảng có inventory-api | Xử lý đúng dạng mảng và các chính sách liên quan |
| Aud là inventory-api-extra | Không khớp chỉ vì chứa chuỗi inventory-api |
| Realm/issuer khác dùng cùng tên audience | Không được chấp nhận nếu không thuộc hợp đồng tin cậy |
| Optional scope không được phép cho client | Không được tự cấp audience/quyền ngoài cấu hình |
| Thay mapper rồi dùng token cũ | Không kỳ vọng payload cũ tự thay đổi |
| Một workload có role ở nhiều API | Tập aud không rộng hơn mô hình đã được duyệt |
| API A chuyển token chỉ dành cho A đến API B | B từ chối nếu không có audience và hợp đồng phù hợp |

Cần kiểm tra từ phía API thực tế. Thấy `aud` đúng trong một công cụ giải mã token chưa chứng minh bộ xác minh API đã bật kiểm tra audience.

## 14. Chẩn đoán lỗi audience

| Triệu chứng | Kiểm tra ưu tiên |
|---|---|
| Token không có audience mong muốn | Audience mapper, client scope hiệu lực, token mới hay cũ |
| Gán role rồi vẫn không có audience | Audience Resolve có hoạt động không, role/scope có hiệu lực không |
| Có audience nhưng API báo sai | Giá trị chính xác, dạng chuỗi/mảng và cấu hình API |
| Đúng role mà API vẫn từ chối | Audience, issuer, thời gian và chữ ký trước khi xét quyền |
| Một request được, request khác sai audience | Cache token có phân biệt đích/scope không |
| Token có quá nhiều audience | Mapper chồng nhau, default scopes và client role ở nhiều API |
| Gửi audience trong form nhưng token không đổi | Tham số đó có được grant/tính năng đang dùng hỗ trợ không |
| Token từ realm khác được API nhận | Kiểm tra ràng buộc issuer–audience và cấu hình tin cậy |

Không sửa lỗi bằng cách bỏ qua audience hoặc cho phép mọi audience. Cần làm cho bên phát hành và bên xác minh cùng thực thi một hợp đồng đích rõ ràng.

Audience trả lời câu hỏi “token này dành cho dịch vụ nào”. Nó phải được phát hành đúng phạm vi tại Keycloak, được kiểm tra chính xác tại API và được quản lý riêng với danh tính client, role cũng như vòng đời token. Với service account, đó là một ranh giới cần thiết để danh tính máy chỉ có thể sử dụng token theo mục đích đã được cấp.