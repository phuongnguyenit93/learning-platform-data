# Kiểm tra trước triển khai

## Kiểm tra kết nối tới cơ sở dữ liệu và dịch vụ phụ thuộc

Một ứng dụng có thể được build thành công và khởi động được nhưng vẫn không phục vụ request nếu không kết nối được đến database, cache, message broker, object storage hoặc API bên ngoài. Lỗi thường nằm ở một lớp trung gian: DNS phân giải sai, route hoặc firewall chặn kết nối, TLS không tin cậy chứng chỉ, workload thiếu quyền, giao thức không tương thích hoặc dịch vụ phụ thuộc chưa sẵn sàng.

Kiểm tra kết nối trước triển khai giúp phát hiện các điều kiện đó trước khi chuyển traffic đến phiên bản mới. Việc kiểm tra cần được thực hiện từ môi trường và danh tính gần với ứng dụng thực tế, đồng thời xác minh cả đường truyền lẫn khả năng thực hiện thao tác mà ứng dụng cần. Một phép thử ping hoặc kết nối TCP thành công chỉ chứng minh một phần của đường đi.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, pre-deployment check là cổng xác minh trước khi rollout. Kết quả kiểm tra phải giúp nhóm quyết định có thể triển khai, cần xử lý lỗi hay có thể tiếp tục ở chế độ suy giảm đã được chấp nhận.

### 1. Mục tiêu và phạm vi kiểm tra

Trước tiên, cần biết ứng dụng phụ thuộc vào dịch vụ nào và mức độ quan trọng của từng dịch vụ. Không phải dependency nào cũng có cùng yêu cầu sẵn sàng.

- **Dependency bắt buộc (hard dependency):** ứng dụng không thể khởi động hoặc xử lý chức năng cốt lõi nếu dịch vụ không sẵn sàng, chẳng hạn database chính hoặc hệ thống xác thực bắt buộc.
- **Dependency tùy chọn (soft dependency):** ứng dụng vẫn có thể phục vụ một phần chức năng khi dịch vụ không sẵn sàng, ví dụ hệ thống gửi email hoặc một dịch vụ phân tích không nằm trên đường xử lý chính.
- **Dependency theo tính năng:** chỉ cần thiết khi một feature flag hoặc luồng nghiệp vụ cụ thể được bật.
- **Dependency lúc khởi động:** cần thiết để cấu hình hoặc khởi tạo ứng dụng.
- **Dependency lúc chạy:** được gọi khi xử lý request hoặc tác vụ nền.

Mục tiêu của preflight là xác nhận các dependency cần thiết cho phiên bản và cấu hình sắp triển khai có thể được truy cập với quyền phù hợp. Kiểm tra không nên gọi mọi dịch vụ một cách máy móc; cần ưu tiên đường xử lý cốt lõi và các thay đổi mới của release.

Một ma trận dependency giúp tránh bỏ sót:

| Dependency | Vai trò | Mức độ | Kiểm tra cần thiết |
|---|---|---|---|
| Database chính | Lưu đơn hàng và trạng thái nghiệp vụ | Bắt buộc | DNS, TCP, TLS, xác thực, quyền schema và truy vấn kiểm tra an toàn |
| Cache | Lưu dữ liệu tạm hoặc session | Tùy thiết kế | DNS, TCP/TLS, xác thực và thao tác đọc/ghi thử phù hợp |
| Message broker | Nhận và phát sự kiện | Bắt buộc nếu luồng nghiệp vụ cần sự kiện | Kết nối, xác thực, quyền publish/consume và tên topic/queue |
| Object storage | Lưu file hoặc tài liệu | Theo tính năng | Endpoint, TLS, quyền đọc/ghi đúng bucket và policy |
| API bên ngoài | Xác minh hoặc thanh toán | Theo luồng nghiệp vụ | DNS, TLS, xác thực, endpoint và hợp đồng API |
| Secret manager | Cấp credential runtime | Bắt buộc nếu ứng dụng lấy secret lúc chạy | Workload identity, quyền đọc secret và khả năng làm mới token |

Với mỗi dependency, nên ghi endpoint hoặc service discovery name, giao thức, port, yêu cầu TLS, phương thức xác thực, thao tác ứng dụng cần thực hiện, timeout, chủ sở hữu và cách xử lý khi dịch vụ không sẵn sàng.

### 2. Kiểm tra theo từng lớp của kết nối

Một kết nối ứng dụng thường đi qua nhiều lớp. Kiểm tra theo thứ tự giúp khoanh vùng lỗi nhanh hơn.

| Lớp | Câu hỏi cần trả lời | Ví dụ lỗi |
|---|---|---|
| Cấu hình | Ứng dụng có endpoint, port và tên dịch vụ đúng không? | Sai hostname hoặc dùng endpoint staging trong production |
| DNS/service discovery | Tên dịch vụ có phân giải thành địa chỉ hợp lệ từ môi trường chạy không? | Thiếu DNS record, sai namespace hoặc resolver lỗi |
| Mạng và định tuyến | Workload có đường đi đến địa chỉ đích không? | Route, subnet, NAT hoặc network policy chặn |
| Firewall và policy | Cổng và nguồn truy cập có được phép không? | Security group hoặc firewall không cho phép TCP |
| TCP | Có thể thiết lập kết nối đến port đích không? | Connection refused, timeout hoặc port chưa lắng nghe |
| TLS | Chứng chỉ, hostname, phiên bản giao thức và trust chain có hợp lệ không? | Certificate expired, CA không được tin cậy hoặc hostname mismatch |
| Xác thực | Workload chứng minh được danh tính không? | Token hết hạn, sai audience hoặc credential không hợp lệ |
| Ủy quyền | Danh tính có quyền thực hiện thao tác cần thiết không? | Có thể kết nối nhưng bị từ chối đọc schema hoặc publish queue |
| Giao thức và hợp đồng | Dịch vụ có hiểu request và phiên bản API mà ứng dụng gửi không? | Sai protocol, API version hoặc schema sự kiện |
| Ngữ nghĩa nghiệp vụ | Thao tác cốt lõi có trả kết quả hợp lệ không? | Truy vấn chạy nhưng dữ liệu hoặc quyền nghiệp vụ không đúng |

Không nên kết luận “dịch vụ hoạt động” chỉ từ việc port mở. Ví dụ, TCP đến database có thể thành công trong khi TLS handshake thất bại hoặc tài khoản ứng dụng không có quyền truy cập schema. Cần kiểm tra đến lớp sâu nhất phù hợp mà không tạo tác động ngoài ý muốn.

### 3. Chuẩn bị thông tin kết nối cho từng dependency

Trước khi chạy kiểm tra, cần thu thập các thông tin từ cấu hình được quản lý:

- Tên dịch vụ hoặc hostname, port và giao thức.
- Namespace, region, VPC/VNet, subnet hoặc network zone liên quan.
- Yêu cầu TLS, CA bundle, hostname/SNI và phiên bản giao thức.
- Danh tính workload và phương thức cấp token hoặc credential.
- Resource scope và thao tác được phép.
- Timeout kết nối, timeout request và chính sách retry.
- Tên database, schema, topic, queue, bucket hoặc API path cần dùng.
- Phiên bản dịch vụ và hợp đồng tương thích mà ứng dụng yêu cầu.

Không ghi giá trị password, token hoặc private key vào tài liệu preflight hay log. Chỉ ghi tên tham chiếu secret, danh tính dùng để truy cập và mã lỗi. Nếu endpoint hoặc hostname cũng được xem là thông tin nhạy cảm trong tổ chức, cần áp dụng quyền xem phù hợp.

Kiểm tra phải dùng đúng cấu hình của môi trường đích. Một kết quả từ máy phát triển không chứng minh production có cùng DNS, route, firewall, identity hoặc secret. Staging có thể dùng endpoint, dữ liệu và quyền khác production; cần xác minh các khác biệt đó đã được khai báo.

### 4. Kiểm tra database

Database thường nằm trên đường xử lý quan trọng, vì vậy cần kiểm tra nhiều hơn khả năng mở cổng.

**Định tuyến và phân giải tên.** Xác nhận hostname database phân giải từ network namespace của workload thành địa chỉ đúng. Với private endpoint, kiểm tra DNS zone và route riêng của môi trường.

**TCP và TLS.** Xác nhận workload có thể thiết lập kết nối đến port database. Nếu database yêu cầu TLS, kiểm tra CA, hostname trong chứng chỉ, thời hạn chứng chỉ và cấu hình xác minh. Không tắt xác minh chứng chỉ chỉ để làm cho preflight vượt qua.

**Xác thực và quyền.** Dùng đúng workload identity hoặc credential mà ứng dụng sẽ sử dụng. Kiểm tra tài khoản có thể đăng nhập và có quyền tối thiểu cần thiết đối với database/schema. Kết nối thành công với tài khoản quản trị không chứng minh tài khoản ứng dụng được cấu hình đúng.

**Khả năng tương thích schema.** Xác nhận migration cần thiết đã chạy hoặc có thể chạy theo đúng thứ tự. Nếu phiên bản mới cần cột, index, extension hoặc quyền mới, preflight phải xác minh điều kiện đó. Không chạy migration phá hủy hoặc thay đổi dữ liệu thật chỉ để thử kết nối.

**Truy vấn kiểm tra an toàn.** Có thể dùng một truy vấn nhẹ, chỉ đọc, như kiểm tra danh tính database, phiên bản hoặc truy vấn hằng số. Nếu cần xác minh quyền ghi, dùng transaction thử nghiệm có rollback trên đối tượng được thiết kế riêng; tránh ghi dữ liệu nghiệp vụ thật.

**Connection pool và giới hạn.** Xác minh số kết nối mà các instance dự kiến tạo ra không vượt giới hạn database. Một rollout rolling hoặc blue-green có thể làm phiên bản cũ và mới cùng tồn tại, khiến số connection tăng tạm thời. Cần tính đến pool tối đa của từng instance, số instance, worker nền và kết nối quản trị.

**Độ trễ và tải.** Một kết nối thành công nhưng mất nhiều giây để thiết lập có thể khiến ứng dụng timeout khi traffic tăng. Ghi nhận thời gian kết nối và truy vấn kiểm tra; so sánh với ngưỡng vận hành của dịch vụ.

Ví dụ một database preflight có thể xác nhận:

1. Hostname và port đúng theo cấu hình production.
2. DNS phân giải được từ workload.
3. TCP và TLS handshake hoàn tất, chứng chỉ được xác minh.
4. Workload identity hoặc credential ứng dụng đăng nhập thành công.
5. Tài khoản có thể truy cập đúng database/schema và thực hiện truy vấn chỉ đọc.
6. Schema ở phiên bản tương thích với ứng dụng mới.
7. Connection pool dự kiến nằm trong giới hạn an toàn.

### 5. Kiểm tra các loại dịch vụ phụ thuộc khác

Mỗi loại dịch vụ cần một phép thử phản ánh thao tác mà ứng dụng thực sự cần.

**Cache.** Kiểm tra endpoint, TLS, xác thực và quyền truy cập namespace hoặc key prefix. Nếu cần kiểm tra ghi, dùng key có tiền tố preflight và TTL ngắn, tránh ghi đè dữ liệu đang dùng. Kiểm tra khả năng ứng dụng xử lý cache miss hoặc cache unavailable theo thiết kế.

**Message broker.** Kiểm tra kết nối đến broker, TLS, danh tính, quyền publish/consume và sự tồn tại của topic/queue cần thiết. Với consumer, xác minh group hoặc subscription phù hợp. Không phát sự kiện nghiệp vụ giả vào topic production nếu chưa có kênh kiểm tra riêng; có thể dùng topic thử nghiệm hoặc thao tác metadata an toàn.

**Object storage.** Kiểm tra endpoint, DNS, TLS, identity và quyền trên bucket/container cụ thể. Nếu chỉ cần đọc, hãy dùng thao tác đọc metadata hoặc object kiểm tra đã được chuẩn bị. Nếu cần xác minh ghi, dùng tên object duy nhất trong prefix thử nghiệm và dọn dẹp theo chính sách.

**HTTP API hoặc dịch vụ SaaS.** Kiểm tra DNS, TCP, TLS, token, audience, endpoint path và phiên bản API. Một HTTP 200 ở endpoint gốc không chứng minh API nghiệp vụ cần dùng hoạt động; nên gọi health endpoint hoặc thao tác kiểm tra chỉ đọc được nhà cung cấp hỗ trợ.

**Secret manager và identity provider.** Xác minh workload có thể nhận token hợp lệ, truy cập đúng secret reference và làm mới token theo thời hạn. Không in token hoặc secret vào log. Nếu ứng dụng lấy secret lúc khởi động, lỗi ở đây có thể khiến workload không sẵn sàng.

**Dịch vụ nội bộ khác.** Kiểm tra service discovery, policy giữa namespace, mTLS, quyền gọi và tương thích phiên bản. Với service mesh, cần xác minh cả sidecar/proxy và policy định tuyến nếu request đi qua lớp này.

### 6. Chạy kiểm tra từ đúng môi trường thực thi

Một phép thử chỉ có giá trị khi mô phỏng đúng điều kiện của workload:

- Chạy trong cùng cluster, subnet, network namespace hoặc deployment slot nếu có thể.
- Dùng cùng service account, managed identity hoặc workload identity mà ứng dụng sẽ dùng.
- Dùng cùng DNS resolver, proxy, sidecar, egress gateway và trust store.
- Đọc cấu hình và secret reference từ đúng môi trường đích.
- Kiểm tra đúng endpoint, port, API version và resource scope.
- Dùng timeout tương đương ứng dụng, tránh chờ vô hạn.

Một job CI chạy trên runner công cộng có thể truy cập internet nhưng không truy cập private database của production. Tương tự, một lệnh chạy từ máy quản trị có quyền rộng có thể thành công trong khi pod ứng dụng bị chặn bởi network policy hoặc thiếu IAM permission. Vì vậy, không dùng kết quả từ một vị trí có quyền khác để thay thế kiểm tra từ workload.

Khi chưa thể chạy từ đúng workload, cần ghi rõ giới hạn của phép thử. Có thể kiểm tra một phần từ runner hoặc bastion, nhưng bước xác minh cuối cùng phải diễn ra từ môi trường thực thi hoặc một probe có cùng network và identity.

### 7. Một số lệnh chẩn đoán kết nối

Các lệnh sau giúp khoanh vùng từng lớp. Thay hostname và port bằng giá trị đã được phê duyệt của môi trường đích. Chúng là công cụ chẩn đoán; cần chạy trong shell hoặc container có cùng đường mạng với ứng dụng.

**Kiểm tra DNS:**

~~~bash
getent hosts db.internal.example
~~~

Trên môi trường không có `getent`, có thể dùng công cụ DNS phù hợp như `nslookup` hoặc `dig`.

**Kiểm tra TCP:**

~~~bash
nc -vz db.internal.example 5432
~~~

Port `5432` chỉ là ví dụ thường gặp của PostgreSQL; hãy dùng port thực tế. Kết nối TCP thành công chưa xác minh TLS, đăng nhập hoặc quyền truy cập.

**Kiểm tra TLS và chứng chỉ:**

~~~bash
openssl s_client -connect api.internal.example:443 -servername api.internal.example -verify_return_error
~~~

Kết quả cần được đánh giá cùng CA trust store mà ứng dụng sử dụng. Nếu ứng dụng dùng một trust bundle riêng, phép thử bằng trust store mặc định của shell có thể cho kết quả khác.

**Kiểm tra HTTP endpoint:**

~~~bash
curl --fail --show-error --silent --connect-timeout 3 --max-time 10 https://api.internal.example/health/ready
~~~

Endpoint phải là health check hoặc probe an toàn đã được thiết kế. Không đưa token trực tiếp vào command line vì lịch sử shell và danh sách tiến trình có thể làm lộ credential. Dùng cơ chế identity hoặc công cụ cấp token an toàn của môi trường.

**Kiểm tra database bằng client chính thức:**

~~~bash
psql "host=db.internal.example port=5432 dbname=orders sslmode=verify-full" -c "SELECT 1"
~~~

Ví dụ dùng PostgreSQL và truy vấn chỉ đọc. Credential nên được cấp qua cơ chế an toàn như service identity, password prompt hoặc secret integration của môi trường; không đặt password trong URI hay command line. Với database khác, dùng client chính thức và câu lệnh kiểm tra tương ứng.

Không chạy các lệnh trên từ một môi trường khác rồi kết luận workload production đã kết nối được. Cần kiểm tra trong cùng network context và danh tính ứng dụng.

### 8. Timeout, retry và kiểm tra dịch vụ chưa sẵn sàng

Dependency có thể khởi động chậm hoặc tạm thời không phản hồi trong quá trình triển khai. Ứng dụng và preflight cần có timeout rõ ràng để tránh chờ vô hạn.

- **Connection timeout:** giới hạn thời gian thiết lập kết nối TCP hoặc socket.
- **TLS/authentication timeout:** giới hạn thời gian handshake hoặc lấy token.
- **Request/query timeout:** giới hạn thời gian thao tác sau khi đã kết nối.
- **Retry với backoff:** thử lại lỗi tạm thời theo khoảng chờ tăng dần, có jitter và số lần tối đa.
- **Circuit breaker:** ngừng gọi dependency đang lỗi trong một khoảng thời gian để tránh khuếch đại sự cố.

Không nên retry vô hạn hoặc retry mọi lỗi. Lỗi DNS tạm thời hoặc connection reset có thể thử lại trong giới hạn; lỗi xác thực, chứng chỉ không hợp lệ hoặc thiếu quyền thường cần sửa cấu hình và không tự biến mất khi retry. Retry đồng thời từ nhiều instance cũng có thể tạo tải lớn hơn lên dịch vụ đang gặp sự cố.

Nếu dependency bắt buộc chưa sẵn sàng, rollout nên chờ trong giới hạn đã định hoặc dừng và báo lỗi rõ ràng. Nếu dependency tùy chọn không sẵn sàng, ứng dụng chỉ được tiếp tục khi có chế độ suy giảm được thiết kế, quan sát được và đã được chấp nhận. Không được bỏ qua lỗi xác thực hoặc TLS để làm preflight đạt.

### 9. Readiness, liveness và dependency health

Ba khái niệm này phục vụ mục đích khác nhau:

- **Liveness:** tiến trình có còn hoạt động và có thể tiếp tục chạy không? Liveness không nên thất bại chỉ vì một dependency bên ngoài tạm thời chậm.
- **Readiness:** instance đã sẵn sàng nhận traffic chưa? Readiness có thể kiểm tra các dependency bắt buộc cho khả năng phục vụ request.
- **Dependency health:** trạng thái riêng của database, broker, cache hoặc API mà ứng dụng phụ thuộc.

Nếu database chính không truy cập được, readiness của một API phụ thuộc hoàn toàn vào database có thể báo chưa sẵn sàng để load balancer không gửi traffic mới. Nhưng liveness vẫn có thể thành công để tránh restart liên tục tất cả instance trong khi database đang bảo trì.

Không nên đưa mọi dependency tùy chọn vào readiness. Ví dụ, nếu dịch vụ email lỗi nhưng API vẫn có thể tạo đơn và xếp email vào queue, readiness có thể vẫn thành công trong khi hệ thống ghi nhận cảnh báo email degraded. Thiết kế probe cần phản ánh khả năng phục vụ thực tế và tránh tạo vòng lặp restart.

### 10. Đặt preflight gate trong quy trình triển khai

Preflight có thể chạy trước khi tạo instance mới, trước khi chuyển traffic hoặc ở cả hai thời điểm. Một gate hữu ích cần có điều kiện rõ ràng và đầu ra có thể kiểm toán.

| Gate | Kiểm tra | Điều kiện đạt |
|---|---|---|
| Cấu hình | Endpoint, port, secret reference, identity và timeout | Giá trị hợp lệ và thuộc đúng môi trường |
| Network | DNS, route, firewall và TCP | Kết nối đến đúng endpoint trong thời hạn |
| TLS | Chứng chỉ, hostname, CA và giao thức | Handshake thành công với xác minh đầy đủ |
| Identity/access | Token, credential, role và resource scope | Workload được xác thực và có đúng quyền cần thiết |
| Protocol | Database handshake, HTTP API, broker protocol | Tương thích phiên bản và endpoint |
| Application smoke test | Truy vấn hoặc thao tác kiểm tra an toàn | Chức năng thiết yếu hoạt động |
| Capacity | Connection pool, quota, rate limit và tải dự kiến | Không vượt giới hạn vận hành |

Kết quả gate nên là một trong các trạng thái:

- **PASS:** mọi điều kiện bắt buộc đạt.
- **FAIL:** có điều kiện bắt buộc không đạt; dừng rollout hoặc không chuyển traffic.
- **DEGRADED/WAIVED:** dependency tùy chọn không sẵn sàng hoặc có ngoại lệ đã được phê duyệt, với phạm vi và thời hạn cụ thể.
- **UNKNOWN:** không thu thập được bằng chứng đủ tin cậy; không được coi UNKNOWN là PASS.

Mỗi lần chạy nên lưu release identifier, artifact digest, môi trường, thời điểm, dependency đã kiểm tra, kết quả từng lớp, thời gian phản hồi, mã lỗi và phiên bản probe. Không lưu secret hoặc dữ liệu nghiệp vụ nhạy cảm trong bằng chứng.

### 11. Ví dụ: preflight cho orders-api

Giả sử nhóm chuẩn bị triển khai phiên bản mới của `orders-api`. Ứng dụng phụ thuộc vào PostgreSQL để lưu đơn hàng, Redis để cache, broker để phát sự kiện và một API thanh toán bên ngoài.

**Trước rollout**, pipeline xác nhận endpoint production và secret reference đúng. Một preflight job chạy trong cùng network zone và dùng workload identity tương ứng. Job kiểm tra DNS và TCP đến PostgreSQL, TLS với xác minh hostname, sau đó dùng danh tính ứng dụng thực hiện truy vấn chỉ đọc. Nó xác nhận schema đã ở phiên bản tương thích và tính tổng connection pool của các instance mới cùng phiên bản cũ không vượt giới hạn.

Tiếp theo, job kiểm tra Redis bằng một thao tác an toàn trong key prefix dành riêng cho probe, xác minh broker cho phép publish vào topic cần thiết mà không phát sự kiện đơn hàng thật, và gọi health endpoint của API thanh toán bằng token có scope phù hợp. Nếu API thanh toán chỉ cần cho một luồng tùy chọn, chính sách có thể cho phép ứng dụng chạy ở trạng thái degraded khi dịch vụ này gián đoạn; nếu thanh toán là chức năng chính của release, gate phải dừng rollout.

Khi tất cả dependency bắt buộc đạt, hệ thống tạo revision mới và chạy smoke test trước khi chuyển traffic. Sau khi chuyển một phần traffic, nhóm tiếp tục theo dõi lỗi kết nối, latency database, connection pool, tỷ lệ publish thành công và kết quả thanh toán. Nếu lỗi vượt ngưỡng, dừng tăng traffic và thực hiện phương án khôi phục đã chuẩn bị.

Ví dụ cho thấy kiểm tra cần phản ánh mức độ quan trọng của dependency và quyền thật của workload. Một probe dùng tài khoản quản trị hoặc từ mạng quản trị có thể tạo kết quả tốt giả tạo.

### 12. Xử lý khi kiểm tra thất bại

Khi một phép kiểm tra không đạt, hãy xác định lớp lỗi trước khi thay đổi cấu hình:

| Kết quả quan sát | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Hostname không phân giải | DNS record, private zone hoặc resolver sai | Kiểm tra tên dịch vụ, zone và DNS context của workload |
| TCP timeout | Route, firewall, network policy hoặc endpoint không phản hồi | Kiểm tra source/destination, port, route và policy |
| Connection refused | Dịch vụ chưa lắng nghe hoặc port sai | Kiểm tra trạng thái dịch vụ, port và endpoint |
| TLS handshake lỗi | CA, hostname, chứng chỉ hết hạn hoặc phiên bản TLS | Kiểm tra certificate chain, SNI, trust bundle và cấu hình TLS |
| Authentication failed | Token, secret hoặc credential sai/hết hạn | Kiểm tra identity, secret version và thời hạn; không in giá trị |
| Permission denied | Principal thiếu quyền trên database, topic, bucket hoặc API | Kiểm tra IAM/role và resource scope |
| Protocol/API mismatch | Phiên bản client và server không tương thích | Kiểm tra version contract và kế hoạch nâng cấp |
| Timeout ở truy vấn hoặc request | Tải, lock, latency hoặc timeout cấu hình quá thấp | Kiểm tra metric dịch vụ, query plan, pool và ngưỡng timeout |
| Probe thành công nhưng nghiệp vụ lỗi | Probe quá nông hoặc không đại diện | Bổ sung smoke test an toàn cho luồng quan trọng |

Nếu lỗi xuất hiện sau khi phiên bản mới khởi động, so sánh cấu hình và log giữa revision cũ và mới. Nếu mọi phiên bản cùng lỗi, khả năng cao vấn đề nằm ở dependency hoặc môi trường. Tránh thay đổi nhiều lớp cùng lúc vì sẽ làm mất dấu nguyên nhân.

### 13. Những sai lầm thường gặp

**Chỉ ping hostname rồi coi dependency đã sẵn sàng.** ICMP có thể bị chặn trong khi TCP hoạt động, hoặc ping thành công nhưng TLS và quyền ứng dụng vẫn lỗi. Cần kiểm tra đúng giao thức và thao tác ứng dụng cần dùng.

**Chạy kiểm tra từ máy cá nhân hoặc runner có quyền rộng.** Kết quả không đại diện cho network và identity của workload. Hãy chạy từ đúng môi trường hoặc probe có cùng điều kiện.

**Dùng tài khoản quản trị để thử kết nối.** Tài khoản quản trị có thể truy cập thành công dù tài khoản runtime thiếu quyền. Dùng danh tính ứng dụng và quyền tối thiểu.

**Tắt TLS verification khi gặp lỗi chứng chỉ.** Điều này che giấu vấn đề trust và có thể cho phép kết nối đến endpoint giả mạo. Cần sửa CA, hostname hoặc chứng chỉ.

**Dùng phép thử ghi dữ liệu thật.** Một preflight có thể tạo đơn hàng giả, gửi email hoặc phát sự kiện thật. Hãy dùng probe chỉ đọc, transaction rollback hoặc namespace thử nghiệm riêng.

**Retry vô hạn.** Retry không giới hạn có thể kéo dài pipeline, gây tải lên dependency và che lấp lỗi cấu hình. Cần timeout, số lần thử tối đa và backoff.

**Đưa mọi dependency vào readiness.** Một dịch vụ tùy chọn bị lỗi có thể khiến toàn bộ instance bị loại khỏi traffic. Chỉ đưa các dependency cần thiết cho khả năng phục vụ vào readiness và có trạng thái degraded riêng.

**Không tính tải kết nối khi rollout.** Phiên bản cũ và mới cùng chạy có thể nhân đôi connection pool hoặc số consumer. Cần tính tổng tải trong giai đoạn chuyển tiếp.

### 14. Danh sách kiểm tra trước khi triển khai

Trước khi cho phép rollout, nhóm nên xác nhận:

- [ ] Danh sách dependency đã được phân loại bắt buộc, tùy chọn và theo tính năng.
- [ ] Endpoint, port, protocol, timeout và phiên bản API/database đúng với môi trường đích.
- [ ] DNS phân giải đúng từ môi trường thực thi.
- [ ] Route, firewall, network policy và egress cho phép đúng đường kết nối.
- [ ] TCP và TLS handshake thành công; chứng chỉ được xác minh đầy đủ.
- [ ] Workload identity hoặc credential runtime hợp lệ và có quyền tối thiểu cần thiết.
- [ ] Database/schema tương thích; truy vấn kiểm tra không gây thay đổi dữ liệu thật.
- [ ] Cache, broker, object storage và API phụ thuộc được kiểm tra theo thao tác ứng dụng cần.
- [ ] Secret manager có thể cấp secret hoặc token cần thiết mà không lộ giá trị.
- [ ] Connection pool, quota, rate limit và tải trong giai đoạn rollout nằm trong giới hạn.
- [ ] Timeout và retry có giới hạn; lỗi xác thực/TLS không bị bỏ qua.
- [ ] Readiness phản ánh dependency bắt buộc; liveness không restart do lỗi phụ thuộc tạm thời.
- [ ] Kết quả preflight được lưu cùng release identifier và artifact digest, không chứa secret.
- [ ] Điều kiện PASS, FAIL, DEGRADED và người có quyền chấp nhận ngoại lệ đã rõ ràng.

### Kết luận

Kiểm tra kết nối trước triển khai cần xác minh toàn bộ đường đi từ cấu hình và DNS qua mạng, TCP, TLS, xác thực, ủy quyền đến giao thức và thao tác ứng dụng. Với database, cần kiểm tra cả schema, quyền, truy vấn an toàn và giới hạn connection; với cache, broker, storage và API, phép thử phải phản ánh đúng hành vi mà ứng dụng cần. Chạy probe từ đúng môi trường và danh tính giúp tránh kết quả thành công giả. Khi preflight có timeout, retry, tiêu chí PASS/FAIL/DEGRADED và bằng chứng gắn với artifact cụ thể, nhóm có thể quyết định rollout dựa trên trạng thái thực tế của các dependency.
