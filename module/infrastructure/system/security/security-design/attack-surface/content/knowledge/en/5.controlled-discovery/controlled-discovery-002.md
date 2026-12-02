# Active discovery

Active discovery là hoạt động chủ động gửi truy vấn hoặc gói tin đến các tài sản trong phạm vi được ủy quyền để xác minh tài sản, dịch vụ, giao diện và khả năng tiếp cận của chúng. Kết quả có thể cho biết một hostname phân giải về địa chỉ nào, máy chủ có phản hồi trên cổng nào, dịch vụ nào đang cung cấp endpoint HTTPS hoặc một API có thể truy cập từ vùng mạng kiểm tra.

Trong quản lý attack surface, active discovery giúp kiểm chứng inventory và phát hiện những điểm tiếp cận chưa được ghi nhận. Một tài sản có thể không xuất hiện trong CMDB nhưng vẫn phản hồi trên mạng; một cấu hình firewall có thể cho phép cổng nhưng dịch vụ phía sau đã dừng; một endpoint backend có thể được công khai gián tiếp qua load balancer. Chủ động kiểm tra từ các vị trí mạng đã xác định giúp làm rõ sự khác biệt giữa cấu hình dự kiến và trạng thái quan sát được.

Active discovery tạo lưu lượng thực tế và có thể kích hoạt log, cảnh báo, rate limit hoặc hành vi xử lý của ứng dụng. Vì vậy, mỗi hoạt động phải có phạm vi, phương pháp, giới hạn, thời gian và điều kiện dừng rõ ràng. Mục tiêu là thu thập bằng chứng cần thiết để quản lý tài sản và giảm rủi ro, không tạo tải hoặc thay đổi trạng thái hệ thống ngoài kế hoạch.

## 1. Active discovery là gì?

Active discovery là quá trình gửi một phép thử có chủ đích đến một tài sản hoặc điểm cuối rồi quan sát phản hồi. Phép thử có thể là truy vấn DNS, kết nối TCP, datagram UDP, yêu cầu HTTP, bắt tay TLS hoặc truy vấn API được công bố. Kết quả được dùng để xác nhận một thuộc tính cụ thể như hostname đang hoạt động, cổng có thể tiếp cận, dịch vụ phản hồi hay chứng thư đang được trình bày.

Ví dụ:

- Truy vấn DNS cho một hostname đã biết để xác minh A, AAAA hoặc CNAME.
- Kết nối đến TCP 443 của một máy chủ được phép kiểm tra để xác nhận HTTPS có thể tiếp cận từ mạng kiểm tra.
- Gửi yêu cầu HTTP `HEAD` đến một health endpoint được chỉ định để xác nhận dịch vụ phản hồi.
- Thực hiện TLS handshake để ghi nhận chứng thư, hostname và phiên bản giao thức được thương lượng.
- Gọi một API health hoặc metadata endpoint đã được tài liệu hóa bằng tài khoản thử nghiệm được cấp.

Active discovery thường trả lời câu hỏi “từ vị trí này, tại thời điểm này, tài sản phản hồi như thế nào?”. Nó không tự chứng minh mọi đường truy cập đều đã được tìm thấy, cũng không xác nhận toàn bộ cấu hình nội bộ.

### Phân biệt passive discovery và active discovery

| Tiêu chí | Passive discovery | Active discovery |
|---|---|---|
| Cách thu thập | Phân tích dữ liệu đã tồn tại như DNS logs, flow logs, CMDB, cloud audit logs | Chủ động gửi truy vấn, kết nối hoặc yêu cầu đến mục tiêu |
| Tác động lên mục tiêu | Thường không tạo lưu lượng mới đến dịch vụ được quan sát | Tạo lưu lượng và có thể kích hoạt xử lý ở mục tiêu |
| Góc nhìn | Phụ thuộc vào nơi log hoặc telemetry được thu thập | Phụ thuộc vào vị trí scanner hoặc máy thực hiện truy vấn |
| Điểm mạnh | Có thể quan sát hoạt động theo thời gian và phát hiện tài sản từ sự kiện thực tế | Xác minh khả năng phản hồi và tiếp cận ở thời điểm kiểm tra |
| Giới hạn | Có thể thiếu tài sản chưa phát sinh lưu lượng hoặc không nằm trong nguồn log | Có thể bỏ sót tài sản bị chặn, tắt, chỉ hoạt động theo lịch hoặc chỉ truy cập từ vùng khác |

Hai phương pháp bổ trợ cho nhau. Passive discovery giúp hình thành danh sách mục tiêu và hiểu lịch sử hoạt động; active discovery xác minh có kiểm soát một số thuộc tính tại thời điểm kiểm tra. Nên liên kết kết quả của cả hai thay vì coi một phương pháp là nguồn đầy đủ duy nhất.

## 2. Active discovery khác gì vulnerability scanning và penetration testing?

Các hoạt động này có thể dùng chung một số công cụ nhưng khác mục tiêu và mức độ tác động.

- **Active discovery:** xác định tài sản, endpoint, cổng, dịch vụ, giao thức và khả năng tiếp cận. Phép thử thường tập trung vào nhận diện và xác minh.
- **Vulnerability scanning:** so sánh phiên bản, cấu hình hoặc phản hồi với dấu hiệu của lỗ hổng đã biết. Một số kiểm tra có thể gửi payload đặc thù và cần giới hạn cẩn thận.
- **Penetration testing:** đánh giá khả năng khai thác và tác động của điểm yếu theo kịch bản, phạm vi và quy tắc kiểm thử được phê duyệt.

Một lần nhận diện dịch vụ trên TCP 443 không có nghĩa đã thực hiện vulnerability scan. Một cổng đang mở cũng không chứng minh có lỗ hổng. Khi phát hiện dấu hiệu đáng ngờ, hãy ghi nhận bằng chứng và chuyển sang quy trình đánh giá tiếp theo có phạm vi phù hợp; không tự mở rộng phép thử sang khai thác hoặc thay đổi dữ liệu.

## 3. Xác định mục tiêu và câu hỏi cần trả lời

Trước khi chọn công cụ, hãy viết rõ câu hỏi cần xác minh. Câu hỏi tốt giúp chọn phương pháp tối thiểu cần thiết và giới hạn tác động.

Ví dụ:

| Câu hỏi | Phép kiểm tra phù hợp | Kết quả mong đợi |
|---|---|---|
| Hostname đã biết có phân giải không? | Truy vấn DNS A/AAAA/CNAME | Bản ghi và thời điểm trả lời |
| Một máy chủ có nhận TCP trên cổng dịch vụ không? | Kết nối TCP đến danh sách cổng được duyệt | Trạng thái từ vị trí kiểm tra |
| Dịch vụ nào phản hồi trên cổng? | Service detection có giới hạn | Fingerprint và mức độ tin cậy |
| Endpoint HTTPS trình bày chứng thư nào? | TLS handshake | Subject, SAN, issuer, validity và giao thức |
| API health có hoạt động không? | Gọi đúng endpoint tài liệu hóa | HTTP status, thời gian phản hồi và nội dung tối thiểu |
| Một dịch vụ nội bộ có thể truy cập từ subnet ứng dụng không? | Kiểm tra từ một máy kiểm tra trong subnet được duyệt | Kết quả theo đúng góc nhìn mạng |
| Listener frontend chuyển tiếp đến đâu? | Đối chiếu listener và target configuration, sau đó xác minh có kiểm soát | Quan hệ frontend/backend |

Không dùng một phép thử rộng để trả lời nhiều câu hỏi không liên quan. Chọn mục tiêu, nguồn kiểm tra, giao thức và dữ liệu cần lưu trước khi thực hiện.

## 4. Xác định phạm vi và quyền kiểm tra

Phạm vi là điều kiện quan trọng nhất của active discovery. Cần có xác nhận rằng người thực hiện được phép kiểm tra các tài sản và giao diện được liệt kê. Quyền truy cập vào một mạng hoặc tài khoản không tự động có nghĩa là được phép quét mọi tài sản có thể định tuyến từ đó.

Một kế hoạch phạm vi nên ghi rõ:

- **Tổ chức và người phê duyệt:** đơn vị sở hữu tài sản, người chịu trách nhiệm và đầu mối vận hành.
- **Mục tiêu:** hostname, IP, CIDR, cloud resource ID, API hoặc dịch vụ cụ thể.
- **Môi trường:** production, staging, development, sandbox hoặc disaster recovery.
- **Góc nhìn:** Internet, VPN, subnet ứng dụng, mạng quản trị hoặc vị trí scanner khác.
- **Giao thức và phép thử:** DNS, TCP, UDP, HTTP, TLS, API hoặc kiểm tra cấu hình read-only.
- **Giới hạn:** cổng được phép, tốc độ, số kết nối đồng thời, timeout, retry và thời lượng.
- **Thời gian:** cửa sổ kiểm tra, múi giờ và khoảng thời gian thông báo trước.
- **Loại trừ:** hệ thống bên thứ ba, thiết bị công nghiệp, dịch vụ nhạy cảm hoặc tài sản chưa được phê duyệt.
- **Xử lý sự cố:** người liên hệ, điều kiện dừng, cách báo cáo và phương án khôi phục nếu có tác động.

Với tài sản bên thứ ba, cần có sự cho phép phù hợp từ bên có thẩm quyền. Không suy rộng phạm vi từ domain chính sang toàn bộ hạ tầng của nhà cung cấp hoặc từ một IP sang các địa chỉ lân cận.

### Ví dụ ma trận phạm vi

| Hạng mục | Ví dụ minh họa |
|---|---|
| Mục tiêu | `api.example.test`, `192.0.2.10` |
| Môi trường | Staging |
| Nguồn kiểm tra | Máy scanner trong subnet kiểm thử |
| Phép thử | DNS lookup, TCP 443 và HTTP HEAD `/health` |
| Giới hạn | Một mục tiêu, một yêu cầu health, timeout ngắn, không brute force |
| Loại trừ | Production database, hệ thống nhà cung cấp |
| Cửa sổ | Khung giờ đã được owner xác nhận |
| Điều kiện dừng | Tăng lỗi ứng dụng, cảnh báo vận hành hoặc yêu cầu từ owner |

Các hostname và IP trong ví dụ là giá trị dành cho tài liệu. Thay bằng mục tiêu cụ thể đã được phê duyệt khi thực hiện công việc thực tế.

## 5. Chuẩn bị trước khi gửi probe

Chuẩn bị tốt giúp giảm lưu lượng thừa và tránh kết luận sai.

**Làm rõ danh sách mục tiêu.** Chuẩn hóa hostname, IP, CIDR, port, protocol và resource ID. Loại bỏ bản ghi trùng, xác định địa chỉ IPv4/IPv6 và kiểm tra mục tiêu có nằm trong phạm vi đã duyệt hay không.

**Chọn điểm quan sát.** Xác định máy kiểm tra đặt ở đâu, có đi qua VPN, proxy, NAT hoặc firewall nào và DNS resolver nào được sử dụng. Kết quả chỉ có ý nghĩa khi biết góc nhìn mạng.

**Kiểm tra trạng thái vận hành.** Xác nhận cửa sổ kiểm tra, tải hệ thống, lịch backup, batch job, triển khai và các hoạt động nhạy cảm khác. Không kiểm tra khi owner yêu cầu hoãn hoặc hệ thống đang trong tình trạng không ổn định.

**Cấu hình giới hạn.** Chọn timeout, retry, tốc độ và concurrency phù hợp. Bắt đầu với một số ít mục tiêu hoặc một endpoint đại diện, xem kết quả rồi mới mở rộng trong phạm vi đã duyệt.

**Chuẩn bị ghi nhận.** Ghi thời gian bắt đầu, người thực hiện, scanner/source IP, công cụ và phiên bản, cấu hình kiểm tra, danh sách mục tiêu, ticket phê duyệt và nơi lưu kết quả.

**Thông báo đúng người.** Đầu mối SOC, NOC hoặc nhóm ứng dụng cần biết hoạt động kiểm tra khi quy trình tổ chức yêu cầu, để phân biệt hoạt động được duyệt với hành vi bất thường và phản ứng đúng nếu phát sinh tác động.

## 6. Các lớp active discovery

Active discovery có thể được triển khai theo từng lớp từ định danh đến dịch vụ. Không nhất thiết thực hiện tất cả lớp cho mọi mục tiêu; chọn lớp phù hợp với câu hỏi và quyền được cấp.

### DNS và định danh mạng

Với hostname đã biết, truy vấn A, AAAA, CNAME và các record liên quan để xác minh ánh xạ. Có thể kiểm tra nhiều resolver hoặc authoritative source khi cần làm rõ sự khác biệt. Ghi lại TTL, thời điểm truy vấn, resolver và câu trả lời.

Ví dụ truy vấn một hostname thuộc phạm vi:

```bash
dig api.example.test A
dig api.example.test AAAA
dig api.example.test CNAME
```

Kết quả DNS không chứng minh dịch vụ đang hoạt động. Một record có thể trỏ đến IP cũ, CDN, load balancer hoặc dịch vụ dùng chung. Cần liên kết với inventory cloud và phép xác minh tiếp theo.

### TCP và UDP

Kiểm tra TCP có thể xác minh một kết nối đến cổng đích có được thiết lập từ vị trí scanner hay không. Với UDP, dịch vụ có thể không phản hồi probe không hợp lệ nên trạng thái thường khó kết luận hơn. Hãy giới hạn port list và tốc độ theo kế hoạch.

Ví dụ kiểm tra một host tài liệu trên ba cổng TCP đã chỉ định:

```bash
nmap -sT -sV -T2 --max-retries 1 --host-timeout 2m -p 22,80,443 192.0.2.10
```

Lệnh minh họa kết nối TCP và nhận diện dịch vụ với nhịp thận trọng trên một mục tiêu. `192.0.2.10` là địa chỉ dành cho tài liệu, không phải mục tiêu thực. Trong môi trường thật, chỉ thay bằng host được phê duyệt. Không mở rộng sang toàn bộ subnet, không bật script kiểm tra lỗ hổng hoặc khai thác nếu công việc chỉ được duyệt cho discovery.

Với UDP, hãy chọn một số cổng và dịch vụ đã biết, kiểm tra trong cửa sổ cho phép và diễn giải trạng thái `open|filtered` thận trọng. Kết hợp kết quả scanner với listener trên host, log và cấu hình mạng nếu cần.

### HTTP và HTTPS

HTTP discovery có thể xác minh status code, redirect, header, TLS endpoint và nội dung health tối thiểu. Ưu tiên endpoint được công bố trong tài liệu hoặc service catalog. Tránh gửi payload không cần thiết hoặc thử hàng loạt đường dẫn ngẫu nhiên.

Ví dụ gửi yêu cầu HEAD đến health endpoint:

```bash
curl --head --max-time 5 --connect-timeout 3 https://api.example.test/health
```

Ghi nhận hostname, thời điểm, status code, redirect và thời gian phản hồi. Không lưu cookie, token hoặc body chứa dữ liệu nhạy cảm vào báo cáo. Một status `401` hoặc `403` vẫn có thể chứng minh endpoint đang tồn tại và có kiểm soát truy cập; không đồng nghĩa dịch vụ không hoạt động.

### TLS và chứng thư

TLS discovery xác minh dịch vụ có thể bắt tay và chứng thư được trình bày. Có thể ghi subject, Subject Alternative Name (SAN), issuer, thời hạn, chain và phiên bản giao thức. Ví dụ:

```bash
openssl s_client -connect api.example.test:443 -servername api.example.test -brief
```

Lệnh minh họa một TLS handshake đến hostname và cổng cụ thể. Sử dụng hostname trong SNI để kiểm tra đúng virtual host. Kết quả handshake không thay thế việc đánh giá cấu hình TLS đầy đủ hoặc kiểm tra trust store trên client.

### API và giao diện ứng dụng

Ưu tiên API được liệt kê trong OpenAPI/Swagger, service catalog, gateway hoặc tài liệu nội bộ. Dùng tài khoản thử nghiệm có quyền tối thiểu để gọi endpoint health hoặc metadata đã được phê duyệt. Ghi route, method, status, auth requirement và service owner.

Không tự động dò đường dẫn ẩn, thử credential, enumerate user hoặc gửi payload khai thác khi phạm vi chỉ cho phép active discovery. Nếu phát hiện endpoint không được ghi nhận, xác minh với owner trước khi mở rộng kiểm tra.

### Cloud control plane và nền tảng

Khi có quyền đọc, có thể truy vấn cloud control plane để lấy listener, public IP, security group, firewall, load balancer, endpoint, network interface và resource metadata. Đây là discovery chủ động qua API quản trị, thường ít gây tác động đến workload hơn việc gửi probe đến từng dịch vụ, nhưng vẫn cần giới hạn quyền, account và region.

Kết hợp cấu hình cloud với kiểm tra từ mạng để phân biệt policy cho phép với khả năng tiếp cận thực tế. Ghi lại account, project, region, resource ID và thời điểm lấy dữ liệu.

## 7. Kiểm soát tốc độ và tác động

Tốc độ kiểm tra cần phù hợp với độ nhạy của mục tiêu. Nhiều kết nối đồng thời, timeout ngắn và retry dày có thể tạo tải, làm đầy connection pool, kích hoạt hệ thống chống xâm nhập hoặc làm sai lệch số liệu vận hành.

Các biện pháp kiểm soát gồm:

- Bắt đầu với một mục tiêu hoặc một nhóm nhỏ đã duyệt.
- Dùng timeout hữu hạn và số lần retry thấp.
- Giới hạn số kết nối đồng thời và tốc độ gửi probe.
- Chia batch, tạo khoảng nghỉ giữa các nhóm nếu cần.
- Chỉ kiểm tra port hoặc endpoint liên quan đến câu hỏi.
- Tránh kiểm tra lặp lại quá thường xuyên nếu trạng thái không thay đổi.
- Theo dõi latency, error rate, CPU, connection count và cảnh báo vận hành khi có thể.
- Không dùng credential quản trị hoặc truy vấn dữ liệu lớn để nhận diện một dịch vụ.

Đối với production, chọn phương pháp ít tác động nhất có thể và phối hợp với owner. Một yêu cầu health đơn lẻ có thể đủ để xác minh endpoint; không cần tải xuống toàn bộ dữ liệu hoặc thực hiện thao tác ghi.

### Điều kiện dừng

Tạm dừng ngay khi xuất hiện một trong các tình huống đã được quy định trước, chẳng hạn:

- Owner, SOC hoặc NOC yêu cầu dừng.
- Tỷ lệ lỗi, latency hoặc tải vượt ngưỡng theo dõi.
- Scanner gửi lưu lượng đến tài sản ngoài phạm vi.
- Phát hiện hệ thống không ổn định hoặc đang có sự cố.
- Tài khoản thử nghiệm bị khóa hoặc dịch vụ kích hoạt cơ chế bảo vệ bất thường.
- Phép thử có dấu hiệu gây thay đổi dữ liệu hoặc trạng thái ngoài dự kiến.

Ghi thời điểm dừng, mục tiêu liên quan, lưu lượng đã gửi và người được thông báo. Không tiếp tục bằng cách thay đổi nguồn, công cụ hoặc tốc độ để vượt qua biện pháp chặn.

## 8. Diễn giải kết quả và độ tin cậy

Kết quả active discovery là bằng chứng có giới hạn theo thời điểm, vị trí và phương pháp. Một lần không nhận được phản hồi có thể do firewall, route, DNS, timeout, service downtime hoặc giới hạn scanner. Không nên chuyển ngay thành kết luận “không tồn tại”.

Hãy phân biệt:

| Kết quả | Diễn giải phù hợp |
|---|---|
| Confirmed responsive | Có phản hồi hợp lệ từ mục tiêu theo phép thử đã xác định |
| Confirmed service | Đã xác minh dịch vụ bằng fingerprint, cấu hình hoặc phản hồi ứng dụng |
| Reachable from vantage point | Có thể tiếp cận từ đúng nguồn kiểm tra được ghi nhận |
| No response | Không nhận được phản hồi trong điều kiện kiểm tra; nguyên nhân chưa rõ |
| Filtered/blocked | Có bằng chứng hoặc phản hồi cho thấy lưu lượng bị lọc/chặn từ góc nhìn đó |
| DNS unresolved | Resolver không trả về kết quả phù hợp tại thời điểm kiểm tra |
| Unknown | Bằng chứng chưa đủ hoặc nguồn dữ liệu mâu thuẫn |

Độ tin cậy có thể được phân loại:

- **Cao:** nhiều nguồn độc lập nhất quán, ví dụ host listener, cloud configuration và kết quả kết nối cùng xác nhận một dịch vụ.
- **Trung bình:** một nguồn trực tiếp xác nhận, nhưng chưa có đối chiếu hoặc chỉ quan sát từ một góc nhìn.
- **Thấp:** chỉ có suy đoán từ tên cổng, DNS cũ, banner không rõ hoặc dữ liệu không còn mới.

Ghi rõ bằng chứng hỗ trợ và phần chưa được xác minh. Không biến fingerprint thành kết luận chắc chắn về phiên bản hoặc lỗ hổng nếu phản hồi không đủ tin cậy.

## 9. Chuẩn hóa dữ liệu và cập nhật inventory

Sau khi thu thập, chuẩn hóa kết quả để có thể so sánh giữa lần chạy và liên kết với asset inventory.

Các trường nên lưu:

| Nhóm | Trường gợi ý |
|---|---|
| Mục tiêu | Hostname, IP, resource ID, môi trường, asset ID |
| Phép thử | DNS/TCP/UDP/HTTP/TLS/API, port hoặc endpoint, cấu hình probe |
| Nguồn quan sát | Scanner ID, source IP, network zone, resolver |
| Kết quả | Status, service fingerprint, HTTP status, certificate metadata |
| Thời gian | Started_at, observed_at, duration, timezone |
| Công cụ | Tên, phiên bản, cấu hình hoặc profile được dùng |
| Bằng chứng | Scan ID, log tham chiếu, output đã làm sạch |
| Chất lượng | Confidence, limitation, conflict, verification status |
| Trách nhiệm | Owner, ticket, trạng thái xử lý, ngày rà soát |

Ví dụ một bản ghi kết quả:

```yaml
discovery_id: staging-api-https-2026-11-28
asset_id: staging-api
target:
  hostname: api.example.test
  address: 192.0.2.10
probe:
  type: https_head
  endpoint: /health
  source_zone: approved-test-vnet
result:
  status: responsive
  http_status: 200
  reachable_from: approved-test-vnet
confidence: high
limitations:
  - Only the documented health endpoint was checked
evidence:
  tool: curl
  observed_at: 2026-11-28T09:00:00Z
owner: application-platform
```

Ví dụ chỉ minh họa schema. Không lưu nội dung response nhạy cảm hoặc header chứa credential. Kết quả mới nên được liên kết với tài sản hiện có; nếu không tìm được asset tương ứng, tạo bản ghi cần xác minh thay vì tự động tạo tài sản đã được xác nhận.

### Đối soát với cấu hình dự kiến

So sánh kết quả với service catalog, CMDB, IaC, cloud inventory, DNS và firewall policy. Có thể phân loại sai lệch:

- **Asset mới:** mục tiêu phản hồi nhưng chưa có bản ghi inventory.
- **Endpoint mới:** tài sản đã biết nhưng xuất hiện cổng hoặc route mới.
- **Exposure drift:** cấu hình hoặc khả năng tiếp cận khác với trạng thái được duyệt.
- **Service mismatch:** dịch vụ thực tế khác với mô tả hoặc mục đích được ghi.
- **Stale record:** bản ghi cũ không còn được xác nhận qua các nguồn hiện tại.
- **Unresolved:** dữ liệu chưa đủ để kết luận hoặc các nguồn mâu thuẫn.

Không tự động xóa tài sản hoặc đánh dấu cổng đã đóng chỉ vì một lần kiểm tra không nhận được phản hồi. Cần đối chiếu nguồn khác, kiểm tra trạng thái vận hành và xác minh với owner.

## 10. Quy trình active discovery lặp lại

Một quy trình có thể được triển khai theo các bước sau:

1. **Nhận yêu cầu và xác nhận quyền:** kiểm tra người phê duyệt, mục tiêu, giới hạn và tài sản loại trừ.
2. **Đặt câu hỏi:** xác định thuộc tính cần xác minh và bằng chứng cần thu thập.
3. **Chuẩn bị mục tiêu:** chuẩn hóa hostname/IP/resource ID, xác định vị trí scanner và kiểm tra trùng lặp.
4. **Chọn probe:** chọn DNS, TCP/UDP, HTTP/TLS, API hoặc cloud read-only phù hợp.
5. **Cấu hình giới hạn:** đặt timeout, retry, tốc độ, concurrency, thời lượng và điều kiện dừng.
6. **Thử trên mẫu nhỏ:** kiểm tra một số mục tiêu đại diện, đánh giá tác động và chất lượng kết quả.
7. **Thực hiện trong phạm vi:** lưu cấu hình, thời gian, nguồn và kết quả.
8. **Xác minh và đối soát:** so sánh với nguồn khác, phân loại độ tin cậy và đánh dấu sai lệch.
9. **Chuyển phát hiện:** giao owner xử lý, bổ sung ticket và mức ưu tiên theo exposure/tác động.
10. **Kiểm tra lại:** sau khắc phục, lặp lại đúng phép thử để xác nhận thay đổi.
11. **Cập nhật inventory:** lưu kết quả, bằng chứng, thời điểm và giới hạn quan sát.

Quy trình này nên được tích hợp vào quản lý thay đổi và vận hành bảo mật. Với môi trường thay đổi nhanh, có thể chạy discovery theo sự kiện hoặc theo lịch phù hợp; tránh quét liên tục nếu không có câu hỏi mới hoặc giá trị bổ sung.

## 11. Ví dụ thực hành: xác minh một API staging

Nhóm nền tảng muốn xác nhận API staging có đúng là chỉ truy cập được từ mạng kiểm thử. Service catalog ghi hostname `api.example.test`, còn cloud inventory cho biết endpoint đi qua một load balancer. Nhóm có phê duyệt kiểm tra từ hai vị trí: máy scanner trong subnet kiểm thử và một scanner bên ngoài được quản lý.

Nhóm trước tiên truy vấn DNS để xác định record và địa chỉ đích. Tiếp đó, kiểm tra TCP 443 từ hai vị trí, thực hiện TLS handshake và gửi một yêu cầu HEAD đến endpoint health đã được tài liệu hóa. Nhóm đối chiếu kết quả với listener, security group và target group của load balancer.

Kết quả minh họa:

| Phép kiểm tra | Từ subnet kiểm thử | Từ Internet | Diễn giải |
|---|---|---|---|
| DNS lookup | Có record | Có record | Hostname phân giải được từ hai nguồn |
| TCP 443 | Có thể kết nối | Có thể kết nối | Endpoint có thể tiếp cận từ cả hai góc nhìn |
| TLS handshake | Thành công | Thành công | Cùng hostname trình bày chứng thư hợp lệ theo phép thử |
| HTTP HEAD `/health` | 200 | 200 | Health endpoint phản hồi từ cả hai vị trí |

Nhóm phát hiện cấu hình dự kiến chỉ cho phép subnet kiểm thử, nhưng listener hoặc security group thực tế cho phép nguồn rộng hơn. Đây là exposure drift cần owner xác minh. Nhóm không thử truy cập dữ liệu nghiệp vụ hoặc endpoint quản trị. Sau khi owner giới hạn nguồn, nhóm lặp lại đúng phép thử và xác nhận TCP/HTTPS không còn tiếp cận từ Internet trong khi vẫn hoạt động từ subnet kiểm thử.

Ví dụ này cho thấy kết quả cần được hiểu theo từng góc nhìn. Một phép thử từ mạng nội bộ đơn lẻ sẽ không phát hiện việc endpoint đang công khai; một phép thử Internet đơn lẻ cũng không mô tả được những đường truy cập nội bộ hợp lệ.

## 12. Quản lý phát hiện và ưu tiên xử lý

Không phải mọi phản hồi bất ngờ đều là sự cố nghiêm trọng. Cần đánh giá theo exposure, chức năng, dữ liệu, quyền, mức độ quan trọng và mức tin cậy của bằng chứng.

Ưu tiên xác minh sớm khi:

- Endpoint quản trị hoặc database có thể truy cập từ nguồn ngoài dự kiến.
- API hoặc dịch vụ không có trong inventory nhưng phản hồi từ Internet.
- Dịch vụ nhạy cảm không yêu cầu xác thực hoặc có hành vi truy cập vượt phạm vi.
- TLS certificate sai hostname, hết hạn hoặc có cấu hình không phù hợp với baseline.
- Một endpoint mới xuất hiện sau thay đổi mà không có phê duyệt.
- Kết quả cho thấy dịch vụ hoặc phiên bản không khớp với thông tin owner đã khai báo.

Một phát hiện nên có:

- Tài sản và endpoint liên quan.
- Phép thử, nguồn kiểm tra và thời điểm.
- Kết quả quan sát cùng bằng chứng tối thiểu.
- Cấu hình dự kiến và sai lệch thực tế.
- Tác động tiềm năng và mức độ tin cậy.
- Owner, người nhận xử lý, thời hạn và trạng thái.
- Phép thử xác minh sau khắc phục.

Nếu kết quả có thể do scanner hoặc mạng trung gian gây ra, hãy ghi nhận chưa xác định và xác minh bằng nguồn khác. Không gắn nhãn lỗ hổng chỉ dựa trên việc cổng phản hồi hoặc banner tiết lộ tên sản phẩm.

## 13. Giám sát thay đổi và đo hiệu quả

Active discovery có thể là hoạt động định kỳ hoặc được kích hoạt khi có thay đổi. Những sự kiện đáng xem xét gồm:

- Domain, DNS record, public IP hoặc endpoint mới.
- Listener, port mapping, load balancer, ingress hoặc firewall rule thay đổi.
- Tài sản cloud hoặc workload mới được triển khai.
- API route hoặc phiên bản dịch vụ mới được phát hành.
- Thay đổi danh tính, quyền hoặc cấu hình truy cập từ xa.
- Tài sản không còn phản hồi hoặc thay đổi fingerprint so với inventory.
- Ngoại lệ discovery hoặc cổng truy cập tạm thời sắp hết hạn.

Chỉ số có thể dùng:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ tài sản quan trọng được xác minh trong kỳ | Đo độ bao phủ discovery |
| Tỷ lệ mục tiêu có kết quả và nguồn quan sát rõ | Đo khả năng truy vết |
| Số endpoint mới chưa có owner | Đo khoảng trống inventory |
| Số exposure drift được phát hiện | Đo thay đổi so với cấu hình dự kiến |
| Tỷ lệ phát hiện được xác minh từ nhiều nguồn | Đo chất lượng bằng chứng |
| Thời gian từ discovery đến khi owner xác nhận | Đo tốc độ điều phối |
| Thời gian khắc phục endpoint ngoài dự kiến | Đo hiệu quả giảm attack surface |
| Tỷ lệ lần kiểm tra không vượt ngưỡng tác động | Đo chất lượng kiểm soát vận hành |

Chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không tối ưu số lượng probe hoặc số lượng phát hiện bằng cách tăng tốc độ quét. Thành công được đo bằng inventory chính xác hơn, sai lệch được xử lý và khả năng tiếp cận không cần thiết được giảm.

## 14. Sai lầm thường gặp

- **Quét rộng trước khi xác nhận scope:** dễ chạm vào tài sản không được phép hoặc tạo tải ngoài dự kiến.
- **Coi không phản hồi là không tồn tại:** bỏ qua firewall, route, timeout, service downtime và góc nhìn scanner.
- **Chỉ kiểm tra từ một vị trí:** không nhìn thấy sự khác biệt giữa Internet, VPN và mạng nội bộ.
- **Dùng quá nhiều retry hoặc concurrency:** gây tải, kích hoạt bảo vệ và làm sai lệch kết quả.
- **Dựa vào số cổng để kết luận dịch vụ:** cổng có thể chạy giao thức khác hoặc service fingerprint không chắc chắn.
- **Nhầm active discovery với vulnerability scanning:** thực hiện phép thử có tác động cao hơn mục tiêu đã duyệt.
- **Gọi API không được tài liệu hóa hoặc dò đường dẫn hàng loạt:** tạo hành vi ngoài phạm vi và có thể tác động dữ liệu.
- **Không lưu vị trí và thời gian kiểm tra:** khiến kết quả không thể tái hiện hoặc so sánh.
- **Lưu response chứa dữ liệu nhạy cảm:** biến báo cáo discovery thành một nơi lưu trữ dữ liệu không cần thiết.
- **Không kiểm tra lại sau khắc phục:** không biết exposure đã thực sự được giới hạn hay chưa.

## 15. Checklist active discovery có kiểm soát

- [ ] Có người phê duyệt và xác nhận quyền kiểm tra.
- [ ] Hostname, IP, CIDR, resource ID và môi trường được liệt kê rõ.
- [ ] Tài sản loại trừ và hệ thống bên thứ ba được xác định.
- [ ] Câu hỏi, mục tiêu và bằng chứng cần thu thập được viết trước.
- [ ] Vị trí scanner, source IP, resolver và đường mạng được ghi nhận.
- [ ] Giao thức, cổng, endpoint và phương pháp được giới hạn theo mục tiêu.
- [ ] Timeout, retry, tốc độ, concurrency và thời lượng có giới hạn.
- [ ] Cửa sổ kiểm tra, người liên hệ và điều kiện dừng được thống nhất.
- [ ] Thử nghiệm trên mẫu nhỏ trước khi mở rộng.
- [ ] Kết quả được gắn thời gian, nguồn, công cụ và độ tin cậy.
- [ ] Không lưu secret, token hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Sai lệch được đối chiếu với inventory, IaC và cấu hình mạng.
- [ ] Phát hiện được giao owner và ưu tiên theo exposure cùng tác động.
- [ ] Sau khắc phục, lặp lại phép thử phù hợp và cập nhật inventory.

Active discovery có giá trị khi mỗi probe trả lời một câu hỏi rõ ràng và được thực hiện trong phạm vi có kiểm soát. Khi kết quả được gắn với vị trí quan sát, thời điểm, bằng chứng, độ tin cậy và owner, tổ chức có thể xác minh attack surface thực tế, phát hiện exposure drift và ưu tiên giảm những đường tiếp cận không cần thiết.
