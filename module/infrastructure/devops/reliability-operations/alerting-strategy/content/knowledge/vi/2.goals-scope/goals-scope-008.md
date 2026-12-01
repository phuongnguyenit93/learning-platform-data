# Đánh giá rủi ro bỏ sót so với chi phí báo động giả

Một quy tắc cảnh báo luôn phải cân bằng hai rủi ro. Nếu quy tắc quá khó kích hoạt, dịch vụ có thể suy giảm mà đội trực không biết kịp thời. Nếu quy tắc quá nhạy, đội trực liên tục nhận thông báo không cần hành động và dần mất tập trung vào những tín hiệu quan trọng. Thiết kế tốt không phải là tạo thật nhiều cảnh báo hoặc loại bỏ mọi cảnh báo sai; đó là giảm tổng thiệt hại do phát hiện muộn và do làm gián đoạn người vận hành.

Trong phạm vi **DEVOPS_ALERTING_STRATEGY**, việc đánh giá này phải gắn với sức khỏe dịch vụ, SLO và ảnh hưởng tới người dùng. Một lỗi làm khách hàng không thể thanh toán có chi phí bỏ sót rất lớn. Một dao động CPU ngắn trên máy chủ dự phòng có thể có chi phí bỏ sót thấp nếu chưa ảnh hưởng đến khả năng phục vụ. Ngược lại, một cảnh báo giả đánh thức kỹ sư lúc nửa đêm cũng có chi phí thực tế, ngay cả khi hệ thống không bị gián đoạn.

## 1. Hai loại sai lầm cần cân bằng

### Bỏ sót (false negative)

Bỏ sót xảy ra khi một tình huống thực sự cần được phát hiện hoặc xử lý nhưng hệ thống cảnh báo không báo. Điều này có thể xảy ra vì:

- Ngưỡng đặt quá cao hoặc điều kiện yêu cầu duy trì quá lâu.
- Chỉ theo dõi tài nguyên hạ tầng mà không theo dõi kết quả người dùng quan tâm.
- Metric không được thu thập, dữ liệu bị trễ hoặc truy vấn có lỗi.
- Quy tắc chỉ bao phủ một vùng, endpoint hoặc nhóm người dùng.
- Grouping, inhibition hoặc routing vô tình che mất tín hiệu độc lập.
- Cảnh báo có phát sinh nhưng gửi sai đội, kênh nhận bị lỗi hoặc không có người xác nhận.

Bỏ sót không chỉ là trường hợp hoàn toàn không có alert. Một cảnh báo tới sau khi ngân sách lỗi đã bị tiêu thụ phần lớn, hoặc được gửi tới một đội không thể xử lý, cũng có thể tạo ra kết quả tương tự: tổ chức không phản ứng đủ sớm.

Hậu quả có thể gồm thời gian gián đoạn dài hơn, nhiều giao dịch thất bại, mất dữ liệu, vi phạm cam kết SLO, tăng chi phí khôi phục và giảm niềm tin của khách hàng. Mức thiệt hại phụ thuộc vào phạm vi ảnh hưởng, thời gian kéo dài, khả năng khôi phục và cơ hội phát hiện bằng nguồn khác.

### Báo động giả (false positive)

Báo động giả xảy ra khi quy tắc phát cảnh báo trong khi tình huống được định nghĩa là cần hành động thực tế không tồn tại. Ví dụ, một ngưỡng CPU kích hoạt liên tục do tác vụ nền bình thường, nhưng dịch vụ vẫn đáp ứng SLO và không có việc nào đội trực cần làm.

Một cảnh báo có thể phản ánh một bất thường có thật nhưng vẫn không hữu ích để đánh thức người trực. Chẳng hạn, CPU tăng cao là hiện tượng thật, song nếu không gây suy giảm dịch vụ và không đòi hỏi hành động khẩn cấp thì cảnh báo paging có thể được phân loại sai mức độ. Vì vậy, khi đánh giá chất lượng cần xác định rõ mục tiêu của quy tắc: phát hiện bất thường, yêu cầu điều tra hay đánh thức đội trực.

Chi phí của báo động giả gồm thời gian đọc và xác minh, gián đoạn công việc, mất ngủ, chuyển cấp không cần thiết, chi phí cơ hội và sự mệt mỏi vì cảnh báo. Khi tình trạng lặp lại, người trực có thể chậm phản hồi hoặc bỏ qua cả những cảnh báo đúng. Đây là alert fatigue và có thể làm tăng rủi ro bỏ sót trong tương lai.

### Bốn kết quả khi đánh giá một quy tắc

| Tình trạng thực tế | Quy tắc không phát cảnh báo | Quy tắc phát cảnh báo |
|---|---|---|
| Có tình huống cần hành động | Bỏ sót (false negative) | Phát hiện đúng (true positive) |
| Không có tình huống cần hành động | Không báo đúng (true negative) | Báo động giả (false positive) |

Phân loại này chỉ có ý nghĩa khi “tình huống cần hành động” được định nghĩa rõ. Nếu không có tiêu chí đánh giá độc lập, nhóm vận hành dễ gắn nhãn mọi cảnh báo đã phục hồi là báo giả hoặc xem mọi sự kiện bất thường là sự cố.

## 2. Đo lường chất lượng phát hiện

Không nên chỉ nhìn số lượng cảnh báo. Cần biết trong các tình huống thật sự cần hành động, quy tắc phát hiện được bao nhiêu; và trong các khoảng thời gian bình thường, quy tắc làm phiền đội trực thường xuyên đến đâu.

Các chỉ số thường dùng:

- **Recall (độ bao phủ phát hiện):** tỷ lệ tình huống cần hành động mà quy tắc đã phát hiện. Công thức: TP / (TP + FN). Recall thấp nghĩa là có nhiều tình huống bị bỏ sót.
- **False positive rate (tỷ lệ báo giả):** tỷ lệ trường hợp bình thường bị quy tắc báo động. Công thức: FP / (FP + TN). Chỉ số này cho biết quy tắc thường báo nhầm đến mức nào trong các trường hợp không cần hành động.
- **Precision (độ chính xác của cảnh báo):** tỷ lệ cảnh báo thực sự tương ứng với tình huống cần hành động. Công thức: TP / (TP + FP). Precision thấp nghĩa là người nhận phải xác minh nhiều cảnh báo không dẫn tới hành động.
- **False discovery rate:** tỷ lệ cảnh báo là báo giả, bằng FP / (TP + FP), tức 1 trừ precision khi cùng một tập đánh giá.

Trong các công thức trên, TP là phát hiện đúng, FN là bỏ sót, FP là báo động giả và TN là không báo đúng. Cần ghi rõ đơn vị đánh giá: một lần đánh giá điều kiện, một đợt cảnh báo đã gộp hay một sự cố. Đếm mỗi chu kỳ metric như một trường hợp độc lập có thể phóng đại số lượng khi cùng một sự cố kéo dài qua nhiều chu kỳ.

### Vì sao accuracy có thể gây hiểu nhầm

Accuracy là tỷ lệ tổng số dự đoán đúng trên toàn bộ trường hợp. Với sự cố hiếm, số trường hợp bình thường thường lớn hơn rất nhiều số trường hợp có sự cố. Một quy tắc luôn im lặng có thể đạt accuracy rất cao trong dữ liệu lịch sử nhưng lại không phát hiện bất kỳ sự cố nào. Do đó, accuracy không nên là chỉ số duy nhất để đánh giá cảnh báo.

Hãy xét một ví dụ minh họa với 10.000 trường hợp đánh giá độc lập. Có 100 trường hợp thật sự cần hành động và 9.900 trường hợp bình thường. Quy tắc phát hiện được 90 trong 100 trường hợp (recall 90%) và có tỷ lệ báo giả 1%:

| Kết quả | Số trường hợp |
|---|---:|
| Phát hiện đúng (TP) | 90 |
| Bỏ sót (FN) | 10 |
| Báo động giả (FP) | 99 |
| Không báo đúng (TN) | 9.801 |

Precision khi đó là 90 / (90 + 99), xấp xỉ 47,6%. Nghĩa là dù tỷ lệ báo giả trên các trường hợp bình thường chỉ 1%, số cảnh báo giả vẫn gần bằng số cảnh báo đúng vì tình huống cần hành động vốn hiếm. Đây là ảnh hưởng của base rate (tỷ lệ xuất hiện ban đầu). Ví dụ này giả định các trường hợp độc lập và nhãn thực tế đã được xác định đáng tin cậy; dữ liệu cảnh báo kéo dài trong thực tế thường có tương quan và cần được gom theo đợt.

## 3. Đánh giá chi phí theo tác động vận hành

Hai sai lầm không có chi phí ngang nhau. Bỏ sót một sự cố thanh toán diện rộng có thể gây thiệt hại lớn hơn nhiều so với một lần đánh thức nhầm kỹ sư. Nhưng nếu một cảnh báo CPU ít quan trọng đánh thức đội trực hàng chục lần mỗi tuần, chi phí báo giả tích lũy có thể lớn hơn lợi ích của việc phát hiện sớm.

Một cách tư duy hữu ích là ước tính tổn thất kỳ vọng:

\[
\text{Tổn thất kỳ vọng}
= P(\text{bỏ sót}) \times C_{\text{bỏ sót}}
+ P(\text{báo giả}) \times C_{\text{báo giả}}
\]

Đây là mô hình khái niệm để so sánh phương án, không phải công thức dự báo chính xác. Chi phí bỏ sót có thể gồm số người dùng bị ảnh hưởng, giao dịch thất bại, thời gian vi phạm SLO, dữ liệu bị mất và chi phí khôi phục. Chi phí báo giả có thể gồm thời gian xác minh, số lần paging, thời gian bị gián đoạn, chuyển cấp và tác động tích lũy tới khả năng chú ý của đội trực.

Khi đánh giá, cần xét ít nhất các yếu tố sau:

1. **Mức độ nghiêm trọng:** lỗi có làm ngừng chức năng cốt lõi, gây mất dữ liệu hoặc rủi ro bảo mật không?
2. **Phạm vi ảnh hưởng:** một người dùng, một tenant, một vùng hay toàn bộ khách hàng?
3. **Thời gian và tốc độ suy giảm:** tác động tăng nhanh hay tích lũy chậm; đội còn bao nhiêu thời gian để can thiệp?
4. **SLO và ngân sách lỗi:** tín hiệu có đe dọa mục tiêu độ sẵn sàng, độ trễ hoặc tính chính xác không; tốc độ tiêu thụ ngân sách lỗi đang ở mức nào?
5. **Khả năng khắc phục:** hành động sớm có giảm đáng kể thiệt hại không, và runbook có chỉ rõ hành động không?
6. **Chi phí phản ứng:** cảnh báo cần paging ngay, tạo ticket trong giờ làm việc hay chỉ đưa lên dashboard?

Không cần ép mọi chi phí thành một con số tiền. Có thể dùng thang mức độ thấp, trung bình, cao, rất cao, miễn là tiêu chí nhất quán và đội vận hành hiểu cách phân loại.

## 4. Chọn mức cảnh báo theo rủi ro

Một ngưỡng phù hợp cho dashboard không nhất thiết phù hợp cho paging. Hãy gắn mức phản ứng với tác động và thời gian cho phép để xử lý:

| Mức phản ứng | Khi nào phù hợp | Cách chuyển tới người xử lý |
|---|---|---|
| Theo dõi (informational) | Biến động có ích để quan sát, chưa cần hành động tức thời | Dashboard hoặc bản tin tổng hợp |
| Điều tra (ticket / warning) | Có dấu hiệu bất thường cần xem xét nhưng tác động thấp hoặc có thời gian xử lý | Ticket, chat của đội hoặc hàng đợi công việc |
| Cảnh báo trực (page) | Có tác động đáng kể hoặc nguy cơ sớm vượt SLO, cần người trực phản ứng trong thời gian ngắn | Paging tới lịch trực của đội sở hữu, kèm runbook |
| Ứng phó nghiêm trọng | Tác động rộng, chức năng cốt lõi ngừng hoạt động hoặc cần phối hợp nhiều đội | Quy trình incident, người điều phối và cơ chế cập nhật liên lạc |

Tên mức và thời hạn phản ứng phải theo quy ước của tổ chức. Điều cốt yếu là không dùng một kênh khẩn cấp cho mọi bất thường. Nếu mọi cảnh báo đều đánh thức người trực, kênh paging sẽ nhanh chóng mất ý nghĩa.

## 5. Ngưỡng cảnh báo tạo ra sự đánh đổi

Với một tín hiệu liên tục như tỷ lệ lỗi, giảm ngưỡng kích hoạt thường làm tăng độ nhạy: nhiều tình huống suy giảm được phát hiện hơn, nhưng dao động bình thường cũng dễ tạo cảnh báo. Tăng ngưỡng thường giảm báo giả nhưng có thể khiến hệ thống chỉ báo khi thiệt hại đã lớn.

Không có một ngưỡng đúng cho mọi dịch vụ. Cần chọn ngưỡng dựa trên:

- Mức nền và độ biến động bình thường của dịch vụ.
- Mục tiêu SLO, ngân sách lỗi và tốc độ tiêu thụ ngân sách lỗi có thể chấp nhận.
- Lưu lượng tối thiểu để tỷ lệ lỗi có ý nghĩa thống kê.
- Độ trễ giữa lúc tín hiệu đổi trạng thái và lúc người trực có thể hành động.
- Chi phí bỏ sót so với chi phí làm gián đoạn người nhận.

### Ví dụ: tỷ lệ lỗi của checkout

Giả sử checkout có SLO về tỷ lệ yêu cầu thành công. Trong giờ cao điểm, tỷ lệ 5xx tăng nhẹ trong 30 giây rồi tự hồi phục. Một quy tắc kích hoạt ngay khi tỷ lệ lỗi vượt 1% có thể tạo nhiều cảnh báo do dao động ngắn. Nhưng nếu chỉ báo khi tỷ lệ lỗi vượt 10%, nhiều khách hàng có thể đã không thanh toán được trước khi đội trực nhận tin.

Một phương án tốt hơn có thể kết hợp ngưỡng, cửa sổ thời gian, lưu lượng tối thiểu và mức tiêu thụ ngân sách lỗi. Ví dụ: tạo cảnh báo paging khi burn rate cao trong cửa sổ ngắn và dài cùng xác nhận xu hướng; tạo ticket khi suy giảm nhẹ nhưng kéo dài. Các con số cụ thể phải được hiệu chỉnh theo SLO, đặc điểm lưu lượng và thời gian khắc phục của checkout.

### Các cơ chế giảm báo giả mà vẫn giữ khả năng phát hiện

- **Thời gian duy trì (for / pending):** yêu cầu điều kiện tồn tại đủ lâu trước khi firing. Cách này lọc dao động ngắn, nhưng thời gian chờ quá dài làm tăng độ trễ phát hiện.
- **Cửa sổ ngắn và dài:** cửa sổ ngắn nhận ra suy giảm nhanh; cửa sổ dài xác nhận xu hướng và giảm phản ứng với nhiễu. Kết hợp hai cửa sổ giúp cân bằng tốc độ và độ tin cậy.
- **Ngưỡng lưu lượng tối thiểu:** tránh kết luận từ vài yêu cầu. Khi lưu lượng thấp, có thể dùng synthetic check hoặc tín hiệu sức khỏe khác.
- **Hysteresis (ngưỡng bật/tắt khác nhau):** dùng một ngưỡng để kích hoạt và một ngưỡng thấp hơn để phục hồi, tránh trạng thái bật tắt liên tục quanh ranh giới.
- **Đối chiếu nhiều tín hiệu:** kết hợp tỷ lệ lỗi với độ trễ, tỷ lệ giao dịch thành công hoặc tín hiệu phụ thuộc. Cần tránh tạo điều kiện quá phức tạp khiến lỗi đơn lẻ nghiêm trọng bị che khuất.
- **Đường cơ sở theo mùa vụ:** so sánh với mẫu hình theo giờ hoặc ngày khi tải thay đổi có quy luật, nhưng cần có giới hạn tuyệt đối để không bình thường hóa một mức suy giảm kéo dài.

Mỗi cơ chế đều có mặt trái. Ví dụ, yêu cầu cả hai tín hiệu cùng lỗi có thể giảm báo giả nhưng bỏ sót khi một tín hiệu chưa được thu thập. Hãy kiểm tra lại các tình huống lỗi đơn lẻ và mất dữ liệu trước khi triển khai.

## 6. Đặt SLO và ảnh hưởng người dùng làm điểm tựa

SLO giúp trả lời câu hỏi “dịch vụ đang tệ đến mức nào so với cam kết?” thay vì chỉ “máy chủ đang dùng bao nhiêu CPU?”. Với dịch vụ có SLO, cảnh báo burn rate cho biết ngân sách lỗi đang bị tiêu thụ nhanh hơn mức cho phép bao nhiêu lần.

Một chiến lược thường dùng là phân biệt:

- **Suy giảm nhanh:** burn rate cao trong cửa sổ ngắn có thể yêu cầu paging vì ngân sách lỗi đang mất nhanh và cơ hội giảm thiệt hại ngắn.
- **Suy giảm kéo dài:** burn rate vừa phải nhưng tồn tại lâu có thể yêu cầu ticket hoặc paging tùy tốc độ tích lũy và thời gian còn lại của kỳ SLO.
- **Bất thường chưa có tác động rõ:** theo dõi hoặc điều tra để hiểu nguyên nhân, nhưng không nhất thiết đánh thức người trực.

Không phải mọi dịch vụ đều có đủ dữ liệu để tính burn rate đáng tin cậy. Khi chưa có SLO hoặc SLI phù hợp, có thể bắt đầu từ các chỉ số phản ánh tác vụ người dùng như tỷ lệ đăng nhập thành công, tỷ lệ thanh toán hoàn tất, tỷ lệ tải trang thành công và độ trễ ở phân vị cao. Cần công khai giới hạn dữ liệu thay vì coi một chỉ số hạ tầng là đại diện đầy đủ cho trải nghiệm.

## 7. Grouping, inhibition và routing tác động tới rủi ro như thế nào?

Giảm nhiễu ở tầng thông báo giúp người trực tập trung, nhưng cấu hình sai có thể làm tăng rủi ro bỏ sót.

- **Grouping** gộp nhiều cảnh báo liên quan thành một thông báo hoặc một nhóm. Điều này giảm số lần bị làm phiền khi một nguyên nhân tạo ra nhiều alert instance. Nhóm phải giữ được thông tin về các thành phần và vùng bị ảnh hưởng để người trực không đánh giá thấp phạm vi.
- **Deduplication** loại bỏ thông điệp lặp của cùng một cảnh báo. Cần bảo đảm cập nhật quan trọng như thay đổi mức độ nghiêm trọng hoặc mở rộng phạm vi vẫn được truyền đi.
- **Inhibition** tạm ngăn cảnh báo phụ khi cảnh báo nguyên nhân đã hoạt động. Quy tắc inhibition cần ràng buộc theo nhãn và quan hệ phụ thuộc rõ ràng; không được làm im lặng cảnh báo độc lập có thể đại diện cho một tác động khác.
- **Routing** gửi cảnh báo tới đội sở hữu phù hợp. Sai nhãn đội hoặc thiếu lịch trực có thể biến một phát hiện đúng thành bỏ sót trên thực tế.

Sau khi thay đổi grouping, inhibition hoặc routing, hãy thử cả trường hợp bình thường lẫn trường hợp có hai lỗi độc lập xảy ra cùng lúc. Kiểm tra xem cảnh báo quan trọng có tới đúng người, có nội dung đủ để hành động và có cơ chế escalation nếu không được xác nhận hay không.

## 8. Đánh giá bằng dữ liệu vận hành

Không thể đánh giá báo giả và bỏ sót chỉ từ lịch sử các cảnh báo đã phát ra. Những tình huống không phát cảnh báo nhưng vẫn gây tác động thường chỉ lộ ra qua ticket hỗ trợ, phản ánh khách hàng, chỉ số SLO, nhật ký triển khai hoặc đánh giá sau sự cố.

Hãy kết hợp các nguồn:

- Danh sách sự cố đã xác nhận và mốc thời gian phát hiện.
- Ticket hỗ trợ và phản ánh về chức năng người dùng.
- Dữ liệu SLI/SLO, burn rate và các khoảng thời gian thiếu dữ liệu.
- Lịch sử alert, trạng thái firing/resolved, xác nhận và chuyển cấp.
- Ghi nhận sau sự cố về cảnh báo tới muộn, sai đội hoặc bị inhibition.
- Phản hồi của người trực về cảnh báo không có hành động rõ ràng.

Các chỉ số vận hành có thể theo dõi theo tuần hoặc tháng:

| Chỉ số | Câu hỏi nó giúp trả lời |
|---|---|
| Số lần paging không dẫn tới hành động | Đội trực bị gián đoạn bao nhiêu lần không cần thiết? |
| Tỷ lệ cảnh báo được xác nhận là cần hành động | Cảnh báo có hữu ích với người nhận không? |
| Sự cố không có cảnh báo kịp thời | Có tình huống nào bị phát hiện muộn hoặc qua kênh thủ công? |
| Thời gian từ lúc tác động bắt đầu tới lúc phát hiện | Quy tắc có phát hiện đủ sớm để giảm thiệt hại không? |
| Thời gian xác nhận và khôi phục | Người nhận có thể tiếp nhận và xử lý hiệu quả không? |
| Số lần chuyển sai đội hoặc escalation | Metadata và routing có chính xác không? |
| Ngân sách lỗi đã tiêu thụ khi cảnh báo phát ra | Cảnh báo có gắn với rủi ro SLO thực tế không? |

Đừng tối ưu một chỉ số riêng lẻ. Giảm số trang trực bằng cách tăng ngưỡng có thể làm giảm báo giả nhưng đồng thời tăng sự cố bị phát hiện muộn. Giảm thời gian phát hiện bằng cách hạ mọi ngưỡng có thể làm tăng paging và alert fatigue. Cần đọc các chỉ số cùng với tác động thực tế và các sự cố đã được rà soát.

## 9. Quy trình hiệu chỉnh một quy tắc cảnh báo

Có thể áp dụng quy trình sau cho một cảnh báo đang gây nhiều nhiễu hoặc có nguy cơ bỏ sót:

1. **Xác định quyết định cần hỗ trợ.** Người nhận cần làm gì khi cảnh báo tới? Nếu không có hành động rõ ràng, có thể chỉ cần dashboard hoặc ticket.
2. **Định nghĩa tình huống cần phát hiện.** Mô tả triệu chứng, người dùng bị ảnh hưởng, phạm vi và mức độ cần phản ứng.
3. **Chọn tín hiệu và nguồn đối chiếu.** Ưu tiên SLI gắn với trải nghiệm; dùng metric hạ tầng, log, trace hoặc synthetic check để giải thích và xác nhận.
4. **Định lượng hai loại chi phí.** Xem xét thiệt hại nếu bỏ sót, chi phí phản ứng nhầm và thời gian tối đa cho phép trước khi can thiệp.
5. **Chọn ngưỡng và thời gian.** Thử các ngưỡng, cửa sổ, điều kiện lưu lượng và hysteresis trên dữ liệu lịch sử nếu có.
6. **Đánh giá cả TP, FN, FP và TN.** Kiểm tra các sự cố đã biết, các lần cảnh báo không cần hành động và các khoảng bình thường.
7. **Kiểm thử toàn tuyến.** Phát tín hiệu thử, xác nhận trạng thái cảnh báo, grouping, inhibition, routing, nội dung thông báo, acknowledgement và escalation.
8. **Triển khai có quan sát.** Có thể chạy chế độ chỉ ghi nhận hoặc gửi tới kênh thử trước khi paging thật. So sánh kết quả với hành vi thực tế.
9. **Rà soát sau khi vận hành.** Sau mỗi sự cố hoặc một chu kỳ đủ dữ liệu, xem lại bỏ sót, báo giả, thời gian phát hiện và phản hồi của người trực.

Khi thay đổi một ngưỡng, hãy ghi lại lý do, dữ liệu dùng để đánh giá, rủi ro còn lại và người sở hữu. Việc này giúp đội hiểu vì sao cảnh báo được cấu hình như hiện tại và có thể quay lại quyết định trước nếu kết quả xấu đi.

## 10. Ví dụ so sánh hai cảnh báo

### Cảnh báo tỷ lệ thanh toán thất bại

Một cảnh báo phát hiện tỷ lệ thanh toán thất bại tăng nhanh và burn rate của SLO vượt mức cho phép. Nếu quy tắc bỏ sót, khách hàng có thể liên tục không hoàn tất giao dịch, doanh thu bị ảnh hưởng và ngân sách lỗi cạn nhanh. Chi phí bỏ sót rất cao. Vì vậy, nên ưu tiên recall cao và chấp nhận một mức báo giả có kiểm soát, miễn là cảnh báo có điều kiện lưu lượng, cửa sổ phù hợp, runbook và routing tới đội payments.

### Cảnh báo CPU cao trên worker nền

Một worker nền có thể tăng CPU khi xử lý lô dữ liệu lớn nhưng hàng đợi vẫn giảm, thời gian hoàn tất trong giới hạn và dịch vụ người dùng không bị ảnh hưởng. Nếu paging mỗi lần CPU vượt 85%, chi phí báo giả có thể lớn. Có thể chuyển cảnh báo sang ticket hoặc dashboard, chỉ paging khi CPU cao đi kèm hàng đợi tăng, độ trễ xử lý vượt mục tiêu hoặc có nguy cơ làm chậm chức năng người dùng.

| Tiêu chí | Thanh toán thất bại | CPU worker nền |
|---|---|---|
| Tác động khi bỏ sót | Rất cao nếu khách hàng không thể giao dịch | Thấp hơn nếu hàng đợi vẫn được xử lý đúng hạn |
| Chi phí báo giả | Có thể chấp nhận ở mức kiểm soát vì cần phản ứng sớm | Có thể cao nếu paging lặp lại khi tải bình thường |
| Tín hiệu chính | Tỷ lệ thanh toán thành công, lỗi và SLO | CPU kết hợp độ dài hàng đợi và độ trễ xử lý |
| Kênh phù hợp | Paging khi có nguy cơ tác động giao dịch | Dashboard hoặc ticket; paging khi có dấu hiệu tác động dịch vụ |

Điểm quan trọng là cùng một ngưỡng số học không mang cùng ý nghĩa với mọi thành phần. Mức phản ứng phải dựa trên rủi ro của chức năng mà thành phần đó phục vụ.

## 11. Bài tập tự kiểm tra

Một đội trực xem xét quy tắc cảnh báo cho API tìm kiếm. Trong 30 ngày:

- Có 20 đợt suy giảm đã được xác nhận là ảnh hưởng người dùng.
- Quy tắc phát hiện 18 đợt và bỏ sót 2 đợt.
- Quy tắc phát 50 cảnh báo; trong đó 18 cảnh báo tương ứng với các đợt suy giảm, 32 cảnh báo còn lại không cần hành động.

**Câu hỏi 1:** Recall và precision của quy tắc là bao nhiêu?

**Đáp án:** Recall = 18 / 20 = 90%. Precision = 18 / 50 = 36%. Quy tắc phát hiện phần lớn đợt suy giảm, nhưng người trực phải xác minh nhiều cảnh báo không cần hành động.

**Câu hỏi 2:** Có nên tăng ngưỡng để giảm số cảnh báo không?

**Đáp án:** Chưa thể quyết định chỉ từ hai con số trên. Cần xem hai đợt bị bỏ sót nghiêm trọng đến đâu, 32 cảnh báo còn lại phát sinh vì nguyên nhân gì, ngưỡng mới sẽ loại bỏ cảnh báo nào và có làm phát hiện muộn hơn không. Nếu hai lần bỏ sót gây tác động lớn, tăng ngưỡng có thể làm rủi ro tổng thể xấu hơn. Có thể phân loại lại cảnh báo, thêm điều kiện lưu lượng hoặc chuyển các cảnh báo ít khẩn cấp sang ticket.

**Câu hỏi 3:** Nếu 32 cảnh báo không cần hành động đều là các lần CPU tăng ngắn trong khi tìm kiếm vẫn hoạt động bình thường, nên kiểm tra điều gì?

**Đáp án:** Kiểm tra xem CPU có liên hệ với SLI của tìm kiếm hay không, thử cửa sổ dài hơn hoặc kết hợp với độ trễ và tỷ lệ lỗi, rồi đánh giá lại trên dữ liệu lịch sử. Nếu CPU chỉ là tín hiệu chẩn đoán, có thể giữ nó trên dashboard hoặc ticket thay vì paging.

## Ghi nhớ

Bỏ sót làm tăng thiệt hại vì đội vận hành không phát hiện hoặc phản ứng quá muộn. Báo động giả làm tăng chi phí gián đoạn và bào mòn sự chú ý của người trực. Cần đánh giá cả hai dựa trên tác động người dùng, SLO, thời gian phản ứng và hành động thực tế mà cảnh báo yêu cầu. Ngưỡng, cửa sổ thời gian, grouping, inhibition và routing đều phải được kiểm thử để giảm tổng rủi ro, không chỉ làm đẹp một chỉ số riêng lẻ.
