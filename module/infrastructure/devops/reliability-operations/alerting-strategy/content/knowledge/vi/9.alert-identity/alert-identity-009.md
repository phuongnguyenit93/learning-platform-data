# Quản lý thay đổi nhãn mà không phá định tuyến và khử trùng lặp

Labels của alert quyết định nhiều hành vi trong hệ thống cảnh báo. Chúng được dùng để nhận diện alert, chọn route, gom nhóm notification, áp dụng inhibition và khớp silence. Vì vậy, đổi tên một label, đổi giá trị của label hoặc thêm một chiều mới có thể làm thay đổi fingerprint và group key. Một thay đổi tưởng như chỉ là chỉnh metadata có thể khiến alert được xem là mới, gửi tới sai đội, không còn khớp silence đang hoạt động hoặc tạo notification trùng.

Trong module DEVOPS_ALERTING_STRATEGY, danh tính cảnh báo cần ổn định để người trực nhận đúng thông tin và hệ thống xử lý notification nhất quán. Bài học này trình bày cách phân biệt labels với annotations, xác định label nào thuộc danh tính, hiểu tác động tới routing/grouping/inhibition/silence, và triển khai thay đổi theo từng giai đoạn có kiểm thử.

## 1. Labels là một phần của danh tính cảnh báo

Prometheus tạo alert instance từ kết quả của biểu thức cùng các labels được khai báo trong rule. Alertmanager nhận alert và dùng tập labels để nhận diện alert. Trong Alertmanager, fingerprint được tính từ labels của alert; thay đổi một label hoặc giá trị của nó sẽ tạo ra danh tính khác.

Ví dụ, hai alert sau được xem là hai alert instance khác nhau:

~~~yaml
labels:
  alertname: CheckoutHighErrorRatio
  service: checkout
  team: payments
  severity: page
~~~

~~~yaml
labels:
  alertname: CheckoutHighErrorRatio
  service: checkout
  team: commerce
  severity: page
~~~

Chỉ thay `team` từ `payments` sang `commerce` đã làm thay đổi tập labels. Trong thời gian chuyển đổi, hệ thống có thể quan sát alert cũ được resolve và alert mới bắt đầu firing. Notification log không thể coi hai fingerprint này là cùng một alert chỉ vì chúng có cùng alertname và service.

Điều này cũng áp dụng khi:

- Đổi tên label, ví dụ `region` thành `location`.
- Thêm label mới như `impact_scope`.
- Xóa label cũ.
- Thay giá trị label, ví dụ `severity="critical"` thành `severity="page"`.
- Thay đổi label do biểu thức trả về, chẳng hạn thêm `route_group` vào phép tổng hợp.

Hãy xem mọi thay đổi labels như một thay đổi hợp đồng danh tính. Chúng cần được review cùng các cấu hình downstream đang phụ thuộc vào labels.

## 2. Phân biệt labels và annotations

Dùng labels cho thuộc tính ổn định cần tham gia vào việc nhận diện, định tuyến, grouping hoặc inhibition. Dùng annotations cho nội dung mô tả, giá trị đo tại thời điểm alert và thông tin giúp người trực điều tra.

| Thông tin | Nên đặt ở đâu? | Lý do |
|---|---|---|
| alertname | Label | Nhận diện loại alert |
| service | Label | Định tuyến và xác định owner |
| region | Label nếu cần phân vùng hành động | Giữ phạm vi sự cố |
| team / owner key | Label ổn định | Định tuyến tới đội phụ trách |
| severity | Label | Chọn chính sách xử lý |
| impact_scope | Label nếu route/group cần dùng | Phân biệt service, region hoặc luồng |
| Giá trị hiện tại của metric | Annotation | Thay đổi liên tục, không nên tạo fingerprint mới |
| Summary và description | Annotation | Nội dung thông báo |
| URL dashboard và runbook | Annotation | Liên kết hỗ trợ điều tra |
| Thời điểm hoặc giá trị động | Annotation | Không làm thay đổi danh tính |

Ví dụ rule có labels ổn định và annotations giàu ngữ cảnh:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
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
          ) > 0.02
        for: 5m
        labels:
          service: checkout
          team: payments
          severity: page
        annotations:
          summary: "Tỷ lệ lỗi checkout tăng tại {{ $labels.region }}"
          description: "Error ratio hiện tại là {{ $value }}."
          runbook_url: "https://runbooks.example/checkout/high-error-ratio"
~~~

Trong ví dụ, `service`, `team` và `severity` là labels do rule thêm vào; `region` được giữ từ kết quả biểu thức. Summary và description dùng template để đưa ngữ cảnh vào notification mà không làm thay đổi fingerprint khi giá trị metric thay đổi.

Không đưa timestamp, request ID, giá trị metric liên tục thay đổi hoặc chuỗi lỗi tùy ý vào labels. Nếu giá trị thay đổi theo mỗi lần đánh giá, alert có thể liên tục đổi fingerprint và tạo nhiều alert instance.

## 3. Thiết kế một schema labels ổn định

Một schema hữu ích cần phân biệt danh tính dịch vụ, phạm vi ảnh hưởng và chính sách xử lý. Ví dụ:

| Label | Vai trò | Quy tắc thiết kế |
|---|---|---|
| alertname | Loại điều kiện cảnh báo | Tên ổn định, không chứa giá trị động |
| service | Dịch vụ logic | Dùng slug chuẩn, không phụ thuộc pod |
| team | Owner định tuyến | Dùng mã đội ổn định thay vì tên hiển thị |
| severity | Mức phản ứng | Tập giá trị hữu hạn và được chuẩn hóa |
| environment | Phạm vi triển khai | Ví dụ production, staging |
| region | Phạm vi địa lý | Giữ khi cần định tuyến hoặc xử lý theo vùng |
| cluster | Phạm vi cụm | Chỉ giữ khi có ý nghĩa vận hành |
| route_group | Luồng nghiệp vụ | Tập giá trị hữu hạn, có thể hành động |

Nên dùng mã định danh ổn định cho owner, chẳng hạn `team="payments-oncall"`, và dùng annotation để hiển thị tên thân thiện. Tên đội có thể thay đổi theo cơ cấu tổ chức; mã định danh vận hành nên được giữ ổn định lâu hơn để tránh phải đổi labels trên hàng loạt alert.

Cũng cần chuẩn hóa cách đặt giá trị severity. Không trộn `page`, `critical`, `P1` và `urgent` nếu chúng cùng biểu thị một mức phản ứng. Hãy xác định một vocabulary duy nhất và ánh xạ các tên cũ trong giai đoạn chuyển đổi.

Không phải label nào cũng cần có trên mọi alert. Tuy nhiên, những label được dùng trong route hoặc inhibition phải có mặt nhất quán. Label thiếu có thể khiến một route không khớp hoặc làm quy tắc inhibition khớp rộng hơn dự kiến.

## 4. Thay đổi labels ảnh hưởng đến routing như thế nào?

Alertmanager đánh giá route dựa trên labels của alert. Nếu route đang tìm `team="payments"` mà alert chuyển sang `team="commerce"`, route cũ không còn khớp. Alert có thể rơi về receiver mặc định hoặc một nhánh khác.

Ví dụ cấu hình route cũ:

~~~yaml
route:
  receiver: default
  routes:
    - matchers:
        - 'team="payments"'
      receiver: payments-oncall
~~~

Nếu đổi giá trị team trên alert trước khi cập nhật Alertmanager, cảnh báo có thể đi sai nơi. Trình tự an toàn là cập nhật consumer (route) trước để chấp nhận giá trị mới, xác minh cấu hình hợp lệ, sau đó mới thay producer (alert rule).

Trong giai đoạn chuyển đổi, route có thể chấp nhận cả giá trị cũ và mới:

~~~yaml
route:
  receiver: default
  routes:
    - matchers:
        - 'team=~"payments|commerce"'
      receiver: payments-oncall
~~~

Matcher regex của Prometheus/Alertmanager được neo toàn bộ chuỗi; biểu thức trên khớp chính xác một trong hai giá trị. Sau khi mọi alert producer đã dùng giá trị mới và không còn alert cũ, có thể thu hẹp matcher.

Nếu đổi tên label key, ví dụ `team` thành `owner_team`, route cần hỗ trợ schema chuyển tiếp. Có thể tạm giữ cả hai keys trên cùng một alert hoặc duy trì các route tương thích với hai schema. Tuy nhiên, thêm hoặc xóa label cũng làm thay đổi fingerprint. Vì vậy, phải xem đây là một đợt chuyển danh tính có chủ đích và theo dõi khả năng xuất hiện alert cũ/mới song song.

## 5. Grouping và group key cũng phụ thuộc labels

Prometheus aggregation quyết định label nào còn trong alert instance; Alertmanager grouping quyết định những alert instance nào được gom vào cùng một notification group. Hai cơ chế này khác nhau nhưng đều phụ thuộc label.

Ví dụ:

~~~yaml
route:
  receiver: platform-oncall
  group_by: [alertname, service, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Nếu đổi `team` nhưng `team` không nằm trong `group_by`, group key có thể vẫn giữ nguyên nếu các group labels khác không đổi. Nếu đổi `region` hoặc thêm `route_group` vào `group_by`, các alert có thể được tách thành nhóm notification mới.

Trước khi sửa labels hoặc group_by, hãy trả lời:

- Một notification nên đại diện cho một service, một region hay một route group?
- Người trực có cần nhận thông báo riêng cho từng vùng không?
- Khi nhiều alert cùng xảy ra, notification có giữ được toàn bộ phạm vi tác động không?
- Thay đổi group key có làm gửi notification mới ngay sau rollout không?

Không đưa label có cardinality cao vào `group_by`. Group theo pod, container ID hoặc request ID thường tạo quá nhiều notification. Giữ group key ở cấp mà đội trực có thể hành động, rồi đưa chi tiết instance vào annotations hoặc dashboard.

## 6. Inhibition phụ thuộc các labels dùng để so khớp

Inhibition ngăn notification của alert phụ khi một alert nguồn đang hoạt động và các điều kiện so khớp thỏa mãn. Các label trong `equal` xác định hai alert thuộc cùng phạm vi nào.

Ví dụ:

~~~yaml
inhibit_rules:
  - source_matchers:
      - 'severity="critical"'
    target_matchers:
      - 'severity="warning"'
    equal: ["service", "region"]
~~~

Một alert critical của checkout chỉ ức chế warning có cùng service và region. Nếu đổi `region` thành `location` ở một rule nhưng không đổi ở rule còn lại, hai alert có thể không còn khớp như dự kiến. Ngược lại, nếu label dùng trong equal bị thiếu ở cả source và target, Alertmanager có thể xem chúng là bằng nhau trong phép so khớp; điều này có thể làm inhibition rộng hơn mong muốn.

Các nguyên tắc:

- Chọn labels ổn định và bắt buộc có ở cả alert nguồn lẫn alert đích.
- Giữ cùng vocabulary và cùng ý nghĩa cho service, region, cluster hoặc tenant cohort.
- Kiểm thử trường hợp label bị thiếu, rỗng hoặc đổi tên.
- Không dùng một label quá rộng như environment làm chiều duy nhất nếu inhibition cần giới hạn theo dịch vụ.
- Đảm bảo source matcher không thể khớp chính alert target ngoài ý muốn.

Khi schema thay đổi, kiểm tra cả source_matchers, target_matchers và danh sách equal. Đừng chỉ cập nhật route rồi quên inhibition.

## 7. Silence có thể mất hiệu lực khi label thay đổi

Silence là tập matcher trên labels cùng thời gian bắt đầu/kết thúc và metadata giải thích. Nó không gắn với một alert ID cố định. Nếu silence khớp `team="payments"`, nhưng alert chuyển sang `team="commerce"`, silence cũ có thể không còn khớp.

Điều này đặc biệt quan trọng trong maintenance window hoặc khi đội trực đang điều tra một sự cố. Một thay đổi label có thể khiến notification được gửi lại trong lúc người vận hành nghĩ rằng alert đã được silence.

Trước khi thay đổi schema:

- Liệt kê silence còn hiệu lực và matcher của chúng.
- Xác định silence nào phụ thuộc label hoặc giá trị sắp đổi.
- Cập nhật quy trình tạo silence để dùng các labels ổn định như alertname, service, environment và region khi phù hợp.
- Trong giai đoạn chuyển tiếp, xác nhận silence khớp với cả alert cũ và alert mới nếu cần.
- Sau migration, rà soát silence cũ và xóa hoặc để hết hạn theo quy trình quản trị.

Không mở rộng silence quá mức chỉ để che thông báo phát sinh từ rollout. Nếu cần silence tạm thời, giới hạn theo service, environment và thời gian cụ thể; ghi rõ owner và lý do.

## 8. Khử trùng lặp: fingerprint, group key và receiver

Có ba khái niệm cần phân biệt:

| Cơ chế | Dựa trên | Vai trò |
|---|---|---|
| Alert fingerprint | Tập labels của alert | Nhận diện alert instance |
| Notification group / group key | Route và các labels trong group_by | Gom alert thành nhóm gửi thông báo |
| Receiver-side deduplication | Khóa idempotency do integration hoặc hệ thống nhận định nghĩa | Ngăn tạo incident hoặc xử lý lặp ở phía nhận |

Đổi bất kỳ label nào có thể làm fingerprint thay đổi. Đổi label nằm trong `group_by` có thể làm group key thay đổi. Vì vậy, cùng một vấn đề có thể tạo alert identity mới, vào một notification group khác và được gửi lại.

Không thể giả định Alertmanager bảo đảm exactly-once delivery. Receiver có thể đã nhận notification nhưng phản hồi bị mất; sender retry có thể gửi lại. Hệ thống nhận notification nên hỗ trợ idempotency hoặc deduplication theo khóa ổn định phù hợp với nghiệp vụ, đồng thời lưu incident ID và alert fingerprint để điều tra.

Khi migration, nếu alert cũ và mới có fingerprint khác nhau nhưng cùng group labels, chúng có thể xuất hiện trong cùng một notification group. Điều đó không có nghĩa chúng đã được deduplicate thành một alert. Template hoặc receiver cần xử lý danh sách alert thành viên và tránh tạo incident mới chỉ vì một alert identity vừa được thay đổi có kiểm soát.

## 9. Những thay đổi thường gặp và tác động

| Thay đổi | Fingerprint | Routing | Grouping / inhibition / silence |
|---|---|---|---|
| Sửa summary trong annotation | Không đổi | Không đổi | Thường không đổi |
| Đổi runbook URL trong annotation | Không đổi | Không đổi | Không đổi |
| Đổi giá trị team label | Đổi | Có thể đổi receiver | Silence và matcher theo team có thể không còn khớp |
| Đổi tên label key | Đổi | Route cũ có thể không khớp | equal, group_by và silence có thể thay đổi |
| Thêm region vào expression output | Đổi hoặc tạo nhiều alert instance hơn | Có thể đổi route | Có thể chia group theo vùng |
| Thêm pod label vào alert | Đổi theo từng pod | Có thể đổi nếu route dùng pod | Tăng group và notification cardinality |
| Đổi severity value | Đổi | Có thể đổi kênh page/ticket | Inhibition theo severity có thể thay đổi |
| Đổi group_by | Không đổi fingerprint | Route không nhất thiết đổi | Group key và lịch notification thay đổi |

Một chỉnh sửa annotation thường an toàn hơn vì nó không thay đổi danh tính alert. Tuy nhiên, nếu template phụ thuộc một label đã bị xóa, nội dung thông báo có thể trở thành rỗng hoặc sai dù fingerprint và routing đã được xử lý. Cần kiểm tra cả templates và receiver payload.

## 10. Quy trình migration labels an toàn

Một migration nên được triển khai theo thứ tự consumer trước, producer sau:

1. **Kiểm kê phụ thuộc:** tìm mọi rule, route, group_by, inhibition, silence template, dashboard và receiver đang dùng label hoặc giá trị cần đổi.
2. **Định nghĩa schema đích:** ghi rõ tên label chuẩn, vocabulary, ý nghĩa, giá trị bắt buộc và owner.
3. **Phân loại thay đổi:** xác định annotation-only hay identity-changing; ước lượng số alert instance bị ảnh hưởng.
4. **Cập nhật consumer:** chuẩn bị route, inhibition, template và receiver để hiểu schema mới hoặc cả giá trị cũ/mới.
5. **Kiểm tra cấu hình:** xác thực YAML và matcher trong môi trường staging; kiểm tra fallback receiver.
6. **Cập nhật producer theo phạm vi nhỏ:** đổi rule hoặc instrumentation cho một service/region trước.
7. **Theo dõi chuyển tiếp:** quan sát alert cũ resolve, alert mới fire, routing, group key và notification trùng.
8. **Mở rộng rollout:** chỉ tiếp tục khi alert tới đúng owner và receiver xử lý idempotent.
9. **Loại bỏ tương thích cũ:** khi không còn producer/alert/silence dùng schema cũ, thu hẹp matcher và xóa cấu hình chuyển tiếp.
10. **Ghi nhận và kiểm thử lại:** cập nhật schema, runbook, dashboard và bộ kiểm thử cho những lần thay đổi sau.

Không cập nhật producer trước rồi hy vọng route mặc định sẽ xử lý đúng. Nếu route không khớp, alert có thể đi tới receiver mặc định, nơi không có đội chịu trách nhiệm.

## 11. Ví dụ migration đổi team label value

Giả sử team sở hữu checkout chuyển từ mã `payments` sang `commerce-oncall`. Alert rule hiện tại phát:

~~~yaml
labels:
  service: checkout
  team: payments
  severity: page
~~~

Bước đầu tiên là cập nhật route để chấp nhận cả hai giá trị:

~~~yaml
route:
  receiver: default
  routes:
    - matchers:
        - 'team=~"payments|commerce-oncall"'
      receiver: commerce-oncall
~~~

Sau khi kiểm tra route và receiver, thay producer:

~~~yaml
labels:
  service: checkout
  team: commerce-oncall
  severity: page
~~~

Thay đổi giá trị team làm fingerprint thay đổi. Trong thời gian chuyển tiếp, alert cũ có thể được resolve và alert mới được tạo. Nếu group_by là `[alertname, service, region]`, team không nằm trong group key nên alert cũ/mới có thể cùng nằm trong một notification group khi thời điểm gửi trùng nhau. Receiver vẫn cần deduplicate theo incident hoặc logic nghiệp vụ để tránh tạo hai incident cho cùng sự cố.

Sau khi không còn alert mang `team="payments"`, thu hẹp route:

~~~yaml
route:
  receiver: default
  routes:
    - matchers:
        - 'team="commerce-oncall"'
      receiver: commerce-oncall
~~~

Cần kiểm tra silence hiện hành có matcher team cũ hay không và cập nhật chúng theo quy trình. Nếu inhibition dùng team trong `equal`, cần thay đổi tương ứng hoặc cân nhắc dùng các label phạm vi ổn định hơn như service và region.

## 12. Ví dụ migration đổi label key

Đổi `region` thành `location` phức tạp hơn vì label này có thể được dùng trong alert identity, route, group_by, inhibition, silence và dashboard.

Trình tự chuyển tiếp có thể gồm:

1. Chuẩn bị consumer để nhận biết schema mới.
2. Tạm phát cả `region` và `location` trên alert trong một giai đoạn có kiểm soát nếu cần hỗ trợ cả hệ thống cũ và mới.
3. Giữ các route cũ và thêm matcher cho `location`.
4. Cập nhật `group_by`, inhibition và template theo kế hoạch.
5. Theo dõi fingerprint mới, alert cũ được resolve và notification group có thay đổi không.
6. Khi mọi consumer đã chuyển, ngừng phát `region` và xóa matcher/cấu hình cũ.

Việc phát thêm `location` và sau đó xóa `region` đều làm thay đổi tập labels. Đây là hai điểm chuyển identity cần quan sát; đừng coi chúng là thay đổi metadata vô hại. Nếu không có yêu cầu kỹ thuật bắt buộc phải đổi tên key, giữ `region` ổn định và dùng tên hiển thị khác trong annotation hoặc dashboard thường ít rủi ro hơn.

Khi thay đổi expression output, kiểm tra cả label từ PromQL và label được thêm trong rule. Labels trong rule có thể ghi đè giá trị cùng tên từ expression; tránh để cùng một label có hai nguồn định nghĩa mâu thuẫn.

## 13. Kiểm thử trước, trong và sau migration

Một bộ kiểm thử migration cần xác nhận cả alert identity và hành vi notification:

| Trường hợp | Điều cần kiểm tra |
|---|---|
| Alert dùng label cũ | Route cũ vẫn đưa tới đúng receiver trong giai đoạn chuyển tiếp |
| Alert dùng label mới | Route mới khớp và receiver đúng |
| Alert cũ và mới cùng tồn tại | Không tạo incident trùng ngoài chính sách; người trực nhìn thấy rõ chuyển đổi |
| Label dùng trong group_by đổi | Group key và thời điểm notification được hiểu đúng |
| Label dùng trong inhibition đổi | Alert nguồn chỉ ức chế đúng alert đích trong cùng phạm vi |
| Silence theo label cũ | Xác định silence còn khớp hay cần cập nhật |
| Label bị thiếu | Alert không rơi vào route sai hoặc bị inhibition quá rộng |
| Fallback receiver | Alert không khớp route vẫn tới nơi có người chịu trách nhiệm |
| Receiver timeout/retry | Deduplication và idempotency hoạt động |
| Rollback | Có thể khôi phục route/producer mà không làm mất alert đang hoạt động |

Dùng dữ liệu giả lập và receiver thử nghiệm trong staging. Với Prometheus, dùng `promtool check rules` và `promtool test rules` để xác thực rule. Với Alertmanager, kiểm tra cấu hình, matcher, route tree, silence và inhibition bằng phiên bản công cụ tương ứng. Sau đó gửi test alert qua đường truyền thật ở môi trường được phép và xác nhận acknowledgement.

Không chỉ kiểm tra YAML hợp lệ. Một cấu hình có thể parse thành công nhưng route không khớp, group_by tạo nhóm ngoài dự kiến hoặc inhibition che mất cảnh báo độc lập.

## 14. Theo dõi rollout và phát hiện notification bất thường

Trong thời gian migration, theo dõi:

- Số alert instance theo alertname, service và các giá trị label cũ/mới.
- Số alert mới firing và alert cũ resolved trong cùng khoảng thời gian.
- Tỷ lệ notification tới đúng receiver và thời gian acknowledgement.
- Số notification retry, deduplicated hoặc incident được tạo mới.
- Số alert rơi vào default receiver.
- Số silence không còn khớp với alert dự kiến.
- Số alert bị inhibition trước và sau thay đổi.
- Cardinality và số notification group.

Nếu xuất hiện page tới sai đội, route mặc định tăng bất thường hoặc số incident trùng tăng, dừng rollout ở phạm vi hiện tại. Khôi phục producer/consumer theo kế hoạch rollback và xác nhận các alert đang Firing tiếp tục được xử lý. Không xóa alert state hoặc xóa silence để che triệu chứng của migration.

Một migration hoàn tất khi producer đã dùng schema đích, mọi consumer cần thiết đã cập nhật, alert cũ không còn hoạt động, silence và inhibition được rà soát, receiver nhận đúng và không còn notification trùng chưa giải thích.

## 15. Checklist review thay đổi labels

Trước khi merge hoặc triển khai thay đổi, hãy xác nhận:

- Label nào thay đổi và vì sao cần thay đổi?
- Label đó có tham gia fingerprint, route, group_by, inhibition hoặc silence không?
- Có thể chuyển nội dung thay đổi sang annotation thay vì label không?
- Schema mới có vocabulary ổn định và giá trị hữu hạn không?
- Consumer đã hỗ trợ schema mới trước khi producer thay đổi chưa?
- Có fallback receiver và owner rõ ràng không?
- Fingerprint/group key thay đổi có được dự kiến và theo dõi không?
- Receiver có idempotency/deduplication phù hợp không?
- Silence đang hoạt động có bị ảnh hưởng không?
- Inhibition có còn giới hạn đúng service/region không?
- Đã kiểm thử alert cũ, alert mới, trạng thái song song và rollback chưa?
- Có tiêu chí rõ để loại bỏ tương thích cũ không?

Quản lý thay đổi labels là quản lý hợp đồng giữa rule engine, Alertmanager, receiver và đội trực. Giữ labels định danh ổn định, đặt thông tin biến động trong annotations và cập nhật consumer trước producer giúp giảm rủi ro. Khi mọi thay đổi identity được lập kế hoạch, kiểm thử và theo dõi qua fingerprint, group key, routing, inhibition và silence, hệ thống có thể tiến hóa schema mà vẫn gửi cảnh báo tới đúng người và hạn chế incident/notification trùng.
