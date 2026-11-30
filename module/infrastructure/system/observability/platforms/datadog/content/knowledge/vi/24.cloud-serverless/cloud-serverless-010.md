# Tính đến độ trễ cloud metrics trong truy vấn và monitor

Một function có thể lỗi lúc 10:00 nhưng metric của nền tảng chỉ xuất hiện trong Datadog nhiều phút sau. Nếu monitor luôn đánh giá phần dữ liệu sát hiện tại, nó có thể nhìn một cửa sổ chưa đủ điểm, tính sai tỷ lệ hoặc báo thiếu dữ liệu. Khi mở lại biểu đồ sau đó, các điểm đã được bổ sung vào quá khứ khiến đường biểu đồ trông bình thường, còn cảnh báo trước đó khó giải thích.

Bài học thuộc chương **Cloud và serverless**, hướng dẫn dùng Datadog để xây truy vấn và monitor có tính đến thời gian dữ liệu đến. Trọng tâm là cloud metrics qua integration, kết hợp metrics từ Agent, ứng dụng hoặc serverless instrumentation khi cần phát hiện nhanh. Ví dụ dùng AWS, nhưng cách lập dòng thời gian và kiểm chứng áp dụng được cho các nhà cung cấp khác sau khi xác nhận cơ chế thu thập tương ứng.

Mục tiêu là biết monitor đang đánh giá **giai đoạn nào của hệ thống**, với **phần dữ liệu nào đã đến**, và độ trễ đó có phù hợp thời gian phản ứng nghiệp vụ hay không.

## 1. Phân biệt thời điểm xảy ra và thời điểm nhìn thấy

Với một điểm metric, cần phân biệt các mốc sau:

| Mốc | Ý nghĩa | Điểm dễ nhầm |
| --- | --- | --- |
| Thời gian hoạt động thực tế | Request, lỗi hoặc mức sử dụng tài nguyên xảy ra | Có thể nằm trong một khoảng tổng hợp |
| Timestamp của điểm metric | Mốc mà nguồn gắn cho giá trị | Có thể đại diện đầu hoặc cuối khoảng |
| Thời điểm nguồn cho phép đọc | Cloud API/stream đã công bố điểm | Chưa chắc Datadog đã nhận |
| Thời điểm Datadog có thể truy vấn | Dữ liệu đã qua tuyến thu thập | Thường không được trả về như một field arrival time riêng |
| Thời điểm monitor đánh giá | Engine lấy dữ liệu và so ngưỡng | Có thể chủ động lùi cửa sổ |
| Thời điểm người trực nhận thông báo | Thông báo tới nơi xử lý | Còn phụ thuộc chính sách và tuyến gửi |

Timestamp trên trục X thường dùng để đặt điểm vào giai đoạn quan sát, không phải đồng hồ đếm thời gian dữ liệu đến Datadog. Một điểm mới xuất hiện ở vị trí mười phút trước có thể là dữ liệu đến trễ, không phải lỗi hiển thị.

Đối với metric theo khoảng, trước khi tính “độ trễ”, xác nhận timestamp biểu diễn khoảng nào. Lấy thời gian hiện tại trừ timestamp chỉ cho tuổi của mốc dữ liệu; không tự động đo được toàn bộ độ trễ truyền tải.

## 2. Độ phân giải, chu kỳ thu thập và độ trễ là ba đại lượng khác nhau

**Độ phân giải nguồn** là khoảng thời gian mà một giá trị đại diện, chẳng hạn một phút. **Chu kỳ thu thập** là tần suất collector đọc API. **Độ trễ khả dụng** là thời gian dữ liệu của giai đoạn ấy chưa thể được truy vấn ở nơi cần sử dụng.

Một metric có độ phân giải một phút không bảo đảm đến trong một phút. Nó có thể đợi nhà cung cấp tổng hợp, đợi lượt crawler, rồi đợi hàng đợi hoặc giới hạn API. Đổi giao diện từ đường sang cột không thay đổi những bước đó.

Datadog mô tả cloud integration qua API có crawler và độ trễ phụ thuộc nhà cung cấp. Tài liệu hiện hành nêu crawler AWS mặc định khoảng mười phút, có ngoại lệ theo dịch vụ; Metric Streams có thể giảm thời gian đến nhưng vẫn có độ trễ. Những con số công bố là tham khảo, không phải cam kết cho mọi account và metric. [Datadog: Cloud Metric Delay](https://docs.datadoghq.com/integrations/guide/cloud-metric-delay/).

Ghi nhận cơ chế thu thập của từng namespace. Metric từ stream, API polling, Agent và thư viện trong function có thể nằm trên cùng dashboard nhưng mang đặc điểm thời gian khác nhau.

## 3. Vẽ đường đi của dữ liệu

```mermaid
flowchart LR
    A[Hoạt động của tài nguyên] --> B[Cloud tổng hợp metric]
    B --> C[API hoặc stream khả dụng]
    C --> D[Collector và tuyến truyền]
    D --> E[Datadog truy vấn được]
    E --> F[Monitor đánh giá cửa sổ đã chọn]
    F --> G[Thông báo]
```

Khi biểu đồ thiếu phần đuôi, đặt giả thuyết vào đúng bước: nguồn chưa công bố, crawler chưa đọc, API bị giới hạn, collector lỗi, cấu hình loại namespace, hay query lọc sai tag. Tăng delay chỉ có ích với dữ liệu sẽ đến muộn; nó không sửa quyền đọc bị thiếu hoặc tài nguyên nằm ngoài phạm vi integration.

Cần có hai góc nhìn độc lập: **sức khỏe dịch vụ** và **sức khỏe tuyến thu thập**. Không có điểm CPU mới có thể do thu thập hỏng trong khi dịch vụ vẫn chạy. Có điểm CPU thấp cũ cũng không chứng minh dịch vụ hiện tại đang khỏe.

Trong báo cáo, ghi rõ đang nói đến “độ trễ API metric AWS”, “độ trễ metric stream” hay “độ trễ thông báo”. Chỉ dùng một nhãn “Datadog trễ” sẽ che mất nơi cần xử lý.

## 4. Vì sao biểu đồ lịch sử có thể khác lúc monitor chạy

Giả sử một điểm thuộc bucket 10:00 chỉ được nhìn thấy lúc 10:11. Monitor chạy lúc 10:06 với cửa sổ năm phút sát hiện tại chưa thể sử dụng điểm đó. Đến 10:20, khi xem lại giai đoạn 10:00–10:10, biểu đồ đã có dữ liệu bổ sung.

Cần phân biệt hai câu hỏi:

1. Với dữ liệu đã đến hiện nay, query của giai đoạn cũ cho giá trị bao nhiêu?
2. Tại lần đánh giá 10:06, engine đã nhìn thấy dữ liệu nào và ghi nhận trạng thái gì?

Một truy vấn lịch sử chạy bây giờ trả lời câu đầu. Nó không tự dựng lại chính xác trạng thái dữ liệu từng có tại 10:06. Khi điều tra cảnh báo, lưu lịch sử trạng thái/evaluation của monitor và query cấu hình, không chỉ chụp lại đường biểu đồ đã được bổ sung.

Không mặc định dữ liệu backfill sẽ tạo lại mọi thông báo cũ theo cách mong muốn. Kiểm chứng hành vi của monitor đang dùng bằng lịch sử thực tế và tài liệu loại monitor, thay vì dựa vào hình dạng biểu đồ sau sự cố.

## 5. Evaluation window xác định lượng thời gian được gom lại

Gọi `W` là độ dài cửa sổ đánh giá. Monitor có thể lấy trung bình, giá trị lớn nhất hoặc tổng dữ liệu trong cửa sổ rồi so ngưỡng. Ý nghĩa phụ thuộc phép tổng hợp:

- Trung bình CPU trong mười phút phản ánh mức duy trì, có thể làm nhẹ một đỉnh ngắn.
- Maximum trong mười phút giữ lại đỉnh, có thể nhạy với một điểm bất thường.
- Tổng số lỗi trong mười phút cộng lỗi trong giai đoạn đó, cần loại metric phù hợp.

Tăng `W` giúp có nhiều dữ liệu hơn và có thể giảm tác động của dao động ngắn. Tuy nhiên, cửa sổ vẫn có thể chứa phần cuối chưa được nguồn gửi tới. Một cửa sổ rộng có thể làm giá trị “có vẻ đủ” nhờ điểm cũ, trong khi vẫn thiếu phần gần hiện tại quan trọng nhất.

Vì vậy, chọn `W` theo câu hỏi nghiệp vụ và đặc tính metric. Không tăng cửa sổ chỉ để làm biến mất trạng thái thiếu dữ liệu mà không xác nhận các điểm đang đại diện thời gian nào.

## 6. Evaluation delay lùi thời gian được đánh giá

Gọi `D` là evaluation delay và `T` là thời điểm monitor chạy. Mô hình thời gian đơn giản là:

```text
Cửa sổ đánh giá: từ T - D - W đến T - D
```

Ví dụ lúc 10:30, với `W = 5 phút` và `D = 15 phút`, monitor đánh giá giai đoạn khoảng 10:10–10:15. Nó không gom 20 phút dữ liệu và không chỉ đợi một lần sau khi tạo monitor. Độ dài cửa sổ vẫn là năm phút; mỗi lần đánh giá đều nhìn về giai đoạn cũ hơn.

Datadog khuyến nghị delay khoảng 15 phút cho cloud metrics bị backfill. Đây là điểm bắt đầu tham khảo; chọn giá trị thực tế theo tuyến thu thập và mục tiêu phản ứng. [Datadog: Evaluation delay](https://docs.datadoghq.com/monitors/configuration/#evaluation-delay).

Các biên trong ví dụ là mô hình để hiểu cửa sổ; việc đặt bucket và xử lý điểm ở ranh giới còn theo engine truy vấn. Khi kiểm chứng, dùng mốc thời gian cụ thể cùng kết quả evaluation thay vì suy luận chỉ từ nhãn `last_5m`.

## 7. Hiểu chi phí phát hiện khi lùi cửa sổ

Delay làm tăng cơ hội dữ liệu đã tới đủ, đồng thời làm monitor quan sát quá khứ xa hơn. Một sự cố mới có thể chưa đi vào vùng được đánh giá. Thời gian phát hiện thực tế còn phụ thuộc chu kỳ đánh giá, phép tổng hợp, thời gian duy trì vi phạm và tuyến thông báo.

Ví dụ một lỗi xuất hiện lúc 10:16. Một monitor lùi 15 phút sẽ không lập tức dùng dữ liệu của 10:16 trong lần chạy 10:17. Nếu monitor lấy trung bình cửa sổ dài, còn cần đủ ảnh hưởng để trung bình vượt ngưỡng. Không thể suy thời gian báo chính xác chỉ bằng `W + D` cho mọi loại điều kiện.

Đặt câu hỏi thiết kế cụ thể: nếu dịch vụ mất khả năng phục vụ lúc này, người trực cần biết sau bao lâu? Nếu câu trả lời là vài phút mà metric cloud thường đến sau nhiều phút hơn, phải bổ sung nguồn phù hợp thay vì ép monitor cloud chạy sát hiện tại.

Giữ cloud metrics để xác nhận trạng thái tài nguyên và đối chiếu nền tảng; dùng tín hiệu trực tiếp hơn cho phản ứng nhanh khi đã xác nhận độ đầy đủ và phạm vi của chúng.

## 8. Đo độ trễ khả dụng bằng quan sát lặp lại

Không cần giả định một giá trị delay cho toàn bộ cloud account. Chọn một số metric đại diện cho dịch vụ, account, region và cách thu thập đang dùng. Với metric báo liên tục, ghi lại các snapshot đọc cùng query ở các thời điểm liên tiếp.

| Bucket nguồn giả định | Lần đầu nhìn thấy trong lần quan sát | Độ tuổi tại lúc thấy |
| --- | --- | --- |
| 10:00 | 10:09 | 9 phút |
| 10:01 | 10:13 | 12 phút |
| 10:02 | 10:14 | 12 phút |

Bảng chỉ là ví dụ. “Lần đầu nhìn thấy” được giới hạn bởi khoảng cách giữa hai lần kiểm tra, nên đây là phép đo có sai số. Nếu nguồn điều chỉnh giá trị sau lần xuất hiện đầu, cần ghi thêm thời điểm giá trị ổn định theo tiêu chí đã chọn.

Metric lỗi chỉ phát khi có lỗi không phù hợp làm đồng hồ đo độ tươi liên tục. Không thấy điểm lỗi mới có thể là điều bình thường. Chọn metric có hợp đồng báo liên tục hoặc một tín hiệu kiểm tra được thiết kế rõ ràng.

Đo ở tải bình thường, sau deploy và khi account có nhiều tài nguyên. Ghi phân bố độ trễ cùng các đợt trễ bất thường; không dùng duy nhất trung bình để chọn delay cho monitor quan trọng.

## 9. Chọn delay và khoảng dự phòng có lý do

Một quy trình chọn giá trị thử nghiệm:

1. Xác định độ phân giải, cơ chế timestamp và tuyến thu thập của metric.
2. Quan sát thời gian khả dụng trong những điều kiện đại diện.
3. Chọn delay bao phủ phần độ trễ thông thường phù hợp độ tin cậy mong muốn.
4. Thêm khoảng dự phòng có giải thích, rồi tính lại tác động tới thời gian phát hiện.
5. Theo dõi dữ liệu trễ vượt dự kiến như vấn đề thu thập cần điều tra.

Không có delay hữu hạn nào bảo đảm dữ liệu sẽ luôn đến khi tuyến thu thập hỏng. Nếu phần đuôi độ trễ tăng mạnh do API throttle, cứ tăng delay mãi sẽ làm monitor quá chậm và che nguyên nhân.

Với công thức có nhiều metric, mức ổn định phụ thuộc các thành phần cần thiết, không chỉ metric đến sớm nhất. Trước khi dùng chung một delay, xác nhận tử số và mẫu số cùng giai đoạn, cùng nhóm tài nguyên và cùng ý nghĩa thống kê.

Ghi lý do chọn `D` trong cấu hình hoặc runbook để người sửa sau hiểu đó là bù độ trễ nào. Kiểm tra lại khi chuyển từ polling sang streaming hoặc thay đổi phạm vi account.

## 10. Full window không xác nhận mọi dữ liệu đã hoàn tất

`require_full_window` là điều kiện cho phép engine đánh giá dựa trên cách dữ liệu lấp các bucket. Nó không có thông tin để chứng minh nhà cung cấp đã gửi đủ mọi quan sát. Nếu không đạt điều kiện, lần đánh giá có thể bị bỏ qua và trạng thái được giữ lại. [Datadog: Data window của metric monitor](https://docs.datadoghq.com/monitors/types/metric/#data-window).

Điều này tạo hai bẫy. Thứ nhất, bật full window cho metric thưa có thể làm monitor hiếm khi đánh giá. Thứ hai, một cửa sổ có điểm ở các bucket vẫn có thể chứa giá trị chưa hoàn chỉnh hoặc thiếu một số nhóm tài nguyên.

Chọn full window dựa trên hợp đồng metric và ý nghĩa cảnh báo. Với một job chỉ chạy vài lần mỗi giờ, yêu cầu dữ liệu liên tục thường không phù hợp. Với metric liên tục, việc cần full window hay không phải được kiểm chứng cùng cơ chế no data và delay.

Đừng xem full window là nút “đợi metric cloud tới”. Delay lùi giai đoạn được đọc; full window quyết định một giai đoạn có đủ điều kiện để đánh giá hay không. Hai tùy chọn giải quyết các vấn đề khác nhau.

## 11. Phân biệt các tùy chọn thường bị dùng thay nhau

| Tùy chọn hoặc khái niệm | Câu hỏi nó giải quyết | Điều cần tránh |
| --- | --- | --- |
| Evaluation window | Gom bao lâu để tính giá trị? | Dùng cửa sổ lớn để che dữ liệu chưa tới |
| Evaluation delay | Nhìn lùi bao xa để dữ liệu kịp đến? | Đặt quá lớn làm phản ứng chậm |
| Require full window | Có đánh giá khi cửa sổ chưa đạt điều kiện dữ liệu? | Tưởng nó chứng minh nguồn đã gửi xong |
| New group delay | Có chờ nhóm mới trước khi cảnh báo? | Dùng nó để bù trễ lặp lại của nhóm cũ |
| Missing data behavior | Query không trả dữ liệu thì trạng thái ra sao? | Đồng nhất thiếu dữ liệu với số 0 |
| Recovery/auto resolve | Khi nào trạng thái cảnh báo kết thúc? | Coi kết thúc thông báo là hệ thống đã hồi phục |

New group delay liên quan vòng đời nhóm mới trong multi alert; nó không thay thế evaluation delay cho mọi lần đánh giá của các nhóm đã tồn tại. Tên và khả năng cấu hình còn phụ thuộc loại monitor. [Datadog: New group delay](https://docs.datadoghq.com/monitors/configuration/#new-group-delay).

Khi nhận một monitor cũ, đọc query và toàn bộ các tùy chọn liên quan trước khi chỉnh ngưỡng. Ngưỡng đúng vẫn có thể tạo hành vi sai nếu engine đang đọc sai giai đoạn hoặc xử lý dữ liệu thiếu không đúng mục đích.

## 12. Dữ liệu thiếu không có cùng ý nghĩa với số 0

Một query rỗng có thể do nguồn chưa gửi, integration hỏng, tag thay đổi, không có tài nguyên phù hợp hoặc workload không phát điểm. Số 0 là một giá trị đo; nó chỉ có ý nghĩa khi hợp đồng metric xác định rõ.

Ví dụ “không thấy metric lỗi” có thể nghĩa không có lỗi được báo hoặc tuyến thu thập lỗi. Với metric backlog, không có điểm không tự chứng minh hàng đợi rỗng. Với CPU, giá trị bị giữ từ trước không cho biết CPU hiện tại.

Kiểm tra lựa chọn khi thiếu dữ liệu của đúng monitor. Một số cấu hình cho phép hiện NO DATA, giữ trạng thái cũ, đánh giá như zero hoặc chuyển OK. Đừng suy trạng thái màu xanh luôn đi kèm một phép đo mới. [Datadog: xử lý thiếu dữ liệu](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/).

Cần kiểm chứng cả nhóm đã từng có dữ liệu lẫn nhóm chưa từng xuất hiện. Một monitor group theo tag không tự biết danh sách tài nguyên đáng lẽ phải tồn tại nếu chúng chưa từng gửi điểm. Với yêu cầu giám sát tài nguyên bắt buộc, bổ sung kiểm tra inventory hoặc tín hiệu hiện diện phù hợp.

## 13. Đừng lấp khoảng trống chỉ để đường biểu đồ đẹp

Nội suy hoặc giữ giá trị cũ có thể hợp lý với một số gauge báo đều, nhưng không tạo thêm phép đo thực tế. Giữ một giá trị CPU cũ trong giai đoạn không có dữ liệu có thể làm người xem tưởng trạng thái vẫn hiện hành.

Điền zero vào count cũng cần hiểu hợp đồng nguồn. Với một metric được phép không phát điểm khi không có sự kiện, zero có thể có ý nghĩa trong điều kiện thu thập đang khỏe. Nếu không có cách phân biệt nguồn im lặng với collector hỏng, việc điền zero có thể che sự cố.

Công thức chia nhạy với thời điểm hai chuỗi tới. Datadog lưu ý dữ liệu thưa và cửa sổ ngắn có thể gây kết quả số học không mong muốn; delay ngắn có thể giúp đồng bộ thời điểm dữ liệu khả dụng trong một số tình huống. [Datadog: monitor arithmetic và sparse metrics](https://docs.datadoghq.com/monitors/guide/monitor-arithmetic-and-sparse-metrics/).

Khi dùng hàm fill/default zero, ghi rõ nó áp dụng sau bước nào và làm thay đổi ý nghĩa query ra sao. Thử trường hợp thiếu cả tử số, thiếu mẫu số và mẫu số bằng zero. Không chọn một hàm fill làm biện pháp chung cho mọi cloud metric.

## 14. Cẩn trọng với rollup và bucket chưa đóng

Rollup là cách gom dữ liệu theo thời gian. Một bucket đang mở có thể mới nhận một phần dữ liệu, dù một số điểm đã xuất hiện. Chọn interval ngắn hơn độ phân giải nguồn cũng không tạo thêm thông tin mà nguồn chưa từng đo.

Datadog khuyên thường tránh rollup tùy chỉnh trong monitor do nguy cơ lệch cửa sổ. Nếu dùng, cần tính tới căn chỉnh bucket và delay ít nhất tương ứng interval đã đặt, rồi kiểm chứng cùng độ trễ nguồn. [Datadog: Rollups in monitors](https://docs.datadoghq.com/dashboards/functions/rollup/#rollups-in-monitors).

Không suy ra một công thức chung rằng chỉ cần lấy maximum của delay nguồn và interval là luôn an toàn. Tình huống thực tế còn phụ thuộc timestamp, khoảng cuối chưa đóng và thời điểm dữ liệu được công bố. Kiểm tra các lần đánh giá gần ranh giới bucket.

Khi dashboard và monitor cho giá trị khác nhau, đối chiếu cả thời gian tuyệt đối, rollup, aggregation, nội suy và bộ lọc. Dashboard xem một ngày có thể tự gom điểm khác với monitor năm phút; cùng tên metric chưa đủ để bảo đảm hai phép tính giống nhau.

## 15. Thiết kế tỷ lệ với dữ liệu đã cùng phạm vi

Giả sử cần tỷ lệ lỗi trong một cửa sổ. Nếu errors đã đến mà total chưa tới, kết quả có thể tăng giả. Nếu total đến trước errors, tỷ lệ có thể thấp giả. Thêm delay chỉ hữu ích khi hai nguồn cuối cùng sẽ tới đủ và cùng mô tả một tập yêu cầu.

Với hai metric count phù hợp, cần phân biệt tỷ lệ tổng và trung bình tỷ lệ từng bucket:

```text
Bucket 1: 1 lỗi / 10 yêu cầu
Bucket 2: 9 lỗi / 990 yêu cầu

Tỷ lệ trên toàn cửa sổ = (1 + 9) / (10 + 990) = 1%
Trung bình hai tỷ lệ bucket không cho cùng kết quả.
```

Trong metric monitor Datadog, `.as_count()` có đường đánh giá riêng, thực hiện tổng hợp thời gian trước phép chia khi dùng đúng dạng query; lựa chọn này cần phù hợp loại metric. [Datadog: as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

Không gắn `.as_count()` vào mọi gauge cloud để “sửa độ trễ”. Xác minh metadata, đơn vị và statistic mà integration nhập. Với tỷ lệ, hai vế phải cùng bộ lọc và group by. Không trộn error count từ trace được sampling với tổng request toàn nền tảng rồi coi là tỷ lệ đầy đủ.

Nếu muốn yêu cầu đủ lưu lượng trước khi đánh giá tỷ lệ, thiết kế điều kiện rõ và kiểm chứng bằng cấu hình monitor được hỗ trợ. Không biến mẫu số zero thành một số dương giả chỉ để phép chia có kết quả.

## 16. Ví dụ cấu hình để đọc đúng cơ chế

Ví dụ sau minh họa một metric monitor trên **custom count metric giả định** `demo.cloud.errors`. Nó không phải tên metric AWS bắt buộc và không phải cấu hình có thể áp dụng nguyên trạng cho mọi namespace.

```json
{
  "name": "Demo - errors in a delayed five-minute window",
  "type": "query alert",
  "query": "sum(last_5m):sum:demo.cloud.errors{env:staging}.as_count() > 5",
  "options": {
    "evaluation_delay": 900,
    "require_full_window": false,
    "thresholds": {
      "critical": 5
    }
  }
}
```

Điều kiện đọc là tổng lỗi vượt năm trong một cửa sổ năm phút đã lùi 900 giây. `require_full_window: false` cho phép đánh giá khi cửa sổ không đạt điều kiện full window; nó không bù dữ liệu còn thiếu. Ví dụ chưa xác định nhóm cảnh báo, xử lý thiếu dữ liệu hoặc tuyến thông báo, nên cần hoàn thiện trước khi vận hành.

Tên option và phạm vi áp dụng phải được đối chiếu với API loại monitor đang sử dụng. Kiểm tra hợp lệ cú pháp không chứng minh query trả đúng metric, dữ liệu tới đủ hoặc thời gian phát hiện đáp ứng nghiệp vụ. [Datadog: Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/).

Đọc cả giá trị hiệu lực sau khi lưu, đặc biệt khi monitor được quản lý bằng Terraform hoặc một công cụ khác có giá trị mặc định riêng. Thay đổi qua UI có thể bị ghi đè ở lần áp dụng cấu hình kế tiếp.

## 17. Phối hợp tín hiệu nhanh và cloud metrics

| Nhu cầu | Tín hiệu có thể phù hợp | Phần cần xác nhận |
| --- | --- | --- |
| Người dùng không truy cập được | Synthetic hoặc tín hiệu từ edge/client | Phạm vi vị trí, endpoint và chu kỳ kiểm tra |
| Request ứng dụng tăng lỗi | Metric ứng dụng hoặc APM stats phù hợp | Độ bao phủ, sampling và ngữ nghĩa lỗi |
| Function có timeout/lỗi runtime | Tín hiệu nền tảng và enhanced metrics nếu có | Runtime, đường thu thập, độ trễ thực |
| Tài nguyên cloud quá tải | Cloud metrics và dữ liệu Agent khi phù hợp | Hai nguồn đang đo cùng tài nguyên hay không |
| Collector/integration ngừng thu thập | Tín hiệu tình trạng integration và độ tươi dự kiến | Nhóm nào phải báo liên tục |

Đây là cách phân chia câu hỏi quan sát, không phải yêu cầu cài mọi nguồn. Một nguồn trực tiếp cũng có thể trễ, thiếu hoặc bị giới hạn. Chỉ dùng nó cho cảnh báo nhanh sau khi kiểm chứng hợp đồng báo và tác động khi mất dữ liệu.

Nếu hai monitor dùng hai nguồn phát hiện cùng tác động, điều phối thông báo và runbook để người trực hiểu chúng bổ sung nhau. Không cộng metric hai nguồn như thể chúng là hai tập request độc lập. Cloud metrics trễ có thể xác nhận bối cảnh sau cảnh báo nhanh, thay vì cạnh tranh làm tín hiệu đầu tiên.

## 18. Không trộn dữ liệu “hiện tại” khác tuổi

Một dashboard có latency APM sát hiện tại và CPU cloud chậm mười phút có thể khiến người xem quy sai quan hệ nguyên nhân. Hai đỉnh đặt cạnh nhau chỉ có ý nghĩa khi timestamp, nguồn và giai đoạn so sánh được hiểu đúng.

Bố trí dashboard với nhãn rõ: nguồn, đơn vị, cách tổng hợp và độ trễ dự kiến. Khi điều tra sự cố 10:00, chọn khoảng tuyệt đối bao gồm giai đoạn ấy rồi chờ dữ liệu cloud cần thiết tới; không chỉ nhìn `last_5m` của từng widget.

Có thể tạo nhóm widget phục vụ “phản ứng nhanh” và nhóm “xác nhận từ nền tảng”, nhưng vẫn giải thích phạm vi dữ liệu của chúng. Đường trống ở phần đuôi nên được nhận diện là chưa có dữ liệu thay vì mặc nhiên vẽ về zero.

Với báo cáo tổng hợp hoặc SLO dùng metric cloud, xác định thời điểm chốt số và cơ chế cập nhật khi dữ liệu đến trễ. Một báo cáo chốt quá sớm có thể có mẫu số chưa đủ. Không dùng trạng thái monitor ở thời điểm hiện tại thay cho số liệu hoàn tất của cả kỳ báo cáo.

## 19. Kiểm chứng monitor bằng hai loại bằng chứng

**Preview với dữ liệu lịch sử:** kiểm tra query, threshold, aggregation và các lần chuyển trạng thái giả lập trên dữ liệu đang có. Đây là cách hữu ích để phát hiện ngưỡng không phù hợp hoặc phép tính sai.

**Quan sát monitor theo thời gian thực:** trong giai đoạn thử có kiểm soát, lưu thời điểm nguồn phát dữ liệu, lúc dữ liệu nhìn thấy và lúc monitor ghi trạng thái. Cách này kiểm tra được tác động của việc dữ liệu đến trễ mà một biểu đồ đã backfill có thể che mất.

Datadog cung cấp Source Data và Evaluated Data trong preview để phân biệt chuỗi đầu vào với kết quả điều kiện cảnh báo. Dùng chúng cùng lịch sử monitor khi xác minh cấu hình. [Datadog: Preview graphs](https://docs.datadoghq.com/monitors/configuration/#preview-graphs).

Các trường hợp cần thử gồm: hoạt động bình thường, vượt ngưỡng đủ dài, một đỉnh ngắn, dữ liệu đến trễ, nguồn dừng gửi, nhóm mới, workload không có request và một thành phần của tỷ lệ vắng mặt. Ghi trạng thái dự kiến trước khi thử để kết quả không bị diễn giải theo điều đã xảy ra.

## 20. Tình huống: cảnh báo no data nhưng lịch sử có đủ điểm

Một nhóm nhận NO DATA lúc 14:07 trên metric cloud. Lúc 14:25 họ mở lại biểu đồ và thấy dữ liệu 14:00–14:10 đầy đủ. Monitor dùng `last_5m`, không có evaluation delay, và metric được thu qua API polling.

Trình tự điều tra hợp lý:

1. Xác nhận đúng monitor, group, account, region, query và múi giờ.
2. Đọc trạng thái/evaluation tại 14:07, không suy từ biểu đồ được mở lúc 14:25.
3. Kiểm tra nguồn thu và quan sát thời điểm điểm mới xuất hiện.
4. Xác nhận không có lỗi quyền, tag đổi hay namespace bị loại.
5. Thử delay phù hợp trong phạm vi thử nghiệm, giữ ngưỡng nghiệp vụ để so sánh.
6. Đo lại số lần báo thiếu giả và thời gian phát hiện vi phạm thật.

Nếu delay làm giảm cảnh báo giả nhưng khiến sự cố thật báo quá chậm, giữ kết luận giới hạn: cấu hình đã xử lý một phần vấn đề dữ liệu đến trễ nhưng nguồn này chưa phù hợp yêu cầu phản ứng. Bổ sung tín hiệu nhanh có kiểm chứng, không giảm delay trở lại chỉ để người trực thấy một thông báo sớm hơn.

## 21. Thực hành trong môi trường thử nghiệm

Chuẩn bị metric hoặc tài nguyên thử có hợp đồng báo rõ, monitor thử không gửi tới kênh vận hành và bảng ghi thời gian. Bài học này không yêu cầu tác động vào cloud production hoặc gây gián đoạn tuyến thu thập thật.

### Bước 1: Lập hồ sơ nguồn

Ghi metric, loại, đơn vị, statistic, nguồn API/stream/Agent, độ phân giải, tag và timestamp semantics. Chọn một query cố định có thể lặp lại; không thay bộ lọc giữa các lần đo mà không ghi nhận.

### Bước 2: Quan sát phần đuôi dữ liệu

Đọc lặp cùng khoảng thời gian gần hiện tại với nhịp hợp lý. Ghi lúc một bucket lần đầu xuất hiện và lúc giá trị thay đổi nếu có. Không chạy query dày đến mức tự tạo vấn đề rate limit.

### Bước 3: So sánh cửa sổ và delay

Dùng các monitor thử có cùng ngưỡng, cùng query nhưng cách nhìn thời gian khác nhau. Một cấu hình đọc sát hiện tại, một cấu hình lùi cửa sổ theo giả thuyết độ trễ. Không kết luận chỉ từ preview lịch sử; quan sát các lần chạy thực tế trong giai đoạn thử.

### Bước 4: Thử dữ liệu thiếu có kiểm soát

Trên nguồn thử được quyền điều khiển, tạo trường hợp không có dữ liệu rồi quan sát missing data behavior. Phân biệt không gửi điểm với gửi một điểm zero thật. Nếu không kiểm soát được nguồn, dùng dữ liệu mẫu/pseudocode và ghi giới hạn, không tắt integration thật.

### Bước 5: Kiểm tra một công thức tỷ lệ

Dùng hai count metric thử có cùng phạm vi. Cho hai vế đến khác nhịp trong giới hạn được phép, kiểm tra kết quả trước/sau delay và trường hợp mẫu số zero. Xác nhận monitor đang tính tỷ lệ tổng hay tổng/trung bình các tỷ lệ.

### Bước 6: Đóng thử nghiệm

Ghi delay đã chọn, lý do, thời gian phát hiện đo được và hành vi khi mất dữ liệu. Xóa hoặc dừng monitor thử theo quy trình môi trường, dừng nguồn phát test và giữ cấu hình dự kiến để review. Không coi bài thử đã thành công chỉ vì không còn thông báo.

## 22. Mẫu bàn giao một monitor dùng cloud metrics

```text
Mục tiêu nghiệp vụ:
  Điều kiện cần phát hiện và thời gian phản ứng chấp nhận được:

Phạm vi dữ liệu:
  Provider / account / region / tài nguyên / tag nhóm:
  Metric / loại / đơn vị / statistic / cơ chế thu thập:
  Timestamp đại diện giai đoạn nào:

Thiết kế thời gian:
  Evaluation window W:
  Evaluation delay D và bằng chứng chọn:
  Rollup nếu có, căn chỉnh và lý do:
  Nhịp đánh giá hiệu lực:

Dữ liệu không đầy đủ:
  Require full window:
  Missing data behavior:
  Hành vi nhóm mới, nhóm chưa từng báo và nhóm ngừng báo:

Kiểm chứng:
  Kết quả preview và quan sát thực tế:
  Cảnh báo thật / cảnh báo do trễ / thời gian phát hiện:
  Tín hiệu nhanh bổ sung và người phụ trách tuyến thu thập:

Vận hành:
  Runbook, ngưỡng hồi phục và điều kiện xem lại delay:
```

Một cấu hình có thể giải thích được bằng bảng này sẽ dễ bảo trì hơn một monitor chỉ ghi “delay 900 vì cloud thường chậm”. Khi thay đổi nguồn, số account hoặc cadence, có cơ sở để quyết định phần nào cần đo lại.

## 23. Những bẫy cần nhận ra khi vận hành

- **Đồng nhất resolution với độ tươi:** điểm một phút có thể đến nhiều phút sau.
- **Tăng cửa sổ thay delay:** có thêm điểm cũ nhưng phần cuối vẫn chưa đủ.
- **Bật full window rồi tưởng dữ liệu hoàn tất:** điều kiện bucket không xác nhận mọi điểm nguồn đã tới.
- **Dùng zero cho mọi khoảng trống:** có thể biến collector hỏng thành hệ thống khỏe.
- **Dùng new group delay để chữa trễ định kỳ:** nhóm cũ vẫn gặp cùng vấn đề ở các lần đọc sau.
- **So monitor lúc trước với biểu đồ đã backfill:** hai thời điểm nhìn thấy dữ liệu khác nhau.
- **Tính tỷ lệ từ hai nguồn lệch phạm vi:** delay không sửa được sai lệch ngữ nghĩa hoặc sampling.
- **Lùi quá xa để loại mọi cảnh báo giả:** có thể đánh đổi mất mục tiêu phản ứng.
- **Xem màu OK là bằng chứng dữ liệu mới:** trạng thái còn phụ thuộc missing data, giữ trạng thái và lần đánh giá bị bỏ qua.
- **Giữ delay cũ sau khi đổi tuyến thu:** không tận dụng tốc độ mới hoặc bỏ sót độ trễ phát sinh.

## 24. Tiêu chí hoàn tất thiết kế

Một truy vấn và monitor có tính đến độ trễ cần chỉ rõ giai đoạn đang đánh giá, mức đầy đủ dự kiến của dữ liệu và hành vi khi kỳ vọng ấy không được đáp ứng. Có bằng chứng cho delay, window, phép tổng hợp và missing data; đồng thời đo được thời gian phát hiện tình huống có ý nghĩa nghiệp vụ.

Khi cloud metrics chưa thể đáp ứng tốc độ phản ứng cần thiết, bổ sung nguồn quan sát thích hợp và giữ cloud metrics để kiểm chứng trạng thái nền tảng. Duy trì việc xem lại độ trễ sau thay đổi integration, streaming, phạm vi account hoặc cách nhóm tài nguyên, vì đó là một phần của hợp đồng vận hành monitor.
