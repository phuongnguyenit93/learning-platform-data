# Ưu tiên hành động sửa theo tác động và mức rủi ro

## Mục tiêu

Một đợt kiểm thử độ tin cậy có thể phát hiện nhiều vấn đề cùng lúc: p99 latency tăng, queue backlog không xả kịp, memory tiếp tục tăng trong bài chạy dài, failover vượt RTO, replica lag làm dữ liệu stale, hoặc một giao dịch đã được xác nhận nhưng biến mất sau phục hồi. Nguồn lực sửa chữa luôn có giới hạn, vì vậy nhóm cần chọn đúng vấn đề để xử lý trước, xác định mức khẩn cấp, phân công người chịu trách nhiệm và chứng minh bản sửa đã giảm rủi ro.

Ưu tiên không chỉ dựa vào số lượng lỗi hoặc mức độ dễ sửa. Một lỗi hiếm nhưng có thể làm mất dữ liệu đã xác nhận, tạo giao dịch trùng hoặc khiến dịch vụ không thể phục hồi có thể quan trọng hơn hàng chục cảnh báo ít ảnh hưởng. Ngược lại, một cảnh báo thường xuyên nhưng không tác động tới SLI, không vi phạm invariant và có biện pháp kiểm soát đáng tin cậy có thể được xếp sau các rủi ro nghiêm trọng hơn.

Bài học này thuộc chương **Báo cáo và đánh giá** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách chuyển phát hiện kiểm thử thành rủi ro có thể đánh giá, chấm mức tác động và khả năng xảy ra, xét phạm vi lan truyền và độ tin cậy của bằng chứng, ưu tiên hành động sửa, xác định biện pháp giảm thiểu tạm thời, đặt owner/deadline và xác minh sau sửa. Mục tiêu là tạo một backlog cải thiện reliability có thứ tự rõ ràng, gắn với SLI/SLO, RTO/RPO, tính toàn vẹn dữ liệu và mức ảnh hưởng tới người dùng.

## 1. Vì sao cần ưu tiên hành động sửa?

Một báo cáo kiểm thử thường chứa nhiều phát hiện với mức độ khác nhau. Nếu xử lý theo thứ tự phát hiện hoặc theo mức độ dễ tái hiện, nhóm có thể dành thời gian cho lỗi ít rủi ro trong khi một điểm yếu nghiêm trọng vẫn tồn tại.

Ưu tiên giúp trả lời:
- Vấn đề nào có thể gây tổn hại lớn nhất nếu xảy ra?
- Vấn đề nào đang tác động tới người dùng hoặc SLO hiện tại?
- Vấn đề nào có thể làm mất dữ liệu, tạo duplicate hoặc phá invariant?
- Vấn đề nào có thể lan sang nhiều service hoặc dependency?
- Vấn đề nào có khả năng tái diễn cao trong điều kiện vận hành bình thường?
- Có biện pháp giảm thiểu nào cần áp dụng ngay trước khi sửa triệt để?
- Ai chịu trách nhiệm, khi nào phải hoàn tất và cần bằng chứng gì để đóng?

Không phải mọi phát hiện đều cần một bản sửa code. Có thể cần thay đổi cấu hình, giới hạn tải, điều chỉnh timeout/retry, bổ sung capacity, sửa runbook, cải thiện quan sát, thay đổi kiến trúc hoặc chấp nhận rủi ro có thời hạn. Điều quan trọng là quyết định phải dựa trên tác động và evidence, có owner và có cách kiểm chứng.

## 2. Bắt đầu từ phát hiện có bằng chứng

Trước khi xếp hạng, chuẩn hóa mỗi phát hiện thành một bản ghi có thể truy nguyên. Một cảnh báo hoặc biểu đồ bất thường chưa chắc đã là một lỗi đã được xác nhận.

Một phát hiện tối thiểu cần có:
- Finding ID duy nhất.
- Experiment ID, Run ID và Fault ID nếu có.
- Service, journey, dependency hoặc resource bị ảnh hưởng.
- Điều kiện tái hiện và workload profile.
- Hành vi quan sát được.
- Hành vi mong đợi hoặc contract bị vi phạm.
- SLI/SLO, RTO/RPO hoặc invariant liên quan.
- Bằng chứng: metric, log, trace, transaction ID, timeline hoặc reconciliation.
- Phạm vi dữ liệu và môi trường.
- Mức độ tin cậy của kết luận.
- Giới hạn hoặc phần chưa đo được.

### Phân biệt observation, finding và risk

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Observation | Dữ liệu quan sát được | Queue oldest age tăng từ 2 lên 18 phút |
| Finding | Hành vi không đáp ứng tiêu chí đã định | Task đã nhận không hoàn tất trong deadline |
| Risk | Hậu quả có thể xảy ra nếu điều kiện tiếp diễn hoặc tái diễn | Đơn hàng bị trễ, workflow hết hạn và cần xử lý bù |

Không nhảy thẳng từ observation sang risk nghiêm trọng nếu chưa có bằng chứng về quan hệ nhân quả. Có thể ghi risk là giả thuyết cần xác minh nếu evidence còn thiếu.

## 3. Xác định tác động theo người dùng và nghiệp vụ

Tác động nên được đánh giá theo kết quả mà người dùng hoặc hệ thống phụ thuộc nhận được, không chỉ theo metric nội bộ.

### Các chiều tác động

1. **Availability:** người dùng có thể thực hiện thao tác hay không?
2. **Latency:** thao tác có hoàn tất trong thời gian cam kết không?
3. **Correctness:** kết quả có đúng và giữ invariant không?
4. **Durability:** dữ liệu đã xác nhận có còn sau restart/failover/restore không?
5. **Freshness:** dữ liệu đọc có đủ mới để ra quyết định không?
6. **Completion:** workflow bất đồng bộ có hoàn tất trước deadline không?
7. **Recovery:** chức năng có phục hồi trong RTO và dữ liệu trong RPO không?
8. **Scope:** có bao nhiêu người dùng, tenant, region, service hoặc transaction bị ảnh hưởng?

Một vấn đề có thể tác động tới nhiều chiều. Ví dụ replica lag không chỉ làm dữ liệu stale; nếu consumer dùng trạng thái cũ để quyết định ghi, nó có thể gây lost update hoặc tạo giao dịch sai.

### Đánh giá phạm vi

Ghi rõ:
- Một request, một tenant hay toàn bộ service.
- Một instance, một zone hay nhiều region.
- Một operation type hay toàn bộ journey.
- Một dependency hay nhiều service downstream.
- Một khoảng thời gian ngắn hay kéo dài.
- Có khả năng lan rộng khi tải tăng hoặc khi failover không.

Không dùng số instance bị ảnh hưởng làm đại diện duy nhất cho tác động. Một instance xử lý toàn bộ giao dịch tài chính của một tenant có thể quan trọng hơn nhiều instance phục vụ một chức năng ít quan trọng.

## 4. Xem xét tính toàn vẹn dữ liệu như một yếu tố ưu tiên riêng

Các lỗi dữ liệu thường cần ưu tiên cao vì hậu quả có thể tồn tại sau khi service đã phục hồi.

Ví dụ:
- Acknowledged write bị mất sau failover.
- Một logical operation tạo hai payment effect.
- ACK được gửi trước khi business transaction commit.
- Event cũ ghi đè trạng thái mới.
- Reservation vượt capacity.
- Ledger không cân bằng.
- Workflow ở trạng thái unresolved mà không có quy trình đối soát.
- Replica hội tụ về trạng thái vi phạm invariant.

Đối với các phát hiện này, không nên giảm mức ưu tiên chỉ vì tỷ lệ xảy ra trong một lần thử thấp. Cần xét giá trị dữ liệu, khả năng đảo ngược, nghĩa vụ nghiệp vụ và thời gian phát hiện.

### Phân loại hậu quả dữ liệu

| Loại | Ví dụ | Hướng đánh giá |
|---|---|---|
| Mất dữ liệu | Giao dịch đã xác nhận không tồn tại sau restore | Xem RPO, durability và khả năng phục hồi |
| Trùng tác dụng phụ | Retry tạo hai lần thanh toán | Xem mức thiệt hại và khả năng compensation |
| Sai thứ tự | Version cũ ghi đè version mới | Xem invariant và phạm vi aggregate |
| Stale read | Replica trả dữ liệu cũ | Xem quyết định nghiệp vụ dựa trên dữ liệu đó |
| Partial workflow | Payment thành công nhưng order chưa cập nhật | Xem reconciliation và unresolved duration |
| Sai audit/provenance | Không truy nguyên được transaction | Xem khả năng điều tra và nghĩa vụ lưu vết |

Nếu chưa chứng minh được dữ liệu bị hỏng, ghi mức độ không chắc chắn và ưu tiên một bước xác minh có giới hạn. Không tự khẳng định data loss, nhưng cũng không bỏ qua dấu hiệu có thể dẫn tới data loss.

## 5. Đánh giá mức vi phạm SLI/SLO, RTO và RPO

Các mục tiêu đã thống nhất trước bài thử là cơ sở quan trọng để xếp hạng.

### SLI/SLO

Ghi:
- SLI nào bị ảnh hưởng.
- Target và actual.
- Measurement window.
- Số logical operation tốt/xấu.
- Error budget đã tiêu thụ.
- Thời gian và phạm vi vi phạm.
- Xu hướng: cải thiện, ổn định hay xấu dần.

Một vi phạm SLO lớn hoặc kéo dài thường cần ưu tiên cao hơn một dao động ngắn nằm trong error budget. Tuy nhiên, error budget không cho phép bỏ qua hard constraint về data correctness, security hoặc durability.

### RTO/RPO

- RTO vượt mục tiêu cho biết chức năng phục hồi chậm hơn yêu cầu.
- RPO vượt mục tiêu cho biết điểm dữ liệu phục hồi không đáp ứng giới hạn.
- RTO đạt nhưng RPO fail vẫn là một kết quả nghiêm trọng nếu dữ liệu đã xác nhận có thể mất.
- RPO đạt nhưng RTO fail có thể làm gián đoạn nghiệp vụ quá lâu.
- Business recovery chậm hơn technical recovery cho thấy bottleneck có thể nằm ở dependency, backlog hoặc reconciliation.

### Đánh giá theo mức vượt

Không chỉ ghi PASS/FAIL. Tính gap:
- Mức vượt tuyệt đối.
- Mức vượt tương đối nếu có ý nghĩa.
- Thời lượng vi phạm.
- Số người dùng hoặc operation bị ảnh hưởng.
- Khả năng tái diễn theo workload và topology.

Một RTO vượt 2 phút có thể là khác biệt nhỏ với một chức năng phụ, nhưng rất nghiêm trọng với hành trình có deadline cứng. Bối cảnh nghiệp vụ quyết định cách diễn giải.

## 6. Đánh giá khả năng xảy ra và tái diễn

Tác động cho biết hậu quả; likelihood cho biết khả năng điều kiện gây ra hậu quả xuất hiện trong môi trường thực tế.

Xem xét:
- Tần suất điều kiện kích hoạt.
- Lịch sử incident và near miss.
- Mức tải bình thường và peak.
- Xác suất dependency gặp lỗi.
- Thời gian lỗi có thể kéo dài.
- Khả năng retry storm hoặc cascading failure.
- Độ nhạy với clock skew, network jitter hoặc resource contention.
- Khả năng lỗi xuất hiện khi rollout, failover hoặc backup restore.
- Khả năng phát hiện trước khi tác động lan rộng.

Có thể dùng thang định tính:
- **Hiếm:** chỉ xuất hiện trong điều kiện bất thường khó gặp.
- **Ít khả năng:** có thể xảy ra nhưng cần nhiều điều kiện đồng thời.
- **Có thể:** điều kiện có thể gặp trong vận hành.
- **Thường gặp:** đã tái hiện hoặc có lịch sử xuất hiện.
- **Đang xảy ra:** có bằng chứng vấn đề hiện diện trong môi trường đang vận hành.

Không biến một lần fault injection thành xác suất sản xuất chính xác. Thử nghiệm chứng minh khả năng xảy ra theo điều kiện đã tạo; cần thêm dữ liệu vận hành để ước lượng tần suất.

## 7. Dùng ma trận tác động và khả năng xảy ra

Một ma trận đơn giản giúp thống nhất thảo luận. Ví dụ dùng thang 1–5 cho Impact và Likelihood:

| Điểm | Impact | Likelihood |
|---:|---|---|
| 1 | Không đáng kể, không ảnh hưởng journey/invariant | Hiếm |
| 2 | Ảnh hưởng nhỏ, có workaround rõ | Ít khả năng |
| 3 | Một phần journey bị suy giảm hoặc SLO bị ảnh hưởng | Có thể |
| 4 | Journey quan trọng bị gián đoạn, RTO/SLO có thể fail | Thường gặp |
| 5 | Data loss/corruption, vi phạm hard invariant hoặc diện rộng | Đang xảy ra hoặc tái diễn rõ |

Có thể tính điểm sàng lọc:

\[
Risk\ Score = Impact \times Likelihood
\]

Với thang 1–5, điểm nằm trong khoảng 1–25. Nhóm có thể đặt band nội bộ, ví dụ:
- 1–4: thấp.
- 5–9: trung bình.
- 10–16: cao.
- 17–25: rất cao.

Các band chỉ là ví dụ. Cần thống nhất theo bối cảnh và không coi điểm số là xác suất hay phép đo khoa học chính xác. Hai finding có cùng điểm có thể cần thứ tự khác nhau do một finding liên quan data integrity hoặc nghĩa vụ pháp lý.

### Không để phép nhân che khuất hard constraint

Một finding có Impact 5 và Likelihood 1 vẫn có thể cần xử lý trước nếu hậu quả là mất dữ liệu không thể phục hồi. Nên có quy tắc override cho:
- Acknowledged data loss hoặc nguy cơ mất dữ liệu không có bản sao.
- Vi phạm invariant tài chính hoặc nghiệp vụ cốt lõi.
- Split brain hoặc stale writer có thể ghi dữ liệu không thể hợp nhất.
- RPO/RTO bắt buộc bị vi phạm.
- Mất khả năng kiểm soát hoặc dừng fault.
- Rủi ro lan truyền diện rộng hoặc ảnh hưởng an toàn.

Ma trận giúp sắp xếp, nhưng quyết định cuối phải có giải thích.

## 8. Xét khả năng phát hiện và độ tin cậy của bằng chứng

Một lỗi có thể ít xảy ra nhưng khó phát hiện và tồn tại lâu. Khả năng phát hiện ảnh hưởng thời gian tác động và chi phí phục hồi.

Hỏi:
- Monitoring có phát hiện trước khi người dùng báo không?
- Alert có actionable và đúng severity không?
- Có metric trực tiếp cho invariant không?
- Có thể truy nguyên logical operation không?
- Telemetry có bị mất đúng lúc fault xảy ra không?
- Có thể phân biệt retry với logical completion không?
- Reconciliation có chạy tự động không?
- Bằng chứng có đủ để xác nhận nguyên nhân không?

### Confidence của finding

Đánh giá evidence:
- **Cao:** tái hiện được, nhiều nguồn độc lập khớp, có transaction-level proof.
- **Trung bình:** có metric/log hỗ trợ nhưng thiếu một phần trace hoặc đối soát.
- **Thấp:** chỉ có một tín hiệu gián tiếp hoặc một lần quan sát chưa tái hiện.

Confidence thấp không đồng nghĩa rủi ro thấp. Nếu hậu quả tiềm tàng nghiêm trọng, có thể ưu tiên một task xác minh ngắn trước khi quyết định remediation lớn. Ghi rõ điều gì sẽ làm confidence tăng hoặc giảm.

## 9. Đánh giá blast radius và khả năng lan truyền

Blast radius là phạm vi hệ thống hoặc người dùng có thể bị ảnh hưởng nếu lỗi xảy ra hoặc biện pháp sửa thất bại.

Xem xét:
- Service và dependency phụ thuộc trực tiếp/gián tiếp.
- Shared database, queue, cache hoặc network.
- Tenant, region và failure domain.
- Tác động tới control plane hoặc data plane.
- Retry amplification.
- Circuit breaker và bulkhead.
- Autoscaling hoặc resource contention.
- Khả năng cascading failure.
- Phạm vi rollback.

Một lỗi ở shared identity provider hoặc message broker có thể ảnh hưởng nhiều journey. Một lỗi trong một worker riêng lẻ có thể được cô lập. Tuy nhiên, nếu worker giữ lock chung hoặc xử lý partition nóng, phạm vi thực tế có thể lớn hơn.

### Tác động dây chuyền

Ví dụ dependency chậm:
1. Request giữ connection lâu hơn.
2. Connection pool cạn.
3. Request timeout và retry tăng.
4. Queue backlog tăng.
5. Worker giữ tài nguyên lâu hơn.
6. Autoscaler tăng replica nhưng database tiếp tục quá tải.
7. Các service khác dùng chung database bị ảnh hưởng.

Ưu tiên cần tính cả tác động trực tiếp và khả năng lan truyền qua chuỗi dependency.

## 10. Phân biệt remediation, mitigation và risk acceptance

Không phải mọi hành động đều loại bỏ nguyên nhân gốc.

- **Remediation:** sửa nguyên nhân để ngăn lỗi hoặc giảm xác suất/hậu quả một cách bền vững.
- **Mitigation:** giảm tác động tạm thời trong khi chờ remediation.
- **Detection improvement:** phát hiện sớm hơn hoặc rút ngắn thời gian xác định.
- **Recovery improvement:** giảm thời gian khôi phục hoặc giảm dữ liệu có thể mất.
- **Risk acceptance:** chấp nhận rủi ro có chủ đích bởi người có thẩm quyền, trong phạm vi và thời hạn xác định.

Ví dụ:
- Root cause: retry không giới hạn gây overload.
- Mitigation: đặt retry cap và backoff ngay.
- Remediation: thiết kế retry budget, idempotency và admission control.
- Detection improvement: alert theo retry amplification và queue age.
- Recovery improvement: runbook drain backlog có giới hạn.
- Risk acceptance: chỉ dùng khi residual risk được hiểu, có owner, expiry date và phê duyệt phù hợp.

Không gọi một workaround là root-cause fix. Báo cáo cần ghi rõ hành động nào giảm rủi ro ngay và hành động nào giải quyết nguyên nhân lâu dài.

## 11. Xếp thứ tự hành động sửa theo mức ưu tiên

Một quy trình thực hành:

1. **Bảo vệ trước:** xử lý nguy cơ mất dữ liệu, vi phạm invariant, split brain hoặc fault không kiểm soát.
2. **Khôi phục dịch vụ trọng yếu:** xử lý finding làm journey quan trọng fail SLO/RTO hoặc dependency chính không sẵn sàng.
3. **Ngăn lan truyền:** giới hạn retry, concurrency, queue growth, resource contention và blast radius.
4. **Giảm thời gian phục hồi:** sửa backup/restore, failover, fencing, runbook và reconciliation.
5. **Cải thiện quan sát:** bổ sung SLI, alert, trace correlation và evidence capture cho rủi ro khó phát hiện.
6. **Tối ưu dài hạn:** giảm resource waste, giảm flapping và cải thiện hiệu năng khi các rủi ro cấp cao đã được kiểm soát.

Thứ tự này là nguyên tắc sàng lọc. Nếu một finding đang gây outage thực tế, xử lý incident và containment theo quy trình vận hành có thể đi trước việc hoàn thiện phân tích.

### Bảng quyết định

| Finding | Tác động | Likelihood | Ưu tiên gợi ý | Hành động đầu tiên |
|---|---|---|---|---|
| Acknowledged write mất sau failover | Rất cao | Có thể | Khẩn cấp | Bảo vệ write path, xác minh durability và RPO |
| Retry storm làm dependency quá tải | Cao | Thường gặp | Rất cao | Giới hạn retry/concurrency, áp dụng backoff |
| Queue oldest age vượt deadline | Cao | Có thể | Cao | Giảm enqueue, tăng drain capacity có kiểm soát |
| Memory tăng liên tục trong soak test | Trung bình/cao | Có thể | Cao nếu có leak trend | Profile retained memory, kiểm tra lifecycle |
| Alert sai ngưỡng nhưng SLI chưa bị ảnh hưởng | Trung bình | Thường gặp | Trung bình | Sửa rule và xác minh alert |
| Dashboard thiếu label version | Thấp/trung bình | Thường gặp | Theo kế hoạch | Bổ sung metadata và correlation |

Bảng chỉ minh họa cách lập luận. Ưu tiên thực tế phải dựa trên target, evidence và phạm vi của hệ thống.

## 12. Xác định hành động đầu tiên và biện pháp containment

Với finding có rủi ro cao, hành động đầu tiên nên làm giảm khả năng gây hại trong khi nhóm điều tra nguyên nhân.

Ví dụ:
- Data corruption: dừng luồng ghi bị lỗi hoặc chuyển sang read-only theo runbook; giữ bản sao và evidence.
- Retry storm: giới hạn retry, thêm backoff/jitter và admission control.
- Queue backlog: giới hạn producer, phân loại poison message và tăng consumer theo capacity dependency.
- Stale leader: fence writer cũ và xác minh quyền ghi duy nhất.
- RTO fail: chuyển sang runbook recovery đã kiểm chứng hoặc giảm scope chức năng.
- RPO fail: điều chỉnh durability acknowledgement hoặc replication policy sau khi đánh giá latency/availability trade-off.
- Memory leak: giảm thời gian giữa các lần kiểm tra, giới hạn workload hoặc restart theo kế hoạch tạm thời nếu được runbook cho phép.

Containment phải có:
- Phạm vi chính xác.
- Owner thực hiện.
- Điều kiện kích hoạt và dừng.
- Tác động phụ.
- Thời hạn hiệu lực.
- Cách rollback.
- Evidence chứng minh containment hoạt động.

Không áp dụng một mitigation có thể làm mất dữ liệu hoặc mở rộng blast radius chỉ để làm dashboard xanh.

## 13. Chuyển finding thành action item có thể hoàn tất

Một action item cần mô tả kết quả mong đợi, không chỉ ghi “investigate” hoặc “improve reliability”.

Mỗi action nên có:
- Action ID liên kết Finding ID.
- Mô tả nguyên nhân hoặc giả thuyết.
- Thay đổi cần thực hiện.
- Rủi ro được giảm.
- Owner chịu trách nhiệm.
- Priority và deadline.
- Dependency và reviewer.
- Mitigation hiện tại.
- Acceptance criteria.
- Test scenario dùng để xác minh.
- Evidence cần lưu.
- Rollback plan nếu thay đổi gây regression.

### Ví dụ action item

~~~yaml
finding_id: REL-F-017
action_id: REL-A-042
title: Ngăn retry tạo duplicate payment khi response timeout
priority: P0
owner: payments-platform
risk: Duplicate side effect sau khi payment provider đã commit
mitigation:
  - Tra cứu trạng thái theo idempotency key trước retry
  - Tạm giới hạn retry cho lỗi kết quả chưa rõ
remediation:
  - Lưu idempotency result bền vững
  - Đối soát provider transaction trước khi replay
acceptance:
  - Một logical payment chỉ có một provider effect
  - Retry sau timeout trả lại kết quả đã lưu
  - Reconciliation không phát hiện duplicate
verification_run: REL-DR-RETRY-03
status: OPEN
~~~

Đây là ví dụ minh họa, không phải cấu hình cho hệ thống cụ thể. Owner và acceptance criteria phải được xác nhận bởi nhóm chịu trách nhiệm.

## 14. Đặt deadline theo mức rủi ro và thời gian phơi nhiễm

Deadline cần phản ánh thời gian tổ chức có thể chịu rủi ro, không chỉ độ phức tạp kỹ thuật.

Một cách phân loại tham khảo:
- **P0 / Immediate:** rủi ro đang gây tác động nghiêm trọng hoặc có thể gây mất dữ liệu/hard invariant. Containment ngay; remediation theo incident plan.
- **P1 / Urgent:** journey trọng yếu, SLO/RTO/RPO bị vi phạm hoặc có khả năng tái diễn cao. Có mitigation ngắn hạn và deadline gần.
- **P2 / Planned:** rủi ro có tác động vừa, có workaround và chưa lan rộng. Đưa vào sprint/maintenance window.
- **P3 / Backlog:** cải thiện nhỏ, ít tác động, không có dấu hiệu vi phạm mục tiêu. Theo dõi và xử lý theo năng lực.

Đây là ví dụ về taxonomy. Tổ chức có thể dùng tên severity khác. Cần ghi ngày hết hạn của mitigation và ngày review nếu action chưa hoàn tất.

### Thời gian phơi nhiễm

Một rủi ro có thể trở nên cấp bách hơn nếu:
- Có peak traffic sắp tới.
- Một dependency đang có lịch bảo trì.
- Một phiên bản sắp hết hỗ trợ.
- Backup/restore chưa được kiểm tra trong thời gian dài.
- Một campaign hoặc batch lớn sắp chạy.
- Có nhiều finding liên quan cùng một root cause.

Ưu tiên nên được xem lại khi bối cảnh thay đổi, không chỉ tại thời điểm báo cáo ban đầu.

## 15. Quản lý dependency và nhóm finding có cùng nguyên nhân

Nhiều finding có thể bắt nguồn từ một root cause chung. Sửa từng triệu chứng riêng lẻ có thể tốn công và không loại bỏ rủi ro.

Ví dụ:
- Timeout ở nhiều service.
- Retry rate tăng.
- Queue backlog kéo dài.
- Connection pool cạn.
- RTO tăng do drain chậm.

Các finding có thể cùng liên quan tới một dependency chậm hoặc thiếu admission control. Cần:
1. Gom finding theo dependency/root cause.
2. Xác định chuỗi nhân quả bằng timeline và trace.
3. Tách triệu chứng khỏi nguyên nhân.
4. Chọn một remediation có thể giảm nhiều rủi ro.
5. Giữ test case cho từng biểu hiện để tránh hồi quy.
6. Xác minh các service downstream không bị ảnh hưởng bởi bản sửa.

Không gộp hai finding chỉ vì chúng xuất hiện cùng lúc. Cần evidence về quan hệ hoặc ghi rõ giả thuyết đang kiểm tra.

## 16. Ưu tiên theo mức độ chắc chắn và giá trị của bước xác minh

Có lúc tác động tiềm tàng rất cao nhưng bằng chứng chưa đủ. Khi đó, hành động đầu tiên có thể là một test xác minh có giới hạn, thay vì triển khai một thay đổi lớn dựa trên giả định.

Ví dụ:
- Một transaction có vẻ biến mất sau failover nhưng chưa biết caller đã nhận success hay chưa.
- Memory tăng trong soak test nhưng chưa biết heap retained hay cache được phép giữ.
- Một alert báo dependency down nhưng request vẫn hoàn tất qua fallback.
- Replication lag cao nhưng chưa xác định có acknowledged write bị mất.

Ưu tiên verification task theo:
- Mức nghiêm trọng nếu giả thuyết đúng.
- Khả năng xác minh nhanh và an toàn.
- Mức độ evidence có thể thu được.
- Quyết định nào phụ thuộc vào kết quả.
- Rủi ro khi chờ thêm.

Verification không được dùng để trì hoãn containment khi đã có bằng chứng đủ mạnh về nguy cơ nghiêm trọng.

## 17. Xác minh bản sửa và đóng finding

Một finding chỉ nên đóng khi acceptance criteria đã đạt và evidence được lưu. Commit được merge hoặc deployment thành công không tự chứng minh rủi ro đã giảm.

### Quy trình xác minh

1. Liên kết action với Finding ID.
2. Ghi build/config/schema version mới.
3. Chạy lại scenario đã phát hiện lỗi.
4. Chạy regression test cho các đường đi liên quan.
5. Đo SLI/SLO, RTO/RPO hoặc invariant bị ảnh hưởng.
6. Kiểm tra side effect và dữ liệu sau run.
7. So sánh before/after trong điều kiện tương đương.
8. Xác minh mitigation có thể gỡ hoặc tiếp tục cần.
9. Ghi residual risk.
10. Owner/reviewer xác nhận và đóng finding.

### Before/after

| Chỉ số | Trước sửa | Sau sửa | Acceptance |
|---|---:|---:|---|
| Duplicate payment effect | 2 trong fault run | 0 | 0 duplicate |
| Recovery time | 34 phút | 16 phút | <= 20 phút |
| Oldest queue age | 28 phút | 6 phút | <= 10 phút |
| p99 latency | 3,2 giây | 1,7 giây | <= 2 giây |

Các giá trị chỉ minh họa. So sánh phải giữ workload, data set, build context và measurement window đủ tương đương. Nếu điều kiện khác, ghi rõ và không kết luận toàn bộ cải thiện là do bản sửa.

### Trạng thái finding

- OPEN: mới ghi nhận.
- TRIAGED: đã phân loại tác động/rủi ro.
- MITIGATED: đã có biện pháp giảm thiểu.
- IN_PROGRESS: đang thực hiện remediation.
- READY_FOR_VERIFY: thay đổi đã triển khai, chờ test.
- VERIFIED: acceptance criteria đạt.
- ACCEPTED_RISK: có phê duyệt, owner và expiry/review date.
- CLOSED: hoàn tất quy trình và evidence.
- REOPENED: lỗi tái diễn hoặc evidence mới cho thấy rủi ro còn tồn tại.

Không chuyển thẳng từ OPEN sang CLOSED chỉ vì không tái hiện được trong một lần thử.

## 18. Theo dõi residual risk và risk acceptance

Sau remediation, có thể vẫn còn rủi ro. Ví dụ RTO đã đạt nhưng RPO chỉ đạt với một loại failure; dependency ngoài tổ chức chưa có test; hoặc metric mới chỉ được thu thập ở một region.

Residual risk cần ghi:
- Rủi ro còn lại là gì.
- Scenario nào chưa được kiểm tra.
- Tác động và likelihood hiện tại.
- Mitigation đang áp dụng.
- Người có thẩm quyền chấp nhận.
- Ngày hết hạn hoặc review.
- Trigger buộc đánh giá lại.
- Evidence hỗ trợ quyết định.

Risk acceptance không phải cách đổi FAIL thành PASS. Báo cáo vẫn giữ kết quả test là FAIL hoặc PARTIAL, đồng thời ghi quyết định chấp nhận residual risk riêng.

## 19. Báo cáo backlog cải thiện reliability

Backlog nên giúp người đọc biết việc nào cần làm trước và vì sao.

Các trường nên có:
- Finding ID và Action ID.
- Title và mô tả tác động.
- Service/journey/dependency.
- Severity, impact, likelihood và confidence.
- SLI/SLO/RTO/RPO/invariant liên quan.
- Priority và lý do.
- Owner, reviewer và deadline.
- Mitigation và remediation.
- Dependency giữa action.
- Acceptance criteria.
- Verification run/evidence.
- Trạng thái và ngày cập nhật.
- Residual risk.

### Báo cáo tổng quan

Có thể tổng hợp:
- Số finding theo P0/P1/P2/P3.
- Số finding liên quan data integrity.
- Số finding vi phạm SLO/RTO/RPO.
- Finding quá hạn.
- Finding đang được mitigation.
- Finding chờ verification.
- Risk acceptance sắp hết hạn.
- Root cause xuất hiện ở nhiều service.
- Tỷ lệ action được xác minh thành công.

Không chỉ báo số finding đã đóng. Một backlog giảm vì finding bị gộp hoặc chấp nhận rủi ro có thể không đồng nghĩa reliability được cải thiện.

## 20. Ví dụ thực hành: chọn việc sửa sau một đợt reliability test

Một bài thử tạo tải và fault dependency phát hiện bốn vấn đề:

| Finding | Bằng chứng | Tác động |
|---|---|---|
| F-01: Retry payment sau timeout tạo duplicate | Hai provider transaction cho cùng logical payment ID | Sai dữ liệu tài chính |
| F-02: Queue backlog drain chậm | Oldest age 25 phút, deadline 10 phút | Workflow hoàn tất trễ |
| F-03: Memory tăng trong soak test | Heap sau GC tăng qua nhiều chu kỳ | Nguy cơ restart/OOM |
| F-04: Alert dependency quá nhạy | Alert firing nhưng fallback vẫn đáp ứng SLI | Nhiễu vận hành |

### Cách xếp hạng

**F-01** được ưu tiên khẩn cấp vì tạo duplicate side effect. Hành động đầu tiên là chặn retry mù và tra cứu trạng thái theo idempotency key. Remediation gồm lưu kết quả bền vững, kiểm tra provider transaction và chạy lại fault sau commit/trước response.

**F-02** được ưu tiên cao vì workflow vượt deadline. Mitigation có thể giới hạn producer hoặc điều chỉnh consumer concurrency trong capacity dependency. Remediation cần tìm bottleneck, partition skew hoặc retry amplification. Xác minh bằng goodput và oldest age, không chỉ queue depth.

**F-03** được ưu tiên theo mức tăng và headroom. Nếu retained heap tiếp tục tăng tới ngưỡng OOM trong thời gian vận hành dự kiến, nâng mức khẩn cấp. Kiểm tra heap profile, object retention và resource lifecycle qua nhiều chu kỳ; không kết luận leak chỉ từ RSS chưa giảm.

**F-04** được đưa vào kế hoạch cải thiện alert. Cần hiệu chỉnh threshold, duration và symptom signal, nhưng không để việc giảm alert làm mất khả năng phát hiện dependency failure thật. Chạy cả scenario lỗi thật và healthy fallback để kiểm tra false positive/false negative.

### Kế hoạch hành động mẫu

| Thứ tự | Action | Owner | Acceptance |
|---:|---|---|---|
| 1 | Ngăn duplicate payment và đối soát transaction | Payments team | Một logical payment có tối đa một provider effect |
| 2 | Khôi phục backlog trong deadline | Messaging team | Oldest age và goodput đạt target |
| 3 | Xác định và xử lý memory retention | Runtime team | Heap sau GC ổn định qua soak window |
| 4 | Hiệu chỉnh alert dependency | SRE team | Lỗi thật được phát hiện; fallback khỏe không tạo alert sai |

Owner ở đây chỉ là ví dụ theo chức năng. Trong dự án thực tế phải chỉ định người/nhóm cụ thể và deadline.

## 21. Những sai lầm thường gặp

**Xếp hạng theo số lần xuất hiện.** Một lỗi hiếm có thể gây hậu quả lớn. Xét impact và hard constraint.

**Xếp hạng theo độ dễ sửa.** Việc nhỏ dễ hoàn tất không nhất thiết giảm rủi ro lớn nhất. Bảo vệ data integrity và journey trọng yếu trước.

**Chỉ dùng điểm Risk Score.** Phép nhân có thể che khuất hard invariant. Dùng override và giải thích.

**Coi một lần fault injection là likelihood sản xuất.** Test chỉ chứng minh khả năng theo điều kiện đã tạo. Kết hợp lịch sử và telemetry.

**Gộp observation với root cause.** Metric bất thường chưa chứng minh nguyên nhân. Ghi finding, hypothesis và confidence riêng.

**Không có owner hoặc deadline.** Finding tồn tại nhưng không chuyển thành hành động. Mỗi action cần người chịu trách nhiệm và thời hạn.

**Chỉ ghi “investigate”.** Không có kết quả cụ thể để đóng. Viết câu hỏi cần trả lời và evidence cần tạo.

**Dùng mitigation như remediation.** Giảm tải tạm thời không loại bỏ nguyên nhân. Ghi rõ ngày hết hạn và kế hoạch sửa gốc.

**Đóng finding sau khi deploy.** Bản sửa có thể chưa xử lý fault path hoặc gây regression. Chạy lại scenario và đối soát.

**Chấp nhận rủi ro mà không có expiry.** Rủi ro có thể bị quên. Gắn owner và ngày review.

**Đánh giá sai memory leak.** RSS hoặc heap committed có thể được runtime giữ lại. Xem retained heap, trend và resource ownership.

**Chỉ nhìn metric tổng hợp.** Một tenant hoặc partition có thể chịu tác động riêng. Phân tầng theo journey, region và dependency.

## 22. Checklist ưu tiên hành động sửa theo tác động và mức rủi ro

### Chuẩn hóa finding

- [ ] Finding có ID, Run ID và scenario liên quan.
- [ ] Observation, finding và risk được phân biệt.
- [ ] Expected behavior và contract bị vi phạm được ghi.
- [ ] Evidence có nguồn và giới hạn rõ.
- [ ] Service, journey, dependency và blast radius được xác định.

### Đánh giá và ưu tiên

- [ ] Tác động availability, latency, correctness và durability được xét.
- [ ] Data loss, duplicate, stale write và invariant violation được xem riêng.
- [ ] SLI/SLO, error budget, RTO và RPO được đối chiếu.
- [ ] Likelihood dựa trên điều kiện kích hoạt và dữ liệu vận hành.
- [ ] Confidence và detectability được ghi.
- [ ] Risk score chỉ hỗ trợ sàng lọc, không thay thế judgment.
- [ ] Hard constraint có quy tắc override.
- [ ] Finding có thứ tự ưu tiên và lý do rõ.

### Hành động và xác minh

- [ ] Containment và remediation được phân biệt.
- [ ] Mỗi action có owner, deadline và dependency.
- [ ] Acceptance criteria đo được và liên kết finding.
- [ ] Có test scenario và evidence cần thu.
- [ ] Rollback/mitigation expiry được xác định.
- [ ] Bản sửa được kiểm tra bằng run tương đương.
- [ ] Data invariant và side effect được đối soát.
- [ ] Residual risk có owner, approval và review date.
- [ ] Finding chỉ đóng sau khi verification PASS.
- [ ] Backlog và trạng thái được cập nhật có truy nguyên.

Ưu tiên hành động sửa theo tác động và mức rủi ro giúp nhóm dùng nguồn lực vào những điểm có thể gây hậu quả lớn nhất cho người dùng và dữ liệu. Khi finding có evidence, tác động được đánh giá theo journey và invariant, likelihood được xem trong bối cảnh vận hành, hard constraint được bảo vệ, và mỗi action có owner cùng acceptance criteria, backlog reliability trở thành kế hoạch cải thiện có thể thực hiện và kiểm chứng thay vì một danh sách cảnh báo.
