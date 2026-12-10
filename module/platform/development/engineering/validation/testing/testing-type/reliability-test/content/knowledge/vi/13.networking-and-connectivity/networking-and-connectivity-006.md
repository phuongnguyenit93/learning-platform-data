# Connection pool giữ kết nối đã hỏng

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao connection pool có thể tiếp tục cấp một kết nối đã bị database, proxy hoặc mạng đóng.
- Phân biệt kết nối idle, kết nối stale, kết nối half-open và lỗi phát sinh trong lúc đang sử dụng.
- Chọn cơ chế kiểm tra kết nối, keepalive, idle timeout và maximum lifetime phù hợp với vòng đời của hạ tầng.
- Thiết kế thử nghiệm fault injection để xác minh pool loại bỏ kết nối hỏng và tạo kết nối mới có kiểm soát.
- Đo pool wait, active/idle connection, validation failure, timeout và lỗi database để nhận biết suy giảm.
- Xử lý an toàn các giao dịch có kết quả chưa xác định sau khi kết nối bị đứt.

## 1. Connection pool và vấn đề kết nối stale

Connection pool là thành phần quản lý một tập kết nối đã mở tới database hoặc dịch vụ phụ thuộc. Thay vì tạo và đóng kết nối cho mỗi request, ứng dụng mượn một kết nối từ pool, sử dụng rồi trả lại để request khác dùng. Cách này giảm chi phí handshake, xác thực và khởi tạo session.

Pool thường duy trì các kết nối ở nhiều trạng thái:

- **Active / borrowed:** đang được ứng dụng mượn và sử dụng.
- **Idle / available:** đang nằm trong pool, chưa được request sử dụng.
- **Creating:** pool đang mở kết nối mới.
- **Validating:** pool hoặc driver đang kiểm tra kết nối trước/sau khi sử dụng.
- **Evicted / closed:** kết nối bị loại khỏi pool và đóng.

Một kết nối có thể đang được pool đánh dấu `idle` nhưng phía bên kia đã đóng nó. Ví dụ, database restart, load balancer hết thời gian giữ kết nối, firewall loại bỏ trạng thái NAT hoặc proxy đóng session không hoạt động. Nếu pool không phát hiện thay đổi đó, lần mượn tiếp theo có thể nhận một kết nối đã hỏng. Đây thường được gọi là stale connection.

Lỗi này nguy hiểm vì nó có thể chỉ xuất hiện sau một khoảng idle, sau một lần failover hoặc ở một số node mạng nhất định. Ứng dụng có thể chạy tốt ngay sau khi khởi động, nhưng bắt đầu timeout hoặc nhận lỗi kết nối khi tái sử dụng các socket cũ.

Connection pool không thể đảm bảo một kết nối sẽ còn sống trong suốt thời gian sử dụng. Mạng luôn có thể thay đổi ngay sau khi validation hoàn tất. Mục tiêu thiết kế là phát hiện và loại bỏ kết nối đã biết là hỏng, giới hạn thời gian chờ, phục hồi pool và xử lý an toàn các request chịu ảnh hưởng.

## 2. Vì sao kết nối đã hỏng vẫn còn trong pool

### 2.1 Database hoặc proxy đóng kết nối khi pool không biết

Khi database restart hoặc failover, server có thể đóng toàn bộ session cũ. Pool ở phía ứng dụng vẫn còn các object connection tương ứng và chỉ biết chúng đã hỏng khi lần đọc/ghi kế tiếp thất bại hoặc khi validation chạy.

Proxy, firewall, NAT gateway và load balancer cũng có thể đặt idle timeout. Nếu một kết nối không có traffic trong thời gian dài hơn giới hạn đó, thiết bị trung gian có thể xóa trạng thái hoặc đóng socket. Pool vẫn có thể giữ object connection ở trạng thái available.

### 2.2 Kết nối half-open hoặc network blackhole

Không phải sự cố mạng nào cũng gửi tín hiệu đóng kết nối rõ ràng. Khi một đường mạng bị blackhole, một đầu có thể vẫn nghĩ socket đang mở trong khi packet không đến được đầu kia. Ứng dụng chỉ phát hiện vấn đề sau khi gửi dữ liệu và chờ quá timeout.

TCP keepalive có thể giúp phát hiện một số kết nối peer không còn phản hồi, nhưng hiệu quả phụ thuộc cấu hình kernel, thiết bị mạng và thời gian probe. TCP keepalive cũng không chứng minh database session còn hợp lệ ở tầng ứng dụng. Một connection có thể còn TCP nhưng transaction, session hoặc quyền truy cập đã hết hiệu lực.

### 2.3 Connection bị hỏng trong lúc đang được mượn

Validation trước khi mượn không loại bỏ được mọi lỗi. Kết nối có thể hợp lệ khi pool kiểm tra, nhưng database restart ngay sau đó hoặc mạng bị ngắt trước khi câu lệnh được gửi. Vì vậy, ứng dụng vẫn phải xử lý exception trong lúc sử dụng và trả kết nối lỗi về pool để pool loại bỏ.

### 2.4 Tuổi kết nối vượt giới hạn của hạ tầng

Một số hệ thống giới hạn tuổi tối đa của session hoặc thời gian idle. Nếu pool giữ kết nối lâu hơn các giới hạn đó, xác suất nhận stale connection tăng. Ví dụ, proxy đóng kết nối idle sau 10 phút nhưng pool chỉ kiểm tra khi mượn và không có keepalive, kết nối có thể đã bị đóng trước lần sử dụng kế tiếp.

Không nên suy ra một giá trị timeout chung. Cần biết timeout thực tế của database, proxy, firewall, NAT, load balancer và driver; sau đó cấu hình vòng đời connection phù hợp với giới hạn ngắn nhất có liên quan.

## 3. Các cơ chế phát hiện và phòng ngừa

### 3.1 Validation khi mượn kết nối

Pool có thể kiểm tra connection trước khi cấp cho request. Tùy driver và pool, việc kiểm tra có thể dùng API kiểm tra tính hợp lệ của JDBC, một validation query hoặc cơ chế tương đương.

Ví dụ khái niệm:

```java
try (Connection connection = dataSource.getConnection()) {
    if (!connection.isValid(validationTimeoutSeconds)) {
        throw new SQLException("Connection validation failed");
    }

    // Thực hiện thao tác nghiệp vụ theo transaction boundary.
}
```

Đây là ví dụ minh họa. Nhiều pool đã tự validation theo cấu hình; không nên thêm một query kiểm tra vào mọi request nếu pool và driver đã cung cấp cơ chế phù hợp. Một validation query có thể tạo thêm round trip và tải lên database.

Validation khi mượn giúp loại bỏ một số kết nối stale trước khi cấp cho ứng dụng, nhưng vẫn có khoảng đua giữa thời điểm kiểm tra và thời điểm sử dụng. Hãy giữ timeout cho câu lệnh thực tế và xử lý lỗi trong lúc sử dụng.

### 3.2 Validation kết nối idle

Pool có thể kiểm tra định kỳ các connection đang idle. Nếu kiểm tra thất bại, connection bị loại bỏ thay vì chờ request tiếp theo nhận nó.

Ưu điểm là lỗi có thể được phát hiện trước khi người dùng cần connection. Chi phí là các validation probe tạo thêm traffic và có thể làm tăng tải khi pool lớn. Cần cấu hình chu kỳ và số kết nối kiểm tra phù hợp với quy mô hệ thống.

### 3.3 Keepalive

Keepalive gửi hoạt động định kỳ trên một kết nối idle để tránh một số thiết bị mạng xem nó là không hoạt động. Với một số pool, keepalive chỉ áp dụng cho connection idle và không thay thế validation khi mượn.

Keepalive hữu ích khi idle timeout của hạ tầng ngắn hơn thời gian một kết nối có thể nằm yên trong pool. Tuy nhiên, cần phân biệt:

- TCP keepalive ở tầng hệ điều hành.
- Keepalive hoặc validation do connection pool quản lý.
- Heartbeat hoặc query ở tầng database/application.

Ba cơ chế này có mục tiêu và hành vi khác nhau. Một TCP probe thành công không đảm bảo transaction có thể tiếp tục; một query heartbeat thành công cũng không đảm bảo kết nối sẽ không bị ngắt ngay sau đó.

### 3.4 Idle timeout và maximum lifetime

`idleTimeout` giới hạn thời gian một connection không được sử dụng trước khi pool cân nhắc đóng nó. `maxLifetime` giới hạn tuổi tối đa của connection trong pool. Tên và ngữ nghĩa chính xác phụ thuộc thư viện.

Thông thường, maximum lifetime nên ngắn hơn giới hạn tuổi kết nối do database hoặc hạ tầng áp đặt, có một khoảng đệm hợp lý. Điều này cho phép pool chủ động thay connection trước khi thiết bị khác đóng nó. Nếu tất cả connection hết hạn cùng lúc, pool có thể tạo một đợt kết nối mới; một số pool phân tán thời điểm retire để tránh connection churn đồng loạt.

Idle timeout không thay thế maximum lifetime. Một connection được sử dụng liên tục có thể không bao giờ idle đủ lâu để bị idle timeout loại bỏ, nhưng vẫn vượt tuổi tối đa mà proxy hoặc database cho phép.

### 3.5 Timeout và giới hạn pool

Các timeout nên được phân biệt:

| Timeout | Ý nghĩa | Điều cần tránh |
| --- | --- | --- |
| Connection acquisition timeout | Thời gian tối đa chờ mượn được connection từ pool. | Request chờ vô hạn khi pool cạn. |
| Validation timeout | Thời gian tối đa dành cho thao tác kiểm tra connection. | Probe treo và chiếm connection hoặc worker quá lâu. |
| Socket/read timeout | Thời gian tối đa chờ phản hồi từ peer trong một thao tác mạng. | Thread giữ mãi khi peer không phản hồi. |
| Query/statement timeout | Giới hạn thời gian thực thi câu lệnh theo driver/database. | Một query bị kẹt chiếm connection và transaction. |
| Transaction timeout | Giới hạn thời gian của toàn bộ transaction theo ứng dụng hoặc framework. | Transaction dài giữ lock và connection quá lâu. |

Pool quá nhỏ có thể tạo hàng đợi chờ connection; pool quá lớn có thể làm database cạn session hoặc tăng contention. Tăng `maximumPoolSize` không phải cách sửa stale connection. Cần chọn giới hạn theo capacity database, concurrency thực tế và thời gian giữ connection.

## 4. Cấu hình vòng đời connection theo hạ tầng

Trước khi cấu hình pool, lập danh sách giới hạn có liên quan:

- Idle timeout của firewall, NAT, proxy hoặc load balancer.
- Session timeout và giới hạn tuổi connection của database.
- Chính sách đóng kết nối khi database restart hoặc failover.
- Thời gian DNS cache và cách client phát hiện địa chỉ database mới.
- Keepalive interval và timeout của hệ điều hành.
- Timeout của driver, validation và query.

Một cấu hình nguyên tắc có thể biểu diễn như sau:

```yaml
connection_pool:
  max_size: "bounded-by-database-capacity"
  acquisition_timeout: "finite"
  validation_timeout: "short-and-bounded"
  validate_on_borrow: true
  validate_idle_connections: true
  idle_timeout: "compatible-with-network-idle-timeout"
  max_lifetime: "shorter-than-infrastructure-connection-limit"
  keepalive_interval: "shorter-than-relevant-idle-timeout"
```

Đây là mẫu mô tả, không phải file cấu hình có thể áp dụng nguyên trạng. Một số pool không hỗ trợ tất cả thuộc tính hoặc dùng tên khác. Chọn các cơ chế phù hợp với thư viện, driver và chính sách database đang dùng.

Với HikariCP, các thuộc tính thường gặp gồm `maximumPoolSize`, `connectionTimeout`, `validationTimeout`, `idleTimeout`, `maxLifetime` và `keepaliveTime`. Với driver JDBC4 tương thích, pool thường có thể dùng `Connection.isValid()`; chỉ cấu hình `connectionTestQuery` khi driver cần hoặc tài liệu pool yêu cầu. Đọc tài liệu phiên bản cụ thể trước khi đặt giá trị vì một số thuộc tính có ràng buộc tương quan.

Không đặt mọi timeout bằng nhau. Ví dụ, acquisition timeout cần phù hợp với ngân sách latency của request; socket/query timeout phải cho phép phát hiện peer không phản hồi; validation timeout cần đủ ngắn để không giữ request quá lâu; maximum lifetime phải tính đến giới hạn connection của hạ tầng.

## 5. Xử lý connection lỗi trong ứng dụng

### 5.1 Loại connection lỗi khỏi pool

Khi driver báo lỗi kết nối nghiêm trọng, connection cần được đánh dấu lỗi và đóng/evict thay vì trả lại trạng thái idle có thể tái sử dụng. Nhiều pool tự nhận diện một số SQLState hoặc exception class là lỗi fatal. Tuy nhiên, việc phân loại phụ thuộc driver, database và pool; cần kiểm tra cấu hình và log để biết lỗi nào được nhận diện.

Không nên bắt mọi exception rồi tiếp tục dùng cùng connection. Sau lỗi mạng, transaction có thể đã bị rollback, đã commit hoặc vẫn chưa rõ kết quả. Cần kết thúc transaction theo cách driver/framework hỗ trợ, loại bỏ connection nếu trạng thái không còn tin cậy và ghi lại mã tương quan để đối soát.

### 5.2 Retry có điều kiện

Retry chỉ an toàn khi biết thao tác có thể lặp lại mà không tạo tác dụng phụ trùng lặp. Một lỗi kết nối lúc đọc có thể dễ retry hơn một lỗi xảy ra trong lúc commit giao dịch thanh toán.

Ví dụ, client gửi lệnh tạo đơn, database xử lý commit thành công nhưng phản hồi bị mất. Ứng dụng nhận lỗi kết nối và không biết giao dịch đã commit hay chưa. Nếu gửi lại lệnh tạo đơn mà không có idempotency key hoặc cơ chế deduplication, có thể tạo đơn thứ hai.

Các nguyên tắc:

- Phân biệt lỗi trước khi gửi lệnh, lỗi trong lúc thực thi và lỗi khi nhận kết quả commit.
- Chỉ retry thao tác idempotent hoặc có khóa idempotency/deduplication phù hợp.
- Dùng số lần retry hữu hạn, backoff và jitter.
- Giữ tổng thời gian retry trong deadline của request.
- Không tạo một retry storm khi database đang failover hoặc pool đang tái tạo connection.
- Đối soát trạng thái giao dịch chưa xác định trước khi lặp lại thao tác có tác dụng phụ.

### 5.3 Phục hồi sau database failover

Sau failover, các connection đang tồn tại có thể trỏ tới primary cũ, endpoint không còn hợp lệ hoặc session đã bị đóng. Pool cần loại connection lỗi, tạo connection mới theo DNS/endpoint hiện tại và trở lại trạng thái phục vụ trong giới hạn đã định.

Hãy quan sát cả thời gian phục hồi lẫn tải tạo kết nối mới. Nếu tất cả instance cùng reconnect đồng thời, database mới có thể bị connection storm. Có thể cần backoff, jitter, giới hạn tốc độ tạo connection và readiness phù hợp.

## 6. Metric và log để phát hiện pool giữ kết nối hỏng

Để xác định pool có cấp connection stale hay không, cần xem nhiều tín hiệu cùng lúc.

| Tín hiệu | Dấu hiệu đáng chú ý | Ý nghĩa có thể có |
| --- | --- | --- |
| Active connections | Tăng cao và không giảm | Request giữ connection lâu, query treo hoặc connection leak. |
| Idle connections | Pool báo idle nhưng lần mượn kế tiếp thường lỗi | Connection stale do peer hoặc mạng đã đóng. |
| Pending borrowers / waiters | Tăng cùng acquisition timeout | Pool không cung cấp connection kịp thời; có thể do validation chậm hoặc connection lỗi bị tạo lại liên tục. |
| Connection creation rate | Tăng đột biến | Pool liên tục thay connection, có thể do database restart, max lifetime đồng loạt hoặc lỗi mạng. |
| Validation failures | Tăng sau thời gian idle hoặc sau failover | Pool phát hiện connection không còn hợp lệ. |
| Connection acquisition latency | p95/p99 tăng | Pool cạn, queue chờ hoặc tạo connection chậm. |
| SQLState / driver exception | Lỗi connection reset, communications link failure, socket timeout hoặc tương đương | Lỗi transport hoặc session; phân loại theo database/driver. |
| Database session count | Tăng bất thường hoặc chạm giới hạn | Pool sizing hoặc reconnect behavior có thể gây áp lực database. |

Nên gắn metric theo pool name, service instance và database endpoint. Nếu chỉ nhìn số liệu tổng hợp toàn cụm, một pool trên một node có thể liên tục cấp connection hỏng nhưng bị che bởi các instance khỏe.

Log nên có thời điểm, pool name, endpoint, loại lỗi, trạng thái connection nếu quan sát được, request/trace ID và thông tin retry. Tránh ghi thông tin xác thực hoặc nội dung dữ liệu nhạy cảm trong log chẩn đoán.

## 7. Thiết kế fault injection để kiểm tra stale connection

### 7.1 Kịch bản cần bao phủ

| Kịch bản | Tác động thử nghiệm | Hành vi mong đợi |
| --- | --- | --- |
| Đóng connection idle | Proxy hoặc database đóng connection sau khoảng idle đã định. | Pool validation phát hiện connection hỏng và loại bỏ trước khi cấp hoặc khi phát sinh lỗi đầu tiên. |
| Database restart | Restart database trong môi trường thử nghiệm. | Connection cũ bị loại; pool tạo lại connection mới có giới hạn và ứng dụng phục hồi. |
| Network blackhole | Chặn packet giữa ứng dụng và database trong một khoảng ngắn. | Socket/read timeout hữu hạn; request không treo vô hạn; connection lỗi không quay lại pool. |
| TCP reset | Reset kết nối đang idle hoặc đang sử dụng. | Driver báo lỗi; pool evict connection; thao tác được xử lý theo quy tắc retry an toàn. |
| Idle timeout của proxy | Để connection idle lâu hơn giới hạn của proxy. | Keepalive/validation/lifetime ngăn hoặc phát hiện connection stale. |
| Database failover | Chuyển primary hoặc endpoint theo cơ chế của môi trường test. | Pool không tiếp tục dùng session cũ; DNS/endpoint và reconnect được cập nhật. |
| Credential/session hết hạn | Làm session hoặc thông tin xác thực hết hạn theo kịch bản thử nghiệm. | Lỗi được phân loại rõ; connection mới chỉ tạo thành công khi credential hợp lệ. |

Chỉ áp dụng các kịch bản này trên môi trường và target đã được cho phép. Fault cần có thời lượng, cường độ, số mục tiêu, TTL và điều kiện dừng rõ ràng. Không thử nghiệm bằng cách ngắt kết nối database production ngoài quy trình đã phê duyệt.

### 7.2 Quy trình thử nghiệm

1. Ghi baseline pool metrics, database session count, request latency, error rate và queue depth.
2. Xác định số instance ứng dụng, pool name, endpoint database và selector của fault.
3. Tạo một nhóm connection idle có thể quan sát; ghi nhận tuổi và thời điểm connection được tạo nếu pool cung cấp.
4. Áp dụng fault có kiểm soát, ví dụ đóng connection idle hoặc làm gián đoạn network trong một cửa sổ ngắn.
5. Gửi request qua pool và ghi lại connection nào được cấp, validation có chạy không, lỗi được phát hiện ở đâu và connection có bị evict không.
6. Quan sát pool tạo connection mới, acquisition latency, pending borrowers và database session count.
7. Gỡ fault; xác nhận endpoint hoạt động, pool ổn định và không còn connection lỗi được tái sử dụng.
8. Đối soát transaction, dữ liệu ghi, request retry và bất biến nghiệp vụ.
9. Lặp lại với idle timeout, database restart hoặc failover nếu giả thuyết yêu cầu.

### 7.3 Tiêu chí pass/fail

**Pass** khi:

- Connection stale được phát hiện và loại bỏ theo cơ chế đã thiết kế.
- Request kết thúc trong timeout/deadline đã cam kết.
- Pool tạo lại connection trong giới hạn, không tạo connection storm.
- Pending borrowers và latency trở lại mức ổn định sau khi dependency phục hồi.
- Không mất hoặc nhân đôi giao dịch đã xác nhận; kết quả chưa xác định được đối soát.

**Fail** khi connection đã biết là hỏng vẫn được cấp lặp lại, request treo vượt timeout, pool không phục hồi, retry tạo tác dụng phụ trùng hoặc SLO/bất biến bị vi phạm.

**Inconclusive** khi không chứng minh được fault đã tác động, không xác định được connection nào được cấp hoặc thiếu metric/log để xác nhận hành vi pool.

## 8. Ví dụ: kết nối idle bị proxy đóng

Giả sử ứng dụng dùng pool JDBC kết nối tới database thông qua proxy. Proxy đóng connection sau một khoảng idle. Pool vẫn giữ object connection và lần mượn sau có thể nhận socket đã bị đóng.

Một phép thử trong staging có thể làm như sau:

```text
1. Khởi động ứng dụng và tạo một số connection tới database.
2. Đưa một số connection về trạng thái idle trong pool.
3. Để proxy đóng các connection idle theo timeout thử nghiệm.
4. Gửi request mới để pool cấp lại connection.
5. Ghi validation result, driver exception, pool eviction và connection creation.
6. Xác nhận request tiếp theo dùng connection mới và hoàn tất đúng.
```

Nếu pool validation khi mượn hoạt động, connection có thể bị loại trước khi cấp. Nếu validation không được bật hoặc driver không phát hiện được trạng thái, lỗi có thể chỉ xuất hiện ở câu lệnh đầu tiên. Trong trường hợp đó, pool phải nhận diện exception là lỗi kết nối và không trả connection về trạng thái idle.

Các bằng chứng nên lưu:

- Timestamp proxy đóng connection và log/event tương ứng.
- Connection age hoặc identifier nếu pool/driver cho phép quan sát.
- Validation failure, exception class/SQLState và thao tác evict.
- Số connection mới được tạo, pool active/idle/pending và acquisition latency.
- Kết quả request, transaction state và đối soát dữ liệu.

Không dùng một request thành công sau fault làm bằng chứng duy nhất. Cần xác nhận connection stale đã bị loại, request không bị xử lý hai lần và pool tiếp tục hoạt động ổn định qua nhiều lần mượn.

## 9. Những lỗi cấu hình và diễn giải thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ validation khi ứng dụng khởi động | Connection có thể stale sau nhiều giờ idle. | Kiểm tra khi mượn hoặc định kỳ theo nhu cầu và timeout hạ tầng. |
| Dùng TCP keepalive như bằng chứng duy nhất | Socket còn phản hồi nhưng database session có thể đã hết hiệu lực. | Kết hợp validation ở tầng driver/pool và xử lý lỗi khi sử dụng. |
| maxLifetime dài hơn giới hạn hạ tầng | Peer đóng connection trước khi pool chủ động retire. | Đặt tuổi tối đa ngắn hơn giới hạn thực tế với khoảng đệm. |
| Tất cả connection hết hạn cùng lúc | Pool tạo đợt connection mới, gây tải đột biến lên database. | Phân tán thời điểm retire nếu pool hỗ trợ và theo dõi connection creation rate. |
| Pool quá lớn để tránh chờ | Database có thể cạn session và contention tăng. | Tính pool size theo capacity và concurrency toàn hệ thống. |
| Retry mọi lỗi SQL | Có thể lặp lại transaction đã commit nhưng mất response. | Phân loại lỗi, dùng idempotency và đối soát kết quả chưa xác định. |
| Chỉ kiểm tra controller/pool health | Một pool có thể báo running trong khi connection được cấp liên tục lỗi. | Theo dõi request thực, validation, acquisition và database-side evidence. |

## 10. Checklist trước khi chấp nhận kết quả

- [ ] Đã xác định idle timeout, session lifetime và giới hạn kết nối của database/proxy/network.
- [ ] Đã phân biệt connection stale, half-open và lỗi phát sinh trong lúc sử dụng.
- [ ] Validation, keepalive, idle timeout và maximum lifetime được cấu hình theo đúng pool/driver.
- [ ] Acquisition, validation, socket, query và transaction timeout có giới hạn rõ ràng.
- [ ] Pool size phù hợp với capacity database và concurrency toàn hệ thống.
- [ ] Đã thử đóng connection idle, network interruption và database restart/failover trong môi trường phù hợp.
- [ ] Connection lỗi được evict và không được trả lại pool để tái sử dụng.
- [ ] Pool tạo connection mới có kiểm soát, không gây connection storm.
- [ ] Pending borrowers, acquisition latency, validation failures và database session được quan sát.
- [ ] Retry an toàn, giao dịch chưa rõ kết quả được đối soát và không có dữ liệu trùng/mất.
- [ ] SLI/SLO và thời gian phục hồi trở lại mục tiêu sau khi fault được gỡ.

## Kết luận

Connection pool có thể giữ một object connection sau khi database hoặc thiết bị mạng đã đóng socket, vì trạng thái phía client không tự cập nhật ngay khi peer gặp sự cố. Validation, keepalive, idle timeout và maximum lifetime giúp phát hiện hoặc chủ động thay connection stale; timeout hữu hạn và xử lý exception bảo vệ request khi lỗi vẫn xảy ra trong lúc sử dụng. Kiểm thử cần chứng minh connection hỏng được evict, pool tái tạo kết nối có kiểm soát, giao dịch được xử lý an toàn và hệ thống phục hồi theo SLI/SLO đã cam kết.
