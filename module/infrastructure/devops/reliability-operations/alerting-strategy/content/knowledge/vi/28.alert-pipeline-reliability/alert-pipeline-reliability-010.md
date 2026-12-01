# Kiểm thử gián đoạn mạng, mất vùng và mất dịch vụ gửi thông báo

Một hệ thống cảnh báo chỉ có giá trị khi tín hiệu có thể đi hết đường từ nơi phát hiện sự cố tới người có trách nhiệm xử lý. Prometheus có thể đánh giá alert đúng nhưng không gửi được tới Alertmanager; các Alertmanager có thể mất liên lạc với nhau; một region có thể ngừng hoạt động; hoặc nhà cung cấp notification có thể từ chối hay không nhận thông điệp. Nếu chỉ kiểm tra rule firing trong dashboard, những lỗi này sẽ không được phát hiện cho tới khi xảy ra incident thật.

Trong **DEVOPS_ALERTING_STRATEGY**, kiểm thử độ tin cậy của alert pipeline phải chứng minh hệ thống vẫn phát hiện, chuyển tiếp, dự phòng và phục hồi khi một failure domain bị cô lập. Bài này tập trung vào ba nhóm tình huống: gián đoạn mạng, mất region và mất dịch vụ gửi thông báo. Mỗi thử nghiệm cần có phạm vi, giả thuyết, tiêu chí thành công, điều kiện dừng, người giám sát và bằng chứng đo được. Không được mặc định Alertmanager hay provider bảo đảm giao notification đúng một lần hoặc lưu hàng đợi vô thời hạn; phải kiểm tra hành vi thực tế của phiên bản và kiến trúc đang triển khai.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả đầy đủ đường đi của alert từ rule evaluation tới notification và human acknowledgement.
2. Xác định các failure domain giữa Prometheus, Alertmanager, mạng, region và provider.
3. Thiết kế thử nghiệm mất kết nối có kiểm soát mà không ảnh hưởng production ngoài phạm vi được duyệt.
4. Kiểm tra hành vi Alertmanager HA khi peer bị phân vùng mạng.
5. Kiểm tra khả năng phát hiện và chuyển sang đường cảnh báo ở region độc lập khi một region mất.
6. Kiểm tra outage, timeout, DNS/TLS failure và rate limit của notification provider.
7. Phân biệt provider acceptance, delivery tới thiết bị và acknowledgement của người trực.
8. Đo độ trễ, tỷ lệ lỗi, backlog, duplicate và thời gian failover.
9. Khôi phục hệ thống, đối soát notification còn thiếu và lưu bằng chứng thử nghiệm.

## 1. Phạm vi của alert pipeline

Một đường cảnh báo phổ biến gồm các thành phần sau:

~~~mermaid
flowchart LR
    A[Application và exporter] --> B[Prometheus scrape]
    B --> C[Rule evaluation]
    C --> D[Alertmanager]
    D --> E[Grouping, inhibition, routing]
    E --> F[Notification gateway hoặc queue]
    F --> G[Provider chính]
    F --> H[Provider dự phòng]
    G --> I[Thiết bị / ứng dụng người trực]
    H --> I
    I --> J[Acknowledgement]
~~~

Không phải triển khai nào cũng có notification gateway hoặc durable queue. Một số hệ thống gửi trực tiếp từ Alertmanager tới provider. Hãy vẽ đúng kiến trúc thực tế, đánh dấu thành phần có state, nơi giữ alert state, nơi thực hiện retry và điểm có thể chuyển sang provider khác.

Cần phân biệt các mốc:

| Mốc | Ý nghĩa | Điều chưa thể kết luận |
|---|---|---|
| Alert condition firing | Rule evaluation xác định điều kiện đúng | Alert đã rời Prometheus hay chưa |
| Alertmanager received | Alertmanager nhận được alert | Notification đã được tạo hoặc gửi |
| Notification attempted | Sender bắt đầu gửi tới receiver | Provider đã chấp nhận |
| Provider accepted | API/provider trả kết quả chấp nhận theo hợp đồng | Người trực đã nhìn thấy |
| Device delivered | Push/SMS/voice platform báo giao tới thiết bị hoặc endpoint | Người trực đã đọc |
| Acknowledged | Người trực xác nhận nhận trách nhiệm trong nền tảng on-call | Sự cố đã được khắc phục |
| Resolved | Alert condition hết hoặc incident được đóng theo policy | Mọi notification cũ đã được thu hồi khỏi thiết bị |

Một HTTP 2xx từ webhook thường chỉ chứng minh endpoint chấp nhận request. Nó không chứng minh người trực đã đọc hoặc ack. Các SLI cần đo riêng theo từng mốc để không che giấu khoảng trống giữa provider và con người.

## 2. Failure domain cần kiểm thử

Hãy phân rã pipeline theo những kết nối và dịch vụ có thể hỏng độc lập:

| Failure domain | Ví dụ lỗi | Tác động có thể xảy ra |
|---|---|---|
| Exporter và Prometheus scrape | Target không truy cập được, scrape timeout | Thiếu dữ liệu hoặc alert target down |
| Prometheus tới Alertmanager | Packet loss, route bị chặn, DNS lỗi | Alert đã firing nhưng không đến Alertmanager |
| Alertmanager peer network | Gossip/cluster traffic bị partition | Peer mất đồng bộ notification log, nguy cơ gửi trùng |
| Alertmanager process/host | Pod crash, node mất, disk đầy | Một replica không thể route hoặc gửi notification |
| Egress từ Alertmanager | NAT, firewall, proxy hoặc DNS provider lỗi | Không gửi được tới dịch vụ bên ngoài |
| Region | Region chứa monitoring hoặc gateway ngừng hoạt động | Mất đồng thời nhiều thành phần trong cùng failure domain |
| Notification provider | API outage, 5xx, timeout, 429, credential revoke | Provider không chấp nhận notification |
| Provider tới người dùng | Push gateway, carrier hoặc thiết bị lỗi | Provider nhận nhưng người trực không nhận được |
| Secret distribution | Secret store, identity hoặc mount lỗi | Sender không lấy được credential hợp lệ |
| Notification gateway/queue | Queue đầy, worker chết, storage unavailable | Notification bị trì hoãn hoặc mất tùy delivery contract |

Không thử nghiệm chỉ một thành phần rồi kết luận cả pipeline chịu lỗi. Ví dụ, mất kết nối Alertmanager tới Slack không kiểm tra được đường Prometheus tới Alertmanager; mất region chứa application nhưng monitoring cũng đặt cùng region có thể làm mất luôn khả năng phát hiện.

## 3. Định nghĩa mục tiêu và tiêu chí thành công trước thử nghiệm

Trước khi tạo lỗi, xác định điều gì phải tiếp tục hoạt động và trong thời gian bao lâu.

Các mục tiêu thường cần định nghĩa:

- **Detection latency:** từ lúc fault bắt đầu tới lúc rule hoặc synthetic check phát hiện.
- **Dispatch latency:** từ lúc alert firing tới lúc notification attempt bắt đầu.
- **Provider acceptance latency:** từ lúc gửi tới lúc provider chấp nhận.
- **Human acknowledgement latency:** từ lúc page được tạo tới lúc người trực ack.
- **Notification loss:** số alert đủ điều kiện nhưng không tới được bất kỳ receiver hợp lệ nào.
- **Duplicate rate:** số notification/incident trùng cho cùng test event.
- **Failover time:** thời gian từ lúc đường chính lỗi tới lúc đường dự phòng hoạt động.
- **Recovery time:** thời gian pipeline trở lại trạng thái bình thường sau khi fault được gỡ.

Ví dụ mục tiêu cho một page critical có thể là: alert được provider chính hoặc provider dự phòng chấp nhận trong 60 giây; nếu không có provider nào chấp nhận trong thời hạn, hệ thống phát hiện và báo qua một đường độc lập; người trực ack trong mục tiêu on-call riêng. Các con số phải theo SLO và khả năng thực tế của tổ chức, không sao chép mặc định này cho mọi service.

Tách SLO cho provider acceptance và human acknowledgement. Nếu chỉ đo HTTP success, dashboard có thể xanh trong khi người trực không nhận được page. Nếu chỉ đo acknowledgement, khó phân biệt lỗi của Alertmanager với lịch trực hoặc thiết bị.

## 4. Nguyên tắc an toàn cho fault injection

Mất mạng, cô lập region hoặc chặn provider có thể làm mất cảnh báo thật. Vì vậy, thử nghiệm cần được quản lý như một thay đổi vận hành có blast radius rõ ràng.

Trước khi chạy:

1. Có change hoặc game-day được phê duyệt với thời gian bắt đầu/kết thúc.
2. Xác định chính xác namespace, pod, network policy, endpoint và region thử nghiệm.
3. Dùng test alert có nhãn riêng như test_run_id, environment=staging và receiver sandbox.
4. Bảo đảm có kênh liên lạc ngoài hệ thống đang bị thử nghiệm.
5. Xác định người điều khiển, người quan sát và người có quyền dừng thử nghiệm.
6. Ghi baseline trước khi fault: firing, notification rate, delivery latency, backlog và SLI.
7. Chuẩn bị lệnh hoặc thao tác rollback đã được xác minh.
8. Kiểm tra không có incident production đang cần giữ nguyên notification path.

Điều kiện dừng cần được thống nhất trước, ví dụ: ảnh hưởng vượt namespace thử nghiệm, alert production không tới được kênh dự phòng, backlog tăng vượt giới hạn, SLI của dịch vụ thật suy giảm hoặc không thể khôi phục mạng trong thời gian cho phép. Khi điều kiện dừng xảy ra, gỡ fault ngay và chuyển sang xử lý incident.

Không chạy thử nghiệm phân vùng mạng hoặc tắt provider trên production chỉ để xem điều gì xảy ra. Nếu cần kiểm tra production resilience, dùng kế hoạch chaos engineering có phê duyệt, giới hạn blast radius, giám sát trực tiếp và phương án liên lạc độc lập.

## 5. Chuẩn bị một test alert có thể truy vết

Một test alert nên có identity ổn định và không gây nhầm với incident thật:

~~~yaml
groups:
  - name: alert-pipeline-test
    rules:
      - alert: AlertPipelineDeliveryTest
        expr: vector(1)
        for: 0m
        labels:
          severity: test
          service: alert-pipeline
          environment: staging
          test_run_id: "game-day-2026-01"
        annotations:
          summary: "Kiểm thử đường gửi cảnh báo"
          description: "Test event dùng để đo detection, dispatch và delivery."
          runbook_url: "https://runbooks.example.invalid/alert-pipeline-test"
~~~

Đây là rule minh họa cho môi trường thử nghiệm; không đưa trực tiếp vào production. Trong hệ thống thật, hãy dùng test receiver và route riêng, hoặc một test harness có thể phát event với fingerprint/dedup key xác định. Không dùng nhãn có giá trị ngẫu nhiên không giới hạn trên metric lâu dài; test_run_id chỉ nên tồn tại trong phạm vi thử nghiệm và không làm tăng cardinality của monitoring metrics.

Ghi lại các timestamp theo cùng một chuẩn thời gian, ưu tiên UTC:

- t0: fault bắt đầu.
- t1: Prometheus đánh giá alert firing.
- t2: Alertmanager nhận alert.
- t3: notification attempt bắt đầu.
- t4: provider chấp nhận hoặc trả lỗi.
- t5: thiết bị nhận được notification nếu provider cung cấp delivery receipt.
- t6: người trực test ack.
- t7: fault được gỡ.
- t8: pipeline và backlog trở lại bình thường.

Không ghi token, webhook URL hoặc authorization header vào test log. Dùng test run ID, alert fingerprint đã được xử lý an toàn, receiver name và provider request ID nếu không nhạy cảm.

## 6. Kiểm thử gián đoạn mạng giữa Prometheus và Alertmanager

Đây là lỗi làm alert đã được đánh giá nhưng không đến được hệ thống routing. Trong môi trường thử nghiệm, tạo packet loss, latency hoặc partition giữa Prometheus test instance và Alertmanager test endpoint.

Các biến thể:

| Thử nghiệm | Fault | Điều cần quan sát |
|---|---|---|
| Latency | Tăng round-trip time | Dispatch latency và timeout |
| Packet loss | Mất một tỷ lệ packet | Retry, lỗi kết nối và độ trễ phục hồi |
| Connection refused | Endpoint không lắng nghe | Prometheus phát hiện lỗi gửi như thế nào |
| DNS failure | Không phân giải được hostname Alertmanager | DNS error, retry và thời gian phục hồi |
| Full partition | Không có route tới Alertmanager | Alert state ở Prometheus và hành vi khi kết nối trở lại |

Kỳ vọng cần xác minh theo phiên bản Prometheus đang dùng:

- Rule evaluation vẫn tiếp tục nếu Prometheus process và dữ liệu đầu vào còn khỏe.
- Lỗi gửi alert được quan sát trong log/metric của Prometheus.
- Khi kết nối phục hồi, alert còn firing được chuyển tiếp theo cơ chế sender/retry hiện hành.
- Alert đã resolved trong thời gian partition được xử lý đúng; không tạo page stale kéo dài ngoài policy.
- Không giả định mọi alert event được lưu bền vững vô thời hạn. Kiểm tra queue, retry, resend và giới hạn buffer của phiên bản thực tế.

Nếu alert firing rồi resolved hoàn toàn trong lúc mất kết nối, kết quả phụ thuộc vào trạng thái alert và cách sender đồng bộ khi reconnect. Hãy kiểm tra bằng test có thời gian rõ ràng: một alert vẫn firing khi mạng trở lại và một alert đã resolved trước khi mạng phục hồi.

## 7. Kiểm thử phân vùng mạng giữa các Alertmanager peer

Alertmanager HA thường chạy nhiều replica và trao đổi trạng thái qua cluster communication. Mục tiêu của thử nghiệm là xác minh hành vi khi peer mất liên lạc, không giả định cluster sẽ luôn gửi notification đúng một lần.

Thử nghiệm trong staging:

1. Xác nhận các peer healthy và cùng cluster membership.
2. Phát một test alert có group key ổn định.
3. Chặn traffic peer-to-peer giữa một replica và phần còn lại trong thời gian ngắn.
4. Gửi cùng alert tới các replica theo topology production.
5. Quan sát notification count, notification log/cluster health và receiver.
6. Khôi phục peer traffic.
7. Theo dõi trạng thái hội tụ và kiểm tra duplicate sau khi cluster ổn định.

Các kết quả cần ghi:

- Số notification gửi từ mỗi replica/receiver.
- Có duplicate page hoặc incident hay không.
- Thời gian peer phát hiện partition và thời gian hội tụ.
- Log lỗi gossip/cluster communication.
- Alert có bị mất hoặc gửi trễ sau khi peer reconnect không.

Trong một số tình huống partition, các replica có thể không chia sẻ kịp notification state và tạo notification trùng. Deduplication ở provider/gateway bằng group identity hoặc idempotency key có thể giảm tác động, nhưng phải kiểm tra semantics của integration. Không tuyên bố exactly-once nếu kiến trúc không có cơ chế và bằng chứng bảo đảm điều đó.

## 8. Kiểm thử mất một Alertmanager replica hoặc node

Mất một replica là thử nghiệm khác với partition peer. Có thể dừng một pod test, drain node thử nghiệm hoặc làm health check của replica thất bại trong namespace staging.

Kiểm tra:

- Prometheus còn endpoint Alertmanager khỏe để gửi tới không?
- Service discovery có loại endpoint không khỏe khỏi danh sách không?
- Replica còn lại có tiếp tục nhận và gửi notification không?
- Có notification bị gửi trùng khi replica quay lại không?
- Pod replacement có đọc đúng secret và cấu hình không?
- Readiness probe có phản ánh khả năng thực sự gửi notification không?
- Alertmanager cluster có hội tụ lại sau khi pod mới tham gia không?

Không chỉ kiểm tra pod status Running. Một pod có thể running nhưng không thể truy cập DNS, secret file hoặc provider. Readiness và synthetic test nên đo những điều kiện cần cho vai trò của nó, nhưng tránh phụ thuộc một lần gửi page thật tới người dùng.

## 9. Kiểm thử mất region

Mất region có blast radius lớn vì nhiều thành phần có thể cùng biến mất: Prometheus, Alertmanager, secret agent, NAT, DNS resolver, notification gateway và cả ứng dụng. Nếu toàn bộ monitoring đặt trong cùng region với service, hệ thống có thể mất khả năng quan sát chính sự cố đang xảy ra.

Một thiết kế chịu lỗi nên xác định:

- Monitoring nào chạy độc lập với region đang được giám sát?
- Có Prometheus/Alertmanager hoặc external monitoring ở region khác không?
- Region dự phòng có dữ liệu, rule và routing cần thiết không?
- Notification provider và secret store có truy cập được từ region dự phòng không?
- DNS, identity, KMS và egress có phụ thuộc region bị mất không?
- Ai nhận cảnh báo khi cả service owner và regional monitoring đều không khả dụng?

### Kịch bản thử nghiệm

| Bước | Hành động | Kết quả cần xác nhận |
|---|---|---|
| 1 | Baseline cả hai region healthy | Test alert được gửi qua đường chính |
| 2 | Cô lập monitoring hoặc workload ở region A trong staging | Region B vẫn quan sát được tín hiệu region A |
| 3 | Tạo alert test trong region A hoặc synthetic check từ ngoài | Alert được phát hiện từ failure domain độc lập |
| 4 | Làm provider/egress của region A unavailable | Đường gửi từ region B vẫn hoạt động |
| 5 | Khôi phục region A | Không tạo notification storm khi hai vùng đồng bộ lại |
| 6 | Đối soát alert firing/resolved và incident | Không bỏ sót sự kiện quan trọng; duplicate được định lượng |

Phân biệt hai mô hình:

- **Regional monitoring:** mỗi region tự giám sát và có thể gửi ra ngoài.
- **External/global monitoring:** hệ thống độc lập kiểm tra endpoint và nhận biết region không phản hồi.

Nên có cả hai khi criticality yêu cầu. External monitoring cần nằm ngoài failure domain của service, DNS, network egress và notification provider đang được kiểm thử.

## 10. Kiểm thử outage của notification provider

Provider có thể lỗi theo nhiều cách, không chỉ là HTTP 500:

| Loại lỗi | Ví dụ | Điều cần kiểm tra |
|---|---|---|
| Timeout | API không phản hồi | Request timeout, retry và backlog |
| 5xx | Provider trả lỗi server | Backoff, retry limit và failover |
| 429 | Rate limit/quota exceeded | Xử lý Retry-After, throttling và ưu tiên page |
| DNS | Không phân giải hostname provider | Detection, resolver độc lập và phục hồi |
| TLS | Certificate hết hạn hoặc handshake lỗi | Alert certificate/transport, không retry vô hạn |
| Authentication | Token hết hạn hoặc bị revoke | Phân loại 401/403 và cảnh báo owner |
| Provider outage | API/service không khả dụng | Đường gửi dự phòng có độc lập không |
| Delivery downstream | Provider nhận request nhưng push/voice không tới thiết bị | Delivery receipt và fallback channel |

Thử từng loại lỗi trong test provider hoặc proxy mô phỏng. Dùng test credential và receiver sandbox. Đừng revoke production token hoặc chặn endpoint provider thật nếu chưa có change/game-day được phê duyệt.

Cần ghi rõ sender phản ứng ra sao: retry ngay, exponential backoff, tạm dừng, chuyển sang provider khác hay đưa vào queue. Kiểm tra giới hạn retry và thời gian giữ notification. Không mặc định một API provider có durable queue hoặc retry vô hạn.

## 11. Thiết kế đường gửi dự phòng thực sự độc lập

Một provider thứ hai chỉ có ích nếu nó không cùng phụ thuộc vào failure domain của provider chính.

Đánh giá độc lập theo các chiều:

- Vendor/provider khác nhau.
- Network egress hoặc gateway khác nhau.
- Region và DNS dependency khác nhau.
- Secret store/identity path có thể truy cập khi region chính mất.
- Kênh tới người trực khác nhau, ví dụ push/app và voice/SMS.
- Ownership và escalation schedule có người chịu trách nhiệm.

Một mô hình phổ biến là Alertmanager gửi vào notification gateway nội bộ; gateway có queue, circuit breaker và policy failover sang provider B. Gateway phải có health check, durable storage nếu cần bảo đảm lưu trữ, idempotency và metric về trạng thái từng provider.

**Không giả định Alertmanager tự động chuyển sang receiver thứ hai khi receiver đầu tiên trả lỗi.** Một route có nhiều receiver hoặc continue=true thường có thể fan-out notification tới nhiều receiver; đó không phải điều kiện failover dựa trên kết quả gửi. Nếu cần “provider A lỗi thì mới gửi B”, hãy triển khai cơ chế đó trong notification gateway hoặc nền tảng on-call có hỗ trợ failover rõ ràng, rồi kiểm thử semantics.

Sơ đồ tham khảo:

~~~mermaid
flowchart TD
    A[Alertmanager HA] --> B[Notification gateway]
    B --> C{Provider A healthy?}
    C -- Có --> D[Provider A]
    C -- Không --> E[Provider B]
    D --> F[Delivery receipt / on-call]
    E --> F
    B --> G[Durable queue nếu yêu cầu]
    B --> H[Metrics và audit không chứa secret]
~~~

Nếu kiến trúc không có gateway, có thể cấu hình gửi song song tới hai kênh cho page critical. Khi đó chấp nhận rằng người trực có thể nhận duplicate và cần dedup/incident correlation ở nền tảng on-call. Chọn rõ giữa active-active fan-out và active-passive failover; không gọi hai mô hình này cùng một tên.

## 12. Retry, backoff, queue và duplicate

Khi provider tạm thời không khả dụng, retry có thể giúp notification được gửi sau khi dịch vụ phục hồi. Tuy nhiên, retry quá nhanh có thể làm outage nặng hơn hoặc tạo alert storm.

Một policy retry nên xác định:

- Timeout mỗi request.
- Lỗi nào retry được: timeout, 5xx, 429 hoặc lỗi mạng tạm thời.
- Lỗi nào cần can thiệp: 401/403, payload invalid, endpoint sai.
- Exponential backoff và jitter để tránh nhiều sender retry cùng lúc.
- Retry limit và thời gian giữ notification.
- Thứ tự ưu tiên giữa page critical và notification thông tin.
- Dead-letter queue hoặc nơi lưu sự kiện không gửi được nếu kiến trúc yêu cầu.
- Cách phát lại sau phục hồi và cách deduplicate.

Không retry vô hạn với credential sai hoặc payload không hợp lệ. Không bỏ notification critical chỉ vì queue đầy; cần capacity alert và chính sách ưu tiên. Nếu có queue, theo dõi cả depth và age của message cũ nhất, vì queue nhỏ nhưng một message đã nằm quá lâu vẫn có thể là lỗi nghiêm trọng.

Delivery thường có thể mang semantics at-least-once khi retry, do đó duplicate là khả năng phải kiểm thử. Dùng idempotency key ổn định theo alert group/incident nếu provider hoặc gateway hỗ trợ. Không dùng một test run ID mới cho mỗi retry, vì như vậy hệ thống sẽ coi mỗi lần thử là incident khác nhau.

## 13. Kiểm tra DNS, TLS, egress và secret dependency

Một provider có thể healthy nhưng sender không truy cập được do hạ tầng kết nối:

- DNS resolver của region bị lỗi hoặc trả địa chỉ cũ.
- Egress firewall/NAT/proxy chặn endpoint.
- TLS trust bundle hoặc certificate không hợp lệ.
- Secret manager không cấp token cho workload mới.
- Workload identity federation không hoạt động ở region dự phòng.
- Clock skew làm token hoặc certificate bị coi là hết hạn.
- Network policy chặn traffic từ namespace monitoring.

Hãy kiểm thử từng dependency trong staging. Khi tạo fault, ghi nhận lớp lỗi cụ thể thay vì chỉ ghi “provider unavailable”. Ví dụ, DNS failure khác HTTP 503; lỗi TLS khác token 401. Mỗi loại cần owner và runbook riêng.

Đường fallback phải kiểm tra các dependency tương tự. Nếu provider B dùng cùng DNS resolver, egress gateway hoặc secret store với provider A, một lỗi nền tảng có thể làm cả hai cùng mất.

## 14. Metrics và PromQL để quan sát độ tin cậy

Các metric sau là tên instrumentation minh họa; không phải tất cả đều có sẵn trong Alertmanager. Hãy export từ notification gateway hoặc integration wrapper:

- alert_delivery_attempts_total{provider,result}: số lần gửi theo provider và kết quả.
- alert_delivery_failures_total{provider,error_class}: số lần gửi thất bại.
- alert_delivery_latency_seconds{provider}: độ trễ tới provider acceptance.
- alert_delivery_queue_depth{queue}: số message đang chờ nếu có queue.
- alert_delivery_oldest_age_seconds{queue}: tuổi của message cũ nhất.
- alert_pipeline_heartbeat_timestamp_seconds{pipeline}: thời điểm heartbeat gần nhất.
- alert_notification_failover_total{from_provider,to_provider}: số lần chuyển provider.
- alert_notification_duplicates_total{provider}: số duplicate được nhận diện.

Tỷ lệ gửi thất bại trong 5 phút:

~~~promql
sum by (provider) (
  rate(alert_delivery_attempts_total{result="failed"}[5m])
)
/
clamp_min(
  sum by (provider) (
    rate(alert_delivery_attempts_total[5m])
  ),
  1
)
~~~

Độ tuổi notification cũ nhất đang chờ:

~~~promql
max by (queue) (
  alert_delivery_oldest_age_seconds
)
~~~

Phát hiện pipeline không gửi heartbeat:

~~~promql
time() - max by (pipeline) (
  alert_pipeline_heartbeat_timestamp_seconds
)
~~~

Số lần failover trong một giờ:

~~~promql
sum by (from_provider, to_provider) (
  increase(alert_notification_failover_total[1h])
)
~~~

Các query cần điều chỉnh theo labels và metric thực tế. Với failure ratio, khi không có request nào trong cửa sổ, mẫu số được clamp để tránh chia cho 0 nhưng kết quả không thay thế một alert riêng về absence/no traffic. Không dùng secret value, webhook URL hoặc token làm label. Giữ labels có cardinality thấp như provider, environment, region, result và error class.

## 15. Trình tự chạy một fault test

Một lần thử nghiệm hoàn chỉnh nên có các giai đoạn:

1. **Plan:** ghi giả thuyết, failure domain, test run ID, người điều khiển, người quan sát và tiêu chí dừng.
2. **Preflight:** xác minh test receiver, test alert, baseline, quyền và rollback.
3. **Baseline:** gửi test alert bình thường, ghi timestamp ở từng mốc.
4. **Inject:** tạo đúng một fault đã chọn, trong phạm vi được duyệt.
5. **Observe:** theo dõi alert state, logs, metrics, queue, provider receipt và ack.
6. **Evaluate:** so kết quả với detection/dispatch/acceptance/ack objective.
7. **Restore:** gỡ fault và xác nhận mọi kết nối/replica/provider trở lại healthy.
8. **Reconcile:** đối soát alert firing/resolved, notification backlog, duplicate và incident còn mở.
9. **Close:** lưu bằng chứng, ghi sai lệch và tạo remediation có owner/deadline.

Không tạo nhiều fault cùng lúc trong lần thử đầu. Khi từng failure mode đã được hiểu, có thể thử kết hợp có kiểm soát, ví dụ mất region đồng thời provider chính bị lỗi, để kiểm tra độc lập thực sự của đường dự phòng.

## 16. Ví dụ fault injection trong môi trường cô lập

Có thể dùng công cụ phù hợp với nền tảng:

- tc netem trong network namespace hoặc test pod để tạo delay/loss.
- Toxiproxy để mô phỏng latency, timeout và connection reset.
- Chaos Mesh hoặc LitmusChaos để thử network partition/pod failure trong Kubernetes.
- Fault injection của cloud provider để thử mất instance, zone hoặc đường mạng.
- Mock HTTP server/proxy để mô phỏng provider trả 429, 5xx hoặc timeout.

Ví dụ dùng tc netem trong một network namespace thử nghiệm:

~~~bash
# Chỉ chạy trong network namespace/test pod đã cô lập và được phê duyệt.
tc qdisc add dev eth0 root netem delay 200ms 50ms loss 10%

# Gỡ fault sau thử nghiệm.
tc qdisc del dev eth0 root
~~~

Tên interface và quyền cần thiết phụ thuộc môi trường. Lệnh này tác động lên interface được chỉ định; không chạy trên host hoặc interface production dùng chung. Trước khi thử phải xác minh lệnh gỡ fault hoạt động và có người giám sát.

Với provider giả lập, nên dùng proxy có thể chuyển giữa các response: thành công, timeout, 429, 500 và TLS failure. Đảm bảo proxy không ghi request header hoặc secret vào access log.

## 17. Ma trận thử nghiệm đề xuất

| ID | Fault | Thành phần chịu lỗi | Kết quả mong đợi |
|---|---|---|---|
| NET-01 | 10% packet loss Prometheus → Alertmanager | Network path | Lỗi gửi được ghi nhận; alert còn firing được chuyển sau phục hồi theo semantics đã đo |
| NET-02 | Full partition Prometheus → Alertmanager | Network path | Alert evaluation tiếp tục; có cảnh báo mất đường dispatch |
| NET-03 | Alertmanager peer partition | HA cluster | Partition được phát hiện; duplicate được đo; cluster hội tụ sau reconnect |
| NET-04 | Mất một Alertmanager pod | Compute/replica | Replica còn lại tiếp tục nhận và gửi |
| REG-01 | Cô lập monitoring region A | Region | Region B/external monitor phát hiện và gửi cảnh báo |
| REG-02 | Mất egress region A | NAT/firewall | Notification từ region độc lập vẫn đi được |
| REG-03 | Khôi phục region A | Recovery | Alert state hội tụ; không có backlog/duplicate ngoài policy |
| PROV-01 | Provider trả 500 | Provider API | Retry/backoff và fallback hoạt động theo policy |
| PROV-02 | Provider timeout | Provider API | Timeout được đo; queue/fallback không bị treo vô hạn |
| PROV-03 | Provider trả 429 | Rate limit | Tôn trọng Retry-After nếu có; không tạo retry storm |
| PROV-04 | DNS/TLS failure | Network/security | Lỗi được phân loại và route tới owner |
| PROV-05 | Credential bị revoke trong staging | Authentication | Auth failure được phát hiện; không log secret |
| PROV-06 | Provider chính outage | External service | Provider dự phòng nhận page trong mục tiêu |
| REC-01 | Provider chính phục hồi | Recovery | Traffic quay về theo policy; duplicate được dedup/đo |
| REC-02 | Queue backlog được phát lại | Gateway/queue | Thứ tự, tuổi message và idempotency được xác minh |

Ma trận cần bổ sung test cho từng region, từng provider và từng loại alert quan trọng. Không phải tất cả alert đều có cùng ưu tiên; page critical cần được kiểm tra riêng với warning và notification thông tin.

## 18. Kiểm tra fallback và tránh hiểu nhầm route

Trong Alertmanager, route quyết định receiver dựa trên labels và route tree. Một route có thể gửi notification tới nhiều receiver theo cấu hình, nhưng việc gửi tới receiver B khi receiver A thất bại không tự động xảy ra chỉ vì B nằm ở route tiếp theo.

Các cách triển khai fallback:

1. **Notification gateway:** gateway kiểm tra kết quả provider A rồi chuyển sang B khi điều kiện lỗi thỏa mãn.
2. **On-call provider có escalation/integration redundancy:** nền tảng quản lý nhiều kênh và xác nhận delivery/ack theo policy.
3. **Active-active fan-out:** gửi đồng thời tới hai provider cho page critical; chấp nhận duplicate và deduplicate ở incident layer.
4. **External dead-man monitoring:** một hệ thống độc lập phát hiện pipeline không gửi heartbeat hoặc test notification.

Hãy viết rõ mô hình đang dùng. Test phải chứng minh provider B thực sự được kích hoạt khi A lỗi, không chỉ chứng minh cả A và B đều có thể nhận một notification bình thường.

Nếu fallback chỉ hoạt động khi gateway phát hiện timeout, hãy kiểm tra timeout có phù hợp và không quá dài. Nếu provider trả 429 hoặc 401, gateway cần phân loại lỗi để tránh retry không hiệu quả. Khi provider chính phục hồi, chính sách quay lại primary phải tránh đổi qua lại liên tục giữa hai provider.

## 19. Xác minh recovery và đối soát notification

Sau khi gỡ fault, đừng kết thúc thử nghiệm chỉ vì health check chuyển xanh.

Cần xác nhận:

- Prometheus gửi được alert tới mọi Alertmanager endpoint cần thiết.
- Alertmanager peers đã kết nối và đồng bộ trạng thái.
- Notification gateway/queue không còn backlog vượt ngưỡng.
- Provider chính và dự phòng có trạng thái đúng theo policy.
- Alert firing/resolved được xử lý đúng, không còn notification stale.
- Incident test đã được ack/resolve/close.
- Duplicate và retry được đối soát bằng test run ID hoặc provider request ID.
- Không còn network rule, proxy fault, silence hoặc maintenance override sót lại.
- Secret, test receiver và credential tạm được thu hồi theo kế hoạch.
- Dashboard và alert giám sát pipeline đã trở lại bình thường.

Nếu notification bị trễ trong lúc outage, quyết định có phát lại hay không phải theo severity và tuổi sự kiện. Một page critical còn giá trị có thể cần gửi lại; một warning cũ đã resolved có thể chỉ cần ghi nhận. Tránh replay toàn bộ queue mà không phân loại, vì điều đó có thể tạo storm ngay sau khi provider phục hồi.

## 20. Bằng chứng và báo cáo sau thử nghiệm

Mỗi thử nghiệm nên lưu một báo cáo ngắn, có thể so sánh qua các lần chạy:

| Trường | Nội dung |
|---|---|
| Test ID | Mã duy nhất cho game day |
| Hypothesis | Điều gì dự kiến vẫn hoạt động khi fault xảy ra |
| Scope | Namespace, service, region, peer hoặc provider bị tác động |
| Start/end | Timestamp UTC của fault |
| Injection | Công cụ và tham số fault |
| Detection | Thời điểm alert/synthetic check phát hiện |
| Dispatch | Thời điểm Alertmanager/gateway bắt đầu gửi |
| Provider result | Accepted, timeout, 429, 5xx hoặc auth failure |
| Human ack | Thời điểm test responder xác nhận |
| Duplicate/loss | Số duplicate và số event không tới receiver hợp lệ |
| Recovery | Thời điểm network/region/provider và queue ổn định |
| Deviations | Kết quả khác với mục tiêu |
| Remediation | Owner, deadline và cách xác minh sửa lỗi |

Không đưa secret, raw authorization header hoặc webhook URL vào báo cáo. Dùng provider request ID và secret reference nếu cần truy vết.

## 21. Các lỗi thiết kế thường bị phát hiện qua fault test

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Monitoring chỉ nằm trong region đang giám sát | Mất region đồng thời mất khả năng phát hiện | External/global monitoring hoặc monitoring độc lập |
| Hai provider dùng cùng egress/DNS | Một lỗi mạng làm cả hai cùng mất | Tách failure domain và test đường đi thực tế |
| Cho rằng route thứ hai là fallback | Provider chính lỗi nhưng provider dự phòng không được gọi | Gateway/on-call failover có điều kiện rõ |
| Không đo provider acceptance và human ack riêng | Dashboard xanh giả hoặc không xác định được lỗi nằm ở đâu | SLI theo từng mốc |
| Không thử peer partition | Duplicate notification khi HA split | Game day peer isolation và dedup |
| Giả định queue bền vững | Alert mất khi sender/provider outage kéo dài | Xác minh delivery contract, buffer và retention |
| Retry không backoff | Làm provider outage nặng hơn | Exponential backoff, jitter, retry limit |
| Không có no-data/heartbeat alert | Pipeline chết im lặng | Dead-man monitoring độc lập |
| Replay toàn bộ backlog sau outage | Notification storm sau phục hồi | Phân loại severity, TTL và dedup |
| Dùng test page vào lịch trực thật | Đánh thức người không tham gia thử nghiệm | Sandbox schedule, test channel và người nhận đã báo trước |

## 22. Checklist trước khi kết thúc game day

- [ ] Phạm vi fault và failure domain đã được phê duyệt.
- [ ] Có test receiver, test alert, test run ID và kênh liên lạc độc lập.
- [ ] Baseline detection, dispatch, provider acceptance và ack đã được ghi.
- [ ] Có điều kiện dừng và rollback đã kiểm tra.
- [ ] Đã thử mạng Prometheus → Alertmanager.
- [ ] Đã thử Alertmanager peer partition và mất replica.
- [ ] Đã thử mất region từ một failure domain độc lập.
- [ ] Đã thử provider timeout, 5xx, 429, DNS/TLS và authentication failure.
- [ ] Đã chứng minh fallback thực sự được kích hoạt khi provider chính lỗi.
- [ ] Đã đo duplicate, notification loss, queue depth/age và failover time.
- [ ] Đã khôi phục network, region, peer, provider và secret access.
- [ ] Đã đối soát firing/resolved, replay, duplicate và incident test.
- [ ] Đã gỡ mọi fault, silence, proxy rule và credential tạm.
- [ ] Có remediation owner/deadline cho từng sai lệch.

## Kết luận

Độ tin cậy của alert pipeline chỉ được chứng minh khi hệ thống vẫn phát hiện và chuyển cảnh báo qua các failure domain độc lập trong điều kiện mạng gián đoạn, mất region hoặc notification provider outage. Hãy kiểm thử riêng từng chặng, phân biệt provider acceptance với human acknowledgement, đo duplicate và delivery loss, đồng thời xác minh fallback thực sự được kích hoạt. Fault injection phải có phạm vi, điều kiện dừng, rollback và người giám sát. Sau khi phục hồi, đối soát queue và alert state để tránh bỏ sót page hoặc tạo storm. Các lần game day có bằng chứng và remediation rõ ràng sẽ biến giả định về HA thành khả năng vận hành đã được kiểm chứng.
