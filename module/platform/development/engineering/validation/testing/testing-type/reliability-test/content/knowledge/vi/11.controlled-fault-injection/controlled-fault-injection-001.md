# Fault injection và quan hệ với giả thuyết thí nghiệm

Fault injection là cách chủ động tạo một lỗi có kiểm soát để quan sát hệ thống phản ứng như thế nào. Tuy nhiên, chỉ làm một dependency chậm, dừng một tiến trình hoặc ngắt kết nối chưa đủ để tạo thành một thí nghiệm reliability có giá trị. Trước khi tiêm lỗi, nhóm cần nêu rõ **điều gì được kỳ vọng xảy ra, vì sao cơ chế bảo vệ phải hoạt động, đo tín hiệu nào và bằng chứng nào có thể bác bỏ kỳ vọng đó**.

Giả thuyết thí nghiệm kết nối fault injection với mục tiêu kiểm thử. Nó chuyển câu hỏi chung như “hệ thống có chịu lỗi không?” thành dự đoán có thể kiểm chứng trong điều kiện cụ thể. Trong module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, cách làm này hỗ trợ kiểm tra lỗi dependency, quá tải, SLI/SLO, chạy dài hạn, failover, tính nhất quán dữ liệu và phục hồi theo RTO/RPO.

## 1. Fault injection là biến tác động trong một thí nghiệm

Fault injection là kỹ thuật đưa vào hệ thống một điều kiện bất thường được xác định trước, ví dụ tăng latency, làm mất gói mạng, từ chối kết nối, dừng một instance hoặc giới hạn tài nguyên. Mục đích là kích hoạt failure mode để kiểm tra cơ chế phát hiện, cô lập, fallback, failover và recovery.

Một thí nghiệm cần phân biệt bốn thành phần:

- **Fault được tiêm (tác động):** điều kiện mà nhóm chủ động thay đổi, chẳng hạn inventory service thêm 800 ms latency hoặc một worker bị dừng.
- **Cơ chế phản ứng:** timeout, retry budget, circuit breaker, bulkhead, queue, replica, failover hoặc quy trình phục hồi mà hệ thống dự kiến sử dụng.
- **Kết quả quan sát:** error rate, p95/p99, throughput, queue depth, phạm vi ảnh hưởng, trạng thái dữ liệu, detection latency và recovery time.
- **Tiêu chí kết luận:** ngưỡng SLI/SLO, invariant dữ liệu, RTO/RPO và điều kiện bằng chứng đã thống nhất trước khi chạy.

Fault là nguyên nhân hoặc điều kiện kích hoạt; failure là việc hệ thống vi phạm hợp đồng dịch vụ. Ví dụ, packet loss ở một đường mạng là fault được tiêm. Request timeout là một biểu hiện có thể quan sát. Nếu hành trình checkout không hoàn tất đúng trong ngưỡng đã cam kết, đó là failure ở cấp dịch vụ. Một fault được tiêm thành công không có nghĩa hệ thống đã thất bại; thí nghiệm có thể chứng minh cơ chế bảo vệ đã ngăn fault lan thành failure.

## 2. Viết giả thuyết có thể bác bỏ

Một giả thuyết tốt nêu điều kiện, phạm vi, phản ứng mong đợi và kết quả đo. Có thể dùng cấu trúc:

**Khi** fault loại X được tiêm vào thành phần Y với cường độ Z trong thời lượng T, dưới workload W, **thì** cơ chế bảo vệ M phải tạo ra hành vi O; các chỉ số SLI phải nằm trong giới hạn A và dữ liệu phải giữ invariant I; sau khi fault kết thúc, dịch vụ phải phục hồi trong mục tiêu R.

Ví dụ:

> Khi inventory service có latency bổ sung 800 ms trong 5 phút ở mức 200 request checkout mỗi giây, timeout và retry budget của checkout phải giới hạn thời gian chờ; tỷ lệ checkout hoàn tất đúng phải duy trì trên SLO đã phê duyệt; các request không phụ thuộc inventory không được vượt ngưỡng latency; không tạo reservation hoặc payment trùng; sau khi loại bỏ fault, p99 và queue phải trở lại ngưỡng trong mục tiêu recovery.

Giả thuyết này có thể bị bác bỏ nếu checkout vượt ngưỡng, retry làm cạn worker, request độc lập bị ảnh hưởng hoặc dữ liệu bị trùng. Nó cũng có thể được hỗ trợ nếu fault thực sự được tiêm, cơ chế phản ứng được quan sát và tất cả điều kiện chấp nhận đều đạt.

Tránh viết giả thuyết mơ hồ như “hệ thống phải ổn định”, “không bị ảnh hưởng nhiều” hoặc “phục hồi nhanh”. Hãy chuyển chúng thành chỉ số, phạm vi, cửa sổ đo và ngưỡng cụ thể. Giá trị ngưỡng phải do chủ dịch vụ và bên liên quan thống nhất; không lấy một con số ví dụ làm mặc định cho mọi hệ thống.

## 3. Xác định biến độc lập, biến phụ thuộc và yếu tố kiểm soát

Việc phân loại biến giúp hiểu kết quả thay đổi do đâu.

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Biến độc lập | Điều kiện nhóm chủ động thay đổi | Loại fault, latency bổ sung, tỷ lệ packet loss, số node dừng, thời lượng |
| Biến phụ thuộc | Kết quả được đo để đánh giá giả thuyết | Error rate, p99, throughput, queue depth, data mismatch, RTO |
| Biến kiểm soát | Điều kiện cần giữ ổn định để so sánh | Workload mix, arrival rate, dữ liệu, version, cấu hình, thời lượng baseline |
| Biến gây nhiễu | Yếu tố ngoài dự kiến có thể làm sai lệch kết quả | Load generator bị nghẽn, batch job bất thường, noisy neighbor, telemetry mất dữ liệu |

Ví dụ, nếu muốn biết latency dependency có làm checkout suy giảm không, hãy giữ workload và cấu hình client cố định, chỉ thay đổi latency của dependency giữa lượt control và lượt treatment. Nếu đồng thời tăng tải, đổi retry policy và thay database version, sẽ khó xác định yếu tố nào tạo ra kết quả.

Ở lượt đầu, nên thay đổi một biến chính để định vị quan hệ nhân quả. Sau khi hiểu từng yếu tố, có thể thiết kế thí nghiệm kết hợp nhiều fault để kiểm tra tương tác, chẳng hạn dependency chậm cùng lúc với một node bị mất.

## 4. Từ giả thuyết đến thiết kế đối chứng

Một phép so sánh hữu ích cần có điều kiện đối chứng (control) và điều kiện có fault (treatment), hoặc một baseline được đo đủ ổn định. Hai điều kiện cần giống nhau ở các yếu tố không phải biến thử nghiệm.

```mermaid
flowchart TD
    A[Chọn hành trình và rủi ro] --> B[Viết giả thuyết có thể bác bỏ]
    B --> C[Chốt biến độc lập, biến đo và yếu tố kiểm soát]
    C --> D[Đo baseline / control]
    D --> E[Tiêm fault theo kế hoạch]
    E --> F[Kiểm tra fault đã được kích hoạt]
    F --> G[Đo phản ứng và tác động]
    G --> H[Loại bỏ fault và đo recovery]
    H --> I[Đối soát dữ liệu và đánh giá tiêu chí]
    I --> J[PASS / FAIL / INCONCLUSIVE]
```

Có thể dùng hai lượt riêng:

- **Control run:** cùng workload, môi trường và thời lượng nhưng không tiêm fault. Lượt này cung cấp baseline và giúp phát hiện biến động tự nhiên.
- **Fault run:** giữ các điều kiện còn lại như control, chỉ thêm fault đã định nghĩa. So sánh sự khác biệt ở SLI, tài nguyên và dữ liệu.

Trong một số bài test, baseline và fault được thực hiện liên tiếp trong cùng phiên để giữ workload liên tục. Khi đó cần đánh dấu thời điểm chuyển pha, xác nhận tải không đổi và xem xét xu hướng nền. Nếu hệ thống có biến động theo giờ hoặc batch, nên lặp lại control/treatment ở các cửa sổ tương đương hoặc dùng nhiều lần chạy để giảm ảnh hưởng của thời điểm.

Không nhất thiết mọi thí nghiệm đều cần một control run riêng. Nhưng nhóm phải biết baseline được lấy từ đâu, điều kiện nào được giữ cố định và cách phân biệt tác động của fault với biến động nền.

## 5. Chọn fault phù hợp với cơ chế cần kiểm chứng

Fault phải đại diện cho failure mode trong giả thuyết. Chọn loại fault theo thành phần và rủi ro:

| Loại fault | Cách tiêm có kiểm soát | Giả thuyết có thể kiểm tra |
|---|---|---|
| Dependency latency | Thêm độ trễ vào phản hồi của một service | Timeout/deadline ngăn request giữ worker quá lâu; hành trình độc lập vẫn nằm trong SLO |
| Connection failure | Reset hoặc từ chối kết nối ở dependency test | Client xử lý lỗi kết nối, retry có giới hạn và không tạo thao tác trùng |
| Packet loss/jitter | Mô phỏng mất gói hoặc biến động độ trễ trên đường mạng thử nghiệm | Ứng dụng chịu được suy giảm mạng trong giới hạn đã định |
| Dependency unavailable | Chặn truy cập hoặc làm service mục tiêu không sẵn sàng | Circuit breaker/fallback giới hạn blast radius |
| Process/node failure | Dừng một instance hoặc node được chọn | Health check, routing và failover chuyển traffic đúng cách |
| Resource pressure | Giới hạn CPU, memory, I/O hoặc connection | Backpressure/load shedding bảo vệ tài nguyên dùng chung |
| Replica lag | Tạo độ trễ replication trong môi trường dữ liệu thử | Read path tôn trọng freshness và read-after-write policy |
| Consumer interruption | Tạm dừng consumer hoặc ngắt kết nối broker | Message được xử lý lại an toàn, không mất hoặc nhân đôi tác dụng nghiệp vụ |
| Clock skew | Tạo lệch đồng hồ trong môi trường cô lập | Hệ thống xử lý timestamp, token hoặc lease theo giới hạn đã thiết kế |

Fault injection cần có điểm tác động rõ ràng. “Làm mạng chậm” chưa đủ; cần nêu đường mạng, chiều traffic, độ trễ, jitter, packet loss, thời điểm và phạm vi. “Dừng database” cần xác định node, vai trò primary/replica, cách dừng và điều kiện phục hồi.

## 6. Xác minh fault đã được tiêm đúng

Một trong những lỗi thiết kế thí nghiệm phổ biến là kết luận hệ thống chịu lỗi khi fault injector thực tế không tác động đúng mục tiêu. Vì vậy, cần có **manipulation check** — bằng chứng xác nhận biến độc lập đã được thay đổi như kế hoạch.

Ví dụ bằng chứng:

- Fault injector ghi nhận `fault_id`, target, start/end time, cường độ và kết quả thực thi.
- Metric ở phía dependency hoặc network cho thấy latency/packet loss thực tế thay đổi.
- Trace cho thấy span đến dependency bị kéo dài hoặc kết thúc bằng lỗi dự kiến.
- Node/instance mục tiêu có sự kiện dừng hoặc health state thay đổi.
- Resource metric cho thấy giới hạn CPU/memory/connection đã được áp dụng.

Nếu injector báo thành công nhưng telemetry không cho thấy fault tác động, kết quả không thể được xem là PASS cho giả thuyết. Nếu không xác định được fault đã xảy ra hay chưa, lần chạy có thể INCONCLUSIVE. Nếu fault đã xảy ra và làm vi phạm tiêu chí bắt buộc, kết quả là FAIL.

Không nên dùng duy nhất log của fault injector để chứng minh tác động. Khi có thể, xác minh từ phía hệ thống mục tiêu hoặc một tín hiệu độc lập.

## 7. Đo phản ứng của hệ thống theo giả thuyết

Mỗi giả thuyết cần một tập phép đo tương ứng. Không nên thu thật nhiều metric mà không biết chúng trả lời câu hỏi nào.

| Câu hỏi trong giả thuyết | Chỉ số hoặc bằng chứng |
|---|---|
| Người dùng có hoàn tất thao tác không? | Tỷ lệ transaction thành công đúng, error rate, synthetic journey |
| Trải nghiệm chậm đến mức nào? | End-to-end p95/p99, timeout, scheduled-to-completion latency |
| Fault có lan sang service khác không? | Error rate theo service/tenant/region, trace dependency, pool và queue |
| Cơ chế bảo vệ có hoạt động không? | Retry count, deadline, breaker state, load shedding, fallback event |
| Hệ thống có đủ capacity không? | Offered load, achieved throughput, CPU, memory, connection, queue depth |
| Dữ liệu có còn đúng không? | Transaction ID, idempotency key, sequence, reconciliation và invariant |
| Phục hồi mất bao lâu? | Failure start, detection, mitigation, service restore, queue drain và data recovery |
| RPO có đạt không? | So sánh ghi đã ACK với điểm dữ liệu nhất quán sau phục hồi |

SLI cần được định nghĩa trước: mẫu số, request hợp lệ, cửa sổ đo, percentile, cách tính timeout và phạm vi phân nhóm. Ví dụ, HTTP 200 không đủ chứng minh checkout thành công nếu đơn hàng và payment không khớp.

## 8. Xác định tiêu chí PASS, FAIL và INCONCLUSIVE

Kết quả phải phản ánh cả việc fault đã được tiêm hợp lệ lẫn phản ứng của hệ thống.

- **PASS:** fault được xác nhận đã tác động đúng; phép thử hợp lệ; tất cả SLI/SLO và invariant bắt buộc đạt; cơ chế bảo vệ hoạt động như giả thuyết; dịch vụ và dữ liệu phục hồi trong mục tiêu.
- **FAIL:** fault được tiêm hợp lệ và có bằng chứng một tiêu chí bắt buộc bị vi phạm, ví dụ p99 vượt ngưỡng, blast radius quá lớn, ghi đã ACK bị mất, giao dịch trùng hoặc RTO/RPO không đạt.
- **INCONCLUSIVE:** fault không được kích hoạt đúng, load generator không đạt tải, telemetry cần thiết bị thiếu hoặc môi trường sai lệch đến mức không thể kết luận; không có vi phạm bắt buộc nào khác đã được xác minh.

Không được xem “không thấy lỗi” là PASS nếu chưa chứng minh fault đã xảy ra và detector hoạt động. Nếu một invariant dữ liệu bị vi phạm với bằng chứng độc lập, kết quả là FAIL ngay cả khi một số metric khác không thu thập được.

## 9. Giới hạn phạm vi và bảo vệ an toàn

Fault injection có thể ảnh hưởng đến dịch vụ và dữ liệu. Trước khi chạy, xác định rõ môi trường, tenant, node, dependency, thời lượng, mức độ và điều kiện dừng.

Các nguyên tắc cần áp dụng:

- Ưu tiên môi trường test cô lập có topology và dữ liệu đại diện.
- Dùng dữ liệu thử có thể đối soát và khôi phục; không dùng thao tác phá hủy dữ liệu thật để kiểm tra giả thuyết nếu không có quy trình chuyên biệt được phê duyệt.
- Giới hạn blast radius theo instance, partition, tenant hoặc vùng đã chọn.
- Có kill switch và xác định người/tiến trình có quyền dừng fault.
- Theo dõi tác động ngoài phạm vi, hệ thống dùng chung và chính pipeline quan sát.
- Ngừng tiêm lỗi khi vượt ngưỡng an toàn, có nguy cơ mất dữ liệu hoặc ảnh hưởng người dùng ngoài phạm vi.
- Sau thử nghiệm, loại bỏ fault, khôi phục cấu hình và đối soát dữ liệu trước khi kết thúc.

Nếu thử nghiệm trên production, phải có phạm vi và phê duyệt vận hành phù hợp, cơ chế dừng nhanh, giới hạn traffic và thông tin liên lạc xử lý sự cố. Không mở rộng fault chỉ để tạo ra một kết quả rõ ràng hơn khi đã chạm điều kiện dừng.

## 10. Tránh biến gây nhiễu và kết luận nhân quả sai

Kết quả thay đổi không nhất thiết do fault vừa tiêm. Một số biến gây nhiễu phổ biến:

- Load generator bị nghẽn CPU hoặc network, khiến hệ thống nhận ít tải hơn mục tiêu.
- Batch job, backup hoặc autoscaling chạy trùng thời điểm.
- Phiên bản hoặc cấu hình khác nhau giữa control và fault run.
- Cache warm/cold khác nhau, dữ liệu hoặc phân bố tenant không giống nhau.
- Retry của client hoặc người dùng tạo thêm tải ngoài dự kiến.
- Collector mất metric hoặc trace sampling thay đổi giữa các lượt.
- Fault injector tác động đồng thời vào nhiều thành phần dù giả thuyết chỉ nói đến một dependency.

Để giảm nhiễu, giữ workload, version, cấu hình, dữ liệu và cửa sổ đo ổn định; ghi lại sự kiện nền; đo sức khỏe của load generator; dùng cùng quy tắc sampling; và lặp lại thí nghiệm khi cần. Nếu một biến không thể kiểm soát, hãy ghi rõ và giới hạn kết luận.

Khi so sánh nhiều mức fault, tăng cường độ theo từng bước. Ví dụ thử latency 100 ms, 300 ms rồi 800 ms trong các lượt riêng để tìm điểm mà SLI bắt đầu vi phạm. Không thay đổi đồng thời latency, packet loss và CPU quota nếu chưa có giả thuyết về tương tác giữa chúng.

## 11. Thiết kế thời gian: baseline, injection, hold và recovery

Một kịch bản cần phân biệt các mốc:

1. **Baseline:** workload chạy không có fault để xác nhận trạng thái nền và SLI ban đầu.
2. **Injection:** fault được kích hoạt; xác minh bằng manipulation check.
3. **Hold:** duy trì fault đủ lâu để cơ chế bảo vệ và ảnh hưởng tích lũy có thể xuất hiện.
4. **Recovery:** loại bỏ fault hoặc khôi phục thành phần; tiếp tục workload nếu giả thuyết yêu cầu kiểm tra phục hồi dưới tải.
5. **Verification:** chờ SLI ổn định, queue drain, replica catch-up và đối soát dữ liệu.

Thời lượng phải phù hợp với failure mode. Fault quá ngắn có thể không kích hoạt circuit breaker; fault quá dài có thể vượt phạm vi an toàn. Với lỗi định kỳ hoặc rò rỉ tài nguyên, cần thời gian đủ dài để quan sát xu hướng. Ghi timestamp đồng bộ cho từng mốc và liên kết với `test_run_id`, `scenario_id`, `fault_id`.

Không nhầm thời điểm injector tắt với thời điểm hệ thống phục hồi. `fault_ended` chỉ xác nhận điều kiện được tiêm đã dừng. `recovery_verified` chỉ được ghi khi SLI/SLO, queue, dữ liệu và các điều kiện ổn định đã đạt tiêu chí.

## 12. Ví dụ thực hành: kiểm tra timeout và retry khi inventory chậm

Giả sử checkout gọi inventory để giữ hàng. Nhóm nghi ngờ timeout ở checkout quá dài và retry không có ngân sách tổng, khiến worker bị giữ lâu khi inventory suy giảm. Giả thuyết cần kiểm tra là: khi inventory chậm, checkout giới hạn tổng thời gian chờ, retry có kiểm soát và bảo vệ các hành trình không phụ thuộc inventory.

**Thiết kế thí nghiệm:**

1. Dùng môi trường test có checkout, inventory và database đại diện; tạo dữ liệu đơn hàng/reservation riêng.
2. Chạy workload checkout ổn định để đo baseline: tỷ lệ hoàn tất đúng, p95/p99, worker pool, connection pool và queue.
3. Tiêm latency có kiểm soát vào inventory với `fault_id` riêng; giữ workload mix và arrival rate như baseline.
4. Xác minh latency thực tế trong trace và metric dependency; không chỉ dựa vào thông báo của injector.
5. Quan sát timeout, retry attempt, deadline, circuit breaker, worker utilization và tác động lên request độc lập.
6. Loại bỏ fault nhưng tiếp tục workload; đo thời gian SLI trở lại ngưỡng, queue drain và khả năng xử lý request mới.
7. Đối soát reservation, order và payment theo idempotency key; xác minh không tạo bản ghi hoặc giao dịch trùng.

**Kết quả có thể xảy ra:**

- PASS nếu fault được xác minh, retry nằm trong budget, hành trình và dữ liệu đạt tiêu chí, hệ thống phục hồi đúng mục tiêu.
- FAIL nếu retry làm cạn worker, p99 vượt SLO, request độc lập bị ảnh hưởng hoặc dữ liệu bị trùng/mất.
- INCONCLUSIVE nếu injector không tạo latency như kế hoạch, generator không đạt arrival rate hoặc telemetry không đủ để xác định tác động.

Thí nghiệm này kiểm chứng một quan hệ cụ thể giữa fault latency, retry policy và hành vi checkout. Nó không tự chứng minh mọi loại lỗi inventory hoặc mọi topology failover đều an toàn.

## 13. Mẫu mô tả giả thuyết và fault injection

Mẫu dưới đây giúp lưu giả thuyết, biến thử nghiệm, tiêu chí và bằng chứng trong cùng một cấu trúc. Các placeholder phải được thay bằng ngưỡng đã được chủ dịch vụ phê duyệt.

```yaml
reliability_experiment:
  experiment_id: checkout-inventory-latency-01
  hypothesis:
    when: inventory_dependency_latency_increases
    under_workload: approved_checkout_workload
    expected_behavior:
      - retry_stays_within_budget
      - checkout_deadline_is_respected
      - unrelated_journeys_remain_within_slo
      - no_duplicate_reservation_or_payment
  variables:
    independent:
      fault_type: injected_latency
      target: inventory-service
      magnitude: approved_latency
      duration: approved_duration
    dependent:
      - checkout_success_rate
      - checkout_p99
      - retry_attempt_count
      - worker_pool_utilization
      - queue_depth
      - reservation_payment_consistency
    controlled:
      - workload_arrival_rate
      - workload_mix
      - application_version
      - configuration_revision
      - test_data_profile
  phases:
    - baseline
    - injection
    - hold
    - recovery
    - verification
  acceptance:
    service_level: approved_slo
    data_invariants: required
    rto: approved_target
    rpo: approved_target
  safety:
    max_blast_radius: approved_scope
    stop_conditions:
      - out_of_scope_impact
      - data_integrity_violation
      - safety_threshold_exceeded
  evidence:
    - injector_event_log
    - dependency_metric_and_trace
    - service_metrics
    - structured_logs
    - post_recovery_reconciliation
```

## 14. Những sai lầm thường gặp

- **Tiêm lỗi mà không có giả thuyết.** Nhóm có thể tạo ra sự cố nhưng không biết cần chứng minh hành vi nào.
- **Giả thuyết không có ngưỡng.** “Phải ổn định” không thể chuyển thành PASS/FAIL nhất quán.
- **Không xác minh fault thực sự xảy ra.** Không thấy lỗi có thể do injector sai mục tiêu hoặc không hoạt động.
- **Thay nhiều biến cùng lúc.** Không xác định được yếu tố gây ra thay đổi kết quả.
- **Chỉ đo mã HTTP.** Bỏ sót latency đầu-cuối, kết quả nghiệp vụ và tính nhất quán dữ liệu.
- **Không có control/baseline hợp lệ.** Khó phân biệt ảnh hưởng của fault với biến động tự nhiên.
- **Không đo load generator và telemetry.** Có thể nhầm lỗi công cụ với hành vi hệ thống hoặc kết luận từ dữ liệu thiếu.
- **Dừng workload trong recovery mà không có lý do.** Không kiểm tra được năng lực phục hồi khi tải mới vẫn đến.
- **Không đặt điều kiện dừng.** Fault có thể lan ngoài phạm vi thử nghiệm.
- **Khái quát quá mức từ một lần chạy.** Kết luận chỉ có giá trị trong điều kiện, topology, tải và fault đã kiểm tra.

Fault injection trở thành một thí nghiệm reliability có giá trị khi fault được chọn để kiểm tra một giả thuyết rõ ràng, các biến được kiểm soát, tác động được xác minh độc lập và kết quả được so sánh với tiêu chí định lượng. Cách làm này giúp nhóm biết cơ chế bảo vệ nào thực sự hoạt động, giới hạn chịu lỗi nằm ở đâu, dữ liệu có được bảo toàn và hệ thống có phục hồi theo SLI/SLO cùng mục tiêu RTO/RPO hay không.
