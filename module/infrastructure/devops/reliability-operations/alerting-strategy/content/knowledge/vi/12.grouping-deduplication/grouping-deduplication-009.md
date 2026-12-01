# Quản lý thành viên mới, thành viên kết thúc và nhóm đang tồn tại

Alertmanager không chỉ gom các cảnh báo thành một thông báo đầu tiên. Trong suốt một incident, các alert instance có thể xuất hiện thêm, thay đổi trạng thái hoặc kết thúc ở những thời điểm khác nhau. Một nhóm có thể đã gửi thông báo nhưng vẫn tiếp tục nhận thành viên mới; một số thành viên có thể resolved trong khi những thành viên khác còn firing. Nếu không hiểu vòng đời này, đội trực dễ nhận quá nhiều thông báo, bỏ lỡ thông tin cập nhật hoặc tưởng rằng cả sự cố đã kết thúc khi chỉ một alert thành viên được phục hồi.

Trong `DEVOPS_ALERTING_STRATEGY`, grouping và deduplication cần giúp người nhận theo dõi một sự cố theo thời gian. Bài học này tập trung vào cách Alertmanager tạo và duy trì notification group, cách thành viên mới tham gia, cách thành viên resolved rời nhóm, cách xử lý nhóm đang tồn tại và cách kiểm thử các thay đổi trong vòng đời thông báo.

## 1. Phân biệt alert instance và notification group

**Alert instance** là một cảnh báo cụ thể được xác định bởi tên alert và tập label của nó. Ví dụ, `HighErrorRate` của service checkout tại region Singapore là một instance; cùng alert ở region khác có thể là instance khác vì label khác nhau.

**Notification group** là tập hợp các alert được Alertmanager gom lại theo route và các label trong `group_by`. Một group có thể chứa một hoặc nhiều alert instance, và thành viên của group có thể thay đổi trong khi incident diễn ra.

Ví dụ hai alert instance:

```text
HighErrorRate{
  service="checkout",
  region="ap-southeast-1",
  instance="checkout-01"
}

HighErrorRate{
  service="checkout",
  region="ap-southeast-1",
  instance="checkout-02"
}
```

Nếu route dùng:

```yaml
group_by: [alertname, service, region]
```

hai instance trên có thể nằm trong cùng một notification group vì chúng có chung `alertname`, `service` và `region`. Label `instance` vẫn phân biệt từng alert trong nhóm nhưng không tạo nhóm riêng.

Nếu thêm `instance` vào `group_by`, mỗi replica có thể tạo notification group riêng. Người trực sẽ nhận nhiều thông báo hơn dù các replica có thể cùng bị ảnh hưởng bởi một sự cố cấp dịch vụ.

## 2. Khóa nhóm và các label dùng để grouping

Alertmanager sử dụng route cùng các label được chọn trong `group_by` để xác định nhóm thông báo. Vì vậy, chọn label là quyết định về cách đội vận hành muốn nhìn một incident.

Ví dụ:

```yaml
route:
  receiver: operations-chat
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

Với cấu hình này, các alert có cùng tên, dịch vụ, môi trường và vùng được gom chung trong cùng route. Những label như `pod`, `instance`, `container` hoặc `endpoint` có thể khác nhau giữa các thành viên mà không làm tách nhóm.

Hãy chọn `group_by` theo phạm vi hành động:

- Giữ `service` nếu đội sở hữu dịch vụ chịu trách nhiệm xử lý chung.
- Giữ `region` nếu lỗi ở từng vùng cần điều tra hoặc định tuyến riêng.
- Giữ `environment` để không trộn production với staging.
- Giữ `alertname` nếu các loại cảnh báo khác nhau cần thông báo riêng.
- Chỉ giữ `cluster`, `route_group` hoặc `tenant_tier` khi các chiều đó thay đổi owner hoặc hành động.

Không đưa label biến động theo request, timestamp hoặc nội dung exception vào khóa nhóm. Nếu các label đó được dùng để xác định alert instance, mỗi giá trị mới có thể tạo một thành viên riêng và làm notification group phình to.

## 3. Vòng đời của một notification group

Một nhóm thường trải qua các giai đoạn sau:

1. **Chưa tồn tại:** chưa có alert firing nào khớp route và tập label grouping đó.
2. **Được tạo:** alert đầu tiên firing và được gửi tới Alertmanager; group bắt đầu chờ `group_wait` trước thông báo đầu tiên.
3. **Chờ gom thành viên:** các alert liên quan đến trong khoảng chờ có thể được thêm vào cùng group.
4. **Đã thông báo:** notification đầu tiên được gửi tới receiver.
5. **Đang hoạt động:** alert mới có thể tham gia, alert hiện tại có thể thay đổi annotation hoặc trạng thái, và thành viên có thể resolved.
6. **Cập nhật hoặc nhắc lại:** Alertmanager gửi notification khi group thay đổi theo `group_interval`, hoặc gửi nhắc lại theo `repeat_interval` nếu còn alert firing.
7. **Không còn thành viên firing:** tất cả alert trong group đã resolved hoặc hết hiệu lực. Nếu receiver hỗ trợ và bật gửi resolved, notification phục hồi có thể được gửi; group sau đó không còn hoạt động và có thể được dọn khỏi trạng thái đang theo dõi.

Đây là mô hình vận hành để hiểu notification, không phải cam kết rằng mọi receiver đều hiển thị mọi chuyển đổi giống nhau. Thời điểm gửi còn phụ thuộc chu kỳ đánh giá rule, cập nhật alert, cấu hình receiver và khả năng giao nhận của kênh.

## 4. Thành viên mới tham gia group đang chờ

Khi alert đầu tiên firing, Alertmanager bắt đầu `group_wait`. Nếu một alert khác có cùng route và cùng các giá trị label grouping xuất hiện trong khoảng này, alert đó được thêm vào group trước khi notification đầu tiên được gửi.

Ví dụ timeline:

| Thời điểm | Sự kiện | Kết quả |
|---|---|---|
| 10:00:00 | `HighErrorRate` của pod A firing | Tạo group và bắt đầu `group_wait: 30s` |
| 10:00:12 | Cùng alert ở pod B firing, cùng service/region | Pod B tham gia group đang chờ |
| 10:00:30 | Hết `group_wait` | Notification đầu tiên có thể tóm tắt cả pod A và pod B |

Việc gom thành viên trong khoảng chờ giúp tránh gửi một thông báo cho pod A rồi ngay sau đó gửi thông báo khác cho pod B dù cả hai thuộc cùng một sự cố.

Nếu thành viên mới đến sau khi notification đầu tiên đã được gửi, group không quay lại trạng thái chờ ban đầu. Alert mới được thêm vào group đang tồn tại và thay đổi này thường được gửi trong lần cập nhật tiếp theo theo `group_interval`.

## 5. Thành viên mới tham gia group đã được thông báo

Giả sử group checkout/production/ap-southeast-1 đã gửi notification lúc 10:00. Đến 10:03, một alert mới của pod C có cùng các label grouping bắt đầu firing.

Alertmanager xem đây là thay đổi của group hiện tại. Notification cập nhật được gửi theo lịch `group_interval`, thay vì tạo một group mới chỉ vì `instance` khác nhau. Template nên hiển thị cả số thành viên firing và danh sách thành viên mới hoặc thành viên liên quan để người trực biết phạm vi đang mở rộng.

Ví dụ nội dung cập nhật:

```text
[UPDATE] Checkout error rate — ap-southeast-1

Nhóm cảnh báo vẫn đang hoạt động.
Firing: 3 instance (trước đó: 2)
Thành viên mới: checkout-03
Tác động: HTTP 5xx 7,8% trong 5 phút
Hành động: tiếp tục điều tra dependency payment gateway.
Runbook: /runbooks/checkout/high-error-rate
```

Alertmanager không tự biết pod nào là “mới” theo ngữ nghĩa của incident nếu template không lưu hoặc tính được sự khác biệt. Ví dụ trên minh họa nội dung mong muốn; để xác định chính xác thành viên mới, hệ thống chat hoặc incident management có thể cần so sánh notification hiện tại với trạng thái đã nhận trước đó. Tối thiểu, template có thể liệt kê toàn bộ alert đang firing và số lượng thành viên hiện tại.

## 6. Thành viên resolved khi group vẫn còn firing

Các alert thành viên không nhất thiết kết thúc cùng lúc. Nếu pod A đã phục hồi nhưng pod B vẫn lỗi, group vẫn còn hoạt động vì vẫn có thành viên firing.

Ví dụ:

| Thời điểm | Pod A | Pod B | Trạng thái group |
|---|---|---|---|
| 10:00 | Firing | Firing | Đang hoạt động, 2 firing |
| 10:08 | Resolved | Firing | Đang hoạt động, 1 firing và 1 resolved trong cập nhật nếu được gửi |
| 10:15 | Resolved | Resolved | Không còn thành viên firing |

Notification cập nhật giữa chừng có thể thông báo pod A đã phục hồi trong khi pod B vẫn cần xử lý. Đừng diễn đạt thành “dịch vụ đã phục hồi” khi chỉ một thành viên hoặc một replica resolved.

Template có thể hiển thị số lượng và trạng thái riêng:

```gotemplate
Firing: {{ len .Alerts.Firing }}
Resolved: {{ len .Alerts.Resolved }}
{{ range .Alerts.Firing }}
- Đang lỗi: {{ .Labels.instance }} — {{ .Annotations.summary }}
{{ end }}
{{ range .Alerts.Resolved }}
- Đã phục hồi: {{ .Labels.instance }} — {{ .Annotations.summary }}
{{ end }}
```

Các trường `.Alerts.Firing` và `.Alerts.Resolved` phản ánh nội dung notification group tại lần gửi. Không nên coi danh sách resolved trong một notification là lịch sử đầy đủ của mọi thành viên từng thuộc group; notification log và hệ thống incident là nơi phù hợp hơn để lưu lịch sử dài hạn.

## 7. Khi tất cả thành viên đã resolved

Khi mọi alert trong group đều resolved, group không còn thành viên firing. Alertmanager có thể gửi notification resolved nếu receiver tương ứng được cấu hình hỗ trợ và bật `send_resolved`.

Ví dụ receiver webhook:

```yaml
receivers:
  - name: operations-webhook
    webhook_configs:
      - url: "https://notify.example/alertmanager"
        send_resolved: true
```

`send_resolved` là cấu hình theo từng integration. Cần xác nhận receiver thực tế hỗ trợ trường này và hành vi mặc định của phiên bản đang chạy. Nếu không bật hoặc integration không hỗ trợ resolved, người nhận có thể không nhận được thông báo phục hồi dù trạng thái alert đã kết thúc ở Alertmanager.

Khi gửi resolved, nội dung nên nêu rõ:

- Group hoặc incident nào đã phục hồi.
- Những alert thành viên nào đã resolved nếu receiver cung cấp dữ liệu đó.
- Thời điểm phục hồi hoặc thời điểm resolved được ghi nhận.
- Có còn thành viên firing hay không.
- Ticket hoặc incident có còn việc hậu kiểm hay không.

Resolved alert không tự động đồng nghĩa incident đã đóng. Người điều phối có thể vẫn cần xác nhận SLI ổn định, kiểm tra dữ liệu đã phục hồi và tạo ticket sửa nguyên nhân gốc.

## 8. `group_wait`, `group_interval` và `repeat_interval` trong vòng đời

Ba bộ đếm thời gian điều khiển các giai đoạn khác nhau:

| Cấu hình | Bắt đầu áp dụng khi | Tác dụng |
|---|---|---|
| `group_wait` | Group mới được tạo | Chờ thành viên liên quan xuất hiện trước notification đầu tiên |
| `group_interval` | Group đã gửi notification và có thay đổi cần thông báo | Điều tiết thời điểm gửi cập nhật cho group đang tồn tại |
| `repeat_interval` | Group đã được thông báo nhưng vẫn còn alert firing | Gửi nhắc lại nếu group vẫn chưa được giải quyết |

Ví dụ:

```yaml
route:
  receiver: operations-chat
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

Với cấu hình này, group mới chờ 30 giây trước thông báo đầu tiên. Sau đó, nếu thành viên mới tham gia hoặc thành viên thay đổi trạng thái, cập nhật được điều tiết theo chu kỳ 5 phút. Nếu group vẫn firing mà không có thay đổi cần gửi, notification được nhắc lại theo chu kỳ 4 giờ.

`repeat_interval` thường được làm tròn theo các lần xử lý group interval; vì vậy thời điểm gửi thực tế có thể muộn hơn một chút so với giá trị cấu hình. Ngoài ra, tăng `group_wait` không thay thế `for` trong Prometheus: `for` quyết định alert cần duy trì bao lâu trước khi firing, còn `group_wait` bắt đầu sau khi Alertmanager nhận alert.

## 9. Deduplication và grouping không phải một việc

Hai cơ chế có liên quan nhưng khác nhau:

- **Deduplication:** hạn chế gửi lại cùng một trạng thái notification khi không có thay đổi cần thông báo, dựa trên danh tính alert/group và notification log.
- **Grouping:** gom nhiều alert instance có chung route và group labels vào cùng notification.

Grouping không xóa alert instance và không hợp nhất dữ liệu metric. Deduplication không tự gom các alert khác nhau thành một group. Nếu cùng một sự cố tạo ra alert với label khác nhau ngoài ý muốn, Alertmanager có thể vẫn xem chúng là những thành viên riêng.

Ví dụ `request_id` hoặc timestamp nằm trong alert labels làm fingerprint thay đổi theo từng request. Khi đó, nhiều alert gần như giống nhau có thể không được deduplicate như mong đợi và notification group có thể chứa quá nhiều thành viên. Hãy giữ alert labels ổn định, chỉ dùng label cần cho phạm vi, severity và routing.

Alertmanager notification log giúp quản lý việc gửi lại notification; cấu hình HA và trạng thái notification cần được triển khai theo hướng dẫn phiên bản đang dùng. Không coi grouping/deduplication là giải pháp cho cardinality cao trong Prometheus.

## 10. Khi nào một alert tạo group mới?

Một alert có thể tạo group mới nếu nó đi qua route khác hoặc có giá trị khác ở một trong các label được chọn trong `group_by`. Ví dụ:

- `service` khác nhau: thường cần group riêng vì owner khác nhau.
- `region` khác nhau: cần group riêng nếu hành động theo vùng độc lập.
- `environment` khác nhau: production và staging không nên bị trộn.
- `alertname` khác nhau: loại sự cố khác nhau có thể cần nội dung hoặc quy trình riêng.
- Route thay đổi: receiver hoặc nhánh route khác có thể làm alert đi vào group khác.

Thay đổi `group_by` có thể làm các group đang tồn tại bị tách hoặc gộp theo cấu hình mới. Trước khi triển khai, hãy dự đoán số notification group và người nhận sẽ thay đổi thế nào. Thử trên staging hoặc một route giới hạn để kiểm tra hành vi.

Đừng bỏ một label khỏi `group_by` chỉ để giảm số thông báo nếu label đó phân biệt owner hoặc hành động. Nếu gom nhiều vùng vào một group, template cần nêu rõ từng vùng và trạng thái của chúng.

## 11. Inhibition và silence tác động thế nào tới group

Inhibition và silence điều khiển việc gửi notification, không xóa thành viên khỏi trạng thái alert chỉ vì thông báo bị chặn.

- **Inhibition:** ngăn thông báo của alert phụ khi alert nguồn thỏa điều kiện và các nhãn liên quan khớp. Alert phụ vẫn tồn tại và có thể tiếp tục firing.
- **Silence:** tạm ngừng thông báo cho các alert khớp matcher trong khoảng thời gian xác định. Alert vẫn có trạng thái và có thể được xem trong giao diện.
- **Resolved:** alert thực sự kết thúc theo trạng thái được gửi tới Alertmanager; đây là thay đổi vòng đời của thành viên.

Ví dụ, một alert mất kết nối region có thể inhibition các alert service-level trong cùng region để tránh gửi hàng loạt cảnh báo phụ. Nếu alert nguồn được resolved, các alert phụ còn firing có thể lại được thông báo theo quy tắc. Vì vậy, không được xem việc notification bị inhibition là bằng chứng rằng thành viên đã resolved.

Silence cần có owner, lý do và thời hạn. Khi hết silence, alert vẫn firing có thể được thông báo lại theo trạng thái và lịch notification. Hãy kiểm thử tình huống silence hết hạn trong lúc group vẫn đang hoạt động.

## 12. Template phản ánh đúng trạng thái của group

Một template nên hiển thị dữ liệu chung ở đầu, sau đó liệt kê các thành viên firing và resolved. Ví dụ:

```gotemplate
{{ define "ops.group.lifecycle" -}}
{{ if eq .Status "firing" }}[FIRING]{{ else }}[RESOLVED]{{ end }}
{{ .CommonLabels.alertname }}

Dịch vụ: {{ .CommonLabels.service }}
Môi trường: {{ .CommonLabels.environment }}
Vùng: {{ .CommonLabels.region }}

Thành viên đang firing: {{ len .Alerts.Firing }}
{{ range .Alerts.Firing }}
- {{ .Labels.instance }}: {{ .Annotations.summary }}
{{ end }}

Thành viên đã resolved: {{ len .Alerts.Resolved }}
{{ range .Alerts.Resolved }}
- {{ .Labels.instance }}: {{ .Annotations.summary }}
{{ end }}

{{ if .CommonAnnotations.runbook }}
Runbook: {{ .CommonAnnotations.runbook }}
{{ end }}
{{ end }}
```

Ví dụ giả định group có chung `alertname`, `service`, `environment` và `region`. Nếu một trong các label đó không phải giá trị chung, `.CommonLabels` có thể không chứa nó; template cần duyệt từng alert để hiển thị đúng giá trị. Tương tự, annotation chỉ là common khi tất cả alert trong group có cùng nội dung. Không truy cập `.CommonAnnotations.runbook` mà không kiểm tra tính sẵn có nếu receiver có thể nhận group với nhiều runbook khác nhau.

Với group lớn, tránh in hàng trăm dòng. Hiển thị số lượng, một số thành viên tiêu biểu và link tới giao diện chi tiết. Đảm bảo nội dung vẫn dễ đọc trên điện thoại.

## 13. Ví dụ cấu hình đầy đủ cho vòng đời group

Ví dụ sau gom alert theo service, environment và region; tách page và warning tới receiver khác nhau; bật resolved notification cho webhook:

```yaml
route:
  receiver: operations-chat
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: oncall-webhook
      group_wait: 10s
      repeat_interval: 30m
    - matchers:
        - severity="warning"
      receiver: operations-chat

receivers:
  - name: operations-chat
    webhook_configs:
      - url: "https://notify.example/operations"
        send_resolved: true

  - name: oncall-webhook
    webhook_configs:
      - url: "https://notify.example/oncall"
        send_resolved: true
```

URL trong ví dụ là địa chỉ minh họa. Production cần cấu hình endpoint, xác thực, retry, timeout và bảo vệ secret theo môi trường. Cấu hình receiver thực tế cần được kiểm tra theo phiên bản Alertmanager.

Với cấu hình này, các alert cùng `alertname`, `service`, `environment` và `region` trên một route có thể tham gia cùng group. Page dùng thời gian chờ ban đầu ngắn hơn warning để giảm độ trễ thông báo; các thành viên mới trong group đang tồn tại được cập nhật theo `group_interval` của route tương ứng. Notification resolved được gửi nếu integration nhận và hỗ trợ loại thông báo đó.

## 14. Các tình huống cần kiểm thử

Hãy kiểm thử vòng đời group bằng dữ liệu alert giả lập hoặc môi trường staging:

1. **Một thành viên:** alert đầu tiên firing tạo group và gửi notification sau `group_wait`.
2. **Nhiều thành viên trong group_wait:** alert thứ hai đến trước khi hết thời gian chờ; notification đầu tiên bao gồm cả hai.
3. **Thành viên mới sau notification đầu tiên:** alert mới có cùng group labels; group cập nhật theo `group_interval`, không tạo group độc lập ngoài ý muốn.
4. **Khác vùng:** alert ở region khác tạo group riêng khi `region` nằm trong `group_by`.
5. **Một thành viên resolved:** group còn thành viên firing; nội dung cập nhật không tuyên bố toàn dịch vụ đã phục hồi.
6. **Tất cả thành viên resolved:** receiver bật `send_resolved` nhận thông báo kết thúc; trạng thái incident được cập nhật theo quy trình.
7. **Receiver không gửi resolved:** xác nhận người vận hành vẫn có cách quan sát trạng thái kết thúc trong giao diện hoặc hệ thống incident.
8. **Thành viên mới trong group đang hoạt động:** kiểm tra template thể hiện số lượng và trạng thái hiện tại.
9. **Repeat notification:** group còn firing nhưng không thay đổi; nhắc lại theo `repeat_interval`.
10. **Silence hết hạn:** alert còn firing được xử lý lại theo chính sách notification.
11. **Inhibition được gỡ:** alert phụ còn firing có thể được gửi; không nhầm với trạng thái resolved.
12. **Thay đổi group_by hoặc route:** kiểm tra group bị tách/gộp và receiver mới nhận đúng alert.
13. **Alert labels biến động:** xác nhận request ID/timestamp không tạo nhiều fingerprint và group không phình to.
14. **HA Alertmanager:** xác minh các replica gửi notification theo cấu hình cluster mà không tạo thông báo trùng ngoài ý muốn.

Trong kiểm thử, ghi lại timeline gồm thời điểm alert firing/resolved, thời điểm group được tạo, notification đầu tiên, các lần cập nhật, repeat và notification resolved. So sánh thời gian thực tế với cấu hình để phát hiện chậm trễ hoặc gửi trùng.

## 15. Những lỗi thường gặp

- **Đưa `instance` vào `group_by` quá sớm:** mỗi replica tạo một notification riêng dù cùng sự cố cấp service.
- **Bỏ `region` khi owner xử lý theo vùng:** nhiều vùng bị gom chung khiến phạm vi không rõ.
- **Nghĩ rằng alert mới luôn tạo notification ngay:** thành viên mới trong group đã thông báo thường chờ tới lần cập nhật theo `group_interval`.
- **Coi một thành viên resolved là cả group resolved:** các thành viên khác có thể vẫn firing.
- **Không bật `send_resolved`:** người nhận không thấy thông báo phục hồi qua receiver dù trạng thái alert đã kết thúc.
- **Dùng `.CommonLabels` cho giá trị không chung:** template hiển thị rỗng hoặc sai ngữ cảnh khi group chứa nhiều giá trị.
- **Nhầm inhibition với resolved:** notification bị chặn không có nghĩa alert đã kết thúc.
- **Dùng grouping để sửa cardinality:** group chỉ gom notification, không xóa series hoặc alert instance nguồn.
- **Không kiểm tra thay đổi route/group_by:** thay đổi cấu hình có thể làm group tách hoặc gộp và tạo notification mới.
- **Không lưu lịch sử incident:** notification chỉ là cập nhật tức thời; cần hệ thống incident/ticket để giữ timeline và quyết định lâu dài.

## 16. Danh sách kiểm tra trước khi phát hành

Với mỗi route và notification group, hãy xác nhận:

- Alert instance được nhận diện bằng tập label ổn định và có ý nghĩa không?
- `group_by` phản ánh đúng phạm vi owner và hành động không?
- Alert mới trong thời gian `group_wait` có được gom vào notification đầu tiên không?
- Alert mới sau notification đầu tiên có được cập nhật theo `group_interval` không?
- Thành viên resolved có được thể hiện riêng khi group còn firing không?
- Khi mọi thành viên resolved, receiver có gửi và xử lý thông báo kết thúc không?
- `send_resolved` được cấu hình đúng cho từng integration không?
- `repeat_interval` có phù hợp với mức độ và quy trình acknowledgement không?
- Grouping, deduplication, inhibition và silence được phân biệt rõ không?
- Template xử lý đúng `.CommonLabels`, `.CommonAnnotations`, `.Alerts.Firing` và `.Alerts.Resolved` không?
- Thay đổi route hoặc `group_by` đã được kiểm thử về số group và người nhận chưa?
- Timeline notification đã được đối chiếu với hành vi thực tế trên receiver chưa?

Quản lý thành viên mới, thành viên kết thúc và nhóm đang tồn tại giúp thông báo phản ánh đúng diễn biến của một sự cố. Khi group identity ổn định, thành viên mới được cập nhật có kiểm soát, thành viên resolved được thể hiện đúng và receiver gửi trạng thái kết thúc rõ ràng, đội trực có thể theo dõi incident qua nhiều lần thay đổi mà không bị ngập trong những thông báo rời rạc hoặc hiểu nhầm rằng dịch vụ đã phục hồi hoàn toàn.
