# Phân tích bàn giao, phân mảnh trách nhiệm và vòng lặp sửa lỗi

Một phiếu có thể đi qua nhiều người mà không ai biết ai đang phải làm bước tiếp theo. Nó cũng có thể được kiểm tra nhiều lần nhưng vẫn bị trả lại vì yêu cầu bổ sung không rõ hoặc bị chuyển sai cấp. Với Business Analyst (BA), vấn đề cần phân tích là cấu trúc phối hợp: ai giao, ai nhận, đầu vào có đủ chưa, kết quả nào kết thúc trách nhiệm và vì sao công việc phải quay lại.

Bài học hướng dẫn đọc các điểm bàn giao, nhận diện trách nhiệm bị phân mảnh và phân tích vòng lặp sửa lỗi. Tình huống xuyên suốt là duyệt phiếu đề nghị chi, với dữ liệu giả lập để đo thời gian chờ và tỷ lệ sai cấp. Những cách tổ chức trách nhiệm và cải tiến được đề xuất trong bài đều cần được xác nhận khi áp dụng thực tế.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Nhận diện một điểm bàn giao theo thay đổi trách nhiệm thực hiện, thay vì chỉ nhìn số lần gửi thông báo.
- Mô tả điều kiện gửi, nhận và bắt đầu xử lý.
- Phân biệt việc có nhiều vai trò với tình trạng trách nhiệm bị phân mảnh.
- Lần theo một vòng lặp sửa lỗi và gắn nó với nguyên nhân cần kiểm chứng.
- Đếm lượt trả sửa, phiếu bị trả và lần chuyển sai cấp bằng các đơn vị khác nhau.
- Đo thời gian chờ tại hàng đợi mà không gộp thời gian bổ sung chứng từ.
- Đề xuất cải tiến phối hợp trong khi vẫn giữ kiểm soát số tiền, chứng từ và thẩm quyền duyệt.

## 2. Bàn giao là chuyển trách nhiệm thực hiện một việc cụ thể

Một điểm bàn giao xuất hiện khi kết quả hoặc yêu cầu từ một vai trò trở thành đầu vào cho hành động tiếp theo của vai trò khác.

Ví dụ:

| Từ vai trò | Đến vai trò | Đối tượng bàn giao | Hành động tiếp theo |
|---|---|---|---|
| Người đề nghị | Kế toán tiếp nhận | Phiếu cùng chứng từ hiện có | Kiểm tra đầu vào |
| Kế toán tiếp nhận | Người đề nghị | Phiếu và yêu cầu bổ sung | Bổ sung phần còn thiếu |
| Kế toán tiếp nhận | Trưởng bộ phận | Phiếu đủ điều kiện, dưới ngưỡng | Xem xét và quyết định |
| Kế toán tiếp nhận | Giám đốc | Phiếu đủ điều kiện, từ ngưỡng | Xem xét và quyết định |

Gửi email nhắc lại cùng một yêu cầu chưa chắc tạo một bàn giao mới. Thông báo cho người chỉ nhận để biết cũng chưa chắc chuyển trách nhiệm thực hiện. Vì vậy, đếm số email, số bình luận hoặc số sự kiện kỹ thuật không đủ để suy ra số điểm bàn giao nghiệp vụ.

Trong bài, một lượt bàn giao được đếm khi **vai trò phải thực hiện hành động tiếp theo thay đổi** và sự thay đổi đó được thể hiện bằng một lần gửi/chuyển việc cụ thể. Các lời nhắc không đổi người chịu trách nhiệm không được đếm thêm.

### 2.1. Gửi, tiếp nhận và bắt đầu không phải cùng một mốc

| Mốc | Ý nghĩa cần làm rõ |
|---|---|
| Sẵn sàng bàn giao | Bên gửi đã có đầu ra cần thiết |
| Gửi/chuyển việc | Yêu cầu được chuyển đến vai trò nhận |
| Tiếp nhận | Vai trò nhận hoặc cơ chế tiếp nhận xác nhận đã nhận |
| Chấp nhận xử lý | Đầu vào được xác nhận phù hợp với phạm vi nhận |
| Thực tế bắt đầu | Người nhận bắt đầu công việc nghiệp vụ |
| Hoàn tất | Đầu ra của công việc đã được tạo |

Một hệ thống có thể gộp một số mốc nếu hành vi thực tế như vậy, nhưng BA cần xác nhận ý nghĩa. Nút “đã nhận” không tự chứng minh người nhận đã bắt đầu xem xét.

Khoảng từ phân công đến thực tế bắt đầu giúp đo chờ tại hàng đợi. Khoảng từ gửi đến tiếp nhận giúp khảo sát độ trễ bàn giao. Nếu không ghi nhận hai mốc tương ứng, không thể tự suy ra thời lượng bằng cách nhìn trạng thái cuối.

### 2.2. Thông tin tối thiểu cho một bàn giao rõ ràng

Có thể lập bảng mô tả bàn giao với các thành phần:

- Mã phiếu và phiên bản/lần gửi liên quan.
- Bên gửi và vai trò phải thực hiện tiếp.
- Việc cụ thể cần làm.
- Đầu vào cần có và kết quả kiểm tra liên quan.
- Đầu ra hoặc tiêu chí để công việc được coi là hoàn tất.
- Cách phản hồi nếu nhận sai vai trò hoặc thiếu đầu vào.
- Mốc thời gian cần ghi nhận.
- Đầu mối xử lý khi chưa xác định được nơi nhận.

Thời hạn, cơ chế nhắc việc và chuyển cấp chỉ được đưa vào như quy tắc đã xác nhận hoặc đề xuất có nhãn. Tình huống của bài không cung cấp SLA; không tự đặt số phút để kết luận quá hạn.

## 3. Phân mảnh trách nhiệm: nhiều nơi tham gia nhưng thiếu liên kết

Nhiều vai trò có thể cần thiết vì chuyên môn hoặc kiểm soát. Tình trạng phân mảnh xuất hiện khi sự phối hợp làm người tham gia không xác định được trách nhiệm, đầu vào hoặc nơi giải quyết vấn đề xuyên suốt.

| Dấu hiệu | Câu hỏi khảo sát |
|---|---|
| Phiếu được chuyển nhưng không biết ai phải làm tiếp | Vai trò nhận được xác định ở đâu? Có sự kiện phân công hay chỉ thông báo? |
| Bên gửi cho rằng đã xong, bên nhận cho rằng chưa đủ điều kiện | Hai bên có cùng tiêu chí bàn giao không? |
| Một lỗi bị trả qua nhiều đầu mối | Ai có khả năng sửa lỗi, ai điều phối việc trả sửa? |
| Nhiều người cùng cập nhật cùng một trạng thái | Ai được xác định là nguồn kết quả cho trạng thái đó? |
| Các nhóm dùng những bản phiếu khác nhau | Mã và phiên bản dữ liệu có được giữ thống nhất không? |
| Có nhiều bước kiểm tra giống tên | Chúng có mục tiêu kiểm soát khác nhau hay thật sự lặp lại cùng việc? |
| Không ai theo dõi kết quả cuối | Vai trò nào chịu trách nhiệm phối hợp toàn trình và phát hiện tồn đọng? |

Không kết luận có phân mảnh chỉ vì sơ đồ có bốn lane. Cũng không kết luận quy trình tốt chỉ vì mọi task được đặt vào một lane. Cần lần theo các tình huống thực tế và kiểm tra xem người tham gia có biết việc tiếp theo thuộc về ai hay không.

### 3.1. Tách trách nhiệm thực hiện và trách nhiệm điều phối

Người đề nghị có trách nhiệm bổ sung hồ sơ; kế toán có thể điều phối việc tiếp nhận; trưởng bộ phận hoặc giám đốc chịu trách nhiệm quyết định theo ngưỡng. Một đầu mối theo dõi toàn trình không vì thế được quyền thay người duyệt hoặc bỏ qua chứng từ.

Khi lập bảng trách nhiệm, có thể tách:

| Loại trách nhiệm | Ví dụ cần làm rõ |
|---|---|
| Thực hiện công việc | Ai kiểm tra số tiền? Ai bổ sung? Ai ra quyết định? |
| Phối hợp bàn giao | Ai phát hiện nhận sai vai trò và đưa phiếu về đúng nơi? |
| Theo dõi toàn trình | Ai biết phiếu đang ở đâu và xử lý điểm chưa rõ đầu mối? |
| Xác nhận quy tắc | Ai có thẩm quyền xác nhận ngưỡng hoặc điều kiện nghiệp vụ? |

Không mặc định một người phải giữ tất cả trách nhiệm. Nếu dùng ma trận RACI hoặc công cụ tương tự, cần giải thích ý nghĩa từng vai trò trong ma trận và liên kết với đầu ra cụ thể. Một chữ cái trong bảng không thay thế mô tả bàn giao.

### 3.2. Kiểm tra độc lập có thể là chủ đích

Hai vai trò cùng nhìn số tiền có thể phục vụ những mục tiêu khác nhau: một bên kiểm tra định dạng đầu vào, bên kia xem xét nội dung khoản chi. Không xóa một bước chỉ vì hai task cùng đọc một trường.

Trước khi đề xuất bỏ bước, cần biết:

1. Mục tiêu kiểm soát là gì?
2. Kết quả bước trước có được bước sau sử dụng và tin cậy không?
3. Hai bước kiểm tra cùng tiêu chí hay khác tiêu chí?
4. Bỏ bước có làm mất thẩm quyền, dấu vết hoặc điều kiện bắt buộc không?

## 4. Vòng lặp sửa lỗi: công việc quay lại để khắc phục một kết quả chưa đạt

Một vòng lặp sửa lỗi thường có chuỗi:

```text
Kiểm tra/phát hiện vấn đề
    -> Trả về nơi có khả năng sửa
    -> Sửa hoặc bổ sung
    -> Gửi lại
    -> Kiểm tra lại kết quả
```

Sơ đồ chữ trên chỉ minh họa logic, không phải bản vẽ đầy đủ ký pháp BPMN.

Cần phân biệt các tình huống:

| Tình huống | Cách hiểu |
|---|---|
| Thiếu chứng từ, phải bổ sung rồi kiểm tra lại | Vòng sửa đầu vào |
| Sai số tiền, phải sửa rồi gửi lại | Vòng sửa đầu vào |
| Đủ điều kiện nhưng chuyển nhầm cấp | Sửa lỗi định tuyến/phân công |
| Một bước kiểm tra lại bản mới sau khi dữ liệu thay đổi | Có thể là kiểm soát cần thiết của vòng sửa |
| Cấp duyệt ra quyết định không chấp thuận | Chưa đủ để gọi là lỗi hoặc vòng sửa |
| Lặp sự kiện hoặc gửi lại cùng thông báo nhưng không có công việc mới | Không tự động là một vòng sửa nghiệp vụ mới |
| Trao đổi để làm rõ một yêu cầu chưa được xác nhận | Cần phân loại theo mục đích, không mặc định là lỗi người dùng |

Một vòng sửa có thể hợp lý khi đầu vào chưa đạt. Điều cần cải tiến có thể là ngăn lỗi xuất hiện, làm yêu cầu bổ sung rõ hơn hoặc tránh trả nhiều lần cho cùng thiếu sót. Không bỏ kiểm tra lại chỉ để giảm số vòng trên báo cáo.

### 4.1. Phân biệt số phiếu, số lượt trả và số vòng đã khép lại

Nếu một phiếu bị trả hai lần:

- Số phiếu bị trả ít nhất một lần: 1.
- Số lượt yêu cầu sửa/bổ sung: 2.
- Số vòng đã khép lại phụ thuộc việc đã gửi lại và được kiểm tra sau từng lượt hay chưa.

Phiếu đã bị trả nhưng chưa gửi lại có một yêu cầu sửa đang mở; không gọi đó là một vòng đã hoàn tất. Các đơn vị này phải được đặt tên riêng để tránh báo cáo “2 lỗi” nhưng không biết đang nói đến hai phiếu hay hai lượt của một phiếu.

## 5. Tình huống duyệt phiếu đề nghị chi

### 5.1. Quy tắc bắt buộc

Tình huống dùng các dữ kiện:

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ; không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn hoặc phân công cấp duyệt không đồng nghĩa khoản chi đã được đồng ý.

### 5.2. Giả định tổ chức để phân tích

Bài thực hành sử dụng các giả định:

- Một pool doanh nghiệp với các lane Người đề nghị, Kế toán tiếp nhận, Trưởng bộ phận và Giám đốc.
- Kế toán tiếp nhận kiểm tra và phân công.
- Phiếu sai số tiền được trả người đề nghị sửa; sau sửa hoặc bổ sung, đầu vào được kiểm tra lại từ số tiền trước.
- Phiếu kết thúc phạm vi khi cấp phù hợp hoàn tất quyết định; chưa mô tả thanh toán.
- Mọi thời điểm trong dữ liệu thuộc cùng ngày, theo giờ lịch; chốt quan sát lúc 11:00.

Bài không cung cấp danh mục chứng từ cụ thể. Cờ đủ/thiếu là kết quả đã cho để phân tích, không phải cơ sở để tự bổ sung loại chứng từ bắt buộc.

Vì các vai trò thuộc cùng pool, việc chuyển công việc giữa các lane dùng sequence flow khi dựng BPMN. Không dùng message flow chỉ vì một bàn giao thực tế diễn ra qua email. Chú thích và liên kết dữ liệu có thể giải thích hồ sơ đi kèm, nhưng không thay thế luồng điều khiển.

## 6. Lần theo một phiếu có nhiều bàn giao

### 6.1. Nhật ký giả lập của PC-01

PC-01 có số tiền **19.900.000 đồng**, là số nguyên dương. Khi lần đầu đủ chứng từ, cấp đúng phải là trưởng bộ phận.

| Thời điểm | Sự kiện | Vai trò phải làm tiếp |
|---|---|---|
| 09:00 | Người đề nghị gửi phiếu cho kế toán | Kế toán tiếp nhận |
| 09:05 | Kế toán xác nhận số tiền hợp lệ | Kế toán tiếp tục kiểm tra chứng từ |
| 09:08 | Kế toán xác định thiếu chứng từ và trả bổ sung; nội dung yêu cầu chỉ ghi “thiếu hồ sơ” | Người đề nghị |
| 09:20 | Người đề nghị gửi lại, hồ sơ vẫn thiếu | Kế toán tiếp nhận |
| 09:25 | Kế toán kiểm tra và yêu cầu bổ sung lần hai, có chỉ rõ phần còn thiếu theo kết quả kiểm tra | Người đề nghị |
| 09:40 | Người đề nghị gửi lại bản bổ sung thứ hai | Kế toán tiếp nhận |
| 09:45 | Kế toán xác nhận đủ điều kiện nhưng phân công nhầm giám đốc | Giám đốc tiếp nhận phân công |
| 10:00 | Giám đốc báo sai cấp và chuyển về kế toán điều phối lại | Kế toán tiếp nhận |
| 10:05 | Kế toán sửa phân công sang trưởng bộ phận | Trưởng bộ phận |
| 10:25 | Trưởng bộ phận thực tế bắt đầu xem xét | Trưởng bộ phận |
| 10:40 | Trưởng bộ phận hoàn tất quyết định | Kết thúc phạm vi |

Giám đốc chỉ kiểm tra nơi nhận và báo sai cấp; chưa thực hiện xem xét nội dung để quyết định khoản chi. Trước 10:25 chưa có người duyệt nào thực tế bắt đầu công đoạn xét duyệt. Phân biệt này cần thiết để hiểu mốc chờ.

Một ghi nhận phỏng vấn **giả lập phục vụ bài học** cho biết người đề nghị đã không hiểu phần cần bổ sung từ thông báo đầu. Đây là bằng chứng cần đối chiếu thêm với yêu cầu và hồ sơ, chưa đủ để quy mọi vòng sửa cho một nguyên nhân duy nhất.

### 6.2. Bản đồ bàn giao của PC-01

Theo quy ước đổi vai trò thực hiện tiếp, có tám lượt bàn giao trước khi kết thúc:

```text
1. Người đề nghị -> Kế toán
2. Kế toán -> Người đề nghị
3. Người đề nghị -> Kế toán
4. Kế toán -> Người đề nghị
5. Người đề nghị -> Kế toán
6. Kế toán -> Giám đốc
7. Giám đốc -> Kế toán
8. Kế toán -> Trưởng bộ phận
```

Kiểm tra số tiền lúc 09:05 và bắt đầu xem xét lúc 10:25 không tạo thêm bàn giao vì vai trò thực hiện tiếp không đổi tại các mốc đó. Việc gửi thông báo kết quả cho người đề nghị chưa được ghi trong phạm vi nhật ký, nên không tự cộng thêm một lượt.

Có bốn vai trò xuất hiện nhưng điều cần chú ý là cấu trúc lặp:

- Hai lượt trả bổ sung đầu vào.
- Hai lượt gửi lại tương ứng.
- Một lần phân công sai cấp.
- Một lượt chuyển về điều phối và một lượt phân công lại.

Không phải cả tám lượt đều có thể bỏ. Gửi phiếu đến nơi kiểm tra và chuyển phiếu đủ điều kiện đến cấp phù hợp là những bàn giao có mục đích. Các lượt phát sinh do thiếu đầu vào hoặc định tuyến sai là nơi cần phân tích nguyên nhân.

### 6.3. Thời gian tại các đoạn

Theo quy ước của bài:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Phân công/đưa vào hàng đợi duyệt lần đầu
```

Với PC-01:

| Đoạn | Phép tính | Thời lượng |
|---|---|---:|
| Từ gửi đầu đến lần đầu phân công | 09:45 − 09:00 | 45 phút |
| Chờ trước xem xét, gồm xử lý chuyển sai cấp | 10:25 − 09:45 | 40 phút |
| Công đoạn xem xét đến quyết định | 10:40 − 10:25 | 15 phút |
| Toàn trình trong phạm vi | 10:40 − 09:00 | 100 phút |

Khoảng 40 phút trước xem xét gồm:

- 09:45–10:00: 15 phút từ phân công nhầm đến báo sai cấp.
- 10:00–10:05: 5 phút điều phối lại.
- 10:05–10:25: 20 phút trước khi trưởng bộ phận bắt đầu.

Phép đo theo hai mốc bao gồm cả độ trễ điều phối trước xem xét, không chứng minh cả 40 phút đều là thời gian hoàn toàn không có thao tác. Muốn tách thời gian thực sự làm việc và thời gian nhàn chờ cần dữ liệu chi tiết hơn.

Thời gian từ yêu cầu bổ sung đến lần gửi lại tương ứng là 12 phút và 15 phút, tổng 27 phút. Đây là khoảng đáp ứng yêu cầu bổ sung, có thể gồm chuẩn bị và chờ. Nó nằm trước lần đầu phân công, không cộng vào 40 phút chờ tại hàng đợi duyệt.

Không gọi toàn bộ 45 phút trước hàng đợi là lỗi hoặc thời gian bổ sung; đoạn đó còn chứa kiểm tra và các khoảng khác.

## 7. Từ dấu hiệu đến giả thuyết nguyên nhân

BA nên tổ chức thông tin theo chuỗi: quan sát → tác động → giả thuyết → bằng chứng cần thêm → phương án kiểm tra.

| Quan sát | Tác động đang thấy | Giả thuyết | Bằng chứng cần thêm |
|---|---|---|---|
| Thông báo đầu chỉ ghi “thiếu hồ sơ” và bản gửi lại vẫn thiếu | Phát sinh thêm một lượt trả và gửi lại | Yêu cầu bổ sung chưa đủ rõ | Nội dung phản hồi, hồ sơ từng bản, cách người đề nghị hiểu yêu cầu |
| PC-01 đủ điều kiện nhưng đến giám đốc | Phát sinh chuyển về và phân công lại | Chọn sai ngưỡng hoặc thao tác sai | Dữ liệu lúc phân công, quy tắc đang áp dụng, cách chọn vai trò |
| Các bản bổ sung phải được đối chiếu thủ công | Có nguy cơ đọc nhầm bản | Chưa quản lý nhất quán phiên bản | Cách đặt mã, lưu bản, ghi kết quả kiểm tra |
| Phiếu ở trạng thái “đang xử lý” nhưng không rõ vai trò | Khó điều phối tồn đọng | Trạng thái chưa gắn trách nhiệm tiếp theo | Dữ liệu người nhận, hành động cần làm, lịch sử đổi trạng thái |

Một sơ đồ cho biết công việc quay lại, nhưng chưa tự chứng minh ai gây lỗi. Chẳng hạn, thiếu chứng từ có thể đến từ đầu vào thiếu, hướng dẫn chưa rõ, tiêu chí chưa thống nhất hoặc kiểm tra lần đầu chưa đầy đủ.

Có thể dùng hỏi “vì sao” nhiều lần hoặc sơ đồ nguyên nhân khi phù hợp. Mỗi mắt xích vẫn cần bằng chứng, không biến chuỗi suy đoán thành kết luận chỉ vì đã hỏi đủ số lần.

## 8. Bảng dữ liệu nhiều phiếu để đo mức độ vấn đề

Bảng sau mô tả cùng nhóm năm phiếu, gồm PC-01 đã phân tích. Mỗi mã là một phiếu duy nhất; gửi lại không tạo mã mới.

| Phiếu | Số tiền, đồng | Đầu vào lần đầu | Lượt trả sửa/bổ sung đầu vào đến 11:00 | Phân công lần đầu |
|---|---:|---|---:|---|
| PC-01 | 19.900.000 | Hợp lệ về số tiền, thiếu chứng từ | 2 | 09:45, giám đốc; sửa sang trưởng bộ phận 10:05 |
| PC-02 | 20.000.000 | Hợp lệ và đủ chứng từ | 0 | 09:20, giám đốc |
| PC-03 | 20.000.000 | Hợp lệ về số tiền, thiếu chứng từ | 1 | 09:40, giám đốc, sau khi bổ sung và kiểm tra lại |
| PC-04 | 0 | Số tiền không hợp lệ, chưa kiểm tra chứng từ | 1 | Chưa phân công |
| PC-05 | 25.000.000 | Hợp lệ và đủ chứng từ | 0 | 09:30, giám đốc |

Dữ liệu bổ sung:

| Phiếu | Bắt đầu xem xét | Hoàn tất quyết định | Trạng thái tại 11:00 |
|---|---|---|---|
| PC-01 | 10:25 | 10:40 | Hoàn thành |
| PC-02 | 09:30 | 09:50 | Hoàn thành |
| PC-03 | Chưa bắt đầu | Chưa có | Đang chờ duyệt |
| PC-04 | Chưa có | Chưa có | Đã nhận yêu cầu sửa số tiền, chưa gửi lại |
| PC-05 | 09:55 | 10:15 | Hoàn thành |

PC-01 đã gửi lại sau cả hai yêu cầu bổ sung. PC-03 đã gửi lại sau một yêu cầu, được xác nhận đủ điều kiện trước lúc phân công. PC-04 chưa gửi lại tại mốc chốt. Các phiếu đã phân công đều đủ điều kiện tại thời điểm phân công.

Không có dữ liệu đủ chi tiết để tính số bàn giao của mọi phiếu trong bảng. Vì vậy, chỉ có thể báo tám lượt bàn giao cho riêng PC-01, chưa thể tính trung bình bàn giao của cả nhóm.

## 9. Chỉ số nên dùng và cách đặt mẫu số

| Chỉ số | Định nghĩa dùng trong bài |
|---|---|
| Tỷ lệ phiếu bị trả sửa đầu vào | Số phiếu duy nhất có ít nhất một yêu cầu sửa/bổ sung đến mốc chốt / số phiếu trong nhóm |
| Số lượt yêu cầu sửa đầu vào | Tổng các yêu cầu trả sửa/bổ sung, một phiếu có thể đóng góp nhiều lượt |
| Số vòng sửa đã khép lại | Các lượt đã có trả về, gửi lại và kiểm tra tương ứng trong phạm vi dữ liệu |
| Tỷ lệ đầu vào đạt ngay lần đầu | Số phiếu có số tiền hợp lệ và đủ chứng từ ngay lần kiểm tra đầu / số phiếu trong nhóm |
| Tỷ lệ sai cấp | Phiếu đủ điều kiện sai ở lần phân công đầu / phiếu đủ điều kiện đã có lần phân công đầu |
| Chờ hàng đợi đã quan sát đủ | Thực tế bắt đầu xem xét − thời điểm vào hàng đợi duyệt lần đầu |
| Tuổi hàng đợi tại mốc chốt | Mốc chốt − thời điểm vào hàng đợi, với phiếu chưa bắt đầu |
| Số bàn giao theo phiếu | Số lần đổi vai trò phải thực hiện tiếp theo trong phạm vi đã định nghĩa |

Những lưu ý khi đọc:

- Sửa cấp sau đó không xóa lỗi sai ở lần phân công đầu.
- Phiếu chưa đủ điều kiện nhưng đã phân công là lỗi kiểm soát đầu vào riêng, không đưa vào mẫu số tỷ lệ sai cấp này.
- Mẫu số bằng 0 khiến tỷ lệ chưa xác định, không tự ghi 0%.
- Phiếu chưa bắt đầu không có khoảng chờ kết thúc; báo tuổi hàng đợi riêng.
- Phiếu đã bắt đầu nhưng thiếu dấu thời gian là thiếu dữ liệu, khác với chưa bắt đầu.
- Thời điểm hoàn tất quyết định không thay thế mốc bắt đầu xem xét.
- Đếm lượt trả sửa và đếm lần chuyển sai cấp thành một số duy nhất sẽ che mất loại vấn đề cần khắc phục.

Các tỷ lệ trong mẫu nhỏ giúp học cách phân loại và tính toán; chưa đủ để kết luận mức phổ biến ổn định của vấn đề trong doanh nghiệp.

## 10. Thiết kế cải tiến bàn giao và vòng sửa

### 10.1. Làm rõ điều kiện bàn giao

Có thể đề xuất một mô tả bàn giao cho bước phân công:

| Thành phần | Nội dung đề xuất |
|---|---|
| Bên gửi | Kế toán tiếp nhận theo giả định bài học |
| Đầu vào | Đúng mã/phiên bản phiếu; số tiền nguyên dương; chứng từ đủ |
| Quy tắc chọn nơi nhận | Dưới 20 triệu đến trưởng bộ phận; từ 20 triệu đến giám đốc |
| Bên nhận | Vai trò theo quy tắc, được ghi nhận cụ thể |
| Kết quả bàn giao | Phiếu vào hàng đợi, có cấp thực nhận và thời điểm |
| Nếu nhận sai cấp | Ghi lý do, giữ lịch sử, chuyển về đầu mối điều phối đã được xác nhận |
| Dữ liệu theo dõi | Mã phiếu, phiên bản, cấp lần đầu, lần sửa cấp và các mốc |

Không chỉ ghi “đã gửi” rồi coi toàn bộ trách nhiệm phối hợp đã kết thúc. Cần xác nhận trong quy trình thực tế ai theo dõi nếu chưa có nơi nhận hoặc nơi nhận từ chối. Một lựa chọn đề xuất là bên gửi giữ trách nhiệm điều phối cho đến khi có nơi nhận xác định; đây là đề xuất cần thống nhất, không phải quy tắc bắt buộc từ tình huống.

### 10.2. Giảm phát sinh lỗi trước khi tối ưu đường quay lại

Các phương án cần xem xét:

| Phương án đề xuất | Vấn đề hướng tới | Điều kiện giữ nguyên |
|---|---|---|
| Kiểm tra số tiền sớm tại điểm nhận dữ liệu | Số 0, âm, thập phân bị gửi sâu vào quy trình | Không làm tròn hoặc tự thay giá trị để hợp lệ |
| Hướng dẫn và phản hồi chứng từ rõ ràng | Bổ sung nhiều lần vì không biết thiếu gì | Danh mục chứng từ phải được nghiệp vụ xác nhận |
| Chọn cấp theo điều kiện rõ ràng sau kiểm tra | Phân công sai ngưỡng hoặc quá sớm | Phiếu thiếu chứng từ chưa được chọn cấp |
| Gắn mọi phản hồi với đúng phiếu và phiên bản | Đọc nhầm bản, sửa không đúng yêu cầu | Giữ được lịch sử để giải thích kết quả |
| Hiển thị vai trò và việc cần làm tiếp | Trạng thái chung chung, không rõ đầu mối | Không trao thêm quyền quyết định ngoài thẩm quyền |
| Ghi lý do trả và kết quả sau sửa | Không biết vòng lặp xuất phát từ đâu | Tránh quy lỗi chỉ từ một mã lý do chưa được kiểm chứng |

Phản hồi bổ sung có thể gồm phần thiếu, căn cứ kiểm tra đã xác nhận và cách nộp lại. Mục tiêu là người đề nghị hiểu phải làm gì; không tăng số trường bắt buộc chỉ để có thêm dữ liệu báo cáo.

### 10.3. Giữ các kiểm soát cần thiết

Không rút ngắn quy trình bằng cách cho phiếu thiếu chứng từ vào hàng đợi duyệt, bỏ kiểm tra số tiền hoặc để cấp không đúng ngưỡng hoàn tất thay cấp đúng.

Kiểm tra lại sau bổ sung vẫn cần bảo đảm dữ liệu đang dùng là bản hiện tại. Nếu số tiền thay đổi, phải xác nhận lại tính hợp lệ và cấp duyệt theo dữ liệu đó. Cách tối ưu có thể là kế thừa kết quả còn hiệu lực với điều kiện được xác nhận, nhưng không tự mặc định kết quả cũ luôn áp dụng.

Nhắc việc hoặc cơ chế xử lý tồn đọng cũng cần mốc kích hoạt và trách nhiệm được thống nhất. Không tự biến thời gian chờ dài trong mẫu thành một quy tắc chuyển cấp mới.

## 11. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi xem phần tự đối chiếu.

### Bài 1. Phân tích bàn giao của PC-01

Yêu cầu:

1. Xác định tám lượt bàn giao và phân loại lượt nào thuộc vòng bổ sung, lượt nào phát sinh do sai cấp.
2. Giải thích tại sao mốc 10:25 không tạo thêm một lượt bàn giao.
3. Nêu thông tin còn thiếu để biết ai điều phối nếu giám đốc báo sai cấp nhưng không có người tiếp nhận sửa.
4. Viết lại mô tả yêu cầu bổ sung ở mức cấu trúc thông tin, không tự bịa danh mục chứng từ.
5. Nêu ba bằng chứng cần có trước khi kết luận nguyên nhân của lần bổ sung thứ hai.

### Bài 2. Tính chỉ số cho năm phiếu

Dùng bảng ở mục 8 và định nghĩa ở mục 9.

Yêu cầu:

1. Tính tỷ lệ phiếu bị trả sửa đầu vào ít nhất một lần.
2. Tính tổng số lượt yêu cầu sửa đầu vào, số vòng đã khép lại và số yêu cầu còn mở.
3. Tính tỷ lệ đầu vào đạt ngay lần đầu.
4. Tính tỷ lệ sai cấp; giải thích vì sao PC-04 không nằm trong mẫu số.
5. Tính chờ hàng đợi cho các phiếu có đủ hai mốc và trung bình trên tập đó.
6. Báo riêng tuổi hàng đợi của PC-03 tại 11:00.
7. Giải thích vì sao không thể dùng số tám lượt của PC-01 làm trung bình của cả nhóm.

### Bài 3. Đánh giá phương án cải tiến

Một nhóm đưa ra bốn ý kiến:

- A: Bỏ lần kiểm tra sau bổ sung để giảm số vòng.
- B: Khi số tiền bằng 20 triệu, chọn trước giám đốc dù chứng từ còn thiếu.
- C: Gắn phản hồi với mã phiếu, phiên bản và phần cần bổ sung; giữ kiểm tra lại đầu vào.
- D: Nếu phân công sai nhưng sửa trước khi quyết định, không ghi nhận sai cấp.

Hãy đánh giá từng ý kiến theo dữ kiện bắt buộc. Với phương án phù hợp, nêu chỉ số và bằng chứng cần theo dõi sau khi áp dụng.

## 12. Tự đối chiếu

### Đối chiếu Bài 1

Tám lượt được liệt kê ở mục 6.2. Lượt 2–3 là yêu cầu bổ sung và gửi lại lần một; lượt 4–5 là lần hai. Lượt 6 đưa đến sai cấp; lượt 7 chuyển về điều phối; lượt 8 đưa đến trưởng bộ phận. Lượt 1 là bàn giao tiếp nhận ban đầu.

Mốc 10:25 chỉ cho biết trưởng bộ phận chuyển từ chưa bắt đầu sang bắt đầu xem xét. Vai trò thực hiện tiếp vẫn là trưởng bộ phận nên không tạo bàn giao mới theo quy ước.

Cần xác nhận đầu mối chịu trách nhiệm tiếp nhận thông báo sai cấp, quyền sửa phân công, cách ghi nhận việc đã sửa và cơ chế xử lý khi chưa có người nhận. Không suy ra giám đốc hoặc kế toán tự giữ mọi trách nhiệm chỉ từ việc xuất hiện trong nhật ký.

Một cấu trúc yêu cầu bổ sung có thể gồm: mã phiếu, phiên bản, phần hồ sơ bị đánh giá thiếu, căn cứ hoặc tiêu chí đã được xác nhận, việc người đề nghị cần làm và cách gửi lại. Vì không có danh mục chứng từ cụ thể trong đề, không tự liệt kê loại tài liệu bắt buộc.

Bằng chứng cho nguyên nhân có thể gồm nội dung thông báo lần đầu, khác biệt giữa bản trước và sau bổ sung, tiêu chí kiểm tra tại hai lần và giải thích của các bên. Thông báo “thiếu hồ sơ” cùng lời phỏng vấn gợi ý vấn đề rõ nghĩa, nhưng vẫn cần đối chiếu việc kiểm tra có nhất quán hay không.

### Đối chiếu Bài 2

Các phiếu có ít nhất một yêu cầu sửa đầu vào là PC-01, PC-03, PC-04:

```text
Tỷ lệ bị trả sửa đầu vào = 3 / 5 × 100% = 60%
```

Tổng lượt yêu cầu sửa đầu vào:

```text
PC-01: 2 lượt
PC-03: 1 lượt
PC-04: 1 lượt
Tổng: 4 lượt
```

Ba vòng đã khép lại trong dữ liệu: hai vòng của PC-01 và một vòng của PC-03. Yêu cầu sửa số tiền của PC-04 còn mở vì chưa gửi lại. Việc giám đốc trả sai cấp PC-01 là lỗi định tuyến riêng, không cộng vào bốn lượt sửa đầu vào.

PC-02 và PC-05 đạt điều kiện đầu vào ngay lần đầu:

```text
Tỷ lệ đầu vào đạt ngay lần đầu = 2 / 5 × 100% = 40%
```

Bốn phiếu đủ điều kiện đã được phân công là PC-01, PC-02, PC-03, PC-05. PC-01 sai cấp lần đầu:

```text
Tỷ lệ sai cấp = 1 / 4 × 100% = 25%
```

PC-04 không có số tiền hợp lệ và chưa phân công nên không thuộc mẫu số. PC-03 đúng 20 triệu nhưng chỉ được phân công sau khi bổ sung và kiểm tra lại; lúc đó giám đốc là cấp đúng.

Chờ hàng đợi đã có đủ hai mốc:

| Phiếu | Phép tính | Chờ |
|---|---|---:|
| PC-01 | 10:25 − 09:45 | 40 phút |
| PC-02 | 09:30 − 09:20 | 10 phút |
| PC-05 | 09:55 − 09:30 | 25 phút |

Trung bình là **(40 + 10 + 25) / 3 = 25 phút**, trên đúng ba phiếu đã bắt đầu và đủ dữ liệu. PC-01 vẫn giữ lỗi sai cấp dù có khoảng chờ được tính.

PC-03 đang chờ từ 09:40 đến 11:00, tuổi hàng đợi **80 phút**. Không đưa 0 phút vào trung bình, cũng không coi 80 phút là khoảng chờ đã kết thúc. PC-04 chưa vào hàng đợi duyệt nên báo riêng là đang chờ sửa số tiền.

Nhật ký đủ chi tiết chỉ có cho PC-01, nên tám lượt là số của một phiếu. Muốn tính trung bình nhóm phải có số lượt bàn giao theo cùng định nghĩa cho các phiếu còn lại.

### Đối chiếu Bài 3

A chưa có căn cứ và có thể bỏ mất kiểm soát bản mới. Giảm vòng sửa cần tập trung vào đầu vào và phản hồi; không dùng việc bỏ kiểm tra để làm chỉ số đẹp hơn.

B vi phạm thứ tự: số tiền hợp lệ nhưng thiếu chứng từ phải bổ sung trước khi chọn cấp. Đúng 20 triệu chưa đủ để tạo trước phân công giám đốc.

C phù hợp để thử nghiệm vì tăng khả năng hiểu phản hồi và giữ kiểm soát. Có thể theo dõi tỷ lệ bị trả, số lượt trên từng phiếu, tỷ lệ đạt ngay lần đầu, thời gian đáp ứng bổ sung, dữ liệu tồn đọng và phản hồi của người tham gia. Cần kiểm tra rằng giảm lượt không đi kèm bỏ sót đầu vào.

D làm mất lỗi lần phân công đầu và che tác động điều phối. Vẫn phải giữ sai cấp, đồng thời có thể đo thêm thời gian sửa và thời gian ở từng hàng đợi.

## 13. Đánh giá cải tiến bằng cùng một đơn vị phân tích

Khi so sánh trước và sau, giữ thống nhất cách đếm phiếu, lượt bàn giao, yêu cầu sửa và vòng khép lại. Cần xét cả số phiếu còn mở, vì một nhóm có ít lượt sửa quan sát được có thể chỉ do các phiếu chưa được kiểm tra đến.

Cũng cần xem cơ cấu đầu vào, quy mô và loại trường hợp. Một kỳ có nhiều phiếu thiếu chứng từ hơn có thể phát sinh nhiều vòng hơn dù cách phối hợp không đổi. Số bàn giao giảm chỉ có giá trị khi công việc vẫn đến đúng nơi, đầu vào được kiểm soát và quyết định được tạo bởi cấp phù hợp.

Hồ sơ phân tích nên lưu bản đồ bàn giao, tiêu chí nhận việc, trách nhiệm đang có, dữ liệu chứng minh vòng lặp, công thức chỉ số và những giả thuyết cần kiểm tra. Từ đó, đề xuất cải tiến gắn với nguyên nhân cụ thể và có thể được đánh giá bằng kết quả thực tế.
