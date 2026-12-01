# So sánh phiên bản mới với nhóm đối chứng trong cùng điều kiện

> **Chương:** Quan sát và phân tích  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao cần nhóm đối chứng khi đánh giá một phiên bản mới.
2. Thiết kế nhóm treatment và control có điều kiện vận hành tương đương.
3. Chọn đơn vị phân nhóm và phương pháp phân phối traffic phù hợp với kiến trúc.
4. Kiểm soát các yếu tố gây nhiễu như thời điểm, vùng, tenant, loại request, cache, cấu hình và tải dependency.
5. Xây dựng metric, guardrail và cửa sổ quan sát trước khi bắt đầu rollout.
6. Đọc chênh lệch giữa hai nhóm bằng tỷ lệ, phân vị latency, confidence interval và mức ảnh hưởng nghiệp vụ.
7. Tránh các sai lầm như so sánh hai khung giờ khác nhau, đổi cấu hình cùng lúc hoặc dừng thử nghiệm ngay khi thấy kết quả thuận lợi.
8. Đưa ra quyết định promote, pause hoặc rollback dựa trên bằng chứng có thể kiểm tra lại.

## 1. Vì sao cần nhóm đối chứng?

Khi triển khai phiên bản mới, các chỉ số sau phát hành có thể thay đổi vì nhiều nguyên nhân: code mới, lưu lượng tăng, chiến dịch marketing, một dependency chậm, cache lạnh, thay đổi dữ liệu, thời tiết tải theo giờ hoặc một sự cố hạ tầng.

Nếu chỉ so sánh số liệu trước và sau deploy, ta không thể biết chắc thay đổi đến từ phiên bản mới hay từ điều kiện vận hành đã đổi.

Ví dụ:

- Trước deploy, API có p95 latency 180 ms.
- Sau deploy, p95 latency tăng lên 220 ms.
- Cùng thời điểm, traffic tăng 40% và database vừa failover.

Không thể kết luận phiên bản mới làm API chậm thêm 40 ms chỉ từ hai con số đó.

Một nhóm đối chứng giúp trả lời câu hỏi: **trong cùng khoảng thời gian và điều kiện tương đương, nhóm chạy phiên bản ổn định có kết quả thế nào so với nhóm chạy candidate?**

- **Treatment group (nhóm thử nghiệm):** nhận phiên bản mới hoặc hành vi mới cần đánh giá.
- **Control group (nhóm đối chứng):** tiếp tục dùng phiên bản ổn định để tạo mốc so sánh.
- **Assignment:** quy tắc phân chia request, user, tenant, session hoặc workload vào hai nhóm.
- **Outcome:** kết quả cần đo, ví dụ error rate, latency, tỷ lệ hoàn tất checkout hoặc mức tiêu thụ tài nguyên.

Sơ đồ:

```mermaid
flowchart TD
    T[Traffic đủ điều kiện] --> A[Quy tắc phân nhóm ổn định]
    A --> C[Control: stable version]
    A --> X[Treatment: candidate version]
    C --> MC[Metrics và business outcomes]
    X --> MX[Metrics và business outcomes]
    MC --> D[So sánh cùng cửa sổ thời gian]
    MX --> D
    D --> G{Guardrail và hiệu quả đạt?}
    G -->|Đạt| P[Promote theo từng giai đoạn]
    G -->|Không đạt| R[Pause / rollback / điều tra]
```

Nhóm đối chứng không tự động loại bỏ mọi yếu tố gây nhiễu. Chất lượng của kết luận phụ thuộc vào cách phân nhóm, tính tương đương của traffic, việc giữ cấu hình nhất quán và cách đo lường.

## 2. Phân biệt nhóm đối chứng với các khái niệm triển khai khác

### 2.1. Control group và baseline

- **Baseline** là dữ liệu tham chiếu từ một giai đoạn trước đó hoặc từ một trạng thái đã chọn.
- **Control group** là nhóm tiếp tục chạy stable đồng thời với treatment trong cùng cửa sổ thử nghiệm.
- **Treatment group** nhận candidate trong cửa sổ đó.

Baseline hữu ích để hiểu mùa vụ và biến động lịch sử. Control đồng thời hữu ích hơn khi cần tách ảnh hưởng của phiên bản khỏi biến động theo thời gian.

### 2.2. Control group và Canary

Canary là cách giới hạn phạm vi tiếp xúc với candidate rồi mở rộng dần. Canary có thể có control group, nhưng không phải Canary nào cũng là thử nghiệm đối chứng đúng nghĩa.

Ví dụ, gửi 5% traffic đầu tiên vào candidate và 95% vào stable tạo ra hai nhóm theo tỷ lệ. Tuy nhiên, nếu 5% đó chỉ là một số tenant lớn, một vùng có database riêng hoặc request có độ phức tạp cao, hai nhóm không tương đương.

Canary tập trung vào giảm blast radius và quan sát trước khi mở rộng. Thử nghiệm có đối chứng tập trung vào so sánh có kiểm soát để ước lượng ảnh hưởng của thay đổi.

### 2.3. Control group và A/B testing

A/B testing thường đánh giá thay đổi sản phẩm hoặc trải nghiệm người dùng, ví dụ hai luồng checkout. Đối chứng khi phát hành có thể đánh giá cả hành vi vận hành như latency, error rate, CPU, memory, database load và business outcomes.

Cả hai đều cần phân nhóm đúng, metric định nghĩa trước và xử lý yếu tố gây nhiễu. Không nên gọi một đợt traffic split là A/B test nếu không có quy tắc assignment, outcome và phân tích rõ ràng.

### 2.4. Control group và Blue-Green

Blue-Green tạo hai môi trường để chuyển traffic giữa stable và candidate. Nếu cả hai cùng phục vụ traffic đồng thời với cách phân nhóm có kiểm soát, có thể dùng Blue-Green làm nền tảng cho một phép so sánh. Nếu chỉ chuyển toàn bộ traffic từ Blue sang Green rồi quan sát, đó là cutover chứ chưa phải so sánh với control đồng thời.

## 3. Xác định câu hỏi và giả thuyết trước khi thử nghiệm

Trước khi chia traffic, hãy viết rõ điều cần biết. Một giả thuyết tốt xác định thay đổi, nhóm chịu tác động, metric và giới hạn chấp nhận.

Ví dụ:

- **Thay đổi:** candidate chuyển từ thư viện truy vấn A sang B.
- **Đối tượng:** request tìm kiếm đủ điều kiện ở production.
- **Giả thuyết:** candidate giảm p95 latency ít nhất 10% mà không làm tăng error rate hoặc chi phí database vượt guardrail.
- **Primary metric:** p95 latency theo request thành công và loại request.
- **Guardrails:** HTTP 5xx, timeout, database CPU, query latency, tỷ lệ kết quả tìm kiếm rỗng.
- **Thời gian:** đủ số mẫu và bao phủ các khung giờ tải chính.

Một giả thuyết khác có thể đặt mục tiêu non-inferiority: candidate không được làm error rate hoặc conversion xấu hơn quá một biên đã xác định. Điều này phù hợp khi mục tiêu release là thay đổi nội bộ mà không làm suy giảm chất lượng.

### 3.1. Chọn primary metric

Chỉ nên có một hoặc một số rất ít primary metrics được xác định trước. Nếu sau khi xem kết quả mới chọn metric thuận lợi nhất, nguy cơ cherry-picking tăng cao.

Primary metric cần:

- Có định nghĩa và denominator rõ.
- Nhạy với thay đổi cần đo.
- Có thể so sánh giữa hai nhóm.
- Có ý nghĩa với người dùng hoặc hệ thống.
- Không dễ bị thay đổi bởi cách sampling hoặc instrumentation.

### 3.2. Định nghĩa giả thuyết định lượng

Ví dụ:

- H0: candidate không cải thiện p95 latency so với stable.
- H1: candidate giảm p95 latency.
- Non-inferiority guardrail: error rate candidate không tăng quá 0,1 điểm phần trăm so với control.

Các ngưỡng trên chỉ là ví dụ. Đội phát triển cần chọn ngưỡng dựa trên SLO, baseline, mức rủi ro và tác động nghiệp vụ.

Không chỉ dựa vào việc p-value nhỏ hơn một ngưỡng. Cần xem cả độ lớn tác động, confidence interval, số mẫu, chất lượng phân nhóm và các guardrail.

## 4. Chọn đơn vị phân nhóm

Đơn vị assignment ảnh hưởng trực tiếp đến tính độc lập của mẫu và khả năng tránh nhiễu.

| Đơn vị | Khi phù hợp | Rủi ro cần xét |
|---|---|---|
| Request | Request stateless, mỗi request độc lập | Một user có thể nhận cả hai version, cache hoặc session bị trộn |
| User/account | Trải nghiệm gắn với người dùng | Cần assignment ổn định; user có thể dùng nhiều thiết bị |
| Tenant/organization | Dữ liệu và cấu hình phân theo tenant | Tenant lớn nhỏ khác nhau, số tenant có thể ít |
| Session | Hành vi trong một phiên cần nhất quán | Reconnect có thể đổi version nếu assignment không ổn định |
| Connection | WebSocket/gRPC connection dài | Connection duration khác nhau; số connection không đại diện số user/message |
| Region/cluster | Khi cần cô lập hạ tầng hoặc blast radius | Mỗi region/cluster có điều kiện khác nhau, dễ confound |
| Worker/job partition | Xử lý bất đồng bộ | Partition có thể có workload hoặc dữ liệu khác nhau |

### 4.1. Assignment ổn định

Với user/tenant/session, nên dùng assignment ổn định trong suốt thử nghiệm. Có thể hash một identifier đã chuẩn hóa cùng experiment ID để quyết định nhóm.

Ví dụ pseudocode:

```text
bucket = stable_hash(experiment_id, tenant_id) % 100

if bucket < treatment_percent:
    group = "treatment"
else:
    group = "control"
```

Đây là pseudocode, không phải thuật toán hash tiêu chuẩn. Cần chọn hash ổn định, không dùng dữ liệu nhạy cảm làm seed có thể bị lộ và bảo đảm cùng tenant luôn nhận cùng nhóm trong thử nghiệm.

Không dùng random assignment mới cho mỗi request nếu cùng một user cần trải nghiệm nhất quán hoặc hai phiên bản chia sẻ state.

### 4.2. Tránh phân nhóm theo đặc điểm có sẵn

Không nên đưa tất cả user mới vào candidate và user cũ vào stable nếu mục tiêu là đo tác động version. User mới/cũ có thể có hành vi và dữ liệu khác nhau.

Nếu cần stratification, hãy chia ngẫu nhiên trong từng tầng, ví dụ:

- Tenant size: nhỏ/vừa/lớn.
- Region: APAC/EU/US.
- Request class: search/detail/checkout.
- Client type: web/mobile/API.

Stratification giúp hai nhóm cân bằng các yếu tố quan trọng, nhưng cần đủ mẫu trong mỗi tầng và không tạo quá nhiều bucket nhỏ.

## 5. Giữ hai nhóm trong cùng điều kiện

Đây là phần quan trọng nhất của so sánh. Hai nhóm nên khác nhau chủ yếu ở phiên bản hoặc thay đổi đang được đánh giá.

### 5.1. Các điều kiện cần kiểm soát

| Điều kiện | Cách giữ tương đương |
|---|---|
| Thời gian | Hai nhóm chạy đồng thời trong cùng cửa sổ |
| Loại traffic | Cùng eligibility rule và request mix |
| Region/zone | Phân nhóm trong cùng vùng nếu có thể |
| CPU/memory limit | Cùng resource request/limit hoặc ghi rõ khác biệt |
| Replica capacity | Đảm bảo capacity đủ và không nhóm nào bị throttling riêng |
| Database | Cùng source/dependency và chính sách connection pool |
| Cache | Cùng semantics; tránh candidate ghi format stable không đọc được |
| Feature flags | Cùng giá trị các flag ngoài biến đang thử |
| Config | Giữ cùng timeout, retry, pool, routing và rate limit |
| Dependency | Cùng phiên bản và endpoint của downstream service |
| Client mix | Cùng phân bố client/app/protocol version |
| Data freshness | Cùng quy tắc snapshot/replication và thời điểm dữ liệu |
| Instrumentation | Cùng cách đo, sampling và định nghĩa metric |

Nếu candidate được cấp gấp đôi CPU so với control, so sánh latency không còn chỉ đo ảnh hưởng code. Có thể đó là phép thử hiệu năng tổng thể của hai cấu hình, nhưng cần nêu rõ câu hỏi đã thay đổi.

### 5.2. Không để shared dependency làm sai kết luận

Hai nhóm có thể dùng chung database, cache hoặc queue. Candidate có thể làm tăng tải dependency và ảnh hưởng ngược lại control. Đây là interference giữa nhóm.

Ví dụ candidate chạy query mới gây tăng CPU database. Control cũng chậm hơn vì database dùng chung. Chênh lệch latency giữa hai nhóm có thể nhỏ, dù toàn hệ thống đang bị candidate làm xấu đi.

Cần theo dõi cả:

- Outcome theo treatment/control.
- Tài nguyên và latency của dependency dùng chung.
- Tổng tải hệ thống.
- Tác động spillover lên nhóm control.

Nếu cần đo độc lập hoàn toàn, có thể dùng database/cluster riêng trong môi trường thử nghiệm, nhưng khi đó phải cân nhắc điều kiện có giống production không.

### 5.3. Không đổi nhiều biến cùng lúc

Nếu candidate vừa đổi code, database schema, cache format, retry policy và resource limit trong cùng một release, kết quả không chỉ ra được nguyên nhân nếu có vấn đề.

Có thể phát hành một bundle nhiều thay đổi khi cần, nhưng giả thuyết lúc đó là đánh giá bundle tổng thể. Nếu cần hiểu tác động từng thay đổi, tách thử nghiệm hoặc dùng thiết kế factorial có chủ đích và đủ mẫu.

## 6. Thiết kế phân phối traffic và tránh bias

### 6.1. Randomization

Randomization giúp phân phối cả yếu tố quan sát được và không quan sát được giữa hai nhóm theo kỳ vọng thống kê.

Quy trình cơ bản:

1. Xác định population đủ điều kiện.
2. Chọn unit assignment.
3. Gán treatment/control bằng cơ chế ổn định.
4. Ghi lại assignment và version thực tế cho mỗi outcome.
5. Kiểm tra sample ratio và phân bố đặc điểm giữa hai nhóm.
6. Phân tích theo nhóm được gán ban đầu và ghi nhận crossover.

### 6.2. Sample Ratio Mismatch

Nếu dự kiến treatment 10%, control 90% nhưng log cho thấy treatment chỉ có 4%, có thể có lỗi routing, filter, telemetry hoặc assignment.

Đây là **Sample Ratio Mismatch (SRM)**. Không nên tiếp tục phân tích kết quả như thể hai nhóm đã được phân bổ đúng.

Nguyên nhân thường gặp:

- Một nhóm có lỗi trước khi event được ghi nhận.
- Logging chỉ hoạt động ở một version.
- Eligibility filter khác nhau giữa hai nhóm.
- Hash key bị null hoặc không ổn định.
- Client reconnect đổi nhóm.
- Request bị retry và tính nhiều lần ở một phía.
- Metric pipeline drop event theo partition.

### 6.3. Assignment khác exposure

Một user được gán treatment chưa chắc đã thực sự chạy code candidate. Ví dụ routing failover đưa request sang stable, hoặc candidate chưa Ready nên request không được xử lý.

Phải ghi riêng:

- Assigned group: nhóm đã được gán.
- Exposed version: version thực sự xử lý request/session.
- Outcome: kết quả đo được.

Phân tích chính thường nên giữ theo nhóm assignment ban đầu (intention-to-treat) để tránh bias do chỉ chọn những trường hợp candidate chạy thành công. Có thể phân tích theo exposure như một góc nhìn bổ sung, nhưng cần giải thích cách chọn mẫu.

### 6.4. Sticky routing

Với user, tenant hoặc session, sticky assignment tránh một đối tượng chuyển qua lại giữa stable và candidate. Điều này đặc biệt quan trọng khi:

- Session state nằm trong cache.
- Một workflow có nhiều request.
- WebSocket/gRPC connection tồn tại lâu.
- Client nhận nhiều message theo cùng protocol version.
- Cache hoặc dữ liệu ghi có thể ảnh hưởng request tiếp theo.

Sticky routing phải có fallback khi candidate unhealthy. Khi failover, ghi nhận exposure thực tế và giữ session/data compatibility.

## 7. Chọn metrics: hệ thống, ứng dụng và nghiệp vụ

Không thể đánh giá một release chỉ bằng CPU hoặc HTTP 5xx. Nên dùng ba lớp metric.

### 7.1. System metrics

- CPU usage và throttling.
- Memory usage, RSS, heap/GC.
- Network throughput, retransmission và connection count.
- File descriptor/socket usage.
- Pod restart, OOMKilled và eviction.
- Node pressure và scheduling delay.
- Database CPU/IOPS/connection pool.
- Cache hit/miss, eviction và memory.
- Queue lag và consumer throughput.

### 7.2. Application metrics

- Request rate theo endpoint/class.
- Error rate theo status/reason.
- Timeout và retry rate.
- Latency histogram: p50, p90, p95, p99.
- Dependency latency.
- Saturation/concurrency.
- Serialization/validation error.
- Session reconnect/resume success.
- Business operation success/failure.

### 7.3. Business metrics

- Tỷ lệ checkout hoàn tất.
- Tỷ lệ thanh toán thành công.
- Tỷ lệ đơn hàng được tạo hợp lệ.
- Search result usefulness hoặc tỷ lệ click nếu có định nghĩa rõ.
- Tỷ lệ job hoàn tất đúng hạn.
- Tỷ lệ thao tác người dùng thành công.
- Duplicate/lost transaction hoặc reconciliation mismatch.

Metric nghiệp vụ phải được định nghĩa theo event và denominator rõ ràng. Ví dụ conversion rate cần xác định population, cửa sổ attribution, cách xử lý user quay lại và event bị duplicate.

### 7.4. Metric phải có nhãn version và group

Để so sánh, cần có tối thiểu:

- release/version hoặc image digest.
- assigned group.
- actual serving version.
- environment/region.
- endpoint/request class.
- protocol/client version nếu liên quan.
- experiment ID và cohort ID có cardinality kiểm soát.

Không gắn raw user ID, token hoặc dữ liệu nhạy cảm vào metric label. Dùng log/trace có kiểm soát nếu cần điều tra mẫu cụ thể.

## 8. Định nghĩa metric đúng để so sánh

### 8.1. Error rate

Cần xác định numerator và denominator:

`error_rate = số request lỗi / tổng request đủ điều kiện`

Phân biệt:

- 5xx do server.
- 4xx do input/client.
- Timeout.
- Dependency failure.
- Business rejection hợp lệ.
- Retry attempt và logical operation.

Không tính mỗi retry như một logical operation nếu mục tiêu là tỷ lệ nghiệp vụ thành công. Đồng thời không bỏ retry khỏi system load vì retry vẫn tiêu tốn tài nguyên.

### 8.2. Latency

So sánh histogram hoặc phân vị được tính từ dữ liệu đủ tương đương. Không lấy trung bình của p95 từng Pod để suy ra p95 toàn nhóm.

Cần:

- Dùng cùng điểm bắt đầu/kết thúc đo.
- Tách endpoint/request class.
- Phân biệt server-side và end-to-end latency.
- Xử lý timeout/censored request nhất quán.
- Dùng cùng bucket hoặc cách tính histogram.
- So sánh phân vị theo cùng khoảng thời gian và traffic mix.

### 8.3. Throughput và saturation

Nếu candidate nhận ít request hơn, CPU thấp hơn không có nghĩa hiệu quả hơn. So sánh throughput, concurrency và tài nguyên trên mỗi operation.

Ví dụ:

- CPU tổng theo Pod.
- CPU trên 1.000 request.
- Database query trên mỗi checkout thành công.
- Memory peak theo số active connection.
- Queue lag theo số event được xử lý.

### 8.4. Business outcome

Chọn denominator phù hợp với cơ hội phát sinh outcome. Ví dụ payment success rate nên tính trên các payment attempt đủ điều kiện, không chia cho tổng request API của mọi loại.

Cần kiểm tra event completeness: nếu candidate không emit event do bug instrumentation, tỷ lệ thành công có thể trông cao hoặc thấp sai lệch.

## 9. Cửa sổ quan sát và yếu tố thời gian

### 9.1. Hai nhóm phải được so sánh đồng thời

So sánh candidate lúc cao điểm với stable lúc thấp điểm là không hợp lệ. Ưu tiên chạy đồng thời trong cùng cửa sổ.

Cửa sổ cần bao phủ:

- Khung giờ cao điểm và thấp điểm liên quan.
- Chu kỳ cache warm-up/expiry.
- Chu kỳ batch hoặc scheduler.
- Chu kỳ thanh toán/đối soát.
- Thời gian đủ để có số mẫu cần thiết.
- Độ trễ của metric pipeline.

### 9.2. Không dừng quá sớm

Nếu liên tục nhìn dashboard và dừng ngay khi candidate có kết quả tốt, xác suất kết luận nhầm tăng lên. Đây là vấn đề multiple looks/sequential testing.

Có thể chọn một trong các cách:

- Xác định trước sample size và thời lượng tối thiểu.
- Dùng sequential testing với alpha-spending hoặc phương pháp được thiết kế cho việc xem kết quả nhiều lần.
- Đặt guardrail tự động dừng khi có nguy cơ an toàn, nhưng tách quyết định dừng vì an toàn khỏi kết luận hiệu quả thống kê.

Không nên kéo dài thử nghiệm chỉ để chờ kết quả thuận lợi. Nếu đã đủ mẫu hoặc đã chạm guardrail, hành động theo kế hoạch.

### 9.3. Mùa vụ và khác biệt theo thời gian

Nếu không thể chạy control đồng thời, so sánh trước/sau có thể dùng phương pháp như difference-in-differences với nhóm tham chiếu và giả định xu hướng song song. Tuy nhiên, phương pháp này cần kiểm tra giả định và không mạnh bằng randomization tốt trong cùng thời điểm.

Không chỉ so sánh "thứ Hai tuần trước" với "thứ Hai tuần này" mà bỏ qua campaign, holiday, data volume hoặc thay đổi hạ tầng.

## 10. Cỡ mẫu và ý nghĩa thống kê

### 10.1. Vì sao cần đủ mẫu?

Một vài lỗi trong 100 request có thể làm error rate biến động rất lớn. Khi sample size nhỏ, confidence interval rộng và khó phân biệt thay đổi thật với nhiễu ngẫu nhiên.

Cỡ mẫu cần xét:

- Baseline rate/variance.
- Minimum detectable effect (MDE).
- Mức ý nghĩa thống kê (alpha).
- Statistical power (1 - beta).
- Tỷ lệ treatment/control.
- Đơn vị randomization và correlation giữa các quan sát.

Nếu phân nhóm theo tenant nhưng mỗi tenant tạo hàng nghìn request tương quan, không thể coi mọi request là các quan sát độc lập. Cần phân tích ở cấp unit hoặc dùng phương pháp điều chỉnh clustering.

### 10.2. MDE và power

- **MDE:** mức thay đổi nhỏ nhất mà thử nghiệm được thiết kế để phát hiện.
- **Alpha:** xác suất false positive được chấp nhận theo thiết kế.
- **Power:** xác suất phát hiện hiệu ứng ở mức MDE nếu hiệu ứng thực sự tồn tại.

MDE không phải mức thay đổi candidate chắc chắn đạt. Nó là mục tiêu thiết kế thử nghiệm để biết cần bao nhiêu mẫu và bao lâu.

Không cần biến mọi quyết định rollout thành bài thống kê phức tạp. Với guardrail an toàn, có thể dùng ngưỡng kỹ thuật rõ ràng. Với kết luận cải thiện nhỏ về conversion hoặc latency, cần thiết kế mẫu và phân tích phù hợp.

### 10.3. Confidence interval

Báo cáo chênh lệch kèm confidence interval, không chỉ một điểm ước lượng.

Ví dụ minh họa:

- Control error rate: 0,80%.
- Treatment error rate: 0,82%.
- Chênh lệch: +0,02 điểm phần trăm.
- 95% CI của chênh lệch: [-0,04; +0,08] điểm phần trăm.

Kết quả này chưa chứng minh treatment tốt hơn hoặc tệ hơn; khoảng ước lượng còn bao gồm cả hai hướng. Nếu guardrail cho phép tăng tối đa 0,1 điểm phần trăm, kết quả có thể phù hợp với biên đó tùy thiết kế và mức tin cậy yêu cầu.

Số liệu chỉ là ví dụ. Cách tính confidence interval phải phù hợp với metric (tỷ lệ, trung bình, phân vị, cluster assignment) và giả định dữ liệu.

### 10.4. Ý nghĩa thống kê và ý nghĩa thực tế

Một cải thiện 0,1 ms có thể có ý nghĩa thống kê với lượng request rất lớn nhưng không có ý nghĩa sản phẩm. Ngược lại, một thay đổi lớn về conversion có thể chưa đạt significance vì sample quá ít.

Báo cáo cần trả lời:

- Độ lớn hiệu ứng là bao nhiêu?
- Khoảng bất định ra sao?
- Có vượt ngưỡng có ý nghĩa nghiệp vụ không?
- Guardrail có bị xấu đi không?
- Kết quả có nhất quán theo cohort/region/request class không?
- Có spillover hoặc lỗi đo lường không?

## 11. Phân tích theo cohort và kiểm tra tính tương đương

### 11.1. Kiểm tra phân bố trước khi so outcome

Trước khi đọc kết quả, kiểm tra treatment/control có tương đương ở:

- Region/zone.
- Tenant size.
- Request class.
- Client version.
- User/account age.
- Data volume/record size.
- Time-of-day.
- Cache hit state.
- Traffic source.

Nếu phân bố khác nhiều, có thể assignment hoặc routing bị lỗi. Cần điều tra trước khi diễn giải hiệu ứng.

### 11.2. Stratified analysis

Tổng thể có thể che giấu tác động khác nhau giữa các nhóm. Ví dụ candidate nhanh hơn cho request nhỏ nhưng chậm hơn cho request lớn.

Phân tích thêm theo cohort có ý nghĩa:

- Region.
- Endpoint.
- Tenant size.
- Client/protocol version.
- Cold-cache vs warm-cache.
- Request payload size.
- Traffic source.

Không phân tích quá nhiều cohort rồi chọn cohort có kết quả đẹp nhất. Xác định trước các subgroup quan trọng hoặc ghi rõ kết quả là exploratory.

### 11.3. Simpson's paradox

Một tỷ lệ tổng hợp có thể đảo chiều khi phân bố nhóm con khác nhau.

Ví dụ candidate có tỷ lệ thành công cao hơn trong từng nhóm request nhỏ/lớn, nhưng tổng thể thấp hơn vì candidate nhận nhiều request khó hơn. Ngược lại cũng có thể xảy ra.

Vì vậy, so sánh cần có:

- Tổng thể theo assignment.
- Kết quả theo các tầng quan trọng.
- Phân bố traffic giữa các tầng.
- Phương pháp chuẩn hóa/điều chỉnh nếu cần.

Không tự động loại bỏ nhóm khó chỉ vì nó làm kết quả xấu.

## 12. Guardrail và quy tắc quyết định

### 12.1. Guardrail là giới hạn an toàn

Primary metric trả lời candidate có đạt mục tiêu không. Guardrail bảo đảm candidate không làm hỏng những điều quan trọng khác.

Ví dụ:

| Nhóm | Metric | Điều kiện minh họa |
|---|---|---|
| Reliability | HTTP 5xx | Không vượt stable quá biên cho phép |
| Availability | Successful operation rate | Không giảm dưới SLO |
| Latency | p99 | Không vượt ngưỡng người dùng chịu được |
| Data correctness | Duplicate/missing record | Không tăng ngoài ngưỡng |
| Dependency | DB CPU/connection saturation | Không vượt capacity budget |
| Cost | CPU/request hoặc cost/operation | Không tăng quá mức đã chấp thuận |
| Security | Authorization failure/leak | Không có regression nghiêm trọng |
| User experience | Checkout/payment completion | Không suy giảm quá biên non-inferiority |

Các ngưỡng phải được định nghĩa trước khi xem kết quả. Lỗi bảo mật hoặc data corruption nghiêm trọng có thể là điều kiện dừng ngay, không cần chờ đủ sample size.

### 12.2. Ba quyết định chính

- **Promote:** primary metric đạt mục tiêu hoặc non-inferiority đạt; guardrail đạt; sample và cửa sổ quan sát đủ.
- **Pause:** dữ liệu chưa đủ, phân nhóm sai, metric pipeline lỗi hoặc có tín hiệu cần điều tra.
- **Rollback:** guardrail vi phạm, data correctness/security có vấn đề hoặc candidate gây suy giảm vượt ngưỡng.

Không promote chỉ vì CPU thấp hơn nếu latency hoặc business outcome xấu đi. Không rollback chỉ vì một metric nhiễu nhỏ nếu chưa chạm guardrail; cần xem mức độ nghiêm trọng và độ tin cậy của tín hiệu.

### 12.3. Quy tắc dừng khẩn cấp

Một số điều kiện không cần đợi phân tích thống kê:

- Mất dữ liệu hoặc ghi sai dữ liệu.
- Lộ dữ liệu giữa tenant/user.
- Authorization bypass.
- Duplicate payment hoặc side effect không thể đảo ngược.
- Error rate vượt hard SLO.
- Dependency saturation đe dọa toàn hệ thống.
- Candidate gây ảnh hưởng đáng kể tới control qua shared dependency.

Khi đó dừng exposure trước, sau đó điều tra nguyên nhân và dữ liệu.

## 13. Quy trình triển khai thử nghiệm có đối chứng

### Bước 1 — Chuẩn bị

- Ghi release ID, image digest và config revision.
- Chọn primary metric, guardrails và MDE.
- Chọn unit assignment và eligibility.
- Xác định tỷ lệ treatment/control.
- Kiểm tra instrumentation hai version.
- Xác định cửa sổ tối thiểu và điều kiện dừng.

### Bước 2 — Kiểm tra trước khi nhận traffic

- Contract/integration test đạt.
- Candidate Ready và capacity đủ.
- Stable/candidate cùng dependency hoặc khác biệt đã được ghi rõ.
- Session/cache/schema tương thích.
- Rollback đã diễn tập ở mức phù hợp.
- Dashboard hiển thị version và group chính xác.

### Bước 3 — Mở exposure nhỏ

Ví dụ bắt đầu 1–5% treatment tùy rủi ro. Kiểm tra routing, sample ratio, error, saturation và data correctness. Tỷ lệ nhỏ không thay thế guardrail.

### Bước 4 — Chạy đồng thời

- Giữ control tiếp tục chạy stable.
- Giữ assignment ổn định.
- Không thay đổi config không liên quan.
- Thu thập cùng metrics cho hai nhóm.
- Theo dõi shared dependencies và spillover.
- Đợi đủ mẫu và bao phủ thời gian cần thiết.

### Bước 5 — Phân tích

- Kiểm tra sample ratio mismatch.
- Kiểm tra phân bố traffic/cohort.
- So primary metric và confidence interval.
- So guardrails và business outcomes.
- Kiểm tra metric completeness và actual exposure.
- Đánh giá tác động theo cohort đã định trước.

### Bước 6 — Quyết định

- Promote một bước exposure tiếp theo nếu đủ bằng chứng.
- Pause nếu dữ liệu hoặc assignment không đáng tin.
- Rollback nếu guardrail vi phạm.
- Ghi quyết định, số liệu, cửa sổ và người phê duyệt.

### Bước 7 — Kết thúc control

Khi candidate đã được promote rộng hơn:

- Giữ control đủ lâu theo thiết kế nếu cần xác nhận.
- Sau đó đóng experiment có chủ đích.
- Không tiếp tục chia traffic nếu đã thay đổi mục tiêu hoặc control không còn đại diện.
- Lưu kết quả và các giới hạn của kết luận.

## 14. Ví dụ thực hành: so sánh API v2 với stable v1

### 14.1. Bối cảnh

Một API xử lý checkout có phiên bản stable v1 và candidate v2. v2 thay đổi cách tính shipping fee và tối ưu truy vấn tồn kho. Mục tiêu là giảm latency mà không làm giảm tỷ lệ checkout thành công hoặc sai số tiền.

### 14.2. Thiết kế

- **Population:** checkout request đủ điều kiện, không bao gồm internal test và health check.
- **Unit assignment:** tenant hoặc user ID ổn định.
- **Control:** 90% dùng v1.
- **Treatment:** 10% dùng v2.
- **Primary metric:** p95 end-to-end latency của checkout.
- **Guardrails:** checkout success, payment success, shipping fee mismatch, inventory reservation failure, 5xx, DB saturation.
- **Conditions:** cùng region, database, feature flags liên quan, timeout, retry và instrumentation.
- **Window:** đủ mẫu và bao phủ giờ cao điểm/thấp điểm cùng một chu kỳ nghiệp vụ phù hợp.

### 14.3. Kiểm tra trước khi phân tích

Giả sử sau 2 giờ:

- Assignment dự kiến: 10% treatment.
- Log outcome: 7% treatment.
- Treatment có tỷ lệ request bị timeout trước khi ghi metric cao hơn.
- Candidate được route chủ yếu vào một region.

Không nên kết luận từ latency hiện có. Cần điều tra SRM, telemetry loss và routing bias. Các request timeout bị thiếu khỏi denominator có thể khiến candidate trông nhanh hơn một cách giả tạo.

### 14.4. Kết quả giả định

Sau khi sửa instrumentation và chạy đủ cửa sổ:

| Metric | Control v1 | Treatment v2 | Diễn giải |
|---|---:|---:|---|
| p95 checkout latency | 620 ms | 560 ms | Candidate thấp hơn 60 ms |
| Checkout success | 98,7% | 98,6% | Chênh lệch nhỏ, cần CI/non-inferiority |
| Payment failure | 0,42% | 0,43% | Theo dõi guardrail |
| Shipping mismatch | 0 | 0 | Không thấy mismatch trong mẫu |
| DB CPU | 58% | 61% | Có tăng, còn trong budget giả định |
| HTTP 5xx | 0,35% | 0,36% | Chênh lệch nhỏ, xem CI và hard threshold |

Các con số chỉ là ví dụ minh họa, không phải kết quả thực tế. Không thể tuyên bố v2 tốt hơn chỉ từ bảng điểm ước lượng. Cần sample size, confidence interval, phân tích cohort và guardrail đã định nghĩa trước.

### 14.5. Quyết định giả định

Nếu p95 cải thiện có ý nghĩa thực tế, checkout success đạt non-inferiority, shipping mismatch vẫn bằng 0 và DB còn đủ capacity, có thể tăng treatment lên bước tiếp theo.

Nếu checkout success có khoảng tin cậy vượt biên suy giảm cho phép hoặc shipping mismatch xuất hiện, pause/rollback và điều tra trước khi mở rộng.

## 15. Khi không thể randomize: phương pháp thay thế và giới hạn

Một số môi trường không thể phân nhóm ngẫu nhiên theo request/user, ví dụ cluster production riêng theo region hoặc thiết bị chuyên dụng.

Có thể cân nhắc:

- Matched cohorts: ghép các tenant/cluster có đặc điểm gần nhau.
- Difference-in-differences: so thay đổi trước/sau giữa nhóm được cập nhật và nhóm tham chiếu.
- Stepped rollout: lần lượt mở version ở các nhóm, giữ nhóm chưa cập nhật làm tham chiếu tạm thời.
- Synthetic control hoặc mô hình dự báo baseline cho trường hợp có dữ liệu lịch sử phù hợp.

Các phương pháp này cần giả định mạnh hơn. Matched cohorts không kiểm soát được yếu tố không quan sát; difference-in-differences cần giả định xu hướng song song; stepped rollout có thể bị ảnh hưởng bởi thời gian và thứ tự triển khai.

Khi dùng phương pháp thay thế, báo cáo rõ:

- Vì sao không randomize.
- Cách chọn nhóm tham chiếu.
- Các yếu tố đã match/điều chỉnh.
- Giả định chưa thể kiểm chứng.
- Phân tích độ nhạy.
- Mức độ chắc chắn thấp hơn so với thử nghiệm ngẫu nhiên đồng thời.

## 16. Các sai lầm thường gặp

1. **So sánh trước và sau deploy rồi quy mọi thay đổi cho code.** Tải, mùa vụ và dependency có thể đã đổi; dùng control đồng thời khi có thể.
2. **Chia traffic theo tỷ lệ nhưng không randomize.** Candidate có thể nhận một cohort khác hẳn; kiểm tra assignment và cân bằng.
3. **Gán treatment theo region duy nhất.** Khác biệt hạ tầng vùng trở thành confounder; phân nhóm trong cùng region hoặc có thiết kế cluster phù hợp.
4. **Đổi code và config cùng lúc.** Không biết yếu tố nào gây ra kết quả; xác định rõ đang đánh giá code hay cả release bundle.
5. **Không kiểm tra Sample Ratio Mismatch.** Telemetry/routing lỗi làm sai mẫu; xác minh tỷ lệ assignment và exposure.
6. **Chỉ phân tích request thành công.** Candidate timeout bị loại khỏi mẫu và trông nhanh hơn; định nghĩa denominator bao gồm lỗi/timeout phù hợp.
7. **Gộp mọi endpoint thành một latency.** Traffic mix khác nhau che giấu regression; phân tầng theo request class.
8. **Dùng average thay cho histogram/percentile.** Tail latency xấu bị che; xem p95/p99 và phân bố.
9. **Xem mỗi request là độc lập khi randomize theo tenant.** Confidence interval quá hẹp; điều chỉnh clustering.
10. **Xem dashboard liên tục rồi dừng khi đẹp.** Tăng false positive; xác định sample/time hoặc dùng sequential method.
11. **Chọn metric sau khi thấy kết quả.** Dễ cherry-pick; định nghĩa primary metric trước.
12. **Bỏ qua shared dependency.** Candidate có thể làm control chậm theo; theo dõi spillover và tổng tải.
13. **Chỉ nhìn system metric.** CPU thấp không đồng nghĩa checkout thành công; kết hợp business outcome.
14. **Chỉ nhìn business metric.** Có thể bỏ qua saturation hoặc lỗi vận hành tiềm ẩn; dùng guardrail kỹ thuật.
15. **Không ghi version thực tế xử lý outcome.** Assignment khác exposure; instrument cả hai.
16. **Promote khi chưa đủ mẫu.** Kết quả nhiễu bị hiểu thành cải thiện; chờ tiêu chí đã định.
17. **Để candidate ghi state không tương thích.** Rollback có thể ảnh hưởng control; kiểm tra cache/schema/session compatibility trước.
18. **Không lưu experiment configuration.** Không tái tạo được kết quả; lưu release ID, assignment, metric definition và time window.

## 17. Checklist trước khi so sánh phiên bản

| Hạng mục | Câu hỏi kiểm tra | Bằng chứng |
|---|---|---|
| Hypothesis | Đã nêu thay đổi và outcome cần đo? | Experiment brief |
| Primary metric | Có metric chính và denominator rõ? | Metric specification |
| Guardrails | Có hard limit và non-inferiority margin? | SLO/guardrail sheet |
| Population | Eligibility rule có giống nhau? | Routing rule |
| Assignment | Unit và hash/randomization ổn định? | Assignment implementation |
| Sample ratio | Có kiểm tra SRM? | Assignment dashboard |
| Exposure | Biết version thực tế xử lý outcome? | Version telemetry |
| Conditions | Region/config/dependency/resource tương đương? | Environment matrix |
| Shared state | Cache/session/schema có tương thích? | Compatibility test |
| Instrumentation | Metric được emit đồng nhất? | Telemetry contract |
| Sample size | Có MDE/power hoặc thời lượng hợp lý? | Experiment plan |
| Time window | Bao phủ traffic cycle cần thiết? | Observation schedule |
| Statistics | Có CI và xử lý repeated looks/clustering? | Analysis method |
| Spillover | Có theo dõi tác động lên control/dependency? | Dependency dashboard |
| Rollback | Có điều kiện dừng và rollback? | Runbook |
| Decision record | Có lưu dữ liệu, giới hạn và người quyết định? | Release report |

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao nhóm đối chứng chạy đồng thời thường đáng tin hơn so sánh trước/sau deploy?

*Gợi ý trả lời:* Hai nhóm cùng chịu biến động thời gian, traffic và dependency; khác biệt có cơ hội phản ánh tác động của version hơn. Vẫn phải kiểm tra assignment và spillover.

**Câu 2.** Treatment 10% nhưng log outcome chỉ có 4%. Cần làm gì?

*Gợi ý trả lời:* Điều tra Sample Ratio Mismatch, eligibility, routing, logging loss và exposure trước khi phân tích hiệu quả.

**Câu 3.** Vì sao nên randomize theo user hoặc tenant thay vì mỗi request trong một workflow nhiều bước?

*Gợi ý trả lời:* Giữ trải nghiệm và state nhất quán, tránh cùng một user ghi dữ liệu theo hai version hoặc chuyển cohort giữa các request.

**Câu 4.** Candidate có p95 thấp hơn nhưng checkout success giảm. Có nên promote?

*Gợi ý trả lời:* Không chỉ dựa vào latency. Phải xem business guardrail và non-inferiority; nếu success suy giảm vượt biên thì pause/rollback.

**Câu 5.** Vì sao candidate có thể làm control chậm dù control vẫn chạy stable?

*Gợi ý trả lời:* Hai nhóm dùng chung database/cache/queue. Candidate tăng tải dependency gây spillover; phải đo cả outcome nhóm và tổng tải shared dependency.

**Câu 6.** Sample size nhỏ có thể gây hiểu nhầm gì?

*Gợi ý trả lời:* Confidence interval rộng; biến động ngẫu nhiên có thể trông như hiệu ứng thật. Cần xác định MDE, power và đơn vị phân nhóm.

**Câu 7.** Vì sao không nên xem dashboard liên tục rồi dừng ngay khi candidate thắng?

*Gợi ý trả lời:* Nhiều lần xem làm tăng xác suất false positive nếu không có sequential testing phù hợp. Cần quy tắc sample/time hoặc phương pháp kiểm định tuần tự.

**Câu 8.** Nếu không thể randomize, có thể dùng cách nào và cần nêu giới hạn gì?

*Gợi ý trả lời:* Matched cohorts, difference-in-differences hoặc stepped rollout. Phải nêu giả định, yếu tố gây nhiễu còn lại và độ chắc chắn thấp hơn.

## Kết luận

So sánh phiên bản mới với nhóm đối chứng trong cùng điều kiện giúp tách ảnh hưởng của release khỏi biến động theo thời gian và traffic. Kết quả đáng tin bắt đầu từ một giả thuyết rõ, đơn vị phân nhóm phù hợp, assignment ổn định, instrumentation đồng nhất và hai nhóm có điều kiện vận hành tương đương.

Hãy xác định primary metric, guardrail, sample size và cửa sổ quan sát trước khi mở traffic. Kiểm tra sample ratio, exposure thực tế, cohort, shared dependency và confidence interval trước khi quyết định. Promote khi hiệu quả có ý nghĩa và guardrail đạt; pause khi dữ liệu không đáng tin; rollback khi có regression nghiêm trọng hoặc vi phạm an toàn. Lưu lại cấu hình thử nghiệm và bằng chứng để quyết định có thể được xem xét, tái tạo và kiểm toán.

