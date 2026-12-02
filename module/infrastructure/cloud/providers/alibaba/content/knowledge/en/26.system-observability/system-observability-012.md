# Synthetic monitoring và kiểm tra hành trình người dùng

> **Chương:** Quan sát hệ thống  
> **Module:** CLOUD_PROVIDERS_ALIBABA — xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ hạ tầng VPC/ECS/OSS/RDS đến triển khai an toàn, mở rộng, giám sát và kiểm soát chi phí.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **synthetic monitoring** và lý do kiểm tra chủ động từ bên ngoài khác với theo dõi CPU, RAM, log hoặc lượt truy cập thật.
2. Phân biệt kiểm tra **khả dụng endpoint**, **luồng nghiệp vụ nhiều bước**, **trải nghiệm trình duyệt** và **Real User Monitoring (RUM)**.
3. Thiết kế hành trình kiểm tra có **bước thực hiện, điều kiện khẳng định (assertion), dữ liệu kiểm thử, giới hạn thời gian và dọn dẹp trạng thái**.
4. Cấu hình một tác vụ kiểm tra theo lịch và phân tích kết quả theo vị trí điểm đo, giao thức, độ trễ và loại lỗi trên Cloud Monitor.
5. Xây dựng cảnh báo có thể hành động, hạn chế cảnh báo giả và kiểm soát các tác dụng phụ của luồng kiểm thử.
6. Ước lượng số lượt chạy và những yếu tố chi phối chi phí trước khi triển khai nhiều điểm đo hoặc chu kỳ ngắn.

**Bài toán xuyên suốt:** Một cửa hàng điện tử triển khai ứng dụng Spring Boot trên ECS hoặc ACK, cân bằng tải ALB, lưu dữ liệu ở ApsaraDB RDS, lưu ảnh ở OSS và có thể dùng CDN. Đội vận hành cần biết khách hàng ở các khu vực khác nhau còn có thể **xem sản phẩm → đăng nhập tài khoản kiểm thử → thêm giỏ hàng → xác nhận đơn hàng giả lập** hay không, ngay cả khi dashboard hạ tầng vẫn xanh.

## 2. Synthetic monitoring là gì?

**Synthetic monitoring** (giám sát tổng hợp hay giám sát bằng truy cập mô phỏng) chủ động chạy các phép thử có định nghĩa trước từ một hoặc nhiều **điểm đo (probe/detection point)** theo lịch. Hệ thống tự gửi HTTP request, thử kết nối mạng, tải trang bằng trình duyệt hoặc thực hiện chuỗi thao tác như người dùng.

Khác biệt cốt lõi là công cụ **tạo lưu lượng kiểm thử**. Nó có thể phát hiện lỗi lúc 3 giờ sáng, khi chưa có khách hàng thật truy cập. Tuy nhiên, nó chỉ phản ánh những vị trí, kịch bản và trình duyệt đã được cấu hình; chưa thể đại diện đầy đủ cho toàn bộ hành vi người dùng.

Một tác vụ thường chứa:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Target | Endpoint hoặc ứng dụng cần kiểm tra | https://shop.example.com |
| Probe location | Khu vực/mạng khởi phát truy cập | Điểm đo tại Singapore và Hong Kong |
| Schedule | Tần suất chạy | Mỗi 5 phút |
| Steps | Danh sách request hoặc thao tác | Mở trang → thêm hàng → xem giỏ |
| Assertions | Điều kiện để kết luận thành công | HTTP 200; mã nghiệp vụ SUCCESS; có nút Checkout |
| Timeout | Giới hạn chờ trước khi coi là thất bại | 10 giây cho request mẫu |
| Metrics | Kết quả định lượng | Thành công/thất bại, latency, DNS/TCP/TLS, page timing |
| Notification | Phản ứng khi vi phạm | Cảnh báo theo khu vực, nhóm trực và runbook |

Các giá trị ví dụ chỉ minh họa cách thiết kế, không phải ngưỡng hay khả năng mặc định của mọi sản phẩm Alibaba Cloud.

### 2.1. Synthetic monitoring, monitoring hạ tầng và RUM

| Công cụ | Thu thập khi nào? | Thấy được | Hạn chế |
| --- | --- | --- | --- |
| **CloudMonitor metrics ECS/RDS/ALB** | Khi tài nguyên phát sinh dữ liệu theo chu kỳ | CPU, kết nối, dung lượng, lưu lượng, chỉ số dịch vụ | Máy khỏe không có nghĩa giỏ hàng hoạt động |
| **Synthetic monitoring** | Theo lịch, tự tạo lượt truy cập | Khả dụng từ điểm đo, bước hỏng, phản hồi chậm, lỗi DNS/TLS | Kịch bản cố định, dữ liệu mô phỏng, không đại diện mọi người dùng |
| **Real User Monitoring (RUM)** | Khi người dùng thật mở ứng dụng có SDK | Trải nghiệm của nhiều trình duyệt, route, phiên truy cập | Không có traffic thì ít/không có mẫu; phụ thuộc tích hợp SDK và quyền riêng tư |
| **APM/tracing và logs** | Khi ứng dụng thực thi và phát sinh request | Dấu vết xử lý, stacktrace, truy vấn chậm, mối quan hệ dịch vụ | Có thể bỏ sót lỗi xảy ra trước khi request tới backend |

Hướng vận hành hiệu quả là kết hợp: **synthetic phát hiện tác động từ bên ngoài** → **RUM xác định phạm vi người dùng thật** → **APM/logs và metric hạ tầng giúp tìm nguyên nhân**.

### 2.2. Ba tầng kiểm tra

1. **Service availability detection:** HTTP(S), TCP, ICMP và các giao thức hỗ trợ để biết endpoint hoặc kết nối có hoạt động, phản hồi trong thời gian mong đợi và có lỗi chứng chỉ hay không.
2. **Business flow detection:** Kết hợp nhiều bước, truyền dữ liệu từ kết quả bước trước sang bước sau để kiểm tra luồng nghiệp vụ. HTTP 200 ở một trang không chứng minh đơn hàng đặt thành công.
3. **Page performance/browser detection:** Mở trang bằng trình duyệt, thực thi JavaScript, tải tài nguyên và có thể kiểm tra tương tác/giao diện. Phù hợp phát hiện nút bị mất, script bên thứ ba lỗi hoặc nội dung không xuất hiện.

Theo tài liệu **Cloud Monitor 2.0 — Site monitoring**, cả ba kiểu kiểm tra này phục vụ các nhu cầu khác nhau. Không nên dùng phép thử HTTP đơn để kết luận một hành trình người dùng nhiều bước hoàn toàn khả dụng.

## 3. Kiến trúc minh họa trên Alibaba Cloud

~~~mermaid
flowchart LR
    U["Điểm đo mô phỏng\nSingapore / Hong Kong / vùng khác"] --> DNS["DNS / CDN"]
    DNS --> ALB["ALB / HTTPS"]
    ALB --> APP["Ứng dụng Spring Boot\nECS hoặc ACK"]
    APP --> RDS["ApsaraDB RDS"]
    APP --> OSS["Object Storage Service"]
    U --> SYN["Cloud Monitor 2.0\nSynthetic Monitoring"]
    SYN --> ALERT["Cảnh báo / người trực"]
    APP --> LOG["SLS: logs"]
    APP --> APM["ARMS: APM / traces"]
    SYN -. "đối chiếu thời gian sự cố" .-> LOG
    SYN -. "điều tra bước chậm" .-> APM
~~~

Để mô phỏng **trải nghiệm từ Internet**, điểm đo phải truy cập đúng hostname sản phẩm, qua các lớp DNS, CDN/WAF, ALB và ứng dụng tương tự khách hàng thật. Để giám sát **dịch vụ nội bộ trong VPC**, phải chọn cơ chế điểm đo/đường mạng nội bộ được sản phẩm hỗ trợ; một điểm đo Internet không tự đi vào private endpoint.

**Ví dụ chênh lệch quan sát:** Khi ALB bị cấu hình sai chứng chỉ HTTPS, CPU trên ECS có thể thấp và log ứng dụng không có lỗi. Một synthetic HTTPS probe ở ngoài vẫn phát hiện lỗi TLS; đó là lý do cần tín hiệu từ góc nhìn người truy cập.

## 4. Chọn kịch bản và độ sâu kiểm tra

Một chiến lược thực dụng gồm ba lớp; mỗi lớp bảo vệ một mục tiêu khác nhau.

| Lớp | Mẫu tác vụ | Kỳ vọng | Tần suất ví dụ |
| --- | --- | --- | --- |
| L0 — Khả dụng | GET /health/ready qua hostname công khai | HTTP 200, TLS hợp lệ, độ trễ trong ngưỡng | 1–5 phút |
| L1 — Tính đúng nghiệp vụ | Xem catalogue → kiểm tra sản phẩm → truy vấn giỏ hàng kiểm thử | Có dữ liệu đúng, không có mã lỗi nghiệp vụ | 5–15 phút |
| L2 — Hành trình người dùng | Đăng nhập tài khoản thử → thêm sản phẩm → kiểm tra tổng tiền → xác nhận đơn **giả lập** | Thao tác UI/logic thành công; không phát sinh thanh toán thật | 15–60 phút |

Tần suất là thiết kế minh họa. Chọn dựa trên mức độ quan trọng, chi phí, tính ổn định, khả năng sản phẩm và yêu cầu thời gian phát hiện.

### 4.1. HTTP 200 không đủ để xem là thành công

Giả sử endpoint trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"errorCode":"OUT_OF_STOCK","data":null}
~~~

Phép thử chỉ xác nhận HTTP status bằng 200 sẽ báo **PASS**, dù luồng mua hàng đã thất bại. Cần assertion về **trường success**, **errorCode**, **số lượng sản phẩm**, **currency**, hoặc một điều kiện nghiệp vụ khác.

Ngược lại, lỗi HTTP 503 tại bước thanh toán có thể do dependency RDS, API, ALB, hoặc hệ thống giả lập thanh toán. Synthetic xác định **điểm phát hiện**, rồi kỹ sư điều tra bằng logs/traces.

### 4.2. Xác định luồng ít rủi ro nhưng có giá trị

Ví dụ hành trình dành cho **môi trường test/staging**:

| Bước | Request/hành động | Assertion tối thiểu | Phần cần dọn dẹp |
| --- | --- | --- | --- |
| 1 | GET /api/health/ready | HTTP 200, status = UP | Không |
| 2 | GET /api/products/sample | HTTP 200, có productId, giá hợp lệ | Không |
| 3 | Đăng nhập tài khoản synthetic | HTTP 200, token/session hợp lệ | Logout/huỷ session |
| 4 | Thêm sản phẩm mẫu vào giỏ | Thành công, giỏ có đúng productId và số lượng | Xóa giỏ |
| 5 | Kiểm tra báo giá/checkout dry-run | Tổng tiền và currency đúng, kết quả hợp lệ | Hủy bản nháp nếu có |
| 6 | Xóa trạng thái thử | Trạng thái trở lại ban đầu | Xác nhận không còn dữ liệu rác |

Các API trên là **giao diện ví dụ do ứng dụng tự định nghĩa**, không phải endpoint tích hợp sẵn của Alibaba Cloud hay API phải triển khai nguyên xi.

Không chạy theo lịch thao tác **chuyển tiền, đặt đơn thật, gửi email khách, trừ kho, tạo hóa đơn** chỉ để kiểm tra. Nếu muốn xác thực tầng thanh toán, dùng **sandbox của nhà cung cấp** hoặc một tuyến dry-run được ứng dụng hỗ trợ và kiểm thử riêng.

### 4.3. Thiết kế assertion đủ mạnh

Với mỗi bước, xác định bốn nhóm kỳ vọng:

- **Protocol:** DNS/TCP/TLS thành công, HTTP status mong muốn.
- **Nội dung:** JSON path/trường nghiệp vụ đúng, nội dung không rỗng, phần tử giao diện tồn tại.
- **Thời gian:** tổng thời gian hoặc thời gian bước nhỏ hơn ngân sách do nhóm thiết kế.
- **Tính nhất quán:** thông tin từ bước trước được dùng đúng ở bước tiếp theo; không chấp nhận token/sản phẩm từ một lần chạy cũ.

Đối với UI, ưu tiên chọn locator **ổn định** theo thuộc tính chức năng (ví dụ role hoặc data-testid) hơn class CSS tự động sinh. Các phần tử hiển thị phụ thuộc animation, cá nhân hóa hoặc A/B test có thể khiến kịch bản dễ vỡ.

## 5. Tạo tác vụ synthetic trên Cloud Monitor 2.0

Alibaba Cloud có nhiều màn hình theo phiên bản. Với **Cloud Monitor 2.0**, tài liệu về Business Flow Detection hướng dẫn:

1. Mở **Cloud Monitor 2.0 Console**, chọn **workspace** và region phù hợp.
2. Vào **Application Center → Synthetics Insights**.
3. Chọn **Scheduled Probe Task → Create Task → Workflow Test**.
4. Đặt tên nhận diện, ví dụ **shop-staging-checkout-flow**; cấu hình chu kỳ kiểm tra và, nếu cần, khoảng thời gian tác vụ có hiệu lực.
5. Trong **Define Steps**, khai báo biến môi trường, thêm **Add Step** cho từng HTTP/dịch vụ hỗ trợ, tạo bước chờ khi nghiệp vụ thực sự cần. Chỉ rõ điều kiện xác nhận kết quả nếu giao diện và loại bước hỗ trợ.
6. Chọn **detection points**, kiểu IP và khu vực; tránh chọn toàn bộ khu vực ngay trong giai đoạn thử.
7. Hoàn tất tác vụ; mở kết quả các lần chạy để xem bước nào thất bại, thời điểm và điểm đo. Sau đó cấu hình quy tắc cảnh báo và người nhận phù hợp.

Tài liệu liệt kê chu kỳ như **15 giây, 1, 5, 15, 30 hoặc 60 phút** cho Workflow Test; quyền sử dụng, hỗ trợ region, loại điểm đo và hóa đơn cần xác nhận trên tài khoản thực tế. Tên menu có thể khác theo ngôn ngữ giao diện.

Đối với **kiểm tra một endpoint**, có thể dùng single-step site monitoring. Với **trang web nhiều tương tác**, kiểm tra tính năng browser/page performance trong khu vực Synthetic Monitoring hoặc Browser Tests phù hợp phiên bản. Nếu dự án còn dùng giao diện Cloud Monitor 1.0, lối vào thường là **Network Analysis and Monitoring → Site Monitoring** hoặc **Browser Tests**.

### 5.1. Truyền dữ liệu giữa các bước

Workflow Test hỗ trợ biến môi trường và trích xuất giá trị phản hồi từ một bước để dùng ở bước tiếp theo. Theo tài liệu, cú pháp tham chiếu biến là **{{$.variable_name}}**.

Ví dụ logic mong đợi:

~~~text
Bước 1: GET /api/products/sample
        Kiểm tra HTTP 200 và response.data.id khác rỗng
        Trích response.data.id -> biến productId

Bước 2: POST /api/synthetic/cart
        Body: { "productId": "{{$.productId}}", "quantity": 1 }
        Kiểm tra HTTP 200/201 và response.success = true
        Trích response.data.cartId -> biến cartId

Bước 3: GET /api/synthetic/cart/{{$.cartId}}
        Kiểm tra response.data.totalAmount > 0 và quantity = 1

Bước 4: DELETE /api/synthetic/cart/{{$.cartId}}
        Kiểm tra HTTP 200/204
~~~

Đây là **đặc tả mô tả hành trình**, không phải tệp JSON/YAML có thể nạp trực tiếp. Việc trích JSON, xác nhận trạng thái và kiểu HTTP request phải ánh xạ sang các trường cấu hình thực tế của từng bước trong console. Nếu bước hỏng giữa chừng, cần thêm cơ chế dọn dẹp ở backend theo TTL/idempotency; một bước DELETE ở cuối sẽ không chạy khi tác vụ đã dừng trước đó.

### 5.2. Biến môi trường và bí mật

- Phân tách **base URL**, **test product ID**, **user test** theo môi trường và region.
- Đưa mật khẩu/token vào mục **Encrypted Storage** nếu giao diện hỗ trợ; dùng tài khoản có phạm vi tối thiểu và có thể thu hồi.
- Không nhúng secret vào URL query string hoặc tài liệu chia sẻ; URL có thể xuất hiện trong log và lịch sử tác vụ.
- Với phiên đăng nhập có token ngắn hạn, trích token mới cho mỗi lần chạy; không tái dùng token đã hết hạn.

## 6. Kiểm tra trình duyệt và hành trình UI

HTTP kiểm tra API tốt nhưng không chắc phát hiện lỗi JavaScript, sai selector, ảnh sản phẩm không tải, nút bị che hoặc sự cố third-party script. **Browser test** chạy trong môi trường trình duyệt để kiểm tra kết quả hiển thị và thời gian tải tài nguyên.

Tài liệu **Cloud Monitor Browser Tests** mô tả tạo tác vụ tại **Network Analysis and Monitoring → Browser Tests**. Với chế độ ghi lại thao tác script trên PC, người dùng có thể ghi và thêm assertion, chẳng hạn “phần tử cần thiết tồn tại”. Tính năng **script recording** theo tài liệu chỉ dành cho **PC browser tests**; không suy đoán hỗ trợ tương đương trên mọi loại thiết bị và trình duyệt.

Một hành trình UI minh họa:

~~~mermaid
stateDiagram-v2
    [*] --> TrangChu
    TrangChu --> TimSanPham: Tìm "sách mẫu"
    TimSanPham --> ChiTiet: Mở sản phẩm
    ChiTiet --> GioHang: Bấm "Thêm vào giỏ"
    GioHang --> XacNhan: Kiểm tra sản phẩm và tổng tiền
    XacNhan --> [*]: Dọn dữ liệu test

    TrangChu --> ThatBai: Không tải được trang
    TimSanPham --> ThatBai: Không có sản phẩm
    ChiTiet --> ThatBai: Nút không hoạt động
    GioHang --> ThatBai: Sai số lượng / giá
~~~

**Ví dụ các assertion UI:**

- Trang catalogue xuất hiện tiêu đề và danh sách ít nhất một sản phẩm.
- Sau thao tác tìm kiếm, kết quả chứa tên/mã hàng thử được chuẩn bị trước.
- Sau khi bấm **Thêm vào giỏ**, bộ đếm giỏ tăng từ 0 lên 1 và tổng tiền không bằng 0.
- Chuyển tới bước xác nhận nhưng không gửi đơn thật; nếu có sandbox checkout thì kiểm tra trạng thái đặt hàng thử.
- Trong khoảng thời gian đã thỏa thuận, bước hoàn thành mà không có lỗi không mong đợi.

Lưu ý: cửa sổ cookie, CAPTCHA, WAF, anti-bot, giao diện A/B và quảng cáo bên thứ ba có thể làm kết quả thay đổi. Hãy phối hợp đội bảo mật để phân loại traffic synthetic, cấp quyền chính xác cho điểm đo được cho phép, hoặc tạo tuyến kiểm tra phù hợp, thay vì tắt lớp bảo vệ cho toàn bộ người dùng.

## 7. Chỉ số nên đo và cách đọc kết quả

| Chỉ số | Ý nghĩa | Ví dụ sử dụng |
| --- | --- | --- |
| Availability / success rate | Tỷ lệ lần chạy thỏa mọi assertion | Giám sát khả dụng ở từng khu vực |
| Response time | Thời gian phản hồi endpoint hoặc toàn bộ luồng | Phát hiện tăng độ trễ theo giờ |
| DNS lookup time | Thời gian phân giải tên | Khoanh vùng sự cố DNS |
| TCP connection time | Thời gian thiết lập kết nối | Nhận biết nghẽn mạng/kết nối |
| TLS handshake | Tình trạng hoặc chi phí bắt tay HTTPS | Phát hiện lỗi chứng chỉ/giao thức |
| HTTP status/error code | Mã phản hồi hoặc mã lỗi do hệ thống kiểm tra trả | Phân biệt lỗi 5xx, timeout và DNS |
| Step duration | Thời gian từng bước | Xác định nút thắt của luồng nghiệp vụ |
| Browser page metrics | Thời gian tải nội dung, lỗi tài nguyên, các mốc render nếu hỗ trợ | Phát hiện trang trắng, ảnh/script tải chậm |
| Region/network | Điểm đo và đường mạng | Phân biệt sự cố cục bộ với toàn cầu |

**Công thức minh họa** cho availability từ dữ liệu synthetic:

```text
availability (%) = (số lượt PASS / tổng số lượt có kết quả hợp lệ) × 100
```

Nếu 288 lượt được lên lịch, 285 lượt trả kết quả hợp lệ và 282 lượt PASS, cần nêu rõ mẫu số khi báo cáo:

- Trên **285 lượt có kết quả**: 282/285 ≈ **98,95%**.
- Trên **288 lượt dự kiến** (coi ba lần không có dữ liệu là không đạt): 282/288 ≈ **97,92%**.

Không có dữ liệu là một trạng thái cần điều tra: có thể do lịch bị tắt, điểm đo không chạy, mất quyền hay lỗi thu thập. Không tự chuyển “missing” thành “success”. Chính sách SLA/SLO phải quy định cách xử lý missing và bảo đảm không tùy tiện trộn số liệu từ các loại probe khác nhau.

### 7.1. Đọc lỗi theo từng lớp

| Tín hiệu | Giả thuyết ưu tiên | Nguồn kiểm tra tiếp |
| --- | --- | --- |
| DNS resolution fail | DNS record, resolver của điểm đo, phân giải theo khu vực | DNS configuration, các điểm đo khác |
| TCP timeout | Firewall/WAF, security group, kết nối, route, backend không nghe port | Mạng/VPC, ALB và kết quả TCP |
| TLS failure | Chứng chỉ hết hạn/không khớp, chain, protocol | Certificate Manager/TLS settings |
| HTTP 5xx | ALB/backend/app/dependency | Access log ALB, application log, ARMS traces |
| HTTP 200 nhưng assertion fail | Logic trả lỗi trong body, schema thay đổi, dữ liệu test không hợp lệ | API contract, dữ liệu test, log theo correlation ID |
| Một khu vực chậm, khu vực khác tốt | DNS/CDN/route/ISP theo địa lý | Kết quả phân vùng theo probe location |
| Browser fail, API probe pass | JS, HTML/CSS, tài nguyên tĩnh, script bên thứ ba | Browser test details, RUM, JS errors, SLS logs |

Mã lỗi do CloudMonitor probe phát sinh (ví dụ lỗi DNS, timeout, assertion) **không nhất thiết là HTTP status do máy chủ trả về**. Nếu DNS chưa phân giải được thì không có HTTP response để đọc. Trang “Error codes and status codes” của sản phẩm giúp phân biệt hai lớp mã.

## 8. Cảnh báo theo tác động và tránh nhiễu

Không nên gửi cảnh báo Critical cho một lần thất bại lẻ tẻ từ một điểm đo. Hãy thiết kế rule dựa trên **tính liên tục**, **mức độ ảnh hưởng** và **khả năng xử lý**.

Ví dụ chính sách vận hành tự định nghĩa:

| Mức | Điều kiện minh họa | Cách phản ứng |
| --- | --- | --- |
| Warning | 2 lần liên tiếp chậm trên một điểm đo trong 10 phút | Xem xu hướng và so với vùng khác |
| Critical | Checkout test fail 3 lần liên tiếp ở ít nhất 2 điểm đo | Điều tra ngay luồng mua hàng; đối chiếu RUM/log |
| Operational | Không có kết quả probe trong 15 phút khi đáng lẽ vẫn chạy | Kiểm tra scheduler, quyền và điểm đo |
| Informational | Lỗi thoáng qua 1 lần, tự hồi phục | Lưu để phân tích nhiễu, tránh paging |

Đây là **mẫu quy tắc**, không phải cấu hình mặc định của Alibaba Cloud; khả năng kết hợp điều kiện theo số điểm đo và khoảng thời gian phụ thuộc công cụ cảnh báo. Nếu console chỉ hỗ trợ mỗi rule trên một tập metric, có thể thực hiện gom nhóm hoặc tương quan qua hệ thống quản lý sự cố được hỗ trợ.

Khi tạo cảnh báo, bắt buộc xác nhận:

1. Rule liên kết đúng **task ID**, metric, region, phạm vi điểm đo và chu kỳ.
2. **Ngưỡng/độ bền điều kiện** được chọn phù hợp với tần suất kiểm tra; không thiết lập “3 lần liên tiếp trong 1 phút” nếu mỗi lần chạy cách nhau 15 phút.
3. Nhóm trực/người nhận thực sự được cấu hình và có khả năng nhận qua kênh đã chọn.
4. Có tiêu đề nêu **tác vụ, bước lỗi, vị trí điểm đo, thời điểm, tác động và runbook**.
5. Có logic xử lý hồi phục, trễ truyền dữ liệu, mute period và tình huống không có số liệu.
6. Có quy trình thử cảnh báo an toàn trên môi trường dev/test và xác minh lịch sử gửi.

**Runbook gợi ý:** “Synthetic checkout fail từ Singapore/Hong Kong: xác minh bản phát hành gần nhất, so sánh API health và browser, kiểm tra ALB backend health, trace checkout, log RDS, DNS/TLS và dữ liệu test; chỉ khởi động quy trình rollback khi có bằng chứng thay đổi gây lỗi.”

## 9. Một ca điều tra sự cố đầu cuối

**Bối cảnh:** Shop chạy trên ECS phía sau ALB, lưu session trong Redis và dữ liệu đơn hàng trong RDS. Dashboard CPU ECS chỉ khoảng 40%. Sau triển khai mới, kiểm tra endpoint **GET /** thành công ở cả ba điểm đo, nhưng hành trình “mở chi tiết sản phẩm → thêm giỏ” thất bại ở bước 2.

Các quan sát:

1. Synthetic API trả HTTP 200 cho trang chủ, nhưng bước **POST /cart/items** nhận body có **errorCode = SESSION_EXPIRED**.
2. Browser test thấy người thử bị trả về trang đăng nhập sau khi bấm Thêm vào giỏ. Kết quả xuất hiện tại nhiều khu vực, nên lỗi cục bộ DNS ít khả năng hơn.
3. ARMS trace cho request **POST /cart/items** dẫn tới mã lỗi xác thực/session; SLS application log cho thấy cookie domain bị đổi sau triển khai.
4. Đội vận hành sửa cấu hình cookie, kiểm tra thủ công bằng tài khoản test, sau đó quan sát hai đến ba lần chạy synthetic thành công liên tiếp.
5. Sau sự cố, nhóm thêm assertion cho **trạng thái phiên**, **giỏ hàng tăng số lượng** và cảnh báo riêng cho bước này.

Cách điều tra này minh họa một nguyên tắc quan trọng: **endpoint trả 200 không đủ để chứng minh người dùng hoàn thành hành trình**. Synthetic giúp bắt đầu điều tra từ triệu chứng khách hàng có thể gặp; kết luận nguyên nhân phải dựa trên thêm logs, traces và dấu hiệu thay đổi.

## 10. Dữ liệu kiểm thử, quyền truy cập và tính an toàn

Một bài synthetic nhiều bước **ghi dữ liệu** sẽ tự làm thay đổi trạng thái hệ thống. Nếu cứ 5 phút tạo một giỏ, đặt đơn hoặc gửi OTP, lưu lượng giám sát có thể gây tồn kho sai, dữ liệu rác, chi phí giao dịch và cảnh báo bất thường.

**Quy tắc thiết kế quan trọng:**

- **Tài khoản riêng:** Tạo user synthetic có scope tối thiểu, không có quyền quản trị, dữ liệu hư cấu và cơ chế xoay vòng secret.
- **Sandbox/dry-run:** Chạy thanh toán trên sandbox hoặc tuyến giả lập được backend chủ động hỗ trợ; không dùng thẻ hay tài khoản ngân hàng thật.
- **Idempotency:** Mỗi tác vụ có mã định danh; tác vụ có chạy lại do timeout cũng không tạo hai giao dịch.
- **Cleanup:** Dọn test order, cart và session sau kết thúc; thêm TTL dọn khi luồng thất bại giữa chừng.
- **Phân biệt dữ liệu:** Gắn nhãn synthetic vào request/log/trace, ví dụ header **X-Synthetic-Test: 1** do ứng dụng thiết kế; báo cáo KPI phải quy định có loại trừ traffic này hay không.
- **Không lộ bí mật:** Dùng encrypted variables/secret manager khi được hỗ trợ; tránh đặt token trong query string, screenshot hoặc nội dung cảnh báo.
- **Giới hạn tác động:** Đặt timeout, retry hợp lý; điểm đo không được vô tình tạo stress test, gửi email/SMS thật hoặc mở giao dịch trả phí.
- **Quản lý WAF:** Phối hợp đội an ninh mạng cho các IP điểm đo cần allowlist; tránh cấu hình cho phép rộng quá mức.
- **Tuân thủ quyền riêng tư:** Không đưa dữ liệu cá nhân vào test account; hạn chế log body của request chứa thông tin nhạy cảm.

### 10.1. Xử lý retry an toàn

Một request checkout đã được hệ thống xử lý thành công nhưng response bị mất có thể khiến probe chạy lại. Nếu thao tác không có **idempotency key**, có rủi ro tạo đơn trùng. Trong ứng dụng có hỗ trợ, có thể gắn khóa duy nhất cho mỗi chu kỳ kiểm thử:

~~~text
Idempotency-Key: synthetic-<test-run-id>
X-Synthetic-Test: 1
~~~

Đây là **quy ước do hệ thống ứng dụng tự triển khai**. Alibaba Cloud không tự làm cho mọi API POST trở nên idempotent chỉ vì có header này.

## 11. Kiểm soát số điểm đo và chi phí

Các lượt chạy tăng theo số tác vụ, số điểm đo và tần suất. Ước lượng sơ bộ khi mỗi điểm đo thực hiện một lần chạy ở mỗi chu kỳ:

~~~text
Lượt chạy/ngày ≈ số tác vụ × số điểm đo × (1.440 / chu kỳ tính theo phút)

Ví dụ:
1 workflow × 3 điểm đo × (1.440 / 5 phút)
= 864 lượt chạy/ngày
≈ 25.920 lượt chạy trong 30 ngày
~~~

**Chú ý:** Con số trên là **ước lượng số lần chạy logic**, không phải số đơn vị tính cước cuối cùng. Nhà cung cấp có thể tính khác theo loại probe, bước con, khu vực, gói/quota và thời điểm. Browser tests cũng thường có chi phí cao hơn một phép thử HTTP đơn. Cần kiểm tra giá và bảng sử dụng tài khoản trước khi mở rộng.

Một cấu hình ban đầu có thể là: **L0 mỗi 5 phút từ 2 khu vực**, **L1 mỗi 15 phút từ 1–2 khu vực**, **L2 mỗi 30 phút từ 1 khu vực**, sau đó thêm vị trí đo tại khu vực khách hàng chính và rút ngắn chu kỳ cho các hành trình thật sự quan trọng. Đây là gợi ý lập kế hoạch, cần điều chỉnh theo lưu lượng và cam kết dịch vụ.

### 11.1. Lưu ý phiên bản ARMS Synthetic Monitoring cũ

Tài liệu Alibaba Cloud nêu rõ: từ **ngày 01/06/2024**, **ARMS Synthetic Monitoring** ngừng cho **người dùng mới** kích hoạt mô hình trả phí theo lượt hoặc mua tài nguyên subscription; khách hàng đã kích hoạt vẫn có cơ chế sử dụng theo điều kiện của dịch vụ. Thông báo thay đổi khuyến nghị khách hàng mới dùng **Network Analysis and Monitoring của CloudMonitor**.

Trong khi đó, tài liệu **Cloud Monitor 2.0** hiện mô tả **Synthetic Monitoring/Synthetics Insights** cho kiểm tra chủ động. Khi triển khai mới, hãy xác minh **đúng sản phẩm, region, khả năng kích hoạt và gói tính phí trên tài khoản**, tránh đọc tên “Synthetic Monitoring” rồi mặc định có thể mở lại **ARMS Synthetic Monitoring legacy**. CloudMonitor 1.0/2.0 và ARMS legacy có thể có menu, quyền và hệ thống thông báo khác nhau.

## 12. Bài thực hành: thiết kế và kiểm chứng một journey

**Bối cảnh:** Hệ thống shop trên Alibaba Cloud có endpoint staging công khai qua HTTPS. Tài khoản được cấp quyền xem hoặc tạo tác vụ Synthetic Monitoring/Network Analysis and Monitoring, trong phạm vi môi trường test.

**Yêu cầu:** Thiết kế 2 loại kiểm tra cùng một ứng dụng: một phép thử HTTP để biết API hoạt động và một luồng nghiệp vụ đảm bảo giỏ hàng hoạt động.

### Phần A — Thiết kế trên giấy

1. Vẽ luồng **GET health → GET sản phẩm → đăng nhập test → thêm giỏ → kiểm tra tổng tiền → cleanup**.
2. Ghi điều kiện PASS/FAIL ở từng bước, gồm ít nhất một assertion dữ liệu nghiệp vụ.
3. Phân biệt dữ liệu có thể dùng chung với dữ liệu phải tạo mới mỗi lần chạy.
4. Lập kế hoạch cho mất kết nối giữa bước thêm giỏ và cleanup.
5. Chọn ít nhất hai điểm đo (nếu sản phẩm/tài khoản hỗ trợ), ví dụ vùng gần người dùng và một vùng bên ngoài; giải thích lý do chọn.

### Phần B — Cấu hình an toàn trên console

1. Kiểm tra tính sẵn có và giá **Cloud Monitor 2.0 → Application Center → Synthetics Insights** hoặc lối vào Network Analysis and Monitoring đang có trên tài khoản.
2. Tạo **single-step HTTP probe** cho endpoint staging; thêm assertion cả status và body khi tính năng hỗ trợ. Bắt đầu với chu kỳ ít gây tải.
3. Tạo **Workflow Test** với các bước không có tác dụng phụ (health + catalogue) để chứng minh truyền biến và assertion. Sau khi có backend test, mới thử giỏ hàng kèm cơ chế cleanup.
4. Xem lịch sử thực thi; lưu lại **timestamp, probe location, trạng thái từng bước, response time và loại lỗi**.
5. Cấu hình một cảnh báo Warning, người nhận thử và runbook. Thử điều kiện hỏng có kiểm soát bằng endpoint staging; xác minh cả kích hoạt và hồi phục.
6. Tắt hoặc xóa tác vụ học sau khi hoàn thành nếu không còn nhu cầu, để tránh tiếp tục tiêu thụ lượt chạy.

### Phần C — Báo cáo học tập

Báo cáo nên có một bảng ngắn:

| Hạng mục | Ví dụ kết quả |
| --- | --- |
| Hành trình | Health → Catalogue → Cart test → Cleanup |
| Số điểm đo và tần suất | 2 điểm; mỗi 15 phút (giả định) |
| Assertion chính | Status 200 và đúng productId, totalAmount > 0 |
| Trường hợp cố ý làm lỗi | Đổi productId test sang ID không tồn tại |
| Điều quan sát được | Bước catalogue/cart FAIL; ghi rõ response và thời điểm |
| Cách khắc phục | Sửa dữ liệu test, chạy lại, xác nhận PASS |
| Rủi ro còn lại | Không bao phủ thanh toán thật và tất cả trình duyệt |

**Tiêu chí đạt:** Người học giải thích được một endpoint khỏe nhưng hành trình hỏng; xây dựng được một kịch bản có assertion nghiệp vụ; biết đọc kết quả theo điểm đo; tính sơ bộ số lượt chạy; nêu được biện pháp bảo vệ dữ liệu và bí mật của phép thử.

## 13. Các lỗi thiết kế phổ biến

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ kiểm tra GET / | Bỏ sót login, giỏ, checkout hỏng | Thêm một workflow kiểm tra nghiệp vụ quan trọng |
| Chỉ kiểm HTTP 200 | Body chứa error nhưng vẫn PASS | Assertion theo JSON và trạng thái ứng dụng |
| Một điểm đo duy nhất | Bỏ sót lỗi theo vùng hoặc báo giả khi mạng điểm đo trục trặc | Dùng nhiều điểm đo đại diện khi cần |
| Cứ 1 phút đặt một đơn thật | Rác dữ liệu, chi phí, trừ kho và thông báo không mong muốn | Sandbox/dry-run, idempotency và cleanup |
| Retry không có khóa độc nhất | Tạo dữ liệu trùng khi mất phản hồi | Mã lần chạy và API hỗ trợ idempotency |
| Locator UI bám class CSS sinh động | Browser test vỡ dù hành trình thật không lỗi | Chọn locator ổn định; xem lại sau release |
| Gắn mật khẩu trong URL | Lộ secret qua log và lịch sử | Encrypted variables, quyền tối thiểu |
| Tần suất quá dày, nhiều vùng không cần thiết | Chi phí tăng, khó kiểm soát | Dự toán lượt chạy, chọn vùng theo người dùng |
| Đánh đồng synthetic với RUM | Kết luận sai về trải nghiệm người dùng thật | Kết hợp RUM, APM, logs khi điều tra |
| Không kiểm tra khả năng kích hoạt ARMS legacy | Kế hoạch không triển khai được với tài khoản mới | Kiểm tra sản phẩm Cloud Monitor hiện hành và điều kiện billing |

## 14. Câu hỏi tự kiểm tra

1. Tại sao giám sát CPU và HTTP health của ECS đều xanh nhưng khách vẫn không thêm được sản phẩm vào giỏ?
2. Khác biệt giữa **site monitoring HTTP**, **workflow test** và **browser test** là gì?
3. Nếu có 2 điểm đo, kiểm tra 1 tác vụ mỗi 10 phút, dự kiến bao nhiêu lượt chạy mỗi ngày?
4. Làm sao ngăn tác vụ kiểm tra lặp lại tạo nhiều đơn hàng hoặc email thật?
5. Tại sao phải ghi rõ bước nào thất bại, loại lỗi, thời điểm và vùng mạng của điểm đo?
6. Một lỗi chỉ xảy ra trên trình duyệt Safari của khách hàng thật có nhất thiết bị synthetic chạy Chrome phát hiện không?
7. Khi tác vụ không có kết quả ở một chu kỳ, vì sao không nên ghi đó là PASS?
8. Vì sao người dùng mới phải phân biệt dịch vụ ARMS Synthetic Monitoring legacy với Cloud Monitor 2.0 Synthetic Monitoring?

**Gợi ý:** (1) Health chỉ đo một phần hệ thống, cần assertion nghiệp vụ. (2) Request đơn, chuỗi request phụ thuộc nhau, và kiểm tra UI bằng browser. (3) 2 × 1.440/10 = **288 lượt chạy/ngày**. (4) Dùng staging/sandbox, dry-run, idempotency, cleanup. (5) Để khoanh vùng lỗi và đối chiếu log/trace. (6) Không; mức bao phủ theo trình duyệt/cấu hình. (7) Thiếu dữ liệu cần điều tra riêng. (8) Vì chính sách kích hoạt và hệ thống sản phẩm khác nhau.

## 15. Tài liệu tham khảo chính thức

Các tài liệu dưới đây từ **Alibaba Cloud Documentation Center**. Một số trang hiển thị đường dẫn CloudMonitor 1.0 và 2.0 song song; khi áp dụng thực tế cần đối chiếu phiên bản console, region và quyền tài khoản:

1. [Cloud Monitor 2.0 — Site monitoring](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/site-monitoring/) — ba loại kiểm tra: availability, business flow và page performance.
2. [Cloud Monitor 2.0 — Business Flow Detection](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/business-process-probing) — tạo Workflow Test, biến môi trường và chọn detection points.
3. [Cloud Monitor 2.0 — Synthetic Monitoring](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/synthetic-monitoring/) — tổng quan tính năng trong Cloud Monitor 2.0.
4. [Cloud Monitor — Public PC-based site monitoring](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/create-a-site-monitoring-task) — HTTP(S) single-step, tần suất, thông báo và điểm đo.
5. [Cloud Monitor — Assert business logic using script recording](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/create-a-browser-detection-task) — Browser Tests và xác nhận phần tử UI.
6. [Cloud Monitor — Site monitoring error codes and status codes](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/error-codes-and-status-codes) — phân biệt mã probe và HTTP response.
7. [What is Cloud Monitor 2.0](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/what-is-cloud-monitor-2-0) — quan sát thống nhất metrics, logs, traces, events.
8. [ARMS — Discontinuation of Synthetic Monitoring Activation](https://www.alibabacloud.com/help/en/arms/product-overview/new-users-stop-opening-cloud-dial-test-announcement) — thay đổi đối với người dùng mới từ 01/06/2024.
9. [Cloud Monitor — Billing overview](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/product-overview/billing-overview) — các phạm vi chi phí của Network Analysis and Monitoring và Cloud Monitor.

---

**Ghi nhớ:** Synthetic monitoring đo khả năng **hoàn thành một tác vụ quan trọng từ góc nhìn người truy cập mô phỏng**, trong khi RUM và APM/logs bổ sung bằng chứng từ người dùng thật và dịch vụ phía sau. Giá trị của một phép thử đến từ **assertion đúng, phạm vi đại diện, cảnh báo dẫn tới hành động và dữ liệu test an toàn**.
