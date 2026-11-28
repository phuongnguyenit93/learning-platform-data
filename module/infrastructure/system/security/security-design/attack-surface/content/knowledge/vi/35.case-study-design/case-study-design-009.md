# Chọn control giảm surface: thiết kế case study giảm bề mặt tấn công

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân tích một hệ thống mẫu để xác định tài sản, điểm vào, luồng dữ liệu và ranh giới tin cậy tạo nên bề mặt tấn công.
- Phân biệt triệu chứng kỹ thuật với nguyên nhân làm bề mặt tấn công mở rộng.
- Lựa chọn control dựa trên rủi ro, đường tấn công, mức phơi bày, tác động nghiệp vụ và khả năng triển khai.
- So sánh các phương án giảm bề mặt ở lớp ứng dụng, API, mạng, cloud, danh tính và chuỗi cung ứng.
- Xây dựng ma trận ưu tiên, kế hoạch triển khai theo giai đoạn và tiêu chí nghiệm thu.
- Kiểm tra hiệu quả của control bằng bằng chứng trước và sau thay đổi.
- Quản lý trade-off, ngoại lệ và rủi ro còn lại sau khi triển khai.

## 2. Bối cảnh case study

### 2.1. Hệ thống giả định

Công ty Northwind Retail vận hành nền tảng thương mại điện tử phục vụ khách hàng, nhân viên chăm sóc khách hàng và đối tác giao vận. Nền tảng chạy trên cloud, được phát triển theo mô hình nhiều dịch vụ và triển khai qua CI/CD.

Các thành phần chính:

- Website khách hàng cho phép đăng nhập, tìm kiếm, đặt hàng và theo dõi đơn.
- Mobile API phục vụ ứng dụng điện thoại.
- API gateway tiếp nhận request từ Internet và chuyển tới các service.
- Order service quản lý đơn hàng và trạng thái thanh toán.
- Customer service lưu hồ sơ khách hàng.
- Admin portal cho nhân viên vận hành và chăm sóc khách hàng.
- Identity provider xác thực người dùng và nhân viên.
- Database, object storage và message broker.
- Integration service kết nối đối tác thanh toán và giao vận.
- Kubernetes cluster chạy workload production.
- CI/CD pipeline build image và triển khai release.
- Monitoring platform nhận log, metric và audit event.

Một số endpoint được tạo trong quá trình thử nghiệm trước đây vẫn còn hoạt động. Một vài dịch vụ có quyền truy cập mạng rộng vì được cấu hình để dễ tích hợp. Nhóm vận hành cũng phát hiện tài khoản service dùng chung giữa nhiều job.

### 2.2. Sơ đồ thành phần ở mức khái niệm

~~~mermaid
flowchart TD
    U[Khách hàng Internet] --> W[Web và Mobile]
    P[Đối tác] --> G[API Gateway]
    W --> G
    E[Nhân viên] --> A[Admin Portal]
    A --> G
    G --> I[Identity Provider]
    G --> O[Order Service]
    G --> C[Customer Service]
    O --> D[(Order Database)]
    C --> D2[(Customer Database)]
    O --> M[Message Broker]
    M --> X[Integration Service]
    X --> V[Payment và Delivery Providers]
    O --> S[Object Storage]
    CI[CI/CD Pipeline] --> K[Kubernetes Cluster]
    K --> G
    K --> O
    K --> C
    K --> X
    K --> L[Monitoring Platform]
~~~

Sơ đồ chỉ mô tả các thành phần và luồng chính. Khi đánh giá thực tế, cần bổ sung subnet, security group, ingress, egress, workload identity, secret store, DNS, certificate và các luồng quản trị.

### 2.3. Mục tiêu kinh doanh và ràng buộc

Doanh nghiệp muốn giảm khả năng bị xâm nhập và giới hạn thiệt hại nếu một thành phần bị chiếm quyền. Hệ thống vẫn phải duy trì:

- Khả năng đặt hàng và thanh toán liên tục.
- Truy cập của nhân viên theo vai trò.
- Tích hợp với đối tác đã được phê duyệt.
- Khả năng triển khai nhanh các bản sửa lỗi.
- Khả năng mở rộng theo mùa cao điểm.
- Audit và truy xuất giao dịch phục vụ điều tra.

Các ràng buộc này ảnh hưởng tới cách chọn control. Ví dụ, tắt toàn bộ API public có thể giảm exposure nhưng làm ngừng hoạt động bán hàng. Mục tiêu là loại bỏ điểm vào không cần thiết và kiểm soát chặt các điểm vào còn phải duy trì.

## 3. Bước 1 — Kiểm kê attack surface hiện tại

### 3.1. Xác định tài sản và điểm vào

Nhóm dự án lập inventory từ service catalog, cloud inventory, DNS, API gateway, ingress controller, firewall, CI/CD và xác nhận của các owner.

| Tài sản hoặc điểm vào | Hiện trạng | Nhận xét ban đầu |
|---|---|---|
| **shop.example.test** | Website public | Cần duy trì, phải bảo vệ phiên và dữ liệu |
| **api.example.test** | API gateway public | Điểm vào chính của mobile và đối tác |
| **admin.example.test** | Admin portal public | Chức năng nhạy cảm, cần giảm exposure |
| **old-api.example.test** | API phiên bản cũ vẫn phân giải | Không rõ consumer còn dùng |
| **debug.example.test** | Endpoint debug còn tồn tại | Không có nhu cầu production rõ ràng |
| Kubernetes ingress | Nhiều host rule | Một số service được publish trực tiếp |
| SSH bastion | Truy cập từ dải IP rộng | Cần giới hạn danh tính và nguồn |
| CI/CD runner | Có quyền triển khai nhiều namespace | Blast radius lớn nếu runner bị chiếm |

Inventory cần ghi owner, environment, exposure, business criticality, dữ liệu xử lý và thời điểm xác minh. Một hostname có DNS record không đồng nghĩa dịch vụ vẫn cần tồn tại; ngược lại, một dịch vụ có thể còn truy cập qua IP hoặc endpoint cloud dù DNS đã bị gỡ.

### 3.2. Phân loại điểm vào

Có thể chia điểm vào theo nguồn và loại tương tác:

- Public web: website, trang đăng nhập, form và chức năng tải tệp.
- Public API: REST, GraphQL, webhook và mobile endpoint.
- Partner interface: callback, API key, allowlist và kết nối VPN.
- Administrative interface: console, bastion, dashboard và API quản trị.
- Cloud control plane: API quản lý tài nguyên, metadata endpoint và identity federation.
- Build interface: source repository, package registry, runner và deployment control.
- Internal service interface: service-to-service, message broker và database listener.

Phân loại giúp xác định lớp control phù hợp. Một endpoint quản trị không nên được bảo vệ chỉ bằng rate limit của API gateway; nó cần kiểm soát danh tính, quyền và đường mạng riêng.

### 3.3. Phân loại theo mức cần duy trì

Mỗi điểm vào được gắn một quyết định sơ bộ:

| Nhóm | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Required | Có nhu cầu nghiệp vụ và owner rõ | Giữ, kiểm soát và giám sát |
| Replaceable | Cần chức năng nhưng có thể chuyển sang endpoint hoặc kiến trúc khác | Lập kế hoạch thay thế |
| Temporary | Chỉ cần trong thời gian hoặc môi trường giới hạn | Đặt ngày hết hạn và tự động gỡ |
| Unused | Không có consumer hoặc mục đích hợp lệ sau khi xác minh | Decommission |
| Unknown | Chưa rõ owner hoặc mục đích | Giữ ở trạng thái cần điều tra, giới hạn exposure trong phạm vi an toàn |

Không xóa ngay điểm vào ở trạng thái unknown. Cần xác minh qua owner, log, hợp đồng, cấu hình và chu kỳ nghiệp vụ trước khi ra quyết định.

## 4. Bước 2 — Xác định đường tấn công và rủi ro

### 4.1. Tình huống A: API cũ và quyền truy cập dữ liệu

**old-api.example.test** vẫn public. API sử dụng cùng identity provider với API mới nhưng có một số route cũ không kiểm tra quyền sở hữu đơn hàng nhất quán.

Đường tấn công giả định:

1. Kẻ tấn công phát hiện hostname cũ qua DNS hoặc tài liệu.
2. Endpoint cũ chấp nhận token hợp lệ.
3. Một route chỉ kiểm tra người dùng đã đăng nhập.
4. Request thay đổi mã đơn hàng có thể trả về dữ liệu của người khác.
5. Dữ liệu đơn hàng và thông tin cá nhân có nguy cơ bị truy cập trái phép.

Rủi ro cốt lõi gồm endpoint không còn cần thiết, authorization không đồng nhất và thiếu inventory consumer. Chỉ thêm WAF rule không xử lý được nguyên nhân là API cũ vẫn được vận hành.

### 4.2. Tình huống B: Admin portal phơi bày rộng

**admin.example.test** có thể truy cập từ Internet. Nhân viên đăng nhập qua identity provider, nhưng chưa có điều kiện truy cập theo thiết bị quản lý hoặc mạng quản trị.

Đường tấn công giả định:

1. Kẻ tấn công dò tìm trang quản trị.
2. Sử dụng credential bị lộ hoặc phishing.
3. Đăng nhập vào tài khoản nhân viên.
4. Khai thác quyền rộng để tra cứu hoặc thay đổi đơn hàng.
5. Có thể tạo thay đổi ảnh hưởng nhiều khách hàng.

Control cần tập trung vào giảm khả năng tiếp cận, xác thực mạnh, phân quyền và giám sát hành động đặc quyền.

### 4.3. Tình huống C: Egress rộng từ workload

Order service có thể kết nối outbound tới nhiều địa chỉ Internet. Một dependency hoặc tiến trình bị khai thác có thể gửi dữ liệu ra ngoài hoặc truy cập dịch vụ không được dự kiến.

Đường tấn công giả định:

1. Kẻ tấn công khai thác lỗi trong một service.
2. Tiến trình có quyền đọc dữ liệu đơn hàng.
3. Workload mở kết nối outbound tới endpoint bên ngoài.
4. Dữ liệu bị truyền ra ngoài hoặc workload tiếp tục truy cập tài nguyên khác.

Control phù hợp gồm egress allowlist theo nhu cầu, workload identity, giới hạn quyền dữ liệu, DNS control và telemetry. Chỉ chặn một IP đã thấy trong sự cố có thể không đủ nếu workload vẫn được phép kết nối tới mọi đích khác.

### 4.4. Tình huống D: CI/CD có quyền triển khai quá rộng

Một runner dùng chung có quyền đọc nhiều secret và triển khai tới tất cả namespace production. Nếu pipeline hoặc token bị chiếm, kẻ tấn công có thể thay đổi nhiều dịch vụ.

Đường tấn công giả định:

1. Mã độc hoặc thay đổi trái phép đi vào pipeline.
2. Runner thực thi job với quyền rộng.
3. Secret hoặc deployment token bị lấy.
4. Artifact độc hại được phát hành.
5. Nhiều workload production bị ảnh hưởng.

Control cần giới hạn quyền runner, tách môi trường, bảo vệ artifact và xác minh nguồn build.

### 4.5. Đánh giá rủi ro theo bối cảnh

Không xếp ưu tiên chỉ dựa trên số lượng cổng hoặc CVSS. Xem xét:

- Khả năng tiếp cận điểm vào.
- Khả năng xác thực và điều kiện khai thác.
- Quyền của thành phần bị ảnh hưởng.
- Mức nhạy cảm của dữ liệu.
- Khả năng lan sang tài sản khác.
- Tính sẵn có của control bù đắp.
- Tác động vận hành khi đóng hoặc thay thế điểm vào.

| Tình huống | Exposure | Tác động tiềm tàng | Ưu tiên ban đầu |
|---|---|---|---|
| API cũ thiếu object authorization | Public | Lộ dữ liệu nhiều khách hàng | Khẩn cấp / Cao |
| Admin portal public | Public | Thay đổi dữ liệu và thao tác đặc quyền | Cao |
| Egress workload không giới hạn | Internal workload có outbound | Exfiltration và truy cập endpoint ngoài | Cao |
| Runner triển khai nhiều namespace | Build trust boundary | Compromise chuỗi cung ứng và production | Cao |
| Debug endpoint chưa rõ owner | Public | Lộ thông tin hoặc thao tác không dự kiến | Khẩn cấp để xác minh và gỡ nếu không cần |

Đây là đánh giá giả định của case study. Trong môi trường thật, mức ưu tiên phải dựa trên bằng chứng và policy của tổ chức.

## 5. Bước 3 — Đặt nguyên tắc chọn control

### 5.1. Loại bỏ trước khi gia cố

Thứ tự ra quyết định nên bắt đầu bằng câu hỏi điểm vào có cần tồn tại không:

1. Loại bỏ chức năng, endpoint, tài khoản hoặc tài nguyên không còn nhu cầu.
2. Hợp nhất điểm vào trùng lặp khi có thể.
3. Giới hạn exposure của điểm vào còn cần thiết.
4. Giảm quyền và phạm vi dữ liệu của thành phần.
5. Thêm xác thực, authorization, validation và bảo vệ giao thức.
6. Giám sát, cảnh báo và xác minh định kỳ.

Loại bỏ điểm vào không cần thiết thường giảm số đường phải bảo vệ. Tuy nhiên, cần xác minh phụ thuộc và khả năng rollback trước khi decommission.

### 5.2. Nguyên tắc lựa chọn

Một control được chọn nên đáp ứng các tiêu chí:

- **Risk reduction:** giảm khả năng khai thác hoặc tác động của đường tấn công cụ thể.
- **Coverage:** bảo vệ đúng các tài sản và luồng nằm trong phạm vi.
- **Enforceability:** có thể thực thi và kiểm tra, không chỉ dựa vào hướng dẫn.
- **Least privilege:** giới hạn quyền và khả năng truy cập theo nhu cầu.
- **Resilience:** không tạo một điểm lỗi duy nhất hoặc làm suy yếu dịch vụ.
- **Observability:** có log và bằng chứng để xác nhận control hoạt động.
- **Operability:** đội vận hành có thể duy trì, cập nhật và xử lý ngoại lệ.
- **Measurability:** có chỉ số trước và sau để đo hiệu quả.

### 5.3. Phân biệt preventive, detective và corrective control

| Loại control | Vai trò | Ví dụ |
|---|---|---|
| Preventive | Ngăn điểm vào hoặc hành vi không được phép | Gỡ endpoint cũ, private admin access, deny-by-default |
| Detective | Phát hiện vi phạm hoặc thay đổi bất thường | DNS inventory alert, audit log, egress anomaly |
| Corrective | Khôi phục hoặc giảm hậu quả sau phát hiện | Revoke credential, isolate workload, rollback deployment |

Một thiết kế tốt thường kết hợp cả ba. Preventive control giảm xác suất xảy ra; detective control giúp phát hiện phần còn lọt; corrective control giới hạn thời gian và tác động của sự cố.

## 6. Bước 4 — Chọn control cho từng tình huống

### 6.1. API cũ: decommission và chuẩn hóa authorization

**Phương án xem xét**

- Gỡ DNS và ingress của API cũ.
- Chặn route cũ tại gateway.
- Chuyển consumer hợp lệ sang API mới.
- Chuẩn hóa object-level authorization ở service.
- Giới hạn token audience và scope theo API.
- Theo dõi request tới hostname cũ trong giai đoạn chuyển tiếp.

**Lựa chọn trong case study**

Nhóm dự án xác nhận không còn consumer nghiệp vụ hợp lệ sau khi đối tác cuối cùng chuyển sang API mới. API cũ được đưa vào change decommission. Nhóm thực hiện:

1. Đóng băng việc tạo tích hợp mới với API cũ.
2. Thông báo consumer đã xác định và xác nhận thời điểm chuyển.
3. Chặn route cũ tại gateway trong cửa sổ thay đổi.
4. Xóa ingress và DNS record sau khi xác nhận không còn luồng hợp lệ.
5. Gỡ service deployment và secret riêng không còn cần.
6. Quét lại inventory để xác minh endpoint không còn được công bố.
7. Giữ log và bằng chứng theo chính sách retention.

Đối với API mới, nhóm thêm kiểm tra ownership và tenant ở service layer. Gateway tiếp tục xác minh token, nhưng service chịu trách nhiệm kiểm tra quyền nghiệp vụ trên từng object.

**Vì sao chọn**

- Loại bỏ hoàn toàn một điểm vào không còn mục đích.
- Giảm số route phải duy trì và kiểm thử.
- Xử lý nguyên nhân authorization không nhất quán.
- Giảm nguy cơ API cũ bị bỏ quên sau khi release mới.

**Điều kiện và rủi ro**

Nếu log không bao phủ chu kỳ nghiệp vụ hoặc đối tác chưa xác nhận, chưa được xóa ngay. Cần dùng giai đoạn quan sát và kế hoạch rollback; không coi traffic thấp là bằng chứng duy nhất.

### 6.2. Admin portal: giảm exposure và tăng bảo vệ danh tính

**Phương án xem xét**

- Chuyển admin portal vào private network hoặc zero-trust access gateway.
- Yêu cầu MFA chống phishing cho tài khoản đặc quyền.
- Áp dụng device posture và managed device.
- Giới hạn quyền theo vai trò và nhiệm vụ.
- Yêu cầu step-up authentication cho hành động nhạy cảm.
- Tách tài khoản quản trị khỏi tài khoản dùng hàng ngày.
- Ghi audit và cảnh báo hành động đặc quyền.

**Lựa chọn trong case study**

Admin portal được chuyển sang private access gateway. Nhân viên chỉ truy cập khi xác thực qua identity provider, hoàn thành MFA và thiết bị đáp ứng policy quản lý. Vai trò được tách thành customer support, order supervisor và platform administrator.

Các hành động như hoàn tiền, đổi địa chỉ giao hàng sau xác nhận và thay đổi quyền cần step-up authentication hoặc phê duyệt bổ sung. API service vẫn tự kiểm tra quyền, không dựa hoàn toàn vào gateway.

**Vì sao chọn**

- Giảm khả năng người ngoài tiếp cận trang quản trị.
- Tăng độ tin cậy của danh tính và thiết bị.
- Giới hạn tác động nếu một tài khoản bị chiếm.
- Tạo audit trail cho hành động có tác động nghiệp vụ.

**Điều kiện và rủi ro**

Cần có quy trình truy cập khẩn cấp được kiểm soát khi identity provider hoặc access gateway gặp sự cố. Tài khoản break-glass phải được bảo vệ, giám sát và kiểm thử định kỳ. Không để cơ chế dự phòng trở thành một đường truy cập thường trực không có kiểm soát.

### 6.3. Egress workload: giới hạn đích kết nối

**Phương án xem xét**

- Default deny outbound ở namespace hoặc workload.
- Allowlist FQDN hoặc service endpoint theo nhu cầu.
- Tách DNS resolver và kiểm soát DNS query.
- Dùng workload identity thay cho static credential.
- Giới hạn quyền đọc dữ liệu và secret.
- Ghi network flow và cảnh báo egress bất thường.

**Lựa chọn trong case study**

Nhóm xác định Order service chỉ cần truy cập message broker nội bộ, payment provider qua Integration service và một số endpoint telemetry. Egress policy được thiết kế theo các đích này. Order service không được kết nối trực tiếp tới mọi địa chỉ Internet.

Integration service có identity riêng, quyền truy cập secret của đối tác được giới hạn và outbound được kiểm soát theo danh sách endpoint cần thiết. DNS và network flow được giám sát để phát hiện thay đổi.

**Vì sao chọn**

- Giảm khả năng exfiltration trực tiếp từ workload.
- Giới hạn endpoint có thể bị truy cập sau khi service bị khai thác.
- Tạo ranh giới rõ giữa nghiệp vụ nội bộ và tích hợp bên ngoài.
- Hỗ trợ phát hiện kết nối bất thường.

**Điều kiện và rủi ro**

Một allowlist chỉ theo IP có thể khó duy trì khi nhà cung cấp thay đổi địa chỉ. Allowlist theo FQDN cũng cần cơ chế thực thi phù hợp và bảo vệ DNS. Phải kiểm thử DNS, TLS, failover và endpoint dự phòng trước khi áp dụng production.

### 6.4. CI/CD runner: giới hạn quyền và phạm vi triển khai

**Phương án xem xét**

- Tách runner theo môi trường và trust level.
- Dùng token ngắn hạn hoặc workload identity.
- Chỉ cấp quyền deploy tới namespace hoặc service cần thiết.
- Tách build, sign và deploy.
- Bảo vệ branch, review và pipeline definition.
- Kiểm tra artifact provenance và image digest.
- Giới hạn secret theo job và thời gian sử dụng.

**Lựa chọn trong case study**

Runner production được tách khỏi runner development. Job build không có quyền triển khai production. Job deploy nhận token ngắn hạn và chỉ có quyền cập nhật namespace được phân công. Artifact được tạo ở bước build, ký hoặc xác minh provenance theo quy trình, sau đó deploy đúng digest đã được phê duyệt.

**Vì sao chọn**

- Giảm blast radius nếu một pipeline hoặc runner bị chiếm.
- Ngăn mã build không tin cậy tự có quyền production.
- Cải thiện khả năng truy xuất artifact tới source và quy trình phê duyệt.
- Giảm việc lưu static deployment key lâu dài.

**Điều kiện và rủi ro**

Phân tách runner làm tăng chi phí vận hành. Cần chuẩn hóa image runner, patching, cache và secret delivery. Token ngắn hạn vẫn có thể bị lạm dụng trong thời gian hiệu lực, nên phải giới hạn audience, scope và thời gian.

## 7. Bước 5 — So sánh và ưu tiên control

### 7.1. Ma trận control được chọn

| Đường tấn công | Control chính | Control hỗ trợ | Kết quả mong đợi |
|---|---|---|---|
| API cũ public | Decommission endpoint | Inventory, consumer migration, DNS/ingress review | Giảm một điểm vào không cần thiết |
| API thiếu object authorization | Server-side authorization | Token scope, negative test, audit | Giảm truy cập trái phép vào dữ liệu |
| Admin portal public | Private access gateway | MFA, device posture, role separation | Giảm khả năng tiếp cận và chiếm quyền |
| Workload egress rộng | Default deny và allowlist | Workload identity, DNS/flow monitoring | Giảm exfiltration và truy cập ngoài |
| CI/CD runner quyền rộng | Runner isolation và least privilege | Short-lived token, artifact provenance | Giảm blast radius chuỗi cung ứng |
| Debug endpoint public | Gỡ endpoint hoặc tắt debug | Deployment policy, external discovery | Loại bỏ chức năng không cần thiết |

### 7.2. Đánh giá lợi ích, chi phí và rủi ro triển khai

| Control | Giảm rủi ro | Chi phí tương đối | Rủi ro triển khai |
|---|---|---|---|
| Gỡ API cũ | Cao nếu endpoint không còn cần | Thấp đến trung bình | Có thể ảnh hưởng consumer chưa được phát hiện |
| Authorization tại service | Cao | Trung bình | Lỗi policy có thể chặn nhầm hoặc bỏ sót object |
| Private admin access | Cao | Trung bình đến cao | Có thể ảnh hưởng nhân viên và quy trình khẩn cấp |
| Egress allowlist | Cao | Trung bình | Có thể chặn tích hợp hợp lệ hoặc failover |
| Runner isolation | Cao | Trung bình đến cao | Tăng độ phức tạp pipeline và bảo trì |
| Gỡ debug endpoint | Cao khi endpoint không cần | Thấp | Có thể ảnh hưởng chẩn đoán nếu thiếu kênh thay thế |

Đánh giá chi phí chỉ là tương đối trong case study. Tổ chức cần tính chi phí nhân lực, license, vận hành, độ phức tạp, thời gian chuyển đổi và tác động downtime.

### 7.3. Xếp hạng theo ưu tiên

Một cách xếp hạng thực dụng là kết hợp:

- Mức rủi ro được giảm.
- Số tài sản hoặc đường tấn công được bao phủ.
- Thời gian triển khai.
- Khả năng kiểm chứng.
- Tác động vận hành.
- Phụ thuộc vào các thay đổi khác.

Không nên cộng điểm một cách máy móc nếu chưa có thang đo được phê duyệt. Hãy ghi lý do xếp hạng và người chịu trách nhiệm quyết định.

Trong case study, thứ tự đề xuất:

1. Gỡ debug endpoint sau khi xác nhận không cần.
2. Decommission API cũ sau khi hoàn tất migration và kiểm tra consumer.
3. Bổ sung object-level authorization cho API mới.
4. Đưa admin portal vào private access và hoàn thiện MFA/role.
5. Triển khai egress policy theo từng workload.
6. Tách runner và quyền CI/CD theo môi trường.
7. Bổ sung discovery, drift detection và review định kỳ để ngăn surface tái xuất hiện.

Thứ tự thực hiện thực tế có thể thay đổi nếu có bằng chứng khai thác đang diễn ra. Control ngăn hành vi đang gây hại cần được ưu tiên theo incident response.

## 8. Bước 6 — Lập kế hoạch triển khai

### 8.1. Giai đoạn 0: xác minh và chuẩn bị

- Chốt inventory và owner của các điểm vào.
- Xác minh consumer, hợp đồng và chu kỳ nghiệp vụ.
- Lập change record và đánh giá tác động.
- Chọn môi trường thử nghiệm và test case.
- Xác định tiêu chí dừng, rollback và người phê duyệt.
- Ghi baseline về exposure, traffic, quyền và lỗi vận hành.

### 8.2. Giai đoạn 1: loại bỏ điểm vào không cần

- Tắt debug endpoint.
- Gỡ route và service cũ sau khi migration.
- Xóa DNS, ingress và load balancer rule không còn dùng.
- Gỡ credential, secret và binding không còn cần.
- Kiểm tra không còn dangling DNS hoặc resource bị bỏ lại.
- Cập nhật inventory và service catalog.

### 8.3. Giai đoạn 2: giảm quyền và exposure

- Chuyển admin portal sang private access.
- Bật MFA và device posture.
- Tách role và service identity.
- Áp dụng authorization tại service.
- Giới hạn egress theo workload.
- Tách runner và deployment permission.

### 8.4. Giai đoạn 3: tự động hóa và giám sát

- Quét định kỳ public endpoint và DNS.
- Đối chiếu cloud inventory với service catalog.
- Phát hiện ingress, port và egress rule mới.
- Cảnh báo secret hoặc credential dùng chung.
- Theo dõi thay đổi IAM, runner và network policy.
- Tự động tạo finding khi control drift khỏi baseline.
- Đánh giá lại control sau mỗi thay đổi kiến trúc lớn.

### 8.5. Ví dụ kế hoạch triển khai

~~~yaml
attack_surface_reduction:
  scope: northwind-retail-production
  workstreams:
    - id: remove-unused-entrypoints
      owner: platform-team
      actions:
        - retire-debug-endpoint
        - migrate-consumers-from-old-api
        - remove-old-api-ingress-and-dns
      acceptance:
        - no-approved-consumer-on-old-api
        - no-public-debug-endpoint
    - id: protect-administration
      owner: iam-and-platform
      actions:
        - move-admin-portal-to-private-access
        - enforce-phishing-resistant-mfa
        - separate-administrative-roles
      acceptance:
        - admin-access-requires-approved-identity-and-device
        - privileged-actions-are-audited
    - id: constrain-workloads
      owner: cloud-security
      actions:
        - apply-egress-default-deny
        - allow-required-service-destinations
        - use-workload-identity
      acceptance:
        - required-flows-pass
        - unapproved-egress-is-blocked
    - id: harden-delivery
      owner: devsecops
      actions:
        - isolate-production-runners
        - issue-short-lived-deployment-identity
        - verify-artifact-digest
      acceptance:
        - build-runner-cannot-deploy-to-production
        - deployment-scope-is-limited
~~~

Đây là mẫu kế hoạch minh họa, không phải schema của một công cụ quản lý thay đổi cụ thể. Trong triển khai, bổ sung deadline, dependency, change ID, rollback plan và bằng chứng theo quy trình tổ chức.

## 9. Bước 7 — Kiểm thử và xác minh control

### 9.1. Xác minh điểm vào đã được loại bỏ

- DNS không còn phân giải hostname đã retire theo trạng thái mong muốn.
- Không còn ingress, load balancer hoặc gateway route công khai.
- Không còn service hoặc resource đích bị bỏ lại.
- Không có consumer hợp lệ tiếp tục gọi endpoint cũ.
- External discovery không phát hiện lại endpoint trong phạm vi kiểm tra.
- Inventory và service catalog phản ánh trạng thái mới.

Không chỉ dựa vào một lần truy vấn DNS. Cần xét TTL, resolver cache, IPv4/IPv6, CDN và các endpoint truy cập trực tiếp.

### 9.2. Xác minh authorization

- Người dùng chỉ đọc được object thuộc phạm vi được phép.
- Người dùng tenant A không truy cập dữ liệu tenant B.
- Vai trò support không thực hiện được thao tác quản trị ngoài quyền.
- Thay đổi ID trong request không làm lộ object khác.
- API kiểm tra quyền tại server-side.
- Negative test và audit log cho kết quả đúng.

### 9.3. Xác minh admin access

- Truy cập từ Internet không đáp ứng điều kiện bị từ chối.
- Danh tính không có MFA hoặc thiết bị không đạt policy bị chặn.
- Tài khoản thông thường không truy cập chức năng đặc quyền.
- Step-up authentication được yêu cầu ở thao tác nhạy cảm.
- Break-glass có giám sát và audit.
- Log có đủ thông tin để truy xuất người, thiết bị và hành động.

### 9.4. Xác minh egress

- Luồng tới đích được phê duyệt vẫn hoạt động.
- Luồng tới đích không được phép bị chặn.
- DNS query và flow log có thể liên kết với workload.
- Không có workload sử dụng quyền egress rộng ngoài policy.
- Failover endpoint và certificate validation hoạt động.
- Cảnh báo được tạo khi policy bị thay đổi hoặc có flow bất thường.

### 9.5. Xác minh CI/CD

- Runner development không thể triển khai production.
- Token deploy chỉ có scope và thời hạn cần thiết.
- Job build không đọc được secret ngoài phạm vi.
- Artifact digest được kiểm tra trước deploy.
- Thay đổi pipeline có review và audit.
- Có thể xác định commit, workflow, runner và người phê duyệt của release.

## 10. Bước 8 — Đo hiệu quả trước và sau

### 10.1. Baseline và chỉ số

Trước khi triển khai, ghi lại baseline. Sau khi triển khai, dùng cùng phạm vi và phương pháp để so sánh.

| Chỉ số | Baseline giả định | Mục tiêu sau thay đổi |
|---|---:|---:|
| Public hostname thuộc phạm vi | 18 | 10 |
| API version còn public | 3 | 1 |
| Public admin interface | 1 | 0 |
| Debug endpoint public | 2 | 0 |
| Workload có egress unrestricted | 12 | 0 |
| Runner có quyền deploy nhiều môi trường | 4 | 0 |
| Service account dùng chung | 7 | 1 hoặc ít hơn theo ngoại lệ |
| Điểm vào không có owner | 5 | 0 |

Các số liệu là dữ liệu giả định cho bài tập. Mục tiêu cần được điều chỉnh theo yêu cầu dịch vụ, môi trường và mức chấp nhận rủi ro.

### 10.2. Chỉ số hiệu quả control

- Số điểm vào không còn cần đã được loại bỏ.
- Tỷ lệ public endpoint có owner và mục đích hợp lệ.
- Tỷ lệ workload áp dụng egress policy.
- Tỷ lệ service dùng workload identity hoặc credential riêng.
- Tỷ lệ admin access đáp ứng MFA và device policy.
- Số finding về dangling DNS hoặc endpoint mồ côi.
- Số lần control bị drift hoặc bị bypass.
- Thời gian phát hiện điểm vào mới.
- Số sự cố do thay đổi control gây gián đoạn.
- Tỷ lệ remediation được xác minh bằng test.

Giảm số cổng hoặc hostname chưa đủ để kết luận an toàn hơn nếu các endpoint còn lại có quyền rộng hoặc dữ liệu quan trọng. Đo cả exposure và chất lượng kiểm soát.

### 10.3. Đọc kết quả một cách thận trọng

Nếu public hostname giảm từ 18 xuống 10 nhưng bốn hostname còn lại là API nhạy cảm, mức rủi ro có thể vẫn cao. Nếu egress bị chặn nhưng workload có thể truy cập proxy mở, control chưa đạt mục tiêu. Nếu admin portal được chuyển vào private network nhưng tài khoản quản trị vẫn có quyền quá rộng, blast radius chưa được giải quyết.

Cần đánh giá lại attack path sau thay đổi để xem kẻ tấn công còn đường nào tương đương hoặc có thể đi vòng.

## 11. Quản lý trade-off và rủi ro còn lại

### 11.1. Giảm surface có thể ảnh hưởng tính sẵn sàng

- Egress allowlist có thể chặn endpoint dự phòng của nhà cung cấp.
- Private admin access có thể gây khó khăn cho nhân viên trực sự cố.
- Decommission API cũ có thể ảnh hưởng đối tác chưa chuyển.
- Tách runner có thể kéo dài thời gian triển khai.
- MFA hoặc device posture có thể làm gián đoạn thiết bị chưa được quản lý.

Mỗi thay đổi cần xác định mức ảnh hưởng, cửa sổ triển khai, phương án rollback và owner hỗ trợ.

### 11.2. Rủi ro còn lại

Sau khi triển khai, có thể còn:

- Endpoint bắt buộc phải public.
- Đối tác cần IP hoặc hostname cố định.
- Legacy workload chưa hỗ trợ workload identity.
- Quy trình break-glass cần duy trì.
- Một số dependency chưa thể nâng cấp.
- Egress tới nhà cung cấp cần phạm vi rộng do đặc tính dịch vụ.

Mỗi rủi ro còn lại phải có mô tả, owner, biện pháp bù đắp, người phê duyệt và ngày đánh giá lại. Không dùng ngoại lệ để hợp thức hóa control chưa triển khai mà không có kế hoạch.

### 11.3. Phòng chống surface tái xuất hiện

- Dùng IaC và policy-as-code để kiểm soát ingress/egress.
- Yêu cầu owner và expiry cho endpoint tạm thời.
- Quét DNS và public asset định kỳ.
- Kiểm tra cloud resource mới và public exposure.
- Áp dụng template service có security baseline.
- Kiểm tra quyền của service account và CI/CD trong pipeline.
- Gắn change review với attack surface inventory.
- Cảnh báo khi phát hiện endpoint, port hoặc trust relationship ngoài baseline.

## 12. Kết quả case study và quyết định cuối cùng

Nhóm Northwind Retail chọn tổ hợp control sau:

1. Gỡ debug endpoint và API cũ sau khi xác minh consumer.
2. Bổ sung authorization tại service cho object và tenant.
3. Chuyển admin portal sang private access, MFA và role separation.
4. Áp dụng egress default deny theo workload và cho phép đích cần thiết.
5. Tách runner production, giới hạn deployment identity và xác minh artifact.
6. Duy trì inventory, discovery và drift detection để ngăn endpoint tái xuất hiện.

Quyết định này giảm số điểm vào công khai, giới hạn khả năng di chuyển từ một workload bị chiếm, giảm quyền của pipeline và cải thiện khả năng phát hiện thay đổi. Các endpoint public phục vụ khách hàng vẫn được duy trì với kiểm soát tương ứng.

Không có một control đơn lẻ giải quyết mọi đường tấn công. Hiệu quả đến từ việc loại bỏ điểm vào dư thừa, thu hẹp quyền, phân đoạn luồng, xác minh danh tính và duy trì khả năng quan sát.

## 13. Checklist chọn control giảm attack surface

- [ ] Đã có inventory tài sản, endpoint, service và owner.
- [ ] Đã phân biệt điểm vào cần thiết, có thể thay thế, tạm thời, không dùng và chưa rõ.
- [ ] Đã mô tả attack path và điều kiện khai thác.
- [ ] Đã đánh giá exposure, quyền, dữ liệu và blast radius.
- [ ] Đã xem xét loại bỏ điểm vào trước khi thêm lớp bảo vệ.
- [ ] Control có liên hệ rõ với rủi ro cần giảm.
- [ ] Đã đánh giá coverage, khả năng thực thi và vận hành.
- [ ] Đã xác định phụ thuộc, tác động và phương án rollback.
- [ ] Đã giao owner và thời hạn cho từng control.
- [ ] Có test positive và negative cho hành vi mong đợi.
- [ ] Có bằng chứng trước và sau thay đổi.
- [ ] Đã kiểm tra attack path còn lại và khả năng bypass.
- [ ] Ngoại lệ có biện pháp bù đắp và ngày review.
- [ ] Có giám sát drift và surface tái xuất hiện.

## 14. Bài tập tự kiểm tra

**Bài tập 1 — Chọn control cho endpoint cũ**

Một API cũ vẫn có traffic nhỏ nhưng không có owner rõ ràng. Hãy xác định các bước cần thực hiện trước khi quyết định gỡ endpoint.

**Gợi ý:** xác minh inventory, log theo chu kỳ nghiệp vụ, consumer, hợp đồng và owner. Phân loại traffic, thông báo và lên kế hoạch migration. Chỉ gỡ khi có bằng chứng không còn phụ thuộc hợp lệ và rollback được chuẩn bị.

**Bài tập 2 — Chọn control cho admin portal**

Một trang quản trị có MFA nhưng vẫn public và dùng chung role giữa hỗ trợ khách hàng với quản trị nền tảng. Hãy chọn các control bổ sung và giải thích thứ tự ưu tiên.

**Gợi ý:** giảm exposure bằng private access hoặc zero-trust gateway, tách role, áp dụng least privilege, step-up authentication và audit. Kiểm tra quy trình break-glass và truy cập khẩn cấp.

**Bài tập 3 — Chọn control cho egress**

Một workload cần gọi payment provider, message broker nội bộ và telemetry endpoint. Hãy đề xuất policy egress và phương pháp xác minh.

**Gợi ý:** default deny, allowlist đích theo chức năng, workload identity, DNS/flow monitoring và kiểm thử cả luồng hợp lệ lẫn luồng bị cấm. Xem xét endpoint dự phòng và thay đổi DNS của nhà cung cấp.

**Bài tập 4 — So sánh hai phương án**

Đội vận hành đề xuất triển khai WAF cho mọi endpoint. Đội kiến trúc đề xuất gỡ endpoint không cần, giới hạn admin access và áp dụng authorization tại service. Hãy phân tích phạm vi bảo vệ, chi phí và khoảng trống của từng phương án.

**Gợi ý:** WAF giúp lọc một số request nhưng không thay thế decommission, identity control hay authorization nghiệp vụ. Đánh giá control theo đường tấn công và kết hợp nhiều lớp phù hợp.

## 15. Kết luận

Chọn control giảm attack surface cần bắt đầu từ inventory và attack path, sau đó xác định điểm vào nào phải giữ, điểm nào có thể thay thế và điểm nào nên loại bỏ. Case study cho thấy các biện pháp hiệu quả thường kết hợp decommission endpoint dư thừa, giảm exposure của giao diện quản trị, giới hạn egress, áp dụng least privilege và bảo vệ chuỗi cung ứng. Mỗi control phải có owner, tiêu chí kiểm thử, bằng chứng và cách theo dõi drift. Đo hiệu quả bằng thay đổi thực tế của exposure, quyền và đường tấn công giúp bảo đảm bề mặt được thu hẹp mà dịch vụ vẫn đáp ứng nhu cầu nghiệp vụ.
