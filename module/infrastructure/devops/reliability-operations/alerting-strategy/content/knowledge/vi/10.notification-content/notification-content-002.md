# Hiển thị phạm vi tác động, thời điểm bắt đầu và mức khẩn cấp

Người nhận cảnh báo thường phải quyết định trong vài giây: sự cố đang ảnh hưởng tới ai, bắt đầu từ khi nào, nghiêm trọng đến đâu và cần làm gì ngay. Một notification chỉ có tên alert cùng dòng “đã vượt ngưỡng” không cung cấp đủ thông tin để ra quyết định. Nội dung tốt phải cho thấy phạm vi tác động, thời điểm và diễn biến, mức khẩn cấp cùng hành động đầu tiên; các chi tiết chẩn đoán được đặt ở dashboard và runbook để người trực mở tiếp khi cần.

Trong DEVOPS_ALERTING_STRATEGY, notification là điểm giao giữa tín hiệu sức khỏe dịch vụ, SLO và người chịu trách nhiệm phản ứng. Vì vậy, nội dung phải diễn đạt tác động tới người dùng bằng ngôn ngữ rõ ràng, giữ chính xác mốc thời gian và phân biệt mức độ nghiêm trọng với tốc độ cần phản ứng. Mục tiêu là để người nhận hiểu tình hình và bắt đầu hành động mà không phải đoán ý nghĩa của metric hoặc nhãn kỹ thuật.

## 1. Bốn câu hỏi một notification cần trả lời

Một cảnh báo có thể hành động cần trả lời được bốn câu hỏi theo thứ tự ưu tiên:

1. **Điều gì đang xảy ra?** Nêu triệu chứng hoặc hành trình nghiệp vụ bị suy giảm, ví dụ “tỷ lệ thanh toán thành công giảm”.
2. **Ai và phạm vi nào bị ảnh hưởng?** Nêu dịch vụ, môi trường, khu vực, nền tảng, tenant tier hoặc nhóm người dùng có bằng chứng bị ảnh hưởng; kèm quy mô nếu có.
3. **Bắt đầu từ khi nào và còn kéo dài bao lâu?** Nêu thời điểm bắt đầu của alert/impact theo định nghĩa, thời điểm cập nhật gần nhất và tuổi của sự cố nếu tính được.
4. **Cần phản ứng ở mức nào và làm gì tiếp theo?** Nêu severity, urgency/response target, đội sở hữu, hành động đầu tiên và runbook.

Phần đầu notification nên đủ ngắn để đọc trên điện thoại hoặc màn hình paging. Thông tin chi tiết có thể nằm trong các trường bổ sung, liên kết dashboard, truy vấn và runbook. Không đặt một đoạn mô tả dài ở đầu khiến người trực phải tìm mức độ và phạm vi ảnh hưởng giữa nhiều dòng chữ.

## 2. Mô tả phạm vi tác động bằng ngôn ngữ nghiệp vụ

Phạm vi tác động (impact scope) mô tả đối tượng hoặc năng lực đang bị ảnh hưởng. Có thể biểu diễn theo nhiều chiều:

- **Dịch vụ và hành trình:** checkout, đăng nhập, tìm kiếm, đồng bộ hoặc xử lý tác vụ.
- **Môi trường:** production, staging hoặc một cụm thử nghiệm; page người dùng thường chỉ áp dụng cho production trừ khi có yêu cầu khác.
- **Khu vực hoặc cụm triển khai:** quốc gia, region, availability zone, cluster hoặc cell.
- **Kênh và nền tảng:** web, Android, iOS, API, batch hoặc một phiên bản client.
- **Nhóm người dùng:** tất cả người dùng, một cohort, một cấp dịch vụ hoặc nhóm tenant có cam kết riêng.
- **Phụ thuộc:** một nhà cung cấp thanh toán, identity provider, database shard hoặc tuyến mạng.

Không phải notification nào cũng cần mọi chiều. Chỉ hiển thị chiều đã được đo hoặc xác nhận. Nếu chưa biết nhóm nào bị ảnh hưởng, ghi “phạm vi chưa xác định” và chỉ rõ dữ liệu nào đang thiếu; không suy diễn rằng toàn bộ người dùng bị ảnh hưởng.

### Nêu quy mô tác động khi có dữ liệu đáng tin cậy

Các con số giúp người trực ước lượng blast radius:

- Số request hoặc giao dịch lỗi trong cửa sổ.
- Tổng số request đủ điều kiện trong cùng cửa sổ.
- Tỷ lệ lỗi hoặc tỷ lệ giao dịch thất bại.
- Số người dùng hoặc tenant bị ảnh hưởng nếu nguồn đo đủ tin cậy và đã kiểm soát quyền riêng tư.
- Tỷ trọng lưu lượng của cohort bị ảnh hưởng.
- Số khu vực, cell hoặc instance có triệu chứng.

Luôn gắn con số với cửa sổ và đơn vị. “120 lỗi” không cho biết đó là 120 lỗi trong một phút hay trong một ngày. “20% người dùng” chỉ nên dùng nếu mẫu số thực sự là người dùng, không phải request. Nếu chỉ đo được request, hãy ghi “20% request trong 10 phút gần nhất thất bại”.

Không cộng số người dùng từ các nhóm có thể chồng lấp; không coi số pod bị lỗi là số người dùng bị ảnh hưởng. Với dữ liệu ước tính, ghi rõ “ước tính” và nguồn. Nếu không có số liệu đáng tin cậy, mô tả phạm vi định tính thay vì tạo ra con số giả chính xác.

## 3. Phân biệt phạm vi đã xác nhận và phạm vi nghi ngờ

Trong giai đoạn đầu sự cố, phạm vi có thể chưa rõ. Một cảnh báo theo khu vực không chứng minh mọi người dùng trong khu vực đều bị ảnh hưởng. Một lỗi từ payment gateway không chứng minh toàn bộ giao dịch thanh toán thất bại.

Nên dùng cách diễn đạt có mức độ bằng chứng:

| Mức bằng chứng | Cách diễn đạt phù hợp | Tránh dùng |
|---|---|---|
| Đã xác nhận từ SLI hoặc probe | “Thanh toán trên khu vực A đang có tỷ lệ thất bại 12%” | “Có thể thanh toán đang lỗi” |
| Có dấu hiệu nhưng cần xác minh | “Lỗi tập trung ở phiên bản 2.8.1; đang xác minh phạm vi người dùng” | “Tất cả người dùng phiên bản 2.8.1 bị lỗi” |
| Thiếu dữ liệu phân đoạn | “Chưa xác định được cohort; telemetry platform đang thiếu” | “Không có người dùng bị ảnh hưởng” |
| Chỉ có tín hiệu nguyên nhân | “Database connection pool đạt giới hạn; chưa xác nhận tác động người dùng” | “Checkout ngừng hoạt động” |

Phân biệt triệu chứng với nguyên nhân. Tiêu đề notification nên nói tác động đã quan sát được. Nguyên nhân nghi ngờ có thể nằm trong phần ngữ cảnh và phải được gắn nhãn giả thuyết cho tới khi có bằng chứng.

## 4. Hiển thị thời điểm bắt đầu một cách chính xác

“Bắt đầu lúc” có thể mang nhiều ý nghĩa. Một hệ thống cảnh báo cần phân biệt ít nhất:

| Mốc thời gian | Ý nghĩa | Nên dùng để làm gì |
|---|---|---|
| `impact_started_at` | Thời điểm tác động người dùng được xác định bắt đầu, nếu có phép đo đáng tin cậy | Dựng timeline sự cố và ước lượng thời gian ảnh hưởng |
| `condition_started_at` | Thời điểm điều kiện đo lường bắt đầu thỏa ngưỡng | Giải thích vòng đời alert rule |
| `alert_fired_at` | Thời điểm alert chuyển sang firing sau các điều kiện như `for` | Đo thời gian từ firing tới notification |
| `notification_sent_at` | Thời điểm notification được gửi tới receiver | Đo độ trễ delivery |
| `last_updated_at` | Thời điểm notification hoặc alert được cập nhật gần nhất | Biết thông tin có mới hay không |
| `resolved_at` | Thời điểm điều kiện cảnh báo được xác định đã hết | Xác định alert đã phục hồi theo rule chưa |

Không phải hệ thống nào cũng cung cấp tất cả mốc. Nếu chỉ có `alert_fired_at`, hãy ghi “Alert firing từ” thay vì khẳng định “Sự cố bắt đầu từ”. Điều kiện có thể chỉ được phát hiện sau khi cửa sổ đánh giá đủ dữ liệu hoặc sau thời gian `for`; tác động có thể bắt đầu sớm hơn.

### Định dạng thời gian và múi giờ

Lưu và truyền timestamp theo UTC với offset rõ ràng, ví dụ `2026-12-01T10:02:15Z`. Khi hiển thị cho người trực, có thể chuyển sang múi giờ địa phương nhưng phải ghi nhãn múi giờ hoặc cấu hình nhất quán theo người nhận. Không hiển thị giờ địa phương thiếu múi giờ vì người trực ở nhiều khu vực có thể hiểu nhầm.

Nếu thời điểm đến từ nhiều máy, đồng hồ cần được đồng bộ và hệ thống phải biết giới hạn clock skew. Nếu timestamp nguồn nằm trong tương lai hoặc không đáng tin cậy, hiển thị cảnh báo chất lượng thời gian hoặc bỏ tuổi sự cố cho tới khi có dữ liệu hợp lệ. Không tính “đã kéo dài 12 phút” từ timestamp có thể lệch.

### Tính tuổi sự cố

Tuổi sự cố (incident age) có thể được tính từ thời điểm bắt đầu đã chọn tới thời điểm hiện tại. Notification cần ghi rõ tuổi được tính từ mốc nào:

```text
Impact bắt đầu: 10:00 UTC
Alert firing:   10:03 UTC
Notification:   10:03:20 UTC
Cập nhật lúc:    10:08 UTC
Impact age:      8 phút (tính từ impact_started_at)
Alert age:       5 phút (tính từ alert_fired_at)
```

Nếu chưa xác định được impact start, có thể ghi `Impact start: unknown` và `Alert firing: 10:03 UTC`. Không thay mốc không biết bằng thời điểm notification được gửi.

## 5. Phân biệt severity, urgency và priority

Ba khái niệm thường bị gộp thành một nhãn, nhưng trả lời những câu hỏi khác nhau:

- **Severity (mức độ nghiêm trọng):** tác động của tình trạng lên người dùng, nghiệp vụ hoặc dịch vụ lớn đến đâu?
- **Urgency (mức khẩn cấp):** cần bắt đầu phản ứng nhanh tới mức nào trước khi hậu quả tăng lên?
- **Priority (thứ tự ưu tiên xử lý):** công việc này đứng ở đâu so với các việc khác, xét severity, urgency, cam kết và nguồn lực?

Ví dụ, một lỗi ảnh hưởng một giao dịch thanh toán có giá trị lớn có thể có severity cao nhưng chỉ xảy ra một lần; nó vẫn cần xử lý ngay vì hậu quả nghiệp vụ không thể đảo ngược. Một cảnh báo bộ nhớ tăng chậm có thể severity thấp hơn nhưng cần ticket sớm để tránh gián đoạn trong vài giờ tới. Một cảnh báo mất telemetry có thể chưa chứng minh người dùng bị ảnh hưởng, nhưng urgency cao vì đội trực mất khả năng quan sát.

Nếu tổ chức dùng P1/P2/P3, hãy định nghĩa ánh xạ giữa priority và severity/urgency. Không dùng cùng một từ “Critical” với ý nghĩa khác nhau giữa dashboard, page và ticket.

### Ví dụ thang mức độ

| Mức | Tác động điển hình | Phản ứng thường dùng |
|---|---|---|
| Critical / SEV1 | Hành trình thiết yếu ngừng trên diện rộng, mất dữ liệu hoặc hậu quả nghiêm trọng đang diễn ra | Page ngay, incident commander/đội sở hữu phản ứng tức thời |
| High / SEV2 | Một khu vực hoặc cohort quan trọng suy giảm mạnh, SLO tiêu thụ nhanh ngân sách | Page đội sở hữu hoặc chuyển cấp theo chính sách |
| Medium / SEV3 | Suy giảm giới hạn, có workaround, chưa cần đánh thức người trực | Ticket ưu tiên hoặc xử lý trong giờ làm việc |
| Low / SEV4 | Tín hiệu sớm hoặc rủi ro chưa tạo tác động xác nhận | Theo dõi, backlog hoặc cảnh báo không đánh thức |

Đây là ví dụ, không phải tiêu chuẩn chung. Tổ chức cần thống nhất tiêu chí dựa trên phạm vi, tỷ lệ và số người dùng bị ảnh hưởng, mức quan trọng của hành trình, tốc độ suy giảm, ngân sách lỗi, nghĩa vụ hợp đồng và khả năng workaround.

## 6. Urgency phải dẫn tới hành động và thời gian phản ứng

Một nhãn `severity=critical` không đủ nếu người nhận không biết cần làm gì. Mỗi mức khẩn cấp nên gắn với:

- Đối tượng nhận: đội sở hữu dịch vụ, người trực chính, người trực dự phòng hoặc incident commander.
- Kênh: page, điện thoại, push, ticket hoặc kênh thông báo.
- Thời gian phản hồi mục tiêu: ví dụ acknowledge trong 5 phút theo chính sách nội bộ.
- Hành động đầu tiên: xác nhận tác động, kiểm tra dashboard, dừng rollout, chuyển tuyến hoặc kích hoạt runbook.
- Điều kiện chuyển cấp: chưa acknowledge, không có người nhận, hoặc tác động lan rộng.

Không nên ghi SLA phản hồi tùy ý trong notification. Dùng mục tiêu đã được tổ chức phê duyệt và đồng bộ với lịch trực. Nếu không có mục tiêu cụ thể, nêu rõ hành động và người sở hữu mà không bịa ra thời hạn.

## 7. Cấu trúc notification theo mức độ ưu tiên

Một cấu trúc thực tế có thể chia thành ba lớp:

**Dòng tiêu đề:** tên tác động, phạm vi chính và severity. Người trực có thể đọc nhanh trên màn hình khóa.

**Phần tóm tắt:** thời điểm bắt đầu, tuổi sự cố, số liệu chính, quy mô ảnh hưởng, trạng thái xác nhận và đội sở hữu.

**Phần hành động/ngữ cảnh:** bước đầu tiên, dashboard, runbook, truy vấn logs/traces, thay đổi gần đây và thông tin cập nhật.

Ví dụ notification dạng text:

```text
[PAGE][HIGH] Checkout: thanh toán thất bại tại ap-southeast

Tác động: 12% giao dịch đủ điều kiện thất bại trong 10 phút gần nhất.
Phạm vi: production / ap-southeast / payment-provider-A.
Quy mô: 240 lỗi trên 2.000 giao dịch; phạm vi đã xác nhận từ SLI.
Impact bắt đầu: 10:00 UTC (ước tính từ event đầu tiên vượt ngưỡng).
Alert firing: 10:03 UTC | Tuổi alert: 5 phút.
Mức phản ứng: Page đội checkout-oncall ngay.

Hành động đầu tiên: kiểm tra trạng thái provider và dashboard payment.
Runbook: https://runbooks.example/checkout-payment
Dashboard: https://grafana.example/d/checkout
```

Ví dụ này chỉ minh họa cách trình bày. Trong production, URL phải là liên kết thật đã được kiểm tra, thời điểm và số liệu phải lấy từ nguồn telemetry, và cách diễn đạt “ước tính” phải phản ánh đúng thuật toán xác định impact start.

## 8. Ví dụ payload có cấu trúc

Một notification nên có dữ liệu máy đọc được để nhiều receiver có thể render theo cùng ý nghĩa:

```json
{
  "title": "Checkout: tỷ lệ thanh toán thất bại tăng",
  "severity": "high",
  "urgency": "immediate",
  "priority": "P1",
  "service": "checkout",
  "environment": "production",
  "impact": {
    "summary": "Giao dịch thanh toán tại ap-southeast bị thất bại",
    "scope": {
      "region": "ap-southeast",
      "provider": "payment-provider-A"
    },
    "status": "confirmed",
    "bad_events": 240,
    "eligible_events": 2000,
    "error_ratio": 0.12,
    "window": "10m"
  },
  "timing": {
    "impact_started_at": "2026-12-01T10:00:00Z",
    "condition_started_at": "2026-12-01T10:01:00Z",
    "alert_fired_at": "2026-12-01T10:03:00Z",
    "notification_sent_at": "2026-12-01T10:03:20Z",
    "last_updated_at": "2026-12-01T10:08:00Z"
  },
  "owner": "checkout-oncall",
  "action": "Kiểm tra trạng thái provider và dashboard payment",
  "runbook_url": "https://runbooks.example/checkout-payment",
  "dashboard_url": "https://grafana.example/d/checkout"
}
```

Các trường trong payload cần có schema và kiểu dữ liệu ổn định. `impact.status` có thể là `confirmed`, `suspected` hoặc `unknown`; khi unknown, không được hiển thị như đã xác nhận. `impact_started_at` có thể null nếu không có phép đo đáng tin cậy. `severity`, `urgency` và `priority` phải được ánh xạ theo quy ước đã thống nhất.

Không phải receiver nào cũng hỗ trợ toàn bộ payload. Giữ dữ liệu cốt lõi ở trường có cấu trúc; renderer của từng kênh có thể rút gọn hoặc sắp xếp lại, nhưng không được thay đổi ý nghĩa.

## 9. Dùng annotation và template trong Alertmanager

Prometheus alert rule thường mang labels để phân loại và annotations để cung cấp nội dung mô tả, ví dụ:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutPaymentErrorRatioHigh
        expr: checkout:payment_error_ratio:rate10m > 0.05
        for: 2m
        labels:
          severity: high
          urgency: immediate
          service: checkout
          environment: production
          team: checkout-oncall
        annotations:
          summary: "Thanh toán thất bại tại {{ $labels.region }}"
          description: >-
            Tỷ lệ lỗi {{ $value | humanizePercentage }} trong cửa sổ 10 phút.
            Kiểm tra dashboard và runbook trước khi thay đổi traffic.
          runbook_url: "https://runbooks.example/checkout-payment"
```

Đây là ví dụ minh họa; label `region` phải có trong series đầu ra của biểu thức. `summary` và `description` nên ổn định, tránh nhét dữ liệu biến động quá lớn vào labels. Thông tin thời gian bắt đầu thường có sẵn trong alert object hoặc notification payload do Prometheus/Alertmanager gửi; template cần đọc đúng trường theo phiên bản và integration đang dùng.

Alertmanager notification template có thể hiển thị các trường alert như sau:

```gotemplate
{{ range .Alerts }}
Alert: {{ .Labels.alertname }}
Service: {{ .Labels.service }} / {{ .Labels.environment }}
Severity: {{ .Labels.severity }}
Started: {{ .StartsAt }}
Status: {{ .Status }}
Summary: {{ .Annotations.summary }}
Description: {{ .Annotations.description }}
Runbook: {{ .Annotations.runbook_url }}
{{ end }}
```

Trong một notification group có thể có nhiều alert với thời điểm bắt đầu khác nhau. Không lấy một `StartsAt` duy nhất đại diện cho cả group nếu các alert không bắt đầu cùng lúc. Hãy render thời điểm theo từng alert hoặc tính rõ `earliest_start`/`latest_start` với nhãn giải thích. Với group đã cập nhật, nêu rõ đây là cập nhật và thời điểm mới nhất của từng alert.

## 10. Nội dung thay đổi theo trạng thái firing, update và resolved

**Firing:** tập trung vào tác động hiện tại, phạm vi, thời điểm bắt đầu, mức khẩn cấp và hành động đầu tiên.

**Update:** nêu điều gì thay đổi kể từ notification trước: phạm vi lan rộng, số lỗi tăng/giảm, severity thay đổi, owner mới hoặc hành động đã thực hiện. Không gửi lại toàn bộ nội dung không đổi nếu kênh hỗ trợ update ngắn.

**Resolved:** nêu thời điểm điều kiện cảnh báo hết, thời gian tác động nếu biết, SLI hiện tại và việc còn tồn đọng. Phân biệt alert resolved với incident closed; người trực có thể vẫn cần xác nhận giao dịch tồn đọng hoặc hoàn tất hậu kiểm.

Ví dụ:

```text
[UPDATE][HIGH] Checkout: phạm vi lỗi mở rộng sang ap-northeast
Từ 10:08 UTC, lỗi xuất hiện thêm tại ap-northeast.
Tỷ lệ lỗi: ap-southeast 12%; ap-northeast 7% (cửa sổ 10 phút).
Đội checkout-oncall đang kiểm tra phụ thuộc payment provider.
```

```text
[RESOLVED][HIGH] Checkout: tỷ lệ lỗi đã trở lại ngưỡng
Alert condition resolved lúc 10:24 UTC.
Tỷ lệ lỗi gần nhất: 0,3% trong 10 phút.
Impact duration ước tính: 24 phút, tính từ 10:00 UTC.
Kiểm tra giao dịch thất bại còn tồn đọng trước khi đóng incident.
```

Không gửi resolved notification chỉ vì metric biến mất hoặc scrape thất bại. Trạng thái thiếu dữ liệu cần được thể hiện riêng và có cảnh báo telemetry tương ứng.

## 11. Grouping và nội dung của notification tổng hợp

Grouping giúp gom các alert liên quan thành một notification. Khi có nhiều instance, cần tóm tắt phạm vi tổng thể mà không làm mất thông tin khác biệt quan trọng.

Ví dụ group gồm ba alert:

- checkout tại `ap-southeast` bắt đầu 10:00 UTC.
- checkout tại `ap-northeast` bắt đầu 10:05 UTC.
- payment-worker tại `ap-southeast` bắt đầu 10:07 UTC.

Một thông báo tổng hợp có thể ghi “3 alert firing trên 2 khu vực” và liệt kê từng alert cùng `StartsAt`, severity và triệu chứng. Không ghi “sự cố bắt đầu 10:00” như thể mọi alert đều bắt đầu cùng lúc. Nếu các alert là cùng một incident đã xác nhận, có thể nêu “incident được phát hiện lần đầu lúc 10:00 UTC” nhưng phải phân biệt với thời điểm bắt đầu của từng alert.

Chọn `group_by` theo các chiều ổn định và có ý nghĩa hành động, chẳng hạn `alertname`, `service`, `environment`, `region` hoặc `severity`. Nếu group quá rộng, các sự cố độc lập bị gom chung và notification khó hiểu. Nếu group quá chi tiết, người trực nhận quá nhiều tin rời rạc. Cấu trúc nội dung phải phản ánh chính xác quy tắc grouping.

Inhibition có thể chặn notification phụ khi alert nguồn cấp cao hơn đang firing. Nếu một alert bị inhibit, không nên render nó như đã resolved; nếu cần hiển thị trong dashboard hoặc notification tổng, ghi rõ trạng thái suppressed/inhibited và lý do theo dữ liệu có sẵn.

## 12. Các lỗi nội dung thường gặp

- **Chỉ nêu tên metric:** “CPU > 90%” không giải thích người dùng hoặc dịch vụ bị ảnh hưởng thế nào.
- **Nói quá phạm vi:** một pod hoặc một cohort lỗi bị mô tả thành toàn bộ dịch vụ ngừng hoạt động.
- **Không có đơn vị và cửa sổ:** hiển thị “15% lỗi” mà không nói 15% request nào, trong bao lâu.
- **Nhầm thời điểm:** dùng thời điểm notification gửi làm thời điểm sự cố bắt đầu.
- **Gộp nhiều mốc:** một group có nhiều alert bắt đầu khác nhau nhưng chỉ hiển thị một thời gian chung không giải thích.
- **Gộp severity với urgency:** mọi alert Critical đều page ngay, dù tác động và thời gian phản ứng khác nhau.
- **Thiếu hành động:** thông báo có số liệu nhưng không nêu người sở hữu hoặc bước đầu tiên.
- **Hiển thị giả chính xác:** ghi số người dùng bị ảnh hưởng hoặc impact start khi dữ liệu chỉ là ước lượng.
- **Đưa quá nhiều chi tiết:** log dài, stack trace hoặc payload lớn làm thông báo khó đọc và có thể lộ dữ liệu nhạy cảm.
- **Thiếu nội dung phục hồi:** firing có thông tin nhưng resolved không nói điều kiện nào đã hết và còn việc gì tồn đọng.

## 13. Kiểm thử notification với người nhận thực tế

Trước khi bật routing tới người trực, hãy kiểm thử nội dung trên đúng kênh sẽ dùng:

1. **Phạm vi toàn dịch vụ:** tạo tình huống mọi khu vực bị ảnh hưởng; xác nhận tiêu đề và quy mô không bỏ sót phạm vi.
2. **Phạm vi cohort nhỏ:** tạo lỗi ở một region, platform hoặc tenant tier; xác nhận notification không phóng đại thành toàn hệ thống.
3. **Phạm vi chưa biết:** bỏ một thuộc tính phân đoạn; xác nhận nội dung ghi rõ unknown hoặc chưa xác định.
4. **Nhiều thời điểm bắt đầu:** group nhiều alert bắt đầu ở các thời điểm khác nhau; xác nhận từng alert giữ đúng `StartsAt`.
5. **Timestamp sai hoặc thiếu:** tạo timestamp null, tương lai hoặc không có timezone; xác nhận không tính tuổi sự cố sai.
6. **Severity và urgency:** thử các mức khác nhau; xác nhận đúng kênh, owner, response target và hành động.
7. **Notification update:** mở rộng phạm vi hoặc thay đổi severity; xác nhận thông báo nêu thay đổi so với lần trước.
8. **Resolved:** phục hồi metric và thử trường hợp mất telemetry; xác nhận chỉ tình trạng phục hồi thật mới được trình bày là resolved.
9. **Grouping và inhibition:** xác nhận notification tổng hợp không che alert độc lập và trạng thái suppressed không bị hiểu là resolved.
10. **Khả năng đọc:** xem trên điện thoại, email, chat và paging; kiểm tra tiêu đề, xuống dòng, độ dài, liên kết và khả năng đọc nhanh.
11. **An toàn dữ liệu:** xác nhận không có token, thông tin cá nhân hoặc payload nhạy cảm trong notification.
12. **Hành động:** nhờ người trực chưa viết rule đọc notification và thực hiện bước đầu tiên bằng runbook; ghi nhận chỗ nào còn phải đoán.

Sau kiểm thử, theo dõi tỷ lệ page cần làm rõ, thời gian từ notification tới acknowledge, số lần chuyển cấp, phản hồi “không đủ thông tin” và số notification bị bỏ qua. Cải thiện nội dung khi người nhận phải mở nhiều dashboard chỉ để biết dịch vụ nào và nhóm người dùng nào bị ảnh hưởng.

## 14. Mẫu đặc tả nội dung notification

Mẫu sau giúp chủ sở hữu dịch vụ và đội trực thống nhất dữ liệu trước khi viết template:

```text
Tên alert và mô tả triệu chứng:
Dịch vụ / hành trình / môi trường:
Phạm vi tác động đã xác nhận:
Phạm vi đang nghi ngờ hoặc chưa biết:
Đơn vị và quy mô ảnh hưởng:
SLI, giá trị hiện tại, ngưỡng và cửa sổ:
Số lỗi / tổng mẫu / tỷ lệ lỗi:
Impact started at (nguồn và độ tin cậy):
Condition started at:
Alert fired at:
Notification sent/updated at:
Severity:
Urgency và thời gian phản ứng mục tiêu:
Priority và quy tắc ánh xạ:
Đội sở hữu và người nhận:
Hành động đầu tiên:
Dashboard / truy vấn / runbook:
Quy tắc grouping, update và resolved:
Điều kiện thiếu dữ liệu và timestamp không đáng tin cậy:
Trường dữ liệu nhạy cảm cần loại bỏ:
Kịch bản kiểm thử trên từng kênh:
Người phê duyệt và ngày xem xét lại:
```

Trước khi đưa notification vào production, hãy xác nhận người nhận có thể trả lời nhanh: điều gì đang xảy ra, ai bị ảnh hưởng, bắt đầu từ khi nào, cần phản ứng ở mức nào và phải làm gì tiếp theo. Phạm vi phải có bằng chứng và đơn vị, thời gian phải phân biệt impact với alert firing và delivery, còn severity/urgency phải dẫn tới một hành động và người sở hữu cụ thể. Khi các thông tin này rõ ràng, notification trở thành công cụ hỗ trợ quyết định trong sự cố thay vì chỉ là một dòng metric vượt ngưỡng.
