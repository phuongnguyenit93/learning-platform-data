# Application enumeration (liệt kê và lập bản đồ ứng dụng)

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích mục tiêu và giới hạn của application enumeration trong xác minh bề mặt tấn công.
- Lập danh sách host, virtual host, trang, route, API, method, tham số và chức năng ứng dụng.
- Kết hợp dữ liệu từ trình duyệt, proxy kiểm thử, tài liệu API, JavaScript, DNS, chứng thư và cấu hình được cấp quyền.
- Xác định các luồng authentication, session, authorization, upload, download, webhook và chức năng quản trị.
- Phân biệt endpoint đang hoạt động, endpoint cũ, endpoint ẩn, endpoint trùng và endpoint chưa xác minh.
- Nối endpoint với owner, service, dữ liệu, identity, dependency và trust boundary.
- Thu thập bằng chứng có thể truy vết, đánh giá khoảng trống và cập nhật inventory an toàn.

## 1. Application enumeration là gì?

Application enumeration là quá trình khám phá và lập danh mục có cấu trúc về các thành phần mà một ứng dụng công bố hoặc sử dụng. Phạm vi có thể gồm domain, subdomain, virtual host, trang, route, API endpoint, HTTP method, tham số, biểu mẫu, chức năng, luồng xác thực, giao diện quản trị, file tĩnh, websocket, webhook và các dịch vụ phụ thuộc.

Mục tiêu là trả lời ứng dụng có những điểm tương tác nào, chúng được sử dụng bởi ai, nhận loại dữ liệu gì, yêu cầu quyền nào và kết nối tới thành phần nào. Kết quả enumeration giúp xây dựng bản đồ bề mặt ứng dụng để review thiết kế, kiểm thử có phạm vi, quản lý lỗ hổng và theo dõi thay đổi.

Trong module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, application enumeration kết nối inventory tài sản với điểm vào, luồng dữ liệu, ranh giới tin cậy và attack path. Một ứng dụng có thể có nhiều host, nhiều phiên bản API, endpoint cũ, route chỉ xuất hiện trong JavaScript hoặc chức năng quản trị không được ghi trong tài liệu. Nếu chỉ xem trang chủ, phần lớn bề mặt tương tác có thể bị bỏ sót.

Enumeration không đồng nghĩa với khai thác. Đây là hoạt động thu thập và xác minh cấu trúc trong phạm vi được phép. Mọi request chủ động phải tuân thủ ủy quyền, Rules of Engagement, giới hạn tốc độ và quy tắc xử lý dữ liệu.

## 2. Enumeration trả lời những câu hỏi nào?

- Ứng dụng được công bố trên những domain, subdomain, host và environment nào?
- Những trang, route, API version và method nào đang tồn tại?
- Endpoint nhận dữ liệu qua path, query, header, cookie, body, file hoặc message nào?
- Chức năng nào yêu cầu đăng nhập, role cụ thể, tenant context hoặc service identity?
- Có endpoint admin, debug, health, metrics, export hoặc legacy nào không?
- Ứng dụng gọi tới API, database, object storage, identity provider hoặc vendor nào?
- Những luồng dữ liệu nhạy cảm đi qua endpoint và trust boundary nào?
- Endpoint nào đã ngừng sử dụng, trùng lặp, không có owner hoặc không có tài liệu?
- Inventory có bằng chứng, timestamp và mức tin cậy đủ để dùng trong kiểm thử không?

Kết quả tốt không chỉ là danh sách URL. Mỗi mục cần có ngữ cảnh để người khác hiểu chức năng, phạm vi truy cập, dữ liệu, owner và quan hệ với các tài sản khác.

## 3. Xác định phạm vi và điều kiện kiểm thử

Trước khi enumeration, xác nhận:

1. Chủ sở hữu ứng dụng và người phê duyệt.
2. Domain, host, API, môi trường, tenant và tài khoản nằm trong scope.
3. Thành phần bên thứ ba, CDN, SaaS, identity provider và API vendor có được phép tương tác hay không.
4. Danh sách out of scope và những endpoint không được gọi.
5. Tài khoản thử nghiệm, role, dữ liệu giả và điều kiện xác thực.
6. Cửa sổ kiểm thử, request rate, concurrency và giới hạn dung lượng.
7. Quy tắc với upload, export, webhook, email, SMS, payment và hành động có side effect.
8. Kênh liên lạc, tiêu chí dừng và cách báo cáo phát hiện ngoài scope.

Domain xuất hiện trong certificate, redirect hoặc JavaScript không tự động thuộc phạm vi được phép. Nếu thấy host hoặc API của bên thứ ba, ghi nhận quan hệ và yêu cầu xác nhận trước khi gửi request chủ động.

Không sử dụng tài khoản người dùng thật hoặc dữ liệu khách hàng để dò chức năng. Ưu tiên tài khoản test với dữ liệu giả và tenant tách biệt.

## 4. Các lớp cần enumerate

| Lớp | Thành phần cần ghi nhận | Giá trị đối với attack surface |
|---|---|---|
| Domain/host | Domain, subdomain, virtual host, alias, environment. | Xác định điểm vào và phạm vi sở hữu. |
| Web content | Page, route, form, static asset, redirect. | Tìm chức năng và luồng dữ liệu của người dùng. |
| API | Base path, version, endpoint, method, schema. | Xác định giao diện máy-máy và quyền truy cập. |
| Input | Path/query parameter, header, cookie, body, file. | Xác định dữ liệu không tin cậy và validation boundary. |
| Identity | Login, session, token, role, tenant, service identity. | Xác định điều kiện truy cập và chuyển quyền. |
| Workflow | Business action, multi-step flow, state transition. | Phát hiện logic nghiệp vụ và các bước phụ thuộc. |
| Integration | Webhook, callback, OAuth, vendor API, message. | Xác định trust boundary và phụ thuộc bên ngoài. |
| Operations | Admin, debug, health, metrics, export, support. | Phát hiện giao diện nhạy cảm hoặc bị quên. |
| Client-side | JavaScript bundle, source map, config công khai. | Tìm route, feature flag và API reference phía client. |

## 5. Thu thập từ nhiều nguồn

Không có một phương pháp đơn lẻ nào đảm bảo liệt kê đầy đủ ứng dụng. Kết hợp nguồn thụ động, tài liệu, cấu hình và tương tác chủ động có giới hạn.

### 5.1 Tài liệu và service catalog

Thu thập kiến trúc ứng dụng, domain, API specification, OpenAPI, AsyncAPI, sơ đồ luồng dữ liệu, danh sách integration, owner, môi trường và release version. Xác minh thời điểm cập nhật và tình trạng sử dụng của tài liệu; tài liệu cũ có thể thiếu endpoint mới hoặc vẫn liệt kê route đã bỏ.

### 5.2 DNS và certificate inventory

Đối chiếu DNS zone, subdomain, CNAME, certificate và hostname được phê duyệt. Những nguồn này giúp phát hiện host và tên dịch vụ nhưng không chứng minh endpoint đang hoạt động hoặc thuộc ứng dụng nào. Ghi rõ nguồn, thời điểm quan sát và trạng thái xác minh.

### 5.3 Trình duyệt và luồng sử dụng hợp lệ

Dùng tài khoản test để đi qua các chức năng được phép. Ghi lại URL, method, request/response metadata, redirect, form, trạng thái đăng nhập và role. Browser developer tools hoặc proxy kiểm thử có thể giúp quan sát request phát sinh từ thao tác giao diện.

Một luồng người dùng hợp lệ thường phát hiện endpoint mà việc chỉ truy cập trang chủ không thấy, chẳng hạn tìm kiếm, upload, tải báo cáo, cập nhật hồ sơ, quản lý phiên hoặc gọi API nền.

### 5.4 JavaScript và static assets

Các bundle JavaScript có thể chứa route phía client, API base path, feature flag, tên chức năng, schema và cấu hình public. Source map có thể giúp hiểu mã client nếu được công bố. Chỉ phân tích nội dung đã được cung cấp hoặc tải từ host thuộc scope.

Không coi một chuỗi URL trong bundle là endpoint đang hoạt động. Đánh dấu nguồn phát hiện và xác minh trạng thái bằng tài liệu hoặc request hợp lệ trong scope.

### 5.5 API specification và schema

OpenAPI, Swagger, GraphQL schema, AsyncAPI hoặc tài liệu nội bộ có thể liệt kê route, method, input, response và security scheme. So sánh tài liệu với request thực tế để phát hiện endpoint thiếu tài liệu hoặc spec không còn đúng.

Không tự động gọi mọi operation trong spec. Một số operation có thể tạo giao dịch, gửi thông báo, xóa dữ liệu hoặc tác động hệ thống ngoài phạm vi kiểm thử.

### 5.6 Log và telemetry

Access log, API gateway log, WAF log, tracing và application telemetry có thể cho biết endpoint thực sự được sử dụng. Thu thập theo quyền được cấp, giảm thiểu dữ liệu cá nhân và không sao chép payload nhạy cảm không cần thiết.

Log phản ánh hoạt động trong khoảng thời gian quan sát. Endpoint không xuất hiện trong log không có nghĩa endpoint không tồn tại; nó có thể ít được sử dụng hoặc nằm ở môi trường khác.

## 6. Lập bản đồ host và application entry point

Với mỗi host, ghi:

- Hostname/FQDN, IP hoặc resource ID nếu được phép lưu.
- Domain owner, DNS record, certificate và environment.
- Ứng dụng hoặc service được công bố.
- Public, partner, internal hay management exposure.
- CDN, WAF, reverse proxy, load balancer hoặc API gateway ở phía trước.
- Redirect chain và host đích.
- Authentication scheme và identity provider liên quan.
- Owner kỹ thuật, owner nghiệp vụ và trạng thái vòng đời.

### Virtual host và routing

Một địa chỉ IP hoặc load balancer có thể phục vụ nhiều virtual host. Một host có thể định tuyến tới nhiều ứng dụng theo path hoặc header. Vì vậy, inventory cần phân biệt:

- Hostname công khai.
- Listener và frontend port.
- Routing rule theo hostname/path/header.
- Backend service hoặc target group.
- Phiên bản ứng dụng và environment.

Không gộp nhiều ứng dụng chỉ vì chúng dùng chung IP hoặc chứng thư wildcard. Xác minh routing và owner của từng ứng dụng.

## 7. Enumerate page, route và chức năng

### 7.1 Page và route

Ghi nhận các đường dẫn được quan sát trong điều hướng, link, form và response. Phân biệt:

- Route công khai và route yêu cầu đăng nhập.
- Route theo role hoặc tenant.
- Route quản trị, hỗ trợ và vận hành.
- Route chỉ dùng trong workflow đặc biệt.
- Route legacy hoặc API version cũ.
- Route redirect, alias hoặc deprecated.

Path có thể chứa ID, slug, tenant, trạng thái hoặc mã tài nguyên. Ghi loại dữ liệu và mục đích, không thu thập giá trị nhạy cảm không cần thiết.

### 7.2 Chức năng và business workflow

Một trang có thể cung cấp nhiều chức năng và mỗi chức năng có nhiều endpoint. Ví dụ, quản lý đơn hàng có thể gồm:

1. Tìm kiếm đơn hàng.
2. Xem chi tiết.
3. Cập nhật địa chỉ.
4. Hủy đơn.
5. Tải hóa đơn.
6. Gửi yêu cầu hoàn tiền.

Mỗi hành động có thể có điều kiện trạng thái, role và dữ liệu khác nhau. Ghi workflow và transition để tránh coi các endpoint tương tự là cùng một chức năng.

### 7.3 Endpoint ẩn và endpoint ít được dùng

Endpoint có thể không xuất hiện trong menu nhưng vẫn được gọi từ client, ứng dụng mobile, integration hoặc workflow quản trị. Nguồn phát hiện gồm:

- JavaScript bundle và client configuration.
- API specification và integration document.
- Link, form action, redirect và response header.
- Log truy cập và tracing được phép.
- Release note, migration note và service catalog.
- Các phiên bản API cũ còn được duy trì.

Endpoint không có link trên giao diện không chứng minh nó bị bỏ hoặc không thể truy cập. Cần xác minh owner, trạng thái và quyền truy cập.

## 8. Enumerate API endpoint

Với mỗi API, ghi nhận:

- Base URL, version và service owner.
- Path, HTTP method và content type.
- Authentication mechanism và scope/token audience.
- Authorization requirement ở cấp function, object, field và tenant.
- Path parameter, query parameter, header, cookie và request body.
- Response schema, status code và error behavior.
- Pagination, filter, sort, batch, upload và export behavior.
- Rate limit, quota và idempotency nếu có.
- Dependency, downstream service và data classification.

### 8.1 HTTP method và semantics

Ghi method thực tế như GET, POST, PUT, PATCH, DELETE hoặc method mở rộng. Không suy luận quyền chỉ từ method. Một endpoint GET vẫn có thể lộ dữ liệu nhạy cảm; POST có thể chỉ thực hiện truy vấn; DELETE có thể có hành động side effect lớn.

Xác minh hành vi với tài khoản và tài nguyên test. Không gọi method làm thay đổi trạng thái nếu ROE không cho phép.

### 8.2 Tham số và nguồn input

Phân loại input theo vị trí:

| Nguồn input | Ví dụ | Câu hỏi xác minh |
|---|---|---|
| Path | /orders/{orderId} | ID có được kiểm tra quyền sở hữu và tenant không? |
| Query | ?page=...&sort=... | Có giới hạn, validation và kiểm soát truy vấn không? |
| Header | Authorization, tenant context, custom header | Giá trị có được xác minh từ nguồn đáng tin cậy không? |
| Cookie | Session, preference, CSRF token | Cookie flags, scope và lifecycle có phù hợp không? |
| Body | JSON, XML, form data | Schema, type, size và business rule có được kiểm tra không? |
| File | Upload, import, attachment | Có giới hạn kích thước, loại file, storage và scan không? |
| Message | Webhook, queue event | Có xác thực nguồn, chống replay và kiểm tra schema không? |

Không lưu token hoặc cookie thật vào inventory. Ghi tên trường, kiểu dữ liệu và mục đích; che hoặc loại bỏ giá trị nhạy cảm.

### 8.3 API versioning

Ghi nhận version trong URL, header hoặc gateway configuration. Kiểm tra các phiên bản cũ còn được route, có consumer, có owner và có kế hoạch deprecation không. Một phiên bản không xuất hiện trên tài liệu hiện tại vẫn có thể đang được mobile client hoặc đối tác sử dụng.

## 9. Authentication, session và authorization

Enumeration cần mô tả cách endpoint xác định danh tính và kiểm tra quyền:

- Public/anonymous, authenticated user, service-to-service hoặc administrator.
- OAuth/OIDC, SAML, session cookie, API key, mutual TLS hoặc cơ chế riêng.
- Token issuer, audience, scope, expiry và cách thu hồi.
- Session creation, renewal, logout, timeout và cookie attributes.
- Role, group, tenant, object ownership và policy condition.
- Quyền của workload identity hoặc service account ở phía backend.

Phân biệt authentication (xác định ai đang gọi) với authorization (xác định caller được phép làm gì). Endpoint có thể yêu cầu login nhưng vẫn thiếu kiểm tra quyền đối với object hoặc tenant.

### Ma trận truy cập

| Chức năng | Anonymous | User | Support | Admin |
|---|---|---|---|---|
| Xem nội dung công khai | Có thể | Có | Có | Có |
| Xem hồ sơ của chính mình | Không | Có | Theo policy | Theo policy |
| Xem hồ sơ tenant khác | Không | Không | Chỉ khi được cấp | Theo policy |
| Thay đổi cấu hình hệ thống | Không | Không | Giới hạn | Có |

Bảng là ví dụ để tổ chức điền theo policy thực tế. Không mặc định role support hoặc admin được đọc mọi dữ liệu; cần xác minh least privilege và audit.

## 10. Enumerate các luồng đặc biệt

### 10.1 Upload và import

Ghi endpoint, method, content type, giới hạn kích thước, loại file, storage đích, thời gian lưu và bước xử lý tiếp theo. Xác định file có được đưa vào queue, parser, antivirus hoặc workflow phê duyệt không. Không tải lên file có payload gây hại; dùng fixture vô hại được phê duyệt.

### 10.2 Download và export

Xác định quyền truy cập file, thời hạn link, cơ chế ký URL, phạm vi tenant và audit event. Export có thể tạo bản sao dữ liệu ngoài hệ thống chính; ghi rõ định dạng, nơi lưu và retention.

### 10.3 Webhook và callback

Ghi publisher, consumer, endpoint đích, cơ chế xác thực chữ ký, timestamp, replay protection, retry và xử lý lỗi. Xác định endpoint có thể gọi ra ngoài hay nhận callback từ vendor.

### 10.4 WebSocket và giao thức thời gian thực

Ghi handshake path, origin policy, authentication, authorization của channel/topic, session expiry và cách xử lý disconnect. Quyền subscribe hoặc publish cần được đánh giá theo user, tenant và resource.

### 10.5 GraphQL và API hợp nhất

Ghi endpoint, schema, query/mutation/subscription, authentication, authorization và giới hạn độ sâu/độ phức tạp. Một endpoint duy nhất có thể cung cấp nhiều object và thao tác khác nhau; cần lập bản đồ operation thay vì chỉ ghi URL.

### 10.6 Health, metrics, debug và admin

Xác định endpoint vận hành có tiết lộ version, dependency, internal hostname, stack trace, cấu hình hoặc metric nhạy cảm không. Ghi phạm vi truy cập và owner. Endpoint health công khai có thể cần thiết cho load balancer, nhưng cần trả dữ liệu tối thiểu.

## 11. Xác định dependency và luồng dữ liệu

Mỗi endpoint có thể gọi dịch vụ downstream hoặc gửi dữ liệu tới bên thứ ba. Nối các quan hệ:

- API gateway tới application service.
- Application service tới database, cache, object storage và message broker.
- Identity provider tới ứng dụng và API.
- Webhook tới vendor hoặc đối tác.
- Frontend tới CDN, analytics, tag manager và third-party script.
- CI/CD hoặc configuration service tới runtime.

Với mỗi luồng, ghi source, destination, protocol, identity, loại dữ liệu, mục đích và trust boundary. Xác định nơi dữ liệu được xác thực, lọc, mã hóa, ghi log và lưu trữ.

~~~mermaid
flowchart LR
    U[User / Browser] --> W[Web frontend]
    W --> G[API gateway]
    G --> A[Application API]
    A --> I[Identity provider]
    A --> D[(Database)]
    A --> O[(Object storage)]
    A --> Q[Message broker]
    Q --> V[Vendor webhook]
~~~

Sơ đồ chỉ minh họa các quan hệ có thể có. Khi lập bản đồ thật, xác minh từng connection, identity và data flow bằng cấu hình hoặc bằng chứng runtime.

## 12. Chuẩn hóa và quản lý inventory endpoint

Một bản ghi endpoint nên có schema thống nhất:

| Trường | Ý nghĩa |
|---|---|
| Endpoint ID | Định danh nội bộ ổn định. |
| Application/Service | Ứng dụng và service sở hữu endpoint. |
| Host/Environment | Hostname, environment và exposure. |
| Path/Route | Đường dẫn hoặc operation name. |
| Method/Protocol | HTTP method, GraphQL operation, WebSocket hoặc protocol khác. |
| Authentication | Cơ chế và yêu cầu danh tính. |
| Authorization | Role, scope, tenant và object-level policy. |
| Input/Output | Loại input, schema và dữ liệu trả về. |
| Data classification | Mức nhạy cảm và loại dữ liệu. |
| Owner | Technical owner và business owner. |
| Dependency | Downstream service, vendor hoặc storage. |
| Lifecycle | Active, deprecated, inactive, unknown. |
| Evidence | Nguồn, timestamp, request ID hoặc tài liệu tham chiếu. |
| Confidence | Confirmed, likely, potential hoặc unverified. |

### Chuẩn hóa route

- Chuẩn hóa hostname, scheme, port và path theo quy tắc của tổ chức.
- Phân biệt path template với giá trị ID cụ thể.
- Giữ method và content type riêng; cùng path nhưng method khác có thể là operation khác.
- Ghi version và environment.
- Loại bỏ query value nhạy cảm; giữ tên tham số và kiểu dữ liệu.
- Gộp bản ghi trùng chỉ khi có bằng chứng cùng endpoint và cùng ngữ nghĩa.
- Giữ lịch sử khi endpoint đổi owner, route hoặc trạng thái.

Không gộp các endpoint chỉ vì chúng có cùng path trên hai host hoặc environment khác nhau. Không gộp operation khác method nếu policy và hành vi khác nhau.

## 13. Xác minh tính đầy đủ và độ tin cậy

So sánh nhiều nguồn để xác định khoảng trống:

1. API spec so với request quan sát từ luồng người dùng.
2. Route frontend so với endpoint backend.
3. DNS/certificate inventory so với host trong service catalog.
4. Endpoint inventory so với access log và API gateway log.
5. Release note và deployment manifest so với version đang chạy.
6. Danh sách role trong policy so với hành vi của tài khoản test.
7. Integration document so với webhook và consumer đang hoạt động.

Đánh dấu endpoint là:

- **Confirmed active:** có bằng chứng hoạt động trong thời gian quan sát.
- **Documented:** có trong spec/tài liệu nhưng chưa xác minh runtime.
- **Deprecated:** có thông báo ngừng hoặc thay thế, nhưng cần xác minh consumer.
- **Inactive candidate:** chưa thấy hoạt động trong cửa sổ quan sát.
- **Unknown:** chưa rõ owner, purpose hoặc trạng thái.
- **Out of scope:** được xác nhận nằm ngoài phạm vi đánh giá.

Không xóa endpoint chỉ vì không thấy traffic trong một khoảng thời gian ngắn. Nó có thể chỉ được gọi theo lịch, trong kỳ chốt sổ hoặc khi xảy ra sự kiện hiếm.

## 14. Kiểm thử enumeration có kiểm soát

Enumeration chủ động cần giới hạn theo scope và không gây side effect:

- Duyệt các luồng UI hợp lệ với tài khoản test.
- Thu thập request phát sinh từ thao tác đã được phê duyệt.
- Đọc API specification và schema được cấp quyền.
- Kiểm tra endpoint bằng request nhẹ, method an toàn và dữ liệu giả.
- Xác minh authorization bằng role/tenant test do owner cấp.
- Giới hạn pagination, số lượng object, tốc độ và thời gian.
- Tránh gọi chức năng gửi email/SMS, thanh toán, xóa, publish hoặc thay đổi trạng thái thật.
- Dừng khi response chứa dữ liệu thật ngoài tài khoản test hoặc host ngoài scope.

Nếu cần xác minh endpoint chỉ hỗ trợ method có side effect, ghi nhận giới hạn và yêu cầu owner cung cấp môi trường hoặc fixture test. Không tự thực hiện hành động thay đổi dữ liệu production.

## 15. Ví dụ thực tế: enumerate ứng dụng quản lý đơn hàng

Một ứng dụng có frontend orders.example.test và API phía sau gateway. Owner cấp tài khoản test A và B, mỗi tài khoản có đơn hàng giả.

Quy trình:

1. Xác nhận hostname, environment, owner, gateway và API service thuộc scope.
2. Đăng nhập bằng tài khoản A, ghi lại các trang và chức năng được phép sử dụng.
3. Quan sát request phát sinh khi tìm kiếm, xem chi tiết và tải hóa đơn test.
4. Chuẩn hóa route thành path template, ghi method, input, response schema và auth context.
5. Lặp lại với role được cấp khác để xác định chức năng thay đổi theo quyền.
6. Đối chiếu endpoint quan sát với OpenAPI spec và route trong frontend bundle.
7. Ghi nhận API version cũ hoặc endpoint không có trong spec để owner xác minh.
8. Nối endpoint với database, object storage, identity provider và export workflow.
9. Kiểm tra quyền object bằng đơn hàng giả của A và B; dừng nếu xuất hiện dữ liệu thật.
10. Xuất inventory có evidence, timestamp, owner và trạng thái xác minh.

Kết quả không chỉ cho biết có bao nhiêu URL. Nó thể hiện chức năng nào xử lý dữ liệu đơn hàng, ai có quyền gọi, endpoint nào tạo file, API nào phụ thuộc identity và nơi dữ liệu được lưu.

## 16. Phát hiện và xử lý endpoint bất thường

Một endpoint mới hoặc không rõ mục đích cần được phân loại:

- Endpoint được thêm bởi release hợp lệ.
- Endpoint nội bộ hoặc admin bị công bố nhầm.
- Endpoint legacy chưa được decommission.
- Endpoint debug hoặc test còn hoạt động.
- Endpoint của vendor hoặc integration bên ngoài.
- Endpoint không có owner hoặc không có tài liệu.
- Endpoint xuất hiện do cấu hình sai, deployment ngoài quy trình hoặc thay đổi đáng ngờ.

Đối với mỗi trường hợp, lưu bằng chứng và xác minh owner, purpose, exposure, data classification và dependency. Nếu có dấu hiệu public exposure hoặc truy cập dữ liệu không đúng, báo owner và xử lý theo incident/change process. Không tự xóa route hoặc tắt service khi chưa hiểu ảnh hưởng.

## 17. Bằng chứng và báo cáo enumeration

Mỗi phát hiện nên có:

- Asset/application ID và owner.
- Host, environment, exposure và thời điểm quan sát.
- Route/path template, method hoặc operation.
- Nguồn phát hiện: UI, spec, bundle, log, DNS hay configuration.
- Authentication, authorization và role/tenant cần thiết.
- Loại input/output và phân loại dữ liệu.
- Dependency, downstream service và trust boundary.
- Trạng thái lifecycle và mức tin cậy.
- Giới hạn kiểm thử, ngoại lệ và câu hỏi cần owner xác minh.

Che token, cookie, session ID, thông tin cá nhân và dữ liệu giao dịch. Evidence nên lưu trong kho được kiểm soát truy cập; báo cáo phân phối rộng chỉ chứa thông tin tối thiểu đã khử nhạy cảm.

### Chỉ số chất lượng inventory

- Host coverage: tỷ lệ host trong scope đã được lập bản đồ.
- Route coverage: tỷ lệ route được xác minh so với tập tham chiếu.
- API documentation gap: endpoint quan sát được nhưng thiếu trong spec.
- Owner coverage: tỷ lệ endpoint có owner xác nhận.
- Authentication/authorization coverage: tỷ lệ endpoint có yêu cầu truy cập được mô tả.
- Freshness: tỷ lệ bản ghi được cập nhật trong thời hạn mục tiêu.
- Unknown/deprecated rate: tỷ lệ endpoint chưa rõ trạng thái hoặc đang chờ decommission.

Mọi chỉ số cần nêu rõ scope, nguồn tham chiếu, thời điểm và giới hạn. Một tỷ lệ coverage cao trong frontend không chứng minh API backend hoặc integration đã được liệt kê đầy đủ.

## 18. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Chỉ duyệt trang chủ | Bỏ sót route, API và workflow sâu. | Dùng tài khoản test đi qua chức năng và đối chiếu spec/log. |
| Coi mọi URL tìm thấy là endpoint hoạt động | Có thể là chuỗi cũ, ví dụ hoặc route không còn tồn tại. | Ghi nguồn và trạng thái xác minh riêng. |
| Chỉ dựa vào API specification | Spec có thể thiếu hoặc cũ. | So sánh với runtime và telemetry được phép. |
| Chỉ dựa vào crawler | Không hiểu role, session, business workflow và side effect. | Kết hợp thao tác có kiểm soát và review thủ công. |
| Gộp route cùng path | Method, host, version hoặc tenant có thể khác. | Chuẩn hóa theo host, method, version và ngữ nghĩa. |
| Bỏ qua endpoint quản trị | Có thể lộ cấu hình, dữ liệu hoặc quyền cao. | Rà soát admin, debug, health, metrics và support. |
| Lưu token trong inventory | Inventory trở thành nơi rò rỉ credential. | Chỉ lưu loại auth và tên trường; che giá trị bí mật. |
| Gọi mọi operation trong spec | Có thể tạo giao dịch hoặc xóa dữ liệu. | Phân loại side effect và chỉ gọi operation được phép. |
| Xóa endpoint không có traffic | Endpoint hiếm dùng vẫn có thể phục vụ quy trình quan trọng. | Xác minh owner, lịch sử và dependency trước decommission. |

## 19. Checklist application enumeration

- [ ] Scope, owner, environment và out of scope đã được xác nhận.
- [ ] Host, domain, virtual host, redirect và gateway đã được lập bản đồ.
- [ ] Page, route, chức năng và workflow đã được ghi nhận.
- [ ] API base path, version, method, operation và schema đã được chuẩn hóa.
- [ ] Input được phân loại theo path, query, header, cookie, body, file và message.
- [ ] Authentication, session, role, tenant và authorization được mô tả.
- [ ] Admin, debug, health, metrics, export và endpoint legacy được rà soát.
- [ ] Upload, download, webhook, callback, websocket và GraphQL được xem xét khi áp dụng.
- [ ] JavaScript, API spec, DNS, certificate và telemetry được dùng như nguồn đối chiếu.
- [ ] Dependency, data flow và trust boundary được ghi nhận.
- [ ] Endpoint có owner, lifecycle, evidence, timestamp và confidence.
- [ ] Token, cookie và dữ liệu nhạy cảm được loại bỏ hoặc che trong evidence.
- [ ] Request chủ động tuân thủ scope, rate limit và tiêu chí dừng.
- [ ] Endpoint mới, unknown và deprecated có quy trình xác minh cùng owner.

## 20. Tự kiểm tra

**Tình huống 1:** OpenAPI spec chỉ liệt kê 20 endpoint nhưng browser proxy ghi nhận 27 route/API trong luồng test. Có thể kết luận 7 endpoint còn lại là trái phép không?

**Gợi ý trả lời:** Không. Chúng có thể là endpoint nội bộ, route frontend, version cũ hoặc integration hợp lệ. Ghi nguồn phát hiện, xác minh owner, method, environment và purpose; sau đó cập nhật spec hoặc phân loại ngoại lệ.

**Tình huống 2:** JavaScript bundle chứa URL tới một host vendor. Có thể gửi request enumeration tới host đó không?

**Gợi ý trả lời:** Không nếu host chưa được xác nhận trong scope. Ghi nhận dependency và chuyển cho owner xác minh quyền kiểm thử với vendor. Chỉ tương tác khi có ủy quyền phù hợp.

**Tình huống 3:** Một endpoint admin không có traffic trong 90 ngày. Có thể xóa ngay không?

**Gợi ý trả lời:** Chưa. Xác minh owner, lịch sử, workflow hiếm, dependency, môi trường và kế hoạch decommission. Log không có traffic trong một cửa sổ quan sát không chứng minh endpoint không còn cần thiết.

**Bài tập áp dụng:** Chọn một ứng dụng staging do tổ chức quản lý. Với tài khoản test, lập bản đồ host, page, route, API, method, input, role và workflow. Đối chiếu browser traffic với API spec và client-side assets. Ghi tối thiểu 15 endpoint hoặc operation, đánh dấu nguồn phát hiện, owner, data classification, dependency, trạng thái và confidence. Chọn ba endpoint để thiết kế kiểm thử authorization an toàn bằng dữ liệu giả; ghi rõ scope, giới hạn request và tiêu chí dừng.

## Kết luận

Application enumeration tạo bản đồ có thể kiểm chứng về những gì ứng dụng công bố, tiếp nhận và thực hiện. Cần kết hợp luồng sử dụng hợp lệ, API specification, client assets, DNS, cấu hình và telemetry; ghi rõ host, route, method, input, identity, owner và dependency. Inventory có timestamp, evidence và trạng thái xác minh giúp phát hiện endpoint bị bỏ sót, chức năng quản trị, API cũ và trust boundary chưa được mô tả. Enumeration phải luôn nằm trong scope, giảm thiểu dữ liệu thu thập và trở thành một phần của quy trình theo dõi thay đổi ứng dụng.
