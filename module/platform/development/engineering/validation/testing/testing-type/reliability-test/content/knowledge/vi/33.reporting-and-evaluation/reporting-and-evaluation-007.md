# Nêu giới hạn môi trường và khả năng áp dụng kết luận

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả các khác biệt giữa môi trường kiểm thử và môi trường vận hành có thể làm thay đổi kết quả reliability.
- Đánh giá mức độ đại diện của hạ tầng, cấu hình, dữ liệu, workload, dependency và điều kiện vận hành.
- Phân biệt kết luận được chứng minh trực tiếp với giả thuyết hoặc ngoại suy chưa được kiểm chứng.
- Xác định phạm vi áp dụng của kết quả theo phiên bản, topology, tải, thời gian quan sát và failure mode.
- Trình bày giới hạn của phép đo, độ bất định, yếu tố gây nhiễu và rủi ro còn lại trong báo cáo.
- Đề xuất thử nghiệm bổ sung hoặc biện pháp giám sát khi bằng chứng chưa đủ để áp dụng kết luận rộng hơn.

## 1. Một kết quả kiểm thử chỉ có ý nghĩa trong phạm vi điều kiện đã kiểm tra

Một bài kiểm thử độ tin cậy có thể cho thấy dịch vụ duy trì SLO trong một workload, topology và thời gian cụ thể. Kết quả đó là bằng chứng hữu ích, nhưng không tự động chứng minh dịch vụ sẽ có cùng hành vi ở mọi môi trường, mọi mức tải hoặc mọi dạng sự cố.

Ví dụ, một bài fault injection chạy trên staging với ba replica, một database nhỏ và tải cố định có thể chứng minh cơ chế timeout và retry hoạt động trong cấu hình đó. Nó chưa đủ để khẳng định hệ thống production với nhiều zone, lượng dữ liệu lớn, traffic burst và dependency thật sẽ phục hồi giống hệt.

Mọi kết luận cần trả lời bốn câu hỏi:

1. **Đã kiểm tra điều gì?** Phiên bản, cấu hình, topology, dữ liệu, workload, failure mode và cửa sổ đo cụ thể.
2. **Đã quan sát được gì?** SLI, lỗi, hành vi nghiệp vụ, tính nhất quán dữ liệu, thời gian phục hồi và bằng chứng liên quan.
3. **Kết quả áp dụng tới đâu?** Những môi trường hoặc điều kiện nào đủ tương đồng để sử dụng kết luận.
4. **Điều gì chưa được chứng minh?** Khác biệt, giới hạn mẫu, failure mode chưa thử và giả định còn phụ thuộc.

Việc nêu giới hạn không làm giảm giá trị của kết quả. Nó giúp người đọc biết chính xác bằng chứng hỗ trợ quyết định nào và cần thêm kiểm tra gì trước khi mở rộng phạm vi.

## 2. Đánh giá mức độ đại diện của môi trường

### 2.1 Hạ tầng và topology

Các yếu tố hạ tầng có thể làm thay đổi đáng kể khả năng chịu lỗi:

- Số lượng instance, node, replica và cách phân bố giữa zone/region.
- Loại CPU, memory, disk, network interface và giới hạn tài nguyên.
- Container runtime, kernel, hypervisor, orchestration platform và phiên bản.
- Load balancer, service mesh, proxy, NAT, firewall và DNS.
- Cơ chế autoscaling, scheduling, eviction, failover và health probe.
- Khoảng cách mạng, latency nền và failure domain dùng chung.

Ví dụ, một bài test trên một node duy nhất không chứng minh được khả năng failover giữa zone. Một thử nghiệm với replica nằm cùng rack có thể không đại diện cho sự cố mất cả zone. Một môi trường có disk nhanh hơn production có thể che giấu backlog khi database flush dữ liệu hoặc khôi phục WAL.

Hãy ghi rõ topology thực tế và topology mục tiêu. Nếu không thể tái tạo production, mô tả phần khác biệt cùng cơ chế có thể bị ảnh hưởng.

### 2.2 Cấu hình và phiên bản phần mềm

Khác biệt nhỏ về cấu hình có thể làm thay đổi kết quả:

| Thành phần | Thông tin cần đối chiếu | Ảnh hưởng có thể có |
| --- | --- | --- |
| Ứng dụng | Release, image digest, feature flag, runtime | Logic retry, timeout hoặc xử lý trạng thái khác nhau. |
| Database | Engine/version, schema, parameter, extension | Transaction, replication, query plan và recovery khác nhau. |
| Connection pool | Pool size, idle timeout, max lifetime, validation | Số kết nối stale, thời gian chờ và tải database khác nhau. |
| Orchestration | Probe, resource request/limit, rollout strategy | Restart, scheduling và thời gian sẵn sàng khác nhau. |
| Network | DNS, proxy, service mesh, timeout và retry policy | Latency, reset, routing và hành vi khi mất kết nối khác nhau. |
| Observability | Sampling, retention, metric labels, alert threshold | Khả năng phát hiện và độ đầy đủ của bằng chứng khác nhau. |

Một kết luận về phiên bản ứng dụng chỉ có thể áp dụng khi các thay đổi cấu hình và dependency được ghi nhận. Nếu phiên bản mới được thử cùng cấu hình khác, không thể quy toàn bộ chênh lệch cho code mà không kiểm soát yếu tố đó.

### 2.3 Dữ liệu và trạng thái ban đầu

Khối lượng, phân bố và độ tuổi dữ liệu ảnh hưởng đến hiệu năng cũng như khả năng phục hồi. Database thử nghiệm có ít bản ghi, index nhỏ và ít dữ liệu nóng có thể phục hồi nhanh hơn production. Cache rỗng, cache nóng, replica lag và queue backlog cũng tạo ra những trạng thái khác nhau.

Ghi lại:

- Số lượng bản ghi, kích thước database, object và index.
- Phân bố dữ liệu theo tenant, key nóng/lạnh, kích thước payload và tỷ lệ đọc/ghi.
- Tuổi dữ liệu, retention, transaction log volume và mức độ phân mảnh nếu liên quan.
- Trạng thái cache, connection pool, queue, consumer checkpoint và replica.
- Tập giao dịch đã xác nhận dùng làm mốc đối chiếu.

Nếu dữ liệu production không thể sao chép vì lý do bảo mật, có thể dùng dữ liệu tổng hợp hoặc đã ẩn danh. Tuy nhiên, cần đánh giá liệu phân bố và đặc tính truy cập có còn đại diện hay không.

## 3. Workload và điều kiện vận hành có đại diện không?

### 3.1 Tốc độ và hình dạng tải

Một workload cố định có thể không phản ánh lưu lượng thực tế. Production có thể có giờ cao điểm, burst, mùa vụ, tenant lớn, tỷ lệ đọc/ghi khác nhau hoặc nhiều client retry cùng lúc.

Hãy mô tả:

- Arrival rate, concurrency, think time và phân bố thời gian đến.
- Tỷ lệ thao tác đọc, ghi, cập nhật, batch và background job.
- Payload size, key distribution, cache hit ratio và số tenant.
- Ramp-up, hold, burst, ramp-down và thời gian chạy dài hạn.
- Tỷ lệ request thành công, timeout, retry, rejected và cancelled.

Nếu bài test dùng closed workload với số user cố định, kết luận về khả năng tiếp nhận open arrival rate cần được giới hạn. Khi dịch vụ chậm, closed workload tự giảm tốc độ tạo request; điều đó có thể che giấu tình huống upstream tiếp tục gửi công việc.

### 3.2 Failure mode và tương quan sự cố

Thử một dependency timeout riêng lẻ không chứng minh hệ thống chịu được nhiều lỗi đồng thời. Trong vận hành, database chậm có thể đi cùng network congestion, retry tăng và node bị throttling. Sự cố có thể lan truyền qua các dependency dùng chung.

Ghi rõ loại fault đã thử:

- Latency, packet loss, reset, DNS failure hoặc network partition.
- Dependency unavailable, timeout, lỗi trả về hoặc dữ liệu cũ.
- CPU/memory/disk pressure và quá tải.
- Instance, node, zone hoặc region failure.
- Clock skew, credential expiry hoặc certificate rotation.
- Backup restore, failover, replay và reconciliation.

Nêu cả fault chưa thử và tương tác chưa kiểm tra. Không suy rộng từ một lỗi đơn lẻ sang mọi dạng sự cố.

### 3.3 Thời gian quan sát

Một bài test ngắn có thể bỏ lỡ memory leak, certificate expiry, job định kỳ, connection lifetime hoặc backlog tăng chậm. Kết luận về chạy dài hạn cần nêu thời lượng thực tế, số chu kỳ đã đi qua và trạng thái tài nguyên theo thời gian.

Ví dụ, chạy soak test 2 giờ không đủ chứng minh hệ thống ổn định qua chu kỳ rotation certificate 30 ngày. Có thể mô phỏng expiry trong môi trường thử nghiệm, nhưng phải ghi rõ đây là mô phỏng và kiểm tra liệu nó có tương đương cơ chế production hay không.

## 4. Phân biệt tính hợp lệ nội tại và khả năng áp dụng bên ngoài

Hai câu hỏi cần được tách biệt:

- **Tính hợp lệ nội tại (internal validity):** kết quả trong thử nghiệm có đáng tin không? Fault có thực sự được áp dụng? Đo lường có chính xác? Có yếu tố gây nhiễu hoặc sai lệch không? Hệ thống có được kiểm tra đúng theo giả thuyết không?
- **Khả năng áp dụng bên ngoài (external validity):** kết quả có thể áp dụng cho môi trường, phiên bản, tải hoặc nhóm người dùng khác không? Những khác biệt nào có thể làm thay đổi kết quả?

Một thử nghiệm có thể có internal validity cao nhưng external validity hạn chế. Ví dụ, fault injection được kiểm soát chính xác trong một cell staging và cho thấy circuit breaker mở đúng ngưỡng. Kết quả đó đáng tin cho cell và cấu hình đã thử, nhưng chưa chứng minh mọi region production có cùng latency dependency hoặc cùng timeout budget.

Ngược lại, môi trường giống production nhưng công cụ tiêm lỗi không xác nhận được tác động thực tế sẽ làm giảm internal validity. Cần chứng minh cả hai: thử nghiệm được thực hiện đúng và điều kiện thử nghiệm đủ đại diện cho kết luận mong muốn.

## 5. Những loại giới hạn cần ghi trong báo cáo

### 5.1 Giới hạn về môi trường

Ghi các khác biệt giữa môi trường thử nghiệm và môi trường mục tiêu, ví dụ:

- Ít node/replica hơn, chỉ có một zone hoặc không có region dự phòng.
- Dùng database nhỏ hơn, loại storage khác hoặc không có proxy production.
- Không có traffic từ bên ngoài, không dùng dữ liệu thật hoặc thiếu tenant lớn.
- Không chạy autoscaling, backup schedule, batch job hoặc security rotation thực tế.
- Dùng dependency giả lập thay cho nhà cung cấp hoặc hệ thống tích hợp thật.

Nêu rõ khác biệt có thể làm kết quả lạc quan hay bi quan. Ví dụ, dependency giả lập có thể trả lỗi ổn định và nhanh hơn một hệ thống thật đang quá tải; điều đó không phản ánh retry storm hoặc timeout dài.

### 5.2 Giới hạn về dữ liệu và phép đo

Các giới hạn thường gặp:

- Số request hoặc số lần fault quá ít để ước lượng tần suất lỗi hiếm.
- Thời gian quan sát không bao phủ chu kỳ dài hoặc sự kiện hiếm.
- Metric bị sampling, log bị rotate hoặc trace không được thu thập đầy đủ.
- Clock skew làm sai thứ tự log hoặc thời điểm đo.
- Load generator không phát đủ tải mục tiêu hoặc trở thành bottleneck.
- Mẫu dữ liệu tổng hợp không tái hiện phân bố production.
- Định nghĩa success/error khác với SLI chính thức.

Khi số lần quan sát ít, báo cả count, exposure và khoảng tin cậy. Không kết luận “không có lỗi” đồng nghĩa xác suất lỗi bằng zero.

### 5.3 Giới hạn về quy trình và con người

Khôi phục có thể phụ thuộc thao tác thủ công, quyền đặc biệt hoặc người có kinh nghiệm. Nếu diễn tập chỉ thành công khi một chuyên gia thực hiện các bước ngoài runbook, quy trình chưa được chứng minh là có thể lặp lại bởi đội vận hành thông thường.

Ghi rõ:

- Bước nào tự động, bước nào thủ công.
- Quyền truy cập cần thiết và cách cấp quyền khẩn cấp.
- Người hoặc vai trò thực hiện, phê duyệt và xác minh.
- Runbook có đầy đủ và có thể dùng bởi người khác không.
- Thời gian chờ phê duyệt hoặc phụ thuộc nhà cung cấp có được tính vào RTO không.

## 6. Không ngoại suy quá mức từ một kết quả

Một kết quả chỉ nên được mở rộng khi các yếu tố quan trọng tương đương hoặc có bằng chứng bổ sung hỗ trợ việc ngoại suy.

| Kết quả quan sát | Kết luận hợp lý | Kết luận chưa được chứng minh |
| --- | --- | --- |
| Một replica bị dừng trong staging và traffic được chuyển sang replica còn lại. | Cơ chế failover hoạt động trong topology và tải đã thử. | Toàn bộ region có thể mất mà dịch vụ vẫn đạt RTO. |
| API giữ p99 dưới ngưỡng ở 200 RPS trong 15 phút. | SLI đạt ngưỡng trong workload và cửa sổ đo đó. | Dịch vụ chịu được 2.000 RPS hoặc tải kéo dài nhiều ngày. |
| Database restore từ một full backup thành công. | Quy trình restore artifact đó hoạt động trong môi trường thử nghiệm. | PITR luôn đạt RPO hoặc mọi backup chain đều giải mã được. |
| Không phát hiện lỗi trong 5.000 request. | Không quan sát thấy lỗi trong mẫu đó. | Tỷ lệ lỗi bằng 0 hoặc đạt mọi SLO dài hạn. |
| Circuit breaker mở khi dependency timeout trong test. | Cấu hình breaker phản ứng đúng với failure mode đã mô phỏng. | Hệ thống chịu được mọi dạng lỗi dependency hoặc lỗi đồng thời. |
| Một phiên bản chạy ổn định trên một loại node. | Phiên bản đó hoạt động trong cấu hình node đã thử. | Mọi kiến trúc CPU, kernel và region đều có cùng hành vi. |

Hãy dùng ngôn ngữ có phạm vi như “đã quan sát trong cấu hình X”, “hỗ trợ giả thuyết Y trong điều kiện Z” hoặc “chưa kiểm chứng với failure mode W”. Tránh các tuyên bố tuyệt đối như “hệ thống luôn phục hồi”, “không thể mất dữ liệu” hoặc “đạt production-ready” nếu bằng chứng không bao phủ các điều kiện tương ứng.

## 7. Cách đánh giá mức độ áp dụng

Có thể dùng ma trận so sánh giữa môi trường thử nghiệm và môi trường mục tiêu. Với mỗi yếu tố, đánh giá:

- **Equivalent:** tương đương hoặc được chứng minh không ảnh hưởng tới kết luận.
- **Different but bounded:** khác biệt đã biết và có thể định lượng; ảnh hưởng được giới hạn.
- **Unknown:** chưa có bằng chứng về mức độ khác biệt.
- **Not tested:** chưa đưa vào phạm vi thử nghiệm.

Ví dụ:

| Yếu tố | Test environment | Target environment | Đánh giá | Ảnh hưởng tới kết luận |
| --- | --- | --- | --- | --- |
| Application version | Cùng image digest | Cùng image digest | Equivalent | Hỗ trợ áp dụng kết quả về code. |
| Replica topology | 3 replica, 1 zone | 6 replica, 3 zone | Different but bounded | Chưa chứng minh failover mất zone. |
| Database size | 50 GB | 2 TB | Different | Thời gian restore và index recovery có thể dài hơn. |
| Traffic profile | 200 RPS constant | Burst và peak 1.500 RPS | Different | Chưa áp dụng kết luận capacity cho peak. |
| External dependency | Stub | Provider thật | Unknown | Retry và latency thực có thể khác. |
| Backup encryption | KMS test key | KMS production key | Not tested | Chưa chứng minh quyền và khả năng giải mã production. |

Không nên cộng các đánh giá thành một điểm số duy nhất nếu không có phương pháp trọng số rõ. Một khác biệt ở key management hoặc consistency có thể quan trọng hơn nhiều khác biệt nhỏ về CPU.

## 8. Liên hệ kết luận với SLI, SLO, RTO và RPO

Khi báo cáo reliability, mỗi kết luận cần gắn với chỉ số và điều kiện đo:

- **SLI:** chỉ số thực tế đã đo, định nghĩa tử số/mẫu số và nguồn dữ liệu.
- **SLO:** mục tiêu so sánh, cửa sổ đo và phạm vi endpoint/operation.
- **RTO:** mốc bắt đầu sự cố, mốc kết thúc phục hồi và điều kiện nghiệp vụ tại mốc kết thúc.
- **RPO:** điểm dữ liệu phục hồi, giao dịch đã xác nhận bị thiếu và cách tính khoảng mất dữ liệu.

Ví dụ, báo cáo có thể kết luận: “Trong staging với 3 replica trên một zone, ở mức 200 RPS constant trong 30 phút, error rate của luồng đọc giữ dưới SLO 0,5%. Khi dừng một replica, service phục hồi trong 18 giây và không phát hiện giao dịch đọc sai. Chưa kiểm tra mất zone, burst traffic hoặc database restore.”

Cách viết này giúp người đọc hiểu điều gì đã đạt và giới hạn nào còn lại. Nếu SLO chính thức áp dụng cho production peak, kết quả ở 200 RPS chỉ là bằng chứng một phần.

RTO/RPO cũng cần được đo trong môi trường có mức dữ liệu và dependency tương ứng. Restore một database nhỏ có thể cho thời gian thấp hơn nhiều so với production. Nếu chỉ đo thời gian process online mà chưa kiểm tra giao dịch, không được xem đó là RTO nghiệp vụ.

## 9. Viết giới hạn và giả định trong báo cáo

Một mục “Scope and limitations” nên ngắn, cụ thể và có thể hành động. Cấu trúc gợi ý:

```text
Phạm vi đã kiểm tra
- Phiên bản ứng dụng và cấu hình:
- Topology, tài nguyên và dependency:
- Workload và dữ liệu:
- Failure mode, cường độ và thời lượng:
- Số lần lặp và thời gian quan sát:

Kết quả được hỗ trợ
- SLI/SLO đã đo:
- Hành vi nghiệp vụ và bất biến:
- RTO/RPO thực tế:

Giới hạn và giả định
- Khác biệt với môi trường mục tiêu:
- Failure mode chưa kiểm tra:
- Giới hạn dữ liệu/đo lường:
- Giả định đang phụ thuộc:

Khả năng áp dụng
- Phạm vi có thể áp dụng:
- Phạm vi cần kiểm chứng thêm:
- Thử nghiệm hoặc giám sát tiếp theo:
```

Không đưa bí mật, token, thông tin người dùng hoặc cấu hình nhạy cảm vào báo cáo. Có thể dùng identifier đã được phép, version, digest và tên môi trường để người đọc truy vết.

### 9.1 Ví dụ cách diễn đạt

**Kết luận quá rộng:**

> Hệ thống chịu được database failover và không mất dữ liệu.

**Kết luận có phạm vi:**

> Trong staging với database phiên bản X, một primary failover được mô phỏng trong khi xử lý 100 giao dịch/giây. Các giao dịch đã nhận durable acknowledgment đều xuất hiện sau failover; không phát hiện bản ghi trùng trong ledger đối chiếu. Thời gian luồng ghi hoạt động đúng trở lại là 24 giây. Chưa kiểm tra mất region, backup restore từ xa hoặc tải burst; kết quả chưa chứng minh RPO cho toàn bộ production.

Ví dụ thứ hai nêu rõ môi trường, tải, loại fault, bằng chứng và phần chưa được kiểm tra. Người đọc có thể quyết định dùng kết quả cho một phạm vi hẹp hoặc yêu cầu thử nghiệm bổ sung.

## 10. Quyết định khi bằng chứng chưa đủ

Khi một khác biệt có thể ảnh hưởng đến kết luận, chọn một trong các hướng:

1. **Thu hẹp kết luận:** chỉ áp dụng cho phiên bản, topology hoặc workload đã thử.
2. **Bổ sung thử nghiệm:** tái tạo yếu tố còn thiếu, ví dụ tăng kích thước dữ liệu, thêm zone hoặc dùng dependency thật.
3. **Bổ sung quan sát production:** triển khai canary, synthetic transaction hoặc theo dõi SLI trong một phạm vi an toàn.
4. **Thêm giới hạn vận hành:** đặt capacity ceiling, timeout, alert hoặc rollout gate cho tới khi có bằng chứng.
5. **Chấp nhận rủi ro có chủ đích:** ghi owner, lý do, phạm vi và điều kiện xem xét lại theo quy trình quản trị rủi ro.

Không nên che giấu giới hạn bằng một câu “cần kiểm tra thêm” chung chung. Hãy chỉ rõ yếu tố nào chưa được chứng minh, nó có thể làm thay đổi kết quả ra sao và phép kiểm tra nào sẽ giảm bất định.

## 11. Ví dụ: đánh giá kết quả fault injection giữa staging và production

Giả sử một thử nghiệm staging kiểm tra dependency thanh toán bị timeout. Staging có hai replica ứng dụng, một database nhỏ và payment stub trả lỗi theo tỷ lệ cấu hình. Production có sáu replica ở ba zone, database lớn hơn, payment provider bên ngoài và traffic burst vào giờ cao điểm.

**Điều đã chứng minh trong staging:**

- Ứng dụng giới hạn thời gian chờ dependency theo timeout đã cấu hình.
- Circuit breaker mở khi tỷ lệ timeout vượt ngưỡng thử nghiệm.
- Request mới nhận fallback hoặc trạng thái pending theo hợp đồng.
- Không tạo charge trùng trong tập giao dịch có idempotency key đã đối chiếu.
- Khi gỡ fault, request mới thành công trở lại và queue xử lý hết trong cửa sổ quan sát.

**Khác biệt cần xem xét trước khi áp dụng:**

- Payment stub không mô phỏng đầy đủ latency tail, rate limit, response không đồng nhất và sự cố một phần của provider thật.
- Traffic burst có thể tạo retry đồng thời và làm breaker thay đổi trạng thái nhanh hơn.
- Topology nhiều zone có thể có network path và failure domain khác staging.
- Database lớn hơn có thể làm reconciliation và xử lý pending transaction chậm hơn.
- Tải production có thể làm connection pool và worker pool đạt giới hạn khác.

**Kết luận phù hợp:**

Kết quả hỗ trợ rằng timeout, circuit breaker và idempotency hoạt động trong kịch bản dependency timeout đã mô phỏng tại staging. Trước khi kết luận về production, cần chạy một bài kiểm tra với traffic profile gần peak, kiểm tra provider integration trong sandbox được hỗ trợ và xác minh hành vi khi nhiều replica cùng retry. Sau triển khai, theo dõi error rate, pending payment age, duplicate charge và breaker state theo từng zone.

## 12. Checklist trước khi phát hành báo cáo

- [ ] Phạm vi môi trường, phiên bản, cấu hình và topology được ghi rõ.
- [ ] Dữ liệu, workload, payload mix và trạng thái ban đầu được mô tả.
- [ ] Failure mode, cường độ, thời lượng và số mục tiêu được ghi lại.
- [ ] SLI/SLO, RTO/RPO có định nghĩa và cửa sổ đo cụ thể.
- [ ] Bằng chứng về fault thực tế và hành vi hệ thống được lưu.
- [ ] Số lần lặp, exposure, khoảng tin cậy và giới hạn đo được nêu khi cần.
- [ ] Khác biệt với môi trường mục tiêu được đánh giá theo mức ảnh hưởng.
- [ ] Yếu tố gây nhiễu và giả định chưa kiểm chứng được ghi rõ.
- [ ] Kết luận không vượt quá phạm vi mà dữ liệu hỗ trợ.
- [ ] Failure mode hoặc topology chưa thử được liệt kê.
- [ ] Có đề xuất thử nghiệm, giám sát hoặc giới hạn vận hành tiếp theo.
- [ ] Báo cáo không chứa bí mật hoặc dữ liệu nhạy cảm không cần thiết.

## Kết luận

Kết quả reliability chỉ áp dụng trong phạm vi phiên bản, hạ tầng, dữ liệu, workload, failure mode và thời gian quan sát đã được kiểm tra. Để mở rộng kết luận, cần đánh giá mức độ đại diện của môi trường, kiểm soát yếu tố gây nhiễu và nêu rõ phần chưa được chứng minh. Báo cáo tốt liên kết SLI/SLO, RTO/RPO với bằng chứng cụ thể, phân biệt kết quả quan sát với giả định và chỉ ra thử nghiệm hoặc giám sát tiếp theo cần thiết.
