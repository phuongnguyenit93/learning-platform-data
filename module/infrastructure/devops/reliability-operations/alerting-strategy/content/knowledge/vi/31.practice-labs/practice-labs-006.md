# Thực hành vòng đời chờ xác nhận, kích hoạt và phục hồi

## Mục tiêu bài thực hành

Trong module **DEVOPS_ALERTING_STRATEGY**, bài lab này đưa một cảnh báo từ lúc tín hiệu bắt đầu bất thường qua thời gian chờ, kích hoạt, gửi tới đội trực, xác nhận xử lý và kết thúc khi dịch vụ phục hồi. Bạn sẽ cấu hình ngưỡng và thời gian duy trì, gom nhóm thông báo, chặn cảnh báo thứ cấp bằng inhibition, kiểm tra định tuyến và diễn tập các tình huống trước khi áp dụng vào production.

Sau bài lab, bạn có thể:

- Phân biệt trạng thái của alert rule với trạng thái xác nhận trong hệ thống trực.
- Giải thích điều kiện nào làm cảnh báo ở trạng thái pending, firing và resolved.
- Chọn ngưỡng, cửa sổ đánh giá và thời gian chờ phù hợp với mức độ ảnh hưởng người dùng.
- Kiểm tra grouping, deduplication, inhibition và tuyến nhận cảnh báo.
- Thực hiện xác nhận, escalation, xác minh phục hồi và lưu bằng chứng kiểm thử.

Thời lượng tham khảo: 75–100 phút. Thực hiện trên môi trường lab hoặc staging có thể tạo dữ liệu kiểm soát.

## Bối cảnh và giả định

Bạn đang trực vận hành dịch vụ **checkout-api** của hệ thống thương mại điện tử. Dịch vụ có các metric sau trong Prometheus:

| Metric | Nhãn được giả định | Ý nghĩa |
|---|---|---|
| http_requests_total | service, environment, status | Bộ đếm request theo mã trạng thái HTTP |
| up | job, environment, instance | Trạng thái scrape của từng target |

Prometheus đánh giá rule mỗi 30 giây. Nhãn status chứa mã HTTP dạng 200, 404, 500; nhãn environment có giá trị production. Đội sở hữu dịch vụ có nhãn team=commerce và nhận page qua receiver commerce-oncall.

Ngưỡng của bài lab được chọn để dễ quan sát:

- Tỷ lệ 5xx vượt 5% trong ít nhất 5 phút, đồng thời lưu lượng lớn hơn 1 request/giây: cảnh báo mức warning.
- Target của checkout-api không scrape được liên tục 1 phút: cảnh báo mức critical.
- Hệ thống trực yêu cầu người nhận xác nhận trong 5 phút. Nếu chưa có xác nhận, escalation sang người trực dự phòng; sau 10 phút tiếp tục escalation theo lịch trực.

Đây là ngưỡng mô phỏng cho bài tập. Khi áp dụng thật, cần hiệu chỉnh theo SLO, lưu lượng nền, độ trễ phát hiện và chi phí của một lần đánh thức người trực.

## Hiểu đúng các mốc trong vòng đời

Một cảnh báo có hai luồng trạng thái liên quan nhưng không đồng nhất:

1. **Luồng alert rule của Prometheus:** inactive → pending → firing. Khi biểu thức không còn đúng, alert rule trở lại inactive; Prometheus gửi cập nhật resolved cho Alertmanager đối với alert đã firing.
2. **Luồng xử lý của hệ thống trực/incident:** thông báo được gửi → chưa xác nhận → đã xác nhận/đang xử lý → đóng sau khi xác minh phục hồi. Trạng thái acknowledged thuộc hệ thống trực hoặc quản lý incident; nó không làm biểu thức PromQL ngừng firing.

**for: 5m** là thời gian điều kiện phải liên tục đúng trước khi rule chuyển từ pending sang firing. Đây là khoảng chờ để lọc dao động ngắn. Ack timeout 5 phút bắt đầu sau khi thông báo tới người trực; đây là thời hạn con người xác nhận đã nhận xử lý. Hai bộ đếm này phục vụ hai mục đích khác nhau.

~~~mermaid
flowchart TD
    A["Metric bình thường"] --> B["inactive"]
    B -->|"Ngưỡng vượt"| C["pending: bắt đầu đếm for"]
    C -->|"Điều kiện hết trước hạn"| B
    C -->|"Điều kiện duy trì đủ for"| D["firing"]
    D --> E["Alertmanager: group, dedup, inhibit, route"]
    E --> F["Thông báo tới hệ thống trực"]
    F --> G{"Đã ack trong SLA?"}
    G -->|"Chưa"| H["Escalate theo lịch trực"]
    G -->|"Rồi"| I["Đang xử lý"]
    H --> I
    I -->|"Metric trở lại bình thường"| J["Resolved notification"]
    J --> K["Xác minh phục hồi và đóng incident"]
~~~

Khi tín hiệu hết bất thường trước khi hết for, rule rời pending và không tạo page. Khi alert đã firing rồi mới phục hồi, Alertmanager có thể gửi thông báo resolved nếu receiver bật send_resolved. Ack không tự đóng alert; silence cũng là cơ chế riêng để tạm ngăn thông báo theo điều kiện và khoảng thời gian đã định.

## Bước 1 — Chuẩn bị môi trường và đường đi của tín hiệu

1. Chọn một namespace hoặc project staging có Prometheus, Alertmanager và endpoint webhook thử nghiệm.
2. Xác nhận Prometheus scrape được hai metric đã nêu. Chạy truy vấn sau trong Prometheus UI:

   ~~~promql
   sum(rate(http_requests_total{
     service="checkout-api",
     environment="production"
   }[5m]))
   ~~~

   Kết quả phải là một chuỗi thời gian có giá trị dương khi có request. Nếu metric thực tế dùng tên hoặc nhãn khác, sửa các biểu thức ở bước tiếp theo cho khớp dữ liệu.
3. Xác nhận endpoint webhook thử nghiệm có thể ghi nhận payload, fingerprint, receiver và trạng thái resolved.
4. Chuẩn bị một lịch trực giả lập có người chính và người dự phòng. Cấu hình ack timeout 5 phút và escalation tiếp theo ở phút thứ 10 trong hệ thống trực.
5. Ghi lại phiên bản Prometheus và Alertmanager đang dùng; dùng đúng binary tương ứng khi kiểm tra cấu hình.

Không cố tình tạo lỗi trên production để hoàn thành bài lab. Hãy dùng metric fixture, tải thử có kiểm soát hoặc môi trường staging.

## Bước 2 — Tạo alert rule có thời gian chờ

Tạo file alert-rules.yml với hai rule dưới đây. Rule thứ nhất phát hiện tỷ lệ lỗi tăng kéo dài; rule thứ hai phát hiện target mất kết nối và đóng vai trò cảnh báo nguồn có mức độ nghiêm trọng cao hơn.

~~~yaml
groups:
  - name: checkout-api-lifecycle
    interval: 30s
    rules:
      - alert: HighErrorRate
        expr: |
          (
            sum(rate(http_requests_total{
              service="checkout-api",
              environment="production",
              status=~"5.."
            }[5m]))
            /
            clamp_min(sum(rate(http_requests_total{
              service="checkout-api",
              environment="production"
            }[5m])), 1)
          ) > 0.05
          and
          sum(rate(http_requests_total{
            service="checkout-api",
            environment="production"
          }[5m])) > 1
        for: 5m
        labels:
          severity: warning
          team: commerce
          service: checkout-api
          environment: production
        annotations:
          summary: "Checkout API có tỷ lệ lỗi 5xx cao"
          description: "Tỷ lệ 5xx vượt 5% liên tục ít nhất 5 phút."
          runbook: "docs/runbooks/checkout-api-high-error-rate.md"

      - alert: CheckoutApiDown
        expr: up{job="checkout-api", environment="production"} == 0
        for: 1m
        labels:
          severity: critical
          team: commerce
          service: checkout-api
          environment: production
        annotations:
          summary: "Checkout API không scrape được"
          description: "Target checkout-api đã mất trạng thái up ít nhất 1 phút."
          runbook: "docs/runbooks/checkout-api-down.md"
~~~

Đọc lại từng phần trước khi nạp rule:

- Biểu thức tỷ lệ lỗi lấy số request 5xx chia cho tổng request trong cùng cửa sổ 5 phút. Điều kiện lưu lượng lớn hơn 1 request/giây tránh page do mẫu số quá nhỏ.
- for: 5m yêu cầu điều kiện liên tục đúng qua các lần đánh giá. Một đợt tăng lỗi ngắn hơn 5 phút sẽ không chuyển sang firing.
- Nhãn team, service, environment được giữ ổn định để grouping, route và inhibition có thể so khớp.
- Annotation runbook trỏ tới tài liệu thao tác. Trong hệ thống thật, hãy bảo đảm đường dẫn tồn tại và người trực có quyền truy cập.

Kiểm tra cú pháp và nạp rule:

~~~bash
promtool check rules alert-rules.yml
~~~

Chỉ reload Prometheus sau khi lệnh kiểm tra thành công. Mở trang Rules để xác nhận hai rule đã được nạp và trạng thái ban đầu là inactive.

## Bước 3 — Gom nhóm, định tuyến và inhibition

Tạo alertmanager.yml. Ví dụ dưới đây gom alert theo đội, dịch vụ và môi trường; mọi alert cùng nhóm sẽ được gửi trong một notification. Địa chỉ webhook là endpoint mẫu trong mạng lab, cần thay bằng gateway thử nghiệm đang chạy.

~~~yaml
route:
  receiver: default-oncall
  group_by: [team, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - 'team="commerce"'
      receiver: commerce-oncall

receivers:
  - name: default-oncall
    webhook_configs:
      - url: "http://oncall-gateway:8080/alerts"
        send_resolved: true

  - name: commerce-oncall
    webhook_configs:
      - url: "http://oncall-gateway:8080/commerce"
        send_resolved: true

inhibit_rules:
  - source_matchers:
      - 'alertname="CheckoutApiDown"'
      - 'severity="critical"'
    target_matchers:
      - 'alertname="HighErrorRate"'
    equal: [service, environment]
~~~

Ý nghĩa cấu hình:

- group_by gom các alert cùng đội, dịch vụ và môi trường vào một nhóm. Vì không đưa alertname vào khóa nhóm, CheckoutApiDown và HighErrorRate có thể nằm cùng notification group.
- group_wait cho Alertmanager một khoảng ngắn để thu thập các alert liên quan trước notification đầu tiên. group_interval điều khiển thời gian giữa các cập nhật nhóm; repeat_interval điều khiển nhắc lại khi alert vẫn còn firing.
- Route có team=commerce chuyển nhóm tới commerce-oncall. Route mặc định là đường dự phòng khi không có route con nào khớp.
- Inhibition chặn HighErrorRate khi CheckoutApiDown mức critical cùng service và environment đang firing. Alert nguồn critical vẫn được gửi.
- send_resolved: true yêu cầu webhook nhận cả cập nhật phục hồi.

Grouping kết hợp nhiều alert vào một notification; deduplication tránh gửi lặp cùng một alert fingerprint; inhibition loại bỏ notification thứ cấp khi có alert nguồn mạnh hơn. Silence là một thao tác tạm ngừng thông báo có chủ đích. Ack ghi nhận người đang xử lý. Không dùng các khái niệm này thay thế cho nhau.

Kiểm tra cấu hình và thử route:

~~~bash
amtool check-config alertmanager.yml
amtool config routes test --config.file=alertmanager.yml team=commerce service=checkout-api environment=production
~~~

Kết quả route test phải chọn commerce-oncall. Nếu phiên bản Alertmanager đang dùng yêu cầu cú pháp matcher khác, điều chỉnh theo phiên bản đó rồi chạy lại cả hai lệnh kiểm tra.

## Bước 4 — Kiểm tra rule bằng dữ liệu kiểm soát

Tạo file alert-rules.test.yml cạnh file rule để kiểm tra trường hợp tỷ lệ lỗi duy trì trên ngưỡng. Mỗi chu kỳ 30 giây, bộ đếm HTTP 200 tăng 60 và bộ đếm HTTP 500 tăng 10; tỷ lệ 5xx xấp xỉ 14,3%, lưu lượng tổng lớn hơn 1 request/giây.

~~~yaml
rule_files:
  - alert-rules.yml

evaluation_interval: 30s

tests:
  - interval: 30s
    input_series:
      - series: 'http_requests_total{service="checkout-api",environment="production",status="200"}'
        values: '0+60x20'
      - series: 'http_requests_total{service="checkout-api",environment="production",status="500"}'
        values: '0+10x20'
    alert_rule_test:
      - eval_time: 10m
        alertname: HighErrorRate
        exp_alerts:
          - exp_labels:
              severity: warning
              team: commerce
              service: checkout-api
              environment: production
            exp_annotations:
              summary: "Checkout API có tỷ lệ lỗi 5xx cao"
              description: "Tỷ lệ 5xx vượt 5% liên tục ít nhất 5 phút."
              runbook: "docs/runbooks/checkout-api-high-error-rate.md"
~~~

Chạy:

~~~bash
promtool test rules alert-rules.test.yml
~~~

Ở mốc 10 phút, rule HighErrorRate phải có một alert firing với đúng nhãn và annotation đã khai báo. Nếu kiểm thử không đạt, xem lại nhãn metric, khoảng dữ liệu đủ cho rate[5m], thời điểm bắt đầu pending và thời lượng for.

## Bước 5 — Diễn tập vòng đời đầu-cuối

Thực hiện từng tình huống trên staging. Ghi thời điểm bắt đầu bất thường, thời điểm pending, firing, gửi notification, ack, escalation và resolved. Mỗi lần thử cần lưu fingerprint để đối chiếu deduplication.

| Tình huống | Thao tác | Kết quả cần quan sát |
|---|---|---|
| A. Dao động ngắn | Đưa tỷ lệ 5xx lên 8% trong 3 phút rồi trả về bình thường | Rule vào pending, sau đó về inactive; không có page vì chưa đủ for: 5m |
| B. Lỗi kéo dài | Giữ tỷ lệ 5xx ở 12% trong ít nhất 7 phút | Rule chuyển firing sau thời gian chờ; notification được gom nhóm và route tới commerce-oncall |
| C. Không ack | Để notification ở trạng thái chưa xác nhận | Hệ thống trực escalation sang người dự phòng sau 5 phút và tiếp tục theo chính sách phút thứ 10 |
| D. Có ack | Lặp lại B, người trực xác nhận trong SLA | Incident chuyển sang acknowledged/đang xử lý và ngừng escalation chưa cần thiết; alert rule vẫn firing khi điều kiện còn đúng |
| E. Dịch vụ mất kết nối | Cho up{job="checkout-api",environment="production"} bằng 0 liên tục ít nhất 1 phút, đồng thời giữ lỗi 5xx | CheckoutApiDown critical firing; HighErrorRate cùng dịch vụ/môi trường bị inhibition; cảnh báo nguồn critical vẫn tới đội trực |
| F. Phục hồi | Khôi phục target và đưa tỷ lệ 5xx xuống dưới ngưỡng | Rule hết firing; Alertmanager gửi resolved qua webhook; người trực xác minh metric và kiểm tra chức năng trước khi đóng incident |

Trong tình huống C và D, kiểm tra chính sách escalation ở hệ thống trực. repeat_interval: 4h của Alertmanager là nhịp gửi lại notification khi alert còn firing; nó không phải ack timeout 5 phút. Gateway nên cập nhật cùng incident theo fingerprint để notification lặp không tạo nhiều incident hoặc page độc lập. Kiểm tra rõ cách hệ thống trực xử lý notification lặp sau khi đã ack.

Ở tình huống F, không đóng incident chỉ vì nhận được resolved. Xác minh tỷ lệ lỗi, lưu lượng, trạng thái target và một giao dịch checkout thử nghiệm trong khoảng quan sát tối thiểu 10 phút. Nếu lỗi quay lại, ghi nhận lần tái phát và mở lại hoặc tạo incident theo chính sách của đội.

## Bước 6 — Thực hành theo runbook

Với alert HighErrorRate, người trực thực hiện theo thứ tự:

1. Mở dashboard của checkout-api, xác nhận môi trường, thời điểm bắt đầu và tỷ lệ 5xx hiện tại. Kiểm tra lưu lượng để loại trừ mẫu quá nhỏ.
2. Đối chiếu log theo request ID và mã 5xx; tìm thay đổi gần thời điểm cảnh báo như lần triển khai, cấu hình hoặc feature flag.
3. Kiểm tra dependency liên quan tới checkout như database, payment gateway và hàng đợi. Xác định lỗi tập trung ở một dependency hay toàn bộ service.
4. Chọn biện pháp giảm ảnh hưởng theo quy trình đã phê duyệt, chẳng hạn rollback bản phát hành gần nhất hoặc tắt feature flag có liên quan. Ghi rõ người thực hiện và thời điểm.
5. Theo dõi lại error ratio, latency, traffic và synthetic checkout. Chỉ xác nhận phục hồi khi các tín hiệu ổn định và giao dịch thử nghiệm thành công.
6. Cập nhật incident: nguyên nhân đã xác định, hành động giảm thiểu, bằng chứng phục hồi, alert fingerprint và việc cần theo dõi sau sự cố.

Runbook phải chỉ ra dashboard, truy vấn, log, dependency, người chịu trách nhiệm và bước escalation. Nếu annotation trỏ tới file không tồn tại hoặc người trực không có quyền truy cập, coi đó là lỗi của đường truyền cảnh báo và sửa trước khi đưa rule vào production.

## Bước 7 — Đánh giá kết quả và lưu bằng chứng

Hoàn thành bảng nghiệm thu sau khi chạy đủ tình huống:

| Hạng mục | Bằng chứng cần lưu | Tiêu chí đạt |
|---|---|---|
| Ngưỡng và thời gian chờ | Ảnh/trích xuất trạng thái rule, kết quả promtool | Tình huống ngắn không page; tình huống kéo dài chuyển firing đúng thời điểm |
| Grouping và dedup | Payload notification, group key và fingerprint | Alert liên quan được gom; cùng fingerprint không tạo incident trùng |
| Inhibition | Payload khi cả hai alert cùng firing | Alert critical được gửi; alert warning mục tiêu bị chặn |
| Routing | Kết quả amtool và log webhook | Nhãn team=commerce đi tới commerce-oncall |
| Ack và escalation | Timeline của hệ thống trực | Không ack thì escalation theo SLA; ack ghi đúng người và dừng escalation theo chính sách |
| Phục hồi | Resolved payload, dashboard và kết quả synthetic checkout | Có thông báo resolved và bằng chứng dịch vụ hoạt động ổn định |
| Runbook | Đường dẫn và quyền truy cập | Người trực mở được tài liệu và làm theo được các bước |

Một lần diễn tập chỉ đạt khi có thể lần theo toàn bộ chuỗi **metric → rule → Alertmanager → receiver → người trực → ack/escalation → resolved → xác minh**. Nếu notification không tới nơi, hãy xác định điểm đứt trong chuỗi bằng timestamp và fingerprint thay vì chỉ tăng mức severity.

## Câu hỏi tự kiểm tra

1. Điều gì xảy ra khi tỷ lệ lỗi vượt 5% trong 3 phút rồi trở lại bình thường? Vì sao chưa có page?
2. pending khác acknowledged ở thành phần nào và bộ đếm thời gian nào điều khiển mỗi trạng thái?
3. Khi CheckoutApiDown và HighErrorRate cùng firing, điều kiện equal trong inhibition bảo đảm điều gì?
4. Vì sao repeat_interval không thể thay thế ack timeout của hệ thống trực?
5. Những bằng chứng nào cần có trước khi đóng incident sau resolved?

Bạn hoàn thành bài lab khi trả lời được năm câu hỏi trên bằng kết quả quan sát từ môi trường thử nghiệm và lưu đủ bằng chứng trong bảng nghiệm thu.
