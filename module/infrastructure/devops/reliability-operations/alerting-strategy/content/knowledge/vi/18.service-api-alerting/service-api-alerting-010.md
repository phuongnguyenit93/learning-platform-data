# Tránh gọi trực cho mọi lỗi riêng lẻ không ảnh hưởng mục tiêu

Một API có thể ghi nhận hàng nghìn lỗi trong log mỗi ngày mà vẫn đáp ứng mục tiêu độ tin cậy đã cam kết. Một request riêng lẻ có thể thất bại do dữ liệu đầu vào không hợp lệ, client ngắt kết nối, retry, timeout ở một dependency hoặc một trường hợp biên đã được xử lý. Nếu mỗi lỗi đều tạo một cuộc gọi hoặc page tới người trực, đội vận hành sẽ nhanh chóng bị quá tải và khó nhận ra sự cố thực sự ảnh hưởng người dùng.

Trong `DEVOPS_ALERTING_STRATEGY`, cảnh báo cần gắn với sức khỏe dịch vụ, SLI/SLO và khả năng hành động. Bài học này hướng dẫn cách chuyển từ việc cảnh báo từng lỗi riêng lẻ sang theo dõi tín hiệu tổng hợp có ý nghĩa: tỷ lệ lỗi, số lượng request bị ảnh hưởng, hành trình quan trọng, phân khúc người dùng và tốc độ tiêu thụ error budget. Mục tiêu là chỉ page khi có dấu hiệu đủ mạnh cho thấy mục tiêu dịch vụ đang bị đe dọa hoặc một sự kiện đặc biệt cần phản ứng tức thời.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt lỗi riêng lẻ trong log với triệu chứng đủ điều kiện tạo page.
- Chọn SLI phản ánh kết quả người dùng thay vì chỉ đếm exception hoặc HTTP 5xx.
- Kết hợp tỷ lệ lỗi với số lượng request tối thiểu để tránh page do mẫu quá nhỏ.
- Phân đoạn theo service, operation, region hoặc nhóm khách hàng để không che khuất tác động cục bộ.
- Dùng error budget và multi-window burn rate để quyết định khi nào cần đánh thức người trực.
- Định tuyến lỗi ít ảnh hưởng tới log, dashboard, ticket hoặc báo cáo thay vì gọi trực.
- Nhận biết các ngoại lệ nghiêm trọng vẫn cần page dù chỉ xảy ra một lần.
- Kiểm thử rule, grouping và routing để giảm alert fatigue mà không bỏ sót sự cố.

## 1. Lỗi riêng lẻ không đồng nghĩa với sự cố dịch vụ

### Một request lỗi là một sự kiện, chưa chắc là một vấn đề cần page

API production thường gặp các lỗi như:

- Client đóng kết nối trước khi server hoàn tất response.
- Request chứa dữ liệu không hợp lệ hoặc thiếu trường bắt buộc.
- Một lần gọi dependency timeout nhưng retry thành công.
- Người dùng gửi lại thao tác đã hoàn tất và nhận response conflict hợp lệ.
- Một request bị từ chối do quota hoặc rate limit đã được công bố.
- Một worker bỏ qua message lỗi định dạng và đưa message vào dead-letter queue theo thiết kế.

Những sự kiện này vẫn cần được ghi log hoặc đo đếm để điều tra xu hướng. Nhưng nếu chúng không làm suy giảm kết quả người dùng, không tiêu thụ SLO đáng kể và không yêu cầu hành động tức thời, việc gọi người trực cho từng sự kiện là không phù hợp.

Ví dụ: một API nhận 100.000 request trong 5 phút và có 20 request 5xx. Tỷ lệ lỗi là 0,02%. Nếu các request này thuộc client thử nghiệm hoặc retry đã phục hồi, một page có thể không mang lại hành động hữu ích. Ngược lại, một tỷ lệ lỗi nhỏ ở thao tác xác nhận thanh toán có thể gây hậu quả lớn nếu các giao dịch bị ghi sai hoặc không thể đối soát. Cần hiểu ý nghĩa nghiệp vụ trước khi quyết định.

### Phân biệt bốn lớp xử lý

| Lớp | Mục đích | Ví dụ | Kênh phù hợp |
|---|---|---|---|
| Event / log | Lưu bằng chứng của từng request hoặc exception | Request ID, error code, stack trace | Log search, trace, event store |
| Metric / dashboard | Theo dõi tần suất và xu hướng theo thời gian | Số 5xx/phút, tỷ lệ timeout, lỗi theo endpoint | Dashboard, metric alert nội bộ |
| Ticket / warning | Giao việc điều tra khi lỗi lặp lại hoặc có xu hướng xấu nhưng chưa cần phản ứng ngay | Một loại lỗi tăng đều trong giờ làm việc | Ticket, chat nhóm, email digest |
| Page / gọi trực | Đánh thức người có trách nhiệm vì tác động đang xảy ra hoặc sắp vượt giới hạn | SLO fast burn, hành trình cốt lõi lỗi diện rộng | On-call app, push, voice theo escalation policy |

Không phải mọi log đều cần metric, không phải mọi metric đều cần alert và không phải mọi alert đều cần page. Mỗi lớp nên có tiêu chí và owner rõ ràng.

## 2. Bắt đầu từ mục tiêu dịch vụ và kết quả người dùng

### Định nghĩa điều gì thực sự cần bảo vệ

Trước khi đặt rule, xác định hành trình hoặc kết quả mà dịch vụ cam kết:

- Người dùng có thể đăng nhập và truy cập tài khoản không?
- Một giao dịch hợp lệ có được tạo và xác nhận chính xác không?
- API có trả kết quả trong thời gian mục tiêu không?
- Message có được xử lý trước deadline không?
- Dữ liệu có được ghi bền vững và không bị trùng hoặc mất không?

SLI nên phản ánh kết quả đó. Ví dụ, `checkout transaction success ratio` có thể có ý nghĩa hơn tổng số exception của các pod checkout. Với một API, SLI có thể là tỷ lệ request hợp lệ hoàn thành thành công trong latency objective. Với worker, SLI có thể là tỷ lệ job hoàn tất đúng hạn.

### Chọn mẫu số đúng

Một tỷ lệ lỗi cần có mẫu số phù hợp. Nếu đo tỷ lệ request 5xx trên mọi request, hãy xác định rõ request nào hợp lệ và có thuộc phạm vi SLO hay không. Có thể cần loại trừ health check, request nội bộ, traffic thử nghiệm hoặc lỗi client mà dịch vụ không chịu trách nhiệm, theo định nghĩa SLI đã thống nhất.

Không loại bỏ lỗi chỉ để làm tỷ lệ đẹp hơn. Mọi bộ lọc phải phản ánh ranh giới trách nhiệm và mục tiêu dịch vụ. Nếu lỗi do dependency vẫn khiến người dùng không hoàn thành được hành trình mà dịch vụ cam kết, nó thường vẫn cần được tính vào SLI của hành trình đó.

### Một lỗi hiếm có thể có tác động lớn

Tổng hợp theo toàn service có thể che khuất một operation hoặc tenant quan trọng. Hãy phân đoạn khi sự khác biệt có ý nghĩa:

- Operation cốt lõi như `place-order` hoặc `confirm-payment`.
- Region hoặc zone có thể bị lỗi độc lập.
- Nhóm khách hàng hoặc tenant có cam kết riêng.
- Loại giao dịch có yêu cầu tính đúng đắn cao.
- Phiên bản ứng dụng hoặc client cụ thể.

Không tạo page cho mọi tổ hợp label. Chỉ duy trì phân đoạn có owner và hành động khác nhau. Tránh đưa request ID, user ID hoặc trace ID vào labels vì cardinality cao; dùng log và trace để truy ngược từng sự kiện.

## 3. Dùng tỷ lệ lỗi và số lượng request cùng nhau

### Vì sao tỷ lệ ở traffic thấp dễ gây nhiễu?

Khi một API chỉ nhận 2 request trong một khoảng thời gian và một request thất bại, tỷ lệ lỗi là 50%. Tỷ lệ nhìn có vẻ nghiêm trọng nhưng mẫu quá nhỏ để kết luận dịch vụ đang suy giảm diện rộng. Ngược lại, một tỷ lệ 0,5% trên hàng triệu request có thể tương ứng hàng nghìn người dùng bị ảnh hưởng.

Do đó, nhiều rule page cần xem cả:

1. Tỷ lệ lỗi vượt ngưỡng.
2. Số lượng request hợp lệ đủ lớn để kết quả có ý nghĩa.
3. Điều kiện tồn tại đủ lâu hoặc burn rate đủ cao.
4. Phạm vi operation/region/tenant có liên quan tới mục tiêu.

Ngưỡng traffic tối thiểu phải được hiệu chỉnh theo lưu lượng thực tế. Với dịch vụ ít traffic, một minimum request count cứng có thể khiến sự cố thật bị bỏ qua; khi đó nên dùng synthetic check, sự kiện nghiệp vụ hoặc cửa sổ thời gian dài hơn để có đủ mẫu.

### Ví dụ PromQL có traffic guard

Giả sử metric `http_requests_total` có labels `service`, `environment`, `region`, `operation` và `code`. Rule dưới đây page khi tỷ lệ 5xx vượt 5%, đồng thời có hơn 10 request/giây trong cùng phạm vi:

```yaml
groups:
  - name: checkout-page-rules
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (service, environment, region, operation) (
              rate(http_requests_total{
                service="checkout",
                code=~"5.."
              }[5m])
            )
            /
            sum by (service, environment, region, operation) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.05
          and on (service, environment, region, operation)
          sum by (service, environment, region, operation) (
            rate(http_requests_total{service="checkout"}[5m])
          ) > 10
        for: 3m
        labels:
          severity: page
          team: commerce
        annotations:
          summary: "Checkout error ratio exceeds 5% with sufficient traffic"
          description: >-
            The 5xx ratio is above 5% over the last 5 minutes and request
            rate is above 10 requests/second. Check the checkout SLI dashboard.
```

Đây là ví dụ minh họa, cần điều chỉnh theo tên metric và labels thực tế. Điều kiện `> 10` là request/giây, không phải tổng request trong cửa sổ. Nếu dịch vụ có traffic thấp hơn, ngưỡng này có thể không phù hợp. Cần xử lý mẫu số bằng không và missing series riêng; không diễn giải no-data thành tỷ lệ lỗi bằng 0.

### Cẩn thận với ngưỡng tuyệt đối

Một rule như “page khi có hơn 100 lỗi” có thể phù hợp với API lớn nhưng bỏ qua API ít traffic. Một rule chỉ dùng tỷ lệ có thể nhạy quá mức khi mẫu nhỏ. Dùng cả tỷ lệ và volume khi thích hợp, sau đó kiểm tra các trường hợp:

- Traffic thấp nhưng mọi request đều lỗi.
- Traffic cao với tỷ lệ lỗi nhỏ nhưng số người dùng bị ảnh hưởng lớn.
- Một operation quan trọng có ít request nhưng hậu quả nghiêm trọng.
- Traffic về 0 do exporter hoặc service discovery hỏng.

Không có một ngưỡng volume dùng được cho mọi endpoint. Xây ngưỡng theo baseline, SLO và mức độ quan trọng của hành trình.

## 4. Dùng SLO và error budget để quyết định page

### Alert khi mục tiêu dịch vụ bị đe dọa

Với SLO 99,9% successful valid requests, error budget là 0,1% request hợp lệ trong cửa sổ SLO. Một lỗi riêng lẻ có thể không đáng page; nhưng khi tỷ lệ lỗi tăng đủ nhanh, error budget sẽ bị tiêu thụ nhanh và mục tiêu có nguy cơ không đạt.

Burn rate được tính khái quát như sau:

\[
\text{Burn rate} = \frac{\text{Tỷ lệ sự kiện xấu quan sát được}}{\text{Tỷ lệ lỗi cho phép theo SLO}}
\]

Với SLO 99,9%, tỷ lệ lỗi cho phép là 0,1%. Nếu tỷ lệ lỗi quan sát là 1,44%, burn rate là 14,4x. Nếu duy trì burn rate 14,4x trong một giờ trên SLO 30 ngày, mức tiêu thụ tương đương khoảng 2% error budget của cả cửa sổ.

### Multi-window burn-rate alert

Một page fast-burn thường yêu cầu điều kiện vượt ngưỡng trên cả cửa sổ dài và ngắn. Cửa sổ dài xác nhận tác động đủ bền; cửa sổ ngắn giúp phát hiện sự cố vẫn đang diễn ra và tránh page trễ sau khi đã phục hồi.

Ví dụ với SLO 99,9%:

```yaml
groups:
  - name: checkout-slo-alerts
    rules:
      - alert: CheckoutSLOFastBurn
        expr: |
          slo:checkout_error_budget_burn_rate:1h > 14.4
          and on (service, environment)
          slo:checkout_error_budget_burn_rate:5m > 14.4
        for: 2m
        labels:
          severity: page
          service: checkout
          team: commerce
        annotations:
          summary: "Checkout is consuming error budget at a fast rate"
          description: >-
            Burn rate exceeds 14.4x in both the 1-hour and 5-minute windows.
            Verify user impact and follow the checkout SLO runbook.
```

Các recording rule trong ví dụ là tên minh họa; cần định nghĩa chúng từ SLI thực tế. Không sao chép rule nếu chưa xác nhận cửa sổ SLO, tỷ lệ sự kiện xấu, nhãn và semantics của metric. Multi-window burn-rate giúp page theo tác động mục tiêu thay vì từng request lỗi.

### Tách page, ticket và theo dõi

| Điều kiện | Phản ứng thường phù hợp |
|---|---|
| Fast burn trên cửa sổ dài và ngắn, ảnh hưởng hành trình quan trọng | Page người trực |
| Suy giảm kéo dài nhưng burn rate thấp, còn trong error budget | Ticket hoặc warning có owner và deadline |
| Một loại exception tăng dần nhưng SLI chưa suy giảm | Dashboard, log alert hoặc ticket điều tra |
| Một request lỗi đơn lẻ, đã retry thành công, không ảnh hưởng kết quả | Log/trace; không page |
| Dữ liệu quan sát bị mất hoặc stale | Alert riêng cho telemetry pipeline |
| Lỗi correctness, mất dữ liệu hoặc sự kiện bảo mật nghiêm trọng đã xác nhận | Kích hoạt quy trình khẩn cấp theo chính sách, dù số lượng thấp |

Mục tiêu không phải giảm page bằng mọi giá. Mục tiêu là dùng page cho điều kiện đòi hỏi phản ứng đồng bộ và có hành động rõ ràng.

## 5. Phân biệt lỗi kỹ thuật với lỗi làm hỏng mục tiêu

### Phân loại theo kết quả cuối cùng

Một request có thể trả 5xx nhưng được client retry và hoàn tất thành công. Ngược lại, server có thể trả 200 nhưng nghiệp vụ thất bại sau đó hoặc ghi dữ liệu sai. Vì vậy:

- Theo dõi request-level error để chẩn đoán kỹ thuật.
- Theo dõi transaction/job success để đo kết quả nghiệp vụ.
- Theo dõi latency theo percentile để phát hiện trải nghiệm chậm.
- Theo dõi correctness và durability nếu mục tiêu bao gồm tính đúng đắn dữ liệu.
- Xác định rõ retry nào được tính là một lần thử và lần nào là một hành trình người dùng.

Nếu SLO được định nghĩa theo transaction thành công, đừng dùng tỷ lệ HTTP 5xx làm đại diện duy nhất. Có thể giữ 5xx như một tín hiệu nguyên nhân hoặc cảnh báo nội bộ, trong khi page dựa trên transaction success SLI.

### Xác định lỗi có thể bỏ qua hay cần xử lý

| Tình huống | Xử lý gợi ý | Lý do |
|---|---|---|
| Một client gửi payload không hợp lệ và nhận 400 đúng hợp đồng | Log/metric, không page | API đã từ chối đúng quy tắc |
| Một request timeout nhưng retry hoàn tất và không tạo giao dịch trùng | Theo dõi metric; không page nếu SLI ổn định | Người dùng vẫn đạt kết quả cuối cùng |
| Một số 5xx rải rác, tỷ lệ thấp, không ảnh hưởng SLO | Dashboard hoặc ticket theo xu hướng | Chưa có bằng chứng cần đánh thức người trực |
| Tỷ lệ lỗi tăng trên operation thanh toán và transaction success giảm | Page theo SLO/impact | Hành trình cốt lõi đang suy giảm |
| Một giao dịch có nguy cơ ghi sai hoặc mất dữ liệu | Escalate theo quy trình nghiêm trọng | Hậu quả lớn dù chỉ có một sự kiện |
| Một region có lỗi cao nhưng tỷ lệ tổng toàn cầu còn thấp | Alert theo region nếu có user impact | Aggregation toàn cầu có thể che blast radius cục bộ |

### Ngoại lệ cần page dù chỉ một sự kiện

Không áp dụng nguyên tắc “một lỗi không page” một cách máy móc. Một sự kiện đơn lẻ vẫn có thể yêu cầu phản ứng khẩn cấp nếu nó cho thấy:

- Mất hoặc hỏng dữ liệu có thể không khôi phục.
- Giao dịch tài chính bị ghi sai hoặc có nguy cơ tạo trạng thái không nhất quán.
- Vi phạm bảo mật, lộ dữ liệu hoặc truy cập trái phép đã được xác nhận.
- Hành trình quan trọng của một khách hàng/tenant có cam kết đặc biệt bị chặn hoàn toàn.
- Một lỗi ở control plane làm mất khả năng điều khiển hoặc khôi phục hệ thống.

Các ngoại lệ này cần rule hoặc quy trình riêng với owner và tiêu chí đã được phê duyệt. Không ép chúng vào ngưỡng tỷ lệ chung.

## 6. Thiết kế nhiều tầng cảnh báo cho service API

Một dịch vụ API có thể dùng ba tầng:

### Tầng 1 — Sự kiện chi tiết để điều tra

Ghi từng exception hoặc request lỗi vào log/trace với context phù hợp: service, operation, status code, dependency, version, correlation ID và timestamp. Giữ chính sách sampling và retention hợp lý. Không gửi page từ từng dòng log.

### Tầng 2 — Metric tổng hợp để phát hiện xu hướng

Tạo metric counter và histogram có labels giới hạn cardinality. Theo dõi:

- Request rate theo service và operation.
- Error ratio theo status class và operation.
- Timeout/retry rate.
- Latency p50/p95/p99.
- Transaction success hoặc job completion ratio.
- Saturation của connection pool, worker và queue.

Metric giúp dashboard và rule xác định liệu các lỗi riêng lẻ đang trở thành một mẫu có ý nghĩa.

### Tầng 3 — Alert hành động được

Chỉ page khi điều kiện có ý nghĩa với mục tiêu và cần người hành động. Một alert nên có:

- Triệu chứng và dịch vụ bị ảnh hưởng.
- Giá trị, ngưỡng, cửa sổ và phạm vi.
- Severity và đội sở hữu.
- Dashboard, runbook và hành động đầu tiên.
- Điều kiện resolve hoặc chuyển cấp.

Alert ít khẩn cấp có thể tạo ticket hoặc gửi chat/email digest. Nếu ticket được tạo từ một lỗi hiếm, nên tổng hợp theo error signature và service thay vì tạo một ticket cho từng request.

## 7. Giảm nhiễu bằng grouping, deduplication và inhibition

### Grouping theo service và triệu chứng

Nhiều pod có thể ghi cùng một loại lỗi trong cùng incident. Group theo `alertname`, `service`, `environment`, `region` hoặc `operation` khi các alert cùng yêu cầu một hành động. Không group quá rộng nếu các operation có owner hoặc mức độ ảnh hưởng khác nhau.

### Deduplicate lỗi lặp

Đối với event/log alert, dùng error fingerprint hoặc signature ổn định để tổng hợp cùng loại lỗi trong một cửa sổ. Một nhóm có thể báo “12.400 lần `PaymentGatewayTimeout` trong 15 phút” thay vì gửi 12.400 notification. Giữ link tới mẫu log/trace đại diện để điều tra.

Không dùng request ID hoặc timestamp làm khóa nhóm nếu mục tiêu là tổng hợp cùng loại lỗi; các giá trị đó thay đổi theo từng request. Cũng không gộp các lỗi có hậu quả khác nhau chỉ vì cùng status code.

### Inhibition cho triệu chứng thứ cấp

Nếu alert `CheckoutServiceUnavailable` đang firing, có thể inhibition một số latency warning hoặc pod-level 5xx alert cùng service để tránh page lặp. Nhưng cần giữ alert độc lập về data integrity, security hoặc mất khả năng phục hồi. Inhibition chặn notification theo quan hệ nhãn; nó không thay đổi SLI hay xóa alert instance.

### Silence không phải cách xử lý lâu dài

Silence có thời hạn phù hợp với bảo trì hoặc một ngoại lệ đã biết. Không tạo silence dài cho một rule luôn noisy mà chưa điều chỉnh SLI, ngưỡng, traffic guard hoặc routing. Nếu page không hành động được, sửa điều kiện và runbook thay vì che notification vô thời hạn.

## 8. Kiểm tra các trường hợp biên trước khi page

Trước khi bật page rule, hãy kiểm tra:

- **Traffic thấp:** tỷ lệ có bị chi phối bởi một hoặc hai request không?
- **No traffic:** không có request là dịch vụ nhàn rỗi hay telemetry bị hỏng?
- **Mẫu số bằng 0:** biểu thức có tạo NaN/Inf hoặc series biến mất không?
- **Client errors:** 4xx có phải lỗi hợp đồng từ client và không thuộc SLI của dịch vụ không?
- **Retry:** lỗi lần thử đầu có được phục hồi ở lần sau không, và SLI đo attempt hay transaction?
- **Batch traffic:** có chu kỳ tải thấp/cao khiến tỷ lệ dao động tự nhiên không?
- **Một tenant:** lỗi có bị chìm trong tổng toàn service không?
- **Một operation quan trọng:** lỗi hiếm có cần rule riêng không?
- **Telemetry failure:** metric mất có bị hiểu nhầm là không có lỗi không?
- **Deployment:** có thể liên kết sự suy giảm với phiên bản mới mà không giả định quan hệ nhân quả không?

Với API ít traffic, synthetic check hoặc transaction probe có thể là tín hiệu tốt hơn minimum request rate. Với batch, nên đo completion deadline và queue age thay vì áp dụng ngưỡng request/giây.

## 9. Ví dụ quyết định: khi nào không gọi trực?

Giả sử một API catalog nhận 60.000 request trong 5 phút, có 18 request 5xx và 45 request timeout. Tỷ lệ lỗi tổng là 0,03%; transaction success vẫn nằm trong mục tiêu, p95 latency bình thường và synthetic check thành công.

Quyết định hợp lý:

1. Ghi nhận lỗi và phân nhóm theo error signature trong log.
2. Theo dõi metric theo endpoint, version và dependency.
3. Tạo ticket nếu cùng signature tăng liên tục hoặc có xu hướng ảnh hưởng SLO.
4. Không page chỉ vì có 18 response 5xx riêng lẻ khi chưa có tác động mục tiêu và không có hành động khẩn cấp.
5. Đặt ngưỡng chuyển cấp nếu error ratio, transaction failure hoặc latency bắt đầu vượt mục tiêu.

Giả sử sau đó `place-order` có 2% request lỗi trên 5 phút, synthetic checkout thất bại và transaction success giảm dưới SLO ở một region. Dù số request lỗi ít hơn catalog, đây có thể là page vì hành trình quan trọng đang bị ảnh hưởng.

Ví dụ thứ ba: chỉ một giao dịch có bằng chứng ghi trùng hoặc sai trạng thái thanh toán. Sự kiện này có thể cần quy trình khẩn cấp về tính toàn vẹn dữ liệu ngay cả khi error ratio tổng gần bằng 0. Quyết định phụ thuộc hậu quả và chính sách, không phụ thuộc số lượng lỗi đơn thuần.

## 10. Quy trình thiết kế page rule

1. Xác định SLO hoặc mục tiêu dịch vụ cần bảo vệ.
2. Chọn SLI phản ánh kết quả người dùng hoặc nghiệp vụ.
3. Định nghĩa phạm vi request hợp lệ, bộ lọc và mẫu số.
4. Chọn phân đoạn có ý nghĩa như operation, region hoặc tenant.
5. Phân tích baseline, traffic và phân phối lỗi trong dữ liệu lịch sử.
6. Chọn threshold hoặc burn-rate window dựa trên error budget và thời gian phản ứng.
7. Thêm traffic guard hoặc synthetic check nếu mẫu nhỏ.
8. Chọn `for`, evaluation interval và chính sách phục hồi để giảm flapping.
9. Định tuyến page tới đúng on-call; lỗi ít khẩn cấp chuyển ticket/chat/email.
10. Viết runbook, success criteria và điều kiện resolve.
11. Kiểm thử lỗi đơn lẻ, burst ngắn, suy giảm kéo dài, traffic thấp, no-data và tác động theo tenant.
12. Theo dõi false page, missed incident và phản hồi của người trực để hiệu chỉnh.

Không đặt ngưỡng chỉ dựa trên một ngày dữ liệu hoặc cảm tính. Dùng baseline đủ đại diện cho chu kỳ traffic và mùa vụ, sau đó kiểm tra lại khi lưu lượng hoặc hành vi người dùng thay đổi.

## 11. Đo chất lượng chính sách page

Giảm số page không tự động đồng nghĩa với chất lượng tốt hơn. Hãy theo dõi cả:

- Số page trên mỗi service và mỗi tuần.
- Tỷ lệ page dẫn tới hành động hoặc incident thực sự.
- Tỷ lệ page không có tác động người dùng hoặc không cần hành động.
- Số sự cố ảnh hưởng SLO nhưng không có page đúng lúc.
- Thời gian từ khi SLI suy giảm tới page và acknowledgement.
- Error budget bị tiêu thụ trước khi page được gửi.
- Tỷ lệ lỗi được xử lý bằng ticket trước khi trở thành page.
- Số lỗi riêng lẻ được tổng hợp thành event/metric thay vì notification.
- Số alert bị suppression nhầm do grouping hoặc inhibition.

Đánh giá cùng đội trực và service owner. Nếu giảm page nhưng tăng thời gian phát hiện hoặc bỏ lỡ sự cố, ngưỡng đang quá lỏng. Nếu page nhiều nhưng phần lớn không có hành động, cần sửa SLI, điều kiện hoặc routing.

## 12. Bài tập thực hành

Chọn một API đang ghi nhiều lỗi riêng lẻ. Dùng dữ liệu giả lập sau:

| Tình huống | Request hợp lệ / 5 phút | Request lỗi | Tác động |
|---|---:|---:|---|
| A | 100.000 | 25 | Retry thành công; SLI trong mục tiêu |
| B | 100 | 8 | 8 giao dịch thanh toán thất bại ở một tenant quan trọng |
| C | 1.000.000 | 2.000 | 0,2% lỗi trên diện rộng; error budget burn tăng |
| D | 0 | Không xác định | Không có traffic; exporter cũng mất scrape |
| E | 1 | 1 | Có bằng chứng giao dịch ghi trùng |

Với từng tình huống:

1. Quyết định nên log, metric, ticket, warning hay page.
2. Nêu rõ SLI, mẫu số và phân đoạn cần kiểm tra.
3. Giải thích vì sao số lượng lỗi hoặc tỷ lệ đơn lẻ chưa đủ để quyết định.
4. Chọn điều kiện chuyển cấp nếu tình huống kéo dài hoặc lan rộng.
5. Xác định ngoại lệ cần page dù chỉ có một sự kiện.
6. Thiết kế một rule có traffic guard hoặc burn-rate window và giải thích giới hạn của nó.

Sau đó đưa ra một ví dụ mà tỷ lệ tổng toàn service vẫn tốt nhưng một operation hoặc tenant bị ảnh hưởng nghiêm trọng. Xác định cách phân đoạn để phát hiện mà không tạo page cho mọi request riêng lẻ.

## Checklist trước khi bật gọi trực

- [ ] Page gắn với SLO, SLI hoặc một rủi ro nghiêm trọng đã được xác định.
- [ ] Điều kiện đo kết quả người dùng, không chỉ đếm exception.
- [ ] Có cả tỷ lệ và volume guard khi phù hợp.
- [ ] Đã xem xét traffic thấp, no-data và mẫu số bằng không.
- [ ] Có phân đoạn cho operation/region/tenant quan trọng nhưng cardinality được kiểm soát.
- [ ] Ngoại lệ correctness, data integrity và security có chính sách riêng.
- [ ] Điều kiện duy trì, burn-rate window và recovery đã được kiểm thử.
- [ ] Lỗi ít ảnh hưởng được chuyển tới log, dashboard hoặc ticket.
- [ ] Grouping, deduplication và inhibition không che cảnh báo độc lập.
- [ ] Có owner, runbook, hành động đầu tiên và điều kiện resolve.
- [ ] Đã đo false page và missed incident sau khi triển khai.

Một chính sách cảnh báo tốt không đánh thức người trực vì mọi lỗi xuất hiện trong log. Nó tổng hợp lỗi thành tín hiệu phản ánh kết quả dịch vụ, phân biệt trường hợp cần xử lý ngay với trường hợp chỉ cần theo dõi và vẫn bảo vệ những ngoại lệ có hậu quả nghiêm trọng. Khi mỗi page gắn với một mục tiêu và một hành động rõ ràng, người trực có thể tập trung vào sự cố thật mà đội vẫn giữ được khả năng phát hiện lỗi hiếm nhưng nguy hiểm.
