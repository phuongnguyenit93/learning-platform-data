# Thiết kế cảnh báo burn rate với nhiều cửa sổ

## Mục tiêu thực hành

Trong bài lab này, bạn sẽ thiết kế một bộ cảnh báo dựa trên tốc độ tiêu thụ error budget (burn rate) cho API checkout. Khi hoàn thành, bạn có thể:

- Tính burn rate từ SLI và SLO, đồng thời quy đổi mức burn rate thành phần trăm error budget bị tiêu thụ.
- Chọn cặp cửa sổ dài và ngắn để phát hiện sự cố nhanh, sự cố kéo dài và xu hướng suy giảm chậm.
- Viết recording rule và alert rule Prometheus để chỉ phát cảnh báo khi cả hai cửa sổ cùng vượt ngưỡng.
- Định tuyến cảnh báo tới đội trực, gom nhóm các cảnh báo liên quan và kiểm thử hành vi khi lỗi bắt đầu, tiếp diễn và hồi phục.

## Bối cảnh và giả định

Bạn đang vận hành API checkout. SLO về tính sẵn sàng được đặt ở mức **99,9% trong cửa sổ trượt 30 ngày**. SLI được tính theo request:

- Request đủ điều kiện được tính vào mẫu số.
- Request thất bại do lỗi phía dịch vụ, lỗi upstream hoặc timeout ảnh hưởng tới người dùng được tính vào tử số lỗi.
- Lỗi đầu vào do người dùng như HTTP 4xx chỉ được tính là lỗi nếu định nghĩa SLI của sản phẩm quy định như vậy. Hãy thống nhất định nghĩa trước khi viết truy vấn.

Giả sử hệ thống xuất counter Prometheus tên **http_requests_total**, có nhãn **service** và **outcome**. Giá trị **outcome="error"** đại diện cho request lỗi; tổng request được tính bằng mọi giá trị outcome. Trong ví dụ, counter lỗi được khởi tạo cho từng service kể cả khi giá trị bằng 0, để truy vấn không mất chuỗi thời gian khi chưa có lỗi.

Nếu tên metric hoặc nhãn trong hệ thống của bạn khác, hãy thay chúng trong toàn bộ recording rule và giữ nguyên ý nghĩa của tử số, mẫu số. Không trộn request tổng hợp với request người dùng trong cùng một SLI.

## Hiểu và tính burn rate

Với SLO 99,9%:

- Tỷ lệ lỗi cho phép là **1 - 0,999 = 0,001**, tương đương 0,1%.
- Error budget trong 30 ngày là 0,1% tổng request đủ điều kiện.
- Burn rate cho biết hệ thống đang tiêu thụ error budget nhanh gấp bao nhiêu lần tốc độ cho phép.

Công thức:

~~~text
error_ratio = số request lỗi / tổng request đủ điều kiện
allowed_error_ratio = 1 - SLO
burn_rate = error_ratio / allowed_error_ratio
budget_consumed = burn_rate × thời_gian_quan_sát / thời_gian_SLO
burn_rate_target = phần_error_budget_muốn_dùng × thời_gian_SLO / cửa_sổ_dài
error_ratio_threshold = burn_rate_target × allowed_error_ratio
~~~

Với cửa sổ SLO 30 ngày, thời gian SLO là 720 giờ. Ví dụ, burn rate 14,4x nghĩa là hệ thống đang tiêu thụ error budget nhanh gấp 14,4 lần tốc độ cho phép. Nếu tốc độ đó kéo dài một giờ, hệ thống sẽ dùng khoảng 2% ngân sách của cả kỳ SLO:

**14,4 × 1 giờ / 720 giờ = 0,02 = 2%**.

Phép quy đổi theo thời gian giả định lưu lượng tương đối ổn định. Với SLO tính theo request và traffic biến động mạnh, hãy tính lượng budget đã dùng trực tiếp từ số request lỗi chia cho ngân sách request của kỳ SLO; không suy ra mức tiêu thụ thực tế chỉ từ số giờ.

## Chọn các cặp cửa sổ

Mỗi cảnh báo dùng hai cửa sổ:

- **Cửa sổ dài** đo mức độ ảnh hưởng đã tích lũy và xác định sự cố có đủ nghiêm trọng hay không.
- **Cửa sổ ngắn** xác nhận lỗi vẫn đang xảy ra gần thời điểm hiện tại. Nó giúp tránh đánh thức đội trực vì một sự cố cũ đã kết thúc.

Điều kiện phát cảnh báo là cửa sổ dài **và** cửa sổ ngắn đều vượt cùng ngưỡng burn rate. Chỉ một cửa sổ vượt ngưỡng thì chưa đủ.

Với SLO 30 ngày, có thể bắt đầu bằng ba mức sau:

| Mức xử lý | Error budget dự kiến tiêu thụ | Cửa sổ dài / ngắn | Burn rate | Ngưỡng tỷ lệ lỗi với SLO 99,9% |
|---|---:|---:|---:|---:|
| Page nhanh | 2% trong 1 giờ | 1h / 5m | 14,4x | 1,44% |
| Page kéo dài | 5% trong 6 giờ | 6h / 30m | 6x | 0,6% |
| Ticket xu hướng chậm | 10% trong 3 ngày | 3d / 6h | 1x | 0,1% |

Các giá trị được tính như sau:

- **2% × 720h / 1h = 14,4x**.
- **5% × 720h / 6h = 6x**.
- **10% × 720h / 72h = 1x**.

Đây là điểm khởi đầu cho SLO 30 ngày, không phải ngưỡng dùng chung cho mọi dịch vụ. Nếu kỳ SLO, mức độ quan trọng, lưu lượng hoặc khả năng phản ứng của đội thay đổi, hãy tính lại ngưỡng. Với SLO theo tháng lịch, thời lượng kỳ có thể khác 720 giờ.

## Thực hành 1: tạo recording rule

Tạo file rule cho Prometheus hoặc bổ sung vào nhóm rule SLO hiện có. Các biểu thức dưới đây tính tỷ lệ lỗi theo service. **rate()** được áp dụng cho từng counter trước khi cộng để xử lý counter reset đúng cách.

~~~yaml
groups:
  - name: checkout-burn-rate-recording
    interval: 30s
    rules:
      - record: service:sli_error_ratio:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout", outcome="error"}[5m])
          )
          /
          sum by (service) (
            rate(http_requests_total{service="checkout"}[5m])
          )

      - record: service:sli_error_ratio:rate30m
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout", outcome="error"}[30m])
          )
          /
          sum by (service) (
            rate(http_requests_total{service="checkout"}[30m])
          )

      - record: service:sli_error_ratio:rate1h
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout", outcome="error"}[1h])
          )
          /
          sum by (service) (
            rate(http_requests_total{service="checkout"}[1h])
          )

      - record: service:sli_error_ratio:rate6h
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout", outcome="error"}[6h])
          )
          /
          sum by (service) (
            rate(http_requests_total{service="checkout"}[6h])
          )

      - record: service:sli_error_ratio:rate3d
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout", outcome="error"}[3d])
          )
          /
          sum by (service) (
            rate(http_requests_total{service="checkout"}[3d])
          )
~~~

Kiểm tra các truy vấn trên Prometheus:

1. Mở biểu đồ cho **service:sli_error_ratio:rate5m** và xác nhận giá trị nằm trong khoảng từ 0 đến 1.
2. So sánh tử số với tổng request trên cùng một khoảng thời gian để xác nhận metric không đếm trùng hoặc bỏ sót request.
3. Khi không có lỗi, xác nhận counter lỗi vẫn tồn tại với giá trị rate bằng 0. Nếu chuỗi lỗi không tồn tại cho tới khi có lỗi đầu tiên, recording rule có thể trả về no data thay vì 0; hãy khởi tạo chuỗi metric hoặc bổ sung phép bù 0 có ghép nhãn theo service.
4. Khi không có request, mẫu số bằng 0. Không diễn giải kết quả đó thành tỷ lệ lỗi bằng 0; hãy có cảnh báo riêng cho telemetry hoặc lưu lượng không có dữ liệu và xác định cách xử lý theo đặc điểm dịch vụ.

## Thực hành 2: tạo alert rule nhiều cửa sổ

Thêm nhóm alert rule sau vào cùng file hoặc file rule được Prometheus nạp. Mỗi biểu thức ghép hai recording rule bằng **and on (service)**, do đó cảnh báo chỉ tồn tại khi cả hai cửa sổ của cùng service đều vượt ngưỡng.

~~~yaml
  - name: checkout-burn-rate-alerts
    rules:
      - alert: CheckoutFastBurn
        expr: |
          (
            service:sli_error_ratio:rate1h{service="checkout"} > 0.0144
          )
          and on (service)
          (
            service:sli_error_ratio:rate5m{service="checkout"} > 0.0144
          )
        for: 2m
        labels:
          service: checkout
          team: checkout
          severity: page
        annotations:
          summary: "Checkout đang tiêu thụ error budget rất nhanh"
          description: "Tỷ lệ lỗi ở cả cửa sổ 1h và 5m đều vượt 1,44%. Kiểm tra mức ảnh hưởng tới người dùng và bắt đầu runbook checkout."
          runbook: "checkout/availability-burn-rate"

      - alert: CheckoutSustainedBurn
        expr: |
          (
            service:sli_error_ratio:rate6h{service="checkout"} > 0.006
          )
          and on (service)
          (
            service:sli_error_ratio:rate30m{service="checkout"} > 0.006
          )
        for: 5m
        labels:
          service: checkout
          team: checkout
          severity: page
        annotations:
          summary: "Checkout đang tiêu thụ error budget kéo dài"
          description: "Tỷ lệ lỗi ở cả cửa sổ 6h và 30m đều vượt 0,6%. Kiểm tra xu hướng và các thay đổi gần đây."
          runbook: "checkout/availability-burn-rate"

      - alert: CheckoutSlowBurn
        expr: |
          (
            service:sli_error_ratio:rate3d{service="checkout"} > 0.001
          )
          and on (service)
          (
            service:sli_error_ratio:rate6h{service="checkout"} > 0.001
          )
        for: 15m
        labels:
          service: checkout
          team: checkout
          severity: ticket
        annotations:
          summary: "Checkout đang tiêu thụ error budget chậm nhưng liên tục"
          description: "Tỷ lệ lỗi ở cả cửa sổ 3d và 6h đều vượt 0,1%. Tạo công việc điều tra trước khi error budget tiếp tục suy giảm."
          runbook: "checkout/availability-burn-rate"
~~~

Các giá trị **for** ở trên là ví dụ để ổn định tín hiệu. Hãy điều chỉnh theo chu kỳ đánh giá, thời gian phản ứng và quy trình trực của đội. **for** không thay thế hai cửa sổ: nó yêu cầu biểu thức đã đúng tiếp tục đúng thêm một khoảng thời gian trước khi alert chuyển sang firing.

Trong ví dụ, recording rule và alert rule nằm ở hai group nên Prometheus có thể đánh giá chúng độc lập; alert có thể đọc mẫu recording từ chu kỳ trước và có thêm độ trễ khoảng một chu kỳ đánh giá. Nếu cần đánh giá tuần tự trong cùng chu kỳ, đặt alert rules ngay sau recording rules trong cùng một group và giữ chúng theo đúng thứ tự đó.

## Thực hành 3: định tuyến và gom nhóm

Định tuyến hai mức page tới đội trực checkout và mức ticket tới hàng đợi công việc. Ví dụ cấu hình Alertmanager:

~~~yaml
route:
  receiver: default
  group_by: [alertname, service, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 2h
  routes:
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall
    - matchers:
        - service="checkout"
        - severity="ticket"
      receiver: checkout-ticket

inhibit_rules:
  - source_matchers:
      - severity="page"
    target_matchers:
      - severity="ticket"
    equal: [service]
~~~

Trong cấu hình này, **group_by** gom các alert cùng tên, service và cluster để đội trực nhận một nhóm sự cố thay vì nhiều thông báo rời rạc. Quy tắc inhibition tạm ẩn ticket của cùng service khi đã có page đang firing; ticket vẫn có thể xuất hiện lại sau khi page được giải quyết nếu điều kiện ticket còn đúng. Chỉ dùng inhibition khi page thực sự bao phủ cùng phạm vi tác động; nếu các alert phản ánh các lỗi độc lập, hãy thêm nhãn phân biệt vào **equal**.

Đảm bảo các receiver **checkout-oncall**, **checkout-ticket** và **default** đã được khai báo trong phần **receivers** của cấu hình Alertmanager. Thay runbook mẫu bằng đường dẫn runbook thật của đội.

## Thực hành 4: kiểm thử hành vi

Chạy kiểm tra cú pháp trước khi nạp rule:

~~~bash
promtool check rules alerting-rules.yml
amtool check-config alertmanager.yml
~~~

Sau đó kiểm thử trong môi trường staging hoặc bằng dữ liệu time series mô phỏng. Không tạo lỗi có chủ ý trên production để thử cảnh báo. Dùng cùng lưu lượng request ở mẫu số khi so sánh tỷ lệ lỗi.

| Tình huống | Dữ liệu mô phỏng | Kết quả mong đợi |
|---|---|---|
| Bình thường | Tỷ lệ lỗi ổn định ở 0,05% | Không có alert burn rate; burn rate khoảng 0,5x |
| Burn nhanh | Tỷ lệ lỗi duy trì ở 3% đủ lâu để cửa sổ 1h vượt ngưỡng | **CheckoutFastBurn** firing khi cả 1h và 5m vượt 1,44% |
| Spike ngắn | 50% request lỗi trong 1 phút, phần còn lại của cửa sổ 1h khỏe mạnh | Cửa sổ 5m có thể vượt ngưỡng nhưng cửa sổ 1h chưa vượt 1,44%; không page |
| Burn kéo dài | Tỷ lệ lỗi duy trì ở 0,8% đủ lâu để cửa sổ 6h vượt ngưỡng | **CheckoutSustainedBurn** firing khi cả 6h và 30m vượt 0,6% |
| Burn chậm | Tỷ lệ lỗi duy trì ở 0,2% đủ lâu để cửa sổ 3d và 6h vượt ngưỡng | **CheckoutSlowBurn** firing và tạo ticket |
| Hồi phục | Dừng phát sinh lỗi sau khi alert đã firing | Cửa sổ ngắn giảm xuống dưới ngưỡng trước; điều kiện AND mất hiệu lực và alert được resolve dù cửa sổ dài còn lưu dấu sự cố |

Lưu ý rằng cửa sổ dài cần đủ dữ liệu tích lũy. Khi mới bắt đầu phát lỗi, ngưỡng 1h hoặc 6h có thể chưa vượt ngay cả khi tỷ lệ lỗi tức thời rất cao. Hãy chờ cửa sổ dài phản ánh đủ mức tiêu thụ budget hoặc nạp dữ liệu kiểm thử có lịch sử phù hợp.

Trong mỗi lần kiểm thử, xác minh đủ bốn điểm:

1. Giá trị recording rule khớp với phép tính độc lập từ số request lỗi và tổng request.
2. Alert chỉ firing khi cả cửa sổ dài và cửa sổ ngắn cùng vượt đúng ngưỡng.
3. Alert có nhãn **service**, **team**, **severity** để Alertmanager định tuyến đúng receiver và gom nhóm đúng phạm vi.
4. Khi tín hiệu hồi phục, alert được resolve; thông báo chứa tóm tắt, mức ảnh hưởng cần kiểm tra và đường dẫn runbook có thể truy cập.

## Hoàn thành bài lab

Lưu lại các bằng chứng sau trong kết quả thực hành của bạn:

- Định nghĩa SLI và SLO của service, gồm quy tắc xác định request lỗi.
- Bảng tính ba ngưỡng burn rate và lý do chọn cửa sổ dài/ngắn.
- Recording rule và alert rule đã được **promtool check rules** chấp nhận.
- Cấu hình định tuyến, grouping và inhibition đã được **amtool check-config** chấp nhận.
- Kết quả kiểm thử cho tình huống bình thường, burn nhanh, spike ngắn, burn chậm và hồi phục.
- Runbook được gắn vào alert và nêu rõ cách xác định tác động, kiểm tra thay đổi gần đây, khoanh vùng dependency, giảm lỗi và cập nhật tình trạng sự cố.

Bạn hoàn thành khi có thể giải thích vì sao một spike ngắn không đủ điều kiện page, vì sao một lỗi kéo dài làm tiêu thụ error budget dù tỷ lệ lỗi không quá cao, và cách hai cửa sổ phối hợp để cảnh báo đúng lúc cho đội chịu trách nhiệm.
