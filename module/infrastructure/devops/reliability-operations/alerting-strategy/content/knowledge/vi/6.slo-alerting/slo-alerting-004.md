# Xác định tốc độ tiêu thụ ngân sách lỗi (burn rate)

Một dịch vụ có thể đang phát sinh lỗi nhưng mức độ khẩn cấp không chỉ phụ thuộc vào số lỗi tuyệt đối. Cần biết lỗi đang tiêu thụ phần ngân sách độ tin cậy được phép nhanh đến đâu và nếu xu hướng tiếp tục thì SLO sẽ bị ảnh hưởng như thế nào. **Burn rate** giúp chuẩn hóa tỷ lệ lỗi hiện tại theo tỷ lệ lỗi mà SLO cho phép, từ đó đội vận hành có thể nhận biết sự cố đang tiêu thụ error budget nhanh hay chậm và chọn mức phản hồi phù hợp.

Trong module **DEVOPS_ALERTING_STRATEGY**, burn rate là cơ sở quan trọng để thiết kế cảnh báo theo SLO. Nó kết nối tín hiệu sức khỏe dịch vụ với mức độ ảnh hưởng tới người dùng, giúp xác định khi nào cần page đội trực, khi nào chỉ cần ticket hoặc theo dõi. Để dùng đúng, nhóm phải định nghĩa SLI chính xác, xác định error budget, tính tỷ lệ sự kiện lỗi nhất quán và chọn cửa sổ đánh giá phù hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích SLI, SLO và error budget liên hệ với burn rate như thế nào.
2. Tính burn rate từ tỷ lệ sự kiện lỗi và tỷ lệ lỗi cho phép.
3. Ước lượng tốc độ tiêu thụ error budget trong một cửa sổ thời gian.
4. Thiết kế cảnh báo multi-window, multi-burn-rate để cân bằng tốc độ và độ tin cậy.
5. Nhận biết các sai lệch do định nghĩa SLI, traffic thấp, no-data, retry hoặc phân loại sự kiện không nhất quán.
6. Kiểm thử cảnh báo burn rate và liên kết kết quả với hành động vận hành.

## 1. SLI, SLO và error budget

Burn rate chỉ có ý nghĩa khi SLI và SLO đã được định nghĩa rõ.

- **SLI (Service Level Indicator):** phép đo định lượng một khía cạnh chất lượng dịch vụ mà người dùng quan tâm, ví dụ tỷ lệ request hợp lệ hoàn tất thành công hoặc tỷ lệ giao dịch hoàn tất trong thời gian mục tiêu.
- **SLO (Service Level Objective):** mục tiêu đặt cho SLI trong một cửa sổ đánh giá, ví dụ 99,9% request hợp lệ thành công trong 30 ngày.
- **Error budget:** phần không đạt SLI được phép theo SLO. Với SLO 99,9%, tỷ lệ lỗi cho phép là 0,1% trong cửa sổ đánh giá.

Nếu SLI đo tỷ lệ sự kiện tốt, ta có:

\[
\text{Allowed error ratio} = 1 - \text{SLO}
\]

Với SLO 99,9%:

\[
1 - 0.999 = 0.001 = 0.1\%
\]

Nếu có 1.000.000 request hợp lệ trong cửa sổ SLO, error budget tương ứng là 1.000 request lỗi. Đây là ví dụ cho SLO dựa trên request; với SLI dựa trên thời gian, phiên hoặc giao dịch, đơn vị budget sẽ theo cách SLI đó đếm sự kiện tốt và xấu.

SLO phải xác định rõ request nào được tính, thế nào là thành công, thế nào là lỗi và những trường hợp nào bị loại khỏi phép đo. Nếu dashboard và alert rule dùng hai định nghĩa khác nhau, burn rate tính ra có thể không phản ánh đúng ngân sách mà nhóm đang quản lý.

## 2. Burn rate là gì?

**Burn rate** là tỷ số giữa tỷ lệ sự kiện lỗi đang quan sát được và tỷ lệ lỗi cho phép theo SLO:

\[
\text{Burn rate} = \frac{\text{Observed error ratio}}{\text{Allowed error ratio}}
\]

Burn rate được chuẩn hóa theo SLO, vì vậy có thể diễn giải như sau:

| Burn rate | Diễn giải |
|---:|---|
| `0` | Không ghi nhận sự kiện lỗi trong cửa sổ đo |
| `0.5` | Tốc độ lỗi bằng một nửa mức cho phép |
| `1` | Đang tiêu thụ error budget đúng tốc độ cho phép để dùng hết budget vào cuối cửa sổ SLO nếu xu hướng duy trì |
| `2` | Tốc độ tiêu thụ gấp đôi mức cho phép |
| `14.4` | Tốc độ tiêu thụ gấp 14,4 lần mức cho phép; budget có thể cạn nhanh nếu xu hướng tiếp tục |

Burn rate bằng 1 không có nghĩa là dịch vụ không lỗi. Nó có nghĩa tỷ lệ lỗi đang đúng bằng tỷ lệ được phép theo SLO. Burn rate lớn hơn 1 cho biết ngân sách đang bị tiêu thụ nhanh hơn kế hoạch.

### Ví dụ tính burn rate

Giả sử SLO là 99,9%, do đó allowed error ratio là 0,1%. Trong một cửa sổ đo gần đây, 1,44% request hợp lệ bị lỗi.

\[
\text{Burn rate} = \frac{1.44\%}{0.1\%} = 14.4
\]

Tỷ lệ lỗi hiện tại cao gấp 14,4 lần tỷ lệ lỗi cho phép. Đây là tín hiệu tiêu thụ ngân sách nhanh và có thể cần page nếu dữ liệu đủ tin cậy, phạm vi ảnh hưởng đáng kể và chính sách phản hồi của dịch vụ xác định mức này là khẩn cấp.

Burn rate không trực tiếp cho biết nguyên nhân. Nó cho biết tốc độ suy giảm so với SLO; người trực vẫn cần dashboard, logs, traces và runbook để tìm thành phần gây lỗi.

## 3. Tính phần error budget đã tiêu thụ

Với SLO dựa trên số request hoặc sự kiện, phần budget đã tiêu thụ có thể tính trực tiếp bằng số sự kiện lỗi chia cho số lỗi tối đa được phép trong cùng tập sự kiện:

\[
\text{Budget consumed} = \frac{\text{Observed bad events}}{\text{Eligible events} \times \text{Allowed error ratio}}
\]

Ví dụ: có 200.000 request hợp lệ trong một khoảng thống kê, SLO cho phép 0,1% lỗi nên số lỗi được phép tương ứng là 200. Nếu ghi nhận 80 request lỗi:

\[
\frac{80}{200000 \times 0.001} = 0.4 = 40\%
\]

Trong tập 200.000 request này, số lỗi quan sát bằng 40% lượng lỗi cho phép của chính tập request đó. Để xác định phần error budget đã tiêu thụ trong toàn bộ cửa sổ SLO, cần dùng tổng số sự kiện hợp lệ của toàn cửa sổ làm cơ sở so sánh. Đây là phép tính theo số sự kiện; cần dùng đúng mẫu số của SLI và cửa sổ SLO.

Với burn rate gần như không đổi và lưu lượng tương đối ổn định, có thể ước lượng phần ngân sách tiêu thụ theo thời gian:

\[
\text{Budget consumed fraction} \approx \text{Burn rate} \times \frac{\text{Elapsed time}}{\text{SLO window}}
\]

Ví dụ SLO 30 ngày, burn rate 14,4 duy trì trong 1 giờ:

\[
14.4 \times \frac{1}{30 \times 24} = 0.02 = 2\%
\]

Nếu tốc độ này kéo dài, dịch vụ tiêu thụ khoảng 2% error budget trong một giờ. Phép ước lượng theo thời gian giả định traffic phân bố tương đối ổn định. Với SLO dựa trên request khi traffic thay đổi mạnh theo giờ hoặc ngày, hãy tính số sự kiện lỗi thực tế trên tổng budget sự kiện thay vì chỉ ngoại suy theo thời gian.

## 4. Chọn ngưỡng burn rate theo mức độ khẩn cấp

Ngưỡng burn rate nên trả lời câu hỏi: nếu tốc độ lỗi này tiếp tục, bao nhiêu phần error budget sẽ bị tiêu thụ trước khi đội vận hành có thể phản hồi? Ngưỡng cần gắn với cửa sổ SLO, mục tiêu phản hồi, lưu lượng và mức độ ảnh hưởng người dùng.

Với SLO 30 ngày, các mức minh họa thường dùng để xây dựng chính sách nhiều cấp gồm:

| Mức | Burn rate | Cửa sổ dài | Cửa sổ ngắn | Budget tiêu thụ xấp xỉ nếu tốc độ duy trì trên cửa sổ dài |
|---|---:|---:|---:|---:|
| Fast burn | `14.4` | `1h` | `5m` | `2%` trong 1 giờ |
| Medium burn | `6` | `6h` | `30m` | `5%` trong 6 giờ |
| Slow burn | `1` | `3d` | `6h` | `10%` trong 3 ngày |

Các cặp ngưỡng và cửa sổ này là ví dụ tham khảo cho SLO 30 ngày. Với cửa sổ SLO khác, mức tiêu thụ budget tương ứng sẽ thay đổi. Tổ chức cần chọn chính sách theo thời gian phản hồi thực tế và mức budget có thể chấp nhận trước khi page hoặc tạo ticket.

Fast burn thường cần page vì ngân sách bị tiêu thụ rất nhanh. Medium burn cũng có thể cần page trong giờ trực hoặc theo chính sách dịch vụ. Slow burn thường phù hợp với cảnh báo ít khẩn cấp hơn, ticket hoặc review xu hướng, trừ khi chức năng có yêu cầu đặc biệt.

Không nên quyết định severity chỉ từ một con số. Cần xét thêm số lượng người dùng bị ảnh hưởng, chức năng quan trọng, region, traffic và khả năng hành động. Một burn rate cao trên vài request thử nghiệm có thể cần xác minh; một lỗi nghiêm trọng trong hành trình thanh toán có thể cần xử lý khẩn cấp dù số lượng request nhỏ.

## 5. Multi-window, multi-burn-rate alerting

Một cửa sổ dài giúp xác nhận xu hướng lỗi có ý nghĩa, nhưng có thể vẫn vượt ngưỡng một thời gian sau khi sự cố đã được khắc phục vì dữ liệu lỗi còn nằm trong cửa sổ. Một cửa sổ ngắn phản ứng nhanh với thay đổi gần đây, nhưng dễ dao động khi traffic thấp hoặc có một đợt lỗi thoáng qua.

**Multi-window, multi-burn-rate alerting** kết hợp hai cửa sổ cho cùng một mức burn rate:

- Cửa sổ dài xác nhận tốc độ tiêu thụ budget đủ bền vững.
- Cửa sổ ngắn xác nhận tình trạng vẫn đang xảy ra gần thời điểm đánh giá.
- Page chỉ kích hoạt khi cả hai điều kiện cùng vượt ngưỡng (logic AND), giúp giảm cảnh báo trễ sau khi sự cố đã hồi phục.

Ví dụ với fast burn, rule có thể yêu cầu burn rate 5 phút và 1 giờ cùng lớn hơn 14,4. Nếu cửa sổ 1 giờ vẫn cao nhưng 5 phút đã trở về bình thường, có thể sự cố đã kết thúc; rule không cần tiếp tục tạo page mới cho trạng thái đã hồi phục.

Đối với slow burn, cặp cửa sổ dài/ngắn có thể là 3 ngày và 6 giờ. Cửa sổ dài giữ khả năng phát hiện xu hướng tiêu thụ budget kéo dài; cửa sổ ngắn kiểm tra tình trạng hiện tại vẫn có vấn đề.

## 6. Ví dụ PromQL cho burn rate

Giả sử hệ thống có metric `checkout_requests_total`, nhãn `result="bad"` biểu thị request hợp lệ không đạt SLI và `result="good"` biểu thị request đạt SLI. SLO là 99,9%, nên tỷ lệ lỗi cho phép là 0,001.

Tỷ lệ lỗi trong 5 phút:

```promql
sum(rate(checkout_requests_total{environment="production", result="bad"}[5m]))
/
sum(rate(checkout_requests_total{environment="production"}[5m]))
```

Burn rate trong 5 phút:

```promql
(
  sum(rate(checkout_requests_total{environment="production", result="bad"}[5m]))
  /
  sum(rate(checkout_requests_total{environment="production"}[5m]))
) / 0.001
```

Recording rules có thể chuẩn hóa biểu thức để nhiều alert rule dùng cùng một định nghĩa:

```yaml
groups:
  - name: checkout-slo-recording
    interval: 30s
    rules:
      - record: checkout:error_ratio:rate5m
        expr: |
          sum(rate(checkout_requests_total{environment="production", result="bad"}[5m]))
          /
          sum(rate(checkout_requests_total{environment="production"}[5m]))
      - record: checkout:error_ratio:rate1h
        expr: |
          sum(rate(checkout_requests_total{environment="production", result="bad"}[1h]))
          /
          sum(rate(checkout_requests_total{environment="production"}[1h]))
```

Alert rule fast burn minh họa:

```yaml
groups:
  - name: checkout-slo-alerts
    rules:
      - alert: CheckoutSLOFastBurn
        expr: |
          (checkout:error_ratio:rate5m > 14.4 * 0.001)
          and
          (checkout:error_ratio:rate1h > 14.4 * 0.001)
        labels:
          severity: page
          team: commerce-platform
          service: checkout
        annotations:
          summary: "Checkout đang tiêu thụ error budget với tốc độ cao"
          description: "Burn rate vượt 14.4 trên cả cửa sổ 5 phút và 1 giờ"
          runbook: "<checkout-slo-runbook-reference>"
```

Các ví dụ giả định nhãn `result` phân loại đúng các request thuộc SLI, mẫu số không bao gồm traffic ngoài phạm vi và hai recording rule trả về cùng tập nhãn để phép toán `and` ghép đúng chuỗi thời gian. Cần xử lý trường hợp không có mẫu hoặc mẫu số bằng 0; không để no-data bị hiểu nhầm thành tỷ lệ lỗi bằng 0. Ngưỡng `0.001` phải lấy từ SLO thực tế, không sao chép nếu SLO thay đổi.

## 7. Xử lý traffic thấp và tín hiệu thiếu

Burn rate có thể rất lớn khi chỉ có một vài request lỗi trong cửa sổ ngắn. Ví dụ, một lỗi trên hai request tạo tỷ lệ lỗi 50%, nhưng chưa chắc là sự cố diện rộng. Với dịch vụ ít traffic, cần bổ sung điều kiện hoặc tín hiệu khác:

- Số request tối thiểu để tỷ lệ trong cửa sổ có ý nghĩa.
- Số lỗi tuyệt đối hoặc số giao dịch nghiệp vụ thất bại.
- Synthetic check chạy định kỳ để xác nhận hành trình từ góc nhìn người dùng.
- Phân tách theo chức năng hoặc region nếu một nhóm người dùng có thể bị ảnh hưởng riêng.
- Cảnh báo no-data để phát hiện exporter hoặc pipeline thu thập đã dừng.

Điều kiện traffic tối thiểu phải được chọn cẩn thận. Nếu đặt quá cao, nó có thể che khuất lỗi của một nhóm người dùng nhỏ hoặc một chức năng ít được sử dụng nhưng quan trọng. Synthetic check và tín hiệu nghiệp vụ có thể bổ sung bằng chứng khi request thực tế thưa.

Nếu không có request trong cửa sổ, không thể kết luận dịch vụ hoàn toàn khỏe chỉ từ tỷ lệ lỗi không xác định. Cần phân biệt không có nhu cầu thực tế với mất dữ liệu, lỗi định tuyến hoặc endpoint không thể tiếp cận.

## 8. Burn rate cho các loại SLI khác nhau

Burn rate phụ thuộc vào cách SLI định nghĩa sự kiện tốt và xấu:

- **Availability:** sự kiện xấu là request hợp lệ thất bại theo định nghĩa SLI.
- **Latency:** sự kiện xấu là request hợp lệ vượt ngưỡng thời gian đã cam kết.
- **Correctness:** sự kiện xấu là kết quả không đúng hoặc giao dịch không đạt điều kiện nghiệp vụ.
- **Freshness:** sự kiện xấu có thể là bản ghi hoặc công việc không được xử lý trong giới hạn thời gian.

Không nên gộp các SLI có ý nghĩa khác nhau vào một tỷ lệ lỗi duy nhất nếu cách đếm hoặc mức độ ảnh hưởng khác nhau. Ví dụ, request 5xx và request trả 200 nhưng thanh toán không hoàn tất là hai kiểu lỗi khác nhau; cả hai có thể cần được phản ánh trong SLO trải nghiệm checkout, nhưng phải xác định cách tránh đếm trùng cùng một giao dịch.

Với SLI dựa trên thời gian, cần định nghĩa rõ đơn vị đo là phút, khoảng thời gian hay lần kiểm tra. Với SLI dựa trên sự kiện, cần xử lý retry và duplicate. Công thức burn rate vẫn là tỷ lệ lỗi quan sát chia tỷ lệ lỗi cho phép, nhưng tử số, mẫu số và đơn vị phải tuân theo hợp đồng SLI.

## 9. Từ burn rate đến hành động vận hành

Burn rate giúp xác định mức độ khẩn cấp, nhưng cảnh báo chỉ hữu ích khi có người nhận và hành động cụ thể. Một chính sách phản hồi có thể phân biệt:

| Tình huống | Phản hồi gợi ý |
|---|---|
| Fast burn trên cửa sổ ngắn và dài | Page đội trực; kiểm tra tác động người dùng, dashboard SLO và runbook |
| Medium burn kéo dài | Page hoặc notify theo chính sách dịch vụ; xác định nguyên nhân và kế hoạch giảm tốc độ tiêu thụ budget |
| Slow burn trong nhiều ngày | Tạo ticket hoặc review trong giờ làm việc; ưu tiên cải thiện độ tin cậy |
| Burn rate cao nhưng traffic rất thấp | Kiểm tra mẫu số, synthetic check và phạm vi người dùng trước khi kết luận |
| No-data hoặc metric không cập nhật | Điều tra pipeline thu thập; không coi đây là trạng thái SLO tốt |

Khi page, người trực nên xem:

1. SLI và SLO liên quan, cửa sổ đánh giá và lượng budget đã tiêu thụ.
2. Burn rate theo các cửa sổ ngắn và dài, cùng số request hoặc sự kiện được tính.
3. Phân bố theo region, version, operation và dependency.
4. Thời điểm bắt đầu, lần triển khai gần nhất và các thay đổi cấu hình.
5. Runbook, hành động giảm thiểu được phê duyệt và điều kiện chuyển cấp.

Sau khi xử lý, nhóm nên ghi lại liệu ngưỡng có phát hiện đủ sớm, cửa sổ có quá nhạy hoặc quá chậm, và route có đến đúng đội không. Nếu burn rate kéo dài nhưng không có hành động, cần xem lại chính sách SLO và khả năng xử lý chứ không chỉ tăng ngưỡng để giảm số page.

## 10. Kiểm thử cảnh báo burn rate

Trước khi đưa rule vào production, hãy kiểm tra:

1. SLO và allowed error ratio được tính đúng, dùng cùng định nghĩa với dashboard và báo cáo.
2. Dữ liệu tốt, dữ liệu lỗi, retry và duplicate được phân loại đúng trong SLI.
3. Burn rate tại mức 1, dưới 1 và vượt ngưỡng cho kết quả mong đợi.
4. Cả cửa sổ ngắn và dài cùng vượt ngưỡng thì page firing; chỉ một cửa sổ vượt thì hành vi đúng theo thiết kế.
5. Khi cửa sổ ngắn hồi phục nhưng cửa sổ dài còn cao, cảnh báo không tạo thông báo mới không cần thiết.
6. Traffic thấp, mẫu số bằng 0, no-data và exporter ngừng được xử lý riêng.
7. Nhãn service, team, environment và severity định tuyến tới đúng đội trực.
8. Nội dung thông báo liên kết dashboard SLO và runbook còn hiệu lực.
9. Grouping và inhibition không che khuất một ảnh hưởng độc lập.
10. Toàn bộ đường truyền từ tín hiệu đến người nhận được thử nghiệm và thời gian phát hiện được đo.

Nên mô phỏng các kịch bản lỗi trong môi trường thử nghiệm hoặc dùng dữ liệu phát lại có kiểm soát. Không cố ý tạo lỗi trên production chỉ để kiểm tra rule nếu chưa có kế hoạch thử nghiệm và người chịu trách nhiệm.

## 11. Checklist thiết kế burn-rate alert

Với mỗi SLO, hãy xác nhận:

- SLI phản ánh đúng kết quả người dùng và có định nghĩa sự kiện hợp lệ.
- Error budget được tính từ đúng SLO và cửa sổ đánh giá.
- Burn rate được chuẩn hóa bằng allowed error ratio.
- Các ngưỡng gắn với tỷ lệ budget có thể tiêu thụ và thời gian phản hồi mong muốn.
- Cửa sổ ngắn và dài có vai trò rõ ràng, không trùng lặp vô ích.
- Traffic thấp và no-data không bị diễn giải nhầm thành tình trạng khỏe.
- Owner, route, severity, dashboard và runbook đã được khai báo.
- Grouping, inhibition và escalation đã được kiểm thử.
- Có quy trình rà soát sau sự cố và điều chỉnh ngưỡng dựa trên bằng chứng.

## Kết luận

Burn rate cho biết tỷ lệ lỗi đang tiêu thụ error budget nhanh gấp bao nhiêu lần tốc độ cho phép theo SLO. Khi kết hợp ngưỡng burn rate với cửa sổ ngắn và dài, đội vận hành có thể phát hiện cả sự cố tiêu thụ ngân sách nhanh lẫn xu hướng suy giảm kéo dài. Kết quả chỉ đáng tin cậy khi SLI được định nghĩa nhất quán, dữ liệu có chất lượng, traffic thấp và no-data được xử lý đúng, và mỗi cảnh báo có owner cùng hành động rõ ràng. Đây là cách biến SLO từ một chỉ số báo cáo thành cơ sở để ưu tiên và điều phối phản ứng vận hành.
