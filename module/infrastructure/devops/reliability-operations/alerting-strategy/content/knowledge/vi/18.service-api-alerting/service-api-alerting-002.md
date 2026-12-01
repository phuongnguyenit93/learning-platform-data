# Cảnh báo tỷ lệ lỗi theo loại kết quả và mức ảnh hưởng

Trong chiến lược cảnh báo vận hành, tỷ lệ lỗi API chỉ có ý nghĩa khi ta biết request nào được tính là lỗi, lỗi thuộc loại nào và người dùng bị ảnh hưởng ra sao. Một đợt tăng `404` do người dùng nhập sai đường dẫn không nên tự động đánh thức đội trực như một đợt `500` làm hỏng luồng thanh toán. Ngược lại, một tỷ lệ lỗi nhỏ trên API đăng nhập hoặc thanh toán có thể nghiêm trọng hơn tỷ lệ cao trên một endpoint ít quan trọng.

Bài học này thuộc chương **Dịch vụ và API** của module `DEVOPS_ALERTING_STRATEGY` — thiết kế cảnh báo vận hành có thể hành động dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Trọng tâm là phân loại kết quả request, tính SLI lỗi, chọn ngưỡng theo error budget, rồi biến tín hiệu thành cảnh báo có người nhận và hướng xử lý rõ ràng.

Sau bài học, bạn có thể:

- Phân biệt lỗi phía dịch vụ với kết quả từ chối hợp lệ hoặc hành động của client.
- Tính tỷ lệ lỗi theo endpoint và loại kết quả mà không làm sai mẫu số.
- Chọn ngưỡng dựa trên SLO, tốc độ tiêu thụ error budget và lượng request.
- Đặt mức độ cảnh báo theo tác động, giảm thông báo trùng bằng grouping và inhibition.
- Định tuyến cảnh báo tới đội trực, gắn runbook và kiểm thử toàn bộ đường truyền.

## 1. Xác định chính xác một request bị lỗi

HTTP status là tín hiệu hữu ích nhưng chưa đủ để kết luận request có làm người dùng thất bại hay không. Cần định nghĩa kết quả ở tầng dịch vụ và thống nhất cách phân loại giữa ứng dụng, metric, dashboard và luật cảnh báo.

Một bộ giá trị `result` có số lượng nhỏ, ổn định có thể gồm:

| `result` | Ví dụ thường gặp | Cách hiểu ban đầu |
|---|---|---|
| `success` | HTTP 2xx; thao tác nghiệp vụ hoàn tất | Request thành công theo hợp đồng API |
| `client_error` | HTTP 400, 401, 403, 404, 422 | Client gửi dữ liệu hoặc yêu cầu không hợp lệ; thường không tính là lỗi SLO của dịch vụ |
| `server_error` | HTTP 500, 501; lỗi xử lý nội bộ | Dịch vụ không hoàn thành request |
| `timeout` | Hết deadline, HTTP 408 hoặc 504 | Request không hoàn tất trong thời gian cam kết |
| `rate_limited` | HTTP 429 hoặc gRPC `RESOURCE_EXHAUSTED` | Request bị giới hạn; cần xác định đây là hành vi bảo vệ dự kiến hay người dùng hợp lệ bị từ chối |
| `cancelled` | Client đóng kết nối hoặc hủy request | Không mặc định xem là lỗi dịch vụ nếu không có bằng chứng dịch vụ gây ra việc hủy |

Đây là quy ước mẫu, không phải bảng ánh xạ bắt buộc cho mọi hệ thống. Hãy viết chính sách phân loại theo hợp đồng API và SLO của dịch vụ. Ví dụ, `401` do token hết hạn có thể là kết quả dự kiến; nhưng một đợt `401` tăng đột biến sau khi triển khai có thể chỉ ra lỗi xác thực. `404` trên endpoint tìm kiếm có thể bình thường, trong khi `404` tăng trên endpoint nội bộ vừa đổi route có thể là dấu hiệu triển khai sai. `429` do giới hạn một client gây quá tải có thể là hành vi đúng; `429` chặn phần lớn người dùng hợp lệ lại là tác động cần cảnh báo.

Với HTTP, có thể bắt đầu bằng các quy tắc sau rồi điều chỉnh theo nghiệp vụ:

- `5xx` thường là lỗi phía server; phân loại riêng timeout nếu muốn theo dõi độ trễ vượt deadline.
- `408` và `504` thường được xếp vào `timeout`.
- `429` được xếp vào `rate_limited`, không gộp lẫn với mọi `4xx`.
- `4xx` còn lại thường là `client_error`, nhưng vẫn cần dashboard hoặc cảnh báo bất thường khi tỷ lệ tăng sau thay đổi.
- Client abort chỉ được xếp vào lỗi dịch vụ khi có bằng chứng như server đóng kết nối hoặc xử lý vượt deadline.

Với gRPC, nên chuẩn hóa các mã như `DEADLINE_EXCEEDED`, `UNAVAILABLE`, `INTERNAL` và `RESOURCE_EXHAUSTED` về cùng bộ kết quả có ý nghĩa tương đương. Không dùng chuỗi exception hoặc thông điệp lỗi tự do làm nhãn metric.

Các nhóm nguyên nhân có thể được theo dõi bằng một chiều riêng, chẳng hạn `failure_source="application|dependency|gateway|unknown"`. Giữ `result` là kết quả cuối cùng nhìn từ phía người gọi; dùng `failure_source` để tìm nơi phát sinh lỗi. Cách này tránh việc một request vừa bị đếm là `timeout`, vừa bị đếm là `dependency_error` trong cùng một mẫu số.

### Đếm kết quả cuối cùng và lần thử nội bộ

Một request có thể được retry nhiều lần trước khi trả kết quả. Nếu người dùng nhận được kết quả thành công sau retry, request đó là thành công ở góc nhìn trải nghiệm người dùng. Tuy nhiên, các lần thử lỗi vẫn quan trọng vì chúng làm tăng tải, độ trễ và nguy cơ cạn tài nguyên.

Do đó, nên tách hai tín hiệu:

1. **Request-level outcome:** kết quả cuối cùng của một yêu cầu logic từ góc nhìn client; dùng để tính SLI/SLO trải nghiệm người dùng.
2. **Attempt-level failure:** từng lần gọi tới service hoặc dependency; dùng để phát hiện retry storm, dependency chập chờn và tải phát sinh.

Không cộng số lần retry vào mẫu số request-level. Nếu không, hệ thống có thể báo tỷ lệ thành công đẹp hơn thực tế hoặc làm sai số request mà người dùng đã gửi.

## 2. Xây dựng SLI tỷ lệ lỗi có mẫu số đúng

Tỷ lệ lỗi cơ bản được tính như sau:

\[
\text{Error rate} = \frac{\text{Số sự kiện lỗi đủ điều kiện}}{\text{Tổng số sự kiện request đủ điều kiện}}
\]

Điểm quyết định nằm ở cụm từ **đủ điều kiện**. Mẫu số phải đại diện cho lưu lượng mà SLO cam kết phục vụ. Thường cần loại health check nội bộ, scrape endpoint, traffic kiểm thử không đại diện cho người dùng và request bị hủy từ client nếu chính sách SLO không tính các trường hợp đó. Không loại một loại lỗi chỉ để làm tỷ lệ trông thấp hơn.

Ví dụ, một metric counter có thể dùng các nhãn giới hạn như `service`, `route`, `result` và `slo_eligible`:

```text
api_requests_total{
  service="checkout",
  route="POST /orders",
  result="server_error",
  slo_eligible="true"
}
```

`route` phải là route template hoặc tên operation ổn định, chẳng hạn `GET /orders/{id}`. Không gắn URL thô có ID đơn hàng, `user_id`, email, request ID, IP, query string hoặc nội dung exception vào nhãn metric. Những giá trị này làm cardinality tăng nhanh, gây tốn bộ nhớ và có thể làm lộ dữ liệu. Nếu cần điều tra một request cụ thể, dùng log hoặc trace có kiểm soát quyền truy cập.

Ví dụ PromQL dưới đây tính tỷ lệ `server_error` và `timeout` trong 5 phút cho mỗi service và route. Giả sử metric đã chuẩn hóa kết quả và `slo_eligible="true"` đúng với chính sách SLO:

```promql
sum by (service, route) (
  rate(api_requests_total{
    slo_eligible="true",
    result=~"server_error|timeout"
  }[5m])
)
/
clamp_min(
  sum by (service, route) (
    rate(api_requests_total{slo_eligible="true"}[5m])
  ),
  1e-9
)
```

`rate()` chuyển counter thành tốc độ request mỗi giây; cả tử số và mẫu số đều dùng cùng cửa sổ và cùng nhóm nhãn. `clamp_min()` tránh phép chia cho 0 khi không có traffic. Nó không thay thế điều kiện lượng request tối thiểu: một mẫu số rất nhỏ vẫn có thể tạo tỷ lệ dao động mạnh.

Để xem từng loại kết quả, hãy phân rã số request theo `result` trên dashboard. Có thể tạo panel riêng cho tỷ lệ `client_error`, `rate_limited`, `server_error` và `timeout`; chính sách SLO quyết định nhóm nào được tính là sự kiện lỗi. Không gộp mọi `4xx` vào tử số nếu phần lớn là lỗi nhập liệu hợp lệ của client.

## 3. Chọn ngưỡng theo SLO, lưu lượng và tốc độ tiêu thụ error budget

Một ngưỡng cố định như “lỗi trên 1% thì page” có thể phù hợp với một API nhưng quá nhạy hoặc quá chậm với API khác. Hãy bắt đầu từ SLO:

- SLO thành công 99,9% cho phép tỷ lệ sự kiện lỗi tối đa 0,1% trong cửa sổ đánh giá.
- **Error budget** là phần lỗi cho phép: `1 - SLO target`.
- **Burn rate** là tỷ lệ lỗi quan sát được chia cho tỷ lệ lỗi cho phép. Burn rate 10x nghĩa là dịch vụ đang tiêu thụ error budget nhanh gấp 10 lần tốc độ tương ứng với SLO.

Ví dụ, với SLO 99,9%, tỷ lệ lỗi 2% tương đương burn rate 20x trong cửa sổ đang đo. Đây là dấu hiệu cần điều tra nhanh nếu cửa sổ đủ đại diện và lượng request đủ lớn. Các con số chỉ minh họa cách tính; ngưỡng thực tế phải dựa trên chu kỳ SLO, mức độ quan trọng của API, traffic và thời gian đội trực cần để phản ứng.

Một chính sách thực tế thường kết hợp:

1. **Tỷ lệ lỗi:** đo phần request bị lỗi trong một cửa sổ ngắn.
2. **Lượng request tối thiểu:** tránh page chỉ vì một lỗi trên vài request.
3. **Thời gian duy trì:** dùng `for` để lọc dao động ngắn, nhưng không đặt quá dài đến mức che khuất sự cố nghiêm trọng.
4. **Burn rate nhiều cửa sổ:** kiểm tra cả cửa sổ ngắn và dài để phân biệt sự cố tăng nhanh với suy giảm kéo dài.
5. **Tín hiệu tác động:** xét route quan trọng, vùng triển khai, số request lỗi mỗi giây, latency và trạng thái dependency.

Với lưu lượng thấp, tỷ lệ phần trăm dễ nhảy từ 0% lên 100%. Khi đó, bổ sung kiểm tra synthetic hoặc probe cho luồng quan trọng, ngưỡng số lỗi tuyệt đối có ý nghĩa, hoặc cửa sổ dài hơn. Không hạ thấp điều kiện lượng request chỉ để ép mọi endpoint phát cảnh báo theo cùng một công thức.

### Ví dụ luật cảnh báo Prometheus

Luật sau minh họa một cảnh báo khi tỷ lệ `server_error` và `timeout` vượt 2% trong 5 phút, đồng thời có ít nhất 100 request đủ điều kiện trong cửa sổ đó:

```yaml
groups:
  - name: api-error-rate
    rules:
      - alert: ApiServerErrorRateHigh
        expr: |
          (
            sum by (service, route) (
              rate(api_requests_total{
                slo_eligible="true",
                result=~"server_error|timeout"
              }[5m])
            )
            /
            clamp_min(
              sum by (service, route) (
                rate(api_requests_total{slo_eligible="true"}[5m])
              ),
              1e-9
            )
          ) > 0.02
          and on (service, route)
          sum by (service, route) (
            increase(api_requests_total{slo_eligible="true"}[5m])
          ) >= 100
        for: 5m
        labels:
          severity: page
          team: payments
          category: api-error
        annotations:
          summary: "Tỷ lệ lỗi API cao: {{ $labels.service }} {{ $labels.route }}"
          description: "Tỷ lệ server error/timeout vượt 2% trong 5 phút. Kiểm tra dashboard, vùng ảnh hưởng và runbook."
          runbook_url: "https://docs.example.com/runbooks/api-error-rate"
```

Trong ví dụ, `2%`, `100 request`, `5m` và `severity: page` là giá trị khởi đầu để minh họa, không phải mặc định dùng cho production. Thay chúng bằng ngưỡng đã được thống nhất từ SLO và dữ liệu vận hành; thay URL mẫu bằng runbook thật. Nếu `rate_limited` được tính là lỗi theo SLO, bổ sung nó vào tập `result` sau khi xác nhận chính sách.

Không nên chỉ có một luật tổng hợp. Có thể tạo luật riêng cho timeout, server error và rate limit để người trực biết loại kết quả nào đang tăng. Đồng thời giữ một cảnh báo SLO burn rate tổng thể để phát hiện tác động chung, kể cả khi nhiều nhóm lỗi nhỏ cùng cộng lại làm cạn error budget.

## 4. Gắn mức cảnh báo với mức ảnh hưởng tới người dùng

Tỷ lệ lỗi là một phần của mức độ nghiêm trọng. Khi đánh giá tác động, hãy trả lời các câu hỏi:

- Request lỗi có thuộc luồng quan trọng như đăng nhập, đặt hàng, thanh toán hoặc đọc dữ liệu chính không?
- Có bao nhiêu request bị lỗi mỗi giây và tình trạng kéo dài bao lâu?
- Lỗi xảy ra trên một route, một vùng, một phiên bản hay toàn bộ dịch vụ?
- Client có retry thành công hay người dùng vẫn nhận kết quả thất bại hoặc độ trễ vượt cam kết?
- Có tín hiệu đi kèm như p95/p99 latency tăng, queue backlog, saturation hoặc dependency unavailable không?

Không suy ra số người dùng bị ảnh hưởng trực tiếp từ số request lỗi: một người có thể tạo nhiều request, và một request có thể phục vụ nhiều thao tác. Nếu cần ước lượng người dùng, dùng phép đo tổng hợp được thiết kế riêng, có giới hạn cardinality và bảo vệ dữ liệu cá nhân.

Một ma trận phân loại ban đầu:

| Mức xử lý | Khi nào dùng | Hành động mong đợi |
|---|---|---|
| Page / đánh thức đội trực | Luồng quan trọng thất bại; burn rate cao; nhiều request hợp lệ bị từ chối; hoặc sự cố đang lan rộng | Người trực xác nhận, đánh giá tác động và bắt đầu runbook ngay |
| Warning / ticket | Tỷ lệ lỗi tăng có kiểm soát, burn rate chậm, chỉ ảnh hưởng một phần nhỏ hoặc có xu hướng xấu dần | Đội sở hữu dịch vụ điều tra trong giờ làm việc hoặc theo SLA nội bộ |
| Dashboard / theo dõi | Kết quả client error thông thường, lỗi ít và không vượt chính sách, hoặc tín hiệu chưa cần hành động ngay | Theo dõi xu hướng và dùng khi điều tra thay đổi |

Ví dụ: `500` tăng trên `POST /payments` có thể cần page dù chỉ chiếm một phần traffic vì đây là luồng giao dịch trọng yếu. `404` tăng trên endpoint tìm kiếm có thể chỉ cần dashboard nếu đúng với hành vi người dùng. Nhưng nếu `404` xuất hiện trên toàn bộ route sau một lần deploy, hãy nâng mức cảnh báo vì có thể API gateway hoặc routing đã cấu hình sai.

## 5. Giảm nhiễu bằng grouping và inhibition

Khi một dịch vụ gặp sự cố, nhiều route hoặc nhiều luật có thể cùng firing. Nếu mỗi alert tạo một thông báo riêng, người trực khó nhận ra sự kiện gốc.

**Grouping** gom các alert tương tự thành một nhóm thông báo. Chọn nhãn nhóm phản ánh cùng một sự cố, ví dụ `cluster`, `service`, `alertname` và `severity`. Nếu group theo `route`, một sự cố có thể tạo nhiều nhóm; chỉ thêm nhãn này khi người trực thật sự cần nhận biết từng route độc lập. Không group theo request ID, user ID hoặc nhãn có cardinality cao.

Ví dụ cấu hình Alertmanager:

```yaml
route:
  receiver: platform-default
  group_by: [cluster, service, alertname, severity]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="payments"
        - severity="page"
      receiver: payments-oncall
    - matchers:
        - severity="warning"
      receiver: devops-triage
```

`group_wait`, `group_interval` và `repeat_interval` cần điều chỉnh theo mức khẩn cấp và cơ chế nhận thông báo của đội. Không đặt thời gian chờ dài cho page alert nếu nó làm chậm phản ứng với sự cố.

**Inhibition** ngăn một cảnh báo ít nghiêm trọng gửi thông báo khi đã có cảnh báo nghiêm trọng hơn mô tả cùng sự cố. Ví dụ, khi `ApiSloFastBurn` đang page cho cùng service và SLO, có thể tạm ẩn `ApiErrorRateWarning` tương ứng:

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="ApiSloFastBurn"
      - severity="page"
    target_matchers:
      - alertname="ApiErrorRateWarning"
      - severity="warning"
    equal: [cluster, service, slo]
```

Các nhãn trong `equal` phải có mặt và mang cùng ý nghĩa ở cả hai alert. Quy tắc inhibition cần đủ hẹp để chỉ triệt thông báo cấp thấp thuộc cùng phạm vi. Không tạo quy tắc kiểu “mọi page alert đều ẩn mọi warning của cả cluster”, vì warning về một dependency hoặc dịch vụ khác có thể là sự cố độc lập. Grouping chỉ gom thông báo; inhibition mới là cơ chế ẩn alert đích khi điều kiện khớp.

Với bảo trì có kế hoạch, dùng silence có thời hạn, người chịu trách nhiệm và lý do cụ thể. Silence không thay thế việc sửa ngưỡng hoặc nhãn sai.

## 6. Định tuyến cảnh báo tới đúng đội trực

Luật cảnh báo nên gắn các nhãn vận hành ổn định, tối thiểu thường gồm:

- `team`: đội sở hữu dịch vụ hoặc thành phần cần xử lý.
- `severity`: mức phản ứng đã thống nhất, ví dụ `page` hoặc `warning`.
- `service`: tên dịch vụ chuẩn trong hệ thống quan sát.
- `cluster` hoặc `region`: phạm vi triển khai bị ảnh hưởng.
- `category` hoặc `slo`: nhóm tín hiệu để grouping và inhibition chính xác.

Alertmanager dùng các nhãn này để chọn receiver. Hãy kiểm tra thứ tự route, receiver mặc định và hành vi khi nhãn `team` bị thiếu. Cảnh báo page phải tới đúng lịch trực hiện hành; cảnh báo warning có thể vào kênh triage hoặc hệ thống ticket. Một alert không có owner hoặc receiver rõ ràng thường không thể hành động được.

Mỗi alert nên có `summary` ngắn, `description` nêu điều kiện firing và mức tác động, cùng liên kết tới dashboard và runbook. Nội dung phải giúp người trực trả lời nhanh: dịch vụ nào, route nào, vùng nào, loại kết quả nào, tỷ lệ và cửa sổ đo là bao nhiêu, ai chịu trách nhiệm và bước đầu tiên là gì.

## 7. Viết runbook cho cảnh báo tỷ lệ lỗi

Runbook nên đủ cụ thể để người trực bắt đầu xử lý khi chưa biết nguyên nhân. Với cảnh báo tỷ lệ lỗi API, có thể tổ chức theo trình tự:

1. **Xác nhận tín hiệu:** mở dashboard được đính kèm; kiểm tra tỷ lệ lỗi, số request, cửa sổ đo và thời điểm bắt đầu. Xác nhận alert không chỉ do traffic quá thấp hoặc metric mất dữ liệu.
2. **Khoanh vùng tác động:** phân rã theo `result`, route, region, phiên bản và `failure_source`. So sánh với latency, saturation, queue và dependency.
3. **Đối chiếu thay đổi:** kiểm tra lần deploy, cấu hình gateway, feature flag, secret, quota và thay đổi dependency gần thời điểm bắt đầu.
4. **Giảm tác động:** theo quy trình của dịch vụ, cân nhắc rollback, tắt feature flag, chuyển traffic, khôi phục dependency hoặc điều chỉnh quota. Chỉ thực hiện hành động có sẵn trong runbook và hiểu rõ ảnh hưởng.
5. **Xác minh phục hồi:** quan sát tỷ lệ lỗi và burn rate qua đủ cửa sổ; xác nhận request thành công trở lại và không phát sinh lỗi phụ.
6. **Ghi nhận:** cập nhật timeline, phạm vi ảnh hưởng, nguyên nhân đã xác nhận, hành động giảm thiểu và việc cần làm sau sự cố.

Runbook cần nêu rõ người hoặc đội escalation khi bước xử lý đầu tiên không hiệu quả. Liên kết phải có quyền truy cập phù hợp và được kiểm tra định kỳ; một URL tồn tại nhưng người trực không mở được vẫn là runbook không sử dụng được.

## 8. Kiểm thử toàn bộ đường truyền cảnh báo

Kiểm thử biểu thức PromQL mới chỉ xác nhận một phần. Một alert có thể tính đúng nhưng vẫn thất bại vì route sai, receiver lỗi, lịch trực không còn hiệu lực hoặc thông báo thiếu runbook.

Thực hiện kiểm thử theo từng lớp:

1. **Metric và phân loại:** tạo hoặc phát lại dữ liệu mẫu cho `success`, `client_error`, `server_error`, `timeout` và `rate_limited`; xác nhận từng request được gắn đúng một kết quả cuối cùng và mẫu số SLO đúng chính sách.
2. **Luật cảnh báo:** dùng bộ dữ liệu kiểm thử của Prometheus (`promtool test rules`) để xác nhận alert firing khi vượt ngưỡng, không firing khi dưới ngưỡng hoặc không đủ lượng request, và có đúng nhãn/annotation.
3. **Grouping và inhibition:** phát các alert mẫu cùng service để xác nhận chúng được gom đúng; phát một cặp page/warning để xác nhận chỉ warning cùng phạm vi bị inhibition.
4. **Routing:** kiểm tra các tổ hợp `team`, `severity`, `service` và route mặc định; xác nhận cảnh báo tới receiver dự kiến. Kiểm tra cả trường hợp thiếu nhãn hoặc nhãn không khớp.
5. **Kênh thông báo:** gửi thông báo thử qua integration hoặc môi trường staging; xác nhận người trực nhận được, nội dung dễ hiểu và các liên kết dashboard/runbook mở được.
6. **Diễn tập xử lý:** để người trực thực hiện bước xác nhận, phân loại, escalation và đóng alert; ghi lại điểm gây chậm hoặc thông tin còn thiếu.

Sau khi đổi metric, ngưỡng, nhãn hoặc receiver, chạy lại các kiểm thử bị ảnh hưởng. Không tạo tải lỗi trên production chỉ để thử page nếu hệ thống chưa có quy trình diễn tập được kiểm soát.

## 9. Các lỗi thiết kế thường gặp

- **Gộp mọi `4xx` vào lỗi dịch vụ:** làm cảnh báo nhạy với dữ liệu đầu vào sai và hành vi client bình thường. Hãy phân loại riêng `client_error` và theo dõi đột biến theo ngữ cảnh.
- **Chỉ nhìn phần trăm:** một lỗi trên một request có thể thành 100%. Bổ sung lượng request tối thiểu hoặc tín hiệu synthetic cho route ít traffic.
- **Chỉ nhìn số lỗi tuyệt đối:** số lỗi tăng có thể chỉ vì traffic tăng. Theo dõi cả tỷ lệ và số lỗi để hiểu quy mô.
- **Đếm retry như request mới trong SLI:** làm sai mẫu số và che khuất trải nghiệm cuối cùng. Tách request-level outcome khỏi attempt-level failure.
- **Dùng một ngưỡng cho mọi route:** bỏ qua mức độ quan trọng khác nhau giữa các luồng. Gắn ngưỡng với SLO và tác động.
- **Thiếu owner hoặc runbook:** alert có thể firing nhưng không ai biết phải làm gì. Bắt buộc kiểm tra nhãn định tuyến và liên kết xử lý.
- **Inhibition quá rộng:** che mất cảnh báo độc lập. Chỉ inhibition khi các nhãn phạm vi chứng minh hai alert thuộc cùng sự cố.
- **Không kiểm tra notification end-to-end:** luật có thể đúng nhưng thông báo không đến đội trực. Kiểm thử từ metric tới người nhận.

## 10. Checklist trước khi đưa cảnh báo vào vận hành

- [ ] Định nghĩa rõ kết quả nào là lỗi SLO và kết quả nào chỉ cần theo dõi.
- [ ] Tử số và mẫu số cùng phạm vi request, cùng cửa sổ và không đếm retry sai cách.
- [ ] Nhãn metric có cardinality thấp, không chứa dữ liệu định danh hoặc nội dung tự do.
- [ ] Ngưỡng có căn cứ từ SLO, burn rate, lượng request và mức quan trọng của route.
- [ ] Có cách xử lý riêng cho traffic thấp và dữ liệu metric bị thiếu.
- [ ] Alert có severity, team, service, phạm vi, summary, dashboard và runbook.
- [ ] Grouping gom đúng sự cố; inhibition chỉ ẩn cảnh báo cấp thấp tương ứng.
- [ ] Route và receiver đã được kiểm tra, bao gồm trường hợp nhãn thiếu.
- [ ] Đường truyền từ luật cảnh báo tới người trực đã được thử nghiệm.
- [ ] Runbook có bước xác nhận, khoanh vùng, giảm tác động, xác minh phục hồi và escalation.

Một cảnh báo tỷ lệ lỗi tốt giúp người trực hiểu **điều gì đang hỏng, ai đang bị ảnh hưởng, mức độ khẩn cấp và bước tiếp theo**. Khi kết quả request được phân loại nhất quán, ngưỡng bám theo SLO và đường truyền thông báo được kiểm thử, cảnh báo trở thành tín hiệu vận hành có thể hành động thay vì một con số gây nhiễu.
