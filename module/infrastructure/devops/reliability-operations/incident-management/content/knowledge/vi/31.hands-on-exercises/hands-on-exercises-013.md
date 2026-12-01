# Dọn môi trường thử nghiệm và xác nhận không còn tác động ngoài dự kiến

Một buổi game day có thể kết thúc khi nhóm đã đạt mục tiêu diễn tập, nhưng môi trường chưa chắc đã trở về trạng thái an toàn. Fault injector vẫn đang chạy, feature flag vẫn bật, consumer vẫn bị pause, traffic vẫn trỏ sang test endpoint, alert vẫn bị silence hoặc tài khoản tạm thời vẫn còn quyền truy cập. Dữ liệu synthetic có thể còn trong queue, database, object storage hoặc hệ thống của đối tác. Nếu chỉ xóa namespace thử nghiệm mà không kiểm tra các side effect này, buổi diễn tập đã kết thúc trên lịch nhưng rủi ro vận hành vẫn còn.

**Dọn môi trường thử nghiệm và xác nhận không còn tác động ngoài dự kiến** là năng lực kết thúc một bài thực hành/diễn tập bằng quy trình teardown có kiểm soát, khôi phục các cấu hình đã thay đổi, xử lý dữ liệu và tài nguyên tạm, thu hồi quyền truy cập, khôi phục monitoring và xác minh dịch vụ không còn chịu ảnh hưởng ngoài phạm vi. Người thực hiện phải biết chính xác tài nguyên nào thuộc exercise, thay đổi nào đã tạo ra, ai có quyền phê duyệt cleanup và bằng chứng nào chứng minh môi trường đã an toàn.

Cleanup không đơn giản là xóa mọi thứ có tên test. Có tài nguyên cần giữ để bảo toàn evidence; có dữ liệu cần đối soát trước khi xóa; có thay đổi phải rollback theo thứ tự; có hệ thống dùng chung không được tác động. Một quy trình tốt xác định inventory theo exercise ID, kiểm tra trạng thái thực tế, lập kế hoạch cleanup, thực hiện theo từng lớp, xác minh sau mỗi bước và chỉ kết thúc khi service owner xác nhận các recovery criteria.

Bài học thuộc chương **Bài thực hành** của module DEVOPS_INCIDENT_MANAGEMENT. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài thực hành này tập trung vào giai đoạn kết thúc exercise, khôi phục baseline và chứng minh không còn side effect ngoài dự kiến.

## Mục tiêu thực hành

Sau bài thực hành, người học có thể:

1. Xác định đầy đủ tài nguyên, thay đổi, dữ liệu và quyền truy cập được tạo trong một exercise.
2. Dùng exercise ID, owner, namespace, label và change record để xác định đúng phạm vi cleanup.
3. Phân biệt stop, rollback, reset, teardown, data reconciliation và recovery verification.
4. Lập thứ tự cleanup an toàn, tránh xóa evidence hoặc tạo thêm side effect.
5. Dừng inject, traffic generator và automation trước khi thu hồi hạ tầng.
6. Khôi phục routing, feature flags, network rules, scaling, consumers và alerting.
7. Xử lý test data, queue messages, external test transactions và temporary credentials.
8. Kiểm tra tài nguyên mồ côi, quyền còn sót, alert silence, webhook và chi phí.
9. Xác minh service health, business journey, data integrity và downstream dependencies.
10. Lập cleanup record có evidence, owner, ngoại lệ và xác nhận kết thúc.

## 1. Bối cảnh bài thực hành

Bạn là nhóm vận hành vừa hoàn tất một game day cho service checkout trong môi trường staging cô lập. Mục tiêu của exercise là kiểm tra phản ứng khi checkout suy giảm và payment adapter trả về trạng thái timeout/unknown. Để mô phỏng, nhóm đã tạo một số thay đổi:

- Tạo namespace và workload tạm có label theo exercise ID.
- Bật một fault injector tạo latency trên dependency test.
- Chạy traffic generator bằng synthetic account.
- Bật feature flag chỉ dành cho test tenant.
- Pause một consumer để mô phỏng backlog.
- Tạo message synthetic và một số record test trong database staging.
- Silence một alert trong cửa sổ diễn tập.
- Cấp temporary role cho người tham gia.
- Tạo dashboard, incident channel và artifacts có prefix EXERCISE.
- Đăng ký webhook tới mock payment provider.

Exercise đã kết thúc đúng thời gian. Người điều phối tuyên bố dừng inject. Tuy nhiên, nhóm chưa có bằng chứng rằng mọi thay đổi đã được hoàn nguyên, mọi message test đã được xử lý hoặc loại bỏ, quyền tạm đã thu hồi và alert đã hoạt động lại.

Nhiệm vụ của bạn là thực hiện cleanup theo kế hoạch, xác minh trạng thái sau cleanup và lập biên bản bàn giao cho service owner.

### 1.1. Phạm vi giả định

- Chỉ thao tác trên staging/sandbox được ghi rõ trong exercise plan.
- Mọi account, payment, order, message và customer data trong bài đều là synthetic.
- Không thực hiện thao tác lên production.
- Không gửi giao dịch thật tới payment provider.
- Không xóa evidence cần giữ cho debrief hoặc audit.
- Mọi hành động có side effect phải nằm trong cleanup plan đã được phê duyệt.

Nếu môi trường thực tế không khớp các giả định này, dừng lab và yêu cầu owner xác nhận scope trước khi thực hiện.

## 2. Phân biệt các hoạt động kết thúc exercise

Các từ thường được dùng thay thế nhau nhưng có ý nghĩa khác nhau:

| Hoạt động | Mục đích | Ví dụ |
|---|---|---|
| Stop | Ngăn exercise tiếp tục tạo hoạt động mới | Dừng inject/controller và traffic generator |
| Rollback | Hoàn nguyên một thay đổi về trạng thái trước đó | Tắt fault injection, trả routing về cấu hình cũ |
| Reset | Đưa một thành phần test về baseline đã xác định | Reset feature flag hoặc test fixture |
| Teardown | Thu hồi tài nguyên được tạo riêng cho exercise | Xóa namespace/workload tạm sau khi giữ evidence |
| Reconcile | Đối chiếu trạng thái và xử lý các operation/data chưa rõ | Đối chiếu payment test operations |
| Verify | Thu thập bằng chứng rằng cleanup và recovery đạt yêu cầu | Kiểm tra SLI, queue age, access và alert |
| Close out | Hoàn tất record, owner handoff và follow-up | Ký cleanup record, giao action còn mở |

Không thể teardown trước khi stop workload nếu workload vẫn đang tạo resource hoặc message. Không thể xóa test data trước khi xác nhận evidence đã được lưu và trạng thái operation đã được đối soát. Không thể tuyên bố recovery chỉ vì lệnh rollback trả exit code 0.

## 3. Nguyên tắc cleanup an toàn

### 3.1. Xác định scope trước khi thay đổi

Mọi tài nguyên cần gắn được với:

- Exercise ID.
- Service/environment/region.
- Namespace/project/account.
- Owner.
- Creation/change record.
- Cleanup action và expected end state.

Không xóa theo tên gần giống hoặc theo thời gian tạo nếu chưa chứng minh tài nguyên thuộc exercise. Tên resource có thể trùng với tài nguyên dùng chung.

### 3.2. Giữ evidence trước khi teardown

Trước khi xóa workload hoặc dữ liệu:

- Lưu timeline và decision log.
- Lưu injects, dashboard snapshots và test outputs cần thiết.
- Lưu resource inventory và labels.
- Ghi các thay đổi đã thực hiện.
- Lưu kết quả test và lỗi phát hiện.
- Ghi rõ dữ liệu nào cần retention và ai được phép truy cập.

Không giữ secret, token hoặc PII trong evidence. Redact dữ liệu nhạy cảm theo policy.

### 3.3. Thực hiện theo thứ tự phụ thuộc

Cleanup phải theo dependency graph. Ví dụ:

1. Dừng controller/injector và traffic generator.
2. Chặn việc tạo thêm test request/message.
3. Khôi phục fault injection và routing.
4. Khôi phục consumer/worker theo kế hoạch.
5. Đối soát dữ liệu và queue.
6. Thu hồi temporary access.
7. Xóa resource ephemeral sau khi evidence đã lưu.
8. Khôi phục alert/silence và monitoring.
9. Kiểm tra service/business outcome.

Thứ tự cụ thể tùy scenario. Nếu một bước phụ thuộc bước khác, ghi prerequisite rõ trong cleanup plan.

### 3.4. Ưu tiên thao tác idempotent và có thể kiểm tra

Một cleanup step tốt có thể chạy lại an toàn hoặc có cách xác định đã hoàn tất. Trước khi thực hiện, biết:

- Current state.
- Desired state.
- Action.
- Expected result.
- Verification query/check.
- Owner và rollback nếu cleanup gây lỗi.

Không chạy lặp một thao tác restore, replay hoặc delete chỉ vì chưa thấy kết quả ngay. Kiểm tra state trước khi retry.

### 3.5. Có người chịu trách nhiệm xác nhận

Người thực hiện command không nhất thiết là người có thẩm quyền xác nhận service đã phục hồi. Ghi rõ:

- Cleanup operator.
- Exercise Director hoặc coordinator.
- Service/platform owner.
- Data/Payment/Security owner khi liên quan.
- Người xác nhận cuối cùng.

## 4. Preflight: xác nhận bài diễn tập đã dừng

Trước khi cleanup, xác nhận exercise đã kết thúc và không còn controller nào phát inject.

### 4.1. Kiểm tra trạng thái exercise

- Exercise Director xác nhận stop/end.
- Controller xác nhận inject schedule đã disabled.
- Traffic generator đã dừng và không còn process chạy nền.
- Fault injection tool đã ngừng tạo lỗi.
- Không có nhánh scenario đang chờ thực thi.
- Participant biết exercise đã kết thúc.
- Kênh exercise không còn được dùng như kênh incident thật.

### 4.2. Kiểm tra incident thật

Nếu phát hiện tín hiệu production hoặc customer impact thật:

1. Dừng cleanup đang chạy nếu có nguy cơ ảnh hưởng hệ thống thật.
2. Thông báo Safety Lead và service owner.
3. Chuyển sang incident process chính thức.
4. Bảo toàn evidence và audit trail.
5. Chỉ tiếp tục cleanup các tài nguyên exercise khi Incident Commander/service owner xác nhận không ảnh hưởng ứng cứu.

Không để hoạt động dọn dẹp làm gián đoạn phản ứng với incident thật.

### 4.3. Chốt danh sách người thực hiện

Xác định ai đang giữ:

- Temporary admin role.
- Break-glass access được cấp cho exercise.
- Session hoặc token test.
- Quyền thay đổi feature flag/routing.
- Quyền truy cập namespace/project.

Thông báo thời điểm bắt đầu cleanup và kênh phối hợp. Không thu hồi quyền đang cần cho cleanup operator trước khi hoàn tất các bước phụ thuộc vào quyền đó.

## 5. Lập inventory theo Exercise ID

Inventory là danh sách đầy đủ những gì được tạo, thay đổi, tạm dừng hoặc silence trong exercise.

### 5.1. Nhóm tài nguyên cần kiểm tra

| Nhóm | Ví dụ |
|---|---|
| Compute/container | Namespace, pod, deployment, job, node pool tạm |
| Network/traffic | Route, ingress, DNS, firewall rule, service mesh fault |
| Configuration | Feature flag, environment variable, config map, parameter |
| Data | Synthetic row, object, snapshot, test schema, fixture |
| Messaging | Queue, topic, consumer group, offset, DLQ, paused worker |
| Identity/access | User, service account, role, token, temporary policy |
| Observability | Alert silence, dashboard, recording rule, synthetic monitor |
| Automation | Fault injector, load generator, scheduled job, webhook |
| External sandbox | Mock provider account, callback URL, test transaction |
| Collaboration | Exercise channel, incident record, temporary bridge |
| Cost/resource | Volume, snapshot, reserved capacity, temporary cluster |

### 5.2. Dùng nhãn và registry

Ví dụ metadata:

- exercise_id: DRILL-INC-004
- owner_team: checkout-reliability
- environment: staging
- created_by: exercise-controller
- expires_at: thời điểm dự kiến kết thúc
- cleanup_status: pending

Nếu tài nguyên không có label, dùng change record, audit log và owner confirmation để xác định. Không tự gán nhãn cho resource chưa rõ nguồn gốc rồi xóa theo label.

### 5.3. Phân loại inventory

Mỗi item có thể thuộc một trạng thái:

- Created: tạo mới cho exercise.
- Modified: tài nguyên có sẵn đã bị thay đổi.
- Paused/disabled: thành phần đã bị tạm dừng.
- External: tài nguyên ở sandbox/vendor khác.
- Evidence-only: cần giữ để phục vụ debrief/audit.
- Shared: tài nguyên dùng chung, cần owner phê duyệt.

### 5.4. Mẫu inventory

| Resource ID | Loại | Trạng thái trước exercise | Trạng thái hiện tại | Desired state | Owner |
|---|---|---|---|---|---|
| drill-004-ns | Namespace | Không tồn tại | Có workload test | Đã lưu evidence rồi xóa | Platform |
| checkout-fault-004 | Fault injector | Disabled | Enabled | Disabled | SRE |
| checkout-test-flag | Feature flag | Off | On cho test tenant | Off | Checkout |
| consumer-checkout-test | Consumer | Running | Paused | Running, lag bình thường | Messaging |
| silence-drill-004 | Alert silence | Không có | Active | Removed/expired | Observability |
| drill-004-role | Temporary role | Không tồn tại | Granted | Revoked | IAM |
| payment-fixture-004 | Mock endpoint | Không tồn tại | Active | Disabled | Payment |

Đây là inventory minh họa. Lab cần dùng đúng resource IDs trong môi trường giả lập được cấp.

## 6. Chụp trạng thái và baseline trước cleanup

Trước khi rollback hoặc teardown, ghi lại trạng thái hiện tại để có thể phân biệt side effect của exercise với trạng thái baseline.

### 6.1. Snapshot cần thu thập

- Resource list và labels.
- Feature flag/config values.
- Traffic routes và serving revision.
- Consumer state, offsets, queue depth/age.
- Test data counts và reconciliation state.
- Alert rules, silences và notification routes.
- IAM grants, temporary identities và session list.
- External webhook/test provider state.
- Service SLI/SLO và platform health.
- Cost/resource usage nếu có.

### 6.2. So sánh baseline

Baseline có thể lấy từ:

- Pre-exercise snapshot.
- Change record.
- Configuration repository.
- Infrastructure-as-code state.
- Service catalog.
- Dashboard đã được xác nhận.
- Owner-provided expected state.

Nếu không có baseline, ghi rõ uncertainty và yêu cầu owner xác nhận. Không tự đoán giá trị trước exercise.

### 6.3. Bảo toàn audit

Lưu:

- Ai đã thay đổi gì.
- Thời điểm thay đổi.
- Tool/API được dùng.
- Trạng thái trước và sau.
- Approval reference.
- Cleanup action.

Không xóa audit record cùng lúc với resource test.

## 7. Dừng automation và nguồn tạo tải

Đây thường là bước đầu tiên của teardown sau khi đã chốt inventory.

### 7.1. Dừng traffic generator

Xác nhận:

- Process/job không còn chạy.
- Không còn retry loop.
- Scheduled task/cron đã disabled.
- Không có client script chạy ở máy participant.
- Synthetic request rate trở về baseline.
- Không còn request mới đến mock provider.

Chỉ kill process không đủ nếu controller có khả năng khởi động lại job. Cần disable schedule/automation source trước, sau đó xác nhận không còn worker đang chạy.

### 7.2. Dừng fault injector

Kiểm tra:

- Latency injection.
- Packet loss hoặc network delay.
- CPU/memory stress.
- Dependency failure simulation.
- Chaos experiment schedule.
- Sidecar/proxy fault policy.
- Fault injection agent trên cluster/host.

Xác nhận cả control plane lẫn data plane. Controller báo “stopped” nhưng sidecar policy vẫn được áp dụng là chưa hoàn tất.

### 7.3. Dừng scheduled inject và webhook

- Disable future inject jobs.
- Hủy callback còn pending.
- Tắt mock webhook.
- Xóa subscription tạm nếu không còn cần.
- Kiểm tra dead-letter hoặc retry của webhook.

Giữ lại delivery log cần thiết trước khi xóa endpoint.

## 8. Khôi phục fault injection, routing và cấu hình

Các thay đổi có thể tồn tại ngoài workload tạm. Cần khôi phục từng lớp và xác minh effective state.

### 8.1. Network và traffic

Kiểm tra:

- Service route/ingress.
- DNS override.
- Traffic split/weight.
- Service mesh fault policy.
- Firewall/security group rule.
- Proxy configuration.
- Load balancer target.
- Egress route và test endpoint.

So sánh với approved baseline. Không đặt route về một giá trị “mặc định” nếu service owner đã có change khác trong lúc exercise.

### 8.2. Feature flag và configuration

Kiểm tra:

- Flag chỉ dành cho test tenant.
- Kill switch hoặc degradation mode.
- Retry budget/timeout override.
- Rate limit.
- Circuit breaker.
- Environment/config parameter.
- Dynamic config và remote config cache.

Khôi phục đúng giá trị trước exercise hoặc giá trị mới đã được change owner phê duyệt. Nếu có change production/staging khác xảy ra đồng thời, phối hợp owner trước khi ghi đè.

### 8.3. Scaling và capacity

Kiểm tra:

- Replica count.
- Autoscaling min/max.
- Reserved capacity.
- Node pool tạm.
- Resource quota.
- Worker concurrency.
- Connection pool overrides.

Không giảm capacity về baseline trước khi xác nhận traffic generator đã dừng và workload còn lại ổn định. Nếu service đang cần capacity cao hơn vì thay đổi hợp lệ khác, không ép trở về snapshot cũ.

### 8.4. Verify effective state

Đối chiếu:

- Desired configuration.
- Control plane reported state.
- Runtime state.
- User/business metrics.

Một config đã merge chưa chứng minh mọi instance đã nhận cấu hình. Một traffic rule đã update chưa chứng minh request thực tế đi theo route mong muốn.

## 9. Khôi phục queue, consumer và worker

Consumer bị pause hoặc message synthetic còn trong queue có thể gây tác động sau khi exercise kết thúc.

### 9.1. Kiểm tra trước khi resume

- Consumer group/partition nào bị pause?
- Offset có bị thay đổi không?
- Có message synthetic hoặc test-only event không?
- Có duplicate/retry/DLQ message không?
- Schema/handler có tương thích với message còn lại?
- Downstream đã sẵn sàng chưa?
- Có risk replay side effect không?

### 9.2. Phân loại message

- Synthetic message có thể xóa theo policy sau khi evidence được lưu.
- Message test đã được xử lý cần đối soát output.
- Message bị retry cần xác định có thể replay an toàn hay không.
- DLQ cần giữ để phân tích hoặc xử lý theo owner.
- Message không rõ nguồn gốc không được xóa chỉ vì xuất hiện trong cửa sổ exercise.

### 9.3. Resume consumer

1. Xác nhận traffic generator đã dừng.
2. Kiểm tra queue/topic và consumer config.
3. Xác định test message cần giữ, loại bỏ hoặc quarantine.
4. Owner phê duyệt replay/cleanup nếu có side effect.
5. Resume consumer theo runbook.
6. Theo dõi processing rate, oldest age, lag và DLQ.
7. Xác minh downstream outcome.

Không reset offset hoặc purge queue để làm dashboard sạch nếu chưa có approval và data reconciliation.

### 9.4. Điều kiện hoàn tất queue cleanup

- Consumer state đúng baseline/desired state.
- Backlog và oldest age đạt ngưỡng đã định.
- Không còn test message ngoài inventory.
- DLQ được xử lý hoặc có owner/expiry rõ.
- Không phát sinh duplicate side effect.
- Downstream đã xác nhận output hợp lệ.

## 10. Đối soát và dọn dữ liệu synthetic

Data cleanup phải bảo toàn evidence và tránh xóa nhầm dữ liệu thật.

### 10.1. Xác định nguồn dữ liệu

Inventory theo:

- Database/schema/table.
- Tenant/test account.
- Object storage bucket/prefix.
- Cache/key prefix.
- Search index.
- Event store.
- Queue/topic.
- Audit log.
- Mock provider fixture.

### 10.2. Dùng correlation và exercise ID

Ưu tiên record có exercise ID hoặc test tenant. Nếu chỉ có timestamp, correlation ID hoặc naming convention, cần kết hợp nhiều nguồn để xác minh. Không xóa mọi record trong khoảng thời gian diễn tập vì có thể có dữ liệu staging hợp lệ của nhóm khác.

### 10.3. Trước khi xóa

- Xác nhận record thuộc exercise.
- Lưu evidence cần retention.
- Đối soát logical operation và side effect.
- Xác định record có liên kết với downstream không.
- Xác định retention policy.
- Có approval từ Data/Service Owner nếu thao tác có tác động.
- Chạy preview/count trước.

### 10.4. Ví dụ truy vấn kiểm tra, không xóa

```sql
-- Chỉ kiểm tra số lượng record thuộc exercise trong schema test.
-- Thay schema/table/column bằng tên đã được owner xác nhận.
SELECT
    exercise_id,
    COUNT(*) AS record_count
FROM staging_test.payment_operations
WHERE exercise_id = 'DRILL-INC-004'
GROUP BY exercise_id;

-- Kiểm tra trạng thái logical operation trước khi cleanup.
SELECT
    final_status,
    COUNT(*) AS operation_count
FROM staging_test.payment_operations
WHERE exercise_id = 'DRILL-INC-004'
GROUP BY final_status;
```

Các truy vấn trên chỉ minh họa read-only inspection. Việc xóa/repair dữ liệu phải tuân thủ data owner approval, transaction strategy, retention và recovery policy.

### 10.5. Kiểm tra side effect ngoài database

Payment/order test có thể tạo:

- Email/SMS giả lập.
- Webhook callback.
- Notification event.
- Inventory reservation.
- Search/index update.
- Analytics event.
- Partner sandbox record.

Xóa record nguồn không tự động xóa side effect ở downstream. Cần đối soát theo logical operation ID và owner từng hệ thống.

## 11. Thu hồi temporary identity và quyền truy cập

Quyền tạm có thể tồn tại lâu hơn buổi diễn tập nếu không có expiry hoặc cleanup record.

### 11.1. Inventory identity

- Temporary user.
- Service account.
- IAM role binding.
- Kubernetes RoleBinding/ClusterRoleBinding.
- API token.
- SSH certificate/key.
- Cloud session.
- Break-glass grant.
- Test webhook secret.
- Vendor sandbox credential.

### 11.2. Thứ tự thu hồi

1. Xác định cleanup operator còn cần quyền nào.
2. Hoàn tất thao tác cần quyền đó.
3. Revoke temporary grants.
4. Invalidate session/token theo policy.
5. Rotate secret nếu đã bị lộ hoặc dùng chung không đúng phạm vi.
6. Kiểm tra access audit và active sessions.
7. Xác nhận không còn identity test có quyền ngoài dự kiến.

Không thu hồi quyền của cleanup operator giữa chừng khiến họ mất khả năng hoàn tất hoặc xác minh. Cũng không giữ quyền tạm chỉ vì tiện cho lần sau.

### 11.3. Kiểm tra quyền còn sót

Đối chiếu grant list trước và sau exercise. Nếu một role được thêm vào group dùng chung, cần xác định membership và session đã được cập nhật ở mọi lớp. Revoke ở một control plane có thể chưa vô hiệu hóa session đang tồn tại.

### 11.4. Không ghi secret vào cleanup record

Ghi credential ID/secret reference và hành động thu hồi, không ghi giá trị secret. Nếu phát hiện secret xuất hiện trong log/chat/artifact, xử lý như một security exposure theo policy.

## 12. Khôi phục monitoring, alerting và communication

Exercise thường silence alert hoặc tạo dashboard tạm. Những thay đổi này có thể che giấu incident thật nếu không được khôi phục.

### 12.1. Alert và silence

Kiểm tra:

- Silence có expiry tự động hay không.
- Silence nào được tạo theo exercise ID.
- Alert rule nào bị disable.
- Routing/notification có bị đổi không.
- Maintenance window có còn active.
- Synthetic monitor có bị pause.
- Escalation schedule có còn đúng.

Xóa silence exercise sau khi controller xác nhận đã kết thúc. Không xóa silence/maintenance window của change khác nếu chưa xác minh owner.

### 12.2. Dashboard và recording rules

- Khôi phục dashboard filter/default.
- Gỡ test-only panel nếu không còn cần.
- Đảm bảo recording rule và alert query không tham chiếu metric đã retire.
- Xác nhận telemetry pipeline nhận dữ liệu bình thường.
- Kiểm tra no-data không bị hiển thị thành zero.

### 12.3. Kênh communication

- Đánh dấu exercise channel là hoàn tất.
- Cập nhật incident record với nhãn EXERCISE/CLOSED.
- Không để status page/customer channel chứa nội dung giả lập.
- Thu hồi bridge/meeting link tạm nếu không còn cần.
- Lưu transcript theo policy và quyền truy cập.
- Thông báo kết thúc exercise cho các đội tham gia.

### 12.4. Kiểm tra bằng alert test

Nếu policy cho phép, dùng test notification hoặc synthetic alert có nhãn TEST để xác nhận:

- Rule evaluation hoạt động.
- Notification tới đúng route.
- On-call schedule đúng.
- Acknowledgement và escalation hoạt động.

Không tạo page giả trong production nếu chưa có quy trình test alert được phê duyệt.

## 13. Thu hồi tài nguyên ephemeral và external sandbox

Sau khi các dependency và evidence đã được xử lý, thu hồi tài nguyên chỉ phục vụ exercise.

### 13.1. Compute và container

- Namespace/project tạm.
- Deployment, Job, CronJob.
- Pod và service.
- Temporary node pool.
- Ephemeral volume.
- Container registry artifact nếu policy cho phép xóa.

Kiểm tra volume có chứa evidence hoặc snapshot cần retention trước khi xóa.

### 13.2. Cloud resource

- VM/instance.
- Load balancer.
- IP address.
- Security group/rule.
- Object storage prefix.
- Snapshot/image.
- Temporary database.
- Secret/config object.
- Reserved capacity.

### 13.3. External sandbox

- Mock payment provider.
- Webhook endpoint.
- Vendor test tenant.
- Synthetic email/SMS sink.
- Test DNS record.
- Callback subscription.

Nếu tài nguyên do vendor quản lý, owner cần xác nhận trạng thái từ phía vendor; không coi API request revoke là bằng chứng cuối nếu chưa có response/audit.

### 13.4. Dọn resource theo allowlist

Chỉ thu hồi resource có inventory entry, owner và cleanup action được duyệt. Không dùng wildcard rộng hoặc xóa toàn bộ tài nguyên có prefix chung nếu nhiều exercise/team có thể dùng prefix đó.

### 13.5. Kiểm tra orphan

Sau teardown, tìm:

- Resource còn label exercise ID.
- Resource không có owner.
- Volume/snapshot không còn attachment.
- Public IP hoặc load balancer không còn target.
- Temporary role binding.
- Scheduled job không còn owner.
- DNS/route/webhook còn trỏ tới test endpoint.
- Cost anomaly hoặc resource utilization bất thường.

## 14. Xác minh service sau cleanup

Cleanup chỉ hoàn tất khi xác nhận hệ thống trở về desired state và không có side effect ngoài dự kiến.

### 14.1. Kiểm tra theo lớp

| Lớp | Cần xác minh |
|---|---|
| Application | Health, error rate, latency, serving revision, feature flags |
| Traffic/network | Route, DNS, ingress, firewall, mesh policy |
| Compute | Workload, replica, autoscaling, resource quota |
| Dependency | Database, cache, broker, identity, provider |
| Queue/worker | Consumer active, lag, oldest age, DLQ, processing rate |
| Data | Synthetic records, reconciliation, invariants, downstream projections |
| Security/access | Temporary grants revoked, sessions invalidated, secrets safe |
| Observability | Alert active, silence removed, telemetry fresh, routing valid |
| External | Mock endpoint disabled, webhook/test transaction closed |
| Cost | Ephemeral resource removed, usage returned to expected range |

### 14.2. Service health không đủ

Một endpoint có thể healthy nhưng:

- Queue còn backlog.
- Payment operation còn unknown.
- Data projection chưa đồng bộ.
- Test tenant còn feature flag.
- Alert vẫn bị silence.
- Temporary credential vẫn hoạt động.

Vì vậy, xác minh phải bao gồm business journey, data integrity, downstream và security/access.

### 14.3. Stable observation window

Theo dõi service trong một khoảng thời gian phù hợp với traffic pattern và failure mode:

- SLI/SLO trở lại baseline/target.
- Không có error spike sau khi fault injection tắt.
- Queue age/lag ổn định.
- Không có retry storm hoặc duplicate side effect.
- Alert và synthetic monitor hoạt động.
- Telemetry freshness đạt.

Stable window không có một giá trị chung cho mọi service. Service owner cần xác định trước trong exercise plan hoặc recovery policy.

### 14.4. Kiểm tra ngoài phạm vi

So sánh region, tenant hoặc service không nằm trong exercise scope để phát hiện side effect lan rộng. Nếu thấy thay đổi ngoài dự kiến, dừng close-out và mở incident/change record phù hợp.

## 15. Tiêu chí xác nhận không còn tác động ngoài dự kiến

Một checklist có thể được dùng làm exit gate:

1. Không còn exercise injector, load generator hoặc scheduled inject hoạt động.
2. Không còn route, flag, network fault hoặc config override của exercise.
3. Consumer/worker ở desired state; queue và DLQ được xử lý hoặc có owner.
4. Synthetic data được đối soát và xử lý theo retention.
5. Không còn external test transaction/webhook đang hoạt động.
6. Temporary identity, role, token và session được thu hồi.
7. Alert, silence, notification route và synthetic monitor hoạt động đúng.
8. Resource ephemeral được xóa hoặc có owner/expiry exception.
9. Service SLI, business journey và downstream recovery criteria đạt.
10. Không có residual impact ngoài scope; ngoại lệ còn lại có owner và hạn.
11. Evidence đã lưu và cleanup record hoàn tất.
12. Service owner/Exercise Director xác nhận kết thúc.

Không đánh dấu PASS nếu một điều kiện critical chưa được kiểm tra. Dùng trạng thái PARTIAL/BLOCKED và ghi rõ việc còn lại.

## 16. Bài lab theo từng bước

Thực hiện bài tập trên một môi trường staging/sandbox được cấp riêng. Tất cả resource IDs dưới đây là tên giả lập để minh họa; thay bằng inventory do lab cung cấp.

### Bước 1 — Xác nhận stop và mở cleanup record

1. Nhận xác nhận exercise đã kết thúc từ Exercise Director.
2. Ghi cleanup operator, reviewer và service owner.
3. Tạo cleanup record với exercise ID DRILL-INC-004.
4. Xác nhận không có incident thật cần ưu tiên.
5. Ghi thời điểm bắt đầu cleanup và kênh phối hợp.

**Expected evidence:** exercise status là ended; cleanup record có owner, timestamp và scope.

### Bước 2 — Thu thập inventory và baseline

1. Lấy danh sách resource theo exercise ID.
2. Đối chiếu với change record và exercise plan.
3. Ghi resource created/modified/paused/silenced.
4. Chụp trạng thái feature flag, route, consumer, alert và IAM.
5. Lưu evidence cần retention.
6. Đánh dấu resource chưa rõ owner là unresolved; không xóa.

**Expected evidence:** inventory có resource ID, state, desired state, owner, cleanup action và verification.

### Bước 3 — Dừng nguồn tạo hoạt động

1. Disable scheduled inject.
2. Stop traffic generator.
3. Stop fault injector.
4. Disable webhook/mock callback.
5. Kiểm tra process/job còn chạy.
6. Theo dõi request/message rate trở về baseline.

**Expected evidence:** không có inject mới, traffic synthetic dừng và fault policy không còn effective.

### Bước 4 — Khôi phục config và traffic

1. Đối chiếu routing với baseline.
2. Tắt feature flag test tenant.
3. Gỡ network fault policy.
4. Khôi phục timeout/retry/rate limit override nếu có.
5. Kiểm tra autoscaling/replica count.
6. Xác minh runtime state, không chỉ desired config.

**Expected evidence:** config/route đúng desired state và business metric không còn phản ánh fault injection.

### Bước 5 — Xử lý queue và dữ liệu

1. Kiểm tra consumer pause state.
2. Phân loại message synthetic, retry và DLQ.
3. Đối soát logical operation và side effect.
4. Xin approval trước replay/delete/repair.
5. Resume consumer theo runbook.
6. Theo dõi oldest age, lag, processing rate và downstream.
7. Ghi dữ liệu chưa xử lý hết thành residual item có owner.

**Expected evidence:** consumer state đúng, backlog trong giới hạn và không còn unknown side effect không có owner.

### Bước 6 — Thu hồi identity và quyền

1. Xác định cleanup operator còn cần quyền gì.
2. Hoàn tất bước cần quyền đó.
3. Revoke temporary role/user/token/service account.
4. Invalidate session theo policy.
5. Kiểm tra access audit và role bindings.
6. Ghi credential exposure nếu phát hiện.

**Expected evidence:** không còn temporary access grant hoặc session ngoài policy.

### Bước 7 — Khôi phục monitoring

1. Remove exercise silence.
2. Enable alert rules và synthetic checks đã pause.
3. Khôi phục notification routing.
4. Kiểm tra telemetry freshness và dropped samples.
5. Gửi test notification theo policy.
6. Kiểm tra dashboard không còn filter/annotation gây hiểu nhầm.

**Expected evidence:** alert route hoạt động, silence exercise không còn và telemetry cập nhật.

### Bước 8 — Teardown resource ephemeral

1. Đối chiếu resource với allowlist.
2. Kiểm tra evidence/volume/snapshot retention.
3. Chạy preview/dry-run.
4. Review resource IDs và namespace/project.
5. Xin approval nếu có shared resource.
6. Thu hồi theo runbook đã phê duyệt.
7. Kiểm tra orphan resource sau teardown.

**Expected evidence:** resource tạm đã xóa hoặc có exception owner/expiry rõ.

### Bước 9 — Service recovery verification

1. Chạy synthetic journey test.
2. Kiểm tra SLI/SLO theo region và cohort.
3. Kiểm tra queue, data integrity và downstream.
4. Xác minh feature flag, route và dependency.
5. Theo dõi stable observation window.
6. Yêu cầu service/domain owner xác nhận.

**Expected evidence:** recovery criteria đạt và không có side effect ngoài scope.

### Bước 10 — Close-out và bàn giao

1. Hoàn thiện cleanup record.
2. Đính kèm evidence và kết quả verification.
3. Ghi exception/residual action.
4. Chỉ định owner và due date.
5. Ghi người xác nhận cuối.
6. Đóng exercise record theo policy.

**Expected evidence:** cleanup status là verified/closed hoặc blocked có lý do và owner.

## 17. Ví dụ lệnh kiểm tra an toàn

Các lệnh dưới đây chỉ minh họa cách inventory/preview trong môi trường lab. Không chạy trên production hoặc namespace dùng chung. Xác nhận context, namespace và exercise ID trước khi thao tác. Bài học không cung cấp lệnh xóa hàng loạt; hành động teardown thực tế phải dùng runbook và approval của môi trường.

### 17.1. Kiểm tra Kubernetes resources theo label

```bash
# Xác nhận context trước khi truy vấn.
kubectl config current-context

# Chỉ liệt kê resource có label exercise ID trong namespace lab.
kubectl get all -n checkout-drill-lab \
  -l exercise-id=DRILL-INC-004

# Kiểm tra resource types khác có thể không xuất hiện trong "get all".
kubectl get pvc,configmap,secret,role,rolebinding,networkpolicy \
  -n checkout-drill-lab \
  -l exercise-id=DRILL-INC-004
```

Trước khi dùng bất kỳ thao tác mutation nào, xác nhận context, namespace, label selector và resource owner. Một số resource cluster-scoped không nằm trong namespace; cần inventory riêng và approval riêng.

### 17.2. Kiểm tra trạng thái feature flag

```text
Exercise ID: DRILL-INC-004
Flag: checkout-drill-mode
Expected state: disabled
Scope: synthetic test tenant only
Verification:
- Control plane reports disabled
- Runtime instances have received the new configuration
- Synthetic journey no longer follows the exercise branch
```

### 17.3. Kiểm tra alert silence

```text
Silence ID: silence-drill-004
Match: service=checkout, environment=staging
Expected state: absent or expired
Verification:
- No active exercise silence remains
- Alert rule is enabled
- Notification route is valid
- Test notification is acknowledged
```

### 17.4. Preview cleanup

Một cleanup tool an toàn nên hỗ trợ preview/dry-run và chỉ hiển thị resource thuộc inventory được phê duyệt. Preview output cần được review trước khi thực hiện mutation:

```text
Cleanup preview
Exercise: DRILL-INC-004
Environment: staging
Namespace: checkout-drill-lab

Resources matched: 8
Resources outside inventory: 0
Shared resources: 0
Evidence retention blockers: 0

Action: PENDING_APPROVAL
```

Nếu preview cho thấy resource ngoài inventory, shared resource hoặc evidence blocker, không tiếp tục cleanup tự động.

## 18. Mẫu cleanup manifest

YAML dưới đây là mẫu quản lý trạng thái và owner. Nó không phải lệnh thực thi tự động. Các hành động destructive phải được ánh xạ sang runbook, approval và tool của tổ chức.

```yaml
cleanup:
  exercise_id: "DRILL-INC-004"
  service: "checkout"
  environment: "staging"
  status: "in_progress"
  coordinator: "Exercise Director"
  cleanup_operator: "Platform On-call"
  final_approver: "Checkout Service Owner"

  safety:
    production_mutation_allowed: false
    stop_phrase: "STOP EXERCISE"
    evidence_snapshot_complete: true
    real_incident_check: "clear"

  inventory:
    - id: "checkout-fault-004"
      type: "fault_injector"
      owner: "SRE"
      current_state: "enabled"
      desired_state: "disabled"
      action: "disable"
      verification: "fault policy absent and latency baseline restored"
      status: "pending"

    - id: "checkout-test-flag"
      type: "feature_flag"
      owner: "Checkout"
      current_state: "enabled_for_test_tenant"
      desired_state: "disabled"
      action: "restore"
      verification: "control plane and runtime both report disabled"
      status: "pending"

    - id: "consumer-checkout-test"
      type: "consumer"
      owner: "Messaging"
      current_state: "paused"
      desired_state: "running"
      action: "resume_after_queue_review"
      verification: "consumer active; lag and oldest age within target"
      status: "blocked_pending_data_review"

    - id: "silence-drill-004"
      type: "alert_silence"
      owner: "Observability"
      current_state: "active"
      desired_state: "absent"
      action: "remove"
      verification: "alert route and test notification pass"
      status: "pending"

    - id: "drill-004-role"
      type: "temporary_access"
      owner: "IAM"
      current_state: "granted"
      desired_state: "revoked"
      action: "revoke_after_operator_handoff"
      verification: "grant and active session absent"
      status: "pending"

  data_reconciliation:
    owner: "Payment Data Owner"
    synthetic_operations: 12
    confirmed_final_state: 12
    unresolved_operations: 0
    evidence_ref: "EXERCISE-RECON-004"
    status: "verified"

  service_verification:
    business_sli: "pass"
    queue_freshness: "pending"
    data_integrity: "pass"
    alert_delivery: "pending"
    access_review: "pending"
    stable_window: "not_started"

  exceptions: []
  final_signoff:
    service_owner: "pending"
    exercise_director: "pending"
    verified_at: null
```

Manifest phải phản ánh state thực tế. Không đánh dấu status verified chỉ vì action đã được gửi; cần bằng chứng từ verification field.

## 19. Mẫu cleanup verification record

```yaml
verification:
  exercise_id: "DRILL-INC-004"
  verified_at: "2026-12-10T12:00:00Z"
  verified_by: "Platform On-call"
  reviewer: "Checkout Service Owner"

  checks:
    - id: "CHK-01"
      area: "fault_injection"
      expected: "disabled"
      observed: "disabled"
      result: "pass"
      evidence: "fault-controller-audit-004"

    - id: "CHK-02"
      area: "feature_flag"
      expected: "disabled"
      observed: "disabled_on_control_plane_and_runtime"
      result: "pass"
      evidence: "flag-runtime-snapshot-004"

    - id: "CHK-03"
      area: "queue"
      expected: "consumer running and lag within target"
      observed: "consumer running; oldest age 18 seconds"
      result: "pass"
      evidence: "queue-dashboard-snapshot-004"

    - id: "CHK-04"
      area: "alerting"
      expected: "no exercise silence; route active"
      observed: "no active exercise silence; test page acknowledged"
      result: "pass"
      evidence: "paging-audit-004"

  residual_items: []
  overall_result: "pass"
  service_owner_signoff: "pending"
```

Verification record nên tham chiếu evidence ID hoặc canonical link; không nhúng credential hoặc raw sensitive data.

## 20. Tiêu chí nghiệm thu bài lab

Bài lab chỉ được coi là hoàn tất khi người học chứng minh được:

| Hạng mục | Điều kiện đạt |
|---|---|
| Exercise stop | Không còn inject, traffic generator hoặc fault automation |
| Inventory | Tất cả resource trong scope có owner và desired state |
| Configuration | Route, flag, network và scaling ở trạng thái được phê duyệt |
| Queue | Consumer/worker đúng state, backlog/DLQ có kết quả rõ |
| Data | Synthetic operation được đối soát, evidence được giữ theo policy |
| Access | Temporary identity/grant/session được thu hồi |
| Monitoring | Alert, silence, routing và telemetry hoạt động |
| Ephemeral resources | Đã teardown hoặc có exception được owner chấp thuận |
| Service health | SLI/business journey đạt recovery criteria |
| Residual impact | Không có side effect ngoài scope chưa được ghi nhận |
| Evidence | Có inventory, cleanup log và verification record |
| Sign-off | Service owner và Exercise Director xác nhận |

Nếu có residual item hợp lệ, bài lab có thể kết thúc ở trạng thái PARTIAL/BLOCKED theo policy, nhưng không được báo “không còn tác động” khi chưa chứng minh.

## 21. Xử lý ngoại lệ và cleanup bị chặn

Không phải mọi cleanup đều có thể hoàn tất ngay.

### 21.1. Các tình huống cần dừng

- Resource không xác định được owner.
- Resource có vẻ shared hoặc đang được sử dụng.
- Data operation chưa rõ final state.
- Evidence retention chưa được phê duyệt.
- Cleanup tool báo resource ngoài inventory.
- Temporary access cần cho một recovery task còn mở.
- Service metric chưa ổn định.
- Có incident/change mới đang diễn ra.

### 21.2. Ghi exception

Mỗi exception cần:

- Resource/side effect.
- Lý do chưa cleanup.
- Risk nếu để tồn tại.
- Compensating control.
- Owner chịu trách nhiệm.
- Due date/expiry.
- Approver.
- Cách verify khi xử lý xong.

Không để exception vô thời hạn. Nếu resource tạm cần giữ lại, phải có expiry hoặc review date.

### 21.3. Escalation

Escalate tới domain owner khi cleanup vượt authority hoặc có risk data/security. Nếu có impact thật, chuyển sang incident process. Nếu cleanup chỉ bị block vì thiếu access, xin đúng role theo quy trình; không dùng credential cá nhân khác hoặc bỏ qua audit.

## 22. Các lỗi thường gặp khi dọn môi trường thử nghiệm

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Xóa namespace trước khi dừng injector | Fault policy còn chạy hoặc resource được tạo lại | Dừng controller và automation trước |
| Xóa theo prefix rộng | Xóa nhầm resource của team khác | Inventory theo exercise ID và allowlist |
| Không lưu evidence | Mất dữ liệu debrief/audit | Snapshot và retention review trước teardown |
| Chỉ kiểm tra control plane | Runtime vẫn giữ config cũ | Verify effective state và business metric |
| Resume consumer ngay | Replay side effect hoặc xử lý message test | Reconcile queue/data trước khi resume |
| Purge queue để làm sạch dashboard | Mất message hợp lệ | Phân loại message, approval và evidence |
| Xóa record nguồn nhưng bỏ webhook | Side effect còn ở downstream | Đối soát toàn bộ logical operation |
| Thu hồi access quá sớm | Cleanup operator không thể hoàn tất | Handoff rồi revoke theo thứ tự |
| Quên alert silence | Incident thật bị che | Kiểm tra silence và test route |
| Tắt monitor test nhưng quên monitor chính | Blind spot kéo dài | Verify alert rule và telemetry freshness |
| Chỉ xem API health | Data/queue vẫn chưa phục hồi | Kiểm tra business journey và invariants |
| Không kiểm tra external sandbox | Webhook/transaction test còn hoạt động | Xác nhận trạng thái từ external owner |
| Bỏ orphan volume/snapshot | Tốn chi phí và giữ dữ liệu nhạy cảm | Inventory resource mồ côi và retention |
| Xóa audit log cùng resource | Mất khả năng truy vết | Giữ audit theo policy |
| Đánh dấu hoàn tất khi action mới gửi | Cleanup chưa thực sự hiệu lực | Đòi hỏi observed state/evidence |
| Không có owner cho residual item | Ngoại lệ bị bỏ quên | Giao owner, due date và expiry |

## 23. Tình huống thực hành

**Tình huống A — Fault injector đã dừng nhưng latency vẫn cao.** Controller báo stopped, dashboard vẫn cho thấy dependency delay.

*Yêu cầu:* Kiểm tra data-plane policy, sidecar, cache/config propagation và traffic generator còn chạy; không kết luận chỉ từ control-plane state.

**Tình huống B — Namespace có resource không mang exercise label.**

*Yêu cầu:* Đối chiếu audit/change record và owner; đưa vào unresolved inventory, không xóa theo phỏng đoán.

**Tình huống C — Consumer đã resume nhưng oldest message age tăng.**

*Yêu cầu:* Kiểm tra throughput, partition skew, retry/DLQ và downstream; giữ cleanup ở trạng thái partial cho tới khi freshness đạt.

**Tình huống D — Có 2 payment test operations unknown.**

*Yêu cầu:* Đối soát với mock provider/ledger, giữ evidence và không xóa record hoặc retry mù.

**Tình huống E — Temporary admin role đã revoke nhưng session vẫn active.**

*Yêu cầu:* Kiểm tra session/token invalidation và audit; phối hợp IAM owner.

**Tình huống F — Alert silence thuộc exercise đã hết hạn nhưng alert vẫn disabled.**

*Yêu cầu:* Kiểm tra rule state, notification route và config deployment; test notification sau khi khôi phục.

**Tình huống G — Cleanup preview khớp thêm shared load balancer.**

*Yêu cầu:* Dừng bước teardown, xác định dependency và xin approval; không xóa shared resource.

**Tình huống H — Feature flag đã off trong control plane nhưng tenant vẫn nhận behavior test.**

*Yêu cầu:* Kiểm tra cache/propagation/runtime instances và tenant targeting.

**Tình huống I — Test webhook còn retry callback.**

*Yêu cầu:* Dừng retry, đối soát delivery log, disable endpoint và xác nhận không còn callback pending.

**Tình huống J — Có orphan snapshot chứa dữ liệu test.**

*Yêu cầu:* Xác định owner, retention/evidence requirement và expiry trước khi xóa.

**Tình huống K — Synthetic email đã được gửi ra hộp thư ngoài sandbox.**

*Yêu cầu:* Dừng gửi tiếp, thông báo owner/privacy theo policy, xác định recipient và lưu evidence cần thiết.

**Tình huống L — Stable window chưa hoàn tất khi thời gian cleanup kết thúc.**

*Yêu cầu:* Ghi PARTIAL/BLOCKED, chỉ định owner theo dõi và không ký xác nhận no-impact.

**Tình huống M — Có change mới được deploy trong lúc exercise.**

*Yêu cầu:* So sánh baseline/change record, phối hợp change owner và tránh rollback đè lên thay đổi hợp lệ.

**Tình huống N — Dashboard sạch nhưng telemetry pipeline không gửi dữ liệu.**

*Yêu cầu:* Kiểm tra freshness, collector, scrape và no-data state; không coi zero/blank là healthy.

**Tình huống O — Một temporary role cần giữ để hoàn tất data repair.**

*Yêu cầu:* Chuyển owner/authority rõ ràng, giới hạn scope/expiry và thu hồi sau khi domain owner xác nhận.

**Tình huống P — Exercise kết thúc nhưng có dấu hiệu production incident thật.**

*Yêu cầu:* Dừng cleanup có nguy cơ ảnh hưởng, chuyển sang incident process và chỉ tiếp tục teardown khi Incident Commander/service owner cho phép.

## 24. Checklist cleanup và xác nhận no-impact

**Stop và preflight**

- [ ] Exercise Director xác nhận kết thúc.
- [ ] Controller/inject schedule đã dừng.
- [ ] Traffic generator/load job đã dừng.
- [ ] Đã kiểm tra không có incident thật cần ưu tiên.
- [ ] Cleanup operator, reviewer và service owner được xác định.

**Inventory và evidence**

- [ ] Có exercise ID và scope/environment chính xác.
- [ ] Inventory gồm resource created/modified/paused/silenced/external.
- [ ] Mỗi item có owner, current state, desired state và verification.
- [ ] Baseline và audit evidence được lưu.
- [ ] Evidence cần retention được bảo toàn.
- [ ] Resource ngoài inventory được giữ lại để xác minh.

**Rollback và teardown**

- [ ] Fault injection, automation và scheduled jobs đã tắt.
- [ ] Routing, feature flags, network và scaling đã khôi phục.
- [ ] Queue/consumer/DLQ được review trước khi resume hoặc purge.
- [ ] Synthetic data và side effect được đối soát.
- [ ] Temporary access/session/token được thu hồi đúng thứ tự.
- [ ] Alert silence/rules/routing được khôi phục.
- [ ] Ephemeral resources được teardown theo allowlist.
- [ ] External sandbox/webhook được xác nhận đã dừng.
- [ ] Orphan resource và cost được kiểm tra.

**Recovery verification**

- [ ] Application/service health đạt.
- [ ] Business journey và SLI/SLO đạt.
- [ ] Queue age/lag/DLQ trong ngưỡng.
- [ ] Data integrity/reconciliation đạt.
- [ ] Downstream và external dependencies không còn side effect.
- [ ] Monitoring/telemetry freshness hoạt động.
- [ ] Stable observation window hoàn tất.
- [ ] Region/cohort ngoài scope không bị ảnh hưởng.

**Close-out**

- [ ] Cleanup record có evidence và timestamp.
- [ ] Residual item có owner, risk, due date và expiry.
- [ ] Không còn critical blocker chưa xử lý.
- [ ] Service owner xác nhận trạng thái.
- [ ] Exercise Director ký close-out.
- [ ] Follow-up action được đưa vào backlog.

## Ghi nhớ

**Dọn môi trường thử nghiệm chỉ hoàn tất khi mọi thay đổi có inventory, được rollback/teardown theo đúng thứ tự và có bằng chứng xác nhận trạng thái thực tế.** Dừng nguồn tạo hoạt động trước, giữ evidence, đối soát queue và dữ liệu, khôi phục routing/config/monitoring, thu hồi quyền, dọn resource theo allowlist rồi kiểm tra lại business journey, data integrity và downstream.

Không xóa tài nguyên chưa rõ owner, không purge queue để làm dashboard sạch và không đánh dấu hoàn tất chỉ vì command trả thành công. Nếu còn residual impact hoặc stable window chưa đạt, ghi PARTIAL/BLOCKED với owner và thời hạn. Chỉ xác nhận không còn tác động ngoài dự kiến khi service owner có đủ evidence để ký bàn giao.
