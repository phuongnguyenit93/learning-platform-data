# Đánh giá chi phí vận hành và khả năng giải thích của giải pháp

Chọn một mô hình dataflow không chỉ là chọn API để nối các bước xử lý. Mô hình đó quyết định hệ thống cần bao nhiêu tài nguyên, đội ngũ phải vận hành những thành phần nào, sự cố được phục hồi ra sao và kỹ sư có thể giải thích vì sao một record đi qua một đường xử lý cụ thể hay không.

Một giải pháp chạy nhanh trong benchmark nhỏ vẫn có thể tốn kém khi đưa vào production nếu cần nhiều worker, state backend, checkpoint storage, dashboard và trực vận hành. Ngược lại, một graph đơn giản có thể dễ giải thích nhưng không đáp ứng throughput, backpressure hoặc recovery khi tải tăng. Vì vậy, đánh giá phải xem xét tổng chi phí sở hữu (TCO), khả năng vận hành, khả năng quan sát và khả năng giải thích hành vi của pipeline cùng lúc.

Bài học thuộc chương **Lựa chọn mô hình** của module DATAFLOW_PROGRAMMING. Phạm vi so sánh gồm dataflow cục bộ dùng `CompletableFuture`, pipeline streaming dùng Reactive Streams/`Flow`, và dataflow phân tán có scheduler, state, checkpoint cùng cơ chế recovery. Đây là khung ra quyết định; số điểm và workload minh họa cần được thay bằng số đo của hệ thống thực tế.

## 1. Mục tiêu đánh giá

Sau bài học, người học có thể:
- Phân biệt chi phí phát triển ban đầu với chi phí vận hành dài hạn.
- Xây dựng TCO cho compute, memory, network, storage, observability, on-call và failure recovery.
- Đánh giá khả năng giải thích từ graph, data lineage, trace, state transition và replay.
- So sánh các mô hình dataflow bằng cùng workload và cùng tiêu chí.
- Dùng hard constraints để loại giải pháp không đáp ứng SLO hoặc recovery objective.
- Tính điểm có trọng số, phân tích độ nhạy và ghi rõ giả định.
- Đưa ra quyết định có thể kiểm chứng sau khi triển khai.

## 2. Khả năng giải thích trong kỹ thuật dataflow nghĩa là gì?

Trong bài này, **khả năng giải thích** là khả năng trả lời được các câu hỏi vận hành và kỹ thuật về một lần chạy của pipeline:
- Record này đến từ source nào, mang schema/version nào và đi qua những operator nào?
- Vì sao operator B chỉ chạy sau khi A hoàn tất hoặc phát ra dữ liệu?
- Vì sao record bị chậm, bị drop, retry hoặc chuyển sang dead-letter path?
- Task nào đang giữ backlog, state hoặc memory lớn?
- Kết quả aggregate được tạo từ những input nào và theo quy tắc nào?
- Sau restart, pipeline khôi phục từ checkpoint nào và record nào có thể được replay?
- Thay đổi cấu hình, partitioning hoặc schema ảnh hưởng đến output ra sao?

Đây không phải là việc giải thích quyết định của một mô hình machine learning. Nó tập trung vào dependency, luồng dữ liệu, trạng thái, lịch thực thi, nguồn gốc dữ liệu và nguyên nhân của kết quả.

## 3. Các mô hình cần đặt lên cùng bàn cân

| Mô hình | Cách tổ chức thực thi | Thành phần vận hành chính |
|---|---|---|
| `CompletableFuture` / local DAG | Các stage bất đồng bộ trong một process, dependency nối qua future | Executor, thread pool, queue, timeout, application metrics |
| Reactive Streams / `Flow` | Publisher phát dữ liệu theo demand của Subscriber, có backpressure | Publisher/subscriber lifecycle, demand, bounded buffer, scheduler, cancellation |
| Distributed dataflow | Graph chạy trên nhiều task/worker, có partition, state và recovery | Coordinator, worker, network shuffle, state backend, checkpoint, storage, deployment và monitoring |

Đây là các lựa chọn kiến trúc có thể kết hợp. Một service có thể dùng `CompletableFuture` cho fan-out I/O, Reactive Streams cho ingress có backpressure, rồi publish dữ liệu sang distributed dataflow để xử lý stateful ở quy mô lớn. Khi so sánh, xác định rõ ranh giới của từng giải pháp để không tính thiếu hoặc tính trùng thành phần.

## 4. Tách chi phí xây dựng và chi phí vận hành

Chi phí xây dựng thường gồm thiết kế, coding, migration, test, đào tạo và tích hợp. Chi phí vận hành xuất hiện lặp lại trong suốt vòng đời:
- Hạ tầng compute, memory, storage và network.
- State, checkpoint, backup, retention và restore.
- Logging, metrics, tracing, dashboard và alert.
- On-call, xử lý incident, capacity planning và nâng cấp.
- Quản lý schema, compatibility, replay và data correction.
- Bảo mật, secrets, access control và audit.
- Chi phí gián đoạn, dữ liệu sai hoặc recovery kéo dài.

Không đánh đồng chi phí hạ tầng thấp với TCO thấp. Một pipeline tự quản lý có thể tiết kiệm compute nhưng tiêu tốn nhiều giờ kỹ sư để xử lý retry, rebalance, state corruption hoặc backpressure.

## 5. Mô hình tổng chi phí sở hữu (TCO)

Một mô hình đơn giản cho kỳ đánh giá `H` tháng:

\[TCO_H = C_{build} + H(C_{infra}+C_{ops}+C_{obs}+C_{support}+C_{risk})\]

Trong đó:
- `C_build`: chi phí thiết kế, phát triển, tích hợp và migration ban đầu.
- `C_infra`: compute, memory, storage, network, license và managed service.
- `C_ops`: thời gian trực, nâng cấp, capacity planning, incident và maintenance.
- `C_obs`: metrics, logs, traces, dashboard, retention và telemetry pipeline.
- `C_support`: đào tạo, hỗ trợ nền tảng, quản trị schema và quy trình release.
- `C_risk`: chi phí rủi ro kỳ vọng mỗi tháng do downtime, mất dữ liệu, duplicate side effect hoặc recovery chậm.

Đơn vị có thể là tiền, giờ kỹ sư hoặc quy đổi về cùng một đơn vị tiền tệ. Khi quy đổi thời gian kỹ sư, phải dùng loaded cost nhất quán và tránh tính cùng một giờ ở cả `C_ops` lẫn `C_support`.

## 6. Tính chi phí hạ tầng theo workload

Không ước lượng tài nguyên chỉ từ số record mỗi giây. Cần đo:
- Arrival rate trung bình, peak và burst duration.
- Kích thước serialized và retained của record.
- CPU time cho mỗi record và phân phối chi phí theo key.
- Số request in-flight và latency của dependency.
- State bytes theo key/window và tốc độ state growth.
- Queue/buffer capacity, checkpoint size và recovery throughput.
- Shuffle bytes, network fan-out và sink throughput.

Ví dụ, hai pipeline cùng nhận 50.000 record/s có thể có chi phí rất khác. Pipeline chỉ map một field có thể CPU-light; pipeline join hai stream, giữ state theo hàng triệu key và checkpoint liên tục cần memory, network và storage lớn hơn nhiều.

## 7. Chi phí của `CompletableFuture` và local DAG

Ưu điểm vận hành:
- Thường chỉ cần một application deployment và executor được cấu hình rõ.
- Không cần cluster coordinator hoặc distributed state backend nếu state nằm trong process.
- Có thể dùng log, metrics và tracing sẵn có của service.
- Dễ chạy local integration test và tái hiện một graph nhỏ.

Chi phí/rủi ro cần tính:
- Thread pool, queue và connection pool phải được sizing, giới hạn và giám sát.
- Một future không tự tạo backpressure cho upstream; fan-out không giới hạn có thể tạo quá nhiều task hoặc request.
- Process restart có thể làm mất in-flight work nếu không có durable source/offset và idempotent sink.
- Timeout/cancellation cần lan truyền rõ; cancel future không tự rollback side effect remote.
- Khi graph lớn, callback chain và exception path có thể khó đọc nếu không đặt tên stage và correlation context.

Local DAG thường có TCO thấp cho workload vừa phải, state ngắn hạn và một deployment boundary. Chi phí có thể tăng nhanh nếu đội ngũ tự xây queue bền vững, retry, checkpoint, distributed coordination hoặc replay mà nền tảng đã có sẵn.

## 8. Chi phí của Reactive Streams

Reactive Streams cung cấp protocol demand/backpressure giữa Publisher và Subscriber. Điều này giúp pipeline kiểm soát tốc độ phát và tránh đẩy dữ liệu vào consumer nhanh hơn khả năng xử lý.

Ưu điểm vận hành:
- Demand (`request(n)`) và bounded buffer tạo cơ chế flow control rõ hơn.
- Có thể compose transform/filter/merge theo stream.
- Cancellation và error signal là một phần của protocol.
- Phù hợp với ingress liên tục, I/O bất đồng bộ và workload cần điều tiết tốc độ.

Chi phí/rủi ro cần tính:
- Team phải hiểu demand, subscription lifecycle, terminal signal và thread boundary.
- Buffer có thể tồn tại ở nhiều operator; chỉ một buffer không giới hạn cũng làm mất lợi ích backpressure.
- Một Subscriber chậm có thể tạo bottleneck; cần đo request rate, queue depth và downstream latency.
- Debug callback bất đồng bộ cần correlation ID, trace context và operator naming.
- Reactive Streams không tự cung cấp durable state, distributed checkpoint hay exactly-once side effect.

Reactive Streams có thể giảm rủi ro memory/overload nhưng thêm chi phí học tập, instrumentation và vận hành stream lifecycle.

## 9. Chi phí của distributed dataflow

Distributed dataflow phù hợp khi cần scale-out, partitioning, stateful processing, checkpoint/recovery hoặc xử lý nhiều stream lớn.

Ưu điểm:
- Có thể tăng parallelism và phân phối workload qua nhiều worker.
- Có cơ chế partition, shuffle, state và checkpoint ở cấp nền tảng.
- Recovery và replay có thể được tích hợp với source/sink connector.
- Có thể tách compute khỏi service nhận request.

Chi phí/rủi ro:
- Nhiều thành phần cần deploy, nâng cấp, cấu hình và giám sát.
- Shuffle làm phát sinh network, serialization và storage cost.
- State backend, checkpoint và recovery tạo tải nền kể cả khi throughput thấp.
- Partition skew có thể khiến một task nóng dù cluster còn tài nguyên.
- Debug cần nối trace giữa coordinator, worker, partition, checkpoint và sink.
- Schema evolution, connector compatibility, savepoint và rolling upgrade cần quy trình.

Chi phí distributed thường đáng trả khi yêu cầu scale, state hoặc recovery vượt khả năng của process đơn. Nếu workload nhỏ, cluster có thể tạo fixed cost và complexity lớn hơn lợi ích.

## 10. So sánh chi phí vận hành theo hạng mục

| Hạng mục | Local DAG | Reactive Streams | Distributed dataflow |
|---|---|---|---|
| Compute | Một hoặc vài service instance | Service instance và scheduler/executor | Worker/task scale-out và coordinator |
| Memory | Heap, in-flight futures, local cache | Heap, operator buffers và queues | Worker heap/off-heap, state và network buffers |
| Network | Chủ yếu gọi dependency/sink | Gọi dependency và truyền stream | Network shuffle, source/sink và control plane |
| Durable state | Tự tích hợp DB/cache nếu cần | Thường cần storage ngoài | State backend/checkpoint có thể được nền tảng quản lý |
| Recovery | Retry/restart của service và source | Retry/cancel theo stream; durability vẫn cần thiết kế | Checkpoint, restore, replay và failover |
| Observability | Application trace/log/metrics | Thêm demand, queue và operator metrics | Thêm job/task/partition/checkpoint/shuffle metrics |
| On-call | Ít thành phần hơn | Cần hiểu stream lifecycle | Cần năng lực vận hành nền tảng phân tán |

Không có cột nào luôn rẻ nhất. Hãy điền số đo thật của workload và quy mô triển khai vào từng ô.

## 11. Chi phí observability

Observability vừa làm tăng chi phí vừa giảm thời gian điều tra. Tính cả:
- Số lượng span/record và tỷ lệ sampling.
- Log volume, retention và index/search cost.
- Cardinality của metric labels.
- Dashboard, alert rule và telemetry storage.
- Instrumentation overhead trên hot path.
- Thời gian kỹ sư cần để tìm nguyên nhân incident.

Thiếu trace có thể làm incident kéo dài; trace quá chi tiết có thể làm telemetry cost và cardinality bùng nổ. Chọn mức quan sát theo câu hỏi cần trả lời, không thu thập mọi field ở mọi stage.

## 12. Đo khả năng giải thích theo các chiều

Đánh giá khả năng giải thích bằng bằng chứng có thể kiểm tra:

| Chiều đánh giá | Bằng chứng cần có | Câu hỏi kiểm tra |
|---|---|---|
| Graph clarity | DAG/stream topology có tên stage và edge rõ | Có nhìn ra dependency và fan-out/fan-in không? |
| Data provenance | Source ID, event ID, schema version, lineage | Có truy được input tạo ra output không? |
| Execution trace | Trace/span qua các operator và external calls | Có xác định stage gây latency không? |
| State visibility | State size, key/window, checkpoint metadata | Có biết state nằm ở đâu và tăng vì sao không? |
| Flow control | Demand, queue depth, backpressure signal | Có giải thích được vì sao source bị chậm không? |
| Failure semantics | Retry count, error category, DLQ, recovery point | Có phân biệt lỗi transient và permanent không? |
| Deterministic replay | Input snapshot, version, seed/config và replay procedure | Có tái hiện được kết quả của một lần chạy không? |
| Change impact | Schema/graph/config version và deployment history | Có biết thay đổi nào làm output khác đi không? |

## 13. Thang điểm explainability

Dùng thang 1–5 với mô tả nhất quán:

| Điểm | Mức độ | Diễn giải |
|---:|---|---|
| 1 | Rất yếu | Không truy được đường đi của record; sự cố chủ yếu dựa vào phỏng đoán |
| 2 | Yếu | Có log rời rạc nhưng thiếu correlation, state hoặc replay context |
| 3 | Đạt | Có graph, metric và log cơ bản; một số failure path vẫn khó tái hiện |
| 4 | Tốt | Trace/provenance xuyên stage, state và retry quan sát được; replay có quy trình |
| 5 | Rất tốt | Có lineage/version rõ, trace đầy đủ theo policy, replay xác định và giải thích được output đến input |

Chấm riêng từng chiều ở bảng mục 12. Không cho điểm 5 chỉ vì có dashboard; cần kiểm chứng bằng một incident drill hoặc truy vết một record mẫu từ source tới sink.

## 14. Các chỉ số explainability có thể đo

Những chỉ số sau biến khả năng giải thích thành tiêu chí vận hành:
- **Trace coverage:** tỷ lệ request/record sample có trace context xuyên qua các stage cần thiết.
- **Lineage coverage:** tỷ lệ output quan trọng truy được source, schema version và transformation version.
- **Correlation coverage:** tỷ lệ log/metric event có correlation ID hoặc operation ID phù hợp.
- **Time to explain:** thời gian để kỹ sư trả lời record đã đi qua đâu, bị chậm ở đâu và vì sao.
- **MTTR:** thời gian trung bình khôi phục dịch vụ sau incident; đây là chỉ số kết quả, không thay thế trace coverage.
- **Replay reproducibility:** tỷ lệ case có thể tái tạo cùng kết quả từ input snapshot, code/config version và seed.
- **State diagnosis time:** thời gian tìm ra key/window/state partition gây tăng memory hoặc backlog.

Đặt ngưỡng theo SLO và rủi ro. Ví dụ, một pipeline thanh toán có thể yêu cầu lineage và correlation cao hơn một pipeline tổng hợp telemetry không quan trọng.

## 15. Rubric lựa chọn có trọng số

Chấm mỗi tiêu chí từ 1 đến 5; điểm cao luôn có nghĩa là tốt hơn. Với tiêu chí chi phí, điểm 5 nghĩa là TCO thấp hơn hoặc dễ kiểm soát hơn. Với tiêu chí khả năng, điểm 5 nghĩa là đáp ứng tốt hơn.

| Tiêu chí | Trọng số ví dụ | Điểm 1 | Điểm 5 |
|---|---:|---|---|
| TCO trong kỳ đánh giá | 20% | Rất tốn kém/khó dự báo | Chi phí thấp, có thể dự báo |
| Độ đơn giản vận hành | 15% | Nhiều thành phần, thiếu năng lực vận hành | Ít thành phần, quy trình rõ |
| Explainability | 20% | Khó truy vết và tái hiện | Lineage/trace/replay rõ ràng |
| Backpressure và flow control | 15% | Không giới hạn hoặc khó điều tiết | Demand/queue/buffer có giới hạn và quan sát được |
| State và recovery | 10% | Khó khôi phục, mất state hoặc replay thủ công | Recovery có quy trình, thời gian đo được |
| Headroom mở rộng | 10% | Khó tăng tải hoặc có bottleneck cố định | Có thể scale theo workload |
| Độ phù hợp tích hợp | 10% | Nhiều adapter và thay đổi hệ thống | Tương thích tốt với source/sink hiện tại |

Điểm tổng:

\[Score = \sum_{i=1}^{n} weight_i \times score_i\]

Chuẩn hóa trọng số thành tỷ lệ từ 0 đến 1; kết quả nằm trong khoảng 1–5. Điểm này dùng để so sánh các phương án đã qua hard gates, không thay thế kiểm thử kỹ thuật.

## 16. Hard gates: điều kiện không được bù bằng điểm tổng

Một giải pháp không đạt điều kiện bắt buộc phải bị loại hoặc cần có kế hoạch khắc phục trước khi chọn, dù weighted score cao.

Hard gates thường gồm:
- Correctness: không mất record, không duplicate side effect ngoài semantics cho phép.
- Latency: p95/p99 đáp ứng SLO ở tải bình thường và peak.
- Capacity: xử lý được peak và burst với headroom đã định.
- Resource safety: queue, buffer, memory, state và retry đều có giới hạn.
- Recovery: đạt RTO/RPO hoặc recovery objective của nghiệp vụ.
- Security: có authn/authz, secret handling, encryption và audit theo yêu cầu.
- Operability: có người chịu trách nhiệm, runbook và cách rollback.
- Explainability tối thiểu: truy được nguyên nhân lỗi và nguồn gốc kết quả quan trọng.

Ví dụ, một pipeline có điểm TCO tốt nhưng không thể khôi phục state sau restart không đạt hard gate nếu nghiệp vụ yêu cầu RPO gần bằng 0.

## 17. Case study: pipeline enrichment đơn hàng

Một dịch vụ nhận OrderEvent từ ba nguồn, kiểm tra schema, gọi Customer API và Inventory API song song, ghép dữ liệu rồi phát OrderEnriched tới downstream.

Yêu cầu giả định của case study:
- Trung bình 8.000 event/s, peak sustained 12.000 event/s.
- Burst ngắn có thể đạt 80.000 event/s trong 30 giây; giải pháp phải điều tiết bằng backpressure hoặc admission policy với buffer hữu hạn và có drain policy rõ ràng.
- p99 end-to-end dưới 300 ms ở tải sustained peak; burst được đánh giá riêng theo queue bound, memory và backlog drain objective.
- Buffer có giới hạn; khi dependency chậm phải điều tiết upstream.
- Có thể replay từ broker trong vòng 90 giây sau restart.
- Mỗi OrderEvent có event ID ổn định; sink xử lý idempotent.
- Team vận hành service Java tốt, nhưng chưa có kinh nghiệm sâu với distributed state backend.

~~~mermaid
flowchart LR
    A["Order sources"] --> V["Schema + business validation"]
    V --> F["Fan-out: Customer + Inventory"]
    F --> J["Join by orderId"]
    J --> E["OrderEnriched"]
    E --> S["Idempotent sink"]
~~~

Ba phương án:

**A. Local DAG bằng CompletableFuture.** Dùng executor giới hạn, fan-out hai request, join theo orderId và publish kết quả. Dễ tích hợp với service hiện tại, nhưng cần tự thiết kế admission control, queue bound, replay và kiểm soát số request in-flight.

**B. Reactive Streams trong service.** Ingress Publisher phát theo demand, operator xử lý validation, async enrichment và join; bounded buffer điều tiết tốc độ. Vẫn cần durable broker và idempotent sink để phục hồi sau process restart.

**C. Distributed dataflow.** Chạy source, enrichment và keyed join trên worker phân tán; dùng checkpoint/state backend và scale-out. Khả năng mở rộng và recovery tốt hơn khi workload/state tăng, nhưng cần thêm platform operations, schema/connector governance và năng lực on-call.

## 18. Bảng điểm minh họa cho case study

Điểm dưới đây là giả định để minh họa phương pháp, không phải benchmark hoặc kết luận phổ quát.

| Tiêu chí | Trọng số | A. Local DAG | B. Reactive Streams | C. Distributed |
|---|---:|---:|---:|---:|
| TCO | 20% | 5 | 4 | 2 |
| Độ đơn giản vận hành | 15% | 4 | 3 | 2 |
| Explainability | 20% | 4 | 4 | 3 |
| Backpressure | 15% | 2 | 5 | 5 |
| State/recovery | 10% | 2 | 3 | 5 |
| Headroom mở rộng | 10% | 3 | 4 | 5 |
| Độ phù hợp tích hợp | 10% | 5 | 4 | 3 |
| **Điểm tổng** | **100%** | **3,70** | **3,90** | **3,35** |

Trong giả định này, Reactive Streams có điểm cao nhất vì workload cần flow control nhưng vẫn ở quy mô một service, team chưa có năng lực vận hành cluster chuyên sâu. Local DAG rẻ và quen thuộc nhưng phải bổ sung nhiều cơ chế điều tiết. Distributed dataflow có recovery và scale tốt nhưng chi phí nền tảng chưa được biện minh ở tải hiện tại.

## 19. Ví dụ ước lượng TCO trong 12 tháng

Để minh họa, giả sử tổ chức quy đổi mọi chi phí thành **đơn vị ngân sách nội bộ (UB)**. Các con số không đại diện giá cloud hay mức lương thực tế.

| Thành phần | A. Local DAG | B. Reactive Streams | C. Distributed |
|---|---:|---:|---:|
| Build/migration một lần | 80 UB | 100 UB | 160 UB |
| Infra mỗi tháng | 8 UB | 9 UB | 18 UB |
| Ops/on-call mỗi tháng | 12 UB | 9 UB | 16 UB |
| Observability mỗi tháng | 3 UB | 4 UB | 8 UB |
| Expected risk cost mỗi tháng | 2 UB | 1 UB | 0,5 UB |
| **TCO 12 tháng** | **380 UB** | **376 UB** | **670 UB** |

Công thức cho bảng:

\[TCO_{12} = C_{build} + 12(C_{infra}+C_{ops}+C_{obs}+C_{risk})\]

Reactive Streams có chi phí build cao hơn local DAG nhưng giảm chi phí vận hành/rủi ro trong giả định này. Distributed có expected risk cost thấp hơn nhưng fixed infrastructure và ops cost lớn hơn. Nếu workload tăng gấp nhiều lần hoặc recovery objective thay đổi, các thành phần sẽ đổi và kết quả có thể đảo chiều.

## 20. Kiểm tra độ nhạy của quyết định

Đừng khóa quyết định chỉ dựa trên một bộ trọng số. Thử thay đổi:
- Throughput tăng 3–5 lần.
- Burst kéo dài từ 30 giây lên 10 phút.
- State chuyển từ ngắn hạn sang hàng tỷ key/window.
- RTO giảm từ 90 giây xuống 30 giây.
- Team bổ sung người có kinh nghiệm vận hành distributed engine.
- Dependency API thường xuyên timeout hoặc giới hạn quota.
- Trace retention hoặc data lineage trở thành yêu cầu audit.

Nếu chỉ thay một giả định mà lựa chọn thắng thay đổi, quyết định nhạy với giả định đó. Ghi rõ giả định và đặt một trigger để đánh giá lại, ví dụ sustained throughput vượt ngưỡng hoặc state size vượt budget.

## 21. Khi nào điểm tổng không đủ?

Weighted score có thể che giấu rủi ro vì điểm cao ở TCO bù cho điểm thấp ở recovery. Dùng hard gates trước, weighted score sau. Có thể thêm Pareto analysis: một phương án bị dominate nếu phương án khác không tệ hơn ở mọi tiêu chí và tốt hơn ở ít nhất một tiêu chí.

Nếu hai phương án có điểm gần nhau, ưu tiên PoC đo đúng bottleneck và chi phí không chắc chắn nhất. Không cần xây toàn bộ production system; hãy đo những yếu tố có thể thay đổi quyết định như queue growth, p99, state size, replay time và effort để truy vết một event.

## 22. Explainability khác nhau giữa các mô hình

| Khía cạnh | Local DAG | Reactive Streams | Distributed dataflow |
|---|---|---|---|
| Dependency graph | Có thể thấy trực tiếp qua future composition; graph động cần được đặt tên/ghi lại | Có operator chain; merge/flatMap và scheduler boundary có thể làm graph khó đọc | Topology thường hiển thị theo job graph; dynamic operator và generated stage cần mapping |
| Record lineage | Tự truyền correlation/event ID qua từng future | Cần truyền context qua callback/operator và async boundary | Có thể kết hợp source offset, partition, operator và checkpoint metadata |
| Backpressure diagnosis | Phải tự đo executor queue, semaphore và in-flight request | Đo demand, requested/emitted, buffer occupancy và cancellation | Đo source lag, busy/backpressured task, network buffer và downstream throughput |
| State explanation | State thường nằm trong service/DB do ứng dụng quản lý | Stream state có thể ở operator hoặc external store; cần định nghĩa ownership | Keyed state/window/checkpoint có thể inspect qua engine tooling và state backend |
| Replay | Dựa vào durable source, event log và version ứng dụng | Dựa vào durable source; stream protocol tự nó không tạo replay | Có thể có checkpoint/savepoint và source replay theo connector |
| Failure attribution | Stack trace và stage metrics trong process | Error signal có thể truyền dọc stream; cần trace operator boundary | Cần ghép job/task/attempt/partition/checkpoint và external dependency |

Không mặc định distributed engine dễ giải thích hơn chỉ vì có UI. Nếu không gắn event ID, source offset và transformation version, UI có thể cho thấy task đỏ nhưng không trả lời record cụ thể đã tạo output nào.

## 23. Thiết kế explainability ngay từ graph

Một graph dễ vận hành nên có:
- Tên stage theo trách nhiệm nghiệp vụ, ví dụ validate-order, fetch-customer, join-inventory, publish-enriched.
- Tên edge hoặc channel và schema contract rõ ràng.
- Ranh giới async, thread, partition và external I/O được đánh dấu.
- Error path, retry path, timeout path và DLQ path được thể hiện.
- Correlation ID/event ID được truyền qua transform, fan-out và fan-in.
- Metric theo stage và theo dependency; tránh label có cardinality không giới hạn.
- Version của graph/config/schema được ghi cùng deployment.

Khi fan-out tạo nhiều nhánh, mỗi nhánh nên giữ parent correlation ID và có span riêng. Khi fan-in, trace phải thể hiện những nhánh nào đã hoàn tất, nhánh nào chậm hoặc thất bại. Điều này đặc biệt quan trọng khi một output phụ thuộc vào nhiều source.

## 24. Unit economics: chi phí trên một đơn vị xử lý

TCO tổng cho biết chi phí trong kỳ, nhưng không cho biết hiệu quả khi throughput thay đổi. Bổ sung unit cost:

\[CostPerMillion = \frac{TCO_{period}}{ProcessedRecords_{period}} \times 1{,}000{,}000\]

Có thể tính riêng:
- Cost per million input records.
- Cost per million successful output records.
- Cost per GB shuffled hoặc stored.
- Cost per 1.000 checkpoint/recovery operations.
- Engineer-hours per incident hoặc per release.

Chọn denominator đúng với nghiệp vụ. Nếu pipeline drop 20% record theo filter hợp lệ, cost/input và cost/output trả lời hai câu hỏi khác nhau. Không tối ưu cost/output bằng cách âm thầm drop record cần xử lý.

## 25. Quản lý chi phí sau khi chọn mô hình

Chi phí cần được quản lý theo budget và owner:

| Cost driver | Cách kiểm soát | Metric/guardrail |
|---|---|---|
| Compute | Autoscaling có min/max, right-size CPU | CPU utilization, cost per million records |
| Memory/state | TTL, state cleanup, bounded cache | State bytes, heap/off-heap, GC pause |
| Queue/buffer | Bounded queue và admission control | Queue occupancy, enqueue wait, dropped/rejected count |
| Network/shuffle | Local combine, partition tuning, giảm exchange | Shuffle bytes, network egress, skew ratio |
| Checkpoint/storage | Điều chỉnh interval, retention và incremental snapshot | Checkpoint size/duration, storage growth |
| Observability | Sampling, retention tier, cardinality budget | Log GB/day, trace GB/day, active series |
| On-call | Runbook, alert quality, automation và ownership | MTTR, pages per service, repeat incident rate |

Không giảm observability bằng cách xóa trace/error context cần thiết cho audit. Hãy giảm sampling hoặc retention có chọn lọc và giữ đủ dữ liệu cho những luồng nghiệp vụ quan trọng.

## 26. Chi phí nhân lực và mô hình sở hữu

Đánh giá ai chịu trách nhiệm cho từng phần:
- Product/service team: logic nghiệp vụ, contract, SLO và sink semantics.
- Dataflow/platform team: runtime, cluster, checkpoint, upgrade và capacity.
- SRE/operations: alert, incident, recovery drill và reliability review.
- Security/data governance: access, retention, lineage và audit.

Giải pháp có thể rẻ về hạ tầng nhưng đắt về con người nếu mọi incident cần một chuyên gia duy nhất. Bus factor thấp, runbook thiếu và kiến thức nằm trong callback phức tạp làm tăng operational risk.

Trong TCO, tính cả đào tạo, thời gian review, trực ngoài giờ, upgrade định kỳ và thời gian hỗ trợ. Nếu một engine yêu cầu người vận hành chuyên biệt, hãy xác định team sở hữu trước khi chọn.

## 27. PoC để giảm bất định

PoC nên kiểm tra các giả định có thể làm thay đổi quyết định, thay vì chỉ chứng minh happy path.

Ma trận PoC tối thiểu:

| Thử nghiệm | Đo lường | Câu hỏi quyết định |
|---|---|---|
| Baseline/peak load | Throughput, p95/p99, CPU, memory | Có đạt capacity và latency gate không? |
| Burst 10x | Queue growth, recovery after burst | Backpressure có giữ memory trong budget không? |
| Dependency slowdown | In-flight requests, timeout, retry | Một dependency chậm có làm toàn graph cạn tài nguyên không? |
| Process/worker restart | Replay time, duplicate, data loss | Recovery objective có đạt không? |
| Skew/hot key | Max task duration, state, spill | Có task nóng hoặc partition imbalance không? |
| Record trace drill | Trace coverage, time to explain | Có giải thích được một record end-to-end không? |
| Schema/config rollout | Error rate, compatibility, rollback time | Có kiểm soát được thay đổi không? |

PoC phải dùng cùng dataset, cùng semantics và cùng SLO cho các phương án. Ghi version code, config, JDK, hardware, seed và số lần chạy. Dùng warm-up và nhiều lượt đo; báo median/p95 thay vì chọn một lần tốt nhất.

## 28. Quy trình ra quyết định

1. Mô tả workload: rate, burst, record size, key distribution, state và dependency.
2. Chốt correctness semantics: ordering, delivery, idempotency, late event và replay.
3. Viết SLO/SLA, RTO/RPO và resource budget.
4. Loại phương án không đạt hard gates.
5. Ước lượng TCO theo cùng kỳ đánh giá và cùng đơn vị.
6. Chấm explainability dựa trên trace/provenance/replay evidence.
7. Chấm weighted score và kiểm tra độ nhạy của trọng số.
8. Chạy PoC ở bottleneck và failure mode có rủi ro cao nhất.
9. Ghi quyết định, giả định, owner, trigger đánh giá lại và rollback path.
10. Sau production, so sánh chi phí/metrics thực tế với forecast và cập nhật quyết định.

## 29. Mẫu decision record

~~~text
Decision ID:
Workload / business capability:
Owner / reviewers:
Date / review date:

Workload assumptions:
- Average / peak / burst rate:
- Record size and key distribution:
- State and retention:
- Source / sink / dependency:

Required guarantees:
- Ordering / delivery / idempotency:
- SLO / RTO / RPO:
- Security / audit / lineage:

Hard gates and evidence:
- Correctness:
- Latency / capacity:
- Resource limits:
- Recovery:
- Explainability:

Options evaluated:
- Local DAG / CompletableFuture:
- Reactive Streams:
- Distributed dataflow:

TCO horizon and assumptions:
Weighted score and sensitivity:
PoC evidence:
Selected option and rationale:
Known trade-offs / residual risks:
Operational owner / runbook:
Revisit trigger:
Rollback / migration plan:
~~~

Decision record phải ghi rõ phần nào là measured, estimated, assumed hoặc unknown. Không biến ước lượng thành cam kết vận hành nếu chưa có benchmark và owner xác nhận.

## 30. Những sai lầm khi đánh giá chi phí và explainability

| Sai lầm | Vì sao gây lệch quyết định | Cách sửa |
|---|---|---|
| Chỉ so compute bill | Bỏ qua ops, telemetry, storage và incident | Tính TCO đầy đủ theo cùng kỳ |
| Dùng throughput peak duy nhất | Bỏ qua burst, tail latency và queue growth | Đo steady-state, burst và recovery |
| Coi dashboard là explainability | Dashboard không nhất thiết truy được record lineage | Làm trace drill và replay drill |
| Chấm điểm theo cảm nhận | Khó lặp lại và thiên vị công nghệ quen thuộc | Dùng rubric và evidence |
| Để weighted score bù hard gate | Có thể chọn giải pháp không đạt correctness/recovery | Hard gate trước, scoring sau |
| Không tính năng lực đội ngũ | Chi phí platform bị chuyển thành toil | Ghi owner, training và on-call cost |
| Không tính migration/exit cost | Lock-in và chuyển đổi về sau bị đánh giá thấp | Ghi connector portability, export và rollback |
| Tối ưu unit cost bằng cách drop dữ liệu | Số liệu rẻ nhưng sai semantics | Đo successful output và correctness cùng nhau |

## 31. Bài tập vận dụng

Một pipeline đọc telemetry từ nhiều thiết bị, chuẩn hóa record, join metadata, tính rolling aggregate theo device và phát cảnh báo. Workload hiện tại 5.000 record/s, có thể tăng lên 50.000 record/s trong một năm. Một số device gửi burst, state được giữ 24 giờ và đội vận hành chỉ có kinh nghiệm với service Java.

**Câu hỏi:**

1. Những dữ liệu nào cần thu thập trước khi ước lượng TCO?
2. Thành phần nào trong local DAG có thể tạo unbounded work?
3. Reactive Streams giúp điều tiết ở ranh giới nào và không giải quyết phần nào?
4. Khi nào distributed dataflow đáng với chi phí coordinator, worker và checkpoint?
5. Làm sao đánh giá khả năng giải thích một rolling aggregate?
6. Những hard gates nào cần đặt cho latency, state, recovery và correctness?
7. Trọng số nào cần tăng nếu audit lineage là yêu cầu bắt buộc?
8. PoC nào giúp kiểm tra hot key và burst?
9. Cách tính cost per million records có thể gây hiểu nhầm trong trường hợp nào?
10. Những trigger nào khiến tổ chức cần đánh giá lại mô hình đã chọn?

**Đáp án gợi ý:**

1. Average/peak/burst rate, record size, key skew, state cardinality/retention, CPU cost, sink throughput, SLO và recovery objective.
2. Fan-out không giới hạn, executor queue không bounded, request in-flight không có semaphore và retry không có budget.
3. Demand/bounded buffer có thể kiểm soát tốc độ giữa publisher và subscriber; nó không tự cung cấp durable state, checkpoint hay exactly-once side effect.
4. Khi throughput/state/recovery vượt hard gate của service đơn hoặc chi phí tự xây durability lớn hơn chi phí platform.
5. Truy từ output về source event, device ID, event time, window boundary, schema/transform version và state/checkpoint liên quan; thử replay cùng input.
6. Correctness và idempotency, p99 dưới SLO, state trong memory budget, recovery dưới RTO và lineage đủ để audit.
7. Tăng trọng số lineage, trace coverage, replay reproducibility và audit retention; nhưng vẫn giữ hard gates.
8. Tạo hot device gửi phần lớn event, burst 10x, đo max/mean, CV, queue depth, p99 và recovery sau burst.
9. Nếu filter/drop rate thay đổi, cost per input và cost per successful output khác nhau; cần ghi rõ denominator và correctness.
10. Sustained throughput tăng, state vượt budget, recovery objective thay đổi, MTTR tăng hoặc audit/security requirements thay đổi.

### Ghi nhớ

**Giải pháp tốt là giải pháp đạt semantics và SLO với TCO có thể kiểm soát, đồng thời giải thích được dữ liệu, trạng thái và hành vi khi có sự cố.** Tính cả hạ tầng, telemetry, con người và rủi ro; dùng hard gates trước weighted score; kiểm chứng bằng PoC và trace/replay drill. Khi workload hoặc yêu cầu thay đổi, đánh giá lại bằng số đo mới thay vì giữ nguyên quyết định cũ.
