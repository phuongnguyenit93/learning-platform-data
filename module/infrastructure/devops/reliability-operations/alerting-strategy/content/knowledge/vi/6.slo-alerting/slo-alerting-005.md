# Liên hệ burn rate với cửa sổ SLO và thời gian cạn ngân sách

Burn rate cho biết dịch vụ đang tiêu thụ error budget nhanh gấp bao nhiêu lần tốc độ cho phép theo SLO. Chỉ số này kết nối mức suy giảm quan sát được trong một khoảng thời gian ngắn với mục tiêu độ tin cậy trong toàn bộ kỳ SLO. Khi hiểu mối liên hệ đó, đội vận hành có thể phân biệt một đợt lỗi ngắn với xu hướng đang đe dọa ngân sách, ước lượng thời gian còn lại trước khi cạn ngân sách và chọn ngưỡng cảnh báo phù hợp.

Một burn rate cao không tự động có nghĩa là phải page; cần xét thời gian duy trì, số lượng sự kiện đủ điều kiện, phạm vi người dùng, mức độ quan trọng của luồng và khả năng can thiệp. Ngược lại, burn rate thấp hơn vẫn có thể đáng chú ý nếu nó kéo dài và liên tục tiêu hao ngân sách.

Sau bài học này, bạn có thể:

- Tính error budget từ mục tiêu SLO và xác định mẫu số của phép đo.
- Tính burn rate từ tỷ lệ sự kiện xấu trong một evaluation window.
- Giải thích vì sao cùng một burn rate có ý nghĩa khác nhau khi cửa sổ SLO thay đổi.
- Ước lượng thời gian cạn ngân sách dựa trên burn rate và phần ngân sách còn lại.
- Thiết kế cảnh báo nhiều cửa sổ (multi-window, multi-burn-rate) để cân bằng tốc độ phát hiện và độ ổn định.
- Nhận diện giới hạn của phép tính khi traffic thấp, dữ liệu thiếu hoặc SLO có phạm vi phân vùng.

## 1. SLO, error budget và cửa sổ đo

SLO (Service Level Objective) là mục tiêu định lượng cho một SLI trong một khoảng thời gian. Với SLI dựa trên sự kiện, cần xác định rõ:

- **Good event:** sự kiện được tính là thành công.
- **Bad event:** sự kiện không đạt tiêu chí thành công.
- **Eligible event:** sự kiện thuộc phạm vi được đưa vào phép đo.
- **SLO target:** tỷ lệ sự kiện tốt tối thiểu cần đạt trong kỳ.
- **SLO window:** khoảng thời gian dùng để tính kết quả, ví dụ 7 ngày hoặc 30 ngày.

Ví dụ, dịch vụ checkout có SLO 99,9% request đủ điều kiện phải thành công trong 30 ngày. Tỷ lệ request xấu được phép là:

\[
\text{Allowed error ratio} = 1 - 0.999 = 0.001 = 0.1\%
\]

Phần 0,1% này là error budget theo tỷ lệ. Nếu trong kỳ có 10.000.000 request đủ điều kiện, ngân sách tương ứng là:

\[
10{,}000{,}000 \times 0.001 = 10{,}000
\]

Tức là tối đa 10.000 request xấu trong kỳ, theo đúng định nghĩa SLI đã chọn. Nếu SLI loại trừ một số request như health check hoặc request bị hủy hợp lệ, các sự kiện đó không được đưa vào mẫu số. Định nghĩa eligibility phải nhất quán giữa báo cáo SLO và cảnh báo.

### Cửa sổ SLO không phải evaluation window

Hai loại cửa sổ có vai trò khác nhau:

| Cửa sổ | Ý nghĩa | Ví dụ |
|---|---|---|
| SLO window | Kỳ dùng để đánh giá mục tiêu và ngân sách độ tin cậy. | 30 ngày gần nhất. |
| Evaluation window | Khoảng dữ liệu dùng để tính burn rate tại một lần đánh giá alert. | 5 phút, 1 giờ, 6 giờ hoặc 1 ngày. |

Một SLO 30 ngày có thể được cảnh báo bằng nhiều evaluation window ngắn hơn. Cảnh báo 5 phút giúp phát hiện một đợt suy giảm mới; cửa sổ 1 giờ hoặc 6 giờ cho biết mức tiêu hao có kéo dài đủ lâu để đe dọa mục tiêu hay không.

SLO window có thể là rolling window (trượt liên tục) hoặc calendar window (kỳ lịch cố định). Với rolling window, sự kiện cũ dần rời khỏi kỳ tính khi thời gian trôi qua. Với calendar window, ngân sách được tính lại khi bước sang kỳ mới theo chính sách. Khi dự báo thời gian cạn ngân sách, phải biết chính xác loại cửa sổ và cách tổ chức tính phần ngân sách còn lại.

## 2. Burn rate được tính như thế nào?

Burn rate so sánh tỷ lệ lỗi thực tế với tỷ lệ lỗi cho phép:

\[
\text{Burn rate} =
\frac{\text{Observed error ratio}}
{\text{Allowed error ratio}}
\]

Trong đó:

\[
\text{Observed error ratio} =
\frac{\text{Bad eligible events}}
{\text{All eligible events}}
\]

Và:

\[
\text{Allowed error ratio} = 1 - \text{SLO target}
\]

Nếu SLO target là 99,9%, tỷ lệ lỗi cho phép là 0,1%. Nếu trong một evaluation window, tỷ lệ request xấu đo được là 2%, thì:

\[
\text{Burn rate} = \frac{0.02}{0.001} = 20
\]

Dịch vụ đang tiêu thụ error budget nhanh gấp 20 lần tốc độ đều được giả định trong toàn kỳ SLO.

### Diễn giải burn rate

| Burn rate | Ý nghĩa |
|---:|---|
| 0 | Không quan sát thấy sự kiện xấu trong cửa sổ, với điều kiện dữ liệu đầy đủ và hợp lệ. |
| 0,5 | Tiêu thụ ngân sách bằng một nửa tốc độ đều của cả kỳ SLO. |
| 1 | Tiêu thụ ngân sách đúng tốc độ đều để dùng hết ngân sách vào cuối kỳ nếu duy trì liên tục. |
| 2 | Tiêu thụ nhanh gấp 2 lần tốc độ đều. |
| 10 | Tiêu thụ nhanh gấp 10 lần tốc độ đều. |
| 20 | Tiêu thụ nhanh gấp 20 lần tốc độ đều. |

Burn rate bằng 1 không có nghĩa là đã dùng hết ngân sách. Nó mô tả tốc độ hiện tại so với tốc độ cho phép. Phần ngân sách đã tiêu thụ là một đại lượng tích lũy khác và cần được xem cùng burn rate.

### Ví dụ theo SLO 99,9% trong 30 ngày

Giả sử tỷ lệ request xấu trong các cửa sổ đo là:

| Tỷ lệ lỗi quan sát | Burn rate | Diễn giải |
|---:|---:|---|
| 0,05% | 0,5 | Tiêu thụ ngân sách chậm hơn tốc độ đều. |
| 0,1% | 1 | Đúng tốc độ đều của kỳ SLO. |
| 0,5% | 5 | Tiêu thụ ngân sách nhanh gấp 5 lần. |
| 1% | 10 | Tiêu thụ ngân sách nhanh gấp 10 lần. |
| 2% | 20 | Tiêu thụ ngân sách nhanh gấp 20 lần. |

Tỷ lệ lỗi quan sát phải được tính trên cùng tập sự kiện đủ điều kiện với SLI. Nếu một phép đo tính cả request bị loại trừ còn phép đo kia không tính, burn rate sẽ không còn phản ánh đúng ngân sách SLO.

## 3. Liên hệ burn rate với cửa sổ SLO

Burn rate là một tỷ lệ tương đối, nhưng lượng ngân sách bị tiêu thụ còn phụ thuộc độ dài evaluation window so với SLO window.

Nếu burn rate gần như không đổi trong một khoảng thời gian \(t\), phần error budget bị tiêu thụ trong khoảng đó xấp xỉ:

\[
\text{Budget consumed fraction}
\approx
\text{Burn rate} \times \frac{t}{W}
\]

Trong đó \(W\) là độ dài SLO window và \(t\) là độ dài khoảng quan sát. Cả hai phải dùng cùng đơn vị thời gian.

Với SLO window 30 ngày, burn rate 10 kéo dài 1 ngày sẽ tiêu thụ xấp xỉ:

\[
10 \times \frac{1}{30} = 0.3333
\]

Tức khoảng 33,3% toàn bộ error budget. Nếu burn rate 10 chỉ kéo dài 1 giờ:

\[
10 \times \frac{1}{30 \times 24} \approx 0.0139
\]

Tức khoảng 1,39% ngân sách. Cùng burn rate nhưng thời gian duy trì khác nhau tạo ra lượng ngân sách bị tiêu thụ rất khác nhau.

### Cùng burn rate, SLO window khác nhau

Giả sử burn rate bằng 6 và kéo dài 6 giờ:

| SLO window | Phần ngân sách bị tiêu thụ xấp xỉ |
|---|---:|
| 7 ngày | \(6 \times 6 / 168 = 21,43\%\) |
| 30 ngày | \(6 \times 6 / 720 = 5\%\) |
| 90 ngày | \(6 \times 6 / 2160 = 1,67\%\) |

Do đó, không thể lấy một ngưỡng burn rate rồi áp dụng cho mọi SLO window mà không xét thời gian và mức ngân sách tổ chức sẵn sàng tiêu thụ trước khi phản ứng.

## 4. Ước lượng thời gian cạn error budget

Thời gian cạn ngân sách (time to exhaustion) ước lượng thời điểm error budget còn lại sẽ bị tiêu thụ hết nếu burn rate hiện tại tiếp tục duy trì.

Nếu bắt đầu với toàn bộ ngân sách và burn rate ổn định:

\[
\text{Time to exhaust} \approx \frac{W}{B}
\]

Trong đó:

- \(W\): độ dài SLO window.
- \(B\): burn rate hiện tại.

Nếu ngân sách chỉ còn một phần \(R\) so với ngân sách ban đầu:

\[
\text{Time to exhaust} \approx \frac{W \times R}{B}
\]

Ở đây \(R\) là tỷ lệ ngân sách còn lại, nằm trong khoảng từ 0 đến 1. Ví dụ còn 40% ngân sách thì \(R = 0.4\).

### Ví dụ tính theo từng bước

SLO là 99,9% trong 30 ngày. Tỷ lệ lỗi cho phép là 0,1%. Burn rate hiện tại bằng 20.

Nếu toàn bộ ngân sách còn nguyên:

\[
\frac{30\ \text{ngày}}{20} = 1.5\ \text{ngày} = 36\ \text{giờ}
\]

Nếu chỉ còn 40% ngân sách:

\[
\frac{30 \times 0.4}{20} = 0.6\ \text{ngày} = 14.4\ \text{giờ}
\]

Nếu burn rate giảm còn 5 và vẫn còn 40% ngân sách:

\[
\frac{30 \times 0.4}{5} = 2.4\ \text{ngày}
\]

| Burn rate | Ngân sách còn lại | Thời gian cạn ước tính |
|---:|---:|---:|
| 20 | 100% | 36 giờ |
| 20 | 40% | 14,4 giờ |
| 10 | 40% | 28,8 giờ |
| 5 | 40% | 2,4 ngày |
| 2 | 40% | 6 ngày |

Phép tính giả định burn rate không đổi và phần ngân sách còn lại được đo chính xác. Trong thực tế, tỷ lệ lỗi biến động theo traffic, sự cố có thể được giảm thiểu và rolling window sẽ loại dần các sự kiện cũ. Vì vậy, time to exhaustion là dự báo theo điều kiện hiện tại, không phải thời điểm chắc chắn ngân sách sẽ cạn.

### Đừng nhầm ba đại lượng

| Đại lượng | Câu hỏi trả lời |
|---|---|
| Burn rate | Ngân sách đang bị tiêu thụ nhanh gấp bao nhiêu lần tốc độ đều? |
| Budget consumed | Bao nhiêu phần ngân sách đã bị dùng trong SLO window? |
| Time to exhaustion | Nếu tốc độ hiện tại tiếp tục, còn bao lâu đến khi hết phần ngân sách còn lại? |

Một dịch vụ có thể có burn rate cao nhưng vừa mới bắt đầu sự cố nên phần ngân sách đã dùng còn ít. Dịch vụ khác có thể có burn rate trung bình nhưng đã tiêu thụ gần hết ngân sách từ những sự cố trước đó. Hai trường hợp cần được đánh giá khác nhau.

## 5. Chọn evaluation window để phát hiện đúng lúc

Một cửa sổ ngắn phát hiện thay đổi nhanh nhưng dễ dao động khi traffic thấp. Một cửa sổ dài ổn định hơn nhưng có thể che một đợt lỗi mới hoặc tiếp tục giữ giá trị cao sau khi sự cố đã được khắc phục.

| Đặc điểm | Cửa sổ ngắn | Cửa sổ dài |
|---|---|---|
| Tốc độ phát hiện | Nhanh | Chậm hơn |
| Độ nhạy với burst | Cao | Có thể làm mờ burst ngắn |
| Độ ổn định | Dễ dao động | Thường ổn định hơn |
| Phù hợp | Xác nhận tình trạng hiện tại, hỗ trợ page nhanh | Đánh giá xu hướng tiêu hao kéo dài và lượng ngân sách bị ảnh hưởng |
| Rủi ro | Nhiễu do ít mẫu hoặc sự cố thoáng qua | Phát hiện trễ hoặc giữ cảnh báo sau khi đã phục hồi |

Không có một độ dài cửa sổ đúng cho mọi dịch vụ. Hãy chọn theo traffic, thời gian tác động, độ trễ dữ liệu và thời gian đội trực cần để phản ứng. Một SLI có hàng nghìn request mỗi giây có thể dùng cửa sổ ngắn hơn một SLI chỉ có vài chục giao dịch mỗi giờ.

## 6. Multi-window, multi-burn-rate alerting

Một cách phổ biến là kiểm tra đồng thời một cửa sổ dài và một cửa sổ ngắn. Cửa sổ dài xác nhận mức tiêu hao đáng kể trong một khoảng đủ rộng; cửa sổ ngắn xác nhận tình trạng vẫn đang diễn ra gần thời điểm hiện tại.

Ví dụ logic:

~~~text
PAGE nếu:
  burn_rate(1h) > 14.4
  AND
  burn_rate(5m) > 14.4
~~~

Nếu chỉ kiểm tra cửa sổ 1 giờ, một sự cố đã kết thúc 50 phút trước vẫn có thể khiến giá trị trung bình cao trong một thời gian. Cửa sổ 5 phút giúp xác nhận lỗi vẫn đang tiếp diễn. Nếu chỉ kiểm tra 5 phút, một burst ngắn có thể page dù tổng lượng ngân sách bị tiêu thụ không đáng kể. Hai cửa sổ bổ sung cho nhau.

### Các mức tham khảo cho SLO 30 ngày

Một bộ ngưỡng minh họa thường dùng cho SLO 30 ngày:

| Mức | Burn rate | Cửa sổ dài | Cửa sổ ngắn | Ngân sách bị tiêu thụ xấp xỉ trong cửa sổ dài |
|---|---:|---:|---:|---:|
| Page nhanh | 14,4x | 1 giờ | 5 phút | 2% |
| Page chậm hơn | 6x | 6 giờ | 30 phút | 5% |
| Ticket / cảnh báo chậm | 3x | 1 ngày | 2 giờ | 10% |

Phép tính cho hàng đầu tiên:

\[
14.4 \times \frac{1}{30 \times 24}
= 0.02 = 2\%
\]

Phép tính cho hàng thứ hai:

\[
6 \times \frac{6}{30 \times 24}
= 0.05 = 5\%
\]

Phép tính cho hàng thứ ba:

\[
3 \times \frac{24}{30 \times 24}
= 0.10 = 10\%
\]

Đây là điểm khởi đầu tham khảo, không phải chính sách bắt buộc. Cần điều chỉnh theo mức độ quan trọng của dịch vụ, error budget policy, lưu lượng, khả năng phản ứng và mức độ chấp nhận rủi ro. Với SLO window 7 ngày hoặc 90 ngày, lượng ngân sách tiêu thụ tương ứng sẽ khác nếu giữ nguyên burn rate và evaluation window.

### Vì sao cần cả hai cửa sổ?

- Cửa sổ dài giúp tránh phản ứng quá mức với một đợt tăng lỗi rất ngắn.
- Cửa sổ ngắn giúp tránh page dựa trên một trung bình dài đã lỗi thời sau khi dịch vụ phục hồi.
- Cùng một ngưỡng trên hai cửa sổ giúp thể hiện rằng burn rate vừa đáng kể trong khoảng rộng, vừa còn cao ở hiện tại.
- Các mức khác nhau tạo đường phản ứng nhanh, phản ứng chậm và ticket theo lượng ngân sách bị tiêu thụ.

Không nên dùng điều kiện AND giữa mọi tín hiệu trong hệ thống. Cặp long/short window ở đây cùng đo một SLI và cùng phát hiện một kiểu suy giảm; đây là trường hợp có lý do rõ ràng để yêu cầu cả hai. Một alert xác nhận khác về thanh toán thất bại diện rộng vẫn cần có đường page riêng nếu đó là triệu chứng nghiêm trọng.

## 7. Ví dụ tính burn rate và biểu thức PromQL

Giả sử metric **http_requests_total** có nhãn **service** và **outcome**, trong đó **outcome="bad"** biểu thị request xấu theo đúng định nghĩa SLI. Với SLO 99,9%, allowed error ratio là 0,001.

Burn rate trên cửa sổ 1 giờ:

~~~promql
(
  sum by (cluster) (
    rate(http_requests_total{service="checkout", outcome="bad"}[1h])
  )
  /
  sum by (cluster) (
    rate(http_requests_total{service="checkout"}[1h])
  )
) / 0.001
~~~

Burn rate trên cửa sổ 5 phút dùng cùng phép tính nhưng thay [1h] bằng [5m].

Một điều kiện multi-window minh họa:

~~~promql
(
  (
    sum by (cluster) (
      rate(http_requests_total{service="checkout", outcome="bad"}[1h])
    )
    /
    sum by (cluster) (
      rate(http_requests_total{service="checkout"}[1h])
    )
  ) / 0.001 > 14.4
)
and
(
  (
    sum by (cluster) (
      rate(http_requests_total{service="checkout", outcome="bad"}[5m])
    )
    /
    sum by (cluster) (
      rate(http_requests_total{service="checkout"}[5m])
    )
  ) / 0.001 > 14.4
)
~~~

Hai nhánh giữ lại cùng nhãn cluster, vì vậy phép and so sánh kết quả của cùng cluster. Nếu hệ thống cần phân vùng theo region hoặc service, phải giữ cùng tập nhãn ở hai vế hoặc dùng vector matching phù hợp.

Đây là ví dụ để hiểu phép tính. Trong cấu hình thật:

- Xác nhận outcome="bad" thực sự biểu diễn bad event của SLI; không dựa vào một mã lỗi chưa được định nghĩa.
- Đảm bảo numerator và denominator cùng phạm vi, cùng nhãn và cùng đơn vị.
- Có chính sách cho traffic thấp và mẫu số bằng 0.
- Kiểm tra cách metric được khởi tạo khi chưa có request xấu; counter không xuất hiện có thể làm phép tính không trả series.
- Bổ sung for, labels, severity và annotations theo quy ước alerting của tổ chức.
- Kiểm thử rule với dữ liệu bình thường, dữ liệu lỗi, thiếu dữ liệu và trường hợp một cluster không có traffic.

Không nên thêm một điều kiện traffic tối thiểu tùy tiện nếu điều đó có thể che lỗi của một luồng giao dịch ít nhưng quan trọng. Nếu cần ngưỡng số mẫu, hãy xác định dựa trên SLI và bổ sung kiểm tra riêng cho no traffic hoặc missing telemetry.

## 8. Cách chuyển burn rate thành hành động vận hành

Burn rate chỉ hữu ích khi nó gắn với hành động và người sở hữu. Một bảng chính sách có thể gồm:

| Tình trạng | Hành động đề xuất | Ví dụ tuyến nhận |
|---|---|---|
| Burn rate cao, ngân sách tiêu hao nhanh, tác động đang diễn ra | Page người trực và mở incident theo quy trình. | On-call của service owner. |
| Burn rate vừa phải nhưng kéo dài, dự báo ngân sách sẽ cạn trong kỳ | Tạo ticket ưu tiên hoặc cảnh báo trong giờ làm việc. | Đội sở hữu dịch vụ. |
| Ngân sách đã tiêu thụ nhiều nhưng burn rate hiện tại thấp | Rà soát sự cố trước đó, theo dõi phần ngân sách còn lại và cân nhắc hạn chế thay đổi rủi ro. | Service owner và reliability lead. |
| Burn rate bằng 0 nhưng telemetry không đầy đủ | Không kết luận dịch vụ không có lỗi; cảnh báo sức khỏe telemetry. | Đội observability. |
| Burn rate cao chỉ ở một region hoặc một nhóm giao dịch | Page theo phạm vi bị ảnh hưởng và giữ nhãn phân vùng. | Đội trực dịch vụ cùng đội phụ thuộc nếu cần. |

Time to exhaustion có thể hỗ trợ quyết định severity. Nếu dự báo ngân sách còn 30 phút nhưng thời gian phản ứng và khôi phục thường cần 2 giờ, mức độ cần cao. Nếu dự báo còn 10 ngày và đội có thể xử lý trong giờ làm việc, ticket có thể phù hợp hơn. Luôn xem phạm vi tác động và mức độ quan trọng của giao dịch; một giao dịch trọng yếu có thể cần page ngay cả khi tổng ngân sách chưa bị đe dọa.

### Kết hợp burn rate với error budget policy

Tổ chức có thể đặt các hành động quản trị khi ngân sách đã tiêu thụ đến một tỷ lệ nhất định, chẳng hạn:

- Rà soát nguyên nhân và kế hoạch khắc phục khi tiêu thụ 25% ngân sách.
- Tạm hoãn thay đổi rủi ro cao khi tiêu thụ 50% ngân sách.
- Yêu cầu phê duyệt reliability hoặc giảm tốc độ phát hành khi tiêu thụ 75% ngân sách.

Các mốc trên chỉ là ví dụ chính sách. Chúng khác với burn-rate alert: tỷ lệ ngân sách đã dùng là trạng thái tích lũy, còn burn rate là tốc độ tiêu thụ trong một cửa sổ. Không dùng một mốc phần trăm ngân sách như thể nó đo được tốc độ hiện tại.

## 9. Các trường hợp cần diễn giải cẩn thận

### Traffic thấp

Với ít request, một hoặc hai lỗi có thể làm tỷ lệ lỗi tăng đột biến. Hãy xem cả số lỗi tuyệt đối, mẫu số, loại giao dịch và độ quan trọng. Có thể cần cửa sổ dài hơn, nhưng không được kéo dài đến mức bỏ lỡ sự cố của luồng trọng yếu.

### Không có traffic

Nếu denominator bằng 0, burn rate có thể không xác định hoặc không có series. Điều này không đồng nghĩa burn rate bằng 0. Hãy kiểm tra traffic qua gateway hoặc synthetic probe và phát hiện riêng trường hợp không có telemetry. Với dịch vụ kỳ vọng luôn có request, no traffic có thể là một triệu chứng cần cảnh báo.

### Dữ liệu thiếu hoặc đến trễ

Nếu một region không gửi metrics, tổng hợp toàn cầu có thể cho tỷ lệ lỗi thấp giả tạo. Trạng thái đúng có thể là unknown hoặc unobservable. Theo dõi freshness, coverage và pipeline health bên cạnh SLI.

### Sự cố đã kết thúc

Cửa sổ dài có thể tiếp tục cho burn rate cao sau khi lỗi đã được khắc phục, vì dữ liệu lỗi vẫn nằm trong khoảng trung bình. Cửa sổ ngắn giúp xác nhận tình trạng hiện tại. Tuy nhiên, ngân sách đã tiêu thụ vẫn cần được tính trong SLO window.

### SLO window trượt

Với rolling window, error events cũ sẽ rời khỏi cửa sổ theo thời gian. Phần ngân sách còn lại có thể tăng trở lại khi các sự kiện lỗi cũ hết nằm trong kỳ. Công thức time to exhaustion là phép dự báo đơn giản; mô phỏng rolling window bằng dữ liệu lịch sử sẽ chính xác hơn khi cần dự báo quản trị.

### SLO theo thời gian hoạt động

Với SLI dựa trên thời gian (ví dụ tỷ lệ phút dịch vụ khả dụng), mẫu số có thể là số phút hoặc số đơn vị thời gian đủ điều kiện. Cách tính burn rate vẫn là tỷ lệ lỗi quan sát chia cho tỷ lệ lỗi cho phép, nhưng phải định nghĩa rõ một đơn vị thời gian xấu và cách xử lý partial outage. Không trộn event-based SLI và time-based SLI trong cùng một phép tính.

## 10. Quy trình thiết kế SLO burn-rate alert

1. **Xác nhận SLI:** định nghĩa good, bad và eligible events; xác định nguồn dữ liệu và phạm vi.
2. **Xác nhận SLO window:** rolling hay calendar, độ dài bao nhiêu và khi nào ngân sách được làm mới.
3. **Tính allowed error ratio:** lấy 1 trừ SLO target, giữ đúng độ chính xác.
4. **Chọn evaluation windows:** chọn cửa sổ dài để đo lượng ngân sách đáng kể và cửa sổ ngắn để xác nhận lỗi còn tiếp diễn.
5. **Chọn burn-rate thresholds:** liên hệ ngưỡng với tỷ lệ ngân sách chấp nhận tiêu thụ và thời gian phản ứng.
6. **Ước lượng time to exhaustion:** dùng phần ngân sách còn lại và giả định burn rate duy trì; ghi rõ giới hạn dự báo.
7. **Gắn severity và owner:** xác định page, ticket hoặc dashboard cùng đội chịu trách nhiệm.
8. **Xử lý no data và low traffic:** xác định mẫu số bằng 0, metric biến mất, scrape thất bại và trường hợp không có request.
9. **Kiểm thử:** replay dữ liệu để xem rule kích hoạt, phục hồi và xử lý multi-window.
10. **Rà soát sau incident:** so sánh burn rate dự báo với lượng ngân sách thực tế đã tiêu thụ và thời gian phản ứng.

## 11. Bài tập tính toán

Một dịch vụ có SLO 99,95% trong 30 ngày. Tại thời điểm hiện tại, tỷ lệ request xấu trong 2 giờ gần nhất là 0,5%. Hệ thống đã tiêu thụ 30% error budget.

Hãy tự tính:

1. Allowed error ratio là bao nhiêu?
2. Burn rate trong 2 giờ là bao nhiêu?
3. Nếu burn rate giữ nguyên, phần ngân sách còn lại sẽ cạn sau khoảng bao lâu?
4. Nếu burn rate giảm một nửa, thời gian cạn ngân sách thay đổi thế nào?

**Lời giải**

Allowed error ratio:

\[
1 - 0.9995 = 0.0005 = 0.05\%
\]

Burn rate:

\[
\frac{0.005}{0.0005} = 10
\]

Ngân sách còn lại là 70%, do đó:

\[
\text{Time to exhaust}
= \frac{30 \times 0.7}{10}
= 2.1\ \text{ngày}
\]

Nếu burn rate giảm một nửa còn 5:

\[
\frac{30 \times 0.7}{5}
= 4.2\ \text{ngày}
\]

Kết quả là dự báo tuyến tính nếu burn rate duy trì. Khi đánh giá thực tế, cần xem cửa sổ SLO, rolling budget, lưu lượng, sự kiện lỗi sẽ rời khỏi cửa sổ và khả năng khắc phục.

## 12. Checklist trước khi đưa burn-rate alert vào production

- [ ] SLI định nghĩa rõ good, bad và eligible events.
- [ ] SLO target và SLO window được xác định chính xác.
- [ ] Allowed error ratio được tính từ đúng SLO target.
- [ ] Burn rate dùng cùng phạm vi dữ liệu và định nghĩa sự kiện với SLI.
- [ ] Evaluation window được phân biệt rõ với SLO window.
- [ ] Time to exhaustion xét phần ngân sách còn lại, không mặc định ngân sách vẫn đầy.
- [ ] Các ngưỡng có liên hệ với lượng ngân sách được phép tiêu thụ và thời gian phản ứng.
- [ ] Multi-window kiểm tra cả xu hướng dài và trạng thái gần hiện tại.
- [ ] Cảnh báo xác nhận tác động nghiêm trọng vẫn hoạt động khi một cửa sổ hoặc tín hiệu phụ bị thiếu.
- [ ] Traffic thấp, denominator bằng 0, missing data và no traffic có hành vi riêng.
- [ ] Labels giữ lại phạm vi cần định tuyến như service, team, env, cluster hoặc region.
- [ ] Notification có burn rate, cửa sổ, SLO target, phần ngân sách còn lại và runbook.
- [ ] Đã replay dữ liệu và kiểm tra cả kích hoạt lẫn phục hồi.
- [ ] Chính sách ngân sách phân biệt tốc độ tiêu thụ với phần ngân sách đã dùng.

## Kết luận

Burn rate là tỷ lệ giữa error ratio quan sát được và error ratio cho phép theo SLO. Evaluation window cho biết tốc độ tiêu thụ trong khoảng ngắn; SLO window xác định quy mô ngân sách và lượng ngân sách mà tốc độ đó có thể tiêu thụ. Khi ước lượng thời gian cạn ngân sách, phải tính cả phần ngân sách còn lại và xem kết quả là dự báo có điều kiện. Kết hợp cửa sổ dài với cửa sổ ngắn giúp cảnh báo vừa phản ánh lượng tiêu hao đáng kể, vừa xác nhận sự cố vẫn đang tiếp diễn, từ đó hỗ trợ đội trực chọn hành động đúng lúc.
