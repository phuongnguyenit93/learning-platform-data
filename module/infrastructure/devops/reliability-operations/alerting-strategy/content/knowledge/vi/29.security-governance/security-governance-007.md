# Ghi nhận lịch sử thay đổi và thao tác xác nhận cảnh báo

Khi một cảnh báo không được gửi tới đúng đội, bị tắt nhầm hoặc đóng trước khi dịch vụ phục hồi, câu hỏi đầu tiên thường là: ai đã thay đổi cấu hình, ai đã xác nhận cảnh báo, thao tác diễn ra lúc nào và trạng thái trước đó là gì? Nếu hệ thống chỉ giữ trạng thái hiện tại, đội vận hành khó dựng lại diễn biến và khó phân biệt lỗi kỹ thuật với thao tác quản trị.

Bài học này thuộc chương **An toàn và quản trị** của module `DEVOPS_ALERTING_STRATEGY` — thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Trọng tâm là ghi lại lịch sử thay đổi cấu hình cảnh báo và các thao tác xác nhận (acknowledge), bảo đảm mỗi hành động có danh tính, thời điểm, lý do và dấu vết liên kết; đồng thời phân biệt ACK với silence, resolve và đóng incident.

Sau bài học, bạn có thể:

- Xác định những thay đổi và thao tác cần được ghi vào audit trail.
- Thiết kế bản ghi sự kiện có actor, target, timestamp, before/after và correlation ID.
- Kết hợp lịch sử Git, deployment log, audit log của nền tảng và incident timeline.
- Phân biệt acknowledge, assign, silence, resolve và close.
- Áp dụng RBAC, phê duyệt, lưu trữ chống sửa đổi và kiểm soát dữ liệu nhạy cảm.
- Kiểm thử khả năng truy vết từ thay đổi cấu hình tới thông báo và thao tác của người trực.

## 1. Phân biệt lịch sử cấu hình, lịch sử alert và lịch sử incident

Ba loại lịch sử này trả lời các câu hỏi khác nhau và cần liên kết với nhau:

| Loại lịch sử | Nội dung | Câu hỏi cần trả lời |
|---|---|---|
| Configuration audit | Thay đổi alert rule, label, threshold, notification policy, contact point, quyền và silence | Ai thay đổi cấu hình nào, trước/sau ra sao, qua kênh nào và vì sao? |
| Alert state history | Các lần alert chuyển Normal, Pending, Firing, Recovering hoặc Resolved | Tín hiệu bắt đầu và kết thúc lúc nào? |
| Incident/action history | ACK, assign, comment, escalation, silence liên quan, resolve và close | Ai tiếp nhận, đã làm gì, quyết định nào được đưa ra và ai đóng sự cố? |

Ví dụ, một người trực acknowledge alert lúc 10:05, kỹ sư thay threshold lúc 10:12 và alert resolved lúc 10:20. Nếu chỉ xem state history, ta thấy alert đã hết nhưng không biết ai tiếp nhận hay threshold có thay đổi trong quá trình xử lý. Nếu chỉ xem Git, ta thấy cấu hình thay đổi nhưng không biết người trực đã xác nhận sự cố. Cần liên kết ba nguồn bằng alert fingerprint, incident ID, change ID hoặc correlation ID.

Lịch sử thay đổi và thao tác là một phần của kiểm soát vận hành. Nó hỗ trợ điều tra sự cố, đánh giá tác động của thay đổi, chứng minh tuân thủ và phát hiện hành vi bất thường. Audit trail chỉ có giá trị khi dữ liệu đáng tin cậy, có thể tìm kiếm và được bảo vệ khỏi việc sửa/xóa tùy tiện.

## 2. Xác định sự kiện nào cần ghi nhận

Hãy lập danh mục sự kiện theo rủi ro và tác động. Ít nhất cần xem xét:

| Nhóm | Sự kiện nên ghi | Ví dụ trường hợp cần điều tra |
|---|---|---|
| Alert rule | Tạo, sửa, xóa, enable/disable, đổi query, threshold, `for`, No Data behavior | Alert không firing sau khi điều kiện lỗi xuất hiện |
| Routing | Thay notification policy, matcher, thứ tự route, default contact point | Page bị chuyển sang kênh không có người trực |
| Contact point | Tạo, sửa, xóa integration, thay receiver, thay credential reference | Thông báo không tới đội hoặc tới sai người |
| Suppression | Tạo/sửa/xóa silence, mute timing, inhibition rule | Cảnh báo bị ẩn trong lúc sự cố diễn ra |
| Access control | Thay role, quyền folder, quyền datasource, service account hoặc token | Người không có nhiệm vụ thay đổi routing production |
| Deployment | Pull request, approval, commit, plan/apply, rollout, rollback | Cấu hình live khác với cấu hình đã review |
| Alert action | Acknowledge, unacknowledge nếu hỗ trợ, assign, reassign, comment, escalate, resolve, close | Không rõ ai tiếp nhận hoặc ai đóng incident |
| Governance | Thay retention, audit export, log sink, policy bảo vệ dữ liệu | Audit trail bị rút ngắn hoặc mất khả năng truy cập |

Không nhất thiết mọi thao tác đọc dashboard đều phải tạo audit event. Tập trung vào hành động có thể thay đổi hành vi cảnh báo, thay đổi quyền, làm gián đoạn thông báo hoặc thay đổi trạng thái incident. Nếu quy định nội bộ yêu cầu ghi cả truy cập dữ liệu nhạy cảm, đưa chúng vào danh mục riêng và giới hạn quyền xem log.

## 3. Thiết kế một audit event đầy đủ

Một bản ghi cần đủ thông tin để trả lời **ai, làm gì, với đối tượng nào, khi nào, ở đâu, vì sao và kết quả ra sao**.

Các trường thường dùng:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `event_id` | ID duy nhất của sự kiện | UUID |
| `occurred_at` | Thời điểm hành động xảy ra theo UTC | `2026-12-01T10:05:22Z` |
| `recorded_at` | Thời điểm audit sink nhận và ghi bản ghi | `2026-12-01T10:05:23Z` |
| `actor` | Người hoặc workload thực hiện | user ID, service account |
| `actor_type` | Loại danh tính | `human`, `service_account`, `automation` |
| `action` | Hành động chuẩn hóa | `alert.acknowledge`, `policy.update` |
| `target` | Đối tượng bị tác động | alert fingerprint, rule UID, contact point UID |
| `environment` | Phạm vi triển khai | `production`, `staging` |
| `result` | Kết quả | `success`, `denied`, `failed` |
| `reason` | Lý do hoặc ticket/change reference | `INC-4821`, nội dung ngắn |
| `before` / `after` | Giá trị trước và sau hoặc diff đã lọc | threshold 1% → 2% |
| `source` | Kênh thực hiện | UI, API, Terraform, GitOps |
| `request_id` / `correlation_id` | Liên kết với request, change hoặc incident | `CHG-2026-1042` |
| `client_context` | Ngữ cảnh kỹ thuật có kiểm soát | IP, user agent hoặc workload identity khi được phép |

Không phải mọi event đều có `before` và `after`. Một thao tác acknowledge có thể không thay đổi cấu hình; khi đó ghi trạng thái trước/sau của ACK, actor, alert fingerprint và incident ID. Với một thao tác bị từ chối, vẫn ghi `result=denied` cùng đối tượng và lý do chính sách nếu nền tảng cung cấp.

Ví dụ một sự kiện thay đổi threshold:

```json
{
  "event_id": "7b3f3d8e-5b8d-4a44-ae65-4d4b0d31d10f",
  "occurred_at": "2026-12-01T10:12:00Z",
  "recorded_at": "2026-12-01T10:12:01Z",
  "actor": "user:ops-184",
  "actor_type": "human",
  "action": "alert_rule.update",
  "target": {
    "type": "alert_rule",
    "uid": "checkout-error-rate",
    "name": "CheckoutErrorRateHigh"
  },
  "environment": "production",
  "result": "success",
  "reason": "CHG-2026-1042: điều chỉnh theo SLO đã duyệt",
  "before": {"threshold": 0.01},
  "after": {"threshold": 0.015},
  "source": "grafana-ui",
  "correlation_id": "CHG-2026-1042"
}
```

Giá trị trong ví dụ là giả lập. `occurred_at` và `recorded_at` được tách riêng để nhận ra log đến trễ hoặc hệ thống nguồn lệch giờ. Đồng bộ clock bằng NTP và lưu timestamp UTC để có thể so sánh sự kiện từ nhiều hệ thống.

## 4. Ghi nhận thao tác acknowledge một cách rõ nghĩa

**Acknowledge (ACK)** nghĩa là một người hoặc nhóm xác nhận đã tiếp nhận cảnh báo/incident và chịu trách nhiệm bước xử lý tiếp theo. ACK không chứng minh lỗi đã được khắc phục, không tự động làm alert resolved và không nhất thiết ngừng gửi notification.

Một thao tác ACK nên ghi tối thiểu:

- Alert fingerprint hoặc incident ID mà người trực xác nhận.
- Actor và vai trò của actor tại thời điểm thao tác.
- Thời điểm ACK theo UTC.
- Người/đội nhận trách nhiệm, nếu thao tác có assign.
- Reason hoặc ghi chú ngắn, có thể kèm change/incident reference.
- Trạng thái trước và sau, ví dụ `unacknowledged` → `acknowledged`.
- Nguồn thao tác và kết quả, kể cả khi bị từ chối.

Ví dụ một sự kiện ACK:

```json
{
  "event_id": "c84af41e-f7d0-4d9c-b8de-85caa44c44f1",
  "occurred_at": "2026-12-01T10:05:22Z",
  "actor": "user:oncall-27",
  "actor_type": "human",
  "action": "alert.acknowledge",
  "target": {
    "alert_fingerprint": "f4a9c2...",
    "incident_id": "INC-4821"
  },
  "environment": "production",
  "result": "success",
  "before": {"acknowledged": false},
  "after": {"acknowledged": true, "assignee": "team:payments"},
  "reason": "Đã nhận xử lý, đang kiểm tra dependency thanh toán"
}
```

Nếu nền tảng không có khái niệm ACK riêng, không giả lập ACK bằng cách thay đổi label tùy tiện hoặc tạo silence. Hãy dùng chức năng acknowledgement của incident/on-call system đang được tổ chức chọn, hoặc một workflow có trạng thái và audit event rõ ràng. Trong Prometheus Alertmanager chuẩn, silence là cơ chế tạm ngừng notification theo matcher và thời gian; nó không phải ACK và không lưu ý nghĩa “đã có người nhận xử lý” thay cho incident system.

## 5. Phân biệt ACK, silence, resolve và close

Các thao tác này có ý nghĩa và điều kiện khác nhau:

| Thao tác | Ý nghĩa | Có chứng minh lỗi đã hết? | Điều cần ghi |
|---|---|---|---|
| Acknowledge | Có người đã tiếp nhận | Không | Actor, thời điểm, assignee, reason |
| Assign / reassign | Chuyển trách nhiệm xử lý | Không | Người/đội cũ và mới, người thực hiện, lý do |
| Silence | Tạm ngừng notification cho alert khớp matcher trong khoảng thời gian | Không | Matcher, creator, reason, start/end |
| Mute timing | Không gửi notification trong lịch đã cấu hình | Không | Policy và lịch thay đổi, approver |
| Resolve alert | Điều kiện alert không còn firing theo rule | Có bằng chứng từ tín hiệu, nhưng cần xác nhận semantics | Alert state transition và timestamp |
| Close incident | Đóng hồ sơ xử lý trong incident platform | Chỉ khi quy trình xác nhận đã hoàn tất | Actor, resolution code, summary, liên kết alert |

Một người có thể ACK lúc 10:05, tạo silence bảo trì lúc 10:10 và resolve incident lúc 10:40. Ba hành động phải là ba event riêng, có liên kết cùng incident. Không ghi đè trạng thái ACK khi incident resolve; giữ lịch sử để biết ai đã tiếp nhận trước khi sự cố kết thúc.

Silence cần có phạm vi hẹp và thời hạn. Khi hết silence, notification có thể tiếp tục nếu alert vẫn firing. Resolve phải dựa trên điều kiện phục hồi hoặc quy trình xử lý được phê duyệt. Close incident nên ghi resolution summary và liên kết bằng chứng phục hồi; không coi ACK là lý do đủ để đóng.

## 6. Kết hợp Git history, deployment log và audit log nền tảng

Không có một nguồn lịch sử nào ghi được mọi hành động. Hãy kết hợp các nguồn:

| Nguồn | Bằng chứng tốt nhất | Giới hạn |
|---|---|---|
| Git / pull request | Ai đề xuất, ai review/approve, diff cấu hình và commit | Không chứng minh cấu hình đã được triển khai thành công hoặc ai sửa trực tiếp trên UI |
| CI/CD / Terraform state log | Plan, apply, pipeline identity, artifact và deployment result | Có thể không ghi thao tác UI/API ngoài pipeline |
| Grafana audit log / activity log | Hành động được thực hiện trong nền tảng, actor và target nếu tính năng hỗ trợ | Phạm vi, retention và field phụ thuộc phiên bản/edition/workspace |
| Alert state history | Trạng thái và thời điểm alert thay đổi | Không phải lịch sử ai sửa rule hay ai nhận incident |
| Incident/on-call timeline | ACK, assign, comment, escalation, resolve và close | Chỉ đầy đủ nếu mọi thao tác được thực hiện qua hệ thống đó |
| SIEM / centralized log | Tập trung, tương quan và cảnh báo hành vi bất thường | Phụ thuộc chất lượng nguồn và pipeline thu thập |

Git history không thay thế audit log runtime. Nếu một admin sửa contact point trực tiếp trên giao diện, commit gần nhất không phản ánh thao tác đó. Ngược lại, audit log UI có thể cho biết ai thay đổi nhưng không lưu review và lý do đã được phê duyệt trong pull request. Hãy dùng change ID hoặc deployment ID để nối các nguồn.

Trong Grafana/Grafana Cloud, các chức năng audit log, activity history và thời gian lưu có thể khác theo sản phẩm, phiên bản và gói dịch vụ. Xác minh khả năng thực tế của workspace trước khi dựa vào chúng cho yêu cầu kiểm toán. Nếu audit log nền tảng không bao phủ một loại thao tác, thu thập event từ API, provisioning pipeline hoặc identity provider theo chính sách tổ chức; không giả định mọi thay đổi đều tự động được ghi lại.

## 7. Bảo vệ audit trail khỏi sửa đổi và mất dữ liệu

Audit log có giá trị khi người thực hiện hành động không thể tùy ý xóa dấu vết của chính mình. Một kiến trúc thường gồm:

1. Nguồn phát sinh sự kiện: Grafana, identity provider, Git, CI/CD và incident platform.
2. Collector hoặc log forwarder chuyển event bằng kênh xác thực.
3. Kho tập trung tách quyền quản trị khỏi tài khoản vận hành cảnh báo.
4. Chính sách retention và archive theo yêu cầu nội bộ/pháp lý.
5. Cơ chế phát hiện mất log, thay đổi retention hoặc ngừng export.
6. Công cụ tìm kiếm và báo cáo chỉ cấp quyền theo vai trò.

Các kiểm soát quan trọng:

- Dùng tài khoản ghi (write-only/append-only) cho pipeline audit khi nền tảng hỗ trợ.
- Tách quyền sửa alert khỏi quyền xóa hoặc thay đổi audit log.
- Dùng immutable/WORM storage hoặc object lock khi yêu cầu mức chống sửa đổi cao.
- Mã hóa khi truyền và khi lưu; giới hạn người có thể đọc nội dung nhạy cảm.
- Đồng bộ thời gian và lưu cả thời điểm xảy ra lẫn thời điểm ghi nhận.
- Theo dõi log drop, collector backlog, export failure và dung lượng lưu trữ.
- Kiểm tra khả năng truy xuất và khôi phục bản archive định kỳ.

Hash chain hoặc chữ ký số có thể giúp phát hiện thay đổi trái phép, nhưng chỉ hữu ích nếu khóa ký được bảo vệ độc lập và quy trình xác minh được thực hiện. Không coi việc bật một trường `immutable=true` trong cấu hình là bằng chứng chống sửa đổi nếu người quản trị cùng quyền vẫn có thể xóa kho lưu trữ.

### Ví dụ mô hình lưu sự kiện append-only

Một kho audit có thể lưu event theo dạng JSON bất biến, mỗi event có ID và timestamp. Nếu dùng cơ sở dữ liệu quan hệ, có thể tổ chức bảng tối giản như sau:

```sql
CREATE TABLE audit_events (
  event_id UUID PRIMARY KEY,
  occurred_at TIMESTAMPTZ NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  actor TEXT NOT NULL,
  actor_type TEXT NOT NULL,
  action TEXT NOT NULL,
  target_type TEXT NOT NULL,
  target_id TEXT NOT NULL,
  environment TEXT,
  result TEXT NOT NULL,
  reason TEXT,
  before_state JSONB,
  after_state JSONB,
  source TEXT NOT NULL,
  correlation_id TEXT
);

CREATE INDEX audit_events_time_idx
  ON audit_events (occurred_at DESC);

CREATE INDEX audit_events_target_idx
  ON audit_events (target_type, target_id, occurred_at DESC);
```

Đây chỉ là mô hình dữ liệu minh họa, không tự tạo ra tính append-only. Cần dùng quyền database để tài khoản ứng dụng chỉ được `INSERT` và `SELECT` theo nhu cầu, không được `UPDATE` hoặc `DELETE`; quản trị viên kho lưu trữ phải tách biệt với người quản trị alert. Với yêu cầu kiểm toán cao, export sang kho immutable độc lập.

## 8. Giới hạn dữ liệu nhạy cảm trong audit record

Audit trail cần đủ chi tiết nhưng không nên trở thành nơi lưu bí mật hoặc dữ liệu cá nhân tràn lan.

- Không ghi password, API token, webhook secret, private key hoặc giá trị secret sau khi giải mã.
- Với thay đổi contact point, ghi tên secret reference hoặc fingerprint/metadata an toàn, không ghi URL có token nhúng.
- Lọc Authorization header, cookie, payload request và dữ liệu người dùng khỏi log.
- Chỉ lưu IP, user agent hoặc thông tin định danh khi có mục đích hợp lệ và chính sách retention phù hợp.
- Nếu cần lưu before/after của cấu hình, redact field nhạy cảm và giữ diff đã lọc.
- Phân quyền truy cập audit log; việc tìm kiếm log cũng có thể làm lộ thông tin vận hành.
- Quy định retention theo phân loại dữ liệu, yêu cầu kiểm toán và pháp luật áp dụng.

Nếu một thay đổi chứa secret, audit event vẫn nên ghi rằng secret reference đã được xoay hoặc cập nhật, ai thực hiện và version/fingerprint an toàn của secret. Không lưu giá trị bí mật cũ hoặc mới để “đủ bằng chứng”.

## 9. Phân quyền thao tác và quy trình phê duyệt

RBAC nên tách người xem, người ACK, người thay đổi cấu hình và người quản trị audit. Một ma trận tham khảo:

| Vai trò | Xem alert/history | ACK/assign/comment | Sửa rule/policy | Quản trị retention/audit |
|---|---:|---:|---:|---:|
| On-call responder | Có | Có trong phạm vi được giao | Không mặc định | Không |
| Service owner | Có | Có | Có qua quy trình review | Không |
| Alerting/platform admin | Có | Có khi được phân công | Có, có kiểm soát | Không mặc định |
| Security/audit reviewer | Có theo phạm vi | Không mặc định | Không | Đọc và kiểm tra audit |
| Audit storage admin | Theo nhiệm vụ | Không | Không | Quản trị kho, không được tự sửa event đã ghi |

Áp dụng least privilege: cấp quyền theo team/folder/environment, giới hạn service account và rà soát định kỳ. Các thao tác rủi ro cao như xóa contact point production, thay root notification policy, tắt audit export hoặc thay quyền admin nên cần approval thứ hai hoặc change ticket theo quy trình tổ chức.

Tài khoản automation cũng phải có danh tính riêng. Không dùng một token chung cho nhiều pipeline hoặc người dùng. Ghi `actor_type=automation`, service account, pipeline run ID và commit SHA để phân biệt thao tác tự động với thao tác người thật.

## 10. Truy vết một tình huống từ đầu tới cuối

Giả sử tỷ lệ lỗi checkout tăng và alert firing lúc 10:00. Người trực acknowledge lúc 10:05; sau khi điều tra, đội Payments thay notification threshold theo change đã duyệt lúc 10:12; metric phục hồi lúc 10:20 và incident đóng lúc 10:25.

Một timeline có thể được dựng lại như sau:

| Thời điểm UTC | Sự kiện | Nguồn bằng chứng |
|---|---|---|
| 10:00 | `CheckoutErrorRateHigh` chuyển Firing | Alert state history |
| 10:00 | Notification gửi tới `payments-oncall` | Notification log / contact point |
| 10:05 | On-call ACK `INC-4821`, assignee team Payments | Incident action history |
| 10:12 | Threshold thay từ 1% lên 1,5% theo `CHG-2026-1042` | Grafana audit log + PR + deployment log |
| 10:20 | Alert chuyển Resolved sau khi SLI ổn định | Alert state history |
| 10:20 | Resolved notification được gửi | Notification log / integration receiver |
| 10:25 | Incident `INC-4821` đóng với resolution summary | Incident timeline |

Khi điều tra, không chỉ đọc timeline theo thời gian. Hãy kiểm tra quan hệ giữa các event: thay đổi threshold có đúng change ID và approval không; actor ACK có thuộc lịch trực không; resolved notification có dùng cùng incident key không; incident close có ghi resolution code và bằng chứng phục hồi không.

## 11. Truy vấn và báo cáo audit hữu ích

Một số báo cáo định kỳ có thể giúp phát hiện rủi ro:

- Thay đổi root policy hoặc contact point production trong khoảng thời gian chọn.
- Thao tác disable alert rule hoặc tạo silence có thời hạn dài.
- ACK nhưng không có assign, comment hoặc tiến triển trong SLA.
- Incident được đóng thủ công khi alert vẫn firing.
- Thay đổi quyền admin, service account hoặc audit retention.
- Thay đổi được thực hiện trực tiếp qua UI/API nhưng không có change ID hoặc commit liên quan.
- Pipeline audit không nhận event trong khoảng thời gian dự kiến.

Ví dụ SQL tìm các thay đổi policy production trong 24 giờ gần nhất:

```sql
SELECT
  occurred_at,
  actor,
  action,
  target_id,
  reason,
  result,
  correlation_id
FROM audit_events
WHERE environment = 'production'
  AND action IN (
    'notification_policy.create',
    'notification_policy.update',
    'notification_policy.delete'
  )
  AND occurred_at >= now() - interval '24 hours'
ORDER BY occurred_at DESC;
```

Ví dụ này giả định event được chuẩn hóa vào schema ở phần trước. Trong thực tế, tên action và field phải theo taxonomy của hệ thống. Báo cáo cần có owner xử lý event bất thường, tránh tạo dashboard mà không có quy trình phản hồi.

## 12. Kiểm thử audit trail và thao tác ACK

Hãy kiểm thử cả sự kiện thành công, bị từ chối và lỗi ghi log:

1. **Thay đổi cấu hình:** sửa một threshold trong môi trường test; xác nhận audit event có actor, target, before/after, source, reason và correlation ID.
2. **Thay đổi qua automation:** chạy pipeline provisioning; xác nhận log có service account, pipeline run ID và commit SHA.
3. **Thay đổi bị từ chối:** tài khoản không đủ quyền thử sửa policy; xác nhận thao tác denied được ghi nhận nếu nền tảng hỗ trợ.
4. **Acknowledge:** tạo alert test, ACK bằng người trực; xác nhận event ghi đúng alert/incident, actor, thời gian và assignee.
5. **Reassign:** chuyển trách nhiệm sang đội khác; xác nhận cả owner cũ và owner mới được lưu.
6. **Silence:** tạo silence có lý do và thời hạn; xác nhận matcher, creator, start/end được ghi riêng, không bị nhầm thành ACK.
7. **Resolve và close:** phục hồi metric, nhận resolved notification và đóng incident; xác nhận từng event có trạng thái và timestamp riêng.
8. **Redaction:** thay contact point có secret; kiểm tra audit record không chứa token hoặc webhook URL nhạy cảm.
9. **Retention và integrity:** thử truy xuất event cũ, xác nhận quyền xóa bị hạn chế và archive có thể khôi phục.
10. **Pipeline gián đoạn:** ngắt log forwarder trong môi trường thử nghiệm; xác nhận backlog, log gap hoặc export failure được phát hiện và bù dữ liệu khi phục hồi.

Một test chỉ xác nhận event xuất hiện trong giao diện chưa chứng minh audit sink bền vững. Kiểm tra dữ liệu ở nơi lưu tập trung, quyền sửa/xóa, retention và khả năng truy vấn sau khi nguồn phát sinh đã bị xóa hoặc thay đổi.

## 13. Các lỗi quản trị thường gặp

- **Chỉ lưu trạng thái hiện tại:** không thể dựng lại ai thay đổi gì. Lưu event trước/sau theo dạng append-only.
- **Chỉ dựa vào Git:** bỏ sót thao tác UI/API và ACK. Kết hợp audit log nền tảng, CI/CD và incident timeline.
- **Ghi actor là `admin` chung:** không quy trách nhiệm được. Dùng danh tính cá nhân hoặc service account riêng.
- **Không ghi reason/change ID:** khó biết vì sao thay đổi được thực hiện. Yêu cầu lý do và liên kết change khi cần.
- **Đồng nhất ACK với resolve:** incident bị đóng dù lỗi còn. Giữ trạng thái và event riêng cho từng hành động.
- **Dùng silence để thay ACK:** người trực không được ghi nhận trách nhiệm tiếp nhận. ACK phải nằm trong workflow incident/on-call.
- **Cho admin xóa audit log:** người có quyền thay đổi có thể xóa bằng chứng. Tách quyền và dùng kho immutable khi cần.
- **Lưu toàn bộ payload và secret:** audit trail trở thành nguồn rò rỉ dữ liệu. Redact và phân loại field trước khi ghi.
- **Không theo dõi mất log:** khoảng trống audit không được phát hiện. Giám sát pipeline và tạo cảnh báo cho log gap.
- **Không kiểm thử event bị từ chối:** hành vi truy cập trái quyền không được ghi lại. Kiểm thử cả success, denied và failure.

## 14. Checklist trước khi đưa audit và ACK vào vận hành

- [ ] Có danh mục event cho thay đổi rule, routing, contact point, quyền, silence và thao tác incident.
- [ ] Audit event có event ID, UTC timestamp, actor, action, target, result và source.
- [ ] Thay đổi cấu hình có before/after đã redact, reason và change/correlation ID.
- [ ] ACK ghi actor, alert fingerprint/incident ID, thời gian và assignee.
- [ ] ACK, assign, silence, resolve và close là các hành động riêng biệt.
- [ ] Git, CI/CD, Grafana audit/state history và incident timeline được liên kết.
- [ ] Đã xác minh phạm vi và retention thực tế của audit log trên workspace/edition.
- [ ] Quyền sửa cấu hình được tách khỏi quyền xóa hoặc quản trị audit storage.
- [ ] Có append-only hoặc immutable storage theo mức bảo đảm yêu cầu.
- [ ] Secret, token, payload nhạy cảm và dữ liệu cá nhân được redact.
- [ ] RBAC và service account theo nguyên tắc least privilege.
- [ ] Thay đổi rủi ro cao có approval và change reference.
- [ ] Có giám sát log drop, backlog, export failure và retention.
- [ ] Đã kiểm thử success, denied, ACK, silence, resolve, close và phục hồi audit pipeline.
- [ ] Có báo cáo định kỳ và owner phản hồi các event bất thường.

Lịch sử thay đổi và thao tác xác nhận chỉ có ích khi có thể chứng minh ai đã làm gì và trạng thái vận hành thay đổi ra sao. Khi audit event được chuẩn hóa, ACK tách biệt với silence và resolve, quyền được phân chia, dữ liệu được bảo vệ và các nguồn lịch sử được liên kết, đội vận hành có thể tái dựng sự cố một cách đáng tin cậy và cải thiện quản trị cảnh báo dựa trên bằng chứng.
