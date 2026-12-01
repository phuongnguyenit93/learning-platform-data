# Nêu rõ điều gì đang lỗi và ai đang bị ảnh hưởng

Trong **DEVOPS_ALERTING_STRATEGY**, một thông báo cảnh báo tốt giúp người nhận hiểu nhanh điều gì đang xảy ra, phần nào của dịch vụ bị ảnh hưởng và người dùng nào đang gặp vấn đề. Người trực cần đủ ngữ cảnh để quyết định mức độ khẩn cấp, chọn dashboard hoặc runbook phù hợp và bắt đầu hành động mà không phải đoán ý nghĩa của một metric.

Một thông báo có thể hành động phải mô tả **triệu chứng đã quan sát được**, **phạm vi ảnh hưởng có bằng chứng** và **bước tiếp theo dành cho người nhận**. Không biến giả thuyết nguyên nhân thành sự thật, không suy đoán số người dùng bị ảnh hưởng khi chưa có dữ liệu và không đưa thông tin cá nhân vào nội dung page.

## 1. Bốn câu hỏi một thông báo cần trả lời

Khi nhận cảnh báo, người trực nên có thể trả lời bốn câu hỏi sau chỉ bằng cách đọc tiêu đề và phần mô tả:

1. **Điều gì đang lỗi?** Nêu triệu chứng cụ thể như tỷ lệ request 5xx tăng, thanh toán timeout, độ trễ p99 vượt SLO hoặc tuổi message lâu nhất trong queue tăng.
2. **Ai hoặc luồng nào đang bị ảnh hưởng?** Nêu dịch vụ, chức năng, vùng, endpoint, tenant hoặc nhóm người dùng có bằng chứng bị tác động.
3. **Mức độ và quy mô ra sao?** Nêu severity, tỷ lệ, số lượng, thời gian kéo dài, xu hướng và cửa sổ đo để người trực hiểu tính cấp bách.
4. **Người nhận nên làm gì tiếp theo?** Nêu owner, dashboard, runbook, incident liên quan hoặc hành động xác minh đầu tiên.

Thông báo không nhất thiết phải chứa mọi chi tiết điều tra. Nó cần cung cấp đủ dữ liệu để định hướng phản ứng và dẫn tới nguồn thông tin sâu hơn.

## 2. Mô tả triệu chứng, không khẳng định nguyên nhân khi chưa xác minh

Alert thường được kích hoạt bởi một tín hiệu: tỷ lệ lỗi tăng, độ trễ cao, queue backlog lớn, pod restart hoặc burn rate SLO vượt ngưỡng. Tín hiệu đó là điều hệ thống đã quan sát được; nguyên nhân có thể chưa rõ.

Hãy viết theo cấu trúc:

**[Triệu chứng] + [dịch vụ/đối tượng] + [phạm vi] + [giá trị hiện tại và ngưỡng] + [khoảng thời gian].**

Ví dụ tốt:

> Tỷ lệ request HTTP 5xx của checkout tại production ở vùng ap-southeast tăng lên 8,2% trong 5 phút gần nhất, vượt ngưỡng cảnh báo 5%.

Ví dụ thiếu chính xác:

> Database bị hỏng khiến checkout ngừng hoạt động.

Ví dụ thứ hai khẳng định database là nguyên nhân trong khi alert có thể chỉ đo tỷ lệ 5xx. Nếu chưa có bằng chứng, hãy mô tả triệu chứng và nêu dependency đang được kiểm tra như một giả thuyết:

> Checkout đang trả về 5xx ở mức 8,2%. Database latency đồng thời tăng; cần xác minh liệu dependency này có liên quan.

Phân biệt ba loại nội dung:

- **Đã quan sát:** giá trị metric, trạng thái endpoint, số giao dịch lỗi, thời điểm và vùng được ghi nhận.
- **Đã xác minh:** nguyên nhân hoặc dependency đã được kiểm tra bằng log, trace, thay đổi triển khai hoặc thử nghiệm tái hiện.
- **Giả thuyết:** khả năng cần điều tra thêm, phải được ghi rõ là chưa xác nhận.

Không viết “toàn hệ thống ngừng hoạt động” nếu chỉ một endpoint hoặc một vùng bị lỗi. Dùng từ chỉ phạm vi chính xác như “một phần”, “vùng X”, “endpoint Y” hoặc “chưa xác định phạm vi”.

## 3. Xác định ai đang bị ảnh hưởng

“Ai bị ảnh hưởng” có thể chỉ người dùng, nhóm khách hàng, luồng nghiệp vụ hoặc đội vận hành. Hãy mô tả ở mức chi tiết mà dữ liệu cho phép.

| Chiều ảnh hưởng | Thông tin có thể nêu | Ví dụ |
|---|---|---|
| Dịch vụ/chức năng | Service, API, endpoint, chức năng nghiệp vụ | Checkout API, đăng nhập, tìm kiếm |
| Vùng triển khai | Region, zone, cluster hoặc site | ap-southeast-1, cluster `prod-a` |
| Nhóm người dùng | Tenant, loại tài khoản, kênh hoặc phân khúc được đo | Tenant enterprise, người dùng mobile |
| Phạm vi traffic | Tỷ lệ request, số giao dịch hoặc số session | 8,2% request checkout trả 5xx |
| Luồng nghiệp vụ | Bước nào trong hành trình không thể hoàn tất | Người dùng tạo đơn được nhưng không thanh toán được |
| Đội sở hữu | Nhóm có trách nhiệm xử lý | Commerce On-call, Platform On-call |

Ưu tiên diễn đạt tác động theo hành vi người dùng. “Queue depth tăng lên 50.000” là tín hiệu kỹ thuật; “sự kiện thanh toán đang chờ xử lý, công việc lâu nhất trễ 12 phút so với mục tiêu 2 phút” giải thích rõ hơn hậu quả nghiệp vụ.

### Định lượng phạm vi ảnh hưởng

Khi có dữ liệu, đưa cả tỷ lệ và số lượng tuyệt đối:

- 8,2% trên 120.000 request trong 5 phút, tương đương khoảng 9.840 request lỗi nếu tỷ lệ và mẫu số cùng phạm vi.
- 37 tenant có ít nhất một giao dịch thất bại trong vùng bị ảnh hưởng.
- 3 trong 5 vùng báo lỗi; hai vùng còn lại vẫn phục vụ bình thường.

Các con số trên chỉ là ví dụ minh họa. Khi tính toán thực tế, phải dùng cùng bộ lọc, đơn vị đếm và cửa sổ thời gian. Không nhân tỷ lệ từ một tập metric với traffic của một tập khác. Nếu không có dữ liệu đáng tin cậy để xác định số người dùng, hãy nói rõ “chưa xác định được số người dùng bị ảnh hưởng” và cung cấp tín hiệu hiện có.

Không đưa email, số điện thoại, access token, session ID hoặc dữ liệu nhận dạng cá nhân vào page. Dùng số liệu tổng hợp, tenant ID nội bộ đã được phê duyệt hoặc liên kết tới hệ thống có kiểm soát quyền truy cập.

## 4. Mô tả mức độ nghiêm trọng bằng tác động và thời hạn phản ứng

Severity cần giúp người nhận hiểu họ phải phản ứng nhanh đến mức nào. Không gán severity chỉ dựa trên tên metric hoặc mức CPU.

| Mức tham khảo | Cách mô tả tác động | Kỳ vọng phản ứng |
|---|---|---|
| P1 – Khẩn cấp | Chức năng cốt lõi ngừng hoạt động diện rộng, dữ liệu có nguy cơ mất/sai hoặc nhiều người dùng không thể hoàn tất giao dịch quan trọng | Page ngay, xác nhận và bắt đầu ứng phó theo quy trình sự cố |
| P2 – Cao | Một phần người dùng hoặc một vùng bị ảnh hưởng đáng kể, phạm vi đang tăng hoặc sắp vi phạm thời hạn nghiệp vụ | Đội trực đánh giá và giảm thiểu trong ca trực |
| P3 – Bình thường | Suy giảm có giới hạn, có phương án thay thế và chưa cần can thiệp ngoài giờ | Tạo ticket hoặc thông báo theo giờ làm việc |
| P4 – Thông tin | Sự kiện vận hành hoặc dấu hiệu phục vụ theo dõi, chưa có tác động rõ ràng | Dashboard/log hoặc kênh thông tin |

Mức P1–P4 chỉ là ví dụ. Tổ chức cần dùng định nghĩa severity và thời hạn ACK đã thống nhất. Nếu chưa biết phạm vi ảnh hưởng, nêu điều đó trong mô tả và hướng người trực tới bước xác minh, thay vì tự động nâng hoặc hạ severity theo phỏng đoán.

## 5. Cấu trúc thông báo khuyến nghị

Một thông báo page nên có các phần sau:

| Trường | Nội dung | Mục đích |
|---|---|---|
| Title/summary | Triệu chứng + service + phạm vi chính | Nhận biết ngay loại sự cố |
| Severity | P1/P2/P3 hoặc nhãn tương đương | Quyết định mức phản ứng |
| Service/environment | Dịch vụ, production/staging và vùng | Định vị phạm vi |
| Impact | Người dùng, tenant, giao dịch hoặc luồng bị ảnh hưởng | Hiểu hậu quả |
| Evidence | Giá trị hiện tại, ngưỡng, mẫu số, cửa sổ và xu hướng | Đánh giá mức độ tin cậy |
| Started/observed at | Thời điểm bắt đầu hoặc lần đầu phát hiện, có múi giờ | Xây timeline |
| Owner/route | Đội sở hữu hoặc lịch trực | Xác định trách nhiệm |
| Action | Bước kiểm tra hoặc giảm thiểu đầu tiên | Bắt đầu xử lý |
| Links | Dashboard, logs/traces, runbook, incident | Mở rộng điều tra |

Tiêu đề nên ngắn, có thể đọc được trên màn hình điện thoại và không phụ thuộc vào annotation dài. Phần description có thể chứa thêm phạm vi, số liệu và hướng dẫn. Dùng nhãn ổn định cho routing/grouping; dùng annotation cho nội dung thay đổi như giá trị metric, thời điểm hoặc diễn giải.

## 6. Ví dụ nội dung thông báo đầy đủ

### Ví dụ A: tỷ lệ lỗi checkout tăng

```text
[P1] Checkout: tỷ lệ request 5xx tăng tại ap-southeast-1

Service: checkout
Environment: production
Severity: P1 - page
Started: 2026-12-01 10:03 UTC

What is failing:
Tỷ lệ request HTTP 5xx đạt 8,2% trong 5 phút gần nhất,
vượt ngưỡng 5% trong khi điều kiện cảnh báo đã duy trì 3 phút.

Who is affected:
Các request checkout tại ap-southeast-1. Khoảng 9.840/120.000
request trong cửa sổ đo trả về 5xx. Số người dùng duy nhất
chưa được xác định.

Next action:
Kiểm tra phân bố lỗi theo endpoint và release; xác minh khả năng
thanh toán bằng giao dịch thử nghiệm theo runbook.

Owner: Commerce On-call
Dashboard: <dashboard-link>
Runbook: <runbook-link>
Incident: <incident-link>
```

### Ví dụ B: hàng đợi xử lý giao dịch bị trễ

```text
[P2] Payment worker: tuổi message lâu nhất vượt mục tiêu

Service: payment-worker
Environment: production
Severity: P2 - high
Observed: 2026-12-01 10:15 UTC

What is failing:
Message lâu nhất trong queue payment-processing đã chờ 12 phút,
vượt mục tiêu xử lý 2 phút trong 10 phút liên tục.

Who is affected:
Giao dịch thanh toán bất đồng bộ đang chờ xử lý. Có 3.200 message
trong backlog; 420 message đã chờ hơn 5 phút.

Next action:
Kiểm tra consumer throughput, lỗi dependency và tốc độ tăng backlog.

Owner: Payments On-call
Dashboard: <dashboard-link>
Runbook: <runbook-link>
```

### Ví dụ C: chưa xác định được người dùng bị ảnh hưởng

```text
[P2] Search API: p99 latency vượt SLO tại một vùng

What is failing:
p99 latency đạt 1.8 s, vượt SLO 800 ms trong 15 phút.

Who is affected:
Search API tại eu-west. Chưa có telemetry đủ tin cậy để xác định
số người dùng hoặc tenant bị ảnh hưởng.

Next action:
Xác minh request volume, phân bố latency theo endpoint và trạng thái
các dependency trước khi kết luận phạm vi tác động.
```

Ví dụ C vẫn có ích dù chưa có số người dùng. Nó nói rõ điều đã biết, giới hạn dữ liệu và bước tiếp theo để xác định ảnh hưởng.

## 7. Viết summary và description trong Prometheus alert rule

Trong Prometheus, labels thường dùng cho định tuyến, grouping và nhận diện alert. Annotations dùng cho nội dung con người đọc. Ví dụ:

```yaml
groups:
- name: checkout-alerts
  rules:
  - alert: CheckoutHigh5xxRate
    expr: |
      (
        sum by (region) (rate(http_requests_total{
          service="checkout",
          environment="production",
          status=~"5.."
        }[5m]))
        /
        sum by (region) (rate(http_requests_total{
          service="checkout",
          environment="production"
        }[5m]))
      ) > 0.05
    for: 3m
    labels:
      severity: page
      service: checkout
      team: commerce
    annotations:
      summary: "Checkout 5xx rate cao tại {{ $labels.region }}"
      description: >-
        Tỷ lệ request 5xx hiện tại là {{ $value | humanizePercentage }}
        trong cửa sổ 5 phút, vượt ngưỡng 5%. Xác minh endpoint và
        giao dịch checkout tại vùng này.
      runbook_url: "https://runbooks.example.invalid/checkout-5xx"
```

Biểu thức trên minh họa cách giữ nhãn `region` để thông báo cho biết vùng bị ảnh hưởng. Cần xác minh metric có label `service`, `environment`, `status` và `region` như ví dụ; thay bằng tên metric thực tế. Nếu mẫu số bằng 0 hoặc metric không có dữ liệu, hãy xử lý no-data riêng thay vì để annotation tạo cảm giác đã đo được tỷ lệ.

Không đưa các giá trị thay đổi liên tục như request ID, timestamp hoặc metric value vào labels. Chúng có thể tạo ra một fingerprint mới ở mỗi lần đánh giá, làm tăng số alert và phá vỡ grouping. Đưa các giá trị đó vào annotations khi cần hiển thị.

## 8. Chọn độ chi tiết phù hợp với người nhận

Một thông báo có thể được gửi tới nhiều vai trò: primary on-call, incident commander, đội nền tảng, quản lý dịch vụ hoặc kênh thông tin. Không phải ai cũng cần cùng mức chi tiết.

- **Primary on-call:** cần triệu chứng, phạm vi, mức độ, bước điều tra đầu tiên và runbook.
- **Incident commander:** cần tác động tổng thể, xu hướng, đội đang tham gia, quyết định và các blocker.
- **Đội phụ thuộc:** cần endpoint/API hoặc dependency liên quan, thời điểm, bằng chứng và hành động phối hợp.
- **Kênh thông tin rộng:** cần tóm tắt tác động đã xác minh, trạng thái hiện tại và thời điểm cập nhật tiếp theo; không cần log kỹ thuật chi tiết.

Nếu cùng một alert được route tới nhiều nhóm, có thể dùng template chung với phần summary/impact/action rõ ràng, sau đó bổ sung thông tin theo receiver. Không gửi log thô, stack trace dài hoặc toàn bộ label set vào page đầu tiên; đặt link tới nơi điều tra chi tiết.

## 9. Tránh nội dung mơ hồ và gây nhiễu

Các lỗi nội dung thường gặp:

| Nội dung kém | Vấn đề | Cách viết tốt hơn |
|---|---|---|
| `CPUHigh` | Không nêu dịch vụ, phạm vi hay tác động | `Checkout CPU 95% tại prod-a; request latency chưa vượt SLO` |
| `Service down` | Không nói dịch vụ nào hoặc ở đâu | `Login API không phản hồi tại ap-southeast-1 trong 3 phút` |
| `Database caused checkout outage` | Khẳng định nguyên nhân chưa xác minh | `Checkout 5xx tăng; database latency đồng thời cao, đang xác minh` |
| `Many users affected` | Không có số liệu hoặc phạm vi cụ thể | `12/40 tenant có giao dịch lỗi; số người dùng duy nhất chưa có dữ liệu` |
| `Please investigate` | Không chỉ dẫn bước đầu | `Kiểm tra error breakdown theo release và dependency trong dashboard` |
| Lặp lại toàn bộ log hoặc stack trace | Khó đọc trên thiết bị nhận page | Nêu lỗi chính và đính kèm liên kết log/traces có lọc |

Không dùng thông báo để đổ lỗi cho cá nhân hoặc đội. Mô tả hành vi hệ thống, bằng chứng và tác động; việc tìm nguyên nhân gốc cần dựa trên điều tra.

## 10. Khi chưa biết chính xác ai bị ảnh hưởng

Không phải mọi dịch vụ đều có telemetry người dùng hoặc tenant. Trong trường hợp đó, thông báo vẫn phải trung thực và hữu ích:

1. Nêu phạm vi quan sát được: service, endpoint, region, cluster hoặc luồng kỹ thuật.
2. Nêu giới hạn: chưa có số liệu người dùng duy nhất, chưa phân biệt tenant hoặc thiếu traffic sample.
3. Nêu tín hiệu thay thế: tỷ lệ request lỗi, số giao dịch, synthetic check hoặc queue age.
4. Giao bước xác minh: kiểm tra gateway, access log đã khử dữ liệu nhạy cảm, tracing hoặc dashboard nghiệp vụ.
5. Cập nhật notification/incident khi có số liệu đáng tin cậy hơn.

Tránh biến “không có dữ liệu về người dùng” thành “không có người dùng bị ảnh hưởng”. Thiếu bằng chứng không đồng nghĩa không có tác động.

## 11. Kiểm tra nội dung trước khi bật page

Trước khi đưa một alert vào lịch trực, hãy xác nhận:

- [ ] Summary nêu rõ triệu chứng và dịch vụ hoặc chức năng liên quan.
- [ ] Môi trường và phạm vi vùng/endpoint/tenant được chỉ rõ khi có dữ liệu.
- [ ] Impact mô tả ai hoặc luồng nào bị ảnh hưởng; phần chưa biết được ghi rõ.
- [ ] Số lượng, tỷ lệ, mẫu số, ngưỡng và cửa sổ thời gian cùng một phạm vi đo.
- [ ] Severity phản ánh mức tác động và thời hạn phản ứng.
- [ ] Nội dung phân biệt dữ kiện đã quan sát với giả thuyết nguyên nhân.
- [ ] Có bước hành động đầu tiên phù hợp với người nhận.
- [ ] Có owner, dashboard và runbook đang truy cập được.
- [ ] Labels ổn định cho routing/grouping; dữ liệu biến động nằm trong annotations.
- [ ] Không có thông tin cá nhân, bí mật, token hoặc log nhạy cảm.
- [ ] Nội dung hiển thị dễ đọc trên điện thoại và không phụ thuộc vào màu sắc.

## 12. Đo chất lượng nội dung thông báo

Sau khi triển khai, xem lại chất lượng thông báo dựa trên kết quả vận hành:

- **Time to understand:** người trực mất bao lâu để xác định triệu chứng và phạm vi.
- **Time to acknowledge:** thời gian từ page tới ACK; cần đọc cùng độ chính xác và mức độ hữu ích của alert.
- **Time to first action:** thời gian từ page tới hành động điều tra hoặc giảm thiểu đầu tiên.
- **Misrouting rate:** tỷ lệ alert gửi sai đội do thiếu hoặc sai owner/service label.
- **Unclear-impact rate:** tỷ lệ incident mà lúc bắt đầu không xác định được phạm vi do thiếu ngữ cảnh trong notification.
- **Actionability feedback:** phản hồi của người trực về việc summary, impact, links và next action có đủ hữu ích hay không.

Nếu người trực thường xuyên phải mở nhiều dashboard chỉ để biết dịch vụ nào bị ảnh hưởng, hãy bổ sung service/region/operation vào summary hoặc description. Nếu thông báo nêu nhiều chi tiết nhưng vẫn không giúp quyết định, hãy ưu tiên tín hiệu tác động, bỏ thông tin ít liên quan và cải thiện runbook.

Một notification tốt không cần đoán trước nguyên nhân. Nó cần nói chính xác điều hệ thống đang quan sát, xác định phạm vi ảnh hưởng trong giới hạn dữ liệu, nêu rõ điều chưa biết và chỉ người trực tới hành động phù hợp. Nhờ vậy, cảnh báo vận hành mới giúp đội ngũ phản ứng nhanh và bảo vệ trải nghiệm người dùng.
