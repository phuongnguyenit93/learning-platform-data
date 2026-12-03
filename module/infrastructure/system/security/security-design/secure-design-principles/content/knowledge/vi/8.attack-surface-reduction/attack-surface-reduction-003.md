# Giảm endpoint công khai để thu hẹp attack surface

## 1. Vì sao cần giảm số endpoint có thể truy cập từ Internet?

**Attack surface (bề mặt tấn công)** là tập những điểm mà tác nhân có thể tương tác với hệ thống và tìm cách khai thác. Với ứng dụng mạng, một phần quan trọng của bề mặt tấn công là các **endpoint công khai**: địa chỉ, cổng, giao thức, route hoặc chức năng có thể nhận kết nối từ một mạng không đáng tin cậy như Internet.

Ví dụ, một API thương mại điện tử cần nhận yêu cầu đặt hàng từ khách hàng. Nhưng cùng cụm hạ tầng đó có thể còn có cổng quản trị, trang debug, API đồng bộ dữ liệu nội bộ, endpoint metrics và cổng cơ sở dữ liệu. Nếu chúng cùng bị lộ ra Internet, người tấn công có thêm nhiều điểm để dò tìm lỗi, thử mật khẩu, lợi dụng cấu hình sai hoặc khai thác lỗ hổng.

**Giảm endpoint công khai** là tìm ra những điểm vào thực sự cần phục vụ từ bên ngoài, **loại bỏ hoặc đưa vào vùng truy cập có kiểm soát** những điểm còn lại, và xác nhận rằng không tồn tại đường truy cập thay thế vô tình mở lại chúng.

Trong module **Secure Design Principles**, công việc này kết nối trực tiếp với:

- **Least privilege:** chỉ chủ thể, mạng và dịch vụ có nhu cầu mới được truy cập tài nguyên tương ứng.
- **Secure by default:** endpoint không có lý do công khai được cấu hình ở trạng thái **không công khai** từ lần triển khai đầu tiên.
- **Defense in depth:** ngay cả endpoint phải công khai vẫn cần xác thực, phân quyền, kiểm tra đầu vào và những lớp bảo vệ thích hợp.
- **Fail securely:** lỗi đọc policy, lỗi cấu hình hoặc lỗi xác thực không tự động chuyển endpoint nội bộ thành endpoint công khai.
- **Trust boundary:** mỗi điểm nhận dữ liệu từ Internet sang vùng tin cậy hơn phải được xác định, giới hạn và kiểm chứng.

Mục tiêu của bài là thực hành **kiểm kê, phân loại, thiết kế phương án giảm, triển khai và kiểm thử** các endpoint công khai trước khi đưa kiến trúc vào hoạt động.

## 2. Hiểu đúng “công khai”: có xác thực vẫn có thể là public

Một endpoint được coi là **công khai về mặt mạng** khi một tác nhân từ Internet có thể gửi kết nối hoặc yêu cầu đến điểm đó, kể cả khi máy chủ trả về `401 Unauthorized` hoặc `403 Forbidden`. Việc yêu cầu đăng nhập làm giảm rủi ro nhưng không thay đổi thực tế rằng điểm xử lý kết nối **đang tiếp xúc với nguồn không đáng tin cậy**.

| Trạng thái | Ví dụ | Đặc điểm |
|---|---|---|
| **Công khai và cho phép ẩn danh** | Trang danh mục sản phẩm, endpoint đăng nhập | Người ngoài có thể kết nối và sử dụng một số chức năng không cần tài khoản |
| **Công khai nhưng có xác thực** | API hồ sơ người dùng, giỏ hàng | Người ngoài vẫn tiếp cận TLS, gateway, router, auth parser và một phần xử lý trước xác thực |
| **Chỉ cho đối tác được phép** | Webhook của nhà cung cấp thanh toán | Cần đường nhận kết nối từ bên ngoài nhưng phải giới hạn và xác minh nguồn/yêu cầu theo cơ chế phù hợp |
| **Nội bộ hoặc quản trị có kiểm soát** | Metrics chi tiết, API đồng bộ, quản lý IAM | Không cần tiếp xúc trực tiếp với Internet; chỉ những danh tính và đường mạng được phép mới tiếp cận |
| **Không còn sử dụng** | API v0, trang demo, debug route bỏ quên | Nên loại bỏ khỏi cấu hình triển khai và mã/route có hiệu lực khi đã hoàn tất vòng đời |

**DNS không quyết định tính công khai.** Không có bản ghi DNS công khai hoặc đổi tên host thành `internal-api` không có nghĩa là an toàn: địa chỉ IP public, load balancer, địa chỉ IPv6, host phụ hoặc cấu hình mặc định vẫn có thể truy cập được. Tương tự, **CORS không phải cơ chế chặn kết nối**; CORS chủ yếu quy định việc trình duyệt cho phép trang web đọc phản hồi xuyên origin trong ngữ cảnh áp dụng, còn client ngoài trình duyệt vẫn có thể gửi request.

Ngược lại, một API có thể dùng domain công khai nhưng được bảo vệ ở lớp mạng và danh tính để chỉ một nhóm có thể kết nối. Khi đánh giá, luôn kiểm tra **đường đi thực tế của lưu lượng**, không kết luận chỉ từ tên miền hoặc giao diện.

## 3. Kiểm kê chính xác những điểm vào đang tồn tại

Không thể giảm bề mặt tấn công nếu chưa biết mình đang công khai những gì. Danh mục endpoint cần dựa trên cả **thiết kế khai báo** và **trạng thái triển khai thực tế**.

### 3.1. Những nguồn thường tạo ra endpoint

- **Ingress, API gateway, reverse proxy, load balancer:** host, path, method, TLS listener, default backend và quy tắc chuyển tiếp.
- **Dịch vụ ứng dụng:** HTTP API, GraphQL, WebSocket, gRPC, route legacy, endpoint callback, trang tải tệp.
- **Hạ tầng container/orchestrator:** Service kiểu `LoadBalancer` hoặc `NodePort`, ingress controller, host port, host network, cổng management.
- **Cloud service:** API endpoint được nhà cung cấp cấp sẵn, function URL, storage website/public object, managed database có public network access, queue/event endpoint.
- **Giao diện vận hành:** dashboard, admin UI, công cụ chẩn đoán, `/metrics`, `/debug`, `/actuator`, `/swagger`, `/openapi.json`, log viewer.
- **Tài nguyên bị bỏ quên:** môi trường staging, server cũ, domain phụ, endpoint của phiên bản trước, tài khoản demo hoặc route bật cho một lần xử lý sự cố.
- **Giao thức và giao diện ngoài HTTP:** SSH, remote desktop, cổng database, message broker, DNS hoặc các dịch vụ mạng khác nếu có khả năng kết nối từ Internet.

Một endpoint cần được ghi bằng **giao thức + địa chỉ/host + cổng + route/method + môi trường**. Chỉ liệt kê URL gốc của ứng dụng sẽ bỏ sót các route và các cổng khác trên cùng hạ tầng.

### 3.2. Mẫu bảng kiểm kê

| ID | Endpoint/đường vào | Môi trường | Người dùng hợp lệ | Mức lộ hiện tại | Quyết định sơ bộ |
|---|---|---|---|---|---|
| E01 | `GET /v1/catalog` | Production | Khách hàng chưa đăng nhập | Public, ẩn danh | Giữ public với bảo vệ chống lạm dụng phù hợp |
| E02 | `POST /v1/orders` | Production | Khách hàng đã xác thực | Public, có auth | Giữ public, kiểm tra quyền và dữ liệu |
| E03 | `POST /internal/rebuild-index` | Production | Worker tìm kiếm | Public do cấu hình gateway sai | Bỏ tuyến public, chuyển luồng private |
| E04 | `GET /admin/users` | Production | Nhân viên vận hành có thẩm quyền | Public, có auth | Tách khỏi Internet-facing router |
| E05 | `GET /metrics` | Production | Hệ thống giám sát | Public, không auth | Giới hạn chỉ cho collector |
| E06 | `GET /debug/pprof` | Staging | Nhóm phát triển | Public | Tắt mặc định; bật có điều kiện nếu thực sự cần |
| E07 | `POST /webhooks/payment` | Production | Nhà cung cấp thanh toán | Public theo yêu cầu tích hợp | Giữ theo cơ chế xác minh webhook, quyền tối thiểu |
| E08 | Cổng database `5432/TCP` | Staging | Ứng dụng và nhóm vận hành | Public | Đóng đường public, dùng kết nối riêng |

Đây là **dữ liệu minh họa** để tập phân loại, không mô tả hạ tầng cụ thể. Trong bảng thật cần bổ sung **owner**, nguồn cấu hình, tài sản được truy cập, mức nhạy cảm, ngày rà soát, bằng chứng kiểm thử và hạn xử lý.

### 3.3. Xác nhận trạng thái ngoài thực tế

Một danh mục chỉ đọc từ source code hoặc manifest có thể thiếu endpoint được mở thủ công, tài nguyên chưa xóa, route được thêm bởi proxy hoặc cấu hình của môi trường khác. Cần phối hợp:

1. Kiểm kê nguồn khai báo: route registry, OpenAPI, ingress/gateway, firewall, load balancer, service discovery và IaC.
2. Đối chiếu với tài nguyên hiệu lực tại môi trường triển khai: listener, địa chỉ public, rule chuyển tiếp, service/cloud endpoint, chính sách mạng.
3. Kiểm thử từ **điểm quan sát ngoài mạng tin cậy** trên những hệ thống mà nhóm sở hữu hoặc được phép đánh giá, bao gồm IPv4, IPv6 và host/địa chỉ phụ nếu hiện hữu.
4. So sánh tập **dự kiến công khai** với tập **thực sự tiếp xúc**; xử lý mọi ngoại lệ không có chủ sở hữu hoặc lý do nghiệp vụ.

Không có kết quả kiểm thử từ bên ngoài thì kết luận “endpoint đã private” mới chỉ là **giả định thiết kế**.

## 4. Phân loại theo nhu cầu nghiệp vụ và ranh giới tin cậy

Đừng chặn tất cả endpoint một cách máy móc. Cần phân tích **ai là người gọi thực tế**, **họ ở đâu**, **hành động nào được phép**, **dữ liệu nào đi qua** và **đường thay thế có an toàn hơn không**.

| Loại chức năng | Cần Internet trực tiếp? | Phương án kiến trúc điển hình |
|---|---|---|
| Website và API khách hàng | Có, nếu phục vụ khách bên ngoài | Public ingress/gateway tối thiểu; auth và authorization tại ứng dụng |
| Callback/webhook từ dịch vụ ngoài | Có thể có | Một endpoint nhận sự kiện tối thiểu; kiểm tra chữ ký/token, timestamp/replay và hạn quyền theo đối tác |
| API giữa các microservice | Thường không | Private network, service discovery nội bộ, danh tính workload và chính sách gọi dịch vụ |
| API quản trị production | Thường không cần public tự do | Kênh quản trị có kiểm soát như identity-aware proxy, VPN hoặc private access; xác thực mạnh và phân quyền |
| Metrics và debug | Thường không | Collector nội bộ, tắt route debug mặc định, chỉ bật tạm thời theo quyền và thời hạn |
| Database, cache và message broker | Thường không | Đường mạng riêng, ACL/IAM, TLS phù hợp, hạn chế truy cập theo client thực |
| Endpoint legacy | Chỉ trong thời gian chuyển đổi nếu còn khách dùng | Kế hoạch loại bỏ có mốc, đo usage, cảnh báo, tắt và kiểm thử hồi quy |

**Đưa một endpoint vào mạng nội bộ chưa đủ để đảm bảo an toàn.** Các workload nội bộ có thể bị chiếm, giả mạo hoặc cấu hình sai. Vẫn cần xác thực giữa dịch vụ, phân quyền theo tài nguyên và hành vi **deny by default**; giảm khả năng Internet chạm trực tiếp tới endpoint là một lớp bảo vệ bổ sung.

### 4.1. Khi nào giữ endpoint công khai?

Một endpoint có lý do để công khai khi **tác nhân hợp lệ thực sự ở ngoài mạng tin cậy** và không có phương án truy cập riêng tương xứng với nhu cầu. Dù vậy, việc giữ công khai phải là quyết định có chủ sở hữu, yêu cầu an toàn, giới hạn dữ liệu và kiểm thử.

Ví dụ: endpoint đăng nhập bắt buộc người chưa đăng nhập gửi thông tin xác thực. Vì thế không thể yêu cầu đã đăng nhập mới được kết nối tới nó, nhưng có thể giảm bề mặt tấn công bằng cách chỉ công khai chức năng xác thực cần thiết, hạn chế thông tin lỗi, bảo vệ trước lạm dụng và tách API quản trị danh tính ra khỏi luồng công khai.

### 4.2. Khi nào cần xóa thay vì chỉ bảo vệ?

Một route cũ không còn consumer thực tế nên **được ngừng phục vụ** theo kế hoạch di trú, thay vì đặt thêm lớp WAF và duy trì mã lỗi thời. Một dashboard debug không phục vụ mục tiêu vận hành thường nên bị tắt. Mỗi component không còn chạy đồng nghĩa nhóm vận hành ít phải vá lỗi, theo dõi và bảo vệ hơn.

**Không được coi endpoint chỉ “khó đoán” là đã ẩn.** Tên route ngẫu nhiên hoặc URL bí mật dễ bị lộ từ log, trình duyệt, tài liệu và liên kết chia sẻ; nó không phải biện pháp phân quyền đáng tin.

## 5. Chiến lược giảm endpoint công khai theo mức ưu tiên

### 5.1. Loại bỏ điểm vào không còn cần thiết

Kiểm tra caller và telemetry trong một khoảng đại diện, làm việc với owner và nhóm phụ thuộc, thông báo kế hoạch ngừng hỗ trợ, rồi xóa route khỏi registry/gateway và dừng listener hoặc hạ tầng không còn dùng. Sau đó xác nhận lưu lượng đã dừng và không có endpoint tương đương còn mở.

Đối với route legacy, nên có **lộ trình ngừng sử dụng** cùng phép thử khách hàng tương ứng. Chỉ xóa DNS không đảm bảo IP hay đường host khác đã đóng.

### 5.2. Chuyển chức năng nội bộ vào đường mạng riêng

Với job định kỳ, đồng bộ dữ liệu hoặc API dành riêng cho microservice:

- Dùng private endpoint, private subnet, kết nối nội bộ hoặc service-to-service routing phù hợp.
- Không tạo public load balancer hay Internet-facing ingress khi không cần.
- Chỉ cho các nguồn/workload được phép tiếp cận port và service tương ứng.
- Xác thực danh tính workload và kiểm tra scope của hành động; không lấy “nội bộ” làm lý do cấp quyền rộng.

Một dịch vụ `ClusterIP` trong Kubernetes thường chỉ có địa chỉ dịch vụ nội cụm, nhưng **vẫn có thể được công khai bởi Ingress, gateway, proxy hoặc đường kết nối khác**. Phải kiểm tra toàn bộ đường đi trước khi kết luận tính riêng tư.

### 5.3. Tách giao diện công khai khỏi giao diện quản trị

Nếu public API và admin API dùng chung một ứng dụng, việc gateway chuyển tiếp toàn bộ `/api/*` có thể vô tình đưa cả route quản trị lên Internet. Có thể tách chúng theo **router, service, host hoặc chính sách mạng**, và công khai chỉ những chức năng được phép.

**Gộp endpoint** đôi khi giúp đơn giản hóa hạ tầng nhưng không tự giảm rủi ro: một gateway với wildcard path hoặc một GraphQL endpoint có quyền truy vấn quá rộng vẫn có bề mặt chức năng lớn. Cần xét **tập hành động và tài nguyên được phơi lộ**, không chỉ số URL.

### 5.4. Vô hiệu hóa chức năng nguy hiểm theo mặc định

Các route debug, profiling, dữ liệu môi trường, tài liệu API nội bộ, tính năng demo và giao diện cài đặt nên được tắt mặc định nếu không phục vụ sản phẩm. Nếu thực sự cần mở, phải có điều kiện rõ về **người được phép**, **mạng**, **thời hạn**, **audit** và **cách đóng lại**.

### 5.5. Giữ endpoint bắt buộc công khai nhưng thu hẹp năng lực

Với API khách hàng và webhook, hãy giới hạn:

- Các path, HTTP method, giao thức và kích thước payload thật sự cần.
- Hành động theo đối tượng và phạm vi quyền; không chuyển thông tin client tự khai thành đặc quyền.
- Khả năng truy cập tài nguyên nội bộ qua proxy, callback URL hoặc chức năng fetch từ URL.
- Thời gian sống của credential, URL tải, token hoặc thao tác đặc quyền.
- Tốc độ và tài nguyên tiêu thụ theo rủi ro; cơ chế phát hiện và phản ứng với lạm dụng.

Một endpoint công khai có xác thực vẫn cần **kiểm tra quyền trên mỗi tài nguyên**. Việc giảm đường vào mạng không thay thế xử lý BOLA/IDOR, SSRF hay kiểm soát dữ liệu.

## 6. Thiết kế trước và sau: nền tảng bán hàng nhiều tenant

Giả sử một nền tảng SaaS có các chức năng:

- `GET /v1/catalog`: danh mục công khai.
- `POST /v1/orders`, `GET /v1/orders/{id}`: khách đã đăng nhập dùng để quản lý đơn hàng.
- `POST /internal/reprice-all`: worker thay đổi giá theo lịch.
- `POST /admin/grant-role`: quản trị viên điều chỉnh vai trò.
- `GET /metrics` và `GET /debug/vars`: giám sát, chẩn đoán.
- Cơ sở dữ liệu lưu đơn hàng và hệ thống queue xử lý nền.

### 6.1. Kiến trúc trước khi thu hẹp

Một Internet-facing load balancer chuyển tiếp wildcard `/*` tới ứng dụng chứa **tất cả** route. Database vô tình có một địa chỉ mạng công khai để “tiện hỗ trợ”. Admin API yêu cầu token nhưng trình xử lý và thư viện liên quan vẫn tiếp xúc Internet.

~~~mermaid
flowchart LR
    I["Internet / tác nhân ít tin cậy"] --> LB["Public Load Balancer<br/>route /*"]
    LB --> APP["Ứng dụng có public + admin<br/>+ debug + metrics + internal API"]
    APP --> DB[("Database")]
    I -.->|"Đường DB public do cấu hình"| DB
~~~

Những rủi ro cần xử lý gồm route quản trị hoặc debug bị phát hiện, API nội bộ có logic phân quyền yếu, wildcard đưa thêm route mới ra Internet mà không qua đánh giá, và database có đường tiếp cận không cần thiết.

### 6.2. Kiến trúc sau khi thu hẹp

~~~mermaid
flowchart LR
    I["Internet"] --> GW["Public Gateway<br/>chỉ các route được duyệt"]
    GW --> PUB["Public API<br/>catalog, orders"]
    PUB --> DB[("Private Database")]
    PUB --> Q["Internal Queue"]
    Q --> WORK["Internal Worker"]
    WORK --> DB
    OPS["Operator đã xác thực"] --> ACCESS["Kênh quản trị kiểm soát<br/>private / identity-aware"]
    ACCESS --> ADMIN["Admin API"]
    MON["Internal monitoring"] --> METRICS["Metrics endpoint nội bộ"]
    ADMIN --> DB
~~~

Các thay đổi có ý nghĩa:

1. **Chỉ chức năng thực sự cần phục vụ khách hàng** đi qua Internet-facing gateway.
2. Admin API có đường truy cập quản trị riêng, yêu cầu danh tính và quyền phù hợp.
3. Worker, queue, database và metrics chỉ có kết nối theo luồng nghiệp vụ được phê duyệt.
4. Debug route bị tắt trong production hoặc chỉ bật tạm thời bằng thủ tục có kiểm soát.
5. Chính sách ứng dụng và dữ liệu vẫn áp dụng **least privilege** và **fail securely**, kể cả khi lưu lượng xuất phát từ nội bộ.

Sơ đồ là **đích thiết kế**, chưa phải bằng chứng rằng hạ tầng đã thực thi đúng. Kết quả kiểm tra cấu hình và kết nối từ mạng ngoài mới xác nhận các đường đó đã thực sự đóng.

## 7. Chuyển mục tiêu thành requirement có thể kiểm thử

| ID | Requirement | Kiểm chứng chấp nhận |
|---|---|---|
| AS-01 | Chỉ các route khách hàng nằm trong danh sách được phê duyệt có thể tiếp cận qua Internet-facing gateway | So sánh route hiệu lực và thử kết nối tới các route public/ngoài allowlist |
| AS-02 | API quản trị không có đường kết nối trực tiếp từ Internet không được cấp phép | Thử qua host, IP, load balancer và cổng đã kiểm kê từ nguồn ngoài |
| AS-03 | `/metrics`, `/debug/*` và chức năng quản lý nội bộ không được public mặc định | Kiểm tra cấu hình runtime và thử endpoint trên các đường public |
| AS-04 | Database, queue và dịch vụ nền chỉ được truy cập qua các luồng mạng cần thiết | Kiểm tra policy/route hiệu lực và thử truy cập bằng danh tính/nguồn trái phép |
| AS-05 | Bổ sung route mới không tự biến route đó thành public nếu chưa được duyệt | Kiểm thử CI với một route không nằm trong allowlist; review thay đổi gateway |
| AS-06 | API bắt buộc công khai phải kiểm tra xác thực, quyền theo tài nguyên và hành vi lỗi an toàn theo nghiệp vụ | Test ẩn danh, sai tenant, thiếu quyền, timeout của thành phần phân quyền |
| AS-07 | Webhook công khai được giới hạn chức năng và xác minh tính hợp lệ của thông điệp | Test chữ ký/token sai, nội dung bị sửa, replay và không có side effect |
| AS-08 | Những đường public bị loại bỏ không bị mở lại sau restart, upgrade, rollback hoặc triển khai replica mới | Kiểm thử hồi quy và đối chiếu cấu hình sau từng thay đổi |
| AS-09 | Chênh lệch giữa danh mục endpoint và trạng thái thực tế có owner và kế hoạch xử lý | Báo cáo inventory/exposure diff, bằng chứng đóng hoặc chấp nhận rủi ro |

Định nghĩa “không công khai” cần chỉ rõ **phạm vi mạng cần ngăn**. Một ứng dụng có thể cần chấp nhận kết nối từ đối tác qua private connection nhưng không từ Internet chung. Viết requirement mơ hồ “ẩn endpoint” khiến việc kiểm thử dễ sai hướng.

## 8. Triển khai giảm bề mặt tấn công ở nhiều lớp

### 8.1. Lớp DNS, IP, network và load balancer

Hãy xử lý tại nơi đường vào thực sự hình thành:

- Gỡ listener, mapping public IP và load balancer không còn dùng khi phù hợp.
- Đặt hệ thống dữ liệu và dịch vụ nội bộ trong mạng riêng, giới hạn inbound tại firewall/security group/network policy.
- Rà soát port, phương thức truy cập IPv4 và IPv6, địa chỉ mặc định của cloud và các kết nối trực tiếp bypass gateway.
- Chỉ mở đường mạng dành cho API khách hàng và tích hợp ngoài đã được chấp thuận.

**Xóa DNS, dùng tên miền bí mật hoặc giới hạn CORS không thay thế policy mạng.** Nhiều hệ thống có thể truy cập trực tiếp qua IP hoặc host phụ, và client không phải trình duyệt không bị ràng buộc như mã JavaScript chạy trong trình duyệt.

### 8.2. Lớp ingress/API gateway

Gateway có thể xác định tuyến public và chặn những tuyến khác. Phải lưu ý:

- Wildcard path, default backend, rewrite, route ưu tiên và host fallback có thể tạo đường truy cập ngoài dự kiến.
- Một rule kiểu prefix `/v1/` có thể chuyển tiếp cả endpoint mới dưới prefix đó; **phân tách dịch vụ và kiểm tra route tại ứng dụng** vẫn cần thiết.
- Phải kiểm soát HTTP method và host nếu policy yêu cầu, bao gồm websocket upgrade hoặc giao thức phụ.
- Thay đổi cấu hình cần review và kiểm thử, tránh tự mở tuyến khi ứng dụng thêm route mới.

Ví dụ manifest Kubernetes **minh họa** phân tách backend khách hàng và backend quản trị:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: public-api
spec:
  type: ClusterIP
  selector:
    app: public-api
  ports:
    - port: 8080
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: internal-admin
spec:
  type: ClusterIP
  selector:
    app: internal-admin
  ports:
    - port: 8080
      targetPort: 8080
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: public-api-ingress
spec:
  ingressClassName: public-nginx
  tls:
    - hosts:
        - api.example.test
      secretName: api-example-tls
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /v1/
            pathType: Prefix
            backend:
              service:
                name: public-api
                port:
                  number: 8080
~~~

Manifest này **không phải cấu hình production đủ dùng**. Nó minh họa rằng chỉ service `public-api` có rule Ingress; service `internal-admin` không được đưa vào Ingress công khai này. Cần xác minh thêm:

- Ingress class thực tế, TLS secret và chính sách kết nối; các Ingress/gateway/load balancer **khác** có thể vẫn mở đường vào `internal-admin`.
- Service `ClusterIP` không làm API tự an toàn trước truy cập nội bộ; cần xác thực, phân quyền, policy mạng và danh tính workload.
- Prefix `/v1/` mở cả những route tương lai được tạo dưới prefix này trong `public-api`. Bộ router ứng dụng phải kiểm soát chặt **chức năng nào được phép công khai**.
- Cấu hình network policy có thực thi phụ thuộc hạ tầng/CNI; cần kiểm tra tại cluster mục tiêu.

### 8.3. Lớp ứng dụng: tách năng lực, không chỉ tách URL

Một router công khai nên chỉ đăng ký các handler phục vụ Internet và các chức năng bắt buộc công khai. Handler quản trị, tác vụ nội bộ và debug có thể sống ở service/entrypoint riêng để giảm nguy cơ một cấu hình proxy sai lộ toàn bộ chức năng.

Ví dụ pseudocode cho quy tắc đăng ký chức năng:

~~~text
public_api:
  GET  /v1/catalog         -> anonymous_allowed + anti_abuse
  POST /v1/orders          -> authenticated + order:create
  GET  /v1/orders/{id}     -> authenticated + object_authorization

internal_worker_api:
  POST /internal/reprice   -> workload_identity + authorized_scope

admin_api:
  POST /admin/grant-role   -> operator_identity + privileged_authorization

debug:
  disabled_in_production_by_default: true
~~~

Đây là **mô hình thiết kế**, không phải syntax cấu hình của một framework cụ thể. Phải kiểm tra route có hiệu lực thực tế, vì một ứng dụng vẫn có thể đăng ký handler ngoài danh sách trên qua module, plugin hoặc cơ chế auto-discovery.

Đối với API public, phân quyền cần xét **từng đối tượng** (ví dụ đơn hàng nào thuộc quyền của người gọi). Ẩn route quản trị không thay thế giới hạn quyền; ngược lại, yêu cầu token ở route quản trị không đủ lý do giữ nó public nếu không có nhu cầu truy cập trực tiếp từ Internet.

### 8.4. Webhook và chức năng buộc nhận lưu lượng ngoài

Webhook cần public trong một số mô hình tích hợp, nên phải thu nhỏ phạm vi tác động thay vì cố nội bộ hóa hoàn toàn:

1. Chỉ expose endpoint nhận sự kiện bắt buộc, không đưa cùng route các chức năng quản trị.
2. Xác minh cơ chế do đối tác hỗ trợ như chữ ký HMAC hoặc xác thực hợp lệ; tính toán trên dữ liệu yêu cầu chính xác theo quy ước giao thức.
3. Chống replay bằng timestamp, event ID hoặc nonce theo quy tắc tích hợp; bảo đảm xử lý idempotent khi đối tác gửi lại.
4. Áp dụng giới hạn payload, độ dài, timeout và định dạng, giảm nguy cơ lạm dụng tài nguyên.
5. Đẩy công việc vào queue với **quyền tối thiểu**; không cho dữ liệu webhook tự khai quyết định quyền thay cho policy nội bộ.

Nếu chỉ giới hạn theo IP nguồn, cần hiểu IP có thể thay đổi và IP allowlist không thay thế xác minh thông điệp khi nghiệp vụ yêu cầu. Không nên coi mọi request từ “đối tác tin cậy” đều có quyền thực thi vô hạn.

## 9. Kiểm thử từ ngoài Internet và bên trong mạng

Một endpoint được xem là giảm thành công khi **kết nối hoặc hành động ngoài phạm vi thực sự thất bại**, trong khi luồng hợp lệ vẫn hoạt động.

### 9.1. Ma trận thử nghiệm

| Test | Điểm quan sát | Kịch bản | Kỳ vọng |
|---|---|---|---|
| T01 | Client Internet, ẩn danh | `GET /v1/catalog` | Thành công trong giới hạn được thiết kế |
| T02 | Client Internet, chưa đăng nhập | `POST /v1/orders` | Từ chối phù hợp, không tạo đơn hàng |
| T03 | Client Internet, có token hợp lệ | Đọc đơn hàng người khác qua ID | Bị từ chối theo quyền đối tượng, không lộ dữ liệu |
| T04 | Client Internet | `POST /internal/reprice-all` | Không tiếp cận được chức năng nội bộ hoặc bị chặn tại đường public |
| T05 | Client Internet | `POST /admin/grant-role` | Không truy cập được qua public gateway/host/port |
| T06 | Client Internet | `GET /metrics`, `/debug/vars` | Không lộ dữ liệu giám sát hoặc debug |
| T07 | Client Internet | Kết nối thẳng database/queue public IP hoặc cổng đã kiểm kê | Không có đường kết nối ngoài chính sách |
| T08 | Worker nội bộ đúng danh tính | Chạy tác vụ tái tính giá được phép | Hoạt động và chỉ sửa dữ liệu trong scope |
| T09 | Workload nội bộ không có quyền | Thử gọi quản trị hoặc đọc dữ liệu ngoài scope | Bị từ chối dù cùng mạng |
| T10 | Tích hợp ngoài hợp lệ | Webhook đúng chữ ký và ngữ cảnh | Được tiếp nhận theo nghiệp vụ |
| T11 | Tích hợp ngoài giả mạo | Webhook sai chữ ký/replay | Bị từ chối hoặc bỏ qua, không có side effect |
| T12 | Kiến trúc mới sau release | Thêm route `/v1/internal-admin` vào `public-api` | Cổng kiểm soát báo thay đổi không được duyệt; không tự mở chức năng |
| T13 | Môi trường mới/rollback | Triển khai lại và thử các đường cũ | Các endpoint đã loại bỏ không xuất hiện trở lại |
| T14 | Client Internet | Thử host phụ, địa chỉ IP trực tiếp, IPv6 nếu có | Không bypass được cơ chế chặn public |

**Mã HTTP không phải luôn là kết quả quyết định duy nhất.** Ví dụ một API quản trị trả `403` có thể nghĩa là request đã tới ứng dụng quản trị nhưng bị chặn ở lớp auth. Nếu requirement yêu cầu **không tiếp xúc Internet ở lớp mạng**, cần xác minh kết nối không được chuyển tiếp đến backend nội bộ qua public path. Cần theo dõi gateway/access log và mạng ứng dụng khi kiểm tra trong môi trường được phép.

### 9.2. Ví dụ phép thử kết nối cơ bản

Đoạn lệnh sau chỉ mang tính minh họa với tên miền thử nghiệm:

~~~bash
# Đường khách hàng được phép truy cập ẩn danh.
curl -i https://api.example.test/v1/catalog

# API cần đăng nhập: phải từ chối yêu cầu không có danh tính hợp lệ.
curl -i -X POST https://api.example.test/v1/orders

# Không được có route công khai cho quản trị hoặc debug.
curl -i https://api.example.test/admin/grant-role
curl -i https://api.example.test/debug/vars
~~~

Không thể dựa riêng vào `404` để khẳng định backend không có cổng public khác; cần đối chiếu listener, host/rule, policy mạng và kiểm thử từ một điểm ngoài mạng tin cậy. Chỉ đánh giá địa chỉ và dịch vụ thuộc quyền quản lý hoặc đã được cho phép kiểm thử.

### 9.3. Kiểm tra khi xảy ra lỗi và cấu hình thay đổi

Các tình huống quan trọng để thử:

- Gateway không tải được file route/policy: **không** mặc nhiên chuyển thành forward mọi request.
- Tính năng debug cần secret cấu hình nhưng secret thiếu: route không được tự bật.
- Có thêm replica mới: route và quyền mạng phải giống chính sách được phê duyệt.
- Nâng cấp image/chart: giá trị mặc định mới không mở cổng, webhook hay admin endpoint.
- Một Ingress bị xóa nhưng còn load balancer hoặc ingress khác: xác định và đóng đường còn lại.
- Một dịch vụ đổi tên hoặc chuyển namespace: policy không cho truy cập từ nơi không được phép vì quy tắc quá rộng.

Kiểm thử âm tính nên xác nhận **không có side effect**: không thay đổi quyền, không sinh job, không đọc dữ liệu, không tạo URL tải do một request bị từ chối.

## 10. Đưa yêu cầu vào CI/CD và quản lý thay đổi

Không nên chỉ làm việc thu hẹp một lần. Route, Ingress, service, cloud resource và domain phát sinh liên tục theo các thay đổi ứng dụng.

Một workflow có thể như sau:

~~~mermaid
flowchart TD
    A["Thay đổi route / hạ tầng"] --> B["Sinh inventory từ mã và IaC"]
    B --> C{"Có endpoint public mới<br/>hoặc mở rộng phạm vi?"}
    C -- "Có" --> D["Owner và security review<br/>yêu cầu / trust boundary"]
    C -- "Không" --> E["Kiểm tra policy tĩnh"]
    D --> E
    E --> F["Triển khai ở môi trường thử"]
    F --> G["Kiểm tra cấu hình hiệu lực<br/>và thử truy cập từ ngoài"]
    G --> H{"Đạt yêu cầu?"}
    H -- "Không" --> I["Sửa hoặc loại bỏ đường lộ"]
    I --> B
    H -- "Có" --> J["Triển khai có kiểm soát"]
    J --> K["Đối chiếu định kỳ / phát hiện drift"]
~~~

### 10.1. Policy gate có thể kiểm tra những gì?

- Một `LoadBalancer`, public IP, ingress hoặc function URL mới **phải có owner và mục đích nghiệp vụ**.
- Không tạo public route tới service có nhãn phân loại `internal`, `admin` hoặc `debug` nếu không có ngoại lệ có thẩm quyền.
- Rule wildcard/default backend phải được xét xem có chuyển tiếp tới chức năng không được duyệt không.
- Các cổng database, broker và debug không được public theo baseline.
- Endpoint được chấp thuận phải có yêu cầu về xác thực/phân quyền, giao thức và giám sát theo mức rủi ro.
- Nếu thiếu dữ liệu kiểm tra cần thiết, thay đổi rủi ro cao phải được đưa vào trạng thái **chờ xác minh**, không tự coi là đạt.

Đánh giá static policy trên IaC giúp phát hiện lỗi sớm, nhưng cần thêm **runtime checks** vì trạng thái ngoài thực tế có thể khác bản khai báo do chỉnh sửa thủ công, controller hoặc triển khai cũ.

### 10.2. Bằng chứng quyết định nên lưu

| Bằng chứng | Công dụng |
|---|---|
| Inventory trước/sau có owner và mức phân loại | Thấy endpoint nào được xóa, chuyển private hoặc vẫn public có lý do |
| Sơ đồ đường mạng và trust boundary | Giải thích nguồn truy cập và vị trí đặt control |
| ADR hoặc security design review | Ghi phương án, đánh đổi, lý do giữ/chặn endpoint và rủi ro tồn dư |
| Diff IaC/gateway/router | Đối chiếu thay đổi cấu hình dự kiến |
| Kết quả test truy cập ngoài và trong mạng | Xác nhận hành vi hiệu lực ở môi trường/phiên bản cụ thể |
| Log điều tra và cảnh báo exposure drift | Phát hiện endpoint mới hoặc route bất thường sau triển khai |

Mỗi bằng chứng phải chỉ rõ **ngày, phiên bản, môi trường, route/host/IP/port được kiểm tra và kết quả quan sát**. Một ảnh chụp `ingress.yaml` không đủ chứng minh endpoint không tiếp cận được từ bên ngoài.

## 11. Đánh giá hiệu quả và các đánh đổi

### 11.1. Không nên chỉ đếm số URL

Một ứng dụng có 5 route nhưng một route cho phép chạy câu lệnh tùy ý trên máy chủ có thể nguy hiểm hơn ứng dụng có 50 route đọc dữ liệu công khai hạn chế. **Số lượng endpoint công khai** là chỉ số kiểm kê hữu ích, không phải phép đo đầy đủ của rủi ro.

Có thể đánh giá theo:

- **Số endpoint/port công khai không có lý do được chấp thuận**: mục tiêu là 0 theo phạm vi kiểm kê.
- **Số route quản trị, debug và data service bị phơi lộ**: ưu tiên xử lý theo mức nhạy cảm và khả năng khai thác.
- **Độ phủ inventory**: bao nhiêu môi trường, giao thức, host và địa chỉ đã được đối chiếu.
- **Thời gian phát hiện và khắc phục lộ endpoint mới**: đo hiệu quả kiểm soát thay đổi và giám sát.
- **Độ phủ kiểm thử âm tính**: bao nhiêu đường truy cập công khai bị từ chối đúng như yêu cầu.
- **Các rủi ro tồn dư của endpoint bắt buộc public**: mức phân quyền, giới hạn dữ liệu, bảo vệ trước lạm dụng và khả năng ứng phó.

### 11.2. Những đánh đổi cần ghi trong thiết kế

| Quyết định | Lợi ích | Đánh đổi cần quản lý |
|---|---|---|
| Xóa API v0 | Giảm mã và điểm vào cần duy trì | Có thể ảnh hưởng client cũ; cần kế hoạch chuyển đổi |
| Tách API quản trị sang mạng riêng | Loại đường chạm trực tiếp từ Internet | Cần giải pháp truy cập cho người vận hành và dự phòng khi sự cố |
| Tách public và internal service | Giảm nguy cơ wildcard route lộ chức năng nhạy cảm | Thêm chi phí triển khai, định tuyến và vận hành |
| Dùng danh tính dịch vụ và policy mạng chi tiết | Giảm phạm vi khi một workload bị chiếm | Quản lý rule phức tạp hơn; cần test đường nghiệp vụ hợp lệ |
| Khóa route bằng allowlist | Ngăn chức năng mới tự public | Cần cập nhật danh sách và kiểm thử khi sản phẩm bổ sung API |

Việc đóng endpoint không có kế hoạch có thể làm gián đoạn tích hợp còn sử dụng. Hãy đánh giá dependencies và có lộ trình rollout/rollback **mà không mở lại những đường nguy hiểm mặc định**.

## 12. Những sai lầm thường gặp

### “Đã có WAF nên không cần đóng endpoint thừa”

WAF có thể lọc một số kiểu lưu lượng, nhưng vẫn cho phép Internet chạm tới lớp xử lý và không tự ngăn lỗi nghiệp vụ hay cấu hình. Một endpoint không cần public nên được loại bỏ hoặc đưa về đường private thích hợp, thay vì duy trì chỉ vì có WAF.

### “Đã bật login nên admin API không còn là public”

Một endpoint admin có `401` với người chưa đăng nhập vẫn có thể đang tiếp xúc Internet. Cần đánh giá có nhu cầu mở từ bên ngoài không; nếu không, đặt thêm ranh giới mạng và kênh quản trị có kiểm soát.

### “Chỉ cần xóa DNS record”

Public IP, load balancer, listener hoặc route host mặc định có thể vẫn hoạt động. Cần đóng đường tại các tầng thực sự tạo kết nối và xác minh từ bên ngoài.

### “Đã chuyển sang ClusterIP nên chắc chắn private”

Ingress/gateway hoặc proxy khác có thể vẫn route tới service đó; các workload nội bộ bị xâm phạm cũng có thể gọi. Cần kiểm tra kết nối có hiệu lực và phân quyền giữa dịch vụ.

### “Không có link trên UI thì không ai biết endpoint”

Route có thể được tìm thấy từ script, log, OpenAPI, bundle frontend, lịch sử hoặc dò tìm. **Security by obscurity** không thay thế phân quyền và giảm bề mặt tấn công.

### “Cho phép cả `/api/*` để đỡ cập nhật gateway”

Tuyến wildcard có thể công khai API nội bộ được thêm sau này. Dùng phân tách service và kiểm soát chặt route được phép; đặt gate đánh giá khi có thay đổi.

### “Chặn bên ngoài thì không cần auth ở nội bộ”

Workload nội bộ có thể bị giả mạo hoặc chiếm quyền. Cần least privilege, danh tính workload và kiểm tra quyền trên tài nguyên ngay cả trong private network.

### “Scan một lần và báo đã an toàn”

Endpoint thay đổi theo phiên bản, môi trường và hạ tầng. Kết quả test chỉ xác nhận **thời điểm và phạm vi đã quan sát**; cần kiểm soát drift và kiểm thử lại khi có thay đổi.

## 13. Bài tập thực hành: giảm endpoint công khai cho dịch vụ thanh toán

Một nhóm triển khai hệ thống thanh toán với:

1. `POST /api/payments`: khách hàng đã xác thực tạo thanh toán.
2. `GET /api/payments/{id}`: khách hàng xem giao dịch thuộc quyền của mình.
3. `POST /api/internal/reconcile`: job đối soát chạy mỗi giờ.
4. `POST /api/admin/refund-any`: bộ phận vận hành hoàn tiền theo quyền.
5. `GET /api/debug/config`: endpoint kiểm tra cấu hình tạm thời.
6. `POST /api/webhooks/provider`: nhà cung cấp gửi kết quả thanh toán.
7. Database có public IP để kỹ sư kết nối hỗ trợ.

Gateway hiện chuyển tiếp mọi `/api/*` tới cùng một ứng dụng. Admin route có JWT auth nhưng không có giới hạn mạng. Debug route tắt ở production profile, song có thể bật bằng một biến môi trường. Database yêu cầu mật khẩu và vẫn có cổng public.

**Yêu cầu:**

1. Phân loại endpoint nào cần public, cần private/đường quản trị riêng, hoặc nên vô hiệu hóa.
2. Vẽ đường truy cập mới và nêu những ranh giới tin cậy cần bảo vệ.
3. Đề xuất ít nhất năm kiểm thử nhằm chứng minh endpoint nhạy cảm không còn public.
4. Chỉ ra hai tình huống khiến endpoint mở trở lại sau này và cách phát hiện sớm.

### Gợi ý lời giải

| Điểm vào | Phương án | Giải thích |
|---|---|---|
| `POST /api/payments` và `GET /api/payments/{id}` | Giữ public có auth, kiểm tra quyền đối tượng | Khách ngoài hệ thống cần dùng, nhưng không được đọc/sửa giao dịch người khác |
| `POST /api/internal/reconcile` | Chuyển private, chỉ job identity được gọi | Chức năng nền không có lý do trực tiếp tiếp xúc Internet |
| `POST /api/admin/refund-any` | Kênh quản trị riêng + xác thực/phân quyền mạnh | Tác động tài chính cao, không cần truy cập trực tiếp tự do từ Internet |
| `GET /api/debug/config` | Tắt mặc định; khi cần dùng thì giới hạn mạng, người dùng và thời gian | Có thể lộ cấu hình hoặc thông tin nội bộ |
| `POST /api/webhooks/provider` | Giữ public với kiểm tra thông điệp và chống replay | Đối tác phải kết nối từ ngoài, nhưng chức năng và quyền nhận sự kiện được giới hạn |
| Database public IP | Đóng inbound công khai, dùng kết nối riêng có kiểm soát | Mật khẩu không phải lý do giữ cổng dữ liệu trên Internet |

**Kiểm thử mẫu:** từ mạng ngoài gọi API reconcile và admin phải không tiếp cận được chức năng nội bộ; thử debug khi biến chưa có, bị thiếu và bị bật sai phải không lộ; thử kết nối database qua đường public phải thất bại; thử webhook có chữ ký sai phải không tạo sự kiện thanh toán; thử token người A đọc giao dịch B phải bị từ chối. Kiểm tra thêm đường IP/host phụ và mạng IPv6 nếu hiện diện.

**Nguy cơ tái mở:** (1) thêm route mới dưới wildcard `/api/*`, (2) rollback profile/chart bật debug hoặc tạo load balancer public. Phòng ngừa bằng route allowlist, kiểm tra IaC, review public exposure và test sau deploy; thêm phát hiện drift tại môi trường chạy.

## 14. Checklist trước khi phê duyệt kiến trúc

- [ ] Đã kiểm kê host, IP, cổng, giao thức, route, method và môi trường có thể tiếp cận từ nguồn ngoài.
- [ ] Mọi endpoint công khai đều có owner, mục đích nghiệp vụ và yêu cầu bảo mật cụ thể.
- [ ] Endpoint nội bộ, admin, debug, metrics, database và queue không bị lộ do wildcard hoặc đường truy cập thay thế.
- [ ] Đã loại bỏ route không dùng, tắt chức năng nguy hiểm mặc định và xem xét tác động đối với client cũ.
- [ ] Ranh giới client → gateway → app → data và vận hành → admin được mô tả rõ.
- [ ] Có kiểm soát từ mạng, ingress và ứng dụng; không dựa vào DNS, CORS hoặc tên route bí mật làm bảo vệ chính.
- [ ] API cần public vẫn kiểm tra xác thực, phân quyền theo đối tượng, hạn chế dữ liệu và lỗi theo hướng an toàn.
- [ ] Webhook công khai xác minh thông điệp, chống replay và giới hạn quyền thực thi.
- [ ] Đã thử từ nguồn ngoài đối với các route phải chặn, bao gồm host/IP/IPv6 và ingress khác nếu có.
- [ ] Đã kiểm tra các đường hợp lệ từ nội bộ và đo tác động khi ngắt route cũ.
- [ ] Có kiểm thử hồi quy sau restart, scale, nâng cấp, rollback và thay đổi IaC.
- [ ] Đã lưu inventory trước/sau, diff cấu hình, kết quả test, rủi ro tồn dư và người chịu trách nhiệm.

**Điểm cần nhớ:** Giảm endpoint công khai là **thu hẹp những chức năng và đường mạng mà tác nhân ngoài có thể chạm tới**, dựa trên nhu cầu truy cập thực tế. Hãy kiểm kê cả trạng thái khai báo và trạng thái đang chạy, xóa chức năng không cần, chuyển dịch vụ nội bộ sang đường có kiểm soát, tách giao diện quản trị, bảo vệ API buộc phải public và kiểm chứng bằng thử nghiệm từ bên ngoài. Khi kết hợp với **least privilege, secure by default, defense in depth và fail securely**, việc giảm attack surface làm cho quyết định kiến trúc trở nên rõ ràng, có thể đo lường và có bằng chứng trước khi triển khai.
