# Thiết kế cảnh báo nhiều cửa sổ và nhiều mức burn rate

Một cảnh báo theo SLO cần trả lời hai câu hỏi: dịch vụ đang tiêu thụ ngân sách lỗi nhanh đến mức nào, và tình trạng đó có còn diễn ra ngay lúc này không? Chỉ nhìn một cửa sổ dài có thể khiến cảnh báo tiếp tục hoạt động sau khi sự cố đã được khắc phục. Chỉ nhìn một cửa sổ ngắn lại dễ phản ứng với dao động nhất thời. Kết hợp nhiều cửa sổ và nhiều mức tốc độ tiêu thụ ngân sách lỗi (burn rate) giúp phân biệt sự cố cần đánh thức người trực với suy giảm cần theo dõi hoặc tạo ticket.

Trong DEVOPS_ALERTING_STRATEGY, cảnh báo phải gắn với sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Thiết kế nhiều cửa sổ và nhiều mức burn rate biến mục tiêu SLO thành các điều kiện phản ứng cụ thể, có thể kiểm thử, định tuyến và liên kết với runbook.

## 1. Từ SLO đến ngân sách lỗi

SLO (Service Level Objective) là mục tiêu định lượng cho trải nghiệm hoặc kết quả dịch vụ trong một khoảng thời gian. Ví dụ, SLO khả dụng 99,9% trong 30 ngày nghĩa là tối đa 0,1% sự kiện đủ điều kiện được phép không đạt tiêu chí thành công trong kỳ đó.

Trước khi tạo cảnh báo, phải định nghĩa SLI và sự kiện đủ điều kiện:

- Với SLI khả dụng, xác định request hoặc giao dịch nào được tính là tốt và request nào được tính là lỗi.
- Với SLI độ trễ, xác định request nào được coi là tốt, ví dụ hoàn tất trong giới hạn 300 ms; request vượt giới hạn là sự kiện xấu.
- Với SLI tính đúng đắn hoặc tính kịp thời, định nghĩa kết quả sai hoặc dữ liệu quá hạn theo tiêu chí nghiệp vụ.
- Quy định cách xử lý request bị hủy hợp lệ, đầu vào không hợp lệ, retry, timeout và lỗi của phụ thuộc bên ngoài. Các quy tắc phải nhất quán với SLO đã thống nhất.

Ngân sách lỗi (error budget) là phần sự kiện xấu được phép trong kỳ SLO. Nếu SLO là 99,9%, tỷ lệ lỗi cho phép là:

\[
1 - 0.999 = 0.001 = 0.1\%
\]

Nếu trong kỳ có 1.000.000 request đủ điều kiện, ngân sách tương ứng là 1.000 request lỗi. Đây là cách quy đổi để hình dung; khi lưu lượng thay đổi, ngân sách theo số request thực tế cũng thay đổi.

SLO 99,9% không có nghĩa dịch vụ được phép lỗi 0,1% trong mọi phút. Ngân sách được tính trên toàn bộ cửa sổ SLO đã quy định. Một đợt lỗi tập trung trong vài phút có thể tiêu thụ phần lớn ngân sách và cần phản ứng nhanh, dù số liệu trung bình của cả tháng vẫn còn nằm gần mục tiêu.

## 2. Burn rate là gì và tính như thế nào?

Burn rate đo tốc độ tiêu thụ ngân sách lỗi so với tốc độ được phép nếu dịch vụ vừa đủ đạt SLO. Công thức:

\[
\text{Burn rate} = \frac{\text{Tỷ lệ sự kiện xấu quan sát được}}{1 - \text{SLO}}
\]

Với SLO khả dụng 99,9%, tỷ lệ lỗi cho phép là 0,1%. Nếu tỷ lệ lỗi quan sát trong một cửa sổ là 1,44%, burn rate là:

\[
\frac{1.44\%}{0.1\%} = 14.4
\]

Điều này có nghĩa dịch vụ đang tiêu thụ ngân sách lỗi nhanh gấp 14,4 lần tốc độ được phép. Burn rate bằng 1 tương ứng với tốc độ lỗi vừa đủ dùng hết ngân sách đúng vào cuối kỳ nếu tốc độ đó duy trì liên tục. Burn rate lớn hơn 1 nghĩa là ngân sách đang cạn nhanh hơn kế hoạch; burn rate nhỏ hơn 1 nghĩa là tốc độ hiện tại thấp hơn mức cho phép trung bình.

Với SLO có kỳ đánh giá dài (T), nếu burn rate (B) giữ ổn định trong một khoảng (W), tỷ lệ ngân sách bị tiêu thụ xấp xỉ:

\[
\text{Budget consumed} = B \times \frac{W}{T}
\]

Ví dụ kỳ SLO 30 ngày:

| Burn rate | Khoảng thời gian duy trì | Phần ngân sách tháng bị tiêu thụ xấp xỉ |
|---:|---:|---:|
| 14,4x | 1 giờ | 2% |
| 6x | 6 giờ | 5% |
| 3x | 1 ngày | 10% |
| 1x | 3 ngày | 10% |

Công thức này giúp chọn ngưỡng theo mức ngân sách tổ chức sẵn sàng tiêu thụ trước khi cần hành động. Nó giả định burn rate tương đối ổn định trong khoảng đang xét; với dữ liệu biến động, đây là ước lượng dựa trên tỷ lệ quan sát trong cửa sổ.

## 3. Vì sao cần nhiều cửa sổ?

Một cửa sổ dài và một cửa sổ ngắn cung cấp hai góc nhìn bổ sung:

- **Cửa sổ dài** cho biết mức tiêu thụ ngân sách trong một khoảng đủ lớn để xác nhận sự cố có tác động đáng kể.
- **Cửa sổ ngắn** xác nhận tình trạng xấu vẫn đang diễn ra gần thời điểm hiện tại.

Nếu chỉ dùng cửa sổ dài, một đợt lỗi đã kết thúc vẫn có thể giữ tỷ lệ lỗi trung bình cao trong phần còn lại của cửa sổ. Cảnh báo có thể tiếp tục firing dù dịch vụ đã phục hồi. Nếu chỉ dùng cửa sổ ngắn, một spike ngắn hoặc ít request lỗi có thể vượt ngưỡng và gây page không cần thiết.

Với cảnh báo nhiều cửa sổ, thường yêu cầu cả hai điều kiện cùng đúng:

```text
burn rate trên cửa sổ dài vượt ngưỡng
AND
burn rate trên cửa sổ ngắn vượt cùng ngưỡng
```

Cửa sổ dài xác nhận ngân sách đã bị tiêu thụ đủ đáng kể; cửa sổ ngắn xác nhận cần phản ứng ngay. Khi điều kiện ngắn không còn đúng, cảnh báo có thể phục hồi sớm hơn thay vì chờ toàn bộ cửa sổ dài trôi qua.

Các cặp thường gặp có cửa sổ ngắn bằng khoảng một phần mười hai cửa sổ dài:

| Cửa sổ dài | Cửa sổ ngắn | Mục đích |
|---:|---:|---|
| 1 giờ | 5 phút | Phát hiện burn rất nhanh |
| 6 giờ | 30 phút | Phát hiện suy giảm kéo dài trong vài giờ |
| 1 ngày | 2 giờ | Theo dõi mức tiêu thụ ngân sách trong ngày |
| 3 ngày | 6 giờ | Phát hiện xu hướng suy giảm chậm nhưng liên tục |

Đây là các cặp tham khảo, không phải cấu hình bắt buộc. Cần điều chỉnh theo kỳ SLO, lưu lượng, mức độ quan trọng và thời gian đội trực cần để xử lý.

## 4. Nhiều mức burn rate để phân loại hành động

Không phải mọi lần tiêu thụ ngân sách nhanh đều cần đánh thức người trực. Nhiều mức burn rate giúp định tuyến theo mức khẩn cấp và lượng ngân sách có nguy cơ mất.

Một cấu hình tham khảo cho SLO 30 ngày:

| Mức phản ứng | Burn rate | Cặp cửa sổ dài/ngắn | Ngân sách tiêu thụ xấp xỉ nếu duy trì ở cửa sổ dài | Hành động |
|---|---:|---:|---:|---|
| Page nhanh | 14,4x | 1 giờ / 5 phút | 2% trong 1 giờ | Đánh thức người trực, điều tra ngay |
| Page kéo dài | 6x | 6 giờ / 30 phút | 5% trong 6 giờ | Đánh thức hoặc chuyển cấp theo chính sách trực |
| Ticket ưu tiên | 3x | 1 ngày / 2 giờ | 10% trong 1 ngày | Tạo ticket ưu tiên, xử lý trong giờ làm việc hoặc theo SLA nội bộ |
| Ticket theo dõi | 1x | 3 ngày / 6 giờ | 10% trong 3 ngày | Điều tra xu hướng và lập kế hoạch giảm tiêu thụ ngân sách |

Hai mức page bao phủ tình trạng tiêu thụ ngân sách nhanh; hai mức ticket bao phủ suy giảm chậm hơn. Một dịch vụ quan trọng có thể chọn ngưỡng thấp hơn hoặc định tuyến ticket nhanh hơn. Một dịch vụ ít quan trọng có thể chọn ngưỡng khác, nhưng mọi thay đổi phải dựa trên tác động và thời gian phản ứng đã thống nhất.

Không nên sao chép các con số này mà không kiểm tra kỳ SLO. Nếu kỳ SLO là 7 ngày thay vì 30 ngày, cùng một burn rate và khoảng thời gian sẽ tiêu thụ phần ngân sách khác. Hãy dùng công thức (B \times W/T) để tính lại.

## 5. Ví dụ tính toán cho SLO 99,9% trong 30 ngày

Giả sử dịch vụ checkout có SLO tỷ lệ giao dịch thành công 99,9% trong 30 ngày. Tỷ lệ lỗi cho phép là 0,1%.

Trong một giờ gần nhất, hệ thống quan sát tỷ lệ lỗi 1,44%:

\[
\text{Burn rate}_{1h} = \frac{1.44\%}{0.1\%} = 14.4x
\]

Trong năm phút gần nhất, tỷ lệ lỗi cũng là 1,6%:

\[
\text{Burn rate}_{5m} = \frac{1.6\%}{0.1\%} = 16x
\]

Cả hai cửa sổ đều vượt 14,4x, nên điều kiện page nhanh có thể kích hoạt. Nếu tỷ lệ lỗi trong cửa sổ một giờ vẫn là 1,44% nhưng năm phút gần nhất đã giảm còn 0,2%, burn rate ngắn là 2x. Điều kiện `AND` không còn đúng; sự cố có thể đã được khắc phục và page không cần tiếp tục hoạt động chỉ vì số liệu của cửa sổ dài còn mang theo lỗi cũ.

Ngược lại, nếu năm phút gần nhất vượt 14,4x nhưng cửa sổ một giờ chỉ ở 2x, một spike ngắn có thể chưa tiêu thụ đủ ngân sách để kích hoạt page nhanh. Hệ thống vẫn có thể ghi nhận tín hiệu, nhưng cần xem xét một cảnh báo khác nếu hành trình hoặc một giao dịch cụ thể có tác động nghiêm trọng.

## 6. Triển khai multi-window, multi-burn-rate trong Prometheus

Trước tiên, chuẩn hóa các recording rule để tính tỷ lệ request lỗi theo từng cửa sổ. Ví dụ dưới đây dùng counter `http_requests_total`; tên metric và nhãn cần khớp với instrumentation thực tế:

```yaml
groups:
  - name: checkout-slo-recording
    interval: 30s
    rules:
      - record: checkout:request_error_ratio:rate5m
        expr: |
          sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m]))
      - record: checkout:request_error_ratio:rate1h
        expr: |
          sum(rate(http_requests_total{service="checkout",code=~"5.."}[1h]))
          /
          sum(rate(http_requests_total{service="checkout"}[1h]))
      - record: checkout:request_error_ratio:rate30m
        expr: |
          sum(rate(http_requests_total{service="checkout",code=~"5.."}[30m]))
          /
          sum(rate(http_requests_total{service="checkout"}[30m]))
      - record: checkout:request_error_ratio:rate6h
        expr: |
          sum(rate(http_requests_total{service="checkout",code=~"5.."}[6h]))
          /
          sum(rate(http_requests_total{service="checkout"}[6h]))
```

Các recording rule này tạo tỷ lệ lỗi; burn rate được tính bằng cách chia tỷ lệ đó cho tỷ lệ lỗi cho phép `0.001` của SLO 99,9%. Có thể tiếp tục tạo rule cho 2h, 1d, 6h và 3d để hỗ trợ các mức ticket.

Ví dụ alert rule page nhanh yêu cầu cả cửa sổ 1 giờ và 5 phút vượt 14,4x:

```yaml
groups:
  - name: checkout-slo-alerts
    interval: 30s
    rules:
      - alert: CheckoutErrorBudgetBurnFast
        expr: |
          (
            checkout:request_error_ratio:rate5m / 0.001 > 14.4
          )
          and
          (
            checkout:request_error_ratio:rate1h / 0.001 > 14.4
          )
        labels:
          severity: page
          service: checkout
          slo: checkout-availability
        annotations:
          summary: "Checkout đang tiêu thụ nhanh ngân sách lỗi"
          description: "Burn rate vượt 14,4x trên cửa sổ 1 giờ và 5 phút. Kiểm tra SLI và runbook."
          runbook_url: "https://runbooks.example/checkout-slo"
```

Alert rule page kéo dài có thể dùng cặp 6 giờ và 30 phút với ngưỡng 6x. Ticket ưu tiên dùng cặp 1 ngày và 2 giờ với ngưỡng 3x; ticket theo dõi dùng cặp 3 ngày và 6 giờ với ngưỡng 1x. Mỗi mức nên có tên, severity và route rõ ràng để Alertmanager hoặc hệ thống tương đương xử lý đúng.

Đoạn cấu hình trên là ví dụ minh họa cho một dịch vụ và một SLO. Trong hệ thống thực, nên giữ nhãn nhất quán giữa recording rule ở hai cửa sổ để phép `and` ghép đúng chuỗi thời gian. Nếu tính cho nhiều dịch vụ hoặc khu vực, hãy tổng hợp theo các nhãn cần thiết như `service` và `region`, đồng thời dùng `on(...)` hoặc `ignoring(...)` có chủ đích khi ghép vector. Tránh vô tình ghép cảnh báo của hai dịch vụ khác nhau.

### Điều kiện `for` và chu kỳ đánh giá

Chu kỳ đánh giá rule (`interval`) quyết định tần suất Prometheus tính biểu thức. Cửa sổ `[5m]` hoặc `[1h]` quyết định khoảng dữ liệu được dùng. Thuộc tính `for` giữ cảnh báo ở trạng thái pending cho đến khi biểu thức tiếp tục đúng trong thời gian yêu cầu.

Với multi-window alert, cửa sổ ngắn đã đóng vai trò xác nhận tình trạng gần hiện tại. Thêm `for` dài có thể làm chậm page ngoài dự kiến. Chỉ thêm `for` ngắn nếu dữ liệu thực tế cho thấy cần chống dao động; tính tổng độ trễ gồm scrape interval, evaluation interval, cửa sổ, `for`, thời gian Alertmanager chờ và thời gian gửi thông báo.

## 7. Lưu lượng thấp, thiếu dữ liệu và các trường hợp đặc biệt

Burn rate là tỷ lệ, nên có thể rất lớn khi chỉ có một vài request lỗi. Với dịch vụ ít lưu lượng, một lỗi đơn lẻ có thể làm tỷ lệ lỗi vượt xa ngưỡng dù số người dùng bị ảnh hưởng rất nhỏ. Tuy nhiên, không được thêm điều kiện số mẫu tối thiểu một cách máy móc nếu một giao dịch duy nhất có hậu quả lớn.

Hãy cân nhắc các cách sau:

- Hiển thị cùng lúc tỷ lệ lỗi, số lỗi tuyệt đối và tổng số request trong cửa sổ.
- Đặt điều kiện lưu lượng tối thiểu cho những cảnh báo tỷ lệ khi SLI và nghiệp vụ cho phép.
- Dùng cảnh báo riêng cho giao dịch quan trọng, trạng thái nghiệp vụ không thể phục hồi hoặc lỗi bảo mật.
- Với luồng ít request, cân nhắc cửa sổ dài hơn để có mẫu đại diện, nhưng không kéo dài đến mức bỏ lỡ tác động cần page.
- Phân biệt không có lưu lượng hợp lệ với metric không được thu thập. Không có dữ liệu không có nghĩa tỷ lệ lỗi bằng 0.

Với Prometheus, nếu mẫu số bằng 0 hoặc chuỗi thời gian biến mất, phép chia có thể không tạo kết quả. Cần có cảnh báo cho tình trạng thiếu telemetry hoặc dịch vụ không phát request trong khi dự kiến phải có lưu lượng. Có thể dùng metric `up`, heartbeat hoặc tín hiệu synthetic để kiểm tra đường đo.

Đối với SLO độ trễ, định nghĩa sự kiện xấu theo từng request vượt ngưỡng độ trễ rồi tính tỷ lệ sự kiện xấu. Không lấy p99 rồi chia trực tiếp cho tỷ lệ lỗi cho phép; burn rate phải dùng tỷ lệ bad events trên tổng eligible events theo định nghĩa SLI.

## 8. Chọn ngưỡng và cửa sổ theo mức độ nghiệp vụ

Các giá trị tham khảo chỉ là điểm bắt đầu. Trước khi áp dụng, cần xem xét:

1. **Kỳ SLO:** 7, 28, 30 hoặc 90 ngày sẽ làm tỷ lệ ngân sách tiêu thụ khác nhau.
2. **Mức quan trọng của hành trình:** thanh toán, đăng nhập hoặc ghi nhận giao dịch có thể cần phản ứng nhanh hơn chức năng ít quan trọng.
3. **Lưu lượng và phân bố:** dịch vụ có lưu lượng theo mùa, theo giờ hoặc tập trung ở một khu vực cần kiểm tra riêng.
4. **Thời gian phát hiện mong muốn:** thời gian từ khi tác động bắt đầu đến khi page phải đủ ngắn để còn giảm thiểu được thiệt hại.
5. **Khả năng khắc phục:** đội trực có runbook, quyền thao tác và phụ thuộc cần thiết để xử lý ở thời điểm nhận page hay không.
6. **Chất lượng dữ liệu:** scrape interval, event time, dữ liệu đến muộn, sampling và missing series có làm sai phép tính không.

Hãy phát lại dữ liệu lịch sử của các sự cố đã biết để xem từng cặp cửa sổ sẽ kích hoạt ở thời điểm nào, bỏ sót trường hợp nào và tạo bao nhiêu cảnh báo không cần hành động. Điều chỉnh ngưỡng dựa trên bằng chứng, rồi ghi lại lý do và chủ sở hữu của quyết định.

## 9. Định tuyến, grouping và inhibition cho nhiều mức cảnh báo

Các mức burn rate cần tạo ra hành động khác nhau:

- **Page:** gửi tới người trực hiện tại và đội sở hữu dịch vụ; nội dung cần có tác động, burn rate, hai cửa sổ đã vượt ngưỡng, thời điểm bắt đầu và runbook.
- **Ticket ưu tiên:** tạo công việc có chủ sở hữu và thời hạn xử lý theo quy ước nội bộ; đưa vào kênh theo dõi thay vì đánh thức người trực nếu không cần can thiệp tức thời.
- **Ticket theo dõi:** cung cấp xu hướng, mức ngân sách đã tiêu thụ và đề xuất xem xét trong kỳ vận hành tiếp theo.

Grouping nên gộp theo các nhãn ổn định như `service`, `slo`, `environment`, `region` và `severity`. Không group theo `request_id`, `trace_id` hoặc nhãn có giá trị thay đổi liên tục. Khi một page nhanh đang hoạt động, có thể dùng inhibition để giảm thông báo ticket cấp thấp liên quan đến cùng dịch vụ và SLO, nhưng phải giữ các cảnh báo độc lập ở khu vực hoặc hành trình khác.

Không nên để cảnh báo cấp thấp che khuất một page nghiêm trọng khác. Quy tắc inhibition cần xác định chính xác nhãn nguồn và nhãn đích, phạm vi dịch vụ/khu vực, đồng thời được kiểm thử khi hai sự cố xảy ra độc lập.

Thông báo cần giúp người nhận hiểu đây là mức burn nào, hai cửa sổ nào đã thỏa điều kiện, SLO và error budget tương ứng, và hành động mong đợi. Một con số burn rate đơn lẻ không đủ để hướng dẫn xử lý.

## 10. Kiểm thử cảnh báo nhiều cửa sổ và nhiều mức burn rate

Trước khi bật page, hãy kiểm thử từ phép tính SLI tới thông báo cuối cùng:

1. **Kiểm tra SLI:** xác nhận good events, bad events, eligible events và kỳ SLO khớp định nghĩa đã phê duyệt.
2. **Kiểm tra phép tính:** tạo dữ liệu có tỷ lệ lỗi đã biết và xác nhận burn rate bằng tỷ lệ lỗi chia cho tỷ lệ lỗi cho phép.
3. **Spike ngắn:** làm cửa sổ ngắn vượt ngưỡng nhưng cửa sổ dài chưa vượt; xác nhận page nhanh không kích hoạt.
4. **Sự cố kéo dài:** làm cả hai cửa sổ của page nhanh vượt ngưỡng; xác nhận cảnh báo firing và định tuyến tới người trực.
5. **Phục hồi:** khôi phục tỷ lệ lỗi để cửa sổ ngắn xuống dưới ngưỡng trong khi cửa sổ dài còn cao; xác nhận page được giải quyết theo điều kiện đã định.
6. **Burn trung bình:** mô phỏng các cặp 6x, 3x và 1x; xác nhận từng mức page/ticket được kích hoạt đúng cặp cửa sổ và ngưỡng.
7. **Lưu lượng thấp:** thử một hoặc vài request lỗi, không có request và mất metric; xác nhận không diễn giải thiếu dữ liệu thành trạng thái khỏe.
8. **Nhiều dịch vụ/khu vực:** xác nhận vector matching không ghép nhầm chuỗi thời gian và một khu vực lỗi không làm che khuất khu vực khác.
9. **Grouping và inhibition:** xác nhận page và ticket liên quan được gộp hoặc inhibit đúng phạm vi, trong khi cảnh báo độc lập vẫn tới người nhận.
10. **Runbook và chuyển cấp:** xác nhận người trực mở được dashboard, truy vấn và runbook; quy trình chuyển cấp hoạt động khi không có phản hồi.

Sau diễn tập, đo thời gian từ lúc SLI bắt đầu xấu đi đến lúc rule firing, thời gian Alertmanager gửi thông báo, tỷ lệ page không cần hành động và lượng ngân sách đã tiêu thụ trước khi có người phản ứng. Ghi lại các tình huống bị bỏ sót và điều chỉnh cặp cửa sổ hoặc mức burn rate nếu cần.

## 11. Mẫu đặc tả cảnh báo SLO

Mẫu sau giúp chủ sở hữu dịch vụ, SRE và đội trực thống nhất trước khi triển khai:

```text
Tên dịch vụ và hành trình người dùng:
SLI và định nghĩa good/bad/eligible events:
SLO và kỳ đánh giá:
Tỷ lệ lỗi cho phép (1 - SLO):
Nguồn metric và cách xử lý missing data:
Burn rate = error ratio / allowed error ratio:
Mức phản ứng: page / ticket ưu tiên / ticket theo dõi
Ngưỡng burn rate:
Cửa sổ dài:
Cửa sổ ngắn:
Điều kiện kết hợp: AND / quy tắc khác đã phê duyệt
Evaluation interval và thời gian for:
Điều kiện lưu lượng tối thiểu:
Ngưỡng phục hồi và cách đóng cảnh báo:
Severity, routing, grouping và inhibition:
Dashboard, truy vấn và runbook:
Kịch bản kiểm thử spike, kéo dài, phục hồi và thiếu dữ liệu:
Chủ sở hữu, người phê duyệt và ngày xem xét lại:
```

Trước khi đưa vào production, hãy xác nhận mọi ngưỡng đều gắn với một SLO cụ thể, cửa sổ dài phản ánh ngân sách tiêu thụ có ý nghĩa, cửa sổ ngắn xác nhận tình trạng hiện tại, mức cảnh báo dẫn tới hành động rõ ràng và đường truyền tới đội trực đã được kiểm thử. Khi đó, burn rate không chỉ là một con số trên dashboard mà trở thành cơ sở nhất quán để quyết định khi nào cần page, khi nào tạo ticket và khi nào cần xem xét lại chất lượng dịch vụ.
