# Kiểm tra tính đúng đắn, tính dễ đọc và quy ước mô hình hóa

Một mô hình BPMN cần đúng ý nghĩa trước khi được dùng để xác nhận yêu cầu, thiết kế thay đổi hoặc nghiệm thu. Việc các hình được nối với nhau và công cụ không báo lỗi chưa chứng minh quy trình đi đúng quy tắc nghiệp vụ. Ngược lại, một mô hình có logic phù hợp nhưng tên gọi mơ hồ hoặc bố cục khó theo dõi vẫn dễ làm các bên hiểu khác nhau.

BA cần kiểm tra mô hình theo nhiều lớp: ký pháp và cấu trúc, hành vi luồng, quy tắc nghiệp vụ, phạm vi và bằng chứng, rồi tới khả năng đọc và quy ước của nhóm. Mỗi phát hiện phải chỉ ra vị trí, điều kiện tái hiện, ảnh hưởng và căn cứ; không dừng ở nhận xét “hình này chưa đẹp” hoặc “quy trình có vẻ sai”.

Bài học hướng dẫn cách tổ chức việc kiểm tra đó. Ví dụ xuyên suốt là mô hình phân luồng phiếu giả lập, trong đó số tiền, chứng từ và ngưỡng duyệt phải được kiểm tra đúng thứ tự. Các quy ước trình bày được đề xuất trong bài là lựa chọn làm việc cần thống nhất, không phải toàn bộ đều là yêu cầu bắt buộc của BPMN.

## 1. Xác định đang kiểm tra điều gì

Có ít nhất năm lớp câu hỏi khác nhau:

| Lớp kiểm tra | Câu hỏi chính | Ví dụ phát hiện |
|---|---|---|
| Ký pháp và cấu trúc | Phần tử và đường nối có được dùng đúng vai trò không? | End event có sequence flow đi ra; sequence flow xuyên pool |
| Hành vi luồng | Khi một trường hợp chạy, token chờ, tách, nhập và kết thúc thế nào? | Nhánh loại trừ đi vào parallel join rồi chờ nhánh không bao giờ được kích hoạt |
| Nghiệp vụ | Điều kiện và kết quả có đúng quy tắc đã xác nhận không? | Phiếu 20 triệu bị đưa tới trưởng bộ phận |
| Phạm vi và bằng chứng | Mô hình đang mô tả hiện trạng, quy tắc hay phương án tương lai? | Dùng một nhánh đề xuất như thể đã xảy ra trong As-Is |
| Khả năng đọc và quy ước | Người đọc có hiểu nhất quán, tìm được đường đi và truy vết được không? | Tác vụ tên “Xử lý”; nhánh không có điều kiện; không rõ phiên bản |

Một mô hình có thể đạt lớp đầu nhưng chưa đạt lớp sau. Ví dụ hai nhánh `< 20.000.000` và `>= 20.000.000` có thể được vẽ đúng ký pháp nhưng vẫn sai nếu đặt quyết định chọn cấp trước việc kiểm tra chứng từ.

Cũng cần phân biệt ba nguồn yêu cầu:

- **Ngữ nghĩa BPMN:** ý nghĩa của phần tử và loại luồng.
- **Quy tắc nghiệp vụ:** điều kiện và hành vi được cung cấp hoặc xác nhận cho tình huống.
- **Quy ước của nhóm:** cách đặt tên, bố trí, dùng màu, quản lý phiên bản và định danh.

Không báo một sở thích bố cục là lỗi BPMN. Không dùng lý do “quy ước của nhóm” để làm sai ý nghĩa của ký pháp hoặc thay đổi ngưỡng nghiệp vụ.

## 2. Chuẩn bị căn cứ trước khi kiểm tra

Trước buổi review, cần biết mô hình nào được xem xét và người đọc đang kỳ vọng điều gì. Một bản ghi ngắn có thể gồm:

| Thông tin | Mục đích |
|---|---|
| Tên/mã mô hình và phiên bản | Tránh nhận xét nhầm bản hoặc trộn các thay đổi |
| Mục đích và người đọc | Xác định mức chi tiết nào là đủ |
| Điểm bắt đầu, kết thúc và đơn vị trường hợp | Biết một lượt chạy đại diện cho điều gì |
| Góc nhìn As-Is hoặc To-Be | Phân biệt quan sát với đề xuất |
| Nguồn quy tắc, dữ liệu và người xác nhận | Có căn cứ để đánh giá đúng/sai |
| Giả định và câu hỏi còn mở | Tránh biến điều chưa biết thành chính sách |
| Quy ước áp dụng | Biết yêu cầu nào là lựa chọn của dự án |

Ví dụ “một phiếu” và “một lượt gửi phiếu” có thể là hai đơn vị khác nhau. Một phiếu có thể được trả bổ sung rồi gửi lại nhiều lần. Nếu mô hình theo từng lượt nhưng chỉ số đếm theo phiếu xuyên suốt, phải có cách liên kết và định nghĩa rõ, không tự coi hai đơn vị là một.

Đối với As-Is, căn cứ có thể là quan sát, nhật ký và xác nhận của người thực hiện trong phạm vi cụ thể. Đối với To-Be, căn cứ có thể là yêu cầu thay đổi, quy tắc và quyết định thiết kế đã được xác nhận. Không vẽ lại hiện trạng cho đúng mong muốn rồi dùng hình đã sửa làm bằng chứng rằng hoạt động thực tế tuân thủ.

## 3. Kiểm tra ký pháp và cấu trúc

### 3.1. Event và task

Một số câu hỏi cơ bản:

- Start event có đang bị nối sequence flow đi vào không?
- End event có sequence flow đi ra không?
- Intermediate event trên luồng có điểm vào/ra phù hợp với vai trò của nó không?
- Boundary event có gắn trên task hoặc subprocess phù hợp, thay vì đặt lơ lửng hoặc gắn lên gateway không?
- Nhãn event có mô tả điều xảy ra hoặc kết quả, còn task có mô tả công việc không?
- Có phần tử nào bị rời khỏi đường đi có chủ đích mà không có giải thích không?

Không áp dụng một quy tắc máy móc rằng mọi hình tròn đều phải có một luồng vào và một luồng ra. Start, end, intermediate trên luồng và boundary event có quy tắc kết nối khác nhau.

Task “Kiểm tra số tiền” là công việc. Gateway “Số tiền hợp lệ?” chọn đường theo kết quả. Nếu chỉ có gateway mà không rõ dữ liệu/kết quả đến từ đâu, cần làm rõ hành vi kiểm tra ở mức chi tiết phù hợp; không mặc nhiên xem gateway là người hoặc hệ thống thực hiện mọi việc bên trong.

### 3.2. Pool, lane và luồng nối

Sequence flow mô tả thứ tự điều khiển trong một process, có thể đi qua lane của process đó nhưng không xuyên pool. Message flow mô tả trao đổi giữa participant ở các pool khác nhau, không dùng để chuyển việc giữa hai lane trong cùng process.

Các lỗi cần kiểm tra gồm:

| Dấu hiệu | Vì sao cần xem lại? |
|---|---|
| Sequence flow từ pool người gửi tới task ở pool xử lý | Đã biến trao đổi giữa participant thành một luồng điều khiển chung |
| Message flow giữa lane kiểm tra và lane phân công trong cùng pool | Đã nhầm phân chia trách nhiệm nội bộ với trao đổi liên participant |
| Mỗi phòng ban đều là pool nhưng không giải thích được ranh giới | Có thể đang chọn participant chỉ theo sơ đồ tổ chức |
| Message flow nối vào gateway để “gửi điều kiện” | Chưa thể hiện phần tử nhận thông điệp phù hợp |
| Black-box pool bị ghi thêm các bước chưa được khảo sát | Đang đưa giả định nội bộ vào như dữ kiện |

Tên pool/lane phải giúp người đọc hiểu nó biểu diễn bên nào hoặc cách phân chia nào. Nếu chưa xác nhận trách nhiệm thực hiện, ghi câu hỏi cần làm rõ thay vì tự gán một ứng dụng hoặc phòng ban.

### 3.3. Subprocess và phạm vi

Khi mở một subprocess để xem chi tiết, kiểm tra đầu vào, đầu ra và kết quả có nhất quán với mô hình cha không. Ví dụ mô hình cha nói “Kiểm tra và phân luồng” nhưng subprocess chỉ kiểm tra tiền rồi kết thúc thì chưa đủ căn cứ cho kết quả “Đã phân công”.

Boundary event gắn vào subprocess có thể tác động tới các hoạt động bên trong phạm vi đó. Không di chuyển boundary sang một subprocess lớn hơn chỉ để hình gọn nếu điều đó làm thay đổi những công việc bị ngắt.

## 4. Kiểm tra hành vi bằng cách đi theo token

Token là cách suy nghĩ về tiến trình điều khiển của một instance; nó không đồng nghĩa phiếu dữ liệu hoặc một thông điệp mạng. Với mỗi trường hợp thử, hãy lần theo đường đi để biết chỗ nào được kích hoạt, chỗ nào đang chờ và điều gì làm nó tiếp tục.

### 4.1. Nhánh loại trừ phải có điều kiện rõ

Với exclusive gateway dùng để chọn theo dữ liệu, kiểm tra:

- Điều kiện có được mô tả bằng cùng đơn vị và kiểu giá trị không?
- Có trường hợp thuộc nhiều nhánh do điều kiện chồng lấn không?
- Có trường hợp hợp lệ không thuộc nhánh nào không?
- Nếu dùng nhánh mặc định, ý nghĩa của nó đã được xác nhận chưa?
- Giá trị chưa biết hoặc chưa đọc được có bị mặc định thành một giá trị hợp lệ không?

Ví dụ `<= 20.000.000` và `>= 20.000.000` chồng lấn tại 20 triệu. Ví dụ `< 20.000.000` và `> 20.000.000` bỏ sót đúng mốc đó. Điều kiện `< 20.000.000` và `>= 20.000.000` chỉ là phân chia phù hợp khi dữ liệu đã vượt qua kiểm tra số nguyên dương và hồ sơ đã đầy đủ.

### 4.2. Kiểm tra nhầm đồng bộ

Giả sử một exclusive gateway chọn đúng một trong hai tác vụ “Phân công trưởng bộ phận” hoặc “Phân công giám đốc”. Nếu sau đó đặt parallel gateway nhập hai nhánh với ý “gộp lại”, gateway nhập sẽ chờ luồng cần thiết từ các nhánh vào trong tình huống này, trong khi một nhánh không được kích hoạt. Với giả định một lượt chỉ đi một nhánh, mô hình có nguy cơ bị kẹt tại điểm nhập.

Một cách sửa phù hợp cho hai đường loại trừ là dùng cách hội tụ không đòi đồng bộ cả hai hoặc kết thúc từng đường riêng, tùy kết quả cần trình bày.

Chiều ngược lại cũng cần kiểm tra: nếu hai tác vụ thật sự chạy song song và yêu cầu chỉ được tổng hợp một lần sau khi cả hai xong, dùng exclusive merge không tự đồng bộ chúng. Luồng sau điểm nhập có thể được kích hoạt theo các lần token tới, không đáp ứng yêu cầu tổng hợp một lần sau tất cả.

Không suy ra một quy tắc cứng rằng mọi gateway tách luôn phải có gateway nhập cùng loại. Các nhánh có thể kết thúc khác nhau hoặc được tổ chức theo cấu trúc khác. Cần kiểm tra hành vi mong muốn, không chỉ tìm hình đối xứng.

### 4.3. Chờ, vòng lặp và kết thúc

Một vòng lặp không tự động là lỗi. Trả bổ sung rồi nhận bản gửi lại có thể là hành vi được yêu cầu. Cần hỏi:

- Điều gì làm vòng lặp tiếp tục hoặc kết thúc?
- Có quay lại đúng điểm kiểm tra không?
- Nếu bản gửi lại thay đổi số tiền, có kiểm tra lại tiền trước không?
- Có đang tạo tác động lặp như gửi hai lần hoặc phân công hai lần ngoài ý muốn không?
- Điểm chờ có sự kiện tiếp tục và khóa tương quan rõ không?

Một none end kết thúc đường đi tới nó; nếu còn nhánh khác hoạt động thì chưa thể kết luận toàn bộ process đã xong. Terminate end tác động khác và chỉ nên dùng khi thực sự cần chấm dứt phạm vi liên quan. Không dùng terminate như một cách làm hình kết thúc “mạnh” hơn.

Đối với quy trình một lượt phân luồng của bài này, mỗi đường cần có kết quả giải thích được. Nếu có chờ kéo dài có chủ đích, phải mô tả điều đang được chờ. Không gắn nhãn “chờ” để che một đường đi không bao giờ có điều kiện tiếp tục.

## 5. Đối chiếu với quy tắc nghiệp vụ và trường hợp biên

Tình huống giả lập của bài có các quy tắc bắt buộc:

1. Kiểm tra số tiền trước; số tiền phải là số nguyên dương.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, hành vi cụ thể khi số tiền sai hoặc quyết định phê duyệt cuối cùng. Đừng thêm các nội dung đó vào tiêu chí kiểm tra như thể đã được cung cấp.

Có thể lập ma trận kiểm tra trước khi walkthrough:

| Mã ca | Số tiền, đơn vị đồng | Chứng từ | Kết quả tối thiểu cần đúng |
|---|---:|---|---|
| T01 | 0 | Chưa cần kiểm tra | Không đi tới kiểm tra chứng từ/chọn cấp như một phiếu hợp lệ; cách xử lý lỗi cần xác nhận |
| T02 | -1 | Chưa cần kiểm tra | Không chọn cấp |
| T03 | 1,5 | Chưa cần kiểm tra | Không chọn cấp vì không phải số nguyên |
| T04 | 1 | Thiếu | Trả bổ sung trước chọn cấp |
| T05 | 19.999.999 | Đủ | Trưởng bộ phận |
| T06 | 20.000.000 | Đủ | Giám đốc |
| T07 | 25.000.000 | Thiếu | Trả bổ sung, chưa chọn giám đốc |
| T08 | 25.000.000 | Đủ | Giám đốc |

Trong bảng, 1,5 là một giá trị số thập phân; không phải quy định cách hệ thống phân tích chuỗi nhập liệu. Nếu số tiền bị thiếu hoặc không đọc được, cần đặc tả cách xử lý đầu vào chưa xác định. Không tự chuyển thành 0 hoặc coi là đủ điều kiện.

Với mỗi ca, ghi đường đi dự kiến rồi lần theo mô hình. Nếu gặp lỗi cấu trúc hoặc điểm kẹt trước khi tới kết quả, ghi đúng điểm thất bại đầu tiên. Không bỏ qua điểm kẹt để giả vờ mô hình đã chạy tới cuối.

## 6. Kiểm tra khả năng đọc

Dễ đọc không chỉ là ít phần tử. Một mô hình quá gộp có thể che điều kiện quan trọng; một mô hình quá chi tiết có thể khiến người đọc không tìm được câu trả lời.

### 6.1. Tên gọi có ý nghĩa

| Tên mơ hồ | Tên rõ hơn khi đúng phạm vi | Lý do |
|---|---|---|
| Xử lý | Kiểm tra số tiền | Nêu được công việc cụ thể |
| Kiểm tra | Kiểm tra chứng từ | Nêu rõ đối tượng |
| OK? | Số tiền là số nguyên dương? | Người đọc biết điều kiện được đánh giá |
| Nhánh 1 / Nhánh 2 | Dưới 20.000.000 đồng / Từ 20.000.000 đồng | Hiện rõ mốc và đơn vị |
| Hoàn tất | Đã phân công giám đốc | Không nhầm phân công với phê duyệt |

Tên gateway có thể ở dạng câu hỏi, còn nhánh mang điều kiện hoặc câu trả lời rõ. Nếu câu hỏi đã rất cụ thể, nhãn Có/Không có thể phù hợp; nếu không, cần điều kiện đầy đủ. Không để người đọc phải suy từ vị trí trên/dưới của mũi tên.

### 6.2. Bố cục giúp theo dõi đường đi

Có thể thống nhất một hướng đọc chính, giảm đường cắt, giữ nhãn gần đường tương ứng và chia phần quá sâu thành subprocess. Đây là lựa chọn trình bày, không phải quy tắc rằng mọi mô hình BPMN bắt buộc phải đi từ trái sang phải.

Khi xem lại bố cục, hãy kiểm tra:

- Có thể tìm start và các kết quả end mà không dò từng đường không?
- Đường trả bổ sung có bị che sau một đường cắt hoặc tên nhánh không?
- Các nhãn số tiền có đọc được ở kích thước sử dụng thực tế không?
- Phần chi tiết có cùng mức trừu tượng, hay đang trộn một chặng lớn với thao tác nhấp chuột?
- Màu sắc có chỉ là hỗ trợ, hay là cách duy nhất phân biệt đúng/sai hoặc loại phần tử?
- Bản xuất hoặc bản in có giữ được ký hiệu và nhãn quan trọng không?

Màu có thể hỗ trợ thảo luận, nhưng phải có nhãn/ký pháp để người đọc vẫn hiểu khi không phân biệt màu. Không dùng màu đỏ thay cho việc chỉ rõ loại sự kiện hoặc điều kiện nhánh.

### 6.3. Thử bằng người đọc dự kiến

Một phép thử hữu ích là đưa mô hình cho người đọc đúng đối tượng rồi yêu cầu họ lần theo một trường hợp cụ thể. Nếu hai người suy ra hai đường khác nhau từ cùng dữ liệu, cần tìm nguyên nhân: nhãn, điều kiện, ký hiệu hay kiến thức nền còn thiếu.

Hỏi “anh/chị có hiểu không?” thường ít giá trị hơn “phiếu 20 triệu, đủ chứng từ đi đâu?” hoặc “phiếu 25 triệu, thiếu chứng từ dừng ở đâu trước khi chọn cấp?”. Người đọc cần giải thích được bằng phần thể hiện trên mô hình.

## 7. Thống nhất quy ước mô hình hóa có thể áp dụng được

Quy ước nên đủ cụ thể để người khác dùng và kiểm tra, nhưng không cứng nhắc đến mức làm méo nghiệp vụ.

Một bộ quy ước làm việc có thể gồm:

| Nội dung | Ví dụ quy ước đề xuất | Lưu ý |
|---|---|---|
| Tên tác vụ | Động từ + đối tượng | Không áp dụng máy móc để đổi mất thuật ngữ nghiệp vụ đã thống nhất |
| Tên event | Trigger hoặc kết quả trong phạm vi | Không gọi “Đã duyệt” khi mới phân công |
| Gateway | Câu hỏi rõ; nhánh có điều kiện/câu trả lời nhất quán | Đơn vị và biên phải rõ |
| Pool/lane | Tên participant/vai trò theo ranh giới đã xác nhận | Không tự suy quyền hạn từ tên |
| Định danh phần tử | Mã ổn định để truy vết phát hiện và yêu cầu | Không cần nhét mọi mã vào nhãn hiển thị nếu làm khó đọc |
| Phiên bản | Ghi phiên bản, ngày, phạm vi và trạng thái xác nhận | Phân biệt bản nháp và bản đã được xác nhận trong phạm vi cụ thể |
| Bố cục | Chọn hướng đọc chính, hạn chế đường cắt khi có thể | Là quy ước trình bày, không thay đổi ngữ nghĩa |
| Liên kết ngoài | Dùng mã quy tắc, bảng quyết định hoặc đặc tả message có phiên bản | Tránh sao chép cùng quy tắc ở nhiều nơi rồi lệch nhau |

Ví dụ ngưỡng duyệt có thể được quản lý trong bảng quy tắc hoặc DMN khi phù hợp, còn BPMN thể hiện thứ tự gọi quyết định sau khi tiền và chứng từ đã đạt. Khi liên kết, cần kiểm tra đầu vào, kết quả và phiên bản, không chỉ đặt một dòng chữ “xem DMN”.

Quy ước cũng cần cho biết ai xác nhận nội dung nào. Một người có thể xác nhận thao tác của mình nhưng không có đủ căn cứ xác nhận quyền duyệt thay hay chính sách toàn tổ chức. Nếu chưa biết người có quyền quyết định, ghi câu hỏi cần giải quyết thay vì tự gán.

## 8. Ghi nhận phát hiện để người khác sửa được

Một phát hiện có ích cần đủ cụ thể để người khác tái hiện và kiểm tra lại. Có thể dùng cấu trúc:

> Tại **phần tử/đường đi**, với **dữ liệu hoặc điều kiện**, mô hình hiện cho thấy **hành vi quan sát được**. Theo **căn cứ**, cần có **kết quả khác**. Ảnh hưởng là **gì**, và nội dung cần sửa/làm rõ là **gì**.

Ví dụ:

| Trường | Nội dung minh họa |
|---|---|
| Mã phát hiện | F-20M |
| Vị trí | Gateway chọn cấp, nhánh `<= 20.000.000` |
| Điều kiện tái hiện | Tiền 20.000.000 đồng, hợp lệ, đủ chứng từ |
| Hành vi trên mô hình | Chọn trưởng bộ phận |
| Căn cứ | Quy tắc bài tập: từ 20 triệu do giám đốc duyệt |
| Ảnh hưởng | Phân sai cấp ở đúng mốc biên |
| Hướng xử lý | Đổi điều kiện để dưới 20 triệu và từ 20 triệu không chồng lấn/bỏ sót |
| Bằng chứng xác nhận lại | Ca T06 đi tới giám đốc sau khi sửa |

Có thể phân loại phát hiện theo ảnh hưởng để ưu tiên xử lý: làm sai hành vi nghiệp vụ, làm kẹt/nhân luồng, làm thiếu căn cứ hoặc làm khó đọc. Đây là cách tổ chức review đề xuất, không phải một chính sách mức độ lỗi bắt buộc cho mọi dự án.

Nếu chưa có căn cứ, ghi “cần xác nhận” thay vì kết luận mô hình sai. Ví dụ không biết ai kiểm tra chứng từ là khoảng trống khảo sát; nó khác với trường hợp đề bài đã nói rõ thứ tự mà mô hình làm ngược.

## 9. Bài thực hành: tìm lỗi trong một bản thảo

### Đề bài

Giữ các quy tắc tại phần 5. Bản thảo giả lập có những đặc điểm sau:

1. Pool “Người gửi” nối một sequence flow trực tiếp tới task “Xử lý” trong pool “Bên xử lý”.
2. “Xử lý” đi tới gateway chọn cấp ngay, chưa có bước kiểm tra số tiền là số nguyên dương.
3. Nhánh `<= 20.000.000` đi tới trưởng bộ phận; nhánh `> 20.000.000` đi tới giám đốc.
4. Hai nhánh loại trừ được nhập bằng một parallel gateway, sau đó mới kiểm tra chứng từ.
5. Nếu thiếu chứng từ, task “Trả bổ sung” đi tới end “Đã duyệt”, rồi từ end có sequence flow tới “Nhận bổ sung”.
6. Một chú thích ghi “mô hình As-Is”, nhưng người lập xác nhận các bước là phương án mong muốn chưa được quan sát.
7. Các nhánh được phân biệt chỉ bằng màu đỏ/xanh, không có nhãn điều kiện tại chỗ.
8. Không có thông tin phiên bản, phạm vi một phiếu hay một lượt, nguồn quy tắc hoặc giả định.

Hãy thực hiện:

- Phân loại từng vấn đề theo lớp kiểm tra; một vấn đề có thể tác động nhiều lớp.
- Chọn ít nhất ba phát hiện và viết đủ điều kiện tái hiện, căn cứ, ảnh hưởng và đề xuất sửa/làm rõ.
- Dùng T01, T06 và T07 để chỉ ra điểm sai đầu tiên có thể xác định; không giả vờ đi qua parallel join đang kẹt để tới end.
- Đề xuất một luồng đúng quy tắc, kèm phần chưa đủ dữ kiện cần đánh dấu giả định.
- Nêu hai cải thiện giúp người thực hiện đọc được mô hình mà không phải biết trước câu trả lời.

Dữ liệu vận hành giả lập dưới đây là một tập quan sát độc lập để thực hành kiểm tra định nghĩa chỉ số. Nó không được tuyên bố là kết quả chạy của bản thảo đang có lỗi cấu trúc nói trên. Mỗi dòng là một lượt khác nhau; thời điểm trong cùng ngày, cùng múi giờ. Dữ liệu lần phân công đầu tiên của các lượt được liệt kê được giả định đầy đủ. Mốc chốt 10:00; số tiền có đơn vị đồng; dấu “—” không phải 0.

| Lượt | Số tiền | Chứng từ/kết quả | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| Q01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:07 |
| Q02 | 20.000.000 | Đủ | Giám đốc | 09:10 | 09:23 |
| Q03 | 0 | Dừng trước chọn cấp | — | — | — |
| Q04 | 25.000.000 | Thiếu; trả trước chọn cấp | — | — | — |
| Q05 | 25.000.000 | Đủ; phân sai rồi được chuyển lại | Trưởng bộ phận | 09:20 | 09:40 |
| Q06 | 18.000.000 | Đủ; xác nhận còn chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:45 | — |

Không có mốc đúng cấp bắt đầu sau chuyển lại của Q05.

Với tập này, sử dụng định nghĩa:

> Sai cấp lần đầu = số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên trong tập.

> Chờ sau phân công = thời điểm người nhận lần đầu bắt đầu xử lý − thời điểm phân công lần đầu, chỉ tính thời gian hoàn tất khi đã có mốc bắt đầu.

Tính hai chỉ số, báo riêng tuổi chờ mở của Q06 và nêu kết luận chưa được phép đưa ra về Q05.

### Gợi ý tự đối chiếu: lỗi bản thảo

| Đặc điểm | Phát hiện chính | Hướng xử lý |
|---|---|---|
| 1 | Sai ranh giới sequence flow giữa pool | Dùng trao đổi message và phần tử nhận phù hợp; sequence flow ở trong process |
| 2 | Thiếu kiểm tra đầu vào và chọn cấp quá sớm | Kiểm tra tiền trước, rồi chứng từ, rồi mới chọn cấp |
| 3 | Sai mốc 20 triệu | Dùng dưới 20 triệu và từ 20 triệu sau khi đã đạt điều kiện |
| 4 | Sai ý nghĩa đồng bộ, đồng thời kiểm tra chứng từ quá muộn | Không dùng parallel join để chờ hai nhánh loại trừ; chuyển kiểm tra chứng từ trước chọn cấp |
| 5 | End có luồng đi ra; tên kết quả vượt phạm vi | Chọn kết thúc lượt hoặc giữ instance chờ; đặt tên đúng kết quả, không nối ra từ end |
| 6 | Nhầm As-Is với phương án tương lai | Ghi đúng góc nhìn và nguồn, khảo sát trước khi tuyên bố As-Is |
| 7 | Người đọc không xác định được điều kiện bằng ký pháp/nhãn | Thêm nhãn điều kiện, không dùng màu như thông tin duy nhất |
| 8 | Thiếu khả năng truy vết và ranh giới xác nhận | Bổ sung thông tin mô hình, nguồn và giả định |

Với T01, bản thảo chưa kiểm tra tiền đã tới chọn cấp nên sai ngay ở thứ tự và điều kiện được phép đi tiếp. Với T06, mốc 20 triệu bị đưa tới trưởng bộ phận. Với T07, chưa kiểm tra chứng từ đã chọn giám đốc. Ngoài ra, parallel join sau hai nhánh loại trừ có thể chặn việc đi tiếp trong giả định chỉ một nhánh được kích hoạt. Không dùng một đường chạy tưởng tượng bỏ qua điểm đó để kết luận end nào sẽ đạt.

### Gợi ý tự đối chiếu: luồng đề xuất

Một luồng dự thảo phù hợp với quy tắc có thể là:

```text
Nhận lượt gửi phiếu
  → Kiểm tra số tiền
  → Số tiền là số nguyên dương?
      Không: không chọn cấp; cách xử lý cụ thể cần xác nhận
      Có: Kiểm tra chứng từ
          → Đủ chứng từ?
              Không: Trả bổ sung trước chọn cấp
              Có: Số tiền dưới 20.000.000 đồng?
                  Có: Phân công trưởng bộ phận
                  Không: Phân công giám đốc
```

Đây là mô tả logic để chuẩn bị vẽ, không phải sơ đồ BPMN hoàn chỉnh. Khi chuyển sang ký pháp, cần xác nhận trigger, phần tử nhận message nếu có, trách nhiệm và phạm vi kết thúc.

Nếu chọn kết thúc mỗi lượt khi trả bổ sung, bản gửi lại là lượt mới có liên kết với phiếu. Nếu chọn giữ instance chờ, không đặt end tại đó mà dùng điểm chờ phù hợp; khi nhận bản gửi lại, quay lại kiểm tra tiền trước chứng từ. Chưa có dữ kiện để tự thêm thời hạn hoặc danh mục chứng từ.

Hai cải thiện dễ đọc có thể là đổi “Xử lý” thành tên tác vụ cụ thể và đặt nhãn ngưỡng có đơn vị đồng trên nhánh. Cũng có thể tách chi tiết chọn cấp thành subprocess nếu người đọc cần tổng quan, nhưng phải giữ thứ tự và điều kiện ở cả mô hình cha lẫn mô hình con.

### Gợi ý tự đối chiếu: chỉ số

Q01, Q02, Q05, Q06 hợp lệ, đủ chứng từ và có phân công đầu tiên. Q05 sai cấp, nên tỷ lệ là 1/4 = 25%. Q03 và Q04 không thuộc mẫu số đã chọn. Chuyển lại sau đó không xóa sai lần đầu.

Thời gian chờ đã hoàn tất ở người nhận lần đầu: Q01 là 7 phút, Q02 là 13 phút, Q05 là 20 phút. Trung bình ba lượt là (7 + 13 + 20)/3 = 40/3, xấp xỉ 13,33 phút. Q06 có tuổi chờ mở 15 phút từ 09:45 đến 10:00, báo riêng; không đưa 0 hoặc 15 vào trung bình đã hoàn tất.

Q05 đã bắt đầu ở người được phân công sai lúc 09:40. Dữ liệu đó không cho biết lúc đúng cấp bắt đầu sau chuyển lại, nên chưa tính được thời gian chờ tới khi đúng cấp bắt đầu. Tập nhỏ giả lập này cũng chưa chứng minh nguyên nhân sai hoặc tỷ lệ đại diện cho toàn bộ hoạt động.

## 10. Kết hợp công cụ kiểm tra với walkthrough

Công cụ mô hình hóa có thể giúp phát hiện một số lỗi kết nối, phần tử thiếu cấu hình hoặc biểu thức không hợp lệ theo khả năng của công cụ. Mô phỏng và kiểm tra đường đi cũng có thể hỗ trợ tìm trường hợp kẹt hoặc hành vi lặp trong phạm vi đã cấu hình.

Tuy nhiên, công cụ không tự biết quy tắc “thiếu chứng từ phải trả trước chọn cấp”, không xác nhận dữ liệu As-Is và không quyết định ai có thẩm quyền duyệt thay. Kết quả “không có lỗi” từ công cụ chỉ có ý nghĩa trong tập kiểm tra mà nó thực hiện.

Một cách tổ chức review thực hành là:

1. Kiểm tra thông tin mô hình, phạm vi và nguồn.
2. Kiểm tra ký pháp/kết nối bằng công cụ và đọc thủ công.
3. Lần theo trường hợp bình thường, biên và ngoại lệ bằng dữ liệu cụ thể.
4. Đối chiếu quy tắc, giả định và dấu thời gian cần cho chỉ số.
5. Để người đọc dự kiến giải thích đường đi, rồi ghi phát hiện có vị trí/căn cứ.
6. Sau khi sửa, xác nhận lại các đường bị tác động và ghi phiên bản/phạm vi đã xác nhận.

Không cần lặp lại toàn bộ kiểm tra khi chỉ thay một chi tiết trình bày không ảnh hưởng hành vi; cũng không được chỉ nhìn chỗ sửa nếu thay gateway, phạm vi subprocess hoặc loại boundary có thể tác động tới nhiều đường đi. Phạm vi kiểm tra lại nên đi theo ảnh hưởng thực tế của thay đổi.

## 11. Tiêu chí kết thúc một lượt kiểm tra mô hình

Một lượt review có thể được ghi nhận hoàn tất trong phạm vi cụ thể khi:

- Các lỗi làm sai đường đi hoặc kết quả trong phạm vi đã được xử lý, hoặc có quyết định rõ về việc còn mở.
- Các ca biên và nhánh liên quan tới quy tắc đã có kết quả đối chiếu.
- Người đọc dự kiến hiểu được trigger, trách nhiệm, điều kiện và kết quả.
- Giả định và vấn đề chưa xác nhận được nhìn thấy, không bị giấu trong nhãn “khác” hoặc nhánh mặc định.
- Phiên bản, nguồn, người xác nhận và phạm vi xác nhận được ghi lại.

“Đã review” không có nghĩa mô hình đã đúng cho mọi mục đích hoặc không còn cần cập nhật. Nó cần đi cùng thông tin ai đã xem, đã kiểm tra phần nào và còn giới hạn gì. Khi những thông tin đó rõ, BPMN trở thành căn cứ có thể truy vết cho đặc tả, kiểm thử và đánh giá thay đổi.