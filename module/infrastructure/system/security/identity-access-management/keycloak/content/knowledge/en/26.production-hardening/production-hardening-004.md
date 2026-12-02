# Tách đường truy cập quản trị khỏi đường đăng nhập công khai

Một hệ thống Keycloak cần tiếp nhận đăng nhập từ người dùng và yêu cầu giao thức từ các ứng dụng. Điều đó không có nghĩa giao diện quản trị và API quản trị cũng cần được truy cập từ mọi nơi trên Internet.

Tách đường truy cập quản trị là thiết kế hai luồng có mục đích và điều kiện truy cập khác nhau: luồng phục vụ danh tính công khai và luồng điều khiển cấu hình, tài khoản, quyền, client hoặc khóa. Việc tách phải được thực thi bằng routing, chính sách mạng, xác thực và phân quyền; đổi tên miền quản trị đơn thuần chưa tạo thành một ranh giới bảo vệ.

Bài học thuộc chương **Bảo vệ sản xuất**, áp dụng cho Keycloak làm nền tảng danh tính tập trung cho ứng dụng web, API, dịch vụ nền và các hệ thống OIDC/SAML, không phụ thuộc ngôn ngữ hoặc framework của ứng dụng.

## 1. Phân biệt ba nhóm đường truy cập

### 1.1. Đường phục vụ người dùng và giao thức danh tính

Nhóm này có thể cần công khai, tùy kiến trúc và đối tượng sử dụng:

- Endpoint đăng nhập và các bước authentication flow.
- Discovery, authorization, token và JWKS theo nhu cầu giao thức.
- Endpoint logout, identity brokering và những callback liên quan.
- Trang thao tác tài khoản hoặc liên kết xác minh/reset theo tính năng được bật.
- Endpoint SAML của realm nếu có tích hợp SAML.
- Tài nguyên giao diện cần thiết cho các trang được phục vụ.

“Công khai” nghĩa là có thể đi tới đường phục vụ, không có nghĩa mọi thao tác đều không cần xác thực. Ví dụ, token endpoint vẫn kiểm tra client và các điều kiện của grant tương ứng.

### 1.2. Đường quản trị Keycloak

Nhóm này có thể tạo ra thay đổi ảnh hưởng đến miền tin cậy:

- Admin Console.
- Admin REST API.
- Công cụ tự động hóa hoặc CLI gọi Admin REST API.

Admin Console thường dùng API quản trị để thực hiện thao tác. Chỉ chặn trang HTML của console mà để API đi tới được từ Internet không hoàn thành mục tiêu tách đường quản trị.

Các URL thực tế phụ thuộc base path và phiên bản. Một cấu trúc thường gặp có console dưới `/admin/.../console/` và API dưới `/admin/realms/...`. Chính sách phải bao phủ cả nhóm đường quản trị thực tế, không chỉ một URL mà người vận hành quen mở.

### 1.3. Đường phục vụ vận hành hạ tầng

Health check, readiness và metrics phục vụ load balancer, hệ thống giám sát hoặc nền tảng điều phối. Trong các phiên bản/cấu hình có management interface riêng, chúng có thể được phục vụ trên listener quản lý riêng.

Listener quản lý hạ tầng không đồng nghĩa với Admin Console hoặc Admin REST API. Đưa health/metrics vào cổng riêng không tự đưa API quản trị ra khỏi listener ứng dụng.

| Nhóm | Người/thiết bị sử dụng | Kiểm soát chính |
|---|---|---|
| Đăng nhập và giao thức | Người dùng, ứng dụng, API, đối tác | TLS, policy giao thức, kiểm soát client, giới hạn lạm dụng |
| Quản trị danh tính | Quản trị viên, automation được phép | Đường riêng, xác thực mạnh, quyền tối thiểu, audit |
| Vận hành hạ tầng | Proxy, orchestrator, monitoring | Mạng riêng, danh tính máy, giới hạn endpoint |

## 2. Vì sao cần tách đường quản trị?

Admin API có thể cho phép thay client, redirect URI, identity provider, role, group hoặc trạng thái người dùng theo quyền được cấp. Một tài khoản quản trị bị chiếm dụng hoặc một cấu hình quản trị sai vì vậy có phạm vi ảnh hưởng lớn.

Tách đường truy cập giúp:

- Giảm số nguồn có thể thử đăng nhập hoặc khai thác bề mặt quản trị.
- Áp dụng xác thực thiết bị, VPN, access proxy hoặc mTLS theo nhu cầu.
- Giới hạn credential tự động hóa chỉ được dùng từ runner hoặc mạng đã chọn.
- Phân biệt cảnh báo quản trị với lưu lượng đăng nhập thông thường.
- Kiểm soát và điều tra thao tác đặc quyền theo một đường vận hành rõ ràng.

Đây là một lớp bổ sung. Một người đã vào được mạng quản trị vẫn phải xác thực và có đúng quyền. Một người không có quyền không được quản trị chỉ vì request xuất phát từ IP nội bộ.

## 3. Kiến trúc hai đường truy cập

Một mô hình cơ bản dùng cùng cụm Keycloak nhưng hai lớp truy cập:

```mermaid
flowchart LR
    U[Người dùng và ứng dụng] -->|HTTPS sso.example.com| PUB[Public edge]
    A[Quản trị viên có thiết bị được phép] --> ACCESS[VPN / Access proxy]
    ACCESS -->|HTTPS admin-sso.example.com| ADM[Private admin edge]
    AUTO[Automation quản trị được phép] --> ADM
    PUB -->|Chỉ route phục vụ công khai| KC[Keycloak cluster]
    ADM -->|Route quản trị đã kiểm soát| KC
    MON[Giám sát / Orchestrator] --> MGMT[Management interface được bảo vệ]
    MGMT --> KC
    KC --> DB[(Database)]
```

Các thuộc tính cần giữ:

- Public edge không chuyển tiếp nhóm đường quản trị.
- Private admin edge chỉ nhận các nguồn hoặc danh tính đã chọn.
- Backend Keycloak không được truy cập trực tiếp từ nguồn ngoài thiết kế.
- Management interface không được xuất bản qua public edge.
- Những đường đăng nhập, tài nguyên và callback mà console thật sự cần vẫn hoạt động qua kiến trúc đã định.

Hai hostname có thể trỏ tới cùng cụm nhưng có chính sách edge khác nhau. Sự khác biệt phải nằm trong cấu hình thực thi, không chỉ trong bản ghi DNS.

### Cùng listener có ý nghĩa gì?

Nếu console và API quản trị được phục vụ trên cùng application listener với endpoint đăng nhập, firewall chỉ nhìn IP/port không thể phân biệt hai nhóm URL. Khi đó cần chính sách ở tầng HTTP như reverse proxy, gateway hoặc thành phần kiểm soát tương ứng.

Không viết quy tắc “chỉ cho public proxy vào cổng Keycloak” rồi kết luận public proxy không thể chuyển `/admin/...`. Phải kiểm soát route mà proxy đó được phép đưa tới backend.

Nếu cần mức phân tách mạnh hơn, kiến trúc có thể bổ sung kiểm soát tại nhiều tầng. Cần xác minh khả năng thực tế của Keycloak và nền tảng thay vì giả định chỉ một tùy chọn hostname sẽ tạo hai hệ thống quyền độc lập.

## 4. Hostname quản trị là định tuyến, không phải ACL

Với phiên bản Keycloak hỗ trợ cấu hình hostname quản trị tương ứng, có thể khai báo theo mô hình:

```text
KC_HOSTNAME=https://sso.example.com
KC_HOSTNAME_ADMIN=https://admin-sso.example.com
KC_HOSTNAME_STRICT=true
```

Đây là ví dụ về địa chỉ được dùng trong cấu hình URL, chưa phải cấu hình production đầy đủ. Cần kiểm tra tùy chọn và hành vi trên phiên bản đang chạy.

Phải hiểu rõ các giới hạn:

- `KC_HOSTNAME_ADMIN` không tự tạo VPN hoặc allowlist IP.
- Hostname quản trị riêng không tự ngăn truy cập đường quản trị qua listener/hostname khác.
- Không công bố DNS ra Internet không chứng minh địa chỉ hoặc IP không thể truy cập.
- Chứng thư cho một hostname chỉ xác thực tên của server; nó không tự xác định người gọi có quyền quản trị.

Cấu hình hostname cần phối hợp với virtual host, route, chính sách mạng và phân quyền. Cả hostname công khai lẫn quản trị cũng cần xử lý `Host` và forwarded header đúng ranh giới tin cậy.

## 5. Thiết kế chính sách route theo nhu cầu thực tế

Một chính sách nên bắt đầu từ danh mục endpoint mà từng nhóm sử dụng, không từ việc “mở toàn bộ rồi giấu nút admin”.

Ví dụ ở mức thiết kế:

| Nguồn/đường vào | Nhóm đường | Chính sách dự kiến |
|---|---|---|
| Internet qua `sso.example.com` | Endpoint realm phục vụ người dùng/ứng dụng đã được phê duyệt | Cho phép theo cấu hình giao thức |
| Internet qua `sso.example.com` | Tài nguyên cần cho các trang công khai | Cho phép phạm vi đã kiểm chứng |
| Internet qua `sso.example.com` | Admin Console và Admin REST API | Từ chối, không chuyển tiếp backend |
| Internet qua `sso.example.com` | Health/metrics và endpoint vận hành nội bộ | Từ chối |
| Access proxy/VPN qua `admin-sso.example.com` | Console/API quản trị | Cho phép sau các kiểm soát đường quản trị |
| Monitoring được phép | Endpoint health/metrics cần thiết | Cho phép tại interface và phạm vi được chọn |
| Nguồn bất kỳ ngoài thiết kế | IP/cổng backend Keycloak | Từ chối |

Không dùng bảng này như danh sách path copy nguyên vào mọi môi trường. Keycloak có thể có prefix, realm, theme hoặc tính năng làm thay đổi nhu cầu routing. Chính sách phải được kiểm chứng với các flow đang bật.

### Tài nguyên giao diện không phải dữ liệu quản trị

Console có thể dùng tài nguyên giao diện chung hoặc đường tài nguyên được Keycloak sinh ra. Tệp JavaScript/CSS tải được không tự cho phép quản trị; API vẫn phải kiểm tra quyền.

Ngược lại, chặn tệp giao diện làm console không hiển thị cũng không bảo vệ API. Đừng dùng việc ẩn giao diện làm tiêu chí thành công.

### Cẩn thận với path prefix và chuẩn hóa URL

Nếu Keycloak được công bố dưới `/auth`, đường quản trị công khai có thể mang prefix đó. Proxy có thể bỏ prefix trước khi đưa tới backend. Quy tắc chặn cần đặt ở đúng tầng và đúng dạng path.

Kiểm thử khác biệt về dấu gạch chéo, URL encoding và việc viết lại path theo khả năng của các thành phần. Hai tầng xử lý URL khác nhau có thể làm một quy tắc chỉ khớp chuỗi bề mặt bị bỏ qua.

Ưu tiên routing nhất quán và chính sách rõ ràng thay vì chắp vá một danh sách biến thể ký tự chưa đầy đủ. Quyền quản trị phía Keycloak vẫn là lớp bắt buộc nếu một request lọt qua edge.

## 6. Không nhầm tài khoản người dùng với quản trị realm

Account Console cho người dùng tự quản lý thông tin theo quyền của chính họ là chức năng khác với Admin Console. Chặn mọi đường có thao tác tài khoản có thể làm hỏng đổi mật khẩu, đăng ký MFA hoặc quản lý phiên của người dùng.

Tương tự, không mặc định mọi quản trị viên đều đăng nhập vào realm `master`. Keycloak có thể có mô hình quản trị ở các realm khác nhau. Cần xác định rõ:

- Realm nào phát hành phiên/token cho quản trị viên.
- Realm nào được quản trị.
- Console và automation dùng client nào.
- Endpoint đăng nhập và tài nguyên nào cần đi tới từ thiết bị quản trị.
- Những realm nào được phép hiện diện trên public edge.

Một chính sách chỉ chặn `/realms/master/...` không thay thế cho việc chặn `/admin/...`. Nó cũng có thể làm hỏng đường đăng nhập quản trị mà vẫn không ngăn API quản trị bị tiếp cận qua đường khác.

## 7. Đường đăng nhập của quản trị viên phải hoạt động đúng

Admin Console vẫn cần các tương tác xác thực. Tùy cấu hình, trình duyệt quản trị có thể đi tới hostname công khai hoặc endpoint realm được chỉ định để hoàn thành flow, rồi quay lại hostname console.

Khi thiết kế đường riêng, phải kiểm chứng toàn bộ chuỗi:

1. Quản trị viên đi qua VPN hoặc access proxy.
2. Trình duyệt mở hostname quản trị đúng chứng thư.
3. Console chuyển hướng tới endpoint đăng nhập dự kiến.
4. Quản trị viên hoàn thành MFA hoặc phương thức xác thực được yêu cầu.
5. Trình duyệt quay lại console và gọi API quản trị qua đường đã kiểm soát.
6. Logout và việc hết phiên diễn ra theo chính sách.

Nếu đường này lỗi, không mở toàn bộ `/admin/` ở public edge để “chữa nhanh”. Hãy xác định endpoint, origin, hostname, cookie hoặc redirect URI nào đang không phù hợp.

### Xác thực mạnh và phiên đặc quyền

Áp dụng MFA phù hợp cho quản trị viên; cân nhắc phương thức chống phishing khi đáp ứng được yêu cầu triển khai. Chính sách phiên quản trị cần phản ánh mức đặc quyền và điều kiện làm việc.

Không dùng tài khoản đặc quyền cho tác vụ hàng ngày nếu không cần thiết. Phân quyền theo phạm vi realm/tác vụ, kiểm tra các role tổng hợp và cách ủy quyền thực tế, tránh cấp toàn quyền chỉ vì một automation cần sửa một nhóm tài nguyên nhỏ.

Một access proxy xác thực người dùng không thay thế quyền của Keycloak. Hai lớp phải cùng xác nhận yêu cầu phù hợp.

## 8. Automation quản trị cần đường riêng và danh tính riêng

Các job tạo client, đồng bộ group hoặc cập nhật cấu hình thường gọi Admin REST API mà không qua giao diện trình duyệt. Nếu chỉ kiểm thử console, có thể bỏ sót nhóm này.

Thiết kế automation nên xác định:

- Runner hoặc môi trường nào được phép đi tới admin edge.
- Client/service account hoặc cơ chế xác thực nào được dùng.
- Quyền tối thiểu cho thao tác cần thực hiện.
- Nơi lưu credential và quy trình rotation.
- Cách audit thay đổi và liên kết với lần chạy cụ thể.
- Cách ngăn credential quản trị bị dùng từ nguồn ngoài thiết kế.

Không chia sẻ một tài khoản quản trị cá nhân cho nhiều pipeline. Một credential bị lộ cần có phạm vi điều tra và thu hồi rõ ràng.

Nếu dùng mTLS giữa automation và admin edge, vẫn phải kiểm tra quyền API tại Keycloak. Chứng thư máy xác nhận một quan hệ tại tầng kết nối; nó không tự thay thế tất cả quyền quản trị nghiệp vụ.

### Token đã được cấp từ trước

Chặn đường đăng nhập quản trị công khai không tự vô hiệu token quản trị đã bị lấy. Nếu nghi ngờ credential hoặc token quản trị bị lộ, cần xử lý phiên/token và hoạt động đã phát sinh, đồng thời chặn đường API phù hợp.

Tương tự, một kẻ tấn công đã có vị trí trong mạng quản trị có thể vượt qua lớp giới hạn nguồn. Vì vậy cần audit và quyền tối thiểu ngay bên trong đường riêng.

## 9. Bảo vệ backend và những đường truy cập bỏ qua edge

Sau khi có hai edge, kiểm tra xem còn đường nào đi thẳng tới backend:

- Service hoặc load balancer khác được tạo từ cấu hình cũ.
- NodePort, port publish hoặc firewall rule tạm.
- DNS phụ, ingress mặc định hoặc hostname wildcard.
- Địa chỉ IPv6 không có chính sách tương đương IPv4.
- Cổng kiểm thử, tunnel hoặc môi trường dự phòng đang mở.
- Đường đi từ một tenant/workload khác trong mạng dùng chung.

Nếu các đường này tồn tại, người gọi có thể bỏ qua chính sách path của public edge.

Không chỉ dựa vào việc IP backend “khó đoán”. Kiểm soát mạng cần chặn nguồn không được phép và cấu hình triển khai phải ngăn tái xuất bản cổng backend ngoài ý muốn.

Cũng cần giới hạn quyền thay route, ingress và firewall. Người có thể sửa public edge để chuyển `/admin/` vào backend có thể làm suy yếu ranh giới đã thiết kế, dù họ không trực tiếp là quản trị viên Keycloak.

## 10. Kiểm chứng tách đường truy cập

Một bài kiểm thử có giá trị phải kiểm tra cả khả năng chặn và khả năng vận hành hợp lệ.

| Phép thử | Kết quả mong đợi |
|---|---|
| Người dùng đăng nhập qua public hostname | Hoàn thành flow được phép |
| Ứng dụng lấy token/tải JWKS theo cấu hình | Hoạt động bình thường |
| Mở URL console qua public hostname từ Internet | Bị public edge từ chối hoặc không route tới chức năng quản trị |
| Gọi Admin REST API qua public hostname | Bị chặn tại lớp truy cập công khai |
| Mở private admin hostname ngoài điều kiện truy cập | Bị chặn theo chính sách đường riêng |
| Quản trị viên hợp lệ mở console qua đường riêng | Đăng nhập và thực hiện đúng quyền được cấp |
| Người dùng thường qua đường riêng | Không có quyền quản trị chỉ vì đi vào được mạng |
| Automation được phép gọi đúng API | Thành công trong phạm vi quyền cần thiết |
| Automation thử thao tác ngoài phạm vi | Bị Keycloak từ chối |
| Truy cập IP/cổng backend từ nguồn không được phép | Bị mạng ngăn chặn |
| Truy cập health/metrics qua Internet | Không bị xuất bản ngoài thiết kế |
| Chuyển sang vùng dự phòng | Chính sách tách đường vẫn được giữ |

### Phân biệt chặn ở edge với từ chối vì thiếu token

Một request Admin API không mang credential có thể bị Keycloak trả `401` hoặc `403`. Kết quả này chứng minh có một kiểm tra xác thực/quyền đang xảy ra, nhưng chưa chứng minh API đã được loại khỏi đường công khai.

Nếu mục tiêu là public edge không phục vụ API quản trị, cần bằng chứng route bị chặn tại edge và request không tới backend theo cách đã thiết kế. Kết hợp response, log edge và log backend để xác định tầng thực sự ra quyết định.

Không chỉ dựa vào mã HTTP. Một error page tùy biến hoặc một route chuyển hướng cũng có thể che giấu đường đi thực tế.

### Không cần credential quản trị thật cho mọi phép thử

Phần lớn phép thử reachability và routing có thể dùng request không chứa bí mật và đối chiếu log. Những phép thử cần xác nhận quyền nên dùng tài khoản/client kiểm thử được cấp phạm vi rõ ràng, tránh đưa bearer token đặc quyền vào công cụ ngoài kiểm soát.

## 11. Quan sát và audit theo hai luồng

Phân biệt lưu lượng công khai và quản trị giúp phát hiện hành vi bất thường:

- Yêu cầu tới đường `/admin/` hoặc biến thể tương ứng tại public edge.
- Nguồn mới cố truy cập private admin hostname.
- Thất bại xác thực quản trị hoặc MFA lặp lại.
- Tạo/xóa client, đổi redirect URI, thay identity provider hoặc thay key provider.
- Cấp role đặc quyền, thêm thành viên group quản trị hoặc mở rộng quyền service account.
- Thay route, proxy policy, allowlist hoặc cấu hình hostname.

Audit nên liên kết được chủ thể, nguồn, thời gian, tài nguyên và loại thay đổi theo khả năng của hệ thống. Không ghi client secret, password, Authorization header hoặc toàn bộ token để làm bằng chứng.

Cảnh báo ở edge và sự kiện quản trị Keycloak bổ sung cho nhau. Một request bị edge chặn có thể không xuất hiện trong log Keycloak; một thao tác hợp lệ qua private edge vẫn cần được kiểm tra nếu nội dung thay đổi có rủi ro.

## 12. Triển khai thay đổi từ hệ thống đang mở công khai

Nếu hệ thống hiện tại công bố cả login lẫn quản trị trên một hostname, có thể chuyển theo trình tự:

1. Kiểm kê quản trị viên, automation và các flow phụ thuộc.
2. Chuẩn bị hostname/đường riêng, TLS, DNS và chính sách truy cập.
3. Cấu hình URL quản trị theo khả năng Keycloak đang dùng.
4. Kiểm thử đầy đủ console, Admin API, đăng nhập, tài nguyên và logout qua đường mới.
5. Chuyển automation và quy trình vận hành sang đường riêng.
6. Áp dụng chặn nhóm đường quản trị tại public edge.
7. Kiểm tra các đường bypass và theo dõi tác động.
8. Gỡ cấu hình tạm và cập nhật quy trình hỗ trợ/khôi phục.

Không giữ public admin route vô thời hạn vì một pipeline chưa chuyển đổi. Cần có chủ sở hữu, mốc hoàn tất và phương án xử lý pipeline đó.

### Kế hoạch khôi phục truy cập quản trị

Cần có cách xử lý khi VPN hoặc access proxy bị lỗi. Đường khôi phục phải được bảo vệ, giới hạn người sử dụng, có audit và được diễn tập.

Không để một ingress Internet luôn mở như “cửa dự phòng” không được theo dõi. Nếu quy trình khẩn cấp có thay đổi chính sách mạng, phải có bước thu hồi thay đổi và xác nhận lại ranh giới sau khi kết thúc.

Khả năng khôi phục truy cập không đồng nghĩa bỏ qua xác thực mạnh hoặc cấp một credential toàn quyền chung cho mọi người trực ca.

## 13. Ví dụ: nền tảng học tập có người dùng Internet

Một nền tảng dùng realm `learning` cho sinh viên và giảng viên. Ban đầu `https://sso.example.com` đưa toàn bộ request tới Keycloak, bao gồm console và Admin REST API.

Thiết kế mới:

| Thành phần | Thiết kế |
|---|---|
| Sinh viên/giảng viên | Tiếp tục dùng public hostname cho các flow danh tính được bật |
| API và ứng dụng | Dùng cùng issuer đã thống nhất; không đổi issuer chỉ vì tách admin |
| Quản trị viên | Dùng `https://admin-sso.example.com` sau access proxy và MFA theo chính sách |
| Pipeline cấu hình client | Chạy ở runner được phép, dùng danh tính riêng và quyền giới hạn |
| Public edge | Không route console/API quản trị; chỉ phục vụ phạm vi công khai đã kiểm chứng |
| Backend | Chỉ nhận nguồn từ edge/hạ tầng được lựa chọn |
| Monitoring | Đi tới management interface qua đường nội bộ phù hợp |

Trong kiểm thử, đội phát hiện console đã bị chặn trên public hostname nhưng `/admin/realms/...` vẫn được một route cũ chuyển tiếp. Việc UI không mở được vì vậy chưa đủ. Sau khi sửa route và kiểm chứng log, request quản trị qua public edge không còn tới chức năng quản trị.

Một lần khác, automation gọi trực tiếp service backend nên vẫn hoạt động dù chưa chuyển sang admin edge. Đây là đường bypass cần được xử lý theo chính sách, không phải bằng chứng rằng kế hoạch chuyển đổi đã hoàn tất.

## 14. Những hiểu lầm cần tránh

### “Hostname quản trị riêng là đã có mạng quản trị riêng”

DNS và cấu hình URL không tự áp dụng giới hạn nguồn. Phải có lớp thực thi quyền đi tới và kiểm chứng không có đường khác bỏ qua.

### “Đã đóng management port nên Admin API không còn công khai”

Health/metrics và Admin REST API là các nhóm khác nhau. Cần kiểm tra listener và đường phục vụ thực tế của từng nhóm.

### “Admin API có authentication nên không cần hạn chế truy cập”

Xác thực và giới hạn đường truy cập bổ sung cho nhau. Tách đường giảm phạm vi tiếp cận, còn Keycloak tiếp tục kiểm tra danh tính và quyền ở mỗi thao tác.

### “Chỉ chặn realm `master` là đủ”

Quản trị có thể liên quan tới realm khác, và Admin API nằm trong nhóm URL quản trị riêng. Cần lập bản đồ đầy đủ thay vì suy từ một realm mặc định.

### “VPN làm mọi máy bên trong đáng tin”

Thiết bị hoặc workload trong mạng riêng vẫn có thể bị chiếm quyền. Cần danh tính riêng, MFA khi phù hợp, quyền tối thiểu và audit.

### “Tách admin yêu cầu đổi issuer của người dùng”

Thông thường mục tiêu là giữ ổn định danh tính phát hành công khai và thay đường quản trị. Nếu kiến trúc làm thay issuer, phải đánh giá như một thay đổi quan hệ tin cậy riêng.

## 15. Tiêu chí hoàn thành

Việc tách đường truy cập quản trị chỉ hoàn tất khi:

- Console và Admin REST API đều được bao phủ bởi chính sách đường riêng.
- Public edge không đưa request quản trị tới chức năng quản trị theo thiết kế.
- Backend không có đường truy cập trực tiếp ngoài phạm vi được phép.
- Health/metrics và interface vận hành được bảo vệ riêng theo mục đích.
- Quản trị viên và automation vẫn thực hiện được tác vụ hợp lệ với quyền phù hợp.
- Các flow đăng nhập công khai, tự phục vụ tài khoản và tích hợp giao thức không bị hỏng.
- Hostname, proxy header và issuer giữ được tính nhất quán.
- Audit, cảnh báo, failover và quy trình khôi phục truy cập đã được kiểm chứng.

Một đường quản trị an toàn cần ba điều cùng tồn tại: chỉ những nguồn được lựa chọn đi tới được, người gọi xác thực bằng danh tính phù hợp, và mỗi thao tác chỉ được phép trong phạm vi quyền cần thiết.