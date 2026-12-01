# Viết truy vấn tỷ lệ lỗi và kiểm thử trường hợp lưu lượng thấp

## Mục tiêu thực hành

Sau bài lab này, bạn có thể:

- Xác định tử số, mẫu số và cửa sổ thời gian của tỷ lệ lỗi HTTP.
- Viết truy vấn PromQL tính tỷ lệ phản hồi 5xx theo dịch vụ.
- Phân biệt tỷ lệ lỗi cao do sự cố với tỷ lệ phần trăm dao động vì chỉ có vài request.
- Thêm điều kiện lưu lượng tối thiểu cho cảnh báo và kiểm thử cả lưu lượng thấp lẫn không có lưu lượng.
- Chọn tín hiệu bổ sung để vẫn phát hiện được dịch vụ ngừng hoạt động khi request thực tế quá ít.

Bài lab thuộc module `DEVOPS_ALERTING_STRATEGY`, tập trung vào thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Ví dụ dùng Prometheus và PromQL; nếu hệ thống của bạn đặt tên metric hoặc label khác, hãy thay chúng bằng schema thực tế.

## Bối cảnh và dữ liệu giả định

Bạn trực vận hành dịch vụ `checkout`. Prometheus thu thập counter:

```promql
http_requests_total{
  service="checkout",
  route="/orders",
  method="POST",
  code="500"
}
```

Các label trong ví dụ:

| Label | Ý nghĩa | Quy tắc |
|---|---|---|
| `service` | Tên dịch vụ | Bắt buộc có trên mọi chuỗi metric dùng chung truy vấn |
| `code` | Mã phản hồi HTTP | Dùng `5..` để chọn phản hồi 5xx |
| `route` | Route đã chuẩn hóa | Không dùng URL thô chứa user ID, order ID hoặc query string |
| `method` | Phương thức HTTP | Chỉ giữ nếu cần phân tích theo phương thức |

`http_requests_total` là counter tăng theo số request. Counter có thể được khởi tạo lại khi tiến trình khởi động lại, vì vậy hãy dùng `rate()` hoặc `increase()` để tính tốc độ và số lượng trong một cửa sổ. Đặt `rate()` trước phép `sum` để Prometheus xử lý reset của từng counter trước khi tổng hợp.

Trong lab, “lỗi” nghĩa là phản hồi HTTP 5xx. Phản hồi 4xx thường phản ánh đầu vào hoặc quyền của client nên không tự động gộp vào tỷ lệ lỗi dịch vụ. Nếu SLO của hệ thống định nghĩa 429, timeout hoặc lỗi phụ thuộc khác là lỗi, hãy bổ sung chúng theo đúng định nghĩa SLI đã thống nhất.

## Bước 1 — Tính tổng request và request lỗi

Tốc độ request trung bình trong 5 phút:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Tốc độ request 5xx trong cùng cửa sổ:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout", code=~"5.."}[5m])
)
```

Hai truy vấn phải dùng cùng bộ lọc dịch vụ và cùng cửa sổ thời gian. Nếu tử số và mẫu số khác phạm vi, tỷ lệ tính được sẽ không còn ý nghĩa. Nếu metric của bạn dùng label `status` thay cho `code`, hãy đổi bộ lọc tương ứng.

## Bước 2 — Viết truy vấn tỷ lệ lỗi

Tỷ lệ lỗi là số request 5xx chia cho tổng request trong cùng cửa sổ:

```promql
(
  sum by (service) (
    rate(http_requests_total{service="checkout", code=~"5.."}[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total{service="checkout"}[5m])
  )
) * 100
```

Kết quả là phần trăm. Ví dụ, 8 request lỗi trên 100 request tương ứng 8%.

Khi không có phản hồi 5xx, chuỗi metric ở tử số có thể không tồn tại. Để biểu diễn trường hợp “có request nhưng không có lỗi” thành 0%, có thể dùng biến thể sau:

```promql
(
  (
    sum by (service) (
      rate(http_requests_total{service="checkout", code=~"5.."}[5m])
    )
    or on (service)
    (
      0 * sum by (service) (
        rate(http_requests_total{service="checkout"}[5m])
      )
    )
  )
  /
  sum by (service) (
    rate(http_requests_total{service="checkout"}[5m])
  )
) * 100
```

Phần `or on (service) (0 * ...)` tạo tử số bằng 0 cho dịch vụ đang có request nhưng chưa có chuỗi 5xx. Nếu mẫu số bằng 0, phép chia vẫn không tạo ra một tỷ lệ có ý nghĩa (có thể là `NaN` hoặc không có chuỗi kết quả). Giữ trạng thái đó để nhận biết “không có dữ liệu do không có traffic”; đừng ép mẫu số về một số dương rất nhỏ rồi hiển thị 0%, vì như vậy dashboard có thể khiến người trực hiểu nhầm rằng dịch vụ đang khỏe.

## Bước 3 — Đặt điều kiện lưu lượng tối thiểu

Một lỗi trong 5 request tạo ra tỷ lệ 20%. Con số phần trăm lớn nhưng mẫu quá nhỏ để kết luận dịch vụ đang gặp sự cố diện rộng. Với cảnh báo tỷ lệ lỗi, hãy kết hợp hai điều kiện:

1. Tỷ lệ 5xx vượt ngưỡng, ví dụ 5%.
2. Có ít nhất 20 request trong cửa sổ 5 phút.

Truy vấn điều kiện hoàn chỉnh:

```promql
(
  (
    (
      sum by (service) (
        rate(http_requests_total{service="checkout", code=~"5.."}[5m])
      )
      or on (service)
      (
        0 * sum by (service) (
          rate(http_requests_total{service="checkout"}[5m])
        )
      )
    )
    /
    sum by (service) (
      rate(http_requests_total{service="checkout"}[5m])
    )
  ) > 0.05
)
and on (service)
(
  sum by (service) (
    increase(http_requests_total{service="checkout"}[5m])
  ) >= 20
)
```

Trong biểu thức này, tỷ lệ được so sánh với `0.05` vì chưa nhân 100; điều kiện lưu lượng dùng `increase()` để đếm request gần đúng trong 5 phút. Toán tử `and on (service)` chỉ giữ dịch vụ thỏa cả hai điều kiện. Ngưỡng 5% và 20 request là giá trị minh họa cho lab, không phải ngưỡng mặc định phù hợp với mọi hệ thống. Hãy chọn ngưỡng dựa trên SLI/SLO, lưu lượng nền, độ nhạy mong muốn và mức độ ảnh hưởng tới người dùng.

Ví dụ rule để đưa vào file rule của Prometheus:

```yaml
groups:
  - name: checkout-error-ratio
    rules:
      - alert: CheckoutHighHttpErrorRatio
        expr: |
          (
            (
              (
                sum by (service) (
                  rate(http_requests_total{service="checkout", code=~"5.."}[5m])
                )
                or on (service)
                (
                  0 * sum by (service) (
                    rate(http_requests_total{service="checkout"}[5m])
                  )
                )
              )
              /
              sum by (service) (
                rate(http_requests_total{service="checkout"}[5m])
              )
            ) > 0.05
          )
          and on (service)
          (
            sum by (service) (
              increase(http_requests_total{service="checkout"}[5m])
            ) >= 20
          )
        for: 5m
        labels:
          severity: warning
          team: commerce
        annotations:
          summary: "Tỷ lệ HTTP 5xx của {{ $labels.service }} vượt 5%"
          description: "Tỷ lệ 5xx vượt 5% và có ít nhất 20 request trong 5 phút. Kiểm tra dashboard và runbook của checkout."
```

`for: 5m` yêu cầu điều kiện duy trì liên tục trước khi cảnh báo chuyển sang trạng thái firing. Nó giúp giảm cảnh báo do một đợt tăng lỗi rất ngắn. Hãy cân nhắc thời gian này cùng độ trễ phát hiện mà SLO cho phép.

## Bước 4 — Kiểm thử các trường hợp lưu lượng

Chạy truy vấn tỷ lệ, truy vấn số request và biểu thức cảnh báo trong Prometheus UI hoặc môi trường kiểm thử. Dùng cùng cửa sổ 5 phút cho cả ba phép kiểm tra.

| Kịch bản trong 5 phút | Tổng request | Request 5xx | Tỷ lệ | Điều kiện tối thiểu 20 request | Kết quả mong đợi |
|---|---:|---:|---:|---|---|
| Bình thường, lưu lượng cao | 100 | 0 | 0% | Đạt | Không cảnh báo |
| Lỗi tăng ở lưu lượng cao | 100 | 8 | 8% | Đạt | Cảnh báo sau khi điều kiện giữ đủ 5 phút |
| Ít request, một lỗi | 5 | 1 | 20% | Không đạt | Không kích hoạt cảnh báo tỷ lệ lỗi |
| Rất ít request, mọi request đều lỗi | 2 | 2 | 100% | Không đạt | Không kích hoạt cảnh báo tỷ lệ lỗi; cần tín hiệu bổ sung nếu đây là dịch vụ ít traffic |
| Không có request | 0 | 0 | Không xác định | Không đạt | Không coi là tỷ lệ lỗi 0%; kiểm tra tín hiệu availability hoặc nhu cầu traffic |

Với từng kịch bản, xác minh:

1. Tử số và mẫu số đang lọc đúng `service`, mã phản hồi và cửa sổ 5 phút.
2. Khi có request nhưng không có 5xx, truy vấn tỷ lệ trả về 0% thay vì mất chuỗi kết quả.
3. Khi tổng request dưới 20, biểu thức cảnh báo không trả về chuỗi cho dịch vụ đó, dù tỷ lệ phần trăm có thể cao.
4. Khi không có request, không diễn giải `NaN`, giá trị rỗng hoặc chuỗi vắng mặt thành bằng chứng dịch vụ khỏe.
5. Khi có ít nhất 20 request và tỷ lệ vượt 5% liên tục đủ thời gian `for`, rule chuyển sang firing.

Nếu dùng `promtool`, hãy lưu rule vào `alerts.yml` và viết fixture kiểm thử trong `low-traffic.test.yml`. Fixture tối thiểu cần có hai nhóm dữ liệu: counter 200/500 tạo tỷ lệ lỗi trên 5% với ít nhất 20 request; và counter chỉ tăng tổng cộng 1–2 request nhưng tỷ lệ lỗi cao. Khai báo cả hai trường hợp trong `alert_rule_test`; trường hợp đầu kỳ vọng alert firing sau thời gian `for`, trường hợp lưu lượng thấp kỳ vọng `exp_alerts: []`. Chạy:

```sh
promtool check rules alerts.yml
promtool test rules low-traffic.test.yml
```

Nếu test không đạt, kiểm tra timestamp đánh giá, số mẫu nằm trong cửa sổ `[5m]`, label đầu vào và thời gian `for`. Dữ liệu test phải có đủ mẫu cách nhau theo scrape interval để `rate()` tính được.

## Bước 5 — Xử lý đúng rủi ro của dịch vụ ít traffic

Điều kiện lưu lượng tối thiểu làm cảnh báo tỷ lệ ổn định hơn, nhưng cũng có nghĩa một dịch vụ ít request có thể không bao giờ đạt ngưỡng 20 request. Đừng dùng riêng rule này để khẳng định dịch vụ ít traffic đang hoạt động tốt.

Bổ sung tín hiệu phù hợp với hành vi dịch vụ:

- Dùng blackbox probe hoặc synthetic transaction để phát hiện endpoint không truy cập được, kể cả khi không có người dùng gửi request.
- Với tác vụ nền, theo dõi heartbeat, thời điểm hoàn tất lần chạy gần nhất hoặc độ trễ xử lý hàng đợi.
- Nếu một lỗi đơn lẻ cũng gây tác động lớn, tạo rule riêng dựa trên số lỗi tuyệt đối, loại giao dịch quan trọng hoặc burn rate của error budget.
- Nếu traffic giảm bất thường trong khi dịch vụ được kỳ vọng phải có nhu cầu, theo dõi request volume hoặc business heartbeat bằng ngưỡng theo giờ/ngày phù hợp.

Các rule bổ sung nên có ý nghĩa vận hành riêng và runbook riêng. Khi cảnh báo tỷ lệ lỗi firing, người trực cần biết dashboard nào xác nhận phạm vi ảnh hưởng, log/trace nào để truy nguyên, và hành động giảm thiểu nào được phép thực hiện.

## Bài tập hoàn thành

Thực hiện trên một dịch vụ thử nghiệm hoặc dữ liệu giả lập:

1. Thay `checkout` và `code` bằng tên metric/label thực tế của dịch vụ.
2. Chạy truy vấn tổng request, request 5xx và tỷ lệ lỗi; xác nhận chúng cùng phạm vi và cửa sổ.
3. Thêm điều kiện tối thiểu 20 request/5 phút vào rule, rồi giải thích vì sao cần điều kiện này.
4. Kiểm thử tối thiểu bốn tình huống: bình thường, lỗi cao với traffic đủ lớn, tỷ lệ cao với traffic thấp, và không có traffic.
5. Kiểm tra rule không báo động ở tình huống traffic thấp, nhưng probe hoặc heartbeat vẫn phát hiện được dịch vụ không khả dụng khi có yêu cầu kiểm tra.
6. Ghi lại ngưỡng đã chọn, lý do, kết quả từng test và đường dẫn runbook liên quan.

## Tiêu chí nghiệm thu

- Truy vấn dùng counter với `rate()`/`increase()`, lọc 5xx đúng và tính tử số/mẫu số trên cùng tập request.
- Tỷ lệ được tính theo dịch vụ với label có cardinality kiểm soát được.
- Trường hợp không có lỗi được biểu diễn là 0% khi có traffic; trường hợp không có traffic được nhận diện là không xác định hoặc không có dữ liệu.
- Cảnh báo tỷ lệ có điều kiện lưu lượng tối thiểu và thời gian giữ phù hợp.
- Test chứng minh trường hợp lỗi cao với traffic đủ lớn sẽ cảnh báo, còn trường hợp traffic thấp không tạo cảnh báo tỷ lệ gây nhiễu.
- Có tín hiệu bổ sung và hướng dẫn xử lý cho dịch vụ ít traffic hoặc không phát sinh request.


