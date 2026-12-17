# Xác định đơn vị phân tích, cửa sổ thời gian và định nghĩa người dùng hoạt động

> **Trọng tâm bài học:** Biến câu hỏi sản phẩm thành định nghĩa đo lường rõ đơn vị, cửa sổ thời gian và hành vi đủ điều kiện để hai người có thể tính lại cùng một kết quả. **Nguyên tắc cốt lõi:** Chỉ so sánh các con số khi khóa định danh, phạm vi, ranh giới thời gian và phiên bản định nghĩa nhất quán; thay đổi phép đo không phải tăng trưởng hành vi.

## Mục tiêu học tập

- Phân biệt sự kiện, người dùng, không gian làm việc và cặp người–không gian để chọn đúng đơn vị cho một quyết định sản phẩm.
- Xác lập cửa sổ lịch hoặc trượt bằng khoảng nửa mở, múi giờ và trạng thái hoàn chỉnh của kỳ đo.
- Thiết kế điều kiện hoạt động gắn với giá trị, bao gồm ngưỡng, phạm vi loại trừ và quy tắc danh tính.
- Tính số đơn vị duy nhất và tỷ lệ hoạt động từ tập sự kiện có trùng lặp, giao nhau hoặc đến muộn.
- Viết hợp đồng đo lường và kiểm thử ngoại lệ để phân biệt biến động hành vi với thay đổi định nghĩa.

Một biểu đồ “người dùng hoạt động tăng 20%” chưa đủ để kết luận sản phẩm đang tạo thêm giá trị. Con số có thể tăng vì khách hàng mới, vì một người được đếm trên nhiều thiết bị, vì khoảng đo dài hơn, hoặc vì nhóm vừa đưa sự kiện nhận thông báo vào điều kiện hoạt động.

Trong quản lý sản phẩm, trước khi dùng số liệu để kiểm chứng giả thuyết, ưu tiên tính năng hay điều chỉnh lộ trình, cần thống nhất ba câu hỏi:

1. **Đang đếm ai hoặc cái gì?** Một người, một tài khoản đăng nhập, một tổ chức hay một giao dịch?
2. **Đếm trong khoảng nào?** Một ngày theo múi giờ nào, bảy ngày hoàn chỉnh gần nhất hay tuần lịch đang chạy?
3. **Hành vi nào được coi là hoạt động?** Mở ứng dụng, đọc nội dung có giá trị hay hoàn thành một công việc?

Bài học này hướng dẫn biến ba lựa chọn đó thành một định nghĩa có thể tính lại, kiểm tra và dùng để ra quyết định. Các tình huống và số liệu trong bài đều là giả lập để học tập, không phải chuẩn đánh giá chung cho mọi sản phẩm.

## 1. Bắt đầu từ quyết định sản phẩm

### 1.1. Tên chỉ số không thay cho câu hỏi

“Active users” có thể phục vụ nhiều quyết định khác nhau:

| Quyết định cần đưa ra | Câu hỏi đo lường phù hợp | Điểm cần thống nhất |
|---|---|---|
| Có cần cải thiện bước bắt đầu sử dụng? | Bao nhiêu người mới thực hiện được hành vi giá trị đầu tiên? | Đơn vị người, nhóm người mới và thời hạn từ lúc đăng ký |
| Tính năng cộng tác có được sử dụng? | Bao nhiêu không gian làm việc có tương tác cộng tác thực sự trong tuần? | Đơn vị không gian làm việc và điều kiện cộng tác |
| Tính năng nhắc việc có làm tăng nhịp sử dụng? | Người dùng có quay lại thực hiện công việc trong các ngày tiếp theo? | Sự kiện giá trị, danh tính và các ngày hoàn chỉnh |
| Có nên mở rộng gói dành cho doanh nghiệp? | Bao nhiêu tổ chức mục tiêu sử dụng sản phẩm đều đặn? | Đơn vị tổ chức, tập tổ chức đủ điều kiện và chu kỳ làm việc |

Nếu vấn đề là cả nhóm chưa phối hợp được, chỉ số số người mở ứng dụng dễ làm lệch ưu tiên sang thu hút lượt mở. Nếu vấn đề là người dùng không nhận được kết quả mong muốn, đếm thao tác bấm nút cũng có thể khiến nhóm tối ưu sự bận rộn thay vì giá trị.

Một cách viết câu hỏi trước khi chọn công thức:

> Trong nhóm đối tượng nào, bao nhiêu đơn vị nhận được loại giá trị nào, trong khoảng thời gian nào, để hỗ trợ quyết định gì?

### 1.2. Sự kiện, đơn vị và chỉ số là ba thứ khác nhau

- **Sự kiện:** bản ghi về một việc xảy ra, như hoàn thành công việc hoặc xem báo cáo.
- **Đơn vị phân tích:** đối tượng được dùng để gộp dữ liệu và diễn giải kết quả, như người dùng hoặc không gian làm việc.
- **Chỉ số:** phép tính trên các đơn vị trong một phạm vi xác định, như số người dùng duy nhất có ít nhất một sự kiện đủ điều kiện trong bảy ngày.

Một người hoàn thành 30 công việc tạo ra 30 lần thực hiện, nhưng có thể chỉ đóng góp một người dùng hoạt động vào cùng một tuần. Hai chỉ số đều hữu ích: một chỉ số đo khối lượng công việc, chỉ số còn lại đo độ phủ sử dụng. Không được thay thế chúng cho nhau chỉ vì cùng xuất phát từ một bảng sự kiện.

## 2. Chọn đơn vị phân tích đúng với giá trị cần hiểu

### 2.1. Những đơn vị thường gặp

| Đơn vị | Phù hợp khi muốn hiểu | Bẫy dễ gặp |
|---|---|---|
| Người dùng được nhận diện bằng `user_id` | Mức độ tiếp cận và hành vi ở cấp cá nhân | Một người có nhiều tài khoản; chưa nối được hoạt động trước đăng nhập |
| Tài khoản khách hàng hoặc tổ chức | Giá trị ở cấp khách hàng, thường gặp ở sản phẩm doanh nghiệp | Một tổ chức có nhiều thành viên, nhiều nơi làm việc hoặc nhiều hợp đồng |
| Không gian làm việc (`workspace_id`) | Cách một nhóm tổ chức và thực hiện công việc | Một người thuộc nhiều không gian; một tổ chức có nhiều không gian |
| Thiết bị hoặc trình duyệt | Mức độ sử dụng trên từng môi trường truy cập | Cài lại ứng dụng hoặc đổi trình duyệt có thể sinh định danh khác |
| Phiên sử dụng | Nhịp và cấu trúc tương tác liên tiếp | Quy tắc kết thúc phiên làm thay đổi số phiên |
| Giao dịch hoặc đơn hàng | Kết quả và hiệu quả của từng giao dịch | Nhiều giao dịch không đồng nghĩa nhiều khách hàng |
| Cặp người dùng–không gian làm việc | Mức tham gia của thành viên trong từng nhóm | Đếm cặp rồi gọi là số người sẽ làm phình quy mô |

“Tài khoản” là từ dễ gây nhầm: có nơi dùng cho tài khoản đăng nhập của cá nhân, có nơi dùng cho khách hàng doanh nghiệp. Tài liệu đo lường cần ghi rõ nghĩa và khóa định danh, không chỉ ghi từ “account”.

### 2.2. Quy tắc chọn đơn vị

Có thể lần lượt hỏi:

1. **Ai nhận giá trị?** Người thực hiện công việc, cả nhóm hay bên mua dịch vụ?
2. **Quyết định tác động ở cấp nào?** Sửa luồng cho cá nhân, chính sách theo tổ chức hay tính năng theo giao dịch?
3. **Định danh nào đại diện đủ tốt cho cấp đó?** Có ổn định và có thể kiểm tra được không?
4. **Việc gộp dữ liệu có che khuất khác biệt quan trọng?** Một thành viên dùng rất nhiều có khiến cả nhóm trông như đã sử dụng rộng rãi không?

Ví dụ, “không gian làm việc hoạt động” có thể được định nghĩa là có ít nhất một thành viên thực hiện hành vi giá trị. Định nghĩa này đo sự hiện diện của sử dụng, chưa chứng minh có cộng tác. Nếu giả thuyết liên quan đến phối hợp nhóm, có thể cần một chỉ số riêng như “không gian có ít nhất hai thành viên tương tác trên cùng một công việc trong tuần”. Điều kiện hai thành viên phải được giải thích bằng giả thuyết sản phẩm, không tự động trở thành tiêu chuẩn cho mọi nhóm.

### 2.3. Chọn khóa khử trùng lặp

Đơn vị được chọn phải đi cùng khóa duy nhất:

```text
Người dùng hoạt động toàn sản phẩm:            user_id
Không gian làm việc hoạt động:                workspace_id
Thành viên hoạt động theo không gian:         (user_id, workspace_id)
Giao dịch hoàn tất:                           transaction_id
```

Giả sử U01 hoạt động ở hai không gian A và B. Khi tính toàn sản phẩm:

- Đếm người dùng duy nhất: U01 đóng góp **1**.
- Đếm cặp người dùng–không gian: U01 đóng góp **2**.
- Đếm không gian hoạt động: có thể đóng góp A và B, nhưng mỗi không gian vẫn chỉ được đếm một lần dù có thêm nhiều người.

Vì thế, tổng số người dùng duy nhất của từng không gian có thể lớn hơn số người dùng duy nhất toàn sản phẩm. Tương tự, tổng số người dùng của từng thiết bị hoặc kênh truy cập có thể bị trùng giữa các nhóm. Muốn cộng các phân nhóm thành tổng, phải bảo đảm chúng không chồng lấn hoặc dùng phép hợp tập rồi đếm duy nhất.

### 2.4. Đơn vị của tử số và mẫu số phải ăn khớp

Đối với tỷ lệ:

\[
\text{Tỷ lệ hoạt động} = \frac{\text{Số đơn vị hoạt động đủ điều kiện}}{\text{Tổng số đơn vị đủ điều kiện}}.
\]

Ví dụ, 40 không gian hoạt động trên 100 không gian đã được cấp quyền sử dụng cho ra tỷ lệ hoạt động ở cấp không gian là 40%. Không được lấy 40 không gian chia cho 250 thành viên rồi diễn giải thành “tỷ lệ người dùng hoạt động”.

Ngay cả khi cùng là `user_id`, hai tập vẫn có thể lệch. Nếu mẫu số chỉ gồm khách hàng trả phí thì tử số cũng phải giới hạn ở nhóm trả phí theo cùng quy tắc thời gian. Cần ghi rõ “đủ điều kiện” được xác định tại đầu kỳ, cuối kỳ hay tại thời điểm hành vi. Với chỉ số tỷ lệ, tử số phải thuộc tập mà mẫu số đại diện.

## 3. Nhận diện một đơn vị qua thời gian

### 3.1. Một định danh không luôn bằng một người ngoài đời

`user_id` thường giúp tránh đếm một tài khoản nhiều lần khi dùng nhiều thiết bị. Tuy nhiên, số `user_id` duy nhất vẫn là số tài khoản được hệ thống nhận diện theo quy tắc đã chọn, không phải bằng chứng tuyệt đối về số người ngoài đời.

Những tình huống cần quyết định:

- Một người dùng điện thoại và máy tính với cùng tài khoản: gộp theo `user_id` nếu mục tiêu là hoạt động ở cấp tài khoản cá nhân.
- Một người tạo hai tài khoản: giữ riêng hay hợp nhất phải dựa trên quan hệ danh tính đáng tin cậy và mục đích đo lường đã thống nhất.
- Hai người dùng chung thiết bị: không được mặc định là cùng người chỉ vì cùng `device_id`.
- Khách chưa đăng nhập rồi đăng ký: hoạt động ẩn danh chỉ được nối với tài khoản khi có quy tắc nhận diện rõ ràng; tránh tính cả định danh ẩn danh lẫn tài khoản như hai người trong cùng báo cáo.
- Một nhân viên đổi tổ chức: `user_id` có thể giữ nguyên trong khi quan hệ thành viên thay đổi.

Khi chưa thể nối danh tính đáng tin cậy, nên báo cáo rõ “trình duyệt hoạt động”, “thiết bị hoạt động” hoặc “tài khoản đăng nhập hoạt động”. Đổi nhãn cho đúng tốt hơn việc hứa đo chính xác số người nhưng không có dữ liệu hỗ trợ.

### 3.2. Quan hệ thành viên cũng có thời điểm

Giả sử U02 làm việc tại không gian A vào thứ Hai rồi chuyển sang B vào thứ Sáu. Nếu dùng danh sách thành viên hiện tại để gán ngược toàn bộ sự kiện, hoạt động của thứ Hai có thể bị quy nhầm cho B.

Với chỉ số theo không gian, cách phù hợp trong nhiều tình huống là dùng không gian gắn với hành vi tại thời điểm xảy ra. Nếu cần phân tích theo tổ chức hiện tại, phải gọi đúng tên góc nhìn đó và chấp nhận rằng lịch sử phân nhóm có thể thay đổi.

Hai góc nhìn có thể cùng tồn tại, nhưng không nên thay nhau xuất hiện dưới cùng một nhãn báo cáo.

### 3.3. Sự kiện trùng và danh tính trùng là hai vấn đề khác nhau

- **Trùng sự kiện:** cùng một lần hoàn thành bị gửi lại do mạng hoặc xử lý lặp. Có thể cần khử trùng theo `event_id` hoặc khóa nghiệp vụ phù hợp.
- **Trùng đơn vị:** cùng người xuất hiện ở nhiều dòng sự kiện hoặc thiết bị. Cần đếm duy nhất theo khóa của đơn vị phân tích.

Với định nghĩa “ít nhất một sự kiện”, bản ghi sự kiện bị gửi hai lần thường chưa làm tăng số người duy nhất. Nhưng nó vẫn làm sai các chỉ số tần suất, tổng số hành vi và điều kiện ngưỡng “ít nhất ba lần”. Không nên bỏ qua lỗi dữ liệu chỉ vì một chỉ số hiện tại chưa thay đổi.

## 4. Chọn cửa sổ thời gian

### 4.1. Cửa sổ lịch và cửa sổ trượt

**Cửa sổ lịch** đi theo ranh giới lịch đã quy định: một ngày, tuần bắt đầu thứ Hai hoặc một tháng dương lịch. Phù hợp với tổng kết vận hành và nhịp họp định kỳ.

**Cửa sổ trượt** đi cùng thời điểm báo cáo: chẳng hạn bảy ngày địa phương hoàn chỉnh gần nhất. Phù hợp khi muốn theo dõi liên tục mà không chờ sang tuần mới.

Hai cửa sổ có thể có cùng độ dài nhưng không cùng dữ liệu:

| Nhãn | Định nghĩa minh họa | Điều cần chú ý |
|---|---|---|
| Ngày hoàn chỉnh gần nhất | Từ 00:00 hôm qua đến 00:00 hôm nay | Không lẫn ngày đang chạy |
| Tuần lịch hoàn chỉnh gần nhất | Thứ Hai 00:00 đến thứ Hai kế tiếp 00:00 | Phải công bố ngày bắt đầu tuần |
| Bảy ngày hoàn chỉnh gần nhất | Bắt đầu từ 00:00 của ngày cách ngày báo cáo bảy ngày, kết thúc ở 00:00 ngày báo cáo | Mỗi ngày báo cáo dịch cửa sổ một ngày |
| Bảy lần 24 giờ gần nhất | Từ thời điểm báo cáo trừ 168 giờ đến chính thời điểm báo cáo | Có thể gồm hai ngày lịch chưa trọn vẹn |
| Tháng lịch | Đầu tháng đến đầu tháng kế tiếp | Độ dài các tháng không bằng nhau |
| Hai mươi tám ngày hoàn chỉnh | 28 ngày địa phương liên tiếp đã kết thúc | Không phải tháng lịch |

Không dùng nhãn “tháng” cho một cửa sổ 28 ngày nếu không giải thích. Hai mươi tám ngày thuận tiện để giữ số lần xuất hiện của các thứ trong tuần, nhưng đó vẫn là lựa chọn phục vụ so sánh, không phải một định nghĩa mặc định bắt buộc của MAU.

### 4.2. Dùng khoảng nửa mở để tránh đếm hai lần ở ranh giới

Một quy ước rõ ràng là lấy đầu khoảng và bỏ cuối khoảng:

```text
start_time <= event_time < end_time
```

Ví dụ, ngày 17/05 theo múi giờ đã chọn:

```text
[17/05 00:00:00, 18/05 00:00:00)
```

Sự kiện đúng 00:00 ngày 18 thuộc ngày 18, không thuộc ngày 17. Quy tắc này tránh phải đoán độ chính xác đến giây, mili giây hoặc vi giây ở mốc “23:59:59”.

### 4.3. Múi giờ là một phần của định nghĩa

Cùng một thời điểm có thể thuộc hai ngày lịch khác nhau tùy múi giờ. Vì vậy, “DAU ngày 17” phải kèm múi giờ sử dụng để tạo ranh giới ngày.

Các cách chọn có thể gồm:

- **Một múi giờ báo cáo chung:** thuận lợi để có tổng toàn sản phẩm nhất quán và đối chiếu với vận hành.
- **Múi giờ của khách hàng hoặc tổ chức:** phù hợp khi cần hiểu nhịp làm việc của từng khách hàng.
- **Múi giờ địa phương của từng người:** hữu ích cho phân tích hành vi theo ngày của người dùng, nhưng phức tạp hơn khi di chuyển hoặc khi cộng các phân nhóm.

Cần ghi chính sách xử lý khi múi giờ thay đổi. Với vùng có đổi giờ mùa hè, một ngày lịch địa phương không phải lúc nào cũng dài đúng 24 giờ. Nếu câu hỏi là theo ngày lịch, hãy xác lập ranh giới ngày theo múi giờ rồi mới đối chiếu các thời điểm, thay vì tự động lấy 24 giờ nhân số ngày.

### 4.4. Thời điểm xảy ra và thời điểm nhận dữ liệu

- **Thời điểm xảy ra (`event_time`):** khi hành vi được ghi nhận là đã xảy ra.
- **Thời điểm tiếp nhận (`ingest_time`):** khi hệ thống phân tích nhận bản ghi.

Một ứng dụng có thể lưu hoạt động khi mất mạng rồi gửi lên sau. Nếu dùng thời điểm tiếp nhận, hành vi cuối ngày hôm trước có thể bị đưa vào ngày hôm sau.

Chính sách đo lường cần trả lời:

1. Tính theo thời điểm nào?
2. Xử lý đồng hồ thiết bị sai hoặc thiếu thời điểm ra sao?
3. Cho phép dữ liệu đến muộn bổ sung vào lịch sử bao lâu?
4. Khi nào báo cáo còn tạm tính, khi nào được coi là đã chốt?
5. Nếu sự cố dữ liệu nghiêm trọng xảy ra sau khi chốt, ai quyết định tính lại và ghi chú thay đổi?

Không có độ trễ chờ chung phù hợp cho mọi sản phẩm. Nhóm cần chọn dựa trên cách thu thập dữ liệu và thời hạn cần ra quyết định, rồi hiển thị tình trạng cập nhật để người đọc không nhầm số tạm tính với số cuối cùng.

### 4.5. Kỳ chưa hoàn chỉnh và kỳ so sánh

So sánh ngày đang chạy đến 10:00 với cả ngày hôm qua dễ tạo ra kết luận sai. Tương tự, tuần hiện tại mới qua ba ngày không nên đặt cạnh tuần trước đủ bảy ngày mà không chú thích.

Có thể chọn một trong các cách:

- Chỉ so sánh các kỳ đã hoàn chỉnh.
- So cùng mức thời gian đã trôi qua, đồng thời ghi rõ đây là so sánh lũy kế trong kỳ.
- Dùng cửa sổ trượt đủ độ dài và công bố chính xác điểm bắt đầu, kết thúc.

Với sản phẩm dùng chủ yếu trong giờ làm việc, nên chú ý thứ trong tuần và ngày nghỉ. Đây là lý do để lựa chọn phép so sánh phù hợp, không phải lý do để tự ý loại những ngày có số thấp ra khỏi công thức.

## 5. Định nghĩa người dùng hoạt động bằng hành vi có ý nghĩa

### 5.1. Hoạt động phải gắn với câu hỏi về giá trị

Một định nghĩa hữu ích thường có cấu trúc:

> Một đơn vị được xem là hoạt động trong cửa sổ W nếu có ít nhất k hành vi thuộc tập hành vi Q, đạt các điều kiện chất lượng và nằm trong phạm vi đối tượng E.

Trong đó:

- **W:** cửa sổ thời gian.
- **k:** ngưỡng số lần hoặc điều kiện tham gia, chẳng hạn ít nhất một lần.
- **Q:** tập hành vi đủ điều kiện.
- **E:** tập đối tượng được phép xuất hiện trong chỉ số.

Ví dụ minh họa cho một ứng dụng quản lý công việc: một tài khoản cá nhân hoạt động trong tuần khi có ít nhất một lần hoàn thành công việc, gửi bình luận hoặc xem báo cáo đã tải thành công trong môi trường thật. Tài khoản nội bộ và thao tác tự động không được tính.

Việc xem báo cáo được đưa vào ví dụ vì người dùng có thể nhận giá trị qua việc đọc. Nếu sản phẩm không tạo giá trị từ hành vi đọc đó, không nên sao chép điều kiện này.

### 5.2. Không đánh đồng tín hiệu kỹ thuật với hành vi sử dụng

| Tín hiệu | Có thể nói điều gì? | Vì sao cần thận trọng? |
|---|---|---|
| Nhận thông báo đẩy | Hệ thống chuyển một thông báo tới môi trường nhận | Người dùng có thể chưa nhìn thấy hoặc tương tác |
| Mở ứng dụng | Có một lần vào ứng dụng theo quy tắc ghi nhận | Có thể thoát ngay, mở nhầm hoặc chưa đạt mục tiêu |
| Tải dữ liệu nền | Hệ thống đang đồng bộ hoặc cập nhật | Có thể không có sự tham gia của con người |
| Bắt đầu tạo công việc | Người dùng bắt đầu một thao tác | Chưa chắc thao tác thành công |
| Hoàn thành công việc thành công | Có kết quả nghiệp vụ đã xác nhận | Cần phân biệt người thực hiện với tự động hóa |
| Xem báo cáo thành công trong giao diện | Có cơ hội tiếp nhận thông tin có giá trị | Tải trước trong nền không tương đương xem thực tế |

Lượt mở vẫn hữu ích nếu câu hỏi là khả năng tiếp cận ứng dụng. Tuy nhiên, nên gọi đúng tên “người mở ứng dụng” thay vì dùng nó làm đại diện duy nhất cho giá trị đã nhận mà không giải thích.

### 5.3. Phân biệt các khái niệm gần nhau

- **Đã đăng ký:** từng tạo tài khoản theo điều kiện xác định, không đồng nghĩa đang sử dụng.
- **Đã kích hoạt:** đã vượt mốc giá trị ban đầu theo định nghĩa của sản phẩm; thường quan tâm người mới và thời gian từ lúc bắt đầu.
- **Đang hoạt động:** có hành vi đạt định nghĩa trong cửa sổ đang xét; không nhất thiết là lần đầu.
- **Sử dụng sâu:** đạt mức tần suất hoặc chiều sâu cao hơn, cần một định nghĩa riêng.
- **Trả phí:** có trạng thái thương mại phù hợp; có thể trả phí nhưng không hoạt động, hoặc hoạt động ở gói miễn phí.
- **Được giữ chân:** thuộc một nhóm bắt đầu xác định và quay lại đáp ứng điều kiện ở giai đoạn sau; cần liên kết theo cùng đơn vị qua thời gian.

Các tập này có thể giao nhau nhưng không thay thế nhau. Thêm hành vi vào định nghĩa hoạt động không tự chứng minh đã cải thiện kích hoạt hay giữ chân.

### 5.4. Ngưỡng cần phản ánh nhịp sử dụng dự kiến

Không phải sản phẩm nào cũng nên được dùng mỗi ngày. Công cụ báo cáo theo tháng, đặt lịch khám và sản phẩm quản lý công việc hằng ngày có nhịp giá trị khác nhau.

Trước khi đặt ngưỡng, cần nêu:

- Người dùng cần giải quyết việc này bao lâu một lần?
- Một lần thực hiện đã đủ tạo giá trị hay cần chuỗi hành vi?
- Người xem và người tạo nội dung có nhận giá trị qua các hành vi khác nhau không?
- Nếu ép tăng tần suất, có làm người dùng mất thêm thời gian mà không nhận thêm lợi ích không?

Có thể theo dõi đồng thời “có hoạt động” và “hoạt động sâu”, nhưng phải giữ hai tên riêng. Không nâng từ ít nhất một lần lên ít nhất ba lần chỉ để làm biểu đồ trông chọn lọc hơn, cũng không hạ ngưỡng để đạt mục tiêu mà không công bố thay đổi.

## 6. Tính số đơn vị hoạt động và đọc đúng các tỷ lệ

### 6.1. Công thức theo tập hợp

Gọi E(W) là tập sự kiện sau khi áp dụng ranh giới thời gian, phạm vi đối tượng, chính sách danh tính và điều kiện chất lượng. Với ngưỡng ít nhất một hành vi:

\[
A(W) = \{u \mid \exists e \in E(W),\; e\text{ thuộc hành vi đủ điều kiện và gắn với }u\}.
\]

Số đơn vị hoạt động là:

\[
N(W) = |A(W)|.
\]

Nếu ngưỡng yêu cầu nhiều hơn một lần, cần khử sự kiện trùng rồi đếm hành vi đủ điều kiện của từng đơn vị trước khi áp ngưỡng.

Quy trình tính ở mức khái niệm:

```text
1. Chọn khoảng [start, end) và múi giờ tạo ranh giới.
2. Lấy sự kiện theo chính sách thời điểm đã công bố.
3. Loại dữ liệu ngoài môi trường và đối tượng cho phép.
4. Nhận diện đơn vị bằng khóa và chính sách nối danh tính.
5. Khử sự kiện trùng, áp dụng điều kiện hành vi thành công.
6. Gộp theo khóa đơn vị, áp dụng ngưỡng hoạt động.
7. Đếm các đơn vị đạt điều kiện; lưu thời điểm dữ liệu cập nhật.
```

Đây là quy trình diễn giải, không phải câu truy vấn có thể chạy trực tiếp. Thứ tự xử lý kỹ thuật có thể khác, nhưng kết quả phải giữ nguyên các điều kiện đã cam kết.

```mermaid
flowchart TD
    A["Quyết định sản phẩm và đối tượng nhận giá trị"] --> B["Chọn đơn vị và khóa định danh"]
    B --> C["Chốt cửa sổ, múi giờ và phiên bản"]
    C --> D["Lọc sự kiện theo thời điểm và phạm vi"]
    D --> E["Khử gửi lặp và kiểm tra hành vi thành công"]
    E --> F["Gộp theo đơn vị và áp ngưỡng hoạt động"]
    F --> G{"Dữ liệu đã đủ theo mốc chốt?"}
    G -->|Chưa| H["Công bố số tạm tính và thời điểm cập nhật"]
    G -->|Rồi| I["Công bố kết quả đã chốt cùng hợp đồng đo"]
    H --> J["Nhận dữ liệu muộn theo chính sách"]
    J --> D
    I --> K["Đối chiếu cùng định nghĩa trước khi ra quyết định"]
```

Nhánh tạm tính không được biến mất chỉ vì truy vấn đã chạy xong. Một kết quả tính đúng trên dữ liệu chưa đủ vẫn có thể chưa phù hợp để so sánh với kỳ đã chốt.

### 6.2. DAU, WAU và MAU cần định nghĩa kèm theo

- **DAU:** số người dùng hoạt động trong một ngày đã xác định.
- **WAU:** số người dùng hoạt động trong một cửa sổ tuần đã xác định.
- **MAU:** số người dùng hoạt động trong một cửa sổ tháng đã xác định.

Các chữ viết tắt không tự quyết định cửa sổ lịch hay trượt. Cần ghi thêm như “WAU, bảy ngày địa phương hoàn chỉnh” hoặc “MAU, tháng lịch”. Nếu dùng 28 ngày, nên đặt tên rõ “người dùng hoạt động 28 ngày” và nếu vẫn dùng nhãn MAU trên hệ thống thì phải công bố quy ước đó ngay tại nơi đọc số.

Không cộng DAU để ra WAU. Với cùng điều kiện hoạt động và bảy ngày hợp thành tuần W:

\[
A(W) = A(d_1) \cup A(d_2) \cup \dots \cup A(d_7).
\]

Một người hoạt động cả bảy ngày chỉ xuất hiện một lần trong WAU, nhưng xuất hiện bảy lượt trong tổng các DAU.

### 6.3. Tỷ lệ giữa các cửa sổ

Nếu ngày d nằm trong cửa sổ W, cùng dùng một khóa người, cùng phạm vi và điều kiện hoạt động thì A(d) là tập con của A(W). Khi đó tỷ lệ N(d)/N(W) nằm từ 0 đến 1 nếu mẫu số khác 0.

Tỷ lệ DAU/MAU tại một ngày biểu thị phần người hoạt động trong cửa sổ tháng cũng hoạt động vào ngày đó, theo đúng định nghĩa đang dùng. Nó không cho biết trực tiếp bao nhiêu người của tháng trước đã quay lại, cũng không chứng minh một thay đổi sản phẩm gây ra tăng trưởng.

Nếu dùng DAU trung bình của 28 ngày chia cho số người dùng hoạt động của **chính 28 ngày đó**, và mỗi người tối đa đóng góp một lượt mỗi ngày, thì:

\[
\frac{\overline{DAU}_{28}}{AU_{28}}
= \frac{\text{Tổng số ngày hoạt động của tất cả người trong kỳ}}{28 \times AU_{28}}.
\]

Tỷ lệ này mô tả số ngày hoạt động trung bình trên mỗi người hoạt động, sau khi chia cho 28. Cách diễn giải trên không tự động áp dụng cho công thức trộn DAU trung bình của một kỳ với mẫu số MAU của kỳ khác.

Khi mẫu số bằng 0, báo “không xác định” hoặc ký hiệu đã thống nhất, không tự gán 0% rồi diễn giải là hiệu suất bằng không.

## 7. Sản phẩm mẫu: hợp đồng đo và báo cáo hoạt động của KếHoạch

### 7.1. Bối cảnh và quy ước

Nhóm sản phẩm muốn biết việc sử dụng có lan tới nhiều người và nhiều không gian làm việc hay chỉ tập trung ở một số người dùng nhiều. Nhóm chọn:

- Đếm người bằng `user_id` toàn sản phẩm, đồng thời theo dõi không gian bằng `workspace_id` như một chỉ số riêng.
- Múi giờ báo cáo: `Asia/Ho_Chi_Minh`; mọi thời gian trong ví dụ đều theo múi giờ này.
- Đếm theo thời điểm xảy ra hành vi. Tập dữ liệu dưới đây được giả định đã nhận đủ để làm bài tính.
- Hoạt động là có ít nhất một sự kiện `task_completed`, `comment_submitted` hoặc `report_viewed` đủ điều kiện.
- Sự kiện phải thành công, do con người chủ động tạo trong môi trường thật. `report_viewed` phải là xem trong giao diện sau khi tải thành công, không phải tải trước trong nền.
- Loại tài khoản nội bộ, sự kiện hệ thống và dữ liệu thử nghiệm. Khử gửi lặp bằng `event_id`.
- Bảy ngày hoàn chỉnh: `[11/05/2026 00:00, 18/05/2026 00:00)`.
- Hai mươi tám ngày hoàn chỉnh: `[20/04/2026 00:00, 18/05/2026 00:00)`.

### 7.2. Dữ liệu giả lập đầy đủ cho bài tính

Mỗi dòng là một bản ghi đã nhận. Ngoài các ngoại lệ ghi rõ, sự kiện diễn ra thành công, có danh tính xác định, trong môi trường thật và do người dùng bên ngoài thực hiện. Không có sự kiện nào khác trong hai cửa sổ đang xét.

| Mã sự kiện | Thời điểm xảy ra năm 2026 | Người | Không gian | Sự kiện | Ghi chú |
|---|---|---|---|---|---|
| e01 | 11/05 09:00 | U01 | A | `task_completed` | Đủ điều kiện |
| e01 | 11/05 09:00 | U01 | A | `task_completed` | Bản gửi lặp của e01 |
| e02 | 12/05 10:00 | U02 | A | `comment_submitted` | Đủ điều kiện |
| e03 | 15/05 11:00 | U01 | B | `task_completed` | U01 hoạt động ở không gian khác |
| e04 | 16/05 08:00 | U03 | B | `app_open` | Không thuộc tập hành vi đủ điều kiện |
| e05 | 17/05 08:00 | U02 | A | `task_completed` | Đủ điều kiện |
| e06 | 17/05 09:00 | U04 | B | `report_viewed` | Xem chủ động, tải thành công |
| e07 | 17/05 09:30 | U05 | C | `push_received` | Sự kiện hệ thống, không tính |
| e08 | 17/05 10:00 | U06 | C | `task_completed` | Tài khoản nội bộ, không tính |
| e09 | 21/04 14:00 | U07 | C | `task_completed` | Chỉ nằm trong cửa sổ 28 ngày |
| e10 | 17/05 23:50 | U08 | D | `task_completed` | Đủ điều kiện |

Trước khi đọc kết quả, hãy tự xác định:

1. Số người hoạt động ngày 17/05, trong bảy ngày và trong 28 ngày.
2. Số không gian hoạt động trong bảy ngày.
3. Tổng số cặp người–không gian hoạt động trong bảy ngày.
4. Tổng các DAU của bảy ngày có bằng số người hoạt động bảy ngày không?

### 7.3. Tự đối chiếu kết quả

**Ngày 17/05:** U02, U04 và U08 đạt điều kiện, nên DAU = **3**. U05 không được tính vì chỉ nhận thông báo; U06 bị loại vì là tài khoản nội bộ.

**Bảy ngày 11–17/05:** tập người hoạt động là `{U01, U02, U04, U08}`, nên số người hoạt động bảy ngày = **4**. U01 xuất hiện ở A và B nhưng chỉ là một `user_id` toàn sản phẩm. U03 chỉ mở ứng dụng nên không đạt định nghĩa hoạt động đang dùng.

**Hai mươi tám ngày 20/04–17/05:** thêm U07, nên số người hoạt động 28 ngày = **5**. Con số này không được tự đổi nhãn thành MAU tháng 05, vì cửa sổ bắt đầu từ tháng 04 và không bao phủ toàn bộ tháng 05.

**Không gian hoạt động bảy ngày:** A, B và D, nên có **3** không gian. C có hoạt động của U07 trong cửa sổ 28 ngày, nhưng trong bảy ngày chỉ có những dòng không đạt điều kiện.

**Cặp người–không gian hoạt động bảy ngày:** `(U01,A)`, `(U01,B)`, `(U02,A)`, `(U04,B)`, `(U08,D)`, nên có **5** cặp. Cộng số người của từng không gian cũng ra 5, không phải số người duy nhất toàn sản phẩm là 4.

**DAU từng ngày 11–17/05:** lần lượt là `1, 1, 0, 0, 1, 0, 3`. Tổng bằng **6**, lớn hơn số người hoạt động bảy ngày là 4 vì U01 và U02 hoạt động vào nhiều ngày. Những ngày có 0 vẫn phải được giữ trong phép tính trung bình, nên DAU trung bình của kỳ là `6/7`, xấp xỉ **0,86**.

Tỷ lệ DAU ngày 17 trên số người hoạt động 28 ngày là `3/5 = 60%`. Điều có thể nói: ba trong năm người đã hoạt động trong cửa sổ 28 ngày cũng hoạt động vào ngày 17. Chưa thể nói “giữ chân 60%” vì chưa xác định nhóm bắt đầu và giai đoạn quay lại của từng người.

### 7.4. Các thay đổi định nghĩa làm đổi kết quả thế nào?

**Đưa `app_open` vào tập đủ điều kiện:** U03 được thêm vào tập bảy ngày, làm số người hoạt động bảy ngày tăng từ 4 lên 5 ngay trên cùng dữ liệu. Đây là thay đổi phép đo, không phải bằng chứng sản phẩm tạo thêm người sử dụng có giá trị.

**Chuyển sang đếm cặp người–không gian:** kết quả bảy ngày đổi từ 4 sang 5 vì U01 có hai cặp. Đây là một đơn vị khác, không phải tăng trưởng người dùng.

**Chưa nhận được e10 ở lần chạy đầu:** giả sử e10 đến hệ thống lúc 00:10 ngày 18/05. Một báo cáo chạy lúc 00:05 có thể mới thấy DAU = 2, số người bảy ngày = 3 và số người 28 ngày = 4. Khi nhận đủ e10 và phân bổ theo `event_time`, các số trở lại 3, 4 và 5. Nhóm cần gắn nhãn tạm tính hoặc chờ đến mốc chốt đã thống nhất.

**Lấy tổng người của từng ngày:** kết quả là 6 lượt người–ngày, không phải 6 người khác nhau. Dữ liệu có thể đúng, nhưng tên gọi và diễn giải sai.

Ví dụ cho thấy cùng một tập sự kiện có thể tạo nhiều con số hợp lệ cho các câu hỏi khác nhau. Sai sót xuất hiện khi đổi đơn vị hoặc quy tắc mà vẫn giữ nguyên tên gọi và kết luận.

### 7.5. Đầu ra bàn giao và phân tích thiết kế

Đầu ra đầu-cuối gồm dữ liệu ở mục 7.2, kết quả đã tính ở mục 7.3, hợp đồng phiên bản 1 ở mục 8.1 và bộ tiêu chí nghiệm thu dưới đây. Khi bàn giao báo cáo, tiêu đề phải ghi **“Người dùng hoạt động bảy ngày hoàn chỉnh v1; 11–17/05/2026; Asia/Ho_Chi_Minh”**. Với giả định đã nhận đủ và đến mốc chốt 12:00 ngày 18/05, báo cáo ghi **4 tài khoản**, đọc cùng **3 không gian** và **5 cặp người–không gian**; không đặt cả ba dưới cùng nhãn “người dùng”.

| Mã | Given: dữ kiện đã có | When: phép đo thực hiện | Then: kết quả nghiệm thu |
|---|---|---|---|
| AC1 | U01 có e01 tại A và e03 tại B trong cửa sổ bảy ngày | Đếm toàn sản phẩm theo `user_id` | U01 đóng góp 1 tài khoản, nhưng đóng góp 2 cặp người–không gian ở báo cáo riêng |
| AC2 | e01 được nhận hai lần với cùng nội dung | Khử theo `event_id` trước khi gộp | Chỉ còn một sự kiện e01, không tăng khối lượng công việc vì gửi lặp |
| AC3 | e04 chỉ mở ứng dụng, e07 nhận thông báo, e08 là nội bộ | Áp tập hành vi và phạm vi của v1 | Không thêm U03, U05, U06 vào tập người hoạt động bảy ngày |
| AC4 | e10 xảy ra 23:50 ngày 17, nhận lúc 00:10 ngày 18 | Chạy lại sau khi nhận dữ liệu nhưng trước mốc chốt | Tính e10 vào ngày 17 theo `event_time`; đổi DAU tạm tính từ 2 thành 3 và giữ nhãn tạm tính tới mốc chốt |
| AC5 | Một sự kiện hợp lệ mới xảy ra đúng 00:00 ngày 18 | Áp cửa sổ kết thúc tại 18/05 00:00 | Loại sự kiện đó khỏi cửa sổ bảy ngày đang xét; đưa vào kỳ tiếp theo |

AC5 là phép thử ranh giới bổ sung, không phải dòng dữ liệu mới để cộng vào bảng 7.2. Các lựa chọn thiết kế có chủ đích:

1. **Tách độ phủ cá nhân và nhóm:** `user_id` trả lời bao nhiêu tài khoản nhận giá trị; `workspace_id` giúp phát hiện mức sử dụng chỉ tập trung ở ít nhóm. Chỉ số thứ hai vẫn chưa chứng minh cộng tác giữa nhiều người.
2. **Giữ hành vi đọc có điều kiện:** `report_viewed` nhận diện giá trị cho người quản lý chỉ đọc, nhưng yêu cầu xem chủ động và tải thành công để không biến đồng bộ nền thành sử dụng.
3. **Cố định cửa sổ và tình trạng dữ liệu:** bảy ngày hoàn chỉnh cùng múi giờ giúp so sánh cùng độ dài; `event_time` và nhánh tạm tính tránh gán hoạt động mất mạng sang sai ngày.
4. **Tách phiên bản khỏi xu hướng:** nếu thêm `app_open`, phải công bố v2 và so hai phiên bản trên cùng dữ liệu; mức 4 → 5 không được dùng làm bằng chứng lần ra mắt hiệu quả.

## 8. Ghi định nghĩa thành một hợp đồng đo lường

Một hợp đồng đo lường là bản mô tả đủ cụ thể để quản lý sản phẩm, dữ liệu, thiết kế và kỹ thuật cùng hiểu một chỉ số. Không nhất thiết phải dài, nhưng phải quyết định được những trường hợp biên có thể làm thay đổi kết quả.

### 8.1. Mẫu định nghĩa cho chỉ số trong ví dụ

| Thành phần | Nội dung đã thống nhất cho ví dụ |
|---|---|
| Tên | Người dùng hoạt động bảy ngày hoàn chỉnh, phiên bản 1 |
| Mục đích | Theo dõi độ phủ sử dụng có giá trị ở cấp tài khoản cá nhân; đọc cùng số không gian hoạt động |
| Đơn vị | Tài khoản người dùng bên ngoài được nhận diện bằng `user_id` |
| Khóa duy nhất | `user_id` trên toàn sản phẩm, không phải cặp người–không gian |
| Cửa sổ | Bảy ngày địa phương hoàn chỉnh, bỏ ngày đang chạy; khoảng đầu gồm, cuối không gồm |
| Múi giờ | `Asia/Ho_Chi_Minh` |
| Hành vi | Ít nhất một `task_completed`, `comment_submitted` hoặc `report_viewed` đạt điều kiện |
| Điều kiện chất lượng | Thành công, do con người chủ động; xem báo cáo trong giao diện sau khi tải thành công |
| Phạm vi | Môi trường thật; loại nội bộ, thử nghiệm và tự động hóa |
| Danh tính | Dùng `user_id`; không gộp hai tài khoản chỉ dựa trên cùng thiết bị; báo cáo này không tính khách ẩn danh |
| Dữ liệu lặp | Khử theo `event_id` trước khi gộp hành vi |
| Thời điểm | Theo `event_time`; sự kiện thiếu hoặc có thời điểm không hợp lệ được tách khỏi báo cáo và theo dõi chất lượng dữ liệu |
| Dữ liệu đến muộn | Trong tình huống giả lập này, mỗi ngày được tạm tính đến 12:00 ngày kế tiếp rồi chốt; cửa sổ chỉ chốt khi tất cả ngày đã chốt |
| Sửa sau khi chốt | Chỉ tính lại khi có xử lý sự cố được thống nhất; ghi chú ngày bị ảnh hưởng và nguyên nhân |
| Phân nhóm | Khi báo cáo theo không gian, dùng không gian gắn với sự kiện tại thời điểm hành vi; không cộng các nhóm chồng lấn để ra tổng người |
| Người chịu trách nhiệm | Vai trò quản lý sản phẩm duyệt ý nghĩa; vai trò dữ liệu chịu trách nhiệm cách tính và tình trạng cập nhật |
| Phiên bản | Thay đổi đơn vị, cửa sổ hoặc tập hành vi phải tạo phiên bản mới và ghi ngày áp dụng |

Mốc 12:00 trong mẫu là giả định minh họa, không phải khuyến nghị áp dụng nguyên xi. Trong vận hành thật, cần kiểm tra độ trễ dữ liệu trước khi chọn mốc và quy định cách thông báo nếu dữ liệu chưa sẵn sàng đúng hạn.

### 8.2. Những quyết định bổ sung khi có tỷ lệ

Nếu muốn thêm “tỷ lệ người dùng hoạt động”, hợp đồng cần thêm:

- Ai thuộc mẫu số: toàn bộ tài khoản từng đăng ký, thành viên đang có quyền truy cập hay chỉ người đủ điều kiện dùng một tính năng?
- Tư cách đủ điều kiện được lấy tại thời điểm nào?
- Người được cấp quyền vào cuối kỳ được xử lý ra sao?
- Người mất quyền giữa kỳ có còn nằm trong tập không?
- Tử số có chắc là tập con của mẫu số không?
- Hiển thị gì khi mẫu số bằng 0 hoặc dữ liệu mẫu số chưa đầy đủ?

Nếu dùng trạng thái hiện tại để xác định mẫu số lịch sử, con số của tháng trước có thể đổi khi người dùng đổi gói hoặc rời tổ chức. Có thể cần lưu trạng thái theo thời gian hoặc công bố rõ báo cáo đang dùng góc nhìn hiện tại.

### 8.3. Thay đổi định nghĩa mà không tạo tăng trưởng giả

Khi cần đổi định nghĩa:

1. Nêu lý do sản phẩm: hành vi cũ không còn đại diện đủ tốt cho giá trị nào?
2. Ghi khác biệt cụ thể về đơn vị, danh tính, cửa sổ và điều kiện.
3. Nếu dữ liệu cho phép, tính hai phiên bản trên cùng một khoảng để hiểu phần chênh lệch do phép đo.
4. Công bố thời điểm chuyển phiên bản, lưu tên và công thức cũ để giải thích lịch sử.
5. Nếu tính lại lịch sử, ghi rõ các kỳ đã được tính lại. Nếu không thể tính lại, đánh dấu điểm gãy trên chuỗi thời gian.
6. Không nối hai phiên bản thành một xu hướng liền mạch rồi quy phần nhảy bậc cho hoạt động ra mắt hoặc thay đổi tính năng.

Ví dụ, thêm `report_viewed` có thể là sửa phép đo hợp lý khi người quản lý nhận giá trị bằng cách đọc báo cáo. Nhưng mức tăng xảy ra chỉ vì thêm điều kiện mới cần được tách khỏi sự thay đổi hành vi thực tế.

## 9. Dùng kết quả để kiểm chứng và ưu tiên

### 9.1. Phân biệt thay đổi hành vi với thay đổi phép đo

Khi chỉ số hoạt động biến động, có thể kiểm tra theo trình tự:

1. Cửa sổ đã hoàn chỉnh chưa, dữ liệu đã chốt chưa?
2. Định nghĩa hoặc phiên bản thu thập có thay đổi không?
3. Khóa định danh, nối tài khoản hoặc quan hệ thành viên có thay đổi không?
4. Biến động nằm ở người mới, người quay lại hay người dùng hiện hữu?
5. Biến động có tập trung ở một phân nhóm hoặc một loại hành vi không?
6. Sau khi loại nguyên nhân đo lường, kết quả gợi ý giả thuyết sản phẩm nào cần kiểm chứng tiếp?

Không phải mọi bước đều cần một hệ thống phức tạp. Điều quan trọng là không đưa ngay một sự dao động của biểu đồ thành kết luận về nhu cầu người dùng hoặc hiệu quả của lộ trình.

### 9.2. Độ phủ, cường độ và kết quả nên được đọc cùng nhau

- **Độ phủ:** có bao nhiêu người hoặc không gian hoạt động?
- **Cường độ:** những đơn vị đó thực hiện bao nhiêu lần, vào bao nhiêu ngày?
- **Kết quả:** họ có hoàn thành mục tiêu tốt hơn, nhận kết quả nhanh hơn hoặc giảm lỗi không?

Nếu số người hoạt động tăng nhưng số không gian hoạt động không tăng, có thể các nhóm hiện hữu đang thu hút thêm thành viên. Nếu tổng sự kiện tăng mà số người không đổi, có thể một nhóm nhỏ dùng sâu hơn. Cả hai đều có thể tốt, nhưng hỗ trợ các quyết định khác nhau.

Đối với một tính năng giúp làm việc nhanh hơn, số lần bấm có thể giảm trong khi kết quả hoàn thành tốt hơn. Nếu định nghĩa hoạt động chỉ thưởng cho số thao tác, nhóm có thể ưu tiên nhầm việc tăng tương tác thay vì giảm công sức cho người dùng.

### 9.3. So sánh cần giữ cùng mặt bằng

Khi so trước và sau một lần ra mắt, phải giữ cùng phiên bản định nghĩa hoặc chỉ rõ phần thay đổi. Đồng thời kiểm tra cùng loại cửa sổ, múi giờ, phạm vi đối tượng và tình trạng dữ liệu.

Ngay cả khi mọi thứ đã nhất quán, chỉ số tăng sau khi ra mắt mới là quan sát theo thời gian. Mùa vụ, tăng trưởng người mới hoặc chiến dịch thu hút có thể cùng tác động. Muốn kết luận nhân quả cần cách kiểm chứng phù hợp; định nghĩa chỉ số tốt là nền tảng, không thay thế thiết kế kiểm chứng.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cộng số người hoạt động từng ngày để gọi là WAU | Một người xuất hiện nhiều ngày nên tổng đo lượt người–ngày, làm phình quy mô người | Hợp tập `user_id` của cả cửa sổ rồi đếm duy nhất. Sai: cộng DAU trong mẫu ra 6 người; đúng: hợp tập ra 4 tài khoản |
| Cộng số người từng không gian thành tổng toàn sản phẩm | Phân nhóm chồng lấn khi một tài khoản thuộc nhiều nhóm; có thể khiến ưu tiên mở rộng bị lệch | Công bố riêng đơn vị cặp và người. Mẫu có 5 cặp nhưng chỉ 4 `user_id` duy nhất |
| Đếm `push_received` hoặc tải nền như hoạt động có giá trị | Tín hiệu hệ thống không chứng minh người dùng chủ động sử dụng; chiến dịch gửi thông báo có thể tạo tăng trưởng giả | Chốt danh sách hành vi cùng điều kiện thành công; tách “đã nhận thông báo” khỏi “đã hoàn thành công việc” |
| Dùng `event_time <= end_time` cho hai ngày liền nhau | Sự kiện ở 00:00 bị nhận vào cả ngày trước và ngày sau | Dùng `start <= event_time < end`; kiểm thử sự kiện đúng ranh giới và chuyển múi giờ trước khi tạo ranh giới ngày |
| So tuần đang chạy với tuần đã đủ bảy ngày, hoặc gọi 28 ngày là tháng lịch | Nhãn che giấu khác biệt phạm vi, khiến thay đổi độ dài bị đọc thành thay đổi hành vi | Ghi rõ hai mốc, loại cửa sổ, múi giờ và độ hoàn chỉnh; chỉ so cùng loại kỳ hoặc công bố so sánh lũy kế tương ứng |
| Dùng giờ nhận để tính ngày rồi chốt ngay sau nửa đêm | Hành vi ngoại tuyến bị chuyển sang ngày sau; lịch sử hoặc báo cáo ra mắt dễ đảo chiều | Tính theo `event_time` đã kiểm tra, theo dõi dữ liệu muộn và gắn nhãn tạm tính tới mốc chốt; ghi riêng `ingest_time` để kiểm tra độ trễ |
| Gộp mọi tài khoản trên cùng thiết bị thành một người | Thiết bị dùng chung không phải bằng chứng đồng nhất danh tính; số người có thể bị đếm thiếu | Chỉ nối bằng quan hệ danh tính đáng tin cậy theo chính sách; nếu chỉ có thiết bị thì đặt nhãn “thiết bị hoạt động”, không gọi “người” |
| Đổi sự kiện đủ điều kiện nhưng giữ nguyên tên và đường xu hướng | Trộn phiên bản làm bước nhảy do phép đo bị quy cho tính năng mới | Tạo v2, tính song song nếu có thể, đánh dấu kỳ áp dụng; tách chênh lệch định nghĩa khỏi chênh lệch hành vi trước khi quyết định lộ trình |

## Bài thực hành

Các bài độc lập, từ tính cơ bản đến thiết kế hợp đồng có ranh giới thời gian. Số liệu chỉ dùng trong từng bài, không cộng với sản phẩm mẫu.

### Bài 1. Hợp tập người trên hai môi trường

**Đầu vào:** Báo cáo theo điện thoại có 80 người hoạt động, báo cáo theo máy tính có 70. Có 30 `user_id` xuất hiện ở cả hai, danh tính được nối đầy đủ. Mỗi tập đã khử trùng riêng, dùng cùng cửa sổ và cùng điều kiện.

**Đầu ra:** Tính số người hoạt động toàn sản phẩm, viết phép tính và giải thích vì sao không dùng tổng đơn giản của hai báo cáo.

### Bài 2. Tỷ lệ ở cấp không gian

**Đầu vào:** Hai không gian A và B đều có quyền dùng tính năng trong cả tuần. A có ba người thực hiện hành vi đủ điều kiện, B không có ai. Định nghĩa là “không gian hoạt động khi có ít nhất một thành viên thực hiện hành vi”.

**Đầu ra:** Ghi tử số, mẫu số, tỷ lệ không gian hoạt động. Giải thích tỷ lệ có tăng không nếu một trong ba người ở A thực hiện 100 lần; chỉ ra một chỉ số riêng có thể ghi nhận thay đổi đó.

### Bài 3. Hành vi và dữ kiện còn thiếu

**Đầu vào:** Trong cùng bảy ngày, có 100 tài khoản nhận thông báo, 40 tài khoản mở ứng dụng và 25 tài khoản hoàn thành công việc. Cả ba tập đã đếm duy nhất, không có thông tin về quan hệ giao nhau. Định nghĩa hoạt động là “hoàn thành ít nhất một công việc”.

**Đầu ra:** Xác định số tài khoản hoạt động. Đánh giá có thể gọi `25/40` là tỷ lệ chuyển đổi từ mở ứng dụng đến hoàn thành không; liệt kê dữ kiện cần bổ sung để đo đúng hành trình đó.

### Bài 4. Thiết kế hợp đồng cho hai cửa sổ dễ nhầm

**Đầu vào:** Một nhóm đặt tên “WAU tuần này” cho cả biểu đồ đếm thứ Hai đến thứ Tư hiện tại và biểu đồ đếm bảy ngày hoàn chỉnh gần nhất. Báo cáo chạy lúc 10:00 thứ Tư, ngày 20/05/2026, theo `Asia/Ho_Chi_Minh`. Cả hai đếm tài khoản bên ngoài theo `user_id`, có ít nhất một `task_completed` thành công trong môi trường thật; dùng `event_time`. Có một sự kiện hợp lệ xảy ra đúng 00:00 ngày 20/05. Quy tắc vận hành giả định: dữ liệu mỗi ngày chốt lúc 12:00 ngày kế tiếp; lịch sử trước ngày 19 đã chốt, dữ liệu ngày 19 chưa nhận đủ.

**Đầu ra:** Viết hai bản định nghĩa ngắn, mỗi bản có tên riêng, khóa đếm, hành vi/phạm vi, khoảng nửa mở, múi giờ, trạng thái hoàn chỉnh và trạng thái dữ liệu tại lúc chạy. Xác định sự kiện 00:00 thuộc cửa sổ nào. Nêu vì sao khác biệt hai biểu đồ chưa chứng minh lỗi hệ thống và mốc sớm nhất cửa sổ bảy ngày có thể chốt nếu dữ liệu đến đủ đúng hạn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** `80 + 70 − 30 = 120` người. Chỉ cộng 80 và 70 sẽ đếm hai lần nhóm dùng cả hai môi trường. Phép tính này dùng được vì bài đã cho đầy đủ tập giao và sự nhất quán định nghĩa.

**Bài 2:** Tử số là 1 không gian hoạt động, mẫu số là 2 không gian đủ điều kiện, nên tỷ lệ là **50%**. Người ở A thực hiện nhiều lần hơn không làm tỷ lệ tăng vì A đã đạt điều kiện và đơn vị là không gian. Có thể theo dõi số hành vi thành công trên mỗi không gian để ghi nhận cường độ riêng.

**Bài 3:** Có **25** tài khoản hoạt động theo định nghĩa đã cho. Không thể suy ra chắc chắn tỷ lệ chuyển đổi từ 40 người mở đến 25 người hoàn thành vì chưa biết bao nhiêu người hoàn thành thuộc tập 40 người mở, cũng chưa biết thứ tự và phạm vi hành trình. `25/40` chỉ là thương của hai tổng số đã cho. Cần cùng khóa danh tính, tập bắt đầu bằng mở ứng dụng, dấu thời gian mở và hoàn thành, điều kiện hoàn thành sau mở cùng thời hạn chuyển đổi đã chọn để tính đúng tử số của hành trình.

**Bài 4:** Có thể bàn giao hai định nghĩa như sau:

| Thành phần | Tuần lịch lũy kế tới 10:00 ngày 20/05 | Hoạt động bảy ngày hoàn chỉnh kết thúc đầu ngày 20/05 |
|---|---|---|
| Khóa đếm | Đếm duy nhất `user_id` | Đếm duy nhất `user_id` |
| Hành vi / phạm vi | Ít nhất một `task_completed` thành công; tài khoản bên ngoài, môi trường thật | Cùng điều kiện của biểu đồ tuần lịch |
| Khoảng theo `event_time` | `[18/05/2026 00:00, 20/05/2026 10:00)` | `[13/05/2026 00:00, 20/05/2026 00:00)` |
| Múi giờ | `Asia/Ho_Chi_Minh` | `Asia/Ho_Chi_Minh` |
| Kỳ đã hoàn chỉnh? | Chưa, tuần lịch và ngày 20 đang chạy | Có, đủ bảy ngày lịch đã kết thúc |
| Dữ liệu đã chốt? | Chưa; ít nhất ngày 19 chưa đủ và ngày 20 đang chạy | Chưa; ngày 19 phải chờ tới mốc chốt |
| Sự kiện 20/05 00:00 | Được tính | Không tính vì đúng mốc cuối bị loại |

Hai biểu đồ khác cửa sổ và độ hoàn chỉnh nên có thể cùng tính đúng nhưng chưa đo cùng chỉ số. Cửa sổ bảy ngày sớm nhất chốt lúc **12:00 ngày 20/05/2026**, với điều kiện dữ liệu ngày 19 đến đủ theo quy tắc; kỳ đã kết thúc không đồng nghĩa dữ liệu đã chốt. Nếu tiếp tục thiếu dữ liệu sau mốc đó, phải giữ cảnh báo thay vì tuyên bố đã chốt máy móc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một người hoàn thành 30 công việc không nhất thiết đóng góp 30 vào số người hoạt động?
2. “Bảy ngày địa phương hoàn chỉnh” và “168 giờ gần nhất” có luôn tương đương không? Vì sao cần ghi múi giờ?
3. Khi không có đơn vị nào đủ điều kiện ở mẫu số, vì sao không nên tự hiển thị tỷ lệ hoạt động là 0%?
4. Khử lặp theo `event_id` và đếm duy nhất theo `user_id` giải quyết hai vấn đề gì khác nhau? Khi tăng ngưỡng hoạt động lên ba lần thì lỗi gửi lặp gây hậu quả gì?
5. Nếu thêm một hành vi mới vào định nghĩa hoạt động rồi tính lại lịch sử, chỉ số tăng chứng minh được điều gì và chưa chứng minh được điều gì?
6. Có thể gộp hai tài khoản chỉ vì cùng `device_id` không? Nếu chưa nối được danh tính đáng tin cậy, nên công bố nhãn gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Sự kiện khác đơn vị.** 30 công việc đo khối lượng hành vi; nếu cùng một `user_id` trong cùng cửa sổ và ngưỡng chỉ cần một lần, số người hoạt động chỉ tăng 1. Cần xác định khóa gộp trước khi diễn giải tổng.
2. **Không luôn tương đương.** Cửa sổ 168 giờ có thể cắt ngang hai ngày, còn bảy ngày hoàn chỉnh bám ranh giới lịch; ở vùng đổi giờ mùa hè tổng thời lượng bảy ngày lịch còn có thể khác 168 giờ. Múi giờ quyết định mốc đầu và cuối nên là một phần của công thức.
3. **Tỷ lệ không xác định vì chia cho 0.** Hiển thị 0% dễ bị đọc thành có cơ hội sử dụng nhưng không ai dùng. Nên ghi “không xác định”, kèm mẫu số 0, và phân biệt với trường hợp dữ liệu mẫu số bị thiếu.
4. **`event_id` loại bản gửi lại của cùng một lần xảy ra; `user_id` gom nhiều lần hoặc nhiều thiết bị về một tài khoản.** Với ngưỡng ba lần, một sự kiện bị gửi ba lần có thể khiến người chưa đạt điều kiện bị đánh dấu hoạt động. Vì vậy phải khử sự kiện trùng trước khi đếm số lần đạt ngưỡng.
5. **Nó cho thấy tác động của thay đổi quy tắc trên tập dữ liệu.** Chưa chứng minh thêm người nhận giá trị hay lần ra mắt gây tăng trưởng. Cần phiên bản mới, so song song cùng cửa sổ và công bố các kỳ được tính lại để tách tác động phép đo khỏi hành vi.
6. **Không chỉ dựa vào thiết bị.** Một thiết bị có thể được nhiều người dùng chung, nên gộp như vậy có thể đếm thiếu. Nếu chỉ có khóa thiết bị thì ghi “thiết bị hoạt động”; nếu đã có `user_id` nhưng chưa nối các tài khoản ngoài đời, ghi “tài khoản đăng nhập hoạt động” và nêu giới hạn.

</details>

## Checklist nghiệm thu

- [ ] Ghi quyết định sản phẩm mà chỉ số sẽ hỗ trợ và đối tượng nhận giá trị, không chỉ ghi tên DAU/WAU/MAU.
- [ ] Chốt đơn vị cùng khóa duy nhất; kiểm thử một người ở hai thiết bị và hai không gian cho ra đúng số người, số cặp riêng.
- [ ] Liệt kê tập hành vi, ngưỡng và điều kiện thành công; bản ghi nhận thông báo hoặc tải nền không vô tình đạt điều kiện.
- [ ] Xác định phạm vi môi trường và nhóm bị loại; tài khoản nội bộ, thử nghiệm, tự động hóa có kết quả kiểm thử rõ ràng.
- [ ] Ghi hai mốc đầu–cuối, loại cửa sổ, múi giờ và quy tắc nửa mở; sự kiện đúng mốc cuối chỉ vào kỳ kế tiếp.
- [ ] Quy định danh tính ẩn danh, tài khoản dùng chung thiết bị và quan hệ thành viên theo thời gian; không tự gán lịch sử theo thành viên hiện tại.
- [ ] Khử gửi lặp theo khóa sự kiện trước ngưỡng số lần; đếm duy nhất theo đơn vị trên toàn cửa sổ thay vì cộng các nhóm chồng lấn.
- [ ] Ghi chính sách `event_time`, thời điểm cập nhật, dữ liệu muộn, mốc chốt và cách sửa sau chốt; phân biệt kỳ hoàn chỉnh với dữ liệu hoàn chỉnh.
- [ ] Với tỷ lệ, chứng minh tử số thuộc mẫu số cùng đơn vị và thời điểm đủ điều kiện; có nhãn riêng cho mẫu số 0 hoặc dữ liệu thiếu.
- [ ] Trước khi so sánh, xác nhận cùng phiên bản, độ dài và độ hoàn chỉnh; thay đổi định nghĩa có ngày áp dụng và chú thích tính lại lịch sử.
- [ ] Người quản lý sản phẩm và người phụ trách dữ liệu cùng tính lại được bộ mẫu, gồm kết quả 4 tài khoản / 3 không gian / 5 cặp và nhánh dữ liệu đến muộn.

## Tổng kết

Một định nghĩa người dùng hoạt động có thể tái lập cần nói rõ **đơn vị, khóa duy nhất, đối tượng đủ điều kiện, hành vi, ngưỡng, cửa sổ, múi giờ, thời điểm dữ liệu và cách xử lý ngoại lệ**.

Trước khi dùng số liệu cho quyết định sản phẩm, hãy hoàn thành câu sau:

> Chúng ta đếm duy nhất ______ theo khóa ______, trong khoảng ______ theo múi giờ ______, nếu có ______; loại ______; dữ liệu được coi là đã chốt khi ______.

Nếu hai người có thể điền khác nhau mà vẫn tin rằng đang nói về cùng một chỉ số, nhóm chưa có nền tảng đo lường đủ rõ để đọc tăng trưởng, đánh giá ra mắt hoặc điều chỉnh lộ trình một cách nhất quán.

## Tài liệu tham khảo

1. [Amplitude Docs: Edit event and property details, mục Set an event’s activity status](https://www.amplitude.com/docs/data/edit-event-and-property-details)  
   Tra cứu cách công cụ phân biệt sự kiện hoạt động và không hoạt động, cùng ảnh hưởng lên số người hoạt động và lịch sử khi thay đổi trạng thái. Đây là cách triển khai của Amplitude, không phải định nghĩa giá trị dùng chung cho mọi sản phẩm.
2. [Amplitude Docs: Event Segmentation FAQ](https://www.amplitude.com/docs/analytics/charts/event-segmentation/faq)  
   Tra cứu cửa sổ trượt đếm người duy nhất và lựa chọn phân tích theo tài khoản thay cho người; dùng để kiểm tra cấu hình công cụ có khớp hợp đồng đo lường không.
3. [IANA: Time Zone Database](https://www.iana.org/time-zones)  
   Tra cứu cơ sở dữ liệu quy tắc múi giờ, độ lệch UTC và đổi giờ mùa hè để xác định đúng ranh giới ngày địa phương thay vì mặc định ngày nào cũng dài 24 giờ.
