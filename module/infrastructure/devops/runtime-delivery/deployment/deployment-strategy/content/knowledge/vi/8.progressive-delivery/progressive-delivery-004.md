# Kết hợp phân tích tự động với điểm phê duyệt thủ công

> **Chương:** Phát hành tăng dần  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Phạm vi:** kết hợp phân tích metric tự động với điểm phê duyệt của con người trong progressive delivery; quyết định tăng traffic, giữ rollout, dừng hoặc rollback dựa trên sức khỏe kỹ thuật, SLO, chỉ số nghiệp vụ và bối cảnh vận hành trên Kubernetes hoặc cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò khác nhau của automated analysis và manual approval.
2. Thiết kế điều kiện tự động PASS, FAIL và INCONCLUSIVE cho từng bước tăng traffic.
3. Xác định thời điểm cần người có trách nhiệm xem xét bối cảnh và phê duyệt promotion.
4. Kết hợp metric kỹ thuật, chỉ số nghiệp vụ, chất lượng dữ liệu và trạng thái phụ thuộc.
5. Triển khai điểm pause/phê duyệt với Argo Rollouts hoặc pipeline trên Kubernetes/cloud.
6. Bảo đảm quyết định tăng traffic, dừng và rollback có bằng chứng, người chịu trách nhiệm và lịch sử kiểm toán.

## 2. Vì sao cần kết hợp tự động và phê duyệt thủ công?

**Progressive delivery** đưa phiên bản mới đến người dùng theo từng bước có kiểm soát. Canary có thể bắt đầu ở 1% hoặc 5% traffic, sau đó tăng lên 10%, 25%, 50% và 100% khi các điều kiện an toàn được đáp ứng.

Phân tích tự động có thể đọc metric liên tục, so sánh Stable và Canary, kiểm tra error rate, latency, saturation, queue lag và chỉ số nghiệp vụ. Tuy nhiên, dữ liệu tự động không phải lúc nào cũng phản ánh toàn bộ bối cảnh: có thể đang diễn ra chiến dịch bán hàng, sự cố ở downstream, thời điểm khóa sổ, thay đổi schema chưa hoàn tất hoặc một đợt phát hành khác cùng tác động.

Phê duyệt thủ công giúp người có trách nhiệm cân nhắc các yếu tố đó trước khi mở rộng phạm vi. Ngược lại, con người không thể quan sát mọi request và phát hiện mọi regression nhanh, nhất quán như hệ thống metric được cấu hình tốt.

Hai cơ chế bổ trợ nhau:

- **Automated analysis** trả lời: “Các tín hiệu đo được có đạt ngưỡng đã định không?”
- **Manual approval** trả lời: “Với bằng chứng hiện tại và bối cảnh vận hành, có nên chấp nhận bước rủi ro tiếp theo không?”

Không coi phê duyệt thủ công là cách bỏ qua một gate kỹ thuật đã thất bại. Nếu xuất hiện lỗi bảo mật, mất dữ liệu, sai số tiền hoặc vi phạm SLO nghiêm trọng, phải dừng và điều tra. Người phê duyệt không thể biến dữ liệu FAIL thành PASS bằng quyết định hành chính.

## 3. Phân chia trách nhiệm giữa máy và con người

### 3.1. Automated analysis đảm nhận những gì?

Phân tích tự động phù hợp với điều kiện có thể đo, lặp lại và định nghĩa rõ:

- Canary Pod Ready/Available, restart count, OOM và startup failure.
- HTTP 5xx, timeout, error rate theo version.
- p95/p99 latency so với SLO và Stable baseline.
- CPU, memory, throttling, connection pool và saturation.
- Database query latency, lock, connection, replication lag.
- Queue backlog, consumer lag, retry và dead-letter queue.
- Business metric như thanh toán thành công, đơn hàng hợp lệ hoặc tỷ lệ hoàn tất giao dịch.
- Metric về chất lượng dữ liệu và invariant có thể kiểm tra tự động.

Hệ thống có thể đánh giá mỗi phút, yêu cầu đủ số mẫu, lặp phép đo nhiều lần, và trả trạng thái PASS, FAIL hoặc INCONCLUSIVE. Nó cũng có thể dừng rollout khi đạt điều kiện abort.

### 3.2. Manual approval đảm nhận những gì?

Người phê duyệt xem xét yếu tố khó mã hóa đầy đủ thành metric:

- Thay đổi có ảnh hưởng tới luồng nghiệp vụ quan trọng hoặc nhóm khách hàng đặc biệt không?
- Đang có chiến dịch, peak traffic, sự kiện tài chính hoặc cửa sổ bảo trì nào không?
- Các service phụ thuộc có đang gặp sự cố riêng không?
- Có phát hành khác hoặc migration đang diễn ra có thể gây nhiễu kết quả không?
- Phạm vi người dùng tiếp theo có phù hợp với kế hoạch rollout không?
- Đội trực có đủ năng lực giám sát và xử lý nếu bước tiếp theo thất bại không?
- Rollback còn khả thi về capacity, dữ liệu và contract không?
- Có yêu cầu nghiệp vụ, bảo mật hoặc vận hành cần xác nhận trước khi mở rộng không?

Người phê duyệt cần dựa trên dashboard, kết quả analysis, change record và runbook. Không phê duyệt chỉ vì pipeline đang chờ hoặc lịch phát hành đã đặt trước.

### 3.3. Phân định quyền quyết định

| Quyết định | Tự động hóa phù hợp | Vai trò con người |
|---|---|---|
| Pod có sẵn sàng không? | Readiness/availability checks | Điều tra nếu probe hoặc dependency sai |
| Error rate/latency có đạt không? | Query metric, so sánh baseline và ngưỡng | Xem xét traffic mix và mức độ nghiêm trọng |
| Đủ mẫu chưa? | Kiểm tra request count và cửa sổ quan sát | Kéo dài cửa sổ hoặc bổ sung synthetic test |
| Có lỗi nghiêm trọng không? | Alert/abort theo điều kiện rõ ràng | Kích hoạt incident response |
| Có tăng traffic không? | Đề xuất promotion khi gate PASS | Approve/hold theo bối cảnh |
| Có rollback không? | Tự động abort khi vi phạm hard gate | Điều phối xử lý dữ liệu và phụ thuộc |

Đối với điều kiện dừng khẩn cấp, ưu tiên hành động bảo vệ hệ thống có thể thực hiện ngay. Không đặt manual approval trước thao tác ngăn lỗi lan rộng.

## 4. Kiến trúc một vòng progressive delivery có hai lớp kiểm soát

```text
Build và kiểm thử artifact
          |
          v
Deploy Canary, kiểm tra health
          |
          v
Đặt traffic ở mức nhỏ
          |
          v
Automated analysis
  - metric kỹ thuật
  - SLO / business metric
  - sample size / data quality
          |
          v
       Kết quả?
      /    |      \
    FAIL  INCONCLUSIVE  PASS
     |        |          |
     v        v          v
   Abort   Giữ nguyên   Manual approval
   / dừng  / thu mẫu    + xem xét bối cảnh
                          |
                          v
                      Quyết định?
                     /          \
                   HOLD        APPROVE
                    |             |
                    v             v
                Điều tra      Tăng traffic
                              / bước kế tiếp
                                   |
                                   v
                              Quan sát lại
                                   |
                                   v
                              100% + xác nhận
```

Có thể đặt manual approval sau mỗi mức traffic, hoặc ở những mốc rủi ro cao như 5% → 25%, 25% → 50% và 50% → 100%. Với thay đổi ít rủi ro, một số bước có thể tự động promotion nếu gate đạt. Với thay đổi ảnh hưởng thanh toán, dữ liệu hoặc bảo mật, cần nhiều điểm review hơn.

**Phân biệt hai lớp kiểm soát:**

1. **Automated gate:** điều kiện đo được phải đạt; nếu FAIL, dừng/abort theo chính sách.
2. **Human gate:** người có thẩm quyền xem xét bối cảnh và chấp thuận hoặc giữ rollout.

Nếu analysis INCONCLUSIVE do thiếu dữ liệu, mặc định giữ rollout và thu thêm dữ liệu. Không tự động coi INCONCLUSIVE là PASS để đi tới approval.

## 5. Thiết kế metric và ngưỡng tự động

### 5.1. Chọn metric có liên quan trực tiếp tới rủi ro

Mỗi metric cần có tên, ý nghĩa, nguồn dữ liệu, label phân biệt Stable/Canary, cửa sổ đo, ngưỡng PASS/FAIL, số mẫu tối thiểu, hành động khi không đạt và owner chịu trách nhiệm.

| Nhóm | Metric | Ví dụ gate |
|---|---|---|
| Availability | Pod Ready, restart, HTTP 5xx | Không crash loop; error rate trong ngưỡng |
| Latency | p95/p99 | Không vi phạm SLO và không regression đáng kể |
| Capacity | CPU, memory, throttling, DB connections | Còn headroom cho bước traffic tiếp theo và rollback |
| Dependency | Downstream timeout, retry, circuit breaker | Không làm tăng lỗi ở service phụ thuộc |
| Queue | Consumer lag, retry, DLQ | Backlog không tăng liên tục |
| Business | Payment success, order completion, duplicate | Không vi phạm invariant nghiệp vụ |
| Data | Schema errors, reconciliation mismatch | Không mất/trùng/sai dữ liệu |

### 5.2. So sánh Canary với Stable cùng thời điểm

Chỉ so sánh metric tổng thể trước và sau deploy có thể gây kết luận sai nếu tải, endpoint mix hoặc thời gian trong ngày khác nhau. Nên so sánh hai nhóm trong cùng cửa sổ và theo cùng loại request:

- Canary error rate so với Stable error rate.
- Canary p95/p99 so với Stable trên cùng endpoint hoặc transaction type.
- CPU/memory theo request hoặc throughput, không chỉ tổng mức sử dụng.
- Business outcome theo cohort, tenant hoặc nhóm giao dịch tương đương.

Nếu Canary nhận nhiều request ghi DB còn Stable nhận chủ yếu request đọc, p95 tổng thể Canary cao hơn không nhất thiết do code mới; cần phân tầng dữ liệu để phân tích công bằng.

### 5.3. Phân biệt FAIL và INCONCLUSIVE

- **PASS:** đủ mẫu, query hợp lệ, dữ liệu mới và Stable so sánh được, mọi điều kiện nằm trong ngưỡng.
- **FAIL:** query trả bằng chứng vi phạm ngưỡng hoặc có điều kiện dừng đã định trước.
- **INCONCLUSIVE:** thiếu mẫu, query lỗi, metric không có dữ liệu, telemetry trễ hoặc hai nhóm không thể so sánh tin cậy.

Không có request Canary không phải là error rate bằng 0. Đó là thiếu dữ liệu. Query trả rỗng cần được xử lý rõ ràng để hệ thống không vô tình xem là thành công.

### 5.4. Tránh ngưỡng quá nhạy hoặc quá lỏng

Ngưỡng cần dựa trên baseline, SLO và mức nghiêm trọng. Nếu error rate baseline là 0,1%, đặt ngưỡng 5% có thể quá lỏng. Nếu traffic thấp, một lỗi trên vài request có thể tạo tỷ lệ lớn nhưng chưa đủ kết luận regression. Với lỗi nghiêm trọng như sai số tiền, một trường hợp đã xác nhận có thể phải dừng ngay dù tỷ lệ trung bình rất thấp.

Nên có **hard gate** cho lỗi bảo mật, dữ liệu, giao dịch và **statistical gate** cho error rate, latency, saturation. Hard gate không được làm mờ bởi trung bình hoặc điểm tổng hợp.

## 6. Xây dựng điểm phê duyệt thủ công có trách nhiệm

Một manual gate hữu ích cần trả lời: ai phê duyệt, phê duyệt điều gì, dựa trên bằng chứng nào, có thời hạn không và điều gì xảy ra nếu không ai phản hồi.

### 6.1. Nội dung của approval packet

Trước khi mở rộng traffic, cung cấp gói thông tin:

1. Release ID, commit, image digest và môi trường.
2. Phiên bản Stable/Canary và tỷ trọng traffic hiện tại.
3. Kết quả analysis: PASS/FAIL/INCONCLUSIVE, số mẫu và thời gian quan sát.
4. Dashboard error rate, latency, saturation, dependency và business metric.
5. So sánh với baseline Stable cùng thời điểm.
6. Alert đang mở, sự cố liên quan hoặc thay đổi khác đang diễn ra.
7. Trạng thái schema migration, API/event compatibility và side effect.
8. Capacity Stable khi rollback về 100%, image/config revision đã biết tốt.
9. Mức traffic đề xuất tiếp theo và lý do.
10. Người đề xuất, người phê duyệt, thời hạn và change record.

Approval packet cần liên kết tới dashboard hoặc log có thể truy cập, không chỉ chụp một con số tại một thời điểm.

### 6.2. Quyền và trách nhiệm

- **Release owner:** chuẩn bị kế hoạch, metric và bằng chứng.
- **Service owner:** xác nhận sức khỏe kỹ thuật, contract và rollback.
- **Business owner/product owner:** đánh giá tác động nghiệp vụ và cohort tiếp theo.
- **On-call/SRE:** đánh giá khả năng vận hành, alert, capacity và tình trạng hệ thống.
- **Approver:** chịu trách nhiệm quyết định promotion theo chính sách phát hành.

Một người có thể đảm nhiệm nhiều vai trò ở nhóm nhỏ, nhưng phải ghi rõ ai là người quyết định cuối cùng. Với thay đổi rủi ro cao, có thể yêu cầu hai bên độc lập xác nhận theo quy định tổ chức.

### 6.3. Chính sách khi không có người phê duyệt

Cần định nghĩa manual pause có hết hạn không, khi hết hạn thì giữ nguyên/abort/escalation, ai là approver thay thế, có được promotion tự động ngoài giờ không và điều kiện nào bắt buộc có người phê duyệt.

Mặc định an toàn cho manual gate là **giữ rollout ở trạng thái chờ** khi không có phê duyệt. Không tự động promotion chỉ vì hết thời gian chờ.

## 7. Ví dụ automated analysis với Argo Rollouts

Argo Rollouts hỗ trợ khai báo các bước Canary, phân tích metric qua AnalysisTemplate và tạm dừng rollout để chờ quyết định thủ công.

### 7.1. AnalysisTemplate truy vấn Prometheus

Giả sử Prometheus thu thập metric `http_requests_total` có label `service`, `track` và `code`. Canary được gắn label `track="canary"`. Query và label cần điều chỉnh theo metric thực tế.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: checkout-canary-health
spec:
  args:
    - name: service
  metrics:
    - name: canary-error-rate
      interval: 1m
      count: 5
      successCondition: len(result) > 0 && result[0] <= 0.01
      failureLimit: 2
      inconclusiveLimit: 2
      provider:
        prometheus:
          address: http://prometheus.monitoring.svc:9090
          query: |
            sum(rate(http_requests_total{
              service="{{args.service}}",
              track="canary",
              code=~"5.."
            }[5m]))
            /
            clamp_min(
              sum(rate(http_requests_total{
                service="{{args.service}}",
                track="canary"
              }[5m])),
              1
            )
```

Ý nghĩa minh họa:

- Mỗi phút lấy một kết quả từ cửa sổ metric 5 phút.
- Cần có kết quả truy vấn và error rate không vượt 1% để đạt success condition.
- Cho phép tối đa hai lần đo thất bại trước khi đánh dấu analysis thất bại.
- Kết quả không đủ dữ liệu có thể chuyển sang INCONCLUSIVE theo cấu hình và cách provider trả dữ liệu.

Đây chưa phải ngưỡng production dùng chung. Cần bổ sung minimum request count, điều kiện so sánh với Stable, latency, business metric và hard gate. Query phải trả đúng kiểu dữ liệu mà Analysis provider mong đợi; label phải có thật trong metric.

### 7.2. Rollout với analysis và manual pause

Ví dụ rút gọn giả định đã cấu hình Stable/Canary Service và traffic routing tương thích ingress-nginx. Các phần selector, template Pod và routing đầy đủ phụ thuộc cluster:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: checkout-api
spec:
  replicas: 10
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - containerPort: 8080
  strategy:
    canary:
      stableService: checkout-stable
      canaryService: checkout-canary
      trafficRouting:
        nginx:
          stableIngress: checkout-ingress
      steps:
        - setWeight: 5
        - analysis:
            templates:
              - templateName: checkout-canary-health
            args:
              - name: service
                value: checkout-api
        - pause: {}
        - setWeight: 20
        - analysis:
            templates:
              - templateName: checkout-canary-health
            args:
              - name: service
                value: checkout-api
        - pause: {}
        - setWeight: 50
        - analysis:
            templates:
              - templateName: checkout-canary-health
            args:
              - name: service
                value: checkout-api
        - pause: {}
```

Luồng dự kiến:

1. Rollout đặt 5% traffic tới Canary.
2. AnalysisRun tự động truy vấn metric.
3. Nếu analysis FAIL, rollout chuyển sang trạng thái abort theo hành vi controller.
4. Nếu analysis PASS, rollout dừng tại `pause: {}` để chờ người có thẩm quyền.
5. Người phê duyệt xem dashboard, change record và trạng thái dependency; sau đó mới cho phép promotion.
6. Quy trình lặp lại ở 20% và 50%; bước tiếp theo có thể đưa traffic lên 100% sau khi gate cuối cùng đạt.

`pause: {}` là manual pause không có thời lượng tự kết thúc. Pause có `duration` là chờ theo thời gian, không phải phê duyệt của con người. Cấu hình thực tế cần bổ sung selector, ingress/Gateway routing và AnalysisTemplate phù hợp.

### 7.3. Theo dõi và phê duyệt

Có thể theo dõi rollout và AnalysisRun bằng:

```bash
kubectl argo rollouts get rollout checkout-api --watch
kubectl get analysisruns
kubectl describe rollout checkout-api
```

Sau khi review và được phê duyệt, người có quyền có thể tiếp tục bước pause hiện tại bằng Argo Rollouts CLI:

```bash
kubectl argo rollouts promote checkout-api
```

Lệnh promote cần được thực hiện bởi danh tính có quyền phù hợp. Xác minh hành vi CLI theo phiên bản đang cài đặt và ghi lại ai đã promote, vào thời điểm nào, từ tỷ lệ nào sang bước nào. Không dùng tùy chọn bỏ qua toàn bộ pause nếu chính sách yêu cầu review từng mốc.

Nếu cần dừng rollout:

```bash
kubectl argo rollouts abort checkout-api
```

Abort ngăn tiến trình Canary tiếp tục promotion; sau đó cần xác minh stable traffic, trạng thái workload và dữ liệu. Abort không tự hoàn tác side effect nghiệp vụ hoặc schema migration.

## 8. Tích hợp approval với CI/CD và change management

Không phải đội nào cũng dùng Argo Rollouts. Pipeline CI/CD có thể tạo điểm chờ approval sau khi automated analysis hoàn tất:

```text
Deploy Canary
    |
    v
Run automated analysis
    |
    +-- FAIL ----------> Stop / abort
    |
    +-- INCONCLUSIVE --> Hold / collect more data
    |
    +-- PASS ----------> Publish approval packet
                              |
                              v
                         Manual approval
                          /          \
                      Reject       Approve
                        |             |
                        v             v
                   Hold/rollback   Promote next step
```

Pipeline có thể dùng manual approval task của nền tảng CI/CD, change ticket hoặc quy trình release management. Approval phải gắn với đúng release ID và revision; nếu artifact hoặc cấu hình thay đổi sau khi phê duyệt, approval cũ không còn áp dụng.

### Nội dung audit tối thiểu

Lưu lại release ID, commit, image digest, môi trường, namespace, version, tỷ lệ traffic trước/sau promotion, AnalysisRun ID, metric window, query, dashboard, approver identity, thời điểm, quyết định, lý do và kết quả kiểm tra sau promotion/rollback.

Phân quyền theo least privilege: người xem dashboard không nhất thiết có quyền promote; pipeline service account chỉ có quyền cần thiết; thao tác production phải có audit log. Không chia sẻ token hoặc dùng tài khoản chung cho bước phê duyệt.

## 9. Xử lý trạng thái phân tích và phê duyệt

| Trạng thái analysis | Trạng thái manual gate | Hành động |
|---|---|---|
| PASS | Chưa review | Giữ pause, tạo approval packet |
| PASS | Approved | Promotion sang mức traffic kế tiếp |
| PASS | Rejected | Giữ hoặc abort theo lý do và chính sách |
| INCONCLUSIVE | Bất kỳ | Không promotion; bổ sung mẫu hoặc sửa telemetry |
| FAIL do metric regression | Bất kỳ | Dừng/abort theo hard gate, điều tra |
| FAIL do lỗi query/provider | Bất kỳ | Giữ rollout, sửa analysis |
| PASS nhưng có incident bên ngoài | Chưa review | Approver giữ rollout, đánh giá nhiễu và tác động |
| PASS nhưng Stable thiếu capacity rollback | Chưa review | Không tăng traffic cho tới khi capacity được khắc phục |

Một lỗi trong hệ thống quan sát không đồng nghĩa ứng dụng lỗi, nhưng cũng không phải bằng chứng ứng dụng an toàn. Nếu Prometheus unavailable, query sai hoặc metric không được scrape, giữ rollout và khôi phục khả năng quan sát trước khi promotion.

### 9.1. Không để approval thành nút thắt vô thời hạn

Định nghĩa thời gian phản hồi, approver dự phòng, escalation và hành động khi hết thời hạn. Khi hết thời hạn, giữ nguyên hoặc abort; không mặc định promote. Giới hạn thời gian Canary ở mỗi mức để tránh giữ hai phiên bản quá lâu.

### 9.2. Không để tự động hóa che mất trách nhiệm

Nếu dashboard chỉ hiển thị “Analysis Successful”, người phê duyệt vẫn cần biết query nào được chạy, mẫu có đủ không, metric có đúng label không và hard gate có được kiểm tra không. Trạng thái xanh của pipeline không thay thế trách nhiệm vận hành.

## 10. Xử lý rollback khi đã qua nhiều điểm approval

Khi rollout đã qua một hoặc nhiều approval gate, lỗi có thể xuất hiện ở bất kỳ bước nào. Phải phân biệt:

1. **Dừng promotion:** giữ traffic ở mức hiện tại để điều tra.
2. **Traffic rollback:** đưa weight Canary về 0 hoặc chuyển route về Stable.
3. **Application rollback:** khôi phục image/revision trước.
4. **Feature rollback:** tắt feature flag nếu lỗi chỉ thuộc hành vi được flag kiểm soát.
5. **Data recovery:** sửa, đối soát hoặc bù dữ liệu/side effect đã phát sinh.

Trước khi rollback, kiểm tra Stable có đủ capacity, image/config còn tồn tại, schema/event/cache/API contract còn tương thích, Canary đã ghi dữ liệu hoặc gửi message nào và có request đang chạy cần drain không.

Với Argo Rollouts, abort một Canary không phải lệnh phục hồi database. Nếu metric cho thấy lỗi ứng dụng và Stable vẫn tương thích, có thể abort và đưa traffic về Stable theo cấu hình controller. Nếu lỗi dữ liệu đã lan vào hệ thống chung, cần incident response và data recovery riêng.

Sau rollback phải kiểm tra routing backend, metric theo version, smoke test và business invariant. Chỉ đóng sự cố khi dữ liệu và nghiệp vụ đã được xác minh.

## 11. Các tình huống thực tế

### Tình huống A — Analysis PASS nhưng đang có peak traffic

Canary có error rate và latency tốt. Tuy nhiên, đội vận hành biết trong 10 phút tới hệ thống bước vào peak traffic lớn, Stable đang dùng gần hết capacity và chưa có load test ở tải cao.

- Automated analysis: PASS ở tải hiện tại.
- Manual review: phát hiện rủi ro capacity và thiếu đại diện.
- Quyết định: HOLD, giữ traffic hiện tại hoặc giảm Canary; bổ sung capacity/load test trước khi tăng.

### Tình huống B — Analysis INCONCLUSIVE do thiếu dữ liệu

Canary nhận 1% request nhưng service traffic thấp. Prometheus trả ít mẫu và p99 không ổn định.

- Automated analysis: INCONCLUSIVE.
- Manual review: không thể suy ra an toàn.
- Quyết định: giữ tỷ lệ, tăng thời gian quan sát hoặc chạy synthetic test an toàn; không promotion.

### Tình huống C — Analysis PASS nhưng phát hiện lỗi nghiệp vụ hiếm

Dashboard kỹ thuật tốt nhưng một giao dịch được xác nhận tính sai tiền.

- Statistical gate: có thể vẫn PASS vì tỷ lệ lỗi trung bình thấp.
- Hard business gate: FAIL ngay.
- Quyết định: dừng promotion, khoanh vùng giao dịch, đưa traffic khỏi Canary nếu an toàn và kích hoạt đối soát dữ liệu.

### Tình huống D — Analysis FAIL do Prometheus mất kết nối

Provider không trả dữ liệu, không thể xác định error rate.

- Automated analysis: lỗi provider hoặc INCONCLUSIVE tùy cấu hình.
- Manual review: không có bằng chứng sức khỏe đáng tin.
- Quyết định: giữ rollout, sửa monitoring/provider; không phê duyệt tăng traffic.

## 12. Bài thực hành: xây dựng progressive delivery có approval

**Bối cảnh:** `checkout-api` có Stable v1 và Canary v2. Nhóm triển khai muốn tăng traffic 5% → 20% → 50% → 100%. Hệ thống dùng Prometheus và Argo Rollouts; thanh toán là nghiệp vụ quan trọng.

### Nhiệm vụ

1. Liệt kê metric tự động cho health, error rate, latency, DB, queue và payment success.
2. Xác định hard gate phải abort ngay, ví dụ sai số tiền, dữ liệu trùng hoặc lỗi bảo mật.
3. Đặt cửa sổ quan sát, số mẫu tối thiểu và cách xử lý khi query không có dữ liệu.
4. Viết AnalysisTemplate cho error rate và latency; bổ sung điều kiện đủ mẫu và so sánh với Stable.
5. Tạo Rollout steps: 5%, analysis, manual pause; 20%, analysis, manual pause; 50%, analysis, manual pause.
6. Xác định người phê duyệt từng mốc và nội dung approval packet.
7. Diễn tập ba trường hợp: PASS, INCONCLUSIVE và FAIL.
8. Ghi approver identity, release ID, analysis result và weight trước/sau một lần approval.
9. Mô phỏng rollback sau mốc 20%; xác minh Stable nhận traffic và dữ liệu không lỗi.
10. Đo thời gian từ lúc analysis hoàn tất đến lúc có quyết định và thời gian rollback.

### Ví dụ ma trận quyết định

| Lần | Weight hiện tại | Analysis | Business gate | Manual review | Quyết định |
|---|---:|---|---|---|---|
| 1 | 5% | PASS | PASS | Pending | Chờ phê duyệt |
| 2 | 5% | PASS | PASS | Approved | Tăng lên 20% |
| 3 | 20% | INCONCLUSIVE | Chưa đủ mẫu | Không review promotion | Giữ 20% |
| 4 | 20% | PASS | FAIL: sai số tiền | Bất kỳ | Abort/incident |
| 5 | Sau khắc phục | PASS | PASS | Approved | Tiếp tục theo kế hoạch mới |

Lỗi business nghiêm trọng ở lần 4 phải kích hoạt dừng ngay, không đợi hết cửa sổ hoặc chờ người duyệt.

### Câu hỏi tự kiểm tra

1. **Analysis PASS có tự động đồng nghĩa được promotion không?**  
   *Không nếu quy trình có manual gate. PASS xác nhận điều kiện đo được; người có thẩm quyền còn phải xem bối cảnh và phê duyệt.*

2. **Analysis INCONCLUSIVE có thể được approver chấp nhận để tăng traffic không?**  
   *Mặc định không. Cần bổ sung dữ liệu hoặc sửa hệ thống quan sát trước khi có bằng chứng đáng tin.*

3. **Vì sao không nên cho approver override hard gate về dữ liệu hoặc bảo mật?**  
   *Vì đây là điều kiện bảo vệ hệ thống; phê duyệt không loại bỏ tác động thực tế hoặc trách nhiệm incident response.*

4. **`pause: {}` khác gì pause có duration?**  
   *Pause không duration chờ quyết định thủ công; pause có duration tự tiếp tục sau thời gian chờ, không phải bằng chứng approval.*

5. **Abort Canary có khôi phục các giao dịch v2 đã ghi không?**  
   *Không. Cần đối soát, sửa hoặc compensation dữ liệu/side effect riêng.*

6. **Nếu Prometheus mất kết nối trong lúc rollout thì nên làm gì?**  
   *Giữ rollout ở trạng thái an toàn, sửa khả năng quan sát và chỉ tiếp tục khi có dữ liệu đáng tin.*

## 13. Checklist trước khi bật manual/automatic gates

**Automated analysis**

- [ ] Metric phân biệt Stable và Canary theo đúng version/track.
- [ ] Query có kết quả hợp lệ và xử lý trường hợp không có dữ liệu.
- [ ] Có minimum sample count và cửa sổ quan sát rõ ràng.
- [ ] Có ngưỡng PASS/FAIL/INCONCLUSIVE.
- [ ] Có hard gate cho lỗi bảo mật, dữ liệu và nghiệp vụ nghiêm trọng.
- [ ] Có cảnh báo khi provider/query/telemetry lỗi.
- [ ] Có capacity gate cho Stable khi rollback.

**Manual approval**

- [ ] Approver và người dự phòng được chỉ định.
- [ ] Approval packet có release ID, metric, dashboard và change record.
- [ ] Quy định thời hạn chờ và hành động khi không có người phản hồi.
- [ ] Quyền promote/abort được giới hạn và có audit log.
- [ ] Approval gắn với đúng image digest, cấu hình và revision.
- [ ] Không cho phép phê duyệt bỏ qua hard gate đã thất bại.

**Rollback và kết thúc**

- [ ] Có đường đưa traffic về Stable.
- [ ] Image/config Stable còn sẵn sàng.
- [ ] API/schema/event tương thích trong cửa sổ rollback.
- [ ] Có kế hoạch đối soát dữ liệu và side effect.
- [ ] Đã xác minh routing, smoke test và business metric sau rollback.
- [ ] Sau 100%, tiếp tục theo dõi trước khi thu hồi Stable và kết thúc release.

**Kết luận:** automated analysis cung cấp đánh giá liên tục, nhất quán theo metric; manual approval bổ sung phán đoán về bối cảnh, rủi ro và trách nhiệm. Quy trình tốt yêu cầu analysis PASS và đủ mẫu trước khi đưa ra quyết định promotion, giữ INCONCLUSIVE để thu thêm bằng chứng, và dừng ngay khi hard gate thất bại. Mỗi lần phê duyệt cần gắn với đúng release, người quyết định, bằng chứng và phương án rollback đã kiểm chứng.
