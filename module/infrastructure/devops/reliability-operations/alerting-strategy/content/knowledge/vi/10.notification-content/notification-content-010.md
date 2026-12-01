# Kiểm tra tính hữu dụng của thông báo khi người trực thiếu bối cảnh

Một cảnh báo có thể được kích hoạt đúng nhưng vẫn không giúp người trực xử lý sự cố. Thông báo chỉ ghi “HighErrorRate firing” hoặc “CPU vượt ngưỡng” buộc người nhận phải tự tìm dịch vụ, vùng bị ảnh hưởng, mức độ nghiêm trọng, thời điểm bắt đầu và bước điều tra đầu tiên. Trong lúc đó, sự cố vẫn tiếp diễn và thời gian khôi phục bị kéo dài.

Trong module DEVOPS_ALERTING_STRATEGY, thông báo cần chuyển tín hiệu sức khỏe dịch vụ và SLO thành thông tin có thể hành động. Một thông báo hữu ích giúp người trực hiểu điều gì đang xảy ra, ảnh hưởng ở đâu, vì sao cần chú ý ngay lúc này, ai chịu trách nhiệm và nên bắt đầu từ đâu. Bài học này hướng dẫn cách thiết kế nội dung, giữ ngữ cảnh khi grouping nhiều alert, dùng labels và annotations đúng mục đích, xây template và kiểm tra thông báo từ góc nhìn của người nhận.

## 1. Một alert firing chưa chắc là một thông báo hữu ích

Rule engine có thể đánh giá biểu thức chính xác và chuyển alert sang Firing, nhưng notification vẫn có thể thiếu thông tin cần thiết. Ví dụ:

**Thông báo thiếu bối cảnh**

~~~text
[ALERT] CheckoutHighErrorRatio
Status: firing
~~~

Người trực chưa biết checkout đang ở môi trường nào, region nào bị ảnh hưởng, tỷ lệ lỗi hiện tại là bao nhiêu, ngưỡng là gì, điều kiện đã kéo dài bao lâu hay đội nào cần tiếp nhận.

**Thông báo có thể hành động**

~~~text
[PAGE] Checkout: tỷ lệ lỗi tăng tại ap-southeast-1

Ảnh hưởng: 3,4% request checkout thất bại, vượt ngưỡng 2%.
Điều kiện đã duy trì 5 phút; lưu lượng hiện tại 42 request/giây.
Phạm vi: production / ap-southeast-1.
Owner: Payments On-call.

Bắt đầu:
1. Kiểm tra dashboard checkout theo region.
2. So sánh lỗi với latency và trạng thái payment provider.
3. Thực hiện các bước giảm thiểu trong runbook nếu xác nhận dependency đang suy giảm.

Runbook: https://runbooks.example/checkout/high-error-ratio
Dashboard: https://grafana.example/d/checkout
~~~

Thông báo thứ hai đưa ra đủ dữ kiện để người nhận bắt đầu điều tra. Các con số chỉ minh họa; môi trường thực tế cần lấy giá trị từ SLI và telemetry đã được xác minh.

Một cảnh báo có thể hành động nên trả lời được sáu câu hỏi:

1. **Điều gì xảy ra?** Nêu triệu chứng hoặc điều kiện đã vượt ngưỡng.
2. **Ảnh hưởng ở đâu?** Dịch vụ, môi trường, region, endpoint hoặc luồng nghiệp vụ nào.
3. **Mức độ nào?** Severity, phạm vi người dùng và mức suy giảm SLO.
4. **Từ khi nào và còn tiếp diễn không?** Thời điểm bắt đầu, cửa sổ đo và trạng thái hiện tại.
5. **Ai chịu trách nhiệm?** Đội hoặc lịch on-call cần tiếp nhận.
6. **Bắt đầu từ đâu?** Runbook, dashboard, truy vấn và hành động kiểm tra đầu tiên.

Nếu người trực phải mở nhiều hệ thống chỉ để xác định alert thuộc dịch vụ nào, thông báo chưa cung cấp đủ ngữ cảnh.

## 2. Thiết kế nội dung theo thứ tự người trực cần đọc

Người nhận thường đọc thông báo trên điện thoại hoặc giữa nhiều công việc. Vì vậy, hãy đưa thông tin quan trọng lên đầu và tách rõ phần tóm tắt với phần điều tra.

Một cấu trúc thực tế:

| Thành phần | Nội dung cần có | Mục đích |
|---|---|---|
| Tiêu đề | Severity + dịch vụ + triệu chứng + phạm vi | Nhận biết nhanh |
| Summary | Một câu mô tả điều kiện đang xảy ra | Hiểu vấn đề |
| Impact | SLI, số lượng hoặc nhóm người dùng bị ảnh hưởng | Đánh giá mức độ |
| Evidence | Giá trị hiện tại, ngưỡng, cửa sổ và lưu lượng | Kiểm chứng |
| Ownership | Team, service owner hoặc on-call | Biết ai xử lý |
| First action | Một đến ba bước xác minh an toàn | Bắt đầu phản ứng |
| Links | Runbook, dashboard, logs/traces hoặc incident | Đi sâu điều tra |
| Lifecycle | Firing/Resolved, startsAt và thời gian cập nhật | Theo dõi diễn biến |

Không cần đưa mọi dữ liệu telemetry vào một notification. Hãy chọn dữ kiện đủ để quyết định hành động và cung cấp liên kết tới dashboard có bộ lọc phù hợp để xem chi tiết. Một thông báo dài nhưng không có thứ tự ưu tiên cũng khó sử dụng như một thông báo quá ngắn.

### Tiêu đề cần có danh tính và phạm vi

Tiêu đề nên đủ cụ thể để người trực phân biệt nhiều cảnh báo cùng lúc. Ví dụ:

- Tốt: `[PAGE] checkout / ap-southeast-1 — error ratio vượt SLO`
- Kém: `[ALERT] HighErrorRate`

Nếu alert được grouping theo service và region, có thể dùng hai label đó trong tiêu đề. Nếu một notification chứa nhiều service hoặc region, không giả định các trường này là duy nhất; hãy dùng tiêu đề nhóm và liệt kê từng alert trong phần nội dung.

## 3. Phân biệt severity, impact và priority

Ba khái niệm này có liên quan nhưng không nên dùng thay thế cho nhau:

- **Severity:** mức nghiêm trọng theo chính sách cảnh báo, thường quyết định page hay ticket.
- **Impact:** hậu quả thực tế hoặc phạm vi ảnh hưởng tới người dùng, giao dịch, dữ liệu hay SLO.
- **Priority:** thứ tự xử lý tương đối khi đội trực có nhiều công việc hoặc incident cùng lúc.

Ví dụ, một alert severity page có thể chỉ ảnh hưởng một region nhưng luồng thanh toán cốt lõi đang thất bại. Một warning có thể ảnh hưởng nhiều instance nhưng chưa tác động người dùng vì capacity còn dư. Priority của incident còn phụ thuộc các sự cố đang diễn ra và yêu cầu nghiệp vụ.

Thông báo nên ghi rõ severity theo vocabulary thống nhất, sau đó mô tả impact bằng bằng chứng. Không suy ra số người dùng bị ảnh hưởng nếu telemetry không đo được số đó. Nếu chỉ biết số request lỗi, hãy ghi số request hoặc tỷ lệ lỗi và nói rõ đó là chỉ số thay thế cho mức ảnh hưởng.

## 4. Chọn dữ kiện định lượng có thể kiểm chứng

Một thông báo nên đưa ra giá trị đủ để người trực xác nhận vì sao rule firing. Tùy loại alert, dữ kiện có thể gồm:

- Giá trị hiện tại và ngưỡng cấu hình.
- Cửa sổ đánh giá và thời gian duy trì.
- Error ratio, burn rate và lượng error budget tiêu thụ.
- p95/p99 latency và mục tiêu SLO.
- Queue age, consumer lag và deadline.
- Disk headroom, tốc độ tăng và thời gian dự kiến còn lại.
- Số request, giao dịch hoặc tác vụ bị ảnh hưởng.
- Region, route group hoặc dependency liên quan.

Ví dụ, “latency cao” không đủ cụ thể. “p95 checkout là 1,2 giây, vượt mục tiêu 800 ms trong 10 phút, tại production/ap-southeast-1” cung cấp căn cứ rõ hơn.

Dữ kiện phải cùng đơn vị và cùng phạm vi với rule. Nếu alert tính p95 theo service/region, không đưa CPU của một pod không liên quan vào summary. Nếu error ratio được tính trong cửa sổ 5 phút, đừng mô tả nó như tỷ lệ lỗi cả ngày. Nếu dùng burn rate, ghi rõ đây là hệ số so với tốc độ tiêu thụ error budget cho phép, không phải phần trăm lỗi.

Không làm tròn quá mức khiến người nhận hiểu sai. Với tỷ lệ rất nhỏ, chọn định dạng phù hợp; với dung lượng hoặc thời gian, dùng đơn vị dễ đọc. Nếu dữ liệu không có hoặc không đủ mẫu, hãy nêu rõ “không đủ dữ liệu để đánh giá” thay vì hiển thị 0.

## 5. Dùng labels và annotations để cung cấp đúng ngữ cảnh

Trong Prometheus alert rule, labels thường dùng cho danh tính, routing, grouping và inhibition. Annotations dành cho mô tả, giá trị động và liên kết hỗ trợ điều tra.

Ví dụ:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (service, region) (
              rate(http_requests_total{
                service="checkout",
                outcome="bad"
              }[5m])
            )
            /
            clamp_min(
              sum by (service, region) (
                rate(http_requests_total{
                  service="checkout",
                  outcome=~"good|bad"
                }[5m])
              ),
              0.000001
            )
          ) > 0.02
          and on (service, region)
          (
            sum by (service, region) (
              rate(http_requests_total{
                service="checkout",
                outcome=~"good|bad"
              }[5m])
            ) > 5
          )
        for: 5m
        labels:
          severity: page
          service: checkout
          team: payments
          environment: production
        annotations:
          summary: "Tỷ lệ lỗi checkout cao tại {{ $labels.region }}"
          description: >-
            Error ratio hiện tại {{ humanizePercentage $value }},
            vượt ngưỡng 2% trong ít nhất 5 phút.
            Service={{ $labels.service }},
            region={{ $labels.region }},
            environment={{ $labels.environment }}.
          impact: "Người dùng có thể không hoàn tất được thanh toán."
          action: "Kiểm tra dashboard và trạng thái payment provider."
          runbook_url: "https://runbooks.example/checkout/high-error-ratio"
          dashboard_url: "https://grafana.example/d/checkout"
~~~

Ví dụ giả định metric có nhãn service, region, environment và outcome với cách phân loại good/bad nhất quán. Điều kiện lưu lượng tối thiểu 5 request/giây chỉ để minh họa, phải điều chỉnh theo tải và SLO. Nếu biểu thức không trả series khi thiếu dữ liệu, cần cảnh báo telemetry riêng.

Trong template Prometheus:

- `$labels` chứa labels của alert instance.
- `$value` là giá trị biểu thức tại thời điểm đánh giá.
- Các hàm như `humanizePercentage` giúp định dạng giá trị ratio theo phần trăm.

Chỉ tham chiếu label chắc chắn tồn tại trong kết quả biểu thức hoặc được thêm vào rule. Nếu dùng `$labels.region` nhưng biểu thức đã tổng hợp bỏ region, thông báo sẽ thiếu vùng. Kiểm tra labels đầu ra cùng alert rule trước khi viết template.

Không đưa dữ liệu cá nhân, token, thông tin xác thực hoặc URL chứa bí mật vào labels/annotations. Dashboard và runbook phải có quyền truy cập phù hợp với người nhận notification.

## 6. Hiểu CommonLabels và CommonAnnotations khi Alertmanager grouping

Alertmanager có thể gom nhiều alert instance vào một notification group. Khi đó template nhận một đối tượng dữ liệu nhóm, không phải một alert duy nhất.

Một số trường quan trọng:

| Trường template | Ý nghĩa |
|---|---|
| `.Status` | Trạng thái tổng hợp của notification, thường là firing hoặc resolved |
| `.Receiver` | Tên receiver đang gửi |
| `.GroupLabels` | Các labels dùng để xác định notification group |
| `.CommonLabels` | Các labels có cùng giá trị ở tất cả alert trong nhóm |
| `.CommonAnnotations` | Các annotations giống nhau ở tất cả alert trong nhóm |
| `.Alerts` | Danh sách alert thành viên |
| `.Alerts.Firing` | Các alert đang firing trong notification |
| `.Alerts.Resolved` | Các alert đã resolved được đưa vào notification |
| `.ExternalURL` | Địa chỉ ngoài của Alertmanager |

Điểm dễ gây thiếu bối cảnh là `.CommonLabels` chỉ giữ label chung giữa tất cả alert. Nếu một nhóm chứa hai region, `.CommonLabels.region` không còn một giá trị duy nhất. Tương tự, nếu summary hoặc runbook URL khác nhau giữa các alert, chúng có thể không xuất hiện trong `.CommonAnnotations`.

Vì vậy:

- Dùng `.GroupLabels` cho các chiều mà route đã chủ ý gom nhóm.
- Dùng `.CommonLabels` và `.CommonAnnotations` khi thực sự cần giá trị chung.
- Duyệt từng phần tử trong `.Alerts.Firing` hoặc `.Alerts.Resolved` để hiển thị thông tin riêng.
- Không giả định notification group chỉ có một alert.
- Kiểm tra cấu hình `group_by` cùng template để bảo đảm thông tin cần thiết không bị mất.

Nếu muốn một notification luôn có một service và region, có thể đưa các label đó vào `group_by`. Nếu cần gom nhiều vùng để giảm số thông báo, tiêu đề phải nói rõ đây là một nhóm và phần thân phải liệt kê từng vùng.

## 7. Ví dụ Alertmanager template cho nhóm nhiều alert

Template dưới đây minh họa cách hiển thị thông tin chung ở tiêu đề và chi tiết từng alert ở phần thân. Nó xử lý cả alert đang firing và resolved:

~~~gotemplate
{{ define "notify.title" -}}
[{{ .Status | toUpper }}]
{{- if .GroupLabels.alertname }}
{{ .GroupLabels.alertname }}
{{- else }}
Alert group
{{- end }}
{{- if .GroupLabels.service }} / {{ .GroupLabels.service }}{{ end }}
{{- if .GroupLabels.region }} / {{ .GroupLabels.region }}{{ end }}
{{- end }}

{{ define "notify.body" -}}
Receiver: {{ .Receiver }}
{{ if gt (len .Alerts.Firing) 0 }}
FIRING ({{ len .Alerts.Firing }}):
{{ range .Alerts.Firing -}}
- {{ .Labels.alertname }} | {{ .Labels.service }} | {{ .Labels.region }}
  Summary: {{ .Annotations.summary }}
  Impact: {{ .Annotations.impact }}
  Evidence: {{ .Annotations.description }}
  Started: {{ .StartsAt }}
  Runbook: {{ .Annotations.runbook_url }}
  Dashboard: {{ .Annotations.dashboard_url }}
{{ end }}
{{ end }}
{{ if gt (len .Alerts.Resolved) 0 }}
RESOLVED ({{ len .Alerts.Resolved }}):
{{ range .Alerts.Resolved -}}
- {{ .Labels.alertname }} | {{ .Labels.service }} | {{ .Labels.region }}
  Resolved at: {{ .EndsAt }}
  Summary: {{ .Annotations.summary }}
{{ end }}
{{ end }}
{{- end }}
~~~

Template giả định alert có các annotations summary, impact, description, runbook_url và dashboard_url. Nếu một số loại alert không cung cấp trường này, nội dung tương ứng có thể trống; cần dùng fallback hoặc chuẩn hóa metadata giữa các rule. Tùy receiver, có thể cần định dạng Markdown hoặc escape ký tự đặc biệt.

Khai báo template và sử dụng trong cấu hình Alertmanager có thể như sau:

~~~yaml
templates:
  - "/etc/alertmanager/templates/*.tmpl"

route:
  receiver: oncall
  group_by: ["alertname", "service", "region"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

receivers:
  - name: oncall
    slack_configs:
      - channel: "#payments-oncall"
        title: '{{ template "notify.title" . }}'
        text: '{{ template "notify.body" . }}'
        send_resolved: true
~~~

Đây là phần cấu hình minh họa; integration credentials và endpoint của receiver phải được cung cấp qua cơ chế bảo mật phù hợp với môi trường. Không ghi webhook URL hoặc token trực tiếp vào tài liệu hay template.

Nếu `group_by` gồm alertname, service và region, tiêu đề có thể dùng các trường tương ứng trong `.GroupLabels`. Phần thân vẫn duyệt từng alert vì mỗi alert có thể có annotations và thời điểm khác nhau. Nếu grouping rộng hơn, bỏ giả định về service/region duy nhất khỏi tiêu đề và hiển thị các giá trị theo từng alert.

## 8. Viết summary và description không mơ hồ

Summary nên mô tả triệu chứng cùng phạm vi chính. Description giải thích bằng chứng và thời gian. Tránh các câu chung chung như “Service unhealthy”, “Something is wrong” hoặc “Threshold exceeded”.

Một mẫu summary:

`<dịch vụ> <triệu chứng> tại <phạm vi>`

Một mẫu description:

`<giá trị hiện tại> vượt <ngưỡng/mục tiêu> trong <cửa sổ>; <điều kiện bổ sung hoặc số mẫu>.`

Ví dụ:

- Summary: “Checkout p95 latency vượt mục tiêu tại ap-southeast-1”.
- Description: “p95 hiện tại 1,2 giây, cao hơn mục tiêu 800 ms trong 10 phút; lưu lượng 42 request/giây”.
- Impact: “Người dùng ở region này có thể phải chờ lâu hoặc timeout khi thanh toán”.
- Action: “Kiểm tra latency payment provider và queue age trước khi thay đổi capacity”.

Không gộp nguyên nhân giả định vào summary như thể đó là sự thật. Nếu chỉ biết triệu chứng, hãy ghi “nghi ngờ dependency chậm” và liên kết dữ kiện hỗ trợ. Chỉ ghi nguyên nhân đã xác minh sau khi có bằng chứng.

## 9. Cung cấp first action mà không biến notification thành runbook dài

Notification nên đưa ra một hoặc vài bước đầu tiên, không sao chép toàn bộ runbook. Người trực cần biết bắt đầu kiểm tra ở đâu, còn các bước chi tiết nên nằm trong tài liệu xử lý.

Một first action tốt:

- Bắt đầu bằng động từ rõ ràng: kiểm tra, so sánh, xác nhận, khoanh vùng.
- Chỉ ra dashboard hoặc tín hiệu cần mở.
- Nêu điều kiện để thực hiện bước giảm thiểu.
- Không yêu cầu thao tác nguy hiểm nếu chưa xác minh phạm vi.
- Không đưa giả thuyết thành lệnh hành động.

Ví dụ:

**Không đủ rõ:** “Investigate checkout”.

**Có thể hành động:** “Mở dashboard checkout theo service và region; so sánh error ratio với payment provider latency. Nếu provider timeout tăng đồng thời, làm theo nhánh dependency failure trong runbook.”

Với một alert có nhiều nguyên nhân khả dĩ, hãy đưa ra bước xác minh an toàn đầu tiên và để runbook hướng dẫn các nhánh tiếp theo. Không khuyến khích rollback, failover hoặc scale nếu chưa có điều kiện áp dụng và giới hạn an toàn.

## 10. Liên kết dashboard và runbook phải mở đúng ngữ cảnh

Một liên kết dashboard chỉ hữu ích nếu người trực nhìn thấy đúng service, region, environment và khoảng thời gian liên quan. Nếu dashboard mở ở trạng thái mặc định toàn hệ thống, người nhận vẫn phải tự lọc lại.

Các liên kết nên:

- Trỏ tới dashboard ổn định, không phụ thuộc session cá nhân.
- Truyền các biến service/region/environment nếu nền tảng hỗ trợ.
- Chọn khoảng thời gian bao phủ thời điểm alert bắt đầu và giai đoạn gần nhất.
- Dùng quyền truy cập phù hợp với đội nhận.
- Có fallback nếu dashboard hoặc runbook tạm thời không khả dụng.

Runbook URL nên dẫn tới đúng loại sự cố hoặc bước xử lý. Tránh chỉ liên kết trang chủ wiki. Có thể dùng annotation `runbook_url` và `dashboard_url` để receiver template hiển thị nhất quán.

Không đưa query string chứa token, thông tin cá nhân hoặc dữ liệu nhạy cảm vào URL. Nếu cần truy cập hệ thống nội bộ, dùng cơ chế đăng nhập và phân quyền tiêu chuẩn.

## 11. Thiết kế notification cho nhiều loại người nhận

Cùng một alert có thể được gửi tới on-call, kênh nhóm, ticket system hoặc email. Mỗi nơi có giới hạn hiển thị khác nhau, nhưng thông tin cốt lõi cần nhất quán.

| Kênh | Ưu tiên nội dung | Lưu ý |
|---|---|---|
| On-call / paging | Severity, service, impact, startsAt, first action, runbook | Ngắn, dễ đọc trên điện thoại |
| Chat channel | Summary, phạm vi, evidence, links, firing/resolved | Hỗ trợ nhóm phối hợp |
| Ticket | Mô tả đầy đủ, owner, thời điểm, dữ kiện, tiêu chí hoàn tất | Có thể lưu lịch sử điều tra |
| Email digest | Xu hướng, số lần firing, trạng thái và liên kết | Phù hợp thông tin không khẩn cấp |

Không nên dùng một template dài cho mọi kênh. Hãy giữ một schema nội dung chung rồi định dạng riêng theo receiver. Page cần ưu tiên hành động tức thời; ticket cần có đủ dữ kiện để xử lý trong thời gian dài hơn; digest có thể tổng hợp xu hướng.

Cần kiểm tra notification đã được nhận và hiển thị như thế nào ở thiết bị thật. Một template đúng trong YAML có thể bị cắt dòng, mất định dạng hoặc ẩn link trên ứng dụng chat.

## 12. Bảo đảm thông tin vẫn rõ khi có nhiều alert trong một group

Grouping giúp giảm nhiễu, nhưng có thể làm notification mất chi tiết nếu template chỉ hiển thị các trường chung. Ví dụ, một group gồm ba alert cho ba region có thể có CommonLabels.alertname và CommonLabels.service, nhưng không có CommonLabels.region.

Có ba cách thiết kế:

1. **Group theo service và region:** tạo notification riêng cho từng phạm vi, dễ định tuyến và xử lý độc lập.
2. **Group rộng theo service:** một notification chứa nhiều region; template phải duyệt từng alert và liệt kê region của từng alert.
3. **Group theo loại sự cố:** gom nhiều service; tiêu đề chỉ mô tả nhóm, phần thân liệt kê service và owner tương ứng.

Chọn cách phù hợp với khả năng xử lý của đội. Nếu người trực cần giao việc riêng theo từng vùng, group quá rộng có thể làm chậm phản ứng. Nếu hàng trăm instance cùng một sự cố, group theo instance lại tạo quá nhiều notification.

Đừng dùng `.CommonAnnotations.summary` như summary duy nhất khi các alert trong nhóm có nội dung khác nhau. Hãy duyệt `.Alerts` để hiển thị từng summary. Nếu cần tóm tắt toàn nhóm, tạo một tiêu đề dựa trên group labels và số lượng alert firing/resolved.

## 13. Xử lý trạng thái thiếu dữ liệu và thông tin không có sẵn

Một số alert không có giá trị metric hiện tại, không có region hoặc không có runbook. Notification cần thể hiện điều đó rõ ràng để người trực không suy luận sai.

Ví dụ:

- Nếu thiếu region, ghi “phạm vi region chưa xác định” và cung cấp liên kết tới dashboard kiểm tra telemetry.
- Nếu metric không đủ mẫu, ghi “không đủ dữ liệu để đánh giá SLI”.
- Nếu runbook chưa được khai báo, hiển thị cảnh báo cấu hình thiếu hoặc liên kết tới quy trình escalation chung đã được phê duyệt.
- Nếu alert là No Data hoặc rule evaluation error, nêu rõ đây là vấn đề telemetry/đánh giá rule, không mô tả như lỗi nghiệp vụ đã xác nhận.
- Nếu notification không có alert firing nhưng có resolved, hiển thị rõ trạng thái phục hồi.

Không thay giá trị thiếu bằng 0 nếu 0 có ý nghĩa là hệ thống khỏe. Một trường trống nên được xử lý bằng fallback rõ ràng hoặc được phát hiện qua kiểm tra chất lượng cấu hình.

Có thể duy trì một quy ước metadata tối thiểu cho các alert cần page:

- summary
- description
- service
- team
- severity
- runbook_url
- dashboard_url hoặc generator link
- impact hoặc action khi loại alert yêu cầu

Không phải mọi trường đều có thể áp dụng cho mọi loại cảnh báo. Ví dụ, alert mất telemetry có thể không có metric value; khi đó description nên nêu nguồn dữ liệu hoặc target đang thiếu.

## 14. Tránh thông báo quá dài, trùng lặp hoặc gây hiểu nhầm

Một notification tốt không phải notification chứa nhiều chữ nhất. Những vấn đề thường gặp:

| Vấn đề | Hệ quả | Cách cải thiện |
|---|---|---|
| Summary chỉ có tên rule | Người nhận không biết triệu chứng | Thêm service và phạm vi |
| Thiếu giá trị và ngưỡng | Không thể xác nhận vì sao firing | Hiển thị value, threshold, window |
| Không có owner | Không rõ ai cần tiếp nhận | Thêm team hoặc route ownership |
| Không có runbook | Người trực phải tự tìm quy trình | Thêm URL tới đúng tài liệu |
| Dùng CommonLabels cho trường không chung | Nội dung trống hoặc sai | Duyệt từng alert |
| Grouping quá rộng | Mất chi tiết phạm vi | Điều chỉnh group_by hoặc template |
| Grouping quá hẹp | Nhiều notification trùng | Gộp theo service/region phù hợp |
| Đưa giả thuyết thành nguyên nhân | Có thể dẫn tới hành động sai | Phân biệt evidence và hypothesis |
| Dùng dữ liệu động làm label | Fingerprint thay đổi liên tục | Chuyển giá trị động sang annotation |
| Đưa bí mật vào notification | Rò rỉ thông tin | Dùng link có xác thực và không nhúng credential |

Thông báo cũng nên tránh gửi lại toàn bộ nội dung giống nhau ở mỗi repeat interval. Hãy sử dụng group interval và repeat interval phù hợp, nhưng không làm mất cập nhật mới về phạm vi hoặc impact. Nếu notification group thay đổi thành viên, template cần cho người nhận biết alert nào mới firing và alert nào đã resolved.

## 15. Kiểm tra tính hữu dụng bằng bài tập người nhận

Cách tốt nhất để đánh giá notification là đưa nó cho một người trực chưa biết trước sự cố và yêu cầu họ bắt đầu xử lý chỉ từ thông báo. Không giải thích thêm bằng lời trong lúc kiểm tra.

Hãy quan sát xem người nhận có thể:

1. Xác định dịch vụ, môi trường và phạm vi ảnh hưởng.
2. Phân biệt triệu chứng với nguyên nhân giả định.
3. Hiểu severity và lý do cần phản ứng.
4. Xác định thời điểm bắt đầu và điều kiện đang còn firing hay đã resolved.
5. Tìm đúng owner hoặc đội on-call.
6. Mở dashboard và runbook đúng ngữ cảnh.
7. Chọn được bước xác minh đầu tiên an toàn.
8. Biết khi nào cần escalation.

Nếu người nhận phải hỏi “dịch vụ nào?”, “ở region nào?”, “ngưỡng là bao nhiêu?” hoặc “tôi cần làm gì?”, hãy bổ sung thông tin đó vào alert rule hoặc template. Nếu thông báo chứa quá nhiều trường khiến người nhận không tìm được hành động đầu tiên, hãy sắp xếp lại và chuyển chi tiết phụ sang dashboard.

Có thể dùng một thang đánh giá nội bộ:

| Tiêu chí | Đạt khi |
|---|---|
| Nhận diện | Biết alert, service và environment |
| Phạm vi | Biết region/route/nhóm bị ảnh hưởng hoặc biết rõ dữ liệu chưa xác định |
| Mức độ | Hiểu severity và bằng chứng impact |
| Thời gian | Biết startsAt, cửa sổ và trạng thái |
| Ownership | Biết đội chịu trách nhiệm |
| Hành động | Có first action an toàn và runbook |
| Khả năng đọc | Thông tin quan trọng xuất hiện trước, không bị lặp hoặc cắt mất |

Không dùng điểm số để thay thế phản hồi định tính. Mục tiêu là tìm thông tin còn thiếu và giảm thời gian từ lúc nhận page tới lúc bắt đầu hành động.

## 16. Kiểm thử template và notification end-to-end

Kiểm tra cấu hình YAML chỉ là bước đầu. Cần kiểm tra dữ liệu thực tế mà template nhận được và cách receiver hiển thị.

Một ma trận kiểm thử nên gồm:

| Kịch bản | Điều cần xác minh |
|---|---|
| Một alert firing | Summary, impact, value, owner và links đều hiện |
| Nhiều alert cùng service/region | Group summary và từng alert không bị mất |
| Nhiều region trong một group | Không giả định CommonLabels.region tồn tại |
| Một alert firing, một alert resolved | Cả hai trạng thái được hiển thị đúng |
| Thiếu annotation | Có fallback hoặc báo cấu hình thiếu |
| Thiếu label quan trọng | Không định tuyến sai; có cảnh báo chất lượng metadata |
| Giá trị động thay đổi | Fingerprint không thay đổi chỉ vì annotation đổi |
| Receiver timeout/retry | Notification không tạo incident trùng ngoài chính sách |
| Nội dung có ký tự đặc biệt | Template không lỗi hoặc làm hỏng định dạng |
| Link không truy cập được | Có đường điều tra hoặc escalation thay thế |

Với Prometheus, dùng `promtool check rules` và `promtool test rules` để kiểm tra rule cùng annotation template trong môi trường thử nghiệm. Với Alertmanager, kiểm tra cấu hình và template bằng công cụ phù hợp phiên bản đang chạy, sau đó gửi test alert tới receiver thử nghiệm. Xác nhận cả notification firing và resolved nếu receiver được cấu hình gửi resolved.

Kiểm tra trên giao diện thật của kênh nhận, bao gồm màn hình nhỏ. Đảm bảo tiêu đề không bị cắt mất service hoặc severity, các link có thể mở và nội dung không lộ dữ liệu không được phép.

## 17. Checklist review một notification trước khi đưa vào lịch trực

Trước khi bật page, hãy xác nhận:

- Tiêu đề có severity, service và phạm vi đủ để nhận diện không?
- Summary mô tả triệu chứng cụ thể hay chỉ lặp tên rule?
- Có giá trị hiện tại, ngưỡng, cửa sổ và số mẫu khi cần không?
- Impact có dựa trên dữ kiện thực tế không?
- Có phân biệt điều đã biết với giả thuyết nguyên nhân không?
- Team/owner và receiver có đúng không?
- First action có an toàn và khả thi không?
- Runbook và dashboard mở đúng service/region/time range không?
- Template có xử lý notification group nhiều alert không?
- Có xử lý firing, resolved và thiếu dữ liệu không?
- Có tránh PII, token và thông tin xác thực không?
- Đã kiểm tra nội dung trên kênh nhận thực tế chưa?
- Một người trực không có bối cảnh trước đó có thể bắt đầu xử lý không?

Thông báo là giao diện đầu tiên giữa hệ thống cảnh báo và người trực. Khi nội dung nêu rõ triệu chứng, phạm vi, impact, bằng chứng, owner và bước tiếp theo; khi template xử lý đúng các trường chung và từng alert trong group; và khi thông báo được thử bởi người nhận thực tế, đội vận hành có thể giảm thời gian tìm hiểu và bắt đầu khôi phục dịch vụ nhanh hơn.
