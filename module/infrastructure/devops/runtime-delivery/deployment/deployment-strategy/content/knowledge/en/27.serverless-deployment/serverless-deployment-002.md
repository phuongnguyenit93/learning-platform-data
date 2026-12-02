# Triển khai tăng dần theo khả năng chia lưu lượng của nhà cung cấp

> **Phạm vi bài học:** Triển khai Serverless trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn phát hành phiên bản mới bằng khả năng chia lưu lượng do nền tảng serverless cung cấp, theo dõi candidate với một phần traffic, tăng tỷ lệ theo quality gate và quay về phiên bản ổn định khi cần. Các ví dụ bao gồm Cloud Run revision traffic splitting, AWS Lambda weighted alias/CodeDeploy, API Gateway canary và Azure Functions/App Service deployment slots ở các hosting plan hỗ trợ.

## 1. Triển khai tăng dần trong môi trường Serverless là gì?

Serverless platform quản lý phần lớn hạ tầng chạy ứng dụng như máy chủ, instance lifecycle hoặc capacity. Thay vì tự thay từng VM hay Pod, đội phát triển thường phát hành một revision/version mới rồi dùng routing capability của provider để quyết định request nào đến bản cũ và request nào đến bản mới.

Ví dụ một service checkout đang chạy revision v1. Bản v2 được deploy trước nhưng chưa nhận production traffic. Sau khi kiểm tra, nền tảng chuyển 5% request sang v2 và giữ 95% ở v1. Nếu metric đạt gate, tỷ lệ được tăng dần; nếu có lỗi, traffic quay về v1.

~~~text
                 Production requests
                         |
                         v
                Provider routing layer
                         |
                +--------+--------+
                |                 |
             Stable v1         Candidate v2
                |                 |
              95%                 5%
                |                 |
                +--------+--------+
                         |
                  Metrics / traces
                         |
                Error, latency, cost,
                concurrency, business SLI
                         |
                  Promote / Hold /
                   Roll back
~~~

Triển khai tăng dần giảm phạm vi ảnh hưởng ban đầu và cho phép quan sát bản mới dưới traffic thật. Cách làm này hữu ích khi provider hỗ trợ chia traffic giữa revision/version hoặc khi API gateway/edge layer có thể định tuyến theo tỷ lệ.

Không phải mọi dịch vụ serverless đều có cùng cơ chế. Một số nền tảng hỗ trợ weighted routing trực tiếp; một số chỉ có deployment slot/swap; một số cần API Gateway, load balancer hoặc feature flag để tạo traffic split. Hãy xác minh khả năng của đúng service, region và hosting plan trước khi thiết kế release.

## 2. Phân biệt các khái niệm version, revision, alias, slot và traffic split

Tên gọi khác nhau giữa nhà cung cấp, nhưng các khái niệm thường có vai trò tương tự:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Artifact | Gói code/image bất biến được build | Container image digest, function package |
| Version/revision | Bản triển khai cụ thể của artifact và cấu hình runtime | Lambda published version, Cloud Run revision |
| Alias | Tên ổn định trỏ đến version hoặc một cấu hình routing | Lambda alias \`live\` |
| Deployment slot | Môi trường triển khai song song để warm/test/swap | Azure App Service staging slot |
| Traffic split | Tỷ lệ request được định tuyến tới từng version/revision | v1 95%, v2 5% |
| Canary | Bản candidate nhận phần traffic nhỏ để đánh giá | 5% traffic đến v2 |
| Promotion | Tăng tỷ lệ hoặc chuyển toàn bộ traffic sang candidate | 5% → 25% → 100% |
| Rollback | Đưa traffic hoặc alias về bản ổn định | v2 0%, v1 100% |

Một alias không nhất thiết là một version riêng; nó là tên tham chiếu và có thể mang cấu hình weighted routing. Một slot không phải lúc nào cũng hỗ trợ chia tỷ lệ tùy ý. Một revision có thể tồn tại nhưng không nhận production traffic.

### 2.1. Traffic split khác với scale

Tăng tỷ lệ traffic đến v2 không nhất thiết tăng tổng capacity. Provider có thể tự scale candidate theo số request/concurrency, nhưng giới hạn max instances, concurrency, quota và cold start vẫn ảnh hưởng khả năng đáp ứng.

### 2.2. Traffic split khác với feature flag

Traffic split chọn version hoặc revision đích. Feature flag chọn hành vi bên trong ứng dụng, có thể theo user, tenant hoặc request. Có thể dùng cả hai: route 5% traffic đến v2 và chỉ bật tính năng mới cho một cohort nhỏ trong v2. Cần ghi nhận rõ hai lớp để tránh nhầm nguyên nhân khi metric thay đổi.

## 3. Khi nào nên dùng provider-managed traffic splitting?

Phù hợp khi:

- Provider hỗ trợ routing giữa nhiều version/revision.
- Muốn quan sát candidate dưới production traffic có giới hạn.
- Có metric/alert đủ để so sánh candidate và stable.
- Phiên bản cũ có thể tiếp tục chạy trong giai đoạn chuyển tiếp.
- Schema, event, cache và external dependency tương thích với mixed-version.
- Rollback có thể thực hiện bằng thay đổi routing nhanh.
- Traffic đủ để thu thập sample có ý nghĩa trong observation window.

Cần cân nhắc phương án khác khi:

- Provider không hỗ trợ traffic split cho runtime/plan đang dùng.
- Ứng dụng cần session affinity hoặc stateful connection mà routing layer không giữ được.
- Candidate không thể dùng chung database/event contract với stable.
- Side effect không thể giới hạn hoặc đối soát.
- Traffic quá thấp để đánh giá candidate trong thời gian chấp nhận được.
- Release cần thay đổi hạ tầng hoặc dữ liệu không tương thích đồng thời.

Trong các trường hợp đó, có thể dùng gateway routing, versioned endpoint, feature flag, shadow traffic an toàn hoặc một maintenance window có kế hoạch.

## 4. Khác biệt giữa các nhà cung cấp

Khả năng và thuật ngữ thay đổi theo sản phẩm. Bảng sau là bản đồ khái niệm, không phải cam kết rằng mọi hosting plan đều hỗ trợ mọi tính năng.

| Nền tảng | Cơ chế thường dùng | Cách chuyển traffic |
| --- | --- | --- |
| Google Cloud Run | Revision traffic splitting và revision tags | Đặt tỷ lệ phần trăm cho từng revision; tag có URL riêng để kiểm thử |
| AWS Lambda | Published versions, weighted alias routing | Alias trỏ đến version chính và có thể phân bổ weight cho version phụ |
| AWS Lambda + CodeDeploy | Canary/linear deployment configuration, alarms và hooks | Tự động tăng weight theo lịch và rollback khi alarm kích hoạt |
| Amazon API Gateway | Stage canary settings | Chia một tỷ lệ request của stage sang deployment canary |
| Azure Functions / App Service | Deployment slots và slot swap; một số cấu hình hỗ trợ traffic routing percentage | Warm slot, swap hoặc route theo tỷ lệ tùy hosting plan/tính năng |
| Provider không có split trực tiếp | API Gateway, load balancer, edge routing hoặc feature flag | Tạo routing layer riêng và quản lý release gate ở đó |

### 4.1. Google Cloud Run

Cloud Run triển khai service thành các revision. Có thể chia traffic giữa các revision bằng tỷ lệ phần trăm và gắn tag để truy cập revision qua URL riêng khi kiểm thử. Tagged revision hữu ích cho smoke test trước khi chuyển production traffic.

Ví dụ:

~~~bash
gcloud run services update-traffic checkout \
  --to-revisions checkout-00041=95,checkout-00042=5 \
  --region=asia-southeast1
~~~

Tên revision và region chỉ là ví dụ. Kiểm tra revision hiện có trước khi chạy lệnh. Traffic percentage là mục tiêu routing; số request thực tế trong cửa sổ ngắn có thể lệch do traffic thấp và phân phối request.

### 4.2. AWS Lambda weighted alias

Lambda có published versions và alias. Alias có thể trỏ đến một version chính và cấu hình weight cho một version bổ sung. Đây là cơ chế routing theo invocation tại alias.

Ví dụ đặt version 42 làm primary và phân bổ 10% weight cho version 41:

~~~bash
aws lambda update-alias \
  --function-name checkout \
  --name live \
  --function-version 42 \
  --routing-config '{"AdditionalVersionWeights":{"41":0.1}}'
~~~

Trong ví dụ, alias \`live\` phân phối phần lớn invocation đến version 42 và một phần đến version 41 theo weight đã cấu hình. Dùng published version thay vì \`$LATEST\` để release có thể tái lập. Kiểm tra event source, concurrency, environment và các cấu hình gắn với version trước khi chuyển alias.

### 4.3. AWS Lambda với CodeDeploy

CodeDeploy có thể điều phối deployment theo kiểu canary hoặc linear, tích hợp CloudWatch alarms và lifecycle hooks. Ví dụ deployment configuration có thể chuyển một tỷ lệ nhỏ trước, chờ một khoảng thời gian rồi chuyển phần còn lại.

Tên cấu hình ví dụ:

~~~text
CodeDeployDefault.LambdaCanary10Percent5Minutes
CodeDeployDefault.LambdaLinear10PercentEvery1Minute
CodeDeployDefault.LambdaAllAtOnce
~~~

Chọn canary/linear theo lưu lượng, thời gian phát hiện lỗi và risk tolerance. Alarm cần có denominator/sample hợp lý; một metric không có request vẫn có thể thiếu bằng chứng thay vì được coi là PASS. Lifecycle hook nên có timeout và hành vi fail rõ ràng.

### 4.4. Amazon API Gateway canary

API Gateway có thể chia một phần traffic của stage sang deployment canary. Cơ chế này nằm ở lớp API Gateway, có thể khác với weighted alias của Lambda phía sau.

Nếu API Gateway canary route đến Lambda alias đã weighted, có thể có hai lớp phân phối. Khi đó tỷ lệ cuối cùng không đơn giản bằng một con số duy nhất. Thiết kế release cần vẽ rõ từng lớp routing và đo version thực sự xử lý request.

### 4.5. Azure Functions và deployment slots

Trên hosting plan hỗ trợ deployment slots, có thể triển khai bản mới vào staging slot, warm-up và kiểm tra trước khi swap với production. App Service cũng có cơ chế traffic routing percentage trong những cấu hình được hỗ trợ. Khả năng cụ thể phụ thuộc loại dịch vụ, hosting plan và cấu hình nền tảng; không giả định mọi Functions plan đều có cùng slot/routing behavior.

Slot settings có thể được đánh dấu là sticky theo slot, phù hợp cho một số app settings/connection strings khác nhau giữa staging và production. Trước khi swap, kiểm tra cấu hình nào đi theo slot và cấu hình nào đi cùng nội dung ứng dụng. Swap không tự chứng minh schema hoặc dữ liệu tương thích.

## 5. Quy trình release tăng dần tổng quát

Một quy trình an toàn thường gồm các bước:

1. Build artifact bất biến từ commit đã khóa.
2. Scan/test và lưu digest/provenance.
3. Tạo version/revision/slot mới.
4. Gắn config/secret revision phù hợp.
5. Chạy preflight, warm-up và smoke test không qua production traffic.
6. Bắt đầu traffic split nhỏ hoặc bật candidate ở tỷ lệ thấp.
7. Quan sát candidate và stable theo version, region, route.
8. Giữ tỷ lệ nếu chưa đủ time/sample.
9. Tăng traffic khi mọi quality gate đạt.
10. Chuyển 100% traffic và giữ bản cũ trong rollback window.
11. Chỉ retire version cũ sau khi xác nhận dữ liệu, side effect và rollback window.

~~~text
Build + scan
     |
     v
Deploy candidate (0% production traffic)
     |
     v
Warm-up / smoke / compatibility
     |
     v
Canary 1-5%
     |
     v
Observe health + business guardrails
     |
  +--+-------------------+
  |                      |
Fail / inconclusive     All gates pass
  |                      |
  v                      v
Hold / rollback       Increase weight
                         |
                         v
                    10% -> 25% -> 50%
                         |
                         v
                      100%
                         |
                         v
                Observe rollback window
                         |
                         v
                    Retire stable
~~~

Tỷ lệ và số bước phải dựa trên risk class và traffic. Không có một lịch ramp phù hợp cho mọi service.

## 6. Chuẩn bị candidate trước khi nhận traffic

Candidate phải được triển khai và kiểm tra trước khi routing layer gửi request production.

Checklist:

- Artifact digest/version đúng release.
- Runtime, memory/CPU/concurrency và timeout đúng.
- Environment variables, config và secret reference hợp lệ.
- IAM/service identity có quyền tối thiểu cần thiết.
- Network, VPC connector, DNS và TLS hoạt động.
- Database schema và event contract tương thích.
- Health/readiness hoặc platform startup check đạt.
- Cache/model/connection pool warm-up hoàn tất nếu cần.
- Logs, metrics và traces có release/version metadata.
- Synthetic test không gây side effect thật đã PASS.

Với function runtime, cold start có thể làm request đầu tiên chậm. Với managed container serverless, revision mới có thể cần scale instance đầu tiên. Đừng chỉ kiểm tra một invocation khi runtime đã warm nếu production sẽ có cold start thường xuyên.

### 6.1. Warm-up không phải lúc nào cũng được provider thực hiện

Một số nền tảng hỗ trợ minimum/provisioned instances hoặc startup probes; một số cần synthetic invocation hoặc warm-up route. Cần hiểu chi phí và semantics của cơ chế đó. Không giả định việc deploy revision đồng nghĩa mọi instance đã được khởi tạo.

### 6.2. Tránh warm-up side effect

Warm-up nên dùng request đọc, test tenant hoặc dependency sandbox. Không tạo payment, đơn hàng, email, webhook hay event production thật nếu không có quy trình idempotent và cleanup/compensation.

## 7. Chọn traffic weight và observation window

Traffic weight xác định phần request được định tuyến đến candidate. Tỷ lệ nhỏ giúp giảm blast radius, nhưng cũng làm sample candidate tích lũy chậm.

Ví dụ service nhận 20.000 request mỗi giờ:

| Candidate weight | Request kỳ vọng mỗi giờ |
| ---: | ---: |
| 1% | 200 |
| 5% | 1.000 |
| 10% | 2.000 |
| 25% | 5.000 |
| 50% | 10.000 |

Đây là kỳ vọng trung bình, không phải bảo đảm số request chính xác. Nếu traffic thay đổi theo giờ, region hoặc route, số sample thực tế sẽ khác.

### 7.1. Chọn tỷ lệ theo blast radius

- Thay đổi ít rủi ro, dễ rollback: có thể bắt đầu ở tỷ lệ cao hơn theo policy.
- Thay đổi payment/auth/data path: bắt đầu nhỏ và đặt guardrail nghiêm ngặt.
- Traffic thấp: cần window dài hơn hoặc synthetic/load testing bổ sung.
- Candidate cần capacity khởi động: bảo đảm concurrency/instance limit đủ trước khi tăng weight.
- Release đa region: có thể triển khai từng region trước khi tăng toàn cầu.

### 7.2. Thời gian và số mẫu là hai điều kiện riêng

Cần có cả:

- Minimum observation time để bao phủ warm-up, peak window, batch/cron và chu kỳ nghiệp vụ liên quan.
- Minimum sample size theo đơn vị phù hợp: invocation/request cho error/latency; user/order/tenant cho business experiment nếu đó là đơn vị phân tích.

Không promote chỉ vì đã chờ 10 phút nếu candidate mới nhận 12 request. Cũng không promote chỉ vì đã có hàng chục nghìn request nếu chưa đi qua giờ cao điểm cần kiểm tra.

### 7.3. Tỷ lệ không phải bảo đảm cohort ổn định

Weighted routing có thể phân phối theo request/invocation. Cùng một user có thể đi qua nhiều version ở các request khác nhau trừ khi provider hoặc routing layer hỗ trợ affinity. Nếu workflow cần session affinity, kiểm tra semantics của nền tảng hoặc dùng stable assignment key ở gateway/feature flag.

## 8. Quality gate: quyết định tăng, giữ hay giảm traffic

Gate phải được xác định trước khi phát hành. Ví dụ cho checkout:

| Chỉ số | So sánh | Hành động |
| --- | --- | --- |
| 5xx/error ratio | Candidate so với stable và baseline | Dừng tăng hoặc rollback khi vượt ngưỡng |
| p95/p99 latency | Candidate so với stable cùng thời điểm | Giữ tỷ lệ nếu regression |
| Throttle/concurrency | Candidate và account quota | Không tăng nếu gần giới hạn |
| Cold start/startup failure | Theo version/revision | Điều tra warm-up/runtime |
| Memory/CPU hoặc instance saturation | Theo candidate | Tăng capacity hoặc giảm traffic |
| Database error/connection pool | Theo version | Dừng nếu dependency bị ảnh hưởng |
| Queue lag/retry/DLQ | Theo consumer version | Hold/rollback khi vượt SLA |
| Business success/failure | Theo route/cohort | Critical guardrail có quyền stop |
| Cost per request/invocation | Candidate so với stable | Đánh giá tác động chi phí |

### 8.1. Dùng denominator

Một error ratio 0% trên 5 request không có cùng độ tin cậy với 0% trên 50.000 request. Dashboard nên hiển thị số lỗi và tổng request, không chỉ tỷ lệ.

### 8.2. Low traffic và inconclusive

Nếu candidate chưa đủ mẫu, trạng thái đúng là hold/inconclusive. Không tự coi no-data là zero error. Có thể giữ weight hiện tại, tăng observation window, dùng synthetic test hoặc chọn cohort/route đủ đại diện.

### 8.3. Safety stop không cần chờ đủ mẫu

Nếu có payment duplicate, data corruption, authorization bypass hoặc lỗi bảo mật, dừng candidate ngay theo incident policy. Không chờ observation window hay statistical significance.

## 9. Quan sát đúng version ở mọi signal

Traffic split chỉ hữu ích nếu có thể biết request nào được xử lý bởi version nào.

Nên gắn metadata:

- service name;
- application version hoặc revision;
- release ID và artifact digest reference;
- environment và region;
- function alias/slot/revision nếu có;
- route/operation;
- experiment/feature variant khi phù hợp.

Theo dõi:

- request/invocation count theo version;
- error/throttle/timeout;
- p50/p95/p99 latency;
- cold start và startup duration;
- concurrency, instance count, max instance/limit;
- dependency errors và connection pool;
- business outcomes;
- queue backlog/retry;
- cost theo invocation/CPU/memory.

Không đưa request ID, user ID, session ID hoặc trace ID thành metric label có cardinality cao. Giữ correlation ID trong log/trace theo policy. Với provider-managed routing, xác minh telemetry phản ánh version thực sự xử lý request chứ không chỉ stage/alias đã nhận request.

## 10. Database, event và state compatibility

Trong giai đoạn weighted rollout, v1 và v2 cùng hoạt động. Chúng có thể đọc/ghi cùng database, cache, object store hoặc queue. Vì vậy, traffic rollback không tự khôi phục trạng thái dữ liệu.

### 10.1. Database schema

Dùng Expand–Migrate–Contract:

1. Thêm cột/bảng/field mới theo hướng backward-compatible.
2. Deploy code có thể đọc cả format cũ và mới.
3. Backfill/dual-write có kiểm soát nếu cần.
4. Chuyển traffic và xác minh dữ liệu.
5. Chỉ xóa field cũ sau khi hết rollback window.

Không triển khai migration phá vỡ v1 trước khi v1 không còn nhận traffic và không còn là rollback target.

### 10.2. Event và queue

Producer v2 có thể phát event schema mới trong khi consumer v1 vẫn chạy. Giữ event backward-compatible hoặc version hóa schema. Kiểm tra DLQ, retry và replay trước khi rollback consumer.

### 10.3. Session và cache

Nếu request của cùng user có thể đi qua nhiều version, session/cache format phải tương thích. Không lưu state local chỉ có candidate hiểu nếu request kế tiếp có thể đến stable. Dùng shared store hoặc sticky routing khi có lý do rõ và provider hỗ trợ.

### 10.4. External side effect

Một invocation v2 có thể đã capture payment hoặc gửi webhook trước khi rollback. Rollback chỉ ngừng request mới đến v2; nó không thu hồi side effect đã xảy ra. Dùng idempotency key và reconciliation để tránh duplicate khi retry.

## 11. Cold start, concurrency và capacity khi chia traffic

Serverless tự scale không có nghĩa candidate luôn có capacity tức thì.

### 11.1. Cold start

Cold start có thể đến từ runtime initialization, dependency load, VPC/network setup, image pull hoặc scale từ zero. Candidate mới có thể có latency cao hơn stable dù code path tương tự.

Quan sát cold start riêng, warm-up có kiểm soát và cân nhắc provisioned/min instances nếu yêu cầu latency cần thiết. Đánh giá chi phí giữ capacity warm.

### 11.2. Concurrency và throttling

- Lambda có concurrency quota và reserved/provisioned concurrency.
- Cloud Run có concurrency per instance và max instances.
- Azure Functions có scale behavior và giới hạn theo plan/runtime.
- API Gateway có throttling/quotas riêng với backend.

Khi tăng candidate weight, tính tổng request và concurrency cho cả stable/candidate. Candidate có thể bị throttle trước khi tổng service đạt traffic peak.

### 11.3. Capacity không đồng nghĩa với tỷ lệ traffic

5% traffic có thể là 50% tải CPU nếu candidate xử lý route nặng hơn. Phân tích request mix, payload size, duration và downstream calls. Đừng chỉ dựa trên phần trăm traffic để suy ra phần trăm tài nguyên.

## 12. Session affinity và tính nhất quán của assignment

Provider có thể phân phối từng request, từng invocation hoặc dùng cookie/session affinity tùy sản phẩm. Không mặc định traffic split theo user.

Nếu một luồng nhiều bước cần cùng version:

- Xác định assignment unit là request, session, user, tenant hay connection.
- Kiểm tra provider có hỗ trợ affinity không.
- Nếu cần, dùng gateway/edge layer tạo assignment ổn định.
- Propagate version/experiment context an toàn.
- Đảm bảo stable vẫn đọc được state do candidate tạo.
- Tránh gắn variant cố định vào instance nếu assignment theo user.

Sticky routing giảm việc một session đi qua nhiều version nhưng có thể làm phân phối không đều và ảnh hưởng failover. Chỉ dùng khi yêu cầu nghiệp vụ thực sự cần.

## 13. Tự động hóa canary và rollback

Một controller/pipeline có thể điều khiển các bước traffic weight:

~~~text
for weight in [1, 5, 10, 25, 50, 100]:
    set_candidate_traffic(weight)
    wait_until(minimum_observation_time)

    if safety_guardrail_failed:
        set_candidate_traffic(0)
        record_abort()
        stop

    if sample_size_not_met:
        hold_weight()
        continue_observing

    if data_quality_failed:
        hold_weight()
        investigate

    if operational_metrics_pass and business_guardrails_pass:
        continue_to_next_weight
    else:
        set_candidate_traffic(0)
        record_rollback()
        stop
~~~

Đây là pseudocode minh họa. Tích hợp thật cần xử lý provider API timeout, rate limit, eventual consistency, deployment operation ID và trạng thái UNKNOWN.

### 13.1. Set weight tuyệt đối

Dùng thao tác đặt tỷ lệ đích (ví dụ candidate = 10%) thay vì “tăng thêm 10%” nếu pipeline có thể retry. Set tuyệt đối giúp operation dễ idempotent hơn.

### 13.2. Serialize release

Chỉ một release nên điều khiển traffic weight của cùng service/environment tại một thời điểm. Dùng concurrency lock hoặc provider deployment operation để tránh hai pipeline ghi đè tỷ lệ của nhau.

### 13.3. Pause và resume

Nếu chưa đủ sample hoặc đang chờ approval, giữ weight hiện tại. Resume phải kiểm tra release identity, candidate revision, config, approval và trạng thái routing trước khi tiếp tục.

## 14. Rollback bằng cách chuyển traffic về stable

Khi gate fail, hành động đầu tiên thường là đưa traffic mới về stable hoặc 0% candidate:

- Cloud Run: đặt traffic candidate về 0 và stable về 100%.
- Lambda: cập nhật alias primary/weighted routing về version đã kiểm chứng.
- API Gateway: tắt hoặc đưa canary traffic về 0 theo stage config.
- Azure slots: chuyển routing về production/stable slot hoặc swap lại theo policy đã kiểm tra.
- Gateway tự quản lý: cập nhật weight route về stable.

Sau khi routing thay đổi, xác minh:

1. Provider đã áp dụng config mới.
2. Request mới không còn đến candidate.
3. Connection/invocation đang chạy đã hoàn tất hoặc bị xử lý theo timeout.
4. Error/latency phục hồi.
5. Worker/async event path không còn dùng candidate ngoài ý muốn.
6. Dữ liệu và side effect do candidate tạo đã được đối soát.

### 14.1. Rollback traffic không phải rollback dữ liệu

Không chạy down migration chỉ vì đã đưa traffic về v1. Giữ schema tương thích, kiểm tra record/event/cache và xử lý compensation nếu side effect đã xảy ra.

### 14.2. Khi không thể rollback về stable

Nếu stable không đọc được dữ liệu candidate đã ghi, hoặc stable có lỗ hổng bảo mật, không chuyển traffic mù quáng. Có thể tắt feature flag, giữ traffic ở path an toàn và triển khai forward fix. Quyết định cần dựa trên compatibility matrix và incident policy.

## 15. Phân biệt rollback với roll-forward trong serverless

| Tình huống | Hướng xử lý có thể phù hợp |
| --- | --- |
| Candidate tăng 5xx, stable tương thích dữ liệu | Rollback traffic về stable |
| Lỗi chỉ ở feature mới | Tắt flag/behavior, giữ artifact nếu an toàn |
| Candidate ghi format mới stable không đọc được | Containment và roll-forward/adapter |
| Stable có security vulnerability | Không quay lại stable; phát hành bản sửa an toàn |
| Provider routing config sai | Khôi phục routing revision đã biết |
| Candidate đã gửi event/payment | Rollback traffic và reconcile side effect |
| Dependency mới chỉ hỗ trợ candidate | Forward fix hoặc compatibility bridge |

Mỗi release cần có rollback target rõ: version/revision, config revision, alias/slot, schema compatibility và cách khôi phục traffic.

Đặt **RTO** cho thời gian từ lúc phát hiện lỗi đến khi routing về stable và xác minh request mới đã rời candidate. RTO cần tính cả thời gian phát hiện, gọi provider API, độ trễ áp dụng routing, request/invocation đang chạy và warm-up của stable nếu bản cũ đã scale về zero. Đặt **RPO** cho dữ liệu nghiệp vụ có thể bị ảnh hưởng: traffic rollback không xóa invocation đã commit, event đã publish hoặc payment đã capture. Nếu outcome của external operation chưa rõ, reconcile theo operation ID trước khi retry hoặc compensation.

## 16. Chi phí và giới hạn khi giữ nhiều revision

Giữ stable và candidate đồng thời có thể phát sinh:

- Chi phí instance/minimum instances hoặc provisioned concurrency.
- Chi phí invocation/CPU/memory/network.
- Chi phí cache, database connection và dependency.
- Chi phí log/trace/metric tăng khi phân tích chi tiết.
- Quota version/revision/slot và giới hạn provider.
- Chi phí giữ rollback environment lâu hơn.

Tính cả capacity idle của candidate nếu cần warm. Với serverless, chỉ tính invocation cost có thể bỏ qua minimum instance, provisioned concurrency, storage, API gateway và data transfer.

## 17. Runbook phát hành serverless tăng dần

### Trước release

- Xác định provider/service/region và routing feature thực sự hỗ trợ.
- Chốt artifact digest, version/revision và config revision.
- Xác định stable target và rollback target.
- Kiểm tra database/event/cache/session compatibility.
- Chọn traffic steps và observation window.
- Định nghĩa minimum sample, primary metrics và safety guardrails.
- Xác nhận quotas, concurrency, cold start và capacity.
- Cấu hình alarm, dashboard và deployment event.
- Xác nhận chỉ một pipeline có quyền điều khiển traffic.

### Trong release

1. Deploy candidate với production traffic bằng 0 hoặc qua test tag/private route.
2. Chạy config/dependency preflight.
3. Warm-up và synthetic test.
4. Đặt weight nhỏ đầu tiên.
5. Theo dõi version-specific metrics và business guardrails.
6. Giữ tỷ lệ nếu thiếu sample/time.
7. Dừng ngay nếu safety guardrail fail.
8. Tăng weight theo nấc đã duyệt.
9. Ghi lại provider operation ID và routing state ở mỗi bước.

### Sau khi đạt 100%

- Xác minh candidate nhận traffic đúng.
- Giữ stable trong rollback window.
- Theo dõi async workers, events và business outcomes.
- Xác nhận không còn request mới đến stable ngoài expected drain.
- Chỉ retire stable khi release owner chấp thuận.
- Lưu release record, metric query, config revision và decision evidence.

## 18. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Cho rằng mọi serverless provider đều hỗ trợ weighted routing | Chọn sai kiến trúc release | Kiểm tra capability theo service/plan/region |
| Dùng \`$LATEST\` hoặc tag mutable làm rollback target | Không tái lập được artifact | Published version/digest bất biến |
| Tăng traffic ngay sau deploy | Cold start/config/dependency lỗi ảnh hưởng user | Preflight, warm-up và synthetic test |
| Chỉ xem tổng service metric | Lỗi candidate bị stable che | Phân đoạn theo version/revision |
| Coi 0 error trên vài request là PASS | Sample quá nhỏ | Hiển thị numerator/denominator và minimum sample |
| Dùng traffic percentage như cohort assignment | Một user có thể đi qua nhiều version | Xác định request/session/user assignment semantics |
| Chia traffic hai lớp mà không tính composition | Tỷ lệ thực đến backend không như dự kiến | Vẽ và đo từng routing layer |
| Không tính concurrency/cold start | Candidate bị throttle hoặc latency cao | Capacity plan và warm capacity |
| Rollback traffic rồi chạy down migration | Mất dữ liệu/consumer bị lỗi | Tách routing rollback và data recovery |
| Quên async invocation/queue consumer | Candidate vẫn xử lý event sau khi HTTP traffic về 0 | Theo dõi event source, worker version và drain |
| Hai pipeline cùng sửa traffic weight | Release ghi đè lẫn nhau | Concurrency lock và set absolute weight |
| Xóa stable ngay sau promote | Mất đường rollback | Giữ rollback window |
| Alarm không có sample tối thiểu | False alarm hoặc bỏ sót lỗi | Gate theo numerator/denominator và window |
| Coi slot swap là kiểm thử hoàn chỉnh | Config/state sau swap có thể sai | Kiểm tra sticky settings, dependency và post-swap health |

## 19. Bài thực hành: triển khai checkout serverless theo tỷ lệ traffic

### Mục tiêu

- Phân biệt version/revision/alias/slot và traffic weight.
- Triển khai candidate không nhận production traffic.
- Chạy warm-up và synthetic validation.
- Chuyển traffic theo nấc và quan sát candidate.
- Tự động giữ, promote hoặc rollback theo gate.
- Xác minh data compatibility và side effect.

### Điều kiện lab

- Chọn một nền tảng sandbox có traffic split (Cloud Run, Lambda alias/CodeDeploy, API Gateway canary hoặc slot routing phù hợp).
- Checkout stable và candidate build có version/digest riêng.
- Dashboard theo version/revision.
- Health/synthetic test endpoint.
- Database/cache/queue sandbox có schema tương thích.
- Alarm cho error, latency, throttling và business guardrail.
- Không dùng payment, credential hoặc dữ liệu khách hàng production.

### Thực hành A — Deploy candidate ở 0%

1. Build candidate từ commit đã khóa.
2. Lưu artifact digest/provenance.
3. Deploy version/revision/slot mới.
4. Chạy preflight, warm-up và smoke test qua tagged URL/private route nếu provider hỗ trợ.
5. Xác minh candidate chưa nhận production traffic.
6. Ghi release/config revision.

### Thực hành B — Canary 5%

1. Đặt candidate weight 5%, stable 95%.
2. Gửi traffic tổng hợp đủ lớn và có route mix đại diện.
3. Theo dõi request count, error ratio, p95/p99, cold start và concurrency.
4. So sánh stable/candidate trong cùng observation window.
5. Xác nhận minimum sample và data quality.
6. Nếu thiếu mẫu, giữ weight; không tự promote.

### Thực hành C — Tự động promote

1. Đặt các bước 10%, 25%, 50%, 100% trong release plan.
2. Tạo alarm/analysis gate cho từng bước.
3. Mô phỏng metric đạt gate.
4. Xác nhận controller tăng weight đúng mức tuyệt đối.
5. Ghi provider operation ID và revision routing sau mỗi bước.
6. Giữ stable trong rollback window.

### Thực hành D — Rollback drill

1. Đưa candidate về 10%.
2. Mô phỏng error ratio hoặc payment guardrail vượt ngưỡng.
3. Kích hoạt alarm.
4. Đưa candidate về 0% và stable về 100%.
5. Xác minh request mới không còn đến candidate.
6. Kiểm tra async event/queue path.
7. Đối soát record và side effect candidate đã tạo.
8. Ghi thời gian từ alarm đến traffic recovery.

### Thực hành E — So sánh hai lớp routing

1. Với Lambda, cấu hình weighted alias.
2. Nếu có API Gateway canary, thêm một lớp stage-level split trong lab.
3. Gửi request và quan sát version thực tế xử lý.
4. Tính composition của hai lớp routing.
5. Đưa từng lớp về trạng thái ổn định và xác minh rollback.
6. Ghi sơ đồ routing cùng metric evidence.

### Nhật ký lab

| Mốc | Stable | Candidate | Sample candidate | Gate | Quyết định |
| --- | ---: | ---: | ---: | --- | --- |
| Deploy | 100% | 0% | 0 | Preflight | Chưa mở traffic |
| Canary | 95% | 5% | Theo traffic | Observe | Hold |
| Ramp 1 | 90% | 10% | Theo traffic | PASS | Continue |
| Ramp 2 | 75% | 25% | Theo traffic | PASS | Continue |
| Ramp 3 | 50% | 50% | Theo traffic | PASS | Continue |
| Promote | 0% | 100% | Theo traffic | PASS | Keep stable for rollback window |
| Failure drill | 100% | 0% | Candidate bị lỗi | FAIL | Rollback |
| Recovery | 100% | 0% | Không có request mới | Verify | Reconcile data/side effects |

Tỷ lệ và sample trong bảng là ví dụ. Ghi actual request count, version/revision, region, observation window, alarm event và provider routing state.

## 20. Tự kiểm tra kiến thức

1. Phân biệt artifact, version/revision, alias, slot và traffic split.
2. Vì sao cần kiểm tra provider capability trước khi chọn weighted rollout?
3. Cloud Run revision traffic splitting khác tagged revision URL như thế nào?
4. Lambda weighted alias dùng published version và alias để làm gì?
5. CodeDeploy canary khác API Gateway stage canary ở lớp nào?
6. Vì sao không thể giả định mọi Azure Functions hosting plan có cùng deployment slot/traffic routing behavior?
7. Vì sao phải warm-up candidate trước khi tăng production traffic?
8. Minimum observation time và minimum sample size khác nhau thế nào?
9. Vì sao weighted routing không tự bảo đảm một user luôn vào cùng version?
10. Nếu API Gateway và Lambda alias cùng chia traffic, cần quan sát điều gì?
11. Vì sao rollback traffic không đảo database write hoặc payment side effect?
12. Những metric nào cần phân đoạn theo candidate version?
13. Khi nào nên hold thay vì promote?
14. Vì sao cần giữ stable trong rollback window sau khi candidate đạt 100%?

**Gợi ý đối chiếu:** (1) artifact là gói build, version/revision là bản triển khai, alias là tên tham chiếu, slot là môi trường song song, traffic split là tỷ lệ routing; (2) mỗi provider/service/plan có semantics và giới hạn khác nhau; (3) split điều khiển production percentage, tag cung cấp URL truy cập revision để test; (4) alias định tuyến invocation đến published version và có thể gán weight cho version phụ; (5) CodeDeploy điều phối Lambda version/alias deployment, API Gateway canary chia ở stage layer; (6) slot capability phụ thuộc hosting plan và dịch vụ; (7) tránh cold-start, config/dependency và cache lỗi ở request thật; (8) một đo chu kỳ thời gian, một đo lượng mẫu hợp lệ; (9) routing có thể theo request/invocation thay vì user/session; (10) tỷ lệ composition và version thực tế xử lý request; (11) side effect đã commit cần reconciliation/compensation; (12) request, error, latency, cold start, throttle, concurrency, dependency và business metric; (13) khi chưa đủ mẫu/time, data quality chưa đạt hoặc uncertainty lớn; (14) giữ đường failback khi lỗi trễ xuất hiện và dữ liệu còn tương thích.

---

**Nguyên tắc vận hành:** triển khai candidate trước, kiểm tra và warm-up, rồi mới chuyển một phần traffic theo khả năng routing thực tế của provider. Tăng tỷ lệ khi đủ thời gian, sample và guardrail; giữ stable trong rollback window. Luôn theo dõi version thực sự xử lý request, xác minh database/event compatibility và nhớ rằng chuyển traffic về bản cũ không đảo side effect đã xảy ra.
