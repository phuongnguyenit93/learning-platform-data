# Viết thông báo có ngữ cảnh và hướng dẫn xử lý ngắn gọn

Bài thực hành này thuộc module **DEVOPS_ALERTING_STRATEGY**. Module tập trung thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Trong bài này, bạn sẽ chuyển một tín hiệu đã vượt ngưỡng thành thông báo giúp người trực hiểu nhanh điều gì đang xảy ra, ai cần xử lý và bước an toàn tiếp theo là gì.

Một cảnh báo tốt phải trả lời được ba câu hỏi ngay khi người trực đọc: **Điều gì đang xảy ra? Người dùng hoặc dịch vụ bị ảnh hưởng ra sao? Tôi nên làm gì tiếp theo?** Thông báo cần ngắn, có bằng chứng và có đường dẫn tới dữ liệu chi tiết.

## Kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Phân biệt dữ kiện đo được, mức độ ảnh hưởng và giả thuyết về nguyên nhân.
- Viết tiêu đề cảnh báo thể hiện dịch vụ, tín hiệu, môi trường và phạm vi ảnh hưởng.
- Đưa ngưỡng, giá trị hiện tại, thời điểm bắt đầu, đội chịu trách nhiệm và hướng dẫn xử lý vào thông báo.
- Tạo annotation cho alert rule và mẫu thông báo có thể đọc được khi nhiều alert được group.
- Kiểm tra nội dung, định tuyến, grouping và điều kiện đóng cảnh báo trước khi đưa vào vận hành.

## Bối cảnh thực hành

Bạn đang trực vận hành cho luồng thanh toán của dịch vụ `checkout-api` trong môi trường production. Hệ thống giám sát phát hiện tỷ lệ HTTP 5xx tăng ở region `ap-southeast-1`.

Dữ kiện đã được xác nhận từ metric và dashboard:

| Dữ kiện | Giá trị |
|---|---|
| Dịch vụ / môi trường | `checkout-api` / `production` |
| Region | `ap-southeast-1` |
| Tỷ lệ HTTP 5xx hiện tại | 4,2% trong cửa sổ 5 phút |
| Ngưỡng cảnh báo | Trên 2% liên tục 5 phút |
| Ảnh hưởng quan sát được | 12% phiên checkout có ít nhất một request thất bại trong 10 phút gần nhất |
| Độ trễ p95 | 1,8 giây; mục tiêu p95 của dịch vụ là không quá 800 ms |
| Thời điểm bắt đầu | 09:42, múi giờ UTC+7 |
| Thay đổi gần nhất | Có một lần deploy lúc 09:35 |
| Đội trực | `commerce-oncall` |

Trong quy ước giả định của bài lab, tình huống này được phân loại **P2 / page**: luồng checkout suy giảm rõ rệt và đã có người dùng chịu ảnh hưởng, nhưng chưa có bằng chứng toàn bộ dịch vụ ngừng hoạt động. Khi áp dụng ở môi trường thật, hãy dùng chính sách severity và quy tắc paging đã được tổ chức phê duyệt.

Lần deploy lúc 09:35 là một dữ kiện cần kiểm tra. Nó chưa chứng minh deploy là nguyên nhân. Thông báo phải giữ rõ ranh giới giữa bằng chứng và giả thuyết để người trực không bị dẫn dắt sai.

## Thành phần của một thông báo có thể hành động

Dùng cấu trúc sau để soạn thông báo. Không phải alert nào cũng cần nhiều dòng cho mọi mục, nhưng các thông tin ảnh hưởng tới quyết định xử lý phải có mặt.

| Thành phần | Câu hỏi cần trả lời | Cách viết |
|---|---|---|
| Tiêu đề | Alert nào, dịch vụ nào, ở đâu? | Nêu severity, môi trường, dịch vụ, tín hiệu và region |
| Tín hiệu | Điều kiện nào đã kích hoạt? | Nêu metric, giá trị hiện tại, ngưỡng và thời gian duy trì |
| Ảnh hưởng | Người dùng đang gặp vấn đề gì? | Dùng tỷ lệ, số lượng hoặc luồng nghiệp vụ bị ảnh hưởng |
| Thời điểm | Sự cố bắt đầu khi nào? | Ghi thời điểm và múi giờ rõ ràng |
| Người nhận | Ai chịu trách nhiệm? | Nêu team hoặc on-call route |
| Hành động đầu tiên | Người trực nên kiểm tra gì trước? | Viết bằng động từ, theo thứ tự và có điều kiện an toàn |
| Tài liệu | Xem dữ liệu và quy trình ở đâu? | Gắn dashboard, log/tracing phù hợp và runbook |
| Điều kiện cập nhật/đóng | Khi nào cần báo tiến độ hoặc đóng alert? | Nêu điều kiện hồi phục có thể đo được |

Một thông báo nên đưa thông tin quan trọng lên đầu. Người trực không nên phải đọc một đoạn dài để tìm tên dịch vụ, mức độ ảnh hưởng hoặc hành động đầu tiên.

### Viết dữ kiện trước, giả thuyết sau

- **Dữ kiện:** “Tỷ lệ HTTP 5xx là 4,2% trong 5 phút, cao hơn ngưỡng 2%.”
- **Ảnh hưởng:** “12% phiên checkout có ít nhất một request thất bại trong 10 phút gần nhất.”
- **Giả thuyết cần kiểm tra:** “Có deploy lúc 09:35; hãy đối chiếu thời điểm lỗi với thay đổi này.”

Tránh viết “deploy mới gây ra lỗi” khi chưa có bằng chứng. Nếu chưa biết nguyên nhân, hãy nói rõ điều đó và chỉ định bước kiểm tra giúp xác minh.

### Viết hành động đủ cụ thể

Một hướng dẫn ngắn gọn thường có từ hai đến bốn bước. Mỗi bước nên nêu đối tượng cần kiểm tra và kết quả cần tìm.

- Tốt: “Mở dashboard theo region, so sánh tỷ lệ 5xx theo endpoint và xác định endpoint tăng đầu tiên.”
- Chưa đủ: “Kiểm tra dashboard.”
- Tốt: “Đối chiếu deploy trong 30 phút gần nhất với thời điểm bắt đầu; nếu có tương quan, làm theo bước rollback trong runbook và ghi lại mã thay đổi.”
- Không an toàn: “Rollback ngay” khi chưa xác minh phiên bản, phạm vi ảnh hưởng và điều kiện rollback.

## Thực hành 1 — Soạn thông báo từ dữ kiện

Dựa trên bối cảnh ở trên, viết một thông báo gửi tới `commerce-oncall`. Mẫu tham khảo sau thể hiện cách sắp xếp thông tin; thay các URL giữ chỗ bằng đường dẫn thực tế của hệ thống khi triển khai.

~~~text
[P2][PROD] checkout-api — HTTP 5xx 4,2% (ngưỡng 2%) — ap-southeast-1

Ảnh hưởng: 12% phiên checkout có ít nhất một request thất bại trong 10 phút gần nhất.
Tín hiệu: HTTP 5xx đạt 4,2% trong cửa sổ 5 phút, vượt ngưỡng 2% liên tục 5 phút.
Độ trễ: p95 là 1,8 giây, cao hơn mục tiêu 800 ms.
Bắt đầu: 09:42 UTC+7.
Phụ trách: commerce-oncall.

Hành động đầu tiên:
1. Mở dashboard theo region và endpoint để xác định nơi tỷ lệ 5xx tăng.
2. Đối chiếu deploy lúc 09:35 với thời điểm bắt đầu lỗi; kiểm tra thêm trạng thái dependency thanh toán.
3. Nếu xác nhận lỗi liên quan tới phiên bản vừa phát hành, thực hiện quy trình rollback trong runbook và ghi lại mã thay đổi.

Runbook: <URL_RUNBOOK_THUC_TE>
Dashboard: <URL_DASHBOARD_THUC_TE>

Cập nhật khi: phạm vi ảnh hưởng tăng, đã áp dụng biện pháp giảm thiểu hoặc thay đổi người phụ trách.
Đóng khi: tỷ lệ 5xx dưới 1% và p95 không quá 800 ms liên tục 10 phút; dashboard xác nhận luồng checkout đã hồi phục.
~~~

Kiểm tra mẫu trên trước khi dùng:

- Tiêu đề cho biết đây là cảnh báo P2 trong production, dịch vụ và region bị ảnh hưởng.
- Tín hiệu có giá trị hiện tại, ngưỡng và khoảng thời gian; người nhận có thể đánh giá mức độ vượt ngưỡng.
- Ảnh hưởng được diễn đạt theo phiên checkout, giúp người trực hiểu hậu quả nghiệp vụ.
- Hướng dẫn bắt đầu bằng việc xác định phạm vi, sau đó kiểm tra thay đổi và dependency. Rollback chỉ được thực hiện khi có bằng chứng và theo runbook.
- Điều kiện đóng dựa trên metric và khoảng thời gian ổn định, không dựa vào cảm giác “có vẻ đã hết lỗi”.

## Thực hành 2 — Đưa nội dung vào alert rule

Ví dụ dưới đây dùng Prometheus alert rule. Giả sử metric là `http_requests_total` với các label `service`, `environment`, `status` và `region`. Tên metric hoặc label ở hệ thống thật có thể khác; hãy điều chỉnh truy vấn theo telemetry thực tế.

~~~yaml
groups:
  - name: checkout-user-impact
    rules:
      - alert: CheckoutHigh5xxRate
        expr: |
          (
            sum by (region) (
              rate(http_requests_total{
                service="checkout-api",
                environment="production",
                status=~"5.."
              }[5m])
            )
            /
            clamp_min(
              sum by (region) (
                rate(http_requests_total{
                  service="checkout-api",
                  environment="production"
                }[5m])
              ),
              0.001
            )
          ) > 0.02
          and
          sum by (region) (
            rate(http_requests_total{
              service="checkout-api",
              environment="production"
            }[5m])
          ) > 1
        for: 5m
        labels:
          severity: page
          team: commerce-oncall
          service: checkout-api
          environment: production
        annotations:
          summary: "checkout-api: HTTP 5xx vượt 2% tại {{ $labels.region }}"
          description: "Tỷ lệ 5xx hiện tại là {{ $value | humanizePercentage }}; điều kiện đã duy trì 5 phút."
          impact: "12% phiên checkout có ít nhất một request thất bại trong cửa sổ quan sát."
          action: "Kiểm tra dashboard theo region và endpoint; đối chiếu deploy gần nhất và dependency thanh toán; chỉ rollback theo runbook khi đã xác minh."
          runbook_url: "<URL_RUNBOOK_THUC_TE>"
          dashboard_url: "<URL_DASHBOARD_THUC_TE>"
~~~

Các điểm cần hiểu và xác minh:

1. Biểu thức tính tỷ lệ request 5xx trên tổng request trong từng region. Điều kiện lưu lượng lớn hơn 1 request/giây giúp tránh paging chỉ vì một vài request lỗi trong vùng có traffic rất thấp. Ngưỡng lưu lượng này chỉ là giá trị minh họa, cần hiệu chỉnh theo traffic thực tế.
2. `for: 5m` yêu cầu điều kiện vượt ngưỡng tồn tại liên tục trước khi alert chuyển sang firing. Cửa sổ metric là 5 phút; thời gian `for` là khoảng duy trì điều kiện. Hai khái niệm này không giống nhau.
3. Label `severity` và `team` hỗ trợ định tuyến. Annotation chứa nội dung để con người xử lý. Không đưa các giá trị biến động cao như pod hoặc request ID vào label nếu chúng làm tăng số nhóm thông báo.
4. Trường `impact` trong ví dụ là dữ kiện lấy từ dashboard của tình huống. Trong hệ thống thật, chỉ đưa vào annotation nếu dữ kiện đó có nguồn đo tin cậy và được cập nhật phù hợp. Không gắn một con số cố định vào alert nếu nó không đại diện cho tình trạng hiện tại.
5. Truy vấn mẫu giả định metric có các label nêu trên. Kiểm tra đơn vị, cách instrument, traffic thấp và hành vi khi không có dữ liệu trước khi dùng trong production.

## Thực hành 3 — Giữ thông báo dễ đọc khi grouping

Grouping giúp gom nhiều alert cùng bản chất thành một thông báo. Với bài lab này, có thể nhóm theo `alertname`, `service`, `environment` và `region`. Tránh group theo `pod` hoặc `instance` nếu mục tiêu là một thông báo cho cùng một sự cố ở một region; các label đó thường làm một sự cố tạo ra quá nhiều nhóm.

Ví dụ cấu hình route:

~~~yaml
route:
  receiver: default
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 2h
  routes:
    - matchers:
        - team="commerce-oncall"
        - severity="page"
      receiver: commerce-pager
~~~

Các khoảng thời gian trong ví dụ là giá trị minh họa. Chọn `group_wait` đủ để gom các alert phát sinh gần nhau, `group_interval` để gửi cập nhật khi nhóm thay đổi và `repeat_interval` để nhắc lại khi sự cố kéo dài. Cần cân bằng giữa tốc độ thông báo và số lần đánh thức người trực.

Khi một notification chứa nhiều alert, hãy render từng alert để không làm mất các annotation riêng. Ví dụ template Alertmanager:

~~~gotemplate
{{ range .Alerts.Firing }}
[{{ .Labels.severity }}] {{ .Annotations.summary }}
Dịch vụ: {{ .Labels.service }}
Môi trường: {{ .Labels.environment }}
Region: {{ .Labels.region }}
Đội trực: {{ .Labels.team }}
Tín hiệu: {{ .Annotations.description }}
Ảnh hưởng: {{ .Annotations.impact }}
Hành động: {{ .Annotations.action }}
Runbook: {{ .Annotations.runbook_url }}
Dashboard: {{ .Annotations.dashboard_url }}
Bắt đầu: {{ .StartsAt }}
---
{{ end }}
~~~

Nếu dùng `CommonAnnotations` cho cả nhóm, một trường chỉ xuất hiện khi giá trị của trường đó giống nhau ở tất cả alert trong nhóm. Dùng vòng lặp `.Alerts.Firing` như ví dụ trên khi mỗi alert có giá trị riêng cần giữ lại.

### Dùng inhibition có chủ đích

Nếu đã có alert cấp cao hơn thể hiện cùng một sự cố, có thể dùng inhibition để giảm thông báo trùng. Ví dụ, khi `CheckoutServiceUnavailable` đang firing, thông báo `CheckoutHigh5xxRate` cùng dịch vụ, môi trường và region có thể được ẩn:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="CheckoutServiceUnavailable"
    target_matchers:
      - alertname="CheckoutHigh5xxRate"
    equal: [service, environment, region]
~~~

Chỉ thêm quy tắc này nếu alert nguồn thực sự bao hàm tình trạng của alert đích. Kiểm tra kỹ các label trong `equal`; thiếu `region` có thể khiến sự cố ở một region vô tình che cảnh báo của region khác. Không dùng inhibition để che một tín hiệu độc lập chỉ vì hai alert thường xuất hiện cùng lúc.

## Thực hành 4 — Kiểm thử thông báo và đường định tuyến

Trước khi phát hành rule hoặc template, kiểm tra cả nội dung lẫn hành vi gửi:

1. **Kiểm tra cấu hình:** dùng `promtool check rules` cho file rule và `amtool check-config` cho file Alertmanager. Sửa lỗi cú pháp trước khi kiểm tra nội dung.
2. **Kiểm tra firing:** tạo một alert thử nghiệm với các label đại diện cho production, `team=commerce-oncall`, `severity=page` và một region cụ thể. Xác nhận tiêu đề, giá trị metric, ảnh hưởng, hành động và liên kết đều được render.
3. **Kiểm tra routing:** xác nhận alert tới đúng receiver của đội Commerce On-call. Thử một alert có team khác để bảo đảm route mặc định vẫn hoạt động.
4. **Kiểm tra grouping:** tạo nhiều alert cùng dịch vụ và region nhưng khác instance. Xác nhận chúng được gom như dự kiến và template vẫn hiển thị từng alert cần thiết.
5. **Kiểm tra inhibition:** làm firing alert nguồn và alert đích trong cùng bộ label; xác nhận alert đích được ức chế. Thay region để xác nhận inhibition không lan sang region khác.
6. **Kiểm tra resolved:** khôi phục metric dưới ngưỡng và xác nhận notification resolved có đủ thông tin để người nhận biết tình trạng đã hồi phục.
7. **Kiểm tra đường truyền:** xác nhận receiver nhận được thông báo thử nghiệm. Nếu gửi tới paging hoặc chat, kiểm tra cả nội dung hiển thị trên thiết bị mà người trực thực sự sử dụng.

Nếu template bị thiếu trường, hãy kiểm tra label/annotation có được gắn ở alert rule hay không và có bị grouping làm mất tính “common” hay không. Nếu alert tới sai đội, kiểm tra label dùng để match route trước khi thay nội dung thông báo.

## Bài tập tự làm

Giả sử ngày hôm sau, dashboard cho thấy tỷ lệ 5xx của `checkout-api` đã giảm còn 0,6%, p95 còn 720 ms và hai giá trị này ổn định liên tục 10 phút. Tuy nhiên, một region khác vẫn có tỷ lệ 5xx là 3,1% trong 5 phút và có 8% phiên checkout bị ảnh hưởng.

Hãy hoàn thành các việc sau:

1. Viết một thông báo cập nhật cho region đã hồi phục. Nêu rõ số liệu, khoảng thời gian ổn định và trạng thái resolved.
2. Viết một thông báo firing riêng cho region còn lỗi. Giữ đúng phạm vi region trong tiêu đề, ảnh hưởng, dashboard và hành động.
3. Xác định liệu grouping hiện tại có gom hai region vào cùng một notification hay không. Giải thích label nào tạo ranh giới nhóm.
4. Xác nhận điều kiện đóng của region đã hồi phục không làm đóng nhầm alert ở region còn lỗi.
5. Kiểm tra xem inhibition có thể che alert ở region còn lỗi hay không; nếu có, điều chỉnh các label trong điều kiện `equal`.

### Tiêu chí tự đánh giá

Chấm mỗi tiêu chí 0, 1 hoặc 2 điểm:

| Tiêu chí | 0 điểm | 1 điểm | 2 điểm |
|---|---|---|---|
| Tiêu đề và phạm vi | Thiếu dịch vụ hoặc region | Có dịch vụ nhưng phạm vi chưa rõ | Có severity, dịch vụ, môi trường và region |
| Tín hiệu và ảnh hưởng | Không có số liệu | Có số liệu nhưng thiếu ngưỡng hoặc thời gian | Có giá trị, ngưỡng, cửa sổ và ảnh hưởng người dùng |
| Hành động | Mơ hồ hoặc không an toàn | Có bước kiểm tra nhưng thiếu thứ tự | Có bước cụ thể, thứ tự và điều kiện an toàn |
| Trách nhiệm và tài liệu | Thiếu owner hoặc liên kết | Có một trong hai | Có owner, runbook và dashboard phù hợp |
| Grouping, inhibition, resolved | Có thể che nhầm hoặc đóng nhầm | Đúng một phần | Giữ tách biệt theo region và xử lý đúng trạng thái |

Mục tiêu là đạt ít nhất **8/10 điểm** và không có hướng dẫn hành động thiếu an toàn.

## Lỗi thường gặp cần tránh

- **Tiêu đề chung chung:** “High error” không cho biết dịch vụ, môi trường hoặc khu vực nào cần chú ý.
- **Chỉ có metric, không có tác động:** người trực biết số liệu xấu nhưng không biết luồng nghiệp vụ nào bị ảnh hưởng.
- **Không nêu ngưỡng hoặc thời gian:** khó phân biệt một dao động ngắn với điều kiện đã đủ thời gian kích hoạt.
- **Khẳng định nguyên nhân khi chưa xác minh:** biến một tương quan như lần deploy gần nhất thành kết luận.
- **Hướng dẫn quá chung:** “kiểm tra hệ thống” không chỉ ra dashboard, thành phần hoặc dấu hiệu cần tìm.
- **Hướng dẫn thay đổi trạng thái thiếu điều kiện:** yêu cầu restart hoặc rollback mà không kiểm tra phạm vi và runbook.
- **Thiếu điều kiện hồi phục:** alert có thể tiếp tục lặp hoặc bị đóng quá sớm.
- **Grouping quá chi tiết hoặc inhibition quá rộng:** tạo nhiều thông báo trùng hoặc che mất cảnh báo độc lập.
- **Đưa dữ liệu nhạy cảm vào notification:** không gửi token, thông tin xác thực, dữ liệu cá nhân hay payload chứa dữ liệu khách hàng. Dùng liên kết có kiểm soát quyền truy cập để xem chi tiết.

## Checklist trước khi đưa vào vận hành

- [ ] Tiêu đề nêu severity, dịch vụ, môi trường và phạm vi ảnh hưởng.
- [ ] Tín hiệu có giá trị hiện tại, ngưỡng, cửa sổ đo và thời gian duy trì.
- [ ] Ảnh hưởng người dùng được diễn đạt bằng dữ kiện có nguồn.
- [ ] Team nhận cảnh báo và hành động đầu tiên được nêu rõ.
- [ ] Hành động có thứ tự, có điều kiện an toàn và dẫn tới runbook.
- [ ] Dashboard và runbook trỏ tới tài liệu thật, người nhận có quyền truy cập.
- [ ] Grouping giữ các sự cố độc lập tách biệt; inhibition đã được kiểm tra theo các label định danh.
- [ ] Đã thử firing, resolved, routing, grouping và nội dung notification trên receiver thực tế.
- [ ] Thông báo không chứa bí mật hoặc dữ liệu khách hàng nhạy cảm.

Một thông báo cảnh báo hoàn chỉnh giúp người trực hiểu nhanh tín hiệu, tác động và hành động tiếp theo. Hãy giữ nội dung ngắn ở phần đầu, đặt chi tiết vào dashboard/runbook và kiểm thử thông báo như một phần của đường truyền cảnh báo vận hành.

