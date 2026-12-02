# Xác minh qua đường truy cập thực thay vì chỉ gọi trực tiếp tiến trình

Một endpoint trả về HTTP 200 khi được gọi trực tiếp từ bên trong máy chủ chưa chứng minh người dùng có thể truy cập ứng dụng. Yêu cầu thực tế còn phải đi qua DNS, TLS, CDN hoặc WAF, load balancer, ingress hay API gateway, service discovery và các chính sách định tuyến. Một lớp có thể cấu hình sai trong khi tiến trình phía sau vẫn khỏe. Ví dụ, Pod trả lời tốt khi gọi IP nội bộ nhưng domain production lại trỏ đến load balancer cũ; hoặc gateway trả 503 vì không có endpoint ready dù container vẫn Running.

Vì vậy, xác minh sau triển khai cần kiểm tra **đúng đường truy cập mà người dùng hoặc client thực sự sử dụng**. Kiểm tra trực tiếp tiến trình vẫn hữu ích để khoanh vùng một lớp cụ thể, nhưng cần kết hợp với kiểm tra end-to-end qua domain, giao thức, proxy và routing thực tế.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này giúp xác nhận một bản phát hành không chỉ chạy ở cấp tiến trình mà còn được phân giải, bảo vệ, định tuyến và phục vụ đúng qua đường truy cập production. Kết quả xác minh cần liên kết với release ID, phiên bản artifact và thời điểm triển khai để hỗ trợ quyết định tiếp tục rollout, dừng hoặc khôi phục.

## 1. Kiểm tra trực tiếp và kiểm tra qua đường người dùng

Hai cách kiểm tra trả lời hai câu hỏi khác nhau.

**Kiểm tra trực tiếp tiến trình** gọi một endpoint hoặc cổng ở gần ứng dụng, chẳng hạn localhost, IP Pod hoặc cổng được port-forward. Nó giúp xác nhận tiến trình có phản hồi và hỗ trợ chẩn đoán ứng dụng.

**Kiểm tra qua đường truy cập thực** bắt đầu từ hostname, giao thức và điểm vào mà client sử dụng. Nó kiểm tra cả các lớp trung gian và cách những lớp đó kết nối đến phiên bản ứng dụng.

| Khía cạnh | Gọi trực tiếp tiến trình | Qua đường truy cập thực |
| --- | --- | --- |
| Điểm bắt đầu | Localhost, IP Pod hoặc cổng nội bộ | Domain hoặc URL mà client thực sự sử dụng |
| DNS | Có thể bị bỏ qua | Được kiểm tra theo resolver và cấu hình thực tế |
| TLS và chứng thư | Có thể không đi qua TLS hoặc dùng cấu hình khác | Kiểm tra chứng thư, hostname, SNI và trust chain trên đường thực |
| CDN/WAF | Thường bị bỏ qua | Kiểm tra cache, rule bảo vệ và chính sách edge |
| Load balancer/gateway | Có thể bị bỏ qua | Kiểm tra listener, route, upstream và timeout |
| Service discovery | Có thể gọi thẳng một Pod | Kiểm tra lựa chọn endpoint mà client thực sự nhận |
| Phiên bản nhận request | Thường biết chính xác Pod được gọi | Xác minh phiên bản do routing thực tế chọn |
| Phạm vi kết luận | Sức khỏe của một tiến trình hoặc một lớp | Khả năng phục vụ qua toàn bộ đường truy cập đã kiểm tra |

Hai loại kiểm tra bổ sung cho nhau. Nếu gọi trực tiếp thành công nhưng domain thất bại, vấn đề có thể nằm ở DNS, TLS, edge, gateway hoặc service routing. Nếu cả hai đều thất bại, cần kiểm tra ứng dụng, cấu hình, dependency hoặc tài nguyên. Không nên dùng một phép thử duy nhất để kết luận toàn bộ hệ thống khỏe hay lỗi.

## 2. Xác định đường truy cập cần kiểm chứng

Trước khi viết smoke test hoặc synthetic check, cần mô tả chính xác đường đi mà client sử dụng. Một URL không chỉ gồm hostname; nó còn có giao thức, port, path, method, header, xác thực và hành vi session.

Một bản mô tả đường truy cập nên xác định:

- **Hostname:** domain công khai hoặc domain nội bộ mà client sử dụng.
- **Giao thức:** HTTPS, HTTP/2, HTTP/3, gRPC hoặc WebSocket tùy ứng dụng.
- **Port:** thường là 443 cho HTTPS, nhưng có thể có port riêng.
- **Path và method:** endpoint cụ thể cùng GET, POST, PUT hoặc phương thức tương ứng.
- **Header và xác thực:** host, content type, token thử nghiệm, tenant hoặc header định tuyến.
- **Nguồn truy cập:** mạng Internet, VPN, mạng văn phòng, VPC hoặc một vùng địa lý cụ thể.
- **Kỳ vọng:** status code, nội dung response, thời gian phản hồi, release ID và các điều kiện nghiệp vụ.
- **Phiên bản đích:** phiên bản được mong đợi hoặc tỷ lệ canary được cấu hình.

Ví dụ, kiểm tra endpoint trạng thái công khai của orders API có thể là:

~~~text
https://api.example.com/health/ready
~~~

Nhưng một endpoint health không đại diện cho mọi luồng người dùng. Cần thêm ít nhất một luồng nghiệp vụ quan trọng, ví dụ tra cứu danh mục hoặc tạo một đơn hàng thử nghiệm an toàn, tùy khả năng của hệ thống.

## 3. Kiểm tra DNS từ góc nhìn client

DNS có thể phân giải khác nhau theo resolver, vị trí địa lý, mạng nội bộ và trạng thái cache. Vì vậy, kiểm tra từ một máy chủ trong cluster không luôn phản ánh kết quả mà người dùng bên ngoài nhận được.

Các điểm cần xác minh:

- Domain tồn tại và trả về bản ghi A hoặc AAAA phù hợp.
- CNAME hoặc chuỗi alias dẫn đến hostname edge/load balancer dự kiến.
- Resolver của môi trường client trả kết quả đúng.
- IPv4 và IPv6 đều hoạt động nếu domain công bố cả hai.
- TTL và cache không giữ lại địa chỉ cũ ngoài dự kiến.
- Domain staging và production không bị ánh xạ nhầm.

Có thể dùng các lệnh:

~~~bash
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME
nslookup api.example.com
~~~

Nên thực hiện từ ít nhất một vị trí tương tự client thật. Với hệ thống đa vùng, có thể kiểm tra từ nhiều region hoặc nhà mạng theo yêu cầu dịch vụ. Nếu DNS dùng geo-routing hoặc weighted records, kết quả từ các vị trí khác nhau có thể khác nhau theo thiết kế; cần so sánh với chính sách dự kiến.

Thay đổi DNS không đảm bảo mọi client chuyển ngay sang địa chỉ mới. Resolver, hệ điều hành, trình duyệt và ứng dụng có thể cache kết quả theo cách riêng. Khi triển khai có thay đổi edge hoặc load balancer, cần tính đến TTL và giai đoạn hai địa chỉ cùng tồn tại.

## 4. Xác minh TLS và hostname

Khi truy cập qua HTTPS, client cần xác minh certificate chain, hostname và thời hạn chứng thư. Kiểm tra trực tiếp Pod bằng HTTP không xác nhận TLS ở edge hoạt động đúng.

Cần kiểm tra:

- Chứng thư còn hiệu lực và có SAN khớp hostname được truy cập.
- Certificate chain dẫn đến CA mà client tin cậy.
- SNI được xử lý đúng khi một IP phục vụ nhiều hostname.
- Load balancer hoặc gateway đang dùng đúng certificate cho domain.
- Nếu TLS kết thúc ở edge, đoạn edge-to-origin có cơ chế bảo vệ phù hợp.
- Nếu dùng mTLS, danh tính client/service và chính sách trust đều hợp lệ.
- Redirect từ HTTP sang HTTPS không tạo vòng lặp hoặc trỏ sang hostname sai.

Ví dụ:

~~~bash
curl -v https://api.example.com/health/ready
~~~

Không dùng tùy chọn bỏ qua kiểm tra certificate để đánh dấu kiểm tra thành công. Nếu cần chẩn đoán một IP cụ thể nhưng vẫn giữ hostname và SNI, có thể dùng:

~~~bash
curl --resolve api.example.com:443:203.0.113.20 https://api.example.com/health/ready
~~~

Tùy chọn này ép kết nối đến IP đã chỉ định trong khi URL vẫn giữ hostname, vì vậy curl vẫn gửi SNI và kiểm tra chứng thư theo api.example.com. Tuy nhiên, nó bỏ qua bước phân giải DNS thông thường; do đó, đây là phép thử để cô lập edge/IP cụ thể, không thay thế phép thử DNS từ resolver thực tế.

Địa chỉ 203.0.113.20 trong ví dụ thuộc dải dành cho tài liệu. Khi kiểm tra thật, chỉ dùng IP đã được xác định và cho phép trong môi trường của tổ chức.

## 5. Kiểm tra CDN, WAF và load balancer

Sau DNS và TLS, request có thể đi qua CDN, WAF hoặc load balancer. Một response thành công ở origin không chứng minh edge đang chuyển tiếp đúng.

### CDN và cache

Kiểm tra:

- Cache hit/miss có phù hợp với loại nội dung không.
- HTML mới có tham chiếu đến asset đúng phiên bản không.
- Cache invalidation hoặc content-hashed asset đã được áp dụng chưa.
- Response cá nhân hóa hoặc chứa dữ liệu nhạy cảm không bị cache công khai.
- Header như Cache-Control, Age và ETag phản ánh chính sách dự kiến.
- Origin được chọn đúng và không còn trỏ đến môi trường cũ.

Một lỗi phổ biến sau khi phát hành frontend là HTML đã mới nhưng CDN vẫn phục vụ JavaScript cũ, hoặc ngược lại. Có thể gây lỗi runtime dù API và container đều khỏe. Kiểm tra cần xác nhận cả document chính lẫn các asset mà document tham chiếu.

### WAF và chính sách bảo vệ

WAF có thể chặn request hợp lệ do rule quá rộng, body format mới hoặc header chưa được cho phép. Cần kiểm tra event/log của WAF, mã rule và hành động allow/block/challenge.

Không tắt WAF hoặc bypass chính sách bảo vệ chỉ để làm smoke test thành công. Nếu cần kiểm tra một rule, thực hiện trong phạm vi được phê duyệt, dùng test case an toàn và ghi nhận rõ nguồn kiểm tra.

### Load balancer

Kiểm tra:

- Listener và port đang hoạt động.
- Certificate và TLS policy đúng.
- Target group/backend pool có endpoint healthy.
- Health check dùng path, port và giao thức đúng.
- Timeout, idle timeout và connection draining phù hợp.
- Routing rule chọn đúng gateway hoặc backend.
- Không còn target cũ ngoài kế hoạch sau rollout.

Health check của load balancer có thể chạy từ một mạng hoặc source khác client. Một backend có thể healthy với health checker nhưng vẫn không truy cập được từ người dùng do DNS, firewall hoặc edge policy. Cần kiểm tra bằng cả health status và request thực tế qua domain.

## 6. Kiểm tra ingress, gateway và service routing

Khi request đã đến gateway, cần xác minh các quy tắc định tuyến theo hostname, path, method, header hoặc tenant.

Những lỗi thường gặp:

- Host rule không khớp domain mà client gửi.
- Path rewrite làm backend nhận đường dẫn khác mong muốn.
- Gateway trỏ đến Service cũ hoặc namespace sai.
- Upstream port khác với containerPort hoặc Service targetPort.
- Header xác thực hoặc forwarded headers bị xóa hoặc ghi đè sai.
- Timeout của gateway ngắn hơn thời gian xử lý hợp lệ.
- Gateway có route mới nhưng chưa đồng bộ hoặc chưa được controller áp dụng.

Trong Kubernetes, cần đối chiếu Ingress/Gateway, Service, EndpointSlice và trạng thái Pod. Pod Running không có nghĩa request sẽ đến được Pod đó. Pod cần được chọn bởi Service hoặc route, phải có endpoint phù hợp và phải đáp ứng readiness.

Một số lệnh hỗ trợ:

~~~bash
kubectl get ingress,service,endpointslice -A
kubectl describe ingress orders-api
kubectl get pods -n orders -l app=orders-api -o wide
kubectl get endpointslice -n orders -l kubernetes.io/service-name=orders-api
~~~

Lệnh và namespace cần điều chỉnh theo cluster thực tế. Không nên suy luận từ một object riêng lẻ; hãy kiểm tra cả rule đầu vào, Service selector, endpoint được công bố và network policy.

## 7. Xác minh đúng phiên bản ứng dụng đang nhận request

Trong rollout, nhiều phiên bản có thể cùng tồn tại. Một request qua domain có thể được xử lý bởi v1 hoặc v2 tùy routing policy. Vì vậy, smoke test cần xác định phiên bản thực tế đã nhận request.

Ứng dụng có thể cung cấp metadata an toàn như:

- Release ID.
- Build ID hoặc phiên bản sản phẩm.
- Artifact digest rút gọn hoặc định danh tra cứu nội bộ.
- Region hoặc cell phục vụ request nếu được phép công khai.

Metadata có thể xuất hiện trong log, trace hoặc response header dành cho chẩn đoán. Không nên để lộ commit nội bộ, hostname hạ tầng, secret, đường dẫn nội bộ hoặc thông tin bảo mật không cần thiết trong response công khai.

Ví dụ response header nội bộ:

~~~text
X-Release-Id: orders-api-prod-2026-12-02-021
X-App-Version: 2.8.1
~~~

Nếu không thể thêm header, có thể dùng một endpoint metadata được bảo vệ hoặc đối chiếu trace ID với log ứng dụng. Điều quan trọng là phép thử phải liên kết được request qua edge với workload thực sự xử lý nó.

### Canary và phân phối lưu lượng

Nếu gateway đặt trọng số 95% cho v1 và 5% cho v2, một lần gọi duy nhất có thể đi đến một trong hai phiên bản. Một smoke test không chứng minh cả hai backend đều hoạt động. Cần:

- Gửi đủ số lượng request có kiểm soát để quan sát cả hai nhóm nếu chính sách cho phép.
- Dùng header/cookie routing được thiết kế cho canary khi cần xác minh có chủ đích.
- Kiểm tra tỷ lệ lỗi và độ trễ theo release ID.
- Theo dõi request mới và kết nối dài đang giữ backend cũ.
- Xác minh routing weight thực tế khớp cấu hình.

Không dùng một tỷ lệ nhỏ request thành công làm bằng chứng duy nhất để mở rộng canary. Cần quan sát đủ thời gian, lưu lượng và các luồng nghiệp vụ quan trọng.

## 8. Smoke test và synthetic transaction

Smoke test là tập kiểm tra ngắn để xác nhận những chức năng quan trọng hoạt động sau triển khai. Synthetic transaction mô phỏng hành vi người dùng qua đường truy cập thực, thường chạy định kỳ hoặc sau mỗi release.

Một bộ kiểm tra nên có nhiều cấp:

| Cấp kiểm tra | Ví dụ | Điều nó xác nhận |
| --- | --- | --- |
| Availability | GET endpoint health qua domain | DNS, TLS và đường truy cập đến endpoint hoạt động |
| API contract | Gọi endpoint đọc với schema response mong đợi | Gateway route và API contract phù hợp |
| Authentication | Dùng test identity lấy token và gọi API | Luồng xác thực và quyền cơ bản hoạt động |
| Business flow | Tra cứu sản phẩm hoặc tạo giao dịch thử an toàn | Các thành phần chính phối hợp được |
| Frontend | Tải trang, asset và thực hiện thao tác chính | CDN/cache và ứng dụng web nhất quán |
| Multi-region | Chạy cùng phép thử từ các vị trí được chọn | Khả năng truy cập và routing theo vùng |

### Chọn giao dịch thử an toàn

Nếu cần kiểm tra thao tác ghi như tạo đơn hàng, thanh toán hoặc cập nhật hồ sơ, phải có cơ chế thử nghiệm rõ ràng:

- Dùng tenant hoặc tài khoản thử nghiệm được phê duyệt.
- Gắn marker duy nhất để nhận diện dữ liệu do test tạo ra.
- Không sử dụng phương thức thanh toán thật hoặc gửi thông báo thật nếu chưa có chủ đích.
- Có API sandbox, dry-run hoặc quy trình cleanup được thiết kế.
- Bảo đảm thao tác có thể lặp lại an toàn hoặc có idempotency key.
- Ghi lại correlation ID và kết quả, không ghi thông tin thanh toán hoặc secret.

Không chạy giao dịch phá hủy hoặc tạo tác động tài chính trên production chỉ để kiểm tra triển khai. Nếu không có cơ chế synthetic transaction an toàn, hãy chọn phép thử đọc hoặc dùng môi trường thử nghiệm tương đương.

## 9. Xác minh frontend và tài nguyên tĩnh

Với ứng dụng web, kiểm tra domain trả về HTML thành công là chưa đủ. HTML có thể tham chiếu đến bundle JavaScript, CSS, font hoặc API endpoint sai phiên bản.

Nên xác minh:

- HTML trả đúng build/release mong muốn.
- Các asset được tham chiếu tải thành công và có content hash tương ứng.
- Không có lỗi JavaScript nghiêm trọng khi khởi tạo ứng dụng.
- API base URL và các endpoint được cấu hình đúng môi trường.
- Cookie domain, SameSite, Secure và CORS policy phù hợp.
- Redirect login và callback OAuth không trỏ về staging hoặc domain cũ.
- Cache không trộn HTML mới với asset cũ hoặc ngược lại.

Với SPA, một response 200 cho mọi path có thể chỉ là fallback trả index.html. Cần kiểm tra nội dung và hành vi ứng dụng, không chỉ status code. Với ứng dụng SSR, cần kiểm tra cả response server và các request API phát sinh sau khi trang được tải.

## 10. Kiểm tra từ nhiều vị trí và nhiều loại client

Đường truy cập có thể khác nhau tùy vị trí và client:

- Người dùng Internet truy cập public DNS và public edge.
- Nhân viên truy cập qua VPN hoặc proxy doanh nghiệp.
- Workload nội bộ truy cập private DNS và internal load balancer.
- Mobile client dùng DNS resolver, TLS stack và cache riêng.
- Đối tác gọi API qua allowlist IP, private link hoặc kết nối chuyên dụng.

Không nên giả định kiểm tra từ một Pod trong cluster đại diện cho mọi client. Chọn các vantage point phù hợp với nhóm người dùng quan trọng và kiểm tra cả đường public/private nếu dịch vụ hỗ trợ hai đường.

Nếu domain có cả A và AAAA, kiểm tra IPv4 và IPv6. Nếu có nhiều region hoặc edge POP, quan sát theo vị trí để phát hiện lỗi chỉ xuất hiện ở một vùng. Các phép thử nên có tần suất và tải thấp, tránh tạo ra traffic gây ảnh hưởng hệ thống.

## 11. Liên kết kết quả với release và quan sát hệ thống

Một kết quả smoke test chỉ có giá trị khi biết nó đã kiểm tra release nào, qua đường nào và ở thời điểm nào.

Release verification record nên lưu:

- Release ID và artifact digest.
- Config revision và target environment.
- URL, method và nhóm đường truy cập được kiểm tra.
- Vị trí hoặc mạng nguồn của phép thử.
- Thời điểm, correlation ID/trace ID và phiên bản nhận request.
- Status code, assertion về nội dung và latency.
- Kết quả DNS/TLS/edge/gateway nếu có.
- Kết quả synthetic transaction và trạng thái dữ liệu thử.
- Quyết định: tiếp tục rollout, giữ nguyên, dừng hoặc rollback.

Không lưu token, cookie phiên, password, private key hoặc request body nhạy cảm trong verification record. Cần áp dụng redaction ở test runner, log collector và hệ thống tracing.

### Chỉ số cần theo dõi

- Tỷ lệ request thành công và tỷ lệ lỗi theo endpoint.
- Độ trễ p50, p95 và p99.
- Số lượng 4xx/5xx theo lớp edge, gateway và backend.
- DNS resolution failure và TLS handshake error.
- Cache hit ratio và lỗi origin.
- Số backend healthy, endpoint ready và replica theo phiên bản.
- Tỷ lệ canary theo release ID.
- Synthetic transaction success rate.
- Timeout, retry và connection reset.

Nên phân biệt lỗi do client gửi request không hợp lệ với lỗi dịch vụ. Ví dụ, 401 có thể là hành vi đúng nếu test không có token; 404 có thể do path sai; 503 thường cần xem gateway và endpoint; 504 có thể liên quan timeout hoặc dependency chậm. Status code phải được đánh giá cùng response body, header và hợp đồng API.

## 12. Quy trình xác minh sau triển khai

Một trình tự thực hành:

1. **Chốt release cần xác minh:** lấy release ID, artifact digest, config revision và target.
2. **Xác nhận đường vào:** xác định domain, DNS resolver, giao thức, edge, gateway và route dự kiến.
3. **Kiểm tra DNS và TLS:** phân giải từ góc nhìn client, xác minh certificate và hostname.
4. **Gửi request qua domain thật:** không bỏ qua CDN, WAF, load balancer hoặc gateway.
5. **Kiểm tra response:** status, schema, header, redirect, cache và nội dung phải đúng hợp đồng.
6. **Xác định backend:** liên kết trace/correlation ID với release ID hoặc phiên bản thực tế đã xử lý.
7. **Chạy smoke test nghiệp vụ:** chọn giao dịch an toàn, có thể nhận diện và dọn dẹp.
8. **So sánh telemetry:** kiểm tra lỗi, latency, backend health, readiness và tỷ lệ canary.
9. **Kiểm tra từ các vantage point cần thiết:** public/private, IPv4/IPv6 hoặc region theo phạm vi dịch vụ.
10. **Ra quyết định phát hành:** chỉ mở rộng rollout khi các điều kiện bắt buộc đạt; nếu không, dừng, điều tra và thực hiện phương án đã chuẩn bị.

~~~mermaid
flowchart TD
    A["Release ID và digest đã xác định"] --> B["Chọn URL và vantage point thực"]
    B --> C["Kiểm tra DNS"]
    C --> D["Kiểm tra TLS và hostname"]
    D --> E["Gửi request qua edge và gateway"]
    E --> F["Xác minh response và cache"]
    F --> G["Đối chiếu trace với backend/version"]
    G --> H["Chạy smoke test nghiệp vụ an toàn"]
    H --> I["Đánh giá lỗi, latency và routing"]
    I --> J{"Điều kiện phát hành đạt?"}
    J -- "Có" --> K["Tiếp tục rollout"]
    J -- "Không" --> L["Dừng rollout và điều tra/khôi phục"]
~~~

## 13. Khoanh vùng khi kiểm tra trực tiếp thành công nhưng domain thất bại

Tình huống này thường cho thấy tiến trình có thể phản hồi ở một đường nội bộ nhưng một lớp phía trước chưa hoạt động đúng. Có thể khoanh vùng theo thứ tự:

| Kết quả | Hướng kiểm tra tiếp |
| --- | --- |
| DNS không trả đúng IP | Resolver, bản ghi, TTL, split-horizon DNS, geo-routing |
| DNS đúng nhưng TLS lỗi | Certificate, SAN, SNI, trust chain, TLS termination |
| TLS thành công nhưng nhận 403 | WAF, authentication, allowlist, policy edge |
| Nhận 404 | Host/path rule, rewrite, route và backend mapping |
| Nhận 502 | Gateway không kết nối được upstream, port hoặc protocol sai |
| Nhận 503 | Không có backend healthy/ready, target group hoặc endpoint rỗng |
| Nhận 504 | Timeout ở proxy, backend hoặc dependency |
| Response thành công nhưng nội dung cũ | CDN cache, browser cache, asset version hoặc origin cũ |
| Response đúng nhưng sai phiên bản | Traffic weight, sticky session, connection reuse hoặc endpoint selection |
| Chỉ lỗi ở một vùng | DNS geo-routing, edge POP, regional origin, network path |

Có thể so sánh ba phép thử:

1. Gọi trực tiếp ứng dụng trong Pod hoặc host.
2. Gọi qua Service hoặc gateway nội bộ.
3. Gọi qua domain mà client sử dụng.

Nếu phép thử 1 thành công nhưng 2 thất bại, kiểm tra Service, selector, endpoint, network policy và gateway nội bộ. Nếu 1 và 2 thành công nhưng 3 thất bại, tập trung vào DNS, TLS, edge, WAF, public load balancer và route bên ngoài. Đây là cách khoanh vùng, không phải quy tắc tuyệt đối; cần đối chiếu log và trace ở từng lớp.

## 14. Ví dụ: xác minh canary của orders API

Một release mới của orders API được triển khai theo canary. Gateway được cấu hình chuyển một phần nhỏ lưu lượng đến v2, phần còn lại vẫn đến v1. Pod v2 có readiness probe thành công và gọi trực tiếp từ trong cluster trả kết quả đúng.

Đội triển khai thực hiện xác minh qua domain:

1. DNS của api.example.com trả về edge IP đúng.
2. TLS certificate hợp lệ cho api.example.com.
3. WAF cho phép request thử nghiệm và không có rule mới chặn path.
4. Gateway nhận request và route đến orders API.
5. Response header nội bộ hoặc trace metadata cho biết request nào được v1, request nào được v2 xử lý.
6. Smoke test đọc đơn hàng thành công ở cả hai phiên bản.
7. Synthetic transaction tạo đơn thử trong tenant kiểm thử và kiểm tra dữ liệu được ghi đúng.
8. Dashboard cho thấy lỗi và p95/p99 của v2 nằm trong ngưỡng.

Trong lúc kiểm tra, một request trả 503. Pod v2 vẫn Ready và gọi trực tiếp thành công. Trace cho thấy gateway đang chọn một upstream cũ đã bị loại khỏi nhóm Pod nhưng vẫn còn trong cấu hình backend tạm thời. Đội triển khai dừng tăng canary weight, cập nhật route/endpoint và chạy lại kiểm tra qua domain. Chỉ sau khi các request mới đều đến endpoint hợp lệ và telemetry ổn định, rollout mới được tiếp tục.

Ví dụ cho thấy readiness của Pod là một tín hiệu quan trọng nhưng không đủ. Đường truy cập thực còn phụ thuộc cấu hình gateway, trạng thái backend và cách routing được cập nhật.

## 15. Những sai lầm thường gặp

**Chỉ gọi localhost hoặc IP Pod:** phép thử bỏ qua DNS, TLS, CDN, WAF và gateway. Hãy dùng nó để chẩn đoán lớp ứng dụng, sau đó kiểm tra qua URL client thực tế.

**Dùng port-forward rồi kết luận production truy cập được:** port-forward tạo đường truy cập riêng, bỏ qua nhiều lớp mạng và routing. Nó không đại diện cho đường người dùng.

**Chỉ kiểm tra HTTP 200:** response có thể chứa trang lỗi, nội dung cache cũ hoặc phiên bản không đúng. Cần xác minh schema, nội dung, header, release ID và latency.

**Bỏ qua TLS verification:** phép thử không còn xác nhận danh tính máy chủ. Luôn giữ kiểm tra certificate trong xác minh chính thức.

**Chỉ chạy một request trong canary:** request đó có thể tình cờ đi đến phiên bản cũ. Cần xác minh backend/version và quan sát đủ request theo chính sách routing.

**Dùng health endpoint làm bằng chứng duy nhất:** health endpoint không xác nhận luồng nghiệp vụ, frontend asset, xác thực hoặc dependency end-to-end.

**Chạy giao dịch production có tác động thật:** synthetic test cần dùng dữ liệu và tài khoản thử an toàn, có idempotency và cleanup.

**Chỉ kiểm tra từ một mạng nội bộ:** người dùng Internet, VPN, mobile hoặc region khác có thể đi qua DNS, edge và policy khác nhau.

**Không liên kết kết quả với release ID:** khi có nhiều lần phát hành liên tiếp, log không đủ định danh sẽ khó xác định phiên bản đã được kiểm tra.

## 16. Checklist xác minh qua đường truy cập thực

- [ ] Đã xác định URL, hostname, method, path, giao thức và nguồn truy cập thực tế.
- [ ] DNS trả về địa chỉ đúng từ resolver và vantage point cần kiểm tra.
- [ ] IPv4/IPv6 và các region cần thiết đã được kiểm tra.
- [ ] TLS certificate, hostname, SNI và trust chain hợp lệ.
- [ ] CDN cache, asset version và origin mapping đúng.
- [ ] WAF không chặn nhầm request hợp lệ; các rule bảo vệ vẫn được giữ.
- [ ] Load balancer và gateway có backend/route healthy.
- [ ] Service discovery và endpoint chỉ gồm instance phù hợp.
- [ ] Response đúng status, schema, nội dung, redirect và cache policy.
- [ ] Đã xác định phiên bản thực tế xử lý request qua release ID hoặc trace.
- [ ] Smoke test bao phủ chức năng quan trọng và không tạo tác động nghiệp vụ ngoài ý muốn.
- [ ] Latency, error rate, backend health và canary ratio nằm trong ngưỡng.
- [ ] Kết quả được liên kết với artifact digest, config revision và release record.
- [ ] Có tiêu chí dừng rollout và phương án khôi phục nếu kiểm tra thất bại.

## Kết luận

Kiểm tra trực tiếp tiến trình chỉ xác nhận một phần của hệ thống. Xác minh đáng tin cậy cần đi qua hostname, DNS, TLS, edge, load balancer, gateway và routing thực tế để biết người dùng có đến đúng phiên bản ứng dụng hay không. Kết hợp phép thử end-to-end với kiểm tra từng lớp, smoke test nghiệp vụ an toàn, trace và release metadata giúp phân biệt lỗi ứng dụng với lỗi đường truy cập. Khi kết quả được đo theo đúng đường người dùng và gắn với release cụ thể, đội triển khai có cơ sở rõ ràng để tiếp tục rollout hoặc dừng và khôi phục.
