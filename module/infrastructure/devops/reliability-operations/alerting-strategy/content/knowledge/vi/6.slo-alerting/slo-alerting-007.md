# Kết hợp cửa sổ dài với cửa sổ ngắn để xác nhận điều kiện

Một cảnh báo theo SLO cần phân biệt sự cố đang diễn ra với một đợt lỗi ngắn đã tự phục hồi. Nếu chỉ dùng cửa sổ ngắn, một đợt spike có thể tạo page dù tác động không kéo dài. Nếu chỉ dùng cửa sổ dài, hệ thống có thể tiếp tục báo động sau khi dịch vụ đã phục hồi hoặc phát hiện sự cố quá chậm. Kết hợp hai cửa sổ giúp đánh giá cả mức độ suy giảm trong khoảng gần đây và việc điều kiện đó vẫn còn đúng ở thời điểm hiện tại.

Trong module DEVOPS_ALERTING_STRATEGY, kỹ thuật multi-window alerting hỗ trợ cảnh báo dựa trên SLI, SLO và error budget. Cửa sổ dài xác nhận rằng mức suy giảm đủ đáng kể trong một khoảng thời gian có ý nghĩa; cửa sổ ngắn xác nhận tình trạng vẫn đang tiếp diễn. Khi cả hai cùng vượt ngưỡng, người trực có bằng chứng tốt hơn để bắt đầu hành động.

## 1. Vì sao cần hai cửa sổ?

Một SLI thường được tính từ dữ liệu trong một khoảng thời gian. Cửa sổ ngắn phản ứng nhanh với thay đổi mới, nhưng nhạy với dao động và ít mẫu. Cửa sổ dài ổn định hơn, thể hiện xu hướng và tác động tích lũy, nhưng có thể giữ ảnh hưởng của một đợt lỗi đã qua.

Ví dụ, một API có tỷ lệ lỗi tăng lên 5% trong 2 phút rồi trở lại bình thường. Cửa sổ 5 phút có thể vượt ngưỡng, trong khi cửa sổ 1 giờ vẫn ở mức thấp. Nếu page chỉ dựa vào cửa sổ ngắn, người trực có thể bị gọi cho một đợt spike đã kết thúc. Ngược lại, nếu một giờ gần đây có tỷ lệ lỗi cao nhưng 5 phút vừa qua đã phục hồi, page mới có thể không cần thiết; đội vẫn có thể xem lại sự cố và lượng error budget đã mất.

Hai cửa sổ trả lời hai câu hỏi bổ sung:

- **Cửa sổ dài:** mức suy giảm có đủ lớn và đủ kéo dài để quan trọng với SLO không?
- **Cửa sổ ngắn:** điều kiện xấu có còn hiện diện ngay lúc này không?

Điều kiện kết hợp thường dùng logic AND: cả cửa sổ dài và ngắn đều phải vượt ngưỡng. Cách này lọc spike ngắn và tránh page dựa trên một tình trạng đã phục hồi. Tuy nhiên, nó không thay thế các cảnh báo độc lập cho sự cố tức thời như mất hoàn toàn dịch vụ hoặc nguy cơ mất dữ liệu.

## 2. Ôn lại SLI, SLO, error budget và burn rate

Để hiểu ngưỡng multi-window, cần thống nhất các khái niệm:

- **SLI (Service Level Indicator):** số đo chất lượng thực tế, ví dụ tỷ lệ request hợp lệ thành công.
- **SLO (Service Level Objective):** mục tiêu chất lượng trong một cửa sổ cam kết, ví dụ 99,9% request thành công trong 30 ngày.
- **Error budget:** phần lỗi được phép theo SLO. Với SLO 99,9%, tỷ lệ lỗi cho phép là 0,1%.
- **Burn rate:** tốc độ tiêu thụ error budget so với tốc độ cho phép theo SLO.

Với SLI availability dựa trên request, tỷ lệ lỗi trong một cửa sổ là:

**error ratio = bad events / (good events + bad events)**

Tỷ lệ lỗi cho phép là:

**allowed error ratio = 1 - SLO**

Và:

**burn rate = observed error ratio / allowed error ratio**

Ví dụ, SLO 99,9% cho tỷ lệ lỗi cho phép 0,1% (0,001). Nếu tỷ lệ lỗi quan sát trong một cửa sổ là 1,44% (0,0144), burn rate là:

**0.0144 / 0.001 = 14.4**

Điều này có nghĩa dịch vụ đang tiêu thụ ngân sách lỗi nhanh gấp 14,4 lần tốc độ tương ứng với SLO. Burn rate không phải phần trăm lỗi; nó là hệ số so sánh với tốc độ tiêu thụ ngân sách cho phép.

Với SLO theo thời gian thay vì theo request, hoặc SLI dựa trên latency, freshness hay completion, cần xác định bad event và mẫu số phù hợp trước khi áp dụng phép tính. Không nên lấy công thức request-based rồi dùng cho mọi loại SLI mà không kiểm tra định nghĩa.

## 3. Liên hệ burn rate với lượng budget bị tiêu thụ

Burn rate giúp so sánh các cửa sổ có độ dài khác nhau. Với một SLO period cố định, phần error budget tiêu thụ trong một khoảng thời gian có thể ước lượng bằng:

**budget consumed = burn rate × alert window / SLO period**

Giả sử SLO period là 30 ngày, tương đương 720 giờ. Nếu burn rate là 14,4 trong 1 giờ:

**14.4 × 1h / 720h = 0.02 = 2%**

Như vậy, nếu tốc độ đó duy trì trong một giờ, dịch vụ tiêu thụ khoảng 2% error budget của toàn bộ chu kỳ 30 ngày. Đây là lý do ngưỡng fast burn 14,4 thường được dùng làm ví dụ cho cảnh báo page.

Cần lưu ý phép tính giả định burn rate tương đối ổn định trong cửa sổ. Nó dùng để thiết kế chính sách và hiểu mức độ, không phải dự báo chắc chắn rằng budget sẽ tiếp tục bị tiêu thụ với cùng tốc độ.

## 4. Cặp cửa sổ ngắn và dài thường dùng

Một chính sách tham khảo cho SLO 30 ngày có thể chọn các mức sau:

| Mức cảnh báo | Lượng budget tiêu thụ mục tiêu | Burn rate | Cửa sổ dài | Cửa sổ ngắn | Phản ứng gợi ý |
|---|---:|---:|---:|---:|---|
| Fast burn | 2% trong 1 giờ | 14,4x | 1 giờ | 5 phút | Page on-call |
| Medium burn | 5% trong 6 giờ | 6x | 6 giờ | 30 phút | Page hoặc ticket ưu tiên cao tùy dịch vụ |
| Slow burn | 10% trong 3 ngày | 1x | 3 ngày | 6 giờ | Ticket, review trong giờ làm việc |

Các mức trên là điểm bắt đầu phổ biến, không phải quy tắc bắt buộc. Cần điều chỉnh theo mức độ quan trọng của dịch vụ, thời gian phản ứng, lịch trực, SLO period và khả năng khôi phục. Một dịch vụ thanh toán có thể cần phản ứng mạnh hơn một báo cáo nội bộ; một hệ thống có thể tự động giảm tải an toàn sẽ có lựa chọn khác với hệ thống cần thao tác thủ công.

Cửa sổ ngắn thường bằng khoảng một phần mười hai cửa sổ dài trong các ví dụ này. Mục tiêu là có một khoảng xác nhận gần thời điểm hiện tại mà vẫn đủ mẫu để đánh giá. Không nên chọn cửa sổ ngắn đến mức chỉ có một vài request, hoặc dài đến mức nó không còn xác nhận được tình trạng đang tiếp diễn.

## 5. Cách đọc kết quả khi kết hợp hai cửa sổ

Giả sử cả hai cửa sổ dùng cùng một burn rate threshold:

| Cửa sổ dài | Cửa sổ ngắn | Diễn giải | Hành động gợi ý |
|---|---|---|---|
| Vượt ngưỡng | Vượt ngưỡng | Suy giảm có ý nghĩa và vẫn đang xảy ra | Kích hoạt cảnh báo theo severity đã định |
| Vượt ngưỡng | Bình thường | Có thể đã phục hồi hoặc tác động gần đây giảm | Không page theo điều kiện AND; ghi nhận và xem lượng budget đã tiêu thụ |
| Bình thường | Vượt ngưỡng | Spike mới, chưa đủ bằng chứng về tác động kéo dài | Theo dõi, chờ cửa sổ dài xác nhận hoặc dùng cảnh báo sự cố độc lập |
| Bình thường | Bình thường | Không có bằng chứng vượt ngưỡng theo chính sách này | Không firing |

Bảng này mô tả logic của một rule cụ thể. Nó không có nghĩa một spike ngắn luôn vô hại. Nếu một request lỗi có thể gây mất dữ liệu, giao dịch sai hoặc ảnh hưởng an toàn, cần có cảnh báo riêng theo sự kiện nghiệp vụ. Multi-window SLO alerting chủ yếu tối ưu phản ứng với suy giảm dịch vụ được đo bằng SLI trong các cửa sổ thời gian.

Khi cửa sổ dài vượt nhưng ngắn đã bình thường, error budget đã tiêu thụ vẫn cần được xem xét. Có thể tạo ticket sau sự cố hoặc ghi sự kiện để phân tích. Mục tiêu của điều kiện AND là quyết định có nên page ngay lúc này, không phải xóa bỏ lịch sử tác động.

## 6. Ví dụ Prometheus: fast burn với cửa sổ 5 phút và 1 giờ

Giả sử checkout có SLO availability 99,9%, nên tỷ lệ lỗi cho phép là 0,001. Metric http_requests_total đã được instrument với nhãn outcome="good" và outcome="bad". Rule dưới đây yêu cầu burn rate vượt 14,4 lần ở cả cửa sổ 5 phút và 1 giờ:

~~~yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutFastBurn
        expr: |
          (
            (
              sum(rate(http_requests_total{
                service="checkout",
                outcome="bad"
              }[5m]))
              /
              clamp_min(
                sum(rate(http_requests_total{
                  service="checkout",
                  outcome=~"good|bad"
                }[5m])),
                0.000001
              )
            ) / 0.001 > 14.4
          )
          and
          (
            (
              sum(rate(http_requests_total{
                service="checkout",
                outcome="bad"
              }[1h]))
              /
              clamp_min(
                sum(rate(http_requests_total{
                  service="checkout",
                  outcome=~"good|bad"
                }[1h])),
                0.000001
              )
            ) / 0.001 > 14.4
          )
        for: 2m
        labels:
          severity: page
          service: checkout
          team: payments
        annotations:
          summary: "Checkout đang tiêu thụ error budget nhanh"
          description: "Burn rate vượt 14,4x trên cả cửa sổ 5 phút và 1 giờ."
          runbook_url: "https://runbooks.example/checkout/error-budget-burn"
~~~

Cả hai nhánh đều tính tỷ lệ lỗi rồi chia cho 0,001 để có burn rate. Toán tử AND của PromQL chỉ giữ chuỗi thời gian bên trái khi có chuỗi tương ứng bên phải. Vì ví dụ đã tổng hợp mỗi nhánh thành một chuỗi không có nhãn, hai phía có thể khớp nhau. Nếu cần cảnh báo riêng theo region hoặc cluster, hãy giữ cùng một tập nhãn ở cả hai nhánh và xác minh phép ghép vector.

Trường for: 2m yêu cầu biểu thức kết hợp tiếp tục đúng trong 2 phút trước khi firing. Hai cửa sổ đã làm mượt dữ liệu, vì vậy không nên thêm một thời gian for quá dài nếu mục tiêu là phản ứng nhanh. Hãy tính tổng độ trễ do scrape interval, rule evaluation interval, cửa sổ ngắn, for và hệ thống notification.

clamp_min trong ví dụ chỉ tránh phép chia cho mẫu số bằng 0. Nó không biến việc không có traffic thành bằng chứng khỏe mạnh. Nếu không có request, biểu thức có thể không trả về chuỗi thời gian hoặc kết quả không có ý nghĩa thống kê. Cần có cảnh báo riêng cho mất telemetry, scrape failure, missing heartbeat hoặc mất traffic bất thường ở luồng vốn phải hoạt động.

## 7. Ví dụ medium burn và slow burn

Không phải mọi suy giảm đều cần page ngay. Các cửa sổ dài hơn giúp nhận biết mức tiêu thụ budget có thể không gây gián đoạn tức thời nhưng vẫn đe dọa mục tiêu trong cả chu kỳ.

Với SLO 30 ngày:

- **Medium burn:** tiêu thụ 5% budget trong 6 giờ tương ứng burn rate 6x. Có thể ghép cửa sổ 30 phút và 6 giờ, yêu cầu cả hai vượt 6x.
- **Slow burn:** tiêu thụ 10% budget trong 3 ngày tương ứng burn rate 1x. Có thể ghép cửa sổ 6 giờ và 3 ngày, yêu cầu cả hai vượt 1x.

Một hệ thống có thể định tuyến medium burn tới on-call nếu luồng nghiệp vụ quan trọng và budget đang giảm nhanh; hệ thống khác có thể tạo ticket ưu tiên cao. Slow burn thường phù hợp với ticket và review trong giờ làm việc, trừ khi SLO hoặc chính sách tổ chức yêu cầu mức phản ứng khác.

Nên giữ các rule tách biệt để mỗi rule có severity, owner, summary và runbook phù hợp. Nếu gộp tất cả vào một alert, người nhận khó biết mức tiêu thụ budget và thời hạn phản ứng khác nhau như thế nào.

## 8. Chọn cửa sổ theo SLO period và đặc tính tải

Không thể sao chép nguyên cặp 5m/1h sang mọi dịch vụ. Hãy chọn cửa sổ dựa trên:

- **SLO period:** 7 ngày, 30 ngày hay một chu kỳ khác.
- **Tốc độ tác động:** lỗi có gây thiệt hại trong vài phút hay chỉ sau nhiều giờ?
- **Traffic và số mẫu:** cửa sổ ngắn có đủ request để tỷ lệ ổn định không?
- **Độ trễ telemetry:** metric đến chậm hoặc scrape thưa làm giảm khả năng phát hiện nhanh.
- **Thời gian phản ứng:** người trực cần bao lâu để nhận, xác nhận và giảm thiểu?
- **Mức budget muốn bảo vệ:** chính sách muốn phát hiện khi tiêu thụ bao nhiêu phần trăm budget?

Nếu traffic thấp, cửa sổ 5 phút có thể không có đủ mẫu. Có thể kéo dài cửa sổ ngắn, dùng synthetic monitoring hoặc theo dõi sự kiện nghiệp vụ độc lập. Với batch job chạy một lần mỗi ngày, multi-window dựa trên request rate có thể không phù hợp; nên dùng deadline, completion và freshness của job.

Cửa sổ dài cũng cần ngắn hơn hoặc tương thích với SLO period. Một cửa sổ dài quá lớn có thể phản ứng sau khi phần lớn budget đã bị tiêu thụ. Cần mô phỏng lượng budget mất đi với từng burn rate và cửa sổ trước khi triển khai.

## 9. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ dùng cửa sổ ngắn | Page do spike ngắn và ít mẫu | Kết hợp cửa sổ dài để xác nhận tác động |
| Chỉ dùng cửa sổ dài | Phát hiện chậm hoặc page sau khi đã phục hồi | Thêm cửa sổ ngắn để xác nhận tình trạng hiện tại |
| Dùng AND nhưng cửa sổ ngắn quá dài | Sự cố mới không được xác nhận kịp | Chọn cửa sổ ngắn phù hợp tốc độ tác động |
| Dùng cửa sổ ngắn quá ít mẫu | Burn rate dao động mạnh | Kéo dài cửa sổ, kiểm tra traffic hoặc dùng synthetic check |
| Dùng sai allowed error ratio | Burn rate sai nhiều lần | Tính đúng 1 - SLO theo định nghĩa SLI |
| Coi burn rate là error ratio | Đặt threshold sai đơn vị | Ghi rõ burn rate là hệ số so với tỷ lệ lỗi cho phép |
| Không xử lý missing data | Mất telemetry có thể bị hiểu nhầm là bình thường | Có alert riêng cho nguồn dữ liệu và heartbeat |
| Thêm for quá dài | Độ trễ phát hiện cộng dồn | Tính tổng latency từ scrape đến notification |
| Không kiểm tra vector matching | AND không ghép đúng chuỗi thời gian | Giữ cùng label set ở hai nhánh và test PromQL |
| Chỉ có một severity | Không phân biệt fast, medium và slow burn | Tách rule và định tuyến theo mức độ |

Một sai lầm khác là đặt threshold theo phần trăm budget mà không kiểm tra thời gian. Ví dụ “tiêu thụ 2% budget” cần gắn với một cửa sổ cụ thể. Cùng 2% trong 1 giờ và 2% trong 1 ngày biểu thị tốc độ suy giảm rất khác nhau.

## 10. Kiểm thử logic multi-window trước khi page

Trước khi bật định tuyến production, hãy xác minh các tình huống sau bằng dữ liệu kiểm thử hoặc rule test:

1. **Bình thường:** cả cửa sổ ngắn và dài dưới ngưỡng, alert không firing.
2. **Spike ngắn:** cửa sổ ngắn vượt ngưỡng nhưng cửa sổ dài chưa vượt; alert AND không firing.
3. **Suy giảm kéo dài:** cả hai cửa sổ vượt ngưỡng và duy trì đủ thời gian; alert firing.
4. **Đã phục hồi:** cửa sổ dài còn phản ánh lỗi cũ nhưng cửa sổ ngắn đã bình thường; alert ngừng firing theo logic.
5. **Tải thấp:** ít request hoặc không có request; kết quả không tạo kết luận sai về SLI.
6. **Mất telemetry:** metric biến mất hoặc scrape lỗi; cảnh báo nguồn dữ liệu hoạt động độc lập.
7. **Lỗi theo vùng:** một region vượt ngưỡng; chỉ alert của region tương ứng firing nếu chính sách phân vùng yêu cầu.
8. **Notification:** alert firing được định tuyến tới đúng đội, severity và runbook.

Với Prometheus, có thể dùng promtool check rules để xác thực cú pháp và promtool test rules với dữ liệu đầu vào giả lập để kiểm tra thời điểm firing/resolved. Cần xác minh cả biểu thức PromQL trực tiếp trong môi trường có metric tương ứng, đặc biệt khi thêm label hoặc thay đổi cách tổng hợp.

Sau khi triển khai, so sánh thời điểm SLI suy giảm, lúc hai cửa sổ cùng vượt ngưỡng, lúc notification tới on-call và lúc dịch vụ phục hồi. Nếu cảnh báo đến muộn, xem lại cửa sổ ngắn, evaluation interval, for và thời gian notification. Nếu có quá nhiều page, xem lại ngưỡng burn rate, định nghĩa good/bad event, traffic thấp và các luồng không cần phản ứng khẩn cấp.

## 11. Quy trình thiết kế một cặp cửa sổ

Có thể dùng trình tự sau cho mỗi SLO alert:

1. Xác định SLI, SLO period và tỷ lệ lỗi cho phép.
2. Chọn lượng error budget có thể chấp nhận tiêu thụ trong một khoảng thời gian.
3. Tính burn rate threshold từ lượng budget và độ dài cửa sổ dài.
4. Chọn cửa sổ ngắn để xác nhận điều kiện vẫn đang diễn ra, cân nhắc traffic và độ trễ phát hiện.
5. Ghép hai điều kiện bằng AND với cùng ngưỡng hoặc ngưỡng được giải thích rõ.
6. Chọn severity, owner, notification route và runbook theo tốc độ tác động.
7. Kiểm thử spike ngắn, suy giảm kéo dài, phục hồi, traffic thấp và missing data.
8. Đo kết quả thực tế rồi hiệu chỉnh cửa sổ và threshold theo SLO.

Cần ghi lại vì sao chọn cặp cửa sổ, lượng budget tương ứng, hành động khi page và người chịu trách nhiệm review. Khi SLO period, traffic, telemetry hoặc thời gian phản ứng thay đổi, hãy đánh giá lại chính sách.

Kết hợp cửa sổ dài với cửa sổ ngắn giúp cảnh báo SLO cân bằng giữa tính nhạy và độ tin cậy. Cửa sổ dài cho biết mức suy giảm có ý nghĩa với error budget; cửa sổ ngắn xác nhận vấn đề vẫn đang diễn ra. Khi hai điều kiện được chọn theo SLO, lưu lượng và khả năng phản ứng, page sẽ có cơ sở rõ ràng hơn và người trực có thể tập trung vào sự cố cần hành động.
