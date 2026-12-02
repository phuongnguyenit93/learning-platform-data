# Kiểm thử monitor với dữ liệu và lịch sử thực tế

Một monitor lưu thành công chưa chứng minh nó phát hiện đúng vấn đề mà nhóm vận hành cần biết. Cần kiểm tra query, cách đánh giá theo thời gian, chuyển trạng thái, phạm vi group và đường thông báo bằng dữ liệu có ý nghĩa với hệ thống thực.

Bài học thuộc chương **Monitor cơ bản**, hướng dẫn dùng lịch sử được phép truy cập để đánh giá monitor Datadog trước và sau thay đổi. Các số liệu, tên metric và kết quả minh họa trong bài đều tự dựng; quy trình dành cho người học áp dụng lên dữ liệu thật trong phạm vi công việc được giao. Bài viết không đọc tài khoản Datadog thật, tạo/sửa monitor, gây lỗi hệ thống hoặc gửi test notification.

## 1. Xác định câu hỏi kiểm thử trước khi mở graph

Một kế hoạch rõ cần nói monitor phải phát hiện tình huống nào và người nhận làm gì khi nó xuất hiện. “Báo khi CPU cao” chưa đủ để phân loại một thông báo là hữu ích hay thừa nếu chưa có phạm vi và mục tiêu hành động.

Ví dụ ý định tự dựng:

```text
Đối tượng:
  Worker checkout thuộc môi trường được giao

Cần phát hiện:
  Tình trạng sử dụng CPU theo query đã chọn cần nhóm vận hành điều tra

Cần phân biệt:
  Đỉnh ngắn đã được dự kiến, thay đổi vòng đời worker,
  dữ liệu thiếu và tình trạng kéo dài cần can thiệp

Kết quả cần biết:
  Đúng group, đúng thời gian, đúng trạng thái và thông báo có thể hành động
```

Mục tiêu này cần được nhóm sở hữu làm rõ bằng nhu cầu thực; nó không tự làm mọi đỉnh CPU thành sự cố của người dùng.

Tách các câu hỏi kiểm thử:

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Định nghĩa có được chấp nhận không? | Cú pháp/schema và kết quả validation phù hợp |
| Query có nhìn đúng dữ liệu không? | Source, filter, tags, đơn vị và tập dữ liệu thực |
| Điều kiện có phát hiện đúng lịch sử không? | Giá trị sau evaluation và nhãn tình huống độc lập |
| Trạng thái có đổi đúng không? | Transitions theo group cùng cấu hình liên quan |
| Thông báo có tới đúng nơi và đọc được không? | Bằng chứng riêng của message/routing/delivery |
| Khi triển khai mới, hành vi có giữ được không? | Quan sát runtime trên phiên bản cấu hình đã ghi nhận |

Một phép thử chỉ trả lời phần nó thực quan sát được. Graph có đường không chứng minh routing đúng; nhận được thông báo thử không chứng minh query đã vượt mốc trên dữ liệu thật.

## 2. Ghi phiên bản cấu hình và phạm vi dữ liệu

Trước khi đọc lịch sử, ghi cấu hình mà kết luận sẽ áp dụng:

- Monitor ID, type, tên và người sở hữu.
- Query đầy đủ, source và các group keys.
- Unit/type, formula, modifiers, interpolation và rollup nếu có.
- Evaluation window, aggregation, delay và điều kiện full window.
- Warning/alert/recovery cùng toán tử.
- Missing-data behavior, vòng đời group và lựa chọn liên quan.
- Notification rules, message, người nhận và downtime nếu thuộc phạm vi thử.
- Thời điểm lấy cấu hình và cách nhận diện phiên bản/baseline.

Đừng chỉ ghi tên monitor: tên có thể đổi, còn cùng một ID cũng có thể đã dùng nhiều cấu hình trong khoảng lịch sử.

Query lab minh họa:

```text
avg(last_5m):avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host} > 85
```

Giả định `lab.worker.cpu_pct` là gauge 0–100 và filter/grouping đúng contract. Bộ mốc thử có thể gồm warning 70, critical 85, warning recovery 60 và critical recovery 75; tất cả chỉ là ví dụ, không phải ngưỡng production.

Nếu query thực là error ratio hoặc percentile, ghi đủ tập dữ liệu và phép tổng hợp. Một con số có vẻ hợp lý nhưng được tính trên sai denominator hoặc sai tập request sẽ làm các bước đánh giá sau mất ý nghĩa.

## 3. Validation, preview, runtime và test notification là các lớp riêng

Datadog có endpoint [Validate a monitor](https://docs.datadoghq.com/api/latest/monitors/validate-a-monitor/) để kiểm tra định nghĩa monitor. Kết quả được chấp nhận ở lớp cấu hình không chứng minh dữ liệu hoặc tác động vận hành đã đúng.

Mô hình kiểm thử:

```mermaid
flowchart TD
    A[Mục tiêu và cấu hình có phiên bản] --> B[Đối chiếu định nghĩa và query]
    B --> C[Đọc dữ liệu nguồn thực được phép]
    C --> D[Preview và tính evaluation trên các đoạn lịch sử]
    D --> E[So với nhãn tình huống độc lập]
    E --> F[Quan sát runtime theo phạm vi triển khai]
    F --> G[Kiểm chứng message, routing và delivery riêng]
    G --> H[Ghi kết luận, giới hạn và thay đổi tiếp nếu cần]
```

Với quy trình chỉ được đọc/thiết kế, có thể hoàn thành các phần lịch sử và ghi phần runtime/delivery chưa thử. Không tạo thêm monitor hoặc gửi thông báo chỉ để mọi ô đều được ghi “PASS”.

Nếu dùng API validation trong một công việc được giao, dùng credential và quyền phù hợp, không dán chúng vào báo cáo. Bài học không gọi validation endpoint hoặc chạy thư viện API; chỉ dẫn nguồn để phân biệt năng lực của từng lớp thử.

## 4. Chọn tập lịch sử có khả năng làm lộ điểm yếu

Một giờ bình thường không đủ để kết luận monitor phù hợp cho mọi ca trực. Chọn khoảng có các tình huống liên quan mục tiêu và có dữ liệu còn trong phạm vi lưu giữ/query được.

| Đoạn lịch sử | Lý do nên xem |
|---|---|
| Mức tải bình thường | Hiểu nền và thông báo không cần thiết |
| Giờ cao điểm/thấp điểm | Kiểm tra thay đổi theo chu kỳ |
| Một sự cố đã được ghi nhận | Kiểm tra phát hiện đúng group và thời gian |
| Đỉnh ngắn không cần hành động | Kiểm tra khả năng bỏ qua nhiễu theo mục tiêu |
| Triển khai/bảo trì có ghi nhận | Phân biệt hành vi dự kiến và tình huống phát sinh |
| Mất dữ liệu hoặc đến trễ | Kiểm tra chính sách ngoài threshold |
| Group mới/biến mất | Kiểm tra vòng đời và độ phủ |
| Giai đoạn hồi phục | Kiểm tra giữ/thoát trạng thái và nội dung recovery |

Chọn theo thực tế hệ thống, không bắt buộc phải có mọi tình huống trong một khoảng duy nhất. Khi dữ liệu không có hoặc hết retention, ghi thiếu bằng chứng thay vì suy diễn lịch sử.

Giữ cả những khoảng không chứa sự cố được biết. Nếu chỉ lấy các đoạn từng alert để chỉnh ngưỡng, khó biết monitor bỏ sót điều gì hoặc hoạt động thế nào trên nền bình thường.

Khi so hai cấu hình, dùng cùng tập lịch sử, scope và cách gán nhãn. Thay cả tập dữ liệu lẫn bộ mốc rồi so số thông báo sẽ khó tách nguyên nhân khác biệt.

## 5. Nhãn tình huống cần độc lập với chính monitor

Để biết monitor phát hiện đúng hay không, cần một nguồn xác định tình huống ngoài việc nó đã báo. Nguồn đó có thể là ghi nhận điều tra, incident timeline, log nghiệp vụ được phép, thay đổi triển khai hoặc kết quả quan sát người dùng đã được xác minh.

Không dùng “monitor đã alert” làm tiêu chí duy nhất gán nhãn “có vấn đề cần alert”, rồi tính tỷ lệ phát hiện trên cùng nhãn đó. Cách làm vòng tròn không đo được giá trị thực của monitor.

Với mỗi tình huống được chọn, ghi:

```text
Tham chiếu tình huống:
Thời gian và múi giờ:
Group/service thực bị ảnh hưởng:
Dấu hiệu và hành động cần thiết:
Nguồn bằng chứng được phép:
Khoảng bắt đầu và hồi phục ước lượng:
Mức độ chắc chắn của nhãn:
```

Có thể có thời điểm bắt đầu theo tài nguyên, theo triệu chứng ứng dụng và theo tác động người dùng khác nhau. Chọn định nghĩa phù hợp mục tiêu monitor và giữ nó nhất quán khi tính độ trễ.

Nếu nhóm chưa thống nhất một đoạn là sự cố cần hành động hay chỉ là biến động, giữ nhãn **chưa chắc chắn** và ghi lý do. Ép mọi trường hợp vào đúng/sai có thể tạo một con số chính xác bề ngoài nhưng thiếu cơ sở.

Không đưa payload nhạy cảm vào tập gán nhãn chỉ để người đọc tin kết luận. Lưu tham chiếu tới bằng chứng ở nơi có quyền phù hợp và tóm tắt kỹ thuật tối thiểu trong báo cáo.

## 6. Đọc Source Data, Evaluated Data và Transitions đúng vai trò

Trang monitor có các góc nhìn dữ liệu nguồn, kết quả đánh giá và chuyển trạng thái; tính khả dụng còn tùy loại/trải nghiệm trang. Datadog mô tả chúng tại [Status Graphs](https://docs.datadoghq.com/monitors/status/graphs/).

| Góc nhìn | Dùng để trả lời |
|---|---|
| Source Data/History | Query đang nhìn thấy chuỗi dữ liệu nào? |
| Evaluated Data/Evaluation | Giá trị sau điều kiện tổng hợp theo cửa sổ là bao nhiêu? |
| Transitions | Group đã đổi trạng thái lúc nào? |
| Event/notification context | Điều gì được ghi nhận hoặc gửi trong ngữ cảnh đó? |

Tên trong giao diện có thể khác giữa trải nghiệm hiện hành và legacy; giữ ý nghĩa của từng loại bằng chứng thay vì học thuộc vị trí nút.

Ví dụ năm điểm số tự dựng có cùng trọng số:

```text
10, 20, 30, 40, 50
Average = 30
```

Một source graph có thể cho thấy điểm cuối 50, trong khi evaluation dùng average cửa sổ đang so lượng 30 với threshold. Hai con số không cần giống nhau. Hướng dẫn [Monitor History and Evaluation Graphs](https://docs.datadoghq.com/monitors/guide/history_and_evaluation_graphs/) giải thích sự khác biệt giữa chuỗi nguồn và kết quả đã giảm theo evaluation window.

Chọn đúng group khi đối chiếu. Một timeline tổng hoặc filter chỉ các group đang alert có thể không biểu diễn đủ group đã từng có trong một tình huống cũ.

Một ô trống hoặc đoạn non-reporting cũng cần được diễn giải theo nguồn, vòng đời và policy; không tự gắn nó thành 0 hoặc OK trong bảng kiểm thử.

## 7. Dùng Evaluation Preview để đánh giá cấu hình đang đề xuất

Trong editor, Evaluated Data preview mô tả cách monitor **sẽ** đánh giá dữ liệu theo query và threshold hiện tại; Source Data preview giúp xem query output trước logic cảnh báo. Tài liệu mô tả khả năng này tại [Configure Monitors — Preview graphs](https://docs.datadoghq.com/monitors/configuration/#preview-graphs).

Một quy trình đọc preview:

1. Chọn khoảng lịch sử và group thuộc tập kiểm thử.
2. Kiểm tra source query có đúng dữ liệu cần nhìn.
3. Đối chiếu giá trị được tính với aggregation/window đã ghi.
4. Xem các chuyển trạng thái mà cấu hình đề xuất sẽ tạo.
5. So thời điểm và group với nhãn tình huống độc lập.
6. Ghi cấu hình, khoảng thử và phần chưa được preview hỗ trợ.

Không gọi kết quả này là “monitor đã gửi thông báo lúc đó” nếu đang preview một cấu hình mới trên dữ liệu lịch sử. Đây là bằng chứng cho hành vi giả định của cấu hình đang xét, không thay thế lịch sử runtime của cấu hình cũ.

Sau khi đổi một mốc hoặc query trong editor, preview có thể phản ánh cách mới. Ghi candidate version để người tiếp nhận không so một ảnh preview mới với một event cũ rồi tưởng chúng được tạo từ cùng cấu hình.

Không cần bấm Save chỉ để đọc một đề xuất nếu quy trình hiện có cho phép xem preview trước lưu. Nếu chức năng không có cho loại monitor/tài khoản đang dùng, ghi giới hạn và dùng phương pháp đối chiếu khác trong phạm vi được giao.

## 8. Tái dựng một điểm evaluation bằng query và cửa sổ khớp

Khi một evaluation value gây nghi ngờ, chọn một thời điểm cụ thể và tính lại trên đúng phạm vi thay vì nhìn toàn graph bằng mắt.

Ví dụ lab:

```text
Thời điểm evaluation: 12:00
Window: 5 phút
Evaluation delay: 2 phút

Khoảng dữ liệu cần đối chiếu về mặt thời gian:
  11:53 → 11:58
```

Cần giữ đúng query, filter, group, formula, modifiers và aggregation. Trong một phép đối chiếu đơn giản, có thể dùng query value trong Notebook cho cùng cửa sổ; Datadog hướng dẫn cách này tại [Monitor History and Evaluation Graphs](https://docs.datadoghq.com/monitors/guide/history_and_evaluation_graphs/).

Bảng ghi nhận:

| Thành phần | Monitor | Query đối chiếu |
|---|---|---|
| Source và metric | Đúng nguồn được chọn | Cùng nguồn |
| Scope/group | Host/service liên quan | Cùng tags và group |
| Timeframe | Cửa sổ tương ứng evaluation/delay | Khoảng cố định khớp |
| Formula/modifier | Nguyên biểu thức có ý nghĩa | Không bỏ hàm hoặc đổi thứ tự tùy ý |
| Phép rút gọn | Average/max/min/sum/percentile theo cấu hình | Tương ứng mục đích đánh giá |
| Unit | Lượng số monitor so ngưỡng | Cùng đơn vị số |

Với arithmetic hoặc `as_count()`, đừng mặc định một widget trông giống nhau là cùng evaluation path. Chỉ kết luận tương đương sau khi đã khớp phép tổng hợp và thứ tự tính có liên quan. Tham khảo [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

Nếu kết quả vẫn khác, ghi các điểm dữ liệu, interval/rollup, thời điểm có sẵn và phần không thể tái tạo. Một phép đối chiếu không khớp có thể cho thấy thiếu context chứ chưa đủ chứng minh lỗi sản phẩm.

## 9. Lịch sử hiện tại có thể khác dữ liệu monitor đã có lúc chạy

Một điểm backfill xuất hiện trên graph sau sự kiện không chứng minh nó đã có trước lần monitor quyết định. Tương tự, query/threshold hiện tại có thể khác cấu hình ở ngày xảy ra sự cố.

Ví dụ tự dựng:

```text
10:00 — timestamp của điểm metric
10:02 — monitor chạy lần đánh giá cần điều tra
10:04 — điểm 10:00 mới tới đường query
10:10 — người vận hành mở graph, thấy điểm ở 10:00
```

Khi đọc lịch sử lúc 10:10, phải giữ thông tin “đến lúc 10:04” nếu muốn giải thích kết quả 10:02. Datadog mô tả trường hợp dữ liệu có vẻ tồn tại trên graph nhưng từng gây NO DATA tại [Adjusting No Data alerts for metric Monitors](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/).

Lập timeline gồm:

- Thời gian triệu chứng hoặc sự kiện được gán nhãn.
- Timestamp của dữ liệu liên quan.
- Thời điểm dữ liệu có sẵn khi xác định được.
- Evaluation time/window/delay.
- Query/configuration version đang có hiệu lực.
- Transition và notification thực đã ghi nhận.

Preview dựa vào dữ liệu hiện có có thể hữu ích để chọn cấu hình tương lai, nhưng không tự tái tạo được mọi giới hạn dữ liệu và hành động quản trị trong quá khứ. Ghi rõ phần nào là dựng lại, phần nào là lịch sử thực quan sát được.

## 10. Kiểm thử cả đường vào cảnh báo, đường hồi phục và dữ liệu thiếu

Một monitor cần được thử ngoài đoạn x vượt critical. Ma trận tối thiểu nên xuất phát từ các nhánh cấu hình đã chọn:

| Nhóm ca | Điều cần kiểm tra |
|---|---|
| Nền bình thường | Không tạo hành động thừa theo mục tiêu |
| Gần warning | Operator, điểm đúng bằng mốc và hành động warning |
| Vượt critical | Group/thời điểm phát hiện đúng |
| Dao động quanh mốc | Tần suất đổi trạng thái, tác động recovery threshold |
| Giảm nhưng chưa đạt recovery | Trạng thái giữ có đúng thiết kế không? |
| ALERT xuống WARNING | Nội dung có còn yêu cầu theo dõi phù hợp không? |
| Hồi phục về OK | Đúng mốc, đúng cửa sổ và đủ dữ liệu |
| Zero thật | Không nhầm với việc không có phép đo |
| Thiếu interval/rỗng window | Missing-data policy và khả năng skip |
| Điểm tới trễ | Delay và bằng chứng có sẵn tại evaluation |
| Group mới/biến mất | Vòng đời, độ phủ và thông báo liên quan |

Recovery threshold có tính nhớ trạng thái: cùng một x có thể dẫn tới cách giữ/rời cảnh báo khác nhau theo trạng thái trước. Đối chiếu [Recovery thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/) và kiểm tra cả nhánh tăng lẫn giảm.

Trạng thái monitor cũng không luôn đồng nhất với một evaluation result riêng lẻ. Datadog phân biệt evaluation và trạng thái được giữ theo group, kể cả trường hợp skip hoặc auto-resolve tại [Troubleshooting Monitor Alerts](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/).

Vì vậy, đừng dùng một ô evaluation xấu rồi khẳng định đã có đúng một notification, hoặc thấy trạng thái OK rồi khẳng định evaluation vừa có dữ liệu khỏe. Kiểm tra thêm transition và cơ chế liên quan.

## 11. Đo phát hiện đúng, báo thừa và bỏ sót trên cùng đơn vị tình huống

Chọn đơn vị đánh giá trước khi đếm. Một sự cố có thể làm nhiều group cảnh báo và có nhiều lần renotify. Nếu đếm mỗi notification là một “sự cố được phát hiện”, kết quả dễ phóng đại.

Có thể dùng quy ước episode do nhóm định nghĩa: các transition/notifications liên quan cùng một tình huống, group hoặc phạm vi trong khoảng được thống nhất. Ghi cách gộp và cách ghép alert với tình huống; không thay quy ước giữa các candidate.

| Ký hiệu | Ý nghĩa trong tập đã gán nhãn |
|---|---|
| TP | Tình huống cần phát hiện đã được monitor phát hiện phù hợp |
| FP | Episode cảnh báo không tương ứng tình huống cần hành động theo mục tiêu |
| FN | Tình huống cần phát hiện nhưng monitor không phát hiện phù hợp |
| Chưa chắc | Thiếu bằng chứng để gán đúng/sai đáng tin cậy |

Ví dụ **hoàn toàn tự dựng**, một tập gồm 10 tình huống cần phát hiện. Candidate A phát hiện 8, bỏ sót 2; tạo tổng 12 episode, trong đó 4 episode báo thừa theo quy ước đã chọn:

```text
TP = 8, FP = 4, FN = 2

Precision = TP / (TP + FP) = 8 / 12 ≈ 66,7%
Recall    = TP / (TP + FN) = 8 / 10 = 80%
```

Đây là phép tính minh họa, không phải benchmark Datadog hay kết quả một hệ thống thật. Nếu mẫu số bằng 0 hoặc nhãn chưa đủ, ghi chưa xác định thay vì tạo phần trăm để điền bảng.

Hai chỉ số này vẫn chưa cho biết cảnh báo tới muộn, sai người nhận hoặc thiếu context. Dùng cùng các phép đo vận hành tiếp theo để đánh giá khả năng hành động.

## 12. Độ trễ, nhiễu và hồi phục cần được đo riêng

Chọn mốc bắt đầu theo mục tiêu đã thống nhất. Ví dụ nếu tình huống được xác định bắt đầu lúc 10:00, monitor chuyển alert lúc 10:06 và thông báo thực tới lúc 10:07:

```text
Độ trễ tới trạng thái alert: 6 phút
Độ trễ tới thông báo nhận được: 7 phút
```

Không gộp hai lượng thành một con số mà không ghi tên. Phần chênh có thể liên quan cadence, evaluation window/delay, dữ liệu tới trễ hoặc đường delivery; muốn phân rã cần bằng chứng từng chặng.

Ngoài precision/recall, có thể ghi:

- Thời gian từ dấu hiệu cần phát hiện tới transition phù hợp.
- Thời gian tới thông báo thực nhận nếu đã kiểm chứng.
- Số episode, số group và số notification/renotify liên quan.
- Số lần đổi qua lại không tạo hành động mới.
- Thời gian giữ alert sau khi tín hiệu đã cải thiện theo tiêu chí đã chọn.
- Phạm vi khoảng thiếu dữ liệu hoặc tình huống chưa có độ phủ.

Monitor về OK theo điều kiện query không tự chứng minh mọi tác động người dùng đã hết. Nếu cần thời gian hồi phục dịch vụ, đo bằng nguồn xác định tác động phù hợp, bên cạnh thời gian hồi phục monitor.

Nếu có ít tình huống, đọc từng ca thay vì chỉ trình bày một số trung bình. Một ca quan trọng bị bỏ sót có thể đáng quan tâm hơn việc giảm nhiều cảnh báo nền không quan trọng.

## 13. So sánh các candidate mà không chỉ tối ưu số thông báo

Giữ cùng lịch sử, nhãn và quy ước episode khi so cấu hình. Thay một nhóm yếu tố có mục đích, rồi giải thích nó làm kết quả đổi thế nào.

Tiếp tục ví dụ **tự dựng** ở mục 11:

| Candidate | TP | FP | FN | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| A | 8 | 4 | 2 | 66,7% | 80% |
| B | 7 | 1 | 3 | 87,5% | 70% |

B có ít episode báo thừa và precision cao hơn, nhưng bỏ sót nhiều hơn trong tập này. Không thể chỉ dùng cột FP để tuyên bố B tốt hơn. Cần đọc tình huống bị bỏ sót, độ trễ và mục tiêu mà nhóm chấp nhận.

Nếu liên tục chỉnh mốc trên cùng vài ca đã biết, cấu hình có thể phù hợp rất sát các ca đó nhưng thiếu bằng chứng cho những khoảng khác. Giữ một phần lịch sử khác hoặc thời gian tiếp theo để kiểm tra sau khi đã chọn candidate.

Một cách ghi thay đổi:

```text
Candidate A:
  Cấu hình baseline đã ghi nhận.

Candidate B:
  Chỉ thay evaluation window để giảm đỉnh ngắn theo mục tiêu.

Giữ nguyên khi so:
  Source, filter, group, nhãn tình huống và đơn vị đếm episode.

Đọc kết quả:
  Phát hiện đúng/bỏ sót, thời gian phát hiện, hồi phục và số thông báo.
```

Không thay threshold, window, filter và missing-data policy cùng lúc rồi quy toàn bộ khác biệt cho một mốc mới. Nếu bắt buộc thay nhiều phần, mô tả như một thiết kế mới và ghi rõ giới hạn trong việc giải thích nguyên nhân.

## 14. Test Notifications kiểm chứng đường thông báo, không thay kiểm thử query

Datadog có Test Notifications cho các loại monitor được hỗ trợ. Người thử chọn transition/group theo tùy chọn có sẵn rồi Run Test gửi tới người và dịch vụ được cấu hình. Test tạo event và tiêu đề có `[TEST]`; xem [Notifications — Test notifications](https://docs.datadoghq.com/monitors/notify/#test-notifications).

Do nó gửi thông điệp thật, chỉ thực hiện trong phạm vi người nhận và kênh thử đã được giao. Không dùng nút này trên một monitor đang trỏ tới nhóm trực production chỉ để kiểm tra câu chữ.

Tách các kết luận:

| Bằng chứng | Kết luận có thể rút ra |
|---|---|
| Preview của message | Nội dung nhánh được trình bày ra sao trong context thử |
| Test Notification đã tới nơi nhận lab | Đường gửi/nội dung thử hoạt động trong phạm vi đó |
| Transition runtime có event và delivery | Có bằng chứng vận hành cho lần chuyển được ghi nhận |
| Query validation thành công | Định nghĩa được chấp nhận ở lớp validation tương ứng |

Một thông báo `[TEST]` không phải sự cố được phát hiện trên dữ liệu nguồn. Loại chúng khỏi thống kê TP/FP/episode runtime theo quy ước đã chọn, hoặc ghi thành loại riêng.

Kiểm tra các nhánh cần dùng: warning, alert, giảm xuống warning, recovery và no-data nếu cấu hình có. Xem group, tag variables, link điều tra, đơn vị, hướng dẫn hành động và người nhận thực. Một template nhìn đúng ở một group không chứng minh nó xử lý đủ group khác hoặc trường thiếu.

Bài này không bấm Run Test, không gửi email/chat/webhook và không nhận bằng chứng delivery thật. Phần đó phải được ghi chưa thực hiện khi áp dụng bài ở phạm vi chỉ đọc.

## 15. Mute hoặc Resolve thủ công không tạo bằng chứng hồi phục tự nhiên

Trang status có hành động Resolve. Tài liệu hiện hành mô tả nó đưa trạng thái tạm về OK tới lần đánh giá tiếp, sau đó evaluation lại dựa trên dữ liệu bình thường. Xem [Monitor Status Page](https://docs.datadoghq.com/monitors/status/status_page/).

Nếu dùng hành động này trong một bài thử được phép, ghi riêng sự can thiệp. Không ghép nó thành một ca “đã đạt recovery threshold” khi dữ liệu chưa chứng minh điều đó.

Downtime/muting quản lý im lặng theo cấu hình và không ngăn monitor đổi trạng thái. Đối chiếu [Downtimes](https://docs.datadoghq.com/monitors/downtimes/) khi đọc đoạn lịch sử có bảo trì.

Các cơ chế cần đánh dấu riêng trong tập kiểm thử:

- Thao tác Resolve hoặc thay cấu hình trong khi đang alert.
- Auto-resolve do không còn dữ liệu.
- Downtime/muting và chính sách thông báo tương ứng.
- Test notifications và các sự kiện thử.
- Group hết vòng đời hoặc bị loại khỏi status.

Không nhận thông báo trong một đoạn bị mute không đồng nghĩa query không phát hiện. Một trạng thái OK sau thao tác thủ công không chứng minh điều kiện tự nhiên đã hồi phục. Lịch sử có thể vẫn hữu ích nếu những yếu tố này được ghi nhận rõ.

## 16. Quan sát runtime sau thay đổi trên phạm vi phù hợp

Lịch sử giúp chọn candidate; runtime cho biết nó hoạt động thế nào với dữ liệu mới và đường vận hành thực. Nếu công việc được giao có triển khai, dùng phạm vi và người nhận phù hợp với giai đoạn kiểm chứng.

Trước triển khai, giữ baseline/query/options đã chọn và cách quay về. Xác định đúng monitor ID nếu cập nhật tài nguyên cũ; không chỉ dựa vào một tên có thể trùng.

Trong quan sát ban đầu:

1. Xác nhận query nhìn thấy group cần theo dõi.
2. Theo dõi dữ liệu đến đủ, evaluation và các lần skip/no-data có liên quan.
3. Đối chiếu transition với mục tiêu, nhất là ở vùng warning/recovery.
4. Kiểm tra message/routing/delivery trong phạm vi thực được thử.
5. Ghi dữ liệu mới làm lộ giới hạn nào so với tập lịch sử.

Nếu dùng một monitor candidate song song, quản lý vòng đời và nơi gửi của nó rõ ràng để tránh tạo thông báo trùng không có chủ sở hữu. Nếu tổ chức có chế độ thử khác phù hợp, đọc điều kiện thực; không mặc định mọi tài khoản đều có cùng tính năng.

Khoảng quan sát cần bao phủ tình huống có ý nghĩa với nguồn. Một workload thưa theo lịch không thể được kết luận đủ độ phủ chỉ sau một đoạn ngắn chưa có lần chạy. Ghi “chưa gặp ca” khác với “đã chứng minh ca đó hoạt động đúng”.

Nếu candidate làm tăng nhiễu hoặc bỏ sót theo mục tiêu, xử lý qua baseline/cách khôi phục đã chuẩn bị và ghi lại nguyên nhân. Không mở rộng thời gian chờ hay nâng mọi threshold chỉ để làm số thông báo giảm mà chưa đọc các ca tác động.

## 17. Tình huống thực hành: kiểm tra một cảnh báo đến muộn

Giả sử người học được giao đọc một monitor và một incident timeline có quyền phù hợp. Các thời điểm dưới đây chỉ là minh họa tự dựng:

```text
10:00 — tình huống cần phát hiện bắt đầu theo nhãn đã xác minh
10:03 — một phần metric có timestamp trước đó mới có sẵn
10:06 — monitor chuyển ALERT cho group checkout-a
10:07 — thông báo xuất hiện ở nơi nhận được phép kiểm tra
10:20 — tín hiệu monitor đủ điều kiện hồi phục
```

**Giữ câu hỏi rõ.** Nhóm muốn hiểu độ trễ chứ chưa quyết định rằng monitor sai. Ghi phiên bản query, window/delay, aggregation và missing data ở thời điểm đó.

**Xem ba lớp graph.** Chọn group checkout-a, xem source, evaluation và transition. Đừng dùng source graph của toàn service để so một evaluation theo host mà không thu hẹp phạm vi.

**Tái dựng một điểm.** Lấy evaluation ở 10:06, xác định cửa sổ đã lùi theo delay và các dữ liệu có thể đã tới. Kiểm tra arithmetic/rollup nếu giá trị không giống điểm source nhìn bằng mắt.

**Đo hai độ trễ.** Theo mốc minh họa, tới ALERT là 6 phút, tới nơi nhận là 7 phút. Cần thêm bằng chứng nếu muốn quy một phần cụ thể cho ingestion, evaluation hoặc delivery.

**Thử candidate trên lịch sử.** Nếu đề xuất giảm window/delay, preview trên cùng tập có cả đỉnh ngắn và dữ liệu đến trễ. Ghi lợi ích phát hiện sớm cùng nguy cơ tăng nhiễu/no-data; không chỉ xem lại một incident.

**Kết luận trong phạm vi.** Có thể xác định cấu hình đánh giá phù hợp nhưng phát hiện chậm so với mục tiêu, hoặc phát hiện đúng lúc nhưng delivery chậm. Hai kết luận dẫn tới hai phần việc khác nhau.

Không cần gây lại sự cố trên hệ thống thật để có bước phân tích ban đầu. Dùng lịch sử có nguồn gốc rõ và ghi phần runtime cần kiểm chứng riêng nếu được giao tiếp.

## 18. Bài thực hành từ lịch sử được phép truy cập

**Bước 1 — Chọn một monitor và mục tiêu.** Ghi loại monitor, người sở hữu, câu hỏi cần phát hiện và hành động khi alert. Dùng tài nguyên trong phạm vi được giao.

**Bước 2 — Giữ baseline.** Lưu tham chiếu cấu hình/query/options theo quy trình của dự án. Ghi lúc lấy cấu hình; không giả định nó đã giữ nguyên suốt lịch sử.

**Bước 3 — Chọn dữ liệu thật để đọc.** Lấy các đoạn bình thường, sự cố đã biết, đỉnh dự kiến, hồi phục và mất/trễ dữ liệu nếu có. Chỉ đọc thông tin được phép và không mở rộng thời gian/nguồn ngoài nhu cầu.

**Bước 4 — Gán nhãn độc lập.** Dùng incident/ticket/timeline hoặc bằng chứng phù hợp, ghi mốc/group và mức chắc chắn. Tách phần chưa thể xác minh.

**Bước 5 — Đối chiếu source/evaluation/transitions.** Tính lại ít nhất một điểm khó hiểu với window/filter/aggregation khớp. Ghi các khác biệt không tái dựng được, gồm backfill hoặc cấu hình cũ chưa đủ thông tin.

**Bước 6 — Preview candidate nếu cần.** Chỉ thay phần có mục đích, giữ candidate version và tập so sánh cố định. Đọc đúng/sai/bỏ sót theo episode, độ trễ và hồi phục.

**Bước 7 — Phân định thông báo.** Kiểm tra cấu hình và preview nội dung trước. Chỉ gửi thử khi phạm vi đã bao gồm người nhận/kênh đó; nếu không, ghi delivery chưa thử. Không tính thông báo thử vào các ca runtime.

**Bước 8 — Báo cáo kết luận và giới hạn.** Ghi đã đọc lịch sử nào, cấu hình nào được preview, có triển khai hay chưa và các ca còn thiếu. Không báo monitor “đã kiểm thử đầy đủ” khi chưa có dữ liệu cho một nhánh quan trọng.

Một kết quả đủ cụ thể có dạng: “Đã đọc 3 đoạn lịch sử được phép và đối chiếu 2 group của baseline X. Candidate Y giảm episode báo thừa trong các đoạn đó nhưng bỏ sót một nhãn chưa chắc chắn. Chưa triển khai hoặc gửi test notification; cần thêm dữ liệu giờ cao điểm.”

Các bước trên là hướng dẫn học tập. Trong quá trình soạn bài này chưa có dữ liệu tài khoản, lịch sử thật hoặc test delivery nào được truy cập/thực hiện.

## 19. Mẫu báo cáo kiểm thử để bàn giao

```text
Mục tiêu monitor / hành động cần hỗ trợ:
Người sở hữu:
Monitor ID / type:
Baseline và candidate version:
Query / scope / group keys:
Window / aggregation / delay / full-window:
Warning / critical / recovery / operator:
Missing-data và vòng đời group:

Phạm vi lịch sử, thời gian và múi giờ:
Nguồn nhãn tình huống và mức chắc chắn:
Quy ước episode / cách ghép alert với tình huống:
Dữ liệu hoặc cấu hình lịch sử chưa đủ:

Source/evaluation/transition đã đối chiếu:
Điểm evaluation đã tái dựng:
TP / FP / FN / ca chưa chắc:
Độ trễ tới trạng thái / tới thông báo:
Nhiễu, hồi phục và độ phủ group:
Kết quả so candidate trên cùng tập:

Message preview:
Test notification/delivery đã thử hay chưa:
Test events, downtime và can thiệp thủ công được loại/ghi riêng:
Trạng thái triển khai và quan sát runtime:
Giới hạn còn lại / việc tiếp theo:
Baseline và cách khôi phục:
```

Kiểm thử monitor cần nối định nghĩa, dữ liệu, evaluation, trạng thái và hành động của người nhận. Dùng lịch sử có nhãn độc lập để tìm điểm mạnh và phần bỏ sót, rồi kiểm chứng runtime/thông báo trong phạm vi phù hợp. Kết luận có giá trị nhất là kết luận nói rõ điều đã quan sát, cấu hình được xét và giới hạn bằng chứng còn lại.
