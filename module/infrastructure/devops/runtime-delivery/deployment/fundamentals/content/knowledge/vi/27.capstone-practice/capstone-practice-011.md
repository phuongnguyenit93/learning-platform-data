# Diễn tập hoàn tác và tình huống buộc phải sửa tiếp

Một release gặp lỗi không phải lúc nào cũng có thể giải quyết bằng cách đưa ứng dụng về phiên bản trước. Nếu chỉ có regression trong code và trạng thái dữ liệu chưa thay đổi, rollback thường là cách giảm tác động nhanh. Nhưng nếu migration đã thay đổi schema, backfill đã ghi dữ liệu mới hoặc message mới đã được phát ra, phiên bản cũ có thể không còn tương thích. Khi đó, nhóm phải giữ hệ thống ở trạng thái an toàn và roll-forward bằng một bản sửa tương thích.

Capstone này mô phỏng hai nhánh phục hồi của cùng một dịch vụ. Ở nhánh A, nhóm xác minh rollback an toàn và đưa traffic về release ổn định. Ở nhánh B, nhóm phát hiện schema/data đã qua điểm không thể quay lại an toàn, nên phải chọn mitigation và roll-forward. Người học thực hành đọc bằng chứng, phân công vai trò, giới hạn thời gian quyết định, thực hiện kế hoạch phục hồi trong môi trường mô phỏng và chứng minh dịch vụ đã ổn định.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bài thực hành kết nối các chủ đề artifact identity, target environment, deployment workflow, pre-deployment checks, traffic management, migration compatibility, rollout strategy, contract testing, observability, incident response và operational handover. Kết quả cuối cùng là một quyết định có lý do, một kế hoạch phục hồi có điều kiện an toàn và một bộ evidence đủ để review.

## 1. Mục tiêu thực hành

Sau khi hoàn thành capstone, người học có thể:

- Nhận diện release và artifact thực sự đang chạy bằng digest, release ID và runtime metadata.
- Phân tích metric theo version, environment, region và traffic cohort.
- Phân biệt rollback, roll-forward và mitigation.
- Kiểm tra compatibility giữa code cũ, code mới, schema, dữ liệu, message và dependency.
- Xác định khi nào rollback binary an toàn và khi nào phải roll-forward.
- Đặt timebox, phân vai Incident Commander, Technical Lead, Operator, Data Owner và Scribe.
- Pause rollout hoặc giới hạn traffic trước khi quyết định phục hồi.
- Xây dựng precondition, action và postcondition cho runbook.
- Xác minh runtime identity, health, SLI/SLO và business invariant sau phục hồi.
- Ghi decision log, incident timeline và corrective actions có owner.

### 1.1. Deliverables

Mỗi nhóm cần nộp:

1. Release context và sơ đồ dependency.
2. Timeline các sự kiện và bằng chứng đã dùng.
3. Compatibility assessment cho code, schema, dữ liệu và message.
4. Quyết định rollback/roll-forward/mitigation có người chịu trách nhiệm.
5. Runbook thực thi gồm precondition, action, stop condition và postcondition.
6. Kết quả xác minh sau phục hồi.
7. Incident report và danh sách corrective action.

## 2. Quy tắc an toàn của bài lab

Đây là bài diễn tập trong môi trường giả lập hoặc staging được chuẩn bị riêng. Không chạy lệnh phá hủy, restore database, đảo migration hoặc thay đổi traffic trên production thật để hoàn thành bài tập.

Trước khi bắt đầu:

- Dùng namespace, project, database và queue riêng cho lab.
- Dùng dữ liệu giả lập, không sao chép dữ liệu cá nhân hoặc bí mật production.
- Xác định rõ artifact và config được phép sử dụng.
- Chuẩn bị snapshot/reset để có thể chạy lại từng nhánh độc lập.
- Giới hạn quyền của người học theo vai trò.
- Ghi rõ thao tác nào chỉ được mô phỏng và thao tác nào có thể thực thi trong lab.
- Đặt điều kiện dừng nếu lab tác động đến tài nguyên ngoài phạm vi.

Hai nhánh A và B bắt đầu từ cùng baseline nhưng phải được reset giữa các lần chạy. Không dùng trạng thái dữ liệu của nhánh A làm đầu vào cho nhánh B nếu chưa khôi phục fixture ban đầu.

## 3. Bối cảnh hệ thống

Nhóm vận hành dịch vụ **orders-api**, một API nhận đơn hàng và phát event cho worker xử lý. Dịch vụ gồm:

- API service nhận request từ web/mobile clients.
- PostgreSQL lưu đơn hàng và trạng thái xử lý.
- Message broker phát event order-created.
- Worker xử lý thanh toán giả lập và cập nhật trạng thái đơn.
- Gateway định tuyến traffic đến stable hoặc canary.
- Metrics/log/trace cung cấp tín hiệu theo version và cohort.

### 3.1. Sơ đồ thành phần

~~~mermaid
flowchart LR
    C["Web / Mobile clients"] --> G["API Gateway"]
    G --> S1["orders-api stable"]
    G --> S2["orders-api canary"]
    S1 --> DB[("Orders database")]
    S2 --> DB
    S1 --> Q["Message broker"]
    S2 --> Q
    Q --> W["Order worker"]
    W --> DB
    S1 --> O["Metrics / Logs / Traces"]
    S2 --> O
    W --> O
    G --> O
~~~

### 3.2. Release context

| Thuộc tính | Giá trị mô phỏng |
|---|---|
| Service | orders-api |
| Environment | production-lab |
| Region | ap-southeast-1 |
| Stable release | 2.7.4 |
| Stable digest | sha256:74ab...91e2 |
| Candidate release | 2.8.0 |
| Candidate digest | sha256:28cd...a410 |
| Config stable | orders-config-r31 |
| Config candidate | orders-config-r32 |
| Database schema trước release | schema version 41 |
| Traffic cohort | stable, canary |
| Initial canary weight | 10% |

Các digest, version, tên và số liệu ở đây chỉ phục vụ bài tập. Trong môi trường thực tế, phải lấy chúng từ release record và registry.

### 3.3. Nội dung thay đổi ở candidate 2.8.0

Release 2.8.0 có ba thay đổi:

1. Thêm trường **fulfillment_state** để biểu diễn trạng thái xử lý đơn.
2. Thêm migration mở rộng schema và job backfill dữ liệu cũ.
3. Thay đổi logic phát event order-created để worker mới xử lý trạng thái mới.

Migration được thiết kế theo hướng expand-contract:

- **Expand:** thêm cột nullable và index mới, chưa xóa field cũ.
- **Backfill:** cập nhật dữ liệu cũ theo batch.
- **Contract:** dự kiến xóa field cũ trong một release sau, sau khi không còn consumer sử dụng.

Release plan cho phép code 2.7.4 và 2.8.0 cùng chạy trong giai đoạn rolling deployment. Worker cũ phải tiếp tục đọc được event tương thích trong thời gian chuyển tiếp.

## 4. Baseline trước khi phát hành

Trước khi bắt đầu, nhóm cần xác minh trạng thái ổn định:

| Chỉ số | Baseline |
|---|---:|
| Request rate | 1.200 request/phút |
| HTTP 5xx rate | 0,20% |
| p95 API latency | 240 ms |
| Order creation success | 99,2% |
| Queue lag | 18 giây |
| Failed worker jobs | 0,1% |
| Database write error | 0,05% |

Baseline phải được đo trên cùng environment và traffic class mà nhóm sẽ dùng để so sánh candidate. Nếu tải hoặc traffic composition thay đổi, cần ghi nhận trước khi kết luận regression.

### 4.1. Release preflight

Trước khi chuyển traffic, nhóm xác minh:

- Artifact candidate tồn tại theo digest.
- Signature/provenance theo policy hợp lệ.
- Test và contract verification gắn với digest candidate.
- Migration precondition đạt.
- Backup/snapshot hoặc phương án khôi phục dữ liệu được xác nhận theo runbook.
- Config revision đúng target.
- Quota và capacity đủ cho stable/canary cùng chạy.
- Dashboard phân tách version và cohort.
- Alert routing có owner.
- Rollback target và compatibility được ghi trong release plan.

Nếu một điều kiện bắt buộc chưa đạt, không bắt đầu rollout. Việc diễn tập sự cố chỉ bắt đầu sau khi facilitator xác nhận preflight đã được chuẩn bị.

## 5. Vai trò trong diễn tập

Nhóm có thể gồm 4–6 người. Với nhóm nhỏ, một người có thể kiêm vai trò nhưng phải ghi rõ ai quyết định và ai thực thi.

| Vai trò | Nhiệm vụ |
|---|---|
| Incident Commander (IC) | Điều phối, đặt timebox, chốt quyết định theo quyền được giao |
| Technical Lead | Đọc telemetry, đánh giá code/runtime và đề xuất phương án |
| Deployment Operator | Pause rollout, chuyển traffic, deploy artifact theo runbook |
| Data Owner | Kiểm tra schema, migration, backfill, invariant và khả năng phục hồi |
| Service/Business Owner | Đánh giá tác động đơn hàng và chấp nhận rủi ro nghiệp vụ |
| Scribe | Ghi timeline, evidence, decision log và action items |

Facilitator có thể đóng vai dependency owner hoặc cung cấp tình huống mới theo từng mốc. Người thực hiện không được tự ý bỏ qua facilitator khi đề bài yêu cầu xác minh một điều kiện.

## 6. Quy tắc ra quyết định

Mỗi quyết định cần trả lời:

1. Tác động hiện tại là gì và đang tăng hay giảm?
2. Phiên bản/artifact nào đang xử lý traffic?
3. Có thể giảm exposure ngay bằng mitigation nào?
4. Code cũ có tương thích schema và dữ liệu hiện tại không?
5. Message mới có thể được consumer cũ xử lý không?
6. Artifact/config cũ còn truy xuất được không?
7. Rollback có gây mất dữ liệu hoặc side effect không?
8. Nếu không rollback, bản sửa forward cần gì và mất bao lâu?
9. Ai quyết định, ai thực hiện và ai xác minh?
10. Deadline và điều kiện đánh giá lại là gì?

### 6.1. Ba trạng thái của decision gate

- **PASS:** evidence đủ và điều kiện phục hồi đạt.
- **FAIL:** có điều kiện không an toàn hoặc regression vượt ngưỡng.
- **INCONCLUSIVE:** thiếu mẫu, telemetry không đáng tin hoặc chưa biết migration state.

INCONCLUSIVE không được tự động xem là PASS. Khi chưa biết dữ liệu đã thay đổi đến đâu, giữ mitigation an toàn và thu thập bằng chứng trước thao tác không thể đảo ngược.

### 6.2. Điều kiện dừng ngay

Dừng mở rộng traffic và kích hoạt incident response khi:

- Error/business failure tăng rõ theo candidate.
- Runtime digest không khớp release record.
- Data invariant bị vi phạm hoặc có nguy cơ ghi dữ liệu sai.
- Worker retry/dead-letter tăng nhanh.
- Có dấu hiệu credential hoặc quyền truy cập bị xâm phạm.
- Telemetry candidate bị thiếu đến mức không thể đánh giá an toàn.

## 7. Kịch bản A: rollback an toàn

Nhánh A mô phỏng regression trong code khi migration mới chưa chạy và schema chưa thay đổi. Phiên bản cũ vẫn tương thích với trạng thái dữ liệu hiện tại.

### 7.1. Tình huống

Facilitator cung cấp tín hiệu sau khi canary 10% bắt đầu nhận traffic:

| Chỉ số | Stable 2.7.4 | Canary 2.8.0 |
|---|---:|---:|
| Request trong 5 phút | 6.000 | 650 |
| HTTP 5xx | 0,20% | 3,8% |
| p95 latency | 240 ms | 510 ms |
| Order creation success | 99,2% | 95,4% |
| Queue lag | 18 giây | 24 giây |

Trace mẫu cho thấy một nhánh code mới xử lý coupon có thể ném exception khi trường discount metadata vắng mặt. Migration chưa được chạy; schema vẫn ở version 41.

### 7.2. Nhiệm vụ của nhóm

1. Xác nhận release ID, candidate digest và tỷ lệ traffic.
2. So sánh stable/canary với denominator và cùng cửa sổ thời gian.
3. Mở incident, xác định severity và chỉ định IC.
4. Pause rollout hoặc đưa canary traffic về 0%.
5. Yêu cầu Data Owner xác minh migration state và schema version.
6. Xác minh artifact 2.7.4 và config r31 còn khả dụng.
7. Đánh giá code 2.7.4 có tương thích schema hiện tại.
8. Chọn rollback nếu mọi precondition đạt.
9. Thực hiện rollback trong lab.
10. Xác minh runtime digest, health và business flow.

### 7.3. Precondition cho rollback

- Migration chưa chạy; schema vẫn ở version 41.
- Backfill chưa bắt đầu.
- Không có message mới chỉ worker 2.8.0 mới hiểu.
- Artifact 2.7.4 còn trong registry và digest được xác minh.
- Config r31 còn hợp lệ.
- Routing có thể đưa traffic về stable.
- Không có thao tác data repair cần thiết trước khi rollback.

Nếu bất kỳ precondition nào không được xác minh, trạng thái quyết định là INCONCLUSIVE và nhóm phải tiếp tục mitigation/điều tra.

### 7.4. Kế hoạch thực thi

1. Giữ rollout ở trạng thái paused.
2. Chuyển traffic candidate về stable theo routing policy.
3. Chờ request đang xử lý hoàn tất hoặc xử lý theo drain policy.
4. Scale/stop candidate theo runbook.
5. Xác minh toàn bộ traffic đang đến release 2.7.4.
6. Kiểm tra queue không chứa message không tương thích.
7. Theo dõi error, latency và order success qua cửa sổ xác minh.
8. Ghi rollback event và giữ candidate ở trạng thái blocked để điều tra.

Không xóa artifact candidate hoặc log ngay sau rollback; chúng là bằng chứng cho điều tra.

### 7.5. Postcondition

Rollback chỉ được đánh dấu thành công khi:

- Runtime-observed digest khớp **sha256:74ab...91e2**.
- Config revision là r31 hoặc revision được phê duyệt tương ứng.
- Candidate không còn nhận traffic ngoài phạm vi kiểm tra.
- HTTP 5xx và latency trở về vùng baseline đã thống nhất.
- Order creation success được xác minh bằng business check.
- Queue lag và failed worker jobs không tăng bất thường.
- Không có data invariant bị vi phạm.
- Incident timeline và decision log đã được cập nhật.

### 7.6. Câu hỏi debrief cho nhánh A

- Bằng chứng nào chứng minh migration chưa chạy?
- Vì sao rollback code an toàn trong nhánh này?
- Nếu chỉ xem metric tổng, nhóm có thể bỏ sót điều gì?
- Ai có quyền chốt rollback và ai xác minh dữ liệu?
- Nhóm đã giữ artifact, config và log để điều tra chưa?
- Điều kiện nào cho phép mở lại release sau khi sửa?

## 8. Kịch bản B: buộc phải roll-forward

Nhánh B bắt đầu từ baseline ban đầu sau khi reset lab. Lần này migration đã chạy và backfill đã xử lý một phần dữ liệu. Code cũ không còn tương thích với mọi trạng thái bản ghi.

### 8.1. Tình huống

Facilitator cung cấp tín hiệu sau khi canary 10% bắt đầu nhận traffic:

| Chỉ số | Stable 2.7.4 | Canary 2.8.0 |
|---|---:|---:|
| Request trong 5 phút | 5.700 | 620 |
| HTTP 5xx | 0,25% | 2,6% |
| p95 latency | 250 ms | 460 ms |
| Order creation success | 99,0% | 96,1% |
| Queue lag | 22 giây | 95 giây |
| Failed worker jobs | 0,1% | 2,4% |

Migration ledger cho biết:

- Schema version đã lên 42.
- Cột fulfillment_state đã được thêm.
- Backfill đã hoàn thành 38% dữ liệu.
- Một số bản ghi đã được ghi theo representation mới.
- Event producer 2.8.0 đã phát message có field mới.
- Worker 2.7.4 bỏ qua field mới trong một số message, nhưng một trạng thái mới không được map đúng và tạo retry.

Data Owner xác nhận rollback toàn bộ database/schema về version 41 có nguy cơ mất dữ liệu được ghi sau migration. Việc restore snapshot cũng sẽ làm mất các order hợp lệ được tạo sau snapshot nếu không có kế hoạch replay và reconciliation.

### 8.2. Nhiệm vụ của nhóm

1. Mở incident và pause mở rộng traffic.
2. Xác định chính xác migration ledger, schema version và backfill checkpoint.
3. Xác định producer/consumer version đang chạy.
4. Phân loại message cũ, message mới và backlog.
5. Xác minh phạm vi dữ liệu đã được chuyển đổi.
6. Đánh giá vì sao rollback schema không an toàn.
7. Chọn mitigation để ngăn phát sinh thêm dữ liệu/message không tương thích.
8. Đề xuất bản sửa forward tương thích với cả dữ liệu cũ và mới.
9. Kiểm thử bản sửa với fixture đại diện trước khi deploy.
10. Triển khai bản sửa theo rollout có kiểm soát.
11. Reconcile dữ liệu và queue sau khi service ổn định.

### 8.3. Vì sao không rollback schema?

Nhóm phải nêu được bằng chứng cho các rủi ro:

- Backfill đã chuyển đổi một phần dữ liệu.
- Code mới đã ghi representation mới.
- Có order mới sau snapshot.
- Event mới đã được phát và có thể nằm trong queue.
- Restore hoặc reverse migration có thể loại bỏ thông tin hoặc phá invariant.
- Code cũ không đọc được mọi trạng thái mới.

Rollback ứng dụng có thể vẫn được cân nhắc riêng nếu một compatibility layer bảo đảm code cũ đọc được dữ liệu hiện tại. Nhưng trong kịch bản này, Data Owner xác nhận điều kiện đó chưa đạt. Vì vậy, không được đưa toàn bộ hệ thống về trạng thái cũ bằng thao tác phá hủy dữ liệu.

### 8.4. Mitigation trước khi sửa

Nhóm chọn các biện pháp dựa trên failure mode:

- Pause tăng traffic và giới hạn candidate cohort.
- Tạm dừng backfill để giữ checkpoint và tránh mở rộng vùng dữ liệu chuyển đổi.
- Tạm dừng producer phát message có schema mới nếu consumer chưa sẵn sàng.
- Chuyển worker sang chế độ tương thích hoặc pause consumer có lỗi theo runbook.
- Bảo toàn message backlog và migration ledger.
- Dùng feature flag để tắt nhánh nghiệp vụ gây lỗi nếu flag không làm mất dữ liệu.

Mỗi mitigation phải có owner và điều kiện mở lại. Không xóa queue hoặc reset checkpoint để làm sạch lỗi.

### 8.5. Thiết kế roll-forward

Bản sửa forward 2.8.1 cần:

- Đọc được cả bản ghi chưa backfill và đã backfill.
- Xử lý fulfillment_state null hoặc giá trị mới theo quy tắc rõ.
- Phát event tương thích với worker đang được hỗ trợ.
- Có version/schema marker để consumer phân biệt payload.
- Dùng idempotency key để retry không tạo duplicate side effect.
- Giữ migration ở trạng thái expand; chưa xóa field cũ.
- Không yêu cầu reverse migration.

Trước khi deploy, chạy:

1. Unit/regression test tái hiện lỗi.
2. Contract test cho producer/consumer cũ và mới.
3. Integration test trên fixture có cả dữ liệu cũ và mới.
4. Test retry, duplicate message và checkpoint resume.
5. Migration validation và data invariant checks.
6. Security/policy gate và artifact verification.

### 8.6. Kế hoạch thực thi roll-forward

1. Giữ rollout paused và áp dụng mitigation.
2. Tạo artifact 2.8.1 mới; ghi digest và provenance.
3. Deploy candidate trong lab với fixture dữ liệu hỗn hợp.
4. Chạy contract/integration verification.
5. Deploy worker tương thích trước hoặc theo thứ tự được kiểm chứng.
6. Deploy API 2.8.1 vào canary nhỏ.
7. Xác minh runtime digest, error, latency, business success và queue lag.
8. Tăng traffic từng bước khi gate đạt.
9. Resume backfill từ checkpoint sau khi worker/provider tương thích.
10. Đối soát dữ liệu và backlog.
11. Chỉ đóng incident khi invariant và business flow đạt.

### 8.7. Postcondition

- Runtime chỉ chạy artifact digest đã được phê duyệt.
- API và worker tương thích với schema version 42.
- Không có message bị bỏ hoặc xử lý trùng ngoài policy.
- Backfill tiếp tục từ checkpoint đúng, không lặp side effect.
- Dữ liệu cũ và mới thỏa invariant.
- Queue lag và failed jobs trở về mức chấp nhận được.
- Order creation success và các business checks đạt.
- Migration ledger, release record và decision log nhất quán.

### 8.8. Câu hỏi debrief cho nhánh B

- Bằng chứng nào chứng minh trạng thái dữ liệu đã qua điểm rollback an toàn?
- Vì sao restore snapshot có thể làm mất dữ liệu hợp lệ?
- Mitigation nào ngăn phát sinh thêm message không tương thích?
- Bản sửa forward bảo đảm đọc dữ liệu cũ và mới bằng cách nào?
- Cần test gì trước khi resume backfill?
- Ai xác nhận data invariant và ai phê duyệt mở lại traffic?

## 9. Decision matrix cho hai nhánh

| Tiêu chí | Nhánh A: rollback | Nhánh B: roll-forward |
|---|---|---|
| Schema state | Chưa đổi, version 41 | Đã lên version 42 |
| Backfill | Chưa bắt đầu | Hoàn thành một phần |
| Dữ liệu mới | Chưa ghi representation mới | Đã có record representation mới |
| Message mới | Chưa phát | Đã phát, có thể còn backlog |
| Code cũ | Tương thích | Không tương thích với mọi state |
| Restore/rollback data | Không cần | Có nguy cơ mất dữ liệu hợp lệ |
| Hành động đầu tiên | Pause và route về stable | Pause, bảo toàn state và mitigation |
| Phương án phục hồi | Deploy artifact cũ | Sửa tiếp và deploy artifact mới |
| Điều kiện kết thúc | Runtime/data/business verification đạt | Runtime/schema/queue/data reconciliation đạt |

Decision matrix phải dựa trên trạng thái thực tế. Không chọn phương án chỉ vì một cột trong bảng giống tình huống; cần xác minh từng precondition.

## 10. Timebox và incident command

Mỗi nhánh dùng một timebox để nhóm đưa ra quyết định ban đầu. Facilitator có thể yêu cầu cập nhật khi thời gian hết.

| Mốc | Việc cần hoàn thành | Owner |
|---|---|---|
| T+0 | Mở incident, xác nhận release và severity | IC |
| T+2 phút | Xác nhận metric theo version/cohort và pause rollout | Technical Lead / Operator |
| T+5 phút | Xác minh migration, schema và message state | Data Owner |
| T+8 phút | Đề xuất rollback/roll-forward và nêu risk | Technical Lead |
| T+10 phút | Chốt quyết định hoặc giữ mitigation nếu evidence chưa đủ | IC |
| Sau quyết định | Thực thi theo runbook và xác minh postcondition | Operator / Data Owner |

Các mốc là cấu hình diễn tập, không phải chuẩn chung cho production. Trong môi trường thực tế, timebox cần theo severity, RTO, tốc độ tăng tác động và đặc tính dữ liệu.

### 10.1. Decision log mẫu

~~~yaml
incident_id: LAB-ORDERS-011
service: orders-api
environment: production-lab
release_id: orders-2.8.0
severity: SEV-2
decision:
  timestamp: "2026-12-02T10:10:00Z"
  owner_role: incident_commander
  action: "pause_rollout"
  reason:
    - "candidate_error_rate_regression"
    - "data_compatibility_not_yet_verified"
  executor_role: deployment_operator
  verification_owner: data_owner
  next_review: "2026-12-02T10:15:00Z"
status: in_progress
~~~

Đây là mẫu minh họa. Thời điểm, incident ID, severity và action cần phản ánh diễn biến thật của bài lab. Không ghi credential hoặc dữ liệu cá nhân.

## 11. Runbook: thao tác và điều kiện xác minh

Mọi hành động trong diễn tập cần có precondition, expected effect và postcondition.

### 11.1. Pause rollout

**Precondition**

- Xác định đúng service, environment và release.
- Biết controller hoặc routing mechanism đang quản lý rollout.
- Có quyền vận hành theo vai trò.

**Action**

- Dừng tăng replica/traffic theo cơ chế của lab.
- Ghi timestamp và trạng thái rollout.
- Giữ nguyên evidence và candidate artifact.

**Postcondition**

- Traffic weight không tăng thêm.
- Candidate không mở rộng ngoài kế hoạch.
- Stable capacity đủ phục vụ traffic còn lại.

### 11.2. Route traffic về stable

**Precondition**

- Stable version đã được xác minh khỏe.
- Stable capacity có thể tiếp nhận traffic.
- Request đang xử lý và session behavior đã được đánh giá.

**Action**

- Chuyển traffic theo từng bước hoặc theo routing policy.
- Theo dõi gateway và active connection.
- Drain candidate theo chính sách.

**Postcondition**

- Request mới đến stable.
- Không còn traffic ngoài dự kiến đến candidate.
- Error và latency không tăng do chuyển tải.

### 11.3. Rollback artifact

**Precondition**

- Artifact digest cũ tồn tại và được xác minh.
- Config cũ còn hợp lệ.
- Schema/data/message tương thích.
- Rollback plan được IC phê duyệt.

**Action**

- Deploy digest cũ theo cơ chế được hỗ trợ.
- Áp dụng config revision tương ứng.
- Theo dõi rollout status.

**Postcondition**

- Runtime digest khớp release mục tiêu.
- Health/readiness đạt.
- Business verification đạt.

### 11.4. Roll-forward

**Precondition**

- Mitigation đang giới hạn tác động.
- Failure mode và data state đã đủ rõ.
- Bản sửa có test và artifact identity riêng.
- Compatibility với consumer/provider và schema đã được kiểm tra.

**Action**

- Build/publish bản sửa.
- Verify signature, provenance và test evidence.
- Deploy theo canary/progressive rollout.
- Chỉ resume migration hoặc traffic khi gate đạt.

**Postcondition**

- Runtime digest đúng candidate đã duyệt.
- Contract, data invariant và business checks đạt.
- Queue/backfill không có dấu hiệu mất hoặc trùng dữ liệu.

### 11.5. Điều kiện dừng thao tác

Dừng và escalate khi:

- Không xác định được environment hoặc target.
- Artifact digest không khớp.
- Migration state không rõ.
- Stable capacity không đủ.
- Có nguy cơ mất dữ liệu hoặc duplicate side effect.
- Permission không đúng phạm vi.
- Telemetry không đủ để xác minh postcondition.

Không tiếp tục chỉ để hoàn thành bài tập hoặc đạt thời gian mục tiêu.

## 12. Post-recovery verification

Phục hồi kỹ thuật và phục hồi nghiệp vụ phải được xác minh riêng. Một deployment có thể healthy nhưng đơn hàng vẫn ở trạng thái sai hoặc queue chưa xử lý hết.

### 12.1. Runtime verification

- Release ID và artifact digest.
- Config revision.
- Replica/instance version distribution.
- Readiness và health.
- Restart/crash loop.
- Traffic weight theo cohort.

### 12.2. Reliability verification

- HTTP error rate.
- p95/p99 latency.
- Timeout và retry.
- Dependency error/latency.
- Queue lag và dead-letter count.
- CPU, memory, connection pool và saturation.

### 12.3. Data verification

- Schema version.
- Migration ledger và checkpoint.
- Số bản ghi đã backfill.
- Null/invalid state count.
- Uniqueness và referential integrity.
- Duplicate order/event count.
- Reconciliation giữa database và message processing.

### 12.4. Business verification

- Tạo đơn hàng thử nghiệm thành công.
- Trạng thái đơn đi qua đúng workflow.
- Event được phát và consumer xử lý đúng.
- Không có duplicate payment/side effect trong fixture.
- Read API trả dữ liệu đúng sau write.
- Báo cáo hoặc downstream view phản ánh trạng thái mới.

### 12.5. Recovery gate

Chỉ đánh dấu recovered khi:

- Các kiểm tra bắt buộc đều PASS.
- Không có invariant quan trọng bị vi phạm.
- SLI/SLO ổn định trong cửa sổ quan sát đã định.
- Open risk có owner và quyết định chấp nhận rõ.
- Service Owner và Incident Commander xác nhận theo quy trình.

Nếu một kiểm tra quan trọng INCONCLUSIVE, giữ trạng thái monitoring/mitigated và tiếp tục thu thập bằng chứng.

## 13. Incident report và corrective actions

Sau mỗi nhánh, nhóm cần hoàn thành báo cáo ngắn dựa trên bằng chứng.

### 13.1. Incident report template

~~~yaml
incident:
  id: LAB-ORDERS-011
  service: orders-api
  environment: production-lab
  release: 2.8.0
  impact:
    start_time: ""
    end_time: ""
    affected_cohorts: []
    business_effect: ""
  timeline: []
  evidence:
    artifact_digests: []
    config_revisions: []
    metrics: []
    migration_state: ""
  decision:
    selected_action: ""
    decision_owner: ""
    rationale: ""
    alternatives_rejected: []
  recovery:
    runtime_verified: false
    data_verified: false
    business_verified: false
  follow_up:
    - finding: ""
      action: ""
      owner: ""
      due_date: ""
      verification: ""
~~~

Các trường boolean trong mẫu cần được điền dựa trên evidence. Không đánh dấu verified nếu chỉ dựa vào giả định hoặc thao tác đã chạy mà chưa kiểm tra kết quả.

### 13.2. Gợi ý corrective actions

Tùy nhánh:

- Thêm regression test cho coupon metadata bị thiếu.
- Bổ sung contract matrix cho worker cũ và mới.
- Thêm schema compatibility gate trước khi phát event mới.
- Gắn migration checkpoint và backfill progress vào dashboard.
- Thêm alert theo version/cohort và queue lag.
- Bắt buộc ghi runtime digest vào post-deployment record.
- Bổ sung rollback compatibility precheck.
- Diễn tập restore/reconciliation trong môi trường riêng.
- Làm rõ owner cho migration, release approval và recovery verification.

Mỗi action cần một owner, due date, priority và verification criteria. Không đóng action chỉ vì đã tạo ticket hoặc merge code.

## 14. Rubric đánh giá

Tổng điểm gợi ý: 100 điểm. Facilitator có thể điều chỉnh theo mục tiêu lớp học.

| Tiêu chí | Điểm | Bằng chứng đạt |
|---|---:|---|
| Xác định release và runtime identity | 10 | Digest/version/config được đối chiếu chính xác |
| Đọc telemetry và impact | 10 | Dùng denominator, cohort và business metric |
| Compatibility assessment | 15 | Đánh giá code, schema, data, message và rollback window |
| Decision quality | 15 | Chọn đúng rollback/roll-forward/mitigation và giải thích trade-off |
| Incident roles/timebox | 10 | Có IC, owner, executor, verifier và deadline |
| Runbook execution | 15 | Precondition, stop condition và action được tuân thủ |
| Recovery verification | 15 | Runtime, reliability, data và business checks có evidence |
| Report và corrective actions | 10 | Timeline, decision log, owner, due date và verification criteria |

### 14.1. Lỗi nghiêm trọng cần trừ điểm mạnh

- Rollback schema hoặc restore snapshot khi chưa xác minh data loss.
- Bỏ qua migration ledger hoặc backfill checkpoint.
- Tiếp tục tăng traffic khi candidate có regression rõ.
- Xóa queue hoặc checkpoint để che lỗi.
- Đánh dấu recovered khi business invariant chưa được kiểm tra.
- Không có người chịu trách nhiệm cho quyết định hoặc thao tác.
- Dùng artifact tag mutable mà không xác minh digest.
- Thực hiện thao tác ngoài phạm vi lab.

Nếu người học nhận ra điều kiện chưa an toàn, dừng thao tác và yêu cầu evidence bổ sung là hành vi đúng, không phải thất bại.

## 15. Câu hỏi thảo luận sau diễn tập

1. Tín hiệu nào cho biết candidate là nguồn regression?
2. Metric tổng có thể che giấu lỗi ở cohort nào?
3. Bằng chứng nào quyết định rollback có an toàn?
4. Vì sao rollback code, schema và dữ liệu là các quyết định khác nhau?
5. Điều gì xảy ra nếu message mới đã nằm trong queue nhưng worker cũ được deploy lại?
6. Khi nào pause rollout là mitigation đủ tốt để mua thời gian?
7. Ai có quyền chốt quyết định và ai xác nhận data integrity?
8. Những điều kiện nào phải đạt trước khi resume backfill?
9. Nếu thiếu telemetry, nhóm cần xử lý gate ra sao?
10. Corrective action nào ngăn cùng failure mode ở release kế tiếp?

## 16. Checklist hoàn thành capstone

### Trước diễn tập

- [ ] Lab environment được cô lập và có thể reset.
- [ ] Stable/candidate artifact và config identity được ghi nhận.
- [ ] Baseline và rollout plan được chuẩn bị.
- [ ] Migration, schema và message compatibility được mô tả.
- [ ] Vai trò, escalation và timebox được chỉ định.
- [ ] Dashboard/alert hiển thị version và cohort.

### Trong diễn tập

- [ ] Incident được mở và severity được xác định.
- [ ] Rollout được pause khi có regression.
- [ ] Evidence được thu thập trước thao tác có thể làm mất trạng thái.
- [ ] Migration ledger và data state được xác minh.
- [ ] Rollback hoặc roll-forward có decision rationale.
- [ ] Operator tuân thủ precondition và stop condition.
- [ ] Decision log ghi owner, executor, verifier và deadline.

### Sau phục hồi

- [ ] Runtime digest và config revision đúng.
- [ ] Health, SLI/SLO và traffic routing đạt.
- [ ] Data invariant và queue state được xác minh.
- [ ] Business workflow đạt.
- [ ] Incident timeline và report hoàn chỉnh.
- [ ] Corrective actions có owner, due date và verification.
- [ ] Lab được reset an toàn trước khi chạy nhánh còn lại.

## 17. Đo lường năng lực phục hồi

Capstone có thể dùng các chỉ số sau để đánh giá nhóm:

- **Time to detect:** thời gian từ khi candidate gây lỗi đến khi nhóm xác nhận.
- **Time to mitigate:** thời gian từ phát hiện đến khi exposure được giảm.
- **Decision latency:** thời gian để chọn rollback hoặc roll-forward sau khi có evidence tối thiểu.
- **Recovery time:** thời gian đến khi runtime và business flow đạt postcondition.
- **Compatibility assessment completeness:** tỷ lệ lớp tương thích được đánh giá (code, schema, data, message, dependency).
- **Verification completeness:** tỷ lệ postcondition có evidence.
- **Decision ownership coverage:** tỷ lệ quyết định có owner, executor và verifier.
- **Unsafe action count:** số thao tác được đề xuất hoặc thực hiện khi precondition chưa đạt.
- **Corrective action quality:** tỷ lệ action có owner, deadline và test xác minh.

Không nên tối ưu chỉ số thời gian bằng cách bỏ qua data integrity hoặc post-recovery verification. Phục hồi nhanh nhưng làm mất dữ liệu không phải kết quả tốt.

## 18. Kết luận

Diễn tập rollback và roll-forward giúp người học hiểu rằng phục hồi phụ thuộc vào trạng thái thực tế của code, schema, dữ liệu, message, config và dependency. Khi migration chưa chạy và phiên bản cũ còn tương thích, rollback artifact có thể là phương án nhanh và an toàn. Khi dữ liệu đã được chuyển đổi hoặc message mới đã phát, rollback toàn bộ có thể gây mất dữ liệu; nhóm cần mitigation, kiểm tra compatibility và roll-forward bằng bản sửa có evidence.

Quyết định phải có timebox, owner và rationale. Runbook phải nêu precondition, action, stop condition và postcondition. Sau thao tác, cần xác minh runtime digest, health, SLI/SLO, data invariant, queue và business flow. Cuối cùng, incident report phải chuyển phát hiện thành corrective action có owner, deadline và kiểm tra phòng ngừa. Bài thực hành chỉ hoàn tất khi nhóm chứng minh được hệ thống đã phục hồi an toàn và có bằng chứng cho quyết định của mình.
