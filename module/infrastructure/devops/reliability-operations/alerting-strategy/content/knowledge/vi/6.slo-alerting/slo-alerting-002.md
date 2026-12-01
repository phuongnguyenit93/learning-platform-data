# Tính tỷ lệ sự kiện tốt, sự kiện xấu và tổng sự kiện hợp lệ

Trong **DEVOPS_ALERTING_STRATEGY**, cảnh báo theo SLO cần dựa trên một phép đo có định nghĩa rõ ràng và phản ánh trải nghiệm người dùng. Với SLI dạng sự kiện (event-based SLI), ta đếm các sự kiện hợp lệ trong phạm vi đã chọn, phân loại từng sự kiện là **tốt (good)** hoặc **xấu (bad)**, rồi tính tỷ lệ từ các số đếm đó.

Ba đại lượng này phải nhất quán:

- **Sự kiện tốt (good event):** một sự kiện hợp lệ đáp ứng tiêu chí chất lượng đã cam kết, ví dụ yêu cầu thành công và hoàn tất trong giới hạn độ trễ.
- **Sự kiện xấu (bad event):** một sự kiện hợp lệ không đáp ứng tiêu chí đó, ví dụ yêu cầu lỗi, timeout hoặc phản hồi chậm hơn ngưỡng SLO.
- **Tổng sự kiện hợp lệ (total eligible events):** số sự kiện thuộc phạm vi SLI và có thể được phân loại theo quy tắc đã thống nhất. Với mô hình hai kết quả loại trừ lẫn nhau, tổng này bằng số sự kiện tốt cộng số sự kiện xấu.

Không thể tính một tỷ lệ SLI đáng tin cậy nếu chưa thống nhất sự kiện nào được đếm, sự kiện nào bị loại khỏi phạm vi và điều kiện nào quyết định kết quả tốt hay xấu.

## 1. Chọn đơn vị sự kiện trước khi đếm

Một sự kiện là một đơn vị quan sát mà SLI muốn đánh giá. Tùy dịch vụ, đơn vị đó có thể là:

- Một yêu cầu HTTP hoặc RPC tới API.
- Một giao dịch thanh toán hoặc một lần hoàn tất quy trình nghiệp vụ.
- Một thông điệp được xử lý trong hệ thống hàng đợi.
- Một tác vụ batch hoặc một bản ghi cần xử lý đúng hạn.
- Một lần thực hiện thao tác quan trọng của người dùng.

Đơn vị phải gắn với điều người dùng hoặc nghiệp vụ quan tâm. Nếu SLI đo khả năng hoàn tất thanh toán, việc đếm từng lần gọi nội bộ tới cơ sở dữ liệu có thể làm sai mẫu số: một thanh toán có thể phát sinh nhiều lời gọi nhưng người dùng chỉ thực hiện một giao dịch. Ngược lại, nếu mục tiêu là độ tin cậy của API, mỗi yêu cầu hợp lệ có thể là một sự kiện phù hợp.

Trước khi triển khai, hãy ghi rõ:

1. **Tên sự kiện:** ví dụ `checkout_attempt`, `api_request` hoặc `message_processing`.
2. **Điểm bắt đầu và kết thúc:** thời điểm nào tạo ra một sự kiện và khi nào có thể xác định kết quả cuối cùng.
3. **Phạm vi:** dịch vụ, môi trường, endpoint, tenant, vùng hoặc luồng nghiệp vụ nào được tính.
4. **Khóa định danh:** cách nhận biết một sự kiện để tránh đếm trùng khi gửi lại telemetry hoặc xử lý retry.
5. **Thời điểm ghi nhận:** dùng thời gian sự kiện xảy ra hay thời gian dữ liệu được thu thập; cần có quy tắc nhất quán cho dữ liệu đến trễ.

Đừng thay đổi đơn vị đếm giữa tử số và mẫu số. Nếu tử số đếm giao dịch còn mẫu số đếm số lần gọi API, tỷ lệ tính được không còn mang ý nghĩa rõ ràng.

## 2. Xác định sự kiện hợp lệ và sự kiện ngoài phạm vi

Sự kiện hợp lệ là sự kiện thuộc phạm vi SLI, đại diện cho hoạt động cần đo và có đủ dữ liệu để xác định kết quả. Ví dụ, với SLI cho yêu cầu API production, một yêu cầu thực của người dùng tới endpoint được cam kết có thể là sự kiện hợp lệ.

Một số sự kiện có thể được loại khỏi phạm vi nếu quy tắc SLI đã nêu rõ:

- Yêu cầu từ môi trường development, test hoặc staging khi SLO chỉ áp dụng cho production.
- Health check nội bộ, probe của bộ cân bằng tải hoặc synthetic check nếu chúng được đo bằng SLI riêng.
- Request không thuộc endpoint hoặc loại giao dịch nằm trong cam kết SLO.
- Bản ghi trùng lặp do gửi lại telemetry, được nhận diện bằng event ID ổn định.
- Dữ liệu hỏng, thiếu định danh hoặc không có timestamp hợp lệ khiến không thể xác định sự kiện.

Việc loại trừ phải dựa trên định nghĩa phạm vi và được áp dụng nhất quán. Không loại một yêu cầu chỉ vì nó trả về 5xx, timeout, lỗi dependency hoặc bị xử lý chậm: đó có thể chính là sự kiện xấu mà SLI cần ghi nhận. Cũng không nên loại các sự kiện lỗi sau khi đã nhìn thấy kết quả, vì điều đó làm đẹp tỷ lệ một cách giả tạo.

Phân biệt **sự kiện ngoài phạm vi** với **sự kiện hợp lệ nhưng thất bại**. Ví dụ, một request kiểm tra sức khỏe nội bộ có thể ngoài phạm vi; một request thanh toán thật bị timeout vẫn là sự kiện hợp lệ và phải được phân loại là bad.

Nếu dữ liệu thiếu trường kết quả hoặc không phân loại được, hãy đếm riêng thành `unclassified` hoặc `invalid_telemetry` để phát hiện lỗi đo lường. Không âm thầm bỏ chúng khỏi báo cáo. Trước khi công bố SLI, cần xử lý hoặc giải thích phần chưa phân loại; nếu không, tỷ lệ good/bad có thể bị sai lệch.

## 3. Định nghĩa điều kiện good và bad

Mỗi sự kiện hợp lệ phải được gán đúng một kết quả trong mô hình hai trạng thái:

- `good`: đáp ứng đầy đủ tiêu chí chất lượng.
- `bad`: vi phạm ít nhất một tiêu chí chất lượng.

Hai nhóm phải **loại trừ lẫn nhau** và **bao phủ toàn bộ sự kiện hợp lệ**. Một sự kiện không được đồng thời cộng vào good và bad, cũng không được biến mất khỏi cả hai nhóm.

Ví dụ với SLI cho yêu cầu API:

| Điều kiện của một request hợp lệ | Kết quả | Giải thích |
|---|---|---|
| Phản hồi thành công và độ trễ không vượt 500 ms | Good | Đáp ứng cả điều kiện sẵn sàng và độ trễ |
| Phản hồi 5xx | Bad | Dịch vụ không xử lý thành công yêu cầu |
| Timeout | Bad | Người dùng không nhận được kết quả trong giới hạn cho phép |
| Phản hồi 200 nhưng mất 1.200 ms | Bad | Thành công về HTTP nhưng vi phạm mục tiêu độ trễ |
| Phản hồi lỗi và đồng thời vượt ngưỡng độ trễ | Bad một lần | Một sự kiện vi phạm nhiều tiêu chí vẫn chỉ được đếm một lần trong mô hình good/bad |
| Request test bị loại theo phạm vi SLI | Ngoài mẫu số | Không phải sự kiện production mà SLO đang đo |

Với SLI kết hợp availability và latency, có thể định nghĩa:

```text
good = request hợp lệ AND response thành công AND latency <= 500 ms
bad  = request hợp lệ AND NOT good
```

Điều kiện thực tế phải phản ánh hợp đồng của dịch vụ. Ví dụ, một số redirect có thể được coi là thành công, một số mã 4xx có thể phản ánh lỗi đầu vào của người dùng hoặc lỗi xác thực thuộc trách nhiệm dịch vụ. Không nên mặc định mọi mã 2xx đều là good nếu nội dung trả về vẫn có thể sai hoặc giao dịch chưa hoàn tất.

### Xử lý retry và thao tác nhiều bước

Chọn một cấp độ đếm và duy trì nó nhất quán:

- Nếu đo trải nghiệm cuối cùng của người dùng, có thể đếm một thao tác logic. Một lần gọi nội bộ thất bại nhưng retry thành công trước khi người dùng hết thời gian chờ có thể được tính là good, nếu thao tác cuối cùng đáp ứng tiêu chí SLI.
- Nếu đo độ tin cậy của từng lần gọi API, mỗi attempt là một sự kiện. Những attempt lỗi phải được tính là bad theo định nghĩa đó, kể cả khi một attempt sau thành công.
- Với quy trình nhiều bước, hãy xác định liệu SLI đo từng bước hay toàn bộ giao dịch. Không trộn hai cấp độ trong cùng một tỷ lệ.

Retry không được tạo ra sự kiện mới ngoài ý muốn hoặc làm đếm trùng một giao dịch logic. Dùng event ID hoặc correlation ID phù hợp để phân biệt lần thử và thao tác nghiệp vụ.

## 4. Công thức tính tỷ lệ

Ký hiệu:

- (G): số sự kiện tốt.
- (B): số sự kiện xấu.
- (T): tổng số sự kiện hợp lệ.

Với mô hình hai trạng thái đã phân loại đầy đủ:

\[
T = G + B
\]

Tỷ lệ sự kiện tốt (good event ratio):

\[
\text{Good ratio} = \frac{G}{T} \times 100\%
\]

Tỷ lệ sự kiện xấu (bad event ratio):

\[
\text{Bad ratio} = \frac{B}{T} \times 100\%
\]

Do mọi sự kiện hợp lệ chỉ thuộc một trong hai nhóm:

\[
\text{Good ratio} + \text{Bad ratio} = 100\%
\]

Nếu (T = 0), tỷ lệ không xác định. Không được tự động gán good ratio bằng 100% vì không có sự kiện nào được quan sát để chứng minh dịch vụ hoạt động tốt. Với dịch vụ ít lưu lượng, hãy dùng cửa sổ dài hơn hoặc tín hiệu synthetic phù hợp và thể hiện rõ trạng thái thiếu dữ liệu.

## 5. Ví dụ tính từ dữ liệu giao dịch

Giả sử SLI của luồng thanh toán production đếm mỗi giao dịch logic hợp lệ. Trong một cửa sổ đo, hệ thống ghi nhận:

| Chỉ số | Số lượng |
|---|---:|
| Giao dịch hợp lệ hoàn tất trong giới hạn | 19.970 |
| Giao dịch hợp lệ thất bại hoặc quá thời hạn | 30 |
| Tổng giao dịch hợp lệ | 20.000 |

Ta có:

\[
\text{Good ratio} = \frac{19.970}{20.000} \times 100\% = 99{,}85\%
\]

\[
\text{Bad ratio} = \frac{30}{20.000} \times 100\% = 0{,}15\%
\]

Kiểm tra: (99{,}85\% + 0{,}15\% = 100\%\), và (19.970 + 30 = 20.000). Hai tỷ lệ nhất quán với tổng số sự kiện hợp lệ.

Nếu SLO yêu cầu good ratio ít nhất 99,9% trong kỳ đánh giá, bad ratio cho phép tối đa là 0,1%. Kết quả 0,15% bad trong ví dụ vượt mức lỗi cho phép của cùng cửa sổ so sánh. Khi áp dụng thực tế, cần so sánh trên đúng kỳ SLO và đúng cách tổng hợp đã định nghĩa; một cửa sổ ngắn vượt ngưỡng không tự động đồng nghĩa SLO của cả tháng đã thất bại.

## 6. Tính từ dữ liệu thô bằng SQL

Giả sử bảng `request_events` lưu một dòng cho mỗi sự kiện đã được chuẩn hóa, gồm `event_id`, `service`, `environment`, `event_time`, `is_eligible` và `outcome`. Trường `outcome` chỉ nhận `good` hoặc `bad` sau khi áp dụng quy tắc SLI.

```sql
WITH scoped_events AS (
    SELECT event_id, outcome
    FROM request_events
    WHERE service = 'checkout'
      AND environment = 'production'
      AND event_time >= TIMESTAMP '2026-12-01 00:00:00'
      AND event_time <  TIMESTAMP '2026-12-02 00:00:00'
      AND is_eligible = TRUE
),
counts AS (
    SELECT
        COUNT(*) AS candidate_events,
        SUM(CASE WHEN outcome = 'good' THEN 1 ELSE 0 END) AS good_events,
        SUM(CASE WHEN outcome = 'bad' THEN 1 ELSE 0 END) AS bad_events,
        SUM(CASE WHEN outcome IS NULL
                   OR outcome NOT IN ('good', 'bad')
                 THEN 1 ELSE 0 END) AS unclassified_events
    FROM scoped_events
)
SELECT
    candidate_events,
    good_events,
    bad_events,
    unclassified_events,
    CASE
        WHEN unclassified_events = 0 AND candidate_events > 0
        THEN 100.0 * good_events / candidate_events
        ELSE NULL
    END AS good_ratio_percent,
    CASE
        WHEN unclassified_events = 0 AND candidate_events > 0
        THEN 100.0 * bad_events / candidate_events
        ELSE NULL
    END AS bad_ratio_percent
FROM counts;
```

Trong truy vấn này, `candidate_events` là số bản ghi thuộc phạm vi cần đo. Truy vấn chỉ công bố tỷ lệ khi mọi bản ghi trong phạm vi đều được phân loại và có ít nhất một sự kiện. Nếu `unclassified_events` lớn hơn 0, cần điều tra quy tắc phân loại hoặc pipeline telemetry thay vì bỏ qua phần dữ liệu đó.

Trong môi trường thực tế, cần khử trùng lặp theo `event_id` trước khi đếm nếu nguồn có thể gửi lại cùng một sự kiện. Bảo đảm mỗi event ID đại diện đúng một đơn vị đếm theo định nghĩa SLI.

## 7. Tính từ metric counter bằng PromQL

Với Prometheus, có thể phát hai counter tăng đơn điệu: `service_sli_events_total{outcome="good"}` và `service_sli_events_total{outcome="bad"}`. Mỗi sự kiện hợp lệ phải làm tăng đúng một trong hai counter.

Tỷ lệ good trong 30 ngày:

```promql
100 *
sum(increase(service_sli_events_total{service="checkout", environment="production", outcome="good"}[30d]))
/
sum(increase(service_sli_events_total{service="checkout", environment="production", outcome=~"good|bad"}[30d]))
```

Tỷ lệ bad trong 30 ngày:

```promql
100 *
sum(increase(service_sli_events_total{service="checkout", environment="production", outcome="bad"}[30d]))
/
sum(increase(service_sli_events_total{service="checkout", environment="production", outcome=~"good|bad"}[30d]))
```

Tổng sự kiện hợp lệ trong 30 ngày:

```promql
sum(increase(service_sli_events_total{service="checkout", environment="production", outcome=~"good|bad"}[30d]))
```

Các biểu thức trên minh họa cấu trúc metric; cần điều chỉnh tên metric, label và cửa sổ theo hệ thống. Nếu muốn tránh phép chia cho 0, có thể dùng `clamp_min(denominator, 1)` cho mục đích hiển thị, nhưng phải xuất thêm tổng số sự kiện để phân biệt trường hợp không có traffic. Không diễn giải kết quả khi mẫu số bằng 0 như một SLI đạt 100%.

Khi có nhiều instance hoặc pod, hãy cộng số lượng trước rồi mới chia. Không lấy trung bình các tỷ lệ từng pod vì mỗi pod có thể nhận lượng traffic rất khác nhau. Đồng thời, kiểm tra cơ chế scrape và deduplication để một counter không bị tính hai lần do nhiều Prometheus cùng thu thập một target.

## 8. Tổng hợp đúng khi có nhiều nhóm hoặc nhiều khoảng thời gian

Tỷ lệ tổng thể phải được tính từ tổng số sự kiện tốt và tổng số sự kiện hợp lệ:

\[
\text{Good ratio tổng} = \frac{\sum G_i}{\sum T_i} \times 100\%
\]

Không lấy trung bình đơn giản các tỷ lệ của từng vùng, pod hoặc endpoint nếu quy mô traffic khác nhau.

Ví dụ:

| Nhóm | Good | Bad | Total | Good ratio |
|---|---:|---:|---:|---:|
| Vùng A | 990 | 10 | 1.000 | 99% |
| Vùng B | 90 | 10 | 100 | 90% |
| Tổng | 1.080 | 20 | 1.100 | 98,18% |

Trung bình đơn giản của 99% và 90% là 94,5%, không phản ánh đúng tỷ lệ của 1.100 sự kiện. Kết quả đúng là (1.080 / 1.100 \approx 98{,}18\%\), vì vùng A có lượng sự kiện lớn hơn nhiều.

Nguyên tắc tương tự áp dụng khi tổng hợp theo phút, giờ hoặc ngày: cộng số đếm của các bucket rồi tính tỷ lệ trên tổng. Nếu cần đánh giá từng nhóm riêng, hãy hiển thị cả tỷ lệ và số lượng mẫu để thấy quy mô của từng nhóm.

## 9. Kiểm tra chất lượng dữ liệu trước khi tin vào SLI

Một công thức đúng vẫn tạo ra kết quả sai nếu dữ liệu đầu vào bị thiếu, trùng hoặc phân loại không nhất quán. Nên kiểm tra định kỳ:

- **Tính đầy đủ:** mọi sự kiện hợp lệ đều được ghi nhận; không có khoảng trống do mất log, lỗi exporter hoặc scrape thất bại.
- **Tính duy nhất:** một sự kiện không bị đếm nhiều lần do retry gửi telemetry, consumer redelivery hoặc nhiều collector cùng thu thập.
- **Tính nhất quán:** (T = G + B); mỗi sự kiện hợp lệ có đúng một outcome.
- **Tính hợp lệ:** timestamp, event ID, service, environment và các trường phân loại đáp ứng schema.
- **Tính kịp thời:** dữ liệu đến trễ được xử lý theo quy tắc thời gian rõ ràng; không kết luận SLI khi cửa sổ chưa nhận đủ dữ liệu.
- **Tính đại diện:** bộ lọc không vô tình loại bỏ một vùng, tenant hoặc loại lỗi đang có ảnh hưởng tới người dùng.
- **Tính ổn định của định nghĩa:** thay đổi ngưỡng độ trễ, danh sách endpoint hoặc cách đếm retry cần được ghi nhận vì có thể làm thay đổi SLI dù hành vi dịch vụ không đổi.

Theo dõi thêm số sự kiện ngoài phạm vi, số bản ghi không phân loại, số bản ghi trùng và tỷ lệ mất dữ liệu. Đây là các chỉ số chất lượng của phép đo; chúng giúp phân biệt dịch vụ đang xấu đi với hệ thống telemetry đang gặp vấn đề.

## 10. Các lỗi thường gặp khi tính tỷ lệ

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ đếm phản hồi thành công ở tử số nhưng mẫu số lấy từ nguồn khác | Tử số và mẫu số không cùng đơn vị hoặc phạm vi | Dùng cùng bộ lọc, cùng đơn vị và cùng cửa sổ thời gian |
| Loại timeout hoặc 5xx khỏi tổng sự kiện | Tỷ lệ tốt bị nâng giả tạo | Giữ các request thuộc phạm vi và phân loại chúng là bad |
| Một sự kiện bị tính cả good lẫn bad | Tổng tỷ lệ có thể vượt 100% | Dùng quy tắc ưu tiên hoặc điều kiện `good` và `bad` loại trừ nhau |
| Đếm một giao dịch nhiều lần do retry | Mẫu số phình to, tỷ lệ bị lệch | Chọn rõ đếm attempt hay thao tác logic; dùng định danh để khử trùng lặp |
| Trung bình tỷ lệ của từng pod hoặc từng vùng | Nhóm ít traffic có trọng số quá lớn | Cộng số đếm rồi tính tỷ lệ có trọng số theo số sự kiện |
| Không có sự kiện nhưng hiển thị 100% good | Tạo cảm giác dịch vụ khỏe dù không có dữ liệu | Hiển thị `N/A` hoặc thiếu dữ liệu, kèm tổng sự kiện bằng 0 |
| Bỏ qua sự kiện chưa phân loại | Che giấu lỗi instrumentation hoặc pipeline | Đếm và cảnh báo riêng `unclassified`; chỉ công bố tỷ lệ khi dữ liệu đầy đủ |

## 11. Checklist xác nhận phép tính SLI

Trước khi dùng tỷ lệ để đánh giá SLO hoặc kích hoạt cảnh báo, hãy xác nhận:

- [ ] Đã xác định một đơn vị sự kiện gắn với hành vi hoặc kết quả cần đo.
- [ ] Đã ghi rõ phạm vi dịch vụ, môi trường, endpoint hoặc luồng nghiệp vụ.
- [ ] Đã định nghĩa sự kiện hợp lệ và lý do loại trừ một sự kiện.
- [ ] Good và bad loại trừ lẫn nhau, bao phủ mọi sự kiện hợp lệ.
- [ ] Sự kiện lỗi, timeout và chậm thuộc phạm vi vẫn được tính vào mẫu số.
- [ ] Retry, redelivery và telemetry trùng được xử lý theo quy tắc rõ ràng.
- [ ] Tử số, mẫu số và cửa sổ thời gian sử dụng cùng một phạm vi dữ liệu.
- [ ] Đã kiểm tra (T = G + B) và số bản ghi chưa phân loại.
- [ ] Trường hợp (T = 0) được thể hiện là không đủ dữ liệu, không phải 100% good.
- [ ] Khi tổng hợp nhiều nhóm, đã cộng số đếm trước khi tính tỷ lệ.
- [ ] Có dashboard hoặc truy vấn để kiểm tra số lượng good, bad, total và chất lượng telemetry.

Khi các quy tắc này được định nghĩa và kiểm tra nhất quán, tỷ lệ sự kiện tốt, xấu và tổng sự kiện hợp lệ sẽ trở thành nền tảng đáng tin cậy cho SLI. Từ đó, đội vận hành mới có thể so sánh với SLO, tính error budget và xây cảnh báo phản ánh đúng chất lượng dịch vụ mà người dùng trải nghiệm.
