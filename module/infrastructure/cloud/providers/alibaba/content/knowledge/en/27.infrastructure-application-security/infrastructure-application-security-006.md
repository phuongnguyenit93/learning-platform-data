# WAF cho ứng dụng web và API trên Alibaba Cloud

## 1. WAF giải quyết vấn đề gì?

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud qua VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và các dịch vụ tích hợp. Khi đưa ứng dụng web hoặc API ra Internet, chỉ bảo vệ máy chủ và giới hạn cổng mạng là chưa đủ: lưu lượng HTTP/HTTPS có thể chứa payload độc hại, request tự động với tần suất cao, hành vi dò tìm lỗ hổng hoặc cố ý vượt qua quy trình nghiệp vụ.

**Web Application Firewall (WAF)** là lớp kiểm tra và áp dụng chính sách bảo vệ ở **tầng ứng dụng HTTP/HTTPS (Layer 7)**. WAF có thể nhận diện và ngăn chặn các kiểu tấn công web phổ biến, giới hạn lưu lượng bất thường, nhận biết bot hoặc áp dụng quy tắc tùy chỉnh. Trên Alibaba Cloud, WAF có thể được đặt phía trước ứng dụng và tích hợp với những cách công bố dịch vụ được hỗ trợ. Khả năng cụ thể, tên tính năng, phiên bản sản phẩm, hình thức tích hợp và giới hạn phụ thuộc region, gói dịch vụ và loại tài nguyên.

Mục tiêu của bài học:

1. Phân biệt WAF với bảo vệ DDoS tầng mạng, security group, Cloud Firewall, xác thực API và kiểm tra phân quyền của ứng dụng.
2. Thiết kế đường đi traffic để request công khai đến web/API được kiểm tra trước khi tới origin.
3. Xây dựng chính sách bảo vệ có kiểm soát: managed rule, custom rule, rate limiting, bot protection và exception.
4. Triển khai theo các bước quan sát, thử nghiệm, chặn có chọn lọc, đánh giá sai lệch và rollback.
5. Giám sát sự kiện, chẩn đoán request bị chặn nhầm, đánh giá chi phí và thực hành cấu hình an toàn.

### 1.1. Ví dụ xuyên suốt

Giả sử hệ thống thương mại điện tử có:

- Website **shop.example.com** phục vụ giao diện mua hàng.
- API **api.example.com** cung cấp danh mục sản phẩm, giỏ hàng, tạo đơn và tra cứu đơn.
- Backend chạy trên ECS hoặc ACK, nhận traffic qua Application Load Balancer (ALB) hoặc một điểm vào được hỗ trợ.
- Các dịch vụ nội bộ như database/cache nằm trong VPC; không được truy cập trực tiếp từ Internet.

Địa chỉ example.com chỉ là ví dụ. Trong hệ thống thật, phải có quyền quản lý domain, DNS, chứng chỉ TLS và cấu hình origin trước khi chuyển lưu lượng qua WAF.

Điều kiện thành công không chỉ là thấy WAF báo nhiều request bị chặn. Hệ thống còn phải **cho phép giao dịch hợp lệ**, duy trì độ trễ trong mục tiêu, ngăn truy cập vòng qua WAF và lưu lại bằng chứng để xử lý sự cố.

## 2. WAF nằm ở đâu trong kiến trúc?

### 2.1. Đường đi của một request

Một kiến trúc khái niệm:

~~~mermaid
flowchart LR
    U["Trình duyệt / API client"] --> D["DNS / điểm vào công khai"]
    D --> W["Alibaba Cloud WAF"]
    W -->|"Request được cho phép"| L["ALB / endpoint origin"]
    L --> A["Ứng dụng ECS / ACK"]
    A --> DB["Dịch vụ nội bộ trong VPC"]
    W -->|"Request bị chặn"| X["Phản hồi block / challenge"]
    W -.-> O["Log, metric, cảnh báo"]
    L -.-> O
    A -.-> O
~~~

WAF thường kiểm tra những thuộc tính như địa chỉ IP nguồn được xác định qua chuỗi proxy tin cậy, HTTP method, URL path, query, headers và phần thân request trong **giới hạn kiểm tra** của sản phẩm. Tùy rule, WAF có thể cho qua, ghi nhận, áp dụng challenge hoặc chặn. Cơ chế phản hồi cụ thể tùy tính năng và loại client.

Sau khi request qua WAF, **ứng dụng vẫn phải xác thực và phân quyền**; WAF không mặc nhiên biết người gọi có quyền xem đơn hàng của tài khoản khác hay không.

### 2.2. Phân biệt các lớp bảo vệ

| Thành phần | Phạm vi điển hình | Giải quyết vấn đề | Không thay thế được |
| --- | --- | --- | --- |
| Security Group / Network ACL | Luồng mạng theo IP, cổng, giao thức | Giới hạn máy và cổng nào được kết nối | Phân tích SQL injection trong JSON |
| Bảo vệ chống DDoS | Chủ yếu bảo vệ tính sẵn sàng trước lưu lượng tấn công quy mô lớn | Hấp thụ/giảm tấn công làm cạn đường truyền hoặc hạ tầng, theo gói | Kiểm tra logic nghiệp vụ của API |
| Cloud Firewall | Kiểm soát và quan sát lưu lượng theo chính sách mạng, tùy triển khai | Phân đoạn và lọc traffic mạng | Bảo vệ chuyên sâu từng request web |
| **WAF** | HTTP/HTTPS Layer 7 | Managed rule, custom rule, rate limit, bot/abuse detection theo khả năng | Xác thực, phân quyền đối tượng và sửa lỗi ứng dụng |
| API Gateway / quản lý API | Điểm vào API, route, xác thực, quota, governance theo sản phẩm | Quản lý vòng đời, truy cập và giới hạn API | Toàn bộ bộ quy tắc chống tấn công web của WAF |
| Ứng dụng | Nghiệp vụ và dữ liệu | Kiểm tra đầu vào, quyền của người dùng, chống lạm dụng nghiệp vụ | Chặn sớm các request bất thường trước origin |

Ví dụ: WAF có thể phát hiện nhiều mẫu SQL injection phổ biến, nhưng code backend vẫn phải dùng **prepared statement/parameterized query**, validation và quyền database tối thiểu. Chỉ cần một API thiếu kiểm tra quyền sở hữu tài nguyên, request hợp lệ về mặt HTTP vẫn có thể gây **Broken Object Level Authorization (BOLA)** mà rule WAF chung không phát hiện được.

### 2.3. Hai nhóm phương thức đưa traffic qua WAF

Tùy phiên bản/gói của Alibaba Cloud WAF và tài nguyên origin được hỗ trợ, việc kết nối có thể thuộc các mô hình sau:

| Nhóm tích hợp | Nguyên lý | Điều cần xác minh |
| --- | --- | --- |
| **Proxy/DNS (ví dụ CNAME)** | Domain công khai trỏ tới điểm vào WAF, WAF chuyển request tới origin đã khai báo | DNS, TLS client tới WAF, WAF tới origin, host header, port, health check, địa chỉ IP thực |
| **Cloud-native / tích hợp với tài nguyên cloud được hỗ trợ** | Traffic tới dịch vụ cloud liên kết sẽ đi qua cơ chế kiểm tra WAF theo thiết kế tích hợp | Loại tài nguyên/region được hỗ trợ, cách bật bảo vệ, phạm vi route/domain, điều kiện bật/tắt |

Không giả định toàn bộ tài nguyên ECS, ACK, ALB, CLB hoặc Function Compute luôn có cùng cách tích hợp. Trước khi vận hành, đối chiếu tài liệu và giao diện cấu hình WAF đang dùng để chọn đúng hình thức.

## 3. Những nhóm rủi ro WAF có thể giảm thiểu

### 3.1. Các kiểu tấn công web phổ biến

| Rủi ro | Ví dụ hành vi | Vai trò của WAF | Kiểm soát cần có trong ứng dụng |
| --- | --- | --- | --- |
| SQL injection | Đưa cú pháp truy vấn vào tham số thay vì dữ liệu | Phân tích request, phát hiện/chặn mẫu đáng ngờ theo rule | Parameterized query, quyền DB tối thiểu |
| Cross-site scripting (XSS) | Đưa nội dung script vào dữ liệu được hiển thị | Phát hiện payload ở điểm vào trong phạm vi quan sát | Encode theo ngữ cảnh xuất, CSP phù hợp |
| Path traversal | Dùng đường dẫn bất thường nhằm đọc tài nguyên ngoài phạm vi | Nhận diện mẫu request đáng ngờ | Chuẩn hóa đường dẫn, allowlist và quyền file |
| Command injection | Cố gắng đưa lệnh hệ điều hành qua tham số | Chặn nhiều mẫu khai thác thường gặp | Không ghép lệnh shell từ input, tách quyền tiến trình |
| HTTP flood / abuse | Gửi request dày đặc tới endpoint tốn tài nguyên | Rate limiting và các cơ chế chống lạm dụng nếu được hỗ trợ | Quota nghiệp vụ, queue, backpressure |
| Bot scraping | Thu thập dữ liệu tự động hoặc thử nhiều phiên đăng nhập | Bot detection, challenge, luật truy cập nếu gói hỗ trợ | Giới hạn tải, bảo vệ tài khoản, giám sát |
| Khai thác lỗ hổng đã biết | Gửi mẫu request tương ứng lỗ hổng phổ biến | Managed rule/virtual patch có thể giảm phơi nhiễm | Vá thư viện, kiểm tra ứng dụng, giảm quyền |

Một request có thể hợp lệ về cú pháp nhưng vẫn là hành vi gian lận. WAF không thể thay thế kiểm tra **ai được phép làm gì** trong backend.

### 3.2. Các giới hạn phải hiểu đúng

WAF thường quan sát request HTTP/HTTPS trong giới hạn được cấu hình; các yếu tố sau cần kiểm tra kỹ:

- **Dữ liệu được mã hóa:** WAF phải nằm tại vị trí có khả năng kiểm tra nội dung sau khi giải mã TLS hoặc sử dụng cơ chế tích hợp tương ứng. HTTPS có tồn tại không đồng nghĩa WAF luôn xem được payload.
- **Protocol đặc biệt:** hỗ trợ WebSocket, HTTP/2, HTTP/3, gRPC, upload lớn, streaming, GraphQL và các content-type đặc thù phụ thuộc hình thức kết nối và phiên bản dịch vụ. Không tự suy diễn rằng mọi luồng đều được kiểm tra nội dung như HTTP/1.1 JSON thông thường.
- **Request body lớn:** có thể bị giới hạn kích thước và phạm vi nội dung được kiểm tra. Phải xác nhận hành vi khi vượt giới hạn: pass, block, skip hoặc xử lý khác tùy sản phẩm/cấu hình.
- **Mã hóa trong payload hoặc nhiều lớp định dạng:** có thể làm giảm khả năng phát hiện nếu WAF không parse/normalize đầy đủ.
- **Tấn công vào logic nghiệp vụ:** chuyển giá trị đơn hàng, lợi dụng voucher, BOLA và kiểm soát quyền cần được xử lý ở tầng ứng dụng.

Đoạn cấu hình tốt nhất của WAF cũng không loại bỏ yêu cầu cập nhật bản vá, kiểm tra bảo mật ứng dụng, quản lý bí mật và giám sát dữ liệu.

## 4. Thiết kế triển khai WAF trên Alibaba Cloud

### 4.1. Khảo sát ứng dụng trước khi bật

Lập danh sách hostname, route và API đang công bố:

| Nhóm endpoint | Ví dụ | Đặc điểm yêu cầu | Rủi ro khi áp dụng rule rộng |
| --- | --- | --- | --- |
| Website công khai | GET /products, GET /search | Nhiều request đọc, có query | Chặn nhầm từ khóa tìm kiếm |
| Đăng nhập | POST /auth/login | Tần suất thấp, cần chống credential abuse | Challenge làm hỏng mobile API client |
| API tạo đơn | POST /orders | JSON có dữ liệu nghiệp vụ | WAF chặn nhầm nội dung JSON hợp lệ |
| Webhook đối tác | POST /webhooks/payment | Hệ thống gọi máy tới máy, chữ ký | Rate limit hoặc challenge làm webhook lỗi |
| Upload | POST /files | Multipart, body lớn | Bị giới hạn inspection/body size |
| Health check | GET /health | Probe từ hệ thống cân bằng tải | Bị chặn làm replica bị đánh dấu unhealthy |

Ghi rõ chủ sở hữu endpoint, loại client (browser, mobile app, partner, service), yêu cầu xác thực, lưu lượng bình thường và cách nhận biết request đúng. Dùng số liệu thực tế từ ALB/CDN/API Gateway và ứng dụng (nếu đã bật logging/metrics) để định ra baseline.

### 4.2. Xây dựng đường đi công khai

Với mô hình proxy qua DNS/CNAME, quy trình khái quát:

1. Xác minh quyền sở hữu domain và quyền chỉnh DNS; chuẩn bị bản ghi, TTL và thời điểm chuyển traffic.
2. Khai báo domain cần bảo vệ trong WAF, cấu hình origin đúng địa chỉ, host, port và HTTPS tương ứng.
3. Cấu hình chứng chỉ/TLS tại nơi kết thúc kết nối với client; cấu hình bảo mật và xác minh chứng chỉ phía kết nối WAF → origin theo khả năng hỗ trợ.
4. Kiểm tra định tuyến, Host header, SNI, forwarding header và hành vi health check.
5. Chạy kiểm thử với hostname và request thực tế được phép trước khi chuyển lượng traffic lớn.
6. Chuyển DNS hoặc bật tích hợp cloud-native theo quy trình thay đổi; giám sát tỷ lệ lỗi, độ trễ, log WAF và khả năng rollback.

Với tích hợp cloud-native, các bước DNS/proxy trực tiếp có thể khác. Không tự thêm bản ghi CNAME khi hình thức bảo vệ đang dùng không yêu cầu.

### 4.3. Chặn đường vòng qua WAF tới origin

Nếu kẻ tấn công có thể gọi trực tiếp IP/hostname origin mà không qua WAF, chính sách ở WAF sẽ bị bỏ qua. Đây là lỗi kiến trúc phổ biến.

Các cách phòng vệ, lựa chọn theo mô hình triển khai:

- Dùng security group, ACL hoặc kiểm soát ingress để **chỉ cho nguồn traffic được phép** đi tới origin. Với proxy WAF, có thể cần danh sách địa chỉ egress WAF hợp lệ do nhà cung cấp công bố và cập nhật theo thay đổi.
- Đối với origin trong ACK, phân biệt kiểm soát ở ALB/Ingress, security group và Kubernetes NetworkPolicy. NetworkPolicy trong cluster không tự bảo vệ một public ALB khỏi truy cập trực tiếp.
- Không xuất bản thêm listener/domain phụ đi thẳng tới cùng backend nếu đường đó không được áp dụng bảo vệ tương đương.
- Kiểm tra Host header, TLS, xác thực giữa các thành phần và health check để chặn vòng qua WAF nhưng không làm mất khả năng vận hành.
- Trong mô hình có CDN, ALB, WAF nhiều lớp, xác định **điểm vào tin cậy duy nhất** và thứ tự các lớp. Tránh dựa vào IP source do client tự khai trong header.

Không áp dụng allowlist IP một cách máy móc khi chưa xác minh danh sách IP egress, khả năng thay đổi hoặc yêu cầu riêng của WAF/cloud-native; làm sai có thể cắt toàn bộ lưu lượng hợp lệ.

### 4.4. IP thực của client và chuỗi proxy

Khi qua WAF và load balancer, backend thường thấy IP của proxy gần nhất. Header như **X-Forwarded-For** có thể giúp truy dấu IP client, nhưng cũng có thể do client gửi giả nếu không kiểm soát chuỗi proxy.

Quy tắc triển khai:

1. Ghi lại đường đi các lớp proxy từ client tới WAF, CDN/ALB và ứng dụng.
2. Định nghĩa proxy nào **được tin cậy** và cách xử lý header forwarded.
3. Tại backend, chỉ trích xuất IP client dựa trên các proxy tin cậy hoặc tính năng của hạ tầng đã cấu hình.
4. Kiểm tra bằng request thử từ các mạng khác nhau và xác nhận IP trong WAF log, ALB log và application log nhất quán.
5. Không dùng giá trị X-Forwarded-For từ request công khai làm cơ sở duy nhất cho phân quyền hoặc security rule.

Nhận diện IP sai có thể khiến nhiều người dùng chung NAT bị khóa hoặc cho phép client vượt qua giới hạn tốc độ.

## 5. Xây chính sách bảo vệ theo mức rủi ro

### 5.1. Managed rules

Managed rules là nhóm quy tắc chống tấn công web phổ biến được nhà cung cấp quản lý theo tập luật và cập nhật. Chúng có thể giúp giảm công sức tự viết signature cho những họ tấn công thường gặp, nhưng vẫn có **false positive** (chặn nhầm) và **false negative** (bỏ lọt).

Nên áp dụng theo tiến trình:

1. Bắt đầu với chính sách tham chiếu hoặc chế độ quan sát/chỉ ghi log nếu môi trường và tính năng hỗ trợ.
2. Tạo baseline về request hợp lệ theo URI/method/client/Content-Type.
3. Kiểm tra top rule match và các request có nguy cơ bị chặn nhầm.
4. Tăng mức xử lý cho rule có tín hiệu tốt, ưu tiên route có rủi ro cao.
5. Theo dõi và đánh giá lại sau mỗi lần cập nhật rule, đổi phiên bản ứng dụng hoặc thay đổi cách mã hóa payload.

Chế độ quan sát không bảo đảm mọi kiểu tấn công đều được chặn. Khi phát hiện rủi ro rõ ràng, kết hợp thay đổi ứng dụng, cô lập endpoint và chính sách chặn có kiểm soát.

### 5.2. Custom rules

Custom rules phù hợp với yêu cầu đặc thù: giới hạn phương thức, bảo vệ admin path, chặn request không đúng host hoặc phát hiện mẫu bất thường của đối tác. Khả năng kết hợp điều kiện, matcher và action phụ thuộc phiên bản WAF.

Ví dụ **bảng chính sách thiết kế** sau không phải cấu hình YAML có thể import trực tiếp:

| Quy tắc | Điều kiện khái niệm | Hành động dự kiến | Kiểm thử bắt buộc |
| --- | --- | --- | --- |
| Bảo vệ admin | Path /admin chỉ được phép từ mạng vận hành xác định | Chặn yêu cầu không hợp lệ | Kiểm tra VPN/SSO, địa chỉ IP được phép và đường truy cập dự phòng |
| Giới hạn login | Nhiều POST tới /auth/login trong khoảng thời gian ngắn | Rate limit/challenge nếu client hỗ trợ | NAT, mobile, người dùng nhập sai mật khẩu hợp lệ |
| Kiểm soát method | /orders chỉ nhận method đã công bố | Chặn method khác | OPTIONS preflight, HEAD và integration tests |
| Bảo vệ webhook | Path /webhooks/payment | Quy tắc riêng phù hợp traffic máy tới máy | Retry của đối tác, body có chữ ký, không áp dụng challenge browser |
| Giám sát search | Request GET /search tăng bất thường | Theo dõi rồi giới hạn dựa trên baseline | Người dùng tìm kiếm hợp lệ, crawler hợp pháp |

Rule càng rộng càng dễ ảnh hưởng endpoint khác. Chỉ nên thêm exception ở **phạm vi hẹp nhất**: hostname, URI, method, tham số hoặc rule ID cụ thể. Không vô hiệu toàn bộ WAF cho cả domain vì một request hợp lệ bị chặn nhầm.

### 5.3. Các hành động thường gặp và tác động

| Hành động | Ý nghĩa khái quát | Lưu ý |
| --- | --- | --- |
| Observe / log | Ghi nhận match để phân tích | Không giảm thiểu tấn công ngay lập tức |
| Block | Ngăn request tới origin | Có thể gây lỗi giao dịch nếu rule sai |
| Challenge | Yêu cầu xác nhận trước khi tiếp tục theo cơ chế hỗ trợ | Browser có thể xử lý được nhưng CLI, SDK, webhook không tương thích |
| Allow / exception | Bỏ qua một số kiểm tra hoặc cho phép trong phạm vi rule | Phải xác định rõ thứ tự ưu tiên và mức bỏ qua |
| Rate limit | Hạn chế request theo khóa và cửa sổ quy tắc | Dễ ảnh hưởng người dùng chung IP; chưa thay quota nghiệp vụ |

Thứ tự đánh giá, độ ưu tiên và ý nghĩa allow/exception không đồng nhất giữa phiên bản sản phẩm. Phải xác minh trên chính console WAF hiện tại trước khi dựa vào một quy tắc cho bảo mật.

## 6. Bảo vệ API: những khác biệt so với website

### 6.1. API thường là client máy tới máy

Website dành cho trình duyệt thường có thể đáp ứng một số thử thách tương tác; còn mobile app, webhook hoặc service-to-service thường không có trình duyệt. Nếu áp dụng challenge như với website, API có thể trả lỗi dù request hoàn toàn hợp lệ.

Với API, ưu tiên:

- Rule theo hostname, URI, method và Content-Type phù hợp giao thức đang dùng.
- Rate limiting dựa trên dữ liệu hành vi, theo đường dẫn nhạy cảm.
- Chính sách exception cho webhook/đối tác có xác thực riêng và luồng retry chuẩn.
- Giám sát định dạng payload, tỷ lệ request bị chặn và mã lỗi sau khi đi qua WAF.
- Tách API công khai với API nội bộ; API nội bộ không nên phơi Internet chỉ để tiện phát triển.

### 6.2. Vì sao WAF không thay API authorization?

Giả sử:

~~~http
GET /api/orders/1001 HTTP/1.1
Host: api.example.com
Authorization: Bearer <token-hop-le>
~~~

Request này có thể sạch với các signature WAF. Nhưng ứng dụng vẫn phải kiểm tra người dùng gắn với token có quyền xem **order 1001** hay không. Đây là kiểm soát tài nguyên ở tầng nghiệp vụ; WAF không tự biết quyền sở hữu đơn hàng.

Các lớp bảo vệ phải phối hợp:

| Vấn đề | Nơi kiểm soát chính |
| --- | --- |
| Token hoặc session không hợp lệ | Authentication layer/API Gateway/ứng dụng |
| Người dùng xem tài nguyên của người khác | Authorization tại ứng dụng |
| JSON thiếu trường hoặc vượt giới hạn nghiệp vụ | Validation theo API schema/logic ứng dụng |
| Request chứa mẫu tấn công web phổ biến | WAF kết hợp validation trong ứng dụng |
| Một tài khoản gọi API quá nhiều | Quota theo account/API key tại API Gateway hoặc ứng dụng; WAF có thể hỗ trợ lọc bổ sung |
| Request lặp gây tạo đơn nhiều lần | Idempotency key và transactional logic |
| Lưu lượng thô khiến đường mạng nghẽn | Bảo vệ DDoS và giới hạn hạ tầng thích hợp |

### 6.3. Rate limiting phải chọn đúng khóa

Giới hạn theo **client IP** dễ triển khai nhưng nhiều người dùng có thể chia sẻ IP NAT, proxy hoặc mạng di động. Một người bị tấn công hoặc spam có thể khiến những người khác bị giới hạn.

Với API có xác thực, quota theo **tenant/user/API key đã xác minh** thường phản ánh công bằng hơn, nhưng đó là việc thích hợp cho API Gateway hoặc ứng dụng nếu WAF không có khả năng xác thực khóa tin cậy. Không dựa vào một header **X-Tenant-Id** do client tự điền để cấp quyền hoặc phân bổ quota.

Ví dụ giả định:

| Endpoint | Baseline minh họa | Quyết định ban đầu | Cần lưu ý |
| --- | --- | --- | --- |
| GET /products | Hàng trăm request/phút theo nhiều client | Quan sát tải và hành vi scraping | Traffic hợp pháp có thể tăng mạnh khi chạy chiến dịch |
| POST /auth/login | Ít request/phút cho mỗi tài khoản | Throttling nhiều tầng và bảo vệ đăng nhập | Không khóa người dùng hợp lệ chỉ vì IP NAT |
| POST /orders | Tần suất vừa phải, giao dịch quan trọng | Quota ở tầng ứng dụng, idempotency, cảnh báo bất thường | Không để retry hợp lệ tạo đơn trùng |
| POST /webhooks/payment | Đối tác có burst và retry khi timeout | Quy tắc riêng và chữ ký webhook | Không dùng browser challenge |

Không sao chép một ngưỡng tĩnh cho mọi domain. Dựa vào phân phối traffic p95/p99, mùa cao điểm và các đợt tăng đột biến hợp pháp, sau đó thử nghiệm chính sách trên lưu lượng thực tế.

### 6.4. JSON, GraphQL, upload và phương thức HTTP

Với REST API, nên xem payload mẫu gồm JSON hợp lệ, chuỗi Unicode, ký tự đặc biệt trong tên sản phẩm, query có nhiều điều kiện và request lỗi định dạng. Đối với GraphQL hoặc upload, cần kiểm tra khả năng inspection thực tế của phiên bản WAF đang dùng, đặc biệt độ lớn body, giới hạn parse và độ sâu cấu trúc. WAF không thay validator kiểm tra schema/độ sâu truy vấn/giới hạn file ở backend.

Để không chặn nhầm trình duyệt gọi API cross-origin, nhớ kiểm thử **OPTIONS preflight** và cấu hình CORS của API. Với PUT/PATCH/DELETE, cần xác nhận endpoint được công bố đúng method; tránh chặn tất cả method ngoại trừ GET/POST khi ứng dụng thực sự dùng các method khác.

### 6.5. Bot management và chống abuse

Bot không đồng nghĩa tấn công: công cụ tìm kiếm, đối tác tích hợp và công cụ giám sát có thể tạo request tự động hợp pháp. Khi bật bot protection hoặc challenge, cần phân biệt bot được phép và hành vi lạm dụng, đồng thời kiểm tra các tín hiệu do sản phẩm cung cấp.

Không đánh giá bot chỉ từ User-Agent vì có thể giả mạo. Dựa vào tổ hợp tín hiệu: request rate, pattern route, chu kỳ, tỷ lệ lỗi, kết quả challenge, hành vi phiên và dữ liệu nghiệp vụ đã được cho phép sử dụng.

## 7. Quy trình đưa WAF vào sản xuất an toàn

### 7.1. Chuẩn bị baseline

Trước khi bật block diện rộng, ghi lại ít nhất:

- Lưu lượng theo hostname, URI, method, quốc gia/khu vực nếu được phép, loại client và khung giờ.
- Các route nhạy cảm: login, tạo đơn, thanh toán, webhook, upload, API quản trị.
- HTTP status 2xx/4xx/5xx, tỷ lệ timeout, p50/p95/p99 latency từ client hoặc edge và origin.
- Những đợt traffic hợp pháp đã biết: chiến dịch bán hàng, batch job, đối tác gọi API.
- Danh sách owner, kênh xử lý sự cố, cách rollback/chuyển traffic khi rule gây lỗi.

Lưu cấu hình rule theo mã thay đổi hoặc hồ sơ quản trị có thể đối chiếu. Tách các thay đổi DNS/TLS/origin khỏi đợt bật rule block khi có thể để dễ khoanh vùng nguyên nhân.

### 7.2. Triển khai theo pha

| Pha | Mục đích | Việc làm | Điều kiện chuyển pha |
| --- | --- | --- | --- |
| 1. Kiểm tra đường đi | Đảm bảo website/API hoạt động qua WAF | DNS/origin/TLS/Host, health check, log request | Không tăng lỗi hoặc sai route |
| 2. Quan sát | Đo tần suất rule match | Bật log/observe nếu có; rà request hợp lệ bị flag | Đã hiểu top rule và ngoại lệ cần thiết |
| 3. Chặn có chọn lọc | Giảm các mẫu rủi ro rõ ràng | Bật một nhóm rule/route, theo dõi lỗi và block | False positive trong ngưỡng chấp nhận |
| 4. Mở rộng dần | Bảo vệ thêm route và client | Tăng phạm vi theo các đợt nhỏ | Chất lượng dịch vụ giữ ổn định |
| 5. Vận hành thường xuyên | Duy trì hiệu quả khi app thay đổi | Review rule, báo cáo, cảnh báo và kiểm thử regression | Có owner và lịch đánh giá |

Nếu gói WAF không có đúng tên chế độ observe, dùng cơ chế kiểm thử/ghi nhận tương đương được hỗ trợ. Đừng tự giả định một action không được sản phẩm cung cấp.

### 7.3. Phân biệt false positive với chặn đúng

Một event WAF được ghi nhận không đủ để xác nhận tấn công. Cần liên kết:

1. **Request ID / thời điểm / hostname / URI / method** và action được áp dụng.
2. **Rule ID, rule category hoặc lý do match** khi sản phẩm cung cấp.
3. **Mẫu nghiệp vụ hợp lệ** tương ứng: request có chứng thực, thanh toán, webhook, mobile app.
4. **Kết quả phía ứng dụng** nếu request tới origin: status, trace, log và thời gian xử lý.
5. **Dữ liệu nhạy cảm:** chỉ dùng thông tin đã được kiểm soát quyền; không copy token, thông tin cá nhân hoặc payload đầy đủ vào ticket.

Một số cách đo:

~~~text
block_rate = blocked_requests / total_requests_seen_by_waf

estimated_false_positive_rate =
    valid_requests_wrongly_blocked / reviewed_valid_requests

origin_error_rate =
    origin_5xx_requests / requests_reaching_origin
~~~

Chỉ số thứ hai đòi hỏi tập request hợp lệ được xác minh; không thể suy ra chính xác từ block_rate một mình. Request bị chặn tại WAF thường không đi tới origin, nên mẫu số trong log origin và log WAF khác nhau.

### 7.4. Kịch bản kiểm thử chấp nhận

Không cần dùng payload tấn công thực tế ngoài phạm vi thử nghiệm để xác minh kết nối và policy. Có thể dùng các request lành tính/được phê duyệt trong môi trường lab:

~~~bash
# Kiểm tra website
curl -i https://shop.example.com/

# API đọc dữ liệu
curl -i https://api.example.com/api/products

# CORS preflight mẫu, nếu API hỗ trợ
curl -i -X OPTIONS https://api.example.com/api/orders \
  -H "Origin: https://shop.example.com" \
  -H "Access-Control-Request-Method: POST"

# Kiểm tra health endpoint ở nơi được phép
curl -i https://api.example.com/health
~~~

Các tên miền và đường dẫn trên chỉ là mẫu; các câu lệnh không thay thế test bảo mật chuyên sâu. Với request tạo đơn, chỉ gọi khi đã chuẩn bị tài khoản/test data và cơ chế rollback giao dịch. Khi thử rate limit, phát traffic trong môi trường và mức tải được cho phép, để tránh gây ảnh hưởng người dùng khác.

## 8. Quan sát, cảnh báo và xử lý sự cố WAF

### 8.1. Trường dữ liệu cần ghi nhận

Một event WAF thường hữu ích khi có:

| Trường khái niệm | Ý nghĩa |
| --- | --- |
| timestamp và request_id | Ghép dòng thời gian giữa các hệ thống |
| hostname, URI chuẩn hóa, method | Biết request tới endpoint nào |
| client_ip hoặc vùng nguồn theo chính sách | Phân tích nguồn traffic, hỗ trợ điều tra |
| action | Cho qua, ghi nhận, challenge hay block |
| rule_id, rule_type, lý do | Giải thích quyết định WAF |
| HTTP status tại WAF/origin nếu có | Phân biệt block với lỗi backend |
| latency/bytes | Đánh giá tác động hiệu năng |
| origin, backend service, trace_id nếu có | Điều tra service và request cụ thể |

Trên Alibaba Cloud, khả năng xuất hoặc truy vấn access log WAF, tích hợp với **Simple Log Service (SLS)**, cảnh báo hay các hệ thống quan sát khác phụ thuộc gói/tính năng đang dùng. Kiểm tra trường log thực tế và phí lưu trữ/truy vấn trước khi thiết kế dashboard.

Không log raw Authorization header, cookie phiên, token, mật khẩu hoặc thông tin thanh toán. Với IP và đường dẫn, áp dụng hạn chế truy cập và lưu giữ theo chính sách dữ liệu; cân nhắc che/mã hóa các trường nhạy cảm.

### 8.2. Dashboard mẫu

Dashboard WAF cho shop và API có thể gồm:

- Tổng request theo phút, phần trăm allow/challenge/block.
- Top rule match theo hostname, route, hành động.
- Tỷ lệ lỗi do WAF trả về và tỷ lệ lỗi 5xx từ origin.
- p50/p95 latency tại lớp edge và tại backend, so sánh trước/sau thay đổi.
- Request rate theo nhóm API (login, search, orders, webhook).
- Các đợt bất thường về client source/traffic mix, với giới hạn lưu trữ dữ liệu.
- Số lượng exception mới, ngày thay đổi và người chịu trách nhiệm.

Ví dụ: sau khi bật rule, tỷ lệ block tăng từ 1% lên 8% nhưng conversion của web giảm mạnh. Đó có thể là cuộc tấn công bị chặn đúng, cũng có thể là **false positive**. Phải xem route, rule và mẫu giao dịch được xác minh trước khi kết luận.

### 8.3. Cảnh báo nên gắn với trải nghiệm người dùng

| Tín hiệu | Rủi ro | Bước phản ứng |
| --- | --- | --- |
| Block/challenge tăng đột biến trên một route | Attack hoặc false positive do thay đổi rule | Kiểm tra rule, mẫu request và thời điểm deploy |
| Origin 5xx hoặc timeout tăng khi WAF cho qua | Backend quá tải hoặc dependency lỗi | Kiểm tra ALB, ECS/ACK, database, trace |
| WAF trả 4xx tăng sau bật rule | Lỗi chính sách hoặc lưu lượng bị chặn đúng | Rà top action và request hợp lệ |
| p95 tăng sau đổi đường đi traffic | Thêm hop, TLS/origin hoặc WAF inspection overhead | Đo latency ở client, WAF và origin |
| Dữ liệu WAF log biến mất | Pipeline log lỗi, traffic chuyển đường hoặc dịch vụ đổi cấu hình | Kiểm tra health logging, DNS và đường đi request |
| Request tới origin tăng nhưng WAF không ghi nhận | Có thể tồn tại bypass hoặc nguồn traffic nội bộ hợp lệ | So sánh entrypoint, source và chính sách ingress |

Ngưỡng phải dựa trên baseline và SLO của ứng dụng. Đừng chỉ giám sát số request bị WAF chặn như một thước đo thành công.

## 9. Runbook xử lý sự cố thường gặp

### 9.1. Người dùng hợp lệ bị WAF chặn

1. Thu thập request ID, thời điểm, hostname, URI và phản hồi **đã che dữ liệu nhạy cảm**.
2. Tìm event tương ứng trên WAF, xác định rule/action và phiên bản chính sách.
3. Xác minh request là hợp lệ bằng test case nghiệp vụ và trạng thái phía ứng dụng; không cho phép chỉ vì client tự tuyên bố hợp lệ.
4. Thử đổi action của **rule có vấn đề** sang ghi nhận (nếu tính năng hỗ trợ) hoặc exception hẹp cho route/điều kiện đó.
5. Kiểm tra lại request hợp lệ lẫn các kiểm thử an toàn liên quan, sau đó theo dõi tỷ lệ lỗi.
6. Lưu quyết định và người sở hữu exception; đặt lịch rà soát để tránh duy trì ngoại lệ mãi mãi.

Nếu impact lớn và bắt đầu đúng thời điểm đổi rule, ưu tiên rollback **thay đổi rule mới nhất** theo quy trình vận hành. Không lập tức tắt WAF toàn domain khi chưa xác định phạm vi.

### 9.2. WAF hoạt động nhưng backend trả lỗi

Phân biệt:

- **Lỗi TLS/DNS/origin route:** request có thể không đến đúng backend; kiểm tra cert, SNI, Host header, endpoint và health check.
- **Lỗi ingress/ALB:** target không healthy, không có Pod ready, security group hoặc network policy chặn.
- **Lỗi ứng dụng:** exception, DB timeout, resource exhaustion; điều tra log, trace và metric ở ECS/ACK.
- **Lỗi do chính sách WAF:** xem action, status và rule match; không quy mọi HTTP 403/5xx cho backend.

Khi cần so sánh direct-origin với traffic qua WAF, chỉ thực hiện kiểm thử có quyền trong môi trường kiểm soát. Không công bố đường đi origin chưa bảo vệ cho người dùng công khai.

### 9.3. Traffic vẫn đi thẳng vào origin

Kiểm tra DNS public và hostnames phụ; xác định có ALB/ECS public endpoint nào vượt qua WAF. Rà listener, security group, Ingress và route. Sau đó đặt allowlist hoặc cơ chế giới hạn origin phù hợp với kiến trúc thật. Kiểm tra lại bằng số liệu origin access log và WAF log tương quan, lưu ý vẫn có thể có traffic quản trị hoặc health check được phép đi ngoài luồng WAF.

### 9.4. WAF giảm tốc độ API

Đo tách thời gian client→edge, xử lý WAF và WAF→origin nếu các chỉ số có sẵn. Kiểm tra:

- Sự thay đổi region/đường truyền, DNS, kết nối mới và TLS handshake.
- Khả năng keep-alive, connection reuse, timeout và trạng thái origin.
- Request body lớn, upload, đường đi có nhiều proxy hoặc không tương thích protocol.
- Thời gian processing phía backend, database và dependency.

Độ trễ tăng sau khi bật WAF không chứng minh mọi thời gian tăng là do bộ quy tắc WAF; phải phân rã trước khi chỉnh policy.

## 10. Chi phí, năng lực chịu tải và governance

Chi phí WAF có thể gồm gói dịch vụ, năng lực xử lý, lưu lượng/request, số domain hoặc các tùy chọn/tính năng bổ sung tùy hình thức tính phí. Ngoài ra còn có thể phát sinh chi phí liên quan **ALB/CDN**, đường truyền, TLS/certificate, SLS lưu log, query và hạ tầng origin. Các yếu tố này không phải lúc nào cũng nằm trong một hóa đơn WAF.

Trước khi triển khai, lập bảng dự toán:

| Biến số | Cách thu thập | Tác động |
| --- | --- | --- |
| Request/giây trung bình và cao điểm | ALB/CDN/API log hoặc đo hiệu năng | Chọn cấu hình đáp ứng tải |
| Traffic/byte và body size | Hạ tầng edge và API | Ảnh hưởng băng thông, khả năng inspection |
| Hostname/domain cần bảo vệ | Inventory ứng dụng | Phạm vi gói/tài nguyên |
| Tỷ lệ bot/challenge và rule đặc thù | Thử nghiệm chính sách | Cần tính năng bổ sung hoặc nguồn lực xử lý |
| Log volume và retention | Lưu lượng mẫu và chính sách lưu giữ | Chi phí quan sát và compliance |
| Peak season và burst | Lịch chiến dịch, lịch batch | Dự phòng năng lực và rủi ro false positive |

Không dùng con số giá giả định như bảng giá thực tế. Đối chiếu bảng giá, quota, khả năng xử lý và cấu hình được phép của **Alibaba Cloud WAF tại region và ngày triển khai**. Kiểm tra cùng lúc chi phí vận hành exception, hỗ trợ khách hàng khi chặn nhầm và công sức quản lý rule.

Về governance, mỗi rule nên có:

- Mục đích bảo vệ và owner chịu trách nhiệm.
- Domain, URI, method, client và nhóm tài nguyên được áp dụng.
- Action và mức độ ưu tiên; tác động mong đợi.
- Ticket/đợt thay đổi, thời điểm kích hoạt, hướng rollback.
- Bằng chứng kiểm thử request đúng và request cần bị chặn.
- Ngày kiểm tra lại hoặc thời hạn exception.

Quy tắc cũ có thể trở nên quá rộng sau khi API thay đổi, nhất là khi thêm route, tích hợp webhook hoặc API version mới.

## 11. Bài thực hành: bảo vệ web và API trên môi trường lab

### 11.1. Kiến trúc bài lab

Chuẩn bị một ứng dụng mẫu với:

- Frontend công khai: **shop.example.com**.
- API: **api.example.com**, có các endpoint /api/products, /api/orders, /auth/login và /health.
- Origin chạy trên ECS/ACK hoặc ALB trong tài khoản được phép.
- Dịch vụ WAF trong cùng bối cảnh region/gói phù hợp; quyền cấu hình DNS, HTTPS và luật kiểm tra.
- Quyền xem log WAF, log ứng dụng và metric lỗi/latency để xác minh.

Không cần triển khai đủ hệ thống thanh toán thật: API orders có thể xử lý dữ liệu giả trong lab. Không phát traffic thử tải quá mức vào tài nguyên production hoặc bên thứ ba.

### 11.2. Kịch bản tiến hành

**Bước 1 — Đo baseline:** Khi chưa bật luật block mới, chạy một tập request hợp lệ gồm GET sản phẩm, search có tiếng Việt/ký tự đặc biệt, đăng nhập test, tạo đơn mẫu, OPTIONS CORS và webhook giả lập. Ghi status, latency và log.

**Bước 2 — Kết nối WAF:** Dùng hình thức tích hợp mà tài khoản hỗ trợ. Xác minh DNS/TLS/origin, request đi qua WAF và tới đúng backend. Kiểm tra source IP/forwarded headers theo chuỗi proxy tin cậy.

**Bước 3 — Bật managed rule ở mức quan sát:** Xem các rule match trên request hợp lệ và các test case bảo mật đã được phê duyệt. Ghi lại những ngoại lệ cần thiết, kèm bằng chứng.

**Bước 4 — Thêm custom rule hẹp:** Ví dụ giới hạn route quản trị theo nguồn vận hành được xác minh hoặc áp dụng cảnh báo/rate limit mức thấp ở endpoint thử nghiệm. Không áp dụng một số lượng request/phút cố định cho mọi client.

**Bước 5 — Kiểm thử regression:** Chạy lại toàn bộ request hợp lệ; so sánh HTTP status, p95 latency, tỷ lệ block và tỷ lệ thành công của giao dịch. Kiểm tra webhook/client máy tới máy có bị challenge ngoài ý muốn hay không.

**Bước 6 — Kiểm tra bypass:** Bằng phương pháp kiểm tra có quyền, xác minh các điểm vào công khai không bảo vệ đã được loại bỏ hoặc giới hạn; xác nhận origin chỉ chấp nhận những nguồn cần thiết.

**Bước 7 — Tạo dashboard và runbook:** Tạo báo cáo block-rate, top rule, 4xx/5xx, latency, lỗi origin. Viết cách tìm rule từ request ID và cách rollback rule khi có false positive.

### 11.3. Kết quả cần bàn giao

| Hạng mục | Bằng chứng |
| --- | --- |
| Kiến trúc | Sơ đồ request từ client qua WAF đến origin |
| Phạm vi | Danh sách domain/route/client được bảo vệ |
| Kết nối | DNS/TLS/origin đúng; request hợp lệ phục vụ được |
| Rule | Danh sách rule đang dùng, action, mục tiêu, owner |
| Kiểm thử | Kết quả request hợp lệ trước/sau thay đổi |
| Bảo vệ origin | Xác minh không có đường public bypass ngoài chủ đích |
| Quan sát | Log với request ID/rule ID, dashboard, alert |
| Rủi ro | Các false positive đã thấy, exception hẹp, rollback |
| Chi phí | Ước lượng lưu lượng, log và các thành phần liên quan |

### 11.4. Câu hỏi tự kiểm tra

1. Vì sao đã bật WAF nhưng origin vẫn có thể bị gọi trực tiếp?
2. Tại sao WAF cho phép request GET /orders/1001 không chứng minh người dùng có quyền xem đơn hàng?
3. Vì sao một rule chống bot dùng browser challenge có thể phá luồng webhook?
4. Khác biệt giữa security group, WAF, API Gateway và bảo vệ DDoS là gì?
5. Khi block-rate tăng mạnh, bằng chứng nào giúp phân biệt tấn công thật và false positive?
6. Lợi ích và rủi ro của việc allowlist IP source khi client đi qua nhiều lớp proxy?

## 12. Checklist vận hành WAF cho web và API

- [ ] Đã kiểm kê domain, route, phương thức HTTP, loại client và các endpoint nhạy cảm.
- [ ] Chọn đúng hình thức kết nối WAF hỗ trợ trong region/gói đang dùng.
- [ ] Kiểm tra DNS, chứng chỉ TLS, Host header, SNI và định tuyến WAF→origin.
- [ ] Đã hạn chế truy cập trực tiếp tới origin để giảm bypass, vẫn giữ được health check và luồng vận hành hợp lệ.
- [ ] Định nghĩa chuỗi proxy tin cậy và cách lấy IP thực của client.
- [ ] Managed rules và custom rules có owner, bằng chứng kiểm thử, quy trình review/rollback.
- [ ] Rate limiting phân biệt website, mobile, webhook và người dùng chung NAT.
- [ ] Xác thực, phân quyền, input validation, CSRF/CORS, idempotency và quota nghiệp vụ vẫn thực hiện tại tầng thích hợp.
- [ ] Dashboard có block-rate, top rule, lỗi 4xx/5xx, p95 latency và nguồn lỗi WAF/origin.
- [ ] Log được bảo vệ, che thông tin nhạy cảm và có retention phù hợp.
- [ ] Có runbook cho false positive, lỗi TLS/origin, đường bypass và tấn công lưu lượng lớn.
- [ ] Đã rà giới hạn protocol/body inspection, quota và chi phí WAF cùng các dịch vụ phụ trợ.

WAF là một lớp bảo vệ quan trọng khi công bố ứng dụng web và API trên Alibaba Cloud, nhưng hiệu quả thực tế đến từ **kiến trúc không có đường vòng**, **chính sách phù hợp với từng loại client**, **kiểm thử chống chặn nhầm** và **khả năng quan sát sau triển khai**. Kết hợp WAF với thiết kế VPC, phân quyền, bảo mật ứng dụng, giám sát và xử lý sự cố giúp bảo vệ hệ thống mà vẫn duy trì trải nghiệm người dùng.
