# Phân tích nguyên nhân gốc cùng yếu tố làm sự cố lan rộng

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt nguyên nhân khởi phát, điều kiện góp phần, cơ chế khuếch đại và hậu quả của một sự cố reliability.
- Dựng timeline và sơ đồ phụ thuộc từ log, metric, trace, event vận hành và bằng chứng dữ liệu.
- Dùng 5 Whys, fault tree, fishbone và phân tích đường lan truyền đúng phạm vi, tránh kết luận đơn giản hóa.
- Nhận diện retry storm, queue buildup, resource exhaustion, shared dependency và failover interaction làm tăng blast radius.
- Kiểm tra giả thuyết nguyên nhân bằng bằng chứng, đối chứng và thử nghiệm có kiểm soát.
- Chuyển kết quả RCA thành biện pháp phòng ngừa, phát hiện, giới hạn tác động và phục hồi có thể kiểm chứng.
- Thiết kế bài reliability test để xác minh các yếu tố khuếch đại đã được giảm thiểu.

## 1. Mục đích của phân tích nguyên nhân gốc

Khi một dịch vụ gặp sự cố, việc khôi phục dịch vụ là ưu tiên đầu tiên. Sau khi tác động đã được kiểm soát, đội kỹ thuật cần hiểu vì sao sự cố xảy ra, vì sao hệ thống phản ứng theo cách đã quan sát và yếu tố nào khiến tác động lan rộng hơn dự kiến.

**Root Cause Analysis (RCA)** là quá trình thu thập bằng chứng và xây dựng lời giải thích có thể kiểm chứng cho một sự cố. RCA không chỉ tìm một dòng code hoặc một thao tác con người để quy trách nhiệm. Trong hệ thống phân tán, sự cố thường hình thành từ nhiều điều kiện cùng tồn tại: một dependency chậm, timeout chưa phù hợp, retry đồng bộ, queue không giới hạn và thiếu cơ chế load shedding. Mỗi yếu tố có thể chưa gây outage khi đứng riêng, nhưng kết hợp lại tạo thành một chuỗi khuếch đại.

Phân tích tốt cần trả lời:

1. Sự kiện nào khởi phát chuỗi sự cố?
2. Cơ chế kỹ thuật nào biến sự kiện đó thành lỗi người dùng hoặc lỗi dữ liệu?
3. Vì sao hệ thống không cô lập được tác động ở phạm vi nhỏ?
4. Những tín hiệu nào đã xuất hiện trước khi tác động đạt đỉnh?
5. Biện pháp nào có thể ngăn sự cố, phát hiện sớm, giảm blast radius hoặc phục hồi nhanh hơn?
6. Bằng chứng nào sẽ chứng minh biện pháp đó thực sự hiệu quả?

RCA có giá trị khi nó tạo ra một mô hình nguyên nhân đủ cụ thể để kiểm tra và các hành động cải thiện có thể đo lường. Một kết luận như “do quá tải” hoặc “do con người thao tác sai” thường chưa đủ, vì chưa giải thích cơ chế tạo quá tải hoặc điều kiện khiến một thao tác có thể gây tác động lớn.

## 2. Phân biệt nguyên nhân khởi phát, điều kiện góp phần và yếu tố khuếch đại

Không nên gộp mọi sự kiện trong incident thành một “root cause” duy nhất. Có thể chia thành các lớp:

- **Trigger / initiating event:** sự kiện khởi phát, chẳng hạn một node mất kết nối, release mới được triển khai hoặc certificate hết hạn.
- **Latent condition:** điều kiện tồn tại từ trước nhưng chưa gây sự cố, chẳng hạn connection pool không có giới hạn phù hợp hoặc thiếu capacity headroom.
- **Propagation mechanism:** cơ chế truyền lỗi sang thành phần khác, chẳng hạn timeout làm request giữ thread và connection lâu hơn.
- **Amplifier:** yếu tố làm số lượng lỗi, thời gian phục hồi hoặc phạm vi ảnh hưởng tăng lên, chẳng hạn retry không có jitter hoặc queue không giới hạn.
- **Detection/response gap:** thiếu cảnh báo, runbook hoặc quyền truy cập làm thời gian phát hiện và xử lý kéo dài.
- **Impact:** hậu quả quan sát được như request thất bại, dữ liệu lệch, backlog, vi phạm SLO hoặc mất khả năng phục vụ.

Ví dụ: một database replica bị chậm có thể là trigger. Service giữ connection chờ quá lâu là điều kiện góp phần. Client retry đồng loạt là amplifier. Queue không có giới hạn làm backlog tích tụ. Alert chỉ theo dõi CPU nên phát hiện muộn. Kết quả là API timeout trên nhiều endpoint, dù sự kiện ban đầu chỉ xảy ra ở một replica.

Phân lớp giúp tránh kết luận sai rằng chỉ cần sửa trigger là đủ. Nếu database replica lỗi lần nữa nhưng retry, bulkhead và load shedding đã được cải thiện, tác động có thể được giới hạn đáng kể.

## 3. Mô hình chuỗi sự cố và blast radius

Một incident có thể được mô tả như một chuỗi quan hệ nhân quả:

```text
Trigger
  |
  v
Thành phần đầu tiên suy giảm
  |
  v
Timeout / lỗi / latency tăng
  |
  v
Retry và công việc chờ tích tụ
  |
  v
Thread, connection, memory hoặc queue cạn
  |
  v
Dependency khác bị ảnh hưởng
  |
  v
Nhiều luồng nghiệp vụ vi phạm SLO
  |
  v
Phục hồi chậm do backlog và trạng thái không nhất quán
```

Đây là một mô hình minh họa, không phải trình tự bắt buộc. Một số thành phần có thể suy giảm đồng thời hoặc tạo vòng phản hồi. Cần dựng timeline thực tế thay vì áp mô hình sẵn có lên mọi incident.

**Blast radius** là phạm vi thành phần, dữ liệu, request, người dùng hoặc chức năng bị ảnh hưởng. Khi phân tích, đo blast radius theo nhiều chiều:

- Số service, region, zone, node hoặc tenant bị ảnh hưởng.
- Số request và giao dịch lỗi, timeout, retry hoặc bị từ chối.
- Số bản ghi/event bị thiếu, trùng hoặc sai trạng thái.
- Thời gian gián đoạn và thời gian backlog trở về bình thường.
- Số luồng nghiệp vụ quan trọng vi phạm SLO.
- Phạm vi quyền truy cập hoặc dữ liệu bị ảnh hưởng.

Không chỉ dùng số lượng HTTP 5xx làm đại diện cho toàn bộ tác động. Một API có thể trả `200` nhưng tạo side effect sai; một queue có thể không báo lỗi nhưng oldest-message age tăng tới mức nghiệp vụ không còn hữu ích.

## 4. Thu thập bằng chứng trước khi hình thành kết luận

### 4.1 Bảo toàn timeline

Ghi các mốc quan trọng theo UTC, gồm:

- Thời điểm tín hiệu bất thường đầu tiên xuất hiện.
- Thời điểm người dùng hoặc synthetic monitor bắt đầu gặp lỗi.
- Deployment, config change, autoscaling, failover hoặc maintenance gần thời điểm đó.
- Thời điểm alert được phát, được nhận và incident được khai báo.
- Các thao tác giảm tác động, rollback, restart, failover hoặc load shedding.
- Thời điểm SLI bắt đầu hồi phục và thời điểm nghiệp vụ ổn định hoàn toàn.

Đồng hồ giữa các node có thể lệch. Không kết luận thứ tự nhân quả chỉ dựa trên timestamp log. Kết hợp correlation ID, trace parent-child, transaction ID, sequence, broker offset và commit position. Với một process, monotonic clock có thể dùng để đo duration; không so sánh trực tiếp monotonic value giữa các máy.

### 4.2 Nguồn bằng chứng

| Nguồn | Dữ liệu hữu ích | Câu hỏi hỗ trợ |
| --- | --- | --- |
| Metrics | Request rate, error rate, p95/p99, queue depth, CPU, memory, pool wait | Điều gì thay đổi trước và trong incident? |
| Logs | Exception, retry, timeout, state transition, config/release ID | Thành phần nào báo lỗi và theo thứ tự nào? |
| Distributed traces | Span duration, dependency call, retry, correlation ID | Thời gian bị tiêu tốn ở đâu trong request path? |
| Runtime profiles | CPU profile, heap, thread dump, GC, file descriptor | Tài nguyên hoặc đoạn code nào trở thành bottleneck? |
| Platform events | Pod restart, node pressure, DNS, load balancer, autoscaling | Hạ tầng đã thay đổi như thế nào? |
| Database/broker | Commit, lock wait, replication lag, LSN, offset, consumer lag | Dữ liệu và công việc đã tiến tới đâu? |
| Change records | Deployment, feature flag, config, certificate, maintenance | Thay đổi nào có liên quan về thời gian và phạm vi? |
| Business ledger | Transaction ID, idempotency key, payment/order state | Tác động thực tế tới nghiệp vụ là gì? |

Giữ lại bằng chứng có liên quan trước khi log rotate hoặc metric retention xóa dữ liệu. Tôn trọng quyền truy cập và loại bỏ bí mật, token, payload nhạy cảm khỏi bản báo cáo.

### 4.3 Phân biệt quan sát với suy luận

Trong báo cáo, đánh dấu rõ:

- **Observed:** trực tiếp thấy trong metric, log, trace hoặc dữ liệu.
- **Inferred:** suy luận từ nhiều bằng chứng nhưng chưa quan sát trực tiếp.
- **Hypothesis:** giả thuyết cần thử nghiệm thêm.
- **Unknown:** chưa có dữ liệu đủ để kết luận.

Ví dụ: “CPU throttling tăng từ 10:04” là quan sát nếu metric chứng minh. “Throttling làm request timeout” là suy luận cần trace/timing hỗ trợ. “Một vòng retry đã làm database quá tải” là giả thuyết cho tới khi có bằng chứng về retry volume, database QPS và quan hệ thời gian.

## 5. Dựng timeline và sơ đồ phụ thuộc

### 5.1 Timeline theo sự kiện

Một timeline có thể gồm các cột:

| Thời điểm | Thành phần | Sự kiện quan sát | Tác động | Nguồn bằng chứng |
| --- | --- | --- | --- | --- |
| 10:00:00 | Database | Replication lag bắt đầu tăng | Một số read chậm | DB metric |
| 10:00:20 | API service | Timeout dependency tăng | p99 tăng | Trace/metric |
| 10:00:35 | Client | Retry rate tăng | Arrival rate hiệu dụng tăng | Gateway log |
| 10:01:00 | Worker pool | Active worker đạt giới hạn | Queue age tăng | Runtime metric |
| 10:02:00 | API service | Connection pool wait tăng | Nhiều endpoint timeout | Pool metric |
| 10:04:00 | SLO monitor | Error budget burn vượt ngưỡng | Incident được khai báo | Alert event |

Thời điểm trên chỉ minh họa cách trình bày. Timeline thực tế cần đối chiếu clock offset, trace ID và event sequence.

### 5.2 Sơ đồ dependency

Vẽ đường đi của request và các thành phần dùng chung. Ví dụ:

```text
Mobile / Web clients
        |
        v
    API Gateway
        |
        v
    Order Service ------> Cache
        |                   |
        v                   v
    Order DB             Catalog DB
        |
        +------> Message Broker ------> Worker
                                  |
                                  v
                           Payment Provider
```

Sơ đồ cần thể hiện timeout, retry, queue, pool, circuit breaker, ownership và failure domain nếu các yếu tố đó có liên quan. Một dependency được dùng chung bởi nhiều service có thể trở thành điểm khuếch đại; một sự cố nhỏ tại đó có thể ảnh hưởng nhiều luồng nghiệp vụ.

## 6. Các yếu tố thường làm sự cố lan rộng

### 6.1 Retry storm và timeout không phù hợp

Khi dependency chậm, client hoặc service gọi có thể timeout rồi retry. Nếu nhiều lớp cùng retry, một request logic có thể tạo ra nhiều lần gọi vật lý. Retry đồng bộ không có jitter khiến các request thử lại cùng lúc, tạo burst mới đúng khi dependency đang phục hồi.

Các dấu hiệu:

- Retry attempt tăng nhanh hơn request logic ban đầu.
- Cùng transaction/correlation ID có nhiều lần gọi lặp.
- Dependency QPS tăng dù user traffic không tăng tương ứng.
- Timeout và latency tăng ở nhiều tầng.
- Recovery bị kéo dài do retry tiếp tục sau khi lỗi gốc đã giảm.

Biện pháp:

- Deadline end-to-end và timeout theo dependency.
- Retry hữu hạn, exponential backoff và jitter.
- Phân loại lỗi retryable và non-retryable.
- Idempotency key cho thao tác có side effect.
- Circuit breaker và retry budget.
- Hủy công việc khi deadline hết hạn nếu có thể.

### 6.2 Queue không giới hạn và backlog

Nếu arrival rate lớn hơn completion rate trong thời gian đủ dài, queue tăng. Queue giữ request/message lâu hơn, chiếm memory và có thể làm dữ liệu hết hạn trước khi được xử lý. Một queue không giới hạn biến quá tải tạm thời thành sự cố kéo dài.

Theo dõi cả depth và age. Queue depth thấp không loại trừ một message bị kẹt; queue depth cao nhưng drain nhanh có thể chỉ là burst đã được kiểm soát. Cần đo arrival rate, completion rate, oldest age, retry và dead-letter.

Biện pháp:

- Queue capacity hữu hạn và admission control.
- Backpressure hoặc load shedding.
- Giới hạn concurrency theo dependency.
- Ưu tiên công việc quan trọng và trì hoãn công việc không thiết yếu.
- Dead-letter và poison-message handling có quy trình.
- Capacity đủ cho recovery backlog, không chỉ steady state.

### 6.3 Resource exhaustion

Một request chậm có thể giữ thread, connection, memory hoặc file descriptor lâu hơn. Khi số request in-flight tăng, tài nguyên cạn và những request không liên quan cũng bị ảnh hưởng.

Các tài nguyên cần xem:

- CPU quota, run queue và throttling.
- Heap, RSS, allocation rate và GC pause.
- Thread pool, event loop và lock contention.
- Database/cache connection pool và pending borrower.
- Socket, file descriptor và ephemeral port.
- Queue memory, buffer và disk space.

Tăng pool size không luôn là cách sửa đúng. Nếu database đã bão hòa, tăng connection có thể làm contention nặng hơn. Cần xác định tài nguyên nào bị giới hạn và vì sao demand tăng.

### 6.4 Shared dependency và common-cause failure

Nhiều service có thể phụ thuộc cùng một DNS resolver, identity provider, database cluster, KMS, network path hoặc message broker. Khi dependency dùng chung gặp lỗi, nhiều service cùng suy giảm. Đây là common-cause failure; việc mỗi service có nhiều replica không giúp nếu tất cả replica dùng chung failure domain.

Hãy kiểm tra:

- Dependency có nằm ở cùng region/zone hoặc cùng control plane không?
- Replica có thực sự độc lập về network, storage và credential không?
- Một lỗi DNS/KMS/IAM có thể chặn cả failover không?
- Có giới hạn concurrency hoặc bulkhead giữa các tenant/service không?
- Có fallback an toàn hoặc cache dữ liệu cần thiết không?

### 6.5 Failover và recovery tạo tải thứ cấp

Failover có thể chuyển traffic tới số replica ít hơn, tạo tải cao hơn trên mỗi instance. Replica mới có cache lạnh, connection pool chưa warm hoặc replication chưa bắt kịp. Sau khi khôi phục, backlog replay có thể tạo một burst khác.

Các yếu tố khuếch đại:

- Tự động retry trong lúc topology đang thay đổi.
- DNS/client cache khiến traffic tiếp tục tới endpoint cũ.
- Cold cache và warm-up đồng loạt.
- Consumer replay quá rộng hoặc thiếu idempotency.
- Autoscaling phản ứng chậm hoặc scale theo metric sai.
- Recovery site có capacity thấp hơn production.

Kiểm thử failover cần bao gồm tải sau chuyển đổi, không chỉ chứng minh leader mới được bầu hoặc endpoint mới trả lời.

### 6.6 Thiếu observability và chậm ra quyết định

Nếu alert chỉ dựa vào CPU hoặc HTTP 5xx, incident có thể không được phát hiện khi queue age hoặc business failure đã tăng. Nếu không có trace/correlation ID, đội ứng phó khó tìm dependency gây chậm. Nếu runbook thiếu quyền KMS hoặc thông tin writer, thời gian phục hồi kéo dài.

Đây là các yếu tố góp phần làm tăng impact và RTO, dù không phải trigger ban đầu. RCA cần xem xét cả thiết kế kỹ thuật lẫn khả năng phát hiện và vận hành.

## 7. Phương pháp RCA và khi nào nên dùng

### 7.1 5 Whys

5 Whys là kỹ thuật đặt câu hỏi “vì sao?” nhiều lần để đi từ triệu chứng tới cơ chế sâu hơn. Không bắt buộc đúng năm câu hỏi; dừng khi đã có nguyên nhân có thể kiểm chứng và hành động cụ thể.

Ví dụ:

1. Vì sao checkout timeout? Vì order service không lấy được connection database trong deadline.
2. Vì sao pool hết connection? Vì request chậm giữ connection lâu và retry làm số request in-flight tăng.
3. Vì sao request chậm? Vì database query bị lock wait sau một batch update.
4. Vì sao batch update ảnh hưởng request online? Vì workload batch và online dùng chung pool/DB capacity, không có giới hạn cạnh tranh.
5. Vì sao không phát hiện trước? Vì test maintenance không chạy batch cùng peak traffic và alert không theo dõi pool wait.

Chuỗi này tạo giả thuyết về lock contention, shared capacity và thiếu test/alert. Mỗi bước cần bằng chứng. Nếu log không chứng minh batch gây lock, không được coi chuỗi hỏi đáp là sự thật.

Giới hạn của 5 Whys: có thể dẫn tới một đường nguyên nhân tuyến tính trong khi incident có nhiều nhánh; câu trả lời phụ thuộc kiến thức người tham gia; và dễ dừng ở “lỗi con người”. Dùng nó kết hợp timeline, dependency graph hoặc fault tree.

### 7.2 Fishbone / Ishikawa

Fishbone nhóm nguyên nhân tiềm năng theo các chiều để tránh bỏ sót:

- **People/Process:** thao tác, phân quyền, runbook, phê duyệt, lịch bảo trì.
- **Application:** code path, concurrency, timeout, retry, memory và thread.
- **Infrastructure:** CPU, disk, network, node, zone, orchestrator.
- **Dependency/Data:** database, cache, broker, schema, replication, consistency.
- **Configuration:** pool size, quota, TTL, circuit breaker, autoscaling.
- **Observability:** metric, log, trace, alert và retention.

Fishbone tạo danh sách giả thuyết, không chứng minh nguyên nhân. Sau khi liệt kê, xếp ưu tiên theo bằng chứng, khả năng giải thích timeline và mức tác động nếu giả thuyết đúng.

### 7.3 Fault tree analysis

Fault tree bắt đầu từ một sự kiện đỉnh (top event), chẳng hạn “checkout không thể hoàn tất”, rồi phân rã các điều kiện cần để sự kiện xảy ra. Dùng cổng AND/OR để mô tả quan hệ logic.

Ví dụ đơn giản:

```text
Top event: Checkout không hoàn tất
          OR
   +------+------+
   |             |
API timeout   Business state invalid
   OR             OR
  +---+         +---+
DB slow       Payment unknown
  OR          Inventory mismatch
Retry storm
```

Fault tree hữu ích khi muốn tìm tổ hợp điều kiện gây lỗi và xác định lớp phòng vệ. Nhưng cần tránh mô hình hóa quá đơn giản; quan hệ thực tế có thể phụ thuộc thời gian, tải và trạng thái.

### 7.4 Causal graph và counterfactual

Một causal graph thể hiện biến nào ảnh hưởng biến nào, có thể có nhánh và vòng phản hồi. Counterfactual đặt câu hỏi: nếu một yếu tố không xảy ra, impact có còn xuất hiện không? Ví dụ, nếu retry có jitter và giới hạn, database có còn bị quá tải khi replica chậm không?

Counterfactual là cách kiểm tra giả thuyết, không phải bằng chứng tự thân. Có thể dùng replay dữ liệu, test environment, feature flag hoặc controlled experiment để thay đổi một yếu tố và so sánh kết quả.

## 8. Phân biệt tương quan và quan hệ nhân quả

Hai metric tăng cùng lúc chưa chứng minh metric này gây ra metric kia. CPU và latency có thể cùng tăng vì traffic burst; CPU không nhất thiết là nguyên nhân gốc. Retry rate và database QPS có thể cùng tăng, nhưng cần xác định retry có thực sự tạo thêm QPS hay database slow làm cả hai tăng.

Để đánh giá quan hệ nhân quả:

1. Xác định thứ tự thời gian và cơ chế hợp lý.
2. Tìm trace/log/metric ở cấp request hoặc transaction.
3. So sánh nhóm bị ảnh hưởng với nhóm không bị ảnh hưởng.
4. Kiểm soát biến gây nhiễu như release, payload, region và traffic mix.
5. Thay đổi một yếu tố trong môi trường thử nghiệm để xem kết quả có thay đổi theo dự đoán không.
6. Lặp lại hoặc dùng dữ liệu độc lập để xác minh.

Ví dụ, nếu chỉ một zone có latency tăng, còn các zone khác có cùng release và workload vẫn bình thường, giả thuyết về network path hoặc node pool ở zone đó mạnh hơn giả thuyết lỗi code chung. Tuy nhiên, cần kiểm tra traffic routing và dependency placement trước khi kết luận.

## 9. Ví dụ phân tích sự cố lan rộng: dependency chậm gây retry storm

Giả sử một API đặt hàng gọi service tồn kho và service thanh toán. Một đợt latency tăng tại service tồn kho xuất hiện trong giờ cao điểm.

**Triệu chứng quan sát:**

- p99 của API đặt hàng tăng từ 300 ms lên 8 giây.
- Timeout ở order service tăng.
- Retry count tăng nhiều lần so với số request logic.
- Thread pool và connection pool đạt giới hạn.
- Queue age tăng, một số payment request ở trạng thái unknown.
- Các endpoint không trực tiếp gọi tồn kho cũng bắt đầu timeout vì dùng chung pool.

**Giả thuyết nguyên nhân:**

1. Inventory service chậm là trigger.
2. Timeout của caller dài hơn deadline người dùng, khiến thread và connection bị giữ.
3. Retry ở nhiều lớp thiếu jitter và không có retry budget, làm QPS tăng.
4. Order service dùng chung thread/connection pool cho các endpoint khác nhau.
5. Queue không có giới hạn nên backlog tiếp tục tăng.
6. Alert chỉ dựa trên CPU nên phát hiện sau khi pool và queue đã bão hòa.

**Bằng chứng cần kiểm tra:**

- Trace cho thấy thời gian chờ inventory chiếm phần lớn latency.
- Gateway/service log cho thấy cùng correlation/transaction ID có nhiều attempt.
- Pool metric cho thấy pending borrower và wait time tăng trước khi endpoint khác lỗi.
- Queue metric cho thấy arrival rate vượt completion rate.
- Inventory service log/metric xác định nguyên nhân latency ban đầu.
- Payment ledger phân loại giao dịch confirmed và unknown.

**Biện pháp:**

- Deadline propagation và timeout ngắn hơn ngân sách request.
- Retry chỉ cho lỗi retryable, có exponential backoff, jitter và retry budget.
- Circuit breaker và bulkhead riêng cho inventory.
- Queue hữu hạn, admission control và load shedding.
- Idempotency key và reconciliation cho payment unknown.
- Alert theo dependency latency, pool wait, queue age và business failure.

**Cách xác minh:**

Chạy lại cùng workload với inventory latency được tăng có kiểm soát. So sánh số lần gọi vật lý trên mỗi request logic, p99, pool wait, queue age, payment duplicate và thời gian phục hồi. Sau khi áp dụng biện pháp, fault tương tự vẫn có thể làm inventory chậm, nhưng blast radius của order service cần nhỏ hơn và hệ thống phải phục hồi trong giới hạn đã định.

## 10. Phân tích dữ liệu và side effect trong RCA

Incident không chỉ là lỗi availability. Một hệ thống có thể tiếp tục trả response nhưng tạo dữ liệu sai, mất event hoặc xử lý nghiệp vụ lặp.

Hãy dùng transaction ledger hoặc audit source độc lập để đối chiếu:

- Transaction ID và idempotency key.
- Trạng thái acknowledgment: confirmed, accepted, rejected hoặc unknown.
- Database commit position/LSN và broker offset.
- Outbox event, consumer checkpoint và dead-letter.
- Payment reference, order state, inventory reservation và object version.
- Missing, duplicate, state mismatch và out-of-order operation.

Phân biệt giao dịch đã được xác nhận bền vững với request chỉ mới gửi hoặc chưa rõ kết quả. Nếu response bị mất sau commit, retry mù có thể tạo duplicate. Nếu message được ack trước khi output bền vững, công việc có thể mất khi worker dừng.

Khi RCA kết luận “không mất dữ liệu”, cần nêu nguồn bằng chứng, phạm vi đối chiếu và giới hạn. Row count hoặc một dashboard xanh không đủ chứng minh không có giao dịch thiếu.

## 11. Từ RCA tới biện pháp cải thiện

Một RCA nên tạo ra các lớp hành động khác nhau. Không chỉ sửa trigger; cần xem xét cả cách hệ thống ngăn, phát hiện, giới hạn và phục hồi.

| Lớp kiểm soát | Mục tiêu | Ví dụ hành động |
| --- | --- | --- |
| Prevent | Giảm khả năng trigger xảy ra | Sửa bug, capacity planning, config validation, schema compatibility. |
| Detect | Phát hiện sớm trước khi impact lan rộng | Alert dependency latency, queue age, pool wait, error budget burn. |
| Contain | Giới hạn blast radius | Bulkhead, circuit breaker, bounded queue, tenant isolation, load shedding. |
| Recover | Đưa dịch vụ và dữ liệu về trạng thái đúng | Failover, replay idempotent, reconciliation, restore drill, runbook. |
| Learn | Giảm khả năng tái diễn và cải thiện response | Game day, chaos test, review alert/runbook và theo dõi action item. |

Mỗi action item cần:

- Vấn đề cụ thể mà nó xử lý.
- Owner và thời hạn.
- Mức ưu tiên theo xác suất/tác động.
- Cách xác minh hoàn thành.
- Metric hoặc test chứng minh hiệu quả.
- Rủi ro mới hoặc trade-off do thay đổi tạo ra.

Ví dụ, “tăng timeout” không phải hành động đủ cụ thể nếu chưa nêu timeout nào, vì sao, ngân sách end-to-end ra sao và test nào xác minh. Tăng timeout có thể làm request giữ tài nguyên lâu hơn và khuếch đại sự cố. Một action tốt hơn có thể là truyền deadline end-to-end, giới hạn retry và kiểm tra pool/queue trong kịch bản dependency chậm.

## 12. Thiết kế reliability test từ giả thuyết RCA

Sau khi có mô hình nguyên nhân, chuyển từng giả thuyết quan trọng thành một test có thể bác bỏ.

### 12.1 Xác định giả thuyết và dự đoán

Ví dụ:

> Khi dependency tồn kho tăng latency, retry không giới hạn làm QPS tới dependency tăng theo bội số và làm pool của order service cạn. Nếu giới hạn retry, thêm jitter và bulkhead, cùng fault sẽ không làm các endpoint độc lập bị ảnh hưởng.

Dự đoán có thể đo:

- Physical attempts / logical request giảm.
- Pool wait và queue age không vượt guardrail.
- Error rate của endpoint không phụ thuộc tồn kho không tăng đáng kể.
- Business transaction không bị duplicate.
- Sau khi dependency phục hồi, backlog drain trong thời gian mục tiêu.

### 12.2 Ma trận thử nghiệm

| Fault | Yếu tố khuếch đại cần kiểm tra | Bằng chứng mong đợi |
| --- | --- | --- |
| Dependency latency tăng | Retry storm, timeout dài, pool exhaustion | Attempt ratio, p99, pool wait, queue age. |
| Dependency trả 5xx | Retry policy và circuit breaker | Retry budget, breaker transition, downstream QPS. |
| Một replica dừng | Traffic redistribution và capacity headroom | Load trên replica còn lại, error rate, failover time. |
| Database lock/slow query | Shared pool, queue buildup | Lock wait, connection wait, latency theo endpoint. |
| Cache unavailable | Fallback stampede | Source QPS, fallback concurrency, cache recovery. |
| Worker restart | Redelivery và duplicate side effect | Message ID, ack/commit order, idempotency result. |
| Region/zone failure | Common dependency và recovery capacity | Traffic path, dependency placement, RTO/RPO. |

### 12.3 Guardrail và điều kiện dừng

Trước khi chạy, xác định:

- Phạm vi service, region, tenant và số mục tiêu được phép tác động.
- Cường độ và thời lượng fault.
- Error rate, p99, queue age, resource pressure và data correctness threshold.
- Điều kiện tự động gỡ fault hoặc dừng thử nghiệm.
- Người có quyền dừng và quy trình phục hồi.

Nếu bất biến dữ liệu bị phá, blast radius vượt phạm vi hoặc nguồn dữ liệu chạm ngưỡng an toàn, dừng thử nghiệm và phục hồi. Không tiếp tục chỉ để quan sát mức độ hỏng lớn hơn.

## 13. Đo mức độ khuếch đại và hiệu quả containment

Có thể so sánh cùng một trigger trước và sau cải thiện bằng các chỉ số:

- **Attempt amplification:** số lần gọi vật lý chia cho số thao tác logic.
- **Queue growth:** tốc độ arrival trừ completion và oldest age.
- **Blast radius:** số service/tenant/region hoặc luồng nghiệp vụ bị ảnh hưởng.
- **Resource pressure:** pool wait, CPU throttling, memory pressure và in-flight work.
- **Recovery time:** thời gian từ trigger tới business recovery, bao gồm backlog drain.
- **Data impact:** missing, duplicate, unknown và state mismatch.
- **SLO impact:** error budget consumed và thời gian vi phạm.

Không dùng một chỉ số tổng hợp duy nhất nếu nó che khuất dữ liệu sai hoặc tác động tới nhóm người dùng nhỏ nhưng quan trọng. Báo cáo nên có số lượng tuyệt đối, tỷ lệ, cửa sổ đo và nhóm bị ảnh hưởng.

## 14. Viết báo cáo RCA có thể kiểm chứng

Một báo cáo ngắn nhưng hữu ích có thể theo cấu trúc:

```text
Incident:
  Service / environment:
  Start / end time:
  User and business impact:

Observed facts:
  Timeline:
  Metrics and traces:
  Data reconciliation:

Causal explanation:
  Trigger:
  Latent conditions:
  Propagation path:
  Amplifiers:
  Detection / response gaps:

What limited impact:
  Existing safeguards:

Unknowns and limitations:
  Missing evidence:
  Alternative hypotheses:

Corrective actions:
  Prevent / detect / contain / recover:
  Owner / due date:
  Verification test and success metric:
```

Nêu rõ mức độ chắc chắn. Nếu có nhiều giả thuyết còn mở, ghi lại thay vì ép thành một kết luận duy nhất. Không đưa thông tin bí mật, token, private key hoặc dữ liệu cá nhân không cần thiết vào báo cáo.

## 15. Những lỗi thường gặp khi làm RCA

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ tìm một trigger | Bỏ qua điều kiện khiến sự cố lan rộng hoặc kéo dài. | Tách trigger, latent condition, propagation và amplifier. |
| Quy trách nhiệm cho một cá nhân | Không giải thích vì sao hệ thống cho phép lỗi gây impact lớn. | Phân tích guardrail, quyền, quy trình và feedback loop. |
| Dùng tương quan làm quan hệ nhân quả | Sửa sai thành phần hoặc tạo biện pháp không hiệu quả. | Dựng timeline, cơ chế và thử nghiệm giả thuyết. |
| Dựa vào timestamp log đơn thuần | Sai thứ tự sự kiện khi clock skew hoặc log delay. | Dùng trace, sequence, transaction ID và clock offset. |
| Chỉ nhìn HTTP error | Bỏ sót dữ liệu sai, duplicate hoặc backlog. | Đối chiếu business ledger và side effect. |
| Chỉ dùng 5 Whys | Bỏ qua nhánh nguyên nhân hoặc tương tác nhiều thành phần. | Kết hợp dependency graph, fishbone và fault tree. |
| Hành động kiểu “tăng capacity” | Không xử lý retry, queue hoặc resource leak gây khuếch đại. | Xác định cơ chế và metric kiểm chứng cho từng action. |
| Đóng RCA khi đã hết outage | Bỏ qua backlog, dữ liệu unknown và action item dài hạn. | Chỉ đóng khi có bằng chứng phục hồi và owner cho rủi ro còn lại. |

## 16. Checklist trước khi chấp nhận RCA

- [ ] Timeline có mốc sự cố, detection, response và recovery.
- [ ] Trigger được phân biệt với điều kiện góp phần và yếu tố khuếch đại.
- [ ] Dependency graph và đường lan truyền được mô tả.
- [ ] Kết luận quan trọng có log, metric, trace hoặc dữ liệu hỗ trợ.
- [ ] Tương quan và giả thuyết chưa được chứng minh được đánh dấu rõ.
- [ ] Retry, timeout, queue, pool và shared dependency được đánh giá khi liên quan.
- [ ] Blast radius gồm availability, dữ liệu và tác động nghiệp vụ.
- [ ] Giao dịch confirmed/unknown, missing/duplicate được đối chiếu.
- [ ] Có phân tích detection gap và response time.
- [ ] Action item bao gồm prevent, detect, contain hoặc recover.
- [ ] Mỗi action có owner, deadline và metric/test xác minh.
- [ ] Reliability test có guardrail và có thể tái hiện giả thuyết mà không vượt phạm vi an toàn.

## Kết luận

Phân tích nguyên nhân gốc cần giải thích cả sự kiện khởi phát lẫn điều kiện khiến sự cố lan rộng. Hãy dựng timeline và dependency graph từ bằng chứng, tách trigger khỏi latent condition và amplifier, kiểm tra quan hệ nhân quả thay vì dựa vào tương quan, đồng thời đối chiếu cả SLI lẫn dữ liệu nghiệp vụ. RCA chỉ tạo ra cải thiện bền vững khi mỗi hành động có owner và được xác minh bằng reliability test cho thấy blast radius, resource pressure, data impact hoặc recovery time đã giảm trong điều kiện được xác định.
