# Đánh giá false positive, false negative và dữ liệu thưa

Một monitor ít gửi thông báo chưa chắc phát hiện tốt. Nó có thể đang lọc đúng nhiễu, nhưng cũng có thể bỏ qua tình huống quan trọng vì threshold, scope hoặc dữ liệu không đủ để đánh giá. Muốn cải thiện cảnh báo Datadog, cần nhìn cả báo thừa, bỏ sót và độ phủ dữ liệu.

Bài học thuộc chương **Cảnh báo nâng cao**, hướng dẫn đánh giá false positive/false negative theo mục tiêu vận hành và phân tích ảnh hưởng của dữ liệu thưa. Các metric, nhãn tình huống, con số và kết quả so sánh đều tự dựng cho lab. Bài viết không đọc dữ liệu tài khoản thật, chạy query, tạo/sửa monitor, gây lỗi hoặc gửi thông báo thử.

## 1. Định nghĩa “cần cảnh báo” trước khi đếm đúng/sai

Một cảnh báo chỉ có thể được gọi đúng hay sai so với một mục tiêu cụ thể. “CPU vượt 85%” là điều kiện kỹ thuật; “cần nhóm trực điều tra CPU checkout kéo dài” là một mục tiêu hành động cần thêm scope, thời gian và context.

Ghi tối thiểu:

```text
Tình huống cần phát hiện:
Đối tượng/service/group:
Mức tác động hoặc hành động cần thiết:
Khoảng thời gian cần phát hiện:
Những tình huống dự kiến không cần cùng hành động:
Nguồn bằng chứng xác định tình huống:
```

Nếu monitor được thiết kế để cảnh báo nguy cơ trước tác động, một thông báo xuất hiện mà chưa có lỗi người dùng không tự là false positive. Nếu nhóm không có hành động cho một đỉnh hợp lệ đã biết, cảnh báo đó có thể là tín hiệu cần thiết kế lại theo mục tiêu, dù phép so threshold vẫn đúng.

Tách hai mức đánh giá:

| Mức | Câu hỏi |
|---|---|
| Đúng logic cấu hình | Query và trạng thái có tuân theo thiết kế đã chọn không? |
| Hữu ích với mục tiêu | Thiết kế có phát hiện tình huống cần hành động, với nhiễu/độ trễ phù hợp không? |

Một monitor có thể hoàn toàn đúng logic nhưng ít hữu ích vì theo dõi sai đối tượng hoặc mốc không dẫn tới hành động. Cũng có thể thiết kế hợp lý nhưng đường thu/routing làm mục tiêu đầu cuối chưa đạt.

## 2. TP, FP, FN và TN phải dùng cùng đơn vị đánh giá

| Thực tế theo nhãn độc lập | Monitor phát hiện phù hợp | Monitor không phát hiện phù hợp |
|---|---|---|
| Có tình huống cần phát hiện | True positive — TP | False negative — FN |
| Không có tình huống cần phát hiện | False positive — FP | True negative — TN |

“Phù hợp” cần được định nghĩa: đúng phạm vi, đúng thời gian cho phép và đúng loại tín hiệu. Một thông báo cho service khác không tự được tính là phát hiện đúng sự cố đang đánh giá.

Chọn đơn vị trước:

- **Episode/tình huống:** một đợt cần hành động được tính một lần theo quy ước gộp.
- **Window đánh giá:** mỗi khoảng thời gian cố định và scope cụ thể là một mẫu.
- **Group:** xác định tình huống theo host/region hoặc đơn vị sở hữu cần xử lý.

Không trộn một FN tính theo incident với hàng trăm TP tính theo từng evaluation vượt mốc của cùng incident. Khi so candidate, giữ quy ước gộp và ghép alert–tình huống nhất quán.

Một episode có thể có nhiều group alert và nhiều renotify. Số thông báo là một số đo tải vận hành riêng, không tự là số sự cố phát hiện đúng.

## 3. Nhãn thực tế cần độc lập với chính monitor

Nguồn nhãn có thể là incident timeline, ghi nhận điều tra, kiểm tra triệu chứng độc lập, dữ liệu nghiệp vụ hoặc thay đổi hệ thống đã được xác minh trong phạm vi được phép. Không dùng “monitor đã báo” làm định nghĩa duy nhất của “có tình huống cần báo”.

Với mỗi nhãn:

```text
Tham chiếu tình huống:
Thời điểm bắt đầu/kết thúc và múi giờ:
Service/group liên quan:
Điều cần hành động và bằng chứng:
Khoảng phát hiện được chấp nhận:
Mức độ chắc chắn:
Can thiệp bảo trì, mute hoặc thay cấu hình liên quan:
```

Giữ nhãn **chưa chắc chắn** nếu thiếu bằng chứng. Nhưng cũng cần phân biệt một tình huống chưa biết có thật với một incident đã xác nhận mà telemetry lại thiếu.

Nếu incident được xác nhận độc lập và monitor không phát hiện vì mất dữ liệu, đó vẫn là một lần thất bại của mục tiêu giám sát đầu cuối khi nằm trong phạm vi đã cam kết. Có thể phân loại nguyên nhân là “độ phủ dữ liệu”, nhưng không âm thầm loại khỏi tổng để làm recall trông cao.

Nếu chỉ muốn đánh giá logic trên những window đủ dữ liệu, báo tập con đó riêng và ghi rõ những ca bị loại. Người đọc cần thấy cả khả năng của logic khi có dữ liệu lẫn lỗ hổng quan sát của hệ thống.

Không chép raw logs hoặc thông tin riêng vào báo cáo rộng để chứng minh nhãn. Dùng tham chiếu được quản lý quyền và tóm tắt kỹ thuật cần thiết.

## 4. Precision và recall giúp đọc hai loại sai khác nhau

Ví dụ tự dựng gồm 15 tình huống cần phát hiện. Candidate A phát hiện 12, bỏ sót 3 và có 8 episode cảnh báo không tương ứng mục tiêu:

```text
TP = 12
FP = 8
FN = 3

Precision = TP / (TP + FP) = 12 / 20 = 60%
Recall    = TP / (TP + FN) = 12 / 15 = 80%
```

Precision trả lời trong các episode được tính là phát hiện, bao nhiêu phần phù hợp nhãn mục tiêu. Recall trả lời trong các tình huống cần phát hiện, bao nhiêu phần đã được phát hiện phù hợp.

Với mẫu số bằng 0, ghi chưa xác định theo phép đo này. Không có alert không đủ để ghi precision 100%; không có tình huống được gán nhãn cũng không đủ để kết luận recall 100%.

Hai tỷ lệ chưa nói cảnh báo tới sớm hay muộn, có đúng người nhận không hoặc nhãn có chắc không. Kèm theo số đếm gốc, phạm vi, độ trễ và các ca chưa chắc chắn.

Không đặt mục tiêu “giảm FP” một mình. Có thể giảm FP bằng cách làm monitor gần như không báo nữa, đồng thời làm FN tăng mạnh.

## 5. Accuracy dễ gây hiểu nhầm khi sự cố hiếm

Ví dụ khác, dùng **10000 window cố định**, trong đó chỉ 10 window được gán nhãn có tình huống cần phát hiện. Một monitor không phát hiện bất cứ window nào sẽ có:

```text
TP = 0, FP = 0, FN = 10, TN = 9990
Accuracy = (TP + TN) / 10000 = 99,9%
Recall = 0 / 10 = 0%
```

Accuracy trông rất cao nhưng monitor bỏ sót toàn bộ tình huống trong ví dụ. Đây là lý do cần đọc recall, các ca quan trọng và độ phủ thay vì chỉ chọn một tỷ lệ tổng thể.

Ví dụ window này dùng đơn vị khác ví dụ episode ở mục 4; không cộng các số của hai ví dụ với nhau. Nếu muốn dùng TN hoặc false-positive rate, phải định nghĩa rõ tập “không có sự cố” và cách lấy các window đó.

Trong vận hành, chọn nhiều window bình thường hơn có thể làm accuracy đổi mà không thay cách monitor phát hiện incident. Ghi cách chọn dữ liệu để người đọc không bị một con số lớn đánh lạc hướng.

Một tập chỉ có vài incident cũng chưa đủ để cam kết hiệu năng tương lai. Đọc từng ca, mức chắc chắn và phần workload chưa gặp thay vì dùng nhiều chữ số sau dấu phẩy để tạo cảm giác chính xác.

## 6. Dữ liệu thưa là đặc điểm của nguồn hoặc là vấn đề cần điều tra

Datadog có hướng dẫn [Monitoring Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitoring-sparse-metrics/). Dữ liệu báo không thường xuyên có thể làm query/evaluation khác dự kiến, dù graph đường nhìn có vẻ liên tục.

| Loại thưa | Ví dụ tự dựng | Ý nghĩa cần xác định |
|---|---|---|
| Thưa theo contract | Job chỉ chạy mỗi vài giờ | Không có điểm giữa các lần chạy có thể bình thường |
| Thưa vì ít hoạt động | Endpoint hiếm có request | Percentile/ratio dựa trên ít observation |
| Thưa do chỉ báo sự kiện | Metric chỉ phát khi có lỗi | Im lặng chưa phân biệt hết lỗi với mất đường thu |
| Thưa bất thường | Gauge phải báo đều nhưng bị đứt | Cần điều tra telemetry/nguồn |
| Lệch thời điểm giữa các nguồn | Numerator và denominator tới khác lúc | Arithmetic có thể thiếu cặp dữ liệu |
| Đến trễ/backfill | Timestamp cũ xuất hiện sau | Cửa sổ đã đánh giá có thể chưa đủ điểm |

Dùng bars/điểm dữ liệu và hover để xem cadence thực theo hướng dẫn nguồn. Một đoạn line thẳng nối hai điểm xa nhau không chứng minh đã có phép đo tại mọi thời điểm ở giữa.

Không biến dữ liệu thưa thành nhãn “không có sự cố” ngay. Trước hết ghi nhịp kỳ vọng, timestamp, filter/group và những gì nguồn thật sự phát khi không có hoạt động.

Một bản contract tốt cho đánh giá FP/FN cần nói rõ phần nào là giá trị 0 thật, phần nào là không có observation và phần nào là dữ liệu chưa tới kịp.

## 7. Evaluation bị skip không phải một phép đo âm tính mới

Datadog phân biệt kết quả evaluation với trạng thái monitor được giữ theo group. Với dữ liệu thưa, evaluation có thể bị skip và trạng thái trước không đổi theo cơ chế tương ứng. Xem [Troubleshooting Monitor Alerts](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/).

Từ đó, khi đánh giá chất lượng cảnh báo, cần tách:

| Quan sát | Điều đã biết | Kết luận không nên tự thêm |
|---|---|---|
| Evaluation có đủ dữ liệu và không thỏa điều kiện | Query đã cho kết quả theo cấu hình | Mọi vấn đề ngoài scope cũng không tồn tại |
| Evaluation skip, trạng thái cũ OK | Chưa có cập nhật trạng thái từ lần đánh giá đó | Hệ thống vừa được đo khỏe |
| Evaluation skip, trạng thái cũ ALERT | Trạng thái cảnh báo còn được giữ | Có một lần vượt threshold mới |
| Không nhận thông báo | Chưa thấy delivery ở nơi đang nhìn | Query chắc chắn không phát hiện |
| Group biến mất khỏi status | Group không còn được giữ theo vòng đời hiện có | Group đã hồi phục bằng dữ liệu |

Trong báo cáo, đếm window đủ dữ liệu, window không đủ và episode đã được gán nhãn riêng. Nếu một monitor im lặng vì không đánh giá được nhiều window, sự giảm FP bề ngoài có thể chỉ là giảm độ phủ.

Một incident thực được xác nhận trong khoảng skip vẫn cần được ghi vào đánh giá mục tiêu đầu cuối. Chỉ số conditional recall trên các ca có dữ liệu có thể hữu ích cho phân tích, nhưng phải đặt cạnh tỷ lệ không đánh giá được và tổng ca bị bỏ sót.

## 8. Arithmetic với các nguồn thưa có thể làm phần dữ liệu được xét khác dự kiến

Một tỷ lệ có thể cần hai nguồn đồng thời. Nếu numerator/denominator không cùng có mặt, phép tính không tự mang ý nghĩa như khi cả hai đều đầy đủ.

Bảng raw observation tự dựng trước các biến đổi query:

| Khoảng | Errors | Requests | Điều có thể tính trực tiếp từ cặp đã thấy |
|---|---:|---:|---|
| T1 | 4 | 100 | 4% |
| T2 | Chưa có điểm | 100 | Chưa đủ cặp raw để kết luận tỷ lệ |
| T3 | 4 | Chưa có điểm | Chưa đủ cặp raw để kết luận tỷ lệ |

Kết quả monitor thực còn phụ thuộc type, modifiers, alignment và evaluation path. Không lấy T1 làm đại diện cho toàn bộ ba khoảng mà không xem những biến đổi đó.

Datadog mô tả trường hợp denominator bằng 0/thưa và nhiều bucket null có thể làm evaluation bị bỏ qua tại [Monitor Arithmetic and Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitor-arithmetic-and-sparse-metrics/).

Với metric COUNT lab giả định theo khoảng gửi, một query tỷ lệ tham khảo có thể được thiết kế theo đường `as_count()`:

```text
sum(last_5m):sum:lab.checkout.errors{env:lab,service:checkout}.as_count() / sum:lab.checkout.requests{env:lab,service:checkout}.as_count() > 0.05
```

Mốc `0.05` là fraction 5% trong ví dụ. Query chưa chạy; metric contract, cùng scope và cách báo khi không có hoạt động phải được xác nhận tại nơi dùng.

`as_count()` thay thứ tự arithmetic/time aggregation trong monitor; xem [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/). Đừng thêm modifier chỉ để có số mà chưa xác định tỷ lệ tổng cửa sổ hay phép tổng hợp các tỷ lệ theo bucket là mục tiêu.

Nếu mẫu số thực bằng 0 hoặc không có dữ liệu hợp lệ, tự thay nó thành 1 tạo ra một đại lượng khác. Điều đó có thể giảm lỗi hiển thị nhưng không tự sửa độ phủ hay chất lượng nhãn.

## 9. Điền thiếu bằng zero hoặc last value có thể đổi cả FP lẫn FN

Datadog có `fill()` và `default_zero()` với hành vi phụ thuộc type/query; xem [Interpolation](https://docs.datadoghq.com/dashboards/functions/interpolation/). Chọn cách điền là thêm một giả định về phần chưa đo, không phải tạo bằng chứng nguồn mới.

Ví dụ số học tự dựng:

```text
Gauge CPU: 80, thiếu, 80

Average hai phép đo hiện có:       80
Nếu giả định khoảng thiếu là 0:    (80 + 0 + 80)/3 ≈ 53,33
Nếu giả định giữ last value 80:    80
```

Nếu mục tiêu theo dõi mức cao quanh mốc lab 70, việc điền 0 có thể làm lượng số được tính thấp đi và tăng nguy cơ bỏ sót theo mục tiêu đó. Nếu điều kiện lại cảnh báo giá trị thấp, zero có thể tạo cảnh báo không mong muốn. Bảng là minh họa arithmetic, không khẳng định mọi query Datadog thực thi đúng ba mẫu này theo cùng thứ tự.

Giữ last value có thể làm graph trông liên tục sau khi nguồn đã dừng. Nó có thể phù hợp cho một trạng thái ít đổi nhưng không nên được diễn giải như một phép đo độ mới của nguồn.

Với error rate dùng `as_count()`, tài liệu `default_zero()` có khuyến cáo riêng; không thêm hàm như một cách sửa chung cho ratio. COUNT/RATE query bằng các modifier tương ứng cũng có hành vi alignment khác gauge.

Ghi rõ trước khi đổi:

```text
Thiếu dữ liệu được coi là gì và vì sao?
Loại metric/query nào áp dụng?
Zero có làm điều kiện xấu thỏa hay được giải quyết?
Các ca mất đường thu sẽ được phát hiện bằng cách nào?
```

Kiểm chứng cả thiếu interval trong series còn tồn tại, rỗng toàn window, group biến mất và group chưa từng có. Một ví dụ lấp được khoảng trống không đủ để chứng minh mọi dạng thiếu đã được xử lý đúng.

## 10. Window, full-window và delay là các trade-off khác nhau

Cửa sổ quá ngắn có thể thiếu điểm hoặc gặp numerator/denominator tới không đồng thời. Cửa sổ dài hơn có thể giảm ảnh hưởng một đỉnh ngắn nhưng cũng có thể làm phát hiện muộn hoặc pha loãng một sự cố ngắn đáng quan tâm.

Require full window kiểm soát điều kiện đủ dữ liệu để đánh giá; với dữ liệu thưa có thể làm một số lần bị skip. Evaluation delay dời cửa sổ về quá khứ để chờ dữ liệu tới. Datadog hướng dẫn xem các lựa chọn này tại [Monitoring Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitoring-sparse-metrics/).

Ví dụ lab tại 12:00:

| Thiết kế | Khoảng timestamp minh họa | Hệ quả cần xem |
|---|---|---|
| Window 5 phút, không delay | 11:55–12:00 | Phần mới nhất có thể chưa đủ dữ liệu |
| Window 5 phút, delay 3 phút | 11:52–11:57 | Chờ dữ liệu cũ hơn nhưng phản ứng trễ hơn |
| Window 10 phút, không delay | 11:50–12:00 | Tập dài hơn nhưng vẫn có đoạn sát hiện tại |

Con số delay này chỉ minh họa quan hệ thời gian. Chọn delay theo nguồn và độ trễ có bằng chứng, không áp một giá trị chung để mọi monitor bớt thông báo.

Không yêu cầu full window không có nghĩa dữ liệu đã đầy đủ; nó cho phép đánh giá theo cơ chế hiện có với phần dữ liệu được nhìn thấy. Khi một nửa nguồn ngừng báo mà query vẫn có kết quả, giá trị đó có thể không đại diện toàn phạm vi kỳ vọng.

Để tìm nguyên nhân timing, ghi timestamp và lúc dữ liệu có sẵn. Một điểm backfill nhìn thấy trên graph sau đó không chứng minh monitor đã có nó trước lần cảnh báo cũ.

## 11. Low traffic làm ratio và percentile biến động, nhưng không tự làm cảnh báo thành sai

Một request lỗi trong một request là 100%; một request lỗi trong 1000 request là 0,1%. Cùng một lỗi quan sát nhưng tỷ lệ mang ý nghĩa và mức ổn định khác nhau.

Nếu endpoint hiếm nhưng quan trọng, một lỗi duy nhất có thể cần hành động. Vì vậy, không gán nhãn FP chỉ vì denominator nhỏ. Phải quay lại mục tiêu và tác động đã định nghĩa.

Một điều kiện volume tối thiểu có thể giảm thông báo từ những window ít quan sát, nhưng nó cũng tạo phạm vi không phát hiện theo điều kiện đó. Ghi các câu hỏi:

- Điều kiện volume dùng cùng source/scope/group/window với tỷ lệ không?
- Khi volume thấp, có còn tình huống nào phải được phát hiện không?
- Những ca thật bị chặn sẽ được tính vào đánh giá đầu cuối thế nào?
- Có tín hiệu hiện diện hoặc kiểm tra kết quả khác phù hợp cho phạm vi này không?

Đối với percentile đuôi, vài observation có thể làm p99 gần một giá trị cực trị theo phương pháp tính tương ứng. Đọc count cùng percentile và lịch sử context; không mặc định p99 của một nhóm hiếm có độ ổn định như nhóm hàng vạn request.

Nếu dùng điều kiện bổ sung, kiểm tra cơ chế thực hỗ trợ và sự ghép group. Đừng dùng volume toàn service để tự hợp thức hóa một percentile theo endpoint chỉ có vài request.

## 12. Missing-data policy có thể che hoặc tạo tín hiệu theo chiều threshold

Ở loại monitor có lựa chọn tương ứng, hành vi khi query rỗng có thể là đánh giá thành zero, giữ trạng thái trước, NO DATA hoặc OK. Đối chiếu [Configure Monitors — No data](https://docs.datadoghq.com/monitors/configuration/#no-data) theo loại đang dùng.

| Hành vi | Rủi ro đánh giá nếu thiếu context |
|---|---|
| Evaluate as zero | Zero có thể làm cảnh báo cao biến mất hoặc cảnh báo thấp xuất hiện |
| Giữ last known status | OK cũ không chứng minh đo khỏe mới; ALERT cũ không phải lần vượt mới |
| NO DATA | Cần người xử lý chất lượng dữ liệu, không tự đồng nhất sự cố dịch vụ |
| Show OK/resolve theo policy | Kết quả trạng thái không chứng minh tín hiệu đã hồi phục bằng phép đo |

Trong log monitor, count và measure có hành vi mặc định khác nhau; xem [Log Monitor — No data and below alerts](https://docs.datadoghq.com/monitors/types/log/#no-data-and-below-alerts). Không dùng “không có error log” làm bằng chứng duy nhất rằng request không lỗi nếu đường log chưa được xác nhận.

Một group chưa từng được query thấy cũng khác một group đã biết ngừng báo. Cần nguồn kỳ vọng về đối tượng phải tồn tại và onboarding, thay vì chỉ dựa vào việc chưa có cảnh báo.

Khi báo cáo FP/FN, đánh dấu những ca policy này tham gia. Nếu hệ thống giám sát không quan sát được một incident đã xác nhận, giữ nguyên tác động bỏ sót ở mức đầu cuối và phân tích nguyên nhân telemetry riêng.

## 13. So sánh phương án trên cùng tập tình huống

Giả sử tập lab đã được gắn nhãn độc lập có 15 incident cần hành động. Hai phương án dùng cùng scope, quy tắc gộp episode và giới hạn trễ phát hiện:

| Kết quả | Phương án A | Phương án B |
|---|---:|---:|
| TP | 12 | 11 |
| FP | 8 | 2 |
| FN | 3 | 4 |
| Tổng episode cảnh báo | 20 | 13 |
| Precision | 12 / 20 = 60% | 11 / 13 ≈ 84,6% |
| Recall | 12 / 15 = 80% | 11 / 15 ≈ 73,3% |

B có ít FP hơn và precision cao hơn, nhưng bỏ sót thêm một incident. Chưa đủ căn cứ chọn B chỉ từ việc số thông báo giảm. Cần biết incident bị bỏ thêm là gì, ảnh hưởng ra sao, việc giảm FP có giúp người trực xử lý nhanh hơn và độ trễ phát hiện của các TP thay đổi thế nào.

Có thể trình bày kết quả theo lớp severity, service hoặc giờ vận hành khi số liệu cho phép. Luôn giữ cả số đếm gốc; một tỷ lệ đẹp từ mẫu rất nhỏ có thể kém ổn định. Nếu lớp quan trọng chỉ có một incident, việc bắt được hoặc bỏ lỡ incident đó làm recall thay đổi mạnh; báo rõ kích thước mẫu thay vì suy ra độ tin cậy cao từ phần trăm.

Để so sánh có ý nghĩa:

1. Cố định nhãn, phạm vi dữ liệu và cách ghép cảnh báo với incident.
2. Ghi phiên bản query, filter, group, threshold, window, delay và missing-data policy của từng phương án.
3. Thay đổi từng giả thuyết có thể giải thích được; nếu đổi nhiều thứ cùng lúc, ghi rõ đây là một gói thay đổi chưa tách được tác dụng từng thành phần.
4. Đánh giá thêm trên một giai đoạn chưa dùng để chọn tham số, nếu có dữ liệu phù hợp.
5. Báo những khoảng không thể tái hiện hoặc không đủ bằng chứng, thay vì điền kết quả giả định.

Cùng một tập lịch sử dùng lặp lại để chỉnh threshold có thể khiến phương án khớp tốt với những ca đã biết. Nó chưa chứng minh sẽ phát hiện tốt mọi sự cố mới hoặc sau khi kiến trúc, traffic và nhịp phát metric đổi.

## 14. Tách nguyên nhân phát hiện với nguyên nhân chuyển giao cảnh báo

Một incident bỏ sót cần được lần theo chuỗi tín hiệu. Việc gọi mọi ca là “threshold quá cao” dễ dẫn đến chỉnh sai chỗ.

| Lớp cần kiểm tra | Ví dụ giả thuyết | Bằng chứng cần tìm |
|---|---|---|
| Nguồn dữ liệu | Agent/check dừng hoặc ứng dụng không phát trường hợp lỗi | Timestamp và trạng thái nguồn; contract khi có/không có hoạt động |
| Định danh và scope | `service`, `env` hoặc group sai làm loại đối tượng | Tag thực, filter và đối tượng kỳ vọng |
| Phép đo và query | Nhầm đơn vị, population, aggregation hoặc mẫu số | Dữ liệu đầu vào, loại metric, công thức và cửa sổ tương ứng |
| Điều kiện đánh giá | Window không đủ, dữ liệu tới trễ hoặc phép toán không có kết quả | Lịch evaluation, khoảng thời gian được xét và bằng chứng gap |
| Logic quyết định | Threshold hoặc điều kiện volume không phù hợp mục tiêu | Giá trị đã tính được và điều kiện của phiên bản monitor |
| Trạng thái và thông báo | Monitor chuyển ALERT nhưng người trực không nhận được | Transition, downtime/mute, routing và bằng chứng bàn giao được phép xem |

Cần định nghĩa rõ đầu ra đang chấm. Với đánh giá **phát hiện của monitor**, một transition ALERT đúng lúc có thể là TP dù routing gặp lỗi. Với đánh giá **cảnh báo đến người chịu trách nhiệm**, cùng incident có thể là thất bại chuyển giao. Báo cả hai lớp khi cần, giữ chung mã incident để tránh đếm một incident thành nhiều FN trong cùng thước đo.

Tương tự, một monitor phát hiện đúng nhưng lặp nhiều thông báo không làm số incident TP tăng. Số lần renotify, số lần chuyển qua lại và thời gian người trực phải dành cho episode là các chỉ số tải vận hành riêng.

Phân loại nguyên nhân không dùng để xóa FN khỏi báo cáo đầu cuối. Nó giúp chọn hành động: sửa đường dữ liệu, sửa tag/query, đổi cách đánh giá hay sửa chuyển giao. Hạ threshold không khôi phục metric chưa được thu thập; tăng delay không sửa được filter loại nhầm production.

## 15. Lập một hồ sơ đánh giá có thể giải thích lại

Một hồ sơ gọn nên cho người khác trả lời được: đang đánh giá mục tiêu gì, trên dữ liệu nào, dưới cấu hình nào và vì sao từng ca được gắn nhãn như vậy.

### Phạm vi và nhãn

Ghi service, environment, group, thời gian và múi giờ. Xác định thời điểm bắt đầu/kết thúc incident, thời hạn phát hiện được chấp nhận, cách gộp episode và quy tắc ghép nhiều monitor vào cùng incident. Đánh dấu tình huống không đủ bằng chứng bằng nhãn riêng.

Phân biệt ca nằm ngoài mục tiêu từ đầu với ca bị cấu hình vô tình loại bỏ. Ví dụ, endpoint được tuyên bố ngoài phạm vi lab có thể không thuộc mẫu đánh giá; endpoint production quan trọng bị tag sai vẫn là khoảng hở cần thể hiện. Không định nghĩa lại scope sau khi thấy kết quả chỉ để làm recall đẹp hơn.

### Cấu hình theo thời điểm

Giữ thông tin cấu hình hiệu lực tại thời gian cần đánh giá. Query hiện tại không tự giải thích trạng thái của monitor trước khi filter hoặc threshold được sửa. Một biểu đồ dựng lại hôm nay cũng có thể đã chứa dữ liệu đến trễ mà lần evaluation khi đó chưa có.

Dữ liệu dùng để giải thích cần giữ đúng granularity và timestamp có ích. Ảnh nhìn ở khoảng thời gian rất dài có thể che gap ngắn. Với dữ liệu thưa, ghi rõ đâu là điểm nguồn quan sát được, đâu là giá trị đã được nội suy hoặc căn chỉnh để query.

### Các kết quả song song

- Số TP/FP/FN, precision và recall theo đúng đơn vị đã chọn.
- Độ trễ phát hiện của các ca bắt được, với mốc bắt đầu và mốc cảnh báo rõ ràng.
- Độ phủ dữ liệu, số khoảng/group đủ điều kiện và các khoảng không đánh giá được.
- Nếu có đánh giá chỉ trên phần dữ liệu đủ dùng, ghi riêng mẫu số và kết quả đó.
- Những incident đã xác nhận nhưng thiếu telemetry vẫn hiện trong đánh giá đầu cuối.
- Tải thông báo và lỗi chuyển giao nếu mục tiêu bao gồm người trực nhận được cảnh báo.

Có thể dùng số khoảng có dữ liệu hợp lệ chia cho số khoảng kỳ vọng để mô tả một loại độ phủ. Phải nêu “hợp lệ” và “kỳ vọng” được định nghĩa thế nào theo contract; tỷ lệ này không tự thay thế recall. Đừng cộng các group khác nhịp, khác mức quan trọng rồi gọi một con số chung là bảo đảm mọi đối tượng được quan sát.

## 16. Ví dụ điều tra ratio thưa trước khi đổi threshold

Giả sử `checkout` trong lab phát số request và số lỗi theo từng khoảng. Người trực mô phỏng nhận thấy có incident độc lập đã xác nhận, nhưng monitor error ratio không có cảnh báo mới tại thời điểm đó.

Một trình tự điều tra hợp lý là:

1. **Chốt ca cần phát hiện.** Incident có thuộc `env:lab,service:checkout`, đúng group và đúng giới hạn thời gian của bài thử không? Bằng chứng nào xác nhận request lỗi?
2. **Kiểm tra contract.** Khi không có lỗi, nguồn phát số lỗi bằng 0 hay không phát điểm? Khi không có request, mẫu số được phát thế nào? Hai nguồn có cùng nhịp và population không?
3. **Xem điểm thật và thời điểm tới.** Nếu request count của khoảng liên quan đến muộn, query ratio có thể chưa có dữ liệu cần thiết tại lần evaluation đó. Dữ liệu xuất hiện sau không chứng minh monitor đã thấy nó trước đó.
4. **Xem cấu hình và evaluation tương ứng.** Có full-window requirement, phép chia không hợp lệ, delay, group mới hay missing-data policy tham gia không?
5. **Chọn giả thuyết sửa nhỏ.** Chẳng hạn điều chỉnh delay nếu bằng chứng cho thấy độ trễ nhập dữ liệu thường xuyên; hoặc sửa contract phát metric nếu các nguồn không biểu đạt cùng khoảng. Sau đó so lại cả TP, FP, FN và độ trễ phát hiện.

Đây là tình huống giả định, chưa kết luận nguyên nhân thật. Nếu error count thực sự phát sự kiện chỉ khi có lỗi, khoảng vắng điểm có thể đúng contract. Nếu error count đáng lẽ luôn có heartbeat nhưng ngừng báo, cùng hình dạng gap lại là dấu hiệu mất quan sát. Chỉ nhìn đường ratio không phân biệt chắc hai trường hợp này.

Việc thêm zero cho mọi khoảng thiếu có thể làm biểu đồ đầy hơn nhưng đồng thời che sự cố thu thập. Việc tăng delay quá nhiều có thể làm phép toán ổn định hơn trong lịch sử nhưng khiến cảnh báo không còn đáp ứng thời hạn vận hành. Cần thử tác dụng của thay đổi đối với các ca âm tính, dương tính và thiếu dữ liệu đã gắn nhãn.

Nếu cần giám sát tính liên tục của telemetry, cân nhắc tín hiệu freshness/heartbeat riêng theo contract. Nó trả lời “đường quan sát có còn hoạt động không”, trong khi monitor ratio trả lời mục tiêu chất lượng request. Hai câu hỏi bổ sung cho nhau, nhưng một heartbeat khỏe không chứng minh business request thành công.

## 17. Bài thực hành với ma trận tình huống giả định

Bài tập có thể thực hiện bằng dữ liệu và timeline tự dựng, không cần tạo sự cố hoặc gửi thông báo. Nếu dùng lịch sử thật, chỉ đọc dữ liệu trong phạm vi được cấp quyền và giữ bằng chứng tối thiểu cần cho việc giải thích.

Trước hết chọn một mục tiêu cụ thể, ví dụ: “phát hiện episode checkout lỗi cần can thiệp trong thời hạn đã thống nhất”. Ghi contract cho request/error count, đơn vị ratio, group và quy ước episode. Sau đó hoàn thiện ma trận:

| Ca | Nhãn thực tế cần quyết định độc lập | Điều cần quan sát ở monitor |
|---|---|---|
| Nhiều request, lỗi kéo dài | Có incident cần hành động | Có cảnh báo đúng scope và đúng hạn không |
| Một spike ngắn đã biết không cần can thiệp | Không cần hành động theo mục tiêu | Có FP và episode kéo dài bao lâu |
| Traffic ít nhưng request quan trọng thất bại | Có thể là incident thực, theo tiêu chí đã chốt | Volume gate có loại bỏ ca này không |
| Có điểm zero thật và nguồn vẫn hoạt động | Tùy mục tiêu cao/thấp | Zero được tính theo query và threshold nào |
| Chỉ một nguồn của ratio bị thiếu | Chưa đủ để coi là không có incident | Query có kết quả, skip hay giữ trạng thái nào |
| Cả cửa sổ không có observation | Cần kết luận chất lượng dữ liệu riêng | Missing-data policy và tình trạng quan sát |
| Dữ liệu đến sau evaluation | Có nhãn incident theo bằng chứng độc lập | Kết quả tại thời điểm đó khác lịch sử dựng lại ra sao |
| Group kỳ vọng chưa từng được quan sát | Khoảng hở onboarding cần xác định | Nguồn nào cho biết group phải tồn tại |
| Group đã biết biến mất | Có thể dừng hợp lệ hoặc mất dữ liệu | Lịch hoạt động, scope và bằng chứng ngừng báo |
| Batch ngoài giờ kỳ vọng phát dữ liệu | Không tự coi là sự cố nguồn | Lịch kỳ vọng có được thể hiện trong đánh giá không |

Với mỗi ca, điền bốn cột bổ sung: kết quả thực tế đã xác nhận, kết quả monitor quan sát được, nhãn TP/FP/FN hoặc chưa thể chấm, và nguyên nhân dự kiến cần xác minh. Không buộc mọi ca thiếu telemetry thành “không chấm” nếu đã có incident thuộc mục tiêu: vẫn ghi thất bại đầu cuối và tách nguyên nhân dữ liệu.

Tiếp theo so hai phương án. Chẳng hạn A là cấu hình ban đầu, B đổi một điều kiện về window hoặc dữ liệu trễ. Tính lại precision/recall từ số đếm episode, rồi giải thích ca nào đổi nhãn và vì sao. Nếu B bỏ một FP nhưng cũng bỏ một TP quan trọng, báo rõ cả hai tác động.

Đầu ra của bài tập là bảng có nhãn và lập luận, cùng danh sách điều chưa xác minh. Không dùng nhãn “đã tốt hơn” chỉ vì biểu đồ trông mượt hơn hoặc tổng notification giảm.

## 18. Những cách đọc kết quả dễ dẫn tới quyết định sai

| Nhận định | Cách đánh giá chính xác hơn |
|---|---|
| “Không ai báo sự cố nên không có FN” | Cần nguồn kiểm chứng độc lập; sự cố chưa được biết khác sự cố chắc chắn không tồn tại |
| “Monitor đang OK nên dữ liệu khỏe” | Phân biệt evaluation mới với trạng thái được giữ/đặt theo policy |
| “Dữ liệu thiếu thì bỏ khỏi mọi mẫu số” | Tách độ phủ và đánh giá có điều kiện; giữ ca bỏ sót đã xác nhận ở mức đầu cuối |
| “Ít request thì cảnh báo lỗi là FP” | Nhãn phụ thuộc nhu cầu hành động, mức quan trọng và bằng chứng thực tế |
| “Precision cao hơn là phương án tốt hơn” | Xem recall, severity của FN, độ trễ phát hiện, độ phủ và tải vận hành |
| “Tăng window luôn cải thiện monitor” | Kiểm tra nhiễu giảm bao nhiêu và các ca ngắn bị pha loãng hoặc phát hiện trễ thế nào |
| “Fill zero chỉ thay đổi hình vẽ” | Nó có thể thay đầu vào phép tính, ý nghĩa ratio và chiều vượt threshold |
| “Một incident, mười renotify là mười TP” | Gộp episode theo quy ước, đo tải thông báo bằng thước đo riêng |
| “Lịch sử hôm nay có điểm nên evaluation lúc trước cũng có” | Phải xét độ trễ nhập dữ liệu và cấu hình có hiệu lực lúc đó |

## 19. Mẫu ghi kết quả và quyết định tiếp theo

Có thể dùng mẫu ngắn sau trong hồ sơ đánh giá. Điền dữ kiện đã có; để rõ phần chưa biết thay vì biến giả thuyết thành kết luận:

```text
Mục tiêu cần phát hiện và thời hạn:
Scope, group, thời gian, múi giờ:
Contract phát dữ liệu, ý nghĩa zero/missing:
Nguồn nhãn độc lập và các ca chưa chắc:
Đơn vị đánh giá, quy tắc episode và ghép incident:
Phiên bản A/B, cấu hình hiệu lực theo thời điểm:
TP / FP / FN; TN nếu có đơn vị âm tính hợp lệ:
Precision / recall và số đếm tạo nên từng tỷ lệ:
Độ trễ phát hiện; tải notification; lỗi chuyển giao:
Độ phủ dữ liệu, skip/gap và hành vi missing data:
Kết quả chỉ trên dữ liệu đủ dùng, nếu có, với mẫu số riêng:
Incident bỏ sót đầu cuối và lớp nguyên nhân cần xử lý:
Ca được loại khỏi scope từ đầu và lý do:
Thay đổi đề xuất, tác dụng mong đợi và bằng chứng còn thiếu:
Cách so lại kết quả và điều kiện khôi phục cấu hình trước:
```

Một quyết định tốt nối trực tiếp kết quả với hành động. Nếu FP chủ yếu do các spike đã được xác nhận không cần can thiệp, thử thay đổi điều kiện rồi kiểm tra tác động lên các incident ngắn thực sự cần phát hiện. Nếu FN bắt nguồn từ telemetry ngừng báo, ưu tiên phục hồi đường quan sát và khả năng nhận biết mất dữ liệu. Nếu monitor đã phát hiện mà người trực không nhận được, xử lý chuyển giao và đo lại ở lớp đó.

Đánh giá có giá trị khi người vận hành hiểu được cả những lần cảnh báo đúng, những lần làm phiền và những khoảng chưa nhìn thấy hệ thống. Precision/recall, độ trễ phát hiện và độ phủ dữ liệu cùng giúp lựa chọn thay đổi phù hợp với mục tiêu vận hành của Datadog.
