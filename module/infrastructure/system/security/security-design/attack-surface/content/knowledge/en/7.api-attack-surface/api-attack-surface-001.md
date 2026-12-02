# API inventory: kiểm kê giao diện lập trình ứng dụng

**API inventory** là danh mục có cấu trúc về các giao diện lập trình ứng dụng mà tổ chức cung cấp, sử dụng hoặc phụ thuộc vào. Danh mục ghi nhận API thuộc hệ thống nào, được truy cập qua địa chỉ và giao thức nào, có những operation nào, ai chịu trách nhiệm, danh tính nào được phép gọi, dữ liệu nào được trao đổi và phiên bản nào còn được hỗ trợ.

Trong quản lý bề mặt tấn công, API là điểm vào trực tiếp đến logic nghiệp vụ và dữ liệu. API có thể công khai cho khách hàng, dành riêng cho đối tác, chỉ dùng nội bộ hoặc được gọi bởi ứng dụng di động, frontend, workload và pipeline. Một endpoint không xuất hiện trên website vẫn có thể được gọi trực tiếp. Một API cũ có thể tiếp tục hoạt động sau khi giao diện người dùng đã chuyển sang phiên bản mới. Nếu chỉ kiểm kê website và máy chủ, tổ chức có thể bỏ sót các điểm vào này.

API inventory cần trả lời được: tổ chức có API nào; từng API gồm những operation nào; ai có thể gọi; dữ liệu và tài nguyên nào bị tác động; API được triển khai ở đâu; và ai chịu trách nhiệm duy trì hoặc ngừng nó. Danh mục tốt giúp phát hiện API không rõ chủ sở hữu, endpoint thử nghiệm công khai, phiên bản lỗi thời, quyền quá rộng và tích hợp bên thứ ba không còn cần thiết.

## API inventory bao gồm những gì?

Không nên xem API inventory chỉ là danh sách URL. Một API có thể có nhiều route, phương thức, operation, schema và cơ chế xác thực khác nhau. Mỗi operation có thể đọc hoặc thay đổi một loại tài nguyên khác nhau.

| Thành phần | Nội dung | Ví dụ |
|---|---|---|
| API product hoặc service | Nhóm API phục vụ một sản phẩm hoặc miền nghiệp vụ | Customer API, Order API, Identity API |
| API host và base path | Hostname, cổng, base URL và đường dẫn gốc | api.example.com/v1 |
| Endpoint / route | Đường dẫn nhận request | /orders/{orderId} |
| Operation | Tổ hợp phương thức hoặc hành động trên endpoint | GET order, PATCH order, cancel order |
| Giao thức và kiểu API | Cách client giao tiếp | REST/HTTP, GraphQL, gRPC, SOAP, WebSocket |
| Phiên bản | Phiên bản contract hoặc API đang được cung cấp | v1, v2, schema version |
| Authentication | Cách xác minh caller | OAuth 2.0, OIDC session, API key, mTLS |
| Authorization | Quyền cần có để gọi operation và truy cập tài nguyên | Scope orders.read, quyền trên order thuộc tenant |
| Request/response schema | Dữ liệu đầu vào, đầu ra và lỗi | JSON schema, GraphQL type, Protocol Buffers |
| Backend và phụ thuộc | Dịch vụ, database hoặc nhà cung cấp được gọi | Order service, payment provider |
| Chủ sở hữu và vòng đời | Nhóm chịu trách nhiệm, trạng thái và thời hạn hỗ trợ | Nhóm API Platform, active, deprecated |

Một endpoint có thể có nhiều operation. Ví dụ, đường dẫn /orders/{orderId} có thể hỗ trợ GET để đọc, PATCH để cập nhật và DELETE để xóa hoặc hủy. Mỗi operation có quyền, dữ liệu, tác động và kiểm soát khác nhau. Vì vậy, inventory nên ghi nhận ở mức operation khi các quyền hoặc hành vi không giống nhau.

## Phân loại API theo giao thức và cách sử dụng

Các loại API khác nhau có hình thức khám phá và kiểm soát riêng.

| Loại API | Đặc điểm | Nội dung cần kiểm kê |
|---|---|---|
| REST / HTTP | Tài nguyên được truy cập qua path và HTTP method | Host, route, method, query/path parameter, request/response, status và auth |
| GraphQL | Client gửi query hoặc mutation đến một endpoint, thường là một route chung | Schema, query, mutation, field, resolver, quyền ở cấp object/field và giới hạn độ phức tạp |
| gRPC | Gọi method trên service qua HTTP/2, thường dùng Protocol Buffers | Service, RPC method, message type, reflection, interceptor, mTLS và quyền method |
| SOAP | Trao đổi message XML, thường mô tả bằng WSDL | Service, operation, binding, schema, endpoint và chính sách xác thực |
| WebSocket | Kết nối lâu dài, hai chiều sau bước handshake | URL, handshake, origin, xác thực lúc kết nối, loại message và quyền theo message |
| Webhook | Một hệ thống gửi HTTP request đến endpoint của hệ thống khác khi có sự kiện | Nguồn gửi, chữ ký, secret tham chiếu, loại sự kiện, retry, chống replay và đích nhận |
| API nội bộ và service-to-service | Giao tiếp giữa workload hoặc dịch vụ | Caller identity, service discovery, network path, quyền workload và dữ liệu |
| API bất đồng bộ / event-driven | Giao tiếp qua message broker hoặc event channel | Topic, queue, producer, consumer, schema, quyền publish/subscribe và retention |

Không phải mọi giao diện đều có dạng URL REST. GraphQL có thể gom nhiều chức năng vào một endpoint; gRPC định danh operation bằng service và method; WebSocket trao đổi nhiều loại message trong một kết nối; webhook là điểm nhận request từ hệ thống bên ngoài. Inventory cần mô tả đúng giao diện và hành vi thực tế của từng loại.

## Phân biệt API inventory, API specification và API gateway

Ba thành phần này thường được dùng cùng nhau nhưng không thay thế nhau:

| Thành phần | Vai trò | Giới hạn |
|---|---|---|
| API inventory | Danh mục quản trị toàn bộ API, operation, chủ sở hữu, mức phơi lộ, dữ liệu, quyền và vòng đời | Cần tổng hợp và đối soát từ nhiều nguồn |
| API specification | Mô tả contract kỹ thuật, chẳng hạn OpenAPI, GraphQL schema, Protobuf hoặc WSDL | Có thể lỗi thời, thiếu endpoint nội bộ hoặc khác trạng thái đang chạy |
| API gateway | Điểm quản lý lưu lượng, xác thực, định tuyến, quota và log cho các API đi qua gateway | Không nhất thiết quan sát mọi API nội bộ, endpoint trực tiếp hoặc giao tiếp ngoài gateway |

Một file OpenAPI có thể mô tả đầy đủ contract của một API nhưng không cho biết ai là chủ sở hữu nghiệp vụ, API có còn được sử dụng hay không, dữ liệu có nhạy cảm không hoặc API có đang được triển khai ngoài gateway không. Ngược lại, gateway có thể ghi nhận lưu lượng thực tế nhưng không thể hiện đầy đủ các operation chưa được gọi trong thời gian quan sát.

Inventory nên liên kết tới specification và gateway configuration, đồng thời ghi nguồn, thời điểm và trạng thái xác minh của từng thông tin.

## Vì sao API là một phần quan trọng của attack surface?

API thường thực hiện thao tác trực tiếp trên tài nguyên và dữ liệu. Một lỗi ở API có thể tác động đến nhiều người dùng hoặc hệ thống tích hợp mà không cần truy cập giao diện web.

Các tình huống thường cần xem xét:

- **API không được kiểm kê:** endpoint do nhóm phát triển tạo riêng, API thử nghiệm hoặc API nội bộ bị công khai ngoài dự kiến.
- **Shadow API:** API đang hoạt động nhưng không xuất hiện trong danh mục hoặc quy trình quản trị chính thức.
- **Zombie API:** phiên bản hoặc endpoint cũ vẫn hoạt động sau khi sản phẩm đã chuyển sang API mới.
- **Phân quyền theo đối tượng không đầy đủ:** caller có thể truy cập bản ghi của người dùng hoặc tenant khác bằng cách thay ID.
- **Phân quyền theo chức năng không đầy đủ:** người dùng có thể gọi operation quản trị dù giao diện không hiển thị chức năng đó.
- **Lộ dữ liệu quá mức:** response trả về nhiều trường hơn nhu cầu hoặc chứa dữ liệu nội bộ.
- **Xác thực yếu hoặc credential tồn tại lâu:** API key dùng chung, token có scope rộng hoặc secret không rõ chủ sở hữu.
- **Giới hạn tài nguyên không phù hợp:** truy vấn lớn, phân trang không giới hạn, batch operation hoặc GraphQL query phức tạp gây tiêu thụ tài nguyên.
- **Webhook không được xác minh:** request giả mạo hoặc bị phát lại có thể kích hoạt xử lý nghiệp vụ.
- **API bên thứ ba có quyền rộng:** tích hợp có thể đọc hoặc thay đổi dữ liệu vượt quá mục đích ban đầu.

Một API có thể được thiết kế đúng nhưng vẫn là tài sản quan trọng cần bảo vệ. Việc phát hiện API không đồng nghĩa phát hiện lỗ hổng; cần xác minh quyền, dữ liệu, cấu hình, mức tiếp cận và mục đích nghiệp vụ.

## Nguồn dữ liệu để khám phá API

Không có một nguồn duy nhất phản ánh đầy đủ API trong toàn bộ tổ chức. Kết hợp nguồn khai báo, nguồn cấu hình và nguồn quan sát để tìm cả API dự kiến lẫn API đang hoạt động.

| Nguồn | Dữ liệu có thể thu thập | Giới hạn cần lưu ý |
|---|---|---|
| API catalog / developer portal | API được công bố, mô tả, owner và tài liệu | Có thể thiếu API nội bộ hoặc API được tạo ngoài quy trình |
| OpenAPI / Swagger | Host, path, method, parameter, schema, security scheme | Specification có thể cũ hoặc không khớp runtime |
| GraphQL schema | Type, query, mutation, field và quan hệ | Không cho biết chắc mọi field đang được triển khai hoặc ai có quyền |
| Protobuf / gRPC definition | Service, RPC method và message | Có thể không bao gồm service nội bộ hoặc reflection bị tắt |
| WSDL / SOAP contract | Service và operation SOAP | Cần đối chiếu endpoint đang hoạt động |
| API gateway / ingress | Route, upstream, policy, auth và lưu lượng | Có thể bỏ sót traffic đi thẳng đến backend |
| Source code và repository | Route, controller, router, resolver, handler và middleware | Code chưa chắc đã được triển khai; cần liên kết với build và môi trường |
| Service mesh / service discovery | Giao tiếp service-to-service và workload | Phạm vi quan sát phụ thuộc nền tảng và cấu hình |
| DNS, TLS và cloud inventory | Hostname, load balancer, API endpoint và tài nguyên đích | Không thể hiện đầy đủ operation và quyền |
| Log và telemetry | Request thực tế, caller, method, status, latency và lỗi | Chỉ phản ánh thời gian quan sát; có thể thiếu traffic hiếm |
| Client application | Endpoint được frontend, mobile app hoặc SDK gọi | Có thể chứa endpoint cũ hoặc môi trường khác |
| Hồ sơ đối tác và nhà cung cấp | API tích hợp, quyền, dữ liệu trao đổi và đầu mối | Cần đối chiếu với cấu hình kỹ thuật hiện hành |

Nguồn thụ động như API spec, cấu hình gateway, repository và log thường là điểm bắt đầu phù hợp. Việc kiểm tra chủ động cần giới hạn ở endpoint, môi trường và tài khoản đã được phê duyệt.

## Thiết kế bản ghi API inventory

Một bản ghi nên đủ chi tiết để trả lời API làm gì, ai gọi được, dữ liệu nào đi qua và ai chịu trách nhiệm.

| Trường | Nội dung cần ghi |
|---|---|
| API ID | Định danh ổn định trong inventory |
| Tên API / service | Tên sản phẩm hoặc miền nghiệp vụ |
| API type | REST, GraphQL, gRPC, SOAP, WebSocket, webhook hoặc async |
| Host / base URL | Hostname, port, base path và môi trường |
| Endpoint / operation | Path và method, GraphQL operation/field, gRPC method hoặc event |
| Version | Contract version, route version hoặc schema version |
| Exposure | Public, partner, internal, management hoặc restricted |
| Owner | Nhóm nghiệp vụ, nhóm kỹ thuật và đầu mối vận hành |
| Consumer / caller | Frontend, mobile app, partner, service account hoặc workload |
| Authentication | OAuth/OIDC, API key, mTLS, session, workload identity hoặc cơ chế khác |
| Authorization | Role, scope, policy, object/tenant rule và quyền theo operation |
| Data classification | Loại dữ liệu nhận/trả, mức nhạy cảm và mục đích xử lý |
| Request/response contract | Schema, content type, parameter, response và error model |
| Backend / dependency | Service, database, queue, storage hoặc provider được gọi |
| Rate limit / quota | Giới hạn theo caller, operation hoặc tài nguyên |
| Logging / monitoring | Audit event, metric, trace và cảnh báo |
| Lifecycle status | Proposed, active, deprecated, sunset hoặc retired |
| Source / evidence | Specification, gateway, code, log, owner confirmation |
| Last verified | Thời điểm xác minh gần nhất và độ tin cậy |

Không phải mọi API type đều sử dụng tất cả các trường giống nhau. Với webhook, cần ghi nguồn gửi, loại sự kiện và cơ chế xác minh chữ ký. Với GraphQL, cần ghi query/mutation và quyền theo field hoặc resolver. Với gRPC, cần ghi service/method và message schema. Giữ một bộ trường chung để tìm kiếm, sau đó bổ sung trường riêng theo loại API.

### Phân biệt API, endpoint và operation

- **API** là giao diện hoặc nhóm contract phục vụ một mục đích nghiệp vụ hay kỹ thuật.
- **Endpoint** là địa chỉ hoặc route nơi client gửi yêu cầu.
- **Operation** là hành động cụ thể được thực hiện trên endpoint hoặc service.

Ví dụ, Order API có thể cung cấp endpoint /orders/{orderId} với operation GET để đọc và PATCH để cập nhật. GET có thể chỉ trả thông tin đơn hàng; PATCH có thể thay đổi trạng thái hoặc địa chỉ giao hàng. Hai operation cần đánh giá quyền, validation, audit và tác động riêng.

Với GraphQL, một endpoint /graphql có thể phục vụ nhiều query và mutation. Vì thế, đếm endpoint đơn thuần sẽ đánh giá thấp số lượng chức năng. Cần ghi nhận schema, operation quan trọng, resolver và quy tắc phân quyền ở cấp field/object.

## Quy trình xây dựng và duy trì API inventory

### 1. Xác định phạm vi

Ghi rõ sản phẩm, tổ chức, môi trường, tài khoản cloud, domain, network, đối tác và loại giao thức thuộc phạm vi. Xác định API public, partner, internal, management và API do bên thứ ba quản lý. Ghi rõ tài sản ngoài phạm vi cùng lý do và người chịu trách nhiệm xác nhận.

Không suy rộng quyền kiểm tra từ hostname hoặc IP dùng chung. Một API được gọi qua CDN hoặc nền tảng của nhà cung cấp có thể nằm trên hạ tầng nhiều khách hàng; cần xác minh quyền sở hữu và phạm vi trước khi kiểm tra chủ động.

### 2. Thu thập từ specification và cấu hình

Tập hợp OpenAPI, GraphQL schema, Protobuf, WSDL, gateway route, ingress rule, service mesh configuration và source route. Ghi phiên bản, môi trường, nguồn và ngày cập nhật. Đối chiếu file specification với cấu hình triển khai để xác định contract nào đang được sử dụng.

### 3. Thu thập từ lưu lượng và client

Dùng log, tracing, API analytics, frontend, mobile app và SDK để tìm các API đang được gọi. Chỉ thu thập metadata cần thiết như route, method, caller, status, thời điểm và môi trường; tránh sao chép token hoặc payload chứa dữ liệu nhạy cảm vào inventory.

Lưu lượng thực tế giúp phát hiện endpoint không có trong spec. Tuy nhiên, endpoint không xuất hiện trong log không có nghĩa endpoint không tồn tại; có thể nó chỉ được gọi theo mùa vụ, bởi tác vụ nền hoặc trong tình huống hiếm.

### 4. Chuẩn hóa và hợp nhất

Chuẩn hóa hostname, base path, method, version, API type, môi trường và định danh service. Liên kết các nguồn theo API ID, service ID, gateway route, repository và backend. Giữ lại nguồn gốc và thời điểm của từng trường.

Không hợp nhất hai API chỉ vì có cùng path hoặc tên. Chúng có thể thuộc tenant, môi trường, phiên bản hoặc hệ thống khác nhau. Khi dữ liệu mâu thuẫn, ghi trạng thái chờ xác minh và dùng nguồn có thẩm quyền cho từng thuộc tính.

### 5. Gắn owner, consumer và mục đích

Mỗi API cần có nhóm chịu trách nhiệm kỹ thuật và đầu mối nghiệp vụ. Ghi những ứng dụng, đối tác hoặc workload đang gọi API; mục đích; loại dữ liệu trao đổi; hợp đồng hoặc thỏa thuận liên quan; và đầu mối liên hệ khi có sự cố.

API không có owner hoặc không rõ consumer cần được đưa vào danh sách xác minh. Không xóa API chỉ vì không nhận diện được; có thể có tác vụ định kỳ hoặc đối tác hợp lệ đang phụ thuộc.

### 6. Ghi nhận xác thực, phân quyền và dữ liệu

Xác định caller được nhận diện bằng cách nào, token hoặc certificate được phát hành bởi ai, scope/role nào cần thiết và backend kiểm tra quyền ra sao. Ghi dữ liệu đầu vào, đầu ra, loại dữ liệu nhạy cảm, backend và luồng dữ liệu qua các ranh giới tin cậy.

Đặc biệt kiểm tra quyền trên từng đối tượng và tenant. API có thể xác thực caller đúng nhưng vẫn cho phép đọc nhầm bản ghi nếu chỉ dựa vào ID do client cung cấp.

### 7. Đánh giá trạng thái và vòng đời

Phân loại API đang hoạt động, mới đề xuất, deprecated, chuẩn bị sunset hoặc đã retired. Ghi phiên bản được hỗ trợ, thời hạn ngừng, consumer còn phụ thuộc và cách chuyển đổi. Kiểm tra endpoint cũ còn được route, DNS, gateway hoặc backend công bố không.

### 8. Xác minh và cập nhật liên tục

Đối chiếu inventory với cấu hình runtime, log, owner và consumer. Cập nhật khi thêm endpoint, thay schema, đổi quyền, thêm đối tác, chuyển backend hoặc ngừng phiên bản. Định kỳ báo cáo API không có owner, API không xuất hiện trong spec, API cũ còn hoạt động và API có dữ liệu nhạy cảm nhưng thiếu kiểm soát.

## Sơ đồ quan hệ API và tài sản

API là điểm kết nối giữa client, danh tính, dịch vụ và dữ liệu. Nên biểu diễn quan hệ này để hiểu đường đi của request và tác động nếu một thành phần bị xâm phạm.

~~~mermaid
flowchart LR
    WEB[Web frontend] --> GW[API gateway]
    MOBILE[Mobile app] --> GW
    PARTNER[Partner system] -->|Webhook / API| GW
    GW --> AUTH[Identity / policy check]
    AUTH --> ORDER[Order API]
    AUTH --> USER[Customer API]
    ORDER --> DB[(Order database)]
    USER --> PII[(Customer data)]
    ORDER --> PAY[Payment provider]
    INTERNAL[Internal workload] -->|Service identity| GW
    GW --> LOG[API logs / traces]
~~~

Với mỗi quan hệ, nên ghi nguồn, đích, caller identity, giao thức, quyền, dữ liệu, nguồn bằng chứng và thời điểm xác minh. Ví dụ, quan hệ Partner system gọi Order API cần thể hiện partner identity, scope, endpoint được phép, dữ liệu trao đổi và cơ chế xác minh request.

## Ví dụ: inventory cho Order API

Một nền tảng thương mại điện tử có API phục vụ website, ứng dụng di động và đối tác vận chuyển. Order API hỗ trợ đọc đơn, cập nhật địa chỉ giao hàng và hủy đơn.

| API / operation | Caller | Quyền cần có | Dữ liệu / tác động | Câu hỏi cần xác minh |
|---|---|---|---|---|
| GET /orders | Web, mobile | orders.read | Danh sách đơn của caller | Có lọc theo customer và tenant ở backend không? |
| GET /orders/{orderId} | Web, mobile | orders.read + quyền trên order | Chi tiết đơn và địa chỉ | Có kiểm tra caller sở hữu hoặc được ủy quyền cho order không? |
| PATCH /orders/{orderId} | Web, mobile | orders.update + điều kiện nghiệp vụ | Thay đổi thông tin đơn | Có giới hạn trường được sửa và trạng thái hợp lệ không? |
| POST /orders/{orderId}/cancel | Web, mobile | orders.cancel | Hủy đơn, có thể tác động thanh toán và vận chuyển | Có kiểm tra trạng thái, chống gửi lặp và ghi audit không? |
| POST /partner/shipping-events | Đối tác vận chuyển | Partner identity và quyền sự kiện | Cập nhật trạng thái giao hàng | Có xác minh chữ ký, nguồn gửi và chống replay không? |

Inventory không chỉ ghi các path. Nó liên kết từng operation với caller, quyền, dữ liệu, tác động nghiệp vụ và backend. Khi phát hiện một API không có trong specification, nhóm có thể xác minh liệu đó là endpoint hợp lệ, endpoint cũ hay API phát sinh ngoài quy trình.

## Kiểm soát bảo mật cần phản ánh trong inventory

### Authentication và credential

Ghi rõ API dùng OAuth/OIDC, mTLS, API key, session hay workload identity. Với token, ghi issuer, audience, scope, thời hạn và cơ chế thu hồi. Với API key hoặc certificate, ghi chủ sở hữu, nơi lưu, phạm vi và lịch luân chuyển; không lưu giá trị bí mật trong inventory.

Ưu tiên danh tính riêng cho từng consumer và credential có phạm vi, thời hạn phù hợp. Tránh dùng một API key chung cho nhiều ứng dụng hoặc đối tác vì khó truy vết và thu hồi riêng lẻ.

### Authorization ở cấp operation và object

Xác minh quyền cho từng operation, object và tenant. Không dựa vào việc endpoint đã yêu cầu đăng nhập. API cần kiểm tra caller có quyền trên đúng tài nguyên và đúng hành động hay không. Quyền nên được áp dụng ở backend hoặc lớp policy tin cậy, không phụ thuộc vào client.

### Validation và schema

Ghi nhận schema đầu vào, kiểu dữ liệu, giới hạn kích thước, định dạng, trường bắt buộc và quy tắc nghiệp vụ. Kiểm tra dữ liệu đầu vào ở server; không tin dữ liệu chỉ vì client đã kiểm tra. Response nên chỉ chứa trường cần thiết cho consumer.

### Rate limit và kiểm soát tài nguyên

Xác định quota theo consumer, user, IP, operation hoặc tài nguyên. Với GraphQL, cân nhắc giới hạn độ sâu, độ phức tạp, alias, batch và pagination. Với endpoint tìm kiếm hoặc xuất dữ liệu, giới hạn kích thước và thời gian xử lý phù hợp.

### Webhook và message integrity

Ghi nguồn gửi, cơ chế xác minh chữ ký hoặc chứng thư, timestamp, nonce/event ID, chính sách retry và chống xử lý lặp. Không chỉ dựa vào địa chỉ IP nguồn nếu nền tảng cung cấp cơ chế xác minh mật mã đáng tin cậy. Xác minh trạng thái nghiệp vụ trước khi áp dụng sự kiện.

### Logging và monitoring

Theo dõi caller, operation, kết quả, thời điểm, request ID, lỗi xác thực/phân quyền, quota và hành động thay đổi dữ liệu. Tránh ghi token, API key, mật khẩu hoặc payload nhạy cảm nguyên văn. Log cần đủ ngữ cảnh để truy vết nhưng phải tuân theo chính sách bảo vệ dữ liệu.

### Transport và network exposure

Ghi nhận TLS, mTLS nếu có, public/private exposure, ingress/egress, gateway, allowlist và kết nối giữa các vùng. API nội bộ vẫn cần xác thực và phân quyền; vị trí trong mạng riêng không tự chứng minh caller đáng tin cậy.

## Shadow API, zombie API và quản lý phiên bản

**Shadow API** là API đang được sử dụng hoặc triển khai nhưng chưa được quản lý trong inventory chính thức. Nó có thể xuất hiện khi nhóm sản phẩm tự tạo endpoint, một dịch vụ triển khai trực tiếp không qua gateway hoặc tài liệu không được cập nhật.

**Zombie API** là API hoặc phiên bản cũ vẫn còn hoạt động sau khi không còn được dự kiến sử dụng. API này có thể thiếu kiểm soát mới, dùng schema cũ hoặc tiếp tục trả dữ liệu cho client đã lỗi thời.

Để quản lý:

1. Đối chiếu API specification với gateway, ingress, source code và log runtime.
2. Xác định API nào đang hoạt động nhưng không có trong catalog.
3. Xác định phiên bản cũ không còn consumer hợp lệ nhưng vẫn được route.
4. Liên hệ owner và consumer để xác minh phụ thuộc, thời hạn chuyển đổi và tác động.
5. Đặt lịch deprecated/sunset rõ ràng, thông báo consumer và theo dõi việc chuyển đổi.
6. Sau khi ngừng, thu hồi credential, route, DNS, policy và tài nguyên liên quan; xác minh endpoint không còn được phục vụ.

Không xóa một API chỉ vì log không ghi nhận request trong thời gian ngắn. Consumer có thể chạy theo chu kỳ dài, chỉ hoạt động khi có sự kiện hoặc nằm ở đối tác. Cần xác minh với owner trước khi ngừng.

## Ưu tiên rủi ro API

Khi inventory có nhiều API, ưu tiên theo mức phơi lộ, quyền, dữ liệu và tác động:

- API công khai hoặc dành cho đối tác xử lý dữ liệu nhạy cảm.
- Operation có thể thay đổi quyền, thanh toán, trạng thái giao dịch hoặc cấu hình.
- API quản trị, API cấp credential hoặc API triển khai.
- API có quyền truy cập chéo tenant hoặc truy cập nhiều loại tài nguyên.
- API cũ, shadow API, zombie API hoặc API không có owner.
- Webhook có thể kích hoạt tác vụ nghiệp vụ nhưng thiếu xác minh nguồn hoặc chống replay.
- GraphQL hoặc API tìm kiếm có khả năng tạo truy vấn tốn tài nguyên.
- API có token scope rộng, credential dùng chung hoặc thiếu giới hạn caller.

Đánh giá cả khả năng tiếp cận, mức nhạy dữ liệu, quyền hiệu lực, độ quan trọng nghiệp vụ, kiểm soát hiện tại và độ tin cậy của bằng chứng. API nội bộ có thể có mức rủi ro cao nếu workload gọi nó có quyền rộng hoặc nếu API có thể thay đổi dữ liệu trọng yếu.

| Mức ưu tiên | Dấu hiệu gợi ý | Hành động |
|---|---|---|
| Khẩn cấp | API có dấu hiệu bị lạm dụng hoặc lộ dữ liệu; operation có thể gây tác động lớn | Kích hoạt quy trình ứng phó, giới hạn truy cập và bảo toàn bằng chứng |
| Cao | Public/partner API xử lý dữ liệu nhạy cảm, quyền rộng hoặc thiếu kiểm soát quan trọng | Gán owner, xác minh quyền và lập kế hoạch khắc phục ưu tiên |
| Trung bình | API có thiếu sót trong schema, quota, logging hoặc vòng đời nhưng phạm vi tác động hạn chế | Đưa vào kế hoạch cải thiện có thời hạn |
| Thấp | API có mục đích rõ, quyền giới hạn, kiểm soát và giám sát phù hợp | Duy trì theo dõi và rà soát theo chu kỳ |

Các mức này là khung tham khảo. Tổ chức cần quy định tiêu chí, thời hạn xử lý và người có quyền chấp nhận rủi ro.

## Kiểm thử API trong phạm vi được phép

Trước khi kiểm thử, xác nhận danh sách host, base path, phiên bản, operation, tài khoản, vai trò, dữ liệu thử nghiệm, giới hạn tải và thời gian. Với API của đối tác hoặc nhà cung cấp, cần có phê duyệt tương ứng. Không dùng credential thật ngoài phạm vi hoặc thử truy cập dữ liệu của người dùng khác.

Một vòng kiểm tra có thể gồm:

- Đối chiếu endpoint và operation đang hoạt động với inventory và specification.
- Xác minh request không có danh tính hoặc có token không hợp lệ bị từ chối.
- Dùng các tài khoản và đối tượng thử nghiệm để kiểm tra quyền theo chức năng, object và tenant.
- Kiểm tra schema, kiểu dữ liệu, trường dư thừa và response có trả dữ liệu quá mức không.
- Xác minh rate limit, pagination, giới hạn batch và cách xử lý lỗi.
- Với webhook, xác minh chữ ký, timestamp, event ID và hành vi khi nhận sự kiện lặp.
- Kiểm tra log có ghi nhận caller và hành động mà không lưu secret hoặc payload nhạy cảm không.
- Ghi kết quả, bằng chứng, phạm vi chưa kiểm tra và owner xử lý.

Chỉ dùng phương thức và dữ liệu nằm trong phạm vi. Không thực hiện fuzzing, tải lớn, khai thác hoặc thay đổi dữ liệu production nếu chưa được phê duyệt riêng.

## Duy trì API inventory theo thay đổi

API thay đổi khi thêm chức năng, đổi schema, chuyển backend, thay consumer hoặc ngừng phiên bản. Nên cập nhật inventory khi:

- Có API product, host, route, method, GraphQL field, gRPC method hoặc webhook mới.
- Thay đổi authentication, scope, role, policy hoặc certificate.
- Thêm dữ liệu nhạy cảm, thay đổi response schema hoặc quyền trên object.
- Thêm consumer, đối tác hoặc workload mới.
- Chuyển gateway, ingress, backend, cloud account hoặc network zone.
- Đánh dấu deprecated, sunset hoặc retired cho một phiên bản.
- Phát hiện endpoint trong log hoặc runtime nhưng không có trong catalog.

Có thể tích hợp API inventory vào thiết kế API, pull request, CI validation, API gateway registration và quy trình release. Mỗi thay đổi cần owner xác nhận contract, quyền, dữ liệu, consumer và kế hoạch tương thích. Định kỳ đối soát spec, gateway, runtime và danh mục để phát hiện drift.

Các chỉ số hữu ích gồm số API và operation đã xác minh, tỷ lệ API có owner, tỷ lệ API có specification cập nhật, số API không qua gateway, số shadow/zombie API, số phiên bản quá hạn hỗ trợ, số API có dữ liệu nhạy cảm chưa được phân loại và thời gian xử lý phát hiện không có owner.

## Những nhầm lẫn thường gặp

- **API inventory chỉ cần liệt kê URL.** Cần ghi operation, quyền, caller, dữ liệu, backend và vòng đời.
- **OpenAPI là inventory đầy đủ.** Specification có thể cũ hoặc bỏ sót API nội bộ, webhook, GraphQL và traffic ngoài gateway.
- **API sau firewall là an toàn.** API nội bộ vẫn cần xác thực, phân quyền, validation và giám sát.
- **Có token nghĩa là được phép truy cập mọi object.** Token xác minh hoặc mô tả quyền ở một phạm vi; backend vẫn phải kiểm tra quyền trên tài nguyên cụ thể.
- **Một endpoint tương đương một chức năng.** Một endpoint REST có thể có nhiều method; GraphQL có thể có nhiều operation trên một route.
- **Không có request trong log nghĩa là API không dùng.** Tác vụ hiếm, lịch chạy dài hoặc consumer đối tác có thể không xuất hiện trong cửa sổ quan sát.
- **API cũ tự ngừng khi frontend chuyển phiên bản.** Backend có thể tiếp tục phục vụ route và credential cũ.
- **API key có thể dùng chung nếu chỉ nội bộ.** Dùng chung làm khó truy vết, giới hạn quyền và thu hồi khi một consumer bị xâm phạm.
- **Kiểm thử API chỉ cần kiểm tra status code.** Cần xem quyền, dữ liệu, tác động nghiệp vụ, schema, quota và bằng chứng.

## Tự kiểm tra

1. Phân biệt API, endpoint và operation. Vì sao cần kiểm kê ở mức operation?
2. Vì sao API specification và API gateway không đủ để thay thế inventory?
3. Những nguồn nào giúp phát hiện API đang hoạt động nhưng không có trong catalog?
4. Shadow API và zombie API khác nhau như thế nào?
5. Cần kiểm soát gì đối với API nhận webhook từ đối tác?
6. Vì sao API nội bộ vẫn cần xác thực và phân quyền theo object/tenant?
7. Những thay đổi nào cần kích hoạt cập nhật API inventory?

## Kết luận

API inventory là danh mục quản trị các API, endpoint và operation cùng chủ sở hữu, consumer, giao thức, phiên bản, quyền, dữ liệu và phụ thuộc. Để phản ánh đúng bề mặt tấn công, cần kết hợp specification, gateway, source code, log, client và cấu hình runtime; sau đó chuẩn hóa, xác minh, phân loại mức phơi lộ và duy trì vòng đời. Khi từng operation được nối với caller, quyền và dữ liệu, tổ chức có thể phát hiện shadow/zombie API, giảm quyền dư thừa, ưu tiên kiểm thử có phạm vi và kiểm soát thay đổi tốt hơn.
