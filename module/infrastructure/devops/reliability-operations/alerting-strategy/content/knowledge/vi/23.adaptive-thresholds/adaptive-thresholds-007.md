# Kiểm soát báo động giả khi có sự kiện tải hợp lệ

Một chiến dịch bán hàng, đợt mở đăng ký, buổi phát trực tiếp, ngày chốt lương hoặc batch job cuối tháng có thể làm request rate, CPU, số kết nối và queue depth tăng mạnh. Nếu ngưỡng cảnh báo chỉ dựa trên mức tải của ngày bình thường, hệ thống có thể phát hàng loạt warning hoặc page dù hoạt động đang diễn ra đúng kế hoạch và dịch vụ vẫn đáp ứng SLO. Nhưng tải hợp lệ không đồng nghĩa tải an toàn: một sự kiện được phê duyệt vẫn có thể làm cạn connection pool, kéo dài hàng đợi hoặc gây lỗi cho người dùng.

Trong DEVOPS_ALERTING_STRATEGY, mục tiêu là phân biệt biến động có nguyên nhân hợp lệ với dấu hiệu dịch vụ đang mất khả năng phục vụ. Cần bổ sung ngữ cảnh sự kiện vào việc đánh giá baseline và ngưỡng thích nghi, đồng thời giữ các guardrail về SLI/SLO, saturation và tác động người dùng. Sự kiện tải hợp lệ có thể thay đổi cách diễn giải tín hiệu capacity; nó không được dùng làm lý do tắt mọi cảnh báo của service.

## 1. Thế nào là sự kiện tải hợp lệ?

Sự kiện tải hợp lệ là một hoạt động đã biết, có nguồn gốc và phạm vi có thể xác minh, dự kiến làm thay đổi nhu cầu hoặc mô hình sử dụng dịch vụ trong một khoảng thời gian. Ví dụ:

- Marketing chạy chiến dịch hoặc phát hành mã giảm giá làm traffic website tăng.
- Mở bán vé, mở đăng ký học hoặc công bố kết quả khiến nhiều người truy cập cùng lúc.
- Batch job cuối ngày, đối soát, tính lương hoặc xử lý báo cáo tạo tải nền có lịch.
- Một đợt migration, reindex hoặc backfill dữ liệu được phê duyệt.
- Một buổi livestream hoặc thông báo sản phẩm tạo ra traffic tập trung theo thời điểm.
- Một đợt rollout hoặc load test đã được lên kế hoạch và giới hạn trong môi trường xác định.

Để được coi là hợp lệ, sự kiện cần có chủ sở hữu, thời gian bắt đầu/kết thúc, service và region liên quan, dự báo tải, nguồn xác nhận và kế hoạch capacity. Một traffic spike chỉ được phát hiện từ metrics nhưng không có nguồn xác minh không nên tự động được gắn nhãn “planned event”. Traffic từ bot, abuse, credential stuffing hoặc retry storm có thể tạo lưu lượng lớn nhưng không phải nhu cầu hợp lệ.

## 2. Phân biệt tải hợp lệ với dịch vụ khỏe

Hai câu hỏi phải được trả lời độc lập:

1. **Nhu cầu có hợp lệ và đã được dự kiến không?** Kiểm tra event calendar, lịch batch, change record, traffic source, owner và phạm vi.
2. **Dịch vụ có đang xử lý nhu cầu đó an toàn không?** Kiểm tra success rate, latency, SLO burn, saturation, queue age, dependency và headroom.

Một sự kiện có thể hợp lệ nhưng làm dịch vụ quá tải. Ví dụ, đợt mở bán vé được phê duyệt khiến traffic tăng gấp năm lần, nhưng database pool cạn và tỷ lệ thanh toán thất bại tăng. Đây là sự cố cần page dù nguyên nhân tải là hợp lệ.

Ngược lại, CPU tăng lên 85% trong lúc chiến dịch diễn ra có thể chỉ là mức sử dụng dự kiến nếu p95 latency, error ratio và queue age vẫn ổn định, autoscaling còn headroom và không có giới hạn tài nguyên sắp chạm. Tín hiệu này vẫn có thể cần ghi nhận hoặc theo dõi capacity, nhưng không nhất thiết phải đánh thức người trực.

## 3. Tách cảnh báo nhu cầu, capacity và tác động dịch vụ

Không nên dùng một alert duy nhất để diễn đạt ba vấn đề khác nhau:

| Nhóm tín hiệu | Câu hỏi | Ví dụ | Phản ứng thường phù hợp |
|---|---|---|---|
| Demand/load | Lượng công việc đến có thay đổi bất thường không? | Request rate, event count, batch arrival rate, concurrency | Thông tin hoặc capacity watch nếu tải hợp lệ |
| Capacity/saturation | Hệ thống còn đủ năng lực xử lý không? | CPU throttling, pool waiters, queue age, disk/network saturation | Ticket hoặc page tùy mức bão hòa và tốc độ suy giảm |
| User impact / SLO | Người dùng có đang nhận kết quả chậm, lỗi hoặc sai không? | Error ratio, p95/p99, transaction success, SLO burn rate | Page theo urgency và impact, kể cả khi event hợp lệ |

Demand tăng là nguyên nhân hoặc bối cảnh. Capacity saturation là dấu hiệu hệ thống gần hoặc đã chạm giới hạn. User impact là kết quả cần bảo vệ. Alert routing nên giữ ba lớp này tách biệt để một event label không vô tình che cảnh báo quan trọng.

## 4. Xác minh sự kiện trước khi dùng làm ngữ cảnh cảnh báo

Nguồn xác nhận sự kiện có thể là change management, event calendar, marketing campaign system, scheduler, batch orchestration hoặc workflow nội bộ. Bản ghi sự kiện nên có:

| Trường | Mục đích |
|---|---|
| `event_ref` | ID tham chiếu ổn định trong hệ thống quản lý sự kiện |
| `event_type` | Campaign, batch, migration, launch, load test... |
| `owner_team` | Đội chịu trách nhiệm về kế hoạch và phản ứng |
| `services` | Danh sách service bị tác động hoặc dự kiến tăng tải |
| `regions` | Phạm vi region/cluster được phép |
| `starts_at` / `ends_at` | Cửa sổ dự kiến theo UTC |
| `expected_load_profile` | Request rate, concurrency, job arrival hoặc mức tăng dự kiến |
| `capacity_plan` | Replica, quota, pool, queue và headroom đã chuẩn bị |
| `approval_ref` | Change/approval reference nếu cần |
| `fallback_contact` | Người/đội liên hệ khi tải vượt kế hoạch |
| `confidence` | Mức độ chắc chắn của dự báo hoặc nguồn xác nhận |

Chỉ event có trạng thái được phê duyệt và còn trong cửa sổ hiệu lực mới được dùng làm context. Event hết hạn phải tự chuyển inactive; không giữ nhãn planned load vô thời hạn. Nếu nguồn event calendar không truy cập được hoặc dữ liệu stale, trạng thái phải là `unknown`, không mặc định sự kiện vẫn hợp lệ.

## 5. Chọn baseline phù hợp với loại tải

Baseline là mô tả mức hoạt động bình thường hoặc kỳ vọng trong một bối cảnh cụ thể. Baseline tốt phải so sánh những khoảng thời gian tương đương, thay vì lấy một con số trung bình chung cho mọi giờ và mọi ngày.

| Mẫu tải | Baseline phù hợp | Vì sao |
|---|---|---|
| API có traffic theo giờ làm việc | Cùng giờ trong các ngày làm việc tương đương | Tránh so giờ cao điểm với ban đêm |
| Website có chu kỳ theo thứ trong tuần | Cùng thứ và khung giờ của vài tuần trước | Cuối tuần và ngày làm việc có hành vi khác nhau |
| Batch job chạy cuối tháng | Các kỳ cuối tháng tương tự và cùng giai đoạn job | Không so tải đối soát cuối tháng với ngày thường |
| Campaign có quy mô đã biết | Event-specific forecast và dữ liệu các campaign tương tự | Nhu cầu có thể khác hẳn baseline thông thường |
| Service mới hoặc mới đổi kiến trúc | SLO/capacity model, canary và peer service tương đương | Lịch sử ngắn chưa đủ để học baseline ổn định |
| Traffic theo mùa hoặc ngày lễ | Các mùa/ngày lễ tương đồng, có điều chỉnh xu hướng | Mẫu lịch sử ngắn có thể không đại diện |

Không gộp dữ liệu giữa các region, route hoặc tenant tier có hành vi khác nhau nếu điều đó làm baseline sai lệch. Một region lớn có thể che spike ở region nhỏ; một API write có thể có profile khác API read.

## 6. Độ dài cửa sổ lịch sử và seasonality

Lookback window cần đủ dài để bao phủ chu kỳ lặp, nhưng không dài tới mức baseline không theo kịp thay đổi thật của hệ thống.

- **Vài giờ đến vài ngày:** phản ứng nhanh với thay đổi mới, nhưng dễ bị nhiễu bởi một sự cố gần đây hoặc một ngày bất thường.
- **Hai đến bốn tuần:** có thể bao phủ chu kỳ theo thứ trong tuần; phù hợp khi hành vi tuần tương đối ổn định.
- **Nhiều tháng:** hữu ích cho xu hướng theo tháng, ngày lương hoặc mùa vụ, nhưng phải xử lý drift và thay đổi kiến trúc.
- **Các sự kiện tương tự:** dùng lịch sử campaign hoặc batch có cùng loại, quy mô và giai đoạn thay vì toàn bộ dữ liệu calendar.

Một baseline cho giờ 10:00 thứ Hai nên so với các giờ 10:00 của những ngày thứ Hai tương đương. So sánh trực tiếp với trung bình 24 giờ có thể làm traffic hợp lệ trông như bất thường chỉ vì có chu kỳ ngày/đêm.

Với batch job, baseline nên so sánh từng phase: start-up, scan, transform, write và drain. Job có thể tạo burst CPU ở giai đoạn transform nhưng queue age hoặc thời gian hoàn tất mới là tín hiệu phản ánh rủi ro nghiệp vụ.

## 7. Sử dụng baseline theo thời điểm tương đương

Với metric có chu kỳ tuần, truy vấn `offset 1w` có thể so sánh giá trị hiện tại với cùng thời điểm tuần trước. Ví dụ:

```promql
service:request_rate:rate5m
```

So sánh cùng thời điểm tuần trước:

```promql
service:request_rate:rate5m
/
clamp_min(service:request_rate:rate5m offset 1w, 1e-6)
```

Đây là phép so sánh một tuần, hữu ích như tín hiệu đơn giản nhưng dễ bị ảnh hưởng bởi một tuần có sự kiện bất thường. Trong dashboard, có thể hiển thị nhiều chuỗi lịch sử với `offset 1w`, `offset 2w`, `offset 3w` và `offset 4w`, sau đó tính median/quantile bằng recording rule hoặc phép biến đổi được kiểm soát. Không nên gọi trung bình toàn bộ 28 ngày là baseline cùng giờ trong tuần: cửa sổ đó chứa cả giờ cao điểm lẫn giờ thấp điểm.

Ví dụ một biểu thức baseline thô cho metric không có seasonality mạnh:

```promql
quantile_over_time(
  0.5,
  service:request_rate:rate5m[14d] offset 1d
)
```

Biểu thức trên lấy median của lịch sử trong cửa sổ 14 ngày kết thúc một ngày trước; nó không tự lọc cùng weekday/hour. Chỉ dùng khi metric đã được chuẩn hóa hoặc khi chu kỳ trong cửa sổ không gây sai lệch lớn. Với seasonality rõ, hãy xây baseline theo slot thời gian tương đương hoặc dùng model/recording rule chuyên biệt.

## 8. Dùng thống kê robust thay cho trung bình đơn giản

Một spike ngắn hoặc incident cũ có thể kéo trung bình lên và làm baseline quá rộng. Median và median absolute deviation (MAD) ít nhạy với outlier hơn:

\[
\text{Median} = \operatorname{median}(x_1, x_2, \ldots, x_n)
\]

\[
\text{MAD} = \operatorname{median}(|x_i - \text{Median}(x)|)
\]

Với metric mà giá trị cao là bất thường, ngưỡng thống kê tham khảo có thể là:

\[
T_{upper} = \text{Median} + k \times 1.4826 \times \text{MAD}
\]

Hệ số 1.4826 là hệ số scale MAD để xấp xỉ độ lệch chuẩn khi dữ liệu gần phân phối chuẩn. `k` cần được hiệu chỉnh theo false positive budget, loại metric và mức độ quan trọng của service. Dữ liệu request rate thường lệch phải hoặc có phân phối theo mùa; không nên mặc định mô hình chuẩn phù hợp.

Các lựa chọn khác gồm percentile lịch sử, EWMA, Holt-Winters hoặc model dự báo theo seasonality. Phương pháp phức tạp hơn không tự động tốt hơn: phải kiểm tra độ ổn định, khả năng giải thích, độ trễ cập nhật và tác động khi dữ liệu thiếu.

## 9. Baseline phải có giới hạn an toàn

Baseline thích nghi giúp nhận ra mức hoạt động kỳ vọng, nhưng không được phép tự nâng mọi ngưỡng khi tải tăng liên tục. Dùng hai lớp:

1. **Adaptive threshold:** phát hiện độ lệch so với baseline của bối cảnh hiện tại.
2. **Hard guardrail:** giới hạn cố định hoặc theo SLO/capacity đã phê duyệt, không tự nới theo lịch sử.

Ví dụ với CPU, có thể theo dõi deviation so với baseline trong event nhưng vẫn giữ ngưỡng saturation cứng, CPU throttling, queue age và user-impact alerts. Với latency, ngưỡng SLO vẫn phải được giữ; không để p95 tăng gấp đôi trong campaign rồi model học rằng latency cao là bình thường.

Với metric có giá trị cao là xấu, ngưỡng thích nghi có thể được giới hạn trên bởi hard cap. Với metric có giá trị thấp là xấu, cần guardrail dưới. Công thức cụ thể tùy metric; quan trọng là baseline không được ghi đè mục tiêu SLO hoặc giới hạn an toàn.

## 10. Không học baseline từ dữ liệu bị nhiễm sự cố

Nếu model cập nhật baseline liên tục trong lúc service bị lỗi, nó có thể học outage thành trạng thái bình thường. Cần xác định dữ liệu nào được phép đưa vào training/update:

- Loại bỏ khoảng thời gian incident đã xác nhận hoặc SLO violation nghiêm trọng.
- Đánh dấu maintenance, load test, migration và event bất thường.
- Không đưa dữ liệu từ rollout lỗi hoặc một region đang degraded vào baseline khỏe.
- Giữ lại dữ liệu event hợp lệ riêng nếu muốn xây event-specific profile, nhưng chỉ khi event đó đáp ứng SLO và không bị saturation nguy hiểm.
- Có quy trình review khi baseline thay đổi đột ngột hoặc tăng liên tục.
- Lưu version/model window để có thể giải thích vì sao ngưỡng thay đổi.

Không xóa mọi spike khỏi lịch sử một cách tự động. Một spike có thể là nhu cầu thật và hữu ích cho capacity planning. Hãy phân loại dữ liệu thành normal, planned event, incident, maintenance và unknown; mỗi loại có chính sách sử dụng riêng.

## 11. Đánh giá tải hợp lệ bằng dự báo và tải thực tế

Event plan thường có forecast, nhưng actual load có thể khác. So sánh:

- Actual request rate/concurrency với forecast theo từng giai đoạn.
- Arrival rate với completion rate của worker/queue.
- CPU/memory/network utilization với capacity plan.
- Autoscaling desired replicas với ready replicas và thời gian scale-up.
- Database connection usage với pool limit và database capacity.
- Error ratio, p95/p99 latency và business success với SLO.
- Traffic distribution giữa region/AZ với kế hoạch routing.

Nếu actual load cao hơn forecast đáng kể, event vẫn có thể hợp lệ nhưng kế hoạch capacity không còn đúng. Tạo cảnh báo về forecast deviation và headroom. Nếu actual load thấp hơn forecast nhưng error ratio tăng, có thể nguyên nhân nằm ở dependency hoặc regression thay vì quá tải.

### Ví dụ

Một chiến dịch dự kiến 20.000 request/phút nhưng thực tế đạt 35.000. CPU đạt 90%, autoscaler đã tăng replica nhưng chỉ một nửa replica mới Ready. Queue age tăng và p95 latency tiến gần SLO. Event là hợp lệ, nhưng năng lực mở rộng không theo kịp. Cần page owner nếu SLO hoặc deadline bị đe dọa, đồng thời xử lý autoscaling/capacity.

## 12. Phân loại alert trong lúc event diễn ra

Một ma trận phản ứng tham khảo:

| Event context | Resource signal | User impact/SLO | Phân loại và hành động |
|---|---|---|---|
| Đã xác minh | CPU cao nhưng headroom còn, queue ổn định | SLI bình thường | Informational/capacity watch; không page |
| Đã xác minh | CPU/pool tăng và headroom giảm | SLI vẫn bình thường | Ticket hoặc warning có owner, theo dõi sát |
| Đã xác minh | Queue age tăng, autoscaling không theo kịp | Deadline nghiệp vụ sắp bị lỡ | Page theo urgency của hành trình/job |
| Đã xác minh | Pool cạn hoặc dependency bão hòa | Error ratio/latency vi phạm SLO | Page dù event hợp lệ |
| Chưa xác minh | Traffic spike, nguồn không rõ | SLI bắt đầu xấu | Không gắn nhãn planned; điều tra như bất thường |
| Đã kết thúc | Resource vẫn cao hoặc queue chưa drain | SLI chưa phục hồi | Tiếp tục cảnh báo; event hết hạn không miễn trừ alert |
| Đã xác minh | Actual load vượt xa forecast | SLI chưa vi phạm nhưng headroom gần hết | Capacity warning/ticket; nâng mức nếu tốc độ suy giảm tăng |

## 13. Tạo event context có thời hạn

Một event context metric có thể cho biết service/region đang trong cửa sổ tải đã được phê duyệt. Ví dụ:

```text
planned_load_event_active{
  service="checkout",
  region="region-a",
  event_class="campaign",
  owner_team="checkout-oncall"
} 1
```

Metric chỉ mang metadata không nhạy cảm; không cần đưa event ID có cardinality cao vào mọi time series. Event reference và chi tiết forecast có thể lưu trong annotation hoặc hệ thống event catalog.

Quy tắc cho event context:

- Chỉ phát `1` sau khi event được xác minh/phê duyệt và đã tới `starts_at`.
- Tự chuyển về `0` sau `ends_at` cộng grace period đã định nghĩa.
- Có metric freshness hoặc event source health để phát hiện context stale.
- Phạm vi service/region phải khớp chính xác; không gắn toàn module khi chỉ một region có event.
- Event overlap cần được xử lý rõ; một event kết thúc không được tắt context của event khác còn hiệu lực.
- Không cho application tự khai báo event context từ request header hoặc label do client kiểm soát.

Nếu event catalog không truy cập được, không tự động nới threshold. Hãy giữ hard guardrail và dùng trạng thái context `unknown`.

## 14. Dùng event context để hạ mức cảnh báo capacity, không che user impact

Có thể phân loại một tín hiệu tài nguyên cao trong event thành cảnh báo thông tin khi các điều kiện sức khỏe khác vẫn tốt. Ví dụ PromQL minh họa:

```promql
(
  service:cpu_utilization:ratio > 0.85
)
and on (service, region)
(
  planned_load_event_active == 1
)
and on (service, region)
(
  service:error_ratio:rate5m < 0.01
)
and on (service, region)
(
  service:p95_latency_seconds:rate5m < 0.5
)
and on (service, region)
(
  service:queue_oldest_age_seconds < 30
)
```

Đây là ví dụ tạo tín hiệu “CPU cao trong event nhưng service hiện vẫn đáp ứng”. Có thể route tới dashboard/capacity watch hoặc ticket theo policy. Tên recording rule và label phải được định nghĩa nhất quán.

Cảnh báo user impact cần tồn tại độc lập, không phụ thuộc `planned_load_event_active`:

```promql
(
  service:error_ratio:rate5m > 0.02
)
or
(
  service:p95_latency_seconds:rate5m > 1
)
or
(
  service:queue_oldest_age_seconds > 120
)
```

Trong production, nên tách các alert theo SLI và urgency, dùng multi-window/burn-rate cho SLO, thêm `for` và sample-volume guard phù hợp. Các con số ở đây chỉ minh họa. Không thêm điều kiện `unless planned_load_event_active` vào page SLO để bỏ qua lỗi trong event. Tải hợp lệ không làm giảm quyền được phục vụ của người dùng.

## 15. Dùng inhibition và grouping đúng phạm vi

Grouping có thể gộp nhiều instance cùng một event/service/region để giảm notification lặp. Chọn nhãn phản ánh cùng owner và hành động; tránh group hai region có capacity, dependency hoặc owner khác nhau.

Inhibition chỉ nên chặn cảnh báo con khi có cảnh báo cấp cao hơn đại diện cho cùng một nguyên nhân và cùng failure domain. Ví dụ, alert “CPU high on pod” có thể bị inhibit bởi alert “node saturation” nếu node-level incident đã được xác nhận. Không inhibit alert SLO, business failure hoặc queue deadline chỉ vì event context đang active.

Silence chỉ dùng cho một phạm vi đã biết, có owner, lý do và thời hạn. Một event calendar không nên tự tạo silence rộng cho toàn service. Nếu cần suppression có thời hạn cho một tín hiệu noise cụ thể, phải giữ alert độc lập về user impact và có kiểm tra sau event.

## 16. Tránh baseline bị ảnh hưởng bởi event kéo dài hoặc thay đổi mô hình

Một campaign kéo dài nhiều ngày có thể khiến rolling baseline dần tăng. Nếu không kiểm soát, hệ thống sẽ coi tải event là normal lâu dài và bỏ lỡ suy giảm capacity sau đó.

Các biện pháp:

- Dùng event-specific baseline riêng, không ghi đè baseline normal.
- Giới hạn thời gian event profile được dùng và yêu cầu owner xác nhận khi gia hạn.
- Giữ baseline normal để so sánh sau event và capacity planning.
- Theo dõi drift: baseline tăng liên tục, median/MAD thay đổi mạnh hoặc forecast error tăng.
- Không update model từ dữ liệu trong incident hoặc khi SLO burn vượt giới hạn.
- Sau event, kiểm tra queue drain, resource recovery và latency trước khi đánh dấu kết thúc.
- Nếu traffic pattern thay đổi bền vững do sản phẩm phát triển, tạo baseline version mới có review thay vì âm thầm học theo từng phút.

## 17. Xử lý low traffic và sample size

Khi traffic thấp, một vài request lỗi có thể làm error ratio dao động mạnh. Một tỷ lệ 50% từ 2 request không tương đương 50% từ 20.000 request. Cần có sample-volume guard, confidence interval hoặc cửa sổ dài hơn để tránh false positive.

Tuy nhiên, không để minimum traffic làm mất cảnh báo cho giao dịch quan trọng. Một hành trình ít request nhưng có tác động lớn, như xác thực admin hoặc giao dịch giá trị cao, cần SLI/business signal riêng. Synthetic probe cũng giúp phát hiện lỗi khi traffic tự nhiên thấp.

Baseline của metric count cần xem phân phối và exposure. So sánh số request tuyệt đối giữa hai ngày có thời lượng hoặc số người dùng khác nhau có thể sai; dùng rate per second, per active user hoặc per eligible transaction khi phù hợp.

## 18. Dashboard cho sự kiện tải hợp lệ

Một dashboard event-aware nên có bốn khu vực:

1. **Event context:** event ref, owner, approval, start/end, event class, expected load profile và trạng thái nguồn calendar.
2. **Demand vs forecast:** actual request rate/concurrency, arrival rate, campaign phase, traffic source và forecast deviation.
3. **Capacity/headroom:** CPU/throttling, memory, pool usage, queue depth/age, autoscaler desired/ready replicas, database/storage/network limits.
4. **Service health:** success/error ratio, p95/p99, business completion, SLO burn rate, synthetic checks và dependency health.

Tất cả panel cần cùng timezone, phạm vi service/region và time range. Đánh dấu event start/end, deployment, scale action và incident trên timeline. Dashboard phải hiển thị khi event metadata stale hoặc không có dữ liệu; không để panel trống trông giống như “không có event”.

## 19. Runbook trước, trong và sau sự kiện

### Trước sự kiện

1. Xác minh event owner, thời gian, service, region và approval.
2. Chọn baseline thường ngày và baseline event tương tự; ghi rõ forecast cùng độ tin cậy.
3. Kiểm tra SLO, capacity, autoscaling, quota, database pool, queue và dependency.
4. Chuẩn bị dashboard, synthetic probe, escalation contact và fallback.
5. Chạy load test hoặc rehearsal trong phạm vi được phê duyệt.
6. Xác nhận alert routing: demand/capacity warning tới owner, user-impact page vẫn hoạt động.

### Trong sự kiện

1. So sánh actual load với forecast theo từng giai đoạn.
2. Theo dõi SLI/SLO, saturation, queue age, autoscaling readiness và dependency.
3. Phân biệt traffic tăng hợp lệ với nguồn bất thường hoặc abuse.
4. Nâng cấp phản ứng nếu user impact, deadline hoặc hard guardrail bị vi phạm.
5. Ghi nhận scale action, traffic shift, threshold adjustment và người phê duyệt.
6. Không gia hạn event context nếu không có xác nhận owner.

### Sau sự kiện

1. Xác nhận event window kết thúc và context tự hết hiệu lực.
2. Theo dõi queue drain, retry backlog, resource recovery và SLI.
3. Khôi phục threshold/route theo policy; không giữ suppression cũ.
4. Xác minh alert firing/resolved đúng và không còn metric context stale.
5. So sánh forecast với actual, ghi nhận bottleneck và capacity gap.
6. Cập nhật baseline event-specific có review; không đưa incident data vào baseline khỏe.

## 20. Những lỗi thường gặp

- **Tắt toàn bộ alert trong campaign:** che cả lỗi checkout và SLO violation.
- **Coi event được duyệt là event an toàn:** bỏ qua việc capacity có thể không đủ.
- **Dùng baseline chung cho mọi giờ:** tạo false positive theo seasonality.
- **Học baseline trong lúc outage:** dần coi trạng thái degraded là bình thường.
- **Dùng event label không xác thực:** traffic bất thường tự khai báo là planned load.
- **Không có expiry cho event context:** suppression tồn tại sau khi event kết thúc.
- **Gộp nhiều region vào một baseline:** che sự cố cục bộ hoặc chênh lệch tải.
- **Chỉ nhìn CPU:** bỏ qua pool wait, queue age, database latency hoặc business failure.
- **Chỉ nhìn error ratio:** sample size thấp làm tỷ lệ dao động và che giao dịch hiếm nhưng quan trọng.
- **Không kiểm tra forecast deviation:** actual load vượt xa kế hoạch nhưng không được nhận diện.
- **Không khôi phục threshold sau event:** ngưỡng được nới lâu dài mà không có review.
- **Dùng silence thay cho event context:** mất audit, owner và khả năng phân biệt suppression với alert đã resolved.

## 21. Kiểm thử kiểm soát báo động giả trong event

Kiểm thử cần xác nhận cả false positive được giảm và cảnh báo sự cố thật vẫn phát:

1. **Campaign hợp lệ, service khỏe:** tăng traffic trong môi trường thử; xác nhận demand/capacity informational xuất hiện, page không bị kích hoạt chỉ do request rate tăng.
2. **Campaign hợp lệ nhưng CPU cao:** xác nhận alert capacity có context event và hard saturation guardrail vẫn hoạt động.
3. **Campaign hợp lệ gây SLO violation:** làm p95/error ratio vượt ngưỡng; xác nhận page vẫn được gửi dù event active.
4. **Forecast bị vượt:** actual load cao hơn dự kiến; xác nhận forecast-deviation alert và owner được thông báo.
5. **Event chưa được phê duyệt:** phát hiện traffic spike không có event context; xác nhận hệ thống không tự gắn planned status.
6. **Event hết hạn:** giữ metric tải cao sau `ends_at`; xác nhận context chuyển inactive và alert trở lại logic bình thường.
7. **Event metadata stale:** dừng nguồn calendar; xác nhận context thành unknown và threshold không tự nới.
8. **Event overlap:** chạy hai event có phạm vi khác nhau; xác nhận event kết thúc không tắt context còn hiệu lực.
9. **Batch job kéo dài:** làm queue age tăng vượt deadline; xác nhận page theo business impact dù job có lịch hợp lệ.
10. **Retry storm/abuse:** tạo traffic tăng không có nguồn event; xác nhận được phân loại là bất thường.
11. **Low sample volume:** tạo vài request lỗi; xác nhận sample guard hoạt động nhưng synthetic/business-critical check vẫn phát hiện lỗi.
12. **Baseline contamination:** đưa khoảng incident vào dữ liệu thử; xác nhận training pipeline loại trừ hoặc gắn nhãn, không học incident thành normal.
13. **Regional imbalance:** chỉ một region nhận spike; xác nhận baseline và event context không lan sang vùng khác.
14. **Recovery:** kết thúc event và phục hồi SLI; xác nhận threshold, route và event dashboard trở về trạng thái chuẩn.

Sau diễn tập, đo số page không cần hành động, số SLO incident bị suppression nhầm, forecast error, queue deadline miss, số event context stale, tỷ lệ event có owner và thời gian khôi phục cấu hình sau event. Mục tiêu là giảm page do tải dự kiến trong khi không tăng số sự cố người dùng bị bỏ sót.

## 22. Mẫu đặc tả sự kiện tải và chính sách alert

```text
Event reference / event type:
Owner team / approver / fallback contact:
Service / environment / region:
StartsAt / EndsAt (UTC):
Nguồn xác nhận và trạng thái approval:
Expected request rate / concurrency / job arrival:
Các phase và forecast theo thời gian:
Baseline normal được dùng để so sánh:
Event-specific baseline và dữ liệu tham chiếu:
Forecast confidence / sai số chấp nhận:
Capacity plan / headroom / autoscaling readiness:
Database, pool, queue và dependency limits:
SLI/SLO hard guardrails không được nới:
Resource thresholds được phân loại lại:
Alert demand / capacity / user impact:
Routing và escalation owner:
Điều kiện nâng mức hoặc page:
Event context expiry và cách xử lý stale metadata:
Dashboard, runbook và synthetic probes:
Kế hoạch kết thúc event và khôi phục threshold:
Kịch bản kiểm thử và kết quả:
Review forecast, bottleneck và follow-up:
```

Trước khi cho event context tác động tới alerting, hãy xác minh nguồn sự kiện và owner; chọn baseline cùng chu kỳ, cùng service/region và cùng loại tải; tách demand khỏi capacity và user impact; giữ SLO cùng hard guardrail; đặt thời hạn cho context; loại incident khỏi dữ liệu học; và kiểm thử rằng page vẫn được gửi khi người dùng bị ảnh hưởng. Một sự kiện tải hợp lệ giúp giải thích vì sao hệ thống bận hơn bình thường, nhưng chỉ bằng chứng về sức khỏe dịch vụ mới cho biết người dùng có đang được phục vụ an toàn hay không.
