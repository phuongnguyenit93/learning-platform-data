# Kết hợp quan sát từ nhiều vị trí để tránh báo động do một điểm đo

Một phép kiểm tra từ một máy chủ giám sát chỉ cho biết điều gì xảy ra trên đường đi giữa máy chủ đó và dịch vụ tại thời điểm đo. Nếu probe ở một vùng mất DNS, gặp lỗi định tuyến hoặc bị chặn bởi firewall, nó có thể báo dịch vụ không truy cập được dù người dùng ở các vùng khác vẫn hoạt động bình thường. Ngược lại, một probe đặt gần dịch vụ có thể thành công trong khi người dùng ở xa gặp lỗi do CDN, DNS, peering hoặc một tuyến mạng liên vùng.

Để cảnh báo phản ánh đúng trải nghiệm người dùng, cần kết hợp quan sát từ nhiều vị trí độc lập, hiểu mức độ đại diện của từng vị trí và phân biệt lỗi của điểm đo với lỗi của dịch vụ. Không nên biến nhiều probe thành một phép bỏ phiếu máy móc: một vùng có nhiều người dùng hoặc một luồng nghiệp vụ quan trọng có thể cần trọng số cao hơn, còn các probe dùng chung nhà mạng, DNS resolver hay hạ tầng có thể cùng hỏng vì một nguyên nhân.

Bài học thuộc chương **Nhiều vùng và phụ thuộc** của module **DEVOPS_ALERTING_STRATEGY**. Module hướng dẫn thiết kế cảnh báo vận hành có thể hành động dựa trên sức khỏe dịch vụ, SLO và ảnh hưởng tới người dùng; đặt ngưỡng, giảm nhiễu bằng grouping và inhibition, định tuyến tới đội trực, xây runbook và kiểm thử đường truyền cảnh báo. Kết hợp quan sát đa vị trí giúp hệ thống cảnh báo phân biệt sự cố toàn cục, sự cố theo vùng và lỗi riêng của điểm đo.

## 1. Vì sao một điểm đo không đủ

Mỗi probe chỉ nhìn thấy một lát cắt của hệ thống. Kết quả phụ thuộc vào vị trí đặt probe, DNS resolver, nhà mạng, tuyến Internet, vùng cloud, cache và cách probe thực hiện yêu cầu.

Ví dụ, một website có backend hoạt động tại ba vùng. Probe duy nhất đặt ở vùng A bị mất kết nối tới DNS resolver. Probe báo timeout và tạo page, nhưng người dùng ở vùng B và C vẫn truy cập bình thường. Nếu đội trực lập tức rollback backend, thao tác đó có thể gây thêm rủi ro trong khi nguyên nhân nằm ở đường quan sát vùng A.

Một tình huống ngược lại cũng thường xảy ra: probe nội bộ trong cùng VPC gọi được service qua private endpoint, nhưng người dùng ở khu vực khác không truy cập được public endpoint do lỗi CDN hoặc BGP route. Probe nội bộ xanh không chứng minh dịch vụ bên ngoài khỏe.

Các điểm mù thường gặp:

- **Lỗi đường mạng cục bộ:** một ISP, peering, NAT gateway hoặc route chỉ ảnh hưởng một khu vực.
- **Lỗi DNS theo resolver:** một resolver trả bản ghi cũ, SERVFAIL hoặc không phân giải được tên miền.
- **Lỗi vùng triển khai:** một region mất khả năng phục vụ, trong khi các region khác vẫn hoạt động.
- **Lỗi phụ thuộc theo địa lý:** CDN edge, payment gateway, identity provider hoặc database endpoint chỉ lỗi từ một số vùng.
- **Lỗi của chính hệ thống giám sát:** probe agent mất kết nối, hết tài nguyên, lệch đồng hồ hoặc gửi kết quả chậm.
- **Sai khác đường đi:** probe dùng IPv4 trong khi người dùng dùng IPv6, hoặc probe gọi endpoint nội bộ thay vì public endpoint thực tế.

Do đó, câu hỏi cần trả lời không chỉ là “probe có thất bại không?” mà còn là “những người dùng nào có thể đang gặp lỗi, từ đâu, trên hành trình nào và qua phụ thuộc nào?”.

## 2. Thiết kế tập hợp điểm quan sát

### 2.1. Chọn vị trí đại diện

Chọn vị trí dựa trên nơi có người dùng, kiến trúc phục vụ và rủi ro mạng. Một tập hợp có thể bao gồm:

- Các vùng địa lý có lưu lượng hoặc doanh thu đáng kể.
- Các cloud region nơi dịch vụ được triển khai.
- Các ISP hoặc mạng truy cập khác nhau nếu sản phẩm phụ thuộc Internet công cộng.
- Một hoặc nhiều điểm quan sát bên ngoài hạ tầng của tổ chức.
- Probe nội bộ để kiểm tra riêng đường đi giữa các thành phần.
- Vị trí gần các dependency quan trọng như CDN, DNS, identity provider hoặc payment gateway.

Không nhất thiết mỗi quốc gia cần một probe. Chọn vị trí để bao phủ những đường đi khác nhau và nhóm người dùng có ý nghĩa. Với dịch vụ có người dùng tập trung tại một thị trường, cần đủ điểm đo trong thị trường đó trước khi mở rộng sang các khu vực ít lưu lượng.

Phân biệt vị trí địa lý với tính độc lập. Hai probe đặt ở hai thành phố nhưng cùng chạy trong một cloud provider, dùng cùng DNS resolver và cùng egress gateway có thể chia sẻ một điểm lỗi. Đa dạng vị trí chỉ hữu ích khi có đủ đa dạng về mạng, resolver, nhà cung cấp hoặc đường đi.

### 2.2. Kết hợp nhiều loại quan sát

Không phải phép đo nào cũng trả lời cùng một câu hỏi:

| Loại quan sát | Đo điều gì | Giới hạn cần hiểu |
|---|---|---|
| Synthetic check bên ngoài | Hành trình người dùng giả lập từ vị trí cụ thể | Có thể khác trình duyệt, thiết bị, tài khoản và hành vi người dùng thật |
| Blackbox HTTP/TCP/DNS probe | Khả năng kết nối, phân giải tên, TLS và phản hồi endpoint | Thường chỉ kiểm tra một bước hoặc một request |
| Real User Monitoring (RUM) | Trải nghiệm của người dùng thực theo khu vực, thiết bị và mạng | Dữ liệu đến chậm, cần đủ mẫu và có thể chịu ảnh hưởng quyền riêng tư |
| Server-side telemetry | Sức khỏe backend, error rate, latency và saturation | Không phản ánh đầy đủ đường đi từ người dùng tới edge |
| Probe nội bộ giữa dịch vụ | Kết nối và hành vi của dependency trong mạng riêng | Không chứng minh public ingress hoặc trải nghiệm Internet khỏe |
| Telemetry từ CDN/DNS/provider | Tình trạng edge, resolver và phụ thuộc do nhà cung cấp quản lý | Có thể có độ trễ, phạm vi hoặc cách định nghĩa metric khác nhau |

Một tín hiệu đơn lẻ không đại diện cho toàn bộ trải nghiệm. Nên kết hợp synthetic check từ nhiều vị trí với RUM, server-side SLI và telemetry dependency để kiểm chứng chéo.

### 2.3. Đặt probe theo hành trình quan trọng

Probe nên thực hiện những bước mà người dùng thật cần hoàn thành. Ví dụ, hành trình đăng nhập có thể gồm DNS lookup, TLS handshake, gọi endpoint xác thực, nhận token và truy cập một API yêu cầu xác thực. Nếu chỉ kiểm tra trang chủ trả HTTP 200, probe có thể xanh trong khi đăng nhập vẫn lỗi.

Với mỗi hành trình, xác định:

- Endpoint và giao thức cần kiểm tra.
- Các bước phụ thuộc và thứ tự thực hiện.
- Điều kiện thành công nghiệp vụ, không chỉ mã HTTP.
- Timeout và retry hợp lý.
- Tài khoản kiểm thử, dữ liệu và giới hạn tần suất an toàn.
- Vị trí, lịch chạy và tần suất thu thập.
- Người sở hữu hành trình và runbook khi thất bại.

Tách probe cho public path và private path khi hai đường đi có rủi ro khác nhau. Gắn nhãn rõ để dashboard không cộng nhầm kết quả của hai loại kiểm tra.

## 3. Hợp nhất kết quả từ nhiều vị trí

### 3.1. Xác định trạng thái theo vị trí

Trước khi hợp nhất, chuẩn hóa kết quả mỗi probe thành trạng thái có thể so sánh:

- **Healthy:** phép kiểm tra hoàn thành và đáp ứng tiêu chí thành công.
- **Unhealthy:** probe chạy được nhưng xác nhận có lỗi, ví dụ DNS thất bại, TLS lỗi, timeout hoặc sai kết quả nghiệp vụ.
- **Unknown:** không có kết quả đáng tin cậy, agent mất kết nối, dữ liệu quá cũ hoặc phép đo không hoàn tất.

Unknown không đồng nghĩa Healthy. Nếu một agent không gửi dữ liệu, không được tính nó như một phiếu thành công. Đồng thời, không nên coi agent mất kết nối là bằng chứng chắc chắn rằng ứng dụng hỏng.

Mỗi kết quả nên mang theo timestamp, vị trí, loại probe, endpoint, phiên bản cấu hình, thời gian phản hồi, mã lỗi và trạng thái của chính probe agent. Dữ liệu phải đủ mới trước khi được đưa vào phép tổng hợp.

### 3.2. Phân biệt lỗi một điểm, một vùng và nhiều vùng

Có thể dùng bảng phân loại ban đầu:

| Mẫu quan sát | Diễn giải có khả năng | Hành động xác minh |
|---|---|---|
| Một probe Unhealthy, các probe độc lập khác Healthy | Lỗi cục bộ của probe, resolver hoặc tuyến mạng; cũng có thể là lỗi chỉ ảnh hưởng một nhóm người dùng | Kiểm tra agent, ISP, DNS, RUM và probe thứ hai trong cùng vùng |
| Nhiều probe trong một vùng Unhealthy, vùng khác Healthy | Sự cố theo vùng, ISP, CDN edge hoặc dependency địa phương | So sánh các mạng trong vùng, kiểm tra region/edge và tác động người dùng |
| Nhiều vùng độc lập cùng Unhealthy | Sự cố diện rộng, lỗi shared dependency hoặc thay đổi toàn cục | Kiểm tra backend, DNS authoritative, CDN, identity và SLI tổng thể |
| Probe Unhealthy nhưng RUM và server-side SLI bình thường | Có thể là lỗi đường quan sát hoặc khác biệt giữa synthetic path và người dùng thật | Kiểm tra script, credential, endpoint và agent; không tự động bỏ qua |
| Probe Healthy nhưng RUM hoặc SLI người dùng xấu | Probe chưa đại diện đúng hành trình hoặc nhóm người dùng bị ảnh hưởng | Bổ sung phân khúc, thiết bị, ISP, vùng và bước nghiệp vụ còn thiếu |
| Nhiều probe Unknown | Hệ thống quan sát có thể đang gặp sự cố | Kiểm tra pipeline thu thập, agent fleet và nguồn telemetry độc lập |

Bảng này dùng để định hướng điều tra, không phải kết luận nguyên nhân. Một lỗi chỉ ảnh hưởng khách hàng của một ISP vẫn là sự cố người dùng thật dù chỉ một nhóm probe báo đỏ. Cần kết hợp số lượng người dùng, traffic và mức quan trọng của hành trình trước khi hạ mức cảnh báo.

### 3.3. Chọn chính sách quorum phù hợp

Quorum là điều kiện yêu cầu một số lượng hoặc tỷ lệ probe cùng xác nhận trước khi kích hoạt cảnh báo. Ví dụ:

- N-of-M: ít nhất 2 trong 3 probe độc lập thất bại.
- Tỷ lệ: ít nhất 60% probe hợp lệ trong một nhóm thất bại.
- Theo vùng: ít nhất 2 vị trí thuộc cùng vùng địa lý thất bại.
- Theo trọng số: tổng trọng số của các vị trí thất bại vượt ngưỡng đã định.

Quorum giúp giảm cảnh báo giả do một điểm đo, nhưng không có một con số đúng cho mọi dịch vụ. Chọn chính sách dựa trên:

1. Số probe thực sự độc lập và mức độ tương quan giữa chúng.
2. Mức độ đại diện của từng vị trí đối với người dùng.
3. Mức độ nghiêm trọng nếu một vùng hoặc một nhóm người dùng mất dịch vụ.
4. Tần suất lấy mẫu và độ trễ phát hiện mong muốn.
5. Độ tin cậy của agent và pipeline thu thập.
6. Mục tiêu SLO và ngân sách lỗi của hành trình.

Không dùng đa số đơn giản nếu lưu lượng phân bố không đều. Nếu 70% người dùng ở vùng A và 30% ở vùng B, lỗi ở vùng A có thể cần page ngay cả khi các probe ở vùng B vẫn khỏe. Ngược lại, một probe duy nhất đại diện cho một thị trường nhỏ nhưng có hành trình thanh toán quan trọng cũng có thể cần cảnh báo riêng.

Một chính sách tốt thường có nhiều lớp: cảnh báo nhanh cho lỗi vùng có tác động lớn, cảnh báo diện rộng khi nhiều vùng cùng lỗi, và cảnh báo điều tra cho một điểm đo bất thường. Quorum là cách giảm nhiễu, không phải lý do để bỏ qua sự cố cục bộ.

### 3.4. Tính độ mới và độ tin cậy của dữ liệu

Trước khi tính quorum, loại khỏi phép tổng hợp những mẫu quá cũ hoặc không hợp lệ theo quy tắc đã định. Cần phân biệt:

- Probe chạy thành công và kết quả là Healthy.
- Probe chạy thành công và kết quả là Unhealthy.
- Probe không chạy hoặc không gửi được kết quả.
- Kết quả đã quá thời hạn sử dụng.

Nếu một nhóm có ba probe nhưng chỉ một probe còn dữ liệu mới, không nên nói “1/3 probe thất bại” như thể cả ba đều đã kiểm tra. Hãy hiển thị số mẫu hợp lệ, số mẫu Unknown và thời điểm quan sát cuối cùng.

Đặt ngưỡng freshness dựa trên tần suất probe. Probe chạy mỗi phút có thể coi dữ liệu cũ hơn vài chu kỳ là stale; probe chạy mỗi giờ cần ngưỡng khác. Không dùng một thời hạn cố định cho mọi hệ thống.

## 4. Tránh đếm trùng và tương quan giả

Nhiều probe cùng báo lỗi chưa chắc là nhiều bằng chứng độc lập. Nếu tất cả probe dùng chung DNS resolver hoặc chung một nhà cung cấp cloud, một sự cố tại nhà cung cấp có thể làm cả nhóm thất bại. Quorum khi đó tạo cảm giác chắc chắn giả.

Để đánh giá tính độc lập, xem xét:

- Nhà cung cấp và region chạy probe.
- ISP, ASN, egress route và NAT gateway.
- DNS resolver và authoritative DNS path.
- Phiên bản script, container image và cấu hình probe.
- Nguồn thời gian, pipeline telemetry và message broker.
- Dependency hoặc endpoint mà tất cả probe cùng gọi.

Gắn metadata về vị trí, provider, network, resolver và probe type vào từng kết quả. Khi có thể, sử dụng ít nhất hai đường quan sát độc lập cho những hành trình quan trọng.

Tránh retry quá dày từ cùng một agent rồi đếm mỗi lần retry như một phiếu độc lập. Các lần retry liên tiếp có thể hữu ích để xác nhận tính lặp lại tại một vị trí, nhưng không thay thế một vị trí độc lập khác.

## 5. Thiết kế ngưỡng và cửa sổ đánh giá

### 5.1. Kết hợp số lần thất bại với thời gian

Một phép đo lỗi duy nhất có thể do packet loss ngẫu nhiên hoặc độ trễ nhất thời. Đặt điều kiện dựa trên số lần thất bại liên tiếp hoặc tỷ lệ thất bại trong cửa sổ để tránh page vì một mẫu bất thường.

Ví dụ chính sách minh họa:

- Probe chạy mỗi 30 giây.
- Một vị trí được xem là Unhealthy khi hai lần liên tiếp thất bại.
- Cảnh báo vùng kích hoạt khi ít nhất hai vị trí độc lập trong vùng Unhealthy trong hai phút.
- Cảnh báo diện rộng kích hoạt khi ít nhất hai vùng cùng Unhealthy và SLI tổng thể suy giảm.
- Nếu một vùng chiếm phần lớn traffic hoặc có hành trình quan trọng, dùng ngưỡng theo vùng riêng thay vì đợi quorum toàn cầu.

Đây là giá trị minh họa. Hãy hiệu chỉnh theo độ trễ phát hiện, tần suất lỗi giả, tốc độ phục hồi và SLO thực tế.

### 5.2. Kết hợp với SLI và RUM

Probe thất bại là tín hiệu kỹ thuật. SLI và RUM cho biết mức độ ảnh hưởng tới người dùng. Nên kết hợp:

- Tỷ lệ hành trình synthetic thành công theo vùng.
- Tỷ lệ giao dịch thành công hoặc availability theo khu vực.
- Latency p50/p95/p99 từ người dùng thực.
- Số người dùng hoặc phiên bị ảnh hưởng.
- Tỷ lệ lỗi theo ISP, thiết bị, phiên bản ứng dụng và endpoint.
- SLI tổng thể và error budget burn rate.

Không yêu cầu RUM phải suy giảm mới phát cảnh báo. RUM có thể ít mẫu ở khu vực mới hoặc chậm gửi dữ liệu. Với một luồng quan trọng, quorum synthetic đủ mạnh có thể cần page ngay; RUM dùng để xác nhận phạm vi và mức tác động.

### 5.3. Phân biệt độ trễ của phép đo với độ trễ dịch vụ

Một probe có thể báo timeout vì network path chậm, vì server xử lý chậm hoặc vì timeout cấu hình quá thấp. Lưu riêng các mốc DNS lookup, TCP connect, TLS handshake, time to first byte và thời gian hoàn thành request nếu công cụ hỗ trợ.

Phân rã latency giúp xác định tầng lỗi. Ví dụ, DNS lookup tăng mạnh ở một vùng nhưng TLS và backend latency bình thường có thể hướng tới resolver hoặc DNS path. Nếu thời gian chờ ở backend tăng đồng thời trên nhiều vị trí, khả năng lỗi ứng dụng hoặc dependency phía server cao hơn.

## 6. Ví dụ triển khai với Prometheus và Alertmanager

Giả sử mỗi probe ghi metric trạng thái với nhãn region, location, provider và probe. Metric minh họa có tên synthetic_probe_success, giá trị 1 khi hành trình thành công và 0 khi thất bại. Cấu hình thực tế cần chuẩn hóa label và bảo đảm mỗi probe chỉ có một mẫu mới nhất cho mỗi chu kỳ.

### 6.1. Đếm vị trí thất bại theo vùng

Ví dụ truy vấn PromQL dưới đây đếm số location có mẫu mới nhất báo thất bại trong 2 phút gần đây:

~~~promql
count by (region) (
  max by (region, location) (
    last_over_time(synthetic_probe_success[2m])
  ) == 0
)
~~~

Điều kiện trên chỉ là ví dụ cho metric có mẫu mới nhất và label đúng như mô tả. Trong hệ thống thật, cần xử lý mẫu stale, probe không gửi dữ liệu và trường hợp có nhiều series cho cùng location. Không để một series cũ tiếp tục được tính như kết quả hiện tại.

Một cách theo dõi riêng các probe không có dữ liệu mới là:

~~~promql
absent_over_time(synthetic_probe_success[2m])
~~~

Biểu thức absent trên cho biết metric không xuất hiện trong toàn bộ phạm vi truy vấn; nó không tự xác định agent nào mất kết nối. Để phát hiện theo từng agent, cần metric heartbeat hoặc up riêng có label nhận diện agent/location.

### 6.2. Tách cảnh báo lỗi dịch vụ và lỗi hệ thống quan sát

Không gộp hai loại cảnh báo sau:

- **Probe failure:** agent gửi kết quả hợp lệ cho biết hành trình không thành công.
- **Probe telemetry missing:** agent hoặc pipeline không gửi kết quả đủ mới.

Cảnh báo thứ nhất điều tra đường đi và dịch vụ. Cảnh báo thứ hai điều tra agent, network tới collector hoặc pipeline telemetry. Có thể grouping chúng theo region và service, nhưng runbook và đội nhận có thể khác nhau.

Nếu nhiều agent cùng mất heartbeat, kiểm tra collector hoặc nền tảng giám sát trước khi kết luận toàn bộ dịch vụ hỏng. Nếu agent vẫn heartbeat bình thường và gửi các kết quả thất bại nhất quán, bằng chứng về lỗi đường đi mạnh hơn.

### 6.3. Đưa ngữ cảnh vào alert

Một alert nên có các nhãn và trường mô tả:

~~~yaml
labels:
  service: checkout
  region: ap-southeast
  severity: page
  signal: multi_location_probe_failure

annotations:
  summary: "Checkout thất bại từ nhiều vị trí trong một vùng"
  description: "Ít nhất hai vị trí độc lập báo lỗi trong cửa sổ đánh giá. Kiểm tra DNS, CDN, public ingress và SLI checkout theo vùng."
  runbook_url: "https://runbooks.example.invalid/checkout/multi-location"
~~~

Địa chỉ trong ví dụ chỉ là placeholder. Khi triển khai, thay bằng URL runbook thực và bảo đảm alert có thể liên kết tới dashboard hiển thị từng location, kết quả gần nhất, độ mới dữ liệu, RUM và SLI theo vùng.

Alertmanager có thể group theo service, region và alertname để gom nhiều probe cùng một sự cố. Cấu hình inhibition có thể hạ cảnh báo probe chi tiết khi alert vùng hoặc toàn cục đã được kích hoạt, nhưng vẫn giữ các cảnh báo độc lập như mất telemetry, OOM của probe agent hoặc một thị trường có tác động riêng.

## 7. Định tuyến theo phạm vi sự cố

Cùng một tín hiệu có thể cần đội nhận khác nhau tùy phạm vi:

| Phạm vi | Ví dụ | Đội nhận thường phù hợp |
|---|---|---|
| Một agent | Agent không heartbeat, lỗi gửi metric | Đội observability hoặc nền tảng giám sát |
| Một vị trí/ISP | Một tuyến hoặc resolver bất thường | Đội network/edge cùng người sở hữu probe |
| Một region | Nhiều vị trí trong vùng thất bại, các vùng khác khỏe | Đội trực region, cloud/network và service owner |
| Nhiều region | Nhiều vùng độc lập lỗi, SLI toàn cục giảm | Đội trực dịch vụ, incident commander và đội dependency liên quan |
| Một dependency | DNS, CDN, identity hoặc payment provider lỗi từ nhiều vùng | Đội sở hữu tích hợp và đội trực dịch vụ chịu ảnh hưởng |

Định tuyến nên dựa trên service ownership, region, signal type và severity. Mỗi alert cần có owner, runbook, dashboard và escalation path. Không gửi mọi cảnh báo probe cho một đội chung nếu đội đó không thể hành động với từng loại lỗi.

## 8. Grouping, inhibition và xử lý sự cố đồng thời

### 8.1. Grouping

Gộp alert theo service, region và loại hành trình để tránh một notification cho mỗi probe. Ví dụ, mười probe của checkout cùng thất bại ở region A có thể tạo một nhóm alert vùng A với danh sách location lỗi và số probe hợp lệ.

Không group quá rộng chỉ theo service nếu vùng lỗi có thể cần đội nhận khác nhau. Một lỗi riêng ở region B có thể bị che trong nhóm toàn cầu và làm chậm phản ứng của đội sở hữu vùng đó.

### 8.2. Inhibition

Dùng inhibition khi alert cấp cao đã giải thích đầy đủ các alert cấp thấp hơn. Ví dụ, khi một region được xác nhận mất kết nối diện rộng, có thể hạ các alert endpoint con trong cùng region để giảm trùng lặp.

Không inhibition:

- Alert mất telemetry của probe agent nếu đó là lỗi giám sát riêng.
- Alert ở region khác khi nguyên nhân có thể độc lập.
- Alert về một hành trình quan trọng có tác động khác biệt.
- Alert dependency nếu nó giúp xác định nguyên nhân gốc mà alert tổng hợp không thể hiện.

### 8.3. Silence

Silence một probe trong bảo trì cần giới hạn theo agent/location và có thời hạn. Trong khi đó, các probe khác trong cùng region vẫn tiếp tục quan sát. Nếu bảo trì làm giảm số probe hợp lệ xuống dưới mức cần thiết cho quorum, dashboard và alert phải thể hiện rõ mức độ giảm độ tin cậy.

Không silence toàn bộ cảnh báo của một region chỉ vì một agent đang được nâng cấp. Ghi change ID, người chịu trách nhiệm, thời điểm hết hạn và kiểm tra lại sau bảo trì.

## 9. Ví dụ: xác định lỗi riêng của probe hay sự cố vùng

Một dịch vụ checkout có ba region: Singapore, Tokyo và Frankfurt. Mỗi region có ba probe độc lập, trong đó có hai nhà cung cấp mạng. Synthetic check chạy mỗi 30 giây.

**Tình huống A: một probe Singapore thất bại**

Hai probe còn lại tại Singapore vẫn thành công; Tokyo và Frankfurt bình thường; RUM không cho thấy lỗi tăng. Agent thất bại vẫn heartbeat nhưng báo DNS timeout. Hệ thống tạo cảnh báo mức thấp cho đội observability/network để kiểm tra resolver và ISP. Chưa page đội checkout vì chưa có bằng chứng dịch vụ bị ảnh hưởng rộng.

**Tình huống B: hai probe Singapore thất bại**

Hai probe dùng hai mạng khác nhau cùng báo TLS timeout; probe thứ ba vẫn thành công. RUM bắt đầu cho thấy latency tăng ở một nhóm người dùng Singapore. Đây có thể là lỗi theo vùng hoặc edge. Cảnh báo vùng được gửi tới đội trực region và đội sở hữu checkout; dashboard hiển thị từng location, TLS timing và SLI khu vực.

**Tình huống C: cả ba region cùng thất bại**

Các probe độc lập ở Singapore, Tokyo và Frankfurt cùng báo lỗi nghiệp vụ sau khi TLS thành công. RUM và server-side error rate cũng suy giảm. Đây là bằng chứng mạnh về lỗi diện rộng hoặc shared dependency. Cảnh báo toàn cục được page đội trực checkout và incident commander; các alert endpoint lặp lại được grouping, alert probe telemetry vẫn giữ riêng.

**Tình huống D: tất cả probe mất dữ liệu**

Không có kết quả mới, nhưng cũng không có heartbeat từ agent. Không kết luận dịch vụ checkout đã hỏng. Tạo cảnh báo telemetry missing tới đội observability, đồng thời kiểm tra nguồn độc lập như RUM và server-side SLI để xác định dịch vụ có đang bị ảnh hưởng không.

Ví dụ cho thấy chính sách nhiều vị trí cần giữ được khác biệt giữa lỗi dịch vụ, lỗi đường mạng, lỗi probe và lỗi pipeline giám sát.

## 10. Runbook khi cảnh báo đa vị trí kích hoạt

Người trực có thể đi theo trình tự sau:

1. **Kiểm tra độ mới dữ liệu:** xác nhận timestamp, số probe hợp lệ, số probe Unknown và heartbeat của agent.
2. **Xác định phạm vi:** xem location, region, provider, ISP, resolver và endpoint nào đang lỗi.
3. **Kiểm tra tính độc lập:** xác định các probe thất bại có dùng chung mạng, resolver, cloud hoặc pipeline không.
4. **So sánh đường đi:** kiểm tra DNS, TCP, TLS, CDN/edge, ingress, backend và dependency theo từng vị trí.
5. **Đối chiếu trải nghiệm người dùng:** xem RUM, traffic, error rate, latency và tỷ lệ giao dịch thành công theo vùng.
6. **Xác định loại sự cố:** probe đơn lẻ, network/ISP, region, shared dependency, toàn cục hoặc telemetry pipeline.
7. **Định tuyến và giảm tác động:** gọi đúng đội, áp dụng runbook vùng hoặc dependency, chuyển traffic nếu kiến trúc và quy trình cho phép.
8. **Xác minh phục hồi:** chờ probe ở các vị trí bị ảnh hưởng thành công trở lại, kiểm tra SLI/RUM và xác nhận không còn vùng bị bỏ sót.
9. **Ghi nhận:** lưu timeline, vị trí, provider, mẫu lỗi, quyết định quorum và các thay đổi alert/silence.

Checklist vận hành:

- [ ] Có kết quả mới từ đủ số probe cần thiết.
- [ ] Phân biệt Healthy, Unhealthy và Unknown.
- [ ] Biết các probe thất bại có độc lập về mạng và resolver hay không.
- [ ] Xác định phạm vi location/region/endpoint.
- [ ] Đối chiếu RUM, SLI và số người dùng bị ảnh hưởng.
- [ ] Quorum và trọng số phù hợp với phân bố người dùng và mức quan trọng nghiệp vụ.
- [ ] Alert được grouping và route tới đúng owner.
- [ ] Inhibition không che lỗi độc lập; silence có giới hạn và hết hạn.
- [ ] Runbook, dashboard và đường escalation có thể truy cập.
- [ ] Xác minh phục hồi trên cả probe và trải nghiệm người dùng.

## 11. Những sai lầm thường gặp

**Dùng đa số phiếu mà không xét tính độc lập.** Nhiều probe chung resolver hoặc cloud có thể cùng hỏng vì một nguyên nhân. Đánh giá provider, ISP, DNS và đường egress trước khi chọn quorum.

**Coi Unknown là Healthy.** Agent không gửi dữ liệu không chứng minh dịch vụ hoạt động. Hiển thị riêng số probe hợp lệ và số probe mất dữ liệu.

**Đợi quorum toàn cầu mới cảnh báo.** Một region có thể mất dịch vụ hoàn toàn trong khi các region khác khỏe. Đặt điều kiện cảnh báo riêng cho vùng và hành trình quan trọng.

**Page vì một probe lỗi mà không có ngữ cảnh.** Kiểm tra agent, resolver, route và nguồn telemetry độc lập. Tuy nhiên, nếu probe đó đại diện cho một nhóm người dùng quan trọng, vẫn cần cảnh báo có phạm vi phù hợp.

**Chỉ kiểm tra endpoint đơn giản.** HTTP 200 của trang chủ không chứng minh checkout, đăng nhập hoặc thanh toán hoạt động. Probe theo hành trình và xác nhận kết quả nghiệp vụ.

**Silence toàn vùng trong bảo trì.** Giữ các probe còn lại hoạt động và hiển thị rõ độ bao phủ giảm. Không để maintenance window che SLO hoặc lỗi độc lập.

**Không đo lường chất lượng chính sách quorum.** Theo dõi số alert bị loại, độ trễ phát hiện, false positive, false negative và số sự cố chỉ ảnh hưởng một nhóm người dùng. Điều chỉnh chính sách khi phân bố traffic hoặc kiến trúc thay đổi.

## 12. Nguyên tắc cần nhớ

Kết hợp quan sát từ nhiều vị trí để hiểu phạm vi và đường đi của lỗi. Chuẩn hóa kết quả thành Healthy, Unhealthy và Unknown; chỉ dùng dữ liệu mới và phân biệt mất telemetry với lỗi dịch vụ. Chọn quorum dựa trên tính độc lập, phân bố người dùng, mức quan trọng nghiệp vụ và mục tiêu phát hiện. Kết hợp synthetic probe với RUM, SLI backend và telemetry dependency để xác nhận tác động.

Cảnh báo cần giữ được ba cấp độ: lỗi của điểm đo, lỗi theo vùng và lỗi diện rộng. Grouping giảm notification trùng lặp; inhibition chỉ hạ cảnh báo đã được giải thích; silence phải có phạm vi, chủ sở hữu và thời hạn. Khi một vị trí duy nhất thất bại, hãy điều tra đúng đường quan sát và nhóm người dùng mà nó đại diện, thay vì mặc định toàn dịch vụ hỏng hoặc bỏ qua tín hiệu đó.
