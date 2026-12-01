# Chọn mẫu số và xử lý phép chia cho không

Một truy vấn tỷ lệ lỗi có thể nhìn rất đơn giản: lấy số request lỗi chia cho tổng số request. Nhưng kết quả chỉ có ý nghĩa nếu mẫu số đại diện đúng cho tập request cần đánh giá, tử số là một tập con của mẫu số, hai phía dùng cùng phạm vi và cùng cửa sổ thời gian. Khi không có request, mẫu số bằng 0 và tỷ lệ không xác định. Nếu truy vấn che giấu tình trạng đó bằng cách tự điền số 0, cảnh báo có thể báo dịch vụ khỏe mạnh trong khi thực tế không có bằng chứng để kết luận.

Trong **DEVOPS_ALERTING_STRATEGY**, truy vấn tỷ lệ thường là nền tảng cho SLI, SLO và cảnh báo burn rate. Chọn sai mẫu số có thể làm sai lệch mức ảnh hưởng tới người dùng; xử lý phép chia cho không không đúng có thể tạo cảnh báo giả hoặc bỏ sót. Bài học này hướng dẫn cách định nghĩa mẫu số theo ý nghĩa nghiệp vụ, căn chỉnh nhãn và cửa sổ, bảo vệ phép chia, đồng thời tách biệt tỷ lệ bằng 0 với không có dữ liệu.

## 1. Tử số và mẫu số phải trả lời cùng một câu hỏi

Một tỷ lệ luôn có dạng:

\[
\text{Tỷ lệ} = \frac{\text{số trường hợp thỏa điều kiện}}{\text{tổng số trường hợp đủ điều kiện}}
\]

Tử số mô tả những trường hợp được tính là tốt hoặc xấu. Mẫu số mô tả toàn bộ tập trường hợp đủ điều kiện để đánh giá. Tử số thường phải là tập con của mẫu số.

Ví dụ với SLI độ sẵn sàng của API:

\[
\text{Tỷ lệ lỗi} =
\frac{\text{số request lỗi theo định nghĩa SLI}}
{\text{tổng số request hợp lệ theo định nghĩa SLI}}
\]

Nếu mục tiêu là đo lỗi phía dịch vụ, tổ chức có thể loại một số lỗi đầu vào do client khỏi tử số lỗi. Nhưng mẫu số vẫn cần đại diện cho đúng tập request mà SLO cam kết. Không nên lọc mẫu số chỉ còn request lỗi, cũng không nên đưa các lần retry nội bộ vào một phía mà không đưa vào phía còn lại.

Trước khi viết PromQL, hãy mô tả bằng câu:

- Đối tượng nào được đếm: request của người dùng, lần thử, giao dịch hay tác vụ?
- Trường hợp nào đủ điều kiện: request hợp lệ, endpoint cụ thể, tenant nào, vùng nào?
- Điều gì được xem là tốt hoặc xấu?
- Những trường hợp nào được loại trừ và vì sao?
- Đơn vị và cửa sổ đo là gì?

Nếu chưa trả lời rõ các câu hỏi này, truy vấn có thể đúng cú pháp nhưng sai ý nghĩa.

## 2. Chọn mẫu số theo loại SLI

Mẫu số thay đổi theo câu hỏi mà SLI cần trả lời. Không có một metric tổng request phù hợp cho mọi loại SLI.

| Mục tiêu SLI | Tử số | Mẫu số |
|---|---|---|
| Tỷ lệ request thành công | Request hợp lệ hoàn tất thành công | Tổng request hợp lệ được xử lý |
| Tỷ lệ lỗi phía dịch vụ | Request đủ điều kiện bị lỗi phía dịch vụ | Tổng request đủ điều kiện |
| Tỷ lệ giao dịch thanh toán thành công | Giao dịch thử hoặc giao dịch thực hoàn tất thành công | Tổng giao dịch đã được thử |
| Tỷ lệ request đáp ứng độ trễ | Request hoàn tất trong ngưỡng thời gian | Tổng request có quan sát độ trễ hợp lệ |
| Tỷ lệ tác vụ đúng hạn | Tác vụ hoàn tất trước deadline | Tổng tác vụ đến hạn trong kỳ |

Với dịch vụ HTTP, cần thống nhất cách phân loại mã trạng thái. Ví dụ, một SLI về lỗi máy chủ có thể xem 5xx là lỗi và không xem 4xx do dữ liệu client không hợp lệ là lỗi dịch vụ. Nhưng với một SLI về khả năng hoàn thành thao tác của người dùng, một số 4xx như 429 hoặc lỗi xác thực có thể vẫn phản ánh trải nghiệm cần theo dõi. Quy tắc phụ thuộc cam kết và hành vi nghiệp vụ.

### Đừng trộn request logic với request attempt

Một request logic có thể tạo nhiều lần thử do retry. Nếu tử số đếm số lần thử thất bại nhưng mẫu số đếm số request logic, tỷ lệ có thể vượt 100% hoặc bị phóng đại. Nếu SLO đo trải nghiệm người dùng, thường cần đếm kết quả cuối cùng của request logic. Nếu SLO đo độ tin cậy của từng lần gọi upstream, có thể đếm attempt, nhưng phải định nghĩa riêng.

Tương tự, request health check, synthetic probe, traffic nội bộ và traffic thử nghiệm có thể cần được loại khỏi SLI nghiệp vụ hoặc được đo thành SLI riêng. Hãy dùng nhãn rõ ràng để phân biệt nguồn traffic.

## 3. Căn chỉnh phạm vi và nhãn của hai phía

Trong PromQL, phép chia giữa hai instant vector ghép các chuỗi theo nhãn. Nếu nhãn của tử số và mẫu số không khớp, kết quả có thể mất chuỗi hoặc ghép sai phạm vi.

Ví dụ, để tính tỷ lệ lỗi theo service:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Hai phía đều được tổng hợp theo nhãn service. Tử số đếm tốc độ request 5xx; mẫu số đếm tốc độ tất cả request trong cùng phạm vi. Kết quả là tỷ lệ lỗi theo service.

Nếu muốn tính theo service và region, cả hai phía phải giữ cùng hai nhãn:

~~~promql
sum by (service, region) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service, region) (
  rate(http_requests_total[5m])
)
~~~

Có thể dùng on(service) để chỉ rõ khóa ghép nếu biểu thức hai phía còn các nhãn khác nhau:

~~~promql
numerator
/ on (service)
denominator
~~~

Tuy nhiên, on() không sửa được sai lệch về ý nghĩa. Nếu numerator đang tính một nhóm endpoint còn denominator tính toàn hệ thống, kết quả vẫn sai dù PromQL ghép được chuỗi. Cách an toàn thường là tổng hợp hai phía về cùng tập nhãn có chủ đích trước khi chia.

### Tổng hợp trước hay tính tỷ lệ trước?

Khi cần tỷ lệ toàn service, hãy cộng tử số và mẫu số riêng rồi mới chia. Không lấy trung bình đơn giản các tỷ lệ của từng instance.

Ví dụ:

| Instance | Request lỗi | Tổng request | Tỷ lệ lỗi |
|---|---:|---:|---:|
| A | 1 | 1 | 100% |
| B | 99 | 999 | 9,91% |

Trung bình hai tỷ lệ instance là khoảng 54,96%, nhưng tỷ lệ toàn service là:

\[
\frac{1 + 99}{1 + 999} = \frac{100}{1000} = 10\%
\]

Trung bình đơn giản cho mỗi instance trọng số bằng nhau dù lưu lượng khác nhau rất lớn. Với SLI theo request, tỷ lệ tổng phải được tính bằng tổng số trường hợp xấu chia tổng số trường hợp đủ điều kiện.

## 4. Dùng cùng cửa sổ và cùng phương pháp tính

Nếu tử số dùng rate trong 5 phút nhưng mẫu số dùng rate trong 1 giờ, tỷ lệ không còn mô tả cùng một tập thời gian. Tử số và mẫu số cần dùng cùng cửa sổ, cùng loại phép tính và cùng phạm vi thời gian.

Ví dụ hợp lệ:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Ví dụ dễ gây sai:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[1h])
)
~~~

Với counter, hãy áp dụng rate() hoặc increase() cho từng time series trước khi tổng hợp. Sau đó mới chia hai kết quả đã tổng hợp cùng nhãn. Điều này vừa xử lý counter reset theo từng chuỗi, vừa giữ đúng trọng số của từng instance.

## 5. Điều gì xảy ra khi mẫu số bằng 0?

Khi mẫu số bằng 0, tỷ lệ không xác định. Trong số học dấu phẩy động mà Prometheus sử dụng:

- Số dương chia cho 0 tạo ra +Inf.
- Số âm chia cho 0 tạo ra -Inf.
- 0 chia cho 0 tạo ra NaN.

NaN có nghĩa là Not a Number. Nó có thể xuất hiện khi không có request nào trong cửa sổ và cả tử số lẫn mẫu số đều bằng 0. Nếu chuỗi không tồn tại, phép chia vector cũng có thể không tạo kết quả cho chuỗi đó.

Điều quan trọng là không có kết quả tỷ lệ không đồng nghĩa với tỷ lệ lỗi bằng 0. Hãy phân biệt:

| Kết quả | Ý nghĩa | Diễn giải vận hành |
|---|---|---|
| Tỷ lệ bằng 0 | Có mẫu số dương và tử số bằng 0 | Có quan sát hợp lệ, chưa ghi nhận trường hợp xấu |
| Tỷ lệ dương | Có mẫu số dương và tử số dương | Có trường hợp xấu; đánh giá ngưỡng và tác động |
| +Inf hoặc -Inf | Mẫu số bằng 0 nhưng tử số khác 0 | Có thể là lệch phạm vi, dữ liệu không nhất quán hoặc tình trạng đặc biệt cần điều tra |
| NaN | Phép tính không xác định, thường là 0/0 | Không có tỷ lệ để kết luận |
| Không có chuỗi | Thiếu series hoặc không có mẫu phù hợp | Kiểm tra dữ liệu, nhãn và trạng thái thu thập |

Với một SLI request-based, nếu không có request thì không có quan sát để tính tỷ lệ. Không nên tự động ghi nhận cửa sổ đó là thành công 100% hoặc lỗi 0%.

## 6. Bảo vệ phép chia bằng điều kiện mẫu số

Một cách phổ biến là tính tỷ lệ rồi dùng điều kiện bổ sung để chỉ giữ kết quả khi mẫu số hợp lệ. Ví dụ cảnh báo khi tỷ lệ 5xx vượt 2% và có request trong cửa sổ:

~~~promql
(
  sum by (service) (
    rate(http_requests_total{service="checkout",status=~"5.."}[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total{service="checkout"}[5m])
  )
) > 0.02
and on (service)
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
) > 0
~~~

Điều kiện bên phải xác nhận service có tốc độ request dương. Toán tử and là phép toán tập hợp: nó giữ chuỗi bên trái khi có chuỗi tương ứng bên phải theo nhãn được chỉ định. Điều kiện này giúp thể hiện rõ rằng cảnh báo tỷ lệ chỉ được đánh giá khi có traffic.

Nếu muốn yêu cầu ít nhất 100 request trong 5 phút để tránh tỷ lệ dao động do mẫu quá nhỏ, có thể dùng increase():

~~~promql
(
  sum by (service) (
    increase(http_requests_total{service="checkout",status=~"5.."}[5m])
  )
  /
  sum by (service) (
    increase(http_requests_total{service="checkout"}[5m])
  )
) > 0.02
and on (service)
sum by (service) (
  increase(http_requests_total{service="checkout"}[5m])
) >= 100
~~~

Ngưỡng 100 chỉ là ví dụ. Minimum sample gate giảm báo giả do mẫu nhỏ nhưng có thể trì hoãn hoặc bỏ sót lỗi nghiêm trọng ở dịch vụ ít traffic. Hãy bổ sung synthetic check hoặc cảnh báo số lỗi tuyệt đối cho chức năng cốt lõi.

## 7. Không che giấu phép chia cho không bằng giá trị mặc định

Có một số cách viết truy vấn để thay kết quả thiếu bằng 0, nhưng cần hiểu chính xác ý nghĩa trước khi dùng.

### Không dùng clamp_min như cách sửa chung

Ví dụ sau ép mẫu số tối thiểu bằng 1:

~~~promql
numerator / clamp_min(denominator, 1)
~~~

Cách này thay đổi ý nghĩa tỷ lệ. Nếu denominator là tốc độ request mỗi giây và thực tế bằng 0,1 request/giây, clamp_min sẽ nâng nó thành 1 request/giây và làm tỷ lệ nhỏ đi 10 lần. Nếu đơn vị là số request trong cửa sổ, ngưỡng 1 có ý nghĩa khác. Một hằng số cố định không thể thay thế định nghĩa nghiệp vụ của mẫu số.

### Cẩn thận với or vector(0)

Ví dụ:

~~~promql
some_ratio_query or vector(0)
~~~

Biểu thức này có thể tạo một giá trị 0 khi truy vấn bên trái không trả chuỗi. Nhưng chuỗi vắng mặt có thể do không có traffic, metric chưa được khởi tạo, scrape thất bại, nhãn thay đổi hoặc dữ liệu chưa tới. Điền 0 có thể biến mọi trường hợp đó thành một kết quả trông như khỏe mạnh.

vector(0) cũng tạo một chuỗi không nhãn; nó không tự tạo giá trị 0 cho mọi service, region hoặc instance đang thiếu. Khi ghép với các chuỗi có nhãn, kết quả có thể không khớp như mong đợi.

Chỉ điền 0 khi semantics của metric xác nhận việc không có chuỗi đồng nghĩa với không có sự kiện và có tín hiệu độc lập chứng minh pipeline đang hoạt động. Nếu chưa có bằng chứng đó, hãy giữ trạng thái no data và theo dõi riêng.

## 8. Tách cảnh báo tỷ lệ khỏi cảnh báo no traffic và no data

Một cảnh báo tỷ lệ trả lời câu hỏi: trong số các trường hợp đủ điều kiện đã quan sát, bao nhiêu phần trăm bị lỗi? Nó không trả lời liệu dịch vụ có nhận được nhu cầu hay hệ thống giám sát có đang hoạt động.

Nên tách ít nhất ba loại kiểm tra:

1. **Tỷ lệ lỗi:** chỉ đánh giá khi có mẫu số hợp lệ và đủ volume theo mục tiêu.
2. **No traffic:** phát hiện lưu lượng biến mất khi dịch vụ đáng lẽ phải nhận yêu cầu.
3. **No data / telemetry failure:** phát hiện metric, target hoặc truy vấn không còn dữ liệu đáng tin cậy.

Ví dụ, truy vấn sau có thể phát hiện tổng request không tăng trong 10 phút nếu chuỗi counter vẫn tồn tại:

~~~promql
sum by (service) (
  increase(http_requests_total{service="checkout"}[10m])
) == 0
~~~

Điều kiện này không phát hiện được mọi trường hợp chuỗi biến mất hoàn toàn. Có thể dùng absent_over_time để phát hiện không có mẫu nào trong cửa sổ:

~~~promql
absent_over_time(up{job="checkout"}[5m])
~~~

Với job nhiều instance, biểu thức trên phát hiện khi toàn bộ tập chuỗi được chọn vắng mặt. Nếu cần phát hiện từng instance hoặc từng vùng bị mất, phải có danh sách target kỳ vọng hoặc truy vấn theo phạm vi cụ thể.

No traffic chỉ nên paging khi có kỳ vọng traffic trong khung thời gian đó. Dịch vụ theo lịch, worker có queue rỗng hoặc API ít người dùng có thể yên lặng bình thường. Hãy dùng lịch hoạt động, upstream signal, heartbeat hoặc synthetic probe để xác định kỳ vọng.

## 9. Mẫu truy vấn cho các SLI phổ biến

### Tỷ lệ request 5xx theo service

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Mẫu số là tổng request trong cùng service và cùng cửa sổ. Hãy xác nhận định nghĩa request hợp lệ và cách xử lý 4xx.

### Tỷ lệ request thành công theo định nghĩa SLI

Ví dụ nếu SLI định nghĩa response không thuộc 5xx là tốt:

~~~promql
sum by (service) (
  rate(http_requests_total{status!~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Chỉ dùng định nghĩa này nếu tất cả mã không phải 5xx thực sự được xem là kết quả tốt theo cam kết. Nếu 429, lỗi xác thực hoặc một số 4xx cần được xem là không tốt, phải điều chỉnh selector.

### Tỷ lệ request có độ trễ dưới 300 ms

Với classic histogram Prometheus, bucket có nhãn le="0.3" là số quan sát có giá trị không lớn hơn 300 ms. Có thể chia tốc độ bucket đó cho tốc độ tổng số quan sát:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Hai phía cần cùng service và cùng cửa sổ. Mẫu số là tổng số quan sát độ trễ, không nhất thiết bằng tổng request nếu instrumentation chỉ ghi nhận một số loại request. Cần kiểm tra bucket và count thuộc cùng histogram.

### Burn rate của SLO

Giả sử SLO cho phép tỷ lệ lỗi 0,1%. Burn rate là tỷ lệ lỗi quan sát được chia cho tỷ lệ lỗi cho phép:

\[
\text{Burn rate} =
\frac{\text{Tỷ lệ lỗi quan sát được}}{0.001}
\]

Truy vấn burn rate chỉ có ý nghĩa khi tỷ lệ lỗi có mẫu số hợp lệ. Khi không có request, không có burn rate request-based để kết luận. Không gán burn rate bằng 0 nếu chưa có quan sát; theo dõi no traffic hoặc synthetic SLI riêng.

## 10. Đưa truy vấn an toàn vào alert rule

Ví dụ sau tạo cảnh báo khi tỷ lệ 5xx của checkout vượt 2% và có ít nhất 100 request trong 5 phút:

~~~yaml
groups:
  - name: checkout-sli
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (service) (
              rate(http_requests_total{service="checkout",status=~"5.."}[5m])
            )
            /
            sum by (service) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.02
          and on (service)
          sum by (service) (
            increase(http_requests_total{service="checkout"}[5m])
          ) >= 100
        for: 2m
        labels:
          severity: page
          team: payments
        annotations:
          summary: "Tỷ lệ HTTP 5xx của checkout vượt 2%"
          description: "Kiểm tra tỷ lệ lỗi, volume và tác động tới giao dịch."
~~~

Ví dụ này giả định metric có nhãn service và status, counter được thu thập đầy đủ, đồng thời mọi request trong mẫu số thuộc tập request đủ điều kiện. Trong hệ thống thực tế, cần điều chỉnh nhãn và selector theo instrumentation.

Minimum volume giúp tỷ lệ ổn định hơn nhưng không thay thế kiểm tra chức năng. Nếu checkout không nhận request trong giờ mà nó phải hoạt động, một cảnh báo no traffic hoặc synthetic failure cần xử lý độc lập.

## 11. Quy trình kiểm tra một truy vấn tỷ lệ

Trước khi đưa truy vấn vào paging, hãy kiểm tra theo thứ tự:

1. **Viết định nghĩa SLI bằng lời.** Ghi rõ tử số, mẫu số, đơn vị, phạm vi và trường hợp loại trừ.
2. **Kiểm tra từng metric riêng.** Chạy truy vấn tử số và mẫu số độc lập, xem nhãn, giá trị và đơn vị.
3. **Căn chỉnh phạm vi.** Hai phía phải cùng service, region, endpoint hoặc tenant theo đúng câu hỏi.
4. **Căn chỉnh thời gian.** Dùng cùng cửa sổ và cùng phương pháp rate hoặc increase.
5. **Tổng hợp đúng thứ tự.** Tính rate/increase trên từng counter series, sau đó sum numerator và denominator riêng, cuối cùng mới chia.
6. **Kiểm tra mẫu số bằng 0.** Thử 0/0, số dương/0, no series và dữ liệu scrape bị thiếu.
7. **Kiểm tra low volume.** Thử một request, một lỗi, traffic tăng đột biến và minimum sample gate.
8. **Kiểm tra label matching.** Xác nhận vector matching không loại bỏ service hoặc ghép nhầm vùng.
9. **Kiểm tra trạng thái no data.** Bảo đảm kết quả rỗng hoặc lỗi truy vấn không bị hiểu thành tỷ lệ 0%.
10. **Kiểm thử thông báo.** Xác nhận alert có đúng nhãn team, severity, dashboard và runbook.

Hãy xem biểu đồ tử số, mẫu số và tỷ lệ cùng lúc. Một tỷ lệ 0% không đủ để kết luận nếu mẫu số không có dữ liệu hoặc đã cũ.

## 12. Bài tập tự kiểm tra

Một dịch vụ có các số liệu trong 5 phút:

| Instance | Request hợp lệ | Request 5xx |
|---|---:|---:|
| A | 10 | 1 |
| B | 990 | 99 |

**Câu hỏi 1:** Tỷ lệ lỗi toàn service là bao nhiêu?

**Đáp án:** Tổng lỗi là 100, tổng request là 1.000, nên tỷ lệ lỗi là 100 / 1.000 = 10%.

**Câu hỏi 2:** Vì sao không lấy trung bình 100% và 10% của hai instance?

**Đáp án:** Vì hai instance có volume rất khác nhau. Trung bình đơn giản cho trọng số ngang nhau và tạo kết quả sai. Phải cộng tử số, cộng mẫu số rồi chia.

**Câu hỏi 3:** Nếu không có request nào trong 5 phút, tỷ lệ lỗi bằng bao nhiêu?

**Đáp án:** Không xác định vì mẫu số bằng 0. Không được kết luận tỷ lệ lỗi bằng 0% hoặc thành công 100%.

**Câu hỏi 4:** Nếu truy vấn tỷ lệ trả NaN, cần làm gì?

**Đáp án:** Kiểm tra mẫu số, traffic, metric, nhãn và dữ liệu scrape. Nếu dịch vụ không có request theo đúng nhu cầu, ghi nhận no traffic bình thường; nếu đáng lẽ có request, điều tra upstream hoặc đường vào; nếu metric thiếu, kiểm tra pipeline quan sát.

**Câu hỏi 5:** Có nên dùng clamp_min(denominator, 1) cho mọi truy vấn tỷ lệ?

**Đáp án:** Không. Giá trị 1 có thể không phù hợp đơn vị hoặc tốc độ thực tế, làm thay đổi tỷ lệ và che giấu việc không có mẫu số. Hãy dùng điều kiện mẫu số hợp lệ và cảnh báo riêng cho no traffic/no data.

## Ghi nhớ

Mẫu số định nghĩa tập quan sát mà tỷ lệ đại diện; tử số phải là tập con có cùng phạm vi và cửa sổ. Khi mẫu số bằng 0, tỷ lệ không xác định và không thể coi là thành công 100% hoặc lỗi 0%. Tính rate trên từng counter series, tổng hợp tử số và mẫu số riêng rồi mới chia. Dùng điều kiện volume khi cần, nhưng bổ sung cảnh báo no traffic, synthetic check và no data để không bỏ sót chức năng quan trọng. Tránh clamp hoặc điền 0 nếu điều đó làm mất ý nghĩa của dữ liệu thiếu.
