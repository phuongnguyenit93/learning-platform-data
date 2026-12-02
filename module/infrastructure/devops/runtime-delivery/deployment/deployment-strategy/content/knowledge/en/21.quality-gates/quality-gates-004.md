# Phân biệt điều kiện cảnh báo, tạm dừng và tự động hủy

> **Chương: Cổng kiểm soát.** Trong module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này hướng dẫn thiết kế release gate với ba mức hành động: **cảnh báo (warning), tạm dừng (pause) và tự động hủy (automatic abort)**. Mục tiêu là phản ứng đúng mức với tín hiệu bất thường, ngăn bản phát hành lan rộng khi cần và chỉ tự động rollback khi hành động đó an toàn.

## 1. Vì sao cần phân biệt ba mức hành động?

Trong quá trình triển khai, metric có thể dao động vì tải thay đổi, traffic mix, dependency bên ngoài, độ trễ telemetry hoặc lỗi thực sự do release gây ra. Nếu mọi cảnh báo đều tự động rollback, hệ thống có thể rollback liên tục vì nhiễu. Nếu mọi bất thường chỉ gửi thông báo, release lỗi có thể tiếp tục lan tới nhiều người dùng.

Ba mức hành động giải quyết ba tình huống khác nhau:

- **Warning — Cảnh báo:** có tín hiệu cần chú ý hoặc điều tra; chưa đủ căn cứ để dừng rollout. Người trực nhận thông báo và kiểm tra.
- **Pause — Tạm dừng:** có bằng chứng hoặc độ không chắc chắn đủ lớn để không mở rộng thêm. Giữ nguyên hoặc giảm exposure theo policy trong khi điều tra.
- **Automatic abort — Tự động hủy:** vi phạm hard guardrail hoặc điều kiện abort đã định nghĩa. Hệ thống tự dừng release; có thể tự rollback/reroute nếu phương án phục hồi đã được chứng minh an toàn.

Không nên đồng nhất “abort release” với “rollback mọi thứ”. Abort trước hết là chặn promotion và ngừng mở rộng phiên bản. Rollback binary, chuyển traffic, tắt feature flag hay phục hồi dữ liệu là các hành động tiếp theo cần được chọn theo loại lỗi và khả năng tương thích.

## 2. Mô hình quyết định ba mức

| Mức | Ý nghĩa | Hành động mặc định | Ai/điều gì quyết định? |
| --- | --- | --- | --- |
| Warning | Bất thường nhẹ, mới xuất hiện hoặc chưa đủ mẫu | Gửi alert, ghi nhận, điều tra; tiếp tục quan sát | Rule/monitoring và người trực |
| Pause | Rủi ro đáng kể, metric chưa rõ hoặc gate chưa đạt | Dừng tăng traffic/region/replica; giữ cohort hiện tại hoặc giảm exposure theo policy | Release controller tự pause hoặc người có thẩm quyền |
| Automatic abort | Hard threshold hoặc invariant quan trọng bị vi phạm | Dừng promotion; thực hiện hành động an toàn đã cấu hình; thông báo incident owner | Rule tự động có điều kiện rõ và kiểm thử |

Ví dụ với Canary checkout:

- Warning: p95 latency tăng 10% so với baseline trong một cửa sổ ngắn.
- Pause: checkout completion giảm đáng kể qua nhiều cửa sổ và đã đủ mẫu; không tăng Canary thêm.
- Automatic abort: phát hiện duplicate charge đã xác nhận hoặc vi phạm data integrity hard guardrail.

Các con số chỉ minh họa. Ngưỡng thật phải dựa trên SLO, baseline, tác động nghiệp vụ, sample size và mức rủi ro chấp nhận được.

## 3. Warning: cảnh báo để điều tra

Warning phù hợp khi tín hiệu có thể báo trước vấn đề nhưng chưa đủ nghiêm trọng hoặc chưa đủ chắc chắn để dừng rollout.

Ví dụ:

- CPU tăng nhẹ nhưng vẫn còn headroom.
- p95 latency tăng ngắn hạn nhưng chưa vượt SLO.
- Queue lag tăng trong lúc có burst traffic và vẫn giảm trở lại.
- Một số Pod restart nhưng replica còn lại đáp ứng đủ tải.
- Error rate tăng ở một segment nhỏ, số mẫu còn thấp.
- Telemetry ingestion chậm khiến dashboard chưa cập nhật đầy đủ.

Warning cần giúp người trực biết:

1. Metric nào bất thường?
2. Bất thường ở release, region, route hay cohort nào?
3. So với baseline và ngưỡng nào?
4. Kéo dài bao lâu và có bao nhiêu mẫu?
5. Runbook hoặc dashboard drill-down ở đâu?
6. Khi nào phải nâng mức lên Pause hoặc Abort?

### 3.1. Warning không đồng nghĩa bỏ qua

Một warning lặp lại hoặc tăng dần có thể trở thành pause condition. Hệ thống nên ghi nhận số lần, thời gian tồn tại và xu hướng thay đổi. Nếu alert không có owner hoặc không có hành động cụ thể, nó dễ trở thành noise và bị bỏ qua.

### 3.2. Ví dụ warning policy

~~~yaml
warning:
  - name: latency-regression
    metric: http_request_duration_p95
    condition: "increase_vs_baseline > 10%"
    for: 5m
    action:
      - notify_on_call
      - annotate_release_timeline
~~~

Đây là cấu trúc policy minh họa, không phải schema chuẩn của một monitoring vendor. Cần xác định cách tính baseline, phạm vi label và hành vi khi thiếu dữ liệu.

## 4. Pause: dừng mở rộng để giữ phạm vi ảnh hưởng

Pause được dùng khi release chưa đủ điều kiện để tiếp tục nhưng chưa nhất thiết phải rollback ngay.

Các tình huống thường gặp:

- Outcome nghiệp vụ có xu hướng xấu nhưng sample size chưa đủ để kết luận.
- p95/p99 latency gần hoặc vượt ngưỡng trong một cửa sổ cần xác minh.
- Queue lag tăng kéo dài và khả năng xử lý backlog chưa rõ.
- Một region/tenant/device cohort có lỗi riêng.
- Health check chưa ổn định hoặc Pod mới chưa đạt thời gian ổn định.
- Event tracking thiếu hoặc ingestion lag khiến business metric không đáng tin.
- Dependency bên ngoài gặp sự cố đồng thời với rollout, chưa xác định release có phải nguyên nhân.
- Capacity của region tiếp theo chưa đủ để nhận traffic.

### 4.1. Pause cần làm gì?

Khi pause:

1. Không promotion sang ring/region/traffic weight tiếp theo.
2. Giữ exposure hiện tại nếu nó an toàn; nếu rủi ro đang tăng, giảm exposure theo policy.
3. Ghi lại release ID, version, cohort, metric, thời điểm và nguyên nhân.
4. Kiểm tra dữ liệu, telemetry, dependency và traffic mix.
5. Đặt owner và thời hạn đánh giá lại.
6. Chỉ resume khi điều kiện pause được giải quyết và gate được đánh giá lại.

Pause không nhất thiết dừng toàn bộ service. Với Canary, có thể giữ 5% traffic ở mức hiện tại trong lúc điều tra; với rollout theo region, có thể dừng wave tiếp theo nhưng giữ các region đã cập nhật nếu chúng đang ổn định.

### 4.2. Pause khác abort

Pause là trạng thái chờ có thể tiếp tục sau khi điều tra. Abort kết thúc lần phát hành hiện tại và yêu cầu một quyết định mới trước khi thử lại. Nếu release đang gây tác động nghiêm trọng, giữ exposure ở mức hiện tại không an toàn; lúc đó cần abort hoặc giảm traffic ngay theo runbook.

## 5. Automatic abort: dừng release khi hard guardrail bị vi phạm

Automatic abort phù hợp với điều kiện có ý nghĩa rõ, đo được, có độ tin cậy đủ và hành động an toàn đã được chuẩn bị.

Ví dụ hard guardrail:

- Data integrity invariant bị vi phạm.
- Duplicate payment/charge đã được xác nhận.
- Có lỗ hổng hoặc hành vi truy cập trái phép do release.
- Tỷ lệ lỗi vượt hard threshold trong thời gian tối thiểu với đủ mẫu.
- SLO burn rate vượt mức khẩn cấp và có tương quan rõ với release.
- Tất cả replica mới không đạt readiness trong thời hạn rollout.
- Consumer mới làm tăng DLQ hoặc mất khả năng xử lý message ở mức nghiêm trọng.
- Schema/API mới gây lỗi tương thích diện rộng với client/worker đang được hỗ trợ.

### 5.1. Điều kiện cần trước khi tự động abort

- Metric có định nghĩa và nguồn dữ liệu đáng tin.
- Phạm vi áp dụng rõ: Pod, release, route, cohort, region hay toàn hệ thống.
- Có ngưỡng, cửa sổ thời gian và điều kiện số mẫu.
- Có loại trừ hợp lệ cho test traffic hoặc maintenance.
- Hành động dừng được idempotent và có thể audit.
- Rollback/reroute/flag disable đã được kiểm thử.
- Có cách xử lý khi rollback không an toàn.
- Có thông báo ngay cho on-call và release owner.

Không tự động rollback chỉ dựa trên một metric tổng hợp có thể bị ảnh hưởng bởi traffic mix hoặc dependency bên ngoài.

### 5.2. Abort không phải lúc nào cũng rollback binary

| Loại sự cố | Hành động đầu tiên có thể phù hợp | Lưu ý |
| --- | --- | --- |
| Canary code lỗi, dữ liệu vẫn tương thích | Dừng promotion và route về Stable | Kiểm tra request đang chạy và session |
| Feature mới gây lỗi nhưng binary vẫn an toàn | Tắt feature flag | Flag phải có semantics an toàn và không gây side effect dở dang |
| Một region gặp lỗi riêng | Dừng wave và rút traffic region đó nếu có capacity hợp lệ | Kiểm tra data residency và replication |
| Schema đã thay đổi không tương thích | Dừng release, dùng forward-fix hoặc data recovery | Rollback binary cũ có thể làm lỗi nặng hơn |
| Security incident | Cô lập chức năng/credential, dừng rollout, kích hoạt incident plan | Không chờ metric đủ mẫu |
| Dependency ngoài bị outage | Pause hoặc giảm exposure theo runbook | Rollback code có thể không giải quyết được nguyên nhân |

## 6. Thiết kế ngưỡng: warning, pause và abort

Không nên đặt một ngưỡng duy nhất cho mọi mức. Một metric có thể có nhiều vùng hành động:

~~~text
Metric ổn định
     |
     v
Baseline + warning threshold
     |
     v
Pause threshold (sustained / enough evidence)
     |
     v
Hard abort threshold hoặc invariant violation
~~~

Ví dụ với error rate:

| Mức | Điều kiện minh họa | Hành động |
| --- | --- | --- |
| Normal | Trong SLO và gần baseline | Tiếp tục quan sát |
| Warning | Tăng 10% tương đối trong 5 phút | Thông báo, drill-down |
| Pause | Vượt 2% trong 10 phút và đủ request mẫu | Dừng promotion |
| Abort | Vượt 5% trong 3 phút với tối thiểu 1.000 request, hoặc hard SLO breach | Dừng release và thực hiện recovery policy |

Không dùng các ngưỡng này như giá trị mặc định. Một API có baseline error 0,01% khác với một worker xử lý message có retry rate vốn cao hơn. Ngưỡng cần phân biệt tỷ lệ tương đối và điểm phần trăm tuyệt đối.

### 6.1. Absolute threshold và relative threshold

- **Absolute threshold:** metric vượt giá trị cố định, ví dụ error rate > 2%.
- **Relative threshold:** metric xấu hơn baseline, ví dụ checkout completion giảm 3 điểm phần trăm.
- **Rate of change:** metric tăng nhanh, ví dụ queue lag tăng gấp 3 lần trong 5 phút.
- **Invariant:** điều kiện đúng/sai không được vi phạm, ví dụ một payment ID có nhiều hơn một lần capture thành công.

Kết hợp các loại giúp tránh một ngưỡng đơn giản bỏ sót bất thường. Ví dụ error rate có thể vẫn dưới 2% nhưng tăng gấp 20 lần baseline; với một API thanh toán ít traffic, đây vẫn có thể là tín hiệu nghiêm trọng.

### 6.2. Điểm phần trăm và phần trăm tương đối

Nếu conversion giảm từ 90% xuống 87%, mức giảm là 3 điểm phần trăm, tương đương giảm tương đối 3,33%. Hai cách diễn đạt khác nhau. Policy phải ghi rõ cách tính để tránh hiểu nhầm.

## 7. Thời gian duy trì, hysteresis và nhiều cửa sổ đo

Một lần metric vượt ngưỡng có thể do burst traffic hoặc lỗi đo. Cần xác định điều kiện duy trì:

- for: metric phải liên tục vi phạm trong bao lâu.
- Consecutive windows: số cửa sổ liên tiếp cần vượt ngưỡng.
- Hysteresis: ngưỡng resume thấp hơn ngưỡng pause để tránh bật/tắt liên tục.
- Cooldown: thời gian tối thiểu trước khi thử promotion lại.
- Multi-window: kết hợp cửa sổ ngắn phát hiện nhanh và cửa sổ dài xác nhận tác động.

Ví dụ:

- Warning khi p95 tăng trên 10% trong 5 phút.
- Pause khi p95 vượt SLO trong 10 phút hoặc vượt 20% baseline qua hai cửa sổ.
- Resume khi p95 trở lại dưới 5% baseline và ổn định qua hai cửa sổ, sau khi owner xác nhận.

Hysteresis giúp tránh flapping nhưng không được trì hoãn hard stop. Vi phạm data integrity hoặc security nghiêm trọng cần hành động ngay theo incident policy.

## 8. Sample size và độ tin cậy của tín hiệu

Business metric thường cần nhiều mẫu hơn health check kỹ thuật. Nếu Canary chỉ nhận vài checkout, một thất bại có thể làm tỷ lệ biến động mạnh; nếu chỉ nhìn tỷ lệ mà không xem số lượng, rule tự động có thể abort sai.

Mỗi rule nên xác định:

- Số request/transaction/user/tenant tối thiểu.
- Đơn vị phân tích phù hợp với randomization unit.
- Cửa sổ attribution để outcome có thời gian hoàn tất.
- Độ trễ event ingestion.
- Baseline/control group và traffic mix.
- Mức thay đổi tối thiểu có ý nghĩa.
- Cách xử lý metric thiếu hoặc stale.

### 8.1. Thiếu dữ liệu không phải là pass

Nếu telemetry mất, event pipeline trễ hoặc metric không đủ mẫu:

- Không tự động đánh dấu gate đạt.
- Pause promotion nếu business outcome là điều kiện bắt buộc.
- Phân biệt “không có lỗi” với “không quan sát được lỗi”.
- Dùng health/technical guardrail khác để bảo vệ trong lúc khôi phục telemetry.

Với hard guardrail có thể đo trực tiếp tại nguồn, không cần chờ analytics pipeline nếu hệ thống đã phát hiện vi phạm đáng tin cậy.

### 8.2. Kiểm tra traffic mix và segment

Metric tổng có thể che một cohort bị ảnh hưởng. Cần xem theo release, region, route, platform, tenant plan/size và payment method khi có liên quan. Tránh auto-abort dựa trên segment có vài mẫu, nhưng cũng không bỏ qua một vi phạm bảo mật/data integrity chỉ vì segment nhỏ.

## 9. Xác định phạm vi pause/abort

Không phải mọi bất thường đều cần dừng toàn bộ release. Hành động phải tương xứng với failure domain:

| Phạm vi phát hiện | Ví dụ | Phạm vi hành động |
| --- | --- | --- |
| Một Pod | Liveness failure, local resource leak | Restart/replace Pod; theo dõi replica |
| Một version | Canary error rate cao | Dừng Canary promotion, route về Stable |
| Một cohort | Lỗi riêng trên mobile/tenant plan | Pause cohort hoặc tắt feature cho cohort |
| Một region | Dependency hoặc capacity lỗi tại region | Dừng regional wave, chuyển traffic nếu hợp lệ |
| Shared dependency | Database global hoặc identity provider outage | Dừng promotion toàn cục; xử lý dependency |
| Data/security invariant | Sai lệch dữ liệu hoặc truy cập trái phép | Hard abort theo phạm vi ảnh hưởng, kích hoạt incident |

Release controller cần biết một alert thuộc release nào và có tương quan với thay đổi vừa triển khai hay không. Một database outage toàn cục xảy ra đúng lúc rollout có thể cần pause rollout, nhưng không nhất thiết rollback code nếu release không phải nguyên nhân.

## 10. Cổng kiểm soát theo Recreate, Rolling Update, Blue-Green và Canary

### 10.1. Recreate

Recreate dừng phiên bản cũ rồi tạo phiên bản mới. Gate cần chú ý:

- Warning: thời gian startup lâu hơn baseline, số lần restart tăng.
- Pause: readiness chưa đạt trong cửa sổ cho phép, dependency chưa ổn định.
- Abort: startup thất bại kéo dài, smoke test nghiệp vụ fail hoặc data invariant vi phạm.

Vì có thể không còn bản cũ phục vụ, phải có phương án phục hồi artifact/config và đánh giá downtime. Nếu dữ liệu đã thay đổi không tương thích, rollback binary cũ có thể không an toàn.

### 10.2. Rolling Update

Rolling Update thay Pod từng bước:

- Warning: một số Pod mới restart hoặc p95 tăng nhẹ.
- Pause: rollout không tiến triển, error rate hoặc saturation vượt ngưỡng pause.
- Abort: bản mới vi phạm hard guardrail, crash loop diện rộng hoặc làm sai nghiệp vụ.

Readiness và Deployment progress deadline giúp nhận diện trạng thái Pod/rollout, nhưng không tự thay thế business gate. progressDeadlineSeconds không tự động rollback Deployment.

### 10.3. Blue-Green

Blue-Green giữ hai pool và chuyển traffic:

- Warning: smoke test Green chậm hơn Stable.
- Pause: synthetic transaction chưa đạt hoặc metric sau cutover chưa đủ mẫu.
- Abort: Green tạo dữ liệu sai, error vượt hard threshold hoặc cutover gây outage.

Trước khi tự động chuyển traffic về Blue, xác nhận Blue vẫn tương thích với schema và state Green đã ghi. Giữ Blue chạy không có nghĩa Blue chắc chắn có thể rollback an toàn.

### 10.4. Canary

Canary mở rộng traffic theo tỷ lệ/cohort:

- Warning: metric Canary xấu hơn Stable nhưng mẫu nhỏ.
- Pause: outcome hoặc guardrail xấu đi đủ rõ; giữ tỷ lệ hiện tại.
- Abort: hard guardrail vi phạm hoặc regression vượt ngưỡng đã xác nhận.

Tách metric theo release/cohort/region. Không dùng metric tổng để che lỗi Canary có tỷ lệ traffic nhỏ. Cần assignment ổn định và đủ mẫu trước khi đánh giá outcome.

## 11. Cấu trúc release gate có thể kiểm toán

Một rule nên ghi đầy đủ:

| Trường | Nội dung |
| --- | --- |
| Rule ID | Mã duy nhất và tên dễ hiểu |
| Scope | Service, release, region, cohort, route hoặc dependency |
| Signal | Metric/event/invariant và nguồn dữ liệu |
| Condition | Ngưỡng, phép so sánh, baseline và đơn vị |
| Window | Thời gian duy trì, cửa sổ ngắn/dài |
| Minimum sample | Số mẫu tối thiểu nếu phù hợp |
| Severity/action | Warning, Pause hoặc Abort |
| Automation | Hành động chính xác được phép tự động |
| Owner | Người/nhóm chịu trách nhiệm |
| Recovery | Điều kiện resume, rollback hoặc forward-fix |
| Audit | Timestamp, evidence, rule version và kết quả |

### 11.1. Ví dụ policy tổng hợp

~~~yaml
releaseGate:
  service: checkout-api
  release: "5.4.0"
  scope:
    environment: production
    cohort: canary
  rules:
    - id: latency-warning
      severity: warning
      metric: http_p95_latency_ms
      condition:
        relativeIncreaseAbovePercent: 10
        for: 5m
      actions:
        - notify_on_call
        - annotate_release

    - id: checkout-pause
      severity: pause
      metric: checkout_completion_rate
      condition:
        dropByPercentagePointsAbove: 2
        for: 10m
        minimumTransactions: 500
      actions:
        - freeze_promotion
        - keep_current_weight
        - page_release_owner

    - id: duplicate-charge-abort
      severity: abort
      signal: confirmed_duplicate_capture
      condition:
        countAbove: 0
      actions:
        - stop_promotion
        - set_checkout_v2_flag_off
        - route_canary_to_stable
        - page_incident_commander
      requires:
        rollbackCompatibilityVerified: true
        actionIdempotent: true

  recovery:
    resumeRequires:
      - owner_approval
      - gate_re_evaluation
      - evidence_attached
~~~

Schema và tên action ở trên chỉ minh họa. Các hành động route-back và tắt flag phải được kiểm tra với hệ thống routing/flag thật. Nếu rollback compatibility chưa được xác minh, policy không được giả định route-back an toàn; cần dừng exposure theo cơ chế đã định và kích hoạt người xử lý.

## 12. Thứ tự ưu tiên khi nhiều rule cùng kích hoạt

Một lúc có thể vừa có warning latency, pause do sample thiếu, và abort do security invariant. Cần thứ tự ưu tiên rõ:

1. Hard security/data integrity abort.
2. Hard availability/safety abort.
3. Pause do SLO, business outcome hoặc thiếu telemetry quan trọng.
4. Warning và điều tra.

Khi một rule abort đã kích hoạt, warning không được làm hệ thống resume. Cần một release state machine:

~~~text
PLANNED
   |
   v
DEPLOYING
   |
   v
OBSERVING
   | \
   |  \ hard guardrail
   |   v
   |  ABORTED
   |
   +---- warning ----> OBSERVING + notify
   |
   +---- pause ------> PAUSED
   |                     |
   |                     +-- evidence + approval --> OBSERVING
   |
   +---- gates pass --> APPROVED --> NEXT WAVE
~~~

Trạng thái ABORTED không tự chuyển về OBSERVING. Muốn thử lại phải tạo quyết định/release attempt mới, ghi nguyên nhân và xác nhận điều kiện phục hồi.

## 13. Tự động hóa nhưng giữ quyền kiểm soát

Tự động hóa tốt khi:

- Điều kiện rõ, có thể đo và không phụ thuộc phán đoán mơ hồ.
- Hành động idempotent và có audit.
- Có timeout và giới hạn phạm vi.
- Không làm phát sinh side effect nguy hiểm.
- Đã diễn tập failure mode và recovery.
- Có thông báo đến người chịu trách nhiệm.

Nên tự động hóa:

- Freeze promotion khi pause gate fail.
- Dừng rollout khi hard abort condition được xác nhận.
- Giảm Canary weight hoặc route về Stable khi tương thích đã được kiểm chứng.
- Tắt feature flag có kill switch an toàn.
- Ghi sự kiện và bằng chứng vào release record.

Thận trọng với:

- Tự động rollback database migration phá hủy.
- Tự động xóa hoặc replay queue.
- Tự động failover region khi chưa kiểm tra data residency/capacity.
- Tự động retry action không idempotent.
- Tự động resume sau khi metric chỉ vừa chạm lại ngưỡng.

Với hành động có thể làm mất dữ liệu hoặc tạo side effect, cần runbook và quyền phê duyệt phù hợp. Không tự động hóa một quyết định chỉ vì có thể viết một rule.

## 14. Những lỗi thiết kế quality gate thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Mọi warning đều rollback | Flapping và rollback giả | Tách warning/pause/abort |
| Không có hard abort | Lỗi nghiêm trọng tiếp tục lan rộng | Định nghĩa invariant và hard threshold |
| Chỉ dùng metric tổng | Lỗi Canary/region nhỏ bị che | Phân tách theo version/cohort/region |
| Không có minimum sample | Abort do một vài giao dịch | Đặt mẫu tối thiểu cho metric thống kê |
| Thiếu dữ liệu được coi là pass | Promotion khi không quan sát được | Pause khi telemetry quan trọng thiếu |
| Threshold không có thời gian duy trì | Phản ứng quá nhạy với spike ngắn | Dùng thời gian duy trì, nhiều cửa sổ và hysteresis |
| Không có baseline | Ngưỡng không phản ánh hành vi bình thường | Dùng SLO và baseline theo phân khúc |
| Abort luôn kéo theo rollback binary | Có thể làm hỏng dữ liệu sau migration | Tách stop promotion, flag disable, reroute và rollback |
| Tự động resume khi metric xanh lại | Release tiếp tục dù nguyên nhân chưa rõ | Yêu cầu evidence và approval |
| Không lưu decision record | Không kiểm toán được lý do | Ghi rule, metric, window, action, owner |
| Một dependency outage làm rollback mọi service | Tăng blast radius và tải phục hồi | Xác định failure domain, pause phù hợp |

## 15. Bài thực hành: thiết kế ba mức gate cho checkout

### Bối cảnh

Một dịch vụ checkout triển khai v5.4 bằng Canary. Stable nhận 90% traffic, Canary nhận 10%. Team theo dõi:

| Chỉ báo | Stable | Canary |
| --- | ---: | ---: |
| HTTP 5xx | 0,3% | 0,5% |
| p95 latency | 900 ms | 1.020 ms |
| Checkout completion | 92% | 90% |
| Payment success | 98% | 97,5% |
| Duplicate charge | 0 | 0 |
| Event ingestion lag | 30 giây | 4 phút |

Sau 5 phút, Canary p95 tăng 13%. Sau 15 phút, checkout completion vẫn thấp hơn 2 điểm phần trăm nhưng mới có 120 transaction. Chưa có duplicate charge; event pipeline Canary đang trễ.

### Nhiệm vụ

1. Chọn tín hiệu nào chỉ tạo warning.
2. Xác định điều kiện pause và lý do chưa đủ bằng chứng.
3. Đặt hard abort guardrail cho duplicate charge/data integrity.
4. Quyết định có tăng Canary weight hay không.
5. Xác định dữ liệu cần chờ/đối soát trước khi kết luận.
6. Nêu điều kiện để resume hoặc abort.

### Gợi ý lời giải

p95 tăng 13% trong 5 phút có thể tạo warning nếu chưa vượt hard SLO. Checkout completion thấp hơn 2 điểm phần trăm nhưng chỉ có 120 transaction, dưới minimum sample giả định 500; thêm vào đó event ingestion lag 4 phút khiến số liệu chưa hoàn chỉnh. Vì vậy không tăng Canary weight; có thể pause promotion để chờ event đầy đủ và đủ mẫu. Duplicate charge đã xác nhận hoặc order/payment mismatch là hard abort, không cần đợi sample size lớn.

Để resume, xác minh ingestion lag đã phục hồi, transaction đủ mẫu, metric theo payment method/platform/region không có regression đáng kể, p95 trong SLO và owner phê duyệt. Nếu hard invariant vi phạm, dừng promotion, tắt feature hoặc route về Stable theo phương án đã kiểm thử, đồng thời reconcile giao dịch đã phát sinh.

## 16. Checklist thiết kế Warning, Pause và Automatic Abort

### Rule và ngưỡng

- [ ] Mỗi rule có ID, owner, scope và nguồn dữ liệu.
- [ ] Phân biệt absolute threshold, relative threshold và invariant.
- [ ] Có baseline/SLO và cách tính rõ.
- [ ] Có thời gian duy trì, minimum sample và observation window khi phù hợp.
- [ ] Có hysteresis/cooldown để tránh flapping.
- [ ] Thiếu telemetry không bị coi là pass.

### Hành động

- [ ] Warning gửi đúng người, kèm runbook và bằng chứng.
- [ ] Pause freeze promotion và xác định exposure được giữ/giảm thế nào.
- [ ] Abort dừng release và xác định phạm vi ảnh hưởng.
- [ ] Rollback binary tách biệt với stop promotion/flag disable/reroute.
- [ ] Hành động tự động idempotent, giới hạn phạm vi và có audit.
- [ ] Có fallback khi rollback không an toàn.

### Governance và recovery

- [ ] Có decision authority và escalation path.
- [ ] Resume cần điều kiện, bằng chứng và approval rõ.
- [ ] Hard security/data invariant có đường abort ngay.
- [ ] Đã diễn tập warning, pause, abort và recovery.
- [ ] Lưu release ID, rule version, metric window, action và owner.
- [ ] Không tự động resume một release đã aborted.

## Ghi nhớ

Warning thông báo rằng có điều bất thường cần xem xét. Pause ngăn release mở rộng khi rủi ro hoặc độ không chắc chắn chưa được giải quyết. Automatic abort dừng release khi hard guardrail bị vi phạm; rollback chỉ được thực hiện tự động nếu phương án đó đã được kiểm chứng an toàn với dữ liệu và dependency hiện tại.

Quality gate tốt có scope rõ, baseline, ngưỡng, thời gian duy trì, sample size, hành động và owner. Phân tách metric kỹ thuật với business outcome; xem theo version/cohort/region; không coi thiếu telemetry là pass. Khi release bị pause hoặc abort, lưu bằng chứng và chỉ resume theo quy trình được phê duyệt. Mục tiêu là phản ứng đúng mức, giới hạn blast radius và giữ quyết định phát hành có thể giải thích, kiểm toán.
