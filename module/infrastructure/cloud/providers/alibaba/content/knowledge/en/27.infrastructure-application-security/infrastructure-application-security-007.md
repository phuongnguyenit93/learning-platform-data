# Anti-DDoS và chuẩn bị phương án ứng phó tấn công

> **Chương:** Bảo vệ hạ tầng và ứng dụng  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh học tập:** Thiết kế, triển khai và vận hành ứng dụng trên Alibaba Cloud với VPC, ECS, ALB/SLB, OSS, RDS, container, mạng và dịch vụ giám sát; ưu tiên bảo mật, khả năng mở rộng và kiểm soát chi phí.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện khác biệt giữa DDoS tầng mạng, tầng vận chuyển và tầng ứng dụng; phân biệt tấn công với tăng trưởng lưu lượng hợp lệ hoặc lỗi vận hành.
2. Giải thích cơ chế **traffic scrubbing**, **blackhole filtering** và giới hạn của biện pháp chống DDoS.
3. So sánh **Anti-DDoS Basic**, **Anti-DDoS Native** và **Anti-DDoS Proxy** của Alibaba Cloud, đồng thời xác định vai trò bổ trợ của **WAF**, **CloudMonitor** và **SLS**.
4. Thiết kế đường truy cập bảo vệ ứng dụng công khai và bảo vệ máy chủ gốc trước truy cập vòng qua lớp lọc.
5. Xây dựng bộ chỉ số phát hiện bất thường, cảnh báo, phân cấp sự cố, trách nhiệm và quy trình ứng phó trước, trong, sau tấn công.
6. Thực hành một **tabletop exercise** và xác minh cấu hình phòng thủ mà không tạo lưu lượng tấn công thật.

**Tình huống xuyên suốt:** Một cửa hàng trực tuyến triển khai Spring Boot trên ECS hoặc ACK, đặt sau Application Load Balancer (ALB). Cơ sở dữ liệu nằm trên ApsaraDB RDS, ảnh sản phẩm trên OSS. Website có chương trình khuyến mãi và cần hoạt động liên tục. Trong thời gian cao điểm, độ trễ tăng và một số khách không mở được trang; đội vận hành phải xác định đó là tấn công DDoS, lưu lượng hợp lệ, hay lỗi ứng dụng, rồi xử lý mà không gây thêm gián đoạn.

## 2. DDoS gây ảnh hưởng thế nào?

**Distributed Denial of Service (DDoS)** là nỗ lực làm giảm hoặc mất khả năng phục vụ bằng cách tạo lưu lượng hoặc yêu cầu bất thường từ nhiều nguồn. Mục tiêu có thể là **băng thông công khai**, **năng lực xử lý gói/kết nối**, hoặc **năng lực xử lý request ứng dụng**.

### 2.1. Các lớp tấn công thường gặp

| Nhóm | Tài nguyên dễ bị ảnh hưởng | Tín hiệu quan sát | Hướng phòng thủ |
| --- | --- | --- | --- |
| **Volumetric / L3** | Đường truyền, năng lực tiếp nhận lưu lượng | Băng thông vào tăng mạnh theo bps; mất gói, timeout | DDoS scrubbing phía nhà cung cấp, năng lực mạng bảo vệ |
| **Transport / L4** | TCP handshake, bảng kết nối, năng lực xử lý gói | pps, số kết nối, reset/timeout tăng | Anti-DDoS ở lớp mạng/vận chuyển; cấu hình dịch vụ phù hợp |
| **HTTP(S) flood / L7 (CC)** | Thread pool, CPU ứng dụng, DB pool, API đắt tài nguyên | RPS tăng, p95/p99 latency và HTTP 5xx tăng; đôi khi bps không cao | Anti-DDoS Proxy cho CC, WAF, rate limiting, bảo vệ endpoint |
| **Lạm dụng nghiệp vụ** | Đăng nhập, tìm kiếm, tạo đơn, OTP | Một endpoint bất thường, nhiều hành động thất bại hoặc tiêu tốn tài nguyên | Xác thực, quota ứng dụng, chống tự động hóa, WAF/rate limit có ngữ cảnh |

Những nhóm trên có thể kết hợp trong cùng một sự cố. Thuật ngữ **CC attack** thường được Alibaba Cloud dùng cho lượng HTTP(S) request lớn làm cạn tài nguyên ứng dụng. Không phải mọi đợt CPU cao hay lưu lượng tăng là DDoS.

### 2.2. DDoS, flash crowd và lỗi triển khai khác nhau ra sao?

- **Flash crowd hợp lệ:** chiến dịch sale hoặc phát sóng làm người thật truy cập tăng. Nhiều request là hợp lệ và có thể dẫn tới mua hàng.
- **DDoS:** đặc tính lưu lượng, nguồn truy cập, tỷ lệ thành công hoặc dấu hiệu nhận diện từ dịch vụ chống DDoS chỉ ra hoạt động gây cạn kiệt tài nguyên.
- **Lỗi ứng dụng:** sau triển khai, một truy vấn DB chậm hoặc memory leak làm tỷ lệ lỗi tăng dù lưu lượng không đổi.
- **Sự cố mạng/tuyến truy cập:** DNS, chứng chỉ TLS, upstream hoặc định tuyến khiến khách mất truy cập trong khi origin vẫn khỏe.

Chỉ số **bps (bit/giây)**, **pps (gói/giây)** và **rps/qps (request/query/giây)** không tương đương. Một đợt L7 có thể tạo lượng bps nhỏ nhưng nhiều request tốn chi phí phía backend. Một cuộc tấn công tầng mạng lớn có thể khiến request không chạm tới ứng dụng nên **log ứng dụng lại ít hơn bình thường**.

## 3. Các lớp chống DDoS trên Alibaba Cloud

Alibaba Cloud có ba nhóm dịch vụ cần phân biệt khi lập kiến trúc bảo vệ:

| Sản phẩm | Cách đưa lưu lượng qua bảo vệ | Mục tiêu chính | Phù hợp khi |
| --- | --- | --- | --- |
| **Anti-DDoS Basic** | Tự áp dụng cho một số tài nguyên cloud có public IP được hỗ trợ | Chống DDoS mạng/vận chuyển cơ bản; lọc lưu lượng trong khả năng cho phép | Ứng dụng thử nghiệm hoặc dịch vụ chấp nhận mức gián đoạn nhất định |
| **Anti-DDoS Native** (tài liệu cũ có thể gọi Anti-DDoS Origin) | Liên kết trực tiếp tài nguyên IP công khai vào gói bảo vệ, nhìn chung không cần thay IP ứng dụng | Tăng khả năng chống các đợt DDoS L3/L4 trực tiếp trên tài nguyên Alibaba Cloud | Cần giữ kiến trúc/IP, muốn tăng năng lực bảo vệ mạng |
| **Anti-DDoS Proxy** (tên cũ Anti-DDoS Pro/Premium) | Đưa lưu lượng qua proxy/scrubbing center; website thường trỏ DNS tới CNAME do dịch vụ cung cấp | Bảo vệ chuyên sâu L3/L4, HTTP(S) CC/L7, có thể che IP máy chủ gốc | Website/API quan trọng, nguy cơ tấn công lớn hoặc đa lớp |

**Anti-DDoS Basic** theo tài liệu cập nhật tháng 10/2026 cung cấp miễn phí **500 Mbit/s đến 5 Gbit/s** cho một số dịch vụ được hỗ trợ. Con số cụ thể phụ thuộc vùng, loại và cấu hình tài nguyên; **không phải cam kết 5 Gbit/s cho mọi EIP hay ECS**. Dịch vụ được kích hoạt mặc định cho tài nguyên đủ điều kiện; không yêu cầu mua gói riêng. Basic **không bảo vệ chuyên sâu HTTP flood/CC tầng ứng dụng**.

**Anti-DDoS Native** là lựa chọn nâng khả năng chống đỡ trực tiếp trên các public IP đủ điều kiện mà không cần chuyển toàn bộ DNS sang proxy. Giới hạn thực tế, vùng hỗ trợ, loại đối tượng, phiên bản và phí gói cần xác nhận khi mua.

**Anti-DDoS Proxy** dùng lớp tiếp nhận và lọc lưu lượng phía trước origin. Với website, dịch vụ có thể cung cấp **CNAME** để chuyển hướng qua mạng lọc; các cấu hình giao thức, tên miền, cổng, TLS và **back-to-origin** phải khớp ứng dụng. Lớp này giúp che origin IP **chỉ khi máy chủ gốc không còn đường truy cập công khai vòng qua proxy**.

### 3.1. Những dịch vụ bổ trợ nhưng không thay thế chống DDoS

- **Web Application Firewall (WAF):** xử lý mối đe dọa HTTP(S), quy tắc ứng dụng, kiểm soát request và một số hình thức tấn công L7. WAF không có nhiệm vụ hấp thụ mọi đợt flood băng thông lớn.
- **ALB/SLB:** phân phối lưu lượng giữa backend, health check và nâng khả năng phục vụ; không thay thế năng lực lọc DDoS chuyên dụng.
- **ECS Security Group và VPC ACL:** giới hạn nguồn/cổng được phép kết nối, bảo vệ origin và luồng nội bộ; bộ lọc ở máy hoặc VPC không cứu được đường truyền đã bị ngập trước khi gói tới.
- **CloudMonitor:** quan sát CPU, kết nối, lưu lượng, độ trễ và cảnh báo tài nguyên.
- **Simple Log Service (SLS):** tập trung access logs, WAF logs, log ALB và ứng dụng để điều tra mẫu request.
- **ARMS / Synthetic Monitoring:** đánh giá trải nghiệm người dùng và khả dụng bên ngoài, giúp xác định liệu dịch vụ có thực sự bị gián đoạn.

**Lựa chọn xuất phát từ tài sản và rủi ro**, không chỉ dựa trên con số băng thông bảo vệ được quảng bá.

## 4. Cơ chế lọc lưu lượng và blackhole

### 4.1. Traffic scrubbing

Khi phát hiện lưu lượng bất thường đạt điều kiện bảo vệ, hệ thống **phân loại và loại bỏ lưu lượng tấn công**, sau đó chuyển phần hợp lệ tới dịch vụ.

~~~mermaid
flowchart LR
    A["Internet: truy cập hợp lệ và tấn công"] --> B["Tầng phát hiện / scrubbing"]
    B --> C["Lưu lượng được đánh giá hợp lệ"]
    C --> D["EIP / ALB / origin"]
    B --> E["Gói bị loại bỏ"]
    D --> F["ECS / ACK / ứng dụng"]
~~~

Ở Anti-DDoS Basic, điều kiện lọc có thể dựa trên ngưỡng **bps/pps** và cơ chế đánh giá bất thường. **Scrubbing threshold** (ngưỡng kích hoạt lọc) khác **blackhole threshold** (ngưỡng kích hoạt chặn toàn bộ truy cập tới IP). Chỉnh ngưỡng lọc không có nghĩa tự động nâng mức bảo vệ tối đa.

### 4.2. Blackhole filtering

Khi đợt tấn công vượt khả năng bảo vệ áp dụng cho tài nguyên, Alibaba Cloud có thể **blackhole** public IP: chặn **toàn bộ lưu lượng Internet đi vào IP**, bao gồm cả truy cập hợp lệ, nhằm bảo vệ sự ổn định của mạng. Website có thể mất truy cập dù ECS bên trong vẫn đang chạy.

Điểm cần nhớ:

1. Đó là **biện pháp bảo vệ khẩn cấp phía mạng**, không phải tình trạng CPU ECS quá cao.
2. Thời gian, điều kiện gỡ và khả năng yêu cầu gỡ sớm phụ thuộc **sản phẩm/gói**. Với **Basic chỉ có bảo vệ miễn phí**, tài liệu Alibaba Cloud cho biết không thể chủ động gỡ blackhole thủ công; hệ thống tự gỡ theo chính sách.
3. Khi kiểm tra sự cố, xem trạng thái **scrubbing/blackhole trong Traffic Security console** và tài nguyên/region chính xác. Không phỏng đoán dựa trên ping.
4. Không cố lách cơ chế blackhole bằng cách liên tục thay hoặc gỡ/lắp EIP, xoay IP, tạo IP pool hoặc chuyển lưu lượng sang các dịch vụ không được thiết kế làm lớp chống DDoS.

Nếu bảo vệ hiện tại thường xuyên không đủ, cần **nâng thiết kế bảo vệ trước lần tấn công tiếp theo**, chẳng hạn gói Native/Proxy phù hợp, thay vì trông chờ tăng quy mô ECS để hấp thụ mọi luồng tấn công.

## 5. Thiết kế kiến trúc bảo vệ website

Một đường đi minh họa cho website bán hàng cần chống DDoS đa lớp:

~~~mermaid
flowchart TB
    U["Người dùng Internet"] --> DNS["DNS: shop.example.com"]
    DNS --> P["Anti-DDoS Proxy: lọc L3/L4 và CC"]
    P --> W["WAF: quy tắc HTTP(S), nếu triển khai"]
    W --> L["ALB công khai / điểm vào origin"]
    L --> E1["ECS / ACK ứng dụng A"]
    L --> E2["ECS / ACK ứng dụng B"]
    E1 --> R["RDS trong mạng riêng"]
    E2 --> R
    E1 --> O["OSS bằng quyền và endpoint phù hợp"]
    E2 --> O
    P --> M["Traffic Security: sự kiện và số liệu tấn công"]
    L --> C["CloudMonitor + logs + APM"]
    E1 --> C
    E2 --> C
~~~

Đây là **sơ đồ khái niệm**. Vị trí WAF/CDN và cách kết nối proxy với WAF/ALB phụ thuộc các chế độ tích hợp, vùng, giao thức và thứ tự onboarding được sản phẩm hỗ trợ; không coi mũi tên là hướng dẫn cấu hình cố định cho mọi tổ hợp.

### 5.1. Bảo vệ IP của máy chủ gốc

Khi dùng proxy mà origin vẫn nhận kết nối Internet trực tiếp từ mọi nguồn, đối tượng tấn công có thể bỏ qua lớp lọc bằng cách truy cập **origin IP**. Vì vậy cần:

- Ghi rõ public IP nào thực sự đóng vai trò **origin** (ALB/SLB/EIP/ECS), host/domain nào thuộc phạm vi bảo vệ.
- Lấy **back-to-origin CIDR blocks** từ đúng instance Anti-DDoS Proxy trong console.
- Cho phép những dải IP này truy cập các cổng back-to-origin cần thiết trong **Security Group, ALB ACL, firewall** hoặc lớp tương ứng theo kiến trúc.
- Khi đường proxy đã được xác nhận, hạn chế truy cập trực tiếp từ các nguồn không có trong danh sách được phép. Duy trì đường quản trị qua VPN/bastion và các health check được ủy quyền.
- Kiểm tra hệ thống không vô tình lộ origin IP qua DNS record cũ, subdomain không bảo vệ, trang thông tin cấu hình hoặc endpoint phụ.

**Quan trọng:** Chặn nhầm các IP back-to-origin có thể gây HTTP 502/504 hoặc mất truy cập ngay sau chuyển DNS. Ngược lại, chỉ thêm IP proxy vào allowlist nhưng vẫn cho phép mọi IP khác chưa phải là chính sách chống vòng qua hoàn chỉnh.

### 5.2. Những luồng khác cũng cần đánh giá

- **API dùng mobile app:** xác định hostname và tất cả cổng/protocol; không chỉ bảo vệ trang chủ.
- **Đăng nhập và checkout:** lưu ý endpoint tiêu thụ tài nguyên, các dịch vụ xác thực hoặc CAPTCHA có thể bị tăng tải.
- **OSS:** khóa truy cập theo đúng chính sách, cân nhắc CDN/ESA cho nội dung tĩnh khi phù hợp; không dùng OSS/CDN làm công cụ “chống hộ” tấn công volumetric vào origin.
- **RDS:** giữ trong mạng riêng, chỉ cho phép nguồn ứng dụng cần thiết; cơ sở dữ liệu không nên có public exposure không cần thiết.
- **ACK ingress:** nếu dùng container, kiểm tra cách ingress/service được công bố qua SLB/ALB và mọi IP công khai liên quan.

## 6. Chọn giải pháp theo tình huống thực tế

| Tình huống | Lựa chọn xuất phát | Điều cần xác nhận |
| --- | --- | --- |
| Website nội bộ thử nghiệm, chỉ một ECS public IP | Anti-DDoS Basic mặc định và hạn chế phơi bày cổng | IP có được Basic hỗ trợ, ngưỡng theo vùng/spec và mức gián đoạn chấp nhận |
| API chạy trên ALB, cần giữ DNS/IP hiện tại | Đánh giá Anti-DDoS Native phù hợp với public asset | Mức bảo vệ gói, đối tượng hỗ trợ, phí và blackhole threshold |
| Website thường gặp L3/L4 flood kèm HTTP(S) CC | Anti-DDoS Proxy, phối hợp WAF/rate limit | Bảo vệ giao thức/CC, phí clean bandwidth, region, DNS và bảo vệ origin |
| Nhiều dịch vụ trên nhiều public IP | Kiểm kê asset và khả năng chia sẻ gói Native/Proxy | Giới hạn số IP, độ ưu tiên, quy tắc áp dụng và thống kê chi phí |
| Phụ thuộc truy cập xuyên biên giới hoặc đa khu vực | Đánh giá đúng gói Proxy/khu vực điểm lọc và độ trễ | Quy định kết nối, nguồn lưu lượng, tuyến về origin, thử nghiệm người dùng thật |

Không khẳng định dịch vụ “chống được mọi cuộc tấn công”: công suất thực tế, cơ chế ưu tiên lưu lượng hợp lệ, giới hạn **clean bandwidth** và loại ứng dụng đều ảnh hưởng kết quả.

## 7. Chuẩn bị trước tấn công: hồ sơ tài sản và đường cơ sở

Đội vận hành nên có một trang hồ sơ **cho mỗi ứng dụng quan trọng**, cập nhật khi có thay đổi kiến trúc:

| Trường | Ví dụ thông tin cần lưu |
| --- | --- |
| Ứng dụng/chủ sở hữu | checkout-prod; team payment; người trực chính/phụ |
| Phạm vi public | shop.example.com, api.example.com, ALB/EIP liên quan |
| Region, tài khoản, resource ID | Region của ALB, instance, subscription chống DDoS |
| Bảo vệ đang có | Basic, Native hoặc Proxy; WAF; chế độ và phạm vi áp dụng |
| Phụ thuộc | ECS/ACK, RDS, Redis, OSS, cổng và giao thức |
| Ngưỡng và năng lực | Ngưỡng scrubbing/blackhole được **xác minh từ console**; baseline bps/pps/rps |
| Điểm quan sát | Traffic Security console, CloudMonitor, ALB access log, SLS, ARMS, synthetic probe |
| Liên hệ | On-call vận hành, security, owner sản phẩm, đầu mối hỗ trợ Alibaba Cloud |
| Biện pháp dự phòng | Cấu hình DNS đã kiểm thử, khả năng mở rộng backend, runbook rollback |
| Mục tiêu dịch vụ | SLO/SLA, MTTD/MTTR mục tiêu, cách ưu tiên tính năng cần duy trì |

### 7.1. Lập baseline tải bình thường

Theo dõi **ít nhất các chu kỳ thường ngày và sự kiện cao điểm**. Ghi riêng ngày thường, khuyến mãi và batch job. Một bộ baseline có ích gồm:

- **Bps/Pps inbound** của public IP, ALB/SLB/EIP, ở thời gian và chu kỳ rõ ràng.
- **Request per second** và tỷ lệ HTTP 4xx/5xx tại ALB/WAF/ứng dụng.
- **p95/p99 latency**, lỗi đăng nhập/checkout, tỷ lệ thành công giao dịch.
- **Kết nối active/new**, thông tin backend healthy/unhealthy, CPU và pool kết nối DB.
- **Khả dụng từ bên ngoài** qua synthetic probes hoặc site monitoring nhiều điểm đo.
- Dữ liệu sự kiện **scrubbing/blackhole/CC** và thay đổi cấu hình gần nhất.

Một tăng trưởng bps gấp 3 trong chương trình sale có thể là hợp lệ; nhận diện chính xác đòi hỏi thêm tín hiệu về **khả dụng, nguồn lưu lượng, phân bố request và hành vi nghiệp vụ**.

### 7.2. Chuẩn bị khả năng triển khai khi khẩn cấp

Nếu dự kiến dùng **Anti-DDoS Proxy** nhưng chưa triển khai, chỉ mua gói trong lúc mạng đã bị tấn công có thể gây chậm xử lý bởi thời gian mua, cấp instance, xác thực domain, cấu hình cert, firewall và chuyển DNS. Với ứng dụng quan trọng, nên chuẩn bị trước:

1. Quyền RAM cần để xem sự kiện, điều chỉnh chính sách, thay DNS và mở ticket hỗ trợ.
2. Thông tin hợp đồng/gói và đầu mối hỗ trợ, hạn mức chi phí được phép sử dụng.
3. Bản ghi DNS và **TTL** hiện tại; kế hoạch chuyển dịch và kế hoạch quay lại cấu hình cũ.
4. Chứng chỉ TLS, cổng, hostname, địa chỉ origin, CIDR back-to-origin và cơ chế health check.
5. Môi trường thử nghiệm để xác minh **forwarding**, cookie/session và chuỗi IP client trước khi chuyển traffic thật.
6. Mẫu thông báo sự cố và người phê duyệt thay đổi, tránh nhiều người cùng sửa DNS/Security Group.

## 8. Quy trình đưa website qua Anti-DDoS Proxy

Các bước chuẩn bị và chuyển tiếp được Alibaba Cloud khuyến nghị như sau; **tên menu có thể đổi theo phiên bản console**:

1. **Chọn gói và region phù hợp.** Xác nhận website/giao thức, vùng phục vụ, capacity, clean bandwidth, phí và giới hạn rule.
2. Vào **Anti-DDoS Proxy console → Onboarding → Website Config**, thêm domain và các thông số **server protocol/port, TLS, origin address** theo kiến trúc.
3. Lấy **back-to-origin CIDR blocks** do instance cung cấp. Cho phép các dải này ở origin/ALB firewall hoặc Security Group trước khi chuyển traffic.
4. Kiểm tra cơ chế **HTTPS giữa client → Proxy** và **Proxy → Origin**. Đảm bảo certificate/host header đúng, không vô tình chuyển về HTTP ở đoạn yêu cầu TLS.
5. **Xác minh forwarding cục bộ trước khi đổi DNS** bằng phương pháp được tài liệu hỗ trợ (hosts file hoặc kiểm tra qua endpoint proxy). Kiểm thử trang chủ, login, API, cookie, redirect, tải tệp và health check.
6. Khi đã PASS, chuyển bản ghi DNS của domain sang **CNAME do Proxy cung cấp** (cách ưu tiên với website) hoặc phương pháp A record nếu yêu cầu cụ thể. Kiểm tra phân giải DNS từ nhiều mạng/vùng và khả năng phục vụ sau chuyển.
7. Bảo vệ origin khỏi truy cập trực tiếp và giám sát tỷ lệ lỗi **502/504**, 5xx, latency, log Proxy/WAF và alert trong giờ đầu.
8. Ghi lại bản ghi cũ, thời điểm thay đổi, kiểm thử đã thực hiện, người duyệt và hướng rollback đã xác minh.

**Cảnh báo cấu hình:** Nếu cấu hình back-to-origin sai IP, port, protocol, host hoặc firewall, người dùng có thể bị HTTP 502/504 dù không có tấn công. Khi hồi phục sự cố cấu hình, không bỏ qua kiểm thử HTTPS và quyền truy cập origin.

**Khi dùng Native:** Luồng cấu hình khác Proxy. Cần mua/khởi tạo instance phù hợp, **thêm public asset cần bảo vệ** và kiểm tra trạng thái áp dụng, thay vì thay CNAME theo quy trình của Proxy.

## 9. Thiết lập quan sát và cảnh báo DDoS

### 9.1. Những tín hiệu cần có trên dashboard

| Nguồn | Tín hiệu | Câu hỏi hỗ trợ trả lời |
| --- | --- | --- |
| **Traffic Security / Anti-DDoS** | Traffic peak, attack type, scrubbing và blackhole event | Mạng có đang phát hiện, lọc hoặc chặn tấn công không? |
| **CloudMonitor** | EIP/ALB traffic bps/pps, kết nối, CPU ECS, tài nguyên DB | Tài nguyên nào có dấu hiệu quá tải? |
| **ALB/WAF access logs** | RPS, HTTP status, path, user agent, kết quả rule nếu có | Endpoint nào tạo tải; có quy luật bất thường? |
| **SLS / application logs** | Lỗi, timeout, số request từ backend và dependency | Hành vi backend thay đổi ra sao? |
| **ARMS/APM** | p95/p99 latency, trace, dependency chậm | Khâu nào khiến request hợp lệ chậm? |
| **Synthetic monitoring** | HTTP availability và hành trình mua hàng | Người dùng có vào website/checkout được không? |

Traffic Security console có **Event Center** cho sự kiện liên quan tấn công. Theo tài liệu, Anti-DDoS Native có thể gửi cảnh báo qua **Message Center, CloudMonitor hoặc SLS** tùy phạm vi và cách cấu hình; Basic có các phương thức liên hệ khác. Phải kiểm tra **mục Alert Contacts/Message Center** và đường gửi của tài khoản thực tế, không giả định tất cả sự kiện sẽ tự đến người trực.

### 9.2. Thiết kế cảnh báo ít nhiễu

Không chỉ tạo rule “bps > X”: một quy tắc hiệu quả nên có **tác động người dùng**, **tín hiệu an ninh**, **độ bền điều kiện**, **đường thông báo** và **runbook**.

| Cấp độ | Điều kiện minh họa, do nhóm vận hành chọn | Hành động |
| --- | --- | --- |
| Notice | Bps/pps cao hơn baseline theo mùa, chưa có tác động | Kiểm tra chiến dịch và xu hướng |
| Warning | Có sự kiện scrubbing và p95 latency tăng nhiều chu kỳ | Mở điều tra, kiểm tra health theo vùng |
| Critical | Blackhole event hoặc truy cập thật/synthetic thất bại diện rộng | Kích hoạt quy trình ứng phó, phân công incident commander |
| Critical L7 | CC/HTTP flood nghi vấn, checkout error rate tăng rõ | Kiểm tra Proxy/WAF rule và backend, ưu tiên giữ luồng thanh toán |
| Observability gap | Dữ liệu giám sát hoặc alert delivery ngừng khi hệ thống đang phục vụ | Kiểm tra pipeline số liệu, quyền, route thông báo |

Đây là **chính sách minh họa**, không phải threshold được Alibaba Cloud khuyến nghị cho mọi hệ thống. Cần kiểm tra xem sản phẩm cảnh báo hỗ trợ điều kiện tổ hợp hay phải dùng hệ thống tương quan riêng. Cấu hình **no-data handling** rõ ràng: biểu đồ trống không có nghĩa là tấn công đã hết.

### 9.3. Trước khi coi cảnh báo sẵn sàng

- Xác nhận phạm vi **đúng IP, region, domain và instance**.
- Có **primary/backup on-call**, kiểm tra ít nhất một kênh đến được người thật.
- Mô tả cảnh báo ghi **tác động, đường dẫn dashboard, người chịu trách nhiệm và runbook**.
- Điều kiện cảnh báo tách được **đột biến ngắn** với **sự cố kéo dài**.
- Có cách xác nhận hồi phục, tránh đóng sự cố chỉ vì lưu lượng tấn công giảm.
- Kiểm tra khoản mục phí có thể phát sinh khi bật log hoặc dùng gói chống DDoS cao cấp.

## 10. Playbook ứng phó tấn công DDoS

Quy trình gồm các pha **chuẩn bị → xác minh → giảm thiểu → truyền thông → hồi phục → cải tiến**. Vai trò có thể do cùng một người kiêm nhiệm ở đội nhỏ, nhưng trách nhiệm vẫn cần rõ.

~~~mermaid
flowchart TD
    A["Alert: bất thường mạng hoặc lỗi người dùng"] --> B{"Có tác động tới dịch vụ?"}
    B -->|"Chưa xác định"| C["Đối chiếu Traffic Security / CloudMonitor / synthetic"]
    C --> B
    B -->|"Có"| D["Mở incident, xác định mức độ và phạm vi"]
    D --> E{"Scrubbing / blackhole / L7 flood?"}
    E -->|"L3/L4"| F["Kiểm tra gói Anti-DDoS và trạng thái blackhole"]
    E -->|"L7"| G["Đối chiếu Proxy/WAF/ALB và endpoint bị nhắm"]
    E -->|"Không rõ"| H["Xem sự kiện, log, bản phát hành và lưu lượng sale"]
    F --> I["Thay đổi phòng thủ được cho phép, liên hệ hỗ trợ khi cần"]
    G --> I
    H --> I
    I --> J["Xác nhận truy cập hợp lệ hồi phục"]
    J --> K["Theo dõi ổn định, cập nhật incident và postmortem"]
~~~

### Pha 0 — Kích hoạt và phân công

**Điều kiện kích hoạt ví dụ:** Có blackhole, truy cập công khai mất diện rộng, hoặc sự kiện tấn công đi cùng tăng mạnh error rate/latency của luồng quan trọng.

- **Incident commander:** điều phối quyết định, ghi thời điểm và đầu mối liên hệ.
- **Security/on-call:** phân tích sự kiện, xác nhận vùng/IP và chính sách chống DDoS.
- **Platform/SRE:** kiểm tra ALB, ECS/ACK, EIP, DNS, firewall, khả năng hồi phục.
- **Application owner:** xác định tác động đến API/login/checkout và các thay đổi gần đây.
- **Communications:** cập nhật tình trạng cho hỗ trợ khách hàng và các bên liên quan nếu cần.

### Pha 1 — Xác minh và phân loại

1. Ghi nhận **thời điểm bắt đầu, region, public IP, domain, dịch vụ và tình trạng khách hàng**.
2. Xem **Event Center** để phân biệt traffic scrubbing, blackhole hoặc tín hiệu từ Proxy/Native.
3. So sánh bps/pps với baseline và đối chiếu **RPS, 5xx, p95 latency, backend health**.
4. Kiểm tra bằng **một phép thử đọc an toàn** từ các vị trí hợp lệ; không sinh tải lớn trong lúc sự cố.
5. Đối chiếu lịch release, thay đổi DNS, WAF policy, chương trình sale và các nhà cung cấp phụ thuộc.
6. Đánh dấu mức tin cậy của giả thuyết (xác nhận/có khả năng/chưa đủ dữ liệu) để tránh thay cấu hình theo cảm tính.

**Không kết luận chỉ từ một chỉ số**: nếu chỉ 5xx tăng sau deploy, xử lý như một incident ứng dụng cho đến khi có dấu hiệu an ninh phù hợp.

### Pha 2 — Giảm thiểu theo lớp

**Nếu nghi L3/L4 volumetric:**

- Kiểm tra tình trạng **scrubbing** hoặc **blackhole** theo IP trong Traffic Security console.
- Xác nhận năng lực của gói đang áp dụng. Nếu vượt ngưỡng Basic, làm việc qua gói Anti-DDoS Native/Proxy hoặc kênh hỗ trợ đã chuẩn bị, thay vì thay IP vòng vo.
- Theo dõi khả năng người dùng truy cập từ Internet sau khi chính sách có hiệu lực.
- Đừng hy vọng thêm ECS tự giải quyết tắc nghẽn **đường mạng công khai trước ALB**.

**Nếu nghi HTTP(S) CC/L7:**

- Xác định endpoint chịu tải cao và kiểm tra WAF/Proxy rule hiện có; đánh giá nhóm nguồn và request pattern trong log.
- Áp dụng **rate limit, challenge, quy tắc điều kiện** trên sản phẩm bảo vệ được hỗ trợ, bảo đảm tài khoản hợp lệ và tích hợp API quan trọng không bị chặn hàng loạt.
- Duy trì đường đi cho bot hợp pháp, health check, webhook thanh toán và người dùng thật thông qua **ngoại lệ có phạm vi hẹp và thời hạn rõ ràng**, chỉ khi xác minh nhu cầu.
- Xem lại quota, caching, circuit breaker và tự động mở rộng ở ứng dụng nếu tải hợp lệ vẫn cao. Đây là biện pháp hỗ trợ, không thay thế scrubbing khi băng thông bị ngập.

**Nếu Blackhole đang hoạt động:**

- Ghi chính xác **public IP, thời gian, peak, cơ chế và giới hạn bảo vệ**.
- Với Basic, tuân thủ chính sách tự gỡ; kiểm tra tùy chọn nâng gói/hỗ trợ theo sản phẩm. **Không cố gỡ bằng thao tác lặp lại EIP**.
- Cập nhật kênh khách hàng về thời gian gián đoạn được quan sát và trạng thái khắc phục; tránh hứa thời điểm phục hồi chưa được xác minh.

### Pha 3 — Theo dõi kết quả và tránh false positive

Sau mỗi thay đổi phòng thủ:

- Đo lại **availability**, p95 latency và tỷ lệ thành công checkout từ bên ngoài.
- Kiểm tra **HTTP 403/429** có tăng bất thường không: có thể chính sách WAF/rate limit đang chặn khách hợp lệ.
- Theo dõi bps/pps, RPS, error rate và tình trạng scrubbing/blackhole ít nhất qua nhiều chu kỳ đo.
- So sánh với điểm đo khác khu vực; kiểm tra tác động tới ứng dụng mobile/API.
- Ghi ai thay đổi rule, trước/sau ra sao, cách rollback và thời điểm cần rà soát lại.

### Pha 4 — Truyền thông và khôi phục

- Thông báo nội bộ ngắn gọn về **phạm vi, mức độ, ảnh hưởng và biện pháp đang thực hiện**.
- Khách hàng cần biết **chức năng nào có thể gián đoạn**, cách liên hệ hỗ trợ và trạng thái cập nhật; tránh đưa IP origin, chi tiết bí mật hoặc phỏng đoán về tác nhân tấn công.
- Sau khi người dùng truy cập ổn định, khôi phục các rule tạm theo quy trình kiểm soát thay đổi. Không bỏ lại danh sách chặn/allowlist rộng vô thời hạn.
- Giữ lại dữ liệu cần thiết cho **post-incident review**: timeline, sự kiện, dashboard, snapshot cấu hình và kết luận có nguồn chứng cứ.

## 11. Mẫu thông tin incident và ngưỡng leo thang

Một mẫu ngắn giúp ca trực chuyển giao nhanh:

~~~yaml
incident_id: "INC-2026-EXAMPLE"
service: "shop-checkout-prod"
severity: "SEV-1"
started_at_utc: "2026-11-29T03:15:00Z"
status: "investigating"
affected_domains:
  - "shop.example.com"
observed_impact:
  - "Checkout availability dropped at external probes"
traffic_signals:
  bps: "higher than normal baseline; capture exact observation"
  pps: "unknown until Traffic Security inspection"
  http_5xx: "increased"
anti_ddos_status: "scrubbing / blackhole / neither / unknown"
current_owner: "on-call platform"
next_action: "verify protected IP and back-to-origin route"
rollback_reference: "approved infrastructure runbook"
evidence_links:
  - "internal dashboard or incident log URL"
next_update_utc: "record actual scheduled update"
~~~

Tệp trên là **mẫu ghi nhận incident**, không phải cấu hình trực tiếp của Alibaba Cloud.

Ví dụ phân cấp nội bộ:

| Mức | Dấu hiệu | Thời điểm leo thang |
| --- | --- | --- |
| SEV-1 | Checkout/login công khai mất diện rộng hoặc IP quan trọng blackhole | Kích hoạt chỉ huy sự cố và security ngay khi xác nhận |
| SEV-2 | Một vùng hoặc một API quan trọng chậm/lỗi kéo dài | On-call phối hợp owner và theo dõi tình trạng lan rộng |
| SEV-3 | Tăng scrubbing hoặc traffic bất thường nhưng chưa tác động | Điều tra và tinh chỉnh cảnh báo theo lịch vận hành |

Thời gian phản hồi, người phê duyệt, ca trực và kênh liên lạc là **quy định nội bộ phải xác nhận trước**, không phải SLA mặc định do Alibaba Cloud cấp.

## 12. Tình huống thực tế: ngày khuyến mãi bị đánh đồng với tấn công

**Kiến trúc:** DNS → Anti-DDoS Proxy → WAF → ALB → ECS Spring Boot → RDS.

**Tình huống:** 20:00 mở sale; bps tăng khoảng 2,5 lần, RPS tăng gần 4 lần. CloudMonitor phát hiện CPU ECS 85% và p95 latency lên 3 giây. Một số request nhận HTTP 429.

**Cách phân tích:**

1. Dấu hiệu bps/RPS tăng **trùng đúng thời điểm sale**; chưa đủ bằng chứng cho DDoS.
2. Traffic Security console không báo blackhole, nhưng WAF cho thấy rule hạn chế tần suất áp vào đường dẫn **/api/cart**.
3. Access logs cho thấy nhiều khách thật đăng nhập thành công nhưng bị 429 khi thêm giỏ, tỷ lệ checkout giảm.
4. Security và application owner đối chiếu chiến dịch, xác nhận một phần request là hợp lệ, sau đó điều chỉnh **đúng rule và endpoint** theo mức tải chấp nhận được, không bỏ toàn bộ bảo vệ.
5. Platform tối ưu cache catalogue, giới hạn truy vấn đắt tài nguyên, nâng ECS/RDS nếu chứng cứ chỉ ra thiếu công suất, và kiểm tra synthetic checkout qua nhiều điểm đo.
6. Ghi lại baseline sale, tác động 429 và quyết định để tránh báo nhầm lần sau.

**Bài học:** Traffic peak và CPU cao là tín hiệu cần điều tra. Một chính sách phòng thủ sai có thể gây gián đoạn tương tự tấn công nếu không thử ảnh hưởng đến người dùng thật.

## 13. Tình huống thực tế: blackhole trên public IP

**Bối cảnh:** Một API chạy trên ECS dùng EIP, chỉ có Anti-DDoS Basic. Người dùng ở các khu vực đồng loạt timeout, trong khi ECS console cho thấy máy vẫn đang chạy.

**Điều tra và phản ứng:**

1. On-call ghi domain, IP, region và timestamp; xác nhận probe bên ngoài timeout.
2. Trong **Traffic Security → Event Center**, xác nhận có sự kiện blackhole cùng khoảng thời gian và lưu lượng tăng đột biến.
3. Đối chiếu ngưỡng Basic thực tế của EIP, tình trạng tấn công và thông báo đến người trực.
4. Với gói Basic, không giả định có nút gỡ ngay. Liên hệ hỗ trợ và đánh giá phương án nâng bảo vệ được phép; không xoay IP để lách chính sách.
5. Khi blackhole kết thúc theo chính sách hoặc gói bảo vệ phù hợp đã được áp dụng, xác minh DNS, HTTPS, API health, checkout, lỗi 5xx và hoạt động hậu trường.
6. Sau sự cố, cập nhật rủi ro và dự trù chi phí cho **Native/Proxy**, chuẩn hóa runbook và cảnh báo.

Một điều cần phân biệt: dịch vụ có thể **hồi phục khi lưu lượng tấn công giảm** mà nhóm chưa xử lý tận gốc rủi ro. Cần thu thập hồ sơ sự cố và bảo đảm kế hoạch bảo vệ trước lần tiếp theo.

## 14. Thực hành an toàn: tabletop exercise và kiểm tra cấu hình

**Mục tiêu:** Rèn quy trình ứng phó DDoS cho hệ thống thử nghiệm mà **không chủ động gây tấn công**, không làm gián đoạn dịch vụ dùng chung.

### Phần A — Chuẩn bị hồ sơ bảo vệ

1. Chọn ứng dụng **dev/staging** dùng ECS hoặc ALB có public endpoint; ghi tài nguyên, region và đường truy cập.
2. Xác định có **Anti-DDoS Basic** hay gói khác đang áp dụng. Trên console, ghi ngưỡng và trạng thái **theo đúng asset**.
3. Tạo sơ đồ đường đi từ DNS đến ALB/ECS/ACK, chỉ rõ phần nào public và phần nào private.
4. Ghi nơi xem sự kiện tấn công, metric bps/pps và một dashboard quan sát availability.
5. Xác nhận có người nhận alert và đường liên lạc; không đưa dữ liệu truy cập riêng tư vào báo cáo.

### Phần B — Kiểm thử đọc an toàn

Dùng mạng và endpoint được phép, tạo **một vài request kiểm tra trạng thái bình thường**, không lặp tốc độ cao:

~~~bash
nslookup shop.example.com
curl --head --max-time 10 https://shop.example.com/
curl --max-time 10 https://shop.example.com/health
~~~

Tên miền, đường dẫn và health endpoint trên là **ví dụ giả định**, thay bằng môi trường được cấp quyền. Nếu server chỉ hỗ trợ GET mà không hỗ trợ HEAD, kiểm tra bằng GET. Kết quả cần ghi HTTP status, thời gian, tên miền và môi trường. Không chạy công cụ stress test, flood hoặc mô phỏng botnet.

### Phần C — Bài diễn tập trên giấy

Giảng viên đưa ra ba mẩu tín hiệu giả lập:

- **Mẫu A:** bps tăng mạnh, pps tăng mạnh, Traffic Security cho thấy scrubbing nhưng synthetic vẫn PASS.
- **Mẫu B:** blackhole event trên EIP checkout, toàn bộ synthetic fail, ECS vẫn RUNNING.
- **Mẫu C:** bps chỉ tăng nhẹ, HTTP RPS tập trung ở một endpoint, CPU DB cao và checkout fail; WAF/Proxy ghi nhiều request bị nghi CC.

Đối với mỗi mẫu, người học phải:

1. Phân loại **đang có tác động không**, mức severity, thông tin còn thiếu.
2. Xác định nguồn kiểm tra tiếp theo và **người chịu trách nhiệm**.
3. Chọn hành động phòng thủ **được phép, có thể theo dõi và hoàn tác**; giải thích vì sao.
4. Viết thông báo nội bộ 3–5 câu nêu tác động, biện pháp, thời điểm cập nhật và bằng chứng.
5. Nêu hai điều kiện xác nhận hồi phục và một cải tiến cần thực hiện sau sự cố.

### Phần D — Tiêu chí đánh giá

Người học đạt khi:

- Phân biệt được **scrubbing** với **blackhole**, biết giới hạn của Anti-DDoS Basic.
- So sánh đúng lúc dùng **Native** và **Proxy**, giải thích vai trò WAF/ALB.
- Nêu được **back-to-origin allowlist** và nguy cơ lộ origin IP.
- Không kết luận tấn công chỉ từ CPU hoặc bps tăng.
- Có quy trình xác minh người dùng thật sau điều chỉnh rule.
- Có báo cáo sự cố, người trực, đường liên lạc và bước cải thiện.

## 15. Kiểm soát rủi ro và chi phí

### 15.1. Chi phí không chỉ là phí mua Anti-DDoS

- **Anti-DDoS Basic** không thu phí Anti-DDoS riêng cho phần bảo vệ cơ bản của tài nguyên đủ điều kiện; chi phí hạ tầng, egress và dịch vụ liên quan vẫn phải theo gói tương ứng.
- **Native và Proxy** có mô hình giá theo gói, khả năng bảo vệ, clean bandwidth, công suất và những điều khoản cụ thể. Gói phù hợp nên được chọn theo **dữ liệu rủi ro và mức gián đoạn chấp nhận**, không chỉ số Gbps lớn nhất.
- **Log lưu lượng**, SLS, WAF, truy vấn phân tích, điểm đo synthetic và đường cảnh báo có thể phát sinh phí độc lập.
- Chi phí gián đoạn gồm mất doanh thu, ảnh hưởng cam kết dịch vụ, công xử lý và tác động thương hiệu; đây là đầu vào khi cân nhắc gói trả phí.

### 15.2. Bảo mật thay đổi trong tình huống khẩn cấp

- **RAM/least privilege:** ai được thay DNS, Security Group, Proxy policies và ai chỉ được xem sự kiện?
- **MFA và audit:** cấp quyền nhạy cảm có kiểm soát, ghi nhật ký thay đổi qua ActionTrail hoặc cơ chế kiểm toán tương đương.
- **Bằng chứng:** lưu event và biểu đồ trong khoảng thời gian sự cố, giới hạn quyền truy cập log có thể chứa IP/người dùng.
- **Change management:** có một người chủ trì và checklist trước/sau mỗi thao tác; không cho nhiều nhóm tự sửa cùng lúc.
- **Đường dự phòng:** duy trì liên hệ hỗ trợ Alibaba Cloud ngoài kênh phụ thuộc chính website đang bị tấn công.
- **Kịch bản phản ứng:** không hứa RTO nếu chưa có gói bảo vệ, quy trình DNS/proxy và năng lực nhân sự được kiểm chứng.

## 16. Những sai lầm phổ biến

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Cho rằng ECS/ALB có Basic nghĩa là chống được mọi DDoS | Bị blackhole khi vượt năng lực bảo vệ | Xác minh ngưỡng theo tài sản, chọn gói phù hợp mức rủi ro |
| Chỉ nâng số ECS để giải quyết volumetric flood | Đường mạng công khai vẫn bị quá tải | Dùng lớp scrubbing/phòng thủ mạng được thiết kế cho DDoS |
| Chỉ có WAF cho website chịu volumetric attack lớn | Lưu lượng có thể gây nghẽn trước khi tới WAF | Chọn giải pháp Anti-DDoS L3/L4 thích hợp |
| Chuyển DNS sang Proxy trước khi kiểm tra origin | 502/504, mất login, lỗi chứng chỉ | Allowlist CIDR, kiểm thử forwarding, cert và cookie trước |
| Proxy đã bật nhưng origin IP vẫn truy cập trực tiếp | Bị bypass, tiếp tục chịu tấn công vào origin | Thu hẹp firewall/ACL và kiểm tra IP lộ |
| Block theo quốc gia/IP quá rộng để xử lý CC | Chặn cả khách hợp lệ và API tích hợp | Dùng rule hẹp, có expiry, đo 403/429 và hồi phục |
| Thấy traffic tăng trong ngày sale rồi coi là DDoS | Sai hướng ứng phó, giảm doanh thu | Đối chiếu thông tin kinh doanh và tỷ lệ thành công |
| Tin rằng mọi blackhole đều gỡ được ngay | Cam kết phục hồi sai | Kiểm tra chính sách gỡ theo Basic/Native/Proxy |
| Cứ thay/gỡ EIP để né blackhole | Trái chính sách, kéo dài sự cố | Tuân thủ cơ chế chống DDoS và liên hệ hỗ trợ |
| Không kiểm tra alert contact và kênh liên lạc | Không ai biết khi xảy ra sự cố | Kiểm thử thông báo và quy trình on-call định kỳ |
| Không quan sát từ Internet | Origin vẫn RUNNING nhưng website không truy cập được | Thêm synthetic probes và kiểm tra hành trình quan trọng |

## 17. Câu hỏi tự kiểm tra

1. Vì sao có thể thấy ECS đang chạy, CPU thấp nhưng khách hàng hoàn toàn không truy cập được trang web trong một sự cố DDoS?
2. **Scrubbing threshold** khác **blackhole threshold** như thế nào?
3. Nếu tấn công chủ yếu vào endpoint HTTP(S) và làm đầy connection pool RDS, lớp Anti-DDoS Basic đã đủ để phòng thủ chưa? Cần đánh giá gì thêm?
4. Điểm khác biệt trong cách đưa lưu lượng qua **Native** và **Proxy** là gì?
5. Vì sao phải cho phép **back-to-origin CIDR** trước khi chuyển DNS qua Proxy?
6. Vì sao vẫn phải hạn chế truy cập Internet trực tiếp tới origin sau khi có Proxy?
7. Một chương trình sale khiến bps tăng 3 lần, HTTP 429 tăng mạnh. Những dữ liệu nào giúp phân biệt tấn công với chặn nhầm khách hợp lệ?
8. Kênh nào giúp người trực biết đã xuất hiện **blackhole event**, và cần kiểm chứng tác động người dùng bằng nguồn nào khác?
9. Tại sao không nên liên tục thay EIP hoặc dùng nhiều IP để tránh blackhole?
10. Một bài diễn tập DDoS an toàn cần kiểm chứng những thao tác nào mà không tự sinh lưu lượng tấn công?

**Gợi ý trả lời:** (1) Public IP có thể bị blackhole dù VM còn chạy. (2) Một ngưỡng mở lọc, một ngưỡng đánh dấu vượt công suất bảo vệ và chặn inbound. (3) Basic không chuyên bảo vệ CC L7; cần Proxy/WAF và hạn mức ứng dụng. (4) Native bảo vệ trực tiếp asset, Proxy thay đường tiếp nhận và chuyển tiếp lưu lượng. (5) Tránh origin chặn kết nối do Proxy chuyển về. (6) Ngăn truy cập vòng qua lớp lọc. (7) Lịch sale, conversion, RPS theo path, WAF rule, nguồn truy cập, synthetic/RUM. (8) Traffic Security Event Center và alert; đối chiếu synthetic/ALB. (9) Không phải cách phòng thủ hợp lệ và có thể làm gián đoạn thêm. (10) Kiểm tra cấu hình, log/alert, DNS/HTTPS, quyền thao tác, runbook và tabletop.

## 18. Tài liệu tham khảo chính thức

Những tài liệu sau thuộc **Alibaba Cloud Documentation Center**. Tên dịch vụ, giao diện quản trị, cơ chế gỡ blackhole, giới hạn theo region và chính sách giá có thể thay đổi, nên đối chiếu với console của tài khoản đang vận hành.

1. [What is Anti-DDoS Basic?](https://www.alibabacloud.com/help/en/anti-ddos/basic-ddos-protection/what-is-anti-ddos-basic) — phạm vi, năng lực mặc định, scrubbing và giới hạn với HTTP flood.
2. [What is Anti-DDoS Native?](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-origin/what-is-anti-ddos-origin) — bảo vệ trên public asset và cơ chế lọc lưu lượng.
3. [How to select an Anti-DDoS product](https://www.alibabacloud.com/help/en/anti-ddos/product-overview/scenario-specific-anti-ddos-solutions) — lựa chọn giữa Basic, Native và Proxy theo tình huống.
4. [What are Anti-DDoS Proxy services?](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-pro-and-premium/what-are-anti-ddos-pro-and-anti-ddos-premium) — lớp lọc DDoS qua proxy và bảo vệ CC/L7.
5. [Alibaba Cloud blackhole policy](https://www.alibabacloud.com/help/en/anti-ddos/product-overview/blackhole-filtering-policy-of-alibaba-cloud) — cơ chế và giới hạn gỡ blackhole.
6. [View blackhole event details](https://www.alibabacloud.com/help/en/anti-ddos/basic-ddos-protection/user-guide/view-the-time-when-blackhole-filtering-is-triggered-and-the-reason-why-it-is-triggered) — xem thời điểm và lưu lượng tại Event Center.
7. [Set up alerts for Anti-DDoS Basic and Native](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-origin/use-cases/configure-alert-notifications-for-ddos-attack-events) — phương thức và kênh cảnh báo.
8. [CloudMonitor alerts for Anti-DDoS Native](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-origin/user-guide/cloud-monitoring-alarm) — các loại metric và event.
9. [Protect websites with Anti-DDoS Proxy](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-pro-and-premium/add-websites) — cấu hình website và checklist đưa vào hoạt động.
10. [Point a domain name to Anti-DDoS Proxy](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-pro-and-premium/change-dns-records-to-protect-website-services) — chuyển DNS bằng CNAME/A record.
11. [Allow back-to-origin IP addresses](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-pro-and-premium/allow-back-to-origin-ip-addresses-to-access-the-origin-server) — cấu hình allowlist CIDR.
12. [Configure ACLs for the origin server](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-pro-and-premium/use-cases/configure-acls-for-the-origin-server) — hạn chế truy cập vòng qua lớp lọc.
13. [Best practices for mitigating DDoS attacks](https://www.alibabacloud.com/help/en/anti-ddos/product-overview/best-practices-for-mitigating-ddos-attacks) — giám sát, ứng phó và các hành vi cần tránh.

---

**Ghi nhớ:** Chống DDoS là năng lực **giữ cho người dùng hợp lệ tiếp tục truy cập được ứng dụng** trong lúc có lưu lượng gây hại. Một phương án tốt cần đúng lớp bảo vệ, origin được hạn chế truy cập, cảnh báo có người xử lý, quy trình ứng phó đã diễn tập và khả năng khôi phục được kiểm chứng bằng trải nghiệm từ bên ngoài.
