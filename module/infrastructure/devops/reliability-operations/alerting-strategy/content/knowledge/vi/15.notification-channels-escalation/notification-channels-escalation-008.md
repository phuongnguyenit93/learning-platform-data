# Xác minh thông báo kết thúc đến đúng nơi đang theo dõi sự cố

Một cảnh báo chỉ thực sự hoàn tất vòng đời thông báo khi người đang theo dõi sự cố nhận được tín hiệu kết thúc ở đúng nơi họ đã nhận cảnh báo ban đầu. Nếu thông báo firing tới kênh trực nhưng thông báo resolved bị tắt, gửi sang một receiver khác hoặc bị tách thành một thread mới, người trực có thể tiếp tục điều tra một sự cố đã phục hồi. Ngược lại, nếu hệ thống tự đóng incident chỉ vì alert tạm thời hết firing trong khi công việc khắc phục chưa hoàn tất, nhóm vận hành có thể mất dấu các bước follow-up còn dang dở.

Vì vậy, cần kiểm thử cả đường đi khi sự cố bắt đầu và đường đi khi sự cố kết thúc. Alert phải được đánh giá lại, chuyển trạng thái đúng, tạo notification resolved theo cấu hình receiver, tới đúng kênh hoặc incident record, gắn với đúng sự kiện đang theo dõi và cung cấp bằng chứng phục hồi. Trạng thái alert resolved cũng cần được phân biệt với việc incident đã được xác nhận đóng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích sự khác nhau giữa alert firing, alert resolved và incident closed.
- Xác minh receiver có gửi thông báo resolved và hỗ trợ trạng thái kết thúc hay không.
- Giữ identity, labels, route và grouping ổn định để thông báo kết thúc gắn với đúng sự cố.
- Thiết kế nội dung resolved có thời điểm, phạm vi, tín hiệu phục hồi và liên kết tới incident đang theo dõi.
- Kiểm tra thread, ticket hoặc incident record nhận được thông báo kết thúc tại đúng nơi.
- Kiểm thử toàn bộ vòng đời từ firing, acknowledgement, recovery đến resolved và đóng incident theo chính sách.

## 1. Ba trạng thái không nên nhầm lẫn

Trong vận hành cảnh báo, có ít nhất ba trạng thái cần phân biệt:

| Trạng thái | Ý nghĩa | Ai hoặc hệ thống xác nhận? |
|---|---|---|
| Alert firing | Điều kiện trong alert rule đang đúng và alert instance đang hoạt động | Hệ thống đánh giá rule và alert manager |
| Alert resolved | Điều kiện không còn đúng hoặc alert instance kết thúc theo logic đánh giá | Hệ thống giám sát/alert manager |
| Incident closed | Sự cố đã được xử lý, xác minh tác động, hoàn tất việc cần làm và đóng theo quy trình | Incident owner hoặc người có thẩm quyền theo chính sách |

Alert resolved là tín hiệu kỹ thuật cho biết điều kiện cảnh báo không còn firing. Nó không tự chứng minh mọi người dùng đã phục hồi, dữ liệu đã được đối soát hoặc công việc sau sự cố đã hoàn tất. Ví dụ, tỷ lệ 5xx có thể giảm dưới ngưỡng trong năm phút nhưng backlog vẫn còn, giao dịch thất bại cần xử lý lại hoặc một số region vẫn chưa phục hồi.

Do đó, thông báo resolved nên cập nhật trạng thái cảnh báo và cung cấp bằng chứng kỹ thuật. Việc đóng incident cần theo quy trình xác nhận phục hồi và hoàn tất follow-up riêng của tổ chức.

## 2. Vòng đời thông báo từ firing tới resolved

Một luồng thông thường có các bước:

1. Alert rule chuyển sang firing khi biểu thức đúng đủ điều kiện, bao gồm thời gian `for` nếu có.
2. Alertmanager nhận alert, áp dụng route, grouping, inhibition và silence.
3. Receiver gửi notification firing tới kênh trực hoặc hệ thống incident.
4. Người trực xác nhận (acknowledge), điều tra và ghi nhận incident/ticket nếu cần.
5. Tín hiệu phục hồi làm alert rule không còn trả về alert instance đang firing.
6. Alertmanager nhận trạng thái resolved và tạo notification cập nhật theo chính sách receiver.
7. Notification resolved tới đúng receiver/kênh/thread hoặc incident record đã theo dõi.
8. Người trực xác minh phục hồi, cập nhật trạng thái incident và hoàn tất follow-up.

Thông báo resolved có thể bị ảnh hưởng bởi cấu hình receiver, route, group timing, template, integration hoặc trạng thái silence. Vì vậy, không thể kết luận đường kết thúc hoạt động chỉ bằng cách thấy alert chuyển sang resolved trong giao diện Prometheus hoặc Alertmanager.

## 3. Cấu hình gửi thông báo resolved ở receiver

Với Prometheus Alertmanager, nhiều integration receiver có tùy chọn `send_resolved`. Cần kiểm tra loại integration đang dùng và bật tùy chọn này nếu muốn gửi notification khi alert được resolve. Không nên giả định mọi integration đều có cùng mặc định hoặc đều hỗ trợ cùng hành vi; hãy xác minh theo phiên bản và tài liệu của receiver cụ thể.

Ví dụ Slack receiver:

```yaml
route:
  receiver: default
  routes:
    - matchers:
        - team="payments"
      receiver: payments-oncall

receivers:
  - name: payments-oncall
    slack_configs:
      - api_url_file: /etc/alertmanager/secrets/slack_webhook_url
        channel: '#oncall-payments'
        send_resolved: true
```

`send_resolved: true` yêu cầu integration gửi notification khi alert được resolve. Đường dẫn secret trong ví dụ là vị trí minh họa; không ghi webhook URL hoặc token trực tiếp vào file cấu hình được commit. Nếu dùng webhook, email, PagerDuty hoặc hệ thống ticket, hãy kiểm tra tùy chọn gửi trạng thái resolved và cách integration biểu diễn sự kiện kết thúc.

Một số receiver hoặc hệ thống ngoài có thể xử lý resolved bằng cách cập nhật message/incident đã tồn tại; một số khác gửi notification mới. Cách triển khai phụ thuộc integration và khả năng API của hệ thống đích. Hãy xác nhận hành vi thực tế bằng một alert thử.

## 4. Giữ alert identity và route ổn định

Thông báo resolved chỉ có thể được liên kết chính xác với sự kiện firing nếu identity và metadata của alert được quản lý nhất quán.

Các yếu tố cần giữ ổn định:

- `alertname` không thay đổi giữa lúc firing và resolved.
- Các labels xác định service, environment, region, cluster, team và severity giữ cùng ý nghĩa.
- Route matcher tiếp tục đưa alert tới cùng receiver trong suốt vòng đời.
- Grouping labels không thay đổi ngoài ý muốn.
- Template sử dụng cùng key hoặc reference để liên kết message/incident nếu integration hỗ trợ cập nhật sự kiện cũ.

Trong Alertmanager, fingerprint của alert dựa trên tên và tập labels. Nếu label thay đổi khi alert vẫn đang có vấn đề, hệ thống có thể xem đó là một alert instance mới; instance cũ kết thúc và instance mới bắt đầu. Ví dụ, đổi `team="payments"` thành `team="commerce"` có thể khiến notification resolved của instance cũ và notification firing của instance mới đi theo các route khác nhau.

Không đưa giá trị metric thay đổi, timestamp hoặc ID request vào labels. Đặt các giá trị đo trong annotations để tránh tạo identity mới theo mỗi lần đánh giá.

## 5. Đảm bảo notification resolved đến cùng nơi theo dõi

Để xác minh đúng đích nhận, hãy kiểm tra toàn bộ đường định tuyến:

1. Alert firing có labels nào và route nào đã khớp?
2. Receiver nào đã gửi notification firing?
3. Khi alert resolved, labels và grouping key có giữ nguyên không?
4. Route hiện tại có còn khớp cùng receiver không?
5. Receiver có bật `send_resolved` và integration có hỗ trợ trạng thái này không?
6. Hệ thống đích có cập nhật cùng thread/ticket/incident hay tạo một bản tin mới?
7. Người trực đang theo dõi kênh nào, incident ID nào và có quyền xem notification kết thúc không?

Nếu một alert được gửi qua nhiều receiver do route `continue: true`, cần xác định receiver nào phải nhận resolved. Ví dụ, đội sở hữu và nhóm điều phối incident có thể cùng nhận firing; nếu cả hai có trách nhiệm theo dõi tới khi kết thúc, cả hai đường nhận cần được kiểm thử. Nếu nhóm điều phối chỉ cần nhận khi incident được mở, có thể thiết kế một quy trình cập nhật trạng thái riêng, nhưng phải nêu rõ ai chịu trách nhiệm xác nhận kết thúc.

Không chỉ kiểm tra tên channel. Cần xác minh đúng workspace, room, project, queue, escalation policy hoặc incident record. Một notification tới đúng tên kênh ở môi trường thử vẫn có thể không phải nơi người trực production đang theo dõi.

## 6. Thiết kế nội dung thông báo resolved

Thông báo kết thúc cần cho người nhận biết alert nào đã phục hồi, ở phạm vi nào, vào thời điểm nào và tín hiệu nào chứng minh điều đó.

Các trường nên có:

| Trường | Nội dung | Ví dụ |
|---|---|---|
| Trạng thái | `RESOLVED` hoặc nhãn kết thúc tương đương | `RESOLVED: CheckoutHighErrorRatio` |
| Incident/reference | ID hoặc liên kết tới incident đang theo dõi | `INC-4821` |
| Service/phạm vi | Service, environment, region, cluster | `checkout / production / ap-southeast-1` |
| Thời gian | Bắt đầu và kết thúc | `Firing 10:42 UTC; resolved 11:08 UTC` |
| Thời lượng | Thời gian alert ở trạng thái firing | `26 phút` |
| Bằng chứng phục hồi | Giá trị hiện tại và điều kiện đã trở lại bình thường | `5xx 0,3%, dưới ngưỡng 2%` |
| Tín hiệu liên quan | SLI, latency, backlog hoặc synthetic check | `Checkout success 99,7%; queue age 2 phút` |
| Hành động tiếp theo | Xác minh còn backlog/giao dịch cần đối soát không | `Xác nhận backlog đã xử lý trước khi đóng incident` |

Không ghi “service fully recovered” nếu chỉ có một metric hết firing. Nếu dữ liệu chưa đủ, hãy dùng câu chính xác như “Alert resolved; cần xác minh backlog và giao dịch tồn đọng”.

## 7. Ví dụ template hiển thị cả firing và resolved

Alertmanager notification data có thể chứa các nhóm alert đang firing và đã resolved. Template nên duyệt từng alert để thông báo không bị mất chi tiết khi group có nhiều thành viên.

Ví dụ template Go template minh họa:

```gotemplate
{{ define "payments.title" }}
{{ if gt (len .Alerts.Firing) 0 }}
{{ len .Alerts.Firing }} firing alert(s) for {{ .GroupLabels.service }}
{{ else }}
Resolved alert(s) for {{ .GroupLabels.service }}
{{ end }}
{{ end }}

{{ define "payments.message" }}
{{ if gt (len .Alerts.Firing) 0 }}
FIRING:
{{ range .Alerts.Firing }}
- {{ .Labels.alertname }} | {{ .Labels.environment }} | {{ .Labels.region }}
  {{ .Annotations.summary }}
  Started: {{ .StartsAt }}
  Runbook: {{ .Annotations.runbook_url }}
{{ end }}
{{ end }}

{{ if gt (len .Alerts.Resolved) 0 }}
RESOLVED:
{{ range .Alerts.Resolved }}
- {{ .Labels.alertname }} | {{ .Labels.service }} | {{ .Labels.region }}
  {{ .Annotations.summary }}
  Ended: {{ .EndsAt }}
{{ end }}
{{ end }}
{{ end }}
```

Đây là ví dụ khái niệm; cách gắn template vào receiver và giới hạn hàm có thể khác theo cấu hình Alertmanager. Với notification group chứa cả firing và resolved, tiêu đề và phần thân phải thể hiện rõ cả hai nhóm. Không chỉ hiển thị `.CommonLabels` hoặc một summary chung nếu các alert thuộc nhiều region hoặc có runbook khác nhau.

## 8. Liên kết notification resolved với incident đang theo dõi

Nếu kênh chat hoặc hệ thống incident hỗ trợ cập nhật cùng một message/thread/record, hãy dùng cơ chế reference ổn định mà integration cung cấp. Các phương án có thể gồm:

- Cập nhật message gốc trong cùng thread bằng message timestamp hoặc thread ID.
- Cập nhật incident record qua incident ID đã tạo khi nhận firing.
- Gửi webhook event resolved có cùng deduplication key hoặc alert fingerprint mà integration đích sử dụng.
- Đính kèm link tới incident hiện có thay vì tạo một incident mới cho sự kiện kết thúc.

Tên trường, key và semantics khác nhau giữa các integration. Không tự giả định `alertname` hoặc fingerprint tự động trở thành incident ID ở hệ thống ngoài. Hãy xác minh adapter/connector đang dùng có lưu mapping giữa alert group, alert fingerprint và message/incident reference hay không.

Nếu integration không hỗ trợ cập nhật cùng message, notification resolved vẫn cần tới đúng kênh đang theo dõi và chứa đủ reference để người trực tìm lại incident. Tránh gửi một tin “resolved” không có service, alertname hoặc incident ID khiến người nhận không biết nó kết thúc sự cố nào.

## 9. Xử lý alert resolve rồi firing trở lại

Một alert có thể chuyển resolved rồi firing trở lại nếu metric dao động quanh ngưỡng. Điều này có thể tạo nhiều thông báo kết thúc và bắt đầu trong thời gian ngắn.

Để tránh trạng thái incident bị đóng/mở liên tục:

- Chọn ngưỡng và `for` phù hợp với độ dao động tự nhiên.
- Xác định điều kiện phục hồi ổn định, có thể cần thời gian duy trì dưới ngưỡng.
- Dùng hysteresis hoặc hai ngưỡng riêng nếu hệ thống và rule hỗ trợ, để ngưỡng phục hồi khác ngưỡng kích hoạt.
- Giữ incident mở cho tới khi người phụ trách xác minh tiêu chí phục hồi và các việc tồn đọng.
- Nếu alert firing lại trong thời gian theo dõi, cập nhật incident hiện tại theo chính sách thay vì tạo incident mới ngoài ý muốn.

Không kéo dài `for` hoặc nới ngưỡng chỉ để giảm notification nếu điều đó làm chậm phát hiện sự cố thật. Cần cân bằng giữa ổn định trạng thái và thời gian phản ứng.

## 10. Phân biệt resolved notification với acknowledgement và escalation

Các trạng thái này biểu thị những việc khác nhau:

- **Acknowledged:** một người đã nhận trách nhiệm hoặc xác nhận đã thấy cảnh báo.
- **Escalated:** cảnh báo/incident được chuyển tới cấp hoặc đội khác vì chưa được xử lý, vượt thời gian phản hồi hoặc cần quyền hạn bổ sung.
- **Resolved:** điều kiện alert không còn firing theo hệ thống giám sát.
- **Closed:** incident được đóng sau khi owner xác nhận theo quy trình.

Một alert đã acknowledged vẫn có thể firing. Một incident đã escalated vẫn có thể được resolved sau đó. Một alert resolved không nhất thiết tự động xóa escalation đang chờ hoặc đóng incident. Cần xác định quy tắc tích hợp rõ ràng, ví dụ resolved notification cập nhật incident thành “Monitoring recovered — verification required”, sau đó incident owner đóng khi các tiêu chí còn lại đạt.

## 11. Ví dụ cấu hình receiver và route

```yaml
route:
  receiver: default-notifications
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="payments"
      receiver: payments-oncall

receivers:
  - name: payments-oncall
    slack_configs:
      - api_url_file: /etc/alertmanager/secrets/slack_webhook_url
        channel: '#oncall-payments'
        send_resolved: true

  - name: default-notifications
    slack_configs:
      - api_url_file: /etc/alertmanager/secrets/default_webhook_url
        channel: '#alert-triage'
        send_resolved: true
```

Ví dụ này minh họa cùng receiver nhận cả firing và resolved. Các secret URL là file tham chiếu, không phải giá trị thật. Trước khi áp dụng, xác nhận route match đúng labels, channel là kênh production được theo dõi, receiver integration hỗ trợ `send_resolved`, và template hiển thị trạng thái rõ ràng.

Nếu dùng nhiều receiver qua `continue: true`, kiểm tra từng integration riêng. Không suy luận rằng bật `send_resolved` ở một receiver sẽ tự bật cho receiver khác.

## 12. Kiểm thử toàn bộ vòng đời từ đầu đến cuối

Một bài test đầy đủ cần tạo được cả trạng thái bắt đầu và kết thúc:

1. **Chuẩn bị:** dùng staging hoặc alert thử, receiver thử và một incident record không ảnh hưởng production.
2. **Kích hoạt:** làm biểu thức alert chuyển firing; xác nhận notification tới đúng receiver, channel, thread hoặc incident record.
3. **Xác nhận nội dung:** kiểm tra alertname, labels, severity, service, region, thời điểm, giá trị đo, dashboard và runbook.
4. **Acknowledgement:** xác nhận người trực có thể nhận việc và incident ID/reference được lưu lại nếu integration hỗ trợ.
5. **Phục hồi:** đưa metric về vùng bình thường đủ thời gian để rule resolve.
6. **Kiểm tra receiver:** xác nhận receiver có gửi resolved notification và không bị silence hoặc route khác chặn ngoài ý muốn.
7. **Kiểm tra đích nhận:** mở đúng kênh/thread/incident record; xác nhận notification kết thúc gắn với đúng sự cố, không tạo một incident mới không cần thiết.
8. **Kiểm tra bằng chứng:** xác nhận nội dung resolved có thời điểm, phạm vi và metric phục hồi; kiểm tra thêm SLI hoặc synthetic probe nếu cần.
9. **Đóng incident:** thực hiện theo quy trình owner, không tự đóng chỉ vì alert hết firing nếu còn backlog hoặc follow-up.
10. **Thử tái phát:** làm alert firing lại và xác nhận hệ thống cập nhật incident/thread theo chính sách.

Nên thử thêm các trường hợp: notification firing gửi được nhưng resolved bị lỗi; receiver đổi giữa hai trạng thái; labels thay đổi; alert group có cả firing và resolved; silence còn hoạt động; receiver không hỗ trợ resolved; incident đã đóng trước khi alert tái phát.

## 13. Điều tra khi không nhận được thông báo kết thúc

Khi alert đã resolved nhưng người trực không thấy thông báo kết thúc, kiểm tra theo thứ tự:

1. Alert instance đã thực sự resolved trong Alertmanager chưa, hay chỉ biến mất khỏi dashboard do truy vấn/retention?
2. Receiver integration có cấu hình `send_resolved: true` hoặc tùy chọn tương đương không?
3. Integration có hỗ trợ sự kiện resolved với loại notification đang dùng không?
4. Route của alert resolved có còn khớp cùng receiver không? Labels có thay đổi không?
5. Có silence, inhibition, grouping hoặc policy nào làm notification không được gửi theo cách mong đợi không?
6. Log của Alertmanager và receiver có ghi nhận lỗi gửi, retry hoặc API rejection không?
7. Hệ thống đích có nhận event nhưng không cập nhật thread/incident do thiếu mapping hoặc permission không?
8. Người trực có đang xem đúng workspace, channel, project hoặc incident queue không?

Nếu notification đã được gửi nhưng không cập nhật incident, phân biệt lỗi vận chuyển với lỗi mapping ở integration đích. Ghi lại alert fingerprint/group key, thời điểm gửi, receiver, response của endpoint và incident reference theo chính sách log. Không ghi secret hoặc dữ liệu cá nhân vào báo cáo điều tra.

## 14. Những lỗi thường gặp

- **Không bật gửi resolved:** alert chuyển trạng thái nhưng receiver chỉ gửi firing. Bật và kiểm thử `send_resolved` hoặc tùy chọn tương đương.
- **Cho rằng resolved đồng nghĩa incident closed:** backlog, đối soát hoặc follow-up vẫn còn. Giữ bước xác minh và đóng incident riêng.
- **Route firing và resolved khác nhau ngoài ý muốn:** labels thay đổi hoặc matcher không ổn định khiến trạng thái kết thúc tới receiver khác. Giữ identity và route labels ổn định.
- **Thông báo resolved thiếu reference:** người trực không biết nó kết thúc incident nào. Thêm alertname, service, phạm vi và incident ID/link.
- **Chỉ gửi resolved tới một receiver trong fan-out:** nhóm phối hợp không nhận kết thúc dù đã nhận firing. Kiểm thử từng receiver theo vai trò.
- **Template chỉ hiển thị trạng thái chung:** group có nhiều alert nhưng không rõ instance nào đã resolve. Liệt kê từng alert và trạng thái.
- **Auto-close incident quá sớm:** metric vừa xuống ngưỡng nhưng người dùng hoặc tác vụ vẫn bị ảnh hưởng. Yêu cầu tiêu chí phục hồi và owner xác nhận.
- **Không thử alert tái phát:** incident bị đóng rồi alert firing lại tạo bản ghi rời rạc. Kiểm thử quy tắc reopen hoặc tạo incident mới.
- **Không kiểm tra quyền và kênh đích:** event đã gửi nhưng không ai trong ca trực nhìn thấy. Dùng tài khoản/role thực tế để kiểm tra.

## 15. Checklist trước khi bật thông báo resolved

- [ ] Alert có identity và labels ổn định trong toàn vòng đời.
- [ ] Route firing và resolved đưa tới receiver/kênh đúng theo vai trò.
- [ ] Integration hỗ trợ resolved và đã bật `send_resolved` hoặc tùy chọn tương đương.
- [ ] Mỗi receiver trong fan-out được kiểm thử riêng cho trạng thái kết thúc.
- [ ] Template phân biệt firing và resolved, liệt kê từng alert trong group.
- [ ] Notification có service, environment, region, thời điểm và incident reference.
- [ ] Có bằng chứng kỹ thuật phục hồi và liên kết dashboard/runbook.
- [ ] Người trực nhận được resolved tại đúng channel/thread/project/incident record.
- [ ] Alert resolved không tự động đóng incident khi còn bước xác minh hoặc follow-up.
- [ ] Đã thử route thay đổi, silence, receiver lỗi, group hỗn hợp và alert tái phát.
- [ ] Có log/metrics để điều tra lỗi gửi notification và lỗi cập nhật incident.

### Bài tập vận dụng

Một alert `CheckoutHighErrorRatio` đã firing và tạo incident `INC-4821` trong hệ thống theo dõi sự cố. Người trực đã acknowledge và đang theo dõi thread `#oncall-payments`. Sau khi rollback, tỷ lệ 5xx giảm xuống 0,2% trong 10 phút và Alertmanager đánh dấu alert resolved. Tuy nhiên, người trực không thấy thông báo kết thúc trong thread.

Hãy trả lời:

1. Cần kiểm tra những điểm nào trong Alertmanager và receiver?
2. Vì sao cần kiểm tra route labels và `send_resolved`?
3. Nội dung resolved tối thiểu nên chứa những gì để gắn với `INC-4821`?
4. Có thể đóng incident ngay khi alert resolved không?

**Gợi ý đáp án:** Kiểm tra alert instance đã resolved, receiver có bật `send_resolved`, integration hỗ trợ resolved, route vẫn khớp `payments-oncall`, labels/grouping key không đổi, log gửi notification và quyền/kênh đích. Nội dung cần có trạng thái resolved, alertname, service, environment/region, thời gian bắt đầu/kết thúc, giá trị 5xx 0,2%, incident ID `INC-4821` và liên kết thread/runbook. Chưa nên đóng incident chỉ dựa trên alert resolved; cần xác minh checkout success, backlog, giao dịch thất bại tồn đọng và các bước follow-up theo quy trình.

## Kết luận

Thông báo kết thúc là một phần thiết yếu của vòng đời cảnh báo. Hãy xác nhận receiver hỗ trợ và bật gửi resolved, giữ identity/labels/route ổn định, thiết kế template có bằng chứng phục hồi và liên kết tới incident đang theo dõi. Kiểm thử từng receiver từ firing tới resolved, bao gồm thread hoặc incident record thực tế. Cuối cùng, tách trạng thái alert resolved khỏi incident closed để bảo đảm hệ thống chỉ kết thúc công việc khi người phụ trách đã xác minh tác động và hoàn tất các bước cần thiết.
