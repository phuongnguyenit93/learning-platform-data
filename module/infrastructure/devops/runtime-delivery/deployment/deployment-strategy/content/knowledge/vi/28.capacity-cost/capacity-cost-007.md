# Tránh thu hẹp nhóm đối chứng quá sớm làm mất khả năng quay lui

## 1. Vì sao phải giữ nhóm đối chứng trong suốt quá trình phát hành?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát release, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Khi triển khai dần một phiên bản mới, nhóm vận hành thường chia traffic thành hai phần:

- **Nhóm candidate:** nhận phiên bản mới để kiểm tra hành vi dưới traffic thật nhưng có giới hạn.
- **Nhóm đối chứng stable/control:** tiếp tục nhận phiên bản đang được xác nhận là ổn định để làm mốc so sánh và duy trì đường quay lui.

Nếu chuyển quá nhiều traffic sang candidate hoặc thu nhỏ nhóm stable quá sớm, hệ thống có thể mất hai khả năng quan trọng:

1. **Mất khả năng đánh giá:** nhóm đối chứng còn quá ít request hoặc không còn đại diện cho traffic thật. Khi đó, so sánh error rate, latency và business outcome giữa hai phiên bản trở nên thiếu tin cậy.
2. **Mất khả năng phục hồi nhanh:** pool stable bị scale down hoặc terminate quá sớm. Nếu candidate gặp lỗi, route có thể chuyển về stable nhưng stable không còn đủ capacity; phải khởi động lại instance, scale up hoặc dựng lại máy, làm tăng thời gian phục hồi.

Hai rủi ro này liên quan nhưng khác nhau. Nhóm đối chứng về mặt thống kê cần đủ mẫu và đại diện để so sánh. Pool stable về mặt vận hành cần đủ instance, capacity, artifact, cấu hình và trạng thái để nhận traffic khi rollback. Có thể giữ traffic control ở mức nhỏ nhưng vẫn duy trì warm capacity dự phòng; cũng có thể giữ nhiều VM stable nhưng không còn đủ request control để đánh giá thống kê. Thiết kế release phải quản lý cả hai.

**Không thu hẹp nhóm đối chứng chỉ vì candidate đã chạy được một khoảng thời gian hoặc vì chi phí overlap đang tăng.** Chỉ giảm nhóm stable khi đã đạt điều kiện về bằng chứng, độ ổn định, khả năng rollback và chi phí rủi ro chấp nhận được.

Sau bài học, người học có thể:

1. Phân biệt control cohort dùng để so sánh với stable capacity pool dùng để rollback.
2. Giải thích hậu quả khi giảm traffic control hoặc scale down stable quá sớm.
3. Xác định minimum sample, observation window và segment cần giữ.
4. Thiết kế traffic split có tính đại diện và tránh contamination.
5. Duy trì capacity stable đủ để nhận traffic khi rollback.
6. Chọn điều kiện promote, pause, abort và đóng rollback window.
7. Tính chi phí overlap so với rủi ro phục hồi chậm.
8. Áp dụng nguyên tắc cho Canary, Blue-Green, Rolling Update, VM fleet và Serverless.
9. Viết runbook giữ nhóm đối chứng và xác minh rollback readiness.

## 2. Hai ý nghĩa của nhóm đối chứng cần quản lý riêng

### 2.1. Control cohort để đo lường

Control cohort là tập request, user, tenant, region hoặc transaction tiếp tục đi qua phiên bản stable trong khi candidate được thử nghiệm. Nhóm này cung cấp baseline cùng thời điểm để trả lời:

- Candidate có làm tăng error rate không?
- Latency có xấu hơn stable không?
- Tỷ lệ hoàn tất nghiệp vụ có giảm không?
- Tác động có chỉ xuất hiện ở một route, tenant hoặc khu vực không?
- Một thay đổi có cải thiện chỉ số hay chỉ trùng với biến động traffic?

Control cohort cần được chọn theo cách có thể so sánh. Nếu candidate nhận toàn request đơn giản còn stable nhận request phức tạp, kết quả so sánh sẽ sai lệch.

### 2.2. Stable capacity pool để phục hồi

Stable capacity pool là các Pod, VM, function version, container instance hoặc backend thuộc phiên bản trước, có thể phục vụ lại traffic khi candidate cần bị rút khỏi production.

Pool này cần:

- Artifact cũ còn tồn tại và có thể khởi động.
- Cấu hình và secret reference còn hợp lệ.
- Health check đạt.
- Đủ replica hoặc có thể scale lên trong thời gian RTO cho phép.
- Database, event, session và cache vẫn tương thích.
- Route hoặc alias có thể chuyển về.
- Có dashboard và log phân biệt stable với candidate.

Một pool chỉ còn tồn tại trên manifest nhưng không còn instance đang chạy chưa chắc đáp ứng yêu cầu rollback nhanh. Nếu cần provisioning 10 phút, tải image 3 phút và warm-up 2 phút, thời gian phục hồi không thể được xem là tức thời.

### 2.3. Vì sao không thể dùng một tỷ lệ traffic làm đại diện cho cả hai?

Ví dụ, candidate nhận 90% traffic và stable nhận 10%. Tỷ lệ 10% có thể đủ để giữ một nhóm so sánh nếu traffic rất lớn, nhưng không đủ để giữ capacity phục vụ 100% traffic khi candidate lỗi.

Ngược lại, stable có thể được giữ 6 VM sẵn sàng nhưng chỉ nhận 1% traffic. Pool có thể đủ capacity để rollback, nhưng nhóm đối chứng 1% có thể không đủ sample cho một business metric hiếm.

Do đó cần đặt hai ngưỡng riêng:

- **Minimum control sample:** số request/transaction hoặc thời gian tối thiểu để so sánh đáng tin cậy.
- **Minimum rollback capacity:** lượng capacity stable phải còn sẵn sàng hoặc có thể khôi phục trong RTO.

Không gộp hai ngưỡng thành một tỷ lệ phần trăm duy nhất.

## 3. Hậu quả khi thu hẹp control group quá sớm

### 3.1. Mất độ tin cậy của phép so sánh

Khi stable nhận quá ít traffic:

- Số request trong nhóm control giảm.
- Tỷ lệ lỗi có độ bất định cao.
- Một vài request lỗi có thể làm tỷ lệ tăng đột biến.
- Business conversion hiếm có thể không xuất hiện trong cửa sổ quan sát.
- Khó phân biệt regression thật với nhiễu ngẫu nhiên.
- So sánh theo route, region hoặc tenant không còn đủ mẫu.

Candidate có 0 lỗi trong 100 request chưa chứng minh rằng tỷ lệ lỗi thực sự thấp. Nếu stable cũng chỉ có 100 request, việc hai nhóm cùng không thấy lỗi không phải bằng chứng mạnh rằng candidate an toàn.

### 3.2. Mất baseline đồng thời

Dùng số liệu stable từ tuần trước làm baseline có thể không phù hợp nếu traffic, campaign, ngày trong tuần, khu vực hoặc dependency đã thay đổi.

Control group chạy đồng thời giúp giảm ảnh hưởng của:

- Thay đổi traffic theo giờ.
- Sự kiện marketing hoặc mùa vụ.
- Biến động dependency.
- Thay đổi hành vi người dùng.
- Tác động của một incident khác.

Nếu bỏ control group quá sớm, nhóm phát hành phải dựa vào baseline lịch sử hoặc synthetic test. Các nguồn này vẫn hữu ích nhưng không thay thế hoàn toàn phép so sánh cùng thời điểm.

### 3.3. Mất khả năng phát hiện regression theo phân khúc

Candidate có thể hoạt động tốt ở phần lớn traffic nhưng lỗi với:

- Tenant lớn.
- Một region hoặc availability zone.
- Một API route ít phổ biến.
- User có session cũ.
- Request có payload lớn.
- Một loại payment hoặc workflow hiếm.

Khi control group quá nhỏ hoặc bị phân bổ lệch, phân tích theo segment không đủ mẫu. Tổng metric toàn hệ thống có thể che khuất regression cục bộ.

### 3.4. Mất khả năng rollback nhanh

Nếu stable pool bị thu hẹp cùng lúc với traffic control:

- Backend cũ có thể không đủ replica.
- Autoscaler có thể cần thời gian để scale up.
- Node hoặc VM quota có thể không còn.
- Image cũ có thể đã bị xóa khỏi registry.
- Function version cũ có thể không còn provisioned capacity.
- Connection pool hoặc cache warm-up cần khởi tạo lại.
- Route rollback có thể thành công nhưng backend không chịu được tải.

Khi đó rollback chỉ đúng về mặt cấu hình, nhưng không phục hồi được service trong thời gian yêu cầu.

## 4. Thiết kế control cohort đại diện

### 4.1. Randomization và cohort assignment

Nếu có thể, phân bổ request/user vào stable hoặc candidate bằng một cơ chế ổn định và có thể kiểm toán:

- Hash theo user hoặc tenant key.
- Sticky assignment theo session.
- Routing theo header/cohort.
- Random assignment tại gateway hoặc experiment platform.
- Phân bổ theo region/segment khi mục tiêu kiểm thử là regional behavior.

Cách chọn phụ thuộc kiến trúc và yêu cầu dữ liệu. Cần tránh cùng một user bị chuyển qua lại giữa hai version trong một workflow nếu session hoặc transaction state không tương thích.

### 4.2. Giữ cơ cấu traffic tương đương

Control và candidate nên có phân phối tương tự về:

- Route/API operation.
- Region và zone.
- Tenant size hoặc tier.
- Device/client type.
- Request size.
- Authentication state.
- Loại nghiệp vụ.
- Thời gian trong ngày.

Nếu candidate nhận 20% tổng request nhưng chỉ 2% request checkout, không thể dùng metric tổng để kết luận checkout an toàn.

Có thể dùng stratified assignment hoặc phân tích riêng từng segment. Không nên tạo quá nhiều segment nhỏ tới mức mỗi segment không còn đủ sample.

### 4.3. Tránh contamination

Contamination xảy ra khi control và candidate không còn là hai nhóm độc lập hoặc hành vi của một nhóm ảnh hưởng sang nhóm kia.

Ví dụ:

- Hai version ghi chung cache key nhưng serialization khác nhau.
- Candidate thay đổi schema khiến stable đọc dữ liệu khác.
- User trong control nhận feature flag của candidate.
- Event do candidate phát được consumer stable xử lý theo logic mới.
- Hai nhóm dùng chung rate limit hoặc connection pool khiến candidate làm chậm control.
- Một nhóm tạo side effect làm thay đổi trạng thái nghiệp vụ của nhóm kia.

Trước khi chạy control/candidate song song, cần xác minh database, event, cache, session và shared dependency tương thích. Nếu dùng chung resource, đo cả tác động tổng thể lên dependency.

### 4.4. Đừng loại bỏ request khó

Không loại bỏ các request lỗi, timeout hoặc request chậm khỏi phân tích chỉ vì chúng làm candidate trông xấu. Quy tắc lọc dữ liệu phải được xác định trước khi xem kết quả và áp dụng đồng nhất cho hai nhóm.

Nếu loại bỏ bot, test traffic hoặc request không hợp lệ, cần có tiêu chí rõ. Lưu số lượng request bị loại và lý do để tránh chọn lọc kết quả.

## 5. Xác định minimum sample và observation window

### 5.1. Sample count phụ thuộc traffic và tỷ lệ control

Số request dự kiến trong control cohort có thể ước lượng:

~~~text
control_samples =
  total_request_rate
  × control_traffic_share
  × observation_duration
~~~

Ví dụ:

- Tổng traffic: 200 request/giây.
- Stable control share: 10%.
- Observation window: 10 phút.

Số request control dự kiến:

~~~text
200 × 0.10 × 600 = 12,000 requests
~~~

Nếu control share giảm xuống 1%, cùng cửa sổ chỉ còn khoảng 1.200 request. Với một route hiếm hoặc một business event chỉ xuất hiện ở 0,1% request, số mẫu hữu ích còn nhỏ hơn nhiều.

Đây là ước lượng số lượng, không phải chứng minh đủ statistical power. Cần xét event rate, effect size, biến động và mức độ quan trọng của metric.

### 5.2. Minimum sample không giống minimum duration

Một canary có thể nhận đủ 1.000 request trong vài giây nhưng chưa trải qua:

- Peak traffic.
- Một chu kỳ refresh token.
- Một batch job.
- Một chu kỳ thanh toán.
- Một lần retry hoặc replay event.
- Hành vi của user quay lại.

Ngược lại, một service ít traffic có thể chạy 30 phút mà chỉ có vài request. Vì vậy gate thường cần cả minimum sample và minimum duration.

### 5.3. Business metric cần nhiều mẫu hơn technical metric

HTTP 5xx có thể xuất hiện thường xuyên và dễ đo. Tỷ lệ refund, payment failure hoặc checkout completion có thể hiếm hơn và cần nhiều mẫu hơn.

Đặt riêng ngưỡng cho:

- Reliability metric: error, timeout, availability.
- Performance metric: p95/p99 latency, throughput.
- Business metric: success/conversion/completion.
- Data integrity metric: duplicate, missing event, reconciliation mismatch.
- Security metric: authorization failure, tenant leakage.

Không kết luận business correctness chỉ từ error rate.

### 5.4. Minimum sample và confidence

Đối với tỷ lệ lỗi hoặc conversion, cần xem xét:

- Baseline rate.
- Mức regression tối thiểu cần phát hiện (minimum detectable effect).
- Mức tin cậy và statistical power theo policy.
- Tỷ lệ traffic mỗi nhóm.
- Số mẫu mỗi nhóm.
- Sự khác biệt giữa các segment.
- Sequential analysis hoặc multiple-look correction nếu liên tục kiểm tra kết quả.

Không cần biến mọi rollout thành nghiên cứu thống kê phức tạp. Tuy nhiên, nếu quyết định promote dựa trên một tỷ lệ nhỏ, cần biết sample đó có đủ để phát hiện mức regression mà tổ chức quan tâm hay không.

### 5.5. Khi traffic thấp

Nếu không đủ sample:

- Giữ control và candidate lâu hơn nếu RTO/cost cho phép.
- Dùng synthetic transaction cho luồng kỹ thuật.
- Chạy load test trong môi trường phù hợp.
- Tăng tỷ lệ traffic candidate chỉ khi risk policy cho phép, không phải để ép đủ mẫu.
- Dùng business event hoặc cohort lớn hơn nếu vẫn bảo đảm tính đại diện.
- Đánh dấu WAIT khi bằng chứng chưa đủ.

Synthetic test không chứng minh đầy đủ hành vi user thật. Không đổi WAIT thành PASS chỉ vì hết thời gian chờ.

## 6. Giữ stable capacity cho rollback

### 6.1. Capacity phải tính theo RTO

RTO là thời gian mục tiêu để phục hồi service sau sự cố. Nếu rollback cần chuyển route trong 30 giây, stable pool phải còn warm và đủ capacity gần như ngay lập tức. Nếu chấp nhận RTO 10 phút, có thể cho phép scale-up hoặc dựng instance trước khi chuyển toàn bộ traffic.

Thiết kế cần trả lời:

- Bao nhiêu traffic stable có thể nhận ngay?
- Bao lâu để scale từ capacity hiện tại lên full capacity?
- Image pull và bootstrap mất bao lâu?
- Connection pool và cache warm-up mất bao lâu?
- Backend registration và route propagation mất bao lâu?
- Có quota/instance limit ngăn scale-up không?
- Trong thời gian scale-up, candidate có thể tiếp tục phục vụ một phần traffic an toàn không?

Không thể tuyên bố rollback nhanh nếu chưa đo thời gian khôi phục capacity.

### 6.2. Minimum warm capacity

Một policy có thể giữ:

- Tối thiểu một số replica stable đang Ready.
- Một tỷ lệ capacity stable so với peak traffic.
- Một pool VM stable không bị terminate.
- Provisioned concurrency cho version cũ.
- Image và launch template cũ đã được giữ.
- Autoscaling minimum hoặc warm pool đủ cho RTO.

Con số cần dựa trên workload và RTO. Một replica có thể đủ cho service nội bộ ít tải nhưng không đủ cho API có traffic lớn hoặc cần chịu lỗi zone.

### 6.3. Phân biệt warm capacity với desired capacity

Một VM đang tồn tại nhưng chưa healthy không phải warm capacity. Một Pod ở Pending không phải rollback capacity. Một function version đã publish nhưng không có provisioned capacity có thể vẫn cold start khi nhận traffic.

Theo dõi:

- Instance/Pod state.
- Readiness và target health.
- Available replica.
- CPU/memory headroom.
- Database connection budget.
- Autoscaling cooldown và warm-up.
- Quota và subnet capacity.

### 6.4. Không scale down stable chỉ vì traffic share thấp

Khi candidate nhận phần lớn traffic, stable có thể đang nhàn rỗi. Nếu scale down theo CPU hoặc request count mà không có rollback floor, autoscaler có thể loại bỏ chính capacity cần thiết để phục hồi.

Có thể dùng minimum replica, scheduled capacity, warm pool hoặc policy riêng cho rollback window. Không để autoscaler scale stable về 0 trước khi release được đóng và rollback window hết hiệu lực.

## 7. Chi phí giữ nhóm đối chứng và capacity dự phòng

### 7.1. Chi phí overlap

Trong giai đoạn stable và candidate cùng tồn tại, tổ chức có thể phải trả:

- Compute cho cả hai pool.
- Memory/CPU provisioned.
- Storage/image retention.
- Database connection và cache overhead.
- Network traffic.
- Logging/metrics/tracing.
- Quota hoặc reserved capacity.
- Chi phí vận hành và quan sát.

Chi phí overlap tăng theo thời gian và số lượng phiên bản giữ lại. Tuy nhiên, scale down quá sớm có thể làm tăng thời gian phục hồi và expected incident cost.

### 7.2. So sánh chi phí với rủi ro

Có thể đánh giá theo khung:

~~~text
expected_rollback_loss =
  probability_of_release_failure
  × expected_impact_if_rollback_capacity_is_missing

rollback_readiness_cost =
  stable_capacity_cost_per_hour
  × rollback_window_hours
~~~

Hai đại lượng không nhất thiết cùng đơn vị nếu chưa quy đổi. Mục tiêu là so sánh chi phí giữ capacity với chi phí kỳ vọng do downtime, mất giao dịch, SLA penalty và nhân lực incident.

Một service thanh toán có thể chấp nhận giữ stable pool lâu hơn vì downtime có tác động lớn. Một job nội bộ ít quan trọng có thể dùng RTO dài hơn và scale stable từ image cũ khi cần.

### 7.3. Tối ưu theo mức rủi ro

Có thể phân loại:

- **Low risk:** giữ control sample đủ cho metric, giữ artifact cũ và một mức capacity phục hồi phù hợp RTO.
- **Medium risk:** giữ stable pool warm trong stability window và có checkpoint trước khi scale down.
- **High risk:** giữ full hoặc near-full rollback capacity trong rollback window, kiểm tra data compatibility và yêu cầu owner phê duyệt khi giảm.
- **Critical:** không scale down old pool cho tới khi business/data gates và recovery criteria được xác nhận.

Đây là khung tham khảo; service owner cần đặt policy cụ thể.

## 8. Đặt điều kiện promote và scale-down riêng biệt

Một lỗi thiết kế phổ biến là dùng cùng một điều kiện “candidate healthy” để vừa tăng traffic, vừa giảm stable capacity. Hai quyết định có rủi ro khác nhau.

### 8.1. Điều kiện promote traffic

Có thể yêu cầu:

- Candidate startup/readiness/target health đạt.
- Smoke test và synthetic transaction đạt.
- Minimum sample và observation window đạt.
- Error rate, latency và business guardrail đạt.
- Không có regression nghiêm trọng theo route/tenant/region.
- Database, event và session tương thích.
- Stable vẫn đủ capacity trong khi candidate tăng traffic.

### 8.2. Điều kiện scale-down stable

Cần thêm các điều kiện:

- Candidate đã nhận đủ phạm vi traffic dự kiến.
- Post-deployment stability window đạt.
- Business cycle quan trọng đã được quan sát.
- Data integrity và background job được xác minh.
- Không còn incident hoặc alert liên quan release.
- Rollback window đã hết hoặc có phê duyệt chấp nhận RTO mới.
- Artifact và config cũ vẫn có thể được dựng lại nếu cần.
- Có kế hoạch scale-up và thời gian phục hồi đã đo.
- Database/session/event compatibility đã được xác nhận trong trạng thái hiện tại.

Candidate khỏe trong 5 phút có thể đủ để tăng từ 1% lên 5%, nhưng không đủ để terminate stable pool.

### 8.3. Promote và scale-down là hai state transition

~~~mermaid
flowchart TD
    A["Candidate deployed"] --> B["Health and smoke checks"]
    B --> C{"Candidate eligible for traffic?"}
    C -->|No| P["Pause / Fix / Abort"]
    C -->|Yes| D["Increase candidate traffic step"]
    D --> E["Keep control sample and stable capacity"]
    E --> F{"Sample and guardrails pass?"}
    F -->|No| P
    F -->|Yes| G["Promote next traffic step"]
    G --> H{"Full scope reached?"}
    H -->|No| D
    H -->|Yes| I["Post-deployment stability window"]
    I --> J{"Business, data and reliability gates pass?"}
    J -->|No| R["Rollback / Forward fix"]
    J -->|Yes| K["Release accepted"]
    K --> L{"Rollback window closed or approved?"}
    L -->|No| E
    L -->|Yes| M["Scale down old pool"]
~~~

Sơ đồ nhấn mạnh stable pool vẫn được giữ trong khi release đang được quan sát. Chỉ sau khi release được chấp nhận và rollback window đóng mới tiến hành dọn capacity cũ theo policy.

## 9. Canary: giữ control traffic trong quá trình tăng candidate

### 9.1. Ví dụ traffic progression

Một kế hoạch Canary minh họa:

| Bước | Stable control | Candidate | Quyết định |
|---|---:|---:|---|
| Baseline | 100% | 0% | Ghi baseline và xác minh dashboard |
| Canary 1 | 99% | 1% | Kiểm tra health, sample và error |
| Canary 2 | 95% | 5% | So sánh latency và business metric |
| Canary 3 | 90% | 10% | Kiểm tra theo route/segment |
| Canary 4 | 75% | 25% | Xác nhận capacity và dependency |
| Canary 5 | 50% | 50% | Đánh giá regression với đủ mẫu |
| Full candidate | 0% traffic control | 100% | Chỉ khi gate đạt; vẫn giữ stable capacity trong rollback window |

Tỷ lệ và số bước chỉ là ví dụ. Không phải service nào cũng cần 1%, 5%, 10%, 25%, 50%. Traffic split phải dựa trên volume, sample requirement, risk và khả năng rollback.

Ở bước 100% candidate, nhóm control có thể không còn request thật. Khi đó khả năng so sánh trực tiếp giảm hoặc kết thúc. Tuy vậy, stable pool vẫn cần được giữ sẵn sàng theo rollback window.

### 9.2. Không tăng candidate để làm control sample nhỏ đi

Một kế hoạch tăng candidate theo thời gian có thể khiến control sample giảm. Nếu stable sample chưa đạt yêu cầu, không nên tiếp tục promote chỉ vì candidate hiện không có lỗi.

Có thể:

- Giữ nguyên traffic split thêm một khoảng.
- Tăng observation window.
- Tập trung phân tích route hoặc segment quan trọng.
- Dùng traffic replay/synthetic để kiểm tra kỹ thuật.
- Giữ nhóm control tối thiểu theo policy.

Không nên để candidate chiếm 100% trước khi đạt minimum evidence nếu quyết định rollout phụ thuộc phép so sánh control/candidate.

### 9.3. Canary có thể bị nhiễm bởi shared dependency

Stable và candidate có thể dùng chung database, cache, queue hoặc rate limit. Candidate có thể làm dependency chậm, khiến cả stable lẫn candidate đều xấu. Khi đó so sánh tương đối có thể không phát hiện được tác động toàn hệ thống.

Theo dõi thêm metric toàn service và dependency. Với thay đổi có khả năng gây side effect dùng chung, có thể cần test ở môi trường riêng hoặc giới hạn concurrency/traffic candidate.

## 10. Blue-Green: giữ old pool tới khi rollback window đóng

### 10.1. Blue không chỉ là một route cũ

Blue-Green có thể giữ hai fleet:

- Blue đang hoặc đã từng phục vụ production.
- Green là fleet candidate.

Sau cutover, Blue có thể không nhận traffic nhưng vẫn phải healthy và có đủ capacity để nhận lại traffic. Nếu Blue bị scale down về 0, route switch về Blue không còn là rollback nhanh.

### 10.2. Điều kiện giữ Blue

- VM/Pod/function version cũ còn sẵn sàng.
- Config/secret references còn hợp lệ.
- Health check được duy trì.
- Database schema và event tương thích.
- Stable capacity có thể nhận full load hoặc scale theo RTO.
- Load balancer target không bị deregister/terminate.
- Image/artifact cũ vẫn còn trong registry.
- Monitoring vẫn phân biệt Blue và Green.

### 10.3. Khi nào được xóa Blue?

Chỉ dọn Blue khi:

- Green đã qua stability window.
- Business metrics đạt.
- Data integrity và reconciliation đạt.
- Không còn background job hoặc session phụ thuộc Blue.
- Rollback window đã hết hoặc được owner đóng.
- Có artifact và quy trình dựng lại Blue nếu cần.
- Chi phí giữ pool vượt lợi ích rollback đã được chấp nhận.

Nếu cần giữ RTO rất ngắn, có thể giữ Blue warm lâu hơn hoặc giữ một phần capacity cùng khả năng scale nhanh.

## 11. Rolling Update: không giảm old replicas trước khi new capacity đủ ổn định

Rolling Update không nhất thiết có một pool control riêng, nhưng các replica cũ đang phục vụ đóng vai trò stable trong quá trình thay thế.

### 11.1. maxSurge và maxUnavailable

- maxSurge cho phép tạo thêm Pod mới vượt desired replicas.
- maxUnavailable giới hạn số Pod Available có thể thiếu trong rollout.
- Readiness quyết định Pod có thể nhận traffic.
- minReadySeconds yêu cầu Pod giữ Ready liên tục trước khi được tính Available.

Nếu maxUnavailable quá cao hoặc capacity không đủ, rollout có thể giảm quá nhiều replica cũ trước khi candidate ổn định. Nếu minReadySeconds bằng 0, Pod có thể được tính Available gần như ngay sau Ready; điều đó không thay thế canary analysis hoặc business gate.

### 11.2. Giữ revision cũ và rollback capacity

Khi rollout mới tiến triển:

- Giữ ReplicaSet revision trước theo retention phù hợp.
- Không scale old ReplicaSet về 0 trước khi gate yêu cầu.
- Bảo đảm node capacity cho rollout ngược.
- Kiểm tra image cũ còn pull được.
- Kiểm tra schema compatibility trong giai đoạn mixed-version.

Kubernetes rollout undo có thể tạo Pod từ revision cũ, nhưng nếu node thiếu tài nguyên hoặc image đã bị xóa, việc quay lui sẽ chậm hoặc thất bại.

## 12. VM fleet và Serverless: cùng nguyên tắc, khác cách giữ capacity

### 12.1. VM fleet

Với VM hoặc autoscaling group:

- Giữ old instance trong rollback window.
- Dùng instance refresh checkpoint.
- Không terminate batch cũ trước khi batch mới qua health gate.
- Duy trì minimum healthy percentage.
- Giữ launch template và image version cũ.
- Kiểm tra quota, subnet IP và thời gian bootstrap.

Nếu old fleet đã terminate, phải dựng lại từ image. RTO sẽ bao gồm provisioning, bootstrap, registration và warm-up.

### 12.2. Serverless function

Với function version và alias:

- Giữ version cũ đã publish.
- Giữ alias có thể chuyển về.
- Nếu cần cold-start thấp, duy trì provisioned concurrency cho version cũ hoặc có kế hoạch chấp nhận cold start.
- Kiểm tra concurrency quota khi hai version cùng tồn tại.
- Đảm bảo alias rollback không đưa traffic về version không còn config/permission hợp lệ.

Version cũ còn tồn tại không đồng nghĩa có warm capacity. Cần tách artifact retention khỏi provisioned capacity.

### 12.3. Serverless container

Với serverless container revision:

- Giữ revision cũ và traffic route.
- Duy trì minimum instances nếu RTO yêu cầu.
- Kiểm tra scale-to-zero behavior.
- Đo thời gian khởi động lại revision cũ.
- Kiểm tra quota và concurrency.
- Không giả định revision cũ nhận traffic ngay nếu platform cần tạo instance mới.

### 12.4. Bài học chung

Dù chạy trên Kubernetes, VM hay Serverless, cần giữ ba loại khả năng:

1. **Khả năng tái tạo:** artifact, manifest và config cũ còn tồn tại.
2. **Khả năng nhận traffic:** backend cũ healthy và có capacity theo RTO.
3. **Khả năng so sánh:** control sample còn đủ và đại diện cho quyết định đang cần đưa ra.

## 13. Database, event và session trong rollback window

### 13.1. Schema compatibility

Stable version có thể không đọc được schema mà candidate đã thay đổi. Nếu candidate đã ghi dữ liệu mới, route về stable có thể gây lỗi.

Trước khi giảm stable hoặc đóng rollback window, xác nhận:

- Schema mới backward compatible.
- Code stable đọc được dữ liệu candidate đã ghi.
- Migration không có destructive change sớm.
- Backfill có thể tiếp tục hoặc dừng an toàn.
- Rollback code không yêu cầu down migration nguy hiểm.

### 13.2. Event và queue

Candidate có thể đã phát event schema mới. Consumer stable có thể không hiểu event đó.

Cần kiểm tra:

- Event contract tương thích.
- Consumer stable xử lý unknown field an toàn.
- Queue backlog và retry không chứa message không tương thích.
- Có adapter hoặc consumer roll forward.
- Replay có idempotency.

### 13.3. Session và cache

Session/cookie/cache key mới có thể không tương thích với stable. Nếu rollback cần giữ session, dùng shared format hoặc hỗ trợ đọc cả version cũ và mới trong cửa sổ tương thích.

Không flush cache/session để đơn giản hóa rollback nếu điều đó làm user logout hoặc mất state.

### 13.4. Side effect và reconciliation

Payment, email, webhook và external API không tự rollback khi chuyển route. Cần idempotency, compensation hoặc reconciliation. Đừng đóng rollback window chỉ vì HTTP metric đã ổn định nếu business workflow còn pending.

## 14. Điều kiện đóng rollback window

Rollback window là khoảng thời gian sau khi candidate được promote mà old version/pool vẫn được giữ để phục hồi nhanh.

Có thể đóng khi:

- Stability window đã đạt.
- Business cycle liên quan đã được quan sát.
- Error/latency/SLO ổn định.
- Không còn critical alert.
- Data integrity và event reconciliation đạt.
- Session và background job không còn phụ thuộc phiên bản cũ.
- Không có migration đang trong trạng thái chưa xác định.
- Roll-forward hoặc rebuild path đã sẵn sàng.
- Owner chấp nhận thay đổi RTO nếu old pool được scale down.
- Release record ghi rõ thời điểm và người quyết định.

Rollback window không nhất thiết có cùng độ dài cho mọi service. API nhiều traffic có thể đủ mẫu nhanh nhưng batch hoặc workflow kéo dài cần cửa sổ dài hơn.

### 14.1. Đừng dùng thời gian cố định thay cho bằng chứng

“Giữ stable 30 phút” không đủ nếu một job chạy mỗi giờ. “Giữ stable 24 giờ” cũng không đảm bảo nếu payment settlement diễn ra mỗi ngày hoặc mỗi tuần.

Chọn cửa sổ dựa trên:

- Traffic và minimum sample.
- Chu kỳ nghiệp vụ.
- Queue/event delay.
- Background job schedule.
- SLA/RTO.
- Data migration state.
- Khả năng tái tạo phiên bản cũ.

### 14.2. Quyết định scale-down có audit

Khi scale down hoặc terminate stable pool, lưu:

- Release ID và version stable.
- Capacity trước/sau.
- Control sample đã thu thập.
- Guardrail và stability result.
- Data/session compatibility evidence.
- Rollback window start/end.
- RTO sau scale-down.
- Người phê duyệt hoặc policy tự động.

Điều này giúp biết vì sao rollback nhanh còn khả thi hay đã chuyển sang rebuild/roll-forward.

## 15. Runbook khi candidate có dấu hiệu regression

Khi metric xấu xuất hiện:

1. Pause bước promote tiếp theo.
2. Xác định release ID, candidate version, route và segment bị ảnh hưởng.
3. Kiểm tra telemetry có mới và đủ mẫu không.
4. So sánh candidate với control cùng thời điểm.
5. Kiểm tra metric toàn service và shared dependency.
6. Giữ nguyên stable control traffic trong khi điều tra nếu an toàn.
7. Nếu hard guardrail vi phạm, đưa candidate weight về 0 hoặc route về stable.
8. Xác minh stable health và capacity trước khi chuyển toàn traffic.
9. Drain candidate connection và xử lý request đang chạy.
10. Kiểm tra database, event, session và side effect.
11. Xác nhận error rate, latency và business outcome đã phục hồi.
12. Giữ candidate để thu thập log/trace nếu cần.
13. Ghi quyết định rollback, owner và bằng chứng.
14. Chỉ bắt đầu release mới sau khi nguyên nhân được xử lý.

Nếu stable capacity không đủ, không route toàn bộ traffic về pool chưa sẵn sàng. Có thể cần scale stable trước, giới hạn traffic hoặc ưu tiên luồng nghiệp vụ critical trong lúc phục hồi.

## 16. Ma trận quyết định giữ hay giảm control và stable capacity

| Tình huống | Control sample | Stable capacity | Quyết định |
|---|---|---|---|
| Candidate mới nhận 1%, sample chưa đủ | Giữ | Giữ đủ rollback capacity | Tiếp tục quan sát |
| Candidate đạt technical health nhưng business metric chưa đủ mẫu | Giữ | Giữ | WAIT, chưa promote rộng |
| Candidate đạt canary gates ở vài segment nhưng một segment còn lỗi | Giữ ở segment chưa kết luận | Giữ | Giới hạn promotion |
| Candidate nhận 100%, stability window chưa hết | Control traffic có thể giảm theo policy nhưng lưu ý mất so sánh trực tiếp | Giữ | Chờ post-deploy gates |
| Candidate đạt business/data gates, rollback window còn mở | Có thể kết thúc control traffic | Giữ capacity theo RTO | Duy trì rollback readiness |
| Rollback window đóng, owner chấp nhận RTO mới | Không cần giữ control traffic | Có thể scale down | Dọn stable theo policy |
| Stable backend không healthy | Control không còn baseline tin cậy | Không đủ rollback capacity | Pause promotion, khôi phục stable hoặc roll forward |
| Shared dependency làm cả hai nhóm cùng chậm | So sánh tương đối chưa đủ | Giữ stable | Điều tra metric toàn hệ thống |
| Telemetry thiếu hoặc stale | Không thể kết luận | Giữ | WAIT/PAUSE |
| Data schema không tương thích stable | Control code cũ không an toàn | Không route về stable nếu chưa có adapter | Roll forward hoặc repair |

## 17. Bài thực hành: kiểm soát nhóm đối chứng và rollback readiness

### Mục tiêu

Triển khai orders-api theo Canary với stable V1 và candidate V2. Người học phải duy trì control sample đủ lớn, giữ stable capacity theo RTO, phát hiện tình huống không đủ bằng chứng và quyết định khi nào được scale down old pool.

### Chuẩn bị

- Kubernetes cluster hoặc môi trường cloud thử nghiệm.
- Stable V1 và candidate V2 có image digest riêng.
- Gateway/Ingress hoặc service mesh hỗ trợ traffic split.
- Hai pool backend có metric phân biệt version.
- Dashboard error rate, latency, throughput và business success.
- Synthetic checkout test.
- Database/event schema tương thích V1/V2.
- Capacity dashboard và RTO mục tiêu.
- Release record và runbook rollback.

### Kịch bản A — Thu hẹp control sample quá sớm

1. Đặt stable 90%, candidate 10%.
2. Tạo traffic ổn định và ghi sample mỗi nhóm.
3. Tăng candidate lên 90%, stable còn 10%.
4. Chọn một business event hiếm để theo dõi.
5. Quan sát control sample không đủ trong cửa sổ hiện tại.
6. So sánh độ bất định của metric hai nhóm.
7. Quyết định giữ tỷ lệ hiện tại và kéo dài observation window.
8. Ghi rõ vì sao chưa promote 100%.

Câu hỏi: Vì sao 0 lỗi ở candidate không đủ để kết luận an toàn nếu số mẫu nhỏ?

### Kịch bản B — Stable pool bị scale down

1. Deploy Blue/Green hoặc stable/candidate.
2. Để candidate nhận phần lớn traffic.
3. Scale stable từ 6 replica xuống 1 replica.
4. Mô phỏng candidate error rate tăng.
5. Thử route toàn bộ traffic về stable.
6. Quan sát CPU, latency, queue và database connection.
7. Khôi phục stable capacity trước khi chuyển traffic toàn bộ.
8. Đo thời gian từ lúc phát hiện tới khi service phục hồi.
9. So sánh với RTO mục tiêu.

Câu hỏi: Vì sao route rollback thành công về cấu hình nhưng service vẫn có thể quá tải?

### Kịch bản C — Chỉ số kỹ thuật tốt, business chưa đủ bằng chứng

1. Candidate có 5xx và latency trong ngưỡng.
2. Business success event xuất hiện ít.
3. Control group vẫn đang nhận traffic nhưng chưa đủ sample.
4. Đánh dấu gate WAIT.
5. Kéo dài observation window hoặc dùng synthetic transaction bổ sung.
6. Chỉ promote khi evidence đạt policy.
7. Giữ stable pool trong rollback window.

Câu hỏi: Synthetic test chứng minh được gì và không chứng minh được gì?

### Kịch bản D — Đóng rollback window

1. Candidate đạt 100% traffic.
2. Theo dõi stability window.
3. Chạy data reconciliation và kiểm tra queue/background jobs.
4. Xác nhận session/event/schema tương thích.
5. Đánh giá RTO nếu old pool đã scale down.
6. Ghi owner, evidence và quyết định đóng rollback window.
7. Scale down stable pool theo policy.
8. Xác minh artifact/config cũ vẫn có thể được dựng lại.

### Bảng ghi kết quả

| Bước | Control traffic | Candidate traffic | Stable capacity | Sample đạt? | Rollback RTO đo được | Quyết định |
|---|---:|---:|---:|---|---|---|
| Baseline | 100% | 0% |  |  |  |  |
| Canary 1 |  |  |  |  |  |  |
| Canary 2 |  |  |  |  |  |  |
| Canary 3 |  |  |  |  |  |  |
| Full candidate | 0% | 100% |  |  |  |  |
| Rollback test |  |  |  |  |  |  |
| Window closed | 0% | 100% |  |  |  |  |

### Câu hỏi phân tích

- Control cohort và stable capacity pool khác nhau thế nào?
- Tại sao control group cần đủ mẫu và cơ cấu traffic đại diện?
- Tại sao một tỷ lệ traffic nhỏ không bảo đảm đủ capacity rollback?
- Khi nào nên giữ stable ở 10%, 5% hoặc 0% traffic nhưng vẫn giữ instance warm?
- Làm sao tính sample dự kiến theo request rate và observation duration?
- Metric nào cần phân tích theo tenant, region và route?
- Shared database có thể làm nhiễm control/candidate comparison như thế nào?
- Khi nào được scale down old pool?
- RTO thay đổi thế nào nếu stable đã bị terminate?
- Vì sao business cycle có thể cần cửa sổ quan sát dài hơn health check?
- Nếu control sample đủ nhưng stable capacity không đủ, release có thể promote không?
- Nếu stable capacity đủ nhưng control sample quá nhỏ, có thể kết luận candidate an toàn không?

### Tiêu chí hoàn thành

- Phân biệt control sample và rollback capacity.
- Có minimum sample và observation window cho các metric quan trọng.
- Có traffic assignment ổn định và tránh contamination.
- Có minimum stable capacity theo RTO.
- Có điều kiện promote khác điều kiện scale-down.
- Đã mô phỏng rollback khi stable pool thiếu capacity.
- Đã đo thời gian phục hồi và so với RTO.
- Có kiểm tra schema, event, session và side effect.
- Có release record cho quyết định đóng rollback window.
- Có kế hoạch rebuild old version sau khi scale down.

## 18. Checklist trước khi thu hẹp nhóm đối chứng

- [ ] Xác định control cohort dùng để đo lường.
- [ ] Xác định stable capacity pool dùng để rollback.
- [ ] Hai mục tiêu có threshold riêng.
- [ ] Control cohort được phân bổ ổn định và đại diện.
- [ ] Có minimum sample cho reliability và business metrics.
- [ ] Có observation window phù hợp traffic và business cycle.
- [ ] Không promote chỉ vì hết thời gian nếu sample chưa đủ.
- [ ] Có phân tích theo route, region, tenant hoặc segment quan trọng.
- [ ] Không loại request lỗi khỏi sample nếu không có policy định trước.
- [ ] Đã kiểm tra contamination qua database, cache, event và session.
- [ ] Stable pool còn healthy và có capacity theo RTO.
- [ ] Autoscaler không thể scale stable xuống dưới rollback floor.
- [ ] Artifact, image, package và config stable còn được giữ.
- [ ] Secret reference và IAM permission của stable còn hợp lệ.
- [ ] Database/event/session tương thích trong rollback window.
- [ ] Đã đo scale-up, warm-up, route propagation và rollback duration.
- [ ] Candidate đã qua technical, business và data gates.
- [ ] Stability window và rollback window được định nghĩa riêng.
- [ ] Có owner phê duyệt khi scale down hoặc terminate stable.
- [ ] Release record lưu sample, capacity, RTO và quyết định.
- [ ] Có kế hoạch dựng lại stable sau khi old pool bị xóa.

## 19. Tự đánh giá

Người học hoàn thành bài khi có thể giải thích vì sao nhóm đối chứng cần được giữ đủ lâu để đưa ra kết luận đáng tin cậy và vì sao stable capacity cần được giữ đủ để phục hồi theo RTO. Người học phải phân biệt được quyết định tăng traffic candidate với quyết định scale down phiên bản cũ.

**Sai lầm cần tránh:** coi 0 lỗi ở một sample nhỏ là bằng chứng an toàn; giảm control share mà không tính minimum sample; giữ request control nhưng scale stable về 0 rồi nghĩ có thể rollback tức thời; dùng metric tổng che khuất segment lỗi; coi candidate healthy là điều kiện đủ để xóa stable; và đóng rollback window khi migration, queue hoặc business workflow chưa hoàn tất.

Kết quả cuối cùng là một quy trình progressive delivery cân bằng giữa bằng chứng và khả năng phục hồi: control cohort đủ đại diện để so sánh, stable pool đủ capacity để nhận traffic khi cần, candidate chỉ được promote khi gate đạt và stable chỉ được scale down sau khi rollback window được đóng có chủ đích.

