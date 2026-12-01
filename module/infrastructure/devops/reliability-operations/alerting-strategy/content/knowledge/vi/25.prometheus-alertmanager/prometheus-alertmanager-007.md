# Cấu hình gom nhóm, khoảng cập nhật và khoảng nhắc lại

Trong Prometheus Alertmanager, một cảnh báo có thể xuất hiện thành nhiều alert instance cùng lúc. Nếu gửi riêng từng instance, người trực dễ nhận hàng chục thông báo cho cùng một sự cố. Alertmanager giải quyết vấn đề này bằng grouping và các khoảng thời gian điều khiển lúc gửi thông báo: `group_wait`, `group_interval` và `repeat_interval`. Cấu hình đúng giúp gom những tín hiệu cần xử lý cùng nhau, cập nhật khi phạm vi sự cố thay đổi và nhắc lại khi sự cố vẫn chưa được giải quyết.

Bài học này giải thích cách chọn khóa nhóm, phân biệt ba khoảng thời gian, cấu hình theo route, dự đoán thời điểm gửi, kiểm thử hành vi và điều chỉnh dựa trên mức độ ảnh hưởng tới người dùng cùng năng lực của đội trực.

## 1. Alert group là gì?

Prometheus gửi alert instance tới Alertmanager với các labels như `alertname`, `service`, `environment`, `severity`, `region` và `team`. Alertmanager áp dụng route để xác định receiver và grouping policy. Những alert được định tuyến qua cùng nhánh xử lý và có cùng giá trị ở các label trong `group_by` có thể được gom vào một alert group.

Ví dụ, 30 instance của `HighErrorRate` trên 30 pod thuộc cùng `checkout-api`, `prod` và `ap-southeast-1` có thể tạo một thông báo tổng hợp. Người trực thấy một nhóm sự cố cùng các instance liên quan, thay vì 30 page giống nhau.

Grouping chỉ gom thông báo; nó không hợp nhất trạng thái của các alert rule, không thay đổi điều kiện Prometheus và không làm một alert hết firing. Mỗi alert instance vẫn giữ labels, annotations, thời điểm bắt đầu và trạng thái riêng.

## 2. Chọn khóa nhóm (`group_by`)

`group_by` là danh sách label dùng để xác định ranh giới của một nhóm. Các alert có cùng giá trị ở những label này được xem xét gom chung trong cùng route. Chọn label theo đơn vị mà một người hoặc một đội có thể điều tra và xử lý cùng nhau.

Một lựa chọn phổ biến:

```yaml
group_by: [alertname, service, environment, team, region]
```

Các label này giữ riêng loại điều kiện, dịch vụ, môi trường, đội sở hữu và vùng ảnh hưởng. Tuy nhiên, không có một danh sách phù hợp cho mọi hệ thống:

- **`alertname`:** giữ các loại sự cố khác nhau tách biệt nếu chúng cần hướng dẫn hoặc hành động khác nhau. Bỏ label này có thể gom nhiều loại alert vào một thông báo.
- **`service`:** tránh trộn sự cố của các dịch vụ không liên quan.
- **`environment`:** giữ cảnh báo production tách khỏi staging hoặc development.
- **`team`:** hữu ích khi đội sở hữu khác nhau; phải dùng giá trị chuẩn hóa và được route nhất quán.
- **`region`:** cần thiết khi một vùng có thể lỗi độc lập hoặc cần failover riêng.
- **`cluster`, `namespace`, `route` hoặc `component`:** chỉ thêm khi đội trực thực sự xử lý theo chiều đó và giá trị có cardinality được kiểm soát.

Không nên thêm mọi label vào `group_by`. Nếu nhóm theo `pod`, `instance`, `container_id` hoặc một chiều biến động liên tục, mỗi alert có thể trở thành một group riêng và grouping mất tác dụng. Ngược lại, nếu chỉ nhóm theo `service`, các sự cố ở hai region hoặc hai luồng nghiệp vụ có thể bị gộp dù cần hành động độc lập.

Nếu severity khác nhau dẫn đến mức ưu tiên, người nhận hoặc cách xử lý khác nhau, hãy đảm bảo route tách chúng hoặc đưa `severity` vào khóa nhóm phù hợp. Cần xem cả route tree và grouping key; chỉ nhìn `group_by` là chưa đủ để dự đoán receiver cuối cùng.

### Trường hợp đặc biệt `...`

Trong Alertmanager, cấu hình `group_by: ['...']` yêu cầu nhóm theo tất cả labels. Vì các alert instance thường khác nhau ít nhất ở một label, cách này gần như vô hiệu hóa việc gom nhóm và dễ tạo nhiều thông báo. Chỉ dùng khi có chủ đích gửi riêng từng alert instance; thông thường nên liệt kê một số label có ý nghĩa.

## 3. Phân biệt ba khoảng thời gian

Ba tham số có nhiệm vụ khác nhau:

| Tham số | Điều khiển | Khi nào ảnh hưởng? |
|---|---|---|
| `group_wait` | Thời gian đợi trước thông báo đầu tiên của một group mới | Khi group vừa được tạo |
| `group_interval` | Thời gian chờ trước khi gửi cập nhật cho group đã được thông báo | Khi group có alert mới hoặc thay đổi cần gửi |
| `repeat_interval` | Thời gian chờ trước khi nhắc lại một thông báo đã gửi thành công nếu alert vẫn firing | Khi group không có thay đổi mới nhưng vẫn còn alert chưa resolve |

### `group_wait`: gom các alert xuất hiện gần nhau

Khi group mới xuất hiện, Alertmanager đợi `group_wait` rồi gửi thông báo đầu tiên. Khoảng đợi này cho các alert liên quan có thời gian tới và được gom vào cùng thông báo. Nó cũng giúp tránh page ngay lập tức khi một sự cố ngắn tự hồi phục.

Nếu tất cả alert trong group resolve trước khi hết `group_wait`, Alertmanager có thể không gửi thông báo firing ban đầu cho group đó. Vì vậy, `group_wait` quá dài có thể làm chậm phát hiện đối với sự cố critical; quá ngắn có thể tạo nhiều thông báo nhỏ khi một đợt lỗi vừa bắt đầu.

### `group_interval`: cập nhật group đã được gửi

Sau thông báo đầu tiên, nếu có alert mới gia nhập group hoặc trạng thái group thay đổi cần thông báo, `group_interval` quyết định thời gian chờ trước khi gửi cập nhật tiếp theo. Khoảng này giúp gộp các thay đổi xảy ra gần nhau thành một lần gửi.

`group_interval` cũng là nhịp Alertmanager kiểm tra việc gửi lại theo `repeat_interval`. Vì thế, khoảng nhắc lại thực tế được căn theo các lần xử lý group; chọn `group_interval` lớn có thể làm cập nhật mới và nhắc lại đến muộn hơn dự kiến.

### `repeat_interval`: nhắc lại khi sự cố còn tồn tại

`repeat_interval` là thời gian chờ trước khi gửi lại thông báo cho alert vẫn firing sau khi thông báo trước đã gửi thành công. Nó phục vụ việc nhắc người trực rằng sự cố chưa được giải quyết, không phải thời gian đánh giá alert rule.

Repeat được xét theo các lần xử lý group ở `group_interval`; do đó thời điểm gửi thực tế có thể được làm tròn tới nhịp group kế tiếp. Nên chọn `repeat_interval` là bội số dễ hiểu của `group_interval` để dự đoán lịch nhắc lại. Nếu `repeat_interval` dài hơn thời gian lưu trữ dữ liệu của Alertmanager, nó có thể bị giới hạn bởi thời gian lưu trữ đó; cần kiểm tra cấu hình retention của môi trường.

## 4. Minh họa timeline

Giả sử route dùng:

```yaml
group_wait: 30s
group_interval: 5m
repeat_interval: 1h
```

Diễn biến minh họa:

```text
00:00  Alert A firing; group mới được tạo
00:10  Alert B cùng group xuất hiện
00:30  Gửi thông báo đầu tiên gồm A và B
02:00  Alert C cùng group xuất hiện
05:30  Có thể gửi cập nhật gồm A, B và C
06:00  Alert B resolve; group còn A và C
10:30  Có thể gửi cập nhật về trạng thái group đã thay đổi
~1h sau lần gửi thành công gần nhất
       Nếu group vẫn có alert firing và không có cập nhật mới, gửi reminder
```

Timeline chỉ minh họa nguyên tắc. Thời điểm cụ thể phụ thuộc thời điểm Alertmanager nhận alert, route áp dụng, trạng thái gửi thành công, thời điểm xử lý group và việc alert có resolve hay thay đổi trong lúc chờ. Hãy kiểm chứng bằng test và log notification của phiên bản đang triển khai.

## 5. Cấu hình ở route gốc và route con

Ba tham số thường được đặt trong route tree. Route con kế thừa cấu hình từ route cha nếu không ghi đè. Điều này cho phép đặt mặc định chung rồi điều chỉnh riêng cho critical, warning hoặc nhóm dịch vụ có yêu cầu khác nhau.

Ví dụ:

```yaml
route:
  receiver: default-team
  group_by: [alertname, service, environment, team, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="critical"
        - environment="prod"
      receiver: production-pager
      group_wait: 10s
      group_interval: 1m
      repeat_interval: 30m

    - matchers:
        - severity="warning"
      receiver: team-chat
      group_wait: 1m
      group_interval: 10m
      repeat_interval: 6h

receivers:
  - name: default-team
    webhook_configs:
      - url: "https://notify.example.invalid/default"
  - name: production-pager
    webhook_configs:
      - url: "https://notify.example.invalid/pager"
  - name: team-chat
    webhook_configs:
      - url: "https://notify.example.invalid/chat"
```

URL `.invalid` chỉ là placeholder minh họa, không dùng trong production. Cần thay bằng endpoint thực và cấu hình xác thực, TLS, timeout, retry cùng secret management theo chính sách của tổ chức. Ví dụ cũng giả định các receiver đã được định nghĩa và route tree được kiểm tra bằng phiên bản Alertmanager đang chạy.

Trong ví dụ, critical production có `group_wait` ngắn để giảm độ trễ page và `repeat_interval` ngắn hơn để nhắc sớm. Warning được gom lâu hơn và nhắc thưa hơn để giảm nhiễu. Các con số chỉ là điểm khởi đầu; hãy hiệu chỉnh theo SLO, tốc độ xử lý của đội trực và hậu quả khi bỏ lỡ thông báo.

## 6. Chọn giá trị dựa trên mức độ ảnh hưởng

Không nên sao chép một bộ thời gian cho mọi alert. Hãy cân nhắc:

- **Độ khẩn cấp:** sự cố có làm người dùng mất khả năng thực hiện nghiệp vụ trọng yếu không?
- **Tốc độ lan rộng:** một lỗi có thể lan ra nhiều instance hoặc region trong vài giây không?
- **Khả năng tự hồi phục:** có nhiều lỗi ngắn, transient hoặc deploy rollout tạo alert tạm thời không?
- **Thời gian điều tra:** đội trực cần bao lâu để xác định và thực hiện hành động?
- **Độ bền của sự cố:** nếu alert còn firing sau một giờ, người trực có cần được nhắc lại không?
- **Khả năng nhận thông báo:** đội có nhiều ca trực, nhiều múi giờ hoặc nhiều phương thức paging không?

Một số điểm khởi đầu để thảo luận:

| Loại cảnh báo | `group_wait` | `group_interval` | `repeat_interval` |
|---|---:|---:|---:|
| Critical production cần phản ứng nhanh | 5–15 giây | 1–2 phút | 15–30 phút |
| Warning production cần gom nhiễu | 30–60 giây | 5–10 phút | 2–6 giờ |
| Thông tin hoặc cảnh báo không page | 1–2 phút | 10–15 phút | 6–24 giờ hoặc theo policy |

Đây không phải giá trị chuẩn bắt buộc. Một hệ thống có sự cố ngắn nhưng ảnh hưởng lớn cần `group_wait` thấp; một cảnh báo capacity có xu hướng tăng chậm có thể chấp nhận khoảng đợi dài hơn. Repeat quá dày gây fatigue; repeat quá thưa khiến sự cố kéo dài bị quên. Nếu đội trực đã acknowledge và đang xử lý, có thể dùng inhibition, silence có thời hạn hoặc policy cập nhật riêng để giảm nhắc lại mà vẫn giữ cảnh báo firing và trạng thái sự cố.

## 7. Thiết kế grouping theo hành động

Chọn group key theo câu hỏi: “Nếu các alert này cùng xuất hiện, người trực có thể điều tra và xử lý chúng như một công việc không?”

Ví dụ:

| Khóa nhóm | Hành vi | Khi phù hợp | Rủi ro |
|---|---|---|---|
| `[alertname, service, environment, region]` | Gom instance cùng loại alert trong một service và vùng | Sự cố theo vùng, cùng đội xử lý | Cần thêm team nếu owner khác nhau |
| `[alertname, service, environment, team]` | Gom theo dịch vụ và đội, có thể gộp nhiều vùng | Đội xử lý tập trung và hành động giống nhau ở nhiều vùng | Che khuất vùng riêng lẻ nếu không hiển thị labels trong nội dung |
| `[service, environment]` | Gom nhiều loại alert của cùng service | Chỉ khi cùng một incident và cùng quy trình xử lý | Trộn cảnh báo khác nguyên nhân hoặc mức độ |
| `[...]` | Hầu như mỗi tổ hợp labels là một group riêng | Trường hợp cần thông báo riêng từng instance | Nhiều thông báo, mất lợi ích grouping |

Đừng group theo một chiều chỉ vì dashboard đang dùng chiều đó. Dashboard có thể cần nhiều phân đoạn hơn; alert group cần cân bằng giữa ngữ cảnh và khả năng hành động.

Template notification nên hiển thị `.GroupLabels` để nêu lý do các alert được gom chung, `.CommonLabels` cho labels chung và danh sách `.Alerts` để người trực xem các instance cụ thể. Nếu group key không chứa `region`, template vẫn nên hiển thị region riêng của từng alert khi có nhiều vùng trong cùng group.

## 8. Quan hệ với inhibition, silence và trạng thái alert

Grouping, inhibition và silence giải quyết những vấn đề khác nhau:

- **Grouping:** gom các alert liên quan thành một thông báo.
- **Inhibition:** tạm ức chế thông báo của alert con khi alert nguồn có cùng nguyên nhân và phạm vi đã firing.
- **Silence:** tạm ngừng thông báo cho các alert khớp matcher trong một khoảng thời gian có lý do và người chịu trách nhiệm.

Không dùng `repeat_interval` để thay thế inhibition hoặc silence. Nếu alert cha cho biết cả region đang mất kết nối, inhibition có thể giảm page con trùng lặp. Nếu có bảo trì theo lịch, silence có thời hạn và lý do rõ ràng phù hợp hơn. Alert vẫn có thể firing trong lúc bị inhibit hoặc silence; các cơ chế này điều khiển notification.

Cũng không nên kéo dài `group_wait` hoặc `group_interval` quá mức chỉ để che tiếng ồn. Hãy xử lý nguyên nhân tạo alert quá nhiều, sửa nhãn hoặc điều kiện, và thiết kế grouping theo sự cố.

## 9. Kiểm thử cấu hình và hành vi

Trước khi triển khai, kiểm tra cả cấu hình lẫn diễn biến notification:

1. **Kiểm tra cú pháp:** chạy `amtool check-config` với cấu hình Alertmanager; xác nhận route, receiver và thời lượng hợp lệ.
2. **Kiểm tra kế thừa:** xác minh route con kế thừa hay ghi đè đúng các tham số mong muốn.
3. **Kiểm tra group mới:** tạo nhiều alert cùng group trong `group_wait`; xác nhận thông báo đầu tiên gom chúng.
4. **Kiểm tra resolve sớm:** làm alert resolve trước khi hết `group_wait`; xác nhận hành vi phù hợp với policy.
5. **Kiểm tra alert mới:** thêm alert vào group đã gửi; xác nhận cập nhật được phát theo `group_interval`.
6. **Kiểm tra reminder:** giữ alert firing mà không có thay đổi; đo thời điểm gửi lại so với `repeat_interval` và nhịp group.
7. **Kiểm tra group tách biệt:** thay đổi một label trong `group_by`; xác nhận tạo group riêng khi cần.
8. **Kiểm tra route khác receiver:** xác nhận critical và warning tới đúng kênh, có thời gian chờ riêng.
9. **Kiểm tra provider chậm hoặc lỗi:** xác nhận retry, timeout và trạng thái gửi không làm mất alert hoặc tạo spam.
10. **Kiểm tra sau resolve:** xác nhận notification resolve được gửi theo cấu hình và reminder dừng khi group không còn alert firing.

Prometheus rule test (`promtool test rules`) kiểm tra điều kiện firing/resolved của rule; nó không thay thế kiểm thử grouping và notification trong Alertmanager. Nên dùng môi trường staging hoặc receiver thử nghiệm để quan sát timestamp, group labels, notification log và kết quả tới thiết bị nhận.

### Bảng kiểm tra tình huống

| Tình huống | Kỳ vọng |
|---|---|
| Nhiều instance cùng dịch vụ, vùng, alertname | Một thông báo group có nhiều alert |
| Một alert ở region khác | Group riêng nếu `region` nằm trong `group_by` |
| Alert mới vào group đã thông báo | Cập nhật theo `group_interval` |
| Alert vẫn firing, không có thay đổi | Reminder theo `repeat_interval` và nhịp group |
| Alert resolve trước thông báo đầu | Có thể không gửi firing notification cho group đó |
| Child route ghi đè thời gian | Dùng giá trị child route cho nhánh tương ứng |

## 10. Theo dõi chất lượng grouping và nhắc lại

Sau triển khai, theo dõi:

- Số lượng notification trên mỗi incident và mỗi service.
- Tỷ lệ alert được gom vào group so với alert instance riêng.
- Độ trễ từ lúc alert firing tới notification đầu tiên.
- Độ trễ từ lúc group thay đổi tới notification cập nhật.
- Số lần reminder trước khi incident được acknowledge hoặc resolve.
- Tỷ lệ thông báo trùng, thông báo bị bỏ lỡ và escalation do không acknowledge.
- Phản hồi của người trực về việc group có gom đúng nguyên nhân và phạm vi hay không.

Nếu notification count giảm nhưng người trực bỏ lỡ các sự cố độc lập, grouping đang quá rộng. Nếu số thông báo gần bằng số alert instance, grouping có thể quá hẹp hoặc label có cardinality cao. Nếu reminder nhiều nhưng không thúc đẩy hành động, xem lại repeat interval, escalation policy và quy trình acknowledge.

## 11. Các lỗi cấu hình thường gặp

- **Nhầm ba tham số:** dùng `group_wait` để trì hoãn mọi cập nhật hoặc dùng `repeat_interval` để kiểm soát thời gian đánh giá rule.
- **`group_wait` quá dài:** page critical đến chậm hoặc sự cố tự hồi phục trước khi có thông báo đầu tiên.
- **`group_interval` quá dài:** alert mới hoặc thay đổi quan trọng trong group không được gửi kịp.
- **`repeat_interval` quá ngắn:** người trực nhận nhắc lại liên tục dù chưa có thay đổi có ích.
- **`repeat_interval` quá dài:** incident kéo dài không được nhắc lại và dễ bị quên.
- **Group theo mọi label:** gần như mỗi alert instance thành một group riêng.
- **Group quá rộng:** các vùng, đội hoặc loại sự cố khác nhau bị nhập chung.
- **Không kiểm tra route inheritance:** child route vô tình dùng giá trị mặc định hoặc ghi đè không như dự kiến.
- **Không kiểm tra retention:** reminder dài hơn thời gian lưu trữ và hành vi thực tế khác mong đợi.
- **Chỉ kiểm tra cú pháp:** cấu hình hợp lệ nhưng notification không tới đúng người hoặc sai thời điểm.

## 12. Checklist trước khi triển khai

- [ ] `group_by` chỉ gồm labels có ý nghĩa cho cùng một hành động vận hành.
- [ ] `alertname`, `service`, `environment`, `team` và `region` được cân nhắc theo ranh giới xử lý.
- [ ] Không group theo ID instance hoặc label có cardinality cao nếu không có lý do rõ ràng.
- [ ] `group_wait` phù hợp với mức độ khẩn cấp và thời gian gom alert liên quan.
- [ ] `group_interval` đủ ngắn cho cập nhật quan trọng nhưng không tạo notification storm.
- [ ] `repeat_interval` phản ánh thời gian nhắc lại có ích cho người trực.
- [ ] Child route kế thừa hoặc ghi đè đúng theo thiết kế.
- [ ] `repeat_interval` được xem xét cùng nhịp `group_interval` và retention.
- [ ] Inhibition và silence được dùng đúng mục đích, có phạm vi và thời hạn phù hợp.
- [ ] Notification template hiển thị group labels và các alert instance cần thiết.
- [ ] `amtool check-config` và kiểm thử staging đều đạt.
- [ ] Đã đo thời gian gửi đầu tiên, cập nhật, reminder và resolve.

## Kết luận

`group_by` quyết định alert nào được gom cùng nhau; `group_wait` quyết định thời gian đợi trước thông báo đầu tiên; `group_interval` điều khiển nhịp gửi cập nhật cho group đã thông báo; `repeat_interval` nhắc lại khi alert vẫn firing. Hãy chọn group key theo đơn vị có thể xử lý chung, điều chỉnh thời gian theo mức độ ảnh hưởng và kiểm thử route thực tế. Khi ba khoảng thời gian được cấu hình có chủ đích, Alertmanager giảm thông báo trùng mà vẫn giữ các cập nhật quan trọng đến đúng người trực.
