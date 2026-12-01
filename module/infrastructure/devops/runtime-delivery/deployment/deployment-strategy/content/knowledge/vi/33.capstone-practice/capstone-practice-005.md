# Triển khai Canary với nhóm đối chứng, cổng phân tích và dừng tự động

> **Phạm vi bài học:** Thực hành tổng hợp trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài capstone xây dựng một chiến dịch Canary có nhóm đối chứng, nhóm candidate, phép đo định lượng và cơ chế tự dừng. Người học thiết kế cohort ổn định, triển khai hai phiên bản, ghi nhận exposure, so sánh health/business metrics, áp dụng cổng đủ mẫu và đủ thời gian, tự động pause/rollback khi có regression, rồi chứng minh dữ liệu và side effect vẫn nhất quán trên Kubernetes hoặc cloud.

## 1. Bài toán capstone

Một service checkout đang chạy phiên bản stable v1. Nhóm phát triển muốn phát hành v2 có thay đổi ở luồng tạo đơn và truy vấn tồn kho. Release cần được kiểm chứng dưới production traffic nhưng không muốn đưa toàn bộ người dùng sang v2 ngay từ đầu.

Chiến dịch sẽ chia traffic thành hai nhóm:

- **Control group:** tiếp tục chạy v1, làm đường cơ sở để so sánh.
- **Candidate/Treatment group:** chạy v2, nhận một phần traffic được giới hạn.

Release controller quan sát hai nhóm trong cùng khoảng thời gian. Nếu candidate đạt các quality gate và có đủ dữ liệu, controller tăng exposure theo kế hoạch. Nếu phát hiện lỗi nghiêm trọng hoặc regression vượt ngưỡng, controller dừng tăng traffic và đưa candidate về 0% theo policy đã được phê duyệt.

Mục tiêu là chứng minh release mới hoạt động tốt hơn hoặc ít nhất không làm suy giảm các chỉ số bắt buộc, đồng thời có thể dừng và phục hồi an toàn.

~~~text
                   Production requests
                           |
                           v
                Trusted cohort assignment
                           |
                  +--------+--------+
                  |                 |
             Control group      Candidate group
                 95%                 5%
                  |                  |
               Stable v1          Candidate v2
                  |                  |
                  +--------+---------+
                           |
                 Versioned telemetry
                           |
                Analysis + quality gates
                           |
                  +--------+--------+
                  |                 |
                 PASS              FAIL
                  |                 |
             Increase weight    Stop candidate
                  |                 |
              Observe again     Route to stable
                  |                 |
             Promote / hold     Verify recovery
~~~

Các tỷ lệ 95/5 chỉ là ví dụ ban đầu. Tỷ lệ thật cần dựa trên blast radius, lưu lượng, capacity, loại thay đổi và khả năng thu thập đủ sample.

## 2. Phân biệt Canary rollout với A/B testing sản phẩm

Hai nhóm đối chứng và candidate có thể trông giống một thí nghiệm A/B, nhưng mục tiêu chính khác nhau.

| Khía cạnh | Canary deployment | Product A/B test |
| --- | --- | --- |
| Câu hỏi | Bản phát hành mới có an toàn và ổn định không? | Biến thể sản phẩm nào tạo kết quả người dùng tốt hơn? |
| Control | Phiên bản đang ổn định | Trải nghiệm hiện tại |
| Treatment | Phiên bản candidate | Biến thể tính năng/UX |
| Primary signal | Reliability, latency, correctness và business guardrails | Conversion, retention hoặc outcome sản phẩm |
| Thời gian | Theo rollout, bake window và release risk | Theo chu kỳ hành vi và thiết kế thí nghiệm |
| Quyết định | Promote, hold, stop hoặc rollback | Chọn biến thể, tiếp tục thử nghiệm hoặc kết thúc |

Một Canary có thể đo conversion hoặc business success để phát hiện regression, nhưng không tự động là thí nghiệm sản phẩm hợp lệ. Nếu cùng lúc thay code, UX, giá và chính sách, không thể quy kết sự khác biệt chỉ cho phiên bản runtime.

Trong capstone này, chỉ thay đổi release candidate. Control và candidate dùng cùng business policy, cohort eligibility và dữ liệu đầu vào tương đương. Mọi feature flag khác phải giữ nguyên hoặc được ghi nhận như một biến riêng.

## 3. Kết quả cần bàn giao

Khi hoàn thành capstone, nhóm phải có các kết quả có thể kiểm tra:

1. Release hypothesis và phạm vi thay đổi.
2. Sơ đồ control/candidate và cách gán cohort.
3. Artifact/version/config identity của hai nhóm.
4. Danh sách metric, primary outcome và hard guardrail.
5. Kế hoạch minimum observation time và minimum sample size.
6. Bảng phân tích control so với candidate.
7. Release controller có state machine và stop action idempotent.
8. Routing policy có thể xác minh bằng traffic thực tế.
9. Kịch bản rollback, data reconciliation và RTO/RPO.
10. Báo cáo kết quả, exception và quyết định promote/hold/rollback.

Không coi việc pipeline chạy hết các stage là bằng chứng release an toàn. Kết quả phải có telemetry, version coverage, sample count và evidence về side effect.

## 4. Xác định giả thuyết và phạm vi thay đổi

Trước khi triển khai, viết giả thuyết có thể bác bỏ.

Ví dụ:

- Candidate v2 giảm thời gian xử lý checkout.
- Tỷ lệ tạo đơn thành công không giảm quá ngưỡng chấp nhận.
- Duplicate order/payment không tăng.
- p95 latency không tăng vượt guardrail.
- Database connection và inventory service không bị quá tải.
- Candidate không làm thay đổi quyền truy cập hoặc dữ liệu được trả về.

Một release hypothesis tốt xác định:

- Thành phần thay đổi.
- User journey hoặc operation bị ảnh hưởng.
- Chỉ số chính để đánh giá.
- Mức regression tối đa có thể chấp nhận.
- Khoảng quan sát.
- Điều kiện dừng ngay.
- Điều kiện promote.
- Điều kiện cần hold do chưa đủ dữ liệu.

### 4.1. Tách release effect khỏi feature effect

Nếu v2 đồng thời bật một feature mới, không thể biết lỗi đến từ binary, feature behavior hay config. Có thể tắt feature flag trong cả hai nhóm để kiểm tra runtime patch trước; sau đó chạy thí nghiệm feature riêng. Nếu không thể tách, ghi rõ confounder và không đưa ra kết luận vượt quá bằng chứng.

### 4.2. Đặt decision contract trước khi chạy

Viết trước các quyết định:

- PASS: đủ thời gian, đủ sample, không vi phạm guardrail và các metric chính đạt.
- HOLD: chưa đủ sample/time, telemetry thiếu hoặc kết quả chưa rõ.
- STOP: hard guardrail fail, lỗi bảo mật, data corruption hoặc duplicate side effect.
- ROLLBACK: đưa candidate về 0% và xác minh stable nhận request mới.
- PROMOTE: tăng tỷ lệ theo nấc đã duyệt; chỉ bước cuối mới đưa candidate lên 100%.

Không đổi threshold sau khi đã xem kết quả chỉ để biến một lần chạy thất bại thành PASS. Nếu phải thay đổi, tạo decision revision mới và ghi lý do.

## 5. Thiết kế nhóm đối chứng và nhóm candidate

Control và candidate cần được tạo từ cùng một population đủ điều kiện. Chỉ khác nhau ở release version mà bài thử nghiệm muốn đánh giá.

| Thuộc tính | Control | Candidate |
| --- | --- | --- |
| Release | Stable v1 | Candidate v2 |
| Config | Cùng policy/config tương đương | Cùng policy/config tương đương |
| Data contract | Shared compatible contract | Shared compatible contract |
| Traffic source | Cùng nguồn và thời điểm | Cùng nguồn và thời điểm |
| Eligibility | Cùng điều kiện | Cùng điều kiện |
| Observability | Cùng metric/trace schema | Cùng metric/trace schema |
| Side effect policy | Idempotency như nhau | Idempotency như nhau |

### 5.1. Chọn đơn vị gán nhóm

Đơn vị assignment có thể là:

- Request: phù hợp với một số kiểm thử stateless, nhưng cùng user có thể đi vào hai version.
- Session: giữ các request trong một phiên ở cùng nhóm.
- User/account: giữ hành vi của user ổn định giữa nhiều phiên.
- Tenant: phù hợp hệ thống multi-tenant khi cần tránh trộn version trong cùng tenant.
- Region/cell: phù hợp thử nghiệm theo hạ tầng hoặc khu vực.

Chọn đơn vị theo state và hành trình nghiệp vụ. Với checkout có session và nhiều request liên quan, user/account hoặc session ổn định thường phù hợp hơn randomize từng request.

### 5.2. Gán nhóm ổn định

Một cách phổ biến là hash ổn định của assignment key cùng experiment/release ID:

~~~text
bucket = stable_hash(experiment_id + assignment_unit_id) mod 100

if bucket < candidate_percentage:
    cohort = "candidate"
else:
    cohort = "control"
~~~

Cùng assignment unit và cùng experiment ID sẽ nhận cùng cohort trong suốt chiến dịch. Nếu tỷ lệ candidate tăng, chỉ các bucket mới được đưa thêm vào candidate; không tạo assignment ngẫu nhiên mới mỗi request.

Không dùng PII thô làm hash input có thể bị log. Dùng identifier nội bộ được bảo vệ, HMAC hoặc assignment service có kiểm soát. Không dùng dữ liệu nhạy cảm để quyết định cohort.

### 5.3. Tránh client tự chọn candidate

Không tin header do client gửi như X-Release-Cohort. Gateway cần xóa header đầu vào không đáng tin, xác định cohort theo policy và ghi header nội bộ mới. Chỉ routing layer được phép đặt cohort header.

### 5.4. Khi tăng tỷ lệ, giữ cohort đã gán

Nếu một user đã ở candidate, đừng chuyển họ qua lại control/candidate trong cùng experiment trừ khi thiết kế yêu cầu crossover rõ ràng. Cohort assignment thay đổi giữa các request có thể làm sai kết quả và tạo lỗi state compatibility.

## 6. Kiến trúc hệ thống và luồng dữ liệu

Một hệ thống tối thiểu gồm:

- Edge/API Gateway: xác thực request và gán cohort.
- Routing layer: đưa control đến stable, candidate đến candidate.
- Stable pool: chạy v1.
- Candidate pool: chạy v2.
- Shared data services: database, cache, queue và external dependency.
- Telemetry pipeline: metrics, logs, traces và exposure events.
- Analysis job: tính metric theo cohort/version.
- Release controller: quyết định hold/promote/stop/rollback.
- Audit store: lưu quyết định và thao tác điều khiển.

~~~text
Client
  |
  v
API Gateway / Trusted Edge
  |-- authenticate
  |-- remove untrusted cohort header
  |-- stable hash assignment
  |-- record exposure event
  |
  v
Weighted / cohort-aware router
  |                         |
  v                         v
Stable v1                Candidate v2
  |                         |
  +------------+------------+
               |
        Shared data boundary
        DB / Cache / Queue
               |
      Metrics, logs, traces
               |
        Analysis service
               |
       Release controller
               |
     Promote / Hold / Stop
               |
        Routing configuration
~~~

### 6.1. Ghi nhận exposure event

Mỗi lần một assignment unit thực sự được đưa vào nhóm cần có exposure record hoặc event tương đương:

- experiment/release ID;
- cohort;
- assignment unit reference đã pseudonymize;
- assigned version;
- actual serving version;
- timestamp;
- route/region;
- eligibility decision;
- assignment policy revision.

Assignment và actual exposure là hai sự kiện khác nhau. User được gán candidate nhưng request có thể fail trước khi tới candidate. Phân tích phải xác định rõ dùng intention-to-treat (theo assignment) hay per-protocol (theo actual exposure), và không trộn hai denominator.

### 6.2. Không ghi dữ liệu nhạy cảm vào telemetry

Không log access token, payment credential, full PII hoặc raw session secret. Dùng operation reference, pseudonymous cohort key và trace correlation theo retention policy. Không dùng assignment unit ID làm metric label cardinality cao.

## 7. Chọn metric: primary, secondary và guardrail

Không nên chọn hàng chục metric rồi chỉ tìm metric nào trông tốt. Định nghĩa trước metric chính và guardrail.

| Nhóm metric | Ví dụ | Vai trò |
| --- | --- | --- |
| Primary reliability | Tỷ lệ request lỗi, timeout, successful checkout | Quyết định chính về độ an toàn |
| Latency | p50/p95/p99 theo route | Phát hiện regression hiệu năng |
| Business outcome | Order success, payment authorization success | Kiểm tra hành vi nghiệp vụ |
| Data correctness | Duplicate order, inventory mismatch, missing event | Hard safety guardrail |
| Dependency | DB error, connection pool, cache, queue lag | Phát hiện tác động lan truyền |
| Resource | CPU, memory, concurrency, throttling | Capacity và cost |
| Security | Auth failure, policy bypass, suspicious access | Hard safety guardrail |
| Experience | Retry rate, client abandonment | Tác động người dùng |

### 7.1. Primary metric

Chọn một hoặc số ít primary metric có quan hệ trực tiếp với giả thuyết. Ví dụ checkout success rate trên các checkout attempt đủ điều kiện. Xác định denominator rõ: mỗi order intent, mỗi session hay mỗi request.

Không dùng request count làm denominator nếu một checkout có thể tạo nhiều request retry.

### 7.2. Secondary metric

Secondary metrics giải thích nguyên nhân hoặc tác động phụ, như p95 latency, CPU, DB pool wait và cache hit ratio. Không biến secondary metric thành primary sau khi thấy kết quả thuận lợi.

### 7.3. Hard guardrail

Hard guardrail có quyền dừng ngay, không cần chờ statistical significance:

- Duplicate payment/order được xác nhận.
- Data corruption hoặc inventory invariant fail.
- Authentication/authorization bypass.
- Sensitive data exposure.
- Error rate vượt ngưỡng nghiêm trọng.
- Dependency saturation đe dọa toàn service.
- Candidate không thể được quan sát hoặc không xác minh được version.

### 7.4. So sánh trong cùng thời gian

Control và candidate phải được đo trong cùng time window, route mix, region và traffic conditions. Nếu candidate chỉ nhận traffic giờ thấp điểm, so sánh trực tiếp với control giờ cao điểm sẽ gây bias.

## 8. Kế hoạch sample size và observation window

Canary 5% không tự động có đủ dữ liệu. Sample size phụ thuộc traffic, event rate, mức regression muốn phát hiện và đơn vị randomization.

Kế hoạch cần xác định:

- Minimum unique assignment units.
- Minimum business operations.
- Minimum requests cho metric kỹ thuật.
- Minimum observation duration.
- Peak/batch/cron window phải đi qua.
- Mức chênh lệch nhỏ nhất có ý nghĩa vận hành (minimum detectable effect).
- Confidence level/power hoặc quy tắc sequential analysis đã chọn.

### 8.1. Ví dụ sample size

Giả sử baseline checkout error rate là 0,5% và nhóm muốn phát hiện mức tăng lên 1,0%, với kiểm định hai phía alpha 5% và power 80%. Một ước lượng gần đúng cho kiểm định hai tỷ lệ cho thấy cần khoảng vài nghìn quan sát độc lập mỗi nhóm (xấp xỉ 4.700 mỗi nhóm theo giả định đơn giản).

Đây chỉ là ví dụ định hướng. Nếu assignment theo tenant/user nhưng mỗi đơn vị tạo nhiều request, các request trong cùng đơn vị tương quan; không thể coi tất cả request là mẫu độc lập. Cần điều chỉnh theo cluster effect, baseline thực tế và metric distribution bằng công cụ thống kê phù hợp.

### 8.2. Sample size không thay thế thời gian

Một chiến dịch có thể đạt đủ request trong 10 phút nhưng chưa trải qua batch job đêm, peak traffic hoặc chu kỳ retry. Ngược lại, chạy 24 giờ với vài chục request vẫn không đủ bằng chứng.

### 8.3. No-data là INCONCLUSIVE

Nếu candidate không nhận đủ request, telemetry bị mất hoặc metric query lỗi, trạng thái là HOLD/INCONCLUSIVE. Không xem thiếu dữ liệu là zero error hoặc PASS.

### 8.4. Tránh peeking tùy tiện

Nếu liên tục kiểm tra p-value rồi dừng ngay khi thấy thuận lợi, false positive tăng. Dùng một trong các cách:

- Cố định sample size và observation window trước.
- Dùng sequential testing với alpha-spending hoặc stopping boundary được thiết kế.
- Dùng Bayesian decision rule có prior/threshold được định nghĩa trước.

Không thay phương pháp giữa chiến dịch sau khi đã xem kết quả.

## 9. Sample Ratio Mismatch và cohort contamination

Nếu policy gán 5% candidate nhưng actual assignment/exposure chỉ có 1% hoặc 15%, có thể có lỗi assignment hoặc routing.

Kiểm tra Sample Ratio Mismatch (SRM):

- Số assignment dự kiến và thực tế theo cohort.
- Số exposure thực tế theo serving version.
- Tỷ lệ request bị retry/fallback.
- Route/region/device/tenant eligibility.
- Missing exposure events.
- Client/gateway cache hoặc sticky session.
- Header bị ghi đè hoặc assignment policy không đồng nhất.

### 9.1. SRM là tín hiệu phải điều tra

Không chỉ điều chỉnh tỷ lệ trên dashboard cho khớp. Nếu assignment ratio sai, nhóm có thể không còn tương đương; kết quả phân tích mất độ tin cậy. Hold promotion cho đến khi giải thích được nguyên nhân.

### 9.2. Contamination

Contamination xảy ra khi control nhận code/behavior candidate hoặc candidate nhận behavior khác do config drift, shared cache, feature flag hay retry route sai.

Ví dụ user được gán control nhưng retry sau timeout đi vào candidate. Ghi assignment cohort và actual serving version cho mỗi attempt. Quy định rõ analysis theo assignment hay exposure và đo contamination rate.

### 9.3. Không để worker xử lý lẫn nhóm ngoài policy

Nếu background worker chạy v2 trong khi HTTP control vẫn chạy v1, business outcome của control có thể bị ảnh hưởng bởi candidate. Xác định worker version, queue consumer ownership và event schema trong cùng experiment plan.

## 10. Triển khai routing theo cohort trên Kubernetes

Ví dụ dưới đây giả định cluster có Istio, hai Deployment riêng và một Gateway tin cậy gán cohort header. Stable dùng label track: stable; candidate dùng label track: candidate.

DestinationRule khai báo hai subset:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: checkout
  namespace: production
spec:
  host: checkout.production.svc.cluster.local
  subsets:
    - name: stable
      labels:
        track: stable
    - name: candidate
      labels:
        track: candidate
~~~

VirtualService định tuyến request mang header cohort do gateway đặt:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: checkout
  namespace: production
spec:
  hosts:
    - checkout.example.com
  gateways:
    - checkout-gateway
  http:
    - match:
        - headers:
            x-release-cohort:
              exact: candidate
      route:
        - destination:
            host: checkout.production.svc.cluster.local
            subset: candidate
            port:
              number: 8080
    - route:
        - destination:
            host: checkout.production.svc.cluster.local
            subset: stable
            port:
              number: 8080
~~~

### 10.1. Điều kiện bảo mật của header

Gateway phải xóa header X-Release-Cohort do client gửi trước khi tự đặt giá trị nội bộ. Chỉ gateway/service identity được phép tạo header này. Nếu client có thể tự chọn candidate, cohort assignment và kết quả thử nghiệm có thể bị thao túng.

### 10.2. Kubernetes Service không tự chia weight theo version

Service thông thường chọn Pod theo selector. Việc chia cohort ở đây do Istio VirtualService/DestinationRule và gateway assignment thực hiện. Nếu dùng Gateway API, Ingress controller hoặc cloud load balancer khác, cấu hình cần theo đúng implementation.

### 10.3. Xác minh routing thực tế

Không chỉ đọc manifest. Gửi test request cho control/candidate cohort, xác nhận response release metadata và kiểm tra metric actual serving version. Kiểm tra cả retry, timeout và fallback.

## 11. Pipeline triển khai capstone

Một pipeline mẫu:

~~~text
Stage 1: Define experiment/release
  - release ID, hypothesis, cohorts, metric contract
  - thresholds, sample/time plan, stop policy

Stage 2: Build and verify
  - immutable artifact digest
  - SBOM/signature/scan
  - targeted tests and compatibility

Stage 3: Deploy candidate
  - candidate replicas at zero or isolated route
  - config/secrets/readiness/warm-up
  - synthetic smoke test

Stage 4: Start canary
  - assign stable cohort
  - set candidate exposure
  - verify actual routing and sample ratio

Stage 5: Analyze
  - compute metrics by assignment and actual version
  - check SRM, sample, time and guardrails
  - PASS / HOLD / STOP

Stage 6: Control
  - increase candidate percentage
  - or pause / set candidate to zero
  - verify stable recovery

Stage 7: Close
  - final analysis and approval
  - rollback window / retire old version
  - archive evidence
~~~

Các stage có thể chạy song song khi độc lập, nhưng mỗi lần thay routing phải được serialize và ghi release identity.

## 12. Phân tích metric và quyết định promote

Bảng phân tích cần hiển thị control và candidate cạnh nhau.

| Metric | Control | Candidate | Delta | Gate |
| --- | ---: | ---: | ---: | --- |
| Eligible operations | N_c | N_t | — | Minimum sample |
| Checkout success | S_c/N_c | S_t/N_t | Candidate − control | Primary |
| 5xx rate | E_c/R_c | E_t/R_t | Candidate − control | Guardrail |
| p95 latency | L_c | L_t | Candidate / control | Guardrail |
| Duplicate orders | D_c | D_t | Count delta | Hard stop |
| DB pool wait | W_c | W_t | Candidate − control | Dependency |
| Auth failures | A_c | A_t | Candidate − control | Hard stop |

Các số trong bảng là biến cần tính từ dữ liệu thật. Không điền giá trị giả và tuyên bố PASS.

### 12.1. Delta tuyệt đối và tương đối

Với tỷ lệ success, báo cáo cả delta điểm phần trăm và relative change. Ví dụ từ 99,5% xuống 99,0% là giảm 0,5 điểm phần trăm; relative failure rate lại tăng đáng kể. Chỉ dùng một dạng có thể làm mức độ regression khó hiểu.

### 12.2. Confidence interval

Hiển thị confidence interval hoặc credible interval phù hợp với phương pháp đã chọn. Nếu interval còn rộng và chứa cả regression có ý nghĩa vận hành, HOLD thay vì promote.

### 12.3. Phân tích theo segment

Có thể phân tích theo region, route hoặc loại client nếu được định nghĩa trước. Tránh phân tích quá nhiều segment rồi chọn riêng segment tốt nhất sau khi xem dữ liệu. Segment nhỏ cần sample riêng và có thể chỉ mang tính chẩn đoán.

## 13. Ví dụ truy vấn quan sát

Ví dụ PromQL dưới đây giả định ứng dụng phát metric http_requests_total với label release_track và code. Tên metric/label cần điều chỉnh theo hệ thống.

Tỷ lệ lỗi 5xx của candidate:

~~~promql
sum(rate(http_requests_total{release_track="candidate",code=~"5.."}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{release_track="candidate"}[5m])),
  1
)
~~~

Tỷ lệ lỗi 5xx của control:

~~~promql
sum(rate(http_requests_total{release_track="stable",code=~"5.."}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{release_track="stable"}[5m])),
  1
)
~~~

p95 latency theo track:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, release_track) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

### 13.1. Lưu ý với metric rate

Rate trong cửa sổ 5 phút hữu ích để phát hiện sự cố nhanh nhưng có thể nhiễu khi sample thấp. Analysis gate cần aggregate theo observation window và sample count; không promote chỉ từ một datapoint.

### 13.2. Business metrics

Business event nên được ghi bằng operation ID và cohort/version metadata. Tính số operation thành công trên số operation đủ điều kiện, tránh đếm mỗi HTTP retry thành một checkout độc lập.

## 14. Automated analysis gate

Analysis gate nhận input từ telemetry và trả về một quyết định có lý do.

Một kết quả có thể gồm:

~~~json
{
  "release_id": "checkout-v2-2026-11",
  "analysis_window": {
    "start": "2026-11-30T10:00:00Z",
    "end": "2026-11-30T11:00:00Z"
  },
  "cohorts": {
    "control": {
      "assigned_units": 9500,
      "exposed_units": 9420
    },
    "candidate": {
      "assigned_units": 500,
      "exposed_units": 496
    }
  },
  "sample_gate": "PASS",
  "duration_gate": "PASS",
  "srm_gate": "PASS",
  "hard_guardrails": "PASS",
  "primary_metric": "INCONCLUSIVE",
  "decision": "HOLD",
  "reason": "confidence interval still includes unacceptable regression"
}
~~~

Payload chỉ minh họa schema báo cáo, không phải kết quả đo thực tế. Trong ví dụ, dù sample và duration gate đạt, primary metric vẫn chưa đủ chắc chắn nên quyết định là HOLD.

### 14.1. Gate phải phân biệt trạng thái

- PASS: có đủ evidence và tất cả điều kiện đạt.
- HOLD/INCONCLUSIVE: thiếu sample, thời gian, telemetry hoặc kết quả chưa rõ.
- STOP: hard guardrail fail.
- ERROR: analysis service không đọc được dữ liệu hoặc query sai.
- UNKNOWN: không xác định được routing/controller operation đã áp dụng hay chưa.

Không ánh xạ ERROR hoặc UNKNOWN thành PASS.

### 14.2. Không dùng một điểm tổng hợp để che hard failure

Một weighted score tốt không thể bù cho duplicate payment hoặc auth bypass. Hard guardrail luôn có quyền stop độc lập với primary metric.

## 15. Cơ chế tự dừng và state machine

Release controller cần trạng thái rõ ràng để không tăng traffic nhiều lần hoặc bỏ sót lệnh dừng.

| State | Ý nghĩa | Chuyển tiếp |
| --- | --- | --- |
| DRAFT | Kế hoạch chưa được duyệt | APPROVED |
| APPROVED | Scope, threshold và owner đã chốt | DEPLOYING |
| DEPLOYING | Candidate đang được triển khai | VALIDATING |
| VALIDATING | Smoke/readiness/preflight | CANARY hoặc ABORTED |
| CANARY | Candidate đang nhận traffic một phần | ANALYZING |
| ANALYZING | Đang đánh giá metric/sample/time | PROMOTING, HOLD hoặc STOPPING |
| HOLD | Giữ nguyên weight để chờ evidence | ANALYZING hoặc STOPPING |
| PROMOTING | Tăng candidate weight theo nấc | CANARY hoặc COMPLETED |
| STOPPING | Khóa mọi promotion và áp dụng stop policy | ROLLING_BACK |
| ROLLING_BACK | Candidate về 0%, stable nhận traffic | VERIFYING |
| VERIFYING | Xác nhận route, health và business recovery | ABORTED hoặc INCIDENT |
| COMPLETED | Candidate đã promote và rollback window kết thúc | CLOSED |
| ABORTED | Release dừng, stable đang phục vụ | CLOSED |
| INCIDENT | Có sự cố cần xử lý riêng | CLOSED sau reconciliation |

### 15.1. Stop action phải idempotent

Nếu analysis controller gửi stop nhiều lần, kết quả vẫn phải là candidate weight 0 và stable weight 100. Dùng absolute desired weight, release ID, operation ID và concurrency lock. Không dùng lệnh “giảm thêm 10%” có thể bị áp dụng lặp.

### 15.2. Pseudocode điều khiển

~~~text
decision = analyze(release_id, window)

if decision.hard_guardrail == FAIL:
    acquire_release_lock()
    freeze_promotion(release_id)
    set_candidate_weight(0)
    set_stable_weight(100)
    verify_routing_and_health()
    record_stop_reason()
    release_lock()

elif decision.telemetry == ERROR or decision.routing == UNKNOWN:
    freeze_promotion(release_id)
    set_state(HOLD)
    alert_release_owner()

elif decision.sample != PASS or decision.duration != PASS:
    keep_current_weight()
    set_state(HOLD)

elif decision.primary == PASS and decision.all_guardrails == PASS:
    promote_to_next_approved_step()

else:
    set_state(HOLD)
    require_review()
~~~

Đây là pseudocode. Trong triển khai thật, cần xử lý timeout của provider API, eventual consistency, lease expiry, controller restart và thao tác đang ở trạng thái UNKNOWN. Khi routing API timeout, truy vấn actual routing trước khi gửi lệnh tiếp theo.

### 15.3. Monitoring outage

Nếu hệ thống metric/analysis mất khả năng đánh giá, không tăng candidate. Tùy risk policy, giữ weight hiện tại trong thời gian ngắn hoặc tự động đưa candidate về 0 nếu không thể quan sát quá deadline. Không giả định monitoring outage nghĩa là candidate khỏe.

## 16. Rollback và xác minh phục hồi

Khi hard guardrail fail hoặc decision STOP:

1. Khóa release controller để ngăn promotion tiếp.
2. Ghi lại metric, trace, log và routing state trước khi thay đổi.
3. Đặt candidate weight về 0.
4. Đặt stable weight về 100.
5. Đọc lại routing config từ provider/controller.
6. Gửi synthetic request để xác minh actual serving version.
7. Theo dõi error/latency và business success phục hồi.
8. Drain candidate connection và xử lý in-flight request.
9. Pause/stop candidate worker hoặc cron nếu chúng tạo side effect.
10. Reconcile database, queue, payment và event.
11. Giữ candidate artifact/log để điều tra.
12. Ghi RTO và incident decision.

### 16.1. Không xóa candidate ngay

Giữ candidate ở trạng thái không nhận traffic trong thời gian điều tra. Xóa ngay có thể làm mất log, memory dump, deployment metadata hoặc evidence cần cho incident review.

### 16.2. Khi stable không còn là rollback target an toàn

Nếu candidate đã ghi schema/event mà stable không đọc được, hoặc stable có lỗi bảo mật, không route về stable một cách mù quáng. Dùng forward fix, adapter, feature disable hoặc containment. Quyết định rollback phải xét cả data compatibility và security.

### 16.3. RTO/RPO

RTO tính từ lúc stop được kích hoạt đến khi stable thực sự nhận request mới và business flow phục hồi, gồm routing propagation, connection drain, warm-up và verification. RPO xác định mức mất dữ liệu nghiệp vụ chấp nhận được; các write đã commit cần được reconcile thay vì xóa tùy tiện.

## 17. Database, queue và side effect compatibility

Trong Canary, stable và candidate cùng tồn tại. Cả hai phải hiểu được trạng thái dữ liệu chuyển tiếp.

### 17.1. Database

Dùng Expand–Migrate–Contract:

1. Thêm schema tương thích.
2. Deploy stable/candidate có thể đọc schema chuyển tiếp.
3. Backfill có checkpoint.
4. Chuyển behavior theo gate.
5. Xác minh record và query.
6. Chỉ contract sau rollback window.

Không để candidate ghi format mà stable không thể đọc nếu stable vẫn là rollback target.

### 17.2. Queue và event

- Event schema backward-compatible hoặc có version.
- Consumer có inbox/deduplication theo event ID.
- Producer dùng transactional outbox nếu cần atomic publish.
- Worker ownership rõ giữa stable và candidate.
- Retry/replay giữ nguyên operation ID.
- DLQ và backlog được theo dõi riêng theo version.

### 17.3. External side effect

Payment, email, webhook, inventory reservation và cloud provisioning cần idempotency ở từng boundary. Route candidate về 0 không đảo side effect đã commit. Dùng provider reference, operation ID và reconciliation.

### 17.4. Session và cache

Dùng shared store hoặc serialization backward-compatible. Cohort ổn định không loại bỏ nhu cầu tương thích khi request retry, background work hoặc failover chuyển sang stable.

## 18. Kiểm soát bias, privacy và fairness

Một phép so sánh có thể sai dù routing đúng nếu cohort không tương đương.

Kiểm tra:

- Cohort assignment có được tạo trước khi biết kết quả request không?
- Eligibility giống nhau giữa control/candidate?
- Traffic mix, region, route và client type có tương đương?
- Có tenant lớn chiếm gần hết candidate sample không?
- Có sample ratio mismatch?
- Retry/fallback có làm thay đổi actual exposure?
- Có người dùng bị loại khỏi một nhóm vì lỗi candidate?
- Có metric bị thiếu ở một version?

Chỉ thu thập identifier cần thiết cho assignment và analysis. Pseudonymize assignment unit, giới hạn retention và không dùng sensitive attributes để chọn cohort. Nếu có nhóm người dùng bị ảnh hưởng không đồng đều, phân tích theo segment được phê duyệt và bảo đảm sample đủ.

### 18.1. Intention-to-treat và actual exposure

- Intention-to-treat phân tích theo nhóm đã được gán, kể cả khi request không tới đúng version. Nó giữ lợi ích của assignment ban đầu nhưng có thể làm giảm hiệu ứng quan sát.
- Actual exposure phân tích theo version thực sự xử lý request. Nó hữu ích để chẩn đoán routing nhưng có thể bị selection bias nếu lỗi routing không ngẫu nhiên.

Báo cáo cả hai khi cần và giải thích denominator. Không đổi cách phân tích sau khi xem kết quả mà không ghi rõ.

## 19. Bài tập vận hành tự động và failure injection

Capstone cần kiểm tra cả đường thành công lẫn lỗi:

| Failure drill | Cách mô phỏng | Kết quả mong đợi |
| --- | --- | --- |
| Candidate 5xx spike | Tạo lỗi có kiểm soát ở v2 | Hard/threshold stop, candidate về 0 |
| Latency regression | Thêm delay trong candidate | Analysis gate HOLD/STOP theo policy |
| Low sample | Giảm traffic hoặc số assignment unit | HOLD, không promote |
| SRM | Làm mất exposure event ở một cohort | Phát hiện mismatch, HOLD |
| Metrics unavailable | Ngắt analysis source trong lab | Không tăng traffic, alert |
| Routing API timeout | Làm mất response của lệnh weight | Reconcile actual route trước retry |
| Duplicate side effect | Retry cùng operation ID | Stop ngay, chỉ một effect theo contract |
| Candidate data incompatibility | Ghi field mới stable không đọc được | Chặn promote/rollback mù quáng |
| Controller restart | Restart release controller giữa canary | Resume từ durable state, không tăng weight lặp |
| Concurrent release | Hai pipeline cùng xin điều khiển service | Một release giữ lock, release kia chờ |

Failure injection chỉ thực hiện trong sandbox hoặc môi trường đã được phê duyệt. Không tạo payment, xóa dữ liệu hay làm suy giảm production thật để kiểm thử.

### 19.1. Nhiều region và failover

Với mô hình multi-region, cần quyết định cohort được giữ ổn định toàn cầu hay được phân tầng trong từng region. Với thử nghiệm theo region, không đặt toàn bộ candidate ở một region và toàn bộ control ở region khác vì khác biệt network, traffic mix và dependency sẽ làm sai kết luận. Có thể phân bổ control/candidate bên trong từng region rồi phân tích theo region và toàn chiến dịch.

- Giữ experiment ID và assignment policy nhất quán qua failover.
- Ghi region được gán và region thực sự xử lý request.
- Xác định database replication lag, write authority và data residency.
- Kiểm tra quota/capacity ở region nhận traffic khi failover.
- Không promote toàn cầu chỉ từ kết quả tốt của một region nếu các region còn lại có dependency hoặc traffic profile khác.
- Nếu assignment được phân tầng theo region, ghi rõ stratum và denominator cho từng nhóm.

### 19.2. Runbook điều phối chiến dịch

**Trước khi bật Canary:** xác nhận owner/approver, release identity, cohort contract, sample/time plan, hard guardrails, stable rollback target, data compatibility, concurrency lock và quyền của release controller.

**Trong chiến dịch:** theo dõi actual exposure và SRM; kiểm tra candidate/control cùng time window; giữ HOLD khi thiếu sample hoặc telemetry; ghi decision, weight và operation ID mỗi lần thay đổi; dừng ngay khi hard guardrail fail.

**Khi dừng:** khóa promotion, route candidate về 0 theo policy, xác minh request mới vào stable, drain candidate, pause worker nếu cần, đối soát side effect và ghi RTO/RPO.

**Khi promote:** tăng weight theo nấc được duyệt, giữ stable trong rollback window, kiểm tra peak/batch/queue window và chỉ retire stable khi evidence cùng owner approval đầy đủ.

**Khi đóng chiến dịch:** lưu analysis report, routing history, artifact/config identity, exception, reconciliation evidence và quyết định cuối cùng. Thu hồi quyền điều khiển tạm thời và giải phóng resource theo retention policy.

## 20. Bài thực hành tổng hợp: checkout v1 đối chứng với v2 candidate

### Mục tiêu

- Thiết kế cohort assignment ổn định.
- Triển khai stable và candidate song song.
- Ghi exposure và actual serving version.
- Phân tích primary metric, guardrail, sample và observation time.
- Tự động hold/promote/stop.
- Thực hiện rollback và xác minh data compatibility.

### Điều kiện lab

- Kubernetes sandbox có Istio hoặc cloud gateway hỗ trợ cohort-aware routing.
- Hai Deployment/Revision checkout v1 và v2.
- Database/cache/queue sandbox.
- Gateway có thể gán cohort ổn định.
- Metrics, logs và traces có release_track.
- Analysis job có thể truy vấn assignment/exposure data.
- Release controller có thể đặt routing weight.
- Không dùng dữ liệu khách hàng, payment credential hoặc side effect production.

### Thực hành A — Xây dựng decision contract

1. Chọn release ID và commit/artifact digest.
2. Viết hypothesis.
3. Chọn assignment unit (ví dụ checkout session).
4. Chọn primary metric và denominator.
5. Chọn hard guardrails.
6. Xác định sample size, observation window và MDE.
7. Đặt threshold, stop action và rollback target.
8. Lưu contract trước khi bật canary.

### Thực hành B — Deploy stable và candidate

1. Deploy v1 làm control.
2. Deploy v2 làm candidate với traffic 0%.
3. Xác minh artifact/config identity.
4. Chạy readiness, preflight và warm-up.
5. Chạy smoke test qua private route.
6. Xác minh database/event compatibility.
7. Xác nhận telemetry theo version.

### Thực hành C — Assignment và routing

1. Cấu hình trusted gateway xóa cohort header do client gửi.
2. Gán session vào control/candidate bằng stable hash.
3. Ghi assignment và exposure event.
4. Route control đến v1 và candidate đến v2.
5. Gửi test request cùng session nhiều lần.
6. Xác nhận session giữ nguyên cohort.
7. Đo assigned ratio, actual exposure ratio và SRM.

### Thực hành D — Phân tích và promote

1. Bắt đầu ở tỷ lệ candidate nhỏ theo contract.
2. Thu thập primary/secondary/guardrail metrics.
3. Kiểm tra sample, observation time và SRM.
4. Tính delta và confidence interval.
5. Nếu thiếu evidence, giữ weight và đặt state HOLD.
6. Nếu PASS, tăng đến nấc kế tiếp đã phê duyệt.
7. Ghi decision reason và routing operation ID.

### Thực hành E — Automatic stop

1. Bật failure mode tạo 5xx hoặc duplicate side effect trong candidate.
2. Chờ analysis/alert phát hiện hard guardrail.
3. Xác nhận controller khóa promotion.
4. Đặt candidate 0%, stable 100%.
5. Kiểm tra controller gửi stop lặp không làm thay đổi kết quả.
6. Xác minh routing thực tế và business flow.
7. Lưu incident evidence.

### Thực hành F — Rollback và reconciliation

1. Tạo một operation đã commit ở candidate.
2. Làm mất response để tạo retry.
3. Route retry về stable.
4. Xác minh stable đọc được operation record.
5. Kiểm tra payment/order/event side effect count.
6. Reconcile mọi outcome UNKNOWN.
7. Ghi RTO/RPO và quyết định forward fix hay retry release.

## 21. Deliverables và tiêu chí nghiệm thu

| Deliverable | Tiêu chí nghiệm thu |
| --- | --- |
| Release hypothesis | Có thể đo và bác bỏ; xác định phạm vi thay đổi |
| Experiment contract | Cohort, assignment unit, metric, sample/time và threshold rõ |
| Routing config | Control/candidate route đúng; header không bị client giả mạo |
| Artifact record | Digest/version/config revision có thể truy vết |
| Exposure dataset | Phân biệt assignment với actual serving version |
| Analysis report | Có denominator, delta, interval, SRM và decision |
| Release controller | State machine, lock, idempotent stop/promotion |
| Rollback evidence | Candidate 0%, stable 100%, request thực tế được xác minh |
| Data evidence | Schema/event/session/side effect tương thích và reconcile |
| Final decision | PROMOTE/HOLD/ROLLBACK có lý do và owner |

### 21.1. Điều kiện không được bỏ qua

- Không promote nếu sample/time chưa đạt.
- Không promote khi SRM chưa giải thích được.
- Không promote khi telemetry candidate thiếu.
- Dừng ngay khi hard guardrail fail.
- Không coi lỗi analysis hoặc routing UNKNOWN là PASS.
- Không rollback về stable nếu stable không còn an toàn hoặc không tương thích dữ liệu.
- Không retire stable trước khi rollback window kết thúc và owner phê duyệt.

## 22. Mẫu báo cáo kết quả

~~~text
Release:
  release_id:
  stable_version:
  candidate_version:
  artifact_digest:
  config_revision:

Assignment:
  unit:
  control_assigned:
  candidate_assigned:
  control_exposed:
  candidate_exposed:
  sample_ratio_status:

Analysis:
  observation_start:
  observation_end:
  primary_metric:
  control_value:
  candidate_value:
  delta:
  confidence_interval:
  minimum_sample_gate:
  duration_gate:
  hard_guardrails:

Decision:
  state:
  action:
  reason:
  routing_operation_id:
  actual_candidate_weight:
  actual_stable_weight:
  owner:
  approval_reference:

Recovery:
  rollback_verified:
  rto:
  data_reconciliation:
  side_effect_reconciliation:
  rollback_window_end:
~~~

Báo cáo cần điền từ dữ liệu thật. Nếu một trường chưa đo được, ghi UNKNOWN hoặc NOT_MEASURED; không tự suy đoán.

## 23. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Randomize từng request khi workflow cần session ổn định | Một user đi qua hai version | Assignment theo session/user/tenant phù hợp |
| Client tự gửi cohort header | Có thể thao túng nhóm và routing | Gateway xóa header và tự gán |
| Chỉ đếm request, không đếm business operation | Retry làm denominator sai | Chọn unit và denominator theo nghiệp vụ |
| Không ghi actual serving version | Assignment khác với version thực tế | Exposure event và release metadata |
| Coi thiếu metric là 0 error | False PASS | UNKNOWN/INCONCLUSIVE và HOLD |
| Promote trước khi đủ sample | Không phát hiện regression hiếm | Sample/time gate |
| Xem p-value liên tục không có stopping rule | Tăng false positive | Fixed horizon hoặc sequential method |
| SRM nhưng vẫn promote | Cohort có thể bị lệch | Điều tra assignment/routing trước |
| Aggregate metrics che lỗi candidate | Stable traffic áp đảo dashboard | Tách metric theo cohort/version |
| Chọn nhiều primary metric sau khi xem kết quả | P-hacking và kết luận thiếu tin cậy | Pre-register decision contract |
| Hai release controller cùng đổi weight | Routing bị ghi đè | Lock, lease và operation ID |
| Stop action không idempotent | Retry lệnh làm routing sai | Set absolute weights |
| Rollback route nhưng worker vẫn chạy | Side effect tiếp tục | Pause/drain queue, cron và worker |
| Không kiểm tra data compatibility | Stable không đọc được state candidate | Expand–Migrate–Contract và cross-version test |
| Retire stable ngay sau promote | Mất đường failback | Giữ rollback window theo RTO/risk |
| Dùng metric label có user ID | Cardinality và privacy risk | Pseudonymized event/log, metric label giới hạn |

## 24. Tự kiểm tra kiến thức

1. Canary deployment khác product A/B testing ở mục tiêu nào?
2. Vì sao control và candidate cần cùng eligibility, time window và request mix?
3. Chọn assignment unit theo nguyên tắc nào?
4. Vì sao stable hash giúp giữ cohort nhất quán?
5. Tại sao gateway phải xóa cohort header do client gửi?
6. Phân biệt assignment với actual exposure.
7. Primary metric và hard guardrail khác nhau thế nào?
8. Vì sao minimum observation time không thay thế minimum sample size?
9. Sample Ratio Mismatch báo hiệu vấn đề gì?
10. Khi nào kết quả phải là HOLD/INCONCLUSIVE?
11. Vì sao không được promote chỉ dựa trên aggregate error rate?
12. State machine cần xử lý những trạng thái nào khi analysis/routing không xác định?
13. Vì sao stop action phải idempotent?
14. Nếu candidate đã ghi dữ liệu mà stable không đọc được, có nên route về stable không?
15. RTO/RPO được đo thế nào trong rollback Canary?
16. Vì sao worker/queue consumer phải nằm trong release plan?
17. Khi nào được retire stable?
18. Những evidence nào cần có để nghiệm thu capstone?

**Gợi ý đối chiếu:** (1) Canary kiểm tra an toàn bản phát hành, A/B test so sánh trải nghiệm/biến thể; (2) giảm bias và bảo đảm so sánh cùng điều kiện; (3) theo state, session và business journey; (4) cùng unit nhận cùng nhóm qua retry/request; (5) ngăn client chọn nhóm; (6) assignment là nhóm được chỉ định, exposure là version thực sự xử lý; (7) primary đánh giá giả thuyết, hard guardrail dừng ngay khi nguy hiểm; (8) một đảm bảo đủ chu kỳ thời gian, một đảm bảo đủ bằng chứng; (9) tỷ lệ nhóm thực tế khác phân bổ kỳ vọng; (10) thiếu sample/time/telemetry hoặc interval chưa loại trừ regression không chấp nhận; (11) stable có thể che lỗi candidate; (12) HOLD, STOPPING, ROLLING_BACK, VERIFYING và UNKNOWN/ERROR; (13) retry controller không làm weight thay đổi ngoài ý muốn; (14) không rollback mù quáng, cần forward fix/adapter hoặc containment; (15) đo detect, stop, route, drain, verify và reconcile; (16) worker có side effect ngoài HTTP routing; (17) hết rollback window, đủ evidence, dữ liệu/queue đã reconcile và owner approval; (18) hypothesis, contract, routing, digest, exposure, analysis, controller, rollback và data evidence.

---

**Nguyên tắc vận hành:** một Canary có nhóm đối chứng chỉ đáng tin khi assignment ổn định, exposure được ghi nhận, metric có denominator rõ và quyết định được định nghĩa trước. Controller chỉ tăng traffic khi đủ sample/time và tất cả gate đạt; dừng ngay khi hard guardrail fail; khi telemetry hoặc routing không rõ thì giữ an toàn và reconcile. Chỉ kết thúc chiến dịch khi stable/candidate, dữ liệu, worker và side effect đều có trạng thái được xác minh.
