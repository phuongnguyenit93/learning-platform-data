# Thiết kế inhibition và silence đúng phạm vi

Khi một node hoặc dependency gặp sự cố, nhiều alert liên quan có thể firing cùng lúc. Nếu tất cả đều gửi notification, người trực nhận một loạt thông báo mô tả cùng một nguyên nhân. Inhibition giúp chặn notification của triệu chứng phụ khi đã có alert nguyên nhân phù hợp. Silence giúp tạm ngừng notification cho một tập alert đã xác định trong khoảng thời gian có chủ đích, chẳng hạn bảo trì hoặc xử lý một incident đã được nhận diện.

Hai cơ chế này rất hữu ích nhưng có thể che mất tín hiệu quan trọng nếu matcher quá rộng, thiếu label phân biệt hoặc thời hạn không rõ ràng. Trong `DEVOPS_ALERTING_STRATEGY`, mục tiêu là giảm nhiễu mà vẫn giữ alert state, khả năng điều tra và đường phản ứng cho sự cố độc lập. Bài học này trình bày semantics của inhibition và silence trong Alertmanager, cách chọn source/target/equal labels, thiết kế matcher chính xác, quản lý vòng đời silence, xử lý quy tắc chồng lấn và kiểm thử các trường hợp được chặn cũng như được mở lại.

## 1. Phân biệt inhibition, silence và grouping

Ba cơ chế có thể làm giảm số notification nhưng xử lý những vấn đề khác nhau:

| Cơ chế | Điều kiện hoạt động | Kết quả | Dùng khi |
|---|---|---|---|
| Grouping | Alert có cùng route và giá trị `group_by` | Nhiều alert được gom vào một notification | Nhiều instance cùng một sự cố cần một thông báo tổng hợp |
| Inhibition | Có alert nguồn đang firing, alert đích khớp matcher và các label `equal` khớp | Notification của alert đích bị chặn trong lúc quan hệ inhibition còn hiệu lực | Một nguyên nhân đã giải thích các triệu chứng phụ |
| Silence | Alert khớp các matcher của silence trong thời gian silence có hiệu lực | Notification của alert khớp bị tạm ngừng | Bảo trì, incident đã được xác nhận hoặc một khoảng điều tra có thời hạn |

Grouping không xóa alert instance. Inhibition không resolve alert đích. Silence không dừng Prometheus rule hoặc sửa metric. Cả inhibition và silence tác động tới notification; alert vẫn có thể firing và được xem trong Alertmanager.

Không dùng silence thay cho sửa rule gây nhiễu kéo dài. Không dùng inhibition để che một tín hiệu độc lập chỉ vì hai alert thường xuất hiện cùng lúc. Trước khi thêm bất kỳ quy tắc suppression nào, hãy xác định rõ alert nào bị chặn, vì sao có thể chặn, phạm vi nào được áp dụng và ai chịu trách nhiệm xác nhận.

## 2. Xác định nguyên nhân gốc và triệu chứng phụ

Inhibition chỉ an toàn khi quan hệ nguyên nhân và triệu chứng có cơ sở. Ví dụ:

- `DatabasePrimaryUnavailable` có thể giải thích `ApplicationDatabaseConnectionErrors` trong cùng cluster.
- `RegionNetworkPartition` có thể giải thích nhiều alert endpoint timeout trong cùng region.
- `KubernetesNodeNotReady` có thể giải thích một số pod unavailable trên chính node đó.

Nhưng không phải mọi alert cùng xuất hiện đều là triệu chứng phụ. Ví dụ, database unavailable không nhất thiết giải thích một cảnh báo data-integrity mismatch; hai sự cố có thể đồng thời xảy ra. Một node down cũng không nên chặn alert critical của node khác hoặc vùng khác.

Trước khi viết inhibition rule, ghi lại:

1. Alert nào đại diện cho nguyên nhân gốc?
2. Alert nào là triệu chứng có thể được giải thích bởi nguyên nhân đó?
3. Hai alert phải thuộc cùng cluster, region, service hoặc tenant nào?
4. Có loại target nào vẫn cần thông báo độc lập dù source đang firing không?
5. Nếu source resolved nhưng target còn firing, notification target có cần được mở lại không?

Nếu không thể giải thích vì sao source làm target mất tính actionable, không nên thêm inhibition chỉ để giảm số page.

## 3. Hiểu ba thành phần của một inhibition rule

Một inhibition rule trong Alertmanager có ba phần chính:

- `source_matchers`: chọn alert nguồn. Nguồn cần đang firing để kích hoạt inhibition.
- `target_matchers`: chọn alert đích sẽ bị inhibition.
- `equal`: danh sách label phải có cùng giá trị giữa source và target để xác định chúng thuộc cùng phạm vi.

Ví dụ:

```yaml
inhibit_rules:
  - source_matchers:
      - 'alertname="DatabasePrimaryUnavailable"'
      - 'severity="critical"'
    target_matchers:
      - 'alertname="ApplicationDatabaseConnectionErrors"'
      - 'severity="warning"'
    equal: [cluster, region]
```

Rule này chỉ chặn notification của `ApplicationDatabaseConnectionErrors` mức warning khi có `DatabasePrimaryUnavailable` mức critical đang firing trong cùng `cluster` và `region`.

`equal` rất quan trọng. Nếu bỏ `region`, alert source ở một vùng có thể chặn triệu chứng của vùng khác. Nếu bỏ `cluster`, sự cố ở cluster staging có thể ảnh hưởng tới alert production nếu các matcher còn lại quá rộng. Hãy giữ các label phân biệt phạm vi hành động thực tế.

## 4. Chọn source matcher đủ cụ thể

Source là tín hiệu dùng để giải thích target. Nó cần đáng tin cậy và có mức ưu tiên phù hợp. Source matcher quá rộng có thể làm một alert warning thông thường chặn nhiều triệu chứng khác.

Nên ưu tiên:

- `alertname` chính xác cho loại nguyên nhân đã xác định.
- `severity` hoặc `urgency` đủ cao nếu chỉ sự cố nghiêm trọng mới được phép chặn.
- `service`, `cluster`, `environment` hoặc `region` khi chúng xác định phạm vi.
- Một label `cause_class` có tập giá trị giới hạn nếu nhiều alert nguồn khác tên nhưng cùng semantics.

Tránh source matcher chỉ gồm `severity="critical"` nếu nhiều loại critical không có quan hệ nhân quả với target. Ví dụ một critical về disk corruption không nên tự động chặn mọi warning database chỉ vì cùng mức độ.

Source matcher phải có khả năng phân biệt alert nguyên nhân thật với alert chỉ trùng thời điểm. Nếu một alert tổng hợp như `ClusterUnavailable` có thể được kích hoạt bởi nhiều lý do, hãy xác nhận semantics của nó đủ mạnh trước khi dùng làm source.

## 5. Chọn target matcher không chặn nhầm tín hiệu độc lập

Target matcher xác định chính xác alert nào được phép suppress. Hãy chỉ chọn các triệu chứng mà người trực không cần xử lý riêng khi source đang firing.

Ví dụ target có thể gồm:

- Connection errors do database primary down.
- Pod readiness failures do node unavailable.
- API timeout trong vùng đã được xác nhận network partition.

Không nên chặn một cách mặc định:

- Alert data corruption hoặc data-integrity violation.
- Alert security hoặc access-control bất thường.
- Alert backup/restore failure nếu nó có thể độc lập với sự cố nguồn.
- Alert critical ở một dependency khác cần owner riêng.
- Alert cho biết source matcher có thể sai hoặc nguồn telemetry mất.

Nếu target có nhiều severity, hãy xác định rõ mức nào được chặn. Một rule có thể chỉ inhibition warning trong khi giữ page critical. Không dựa vào assumption rằng “source critical thì mọi target đều ít quan trọng”.

## 6. Dùng `equal` để giới hạn phạm vi quan hệ

Các label trong `equal` phải đại diện cho cùng một miền sự cố. Thường gặp:

| Label | Khi nào nên đưa vào `equal` |
|---|---|
| `cluster` | Source và target chỉ liên quan trong cùng database/Kubernetes cluster |
| `region` | Một vùng lỗi không giải thích được triệu chứng ở vùng khác |
| `environment` | Không để staging source chặn production target |
| `service` | Chỉ cùng service mới có quan hệ phụ thuộc được xác nhận |
| `tenant` | Tác động hoặc dependency được cô lập theo tenant và label có cardinality được kiểm soát |
| `zone` | Quan hệ phụ thuộc chỉ tồn tại trong cùng availability zone |

Không đưa tất cả label vào `equal` theo thói quen. Nếu `instance` khác nhau giữa node source và pod target, đưa `instance` vào có thể khiến rule không bao giờ khớp. Hãy chọn các label mô tả phạm vi chung, không phải định danh riêng của từng alert.

Một chi tiết dễ gây lỗi: trong semantics của Alertmanager, nếu label được liệt kê trong `equal` bị thiếu hoặc có giá trị rỗng ở cả source lẫn target, hai alert có thể được xem là bằng nhau cho label đó. Vì vậy, `equal: [region]` không bảo vệ được phạm vi nếu cả hai alert đều không có label `region`. Đảm bảo các alert bắt buộc có label này, hoặc thiết kế matcher/validation để alert thiếu metadata không tham gia suppression.

## 7. Ví dụ inhibition theo node và pod

Giả sử một node Kubernetes không còn reachable. Nhiều pod trên node đó phát `PodNotReady`. Đội nền tảng chỉ cần xử lý node root cause trước, nên có thể inhibition các warning pod trong cùng cluster và node.

```yaml
inhibit_rules:
  - source_matchers:
      - 'alertname="KubernetesNodeUnreachable"'
      - 'severity="critical"'
    target_matchers:
      - 'alertname="PodNotReady"'
      - 'severity="warning"'
    equal: [cluster, node]
```

Để rule hoạt động, cả source và target cần có label `cluster` và `node` nhất quán. Nếu target chỉ có `instance` hoặc `kubernetes_node`, hãy chuẩn hóa label ở rule hoặc mapping trước khi cấu hình `equal`.

Không inhibition `PodNotReady` critical nếu pod đó thuộc workload có yêu cầu riêng và cần phản ứng độc lập. Có thể tạo alert riêng cho workload quan trọng hoặc giữ severity critical ngoài target matcher.

## 8. Tránh vòng inhibition và quan hệ chặn quá rộng

Một cấu hình khó hiểu có thể tạo nhiều rule chồng lấn:

- Alert A chặn B.
- Alert B lại là source chặn C.
- Một rule khác chặn A khi D firing.

Các quan hệ này làm khó xác định vì sao notification không tới người trực. Hãy lập sơ đồ source → target, kiểm tra từng matcher và giữ quan hệ càng đơn giản càng tốt.

Không tạo rule source/target đối xứng nếu không có lý do. Alertmanager có cơ chế tránh một alert tự inhibition chính nó khi alert khớp cả source và target matcher, nhưng điều đó không thay thế việc thiết kế quan hệ rõ ràng. Kiểm thử cả trường hợp một alert có label khiến nó khớp nhiều matcher.

Nếu dùng inhibition chain, kiểm tra liệu một alert đã bị inhibition có tiếp tục đóng vai trò source cho rule khác trong phiên bản/hành vi đang triển khai không. Không dựa vào giả định này cho thiết kế critical; hãy test bằng alert fixtures và quan sát trạng thái thực tế. Tốt nhất, dùng source có ý nghĩa root-cause rõ ràng thay vì dựa vào một chuỗi suppression dài.

## 9. Hiểu vòng đời của inhibition

Inhibition phụ thuộc trạng thái source và target:

1. Source chưa firing: không có inhibition từ rule đó.
2. Source firing và target firing, các label `equal` khớp: notification target bị chặn.
3. Source resolved: inhibition từ source đó được gỡ.
4. Target vẫn firing và không còn silence/inhibition khác: target có thể đủ điều kiện notification trở lại.
5. Target resolved: không còn alert firing cần thông báo theo trạng thái hiện tại.

Inhibition không xóa target và không gửi một thông báo “đã bỏ inhibition” riêng theo mặc định. Khi source kết thúc, notification target được gửi lại theo trạng thái group, notification log, `group_interval`, `repeat_interval` và receiver. Không cam kết notification sẽ xuất hiện ngay đúng thời điểm source resolved.

Nếu target đã gửi notification trước khi source bắt đầu firing, inhibition không thể thu hồi thông báo đã gửi. Nó chỉ tác động đến các notification đủ điều kiện sau khi quan hệ inhibition có hiệu lực.

## 10. Silence là ngoại lệ có thời hạn cho một tập alert

Silence được tạo độc lập với quan hệ source/target. Alert nào khớp matcher và thời gian silence đang hiệu lực sẽ bị tạm ngừng notification.

Một silence thường chứa:

- `matchers`: các điều kiện chọn alert.
- `startsAt`: thời điểm bắt đầu.
- `endsAt`: thời điểm hết hạn.
- `createdBy`: người hoặc automation tạo silence.
- `comment`: lý do, change/incident ID và phạm vi công việc.
- Silence ID để xem, cập nhật hoặc kết thúc.

Ví dụ một maintenance window:

```text
Matchers:
  alertname = "DatabaseReplicaLagHigh"
  cluster = "orders-prod"
  region = "ap-southeast-1"
  environment = "production"

Starts at: 2026-12-01T02:00:00Z
Ends at:   2026-12-01T02:45:00Z
Created by: database-oncall
Comment: CHG-2048 - planned replica maintenance
```

Thời gian nên lưu/trao đổi theo UTC hoặc có offset rõ ràng. Người trực cần biết giờ địa phương tương ứng để tránh kết thúc silence sai thời điểm.

## 11. Thiết kế silence matcher hẹp và có chủ đích

Một silence tốt thường match đủ các chiều:

- `alertname` hoặc nhóm alert đã được xác định.
- `service` hoặc `cluster`.
- `environment`.
- `region` hoặc `zone` khi cần.
- Severity/urgency nếu chỉ một số mức được phép tạm ngừng.

Ví dụ:

```text
alertname = "DatabaseReplicaLagHigh"
cluster = "orders-prod"
environment = "production"
region = "ap-southeast-1"
severity = "warning"
```

Tránh silence chỉ có `service="orders"` nếu cùng service còn có alert data loss, database unavailable hoặc security cần tiếp tục page. Không dùng matcher regex rộng như `service=~".*"` hoặc `alertname=~".*Database.*"` nếu chưa xác định đầy đủ tập alert bị khớp.

Alertmanager hỗ trợ matcher equality, inequality và regex. Với regex, hãy neo pattern khi muốn khớp chính xác, ví dụ `region=~"^ap-southeast-1$"`. Cẩn thận với matcher khớp chuỗi rỗng hoặc label không tồn tại; một pattern như `.*` có thể bao gồm giá trị rỗng. Kiểm tra tập alert thực tế trong giao diện trước khi tạo silence.

## 12. Không silence tín hiệu khẩn cấp ngoài phạm vi bảo trì

Maintenance một thành phần không đồng nghĩa mọi alert của service đều được bỏ qua. Ví dụ đang bảo trì replica đọc không có nghĩa phải silence:

- Primary writer unavailable.
- Data corruption hoặc integrity check failure.
- Backup/restore failure nếu không thuộc công việc bảo trì.
- Security alert.
- Sự cố ở region khác.
- Alert của dependency không liên quan.

Nếu cần tạm ngừng warning replica lag, hãy match đúng alert, cluster, region và severity. Giữ page critical độc lập hoạt động. Nếu chính sách maintenance yêu cầu ngừng page của một thành phần, cần ghi rõ owner chịu trách nhiệm theo dõi thay thế và cách liên hệ khi tác động vượt phạm vi dự kiến.

Không silence toàn bộ receiver hoặc toàn bộ route chỉ vì một node đang bảo trì. Cách làm đó có thể che cả alert mới không liên quan phát sinh trong cùng khoảng thời gian.

## 13. Vòng đời silence: pending, active và expired

Silence có thể ở các trạng thái theo thời gian:

- **Pending:** `startsAt` nằm trong tương lai.
- **Active:** thời điểm hiện tại nằm trong khoảng hiệu lực.
- **Expired:** thời điểm `endsAt` đã qua.

Silence không làm alert chuyển sang resolved. Nếu alert vẫn firing khi silence hết hạn, nó có thể đủ điều kiện notification trở lại. Thời điểm gửi thực tế còn phụ thuộc group timing và notification state; không mặc định page được gửi đúng giây `endsAt`.

Nếu alert đã resolved trong lúc silence active, hết hạn silence không tạo page firing mới. Có thể người nhận không nhận được resolved notification qua receiver bị silence; cần kiểm tra trạng thái alert và incident system.

Nếu cần nhắc người tạo silence trước khi hết hạn, dùng lịch nhắc hoặc automation riêng. Đừng giả định Alertmanager sẽ tự page owner trước thời điểm kết thúc.

## 14. Phân biệt silence với mute time interval của route

Hai cách này phù hợp với mục đích khác nhau:

- **Silence:** ngoại lệ cụ thể, thường gắn với một incident/change, matcher và thời hạn riêng.
- **Mute time interval:** chính sách lịch lặp lại gắn với route, ví dụ không gửi informational digest ngoài giờ.

Ví dụ một route informational chỉ gửi trong giờ làm việc:

```yaml
time_intervals:
  - name: business-hours-vn
    time_intervals:
      - weekdays: [monday:friday]
        times:
          - start_time: "09:00"
            end_time: "17:00"
        location: "Asia/Ho_Chi_Minh"

route:
  receiver: operations-chat
  routes:
    - matchers:
        - urgency="informational"
      receiver: operations-digest
      active_time_intervals:
        - business-hours-vn
```

Ví dụ dùng `active_time_intervals` để chỉ route hoạt động trong khoảng đã khai báo. Nếu dùng `mute_time_intervals`, route bị mute trong khoảng tương ứng. Cần xác minh cú pháp và hành vi khi interval kết thúc theo phiên bản Alertmanager đang chạy. Không áp dụng lịch mute chung cho route có page critical.

## 15. Dùng `amtool` và giao diện để quản lý silence

Có thể tạo silence bằng `amtool` khi phiên bản và môi trường hỗ trợ:

```bash
amtool silence add \
  alertname=DatabaseReplicaLagHigh \
  cluster=orders-prod \
  environment=production \
  region=ap-southeast-1 \
  severity=warning \
  --duration=45m \
  --author="database-oncall" \
  --comment="CHG-2048 - planned replica maintenance"
```

Các giá trị trên chỉ là ví dụ. Trước khi thực hiện, xác nhận Alertmanager endpoint/context đang trỏ tới đúng cluster và môi trường. Sau khi tạo, mở silence trong UI hoặc truy vấn bằng Silence ID để xác minh matcher, thời gian, owner và số alert đang khớp.

Khi gia hạn hoặc kết thúc silence, ghi comment mới hoặc cập nhật audit trail theo quy trình. Không dùng một tài khoản chung không truy vết được người tạo. Automation tạo silence cần lưu actor/service identity, change reference, thời gian và kết quả.

## 16. Xử lý silence chồng lấn và nhiều inhibition rule

Một alert có thể khớp nhiều silence hoặc nhiều inhibition rule cùng lúc. Kết thúc một silence không đảm bảo notification được gửi lại nếu silence khác vẫn active hoặc source inhibition khác còn firing.

Khi điều tra “alert không gửi lại”, kiểm tra theo thứ tự:

1. Alert còn firing không?
2. Có silence active nào khớp alert không?
3. Có source alert nào đang firing và khớp inhibition rule không?
4. Các label trong `equal` có thực sự khớp không?
5. Alert có đi vào route/receiver mong đợi không?
6. Group có notification state hoặc timing nào đang trì hoãn lần gửi tiếp theo không?
7. Receiver/paging provider có nhận và xử lý notification không?

Không chỉ nhìn vào silence vừa hết hạn rồi kết luận Alertmanager bị lỗi. Hãy kiểm tra toàn bộ trạng thái suppression và delivery.

## 17. Quan sát các alert bị inhibition hoặc silence

Suppression phải có thể giải thích. Đội vận hành cần biết:

- Alert nào đang bị inhibition và source nào gây ra.
- Silence nào đang match alert, ai tạo và khi nào hết hạn.
- Số alert bị chặn theo alertname/service/region/severity.
- Alert nào còn firing sau khi source resolved hoặc silence expired.
- Có critical alert nào bị suppress ngoài dự kiến không.

Alertmanager UI giúp xem trạng thái alert và silence. API có thể được dùng để truy vấn silence và trạng thái alert theo phiên bản. Không coi metric số lượng notification đã gửi là đủ; cần đối chiếu với alert đang firing và suppression state.

Nếu xây dashboard/metric tổng hợp, dùng label cardinality giới hạn như `reason`, `severity`, `service` hoặc `environment`. Không đưa silence ID, event ID hoặc alert fingerprint động vào metric labels; các ID đó phù hợp hơn trong log/trace.

## 18. Kiểm thử inhibition đúng phạm vi

Tạo alert fixtures trong staging hoặc môi trường test:

1. Source chưa firing, target firing: target không bị inhibition và notification được gửi.
2. Source firing cùng cluster/region, target firing: target bị inhibition.
3. Source firing ở cluster khác: target không bị inhibition.
4. Source firing ở region khác: target không bị inhibition nếu region nằm trong `equal`.
5. Source severity thấp hơn mức matcher yêu cầu: không kích hoạt inhibition.
6. Target severity critical không khớp target matcher: page vẫn được gửi.
7. Label `equal` thiếu ở cả hai alert: xác nhận hành vi missing/empty không vô tình mở rộng phạm vi.
8. Source resolved, target còn firing: target trở lại đủ điều kiện notification.
9. Nhiều source cùng firing: target chỉ được mở lại khi không còn source/rule nào đang inhibition.
10. Source và target cùng khớp matcher: xác nhận không tự inhibition và không tạo vòng chặn ngoài ý muốn.

Ghi lại alert state, source/target match result và notification timestamp để so sánh với kết quả mong đợi.

## 19. Kiểm thử silence và thời điểm mở lại

Một bài test silence cần xác nhận cả trạng thái alert lẫn notification:

1. Tạo alert thử nghiệm và xác nhận firing.
2. Tạo silence ngắn với matcher chính xác, owner và comment.
3. Xác nhận notification bị chặn khi silence active.
4. Thay đổi trạng thái alert theo hai nhánh: một nhánh resolved trước expiry, một nhánh vẫn firing qua expiry.
5. Với nhánh resolved, xác nhận không có page firing mới chỉ vì silence hết hạn.
6. Với nhánh vẫn firing, xác nhận alert đủ điều kiện notification sau expiry và đo thời gian gửi thực tế.
7. Tạo một silence chồng lấn để kiểm tra kết thúc một silence không gỡ suppression còn lại.
8. Xác nhận receiver có xử lý resolved notification đúng theo `send_resolved` và cấu hình integration.
9. Xác nhận silence test đã expired hoặc được kết thúc, không để matcher thử nghiệm tồn tại trong production.

Không dùng matcher rộng trên production để thử. Dùng alertname riêng, label `environment="staging"` và receiver thử nghiệm không đánh thức đội trực.

## 20. Ví dụ tình huống: bảo trì replica nhưng giữ page critical

Giả sử đội database bảo trì một replica đọc trong cluster `orders-prod`, region `ap-southeast-1`. Trong thời gian này, replica lag warning có thể xuất hiện dự kiến. Tuy nhiên, primary unavailable, data integrity failure hoặc lỗi ở region khác vẫn phải được thông báo.

Thiết kế:

- Tạo silence chỉ cho `DatabaseReplicaLagHigh`, cluster, environment, region và severity warning.
- Ghi change ID, owner, start/end time và comment.
- Không silence `DatabasePrimaryUnavailable` hoặc `DatabaseDataIntegrityViolation`.
- Theo dõi primary probe và user-facing read/write SLI trong maintenance.
- Trước khi hết hạn, xác nhận replica catch up và read freshness phục hồi.
- Nếu alert warning vẫn firing sau expiry, xác nhận notification tới đúng database on-call.
- Nếu maintenance kết thúc sớm, kết thúc silence sớm và kiểm tra alert state.

Thiết kế này giữ ngoại lệ trong đúng phạm vi node/replica và khoảng thời gian, đồng thời duy trì tín hiệu quan trọng của cluster.

## 21. Những lỗi thường gặp

- **Source matcher chỉ dựa trên severity:** một critical bất kỳ có thể chặn target không liên quan.
- **Thiếu label trong `equal`:** source ở cluster/region khác có thể chặn target.
- **Label `equal` vắng mặt ở cả hai phía:** hai alert có thể được xem là bằng nhau vì giá trị rỗng; phạm vi vô tình rộng hơn dự kiến.
- **Target matcher quá rộng:** chặn cả data-integrity, security hoặc critical alert độc lập.
- **Dùng silence dài vô thời hạn:** tạo điểm mù không có owner và thời điểm review.
- **Silence toàn service cho maintenance một replica:** che sự cố mới ngoài phạm vi bảo trì.
- **Nhầm inhibition với resolved:** alert đích vẫn firing dù notification bị chặn.
- **Nghĩ source resolved sẽ page target ngay lập tức:** group timing và suppression khác vẫn ảnh hưởng thời điểm gửi.
- **Không kiểm tra silence chồng lấn:** kết thúc một silence nhưng alert vẫn bị silence khác chặn.
- **Dùng route mute cho page critical:** lịch ngoài giờ có thể che tín hiệu cần phản ứng 24/7.
- **Không kiểm thử missing labels và regex rỗng:** matcher có thể khớp nhiều alert hơn dự kiến.
- **Không có audit trail:** không biết ai tạo silence, vì sao và ai chịu trách nhiệm kết thúc.

## 22. Checklist trước khi phát hành inhibition hoặc tạo silence

Với inhibition rule:

- Source có thực sự là nguyên nhân giải thích target không?
- Source matcher có đủ cụ thể về alertname, severity và phạm vi không?
- Target matcher chỉ chọn triệu chứng được phép suppress không?
- `equal` có giữ cluster, region, environment hoặc service cần thiết không?
- Label bắt buộc có tồn tại và không rỗng trên cả source/target không?
- Có giữ các alert độc lập như data integrity, security và critical không?
- Đã test source firing/resolved, target còn firing và nhiều source chồng lấn chưa?

Với silence:

- Matcher có chọn đúng alert, service, environment, cluster và region không?
- Có loại trừ severity/urgency cần tiếp tục page không?
- `startsAt`, `endsAt`, timezone, owner và comment có rõ không?
- Có change/incident reference và người chịu trách nhiệm theo dõi không?
- Silence có thời hạn ngắn nhất phù hợp và có nhắc trước expiry không?
- Có silence khác hoặc inhibition nào đang chồng lấn không?
- Đã xác minh alert vẫn được quan sát trong khi notification bị chặn chưa?
- Đã kiểm thử trường hợp alert resolved trước expiry và còn firing sau expiry chưa?

Thiết kế inhibition và silence đúng phạm vi giúp người trực tập trung vào nguyên nhân có thể hành động mà vẫn giữ trạng thái và bằng chứng của các alert phụ. Khi source/target/equal được xác định theo quan hệ thực tế, silence có matcher hẹp cùng owner và thời hạn, còn các trường hợp release và overlap được kiểm thử, hệ thống giảm được notification dư thừa mà không tạo điểm mù cho sự cố độc lập hoặc tín hiệu khẩn cấp.
