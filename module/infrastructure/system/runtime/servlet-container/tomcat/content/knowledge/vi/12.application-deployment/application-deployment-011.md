# Chuyển lưu lượng, kiểm tra sức khỏe và quay lui

Triển khai ứng dụng Tomcat không kết thúc khi WAR đã được copy và Context chuyển sang trạng thái chạy. Một bản phát hành chỉ an toàn khi hệ thống đưa instance mới vào phục vụ theo từng bước, xác nhận ứng dụng sẵn sàng, quan sát lưu lượng thật và có thể chuyển traffic trở lại phiên bản ổn định nếu xuất hiện lỗi.

Ba hoạt động cần phối hợp là:

- **Health check:** xác định instance đã khởi động và có đủ điều kiện nhận request hay chưa.
- **Traffic shifting và draining:** điều khiển load balancer đưa request mới đến instance phù hợp, đồng thời cho request đang chạy có thời gian hoàn tất.
- **Rollback:** khôi phục artifact, cấu hình hoặc tuyến traffic trước đó khi bản phát hành không đạt tiêu chí vận hành.

Tomcat cung cấp Servlet container, Connector, Context lifecycle, JMX và access log. Readiness endpoint, chiến lược chuyển traffic và quyết định rollback thường thuộc thiết kế ứng dụng cùng nền tảng triển khai hoặc load balancer. Cần phối hợp các lớp này thay vì coi việc Tomcat báo `RUNNING` là bằng chứng duy nhất rằng phiên bản mới đã sẵn sàng cho người dùng.

## 1. Mô hình triển khai có kiểm soát

Trong một hệ thống có nhiều Tomcat instance, load balancer hoặc reverse proxy phân phối request đến các backend. Mỗi backend có thể đang ở một trong các trạng thái vận hành:

| Trạng thái | Ý nghĩa | Nhận request mới? |
|---|---|---|
| Starting | JVM/Tomcat đang khởi động, deploy ứng dụng hoặc warm-up | Không |
| Not ready | Tiến trình chạy nhưng chưa đáp ứng điều kiện phục vụ | Không |
| Ready | Health check đạt và backend đã được đưa vào pool | Có |
| Draining | Đã ngừng nhận request mới, đang chờ request/connection cũ kết thúc | Không nhận traffic mới theo chính sách LB |
| Failed | Health check hoặc tiêu chí vận hành không đạt | Không |
| Stopped | Instance đã dừng | Không |

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> NotReady: JVM/Tomcat started
    NotReady --> Ready: startup + readiness checks pass
    Ready --> Draining: deploy / maintenance
    Draining --> Stopped: active work drained
    Ready --> Failed: health or release gate fails
    Failed --> Draining: remove from pool
    Failed --> NotReady: repair and restart
    Stopped --> Starting: deploy new version
```

Luồng triển khai nên giữ một tập backend đang phục vụ trong khi instance mới được chuẩn bị. Khi instance mới đạt readiness, mới đưa nó vào pool. Khi thay instance cũ, hãy chuyển nó sang draining trước khi dừng JVM hoặc thay WAR.

## 2. Health check: startup, readiness và liveness

Health check trả lời những câu hỏi khác nhau. Dùng một endpoint duy nhất cho mọi mục đích dễ dẫn đến restart không cần thiết hoặc gửi traffic vào ứng dụng chưa sẵn sàng.

| Loại kiểm tra | Câu hỏi | Hành động khi thất bại |
|---|---|---|
| Startup | Ứng dụng đã hoàn tất khởi tạo và warm-up chưa? | Chưa đưa vào phục vụ; tiếp tục chờ trong giới hạn startup timeout |
| Readiness | Instance có thể nhận request nghiệp vụ ngay lúc này không? | Loại instance khỏi pool; thử lại sau |
| Liveness | Tiến trình có còn hoạt động và có khả năng tự phục hồi không? | Nền tảng có thể restart tiến trình nếu thất bại liên tục |

Tomcat không tự cung cấp đầy đủ semantics startup/readiness/liveness của Kubernetes hoặc load balancer. Thông thường ứng dụng triển khai endpoint health riêng, còn orchestrator hoặc LB gọi endpoint đó theo chu kỳ.

### 2.1. Startup check

Startup check hữu ích khi Tomcat cần thời gian deploy WAR, chạy migration tương thích, nạp cache, khởi tạo metadata hoặc warm-up class/JIT. Trong giai đoạn này, process có thể đã tồn tại và port đã listen nhưng ứng dụng chưa thể phục vụ request đúng cách.

Startup check nên:

- Chỉ thành công sau khi Context đã khởi tạo xong và các bước bắt buộc hoàn tất.
- Có giới hạn thời gian đủ rộng cho cold start thực tế.
- Phân biệt lỗi khởi động không thể phục hồi với công việc warm-up đang tiến triển.
- Không trả thông tin cấu hình, stack trace hoặc secret ra bên ngoài.

### 2.2. Readiness check

Readiness quyết định backend có được nhận request mới hay không. Endpoint readiness có thể kiểm tra:

- Ứng dụng đã hoàn tất bootstrap và không trong quá trình shutdown/deploy.
- Các cấu hình bắt buộc đã được nạp và hợp lệ.
- Connection pool hoặc client quan trọng đã được khởi tạo.
- Dependency thiết yếu đang đáp ứng trong timeout ngắn, nếu nghiệp vụ thực sự không thể chạy khi dependency đó lỗi.
- Instance chưa vượt ngưỡng quá tải hoặc chưa được đánh dấu draining.

Readiness không nên thực hiện truy vấn nặng hoặc gọi chuỗi dài các dependency ở mỗi lần probe. Dùng timeout ngắn, cache kết quả kiểm tra phù hợp và giới hạn tần suất. Nếu database tạm thời lỗi, có thể đưa backend khỏi pool để bảo vệ request; tuy nhiên, cần cân nhắc tác động nếu mọi replica cùng fail readiness do một dependency dùng chung.

Ví dụ Servlet endpoint tối giản:

```java
@WebServlet("/health/ready")
public class ReadinessServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        boolean ready = ApplicationState.isReady()
                && !ApplicationState.isDraining();

        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");

        if (ready) {
            response.setStatus(HttpServletResponse.SC_OK);
            response.getWriter().println("ready");
        } else {
            response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            response.getWriter().println("not ready");
        }
    }
}
```

`ApplicationState` là thành phần trạng thái do ứng dụng quản lý; ví dụ này không phải API có sẵn của Tomcat. Trong thực tế, cần bảo đảm trạng thái được cập nhật theo lifecycle listener và readiness gate, đồng thời không cho client bên ngoài đọc chi tiết nội bộ.

### 2.3. Liveness check

Liveness xác định tiến trình có còn hoạt động hay bị kẹt đến mức cần restart. Nó nên kiểm tra tín hiệu cục bộ, nhẹ và đáng tin cậy, ví dụ endpoint còn trả lời, event loop/worker nội bộ còn tiến triển hoặc trạng thái shutdown bất thường.

Không nên để liveness phụ thuộc trực tiếp vào mọi database, message broker hoặc API ngoài. Nếu database dùng chung bị gián đoạn, tất cả Tomcat có thể đồng loạt fail liveness và restart liên tục, làm sự cố nặng hơn. Dependency health thường phù hợp hơn với readiness hoặc alerting; liveness chỉ nên fail khi bản thân process không thể tiếp tục hoạt động.

### 2.4. Phân tách endpoint và quyền truy cập

Có thể dùng các đường dẫn `/health/startup`, `/health/ready` và `/health/live`, hoặc một endpoint có tham số/representation riêng tùy nền tảng. Không expose chi tiết nhạy cảm như JDBC URL, hostname nội bộ, tên schema, exception, token hoặc biến môi trường. Health endpoint nên chỉ trả status và mã lỗi ngắn; chi tiết chẩn đoán thuộc log và hệ thống monitoring có kiểm soát quyền.

Nếu endpoint chỉ được dùng nội bộ, giới hạn truy cập bằng network policy, listener nội bộ hoặc cơ chế xác thực phù hợp. Đừng để một endpoint readiness công khai trở thành kênh dò trạng thái hạ tầng.

## 3. Từ trạng thái Tomcat đến readiness của ứng dụng

Tomcat có thể khởi động Connector và deploy Context nhưng ứng dụng vẫn chưa sẵn sàng. Ví dụ:

- `ServletContextListener.contextInitialized()` còn đang nạp cấu hình.
- Background warm-up chưa hoàn tất.
- DataSource đã được khai báo nhưng kết nối database chưa thành công.
- Cache bắt buộc chưa có dữ liệu.
- Consumer hoặc scheduler chưa vào trạng thái hợp lệ.
- Ứng dụng đang chạy migration hoặc kiểm tra tương thích schema.

Ứng dụng nên quản lý một readiness state rõ ràng. Một cách triển khai phổ biến là:

1. Mặc định `ready=false` khi Context bắt đầu khởi tạo.
2. Khởi tạo các thành phần bắt buộc và xác nhận dependency trong timeout giới hạn.
3. Chạy warm-up hoặc kiểm tra nghiệp vụ tối thiểu.
4. Chỉ đặt `ready=true` khi mọi điều kiện phục vụ đã đạt.
5. Khi nhận tín hiệu shutdown/deploy, đặt `draining=true` và `ready=false` trước khi giải phóng tài nguyên.

Không giữ request thread trong health endpoint để chờ bootstrap. Nếu khởi tạo thất bại, log nguyên nhân ở phía server và giữ readiness false; tùy mức độ, để container báo lỗi deployment hoặc để orchestrator thay instance.

## 4. Load balancer và chuyển lưu lượng

Load balancer quản lý backend pool. Một backend chỉ nên được thêm vào pool sau khi startup và readiness check đạt. Khi backend lỗi hoặc cần deploy, LB phải ngừng gửi request mới đến backend đó.

Các khả năng thường cần có:

- Active health check gọi readiness endpoint theo chu kỳ.
- Passive health check dựa trên lỗi kết nối, timeout hoặc tỷ lệ response lỗi.
- Backend enable/disable hoặc weight để điều khiển traffic.
- Connection draining để request/connection đang hoạt động có thời gian hoàn tất.
- Timeout và retry được cấu hình phù hợp với tính chất request.
- Theo dõi backend nào đã nhận request, response code và latency.

Không phải mọi load balancer đều có cùng cách định nghĩa drain. Có sản phẩm ngừng tạo connection mới nhưng vẫn cho connection cũ gửi request mới; sản phẩm khác có thể đóng connection idle hoặc gửi tín hiệu đóng. Hãy kiểm tra chính sách của LB đang dùng, đặc biệt với HTTP/2 và WebSocket.

### 4.1. Trình tự đưa instance mới vào pool

1. Khởi động Tomcat instance mới với artifact và cấu hình đã được kiểm tra.
2. Chờ startup check đạt.
3. Gọi readiness endpoint từ góc nhìn mà LB sẽ sử dụng; xác nhận network, TLS và path hoạt động.
4. Chạy smoke test nội bộ trên instance mới.
5. Đưa instance vào pool với weight nhỏ hoặc trạng thái enabled.
6. Quan sát error rate, latency, log, JVM và dependency.
7. Tăng traffic theo từng bước khi release gate vẫn đạt.

### 4.2. Trình tự drain instance cũ

1. Đặt instance thành not-ready hoặc disable backend để LB ngừng phân phối request mới.
2. Xác nhận LB đã cập nhật trạng thái và không còn route traffic mới đến instance.
3. Chờ active request, async request và connection cần giữ hoàn tất trong drain window.
4. Theo dõi WebSocket, SSE, long polling và session affinity; chúng có thể sống lâu hơn request thông thường.
5. Khi còn ít hoặc không còn công việc, dừng Context/Tomcat theo quy trình của nền tảng.
6. Xác nhận process đã dừng, port được giải phóng và instance không còn trong pool.

Draining không tự động di chuyển request đang chạy sang node khác. Nếu force stop khi request còn hoạt động, client có thể nhận lỗi hoặc retry. Với request có side effect, retry có thể gây thực hiện lặp; cần idempotency key hoặc cơ chế chống xử lý trùng ở tầng nghiệp vụ.

## 5. Các chiến lược chuyển traffic

### 5.1. Rolling deployment

Rolling deployment thay từng instance hoặc từng nhóm nhỏ trong khi phần còn lại tiếp tục phục vụ.

```mermaid
flowchart TD
    A[Pool: A1 A2 A3 đang phục vụ v1] --> B[Drain A1]
    B --> C[Deploy v2 và kiểm tra A1]
    C --> D[Add A1 vào pool]
    D --> E[Drain A2]
    E --> F[Deploy v2 và kiểm tra A2]
    F --> G[Add A2 vào pool]
    G --> H[Drain và cập nhật A3]
    H --> I[Pool: A1 A2 A3 phục vụ v2]
```

Ưu điểm là không cần nhân đôi toàn bộ hạ tầng và có thể giữ phần lớn capacity trong suốt quá trình. Rủi ro chính là hai phiên bản cùng chạy trong một khoảng thời gian. API, session format, message format và database schema phải tương thích ngược trong giai đoạn mixed-version.

Không cập nhật đồng thời tất cả instance nếu cần duy trì khả năng phục vụ. Chọn batch size dựa trên capacity còn lại và giới hạn disruption chấp nhận được.

### 5.2. Blue-green deployment

Blue-green dùng hai nhóm backend độc lập:

- **Blue:** phiên bản hiện tại đang nhận traffic.
- **Green:** phiên bản mới được triển khai và kiểm tra ở trạng thái chưa nhận traffic công khai.

Khi Green đạt readiness và smoke test, chuyển LB từ Blue sang Green. Nếu phát hiện lỗi, chuyển traffic trở lại Blue trong khi Blue còn nguyên trạng và tương thích với dữ liệu hiện tại.

```mermaid
flowchart LR
    U[Users] --> LB[Load balancer]
    LB -->|Trước chuyển đổi| B[Blue pool - v1]
    LB -.->|Green đã sẵn sàng| G[Green pool - v2]
    G --> DB[(Database dùng chung, schema tương thích)]
    B --> DB
```

Blue-green cần capacity cho hai nhóm trong giai đoạn chuyển đổi. Nếu cả hai phiên bản cùng ghi database, schema và transaction phải tương thích. Session trong bộ nhớ cục bộ, upload đang xử lý và WebSocket không tự chuyển từ Blue sang Green; cần thiết kế shared session store, replication, sticky routing hoặc chấp nhận kết thúc kết nối theo kế hoạch.

### 5.3. Canary deployment

Canary đưa phiên bản mới đến một tỷ lệ nhỏ traffic hoặc một nhóm người dùng trước khi mở rộng. Ví dụ bắt đầu với 1–5% traffic, sau đó tăng theo các mốc đã định trước nếu metric đạt yêu cầu.

Canary cần:

- Khả năng định tuyến theo weight, header, cookie hoặc cohort.
- So sánh metric của canary với baseline cùng thời điểm.
- Tách metric theo version/backend để không che lỗi trong số liệu tổng.
- Điều kiện dừng và rollback được xác định trước.
- Kiểm tra tính tương thích dữ liệu khi hai phiên bản chạy đồng thời.

Canary không có ý nghĩa nếu traffic được chia nhưng không thể xác định request nào đã vào version mới. Hãy gắn version/build ID vào metric, log hoặc response header nội bộ không nhạy cảm.

### 5.4. Chọn chiến lược

| Chiến lược | Phù hợp khi | Điểm cần chú ý |
|---|---|---|
| Rolling | Có nhiều replica và capacity đủ để thay từng nhóm | Mixed-version, session và schema tương thích |
| Blue-green | Có thể duy trì hai pool song song và cần chuyển đổi nhanh | Chi phí hạ tầng, dữ liệu dùng chung, session và rollback schema |
| Canary | Muốn kiểm chứng trên một phần traffic thật | Phân tuyến chính xác, metric theo version và tiêu chí dừng |

Các chiến lược có thể kết hợp. Ví dụ triển khai rolling trong nhóm canary nhỏ, rồi mở rộng rolling sau khi xác nhận.

## 6. Session, keep-alive và kết nối dài khi drain

Một Tomcat instance có thể giữ trạng thái không thể di chuyển tự động:

- HTTP session lưu trong memory cục bộ.
- WebSocket session và state của client.
- SSE hoặc long-poll response đang mở.
- Request async đang chờ callback hoặc dependency.
- TCP keep-alive connection được proxy tái sử dụng.

### 6.1. HTTP session

Nếu dùng sticky session, LB cố gắng gửi request tiếp theo của một session đến cùng backend. Khi backend bị drain, cần xác định LB có tiếp tục route session cũ đến node đang drain hay chuyển sang node khác. Nếu session chỉ nằm trong memory của node cũ, chuyển traffic có thể làm người dùng mất session hoặc phải đăng nhập lại.

Các lựa chọn gồm:

- Session replication/cluster theo cấu hình Tomcat và yêu cầu ứng dụng.
- Shared session store bên ngoài như database hoặc cache.
- Sticky session với drain window đủ dài để session cũ kết thúc hoặc hết hạn.
- Chấp nhận session reset có kiểm soát nếu nghiệp vụ cho phép.

Không giả định session replication tự bật chỉ vì dùng nhiều Tomcat. Cần kiểm tra cấu hình Cluster/Manager, serialization, network và khả năng tương thích session object giữa các phiên bản.

### 6.2. WebSocket, SSE và long polling

WebSocket giữ connection sau HTTP Upgrade; SSE và long polling có thể giữ response mở lâu. LB có thể ngừng cấp kết nối mới nhưng các kết nối cũ vẫn tồn tại. Hãy đặt drain window, chính sách reconnect và thông điệp đóng kết nối rõ ràng. Client nên reconnect với backoff và jitter để tránh tạo burst sau khi deploy.

Nếu không thể chờ các kết nối dài hoàn tất, cần chấp nhận đóng có kiểm soát và bảo đảm client có thể khôi phục state hoặc tiếp tục từ cursor/offset phù hợp.

### 6.3. HTTP keep-alive và HTTP/2

Một backend connection keep-alive có thể được proxy tái sử dụng cho nhiều request. Với HTTP/2, một TCP connection có thể mang nhiều stream. Vì vậy, disable backend trong LB chưa chắc đồng nghĩa mọi request trên connection cũ dừng ngay. Hãy kiểm tra cách LB xử lý connection reuse, GOAWAY (nếu hỗ trợ HTTP/2), idle timeout và stream đang hoạt động.

## 7. Smoke test sau khi deploy

Smoke test xác nhận các đường đi quan trọng hoạt động trên đúng phiên bản vừa triển khai. Nó nên ngắn, có tính xác định và không gây side effect không thể đảo ngược.

Một bộ smoke test thường gồm:

1. Health endpoint trả trạng thái đúng.
2. Trang hoặc API quan trọng trả status và response schema mong đợi.
3. Đăng nhập hoặc xác thực service account hoạt động.
4. Truy vấn database chỉ đọc thành công.
5. Tích hợp quan trọng như cache, message broker hoặc HTTP dependency đáp ứng.
6. Tạo một giao dịch thử an toàn trong sandbox/test tenant nếu cần kiểm tra write path.
7. Kiểm tra version/build ID để xác nhận request thực sự đến artifact mới.

Ví dụ gọi health và endpoint nghiệp vụ bằng `curl`:

```bash
curl --fail --silent --show-error \
  https://orders.example.com/health/ready

curl --fail --silent --show-error \
  -H 'Accept: application/json' \
  https://orders.example.com/api/version
```

Lệnh trên kiểm tra endpoint qua hostname công khai; nếu cần xác nhận một node cụ thể trước khi đưa vào pool, hãy dùng hostname/route nội bộ hoặc cơ chế test backend được nền tảng hỗ trợ. Không bypass TLS verification trong smoke test production.

Smoke test không thay thế integration test, load test hoặc kiểm tra dữ liệu. Nó chỉ là gate nhanh sau khi instance khởi động và trước khi mở rộng traffic.

## 8. Quan sát sau khi chuyển traffic

Trong giai đoạn canary hoặc sau khi đưa instance vào pool, theo dõi tối thiểu:

| Nhóm | Metric/log cần theo dõi | Dấu hiệu cần chú ý |
|---|---|---|
| Traffic | Request rate theo version/backend, tỷ lệ traffic thực tế | Traffic không vào node mới hoặc lệch weight |
| HTTP | 4xx/5xx, timeout, reset, retry | 5xx/timeout tăng so với baseline |
| Latency | p50, p95, p99 theo route | Tail latency tăng dù average ổn định |
| Tomcat | Context state, busy threads, connection count, request processing time | Thread pool bão hòa, Connector cạn slot |
| JVM | CPU, heap, GC pause, allocation, thread count | GC kéo dài, heap tăng liên tục, thread tăng bất thường |
| Dependency | DB pool wait, query latency, HTTP client errors, broker lag | Dependency chậm hoặc pool cạn |
| Application | Exception, business failure, queue depth, async timeout | Lỗi nghiệp vụ dù health endpoint vẫn xanh |
| Deployment | Restart count, startup duration, deploy log | Context deploy lỗi hoặc restart lặp lại |

Tomcat JMX và access log cung cấp một phần thông tin; application metrics và tracing bổ sung các chỉ số nghiệp vụ. Hãy gắn build/version ID vào log và metric để so sánh canary với phiên bản ổn định.

Định nghĩa trước cửa sổ quan sát và ngưỡng chấp nhận. Ví dụ, có thể yêu cầu error rate không vượt baseline quá một ngưỡng nhỏ, p95 không tăng quá mức cho phép, không xuất hiện lỗi nghiệp vụ nghiêm trọng và dependency pool còn capacity. Giá trị cụ thể phải dựa trên SLO, lưu lượng và baseline của hệ thống.

## 9. Tiêu chí dừng rollout và rollback

Không đợi đến khi toàn bộ người dùng bị ảnh hưởng mới quyết định rollback. Xác định release gate trước khi triển khai:

- Readiness không đạt trong thời gian startup cho phép.
- Tỷ lệ 5xx, timeout hoặc connection reset vượt ngưỡng trong cửa sổ quan sát.
- p95/p99 tăng đáng kể và kéo dài.
- Lỗi nghiệp vụ như đơn hàng không tạo được, thanh toán sai hoặc dữ liệu mất tính nhất quán.
- Database pool, thread pool, heap hoặc GC vượt ngưỡng an toàn.
- Canary có lỗi cao hơn rõ rệt so với nhóm baseline.
- Có dấu hiệu rò rỉ bảo mật hoặc migration dữ liệu sai.

Khi gate thất bại:

1. Dừng tăng traffic hoặc dừng batch rollout tiếp theo.
2. Đưa instance/version lỗi ra khỏi pool.
3. Xác định phạm vi: chỉ node mới, toàn bộ version mới hay dependency dùng chung.
4. Chuyển traffic về version ổn định nếu version đó vẫn tương thích dữ liệu hiện tại.
5. Xác nhận readiness và smoke test trên version ổn định.
6. Theo dõi error rate/latency cho đến khi trở về baseline.
7. Giữ log, metric, artifact, config và deployment ID để điều tra nguyên nhân.

Rollback traffic thường nhanh hơn rollback dữ liệu. Không được giả định chuyển LB về bản cũ sẽ phục hồi schema database đã bị thay đổi phá vỡ tương thích.

## 10. Rollback artifact, cấu hình và database

### 10.1. Artifact bất biến

Giữ lại artifact đã phát hành trước đó cùng checksum, build ID và dependency manifest. Không rebuild từ nhánh source hiện tại rồi gọi đó là rollback; artifact cũ đã được xác minh giúp khôi phục đúng binary đã chạy ổn định.

Ví dụ cấu trúc lưu trữ:

```text
releases/
├── orders-2026.11.20.war
├── orders-2026.11.27.war
└── checksums.sha256
```

Giữ một bản ghi cho mỗi release gồm:

- Artifact version và SHA-256.
- Cấu hình theo môi trường hoặc version của config bundle.
- Thời điểm deploy, người/phê duyệt và deployment ID.
- Database migration đã áp dụng.
- Feature flag và thay đổi routing liên quan.

### 10.2. Cấu hình có version

Artifact có thể rollback nhưng cấu hình mới vẫn làm bản cũ lỗi. Lưu cấu hình như một artifact có version, review diff và liên kết cấu hình với release. Khi rollback, khôi phục đồng bộ cặp artifact/config đã biết hoạt động.

Không lưu secret trực tiếp trong Git hoặc log. Khi khôi phục config, tham chiếu secret version phù hợp và kiểm tra quyền truy cập. Nếu secret đã bị xoay vòng, bản cũ có thể không còn hợp lệ; cần phối hợp rollback với chính sách credential.

### 10.3. Database migration tương thích ngược

Database thường là phần khó rollback nhất vì dữ liệu có thể đã được ghi bởi phiên bản mới. Dùng chiến lược **expand-and-contract**:

1. Expand: thêm cột/bảng/index mới theo cách phiên bản cũ vẫn chạy được.
2. Deploy code mới có thể đọc/ghi tương thích với schema cũ và mới trong giai đoạn chuyển tiếp.
3. Migrate/backfill dữ liệu theo batch có kiểm soát.
4. Chuyển toàn bộ traffic sang code mới và xác nhận dữ liệu.
5. Chỉ contract: xóa cột cũ hoặc constraint cũ trong release sau, khi không còn code cũ cần chúng.

Không chạy migration phá hủy trước khi biết rollback code có còn tương thích hay không. Nếu migration không thể đảo ngược, chuẩn bị backup/restore, replay hoặc forward-fix plan; khôi phục database có thể gây mất các giao dịch đã ghi sau thời điểm backup.

### 10.4. Session và message compatibility

Hai phiên bản cùng chạy có thể đọc session hoặc message được tạo bởi phiên bản kia. Giữ schema serialization và message contract tương thích trong cửa sổ rollout/rollback. Tránh đổi tên class session, xóa field hoặc đổi format message theo cách bản cũ không đọc được.

Với message broker, kiểm soát consumer version, retry và dead-letter queue. Khi rollback consumer, xác nhận message đã xử lý dở không bị mất hoặc xử lý lặp.

## 11. Ví dụ quy trình blue-green trên Tomcat

Giả sử có hai pool Tomcat độc lập:

```text
Blue pool (v1):  tomcat-blue-1, tomcat-blue-2
Green pool (v2): tomcat-green-1, tomcat-green-2
Public route:    orders.example.com -> load balancer
```

Quy trình:

1. Xác nhận Blue đang healthy và lưu artifact/config version hiện tại.
2. Deploy WAR v2 lên Green với `CATALINA_BASE` và cấu hình riêng.
3. Chờ Context deploy thành công, startup check và readiness check đạt.
4. Chạy smoke test trực tiếp trên Green, gồm health, version endpoint và đường đi database cần thiết.
5. Chuyển một phần nhỏ traffic sang Green hoặc dùng route nội bộ để kiểm chứng.
6. So sánh error rate, latency, business metrics và dependency metrics giữa Green và Blue.
7. Nếu đạt gate, chuyển phần traffic còn lại sang Green.
8. Đặt Blue ở trạng thái draining, chờ request và connection dài hoàn tất.
9. Giữ Blue trong thời gian rollback đã định trước; sau đó mới dừng hoặc giải phóng tài nguyên.

Nếu Green lỗi ở bước 5–7, disable Green trong LB và chuyển traffic về Blue. Nếu Green đã ghi dữ liệu theo schema mới, xác nhận Blue đọc được dữ liệu đó trước khi chuyển traffic. Không dừng Blue trước khi hoàn tất cửa sổ quan sát và rollback.

## 12. Ví dụ rolling deployment

Với ba Tomcat node A, B và C:

| Bước | Node A | Node B | Node C | Traffic |
|---|---|---|---|---|
| Ban đầu | v1 Ready | v1 Ready | v1 Ready | A/B/C |
| 1 | Draining | v1 Ready | v1 Ready | B/C |
| 2 | Deploy v2, Not ready | v1 Ready | v1 Ready | B/C |
| 3 | v2 Ready | v1 Ready | v1 Ready | A/B/C (có thể canary A) |
| 4 | v2 Ready | Draining | v1 Ready | A/C |
| 5 | v2 Ready | Deploy v2, Not ready | v1 Ready | A/C |
| 6 | v2 Ready | v2 Ready | v1 Ready | A/B/C |
| 7 | v2 Ready | v2 Ready | Draining rồi v2 | A/B rồi A/B/C |

Ở mỗi bước, chỉ chuyển sang node kế tiếp khi node vừa deploy đã đạt readiness, smoke test và release gate. Nếu A v2 lỗi, dừng rollout, loại A khỏi pool và đưa A về artifact/config v1 tương thích; giữ B/C tiếp tục phục vụ.

## 13. Tự động hóa health check và release gate

Một pipeline triển khai có thể chia thành các stage:

```mermaid
flowchart TD
    A[Build và lưu artifact bất biến] --> B[Deploy lên node/pool mới]
    B --> C[Chờ startup check]
    C --> D{Startup pass?}
    D -->|No| X[Stop rollout và điều tra]
    D -->|Yes| E[Readiness check]
    E --> F{Ready?}
    F -->|No| X
    F -->|Yes| G[Smoke test]
    G --> H{Smoke test pass?}
    H -->|No| X
    H -->|Yes| I[Canary / shift một phần traffic]
    I --> J[Quan sát error, latency và business metrics]
    J --> K{Release gate pass?}
    K -->|No| R[Remove new backend và rollback traffic]
    K -->|Yes| L[Shift phần traffic còn lại]
    L --> M[Drain version cũ]
    M --> N[Hoàn tất rollout]
```

Pipeline nên dừng tự động khi startup/readiness/smoke test thất bại. Trong giai đoạn canary, có thể yêu cầu một cửa sổ quan sát tối thiểu và số lượng request đủ lớn trước khi tăng weight. Tránh quyết định dựa trên vài request đầu tiên hoặc thời gian quan sát quá ngắn.

## 14. Các lỗi triển khai thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tomcat chạy nhưng LB không đưa node vào pool | Readiness endpoint sai path, status không phải 2xx hoặc network policy chặn probe | Gọi endpoint từ đúng network của LB; kiểm tra access log và probe config |
| Node được đưa vào pool quá sớm | Chỉ kiểm tra TCP port hoặc process, chưa chờ ứng dụng warm-up | Dùng startup/readiness gate gắn với trạng thái ứng dụng |
| Tất cả node đồng loạt bị đánh dấu unhealthy | Readiness phụ thuộc một database/shared service đang lỗi | Phân biệt readiness và liveness; xem dependency dùng chung và failure policy |
| Request lỗi khi deploy | Dừng Tomcat trước khi LB drain hoàn tất | Disable backend trước, chờ active request và kết nối dài |
| Người dùng mất session sau chuyển node | Session chỉ lưu trong memory cục bộ hoặc sticky routing thay đổi | Thiết kế session replication/shared store hoặc drain theo session |
| WebSocket bị ngắt trong rollout | LB/Tomcat đóng connection dài | Thiết kế reconnect/backoff, drain window và khôi phục state |
| Canary có vẻ tốt nhưng production lỗi sau full rollout | Traffic nhỏ chưa đủ đại diện hoặc metric bị gộp | Tăng dần traffic, phân tích theo route/cohort/version và theo dõi business metric |
| Rollback code nhưng lỗi database vẫn còn | Migration phá vỡ tương thích ngược | Expand-and-contract, forward-fix hoặc restore theo kế hoạch dữ liệu |
| Node mới có 5xx nhưng health endpoint vẫn xanh | Health check chỉ xác nhận process, không kiểm tra chức năng nghiệp vụ thiết yếu | Thêm smoke test và application metrics; giữ liveness nhẹ |
| Traffic không về node cũ sau rollback | Connection pool, DNS/cache hoặc routing state chưa cập nhật | Kiểm tra LB config, backend connection reuse và traffic theo node |

## 15. Checklist trước, trong và sau phát hành

### Trước phát hành

- [ ] Artifact và config có version, checksum và bản ổn định trước đó.
- [ ] Database migration tương thích với cả version hiện tại và version mới trong cửa sổ rollout.
- [ ] Startup, readiness và liveness có mục đích riêng.
- [ ] Health endpoint không lộ secret hoặc chi tiết nội bộ.
- [ ] Smoke test và release gate đã được định nghĩa.
- [ ] LB hỗ trợ disable/weight/drain phù hợp với HTTP/2, WebSocket và session.
- [ ] Có đủ capacity khi một hoặc nhiều node đang drain.

### Trong phát hành

- [ ] Chỉ đưa node mới vào pool sau readiness và smoke test.
- [ ] Chuyển traffic theo từng batch hoặc weight đã định.
- [ ] Theo dõi metric theo build/version và từng backend.
- [ ] Dừng rollout khi gate thất bại.
- [ ] Drain node cũ trước khi dừng Tomcat hoặc thay WAR.
- [ ] Theo dõi request async, session, WebSocket và kết nối dài.

### Sau phát hành

- [ ] Error rate, latency và business metrics ổn định trong cửa sổ quan sát.
- [ ] Không còn request hoặc connection cần giữ trên node đã drain.
- [ ] Artifact/config trước đó vẫn sẵn sàng cho rollback theo thời hạn quy định.
- [ ] Migration dữ liệu và feature flag ở trạng thái đã ghi nhận.
- [ ] Deployment record có version, thời điểm, kết quả và người thực hiện.
- [ ] Có post-deployment review nếu release gate từng cảnh báo hoặc rollback.

## Kết luận

Triển khai Tomcat an toàn cần phối hợp health check, load balancer và quy trình rollback. Startup xác nhận ứng dụng đã khởi tạo, readiness quyết định instance có nhận traffic hay không, còn liveness giúp phát hiện process không thể tiếp tục hoạt động. Khi chuyển traffic, hãy đưa node mới vào pool sau smoke test, drain node cũ trước khi dừng và theo dõi metric theo version. Rollback phải xem xét đồng thời artifact, cấu hình, session, message và database schema; chuyển traffic về code cũ chỉ an toàn khi dữ liệu vẫn tương thích. Những bước này giúp rolling, blue-green và canary deployment có thể kiểm soát, quan sát và khôi phục khi có sự cố.
