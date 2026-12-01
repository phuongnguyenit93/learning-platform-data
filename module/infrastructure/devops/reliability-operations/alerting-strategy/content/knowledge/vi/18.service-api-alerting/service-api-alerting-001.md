# Cảnh báo tính khả dụng theo yêu cầu thực tế của người dùng

Một API có thể trả lời health check thành công trong khi người dùng vẫn không đăng nhập được, không tạo được đơn hàng hoặc phải chờ quá lâu để hoàn tất thao tác. Ngược lại, một vài lần kiểm tra tổng hợp có thể thất bại do môi trường kiểm thử nhưng dịch vụ vẫn phục vụ tốt phần lớn yêu cầu thật. Vì vậy, cảnh báo tính khả dụng cần phản ánh những gì người dùng thực sự yêu cầu và nhận được.

Với **DEVOPS_ALERTING_STRATEGY**, mục tiêu là thiết kế cảnh báo dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Bài học này tập trung vào cách định nghĩa request đủ điều kiện, đo tỷ lệ yêu cầu tốt, kết hợp telemetry tại edge và ứng dụng, dùng synthetic check đúng vai trò, rồi chuyển SLI thành cảnh báo có thể hành động.

## 1. Tính khả dụng phải được định nghĩa từ góc nhìn người dùng

Tính khả dụng không chỉ là tiến trình đang chạy, pod ở trạng thái Ready hay endpoint health trả HTTP 200. Một dịch vụ chỉ thực sự khả dụng khi người dùng có thể hoàn thành thao tác mà dịch vụ cam kết cung cấp trong điều kiện đã định nghĩa.

Hãy bắt đầu bằng câu hỏi: **Người dùng gửi yêu cầu hợp lệ nào, và kết quả nào được xem là hoàn thành thành công?**

Ví dụ:

- Với API tra cứu sản phẩm, người dùng gửi yêu cầu tìm kiếm và nhận được phản hồi hợp lệ.
- Với API tạo đơn hàng, yêu cầu được chấp nhận và đơn hàng được tạo theo hợp đồng nghiệp vụ.
- Với đăng nhập, người dùng hợp lệ nhận được phiên hoặc token có thể sử dụng.
- Với API thanh toán, thao tác được xử lý đúng trạng thái cuối cùng theo cam kết, không chỉ nhận HTTP 200 từ một bước trung gian.

Một endpoint có thể sống nhưng không phục vụ được luồng nghiệp vụ. Do đó, tín hiệu availability cần gắn với hành trình hoặc thao tác người dùng, không chỉ với trạng thái hạ tầng.

### Phân biệt các loại tín hiệu

| Tín hiệu | Câu hỏi trả lời | Giới hạn |
|---|---|---|
| Process / container health | Tiến trình còn chạy không? | Không chứng minh request thật thành công |
| Readiness / liveness probe | Thành phần có sẵn sàng theo điều kiện probe không? | Có thể bỏ qua phụ thuộc hoặc luồng nghiệp vụ |
| Synthetic check | Một hành trình kiểm thử từ vị trí xác định có thành công không? | Chỉ đại diện cho kịch bản, tài khoản và vị trí kiểm thử |
| Real-user request telemetry | Các yêu cầu thực tế đã được phục vụ thế nào? | Không tự thấy các lỗi xảy ra trước điểm ghi nhận |
| Client-side / RUM telemetry | Người dùng ở thiết bị thực tế gặp lỗi gì? | Có thể bị giới hạn bởi sampling, quyền riêng tư và kết nối gửi telemetry |

Không nên chọn một loại tín hiệu duy nhất cho mọi mục tiêu. Request telemetry đo chất lượng của lưu lượng thực tế đã quan sát; synthetic check kiểm tra đường đi chủ động; probe hỗ trợ chẩn đoán thành phần. Chúng bổ sung cho nhau.

## 2. Xác định ranh giới của một yêu cầu người dùng

Trước khi tính SLI, cần thống nhất request nào được tính vào mẫu số. Nếu mỗi đội định nghĩa khác nhau, tỷ lệ giữa các dịch vụ không thể so sánh và có thể tạo ra kết luận sai.

Một request đủ điều kiện thường cần có các đặc điểm:

- Được khởi tạo bởi người dùng hoặc một client đại diện cho người dùng.
- Thuộc dịch vụ, API hoặc thao tác nằm trong cam kết SLI/SLO.
- Đã đi qua ranh giới đo lường được chọn, chẳng hạn ingress gateway hoặc API edge.
- Không phải health check nội bộ, synthetic probe hay traffic thử nghiệm.
- Có thể phân loại kết quả theo hợp đồng của thao tác.

### Đếm logical request hay từng attempt?

Một thao tác người dùng có thể tạo nhiều lần gọi do retry, redirect hoặc gọi nhiều dịch vụ phía sau. Nếu SLI đo trải nghiệm người dùng, thường nên đếm **một logical request ở ranh giới người dùng**. Các lần retry nội bộ là chi tiết vận hành, không nên làm mẫu số tăng lên nhiều lần.

Ví dụ, người dùng bấm “Tạo đơn hàng” một lần. API gateway gọi service hai lần do retry, lần đầu timeout và lần thứ hai thành công. Với SLI của hành trình tạo đơn hàng, có thể ghi nhận một thao tác thành công nhưng đồng thời theo dõi retry rate và latency như tín hiệu suy giảm. Nếu cả hai attempt đều được tính là hai request, tỷ lệ sẽ phản ánh hành vi nội bộ thay vì kết quả người dùng.

Trong một số SLI khác, từng attempt chính là đơn vị cam kết, ví dụ độ tin cậy của một lần gọi upstream. Khi đó hãy đặt tên và tài liệu hóa SLI riêng để không nhầm với availability của thao tác người dùng.

### Request nào nên loại trừ?

Các nhóm sau thường được loại khỏi SLI người dùng, nhưng cần ghi rõ quy tắc:

- Liveness, readiness và health check nội bộ.
- Synthetic probe do đội vận hành chủ động tạo.
- Traffic load test, benchmark hoặc môi trường thử nghiệm.
- Request nội bộ giữa các service nếu SLI đang đo hành trình ở edge.
- Retry nội bộ nếu đã có một logical request đại diện.

Không loại request chỉ vì nó thất bại. Một request thật bị timeout, bị từ chối do quá tải hoặc không tới được backend có thể chính là bằng chứng dịch vụ không khả dụng.

## 3. Định nghĩa request tốt và request xấu

SLI theo request thường có dạng:

\[
\text{Availability SLI} =
\frac{\text{Số request đủ điều kiện có kết quả tốt}}
{\text{Tổng số request đủ điều kiện}}
\]

Tỷ lệ lỗi là phần bù:

\[
\text{Error ratio} = 1 - \text{Availability SLI}
\]

Điều quan trọng là định nghĩa “tốt” theo hợp đồng của dịch vụ. Không nên mặc định mọi HTTP 2xx đều thành công về nghiệp vụ, hoặc mọi HTTP 4xx đều là lỗi phía dịch vụ.

### Ví dụ phân loại HTTP

| Kết quả | Cách phân loại thường gặp | Điều cần xác nhận |
|---|---|---|
| 2xx | Thường là request tốt | Phản hồi có thực sự hoàn thành thao tác không? |
| 3xx | Có thể tốt nếu redirect là một phần hợp đồng | Redirect có tạo vòng lặp hoặc dẫn tới lỗi không? |
| 400 / 404 do đầu vào hoặc tài nguyên không tồn tại | Có thể không tính là lỗi availability của server | Người dùng có gửi request hợp lệ không? |
| 401 / 403 | Phụ thuộc SLI | Lỗi do chính sách truy cập đúng hay do hệ thống xác thực lỗi? |
| 429 | Thường là dấu hiệu không đáp ứng được nhu cầu | Có phải rate limit chủ động theo hợp đồng hay quá tải ngoài dự kiến? |
| 5xx | Thường là request xấu | Có mã nào được quy ước riêng không? |
| Timeout, connection reset, gateway failure | Thường là request xấu | Có được ghi nhận ở edge/client nếu app không nhận request không? |

Với gRPC, cần phân loại status code theo hợp đồng. `OK` thường là tốt; `UNAVAILABLE`, `DEADLINE_EXCEEDED` hoặc `INTERNAL` thường là dấu hiệu lỗi. `CANCELLED`, `INVALID_ARGUMENT`, `NOT_FOUND` hoặc `PERMISSION_DENIED` cần xem xét nguyên nhân và ngữ nghĩa thao tác.

### Lỗi do client không đồng nghĩa lỗi availability

Một request sai định dạng hoặc truy cập tài nguyên không tồn tại có thể được xử lý đúng bởi dịch vụ. Nếu đưa tất cả 4xx vào tử số lỗi, SLI sẽ phản ánh chất lượng đầu vào client nhiều hơn khả năng phục vụ của API.

Tuy nhiên, nếu hệ thống trả 401 cho người dùng hợp lệ vì identity provider lỗi, đó là tác động availability của hành trình đăng nhập. Phân loại nên dựa trên kết quả người dùng và nguyên nhân theo hợp đồng, không chỉ dựa vào status code.

### Request bất đồng bộ

API trả 202 Accepted chưa chắc có nghĩa thao tác cuối cùng đã thành công. Với một workflow bất đồng bộ, có thể cần hai SLI:

- **Acceptance availability:** yêu cầu được tiếp nhận hợp lệ và có mã theo dõi.
- **Completion availability:** tác vụ hoàn tất thành công trong thời hạn cam kết.

Nếu chỉ đo 202, hàng đợi có thể bị kẹt trong nhiều giờ mà SLI vẫn báo tốt. Hãy chọn SLI tương ứng với điều người dùng được hứa: được tiếp nhận, được hoàn tất hay cả hai.

## 4. Đặt điểm đo ở nơi nhìn thấy lỗi của người dùng

Một giới hạn phổ biến của metric tại ứng dụng là chỉ đếm request đã tới được ứng dụng. Nếu DNS lỗi, TLS handshake thất bại, load balancer không nhận kết nối hoặc gateway từ chối request trước khi chuyển tiếp, metric ứng dụng có thể không ghi nhận request xấu nào.

Vì vậy, hãy xác định điểm đo theo hành trình:

1. **Client hoặc RUM:** thấy lỗi kết nối, DNS, TLS, thời gian tải và lỗi ở trình duyệt/ứng dụng.
2. **Edge / ingress / API gateway:** thấy request đi vào hệ thống, response status, timeout, upstream failure và rate limit.
3. **Service instrumentation:** thấy kết quả xử lý, lỗi nội bộ, latency và dependency.
4. **Business event:** thấy kết quả cuối cùng như tạo đơn, thanh toán hoặc hoàn tất tác vụ.

Với SLI request-based, ingress hoặc edge thường là điểm phù hợp để đếm nhu cầu người dùng đã tới hệ thống. Service metrics bổ sung nguyên nhân và kết quả xử lý. Client telemetry và synthetic check giúp phát hiện các lỗi xảy ra trước edge hoặc chỉ ảnh hưởng một nhóm người dùng.

Không cộng thẳng số request ở client, gateway và service thành một mẫu số. Đó có thể là nhiều lần quan sát cùng một logical request. Hãy chọn một ranh giới chuẩn cho SLI và dùng các điểm khác để đối chiếu hoặc chẩn đoán.

## 5. Thiết kế metric có thể tính SLI

Một counter có thể ghi nhận số request tại ranh giới đo lường. Ví dụ metric minh họa:

~~~text
api_user_requests_total{
  service="checkout",
  route="/orders",
  region="ap-southeast-1",
  traffic="user",
  result="good"
}
~~~

Metric nên có các nhãn ổn định và đủ để phân tích:

- `service`: dịch vụ được đo.
- `route`: route template hoặc operation name, không phải URL đầy đủ có ID động.
- `region`: phạm vi địa lý nếu nó ảnh hưởng đến trải nghiệm.
- `traffic`: phân biệt user, synthetic, healthcheck hoặc test.
- `result`: good hoặc bad theo định nghĩa SLI.

Có thể có nhãn `status_class` hoặc `error_type` cho phân tích nguyên nhân. Hãy kiểm soát cardinality: không dùng user ID, email, request ID, trace ID, session ID hay raw URL làm label.

### Ghi nhận request bị lỗi trước khi vào ứng dụng

Nếu SLI lấy metric ở API gateway, cần bảo đảm gateway ghi nhận cả:

- Request được chuyển tới upstream và có response.
- Upstream timeout hoặc connection failure.
- Gateway trả 502, 503, 504 hoặc từ chối do quá tải.
- Request bị rate limit theo chính sách.

Nếu metric chỉ được tăng sau khi backend hoàn tất, các lỗi xảy ra trước backend sẽ biến mất khỏi mẫu số. Khi đó tỷ lệ có thể trông rất tốt trong một outage nghiêm trọng.

## 6. Tính availability từ request thật bằng PromQL

Giả sử counter `api_user_requests_total` chỉ ghi nhận logical request ở ingress và có nhãn `result="good"` cho request đạt tiêu chí availability. Tỷ lệ lỗi theo service và region trong 5 phút:

~~~promql
sum by (service, region) (
  rate(api_user_requests_total{
    traffic="user",
    result="bad"
  }[5m])
)
/
sum by (service, region) (
  rate(api_user_requests_total{
    traffic="user"
  }[5m])
)
~~~

Tỷ lệ availability có thể tính bằng `1 - error_ratio`, miễn là mẫu số có dữ liệu hợp lệ. Tử số và mẫu số phải cùng ranh giới đo, cùng traffic scope, cùng cửa sổ và cùng nhãn tổng hợp.

Nếu instrumentation chỉ có counter tổng và status class, ví dụ tính 5xx là lỗi:

~~~promql
sum by (service, region) (
  rate(api_user_requests_total{
    traffic="user",
    status_class="5xx"
  }[5m])
)
/
sum by (service, region) (
  rate(api_user_requests_total{
    traffic="user"
  }[5m])
)
~~~

Chỉ dùng selector 5xx nếu định nghĩa SLI đã xác nhận các mã này là lỗi. Nếu 429 hoặc một số 4xx cũng thể hiện dịch vụ không đáp ứng được nhu cầu hợp lệ, phải đưa chúng vào phân loại bad theo quy tắc rõ ràng.

### Tính rate trước khi tổng hợp

Với counter được phát từ nhiều instance, hãy áp dụng `rate()` cho từng time series rồi mới `sum`. Điều này cho phép Prometheus xử lý counter reset của từng instance trước khi cộng. Sau đó mới chia tổng bad requests cho tổng eligible requests.

Không lấy trung bình đơn giản các tỷ lệ của từng pod. Pod có 10 request không nên có trọng số ngang với pod có 10.000 request khi SLI đo tỷ lệ theo request.

## 7. Cảnh báo khi availability suy giảm

Một cảnh báo cơ bản có thể phát khi error ratio vượt ngưỡng và có đủ lưu lượng quan sát:

~~~yaml
groups:
  - name: user-availability
    rules:
      - alert: CheckoutUserRequestAvailabilityLow
        expr: |
          (
            sum by (service, region) (
              rate(api_user_requests_total{
                service="checkout",
                traffic="user",
                result="bad"
              }[5m])
            )
            /
            sum by (service, region) (
              rate(api_user_requests_total{
                service="checkout",
                traffic="user"
              }[5m])
            )
          ) > 0.02
          and on (service, region)
          sum by (service, region) (
            rate(api_user_requests_total{
              service="checkout",
              traffic="user"
            }[5m])
          ) > 1
        for: 2m
        labels:
          severity: page
          owner_team: payments
        annotations:
          summary: "Checkout đang lỗi trên yêu cầu thực của người dùng"
          description: "Error ratio vượt 2% với lưu lượng người dùng đủ lớn."
~~~

Ngưỡng 2%, volume 1 request/giây và thời gian duy trì 2 phút chỉ là ví dụ. Cần điều chỉnh theo SLO, lưu lượng bình thường, mức tác động và thời gian phản ứng. Với một dịch vụ ít traffic, ngưỡng volume này có thể khiến alert không bao giờ firing; cần thiết kế riêng cho dịch vụ đó.

### Vì sao cần volume gate?

Khi chỉ có một request trong cửa sổ và request đó lỗi, error ratio là 100%. Điều đó có thể quan trọng với một thao tác quan trọng nhưng cũng có thể là dao động của mẫu nhỏ. Volume gate giúp tránh paging chỉ vì một quan sát đơn lẻ khi dịch vụ có lưu lượng thấp.

Volume gate không được dùng để che lỗi của dịch vụ ít traffic. Với thao tác quan trọng, bổ sung synthetic transaction, business event hoặc cảnh báo số lỗi tuyệt đối. Nếu chỉ một giao dịch thanh toán có thể gây thiệt hại lớn, đừng chờ đạt hàng trăm request mới phản ứng.

## 8. Cảnh báo theo SLO và error budget burn rate

Một ngưỡng error ratio cố định có thể không phù hợp với mọi dịch vụ. Nếu dịch vụ có SLO 99,9%, tỷ lệ lỗi cho phép là:

\[
\text{Error budget ratio} = 1 - 0.999 = 0.001
\]

Burn rate so sánh tỷ lệ lỗi quan sát được với tỷ lệ lỗi cho phép:

\[
\text{Burn rate} =
\frac{\text{Observed error ratio}}
{\text{Allowed error ratio}}
\]

Burn rate bằng 1 nghĩa là tiêu thụ error budget đúng tốc độ tương ứng với mục tiêu trong kỳ SLO. Burn rate 10 nghĩa là tiêu thụ nhanh gấp 10 lần tốc độ cho phép.

Ví dụ với SLO 99,9%, nếu error ratio 5 phút là 1,44%, burn rate là 14,4 lần vì 0,0144 / 0,001 = 14,4.

### Multi-window burn-rate alert

Để tránh paging vì một spike rất ngắn, có thể yêu cầu cả cửa sổ ngắn và cửa sổ dài cùng vượt ngưỡng. Ví dụ dùng recording rules:

~~~yaml
groups:
  - name: checkout-user-sli
    rules:
      - record: service:checkout_user_error_ratio:rate5m
        expr: |
          sum by (service, region) (
            rate(api_user_requests_total{
              service="checkout",
              traffic="user",
              result="bad"
            }[5m])
          )
          /
          sum by (service, region) (
            rate(api_user_requests_total{
              service="checkout",
              traffic="user"
            }[5m])
          )
      - record: service:checkout_user_error_ratio:rate1h
        expr: |
          sum by (service, region) (
            rate(api_user_requests_total{
              service="checkout",
              traffic="user",
              result="bad"
            }[1h])
          )
          /
          sum by (service, region) (
            rate(api_user_requests_total{
              service="checkout",
              traffic="user"
            }[1h])
          )
      - alert: CheckoutUserAvailabilityFastBurn
        expr: |
          (
            service:checkout_user_error_ratio:rate5m > 14.4 * 0.001
          )
          and on (service, region)
          (
            service:checkout_user_error_ratio:rate1h > 14.4 * 0.001
          )
        for: 2m
        labels:
          severity: page
          owner_team: payments
        annotations:
          summary: "Checkout đang tiêu thụ error budget rất nhanh"
          description: "Error ratio trên cửa sổ ngắn và dài đều vượt burn rate 14,4."
~~~

Ví dụ này minh họa một cặp cửa sổ và ngưỡng thường dùng cho fast burn. Ngưỡng 14,4 lần có thể tiêu thụ khoảng 2% ngân sách lỗi của SLO 30 ngày trong một giờ nếu tốc độ đó duy trì. Hãy kiểm tra lại phép tính theo kỳ SLO thực tế và chính sách alert của tổ chức.

Nếu mẫu số bằng 0, error ratio không xác định hoặc không có series. Không được thay mặc định bằng 0 rồi kết luận dịch vụ hoàn hảo. Tách trạng thái no traffic và telemetry failure thành tín hiệu riêng.

## 9. Real-user telemetry và synthetic check phải bổ sung cho nhau

Real-user monitoring (RUM) và request metrics phản ánh các yêu cầu thật đã được quan sát. Synthetic check chủ động gửi một request hoặc chạy một hành trình kiểm thử theo lịch. Hai loại tín hiệu trả lời những câu hỏi khác nhau.

| Tình huống | Real-user telemetry | Synthetic check |
|---|---|---|
| Nhiều người dùng thật gặp 5xx | Phản ánh trực tiếp tỷ lệ và phạm vi request lỗi | Có thể phát hiện nếu kịch bản chạm đúng chức năng |
| Dịch vụ ít traffic | Có thể thiếu mẫu để kết luận | Có thể kiểm tra định kỳ |
| DNS hoặc TLS lỗi trước ingress | Có thể không có request ở server metric | Có thể phát hiện từ vị trí probe |
| Một tenant hoặc khu vực gặp lỗi | Có thể phân tích nếu telemetry có nhãn phạm vi | Chỉ thấy nếu probe đại diện đúng tenant/khu vực |
| Một luồng nghiệp vụ dài bị kẹt | Cần business event hoặc completion telemetry | Có thể kiểm tra hành trình mẫu |

Không đưa synthetic probe vào mẫu số real-user SLI nếu mục tiêu là đo trải nghiệm của traffic thật. Hãy dùng nhãn traffic riêng và dashboard riêng. Nếu cần SLO cho synthetic journey, định nghĩa đó thành một SLI khác.

### Synthetic không đại diện cho mọi người dùng

Một probe thành công từ một region không chứng minh mọi region đều tốt. Một tài khoản thử nghiệm không đại diện cho mọi quyền, tenant hoặc cấu hình. Hãy chọn vị trí, tài khoản, dữ liệu và hành trình theo rủi ro; đồng thời tránh để probe tạo dữ liệu nghiệp vụ thật ngoài ý muốn.

## 10. Khi không có request: no traffic không phải availability 100%

Nếu không có request trong cửa sổ, không thể tính tỷ lệ thành công trên tổng request. Dịch vụ có thể đang yên lặng vì không có nhu cầu, hoặc vì người dùng không thể tới được hệ thống. Hai tình huống này khác nhau.

Hãy phân biệt:

- **No demand:** không có người dùng yêu cầu trong khoảng thời gian đó; có thể là bình thường.
- **No traffic bất thường:** dịch vụ đáng lẽ phải có nhu cầu nhưng lưu lượng biến mất.
- **Telemetry gap:** metric không được scrape hoặc pipeline ghi nhận bị lỗi.
- **Ingress failure:** request không tới được ứng dụng và có thể không xuất hiện trong service counter.

Một cảnh báo no traffic chỉ nên paging khi có kỳ vọng lưu lượng trong khoảng thời gian đó. Có thể dựa vào lịch hoạt động, upstream demand, queue depth, business calendar hoặc synthetic check.

Ví dụ phát hiện service không có request trong 10 phút:

~~~promql
sum by (service, region) (
  increase(api_user_requests_total{
    service="checkout",
    traffic="user"
  }[10m])
) == 0
~~~

Biểu thức này chỉ hữu ích nếu chuỗi metric còn tồn tại. Nếu series biến mất hoàn toàn, phép so sánh có thể không trả kết quả. Cần thêm kiểm tra telemetry như `absent_over_time()` hoặc kiểm tra target scrape, và dùng tín hiệu độc lập để biết dịch vụ có đáng lẽ nhận traffic hay không.

Ví dụ kiểm tra metric không có mẫu trong 5 phút:

~~~promql
absent_over_time(api_user_requests_total{service="checkout"}[5m])
~~~

Đây là tín hiệu thiếu telemetry, không tự chứng minh người dùng đang bị outage. Hãy đối chiếu với `up`, ingress metrics và synthetic check trước khi phân loại.

## 11. Không để tổng hợp che khuất một luồng nghiệp vụ quan trọng

Một service có nhiều route với mức độ quan trọng khác nhau. Nếu gộp tất cả request thành một tỷ lệ, một route có traffic lớn và hoạt động tốt có thể che một route ít traffic nhưng rất quan trọng đang lỗi.

Ví dụ:

| Route | Request | Lỗi | Error ratio |
|---|---:|---:|---:|
| GET /catalog | 100.000 | 100 | 0,1% |
| POST /checkout | 500 | 50 | 10% |
| POST /payment | 200 | 40 | 20% |

Tỷ lệ toàn service có thể vẫn thấp do catalog có volume lớn. Nhưng checkout và payment đang gây tác động lớn tới giao dịch.

Các cách giảm nguy cơ che khuất:

- Định nghĩa SLI riêng cho luồng nghiệp vụ cốt lõi.
- Giữ nhãn `route` ở dạng route template hoặc operation name.
- Tạo dashboard theo service, region và operation.
- Dùng alert riêng cho thao tác có hậu quả lớn dù volume thấp.
- Không tạo label theo raw URL hoặc ID động làm tăng cardinality.

Nếu tổ chức cần một SLO tổng hợp, hãy xác định rõ trọng số và lý do nghiệp vụ. Trung bình tỷ lệ các route không tương đương với tổng good requests chia tổng eligible requests. Không tự ý lấy trung bình đơn giản các tỷ lệ endpoint.

## 12. Từ cảnh báo tới hành động

Một alert availability cần cho người trực biết:

- Service, route hoặc operation nào bị ảnh hưởng.
- Region và environment liên quan.
- Error ratio hoặc burn rate hiện tại.
- Volume thực tế và cửa sổ đo.
- SLO nào đang bị đe dọa.
- Có synthetic check hoặc client telemetry xác nhận không.
- Dashboard, truy vấn và runbook cần mở.
- Đội owner và mức phản ứng.

Ví dụ annotation:

~~~yaml
labels:
  service: checkout
  owner_team: payments
  environment: production
  region: ap-southeast-1
  severity: page
annotations:
  summary: "Người dùng checkout đang gặp lỗi tăng cao"
  description: "Error ratio và burn rate vượt ngưỡng trên request traffic thực."
  dashboard_url: "https://monitoring.example.invalid/d/checkout-user-sli"
  runbook_url: "https://docs.example.invalid/runbooks/checkout-availability"
~~~

URL ở ví dụ chỉ là địa chỉ minh họa. Thay bằng dashboard và runbook thực tế, có quyền truy cập phù hợp.

Runbook nên hướng dẫn người trực kiểm tra:

1. Tỷ lệ lỗi, số request và phân bố theo route/region.
2. Ingress, gateway và service metrics để xác định điểm phát sinh lỗi.
3. Synthetic check từ các vị trí khác nhau.
4. Dependency health như database, identity, broker hoặc DNS.
5. Thay đổi gần thời điểm bắt đầu lỗi và khả năng rollback.
6. Giao dịch hoặc tác vụ còn dang dở cần đối soát.
7. Tiêu chí xác nhận phục hồi, không chỉ dựa vào việc alert resolved.

## 13. Kiểm thử định nghĩa SLI trước khi paging

Trước khi đưa rule vào production, hãy kiểm thử bằng dữ liệu hoặc tình huống mô phỏng:

1. **Request tốt:** một request hợp lệ hoàn thành theo hợp đồng có được tính vào tử số và mẫu số không?
2. **Request lỗi phía server:** 5xx, timeout và connection reset có được tính là bad không?
3. **Lỗi đầu vào client:** 400 hoặc 404 có được phân loại đúng theo định nghĩa không?
4. **Rate limit:** 429 có phản ánh quá tải ngoài dự kiến hay chính sách hợp lệ?
5. **Retry:** một logical request có bị đếm nhiều lần không?
6. **Synthetic và health check:** có bị loại khỏi real-user denominator không?
7. **Lỗi trước ứng dụng:** gateway hoặc client có ghi nhận lỗi mà app không thấy không?
8. **Không có traffic:** tỷ lệ có bị hiểu nhầm thành 100% không?
9. **Low volume:** volume gate có che một thao tác quan trọng không?
10. **Nhiều route:** một luồng nghiệp vụ nhỏ nhưng quan trọng có bị tổng traffic che không?
11. **Counter reset:** rate có được tính trên từng series trước khi tổng hợp không?
12. **Recovery:** alert có resolved sau khi SLI phục hồi đủ lâu và backlog được xử lý không?

Hãy so sánh truy vấn với log mẫu, gateway access log và business event. Nếu metric và log đếm khác nhau, xác định ranh giới đo, sampling, retry và cách phân loại trước khi dùng kết quả cho SLO.

## 14. Bài tập tự kiểm tra

Một API checkout có SLO availability 99,9%. Trong 5 phút:

- Có 10.000 logical request từ người dùng.
- 150 request trả 5xx.
- 50 request bị timeout ở gateway trước khi tới service.
- 100 request là health check nội bộ.
- 200 request là synthetic probe.
- Một thao tác tạo đơn được retry nội bộ hai lần nhưng cuối cùng thành công.

**Câu hỏi 1:** Nếu SLI đo request người dùng tại edge, mẫu số là bao nhiêu?

**Đáp án gợi ý:** 10.000 logical request đủ điều kiện. Health check và synthetic probe bị loại. Retry nội bộ không làm tăng số logical request. Các timeout gateway vẫn phải nằm trong tập request người dùng nếu edge ghi nhận chúng.

**Câu hỏi 2:** Nếu 150 request 5xx và 50 timeout là bad, error ratio là bao nhiêu?

**Đáp án gợi ý:** 200 / 10.000 = 2%. Availability SLI là 98%.

**Câu hỏi 3:** Với error budget ratio 0,1%, burn rate là bao nhiêu?

**Đáp án gợi ý:** 0,02 / 0,001 = 20 lần tốc độ tiêu thụ ngân sách lỗi cho phép.

**Câu hỏi 4:** Nếu server metric chỉ đếm được 150 request 5xx mà không thấy 50 timeout ở gateway, điều gì sai?

**Đáp án gợi ý:** Điểm đo ở ứng dụng bỏ sót lỗi xảy ra trước khi request tới service. Cần dùng edge metric hoặc client telemetry để SLI phản ánh đúng trải nghiệm người dùng.

**Câu hỏi 5:** Nếu không có request trong 10 phút, có thể kết luận availability là 100% không?

**Đáp án gợi ý:** Không. Không có mẫu số nên không có tỷ lệ để kết luận. Cần phân biệt no demand, no traffic bất thường và telemetry gap bằng lịch nhu cầu, ingress, synthetic check và scrape health.

## Ghi nhớ

Cảnh báo availability nên đo kết quả của logical request thực tế theo một ranh giới nhất quán. Định nghĩa rõ request đủ điều kiện và kết quả tốt; loại health check, synthetic và retry nội bộ khỏi real-user denominator khi phù hợp; nhưng vẫn tính những request thật thất bại ở gateway hoặc edge. Kết hợp real-user telemetry với synthetic check để phát hiện cả lỗi có traffic lẫn lỗi trước điểm đo. Dùng SLO và burn rate để xác định mức suy giảm, xử lý riêng no traffic và low volume, đồng thời giữ SLI cho các luồng nghiệp vụ quan trọng để tổng traffic không che khuất tác động.
