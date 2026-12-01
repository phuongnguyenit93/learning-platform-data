# Thiết kế nhãn ổn định cho dịch vụ, môi trường và vùng

Nhãn (label) xác định một cảnh báo đang nói về dịch vụ nào, ở môi trường nào và tại vùng nào. Các nhãn này ảnh hưởng trực tiếp tới cách hệ thống nhận diện cảnh báo, loại cảnh báo trùng, gom thông báo và định tuyến tới đội trực. Nếu cùng một dịch vụ lúc dùng `prod`, lúc dùng `production`, hoặc một cảnh báo liên tục thay đổi label theo pod hay phiên bản triển khai, hệ thống có thể xem một vấn đề đang diễn ra như nhiều cảnh báo khác nhau.

Trong `DEVOPS_ALERTING_STRATEGY`, nhãn cần vừa mô tả đúng phạm vi ảnh hưởng vừa giữ ổn định trong suốt vòng đời của một sự cố. Bài học này trình bày cách chuẩn hóa các nhãn `service`, `environment` và `region`, phân biệt label nhận diện với annotation mô tả, hiểu tác động tới fingerprint và grouping, và kiểm tra schema trước khi đưa rule vào vận hành.

## 1. Nhãn có vai trò gì trong cảnh báo

Một alert thường có tên, tập label và tập annotation. Mỗi phần phục vụ một mục đích khác nhau:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| `alertname` | Tên loại tình trạng đang được phát hiện | `CheckoutHighErrorRate` |
| Labels | Xác định danh tính và phạm vi của alert; dùng để so khớp, phân nhóm và định tuyến | `service="checkout"`, `environment="production"`, `region="ap-southeast-1"` |
| Annotations | Cung cấp nội dung giải thích cho con người; có thể chứa giá trị thay đổi theo lần đánh giá | `summary`, `description`, `runbook_url`, giá trị metric hiện tại |

Trong Prometheus, các label của chuỗi metric là một phần danh tính của time series. Khi biểu thức alert được đánh giá, label của kết quả cùng với `alertname` và các label được khai báo trong rule tạo nên tập label của alert. Alertmanager dùng tập label này để nhận diện alert; fingerprint được tạo từ label set. Annotation không tham gia fingerprint.

Điều này có nghĩa là thay đổi một label hoặc giá trị của label có thể tạo ra một alert identity mới. Nếu alert đang firing với `region="ap-southeast-1"` rồi lần đánh giá sau đổi thành `region="Singapore"`, hệ thống có thể xem đó là một alert khác thay vì cùng một sự cố. Ngược lại, thay đổi nội dung `description` hoặc giá trị `$value` trong annotation không làm thay đổi fingerprint.

## 2. Thiết kế schema label chuẩn

Một schema tốt cần có tên label và quy ước giá trị thống nhất giữa ứng dụng, exporter, Prometheus rules, dashboard và Alertmanager. Với nhiều dịch vụ, nên thống nhất tối thiểu các nhãn sau:

| Label | Ý nghĩa cần thống nhất | Ví dụ giá trị | Lưu ý |
| --- | --- | --- | --- |
| `service` | Mã định danh ổn định của dịch vụ nghiệp vụ hoặc vận hành | `checkout`, `identity`, `catalog` | Dùng mã chuẩn từ service catalog; không thay bằng pod hoặc tên job scrape |
| `environment` | Môi trường triển khai mà alert áp dụng | `production`, `staging`, `development` | Không trộn `prod`, `prd`, `production` cho cùng một môi trường |
| `region` | Vùng địa lý hoặc vùng phục vụ mà alert đang đại diện | `ap-southeast-1`, `ap-northeast-1` | Dùng mã vùng chuẩn; xác định rõ đây là vùng request hay vùng deployment |
| `team` | Đội chịu trách nhiệm tiếp nhận và xử lý | `payments`, `identity-platform` | Dùng mã đội ổn định và đồng bộ với quy tắc routing |
| `severity` | Mức độ cần phản ứng | `page`, `warning`, `info` | Giá trị hữu hạn, có định nghĩa phản ứng rõ ràng |
| `cluster` | Cụm triển khai khi cần phân biệt phạm vi hành động | `prod-apse1-01` | Chỉ thêm nếu đội trực cần xử lý theo cluster |

Không phải alert nào cũng cần mọi label. Chỉ giữ các chiều có ý nghĩa cho truy vấn, grouping, routing hoặc điều tra. Nếu alert đại diện cho toàn bộ dịch vụ ở một môi trường, có thể không cần `region`; nếu alert cần phân biệt từng vùng phục vụ, phải giữ `region` nhất quán.

### Quy ước tên và giá trị

- Dùng tên label viết thường theo `snake_case`, ví dụ `service`, `environment`, `region`.
- Dùng giá trị viết thường, không dấu, có quy tắc phân tách rõ ràng; ví dụ `checkout`, `production`, `ap-southeast-1`.
- Dùng một giá trị chuẩn cho mỗi khái niệm. Không tạo alias chỉ vì mỗi nhóm quen một cách viết.
- Không dùng chuỗi rỗng, `unknown`, `default` hoặc `global` như giá trị thay thế tùy tiện. Chỉ dùng chúng nếu schema định nghĩa rõ ý nghĩa và hành vi routing.
- Không để cùng một label mang hai ý nghĩa khác nhau ở các dịch vụ. Ví dụ `region` không được lúc chỉ region của request, lúc chỉ region nơi pod chạy.

Schema nên được ghi nhận trong tài liệu kỹ thuật hoặc quy ước instrumentation dùng chung. Mỗi giá trị mới cần có lý do, chủ sở hữu và kiểm tra tác động tới dashboard, alert rules và routing.

## 3. Định danh dịch vụ bằng `service`

`service` nên là mã ổn định của thành phần mà người dùng hoặc đội vận hành nhận diện là một dịch vụ. Mã này cần tồn tại qua các lần deploy, thay pod, thay node hoặc mở rộng replica.

Ví dụ:

| Tên hiển thị | Giá trị `service` khuyến nghị | Giá trị không nên dùng làm định danh service |
| --- | --- | --- |
| Checkout API | `checkout` | `checkout-7d9c6f5d8b-x2k9p` |
| Identity service | `identity` | `identity-pod-03` |
| Product catalog | `catalog` | `catalog-v2.4.1` |

Không nhầm `service` với `job` trong Prometheus. `job` thường mô tả nhóm target được scrape, ví dụ `kubernetes-pods` hoặc `checkout-exporter`; một job có thể chứa nhiều service, và một service có thể được scrape qua nhiều job. Nếu dùng `job` thay cho service trong routing, trách nhiệm vận hành có thể bị gán sai.

Một service có thể gồm nhiều workload như API, worker và scheduler. Nếu chúng có SLO, owner hoặc hành động vận hành khác nhau, có thể định danh riêng bằng `service` cho từng đơn vị được quản lý, hoặc dùng thêm label `component` có danh mục hữu hạn. Quyết định cần phản ánh ranh giới trách nhiệm, không chỉ cấu trúc container.

## 4. Phân biệt `environment` và `region`

Hai nhãn này mô tả hai chiều khác nhau:

- `environment` cho biết alert thuộc môi trường nào, chẳng hạn production hay staging.
- `region` cho biết alert đang đại diện vùng địa lý hoặc vùng phục vụ nào.

Ví dụ cùng một service `checkout` có thể tồn tại ở `production` tại hai region và ở `staging` tại một region. Các alert này cần được phân biệt vì mức độ khẩn cấp, người nhận và hành động có thể khác nhau.

### Chuẩn hóa environment

Chọn một danh mục nhỏ và dùng nhất quán, ví dụ:

| Giá trị chuẩn | Ý nghĩa |
| --- | --- |
| `production` | Môi trường phục vụ người dùng hoặc workload production |
| `staging` | Môi trường tiền production dùng để xác minh thay đổi |
| `development` | Môi trường phát triển |
| `test` | Môi trường kiểm thử tự động hoặc thủ công |

Nếu tổ chức có thêm `sandbox`, `preproduction` hoặc môi trường đặc biệt, cần định nghĩa rõ và tránh đồng nghĩa với giá trị đã có. Không suy ra môi trường từ tên namespace hoặc hostname nếu có thể gắn label rõ ràng tại nguồn.

### Chuẩn hóa region

Chọn một nguồn chuẩn cho mã region, thường là mã cloud region hoặc mã nội bộ được quản trị. Không trộn tên hiển thị với mã kỹ thuật. Ví dụ, nếu `ap-southeast-1` là giá trị chuẩn thì không dùng thêm `singapore`, `sg` hoặc `asia-southeast` cho cùng vùng trong cùng label.

Nếu cần phân biệt vị trí của request và vị trí triển khai, hãy đặt tên rõ ràng như `request_region` và `deployment_region`. Chỉ dùng `region` khi mọi thành phần hiểu nó theo cùng một nghĩa. Với alert theo SLO người dùng, `request_region` có thể hữu ích để xác định nơi trải nghiệm bị ảnh hưởng; với alert hạ tầng, `deployment_region` có thể phù hợp hơn.

Không gắn `region="global"` cho mọi alert không có region chỉ để làm label set đồng nhất. Nếu alert thật sự có phạm vi toàn cầu, `global` có thể là một giá trị được schema cho phép; nếu không, nên bỏ label `region` và cấu hình grouping/routing phù hợp với alert toàn dịch vụ.

## 5. Label ổn định và label biến động

Một label phù hợp với identity nên có giá trị ổn định trong thời gian alert đại diện cho cùng một vấn đề. Các giá trị thay đổi theo lần deploy, lần scrape hoặc từng request có thể làm alert identity thay đổi liên tục.

| Label hoặc dữ liệu | Có nên dùng trong alert identity cấp service? | Lý do |
| --- | --- | --- |
| `service` | Có | Xác định dịch vụ sở hữu sự cố |
| `environment` | Có | Phân biệt production với môi trường khác |
| `region` | Có khi cần phân biệt phạm vi vùng | Hỗ trợ điều tra và định tuyến theo vùng |
| `team` | Có khi dùng để routing | Xác định đội chịu trách nhiệm; cần mã ổn định |
| `severity` | Có | Phân biệt mức phản ứng và route |
| `pod` / `instance` | Chỉ khi alert thực sự ở cấp instance | Thay đổi theo autoscaling và rollout; có thể tạo nhiều identity |
| `request_id`, `user_id`, `session_id` | Không | Cardinality cao, có thể chứa dữ liệu nhạy cảm và làm mỗi sự kiện thành một alert riêng |
| `deployment_id`, `commit_sha`, `version` | Thường không | Thay đổi theo release; có thể chia một sự cố liên tục thành nhiều alert |
| Giá trị metric hiện tại | Không | Thay đổi liên tục; nên đặt trong annotation |

Không phải mọi label biến động đều sai. Nếu mục tiêu là cảnh báo một instance cụ thể bị unhealthy, `instance` có thể là phần cần thiết của identity. Nhưng nếu mục tiêu là một cảnh báo service-wide, nên tổng hợp qua instance trước khi tạo alert và giữ `service`, `environment`, `region` làm phạm vi chính.

Một nguyên tắc thực tế: nếu thay đổi giá trị đó không làm thay đổi người nhận, hành động hoặc phạm vi sự cố, hãy cân nhắc đặt nó trong annotation thay vì label.

## 6. Label ảnh hưởng tới fingerprint, deduplication và grouping

Ba khái niệm này có liên quan nhưng khác nhau:

- **Fingerprint / identity:** nhận diện một alert cụ thể dựa trên tập label. Thay đổi một label có thể tạo fingerprint mới.
- **Deduplication:** ngăn gửi lại nhiều notification cho cùng một alert identity đang tồn tại. Cùng một fingerprint được cập nhật thường được xem là cùng alert.
- **Grouping:** gom nhiều alert khác identity vào cùng một notification dựa trên các label trong `group_by`.

Ví dụ hai alert có cùng `alertname`, `service`, `environment` và `region`, nhưng một alert có `pod="checkout-a"`, alert còn lại có `pod="checkout-b"`. Chúng có fingerprint khác nhau vì label set khác nhau. Tuy nhiên, nếu Alertmanager group theo `alertname`, `service`, `environment`, `region`, hai alert có thể xuất hiện trong cùng một notification.

Nếu thêm `pod` vào `group_by`, Alertmanager sẽ tách notification theo pod. Nếu bỏ `region` khỏi `group_by`, alert của nhiều vùng có thể được gom chung; điều này có thể hữu ích cho sự cố toàn dịch vụ nhưng làm mất sự phân biệt cần thiết khi mỗi vùng có đội trực hoặc biện pháp khắc phục riêng.

Vì vậy, cần quyết định riêng:

1. Label nào cần để xác định alert identity?
2. Label nào cần để nhóm thông báo?
3. Label nào cần để định tuyến?
4. Thông tin nào chỉ phục vụ người đọc và nên nằm trong annotation?

## 7. Ví dụ Prometheus rule với label chuẩn

Giả sử checkout chạy ở production tại `ap-southeast-1`. Metric `http_requests_total` có các label `service`, `environment`, `region` và `outcome`. Rule sau tính tỷ lệ lỗi theo cùng phạm vi service-environment-region:

```yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutHighErrorRate
        expr: |
          (
            sum by (service, environment, region) (
              rate(http_requests_total{
                service="checkout",
                environment="production",
                region="ap-southeast-1",
                outcome="error"
              }[5m])
            )
            /
            sum by (service, environment, region) (
              rate(http_requests_total{
                service="checkout",
                environment="production",
                region="ap-southeast-1"
              }[5m])
            )
          ) > 0.05
        for: 5m
        labels:
          service: checkout
          environment: production
          region: ap-southeast-1
          team: payments
          severity: page
        annotations:
          summary: "Tỷ lệ lỗi checkout cao tại {{ $labels.region }}"
          description: "Tỷ lệ lỗi vượt 5% trong 5 phút; giá trị hiện tại: {{ $value }}"
          runbook_url: "https://runbooks.example/checkout/high-error-rate"
```

Ví dụ giả định mọi request hợp lệ đều được ghi trong counter và `outcome="error"` là định nghĩa lỗi đã thống nhất. Trong môi trường thực tế cần thêm điều kiện số mẫu tối thiểu, xử lý trường hợp mẫu số bằng không và xác nhận label được gắn ở mọi instance. Các giá trị `service`, `environment` và `region` trong biểu thức phải thống nhất với label ở rule và dữ liệu thực tế.

`summary`, `description` và `runbook_url` là annotation nên có thể chứa thông tin thay đổi theo metric hoặc liên kết tài liệu. Không đưa `$value` hoặc chuỗi mô tả thay đổi liên tục vào label vì điều đó có thể tạo identity mới qua từng lần đánh giá.

## 8. Định tuyến và grouping theo nhãn chuẩn

Alertmanager có thể dùng nhãn chuẩn để chọn receiver và gom notification. Ví dụ cấu hình rút gọn:

```yaml
route:
  receiver: platform-default
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - environment="production"
        - severity="page"
        - team="payments"
      receiver: payments-oncall
```

Đây là phần cấu hình route minh họa; các receiver `platform-default` và `payments-oncall` phải được khai báo trong cấu hình đầy đủ. Với cấu trúc này, alert production mức page của đội payments được chuyển tới receiver tương ứng và các alert cùng alertname, service, environment, region có thể được gom thành một nhóm.

Nếu một alert không có `region`, nó sẽ được nhóm theo các label còn lại. Nếu một alert có `region="global"`, nó là một giá trị khác và sẽ tạo nhóm riêng. Vì vậy, không được trộn cách biểu diễn phạm vi toàn cầu giữa label bị thiếu và label `global` nếu không có quy ước rõ ràng.

Routing cần có route mặc định và hành vi khi thiếu label. Nếu `team` hoặc `environment` bị thiếu, alert có thể rơi vào receiver mặc định. Nên có cảnh báo chất lượng cấu hình để phát hiện alert thiếu các label bắt buộc thay vì để chúng âm thầm đi sai đội.

## 9. Quản lý thay đổi schema label

Schema label thường được nhiều nhóm dùng chung. Một thay đổi nhỏ có thể ảnh hưởng đến metric cardinality, dashboard, recording rules, alert fingerprints và Alertmanager routes. Khi chuẩn hóa hoặc đổi tên label, hãy làm theo quy trình có kiểm soát:

1. Xác định label cũ, label mới, ý nghĩa và nguồn dữ liệu tạo ra chúng.
2. Thống kê các rule, dashboard và route đang phụ thuộc vào label cũ trong phạm vi hệ thống được quản lý.
3. Chọn thời điểm chuyển đổi và cách duy trì tương thích; tránh để cùng một khái niệm có nhiều giá trị song song kéo dài.
4. Cập nhật instrumentation hoặc relabeling để phát ra giá trị chuẩn.
5. Cập nhật truy vấn và routing; kiểm tra các alert đang firing có thể đổi fingerprint khi label thay đổi.
6. Xác minh số series, số alert và số notification sau khi chuyển đổi.
7. Loại bỏ alias cũ sau khi các consumer đã chuyển sang schema mới.

Không nên đổi label hàng loạt ngay giữa sự cố nếu thay đổi có thể làm alert identity biến mất hoặc tạo alert mới. Nếu buộc phải thay đổi, đội trực cần biết alert cũ và alert mới liên hệ với nhau thế nào, và cách xác nhận sự cố vẫn đang được theo dõi.

## 10. Kiểm tra tính ổn định và chất lượng label

Trước khi đưa schema vào vận hành, kiểm tra các khía cạnh sau:

- **Completeness:** alert production có `service`, `environment` và các chiều region cần thiết không?
- **Consistency:** cùng một service có dùng đúng một mã `service` và cùng quy ước `environment` trên mọi instance không?
- **Validity:** giá trị label có thuộc danh mục được phép không?
- **Stability:** label có thay đổi khi pod restart, rollout hoặc autoscaling không?
- **Cardinality:** số lượng giá trị của mỗi label có nằm trong phạm vi dự kiến không?
- **Routing coverage:** mọi tổ hợp `team`, `environment`, `severity` quan trọng có route tới receiver hợp lệ không?
- **Grouping behavior:** alert cùng sự cố có được gom đúng cấp service hoặc region không?
- **Identity behavior:** thay đổi annotation không tạo alert mới, còn thay đổi label chỉ xảy ra khi phạm vi identity thực sự thay đổi?

Có thể dùng `promtool check rules` để kiểm tra cú pháp rule và `promtool test rules` để kiểm thử alert labels, annotations và điều kiện firing với dữ liệu mẫu. Sau đó kiểm thử Alertmanager bằng alert thử có các tổ hợp label đại diện, bao gồm trường hợp thiếu label và giá trị ngoài danh mục.

## 11. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `prod` và `production` lẫn nhau | Dashboard và route bị chia thành hai nhóm | Chốt một giá trị chuẩn và chuẩn hóa tại nguồn |
| Dùng tên pod làm `service` | Identity thay đổi theo rollout và autoscaling | Dùng mã service ổn định; chỉ dùng pod cho alert cấp instance |
| Dùng `region` với nhiều ý nghĩa | Khó xác định phạm vi ảnh hưởng và route sai | Chốt nghĩa hoặc tách `request_region` và `deployment_region` |
| Đưa `$value` vào label | Mỗi giá trị mới có thể tạo fingerprint mới | Chuyển giá trị động sang annotation |
| Đưa user ID hoặc request ID vào label | Cardinality cao và rủi ro dữ liệu nhạy cảm | Dùng label hữu hạn; điều tra chi tiết qua logs/traces có kiểm soát |
| Group theo mọi label | Mỗi pod hoặc instance tạo notification riêng | Chỉ group theo chiều cần thiết cho hành động |
| Bỏ region khỏi group khi cần xử lý vùng riêng | Sự cố vùng bị gom chung và khó nhận diện | Giữ region trong `group_by` nếu region quyết định người nhận/hành động |
| Không có route mặc định | Alert thiếu label có thể không tới đúng nơi | Có receiver mặc định và cảnh báo kiểm tra label bắt buộc |

## 12. Ví dụ tổng hợp: giữ một sự cố ổn định qua lần triển khai

Giả sử checkout tại production region `ap-southeast-1` có tỷ lệ lỗi cao. Alert đầu tiên mang các label:

```yaml
alertname: CheckoutHighErrorRate
service: checkout
environment: production
region: ap-southeast-1
team: payments
severity: page
```

Trong khi sự cố vẫn diễn ra, Kubernetes thay pod do autoscaling. Nếu alert service-level mang thêm `pod` hoặc `deployment_id`, tập label có thể thay đổi theo pod mới hoặc lần phát hành. Alertmanager có thể nhận fingerprint mới và coi đó là alert khác. Người trực có thể nhận thêm notification dù đây vẫn là cùng một tình trạng tỷ lệ lỗi của checkout.

Thiết kế ổn định hơn là tổng hợp metric qua pod theo `service`, `environment`, `region`, sau đó phát alert với các nhãn service-level. Thông tin pod hoặc phiên bản có thể được đưa vào dashboard, log hoặc annotation nếu cần điều tra. Nếu mục tiêu là phát hiện một pod cụ thể bị crash, tạo một alert instance-level riêng và định nghĩa grouping để không làm mất thông tin khi gửi thông báo.

Sau khi rollout, service-level alert tiếp tục giữ cùng identity miễn là tên alert và các label identity không đổi. Khi sự cố thực sự chuyển sang region khác hoặc môi trường khác, identity thay đổi là hợp lý vì phạm vi ảnh hưởng đã thay đổi.

## 13. Nguyên tắc cần ghi nhớ

- Dùng `service`, `environment` và `region` với ý nghĩa rõ ràng, tên chuẩn và giá trị hữu hạn.
- Chọn mã service ổn định qua pod restart, rollout và autoscaling; không nhầm `service` với `job` scrape.
- Phân biệt môi trường triển khai với vùng địa lý; phân biệt vùng request với vùng deployment nếu cần.
- Labels xác định identity và ảnh hưởng fingerprint; annotations chứa nội dung mô tả biến động.
- Không đưa giá trị metric, request ID, user ID hoặc version thay đổi liên tục vào identity cấp service.
- Thiết kế identity, deduplication, grouping và routing như các quyết định riêng nhưng phối hợp với nhau.
- Dùng `group_by` theo cấp hành động; giữ region nếu vùng quyết định người nhận hoặc biện pháp khắc phục.
- Quản lý thay đổi schema label có kế hoạch vì thay đổi label có thể tạo fingerprint mới.
- Kiểm tra completeness, consistency, validity, stability, cardinality và route coverage trước khi phát hành.
