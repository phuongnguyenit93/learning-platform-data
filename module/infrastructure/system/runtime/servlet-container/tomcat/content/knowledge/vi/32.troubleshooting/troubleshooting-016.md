# Lập báo cáo nguyên nhân gốc và xác minh biện pháp sửa

Sau một sự cố Apache Tomcat, việc khởi động lại service và thấy HTTP 200 trở lại chỉ chứng minh hệ thống đã phục hồi ở thời điểm kiểm tra. Nó **không chứng minh đã tìm đúng nguyên nhân**, không chứng minh biện pháp sửa có hiệu quả lâu dài và cũng không trả lời vì sao giám sát, quy trình triển khai hoặc thiết kế hệ thống không ngăn được sự cố. Nếu chỉ ghi “Tomcat bị treo, restart là hết”, cùng lỗi có thể lặp lại khi tải tăng, node khác được rollout hoặc JDK/config thay đổi.

**Root Cause Analysis (RCA)** là quá trình tái dựng sự kiện từ bằng chứng, xác định điều kiện và cơ chế gây tác động, đánh giá các yếu tố góp phần, sau đó đề xuất biện pháp có thể kiểm chứng. Trong môi trường Tomcat, RCA có thể liên quan đến JVM/GC, Connector/Executor, classloader, WAR deployment, session, JNDI/DataSource, TLS, file permissions, database, reverse proxy, container orchestration hoặc pipeline logging. Báo cáo tốt phải nối được **triệu chứng → timeline → bằng chứng → cơ chế lỗi → tác động → hành động khắc phục → tiêu chí xác minh**.

Bài học thuộc chương **Chẩn đoán sự cố** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Module đào sâu kiến trúc và vận hành Apache Tomcat như servlet container cho ứng dụng web Java, từ connector, vòng đời servlet, classloader và triển khai WAR đến session/JNDI, TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Bài này hướng dẫn lập RCA có thể dùng trong post-incident review, change review và kiểm soát tái diễn.

**Một báo cáo RCA không phải bản tường thuật ai đã thao tác gì để quy lỗi.** Mục tiêu là giải thích hệ thống đã thất bại theo cơ chế nào, vì sao các lớp phòng vệ không chặn hoặc giảm tác động, và tổ chức sẽ thay đổi điều gì để giảm xác suất/tác động tái diễn. Báo cáo cần trung thực về mức độ chắc chắn; không biến giả thuyết chưa kiểm chứng thành “root cause”.

## 1. RCA bắt đầu từ một câu hỏi có thể kiểm chứng

Một mô tả như “Tomcat chậm” quá rộng để làm RCA. Cần chuyển thành một **sự kiện có ranh giới thời gian, thành phần, người dùng và tín hiệu**:

> Từ 09:12 đến 09:34 UTC ngày 28/11, 3 trong 8 Tomcat instances của dịch vụ checkout tăng HTTP p99 từ 350 ms lên 8,2 s; tỷ lệ 5xx tăng từ 0,2% lên 14%. Access logs và thread dumps cho thấy nhiều request worker chờ lấy connection từ HikariCP; pool đạt 30/30 và pending connections tăng. Các instances còn lại vẫn phục vụ bình thường.

Đây là ví dụ giả lập. Nó xác định được:

- **Khi nào:** khoảng thời gian có tác động.
- **Ở đâu:** dịch vụ, số instance, lớp Tomcat/application.
- **Điều gì xảy ra:** latency và error rate thay đổi định lượng.
- **Ai bị ảnh hưởng:** requests checkout và phạm vi người dùng.
- **Bằng chứng ban đầu:** thread state và pool metrics.

### Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Ví dụ Tomcat |
|---|---|---|
| **Symptom (triệu chứng)** | Điều người dùng/monitor quan sát được | HTTP 503, timeout, login loop |
| **Failure mode (dạng hỏng)** | Cách thành phần biểu hiện khi lỗi | Connector hết worker threads |
| **Trigger (tác nhân kích hoạt)** | Sự kiện làm điều kiện tiềm ẩn bộc lộ | Một report query chạy đồng thời sau deploy |
| **Root cause (nguyên nhân gốc)** | Cơ chế/điều kiện nền có thể giải thích sự cố và có thể tác động | Query không có timeout giữ connection lâu; pool không có headroom dưới concurrency thực |
| **Contributing factor (yếu tố góp phần)** | Làm tăng xác suất, phạm vi hoặc thời gian phục hồi | Readiness không phản ánh pool saturation; alert trễ |
| **Detection gap (khoảng trống phát hiện)** | Lý do không nhận ra sớm hoặc không đủ thông tin | Không có pending connection metric hoặc trace DB wait |
| **Recovery action (hành động phục hồi)** | Giảm tác động ngay lúc xảy ra | Drain một instance, dừng job gây tải |
| **Corrective action (biện pháp sửa)** | Thay đổi để xử lý cơ chế lỗi | Tối ưu query, timeout, concurrency limit, pool sizing có tính toán |

Restart Tomcat là **recovery action**, không tự nó là root cause hay corrective action.

## 2. Phạm vi RCA: từ incident tới hệ thống

RCA nên xác định rõ cái gì đang được phân tích:

1. **Incident:** một lần gián đoạn cụ thể, có thời gian bắt đầu/kết thúc.
2. **Recurring problem:** một nhóm incident có cùng failure mode hoặc cơ chế chung.
3. **Change-related failure:** sự cố có liên hệ tới một release/config/infra change.
4. **Capacity/performance degradation:** dịch vụ chưa down nhưng SLO bị vi phạm.
5. **Security/data integrity incident:** truy cập trái phép, mất dữ liệu, state sai hoặc secret bị lộ.

Không gộp nhiều incident chỉ vì tất cả đều trả HTTP 502. 502 có thể do Connector không LISTEN, upstream reset, proxy timeout, DNS, TLS hoặc một Context chưa ready. Nếu các cơ chế khác nhau, cần các RCA riêng hoặc một problem review có các nhánh nguyên nhân được chứng minh.

### Khi nào cần một RCA chính thức?

| Tình huống | Mức phân tích phù hợp |
|---|---|
| Một node restart ngắn, không có user impact, tự hồi phục | Ghi event/mini-review và theo dõi pattern |
| Vi phạm SLO, nhiều users, mất giao dịch hoặc downtime | RCA chính thức có timeline, impact, actions |
| Sự cố lặp lại dù đã “restart là hết” | Problem investigation theo nhóm incidents |
| Mất dữ liệu, security/privacy, nghi compromise | Quy trình incident/security RCA và evidence preservation |
| Thay đổi lớn có rollback, ảnh hưởng nhiều dịch vụ | Change review kết hợp RCA nếu có failure |

Quy định nội bộ/khách hàng có thể yêu cầu RCA ngay cả khi tác động nhỏ. Tuân thủ thời hạn báo cáo, retention, legal hold và quy trình bảo mật của tổ chức.

## 3. Cấu trúc của một báo cáo RCA có thể review

Một báo cáo đầy đủ thường gồm các phần sau:

| Phần | Câu hỏi cần trả lời | Bằng chứng đầu ra |
|---|---|---|
| Executive summary | Chuyện gì xảy ra, tác động và trạng thái hiện tại? | 3–6 câu ngắn, không suy đoán |
| Incident metadata | Incident ID, owner, dịch vụ, version, thời gian, severity | Nguồn incident/change |
| Impact | Ai/cái gì bị ảnh hưởng, bao lâu, dữ liệu có mất không? | SLO, request/business counts |
| Timeline | Các mốc phát hiện, thay đổi, lỗi, mitigation, recovery | UTC timestamps + source |
| Detection/response | Phát hiện thế nào, response có hiệu quả không? | Alerts, acknowledgements, actions |
| Technical analysis | Cơ chế failure và chuỗi nhân quả? | Logs, metrics, traces, dumps, config |
| Root cause | Điều kiện nền và bằng chứng chứng minh? | Hypothesis → test → conclusion |
| Contributing factors | Điều gì làm lỗi lan rộng/kéo dài? | Control gaps, topology |
| Resolution | Điều gì đã được làm để phục hồi? | Change record, verification |
| Corrective actions | Làm gì để giảm tái diễn, ai sở hữu, hạn nào? | Action tracker |
| Validation | Tiêu chí PASS/FAIL, test và thời gian quan sát? | Test/monitoring evidence |
| Lessons learned | Cơ chế phòng vệ/quy trình cần cải thiện? | Review findings |

Một RCA có thể có phụ lục chứa stack traces, graphs, config diffs và queries đã redact. **Không nhúng credentials, session IDs, access tokens, private keys hoặc dữ liệu cá nhân** vào báo cáo.

## 4. Xác định incident window và impact window

Hai mốc này không nhất thiết trùng:

- **Incident window:** từ lúc hệ thống bắt đầu có bất thường tới lúc sự cố được đóng/ổn định.
- **Impact window:** thời gian người dùng hoặc nghiệp vụ thực sự chịu ảnh hưởng.

Ví dụ: Tomcat restart lúc 09:10, readiness phục hồi 09:12, nhưng một số requests đã fail từ 09:08 do DB connection pool cạn. Incident window có thể bắt đầu 09:08 chứ không phải lúc restart.

### Xác định thời gian bằng nhiều nguồn

| Nguồn | Dùng để xác định | Sai lệch cần chú ý |
|---|---|---|
| LB/Ingress access logs | Request đầu tiên lỗi, traffic phục hồi | UTC/timezone, buffering, retry |
| Tomcat access logs | Status/duration theo backend | %D unit thay theo Tomcat version |
| Catalina/JULI logs | Lifecycle, Connector, Context events | Log rotation, async handler, clock skew |
| Application logs | Exception, business failure | Queue delay, multiline parse |
| Prometheus/metrics | Error rate, p95/p99, threads, pools | Scrape interval, counter reset |
| Tracing | Downstream latency, DB spans | Sampling và missing spans |
| Kubernetes/systemd | Restart, OOM, node/Pod events | Event retention, time precision |
| Change/CI/CD history | Deploy/config/secret rotation | Pipeline timestamp khác lúc thực thi |
| Support/customer reports | Impact thực tế và UX | Report trễ, sample bias |

Chuẩn hóa timeline về **UTC**, lưu timezone gốc nếu cần. Nếu clocks lệch giữa node/proxy/database, ghi sai lệch đã biết và không sắp thứ tự event dựa trên millisecond timestamp tuyệt đối một cách mù quáng.

### Không chọn start time theo alert đầu tiên

Alert có thể firing trễ vì evaluation window, scrape interval hoặc threshold. Cần tìm dữ liệu đầu tiên cho thấy SLI bắt đầu lệch, ví dụ 5xx tăng hoặc request latency vượt SLO. Alert time là một mốc trong timeline, không mặc định là lúc incident bắt đầu.

## 5. Đo tác động: kỹ thuật và nghiệp vụ

RCA cần trả lời **người dùng mất gì**, không chỉ JVM có bao nhiêu thread:

| Chiều tác động | Chỉ số ví dụ |
|---|---|
| Availability | % requests thành công, phút vi phạm SLO, số backend unavailable |
| Latency | p50/p95/p99 theo endpoint, số requests timeout |
| Throughput | RPS trước/trong/sau, queue backlog |
| User impact | Số users/sessions/tenants bị ảnh hưởng, login failures |
| Business impact | Số checkout fail, đơn tạo trùng, giao dịch pending |
| Data integrity | Bản ghi thiếu/sai/duplicate, RPO, phục hồi dữ liệu |
| Security/privacy | Loại dữ liệu bị lộ, phạm vi truy cập, key rotation |
| Operational cost | On-call time, recovery duration, compute/storage cost |

### Ví dụ tính error rate

Giả sử trong impact window có 120.000 requests, trong đó 16.800 requests trả 5xx hoặc timeout theo định nghĩa SLI:

\[
\text{Error rate}=\frac{16.800}{120.000}\times100=14\%
\]

Nếu chỉ có 9.000 HTTP 5xx trong access logs, cần kiểm tra thêm client-side timeouts, LB failures và requests không tới Tomcat. **Mẫu số phải có cùng scope với tử số**; không cộng proxy retry và backend attempt thành số user requests mà không phân biệt.

### Phân biệt attempt và logical request

Một logical request từ client có thể tạo nhiều attempts do retry ở browser, gateway, service mesh hoặc client SDK. RCA nên báo cáo rõ:

- User-visible requests/logical operations.
- Backend attempts/connector requests.
- Retry count và retry origin.
- Business transactions đã commit thành công.

Nếu Tomcat trả response timeout sau khi DB đã commit order, “request failed” không đồng nghĩa “order chưa tạo”. Kiểm tra authoritative business store và idempotency key trước khi kết luận data loss/duplicate.

## 6. Bảo toàn bằng chứng và quản lý dữ liệu nhạy cảm

Trước khi cleanup, restart hoặc rotate:

- Lưu logs theo incident window từ LB, Tomcat, application, JVM, DB, OS/container.
- Lưu metric snapshots/dashboards và trace samples có liên quan.
- Ghi release/image digest, JDK/Tomcat versions, config revision, deployment history.
- Thu thread dump/JFR/heap dump chỉ khi có lý do, quyền và storage bảo mật.
- Ghi lại lệnh/queries đã chạy, actor/role và thời điểm.
- Giữ bản config trước/sau và hash artifacts.

### Bằng chứng không đồng nghĩa copy mọi dữ liệu

Heap dump, thread dump, access logs và session stores có thể chứa:

- HTTP Authorization headers, cookies, JSESSIONID.
- User/tenant IDs, email, request bodies.
- Database URLs, usernames, tokens và secret values.
- Query parameters, signed URLs, payment metadata.
- Nội dung session và object graphs.

Chỉ thu phần tối thiểu cần thiết; lưu trong nơi hạn chế quyền, mã hóa, retention và audit phù hợp. Redact trước khi đưa vào ticket hoặc chia sẻ ngoài nhóm được phép. Nếu cần giữ forensic evidence, theo quy trình security/legal hold.

### Integrity và chain of custody

Đối với sự cố có yêu cầu audit/security, ghi:

- Nguồn file/event, node/pod/container ID, timestamp và cách thu.
- Người thu, thời điểm thu, công cụ/command/version.
- SHA-256 hash của artifact snapshot khi phù hợp.
- Nơi lưu, ACL và mọi lần sao chép/chuyển giao.

Không chỉnh sửa file log gốc để làm sạch dữ liệu. Tạo bản copy đã redact cho phân tích và giữ bản gốc theo chính sách bảo mật/retention.

## 7. Xây dựng timeline sự kiện có thể tái dựng

Timeline là xương sống của RCA. Mỗi mốc nên chứa **thời gian UTC, sự kiện, nguồn, độ tin cậy và tác động**:

| UTC | Sự kiện | Nguồn | Mức chắc chắn |
|---|---|---|---|
| 08:55:00 | Release R2 bắt đầu trên 2/8 nodes | CI/CD deployment event | Cao |
| 09:03:14 | Job export báo cáo bắt đầu, concurrency tăng | Scheduler/application log | Cao |
| 09:08:20 | DB pool active đạt 30/30, pending tăng | Micrometer/Hikari metrics | Cao |
| 09:09:10 | HTTP p99 vượt 2 s | Prometheus | Cao |
| 09:10:02 | Alert checkout latency firing | Alert manager | Cao |
| 09:12:40 | On-call drain node A và dừng job | Change/command audit | Cao |
| 09:16:00 | Pool pending giảm, p99 phục hồi | Metrics | Cao |
| 09:34:00 | Error budget burn trở về baseline | SLO dashboard | Trung bình/Cao |

Đây là timeline giả lập. Trong thực tế, các mốc có thể có khoảng sai số do scrape intervals, queueing và clock skew. Nếu không chắc event xảy ra đúng 09:03:14, ghi `~09:03 UTC` hoặc một time range thay vì tạo độ chính xác giả.

### Quy tắc lập timeline

1. Bắt đầu từ **dữ liệu máy** có timestamp, sau đó thêm các hành động con người.
2. Giữ event gốc và link/ref tới nguồn; không chỉ copy một đoạn log vào spreadsheet.
3. Ghi mốc bắt đầu/kết thúc deploy, drain, restart, failover và config changes.
4. Ghi cả sự kiện không xảy ra nhưng lẽ ra phải xảy ra, ví dụ không có readiness transition.
5. Phân biệt timestamp event với timestamp collector nhận.
6. Gắn độ tin cậy hoặc chú thích khi các nguồn mâu thuẫn.
7. Đưa mốc business impact vào timeline, không chỉ lifecycle Tomcat.

### Phân biệt tương quan thời gian với quan hệ nhân quả

Việc deploy R2 xảy ra trước HTTP 500 **không tự chứng minh deploy gây lỗi**. Có thể DB đã chậm trước đó, một scheduled job trùng thời điểm hoặc một network partition độc lập. Để xác định causal link, cần chứng minh:

- R2 thay đổi một behavior/config cụ thể liên quan failure.
- Failure xuất hiện ở instances/version chịu thay đổi và không/ít xuất hiện ở control group phù hợp.
- Có một cơ chế kỹ thuật giải thích đường đi từ change đến symptom.
- Rollback/fix hoặc reproduction có kết quả dự đoán được, nếu thử nghiệm an toàn.

Nếu không có đủ bằng chứng, ghi “sự cố bắt đầu sau rollout; quan hệ nhân quả chưa được chứng minh” và tiếp tục điều tra.

## 8. Tạo causal graph thay vì chỉ liệt kê các lỗi

Một RCA nên diễn tả **chuỗi điều kiện và tác động**:

~~~mermaid
flowchart TD
    A["Scheduled export chạy đồng thời trên nhiều nodes"] --> B["DB query giữ connection lâu"]
    B --> C["Hikari pool đạt 30/30"]
    C --> D["Tomcat request threads chờ connection"]
    D --> E["Busy threads tăng, queue/latency tăng"]
    E --> F["HTTP timeout và 5xx"]
    G["Readiness chỉ kiểm tra Spring context"] --> H["Node vẫn được LB route dù pool bão hòa"]
    H --> F
    I["Không có alert pending DB connections"] --> J["Phát hiện muộn"]
    J --> K["Impact window kéo dài"]
    F --> K
~~~

Đây là ví dụ giả lập. Graph tách:

- **Initiating event:** scheduler/export workload tăng.
- **Technical mechanism:** query giữ connection và worker threads.
- **Service failure:** latency/5xx.
- **Control gap:** readiness/alerts không nhận diện overload.
- **Impact amplifier:** phát hiện/mitigation muộn.

Không phải mọi node trong graph đều là “root cause”. Một RCA có thể có **nhiều nguyên nhân gốc** ở các lớp khác nhau (ví dụ query thiếu timeout và concurrency không giới hạn), hoặc một nguyên nhân chính với nhiều contributing factors.

### Phân biệt root cause và contributing factor

Hãy hỏi: nếu bỏ yếu tố này đi nhưng giữ các yếu tố khác, sự cố có còn xảy ra hoặc tác động còn nghiêm trọng không?

| Yếu tố | Vai trò có thể | Cách kiểm chứng |
|---|---|---|
| Query không có timeout và scan lớn | Cơ chế giữ connection | Query plan, DB wait, reproduction |
| Pool max 30 | Giới hạn capacity | Load test với concurrency và connection hold time |
| Scheduler chạy đồng thời ở mọi node | Trigger/concurrency amplifier | Scheduler logs, cluster lock config |
| Readiness không kiểm tra overload | Detection/traffic control gap | Health group config, probe output |
| Alert chỉ theo 5xx 10 phút | Detection delay | Alert rules và firing history |
| On-call restart toàn cluster | Recovery decision làm tăng blast radius | Command audit, node restart timeline |

Nếu chỉ ghi “thiếu monitoring” mà không mô tả metric nào thiếu, ngưỡng nào cần thiết và quyết định vận hành nào thay đổi, action đó không thể xác minh.

## 9. Dùng 5 Whys có giới hạn và dựa trên bằng chứng

5 Whys giúp đi từ triệu chứng tới điều kiện nền bằng cách hỏi “vì sao?” nhiều lần. **Không bắt buộc đúng năm câu**; dừng khi tìm được cơ chế có thể kiểm tra và có hành động hệ thống cụ thể. Không ép một chuỗi tuyến tính nếu thực tế có nhiều nhánh.

### Ví dụ: HTTP 503 do Tomcat worker saturation

| Vì sao? | Trả lời dựa trên bằng chứng |
|---|---|
| 1. Vì sao người dùng nhận 503/timeout? | Các Tomcat workers không xử lý request trong deadline; LB đánh backend unhealthy/timeout. |
| 2. Vì sao workers không xử lý kịp? | Thread dumps cho thấy nhiều threads chờ connection từ DB pool. |
| 3. Vì sao DB pool bị giữ hết? | Query export dài và được chạy đồng thời trên nhiều nodes; connection hold time tăng mạnh. |
| 4. Vì sao workload này có thể chạy đồng thời không giới hạn? | Scheduler không có cluster-wide single-owner/lease hoặc concurrency cap. |
| 5. Vì sao rollout/load test không phát hiện? | Test không mô phỏng số nodes và scheduled workload đồng thời; không có alert pending connections/connection acquisition time. |

Kết luận không nên là “developer quên tối ưu SQL”. Các nguyên nhân có thể gồm:

- Job không có concurrency guard toàn cụm.
- Query thiếu index/timeout hoặc batch strategy phù hợp.
- Capacity test không phản ánh production topology.
- Observability không theo dõi pool wait/threads blocking.

Các nhánh phải được kiểm chứng riêng bằng DB query plan, scheduler configuration, pool metrics và test tái hiện.

### Các câu hỏi phản biện

- Nếu query nhanh hơn nhưng scheduler vẫn chạy đồng thời, lỗi có thể tái diễn không?
- Nếu pool tăng từ 30 lên 60 nhưng DB max connections không đổi, hậu quả gì?
- Nếu readiness chuyển 503 khi pool đầy, các node khác có đủ capacity không?
- Nếu restart Tomcat, job có tự chạy lại và tạo cùng overload không?
- Nếu có distributed lock nhưng lock lease hết hạn khi job đang chạy, có thể có hai owner không?

5 Whys hữu ích khi mỗi câu có evidence. Nếu chuỗi đi tới “vì con người không chú ý”, dừng lại và hỏi hệ thống/quy trình đã khiến lỗi dễ xảy ra hoặc khó phát hiện thế nào.

## 10. Fault tree và kiểm tra các giả thuyết cạnh tranh

Với lỗi “Tomcat không phục vụ HTTP”, có nhiều nhánh:

~~~mermaid
flowchart TD
    T["Backend không phục vụ request"] --> P["Process/JVM không chạy"]
    T --> C["Connector không LISTEN/accept"]
    T --> W["Context/WAR không ready"]
    T --> N["Network/proxy không tới được backend"]
    P --> P1["Java path/VM flags/memory"]
    P --> P2["Catalina bootstrap/XML"]
    C --> C1["Port conflict/bind address"]
    C --> C2["TLS keystore/AJP/Executor"]
    W --> W1["Servlet API/classloader"]
    W --> W2["JNDI/DB/config/permissions"]
    N --> N1["Firewall/DNS/route"]
    N --> N2["LB health/Host/SNI"]
~~~

Một RCA không nên chọn nhánh đầu tiên khớp triệu chứng. Tạo **bảng giả thuyết** và đặt phép thử có thể phân biệt:

| Giả thuyết | Bằng chứng ủng hộ | Bằng chứng phản bác | Phép thử tiếp theo |
|---|---|---|---|
| JVM crash do OOM | Exit 137/OOMKilled, cgroup event | Process không restart, memory thấp trong impact window | Đối chiếu cgroup/GC logs và node events |
| Connector hết threads | Busy threads sát max, request queue tăng | Connector có headroom, latency chủ yếu ở proxy | Thread dump, JMX/metrics, direct backend test |
| DB pool exhaustion | Active=max, pending tăng, stack chờ connection | DB pool có idle và acquire time thấp | Trace DB spans, pool metrics, query diagnostics |
| TLS handshake failure | SSL exception, handshake errors | HTTP backend direct hoạt động, LB không có TLS errors | Kiểm tra cert/SNI/trust/protocol |
| WAR Context fail | Context startup failed, app route 404 | Context ready và app route trực tiếp thành công | Catalina/localhost logs, app bootstrap |
| LB routing lỗi | Direct backend 200, LB 502 | Direct backend cũng fail cùng thời điểm | Proxy logs, route/health check/ACL |

### Chọn phép thử có sức phân biệt

Một phép thử tốt làm hai giả thuyết dự đoán **kết quả khác nhau**. Ví dụ:

- Nếu lỗi do Tomcat Connector, request direct vào node thường có biểu hiện tương ứng.
- Nếu chỉ LB sai Host/SNI, direct request với Host/SNI đúng có thể thành công.
- Nếu app Context không deploy, một WAR khác trên cùng Tomcat có thể vẫn trả response.
- Nếu JVM OOM, có evidence từ cgroup/exit reason/GC, không chỉ HTTP 503.

Không thực hiện destructive tests trên production để chứng minh giả thuyết. Reproduction/fault injection nên ở staging hoặc một node đã cách ly, có giới hạn tác động và rollback.

## 11. Đọc evidence theo từng lớp Tomcat

| Lớp | Nguồn evidence | RCA có thể trả lời |
|---|---|---|
| OS/container | systemd journal, kernel OOM, cgroup, disk/inodes, SELinux/AppArmor | Process bị kill? quyền/mount nào chặn? |
| JVM | GC logs, JFR, heap/threads, exit code, native memory | GC pause, OOM, deadlock, classloading? |
| Catalina lifecycle | Catalina/JULI logs, lifecycle events | Server/Service/Host/Context start tới đâu? |
| Connector/Executor | JMX/Micrometer, access logs, thread dumps | Port/threads/connections/queue bị bão hòa? |
| Web application | app logs, Spring events, traces | Filter/Servlet/Bean/route nào lỗi? |
| Session/security | session Manager/store metrics, auth logs | Session mất, serialization fail, login/CSRF sai? |
| JNDI/database | pool metrics, DB logs/query plans, JDBC traces | Name binding, auth, connection wait, lock? |
| Proxy/LB/network | access logs, health checks, TLS/DNS/firewall | Request tới Tomcat hay fail ở edge? |
| Release/config | Git diff, artifact checksum, CI/CD audit | Thay đổi nào có mặt trên node bị ảnh hưởng? |

### Lưu ý scope của Tomcat logs

- `catalina.*.log` thường ghi lifecycle/container events theo JULI.
- `localhost.*.log` có thể chứa Host/Context/application lifecycle errors tùy logger configuration.
- Access logs cho biết request/status/duration nhưng không chứa toàn bộ stacktrace.
- Application logs có business exception và dependency context.
- Reverse proxy logs có thể cho thấy request bị chặn trước Tomcat.

Nếu chỉ đọc `catalina.out` mà bỏ access logs, có thể không biết request nào thất bại. Nếu chỉ đọc access logs mà bỏ application logs, có thể thấy 500 nhưng không hiểu code path.

## 12. Ví dụ RCA: Connector hết worker threads vì downstream chậm

### Tình huống giả lập

Một Tomcat 11 phục vụ `/api/orders` có HTTP Connector NIO và Executor giới hạn 200 worker threads. Một dịch vụ downstream bắt đầu trả response chậm; mỗi request giữ một worker trong khi chờ HTTP client synchronous. Request arrival rate không giảm, số busy workers tăng lên 200, p99 tăng và LB bắt đầu timeout.

### Bằng chứng

~~~text
tomcat.threads.busy       = 200
tomcat.threads.config.max = 200
http.server.requests p99 = 7.8 s
downstream.client p99    = 6.9 s
JVM CPU                  = 42%
GC pause p99             = 80 ms
HTTP 5xx                 = 11.5%
~~~

Giả định metrics thực tế đã được đăng ký đúng; các số là minh họa. Thread dump cho thấy phần lớn request threads nằm trong socket read của HTTP client. Điều này ủng hộ **blocking downstream wait** hơn là CPU saturation hoặc GC pause.

### Phân tích nhân quả

~~~mermaid
flowchart TD
    D["Downstream API latency tăng"] --> W["Tomcat request workers block khi chờ"]
    W --> B["Busy threads chạm max"]
    B --> Q["Requests mới chờ queue/timeout"]
    Q --> E["HTTP 5xx và p99 tăng"]
    R["HTTP client timeout > request deadline"] --> W
    C["Không có bulkhead/concurrency cap"] --> B
    M["Alert chỉ theo CPU/GC"] --> A["Phát hiện chậm"]
    A --> I["Impact window dài hơn"]
    E --> I
~~~

### Root cause và contributing factors

**Root cause có thể xác định:** đường xử lý đồng bộ giữ Tomcat request worker trong lúc đợi downstream; timeout/deadline và concurrency controls không giới hạn tổng số requests có thể đồng thời chờ downstream. Khi latency downstream tăng vượt budget, worker pool cạn và Tomcat không còn headroom xử lý request mới.

**Contributing factors:**

- HTTP client timeout lớn hơn request deadline của caller.
- Không có bulkhead/circuit breaker phù hợp.
- Alert không theo dõi busy/max threads và downstream latency.
- Load test không mô phỏng downstream degradation.
- LB timeout và app timeout không được phối hợp.

### Hành động sửa

1. Đặt connect/read/overall deadlines nhất quán với end-to-end request budget.
2. Giới hạn concurrency tới downstream bằng bulkhead/connection pool.
3. Thêm circuit breaker/fallback nếu business semantics cho phép.
4. Đánh giá asynchronous processing cho workload phù hợp, không đổi sync sang async mà không kiểm soát queue.
5. Theo dõi busy threads, downstream latency, pool pending, request p99.
6. Load test với downstream latency/timeout và xác minh N-1 capacity.

### Xác minh

- Khi downstream p99 tăng có kiểm soát, busy threads không tăng vô hạn.
- Request timeout kết thúc trong budget đã định.
- Circuit breaker/bulkhead phản ứng đúng và phục hồi sau khi downstream khỏe.
- HTTP p99/5xx giữ trong ngưỡng SLO hoặc fallback contract.
- Không làm tăng lỗi nghiệp vụ hoặc retry storm.

Chỉ tăng `maxThreads` không được coi là fix hoàn chỉnh: nó có thể tăng số request đồng thời chờ cùng downstream và làm hệ thống phụ thuộc tệ hơn.

## 13. Ví dụ RCA: Session mất sau rolling deployment

### Triệu chứng

Sau khi deploy WAR R2, một phần người dùng bị logout hoặc giỏ hàng trở về rỗng. Tomcat health/readiness vẫn UP, Connector hoạt động và error rate HTTP thấp. Hệ thống có hai releases R1/R2 cùng dùng external session store.

### Bằng chứng giả lập

- R1 lưu session attribute `cart` là `com.example.CartV1`.
- R2 đổi field/package hoặc serializer nhưng giữ cùng key `cart`.
- Session deserialization errors tăng trên R2, hoặc R2 deserialize thành công nhưng field mới nhận default null.
- R2 rollout cùng thời điểm thay đổi session namespace/serializer.
- Người dùng bị ảnh hưởng tập trung ở những session được tạo trước rollout.

### Causal graph

~~~mermaid
flowchart TD
    A["R2 thay đổi serialized session contract"] --> B["R2 không đọc được/đọc sai R1 state"]
    B --> C["Session attribute cart null hoặc bị invalidated"]
    C --> D["User thấy cart rỗng / logout"]
    E["Canary test chỉ tạo session ở R2"] --> F["Không phát hiện R1→R2 incompatibility"]
    F --> A
    G["Rollback R1 không đọc R2 writes"] --> H["Risk tăng nếu rollback binary mù"]
~~~

### Root cause

R2 thay đổi representation của session attribute đang tồn tại mà không cung cấp reader/migration tương thích cho dữ liệu do R1 tạo. Release gate không có test **new code reads old session** và rollback window không có test **old code reads new state**.

### Biện pháp

- Giữ session DTO/key ổn định hoặc dùng schema version và dual-read migration.
- Đưa business-critical state vào authoritative database, session chỉ giữ ID.
- Kiểm thử hai chiều R1→R2 và R2→R1 trên fixture được tạo bởi artifacts thật.
- Giữ old reader tới hết TTL/sliding expiration/rollback window.
- Theo dõi deserialization failures, forced re-login, cart integrity.

### Xác minh

1. Tạo session fixture bằng R1.
2. Deploy R2 canary và đọc/ghi fixture; kiểm tra business invariants.
3. Chuyển về R1 đọc dữ liệu R2 vừa ghi nếu rollback là yêu cầu.
4. Thử failover node và session expiration.
5. Xác minh user/cart/authorization không sai, không chỉ HTTP 200.

Không kết luận “session store lỗi” nếu chưa chứng minh bytes/key/TTL/availability. Store có thể khỏe hoàn toàn trong khi application schema incompatibility gây mất session.

## 14. Ví dụ RCA: HTTPS Connector không khởi động sau khi rotate certificate

### Triệu chứng

Sau khi rotate TLS certificate, HTTP Connector 8080 vẫn LISTEN nhưng HTTPS 8443 không LISTEN; load balancer đánh backend unhealthy và người dùng qua HTTPS nhận 502/503. Các log Catalina ghi `LifecycleException` của Connector; nested cause là `AccessDeniedException` khi mở keystore.

### Bằng chứng cần thu

- Hash/revision của secret hoặc keystore version trước/sau, không lưu private key vào báo cáo.
- Service UID/GID và permissions của file cùng mọi thư mục cha.
- Mount path trên đúng host/container, không chỉ path trong deployment repository.
- SELinux/AppArmor audit denials và volume mount mode.
- Connector startup log, port LISTEN state, TLS handshake sau khi sửa.
- Change record của secret rotation và rollout.

### Root cause có thể kết luận

Secret rotation đã thay file keystore ở một mount path/quyền sở hữu không tương thích với service identity Tomcat. Process chạy non-root không đọc được file; TLS Connector fail initialization. Đây là lỗi **configuration/permissions contract trong quy trình rotate**, không phải lỗi của certificate chain nếu chưa có bằng chứng chain sai.

### Contributing factors

- Change pipeline kiểm tra secret tồn tại nhưng không test khả năng đọc bằng UID của Tomcat.
- Health check chỉ kiểm tra HTTP 8080, không kiểm tra HTTPS 8443.
- Một Connector fail nhưng lifecycle policy cho phép process vẫn sống, khiến dashboard process-level báo healthy.

### Biện pháp và xác minh

1. Sửa mount/ACL/owner đúng service identity; không mở private key cho mọi user.
2. Thêm preflight test file readable trong container securityContext thực tế.
3. Canary một instance, xác nhận Connector 8443 LISTEN và TLS handshake có CA/SNI/hostname verification.
4. Bổ sung readiness/monitor cho HTTPS listener và alert khi Connector mất.
5. Test secret rotation lần tiếp theo trong staging, bao gồm rollback và expiration.

## 15. Ví dụ RCA: Context fail sau khi đổi JDK hoặc dependency

### Triệu chứng

Tomcat process vẫn chạy và các ứng dụng khác bình thường, nhưng Context `/legacy` không deploy sau khi thay WAR. Logs có `UnsupportedClassVersionError` hoặc `NoClassDefFoundError` trong một listener.

### Phân tích

Không được kết luận “Tomcat không tương thích Java” chỉ từ một lỗi class. Phải xác định:

- Class nào lỗi, nằm trong WAR hay Tomcat shared libraries?
- WAR được build bằng Java target nào?
- Tomcat JVM thực tế chạy JDK nào?
- Servlet namespace là `javax.servlet` hay `jakarta.servlet`?
- Dependency có `provided` scope đúng không, có duplicate API jars không?
- Chỉ một Context hay mọi Context cùng fail?

### Root cause mẫu

Một dependency của WAR được build cho Java 21 trong khi Tomcat service chạy Java 17. Context listener nạp class đó trong startup và JVM ném `UnsupportedClassVersionError`. Tomcat runtime vẫn hoạt động; chỉ Context ứng dụng fail.

### Corrective actions

- Build artifact theo Java target được hỗ trợ của runtime hoặc nâng JDK theo compatibility matrix.
- Thêm CI gate kiểm tra class-file version/dependency compatibility.
- Test deploy WAR trên đúng Tomcat/JDK image trước production.
- Thêm readiness per Context và alert cho failed deployment, không chỉ process liveness.
- Giữ artifact cũ và rollback procedure; kiểm tra DB/session compatibility trước rollback.

## 16. Ví dụ RCA: Disk/inode đầy khiến Tomcat và ứng dụng lỗi dây chuyền

### Triệu chứng

Một Tomcat instance bắt đầu ghi lỗi `No space left on device`, access logs ngừng cập nhật, JSP compile fail và application upload trả 500. Process chưa chết nhưng readiness dao động.

### Không chỉ nhìn `df -h`

| Khả năng | Dấu hiệu |
|---|---|
| Disk blocks hết | `df -h` gần 100% |
| Inodes hết | `df -i` 100% dù còn bytes |
| Log file bị giữ bởi deleted-open descriptor | File đã xóa nhưng `lsof +L1` cho thấy process giữ dung lượng |
| Quota đầy | Filesystem còn chỗ nhưng user/project quota hết |
| Read-only remount | Kernel/filesystem logs báo read-only |
| Collector/rotation hỏng | File logs tăng, rotation không chạy hoặc agent không đọc |

### Causal graph mẫu

~~~mermaid
flowchart TD
    A["Debug log level bật quá rộng"] --> B["Log volume tăng nhiều lần"]
    B --> C["Disk/inodes đầy"]
    C --> D["JULI/access log và temp/work không ghi được"]
    D --> E["JSP/upload/request errors"]
    E --> F["Readiness fail, LB giảm backend"]
    G["Không có disk/inode alerts"] --> H["Phát hiện muộn"]
    H --> F
~~~

### Biện pháp và xác minh

- Xác định directory/file owner, dung lượng, inode, quota và deleted-open files.
- Khôi phục rotation/retention theo owner; không xóa tùy tiện files đang mở hoặc legal-hold logs.
- Giảm logger verbosity về mức đã duyệt, giữ đủ error/audit events.
- Đặt quota/rotation/buffer cho Tomcat logs, container runtime và collector.
- Alert disk/inode usage và growth rate, kiểm tra end-to-end ingestion.
- Load test log volume dự kiến và mô phỏng backend collector outage.

Không kết luận “Tomcat memory leak” chỉ vì request lỗi cùng lúc disk đầy; phải xác minh từng tài nguyên.

## 17. Ví dụ RCA: Tomcat restart do liveness probe sai

### Triệu chứng

Trong rollout, Kubernetes liên tục restart các Pod; mỗi lần startup mất 70 giây, service capacity giảm và 503 tăng. `kubectl describe pod` cho thấy `Liveness probe failed` trước khi ứng dụng hoàn tất startup.

### Bằng chứng

- Startup duration p95/p99 và application ready event.
- `startupProbe`/`livenessProbe` path, period, timeout, failureThreshold.
- Pod events, restart count, container exit reason.
- Logs cho thấy JVM/Tomcat vẫn đang bootstrap khi kubelet kill.
- Context path/management port của WAR hoặc embedded app.

### Root cause mẫu

Liveness probe chạy trên endpoint không phù hợp và không có startup allowance đủ dài. Một lần cold start hợp lệ vượt quá budget của probe; kubelet restart process trước khi Context sẵn sàng, tạo restart loop.

### Biện pháp

- Dùng `startupProbe` cho cold-start budget đã đo.
- Tách `liveness` khỏi readiness và external dependency checks.
- Đặt đúng main port/context path; không trả 200 giả để che lỗi.
- Kiểm tra termination grace, rollout surge và N-1 capacity.
- Test cold start dưới CPU/memory pressure và khi dependencies chậm.

### Xác minh

- Startup p99 vẫn nằm trong startupProbe budget có headroom.
- Không restart khi app đang bootstrap hợp lệ.
- Liveness vẫn fail khi tạo lỗi nội bộ không tự phục hồi theo test.
- Readiness chỉ chuyển true khi Context thực sự có thể phục vụ.

## 18. Kết luận root cause ở mức cơ chế, không ở mức nhãn

Một số câu kết luận quá mơ hồ:

| Câu ghi không đạt | Vấn đề | Cách viết có thể kiểm chứng |
|---|---|---|
| “Tomcat bị treo” | Không nói component/failure mode | “HTTP NIO Executor đạt 200/200 busy threads; thread dumps cho thấy 86% request workers chờ synchronous downstream socket reads.” |
| “Database lỗi” | Không chỉ rõ DB hay caller | “Connection acquisition time p99 vượt 5 s; pool active=30/30 và query X giữ connection trung vị 8 s trong workload Y.” |
| “Do deploy” | Tương quan chưa phải nhân quả | “R2 đổi serializer key/type; R1 fixtures không deserialize trên R2; lỗi chỉ xuất hiện ở sessions tạo trước release.” |
| “Thiếu monitoring” | Không chỉ ra control gap | “Không có alert cho connector busy/max hoặc pool pending; alert đầu tiên chỉ firing sau 10 phút 5xx vượt threshold.” |
| “Do quyền” | Không xác định identity/path/policy | “UID 10001 của Tomcat không traverse được thư mục cha `/etc/tomcat/tls`; audit log ghi AVC denial cho keystore read.” |
| “Con người thao tác sai” | Đổ lỗi, không giải thích guardrails | “Change pipeline cho phép rotate secret mà không có permission/handshake preflight chạy dưới service UID.” |

### Một root cause tốt có bốn thuộc tính

1. **Specific:** nêu thành phần, điều kiện và cơ chế.
2. **Evidence-backed:** có logs/metrics/config/test hỗ trợ.
3. **Actionable:** có thay đổi cụ thể tác động vào cơ chế.
4. **Falsifiable:** có phép thử/quan sát có thể chứng minh kết luận sai nếu dự đoán không xảy ra.

Nếu thiếu một trong bốn, ghi mức độ chưa chắc chắn và phần cần điều tra thêm thay vì khẳng định quá mức.

## 19. Thiết kế corrective actions: sửa cơ chế, không chỉ đóng incident

Mỗi hành động nên liên kết trực tiếp với root cause hoặc contributing factor. Một action tốt phải có **owner, deadline, deliverable, acceptance criteria và cách xác minh**.

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Action | Thay đổi cụ thể là gì? | Thêm query timeout và concurrency cap cho export job |
| Rationale | Nó tác động vào cơ chế nào? | Giới hạn thời gian giữ connection và số job đồng thời |
| Owner | Ai chịu trách nhiệm kết quả? | Team sở hữu export service |
| Due date | Khi nào hoàn tất? | Ngày được thống nhất trong tracker |
| Priority | Mức độ khẩn? | P0/P1/P2 theo impact/risk nội bộ |
| Acceptance criteria | Điều kiện PASS định lượng? | Pool pending không vượt ngưỡng trong load test đã định |
| Verification | Ai/đâu xác minh? | Performance test report + dashboard sau rollout |
| Rollback | Nếu action làm xấu đi thì làm gì? | Feature flag/rollback config/version |

### Ví dụ action chưa đạt và cách viết lại

| Chưa đạt | Vì sao chưa đạt | Action có thể kiểm chứng |
|---|---|---|
| “Tăng monitoring” | Không có metric, alert, owner | “Expose Hikari pending/acquire-time và Tomcat busy/max; alert khi vượt ngưỡng trong 5 phút, có runbook xác minh DB wait.” |
| “Tối ưu Tomcat” | Không rõ thành phần hoặc outcome | “Load test 2× peak RPS với downstream latency 1 s; xác nhận p99 dưới SLO và busy workers còn headroom.” |
| “Nhắc dev cẩn thận” | Không thay đổi guardrail | “CI chạy `configtest`, deploy WAR trên target Tomcat/JDK và assert readiness trước promote.” |
| “Không để deploy lỗi nữa” | Không có điều kiện release gate | “Canary synthetic session R1→R2 và rollback R2→R1 phải PASS trước tăng traffic.” |
| “Sửa quyền file” | Không chỉ ra UID/path/mode | “Preflight chạy dưới UID 10001 kiểm tra keystore readable và logs/work writable; private key không world-readable.” |
| “Theo dõi log” | Không có retention/collector objective | “Alert khi oldest log event age vượt 2 phút hoặc dropped records >0; test exporter outage và backfill.” |

### Phân loại action theo lớp phòng vệ

1. **Prevention:** ngăn trigger hoặc điều kiện lỗi (timeouts, schema compatibility, config validation).
2. **Containment:** giới hạn blast radius (bulkhead, per-context isolation, canary, rate limit).
3. **Detection:** phát hiện trước khi user impact lớn (metrics, SLO alert, synthetic tests).
4. **Recovery:** giảm thời gian phục hồi (known-good artifact, rollback automation, runbook).
5. **Learning:** cập nhật tests, documentation, ownership và change process.

Không phải incident nào cũng cần năm action. Chọn các hành động có tác động lớn nhất và khả thi; tránh tạo danh sách 30 việc chung chung rồi không ai hoàn thành.

## 20. Phân tích ưu tiên theo rủi ro và blast radius

Thứ tự action nên dựa trên:

- Mức độ user/business impact nếu lỗi lặp lại.
- Xác suất tái diễn và mức độ điều kiện kích hoạt còn tồn tại.
- Blast radius theo số nodes/Context/tenants.
- Khả năng phát hiện sớm và thời gian phục hồi hiện tại.
- Chi phí/rủi ro của chính biện pháp sửa.

### Ma trận ưu tiên ví dụ

| Ưu tiên | Đặc điểm | Ví dụ |
|---|---|---|
| **P0 — Immediate risk** | Đang có rủi ro bảo mật/mất dữ liệu hoặc outage còn tiếp diễn | Private key lộ, data corruption chưa được ngăn |
| **P1 — High** | Lỗi dễ tái diễn, tác động lớn hoặc guardrail quan trọng thiếu | Không có rollback-safe session schema trong rollout |
| **P2 — Medium** | Giảm detection/recovery time hoặc giảm xác suất lỗi vừa | Thiếu alert Tomcat busy threads/pool pending |
| **P3 — Improvement** | Cải thiện maintainability/diagnostics không ảnh hưởng trực tiếp hiện tại | Chuẩn hóa naming của dashboard/log fields |

Tên và tiêu chí P0–P3 là ví dụ; dùng severity/priority taxonomy của tổ chức. Không tự hạ ưu tiên một security/data integrity action vì incident đã “hết”.

### Chọn action có hiệu quả lớn hơn một tuning đơn lẻ

Ví dụ pool connection exhaustion:

- Chỉ tăng pool size có thể đẩy áp lực sang database.
- Chỉ tăng Tomcat `maxThreads` có thể tăng số requests chờ DB.
- Chỉ restart định kỳ che triệu chứng và tạo cold-start load.
- **Tối ưu query + timeout + concurrency/bulkhead + pool sizing theo DB capacity + alert/verification** xử lý nhiều lớp cùng lúc.

Action phải có mô hình capacity rõ: nếu 8 Tomcat instances, mỗi instance pool 30, database có 150 connections dành cho workload này, tổng pool potential là 240. Cần tính các clients khác, failover surge, migration jobs và reserved admin connections; không chỉ xem một node.

## 21. Xác minh biện pháp sửa: từ unit test tới production observation

Một corrective action chỉ được coi là hoàn thành khi **đã có bằng chứng nó ngăn hoặc giảm cơ chế lỗi trong điều kiện liên quan**.

| Cấp xác minh | Mục đích | Ví dụ Tomcat |
|---|---|---|
| Static/config validation | Phát hiện sai cấu hình trước runtime | XML parse/configtest, secret/permission preflight |
| Unit test | Đảm bảo logic mới | Timeout policy, schema migration converter |
| Integration test | Xác nhận các thành phần kết hợp | WAR deploy, JNDI datasource, TLS connector |
| Failure injection | Thử điều kiện lỗi có kiểm soát | DB chậm, downstream reset, disk quota |
| Load/stress test | Xác nhận behavior dưới tải | busy threads, pool wait, p99, N-1 |
| Canary/rolling | Xác nhận trên traffic thực có blast radius nhỏ | R1/R2 session compatibility, health checks |
| Production monitoring | Xác nhận sau rollout | SLO, errors, GC, sessions, alerts |
| Regression gate | Ngăn lỗi quay lại | CI tests, release checks, policy rules |

### Tiêu chí phải định lượng

Không viết `verify: Tomcat chạy ổn định`. Thay bằng:

- Tất cả required Connectors LISTEN đúng address/port trong thời gian quy định.
- WAR Context startup success, readiness 200 sau khi dependencies bắt buộc sẵn sàng.
- Load test ở mức RPS/concurrency/downstream latency đã định; p95/p99/5xx nằm trong SLO.
- Busy threads và DB pool pending có headroom; không có queue tăng không giới hạn.
- Session fixtures qua R1→R2 và R2→R1 giữ nguyên business invariants.
- TLS handshake xác minh chain, SAN, SNI, expiry và protocol.
- Collector không drop logs trong outage window nằm trong recovery budget.
- Disk/inode usage tăng dưới ngưỡng dự báo, rotation hoạt động.

### Verification phải khớp failure mode

| Root cause | Verification đúng |
|---|---|
| JVM flag sai | Start bằng JDK thật của service và cùng flags |
| `server.xml` invalid | `configtest` + startup thật + kiểm tra Connectors |
| Port collision | Test bind trên network namespace và kiểm tra owner socket |
| TLS keystore permission | Đọc/handshake dưới đúng UID/container identity |
| WAR namespace mismatch | Deploy artifact trên đúng Tomcat/JDK, smoke tests Context |
| DB pool exhaustion | Load test với query/latency/concurrency tương tự production |
| Session incompatibility | Two-way serialization/store compatibility tests |
| Disk/inode full | Controlled growth/rotation/quota tests và collector lag |
| Liveness restart loop | Cold-start tests, startup/readiness/liveness failure injection |

Chạy lại một request đơn lẻ sau restart **không xác minh** capacity, failover, concurrency hoặc security policy.

## 22. Thiết kế regression tests và release gates

RCA có giá trị lâu dài khi biến kết luận thành **kiểm tra tự động** ở nơi phù hợp:

| Loại lỗi | Gate trong CI/CD |
|---|---|
| Java version không phù hợp | Kiểm tra JDK/Tomcat matrix, class-file target |
| JVM option cũ | Startup smoke test với đúng JDK/container image |
| XML/config error | Chạy `catalina.sh configtest` trong environment tương đương |
| Connector bind/TLS | Integration test port, keystore readable, TLS handshake |
| WAR Context fail | Deploy artifact vào Tomcat target và gọi health/smoke endpoints |
| JNDI/JDBC fail | Integration test resource binding, driver và connectivity |
| Permissions fail | Run container dưới non-root UID với read-only filesystem như production |
| Session schema mismatch | Cross-version fixture tests R1→R2 và rollback R2→R1 |
| Logging pipeline drop/duplicate | Synthetic event end-to-end, parser, collector outage/restart |
| Liveness false positive | Cold-start tests và failure injection |

### Đặt release gate ở đúng layer

- **Build gate:** dependency compatibility, Java target, unit tests.
- **Image gate:** image scan, non-root, paths/permissions, startup.
- **Deploy gate:** config validation, TLS, Connector, Context, readiness.
- **Canary gate:** SLO/metrics, session/auth/business correctness.
- **Promotion gate:** N-1 capacity, rollback compatibility, logs/traces.

Không nhồi tất cả checks vào một liveness endpoint. CI/deployment pipeline phù hợp hơn cho validation nặng; readiness chỉ phản ánh điều kiện nhận traffic tại runtime.

### Tránh regression test giả

Một test chạy cùng class R2 để serialize rồi deserialize cũng bằng R2 **không kiểm tra** R1/R2 compatibility. Cần fixtures/artifacts được tạo bởi phiên bản cũ và mới thực sự, cùng serialization framework/configuration mà production dùng. Tương tự, test XML parser không chứng minh keystore đọc được; test keystore file bằng root không chứng minh service UID đọc được.

## 23. Xác minh hiệu quả sau khi triển khai action

Có ba lớp xác minh:

1. **Technical acceptance:** action đã triển khai đúng và test pass.
2. **Operational acceptance:** metrics/alerts/runbook phản ánh hệ thống và on-call biết xử lý.
3. **Outcome validation:** qua một khoảng quan sát đủ đại diện, failure mode giảm/không tái diễn và SLO được giữ.

### Chọn observation window

Không chọn “24 giờ” theo thói quen. Window phải bao phủ:

- Peak traffic và traffic patterns theo ngày/tuần.
- Scheduled jobs, batch exports, backups và certificate rotation nếu liên quan.
- Rolling deployments/restarts và session TTL nếu liên quan.
- Failover/scale-in/scale-out conditions có thể tái hiện.
- Thời gian cần để counter/alert có đủ sample.

Ví dụ lỗi xảy ra mỗi thứ Hai lúc batch chạy thì quan sát 30 phút sau deploy không chứng minh fix bền. Ghi rõ **cần quan sát tới lần batch tiếp theo** hoặc tạo load/failure test tương đương trong staging.

### Định nghĩa điều kiện đóng action

| Trạng thái | Tiêu chí |
|---|---|
| Open | Chưa có implementation hoặc chưa có owner/deadline |
| In progress | Đang code/config/rollout |
| Implemented | Đã thay đổi production/staging theo scope |
| Verified | Acceptance tests và evidence đã PASS |
| Monitoring | Đang theo dõi outcome qua observation window |
| Closed | Owner/reviewer chấp nhận evidence và không còn blocker |
| Deferred/Accepted risk | Có lý do, owner phê duyệt, expiry/review date và compensating control |

“Merged” hoặc “deployed” không đồng nghĩa “verified”. Action chưa thể hoàn tất do phụ thuộc cần ghi rõ dependency và người chịu trách nhiệm.

## 24. Định nghĩa SLI/SLO và guardrails sau RCA

RCA cần kết nối technical cause với service objective:

- **SLI (Service Level Indicator):** phép đo chất lượng dịch vụ, ví dụ tỷ lệ checkout requests thành công.
- **SLO (Service Level Objective):** mục tiêu nội bộ cho SLI trong một time window.
- **Error budget:** phần mức lỗi được cho phép theo SLO.
- **Guardrail:** điều kiện kỹ thuật/nghiệp vụ để release/scale/route traffic an toàn.

### Ví dụ SLI cho Tomcat service

| SLI | Định nghĩa ví dụ | Lưu ý |
|---|---|---|
| Availability | Successful eligible requests / total eligible requests | Định nghĩa eligible và loại probe rõ |
| Latency | p95/p99 của request duration | Theo route/operation, histogram phù hợp |
| Correctness | Transactions hoàn tất đúng invariant / transactions đã nhận | Không chỉ HTTP 2xx |
| Session continuity | Sessions giữ được state hợp lệ qua rollout/failover | Phân biệt session loss với re-auth policy |
| Deployment health | Healthy ready replicas / desired replicas | Không chứng minh business correctness |
| Log delivery | Events được ingest đúng / events phát ra theo contract | Có thể cần event IDs/synthetic probes |

Ví dụ SLO giả định: 99,9% eligible checkout requests thành công theo rolling 30 ngày, p99 dưới 1 giây trong giờ tải bình thường. Con số này **không phải khuyến nghị chung**; phải do service owner/product/SRE thống nhất dựa trên user expectations và khả năng hệ thống.

### Guardrails nên phản ánh cơ chế RCA

Nếu RCA phát hiện connector saturation:

- Không promote release nếu load test ở peak + failure scenario vượt busy-thread headroom.
- Alert khi busy threads/max duy trì cao **cùng** p99 tăng.
- Có downstream timeout/concurrency cap và N-1 capacity.

Nếu RCA phát hiện session compatibility:

- Release gate bắt buộc old-session fixtures đọc được bởi new code.
- Rollback gate kiểm tra new state đọc được bởi old code hoặc có plan chuyển đổi.
- Không contract legacy schema trước session TTL/rollback window.

Nếu RCA phát hiện TLS rotation:

- Cert expiry monitor và rotation preflight theo service UID.
- Health check cho đúng HTTPS listener/SNI/chain.
- Canary rotation và rollback.

## 25. Phân tích chất lượng monitoring và detection gap

Monitoring chỉ có giá trị khi tín hiệu tạo ra **quyết định đúng vào đúng thời điểm**. Một dashboard có 100 graphs không tự động giảm MTTR.

### Các câu hỏi đánh giá

1. SLI đầu tiên lệch từ thời điểm nào?
2. Alert đầu tiên firing khi nào? Delay so với impact onset?
3. Alert đi tới đúng team/on-call và có runbook không?
4. Alert có phân biệt symptom với likely cause không?
5. Có cảnh báo false positive gây alert fatigue không?
6. Có metric/trace/log nào cần thiết nhưng không tồn tại hoặc bị sampling/rotation mất?
7. Readiness/liveness phản ánh đúng failure mode không?
8. Có phát hiện một node lỗi nhưng tổng cluster dashboard che khuất không?
9. Log collector/Prometheus chính nó có monitoring độc lập không?
10. Sau khi action triển khai, tín hiệu mới có được kiểm thử bằng failure injection không?

### Ví dụ detection gap có thể định lượng

~~~text
Impact begins             09:08 UTC
First SLI breach          09:09 UTC
First alert fires         09:18 UTC
On-call acknowledges     09:21 UTC
Mitigation starts         09:25 UTC
Service stable            09:34 UTC
~~~

Trong ví dụ, detection delay từ SLI breach đến alert là 9 phút; response acknowledgement thêm 3 phút; mitigation bắt đầu sau đó 4 phút. Không kết luận on-call chậm nếu paging policy, alert routing, runbook hoặc thiếu tín hiệu là nguyên nhân. Hãy phân tích riêng **time to detect, time to acknowledge, time to mitigate, time to recover**.

### Metrics không nên dùng riêng lẻ

- CPU thấp không chứng minh Tomcat còn thread headroom.
- Heap thấp không chứng minh process không OOM vì native/cgroup memory.
- Process alive không chứng minh Context ready.
- `/actuator/health=UP` không chứng minh mọi Connector/TLS endpoint hoạt động.
- HTTP 200 không chứng minh transaction đúng.
- Không có ERROR logs không chứng minh không có lỗi nếu pipeline mất events.
- Một counter reset sau restart không có nghĩa workload giảm.

RCA nên nêu **tín hiệu đã có, tín hiệu thiếu, và quyết định bị ảnh hưởng**, thay vì chỉ liệt kê metric mới cần thêm.

## 26. Blameless review và cách phỏng vấn người tham gia

RCA hiệu quả dựa trên sự thật và hiểu hệ thống, không phải tìm cá nhân để quy trách nhiệm. Trong incident, mọi người thường đưa ra quyết định với thông tin không đầy đủ, áp lực thời gian và guardrails hiện hữu.

### Cách đặt câu hỏi

| Câu hỏi gây đổ lỗi | Câu hỏi tìm hiểu hệ thống |
|---|---|
| “Ai deploy sai?” | “Change nào đã được áp dụng, gate nào cho phép nó đi qua?” |
| “Tại sao không restart sớm?” | “On-call nhìn thấy tín hiệu gì và runbook khuyến nghị hành động nào?” |
| “Ai quên cấu hình alert?” | “Metric/alert ownership và review process được định nghĩa ra sao?” |
| “Tại sao không test?” | “Test environment có khác production ở JDK, data, traffic, topology hoặc permissions nào?” |
| “Sao lại tăng maxThreads?” | “Giả thuyết nào dẫn tới tuning, evidence khi đó là gì và hậu quả đã được đánh giá ra sao?” |

### Kỹ thuật interview

- Phỏng vấn từng người trong thời lượng ngắn, ghi nhận mốc thời gian và quyết định.
- Hỏi họ biết gì **tại thời điểm đó**, không dùng kiến thức hậu nghiệm để đánh giá.
- Xin link evidence: alert, dashboard, command output, change, runbook.
- Tách sự kiện quan sát được khỏi suy luận cá nhân.
- Cho người được phỏng vấn xem lại câu trích dẫn quan trọng nếu báo cáo cần ghi.
- Không thu thập credential/PII không cần thiết.

Blameless không có nghĩa bỏ qua trách nhiệm. **Ownership rõ ràng, change approval và action follow-through vẫn cần thiết**; chỉ tránh biến lỗi hệ thống thành kết luận đạo đức về cá nhân.

## 27. Tổ chức post-incident review hiệu quả

Một cuộc review tốt giúp các nhóm thống nhất cơ chế, độ chắc chắn và hành động:

### Chuẩn bị trước cuộc họp

1. Gửi executive summary, timeline, impact metrics và causal graph bản nháp.
2. Gắn nguồn evidence để reviewer có thể kiểm tra.
3. Đánh dấu rõ phần fact, inference, unknown và giả thuyết cạnh tranh.
4. Liệt kê corrective actions dự thảo, owner/dependencies và acceptance criteria.
5. Chia sẻ trong phạm vi quyền truy cập; redact secrets/PII.

### Agenda 45–60 phút (ví dụ)

| Thời lượng | Nội dung | Kết quả cần đạt |
|---|---|---|
| 5 phút | Impact và executive summary | Mọi người hiểu phạm vi |
| 10 phút | Timeline và detection/response | Đồng thuận các mốc |
| 15 phút | Technical causal analysis | Xác nhận/điều chỉnh root cause |
| 10 phút | Contributing factors/control gaps | Chọn điểm cải thiện có giá trị |
| 10 phút | Actions, owners, acceptance | Cam kết cụ thể |
| 5 phút | Unknowns và follow-up | Ghi rõ điều chưa kết luận |

Không dùng buổi review để debug trực tiếp từ đầu nếu chưa chuẩn bị evidence. Khi còn tranh luận về root cause, ghi các giả thuyết và lên phép thử có chủ sở hữu thay vì ép nhóm chọn một kết luận để kịp kết thúc họp.

### Người tham gia phù hợp

- Incident commander/on-call.
- Tomcat/platform owner.
- Application/service owner.
- Database/network/security/SRE tùy failure domain.
- Release/change owner nếu incident liên quan deploy.
- Product/support nếu cần xác định user/business impact.

Không mời rộng toàn tổ chức nếu thông tin nhạy cảm; chia sẻ summary phù hợp với đối tượng.

## 28. Mẫu báo cáo RCA có thể sao chép

Mẫu dưới đây là **khung nội dung**, không phải báo cáo incident thật. Các placeholder cần được thay bằng dữ liệu đã xác minh; không điền phỏng đoán.

~~~markdown
# Root Cause Analysis: [Tên incident]

## 1. Metadata
- Incident ID:
- Service / Tomcat instance / environment:
- Severity:
- Incident owner:
- RCA reviewer:
- Incident window (UTC):
- Impact window (UTC):
- Release / image digest / JDK / Tomcat:
- Change references:

## 2. Executive summary
[Chuyện gì xảy ra, user impact, trạng thái hiện tại và root cause đã xác minh.]

## 3. Customer and business impact
- Users / tenants affected:
- Requests / transactions affected:
- Availability / latency / correctness:
- Data loss or duplication:
- Security/privacy impact:
- SLO/error budget impact:

## 4. Detection and response
- First signal / alert:
- Acknowledgement:
- Mitigation start:
- Recovery complete:
- What worked:
- What delayed detection or mitigation:

## 5. Timeline (UTC)
| Time | Event | Evidence/source | Confidence |
|---|---|---|---|
| | | | |

## 6. Technical analysis
- Symptom:
- Failure mode:
- Trigger:
- Root cause mechanism:
- Contributing factors:
- Detection/recovery gaps:
- Competing hypotheses and how they were tested:

## 7. Evidence
- Tomcat/JULI/application/access logs:
- JVM/GC/JFR/thread dumps:
- Connector/Executor/JMX metrics:
- DB/dependency traces:
- LB/network/container events:
- Release/config hashes:
- Evidence location and access controls:

## 8. Recovery and resolution
- Immediate mitigation:
- Permanent fix:
- Rollback/roll-forward decision:
- Verification performed:

## 9. Corrective action tracker
| Action | Category | Owner | Due | Priority | Acceptance criteria | Status |
|---|---|---|---|---|---|---|
| | Prevention/Detection/Recovery | | | | | |

## 10. Verification and observation
- Tests/failure injection:
- Load/canary results:
- Production observation window:
- SLO/SLI evidence:
- Remaining risks:

## 11. Lessons learned
- What worked:
- What should change:
- Unknowns:
- Follow-up review date:
~~~

### Quy tắc dùng template

- Ghi `Unknown` hoặc `Not measured` khi thiếu bằng chứng; không để trống theo cách dễ bị hiểu là zero.
- Chỉ gọi root cause là **confirmed** khi cơ chế và evidence đủ; nếu không, ghi provisional/likely.
- Đưa hành động vào tracker có owner/due date, không chỉ để trong Markdown.
- Gắn link tới evidence đã redact và được kiểm soát quyền.
- Không ghi thông tin nhạy cảm vào trường free-text nếu không cần.

## 29. Ví dụ báo cáo RCA rút gọn đã điền

Ví dụ giả lập về pool exhaustion, nhằm minh họa cách nối evidence và actions:

### Executive summary

Ngày 28/11, dịch vụ checkout có p99 tăng và 5xx vượt SLO trong 26 phút. Ba trong tám Tomcat instances chịu ảnh hưởng. Bằng chứng thread dumps và Hikari metrics cho thấy request workers chờ DB connections; một export job chạy đồng thời trên nhiều nodes làm connection hold time tăng. Dừng job và drain node khôi phục dịch vụ. Root cause đã xác minh là **concurrency của job không được giới hạn ở cấp cụm kết hợp query giữ connection lâu**, trong khi capacity/alerts không bảo vệ workload này.

### Impact

- 120.000 logical requests trong impact window.
- 16.800 requests fail/timeout theo SLI: error rate 14%.
- Checkout p99 tăng từ 350 ms lên 8,2 s.
- Chưa xác nhận đơn hàng bị mất; business reconciliation không tìm thấy duplicate trong mẫu đã kiểm tra. Phạm vi reconciliation và confidence phải ghi cụ thể trong báo cáo thực tế.

### Timeline (UTC)

| Time | Event | Source |
|---|---|---|
| 09:03 | Export job bắt đầu trên nhiều nodes | Scheduler logs |
| 09:08 | DB pool active đạt max, pending tăng | Hikari metrics |
| 09:09 | p99 vượt SLO | Prometheus |
| 09:10 | Checkout alert firing | Alert manager |
| 09:12 | On-call drain một node, dừng export | Change/audit logs |
| 09:16 | Pool pending và latency giảm | Metrics |
| 09:34 | Error rate trở về baseline | SLI dashboard |

### Root cause và contributing factors

**Root cause:** scheduled export không có cluster-wide concurrency limit; query giữ connection lâu hơn request workload budget. Khi các jobs chạy đồng thời, DB pool ở một số instances cạn và request threads bị block chờ connection.

**Contributing factors:** load test không mô phỏng batch đồng thời; alert không theo dõi pending/acquire-time; readiness không phản ánh overload; runbook chưa có bước kiểm tra DB pool và scheduled jobs.

### Actions và xác minh

| Action | Owner | Acceptance criteria |
|---|---|---|
| Giới hạn một export owner trong cụm và đặt concurrency cap | Batch service team | Test 8 nodes, không chạy trùng job; lease/failover được kiểm thử |
| Tối ưu query và đặt timeout | Database/application team | Query p95/p99 đạt budget ở dataset đại diện |
| Thêm DB pool wait/pending và Tomcat busy alerts | SRE | Failure injection tạo alert trước khi SLO burn vượt threshold |
| Thêm batch workload vào load test | Performance team | Peak RPS + export concurrency vẫn giữ p99/SLO |

**Trạng thái minh họa:** chưa coi action nào là verified cho tới khi có kết quả test và production observation. Không dùng báo cáo ví dụ này làm bằng chứng rằng một fix đã được triển khai.

## 30. Các lỗi thường gặp khi viết RCA

| Anti-pattern | Vì sao làm báo cáo yếu | Cách cải thiện |
|---|---|---|
| Bắt đầu từ một log duy nhất | Log có thể là symptom hoặc hậu quả | Ghép logs, metrics, traces, config và timeline |
| Chọn change gần nhất làm root cause | Tương quan thời gian không chứng minh causality | So control group, reproduction, rollback/fix prediction |
| Chỉ mô tả cách restart | Ghi recovery action, bỏ qua cơ chế tái diễn | Xác định failure mode và điều kiện nền |
| Dùng 5 Whys để tìm một người | Đổ lỗi, bỏ qua system controls | Hỏi về design, guardrails, visibility và workload |
| Liệt kê mọi thứ trong hệ thống | Không có causal relevance, khó review | Giữ evidence liên quan, đưa phần khác vào appendix |
| Không đo business impact | Không biết mức độ nghiêm trọng thực | Dùng logical requests/transactions và reconciliation |
| Ghi “không mất dữ liệu” khi chưa kiểm tra | Tạo kết luận sai về integrity | Ghi “chưa xác minh”, xác định authoritative store/reconciliation |
| Đề xuất tăng threads/pool ngay | Có thể chuyển bottleneck và tăng overload | Tính capacity end-to-end, timeout và backpressure |
| Action không có owner/deadline | Không ai chịu trách nhiệm hoàn thành | Đưa vào tracker với owner và acceptance criteria |
| Gọi action đã deploy là verified | Không có evidence về outcome | Chạy test, canary và observation window |
| Không ghi uncertainty | Người đọc tưởng giả thuyết là fact | Gắn confidence và open questions |
| Không bảo vệ evidence | Lộ secrets/PII hoặc mất forensic data | Redact, access control, hash và retention |
| Đóng RCA khi chưa review actions | Báo cáo không tạo thay đổi hệ thống | Theo dõi action đến Verified/Closed |

### Mức độ tin cậy của kết luận

Có thể dùng một taxonomy đơn giản:

- **Confirmed:** có evidence trực tiếp và test/quan sát phù hợp chứng minh cơ chế.
- **High confidence:** nhiều nguồn độc lập ủng hộ, còn một số chi tiết không quan sát được.
- **Likely:** giả thuyết giải thích phần lớn dữ liệu nhưng chưa có test phân biệt cuối cùng.
- **Possible:** phù hợp với một phần symptom, còn giả thuyết cạnh tranh.
- **Unknown:** chưa đủ bằng chứng.

Đây là nhãn mô tả, không phải xác suất thống kê. Nếu tổ chức có confidence scale riêng, dùng chuẩn nội bộ. Ghi **unknown** là hành vi kỹ thuật tốt hơn bịa một câu trả lời.

### Khi RCA cần mở lại

Mở lại review khi:

- Xuất hiện incident mới với failure mode tương tự nhưng root cause trước không giải thích được.
- Bằng chứng mới bác bỏ giả thuyết cũ.
- Corrective action không đạt acceptance hoặc đã bị rollback.
- Action được đánh dấu verified nhưng metrics cho thấy failure condition vẫn tồn tại.
- Một thay đổi kiến trúc làm invalid assumptions của RCA cũ.

RCA là một kết luận dựa trên evidence tại thời điểm review, không phải tuyên bố bất biến.

## 31. Checklist hoàn tất một RCA cho Tomcat

### Phạm vi và impact

- [ ] Có incident ID, service, environment, node/Pod/Context và severity.
- [ ] Có incident window và impact window theo UTC.
- [ ] Xác định user/business operations và số liệu bị ảnh hưởng.
- [ ] Phân biệt logical requests với backend retries/attempts.
- [ ] Kiểm tra data loss, duplicate transactions, session state và security/privacy impact.
- [ ] Ghi SLI/SLO/error budget impact, không chỉ số lần restart.

### Evidence và timeline

- [ ] Có timeline nhiều nguồn: LB, Tomcat, app, JVM, DB, OS/container, CI/CD.
- [ ] Timestamp/timezone/clock skew đã được đánh giá.
- [ ] Có release/image digest, JDK/Tomcat version và config revision.
- [ ] Có Catalina/JULI, application/access logs và proxy logs phù hợp.
- [ ] Có Connector/Executor, JVM/GC, DB pool và business metrics liên quan.
- [ ] Thread dump/JFR/heap dump chỉ thu khi cần và lưu an toàn.
- [ ] Evidence gốc được giữ theo retention/legal/security policy; bản chia sẻ đã redact.
- [ ] Có hash/chain of custody khi incident yêu cầu forensic integrity.

### Causal analysis

- [ ] Tách symptom, failure mode, trigger, root cause và contributing factors.
- [ ] Có causal graph hoặc fault tree dễ review.
- [ ] Đã kiểm tra giả thuyết cạnh tranh và ghi lý do loại trừ.
- [ ] 5 Whys/fault tree dựa trên bằng chứng, không kết luận blame.
- [ ] Phân tích các lớp OS/JVM/Catalina/Connector/Context/session/JNDI/DB/LB phù hợp.
- [ ] Root cause nêu cơ chế specific, actionable và falsifiable.
- [ ] Confidence/unknowns được ghi rõ.

### Resolution và corrective actions

- [ ] Tách immediate mitigation khỏi permanent fix.
- [ ] Đánh giá rollback/roll-forward, database/session compatibility.
- [ ] Mỗi action có owner, due date, priority và rationale.
- [ ] Acceptance criteria định lượng và phù hợp failure mode.
- [ ] Có rollback plan cho chính action.
- [ ] Có prevention, containment, detection và recovery controls cần thiết.
- [ ] Action được đưa vào tracker và có người theo dõi.

### Verification và learning

- [ ] Có unit/integration/config tests phù hợp.
- [ ] Có failure injection/load/canary tests nếu cần.
- [ ] Đã kiểm tra readiness, Connectors, Context, TLS, JNDI, session và business correctness liên quan.
- [ ] Có production observation window bao phủ workload/trigger đại diện.
- [ ] Dashboard/alerts/runbook đã cập nhật và được test.
- [ ] Action được đánh dấu Verified chỉ sau khi evidence PASS.
- [ ] Post-incident review có đúng owners/stakeholders và cách tiếp cận blameless.
- [ ] Unknowns/deferred risks có owner, review date và compensating controls.
- [ ] Báo cáo được redact và chia sẻ theo quyền truy cập.

## 32. Câu hỏi tự kiểm tra

**1. Tomcat restart và HTTP 200 trở lại có chứng minh RCA hoàn tất không?**

Không. Đó là evidence của recovery tại thời điểm test. Cần xác định cơ chế gây lỗi, tác động, contributing factors và xác minh corrective action trong điều kiện liên quan.

**2. Deploy xảy ra trước lỗi 2 phút. Có thể kết luận deploy là root cause không?**

Chưa. Cần xác định thay đổi cụ thể, cơ chế gây lỗi, phạm vi versions bị ảnh hưởng và test/rollback có dự đoán phù hợp. Timestamp chỉ chứng minh thứ tự, không chứng minh causality.

**3. Tomcat busy threads đạt max và DB pool cũng full. Điều gì cần làm tiếp?**

So thread dumps/traces với connection acquisition/wait metrics, query plans và scheduled jobs. Xác định request threads đang chờ DB hay một nguyên nhân khác; kiểm tra concurrent workload và DB capacity.

**4. Một RCA có thể có nhiều root causes không?**

Có. Ví dụ query giữ connection lâu và scheduler không giới hạn concurrency có thể cùng cần thiết để tạo pool exhaustion. Causal graph giúp thể hiện các nhánh tương tác.

**5. Vì sao không ghi “developer quên kiểm thử” làm root cause?**

Nó không mô tả điều kiện hệ thống cho phép thay đổi lỗi đi qua. Cần xác định thiếu release gate nào, môi trường test khác production ở đâu và test cụ thể nào có thể phát hiện failure mode.

**6. Làm sao xác minh fix session compatibility?**

Dùng artifacts/fixtures thật của R1 và R2, kiểm tra R2 đọc state R1, và R1 đọc state R2 nếu rollback yêu cầu; xác minh user/cart/auth/business invariants, không chỉ deserialize hoặc HTTP 200.

**7. Vì sao tăng Tomcat maxThreads có thể làm sự cố nặng hơn?**

Nếu workers block chờ DB/downstream, tăng số threads làm tăng concurrency và số requests chờ dependency, có thể vượt capacity backend và kéo dài queue. Cần timeout, bulkhead/backpressure và end-to-end capacity.

**8. Khi nào action được đánh dấu Verified?**

Sau khi implementation đúng, test/acceptance criteria PASS và có evidence ở môi trường phù hợp. Nếu cần quan sát qua batch/peak/failover window, action ở trạng thái Monitoring cho tới khi có đủ dữ liệu.

**9. Nếu chưa xác định được root cause thì báo cáo thế nào?**

Ghi giả thuyết, evidence ủng hộ/phản bác, confidence hiện tại và phép thử tiếp theo có owner. Không ép một kết luận chỉ để đóng báo cáo.

**10. RCA blameless có bỏ qua ownership không?**

Không. Mỗi corrective action vẫn cần owner, deadline, acceptance criteria và review. Blameless chỉ tránh quy lỗi cá nhân thay cho phân tích cơ chế và guardrails.

## Kết luận

Một RCA có giá trị cho vận hành Tomcat phải giải thích được **điều gì đã xảy ra, ai/cái gì bị ảnh hưởng, cơ chế nào gây failure, bằng chứng nào chứng minh kết luận và biện pháp sửa đã được xác minh ra sao**. Chỉ ghi restart/redeploy/scale đã khôi phục dịch vụ không đủ để ngăn incident tái diễn. Phân biệt symptom, trigger, root cause và contributing factors; tái dựng timeline UTC từ nhiều nguồn; kiểm tra giả thuyết cạnh tranh; đánh giá impact ở cả HTTP và business; giữ evidence an toàn; rồi thiết kế actions có owner và tiêu chí PASS.

Với Apache Tomcat, RCA cần nhìn qua toàn stack: OS/container và quyền truy cập; JDK/JVM/GC; Catalina lifecycle; Connector/Executor; WAR/Servlet/classloader; session/security; JNDI/database; reverse proxy/LB và logging/monitoring. Một process sống không chứng minh Context ready, một HTTP 200 không chứng minh transaction đúng, và một dashboard xanh không chứng minh log/metrics pipeline đang thu đủ. Biện pháp sửa chỉ thực sự hoàn tất khi **test đúng failure mode, canary/production evidence và observation window** xác nhận cơ chế đã được kiểm soát mà không tạo rủi ro mới.

## Tài liệu tham khảo

- [Google SRE Book — Postmortem Culture: Learning from Failure](https://sre.google/sre-book/postmortem-culture/)
- [Google SRE Workbook — Postmortem](https://sre.google/workbook/postmortem/)
- [Google SRE Book — Effective Troubleshooting](https://sre.google/sre-book/effective-troubleshooting/)
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/)
- [Apache Tomcat 11 — Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Cluster/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Spring Boot — Actuator Endpoints and Health Groups](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot — Metrics and Observability](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [OpenTelemetry — Observability Primer](https://opentelemetry.io/docs/concepts/observability-primer/)
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/)
