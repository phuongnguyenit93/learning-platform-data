# Hidden URL

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích URL ẩn trong bề mặt tấn công web, phân biệt URL không được liên kết với tài nguyên thực sự được bảo vệ, khám phá route và endpoint từ các nguồn được phép, đánh giá quyền truy cập cho từng URL và HTTP method, đồng thời ghi nhận và xử lý những đường dẫn cũ, thử nghiệm, quản trị hoặc không còn cần thiết. Bạn cũng sẽ biết cách kiểm tra an toàn trong phạm vi được phê duyệt và duy trì inventory khi ứng dụng thay đổi.

## 1. Hidden URL là gì?

**Hidden URL** là URL hoặc route tồn tại trong ứng dụng nhưng không được hiển thị rõ ràng qua điều hướng thông thường, không có liên kết trên giao diện hoặc chỉ được sử dụng trong một điều kiện nhất định. URL có thể được gọi trực tiếp nếu người dùng biết hoặc tìm ra địa chỉ.

Ví dụ về những đường dẫn có thể không xuất hiện trong menu chính:

- Route quản trị như `/admin/reports` hoặc `/settings/security`.
- Endpoint API chỉ được gọi từ JavaScript như `/api/v2/orders/export`.
- Route cũ còn tồn tại sau khi chức năng đã được thay thế.
- Trang debug, health, metrics hoặc diagnostics được bật trong môi trường không phù hợp.
- URL tải xuống, báo cáo hoặc tệp được tạo theo mã định danh.
- Endpoint tích hợp như webhook, callback hoặc API dành cho đối tác.
- Route thử nghiệm, preview, staging hoặc chức năng chỉ dành cho một nhóm người dùng.

URL không được liên kết vẫn có thể được truy cập trực tiếp. Trình duyệt không cần người dùng bấm vào một liên kết để gửi request; JavaScript, ứng dụng di động, công cụ tích hợp hoặc một HTTP client có thể gọi URL nếu biết địa chỉ và có kết nối mạng.

Do đó, việc không hiển thị đường dẫn trong giao diện chỉ là cách tổ chức trải nghiệm người dùng. Nó không phải cơ chế xác thực hoặc phân quyền. Mỗi endpoint phải tự thực thi chính sách truy cập phù hợp ở phía server.

## 2. Phân biệt URL ẩn, URL không được công bố và tài nguyên được bảo vệ

Các khái niệm sau thường bị nhầm lẫn:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| URL không được liên kết (*unlinked URL*) | Không có liên kết từ các trang điều hướng thông thường | Trang báo cáo chỉ được gọi từ ứng dụng nội bộ |
| URL khó đoán (*unguessable URL*) | Địa chỉ chứa mã định danh ngẫu nhiên hoặc khó suy ra | Liên kết tải tệp có token ngẫu nhiên |
| URL không được công bố (*unlisted URL*) | Không được chủ động đưa vào danh mục hoặc kết quả tìm kiếm | Trang preview không có trong sitemap |
| URL yêu cầu xác thực (*authenticated URL*) | Người gọi cần chứng minh danh tính hợp lệ | Trang hồ sơ sau đăng nhập |
| Tài nguyên được phân quyền (*authorized resource*) | Server kiểm tra chủ thể có quyền thực hiện hành động trên tài nguyên | Chỉ chủ đơn hàng hoặc nhân viên được cấp quyền mới xem được đơn |

URL khó đoán có thể giảm khả năng phát hiện ngẫu nhiên, nhưng không thay thế kiểm soát truy cập. URL có token cần được xem như một dạng bearer capability: bất kỳ ai có được URL và token có thể sử dụng quyền mà token đại diện, cho đến khi hết hạn hoặc bị thu hồi. Không đưa token vào log, analytics, referrer hoặc thông báo không được bảo vệ.

Một URL không được công bố cũng có thể xuất hiện trong JavaScript bundle, source map, lịch sử trình duyệt, log, sitemap, tài liệu API hoặc dữ liệu chia sẻ. Không thể dựa vào việc URL ít được biết đến để bảo vệ dữ liệu nhạy cảm.

## 3. Vì sao hidden URL thuộc bề mặt tấn công?

Mỗi URL có thể tạo ra một điểm tương tác với ứng dụng. Nếu route cũ hoặc route nội bộ vẫn được triển khai, nó có thể cung cấp chức năng hoặc dữ liệu mà nhóm vận hành không còn dự kiến.

Những rủi ro thường gặp:

- **Thiếu xác thực:** endpoint được cho là chỉ gọi từ giao diện nội bộ nhưng server không yêu cầu đăng nhập.
- **Thiếu phân quyền:** người dùng đã đăng nhập có thể truy cập chức năng hoặc dữ liệu ngoài quyền của mình.
- **Kiểm tra quyền không nhất quán:** giao diện ẩn nút nhưng API vẫn thực hiện thao tác khi được gọi trực tiếp.
- **Route cũ bị bỏ quên:** endpoint của phiên bản trước vẫn hoạt động và không còn nhận bản vá.
- **Trang quản trị phơi lộ:** giao diện quản trị được bảo vệ bằng URL khó đoán hoặc chỉ ẩn trong menu.
- **Thông tin vận hành bị lộ:** trang diagnostics, metrics hoặc debug tiết lộ cấu hình, phiên bản, hostname và dữ liệu nội bộ.
- **Tài nguyên nhạy cảm bị cache:** response chứa dữ liệu cá nhân hoặc báo cáo riêng được lưu ở cache dùng chung.
- **Phương thức HTTP bị bỏ sót:** GET được bảo vệ nhưng POST, PUT, PATCH hoặc DELETE không có kiểm tra quyền tương đương.
- **Sai khác giữa proxy và ứng dụng:** reverse proxy và router diễn giải đường dẫn khác nhau, dẫn đến request được xử lý bởi handler ngoài dự kiến.
- **Tài nguyên có thể đoán:** ID tuần tự hoặc mã định danh dễ suy ra cho phép người dùng thử truy cập tài nguyên khác.

Hidden URL cần được xem xét cùng tài sản phía sau, danh tính gọi, dữ liệu được trả về, HTTP method, môi trường và ranh giới tin cậy. Một route công khai chỉ trả nội dung giới thiệu có thể có rủi ro thấp; một endpoint không được liên kết nhưng có quyền xuất dữ liệu khách hàng có thể có tác động lớn.

## 4. Những nguồn có thể tiết lộ URL

Không có một nguồn nào thể hiện toàn bộ route của ứng dụng. Hãy đối chiếu nhiều nguồn để tìm cả đường dẫn đang hoạt động lẫn đường dẫn được khai báo nhưng chưa triển khai.

| Nguồn | Có thể tiết lộ | Cách diễn giải |
|---|---|---|
| HTML và liên kết | `href`, `action`, form, link điều hướng | Chỉ phản ánh các trang và trạng thái đã quan sát |
| JavaScript bundle và source map | API path, route client, chức năng ẩn, endpoint tích hợp | Có thể chứa route cũ hoặc route chỉ chạy theo điều kiện |
| Sitemap XML | URL được chủ động liệt kê cho crawler | Không phải danh sách đầy đủ và không phải cơ chế bảo vệ |
| `robots.txt` | Path mà crawler được yêu cầu tránh hoặc xử lý khác | Có thể vô tình tiết lộ tên đường dẫn; không ngăn truy cập |
| OpenAPI/Swagger hoặc API catalog | Endpoint, method, schema và mô tả API | Có thể chỉ phản ánh phiên bản hoặc nhóm API được công bố |
| Repository và route definition | Route được khai báo trong backend hoặc frontend | Có thể là mã cũ, route chưa bật hoặc cấu hình theo môi trường |
| API gateway, ingress và reverse proxy | Route mapping, listener, rewrite và upstream | Cần đối chiếu với router ứng dụng và môi trường thực tế |
| Access log và telemetry | URL đã được gọi, method, status và caller | Chỉ thể hiện hoạt động trong thời gian lưu log |
| Build manifest và deployment config | Route tĩnh, base path, context path và cấu hình | Cần xác minh với bản triển khai đang chạy |
| Tài liệu vận hành và ticket | URL quản trị, hỗ trợ, tích hợp và preview | Có thể đã lỗi thời; cần owner xác nhận |

`robots.txt` và sitemap là tài liệu phục vụ crawler, không phải danh sách quyền truy cập. Một path bị chặn bởi robots directive vẫn có thể truy cập bằng trình duyệt hoặc HTTP client nếu server cho phép. Nếu một đường dẫn nhạy cảm được liệt kê trong `robots.txt`, đó có thể là tín hiệu rằng tên đường dẫn đang bị công bố rộng hơn dự kiến.

Các nguồn công khai như JavaScript hoặc tài liệu API có thể được xem xét trong phạm vi domain được phê duyệt. Với log, repository hoặc cấu hình nội bộ, chỉ truy cập qua quyền được cấp. Không mở rộng khám phá sang hệ thống của bên thứ ba chỉ vì ứng dụng có tham chiếu đến URL của họ.

## 5. Xây dựng inventory URL và route

Inventory cần giúp nhóm biết URL nào tồn tại, thuộc ứng dụng nào, phục vụ chức năng gì, ai sở hữu và được bảo vệ bằng chính sách nào.

Các trường nên ghi nhận:

| Trường | Mục đích |
|---|---|
| Route ID | Định danh ổn định cho bản ghi route |
| Hostname và base path | Xác định ứng dụng và vùng URL |
| Path pattern | Đường dẫn hoặc mẫu route, có thể chứa tham số |
| HTTP method | GET, POST, PUT, PATCH, DELETE, OPTIONS hoặc method khác |
| Chức năng | Mục đích nghiệp vụ của endpoint |
| Asset/service ID | Dịch vụ hoặc tài sản xử lý request |
| Môi trường | Development, staging, production hoặc môi trường khác |
| Exposure | Internet, partner, internal, private hoặc restricted |
| Authentication | Cơ chế xác thực hoặc anonymous access được chủ đích cho phép |
| Authorization | Vai trò, scope, tenant và quyền trên tài nguyên |
| Data classification | Loại dữ liệu được nhận hoặc trả về |
| Owner | Nhóm chịu trách nhiệm route và dữ liệu |
| Discovery source | HTML, JavaScript, OpenAPI, log, code hoặc cấu hình |
| Status | Active, deprecated, disabled, unknown hoặc pending validation |
| Last verified | Thời điểm và bằng chứng xác minh gần nhất |

Ví dụ bản ghi minh họa:

```yaml
route_id: WEB-ORDERS-EXPORT-003
hostname: portal.example.internal
path: /api/v2/orders/export
method: POST
function: export_orders_report
service_id: orders-api
environment: production
exposure: authenticated_customer
authentication: session_or_access_token
authorization:
  - role: customer
  - scope: orders:export
  - resource_check: tenant_and_order_ownership
data_classification: confidential
owner: orders-service-team
discovery_source:
  - browser_network
  - openapi_definition
status: active
last_verified: 2026-11-15
```

Đây là ví dụ cấu trúc, không phải cấu hình thực tế. Không đưa token, session cookie hoặc dữ liệu khách hàng vào inventory. Ghi tham chiếu đến policy hoặc tài liệu kiểm soát thay vì sao chép thông tin xác thực.

### 5.1. Chuẩn hóa route

Một endpoint có thể có nhiều cách biểu diễn: dấu `/` cuối, chữ hoa/chữ thường, URL-encoding, query string, path parameter hoặc prefix được thêm bởi proxy. Cần chuẩn hóa hostname, path pattern và method để tránh ghi cùng một route thành nhiều bản ghi hoặc bỏ sót biến thể.

Không nên tự động gộp mọi URL chỉ vì chúng trông giống nhau. Router, proxy và framework có thể xử lý khác nhau với path có dấu `/` cuối, ký tự mã hóa hoặc nhiều dấu phân cách. Hãy lưu raw URL quan sát được cùng route pattern đã chuẩn hóa, và xác minh cách hệ thống thực tế định tuyến request.

Query parameter thường không tạo ra route mới, nhưng có thể thay đổi hành vi, phạm vi dữ liệu hoặc đích chuyển hướng. Ghi nhận những parameter quan trọng theo schema và chức năng; tránh lưu giá trị chứa token hoặc dữ liệu cá nhân.

## 6. Khám phá hidden URL trong phạm vi được phép

### Bước 1: Xác định mục tiêu và giới hạn

Ghi rõ domain, subdomain, môi trường, ứng dụng, route hoặc nhóm chức năng nằm trong phạm vi. Xác định tài khoản thử nghiệm, HTTP method được phép, giới hạn tốc độ, thời gian kiểm tra và những thao tác có thể làm thay đổi dữ liệu.

Phân biệt tài sản thuộc tổ chức với hostname của CDN, identity provider, payment provider hoặc SaaS bên ngoài. Có thể ghi nhận URL bên ngoài như một phụ thuộc, nhưng kiểm thử chủ động trên hệ thống đó cần sự cho phép riêng.

### Bước 2: Thu thập đường dẫn từ nguồn thụ động

Bắt đầu bằng HTML, điều hướng ứng dụng, Network panel, JavaScript bundle, manifest, OpenAPI, route definition, ingress và access log được cấp quyền. Ghi lại nguồn phát hiện, thời điểm, hostname, method và trạng thái xác minh.

Nguồn thụ động giúp tạo danh sách ban đầu với ít tác động đến hệ thống. Tuy nhiên, nó có thể bỏ sót route chỉ xuất hiện trong một trạng thái đăng nhập, một feature flag hoặc một luồng nghiệp vụ cụ thể.

### Bước 3: Đối chiếu với route và cấu hình backend

So sánh danh sách thu thập được với router, controller, API gateway, reverse proxy, ingress và cấu hình triển khai. Tìm các route được khai báo nhưng không có owner, route không còn được gọi, route chỉ bật ở một môi trường và route không có chính sách xác thực/phân quyền rõ ràng.

### Bước 4: Xác minh khả năng tiếp cận an toàn

Với từng route, xác định request có được xử lý ở môi trường nào, yêu cầu danh tính gì và có thể thực hiện hành động gì. Dùng tài khoản thử nghiệm với quyền được cấp; ưu tiên request chỉ đọc và dữ liệu giả. Không thử credential không thuộc quyền kiểm soát, không truy cập dữ liệu người khác và không thực hiện thao tác phá hủy.

### Bước 5: Kiểm tra chính sách theo method và tài nguyên

Đối chiếu từng method với chức năng, xác thực và phân quyền. Một path có thể xử lý nhiều method khác nhau; kiểm tra GET không chứng minh POST hoặc DELETE cũng được bảo vệ. Kiểm tra quyền trên đối tượng cụ thể, tenant, trạng thái nghiệp vụ và phạm vi dữ liệu trả về.

### Bước 6: Phân loại và giao owner

Gắn route với tài sản, mức độ quan trọng, dữ liệu, owner và trạng thái. Phân biệt route cần giữ, route cần gia cố, route cần giới hạn tiếp cận và route cần ngừng sử dụng. Với route không rõ mục đích, yêu cầu owner xác minh trước khi thay đổi hoặc xóa.

### Bước 7: Kiểm tra lại sau khắc phục

Sau khi sửa, xác minh endpoint không còn được phục vụ ngoài dự kiến, quyền đã được thực thi ở server và các client hợp lệ vẫn hoạt động. Cập nhật inventory, bằng chứng, ngày kiểm tra và trạng thái route.

```mermaid
flowchart TD
    A[Phê duyệt scope] --> B[Thu thập URL từ nguồn thụ động]
    B --> C[Chuẩn hóa và lập inventory]
    C --> D[Đối chiếu router, gateway và cấu hình]
    D --> E[Xác minh access control an toàn]
    E --> F[Phân loại và giao owner]
    F --> G[Gia cố hoặc ngừng route]
    G --> H[Retest và cập nhật inventory]
```

## 7. Các nhóm hidden URL cần chú ý

### 7.1. Route quản trị và chức năng đặc quyền

Ví dụ gồm trang quản trị, quản lý người dùng, cấu hình, báo cáo, audit log và thao tác hỗ trợ khách hàng. Các route này cần xác thực mạnh, phân quyền theo vai trò và kiểm tra quyền ở từng hành động. Có thể bổ sung giới hạn mạng, MFA hoặc phê duyệt bổ sung cho thao tác có tác động cao.

Ẩn menu hoặc đổi tên path không làm giảm yêu cầu kiểm soát. Cần kiểm tra cả giao diện lẫn API mà giao diện gọi, bao gồm endpoint export, bulk update và thao tác nền.

### 7.2. Route debug, diagnostics và metrics

Các route như health check, metrics, diagnostics, profiler hoặc debug có thể tiết lộ phiên bản, trạng thái dịch vụ, biến môi trường, dependency, thông tin kết nối hoặc dữ liệu vận hành. Health check công khai có thể được thiết kế có chủ đích, nhưng cần trả tối thiểu thông tin cần thiết.

Trong production, tắt chức năng debug không cần thiết, giới hạn metrics và diagnostics cho hệ thống giám sát được phép, loại bỏ stack trace và secret khỏi response. Nếu cần endpoint nội bộ, kiểm soát bằng danh tính dịch vụ và chính sách mạng phù hợp.

### 7.3. Route cũ và phiên bản API lỗi thời

Khi ứng dụng nâng cấp, route phiên bản cũ có thể tiếp tục hoạt động để hỗ trợ client chưa chuyển đổi. Cần có owner, thời hạn hỗ trợ, chính sách bảo mật tương đương và kế hoạch ngừng sử dụng. Không nên để API cũ bỏ qua xác thực mới hoặc dùng schema không còn được kiểm tra.

Theo dõi mức sử dụng theo access log và telemetry trước khi loại bỏ. Thông báo cho các consumer đã đăng ký, cung cấp thời gian chuyển đổi và kiểm tra rằng route đã ngừng phục vụ sau thời hạn.

### 7.4. Route tải tệp, export và backup

Đường dẫn tải báo cáo, hóa đơn, tệp đính kèm, bản sao lưu hoặc export có thể chứa dữ liệu nhạy cảm. Kiểm tra quyền của người tải, phạm vi tenant, thời hạn URL, khả năng thu hồi, cache policy và log truy cập.

Nếu dùng URL ký có thời hạn, giới hạn thời gian và phạm vi tài nguyên; tránh tái sử dụng URL cho nhiều người hoặc nhiều đối tượng. Tệp phải được lưu ở nơi không cho phép truy cập công khai ngoài chính sách, và tên file hoặc ID không nên được xem là cơ chế phân quyền.

### 7.5. Route tích hợp, callback và webhook

Webhook và callback thường được gọi từ hệ thống khác, không nhất thiết từ trình duyệt. Cần xác minh chữ ký hoặc danh tính caller, chống phát lại, kiểm tra schema, giới hạn kích thước và xác định quyền của sự kiện. Không dựa vào việc URL khó đoán hoặc chỉ gửi cho đối tác như cơ chế xác thực duy nhất.

### 7.6. Route preview, staging và thử nghiệm

Preview deployment, trang demo, môi trường QA và route thử nghiệm có thể dùng dữ liệu gần giống production hoặc kết nối đến dịch vụ thật. Cần xác định môi trường, dữ liệu, danh tính và khả năng truy cập. Không để route thử nghiệm có quyền production ngoài nhu cầu đã phê duyệt.

## 8. Đánh giá quyền truy cập cho từng URL

Mỗi endpoint cần được đánh giá theo ít nhất bốn câu hỏi:

1. **Ai có thể gọi?** Người chưa đăng nhập, người dùng đã xác thực, nhân viên, service account hay đối tác?
2. **Có thể gọi bằng cách nào?** Từ Internet, mạng nội bộ, gateway, VPN, worker hay hệ thống khác?
3. **Được phép làm gì?** Đọc, tạo, sửa, xóa, export, phê duyệt hay thay đổi cấu hình?
4. **Đối tượng nào nằm trong phạm vi?** Tài nguyên của chính người dùng, tenant, nhóm, toàn tổ chức hay toàn hệ thống?

### 8.1. Xác thực và phân quyền là hai kiểm tra khác nhau

Xác thực xác định danh tính caller. Phân quyền quyết định caller được phép thực hiện hành động nào trên tài nguyên cụ thể. Người dùng đăng nhập hợp lệ vẫn có thể không có quyền xem báo cáo quản trị hoặc đơn hàng của người khác.

Với API nhiều tenant, server cần lấy tenant từ danh tính và chính sách đã xác thực, sau đó kiểm tra tài nguyên thuộc đúng tenant. Không tin `tenantId`, `userId`, `role` hoặc owner ID chỉ vì client gửi lên.

### 8.2. HTTP method và các biến thể route

Kiểm kê theo cặp path và method. Ví dụ, `GET /api/orders/{id}` có thể chỉ đọc một đơn hàng, còn `DELETE /api/orders/{id}` có thể xóa hoặc hủy đơn. Mỗi method cần kiểm tra xác thực, quyền, điều kiện nghiệp vụ và log tương ứng.

Xem xét các route alias, version prefix, trailing slash, path parameter và cách proxy rewrite URL. Nếu proxy và ứng dụng chuẩn hóa đường dẫn khác nhau, một request có thể đi qua chính sách bảo vệ không như dự kiến. Kiểm thử các biến thể chỉ trong môi trường và phạm vi được phê duyệt.

### 8.3. Status code không thay thế kiểm soát truy cập

Response `401`, `403` hoặc `404` có thể giúp mô tả kết quả xử lý, nhưng chỉ nhìn status code không đủ để kết luận endpoint an toàn. Một số ứng dụng dùng `404` để không tiết lộ sự tồn tại của tài nguyên; điều này chỉ có giá trị khi server vẫn kiểm tra quyền đúng cách. Ngược lại, response `200` có thể trả trang đăng nhập hoặc thông báo lỗi, nên cần xem body và hành vi thực tế.

Không nên dựa vào CORS, `robots.txt`, referrer, tên URL khó đoán hoặc việc không có liên kết để thay thế xác thực và phân quyền. CORS kiểm soát một số hành vi đọc response từ trình duyệt, không phải cơ chế ngăn mọi client gửi request.

## 9. Rủi ro từ response và hành vi phụ

Khi xác minh URL, cần xem xét nhiều hơn nội dung chính của response:

- **Redirect:** có chuyển người dùng đến hostname ngoài dự kiến hoặc làm lộ tham số nhạy cảm không?
- **Cache:** response có chứa dữ liệu riêng nhưng bị cache công khai hoặc dùng chung không?
- **Header:** có lộ phiên bản, thông tin nội bộ hoặc cấu hình debug không cần thiết không?
- **Error handling:** lỗi có trả stack trace, query, path nội bộ hoặc dữ liệu nhạy cảm không?
- **Content type:** response có được khai báo đúng loại nội dung và được trình duyệt xử lý an toàn không?
- **Method behavior:** method không được hỗ trợ có bị từ chối rõ ràng không; method thay đổi trạng thái có kiểm tra CSRF khi phù hợp không?
- **Logging:** request đến route nhạy cảm có được ghi nhận đủ để điều tra mà không lưu token hoặc dữ liệu nhạy cảm nguyên dạng không?
- **Rate limiting:** endpoint đăng nhập, tìm kiếm, export hoặc gửi mã xác minh có giới hạn phù hợp không?

Endpoint có thể được bảo vệ bằng xác thực nhưng vẫn gây rủi ro nếu response trả quá nhiều trường, cache sai hoặc redirect chứa token trong query string. Cần đánh giá toàn bộ request-response flow.

## 10. Kiểm soát và giảm rủi ro hidden URL

Các biện pháp nên được chọn theo chức năng và mức độ nhạy cảm của route:

- **Áp dụng xác thực mặc định:** endpoint cần danh tính phải kiểm tra phiên hoặc token ở phía server.
- **Phân quyền ở từng thao tác:** kiểm tra role, scope, tenant và quyền trên đối tượng mỗi khi thực hiện hành động.
- **Giảm route không cần thiết:** tắt hoặc xóa route cũ, debug và thử nghiệm sau khi xác minh không còn consumer.
- **Giới hạn khả năng tiếp cận:** dùng gateway, private endpoint, network policy hoặc VPN cho chức năng phù hợp.
- **Tách môi trường:** không để route thử nghiệm hoặc preview truy cập dữ liệu và quyền production ngoài nhu cầu.
- **Bảo vệ URL có capability:** dùng token ngẫu nhiên đủ mạnh, phạm vi hẹp, thời hạn ngắn, có thể thu hồi và tránh rò rỉ qua log/referrer.
- **Giảm dữ liệu trả về:** chỉ trả trường cần thiết và kiểm tra quyền trên từng đối tượng.
- **Kiểm soát cache và redirect:** thiết lập cache policy phù hợp, xác minh đích redirect và không đưa secret vào URL.
- **Theo dõi và giới hạn lạm dụng:** ghi log, rate limit và cảnh báo hành vi bất thường.
- **Quản lý vòng đời route:** owner, trạng thái, phiên bản, thời hạn hỗ trợ và ngày rà soát cần được ghi nhận.

Đối với route quản trị, có thể kết hợp MFA, quyền đặc biệt có thời hạn, phê duyệt cho hành động nhạy cảm và mạng quản trị riêng. Tuy nhiên, các lớp bổ sung không loại bỏ yêu cầu server kiểm tra quyền cho từng request.

## 11. Xác minh an toàn và giới hạn kiểm thử

Khám phá hidden URL có thể vô tình chạm đến endpoint tạo dữ liệu, gửi thông báo, xử lý thanh toán hoặc thay đổi cấu hình. Vì vậy, cần phân loại request trước khi thử và xác định cách xác minh ít tác động nhất.

Thực hành phù hợp:

- Bắt đầu bằng tài liệu, mã nguồn, cấu hình và log có quyền truy cập.
- Dùng tài khoản thử nghiệm với role được xác định trước.
- Ưu tiên request chỉ đọc và dữ liệu giả.
- Với thao tác ghi, chỉ kiểm tra trên môi trường thử nghiệm hoặc dữ liệu được tạo riêng cho bài test.
- Đặt giới hạn tốc độ và số request; dừng khi có dấu hiệu ảnh hưởng dịch vụ.
- Không thử mật khẩu, token hoặc secret không thuộc quyền kiểm soát.
- Không truy cập dữ liệu người dùng khác hoặc thực hiện hành động phá hủy để chứng minh lỗi.
- Không quét hoặc kiểm thử hệ thống bên thứ ba khi chưa có ủy quyền riêng.
- Ghi lại thời gian, scope, request mẫu đã che dữ liệu nhạy cảm và kết quả quan sát.

Nếu một URL lạ được tìm thấy trong mã hoặc tài liệu, trước hết xác định owner và mục đích. Chỉ thực hiện request runtime khi route nằm trong scope, thao tác được phép và có phương án tránh thay đổi trạng thái thật.

## 12. Ví dụ: rà soát route ẩn của cổng khách hàng

Giả sử cổng khách hàng có giao diện web, Orders API, trang quản trị nội bộ và dịch vụ xuất hóa đơn. Nhóm review được phép kiểm tra staging bằng tài khoản thử nghiệm.

Từ JavaScript bundle và OpenAPI, nhóm tìm thấy một số route:

| Route | Nguồn phát hiện | Câu hỏi cần xác minh | Hướng xử lý |
|---|---|---|---|
| `/api/v2/orders/{id}` | Network panel | Có kiểm tra quyền theo đơn hàng và tenant không? | Kiểm thử bằng hai tài khoản/tenant thử nghiệm |
| `/admin/reports/export` | API definition cũ | Route còn cần thiết và có kiểm tra role phía server không? | Xác nhận owner, giới hạn quyền hoặc ngừng route |
| `/debug/config` | Route definition | Có trả thông tin cấu hình hoặc secret không? | Tắt ở production; giới hạn diagnostics nội bộ |
| `/api/invoices/{id}/download` | Frontend chunk | URL tải có giới hạn người nhận, thời hạn và cache không? | Kiểm tra quyền, signed URL và cache policy |
| `/api/v1/orders` | Access log | Phiên bản cũ có còn consumer không? | Lập kế hoạch deprecation và theo dõi sử dụng |

Nhóm đối chiếu route definition với API gateway và backend, sau đó dùng tài khoản thử nghiệm để kiểm tra hành vi chỉ đọc. Một route admin được ẩn trên giao diện nhưng backend vẫn trả dữ liệu cho tài khoản khách hàng là phát hiện cần xử lý. Nhóm ghi request và response đã che thông tin, gắn owner và đề xuất kiểm tra quyền ở server.

Đối với `/debug/config`, nhóm không cần trích xuất hoặc công bố nội dung nhạy cảm. Chỉ cần xác minh route có đang được phục vụ trong staging/production, xác định loại thông tin response và chuyển owner để tắt hoặc giới hạn theo chính sách.

Sau khi khắc phục, nhóm kiểm tra lại các route, xác nhận endpoint cũ đã bị vô hiệu hóa hoặc có kiểm soát, đồng thời cập nhật inventory để tránh phát hiện lặp lại trong các đợt review sau.

## 13. Theo dõi thay đổi và quản lý vòng đời URL

Route thay đổi khi phát hành tính năng, nâng phiên bản API, thay đổi gateway, di chuyển dịch vụ hoặc tích hợp nhà cung cấp. Inventory cần được đối chiếu với các thay đổi đó.

Các sự kiện nên theo dõi:

- Route hoặc method mới xuất hiện trong OpenAPI, router hoặc gateway.
- Hostname hoặc base path mới được công khai.
- Route debug, admin, preview hoặc thử nghiệm xuất hiện trong production.
- Endpoint cũ không còn owner hoặc không có consumer được xác nhận.
- Thay đổi chính sách xác thực, role, scope hoặc tenant.
- Thay đổi rewrite, redirect, cache hoặc ingress rule.
- Endpoint mới trả dữ liệu nhạy cảm hoặc có thao tác thay đổi trạng thái.
- Route được đánh dấu deprecated nhưng vẫn nhận request.

Có thể tích hợp kiểm tra route vào CI/CD: so sánh OpenAPI và route manifest giữa các bản phát hành, yêu cầu owner cho endpoint mới, kiểm tra middleware xác thực/phân quyền và cảnh báo route nhạy cảm được bật trong production. Tự động hóa nên tạo tín hiệu để review; ngoại lệ cần có lý do và người phê duyệt.

Một số chỉ số có thể theo dõi:

- Số route đang hoạt động chưa có owner hoặc chưa có trạng thái xác minh.
- Số route production không có chính sách xác thực/phân quyền được ghi nhận.
- Số route debug, thử nghiệm hoặc API cũ còn được phục vụ.
- Tỷ lệ endpoint nhạy cảm có kiểm tra quyền theo tài nguyên và tenant.
- Số route mới được phát hiện ngoài manifest hoặc không có thay đổi được phê duyệt.
- Thời gian từ khi phát hiện route không rõ mục đích đến khi được xác nhận hoặc loại bỏ.
- Số endpoint đã deprecate nhưng vẫn nhận request.

Không nên coi mục tiêu là giảm số lượng URL bằng mọi giá. Mục tiêu là biết rõ từng route phục vụ điều gì, ai chịu trách nhiệm và chính sách nào bảo vệ nó.

## 14. Những hiểu lầm thường gặp

- **“Không có link nghĩa là không ai truy cập được.”** URL có thể được gọi trực tiếp từ client, script hoặc HTTP request.
- **“URL khó đoán là đủ an toàn.”** URL có thể bị chia sẻ hoặc rò rỉ; dữ liệu và thao tác nhạy cảm vẫn cần quyền ở server.
- **“robots.txt chặn truy cập.”** Robots directive chỉ hướng dẫn crawler, không phải cơ chế kiểm soát truy cập.
- **“Trả 404 nghĩa là đã bảo vệ.”** Status code không chứng minh quyền được kiểm tra đúng; cần xác minh response và hành vi server.
- **“Đăng nhập rồi thì được gọi mọi endpoint.”** Xác thực không đồng nghĩa với quyền trên mọi chức năng và tài nguyên.
- **“GET được bảo vệ nên các method khác cũng an toàn.”** Mỗi method có thể đi qua handler và quyền khác nhau.
- **“Route cũ không có traffic nên có thể xóa ngay.”** Có thể còn consumer ít hoạt động hoặc tác vụ định kỳ; cần owner xác nhận trước khi ngừng.
- **“CORS ngăn mọi truy cập trái phép.”** CORS không thay thế xác thực, phân quyền hoặc kiểm soát request từ các client khác.
- **“Một lần khám phá là đủ.”** Route thay đổi theo phiên bản, feature flag, quyền người dùng và môi trường.

## 15. Checklist hidden URL review

- [ ] Domain, hostname, môi trường và giới hạn kiểm tra đã được phê duyệt chưa?
- [ ] Đã thu thập URL từ HTML, JavaScript, source map, sitemap, robots, API spec và nguồn nội bộ được phép chưa?
- [ ] Đã đối chiếu route với backend, gateway, ingress và cấu hình triển khai chưa?
- [ ] Mỗi route có method, chức năng, asset, owner và trạng thái vòng đời chưa?
- [ ] Đã phân biệt URL không được liên kết với tài nguyên thực sự được phân quyền chưa?
- [ ] Route admin, debug, diagnostics, preview và API cũ đã được rà soát chưa?
- [ ] Xác thực và phân quyền có được thực thi ở server cho từng method và tài nguyên không?
- [ ] Đã kiểm tra quyền theo tenant, owner và phạm vi dữ liệu chưa?
- [ ] Response có thể lộ dữ liệu, header, stack trace, redirect hoặc cache không phù hợp không?
- [ ] Route tải tệp, export, callback và webhook có kiểm soát riêng phù hợp không?
- [ ] Việc xác minh có dùng tài khoản/dữ liệu thử nghiệm, giới hạn tốc độ và thao tác ít tác động không?
- [ ] Phát hiện có bằng chứng đã che dữ liệu nhạy cảm, owner và khuyến nghị rõ ràng chưa?
- [ ] Route mới, route deprecated và route không rõ owner có được theo dõi trong CI/CD hoặc inventory không?
- [ ] Sau khắc phục đã retest và cập nhật trạng thái, nguồn và thời điểm xác minh chưa?

## Kết luận

Hidden URL là những đường dẫn không xuất hiện trong điều hướng thông thường nhưng vẫn có thể cung cấp chức năng hoặc dữ liệu của ứng dụng. Khi khám phá từ nguồn được phép, lập inventory theo hostname, path và HTTP method, đối chiếu với router và cấu hình triển khai, rồi xác minh xác thực và phân quyền ở server, đội ngũ có thể phát hiện route bị bỏ quên, giảm rủi ro từ chức năng quản trị hoặc debug và duy trì bề mặt tấn công web trong trạng thái có thể kiểm soát.
