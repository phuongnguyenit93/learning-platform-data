# Xử lý kết nối dài, cache và phiên người dùng khi chuyển môi trường

**Chương: Triển khai Blue-Green**

Bài học thuộc dịch vụ `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Blue-Green triển khai phiên bản mới trong một môi trường riêng, kiểm tra Green trước rồi chuyển điểm vào dịch vụ từ Blue sang Green. Cách làm này giúp cutover nhanh và giữ Blue làm đường quay lại, nhưng việc đổi route không tự di chuyển kết nối đang mở, phiên đăng nhập hoặc dữ liệu cache của người dùng.

Để chuyển môi trường an toàn, cần xử lý đồng thời bốn lớp trạng thái: **kết nối mạng đang tồn tại, phiên người dùng, cache và dữ liệu dùng chung**. Nếu chỉ đổi selector của Kubernetes Service hoặc đổi upstream của load balancer, request mới có thể đi đến Green trong khi kết nối cũ vẫn tiếp tục ở Blue. Người vận hành cần một kế hoạch drain kết nối, giữ session tương thích, chuẩn bị cache và xác minh khả năng rollback trước khi kết thúc cutover.

## 1. Cutover không đồng nghĩa di chuyển mọi trạng thái

Blue-Green thường có hai môi trường:

- **Blue:** phiên bản đang phục vụ người dùng.
- **Green:** phiên bản mới đã được triển khai, kiểm tra và chuẩn bị nhận traffic.

Một thao tác chuyển route có thể làm request mới đi đến Green. Tuy nhiên, nó không tự động chuyển một TCP connection, WebSocket, HTTP/2 stream, gRPC stream hoặc session đang nằm trong bộ nhớ của Blue sang Green.

Sơ đồ trạng thái ở thời điểm chuyển:

~~~mermaid
flowchart TD
    U["Người dùng và client"] --> R["Gateway / Load Balancer / Service"]
    R -->|Request mới sau cutover| G["Green"]
    R -->|Kết nối đã mở trước cutover| B["Blue"]
    G --> SG["Session store dùng chung"]
    B --> SG
    G --> CG["Cache Green hoặc cache dùng chung"]
    B --> CB["Cache Blue hoặc cache dùng chung"]
    G --> DB["Database và message broker"]
    B --> DB
~~~

Sau cutover có thể tồn tại đồng thời hai nhóm hoạt động:

1. Request mới được route đến Green.
2. Kết nối đã thiết lập từ trước vẫn đang xử lý tại Blue cho đến khi client đóng kết nối, proxy drain hoặc ứng dụng chủ động kết thúc.

Vì vậy, giữ Blue trong một khoảng drain là phần quan trọng của Blue-Green. Nếu xóa Blue ngay sau khi route đổi, các kết nối dài có thể bị reset, phiên người dùng mất trạng thái hoặc request đang xử lý bị gián đoạn.

## 2. Phân loại kết nối cần xử lý

Không phải mọi giao thức đều có hành vi giống nhau. Hãy xác định kiểu kết nối thực tế trước khi thiết kế thời gian drain.

| Kiểu kết nối | Hành vi khi chuyển route | Cách xử lý |
|---|---|---|
| HTTP request ngắn | Request mới đi theo route hiện tại; request đang xử lý có thể vẫn ở Blue | Chờ request hoàn tất, giới hạn thời gian xử lý và theo dõi request đang chạy |
| HTTP keep-alive | TCP connection có thể được tái sử dụng cho nhiều request đến cùng backend cũ | Ngừng nhận kết nối mới ở Blue, đặt giới hạn keep-alive và drain connection pool |
| HTTP/2 | Một TCP connection có thể mang nhiều stream đồng thời | Ngừng nhận stream mới, gửi tín hiệu graceful shutdown/GOAWAY phù hợp và chờ stream đang chạy |
| gRPC unary | Mỗi RPC có thể hoàn tất trên connection hiện có | Drain connection, cấu hình deadline và retry an toàn cho RPC có thể retry |
| gRPC streaming | Stream có thể tồn tại lâu và mang dữ liệu hai chiều | Báo client reconnect theo giao thức ứng dụng, hỗ trợ resume/cursor nếu cần |
| WebSocket | Connection tồn tại đến khi client hoặc server đóng | Gửi thông báo reconnect, đóng có kiểm soát, hỗ trợ khôi phục subscription hoặc vị trí đọc |
| TCP tùy chỉnh | Connection gắn với tiến trình xử lý ở backend | Xây dựng giao thức drain, checkpoint hoặc reconnect riêng |

### 2.1. HTTP keep-alive và request đang xử lý

Khi load balancer hoặc proxy đã mở kết nối đến Blue, thay đổi route thường chỉ tác động đến lựa chọn backend cho kết nối hoặc request mới theo cách cấu hình của proxy. Kết nối upstream đã được thiết lập có thể vẫn tiếp tục dùng Blue.

Để drain an toàn:

- Ngừng đưa kết nối mới đến Blue ở tầng load balancer, ingress hoặc gateway.
- Cho request đang xử lý đủ thời gian hoàn tất theo giới hạn đã định.
- Cấu hình keep-alive timeout phù hợp với thời gian drain.
- Theo dõi số kết nối đang mở và request in-flight.
- Chỉ giảm hoặc dừng Blue khi số kết nối còn lại đã về ngưỡng an toàn hoặc đã hết thời gian drain theo runbook.

Cần phân biệt kết nối client-to-proxy và proxy-to-backend. Một client có thể vẫn giữ TCP connection đến load balancer trong khi proxy tạo kết nối upstream mới đến Green. Ngược lại, proxy có thể giữ connection pool đến Blue sau khi route đã thay đổi nếu chưa được cấu hình drain.

### 2.2. HTTP/2 và gRPC

HTTP/2 multiplex nhiều stream trên một kết nối TCP. Việc ngừng tạo connection mới không đủ để kết thúc các stream đã mở. Khi proxy hoặc server hỗ trợ graceful shutdown, có thể gửi GOAWAY để báo peer ngừng mở stream mới trên connection đó và cho các stream hiện tại hoàn tất theo chính sách.

Với gRPC:

- Đặt deadline cho RPC để request không tồn tại vô hạn.
- Dùng graceful server shutdown và cơ chế client reconnect.
- Chỉ retry các RPC an toàn; thao tác ghi cần idempotency key hoặc cơ chế chống thực hiện lặp.
- Với streaming RPC, thiết kế checkpoint, cursor hoặc resume token nếu ứng dụng cần tiếp tục từ vị trí đã xử lý.
- Theo dõi active streams, reset, deadline exceeded và retry rate trong thời gian drain.

Không giả định rằng chuyển Service selector sẽ gửi GOAWAY hoặc di chuyển stream. Đây là trách nhiệm của server, proxy hoặc service mesh có hỗ trợ.

### 2.3. WebSocket và kết nối lâu dài

WebSocket có thể tồn tại hàng giờ. Nếu backend Blue bị dừng đột ngột, client thường nhận lỗi đóng kết nối và phải kết nối lại. Để trải nghiệm không bị mất trạng thái:

1. Gửi thông báo bảo trì hoặc sự kiện reconnect trước khi đóng connection nếu giao thức ứng dụng hỗ trợ.
2. Server ngừng nhận subscription hoặc thao tác mới cần xử lý tại Blue.
3. Gửi close frame với mã và lý do phù hợp.
4. Client reconnect đến endpoint chung, endpoint này hiện route đến Green.
5. Client gửi lại session token, subscription ID, cursor hoặc sequence number.
6. Green xác thực lại và tiếp tục từ trạng thái đã lưu bền vững.

Nếu subscription chỉ lưu trong memory của Blue, Green không thể tự khôi phục nó. Hãy lưu trạng thái subscription hoặc offset ở một kho dùng chung, hoặc chấp nhận client đăng ký lại.

## 3. Drain connection bằng readiness, preStop và termination grace

Kubernetes cung cấp các cơ chế hỗ trợ kết thúc Pod có kiểm soát, nhưng cần hiểu rõ vai trò từng phần:

- **Readiness false:** Pod không còn được xem là endpoint Ready của Service thông thường. Đây là tín hiệu ngừng gửi traffic mới qua Service sau khi thay đổi endpoint được lan truyền.
- **preStop hook:** Cho phép chạy bước chuẩn bị trước khi container nhận tín hiệu kết thúc. Có thể gọi endpoint drain nội bộ hoặc báo ứng dụng ngừng nhận công việc.
- **SIGTERM:** Kubernetes gửi tín hiệu kết thúc container sau khi preStop hook hoàn tất.
- **terminationGracePeriodSeconds:** Giới hạn thời gian cho toàn bộ quá trình kết thúc có kiểm soát trước khi container bị buộc dừng.

Ví dụ minh họa container hỗ trợ endpoint drain:

~~~yaml
spec:
  terminationGracePeriodSeconds: 90
  containers:
    - name: api
      image: registry.example.com/store-api:2.4.0
      ports:
        - name: http
          containerPort: 8080
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: http
      readinessProbe:
        httpGet:
          path: /readyz
          port: http
        periodSeconds: 5
        failureThreshold: 2
~~~

Endpoint `/internal/drain` là logic do ứng dụng cung cấp. Khi được gọi, ứng dụng nên:

- Chuyển trạng thái nội bộ sang draining.
- Từ chối hoặc không nhận request mới theo chính sách phù hợp.
- Trả readiness false.
- Đóng listener hoặc ngừng nhận stream mới nếu server hỗ trợ.
- Cho request đang xử lý hoàn tất trong giới hạn.
- Ghi log số connection và request còn lại.

**Lưu ý về thứ tự:** preStop chạy trước khi container nhận SIGTERM. Khi dùng preStop, hãy tính thời gian hook vào termination grace period. Việc cập nhật EndpointSlice và lan truyền thay đổi đến kube-proxy, ingress hoặc load balancer có độ trễ; không nên giả định tất cả điểm routing đã ngừng gửi traffic ngay tại thời điểm hook bắt đầu. Ứng dụng nên chịu được một khoảng request đến muộn trong lúc drain.

Với Blue-Green, tốt nhất là thực hiện drain Blue qua cơ chế routing và ứng dụng trong khi Blue vẫn còn chạy. Đừng dựa vào việc xóa Pod để buộc client tự kết nối lại.

## 4. Session người dùng: affinity không phải là lưu trữ session

Session có thể được lưu ở nhiều nơi:

- Trong memory của từng Pod.
- Trong cookie do client giữ.
- Trong database hoặc distributed session store như Redis.
- Trong token ký số như JWT.
- Kết hợp nhiều cơ chế trên.

Cần xác định session của ứng dụng thuộc loại nào vì cutover ảnh hưởng khác nhau.

| Kiểu session | Ảnh hưởng khi Blue-Green | Hướng xử lý |
|---|---|---|
| In-memory session trên Blue | Green không nhìn thấy dữ liệu session; người dùng có thể bị đăng xuất hoặc mất giỏ hàng | Chuyển sang shared store hoặc thiết kế chuyển trạng thái có kiểm soát |
| Sticky session theo cookie/load balancer | Client có thể tiếp tục bị ghim vào Blue sau cutover | Cập nhật chính sách affinity và có thời hạn drain; không coi affinity là kho session |
| Session trong Redis/database dùng chung | Cả hai môi trường có thể đọc cùng session | Bảo đảm format, TTL, key và quyền truy cập tương thích |
| JWT stateless | Token có thể dùng ở cả hai môi trường | Giữ tương thích issuer, audience, signing key, claim và thời gian hết hạn |
| Cookie mã hóa hoặc ký số | Green phải giải mã/xác minh cookie do Blue phát hành | Duy trì khóa và version format trong giai đoạn chuyển tiếp |

### 4.1. Ưu tiên session store dùng chung

Một kiến trúc dễ kiểm soát là lưu session ở kho dùng chung mà cả Blue và Green truy cập được. Khi đó, việc đổi route không buộc người dùng tạo session mới.

Ví dụ luồng:

~~~mermaid
flowchart LR
    C["Browser / Mobile client"] --> LB["Load Balancer"]
    LB --> B["Blue"]
    LB --> G["Green"]
    B --> S["Shared session store"]
    G --> S
    S --> D["TTL / Session data"]
~~~

Khi triển khai mô hình này, cần kiểm tra:

- Blue và Green dùng cùng định danh session hoặc có cơ chế chuyển đổi rõ ràng.
- Cả hai phiên bản hiểu được cấu trúc session trong suốt thời gian cùng tồn tại.
- TTL không quá ngắn làm session hết hạn ngay lúc cutover.
- Quyền truy cập và mã hóa dữ liệu session được cấu hình giống nhau.
- Session update không ghi đè dữ liệu mới hơn do hai request chạy đồng thời.
- Có cách thu hồi session hoặc đổi signing key mà không làm người dùng bị đăng xuất ngoài dự kiến.

### 4.2. Nếu vẫn dùng in-memory session

Nếu chưa thể chuyển sang shared session store, cần xác định hành vi người dùng trong giai đoạn cutover:

- Có thể giữ Blue chạy đủ lâu để session cũ tự hết hạn, nhưng cần định tuyến các request liên quan về Blue trong thời gian đó.
- Có thể yêu cầu người dùng đăng nhập lại; phải xem đây là ảnh hưởng sản phẩm đã được chấp nhận và thông báo trước.
- Có thể xuất session từ Blue và nạp sang Green, nhưng cần cơ chế snapshot, đồng bộ các thay đổi phát sinh trong lúc chuyển và xử lý session hết hạn. Copy một lần khi Blue vẫn ghi session có thể làm mất cập nhật mới nhất.
- Không nên dựa vào cookie affinity đơn thuần để bảo toàn session. Cookie chỉ giúp lựa chọn backend theo chính sách load balancer; nó không sao chép session memory sang môi trường mới.

Với ứng dụng có giỏ hàng, checkout hoặc thao tác chưa hoàn tất, trạng thái nghiệp vụ nên được lưu bền vững ở database hoặc service chuyên trách. Không dùng session memory làm nguồn dữ liệu duy nhất cho giao dịch quan trọng.

### 4.3. JWT, signing key và cookie

Nếu Blue phát hành JWT hoặc cookie ký số, Green cần xác minh được token mà Blue đã phát hành trong giai đoạn tương thích.

Các điểm cần giữ đồng bộ:

- Issuer và audience.
- Thuật toán ký và khóa xác minh.
- Claim bắt buộc, tên trường và kiểu dữ liệu.
- Thời hạn hết hạn, clock skew và chính sách refresh.
- Cookie domain, path, Secure, HttpOnly và SameSite.
- Cơ chế rotate key có overlap giữa khóa cũ và khóa mới.

Không xóa khóa xác minh cũ ngay khi cutover nếu token do Blue phát hành vẫn còn hiệu lực. Có thể cho Green chấp nhận cả khóa cũ và mới trong thời gian chuyển tiếp, rồi loại bỏ khóa cũ khi token cũ đã hết hạn theo chính sách.

## 5. Cache: tách biệt, chia sẻ hay làm nóng?

Blue và Green có thể dùng cache cục bộ trong Pod, cache phân tán dùng chung hoặc cache ở CDN/reverse proxy. Mỗi loại có hành vi khác nhau khi chuyển traffic.

| Loại cache | Rủi ro khi cutover | Cách xử lý |
|---|---|---|
| In-memory cache trong Pod | Green bắt đầu với cache lạnh; latency và tải database có thể tăng | Warm-up có kiểm soát trước khi nhận traffic |
| Cache Redis dùng chung | Blue và Green có thể ghi/đọc cùng key với cấu trúc khác nhau | Version key/schema, kiểm soát invalidation và tương thích |
| CDN hoặc edge cache | Người dùng có thể nhận nội dung cũ sau cutover | Purge có chọn lọc, version asset và cache-control |
| Cache HTTP ở proxy | Response của Blue có thể tiếp tục được phục vụ sau khi route đổi | Điều chỉnh cache key, TTL, purge và xác minh cache hit |
| Cache dữ liệu theo phiên bản | Green có thể không thấy dữ liệu cache của Blue | Tạo namespace riêng hoặc warm-up từ nguồn dữ liệu chuẩn |

### 5.1. Cache lạnh trên Green

Nếu Green khởi động với cache trống, request đầu tiên có thể gây tải lớn lên database hoặc dependency. Hiện tượng này có thể làm p95/p99 latency tăng, pool cạn hoặc gây quá tải downstream ngay sau cutover.

Có thể giảm rủi ro bằng cách:

1. Xác định tập dữ liệu nóng dựa trên metrics hoặc truy vấn phổ biến.
2. Khởi tạo cache Green trước khi chuyển traffic.
3. Dùng read-only warm-up hoặc synthetic request không tạo side effect.
4. Giới hạn tốc độ warm-up để không làm quá tải database.
5. Theo dõi cache hit ratio, eviction, latency và database load.
6. Chỉ cutover khi cache và dependency đạt ngưỡng chấp nhận.

Warm-up không nên tải toàn bộ dữ liệu một cách tùy tiện. Hãy ưu tiên dữ liệu có giá trị cao, có giới hạn concurrency và có thể dừng khi downstream bị quá tải.

### 5.2. Dùng chung cache và tương thích key

Nếu Blue ghi cache theo key `user:123:profile:v1` trong khi Green mong đợi cấu trúc khác, hai phiên bản có thể đọc sai dữ liệu hoặc ghi đè lẫn nhau.

Có thể dùng versioned key:

~~~text
blue:  user:123:profile:v1
green: user:123:profile:v2
~~~

Trong giai đoạn tương thích, Green có thể đọc v2 và fallback sang v1 nếu logic chuyển đổi an toàn. Chỉ xóa key cũ sau khi Blue đã ngừng hoạt động và TTL của dữ liệu cũ đã hết hoặc đã được migrate.

Một số nguyên tắc:

- Không thay đổi ý nghĩa của key hiện tại khi Blue vẫn sử dụng.
- Dùng namespace hoặc schema version để tránh xung đột cấu trúc.
- Có chính sách invalidation rõ ràng cho update và delete.
- Xem xét race condition khi Blue và Green cùng ghi một key.
- Không coi cache là nguồn dữ liệu chuẩn nếu có thể tái tạo từ database.
- Tránh flush toàn bộ cache ngay khi cutover vì có thể gây cache stampede.

### 5.3. CDN và static assets

Blue có thể phát HTML tham chiếu đến asset cũ, trong khi Green phát HTML tham chiếu asset mới. Nếu CDN hoặc browser cache giữ HTML cũ nhưng asset đã bị xóa, người dùng có thể gặp lỗi giao diện.

Nên:

- Dùng tên asset có content hash như `app.4f91c2.js`.
- Giữ asset của ít nhất hai release gần nhất trong thời gian rollback.
- Đặt cache-control phù hợp: asset có hash có thể cache dài; HTML entry point cần TTL ngắn hơn hoặc revalidation.
- Purge cache có chọn lọc thay vì xóa toàn bộ cache khi không cần.
- Xác minh HTML, JS, CSS và API contract tương thích trong thời gian client còn mở phiên cũ.

## 6. Dữ liệu dùng chung và side effect trong giai đoạn hai môi trường

Blue-Green không nhất thiết có hai database. Nhiều hệ thống để Blue và Green cùng kết nối một database, message broker hoặc object storage. Khi đó, cả hai phiên bản có thể ghi dữ liệu trong thời gian cutover và drain.

Cần kiểm tra:

- Schema database hỗ trợ cả phiên bản cũ và mới.
- Hai phiên bản hiểu được message format của nhau.
- Các event consumer không xử lý trùng hoặc mất message.
- Các tác vụ nền không chạy hai lần nếu cả Blue và Green cùng bật scheduler.
- Các thao tác ghi có idempotency key hoặc cơ chế chống trùng.
- Side effect như gửi email, thanh toán, webhook và xuất file không bị phát sinh lặp.

Nếu Green cần chạy worker hoặc scheduler, có thể triển khai Green ở chế độ chỉ kiểm tra/read-only trước cutover. Chỉ bật quyền xử lý nền sau khi xác định rõ môi trường nào là owner. Có thể dùng leader election, lease hoặc feature flag để bảo đảm một nhóm worker được phép thực hiện tác vụ tại một thời điểm.

Một chiến lược migration an toàn thường dùng Expand – Migrate – Contract:

1. Expand schema theo hướng tương thích với Blue.
2. Deploy Green có thể đọc/ghi schema mở rộng.
3. Chuyển traffic và xác minh.
4. Chỉ contract, xóa trường hoặc format cũ sau khi Blue đã ngừng và không còn consumer cũ.

Chuyển route về Blue không đảo ngược những dữ liệu Green đã ghi. Rollback phải tính đến khả năng Blue đọc được trạng thái dữ liệu sau cutover.

## 7. Trình tự cutover Blue-Green có drain và warm-up

Một quy trình đầy đủ nên chia thành các giai đoạn để người vận hành có thể xác minh từng điều kiện.

### Giai đoạn A – Chuẩn bị Green

- Triển khai Green với image digest đã xác định.
- Đồng bộ cấu hình, secret, certificate, network policy và quyền truy cập.
- Dùng preview endpoint hoặc route nội bộ để smoke test Green.
- Không để test preview phát sinh giao dịch thật hoặc side effect ngoài ý muốn.
- Kiểm tra Green truy cập được database, message broker, session store và cache cần thiết.

### Giai đoạn B – Chuẩn bị trạng thái

- Xác minh session store và token tương thích giữa hai phiên bản.
- Warm-up cache Green với giới hạn tải.
- Kiểm tra cache key, schema và invalidation.
- Xác định timeout, connection drain và thời gian giữ Blue.
- Xác nhận các worker, scheduler và consumer không cùng xử lý một tác vụ ở hai môi trường.

### Giai đoạn C – Chuyển traffic

1. Đánh dấu thời điểm bắt đầu cutover và release ID.
2. Chuyển route của request mới từ Blue sang Green tại Service, Ingress, gateway hoặc load balancer.
3. Xác minh route mới thực sự chọn Green và không còn request mới được gửi đến Blue theo chính sách.
4. Giữ Blue chạy để hoàn tất request và kết nối dài đang tồn tại.
5. Theo dõi error rate, latency, session failures, cache hit, database load và số connection còn lại ở Blue.
6. Nếu chỉ số xấu, chuyển route về Blue theo runbook.

### Giai đoạn D – Drain và kết thúc Blue

- Ngừng nhận kết nối mới ở Blue.
- Cho request đang chạy hoàn tất theo deadline.
- Gửi tín hiệu graceful shutdown hoặc yêu cầu client reconnect cho HTTP/2, gRPC streaming và WebSocket.
- Xác minh active connection và request in-flight giảm về 0 hoặc ngưỡng được chấp nhận.
- Giữ Blue trong thời gian rollback đã định.
- Chỉ scale down hoặc xóa Blue khi session, connection, cache và worker đã an toàn.

Sơ đồ quy trình:

~~~mermaid
flowchart TD
    A["Deploy Green"] --> B["Preview test và xác minh cấu hình"]
    B --> C["Kiểm tra session, cache, database"]
    C --> D["Warm-up Green"]
    D --> E{"Green đạt điều kiện?"}
    E -->|Chưa| F["Sửa lỗi, giữ Blue phục vụ"]
    F --> B
    E -->|Đạt| G["Chuyển route request mới sang Green"]
    G --> H["Theo dõi metrics và nghiệp vụ"]
    H --> I{"Green ổn định?"}
    I -->|Không| J["Route về Blue"]
    J --> K["Xác minh rollback"]
    I -->|Có| L["Drain connection và request ở Blue"]
    L --> M["Giữ Blue trong cửa sổ rollback"]
    M --> N["Kết thúc Blue khi an toàn"]
~~~

## 8. Ví dụ chuyển Service trong Kubernetes

Một cách triển khai Blue-Green đơn giản là dùng hai Deployment có label track khác nhau. Service chính chọn Blue trước cutover:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: production
spec:
  selector:
    app: catalog-api
    track: blue
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Green có label riêng:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api-green
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: catalog-api
      track: green
  template:
    metadata:
      labels:
        app: catalog-api
        track: green
        version: "3.2.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:3.2.0
          ports:
            - containerPort: 8080
~~~

Nên tạo Service preview riêng chọn Green để kiểm thử mà không chuyển traffic production:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api-preview
  namespace: production
spec:
  selector:
    app: catalog-api
    track: green
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Sau khi Green đạt điều kiện, đổi selector của Service chính:

~~~bash
kubectl patch service catalog-api -n production --type merge -p '{"spec":{"selector":{"app":"catalog-api","track":"green"}}}'
~~~

Nếu cần rollback route:

~~~bash
kubectl patch service catalog-api -n production --type merge -p '{"spec":{"selector":{"app":"catalog-api","track":"blue"}}}'
~~~

Các lệnh trên đổi selector để Service chọn nhóm endpoint tương ứng. EndpointSlice và các thành phần routing cần thời gian để nhận thay đổi. Kết nối TCP đã mở có thể vẫn gắn với backend cũ; việc patch Service không tự drain connection, gửi GOAWAY hoặc đóng WebSocket.

Ví dụ manifest trên chỉ minh họa lựa chọn endpoint. Trong production cần bổ sung health probes, resource requests/limits, security context, network policy, graceful shutdown và quy trình xác minh route. Với Ingress hoặc service mesh, có thể chuyển backend ở tầng gateway để điều khiển việc ngừng nhận connection mới và drain upstream chi tiết hơn.

## 9. Rollback khi Green đã nhận traffic

Rollback Blue-Green thường nhanh ở tầng routing nếu Blue vẫn chạy. Tuy nhiên, rollback không có nghĩa là mọi trạng thái người dùng và dữ liệu quay ngược lại.

Trước khi chuyển route về Blue, xác minh:

- Blue còn đủ capacity để nhận lại traffic không?
- Blue có đọc được session được tạo hoặc cập nhật bởi Green không?
- Cache shared có key hoặc schema mà Blue không hiểu không?
- Green đã ghi database hoặc phát message theo format mới chưa?
- Các giao dịch, webhook, email hoặc side effect đã phát sinh có cần đối soát không?
- Client có connection dài đến Green cần reconnect về Blue không?

Quy trình rollback:

1. Ghi nhận release ID và thời điểm bắt đầu sự cố.
2. Chuyển route request mới về Blue.
3. Xác minh endpoint hoặc target group đang trỏ về Blue.
4. Theo dõi request mới, error rate và latency sau khi chuyển.
5. Cho các kết nối Green đang tồn tại drain theo chính sách; không xóa Green ngay nếu còn request cần hoàn tất.
6. Kiểm tra session, cache, database và message compatibility.
7. Đối soát side effect và giao dịch phát sinh trong thời gian Green phục vụ.
8. Chỉ kết thúc Green khi trạng thái đã được xử lý.

Nếu Green đã thay đổi schema theo cách Blue không đọc được, không nên route về Blue một cách mù quáng. Có thể cần roll-forward để sửa lỗi, chuyển đổi dữ liệu về định dạng tương thích hoặc khôi phục từ backup theo kế hoạch dữ liệu riêng. Đường rollback routing nhanh không đồng nghĩa rollback ứng dụng và dữ liệu luôn an toàn.

## 10. Những lỗi thường gặp khi cutover

| Sai lầm | Hậu quả | Cách kiểm soát |
|---|---|---|
| Đổi selector rồi xóa Blue ngay | Kết nối dài và request đang chạy bị reset | Drain connection và giữ Blue trong cửa sổ rollback |
| Cho rằng sticky session bảo toàn session | Người dùng chuyển backend nhưng session memory không tồn tại ở Green | Dùng shared session store hoặc cơ chế chuyển trạng thái rõ ràng |
| Warm-up Green bằng request có side effect | Tạo giao dịch, gửi email hoặc phát event thử vào production | Dùng read-only/synthetic request và dữ liệu thử |
| Dùng cache chung nhưng đổi key/schema không tương thích | Blue và Green đọc sai hoặc ghi đè dữ liệu | Versioned key, compatibility window và invalidation plan |
| Flush cache toàn bộ sau cutover | Cache stampede và tải database tăng đột biến | Warm-up có giới hạn và purge có chọn lọc |
| Không hỗ trợ reconnect cho WebSocket/gRPC stream | Người dùng mất kết nối hoặc mất vị trí xử lý | Graceful close, resume token và idempotency |
| Xóa signing key cũ ngay sau cutover | Token/cookie phát hành từ Blue không còn xác minh được | Duy trì key overlap đến khi token cũ hết hạn |
| Bật worker ở cả hai môi trường | Xử lý job hoặc side effect trùng lặp | Leader election, lease hoặc feature flag |
| Rollback route mà không kiểm tra dữ liệu | Blue không đọc được dữ liệu Green đã ghi | Schema tương thích và kiểm tra dữ liệu trước cutover |

## 11. Bài thực hành: chuyển môi trường mà không làm mất trạng thái người dùng

Thực hiện trong lab hoặc staging với dữ liệu thử. Dùng ứng dụng có HTTP keep-alive, một WebSocket hoặc gRPC stream, session đăng nhập và cache quan sát được.

**Bước 1 – Chuẩn bị Blue và Green**

- Triển khai Blue đang nhận traffic.
- Triển khai Green với version khác và Service preview riêng.
- Xác minh cấu hình, secret, certificate và quyền truy cập.
- Ghi release ID, image digest và baseline metrics.

**Bước 2 – Kiểm tra session**

- Đăng nhập qua Blue và tạo session thử.
- Kiểm tra session được lưu ở đâu.
- Nếu dùng shared store, xác minh Green đọc được session đó.
- Nếu dùng token/cookie, xác minh Green kiểm tra được chữ ký và format của Blue.
- Thử cập nhật session từ cả hai phiên bản trong lab để phát hiện race condition.

**Bước 3 – Kiểm tra cache**

- Ghi cache key từ Blue và kiểm tra Green có đọc được không.
- Thử warm-up Green bằng read-only request.
- Theo dõi cache hit ratio và database load.
- Xác minh hai phiên bản không ghi đè key với cấu trúc không tương thích.

**Bước 4 – Mở kết nối dài**

- Mở HTTP keep-alive hoặc HTTP/2 connection.
- Mở một WebSocket/gRPC stream và giữ hoạt động qua thời điểm cutover.
- Ghi nhận backend đang giữ kết nối trước khi đổi route.

**Bước 5 – Cutover và drain**

- Chuyển Service hoặc gateway sang Green.
- Gửi request mới và xác nhận request mới đến Green.
- Quan sát connection cũ còn ở Blue.
- Bật drain Blue và xác nhận request/stream kết thúc hoặc reconnect theo thiết kế.
- Ghi thời gian từ cutover đến khi Blue không còn connection.

**Bước 6 – Thử rollback**

- Tạo một lỗi có kiểm soát trên Green.
- Chuyển route về Blue.
- Xác minh session, cache và dữ liệu do Green tạo vẫn tương thích.
- Kiểm tra request, stream và side effect không bị lặp hoặc mất.
- Ghi lại thời gian phục hồi và các giới hạn còn tồn tại.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Blue / Green | Version, image digest và release ID |
| Route cutover | Tầng routing, thời điểm chuyển và kết quả |
| HTTP keep-alive | Số connection trước/sau drain |
| HTTP/2 / gRPC | Active streams, GOAWAY, reconnect và retry |
| WebSocket | Close/reconnect, resume token hoặc subscription recovery |
| Session | Loại store, format, TTL và kết quả đọc chéo |
| Cache | Namespace/key version, warm-up, hit ratio và invalidation |
| Dữ liệu dùng chung | Schema/API/message compatibility và side effect |
| Rollback | Thời gian chuyển route, connection drain và xác minh nghiệp vụ |

## 12. Tiêu chí hoàn thành

Một lần Blue-Green cutover được xem là có kiểm soát khi nhóm vận hành chứng minh được:

- Green đã được kiểm tra qua preview endpoint trước khi nhận traffic chính.
- Route mới được xác minh ở đúng tầng gateway, load balancer hoặc Service.
- Kết nối mới được chuyển sang Green theo chính sách.
- Kết nối dài ở Blue được drain có kiểm soát và không bị dừng đột ngột ngoài kế hoạch.
- Session của người dùng vẫn đọc được hoặc có quy trình reconnect/đăng nhập lại đã được chấp nhận.
- Cache Green đã được làm nóng phù hợp; cache key và schema tương thích trong giai đoạn hai môi trường cùng chạy.
- Database, message và side effect không bị ghi trùng hoặc làm phiên bản cũ mất khả năng đọc.
- Blue được giữ đủ lâu cho drain và cửa sổ rollback.
- Rollback route đã được thử và có kiểm chứng về session, cache, kết nối và dữ liệu.
- Metrics, logs, traces và kiểm thử nghiệp vụ xác nhận dịch vụ ổn định sau cutover.

Blue-Green giúp chuyển nhanh điểm nhận traffic, nhưng trạng thái của kết nối, session và cache cần được quản lý riêng. Khi Green đã sẵn sàng, route mới có thể chuyển trước; Blue tiếp tục tồn tại để hoàn tất kết nối cũ và làm đường quay lại. Chỉ kết thúc Blue sau khi trạng thái người dùng, dữ liệu và các kết nối còn lại đã được xử lý an toàn.
