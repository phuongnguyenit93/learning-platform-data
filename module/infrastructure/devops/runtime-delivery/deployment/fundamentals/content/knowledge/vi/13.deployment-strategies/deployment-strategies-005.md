# Chạy hai môi trường bằng chiến lược blue-green

Một bản phát hành có thể làm ứng dụng ngừng phục vụ trong lúc thay thế tiến trình, cập nhật cấu hình hoặc khởi động phiên bản mới. Nếu phát hiện lỗi sau khi chuyển đổi, việc quay lại phiên bản trước có thể mất thêm thời gian và làm gián đoạn người dùng. Chiến lược **blue-green deployment** giảm rủi ro này bằng cách duy trì hai môi trường có khả năng phục vụ độc lập: một môi trường đang nhận traffic và một môi trường được chuẩn bị cho release tiếp theo.

Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, blue-green là cách tổ chức rollout dựa trên việc chuẩn bị môi trường mới trước khi chuyển traffic. Nhóm triển khai có thể kiểm tra green trong khi blue tiếp tục phục vụ, sau đó chuyển lưu lượng bằng một thao tác điều phối. Nếu release mới có vấn đề, traffic có thể được chuyển lại blue khi dữ liệu và dependency vẫn tương thích.

Blue-green không tự động bảo đảm rollback an toàn. Việc chuyển traffic có thể nhanh, nhưng thay đổi database, message, session, cache hoặc tác dụng phụ nghiệp vụ có thể khiến quay lại phiên bản cũ không còn an toàn. Vì vậy, cần thiết kế cả hai môi trường, dữ liệu và quy trình chuyển đổi như một hệ thống thống nhất.

## 1. Blue-green deployment là gì?

Blue-green deployment duy trì hai môi trường triển khai có cấu hình tương đương:

- **Blue:** môi trường hiện đang phục vụ người dùng.
- **Green:** môi trường được chuẩn bị cho phiên bản mới hoặc cấu hình mới.

Ở trạng thái ban đầu, blue nhận toàn bộ traffic production còn green chưa nhận traffic người dùng. Nhóm triển khai cài artifact mới vào green, cấu hình dependency, kiểm tra health và chạy smoke test. Khi green đạt điều kiện, bộ định tuyến chuyển traffic từ blue sang green.

Sau cutover, green trở thành môi trường active. Blue có thể được giữ lại trong một khoảng thời gian để hỗ trợ rollback, rồi được cập nhật thành môi trường standby cho release kế tiếp.

~~~mermaid
flowchart TD
    U[Người dùng] --> R[Load balancer / Router]
    R -->|100% traffic trước cutover| B[Blue: phiên bản hiện tại]
    R -.->|Chưa nhận traffic production| G[Green: phiên bản mới]
    B --> D[(Database và dependency)]
    G --> D
    T[Pipeline triển khai] -->|Deploy và kiểm tra| G
    T -->|Cutover sau khi đạt gate| R
~~~

Hai môi trường thường cùng kết nối đến một số dependency dùng chung như database, message broker hoặc object storage. Điều này giúp tránh phải sao chép toàn bộ dữ liệu, nhưng cũng khiến tính tương thích giữa phiên bản cũ và mới trở thành yêu cầu quan trọng.

### Đặc điểm cốt lõi

1. Hai môi trường có thể chạy song song trong giai đoạn chuyển tiếp.
2. Green được chuẩn bị và kiểm tra trước khi nhận traffic production.
3. Traffic được chuyển qua một điểm điều phối như load balancer, gateway, service mesh hoặc router.
4. Blue được giữ trong thời gian rollback đã định.
5. Sau khi xác nhận release ổn định, môi trường cũ có thể được cập nhật hoặc thu hồi.

Blue-green thường chuyển phần lớn hoặc toàn bộ traffic tại một thời điểm. Nếu chuyển theo tỷ lệ nhỏ tăng dần, đó là cách triển khai gần với canary hoặc progressive delivery, dù hai chiến lược có thể kết hợp.

## 2. Các thành phần cần có

Một triển khai blue-green cần nhiều hơn hai cụm compute. Nhóm cần xác định rõ những thành phần điều khiển traffic và những tài nguyên mà hai môi trường dùng chung hoặc tách biệt.

| Thành phần | Vai trò trong blue-green |
|---|---|
| Blue environment | Phiên bản đang phục vụ và là điểm rollback ban đầu |
| Green environment | Phiên bản mới được triển khai và kiểm tra trước cutover |
| Traffic router | Chuyển request đến blue hoặc green |
| Artifact registry | Lưu artifact bất biến được triển khai vào green |
| Configuration source | Cấp cấu hình riêng cho từng môi trường |
| Secret manager/identity | Cấp quyền và credential phù hợp |
| Database/storage | Lưu trạng thái nghiệp vụ và dữ liệu |
| Observability | Theo dõi health, latency, error rate và chỉ số nghiệp vụ |
| Deployment pipeline | Điều phối deploy, verify, cutover và rollback |

### Hai môi trường có cần giống hệt nhau?

Blue và green cần tương đồng ở các yếu tố ảnh hưởng đến hành vi: runtime, network policy, ingress, identity, resource configuration, health check, telemetry và phiên bản dependency quan trọng. Khác biệt có chủ đích như số replica, endpoint hoặc secret cần được khai báo và kiểm tra.

Nếu green có cấu hình nhỏ hơn hoặc thiếu một dependency production, smoke test thành công chưa đủ để chứng minh green có thể chịu tải thật. Capacity và failure mode cần được xác minh trước cutover.

### Hai môi trường có cần database riêng?

Không có một lựa chọn duy nhất:

- **Dùng chung database:** giảm chi phí sao chép và tránh đồng bộ dữ liệu, nhưng yêu cầu schema tương thích giữa phiên bản cũ và mới.
- **Database riêng cho từng môi trường:** tăng mức cô lập, nhưng cần sao chép hoặc đồng bộ dữ liệu và có kế hoạch cutover rõ.
- **Database có replication hoặc migration riêng:** phù hợp khi thay đổi nền dữ liệu lớn, nhưng cần quản lý replication lag, consistency và điểm chuyển đổi.

Với ứng dụng nghiệp vụ, blue và green thường dùng chung database production nếu release tương thích ngược và xuôi. Nếu phiên bản mới cần schema không tương thích, phải tách migration thành các giai đoạn hoặc thiết kế quy trình chuyển dữ liệu riêng.

## 3. Vòng đời một lần blue-green deployment

Một quy trình điển hình gồm các bước:

1. **Xác định release:** chốt artifact digest, cấu hình, schema và mục tiêu phát hành.
2. **Chuẩn bị green:** cấp hoặc cập nhật tài nguyên green, network, identity, secret và dependency.
3. **Deploy:** cài artifact mới vào green mà không thay đổi traffic production.
4. **Khởi động và warm-up:** nạp cấu hình, mở connection, làm nóng cache và chờ readiness.
5. **Verify:** chạy health check, smoke test, contract test và kiểm tra nghiệp vụ.
6. **Rehearse cutover:** xác nhận router có thể chuyển traffic và có cách chuyển ngược.
7. **Cutover:** chuyển traffic production sang green.
8. **Observe:** theo dõi tín hiệu kỹ thuật và nghiệp vụ trong cửa sổ xác minh.
9. **Rollback hoặc accept:** chuyển lại blue nếu vượt ngưỡng lỗi; nếu ổn định thì chấp nhận release.
10. **Retire/refresh:** giữ hoặc thu hồi blue theo chính sách; chuẩn bị nó cho release tiếp theo.

~~~mermaid
flowchart TD
    A[Blue đang nhận traffic] --> B[Chuẩn bị Green]
    B --> C[Deploy artifact mới]
    C --> D[Warm-up và readiness]
    D --> E[Smoke test và release verification]
    E --> F{Green đạt gate?}
    F -->|Không| G[Giữ Blue phục vụ, sửa Green]
    G --> C
    F -->|Đạt| H[Cutover traffic sang Green]
    H --> I[Theo dõi SLO và nghiệp vụ]
    I --> J{Có lỗi vượt ngưỡng?}
    J -->|Có, rollback còn an toàn| K[Chuyển traffic về Blue]
    J -->|Không| L[Accept release]
    K --> M[Điều tra và khôi phục]
    L --> N[Giữ Blue trong rollback window]
    N --> O[Retire hoặc refresh Blue]
~~~

Mỗi bước cần có điều kiện thành công và timeout. Pipeline không nên chuyển traffic chỉ vì lệnh deploy trả về thành công; green phải thực sự sẵn sàng và vượt qua các kiểm tra đã định.

## 4. Chuẩn bị môi trường green

Green phải được chuẩn bị như một môi trường production hoàn chỉnh. Việc chỉ tạo container hoặc Pod mới chưa đủ.

### Hạ tầng và cấu hình

- Tạo compute, network, storage và routing cần thiết.
- Cấp identity và quyền truy cập theo least privilege.
- Lấy cấu hình đúng môi trường và đúng release.
- Cấp secret qua secret manager hoặc workload identity.
- Xác minh DNS, TLS, certificate và policy.
- Cấu hình log, metric, trace và dashboard theo release.

### Artifact

Triển khai đúng artifact đã được kiểm tra. Nên build một lần, gắn digest bất biến và promote cùng digest qua pre-production đến green production. Không build lại image ở bước green vì artifact khác có thể chứa dependency hoặc nội dung khác với thứ đã được test.

Release record nên ghi:

- Commit/source revision.
- Artifact digest và provenance.
- Config revision.
- Database schema version.
- Feature flag state.
- Environment và region.
- Thời điểm deploy và kết quả verify.

### Capacity

Trong thời gian blue và green cùng tồn tại, hạ tầng có thể cần gần gấp đôi capacity cho lớp compute hoặc một phần dependency. Cần tính cả:

- CPU và memory cho cả hai môi trường.
- Database connection pool của blue và green.
- Cache capacity và cache warm-up.
- Node capacity, quota và placement.
- Storage, IOPS và network throughput.
- Sidecar, agent và tài nguyên dành cho rollout.

Nếu database chỉ chịu được connection của một môi trường, green có thể khởi động thành công nhưng không thể chạy song song với blue. Phải sizing capacity trước khi triển khai, hoặc điều chỉnh pool và concurrency có kiểm soát.

## 5. Kiểm tra green trước khi cutover

Green nên được kiểm tra qua một endpoint hoặc route nội bộ để không nhận traffic production trước thời điểm chuyển đổi.

Các gate thường dùng:

### Startup và readiness

- Cấu hình bắt buộc đã được nạp và validate.
- Dependency thiết yếu có thể truy cập.
- Connection pool và worker cần thiết đã khởi tạo.
- Cache/index/model bắt buộc đã warm-up hoặc có fallback hợp lệ.
- Readiness probe đạt và instance được đánh dấu available.

### Smoke test

Smoke test nên đi qua đường truy cập tương tự client thật nhưng dùng dữ liệu và tài khoản kiểm thử được phép. Ví dụ:

- Gọi endpoint health và API quan trọng.
- Đọc dữ liệu kiểm thử.
- Thực hiện một luồng nghiệp vụ sandbox hoặc không tạo tác dụng phụ.
- Xác minh authorization và TLS.
- Kiểm tra kết nối database, cache và broker.

### Release verification

Kiểm tra thêm:

- Artifact digest và config revision đúng.
- Schema và message contract tương thích.
- Không có migration chưa hoàn tất.
- Metric nền của green không có bất thường.
- Log và trace có thể truy vết release.
- Green có đủ capacity để nhận tải dự kiến.
- Router có thể truy cập green và chuyển đổi theo kế hoạch.

Không nên dùng một phép thử đơn giản duy nhất để kết luận green đã sẵn sàng. Health check xác nhận instance có thể phục vụ; smoke test kiểm tra một số luồng; load/performance test và canary xác nhận thêm hành vi dưới tải.

## 6. Cutover: chuyển traffic từ blue sang green

Cutover là thời điểm thay đổi điểm nhận traffic production. Cơ chế phụ thuộc kiến trúc:

- **Load balancer target group:** thay backend target active.
- **Ingress/Gateway:** cập nhật route hoặc backend service.
- **Service mesh:** thay cluster destination hoặc routing rule.
- **Reverse proxy:** đổi upstream.
- **DNS:** đổi record trỏ đến endpoint mới.
- **Platform slot:** đổi active slot giữa hai deployment slot.

Cần ưu tiên cơ chế có thời gian propagation, hành vi connection và khả năng rollback đã được hiểu rõ.

### Cutover qua load balancer

Với load balancer, blue và green có thể được đăng ký thành hai target group. Trước cutover, listener gửi traffic đến blue. Khi green đạt gate, pipeline cập nhật listener hoặc weight để chuyển sang green.

Ưu điểm là thay đổi thường tập trung tại một điểm và không cần thay đổi client. Tuy nhiên, cần kiểm tra thời gian propagation, connection draining, sticky session, health check và cách giữ target blue sẵn sàng.

### Cutover qua DNS

DNS có thể trỏ hostname đến endpoint blue hoặc green. Tuy nhiên, client và resolver có thể cache record theo TTL; một số kết nối sống lâu còn giữ endpoint cũ sau khi DNS đã thay đổi.

Vì vậy, DNS cutover thường không phải thao tác tức thời. Cần giảm TTL từ trước nếu phù hợp, giữ blue hoạt động đủ lâu và xác minh client thực tế đã chuyển. Không nên giả định tất cả người dùng sẽ đổi endpoint ngay sau khi cập nhật record.

### Cutover có kiểm soát

Một trình tự cutover nên:

1. Xác nhận green vẫn Ready ngay trước khi chuyển.
2. Xác nhận database và dependency không có thay đổi gây mất tương thích.
3. Ghi nhận trạng thái router và traffic baseline.
4. Cập nhật route theo cơ chế đã chọn.
5. Chờ propagation và connection draining.
6. Chạy smoke test qua endpoint production.
7. Xác nhận request mới đến green.
8. Theo dõi lỗi, latency và chỉ số nghiệp vụ.
9. Giữ blue trong thời gian rollback window.

Nếu router hỗ trợ weighted routing, có thể chuyển qua một tỷ lệ nhỏ trước khi đưa toàn bộ traffic sang green. Đây là cách kết hợp blue-green với canary/progressive delivery, giúp phát hiện vấn đề trước khi cutover hoàn toàn.

## 7. Rollback từ green về blue

Lợi ích chính của blue-green là có thể giữ phiên bản trước trong trạng thái sẵn sàng. Khi green gây lỗi sau cutover, nhóm có thể chuyển route về blue.

Rollback traffic thường đơn giản hơn rollback toàn bộ hệ thống, nhưng chỉ an toàn khi blue vẫn có thể xử lý trạng thái dữ liệu hiện tại.

### Điều kiện rollback

Trước release cần xác định:

- Blue còn chạy và có đủ capacity để nhận lại traffic không?
- Blue có tương thích với schema database hiện tại không?
- Message mới hoặc event mới có được blue hiểu không?
- Session và token có tương thích giữa hai phiên bản không?
- Green có tạo dữ liệu hoặc tác dụng phụ mà blue không xử lý được không?
- Các migration có thể đảo ngược hay cần forward fix?
- Blue có còn secret, certificate và quyền truy cập hợp lệ không?

Nếu green đã ghi dữ liệu theo format mới mà blue không hiểu, đổi traffic về blue có thể làm lỗi nghiêm trọng hơn. Rollback plan cần bao gồm khả năng tương thích dữ liệu, không chỉ lệnh đổi route.

### Cửa sổ rollback

Giữ blue trong một khoảng thời gian đã định sau cutover. Khoảng này phải đủ để quan sát các luồng nghiệp vụ, batch job và tác vụ định kỳ có thể không xuất hiện ngay. Khi hết cửa sổ, nếu release ổn định và không còn yêu cầu rollback nhanh, blue có thể được retire hoặc refresh.

Không nên xóa blue ngay sau khi chuyển traffic thành công. Nhưng cũng không nên giữ vô thời hạn mà không có mục tiêu, vì tài nguyên và phiên bản cũ có thể tạo chi phí, rủi ro bảo mật và drift.

### Quy trình rollback

1. Kích hoạt điều kiện rollback đã định, ví dụ error rate hoặc business failure vượt ngưỡng.
2. Kiểm tra blue còn Ready và có thể nhận tải.
3. Chuyển route về blue.
4. Chờ propagation và drain connection từ green.
5. Chạy smoke test qua endpoint production.
6. Xác nhận chỉ số người dùng phục hồi.
7. Giữ green để thu thập log và điều tra nếu an toàn.
8. Xử lý dữ liệu hoặc tác dụng phụ do green tạo ra trước khi thử lại.

## 8. Database migration và tương thích dữ liệu

Database là một trong những phần khó nhất của blue-green. Hai phiên bản cùng chạy trong một khoảng thời gian, nên schema phải tương thích với cả phiên bản cũ và mới.

### Expand–Migrate–Contract

Một mẫu phổ biến là tách thay đổi schema thành ba giai đoạn:

1. **Expand:** thêm cột/bảng/index mới theo cách phiên bản cũ vẫn hoạt động.
2. **Migrate:** triển khai code có thể đọc/ghi cấu trúc cũ và mới; backfill dữ liệu; chuyển dần logic.
3. **Contract:** chỉ xóa cấu trúc cũ sau khi mọi phiên bản và consumer không còn sử dụng.

Ví dụ, green muốn thay trường `customer_name` bằng `first_name` và `last_name`. Có thể thêm hai cột mới, backfill từ trường cũ, triển khai code tương thích cả hai dạng, chuyển dần ghi/đọc rồi mới xóa trường cũ sau rollback window.

### Tránh migration phá vỡ rollback

Một migration xóa cột hoặc đổi kiểu dữ liệu ngay trước cutover có thể khiến blue không còn hoạt động. Migration nên được thiết kế theo hướng tương thích ngược và xuôi trong thời gian hai phiên bản cùng tồn tại.

Cần kiểm tra:

- Migration có khóa bảng hoặc gây downtime không?
- Backfill có làm tăng tải database không?
- Có thể chạy lại an toàn không?
- Blue và green cùng ghi dữ liệu có xung đột không?
- Rollback có cần đảo dữ liệu không?
- Có điểm nào không thể quay lại sau khi dữ liệu đã được chuyển đổi?

Không phải mọi migration đều có thể rollback bằng cách chạy migration ngược. Với thay đổi dữ liệu mất thông tin, forward fix hoặc phục hồi từ backup có thể là lựa chọn duy nhất.

## 9. Session, cache và trạng thái dùng chung

Hai môi trường chạy song song cần xử lý trạng thái runtime và trạng thái người dùng.

### Session

Nếu session chỉ nằm trong memory của blue, khi traffic chuyển sang green người dùng có thể bị đăng xuất hoặc mất trạng thái. Các cách xử lý:

- Lưu session trong kho dùng chung như Redis hoặc database.
- Dùng token stateless có thời hạn và key tương thích.
- Đồng bộ session trước cutover nếu nền tảng hỗ trợ.
- Duy trì sticky session trong giai đoạn chuyển tiếp nếu phù hợp, nhưng không xem đây là giải pháp cho mọi trạng thái.

Cần kiểm tra phiên bản session format, encryption key, cookie name, token claim và cách xử lý session hết hạn. Blue và green phải hiểu session do phiên bản kia tạo trong rollback window.

### Cache

Cache riêng của mỗi môi trường có thể khác nhau. Green cần warm-up trước cutover nếu cache miss có thể tạo tải lớn lên database. Cache dùng chung cần version namespace hoặc format tương thích để code cũ và mới không ghi đè dữ liệu theo cấu trúc khác nhau.

### File và object storage

Nếu cả hai môi trường cùng ghi file, cần quy ước object key, version và ownership. Tránh để green ghi đè file mà blue vẫn đang phục vụ hoặc dùng tên tệp có format không tương thích. Nếu cần chuyển dữ liệu file, hãy xác định đồng bộ, checksum và thời điểm cutover.

## 10. Background worker, scheduler và message broker

Không chỉ web traffic cần chuyển đổi. Worker và scheduler cũng có thể chạy trong cả blue và green.

Nếu hai môi trường cùng consume một queue, số consumer tăng gấp đôi và có thể làm thay đổi throughput, ordering hoặc side effect. Nếu cả hai scheduler cùng phát một job định kỳ, công việc có thể chạy trùng.

Cần lựa chọn rõ:

- Green chỉ chạy web/API trong giai đoạn kiểm tra, worker chưa consume.
- Worker green được đăng ký nhưng pause cho đến khi cutover.
- Blue ngừng nhận task mới, drain in-flight work rồi green tiếp quản.
- Consumer group dùng chung với cơ chế rebalance và idempotency phù hợp.
- Scheduler có leader election, distributed lock hoặc execution ID duy nhất.

Message schema phải tương thích giữa hai phiên bản trong thời gian chuyển tiếp. Nếu green phát message mà blue không đọc được, rollback có thể thất bại dù traffic đã chuyển lại. Có thể dùng versioned topic/queue hoặc thay đổi schema theo hướng mở rộng tương thích.

## 11. Bảo mật và quyền truy cập của hai môi trường

Green cần quyền đủ để phục vụ nhưng không nên dùng chung credential hoặc quyền quản trị rộng của blue một cách tùy tiện.

Các điểm cần kiểm tra:

- Workload identity và service account riêng hoặc có scope rõ.
- Secret reference đúng môi trường.
- Database role có quyền tối thiểu và tương thích với migration.
- Certificate, hostname và TLS policy hợp lệ.
- Network policy cho phép green truy cập dependency cần thiết.
- Audit log ghi nhận deploy, config change và cutover.
- Quyền điều khiển traffic được giới hạn cho pipeline/role được phép.

Nếu blue và green cùng dùng một secret, cần xác định rotation và thu hồi sao cho không làm môi trường còn lại mất khả năng phục vụ. Trong rollback window, credential cũ có thể cần duy trì cho cả hai phiên bản.

## 12. Quan sát sau cutover

Ngay sau cutover, theo dõi tín hiệu theo release và môi trường. Không chỉ xem Pod hoặc instance có Healthy hay không.

### Tín hiệu kỹ thuật

- Request rate và tỷ lệ traffic thực tế đến green.
- HTTP/gRPC error rate và timeout.
- p50, p95, p99 latency.
- CPU, memory, throttling và restart.
- Connection pool wait, database latency và lock wait.
- Cache hit ratio và eviction.
- Queue lag, retry và dead-letter queue.
- Network error, TLS handshake và gateway 5xx.

### Tín hiệu nghiệp vụ

- Tỷ lệ tạo đơn/thanh toán thành công.
- Số giao dịch bị từ chối bất thường.
- Tỷ lệ job hoàn tất và thời gian xử lý.
- Số bản ghi trùng hoặc thiếu.
- Tỷ lệ webhook/message được xử lý.
- Tác động đến người dùng và hệ thống tích hợp.

### Điều kiện accept hoặc rollback

Ngưỡng phải được xác định trước release. Ví dụ, nếu error rate vượt ngưỡng trong một cửa sổ liên tục, p95 latency tăng mạnh hoặc chỉ số nghiệp vụ giảm, pipeline dừng rollout và kích hoạt quy trình rollback.

Tránh rollback chỉ vì một spike ngắn chưa được xác minh, nhưng cũng không chờ quá lâu khi có dấu hiệu mất dữ liệu hoặc tác dụng phụ không thể đảo ngược. Với sự cố nghiêm trọng, ưu tiên khôi phục dịch vụ và bảo toàn dữ liệu.

## 13. Tự động hóa blue-green trong CI/CD

Pipeline nên quản lý blue/green như hai slot có trạng thái rõ ràng. Trạng thái active được đọc từ traffic router hoặc release metadata, không dựa vào giả định tên màu cố định.

Một pipeline tham khảo:

| Giai đoạn | Công việc | Điều kiện hoàn tất |
|---|---|---|
| Build | Build, test, scan và ký artifact | Artifact digest được ghi nhận |
| Prepare | Xác định slot inactive, cấp capacity và config | Môi trường đích sẵn sàng |
| Deploy | Cài artifact vào slot inactive | Workload đã triển khai |
| Warm-up | Nạp cache, connection và dữ liệu cần thiết | Warm-up hoàn tất |
| Verify | Health, smoke, contract và integration test | Các gate đạt |
| Pre-cutover | Kiểm tra schema, session, worker và router | Rollback/cutover plan hợp lệ |
| Cutover | Chuyển traffic | Router xác nhận trạng thái mới |
| Observe | Theo dõi SLO và nghiệp vụ | Cửa sổ quan sát đạt |
| Accept | Ghi nhận release active | Release được chấp nhận |
| Retain/Retire | Giữ slot cũ rồi refresh/thu hồi | Hết rollback window |

Pipeline cần có lock hoặc cơ chế concurrency control để hai release không đồng thời thay đổi active slot. Nếu hai pipeline cùng đọc trạng thái blue active rồi cùng deploy green, lần cutover thứ hai có thể ghi đè quyết định của lần đầu.

### Idempotency và trạng thái pipeline

Các bước prepare/deploy/verify nên có thể chạy lại an toàn. Cutover cần ghi nhận release ID và trạng thái trước/sau. Nếu pipeline mất kết nối ngay sau khi router đã đổi traffic, lần chạy lại phải đọc trạng thái thực tế trước khi thực hiện cutover lần nữa.

Cần lưu:

- Active slot trước và sau.
- Artifact digest và config revision.
- Database schema version.
- Thời điểm cutover.
- Người hoặc pipeline phê duyệt.
- Kết quả smoke test và cửa sổ quan sát.
- Rollback decision và lý do nếu có.

## 14. Ví dụ: triển khai orders-api bằng blue-green

Giả sử orders-api chạy trên Kubernetes, được truy cập qua gateway và dùng PostgreSQL, Redis cùng message broker.

**Trước release:** blue đang chạy phiên bản 2.3.0 và nhận toàn bộ traffic. Pipeline build phiên bản 2.4.0 một lần, ghi image digest và chạy test ở pre-production.

**Chuẩn bị green:** pipeline triển khai 2.4.0 vào namespace hoặc nhóm workload green, cấp cấu hình production, secret reference và workload identity. Green có ba replica và chưa được gateway gửi traffic production. Database vẫn dùng chung.

**Kiểm tra tương thích:** migration chỉ thêm cột mới và giữ cột cũ. Code 2.3.0 và 2.4.0 đều có thể hoạt động trong schema mở rộng. Green chạy readiness, smoke test đọc/ghi trên dữ liệu kiểm thử được phép và xác minh message contract.

**Warm-up:** green tạo connection pool giới hạn, nạp cache các key ưu tiên và chạy request tính giá thử. Pipeline xác nhận readiness và capacity.

**Cutover:** gateway đổi backend active từ blue sang green. Pipeline chờ propagation, gọi smoke test qua hostname production và theo dõi tỷ lệ tạo đơn, p95 latency, database connection và queue lag.

**Rollback giả định:** nếu green làm tỷ lệ tạo đơn lỗi vượt ngưỡng, pipeline kiểm tra blue còn Ready và schema vẫn tương thích, sau đó chuyển gateway về blue. Green được giữ để điều tra. Vì migration chỉ mở rộng schema và chưa xóa trường cũ, blue vẫn có thể hoạt động.

**Accept:** nếu green ổn định hết rollback window, release được chấp nhận. Nhóm tiếp tục migration dữ liệu và chỉ xóa trường cũ ở một release sau khi xác nhận không còn code 2.3.0 sử dụng.

Ví dụ này minh họa rằng cutover traffic và thay đổi dữ liệu cần tách biệt. Có thể chuyển phiên bản ứng dụng nhanh, nhưng việc contract schema nên diễn ra sau khi rollback không còn cần phiên bản cũ.

## 15. Ưu điểm, chi phí và giới hạn

| Khía cạnh | Lợi ích | Chi phí hoặc giới hạn |
|---|---|---|
| Downtime | Có thể cutover nhanh khi green đã sẵn sàng | Router và connection propagation vẫn cần thời gian |
| Rollback | Có thể chuyển traffic về môi trường cũ | Chỉ an toàn nếu dữ liệu và dependency tương thích |
| Kiểm thử | Green được kiểm tra trước khi phục vụ | Smoke test không tái tạo hoàn toàn traffic thật |
| Cô lập | Hai slot tách biệt giúp kiểm soát release | Dependency dùng chung vẫn tạo coupling |
| Capacity | Có thể chuẩn bị đầy đủ trước cutover | Cần tài nguyên cho hai môi trường cùng tồn tại |
| Vận hành | Quy trình chuyển đổi rõ ràng | Cần quản lý active slot, config và pipeline concurrency |
| Data migration | Có thời gian kiểm tra tương thích | Migration phá vỡ tương thích làm rollback khó |
| Session/state | Có thể chuẩn bị môi trường mới trước | Session cục bộ và stateful workload cần chiến lược riêng |

### Khi nào phù hợp?

Blue-green thường phù hợp khi:

- Cần giảm thời gian gián đoạn lúc release.
- Có thể duy trì hai môi trường hoặc hai slot song song.
- Traffic có thể được chuyển qua một router tập trung.
- Ứng dụng stateless hoặc trạng thái được lưu ở nơi dùng chung.
- Database và message schema có thể tương thích trong giai đoạn chuyển tiếp.
- Có nhu cầu rollback nhanh về phiên bản trước.

### Khi nào cần cân nhắc?

- Hạ tầng quá đắt để chạy hai môi trường cùng lúc.
- Workload stateful khó nhân đôi hoặc chuyển đổi.
- Migration không thể tương thích với phiên bản cũ.
- Client giữ kết nối dài và khó chuyển route.
- Dependency không đủ capacity cho hai môi trường.
- Job nền hoặc scheduler có tác dụng phụ khó phối hợp.
- Traffic được điều phối phân tán và không có điểm cutover đáng tin cậy.

Blue-green có thể áp dụng cho một service hoặc một phần hệ thống. Không nhất thiết phải nhân đôi toàn bộ nền tảng nếu các dependency được chia sẻ an toàn và có hợp đồng tương thích.

## 16. Những lỗi thường gặp

- **Green chỉ được deploy nhưng chưa được verify:** cutover đưa lỗi cấu hình hoặc dependency đến người dùng.
- **Build artifact khác nhau giữa staging và green:** kết quả test không xác minh đúng nội dung sẽ chạy.
- **Không tính capacity cho hai môi trường:** green khởi động làm database hoặc cluster quá tải.
- **Chuyển DNS và kỳ vọng tức thời:** cache DNS và connection lâu dài tiếp tục đưa traffic đến blue.
- **Xóa blue ngay sau cutover:** mất khả năng rollback nhanh.
- **Rollback không kiểm tra schema:** blue không hiểu dữ liệu do green tạo ra.
- **Hai môi trường cùng consume message:** tăng throughput ngoài dự kiến hoặc tạo tác dụng phụ trùng.
- **Hai scheduler cùng chạy:** job định kỳ bị kích hoạt hai lần.
- **Session chỉ nằm trong memory:** người dùng mất phiên sau cutover.
- **Cache format không tương thích:** hai phiên bản ghi/đọc dữ liệu cache khác nhau.
- **Không có concurrency lock cho pipeline:** nhiều release cùng thay đổi active slot.
- **Không theo dõi nghiệp vụ:** health check xanh nhưng giao dịch thực tế thất bại.
- **Giữ slot cũ vô thời hạn:** chi phí và rủi ro bảo mật tăng.
- **Contract migration quá sớm:** rollback window kết thúc trên thực tế trước khi nhóm xác nhận.

## 17. Checklist blue-green trước production

### Chuẩn bị

- [ ] Xác định rõ blue active và green inactive.
- [ ] Artifact có digest bất biến và release record.
- [ ] Hai môi trường tương đồng về runtime, network, identity và telemetry.
- [ ] Cấu hình và secret đúng môi trường.
- [ ] Đã tính capacity cho hai môi trường và dependency dùng chung.
- [ ] Database, message và session tương thích trong giai đoạn chuyển tiếp.

### Verify green

- [ ] Startup, readiness và warm-up hoàn tất.
- [ ] Smoke test và contract test đạt.
- [ ] Green có đủ capacity và dependency sẵn sàng.
- [ ] Router có thể truy cập green nhưng chưa gửi traffic production.
- [ ] Worker/scheduler chưa tạo tác dụng phụ ngoài kế hoạch.
- [ ] Các metric và dashboard theo release hoạt động.

### Cutover

- [ ] Có người hoặc pipeline chịu trách nhiệm quyết định cutover.
- [ ] Active slot và router state được đọc lại ngay trước thao tác.
- [ ] Đã xác định propagation và connection draining.
- [ ] Có smoke test sau cutover.
- [ ] Có ngưỡng accept/rollback dựa trên SLO và nghiệp vụ.
- [ ] Blue vẫn sẵn sàng trong rollback window.

### Sau cutover

- [ ] Traffic thực tế đến đúng green.
- [ ] Error rate, latency, saturation và business metric đạt.
- [ ] Không có message/job bị xử lý trùng hoặc bỏ sót.
- [ ] Schema và dữ liệu vẫn tương thích với phương án rollback.
- [ ] Release record được lưu đầy đủ.
- [ ] Blue chỉ được retire sau khi hết rollback window và có xác nhận.

## Kết luận

Blue-green deployment chuẩn bị phiên bản mới trong môi trường green song song với blue đang phục vụ, kiểm tra green trước rồi chuyển traffic qua một điểm điều phối. Cách này giảm thời gian cutover và giữ lại đường quay về phiên bản trước trong một khoảng thời gian xác định.

Để triển khai an toàn, cần sizing cho hai môi trường, kiểm tra readiness và smoke test, quản lý session/cache/worker, giữ tương thích database và message, theo dõi chỉ số sau cutover và xác định điều kiện rollback trước release. Khi traffic routing và vòng đời dữ liệu được phối hợp, blue-green trở thành một chiến lược phát hành có thể lặp lại, kiểm soát và phục hồi.

