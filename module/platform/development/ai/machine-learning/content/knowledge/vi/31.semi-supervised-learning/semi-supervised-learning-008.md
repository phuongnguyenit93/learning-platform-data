# Weak supervision và phối hợp nhiều nguồn nhãn yếu

Trong nhiều bài toán học máy, dữ liệu đầu vào có thể thu thập với chi phí thấp nhưng nhãn đúng lại đắt, chậm hoặc cần chuyên gia. Ví dụ, hàng triệu phản hồi khách hàng có sẵn trong hệ thống nhưng chỉ một phần nhỏ được nhân viên phân loại; tài liệu kỹ thuật có thể chứa từ khóa gợi ý chủ đề nhưng chưa có nhãn đáng tin cậy. Nếu chỉ chờ gán nhãn thủ công toàn bộ dữ liệu, dự án có thể không khả thi.

**Weak supervision (giám sát yếu)** giải quyết vấn đề này bằng cách khai thác nhiều nguồn tạo nhãn không hoàn hảo như quy tắc, từ điển, cơ sở tri thức, mô hình có sẵn hoặc nhãn do cộng tác viên cung cấp. Thay vì xem từng nguồn là chân lý, ta đo mức bao phủ, độ bất đồng và độ tin cậy, sau đó phối hợp chúng để tạo nhãn huấn luyện ở quy mô lớn.

Bài học thuộc chương **Học bán giám sát** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Nội dung này tập trung vào việc xây dựng nhãn từ nhiều nguồn yếu, hiểu giới hạn của nhãn tổng hợp và đánh giá mô hình bằng dữ liệu chuẩn độc lập.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích weak supervision và phân biệt nó với noisy labels, semi-supervised learning và active learning.
2. Xác định tập nhãn, không gian lớp và tập dữ liệu chưa gán nhãn cho một bài toán cụ thể.
3. Thiết kế labeling function từ quy tắc, từ khóa, từ điển, cơ sở tri thức hoặc mô hình có sẵn.
4. Biểu diễn kết quả của nhiều nguồn nhãn thành label matrix, trong đó nguồn có thể bỏ phiếu hoặc abstain.
5. Đo coverage, overlap và conflict để hiểu hành vi của từng nguồn.
6. So sánh majority vote, weighted vote và generative label model.
7. Nhận diện tương quan giữa các nguồn, mất cân bằng lớp và sai lệch do nguồn nhãn.
8. Tạo tập gold/dev/test độc lập để kiểm định nhãn yếu và mô hình cuối.
9. Xây dựng pipeline Python cơ bản để phối hợp nhãn yếu và huấn luyện bộ phân loại.
10. Theo dõi chất lượng, provenance và rủi ro của pipeline weak supervision.

## 2. Vì sao cần weak supervision?

Một pipeline học máy có giám sát thông thường cần các cặp \((x_i,y_i)\), trong đó \(x_i\) là dữ liệu đầu vào và \(y_i\) là nhãn mục tiêu. Trong thực tế, phần tạo \(x_i\) thường tự động hóa được, còn \(y_i\) có thể đòi hỏi:

- Chuyên gia hiểu lĩnh vực, chẳng hạn bác sĩ, luật sư hoặc kỹ sư bảo mật.
- Nhân viên đọc và phân loại từng hồ sơ.
- Nhiều người gán nhãn độc lập để giải quyết bất đồng.
- Thời gian chờ kết quả xảy ra sau một khoảng dài.
- Một quy trình xác minh tốn chi phí hoặc bị giới hạn bởi quyền riêng tư.

Ví dụ, một nền tảng hỗ trợ có 500.000 ticket. Nhãn billing, technical, account và other chỉ có ở 3.000 ticket đã được xử lý. Nhóm vận hành có thể tạo quy tắc từ mã lỗi, cụm từ trong nội dung và nhóm sản phẩm để gán nhãn sơ bộ cho phần còn lại. Các quy tắc không hoàn hảo, nhưng có thể tạo thêm dữ liệu huấn luyện nếu được phối hợp và kiểm tra đúng cách.

Weak supervision hữu ích khi:

- Có nhiều heuristic hoặc nguồn tri thức có thể chuyển thành tín hiệu nhãn.
- Dữ liệu chưa nhãn nhiều hơn đáng kể dữ liệu gold.
- Một nguồn riêng lẻ có coverage thấp hoặc độ chính xác không ổn định.
- Có thể kiểm tra một mẫu nhỏ bằng chuyên gia để đo chất lượng.

Nó không tự động giải quyết bài toán thiếu dữ liệu. Nếu không có nguồn tín hiệu có liên quan, việc phối hợp nhiều nguồn yếu có thể chỉ khuếch đại sai lầm.

## 3. Weak supervision và các khái niệm liên quan

Các khái niệm dưới đây có liên hệ nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Vai trò điển hình |
| --- | --- | --- |
| Weak supervision | Dùng nguồn nhãn không hoàn hảo để tạo nhãn cho dữ liệu | Sinh hoặc tổng hợp nhãn huấn luyện |
| Noisy labels | Nhãn quan sát có thể sai, bất kể được tạo bằng cách nào | Mô tả chất lượng nhãn |
| Semi-supervised learning | Kết hợp một lượng dữ liệu có nhãn với dữ liệu chưa nhãn | Khai thác cấu trúc của dữ liệu chưa nhãn |
| Self-training / pseudo-labeling | Mô hình dự đoán nhãn cho dữ liệu chưa nhãn rồi dùng dự đoán đó để huấn luyện tiếp | Tạo pseudo-label theo vòng lặp |
| Active learning | Chọn mẫu có giá trị thông tin cao để con người gán nhãn | Giảm số mẫu cần gán nhãn thủ công |
| Distant supervision | Suy ra nhãn từ nguồn bên ngoài, chẳng hạn cơ sở tri thức hoặc quan hệ đã biết | Tạo nhãn yếu từ tri thức gián tiếp |

Weak supervision thường là một cách tạo tập nhãn để huấn luyện mô hình có giám sát. Pipeline có thể kết hợp với semi-supervised learning hoặc active learning, nhưng cần ghi rõ nhãn nào đến từ nguồn nào.

Một nhãn yếu không phải nhãn gold. Nhãn gold là nhãn được xác minh theo quy trình có tiêu chí rõ ràng, thường do người có chuyên môn hoặc người gán nhãn đã qua kiểm chuẩn tạo ra. Ngay cả gold labels cũng có thể có bất đồng; vì vậy cần hướng dẫn gán nhãn và quy tắc phân xử.

## 4. Định nghĩa bài toán và không gian nhãn

Trước khi viết quy tắc, hãy xác định:

- **Đơn vị được gán nhãn:** câu, đoạn văn, ticket, giao dịch, ảnh, hồ sơ hay toàn bộ người dùng.
- **Không gian nhãn:** các lớp hợp lệ và ý nghĩa của từng lớp.
- **Định nghĩa vận hành:** điều kiện nào đủ để một ví dụ thuộc một lớp.
- **Đơn vị quyết định:** một ví dụ chỉ có một lớp hay có thể có nhiều nhãn đồng thời.
- **Phạm vi áp dụng:** nguồn dữ liệu, ngôn ngữ, thời gian và nhóm đối tượng.

Ví dụ phân loại ticket thành ba lớp:

| Mã | Nhãn | Định nghĩa |
| --- | --- | --- |
| 0 | other | Không có bằng chứng đủ rõ cho hai lớp còn lại |
| 1 | billing | Nội dung chủ yếu liên quan thanh toán, hóa đơn hoặc hoàn tiền |
| 2 | technical | Nội dung chủ yếu mô tả lỗi, gián đoạn hoặc sự cố kỹ thuật |

Nếu ticket vừa có câu hỏi hóa đơn vừa báo lỗi đăng nhập, cần quyết định bài toán là single-label hay multi-label. Không nên ép một ví dụ vào một lớp chỉ vì code hiện tại dễ triển khai hơn.

Nhãn other cũng không nên bị dùng làm nhãn mặc định cho mọi ví dụ không khớp quy tắc. Một ví dụ không có nguồn nào phát hiện có thể là **unknown/abstain**, không phải bằng chứng rằng nó thuộc lớp other.

## 5. Các nguồn tạo nhãn yếu

Nguồn nhãn yếu có thể đến từ nhiều nơi. Mỗi nguồn có phạm vi, chi phí và kiểu sai khác nhau.

### 5.1. Heuristic và quy tắc nghiệp vụ

Ví dụ:

- Ticket chứa mã PAYMENT_DECLINED có thể liên quan thanh toán.
- Hồ sơ có trường status=chargeback có thể liên quan tranh chấp giao dịch.
- Câu có cụm “không đăng nhập được” có thể liên quan tài khoản hoặc kỹ thuật.

Ưu điểm là dễ giải thích, kiểm soát và sửa. Hạn chế là quy tắc có thể bỏ sót cách diễn đạt mới, phụ thuộc chất lượng logging và trở nên lỗi thời khi sản phẩm thay đổi.

### 5.2. Từ điển, pattern và regular expression

Từ điển chuyên ngành, cụm từ khóa, biểu thức chính quy hoặc mẫu cú pháp có thể nhận diện một phần dữ liệu. Ví dụ, mã đơn hàng, mã lỗi hoặc cấu trúc địa chỉ có thể được nhận diện bằng pattern.

Cần kiểm tra biến thể chính tả, viết tắt, phủ định, đa nghĩa và ngữ cảnh. Từ “refund” trong câu “tôi không yêu cầu hoàn tiền” không nhất thiết mang cùng ý nghĩa với “xin hoàn tiền”.

### 5.3. Cơ sở tri thức và distant supervision

Có thể nối thực thể trong văn bản với knowledge base, taxonomy hoặc danh mục đã biết. Ví dụ, tên một sản phẩm được ánh xạ sang nhóm sản phẩm; một mã bệnh được ánh xạ sang ontology y tế.

Rủi ro thường gặp là entity linking sai, tri thức lỗi thời, thiếu thực thể mới và khác biệt giữa quan hệ trong cơ sở tri thức với ý nghĩa của câu đang xét.

### 5.4. Mô hình hoặc bộ phân loại có sẵn

Một mô hình đã huấn luyện có thể tạo nhãn dự đoán hoặc điểm xác suất. Nguồn này hữu ích khi mô hình được huấn luyện trên miền gần với dữ liệu đích, nhưng có thể mang theo bias, lỗi miền và calibration không phù hợp.

Không nên coi một mô hình có độ chính xác cao trên benchmark khác là nguồn gold cho dữ liệu hiện tại. Cần đo trên mẫu kiểm định thuộc đúng miền và đúng thời gian triển khai.

### 5.5. Gán nhãn từ cộng tác viên hoặc người dùng

Nhãn từ crowdsourcing, biểu mẫu phản hồi, thao tác kiểm duyệt hoặc lựa chọn của người dùng có thể cung cấp tín hiệu. Chất lượng phụ thuộc hướng dẫn, mức độ hiểu nhiệm vụ, động cơ và khả năng phân xử.

Một lượt vote không nhất thiết đại diện cho sự thật. Có thể cần nhiều người gán nhãn, câu hỏi kiểm tra chất lượng và cơ chế xử lý bất đồng.

### 5.6. Nhãn phát sinh từ quy trình vận hành

Kết quả xử lý ticket, trạng thái giao dịch, quyết định kiểm duyệt hoặc kết quả kiểm tra sau sự kiện có thể tạo nhãn. Tuy nhiên, nhãn vận hành có thể phản ánh chính sách cũ, quyết định của nhân viên hoặc điều kiện quan sát, chứ không hoàn toàn phản ánh thuộc tính cần dự đoán.

## 6. Labeling function là gì?

Một **labeling function (LF)** là một hàm nhận ví dụ đầu vào và trả về một nhãn hoặc trạng thái không đưa ra ý kiến. Với bài toán phân loại nhị phân, quy ước thường dùng:

- 1: nguồn nghiêng về lớp positive.
- 0: nguồn nghiêng về lớp negative.
- ABSTAIN hoặc -1: nguồn không đủ căn cứ để bỏ phiếu.

Với bài toán nhiều lớp, LF có thể trả về một trong các mã lớp hoặc ABSTAIN.

Ví dụ:

~~~python
ABSTAIN = -1
NEGATIVE = 0
POSITIVE = 1

def lf_positive_words(text):
    text = text.lower()
    if any(word in text for word in ("excellent", "helpful", "love")):
        return POSITIVE
    return ABSTAIN

def lf_negative_words(text):
    text = text.lower()
    if any(word in text for word in ("unhappy", "terrible", "failed", "refund")):
        return NEGATIVE
    return ABSTAIN
~~~

Đoạn mã chỉ minh họa cơ chế trả nhãn cho bài toán cảm xúc nhị phân. Từ khóa không đủ để xác định cảm xúc trong mọi ngữ cảnh; cần xét phủ định, trích dẫn, mỉa mai và mục đích sử dụng. Không dùng trực tiếp quy tắc minh họa làm nguồn gold.

Một LF tốt nên:

1. Có mục tiêu rõ, gắn với định nghĩa lớp.
2. Chỉ phát biểu khi có bằng chứng đủ mạnh; nếu không thì abstain.
3. Có thể kiểm tra và giải thích.
4. Không dùng thông tin chỉ xuất hiện sau thời điểm dự đoán.
5. Có kiểm thử cho trường hợp đúng, sai, phủ định và biên.
6. Có phiên bản để tái lập kết quả.

## 7. Coverage, overlap và conflict

Khi có nhiều LF, cần hiểu không chỉ mỗi LF chính xác đến đâu mà còn biết chúng áp dụng lên phần dữ liệu nào và bất đồng ở đâu.

Giả sử có \(n\) ví dụ và \(m\) labeling functions. Label matrix \(L\) có kích thước \(n\times m\), trong đó \(L_{ij}\) là nhãn do LF thứ \(j\) tạo cho ví dụ thứ \(i\).

### 7.1. Coverage

Coverage của LF \(j\) là tỷ lệ ví dụ mà LF đó không abstain:

\[
Coverage_j =
\frac{\#\{i:L_{ij}\ne ABSTAIN\}}{n}.
\]

Coverage cao không đồng nghĩa chất lượng cao. Một quy tắc quá rộng có thể gán nhãn cho gần như mọi ví dụ nhưng sai nhiều.

### 7.2. Overlap

Overlap cho biết bao nhiêu ví dụ được ít nhất hai LF cùng đưa ra nhãn. Nếu overlap thấp, các LF có thể bổ sung phạm vi cho nhau nhưng khó so sánh trực tiếp trên cùng mẫu.

### 7.3. Conflict

Conflict là tỷ lệ ví dụ có ít nhất hai LF đưa ra nhãn khác nhau. Conflict cao có thể cho thấy:

- Định nghĩa lớp chưa rõ.
- Quy tắc có phạm vi quá rộng.
- Các nguồn sử dụng ngữ cảnh khác nhau.
- Một số nguồn có lỗi hệ thống.
- Nhiều nguồn phụ thuộc nhau hoặc diễn giải cùng tín hiệu theo cách khác.

Không nên chỉ tối ưu conflict về 0 bằng cách xóa mọi LF bất đồng. Bất đồng có thể là tín hiệu cho thấy ví dụ khó hoặc nhãn cần được chuyên gia xem xét.

### 7.4. Ma trận nhãn minh họa

| Ví dụ | LF từ khóa | LF mã lỗi | LF mô hình | Diễn giải |
| --- | --- | --- | --- | --- |
| A | billing | billing | billing | Đồng thuận |
| B | technical | ABSTAIN | technical | Hai nguồn đồng thuận, một nguồn không áp dụng |
| C | billing | technical | technical | Có xung đột |
| D | ABSTAIN | ABSTAIN | ABSTAIN | Chưa có nhãn yếu |

Ví dụ D không nên tự động được gán vào lớp phổ biến nhất. Có thể giữ lại để gán nhãn thủ công, bổ sung nguồn hoặc xử lý bằng phương pháp semi-supervised khác.

## 8. Các cách phối hợp nhiều nguồn nhãn

Sau khi tạo label matrix, cần chuyển nhiều phiếu thành một nhãn hoặc một phân phối xác suất.

### 8.1. Majority vote

Majority vote chọn lớp có nhiều phiếu nhất trên mỗi ví dụ. Đây là baseline đơn giản, dễ kiểm tra và thường hữu ích để bắt đầu.

Hạn chế:

- Xem mọi LF có độ tin cậy như nhau.
- Một nhóm LF gần như sao chép cùng quy tắc có thể áp đảo.
- Không giải quyết hòa phiếu một cách tự nhiên.
- Không mô hình hóa độ bất định hoặc quan hệ giữa nguồn.

Khi hòa phiếu hoặc không có phiếu, nên giữ trạng thái chưa quyết định hoặc dùng quy tắc phân xử đã công bố, thay vì âm thầm chọn lớp đầu tiên.

### 8.2. Weighted vote

Weighted vote gán trọng số cho mỗi LF. Ví dụ:

\[
Score(y=k\mid x_i)=
\sum_{j=1}^{m}w_j\mathbb{1}[L_{ij}=k].
\]

Trọng số lớn hơn làm tiếng nói của nguồn đó có ảnh hưởng cao hơn. Có thể ước lượng trọng số từ tập gold/dev độc lập, kiến thức chuyên môn hoặc quy trình calibration.

Không nên dùng độ chính xác đo trên tập test để chọn trọng số. Nếu dùng cùng một tập nhỏ vừa để ước lượng trọng số vừa báo cáo hiệu năng, kết quả sẽ lạc quan.

### 8.3. Generative label model

Label model mô hình hóa cách các LF phát sinh nhãn, thường ước lượng độ chính xác tương đối và quan hệ đồng thuận/bất đồng giữa các nguồn. Từ đó, nó tạo phân phối xác suất nhãn cho từng ví dụ thay vì chỉ chọn đa số phiếu.

Một số phương pháp học các tham số này từ cấu trúc đồng xuất hiện của LF mà không cần gold label cho toàn bộ dữ liệu. Tuy nhiên, chúng dựa trên giả định thống kê; nếu các LF phụ thuộc mạnh mà mô hình không biểu diễn được, ước lượng có thể sai.

### 8.4. Kết hợp thủ công có kiểm soát

Trong một số bài toán rủi ro cao hoặc ít nguồn, chuyên gia có thể thiết kế quy tắc ưu tiên: nguồn nào được tin cậy cho trường hợp nào, khi nào cần phân xử, khi nào phải abstain. Đây vẫn là một dạng aggregation nếu quy tắc rõ, có phiên bản và được kiểm định.

Không có một phương pháp tổng hợp tối ưu cho mọi dự án. Hãy bắt đầu bằng majority vote làm mốc, sau đó chỉ tăng độ phức tạp khi có bằng chứng rằng phương pháp mới cải thiện chất lượng trên gold/dev.

## 9. Label model và giả định thống kê

Một generative label model thường cần ước lượng những yếu tố như:

- Độ chính xác của mỗi LF.
- Khuynh hướng một LF thiên về một lớp.
- Tần suất LF abstain.
- Mức độ các LF đồng thuận hoặc phụ thuộc.
- Tỷ lệ lớp (class prior), nếu mô hình sử dụng thông tin này.

Một trực giác phổ biến là nếu nhiều nguồn có độ chính xác tốt hơn ngẫu nhiên và sai số không hoàn toàn trùng nhau, sự đồng thuận có thể giúp suy ra nhãn ẩn. Nhưng “nhiều phiếu” chỉ có ý nghĩa khi biết các phiếu đó độc lập đến mức nào.

Ví dụ, ba LF đều kiểm tra cùng một từ khóa invoice không tương đương ba nguồn tri thức độc lập. Nếu từ khóa đó gây hiểu nhầm, cả ba có thể sai cùng lúc. Một LF từ mã sự kiện backend và một LF từ nội dung tự do có thể bổ sung thông tin khác nhau hơn.

Một số giả định cần xem xét:

1. **Conditional independence:** một số label model giả định LF độc lập có điều kiện theo nhãn thật. Vi phạm giả định có thể làm độ tin cậy bị phóng đại.
2. **Stationarity:** độ chính xác của LF không đổi quá mạnh theo thời gian hoặc miền dữ liệu. Quy tắc cũ có thể suy giảm khi sản phẩm và ngôn ngữ thay đổi.
3. **Identifiability:** chỉ từ mẫu đồng thuận có thể không đủ thông tin để phân biệt nguồn tốt và nguồn cùng sai. Cần thêm giả định, nguồn neo hoặc gold set.
4. **Class prior:** nếu tỷ lệ lớp bị giả định sai, xác suất nhãn tổng hợp có thể lệch.

Vì vậy, label model không phải máy phát hiện chân lý. Cần kiểm định đầu ra bằng mẫu gold độc lập và phân tích theo từng lớp.

## 10. Xử lý tương quan và trùng lặp giữa nguồn

Nguồn nhãn có thể tương quan vì:

- Cùng dùng một từ điển hoặc tập từ khóa.
- Một nguồn được tạo từ kết quả của nguồn khác.
- Nhiều mô hình dùng chung dữ liệu huấn luyện.
- Các heuristic cùng phản ứng với một trường dữ liệu.
- Một nguồn được cập nhật dựa trên dự đoán của pipeline hiện tại.

Các cách giảm rủi ro:

- Gộp các LF gần như trùng lặp hoặc đánh dấu chúng thuộc cùng một nhóm nguồn.
- Đo conflict và agreement trên tập mẫu được lấy có chủ đích.
- Kiểm tra ablation: bỏ từng nguồn hoặc từng nhóm nguồn rồi so sánh chất lượng.
- Dùng mô hình biểu diễn dependency nếu label model hỗ trợ và có đủ dữ liệu.
- Không đếm nhiều lần một tín hiệu gốc chỉ vì nó được biến thành nhiều quy tắc.

Agreement cao giữa hai LF không chứng minh cả hai đúng. Hãy lấy mẫu những trường hợp đồng thuận để đo false agreement, bên cạnh việc xem xét các trường hợp conflict.

## 11. Mất cân bằng lớp và độ tin cậy của nhãn

Nhãn yếu có thể làm lệch tỷ lệ lớp. Ví dụ, một LF dựa trên từ khóa fraud có thể chỉ phát hiện một nhóm nhỏ positive; phần lớn ví dụ khác bị abstain. Ngược lại, quy tắc mặc định có thể tạo quá nhiều negative.

Các bước cần làm:

- So sánh phân phối lớp từ weak labels với phân phối trên gold set.
- Báo precision/recall hoặc confusion matrix theo từng lớp, không chỉ accuracy tổng.
- Xem coverage riêng theo lớp và theo phân khúc dữ liệu.
- Cân nhắc class weighting hoặc sampling khi huấn luyện downstream model, nhưng chỉ sau khi xác định lệch đến từ nhãn hay từ dữ liệu.
- Không cân bằng lớp bằng cách sửa tỷ lệ nhãn yếu một cách tùy tiện.

Nếu label model xuất ra xác suất, cần kiểm tra calibration trên gold/dev. Xác suất 0,9 chỉ nên được diễn giải là độ tin cậy cao khi thực nghiệm cho thấy các dự đoán ở vùng đó thực sự đúng với tần suất tương ứng.

## 12. Tạo dữ liệu weakly labeled

Một pipeline dữ liệu thường gồm:

1. Chuẩn hóa đầu vào và định danh duy nhất mỗi ví dụ.
2. Xác định snapshot dữ liệu và thời điểm tạo nhãn.
3. Chạy tất cả LF trên cùng một tập ví dụ.
4. Lưu label matrix cùng phiên bản LF.
5. Tính coverage, overlap, conflict và phân phối phiếu.
6. Tổng hợp nhãn bằng baseline hoặc label model.
7. Giữ lại xác suất, trạng thái abstain và thông tin provenance.
8. Chọn mẫu để con người kiểm tra và tạo gold/dev.

Không nên chỉ lưu nhãn cuối cùng. Hãy giữ lại:

- ID của ví dụ và phiên bản dữ liệu.
- Nhãn do từng LF phát ra.
- Phiên bản code/quy tắc hoặc mô hình nguồn.
- Thời điểm và cấu hình chạy.
- Nhãn tổng hợp và xác suất tương ứng.
- Trạng thái được chuyên gia sửa hoặc phân xử.

Lưu nguồn gốc cho phép điều tra tại sao một ví dụ có nhãn cụ thể, tái tạo tập huấn luyện và đánh giá tác động khi thay đổi một LF.

## 13. Huấn luyện mô hình downstream

Sau khi tổng hợp nhãn, có thể huấn luyện mô hình phân loại hoặc hồi quy tùy bài toán.

Một số lựa chọn:

- Dùng nhãn tổng hợp cứng (hard labels) như target thông thường.
- Chỉ giữ ví dụ có độ tin cậy vượt ngưỡng đã chọn trên dev.
- Dùng xác suất nhãn (soft labels) nếu thuật toán hỗ trợ.
- Dùng confidence làm sample weight, với điều kiện confidence đã được kiểm định.
- Kết hợp gold labels với weak labels và gán trọng số khác nhau.

Nhãn yếu không nhất thiết tốt hơn nhãn ít nhưng chính xác. Một chiến lược thực tế là huấn luyện baseline trên gold-only, sau đó so sánh với gold + weak labels trên cùng test set. Cần giữ test gold không tham gia viết LF, chọn ngưỡng, ước lượng trọng số hoặc điều chỉnh label model.

Mô hình downstream có thể học chính xác các lỗi có hệ thống trong weak labels. Thêm nhiều dữ liệu yếu không bảo đảm hiệu năng tăng; cần so sánh bằng thí nghiệm có kiểm soát.

## 14. Tập gold, development và test

Một dự án weak supervision vẫn cần dữ liệu được gán nhãn đáng tin cậy để kiểm tra.

| Tập | Mục đích | Có được dùng để điều chỉnh không? |
| --- | --- | --- |
| Gold train (nếu có) | Huấn luyện có giám sát hoặc làm dữ liệu neo | Có, theo quy trình đã định |
| Gold dev/validation | Chọn LF, trọng số, ngưỡng và cấu hình | Có |
| Gold test | Báo cáo hiệu năng cuối | Không |
| Unlabeled pool | Chạy LF và tạo weak labels | Không có nhãn gold mặc định |

Gold set nên phản ánh phân phối triển khai, đồng thời có thể lấy thêm mẫu có chủ đích cho lớp hiếm hoặc trường hợp khó. Nếu lấy mẫu có chủ đích, cần ghi rõ cách lấy và dùng trọng số thích hợp khi muốn ước lượng metric theo phân phối tự nhiên.

Hướng dẫn gán nhãn gold phải nêu tiêu chí, ví dụ biên, cách xử lý thiếu thông tin và cơ chế phân xử. Với tác vụ chủ quan, nên báo mức đồng thuận giữa người gán nhãn và mô tả những lớp có ranh giới không rõ.

## 15. Chia tập và ngăn data leakage

Leakage có thể xảy ra trước cả khi huấn luyện mô hình:

- LF sử dụng một cột được tạo sau khi kết quả mục tiêu đã xảy ra.
- Một rule được viết dựa trên nhãn test sau khi xem lỗi.
- Dữ liệu trùng hoặc gần trùng xuất hiện ở train và test.
- Cùng một khách hàng, hồ sơ hoặc sự kiện lọt vào nhiều tập khi mục tiêu cần đánh giá trên thực thể mới.
- Mô hình nguồn đã được huấn luyện trên chính benchmark test.
- Một nguồn nhãn dùng dữ liệu tương lai hoặc taxonomy chỉ có sau thời điểm dự đoán.

Chia tập theo đúng câu hỏi tổng quát hóa:

- Nếu triển khai trên dữ liệu tương lai, ưu tiên chronological split.
- Nếu cần tổng quát hóa sang khách hàng mới, group split theo customer/entity.
- Nếu có nhiều bản ghi từ một sự kiện, gom chúng vào cùng một partition.
- Nếu dữ liệu có ngôn ngữ, khu vực hoặc nguồn khác nhau, đánh giá theo các miền liên quan.

Mọi LF và feature phải chỉ sử dụng thông tin có sẵn tại prediction time. Gold test chỉ được mở ở bước đánh giá cuối.

## 16. Đánh giá chất lượng nguồn nhãn và mô hình

Không dùng một metric duy nhất để kết luận pipeline tốt.

### 16.1. Đánh giá labeling functions

Trên gold/dev, có thể đo:

- Coverage: tỷ lệ ví dụ LF đưa ra nhãn.
- Precision khi LF dự đoán một lớp.
- Recall trên các ví dụ gold thuộc lớp mục tiêu.
- Confusion matrix theo lớp.
- Conflict và false agreement.
- Hiệu năng theo ngôn ngữ, thời gian, nhóm dữ liệu và nguồn.

Một LF precision cao nhưng coverage rất thấp vẫn có thể hữu ích như nguồn tín hiệu chuyên biệt. Một LF coverage cao nhưng precision thấp có thể làm nhiễu cả hệ thống.

### 16.2. Đánh giá nhãn tổng hợp

So sánh weak labels với gold labels trên cùng các ví dụ:

- Accuracy và macro-F1.
- Precision/recall theo lớp.
- Confusion matrix.
- Calibration và Brier score nếu có xác suất.
- Tỷ lệ ví dụ bị abstain hoặc có confidence thấp.

Nếu gold set được lấy theo mẫu phân tầng, hãy phân biệt metric trên mẫu đánh giá với ước lượng theo phân phối triển khai.

### 16.3. Đánh giá mô hình cuối

Huấn luyện các baseline có thể so sánh:

1. Gold-only.
2. Majority-vote weak labels.
3. Weighted vote hoặc label model.
4. Kết hợp gold + weak labels.

Đánh giá tất cả trên cùng gold test, cùng split và cùng metric. Báo cả hiệu năng tổng thể, hiệu năng từng lớp và các nhóm dữ liệu quan trọng. Nếu mô hình được dùng trong quy trình có người duyệt, có thể đo thêm tỷ lệ chuyển cho chuyên gia và tỷ lệ sửa nhãn.

## 17. Thực hành Python: tạo label matrix và majority vote

Ví dụ sau dùng phân loại cảm xúc nhị phân cho phản hồi tiếng Anh. Quy ước 1 = positive, 0 = negative, -1 = abstain. Từ khóa chỉ là heuristic minh họa; trong dự án thật phải xây dựng từ định nghĩa nhãn và kiểm định bằng gold set.

~~~python
import numpy as np

ABSTAIN = -1
NEGATIVE = 0
POSITIVE = 1

texts = [
    "The support team was excellent and very helpful",
    "I am unhappy with the service and want a refund",
    "The delivery arrived yesterday",
    "Terrible experience, the product failed",
    "I love the new features",
    "The refund was processed quickly and the support was helpful",
]

def lf_positive_words(text):
    text = text.lower()
    if any(word in text for word in ("excellent", "helpful", "love")):
        return POSITIVE
    return ABSTAIN

def lf_negative_words(text):
    text = text.lower()
    if any(word in text for word in ("unhappy", "terrible", "failed", "refund")):
        return NEGATIVE
    return ABSTAIN

label_functions = [
    lf_positive_words,
    lf_negative_words,
]

# Mỗi hàng là một ví dụ; mỗi cột là một labeling function.
L = np.asarray(
    [[lf(text) for lf in label_functions] for text in texts],
    dtype=np.int8,
)

def majority_vote(row):
    votes = row[row != ABSTAIN]
    if len(votes) == 0:
        return ABSTAIN

    labels, counts = np.unique(votes, return_counts=True)
    winners = labels[counts == counts.max()]
    if len(winners) != 1:
        return ABSTAIN
    return int(winners[0])

weak_labels = np.asarray([majority_vote(row) for row in L])

coverage_per_lf = (L != ABSTAIN).mean(axis=0)
overlap_rate = ((L != ABSTAIN).sum(axis=1) >= 2).mean()

def is_conflict(row):
    votes = np.unique(row[row != ABSTAIN])
    return len(votes) > 1

conflict_rate = np.mean([is_conflict(row) for row in L])

print("Label matrix:\n", L)
print("Weak labels:", weak_labels)
print("Coverage per LF:", coverage_per_lf)
print("Overlap rate:", overlap_rate)
print("Conflict rate:", conflict_rate)
~~~

Diễn giải:

- Dòng toàn -1 không có nguồn nào áp dụng; giữ unknown thay vì tự gán negative.
- Coverage cho biết phạm vi từng LF, không cho biết LF đúng hay sai.
- Overlap cho biết nhiều nguồn cùng bỏ phiếu trên một ví dụ.
- Conflict cho biết có bất đồng giữa các LF; cần xem mẫu cụ thể để hiểu nguyên nhân.
- Majority vote là baseline; ví dụ nhỏ này không đủ để kết luận về chất lượng mô hình.
- Ví dụ cuối có cả từ refund và helpful nên hai LF đưa ra nhãn trái ngược; đây là trường hợp cần xem ngữ cảnh thay vì tin một từ khóa đơn lẻ.

## 18. Thực hành: weighted vote và huấn luyện mô hình

Nếu có gold/dev set, có thể ước lượng độ chính xác của LF trên phần ví dụ mà LF thực sự đưa ra nhãn. Đoạn mã dưới đây minh họa weighted vote đơn giản cho phân loại nhị phân. Trong thực tế, nên xem precision/recall theo lớp và độ bất định do kích thước mẫu nhỏ.

~~~python
import numpy as np

ABSTAIN = -1

def estimate_lf_accuracy(L_dev, y_dev, n_classes=2):
    weights = []
    for j in range(L_dev.shape[1]):
        covered = L_dev[:, j] != ABSTAIN
        if covered.sum() == 0:
            weights.append(0.0)
            continue
        accuracy = (L_dev[covered, j] == y_dev[covered]).mean()
        # Chỉ dùng phần độ chính xác vượt mức ngẫu nhiên làm trọng số đơn giản.
        weights.append(max(float(accuracy) - 1.0 / n_classes, 0.0))
    return np.asarray(weights)

def weighted_vote(row, weights, n_classes=2):
    scores = np.zeros(n_classes, dtype=float)
    for label, weight in zip(row, weights):
        if label != ABSTAIN:
            scores[int(label)] += weight

    if scores.sum() == 0 or np.sum(scores == scores.max()) != 1:
        return ABSTAIN
    return int(scores.argmax())

# L_dev và y_dev phải đến từ gold development set độc lập.
# Không dùng gold test để ước lượng weights.
# weights = estimate_lf_accuracy(L_dev, y_dev)
# y_weak = np.asarray([weighted_vote(row, weights) for row in L_train])
~~~

Trọng số trong ví dụ là heuristic đơn giản dựa trên độ chính xác vượt mức ngẫu nhiên; nó không thay thế ước lượng độ tin cậy có xét bất định, tỷ lệ lớp hoặc dependency giữa LF. Với dữ liệu ít, một LF có accuracy cao trên dev nhỏ vẫn có thể không ổn định.

Khi đã có nhãn tổng hợp, có thể dùng chúng để huấn luyện một bộ phân loại downstream. Ví dụ khung sau dùng scikit-learn; X_train là feature matrix đã được tạo chỉ từ thông tin có sẵn tại thời điểm dự đoán.

~~~python
from sklearn.linear_model import LogisticRegression

# probs_train là phân phối nhãn do label model tạo ra cho dữ liệu train.
# Chọn ngưỡng confidence bằng gold/dev, không chọn bằng test.
confidence = probs_train.max(axis=1)
predicted_class = probs_train.argmax(axis=1)
keep = confidence >= selected_threshold

model = LogisticRegression(max_iter=1000, class_weight="balanced")
model.fit(
    X_train[keep],
    predicted_class[keep],
    sample_weight=confidence[keep],
)

# Đánh giá duy nhất trên gold test độc lập.
# predictions = model.predict(X_gold_test)
~~~

Đoạn khung trên giả định đã có probs_train, X_train và selected_threshold từ pipeline trước đó. Không được lấy threshold tùy ý rồi tuyên bố đó là tối ưu; hãy chọn bằng dev set và báo số ví dụ bị loại khi áp dụng ngưỡng.

## 19. Dùng label model trong một pipeline thực tế

Một thư viện như Snorkel cung cấp abstraction cho labeling functions, label matrix và label model. API cụ thể có thể thay đổi theo phiên bản, vì vậy cần kiểm tra tài liệu của phiên bản đang cài trước khi triển khai.

Một workflow khái quát:

1. Viết LF độc lập và kiểm thử trên ví dụ biên.
2. Áp dụng LF lên tập train chưa gán nhãn để tạo L_train.
3. Kiểm tra coverage, overlap, conflict và phân phối lớp.
4. Fit label model trên L_train, với class balance hoặc thông tin dev nếu phương pháp hỗ trợ.
5. Tạo probs_train hoặc nhãn tổng hợp.
6. Chọn ngưỡng/confidence bằng gold dev.
7. Huấn luyện mô hình downstream.
8. Đánh giá trên gold test chưa từng dùng trong các bước trước.

Ví dụ khung dùng Snorkel:

~~~python
from snorkel.labeling.model import LabelModel

# L_train có shape (n_examples, n_labeling_functions).
# Mã lớp phải nhất quán với cardinality.
label_model = LabelModel(cardinality=2, verbose=False)
label_model.fit(
    L_train=L_train,
    n_epochs=500,
    log_freq=100,
    seed=123,
)

probs_train = label_model.predict_proba(L=L_train)
weak_predictions = probs_train.argmax(axis=1)
confidence = probs_train.max(axis=1)
~~~

Đây là minh họa cách gọi phổ biến, không thay thế việc đọc API theo phiên bản. Label model cần đủ tín hiệu và giả định phù hợp; nếu các LF trùng lặp mạnh hoặc đều sai theo cùng cách, xác suất dự đoán có thể tự tin nhưng sai.

## 20. Ví dụ thiết kế nhiều nguồn nhãn cho ticket hỗ trợ

Giả sử cần phân loại ticket thành billing, technical và account. Một tập dữ liệu có các trường subject, body, product_code, error_code và resolution_code.

| Nguồn | Quy tắc gợi ý | Điểm mạnh | Rủi ro |
| --- | --- | --- | --- |
| Từ khóa thanh toán | Cụm từ hóa đơn, thanh toán, chargeback | Dễ giải thích | Từ khóa có thể xuất hiện trong ngữ cảnh phủ định |
| Mã lỗi | Mapping error code đã được xác minh | Tín hiệu cấu trúc rõ | Mapping có thể lỗi thời |
| Taxonomy sản phẩm | Sản phẩm/nhóm tính năng liên quan | Bổ sung ngữ cảnh | Sản phẩm có thể phục vụ nhiều loại vấn đề |
| Mô hình văn bản cũ | Dự đoán lớp từ subject và body | Bao phủ cách diễn đạt đa dạng | Kế thừa bias và lỗi miền |
| Resolution code | Loại xử lý cuối cùng | Có thể là tín hiệu vận hành hữu ích | Có nguy cơ leakage nếu chỉ có sau khi ticket được xử lý |

Resolution code chỉ được dùng nếu nó có sẵn tại thời điểm dự đoán. Nếu mục tiêu là phân loại ticket ngay khi nhận, dùng resolution code tương lai sẽ làm mô hình đánh giá cao giả tạo.

Quy trình đề xuất:

1. Lấy mẫu ticket theo thời gian và theo sản phẩm.
2. Tạo hướng dẫn gán nhãn gold cho ba lớp.
3. Viết LF từ subject/body và trường metadata có sẵn tại prediction time.
4. Không đưa trường hậu xử lý vào LF cho tác vụ dự đoán lúc tiếp nhận.
5. Đo coverage/precision từng LF và conflict theo lớp.
6. Xem xét các ticket bất đồng hoặc không có phiếu.
7. So sánh majority vote, label model và gold-only baseline.
8. Đánh giá trên giai đoạn thời gian sau, rồi phân tích lỗi theo sản phẩm và nhóm ticket.

## 21. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi weak label là gold | Đánh giá mô hình quá lạc quan | Giữ gold/dev/test độc lập |
| Mọi LF đều có trọng số bằng nhau | Nguồn yếu có thể áp đảo | Đo trên dev và thử weighted/label model |
| Tạo nhiều LF gần như trùng nhau | Đếm lặp một tín hiệu | Phân nhóm nguồn và kiểm tra dependency |
| Không dùng ABSTAIN | Buộc nguồn đoán khi thiếu bằng chứng | Cho phép LF không đưa ra ý kiến |
| Gán unknown thành negative | Tạo nhãn sai có hệ thống | Giữ trạng thái unknown riêng |
| Chỉ đo coverage | Nguồn bao phủ rộng nhưng sai có thể bị xem là tốt | Đo precision/recall trên gold |
| Bỏ qua conflict | Không phát hiện định nghĩa lớp mơ hồ | Kiểm tra mẫu bất đồng |
| Chọn threshold bằng test | Rò rỉ thông tin đánh giá | Chọn bằng dev, báo cáo một lần trên test |
| Dùng trường hậu xử lý | Data leakage | Kiểm tra thời điểm có sẵn của từng feature |
| Chỉ báo accuracy | Che giấu lỗi ở lớp hiếm | Báo macro-F1 và metric theo lớp |
| Không lưu phiên bản LF | Không tái lập được tập nhãn | Version hóa code, cấu hình và dữ liệu |
| Không theo dõi drift | LF cũ suy giảm mà không được phát hiện | Audit theo thời gian và theo miền |

## 22. Quy trình xây dựng weak supervision từ đầu

Một quy trình có thể triển khai theo các bước:

1. **Định nghĩa mục tiêu:** xác định đơn vị dự đoán, lớp và thời điểm dự đoán.
2. **Kiểm tra dữ liệu:** xác định nguồn, schema, missing, duplicate và quyền sử dụng.
3. **Tạo gold set nhỏ:** viết hướng dẫn gán nhãn và phân xử bất đồng.
4. **Liệt kê nguồn yếu:** heuristic, pattern, knowledge base, mô hình cũ hoặc nhãn vận hành.
5. **Viết labeling functions:** mỗi LF có phạm vi, điều kiện và trạng thái abstain rõ.
6. **Tạo label matrix:** chạy cùng phiên bản LF trên snapshot dữ liệu đã định.
7. **Phân tích nguồn:** coverage, overlap, conflict, class distribution và ví dụ sai.
8. **Chọn cách tổng hợp:** majority vote làm baseline; thử weighted vote hoặc label model nếu cần.
9. **Kiểm định nhãn:** đo trên gold dev, kiểm tra theo lớp và phân khúc.
10. **Huấn luyện downstream:** so sánh gold-only với các phương án có weak labels.
11. **Đánh giá cuối:** dùng gold test độc lập, cùng split và metric.
12. **Vận hành:** lưu provenance, version, drift, lỗi và quy trình cập nhật.

Không nhất thiết phải dùng generative label model ngay từ đầu. Nếu majority vote đã đủ tốt và dễ giải thích, phương pháp đơn giản có thể là lựa chọn phù hợp hơn.

## 23. Bài tập thực hành

Các dữ kiện dưới đây là **giả định để luyện tập**, không phải kết quả từ một hệ thống thực tế.

### Bài A — Phân biệt nhãn yếu và nhãn gold

Một nhóm có 20.000 email hỗ trợ chưa gán nhãn. Họ tạo một quy tắc dựa trên từ khóa invoice, một quy tắc dựa trên mã sự kiện và một mô hình phân loại cũ.

1. Vì sao ba nguồn này đều có thể tạo weak labels?
2. Cần thêm dữ liệu nào để kiểm định độ chính xác của chúng?
3. Vì sao không nên gọi nhãn majority vote là gold?

### Bài B — Tính coverage, overlap và conflict

Label matrix của bốn ví dụ và ba LF:

| Ví dụ | LF1 | LF2 | LF3 |
| --- | ---: | ---: | ---: |
| A | 1 | 1 | -1 |
| B | 0 | -1 | 0 |
| C | 1 | 0 | 1 |
| D | -1 | -1 | -1 |

1. Tính coverage của từng LF.
2. Tính overlap rate nếu overlap nghĩa là có ít nhất hai LF bỏ phiếu.
3. Tính conflict rate nếu conflict nghĩa là có ít nhất hai nhãn khác nhau.
4. Ví dụ D nên được xử lý thế nào?

### Bài C — Chọn cách tổng hợp

Một ví dụ có bốn LF bỏ phiếu: billing, billing, technical, billing. Hai LF đầu tiên được tạo từ cùng một từ điển; LF thứ ba đến từ mã hệ thống; LF thứ tư đến từ mô hình cũ.

1. Majority vote chọn lớp nào?
2. Vì sao ba phiếu billing không nhất thiết là ba nguồn bằng chứng độc lập?
3. Cần làm gì trước khi tin kết quả tổng hợp?

### Bài D — Phát hiện leakage

Một nhóm muốn dự đoán ticket thuộc lớp technical ngay khi ticket được tạo. Họ dùng resolution_code, trường chỉ được điền sau khi nhân viên xử lý xong, làm labeling function.

1. Vấn đề nằm ở đâu?
2. Có thể dùng trường này để làm gì nếu không dùng cho prediction-time label?
3. Nêu hai nguồn thay thế có thể có sẵn lúc ticket được tạo.

### Bài E — Đánh giá nhãn tổng hợp

Trên gold dev gồm 200 ví dụ, majority vote đạt accuracy 86% nhưng recall của lớp hiếm chỉ 42%. Một label model đạt accuracy 84% và recall lớp hiếm 68%.

1. Có thể kết luận majority vote tốt hơn không?
2. Metric và mục tiêu sản phẩm nào cần xem thêm?
3. Nên chọn phương án nào nếu bỏ sót lớp hiếm có chi phí cao? Giải thích điều kiện cần kiểm tra.

## 24. Gợi ý đáp án và tự đối chiếu

**Bài A.**

1. Cả ba nguồn đều đưa ra nhãn gián tiếp và có thể sai: từ khóa bỏ qua ngữ cảnh, mã sự kiện có thể mapping sai hoặc mô hình cũ lệch miền.
2. Cần một gold set được gán nhãn theo hướng dẫn rõ, có thể có nhiều người gán nhãn và phân xử các trường hợp bất đồng.
3. Majority vote chỉ là cách tổng hợp phiếu, không chứng minh các nguồn đúng hay độc lập.

**Bài B.**

1. LF1 bỏ phiếu 3/4 nên coverage 75%; LF2 bỏ phiếu 2/4 nên coverage 50%; LF3 bỏ phiếu 2/4 nên coverage 50%.
2. A, B và C có ít nhất hai phiếu; overlap rate là 3/4 = 75%.
3. Chỉ C có nhãn khác nhau; conflict rate là 1/4 = 25%.
4. D chưa có nguồn nào đưa ra nhãn; giữ unknown/abstain, lấy mẫu để gán nhãn hoặc bổ sung nguồn.

**Bài C.**

1. Majority vote chọn billing với ba phiếu so với một phiếu technical.
2. Hai LF đầu chia sẻ cùng từ điển nên có thể cùng mắc một lỗi; số phiếu không phản ánh số nguồn độc lập.
3. Kiểm tra nguồn gốc, đo trên gold/dev, phân tích conflict và thử ablation theo nhóm nguồn.

**Bài D.**

1. resolution_code chỉ có sau xử lý nên không có sẵn tại thời điểm dự đoán; dùng nó gây temporal leakage.
2. Nó có thể hỗ trợ tạo nhãn hậu kiểm hoặc phân tích kết quả xử lý, nếu định nghĩa target và quan hệ thời gian phù hợp.
3. Có thể dùng subject/body, product code, error code đã có lúc tiếp nhận hoặc tín hiệu người dùng cung cấp tại thời điểm tạo ticket.

**Bài E.**

1. Không thể kết luận chỉ từ accuracy. Majority vote có thể tốt hơn trên lớp phổ biến nhưng bỏ sót lớp hiếm.
2. Cần xem precision, recall, F1 theo lớp, confusion matrix, calibration, chi phí false positive/false negative và hiệu năng trên các nhóm dữ liệu.
3. Label model có thể phù hợp hơn nếu recall lớp hiếm là ưu tiên và kết quả đó ổn định trên mẫu độc lập. Cần kiểm tra kích thước mẫu, khoảng tin cậy, precision của lớp hiếm, threshold và gold test trước khi chọn.

## 25. Checklist và ghi nhớ

**Bài toán và dữ liệu**

- [ ] Đã xác định đơn vị dự đoán, thời điểm dự đoán và không gian nhãn.
- [ ] Đã phân biệt unknown, abstain và negative.
- [ ] Đã kiểm tra quyền sử dụng, chất lượng và thời gian có sẵn của dữ liệu.
- [ ] Đã tạo gold/dev/test theo quy trình gán nhãn có thể giải thích.

**Nguồn nhãn yếu**

- [ ] Mỗi LF có mục tiêu, phạm vi và phiên bản rõ ràng.
- [ ] LF có thể abstain khi thiếu bằng chứng.
- [ ] Đã đo coverage, overlap và conflict.
- [ ] Đã kiểm tra nguồn trùng lặp, dependency và false agreement.
- [ ] Đã phân tích chất lượng theo lớp và phân khúc.

**Tổng hợp và học máy**

- [ ] Majority vote được dùng làm baseline khi phù hợp.
- [ ] Weighted vote/label model được kiểm định bằng dev độc lập.
- [ ] Confidence và threshold đã được kiểm tra calibration.
- [ ] Đã so sánh gold-only với các cấu hình weak labels.
- [ ] Test gold không được dùng để viết LF hoặc chọn cấu hình.

**Vận hành**

- [ ] Lưu label matrix, provenance, phiên bản dữ liệu và phiên bản LF.
- [ ] Theo dõi drift và thay đổi quy tắc.
- [ ] Có quy trình xử lý ví dụ conflict, abstain và lỗi nghiêm trọng.
- [ ] Có thể tái tạo tập nhãn và kết quả huấn luyện.

Ghi nhớ:

- Weak supervision dùng nhiều nguồn nhãn không hoàn hảo để mở rộng dữ liệu huấn luyện; nó không biến nhãn yếu thành sự thật.
- Labeling function nên phát biểu khi có căn cứ và abstain khi không đủ thông tin.
- Coverage đo phạm vi, overlap đo mức cùng tham gia, conflict đo bất đồng; không metric nào trong số đó tự chứng minh độ chính xác.
- Majority vote là baseline hữu ích nhưng bỏ qua khác biệt về chất lượng và sự phụ thuộc giữa nguồn.
- Weighted vote và generative label model có thể cải thiện việc tổng hợp, nhưng cần giả định phù hợp và kiểm định độc lập.
- Gold/dev/test phải được tách rõ; tuyệt đối không dùng test để tinh chỉnh nguồn nhãn.
- Chất lượng pipeline phụ thuộc cả nhãn, feature, thời điểm, phân phối triển khai và khả năng tái lập.

Trong module **AI_MACHINE_LEARNING**, phối hợp nhiều nguồn nhãn yếu là một cách chuẩn bị dữ liệu có hệ thống trước khi huấn luyện mô hình cổ điển hoặc mô hình phức tạp hơn. Giá trị của phương pháp không nằm ở số lượng quy tắc, mà ở khả năng tạo thêm tín hiệu có ích, đo được sai số và chứng minh mô hình tổng quát hóa tốt hơn trên dữ liệu gold độc lập.
