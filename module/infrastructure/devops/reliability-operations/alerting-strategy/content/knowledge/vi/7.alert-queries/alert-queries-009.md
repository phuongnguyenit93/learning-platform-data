# Xử lý phép nối nhãn và tránh nhân số lượng chuỗi thời gian

Trong Prometheus, một metric thường được xuất thành nhiều time series theo `service`, `region`, `instance`, `pod` và các label khác. Khi cần bổ sung metadata như đội sở hữu hoặc tier dịch vụ, hoặc so sánh hai metric có tập label khác nhau, truy vấn phải ghép đúng các series tương ứng. Ghép sai có thể làm truy vấn lỗi do nhiều series cùng khớp, tạo kết quả bị nhân bản hoặc gán metadata của một vùng cho vùng khác.

Trong `DEVOPS_ALERTING_STRATEGY`, phép nối nhãn cần giúp truy vấn cảnh báo giữ đúng phạm vi dịch vụ và tác động. Bài học này giải thích vector matching trong PromQL, cách dùng `on`, `ignoring`, `group_left` và `group_right`, cách kiểm tra tính duy nhất của phía metadata, cùng các cách giới hạn cardinality để cảnh báo dễ hiểu và vận hành ổn định.

## 1. Vì sao cần ghép time series?

Mỗi time series Prometheus được nhận diện bởi tên metric và toàn bộ tập label. Hai metric có thể cùng mô tả một dịch vụ nhưng mang các label khác nhau.

Ví dụ:

```text
http_requests_total{
  service="checkout",
  region="ap-southeast-1",
  pod="checkout-7f8d",
  outcome="bad"
}

service_metadata_info{
  service="checkout",
  region="ap-southeast-1",
  team="payments",
  tier="critical"
} 1
```

Metric request thay đổi theo pod và kết quả; metric metadata mô tả đội sở hữu và tier của service trong region. Khi muốn tính request rate theo pod rồi bổ sung `team` và `tier`, truy vấn phải ghép theo khóa chung `service` và `region`.

Các trường hợp thường cần vector matching:

- Bổ sung metadata owner hoặc tier vào metric vận hành.
- So sánh số lỗi với tổng request để tính error ratio.
- So sánh metric hiện tại với quota hoặc capacity theo dịch vụ/vùng.
- Lọc series theo trạng thái của một metric khác.
- Đối chiếu trạng thái ứng dụng với health check hoặc trạng thái dependency.

Nếu metric nguồn đã có đủ label cần thiết, hãy ưu tiên dùng trực tiếp các label đó. Chỉ ghép thêm metric khi dữ liệu thực sự nằm ở hai nguồn khác nhau.

## 2. Vector matching mặc định

Các toán tử số học và so sánh trong PromQL ghép series ở vế trái với series ở vế phải dựa trên tập label. Mặc định, phép ghép là one-to-one: mỗi series chỉ được ghép với tối đa một series tương ứng ở phía kia.

Ví dụ:

```promql
service:http_errors:rate5m
/
service:http_requests:rate5m
```

Nếu hai recording rules có cùng tập label `service` và `region`, Prometheus có thể ghép các series tương ứng theo các label đó. Nếu một bên còn `pod`, `instance` hoặc `route` mà bên kia không có, phép ghép mặc định có thể không tạo ra kết quả như mong đợi.

Để tránh phụ thuộc vào toàn bộ label, hãy chỉ rõ khóa ghép bằng `on(...)` hoặc chỉ rõ label cần bỏ qua bằng `ignoring(...)`.

### `on(...)`: chỉ định khóa ghép

`on(service, region)` yêu cầu hai phía được ghép khi giá trị của `service` và `region` trùng nhau:

```promql
http_requests_total
* on (service, region)
service_metadata_info
```

Các label khác không tham gia xác định cặp ghép. Vì vậy, `pod`, `instance`, `team` hoặc `tier` có thể khác nhau giữa hai phía mà không làm thay đổi khóa matching.

### `ignoring(...)`: bỏ qua một số label

`ignoring(pod, instance)` yêu cầu ghép theo các label còn lại, ngoại trừ `pod` và `instance`:

```promql
service:http_errors:rate5m
/
service:http_requests:rate5m
  ignoring (pod, instance)
```

Cách này hữu ích khi hai phía có cùng schema chính và chỉ khác một vài label kỹ thuật. Tuy nhiên, nếu sau này metric được thêm label mới, label đó có thể tham gia phép ghép và làm thay đổi kết quả. Với truy vấn cảnh báo cần hợp đồng rõ ràng, `on(...)` thường dễ review hơn vì khóa ghép được khai báo trực tiếp.

Không dùng `on(service)` nếu cùng một service có nhiều region và metric phía bên kia cũng có nhiều series theo region. Khóa quá rộng có thể tạo nhiều series khớp cho cùng service và dẫn tới lỗi cardinality. Hãy chọn đầy đủ các chiều xác định một đối tượng duy nhất, thường là `service` cùng `region` hoặc `cluster`.

## 3. Nhận biết one-to-one, many-to-one và one-to-many

Vector matching phụ thuộc vào số series có cùng khóa ghép ở mỗi phía:

| Kiểu ghép | Phía trái | Phía phải | Cách biểu diễn |
|---|---|---|---|
| One-to-one | Một series cho mỗi khóa | Một series cho mỗi khóa | Mặc định hoặc `on(...)` / `ignoring(...)` |
| Many-to-one | Nhiều series cho mỗi khóa | Một series cho mỗi khóa | `group_left` |
| One-to-many | Một series cho mỗi khóa | Nhiều series cho mỗi khóa | `group_right` |
| Many-to-many | Nhiều series ở cả hai phía | Nhiều series ở cả hai phía | Chỉ dùng được với set operators như `and`, `or`, `unless` |

Với toán tử số học và so sánh, PromQL yêu cầu one-to-one hoặc một phía duy nhất được khai báo bằng group modifier. Nếu cả hai phía đều có nhiều series cho cùng khóa, phép ghép thường thất bại với lỗi many-to-many matching. Không nên cố sửa lỗi bằng cách thêm `group_left` một cách máy móc; trước tiên phải xác định phía nào thực sự cần là phía nhiều và phía nào phải duy nhất.

Set operators `and`, `or` và `unless` có ngữ nghĩa matching many-to-many để kiểm tra sự tồn tại hoặc kết hợp tập series. Chúng không thực hiện phép nhân chéo để tính toán giá trị số và không dùng `group_left`/`group_right`.

## 4. Dùng `group_left` để bổ sung metadata

Giả sử request metric có nhiều series theo `route_group`, còn `service_metadata_info` có một series cho mỗi cặp `service` và `region`. Muốn giữ từng route nhưng bổ sung `team` và `tier`, đây là quan hệ many-to-one: nhiều route ở bên trái khớp một metadata series ở bên phải.

```promql
sum by (service, region, route_group) (
  rate(http_requests_total{environment="production"}[5m])
)
* on (service, region) group_left (team, tier)
max by (service, region, team, tier) (
  service_metadata_info
)
```

Trong ví dụ:

1. Vế trái tạo một series cho mỗi `service`, `region` và `route_group`.
2. Vế phải chuẩn hóa metadata và loại các label kỹ thuật như `instance` hoặc `exporter`.
3. `on(service, region)` xác định khóa ghép.
4. `group_left(team, tier)` cho phép nhiều series bên trái khớp một series bên phải và đưa `team`, `tier` từ phía phải vào kết quả.
5. `service_metadata_info` có giá trị mẫu bằng 1, nên phép nhân giữ nguyên giá trị request rate trong khi bổ sung label metadata.

`group_left` không có nghĩa là cho phép nhiều series ở cả hai phía. Phía phải vẫn phải có tối đa một series cho mỗi cặp khóa `service`/`region`. `max by` chỉ loại các bản sao có cùng bộ label được giữ lại; nó không giải quyết được metadata mâu thuẫn như hai `team` khác nhau cho cùng một service và region.

Danh sách `(team, tier)` là các label lấy thêm từ phía phải. Không đưa label có cardinality cao như `pod`, `request_id` hoặc `user_id` vào metadata chỉ để làm giàu kết quả.

## 5. Dùng `group_right` khi phía phải có nhiều series

`group_right` dùng cho quan hệ one-to-many: phía trái có một series duy nhất cho mỗi khóa, phía phải có nhiều series. Ví dụ, một quota cấp dịch vụ được so sánh với mức sử dụng theo từng route:

```promql
service_quota_limit
  * on (service, region) group_right (route_group)
service_route_capacity_usage
```

Ví dụ này giả định `service_quota_limit` chỉ có một series cho mỗi `service`/`region`, trong khi `service_route_capacity_usage` có nhiều series theo `route_group`. `group_right(route_group)` giữ các series ở phía phải và lấy thêm label `route_group` từ phía trái nếu label đó có mặt; trong thực tế label được lấy thêm phải tồn tại trên phía one-side (ở đây là phía trái), vì vậy ví dụ trên chỉ phù hợp nếu quota metric có `route_group` metadata tương ứng. Nếu quota thật sự chỉ có service/region và không có route_group, bỏ danh sách label bổ sung:

```promql
service_quota_limit
  * on (service, region) group_right
service_route_capacity_usage
```

Trong nhiều trường hợp, `group_right` ít gặp hơn `group_left` vì metadata thường được bổ sung vào metric chi tiết ở phía trái. Dù dùng hướng nào, hãy xác định rõ phía one-side và kiểm tra tính duy nhất trước khi triển khai.

## 6. Kiểm tra tính duy nhất của metric metadata

Trước khi join, hãy xác minh phía metadata chỉ có một series cho mỗi khóa. Nếu metric có nhiều replica exporter nhưng cùng metadata, có thể chuẩn hóa bằng `max by`:

```promql
max by (service, region, team, tier) (
  service_metadata_info
)
```

Sau đó kiểm tra một khóa `service`/`region` có xuất hiện với nhiều bộ `team`/`tier` hay không:

```promql
count by (service, region) (
  max by (service, region, team, tier) (
    service_metadata_info
  )
) > 1
```

Nếu truy vấn trả về series, cùng một `service`/`region` đang có nhiều bản metadata khác nhau. Hãy sửa nguồn metadata hoặc quy tắc đồng bộ trước khi join. Không dùng `topk(1, ...)` để tùy tiện chọn một owner vì kết quả có thể thay đổi theo giá trị mẫu và che giấu xung đột.

Nếu muốn phát hiện bản sao metadata thô theo khóa, có thể kiểm tra:

```promql
count by (service, region) (
  service_metadata_info
) > 1
```

Truy vấn này cũng có thể đếm nhiều replica exporter hợp lệ. Vì vậy, hãy phân biệt bản sao có cùng metadata với xung đột giá trị. Chuẩn hóa bằng `max by(service, region, team, tier)` sẽ gộp bản sao giống nhau; truy vấn đếm sau chuẩn hóa mới giúp phát hiện nhiều bộ metadata khác nhau cho cùng khóa.

## 7. Tránh ghép theo khóa quá rộng hoặc quá hẹp

Khóa ghép phải xác định đúng đối tượng logic:

- Quá rộng: chỉ dùng `on(service)` trong khi service có nhiều region sẽ khiến các series của nhiều vùng cạnh tranh khớp với nhau.
- Quá hẹp: dùng `on(service, region, pod)` khi metadata không có `pod` sẽ không tìm được cặp tương ứng.
- Không nhất quán: một metric dùng `region="sg"`, metric khác dùng `region="ap-southeast-1"` làm mất kết quả matching.
- Thiếu label: series không có `region` không thể ghép đúng với metadata yêu cầu region cụ thể.

Hãy chuẩn hóa tên và giá trị label ở instrumentation hoặc lớp ingest. Tránh dùng nhiều biểu thức `label_replace` trong từng alert để bù cho schema không thống nhất; cách đó làm truy vấn khó đọc và có thể che giấu vấn đề nguồn dữ liệu.

Khi ghép theo nhiều chiều, kiểm tra số lượng series ở mỗi phía:

```promql
count by (service, region) (
  sum by (service, region, route_group) (
    rate(http_requests_total[5m])
  )
)
```

Truy vấn trên cho biết có bao nhiêu route group trong mỗi service/region. Đối chiếu với số metadata series theo cùng khóa để xác nhận quan hệ many-to-one thực sự đúng như dự kiến.

## 8. Phân biệt join với set operators

Không phải lúc nào cũng cần phép nhân hoặc chia để ghép metric. Nếu chỉ cần giữ series bên trái khi khóa tương ứng tồn tại ở bên phải, dùng `and`:

```promql
service:http_error_ratio:rate5m
and on (service, region)
service:traffic:rate5m > 1
```

Biểu thức này giữ các series error ratio có cặp traffic cùng `service`/`region` vượt 1 request/giây. Nó không nhân giá trị error ratio với traffic.

`unless` giữ các series bên trái không có cặp tương ứng bên phải. Ví dụ tìm service metadata chưa có heartbeat:

```promql
service_metadata_info
unless on (service, region)
service_telemetry_heartbeat
```

`or` kết hợp tập series từ hai phía; nếu cùng khóa có ở cả hai, kết quả giữ series theo quy tắc của set operator. Set operators hữu ích cho kiểm tra sự tồn tại và phát hiện thiếu dữ liệu, nhưng không thay thế phép tính số học khi cần tạo ratio hoặc chênh lệch.

## 9. Nhận diện nguy cơ cardinality tăng

Cardinality tăng khi số tổ hợp label hoặc số series đầu ra tăng. Một join có thể làm số alert instance tăng mạnh nếu giữ các chiều không cần thiết hoặc nếu phía metadata không duy nhất.

Ví dụ, nếu request metric có 20 service, 5 region và 30 route group, kết quả có thể có tới 3.000 series. Thêm `pod` với 10 replica mỗi route có thể tăng lên 30.000. Nếu metadata còn có nhiều phiên bản hoặc label không ổn định, số series và cảnh báo có thể tiếp tục tăng.

Các nguyên tắc kiểm soát:

- Tổng hợp metric trước khi join nếu không cần giữ từng pod hoặc instance.
- Chỉ giữ label cần cho owner, phạm vi tác động hoặc hành động.
- Chuẩn hóa route thành template hoặc `route_group` có tập giá trị hữu hạn.
- Không join thêm user ID, request ID, session ID hoặc URL động.
- Xác minh phía one-side là duy nhất trên khóa ghép.
- Dùng recording rules cho phép tổng hợp lặp lại và có tên thể hiện rõ ý nghĩa.
- Theo dõi số series đầu ra và số alert instance sau khi thêm chiều mới.

Không nên giảm cardinality bằng cách xóa `region` hoặc `service` nếu đó là chiều cần thiết để xác định tác động và owner. Hãy giảm các label kỹ thuật hoặc định danh không giới hạn trước.

## 10. Ví dụ hoàn chỉnh: join metadata cho cảnh báo lỗi theo route

Giả sử metric request có label `service`, `region`, `route_group`, `outcome` và `environment`. Metadata metric có `service`, `region`, `team`, `tier` và giá trị mẫu bằng 1. Mục tiêu là tính error ratio theo route rồi thêm owner/tier để định tuyến.

Recording rule tính request rate theo route:

```yaml
groups:
  - name: service-route-recording
    rules:
      - record: service_region_route:requests:rate5m
        expr: |
          sum by (service, region, route_group) (
            rate(http_requests_total{
              environment="production",
              outcome=~"good|bad"
            }[5m])
          )

      - record: service_region_route:errors:rate5m
        expr: |
          sum by (service, region, route_group) (
            rate(http_requests_total{
              environment="production",
              outcome="bad"
            }[5m])
          )

      - record: service_region_route:error_ratio:rate5m
        expr: |
          service_region_route:errors:rate5m
          /
          clamp_min(service_region_route:requests:rate5m, 0.000001)
```

Sau đó join metadata:

```promql
service_region_route:error_ratio:rate5m
* on (service, region) group_left (team, tier)
max by (service, region, team, tier) (
  service_metadata_info
)
```

Và tạo alert:

```yaml
groups:
  - name: service-route-alerts
    rules:
      - alert: ServiceRouteErrorRatioHigh
        expr: |
          (
            service_region_route:error_ratio:rate5m
            * on (service, region) group_left (team, tier)
            max by (service, region, team, tier) (
              service_metadata_info
            )
          ) > 0.02
          and on (service, region, route_group)
          service_region_route:requests:rate5m > 1
        for: 5m
        labels:
          severity: warning
          impact_scope: route_group
        annotations:
          summary: "Error ratio cao tại {{ $labels.service }} / {{ $labels.region }}"
          description: "Route group {{ $labels.route_group }} có tỷ lệ lỗi vượt 2%; owner {{ $labels.team }} cần kiểm tra."
          runbook: "/runbooks/service/route-error-ratio"
```

Các ngưỡng 2%, 1 request/giây và 5 phút chỉ là ví dụ. Hãy xác nhận SLI có cùng định nghĩa với outcome labels, điều kiện traffic phù hợp và metadata duy nhất. Nếu metadata bị thiếu, phép nhân không tạo series kết quả; cần có cảnh báo riêng để phát hiện service/region chưa được khai báo owner thay vì âm thầm bỏ qua.

Alert trên giữ `service`, `region`, `route_group`, `team` và `tier` để dashboard hoặc Alertmanager có thể sử dụng. Nếu chỉ cần định tuyến theo team và cảnh báo cấp service/region, hãy tổng hợp route trước khi join để giảm số alert instance.

## 11. Các lỗi thường gặp khi dùng vector matching

- **Many-to-many matching not allowed:** cả hai phía có nhiều series cho một khóa. Kiểm tra khóa, tổng hợp phía metadata hoặc sửa dữ liệu nguồn.
- **Không có kết quả:** label ghép không đồng nhất, thiếu label hoặc khóa `on(...)` quá hẹp.
- **Ghép nhầm vùng:** khóa chỉ có `service` trong hệ thống multi-region. Bổ sung `region` hoặc chiều xác định đối tượng.
- **Nhân số lượng alert:** join giữ `pod`, `instance` hoặc route không cần thiết. Tổng hợp trước và chỉ giữ chiều có ý nghĩa.
- **Metadata không nhất quán:** cùng service/region có nhiều team hoặc tier. Sửa nguồn dữ liệu thay vì chọn ngẫu nhiên một series.
- **Dùng `group_left` để che lỗi:** group modifier chỉ mô tả quan hệ many-to-one; nó không hợp thức hóa dữ liệu trùng ở phía phải.
- **Dùng set operator cho phép tính số:** `and`, `or`, `unless` kiểm tra tập series, không thực hiện phép chia hoặc phép nhân giá trị.
- **Không kiểm tra label đầu ra:** phép tính đúng nhưng thiếu `team`, `region` hoặc `service` có thể làm routing và grouping sai.

## 12. Kiểm thử trước khi đưa truy vấn vào vận hành

Hãy kiểm tra các trường hợp:

1. Mỗi service/region có đúng một bộ metadata: join tạo đủ series và thêm đúng label.
2. Metadata có nhiều replica nhưng giá trị giống nhau: bước chuẩn hóa gộp bản sao đúng cách.
3. Metadata có hai team hoặc tier khác nhau cho cùng khóa: truy vấn uniqueness phát hiện xung đột.
4. Một service có nhiều route group: `group_left` giữ từng route nhưng không nhân chéo.
5. Một service có nhiều region: khóa ghép giữ đúng metadata của từng vùng.
6. Một series thiếu region hoặc team: xác nhận kết quả thiếu được phát hiện và xử lý theo chính sách.
7. Thêm label mới vào metric nguồn: kiểm tra `on` và `ignoring` vẫn cho kết quả như hợp đồng.
8. Tăng số route hoặc replica: đo cardinality và số alert instance đầu ra.
9. Alertmanager nhận alert: kiểm tra label team, service, region và route_group được giữ đúng cho routing/grouping.

Dùng Prometheus expression browser để kiểm tra từng vế, sau đó kiểm tra biểu thức join và tập label đầu ra. Có thể dùng `promtool check rules` và `promtool test rules` để xác minh rule cùng các tình huống metadata duy nhất, trùng lặp, thiếu dữ liệu và nhiều vùng. Hãy kiểm tra cả giá trị lẫn số series; một biểu thức không báo lỗi cú pháp vẫn có thể tạo kết quả sai về ngữ nghĩa.

## 13. Danh sách kiểm tra khi thiết kế phép nối

Trước khi phát hành một truy vấn có vector matching, hãy xác nhận:

- Hai metric thực sự cần join hay có thể chuẩn hóa label ngay từ nguồn?
- Khóa ghép có đủ chiều để xác định đúng một đối tượng logic không?
- Quan hệ là one-to-one, many-to-one hay one-to-many?
- Phía one-side có duy nhất trên khóa ghép không?
- `on` hoặc `ignoring` có được chọn có chủ đích không?
- `group_left` hoặc `group_right` có đúng hướng và chỉ lấy các label cần thiết không?
- Metadata replica giống nhau đã được chuẩn hóa; metadata mâu thuẫn đã được phát hiện chưa?
- Cardinality và số alert instance có nằm trong giới hạn vận hành không?
- Label đầu ra có đủ service, region, team và phạm vi tác động cho routing không?
- Các trường hợp thiếu label, nhiều region, nhiều route và dữ liệu xung đột đã được kiểm thử chưa?

Vector matching là cách kết hợp các góc nhìn telemetry để tạo truy vấn có ngữ cảnh. Khi khóa ghép được chọn đúng, phía one-side được kiểm tra tính duy nhất và chỉ giữ những label cần thiết, truy vấn sẽ bổ sung được metadata mà không nhân bản dữ liệu hoặc tạo hàng loạt cảnh báo khó kiểm soát.
