# Kiểm tra sức khỏe tại lớp cân bằng tải và tại ứng dụng

Khi triển khai một dịch vụ có nhiều instance, hệ thống cần biết instance nào có thể nhận lưu lượng và instance nào đang lỗi hoặc cần được rút khỏi nhóm phục vụ. Bộ cân bằng tải (load balancer) thường chủ động gửi health check tới các backend. Bản thân ứng dụng cũng có thể cung cấp endpoint sức khỏe để báo trạng thái khởi động, khả năng phục vụ và tình trạng tiến trình.

Hai lớp kiểm tra này liên quan chặt chẽ nhưng có mục đích khác nhau. Kiểm tra ở lớp cân bằng tải quyết định backend có được nhận traffic qua bộ cân bằng tải hay không. Kiểm tra tại ứng dụng phản ánh trạng thái nội bộ của process và khả năng xử lý nghiệp vụ. Nếu thiết kế sai, một dependency chậm có thể làm mọi backend bị loại khỏi pool; ngược lại, backend vẫn được xem là khỏe dù ứng dụng không thể xử lý request.

## 1. Hai vị trí kiểm tra sức khỏe

**Health check tại lớp cân bằng tải** được thực hiện bởi load balancer, reverse proxy, ingress controller hoặc gateway. Thành phần này gửi probe tới địa chỉ và cổng của backend theo chu kỳ, sau đó dùng kết quả để quyết định có tiếp tục chuyển request tới backend hay không.

**Health check tại ứng dụng** được cung cấp bởi chính service, thường qua các endpoint như `/health/live`, `/health/ready` hoặc `/health/startup`. Ứng dụng có thể kiểm tra trạng thái process, quá trình khởi tạo, connection pool, khả năng truy cập dependency hoặc điều kiện nghiệp vụ cần thiết.

| Khía cạnh | Lớp cân bằng tải | Lớp ứng dụng |
|---|---|---|
| Thành phần thực hiện | Load balancer, proxy, ingress hoặc gateway | Process/service hoặc agent nội bộ |
| Đối tượng quan sát | Backend target và khả năng nhận kết nối/request | Trạng thái nội bộ và khả năng xử lý của ứng dụng |
| Tác động khi thất bại | Thường ngừng chọn backend cho traffic mới | Tùy endpoint: báo chưa sẵn sàng, cảnh báo hoặc kích hoạt hành động của orchestrator |
| Phạm vi | Một target, một pool hoặc một nhóm endpoint | Một process, instance hoặc một chức năng của service |
| Giới hạn | Không chứng minh mọi nghiệp vụ đều hoạt động | Không tự chứng minh đường mạng từ client qua load balancer hoạt động |

Ví dụ, `orders-api` có bốn replica phía sau load balancer. Ứng dụng báo readiness thành công khi có thể xử lý request đặt hàng. Load balancer tiếp tục kiểm tra từng replica từ góc nhìn mạng của nó. Nếu một replica không phản hồi health check, load balancer có thể ngừng gửi traffic mới tới replica đó trong khi ba replica còn lại tiếp tục phục vụ.

## 2. Active check và passive check

Load balancer thường dùng **active health check**: tự tạo request hoặc kết nối tới backend theo chu kỳ, không cần chờ traffic thật đi qua. Active check giúp phát hiện backend mới chưa sẵn sàng hoặc backend không phản hồi trong thời gian không có người dùng.

Một số proxy và gateway còn có **passive health check**: quan sát kết quả của traffic thật, chẳng hạn lỗi kết nối, timeout hoặc tỷ lệ phản hồi lỗi. Nếu một backend liên tục thất bại, hệ thống có thể giảm ưu tiên hoặc tạm ngừng chọn backend đó.

| Kiểu kiểm tra | Cách hoạt động | Ưu điểm | Giới hạn |
|---|---|---|---|
| Active | Probe định kỳ từ load balancer tới backend | Có thể phát hiện lỗi ngay cả khi ít traffic; kiểm tra được target mới trước khi đưa vào pool | Tạo traffic kiểm tra; có thể false positive nếu timeout hoặc ngưỡng quá nhạy |
| Passive | Đánh giá kết quả của request thật | Phản ánh đường xử lý thực tế và không cần endpoint probe riêng trong một số hệ thống | Không phát hiện nhanh khi không có traffic; có thể cần nhiều request lỗi mới kết luận backend bất thường |

Hai cơ chế có thể bổ sung cho nhau. Active check xác nhận backend còn phản hồi theo kịch bản đã định; passive check cung cấp thêm tín hiệu về hành vi khi xử lý traffic thực. Không nên coi một lỗi HTTP đơn lẻ là bằng chứng đủ để loại backend nếu lỗi đó có thể do request cụ thể hoặc client gửi dữ liệu không hợp lệ.

## 3. Chọn loại probe phù hợp với lớp mạng

Load balancer có thể kiểm tra backend ở nhiều mức:

- **TCP check:** thử mở kết nối TCP tới địa chỉ và cổng. Nó xác nhận có tiến trình hoặc thiết bị chấp nhận kết nối, nhưng không chứng minh ứng dụng xử lý HTTP hay nghiệp vụ thành công.
- **HTTP check:** gửi request HTTP tới path được cấu hình và đánh giá status code hoặc nội dung phản hồi theo khả năng của nền tảng.
- **HTTPS check:** tương tự HTTP nhưng qua TLS. Cần bảo đảm certificate, SNI, hostname và trust chain phù hợp với cấu hình kiểm tra.
- **Protocol-specific check:** một số hệ thống hỗ trợ probe theo giao thức như gRPC hoặc giao thức riêng của dịch vụ.

Chọn probe ở mức đủ để xác nhận backend có thể phục vụ mục tiêu của pool. Nếu backend là HTTP API, TCP check có thể quá nông: cổng vẫn mở dù event loop bị kẹt. HTTP check tới endpoint readiness thường phản ánh tốt hơn khả năng phục vụ. Tuy nhiên, endpoint cũng cần nhẹ và có hành vi ổn định.

Với HTTPS, health check có thể thất bại do cấu hình TLS sai dù ứng dụng vẫn hoạt động. Cần kiểm tra load balancer gửi đúng `Host` header, SNI và path. Một backend phục vụ nhiều virtual host có thể trả 404 nếu probe không gửi hostname đúng.

## 4. Thiết kế endpoint cho load balancer

Endpoint dành cho load balancer nên có hợp đồng rõ ràng, phản hồi nhanh và không phụ thuộc vào dữ liệu request người dùng. Một endpoint readiness đơn giản có thể trả `200` khi instance sẵn sàng và mã không thành công khi cần ngừng nhận traffic mới.

Ví dụ phản hồi:

```http
GET /health/ready HTTP/1.1
Host: orders.internal

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"status":"ready"}
```

Khi instance đang drain hoặc chưa hoàn tất khởi tạo, endpoint có thể trả `503 Service Unavailable`. Không nên trả `200` cho mọi tình huống chỉ để tránh load balancer loại target. Nếu service không thể xử lý loại request mà pool chuyển tới, tiếp tục nhận traffic sẽ làm tăng lỗi người dùng.

Endpoint health nên tuân theo các nguyên tắc:

- Không yêu cầu đăng nhập người dùng thông thường, nhưng phải giới hạn khả năng truy cập theo network hoặc chính sách bảo mật phù hợp.
- Không trả secret, connection string, hostname nội bộ nhạy cảm, stack trace hoặc chi tiết cấu hình.
- Không thực hiện thao tác ghi dữ liệu, gửi message, thanh toán hoặc side effect.
- Trả phản hồi nhỏ, nhanh, có timeout rõ ràng và không cần tải dữ liệu lớn.
- Dùng status code và schema ổn định; tránh thay đổi nội dung khiến probe không còn khớp.
- Có thể tách endpoint dành cho load balancer khỏi endpoint chẩn đoán chi tiết dành cho vận hành.

Nếu endpoint có kiểm tra dependency, chỉ kiểm tra những dependency thật sự cần để phục vụ loại traffic mà pool chịu trách nhiệm. Một API đọc catalog có thể không cần đánh dấu toàn bộ instance unhealthy chỉ vì hệ thống gửi email đang lỗi.

## 5. Phân biệt readiness, liveness và health check của load balancer

Readiness và liveness thường do orchestrator hoặc nền tảng container sử dụng; health check của load balancer điều khiển việc định tuyến ở một lớp khác.

- **Readiness:** instance có thể nhận công việc mới không? Thất bại thường khiến instance bị loại khỏi endpoint phục vụ, nhưng process vẫn chạy.
- **Liveness:** process có còn khả năng tự tiếp tục không? Thất bại có thể khiến orchestrator restart container.
- **Load balancer health check:** từ vị trí của load balancer, backend có đáp ứng điều kiện để nhận traffic qua pool không?

Các kết quả có thể khác nhau trong một khoảng thời gian. Ví dụ, ứng dụng vừa báo readiness thành công nhưng load balancer chưa hoàn tất probe thành công nên chưa gửi traffic. Ngược lại, load balancer có thể vẫn đánh dấu target healthy trong vài giây sau khi ứng dụng chuyển readiness sang thất bại vì chu kỳ kiểm tra và thời gian cập nhật trạng thái chưa kết thúc.

Không nên dùng liveness endpoint làm health check của load balancer một cách mặc định. Liveness thường chỉ kiểm tra process còn sống; một process có thể sống nhưng chưa sẵn sàng phục vụ. Với backend HTTP, readiness endpoint thường là lựa chọn phù hợp hơn nếu semantics và đường truy cập đã được kiểm tra.

## 6. Cấu hình chu kỳ, timeout và ngưỡng healthy/unhealthy

Load balancer thường có các tham số như:

| Tham số | Ý nghĩa | Ảnh hưởng khi chọn giá trị |
|---|---|---|
| Interval | Khoảng thời gian giữa các lần probe | Quá ngắn làm tăng tải và nhạy với nhiễu; quá dài làm chậm phát hiện lỗi |
| Timeout | Thời gian chờ một probe hoàn tất | Quá ngắn gây false negative; quá dài làm chậm quyết định loại target |
| Unhealthy threshold | Số lần probe thất bại liên tiếp trước khi đánh dấu unhealthy | Ngưỡng thấp phản ứng nhanh nhưng dễ loại nhầm; ngưỡng cao chịu lỗi thoáng qua tốt hơn nhưng phát hiện chậm |
| Healthy threshold | Số lần thành công liên tiếp trước khi đưa target trở lại healthy | Ngăn target chập chờn liên tục vào/ra pool; có thể làm chậm phục hồi traffic |
| Initial/registration delay | Khoảng chờ hoặc quy tắc riêng cho target mới | Cho ứng dụng có thời gian khởi động trước khi bị đánh giá |
| Expected response | Status code, body hoặc protocol response được chấp nhận | Phải khớp với hợp đồng endpoint health |

Ví dụ, một target chỉ được đánh dấu unhealthy sau ba lần probe thất bại liên tiếp. Nếu interval là 10 giây, thời gian phát hiện còn phụ thuộc thời điểm lỗi xảy ra trong chu kỳ và timeout của từng lần probe. Không nên tính thời gian phát hiện chỉ bằng phép nhân interval với threshold rồi bỏ qua timeout và lịch probe thực tế.

Chọn tham số theo latency đo được, thời gian startup, yêu cầu phục hồi và đặc tính nền tảng. Với dịch vụ có lưu lượng lớn, phát hiện nhanh có thể quan trọng; nhưng nếu mọi target cùng chịu một đợt CPU pressure ngắn, probe quá nhạy có thể loại đồng loạt và làm hệ thống mất khả năng phục vụ.

## 7. Xử lý target mới và target đang được rút khỏi pool

Khi thêm target mới, cần bảo đảm ứng dụng đã khởi động và readiness đạt trước khi load balancer gửi traffic. Nền tảng có thể có trạng thái `initial`, `pending`, `healthy` hoặc tương đương. Thời gian đăng ký target và thời gian probe thành công có thể khác nhau.

Khi thay thế target cũ, việc chuyển trạng thái unhealthy không phải lúc nào cũng giống traffic draining. Một số load balancer có cơ chế deregistration delay hoặc connection draining để giữ kết nối hiện tại trong khoảng thời gian nhất định sau khi target bị rút khỏi pool.

Quy trình thay thế nên phối hợp:

1. Tạo target mới và chờ ứng dụng readiness.
2. Chờ load balancer đánh dấu target mới healthy.
3. Bắt đầu rút target cũ khỏi nhóm nhận traffic mới.
4. Chờ thời gian deregistration/drain phù hợp với request và kết nối dài hạn.
5. Xác minh không còn traffic hoặc công việc đang chạy trên target cũ.
6. Dừng instance cũ theo graceful shutdown.

Nếu dừng target cũ trước khi load balancer công nhận target mới healthy, capacity có thể giảm hoặc toàn pool có thể tạm thời không có target phù hợp. Nếu giữ target cũ quá lâu mà không giới hạn, rollout có thể chậm và tốn tài nguyên. Thời gian drain phải phù hợp với request timeout, stream duration và giới hạn của load balancer.

## 8. Tránh false positive và false negative

**False positive** xảy ra khi target bị đánh dấu unhealthy dù vẫn có thể phục vụ. Nguyên nhân có thể là probe timeout quá ngắn, endpoint health bị nghẽn bởi request, network probe đi qua một đường khác với traffic thật hoặc một dependency tùy chọn tạm thời lỗi.

**False negative** xảy ra khi target được đánh dấu healthy dù không thể xử lý request thực tế. Ví dụ, TCP port vẫn mở nhưng worker pool đã chết; endpoint health trả `200` từ một handler tĩnh trong khi route nghiệp vụ bị lỗi; hoặc probe dùng `Host` khác với request thật và đi qua một virtual host riêng.

Để giảm hai loại sai lệch:

- Dùng endpoint phản ánh khả năng phục vụ thực tế nhưng tránh thực hiện full end-to-end transaction trong mỗi probe.
- Kiểm tra probe từ đúng network path và protocol mà load balancer sử dụng.
- Đặt timeout, interval và threshold dựa trên dữ liệu vận hành.
- Không phụ thuộc vào một dịch vụ tùy chọn nếu lỗi của nó không làm mất toàn bộ khả năng phục vụ.
- Dùng smoke test hoặc synthetic transaction riêng để xác minh nghiệp vụ ở tần suất thấp hơn.
- Kết hợp health state với metric traffic thật, error rate và latency.
- Kiểm tra hành vi khi tất cả target đều unhealthy; một số nền tảng có chính sách fail-open hoặc hành vi định tuyến đặc thù cần được hiểu rõ.

Health check là tín hiệu định tuyến, không phải bằng chứng tuyệt đối về chất lượng dịch vụ. Nó nên là một phần của bộ quan sát gồm metric, log, trace và kiểm tra nghiệp vụ.

## 9. Health check nhiều tầng trong kiến trúc thực tế

Một request từ người dùng có thể đi qua DNS, CDN, edge load balancer, ingress, service mesh và ứng dụng. Mỗi lớp có thể kiểm tra một điều kiện khác nhau. Nếu các lớp dùng endpoint hoặc ngưỡng không đồng nhất, hệ thống có thể tạo ra trạng thái khó giải thích.

Ví dụ:

```mermaid
flowchart TD
    U[Client] --> E[Edge load balancer]
    E --> I[Ingress / internal proxy]
    I --> S[Service endpoint]
    S --> A[Application instance]
    A --> D[(Database)]
    A --> C[(Cache)]
    E -. active check .-> I
    I -. backend check .-> S
    S -. readiness .-> A
    A -. dependency status .-> D
```

Trong sơ đồ, edge load balancer có thể kiểm tra ingress; ingress kiểm tra backend service; orchestrator kiểm tra readiness của Pod. Ứng dụng có thể theo dõi database và cache. Mỗi tín hiệu cần trả lời một câu hỏi cụ thể và có chủ sở hữu rõ ràng.

Nếu database lỗi, ứng dụng có thể báo readiness thất bại để ngừng nhận request cần database, trong khi liveness vẫn thành công để process retry kết nối. Nếu ingress không thể kết nối tới Pod do network policy sai, health check từ ứng dụng có thể vẫn thành công nhưng probe tại ingress thất bại. Cần xác định lớp nào phát hiện lỗi và hành động nào được kích hoạt.

## 10. Ví dụ cấu hình kiểm tra backend HTTP

Một cấu hình load balancer mang tính khái niệm có thể xác định protocol, port, path, interval, timeout và các mã phản hồi được chấp nhận:

```yaml
backendPool:
  name: orders-api
  protocol: HTTP
  port: 8080
  healthCheck:
    path: /health/ready
    method: GET
    expectedStatus: [200]
    intervalSeconds: 10
    timeoutSeconds: 3
    unhealthyThreshold: 3
    healthyThreshold: 2
```

Đây là cấu trúc minh họa, không phải schema chung của mọi nhà cung cấp. Tên trường, status code range, cách tính threshold và thời gian deregistration khác nhau theo load balancer. Cần đối chiếu tài liệu nền tảng đang sử dụng và kiểm thử hành vi thực tế trước khi đưa vào production.

Với cấu hình trên, endpoint `/health/ready` cần trả `200` khi instance có thể nhận traffic. Nếu instance đang khởi động hoặc drain, endpoint trả trạng thái không thành công. Endpoint không nên trả thông tin chi tiết về database, secret hoặc cấu hình nội bộ.

## 11. Quan sát và chẩn đoán khi trạng thái không đồng nhất

Một tình huống thường gặp là ứng dụng báo ready nhưng load balancer đánh dấu unhealthy, hoặc load balancer báo healthy trong khi request thực tế liên tục lỗi. Khi điều tra, cần đối chiếu tín hiệu của cả hai lớp theo cùng thời điểm.

Thông tin nên thu thập:

- Trạng thái target trong load balancer và thời điểm chuyển trạng thái.
- Lý do probe thất bại: timeout, connection refused, TLS error, status code không được chấp nhận hoặc response không đúng.
- Địa chỉ nguồn probe, destination IP/port, protocol, Host header, SNI và path.
- Kết quả gọi endpoint trực tiếp từ network gần với load balancer.
- Readiness/liveness của ứng dụng và event của orchestrator.
- Request rate, latency, error rate và số connection trên từng target.
- Network policy, firewall, security group, route và certificate chain.
- Log có correlation ID hoặc target ID để liên kết probe với sự kiện runtime.

Không nên chỉ kiểm tra endpoint từ laptop hoặc một máy trong cùng VPC rồi kết luận load balancer phải truy cập được. Đường mạng, DNS, security group và source address của probe có thể khác. Hãy kiểm tra từ vị trí và danh tính mạng thực tế của thành phần thực hiện health check.

## 12. Bảo mật và giới hạn thông tin health check

Health endpoint cần có thể truy cập từ thành phần kiểm tra, nhưng không nên trở thành kênh rò rỉ thông tin. Một endpoint public trả danh sách dependency, hostname, version đầy đủ, trạng thái credential hoặc stack trace có thể giúp người ngoài hiểu cấu trúc hệ thống.

Các biện pháp phù hợp:

- Chỉ cho phép health check từ dải mạng, security group hoặc identity được tin cậy nếu kiến trúc hỗ trợ.
- Trả phản hồi tối thiểu như `healthy`, `ready` hoặc mã trạng thái; chi tiết chẩn đoán nằm ở endpoint nội bộ có xác thực.
- Không trả password, token, private key, connection string hoặc dữ liệu người dùng.
- Giới hạn request rate và bảo đảm endpoint không thể bị dùng để tạo tải lớn lên dependency.
- Ghi nhận truy cập quản trị bất thường nhưng tránh log payload nhạy cảm.
- Bảo đảm endpoint health không cho phép thay đổi trạng thái hoặc kích hoạt thao tác drain trái phép.

Nếu load balancer cần gọi endpoint có xác thực, hãy dùng cơ chế credential và rotation phù hợp với nền tảng. Tránh nhúng một token dài hạn vào cấu hình dễ bị lộ hoặc buộc endpoint public phải bỏ qua toàn bộ kiểm soát truy cập.

## 13. Ví dụ: API ready nhưng load balancer vẫn đánh dấu unhealthy

Giả sử `orders-api` có ba replica. Cả ba Pod đều báo readiness thành công. Tuy nhiên, load balancer đánh dấu một target unhealthy với lý do HTTP `404`.

Quá trình điều tra có thể diễn ra như sau:

1. Xem target health reason và xác nhận probe gọi `GET /health`.
2. Kiểm tra ứng dụng chỉ cung cấp `/health/ready`, nên path của load balancer không tồn tại.
3. Xác nhận probe dùng đúng port nhưng không cần thay đổi application readiness.
4. Cập nhật path của load balancer thành `/health/ready` và kiểm tra `Host` header nếu service dùng virtual host.
5. Chờ đủ số lần probe thành công để target chuyển sang healthy.
6. Kiểm tra request thật, error rate và latency sau khi traffic được chuyển vào target.

Trong trường hợp khác, endpoint trả `200` khi gọi từ Pod nhưng load balancer timeout. Khi đó cần kiểm tra security group/firewall, route, network policy, TLS và tải của endpoint. Trạng thái readiness bên trong Pod không chứng minh đường từ load balancer tới Pod đang thông suốt.

## 14. Checklist thiết kế health check hai lớp

Trước khi phát hành, hãy xác nhận:

- [ ] Đã xác định thành phần nào thực hiện health check ở mỗi lớp.
- [ ] Health check của load balancer kiểm tra đúng protocol, port, path, Host và TLS/SNI.
- [ ] Endpoint dùng cho routing phản ánh khả năng nhận traffic, không chỉ việc process đang chạy.
- [ ] Readiness, liveness và startup có trách nhiệm riêng.
- [ ] Probe nhẹ, nhanh, không có side effect và không làm tăng tải đáng kể.
- [ ] Dependency tùy chọn không khiến toàn bộ backend bị loại khỏi pool.
- [ ] Interval, timeout, healthy/unhealthy threshold được chọn theo dữ liệu đo.
- [ ] Có thời gian startup/registration phù hợp cho target mới.
- [ ] Có connection draining/deregistration delay phù hợp với request và stream đang chạy.
- [ ] Đã kiểm tra hành vi khi một target hoặc toàn bộ target không khỏe.
- [ ] Có metric và log cho target state, probe failure reason và traffic thực tế.
- [ ] Endpoint không lộ secret, cấu hình nội bộ hoặc dữ liệu nhạy cảm.
- [ ] Đã thử nghiệm từ đúng network path của load balancer.
- [ ] Đã xác minh request nghiệp vụ sau khi target được đánh dấu healthy.

## 15. Những sai lầm thường gặp

- **Chỉ kiểm tra TCP port:** cổng mở nhưng ứng dụng có thể không xử lý được request.
- **Dùng liveness làm load balancer check:** process sống nhưng service chưa sẵn sàng vẫn có thể nhận traffic.
- **Endpoint luôn trả `200`:** load balancer không phát hiện được instance đang warm-up hoặc drain.
- **Kiểm tra toàn bộ dependency trong mọi probe:** một dependency tùy chọn lỗi có thể làm toàn bộ pool bị loại.
- **Timeout quá ngắn hoặc threshold quá thấp:** target chập chờn giữa healthy và unhealthy do nhiễu tạm thời.
- **Không cấu hình Host/SNI đúng:** probe đi vào virtual host khác hoặc thất bại TLS dù backend hoạt động.
- **Cho rằng readiness thay thế traffic draining:** kết nối đã mở vẫn có thể tiếp tục tới instance cũ.
- **Không kiểm tra fail-open khi toàn bộ target unhealthy:** hành vi định tuyến có thể khác kỳ vọng theo nền tảng.
- **Health endpoint tiết lộ chi tiết nội bộ:** tạo thêm bề mặt tấn công và rò rỉ thông tin.
- **Chỉ thử endpoint từ một máy quản trị:** bỏ qua khác biệt network path và source của load balancer.

Kiểm tra sức khỏe ở lớp cân bằng tải và lớp ứng dụng cần phối hợp để trả lời hai câu hỏi: backend có thể nhận traffic qua đường mạng hiện tại không, và ứng dụng có thể xử lý loại công việc được giao không. Khi endpoint, ngưỡng, hành vi routing và quy trình drain được thiết kế nhất quán, hệ thống có thể loại backend lỗi, đưa backend mới vào pool đúng thời điểm và giảm nguy cơ gián đoạn trong quá trình triển khai.
