# Giữ các chiều dữ liệu cần thiết để phát hiện lỗi cục bộ

Một dịch vụ có thể khỏe mạnh ở phần lớn vùng triển khai nhưng gặp lỗi nghiêm trọng tại một region, một nhóm endpoint hoặc một nhóm workload cụ thể. Nếu truy vấn gộp tất cả dữ liệu quá sớm, tín hiệu cục bộ sẽ biến mất trong số liệu tổng thể. Ngược lại, nếu giữ mọi nhãn từ từng instance, truy vấn có thể tạo hàng nghìn nhóm và cảnh báo rời rạc mà đội trực khó xử lý.

Trong module DEVOPS_ALERTING_STRATEGY, truy vấn cảnh báo cần giữ những chiều dữ liệu giúp xác định dịch vụ, vị trí và phạm vi ảnh hưởng có thể hành động. Bài học này tập trung vào cách chọn độ chi tiết phù hợp, giữ label qua các bước tổng hợp, tránh làm sai SLI và thiết kế recording rule để phát hiện lỗi cục bộ mà vẫn kiểm soát cardinality.

## 1. Lỗi cục bộ có thể bị che bởi số liệu tổng thể

Giả sử một dịch vụ chạy ở ba vùng. Hai vùng có tỷ lệ lỗi rất thấp, còn vùng thứ ba gần như không phục vụ được request. Nếu chỉ tính error ratio toàn dịch vụ, traffic lớn từ hai vùng khỏe có thể làm tỷ lệ chung vẫn nằm dưới ngưỡng. Đội trực nhìn thấy một dashboard xanh trong khi một nhóm người dùng không thể sử dụng dịch vụ.

Một tình huống khác xảy ra ở cấp endpoint. API có các luồng xem sản phẩm, tìm kiếm và thanh toán. Nếu chỉ tính tỷ lệ lỗi toàn service, lượng request đọc sản phẩm thành công có thể che lỗi của luồng thanh toán. Khi người trực nhận page, họ biết service có vấn đề nhưng chưa biết chức năng nào bị ảnh hưởng.

Vì vậy, một truy vấn cảnh báo cần trả lời được ba câu hỏi:

1. **Dịch vụ nào?** Xác định đơn vị có SLO và đội sở hữu.
2. **Ở đâu hoặc trong luồng nào?** Xác định region, zone, cluster hoặc nhóm chức năng bị ảnh hưởng.
3. **Phạm vi nào cần hành động?** Phân biệt một replica lỗi với toàn vùng suy giảm, hoặc một nhóm workload với toàn nền tảng.

Giữ chiều dữ liệu không có nghĩa là giữ tất cả label. Chỉ giữ chiều có thể giúp phân loại tác động, giao việc hoặc chọn biện pháp giảm thiểu.

## 2. Chọn độ chi tiết theo câu hỏi vận hành

Mỗi label được giữ lại sau phép tổng hợp tạo ra một chiều phân tích mới. Hãy chọn chúng theo thứ tự từ phạm vi người dùng tới chi tiết hạ tầng:

| Chiều | Câu hỏi vận hành | Khi nào nên giữ |
|---|---|---|
| service | Dịch vụ nào vi phạm SLI/SLO? | Hầu hết truy vấn cảnh báo cấp dịch vụ |
| region | Sự cố chỉ ảnh hưởng vùng nào? | Khi vùng có routing, capacity hoặc owner riêng |
| availability_zone | Lỗi tập trung ở zone nào? | Khi đội có thể chuyển tải hoặc xử lý theo zone |
| route_group | Chức năng nào của dịch vụ bị ảnh hưởng? | Khi các luồng có SLO hoặc mức độ quan trọng khác nhau |
| environment | Dữ liệu thuộc production hay môi trường khác? | Khi cần tách phạm vi đo và tránh trộn SLO |
| cluster | Cụm nào đang suy giảm? | Khi cluster là đơn vị vận hành có thể hành động |
| tenant_cohort | Nhóm workload hoặc gói dịch vụ nào bị ảnh hưởng? | Khi có chính sách và số lượng nhóm hữu hạn |

Ví dụ, cảnh báo availability của một API thường cần service và region. Truy vấn điều tra latency có thể thêm route_group. Nếu page theo từng pod nhưng các pod không có owner hoặc hành động riêng, thông báo sẽ bị nhân lên mà không giúp xử lý nhanh hơn.

Hãy viết câu hỏi trước khi viết PromQL. Nếu không thể giải thích vì sao người trực cần một label trong kết quả, có thể label đó chỉ nên xuất hiện ở dashboard chi tiết hoặc logs/traces.

## 3. Xem label như một hợp đồng telemetry

Các chiều dữ liệu chỉ hữu ích khi được gắn nhất quán ở nguồn. Ứng dụng, exporter, collector, recording rule và alert rule cần hiểu cùng một khái niệm theo cùng cách.

Một schema mẫu cho request metric:

~~~text
http_requests_total{
  service="checkout",
  region="ap-southeast-1",
  environment="production",
  route_group="payment",
  outcome="bad"
}
~~~

Trong đó:

- service là tên dịch vụ logic, không phụ thuộc tên pod hoặc instance.
- region là vùng phục vụ request hoặc vùng triển khai theo quy ước đã chọn.
- environment xác định môi trường đo.
- route_group là nhóm chức năng có số lượng giá trị hữu hạn.
- outcome phân loại kết quả theo định nghĩa SLI.

Các giá trị chỉ là ví dụ. Trước khi dùng, cần thống nhất tên và ý nghĩa label giữa mọi instance. Nếu một replica phát region="sg", replica khác phát region="ap-southeast-1" cho cùng một vùng, truy vấn sẽ tạo hai nhóm riêng. Nếu metric lỗi có route_group nhưng metric tổng request không có, phép chia theo route_group sẽ không ghép đúng như mong muốn.

Không đưa user ID, session ID, request ID, email, URL động hoặc giá trị tự do của người dùng vào label metric. Chúng làm cardinality tăng nhanh và có thể đưa dữ liệu nhạy cảm vào telemetry. Khi cần điều tra một request cụ thể, dùng trace ID hoặc correlation ID trong logs/traces có kiểm soát truy cập.

## 4. Giữ chiều service và region khi tính error ratio

Để tính tỷ lệ lỗi theo service và region, hãy tổng hợp tử số và mẫu số trên cùng tập label rồi mới chia:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    environment="production",
    outcome="bad"
  }[5m])
)
/
clamp_min(
  sum by (service, region) (
    rate(http_requests_total{
      environment="production",
      outcome=~"good|bad"
    }[5m])
  ),
  0.000001
)
~~~

Kết quả có một chuỗi cho mỗi cặp service/region. Các label instance, pod và container đã được gộp; service và region vẫn được giữ lại để phân biệt phạm vi lỗi.

Không lấy trung bình các error ratio đã tính riêng trên từng pod hoặc từng vùng để tạo tỷ lệ tổng thể. Tỷ lệ request-based đúng phải được tính từ tổng bad events chia tổng good và bad events. Ví dụ, một pod có 1 lỗi trên 10 request và pod khác có 10 lỗi trên 1.000 request không nên có trọng số ngang nhau.

Nếu muốn tính SLI toàn dịch vụ, có thể bỏ region khỏi cả tử số và mẫu số:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    outcome="bad"
  }[5m])
)
/
clamp_min(
  sum by (service) (
    rate(http_requests_total{
      environment="production",
      outcome=~"good|bad"
    }[5m])
  ),
  0.000001
)
~~~

Hai truy vấn phục vụ hai câu hỏi khác nhau: truy vấn cấp service đánh giá tổng thể, truy vấn service/region phát hiện lỗi khu trú. Nếu SLO chỉ được cam kết ở cấp dịch vụ, cảnh báo theo vùng vẫn có thể là tín hiệu chẩn đoán hoặc warning. Nếu từng vùng có SLO riêng hoặc không thể chuyển traffic, nó có thể cần severity cao hơn.

clamp_min tránh phép chia cho mẫu số bằng không nhưng không biến thiếu dữ liệu thành tình trạng khỏe mạnh. Khi không có request, cần điều kiện lưu lượng tối thiểu, synthetic check hoặc cảnh báo riêng cho missing telemetry tùy loại dịch vụ.

## 5. Giữ route_group để phát hiện lỗi ở chức năng quan trọng

Một dịch vụ có thể phục vụ nhiều hành trình có mục tiêu chất lượng khác nhau. Tổng hợp theo service/region có thể che lỗi của một luồng ít traffic nhưng quan trọng.

Ví dụ error ratio theo service, region và route_group:

~~~promql
sum by (service, region, route_group) (
  rate(http_requests_total{
    environment="production",
    outcome="bad"
  }[5m])
)
/
clamp_min(
  sum by (service, region, route_group) (
    rate(http_requests_total{
      environment="production",
      outcome=~"good|bad"
    }[5m])
  ),
  0.000001
)
~~~

Có thể dùng route_group như payment, login, search hoặc order_create. Đây nên là nhóm chức năng ổn định, không phải path đầy đủ có order ID hay user ID.

Không phải mọi route đều cần alert độc lập. Một cách tổ chức là:

- Giữ service/region cho cảnh báo triệu chứng cấp dịch vụ.
- Giữ route_group trong dashboard hoặc warning để phát hiện chức năng cụ thể.
- Chỉ page theo route_group khi có SLO, owner và hành động riêng.
- Đưa liên kết dashboard đã lọc sẵn vào runbook để người trực khoanh vùng nhanh.

Nếu một route_group ít request, error ratio có thể dao động mạnh. Có thể kết hợp điều kiện số mẫu tối thiểu, cửa sổ dài hơn hoặc synthetic transaction cho luồng quan trọng. Đừng để điều kiện traffic tối thiểu chặn cảnh báo một sự kiện nghiệp vụ nghiêm trọng mà chỉ cần xảy ra một lần.

## 6. Dùng điều kiện traffic tối thiểu mà vẫn giữ đúng chiều

Khi thêm điều kiện traffic, tập label trong phép ghép vector phải khớp với độ chi tiết của error ratio. Ví dụ sau chỉ giữ các nhóm service/region/route_group có tốc độ request trên 5 request/giây:

~~~promql
(
  sum by (service, region, route_group) (
    rate(http_requests_total{
      environment="production",
      outcome="bad"
    }[5m])
  )
  /
  clamp_min(
    sum by (service, region, route_group) (
      rate(http_requests_total{
        environment="production",
        outcome=~"good|bad"
      }[5m])
    ),
    0.000001
  )
) > 0.02
and on (service, region, route_group)
(
  sum by (service, region, route_group) (
    rate(http_requests_total{
      environment="production",
      outcome=~"good|bad"
    }[5m])
  ) > 5
)
~~~

Toán tử and on (service, region, route_group) giữ kết quả ở đúng nhóm có đủ traffic. Nếu điều kiện traffic chỉ tổng hợp theo service/region nhưng biểu thức lỗi còn route_group, cần chỉ rõ cách ghép vector và xác định liệu một ngưỡng traffic cấp vùng có phù hợp cho từng route hay không.

Ngưỡng 5 request/giây và error ratio 2% chỉ minh họa. Giá trị thực tế phải dựa trên phân phối tải, SLO và hậu quả của lỗi. Với dịch vụ ít traffic, có thể dùng một rule riêng hoặc kiểm tra synthetic thay vì tăng ngưỡng mẫu đến mức không bao giờ alert.

## 7. Giữ label le khi tổng hợp histogram

Khi tính percentile từ histogram Prometheus, label le chứa ranh giới bucket và phải được giữ lại cho đến khi gọi histogram_quantile.

p95 theo service và region:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, region, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

p95 theo service, region và route_group:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, region, route_group, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Nếu bỏ le trước khi tính quantile, bucket boundary bị mất và kết quả không còn đúng. Cũng không lấy trung bình p95 của từng pod để tạo p95 vùng; cần cộng bucket của các pod trong nhóm trước, sau đó mới tính percentile.

Nếu route_group có traffic thấp, percentile có thể thiếu ổn định. Hãy kiểm tra request count và chọn cửa sổ phù hợp. Một histogram có bucket không bao phủ ngưỡng SLO cũng có thể làm kết quả ước lượng kém chính xác; instrumentation phải được thiết kế cùng mục tiêu đo.

## 8. Phân biệt giữ chiều với tổng hợp metric

Không phải metric nào cũng dùng sum. Phép tổng hợp phải phản ánh ý nghĩa của dữ liệu:

| Loại metric | Phép tổng hợp thường dùng | Điều cần giữ |
|---|---|---|
| Counter request/error | rate hoặc increase trước, sau đó sum | service, region, route_group nếu cần |
| Histogram | sum bucket theo các chiều cần giữ | Bắt buộc giữ le tới lúc tính quantile |
| CPU utilization | avg để xem mức trung bình, max để tìm instance nóng | Có thể giữ instance khi chẩn đoán |
| Disk free | min để tìm node ít dung lượng nhất; sum nếu tính tổng pool | service, cluster hoặc volume group |
| Queue age | max để tìm công việc cũ nhất | queue, service, workload hoặc partition |
| Health trạng thái | min/max tùy ý nghĩa giá trị 0/1 | service và phạm vi triển khai |

Ví dụ, nếu queue age là gauge thể hiện tuổi message cũ nhất của mỗi partition, dùng max theo service/region để tìm partition có backlog cũ nhất:

~~~promql
max by (service, region) (
  queue_oldest_message_age_seconds
)
~~~

Nếu metric là CPU utilization theo instance, avg theo service/region có thể che giấu một instance nóng. Dùng max bổ sung để tìm điểm nóng:

~~~promql
max by (service, region) (
  instance_cpu_utilization_ratio
)
~~~

Một truy vấn trung bình và một truy vấn cực đại trả lời hai câu hỏi khác nhau. Không nên dùng một phép tổng hợp duy nhất cho mọi dashboard hoặc alert.

## 9. Tránh làm mất chiều trong recording rules

Recording rule giúp tái sử dụng truy vấn, nhưng nếu rule gộp quá sớm thì alert phía sau không thể khôi phục label đã bị loại bỏ.

Ví dụ recording rule giữ service và region:

~~~yaml
groups:
  - name: service-region-sli
    interval: 30s
    rules:
      - record: service_region:http_requests:rate5m
        expr: |
          sum by (service, region) (
            rate(http_requests_total{
              environment="production",
              outcome=~"good|bad"
            }[5m])
          )

      - record: service_region:http_errors:rate5m
        expr: |
          sum by (service, region) (
            rate(http_requests_total{
              environment="production",
              outcome="bad"
            }[5m])
          )

      - record: service_region:http_error_ratio:rate5m
        expr: |
          service_region:http_errors:rate5m
          /
          clamp_min(service_region:http_requests:rate5m, 0.000001)
~~~

Rule này giữ một chuỗi cho mỗi service/region. Nếu sau này cần alert theo route_group, phải tạo recording rule có route_group từ dữ liệu gốc hoặc tính trực tiếp ở alert rule. Không thể thêm route_group trở lại sau khi đã gộp nó đi.

Một cách tốt là xác định trước các cấp phân tích sẽ cần: service, service/region và service/region/route_group. Chỉ tạo các recording rule thực sự được dùng; không tạo mọi tổ hợp label vì chi phí series và rule evaluation sẽ tăng.

Tên recording rule nên thể hiện metric, phép tính và cửa sổ. Khi đổi schema label, kiểm tra các alert và dashboard phụ thuộc để tránh rule tiếp tục chạy nhưng âm thầm mất nhóm.

## 10. Hiểu rủi ro của sum by và sum without

sum by (service, region) chỉ giữ hai label được liệt kê. Đây là lựa chọn dễ review khi cần một tập chiều đầu ra cố định.

sum without (instance, pod) loại hai label được nêu và giữ tất cả label còn lại. Cách này thuận tiện nếu muốn giữ thêm một số chiều mới, nhưng có rủi ro: khi instrumentation thêm label route, container hoặc tenant_cohort, kết quả có thể tự động bị tách thành nhiều nhóm hơn dự kiến.

Với alert production, hãy ưu tiên by khi biết chính xác các chiều cần giữ. Dùng without khi đã kiểm tra schema và có lý do muốn giữ các chiều còn lại. Sau mỗi thay đổi instrumentation, kiểm tra số series và alert instance để phát hiện cardinality tăng ngoài ý muốn.

Không dùng without để giữ lại các label có cardinality cao. Việc một truy vấn hiện tại chạy nhanh không đảm bảo nó vẫn an toàn khi một label mới được thêm vào nguồn.

## 11. Phát hiện label thiếu và series biến mất

Một vùng không xuất hiện trong kết quả có thể có nhiều nguyên nhân:

- Vùng không có traffic theo lịch.
- Target còn tồn tại nhưng scrape thất bại.
- Toàn bộ target biến mất khỏi service discovery.
- Metric chưa được instrument hoặc label region không được gắn.
- Metric được phát nhưng đến trễ hoặc bị mất trong pipeline.

Không có series không đồng nghĩa giá trị bằng 0. Ví dụ, truy vấn up == 0 phát hiện target tồn tại nhưng scrape thất bại; nó không phát hiện được một target đã biến mất hoàn toàn khỏi discovery. Để phát hiện trường hợp đó, cần so sánh với inventory hoặc metric kỳ vọng từ nguồn độc lập.

Một kiểm tra scrape thất bại theo service/region:

~~~promql
count by (service, region) (
  up{environment="production"} == 0
)
~~~

Ở đây count đếm số target có giá trị up bằng 0. Dùng sum trên các mẫu bằng 0 sẽ không đếm được target lỗi. Nếu region biến mất hoàn toàn, truy vấn count cũng không trả về nhóm đó; cần một tín hiệu độc lập để phát hiện missing series.

Cũng cần kiểm tra giá trị label thiếu hoặc không chuẩn. Nếu một số metric không có region, Prometheus có thể nhóm chúng vào kết quả không mang label đó. Hãy sửa tại nguồn hoặc lớp relabeling, không tự gán một giá trị vùng giả để làm dashboard đầy đủ.

## 12. Giữ chiều tác động trong alert labels và routing

Các label được giữ trong kết quả biểu thức trở thành một phần của alert instance. Nếu biểu thức đã tổng hợp bỏ region, phần cấu hình labels phía sau không thể suy ra vùng thực sự bị ảnh hưởng.

Ví dụ alert theo service và region:

~~~yaml
groups:
  - name: service-region-alerts
    rules:
      - alert: ServiceRegionErrorRatioHigh
        expr: |
          (
            sum by (service, region) (
              rate(http_requests_total{
                environment="production",
                outcome="bad"
              }[5m])
            )
            /
            clamp_min(
              sum by (service, region) (
                rate(http_requests_total{
                  environment="production",
                  outcome=~"good|bad"
                }[5m])
              ),
              0.000001
            )
          ) > 0.02
        for: 5m
        labels:
          severity: warning
          impact_scope: region
          team: service-owner
        annotations:
          summary: "Lỗi cao tại {{ $labels.service }} / {{ $labels.region }}"
          description: "Kiểm tra SLI và traffic của vùng bị ảnh hưởng."
~~~

Label team trong ví dụ là giá trị minh họa; môi trường thực tế cần ánh xạ owner cụ thể. Alertmanager có thể dùng service, region, severity và team để routing hoặc grouping. Nếu cần thông báo riêng từng vùng, giữ region trong group_by. Nếu gom nhiều vùng vào một notification, template phải liệt kê rõ tất cả vùng để người trực không mất thông tin tác động.

Grouping thông báo không thay thế aggregation. PromQL quyết định alert instance nào tồn tại và label nào còn lại; Alertmanager chỉ gom các alert instance đã được tạo.

## 13. Kiểm soát cardinality khi giữ chiều dữ liệu

Giữ quá ít chiều làm mất lỗi cục bộ; giữ quá nhiều chiều làm hệ thống telemetry và cảnh báo quá tải. Một tổ hợp service, region, route_group, environment và cluster có thể tạo nhiều series, nhất là khi số route hoặc cluster lớn.

Các nguyên tắc kiểm soát:

- Chỉ giữ chiều giúp xác định phạm vi, owner hoặc hành động.
- Dùng route_group hữu hạn thay cho URL đầy đủ.
- Dùng tenant_cohort thay cho tenant ID khi có thể.
- Giữ instance/pod trong dashboard chẩn đoán, không mặc định dùng làm cấp page.
- Dùng logs/traces để điều tra request cụ thể.
- Theo dõi số lượng series và alert instance khi thêm label.
- Review các recording rule dùng without sau thay đổi schema.

Nếu một dimension không giúp thay đổi quyết định xử lý, hãy loại nó khỏi alert rule và cung cấp ở dashboard. Nếu dimension giúp phát hiện tác động của một nhóm người dùng có SLO riêng, giữ nó ở cấp tổng hợp có kiểm soát.

## 14. Quy trình chọn và giữ chiều cho truy vấn cảnh báo

Khi xây dựng truy vấn, thực hiện theo thứ tự:

1. Xác định SLI hoặc triệu chứng cần phát hiện.
2. Xác định cấp độ lỗi có thể xảy ra: service, region, zone, route_group hay cohort.
3. Chọn label ổn định có ở cả numerator và denominator.
4. Áp dụng rate/increase cho counter trước khi tổng hợp.
5. Tổng hợp tử số và mẫu số theo cùng tập label rồi mới chia.
6. Với histogram, giữ le đến khi tính quantile.
7. Chọn phép tổng hợp đúng ý nghĩa metric: sum, max, min hoặc avg.
8. Kiểm tra số mẫu, traffic thấp, label thiếu và missing series.
9. Giữ các label cần thiết trong alert instance để routing và grouping.
10. Kiểm thử tình huống một nhóm lỗi trong khi phần còn lại khỏe.

Ghi lại định nghĩa của từng label, đơn vị đo, cửa sổ đánh giá, owner và lý do giữ chiều đó. Khi service mở thêm region, endpoint hoặc workload, hãy xem lại truy vấn để bảo đảm các chiều mới được xử lý đúng.

## 15. Kiểm thử lỗi cục bộ trước khi bật page

Một bộ kiểm thử tối thiểu nên bao gồm:

- Một region lỗi, các region khác khỏe: truy vấn service/region phải phát hiện vùng lỗi.
- Một route_group lỗi, các luồng khác khỏe: truy vấn theo chức năng phải giữ đúng nhóm.
- Một pod lỗi nhưng replica còn lại khỏe: alert cấp service không nên tạo page riêng cho từng pod nếu không có yêu cầu.
- Traffic các vùng khác nhau: error ratio toàn service phải có trọng số theo tổng request.
- Counter reset: rate sau khi tổng hợp vẫn tính đúng.
- Histogram nhiều instance: le còn nguyên và percentile được tính sau khi cộng bucket.
- Một vùng không gửi metric: missing-series check phát hiện được khi đối chiếu inventory.
- Một label mới xuất hiện: truy vấn không tạo cardinality ngoài dự kiến.
- Alertmanager grouping: thông báo vẫn thể hiện đầy đủ service và region cần xử lý.

Có thể dùng Prometheus expression browser để kiểm tra từng truy vấn, promtool check rules để xác thực rule và promtool test rules với dữ liệu mẫu để kiểm tra firing/resolved. Kiểm tra cả giá trị và tập label đầu ra. Một con số đúng nhưng thiếu region hoặc route_group vẫn có thể khiến cảnh báo đi sai đội hoặc che khuất phạm vi.

Giữ các chiều dữ liệu cần thiết giúp truy vấn cảnh báo phát hiện được lỗi khu trú mà số liệu tổng thể không thể hiện. Khi dimension được chọn theo câu hỏi vận hành, label được chuẩn hóa và phép tổng hợp giữ đúng ý nghĩa SLI, đội trực có thể biết chính xác dịch vụ, vùng và chức năng nào đang gặp vấn đề. Kiểm soát cardinality và kiểm thử tập label đầu ra giúp duy trì khả năng phát hiện cục bộ khi hệ thống mở rộng.
