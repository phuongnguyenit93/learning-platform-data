# GraphQL endpoint

## Mục tiêu bài học

Sau bài này, bạn có thể mô tả GraphQL endpoint trong bề mặt tấn công API, xác định schema, operation, resolver và các luồng dữ liệu liên quan, đồng thời đánh giá rủi ro về xác thực, phân quyền, độ phức tạp truy vấn, batching, introspection, subscription và tích hợp federation. Bạn cũng sẽ biết cách kiểm kê endpoint, kiểm thử trong phạm vi được phê duyệt, ưu tiên kiểm soát ở đúng lớp và theo dõi thay đổi schema theo vòng đời ứng dụng.

## 1. GraphQL endpoint là gì?

**GraphQL** là một ngôn ngữ truy vấn và runtime API cho phép client yêu cầu những trường dữ liệu cụ thể từ một schema được định nghĩa. Thay vì có nhiều URL riêng cho từng tài nguyên như trong một API REST điển hình, ứng dụng GraphQL thường cung cấp một hoặc một số endpoint xử lý nhiều operation.

Một endpoint phổ biến có dạng `/graphql`, nhưng tên đường dẫn có thể khác tùy ứng dụng. Client gửi operation như query, mutation hoặc subscription. Server phân tích operation theo schema, xác định resolver tương ứng, thực thi các bước cần thiết và trả về dữ liệu theo cấu trúc mà client yêu cầu.

Ví dụ một query đọc thông tin người dùng và một số đơn hàng:

```graphql
query CustomerOverview {
  me {
    id
    displayName
    orders(first: 5) {
      id
      status
      total
    }
  }
}
```

Client chỉ yêu cầu các trường cần hiển thị. Tuy nhiên, việc một trường xuất hiện trong schema không có nghĩa mọi caller đều được phép đọc nó. Server phải xác thực danh tính và kiểm tra quyền tại các đối tượng, trường dữ liệu và thao tác nhạy cảm.

GraphQL thường được truyền qua HTTP POST; một số triển khai hỗ trợ GET cho query hoặc dùng WebSocket/SSE cho subscription. Một ứng dụng có thể có nhiều endpoint cho public API, internal API, federation gateway hoặc từng môi trường. Vì vậy, kiểm kê cần xem cả giao thức, schema, operation và resolver, không chỉ đếm URL.

## 2. Các thành phần tạo nên bề mặt tấn công GraphQL

Để hiểu bề mặt tấn công, cần phân biệt những thành phần sau:

| Thành phần | Vai trò | Câu hỏi bảo mật |
|---|---|---|
| Endpoint | Điểm nhận request GraphQL | Ai có thể kết nối, qua giao thức nào và môi trường nào? |
| Schema | Định nghĩa type, field, argument, input và operation | Có trường hoặc quan hệ nào tiết lộ dữ liệu hay chức năng nhạy cảm? |
| Query | Đọc dữ liệu theo schema | Caller có thể đọc đối tượng và trường nào? |
| Mutation | Thay đổi trạng thái hoặc dữ liệu | Có kiểm tra quyền, tính hợp lệ và chống thao tác lặp không? |
| Subscription | Nhận cập nhật theo thời gian thực | Ai có thể đăng ký, nhận sự kiện nào và khi nào quyền được kiểm tra lại? |
| Resolver | Hàm xử lý field hoặc operation | Có xác thực, phân quyền, kiểm tra đầu vào và giới hạn tài nguyên không? |
| Context | Thông tin dùng trong quá trình thực thi, thường gồm danh tính và dịch vụ | Context có được tạo từ nguồn tin cậy và truyền an toàn không? |
| Data source | Database, service hoặc API mà resolver gọi | Quyền của service có quá rộng hoặc thiếu kiểm tra theo đối tượng không? |
| Gateway/federation | Thành phần định tuyến và hợp nhất nhiều schema/service | Quyền, giới hạn và log có được áp dụng nhất quán giữa các subgraph không? |

Một endpoint duy nhất có thể mở ra hàng trăm field và nhiều quan hệ giữa object. Một query có thể gọi nhiều resolver, truy cập nhiều dịch vụ và trả dữ liệu từ nhiều miền tin cậy. Vì vậy, chỉ kiểm tra khả năng truy cập `/graphql` chưa đủ để hiểu tác động của endpoint.

## 3. Query, mutation, subscription và schema

### 3.1. Query

Query dùng để đọc dữ liệu. Nó có thể trả về object lồng nhau và cho phép client chọn trường. Ví dụ, query một đơn hàng có thể yêu cầu thông tin đơn hàng, khách hàng, mặt hàng và trạng thái giao hàng.

Rủi ro xuất hiện khi caller có thể truy cập object hoặc field ngoài quyền, query lồng nhau gây tải lớn, hoặc resolver gọi dịch vụ phụ thuộc quá nhiều lần. Server cần kiểm tra quyền trên từng object và giới hạn chi phí thực thi.

### 3.2. Mutation

Mutation dùng để thay đổi trạng thái, ví dụ tạo đơn hàng, cập nhật địa chỉ hoặc hủy giao dịch. Mutation cần xác thực, phân quyền, kiểm tra quy tắc nghiệp vụ và xử lý tính nhất quán. Với thao tác có thể được gửi lại, cần thiết kế idempotency hoặc cơ chế chống xử lý lặp phù hợp.

Không nên dựa vào việc client chỉ hiển thị mutation cho một nhóm vai trò. Người dùng có thể tự tạo request; resolver hoặc lớp nghiệp vụ phải xác minh quyền và điều kiện trước khi thực hiện thay đổi.

### 3.3. Subscription

Subscription cho phép client nhận sự kiện khi dữ liệu thay đổi, thường qua WebSocket hoặc cơ chế streaming khác. Đây là luồng kéo dài nên cần xác minh danh tính khi thiết lập kết nối, kiểm tra quyền đối với từng subscription và bảo đảm sự kiện chỉ được gửi đến đúng người nhận.

Nếu quyền người dùng hoặc trạng thái tenant thay đổi trong lúc kết nối còn mở, hệ thống cần có cách cập nhật hoặc kết thúc subscription. Cần giới hạn số kết nối, số subscription, tốc độ sự kiện và thời gian tồn tại để tránh tiêu thụ tài nguyên quá mức.

### 3.4. Schema và type system

Schema mô tả các type, field, argument, input, enum, interface, union và operation mà API hỗ trợ. Schema là bản đồ chức năng và dữ liệu của GraphQL. Việc công khai schema có thể hữu ích cho developer, nhưng cũng giúp người ngoài hiểu những field, quan hệ và thao tác tồn tại.

Schema không phải cơ chế phân quyền. Ẩn một field khỏi tài liệu hoặc tắt introspection không thay thế việc kiểm tra quyền trong resolver. Nếu một field nhạy cảm vẫn có thể được gọi qua schema đang hoạt động, server cần từ chối caller không đủ quyền.

## 4. GraphQL endpoint trong attack surface inventory

Mỗi GraphQL endpoint nên được ghi nhận như một tài sản API, cùng với schema và các operation quan trọng. Hồ sơ kiểm kê có thể bao gồm:

| Trường | Mục đích |
|---|---|
| API ID | Định danh ổn định của endpoint hoặc GraphQL service |
| URL và hostname | Địa chỉ và miền phục vụ |
| Environment | Development, staging, production hoặc internal |
| Exposure | Internet, partner, internal, private hoặc restricted |
| Protocol | HTTP, HTTPS, WebSocket hoặc transport khác |
| Authentication | Session, OAuth/OIDC token, service identity, mTLS hoặc public access có chủ đích |
| Schema/version | Phiên bản schema, commit hoặc artifact tương ứng |
| Root operations | Query, mutation và subscription được hỗ trợ |
| Sensitive types/fields | Object và field xử lý dữ liệu hoặc hành động nhạy cảm |
| Resolvers/data sources | Dịch vụ, database và hệ thống được gọi |
| Authorization model | Quyền theo role, scope, object, field và tenant |
| Query controls | Depth, cost, timeout, rate limit, batch và concurrency limits |
| Owner | Nhóm chịu trách nhiệm API và dữ liệu |
| Evidence/last verified | Nguồn phát hiện, bằng chứng và thời điểm xác minh |

Ví dụ bản ghi minh họa:

```yaml
api_id: GQL-COMMERCE-PROD-01
endpoint: https://api.example.com/graphql
environment: production
exposure: internet
protocol:
  - https
authentication: oidc_access_token
schema_version: commerce-api-2026.11
root_operations:
  query: enabled
  mutation: enabled
  subscription: disabled
sensitive_types:
  - Customer
  - Order
  - PaymentMethod
authorization:
  - object_level
  - field_level
  - tenant_isolation
query_controls:
  max_depth: configured
  query_cost: enabled
  rate_limit: enabled
owner: commerce-api-team
last_verified: 2026-11-15
```

Các giá trị trên chỉ minh họa cách ghi nhận. Không lưu token, cookie hoặc dữ liệu khách hàng trong inventory. Với schema lớn, lưu tham chiếu đến artifact schema đã được kiểm soát và ghi hash để so sánh thay đổi.

## 5. Khám phá GraphQL endpoint và schema có kiểm soát

### 5.1. Nguồn khám phá

GraphQL endpoint có thể được tìm thấy từ:

- HTML, JavaScript bundle và cấu hình runtime của ứng dụng web.
- Network panel khi sử dụng các chức năng trong ứng dụng.
- Mobile application configuration và tài liệu tích hợp được phép truy cập.
- API gateway, ingress, reverse proxy và service catalog.
- OpenAPI hoặc tài liệu nội bộ có tham chiếu đến GraphQL.
- Repository, schema definition, code-first schema hoặc generated client.
- Log và telemetry của gateway hoặc ứng dụng.
- Cấu hình federation gateway và danh mục subgraph.

Một hostname có thể có nhiều endpoint cho môi trường hoặc client khác nhau. Cần xác minh route đang hoạt động và owner trước khi thực hiện kiểm tra runtime. Không mở rộng kiểm thử sang endpoint của nhà cung cấp hoặc tổ chức khác chỉ vì client có tham chiếu đến đó.

### 5.2. Introspection

GraphQL introspection là cơ chế cho phép client truy vấn metadata của schema, ví dụ type, field và operation. Công cụ phát triển có thể dùng introspection để tạo tài liệu và hỗ trợ explorer.

Introspection không tự động là lỗ hổng. Với API công khai, schema có thể được công bố có chủ đích để hỗ trợ tích hợp. Với API nội bộ hoặc schema chứa chức năng nhạy cảm, tổ chức có thể giới hạn introspection theo môi trường, danh tính hoặc công cụ được phép.

Điều cần tránh là xem việc tắt introspection như biện pháp bảo vệ chính. Schema có thể được lấy từ repository, generated client, tài liệu, bundle hoặc traffic đã quan sát. Quan trọng hơn, caller không đủ quyền vẫn phải bị từ chối dù họ biết chính xác tên field và mutation.

### 5.3. Schema registry và tài liệu

Schema registry hoặc kho schema nội bộ giúp theo dõi phiên bản, thay đổi và tương thích giữa các client. Khi review, cần xác định schema đang triển khai có khớp schema được phê duyệt không, field nào mới được thêm, field nào đã deprecated và operation nào được phép sử dụng.

Nếu schema được sinh từ code, cần đối chiếu code, cấu hình build và artifact triển khai. Nếu gateway hợp nhất nhiều subgraph, cần kiểm kê cả schema tổng hợp và schema của từng service để tránh bỏ sót quyền hoặc dữ liệu ở một miền phía sau.

## 6. Xác thực và phân quyền ở resolver

GraphQL thường có một endpoint nhưng nhiều resolver. Việc xác thực ở HTTP middleware có thể xác định caller, nhưng không tự quyết định caller được đọc hoặc thay đổi mọi object và field.

### 6.1. Xác thực

Xác thực xác định ai đang gọi API. Có thể dùng session, OAuth/OIDC access token, service identity hoặc mTLS tùy loại client. Cần kiểm tra chữ ký, issuer, audience, thời hạn và các thuộc tính token cần thiết. Không tin một giá trị `userId` hoặc `role` do client gửi trong argument.

Context thực thi thường mang danh tính đã xác thực và các dịch vụ cần dùng. Context phải được tạo từ middleware hoặc cơ chế tin cậy, không được ghi đè bằng dữ liệu tùy ý từ query. Nếu request hỗ trợ nhiều operation hoặc batch, cần bảo đảm context và danh tính được áp dụng nhất quán cho từng operation.

### 6.2. Phân quyền theo object

Object-level authorization kiểm tra caller có quyền truy cập đúng bản ghi hoặc tài nguyên được yêu cầu hay không. Ví dụ, người dùng chỉ được đọc đơn hàng thuộc tài khoản hoặc tenant của họ. Biết ID của đơn hàng không đồng nghĩa có quyền đọc đơn hàng đó.

Resolver nên lấy phạm vi tenant và danh tính từ context đã xác thực, sau đó áp dụng điều kiện quyền trong lớp nghiệp vụ hoặc truy vấn dữ liệu. Tránh tải object theo ID rồi trả về trước khi kiểm tra owner hoặc tenant.

### 6.3. Phân quyền theo field

Một object có thể chứa field có mức nhạy cảm khác nhau. Ví dụ `Customer` có thể có tên hiển thị, địa chỉ, thông tin liên hệ và dữ liệu nội bộ. Caller có thể được phép xem object nhưng không được phép đọc mọi field.

Hãy xác định field nhạy cảm và áp dụng policy phù hợp. Kiểm tra cả field được lồng qua quan hệ, alias và fragment. Không cho rằng quyền đọc một parent object tự động bao gồm quyền đọc mọi child object.

### 6.4. Phân quyền cho mutation

Mutation cần kiểm tra quyền trên hành động và object trước khi thực hiện thay đổi. Ngoài role, có thể cần điều kiện nghiệp vụ như trạng thái hiện tại, chủ sở hữu, tenant, hạn mức hoặc phê duyệt. Cần kiểm tra các đường gọi thay thế để bảo đảm cùng một hành động không thể được thực hiện qua mutation khác với chính sách yếu hơn.

### 6.5. Subscription authorization

Khi tạo subscription, xác minh caller được phép nhận loại sự kiện và phạm vi object tương ứng. Khi phát sự kiện, kiểm tra đối tượng người nhận và tenant; tránh broadcast một sự kiện chứa dữ liệu nhạy cảm đến mọi client đang kết nối. Xử lý thay đổi quyền, logout, token hết hạn và đóng kết nối.

## 7. Rủi ro từ query depth và độ phức tạp

GraphQL cho phép truy vấn object lồng nhau. Nếu schema có quan hệ đệ quy hoặc nhiều collection, một query có thể tạo ra lượng công việc rất lớn dù chỉ dùng một HTTP request.

Ví dụ, một truy vấn có thể đi từ user đến orders, từ mỗi order đến items, rồi từ mỗi item đến product và reviews. Nếu mỗi cấp trả nhiều bản ghi, số lượng resolver và thao tác dữ liệu có thể tăng nhanh.

### 7.1. Depth limit

Depth limit giới hạn số cấp lồng nhau của query. Nó giúp chặn một số truy vấn quá sâu, nhưng không đủ để giới hạn mọi chi phí. Một query nông vẫn có thể yêu cầu nhiều object ở một field có collection lớn.

### 7.2. Query cost hoặc complexity analysis

Cost analysis gán chi phí cho field hoặc operation, có thể dựa trên số lượng bản ghi, quan hệ lồng nhau, thao tác database hoặc lời gọi dịch vụ. Server tính tổng chi phí trước khi thực thi và từ chối query vượt ngưỡng.

Đối với field phân trang, cần có giới hạn `first`/`last` hoặc kích thước trang tối đa. Không nên cho phép client yêu cầu số lượng bản ghi tùy ý. Chi phí cần phản ánh thực tế resolver: một field gọi dịch vụ bên ngoài hoặc thực hiện truy vấn nặng nên có trọng số phù hợp.

### 7.3. Timeout và giới hạn tài nguyên

Đặt deadline cho request, giới hạn concurrency, số resolver hoặc lời gọi downstream, kích thước request và response. Hủy công việc khi client ngắt kết nối nếu runtime hỗ trợ. Giới hạn cần được áp dụng cả ở gateway lẫn service để tránh một đường gọi nội bộ bỏ qua chính sách ngoài.

### 7.4. Rate limit theo danh tính và chi phí

Rate limit chỉ theo IP có thể không phù hợp với client doanh nghiệp hoặc mạng NAT. Nên kết hợp IP, danh tính, API key, tenant và chi phí query. Một request GraphQL có thể đắt hơn request khác, vì vậy giới hạn theo số request đơn thuần có thể không phản ánh mức sử dụng tài nguyên thực tế.

## 8. Batching, alias và rủi ro khuếch đại

GraphQL có thể cho phép nhiều operation hoặc nhiều lần gọi field trong một request, tùy server và transport. Alias cho phép gọi cùng một field nhiều lần với các argument khác nhau; batching cho phép gửi nhiều operation trong một HTTP request ở một số triển khai.

Những tính năng này có ích cho hiệu năng, nhưng có thể làm tăng số thao tác được thực hiện trong một request, gây khó khăn cho rate limit nếu chỉ đếm HTTP request hoặc tạo nhiều lần thử xác thực trong một lượt.

Kiểm soát phù hợp gồm:

- Đặt giới hạn số operation trong một batch.
- Tính cost tổng hợp của toàn bộ operation và alias trong request.
- Áp dụng rate limit theo caller và theo chi phí thực thi.
- Giới hạn concurrency và số lần gọi resolver/downstream.
- Theo dõi mutation có thể được lặp lại hoặc gây tác động lớn.
- Tách quyền và kiểm tra nghiệp vụ cho từng operation trong batch.

Không phải mọi server GraphQL đều hỗ trợ batching hoặc xử lý alias giống nhau. Cần xác minh cấu hình runtime và transport thực tế, không suy luận từ đặc tả chung.

## 9. Các rủi ro API khác cần review

### 9.1. Injection và truy vấn dữ liệu

Resolver có thể gọi SQL, NoSQL, search engine, shell hoặc dịch vụ bên ngoài. Nếu argument được ghép trực tiếp vào câu lệnh hoặc truy vấn, có thể phát sinh injection. Dùng API truy vấn tham số hóa, validate input theo schema và quy tắc nghiệp vụ, đồng thời giới hạn quyền của tài khoản database hoặc service.

GraphQL type system giúp kiểm tra kiểu dữ liệu nhưng không thay thế kiểm tra giá trị, độ dài, phạm vi và quyền. Một argument có kiểu `ID` vẫn có thể trỏ đến object mà caller không được phép truy cập.

### 9.2. Error và thông tin nội bộ

Thông báo lỗi có thể tiết lộ stack trace, tên resolver, câu truy vấn, hostname, cấu trúc database hoặc dữ liệu nhạy cảm. Production nên trả lỗi đủ để client xử lý, còn chi tiết chẩn đoán được ghi trong log bảo vệ với correlation ID. Không ghi token, password hoặc dữ liệu cá nhân nguyên dạng vào log.

### 9.3. CORS và CSRF

CORS quyết định trình duyệt có cho JavaScript từ origin khác đọc response hay không; nó không thay thế xác thực hoặc phân quyền. Chỉ cho phép origin cần thiết và xử lý credentials rõ ràng.

Nếu API dùng cookie tự động được trình duyệt gửi kèm, cần đánh giá CSRF cho các thao tác thay đổi trạng thái. Áp dụng biện pháp phù hợp như SameSite, CSRF token hoặc kiểm tra Origin/Referer theo threat model. Không cho phép mutation qua GET; method và content type cần được xử lý nhất quán.

### 9.4. Upload và dữ liệu lớn

Nếu GraphQL hỗ trợ file upload hoặc nhận payload lớn, cần giới hạn kích thước, số file, loại nội dung, thời gian xử lý và quyền truy cập. Xử lý file trong vùng cách ly, kiểm tra nội dung theo nhu cầu và tránh lưu file theo tên hoặc path do client kiểm soát mà không xác thực.

### 9.5. Federation và subgraph

Trong kiến trúc federation, gateway hợp nhất schema từ nhiều subgraph. Một field có thể được resolve ở service khác và đi qua ranh giới mạng, danh tính hoặc tenant. Cần xác định gateway truyền danh tính và context thế nào, subgraph có tự xác thực caller hay tin hoàn toàn gateway, và quyền được thực thi nhất quán ở từng service.

Subgraph không nên được công khai trực tiếp nếu thiết kế yêu cầu chỉ gateway truy cập. Đồng thời, không nên chỉ dựa vào gateway để bảo vệ mọi service nếu subgraph có thể bị gọi qua một đường khác. Giới hạn mạng, service identity và kiểm tra quyền ở nơi xử lý dữ liệu giúp giảm rủi ro.

## 10. Kiểm soát và gia cố GraphQL endpoint

Một baseline bảo vệ GraphQL nên kết hợp nhiều lớp:

- **Endpoint exposure:** chỉ công khai endpoint cần thiết; tách public và internal API khi có lý do rõ ràng; bảo vệ gateway và subgraph.
- **Authentication:** xác minh session, token hoặc service identity; kiểm tra issuer, audience, thời hạn và trạng thái phiên.
- **Authorization:** kiểm tra quyền theo operation, object, field và tenant trong resolver hoặc lớp nghiệp vụ.
- **Schema governance:** review thay đổi schema, field nhạy cảm, operation mới và deprecation trước khi phát hành.
- **Introspection policy:** chỉ bật theo nhu cầu; giới hạn môi trường hoặc danh tính nếu schema không nên công khai rộng.
- **Query limits:** depth, cost, page size, timeout, request size, concurrency và resolver limits.
- **Batch controls:** giới hạn operation, alias và chi phí tổng của request.
- **Persisted/allowlisted queries:** với client phù hợp, chỉ chấp nhận operation đã đăng ký hoặc đã được phê duyệt; cần có quy trình cập nhật và ngoại lệ.
- **Input validation:** kiểm tra giá trị, độ dài, format, enum và quy tắc nghiệp vụ ở resolver/service.
- **Downstream least privilege:** database và service account chỉ có quyền cần thiết.
- **Transport security:** HTTPS, mTLS khi phù hợp, CORS và CSRF được cấu hình theo cách xác thực.
- **Error handling:** không tiết lộ stack trace hoặc dữ liệu nhạy cảm cho client.
- **Logging and monitoring:** ghi operation name, caller, tenant, cost, latency, lỗi và correlation ID; hạn chế log query variables có dữ liệu nhạy cảm.

Persisted query hoặc allowlist có thể giảm bề mặt operation được phép, đặc biệt với client do tổ chức kiểm soát. Nó không tự thay thế phân quyền: operation đã đăng ký vẫn cần kiểm tra caller và object. Với API cần hỗ trợ client linh hoạt, có thể kết hợp allowlist cho một số nhóm operation và query cost cho phần còn lại.

## 11. Kiểm thử GraphQL có kiểm soát

Kiểm thử cần có scope rõ ràng: endpoint, môi trường, schema/version, tài khoản thử nghiệm, operation được phép, giới hạn request và thời gian. Không thử trên subgraph hoặc nhà cung cấp bên ngoài nếu chưa được cấp phép.

Một quy trình kiểm tra an toàn:

1. **Xác nhận endpoint:** đối chiếu URL, hostname, môi trường và owner với inventory.
2. **Thu thập schema được phép:** dùng tài liệu nội bộ, schema registry hoặc introspection nếu được bật và nằm trong scope.
3. **Lập danh sách operation:** phân loại query, mutation, subscription và field nhạy cảm.
4. **Kiểm tra xác thực:** xác minh hành vi với request không có danh tính, token hết hạn và tài khoản thử nghiệm.
5. **Kiểm tra phân quyền:** dùng hai tài khoản hoặc tenant thử nghiệm để xác minh cách ly object, field và mutation.
6. **Kiểm tra giới hạn:** dùng query mẫu có cost đã biết và tăng dần trong giới hạn được phê duyệt; theo dõi latency, CPU và downstream.
7. **Kiểm tra lỗi và logging:** xác nhận response không tiết lộ stack trace, token hoặc dữ liệu ngoài phạm vi.
8. **Kiểm tra subscription/federation nếu có:** xác minh quyền nhận sự kiện và ranh giới giữa gateway với subgraph.
9. **Ghi nhận và retest:** lưu operation đã che biến nhạy cảm, kết quả, owner và cách xác minh sau khắc phục.

Không cần tạo query gây tải lớn để chứng minh thiếu giới hạn. Có thể xác minh cấu hình cost/depth, kiểm tra ở môi trường thử nghiệm hoặc dùng operation được thiết kế với chi phí tăng dần. Dừng khi chạm ngưỡng đã thống nhất hoặc có dấu hiệu ảnh hưởng dịch vụ.

## 12. Ghi nhận phát hiện và ưu tiên xử lý

Một phát hiện GraphQL nên nêu rõ endpoint, schema version, operation, field/resolver, danh tính thử nghiệm, điều kiện, bằng chứng và tác động. Phân biệt quan sát với kết luận: một field nhạy cảm xuất hiện trong schema chưa chứng minh ai cũng đọc được; cần xác minh quyền thực tế.

| Phát hiện | Tác động có thể có | Hướng khắc phục |
|---|---|---|
| Resolver trả object ngoài tenant | Lộ dữ liệu chéo tenant | Kiểm tra tenant và owner ở server/data layer |
| Field nhạy cảm thiếu policy | Lộ thông tin cá nhân hoặc nội bộ | Field-level authorization và giảm dữ liệu trả về |
| Query không giới hạn cost | Cạn tài nguyên hoặc tăng độ trễ | Cost analysis, depth/page limits và timeout |
| Batch không bị giới hạn | Khuếch đại request và thao tác | Giới hạn số operation và cost tổng |
| Mutation thiếu kiểm tra trạng thái | Thay đổi nghiệp vụ trái phép hoặc lặp | Kiểm tra quyền, trạng thái và idempotency |
| Subscription gửi sự kiện sai người nhận | Lộ dữ liệu thời gian thực | Kiểm tra quyền subscriber và recipient theo tenant |
| Error trả stack trace | Lộ thông tin nội bộ | Chuẩn hóa lỗi và log an toàn phía server |
| Subgraph truy cập trực tiếp ngoài dự kiến | Bỏ qua gateway policy | Giới hạn mạng, service identity và auth tại service |

Ưu tiên theo độ nhạy cảm dữ liệu, khả năng tiếp cận, quyền, mức độ khai thác, chi phí tài nguyên và phạm vi ảnh hưởng. Một lỗi authorization ở field dùng chung cho nhiều tenant thường cần ưu tiên cao hơn một lỗi mô tả tài liệu không nhạy cảm.

## 13. Ví dụ: bảo vệ GraphQL API của nền tảng thương mại điện tử

Giả sử ứng dụng có GraphQL endpoint công khai cho web và mobile. Schema có `Customer`, `Order`, `Product` và `PaymentMethod`. Orders service và Payments service là hai subgraph phía sau gateway.

Nhóm bảo mật xác định các yêu cầu:

- Khách hàng chỉ đọc đơn hàng thuộc tenant/tài khoản của mình.
- Field `PaymentMethod.lastFour` chỉ hiển thị cho chủ sở hữu hoặc vai trò được phép; dữ liệu thanh toán đầy đủ không được trả về.
- Mutation hủy đơn chỉ được thực hiện khi đơn ở trạng thái phù hợp và caller có quyền.
- Query phân trang có page size tối đa và cost được tính theo quan hệ lồng nhau.
- Subscription cập nhật đơn hàng chỉ gửi sự kiện đến subscriber có quyền.
- Gateway xác thực token, còn subgraph chỉ nhận traffic từ gateway và xác minh service identity theo kiến trúc.

Một query yêu cầu danh sách đơn hàng có thể hợp lệ về schema nhưng vẫn cần kiểm tra tenant trong resolver. Nếu client đổi ID trong argument, backend phải tiếp tục ràng buộc dữ liệu với caller. Nếu query yêu cầu thêm quan hệ items và products, cost analysis cần tính cả số lượng bản ghi và lời gọi downstream.

Khi review, nhóm dùng hai tenant thử nghiệm và các đơn hàng giả. Họ kiểm tra query đọc, mutation hủy đơn trên trạng thái thử nghiệm, giới hạn page size và subscription trong một phiên được kiểm soát. Kết quả được gắn với schema version và owner của từng subgraph. Sau khi sửa, nhóm xác minh lại cả gateway và service phía sau, không chỉ kiểm tra giao diện client.

## 14. Theo dõi thay đổi schema và endpoint

Schema GraphQL thay đổi khi thêm type, field, argument, mutation, subscription hoặc thay đổi resolver. Mỗi thay đổi có thể mở thêm dữ liệu, quyền hoặc chi phí thực thi.

Nên theo dõi:

- Endpoint hoặc subgraph mới được thêm.
- Field nhạy cảm, mutation hoặc subscription mới xuất hiện.
- Thay đổi nullability, argument, pagination hoặc quan hệ object.
- Field deprecated bị xóa hoặc vẫn được sử dụng bởi client cũ.
- Thay đổi resolver, data source, quyền database hoặc service identity.
- Thay đổi introspection, persisted query, depth/cost policy hoặc rate limit.
- Thay đổi federation composition, routing và quyền gọi giữa subgraph.
- Thay đổi cấu hình CORS, CSRF, WebSocket hoặc subscription transport.

Có thể đưa schema diff vào CI/CD để yêu cầu review khi thêm field hoặc operation nhạy cảm, kiểm tra tương thích với client và xác minh policy. Schema registry giúp biết phiên bản nào đang được triển khai; log và telemetry giúp biết operation nào thực sự được sử dụng.

Một số chỉ số hữu ích:

- Số endpoint/subgraph chưa có owner hoặc chưa được kiểm kê.
- Tỷ lệ resolver nhạy cảm có policy authorization được xác nhận.
- Số query bị từ chối do vượt cost, depth hoặc rate limit.
- Số operation hoặc field mới được phát hành mà chưa qua review bảo mật.
- Tỷ lệ mutation nhạy cảm có kiểm tra quyền và điều kiện nghiệp vụ.
- Số subscription hoặc kết nối dài hạn vượt ngưỡng.
- Số lỗi authorization, truy cập chéo tenant hoặc lỗi downstream bất thường.
- Thời gian từ khi schema thay đổi đến khi inventory và policy được cập nhật.

Log cần cân bằng khả năng điều tra và quyền riêng tư. Ghi operation name, caller ID đã được chuẩn hóa, tenant reference, cost và kết quả; tránh lưu toàn bộ query variables nếu có thể chứa thông tin cá nhân, token hoặc dữ liệu thanh toán.

## 15. Những hiểu lầm thường gặp

- **“Một endpoint nghĩa là một điểm rủi ro đơn giản.”** Một GraphQL endpoint có thể phơi lộ nhiều operation, resolver và data source.
- **“Tắt introspection là đã bảo vệ schema.”** Schema vẫn có thể được suy ra từ client hoặc tài liệu; quyền phải được kiểm tra trong resolver.
- **“Đã xác thực thì có thể đọc mọi field.”** Xác thực danh tính khác với phân quyền trên object, field và tenant.
- **“Depth limit là đủ chống query nặng.”** Query nông vẫn có thể yêu cầu nhiều bản ghi hoặc gọi resolver đắt; cần cost và page-size limits.
- **“Rate limit theo HTTP request là đủ.”** Một request có thể chứa nhiều operation, alias hoặc công việc downstream.
- **“Gateway đã xác thực nên subgraph không cần kiểm soát.”** Subgraph có thể có đường truy cập khác hoặc cần xác minh service identity và quyền tại nơi xử lý dữ liệu.
- **“Schema type bảo đảm input an toàn.”** Type checking không thay thế validation giá trị, giới hạn kích thước và quy tắc nghiệp vụ.
- **“Subscription chỉ là query chạy lâu.”** Subscription có kết nối kéo dài, phân phối sự kiện và yêu cầu quản lý quyền theo thời gian.
- **“Lỗi GraphQL luôn vô hại vì chỉ trả JSON.”** Error response có thể tiết lộ stack trace, schema, resolver và thông tin nội bộ.

## 16. Checklist GraphQL endpoint review

- [ ] Endpoint, hostname, transport, môi trường và owner đã được kiểm kê chưa?
- [ ] Schema version, root operation, type, field và resolver nhạy cảm đã được xác định chưa?
- [ ] Introspection và tài liệu schema có chính sách phù hợp với môi trường không?
- [ ] Authentication kiểm tra đúng issuer, audience, thời hạn và danh tính caller chưa?
- [ ] Authorization được áp dụng theo operation, object, field và tenant chưa?
- [ ] Mutation có kiểm tra quyền, trạng thái nghiệp vụ và idempotency phù hợp không?
- [ ] Subscription có xác minh subscriber và giới hạn recipient theo quyền không?
- [ ] Query depth, cost, page size, timeout, concurrency và request size đã được giới hạn chưa?
- [ ] Batch và alias có giới hạn số operation và cost tổng không?
- [ ] Resolver dùng truy vấn tham số hóa và downstream least privilege chưa?
- [ ] Error response có loại bỏ stack trace và dữ liệu nhạy cảm không?
- [ ] CORS, CSRF, upload và transport được cấu hình theo cách xác thực chưa?
- [ ] Federation gateway và subgraph có ranh giới mạng, service identity và authorization rõ ràng không?
- [ ] Log có đủ operation, caller, cost và correlation ID mà không lưu secret không?
- [ ] Schema diff, endpoint mới và policy thay đổi có được review trong CI/CD không?
- [ ] Kiểm thử đã dùng tài khoản/dữ liệu thử nghiệm và nằm trong scope được phê duyệt chưa?

## Kết luận

GraphQL endpoint có thể tập trung nhiều operation và luồng dữ liệu vào một điểm truy cập, nhưng bề mặt tấn công thực tế còn nằm trong schema, resolver, data source, subscription và các subgraph phía sau. Khi kiểm kê endpoint cùng schema, xác thực và phân quyền theo object/field/tenant, giới hạn chi phí truy vấn, kiểm soát batching và theo dõi thay đổi, đội ngũ có thể giảm nguy cơ lộ dữ liệu, lạm dụng chức năng và cạn tài nguyên trong API GraphQL.
