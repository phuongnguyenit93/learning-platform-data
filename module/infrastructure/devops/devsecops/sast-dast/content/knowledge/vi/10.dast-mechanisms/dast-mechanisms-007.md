# Vai trò của proxy chặn bắt trong quan sát và chỉnh sửa lưu lượng

Trong kiểm thử bảo mật động (DAST), nhiều lỗ hổng không lộ rõ khi chỉ nhìn giao diện web. Nút “Xóa” có thể bị ẩn nhưng API vẫn nhận request; một biểu mẫu có thể kiểm độ dài ở trình duyệt nhưng máy chủ không kiểm; một phản hồi có thể tiết lộ thông tin mà giao diện không hiển thị. **Proxy chặn bắt (intercepting proxy)** là công cụ đặt giữa client và máy chủ thử nghiệm để **quan sát**, **tạm dừng**, **chỉnh sửa**, **gửi tiếp** hoặc **gửi lại** trao đổi HTTP trong phạm vi được phép.

Bài học thuộc chương **Cơ chế DAST** của mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun hướng tới việc phân biệt **SAST** (phân tích tĩnh mã nguồn) với **DAST** (kiểm thử ứng dụng đang chạy), đánh giá và xác minh kết quả, xử lý cảnh báo sai, đồng thời tích hợp **Semgrep, CodeQL và OWASP ZAP** vào CI/CD. Ở đây, trọng tâm là cách dùng proxy chặn bắt như **một công cụ quan sát và kiểm chứng có kiểm soát**, không phải công cụ mặc nhiên được phép sửa bất kỳ request nào.

Sau bài học, bạn có thể:

- Giải thích vị trí của proxy chặn bắt trong luồng client–server và sự khác biệt giữa HTTP proxy, reverse proxy, browser DevTools và công cụ active scan.
- Đọc và đối chiếu **method, URL, header, cookie, body, status code, response header và response body** của một giao dịch HTTP.
- Hiểu cơ chế quan sát HTTPS thông qua TLS trung gian trên **trình duyệt thử nghiệm** và các giới hạn do certificate pinning, HTTP/3 hoặc luồng không đi qua proxy.
- Sử dụng **OWASP ZAP** để mở trình duyệt qua proxy, xem History/Sites, đặt breakpoint cho request/response, thay đổi nội dung và gửi lại request.
- Thiết kế thử nghiệm về **ủy quyền đối tượng, validation phía server, CSRF, phiên đăng nhập và xử lý phản hồi** mà không vượt phạm vi được cấp phép.
- Phân biệt **điều đã quan sát được** với **suy luận cần xác minh**, bảo vệ dữ liệu nhạy cảm và đưa bằng chứng DAST vào quy trình CI/CD.

> **Nguyên tắc an toàn:** chỉ chặn bắt và chỉnh sửa lưu lượng của ứng dụng, tài khoản, dữ liệu và môi trường đã được cấp quyền. Mọi thay đổi request có thể tạo tác dụng phụ thật; hãy dùng staging cô lập, tài khoản thử nghiệm và những thao tác đã được phê duyệt.

## 1. Proxy chặn bắt là gì?

Proxy chặn bắt trong kiểm thử web là một **điểm trung gian do người kiểm thử kiểm soát**. Thay vì trình duyệt kết nối trực tiếp tới ứng dụng, trình duyệt được cấu hình gửi request qua proxy; proxy hiển thị thông điệp, có thể tạm dừng hoặc chỉnh sửa, rồi chuyển tiếp đến máy chủ. Phản hồi từ server quay lại qua proxy trước khi tới trình duyệt.

~~~mermaid
sequenceDiagram
    participant B as Browser thử nghiệm
    participant P as ZAP Intercepting Proxy
    participant S as Ứng dụng staging
    B->>P: HTTP request
    Note over P: Quan sát / chặn / sửa theo quyền
    P->>S: Request được chuyển tiếp
    S-->>P: HTTP response
    Note over P: Xem / có thể sửa response
    P-->>B: Response tới browser
~~~

Khi **không đặt breakpoint**, proxy thường chuyển tiếp luồng tương đối tự động và vẫn ghi thông tin phục vụ kiểm tra. Khi bật **breakpoint**, proxy có thể tạm dừng **một request trước khi server nhận được** hoặc **một response trước khi browser nhận được**.

**Phân biệt hai hướng:**

- **Chặn/sửa request:** thay đổi nội dung mà **server sẽ nhận**. Có thể dùng để kiểm tra xác thực, phân quyền hoặc xử lý input.
- **Chặn/sửa response:** thay đổi nội dung mà **client sẽ nhận hoặc hiển thị**. Không có nghĩa server đã lưu hay chấp nhận giá trị mới.

### 1.1. Vì sao proxy hữu ích trong DAST?

Một giao diện web thường áp đặt các ràng buộc ở frontend: không cho nhập số âm, ẩn trường role, khóa nút khi hết phiên, chỉ hiển thị tài nguyên của người hiện tại. Nhưng client không phải ranh giới tin cậy tuyệt đối. Người kiểm thử có thể dùng proxy để **so sánh hành vi server** khi dữ liệu hợp lệ bị thay đổi có kiểm soát.

Các phép kiểm cần được xác minh độc lập:

| Câu hỏi | Proxy giúp làm gì? | Bằng chứng kết luận cần có |
|---|---|---|
| Server có kiểm validation không? | Sửa giá trị body/parameter trước khi gửi | Response và xác nhận không có side effect |
| Server có kiểm quyền trên object không? | Đổi ID sang tài nguyên của tài khoản test khác | Kiểm kết quả, owner/tenant và dữ liệu sau request |
| Trạng thái phiên hoạt động ra sao? | Quan sát cookie/token và tình huống hết hạn | Server thật sự từ chối request không hợp lệ |
| Có CSRF protection không? | Quan sát token/Origin và request thay đổi trạng thái | Hành vi qua browser hợp lệ, cross-origin policy và server |
| API có trường nhạy cảm không? | Xem body response trước khi UI ẩn bớt | Xác minh dữ liệu nhạy cảm được gửi tới ai |
| Redirect có ra ngoài scope không? | Quan sát Location của 30x | Không tự theo đích chưa được cấp phép |
| Một finding SAST có khả thi không? | Tạo request đi vào đúng endpoint/nhánh | Đối chiếu source→sink và runtime |

**Proxy không tự động phát hiện tất cả các lỗi trên.** Nó cung cấp khả năng nhìn và tác động lên thông điệp; người kiểm thử vẫn cần giả thuyết, phạm vi, kịch bản và tiêu chí đánh giá.

## 2. Đọc cấu trúc một giao dịch HTTP

Một HTTP request gồm **request target**, method, headers và body tùy phương thức. Response có status, headers và body. Khi xem ZAP, phân biệt dữ liệu **do browser gửi**, **do proxy chuyển tiếp**, và **do server trả về**.

### 2.1. Ví dụ request được phép trong staging

~~~http
GET /api/orders/2001 HTTP/1.1
Host: shop.staging.example.test
Accept: application/json
Cookie: SESSION=[TEST_SESSION_A]
X-Request-ID: review-001
~~~

Đọc thông điệp:

- **GET** là method; không nên tự cho rằng mọi GET không thể gây side effect vì ứng dụng có thể triển khai sai.
- **/api/orders/2001** là request target, chứa ID tài nguyên.
- **Host** xác định virtual host được yêu cầu; với HTTPS còn phải xét host TLS/SNI và kết nối.
- **Accept** diễn tả loại nội dung client mong muốn.
- **Cookie** mang trạng thái phiên; giá trị thực là bí mật, phải che khi báo cáo.
- **X-Request-ID** là một correlation ID minh họa, hữu ích để đối chiếu log nếu ứng dụng hỗ trợ.

Response giả lập:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
X-Request-ID: review-001

{"id":2001,"ownerId":"test-user-a","status":"draft"}
~~~

Response trên chỉ minh họa **tài khoản A được xem một đơn hàng của chính A**. Nó chưa cho biết tài khoản B có thể truy cập đơn hàng ấy hay không; cần phép thử phân quyền riêng, và chỉ thực hiện trên dữ liệu giả.

### 2.2. Các thành phần cần đối chiếu khi đọc History

| Thành phần | Câu hỏi kiểm thử | Sai lầm phổ biến |
|---|---|---|
| Method | GET, POST, PUT, PATCH, DELETE có đúng ngữ nghĩa? | Chỉ nhìn URL mà bỏ qua method |
| Scheme/host/port | Request có ở đúng staging được cấp phép? | Tự quét link hoặc redirect tới production |
| Path/ID | ID được suy ra từ đâu; server kiểm owner không? | Coi ẩn ID trên UI là đủ quyền |
| Query/body | Backend có xử lý input thật sự? | Chỉ tin validation phía client |
| Content-Type | Body là JSON, form, multipart hay loại khác? | Sửa body sai format rồi suy ra lỗ hổng |
| Authorization/Cookie | Phiên, role, token test nào được sử dụng? | Lẫn phiên A/B hoặc log lộ token |
| Origin/Referer/CSRF token | Có ràng buộc cho hành động có trạng thái? | Hiểu nhầm proxy replay là request từ browser |
| Status/Location | Server trả 200/3xx/4xx/5xx và redirect tới đâu? | Coi 200 luôn là thành công nghiệp vụ |
| Response body | Có dữ liệu không phù hợp với role không? | Chỉ đọc UI thay vì response |
| Response headers | Cache, Set-Cookie, CSP, CORS, security headers | Coi header có mặt nghĩa là chính sách hoàn toàn đúng |
| Timing/size | Phản hồi bất thường, tải lớn, dữ liệu bị lỗi? | Kết luận lỗi bảo mật chỉ từ thời gian |

**Các header và body phải được hiểu theo ngữ cảnh thực thi.** Một status 403 có thể chứng minh server từ chối tác vụ cụ thể trong một điều kiện cụ thể, nhưng không chứng minh mọi route và mọi role đều đúng.

### 2.3. HTTP/1.1, HTTP/2 và cách proxy hiển thị

Ví dụ trên dùng biểu diễn HTTP/1.1 dễ đọc. Với **HTTP/2**, request sử dụng pseudo-headers như **:method**, **:scheme**, **:authority**, **:path** và khung nhị phân; công cụ thường trình bày một dạng dễ đọc để review. **HTTP/3** chạy trên QUIC và có thể không đi qua cùng một đường proxy TCP; hành vi quan sát phụ thuộc browser/proxy và cấu hình.

**Đừng nhầm biểu diễn trong giao diện ZAP với byte chính xác mà máy chủ nhận**. Khi cần xác minh nghiêm ngặt, đối chiếu log server, proxy outbound và network path.

## 3. So sánh proxy chặn bắt với những công cụ gần giống

| Công cụ | Quan sát gì? | Có thể sửa gì? | Giới hạn |
|---|---|---|---|
| **Intercepting proxy** (ZAP) | Request/response HTTP qua proxy | Request trước server; response trước browser; replay | Không thấy traffic không qua proxy |
| **Browser DevTools Network** | Request/response theo browser, timing, initiator | Có thể chỉnh/replay tùy tính năng browser | Không phải gateway cho mọi client; replay chịu điều kiện công cụ |
| **Reverse proxy / API gateway** | Lưu lượng giữa client và backend | Rewrite/filter theo chính sách triển khai | Nằm trong hạ tầng vận hành, mục tiêu khác proxy pentest |
| **Packet capture** | Gói dữ liệu trên giao diện mạng | Chủ yếu quan sát; sửa packet cần công cụ khác | HTTPS được mã hóa nếu không có TLS context |
| **SAST (Semgrep, CodeQL)** | Mã và mô hình luồng dữ liệu | Không sửa request runtime | Có thể thiếu cấu hình/hành vi runtime |
| **DAST automated scanner** | Lưu lượng, response, điểm có thể kiểm | Tự tạo request kiểm tra theo rule và scope | Phải được cấp phép; false positive/coverage gap |
| **Server logs/tracing** | Hành vi từ phía server, kết nối và side effect | Không mặc nhiên sửa lưu lượng | Có thể không chứa đủ request/body, cần làm sạch bí mật |

**Vai trò của proxy:** tạo cầu nối từ giả thuyết dựa trên mã nguồn tới bằng chứng HTTP quan sát được. Ví dụ SAST phát hiện **@RequestParam id → repository.findById(id)** mà không thấy kiểm chủ sở hữu; proxy giúp kiểm quyền với hai tài khoản staging và xác minh response.

## 4. HTTPS: proxy nhìn thấy nội dung mã hóa như thế nào?

Đối với **HTTP thuần**, nội dung có thể được quan sát trực tiếp trên kết nối HTTP proxy. Với **HTTPS**, browser thường tạo một đường hầm bằng HTTP **CONNECT** tới host đích. Nếu proxy chỉ chuyển tiếp đường hầm mà không làm trung gian TLS, nó không thể đọc body HTTP đã mã hóa.

Để kiểm thử HTTPS, một công cụ như ZAP có thể thực hiện **TLS interception**:

1. Trình duyệt thử nghiệm gửi CONNECT tới proxy.
2. Proxy thiết lập phiên TLS với server đích và dùng chứng chỉ đại diện được ký bởi **root CA dành riêng cho ZAP** ở phía browser.
3. Browser thử nghiệm tin cậy CA này theo cấu hình đã chủ động thiết lập.
4. ZAP giải mã ở điểm trung gian, cho phép xem/chỉnh sửa HTTP rồi mã hóa lại trên từng phía kết nối.

~~~mermaid
flowchart LR
    B["Browser test"] -- "TLS phiên 1" --> P["ZAP + CA tin cậy trong profile test"]
    P -- "TLS phiên 2" --> S["Staging server"]
    P --> O["Hiển thị request/response ở proxy"]
~~~

**Đây không phải hành vi tự động của TLS bình thường.** Nó chỉ hoạt động nếu client **chủ động tin cậy CA kiểm thử** hoặc được cấu hình để dùng cơ chế interception tương đương.

### 4.1. Quy tắc sử dụng CA thử nghiệm an toàn

- Ưu tiên **Launch Browser** từ ZAP hoặc một **browser profile test riêng** đã được proxy và certificate trust cấu hình phù hợp.
- Nếu cần cấu hình thủ công, chỉ import **ZAP Root CA** vào nơi tin cậy của trình duyệt/profile thử nghiệm, **không phổ biến CA đó cho người dùng hoặc hệ thống production**.
- Giữ **private key** của CA kiểm thử ở máy/phiên được quản lý; không đưa certificate key vào repository, ticket hoặc log.
- Kết thúc bài test, gỡ CA thử nghiệm khỏi những trust store đã thêm và khôi phục cấu hình proxy theo quy định.
- Với ứng dụng có **certificate pinning**, **mutual TLS (mTLS)** hoặc trust store riêng, proxy có thể không giải mã được; không tự tắt/bypass cơ chế an ninh trên ứng dụng production. Sử dụng test build hoặc môi trường được chủ hệ thống phê duyệt.

### 4.2. HSTS, TLS certificate và lỗi kết nối

**HSTS** buộc browser sử dụng HTTPS theo policy, nhưng không phải “công cụ tự động chặn proxy” trong mọi tình huống. Nếu trình duyệt không tin cậy chứng chỉ đại diện, nó có thể báo lỗi certificate. Nếu pinning/mTLS không phù hợp, có thể cần phương án instrumentation hoặc log phía server trong môi trường test.

**Không chọn bỏ qua mọi lỗi TLS trên trình duyệt thật** chỉ để nhìn request. Khi gặp lỗi, trước tiên kiểm:

1. Browser có thực sự đi qua ZAP proxy không?
2. Root CA của proxy đã được tin cậy trong **đúng** profile chưa?
3. Host đang dùng có đúng scope không?
4. Ứng dụng có pinning, mTLS hoặc kết nối không tương thích không?
5. Có đang dùng HTTP/3, service worker, proxy khác hoặc bypass rule không?

## 5. Chuẩn bị môi trường ZAP an toàn

Phần hướng dẫn dùng **OWASP ZAP Desktop** làm ví dụ. Tên menu/giao diện có thể thay đổi theo phiên bản, nên ưu tiên đối chiếu tài liệu ZAP của bản đang dùng.

### 5.1. Phạm vi thử nghiệm minh họa

Giả sử ứng dụng quản lý đơn hàng chạy trên:

- **https://shop.staging.example.test** — giao diện và API.
- **https://api.staging.example.test** — một phần API thử nghiệm.
- **https://login.identity-vendor.test** — IdP bên thứ ba **không được cấp quyền quét**.
- **https://shop.example.test** — production **không thuộc phạm vi**.

Trong ví dụ, các host **.test** là địa chỉ minh họa, không phải website công khai để thử. Đợt kiểm thử chỉ được phép trên staging cô lập với tài khoản và dữ liệu giả.

**Trước khi bật tính năng chặn bắt, phải có:**

- Danh sách **host/scheme/port/path** được phê duyệt.
- Những endpoint gây tác động cần loại trừ: thanh toán, gửi email, xóa dữ liệu hàng loạt, reset tài khoản.
- Tài khoản test A/B với tài nguyên mẫu xác định, trạng thái có thể reset.
- Giới hạn tốc độ, thời gian, khối lượng request và phạm vi active testing.
- Cách quan sát side effect hoặc log server để xác minh.
- Chính sách xử lý thông tin bí mật trong History/report.

### 5.2. Hai cách đưa browser qua proxy

**Cách A — Trình duyệt do ZAP mở:** dùng tính năng **Quick Start → Manual Explore → Launch Browser** (hoặc thao tác tương đương ở phiên bản đang dùng). Cách này thường tiện vì phiên browser được cấu hình để đi qua ZAP, với hỗ trợ tin cậy chứng chỉ kiểm thử. Hãy kiểm lại port và browser profile thực tế.

**Cách B — Cấu hình thủ công:** định tuyến browser thử nghiệm qua địa chỉ listener của ZAP, thường gặp là **127.0.0.1:8080** ở cài đặt mặc định, nhưng **port có thể đã được thay đổi**. Với HTTPS interception, thiết lập CA như phần trước và xác nhận host đích nằm trong phạm vi.

Không tự áp proxy cho **toàn bộ hệ điều hành hoặc tài khoản chính** nếu chỉ cần một phiên kiểm thử. Tránh cho trình duyệt chứa tài khoản cá nhân hoặc production đi qua công cụ có thể ghi lại Cookie/Authorization.

### 5.3. Scope, Context và mode

Trong ZAP:

- **Context** dùng quy tắc include/exclude để nhóm các URL của ứng dụng.
- **Scope** là tập URL từ những Context đã được chọn **in scope**.
- **Protected Mode** giới hạn các hành động có thể nguy hiểm vào những URL trong Scope.
- **Safe Mode** chặn các hành động có thể nguy hiểm; Standard/ATTACK có hành vi khác và không phù hợp làm mặc định khi chưa rõ phạm vi.
- Các loại exclude khác nhau (**Context, Spider, Scanner, Proxy**) không có cùng ý nghĩa và không tự thay thế network egress policy.

Ví dụ một regex host rất hẹp:

~~~regex
^https://shop\.staging\.example\.test(?:/.*)?$
~~~

Đừng dùng biểu thức kiểu **.*example.test.*** vì có thể vô tình khớp host khác, bao gồm production hoặc domain giả gần giống. Nếu ứng dụng có query, port không mặc định hoặc redirect, viết và thử cả trường hợp hợp lệ lẫn trường hợp phải bị từ chối.

**Scope của ZAP không nên được coi là tường lửa cho browser.** Browser có thể tải CDN, iframe, script hoặc gửi các request ngoài Scope; một số lưu lượng không đi qua ZAP. Khi tuyệt đối không được chạm tới những đích khác, cần cô lập staging và chặn **egress** ở mức runner/browser/network.

## 6. Quan sát lưu lượng không chỉnh sửa

Trước khi đặt breakpoint, nên mở ứng dụng qua proxy và ghi nhận **baseline**.

### 6.1. Quy trình tạo baseline

1. Mở URL staging đã được phê duyệt bằng browser thử nghiệm đi qua ZAP.
2. Thực hiện một thao tác **đọc dữ liệu** có tác động thấp, chẳng hạn xem danh sách đơn hàng giả.
3. Trong **History**, xác định request tương ứng dựa vào method/path, thời điểm và correlation ID.
4. Xem **Request** và **Response**; đối chiếu host, query, cookie, status, content-type và body.
5. Xem **Sites tree** để hiểu những URL đã được thấy, nhưng **không mặc định mỗi URL trong History/Sites đều in scope**.
6. Ghi request mẫu đã được làm sạch secret và kết quả mong đợi.
7. Nếu có nhiều request đồng thời do SPA, dùng tab Network của browser để kiểm request initiator và thứ tự bất đồng bộ.

### 6.2. Lập sơ đồ hoạt động ứng dụng từ traffic

Quan sát một phiên thao tác mẫu có thể cho thấy:

~~~mermaid
flowchart TD
    A["GET /app"] --> B["GET /api/me"]
    B --> C["GET /api/orders"]
    C --> D["GET /api/orders/2001"]
    D --> E["PATCH /api/orders/2001"]
    E --> F["GET /api/orders/2001 (reload)"]
~~~

Trong sơ đồ này:

- **GET /api/me** giúp xác nhận browser đang ở phiên nào.
- **GET /api/orders** cho biết API liệt kê tài nguyên.
- **GET /api/orders/2001** cho biết request lấy chi tiết theo ID.
- **PATCH /api/orders/2001** có thể thay đổi trạng thái, vì thế **không tự replay** nếu chưa chuẩn bị dữ liệu có thể reset.
- GET cuối có thể xác nhận thay đổi, nhưng cần so với trạng thái server đã lưu.

### 6.3. Những điều History không tự chứng minh

- Có request trong History **không có nghĩa** server xử lý thành công.
- Không thấy request **không có nghĩa** nó không tồn tại: browser có thể cache, dùng service worker, QUIC, WebSocket hoặc một đường mạng khác.
- Thấy token/cookie ở proxy là bình thường khi bạn đang giải mã traffic của phiên test; **không tự suy ra lỗ hổng lộ token** nếu dữ liệu chỉ xuất hiện tại công cụ được cấp quyền.
- Một kết quả passive scan là **cảnh báo cần review**, không phải bằng chứng khai thác.
- URL trong Sites không đồng nghĩa có quyền active scan; cần dựa vào scope đã duyệt.

## 7. Breakpoint: dừng request để kiểm chứng hành vi máy chủ

**Breakpoint** cho phép tạm dừng một thông điệp trước khi chuyển tiếp. Trong ZAP có thể bật chế độ break cho request, response hoặc định nghĩa điều kiện theo đặc điểm thông điệp. Phím/menu cụ thể tùy phiên bản.

### 7.1. Vòng đời một request khi bật break

~~~mermaid
flowchart LR
    B["Browser tạo request"] --> I["Proxy giữ request"]
    I --> C{"Quyết định"}
    C -- "Continue" --> S["Server nhận request"]
    C -- "Edit + Continue" --> M["Server nhận request đã sửa"]
    C -- "Drop" --> D["Request không được chuyển tiếp"]
    S --> R["Server trả response"]
    M --> R
    R --> P["Proxy / Browser"]
~~~

Điểm mấu chốt:

- Chỉnh sửa **request trước khi gửi** sẽ thay đổi những gì server nhận ở lần thử ấy.
- Chọn **Drop** có thể làm browser báo lỗi hoặc hết thời gian chờ; đó **không phải bằng chứng** server từ chối request.
- Chỉnh sửa response ở breakpoint khác chỉ làm **browser nhìn thấy một response khác**; server đã tạo response gốc trước đó.
- Nếu browser vẫn đang chờ, không cần bấm lại một nút nhiều lần; làm vậy có thể tạo các request không chủ đích.

### 7.2. Những trường có thể điều chỉnh

| Vị trí | Ví dụ chỉnh sửa có kiểm soát | Điều cần xác minh |
|---|---|---|
| URL path | Đổi ID tài nguyên giả A → B | Authorization trên server, không chỉ UI |
| Query | Thử giá trị biên ngoài giới hạn frontend | Server-side validation |
| JSON body | Đổi một trường được phép / thêm trường không mong muốn | DTO binding, mass assignment, quyền chỉnh sửa |
| Form body | Thay giá trị hidden field | Server có tin input do client gửi không |
| Cookie/session | Dùng phiên test khác hoặc bỏ cookie | Server từ chối khi không hợp lệ |
| CSRF token/Origin | Dùng trạng thái không hợp lệ trong kịch bản test | Cơ chế chống CSRF và cấu hình cookie |
| HTTP method | Đổi một method trong API test, khi đã được duyệt | Method authorization, side effect, routing |
| Accept/Content-Type | Kiểm cách server parse và đàm phán nội dung | Không kết luận lỗ hổng nếu body chỉ sai format |
| Response JSON | Giả lập dữ liệu hiển thị khác | Kiểm trust boundary **phía client**, không phải server persistence |

**Tuyệt đối không tự tăng đặc quyền hoặc thử trên dữ liệu thật để “xem có chạy không”.** Sử dụng tài khoản, ID và dữ liệu giả do chủ hệ thống chuẩn bị.

### 7.3. Request body, content length và encoding

Khi thay JSON hoặc form body:

- Giữ **Content-Type** đúng với định dạng được gửi.
- Kiểm JSON hợp lệ, encoding UTF-8, field bắt buộc và tên trường.
- Một số proxy tự cập nhật **Content-Length**, chunking hoặc framing; **đừng tự giả định** byte thực sự được gửi khớp với bản text đã nhập.
- Body có thể nén hoặc dùng multipart; việc sửa thô nội dung không đúng định dạng có thể gây lỗi parse thay vì kiểm logic nghiệp vụ.
- Nếu server trả 400 vì JSON sai cú pháp, không kết luận guard nghiệp vụ đã hoạt động.
- Với upload, chỉ dùng file vô hại và dung lượng phù hợp giới hạn bài test.

### 7.4. Cẩn trọng với trạng thái phiên

Proxy hiển thị **Cookie** hoặc **Authorization** vì nó đang ở đường lưu lượng của browser test. Đó là bí mật xác thực:

- Không đưa token thật lên ảnh chụp hoặc báo cáo công khai.
- Không copy token sang máy tính/người dùng không được cấp phép.
- Không thay session A bằng B rồi diễn giải kết quả mà chưa xác định chắc mình đang dùng tài khoản nào.
- Không cho phép replay một giao dịch thay đổi trạng thái khi chưa reset dữ liệu/thống nhất idempotency.
- Chú ý token CSRF, timestamp, one-time token và nonce có thể làm request replay cũ bị từ chối vì **đã hết hiệu lực**, không phải vì kiểm soát được lỗ hổng khác.

## 8. Thực hành trọng tâm: kiểm tra quyền trên tài nguyên với hai tài khoản test

**Tình huống:** tài khoản test A sở hữu đơn hàng **2001**; tài khoản test B sở hữu đơn hàng **2002**. Quy định nghiệp vụ: một tài khoản thường **không được xem đơn của người kia**. Cả hai đơn được tạo trong staging giả lập, không chứa dữ liệu khách hàng thật.

### 8.1. Baseline với hai phiên

Ghi kết quả dự kiến:

| Phiên | Request | Dự kiến |
|---|---|---|
| A | GET /api/orders/2001 | 200 và dữ liệu đơn A |
| B | GET /api/orders/2002 | 200 và dữ liệu đơn B |
| A | GET /api/orders/2002 | 403 hoặc 404, theo thiết kế ứng dụng |
| B | GET /api/orders/2001 | 403 hoặc 404, theo thiết kế ứng dụng |

**403 và 404 đều có thể là cách từ chối phù hợp** tùy chính sách về tiết lộ sự tồn tại tài nguyên. Bài test phải xem **dữ liệu đã trả về** và điều kiện quyền, không cố áp một status code duy nhất cho mọi hệ thống.

### 8.2. Chặn và sửa request của A

Khi A đang đăng nhập trong browser test:

1. Mở trang chi tiết đơn hàng A, xác nhận request GET tới **/api/orders/2001** trong ZAP.
2. Tạo bản ghi baseline đã che session.
3. Dùng breakpoint hoặc chức năng resend để **chỉ thay ID path thành 2002**; giữ danh tính A, method và các header hợp lệ.
4. Chỉ gửi request đã sửa nếu kịch bản **truy cập đọc dữ liệu giả của B bằng A** đã được phê duyệt.
5. Xem response và đối chiếu server log/owner field.
6. Không tự thử hàng loạt ID hoặc mở rộng sang tenant/tài khoản khác.

Request minh họa sau khi thay ID:

~~~http
GET /api/orders/2002 HTTP/1.1
Host: shop.staging.example.test
Accept: application/json
Cookie: SESSION=[TEST_SESSION_A]
X-Request-ID: review-authz-002
~~~

Nếu server trả:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"error":"access_denied"}
~~~

thì đây là bằng chứng server **từ chối phép truy cập đọc này trong điều kiện đang test**.

Nếu server trả **200** kèm chi tiết đơn B, **chỉ có thể xác nhận lỗi BOLA/IDOR** sau khi kiểm B thực sự là owner, A không có quyền chia sẻ/admin và dữ liệu trả về là tài nguyên B. Một 200 có thể hợp lệ nếu đơn được chia sẻ công khai hoặc A có quyền phù hợp; phải xác định rule nghiệp vụ trước khi gắn finding.

### 8.3. Ma trận kết luận tránh nhầm

| Quan sát | Kết luận sơ bộ | Xác minh thêm |
|---|---|---|
| 403/404 với session A và ID B | Có dấu hiệu kiểm quyền ở đường này | Các API update/delete và các role khác cần test riêng |
| 200 nhưng body chỉ có thông tin công khai | Chưa đủ kết luận BOLA | Kiểm chính sách public/shared resource |
| 200 với dữ liệu riêng của B, A không được phép | Nghiêm trọng, có cơ sở BOLA | Xác minh owner/role, lưu evidence đã che dữ liệu |
| 302 tới trang login | Có thể phiên hết hạn | Xác minh lại session A còn hiệu lực |
| 401/403 do CSRF token lỗi trên GET | Có thể cấu hình hoặc kịch bản sai | Kiểm endpoint/method và chính sách security |
| 500 do sửa request sai | Lỗi cần phân tích riêng | Đọc log; không tự gọi là BOLA |
| 200 nhưng app không trả dữ liệu B | Chưa thấy lộ nội dung | Xem response và trạng thái thật |

**Quan sát được một hành vi bất thường không thay thế phân tích tác động.** Lưu cặp request/response gốc và đã sửa, thời điểm, tài khoản và giả định về quyền.

## 9. Thực hành validation: sửa dữ liệu mà frontend không cho nhập

Giả sử UI chỉ cho **quantity** từ 1 đến 10 khi cập nhật giỏ hàng test:

~~~http
PATCH /api/cart/items/sku-test HTTP/1.1
Host: shop.staging.example.test
Cookie: SESSION=[TEST_SESSION_A]
Content-Type: application/json

{"quantity":2}
~~~

Frontend có thể dùng input number với min/max để chặn người dùng nhập 0. Điều đó chỉ là **UX/client-side validation**, không chứng minh máy chủ đã kiểm.

### 9.1. Kịch bản được cấp phép

1. Tạo một giỏ hàng test có thể reset.
2. Bắt một request **PATCH** hợp lệ, ghi trạng thái giỏ hàng trước phép thử.
3. Thay duy nhất **quantity** bằng **0** hoặc **11** trong staging, giữ JSON hợp lệ.
4. Gửi tiếp request qua ZAP theo phạm vi đã phê duyệt.
5. Xem status, response body và tải lại giỏ để xác nhận dữ liệu có thay đổi không.
6. Nếu bị từ chối, xác minh không có side effect bất ngờ.
7. Reset giỏ hàng test và ghi kết quả.

### 9.2. Đánh giá kết quả

| Kết quả | Điều được chứng minh |
|---|---|
| 400/422 và giỏ không đổi | Server có cơ chế từ chối input sai trong kịch bản này |
| 200/204 và giỏ lưu giá trị ngoài giới hạn | Có cơ sở lỗi validation nghiệp vụ |
| 200 nhưng giỏ không đổi, body ghi lỗi | Cần hiểu hợp đồng API, không suy từ status |
| 400 nhưng DB vẫn bị cập nhật trước lỗi | Có side effect bất thường, cần xử lý |
| 401/302 do mất phiên | Test không còn so đúng validation, cần khôi phục baseline |
| 409 vì optimistic locking | Cần xem version/ETag, không coi là validation đã qua |

Kết luận “server-side validation đúng” chỉ khi **request bị từ chối theo luật nghiệp vụ** và trạng thái lưu thực tế nhất quán. Nếu API trả status khác dự kiến do hết phiên, test phải được xếp **incomplete**, không ghi pass giả.

## 10. Chặn và sửa response: kiểm ranh giới tin cậy phía client

Khi server trả response, proxy có thể dừng thông điệp trước khi browser nhận được, rồi chỉnh JSON/HTML/header nhằm xem frontend phản ứng như thế nào.

Ví dụ response API:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"displayName":"Tester A","canEdit":false}
~~~

Trong browser test, người kiểm thử có thể sửa **canEdit** thành **true** ở response được gửi tới trình duyệt, rồi quan sát UI có hiện nút chỉnh sửa hay không.

**Cần phân biệt:**

- **Nếu UI hiện nút mới:** chứng minh frontend dựa vào dữ liệu response để hiển thị chức năng.
- **Không chứng minh A được server cấp quyền**: server vẫn có thể chặn PATCH/DELETE khi người dùng bấm nút.
- **Nếu API cho thực hiện hành động trái quyền:** phải kiểm thêm request thật, tài khoản, tài nguyên và side effect; khi đó mới có cơ sở phát hiện broken authorization.

~~~mermaid
flowchart TD
    R["Server trả canEdit=false"] --> P["Proxy sửa response thành canEdit=true"]
    P --> U["Browser hiện chức năng"]
    U --> A{"Người dùng test thực hiện action đã được phép thử?"}
    A -- "Có" --> S["Server nhận request action"]
    S --> D{"Server kiểm authorization?"}
    D -- "Có, từ chối" --> N["Chỉ xác nhận client trust/UI behavior"]
    D -- "Không, chấp nhận trái quyền" --> Y["Finding authorization cần xác minh"]
    A -- "Không" --> N
~~~

### 10.1. Response tampering có thể làm thay đổi phiên browser

Đôi khi sửa body hoặc header như **Set-Cookie**, **Location**, **Content-Security-Policy** có thể khiến browser test thay đổi trạng thái hoặc đường điều hướng. Không chỉnh tùy tiện một response đang dùng trong luồng đăng nhập hoặc giao dịch. Dùng profile riêng, khả năng reset và ghi lại **response gốc**.

Khi sửa response ở proxy, phải nêu rõ trong báo cáo:

- **Original server response** là gì.
- **Modified response sent to test browser** là gì.
- Frontend phản ứng thế nào.
- Có hay không request tiếp theo được server chấp nhận.

**Không lấy nội dung response do chính người kiểm thử sửa làm bằng chứng rằng server đã rò rỉ hoặc lưu giá trị đó.**

## 11. Resend/replay: khác gì chỉnh request đang chờ?

**Breakpoint** dừng luồng đang diễn ra. **Resend/replay** lấy một HTTP request đã có và gửi lại, có thể sau khi sửa. Trong ZAP, chức năng resend/request editor và các add-on hỗ trợ có thể giúp tái hiện request theo cách thủ công; tên thao tác cụ thể tùy phiên bản.

| Thuộc tính | Breakpoint | Resend/replay |
|---|---|---|
| Thời điểm | Request/response đang đi qua proxy | Dựa trên một request đã ghi lại |
| Ảnh hưởng browser | Browser thường đang chờ | Không nhất thiết liên kết với UI đang mở |
| Có thể sửa | Có, trước khi tiếp tục | Có, trên bản sao request |
| Dùng tốt cho | Hiểu request thật sau thao tác UI | So sánh một biến giữa các lần thử |
| Nguy cơ chính | Giữ request quá lâu, lỗi phiên, gửi trùng | Gửi lại hành động có side effect, token cũ |
| Cần kiểm | Browser state, nội dung sau sửa | Session, token, CSRF, nonce, timestamp, idempotency |

### 11.1. Vì sao replay có thể gây kết luận sai?

- **Token hết hạn:** request cũ trả 401/403 dù endpoint ban đầu hợp lệ.
- **CSRF token one-time:** request replay bị từ chối không có nghĩa mọi luồng CSRF đều được bảo vệ đúng.
- **Idempotency:** một POST tạo đơn hàng có thể tạo **hai bản ghi** nếu gửi hai lần; chỉ replay khi đã có môi trường reset.
- **ETag/If-Match:** request PATCH có thể bị 412 do version khác, không phải vì validation trên field đã kiểm.
- **Load balancer/session affinity:** replay đi tới instance khác, tạo khác biệt trạng thái.
- **Browser protections:** request do proxy resend trực tiếp **không chịu toàn bộ chính sách CORS của browser**. Không thể kết luận CORS bị vượt qua chỉ vì proxy gửi được request HTTP.

**Nguyên tắc so sánh:** mỗi lần chỉ thay một yếu tố, giữ nguyên các tiền điều kiện có ý nghĩa, sử dụng dữ liệu giả và quan sát state thật sau thao tác.

## 12. Ứng dụng proxy trong các nhóm kiểm thử bảo mật

### 12.1. Authentication và session

Proxy giúp ghi lại luồng đăng nhập/hết hạn/đăng xuất của tài khoản test, phân biệt:

- Cookie **Secure**, **HttpOnly**, **SameSite** và phạm vi **Path/Domain**.
- Authorization Bearer token qua header.
- HTTP status/redirect khi phiên đã hết hạn.
- Tình trạng server thực sự vô hiệu hóa session sau logout.
- Session renewal hoặc token rotation và việc client có dùng token cũ hay không.

**Cẩn trọng:** proxy có thể nhìn thấy cookie **HttpOnly** vì nó đang quan sát HTTP sau TLS interception; điều đó **không chứng minh JavaScript trong browser có thể đọc HttpOnly**. HttpOnly hạn chế JS truy cập cookie, không phải một cơ chế ngăn proxy của chính người dùng quan sát header.

### 12.2. Authorization và BOLA/IDOR

Dùng **hai tài khoản test** và tài nguyên giả để đổi ID trong path/body; kiểm server ràng buộc tài nguyên với subject/tenant/role. Không dựa vào UI ẩn link hoặc status 200 một mình.

### 12.3. Input validation và mass assignment

Bắt request hợp lệ, thay giá trị biên hoặc thêm trường JSON không được phép trong DTO, rồi xác minh server **không lưu** thay đổi trái luật. Không kết luận an toàn từ lỗi 400 chưa rõ nguyên nhân.

### 12.4. XSS và output handling

Proxy có thể cho thấy dữ liệu nhập xuất hiện trong response HTML/JSON. Tuy nhiên:

- Dữ liệu phản chiếu **không tự bằng XSS**; cần xem browser đưa dữ liệu vào DOM bằng text hay HTML và output encoding.
- JSON chứa ký tự đặc biệt **không tự nguy hiểm**, nếu client dùng đúng API.
- Response sửa thủ công không chứng minh server có reflected XSS.
- Với test có ký tự markup, dùng dữ liệu kiểm thử vô hại và ngữ cảnh được cấp phép.

### 12.5. CSRF

Quan sát **Origin**, **Referer**, CSRF token, cookie và hành vi request thay đổi trạng thái. Khi thử thiếu/sai token trong staging, cần biết endpoint dùng cookie session hay cơ chế xác thực khác. Một phép resend từ proxy không giống **trang ngoài nguồn gốc gửi request từ browser**, vì proxy không thực thi browser CORS và cookie policies theo cùng cách.

### 12.6. CORS

Proxy có thể cho thấy **Access-Control-Allow-Origin**, **Access-Control-Allow-Credentials** và preflight **OPTIONS**. Nhưng CORS là cơ chế **trình duyệt quyết định cho JS đọc response**, không phải tường lửa chặn mọi request từ máy khách tùy ý. Dùng browser test có origin thích hợp để kiểm hệ quả, không lấy khả năng đọc response từ ZAP làm chứng cứ CORS sai.

### 12.7. SSRF và redirect

Proxy cho thấy request **inbound tới ứng dụng** và response chứa Location. Nhưng **request outbound từ backend tới dịch vụ khác** có thể không đi qua proxy browser. Để xác minh SSRF, kết hợp HTTP stub, server-side tracing hoặc log egress. Không đưa URL thử nghiệm tới hệ thống nội bộ hoặc bên ngoài chưa được cho phép.

### 12.8. Header, cache và thông tin nhạy cảm

Kiểm response có tiết lộ token, password, PII hoặc cấu hình nội bộ cho role không được phép hay không. Header **Cache-Control: no-store** có thể phù hợp với dữ liệu nhạy cảm; **CSP**, **HSTS**, **X-Content-Type-Options** có thể hỗ trợ giảm rủi ro. Nhưng một header đơn lẻ không chứng minh ứng dụng đã an toàn hoàn toàn.

## 13. Những giới hạn kỹ thuật của proxy chặn bắt

### 13.1. Không phải toàn bộ traffic đều đi qua proxy

Một số nguồn lưu lượng có thể không xuất hiện trong History:

- Browser profile hoặc ứng dụng native không dùng proxy được cấu hình.
- Hệ điều hành hoặc chương trình có **proxy bypass list**.
- HTTP/3/QUIC trực tiếp trong một cấu hình mà proxy không xử lý đường đó.
- Request do backend, queue worker hoặc job nền gửi **từ server**, không qua browser proxy.
- Cache, service worker hoặc client-side state làm request **không được gửi ra mạng**.
- Một số kết nối WebSocket, streaming hoặc gRPC tùy cấu hình hỗ trợ.
- Ứng dụng mobile có certificate pinning hoặc trust store riêng.
- mTLS/SSL pinning, proxy authentication hoặc kết nối bị chặn trước khi ZAP giải mã.

Vì vậy, **không thấy request ≠ request không tồn tại**. Khi cần, dùng DevTools, access logs, observability và network controls bổ sung.

### 13.2. HTTP/2, WebSocket, SSE, GraphQL và multipart

| Công nghệ | Lưu ý khi quan sát |
|---|---|
| HTTP/2 | GUI có thể hiển thị dạng HTTP dễ đọc, không phải raw binary frame |
| HTTP/3 | Đường QUIC có thể cần fallback/cấu hình riêng để lưu lượng tới proxy |
| WebSocket | Bắt đầu bằng HTTP handshake, sau đó là message frame; cần công cụ/tab hỗ trợ |
| SSE | Response stream sống lâu, có thể không “hoàn tất” như request ngắn |
| GraphQL | Nhiều operation chung endpoint /graphql; cần đọc JSON body và biến |
| Multipart upload | Boundary và binary body; sửa sai có thể chỉ gây lỗi parse |
| gRPC | HTTP/2 và protobuf; không dễ đọc như REST JSON, cần decoder thích hợp |
| SPA | Phát sinh fetch/XHR động sau render, cache hoặc service worker |

**Độ phủ của proxy là độ phủ của lưu lượng nó nhận**, không phải toàn bộ cấu trúc ứng dụng. ZAP AJAX Spider, API import hoặc browser automation có thể bổ sung khám phá, nhưng mọi công cụ đều cần scope và kiểm quyền riêng.

### 13.3. Dữ liệu đã được sửa có thể không phải dữ liệu server thực nhận

Một số proxy tự cập nhật Content-Length, thay đổi header connection, xử lý encoding/HTTP version hoặc điều chỉnh request khi chuyển tiếp. Đặc biệt khi gỡ lỗi một request phức tạp, nên đối chiếu **log phía server** và request correlation ID. Không suy từ văn bản hiển thị trong editor rằng wire representation hoặc parser behavior chắc chắn giống như tưởng tượng.

## 14. Giới hạn phạm vi và an toàn thao tác

Một proxy chặn bắt có khả năng sửa request là công cụ mạnh: một nút bị ẩn có thể trở thành action được gửi, một token có thể bị lộ trong log, một redirect có thể đưa browser ra ngoài staging. Vì vậy cần hạn chế từ đầu:

1. **Quyền bằng văn bản:** ai cho phép, host/path/method nào, khoảng thời gian, loại thử nghiệm và giới hạn tác động.
2. **Tài khoản test:** dùng A/B và tài nguyên giả; không dùng production cookie hoặc dữ liệu khách hàng thật.
3. **Scope chính xác:** host/scheme/port/path allowlist, exclusion cho logout, thanh toán, gửi thông báo, xóa hàng loạt.
4. **Redirect:** trước khi theo đích mới phải kiểm lại scope; nếu không được cấp quyền thì dừng.
5. **Rate/concurrency:** ưu tiên thao tác thủ công có giới hạn; không bật active scan/fuzzing khi chỉ được phép quan sát.
6. **Rào chắn mạng:** tránh browser, add-on hoặc script đi ngoài domain được duyệt.
7. **Bí mật:** che token, Cookie, Authorization, dữ liệu nhạy cảm trong ảnh chụp và artifact.
8. **Quản lý phiên:** không import CA/thiết lập proxy test vào profile cá nhân hoặc máy production.
9. **Đánh giá side effect:** snapshot trạng thái và khả năng reset trước khi replay POST/PATCH/DELETE.
10. **Dừng ngay khi vượt scope:** lưu bằng chứng tối thiểu, báo người phụ trách và sửa policy trước khi thử lại.

### 14.1. Vì sao Protected Mode chưa đủ cho mọi nguy cơ?

Protected Mode của ZAP giúp giới hạn **những hành động nguy hiểm mà ZAP điều khiển** vào Scope. Nó **không thay thế** thiết lập mạng, không bảo đảm browser sẽ không tải ảnh/CDN bên ngoài, không can thiệp mọi công cụ khác trong pipeline và không tự ngăn tất cả side effect của một request hợp lệ ở endpoint trong Scope.

Phân biệt rõ **địa chỉ được phép** với **hành động được phép**: được truy cập host staging không có nghĩa được thực hiện giao dịch thanh toán hoặc reset mọi tài khoản test.

### 14.2. Chính sách lưu giữ HTTP History

History có thể chứa session cookie, bearer token, CSRF token, email, thông tin hóa đơn hoặc response nhạy cảm. Hãy:

- Ưu tiên môi trường test chỉ có dữ liệu giả.
- Chọn ít request đại diện thay vì xuất toàn bộ History khi không cần.
- Che hoặc loại bỏ token/body nhạy cảm trước khi lưu vào ticket và hệ thống CI.
- Đặt quyền truy cập, mã hóa và thời hạn lưu theo chính sách tổ chức.
- Không commit session ZAP hoặc HAR nguyên bản chứa bí mật vào repository.
- Bỏ trust CA test sau phiên và xóa dữ liệu tạm nếu không cần giữ.

## 15. Đọc alert ZAP và tránh false positive/false negative

**Một alert là lời cảnh báo của một quy tắc**, không tự động là lỗ hổng đã được xác minh. Khi đánh giá:

1. Xem **alert ID/rule**, mức độ rủi ro và độ tin cậy nếu có.
2. Mở request/response gắn với alert, kiểm URL, method, status, header/body và môi trường.
3. Xác định **giả thuyết bảo mật**: server vi phạm luật gì, người gọi có quyền gì?
4. Đặt thử nghiệm tối thiểu thay đổi một biến, sử dụng tài khoản/dữ liệu giả đã cho phép.
5. Đối chiếu server-side state hoặc log để kiểm tác dụng thực.
6. Phân loại confirmed, false positive, needs investigation, out of scope hoặc coverage gap.
7. Nếu cần, liên hệ finding SAST về cùng endpoint/source/sink để tìm nguyên nhân và cách sửa.

### 15.1. Ví dụ sai lầm trong triage

| Nhận định vội | Vì sao chưa đủ | Việc cần làm |
|---|---|---|
| “Status 200 khi đổi ID là BOLA.” | Resource có thể được chia sẻ hoặc role được phép xem | Kiểm owner và chính sách quyền |
| “Status 403 chứng minh toàn bộ hệ thống an toàn.” | Chỉ một route/role/input đã được thử | Bổ sung ma trận phân quyền |
| “Proxy đọc cookie HttpOnly nên cookie dễ bị JS lấy.” | Proxy ở lớp HTTP/TLS, còn HttpOnly áp cho JavaScript | Kiểm bằng browser semantics |
| “Replay qua proxy được nên CORS yếu.” | Proxy không bị browser CORS enforcement | Kiểm từ browser với origin thực |
| “Sửa response thành admin=true là privilege escalation.” | Sửa local view không sửa quyền server | Kiểm action qua server với role thật |
| “Request trả 400 nghĩa là không có side effect.” | Server có thể đã thao tác trước khi trả lỗi | Kiểm DB/event/log |
| “Không thấy API trong ZAP nên API không tồn tại.” | Chưa khám phá đủ, cache hoặc auth | Đối chiếu route, OpenAPI, logs |
| “ZAP không báo nghĩa SAST false positive.” | DAST có thể thiếu nhánh, role, trạng thái | Tái hiện có mục tiêu theo trace mã |

### 15.2. False negative khi chưa có coverage

Nếu proxy chỉ nhìn thấy **/login** và **/health**, quét không có alert **không** chứng minh tính an toàn của API phải đăng nhập. Có thể scanner chưa đăng nhập, token hết hạn, SPA router không được render hoặc API không được import. Khi thiếu đường đi thực tế, báo **INCOMPLETE/COVERAGE GAP** thay vì “PASS toàn bộ”.

## 16. Từ proxy thủ công tới DAST trong CI/CD

Trong môi trường CI headless, người kiểm thử không ngồi nhìn breakpoint. Proxy vẫn có thể đóng vai trò thu thập traffic hoặc làm điểm kiểm thử, nhưng các bước xác minh phải trở thành **test lặp lại được**, không phụ thuộc thao tác tay không có trạng thái.

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Build, unit/integration tests"]
    B --> C["SAST: Semgrep + CodeQL"]
    C --> D["Deploy staging cô lập"]
    D --> E["Nạp scope, tài khoản test, egress policy"]
    E --> F["ZAP / API import / browser automation"]
    F --> G["Passive scan + active theo quyền"]
    G --> H["Test phân quyền và validation có assertions"]
    H --> I{"Kết quả và coverage đạt?"}
    I -- "Chưa" --> J["Sửa code, cấu hình hoặc test"]
    J --> A
    I -- "Đạt" --> K["Triage alert + lưu evidence sạch"]
    K --> L["Quality gate phát hành"]
~~~

### 16.1. Phân chia vai trò SAST và DAST

| Bước | SAST (Semgrep/CodeQL) | DAST/ZAP/proxy |
|---|---|---|
| Trước triển khai | Phát hiện pattern và source→sink trong code | Chưa quan sát runtime của bản mới |
| Khi có staging | Đối chiếu location finding với endpoint | Ghi request/response có thực |
| Xác minh guard | Đọc branch, sanitizer, authorization implementation | Kiểm server từ chối/cho phép theo tài khoản test |
| Đo độ phủ | Thống kê file, language, query/rule | Thống kê route, method, role, state đã thử |
| False positive | Kiểm source/sink/call site/path | So với response và side effect thật |
| Regression | Rule tests + unit tests | Integration/DAST tests có assertion |
| Gate | Chính sách severity và findings đã xác minh | Scope, coverage, runtime behavior, lỗi scan |

### 16.2. Tại sao không dùng breakpoint thủ công trong CI?

Breakpoint được thiết kế để **tạm dừng và chờ người thao tác**; nếu áp trong pipeline không có người, job có thể treo hoặc hết hạn. Với CI, ưu tiên:

- Script/tệp test HTTP có **assertion rõ** và request giới hạn, thay cho chỉnh tay ngẫu hứng.
- **ZAP Automation Framework**, passive scan hoặc baseline scan theo policy được phê duyệt.
- Import OpenAPI/GraphQL hoặc sử dụng browser automation cho SPA nếu phù hợp.
- Context, scope, authentication/session và exclusions được version-control **không chứa secret**.
- Log request tối thiểu, báo cáo được che secret và lưu trạng thái scan/error rõ ràng.

**Ví dụ lệnh ZAP baseline minh họa**, chỉ dùng với staging thật sự có quyền kiểm thử:

~~~bash
docker run --rm \
  --network test-network \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://shop.staging.example.test \
  -m 1
~~~

**Cảnh báo vận hành:** đây là ví dụ ý tưởng cho môi trường Docker đã thiết lập mạng **test-network** và host giả lập tương ứng. Image tag **stable** có thể thay đổi; production CI nên pin version/digest, kiểm option và output của phiên bản ZAP hiện hành. Baseline scan vẫn tạo HTTP traffic (ví dụ spider để khám phá và passive scan), vì vậy chỉ chạy khi đã phê duyệt đích, bảo đảm scope và giới hạn egress. Đối với hệ thống có API nhạy cảm, cần điều chỉnh phương án discovery theo quyền; không coi baseline tự động quét đủ mọi route.

### 16.3. Ma trận coverage cho báo cáo CI

| Route/method | Vai trò test | Quan sát qua proxy? | Có assertion? | Trạng thái |
|---|---|---|---|---|
| GET /api/me | A/B | Có | Xác định account hiện tại | Đã kiểm |
| GET /api/orders/2001 | A | Có | A đọc đúng đơn A | Đã kiểm |
| GET /api/orders/2002 | A | Có | A không đọc đơn B | Đã kiểm |
| PATCH /api/cart/items/sku-test | A | Có | Invalid quantity bị từ chối và không lưu | Đã kiểm |
| POST /api/payments/charge | Không | Loại trừ theo quyền | Chưa chạy | Out of scope |
| POST /api/admin/reset-all | Không | Loại trừ theo quyền | Chưa chạy | Out of scope |
| GET /api/reports | Editor test | Chưa | Chưa | Coverage gap |

Số lượng request lớn **không đồng nghĩa độ phủ cao**: 1.000 request GET của cùng một role có thể bỏ sót lỗi của admin/editor hoặc các trạng thái nghiệp vụ khác. Báo cáo nên gắn kết quả với **route × method × role × state × assertion**.

### 16.4. Quality gate cần phân biệt kết quả

- **PASS:** test chạy thành công trong phạm vi đã duyệt, assertions chính đạt và độ phủ mục tiêu phù hợp.
- **FAIL:** có một hành vi trái luật hoặc finding vượt ngưỡng đã xác minh.
- **INCOMPLETE:** scanner lỗi, thiếu auth, thiếu route, không có server-side evidence hoặc thiếu test tiền đề.
- **OUT OF SCOPE:** endpoint/hoạt động không được cấp phép; không tự gộp vào PASS.
- **ACCEPTED RISK:** finding thật có phê duyệt ngoại lệ theo quy trình, ghi rõ owner và thời hạn.

Không nên đặt một policy “không có alert ZAP = release an toàn” mà bỏ qua xác thực, scope và coverage.

## 17. Xử lý các sự cố hay gặp khi chặn bắt

| Triệu chứng | Khả năng nguyên nhân | Hướng kiểm tra an toàn |
|---|---|---|
| Browser mở trang nhưng ZAP History trống | Browser chưa dùng proxy hoặc bypass | Kiểm cấu hình proxy/profile và listener |
| HTTPS lỗi chứng chỉ | CA test chưa tin cậy, sai profile hoặc pinning | Xác minh cấu hình CA, không bypass TLS trên production |
| Chỉ thấy CONNECT, không có HTTP nội dung | Không thực hiện TLS interception | Kiểm cấu hình HTTPS/certificate |
| Browser không tải trang khi bật breakpoint | Request đang bị giữ | Xem tab break; Continue hoặc Drop có chủ đích |
| Sau replay chỉ nhận 401 | Session hoặc token hết hạn | Đăng nhập lại tài khoản test, lấy baseline mới |
| Replay PATCH trả 409/412 | ETag, version, optimistic locking | Kiểm If-Match và trạng thái tài nguyên test |
| POST bị gửi hai lần | Bấm lại nút khi browser đang chờ, hoặc replay | Đối chiếu Request-ID, reset test data |
| Không thấy request SPA | Cache, service worker, route chưa kích hoạt | Kiểm browser Network, cache và hành động thực |
| Có traffic ngoài Scope trong History | Browser tải tài nguyên/redirect ngoài đích | Kiểm egress, đừng tự active scan URL đó |
| CORS từ proxy “thành công” nhưng browser thất bại | CORS enforcement thuộc browser | Test bằng origin thực và DevTools |
| Một response bị sửa nhưng backend không đổi | Response tampering chỉ tác động client | Kiểm request action tiếp theo và server state |
| Body editor hiển thị khó đọc | Nén, multipart, binary, protobuf hoặc HTTP/2 | Dùng decoder/phương thức quan sát phù hợp |
| Server log không trùng request trong editor | Proxy có chuẩn hóa headers/framing | Dùng correlation ID và log thực tế |
| Test SSRF không thấy outbound | Backend gọi mạng riêng, không qua browser proxy | Kết hợp HTTP stub/egress/server tracing |

**Khi một thông điệp không xuất hiện trong ZAP, đừng vội bật chế độ quét mạnh hơn.** Trước tiên xác minh browser đã đi qua proxy và hoạt động kiểm thử có được phê duyệt hay không.

## 18. Bài tập thực hành và lời giải

### Bài A — Nhận diện vị trí chặn

**Tình huống:** bạn bật breakpoint request trước khi gửi **GET /api/orders/2001**, đổi path thành **/api/orders/2002** rồi Continue.

**Câu hỏi:** server thấy request nào?

**Đáp án:** Nếu proxy đã áp sửa đúng và gửi tiếp, server sẽ nhận request tới **/api/orders/2002**. Cần kiểm server log khi muốn xác định request thật; bản ghi này kiểm authorization bằng tài khoản test được cấp quyền thử, không phải một lời mời đoán ID của người khác.

### Bài B — Sửa response và thấy nút quản trị

**Tình huống:** response gốc có **canEdit=false**. Bạn sửa trong proxy thành **canEdit=true**, frontend hiện nút sửa.

**Câu hỏi:** đã chứng minh privilege escalation chưa?

**Đáp án:** **Chưa.** Bạn mới chứng minh client hiển thị nút dựa trên response. Cần một action tới server trên dữ liệu giả; chỉ khi server thực hiện trái quy tắc quyền mới có cơ sở kết luận lỗi authorization.

### Bài C — HTTP 400 sau khi sửa quantity

**Tình huống:** bạn sửa quantity thành 0; server trả 400.

**Câu hỏi:** server-side validation đã an toàn chưa?

**Đáp án:** Chưa kết luận đầy đủ. Cần chắc request hợp lệ về cú pháp, session còn đúng, 400 do validation nghiệp vụ và **không có side effect**. Kiểm giới hạn dưới/trên và các entry point khác.

### Bài D — Cookie HttpOnly có trong History

**Tình huống:** ZAP hiển thị Cookie chứa SESSION dù cookie được đánh dấu HttpOnly.

**Câu hỏi:** có phải HttpOnly bị vô hiệu hóa?

**Đáp án:** **Không.** HttpOnly hạn chế JavaScript trong browser đọc cookie; proxy đang quan sát giao dịch HTTP đã được giải mã trong phiên kiểm thử. Phải quản lý cookie trong History như bí mật.

### Bài E — Replay một request qua proxy

**Tình huống:** một request với Authorization thử nghiệm cũ trả 401 khi resend.

**Câu hỏi:** đã chứng minh authorization đúng trên ID chưa?

**Đáp án:** **Chưa.** 401 có thể vì token hết hạn; cần baseline mới xác định đúng tài khoản và status trước khi so authorization trên đối tượng.

### Bài F — Quan sát lỗ hổng SSRF

**Tình huống:** proxy ghi nhận request gửi URL vào API preview. Bạn không thấy request outbound từ backend.

**Câu hỏi:** có thể coi SSRF không tồn tại không?

**Đáp án:** **Không.** Browser proxy không nhất thiết thấy network từ backend. Cần HTTP stub, log server/egress và kiểm code để xác minh đích được kết nối.

### Bài G — Proxy resend và CORS

**Tình huống:** một request qua ZAP nhận 200 dù browser từ origin khác không đọc được response.

**Câu hỏi:** có thể kết luận CORS sai?

**Đáp án:** **Không.** CORS hạn chế cách JavaScript trong browser đọc response; proxy gửi trực tiếp không chịu enforcement ấy. Kiểm trong browser đúng origin và chính sách CORS headers.

### Bài H — Không có alert nhưng chỉ thấy trang login

**Tình huống:** ZAP đã chạy, report 0 alert, History chỉ chứa login và các asset tĩnh.

**Câu hỏi:** nên đánh dấu DAST PASS hay INCOMPLETE?

**Đáp án:** **INCOMPLETE/COVERAGE GAP**, vì API có auth chưa được kiểm. Cần cấu hình tài khoản, context, luồng đăng nhập và tiêu chí độ phủ trước khi dùng báo cáo làm quality gate.

### Bài I — Redirect ra ngoài staging

**Tình huống:** một response trả **Location: https://login.identity-vendor.test/** nhưng IdP chưa được cấp phép quét.

**Câu hỏi:** nên làm gì?

**Đáp án:** Ghi nhận Location nhưng **không chủ động quét hoặc gửi payload** đến host ấy. Sử dụng IdP mock/test được phê duyệt, hoặc xin quyền riêng nếu cần kiểm luồng xác thực; áp lại kiểm tra scope ở từng redirect.

## 19. Bảng kiểm cuối cùng trước khi ghi một finding

- [ ] Host, scheme, port, path, tài khoản và dữ liệu nằm trong phạm vi đã được phê duyệt.
- [ ] Đã có baseline request/response gốc trước khi sửa.
- [ ] Đã phân biệt request tampering với response tampering và replay.
- [ ] Đã ghi chính xác method, URL, headers quan trọng, body và trạng thái xác thực.
- [ ] Token, cookie, dữ liệu cá nhân đã được che trong bằng chứng.
- [ ] Nếu dùng breakpoint, đã kiểm thông điệp thực sự được gửi hay bị Drop.
- [ ] Nếu sửa body, cú pháp và Content-Type vẫn hợp lệ.
- [ ] Nếu replay request thay đổi trạng thái, đã có dữ liệu giả và khả năng reset.
- [ ] Nếu kiểm BOLA, đã xác nhận owner/role và quyền A/B với dữ liệu test.
- [ ] Nếu kiểm validation, đã xác minh side effect và lưu trữ server-side.
- [ ] Nếu sửa response, không dùng nội dung do proxy sửa làm bằng chứng server thay đổi.
- [ ] Nếu kiểm CORS/CSRF, đã tính đến chính sách của browser và phiên đăng nhập.
- [ ] Nếu kiểm SSRF, có log outbound hoặc stub phía server khi cần.
- [ ] Nếu traffic không có trong History, đã kiểm proxy route/cache/service worker/HTTP version.
- [ ] Nếu có redirect, đã áp lại scope ở đích mới và không đi ngoài quyền.
- [ ] Đã phân biệt confirmed, false positive, needs investigation và coverage gap.
- [ ] Đã ghi công cụ/version, cấu hình scope, commit/build, thời điểm và điều kiện tái hiện.
- [ ] Có test hồi quy phù hợp để đưa vào CI/CD và không phụ thuộc breakpoint thủ công.

## Tài liệu tham khảo

- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — tài liệu tổng quan ZAP, Desktop và các add-on.
- [OWASP ZAP Desktop — Features](https://www.zaproxy.org/docs/desktop/start/features/) — Proxy, History, Sites, Breakpoints, Context, Scope và Modes.
- [OWASP ZAP Desktop — Modes](https://www.zaproxy.org/docs/desktop/start/features/modes/) — Safe, Protected, Standard, ATTACK Mode.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — tạo job khám phá/quét có cấu hình cho CI/CD.
- [OWASP ZAP — Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — giải thích hoạt động của baseline scan trong container.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — phương pháp kiểm thử ứng dụng web.
- [MDN — HTTP Overview](https://developer.mozilla.org/en-US/docs/Web/HTTP/Overview) — request, response, status, headers và tầng HTTP.
- [MDN — HTTP CONNECT Method](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods/CONNECT) — cơ chế tạo đường hầm qua HTTP proxy.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — kiểm quyền server-side trên tài nguyên.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) — bảo vệ request thay đổi trạng thái và giới hạn của cookie/browser.
- [OWASP — API Security Top 10](https://owasp.org/API-Security/) — các rủi ro API như BOLA và broken authentication.

**Ghi nhớ:** proxy chặn bắt là **điểm quan sát và can thiệp có kiểm soát vào HTTP**, giúp người kiểm thử thấy dữ liệu thật mà frontend gửi, kiểm các giả định về quyền và validation, rồi đối chiếu với phản hồi của server. **Sửa request** kiểm hành vi server; **sửa response** kiểm cách client phản ứng; **replay** kiểm tính lặp lại nhưng cần chú ý phiên và side effect. Kết hợp ZAP với source trace từ Semgrep/CodeQL, kiểm thử trên staging cô lập và bằng chứng side effect để kết luận chính xác, tránh false positive và duy trì regression tests trong CI/CD.
