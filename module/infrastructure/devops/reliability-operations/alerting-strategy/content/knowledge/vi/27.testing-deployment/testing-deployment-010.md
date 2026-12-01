# Thiết lập tiêu chí dừng, quay lui và xác nhận sau triển khai

Một bản phát hành không kết thúc khi pipeline báo deploy thành công. Phiên bản mới có thể khởi động bình thường nhưng làm tăng lỗi, kéo dài latency, tiêu thụ tài nguyên, gây lỗi cho một nhóm người dùng hoặc làm gián đoạn luồng dữ liệu. Nếu không xác định trước khi nào phải dừng rollout, khi nào cần quay lui và bằng chứng nào chứng minh dịch vụ đã ổn định, đội vận hành sẽ phải quyết định trong lúc áp lực cao với dữ liệu thiếu hoặc không nhất quán.

Trong **DEVOPS_ALERTING_STRATEGY**, tiêu chí triển khai cần gắn với sức khỏe dịch vụ, SLO và tác động tới người dùng. Bài này hướng dẫn xây release gates, phân biệt pause/abort/rollback, dùng canary và progressive delivery, đặt ngưỡng dựa trên SLI cùng baseline, kiểm soát an toàn khi quay lui và xác nhận sau triển khai. Mục tiêu là biến quyết định phát hành thành một quy trình có thể quan sát, kiểm thử, giải thích và thực hiện nhất quán.

## 1. Phân biệt dừng rollout, hủy release và rollback

Ba hành động thường bị gọi chung là “dừng triển khai”, nhưng chúng có mục đích khác nhau:

- **Pause rollout:** tạm dừng tăng tỷ lệ traffic hoặc triển khai sang nhóm tiếp theo. Phiên bản hiện tại tiếp tục phục vụ phần traffic đã nhận. Dùng khi tín hiệu chưa rõ, cần thêm mẫu hoặc cần người có trách nhiệm đánh giá.
- **Abort release:** kết thúc đợt phát hành hiện tại, không tiếp tục mở rộng phiên bản mới. Tùy trạng thái hệ thống, có thể giữ canary ở mức hiện tại trong thời gian điều tra hoặc đưa traffic về phiên bản ổn định.
- **Rollback:** chuyển traffic hoặc workload về phiên bản/cấu hình trước đó đã biết là tốt. Dùng khi phiên bản mới gây tác động vượt tiêu chí chấp nhận hoặc có nguy cơ tiếp tục gây hại.

Một quyết định pause không đồng nghĩa hệ thống đã an toàn lâu dài. Nếu canary đang gây lỗi nghiêm trọng, giữ nguyên tỷ lệ traffic có thể tiếp tục làm người dùng bị ảnh hưởng; khi đó cần rollback theo runbook. Ngược lại, nếu chỉ thiếu dữ liệu hoặc metric bị trễ, pause có thể là hành động phù hợp trước khi kết luận phiên bản mới có lỗi.

## 2. Xác định release gate trước khi deploy

Release gate là tập điều kiện phải đạt để chuyển sang bước triển khai tiếp theo. Gate cần được định nghĩa trước khi bắt đầu, có owner, nguồn dữ liệu và hành động tương ứng.

Một kế hoạch release nên nêu rõ:

| Thành phần | Câu hỏi phải trả lời |
|---|---|
| Phạm vi | Service, region, cluster, tenant hoặc nhóm người dùng nào được triển khai? |
| Phiên bản | Artifact, image digest, config version và commit nào đang phát hành? |
| Baseline | Phiên bản ổn định hiện tại có số liệu SLI như thế nào? |
| Canary | Bắt đầu với bao nhiêu traffic hoặc bao nhiêu instance? |
| Success criteria | Tín hiệu nào phải đạt để tiếp tục rollout? |
| Stop criteria | Điều kiện nào khiến rollout phải pause hoặc abort? |
| Rollback criteria | Điều kiện nào yêu cầu chuyển về phiên bản trước? |
| Validation | Kiểm tra kỹ thuật và nghiệp vụ nào chứng minh release hoạt động? |
| Decision owner | Ai được quyền tiếp tục, pause, abort hoặc rollback? |
| Deadline | Bao lâu phải đưa ra quyết định nếu telemetry không đủ? |

Không nên chờ sự cố xảy ra mới thống nhất ngưỡng. Khi release bắt đầu, người trực cần có một chính sách rõ ràng thay vì tranh luận về mức lỗi có thể chấp nhận.

## 3. Chọn tín hiệu làm guardrail

Guardrail nên đo cả trải nghiệm người dùng và sức khỏe hệ thống. Một số nhóm tín hiệu:

- **Availability:** tỷ lệ request thành công, synthetic journey success, tỷ lệ kết nối thành công.
- **Latency:** p50/p95/p99 theo endpoint hoặc hành trình quan trọng.
- **Errors:** HTTP 5xx, timeout, exception, failed transaction và retry rate.
- **Traffic:** request rate, số transaction, số người dùng hoặc tenant bị ảnh hưởng.
- **Saturation:** CPU, memory, thread/connection pool, queue depth, disk và network.
- **Dependency:** database, cache, message broker, DNS và upstream service.
- **Business outcome:** thanh toán thành công, đơn hàng tạo được, dữ liệu ghi nhận đúng hoặc job hoàn tất.
- **SLO health:** error budget burn, availability và latency objective.

Không sử dụng một metric đơn lẻ để đại diện cho mọi khía cạnh. CPU tăng có thể là hoạt động bình thường khi traffic tăng; 5xx tăng trên một endpoint quan trọng có thể cần rollback ngay cả khi CPU còn thấp. Hãy kết hợp tín hiệu kỹ thuật với bằng chứng tác động người dùng.

## 4. So sánh canary với phiên bản ổn định

Trong canary deployment, một phần nhỏ traffic được chuyển đến phiên bản mới trong khi phần còn lại tiếp tục chạy phiên bản ổn định. So sánh hai nhóm trong cùng khoảng thời gian giúp tách tác động của release khỏi biến động chung của hệ thống.

Ví dụ:

~~~mermaid
flowchart TD
    A[Release candidate] --> B[Deploy to canary]
    B --> C[Route small traffic share]
    C --> D[Collect canary SLI]
    C --> E[Collect stable SLI]
    D --> F{Guardrails pass?}
    E --> F
    F -- Yes --> G[Increase traffic gradually]
    F -- No --> H[Pause or rollback]
    G --> I[Post-deploy validation]
    I --> J{All checks pass?}
    J -- Yes --> K[Complete rollout]
    J -- No --> H
~~~

Nên so sánh canary và stable theo cùng service, route, region, thời điểm và loại traffic. Nếu canary nhận traffic khác biệt đáng kể, chẳng hạn chỉ nhận request nội bộ hoặc một nhóm tenant đặc biệt, kết quả so sánh có thể sai lệch.

Các yếu tố cần kiểm soát:
- Cùng phiên bản dependency và cấu hình nền, trừ thay đổi đang được thử nghiệm.
- Traffic đủ đại diện cho luồng nghiệp vụ.
- Metric labels nhận diện rõ cohort canary và stable.
- Cửa sổ quan sát đủ dài để có mẫu phù hợp.
- Không trộn metric của các release khác nhau trong cùng cohort.

## 5. Thiết lập ngưỡng dừng dựa trên SLO

SLO cung cấp giới hạn chất lượng mà release không được làm suy giảm quá mức. Có thể đặt guardrail theo error ratio, latency, availability hoặc burn rate.

Ví dụ minh họa:
- Page/rollback nếu canary error ratio vượt 3% liên tục 5 phút và có đủ request volume.
- Pause nếu p95 latency canary cao hơn stable 30% trong 10 phút.
- Abort nếu synthetic checkout thất bại liên tục từ nhiều vantage point.
- Không tiếp tục rollout nếu error budget burn vượt chính sách release.

Các giá trị này không phải ngưỡng mặc định. Cần chọn theo SLO, baseline, traffic và mức độ criticality của từng service.

Một cách tiếp cận hữu ích là kết hợp:
- Hard limit: ngưỡng cố định theo SLO hoặc giới hạn an toàn.
- Relative regression: mức suy giảm so với stable.
- Impact floor: số request, user hoặc transaction tối thiểu để kết luận.
- Duration: điều kiện phải duy trì trong khoảng xác nhận.
- Telemetry health: dữ liệu phải mới và đủ để đưa ra quyết định.

Nếu hard limit bị vượt, không nên để so sánh tương đối che giấu tác động. Nếu cả canary và stable cùng xấu do sự cố nền, cần phân biệt lỗi release với incident đang có; không tự động kết luận release tốt chỉ vì hai cohort giống nhau.

## 6. Dùng sample size và cửa sổ thời gian hợp lý

Một tỷ lệ lỗi trên 10 request có độ tin cậy khác với tỷ lệ lỗi trên 100.000 request. Với traffic thấp, một vài lỗi có thể làm error ratio tăng đột biến. Với cửa sổ quá ngắn, metric có thể phản ánh noise; cửa sổ quá dài lại làm chậm phát hiện sự cố.

Khi đặt guardrail, xác định:
- Minimum request/transaction count.
- Evaluation window của SLI.
- Thời gian điều kiện phải tồn tại trước khi pause hoặc rollback.
- Độ trễ scrape, aggregation và alert evaluation.
- Thời gian cần để một request hoàn tất hoặc một batch thể hiện kết quả.
- Thời hạn tối đa để giữ canary ở trạng thái pause.

Ví dụ, chỉ đánh giá error ratio khi canary có ít nhất 500 request trong 5 phút. Nếu chưa đủ mẫu, tiếp tục thu thập trong giới hạn thời gian đã định hoặc dùng synthetic test. Không xem thiếu mẫu là bằng chứng release khỏe mạnh.

Với luồng giao dịch ít xảy ra nhưng quan trọng, dùng business transaction probe hoặc test case có chủ đích thay vì chờ đủ volume thống kê.

## 7. Xây dựng ma trận quyết định pause, abort và rollback

Một bảng quyết định giúp đội phát hành biết hành động nào tương ứng với từng loại tín hiệu.

| Tình huống | Hành động | Lý do |
|---|---|---|
| Metric canary thiếu hoặc stale | Pause rollout | Chưa đủ bằng chứng để mở rộng |
| Anomaly nhẹ, chưa có impact floor | Pause hoặc tiếp tục quan sát theo policy | Cần xác minh trước khi kết luận |
| Canary regression vượt guardrail trong thời gian xác nhận | Rollback | Release gây tác động vượt mức cho phép |
| Hard SLO limit bị vi phạm nghiêm trọng | Rollback và mở incident | Ưu tiên khôi phục trải nghiệm người dùng |
| Synthetic journey critical thất bại | Pause ngay; rollback nếu lỗi được xác nhận theo policy | Luồng nghiệp vụ quan trọng không hoạt động |
| Dependency nền bị sự cố, cả stable và canary cùng lỗi | Pause rollout và xử lý incident nền | Chưa thể quy lỗi cho release |
| Canary tốt, mọi gate đạt | Tiếp tục tăng traffic | Có đủ bằng chứng ở giai đoạn hiện tại |
| Rollback không an toàn do migration không tương thích | Dừng rollout, kích hoạt forward-fix/runbook | Tránh làm hỏng dữ liệu hoặc schema |

Ma trận cần chỉ rõ ai quyết định và hành động tự động nào được phép. Không nên để một alert chung tự động rollback mọi dịch vụ nếu mỗi service có rủi ro dữ liệu và quy trình phục hồi khác nhau.

## 8. Định nghĩa rollback trigger rõ ràng

Rollback trigger cần có bốn yếu tố:

1. **Signal:** metric hoặc kiểm tra nào kích hoạt.
2. **Scope:** cohort, service, region hoặc transaction nào bị ảnh hưởng.
3. **Threshold and duration:** ngưỡng và thời gian xác nhận.
4. **Action:** ai hoặc hệ thống nào thực hiện rollback, trong giới hạn nào.

Ví dụ trigger:
- Canary 5xx ratio lớn hơn stable ít nhất 2 điểm phần trăm và vượt hard limit 3% trong 5 phút.
- p95 latency canary cao hơn stable 50% trong 10 phút với đủ request volume.
- Số transaction thanh toán thất bại vượt giới hạn nghiệp vụ đã phê duyệt.
- Một security invariant hoặc data integrity check thất bại.

Không dùng mô tả mơ hồ như “latency tăng bất thường” nếu không có metric, phạm vi và thời gian xác nhận. Cần lưu lại điều kiện đã kích hoạt để sau incident có thể giải thích tại sao rollback diễn ra.

## 9. Thiết kế progressive rollout và các điểm kiểm soát

Progressive rollout tăng dần phạm vi triển khai, ví dụ 1%, 5%, 10%, 25%, 50%, rồi 100%. Mỗi bước có gate riêng để đảm bảo rủi ro được mở rộng có kiểm soát.

Một kế hoạch minh họa:

| Giai đoạn | Phạm vi | Kiểm tra trước khi tiếp tục |
|---|---:|---|
| Canary | 1% traffic hoặc 1 instance | Startup, readiness, smoke test, error/latency |
| Mở rộng 1 | 5% | SLI, dependency, saturation và business transaction |
| Mở rộng 2 | 10% | So sánh canary/stable, error budget và logs |
| Mở rộng 3 | 25% | Capacity, regional health và synthetic journey |
| Mở rộng 4 | 50% | Kiểm tra tải, dữ liệu và các luồng chính |
| Hoàn tất | 100% | Post-deploy validation và xác nhận owner |

Tỷ lệ và thời gian giữ mỗi giai đoạn cần dựa trên traffic, criticality và thời gian phản ánh lỗi. Một service ít traffic có thể cần giữ canary lâu hơn để thu thập đủ mẫu. Không tăng traffic chỉ vì đã hết một bộ đếm thời gian nếu các gate chưa đạt.

## 10. Phân biệt lỗi release với incident đang tồn tại

Nếu stable và canary cùng suy giảm, nguyên nhân có thể nằm ở dependency, network, cloud provider, traffic surge hoặc incident độc lập. Rollback trong trường hợp này có thể không cải thiện tình hình và làm tăng rủi ro thay đổi.

So sánh:
- Error ratio và latency của stable/canary.
- Dependency health và upstream errors.
- Region/cluster có bị ảnh hưởng đồng thời không.
- Thời điểm bắt đầu suy giảm so với deploy timestamp.
- Deployment/configuration events khác.
- Synthetic probes từ các vantage point.
- Business metrics và user cohort.

Nếu chỉ canary xấu sau thời điểm deploy, khả năng release regression cao hơn. Nếu cả hai cohort cùng xấu trước hoặc sau một sự kiện hạ tầng, hãy xử lý incident nền và giữ rollout ở trạng thái pause cho đến khi có đủ bằng chứng.

## 11. Kiểm soát telemetry thiếu và cảnh báo sai

Tự động hóa quyết định release chỉ an toàn khi metric có chất lượng. Một query trả về no data không đồng nghĩa với zero errors.

Cần xác định:
- Metric có scrape thành công và cập nhật đúng chu kỳ không?
- Labels canary/stable có đúng và đầy đủ không?
- Query có trả về cả hai cohort không?
- Request volume có đủ để tính tỷ lệ không?
- Clock/time window giữa các nguồn có đồng bộ không?
- Có thay đổi instrumentation trong release không?
- Alert evaluation có trễ so với thời điểm deploy không?

Nếu telemetry cần thiết mất hoặc stale, mặc định an toàn thường là pause rollout, không tự động coi gate đã pass. Với một số hệ thống có fallback telemetry đáng tin cậy, có thể dùng nguồn đó theo policy được phê duyệt.

Tạo alert riêng cho deployment telemetry missing để đội phát hành biết không thể xác nhận release bằng dữ liệu hiện tại.

## 12. Kết hợp alerting với deployment controller

Một deployment controller hoặc progressive delivery platform có thể đọc metric và tự động pause/abort khi guardrail vi phạm. Alertmanager có vai trò thông báo và định tuyến; không nên mặc định Alertmanager là nơi thực thi rollout action.

Một kiến trúc có thể là:

~~~mermaid
flowchart LR
    A[Deployment controller] --> B[Canary workload]
    B --> C[Prometheus metrics]
    C --> D[Analysis rules]
    D --> E{Release gates}
    E -- Pass --> F[Advance rollout]
    E -- Fail --> G[Pause or abort]
    G --> H[Rollback controller]
    D --> I[Alertmanager]
    I --> J[On-call receiver]
~~~

Phân chia trách nhiệm:
- Prometheus thu thập SLI và metric.
- Analysis component tính toán điều kiện release.
- Deployment controller giữ hoặc tăng rollout.
- Rollback controller thực hiện chuyển đổi phiên bản theo policy.
- Alertmanager thông báo đến owner/on-call và lưu dấu hiệu sự cố.

Nếu dùng webhook để kích hoạt hành động, cần xác thực nguồn gọi, giới hạn quyền, idempotency, audit log và bảo vệ chống replay. Không để một notification endpoint công khai có thể tự ý rollback production.

## 13. Chuẩn bị rollback trước khi phát hành

Rollback chỉ khả thi nếu đã chuẩn bị artifact, cấu hình và đường chuyển traffic về phiên bản trước.

Checklist chuẩn bị:
- Lưu image digest hoặc artifact version đã biết là tốt.
- Giữ manifest và cấu hình của phiên bản ổn định.
- Xác định cách chuyển traffic hoặc khôi phục replica.
- Kiểm tra readiness/liveness và dependency compatibility.
- Xác định owner có quyền thực hiện rollback.
- Kiểm tra thời gian rollback và các bước cần xác nhận.
- Chuẩn bị runbook cho rollback thất bại.
- Bảo đảm dữ liệu mới tạo không bị mất hoặc không tương thích khi quay lui.
- Có feature flag để tắt phần chức năng mới nếu phù hợp.
- Ghi lại release ID, thời điểm, người thực hiện và kết quả.

Không đợi đến lúc incident mới tìm image cũ hoặc kiểm tra quyền rollback. Một release không có đường quay lui an toàn cần được đánh giá rủi ro trước khi triển khai.

## 14. Database migration và thay đổi không thể rollback đơn giản

Rollback ứng dụng không đồng nghĩa có thể rollback schema hoặc dữ liệu. Migration xóa cột, đổi kiểu dữ liệu không tương thích hoặc chuyển đổi dữ liệu một chiều có thể khiến phiên bản cũ không chạy được.

Một chiến lược an toàn thường dùng mô hình expand-and-contract:

1. **Expand:** thêm schema mới theo cách tương thích ngược.
2. **Dual compatibility:** phiên bản cũ và mới cùng đọc/ghi được trong giai đoạn chuyển tiếp.
3. **Migrate:** chuyển dữ liệu theo lô, có kiểm tra và khả năng tiếp tục.
4. **Switch:** chuyển ứng dụng sang schema mới sau khi xác minh.
5. **Contract:** chỉ xóa schema cũ sau khi không còn phiên bản nào phụ thuộc và có kế hoạch riêng.

Nếu migration đã làm dữ liệu không tương thích, không tự động chạy down migration trên production. Có thể cần forward-fix, restore dữ liệu có kiểm soát hoặc chạy quy trình phục hồi riêng. Quyết định này phải nằm trong runbook và được owner dữ liệu phê duyệt.

## 15. Xác nhận ngay sau triển khai

Sau khi rollout hoàn tất hoặc rollback xong, cần xác nhận hệ thống hoạt động đúng. Kiểm tra không chỉ process healthy mà cả hành trình người dùng và luồng dữ liệu.

Các lớp xác nhận:

- **Deployment state:** đúng version/image digest, số replica, rollout status.
- **Readiness:** instance mới sẵn sàng nhận traffic và không restart liên tục.
- **Service health:** availability, latency, error ratio, saturation.
- **Dependency:** database, cache, broker, DNS, upstream.
- **Synthetic journey:** đăng nhập, tìm kiếm, thanh toán hoặc thao tác nghiệp vụ chính.
- **Data correctness:** bản ghi, event, queue và invariant không bị sai.
- **Background jobs:** scheduler và worker hoạt động, backlog không tăng bất thường.
- **Alerting:** alert rule, route và receiver vẫn hoạt động; không có notification storm.

Smoke test xác nhận một tập chức năng tối thiểu. Functional test và business validation cần sâu hơn nếu release thay đổi logic nghiệp vụ hoặc dữ liệu.

## 16. Xác nhận theo nhiều khoảng thời gian

Một số lỗi chỉ xuất hiện khi traffic tăng, batch chạy hoặc cache hết hạn. Do đó, kiểm tra ngay sau deploy chưa đủ cho mọi service.

Một lịch xác nhận minh họa:

| Thời điểm | Kiểm tra |
|---|---|
| Ngay sau mỗi bước rollout | Deployment state, readiness, smoke test, 5xx và latency |
| Sau 5–15 phút | SLI, dependency, saturation, synthetic journey |
| Sau 30–60 phút | Traffic đại diện, queue/backlog, error budget và logs |
| Sau một chu kỳ nghiệp vụ | Batch, scheduled jobs, reconciliation và data consistency |
| Sau 24 giờ hoặc theo policy | Regression muộn, capacity, alert noise và business outcome |

Khoảng thời gian cần điều chỉnh theo loại workload. Một dịch vụ xử lý batch hàng ngày phải được xác nhận qua chu kỳ batch; một API giao dịch có thể cần xác nhận trong giờ traffic cao điểm.

Không đóng release follow-up chỉ vì dashboard xanh trong vài phút đầu nếu chưa quan sát các luồng có độ trễ.

## 17. Runbook thực hiện rollback

Khi rollback trigger được xác nhận:

1. Ghi release ID, version mới, version ổn định và phạm vi ảnh hưởng.
2. Xác nhận trigger, metric window, traffic volume và tác động người dùng.
3. Thông báo incident owner và đội chịu trách nhiệm.
4. Pause rollout để ngăn tăng thêm traffic vào phiên bản mới.
5. Kiểm tra migration/config compatibility và chọn phương án rollback an toàn.
6. Chuyển traffic hoặc workload về version đã biết là tốt theo quy trình.
7. Theo dõi readiness, error ratio, latency và dependency sau chuyển đổi.
8. Chạy smoke test và synthetic journey.
9. Kiểm tra queue, dữ liệu và background jobs để phát hiện side effect.
10. Xác nhận SLI phục hồi qua cửa sổ quan sát.
11. Giữ release ở trạng thái aborted và khóa tự động retry nếu chưa điều tra xong.
12. Lưu timeline, bằng chứng, hành động và follow-up.

Nếu rollback thất bại, không tiếp tục lặp lệnh một cách mù quáng. Chuyển sang incident procedure, đánh giá khả năng failover hoặc forward-fix và bảo vệ dữ liệu hiện tại.

## 18. Ví dụ alert cho canary regression

Giả sử Prometheus thu thập các counter request và error được chuẩn hóa theo service và cohort:

~~~text
service_http_requests_total{cohort="canary"}
service_http_requests_total{cohort="stable"}
service_http_errors_total{cohort="canary"}
service_http_errors_total{cohort="stable"}
~~~

Một alert minh họa có thể phát hiện error ratio canary vượt hard limit khi đủ traffic:

~~~yaml
groups:
  - name: deployment-guardrails
    rules:
      - alert: CanaryErrorRatioHigh
        expr: |
          (
            sum by (service) (
              rate(service_http_errors_total{cohort="canary"}[5m])
            )
            /
            clamp_min(
              sum by (service) (
                rate(service_http_requests_total{cohort="canary"}[5m])
              ),
              0.001
            )
          ) > 0.03
          and on (service)
          (
            sum by (service) (
              increase(service_http_requests_total{cohort="canary"}[5m])
            ) >= 500
          )
        for: 5m
        labels:
          severity: page
          team: release-owner
        annotations:
          summary: "Canary error ratio vượt guardrail"
          description: "Kiểm tra cohort canary, stable comparison và release ID."
          runbook_url: "https://runbooks.example/deployment/canary-rollback"
~~~

Metric trong ví dụ là quy ước minh họa; cần thay bằng metric thực tế, xác nhận counter semantics và label matching. Mẫu số được bảo vệ để tránh chia cho zero, còn volume gate yêu cầu đủ request trong cửa sổ. Ngưỡng 3%, 500 request và 5 phút phải được điều chỉnh theo SLO và service criticality.

Alert này chỉ thông báo cho owner. Deployment controller cần có analysis policy riêng nếu muốn tự động pause hoặc rollback; không nên suy ra hành động tự động chỉ từ severity label.

## 19. Phân loại severity và định tuyến người quyết định

Các cảnh báo triển khai nên đi đến người có thể quyết định hoặc thực hiện hành động:

| Tình huống | Severity gợi ý | Receiver |
|---|---|---|
| Canary hard guardrail bị vi phạm, tác động người dùng rõ | Page | Service owner/on-call |
| Telemetry release mất hoặc stale | Ticket ưu tiên hoặc page nếu không thể bảo đảm an toàn | Release operator/platform |
| Regression nhẹ chưa chạm SLO | Ticket | Đội phát triển |
| Rollback bắt đầu hoặc thất bại | Page/incident | Incident commander và service owner |
| Post-deploy validation chưa hoàn tất đúng hạn | Ticket hoặc page theo criticality | Release owner |
| Tất cả gate đạt và release hoàn tất | Event/audit | Deployment channel |

Notification cần có service, environment, release ID, cohort, metric vi phạm, thời gian quan sát, traffic volume, hành động hiện tại và liên kết dashboard/runbook. Tránh gửi page chỉ với thông điệp “deployment failed” mà không chỉ ra lý do.

## 20. Kiểm thử stop criteria và rollback trước production

Các tiêu chí phải được thử trong staging hoặc môi trường canary có kiểm soát. Kiểm tra cả điều kiện pass, pause, abort, rollback và telemetry thiếu.

| Kịch bản | Kết quả mong đợi | Bằng chứng |
|---|---|---|
| Canary khỏe và đủ traffic | Rollout được phép tiến bước | SLI và analysis result |
| Error ratio vượt hard limit đủ lâu | Pause/rollback theo policy | Alert, controller event và action log |
| Latency anomaly nhưng volume chưa đủ | Chờ thêm mẫu hoặc dùng synthetic check | Sample count và timer |
| Metric canary bị stale | Pause rollout | Telemetry freshness |
| Stable và canary cùng lỗi do dependency | Pause, xử lý incident nền | Dependency metrics và cohort comparison |
| Chỉ canary bị lỗi sau deploy | Rollback trigger được xác nhận | Release timestamp và regression evidence |
| Synthetic critical journey thất bại | Stop gate kích hoạt | Probe result và vantage points |
| Migration không tương thích ngược | Không chạy rollback ứng dụng một cách mù quáng | Migration state và recovery plan |
| Rollback hoàn tất nhưng smoke test fail | Giữ incident mở, không xác nhận phục hồi | Smoke test và SLI |
| Rollback action thất bại | Escalate sang incident procedure | Controller/action logs |
| Rollout hoàn tất, batch chưa chạy | Release chưa được xác nhận hoàn toàn nếu batch là critical path | Kết quả batch sau chu kỳ |
| Alertmanager receiver lỗi | Release gate vẫn báo qua đường dự phòng | Delivery logs và fallback path |

Một diễn tập nên ghi rõ ai kích hoạt, ai nhận thông báo, ai quyết định rollback và thời gian từ trigger đến khi dịch vụ phục hồi.

## 21. Theo dõi chất lượng quy trình phát hành

Không chỉ đo deployment duration. Cần đo khả năng phát hiện, dừng và phục hồi:

| Chỉ số | Ý nghĩa |
|---|---|
| Change failure rate | Tỷ lệ release gây incident hoặc rollback |
| Rollback rate | Tỷ lệ release phải quay lui |
| Time to detect regression | Thời gian từ deploy đến khi phát hiện suy giảm |
| Time to pause | Thời gian từ trigger đến khi rollout dừng mở rộng |
| Time to rollback | Thời gian từ quyết định đến khi traffic quay về version tốt |
| Time to restore service | Thời gian đến khi SLI phục hồi |
| Canary false-positive rate | Tỷ lệ canary bị dừng dù không có regression thực |
| Escaped regression rate | Tỷ lệ lỗi phát hiện sau khi rollout hoàn tất |
| Post-deploy validation pass rate | Tỷ lệ release đạt các kiểm tra sau deploy |
| Missing telemetry rate | Tỷ lệ release không có dữ liệu đủ để đánh giá |

Phân tích theo service, loại thay đổi, môi trường và chiến lược rollout. Không dùng rollback rate thấp làm mục tiêu duy nhất; đội có thể vô tình đặt ngưỡng quá lỏng hoặc ngại rollback. Mục tiêu là giảm tác động và phục hồi nhanh, không phải tránh ghi nhận rollback.

## 22. Checklist trước, trong và sau triển khai

**Trước triển khai**
- [ ] Có baseline stable và release ID/artifact rõ ràng.
- [ ] Stop criteria, rollback trigger và success criteria được thống nhất.
- [ ] Có minimum sample volume, evaluation window và thời gian xác nhận.
- [ ] Canary scope và các bước tăng traffic được xác định.
- [ ] Rollback artifact, quyền và runbook đã sẵn sàng.
- [ ] Migration/config compatibility được đánh giá.
- [ ] Dashboard, alert, receiver và telemetry đã được kiểm tra.

**Trong triển khai**
- [ ] Theo dõi canary và stable trên cùng chiều so sánh.
- [ ] Không tăng rollout khi gate chưa đạt.
- [ ] Pause khi metric thiếu, stale hoặc chưa đủ mẫu theo policy.
- [ ] Rollback khi trigger đã xác nhận và hành động an toàn.
- [ ] Ghi lại quyết định, người thực hiện và release state.

**Sau triển khai hoặc rollback**
- [ ] Xác nhận đúng version và deployment state.
- [ ] Readiness, smoke test và synthetic journey đạt.
- [ ] SLI, error budget và dependency ổn định qua cửa sổ yêu cầu.
- [ ] Queue, batch, data consistency và business outcome được kiểm tra.
- [ ] Alerting và receiver vẫn hoạt động.
- [ ] Release được đánh dấu hoàn tất hoặc aborted đúng trạng thái.
- [ ] Follow-up và bài học được ghi nhận.

Một quy trình triển khai đáng tin cậy định nghĩa trước điều kiện tiếp tục, dừng và quay lui; dùng SLI/SLO cùng bằng chứng tác động để ra quyết định; và chỉ xác nhận release khi ứng dụng, dữ liệu và các hành trình quan trọng đều hoạt động. Khi pause, rollback và post-deploy validation được kiểm thử như một phần của release, đội vận hành có thể giới hạn phạm vi sự cố và khôi phục dịch vụ nhanh hơn.
