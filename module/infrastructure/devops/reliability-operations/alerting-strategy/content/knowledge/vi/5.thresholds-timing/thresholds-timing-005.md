# Phân biệt cửa sổ trượt và cửa sổ theo mốc thời gian

Một ngưỡng cảnh báo không có ý nghĩa nếu không nói rõ nó được tính trên khoảng thời gian nào. Tỷ lệ lỗi vượt 2% trong 30 giây có thể chỉ là một đợt tăng ngắn; tỷ lệ lỗi vượt 2% liên tục trong 10 phút thường cho thấy tình trạng kéo dài hơn. Cùng một tập dữ liệu có thể tạo ra kết quả khác nhau tùy cách chia và đánh giá cửa sổ thời gian.

Trong DEVOPS_ALERTING_STRATEGY, cửa sổ thời gian giúp biến tín hiệu sức khỏe dịch vụ thành điều kiện phát hiện có thể hành động, gắn với SLO và tác động tới người dùng. Cần phân biệt cửa sổ trượt (sliding hoặc rolling window), luôn nhìn lại một khoảng thời gian gần nhất tại mỗi lần đánh giá, với cửa sổ cố định theo mốc thời gian (tumbling hoặc time-aligned window), chia dữ liệu thành các khoảng liên tiếp có ranh giới xác định. Chọn đúng loại cửa sổ ảnh hưởng trực tiếp đến độ nhạy, độ trễ phát hiện, khả năng so sánh số liệu và cách đội trực diễn giải cảnh báo.

## 1. Cửa sổ thời gian là gì?

Cửa sổ thời gian là khoảng thời gian mà hệ thống dùng để nhóm dữ liệu hoặc tính một phép đo. Với một cảnh báo tỷ lệ lỗi, cửa sổ xác định những request nào được tính vào tử số và mẫu số. Với cảnh báo độ trễ, cửa sổ xác định tập quan sát được dùng để tính p95 hoặc p99. Với SLO, cửa sổ cũng xác định cách đánh giá mức tiêu thụ ngân sách lỗi trong khoảng thời gian cần quan tâm.

Khi thiết kế cửa sổ, cần xác định ít nhất bốn yếu tố:

- **Độ rộng (window size):** khoảng thời gian dữ liệu được đưa vào phép tính, ví dụ 5 phút.
- **Bước trượt hoặc chu kỳ đánh giá (slide/evaluation interval):** khoảng thời gian giữa hai lần tính, ví dụ mỗi 30 giây.
- **Mốc căn chỉnh (alignment):** thời điểm bắt đầu và kết thúc cửa sổ được neo vào đâu, ví dụ thời điểm hiện tại, đầu mỗi phút hoặc epoch UTC.
- **Mốc thời gian của dữ liệu:** dùng event time, thời điểm ghi nhận ở hệ thống hay processing time để đưa sự kiện vào cửa sổ.

Độ rộng cửa sổ và chu kỳ đánh giá là hai khái niệm khác nhau. Cửa sổ 5 phút được đánh giá mỗi 30 giây có độ rộng 5 phút và bước trượt 30 giây; hai cửa sổ liên tiếp chồng lấp 4 phút 30 giây. Cửa sổ 5 phút được chốt mỗi 5 phút có thể tạo ra các khoảng liên tiếp không chồng lấp.

## 2. Cửa sổ trượt (sliding/rolling window)

Cửa sổ trượt tính lại kết quả tại mỗi thời điểm đánh giá dựa trên dữ liệu trong khoảng thời gian gần nhất. Nếu thời điểm đánh giá là `t` và độ rộng cửa sổ là `W`, cửa sổ có thể được mô tả gần đúng là `(t - W, t]`. Khi thời gian tiến lên, ranh giới cửa sổ cũng dịch chuyển theo.

Ví dụ, hệ thống đánh giá tỷ lệ lỗi trong 5 phút gần nhất mỗi 30 giây:

```text
Thời điểm đánh giá     Khoảng dữ liệu được xem xét
10:05:00               10:00:00 - 10:05:00
10:05:30               10:00:30 - 10:05:30
10:06:00               10:01:00 - 10:06:00
10:06:30               10:01:30 - 10:06:30
```

Các khoảng chồng lấp nhau. Một request nằm trong nhiều lần đánh giá liên tiếp cho tới khi nó rời khỏi cửa sổ. Cách này giúp cảnh báo không phải đợi đến ranh giới của một bucket cố định mới có kết quả.

### Đặc điểm của cửa sổ trượt

- **Phát hiện liên tục:** điều kiện được đánh giá thường xuyên, nên có thể phát hiện sự suy giảm ngay khi tỷ lệ trong khoảng gần nhất vượt ngưỡng.
- **Ít phụ thuộc ranh giới lịch:** một đợt lỗi bắt đầu ngay trước hoặc sau đầu phút vẫn được tính trong cửa sổ đang trượt.
- **Kết quả thay đổi liên tục:** cùng một sự cố có thể làm điều kiện đúng trong nhiều lần đánh giá; cần cơ chế giữ trạng thái và khử trùng thông báo.
- **Có thể làm mượt biến động:** cửa sổ dài hơn thường giảm ảnh hưởng của một đỉnh ngắn, nhưng cũng có thể làm chậm phản ứng khi lỗi vừa bắt đầu.
- **Tốn chi phí tính toán hơn trong một số hệ thống:** các cửa sổ chồng lấp có thể phải đọc lại nhiều dữ liệu, tùy engine và cách tối ưu hóa.

Cửa sổ trượt phù hợp với cảnh báo cần theo dõi liên tục, chẳng hạn tỷ lệ lỗi 5 phút gần nhất, p95 độ trễ gần đây hoặc tốc độ tiêu thụ ngân sách lỗi. Nó đặc biệt hữu ích khi thời điểm sự cố không có quan hệ với đầu giờ, đầu phút hay lịch batch.

### Chọn độ rộng và bước trượt

Độ rộng phải đủ lớn để có mẫu đại diện và đủ ngắn để phát hiện kịp thời. Bước trượt quyết định tần suất đánh giá. Bước càng nhỏ thì hệ thống kiểm tra thường xuyên hơn, nhưng kết quả giữa các lần đánh giá gần nhau sẽ rất tương quan vì phần lớn dữ liệu giống nhau.

Ví dụ, cửa sổ 10 phút đánh giá mỗi 10 giây không tạo ra 60 bộ dữ liệu độc lập. Mỗi lần đánh giá chỉ thêm 10 giây dữ liệu mới và loại 10 giây cũ. Nếu ngưỡng gần sát đường cơ sở, nhiễu nhỏ có thể làm cảnh báo chuyển trạng thái liên tục. Vì vậy, bước trượt nhỏ không thay thế được việc chọn ngưỡng, độ rộng, thời gian duy trì và hysteresis phù hợp.

## 3. Cửa sổ cố định theo mốc thời gian (tumbling/time-aligned window)

Cửa sổ cố định chia trục thời gian thành các khoảng liên tiếp có độ rộng bằng nhau và không chồng lấp. Ranh giới được neo vào một mốc xác định, thường là epoch hoặc mốc lịch theo UTC. Với cửa sổ 5 phút căn theo đồng hồ, các bucket có thể là 10:00–10:05, 10:05–10:10, 10:10–10:15.

```text
Các bucket 5 phút, không chồng lấp

10:00              10:05              10:10              10:15
  |------------------|------------------|------------------|
       Bucket 1          Bucket 2          Bucket 3
```

Mỗi sự kiện được gán vào một bucket theo timestamp và quy tắc biên đã thống nhất. Ví dụ thường dùng khoảng nửa mở `[start, end)`: sự kiện đúng 10:05:00 thuộc bucket bắt đầu lúc 10:05, không thuộc bucket kết thúc lúc 10:05. Quy tắc này giúp một sự kiện không bị tính hai lần ở hai bucket liền nhau.

### Đặc điểm của cửa sổ cố định

- **Ranh giới rõ ràng:** mỗi sự kiện thuộc một bucket theo mốc thời gian, thuận tiện cho báo cáo theo phút, giờ, ngày hoặc ca vận hành.
- **Không chồng lấp:** một sự kiện không được tính vào nhiều bucket cùng độ rộng, nếu quy tắc gán bucket được thực hiện đúng.
- **Dễ so sánh theo chu kỳ:** có thể so sánh 10:00–10:05 hôm nay với cùng khoảng trong ngày khác, hoặc tổng hợp các bucket thành báo cáo dài hơn.
- **Có thể chậm ở đầu bucket:** nếu chỉ đánh giá sau khi bucket kết thúc, hệ thống phải đợi đủ khoảng thời gian mới có kết quả hoàn chỉnh.
- **Nhạy với ranh giới:** một đợt lỗi bị chia làm hai phần ở hai bucket liền nhau có thể không vượt ngưỡng trong bucket nào, dù tổng thời gian ngắn đó có nhiều lỗi.

Cửa sổ cố định phù hợp với báo cáo theo lịch, tổng hợp số liệu định kỳ, đối soát, quota theo chu kỳ và các quy trình cần kết quả gắn với một mốc thời gian thống nhất. Nó cũng hữu ích khi một hợp đồng nghiệp vụ định nghĩa rõ “mỗi phút”, “mỗi giờ” hoặc “mỗi ngày”.

### Cửa sổ theo lịch và múi giờ

Bucket theo giờ hoặc ngày cần quy định múi giờ căn chỉnh. Ví dụ, “ngày nghiệp vụ” có thể bắt đầu lúc 00:00 theo giờ địa phương, trong khi pipeline lưu trữ và tính toán theo UTC. Hãy ghi rõ quy tắc chuyển đổi và xử lý daylight saving time (DST) nếu khu vực có áp dụng. Một ngày địa phương khi chuyển DST có thể không dài đúng 24 giờ.

Đối với cảnh báo kỹ thuật và so sánh liên hệ thống, căn chỉnh theo UTC thường đơn giản và nhất quán hơn. Nếu nghiệp vụ cần mốc địa phương, hãy thực hiện chuyển đổi rõ ràng ở lớp báo cáo hoặc logic nghiệp vụ, không để mỗi dịch vụ tự suy diễn múi giờ.

## 4. So sánh hai cách chia cửa sổ

| Tiêu chí | Cửa sổ trượt | Cửa sổ cố định theo mốc |
|---|---|---|
| Phạm vi dữ liệu | Khoảng gần nhất tính từ mỗi lần đánh giá | Bucket có start/end xác định |
| Chồng lấp | Có nếu bước trượt nhỏ hơn độ rộng | Không |
| Thời điểm có kết quả | Có thể cập nhật ở mỗi lần đánh giá | Thường chốt khi bucket đóng, trừ khi hiển thị kết quả tạm thời |
| Ảnh hưởng ranh giới | Ít nhạy với đầu bucket | Đợt lỗi có thể bị chia qua hai bucket |
| Mục tiêu thường gặp | Cảnh báo gần thời gian thực, SLI, burn rate | Báo cáo định kỳ, đối soát, tổng hợp theo lịch |
| Độ trễ | Phụ thuộc độ rộng, bước đánh giá và thời gian duy trì | Có thể phải chờ đến cuối bucket và thời gian dữ liệu đến muộn |
| Diễn giải | “Trong 5 phút gần nhất” | “Trong bucket 10:00 đến 10:05” |

Không có loại cửa sổ tốt nhất cho mọi tình huống. Chọn theo câu hỏi cần trả lời. Nếu cần biết “ngay lúc này dịch vụ có đang lỗi nhiều không?”, cửa sổ trượt thường phù hợp. Nếu cần biết “tổng số giao dịch trong mỗi khoảng 5 phút đã chốt là bao nhiêu?”, cửa sổ cố định thường phù hợp.

## 5. Ví dụ: cùng một đợt lỗi, hai cửa sổ cho kết quả khác nhau

Giả sử ngưỡng cảnh báo là tỷ lệ lỗi lớn hơn 5%, hệ thống có 100 request trong mỗi phút. Một đợt lỗi xảy ra từ 10:04:40 đến 10:05:20, gồm 12 request lỗi.

Nếu dùng bucket cố định 5 phút:

- Bucket 10:00–10:05 có 4 request lỗi trên 500 request, tỷ lệ 0,8%.
- Bucket 10:05–10:10 có 8 request lỗi trên 500 request, tỷ lệ 1,6%.

Cả hai bucket đều dưới 5%, nên cảnh báo không kích hoạt. Nếu dùng cửa sổ trượt 1 phút tại 10:05:20, cửa sổ 10:04:20–10:05:20 chứa 12 request lỗi trên khoảng 100 request, tỷ lệ xấp xỉ 12%; điều kiện có thể kích hoạt.

Ví dụ này cho thấy bucket cố định có thể làm loãng một đợt lỗi nằm sát ranh giới. Cửa sổ trượt bắt được cụm lỗi trong khoảng gần nhất. Tuy nhiên, nếu 12 lỗi chỉ là một mẫu rất nhỏ trong một hệ thống lưu lượng thấp, tỷ lệ 12% có thể không đủ tin cậy; cần xem số mẫu, số lỗi tuyệt đối và mức độ quan trọng của hành trình.

## 6. Dùng cửa sổ trong Prometheus và hệ thống cảnh báo

Trong Prometheus, range vector như `[5m]` lấy các mẫu trong khoảng thời gian lùi từ thời điểm biểu thức được đánh giá. Khi rule được đánh giá định kỳ, cùng biểu thức đó tạo thành một cửa sổ trượt. Ví dụ:

```promql
sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
```

Biểu thức trên tính tỷ lệ request 5xx trong 5 phút gần nhất tại mỗi lần đánh giá. Nếu rule evaluation diễn ra mỗi 30 giây, cửa sổ dịch chuyển 30 giây giữa hai lần tính. `rate()` ước lượng tốc độ tăng counter trên khoảng được chọn và xử lý counter reset theo cách của Prometheus; metric, nhãn và định nghĩa request phải phù hợp với SLI thực tế.

Một ví dụ rule cảnh báo:

```yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          (
            sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
            /
            sum(rate(http_requests_total{service="checkout"}[5m]))
          ) > 0.05
        for: 2m
        labels:
          severity: page
          service: checkout
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt ngưỡng"
          description: "Tỷ lệ 5xx trên cửa sổ trượt 5 phút vượt 5% trong ít nhất 2 phút."
```

`interval: 30s` là chu kỳ đánh giá rule; `[5m]` là độ rộng cửa sổ trượt; `for: 2m` yêu cầu điều kiện tiếp tục đúng trong 2 phút trước khi cảnh báo chuyển sang firing. Ba giá trị này giải quyết ba việc khác nhau. `for` không biến cửa sổ thành bucket cố định 2 phút; nó giữ trạng thái pending trong khi biểu thức vẫn đúng qua các lần đánh giá.

Ví dụ trên giả định mẫu số có lưu lượng. Nếu không có request, phép chia có thể không trả về một tỷ lệ hữu ích. Cần có cảnh báo riêng cho tình trạng thiếu dữ liệu hoặc không có lưu lượng khi điều đó bất thường; không coi việc biểu thức không trả về chuỗi thời gian là dịch vụ khỏe. Trong production, có thể dùng recording rule để chuẩn hóa SLI và thêm điều kiện số request tối thiểu phù hợp.

### Cửa sổ cố định trong truy vấn

Để tạo bucket theo mốc thời gian trong báo cáo, hệ thống thường nhóm event theo khoảng `[start, end)` rồi tổng hợp mỗi bucket. Một truy vấn SQL minh họa với dữ liệu có timestamp:

```sql
SELECT
  time_bucket('5 minutes', event_time) AS window_start,
  COUNT(*) AS request_count,
  COUNT(*) FILTER (WHERE outcome = 'error') AS error_count
FROM checkout_events
WHERE event_time >= TIMESTAMPTZ '2026-12-01 10:00:00+00'
  AND event_time <  TIMESTAMPTZ '2026-12-01 10:30:00+00'
GROUP BY window_start
ORDER BY window_start;
```

`time_bucket` ở đây là hàm có trong một số hệ thống như TimescaleDB; cú pháp và khả năng căn chỉnh phụ thuộc cơ sở dữ liệu. Điều kiện thời gian nửa mở giúp tránh tính trùng sự kiện đúng tại ranh giới giữa hai truy vấn liên tiếp. Nếu dùng SQL thuần, có thể tính bucket bằng phép chia epoch hoặc hàm date truncation phù hợp với hệ quản trị đang dùng.

## 7. Kết hợp nhiều cửa sổ để cảnh báo SLO

Một cửa sổ ngắn phản ứng nhanh với sự cố mới nhưng dễ dao động; cửa sổ dài ổn định hơn và cho biết tình trạng có kéo dài hay không. Với cảnh báo dựa trên error budget burn rate, thường kết hợp nhiều cửa sổ để tránh page vì một đỉnh ngắn hoặc bỏ lỡ sự suy giảm kéo dài.

Burn rate được tính bằng tỷ lệ lỗi quan sát được chia cho tỷ lệ lỗi cho phép theo SLO. Ví dụ, SLO khả dụng 99,9% cho tỷ lệ lỗi cho phép 0,1% (`0.001`). Nếu tỷ lệ lỗi trên cửa sổ là 1,44%, burn rate bằng 14,4 lần. Cần đánh giá tỷ lệ lỗi trên cả cửa sổ ngắn và dài theo chiến lược đã chọn.

Ví dụ PromQL minh họa điều kiện burn rate cao trên cả cửa sổ 5 phút và 1 giờ:

```promql
(
  sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
  /
  sum(rate(http_requests_total{service="checkout"}[5m]))
) / 0.001 > 14.4
and
(
  sum(rate(http_requests_total{service="checkout",code=~"5.."}[1h]))
  /
  sum(rate(http_requests_total{service="checkout"}[1h]))
) / 0.001 > 14.4
```

Hai biểu thức đều là cửa sổ trượt được đánh giá tại mỗi lần chạy rule. Điều kiện `and` yêu cầu cả cửa sổ ngắn và dài cùng vượt ngưỡng. Các con số trên chỉ minh họa cho SLO 99,9%; trong thực tế cần chọn cặp cửa sổ và burn rate theo thời gian phản ứng, lưu lượng, mức độ quan trọng và chính sách ngân sách lỗi của dịch vụ. Cần thêm xử lý khi mẫu số bằng không hoặc số mẫu quá thấp.

Không phải mọi cảnh báo đều cần multi-window. Một ngưỡng tài nguyên có giới hạn vật lý rõ ràng, một sự kiện bảo mật quan trọng hoặc một giao dịch có hậu quả lớn có thể cần điều kiện riêng. Dùng nhiều cửa sổ khi nó cải thiện độ tin cậy của quyết định và có thể giải thích cho người trực.

## 8. Chọn cửa sổ theo loại tín hiệu và mức độ ảnh hưởng

| Tín hiệu hoặc mục tiêu | Cách chọn cửa sổ thường phù hợp | Lưu ý |
|---|---|---|
| Tỷ lệ lỗi API | Cửa sổ trượt ngắn và/hoặc dài | Kiểm tra số request tối thiểu và tỷ lệ lỗi tuyệt đối |
| Độ trễ p95/p99 | Cửa sổ trượt đủ mẫu; có thể đối chiếu bucket cố định cho báo cáo | Histogram cần bucket phù hợp và phân bố đủ quan sát |
| Tốc độ tiêu thụ ngân sách lỗi | Nhiều cửa sổ trượt | Kết hợp tốc độ nhanh với xu hướng dài hơn |
| Số job hoàn tất mỗi giờ | Cửa sổ cố định theo giờ | Căn chỉnh UTC hoặc lịch nghiệp vụ được quy định |
| Đối soát giao dịch cuối ngày | Cửa sổ cố định theo ngày nghiệp vụ | Có deadline, timezone và chính sách dữ liệu muộn |
| Sự kiện restart hoặc failover | Metric theo cửa sổ trượt; event theo timeline | Phân biệt đếm sự kiện với trạng thái đang kéo dài |
| Hạn mức theo chu kỳ | Cửa sổ cố định theo chu kỳ | Làm rõ thời điểm reset và xử lý thay đổi giờ địa phương |

Đừng chọn cửa sổ chỉ vì hệ thống giám sát có sẵn một giá trị mặc định. Hãy xuất phát từ câu hỏi nghiệp vụ: người dùng chịu ảnh hưởng trong bao lâu thì cần page? Một phút lỗi có thể rất nghiêm trọng với thanh toán nhưng không quan trọng với một báo cáo tổng hợp chạy mỗi đêm. Cửa sổ phải giúp đội trực nhận được cảnh báo trong thời gian còn có thể giảm thiểu tác động.

## 9. Các yếu tố làm thay đổi độ tin cậy của ngưỡng

### Lưu lượng và số mẫu

Tỷ lệ 10% từ 10 request chỉ tương ứng một lỗi; tỷ lệ 2% từ 100.000 request có thể đại diện cho hàng nghìn người dùng bị ảnh hưởng. Vì vậy, nên đọc đồng thời tỷ lệ, số lỗi tuyệt đối, tổng số mẫu và phạm vi phân đoạn. Với lưu lượng thấp, có thể dùng cửa sổ dài hơn, số lỗi tuyệt đối hoặc cảnh báo riêng cho một giao dịch quan trọng.

Không đặt điều kiện mẫu tối thiểu quá cao đến mức che giấu sự cố ở hành trình ít lưu lượng. Nếu một yêu cầu có hậu quả lớn, hãy định nghĩa cảnh báo theo sự kiện hoặc trạng thái nghiệp vụ tương ứng.

### Thời gian duy trì và hysteresis

`for` giúp tránh kích hoạt ngay khi một lần đánh giá vượt ngưỡng. Tuy nhiên, điều kiện có thể dao động quanh ngưỡng khiến cảnh báo mở và đóng liên tục. Hysteresis dùng ngưỡng mở và ngưỡng phục hồi khác nhau: ví dụ mở khi tỷ lệ lỗi trên 5%, chỉ phục hồi khi giảm dưới 3% trong một khoảng thời gian ổn định. Cách triển khai có thể dùng hai điều kiện hoặc trạng thái trong hệ thống giám sát.

Hysteresis cần dựa trên hành vi thực tế và phải có giới hạn để không giữ cảnh báo firing quá lâu sau khi sự cố đã hết. Kết hợp với `for`, khoảng thời gian phục hồi và cơ chế thông báo lặp phù hợp để giảm nhiễu.

### Scrape interval, evaluation interval và độ rộng cửa sổ

Scrape interval quyết định tần suất hệ thống thu thập metric; evaluation interval quyết định tần suất rule được tính; window size quyết định khoảng dữ liệu được đưa vào phép tính. Nếu cửa sổ chỉ dài bằng một hoặc hai lần scrape, kết quả có thể rất nhạy với một mẫu bị trễ hoặc mất. Nếu evaluation interval dài hơn nhiều so với bước trượt mong muốn, cảnh báo có thể phát hiện chậm.

Hãy chọn cửa sổ đủ nhiều mẫu, sau đó chọn evaluation interval theo độ trễ phát hiện và chi phí. Không nên đặt evaluation interval quá nhỏ so với tốc độ dữ liệu mới nếu mỗi lần đánh giá không có thêm thông tin hữu ích.

### Dữ liệu đến muộn và timestamp

Nếu phép tính dựa trên event time, dữ liệu đến muộn có thể cập nhật lại một cửa sổ đã được đánh giá. Nếu dựa trên processing time, kết quả có thể phản ánh lúc worker xử lý chứ không phải lúc người dùng gặp tác động. Cần nêu rõ mốc thời gian, watermark và allowed lateness nếu luồng có dữ liệu trễ. Cảnh báo page có thể cần tín hiệu sớm theo processing time trong khi báo cáo SLO chính thức được hiệu chỉnh theo event time.

## 10. Lỗi thiết kế cửa sổ thường gặp

- **Chỉ dùng bucket cố định để page:** một đợt lỗi ngắn nằm sát ranh giới có thể bị chia nhỏ và không vượt ngưỡng trong bucket nào.
- **Cửa sổ trượt quá ngắn:** tỷ lệ dao động mạnh khi số mẫu ít, tạo cảnh báo giả.
- **Cửa sổ trượt quá dài:** lỗi mới bị pha loãng bởi dữ liệu tốt trước đó, làm chậm phát hiện.
- **Nhầm window size với evaluation interval:** cấu hình đánh giá mỗi 30 giây không có nghĩa chỉ tính dữ liệu 30 giây.
- **Bỏ qua điều kiện lưu lượng:** một tỷ lệ cao từ rất ít request có thể bị diễn giải sai; ngược lại, ngưỡng mẫu quá cao có thể bỏ qua hành trình quan trọng.
- **Không xác định timezone hoặc ranh giới:** dữ liệu có thể bị tính trùng hoặc bỏ sót ở đầu bucket, đặc biệt khi tổng hợp theo ngày địa phương.
- **Không xử lý thiếu dữ liệu:** biểu thức không trả kết quả bị hiểu nhầm là tỷ lệ lỗi bằng không.
- **Không có điều kiện phục hồi:** cảnh báo dao động quanh một ngưỡng duy nhất, gây mở/đóng liên tục.
- **Dùng cùng cửa sổ cho mọi dịch vụ:** bỏ qua khác biệt về lưu lượng, hậu quả và thời gian phản ứng.

## 11. Kiểm thử cửa sổ và ngưỡng trước khi bật page

Trước khi định tuyến cảnh báo tới người trực, hãy phát lại dữ liệu lịch sử hoặc tạo dữ liệu thử có kiểm soát để kiểm tra cả hai kiểu cửa sổ:

1. **Đợt lỗi ở giữa bucket:** xác nhận cửa sổ trượt phát hiện theo thời gian mong muốn và bucket cố định ghi nhận đúng bucket.
2. **Đợt lỗi cắt qua ranh giới:** tạo lỗi bắt đầu vài giây trước khi bucket đóng và kết thúc sau khi bucket mới mở; kiểm tra xem bucket cố định có làm loãng tín hiệu hay không.
3. **Đỉnh ngắn:** tạo spike ngắn hơn `for`; xác nhận cảnh báo không page nếu chính sách yêu cầu tình trạng kéo dài.
4. **Suy giảm kéo dài:** giữ tỷ lệ lỗi trên ngưỡng qua nhiều lần đánh giá; xác nhận pending chuyển firing đúng thời điểm.
5. **Lưu lượng thấp và không có lưu lượng:** xác nhận điều kiện số mẫu, phép chia và cảnh báo thiếu dữ liệu hoạt động như dự kiến.
6. **Phục hồi quanh ngưỡng:** làm tỷ lệ dao động gần ngưỡng; xác nhận hysteresis giảm trạng thái chập chờn.
7. **Dữ liệu đến muộn:** phát dữ liệu trễ để xác nhận kết quả cửa sổ được cập nhật hoặc xử lý theo chính sách lateness.
8. **Múi giờ và ranh giới:** kiểm tra event đúng tại đầu/cuối bucket, ngày mới và mốc DST nếu lịch địa phương được dùng.
9. **Đường truyền thông báo:** xác nhận cảnh báo có mức độ, nhóm, người nhận, liên kết dashboard và runbook đúng.

Sau kiểm thử, đo thời gian từ khi tác động bắt đầu đến khi điều kiện đúng, thời gian pending, thời gian định tuyến và thời gian đội trực nhận được page. So sánh độ nhạy với tỷ lệ cảnh báo không cần hành động. Nếu thay đổi độ rộng hoặc bước trượt, phải kiểm tra lại thời gian phát hiện và chi phí truy vấn.

## 12. Mẫu đặc tả cửa sổ cho một cảnh báo

Có thể dùng mẫu này khi thống nhất ngưỡng giữa chủ sở hữu dịch vụ và đội trực:

```text
Tên cảnh báo:
Hành trình và tác động người dùng:
SLI / metric được đánh giá:
Mốc thời gian dữ liệu: event time / processing time / ingestion time
Loại cửa sổ: sliding / tumbling / calendar-aligned
Độ rộng cửa sổ:
Bước trượt hoặc chu kỳ đánh giá:
Mốc căn chỉnh và timezone:
Tử số, mẫu số và điều kiện số mẫu tối thiểu:
Ngưỡng kích hoạt:
Thời gian duy trì (for):
Ngưỡng và thời gian phục hồi (hysteresis):
Điều kiện xử lý thiếu dữ liệu / không có lưu lượng:
Chính sách dữ liệu đến muộn:
Mức độ, đội sở hữu và routing:
Dashboard, runbook và hành động đầu tiên:
Kịch bản kiểm thử và kết quả:
Người phê duyệt và ngày xem xét lại:
```

Trước khi chấp nhận một cấu hình, hãy xác nhận người đọc hiểu chính xác câu “vượt ngưỡng trong khoảng thời gian nào”, biết dữ liệu được căn theo mốc nào và hiểu độ trễ từ khi tác động bắt đầu đến khi page. Cửa sổ trượt phù hợp để quan sát liên tục và phát hiện suy giảm gần thời gian thực; cửa sổ cố định theo mốc phù hợp để chốt và so sánh các khoảng nghiệp vụ. Khi chọn đúng cách chia thời gian và kiểm thử bằng tình huống sát ranh giới, ngưỡng cảnh báo sẽ phản ánh tốt hơn sức khỏe dịch vụ và mức độ ảnh hưởng tới người dùng.
