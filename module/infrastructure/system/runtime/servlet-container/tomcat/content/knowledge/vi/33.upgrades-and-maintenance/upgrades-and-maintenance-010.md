# Triển khai thử, quan sát và chuẩn bị quay lui khi vận hành Apache Tomcat

Một đợt nâng cấp Tomcat hoặc phát hành ứng dụng web Java chỉ được xem là an toàn khi đội vận hành có thể đưa phiên bản mới vào phục vụ theo từng bước, nhận biết sớm dấu hiệu bất thường và khôi phục phiên bản ổn định trong thời gian đã định. Việc WAR đã deploy thành công hoặc cổng HTTP đã mở chưa đủ chứng minh hệ thống sẵn sàng nhận toàn bộ lưu lượng.

Bài học này trình bày cách tổ chức triển khai thử (canary), quan sát sau triển khai và chuẩn bị quay lui (rollback) cho hệ thống chạy Apache Tomcat. Quy trình áp dụng cho nâng cấp phiên bản Tomcat, thay đổi JDK, cấu hình connector, thư viện dùng chung hoặc phát hành WAR. Mỗi thay đổi cần có phạm vi thử nghiệm, tín hiệu đánh giá, điều kiện dừng và phương án khôi phục được xác định trước.

## 1. Phân biệt triển khai thử, rolling và blue-green

Triển khai thử đưa phiên bản mới đến một phần nhỏ lưu lượng hoặc một nhóm instance trước khi mở rộng. Mục tiêu là phát hiện lỗi trong điều kiện production với phạm vi ảnh hưởng được giới hạn.

Ba cách triển khai thường gặp:

| Chiến lược | Cách hoạt động | Khi phù hợp | Điểm cần kiểm soát |
|---|---|---|---|
| Canary | Đưa một instance hoặc một tỷ lệ nhỏ lưu lượng sang phiên bản mới, sau đó tăng dần | Có load balancer, khả năng định tuyến và metrics theo phiên bản | So sánh canary với nhóm ổn định; giữ giới hạn lưu lượng và điều kiện dừng |
| Rolling | Thay từng instance trong cụm, các instance còn lại tiếp tục phục vụ | Cụm có nhiều instance tương đương và đủ capacity dự phòng | Sức tải của phần còn lại, khả năng tương thích session và thời gian drain |
| Blue-green | Duy trì hai nhóm môi trường; chuyển lưu lượng từ nhóm cũ sang nhóm mới khi nhóm mới đã kiểm tra đạt | Có thể vận hành song song hai nhóm và chuyển tuyến nhanh | Đồng bộ dữ liệu, cấu hình, session, tài nguyên và chi phí chạy song song |

Canary là một cách giới hạn rủi ro theo lưu lượng; rolling và blue-green là cách tổ chức thay thế instance hoặc môi trường. Có thể kết hợp chúng. Ví dụ, tạo nhóm Tomcat mới theo mô hình blue-green, chuyển 1% lưu lượng sang nhóm mới để canary, rồi mở rộng dần.

Không phải hệ thống nào cũng cần canary theo phần trăm. Một dịch vụ nội bộ ít request có thể triển khai thử trên một instance với tập kiểm thử tổng hợp và người dùng thử được định tuyến riêng. Điều quan trọng là phiên bản mới có thể được kiểm tra độc lập và phạm vi ảnh hưởng có thể kiểm soát.

## 2. Chuẩn bị trước khi phát hành

### 2.1. Xác định chính xác những gì sẽ thay đổi

Một đợt phát hành có thể gồm nhiều thành phần: JDK, Tomcat, WAR, thư viện trong `lib`, cấu hình `server.xml`, chứng thư TLS, biến môi trường, datasource hoặc schema database. Nếu thay đổi quá nhiều thành phần cùng lúc, việc xác định nguyên nhân khi có lỗi sẽ khó hơn.

Tạo bản ghi phát hành với tối thiểu các thông tin:

- Phiên bản Tomcat, JDK và ứng dụng hiện tại; phiên bản mục tiêu tương ứng.
- Artifact WAR hoặc gói cài đặt, mã băm và nguồn build.
- Các file cấu hình thay đổi, biến môi trường và tham số JVM.
- Các thay đổi schema, dữ liệu hoặc cấu hình bên ngoài.
- Instance hoặc nhóm người dùng được thử nghiệm đầu tiên.
- Người phụ trách triển khai, theo dõi, quyết định tiếp tục và thực hiện rollback.
- Thời gian quan sát tối thiểu, điều kiện chấp nhận và điều kiện dừng.
- Phiên bản ổn định gần nhất cùng vị trí lưu artifact, cấu hình và hướng dẫn khôi phục.

Artifact phải có định danh bất biến. Không ghi đè một file WAR đã phát hành bằng nội dung khác nhưng vẫn giữ nguyên tên hoặc version. Lưu checksum để xác nhận file triển khai đúng là file đã kiểm thử.

~~~bash
sha256sum app-2.4.0.war
~~~

Trên Windows có thể dùng:

~~~powershell
Get-FileHash .\app-2.4.0.war -Algorithm SHA256
~~~

### 2.2. Kiểm tra tương thích Tomcat và JDK

Đối chiếu phiên bản Tomcat mục tiêu với JDK được hỗ trợ, phiên bản Servlet/Jakarta Servlet, thư viện ứng dụng và các thành phần tích hợp. Đọc migration guide và changelog của phiên bản đích, đặc biệt khi nâng cấp major version.

Một thay đổi quan trọng là ranh giới giữa Tomcat 9 và Tomcat 10: Tomcat 10 chuyển từ namespace Java EE `javax.*` sang `jakarta.*` đối với các API tương ứng. Ứng dụng và thư viện phụ thuộc cần được chuyển đổi hoặc xây dựng lại phù hợp. Không giả định WAR chạy được trên Tomcat mới chỉ vì nó đã chạy trên Tomcat cũ.

Kiểm tra thêm:

- `server.xml`, connector, executor, realm, resource, valve và host.
- TLS protocol, cipher, keystore, truststore và cách cấu hình certificate.
- Logging, JULI, logback/log4j và thư viện logging trong ứng dụng.
- JDBC driver, connection pool, JNDI resource và các thư viện đặt trong `CATALINA_HOME/lib` hoặc `CATALINA_BASE/lib`.
- Các tham số JVM, GC, heap, direct memory, system properties và biến môi trường.
- Cơ chế session persistence, sticky session hoặc session replication.
- Health endpoint, reverse proxy, load balancer, firewall và cổng quản trị.

Cấu hình mặc định có thể thay đổi giữa các phiên bản. Hãy so sánh cấu hình hiện hành với mẫu cấu hình của phiên bản mục tiêu và ghi rõ những giá trị được giữ lại, thay đổi hoặc loại bỏ. Không sao chép nguyên một file `server.xml` cũ sang phiên bản mới mà không kiểm tra các thuộc tính và phần tử đã thay đổi.

### 2.3. Tạo baseline trước triển khai

Baseline là dữ liệu của phiên bản ổn định dưới điều kiện tải đại diện. Thu thập trong khoảng thời gian đủ dài để nhận diện biến động bình thường:

| Nhóm chỉ số | Dữ liệu cần ghi nhận |
|---|---|
| Lưu lượng | Request/giây, số request theo endpoint, phân bố loại request |
| Độ trễ | p50, p95, p99, thời gian phản hồi theo endpoint |
| Độ tin cậy | HTTP 5xx, timeout, lỗi ứng dụng, tỷ lệ request thành công |
| JVM | Heap sau GC, Metaspace, số thread, CPU, GC pause và tần suất GC |
| Tomcat | Thread đang bận, tổng thread, request count, error count, processing time |
| Phụ thuộc | Connection pool, database latency, lỗi gọi dịch vụ ngoài, queue depth |
| Hạ tầng | CPU, RSS, bộ nhớ container, network, disk và giới hạn tài nguyên |

Ghi lại cả số tuyệt đối và tỷ lệ. Ví dụ, số lỗi 5xx tăng từ 1 lên 3 có ý nghĩa khác với tăng từ 100 lên 300 khi lưu lượng cũng tăng gấp ba. Khi so sánh hai nhóm, hãy tính tỷ lệ lỗi trên tổng request và phân tích cùng loại endpoint hoặc cùng nhóm request.

Không dùng một ngưỡng chung cho mọi ứng dụng. Đặt mục tiêu dựa trên SLO, baseline, tải thực tế và khả năng phục hồi. Ví dụ, nếu p95 bình thường là 180 ms và SLO cho phép tối đa 400 ms, nhóm phát hành có thể đặt ngưỡng cảnh báo thấp hơn giới hạn SLO để có thời gian dừng rollout.

### 2.4. Kiểm tra khả năng quay lui trước khi phát hành

Rollback phải có thể thực hiện bằng quy trình đã diễn tập, với artifact và cấu hình cũ sẵn sàng. Trước khi bắt đầu, xác minh:

- WAR hoặc image của phiên bản ổn định còn truy cập được.
- Bộ cài Tomcat và JDK cũ, hoặc instance cũ, vẫn sẵn sàng.
- Cấu hình phiên bản cũ được lưu cùng phiên bản phát hành.
- Có thể chuyển lưu lượng về nhóm cũ hoặc khởi động lại instance cũ.
- Database vẫn tương thích với cả phiên bản ứng dụng cũ và mới trong giai đoạn rollout.
- Có đủ capacity để phục vụ tải khi một nhóm instance bị rút khỏi load balancer.
- Người thực hiện biết chính xác lệnh, đường dẫn, thứ tự và bước xác minh sau rollback.

Chỉ có bản backup không đồng nghĩa đã có phương án rollback. Cần xác định thời gian khôi phục dự kiến, dữ liệu nào có thể mất, những thao tác nào không thể đảo ngược và cách xử lý request đang chạy.

## 3. Chuẩn bị môi trường Tomcat để triển khai thử

### 3.1. Tách binary, cấu hình và dữ liệu runtime

Tomcat hỗ trợ tách `CATALINA_HOME` và `CATALINA_BASE`:

- `CATALINA_HOME` chứa bộ binary Tomcat.
- `CATALINA_BASE` chứa cấu hình, ứng dụng, log, thư mục tạm và dữ liệu runtime của một instance.

Cách tách này giúp quản lý nhiều instance hoặc thay bộ binary theo phiên bản mà vẫn giữ được cấu hình riêng của instance. Khi nâng cấp, có thể cài phiên bản Tomcat mới vào một thư mục `CATALINA_HOME` mới, rồi cấu hình `CATALINA_BASE` đã được rà soát cho phiên bản đó.

Không chia sẻ cùng một thư mục `webapps`, `work`, `temp` hoặc thư mục log cho hai instance chạy song song. Mỗi instance cần port, PID, thư mục runtime và tài nguyên ghi riêng. Không để hai tiến trình cùng deploy hoặc ghi vào một vị trí WAR/docBase.

### 3.2. Chuẩn bị hai nhóm instance độc lập

Ví dụ, nhóm ổn định và nhóm thử nghiệm có thể được đặt sau cùng một load balancer:

~~~text
                         +----------------------+
Client ---------------->| Load balancer / proxy |
                         +----------+-----------+
                                    |
                     +--------------+--------------+
                     |                             |
               Nhóm stable                    Nhóm canary
               Tomcat A, B                    Tomcat C
               WAR 2.3.5                      WAR 2.4.0
               JDK/Tomcat cũ                  JDK/Tomcat mới
~~~

Mô hình này giúp định tuyến request đến từng nhóm và so sánh metrics theo phiên bản. Nếu chỉ có một instance, có thể dùng môi trường staging gần production hoặc một instance riêng nhận traffic thử nghiệm.

Cần xác định rõ cách chia session. Sticky session có thể khiến một người dùng tiếp tục vào nhóm cũ trong khi người dùng khác vào nhóm mới. Nếu session không tương thích giữa hai phiên bản, không được chuyển ngẫu nhiên request của cùng một session sang hai nhóm. Có thể dùng nhóm người dùng thử riêng, drain session cũ hoặc thiết kế session tương thích ngược.

### 3.3. Kiểm tra readiness trước khi nhận traffic

Một instance mới chỉ được đưa vào load balancer khi đã qua các bước:

1. JVM khởi động với đúng JDK, tham số và giới hạn bộ nhớ.
2. Tomcat khởi động không có lỗi cấu hình, bind port hoặc load class.
3. Ứng dụng deploy hoàn tất; không còn lỗi khởi tạo datasource, JNDI, listener hoặc servlet.
4. Health check của ứng dụng trả trạng thái sẵn sàng.
5. Kiểm tra luồng nghiệp vụ chính, database và dịch vụ phụ thuộc.
6. Kiểm tra TLS, hostname, certificate chain và kết nối từ reverse proxy.
7. Metrics, log và trace được gắn nhãn nhận diện instance, môi trường và phiên bản.

Tách hai trạng thái **liveness** và **readiness** nếu hệ thống có hỗ trợ. Liveness trả lời tiến trình còn hoạt động hay không; readiness trả lời instance đã đủ điều kiện nhận request hay chưa. Một JVM có thể đang sống nhưng ứng dụng chưa hoàn tất khởi tạo hoặc mất kết nối database, khi đó không nên nhận lưu lượng.

## 4. Triển khai thử theo từng bước

### 4.1. Đưa một instance vào canary

Bắt đầu với một instance hoặc một nhóm người dùng nhỏ. Tỷ lệ 1%, 5%, 10% hay 25% chỉ là ví dụ; chọn tỷ lệ dựa trên tổng lưu lượng, số instance, mức độ rủi ro và khả năng quan sát.

Với reverse proxy hỗ trợ upstream theo nhóm, có thể định nghĩa nhóm stable và canary riêng rồi điều chỉnh trọng số. Cấu hình cụ thể phụ thuộc Nginx, Apache HTTP Server, ingress controller hoặc load balancer đang sử dụng. Không chỉnh trực tiếp cấu hình production nếu chưa kiểm tra cú pháp và chuẩn bị cách khôi phục cấu hình trước đó.

Mỗi lần tăng tỷ lệ cần có một khoảng quan sát. Khoảng này phải đủ để có số lượng request đại diện, bao gồm các luồng quan trọng và các tác vụ định kỳ có liên quan. Với hệ thống ít lưu lượng, cần dùng synthetic test hoặc kiểm tra thủ công có kiểm soát để bổ sung dữ liệu.

### 4.2. Chạy smoke test và kiểm thử nghiệp vụ

Sau khi instance mới đã sẵn sàng, kiểm tra nhanh các đường đi quan trọng:

~~~bash
curl -fsS https://canary.example.internal/health/ready
curl -fsS https://canary.example.internal/api/version
~~~

Đây là endpoint minh họa; cần thay bằng địa chỉ thực tế của môi trường. Không coi một HTTP 200 từ trang mặc định Tomcat là bằng chứng ứng dụng đã hoạt động đúng.

Smoke test nên kiểm tra:

- Endpoint health và endpoint trả về build/version.
- Đăng nhập, xác thực và phân quyền.
- Một luồng đọc và một luồng ghi dữ liệu phù hợp với môi trường thử nghiệm.
- Upload/download nếu ứng dụng có hỗ trợ.
- Session, cookie, redirect và timeout.
- Kết nối JDBC/JNDI và dịch vụ ngoài.
- Tác vụ nền, scheduler hoặc message consumer nếu chúng được khởi chạy cùng ứng dụng.
- TLS, header, compression và reverse proxy nếu thuộc phạm vi thay đổi.

Với thao tác ghi dữ liệu, dùng tài khoản và dữ liệu kiểm thử có thể dọn dẹp. Tránh chạy smoke test tạo giao dịch thật, gửi email hoặc kích hoạt tác vụ không thể thu hồi nếu chưa có cơ chế kiểm soát.

### 4.3. Tăng lưu lượng theo các cổng quyết định

Một rollout có thể chia thành các giai đoạn minh họa:

| Giai đoạn | Tỷ lệ lưu lượng canary | Điều kiện chuyển bước |
|---|---:|---|
| Khởi động | 0% | Instance mới khởi động, readiness và smoke test đạt |
| Canary nhỏ | 1–5% | Không có lỗi nghiêm trọng; metrics trong ngưỡng đã định |
| Mở rộng lần 1 | 10–25% | Đủ mẫu request, p95/p99 và error rate không xấu đi đáng kể |
| Mở rộng lần 2 | 50% | JVM, Tomcat và dependency ổn định qua chu kỳ tải đại diện |
| Hoàn tất | 100% | Các cổng trước đạt; capacity, session và tác vụ nền đã được kiểm chứng |

Tỷ lệ trong bảng chỉ là ví dụ cho một hệ thống có thể chia lưu lượng. Không chuyển bước chỉ vì đã hết một khoảng thời gian cố định. Nếu chưa có đủ request hoặc chưa đi qua thời điểm có tải cao, hãy giữ nguyên tỷ lệ và tiếp tục quan sát.

Khi tăng tỷ lệ, kiểm tra capacity của nhóm stable còn lại. Nếu nhóm cũ bị rút quá nhiều instance, nó có thể quá tải và tạo ra một sự cố thứ cấp dù nhóm mới hoạt động tốt.

## 5. Quan sát trong và sau triển khai

### 5.1. So sánh canary với stable

Quan sát canary và stable trong cùng một khoảng thời gian, cùng điều kiện tải và cùng loại request. Một dashboard chỉ hiển thị tổng hợp toàn cụm có thể che khuất lỗi chỉ xảy ra trên phiên bản mới.

Nên gắn các nhãn như `service`, `environment`, `version`, `instance`, `route` và `deployment_id` vào metrics, log hoặc trace. Không đưa dữ liệu nhạy cảm của người dùng vào nhãn có cardinality cao.

Các chỉ số quan trọng:

| Tín hiệu | Cách diễn giải |
|---|---|
| Tỷ lệ HTTP 5xx | Tăng đột ngột ở canary có thể chỉ ra lỗi ứng dụng, cấu hình hoặc dependency |
| Timeout và connection error | Có thể do connector, pool, TLS, DNS, database hoặc dịch vụ ngoài |
| p95/p99 latency | Phát hiện request chậm dù thời gian trung bình còn thấp |
| Request throughput | Giảm bất thường có thể là request bị từ chối, định tuyến sai hoặc thread pool cạn |
| CPU và RSS | So sánh trên cùng tải; tăng mạnh có thể phản ánh xử lý tốn CPU hoặc native memory |
| Heap sau GC và GC pause | Phát hiện allocation tăng, live set tăng hoặc pause kéo dài |
| Thread bận và queue | Cho thấy áp lực xử lý, nghẽn connector hoặc dependency |
| Database pool | Kiểm tra active, idle, pending, timeout và thời gian lấy connection |
| Session và xác thực | Phát hiện mất session, đăng nhập lặp lại hoặc lỗi tương thích cookie |

Độ trễ trung bình có thể che khuất một nhóm request rất chậm. Ưu tiên p95/p99, phân tích theo endpoint và kiểm tra phân bố request giữa các nhóm.

### 5.2. Dùng JMX và GC log của Tomcat

JMX có thể cung cấp số thread, request count, processing time và session thông qua các MBean của Tomcat. Ví dụ, `ThreadPool` và `GlobalRequestProcessor` giúp theo dõi connector; MBean `Manager` giúp quan sát session theo context. Tên MBean cụ thể phụ thuộc connector, host, context và phiên bản.

GC log giúp so sánh tần suất thu gom, pause và lượng heap còn sống giữa hai phiên bản. Nếu canary dùng JDK hoặc GC collector khác, hãy lưu ý cách đặt tên vùng nhớ và định dạng log có thể khác. So sánh xu hướng và tác động đến request thay vì chỉ so sánh tên cột.

Không bật thêm các công cụ profiling nặng trên tất cả instance cùng lúc nếu chưa đánh giá overhead. JFR, heap dump và class histogram hữu ích khi cần điều tra sâu, nhưng nên thực hiện có mục tiêu, giới hạn thời gian và dung lượng lưu trữ.

### 5.3. Theo dõi log và trace

Log cần cho biết request nào thất bại, tại instance và phiên bản nào, với correlation ID hoặc trace ID để nối các sự kiện giữa proxy, Tomcat và dịch vụ phụ thuộc. Kiểm tra:

- Lỗi khởi tạo ứng dụng và lỗi deploy.
- Exception tăng đột biến, đặc biệt lỗi class loading, `NoClassDefFoundError`, `NoSuchMethodError`, `LinkageError` và lỗi cấu hình.
- Lỗi kết nối database, timeout, TLS handshake và DNS.
- Cảnh báo thread còn sống, JDBC driver chưa deregister hoặc resource chưa đóng khi undeploy.
- Log GC, lỗi cấp phát bộ nhớ, lỗi tạo thread và lỗi ghi log.
- Request bị từ chối, lỗi session, redirect loop và lỗi xác thực.

Giữ đồng bộ thời gian giữa các máy để đối chiếu log. Đảm bảo log canary được phân biệt với stable và không bị ghi đè khi instance restart. Tránh chỉ dựa vào một thông báo `Server startup in ... ms`; ứng dụng vẫn có thể lỗi ở bước xử lý nghiệp vụ sau khi Tomcat khởi động.

### 5.4. Quan sát các tác động xuất hiện muộn

Một số lỗi chỉ xuất hiện sau nhiều phút hoặc giờ:

- Memory leak làm heap sau GC tăng dần.
- Thread hoặc connection bị rò rỉ khiến pool cạn sau một thời gian.
- Session hết hạn hoặc không tương thích sau khi người dùng hoạt động lâu.
- Scheduler chạy theo chu kỳ, batch job hoặc tác vụ định kỳ bắt đầu.
- Cache lạnh làm latency và database load tăng sau khi chuyển traffic.
- Tải cao theo giờ làm CPU, GC hoặc queue vượt ngưỡng.
- Log tăng nhanh hoặc disk đầy do cấu hình mới.

Vì vậy, thời gian quan sát phải bao phủ những chu kỳ nghiệp vụ có liên quan. Nếu không thể chờ hết chu kỳ trước khi phát hành rộng, cần đánh giá rõ phần rủi ro còn lại và có biện pháp giới hạn rollout.

## 6. Xác định điều kiện tiếp tục, tạm dừng và rollback

Trước khi triển khai, viết rõ các tiêu chí go/no-go. Mỗi tiêu chí nên có nguồn đo, khoảng thời gian đánh giá, ngưỡng và người quyết định.

Ví dụ minh họa:

| Tín hiệu | Tiếp tục | Tạm dừng rollout | Rollback hoặc cô lập canary |
|---|---|---|---|
| HTTP 5xx | Tương đương baseline | Tăng nhẹ, cần phân tích | Vượt ngưỡng đã thống nhất hoặc lỗi nghiêm trọng |
| p95/p99 | Trong mục tiêu SLO | Có xu hướng xấu đi | Vượt SLO liên tục trong cửa sổ đánh giá |
| CPU/RSS | Ổn định theo tải | Tăng nhanh chưa rõ nguyên nhân | Chạm giới hạn tài nguyên hoặc gây ảnh hưởng node |
| GC | Pause và live set ổn định | GC tăng bất thường | Pause gây gián đoạn hoặc live set tăng không kiểm soát |
| Dependency | Pool và timeout bình thường | Pending hoặc latency tăng | Pool cạn, timeout hàng loạt hoặc dữ liệu lỗi |
| Nghiệp vụ | Smoke test và luồng chính đạt | Một luồng phụ có lỗi | Sai dữ liệu, lỗi xác thực nghiêm trọng hoặc mất chức năng chính |

Không áp dụng các con số trong ví dụ như ngưỡng mặc định. Đặt ngưỡng cụ thể theo SLO, baseline và mức độ rủi ro của dịch vụ. Một lỗi bảo mật, mất dữ liệu hoặc sai giao dịch có thể là điều kiện rollback ngay cả khi tỷ lệ lỗi tổng thể còn thấp.

Khi có tín hiệu bất thường:

1. Ngừng tăng tỷ lệ canary.
2. Xác định lỗi có chỉ nằm ở canary hay ảnh hưởng cả stable.
3. Bảo vệ hệ thống bằng cách giảm hoặc ngắt traffic canary nếu cần.
4. Thu thập log, metrics và trace trong khi bằng chứng còn tồn tại.
5. Quyết định sửa tại chỗ hoặc rollback theo runbook đã thống nhất.

Không tiếp tục rollout chỉ vì một vài request thử nghiệm thành công nếu metrics tổng thể đang xấu đi.

## 7. Chuẩn bị và thực hiện rollback

### 7.1. Xác định phạm vi rollback

Rollback có thể liên quan đến nhiều lớp khác nhau:

- **Ứng dụng:** quay lại WAR hoặc image phiên bản trước.
- **Tomcat:** chuyển về bộ binary Tomcat trước đó.
- **JDK:** chuyển về runtime đã kiểm chứng trước đó nếu thay đổi JDK là nguyên nhân.
- **Cấu hình:** khôi phục `server.xml`, context, resource, biến môi trường và tham số JVM.
- **Traffic:** đưa lưu lượng về nhóm stable hoặc tắt định tuyến đến canary.
- **Database:** xử lý migration tương thích theo kế hoạch dữ liệu riêng.

Không phải lúc nào cũng cần rollback mọi lớp. Nếu lỗi chỉ nằm ở WAR, việc thay JDK hoặc Tomcat có thể tạo thêm rủi ro. Cần dùng bằng chứng để xác định phạm vi, nhưng khi có lỗi nghiêm trọng thì ưu tiên cô lập phiên bản lỗi để bảo vệ dịch vụ.

### 7.2. Quy trình rollback canary hoặc blue-green

Với mô hình có hai nhóm instance, quy trình thường là:

1. Ngừng cấp thêm lưu lượng cho nhóm mới.
2. Chuyển traffic về nhóm ổn định bằng cấu hình load balancer đã chuẩn bị.
3. Xác minh health check và luồng nghiệp vụ trên nhóm cũ.
4. Theo dõi error rate, latency và dependency sau khi chuyển tuyến.
5. Drain các request đang chạy trên nhóm mới; không cắt kết nối đột ngột nếu có thể tránh.
6. Cô lập nhóm mới để điều tra, lưu log và artifact cần thiết.
7. Ghi nhận phiên bản, thời điểm, lý do và người quyết định rollback.

Nếu nhóm cũ đã bị dừng, khởi động lại bằng artifact, JDK và cấu hình đã lưu. Xác minh readiness trước khi đưa lại vào load balancer.

### 7.3. Quy trình rollback khi chỉ có một Tomcat instance

Nếu không có nhóm dự phòng, cần có bản phát hành cũ và cấu hình cũ ở vị trí riêng. Một mô hình thư mục ví dụ:

~~~text
/opt/tomcat/
  releases/
    tomcat-10.1.x/
    tomcat-10.1.y/
  app-releases/
    app-2.3.5.war
    app-2.4.0.war
  config/
    release-2026-10/
    release-2026-11/
~~~

Có thể quản lý `CATALINA_HOME` hoặc đường dẫn artifact qua cấu hình triển khai có phiên bản. Trước khi thay đổi symlink hoặc file cấu hình, cần xác nhận tiến trình Tomcat đang dùng đường dẫn nào và cách service manager nạp biến môi trường.

Một quy trình thủ công có kiểm soát:

1. Đưa instance khỏi load balancer hoặc bật maintenance mode.
2. Chờ request đang xử lý kết thúc trong thời gian drain đã đặt.
3. Dừng Tomcat bằng service manager hoặc script shutdown chuẩn.
4. Khôi phục WAR, binary, cấu hình và tham số JVM đã lưu.
5. Kiểm tra quyền file, owner, port, thư mục log, temp và work.
6. Khởi động Tomcat, chờ ứng dụng sẵn sàng và chạy smoke test.
7. Đưa instance trở lại phục vụ và quan sát metrics.

Không thay WAR đang được Tomcat sử dụng hoặc ghi đè thư mục cài đặt trong khi tiến trình vẫn chạy nếu quy trình triển khai chưa bảo đảm tính nhất quán. Với hệ thống yêu cầu availability cao, nên xây dựng thêm instance dự phòng hoặc blue-green thay vì phụ thuộc vào một lần restart duy nhất.

## 8. Database migration và dữ liệu trong quá trình rollback

Rollback ứng dụng dễ hơn rollback dữ liệu. Một phiên bản mới có thể thêm cột, đổi kiểu dữ liệu, đổi constraint hoặc ghi dữ liệu theo định dạng mà phiên bản cũ không hiểu. Nếu đã có ghi dữ liệu bằng định dạng mới, chỉ khôi phục WAR cũ có thể khiến ứng dụng lỗi hoặc đọc sai dữ liệu.

Ưu tiên chiến lược **expand-and-contract**:

1. **Expand:** thêm schema mới theo cách tương thích với phiên bản cũ; thường là thêm cột nullable, bảng hoặc index mà chưa xóa cấu trúc cũ.
2. **Deploy tương thích:** phát hành ứng dụng có thể đọc/ghi theo cách tương thích trong giai đoạn chuyển đổi.
3. **Migrate dữ liệu:** chuyển dữ liệu theo batch có thể theo dõi, có thể chạy lại an toàn và có checkpoint.
4. **Verify:** kiểm tra số lượng, tính toàn vẹn và kết quả nghiệp vụ.
5. **Contract:** chỉ xóa cột, bảng hoặc logic cũ sau khi không còn phiên bản cũ nào cần chúng và đã qua thời gian ổn định.

Nếu phiên bản mới ghi một định dạng dữ liệu mà phiên bản cũ không hiểu, cần có phương án tương thích hoặc khôi phục dữ liệu riêng. Không tự động chạy down migration khi rollback ứng dụng. Thao tác xóa dữ liệu hoặc đảo schema có thể làm mất dữ liệu đã phát sinh sau khi deploy.

Trước khi phát hành, ghi rõ:

- Migration nào đã chạy và thứ tự chạy.
- Migration có thể chạy lại an toàn hay không.
- Phiên bản ứng dụng nào tương thích với schema sau migration.
- Cách xử lý dữ liệu mới được ghi trong thời gian canary.
- Khi nào cần restore backup và thời gian dữ liệu có thể bị ảnh hưởng.
- Ai có quyền quyết định thao tác dữ liệu không thể đảo ngược.

## 9. Session, background job và trạng thái phân tán

Triển khai song song hai phiên bản tạo ra yêu cầu tương thích ở cấp trạng thái:

- **HTTP session:** hai phiên bản cần hiểu cùng cấu trúc session nếu người dùng có thể chuyển nhóm. Nếu không, dùng sticky session hoặc tách cohort; kiểm thử cookie, serialization và session expiration.
- **Cache:** thay đổi cấu trúc key hoặc value cần tương thích trong giai đoạn chạy song song. Có thể dùng version prefix và kế hoạch xóa cache có kiểm soát.
- **Message queue:** consumer cũ và mới có thể cùng đọc message. Schema message cần tương thích, consumer cần xử lý idempotent và tránh xử lý trùng.
- **Scheduled job:** nếu cả hai nhóm cùng khởi chạy scheduler, một tác vụ có thể chạy hai lần. Dùng leader election, distributed lock hoặc chỉ bật scheduler ở nhóm được chỉ định.
- **File và object storage:** tránh để hai phiên bản ghi đè cùng một file tạm hoặc dùng chung thư mục local.
- **JNDI và connection pool:** xác nhận mỗi instance có resource riêng, giới hạn tổng connection và không làm database quá tải khi chạy song song.

Một lần canary thành công với request đọc chưa chứng minh các tác vụ nền an toàn. Hãy kiểm tra cả consumer, batch, scheduler và luồng ghi dữ liệu.

## 10. Ví dụ runbook: nâng cấp Tomcat và phát hành WAR

Giả sử cụm hiện tại chạy Tomcat phiên bản A và ứng dụng `app-2.3.5`. Kế hoạch đưa Tomcat phiên bản B và `app-2.4.0` vào nhóm canary.

**Trước triển khai**

- Lưu checksum của WAR, bộ cài Tomcat, JDK và cấu hình.
- Kiểm tra migration guide, Java compatibility và thư viện ứng dụng.
- Xác nhận schema database tương thích với cả hai phiên bản.
- Chuẩn bị nhóm canary riêng với port và `CATALINA_BASE` riêng.
- Thu baseline về latency, lỗi, CPU, RSS, heap, GC, thread và connection pool.
- Viết ngưỡng go/no-go, người ra quyết định và các bước rollback.

**Triển khai thử**

- Cài Tomcat B và JDK mục tiêu vào thư mục release riêng.
- Rà soát `server.xml`, context, JNDI resource, TLS và JVM options.
- Deploy WAR `app-2.4.0` vào canary.
- Khởi động, kiểm tra log, readiness, health và smoke test.
- Định tuyến một tỷ lệ nhỏ lưu lượng hoặc một cohort người dùng thử sang canary.
- Theo dõi canary và stable song song; giữ nguyên tỷ lệ nếu chưa đủ dữ liệu.

**Mở rộng hoặc dừng**

- Chỉ tăng tỷ lệ sau khi các cổng kiểm tra đạt.
- Nếu latency, lỗi, GC hoặc dependency vượt ngưỡng, dừng rollout và cô lập canary.
- Nếu có lỗi dữ liệu hoặc lỗi bảo mật nghiêm trọng, kích hoạt quy trình rollback đã định.
- Khi đạt 100%, tiếp tục theo dõi các chu kỳ nghiệp vụ và giữ nhóm cũ hoặc artifact cũ trong thời gian rollback đã thống nhất.

**Sau triển khai**

- Xác nhận toàn bộ instance đang chạy đúng phiên bản.
- Kiểm tra không có instance cũ còn nhận traffic ngoài kế hoạch.
- Kiểm tra session, scheduler, consumer và connection pool.
- Lưu metrics trước/sau, log lỗi, quyết định rollout và mọi sai lệch so với runbook.
- Chỉ dọn artifact cũ, nhóm blue hoặc cấu hình rollback sau khi hết thời gian giữ lại đã phê duyệt.

## 11. Checklist trước, trong và sau triển khai

### Trước triển khai

- [ ] Đã xác định phạm vi thay đổi và phiên bản đích.
- [ ] Đã kiểm tra tương thích JDK, Tomcat, Servlet/Jakarta API và thư viện.
- [ ] Artifact và cấu hình có phiên bản, checksum và bản lưu khôi phục.
- [ ] Baseline và SLO đã được ghi nhận.
- [ ] Database migration tương thích với phiên bản cũ và mới.
- [ ] Session, cache, queue, scheduler và tài nguyên local đã có phương án.
- [ ] Health check, smoke test, metrics, log và trace sẵn sàng.
- [ ] Điều kiện tiếp tục, tạm dừng và rollback đã được thống nhất.
- [ ] Runbook rollback đã được kiểm tra và người phụ trách đã được xác định.

### Trong triển khai

- [ ] Canary chỉ nhận đúng tỷ lệ hoặc cohort đã định.
- [ ] Instance mới qua readiness và smoke test.
- [ ] Metrics canary được tách khỏi stable.
- [ ] Theo dõi p95/p99, error rate, throughput và dependency.
- [ ] Theo dõi CPU, RSS, heap sau GC, GC pause, thread và connection pool.
- [ ] Không tăng tỷ lệ khi chưa đủ dữ liệu hoặc còn tín hiệu bất thường.
- [ ] Nhóm stable còn đủ capacity để phục vụ nếu phải rollback.

### Sau triển khai

- [ ] Tất cả instance đã chạy đúng artifact và cấu hình.
- [ ] Không có lỗi mới trong các luồng nghiệp vụ chính.
- [ ] Session, tác vụ nền, consumer và scheduler hoạt động đúng.
- [ ] Metrics ổn định qua chu kỳ tải đại diện.
- [ ] Log và dấu vết phát hành được lưu lại.
- [ ] Artifact và cấu hình cũ còn sẵn sàng trong thời gian rollback.
- [ ] Chỉ dọn tài nguyên cũ sau khi xác nhận hết nhu cầu quay lui.

Triển khai thử chỉ có giá trị khi kết quả quan sát dẫn đến một quyết định rõ ràng: tiếp tục, giữ nguyên tỷ lệ để điều tra hoặc quay lui. Với Tomcat, quyết định đó phải dựa trên trạng thái ứng dụng, JVM, connector, session, dependency và dữ liệu. Chuẩn bị sẵn artifact, cấu hình, luồng traffic và tính tương thích dữ liệu giúp đội vận hành khôi phục có kiểm soát khi phiên bản mới không đáp ứng yêu cầu production.

