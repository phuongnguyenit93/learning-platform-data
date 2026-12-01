# Tổng hợp theo dịch vụ, vùng và phạm vi tác động

Một truy vấn cảnh báo có thể tính đúng tỷ lệ lỗi toàn hệ thống nhưng vẫn che giấu sự cố ở một dịch vụ, một vùng hoặc một luồng nghiệp vụ cụ thể. Ví dụ, phần lớn người dùng ở region A vẫn hoạt động bình thường trong khi region B gần như không thể phục vụ. Khi gộp tất cả request thành một tỷ lệ duy nhất, lượng traffic lớn ở region A có thể làm số đo tổng thể trông ổn định và khiến sự cố ở region B không được chú ý.

Trong module DEVOPS_ALERTING_STRATEGY, truy vấn cảnh báo cần cho biết dịch vụ nào đang suy giảm, sự cố nằm ở đâu và phạm vi ảnh hưởng lớn đến mức nào. Bài học này tập trung vào cách tổng hợp metrics theo service, region và các chiều tác động có thể hành động; cách giữ đúng phép tính khi gộp dữ liệu; và cách tránh làm mất tín hiệu hoặc tạo cardinality quá lớn.

## 1. Xác định câu hỏi vận hành trước khi viết truy vấn

Trước khi chọn hàm PromQL, hãy xác định người trực cần biết điều gì. Một truy vấn tốt thường trả lời một câu hỏi cụ thể:

- Dịch vụ nào đang có tỷ lệ lỗi hoặc latency vượt mục tiêu?
- Vấn đề xảy ra ở region nào, hay trên tất cả các vùng?
- Endpoint hoặc luồng nghiệp vụ nào đang chịu ảnh hưởng?
- Có bao nhiêu request hoặc giao dịch bị lỗi trong khoảng thời gian?
- Một vài instance gặp lỗi hay toàn bộ service/region đang suy giảm?
- Tác động có tập trung vào một nhóm workload hoặc tenant cohort không?

Các câu hỏi này tương ứng với các chiều tổng hợp khác nhau. Không nên đưa mọi label có sẵn vào một truy vấn. Mỗi chiều bổ sung cần giúp người trực xác định phạm vi, owner hoặc hành động tiếp theo.

Một mô hình phân tích thường có các cấp:

1. **Toàn nền tảng:** cho biết sức khỏe chung và xu hướng tổng thể.
2. **Dịch vụ:** xác định service nào có triệu chứng.
3. **Vùng triển khai:** xác định region hoặc availability zone bị ảnh hưởng.
4. **Luồng hoặc endpoint:** tìm hành vi người dùng cụ thể đang suy giảm.
5. **Thành phần nội bộ:** instance, pod, dependency hoặc queue giúp khoanh vùng nguyên nhân.

Alert page thường nên ở cấp có owner và hành động rõ. Các cấp chi tiết hơn có thể xuất hiện trong dashboard hoặc trong phần điều tra của runbook.

## 2. Chuẩn hóa label trước khi tổng hợp

Prometheus tổng hợp các time series dựa trên label. Nếu cùng một khái niệm được ghi bằng tên label hoặc giá trị khác nhau, truy vấn có thể bỏ sót dữ liệu hoặc tạo ra nhiều nhóm không cần thiết.

Một bộ label thường hữu ích cho cảnh báo dịch vụ:

| Label | Ý nghĩa | Lưu ý |
|---|---|---|
| service | Tên dịch vụ logic | Dùng tên ổn định giữa các replica |
| region | Khu vực triển khai hoặc phục vụ request | Chuẩn hóa mã vùng, không trộn region với zone |
| environment | Môi trường như production hoặc staging | Không gộp môi trường khác nhau khi tính SLO |
| route | Route template hoặc tên luồng nghiệp vụ | Không dùng URL chứa ID động |
| team | Đội sở hữu | Cần nhất quán để định tuyến |
| severity | Mức độ cảnh báo | Thường là label của alert, không phải chiều của SLI |
| cluster | Cụm hạ tầng | Chỉ giữ nếu có hành động riêng theo cluster |

Một metric request có thể trông như sau:

~~~text
http_requests_total{
  service="checkout",
  region="ap-southeast-1",
  environment="production",
  route="/orders/{id}/pay",
  outcome="bad"
}
~~~

Các tên và giá trị chỉ minh họa. Điều quan trọng là metric good và bad dùng cùng schema label, region được gắn tại ranh giới phù hợp và route là template ổn định. Nếu một metric không có label region còn metric khác có, phép ghép giữa hai kết quả có thể không hoạt động như mong đợi.

Không đưa user ID, session ID, request ID, email, IP tùy ý hoặc URL động vào label metrics. Những giá trị này tạo cardinality lớn, làm tăng chi phí lưu trữ và có thể đưa dữ liệu nhạy cảm vào telemetry. Khi cần điều tra một request cụ thể, dùng trace ID hoặc correlation ID trong logs/traces có kiểm soát truy cập.

## 3. Hiểu by, without và tập label đầu ra

Trong PromQL, phép tổng hợp quyết định label nào còn lại trên kết quả.

- SUM BY (service, region) cộng các chuỗi có cùng service và region, giữ đúng hai label này.
- SUM WITHOUT (instance, pod) cộng các chuỗi sau khi loại instance và pod, đồng thời giữ các label còn lại.
- AVG BY, MAX BY, MIN BY và COUNT BY thực hiện phép tính tương ứng trên từng nhóm.

Với cảnh báo cần có cấu trúc ổn định, BY thường dễ review hơn vì chỉ rõ các chiều được giữ lại. WITHOUT hữu ích khi muốn loại một vài label hạ tầng nhưng vẫn giữ các label khác. Tuy nhiên, nếu instrumentation bổ sung label mới, truy vấn WITHOUT có thể tự động tạo thêm nhóm và thay đổi số lượng alert.

Ví dụ, tổng request rate theo dịch vụ và vùng:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

Kết quả là một chuỗi cho mỗi cặp service/region. Instance và pod đã được gộp. Nếu cần biết thêm endpoint, dùng SUM BY (service, region, route), nhưng chỉ khi route là chiều mà đội có thể hành động.

Với counter, luôn áp dụng RATE hoặc INCREASE trước khi tổng hợp. Nếu cộng counter thô giữa các instance rồi mới tính rate, reset của một instance có thể làm sai kết quả. Mẫu đúng là:

~~~promql
sum by (service, region) (
  rate(http_requests_total[5m])
)
~~~

Không nên thay bằng rate(sum(http_requests_total)[5m]) vì đó không phải cách tổng hợp counter an toàn trong PromQL.

## 4. Tính error ratio theo service và region

Để tìm dịch vụ và vùng có tỷ lệ lỗi cao, tử số và mẫu số phải được tổng hợp trên cùng tập label. Ví dụ:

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

Kết quả cho biết error ratio của từng cặp service/region. Mẫu số chỉ gồm request thuộc tập good hoặc bad đã được định nghĩa cho SLI. Cần thống nhất cách phân loại timeout, lỗi dependency, lỗi nghiệp vụ, request bị hủy và request nội bộ.

Không dùng trung bình đơn giản của các tỷ lệ vùng để tạo tỷ lệ toàn hệ thống. Ví dụ:

- Region A có 1 lỗi trên 10 request: 10%.
- Region B có 10 lỗi trên 1.000 request: 1%.

Trung bình số học của hai tỷ lệ là 5,5%, nhưng tỷ lệ gộp đúng là 11 lỗi trên 1.010 request, xấp xỉ 1,09%. Tỷ lệ tổng thể phải được tính từ tổng số lỗi chia cho tổng số request, tức là tỷ lệ có trọng số theo traffic.

Truy vấn error ratio toàn dịch vụ:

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

Truy vấn theo region giúp phát hiện lỗi cục bộ; truy vấn toàn service cho biết trải nghiệm tổng thể. Hai góc nhìn bổ sung cho nhau. Nếu SLO chỉ cam kết ở cấp toàn dịch vụ, không nhất thiết mọi region có tỷ lệ lỗi cao đều phải tạo page. Nếu từng region có cam kết hoặc nhóm người dùng riêng, cảnh báo theo vùng có thể là điều kiện độc lập.

clamp_min chỉ tránh phép chia cho mẫu số bằng 0. Nếu các chuỗi thời gian vẫn tồn tại nhưng không có request trong cửa sổ, mẫu số bị thay bằng giá trị nhỏ nhất và tỷ lệ có thể hiện thành 0; đó không phải bằng chứng dịch vụ khỏe mà là SLI không có đủ mẫu để đánh giá. Với alert production, hãy thêm điều kiện lưu lượng tối thiểu phù hợp hoặc dùng synthetic check cho dịch vụ ít traffic. Nó cũng không giải quyết missing data. Hãy có cảnh báo riêng cho scrape failure, mất telemetry và traffic bất thường ở các luồng phải hoạt động liên tục.

## 5. Giữ số lượng lỗi tuyệt đối bên cạnh tỷ lệ

Error ratio cho biết mức độ tương đối; số lỗi tuyệt đối cho biết quy mô tác động. Một tỷ lệ 5% trên 20 request có thể là một lỗi nhỏ về số lượng, trong khi 0,2% trên hàng triệu request có thể ảnh hưởng tới rất nhiều người dùng.

Đếm số lỗi theo service và region trong 15 phút:

~~~promql
sum by (service, region) (
  increase(http_requests_total{
    environment="production",
    outcome="bad"
  }[15m])
)
~~~

Có thể kết hợp ratio và volume trong dashboard hoặc rule. Nếu chỉ page khi tỷ lệ vượt ngưỡng, cần cân nhắc dịch vụ traffic thấp và các thao tác có mức độ quan trọng cao. Nếu chỉ page theo số lỗi tuyệt đối, dịch vụ traffic lớn có thể tạo nhiều cảnh báo dù tỷ lệ rất thấp. SLI và chính sách tác động quyết định cách kết hợp.

Để xem các vùng có số lỗi lớn nhất:

~~~promql
topk(
  5,
  sum by (service, region) (
    increase(http_requests_total{
      environment="production",
      outcome="bad"
    }[15m])
  )
)
~~~

TOPK hữu ích cho dashboard điều tra và phát hiện nơi tập trung lỗi. Tuy nhiên, không nên chỉ dùng TOPK làm nguồn cảnh báo cho mọi vùng: một region có thể biến mất khỏi top 5 khi các vùng khác xấu hơn, dù bản thân nó vẫn đang vi phạm SLO. Cảnh báo nên đánh giá từng nhóm theo điều kiện độc lập; TOPK là cách sắp xếp để ưu tiên điều tra.

## 6. Tổng hợp latency theo service, region và route

Với histogram, cần giữ label LE trong phép tổng hợp để HISTOGRAM_QUANTILE có thể tính phân vị. Ví dụ p95 latency theo service và region:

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

Kết quả là p95 cho mỗi service/region. Nếu cần phân tích theo route, thêm route vào tập label:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, region, route, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Không bỏ LE trước khi gọi HISTOGRAM_QUANTILE. Nếu tổng hợp chỉ theo service và region, bucket boundary sẽ mất và phép tính phân vị không còn đúng. Cũng cần xác nhận metric là histogram có bucket phù hợp với ngưỡng SLO và đơn vị là giây hay mili giây.

Percentile gộp theo service/region mô tả phân phối request tổng hợp trong nhóm. Nó không phải trung bình của p95 từng instance hoặc từng route. Nếu muốn SLI theo endpoint, hãy tính phân vị riêng theo route rồi đánh giá theo mục tiêu của endpoint đó. Nếu route có traffic rất thấp, p95 có thể thiếu ổn định; cần xem số mẫu hoặc dùng một SLI khác.

## 7. Phân biệt phạm vi service, region, zone và instance

Các chiều hạ tầng có thể giúp khoanh vùng nhưng không phải chiều nào cũng tương ứng với tác động người dùng.

- **Service:** đơn vị logic có owner và SLO.
- **Region:** khu vực phục vụ traffic hoặc nơi triển khai, thường có thể chuyển traffic hoặc kích hoạt phương án dự phòng.
- **Availability zone:** vùng lỗi nhỏ hơn trong một region; hữu ích khi điều tra hạ tầng.
- **Cluster:** cụm điều phối hoặc hạ tầng có thể có giới hạn và owner riêng.
- **Instance / pod:** đơn vị thực thi; hữu ích cho chẩn đoán, thường không nên là cấp page chính nếu replica khác vẫn phục vụ tốt.

Ví dụ, tỷ lệ lỗi theo instance:

~~~promql
sum by (service, region, instance) (
  rate(http_requests_total{
    outcome="bad",
    environment="production"
  }[5m])
)
~~~

Truy vấn này giúp tìm instance phát sinh lỗi. Để đánh giá phạm vi vùng, bỏ instance khỏi nhóm:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    outcome="bad",
    environment="production"
  }[5m])
)
~~~

Nếu chỉ một pod có lỗi trong khi service và region vẫn đạt SLO, có thể cần xử lý tự động hoặc ticket hạ tầng. Nếu toàn region suy giảm, cần xem xét page tới đội sở hữu vùng hoặc dịch vụ. Mức phản ứng phụ thuộc vào khả năng phục vụ còn lại, tác động và hành động sẵn có.

## 8. Đo phạm vi ảnh hưởng theo endpoint hoặc luồng nghiệp vụ

Một service có thể phục vụ nhiều chức năng với mức độ quan trọng khác nhau. Nếu chỉ tổng hợp theo service, lỗi ở chức năng thanh toán có thể bị che bởi lượng request đọc dữ liệu thành công.

Tỷ lệ lỗi theo service, region và route:

~~~promql
sum by (service, region, route) (
  rate(http_requests_total{
    environment="production",
    outcome="bad"
  }[5m])
)
/
clamp_min(
  sum by (service, region, route) (
    rate(http_requests_total{
      environment="production",
      outcome=~"good|bad"
    }[5m])
  ),
  0.000001
)
~~~

Dùng route template như /orders/{id}/pay hoặc tên nghiệp vụ ổn định như checkout_submit. Tránh dùng path thực chứa order ID, user ID hoặc tham số tùy ý. Nếu route có quá nhiều giá trị, truy vấn có thể tạo hàng nghìn series và hàng nghìn alert instance.

Nên chọn một tập route có ý nghĩa vận hành: thanh toán, đăng nhập, tìm kiếm, tạo đơn hoặc tải báo cáo. Các route phụ có thể được tổng hợp thành nhóm khác. Khi cần xem dependency, dùng label dependency hoặc metric riêng về kết quả gọi dependency; không suy ra nguyên nhân chỉ từ route có lỗi.

## 9. Xác định vùng và nhóm bị ảnh hưởng khi tổng thể vẫn khỏe

Trong hệ thống multi-region, một tỷ lệ lỗi toàn cầu có thể che giấu lỗi khu vực. Hãy tạo dashboard và rule theo service/region để nhìn rõ sự phân bố.

Tỷ lệ lỗi theo vùng:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    outcome="bad",
    environment="production"
  }[5m])
)
/
clamp_min(
  sum by (service, region) (
    rate(http_requests_total{
      outcome=~"good|bad",
      environment="production"
    }[5m])
  ),
  0.000001
)
~~~

Tỷ lệ lỗi toàn service:

~~~promql
sum by (service) (
  rate(http_requests_total{
    outcome="bad",
    environment="production"
  }[5m])
)
/
clamp_min(
  sum by (service) (
    rate(http_requests_total{
      outcome=~"good|bad",
      environment="production"
    }[5m])
  ),
  0.000001
)
~~~

So sánh hai kết quả để biết vấn đề khu vực có làm suy giảm SLO toàn dịch vụ hay không. Nếu traffic tự chuyển sang vùng khác, kiểm tra cả tỷ lệ chuyển vùng, saturation ở vùng đích và latency sau failover. Region nguồn có thể mất traffic nên error ratio giảm hoặc không còn mẫu; điều đó không có nghĩa vùng đã phục hồi.

Khi cần biết vùng nào có traffic nhưng không trả request thành công, hãy theo dõi request rate, health check từ nhiều vị trí và trạng thái routing. Tránh dựa duy nhất vào metric request của service để phát hiện region hoàn toàn mất khả năng tiếp cận, vì chính telemetry từ vùng đó có thể cũng biến mất.

## 10. Recording rules cho truy vấn lặp lại

Các phép tổng hợp theo service/region thường được dùng trong dashboard, alert và báo cáo. Có thể tạo recording rules để chuẩn hóa biểu thức và giảm việc lặp lại truy vấn dài.

Ví dụ:

~~~yaml
groups:
  - name: service-region-recording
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

Tên recording rule nên theo quy ước của nhóm và mô tả rõ phép tính, đơn vị cùng cửa sổ. Cần đảm bảo các rule được đánh giá trong cùng group hoặc có thứ tự và khoảng thời gian phù hợp. Khi thay đổi label schema, phải kiểm tra các recording rule và alert phụ thuộc.

Recording rule giúp tái sử dụng nhưng cũng tạo một lớp phụ thuộc mới. Cần xác minh dữ liệu đầu vào không thiếu label, metric không bị đổi nghĩa và rule evaluation không trễ quá mức. Không dùng recording rule để che giấu lỗi trong định nghĩa SLI.

## 11. Ví dụ alert theo service và region

Một rule cảnh báo khi error ratio vượt 2% trong ít nhất 5 phút cho từng service/region có thể viết như sau:

~~~yaml
groups:
  - name: service-region-alerts
    rules:
      - alert: ServiceRegionHighErrorRatio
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
          and on (service, region)
          (
            sum by (service, region) (
              rate(http_requests_total{
                environment="production",
                outcome=~"good|bad"
              }[5m])
            ) > 5
          )
        for: 5m
        labels:
          severity: warning
          team: platform-oncall
        annotations:
          summary: "Error ratio cao tại {{ $labels.service }} / {{ $labels.region }}"
          description: "Tỷ lệ lỗi vượt 2% trong ít nhất 5 phút."
~~~

Kết quả của biểu thức giữ label service và region nên Prometheus tạo một alert instance cho từng cặp có điều kiện đúng. Label team và severity được thêm vào alert để định tuyến; cần bảo đảm service owner có thể được ánh xạ chính xác. Nếu mọi service đều được gửi tới một đội nền tảng, hãy xem đó là chính sách có chủ đích và có tuyến chuyển tiếp tới đội chịu trách nhiệm.

Ngưỡng 2% và điều kiện trên 5 request/giây chỉ là ví dụ. Với SLO availability 99,9%, 2% lỗi trong cửa sổ ngắn là burn rate 20 lần, nhưng vẫn cần xem traffic, cửa sổ dài và mức ảnh hưởng trước khi chọn severity page. Điều kiện traffic dùng cùng cặp label service/region để chỉ giữ các nhóm có đủ mẫu; giá trị thực tế phải dựa trên tải bình thường và độ quan trọng của luồng. Một cảnh báo theo vùng cũng có thể là cảnh báo điều tra nếu SLO chỉ cam kết ở cấp toàn dịch vụ.

## 12. Giữ phạm vi tác động rõ mà không tạo cardinality quá lớn

Mỗi label được giữ lại sau tổng hợp có thể tạo thêm một chuỗi kết quả và một alert instance. Nếu nhóm theo service, region, route, tenant, instance và pod cùng lúc, số nhóm có thể tăng rất nhanh.

Hãy phân biệt:

- **Chiều bắt buộc:** service, region hoặc environment để xác định owner và phạm vi.
- **Chiều hữu ích khi điều tra:** route, dependency, cluster hoặc zone.
- **Chiều có cardinality cao:** user ID, request ID, session ID, URL động và tenant ID không giới hạn.

Một chiến lược thường hiệu quả là page ở cấp service/region, sau đó cung cấp liên kết dashboard có bộ lọc route, instance hoặc dependency. Với multi-tenant, có thể nhóm theo cohort, plan hoặc tier thay vì mỗi tenant. Nếu cần phát hiện tenant gây ảnh hưởng tới tài nguyên dùng chung, dùng hệ thống phân tích riêng để tìm top offender và tạo tín hiệu có cardinality được kiểm soát.

Không nên xóa region khỏi mọi phép tổng hợp chỉ để giảm số alert. Nếu region là phạm vi có thể hành động, giữ nó trong alert labels. Ngược lại, nếu instance không có owner hoặc hành động riêng, gộp instance để tránh tạo page cho từng replica.

## 13. Kiểm tra dữ liệu thiếu và nhãn không nhất quán

Một truy vấn có thể trả về ít nhóm hơn mong đợi vì metric không được phát ra, nhãn bị thiếu hoặc một vùng không gửi telemetry. Không có series không đồng nghĩa với giá trị bằng 0.

Các kiểm tra nên bao gồm:

- So sánh số service/region có metric request với danh sách phạm vi triển khai kỳ vọng.
- Theo dõi scrape health bằng metric up.
- Kiểm tra label service và region có được gắn nhất quán trên tất cả instance không.
- Phát hiện region không còn series trong khi traffic hoặc inventory cho biết vùng đó phải hoạt động.
- Tách cảnh báo missing telemetry khỏi cảnh báo SLI suy giảm.

Ví dụ xem số target scrape lỗi theo service và region:

~~~promql
count by (service, region) (
  up{environment="production"} == 0
)
~~~

Biểu thức giả định các target có label service, region và environment. COUNT BY đếm số target có up bằng 0; dùng SUM BY ở đây sẽ cộng các giá trị mẫu bằng 0 và không đếm được target lỗi. Nếu toàn bộ target của một region biến mất khỏi service discovery, truy vấn này cũng không có series cho region đó. Muốn phát hiện vùng mất hoàn toàn, cần đối chiếu với inventory hoặc metric kỳ vọng được phát từ một nguồn độc lập.

Nếu nhãn region bị thiếu, Prometheus có thể gom các chuỗi đó vào một nhóm không có giá trị region. Cần sửa instrumentation hoặc relabeling ở nguồn; không nên gán region giả để làm truy vấn trông đầy đủ.

## 14. Quy trình thiết kế truy vấn tổng hợp

Khi tạo truy vấn mới, hãy đi theo trình tự:

1. Xác định câu hỏi vận hành và hành động cần thực hiện.
2. Chọn metric đại diện cho SLI hoặc tín hiệu chẩn đoán.
3. Xác nhận counter, gauge hoặc histogram và đơn vị đo.
4. Chọn label chiều tác động có giá trị: service, region, route hoặc cohort.
5. Áp dụng rate/increase cho counter trước khi tổng hợp.
6. Dùng cùng tập label cho tử số và mẫu số khi tính ratio.
7. Giữ le khi tổng hợp histogram trước khi tính percentile.
8. So sánh tỷ lệ với số lượng tuyệt đối và traffic.
9. Kiểm tra cardinality, missing series, label mismatch và trường hợp traffic bằng không.
10. Kiểm thử với dữ liệu theo service, region và phạm vi bị ảnh hưởng trước khi định tuyến alert.

Một truy vấn cần có chủ sở hữu, định nghĩa metric, cửa sổ đánh giá và ý nghĩa của từng label. Nếu người trực không thể giải thích một dòng kết quả đại diện cho nhóm request nào hoặc hành động gì, cần đơn giản hóa phép tổng hợp.

## 15. Kiểm thử truy vấn và alert trước khi đưa vào lịch trực

Kiểm thử nên có các trường hợp sau:

- Một service khỏe, một service lỗi: chỉ nhóm bị lỗi vượt ngưỡng.
- Một region lỗi, các region khác khỏe: cảnh báo giữ đúng label region.
- Một endpoint quan trọng lỗi trong khi endpoint khác khỏe: truy vấn theo route phát hiện được.
- Traffic giữa các region khác nhau: tỷ lệ toàn service được tính theo tổng lỗi chia tổng request.
- Counter reset ở một instance: rate sau tổng hợp vẫn hợp lý.
- Histogram có nhiều instance: le được giữ và p95 có giá trị đúng.
- Một target scrape lỗi hoặc biến mất: missing telemetry được phát hiện độc lập.
- Một nhóm có rất ít request: không diễn giải percentile hoặc tỷ lệ thiếu mẫu như kết luận chắc chắn.
- Label mới xuất hiện: truy vấn BY không tạo nhóm ngoài dự kiến; truy vấn WITHOUT được review lại.

Có thể dùng Prometheus expression browser để kiểm tra từng phần, sau đó dùng promtool check rules và promtool test rules để xác minh cấu hình và kết quả theo dữ liệu giả lập. Khi thay đổi cách tổng hợp, cần kiểm tra cả alert labels vì chúng quyết định grouping, inhibition và routing ở Alertmanager.

## 16. Đưa kết quả truy vấn vào thông báo có thể hành động

Thông báo nên giữ các label cần thiết để người nhận hiểu phạm vi ngay khi đọc. Ví dụ:

~~~yaml
annotations:
  summary: "{{ $labels.service }} lỗi cao tại {{ $labels.region }}"
  description: "Tỷ lệ lỗi vượt ngưỡng trong cửa sổ đánh giá. Kiểm tra dashboard theo service và region để xác định route bị ảnh hưởng."
  runbook_url: "https://runbooks.example/service-region/high-error-ratio"
~~~

Nếu truy vấn giữ route, có thể đưa route vào thông báo khi cardinality thấp và tên route có ý nghĩa. Tránh nhồi mọi label vào nội dung. Liên kết dashboard nên mở đúng bộ lọc service, region và khoảng thời gian; runbook cần hướng dẫn cách xác nhận phạm vi, so sánh vùng khác và kiểm tra routing/failover.

Các alert có cùng service và region có thể được grouping ở Alertmanager. Vì vậy, label nên ổn định và có ý nghĩa. Nếu alert instance mang label không cần thiết như pod hoặc instance, mỗi replica có thể tạo một thông báo riêng. Nếu bỏ region, các sự cố ở những vùng khác nhau có thể bị gom thành một nhóm và người trực không nhận ra phạm vi địa lý.

Truy vấn tổng hợp theo service, vùng và phạm vi tác động giúp nối dữ liệu metrics với quyết định vận hành. Khi label được chuẩn hóa, phép tính được tổng hợp đúng và chiều phân tích được chọn theo hành động, cảnh báo sẽ chỉ rõ dịch vụ nào gặp vấn đề, vấn đề nằm ở đâu và mức ảnh hưởng cần xử lý ra sao.
