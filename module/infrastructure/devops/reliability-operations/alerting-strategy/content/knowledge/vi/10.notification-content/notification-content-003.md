# Cung cấp giá trị hiện tại, điều kiện và cửa sổ đánh giá

Một thông báo cảnh báo cần giúp người nhận trả lời nhanh ba câu hỏi: **giá trị nào đang bất thường**, **điều kiện nào khiến cảnh báo được kích hoạt**, và **giá trị đó được tính trên khoảng thời gian nào**. Nếu chỉ ghi “CPU cao” hoặc “tỷ lệ lỗi vượt ngưỡng”, người trực vẫn phải mở dashboard, tìm đúng truy vấn và tự suy luận xem cảnh báo có đáng xử lý ngay hay không.

Trong `DEVOPS_ALERTING_STRATEGY`, nội dung thông báo phải biến tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng thành thông tin có thể hành động. Bài học này hướng dẫn cách trình bày giá trị quan sát, đơn vị, ngưỡng, toán tử so sánh, cửa sổ truy vấn, thời gian xác nhận, độ mới của dữ liệu và ngữ cảnh khi nhiều alert được gom nhóm. Mục tiêu là để người trực hiểu cảnh báo mà không phải đoán cách rule hoạt động.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Thiết kế một thông báo thể hiện rõ giá trị hiện tại, ngưỡng, toán tử và đơn vị đo.
- Phân biệt cửa sổ dữ liệu trong biểu thức với thời gian `for` dùng để xác nhận điều kiện.
- Trình bày đúng cửa sổ SLI/SLO, burn rate và mức tiêu thụ error budget.
- Viết summary và description ngắn gọn, có ngữ cảnh dịch vụ, phạm vi ảnh hưởng và hành động tiếp theo.
- Hiển thị timestamp và độ mới của dữ liệu để người nhận nhận ra số đo cũ hoặc thiếu dữ liệu.
- Thiết kế nội dung phù hợp cho một alert riêng lẻ và một notification chứa nhiều alert đã grouping.
- Kiểm thử template để tránh thông báo thiếu giá trị, sai đơn vị hoặc gây hiểu nhầm về thời gian đánh giá.

## 1. Ba câu hỏi cốt lõi của một thông báo

### Giá trị hiện tại là bao nhiêu?

Giá trị hiện tại là kết quả mà biểu thức cảnh báo đang quan sát tại thời điểm đánh giá. Tùy loại rule, giá trị có thể là:

- Tỷ lệ lỗi hiện tại, ví dụ `0.083` tương ứng 8,3% nếu biểu thức trả về tỷ lệ dạng số thập phân.
- Độ trễ, ví dụ `1.24` giây.
- Số lượng, ví dụ 420 message đang chờ.
- Tuổi công việc cũ nhất, ví dụ 780 giây.
- Burn rate, ví dụ `14.4x` so với tốc độ tiêu thụ error budget cho phép.
- Phần trăm error budget đã tiêu thụ, ví dụ 32% trong cửa sổ SLO hiện tại.

Thông báo phải ghi đơn vị và cách biểu diễn. Số `0.08` không có đơn vị có thể là tỷ lệ 8%, 0,08 giây hoặc một giá trị chuẩn hóa khác. Nếu biểu thức trả về tỷ lệ từ 0 đến 1, hãy ghi rõ đó là ratio và giải thích ví dụ `0.08 = 8%`; nếu template đã chuyển sang phần trăm, đừng nhân hoặc định dạng lần nữa.

### Điều kiện nào kích hoạt cảnh báo?

Người nhận cần biết giá trị đang được so sánh với điều kiện nào. Một điều kiện đầy đủ gồm:

- Metric hoặc SLI được đo.
- Toán tử: lớn hơn (`>`), lớn hơn hoặc bằng (`>=`), nhỏ hơn (`<`) hoặc điều kiện logic khác.
- Ngưỡng và đơn vị.
- Bộ lọc hoặc phạm vi áp dụng, ví dụ service, region, operation và environment.
- Điều kiện kết hợp nếu rule dùng nhiều biểu thức.

Ví dụ: “Tỷ lệ request 5xx của `checkout` là 8,3%, vượt ngưỡng 5%”. Câu này cho biết metric, giá trị, ngưỡng và chiều so sánh. Câu “Checkout lỗi cao” không cho biết mức độ vi phạm.

### Cửa sổ đánh giá là bao lâu?

Nhiều metric là kết quả tổng hợp trên một khoảng dữ liệu. Một tỷ lệ lỗi có thể được tính trên 5 phút gần nhất; p95 latency có thể được tính trên 10 phút; burn rate có thể so sánh cửa sổ một giờ và năm phút. Cần nêu cửa sổ mà giá trị đang hiển thị đại diện.

Đừng nhầm **cửa sổ truy vấn** với **thời gian xác nhận**:

- Cửa sổ truy vấn, ví dụ `[5m]`, xác định dữ liệu được dùng để tính metric hoặc SLI.
- `for: 3m` yêu cầu điều kiện tiếp tục đúng đủ thời gian trước khi alert chuyển sang firing.
- `keep_firing_for: 5m` có thể giữ trạng thái firing sau khi biểu thức hết đúng, tùy công cụ và phiên bản.
- Chu kỳ evaluation xác định tần suất rule được đánh giá.
- `group_wait`, `group_interval` và `repeat_interval` điều khiển thời điểm gửi hoặc nhắc lại notification ở Alertmanager.

Thông báo tốt ghi riêng những khoảng thời gian này khi chúng có ý nghĩa. Ví dụ: “Tỷ lệ lỗi 8,3% trên 5 phút gần nhất; điều kiện vượt 5% đã duy trì 3 phút”. Người nhận hiểu cả dữ liệu đầu vào lẫn lý do alert đã firing.

## 2. Cấu trúc nội dung khuyến nghị

Một thông báo page nên ưu tiên thông tin giúp xác định mức độ ảnh hưởng và hành động. Có thể dùng cấu trúc sau:

| Thành phần | Nội dung | Ví dụ |
|---|---|---|
| Trạng thái và tên | Alert đang firing hay resolved, tên dễ hiểu | `[FIRING] CheckoutHighErrorRatio` |
| Dịch vụ và môi trường | Dịch vụ, môi trường, vùng hoặc operation | `checkout / production / ap-southeast-1` |
| Giá trị quan sát | Số đo hiện tại, đơn vị và cách định dạng | `8,3%` |
| Điều kiện | Toán tử, ngưỡng và đơn vị | `> 5%` |
| Cửa sổ dữ liệu | Khoảng dùng để tính giá trị | `5 phút gần nhất` |
| Thời gian xác nhận | Thời gian điều kiện đã liên tục đúng | `for 3 phút` |
| Ảnh hưởng | Người dùng hoặc hành trình bị tác động | `Checkout có request 5xx tăng` |
| Hành động | Việc đầu tiên cần làm | `Kiểm tra dashboard và runbook checkout` |
| Liên kết | Dashboard, runbook, truy vấn hoặc incident | Link tới nguồn chẩn đoán |

Không phải alert nào cũng cần tất cả các trường. Một cảnh báo nội bộ ít ưu tiên có thể chỉ cần metric, ngưỡng, cửa sổ và owner. Một page ảnh hưởng người dùng cần thêm phạm vi tác động, hành động và đường dẫn hỗ trợ. Hãy đặt thông tin quan trọng nhất ở đầu nội dung để người nhận không phải đọc qua phần dài mới biết vì sao được gọi.

### Summary và description

- **Summary:** một câu ngắn mô tả triệu chứng, dịch vụ và mức vi phạm.
- **Description:** giải thích giá trị, điều kiện, cửa sổ, phạm vi và hành động tiếp theo.
- **Labels:** dữ liệu ổn định phục vụ định tuyến, grouping, lọc và nhận diện alert.
- **Annotations:** nội dung mô tả hoặc giá trị động dùng để hiển thị cho người nhận.

Ví dụ:

```text
Summary:
Checkout error ratio is 8.3%, above the 5% threshold.

Description:
The 5xx ratio for checkout production is 0.083 over the last 5 minutes
(8.3%; threshold > 5%). The condition has remained true for 3 minutes.
Check the checkout SLI dashboard, inspect payment dependency errors,
and follow the checkout runbook.
```

Summary không nên chứa nhiều số liệu hoặc một đoạn điều tra dài. Description có thể có chi tiết, nhưng vẫn cần ngắn và trực tiếp.

## 3. Trình bày giá trị, ngưỡng và đơn vị chính xác

### Đơn vị phải đi cùng con số

Các nhóm đơn vị thường gặp:

| Loại tín hiệu | Đơn vị nên hiển thị | Ví dụ |
|---|---|---|
| Tỷ lệ | `%` hoặc `ratio` và chú giải rõ | `8,3%` |
| Độ trễ | `ms` hoặc `s` | `1.240 ms` |
| Dung lượng | `MiB`, `GiB`, `bytes` hoặc đơn vị đã thống nhất | `7,2 GiB` |
| Tốc độ | request/s, event/s, bytes/s | `1.250 request/s` |
| Số lượng | request, connection, job, message | `420 message` |
| Thời lượng | giây, phút, giờ | `13 phút` |
| Burn rate | lần (`x`) so với budget rate | `14,4x` |
| Error budget | `%` ngân sách hoặc số sự kiện được phép | `32% budget đã tiêu thụ` |

Chú ý sự khác nhau giữa MB và MiB, GB và GiB, milliseconds và seconds. Nếu dashboard dùng đơn vị khác với notification, hãy ghi rõ hoặc thống nhất cách chuyển đổi. Không làm tròn quá mức khiến người nhận không thể biết ngưỡng đã bị vượt bao xa.

### Hiển thị giá trị và ngưỡng cùng định dạng

Nếu giá trị hiện tại được hiển thị là `8,3%`, ngưỡng cũng nên là `5%`, không nên ghi `0.05` mà không giải thích. Với latency, hiển thị `1,24 s` và `800 ms` có thể gây khó so sánh; nên chuẩn hóa cùng một đơn vị trong cùng thông báo.

Ghi rõ chiều điều kiện:

- `8,3% > 5%`: tỷ lệ lỗi cao hơn ngưỡng.
- `p95 = 1,24 s > 800 ms`: độ trễ vượt ngưỡng.
- `queue age = 13 phút > 10 phút`: công việc cũ nhất chờ quá lâu.
- `free disk = 8% < 10%`: dung lượng trống thấp hơn ngưỡng.

Với điều kiện kết hợp, diễn giải cả các thành phần nếu chúng giúp người nhận hiểu vì sao alert firing. Ví dụ: “Burn rate trên cửa sổ 1 giờ và 5 phút đều vượt 14,4x”. Không chỉ ghi một giá trị nếu alert thực tế dùng nhiều cửa sổ.

### Độ chính xác và làm tròn

Chọn số chữ số thập phân theo độ chính xác có ý nghĩa của metric. Tỷ lệ có thể cần một hoặc hai chữ số thập phân; latency thường dùng ms nguyên hoặc giây với hai chữ số; số lượng thường không cần phần thập phân. Tránh hiển thị 12 chữ số nếu dữ liệu chỉ đáng tin tới một chữ số.

Giữ giá trị thô trong dashboard hoặc truy vấn có thể mở từ notification. Nếu làm tròn, hãy đảm bảo con số hiển thị không che giấu việc giá trị nằm ngay trên hay dưới ngưỡng. Có thể hiển thị thêm khoảng cách so với ngưỡng, ví dụ `8,3% (cao hơn ngưỡng 3,3 điểm phần trăm)`.

## 4. Cửa sổ truy vấn, cửa sổ SLO và thời gian `for`

### Ba loại thời gian thường bị nhầm

| Khoảng thời gian | Vai trò | Ví dụ |
|---|---|---|
| Range/query window | Dữ liệu được dùng để tính giá trị hiện tại | `rate(...[5m])` dùng 5 phút gần nhất |
| SLO window | Kỳ tích lũy để tính SLI và error budget | Cửa sổ trượt 30 ngày |
| Pending duration (`for`) | Điều kiện phải duy trì bao lâu trước khi firing | `for: 3m` |

Một alert burn rate có thể sử dụng nhiều range window và so sánh với một SLO window dài hơn. Ví dụ, burn rate 14,4x phải đúng trên cả một giờ và năm phút. Notification cần nêu cả hai cửa sổ để người nhận biết điều kiện kết hợp.

### Ví dụ thông báo theo nhiều cửa sổ

```text
SLO: checkout availability, target 99.9%, rolling window 30 days
Observed burn rate: 14.4x
Long window: 1 hour, bad-event ratio 1.44%
Short window: 5 minutes, bad-event ratio 2.10%
Rule confirmation: both windows above 14.4x for 2 minutes
Impact: checkout failures are affecting production transactions
Action: page Commerce On-call; inspect checkout SLI dashboard and runbook
```

Trong ví dụ, cửa sổ 30 ngày là kỳ SLO; một giờ và năm phút là hai cửa sổ tính burn rate; hai phút là thời gian xác nhận rule. Không gọi cả bốn khoảng này chung chung là “thời gian cảnh báo”.

### Nêu rõ thời điểm và múi giờ

Thông báo có thể được chuyển tiếp, đọc lại hoặc lưu vào incident timeline. Hãy sử dụng timestamp có múi giờ hoặc UTC rõ ràng. Nếu hiển thị “cách đây 5 phút”, cần có timestamp gốc để người đọc ở múi giờ khác vẫn xác định được thời điểm.

Với dữ liệu tổng hợp, hãy phân biệt:

- Thời điểm notification được gửi.
- Thời điểm metric được quan sát gần nhất.
- Khoảng dữ liệu dùng để tính giá trị.
- Thời điểm alert bắt đầu firing.
- Thời điểm dữ liệu được ingest vào hệ thống giám sát.

Những thời điểm này có thể khác nhau do scrape interval, evaluation interval, ingest delay, group wait và retry của notification receiver.

## 5. Hiển thị giá trị trong Prometheus alert rule

Prometheus cho phép dùng template trong annotation của alert rule. Các biến thường dùng gồm `$labels` cho nhãn của alert instance và `$value` cho giá trị của biểu thức tại thời điểm đánh giá.

Ví dụ, biểu thức trả về tỷ lệ lỗi dạng ratio từ 0 đến 1:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum(rate(http_requests_total{service="checkout", code=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.05
        for: 3m
        labels:
          severity: page
          service: checkout
          team: commerce
        annotations:
          summary: "Checkout error ratio is above 5%"
          description: >-
            Current error ratio is {{ printf "%.4f" $value }} (ratio, 0.05 = 5%),
            above 0.05 over the last 5 minutes. The condition has remained
            active for at least 3 minutes. Check the checkout SLI dashboard
            and follow the checkout runbook.
```

Trong ví dụ, `$value` là kết quả biểu thức đang thỏa điều kiện. Vì biểu thức trả về ratio, annotation ghi rõ `0.05 = 5%` để tránh nhầm với phần trăm đã nhân 100. Nếu muốn hiển thị phần trăm, có thể tạo một biểu thức hoặc recording rule trả về phần trăm và định dạng theo đúng quy ước; không được nhân đôi giá trị.

### Giá trị ngưỡng trong annotation

Ngưỡng thường được ghi tĩnh trong annotation để người nhận so sánh. Nếu rule có nhiều ngưỡng theo môi trường hoặc label, hãy đảm bảo nội dung hiển thị tương ứng với điều kiện thực tế. Không viết một con số cố định trong description rồi thay đổi ngưỡng ở `expr` mà quên cập nhật annotation.

Một cách giảm sai lệch là quản lý ngưỡng và nội dung cùng một nơi trong hệ thống sinh rule, hoặc dùng recording rule và convention có kiểm thử. Prometheus alert template không tự động trích ngược mọi hằng số từ biểu thức để đưa vào annotation.

### Nêu điều kiện kết hợp

Nếu biểu thức có nhiều điều kiện, description cần tóm tắt logic `AND` hoặc `OR`. Ví dụ:

```text
The alert fires when both conditions are true:
- 5-minute error ratio > 5%
- request rate > 20 requests/second
The condition must remain true for 3 minutes.
```

Nếu rule dùng `OR`, không mô tả như thể cả hai điều kiện đều phải đúng. Với các điều kiện phức tạp, tạo annotation riêng hoặc dùng alert name/label mô tả rõ nhánh kích hoạt.

## 6. Nội dung cho notification đã grouping

### Một notification có thể chứa nhiều alert instance

Alertmanager có thể gom nhiều alert vào một notification. Khi đó, `.CommonLabels` và `.CommonAnnotations` chỉ chứa các giá trị chung cho cả nhóm. Nếu một nhóm chứa nhiều region hoặc operation, không được lấy một giá trị chung rồi diễn giải như thể nó áp dụng cho tất cả.

Ví dụ, một notification có thể chứa ba alert instance:

| Service | Region | Current value | Threshold | Status |
|---|---|---:|---:|---|
| checkout | ap-southeast-1 | 8,3% | 5% | firing |
| checkout | ap-northeast-1 | 6,1% | 5% | firing |
| checkout | eu-west-1 | 2,0% | 5% | resolved |

Nếu chỉ hiển thị “checkout error ratio = 8,3%”, người nhận có thể hiểu nhầm rằng mọi vùng đều có cùng giá trị. Với nhóm có nhiều instance, hãy liệt kê từng alert hoặc hiển thị giá trị tổng hợp được tính bằng phép đo hợp lệ và ghi rõ cách tổng hợp.

### Ví dụ template Alertmanager

Alertmanager notification template nhận dữ liệu nhóm, bao gồm `.Status`, `.GroupLabels`, `.CommonLabels`, `.CommonAnnotations` và `.Alerts`. Có thể duyệt từng alert để giữ đúng ngữ cảnh từng instance:

```gotemplate
{{ define "notification.title" }}
[{{ .Status }}] {{ .CommonLabels.alertname }} / {{ .CommonLabels.service }}
{{ end }}

{{ define "notification.body" }}
Group:
{{ range $name, $value := .GroupLabels }}
- {{ $name }}: {{ $value }}
{{ end }}

Alerts:
{{ range .Alerts }}
- Status: {{ .Status }}
  Service: {{ .Labels.service }}
  Region: {{ .Labels.region }}
  Summary: {{ .Annotations.summary }}
  Details: {{ .Annotations.description }}
  Started: {{ .StartsAt }}
  Ends: {{ .EndsAt }}
  Source: {{ .GeneratorURL }}
{{ end }}
{{ end }}
```

Template thực tế cần được đặt trong cấu hình template và receiver phù hợp với phiên bản Alertmanager. Kiểm tra cấu trúc dữ liệu khi nhóm có alert firing và resolved cùng lúc. Nếu một trường label hoặc annotation không tồn tại, nội dung có thể rỗng; template nên có giá trị thay thế hoặc convention bắt buộc để tránh thông báo khó hiểu.

### Khi nào nên tổng hợp?

Chỉ tổng hợp giá trị khi phép tính có ý nghĩa. Ví dụ, tỷ lệ lỗi tổng thể phải được tính bằng tổng số request lỗi chia tổng số request, không phải trung bình đơn giản các tỷ lệ từng region nếu traffic giữa các vùng khác nhau. Nếu không có phép tổng hợp hợp lệ, liệt kê các giá trị theo instance và cung cấp dashboard để xem chi tiết.

## 7. Cung cấp dữ liệu đủ mới và xử lý no-data

### Giá trị hiện tại có thể đã cũ

Một thông báo có số đo nhưng không có timestamp hoặc freshness có thể gây hiểu nhầm. Ví dụ, notification được gửi lúc 10:05 nhưng giá trị metric cuối cùng được thu thập lúc 09:52. Người trực có thể cho rằng tình trạng vẫn đang diễn ra dù dữ liệu đã cũ.

Nên cung cấp:

- Thời điểm sample hoặc sự kiện mới nhất.
- Độ trễ dữ liệu nếu pipeline có thể tính được.
- Trạng thái scrape/collector hoặc probe.
- Cửa sổ dữ liệu được dùng để tính giá trị.
- Hướng dẫn khi dữ liệu không đủ để kết luận.

Đừng tự gán thời điểm notification làm thời điểm đo. Nếu không có timestamp chính xác trong rule template, hãy liên kết tới dashboard hoặc query hiển thị thời điểm sample và ghi rõ rằng thời gian trong notification là thời gian đánh giá/gửi.

### No-data không phải là zero

Các trạng thái sau cần được phân biệt:

| Trạng thái dữ liệu | Ý nghĩa | Cách trình bày |
|---|---|---|
| Giá trị bằng 0 | Có dữ liệu và phép đo cho kết quả 0 | Hiển thị `0` cùng đơn vị |
| Không có request hợp lệ | Mẫu số request bằng 0 | Hiển thị `không có mẫu` hoặc `không đủ traffic` |
| Không có series | Metric không được phát hoặc bị mất | Hiển thị `không có dữ liệu`, kèm cảnh báo telemetry nếu cần |
| Scrape thất bại | Collector không lấy được metric | Nêu lỗi thu thập; chưa kết luận dịch vụ chắc chắn hỏng |
| Dữ liệu stale | Giá trị cuối cùng đã quá cũ | Hiển thị timestamp và cảnh báo freshness |
| Query lỗi | Biểu thức không đánh giá được | Ghi rõ lỗi evaluation hoặc link tới rule status |

Không dùng `0` làm giá trị thay thế cho no-data trừ khi điều đó đúng về mặt nghiệp vụ và được định nghĩa rõ. Ví dụ, không có request không đồng nghĩa tỷ lệ lỗi bằng 0%; tỷ lệ khi mẫu số bằng 0 là không xác định.

## 8. Thông báo theo từng loại cảnh báo

### Tỷ lệ lỗi

```text
[FIRING] CheckoutHighErrorRatio
Current: 8.3% (last 5 minutes)
Condition: error ratio > 5%
Persistence: true for 3 minutes
Scope: production / ap-southeast-1 / place-order
Impact: valid checkout requests are failing
Action: inspect checkout SLI dashboard and payment dependency errors
Runbook: checkout error-rate response
```

### Độ trễ

```text
[FIRING] CatalogLatencyHigh
Current: p95 = 1.24 s
Condition: p95 > 800 ms
Window: last 10 minutes
Persistence: true for 5 minutes
Scope: catalog API / production
Action: inspect trace spans and dependency latency
```

### Burn rate theo SLO

```text
[FIRING] CheckoutSLOBudgetFastBurn
SLO: 99.9% successful valid checkout events / rolling 30 days
Current burn rate: 14.4x
Condition: burn rate > 14.4x in both 1-hour and 5-minute windows
Budget impact: approximately 2% of the 30-day error budget per hour
Persistence: both conditions true for 2 minutes
Action: page Commerce On-call and follow the checkout SLO runbook
```

### Queue age

```text
[FIRING] OrderQueueTooOld
Current oldest message age: 13 minutes
Condition: oldest message age > 10 minutes
Window: current gauge; alert condition sustained for 3 minutes
Scope: orders queue / production
Impact: order processing may miss its completion target
Action: inspect consumer health, backlog growth and dead-letter queue
```

Các ví dụ dùng số liệu giả định. Khi triển khai, thay service, owner, threshold, SLO, dashboard và runbook bằng dữ liệu đã được xác nhận.

## 9. Tránh nội dung gây hiểu nhầm

Những lỗi thường gặp gồm:

- **Thiếu đơn vị:** hiển thị `1.2` mà không nói giây, phần trăm hay lần.
- **Thiếu ngưỡng:** người nhận biết giá trị nhưng không biết vì sao nó vi phạm.
- **Sai chiều so sánh:** mô tả `free disk > 10%` trong khi rule thực tế kích hoạt khi free disk nhỏ hơn 10%.
- **Nhầm range window với `for`:** ghi “đã lỗi 5 phút” khi `[5m]` chỉ là cửa sổ tính tỷ lệ và `for` chưa xác nhận đủ năm phút.
- **Nhầm cửa sổ SLO với cửa sổ burn:** thông báo nói burn rate 14,4x trên 30 ngày dù rule thực tế tính trên 1 giờ và 5 phút.
- **Không nói giá trị là ratio hay percentage:** `0.08` có thể bị đọc thành 0,08% thay vì 8%.
- **Làm tròn quá mức:** giá trị hiển thị bằng ngưỡng dù thực tế đã vượt đáng kể.
- **Gộp các instance có giá trị khác nhau:** hiển thị một giá trị chung không đại diện cho mọi region.
- **Dùng giá trị cũ như hiện tại:** không có timestamp hoặc freshness.
- **Coi no-data là zero:** che giấu lỗi telemetry hoặc mẫu số bằng không.
- **Dùng annotation động làm label:** làm thay đổi fingerprint và tăng số alert instance.
- **Thiếu hành động:** thông báo mô tả metric nhưng không chỉ dẫn dashboard, runbook hoặc đội sở hữu.

## 10. Kiểm thử nội dung notification

Template cần được kiểm thử với dữ liệu thực tế hoặc fixture đại diện trước khi triển khai. Hãy kiểm tra ít nhất các trường hợp:

1. Giá trị bình thường và giá trị vượt ngưỡng sát ranh giới.
2. Giá trị rất lớn, rất nhỏ, âm nếu metric cho phép, và giá trị bằng không.
3. Ratio dạng `0.08` và percentage dạng `8%` để xác nhận không định dạng nhầm.
4. Alert có nhiều labels, thiếu label tùy chọn và annotation rỗng.
5. Notification chứa một alert, nhiều alert, cả firing và resolved.
6. Nhiều region có giá trị khác nhau; xác nhận template không gán nhầm giá trị chung.
7. No-data, stale sample, scrape failure và query evaluation error.
8. Timestamp UTC, múi giờ địa phương và dữ liệu đến trễ.
9. Thông báo bị cắt ngắn bởi email, chat hoặc pager; xác nhận summary và hành động vẫn xuất hiện trước.
10. Link dashboard/runbook có quyền truy cập phù hợp với đội nhận.

Kiểm tra nội dung hiển thị ở đúng kênh nhận. Một template đọc tốt trong console có thể bị xuống dòng, escape hoặc cắt bớt khi gửi qua chat, email hay SMS. Nếu kênh có giới hạn ký tự, đặt tên alert, giá trị, điều kiện, service và hành động lên đầu.

## 11. Quy trình thiết kế một thông báo

1. Xác định người nhận và quyết định họ cần đưa ra sau khi đọc thông báo.
2. Chọn metric hoặc SLI, đơn vị và phạm vi label cần hiển thị.
3. Viết lại điều kiện kích hoạt bằng ngôn ngữ rõ ràng: toán tử, ngưỡng và bộ lọc.
4. Ghi cửa sổ truy vấn, cửa sổ SLO và `for` thành các trường riêng.
5. Xác định giá trị hiện tại có thể được tính trực tiếp từ `$value` hay cần link tới dashboard để xem chi tiết.
6. Thêm timestamp/freshness và cách diễn giải no-data.
7. Viết summary ngắn, description có hành động, dashboard và runbook.
8. Kiểm tra trường hợp grouping để chắc chắn các giá trị riêng không bị gộp sai.
9. Chạy thử template với dữ liệu tốt, xấu, thiếu và nhiều alert instance.
10. Thu thập phản hồi của đội trực và điều chỉnh nội dung dựa trên thời gian họ cần để hiểu và bắt đầu xử lý.

## 12. Bài tập thực hành

Chọn một alert trong hệ thống của bạn, ví dụ tỷ lệ lỗi API, p95 latency, queue age hoặc SLO burn rate. Viết lại notification theo cấu trúc:

1. Tên alert và service/environment.
2. Giá trị hiện tại và đơn vị.
3. Điều kiện chính xác với toán tử và ngưỡng.
4. Cửa sổ dữ liệu được dùng để tính giá trị.
5. Thời gian `for` hoặc điều kiện xác nhận nếu có.
6. Phạm vi ảnh hưởng và đội sở hữu.
7. Hành động đầu tiên, dashboard và runbook.
8. Timestamp/freshness hoặc trạng thái no-data.

Sau đó tạo một notification giả lập chứa ba alert instance ở ba region với giá trị khác nhau. Kiểm tra xem người nhận có phân biệt được từng vùng không. Cuối cùng, tạo trường hợp mẫu số bằng không và metric stale; đảm bảo thông báo không hiển thị chúng như giá trị 0 hoặc một kết quả hiện tại đáng tin cậy.

## Mẫu annotation và notification

Mẫu Prometheus dưới đây dùng một metric tỷ lệ lỗi dạng ratio và hiển thị rõ giá trị, điều kiện, cửa sổ truy vấn cùng thời gian xác nhận:

```yaml
groups:
  - name: checkout-notifications
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum(rate(http_requests_total{service="checkout", code=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.05
        for: 3m
        labels:
          severity: page
          service: checkout
          team: commerce
        annotations:
          summary: "Checkout error ratio exceeds 5%"
          description: >-
            Current value: {{ printf "%.4f" $value }} ratio (0.05 = 5%).
            Condition: error ratio > 0.05 over the last 5 minutes.
            Persistence: condition true for at least 3 minutes.
            Scope: {{ $labels.service }} / {{ $labels.environment }}.
            Action: inspect the checkout SLI dashboard and follow the runbook.
          dashboard: "checkout-sli-dashboard"
          runbook: "checkout-error-rate-runbook"
```

Trong ví dụ, nếu `environment` không được trả về từ biểu thức thì template có thể hiển thị giá trị rỗng; hãy bảo đảm label tồn tại hoặc bỏ trường đó khỏi annotation. Giá trị `$value` là ratio và không tự động có nghĩa là phần trăm.

Mẫu nội dung cuối cùng nên được rà soát bằng câu hỏi: người trực có thể đọc một lần và biết số đo hiện tại, điều kiện vi phạm, khoảng thời gian đo, mức ảnh hưởng và hành động tiếp theo không? Nếu câu trả lời là có, notification đã cung cấp đủ ngữ cảnh để bắt đầu xử lý mà không cần đoán ý nghĩa của rule.
