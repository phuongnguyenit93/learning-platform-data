# Chọn managed location hoặc private location

Một Synthetic test chỉ phản ánh những gì quan sát được từ nơi thực thi nó. Cùng một URL có thể truy cập tốt trong mạng doanh nghiệp nhưng lỗi qua internet; một API nhanh khi gọi từ cùng VPC vẫn có thể chậm với người dùng ở khu vực khác. Chọn location là chọn đường đi và phạm vi bằng chứng của phép đo.

Datadog hỗ trợ chạy các kiểm thử như HTTP và browser tests từ managed locations hoặc private locations. Managed locations cung cấp các điểm chạy do Datadog quản lý; private locations dùng workers do bạn triển khai tại mạng/vị trí phù hợp. [HTTP test locations](https://docs.datadoghq.com/synthetics/api_tests/http_tests/), [Private locations](https://docs.datadoghq.com/synthetics/platform/private_locations/).

Bài này hướng dẫn quyết định nên dùng loại nào, khi nào kết hợp cả hai và cần kiểm chứng gì để kết quả hữu ích cho vận hành.

## 1. Phân biệt site, location và target

Ba khái niệm dễ bị nhầm:

| Khái niệm | Quyết định điều gì? | Ví dụ minh họa |
|---|---|---|
| Datadog site | Account và các endpoints Datadog mà cấu hình sử dụng | Site tổ chức đang đăng nhập |
| Execution location | Nơi worker thực thi request hoặc hành trình browser | Một managed region hoặc private runner trong mạng doanh nghiệp |
| Test target | Hệ thống và URL mà test truy cập | Website public, API nội bộ, trang staging |

Cấu hình `site` của private worker cho biết nơi lấy test configuration và gửi kết quả. Nó không phải lựa chọn region cho target hay thay thế việc đặt worker ở đúng mạng. [Private location site configuration](https://docs.datadoghq.com/synthetics/platform/private_locations/configuration/#datadog-site-configuration).

Chọn một Datadog site không tự chứng minh test được chạy từ nơi gần người dùng. Ngược lại, đổi execution location không đồng nghĩa đã chuyển site của tổ chức. Khi ghi biên bản phép đo, lưu riêng cả site/account, location và target.

Tên region cũng chưa mô tả hết trải nghiệm. DNS resolver, NAT, proxy, CDN/WAF, routing và thiết bị chạy browser có thể tạo khác biệt dù hai phép thử ở cùng thành phố hoặc khu vực địa lý.

## 2. So sánh theo trách nhiệm và góc nhìn

| Tiêu chí | Managed location | Private location |
|---|---|---|
| Nơi thực thi | Điểm chạy do Datadog cung cấp | Workers trong môi trường bạn chọn và vận hành |
| Phù hợp điển hình | Website/API public từ các vùng người dùng | Endpoint nội bộ hoặc góc nhìn mạng tùy chỉnh |
| Đường truy cập target | Phụ thuộc khả năng truy cập từ điểm managed | Phụ thuộc route, DNS, proxy và policy của worker |
| Vận hành compute | Datadog quản lý nền tảng thực thi managed | Bạn quản lý runtime, tài nguyên, version và khả dụng |
| Kiểm soát môi trường mạng | Theo khả năng cấu hình của test và managed location | Có thể chủ động bố trí trong subnet, văn phòng hoặc môi trường nội bộ |
| Điều tra kết quả thiếu/chậm | Kiểm tra test, location và dữ liệu dịch vụ liên quan | Thêm khả năng worker chết, thiếu capacity hoặc không liên lạc được Datadog |
| Giá trị bằng chứng | Góc nhìn từ điểm managed đã chọn | Góc nhìn từ mạng thực tế của worker đã chọn |

Bảng này là khung quyết định. Không có loại location luôn nhanh hơn, chính xác hơn hoặc rẻ hơn cho mọi hệ thống.

Public target vẫn có thể cần private location, ví dụ muốn biết nhân viên ở một văn phòng có truy cập được SaaS public qua corporate proxy không. Ngược lại, một target public có kiểm soát truy cập bằng source IP có thể phù hợp managed location nếu đường truy cập và chính sách của target cho phép.

Với website bán hàng public, dùng thêm private test gần backend có thể giúp phân biệt sự cố trong ứng dụng với vấn đề ở lớp public edge. Hai phép thử bổ sung góc nhìn; private pass không thay cho việc kiểm chứng luồng public của khách hàng.

## 3. Thu thập yêu cầu trước khi chọn

Ghi ít nhất những thông tin sau:

```text
Câu hỏi vận hành cần trả lời:
URL/protocol và toàn bộ hosts mà hành trình phụ thuộc:
Người dùng/nhóm mạng/vùng địa lý cần đại diện:
Public DNS hay private/split-horizon DNS:
Route, VPN, peering, NAT và proxy liên quan:
Authentication, SSO/IdP và certificates:
Loại test: API, multistep API hay browser:
Dữ liệu thử và artifacts có thể phát sinh:
Tần suất, độ dài, retries và các đợt CI/on-demand:
Owner của ứng dụng và owner của nơi chạy test:
```

Với browser test, đừng chỉ kiểm tra Starting URL. Trang có thể tải được HTML nhưng thất bại vì JavaScript, API, ảnh, CDN hoặc IdP không truy cập được từ location đó. Một HTTP health check pass không chứng minh mọi hosts của hành trình đều đi qua được.

Nếu yêu cầu chỉ là “API nội bộ còn sống không”, một API test ngắn có thể đủ. Nếu yêu cầu là “nhân viên đăng nhập được qua corporate SSO và tải báo cáo”, cần xem toàn bộ hành trình và các phụ thuộc trong cùng context mạng.

### Luồng quyết định ban đầu

```mermaid
flowchart TD
    Q[Câu hỏi vận hành và target] --> R{Target và phụ thuộc có truy cập được từ managed location?}
    R -->|Không| P[Xem private location có đường mạng phù hợp]
    R -->|Có| V{Cần góc nhìn từ mạng riêng hoặc địa điểm tùy chỉnh?}
    V -->|Không| M[Ưu tiên managed location phù hợp vùng người dùng]
    V -->|Có| C[Dùng private location cho góc nhìn đó]
    P --> O[Kiểm tra owner, egress, dữ liệu và capacity]
    C --> O
    M --> B{Cần so sánh trong và ngoài mạng?}
    O --> B
    B -->|Có| D[Kết hợp hai phía với phạm vi được ghi rõ]
    B -->|Không| T[Thử baseline và xác minh bằng chứng]
    D --> T
```

Đây là quy trình thiết kế, không phải thuật toán tự động chọn location của Datadog. Nếu chưa có owner hoặc chưa có đường mạng cho private worker, ghi đó là việc cần giải quyết; không giả định tạo một location trên giao diện là đủ để chạy được test.

## 4. Khi ưu tiên managed locations

Managed locations là điểm bắt đầu thuận tiện khi target public và câu hỏi là khả dụng hoặc hành trình từ các vùng người dùng. Chọn locations có liên quan tới traffic và rủi ro sản phẩm; đối chiếu danh sách thực tế trong Datadog site đang dùng thay vì sao chép một danh sách region cố định vào quy trình dài hạn.

Ví dụ website phục vụ phần lớn người dùng ở Đông Nam Á có thể bắt đầu với một location phù hợp khu vực đó, rồi thêm một khu vực khác để có đối chiếu. Quyết định thêm location cần trả lời được câu hỏi mới, không chỉ làm dashboard có nhiều đường biểu đồ.

### Source IP allowlist khác với routing

Datadog công bố Synthetic IP ranges theo managed location để hỗ trợ nhận diện traffic. Khi target yêu cầu source allowlist, lấy dải hiện hành của đúng site/location và có cách cập nhật chúng; không chép một IP nhìn thấy từ một run rồi coi là danh sách đầy đủ. [Identify Synthetic bots](https://docs.datadoghq.com/synthetics/guide/identify_synthetics_bots/#ip-addresses).

Việc thêm source IP vào allowlist không tạo route tới một địa chỉ private không có đường mạng. Trước tiên xác định target có reachable từ managed runner không, sau đó mới xử lý quyền truy cập tại firewall/WAF/application.

Cũng phân biệt dải IP nguồn của managed Synthetic traffic với endpoints mà private workers dùng để gửi dữ liệu tới Datadog. Tài liệu IP ranges tách `synthetics` và `synthetics-private-locations`; dùng nhầm hai nhóm có thể khiến firewall rule không giải quyết đúng luồng. [Datadog IP ranges](https://docs.datadoghq.com/api/latest/ip-ranges/list-ip-ranges/).

### Góc nhìn managed không đại diện mọi đường mạng người dùng

Managed region giúp tạo phép đo nhất quán từ điểm đó, nhưng không thay cho RUM của các ISP, thiết bị và mạng truy cập thật. Nếu Synthetic pass nhưng RUM cho thấy một nhóm người dùng chậm, tiếp tục điều tra nhóm mạng/thiết bị đó; không bác bỏ phản ánh chỉ vì test xanh.

Nếu một WAF rule cho Synthetic đi theo đường đặc biệt, lưu sự khác biệt này. Phép đo vẫn có giá trị trong phạm vi đã biết, nhưng không được diễn giải là bằng chứng rằng mọi rule áp dụng cho người dùng thật cũng hoạt động.

## 5. Khi chọn private location và đặt worker ở đâu

Private location dùng worker được triển khai trong môi trường bạn quản lý, chẳng hạn container, Kubernetes hoặc Windows service theo hướng dẫn nền tảng. Sau khi worker hoạt động và location được gán cho test, nó thực thi các tests được phân công. [Private location setup](https://docs.datadoghq.com/synthetics/platform/private_locations/).

Chọn vị trí theo đường đi cần đo:

| Nơi đặt worker | Câu hỏi có thể trả lời |
|---|---|
| Trong subnet của ứng dụng | Dịch vụ có hoạt động từ vùng mạng đó không? |
| Ở mạng văn phòng qua proxy | Nhân viên có đi qua proxy/DNS/SSO tới app được không? |
| Trong mạng preproduction | Release ứng viên có thể được kiểm tra trước khi public không? |
| Ở một vùng/cloud khác có kết nối phù hợp | Đường truy cập giữa các vùng/mạng đó ra sao? |

Không đặt tất cả private workers trong cùng failure domain với dịch vụ rồi kỳ vọng luôn có tín hiệu khi cả cụm mất. Nếu cluster vừa chạy app vừa chạy worker bị sự cố, kết quả có thể thiếu thay vì báo một HTTP failure rõ ràng. Tách góc nhìn và nguồn giám sát theo mục tiêu khả dụng.

Private location là đối tượng logic; một hoặc nhiều workers có thể cùng phục vụ nó. Hai workers dùng chung một location ID giúp capacity/khả dụng của location đó, nhưng không tự tạo hai execution locations độc lập để tính điều kiện “hai locations thất bại”. Cần thiết kế số location và số worker như hai quyết định riêng.

## 6. Private worker có hai luồng kết nối cần kiểm chứng

```mermaid
flowchart LR
    D[Datadog của đúng site] <-->|Worker lấy cấu hình và gửi kết quả qua HTTPS| W[Private worker]
    W -->|Requests hoặc browser journey| A[Ứng dụng cần kiểm tra]
    W --> N[DNS, proxy và route của nơi chạy]
    A -.-> X[API, IdP, CDN và các phụ thuộc của hành trình]
```

Luồng tới Datadog và luồng tới target phục vụ hai việc khác nhau. Worker có thể mở được app nhưng không gửi được kết quả; cũng có thể báo health tốt với Datadog nhưng không resolve được hostname nội bộ của ứng dụng.

Private location không phải một chế độ chạy hoàn toàn tách khỏi Datadog. Worker cần liên lạc để lấy test configuration và gửi results/artifacts tương ứng. Đối chiếu endpoints và port theo đúng site, loại triển khai và hướng dẫn hiện hành. [Private location connectivity](https://docs.datadoghq.com/synthetics/platform/private_locations/#datadog-private-locations-endpoints).

### DNS phải đúng với runtime thật

Một hostname có thể dùng split-horizon DNS: từ internet trả public edge, từ mạng riêng trả private load balancer. Hai test dùng cùng chuỗi URL vẫn có thể tới hai đích khác nhau. Lưu hostname, IP đã resolve và route dự kiến khi so sánh.

Với private worker, DNS options của API tests và cách browser resolve không hoàn toàn giống nhau. Tài liệu phân biệt cấu hình DNS cho API tests với browser thường dùng DNS của host/container. Đừng sửa một `dnsServer` option rồi giả định đã đổi mọi đường phân giải của browser. [Private location DNS configuration](https://docs.datadoghq.com/synthetics/platform/private_locations/configuration/#dns-configuration).

Container/pod cũng không đương nhiên có cùng resolver hoặc route với laptop đang bật VPN. Kiểm tra từ đúng network namespace của runtime theo công cụ vận hành được phép, thay vì chỉ mở URL trên máy cá nhân.

### Proxy tới Datadog và proxy tới ứng dụng là hai cấu hình

`proxyDatadog` phục vụ kết nối từ worker tới Datadog; `proxyTestRequests` phục vụ requests của tests tới target. Chọn đúng bên cần proxy, cùng bypass rules nếu có. [Private location proxy configuration](https://docs.datadoghq.com/synthetics/platform/private_locations/configuration/#proxy-configuration).

Ví dụ mạng doanh nghiệp yêu cầu internet egress qua proxy nhưng API nội bộ đi trực tiếp. Nếu áp cùng đường proxy cho mọi target, requests tới app nội bộ có thể fail hoặc đi qua một đường không còn đại diện người dùng cần đo.

Ghi rõ nơi proxy được đặt, host nào bypass và credentials do ai quản lý. Không đưa URL proxy có username/password thật vào tài liệu vận hành công khai hoặc log debug được chia sẻ rộng.

### TLS và authentication vẫn là yêu cầu độc lập

Private worker ở trong mạng chưa có nghĩa được ứng dụng cho phép truy cập. Có thể còn cần credentials của test account, mTLS, trust chain nội bộ hoặc SSO. Nếu ứng dụng dùng CA nội bộ, cấu hình trust tương ứng của runtime thay vì mặc định bỏ qua mọi lỗi certificate.

Datadog có hướng dẫn đưa custom root certificates vào private locations theo nền tảng. Chọn đúng container/Windows path và kiểm tra handshake trong chính môi trường triển khai. [Private location root certificates](https://docs.datadoghq.com/synthetics/platform/private_locations/#root-certificates).

Giữ validation đúng mục tiêu phép thử. Một test bỏ kiểm tra certificate không còn chứng minh người dùng có thể kết nối với cùng chính sách TLS thông thường.

## 7. Quyền chạy test và giới hạn mạng phải đi cùng nhau

Người có thể gán test vào private location đang sử dụng khả năng tiếp cận mạng của worker. Vì vậy, lựa chọn vị trí đặt worker còn là quyết định phạm vi endpoint có thể được kiểm tra; tránh cấp cho runner đường đi rộng hơn nhu cầu ứng dụng.

Private location có các options như `enableDefaultBlockedIpRanges`, `allowedIPRanges` và allow/block lists cho domains. Defaults và cấu hình kế thừa có thể khác theo phiên bản; ghi rõ policy mong muốn thay vì chỉ dựa vào việc “bản mới chắc đã chặn”. [Private location network security](https://docs.datadoghq.com/synthetics/platform/private_locations/network_security/).

Fragment minh họa cho một API lab dùng địa chỉ nội bộ cố định:

```json
{
  "enableDefaultBlockedIpRanges": true,
  "allowedIPRanges": {
    "4": ["10.20.30.15/32"]
  }
}
```

Đây chỉ là phần cấu hình policy cần ghép vào cấu hình hợp lệ do Datadog tạo, không phải file worker hoàn chỉnh. Địa chỉ phải thay bằng endpoint lab thực có quyền truy cập. Không cần chạy lệnh triển khai để hiểu lựa chọn trong bài.

Ý nghĩa cần giữ đúng: cho phép ngoại lệ nhỏ trong các dải bị chặn không đồng nghĩa chỉ cho phép duy nhất một destination trên toàn mạng. Các địa chỉ public còn chịu policy khác của worker và mạng bên dưới.

Tài liệu nêu `allowedDomainNames` có thể bỏ qua IP checks cho hostname đã được cho phép. Do đó, chỉ dùng domain do tổ chức kiểm soát phù hợp; không giả định allow domain vẫn bị một IP blocklist phía worker chặn. [Allow/block precedence](https://docs.datadoghq.com/synthetics/platform/private_locations/network_security/#restrict-egress-with-allow-and-block-lists).

Firewall/network policy, quyền dùng location và quyền sửa test bổ sung cho cấu hình worker. Một ngoại lệ để app lab chạy được cần có phạm vi, owner và cách xem lại, thay vì tắt toàn bộ hạn chế mạng để hết lỗi.

### Cấu hình worker chứa secrets

Khi tạo private location, Datadog sinh cấu hình chứa dữ liệu xác thực và khóa phục vụ xử lý cấu hình/kết quả. Giữ bản được cấp trong cơ chế secrets/backup được tổ chức quản lý để dùng lại khi thêm worker; không commit file đó vào repository hoặc dán vào ticket. [Create a private location](https://docs.datadoghq.com/getting_started/synthetics/private_location/).

Private location cũng không đồng nghĩa mọi artifacts chỉ nằm trong mạng riêng. Kết quả và những artifacts đã cấu hình có thể được gửi tới Datadog; chọn test accounts, obfuscated variables và privacy options phù hợp với nội dung được thu. [Synthetic Monitoring data security](https://docs.datadoghq.com/data_security/synthetics/).

## 8. Định cỡ private location để phép đo không bị méo

Managed location giảm công việc vận hành compute ở phía bạn. Private location cần đủ CPU, memory, disk và slots để thực thi các tests theo lịch. Khi thiếu capacity, run có thể bắt đầu muộn, dữ liệu có khoảng trống hoặc browser tranh chấp tài nguyên, làm việc đọc kết quả khó hơn.

Concurrency là giới hạn số tests chạy song song, không phải CPU hay throughput được bảo đảm. Đặt con số lớn mà không tăng tài nguyên không tự làm location khỏe hơn.

Để có một ước lượng ban đầu, dùng tốc độ đến và thời gian chạy trung bình:

```text
Concurrent work trung bình ≈ số attempts mỗi giây × thời gian chạy trung bình
```

Ví dụ giả định một nhóm tests tạo 12 attempts mỗi phút, mỗi attempt chạy trung bình 45 giây:

```text
12 / 60 × 45 = 9 attempts đồng thời trung bình
```

Đây là mô hình gần đúng cho workload ổn định, không phải cấu hình Datadog tự tính. Chín slots không đủ kết luận đã đủ capacity: cần chừa phần cho burst cùng lịch, tail latency, retries, browser nặng và CI/on-demand runs. Sau đó đo thực tế thay vì lấy phép tính trung bình làm cam kết lịch chạy.

### Chia workload theo loại test và failure domain

Một browser test tải nhiều assets và thực hiện nhiều bước có thể tốn tài nguyên hơn HTTP check ngắn. Tài liệu dimensioning cung cấp hướng dẫn theo loại test và cách chia tài nguyên giữa các workers; sử dụng thông số của workload hiện tại, không áp minimum cài đặt như năng lực chạy mọi ma trận. [Dimensioning private locations](https://docs.datadoghq.com/synthetics/platform/private_locations/dimensioning/).

Nếu có nhiều workers cùng location, phân bổ concurrency/tài nguyên cho từng worker và quan sát tổng capacity hữu dụng. Mất một worker có thể làm location còn chạy nhưng không đủ chỗ cho cùng lịch; khả dụng của process và khả năng đáp ứng workload là hai tiêu chí khác nhau.

Có thể tách location theo môi trường hoặc nhu cầu đường mạng khi điều đó giúp giới hạn quyền và khoanh vùng. Tránh tạo hàng chục location chỉ để chia tải nếu nhiều workers của một location đã đáp ứng được; mỗi location thêm còn làm tăng phạm vi policy cảnh báo và vận hành.

### Latency của lịch và latency của target

Lưu riêng ít nhất ba loại thời gian:

| Khoảng thời gian | Ý nghĩa |
|---|---|
| Chờ lịch được worker nhận | Khả năng lấy và bắt đầu công việc của location |
| Thời gian chạy request/hành trình | Kết quả của test trong điều kiện worker/network lúc chạy |
| Thời gian tới khi thấy kết quả | Có thể thêm truyền và ingest dữ liệu |

Một test bắt đầu trễ 2 phút rồi gọi API trong 100 ms không có nghĩa API response time là 2 phút. Nhưng khoảng trễ đó vẫn làm khả năng phát hiện sự cố kém đi. Ngược lại, browser chạy chậm trong lúc CPU worker bão hòa chưa đủ để kết luận frontend release mới gây regression.

## 9. Giám sát cả test lẫn nơi chạy test

Private location cần tín hiệu riêng về worker health. Những metrics hữu ích gồm:

| Metric | Dùng để xem |
|---|---|
| `synthetics.pl.worker.running` | Workers đang báo hoạt động |
| `synthetics.pl.worker.remaining_slots` | Slots còn khả dụng |
| `synthetics.pl.awaiting_tests` | Tests đang chờ worker lấy |
| `synthetics.pl.time_to_poll` | Độ trễ từ lịch chạy tới khi worker poll |
| `synthetics.pl.worker.outdated` | Workers cần xem lại version |

Đối chiếu tên và loại metric trong tài liệu khi xây dashboard. [Synthetic private location metrics](https://docs.datadoghq.com/synthetics/platform/metrics/#private-locations).

Datadog có health panel và default monitors cho private location. Kiểm tra chúng có được cấu hình recipients phù hợp không; monitor tồn tại không có nghĩa đã thông báo tới nhóm vận hành. [Private location monitoring](https://docs.datadoghq.com/synthetics/platform/private_locations/monitoring/).

Bổ sung CPU, memory, disk, restart count và lỗi runtime bằng giám sát host/container thích hợp. Datadog Agent có thể giúp thu dữ liệu hạ tầng của runner; Agent và Synthetic private worker là hai thành phần với nhiệm vụ khác nhau, không thay thế việc vận hành lẫn nhau.

Với triển khai hỗ trợ, dùng liveness/readiness theo hướng dẫn để runtime nhận biết trạng thái worker. Probe khỏe là một lớp bằng chứng, chưa chứng minh app target có thể truy cập hoặc assertion nghiệp vụ sẽ pass. [Private location probes](https://docs.datadoghq.com/synthetics/platform/private_locations/#set-up-liveness-and-readiness-probes).

Ghi owner xử lý worker down, owner xử lý target fail và đường escalation khi chưa phân biệt được hai loại. Nếu tất cả alerts cùng ghi “application down”, đội trực có thể điều tra nhầm hệ thống khi nguyên nhân là runner không còn nhận công việc.

## 10. Kết hợp hai phía mà vẫn giữ ý nghĩa kết quả

Giả sử một website có public edge và backend riêng. Nhóm vận hành muốn biết khách hàng có hoàn tất hành trình không, đồng thời cần một phép thử nội bộ để hỗ trợ khoanh vùng. Có thể dùng hai góc nhìn:

```text
Góc nhìn ngoài:
  Managed location → public DNS/CDN/WAF → frontend/API

Góc nhìn trong:
  Private location → private DNS/route → frontend/API nội bộ
```

Hai đường trên cố ý khác nhau. Ghi chúng thành hai contract rõ thay vì gộp kết quả rồi nói “website uptime” mà không biết đang đo đường nào.

Nếu muốn so sánh cùng đường public từ hai nơi, private test cũng phải dùng public hostname/route phù hợp. Kiểm tra split-horizon DNS, proxy bypass và Host/SNI; tên URL giống nhau chưa đủ để bảo đảm hai đường tương đương.

### Đọc bảng kết quả như giả thuyết

| Kết quả ở góc nhìn ngoài | Kết quả ở góc nhìn trong | Hướng điều tra hợp lý |
|---|---|---|
| Pass | Pass | Contract đều đạt ở các điểm đo; tiếp tục xem RUM nếu người dùng còn lỗi |
| Fail | Pass | Public edge, DNS, WAF, internet route hoặc khác biệt auth/config; chưa loại trừ lỗi app theo nhóm |
| Pass | Fail | Đường nội bộ, resolver/proxy, private worker hoặc target nội bộ khác; chưa kết luận app public hỏng |
| Fail | Fail | Có thể có dependency chung, hoặc hai lỗi độc lập; đối chiếu request, thời gian và traces |
| Có kết quả | Không có dữ liệu | Kiểm tra lịch, worker, polling và ingest trước khi suy ra assertion target thất bại |

Bảng là cách đặt giả thuyết, không phải bộ quy tắc chẩn đoán tự động. Muốn nói nguyên nhân là WAF cần thêm bằng chứng như response/block event; muốn nói backend chậm cần resource/trace liên quan.

Đối chiếu cùng test version, dữ liệu, authentication, thời gian và kỳ vọng. Nếu một bên gọi `/health` còn bên kia checkout bằng browser, khác biệt duration không thể quy hết cho location.

### Alert policy phải phù hợp từng góc nhìn

Nếu trộn managed và private locations trong một test, điều kiện “any 2 locations” có thể không báo khi chỉ mạng văn phòng duy nhất lỗi. Điều đó có thể đúng với policy toàn cục nhưng sai với nhu cầu giám sát nhân viên văn phòng.

Khi hai góc nhìn có owner, mức tác động hoặc điều kiện cảnh báo khác nhau, dùng các tests/monitors được tổ chức phù hợp để giữ policy dễ hiểu. Không coi một run private là “ít quan trọng” chỉ vì có nhiều managed regions pass.

`NO DATA` không tương đương target trả lỗi. Thiếu dữ liệu có thể đến từ lịch/paused state, private worker quá tải, không reporting hoặc ingest chậm. Xem cấu hình và health trước khi quy lỗi cho ứng dụng. [Synthetic monitor status](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#monitor-status-reference).

## 11. Những tình huống lựa chọn thường gặp

### Website public phục vụ nhiều vùng

Bắt đầu bằng managed locations đại diện những vùng người dùng quan trọng. Dùng assertions về hành vi/kết quả, không chỉ status code nếu mục tiêu là hành trình UI. Mở rộng số vùng sau khi hiểu baseline và ảnh hưởng tới số runs.

Nếu cần phân biệt edge với origin, thêm private test theo đường nội bộ có chủ đích. Không đổi test public sang private chỉ vì private có latency thấp hơn rồi báo trải nghiệm khách hàng đã tốt lên.

### API nội bộ chỉ có private DNS

Ưu tiên private location có resolver và route phù hợp. Xác nhận policy worker cho phép endpoint cụ thể, trust chain và test authentication. Health “OK” của worker chỉ là điều kiện để bắt đầu kiểm tra, chưa phải kết quả API.

Managed source allowlist không giải quyết private DNS/route. Nếu target không có đường vào từ managed location, phải thay kiến trúc truy cập theo phạm vi được phép hoặc chọn nơi chạy khác, không chỉ thêm IP rules.

### Ứng dụng SaaS public qua mạng doanh nghiệp

Chọn private location trong context mạng đại diện người dùng cần quan sát: proxy, resolver và policy truy cập có ý nghĩa. Có thể chạy thêm managed test từ ngoài để đối chiếu, nhưng không coi hai phép thử có cùng điều kiện.

Một worker đặt trong cloud khác với văn phòng sẽ không tự tái hiện toàn bộ corporate proxy path. Mô tả đúng điều đã đo thay vì đặt tên location theo một văn phòng mà runner chưa nằm ở context đó.

### Staging hoặc preproduction

Private location phù hợp khi môi trường không public và CI cần kiểm chứng API/browser trước phát hành. Định cỡ cho các đợt chạy đồng thời; lịch monitoring đều đặn và burst CI có đặc điểm khác nhau.

Chọn test accounts và fixtures riêng, tránh để monitoring tạo dữ liệu ảnh hưởng tests của pipeline hoặc ngược lại. Cùng network access chưa có nghĩa hai workload nên dùng chung mọi quyền, dữ liệu và capacity.

### Không được truyền loại dữ liệu cần thiết ra ngoài mạng

Đánh giá rõ cấu hình, results và artifacts nào phát sinh và được gửi đi. Private worker giúp lựa chọn nơi thực thi, không tự biến sản phẩm thành hệ thống chỉ lưu nội bộ. Nếu yêu cầu dữ liệu không phù hợp, ghi phần chưa đáp ứng và điều chỉnh phạm vi phép thử hoặc phương án giám sát theo chính sách tổ chức.

Không dùng nhãn “private” như bằng chứng đã giải quyết toàn bộ yêu cầu lưu trữ hoặc chia sẻ dữ liệu.

## 12. Thực hành: chọn location bằng bằng chứng

Bài thực hành dùng các endpoints lab được phép kiểm tra, test account và dữ liệu giả. Mục tiêu là làm rõ góc nhìn, không cần tạo giao dịch thật hoặc mở thêm đường mạng rộng.

### A. Lập hai contract

Chọn một URL lab public và một URL lab nội bộ, hoặc dùng cùng ứng dụng với hai đường truy cập đã được giải thích. Ví dụ tên minh họa:

```text
Public lab:   https://shop.lab.example/health
Internal lab: https://api.internal.example/health
```

Các domain `.example` là placeholders, phải thay bằng target lab thực tế. Với mỗi target, ghi protocol/port, DNS, expected status/body và authentication. Với browser journey, liệt kê thêm API, IdP, CDN và hosts khác thực tế được tải.

Đề xuất locations và trả lời:

1. Vì sao location đó có đường mạng tới target và phụ thuộc?
2. Phép đo đại diện nhóm người dùng/đường truy cập nào?
3. Ai chịu trách nhiệm khi location không chạy được?
4. Dữ liệu và artifacts nào sẽ phát sinh?
5. Chỉ số nào cho biết kết quả đang bị ảnh hưởng bởi worker?

Nếu chưa có private location đã được bố trí phù hợp, hoàn tất thiết kế và ghi rõ phần chưa kiểm chứng. Một vị trí trên sơ đồ chưa phải worker đang hoạt động.

### B. Tạo baseline từ các locations đã sẵn sàng

Với managed location, kiểm tra truy cập public và source policy nếu có. Với private location, xác nhận worker reporting, version, capacity và hai luồng kết nối. Tạo API test ngắn cho baseline trước khi thêm hành trình browser phức tạp.

Giữ expected result nhất quán với contract; chạy và ghi lại result ID, timestamp, test version và execution location. Kiểm tra resolved target/path nếu việc so sánh phụ thuộc split-horizon DNS hoặc proxy.

Đối với private baseline, quan sát `time_to_poll`, slots và tài nguyên trong cùng thời gian. Nếu location đang thiếu chỗ, giải quyết điều kiện đo trước khi dùng số liệu để đánh giá latency ứng dụng.

### C. Đối chiếu một đường public từ hai góc nhìn

Nếu cả hai nơi đều có quyền tới cùng public URL, dùng cùng method, assertions, credentials và test configuration phù hợp. So sánh vài runs ở cùng khoảng thời gian, không lấy một sample nhanh nhất để kết luận location nào luôn tốt hơn.

Nếu private nhanh hơn, kiểm tra nó có bypass CDN, dùng DNS khác, cache khác hoặc proxy khác không. Nếu private chậm hơn, kiểm tra worker contention và corporate path. Ghi giả thuyết cùng bằng chứng; không trừ hai duration rồi gọi phần chênh là latency internet nếu các điều kiện còn khác nhau.

### D. Kiểm tra failure của nơi đo

Trong lab có quy trình kiểm chứng worker, người vận hành có thể thử tình huống một worker không còn sẵn sàng và quan sát health/capacity của location. Chỉ dùng phạm vi thử đã được bố trí cho mục đích này; không dừng worker phục vụ tests khác để minh họa.

Cần trả lời: location còn capacity không, có kết quả mới không, health monitor thông báo cho ai và có nhầm `NO DATA` thành lỗi target không? Nếu không thực hiện phép thử này, ghi đó là tình huống cần diễn tập, không đánh dấu đã đạt.

## 13. Ghi quyết định và duy trì sau triển khai

Một quyết định tốt có thể thay đổi khi đường mạng, người dùng hoặc workload thay đổi. Lưu lý do chọn location để người bảo trì biết lúc nào phải xem lại.

```text
Câu hỏi vận hành:
Target và toàn bộ phụ thuộc:
Datadog site/account:
Location loại managed/private và ID thực tế:
Góc nhìn mạng/người dùng cần đại diện:
DNS, routing, proxy và TLS/auth:
Quyền dùng location và policy egress:
Owner target / owner worker:
Frequency, retries, browser/device matrix:
Capacity, health metrics và notification route:
Dữ liệu gửi về Datadog và privacy options:
Kết quả baseline / hạn chế bằng chứng:
Điều kiện xem lại quyết định:
```

Đối với private locations, thêm kế hoạch nâng worker/runtime/browser theo phiên bản được hỗ trợ, dự phòng cấu hình secrets và cách khôi phục worker. Khi nâng version, đối chiếu thay đổi cấu hình mạng và chạy baseline trước khi mở rộng; không dựa vào defaults của file cũ để suy ra policy mới.

Quản lý chi phí theo cả số lần thực thi và công việc vận hành: compute, mạng, capacity dư, nâng cấp, giám sát và xử lý sự cố. Private location dùng hạ tầng của bạn không đồng nghĩa mọi Synthetic usage được miễn phí; kiểm tra usage/gói hiện hành và chi phí hạ tầng của tổ chức trước khi chọn theo ngân sách.

Bài thực hành đạt mục tiêu khi người học giải thích được vì sao chọn managed, private hoặc kết hợp; chỉ ra đường mạng đã được đo; phân biệt lỗi target với lỗi nơi thực thi; và có owner cùng bằng chứng baseline. Với nền tảng đó, Synthetic results mới có thể nối hữu ích với logs, metrics, traces và trải nghiệm người dùng thật khi điều tra hệ thống.