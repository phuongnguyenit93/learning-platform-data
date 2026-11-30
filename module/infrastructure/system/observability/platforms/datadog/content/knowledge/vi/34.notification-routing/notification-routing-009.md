# Đo chất lượng cảnh báo và xử lý monitor không còn hữu ích

Một hệ thống cảnh báo tốt giúp người phù hợp biết đúng vấn đề đủ sớm để hành động. Số monitor nhiều, số tin ít hoặc mọi trạng thái đều xanh chưa tự chứng minh điều đó. Cần đo tác dụng thực tế, hiểu những khoảng chưa quan sát được và duy trì vòng đời của từng monitor.

Bài học thuộc chương **Định tuyến thông báo**, hướng dẫn đo chất lượng cảnh báo Datadog và quyết định giữ, chỉnh, thay thế hoặc ngừng sử dụng monitor dựa trên bằng chứng. Các con số, service và hồ sơ minh họa đều tự dựng cho lab. Bài viết không tự đọc tài khoản, chạy API, mute, sửa/xóa monitor hay gửi thông báo thử.

## 1. Bắt đầu bằng mục tiêu vận hành

Trước khi tính tỷ lệ, viết một câu mô tả monitor bảo vệ điều gì và ai cần phản ứng. Ví dụ:

```text
Monitor checkout lab cần phát hiện episode độ trễ gây ảnh hưởng
đã được định nghĩa, để đội checkout lab bắt đầu điều tra
trong thời hạn mà bài thực hành đã thống nhất.
```

Mục tiêu cần cụ thể hơn “theo dõi latency”. Nó cho biết khi nào một cảnh báo là hữu ích, đối tượng nào thuộc scope và trễ bao lâu thì không còn đáp ứng nhu cầu.

Chất lượng có ít nhất bốn chiều:

| Chiều đánh giá | Câu hỏi chính |
|---|---|
| Phát hiện | Có bắt được các tình huống cần phát hiện, đủ sớm và đúng scope không? |
| Hữu ích | Người nhận có hiểu tác động và biết việc cần làm không? |
| Chuyển giao | Đúng đội/người có nhận và tiếp quản được công việc không? |
| Duy trì | Owner, nguồn dữ liệu, quyền và phụ thuộc còn phù hợp không? |

Một monitor có thể đúng về toán nhưng không còn phù hợp với quy trình xử lý hiện tại. Một monitor có thể ít xuất hiện vì hệ thống ổn định, vì tình huống hiếm hoặc vì nguồn dữ liệu đã hỏng. Những khả năng này cần được phân biệt trước khi quyết định ngừng dùng.

Không đặt mục tiêu “càng ít cảnh báo càng tốt”. Mục tiêu hợp lý hơn là giảm công việc không cần thiết trong khi giữ khả năng phát hiện tình huống quan trọng và đường tiếp nhận đủ tin cậy.

## 2. Chọn đơn vị đếm trước khi đo

Trong một sự cố có thể có nhiều monitor, nhiều group và nhiều lần thông báo. Nếu trộn các đơn vị, tỷ lệ chất lượng sẽ khó giải thích.

| Đơn vị | Ví dụ | Có thể dùng để đánh giá |
|---|---|---|
| Evaluation | Một lần query/window được đánh giá cho một group | Tính liên tục và hành vi logic |
| Transition | Một group chuyển OK → ALERT | Số lần chuyển trạng thái, flapping |
| Notification | Một lần thông báo được tạo/gửi theo cơ chế đang dùng | Tải thông báo, kiểm tra chuyển giao |
| Episode | Một chuỗi cảnh báo được nhóm theo quy ước của nhóm | Mức hữu ích, trùng lặp và công việc tiếp nhận |
| Incident | Tình huống cần xử lý được xác nhận độc lập | Khả năng phát hiện, bỏ sót và tác động |
| Page | Đối tượng giao việc trong công cụ trực | Tiếp nhận, escalation và đóng việc theo công cụ đó |

Ví dụ tự dựng: một incident làm ba group ALERT. Mỗi group có một notification ban đầu và hai lần nhắc lại. Có thể quan sát chín notification theo cách đếm này, nhưng không vì thế có chín incident hoặc chín lần phát hiện độc lập.

Khi báo cáo, ghi quy tắc gộp episode: cùng monitor/group, khoảng cách giữa các đợt, cách xử lý recovery ngắn và nhiều monitor cùng triệu chứng. Không có một quy ước thời gian gộp phù hợp mọi hệ thống.

Đồng thời phân biệt “notification được hệ thống ghi nhận” với “tin đã thấy ở đích” và “người trực đã nhận việc”. Ba bằng chứng này không thay thế nhau. Số đếm trên một giao diện cần được hiểu theo định nghĩa của chính trường đó.

## 3. Dùng một bộ chỉ số có mẫu số rõ

Có thể xây bảng đánh giá của nhóm, thay vì tìm một điểm tổng hợp duy nhất. Các công thức dưới đây là quy ước phân tích cho bài học, không khẳng định Datadog tự tính sẵn mọi chỉ số này.

| Chỉ số | Cách định nghĩa trong hồ sơ | Giới hạn cần ghi |
|---|---|---|
| Episode cần phản ứng | Số episode được xác nhận cần phản ứng / tổng episode đã rà | Phải nói rõ tiêu chí “cần phản ứng” |
| Precision | TP / (TP + FP) | Cần nhãn thực tế và cùng đơn vị cảnh báo |
| Recall | TP / (TP + FN) | Phải có nguồn xác nhận tình huống bỏ sót |
| Tải thông báo | Notification theo đội, service, thời gian hoặc ca trực | Cần tách nhắc lại, group và nhiều đích |
| Mức trùng lặp | Episode/notification trùng theo quy tắc đã định | Cảnh báo bổ sung hữu ích chưa chắc là trùng vô ích |
| Độ phủ dữ liệu | Khoảng/group có dữ liệu đủ dùng / khoảng/group kỳ vọng | Cần contract về nhịp phát dữ liệu |
| Khả năng tiếp nhận | Page/episode được tiếp nhận đúng yêu cầu / tập cần tiếp nhận | Không đồng nhất click hoặc auto-resolve với xử lý thực |

Ví dụ: trong 20 episode được rà của lab, 8 episode cần người trực phản ứng theo mục tiêu đã chốt. Tỷ lệ này là 8/20 = 40%. Nó chưa tự bằng precision: một episode có thể phản ánh điều kiện kỹ thuật thật nhưng quy trình chỉ cần ghi nhận, hoặc một phản ứng đúng đã ngăn tác động xảy ra.

Ví dụ khác, với nhãn TP/FP/FN được xác định theo cùng mục tiêu và quy tắc ghép, giả sử TP = 9, FP = 3, FN = 1. Precision = 9/12 = 75%; recall = 9/10 = 90%. Đây là tập số giả định khác, không cộng chung với 20 episode ở ví dụ trên.

Nếu chưa xác định được nhãn một số ca, báo riêng số ca đó và mẫu số dùng để tính. Tập chưa gắn nhãn có thể chứa cả FP và FN; loại nó khỏi phép tính không làm bất định biến mất. Nếu mẫu số bằng 0, ghi không xác định hoặc không có ca đủ điều kiện, không tự ghi 100%.

## 4. Đo thời gian bằng những mốc khác nhau

Các từ “phát hiện”, “nhận tin”, “acknowledge” và “khôi phục” cần mốc rõ. Nếu không, hai báo cáo cùng ghi MTTA hoặc MTTR có thể đang đo hai đoạn khác nhau.

Timeline lab tự dựng:

| Mốc | Thời gian | Ý nghĩa |
|---|---|---|
| T0 | 09:00:00 | Bắt đầu tình huống ảnh hưởng đã được xác nhận |
| T1 | 09:02:00 | Monitor tạo transition ALERT liên quan |
| T2 | 09:02:05 | Page được tạo |
| T3 | 09:02:20 | Notification được quan sát tại đích |
| T4 | 09:04:00 | Người trực acknowledge Page |
| T5 | 09:20:00 | Dịch vụ được xác nhận khôi phục theo tiêu chí bài thử |

Từ timeline này:

```text
Trễ phát hiện theo T0 → T1: 2 phút.
Từ ALERT tới quan sát tại đích theo T1 → T3: 20 giây.
Tới acknowledge tính từ lúc tạo Page T2 → T4: 1 phút 55 giây.
Từ lúc thấy tin tới acknowledge T3 → T4: 1 phút 40 giây.
Thời gian ảnh hưởng T0 → T5: 20 phút.
```

Hai giá trị liên quan acknowledge không mâu thuẫn; chúng có mốc bắt đầu khác nhau. Hồ sơ cần chọn định nghĩa và giữ nhất quán.

Nếu không biết T0, không suy ngược thời điểm bắt đầu incident từ ALERT rồi gọi trễ phát hiện bằng 0. Nếu chưa có acknowledge ở cuối giai đoạn, giữ ca đó trong nhóm chưa được tiếp nhận với thời gian chờ đã quan sát; đừng loại hết các ca chậm rồi tính trung bình chỉ từ ca nhanh.

Có thể xem trung vị, phần đuôi phân phối và các ca riêng lẻ nếu đủ dữ liệu, kèm số mẫu. Auto-resolve hoặc đóng Page theo policy không tự chứng minh người trực khắc phục dịch vụ. Đừng dùng các chỉ số này để xếp hạng cá nhân khi routing, severity, ca trực và độ khó của công việc chưa được đặt cùng context.

## 5. Giữ bằng chứng độc lập và thể hiện khoảng thiếu dữ liệu

Chỉ nhìn những cảnh báo đã gửi sẽ thấy TP/FP nhưng dễ bỏ qua FN. Cần đối chiếu incident, kết quả business, log/trace hoặc nguồn xác nhận phù hợp để biết tình huống cần phát hiện mà monitor không bắt được.

Với mỗi ca, tách:

- Nhãn thực tế theo mục tiêu và bằng chứng độc lập.
- Kết quả monitor/group ở thời điểm đó.
- Dữ liệu sẵn có khi evaluation diễn ra, gồm độ trễ nhập dữ liệu.
- Notification/recipient và bằng chứng chuyển giao.
- Cấu hình monitor, downtime và rule có hiệu lực lúc đó.

Một incident đã xác nhận, thuộc mục tiêu nhưng bị bỏ sót do telemetry mất vẫn là thất bại đầu cuối cần thể hiện. Có thể phân loại nguyên nhân là đường dữ liệu thay vì threshold; không xóa ca đó khỏi báo cáo chỉ để recall đẹp hơn.

Nếu đánh giá riêng logic trên tập cửa sổ có dữ liệu đủ dùng, nêu rõ đây là đánh giá có điều kiện, kèm độ phủ và các ca bị loại. Trạng thái OK giữ lại từ trước không chứng minh có phép đo khỏe mới; một đường hiển thị liền trên chart cũng chưa xác nhận các điểm nguồn liên tục.

Giai đoạn đánh giá cần có thời gian, múi giờ, service/environment và group. So sánh trước/sau còn cần thông tin về thay đổi traffic, kiến trúc, release hoặc quy trình trực; không mặc định hai tháng khác nhau là hai tập tương đương.

## 6. Dùng Monitor Quality để tìm ứng viên cần xem xét

Datadog **Monitor Quality** chỉ ra các dạng cấu hình cần rà như volume alert cao, mute lâu, thiếu recipient/delay, đích thông báo sai, composite thiếu constituent hoặc ALERT kéo dài. Truy cập từ khu vực quản lý monitor và lọc theo team/service/environment phù hợp. Xem [Monitor Quality](https://docs.datadoghq.com/monitors/quality/).

Đây là nguồn tạo danh sách ưu tiên. Một mục bị gắn vấn đề chưa tự là quyết định xóa; một monitor không xuất hiện trong danh sách cũng chưa được chứng minh có recall hoặc tác dụng vận hành tốt.

Ví dụ cách diễn giải của nhóm lab:

| Dấu hiệu cần rà | Câu hỏi tiếp theo |
|---|---|
| Volume cao | Có nhiều incident thật, nhiều group, renotify hay flapping? |
| Mute lâu | Bảo trì hợp lệ, phụ thuộc đo lường hay một khoảng hở bị quên? |
| Thiếu recipient | Có chủ đích chỉ dùng trạng thái làm đầu vào, hay routing đang thiếu? |
| ALERT kéo dài | Hệ thống còn lỗi thật, thiếu recovery, dữ liệu thưa hay logic không phù hợp? |
| Composite có vấn đề | Constituent và các group chung còn tồn tại, có ý nghĩa không? |

Danh sách cần được owner xác nhận bằng mục tiêu và dữ liệu. Không bật lại hàng loạt các monitor đang mute chỉ để xóa dấu hiệu chất lượng; cần biết việc đó có gọi người trực hoặc làm thay đổi tải thông báo hay không.

## 7. Kết hợp lịch sử monitor, notification và incident

Với loại monitor/giao diện hỗ trợ, status page cung cấp Evaluated Data, Source Data, Transitions và thông tin notification count. Các khả năng có giới hạn theo loại và phiên bản giao diện; xem [Monitor Status Graphs](https://docs.datadoghq.com/monitors/status/graphs/). Không giả định mọi loại monitor đều có cùng bộ đồ thị.

Event timeline giúp xem group, event type, timestamp cùng downtime/audit events theo giao diện được hỗ trợ; tham khảo [Status Events](https://docs.datadoghq.com/monitors/status/events/).

Để rà một episode, có thể đối chiếu bốn lớp:

| Lớp bằng chứng | Việc cần làm rõ |
|---|---|
| Dữ liệu nguồn | Tín hiệu nào đã có, thuộc scope nào, có gap hoặc tới muộn không? |
| Đánh giá/trạng thái | Logic/window tạo kết quả gì và có transition nào? |
| Thông báo/đích nhận | Recipient từ đâu, tin nào tới đích nào và có lỗi chuyển giao không? |
| Điều tra/incident | Người nhận làm gì, tình huống có cần hành động và kết quả ra sao? |

Một notification count cao chỉ giúp chọn nơi cần nhìn kỹ. Nếu mỗi host là một group và một incident lan rộng trên nhiều host, cần hiểu đó là nhiều triệu chứng trong cùng tình huống hay nhiều công việc độc lập.

Nếu dữ liệu chỉ còn ở mức tổng hợp, ghi giới hạn độ chi tiết. Nếu không còn cấu hình hiệu lực lúc incident xảy ra, phân tích hồi cứu có thể không tái hiện được đầy đủ hành vi. Không dùng query hiện tại làm bằng chứng chắc chắn về mọi lần evaluation cũ.

Khi lập hồ sơ, giữ tham chiếu monitor ID, group và incident/episode ID nhất quán. Chỉ lưu bằng chứng tối thiểu cần thiết trong phạm vi được phép, tránh chép toàn bộ log, payload hoặc thông tin người nhận cá nhân vào báo cáo rộng.

## 8. Dùng On-Call Analytics để đọc tải paging

Nếu organization dùng Datadog On-Call và có quyền truy cập phù hợp, **On-Call Analytics** có Page Review và Explorer. Có thể xem tải Page, MTTA/MTTR, escalation và Page auto-resolve chưa acknowledge; Explorer hỗ trợ đọc các event liên quan. Xem [On-Call Analytics](https://docs.datadoghq.com/incident_response/on-call/analytics/).

Các dữ kiện đó giúp trả lời “paging đang ảnh hưởng đội thế nào”, nhưng không tự gắn nhãn từng Page là đúng hay sai. Một Page auto-resolve nhanh có thể là nhiễu, điều kiện thoáng qua vẫn cần quan tâm hoặc tình huống được policy đóng; cần đọc bằng chứng trước khi kết luận.

Quy trình đọc hợp lý trong lab:

1. Chọn cùng đội, thời gian và múi giờ phù hợp với câu hỏi.
2. Xác định số Page và monitor/service đóng góp nhiều nhất.
3. Mở các Page đại diện để hiểu nguyên nhân, không chỉ nhìn thứ hạng.
4. Tách Page chưa acknowledge, auto-resolved, escalated và đã xử lý theo mục tiêu.
5. Đối chiếu incident thực, routing và config thay đổi trong giai đoạn đó.

Nếu dùng công cụ paging khác, lấy bằng chứng tương ứng theo khả năng và quyền của công cụ đó; không ghép số liệu từ hai hệ thống chỉ vì cùng gọi là MTTA. Chúng có thể khác mốc bắt đầu, cách gộp sự kiện và cách loại các đối tượng chưa hoàn tất.

Một phản hồi chậm có thể xuất phát từ sai đội, context khó hiểu, phương thức liên lạc, ca trực hoặc khối lượng incident đồng thời. Không mặc định mọi vấn đề tiếp nhận là do người trực thiếu phản ứng, cũng không mặc định sửa threshold sẽ giải quyết lỗi routing.

## 9. Gắn nhãn nguyên nhân trước khi chỉnh cấu hình

Chọn các episode đại diện cho vấn đề cần giải quyết, rồi phân loại nguyên nhân theo bằng chứng. Có thể dùng bảng tự dựng sau:

| Loại vấn đề | Dấu hiệu gợi ý | Hướng cần kiểm tra |
|---|---|---|
| Logic quá nhạy hoặc không đúng mục tiêu | Vượt điều kiện nhiều lần nhưng không có nhu cầu hành động đã thống nhất | Threshold, aggregation, window và tiêu chí phản ứng |
| Dữ liệu không ổn định | Gap, độ trễ nhập dữ liệu hoặc thay đổi nhịp phát | Contract, delay, missing data và nguồn thu thập |
| Context/routing yếu | Đúng triệu chứng nhưng tới sai đội hoặc thiếu scope | Tags, message, recipient rules và quyền điều tra |
| Trùng lặp | Nhiều monitor tạo cùng công việc | Mục tiêu khác nhau hay dư thừa thật; có thể hợp nhất không? |
| Quy trình tiếp nhận chưa rõ | Tin có tới nhưng không ai nhận trách nhiệm | Lịch, escalation, ownership và cách ghi nhận tiếp quản |
| Mục tiêu không còn tồn tại | Tài nguyên đã ngừng hoặc kiến trúc thay thế chức năng | Xác nhận owner và phạm vi hệ thống mới |

Không đổi nhiều tham số chỉ vì muốn biểu đồ bớt đỏ. Viết một giả thuyết cụ thể, ví dụ: “các FP trong tập đã rà chủ yếu do dữ liệu cloud đến trễ; cần kiểm tra delay phù hợp”. Sau đó xem thay đổi có làm mất các incident quan trọng hoặc tăng trễ phát hiện quá mức không.

ALERT kéo dài cũng cần bằng chứng. Nó có thể phản ánh lỗi thật chưa xử lý; việc trạng thái làm người trực mệt không tự chứng minh monitor không hữu ích. Ngược lại, một điều kiện luôn ALERT nhưng không còn dẫn tới hành động có thể cần đổi mục tiêu, chuyển thành thông tin chẩn đoán hoặc thay bằng tín hiệu phù hợp hơn.

Nhãn “không rõ” là hợp lệ trong bước thu thập. Nó cần hành động tìm thêm bằng chứng hoặc nêu giới hạn, không biến thành lý do tự động tăng threshold hay xóa tài nguyên.

## 10. So sánh trước/sau trên cùng mục tiêu

Giả sử tập lab có 15 incident cần phát hiện, cùng scope và thời hạn. Để đơn giản, mỗi incident bắt đúng chỉ ghép một episode TP. Hai phương án có kết quả tự dựng:

| Kết quả | A | B |
|---|---:|---:|
| TP | 12 | 11 |
| FP | 28 | 11 |
| FN | 3 | 4 |
| Tổng episode cảnh báo | 40 | 22 |
| Precision | 12/40 = 30% | 11/22 = 50% |
| Recall | 12/15 = 80% | 11/15 ≈ 73,3% |

B giảm 18 episode và precision tăng, nhưng bỏ thêm một incident. Nếu incident đó rất quan trọng, quyết định chọn B cần cân nhắc rõ thay vì chỉ báo “giảm cảnh báo 45%”.

Còn cần so độ trễ phát hiện, chất lượng context, độ phủ dữ liệu và tiếp nhận. Một thay đổi window có thể giảm FP nhưng báo chậm; một thay đổi routing có thể giúp acknowledge nhanh hơn mà không thay precision của logic monitor.

Để so sánh có ý nghĩa:

- Giữ cùng tiêu chí nhãn, đơn vị episode và quy tắc ghép incident.
- Ghi chính xác cấu hình A/B và những thành phần vừa đổi.
- Báo số đếm gốc, severity/phạm vi các ca đổi kết quả và dữ liệu chưa đủ.
- Nếu dùng giai đoạn khác nhau, ghi biến động traffic, deployment và số incident; tránh quy mọi thay đổi cho monitor.
- Khi có dữ liệu phù hợp, kiểm tra thêm ở giai đoạn chưa dùng để chọn tham số.

Không có một threshold precision/recall chuẩn cho mọi đội. Mục tiêu của bài đánh giá là giải thích trade-off và chọn hành động phù hợp với rủi ro, thời hạn phản ứng cùng khả năng quan sát đã thống nhất.

## 11. Chọn một quyết định cụ thể cho từng monitor

Sau khi rà, nên có quyết định và owner thực hiện, thay vì một danh sách “cần cải thiện” không kết thúc. Các nhãn sau là trạng thái công việc do nhóm tự quy ước, không phải status native của monitor Datadog.

| Quyết định | Khi phù hợp | Bằng chứng/việc cần làm tiếp |
|---|---|---|
| Giữ | Mục tiêu còn cần, monitor hữu ích | Ghi lý do, owner và điều kiện rà lại |
| Chỉnh | Còn cần mục tiêu nhưng logic/dữ liệu/context có vấn đề đã xác định | Giả thuyết nhỏ, cách so lại và cách khôi phục |
| Sửa routing | Phát hiện có ích nhưng chuyển giao sai hoặc không rõ | Đích đúng, trigger/recovery và người tiếp nhận |
| Hợp nhất | Nhiều monitor dư thừa về công việc và có thể dùng cấu hình chung | So scope, group, threshold, quyền và phụ thuộc |
| Thay thế | Mục tiêu còn cần nhưng cách đo cũ không phù hợp | Bằng chứng monitor/tín hiệu mới bao phủ mục tiêu |
| Ngừng sử dụng | Mục tiêu đã hết hoặc được thay thế đủ | Xác nhận owner, phụ thuộc, ảnh hưởng và kế hoạch thực hiện |
| Chưa đủ bằng chứng | Chưa biết tác dụng hoặc chưa xác định được phụ thuộc | Ai tìm dữ kiện nào, tới thời điểm xem lại nào |

Hợp nhất theo group có thể phù hợp khi các monitor thực sự dùng chung logic và nhu cầu vận hành. Chỉ khác title hoặc metric giống nhau không đủ: hai environment có thể cần threshold, ownership và chính sách thông báo khác nhau.

Một monitor không gửi trực tiếp cho người vẫn có thể cung cấp trạng thái cho composite hoặc SLO. Việc thiếu recipient cần xem theo mục tiêu, không mặc định mọi monitor đều phải paging riêng.

Ngừng sử dụng cũng không nhất thiết xóa ngay. Nhóm cần chọn cách chuyển đổi phù hợp với loại monitor, các phụ thuộc và cơ chế đang dùng. Ghi rõ đích cuối cùng của công việc để một biện pháp tạm thời không bị bỏ quên vô hạn.

## 12. Kiểm tra phụ thuộc trước khi loại bỏ

Một monitor có thể được tài nguyên khác sử dụng dù owner ít nhìn nó. Sơ đồ sau minh họa các quan hệ cần xem xét, không phải danh sách phụ thuộc tự động đã được tìm trong tài khoản:

```mermaid
flowchart LR
    A[Monitor A] --> C[Composite C]
    A --> S[SLO dựa trên monitor]
    A --> D[Dashboard hoặc runbook tham chiếu]
    P[Nguồn cấu hình tự động] --> A
```

Composite dùng kết quả của constituent và có chính sách notification riêng. Xóa composite không xóa constituent; nhiều composite có thể cùng dùng một monitor. Xem [Composite Monitor](https://docs.datadoghq.com/monitors/types/composite/). Vì vậy, một constituent không cần notification riêng chưa chắc là tài nguyên vô ích.

Composite tham chiếu constituent đã xóa có thể không đánh giá/notify; Datadog liệt kê đây là vấn đề trong [Monitor Quality](https://docs.datadoghq.com/monitors/quality/#composite-monitors-are-missing-constituents). Trước khi xóa một đầu vào, xác định cách thay thế hoặc xử lý composite phụ thuộc.

Monitor-based SLO dùng trạng thái monitor làm cơ sở tính chỉ báo theo cấu hình. Sửa threshold, scope hoặc loại bỏ nguồn có thể ảnh hưởng ý nghĩa phép đo SLO; xem [Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/). Đừng chỉ nhìn recipient để quyết định monitor đó có đang được sử dụng không.

Các tham chiếu vận hành khác cũng cần rà: dashboard, runbook, liên kết trong incident, workflow và nguồn cấu hình triển khai. Không khẳng định mọi tham chiếu dạng text hoặc công cụ bên ngoài đều được nền tảng tự tìm ra. Owner cần phối hợp với bên đang dùng chúng.

## 13. Phân biệt mute, resolve và ngừng sử dụng

Ba hành động dễ bị dùng thay cho nhau nhưng có mục đích khác nhau:

| Hành động | Cần hiểu điều gì | Không chứng minh điều gì |
|---|---|---|
| Mute/downtime | Làm im notification theo phạm vi và thời gian cấu hình | Mục tiêu monitor đã hết hoặc dữ liệu đã khỏe |
| Resolve trạng thái | Đưa trạng thái về OK theo cơ chế được hỗ trợ | Người trực đã nhận việc hoặc nguyên nhân đã được xử lý |
| Xóa/ngừng cấu hình | Thay vòng đời tài nguyên theo quyết định đã xác định | Phần bao phủ và phụ thuộc đã tự được chuyển giao |

Datadog downtime làm im cảnh báo/notification nhưng không ngăn state transitions; xem [Downtimes](https://docs.datadoghq.com/monitors/downtimes/). Vì vậy, có thể vẫn cần đọc lịch sử trạng thái trong khoảng mute để hiểu monitor đã đánh giá gì.

Resolve thủ công có thể chỉ làm monitor tạm OK rồi ALERT lại ở lần đánh giá tiếp theo nếu điều kiện vẫn còn. Nó không phải acknowledge; xem [Status Events — Resolve](https://docs.datadoghq.com/monitors/status/events/#resolve).

Mute monitor cũng không tự loại thời gian khỏi phép tính monitor-based SLO. Nếu cần điều chỉnh SLO theo một khoảng hợp lệ, xem cơ chế SLO status corrections phù hợp; đừng dùng mute làm cách “làm đẹp” số đo. Tham khảo [Monitor-based SLOs — Status calculation](https://docs.datadoghq.com/service_level_objectives/monitor/#status-calculation).

Nếu dùng biện pháp tạm thời trong quá trình rà, ghi mục đích, phạm vi, người theo dõi và mốc kết thúc. Một downtime vô hạn không tự trở thành hồ sơ retirement hoàn chỉnh. Khi thay cấu hình, kiểm tra tác động khi downtime hết hạn và xử lý các đối tượng paging/incident đang mở theo quy trình tương ứng.

## 14. Dùng kiểm tra phụ thuộc kỹ thuật trước quyết định xóa

Datadog có endpoint đọc để kiểm tra các monitor có thể bị xóa hay không:

```text
GET /api/v1/monitor/can_delete
Query parameter: monitor_ids
```

Endpoint cần quyền `monitors_read`, trả về nhóm ID có thể xóa và thông tin lỗi/tham chiếu tương ứng. Xem [Check if a monitor can be deleted](https://docs.datadoghq.com/api/latest/monitors/check-if-a-monitor-can-be-deleted/).

Đoạn trên mô tả khả năng API, không phải request đã được chạy. Khi dùng thật, chọn đúng site, credential được quản lý và ID thuộc phạm vi được phép. Bài học không cần thực hiện request để lập được kế hoạch retirement.

Kết quả kỹ thuật cần đọc đúng phạm vi:

- Có dependency/error: tìm tài nguyên đang dùng và thống nhất cách xử lý trước.
- ID được báo có thể xóa: đó là bằng chứng về kiểm tra kỹ thuật này, chưa chứng minh monitor không còn giá trị business hoặc không có tham chiếu bên ngoài.
- Không đủ quyền/lỗi truy vấn: ghi chưa kiểm chứng, không chuyển thành kết luận không có phụ thuộc.

Delete API có tham số `force` cho trường hợp monitor còn được tài nguyên khác tham chiếu; xem [Delete a monitor](https://docs.datadoghq.com/api/latest/monitors/delete-a-monitor/). Không dùng việc có tùy chọn đó để bỏ qua dependency hoặc ép một đợt dọn dẹp chạy hết. Cần giải quyết tác động đã biết, không chỉ làm request thành công.

Nếu có công cụ quản lý cấu hình, kiểm tra cả cấu hình mong muốn trong nguồn chuẩn. Xóa qua UI nhưng vẫn giữ định nghĩa ở pipeline có thể khiến tài nguyên xuất hiện trở lại tùy cách triển khai. Ngược lại, chỉ xóa file nguồn chưa chứng minh tài nguyên trên Datadog đã được xử lý.

## 15. Kế hoạch ngừng sử dụng có thể kiểm chứng

Khi bằng chứng cho thấy monitor không còn phục vụ mục tiêu, cần một kế hoạch rõ thay vì chỉ một nút Delete.

### Chốt quyết định và phạm vi

Ghi monitor ID, organization/site, owner và lý do. Các lý do cụ thể như service đã ngừng với xác nhận của bên sở hữu, hoặc mục tiêu đã được monitor khác bao phủ và kiểm chứng, dễ đánh giá hơn “monitor cũ”.

Nếu monitor còn bảo vệ một tình huống hiếm quan trọng, ghi khoảng quan sát chưa có sự kiện chỉ là một phần bằng chứng. Không coi 30 hay 90 ngày im lặng là quy tắc tự động ngừng dùng.

### Chuyển giao mục tiêu còn cần

Nếu thay thế, nêu tín hiệu/monitor mới, scope/group, người nhận và cách kiểm tra. Đảm bảo các incident quan trọng đã biết không bị mất bao phủ chỉ vì monitor mới có ít notification hơn.

Có thể cần một khoảng quan sát song song trong môi trường phù hợp. Ghi chính xác bên nào paging, bên nào chỉ theo dõi, để thử nghiệm không làm người trực bị gọi hai lần mà không rõ trách nhiệm. Không mặc định có một chế độ shadow chung áp dụng tự động cho mọi monitor.

### Xử lý phụ thuộc và trạng thái đang mở

Đối chiếu composite, monitor-based SLO, tài nguyên tham chiếu, nguồn cấu hình và các đối tượng paging/incident liên quan. Thống nhất việc thay nguồn hoặc đóng công việc phù hợp trước khi bỏ tài nguyên.

Ghi lại trạng thái và cấu hình cần cho việc khôi phục theo cơ chế quản lý của nhóm, không chứa secret. Định nghĩa được lưu không tự bảo đảm có thể tạo lại cùng ID, toàn bộ lịch sử hoặc các liên kết cũ bằng một thao tác mới.

### Thực hiện và kiểm tra sau thay đổi

Chỉ thực hiện thao tác vòng đời nằm trong phạm vi được giao và bằng danh tính có quyền phù hợp. Sau khi thực hiện, kiểm tra tài nguyên đã ở trạng thái dự kiến, nguồn cấu hình không khôi phục ngoài ý muốn và phần bao phủ cần giữ vẫn hoạt động.

Kế hoạch cần có người theo dõi sau thay đổi và điều kiện xem lại. Nếu phát hiện ca bị bỏ sót hoặc dependency chưa chuyển xong, biết ai sẽ khôi phục/thay thế và bằng phương án nào. Không chờ tới lúc cần monitor mới tìm lại mục tiêu ban đầu của nó.

## 16. Hiểu giới hạn khôi phục

Datadog giữ monitor đã xóa trong 7 ngày trước khi xóa vĩnh viễn; có thể khôi phục qua **Monitors → Settings → Deleted Monitors** theo khả năng và quyền tài khoản. Tuy nhiên, deleted Synthetic monitors không thể khôi phục theo cơ chế này. Xem [Monitor Settings — Deleted monitors](https://docs.datadoghq.com/monitors/settings/#deleted-monitors).

Giới hạn này ảnh hưởng kế hoạch retirement:

| Tình huống | Điều cần chuẩn bị |
|---|---|
| Monitor đủ điều kiện restore trong thời hạn | Người có quyền, mốc thời gian và cách kiểm chứng lại sau restore |
| Đã ngoài thời hạn | Phương án tạo lại/thay thế từ cấu hình được quản lý và xử lý tham chiếu |
| Synthetic monitor đã xóa | Không dựa vào Deleted Monitors để quay lại |
| Có cấu hình tự động | Cách phối hợp tài nguyên thực, nguồn chuẩn và định danh liên quan |

Không dùng cửa sổ restore để biện minh cho xóa thiếu kiểm tra. Một lần xóa nhầm vẫn có thể làm mất bao phủ đúng lúc có incident, phá tham chiếu hoặc gây việc bàn giao phát sinh.

Sau restore hoặc tái tạo, vẫn cần xác minh scope, owner, quyền, notification và các dependency. Việc nhìn thấy lại tên monitor chưa đủ chứng minh toàn bộ quy trình vận hành đã trở về trạng thái mong muốn.

## 17. Tình huống lab: cùng ít cảnh báo, quyết định khác nhau

Giả sử đội lab rà bốn monitor, với dữ kiện ban đầu như sau. Đây là hồ sơ giả định để tập lập luận, chưa phải kết quả tài khoản thật.

| Monitor | Dữ kiện ban đầu | Quyết định cần xem xét |
|---|---|---|
| A: lỗi khôi phục dữ liệu dự phòng | Không ALERT trong giai đoạn rà; mục tiêu khôi phục vẫn quan trọng | Giữ và xác minh nguồn/coverage; im lặng chưa đủ để xóa |
| B: độ trễ checkout cũ | Nhiều episode không cần phản ứng; cách đo mới có tiềm năng phù hợp hơn | Chỉnh hoặc thay thế sau khi so các incident cần bắt |
| C: trạng thái nguồn cho composite | Không có recipient trực tiếp; composite còn dùng | Giữ đầu vào hoặc chuyển dependency trước khi loại bỏ |
| D: host lab đã ngừng | Owner xác nhận host hết vòng đời; cần rà tham chiếu còn lại | Ứng viên retirement sau khi đủ bằng chứng và kế hoạch |

Với A, cần biết metric có còn phát đúng contract hay không. Một cơ chế bảo vệ tình huống hiếm có thể rất hữu ích dù không tạo công việc trong giai đoạn ngắn.

Với B, cần xem FP, FN, trễ phát hiện và tiếp nhận. Nếu cách đo mới loại nhiều episode nhưng cũng bỏ một incident nghiêm trọng, chưa thể kết luận tốt hơn từ volume.

Với C, số người nhận trực tiếp bằng 0 không đồng nghĩa bằng 0 tác dụng. Có thể nó được thiết kế chỉ cung cấp trạng thái cho một logic kết hợp; cần kiểm tra mục tiêu và cấu hình thực.

Với D, quyết định có cơ sở hơn khi có xác nhận vòng đời hệ thống, kiểm tra kỹ thuật và các bên dùng đã chuyển xong. Nếu sau đó pipeline tự tái tạo monitor, công việc retirement vẫn chưa hoàn tất theo mục tiêu.

Một bảng rà tốt dẫn tới hành động khác nhau cho các nguyên nhân khác nhau. Dọn danh mục không phải xóa mọi tài nguyên có cùng một dấu hiệu bề mặt.

## 18. Bài thực hành: đánh giá và đề xuất xử lý một monitor

Bài tập có thể làm bằng dữ liệu giả định hoặc lịch sử được phép đọc. Chỉ lập đề xuất nếu phạm vi chưa bao gồm sửa/mute/xóa; không cần tạo incident hoặc gọi người trực để có số liệu.

### Bước 1: lập hồ sơ mục tiêu

Chọn đúng một monitor hoặc một mô tả lab. Ghi ID tham chiếu nếu có, site, service/environment, owner, mục tiêu, thời hạn phản ứng và nguồn dữ liệu. Nêu rõ phụ thuộc đã biết.

### Bước 2: định nghĩa tập đánh giá

Chọn giai đoạn và múi giờ. Viết đơn vị đếm, quy tắc episode, nhãn cần hành động và nguồn đối chiếu độc lập. Ghi dữ liệu thiếu hoặc chưa xác minh, thay vì tự bổ sung incident giả vào tập lịch sử thật.

Nếu monitor liên quan tình huống hiếm, nêu giai đoạn quan sát có đủ đại diện không. Dữ liệu ít là giới hạn của kết luận, không phải lỗi cần che bằng một tỷ lệ đẹp.

### Bước 3: rà một tập episode có thể giải thích

Với mỗi episode, ghi ít nhất:

```text
Monitor/group và thời gian:
Triệu chứng được xác nhận độc lập:
Có thuộc mục tiêu và cần hành động không:
Kết quả evaluation/trạng thái quan sát được:
Recipient/đích và bằng chứng chuyển giao:
Người tiếp nhận và hành động/kết quả, nếu có:
Khoảng dữ liệu thiếu hoặc cấu hình chưa biết:
Nhãn phân tích và nguyên nhân cần xác minh:
```

Tách các incident thuộc mục tiêu nhưng không có episode monitor tương ứng để tìm FN. Nếu chỉ rà được episode đã gửi, ghi chưa đánh giá đầy đủ recall.

### Bước 4: tính chỉ số và chọn giả thuyết

Tính những chỉ số có mẫu số hợp lệ từ dữ kiện đã có. Kèm số mẫu, các ca chưa có nhãn, thời gian chờ chưa kết thúc và phạm vi chưa quan sát được.

Chọn một hành động: giữ, chỉnh logic, sửa routing, hợp nhất, thay thế hoặc retirement. Viết lý do cùng ca cụ thể hỗ trợ, không chỉ dùng tổng notification.

### Bước 5: kiểm tra tác động và điều kiện chấp nhận

Nếu chỉnh/thay, so các ca cần phát hiện, độ trễ, tải công việc và độ phủ. Nếu retirement, lập dependency map, xác nhận mục tiêu đã hết/được thay và cách xử lý các đối tượng đang mở.

Tiêu chí của lab có thể yêu cầu không mất các ca quan trọng đã biết, đáp ứng thời hạn phản ứng đã chốt và giải thích được các ca đổi nhãn. Các tiêu chí này do bài thử thống nhất, không phải một bảo đảm mọi incident tương lai đều được bắt.

### Bước 6: ghi mức hoàn tất thực tế

Phân biệt “đã đề xuất”, “đã thay cấu hình”, “đã kiểm tra logic”, “đã chứng minh delivery” và “đã theo dõi sau thay đổi”. Chỉ đánh dấu phần có bằng chứng tương ứng.

Đầu ra là hồ sơ quyết định có thể được owner xem xét và thực hiện trong phạm vi được giao. Không có yêu cầu phải xóa được một monitor mới coi bài tập thành công; kết luận giữ một monitor quan trọng cũng là kết quả hợp lệ khi có lý do.

## 19. Mẫu hồ sơ rà chất lượng và vòng đời

Dùng mẫu sau để bàn giao kết quả:

```text
Monitor ID / site / owner:
Mục tiêu cần phát hiện và thời hạn:
Service / environment / group / contract dữ liệu:
Giai đoạn, múi giờ và đơn vị đánh giá:
Nguồn nhãn độc lập; quy tắc episode/ghép incident:
Số notification, episode và incident theo định nghĩa:
TP / FP / FN; các ca chưa chắc và mẫu số tỷ lệ:
Mức cần phản ứng; trễ phát hiện; mốc acknowledge/khôi phục:
Độ phủ, gap và kết quả đánh giá có điều kiện nếu có:
Lỗi routing, context, tiếp nhận và các ca đại diện:
Cấu hình trước/sau; thay đổi hệ thống có thể ảnh hưởng so sánh:
Composite / SLO / dashboard / runbook / tự động hóa liên quan:
Quyết định và bằng chứng: giữ, chỉnh, sửa route, hợp nhất, thay, ngừng:
Hành động, người phụ trách và điều kiện xem lại:
Phạm vi đã thực hiện; phần chưa kiểm chứng:
Kế hoạch chuyển giao, khôi phục và kiểm tra sau thay đổi:
```

Không cần đưa secret hoặc toàn bộ telemetry vào hồ sơ. Giữ tham chiếu và bằng chứng đủ để người khác đánh giá kết luận theo quyền được cấp.

Chất lượng cảnh báo là khả năng phát hiện đúng việc cần biết và giúp người phù hợp hành động. Đo cả những lần hữu ích, những lần gây tải và những ca bỏ sót, rồi quản lý vòng đời monitor cùng các phụ thuộc, giúp danh mục Datadog gọn hơn mà vẫn giữ được phần quan sát hệ thống cần thiết.
