# Thiết kế cảnh báo độ trễ theo tỷ lệ yêu cầu đạt mục tiêu

Một dịch vụ có thể có độ trễ trung bình thấp nhưng vẫn khiến một phần người dùng phải chờ quá lâu. Vì vậy, khi cam kết chất lượng được diễn đạt theo tỷ lệ yêu cầu hoàn thành trong một giới hạn thời gian, cảnh báo cần đo trực tiếp tỷ lệ yêu cầu đạt mục tiêu. Cách này cho biết bao nhiêu request đang đáp ứng trải nghiệm đã cam kết và tốc độ suy giảm đang tiêu thụ error budget nhanh đến mức nào.

Trong **DEVOPS_ALERTING_STRATEGY**, cảnh báo dựa trên SLO cần kết nối tín hiệu sức khỏe dịch vụ với mức ảnh hưởng tới người dùng. Bài này tập trung vào latency SLI dạng tỷ lệ: ví dụ “ít nhất 99% request phải hoàn tất trong 300 ms”. Nội dung đi từ định nghĩa SLI/SLO, đo tỷ lệ request đạt ngưỡng bằng histogram, tính burn rate, chọn cửa sổ cảnh báo, đến định tuyến và kiểm thử.

## 1. Diễn đạt mục tiêu độ trễ thành SLI

Trước khi viết rule, cần chuyển cam kết trải nghiệm thành một điều kiện có thể đo. Một latency SLI dạng tỷ lệ thường có dạng:

\[
\text{Latency SLI} = \frac{\text{số request có độ trễ trong ngưỡng}}{\text{tổng số request hợp lệ}}
\]

Ví dụ, nếu mục tiêu là 99% request hoàn tất trong 300 ms, một request được tính là **tốt (good)** khi độ trễ nhỏ hơn hoặc bằng 300 ms; request vượt 300 ms được tính là **không tốt (bad)**. Tỷ lệ good là số request tốt chia tổng request hợp lệ. Tỷ lệ bad là phần còn lại:

\[
\text{Bad ratio} = 1 - \text{Good ratio}
\]

Một SLO minh họa:

| Thành phần | Giá trị |
|---|---|
| Dịch vụ | checkout-api |
| SLI | Tỷ lệ HTTP request hoàn tất trong không quá 300 ms |
| SLO target | 99% request đạt ngưỡng |
| Cửa sổ SLO | 30 ngày trượt |
| Good event | Request có duration ≤ 300 ms |
| Bad event | Request có duration > 300 ms |
| Error budget | 1% request trong cửa sổ 30 ngày được phép vượt 300 ms |

Các con số trên chỉ là ví dụ. Ngưỡng 300 ms phải dựa trên trải nghiệm người dùng, hành trình nghiệp vụ, phân tích tải và cam kết của dịch vụ. Một API nội bộ, thao tác thanh toán và truy vấn báo cáo có thể cần các mục tiêu khác nhau.

### Chọn đúng tập request

Mẫu số phải đại diện cho đúng tập request mà SLO cam kết. Cần quyết định rõ:

- Có tính request thành công và request lỗi vào cùng SLI hay theo dõi availability riêng?
- Có loại trừ health check, metrics scrape, synthetic traffic hoặc request nội bộ không?
- Các route có cùng mục tiêu độ trễ hay cần SLO riêng?
- Request bị hủy bởi client, timeout hoặc bị retry được tính như thế nào?
- Có tính mọi vùng, phiên bản và replica production hay chỉ một phạm vi xác định?

Quy tắc loại trừ phải được định nghĩa trước và áp dụng nhất quán cho cả tử số lẫn mẫu số. Không nên bỏ request chậm hoặc lỗi khỏi mẫu số chỉ để làm tỷ lệ SLI đẹp hơn. Nếu một nhóm route có mục tiêu khác nhau, hãy tách SLI theo route hoặc workload thay vì gộp các mục tiêu không tương đương.

## 2. Tỷ lệ request đạt mục tiêu và percentile

Tỷ lệ request trong ngưỡng và percentile có liên hệ, nhưng cách diễn đạt và cách tổng hợp khác nhau.

| Cách đo | Câu hỏi trả lời | Điểm cần chú ý |
|---|---|---|
| Tỷ lệ request ≤ ngưỡng | Bao nhiêu phần trăm request đạt cam kết? | Phù hợp trực tiếp với SLO dạng “x% request dưới y ms” |
| p95/p99 latency | Phân vị độ trễ thứ 95/99 là bao nhiêu? | Hữu ích để xem hình dạng đuôi phân phối, cần cẩn thận khi tổng hợp |
| Average latency | Độ trễ trung bình là bao nhiêu? | Có thể che khuất nhóm request rất chậm |

Nếu SLO là “99% request không quá 300 ms”, tỷ lệ request trong ngưỡng là phép đo trực tiếp. p99 cũng có thể diễn đạt một đặc tính gần tương đương khi phân phối và cách ước lượng phù hợp, nhưng percentile không cho biết trực tiếp tỷ lệ request xấu đã tiêu thụ error budget trong một cửa sổ. Ngoài ra, không thể lấy trung bình p99 của nhiều replica để suy ra p99 toàn dịch vụ. Với classic histogram, có thể cộng số request trong bucket rồi tính tỷ lệ trên toàn bộ request.

Không nên chỉ dùng average latency làm cảnh báo cho một SLO về tỷ lệ. Ví dụ, 99 request mất 100 ms và một request mất 5 giây có average khoảng 149 ms; trung bình vẫn thấp dù một request đã vi phạm ngưỡng 300 ms nghiêm trọng. Tỷ lệ good/bad giữ lại thông tin về phần request nằm ngoài mục tiêu.

## 3. Thu thập dữ liệu độ trễ bằng histogram

Để tính tỷ lệ request không vượt một ngưỡng cố định, metric histogram cần có bucket tại ngưỡng đó hoặc một bucket phù hợp theo định nghĩa SLI. Với Prometheus classic histogram, các chuỗi thường có dạng:

- http_request_duration_seconds_bucket: số lượng request có duration nhỏ hơn hoặc bằng giới hạn bucket le.
- http_request_duration_seconds_count: tổng số request đã quan sát.
- http_request_duration_seconds_sum: tổng thời gian của các request, hữu ích để tính average.

Các bucket là tích lũy. Nếu bucket le="0.3" có giá trị 950 và _count là 1000 trong cùng phạm vi, thì 950/1000 = 95% request hoàn tất trong không quá 300 ms. Tỷ lệ bad là 5%.

PromQL minh họa cho tỷ lệ good trong 5 phút:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    le="0.3", environment="production"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
~~~

Tỷ lệ bad trong cùng cửa sổ:

~~~promql
1 - (
  sum by (service) (
    rate(http_request_duration_seconds_bucket{
      le="0.3", environment="production"
    }[5m])
  )
  /
  sum by (service) (
    rate(http_request_duration_seconds_count{
      environment="production"
    }[5m])
  )
)
~~~

Đây là phép tính trên classic histogram. Cần bảo đảm bucket le="0.3" thực sự được cấu hình và cả tử số, mẫu số sử dụng cùng bộ lọc dịch vụ, môi trường, route và loại request. Nếu bucket không tồn tại, truy vấn không thể đo đúng ngưỡng. Với native histogram hoặc hệ thống telemetry khác, cách truy vấn có thể khác; phải xác minh semantics trước khi dùng làm SLI.

### Chọn bucket và nhãn

Bucket tại ngưỡng SLO giúp tính tỷ lệ trực tiếp và dễ giải thích. Không cần tạo quá nhiều bucket, nhưng cần có ranh giới đủ gần các ngưỡng trải nghiệm quan trọng. Các nhãn như service, environment và route nên ổn định. Tránh dùng user_id, request ID hoặc URL chứa giá trị động vì cardinality cao có thể làm tăng chi phí lưu trữ và truy vấn.

Khi tổng hợp nhiều replica, hãy cộng rate của bucket và count trước, rồi mới chia. Không tính tỷ lệ từng replica rồi lấy trung bình không trọng số, vì mỗi replica có thể xử lý lượng request khác nhau. Nếu route có mục tiêu khác nhau, giữ route trong phép nhóm và định nghĩa SLO riêng.

## 4. Từ SLO đến error budget

Error budget là phần request được phép không đạt SLI trong cửa sổ SLO. Nếu SLO yêu cầu 99% request trong ngưỡng 300 ms, tỷ lệ bad cho phép là:

\[
\text{Allowed bad ratio} = 1 - 0.99 = 0.01
\]

Tức 1% request trong cửa sổ 30 ngày có thể vượt 300 ms. Nếu có 10 triệu request hợp lệ trong cửa sổ, error budget tương ứng khoảng 100.000 request bad. Đây là ngân sách theo số request, không phải số phút dịch vụ ngừng hoạt động.

Tỷ lệ good/bad trong cửa sổ ngắn cho biết tình trạng hiện tại. Để hiểu tốc độ tiêu thụ budget, dùng **burn rate**:

\[
\text{Burn rate} = \frac{\text{Observed bad ratio}}{\text{Allowed bad ratio}}
\]

Ví dụ với SLO 99%:

| Bad ratio quan sát | Burn rate | Diễn giải |
|---:|---:|---|
| 0,5% | 0,5x | Tiêu thụ budget chậm bằng một nửa tốc độ cho phép trung bình |
| 1% | 1x | Đang tiêu thụ đúng tốc độ trung bình của budget |
| 3% | 3x | Tiêu thụ budget nhanh gấp 3 lần |
| 10% | 10x | Tiêu thụ budget nhanh gấp 10 lần |

Burn rate lớn hơn 1 không tự động có nghĩa phải page. Cần kết hợp tốc độ, thời gian kéo dài, lượng request, tác động người dùng và chính sách phản hồi. Một spike rất ngắn trên vài request có thể không cần đánh thức người trực; một burn rate cao kéo dài trên lưu lượng lớn có thể cần page ngay.

## 5. Dùng cửa sổ ngắn và dài để phát hiện burn rate

Một cửa sổ ngắn phản ứng nhanh với sự cố mới, nhưng dễ bị ảnh hưởng bởi spike hoặc ít mẫu. Một cửa sổ dài ổn định hơn và cho biết vấn đề có kéo dài hay không, nhưng có thể làm chậm phát hiện. Kết hợp hai cửa sổ giúp alert vừa nhạy vừa có xác nhận rằng vấn đề vẫn đang xảy ra.

Với SLO 99% trên cửa sổ 30 ngày, có thể tham khảo hai mức minh họa:

| Loại cảnh báo | Cửa sổ dài | Cửa sổ ngắn | Burn rate ở cả hai cửa sổ | Ý nghĩa ngân sách xấp xỉ |
|---|---:|---:|---:|---|
| Fast burn | 1 giờ | 5 phút | 14,4x | 1 giờ ở 14,4x tiêu thụ khoảng 2% budget 30 ngày |
| Slow burn | 6 giờ | 30 phút | 6x | 6 giờ ở 6x tiêu thụ khoảng 5% budget 30 ngày |

Tỷ lệ budget tiêu thụ trong một khoảng thời gian có thể ước lượng bằng:

\[
\text{Budget consumed} \approx \text{Burn rate} \times \frac{\text{Alert window}}{\text{SLO window}}
\]

Các mức 14,4x và 6x là điểm khởi đầu phổ biến cho SLO 30 ngày, không phải ngưỡng bắt buộc. Đội sở hữu cần chọn mức dựa trên mức độ quan trọng của dịch vụ, thời gian phản hồi, lưu lượng và phần budget chấp nhận tiêu thụ trước khi page hoặc tạo ticket.

### Vì sao cần cả hai cửa sổ

Giả sử tỷ lệ request chậm tăng mạnh trong 5 phút rồi nhanh chóng hồi phục. Cửa sổ 5 phút sẽ thể hiện spike, nhưng cửa sổ 1 giờ có thể chưa vượt ngưỡng fast burn. Alert kết hợp hai điều kiện sẽ tránh page cho một spike ngắn không còn tiếp diễn. Nếu cả cửa sổ 5 phút và 1 giờ đều cho thấy burn rate rất cao, có bằng chứng vấn đề đang nghiêm trọng và kéo dài đủ lâu để cần hành động.

Không nên thay cửa sổ ngắn bằng một for rất dài. Cửa sổ dài đã cung cấp xác nhận về xu hướng; thêm for dài có thể trì hoãn page không cần thiết. Có thể dùng for ngắn để tránh thay đổi trạng thái do một lần đánh giá đơn lẻ, sau khi đã kiểm tra tổng thời gian phát hiện.

## 6. Tạo recording rule cho latency SLI

Recording rule giúp tái sử dụng phép tính good/bad ratio, giảm lặp biểu thức dài và giữ logic SLI nhất quán giữa dashboard và alert. Ví dụ sau tạo tỷ lệ request vượt 300 ms theo dịch vụ ở các cửa sổ khác nhau:

~~~yaml
groups:
  - name: latency-sli-recording
    interval: 30s
    rules:
      - record: service:latency_bad_ratio:rate5m
        expr: |
          1 - (
            sum by (service) (
              rate(http_request_duration_seconds_bucket{
                le="0.3", environment="production"
              }[5m])
            )
            /
            sum by (service) (
              rate(http_request_duration_seconds_count{
                environment="production"
              }[5m])
            )
          )
      - record: service:latency_bad_ratio:rate1h
        expr: |
          1 - (
            sum by (service) (
              rate(http_request_duration_seconds_bucket{
                le="0.3", environment="production"
              }[1h])
            )
            /
            sum by (service) (
              rate(http_request_duration_seconds_count{
                environment="production"
              }[1h])
            )
          )
      - record: service:latency_bad_ratio:rate30m
        expr: |
          1 - (
            sum by (service) (
              rate(http_request_duration_seconds_bucket{
                le="0.3", environment="production"
              }[30m])
            )
            /
            sum by (service) (
              rate(http_request_duration_seconds_count{
                environment="production"
              }[30m])
            )
          )
      - record: service:latency_bad_ratio:rate6h
        expr: |
          1 - (
            sum by (service) (
              rate(http_request_duration_seconds_bucket{
                le="0.3", environment="production"
              }[6h])
            )
            /
            sum by (service) (
              rate(http_request_duration_seconds_count{
                environment="production"
              }[6h])
            )
          )
~~~

Tên metric http_request_duration_seconds_*, bucket 300 ms, label và cửa sổ đều là ví dụ. Nếu nhiều dịch vụ có ngưỡng latency khác nhau, không dùng chung recording rule cố định le="0.3" cho tất cả; hãy tách theo SLO hoặc tạo metric SLI có cấu hình tương ứng. Đảm bảo rule được đánh giá sau khi metric nguồn đã có dữ liệu và xử lý riêng trường hợp không có request.

## 7. Ví dụ cảnh báo fast burn và slow burn

Với SLO 99%, allowed bad ratio là 0,01. Alert fast burn có thể yêu cầu burn rate vượt 14,4 ở cả cửa sổ 1 giờ và 5 phút. Alert slow burn có thể yêu cầu burn rate vượt 6 ở cả cửa sổ 6 giờ và 30 phút.

~~~yaml
groups:
  - name: latency-slo-alerts
    rules:
      - alert: LatencySloFastBurn
        expr: |
          (
            service:latency_bad_ratio:rate1h / 0.01 > 14.4
          )
          and on (service)
          (
            service:latency_bad_ratio:rate5m / 0.01 > 14.4
          )
          and on (service)
          (
            sum by (service) (
              increase(http_request_duration_seconds_count{
                environment="production"
              }[5m])
            ) > 100
          )
        for: 1m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: "Latency SLO đang burn nhanh trên {{ $labels.service }}"
          description: "Bad ratio vượt 14,4 lần budget trong cả cửa sổ 1 giờ và 5 phút."
          runbook_url: "https://runbooks.example/slo/latency"

      - alert: LatencySloSlowBurn
        expr: |
          (
            service:latency_bad_ratio:rate6h / 0.01 > 6
          )
          and on (service)
          (
            service:latency_bad_ratio:rate30m / 0.01 > 6
          )
          and on (service)
          (
            sum by (service) (
              increase(http_request_duration_seconds_count{
                environment="production"
              }[30m])
            ) > 600
          )
        for: 2m
        labels:
          severity: ticket
          team: checkout
        annotations:
          summary: "Latency SLO đang burn kéo dài trên {{ $labels.service }}"
          description: "Bad ratio vượt 6 lần budget trong cả cửa sổ 6 giờ và 30 phút."
          runbook_url: "https://runbooks.example/slo/latency"
~~~

Trong ví dụ, điều kiện increase(...) > 100 và > 600 là bộ lọc lưu lượng tối thiểu minh họa. Chúng ngăn một vài request tạo ra tỷ lệ rất lớn nhưng không đại diện cho tác động đáng kể. Ngưỡng lưu lượng phải được điều chỉnh theo dịch vụ; với workload ít request, có thể cần cửa sổ dài hơn hoặc một SLI bổ sung dựa trên synthetic check. Không được xem việc thiếu request là 100% good; cần một cảnh báo availability hoặc no-traffic riêng khi dịch vụ đáng lẽ phải có lưu lượng.

Các recording rule và alert rule phải dùng cùng phạm vi nhãn, SLO target và định nghĩa request. Nếu service chưa đủ để xác định chính sách, bổ sung route hoặc workload vào cả recording rule lẫn điều kiện matching. Các receiver checkout cần được khai báo trong routing thực tế; ví dụ không tự tạo ra receiver.

## 8. Chọn hành động và severity theo tốc độ tiêu thụ budget

Alert theo SLO cần dẫn đến hành động phù hợp. Fast burn thường có nghĩa dịch vụ đang mất budget rất nhanh và cần phản hồi tức thời. Slow burn cho thấy chất lượng đang suy giảm kéo dài; có thể cần ticket, điều tra trong giờ làm việc hoặc kế hoạch giảm thiểu trước khi budget cạn.

| Tình huống | Hành động thường phù hợp |
|---|---|
| Fast burn trên dịch vụ production và lưu lượng đủ lớn | Page đội on-call, xác định route/dependency gây chậm và giảm thiểu tác động |
| Slow burn kéo dài nhưng chưa ảnh hưởng nghiêm trọng tức thời | Tạo ticket ưu tiên, phân tích xu hướng và lập kế hoạch khắc phục |
| Burn rate thấp, nằm trong budget | Theo dõi dashboard và xu hướng |
| Không có request trong khi dịch vụ phải có traffic | Kiểm tra availability, ingress, routing hoặc synthetic check |
| Latency tăng trên một route quan trọng | Định tuyến theo owner của route hoặc workload đó |

Không nên định nghĩa severity chỉ bằng một con số burn rate. Cần xét SLO còn lại bao nhiêu, tốc độ tiêu thụ budget, thời gian trong ngày, mức độ quan trọng của hành trình và khả năng người trực giảm tác động. Một alert chỉ nên page khi người nhận có hành động khả thi và cần thực hiện ngay.

## 9. Xử lý lưu lượng thấp và dữ liệu không đủ

Tỷ lệ trên mẫu số nhỏ có thể biến động rất mạnh. Nếu trong 5 phút chỉ có 2 request và một request vượt 300 ms, bad ratio là 50%; nhưng điều đó chưa chắc phản ánh sự cố diện rộng. Ngược lại, không có request không có nghĩa mọi request đều đạt mục tiêu.

Các cách xử lý thường dùng:

- Đặt điều kiện lưu lượng tối thiểu cho cửa sổ ngắn, với ngưỡng phù hợp từng dịch vụ.
- Dùng cửa sổ dài hơn cho dịch vụ ít request để có đủ mẫu.
- Tách SLO theo route hoặc nhóm traffic có hành vi tương tự.
- Dùng synthetic check cho hành trình quan trọng khi traffic thực tế thấp hoặc không đều.
- Tạo alert riêng cho no traffic, scrape failure, missing histogram và telemetry stale.
- Theo dõi số lượng request cùng tỷ lệ để người trực hiểu mức độ tin cậy của phép đo.

Không nên thay mẫu số bằng một giá trị nhỏ tùy ý chỉ để tránh NaN, vì điều đó có thể tạo ra tỷ lệ giả khi không có request. Trong PromQL, phép chia 0/0 có thể tạo NaN; hãy xử lý no-data bằng điều kiện lưu lượng, alert absence hoặc quy tắc riêng thay vì diễn giải nó là tỷ lệ good/bad hợp lệ.

## 10. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ cảnh báo average latency | Che nhóm request rất chậm | Đo tỷ lệ request đạt ngưỡng hoặc phân phối latency |
| Lấy trung bình p99 giữa các replica | Kết quả tổng hợp sai | Cộng bucket/count rồi tính tỷ lệ hoặc quantile từ histogram tổng hợp |
| Không có bucket đúng ngưỡng SLO | Không tính được good ratio chính xác | Cấu hình bucket tại ranh giới SLO |
| Tử số và mẫu số dùng bộ lọc khác nhau | SLI sai lệch | Đồng nhất service, route, environment và tập request |
| Gộp các route có SLO khác nhau | Một route có thể che suy giảm của route khác | Tách SLI theo mục tiêu và workload |
| Dùng cửa sổ ngắn duy nhất | Dễ page do ít mẫu hoặc spike | Kết hợp cửa sổ ngắn và dài |
| Dùng cửa sổ dài duy nhất | Phát hiện chậm | Thêm cửa sổ ngắn để nhận biết fast burn |
| Bỏ qua no traffic/no data | Không phát hiện mất khả năng phục vụ hoặc telemetry | Alert riêng cho traffic, scrape và dữ liệu thiếu |
| Đặt ngưỡng burn rate mà không xét volume | Page do vài request | Thêm điều kiện mẫu tối thiểu hoặc cửa sổ phù hợp |
| Dùng cùng một latency threshold cho mọi dịch vụ | Mục tiêu không phản ánh trải nghiệm thực tế | Xác định SLO theo dịch vụ và hành trình |

## 11. Runbook điều tra khi latency SLO bị burn

Khi alert fast burn hoặc slow burn firing, người trực có thể đi theo trình tự:

1. Xác nhận service, environment, route, SLO target, cửa sổ và thời điểm bắt đầu.
2. Mở dashboard good ratio, bad ratio, burn rate, request volume và p50/p95/p99.
3. Xác định route, phiên bản, vùng hoặc nhóm client có tỷ lệ request chậm cao nhất.
4. Kiểm tra traces để tìm span hoặc dependency làm tăng latency; đối chiếu logs và lỗi timeout.
5. Kiểm tra thay đổi gần đây như deployment, cấu hình, truy vấn database, cache, connection pool hoặc lưu lượng đột biến.
6. Thực hiện hành động giảm thiểu đã được phê duyệt: rollback, giảm tải, tắt tính năng có vấn đề hoặc điều chỉnh năng lực.
7. Theo dõi bad ratio trên cả cửa sổ ngắn và dài; xác nhận latency trở lại mục tiêu và budget không tiếp tục burn bất thường.
8. Cập nhật incident, ghi nhận nguyên nhân và tạo việc khắc phục dài hạn.

Không đóng sự cố chỉ vì p50 hoặc average latency đã giảm. Cần xác nhận tỷ lệ request đạt ngưỡng đã phục hồi, volume đủ để kết luận và các route quan trọng không còn bị ảnh hưởng. Nếu telemetry hoặc histogram bị thiếu, phải xác minh pipeline dữ liệu trước khi kết luận SLO đã khỏe mạnh.

## 12. Kiểm thử cảnh báo latency SLO

Kiểm thử cần bao gồm điều kiện bình thường, vi phạm nhẹ, fast burn, slow burn, ít mẫu và dữ liệu thiếu. Có thể dùng dữ liệu giả lập hoặc môi trường staging để kiểm tra rule và routing.

| Kịch bản | Kết quả mong đợi | Điều cần xác minh |
|---|---|---|
| 99,5% request trong 300 ms với SLO 99% | Bad ratio dưới budget | Không phát cảnh báo burn sai |
| 95% request trong 300 ms trong thời gian ngắn | Cửa sổ ngắn phản ánh bad ratio tăng | Alert chỉ firing khi điều kiện đa cửa sổ đạt |
| Bad ratio cao kéo dài | Fast burn hoặc slow burn firing theo ngưỡng | Severity và receiver chính xác |
| Spike ngắn rồi hồi phục | Cửa sổ dài không xác nhận suy giảm kéo dài | Tránh page không cần thiết |
| Lưu lượng thấp | Bộ lọc volume hoặc cửa sổ dài áp dụng đúng | Không tạo page chỉ từ vài request |
| Không có request | No-traffic/availability rule được đánh giá riêng | Không coi no data là good ratio 100% |
| Bucket tại ngưỡng không tồn tại | Kiểm tra cấu hình metric phát hiện lỗi | Không chấp nhận SLI không đo được |
| Một replica chậm, replica khác bình thường | Tỷ lệ toàn dịch vụ được tính theo số request | Không lấy trung bình không trọng số giữa replica |
| Tỷ lệ good phục hồi | Burn rate giảm và alert resolved theo chính sách | Cửa sổ dài và ngắn cùng trở lại bình thường |
| Histogram hoặc scrape bị mất | Alert telemetry phát hiện | Không nhầm thiếu dữ liệu với SLO đạt |

Nên kiểm tra kết quả truy vấn bằng bộ dữ liệu có số request biết trước. Ví dụ 1.000 request gồm 990 request ≤ 300 ms và 10 request > 300 ms phải cho good ratio 99%, bad ratio 1% và burn rate 1x với SLO 99%. Bộ dữ liệu này giúp xác nhận bucket, mẫu số, phép tổng hợp và phép tính burn rate.

## 13. Checklist trước khi đưa alert vào vận hành

- [ ] SLI mô tả rõ request hợp lệ và ngưỡng latency.
- [ ] SLO target, cửa sổ SLO và allowed bad ratio được xác định.
- [ ] Tập request, route, environment và quy tắc loại trừ nhất quán.
- [ ] Histogram có bucket tại ngưỡng SLO và count tương ứng.
- [ ] Tỷ lệ good/bad được tính sau khi tổng hợp đúng số request.
- [ ] Có xử lý lưu lượng thấp, no traffic, no data và telemetry stale.
- [ ] Burn rate được tính bằng observed bad ratio chia allowed bad ratio.
- [ ] Có cửa sổ ngắn và dài để nhận biết fast burn và slow burn.
- [ ] Ngưỡng burn rate, volume và severity phù hợp với budget cùng chính sách phản hồi.
- [ ] Routing, owner, dashboard và runbook đã được xác minh.
- [ ] Đã kiểm thử spike ngắn, vi phạm kéo dài, ít mẫu, phục hồi và mất histogram.
- [ ] Có cách theo dõi hiệu quả cảnh báo và rà soát SLO sau sự cố.

Một cảnh báo latency theo SLO tốt cho biết tỷ lệ request đang đạt cam kết, mức độ tiêu thụ error budget và tốc độ suy giảm qua các cửa sổ thời gian. Khi SLI được định nghĩa nhất quán, histogram được tổng hợp đúng, burn rate được kết hợp với lưu lượng và alert được định tuyến đến đội có khả năng hành động, người trực có thể ưu tiên xử lý theo tác động thực tế thay vì chỉ nhìn vào một con số độ trễ đơn lẻ.
