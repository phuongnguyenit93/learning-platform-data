# Kiểm tra thuật toán phân phối, session affinity và backend lỗi cục bộ

Một load balancer có ba backend đều **healthy**, nhưng một nhóm người dùng liên tục nhận HTTP `503` trong khi phần lớn người dùng khác hoạt động bình thường. Có thể một backend chạy cấu hình sai; cũng có thể **session affinity** giữ những phiên gặp lỗi trên cùng backend đó. Ngược lại, nếu traffic không chia đều ba node, đó chưa chắc là lỗi thuật toán: bộ cân bằng tải có thể phân phối theo **TCP connection**, theo trọng số, số kết nối đang hoạt động, khóa băm, zone hoặc tính đủ điều kiện của backend. Không thể kết luận “LB chia sai” chỉ từ vài request `curl`.

Bài thuộc chương **Proxy và cân bằng tải** trong mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là chẩn đoán mạng theo bằng chứng, từ phạm vi lỗi qua DNS, IP/routing, TCP, TLS tới HTTP/gRPC, kết hợp upstream logs, packet capture và dữ liệu từng phiên. Chỉ thay thuật toán, trọng số, health check hoặc affinity sau khi xác định đúng nơi xảy ra lỗi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **cân bằng theo TCP connection/flow** và **cân bằng theo HTTP request/stream**, hiểu tác động của HTTP/1.1 keep-alive, HTTP/2 multiplexing, gRPC và HTTP/3.
2. Giải thích round robin, weighted round robin, least connections/least requests, random/power-of-two choices, hash/consistent hashing và locality/priority.
3. Phân biệt session affinity qua cookie, source IP, session key và connection; nhận diện hotspot và remapping khi backend thay đổi.
4. Ghép từng yêu cầu với **backend thực sự được chọn**, các retries, trạng thái health và kết quả backend/app.
5. Đo **selection share**, **upstream attempt error rate** và **end-user error rate** riêng biệt, dùng mẫu số đúng.
6. Chẩn đoán lỗi chỉ xuất hiện trên một node, một route, một tenant hoặc một phiên bản canary.
7. Tạo phép thử qua VIP và từng backend an toàn, bảo toàn Host/SNI, TLS verification, auth context và payload khi so sánh.
8. Đề xuất khắc phục và rollback có kiểm soát, rồi xác minh phân phối và kết quả nghiệp vụ dưới tải tương đương.

Các hostname `app.example.com`, `api.example.com` và IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` là ví dụ tài liệu. IP private `10.20.0.11–10.20.0.13` minh họa backend nội bộ. Không dùng các IP ví dụ như endpoint production; chỉ thử nơi được phép.

## 2. Cân bằng tải đang chọn cái gì?

### 2.1. L4 connection khác L7 request

Một L4 load balancer thông thường chọn backend khi có TCP connection mới hoặc UDP/flow mới. Một HTTP client có thể gửi nhiều request qua một connection. HTTP/2 và gRPC còn có thể truyền nhiều streams/RPC đồng thời trên **một** TCP/TLS connection.

Một reverse proxy L7 hiểu HTTP có thể định tuyến theo **từng request**, tùy kiến trúc và connection pool upstream. Vì vậy ba đại lượng khác nhau:

| Đại lượng | Ví dụ | Không suy ra được |
| --- | --- | --- |
| Kết nối TCP từ client | 40 connections tới VIP | Có 40 HTTP requests. |
| HTTP requests/gRPC RPCs | 4.000 calls trên 40 connections | Có 4.000 lựa chọn backend độc lập. |
| Upstream connections của proxy | 12 connections giữ tới pool backend | Chỉ có 12 requests hoặc 12 người dùng. |

Nếu client giữ connection lâu và L4 đã gán connection đó cho backend B, hàng trăm requests trên connection có thể **đều tới B**. Round robin có thể chia đều **connections mới** mà lại chia lệch số HTTP requests.

### 2.2. Có thể có nhiều tầng chọn backend

~~~mermaid
flowchart LR
    C["Browser / gRPC client"] -->|"DNS + TLS"| E["Edge / CDN"]
    E -->|"Gateway selection"| G["API gateway"]
    G -->|"Application upstream selection"| B["Backend pool A/B/C"]
    B --> D["DB / Cache / Queue"]
~~~

Một IP `curl %{remote_ip}` nhìn thấy có thể chỉ là CDN/VIP. Gateway sau đó chọn backend, và service mesh trong pod có thể chọn một endpoint tiếp theo. Nếu proxy retry, **một HTTP request có thể chạm nhiều backends** trước khi trả response cuối.

Cần dựng lại:

~~~text
Hostname -> DNS A/AAAA -> edge IP đã kết nối
        -> TLS SNI/Host/route -> target group/cluster
        -> backend đủ điều kiện + thuật toán/affinity
        -> backend attempt(s) -> application response
~~~

Không dùng `dig` hoặc `remote_ip` làm bằng chứng trực tiếp một request đã vào backend nào.

## 3. Các thuật toán phân phối và kỳ vọng thực tế

### 3.1. Round robin

Với A, B và C cùng trọng số, đủ điều kiện và cơ chế round robin áp trên các **selection events** tương đương:

~~~text
Lần chọn 1: A
Lần chọn 2: B
Lần chọn 3: C
Lần chọn 4: A
Lần chọn 5: B
Lần chọn 6: C
~~~

Đây chỉ là chuỗi minh họa. Trong hệ phân tán, mỗi LB node có thể có counter riêng; concurrent scheduling, thay health state, retries hoặc connection reuse làm chuỗi toàn cục không còn hiển thị ABC cố định.

### 3.2. Weighted round robin

Nếu A có weight 5, B weight 3 và C weight 2, tỷ lệ danh nghĩa trong một tập các lượt chọn đồng nhất là:

\[
P(A)=5/10=50\%,\qquad P(B)=3/10=30\%,\qquad P(C)=2/10=20\%.
\]

Nếu đo 1.000 selection events trong trạng thái ổn định, có thể kỳ vọng xấp xỉ 500/300/200; **không phải bảo đảm từng phút đúng tuyệt đối**, vì thuật toán triển khai, membership/slow-start, sticky và nguồn traffic có thể thay đổi.

Nếu B có weight 30% và chỉ xử lý một API route bị lỗi, tỷ lệ lỗi của **toàn dịch vụ** không nhất thiết là 30%: còn phụ thuộc phân bố method, path, tenant và retry.

### 3.3. Least connections và least requests

**Least connections** ưu tiên backend có ít connections đang mở theo định nghĩa của sản phẩm; **least requests** dựa trên số requests đang xử lý hoặc một ước lượng tải khác. Các biến thể có weight và sampling.

Một connection gRPC lâu dài có thể gánh nhiều RPCs; chỉ đếm TCP connections có thể không phản ánh tải thực. Một backend chậm có nhiều active requests có thể ít được chọn hơn khi dùng least requests; tỷ lệ thực khác weight nhưng thuật toán đang làm việc đúng.

### 3.4. Random, power-of-two choices

Chọn ngẫu nhiên hoặc lấy mẫu hai node rồi chọn node nhẹ tải hơn có thể giúp tránh quá tải cục bộ. Với 30 lựa chọn, không thấy backend C ở vài lần đầu **không phải** bằng chứng lỗi nếu policy là random. Cần biết thuật toán, mẫu đủ lớn và tập eligible thật.

### 3.5. Hash và consistent hash

Một số LB dùng khóa như source IP, sticky cookie hoặc tenant/session ID để quyết định backend:

~~~text
hash("test-session-17") -> B
hash("test-session-18") -> A
hash("test-session-19") -> B
~~~

Một khóa lặp lại nhiều lần có thể dồn hàng nghìn requests vào **cùng backend**. Consistent hashing và rendezvous hashing thường giảm số khóa phải chuyển node khi membership thay đổi, nhưng **không bảo đảm không có remap**, không tự loại hotspot và không đồng bộ state giữa các backend.

Thêm node D có thể thay kết quả hash cho một phần khóa; đổi hash seed hoặc số virtual nodes có thể ảnh hưởng cache/session locality. Cần đánh giá trước khi chỉnh.

### 3.6. Zone, locality và eligibility

Một thuật toán còn có thể giới hạn backend theo zone, priority, cluster, route, canary version, mTLS policy, health, circuit breaker hoặc draining. Node được đánh dấu healthy chưa chắc **eligible cho mọi nhóm client**.

Nếu zone X chỉ cho chọn A/B thì không lấy weight của C tại zone Y để đòi C nhận 20% request zone X. Phải so tỷ lệ theo **tập backend thật sự đủ điều kiện ở thời điểm lựa chọn**.

## 4. Session affinity và vì sao nó che backend lỗi

**Session affinity** hay *stickiness* giữ một nhóm requests của cùng phiên/khóa ở backend nhất định. Nó có thể giúp ứng dụng dùng local session state, WebSocket connection hoặc cache locality, nhưng cũng dễ dồn tải và khiến người dùng bị lỗi liên tục nếu backend được gán đang hỏng.

| Cơ chế | Key được dùng | Điểm mạnh | Rủi ro |
| --- | --- | --- | --- |
| Source-IP affinity | IP mà LB nhìn thấy | Không cần cookie | CGNAT/proxy gộp nhiều người dùng; mạng di động đổi IP |
| LB-generated cookie | Cookie định tuyến do LB phát | Ổn định khi browser gửi lại cookie | TTL, Path/Domain/SameSite/Secure, cookie mất hoặc remap |
| Application session cookie | Key/ID từ ứng dụng | Gắn với phiên đăng nhập | Phải bảo mật token; ứng dụng cần state consistency |
| Trusted header/tenant key | Giá trị đã được xác minh | Cache locality, routing theo tenant | Hot tenant, spoofing nếu trust sai, remap khi scale |
| TCP connection affinity | Flow đã chọn bởi L4 | Ổn định transport | HTTP/2/gRPC có thể dồn rất nhiều requests trên một flow |
| Consistent hash ring | Key→backend theo hash | Hạn chế remap khi pool đổi | Không bảo đảm chia đều traffic theo RPS |

### 4.1. Cookie affinity cần kiểm tra toàn bộ vòng đời

Hỏi: cookie được phát qua `Set-Cookie` lúc nào? Browser có gửi lại `Cookie` đúng hostname/path không? `Secure`/`SameSite`/`HttpOnly`, expiration và domain có phù hợp không? Có proxy/WAF làm mất hoặc rewrite không? Node rời pool thì cookie được remap, giữ cũ hay buộc tạo lại? Connection cũ có tiếp tục ở backend cũ trong draining không?

Cookie đang tồn tại **không tự chứng minh** LB vẫn chọn backend trước đó. Xem selected upstream trong log của request cụ thể.

### 4.2. Source IP không đồng nghĩa một người dùng

Hàng nghìn người dùng qua CGNAT có thể xuất hiện trước LB dưới một public IP. Nếu LB hash theo source IP, họ có thể bị dồn vào B và tạo hotspot, dù LB đang thực hiện đúng thuật toán.

Không dùng `X-Forwarded-For` do client tùy ý gửi làm source key. Chỉ khôi phục identity qua **trusted proxy chain, allowlist và header normalization**; nếu không, client có thể spoof header để tác động routing/security.

### 4.3. Sticky không đồng bộ session state

Khi B chết, affinity có thể chuyển session sang A; nếu session state chỉ nằm trong RAM B, người dùng có thể mất giỏ hàng hoặc đăng nhập. Đó là vấn đề ứng dụng/session architecture, không chữa được chỉ bằng thay thuật toán. Thiết kế chịu lỗi có thể cần shared session store hoặc cơ chế khôi phục state theo hợp đồng.

## 5. “Backend lỗi cục bộ” phải được chứng minh theo route và node

Một backend có thể healthy cho `GET /healthz` nhưng hỏng `POST /api/order` vì thiếu DB permission, secret, worker capacity hoặc version sai. Ví dụ:

| Backend | `GET /healthz` | `GET /api/catalog` | `POST /api/order` |
| --- | --- | --- | --- |
| A | 200 | 200 | Thành công |
| B | 200 | 200 | 500 hoặc timeout |
| C | 200 | 200 | Thành công |

Một cURL tới `/healthz` không loại trừ B. Một request từ user X luôn vào B và lỗi cũng chưa đủ kết luận B hỏng nếu session X có dữ liệu/permission đặc thù. Cần **cùng method, path, headers, tenant/test account và payload an toàn**, ghép selected backend với app logs.

Nguyên nhân cục bộ có thể gồm:

- Canary/version skew, feature flag, schema migration, route config khác;
- Secret/certificate/mTLS không đồng nhất;
- DB/cache/queue connectivity khác theo node/zone, ACL hoặc DNS;
- CPU/memory/FD/DB pool bị cạn riêng tại B, probe nhẹ vẫn trả 200;
- Cookie/session state bị lệch hoặc hot tenant dồn vào B;
- HTTP/2/gRPC streaming timeout tại B, trong khi GET ngắn vẫn khỏe;
- Node chưa warm-up hoặc đang draining;
- Source route/return path khác ở cùng một vùng mạng.

Không suy “backend có lỗi cục bộ” chỉ vì HTTP 403 hoặc 429: đó có thể là authorization/rate limit đúng thiết kế. Xác định **lớp đầu tiên thất bại** và người phát HTTP status.

## 6. Health, retries và traffic state không giống nhau

### 6.1. Health probe có hợp đồng riêng

Active health checker có thể gửi `GET /healthz` mỗi 10 giây, không auth/body/DB. Real request là gRPC/HTTP2 hoặc POST có DB dependency, concurrency cao. Probe pass không chứng minh request thật thành công.

Cần ghi probe TCP/TLS/HTTP/gRPC, nguồn IP, target port, Host/SNI, path, status matcher, timeout/interval, success/failure threshold. Không sửa health để nó “đỏ theo mong muốn” nếu probe đúng mục tiêu liveness; có thể thêm readiness/synthetic monitoring riêng.

### 6.2. Passive outlier và retry

Proxy có thể đo lỗi từ traffic thật để eject B trong một khoảng; một số hệ dùng circuit breaker/concurrency limits dù active health còn pass. Retry từ B sang A có thể khiến end-user nhận 200 trong khi B đã gây một attempt lỗi và tăng latency.

Một client request có thể có nhiều upstream attempts, nên phải đếm **requests**, **attempts**, **errors** và **final responses** riêng. Với hedging, có thể có hai attempts đồng thời; một attempt bị hủy khi request khác thành công không nhất thiết là backend hỏng.

### 6.3. Draining và fail-open

Một backend đã unhealthy/draining có thể tiếp tục phục vụ **existing connections** trong một thời gian. Khi toàn bộ nodes unhealthy, một số LB fail-open tiếp tục chọn backend, số khác trả 503; tất cả phụ thuộc policy thực. Đừng kết luận dashboard sai chỉ vì thấy request tới node unhealthy.

## 7. Dựng bản đồ đường đi theo request ID

~~~mermaid
flowchart TD
    U["URL + session/cookie"] --> D["DNS -> edge/VIP"]
    D --> P["TCP/TLS/QUIC, Host/SNI, route"]
    P --> E["Pool & eligible backends"]
    E --> S["Algorithm + weights + locality"]
    S --> F["Affinity mapping theo policy"]
    F --> A["Upstream attempt tới backend"]
    A --> R{"Success hay lỗi?"}
    R -->|"Retry được phép"| S
    R -->|"Response cuối"| O["Client status + latency"]
~~~

Quy trình thực tế có thể xét affinity trước algorithm hoặc kết hợp cả hai; sơ đồ chỉ giúp đặt câu hỏi, không áp thứ tự cho mọi sản phẩm.

Với mỗi request, tìm:

1. Client hostname/URL, source network, TCP/TLS/QUIC peer;
2. Route/cluster/target group sau Host/:authority, path và auth policy;
3. Thuật toán, weights và eligible nodes tại đúng thời điểm;
4. Affinity type/key/TTL có áp dụng hay không;
5. **Tất cả selected upstream attempts**, retry/ejection/timeout, status;
6. Backend logs và dependency traces theo request ID;
7. Client final status, gRPC-status, latency và nghiệp vụ.

**Lưu ý bảo mật:** đừng đưa raw JWT, session cookies hoặc dữ liệu người dùng vào biên bản công khai; dùng test cohort/hashed identity nếu được phép.

## 8. Những số liệu phải đo riêng

| Metric | Trả lời câu hỏi | Ngộ nhận phổ biến |
| --- | --- | --- |
| Backend selection events | Thuật toán đã chọn backend bao nhiêu lần? | Đồng nhất với HTTP requests. |
| Upstream attempts | Mỗi backend có bao nhiêu lần được thử, gồm retry? | Bằng selection events trong mọi trường hợp. |
| Attempt failures | Backend/đường tới backend lỗi bao nhiêu lần? | Bằng số user requests cuối bị 5xx. |
| Final end-user errors | Bao nhiêu requests thật không đạt tiêu chí? | Phản ánh đầy đủ lỗi bị retry che. |
| Connection count | Số TCP/QUIC flow mở/tồn tại | Bằng request load, đặc biệt với h2/gRPC. |
| Distinct affinity keys | Bao nhiêu sessions/tenants được gán mỗi node? | Keys có lưu lượng bằng nhau. |
| Health/eligibility timeline | Node nào được phép nhận traffic lúc đó? | Một snapshot dashboard đại diện cả giờ. |
| p95/p99 latency | Có lỗi chậm hay retry tăng? | HTTP 200 nghĩa latency ổn. |

Với cùng route/zone/cluster và tập eligible ổn định:

\[
\text{SelectionShare}(B)=
\frac{\text{selection events tới B}}{\text{tổng selection events của pool}}.
\]

\[
\text{AttemptErrorRate}(B)=
\frac{\text{attempts lỗi ở B}}{\text{tổng attempts tới B}}.
\]

\[
\text{FinalUserErrorRate}=
\frac{\text{requests cuối không đạt tiêu chí}}{\text{tổng end-user requests}}.
\]

**Ba mẫu số khác nhau**. Nếu một request thử B lỗi rồi retry A thành công, nó tăng attempt failures B, nhưng không tăng final 5xx.

Một tỷ lệ chọn backend khác weights có thể do sticky, zone, membership, slow-start, outlier detection hoặc thuật toán least-request. Phải loại trừ những điều kiện đó trước khi quy LB sai.
## 9. Đọc upstream logs: biết backend nào thực sự được chọn

### 9.1. Log mẫu có cả retry

~~~json
{
  "ts": "2026-12-08T03:20:15Z",
  "request_id": "req-0217",
  "route": "GET /api/catalog",
  "pool": "catalog-v2",
  "backend_attempts": [
    {"addr": "10.20.0.12:8080", "status": 502, "reason": "upstream_reset"},
    {"addr": "10.20.0.11:8080", "status": 200, "reason": "retry_success"}
  ],
  "client_status": 200,
  "duration_ms": 183
}
~~~

Đây là **schema minh họa**, không phải định dạng mặc định của sản phẩm nào. Client nhận 200, nhưng backend B đã gây upstream attempt lỗi và latency tăng. Một request ID có thể tương ứng với **hai upstream attempts**.

### 9.2. Log fields nên có

| Trường | Mục đích |
| --- | --- |
| UTC timestamp và request/trace ID | Ghép tất cả các hop/attempts. |
| Host, path, method, auth/tenant group an toàn | Xác định route và cohort. |
| Target group/cluster, algorithm, policy version | Biết tập node và cấu hình đã áp. |
| Selected upstream address, server ID, zone, version | Biết backend nào thật sự nhận request. |
| Upstream status/response flags/reset reason | Phân biệt timeout, TCP reset, TLS, HTTP lỗi. |
| Retry/hedge count và attempt sequence | Không che node lỗi khi final request 200. |
| Upstream connect/header/response timings | Định vị chặng phát sinh latency. |
| Client status, HTTP version và gRPC status | Xác minh kết quả ứng dụng. |
| Health/ejection/drain event | Giải thích eligibility thay đổi. |
| Affinity hit/miss hoặc key group | Tìm stickiness/hot key mà không lộ secrets. |

Ở NGINX, những biến như `$request_id`, `$status`, `$upstream_addr`, `$upstream_status`, `$upstream_connect_time`, `$upstream_response_time` có thể hữu ích khi đã cấu hình. Trong một request retry nhiều upstream, một số giá trị có thể là **danh sách**. Envoy, HAProxy, cloud LB có cấu trúc fields/response flags khác nhau; đọc semantics của đúng sản phẩm/phiên bản, không coi ví dụ này là config có thể copy nguyên.

Không lấy `X-Forwarded-For` làm backend ID; đó là thông tin chuỗi client IP trong HTTP headers, và chỉ tin cậy khi được chuẩn hóa bởi proxy đáng tin. Không dựa vào header diagnostic mà client có thể tự giả mạo để kết luận target.

### 9.3. Kết luận từ logs phải có giới hạn

Nếu gateway log chọn B nhưng backend B không có request ID, có thể xảy ra TCP/TLS lỗi **trước khi ứng dụng nhận request**. Kiểm tra upstream connect error, route/NAT, TLS mTLS/SNI, backlog và packet capture. Không suy “B xử lý code trả lỗi” khi B chưa nhận HTTP.

Ngược lại, nếu backend B log đã trả response 200 nhưng gateway/client nhận 502, cần phân biệt upstream connection bị cắt sau header, invalid response framing, timeout hoặc lỗi ở proxy/đường về. Hai log “200” và “502” có thể cùng đúng ở hai điểm đo khác nhau.

## 10. Phân tích tỷ lệ lựa chọn có kiểm soát

### 10.1. Chia cửa sổ theo eligibility

Tỷ lệ 50/30/20 chỉ có ý nghĩa trong đoạn A/B/C đều eligible với weights đó, cùng route/zone/priority và cùng loại lựa chọn. Khi B bị outlier eject hoặc C đang slow-start, cần chia riêng những đoạn đó.

Ví dụ:

~~~text
10:00–10:05: A/B/C eligible, weights 5/3/2
10:05–10:15: B ejected, A/C eligible
10:15–10:20: B được đưa lại pool với policy phục hồi
~~~

Đây là timeline **giả định**, không phải một thuật toán cụ thể của mọi LB. Không lấy expected share ở 10:00 áp cho toàn khoảng 20 phút.

### 10.2. Mẫu nhỏ không đủ chứng minh ngẫu nhiên “sai”

Giả sử LB chọn độc lập với xác suất backend B bằng `p`. Trong `n` selections, số lần B được chọn có độ lệch chuẩn xấp xỉ:

\[
\sigma \approx \sqrt{np(1-p)}.
\]

Với `p=0{,}2` và `n=25`, kỳ vọng là 5, nhưng lệch vài lượt vẫn có thể hoàn toàn bình thường. Công thức **không áp máy móc** nếu các requests phụ thuộc nhau vì sticky key, connection reuse, algorithm RR có tính xác định, locality hoặc membership thay đổi.

Nếu có 100 requests từ **một session** với cookie gắn B, đây không phải 100 phép chọn độc lập. Cần phân tích **distinct sessions/keys** và request volume theo key, không chỉ tổng RPS.

### 10.3. Tỷ lệ lỗi theo backend và người dùng khác nhau

Dữ liệu giả định:

| Backend | Attempts | Attempts lỗi | Tỷ lệ lỗi attempt |
| --- | ---: | ---: | ---: |
| A | 520 | 3 | 0,58% |
| B | 330 | 90 | 27,27% |
| C | 210 | 4 | 1,90% |

Dù B có 27,27% lỗi attempts, gateway có thể retry GET sang A/C, làm final user 5xx thấp hơn nhiều. Cần báo **cả attempt errors, final errors, retry rate và p95/p99**. Không cộng retries như client requests mới; không dùng số final 5xx để tuyên bố B không có lỗi.

## 11. Công cụ client: xác định VIP, protocol và kết quả

### 11.1. DNS và remote peer của request thử

~~~bash
dig app.example.com A
dig app.example.com AAAA
dig app.example.com CNAME

# Route GET read-only do tổ chức cho phép, ví dụ minh họa.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'code=%{http_code} ver=%{http_version} remote=%{remote_ip}:%{remote_port} total=%{time_total}s\n' \
  https://app.example.com/api/catalog
printf 'curl_exit=%s\n' "$?"
~~~

`remote_ip` là remote peer của cURL, có thể là **VIP, CDN hoặc forward proxy**, không nhất thiết là backend. Một `dig` trên terminal không chứng minh ứng dụng/browser đã dùng cùng resolver hay DNS cache. Cần kết hợp gateway logs và request ID để biết upstream thực.

Lưu ý: cURL có thể có exit code 0 dù HTTP status 503 theo mặc định, nên phải kiểm tra cả `http_code`; HTTP code `000` cần thêm stderr/exit để biết lỗi trước khi nhận response.

### 11.2. Giữ hostname/SNI khi thử từng edge

~~~bash
curl --resolve app.example.com:443:192.0.2.40 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'code=%{http_code} remote=%{remote_ip}\n' \
  https://app.example.com/api/catalog

curl --resolve app.example.com:443:192.0.2.41 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'code=%{http_code} remote=%{remote_ip}\n' \
  https://app.example.com/api/catalog
~~~

`--resolve` ép IP của **client→edge** khi cURL kết nối trực tiếp, vẫn giữ URL hostname để SNI, TLS certificate verification và HTTP Host đúng. Nó **không** ép backend ở sau edge. Forward proxy có thể tự resolve origin, vì vậy xem `curl -v` và proxy logs, không tự bypass proxy bắt buộc.

### 11.3. HTTP/1.1, HTTP/2 và gRPC làm khác đơn vị chọn

~~~bash
curl --http1.1 --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null -w 'ver=%{http_version} code=%{http_code}\n' \
  https://app.example.com/api/catalog

curl --http2 --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null -w 'ver=%{http_version} code=%{http_code}\n' \
  https://app.example.com/api/catalog
~~~

`curl --http2` có thể fallback HTTP/1.1 tùy build/policy, nên xem `http_version`. Với L4, một HTTP/2/gRPC connection có thể giữ backend lâu; 100 process cURL mới không mô phỏng 100 RPCs qua một gRPC channel. HTTP/3 dùng QUIC/UDP và có cơ chế routing/connection ID riêng; không suy từ kết quả TCP/443.

## 12. Test từng backend, nhưng không làm khác request thật

### 12.1. Backend HTTP plain nội bộ

Giả sử LB→backend thực sự là HTTP plain port 8080. Từ máy chẩn đoán được phép trên cùng đoạn mạng với LB:

~~~bash
curl --http1.1 --retry 0 --connect-timeout 2 --max-time 10 \
  -H 'Host: app.example.com' \
  -sS -D - -o /dev/null \
  http://10.20.0.11:8080/api/catalog

curl --http1.1 --retry 0 --connect-timeout 2 --max-time 10 \
  -H 'Host: app.example.com' \
  -sS -D - -o /dev/null \
  http://10.20.0.12:8080/api/catalog

curl --http1.1 --retry 0 --connect-timeout 2 --max-time 10 \
  -H 'Host: app.example.com' \
  -sS -D - -o /dev/null \
  http://10.20.0.13:8080/api/catalog
~~~

Những lệnh chỉ áp dụng nếu backend đó thực sự phục vụ **HTTP plain ở port 8080**. Test sai protocol sẽ tạo lỗi giả. Nếu backend yêu cầu service mesh identity/mTLS hoặc source IP của gateway, phép thử trực tiếp từ laptop có thể không đại diện traffic thật.

### 12.2. Backend HTTPS giữ SNI và hostname gốc

Nếu backend B phục vụ TLS tại `10.20.0.12:8443` với hostname `app.example.com`:

~~~bash
curl --connect-to app.example.com:443:10.20.0.12:8443 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -D - -o /dev/null \
  -w 'code=%{http_code} remote=%{remote_ip}\n' \
  https://app.example.com/api/catalog
~~~

`--connect-to` đổi điểm TCP kết nối nhưng vẫn giữ URL hostname để TLS/HTTP dùng danh tính logic trong kết nối trực tiếp. Kiểm tra proxy/redirect và cURL version; không dùng `-k` bỏ kiểm tra certificate rồi tuyên bố backend khỏe. Nếu backend chỉ HTTP plain thì thử HTTPS sẽ fail đúng thiết kế.

### 12.3. So VIP với direct backend bằng cùng contract

Cần giữ ổn định method, path, Host/:authority, TLS SNI, auth/tenant, payload, source network và tải. Không tự gửi POST tạo đơn hàng/thanh toán trên production chỉ để test. Với route có side effects, dùng staging/test tenant và idempotency đã được ủy quyền; hoặc phân tích logs của requests thực có sẵn.

Nếu direct B pass nhưng qua VIP chọn B fail, xem gateway route, mTLS/upstream TLS, header rewrite, keep-alive, timeout, WAF và return path. **Không kết luận LB bug** chỉ vì hai phép thử đã vô tình đổi source IP hoặc protocol.

## 13. Thử session affinity bằng cookie trong lab

### 13.1. Giữ một cookie jar cho cùng phiên test

~~~bash
# Chỉ trên endpoint/test account được phép; jar có thể chứa session secrets.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -c sticky-test.cookies -b sticky-test.cookies \
  -o /dev/null -w 'code=%{http_code}\n' \
  https://app.example.com/api/catalog

curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -c sticky-test.cookies -b sticky-test.cookies \
  -o /dev/null -w 'code=%{http_code}\n' \
  https://app.example.com/api/catalog
~~~

cURL có thể tạo cookie jar khi dùng `-c`; đây là **mẫu lệnh cho lab**, không phải file được tạo trong bước viết bài. Giữ file và credentials theo chính sách, không commit hoặc gửi cookie giá trị thật vào ticket.

**Quan trọng:** hai lần `remote_ip` có thể đều là VIP. Chỉ gateway upstream logs/trace hoặc test-only backend marker đáng tin cậy mới chứng minh hai requests cùng chọn B.

### 13.2. So nhiều sessions độc lập

| Synthetic session | Mapping qua logs | Kết quả API | Cách hiểu |
| --- | --- | --- | --- |
| S1 | A, A, A | 200, 200, 200 | Affinity có thể hoạt động ở A. |
| S2 | B, B, B | 503, 503, 503 | Lỗi gắn B hoặc state/tenant của S2. |
| S3 | C, C, C | 200, 200, 200 | Đối chứng C. |
| S4, không có cookie | A, C, B | 200, 200, 503 | Cần xem no-sticky policy. |

Đây là **dữ liệu giả định**. Để chứng minh B lỗi, cần giữ cùng account role/test payload khi so node, không đánh đồng lỗi session S2 với backend B. Sau khi mapping được xác nhận, xem B app logs, version, dependency và route.

### 13.3. Source IP affinity phải đo IP mà LB thật nhìn thấy

Một nguồn IP dùng lại nhiều lần không kiểm tra fairness theo users. Với CGNAT, nhiều user có chung public IP và có thể cùng vào một node; một user chuyển Wi-Fi/4G có thể đổi backend. Dùng các nguồn thử nghiệm được phép và trusted metadata; không giả `X-Forwarded-For` để tác động distribution production.

## 14. HTTP/2, gRPC và connection draining

### 14.1. Connection lâu dài có thể làm lỗi dính theo người dùng

Một gRPC client giữ một HTTP/2 connection từ 09:00 tới B, gọi 900 RPCs trên channel đó. Một connection mới từ 09:15 có thể được L4 LB chọn A. 900 RPCs lỗi ở B không chứng minh LB **900 lần** chọn B: có thể nó chỉ chọn **một lần khi TCP được tạo**.

Cần ghi connection ID, open time, selected upstream, stream/RPC method, `grpc-status`, HTTP/2 protocol và retry. `grpc-status: 0` báo RPC thành công ở mức gRPC; HTTP/2 status 200 một mình chưa đủ.

### 14.2. Rút node và kết nối đã mở

Khi B unhealthy hoặc draining, new connections có thể không được chọn tới B, nhưng existing HTTP/2/gRPC streams còn hoạt động trong một khoảng, tùy policy. HTTP/2 `GOAWAY` và client reconnect logic có thể liên quan.

Nếu chỉ phiên cũ bị lỗi sau khi B bị rút, kiểm tra connection ID/timestamp và drain grace, không lập tức chỉnh cookie. Không kill tất cả in-flight requests vô điều kiện nếu có ghi dữ liệu hoặc streaming dài.

### 14.3. QUIC/HTTP/3 không giống TCP

QUIC trên UDP có connection IDs và có thể hỗ trợ migration khi địa chỉ IP thay đổi theo implementation. Một số LB có cơ chế affinity dựa QUIC connection ID; không mặc định source-IP hash cho TCP là quy tắc của HTTP/3. Cần protocol/version/transport telemetry riêng và chính sách LB cụ thể.

## 15. Đo cùng thời điểm để không bỏ qua ejection và retry

Ví dụ sự kiện giả định:

~~~text
10:00:00 A/B/C active, weights 5/3/2
10:01:10 Req R1 -> B -> 502, retry -> A -> 200
10:02:00 B attempt error rate tăng; probe vẫn healthy
10:05:00 Passive outlier policy eject B
10:05:10 New requests chỉ chọn A/C
10:10:00 B trial recovery, nhận một phần traffic
~~~

Lấy average share 10 phút mà không chia timeline sẽ đánh giá sai thuật toán. Retry có thể che lỗi B trong final status 200; ejection có thể làm B giảm share dù cấu hình weight giữ nguyên.

Với hedging, một client request có thể tạo hai attempts đồng thời; attempt thua bị cancel không tự chứng minh backend lỗi. Retry/hủy gRPC streams phải đối chiếu deadline, idempotency và application semantics.

## 16. Quan sát network và từng tầng khi backend bị lỗi

### 16.1. TCP path/return path

Nếu LB log chọn B nhưng connect timeout, capture từ proxy và B:

~~~bash
# Chỉ khi có quyền trên host/interface phù hợp.
sudo tcpdump -ni eth0 -tttt \
  'tcp and host 10.20.0.12 and port 8080'
~~~

Theo 5-tuple, timestamp, SYN/SYN-ACK/ACK, retransmission/RST. Nếu proxy phát SYN nhưng B không thấy, kiểm tra route/ACL/NAT đường đi; nếu B trả SYN-ACK nhưng proxy không nhận, kiểm tra đường về. Không quy backend process lỗi chỉ từ một capture một phía.

### 16.2. TLS/HTTP/gRPC errors không đồng nhất

- TCP OK, TLS fail tới B: xem SNI, SAN/certificate chain, client trust, mTLS, ALPN.
- TLS h2 OK nhưng gRPC UNAVAILABLE: xem `grpc-status`, method, backend handler, proxy upstream protocol/trailers.
- HTTP 403 chỉ tenant cụ thể: có thể authorization đúng thiết kế, không phải LB chọn sai.
- HTTP 502 do upstream invalid response khác HTTP 504 do gateway timeout, nhưng phải xem log thành phần **phát status**.
- HTTP 200 trong health path không chứng minh POST/gRPC streaming dùng DB/queue thành công.

PCAP TLS không giải mã thường không đọc plaintext HTTP request ID; cần gateway/backend logs và traces. Khi bắt buộc giải mã, chỉ dùng công cụ/keys được phép, hạn chế lộ secrets/payload.

### 16.3. SNAT thay đổi địa chỉ client ở backend

Backend có thể chỉ thấy proxy IP `10.20.0.5` hoặc SNAT IP, còn end-user IP ở trusted forward headers. Với source-IP affinity, xác định **LB hash trên địa chỉ nào ở chặng nào**. Không lấy một dòng backend TCP peer hoặc client-supplied `X-Forwarded-For` làm sự thật chung của cả hệ thống.
## 17. Tình huống A — Một backend lỗi, tỷ lệ lỗi gần 25%

**Bối cảnh giả định:** L7 LB có bốn backend A/B/C/D cùng weight, không sticky cho `GET /api/catalog`. Health `/healthz` của cả bốn trả 200 nhưng user nhận khoảng 25% HTTP 500.

| Backend | Requests được chọn | HTTP 200 | HTTP 500 |
| --- | ---: | ---: | ---: |
| A | 250 | 250 | 0 |
| B | 250 | 0 | 250 |
| C | 250 | 250 | 0 |
| D | 250 | 250 | 0 |
| **Tổng** | **1.000** | **750** | **250** |

**Phân tích:** với giả định không retry, app route lỗi 100% tại B và B nhận 25% selections thì tổng lỗi 25%. Nhưng thực tế sticky, retries và route mix có thể làm tỷ lệ khác. Cần kiểm tra gateway selected upstream theo request ID và B app logs.

**Hướng xử lý:** nếu B có config/secret/dependency sai, sửa B hoặc tạm loại/rollback B theo change process, đánh giá capacity A/C/D và draining. Không đổi DNS/RR chỉ để che lỗi B.

**Xác minh:** cùng traffic mix/tải, B phục vụ đúng API, error rate theo backend giảm; end-user errors, retries, p95 và health ổn định.

## 18. Tình huống B — Cookie stickiness giữ một nhóm user trên backend lỗi

**Bối cảnh giả định:** A/B/C healthy, sticky cookie hiệu lực 30 phút. Synthetic session S1 luôn có 503, S2 luôn 200.

~~~text
S1 -> affinity cookie C1 -> B
   req-301 -> B -> 503
   req-302 -> B -> 503
S2 -> affinity cookie C2 -> A
   req-401 -> A -> 200
   req-402 -> A -> 200
~~~

**Bằng chứng:** logs chứng minh mapping; cookie của mỗi session được lưu/trả đúng; cùng test method/payload/role trên A và B cho thấy B fail do DB config. Chỉ thấy S1 lỗi chưa đủ khẳng định B bug nếu S1 có dữ liệu/permission khác.

**Khắc phục:** sửa config B hoặc rút node theo phê duyệt, đánh giá việc remap session khi B không khỏe. Xóa cookie user chỉ có thể đổi node tạm thời, có thể làm mất session và không phải root fix. Không lưu giá trị cookie thật trong ticket công khai.

**Xác minh:** cả S1/S2 hoạt động và backend mapping/failover theo contract; người dùng không phải xóa cookie để tránh lỗi.

## 19. Tình huống C — CGNAT và source-IP hash tạo hotspot

**Bối cảnh giả định:** một nhà mạng có 8.000 users qua CGNAT, LB chỉ nhìn thấy vài source IP. Chính sách source-IP hash dồn phần lớn traffic tới C, làm C CPU 95%, queue dài, p99 và HTTP 503 tăng; A/B còn dư.

**Điều tra:** xác định source IP thật LB hash (không tin header tự khai), đếm distinct source keys và distinct sessions, RPS/active requests từng backend; đối chiếu locality/health/weights/version. Một hot key có thể dồn tải dù thuật toán hash chạy đúng.

**Hướng xử lý:** cân nhắc khóa affinity đã xác thực, kiến trúc shared session store/stateless hoặc thay chính sách phân phối theo yêu cầu. Không thay sang header không đáng tin hay tăng node mà không biết một key lớn vẫn vào cùng backend.

**Xác minh:** phân phối tải theo sessions/requests tốt hơn, hot user group không bị lỗi, session consistency và security không suy giảm.

## 20. Tình huống D — Một gRPC channel giữ backend B

**Bối cảnh giả định:** L4 LB chọn target khi tạo TCP connection. gRPC client mở một HTTP/2 channel lúc 09:00 tới B và gửi 900 RPCs, phần lớn báo `UNAVAILABLE`; channel mới lúc 09:15 vào A thì thành công.

~~~text
CH1 opened 09:00 -> B -> 900 RPCs (most UNAVAILABLE)
CH2 opened 09:15 -> A -> RPC success, grpc-status: 0
~~~

**Lập luận:** có thể chỉ **một L4 selection** cho CH1, không phải 900 selections tới B. Health TCP pass không kiểm tra gRPC method. Cần connection ID/open time, selected backend, HTTP/2 ALPN `h2` nếu TLS, trailers `grpc-status` và app logs.

**Khắc phục:** sửa method/dependency B, xem service-aware health, draining và client-side channel balancing nếu kiến trúc yêu cầu. Không đóng đột ngột mọi long-lived streams có tác dụng phụ.

**Xác minh:** RPC thật hoạt động qua B, channel reconnect và failover đúng chính sách, không có retry storm.

## 21. Tình huống E — Retry che backend B gặp lỗi cục bộ

**Bối cảnh giả định:** B có upstream TLS reset ở 40% attempts; gateway retry GET sang A/C. Final user 5xx chỉ 0,2% nhưng p95 tăng 180 ms và retry xảy ra trong 12% requests. Health B vẫn 200.

**Phân tích:** end-user 5xx thấp không có nghĩa B khỏe. Một request có thể thử B lỗi rồi A thành công; thống kê phải tách upstream attempts, retry reason và final outcome. Phân biệt canceled hedges với lỗi thật.

**Chẩn đoán:** gateway attempt logs, B TLS certificate/SNI/mTLS/ALPN, reset source và B resource metrics. Nếu chỉ B gặp lỗi certificate, đó là vấn đề endpoint B chứ không phải phân phối weight.

**Khắc phục:** sửa B, cân nhắc tạm eject theo policy có duyệt và capacity A/C. Không bật retry cho POST không idempotent ngoài hợp đồng.

**Xác minh:** upstream attempt error rate và retries giảm, p95/p99 phục hồi, TLS/HTTP/gRPC qua B pass.

## 22. Tình huống F — Trọng số lệch vì zone và slow-start

**Bối cảnh giả định:** weights A/B/C=5/3/2; trong một cửa sổ 15 phút C chỉ nhận 3%. Nhưng C mới deploy, đang warm-up, không eligible ở zone X và từng bị outlier eject.

**Phân tích:** weight 20% của C không là expected share của toàn cửa sổ có nhiều eligibility states. Cần chia theo thời gian C đăng ký, nhận health, slow-start, eject/recovery; zone, route, sticky, L4/L7 và retry.

**Hướng xử lý:** nếu sau warm-up C vẫn nhận ít bất thường trong **tập đủ điều kiện ổn định**, đọc counters/algorithm/config để tìm nguyên nhân. Không chỉnh weight để bù cho ejection đang hoạt động đúng.

**Xác minh:** per-zone/per-route selection share và application outcomes theo policy, không gây quá tải A/B.

## 23. Tình huống G — POST lỗi chỉ ở canary B

**Bối cảnh giả định:** B chạy version mới, GET `/healthz` và `/api/catalog` đều 200 nhưng POST `/api/order` trả 500; A/C thành công. Gateway request IDs cho thấy POST lỗi thực sự chọn B, B logs ghi DB write permission denied do service account thiếu quyền.

**Điều tra:** version, feature flags, secret/config, database ACL, app error path. GET/health không kiểm tra write dependency. Không gán lỗi cho RR khi nó chọn B đúng policy.

**Kiểm thử an toàn:** dùng sandbox/test tenant với idempotency/cleanup hoặc log requests thật có sẵn; không tạo đơn hàng production bằng token thực chỉ để tái hiện.

**Xử lý và xác minh:** sửa identity/permission hoặc rollback B có kiểm soát; B xử lý đúng test POST, user requests thành công và routing vẫn đúng.

## 24. Tình huống H — Backend bị rút nhưng session cũ vẫn gửi lỗi

**Bối cảnh giả định:** B bị đánh dấu unhealthy lúc 10:05, nhưng một số HTTP/2/gRPC clients vẫn báo lỗi từ B tới 10:08. New connection counters không còn chọn B.

**Giải thích:** existing TCP connections có thể vẫn gắn B trong connection draining hoặc chưa GOAWAY/reconnect; khác với sticky cookie cho request mới. Một số policy còn fail-open hoặc có stale state propagation.

**Bằng chứng:** connection ID được tạo trước 10:05, selected upstream của từng stream, health transitions, drain grace và backend logs. Không chỉ dựa vào screenshot dashboard.

**Khắc phục:** điều chỉnh graceful draining/readiness/channel lifecycle theo contract, hạn chế làm gián đoạn in-flight writes/streams; nếu có fail-open, đánh giá chính sách sản phẩm và tác động.

**Xác minh:** new connections không tới B khi B ineligible theo policy; session cũ hoàn tất hoặc reconnect hợp lệ, không mất state/truncated response vượt mức cho phép.
## 25. Những lỗi suy luận thường gặp

| Nhận định vội | Vì sao sai hoặc chưa đủ | Bằng chứng cần |
| --- | --- | --- |
| “Ba backend thì cứ ba request phải chia đều.” | Random/hash/least/weighted và L4 connection selection khác nhau. | Thuật toán và đơn vị lựa chọn. |
| “Weight 5/3/2 phải ra chính xác 50/30/20 trong một phút.” | Mẫu nhỏ, sticky, zone, slow-start, ejection. | Cửa sổ policy/membership ổn định. |
| “Remote IP của cURL là backend.” | Thường là VIP/CDN/forward proxy. | Gateway selected upstream theo request ID. |
| “100 gRPC RPCs nghĩa 100 LB selections.” | Có thể cùng HTTP/2 channel/TCP connection. | Connection ID và L4/L7 policy. |
| “Cookie sticky đảm bảo session state.” | Cookie chỉ hướng routing, không đồng bộ state. | Session store và failover test. |
| “Source IP đại diện một user.” | CGNAT/proxy gộp nhiều người dùng một IP. | Trusted source identity và distinct sessions. |
| “X-Forwarded-For ai gửi cũng đáng tin.” | Header có thể bị spoof nếu thiếu trusted proxy chain. | Proxy normalization và security policy. |
| “Health 200 nghĩa mọi method/route tốt.” | Probe thường không kiểm tra POST/DB/gRPC. | Per-route, per-backend app logs. |
| “User nhận 200 nghĩa upstream không lỗi.” | Retry có thể che attempts lỗi, tăng latency. | Upstream attempts, retry rate, p95/p99. |
| “Một session luôn lỗi chứng minh node B bug.” | Tenant/session có thể chứa dữ liệu khác. | Cùng payload/role trên các nodes. |
| “Backend unhealthy không còn bất kỳ request.” | Existing connections, draining, fail-open, stale config. | Connection ID/timeline và LB policy. |
| “Direct backend pass thì LB chắc chắn sai.” | Nguồn/Host/SNI/mTLS/headers khác đường thật. | So cùng request contract từng chặng. |
| “Đổi DNS hoặc xóa cookie là root fix.” | Có thể chỉ chuyển session khỏi node lỗi. | Sửa node/app và xác minh rộng. |
| “HTTP 200 chứng minh gRPC success.” | Cần grpc-status/trailers và result. | gRPC method logs. |
| “Một TCP timeout chứng minh app backend treo.” | Có thể route/ACL/NAT hoặc return path. | PCAP SYN/SYN-ACK hai phía. |
| “C nhận ít traffic chắc algorithm sai.” | Có thể C không eligible, priority khác. | Eligibility/weights theo thời điểm. |

## 26. Bài tập tự kiểm tra và đáp án

### Bài 1 — L4 lựa chọn theo kết nối

L4 round robin chọn backend theo TCP connection. Một HTTP/2 client gửi 100 requests trên cùng TCP connection. Có bắt buộc chia đều 100 requests không?

**Đáp án:** Không. L4 có thể đã gán một connection tới B; nhiều HTTP/2 streams dùng cùng peer. Cần đo số connections và selected backend, không đánh đồng request count.

### Bài 2 — Weighted distribution

A/B/C có weights 5/3/2, tất cả eligible, cùng zone, không sticky. Trong 1.000 selection events đồng nhất, tỷ lệ mục tiêu là gì?

**Đáp án:** A 50% (khoảng 500), B 30% (300), C 20% (200). Đây là tỷ lệ danh nghĩa, không bảo đảm chính xác từng cửa sổ rất ngắn.

### Bài 3 — Least connections

A có 20 TCP connections, B có 5, C có 8. Có thể khẳng định mọi request tiếp theo vào B?

**Đáp án:** Không. Còn eligibility, weights, locality, session affinity, concurrency và định nghĩa connections của sản phẩm; chỉ có thể kỳ vọng B được ưu tiên trong thuật toán thuần tại thời điểm phù hợp.

### Bài 4 — Cookie affinity

Session S1 luôn vào B và 503, S2 luôn vào A và 200. Đã đủ chứng minh B lỗi chưa?

**Đáp án:** Chưa. Phải so cùng method, role, tenant/test payload và xem gateway/app logs; session S1 có thể có dữ liệu riêng gây lỗi, khác backend config.

### Bài 5 — Source IP CGNAT

5.000 users sau một public CGNAT IP gặp hotspot khi LB hash theo source IP. Vì sao?

**Đáp án:** Nhiều user cùng khóa hash có thể vào một backend, dù các user độc lập. Phân tích source IP LB thật thấy và tải theo khóa; cân nhắc affinity khác có trust/security phù hợp.

### Bài 6 — Retry và mẫu số

Một request thử B bị 502, retry A thành 200. Đếm final user error và attempt error thế nào?

**Đáp án:** Theo HTTP final response, request thành công, nhưng có hai upstream attempts và một attempt lỗi tại B. Không coi đó là hai end-user requests.

### Bài 7 — Health GET, POST fail

B có `GET /healthz` 200 nhưng `POST /api/order` 500; A/C bình thường. Có nên đổi thuật toán RR ngay?

**Đáp án:** Không. Điều tra B app route, DB write access, version/secret và logs. Có thể tạm rút B khi incident theo quyền, nhưng root fix nằm ở nguyên nhân của B nếu được chứng minh.

### Bài 8 — Remote IP

cURL báo `remote_ip=203.0.113.80` còn backend pool có IP nội bộ. Đã biết backend nào xử lý request chưa?

**Đáp án:** Chưa. Remote IP có thể là VIP/CDN/proxy. Cần upstream address theo request ID hoặc backend trace.

### Bài 9 — Lấy mẫu nhỏ

Random LB dự kiến chọn B 20%, trong 10 requests không có B. Có đủ bằng chứng sai thuật toán?

**Đáp án:** Không. Mẫu quá nhỏ, và requests có thể phụ thuộc nhau qua cookie/connection; cần biết policy và đo trên tập lựa chọn/khóa độc lập phù hợp.

### Bài 10 — Backend unhealthy còn có request

B đã unhealthy nhưng vẫn ghi log requests. Có chắc LB đang bug?

**Đáp án:** Không. Existing connections/draining, fail-open, stale state hoặc bypass route có thể giải thích; cần đúng thời điểm, ID và policy.

### Bài 11 — gRPC channel

Channel CH1 tới B được mở trước khi B bị rút, nhưng một số RPC vẫn gặp lỗi tại B sau đó. Giải thích nào hợp lý?

**Đáp án:** Connection L4/HTTP2 cũ còn trong quá trình draining hoặc chưa reconnect. Đo connection ID, GOAWAY, upstream và client reconnect.

### Bài 12 — Zone locality

C có weight 20% toàn pool nhưng không eligible ở zone X. Có phải C nhận 20% traffic zone X?

**Đáp án:** Không. Phải tính expected share theo eligible targets của từng zone/route, không pool toàn cầu.

### Bài 13 — Consistent hashing

Thêm backend D có làm mọi session keys giữ nguyên node cũ không?

**Đáp án:** Không. Thuật toán consistent/rendezvous hash nhằm giảm remapping, nhưng vẫn chuyển một phần keys. Cần kế hoạch state/cache migration.

### Bài 14 — Error rate khác nhau

B có 50 lỗi trong 100 attempts, nhưng chỉ 2 client requests cuối fail do retry. Báo cáo sao cho đúng?

**Đáp án:** Attempt error rate của B = 50%. Final user error rate = 2 chia **tổng số client requests**, không chia 100 attempts nếu đó không phải mẫu số user requests.

### Bài 15 — Direct test khác VIP

Direct B trả 200, qua VIP được chọn B trả 502. Có thể khẳng định LB bug?

**Đáp án:** Chưa. So source, Host/SNI, mTLS, auth, headers, protocol và timeout; lỗi có thể trên chặng proxy→B nhưng không phải thuật toán phân phối.

### Bài 16 — X-Forwarded-For giả mạo

Có an toàn hash dựa trên `X-Forwarded-For` do client gửi mà không kiểm tra trusted proxy?

**Đáp án:** Không. Header có thể bị spoof, ảnh hưởng routing và bảo mật. Chỉ dùng giá trị đã chuẩn hóa qua chuỗi proxy tin cậy.

### Bài 17 — Bị eject giữa cửa sổ

B bị outlier eject 10 phút rồi quay lại slow-start. Có đúng lấy traffic share cả giờ so với weight tĩnh không?

**Đáp án:** Không. Chia thành các khoảng eligibility/weights ổn định, cùng route/zone; xét sticky/retry.

### Bài 18 — gRPC Health khác method thật

B trả gRPC Health/Check SERVING nhưng method Order/Create báo UNAVAILABLE. Có mâu thuẫn?

**Đáp án:** Không. Health API đo một hợp đồng khác; cần log method, dependency, deadline, stream và `grpc-status` của RPC thực.

## 27. Mẫu biên bản điều tra

~~~text
INCIDENT:
Ticket, UTC timestamp, cửa sổ và mức tải:
URL/hostname, source network, method/path, HTTP/gRPC status:
Client remote VIP/proxy, DNS A/AAAA, TLS SNI/ALPN:
Request/trace ID và nhóm client/session (không lộ token):

LB/ROUTE:
Product/version, tầng L4 hoặc L7, target group/cluster:
Algorithm, weights, priority/locality/zone, config version:
Eligible backend set và membership timeline:
Cookie/source-IP/hash affinity, TTL/remap policy:
Slow-start, active health/passive ejection, drain/fail-open:
HTTP2/gRPC/QUIC connection reuse, retry/hedge policy:
Selected upstream(s) theo request ID, attempt sequence:

SỐ LIỆU:
Requests theo route/tenant/zone/version:
Selection events / upstream attempts per backend:
Attempt failures vs final client failures:
Expected distribution theo đúng eligibility và thời điểm:
Distinct session keys và tải trên mỗi key nếu có/được phép:
p50/p95/p99, CPU/FD/DB pool, active requests:

BACKEND:
Bản deploy/config/secret và dependency theo node:
Per-node app route results cùng method/Host/SNI/role:
TCP SYN/SYN-ACK, path/return path, NAT nếu liên quan:
TLS/mTLS, HTTP headers, gRPC status/trailers:
Gateway vs backend logs ghép request ID:
Per-backend direct test và khác biệt với đường VIP:

KẾT LUẬN / CHANGE:
Lớp đầu tiên thất bại có chứng cứ:
Nguyên nhân được chứng minh; phần chưa có dữ liệu:
Mitigation vs root fix, năng lực còn lại, rollback:
Kết quả sau sửa theo cùng source/session/route/tải:
Health, distribution, retries, latency, business result:
Theo dõi đủ giờ cao điểm và chu kỳ lỗi:
~~~

**Mẫu kết luận có chứng cứ:** “Trong 10:00–10:20 UTC, LB L7 phân phối theo chính sách, nhưng backend B có 82/310 upstream attempts lỗi 502, A/C dưới 1%. Gateway và B logs theo cùng request ID cho thấy worker B bị restart khi vượt giới hạn bộ nhớ. Cookie affinity làm một nhóm session liên tục tới B; retry che nhiều lỗi khỏi final HTTP status. Chưa có bằng chứng thuật toán chia sai. Cần sửa memory/process lifecycle ở B, kiểm tra session failover và theo dõi attempt error/p95 sau xử lý.”

## 28. Checklist nghiệm thu

- [ ] Xác nhận đúng URL/route/target group/VIP, source network và HTTP/gRPC protocol.
- [ ] Phân biệt L4 selection theo connection và L7 selection theo request/stream; xét HTTP/2/gRPC/QUIC reuse.
- [ ] Ghi algorithm, weights, locality/priority, eligible backends và thời gian membership thay đổi.
- [ ] Xác nhận cookie/source-IP/hash key, TTL, stickiness remapping, không log secrets.
- [ ] Không tin forwarded IP do client tự khai nếu chưa có trusted proxy normalization.
- [ ] Ghép request ID với backend thực và mọi upstream attempts/retries, không suy từ cURL remote IP.
- [ ] Đếm selection share, attempt error rate, final user error rate bằng mẫu số riêng.
- [ ] Chia số liệu theo route/method, tenant/session, source/zone, version/canary và thời gian.
- [ ] Health checker và app route đã được đối chiếu; health 200 không chứng minh POST/gRPC hoạt động.
- [ ] Có bằng chứng backend lỗi cụ thể từ logs/config/dependency/resource hoặc tuyến tới backend.
- [ ] Per-backend và VIP tests giữ Host/SNI/auth/role/payload/nguồn tương đương, không tạo side effects ngoài quyền.
- [ ] Khi cần, đã kiểm tra TCP SYN/SYN-ACK, đường về, NAT, TLS/mTLS và HTTP/gRPC ở đúng chặng.
- [ ] Xét retries, hedging, ejection, draining, fail-open, connection reuse trước khi thay thuật toán.
- [ ] Thay đổi có canary, rollback và đánh giá năng lực các node còn lại cùng session consistency.
- [ ] Post-change xác minh app success, error rate, p95/p99, retry và distribution ở cửa sổ đủ dài.
- [ ] Báo cáo ghi rõ bằng chứng, phần chưa chắc chắn và kết luận không dựa trên phỏng đoán.

**Nguyên tắc cốt lõi:** **Thuật toán phân phối chọn backend theo một đơn vị và tập eligible nhất định; affinity giữ các request liên quan trên một backend; lỗi cục bộ chỉ ảnh hưởng những requests/attempts thực sự đi qua route hoặc node có vấn đề.** Muốn tìm đúng nguyên nhân phải đối chiếu **algorithm, eligibility, affinity key, connection/request semantics, upstream attempts và kết quả ứng dụng** trên cùng timeline. Khi đó mới quyết định sửa backend, route, session policy, health hay trọng số bằng bằng chứng thay vì phỏng đoán.
