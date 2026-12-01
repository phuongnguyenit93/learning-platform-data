# Đánh giá thay đổi nền sau triển khai hoặc tăng trưởng lưu lượng

Ngưỡng thích nghi học từ hành vi lịch sử của hệ thống. Khi một phiên bản mới được triển khai hoặc lưu lượng tăng trưởng, hành vi đó có thể thay đổi thật: request rate cao hơn, latency nền tăng hoặc giảm, tỷ lệ cache hit thay đổi, số worker cần thiết khác trước. Nếu tiếp tục so sánh với baseline cũ, hệ thống có thể phát cảnh báo liên tục dù thay đổi là có chủ đích. Ngược lại, nếu mô hình tự động học ngay từ dữ liệu mới, nó có thể coi một regression sau deploy là trạng thái bình thường và dần nâng ngưỡng để che mất sự cố.

Trong `DEVOPS_ALERTING_STRATEGY`, đánh giá baseline shift là bước kiểm soát quan trọng trước khi cập nhật ngưỡng thích nghi. Cần phân biệt thay đổi nền hợp lệ với suy giảm dịch vụ, kiểm tra tác động tới SLI/SLO, tách ảnh hưởng của traffic volume khỏi traffic mix, và chỉ cho mô hình học lại sau khi có bằng chứng hệ thống ổn định. Bài này trình bày cách so sánh trước/sau deploy, đánh giá tăng trưởng lưu lượng, kiểm soát quá trình học baseline và duy trì các guardrail độc lập.

## 1. Baseline shift là gì

Baseline là mô tả hành vi thông thường của một metric trong bối cảnh xác định, chẳng hạn cùng service, region, giờ trong ngày và ngày trong tuần. Baseline shift xảy ra khi phân bố hoặc mức nền của metric thay đổi bền vững so với lịch sử.

Ví dụ:

- Một phiên bản mới tối ưu truy vấn làm p95 latency giảm từ 400 ms xuống 250 ms.
- Một tính năng mới khiến request rate tăng 40% trong giờ cao điểm.
- Thay đổi cache strategy làm cache hit ratio giảm nhưng backend QPS tăng.
- Chuyển traffic sang một region làm CPU, network và latency nền tại region đó thay đổi.
- Một regression làm p99 latency tăng gấp đôi sau deploy.

Các trường hợp này đều tạo khác biệt so với baseline, nhưng không có cùng ý nghĩa. Có thể chia thành ba nhóm:

| Loại thay đổi | Đặc điểm | Cách xử lý |
| --- | --- | --- |
| Thay đổi hợp lệ (expected shift) | Có nguyên nhân đã biết, được phê duyệt và không làm vi phạm SLO | Xác minh, theo dõi rồi cập nhật baseline có kiểm soát |
| Regression hoặc sự cố | Thay đổi làm trải nghiệm, độ tin cậy hoặc khả năng phục vụ xấu đi | Giữ baseline cũ làm mốc, điều tra và khắc phục; không để mô hình học nuốt bất thường |
| Chưa rõ nguyên nhân | Có shift nhưng chưa đủ bằng chứng về tác động hoặc nguyên nhân | Giữ trạng thái đánh giá, thu thập thêm dữ liệu và không tự động chấp nhận baseline mới |

Một shift có thể hợp lệ ở metric tải nhưng không hợp lệ ở metric chất lượng. Request rate tăng do chiến dịch là bình thường; error ratio hoặc latency vượt SLO do tải tăng vẫn là vấn đề cần xử lý. Không gắn nhãn toàn bộ thay đổi là “expected” chỉ vì có một lần deploy hoặc một sự kiện kinh doanh trùng thời điểm.

## 2. Vì sao deploy và tăng trưởng traffic làm baseline thay đổi

Baseline phụ thuộc vào code, cấu hình, kiến trúc, dữ liệu, traffic và hành vi người dùng. Các nguyên nhân phổ biến gồm:

**Sau triển khai:**

- Thay đổi thuật toán, cấu trúc dữ liệu hoặc số lần gọi dependency.
- Thay đổi cache, connection pool, batch size hoặc concurrency.
- Thay đổi resource requests/limits, autoscaling policy hoặc số replica.
- Bật/tắt feature flag hoặc chuyển một phần traffic sang phiên bản mới.
- Thay đổi query, index, serialization, logging hoặc tracing overhead.

**Khi lưu lượng tăng trưởng:**

- Số người dùng, request hoặc giao dịch tăng theo thời gian.
- Traffic mix thay đổi: nhiều request nặng hơn, nhiều API khác nhau hoặc nhiều tenant mới.
- Tỷ trọng traffic theo region, thiết bị, client version hoặc cohort thay đổi.
- Một chiến dịch tạo burst khác với chu kỳ thông thường.
- Lượng dữ liệu tăng làm query, index, storage và cache có hành vi khác.

Không phải mọi metric tăng cùng tỷ lệ với traffic. CPU có thể tăng gần tuyến tính trong một vùng tải, nhưng latency có thể tăng phi tuyến khi queue hoặc connection pool gần bão hòa. Số lỗi tuyệt đối có thể tăng chỉ vì request count tăng, trong khi error ratio vẫn ổn định. Vì vậy, phải đánh giá cả metric tuyệt đối, metric chuẩn hóa theo traffic và chỉ số chất lượng người dùng.

## 3. Phân biệt thay đổi mức nền với regression

Đánh giá một baseline shift cần nhiều nguồn bằng chứng. Không nên chỉ nhìn thấy metric mới nằm ngoài dải lịch sử rồi tự động mở rộng dải.

| Bằng chứng | Dấu hiệu thay đổi hợp lệ | Dấu hiệu regression |
| --- | --- | --- |
| Change/deploy record | Có release hoặc cấu hình được phê duyệt, thay đổi đúng thành phần | Không có thay đổi tương ứng hoặc rollout ngoài kế hoạch |
| SLI/SLO | Error ratio, availability và latency vẫn trong mục tiêu | SLI xấu đi, error budget burn tăng hoặc vi phạm SLO |
| Phân bố latency | Shift có giải thích, tail latency không xấu vượt giới hạn | p95/p99 tăng mạnh, tail dài hơn hoặc timeout tăng |
| Traffic | Request volume và traffic mix thay đổi theo kế hoạch | Volume không đổi nhưng tài nguyên hoặc latency tăng bất thường |
| Dependency | Không có dependency mới bị bão hòa hoặc lỗi | Retry, queue, connection hoặc dependency latency tăng |
| Canary/control | Phiên bản mới đạt tiêu chí so sánh với control | Canary xấu hơn control ở cùng thời điểm và traffic mix |
| Tính bền vững | Thay đổi ổn định qua các chu kỳ đại diện | Shift chỉ xuất hiện sau deploy rồi tiếp tục xấu đi |

Một deploy thành công về mặt kỹ thuật không chứng minh hiệu năng không suy giảm. Health check, readiness và tỷ lệ rollout thành công không thay thế việc so sánh latency, error ratio, saturation và hành trình người dùng.

## 4. Gắn dữ liệu quan sát với sự kiện triển khai

Muốn đánh giá shift sau deploy, cần biết chính xác phiên bản nào phục vụ request tại thời điểm nào. Nên thu thập:

- Release ID hoặc version đã chuẩn hóa.
- Thời điểm bắt đầu/kết thúc rollout và tỷ lệ traffic theo version.
- Service, environment, region và cluster.
- Feature flag hoặc cấu hình quan trọng thay đổi cùng đợt.
- Owner, change ticket và liên kết tới release/deployment record.
- Các SLI/SLO trước, trong và sau rollout.

Deployment marker nên xuất hiện trên dashboard để người trực đối chiếu đường biểu diễn metric với thời điểm thay đổi. Có thể dùng annotation hoặc event riêng thay vì thêm release ID có cardinality cao vào mọi time-series nếu không cần phân tích theo version.

Nếu rollout diễn ra dần, không dùng một timestamp duy nhất để coi toàn bộ service đã chuyển phiên bản. Cần theo dõi tỷ trọng traffic canary và stable theo thời gian; hai nhóm có thể cùng phục vụ request trong một khoảng. Khi đó, so sánh theo cohort/version sẽ đáng tin hơn việc gộp chung.

## 5. So sánh trước và sau bằng cửa sổ tương đương

So sánh hai khoảng thời gian chỉ có ý nghĩa khi bối cảnh tương đương. Ví dụ, không nên so sánh giờ cao điểm sau deploy với giờ thấp điểm trước deploy rồi kết luận deployment làm latency tăng.

Khi chọn cửa sổ, hãy cân nhắc:

1. Cùng ngày trong tuần và khung giờ nếu metric có mùa vụ.
2. Cùng region, environment, service và traffic cohort.
3. Đủ thời gian để loại bỏ nhiễu ngắn nhưng không dài tới mức trộn nhiều thay đổi khác.
4. Bao gồm giai đoạn rollout và giai đoạn ổn định sau rollout.
5. Loại trừ khoảng bảo trì hoặc sự cố khác nếu chúng không thuộc câu hỏi đánh giá.
6. Đối chiếu traffic volume và mix để biết hai mẫu có thể so sánh không.

Một cách đơn giản là so sánh median, quantile và phân bố trong các cửa sổ trước/sau. Với metric có mùa vụ, chọn các cửa sổ cùng thứ trong tuần và cùng giờ. Với deploy canary, so sánh canary và stable trong cùng thời điểm, cùng region và cùng loại request.

Không nên chỉ so sánh trung bình. Trung bình có thể che tail latency, một cohort nhỏ bị lỗi hoặc một số request rất chậm. Với latency, xem histogram, p50, p95 và p99 theo đúng phương pháp tổng hợp; không lấy trung bình các p95 của từng instance để tạo p95 toàn cục.

## 6. Phân biệt tăng volume với thay đổi traffic mix

Tăng trưởng lưu lượng có thể làm metric tuyệt đối tăng mà hiệu năng trên mỗi request không đổi. Ví dụ request rate tăng 50%, CPU tăng 45%, error ratio gần như giữ nguyên và latency ổn định. Đây có thể là tăng trưởng bình thường nếu còn headroom.

Nhưng nếu volume tăng kèm thay đổi mix, một metric tổng hợp có thể che vấn đề. Ví dụ một API đọc nhẹ tăng mạnh khiến latency trung bình toàn service giảm, trong khi API ghi quan trọng chậm hơn. Hãy phân rã theo:

- Endpoint/operation hoặc loại giao dịch.
- Region, tenant/cohort và client version.
- Read/write, synchronous/asynchronous hoặc loại dependency.
- Status code/error class.
- Request size hoặc workload class nếu dữ liệu được phép thu thập.

Để so sánh công bằng, hãy dùng cả metric tuyệt đối và metric chuẩn hóa:

| Metric tuyệt đối | Metric chuẩn hóa/bổ sung | Câu hỏi |
| --- | --- | --- |
| CPU cores used | CPU per request hoặc CPU/request rate | Tải tăng do nhiều request hay mỗi request tốn CPU hơn? |
| Số lỗi | Error ratio theo operation/status | Lỗi tăng vì volume tăng hay chất lượng giảm? |
| Số query DB | Query/request và latency theo query class | Có thêm request hay mỗi request tạo nhiều query hơn? |
| Queue depth | Queue age và drain rate | Queue lớn do throughput tăng hay consumer bị chậm? |
| Số kết nối | Connection/request, pool utilization và wait time | Tải cao hơn hay connection leak/burst? |
| Tổng chi phí | Cost per transaction hoặc cost per active user | Tăng trưởng có hiệu quả hay đơn vị xử lý đang đắt hơn? |

Metric chuẩn hóa cũng cần thận trọng. Khi denominator rất nhỏ, tỷ lệ có thể dao động mạnh; khi traffic mix thay đổi, một tỷ lệ tổng vẫn có thể che cohort xấu. Cần minimum sample và phân rã phù hợp với hành động vận hành.

## 7. Dùng baseline bền vững và residual để đánh giá shift

Thay vì so sánh trực tiếp metric với một con số lịch sử, mô hình thích nghi có thể ước lượng giá trị kỳ vọng theo bối cảnh. Gọi:

\[
Expected_t = Baseline(service, region, hour, weekday, traffic\_class)
\]

Residual là chênh lệch giữa quan sát và giá trị kỳ vọng:

\[
Residual_t = Observed_t - Expected_t
\]

Với metric dương và có phân bố lệch, có thể dùng log ratio hoặc tỷ lệ quan sát/kỳ vọng. Ngưỡng trên có thể được xây từ độ phân tán lịch sử, chẳng hạn:

\[
Upper_t = Expected_t + k \times RobustScale_t
\]

Trong đó `RobustScale` có thể là MAD (median absolute deviation) hoặc một dải quantile đã được hiệu chỉnh. Hệ số `k` không nên chọn tùy tiện; cần đánh giá false positive/false negative trên dữ liệu lịch sử và theo mức độ ảnh hưởng.

Khi baseline dịch chuyển, cần so sánh residual trước/sau và kiểm tra xem phần chênh lệch có ổn định, có được giải thích bởi change record và có giữ SLO hay không. Đừng chỉ cập nhật `Expected` lên gần `Observed` để residual biến mất.

## 8. Quy trình đánh giá baseline sau deploy

Một quy trình thực tế có thể chia thành các bước:

1. **Ghi nhận baseline trước deploy:** lưu dải kỳ vọng, phân bố, traffic volume/mix và SLI/SLO theo service/region/cohort.
2. **Đánh dấu rollout:** ghi release ID, thời điểm, tỷ trọng traffic và thay đổi cấu hình/feature flag.
3. **Theo dõi canary:** so sánh phiên bản mới với stable trong cùng khoảng thời gian và cùng nhóm request.
4. **Kiểm tra guardrail:** error ratio, availability, p95/p99, saturation, queue age, dependency errors và SLO burn.
5. **Đánh giá mức shift:** đo median/quantile, residual, độ phân tán và độ ổn định sau khi rollout hoàn tất.
6. **Phân loại:** expected shift, regression hoặc chưa rõ nguyên nhân; ghi bằng chứng và owner.
7. **Quyết định:** giữ baseline, rollback/khắc phục, hoặc đề xuất cập nhật baseline sau giai đoạn quan sát.
8. **Phê duyệt học lại:** chỉ cập nhật mô hình sau khi service ổn định qua số chu kỳ đại diện đã định.
9. **Theo dõi sau cập nhật:** so sánh alert volume, detection delay, false positive và sự cố bị bỏ sót.

Không để việc “deploy xong” tự động kích hoạt học baseline mới. Giai đoạn rollout có thể chứa traffic split, cache warm-up, migration hoặc job nền; cần xác định khi nào hệ thống thật sự ổn định.

## 9. Phân loại shift hợp lệ, regression và chưa rõ

Một quyết định có thể được ghi thành bảng đánh giá:

| Tiêu chí | Expected shift | Regression | Chưa rõ |
| --- | --- | --- | --- |
| Có change record | Có, được phê duyệt | Có thể có hoặc không | Thiếu hoặc không liên quan |
| SLI/SLO | Giữ trong mục tiêu | Xấu đi hoặc burn tăng | Chưa đủ dữ liệu |
| Canary/control | Tương đương hoặc tốt hơn | Canary xấu hơn control | Không có nhóm đối chứng |
| Phân bố metric | Shift ổn định, có giải thích | Tail/error/saturation xấu | Shift không ổn định hoặc không rõ nguyên nhân |
| Hành động | Quan sát rồi đề xuất baseline mới | Khắc phục/rollback, giữ baseline cũ | Thu thập thêm dữ liệu, chưa học lại |

Một thay đổi có thể vừa có phần expected vừa có regression. Ví dụ lưu lượng tăng 30% là dự kiến, nhưng CPU/request tăng 25% sau deploy là bất thường. Hãy tách các thành phần thay đổi thay vì gán một nhãn chung cho toàn bộ sự kiện.

## 10. Bảo vệ mô hình khỏi học nhầm sự cố

Một rủi ro lớn của adaptive threshold là contamination: dữ liệu bất thường được đưa vào tập huấn luyện và làm baseline dịch chuyển theo sự cố. Sau một thời gian, hệ thống coi metric xấu là bình thường.

Các biện pháp bảo vệ:

- Không cập nhật baseline từ khoảng thời gian có alert critical/high hoặc incident đang mở.
- Đóng băng học trong rollout, migration, game day và cửa sổ thay đổi lớn đã biết.
- Loại hoặc gắn nhãn dữ liệu thiếu, stale, runner lỗi và telemetry discontinuity.
- Yêu cầu thời gian ổn định liên tục trước khi đưa dữ liệu vào baseline.
- Giới hạn tốc độ baseline có thể dịch chuyển trong một ngày/tuần.
- Lưu phiên bản mô hình, cửa sổ dữ liệu và lý do cập nhật để có thể rollback.
- So sánh baseline mới với baseline cũ và static guardrail trước khi áp dụng.

Không đóng băng học vô thời hạn sau mọi deploy. Hãy có tiêu chí mở lại học rõ ràng, ví dụ rollout hoàn tất, SLI ổn định, không còn incident liên quan và đủ số chu kỳ đại diện. Nếu không có tiêu chí này, mô hình có thể dùng baseline cũ quá lâu và tạo false positive kéo dài.

## 11. Giữ static guardrail bên cạnh ngưỡng thích nghi

Ngưỡng thích nghi phát hiện hành vi khác thường so với lịch sử; SLO và giới hạn an toàn bảo vệ mức chất lượng tối thiểu. Hai loại ngưỡng cần cùng tồn tại.

Ví dụ:

- Latency tăng 40% so với baseline nhưng vẫn dưới SLO: có thể là tín hiệu điều tra hoặc warning tùy độ bền và mức ảnh hưởng.
- Latency chỉ tăng 5% so với baseline nhưng đã vượt giới hạn SLO: vẫn cần cảnh báo theo SLO.
- Request rate tăng mạnh do chiến dịch nhưng error ratio và latency giữ ổn định: baseline volume có thể cần cập nhật, không nhất thiết page.
- Error ratio tăng vượt giới hạn cố định dù adaptive model chưa nhận ra shift: static guardrail phải phát cảnh báo.

Không để adaptive threshold thay thế cảnh báo theo SLO, error budget, saturation hard limit hoặc business invariant. Mô hình học lịch sử có thể bị sai dữ liệu, drift hoặc bị đầu độc bởi sự cố kéo dài.

## 12. Đánh giá tăng trưởng lưu lượng theo năng lực phục vụ

Khi traffic tăng, câu hỏi không chỉ là “metric có khác baseline không?” mà còn là “hệ thống còn đủ headroom để phục vụ tăng trưởng và biến động tiếp theo không?”

Hãy xem:

- CPU/memory headroom và tốc độ tăng resource usage.
- Autoscaler desired/current/max replicas và node capacity.
- Queue depth, oldest message age và drain rate.
- Database connections, query latency, IOPS và replication lag.
- Cache hit ratio, eviction và backend request rate.
- Network bandwidth, NAT, load balancer và quota cloud.
- Provider rate limit, 429, retry và circuit breaker state.
- SLI/SLO, error budget burn và latency tail.

Traffic growth hợp lệ vẫn có thể đưa hệ thống tới saturation. Khi đó baseline volume cần được cập nhật cho mục đích dự báo, nhưng cảnh báo capacity vẫn phải phát để đội platform mở rộng tài nguyên hoặc tối ưu workload. Không hạ ngưỡng saturation chỉ vì mức sử dụng mới đã trở thành thường xuyên.

## 13. Xem xét thay đổi traffic mix và cohort

Một baseline service-level có thể trở nên không còn đại diện khi thành phần traffic thay đổi. Ví dụ tỷ lệ request từ mobile tăng, tenant lớn mới tham gia hoặc API ghi chiếm tỷ trọng cao hơn.

Trước khi cập nhật baseline tổng, kiểm tra:

1. Tỷ trọng request theo endpoint/operation trước và sau.
2. Phân bố theo region, tenant tier, client version và thiết bị nếu được phép.
3. Tỷ lệ read/write, cacheable/non-cacheable và request nặng/nhẹ.
4. Thay đổi retry rate từ client hoặc dependency.
5. Các cohort nhỏ có bị suy giảm dù metric tổng ổn định không.

Nếu một cohort có hành vi khác biệt và yêu cầu hành động riêng, có thể cần baseline riêng. Nhưng không tạo label cardinality cao hoặc mô hình riêng cho từng tenant nhỏ nếu không có nhu cầu vận hành rõ. Chọn các nhóm có ý nghĩa và đủ sample.

## 14. Đảm bảo đủ sample và kiểm soát độ tin cậy

Một baseline được tính từ ít request có thể dao động mạnh. Ví dụ error ratio 50% từ 1/2 request không có cùng ý nghĩa với 50% từ 5.000/10.000 request.

Hãy đặt điều kiện:

- Minimum request/sample count trong cửa sổ đánh giá.
- Số chu kỳ lịch sử tối thiểu để nhận diện seasonal pattern.
- Kiểm tra missing data và scrape gaps.
- Tách zero traffic khỏi metric không có dữ liệu.
- Dùng confidence interval hoặc phương pháp thống kê phù hợp với loại metric khi sample thấp.
- Không cập nhật baseline khi dữ liệu bị thiếu có hệ thống hoặc nguồn metric vừa đổi schema.

Khi traffic thấp, có thể kết hợp synthetic probe, time-based SLI hoặc tín hiệu thành phần khác. Không diễn giải “không có request lỗi” thành “dịch vụ chắc chắn khỏe” nếu cũng không có request thành công.

## 15. Ví dụ Prometheus so sánh hiện tại với cùng thời điểm tuần trước

Với metric có mùa vụ tuần, một phép so sánh đơn giản là xem giá trị hiện tại so với cùng thời điểm tuần trước bằng `offset 1w`:

```promql
sum by (service, region) (
  rate(http_requests_total[5m])
)
/
sum by (service, region) (
  rate(http_requests_total[5m] offset 1w)
)
```

Truy vấn này tạo tỷ lệ request rate hiện tại so với cùng thời điểm một tuần trước. Nó chỉ là comparator đơn giản, không phải baseline thống kê hoàn chỉnh. Một tuần trước có thể là ngày lễ, chiến dịch hoặc sự cố; cần so sánh nhiều tuần, dùng median/quantile và kiểm tra traffic mix.

Để đánh giá hiệu năng sau deploy, nên phân tích metric theo version/canary và stable nếu instrumentation có label version hữu hạn:

```promql
histogram_quantile(
  0.95,
  sum by (le, service, region, version) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Query trả p95 theo version và region để so sánh canary với stable trong cùng cửa sổ. Cần đảm bảo bucket schema tương thích và đủ traffic ở mỗi nhóm. Không lấy trung bình các p95 của version để tạo p95 tổng; tính quantile từ histogram đã tổng hợp theo đúng dimension.

## 16. Ví dụ alert khi residual vượt dải kỳ vọng

Một hệ thống baseline service có thể xuất các metric đã tính sẵn:

- `adaptive_metric_observed`: giá trị quan sát hiện tại.
- `adaptive_metric_expected`: giá trị kỳ vọng theo mùa vụ và context.
- `adaptive_metric_upper_bound`: cận trên đã tính từ baseline và robust scale.
- `adaptive_model_last_update_timestamp_seconds`: thời điểm cập nhật model gần nhất.
- `adaptive_model_data_quality`: trạng thái chất lượng dữ liệu/model.

Prometheus rule minh họa:

```yaml
groups:
  - name: adaptive-baseline-alerts
    rules:
      - alert: MetricAboveAdaptiveBaseline
        expr: |
          adaptive_metric_observed
          > on (service, environment, region, metric_name)
          adaptive_metric_upper_bound
        for: 10m
        labels:
          severity: warning
          team: service-oncall
        annotations:
          summary: "Metric vượt dải baseline thích nghi"
          description: "Kiểm tra deployment, traffic mix, SLI/SLO và chất lượng model trước khi cập nhật baseline."

      - alert: AdaptiveBaselineModelStale
        expr: |
          time() - adaptive_model_last_update_timestamp_seconds > 7 * 24 * 3600
        for: 1h
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Mô hình baseline chưa được cập nhật trong thời gian dài"
```

Các metric và label là schema minh họa. `metric_name` cần là tập tên hữu hạn đã chuẩn hóa. Rule stale model phải phù hợp với lịch cập nhật thực tế; không phải mô hình nào cũng cần học lại mỗi tuần. Cần có alert riêng khi `adaptive_model_data_quality` báo không đủ dữ liệu hoặc model không hợp lệ.

Không chỉ alert khi observed vượt upper bound. Nếu metric giảm bất thường cũng có thể gây vấn đề, ví dụ request rate về 0, consumer throughput giảm hoặc cache hit tăng giả tạo do traffic ngừng. Với mỗi metric, xác định hướng bất thường và cận dưới/cận trên phù hợp.

## 17. Quy trình phê duyệt baseline mới

Trước khi đưa baseline mới vào production, ghi nhận một change proposal:

| Trường | Nội dung cần có |
| --- | --- |
| Service/metric | Metric, service, environment, region và cohort áp dụng |
| Lý do shift | Deploy, traffic growth, feature flag, kiến trúc hoặc thay đổi nghiệp vụ |
| Baseline cũ/mới | Median, quantile, robust scale và cửa sổ dữ liệu |
| SLI/SLO impact | Error ratio, latency, availability, burn rate và headroom |
| Data quality | Missing sample, scrape gaps, sample count và độ ổn định |
| Validation | So sánh canary/control, cửa sổ tương đương và các test case |
| Guardrails | Static SLO thresholds, saturation limits và hard business constraints |
| Owner/approval | Service owner, SRE/observability owner và người phê duyệt |
| Rollback | Cách khôi phục model version hoặc baseline cũ |

Baseline mới nên được triển khai ở chế độ shadow trước: tính và hiển thị kết quả nhưng chưa thay đổi paging. So sánh alert mà model mới sẽ phát với model hiện tại, xem false positive và các sự cố đã biết. Chỉ sau khi đạt tiêu chí mới chuyển sang cảnh báo chính thức.

## 18. Theo dõi chất lượng sau khi cập nhật baseline

Sau khi cập nhật, tiếp tục theo dõi:

- Số alert theo metric, service, region và severity.
- Tỷ lệ alert được xác nhận là regression so với alert do shift hợp lệ.
- Detection delay đối với incident thật.
- False positive/false negative qua review sau sự cố.
- Tỷ lệ dữ liệu bị loại khỏi training và lý do.
- Baseline drift và tốc độ thay đổi expected value.
- Số lần model freeze, resume và rollback.
- Chất lượng dữ liệu, sample count và độ mới của model.

Nếu alert giảm mạnh ngay sau khi học lại, không mặc định đó là thành công. Có thể mô hình đã học cả một regression. Đối chiếu với incident, SLI/SLO và các guardrail cố định để xác nhận độ nhạy vẫn được giữ.

## 19. Ví dụ tổng hợp: tăng traffic sau một đợt phát hành

Một phiên bản checkout mới được triển khai theo canary. Sau một giờ, request rate tăng 35% do chiến dịch marketing bắt đầu cùng thời điểm. CPU tăng 30%, p95 latency tăng 8%, error ratio giữ nguyên và SLO burn không tăng. Queue age ổn định, autoscaler còn headroom và canary có p95 tương đương stable khi so sánh cùng region/operation.

Đội vận hành không lập tức nâng baseline hoặc hạ ngưỡng cảnh báo. Họ:

1. Đối chiếu deployment marker và lịch chiến dịch để xác nhận hai sự kiện trùng thời điểm.
2. Phân tích traffic mix theo endpoint và region.
3. So sánh canary với stable cùng thời điểm, thay vì chỉ so với giờ trước deploy.
4. Kiểm tra error ratio, p95/p99, queue age, dependency latency và SLO burn.
5. Xác nhận tăng CPU tương ứng với volume, CPU/request không tăng đáng kể và capacity còn đủ.
6. Theo dõi qua các chu kỳ giờ cao điểm tiếp theo.
7. Đề xuất baseline volume mới sau khi service ổn định, nhưng giữ guardrail SLO và saturation như cũ.
8. Cập nhật model ở chế độ shadow, kiểm tra kết quả rồi mới phê duyệt áp dụng.

Nếu p99 latency hoặc error ratio tăng ở canary dù global SLI chưa đổi nhiều, đó là tín hiệu cần điều tra/rollback chứ không phải lý do cập nhật baseline. Nếu traffic growth là hợp lệ nhưng capacity headroom giảm, cần kế hoạch scale và quota trước khi sự cố xảy ra.

## 20. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tự động học lại ngay sau deploy | Mô hình có thể học regression thành bình thường | Freeze trong rollout, kiểm tra SLI/SLO và phê duyệt trước khi resume |
| So sánh hai khung giờ khác nhau | Nhầm mùa vụ thành baseline shift | Dùng cửa sổ tương đương theo weekday/hour/region |
| Chỉ xem metric tổng | Một endpoint hoặc cohort xấu bị che | Phân rã theo operation, region và traffic class |
| Chỉ xem số lỗi tuyệt đối | Traffic tăng làm số lỗi tăng dù error ratio ổn định | Xem cả count, ratio và sample size |
| Chỉ xem trung bình latency | Tail latency và cohort nhỏ bị che | Xem histogram và p50/p95/p99 đúng cách |
| Bỏ qua SLO vì adaptive model chưa cảnh báo | Vi phạm chất lượng vẫn bị bỏ sót | Giữ static SLO và saturation guardrails |
| Baseline cập nhật từ dữ liệu incident | Ngưỡng trôi lên và che sự cố kéo dài | Exclude incident windows, freeze và version model |
| Không kiểm tra traffic mix | Baseline tổng không còn đại diện | Phân tích cohort/operation và sample adequacy |
| Chỉ nhìn deploy marker | Quy kết sai cho release dù có chiến dịch hoặc provider event | Correlate change, traffic, dependency và SLI |
| Không có rollback model | Khó phục hồi khi baseline mới gây false negative | Version hóa, shadow mode và rollback path |

## 21. Nguyên tắc cần ghi nhớ

- Baseline shift có thể là thay đổi hợp lệ, regression hoặc tình huống chưa rõ; không tự động chấp nhận mọi shift.
- Đối chiếu deploy/change record, traffic volume/mix, dependency và SLI/SLO trước khi kết luận.
- So sánh các cửa sổ tương đương về giờ, thứ, region và cohort.
- Dùng canary/control trong cùng thời điểm để đánh giá tác động của phiên bản mới.
- Phân tích cả metric tuyệt đối, metric chuẩn hóa, sample size và tail distribution.
- Không để adaptive model học từ incident, rollout chưa ổn định hoặc dữ liệu thiếu/chất lượng kém.
- Giữ static SLO, error budget và saturation guardrails độc lập với ngưỡng thích nghi.
- Chỉ cập nhật baseline sau giai đoạn ổn định, kiểm chứng, phê duyệt và shadow evaluation.
- Version hóa model, ghi lý do cập nhật và giữ khả năng rollback.
- Sau cập nhật, theo dõi false positive, false negative, detection delay và baseline drift.
