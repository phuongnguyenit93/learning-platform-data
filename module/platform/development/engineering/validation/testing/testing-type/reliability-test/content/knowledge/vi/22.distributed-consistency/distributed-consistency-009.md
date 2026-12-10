# Kiểm chứng bất biến cuối cùng cùng thời gian đạt nhất quán

Trong hệ thống phân tán, một thao tác ghi có thể được xác nhận ở service chính trước khi dữ liệu xuất hiện ở replica, cache, search index, read model hoặc consumer khác. Khoảng trễ lan truyền là một phần của consistency model. Hệ thống có thể chấp nhận độ trễ, nhưng cần chứng minh dữ liệu cuối cùng hội tụ trong giới hạn đã định và các bất biến nghiệp vụ vẫn đúng.

Kiểm thử không nên dừng ở việc chờ mọi replica có cùng số lượng bản ghi. Hai bản sao có thể có cùng số lượng nhưng chứa dữ liệu khác nhau; một giao dịch mất có thể được che bởi một giao dịch trùng. Cần kiểm tra **invariant cuối cùng** trên nguồn dữ liệu có thẩm quyền và đo **thời gian đạt nhất quán** từ mốc bắt đầu rõ ràng đến khi mọi điều kiện hội tụ bắt buộc được đáp ứng.

Bài học này thuộc module VALIDATION_TESTING_TYPE_RELIABILITY_TEST, trong phạm vi kiểm thử độ tin cậy và tính nhất quán phân tán. Nội dung hướng dẫn cách định nghĩa consistency contract, thiết kế workload và fault, xác định thời gian hội tụ, đối soát invariant, rồi dùng bằng chứng để đánh giá SLI/SLO, RTO/RPO.

## 1. Hội tụ là gì và vì sao cần đo

Trong hệ thống eventual consistency, một thay đổi đã được ghi nhận có thể chưa xuất hiện ngay ở mọi bản sao hoặc read model. Các thành phần nhận thay đổi qua replication, event stream, consumer, cache invalidation hoặc job đồng bộ. Nếu không có lỗi mới và quá trình truyền/áp dụng tiếp tục hoạt động, các bản sao liên quan sẽ tiến tới trạng thái nhất quán theo hợp đồng.

**Convergence time** là khoảng thời gian từ một mốc thay đổi được xác định đến khi tất cả mục tiêu quan sát bắt buộc thỏa điều kiện hội tụ. Mốc bắt đầu thường là thời điểm commit được xác nhận ở nguồn chuẩn; mốc kết thúc là khi các replica/read model đạt version hoặc watermark yêu cầu và invariant cuối cùng được xác minh.

Cần đo thời gian hội tụ vì:
- Người dùng có thể đọc dữ liệu cũ sau khi thao tác ghi đã được xác nhận.
- Read model chậm có thể làm quyết định nghiệp vụ dựa trên trạng thái lỗi thời.
- Consumer lag có thể tích lũy thành backlog và kéo dài sau khi dependency phục hồi.
- Replica có thể hội tụ về trạng thái sai nếu event bị mất, xử lý trùng hoặc áp dụng sai thứ tự.
- Một hệ thống có thể tiếp tục phục vụ request nhưng chưa đạt consistency contract.
- Khả năng hội tụ sau partition hoặc failover ảnh hưởng đến recovery objective.

Không có một ngưỡng hội tụ phù hợp cho mọi loại dữ liệu. Catalog có thể chấp nhận trễ ngắn; trạng thái thanh toán, quyền truy cập, tồn kho hoặc ledger có thể cần bảo đảm mạnh hơn. Ngưỡng phải bắt nguồn từ hợp đồng nghiệp vụ và SLO.

## 2. Phân biệt consistency model và điều kiện hội tụ

Trước khi đo, cần nói rõ hệ thống cam kết kiểu nhất quán nào. Nếu không, nhóm có thể coi hành vi hợp lệ là lỗi hoặc bỏ qua vi phạm thật.

| Consistency model | Hành vi quan sát | Điều cần kiểm thử |
|---|---|---|
| Strong/linearizable read | Sau khi write thành công, read tiếp theo phải thấy write theo thứ tự hợp lệ | Read không được trả trạng thái cũ sau điểm xác nhận |
| Read-your-writes | Caller nhìn thấy thay đổi do chính caller vừa ghi | Session hoặc token version được giữ qua replica/routing |
| Monotonic reads | Một caller không quay ngược về phiên bản cũ hơn đã thấy | Routing giữa replica không làm giảm version quan sát |
| Causal consistency | Thay đổi phụ thuộc nhân quả được nhìn thấy theo thứ tự hợp lệ | Không quan sát effect trước cause |
| Eventual consistency | Các bản sao có thể tạm thời khác nhau nhưng sẽ hội tụ nếu hệ thống ổn định | Thời gian hội tụ và invariant cuối cùng |
| Bounded staleness | Độ cũ bị giới hạn theo thời gian hoặc version lag | Staleness không vượt giới hạn hợp đồng |

Eventual consistency không có nghĩa là “có thể sai mãi”. Hợp đồng cần nêu điều kiện nào cho phép hệ thống hội tụ, mục tiêu thời gian hoặc lag tối đa, và hành vi khi điều kiện đó không đạt.

Cũng cần phân biệt **đồng nhất byte-for-byte** với **tương đương nghiệp vụ**. Hai read model có thể có cấu trúc khác nhau nhưng biểu diễn cùng trạng thái nghiệp vụ. Ngược lại, cùng tổng số bản ghi không chứng minh hai bản sao có cùng nội dung.

## 3. Định nghĩa invariant cuối cùng trước khi chạy test

Invariant là điều kiện phải luôn đúng hoặc phải đúng tại một điểm kiểm tra được quy định. Invariant giúp xác định trạng thái cuối cùng có hợp lệ hay không, ngay cả khi dữ liệu đi qua nhiều service.

| Miền nghiệp vụ | Invariant cuối cùng | Bằng chứng |
|---|---|---|
| Đơn hàng | Mỗi order ID chỉ có một đơn hợp lệ; trạng thái tuân theo transition đã định | Order ledger, event sequence và unique constraint |
| Thanh toán | Một ý định thanh toán không tạo hai lần thu tiền | Idempotency key, provider transaction ID và ledger |
| Tồn kho | Tồn kho không âm; reservation được giải phóng hoặc xác nhận đúng một lần | Stock ledger, reservation ID và event history |
| Chuyển tiền | Tổng debit/credit cân bằng theo quy tắc nghiệp vụ | Double-entry ledger và transaction IDs |
| Quyền truy cập | Quyền đã thu hồi không còn hiệu lực sau thời hạn propagation cam kết | Authorization source version và kết quả kiểm tra ở các node |
| Event processing | Mọi event được xác nhận có trạng thái xử lý cuối phù hợp; không mất hoặc nhân đôi tác dụng | Event ID, consumer offset, deduplication record |
| Read model | Projection phản ánh mọi thay đổi đến watermark mục tiêu | Source sequence, projection offset và query result |

Một invariant tốt có thể được kiểm tra tự động, có phạm vi dữ liệu và nguồn chuẩn rõ ràng. Tránh tiêu chí mơ hồ như “dữ liệu trông đúng”.

### Invariant tức thời và invariant cuối cùng

Một số invariant phải đúng ở mọi thời điểm. Ví dụ, một giao dịch không được ghi nhận hai lần hoặc số dư không được âm nếu nghiệp vụ cấm điều đó.

Một số điều kiện có thể tạm thời chưa đúng ở projection eventual-consistent nhưng phải đúng sau hội tụ. Ví dụ, số lượng đơn trong search index có thể chậm hơn database; sau khi consumer bắt kịp, tập order ID phải khớp nguồn chuẩn.

Phải phân loại rõ:
- **Always invariant:** không được vi phạm ở bất kỳ thời điểm nào.
- **Final invariant:** phải đúng khi đạt convergence checkpoint.
- **Bounded transient condition:** được phép lệch tạm thời nhưng chỉ trong giới hạn thời gian/version đã duyệt.

Không dùng nhãn eventual consistency để hợp thức hóa vi phạm invariant vốn phải đúng tức thời.

## 4. Xác định nguồn chuẩn và tập mục tiêu cần hội tụ

Một bài test cần chỉ rõ dữ liệu chuẩn nằm ở đâu và những bản sao nào phải hội tụ. Ví dụ, database primary có thể là nguồn chuẩn; read replica, cache, search index và analytics projection là các mục tiêu đồng bộ khác nhau.

Với từng mục tiêu, ghi:
- Tên thành phần và failure domain.
- Cơ chế nhận thay đổi: replication log, event, CDC, queue hoặc batch.
- Version/sequence/offset có thể dùng để đo tiến độ.
- Chính sách retry, deduplication và thứ tự xử lý.
- Consistency model và freshness bound.
- Invariant áp dụng cho thành phần đó.
- Cách xác định trạng thái đã hội tụ.

Không nên lấy một dashboard “replication healthy” làm bằng chứng duy nhất. Một thành phần có thể báo healthy nhưng còn lag; consumer có thể chạy nhưng đang bỏ qua một partition; cache có thể có hit ratio cao nhưng chứa version cũ.

Nếu có nhiều nguồn ghi hoặc multi-region active-active, cần định nghĩa cách resolve conflict và xác định trạng thái chuẩn. Không thể kết luận hội tụ nếu hệ thống chưa có quy tắc quyết định phiên bản thắng hoặc cách merge dữ liệu.

## 5. Đo convergence time bằng mốc bắt đầu và kết thúc rõ ràng

Cần định nghĩa chính xác timestamp nào bắt đầu đồng hồ và predicate nào dừng đồng hồ.

**Mốc bắt đầu** có thể là:
- Thời điểm database commit thành công.
- Thời điểm transaction được ACK cho caller.
- Thời điểm event/outbox được publish bền vững.
- Thời điểm partition/replica trở lại sau một failure.

Với phép đo lan truyền write, nên bắt đầu từ mốc write được xác nhận theo hợp đồng. Nếu đo từ lúc client gửi request, thời gian sẽ bao gồm cả xử lý request; điều đó hữu ích cho user-visible latency nhưng cần đặt tên khác.

**Mốc kết thúc** chỉ đạt khi mọi mục tiêu bắt buộc thỏa predicate:
1. Replica đã áp dụng source log đến sequence của write.
2. Consumer đã xử lý event tương ứng và commit offset.
3. Cache/read model trả đúng source version.
4. Các invariant cuối cùng được đối soát với nguồn chuẩn.
5. Điều kiện vẫn đúng trong cửa sổ xác nhận nếu hệ thống có thể tạm hội tụ rồi lại lệch.

Công thức:

\[
T_{convergence} = t_{all\_targets\_consistent} - t_{write\_committed}
\]

Nếu có nhiều mục tiêu, thời gian hội tụ toàn hành trình là thời điểm mục tiêu chậm nhất đạt predicate, trừ khi hợp đồng cho phép một số mục tiêu không thuộc phạm vi.

Ping thành công chỉ cho biết một đường mạng phản hồi. Nó không chứng minh replica đã áp dụng log, consumer đã xử lý event hoặc read model đã cập nhật. Cần probe dữ liệu theo version/ID cụ thể.

## 6. Dùng version, sequence và watermark thay cho suy luận từ đồng hồ

Đồng hồ trên nhiều host có thể lệch nhau. Nếu chỉ so sánh timestamp wall-clock, nhóm có thể tính sai thứ tự sự kiện hoặc thời gian hội tụ.

Các tín hiệu đáng tin cậy hơn có thể gồm:
- Database commit sequence, LSN hoặc transaction ID.
- Event sequence hoặc partition offset.
- Projection checkpoint hoặc consumer committed offset.
- Monotonic version của entity.
- Watermark cho một tập dữ liệu hoặc partition.
- Causal token/session token nếu hệ thống hỗ trợ.

Ví dụ, write tạo entity version 42. Replica chỉ được coi là bắt kịp entity đó khi nó trả version ít nhất 42 và nội dung thỏa invariant. Với event stream, projection chỉ được coi là bắt kịp khi offset đã vượt qua event sequence cần thiết và query phản ánh đúng thay đổi.

Timestamp vẫn hữu ích để đo latency, nhưng cần đồng bộ clock, ghi clock source và đánh giá skew. Nếu có clock uncertainty, báo cáo phải thể hiện sai số hoặc dùng mốc monotonic phù hợp cho duration trên cùng process.

## 7. Thiết kế probe để phát hiện trạng thái cũ và hội tụ

Probe nên kiểm tra cùng một ý định ghi trên nhiều đường đọc. Mỗi operation test cần ID ổn định, version mong đợi và thời điểm commit được ghi lại.

Một probe có thể:
1. Gửi write với operation ID duy nhất.
2. Chờ xác nhận commit theo API contract.
3. Poll các read target bằng cùng entity ID hoặc query key.
4. Ghi version, offset, response status và timestamp của từng lần đọc.
5. Xác định khi tất cả target đạt version/predicate yêu cầu.
6. Chạy invariant check từ nguồn chuẩn và read model.
7. Giữ kết quả qua cửa sổ xác nhận để phát hiện trạng thái dao động.

Polling cần có interval và deadline hợp lý. Poll quá dày có thể tự tạo tải lên hệ thống đang suy giảm; poll quá thưa làm thời gian đo bị lượng tử hóa và bỏ qua thời điểm hội tụ thực tế. Có thể dùng backoff cho probe nhưng phải ghi lịch polling để diễn giải độ chính xác của convergence time.

Probe không nên chỉ đọc cùng một replica nhiều lần. Cần xác định cách routing để quan sát các replica hoặc read endpoint thuộc phạm vi test. Nếu load balancer chọn replica ngẫu nhiên, cần ghi node/region được phục vụ hoặc dùng cơ chế test-only để quan sát mục tiêu mà không thay đổi semantics production.

## 8. Kiểm tra bất biến trên dữ liệu cuối cùng

Khi tất cả mục tiêu được cho là hội tụ, chạy kiểm tra cuối cùng dựa trên nguồn chuẩn.

Các nhóm kiểm tra thường dùng:
- **Completeness:** mọi operation đã ACK có mặt trong nguồn dữ liệu cuối.
- **Uniqueness:** không có side effect hoặc resource trùng theo khóa nghiệp vụ.
- **Referential integrity:** quan hệ giữa order/payment/reservation/user hợp lệ.
- **Conservation:** tổng debit/credit hoặc số lượng trước/sau khớp quy tắc.
- **Ordering:** các transition/event phụ thuộc nhân quả không bị đảo thứ tự.
- **Monotonicity:** version không quay lùi; trạng thái terminal không bị ghi đè bởi event cũ.
- **Tenant isolation:** dữ liệu không rò sang tenant khác.
- **Freshness:** version/age không vượt giới hạn.
- **Idempotency:** replay cùng operation không tạo thêm tác dụng.
- **No acknowledged loss:** mọi ghi đã được xác nhận đều được bảo toàn theo durability contract.

Đừng chỉ so sánh tổng row count. Một record mất và một record trùng có thể làm tổng số không đổi. Hãy dùng ID duy nhất, checksum logic, aggregate theo partition và ledger độc lập.

Với dữ liệu lớn, có thể kiểm tra theo partition hoặc hash tree/Merkle tree để khoanh vùng khác biệt. Cần ghi thuật toán canonicalization: cùng dữ liệu nhưng thứ tự field, encoding hoặc timestamp format khác nhau có thể tạo hash khác dù ý nghĩa nghiệp vụ tương đương.

## 9. Failure mode ảnh hưởng đến convergence

Kiểm thử độ tin cậy nên tiêm lỗi vào đường lan truyền dữ liệu, không chỉ làm một service ngừng hoàn toàn.

| Failure mode | Tác động có thể xảy ra | Bằng chứng cần theo dõi |
|---|---|---|
| Network partition ngắn | Replica/consumer tạm mất kết nối | Replication lag, reconnect và sequence gap |
| Message delay | Event đến chậm | Queue age, consumer lag và convergence duration |
| Message duplicate | Cùng event được giao nhiều lần | Deduplication hit và side effect count |
| Message reorder | Event sau đến trước event trước | Sequence gap, version conflict và invariant |
| Consumer restart | Offset/lease được khôi phục | Rebalance time, committed offset và replay |
| Replica failover | Đổi primary hoặc replica đọc | Leader epoch, log position và read freshness |
| Cache flush | Read model tạm thiếu dữ liệu | Origin load, cache version và warming time |
| Origin overload | Replication/refresh chậm hơn | QPS, queue growth và capacity saturation |
| Retry storm | Event/request được gửi lại quá mức | Retry rate, duplicate delivery và budget |
| Clock skew | Timestamp không phản ánh thứ tự thật | Clock offset và sequence-based ordering |

Một bài test cần ghi rõ fault được tiêm vào thành phần nào, trong bao lâu, mức độ và cách xác minh fault thực sự tác động. Nếu injector không tạo được partition hoặc delay như kế hoạch, kết quả không đủ điều kiện để kết luận PASS.

## 10. Kiểm thử event delivery: duplicate, reorder và replay

Hệ thống event-driven thường có delivery at-least-once. Consumer có thể nhận lại event sau timeout, restart hoặc mất ACK. Do đó, kiểm tra convergence cần xác minh cả tiến độ và tác dụng nghiệp vụ.

Các câu hỏi:
- Event ID có duy nhất và được lưu trong deduplication record không?
- Consumer commit offset sau khi side effect bền vững hay trước?
- Event đến sai thứ tự có được buffer, reject hoặc xử lý theo version?
- Replay có tái tạo cùng trạng thái hay tạo side effect mới?
- Dead-letter event được điều tra và replay ra sao?
- Một event bị mất có được phát hiện qua sequence gap hoặc reconciliation không?

Đối với một aggregate, có thể dùng version tăng đơn điệu. Consumer chỉ áp dụng event nếu version đúng thứ tự hoặc có thể xác định cách merge. Event cũ đến muộn không được ghi đè trạng thái mới hơn.

## 11. Tính convergence time trong nhiều lần chạy

Một lần chạy thành công không đủ để xác lập SLO. Hãy lặp test với workload, key distribution, failure duration và topology đại diện.

Các thống kê cần báo cáo:
- p50, p95, p99 và maximum convergence time.
- Tỷ lệ operation không hội tụ trong deadline.
- Tỷ lệ invariant cuối cùng đạt.
- Số lần event retry/duplicate/reorder.
- Thời gian queue drain và replication catch-up.
- Convergence time theo partition, tenant, region và loại operation.
- Khoảng thời gian đo thiếu do telemetry hoặc probe không hợp lệ.

Nếu một operation không hội tụ trước deadline, không loại nó khỏi phân vị bằng cách chỉ tính các operation thành công. Cần báo tỷ lệ timeout/non-converged riêng và nêu cách xử lý trong SLO.

## 12. Phân biệt convergence time, RTO và RPO

Ba đại lượng này liên quan nhưng không thay thế nhau.

- **Convergence time:** thời gian để các replica/read model đạt consistency predicate sau một write hoặc sau khi replication tiếp tục.
- **RTO:** thời gian để dịch vụ/hành trình trở lại mức hoạt động được chấp nhận sau sự cố.
- **RPO:** mức dữ liệu tối đa có thể mất, xác định từ điểm dữ liệu nhất quán có thể phục hồi so với dữ liệu đã xác nhận.

Ví dụ, database primary có thể được failover và API nhận ghi lại trong 40 giây (RTO), nhưng read model cần thêm 90 giây để bắt kịp (convergence time). Nếu một số transaction đã ACK trước sự cố không xuất hiện ở primary mới, RPO/data-loss criterion có thể bị vi phạm dù API đã hoạt động.

Báo cáo nên ghi riêng:
- service restored;
- write path restored;
- replication caught up;
- read model converged;
- final invariants verified.

## 13. Thiết kế reliability experiment

Một giả thuyết mẫu:

> Khi replication hoặc event delivery bị trì hoãn trong một cửa sổ fault có kiểm soát, hệ thống vẫn bảo toàn các write đã ACK, không tạo side effect trùng và đưa mọi read target về consistency predicate trong convergence SLO sau khi dependency phục hồi.

Các bước:
1. **Định nghĩa contract:** chọn consistency model, nguồn chuẩn, target replicas/read models, invariant và deadline.
2. **Tạo dữ liệu test:** dùng operation/entity ID duy nhất, version và ledger đối soát.
3. **Baseline:** chạy workload bình thường; đo lag, convergence và invariant.
4. **Tiêm fault:** delay/drop/reorder/duplicate event hoặc partition một dependency trong phạm vi test.
5. **Duy trì workload:** tiếp tục write/read probes theo mô hình đã định; ghi offered load và achieved throughput.
6. **Phục hồi:** loại bỏ fault, quan sát retry/replay, queue drain và replication catch-up.
7. **Đo hội tụ:** poll target bằng ID/version, ghi thời điểm từng target đạt predicate.
8. **Kiểm tra cuối:** đối soát invariant trên nguồn chuẩn và các read model.
9. **Kết luận:** so sánh convergence distribution, SLI/SLO, RTO/RPO và safety invariant.

Không nên dừng workload ngay khi fault kết thúc nếu mục tiêu là kiểm tra khả năng hội tụ dưới tải. Request mới và công việc backlog thường cùng cạnh tranh capacity trong recovery.

## 14. Metric và SLI/SLO cần theo dõi

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Replication | Replication lag, applied log sequence, replica state | Replica đã áp dụng đến đâu? |
| Event pipeline | Consumer lag, offset, oldest event age, retry/DLQ count | Event có được xử lý đầy đủ và đúng tiến độ? |
| Read model | Source version, projection watermark, freshness age | Projection đã phản ánh write mục tiêu chưa? |
| Convergence | Per-operation convergence duration, non-converged count | Mất bao lâu để đạt predicate? |
| Correctness | Missing/duplicate IDs, invariant violations, version regression | Trạng thái cuối có đúng không? |
| Workload | Offered/achieved throughput, p95/p99, error rate | Hệ thống có phục vụ tải trong lúc hội tụ không? |
| Recovery | Queue drain time, service restored, RTO/RPO | Phục hồi tổng thể có đạt mục tiêu không? |

SLO cần nêu mẫu số, cửa sổ và điều kiện loại trừ. Ví dụ: 99% write thuộc nhóm eventual-consistent phải được phản ánh ở tất cả read target bắt buộc trong 5 giây; không có write đã ACK bị mất; invariant tài chính không được vi phạm. Các giá trị là minh họa và cần được chủ dịch vụ phê duyệt.

Không dùng trung bình để che tail. Nếu p50 là 200 ms nhưng p99 là 40 giây, một nhóm caller vẫn có thể nhìn thấy dữ liệu cũ quá lâu. Theo dõi phân bố theo operation type, region, partition và tenant class.

## 15. Ví dụ thực hành: đơn hàng và search projection

Giả sử Order Service ghi đơn vào database và phát OrderCreated event. Search projection tiêu thụ event để cập nhật chỉ mục tìm kiếm. API tạo đơn trả thành công sau khi database commit; search index có thể cập nhật sau đó.

**Chuẩn bị:** mỗi đơn test có order ID duy nhất. Ghi commit sequence và event ID. Xác định invariant: order đã ACK phải tồn tại; không có order trùng; search projection cuối cùng phải hiển thị đúng trạng thái/version.

**Baseline:** chạy write workload, đo thời gian từ commit đến lúc search query trả version mới. Ghi p50/p95/p99 và consumer lag.

**Fault:** trì hoãn consumer hoặc broker delivery trong một khoảng đã định; tiếp tục tạo đơn và query search. Ghi stale-read count, event age, retry và queue depth.

**Recovery:** bỏ delay, để consumer replay backlog. Đo thời gian từ event cuối cùng được giải phóng đến khi projection bắt kịp watermark. Giữ workload mới để kiểm tra backlog có drain trong khi vẫn nhận event mới không.

**Final invariant:** đối chiếu toàn bộ order ID đã ACK với database và search projection; kiểm tra duplicate, missing, trạng thái sai và version regression. Nếu search index hội tụ nhưng thiếu một order đã ACK, test vẫn FAIL.

## 16. PASS, FAIL và INCONCLUSIVE

**PASS** khi:
- Fault được xác minh và workload đạt mục tiêu.
- Các write đã ACK được bảo toàn theo durability contract.
- Các invariant tức thời không bị vi phạm.
- Tất cả target bắt buộc hội tụ trong convergence SLO.
- Invariant cuối cùng đúng trên nguồn chuẩn và read model.
- Không có side effect trùng, mất event hoặc version regression ngoài policy.
- RTO/RPO đạt nếu bài test có kịch bản phục hồi sự cố.

**FAIL** khi có bằng chứng:
- Write đã ACK bị mất hoặc side effect bị nhân đôi.
- Invariant bắt buộc bị vi phạm.
- Target không hội tụ trong deadline.
- Replica/projection quay lùi version hoặc bỏ qua sequence.
- Event bị mất mà không được phát hiện/khôi phục.
- Queue backlog không drain hoặc hệ thống không trở lại SLO trong mục tiêu.

**INCONCLUSIVE** khi:
- Fault injector không tạo được điều kiện dự kiến.
- Workload generator không đạt arrival rate.
- Thiếu telemetry/version/watermark để xác định convergence.
- Không có nguồn chuẩn độc lập để kiểm tra invariant.
- Test bị dừng trước cửa sổ quan sát cần thiết và chưa có vi phạm khác được xác minh.

Không kết luận PASS chỉ vì mọi endpoint trả HTTP 200. Cũng không kết luận FAIL chỉ vì một replica tạm thời cũ nếu consistency contract cho phép staleness trong giới hạn. Kết luận phải dựa trên contract và bằng chứng.

## 17. Điều kiện dừng và an toàn dữ liệu

Kiểm thử consistency có thể tạo backlog lớn, tăng replication lag hoặc gây ảnh hưởng đến tenant khác. Trước khi chạy, giới hạn namespace, tenant, partition, operation rate và thời gian fault.

Điều kiện dừng có thể gồm:
- Phát hiện mất write đã ACK hoặc invariant tức thời bị vi phạm.
- Replication lag/queue age vượt ngưỡng an toàn.
- Database, broker hoặc read model vượt capacity.
- Fault lan ra ngoài phạm vi test.
- Dữ liệu test có nguy cơ trộn với production.
- Collector/probe không còn đủ tin cậy để đánh giá.
- Có dấu hiệu split-brain hoặc quyền ghi không rõ.

Khi dừng, loại bỏ fault theo runbook, giữ lại event timeline và checkpoint, để hệ thống phục hồi trong phạm vi được phép rồi chạy reconciliation. Không xóa queue hoặc reset offset để làm backlog biến mất nếu chưa xác định tác động dữ liệu.

## 18. Mẫu kế hoạch kiểm chứng invariant và convergence

~~~yaml
distributed_convergence_experiment:
  experiment_id: order-search-convergence-01
  consistency_contract:
    model: eventual_with_bounded_convergence
    convergence_slo: approved_duration
    required_targets:
      - order_database_replica
      - search_projection
  source_of_truth:
    component: order_database
    version_field: commit_sequence
  workload:
    model: open_loop
    arrival_rate: approved_rate
    continue_during_recovery: true
  operations:
    id_field: order_id
    event_id_field: event_id
    expected_version: source_sequence
  fault:
    type:
      - event_delay
      - consumer_restart
    fault_id: consistency-fault-01
    duration: approved_window
  invariants:
    - every_acknowledged_order_exists
    - no_duplicate_order_id
    - projection_version_not_behind_after_convergence
    - no_invalid_state_transition
  measurements:
    - replication_lag
    - consumer_oldest_event_age
    - projection_watermark
    - per_operation_convergence_time
    - stale_read_count
    - missing_and_duplicate_ids
    - queue_drain_time
  acceptance:
    all_required_targets_converged: true
    final_invariants_pass: true
    convergence_within_slo: true
  stop_conditions:
    - acknowledged_write_loss
    - immediate_invariant_violation
    - out_of_scope_impact
    - dependency_safety_threshold_exceeded
~~~

Các giá trị approved cần thay bằng consistency contract, capacity và SLO thực tế. Mỗi test run cần lưu manifest, run ID, source version, fault timeline, probe results và reconciliation report.

## 19. Những sai lầm thường gặp

- **Chỉ so sánh row count.** Một record mất và một record trùng có thể làm count không đổi.
- **Không định nghĩa nguồn chuẩn.** Không biết dữ liệu nào là căn cứ để kết luận.
- **Đo từ lúc gửi request mà không nêu rõ.** Duration bị trộn giữa xử lý request và propagation.
- **Dùng wall-clock làm thứ tự duy nhất.** Clock skew có thể làm sai timeline; cần sequence/version.
- **Chỉ kiểm tra một replica.** Các target khác có thể vẫn lag.
- **Chỉ đo trung bình convergence time.** Tail latency và operation không hội tụ bị che khuất.
- **Dừng workload khi fault kết thúc.** Bỏ qua khả năng drain backlog dưới tải mới.
- **Bỏ qua duplicate/reorder event.** Projection có thể hội tụ về trạng thái sai.
- **Coi queue depth bằng không là đủ.** Event có thể bị dead-letter hoặc mất; cần đối soát IDs và offsets.
- **Đánh đồng convergence time với RTO/RPO.** Chúng đo các mục tiêu khác nhau.
- **Chấp nhận mọi stale read vì hệ thống eventual-consistent.** Staleness vẫn cần giới hạn theo contract.
- **Không giữ bằng chứng cuối cùng.** Không thể tái kiểm tra invariant hoặc xác định thời điểm hội tụ.

Kiểm chứng bất biến cuối cùng cùng thời gian đạt nhất quán cần kết hợp consistency contract, version/watermark, probe trên mọi target và đối soát từ nguồn chuẩn. Convergence time cho biết hệ thống mất bao lâu để các bản sao đạt trạng thái cần thiết; invariant cuối cùng chứng minh trạng thái đó có đúng về nghiệp vụ hay không. Chỉ khi cả hai đạt trong workload và failure condition đã định, nhóm mới có bằng chứng đáng tin cậy rằng hệ thống phân tán phục hồi đúng sau lỗi.
