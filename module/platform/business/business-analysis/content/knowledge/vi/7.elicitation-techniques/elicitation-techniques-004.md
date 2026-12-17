# Xây dựng bảng hỏi, khảo sát định lượng và phân tích phản hồi

Bảng hỏi giúp BA thu thông tin theo cùng một cấu trúc từ nhiều người, so sánh những nhóm liên quan và tìm nội dung cần khảo sát sâu hơn. Tuy nhiên, một tỷ lệ đẹp chưa chứng minh yêu cầu đúng: người trả lời có thể không đại diện đủ phạm vi, câu hỏi có thể dẫn dắt và một số câu bị bỏ trống. BA cần thiết kế cả câu hỏi, cách chọn người và kế hoạch phân tích trước khi phát hành.

Bài học thuộc chương **Kỹ thuật khảo sát** của module **BUSINESS_ANALYSIS**. Kết quả bảng hỏi có thể định hướng phỏng vấn, BPMN, DMN, Fit–Gap, đặc tả và đánh giá sau thay đổi. Cần phân biệt phản hồi tự báo cáo với bằng chứng từ dữ liệu giao dịch khi đối soát SQL, đo chờ, sai cấp hoặc đánh giá trách nhiệm hệ thống.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Chuyển mục tiêu khảo sát thành các câu hỏi có kế hoạch phân tích.
- Xác định đối tượng, cách tiếp cận và giới hạn suy rộng.
- Viết câu hỏi rõ, trung tính, có phương án trả lời phù hợp.
- Xử lý phản hồi thiếu, trùng, phân nhánh và nhiều lựa chọn mà không làm sai mẫu số.
- Tổng hợp số lượng, tỷ lệ, phân bố và phản hồi mở với kết luận đúng mức.

## 2. Chọn đúng vai trò của bảng hỏi

| Câu hỏi BA cần trả lời | Bảng hỏi có thể cung cấp | Bằng chứng cần thêm |
|---|---|---|
| Người dùng gặp khó ở nội dung nào? | Các khó khăn tự báo cáo trong khoảng được hỏi. | Phỏng vấn, quan sát và giao dịch mẫu để hiểu nguyên nhân. |
| Mức dễ theo dõi trạng thái được đánh giá ra sao? | Phân bố đánh giá của người trả lời. | Dùng thử hoặc quan sát nhiệm vụ để hiểu điểm gây khó. |
| Các vai trò có phản hồi khác nhau không? | So sánh mô tả nếu mỗi nhóm có đủ thông tin. | Kiểm tra cách tiếp cận, thiếu phản hồi và khác biệt bối cảnh. |
| Người dùng hiểu quy tắc thế nào? | Kết quả trả lời tình huống kiến thức. | Xác nhận quy tắc và kiểm tra hành vi hệ thống. |
| Tỷ lệ phiếu sai cấp thực tế là bao nhiêu? | Có thể gợi ca cần kiểm tra; lời nhớ lại chưa đủ tính chính xác. | Nhật ký định tuyến, đầu vào, quy tắc và đối soát. |
| Giải pháp có tạo giá trị không? | Mức sử dụng hoặc trải nghiệm tự báo cáo. | Dữ liệu vận hành, chi phí, tác động và phân tích trước–sau. |

Không cần dùng bảng hỏi khi cần hiểu sâu một ngoại lệ mới mà chưa có khái niệm đủ rõ. Có thể phỏng vấn trước để xây các phương án trả lời phù hợp, rồi khảo sát rộng hơn. Sau khảo sát, những điểm khó giải thích có thể dẫn đến phỏng vấn tiếp.

## 3. Lập bản thiết kế trước khi viết câu hỏi

Ghi ít nhất sáu nội dung:

1. Quyết định hoặc đầu ra sẽ sử dụng kết quả.
2. Đối tượng cần tìm hiểu và điều kiện tham gia.
3. Khái niệm cần đo, khoảng thời gian và đơn vị trả lời.
4. Câu hỏi cùng cách tính hoặc mã hóa dự kiến.
5. Cách tiếp cận người tham gia và xử lý thiếu phản hồi.
6. Giới hạn, trách nhiệm phân tích và cách trình bày kết quả.

Ví dụ mục tiêu: “Xác định những khó khăn người lập phiếu tự báo cáo trong 30 ngày gần nhất và mức dễ theo dõi trạng thái phiếu gần nhất, để chọn chủ đề phỏng vấn và dùng thử tiếp.” Mục tiêu này không hứa tìm được tỷ lệ sai cấp thực tế từ ý kiến người dùng.

### 3.1. Nối từng câu hỏi với cách sử dụng

| Nội dung cần biết | Câu hỏi dự kiến | Phân tích dự kiến | Hành động có thể hỗ trợ |
|---|---|---|---|
| Người tham gia có trải nghiệm liên quan không? | Có trực tiếp lập phiếu trong kỳ không? | Sàng lọc theo điều kiện. | Chỉ dùng phản hồi đúng phạm vi. |
| Mức dễ theo dõi | Đánh giá một khía cạnh trên phiếu gần nhất. | Phân bố từng mức, số bỏ trống. | Chọn nội dung dùng thử hoặc phỏng vấn. |
| Khó khăn cụ thể | Những khó khăn đã gặp trong kỳ. | Tỷ lệ người chọn từng loại với mẫu số rõ. | Lập nhóm chủ đề cần phân tích. |
| Ngữ cảnh của một khó khăn | Mô tả ngắn một tình huống. | Mã hóa chủ đề, chọn ví dụ để xác minh. | Tìm nguyên nhân và ngoại lệ. |

Nếu một câu không phục vụ quyết định hoặc phân tích nào, xem có cần giữ không. Bảng hỏi dài hơn không tự tạo bằng chứng tốt hơn; câu không rõ có thể làm người trả lời bỏ dở hoặc chọn đại.

## 4. Xác định đối tượng và cách tiếp cận

Cần phân biệt **tổng thể muốn tìm hiểu**, **danh sách có thể tiếp cận**, **người được mời** và **người thực sự trả lời**. Ví dụ, muốn hiểu tất cả người lập phiếu nhưng chỉ gửi cho một nhóm trên chat sẽ bỏ ngoài những người không ở nhóm đó.

AAPOR phân biệt khảo sát dùng mẫu xác suất với các cách chọn người không theo xác suất, và nhấn mạnh cần công bố cách chọn, tuyển người cùng các giới hạn của phương pháp. Khảo sát trực tuyến có thể thuộc một trong hai loại, tùy cách người tham gia được chọn. [Nguồn: AAPOR – Best Practices for Survey Research](https://aapor.org/standards-and-ethics/best-practices/).

Trong thực hành BA, có thể mời toàn bộ một nhóm trong phạm vi hoặc chọn người theo một kế hoạch. Dù cách nào, cần ghi rõ:

- Ai thuộc điều kiện tham gia và căn cứ xác định.
- Những vai trò, đơn vị, kênh hoặc nhóm trải nghiệm cần được bao phủ.
- Cách gửi, khoảng nhận phản hồi và nhắc lại theo kế hoạch.
- Có kiểm soát được một người gửi nhiều lần không, bằng cơ chế nào?
- Nhóm nào có thể khó tiếp cận hoặc ít phản hồi?
- Kết quả được phép mô tả cho ai và chưa đủ để nói về ai?

### 4.1. Mời tất cả chưa có nghĩa đã khảo sát đủ tất cả

Nếu mời 20 người đủ điều kiện nhưng chỉ 12 người phản hồi, đó là kết quả của 12 người. Những người không trả lời có thể có trải nghiệm khác; chưa biết không có nghĩa họ hài lòng hoặc không gặp khó.

Tỷ lệ phản hồi hoặc tham gia là thông tin về quá trình thu thập, không tự bảo đảm tính đại diện. Số lượng lớn cũng không tự loại bỏ lệch do cách chọn hoặc câu hỏi. Với mẫu tự nguyện chưa có thiết kế suy rộng phù hợp, không tự thêm biên sai số như thể đã chọn ngẫu nhiên từ tổng thể.

Không có một cỡ mẫu mặc định đúng cho mọi mục tiêu. Nếu cần ước lượng cho phạm vi lớn với mức chính xác cụ thể, phải thiết kế lấy mẫu và phân tích phù hợp; không dùng một con số kinh nghiệm thay cho các điều kiện đó.

## 5. Viết câu hỏi để đo đúng khái niệm

Pew Research Center lưu ý cách diễn đạt, dạng câu hỏi, phương án trả lời và thứ tự có thể ảnh hưởng kết quả. Câu hỏi nên dùng ngôn ngữ cụ thể, tránh yêu cầu người trả lời đánh giá nhiều khái niệm trong cùng một câu. [Nguồn: Pew Research Center – Writing Survey Questions](https://www.pewresearch.org/writing-survey-questions/).

### 5.1. Một câu tập trung một nội dung

| Câu cần sửa | Vì sao khó diễn giải? | Cách sửa đề xuất cho bài |
|---|---|---|
| Anh/chị hài lòng với tốc độ và độ rõ của thông báo không? | Có thể nhanh nhưng không rõ, hoặc ngược lại. | Tách đánh giá thời điểm nhận thông báo và độ rõ nội dung. |
| Hệ thống mới hiện đại có giúp anh/chị làm tốt hơn không? | Tính từ khen và kết quả mơ hồ dẫn hướng. | Hỏi nhiệm vụ cụ thể, trải nghiệm và khoảng thời gian. |
| Anh/chị có thường gặp lỗi không? | Không rõ lỗi gì và “thường” là bao nhiêu. | Nêu loại tình huống, kỳ nhớ lại và phương án trả lời phù hợp. |
| Anh/chị có đồng ý mọi phiếu 20 triệu đều phải lên giám đốc? | Bỏ điều kiện số tiền, chứng từ và trộn quy tắc với ý kiến. | Nếu kiểm tra kiến thức, nêu đủ đầu vào rồi hỏi kết quả đúng. |
| Anh/chị không thấy thông báo không rõ đúng không? | Phủ định phức tạp và gợi đáp án. | Hỏi trực tiếp mức rõ của thông báo cụ thể đã nhận. |

### 5.2. Gắn câu với trải nghiệm và thời gian

“Trong 30 ngày gần nhất” giúp thu hẹp phạm vi nhớ lại, nhưng chưa bảo đảm mọi người nhớ chính xác. Nếu câu hỏi về lần gần nhất, phải xác định lần nào và ai có trải nghiệm để trả lời. Không yêu cầu người chưa từng nhận thông báo bổ sung đánh giá độ rõ của thông báo đó.

Dùng câu sàng lọc và phân nhánh. Ví dụ, người chưa từng lập phiếu trong kỳ được kết thúc hoặc chuyển sang phần phù hợp; người không nhận thông báo bổ sung không phải chọn một mức hài lòng giả tạo.

### 5.3. Phương án trả lời phải khớp câu hỏi

Với câu một lựa chọn, các phương án không nên chồng lấn và cần có cách cho những trường hợp ngoài phạm vi, không nhớ hoặc không áp dụng nếu chúng có thể xảy ra. “Không biết”, “không áp dụng”, “không muốn trả lời” và bỏ trống có nghĩa khác nhau, không mã hóa tất cả thành mức trung bình.

Thang thứ bậc cần được trình bày có trật tự và nhãn rõ. Ví dụ, mức dễ theo dõi gồm rất khó, khó, trung bình, dễ, rất dễ; thêm “không đủ trải nghiệm để đánh giá” như lựa chọn riêng khi phù hợp. Không đảo lộn các mức chỉ để tạo ngẫu nhiên.

Với danh sách khó khăn không có thứ tự tự nhiên, cần xem ảnh hưởng của thứ tự và thử bảng hỏi trước. Định dạng chọn tất cả hoặc hỏi từng mục có/không cũng có thể tạo cách trả lời khác nhau; chọn theo mục tiêu và kiểm tra bằng thử nghiệm nhỏ, không coi một định dạng luôn tốt cho mọi nội dung.

## 6. Thiết kế luồng và thử trước khi thu thật

Một luồng gợi ý:

```text
Giới thiệu mục đích và cách dùng thông tin
                 ↓
Kiểm tra điều kiện tham gia
                 ↓
Trải nghiệm và hành vi trong phạm vi
                 ↓
Đánh giá từng nội dung cụ thể
                 ↓
Khó khăn, ví dụ hoặc đề xuất
                 ↓
Kết thúc và bước phản hồi tiếp theo nếu có
```

Giới thiệu cần nêu thông tin sẽ dùng thế nào, ai được xem và mức nhận diện thực tế. Nếu dùng mã mời có thể liên kết người trả lời, không tự gọi bảng hỏi là hoàn toàn ẩn danh. Thông tin liên hệ để phỏng vấn tiếp nên được xử lý theo mục đích và thỏa thuận đã nêu, tránh thu những dữ liệu không cần cho phân tích.

### Thử bằng nhiệm vụ, không chỉ nhờ đọc lỗi chính tả

Mời những người có vai trò liên quan thử trả lời, quan sát họ hiểu câu theo nghĩa nào và hỏi vì sao chọn đáp án. Kiểm tra:

- Thuật ngữ, kỳ nhớ lại và đơn vị có rõ không?
- Người không đủ điều kiện được phân nhánh đúng không?
- “Không gặp khó khăn” có chọn chung với các khó khăn không?
- Câu bắt buộc có buộc người không biết phải đoán không?
- Dữ liệu xuất ra có phân biệt thiếu, không áp dụng và giá trị hợp lệ không?
- Kế hoạch tính đã có đủ trường và mã câu hỏi chưa?

Sửa trước phát hành chính thức và lưu phiên bản. Nếu đổi nghĩa câu hoặc đáp án giữa lúc thu, cần giữ phiên bản và đánh giá khả năng so sánh, không tự gộp như một bảng hỏi duy nhất.

## 7. Chuẩn bị mã hóa và làm sạch dữ liệu

| Loại dữ liệu | Cách xử lý cần định nghĩa |
|---|---|
| Một lựa chọn | Một mã cho mỗi phương án; mã riêng cho thiếu hoặc không áp dụng. |
| Thang thứ bậc | Giữ thứ tự và nhãn; ưu tiên trình bày phân bố, có thể tính trung vị khi phù hợp. |
| Nhiều lựa chọn | Một cột hoặc bản ghi chỉ báo cho từng phương án; xác định mẫu số là người hay lượt chọn. |
| Số lượng tự báo cáo | Đơn vị, khoảng hợp lệ và cách kiểm tra; không tự thay bằng giá trị trung bình khi trống. |
| Văn bản mở | Mã hóa theo chủ đề có định nghĩa và ví dụ; giữ liên kết với phản hồi gốc được phép dùng. |
| Bản gửi lại | Cơ chế nhận diện và quy tắc giữ bản nào phải được xác định, ghi lịch sử xử lý. |

Không mặc định hai người trả lời giống nhau là một bản trùng; họ có thể cùng trải nghiệm. Ngược lại, một người gửi hai lần có thể cần xử lý theo quy tắc đã thống nhất. Không xóa chỉ vì câu trả lời không thuận với kỳ vọng.

### 7.1. Mẫu số theo từng câu

Tỷ lệ cho một câu cần dùng những người thuộc điều kiện và có câu trả lời phù hợp với định nghĩa đã nêu. Đồng thời phải báo số thuộc điều kiện, số trả lời và số thiếu để tránh che mất phần không quan sát được.

Với câu nhiều lựa chọn, tỷ lệ người chọn từng phương án có thể cộng quá 100% vì một người chọn nhiều mục. Nếu chia cho tổng lượt chọn, kết quả là tỷ trọng lượt chọn, mang nghĩa khác. Cần viết rõ đang dùng cách nào.

### 7.2. Phân tích thang đánh giá

Thang 1–5 thường biểu thị thứ tự. Báo phân bố từng mức, số hợp lệ và trung vị giúp người đọc thấy cấu trúc trả lời. Nếu báo trung bình, phải giải thích cách gán số và giới hạn của việc xem khoảng cách các mức như nhau; không để một số trung bình che những nhóm đánh giá trái chiều.

Không cộng tùy ý điểm tốc độ, độ rõ và mức tin tưởng thành một “điểm chất lượng” nếu chưa có căn cứ thiết kế. Các câu có thể đo những khía cạnh khác nhau và cần cách sử dụng riêng.

## 8. Bảng hỏi minh họa cho người lập phiếu chi

### 8.1. Mục đích và điều kiện

Mục tiêu của mẫu dưới đây là chọn chủ đề cần phân tích sâu, chưa đo chính xác tỷ lệ sai cấp từ ý kiến. Mỗi người trả lời một lần; phạm vi là người trực tiếp lập ít nhất một phiếu trong 30 ngày gần nhất. Các quy ước thời gian và câu hỏi là giả lập riêng của bài.

| Mã | Câu hỏi | Dạng và cách dùng |
|---|---|---|
| Q1 | Trong 30 ngày gần nhất, anh/chị có trực tiếp lập ít nhất một phiếu chi không? | Có/Không. Không thì kết thúc phần trải nghiệm này. |
| Q2 | Anh/chị thuộc nhóm đơn vị nào trong phạm vi khảo sát? | Mã nhóm đã thống nhất; chỉ thu mức chi tiết cần phân tích. |
| Q3 | Với phiếu gần nhất đã lập trong kỳ, anh/chị đánh giá việc theo dõi trạng thái khó hay dễ? | 1 Rất khó; 2 Khó; 3 Trung bình; 4 Dễ; 5 Rất dễ; lựa chọn riêng nếu không đủ trải nghiệm. |
| Q4 | Trong kỳ, anh/chị đã gặp những khó khăn nào sau đây? | Có thể chọn nhiều mục A–D; E không được chọn cùng mục khác. |
| Q5 | Nếu muốn, xin mô tả ngắn một tình huống khó khăn; không cần đưa dữ liệu nhận diện giao dịch thật vào câu trả lời. | Mở; phục vụ phân tích và chọn việc xác minh tiếp. |

Các phương án Q4:

- A: không rõ cần bổ sung chứng từ nào từ thông báo đã nhận.
- B: khó tra cứu trạng thái phiếu.
- C: phải nhập lại thông tin khi chuyển bước hoặc bổ sung.
- D: khó khăn khác, có thể mô tả nếu muốn.
- E: không gặp khó khăn nào trong các tình huống đã trải nghiệm trong kỳ.

Trong một bảng hỏi thật, cần thử các nhãn với đúng người dùng và xử lý trường hợp không nhớ hoặc không đủ trải nghiệm theo thiết kế. Không lấy danh sách mẫu này làm bằng chứng những khó khăn đó chắc chắn tồn tại.

### 8.2. Tách kiểm tra hiểu biết quy tắc khỏi hỏi ý kiến

Quy tắc bắt buộc của tình huống:

1. **Kiểm tra số tiền là số nguyên dương trước**, theo đơn vị đồng.
2. Hợp lệ nhưng thiếu chứng từ thì **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Hợp lệ và đủ chứng từ: **trưởng bộ phận** dưới 20.000.000 đồng; **giám đốc** từ 20.000.000 đồng.

Có thể dùng câu tình huống riêng: “Phiếu 25.000.000 đồng, số tiền hợp lệ nhưng thiếu chứng từ, bước tiếp theo là gì?” Đáp án theo dữ kiện là trả lại bổ sung và chưa chọn cấp. Nếu hỏi để kiểm tra hiểu biết, không đưa đáp án ngay trước câu trong cùng luồng rồi coi tỷ lệ đúng là hiểu biết tự có của người dùng.

Tỷ lệ người chọn sai trong câu kiến thức khác tỷ lệ giao dịch sai cấp. Nhiều người muốn bỏ bước chứng từ cũng chưa tạo thẩm quyền thay quy tắc. BA ghi nhu cầu phía sau và phân tích theo cơ chế quyết định.

## 9. Bài thực hành: tính và diễn giải phản hồi

### 9.1. Cách thu và dữ liệu giả lập

Trong bài này, có đúng 20 người được xác định đủ điều kiện, 10 thuộc đơn vị A và 10 thuộc đơn vị B. Cả 20 được mời trực tiếp và đã nhận lời mời. Có 12 người khác nhau gửi phản hồi trong kỳ; cả 12 xác nhận Q1 là Có. Không có bản gửi trùng. Đây là toàn bộ dữ kiện của bộ giả lập; chưa có thông tin trải nghiệm của tám người không phản hồi.

Mỗi dòng sau là một người trả lời. Q3 có 10 câu trả lời số hợp lệ và hai câu để trống; Q4 cả 12 đều có câu trả lời hợp lệ. Các mã A–E trong cột Q4 là khó khăn, khác với mã đơn vị A/B ở cột thứ hai.

| Người | Đơn vị | Q3: mức dễ theo dõi | Q4: mục đã chọn |
|---|---|---:|---|
| R01 | A | 1 | A, B |
| R02 | A | 2 | A |
| R03 | A | 2 | A, C |
| R04 | A | 3 | A, B |
| R05 | A | 3 | A, C, D |
| R06 | A | 3 | B |
| R07 | A | 4 | B |
| R08 | A | 4 | E |
| R09 | B | 4 | A, D |
| R10 | B | 5 | E |
| R11 | B | — | B, C |
| R12 | B | — | E |

Dấu “—” ở Q3 là bỏ trống, không phải mức 0 hoặc mức 3. Các phản hồi mở giả lập gồm:

- R01: “Thông báo chỉ nói hồ sơ thiếu, tôi không biết bổ sung phần nào.”
- R03: “Khi bổ sung tôi nhập lại thông tin đã điền.”
- R06: “Tôi không biết trạng thái hiện tại có nghĩa gì.”
- R09: “Tôi muốn có người hỗ trợ khi không biết nộp tiếp ở đâu.”

### 9.2. Yêu cầu

1. Tính tỷ lệ gửi phản hồi trong bài trên tổng người được mời; tính riêng mỗi đơn vị. Gọi rõ đây là chỉ số đơn giản của bài, không phải chọn một công thức chuẩn khảo sát khác mà chưa định nghĩa.
2. Với Q3, lập phân bố, số thiếu, trung vị và tỷ lệ chọn mức 4 hoặc 5 trong những người có câu trả lời số hợp lệ.
3. Với Q4, tính số người và tỷ lệ người chọn từng mục trên 12 người trả lời câu đó. Giải thích vì sao tỷ lệ cộng lại có thể quá 100%.
4. Mã hóa các phản hồi mở thành chủ đề; nêu ít nhất hai câu hỏi cần phỏng vấn tiếp.
5. Đánh giá ba nhận định: “40% toàn bộ người dùng thấy dễ”; “50% phiếu thiếu chứng từ”; “đơn vị B chắc chắn dùng hệ thống tốt hơn”.
6. Viết kết luận ngắn và đề xuất hai việc tiếp theo, giữ rõ giới hạn dữ liệu.

## 10. Tự đối chiếu

### 10.1. Tỷ lệ gửi phản hồi theo quy ước bài

```text
Chung = 12 / 20 × 100% = 60%
Đơn vị A = 8 / 10 × 100% = 80%
Đơn vị B = 4 / 10 × 100% = 40%
```

Đây là số người khác nhau gửi phản hồi chia người đủ điều kiện đã được mời, theo dữ kiện xác định của bài. Một chỉ số chuẩn khác có thể cần phân loại trường hợp liên hệ và điều kiện khác; không tự áp tên hoặc công thức khi chưa có định nghĩa.

Tỷ lệ khác nhau giữa A và B là thông tin về thu thập. Nó không tự chứng minh đơn vị nào hài lòng hơn, cũng chưa cho biết tám người không phản hồi nghĩ gì.

### 10.2. Q3: phân bố và dữ liệu thiếu

| Mức | Số người | Tỷ lệ trên 10 câu trả lời số hợp lệ |
|---|---:|---:|
| 1 – Rất khó | 1 | 10% |
| 2 – Khó | 2 | 20% |
| 3 – Trung bình | 3 | 30% |
| 4 – Dễ | 3 | 30% |
| 5 – Rất dễ | 1 | 10% |

Có hai người bỏ trống Q3, tương ứng 2/12, khoảng 16,7% số người gửi phản hồi. Dãy có 10 giá trị đã xếp; hai vị trí giữa đều là 3 nên trung vị là 3. Có bốn người chọn 4 hoặc 5: 4/10 = 40% trong các câu trả lời số hợp lệ.

Nếu nói tỷ lệ trên 12 người gửi phản hồi, bốn người tương ứng khoảng 33,3%, đồng thời hai người chưa có đánh giá. Hai tỷ lệ không mâu thuẫn vì mẫu số khác nhau. Không được viết 40% của cả 20 người hoặc toàn bộ người dùng đều thấy dễ.

### 10.3. Q4: nhiều lựa chọn

| Mục | Số người chọn | Tỷ lệ trên 12 người trả lời Q4 |
|---|---:|---:|
| A – Thông báo thiếu chưa rõ | 6 | 50% |
| B – Khó tra trạng thái | 5 | Khoảng 41,7% |
| C – Nhập lại thông tin | 3 | 25% |
| D – Khó khăn khác | 2 | Khoảng 16,7% |
| E – Không gặp khó khăn | 3 | 25% |

Có tổng cộng 19 lượt chọn từ 12 người, vì một người được chọn nhiều khó khăn. E chỉ xuất hiện ở người không chọn mục khác, đúng quy ước bài. Mẫu số là 12 người, không phải 19 lượt chọn. Tỷ lệ người chọn A không có nghĩa 50% phiếu thiếu chứng từ: câu hỏi đo người tự báo cáo gặp thông báo không rõ, không đếm mọi phiếu hoặc toàn bộ trường hợp thiếu.

### 10.4. Phản hồi mở

Có thể dùng các chủ đề: thông tin bổ sung chưa cụ thể, nhập lại dữ liệu, nghĩa trạng thái và nhu cầu hỗ trợ. Một phản hồi có thể mang nhiều chủ đề nếu nội dung thực sự có; cần định nghĩa mã và kiểm tra cách áp dụng nhất quán.

Không suy số người gặp khó từ số câu tự nguyện viết mở nếu chưa công bố mẫu số và cách chọn. Người không viết chưa được coi là không gặp khó. Có thể dùng phản hồi để đặt câu hỏi tiếp: thông báo nào không nêu rõ phần thiếu, tiêu chí thiếu dựa vào đâu; trạng thái nào bị hiểu sai; dữ liệu nào phải nhập lại và vì sao không được giữ?

### 10.5. Đánh giá các nhận định

- “40% toàn bộ người dùng thấy dễ” vượt phạm vi. Đúng hơn là bốn trong mười người có câu trả lời số hợp lệ Q3 chọn dễ hoặc rất dễ; hai trong mười hai người phản hồi bỏ trống.
- “50% phiếu thiếu chứng từ” sai đối tượng đo. Đúng hơn là sáu trong mười hai người chọn mục thông báo bổ sung chưa rõ trong kỳ được hỏi.
- “B chắc chắn dùng tốt hơn” chưa có căn cứ. B chỉ có bốn người phản hồi, trong đó hai người bỏ trống Q3; còn khác cách tham gia và bối cảnh chưa được phân tích.

Kết luận tham khảo: “Trong 12 người phản hồi, sáu người báo từng gặp thông báo bổ sung chưa rõ và năm người báo khó tra trạng thái. Q3 có 10 đánh giá số, trung vị 3 và bốn người chọn dễ/rất dễ; hai người bỏ trống. Kết quả gợi hai chủ đề cần phỏng vấn và dùng thử, chưa đại diện đầy đủ 20 người được mời hoặc toàn bộ vận hành.”

Việc tiếp theo có thể là xem thông báo và trạng thái trong giao dịch cụ thể với người dùng, đồng thời kiểm tra những nhóm ít phản hồi để hiểu phần thiếu. Mọi bổ sung cần theo kế hoạch và cùng định nghĩa, không tự sửa câu rồi gộp như dữ liệu không thay đổi.

## 11. Đối chiếu khảo sát với dữ liệu nghiệp vụ

Với phiếu chi, hai chỉ số vận hành cần nguồn giao dịch phù hợp:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần làm rõ giờ liên tục hay giờ làm việc, gửi lại, dữ liệu thiếu và phiếu còn chờ. Phiếu không hợp lệ hoặc thiếu chứng từ vẫn bị định tuyến là vi phạm tiếp nhận, theo dõi riêng. Mẫu số bằng 0 thì báo không có tập để đánh giá. Thiếu mốc bắt đầu xử lý thì chưa tính chờ theo công thức; không lấy thời điểm quyết định cuối thay vào mà giữ nguyên tên.

Khảo sát có thể chỉ nơi cần kiểm tra bằng SQL, nhưng tỷ lệ người nói “từng bị sai cấp” không thay được tỷ lệ phiếu sai cấp. Một người có thể gửi nhiều phiếu; mức nhớ lại, cách hiểu và số lần trải nghiệm khác nhau. Cần giữ đơn vị người và giao dịch riêng khi nối các nguồn bằng chứng.

## 12. Áp dụng vào những bài thực hành khác

**Hoàn tiền:** đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Bảng hỏi về trải nghiệm hoàn tiền không tự chứng minh giao dịch đã ghi trùng. Cần đối soát yêu cầu, lần nhận và giao dịch. Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng.

**Fit–Gap:** khảo sát người dùng giúp làm rõ nhu cầu cho hai phương án CRM, chưa thay việc kiểm chứng đáp ứng. Không chọn CRM chỉ vì nhiều người nhận ra tên hoặc thích giao diện trình diễn.

**Nhà cung cấp:** ba hồ sơ lựa chọn độc lập với Fit–Gap phải xét điều kiện trước chấm điểm. Bên chưa chứng minh đủ điều kiện bị loại ở bước đó; ý kiến ưa thích hoặc điểm khảo sát không bù điều kiện bắt buộc còn thiếu.

**API giao hàng:** người dùng tự báo cáo trạng thái khó hiểu là tín hiệu khảo sát, chưa cho biết lỗi sự kiện. Cần đối soát theo mã vận đơn và mã sự kiện để phân biệt sai thứ tự, trùng hoặc thất lạc, với nguồn kỳ vọng và điều kiện chờ trước kết luận thiếu.

## 13. Bàn giao kết quả để người khác đánh giá được

Báo cáo cần kèm mục tiêu, đối tượng, cách mời/chọn, khoảng thu thập, nguyên văn câu hỏi và lựa chọn đã dùng, phiên bản, số người theo từng bước, cách xử lý dữ liệu và giới hạn. Các tỷ lệ cần có số đếm và mẫu số; các kết luận cần gắn với quyết định hoặc việc xác minh tiếp theo.

Trong hồ sơ năng lực BA, có thể lưu bản thiết kế bảng hỏi, dữ liệu giả lập đã mã hóa và ví dụ giải thích một tỷ lệ dễ nhầm. Sản phẩm này cần thể hiện bạn đo đúng khái niệm và dùng phản hồi để hỗ trợ phân tích, thay vì chỉ tạo được một biểu đồ nhiều phần trăm.