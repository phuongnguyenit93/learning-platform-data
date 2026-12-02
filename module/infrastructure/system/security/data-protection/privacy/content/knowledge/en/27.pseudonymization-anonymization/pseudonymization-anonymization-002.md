# Anonymization là gì?

Trong chương **Pseudonymization và anonymization** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, *anonymization* thường được dịch là **ẩn danh hóa dữ liệu**: xử lý dữ liệu theo cách khiến thông tin **không còn gắn với một cá nhân có thể được nhận diện**, xét trong bối cảnh, phương tiện, thông tin bổ trợ và khả năng nhận diện lại có liên quan. Mục tiêu của ẩn danh hóa không chỉ là giấu tên trên giao diện. Điều quan trọng là một người quan sát có thể **tách riêng, liên kết hoặc suy ra thông tin về cá nhân** từ kết quả hay không.

Ví dụ, nền tảng học tập muốn công bố báo cáo về chất lượng khóa học. Bảng gốc có họ tên, email, khóa học, số lần đăng nhập, bài nộp, điểm số và thời gian học. Xóa hai cột *họ tên* và *email* chưa đủ để gọi toàn bộ bảng là ẩn danh: một học viên duy nhất của lớp hiếm, kết hợp điểm và mốc thời gian chính xác, vẫn có thể được nhận diện qua lịch học hoặc thông tin công khai. Nếu thay email bằng hàm băm cố định, người có danh sách email có thể thử băm để đối chiếu. Ngay cả khi không xác định tên, họ vẫn có thể biết **các bản ghi thuộc cùng một người** và suy luận những đặc điểm riêng tư.

Một báo cáo an toàn hơn có thể chỉ hiển thị tỷ lệ hoàn thành của những nhóm đủ lớn, bỏ các thuộc tính không cần, giảm độ chi tiết về thời gian và kiểm soát các truy vấn có thể kết hợp để nhận diện cá nhân. Nhưng kết luận “đã ẩn danh” vẫn cần **đánh giá rủi ro trong môi trường nhận dữ liệu**, không thể chỉ dựa vào việc dùng một kỹ thuật hay một ngưỡng số lượng duy nhất.

> **Luận điểm cốt lõi:** *Ẩn danh hóa là mục tiêu/kết quả cần được đánh giá*, không đồng nghĩa với một phép biến đổi đơn lẻ. **Pseudonymization** (giả danh hóa), mã hóa, che thông tin, thay ID, băm và tổng hợp có thể là biện pháp hữu ích, nhưng không tự chứng minh dữ liệu đã ẩn danh.

Bài liên hệ trực tiếp phạm vi dịch vụ **SECURITY_DATA_PROTECTION_PRIVACY**: bảo vệ quyền riêng tư trong vòng đời dữ liệu cá nhân, từ **xác định mục đích, tối thiểu hóa thu thập, thông báo minh bạch, quyền của chủ thể**, tới **Privacy by Design, kiểm soát chia sẻ, lưu giữ/xóa và đánh giá tác động**. Từ việc có thể thu dữ liệu đến việc dữ liệu thực sự được ẩn danh là một chuỗi quyết định cần bằng chứng.

**Giới hạn pháp lý và kỹ thuật:** Các định nghĩa và hậu quả pháp lý của “dữ liệu ẩn danh” không hoàn toàn đồng nhất giữa các quốc gia. Ví dụ, dưới GDPR, điểm cần xem là liệu cá nhân có thể được nhận diện bằng các phương tiện **có khả năng hợp lý được sử dụng** trong bối cảnh hay không (tham khảo Recital 26); dữ liệu chỉ được giả danh hóa vẫn có thể là dữ liệu cá nhân (Article 4(5)). **Không được tự suy một tập dữ liệu đã thoát khỏi quy định bảo vệ dữ liệu cá nhân chỉ vì bỏ tên, mã hóa hoặc qua công cụ được quảng cáo là anonymizer.** Đối với Việt Nam hoặc quy định chuyên ngành, phải đối chiếu văn bản hiện hành và đánh giá của người có thẩm quyền.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích sự khác biệt giữa **ẩn danh hóa, giả danh hóa, de-identification, masking, encryption, hashing và tổng hợp dữ liệu**.
2. Xác định **định danh trực tiếp, định danh gián tiếp (quasi-identifiers), thuộc tính nhạy cảm và dữ liệu bổ trợ** trong một tập dữ liệu.
3. Phân tích ba nguy cơ **singling out, linkability và inference**, cùng tấn công liên kết dữ liệu và suy luận thành viên tập dữ liệu.
4. Hiểu vì sao **k-anonymity, l-diversity, t-closeness** giải quyết một số rủi ro nhưng không bảo đảm ẩn danh tuyệt đối.
5. Mô tả **differential privacy** ở mức trực giác, ý nghĩa của epsilon/delta, composition và những giới hạn khi sử dụng.
6. Lựa chọn **giảm trường, tổng hợp, generalization, suppression, sampling, perturbation và kiểm soát truy cập** tương xứng với mục đích.
7. Đánh giá tính phù hợp của một sản phẩm dữ liệu **trước khi chia sẻ nội bộ, cho đối tác hoặc công khai**, kể cả khi dữ liệu được đặt tên “anonymous”.
8. Thiết kế quy trình **đánh giá rủi ro nhận diện lại, thử nghiệm, phê duyệt, lưu bằng chứng và kiểm tra định kỳ**.
9. Nhận diện rủi ro riêng của **log, dữ liệu thời gian, địa điểm, free text, hình ảnh, giọng nói, AI, embedding và dữ liệu trẻ em**.
10. Gắn ẩn danh hóa với **mục đích, retention, xóa, quyền chủ thể và quản lý bên nhận**, không coi đây là con đường tắt để bỏ mọi nghĩa vụ.

## 2. Trực giác: ẩn danh nhằm bảo vệ ai khỏi điều gì?

Một bản ghi chỉ có số “8.5” thường không nói ai được điểm đó. Nhưng nếu biết đây là **điểm duy nhất của học viên thuộc lớp một người** ở một thời điểm, thông tin “8.5” có thể gắn với cá nhân. Ngữ cảnh biến một dữ liệu tưởng như vô danh thành thông tin có thể nhận diện.

Do đó, khi đánh giá ẩn danh hóa phải xét ít nhất ba yếu tố:

- **Dữ liệu được công bố:** trường nào, độ chính xác nào, có lịch sử/chuỗi sự kiện không?
- **Bên nhận và môi trường:** người xem có dữ liệu phụ nào, có thể tìm kiếm và kết hợp các nguồn nào?
- **Mục đích và khả năng sử dụng:** báo cáo chỉ đọc, bảng tải về, API truy vấn nhiều lần, hay dữ liệu công khai và có thể lưu lâu dài?

Một báo cáo được cung cấp **dưới quyền hạn hẹp cho một nhóm phân tích** có thể có mức rủi ro khác với việc tải cùng tập bảng lên Internet. Cần phân biệt **nguy cơ thực tế và điều kiện đánh giá**, không áp nhãn ẩn danh vĩnh viễn không phụ thuộc nơi nhận.

### 2.1. Bảo vệ định danh không chỉ là bảo vệ tên

Một người có thể bị nhận diện bởi **tổ hợp tuổi, khóa học hiếm, địa điểm, giờ đăng nhập, mô tả tự do, thiết bị hoặc các mốc hành vi**. Thông tin đã giấu tên vẫn có thể gây hại nếu người khác suy ra điểm, tình trạng sức khỏe hoặc thói quen của một cá nhân.

### 2.2. Không thể thiết kế trong chân không

Một bảng có vẻ ẩn danh hôm nay có thể dễ liên kết hơn khi **dữ liệu công khai mới, công cụ mới hoặc tập dữ liệu khác** xuất hiện. Vì thế kết luận cần có **thời điểm, giả định đối thủ, phạm vi chia sẻ và kế hoạch đánh giá lại**.

### 2.3. Rủi ro không chỉ là biết chính xác tên

Ngay cả khi bên nhận chưa biết danh tính ngoài đời, việc **theo dõi nhất quán hành vi của một cá nhân trong dữ liệu** hoặc suy ra thuộc tính nhạy cảm vẫn là rủi ro riêng tư đáng quan tâm.

## 3. Phân biệt thuật ngữ hay bị trộn lẫn

| Thuật ngữ | Điều thường được thực hiện | Kết luận cần thận trọng |
| --- | --- | --- |
| **Anonymization** | Biến đổi, giảm hoặc công bố thông tin sao cho không còn nhận diện được cá nhân theo tiêu chí/bối cảnh áp dụng. | Là kết quả phải đánh giá; không phải lời bảo đảm tuyệt đối từ tên phương pháp. |
| **Pseudonymization** | Thay định danh bằng mã/pseudonym; thông tin bổ sung cần để quy về người được giữ riêng. | Theo GDPR, dữ liệu giả danh hóa vẫn có thể là dữ liệu cá nhân. |
| **De-identification** | Loại/bớt/che các yếu tố nhận diện, theo thuật ngữ và tiêu chuẩn cụ thể. | Có thể mới giảm rủi ro, chưa đủ ẩn danh. |
| **Masking/redaction** | Che một phần hay toàn bộ giá trị trong giao diện hoặc bản phát hành. | Bản gốc hoặc các trường khác vẫn có thể nhận diện. |
| **Hashing** | Tạo digest của giá trị theo thuật toán. | Hash email/ID dễ đoán vẫn có thể bị dò hoặc liên kết. |
| **Tokenization** | Thay giá trị bằng token, ánh xạ được giữ tại vault hoặc theo cơ chế riêng. | Nếu còn bảng ánh xạ hoặc liên kết mạnh, thường chưa ẩn danh. |
| **Encryption** | Biến plaintext thành ciphertext để người có khóa có thể giải mã. | Mục đích là bí mật/toàn vẹn, không tự loại tính cá nhân. |
| **Aggregation** | Gộp nhiều bản ghi thành tổng, trung bình hoặc phân bố. | Nhóm nhỏ và phép truy vấn chồng lặp vẫn có thể tiết lộ. |
| **Synthetic data** | Tạo dữ liệu mô phỏng hoặc sinh theo mô hình. | Không tự an toàn nếu mô hình ghi nhớ và tái tạo record thật. |
| **Differential privacy** | Cơ chế có bảo đảm toán học về mức thay đổi phân bố đầu ra khi dữ liệu một cá nhân được thêm/bớt, trong mô hình xác định. | Phải cấu hình, tính privacy budget và phạm vi đầy đủ; không phải mọi noise đều là DP. |

### 3.1. “Đã xóa PII” là một cách nói không đủ

Một nhóm có thể xóa các cột nhãn “PII” mà bỏ qua **timestamp, device fingerprint, diễn biến hành vi và ô free text**. Tính nhận diện phải được xét trên **tập trường và ngữ cảnh**, không chỉ danh sách cột có từ “personal”.

### 3.2. Anonymization khác giả danh hóa ở khả năng liên kết ngược

Trong một hệ thống giả danh hóa, tổ chức có thể cố ý giữ **bảng ánh xạ** để cấp lại quyền, sửa dữ liệu hoặc liên hệ người dùng. Đó là thiết kế giảm lộ định danh trực tiếp nhưng **không tự tước đi mối liên hệ với cá nhân**. Không được tuyên bố ẩn danh chỉ vì bên nhận không thấy tên.

### 3.3. Quy trình có thể kết hợp nhiều biện pháp

Một bảng có thể vừa **xóa trường không cần, tổng hợp theo nhóm, hạn chế truy vấn, áp DP, giới hạn quyền và theo dõi lặp yêu cầu**. Tuy nhiên, các biện pháp phải được xem **trong một mô hình rủi ro chung**, không cộng số kỹ thuật rồi kết luận an toàn.

## 4. Định danh trực tiếp, gián tiếp và thuộc tính nhạy cảm

### 4.1. Định danh trực tiếp

Ví dụ gồm **họ tên, email, số điện thoại, mã giấy tờ, tài khoản gắn rõ người, ảnh khuôn mặt**, tùy bối cảnh. Loại bỏ chúng thường hữu ích nhưng **chưa hoàn thành đánh giá ẩn danh**.

### 4.2. Quasi-identifier

Những thông tin tưởng không độc nhất có thể kết hợp để nhận diện, chẳng hạn:

- Năm sinh hoặc độ tuổi chính xác.
- Mã bưu chính hoặc vị trí cư trú.
- Khóa học đặc biệt chỉ vài học viên tham gia.
- Giờ tham dự và thời điểm nộp bài.
- Thiết bị, trình duyệt hoặc địa chỉ IP.
- Dãy bài học đã truy cập theo thứ tự.
- Lịch học, nơi làm việc, ngôn ngữ hiếm.
- Các mô tả trong hồ sơ hoặc ghi chú tự do.

**Không có danh sách quasi-identifier cố định cho mọi dữ liệu.** Một biến có thể không phân biệt người trong tập lớn nhưng rất đặc trưng trong một lớp học nhỏ.

### 4.3. Thuộc tính nhạy cảm trong ngữ cảnh

Điểm, bài làm, đánh giá, phản hồi hỗ trợ, khuyết tật, sức khỏe, tình hình tài chính hoặc các suy diễn về người học có thể tạo ảnh hưởng lớn nếu lộ. **Ẩn danh không chỉ bảo vệ tên**, mà còn ngăn việc liên kết thông tin riêng tư về người cụ thể.

### 4.4. Dữ liệu bổ trợ

Một người nhận có thể biết thông tin từ:

- Trang khóa học và danh sách người tham dự công khai.
- Mạng xã hội hoặc thông báo lịch.
- Dữ liệu đã nhận từ cùng tổ chức.
- Một báo cáo thống kê khác.
- Mẫu truy vấn API tích lũy.
- Hồ sơ trong chính cơ quan/đối tác.
- Kiến thức nội bộ về người tham gia.

Đánh giá rủi ro phải xem **các nguồn có khả năng hợp lý được dùng**, không chỉ dữ liệu hiện diện trong file.

## 5. Ba rủi ro nền tảng: singling out, linkability, inference

### 5.1. Singling out — tách riêng một người

Dù không biết tên, bên nhận có thể phân biệt **một bản ghi hoặc một cá nhân duy nhất** trong tập. Ví dụ: chỉ một người học lớp hiếm vào lúc 02:13 với số buổi học rất khác những người khác.

### 5.2. Linkability — liên kết bản ghi/nguồn

Hai bảng đều dùng mã băm email hoặc timestamp đặc trưng. Bên nhận có thể ghép lại **các hành vi, điểm hoặc thuộc tính của cùng một người**, dù không được cung cấp tên.

### 5.3. Inference — suy ra thuộc tính

Một nhóm được công bố với đặc điểm gần đồng nhất có thể tiết lộ **thuộc tính nhạy cảm của một người**, dù họ không được nhận diện rõ bằng tên. Ví dụ, biết một cá nhân thuộc lớp ba người và cả ba cùng có một đặc điểm có thể cho phép suy ra đặc điểm đó.

### 5.4. Tấn công không nhất thiết cần kỹ thuật cao

Đôi khi chỉ cần **lọc một nhóm rất nhỏ hoặc đối chiếu hai báo cáo** là đủ. Một dashboard “không hiển thị thông tin cá nhân” vẫn có thể để lộ thông qua số liệu.

### 5.5. Mô hình rủi ro theo người nhận

Đội vận hành nội bộ có thể sở hữu bảng ánh xạ, trong khi đối tác chỉ có bảng không tên. **Khả năng tái nhận diện của mỗi bên khác nhau**; phải ghi phạm vi đánh giá cho đúng và tránh tuyên bố chung.

## 6. Ví dụ: xóa tên vẫn chưa ẩn danh

Xét bảng giả lập gồm sáu học viên:

| Học viên | Nhóm khóa | Tuổi | Thời điểm hoàn thành | Điểm | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| A | Thiết kế hệ thống nâng cao | 27 | 08:07 thứ Hai | 9,1 | Dùng công nghệ trợ năng |
| B | Lập trình cơ bản | 24 | 09:00 thứ Ba | 7,8 | Không |
| C | Lập trình cơ bản | 25 | 09:15 thứ Ba | 8,0 | Không |
| D | Lập trình cơ bản | 24 | 09:20 thứ Ba | 7,9 | Không |
| E | Thiết kế hệ thống nâng cao | 31 | 11:02 thứ Sáu | 8,4 | Không |
| F | Thiết kế hệ thống nâng cao | 27 | 07:55 thứ Hai | 9,0 | Không |

Bỏ cột “Học viên” vẫn có thể để lại dấu vết của một cá nhân qua **tổ hợp khóa, tuổi, timestamp chính xác và ghi chú nhạy cảm**. Nếu người nhận biết một học viên duy nhất trong khóa có dùng công nghệ trợ năng, họ có thể liên kết thông tin qua trường ghi chú.

### 6.1. Biến đổi dữ liệu theo mục đích

Nếu mục đích chỉ là đo **tỷ lệ hoàn thành của các khóa**, cần hỏi có cần bảng từng người, tuổi chính xác, timestamp, điểm và ghi chú không. Thường có thể **không chuyển nhiều trường** hoặc thay bằng báo cáo tổng hợp đủ điều kiện.

### 6.2. Nhóm nhỏ vẫn là vấn đề

Một kết quả “100% người của nhóm X cần hỗ trợ đặc biệt” có thể tiết lộ nếu nhóm X chỉ có một người. **Tổng hợp không tự an toàn** khi mẫu số nhỏ hoặc khi có nhiều báo cáo giao nhau.

### 6.3. Kết luận không thể chỉ dựa trên ví dụ

Bài tập chứng minh **bỏ tên là chưa đủ**; nó không cho phép tuyên bố một ngưỡng k cụ thể luôn bảo đảm ẩn danh. Đánh giá thực tế phải xem nguồn phụ, loại công bố và mô hình đe dọa.

## 7. Đối thủ và rủi ro nhận diện lại

Một đánh giá nên nêu **ai có thể cố gắng liên kết dữ liệu, có những thông tin và quyền gì, họ có thể làm gì, chi phí/công sức hợp lý ra sao**.

### 7.1. Những kiểu người nhận khác nhau

- **Phân tích nội bộ có quyền hẹp:** có thể có data catalog, ID khác và truy vấn hệ thống.
- **Nhà cung cấp/đối tác:** biết nhóm khách hàng, cơ cấu lớp hoặc lịch sử nhận dữ liệu.
- **Người học khác:** có thể biết lịch học, kết quả hoặc người tham gia lớp.
- **Người ngoài Internet:** có công cụ tìm kiếm, tập dữ liệu công khai và khả năng lưu bản sao.
- **Người có quyền không đúng phạm vi:** có thể lạm dụng truy vấn và xuất bảng.
- **Đối thủ có nhiều bản phát hành:** ghép báo cáo qua các đợt theo thời gian.

### 7.2. Threat model không được chỉ nói “người ngoài không có danh sách tên”

Một bên nhận có thể mua/nhận tập khác, thu thập thông tin công khai, truy vấn nhiều lần hoặc tìm cách suy ra từ chênh lệch giữa báo cáo. Cần xét **dữ liệu bổ trợ có khả năng tiếp cận hợp lý**.

### 7.3. Nguồn dữ liệu lớn làm nguy cơ liên kết tăng

Một bảng nhỏ nếu công bố cùng **timestamp chính xác, ID ổn định, chuỗi sự kiện dài** có thể có tính duy nhất cao. Số lượng dòng lớn không tự làm giảm rủi ro.

### 7.4. Không tự đánh giá “không ai sẽ cố”

Chủ đích xấu, sơ suất chia sẻ, tác nhân tò mò hoặc sự cố lộ dữ liệu có thể xảy ra. Đánh giá nên xem **mức ảnh hưởng, khả năng và điều kiện** thay vì chỉ cam kết hành vi tốt của bên nhận.

## 8. Phương pháp giảm nhận diện thông thường

Các biện pháp sau có thể hữu ích nhưng **không tự tạo ra mức ẩn danh được chứng minh**.

| Biện pháp | Ý nghĩa | Rủi ro còn lại |
| --- | --- | --- |
| **Remove** | Loại cột/đối tượng không cần. | Các trường còn lại có thể đủ nhận diện. |
| **Generalization** | Thay tuổi chính xác bằng nhóm tuổi, giờ bằng ngày/tháng. | Nhóm vẫn nhỏ hoặc có tính độc nhất. |
| **Suppression** | Ẩn một số giá trị/cell/row. | Chênh lệch báo cáo hoặc missingness có thể tiết lộ. |
| **Top/bottom coding** | Gộp giá trị cực trị vào biên. | Tổ hợp khác vẫn nhận diện. |
| **Aggregation** | Công bố số lượng, trung bình, phân bố. | Nhóm nhỏ và truy vấn khác biệt tiết lộ. |
| **Sampling** | Lấy mẫu thay toàn bộ dữ liệu. | Các phần tử mẫu vẫn có thể được nhận diện. |
| **Perturbation** | Thay đổi/biến động giá trị theo cơ chế. | Noise tùy ý có thể bị triệt tiêu qua nhiều lần hỏi. |
| **Coarsening time/location** | Giảm độ chính xác thời gian/địa điểm. | Hành trình hiếm vẫn độc nhất. |
| **Pseudonymization** | Ẩn định danh trực tiếp và tách bảng ánh xạ. | Nếu có khóa/side info, vẫn liên kết được. |
| **Synthetic generation** | Tạo dữ liệu mô phỏng. | Ghi nhớ mẫu thật hoặc tái tạo record hiếm. |

### 8.1. Bắt đầu bằng việc không công bố dữ liệu không cần

Nếu báo cáo chỉ cần số khóa hoàn thành theo quý, hãy **không đưa raw email, từng bước học, IP, prompt AI và ghi chú hỗ trợ** vào sản phẩm dữ liệu. Giảm đầu vào trước khi làm kỹ thuật phức tạp thường vừa tốt hơn cho privacy, vừa giảm chi phí.

### 8.2. Giữ khả năng phân tích có kiểm soát

Một phép ẩn danh quá mạnh có thể làm số liệu không còn phục vụ mục đích. Đây là **bài toán trade-off**: xác định chỉ tiêu nghiệp vụ cần bảo toàn, sai số có thể chấp nhận và mức rủi ro còn lại, thay vì tối ưu một phía.

### 8.3. Phân biệt suppression với thiếu dữ liệu

Nếu một nhóm nhỏ bị ẩn nhưng báo cáo khác cho phép tính phần bị ẩn bằng tổng trừ các nhóm còn lại, suppression không hiệu quả. Cần thiết kế **các báo cáo nhất quán, giới hạn tổ hợp truy vấn và kiểm tra suy luận**.

## 9. K-anonymity là gì?

**k-anonymity** là một mô hình mà trong bảng đã biến đổi, mỗi tổ hợp giá trị trên tập **quasi-identifiers được xác định** xuất hiện ít nhất **k** lần. Khi đó người quan sát biết một tổ hợp quasi-ID cụ thể chỉ có thể thu hẹp tới một nhóm ít nhất k bản ghi trong bảng, **theo các giả định của mô hình**.

### 9.1. Ví dụ giả định

Nếu chỉ dùng hai quasi-ID là **nhóm tuổi** và **nhóm khóa**, một bảng có thể được tổng quát hóa để mỗi tổ hợp xuất hiện ít nhất ba người. Khi đó bảng thỏa 3-anonymity với **hai quasi-ID đã chọn**.

### 9.2. K không bảo vệ mọi dạng suy luận

Nếu cả ba người trong nhóm đều có cùng thuộc tính nhạy cảm, quan sát rằng một cá nhân thuộc nhóm có thể **tiết lộ thuộc tính đó** dù k=3.

### 9.3. Không tự bảo vệ trước nguồn bổ trợ

Nếu người nhận biết thêm thông tin ngoài các quasi-ID đã mô hình hóa, hoặc phân biệt cá nhân qua free text, thứ tự sự kiện hay metadata, tính bảo vệ có thể giảm.

### 9.4. K không phải “xác suất nhận diện đúng luôn bằng 1/k”

Đây là cách hiểu quá đơn giản. Đối thủ có thể có **kiến thức nền khác nhau, dữ liệu nhiều bản phát hành hoặc phân bố prior không đều**. Không tự chuyển k thành con số rủi ro tuyệt đối.

### 9.5. K cho đúng một bảng không đủ cho dashboard động

Một bảng thỏa k-anonymity ở một lần phát hành có thể **bị tiết lộ khi so nhiều báo cáo/filter**, khi có cập nhật tập hoặc khi truy vấn liên tục. Cần xem mô hình công bố.

## 10. l-diversity và t-closeness

Các mô hình này được đưa ra để xem thêm **thuộc tính nhạy cảm trong nhóm** mà k-anonymity tự nó không giải quyết.

### 10.1. l-diversity

Một nhóm equivalence class cần có mức **đa dạng nhất định của thuộc tính nhạy cảm**. Tùy định nghĩa l-diversity, “đa dạng” có tiêu chí cụ thể. Nhưng chỉ có nhiều giá trị khác tên **không tự bảo đảm rủi ro suy luận thấp** nếu các giá trị gần đồng nghĩa hoặc có phân bố lệch.

### 10.2. t-closeness

Xem mức **khác biệt giữa phân bố thuộc tính nhạy cảm trong mỗi nhóm với phân bố của toàn bảng**, theo một thước đo khoảng cách và ngưỡng t cụ thể. Mục tiêu là hạn chế một số dạng rò rỉ qua nhóm có phân bố rất khác tổng thể.

### 10.3. Không có mô hình nào là “tem đạt ẩn danh”

k-anonymity, l-diversity và t-closeness phụ thuộc **quasi-ID được chọn, thuộc tính nhạy cảm, phương pháp biến đổi và dữ liệu phụ**. Chúng không tự bảo vệ trước mọi truy vấn lặp, phát hành nhiều lần hoặc tấn công ngoài giả định.

### 10.4. Vai trò thực hành

Các mô hình có thể là **thước đo hoặc ràng buộc trong một quy trình giảm rủi ro**, không thay **threat model, utility tests, release controls và review pháp lý**.

## 11. Differential privacy: ý tưởng chính

**Differential privacy (DP)** là một **định nghĩa bảo đảm toán học cho một cơ chế ngẫu nhiên**: phân bố đầu ra thay đổi ở mức bị giới hạn khi dữ liệu của một cá nhân được thêm/bớt hoặc thay đổi theo định nghĩa tập dữ liệu lân cận đã chọn.

Nói trực giác, mục tiêu là để một người quan sát **không học thêm quá nhiều chỉ nhờ việc người đó có tham gia tập dữ liệu**, so với một tình huống lân cận không có đóng góp của họ. Đây là bảo đảm về **cơ chế sinh đầu ra**, không có nghĩa từng kết quả không bao giờ chứa dấu hiệu về cá nhân hoặc mọi cách dùng DP đều an toàn.

### 11.1. Epsilon (ε) và delta (δ)

- **Epsilon** thường mô tả mức cho phép phân bố đầu ra thay đổi trong bảo đảm DP; trong nhiều thiết kế, epsilon nhỏ hơn tương ứng giới hạn mạnh hơn, nhưng **đánh đổi tiện ích** và còn phụ thuộc mô hình.
- **Delta** xuất hiện trong bảo đảm \((\varepsilon,\delta)\)-DP, biểu thị phần nới lỏng xác suất theo định nghĩa toán học.
- Không nên diễn dịch epsilon là “xác suất lộ danh tính” hoặc tự chọn một ngưỡng epsilon chung cho mọi hệ thống.

### 11.2. Unit of privacy

Cần xác định một bản ghi, một lần nhấp, một tài khoản hay **toàn bộ đóng góp của một người** là đơn vị bảo vệ. Nếu mỗi học viên có nhiều event, cơ chế giới hạn ảnh hưởng một event **không tự bảo vệ toàn bộ hồ sơ học viên**.

### 11.3. Composition và privacy budget

Khi công bố nhiều kết quả từ cùng nhóm dữ liệu, rủi ro/bảo đảm có thể **cộng dồn theo quy tắc composition**. Phải quản trị **ngân sách bảo vệ riêng tư**, số lần truy vấn, độ nhạy và privacy accountant thích hợp, không cho người dùng lặp truy vấn vô hạn để triệt noise.

### 11.4. Sensitivity và clipping

Cơ chế thêm noise thường cần giới hạn đóng góp của một người; nếu một học viên có 10.000 sự kiện trong khi người khác có 1, một truy vấn tổng số sự kiện có thể nhạy cảm hơn dự kiến. Cần thiết kế **contribution bounding/clipping**, định nghĩa hàng dữ liệu và phép tổng hợp.

### 11.5. DP không đồng nghĩa “thêm noise ngẫu nhiên”

Nếu chỉ cộng một số nhỏ tùy ý vào mỗi báo cáo mà **không có định nghĩa neighboring datasets, sensitivity, cơ chế, budget và chứng minh**, đó không phải tự động là một hệ thống DP.

## 12. Ví dụ trực giác về công bố số liệu có DP

Giả sử mục tiêu là cung cấp số học viên **đã hoàn tất một khóa** trong một kỳ, thay vì phát bảng từng người. Hệ thống có thể:

1. Định nghĩa một học viên chỉ đóng góp tối đa **một đơn vị** vào truy vấn số lượng.
2. Xác định ngữ nghĩa của tập dữ liệu lân cận theo **một học viên**.
3. Chọn cơ chế DP được thiết kế đúng với loại truy vấn và độ nhạy.
4. Tính kết quả với noise theo thông số bảo vệ đã được duyệt.
5. Theo dõi ngân sách cho nhiều lần công bố và phép truy vấn.
6. Kiểm tra sai số có phù hợp mục đích báo cáo không.
7. Ghi các giả định, phạm vi công bố và điều kiện còn lại.

### 12.1. Sai số là một phần thiết kế

Báo cáo bảo vệ riêng tư có thể không cho số đúng tuyệt đối mỗi lần. Phải thông báo **phạm vi bất định/sai số** phù hợp cho người sử dụng kết quả.

### 12.2. Không tự áp DP cho mọi mục đích

Một hệ thống cần cấp chứng chỉ chính xác cho từng học viên **không thể tùy tiện làm nhiễu điểm/căn cước** để bảo vệ riêng tư. DP thích hợp hơn với một số **phân tích/thống kê hoặc quá trình học máy** có thiết kế cụ thể; cần chọn giải pháp theo mục đích.

### 12.3. Không phải DP cho bảng nguyên trạng

Thêm noise vào số tổng hợp có thể có bảo đảm trong cơ chế xác định; điều đó không cho phép tự phát hành **raw row-level table** không bảo vệ kèm theo rồi tuyên bố toàn bộ sản phẩm là DP.

### 12.4. Không có “epsilon chuẩn cho mọi hệ thống”

Quyết định tham số cần dựa trên **mức rủi ro, yêu cầu tiện ích, loại truy vấn, số lần truy cập, đơn vị đóng góp và khung governance**. Việc so sánh các ε từ hai sản phẩm có giả định khác nhau có thể gây hiểu nhầm.

## 13. Tổng hợp dữ liệu: khi nào hữu ích, khi nào chưa đủ?

Tổng hợp số liệu (ví dụ **đếm lượt hoàn thành theo tháng**) thường giảm mức chi tiết so với bảng từng người, nhưng cần xem **kích thước nhóm, độ hiếm, dữ liệu bổ trợ, truy vấn chồng lặp và việc công bố thường xuyên**.

### 13.1. Truy vấn nhóm nhỏ

Một báo cáo có bộ lọc lớp, giới tính, khoảng tuổi và tuần có thể tạo nhóm một người. Người nhận biết nhóm này sẽ suy được kết quả tương ứng.

### 13.2. Differencing attack

Nếu báo cáo A có tổng cho toàn khóa, báo cáo B chỉ khác ở việc loại một người hoặc một nhóm rất nhỏ, **hiệu A − B** có thể tiết lộ đóng góp. Chỉ suppress một số ô trong từng báo cáo riêng lẻ có thể chưa đủ.

### 13.3. Liên kết nhiều kỳ

Một báo cáo công bố đầu tháng và báo cáo giữa tháng có thể có chênh lệch do một học viên mới. Người biết danh tính học viên mới có thể suy ra kết quả, ngay cả khi mỗi báo cáo trước đó không có nhóm nhỏ.

### 13.4. Giới hạn truy vấn

Biện pháp có thể gồm **chỉ công bố chỉ số định nghĩa sẵn, kiểm soát bộ lọc, rate limit, budget truy vấn, tổng hợp ít chi tiết và cơ chế DP được thiết kế đúng**. Rate limit một mình không giải quyết mọi suy luận.

### 13.5. Không tự định số nhóm tối thiểu phổ quát

Ngưỡng nhóm phải được **đánh giá theo dữ liệu, thuộc tính, nguồn bổ trợ, cách công bố và mục đích**. Một con số đơn lẻ không phải bằng chứng ẩn danh tuyệt đối.

## 14. Dữ liệu theo thời gian, địa điểm và chuỗi hành vi

Một bộ lịch sử học có thể không chứa tên nhưng chứa **chuỗi bài học, thời gian đăng nhập, vị trí, IP, thiết bị hoặc lộ trình khóa** rất đặc trưng.

### 14.1. Chuỗi sự kiện dễ trở thành dấu vân tay

Ngay cả khi từng sự kiện phổ biến, **chuỗi gồm nhiều bước đúng thứ tự và thời điểm** có thể rất hiếm. Một người biết lịch trình học của học viên có thể liên kết bảng hành vi với họ.

### 14.2. Coarsening theo thời gian

Đổi timestamp chính xác sang ngày/tuần/tháng có thể giảm khả năng liên kết, nhưng phải xem **mục đích thống kê và nhóm hiếm**. Nếu một người duy nhất đăng nhập tuần đó ở khóa đặc biệt, coarsening vẫn chưa đủ.

### 14.3. Dữ liệu địa điểm

Vị trí được làm tròn hoặc gom khu vực vẫn có thể tiết lộ nếu **điểm học tập ít người, địa điểm nhà hoặc hành trình đều đặn**. Một vùng địa lý lớn có thể an toàn với phần đông nhưng không với nhóm ít người.

### 14.4. Định danh thiết bị/IP

Đổi IP thành prefix hoặc băm device ID có thể vẫn cho phép liên kết dài hạn. Cần đánh giá **đơn vị cần phân tích**; nếu chỉ cần báo cáo độ trễ theo vùng, có thể không cần từng device.

### 14.5. Cần đánh giá chuỗi tổng thể

Một kiểm thử tính độc nhất trên từng cột có thể bỏ sót **mẫu hành vi xuyên nhiều cột/thời gian**. Risk assessment phải bám sản phẩm dữ liệu được phát hành thật.

## 15. Free text, hình ảnh, âm thanh và metadata

### 15.1. Văn bản tự do

Bài luận, phản hồi hỗ trợ và transcript có thể tự chứa tên, địa điểm, người thân, công việc, tình trạng sức khỏe, cách diễn đạt đặc trưng hoặc dữ kiện hiếm. Xóa các trường cấu trúc **không tự loại thông tin từ nội dung**.

### 15.2. Automated redaction có thể bỏ sót

Công cụ nhận diện tên có thể bỏ sót biệt danh, tên trường riêng, mô tả tình huống và suy luận ngữ nghĩa. Cần **đánh giá thủ công có phạm vi, kiểm thử chất lượng và chính sách xử lý trường hợp chưa chắc chắn** khi rủi ro cao.

### 15.3. Hình ảnh và video

Làm mờ khuôn mặt có thể chưa đủ nếu còn **đồng phục hiếm, biển tên, địa điểm, nội thất, giọng nói, hình xăm hoặc metadata**. Cần xem nội dung và người thứ ba.

### 15.4. Âm thanh và giọng nói

Dữ liệu giọng nói có thể nhận diện qua **đặc điểm âm học, nội dung tự kể hoặc sự kiện được nhắc tới**. Chỉ chuyển audio thành transcript hoặc làm thay đổi âm thanh không tự là ẩn danh.

### 15.5. File metadata

EXIF, tên tệp, comment, lịch sử chỉnh sửa, author metadata, GPS, document properties và embedded attachments có thể tiết lộ dữ liệu ngay cả khi nội dung chính đã được che.

### 15.6. Rủi ro từ dữ liệu sinh bởi AI

Một mô hình tóm tắt có thể **tái diễn đặc điểm riêng hoặc suy luận mới** về cá nhân. Văn bản “viết lại” không tự ẩn danh; cần kiểm tra khả năng truy vết, ngữ cảnh và dữ liệu được giữ ở model/provider.


## 16. Dữ liệu tổng hợp và dữ liệu tổng hợp nhân tạo (*synthetic data*)

Hai thuật ngữ dễ nhầm trong tiếng Việt:

- **Aggregated data:** dữ liệu được gộp thành nhóm, tổng, trung bình, phân bố hoặc chỉ số.
- **Synthetic data:** dữ liệu được tạo ra bằng quy tắc/mô hình để mô phỏng phân bố hoặc cấu trúc của dữ liệu thật.

Cả hai có thể góp phần giảm rủi ro riêng tư, nhưng **không mặc định là ẩn danh**.

### 16.1. Dữ liệu synthetic theo quy tắc

Một developer có thể tạo tài khoản giả với tên hư cấu, khóa học giả và điểm số được sinh ngẫu nhiên **không từ hồ sơ thật**. Đây thường là cách tốt để kiểm thử giao diện, nhưng cần kiểm tra dữ liệu giả không trùng/sao chép nhầm ID thật hoặc kết nối tới dịch vụ sản xuất.

### 16.2. Dữ liệu synthetic học từ dữ liệu thật

Một mô hình sinh dữ liệu dựa trên bảng học viên thật có thể **ghi nhớ những bản ghi hiếm, làm lộ membership, tái tạo các tổ hợp gần nguyên gốc hoặc giữ tương quan nhận diện**. Dù mỗi row mang tên giả, khả năng nhận diện lại và lộ thuộc tính vẫn cần đánh giá.

### 16.3. Không đánh giá chỉ bằng “các hàng trông khác”

Dữ liệu synthetic nên được thử theo **membership inference, nearest-neighbor/exact-match, record memorization, attribute disclosure, linkage với nguồn phụ và tính chất nhóm hiếm**, trong mô hình rủi ro có thẩm quyền. Kết quả test không bao phủ mọi đối thủ tương lai.

### 16.4. Differentially private synthetic generation

Nếu quy trình tạo dữ liệu synthetic dùng một cơ chế DP có bảo đảm và kế toán ngân sách đúng, nó có thể cung cấp **bảo đảm mạnh hơn** so với việc chỉ sinh dữ liệu giống thống kê. Nhưng điều đó vẫn phụ thuộc **unit of privacy, việc chọn dữ liệu và tham số, tiền xử lý, các bước không được bảo vệ và các bản phát hành khác**.

### 16.5. Utility của dữ liệu synthetic

Một tập synthetic có thể hỗ trợ test/đào tạo nhưng không bảo toàn chính xác mọi thuộc tính của nhóm nhỏ. Cần **nêu sai khác có thể xảy ra**, nhất là khi dùng để ra quyết định ảnh hưởng người học.

## 17. Anonymization khác security, access control và data governance

Một tập dữ liệu có thể được lưu **mã hóa, trong private VPC, có IAM chặt** và vẫn là dữ liệu cá nhân. Đây là những kiểm soát bí mật và quyền truy cập, **không tự là ẩn danh**.

### 17.1. Security hỗ trợ nhưng không thay ẩn danh

IAM, encryption, audit, DLP và network isolation giảm rủi ro truy cập/tiết lộ trái phép. Khi có chủ đích **công bố hoặc chia sẻ dữ liệu ẩn danh**, vẫn phải xác định nguy cơ sau khi người nhận có bản dữ liệu hợp lệ.

### 17.2. “Bên nhận đã ký NDA” không tự biến dữ liệu thành ẩn danh

Hợp đồng hạn chế sử dụng có thể làm giảm khả năng lạm dụng hoặc tạo biện pháp bảo đảm, nhưng nội dung dữ liệu **có thể vẫn cho phép nhận diện**. Cần phân biệt **đánh giá tính chất dữ liệu** với **đánh giá biện pháp tổ chức/hợp đồng**.

### 17.3. Anonymous dataset khác pseudonymized dataset trong môi trường hạn chế

Một tập được giả danh hóa và chia sẻ trong môi trường truy cập chặt có thể là lựa chọn phù hợp cho mục đích nghiên cứu. Không vì cần phục vụ phân tích mà gọi nó là anonymous. Quản trị đúng là **thừa nhận còn dữ liệu cá nhân và áp kiểm soát tương ứng**.

### 17.4. Bản gốc có thể vẫn tồn tại

Ngay cả khi bản công bố đã được đánh giá đủ điều kiện ẩn danh, **tập nguồn, bảng ánh xạ, pipeline logs và bản trung gian** có thể tiếp tục chứa dữ liệu cá nhân. Các nghĩa vụ đối với chúng không tự biến mất.

### 17.5. Ẩn danh không hợp thức hóa việc thu dữ liệu sai mục đích

Việc tạo sản phẩm ẩn danh từ dữ liệu cá nhân có thể **chính nó là hoạt động xử lý** cần có mục đích, điều kiện, minh bạch và bảo vệ phù hợp. Không coi quy trình ẩn danh là ngoại lệ tự động cho mọi dữ liệu đã thu mà không đủ điều kiện.

## 18. Những mô hình công bố và mức rủi ro

| Mô hình | Ví dụ | Điểm cần kiểm tra |
| --- | --- | --- |
| **Dashboard nội bộ quyền hẹp** | Báo cáo theo nhóm khóa. | Quyền lọc, drill-down, export, tập phụ nội bộ. |
| **Clean room/analyze-in-place** | Đối tác chạy phép tính được kiểm soát. | Người điều hành, approved queries, output review, logs. |
| **API thống kê** | Đếm học viên theo thời điểm. | Truy vấn lặp, chênh lệch, ngân sách, giới hạn nhóm. |
| **Bảng tải về theo hàng** | Dataset nghiên cứu không tên. | Uniqueness, quasi-ID, auxiliary data, linkability. |
| **Báo cáo công khai** | Chỉ số tổng hợp trên website. | Khả năng lưu trữ lâu dài, so nhiều kỳ, nhóm nhỏ. |
| **Synthetic dataset** | Dữ liệu mô phỏng để thử thuật toán. | Memorization, membership, attributes và utility. |
| **DP query interface** | Tổng hợp có noise và quản lý budget. | Đơn vị đóng góp, epsilon/delta, composition, sai số. |

### 18.1. Thay đổi mô hình phải review lại

Một dataset được phép dùng trong **môi trường nghiên cứu chỉ đọc** không tự an toàn khi chuyển thành **tệp CSV công khai**. Bên nhận và khả năng kết hợp là phần của đánh giá.

### 18.2. Dữ liệu công khai khó thu hồi

Một khi bảng đã được tải/copy/crawl, việc xóa khỏi website không bảo đảm bản cũ biến mất. Do đó cần **release gate nghiêm ngặt trước phát hành rộng**, không dựa vào khả năng thu hồi sau đó.

### 18.3. API có vẻ chỉ trả tổng vẫn có thể rò rỉ

Nếu người dùng được tự chọn những bộ lọc gần giống nhau, họ có thể lấy **chênh lệch giữa hai kết quả** và suy ra một người. Cần đánh giá toàn bộ **query language, filter, lịch sử và rate/query controls**.

### 18.4. Clean room không tự tạo dữ liệu ẩn danh

Một môi trường kiểm soát có thể giảm rủi ro tiết lộ mà vẫn **xử lý dữ liệu cá nhân trong bên trong**. Phải phân biệt bên nào thấy raw data và kết quả nào được phép rời môi trường.

## 19. Quy trình ẩn danh hóa theo Privacy by Design

Một quy trình tham khảo gồm 12 bước, bắt đầu từ **mục đích**, không phải mở bảng và xóa cột tên ngay.

### Bước 1 — Xác định kết quả nghiệp vụ

Nhóm phân tích thật sự cần số lượng, xu hướng, phân bố hay bản ghi từng người? Nếu chỉ cần chỉ số tổng, không nên sinh bản dữ liệu row-level rộng hơn.

### Bước 2 — Xác định nguồn và chủ thể

Kiểm kê **bảng, file, event, logs, dashboard, API, model output và các bản sao**. Xem dữ liệu thuộc ai, độ nhạy cảm và người thứ ba.

### Bước 3 — Xác định điều kiện xử lý và vai trò

Đánh giá **mục đích, điều kiện xử lý, thông báo, retention, quyền và bên nhận** theo quy định áp dụng. Việc ẩn danh hóa từ nguồn cá nhân không tự miễn bước này.

### Bước 4 — Định nghĩa mô hình phát hành

Kết quả ở lại nội bộ, chia sẻ cho nhà nghiên cứu, gửi vendor hay công khai? Có download, lọc tùy ý hoặc lặp truy vấn không?

### Bước 5 — Phân loại định danh và nguồn bổ trợ

Đánh dấu **direct identifiers, quasi-identifiers, sensitive attributes, free text, metadata, IDs ổn định và các tập liên quan** có thể được sử dụng để ghép.

### Bước 6 — Threat modeling

Ai có động cơ/quyền, thông tin phụ và khả năng hợp lý để **singling out, linkability hoặc inference**? Xác định phạm vi, phương pháp kiểm tra và rủi ro có thể chấp nhận theo quyết định có thẩm quyền.

### Bước 7 — Tối thiểu hóa dữ liệu đầu vào

Loại những trường, hàng, độ chi tiết và thời gian không cần. **Không tạo tập dữ liệu mới giàu thông tin hơn mục tiêu** chỉ để áp kỹ thuật về sau.

### Bước 8 — Chọn biện pháp

Cân nhắc tổng hợp, generalization, suppression, privacy-preserving statistics, DP theo thiết kế, synthetic generation, redaction và hạn chế truy vấn theo mục đích.

### Bước 9 — Đánh giá nguy cơ còn lại

Thử liên kết với nguồn phụ được phép, tính duy nhất, nhóm nhỏ, inference, query differencing và các kiểm thử khác theo sản phẩm. Cần đánh giá **toàn bộ đầu ra và bối cảnh**, không chỉ report một chỉ số k.

### Bước 10 — Đánh giá độ hữu ích (utility)

Kết quả có phục vụ chỉ số cần không? Có sai lệch nhóm hiếm, tỷ lệ, xu hướng hay độ tin cậy thống kê không? Những phép biến đổi không nên làm người dùng **ra quyết định sai do hiểu nhầm dữ liệu chính xác**.

### Bước 11 — Phê duyệt và phân phối

Ghi quyết định theo **mục đích, bản phát hành, recipient, thời hạn, giới hạn và biện pháp kiểm soát**. Nếu rủi ro chưa chấp nhận, giữ trạng thái review hoặc chọn thiết kế ít dữ liệu hơn.

### Bước 12 — Theo dõi sau phát hành

Khi có tập dữ liệu mới, nhiều báo cáo chồng lặp, thay đổi người nhận hoặc công cụ mới, cần **đánh giá lại**, điều chỉnh phát hành tương lai hoặc hạn chế tiếp tục phân phối.

## 20. Data flow và đường xử lý của anonymization

Không nên chuyển dữ liệu gốc tự do vào nhiều notebook để “thử ẩn danh”, vì chính việc tạo nhiều bản trung gian có thể làm tăng rủi ro.

~~~mermaid
flowchart TD
    A["Mục đích phân tích hoặc chia sẻ"] --> B["Xác định nguồn, data classes và điều kiện xử lý"]
    B --> C["Threat model: người nhận, nguồn phụ, loại công bố"]
    C --> D["Data minimization và field allowlist"]
    D --> E["Biến đổi: tổng hợp / generalize / suppression / DP / synthetic"]
    E --> F["Đánh giá rủi ro: singling-out, linkage, inference"]
    F --> G["Kiểm tra utility và độ tin cậy"]
    G --> H{"Đạt tiêu chí đã duyệt?"}
    H -- "Chưa" --> I["Giảm chi tiết, hạn chế công bố hoặc không phát hành"]
    I --> E
    H -- "Có" --> J["Reviewer phê duyệt bản phát hành đúng scope"]
    J --> K["Kiểm soát quyền và cơ chế cung cấp"]
    K --> L["Evidence + giám sát drift và review định kỳ"]
    B --> M["Quản trị dữ liệu nguồn và bản trung gian"]
    E --> M
    M --> N["Retention, deletion và access riêng"]
~~~

### 20.1. Không đưa raw data vào evidence store

Kho bằng chứng có thể lưu **schema, biến đổi, mã code/pipeline version, số lượng, kết quả đánh giá và phạm vi**, không cần nhân bản toàn bộ dữ liệu gốc.

### 20.2. Bản trung gian có vòng đời riêng

Tập được loại tên nhưng chưa qua đánh giá, file test xuất sang notebook, training cache hoặc bảng mapping **không tự coi là anonymous**. Cần hạn giữ và quyền phù hợp.

### 20.3. Kết luận phải gắn đúng phiên bản

Một báo cáo tháng này không tự kế thừa kết luận ẩn danh của tháng trước nếu thêm **cột mới, độ chính xác mới hoặc tập người khác**.

## 21. Tiêu chí đánh giá rủi ro nhận diện lại

Không có một phép kiểm thử duy nhất cho mọi dạng dữ liệu. Một bộ tiêu chí thực hành có thể gồm:

| Khía cạnh | Câu hỏi kiểm tra | Giới hạn cần nhớ |
| --- | --- | --- |
| **Uniqueness** | Có tổ hợp/quỹ đạo hiếm nào xuất hiện một lần? | Không phát hiện hết nguồn phụ. |
| **Linkability** | ID, timestamp hoặc mẫu có ghép với bảng khác được không? | Cần xem quyền và dữ liệu bổ trợ thật. |
| **Sensitive inference** | Từ nhóm/quy tắc có suy ra thuộc tính riêng tư? | Thuộc tính có thể thay đổi theo ngữ cảnh. |
| **Small groups** | Bộ lọc có tạo nhóm cực nhỏ? | Ngưỡng nhóm không phải tiêu chuẩn phổ quát. |
| **Differencing** | Có thể so báo cáo qua lọc hoặc thời gian để suy một cá nhân? | Giới hạn từng report chưa đủ. |
| **Temporal uniqueness** | Chuỗi hành vi hiếm không? | Từng event phổ biến vẫn có thể thành dấu vân tay. |
| **Text/media leakage** | Tên, mô tả, mặt, giọng, vị trí có bị lộ trong nội dung/metadata? | Công cụ redaction có false negative. |
| **Membership inference** | Có thể suy ra một người có trong dữ liệu huấn luyện/tham gia không? | Phụ thuộc model và quyền truy vấn. |
| **Auxiliary information** | Người nhận có nguồn nào để ghép? | Không thể giả định không có thông tin phụ. |
| **Multiple releases** | Các bản công bố có tiết lộ qua giao nhau? | Rủi ro tích lũy theo thời gian. |
| **Availability** | Bên nhận có thể tải/giữ vô hạn hay chỉ xem có kiểm soát? | Quyền sau phát hành tác động khả năng lạm dụng. |
| **Residual risk** | Rủi ro còn lại và mức chấp thuận có rõ? | Không đồng nhất với “0% tái nhận diện”. |

### 21.1. Phải kiểm tra với mục đích cụ thể

Nếu báo cáo chỉ phục vụ tỷ lệ hoàn thành, **số lần truy cập từng ngày** có thể không cần. Đánh giá rủi ro cần gắn với độ chi tiết **bắt buộc để đạt mục đích**, không mặc định giữ mọi cột vì “có ích”.

### 21.2. Dùng nhiều nguồn bằng chứng

Thống kê nhóm, thử liên kết trên dữ liệu giả/được phép, review free text, kiểm tra truy vấn, kiểm thử config và đánh giá độc lập khi cần giúp nhìn rộng hơn một thước đo.

### 21.3. Đánh giá rủi ro cần phạm vi và thời điểm

Một kết luận có thể nêu “đã thử trong bối cảnh người nhận X, tập phụ Y và khả năng công bố Z tại ngày T”, không nêu “không thể nhận diện trong mọi hoàn cảnh”.

## 22. Kiểm thử nguy cơ nhận diện lại một cách có trách nhiệm

Kiểm thử phải được tổ chức theo **thẩm quyền, dữ liệu được phép, mục đích bảo vệ, môi trường cô lập và giới hạn không gây lộ dữ liệu cá nhân**.

### 22.1. Trình tự kiểm thử tham khảo

1. Xác định **đầu ra cụ thể sẽ công bố**.
2. Liệt kê các **quasi-identifiers và trường nhạy cảm**.
3. Định nghĩa threat model và nguồn bổ trợ được phép mô phỏng.
4. Sử dụng dữ liệu **giả/tổng hợp** hoặc bộ test có phê duyệt.
5. Kiểm tra uniqueness, class size, small group và leakage.
6. Thử liên kết/suy luận trong **phạm vi nội bộ được phép**; không công bố danh tính được suy.
7. Kiểm tra query differencing và phát hành nhiều lần.
8. Đánh giá sai số của phép biến đổi trên số liệu cần dùng.
9. Ghi **kết quả tổng hợp, lỗi, giới hạn** mà không lưu raw PII ngoài mục đích.
10. Chỉ đưa ra quyết định công bố từ người có thẩm quyền.

### 22.2. Không thử với người thật không được phép

Không xây danh sách “ai đã bị tái nhận diện” từ mạng xã hội hoặc kho thông tin người thật khi không có quyền. Trong bài học, dùng **nhân vật giả, lớp giả và các trường mô phỏng** để hiểu cơ chế tấn công.

### 22.3. Không lưu output tấn công vào ticket chung

Nếu kiểm thử phát hiện khả năng suy danh tính thật trong hệ thống được phép, phải **giới hạn truy cập, tạo báo cáo không lộ thêm và xử lý theo quy trình bảo mật/privacy**.

### 22.4. Độ tin cậy của phép kiểm

Một test “không tái nhận diện được” có thể do công cụ không có dữ liệu phụ hoặc chạy sai. Kết quả âm cần đi kèm **giả định, phạm vi thử và chất lượng bộ test**, không tự kết luận an toàn tuyệt đối.

## 23. Tài liệu đánh giá ẩn danh hóa nên có gì?

Một hồ sơ assessment có thể bao gồm:

- **Assessment ID/version** và ngày đánh giá.
- **Purpose** và nhu cầu nghiệp vụ.
- **Dataset/source**: loại dữ liệu, số nhóm, thời kỳ, đặc tính.
- **Subject categories**: học viên, người đại diện, trẻ em khi liên quan.
- **Recipient/release model**: ai thấy, ở đâu, có tải/filter hay không.
- **Direct/quasi/sensitive identifiers** và metadata/free text.
- **Auxiliary information/threat model**.
- **Transformation spec**: field suppression, generalization, aggregate, noise/DP, synthetic; phiên bản.
- **Test plan**: uniqueness, linkability, inference, small groups, differencing và khả năng nhận diện lại.
- **Utility criteria** và sai số quan trọng.
- **Residual risks/limitations**, biện pháp bổ sung, owner.
- **Legal/privacy review** và quyết định phê duyệt đúng phạm vi.
- **Release version**, ngày, đường phân phối và quyền.
- **Monitoring/change triggers** và thời điểm xem lại.
- **Source/intermediate data retention** và deletion obligations.
- **Evidence reference** và quyền người được xem bằng chứng.

### 23.1. Không lưu bản dữ liệu nhạy cảm nguyên trong assessment

Có thể ghi **schema, số lượng theo nhóm, dấu vết pipeline, test report an toàn và references** thay vì file raw. Khi thật sự cần giữ evidence chi tiết, phải có **phạm vi, điều kiện, quyền và thời hạn**.

### 23.2. Anonymization assessment không thay toàn bộ PIA/DPIA

Nếu hoạt động gốc hoặc chuyển giao có rủi ro đáng kể, cần xem **PIA/DPIA hoặc đánh giá tác động liên quan** theo quy định. Chỉ có biên bản “ẩn danh” không xóa nghĩa vụ pháp lý khi xử lý dữ liệu nguồn.

## 24. Ví dụ YAML cho hồ sơ đánh giá bản phát hành

~~~yaml
anonymization_release_assessment:
  assessment_id: ANON-DEMO-LEARNING-002
  version: 1
  status: review_pending
  purpose: report_training_completion_by_cohort
  business_owner: learning_analytics_owner
  privacy_reviewer: assigned_privacy_reviewer
  dataset:
    source_ref: approved_learning_dataset
    data_classes:
      - learner_activity
      - course_completion
    direct_identifiers:
      - name
      - email
      - account_id
    quasi_identifiers:
      - cohort
      - course_category
      - completion_time
    possible_sensitive_attributes:
      - assessment_feedback
    source_is_personal_data: true
  release:
    model: restricted_aggregate_dashboard
    recipient_scope: approved_reporting_team
    filters:
      - course_category
      - reporting_period
    raw_row_download_allowed: false
  transformations:
    field_minimization:
      - exclude_direct_ids
      - exclude_raw_feedback
    aggregation: cohort_completion_counts
    temporal_generalization: reporting_period
    small_group_policy_ref: pending_approval
    multi_query_protection_ref: pending_approval
  evaluation:
    singling_out: pending_test
    linkability: pending_test
    inference: pending_test
    cross_release_differencing: pending_test
    utility: pending_test
    external_auxiliary_information: pending_modeling
  governance:
    legal_basis_review: pending
    release_approval: not_granted
    residual_risk_owner: assigned_risk_owner
    source_retention_policy_ref: required
    intermediate_retention_policy_ref: required
    release_change_trigger:
      - add_new_filter
      - change_recipient
      - add_new_data_source
      - lower_aggregation_level
  conclusion:
    anonymous_status: not_yet_demonstrated
    public_release_allowed: false
~~~

**Đây là hồ sơ giả định**, không chứng minh dashboard đã ẩn danh. Các trường **pending** thể hiện yêu cầu đánh giá trước phát hành. Trạng thái trong YAML chỉ là ví dụ governance, không phải cấu hình production.

### 24.1. Không dùng một cờ anonymized=true do client tự đặt

Nếu pipeline mới xuất thêm tuổi chính xác hoặc nhóm nhỏ, chỉ một cờ không phát hiện được rủi ro. Phải xét **schema, release method, data version và review**.

### 24.2. Duyệt từng sản phẩm đầu ra

Một báo cáo cho nhóm vận hành không tự được phát hành công khai hay giao đối tác khác theo cùng kết luận. **Recipient và kênh chia sẻ** là một phần phạm vi.

## 25. Kiến trúc tham khảo cho pipeline xử lý

Một thiết kế production có thể gồm:

1. **Data catalog** xác định personal data, source và data lineage.
2. **Purpose registry** nêu kết quả phân tích cần và consumer.
3. **Legal/privacy gate** xác định điều kiện xử lý nguồn và rủi ro.
4. **Restricted source workspace** để làm sạch và biến đổi có quyền.
5. **Minimization service** loại các trường không cần trước xử lý sâu.
6. **Transformation service** tổng hợp, generalization, suppression, DP/synthetic khi phù hợp.
7. **Disclosure-risk evaluator** chạy các kiểm tra được duyệt.
8. **Utility evaluator** xác minh số liệu phục vụ mục đích.
9. **Review/approval workflow** xử lý rủi ro còn lại và ngoại lệ.
10. **Release channel** giới hạn download/filter, version và recipient.
11. **Evidence store** lưu metadata về đánh giá, biến đổi và quyết định.
12. **Monitoring** phát hiện dữ liệu mới, nhóm nhỏ, thay đổi quyền/filters và các bản công bố.
13. **Retention/disposal orchestration** xử lý nguồn, bảng tạm, cache và bản phát hành theo chính sách.
14. **Incident response** nếu phát hiện tái nhận diện hoặc công bố sai.

### 25.1. Đặt kiểm soát trước khi output rời vùng tin cậy

Masking chỉ ở dashboard sau khi dữ liệu đã được gửi tới một vendor có thể **không bảo vệ dữ liệu tại vendor**. Cần xác định **điểm dữ liệu rời vùng tin cậy** và áp kỹ thuật bảo vệ phù hợp trước đó.

### 25.2. Bản trung gian không được xem là đầu ra ẩn danh

Notebook chứa dữ liệu đã xóa email nhưng vẫn có timestamp chi tiết cần được **giữ trong vùng bảo vệ và retention của personal data** cho tới khi được đánh giá đúng.

### 25.3. Tính chất dữ liệu có thể thay đổi

Thêm cột, đổi mức chi tiết hoặc kết hợp hai bảng có thể tạo lại khả năng nhận diện. Release gate nên kiểm tra **schema version, data provenance và permitted joins**.

## 26. Mã giả release gate cho dữ liệu được tuyên bố ẩn danh

~~~text
function assessAnonymousRelease(releaseProposal):
    purpose = loadApprovedPurpose(releaseProposal.purposeRef)
    if purpose is missing:
        return HOLD("purpose_not_defined")

    inputCatalog = discoverSourcesAndDerivedCopies(
        releaseProposal.datasets
    )

    if inputCatalog.hasUnclassifiedSources:
        return HOLD("unknown_data_classification")

    legalReview = findValidProcessingReview(
        sourceData = inputCatalog,
        purpose = purpose,
        proposedRecipients = releaseProposal.recipients
    )

    if not legalReview.isValidForScope:
        return HOLD("processing_conditions_not_confirmed")

    target = deriveMinimumNecessaryOutput(
        releaseProposal,
        purpose
    )

    transformed = executeApprovedTransformations(
        target,
        releaseProposal.transformationVersion
    )

    risks = evaluateDisclosureRisks(
        output = transformed,
        releaseModel = releaseProposal.releaseModel,
        auxiliaryDataThreatModel = releaseProposal.threatModel,
        priorReleases = findRelatedReleaseHistory()
    )

    utility = evaluateApprovedMetrics(
        output = transformed,
        requiredMeasures = purpose.requiredMetrics
    )

    if risks.unresolved or utility.outsideApprovedTolerance:
        return BLOCK_RELEASE_WITH_REVIEW(risks, utility)

    if not authorizedReviewerApproves(
        releaseProposal, risks, utility
    ):
        return HOLD("reviewer_approval_missing")

    publishViaApprovedChannel(
        transformed,
        recipientScope = releaseProposal.approvedRecipientScope
    )

    recordMinimalReleaseEvidence({
        assessmentVersion: risks.version,
        transformationVersion: releaseProposal.transformationVersion,
        outputScope: transformed.safeManifestRef,
        reviewDecisionRef: releaseProposal.reviewRef,
        knownLimitations: risks.limitations
    })

    return RELEASED_WITH_DOCUMENTED_SCOPE
~~~

### 26.1. Không coi đây là thuật toán quyết định ẩn danh

Mã giả mô tả **governance gate**, không phải chương trình tính điểm nhận diện lại hoàn chỉnh. Các hàm evaluateDisclosureRisks và legalReview cần **phương pháp/tiêu chí có thẩm quyền**, không tự cài một ngưỡng bất kỳ.

### 26.2. Cần kiểm tra bản gốc và bản xuất

Hệ thống có thể cho phép output tổng hợp nhưng vẫn lưu **raw source, working table và ánh xạ ID**. Chúng cần retention, phân quyền và quyền chủ thể riêng.

### 26.3. Điều kiện thiếu thì hoãn

Nếu chưa đánh giá nguồn dữ liệu hoặc các trường hợp nhóm nhỏ, trạng thái đúng có thể là **review pending**, không tự phát hành dưới nhãn anonymous để đáp ứng deadline.

## 27. Quản trị phiên bản và thay đổi

### 27.1. Thêm trường có thể đổi kết luận

Một báo cáo đã được duyệt chỉ với khóa và quý có thể trở nên dễ nhận diện khi thêm **tuổi chính xác, loại chứng chỉ hiếm hoặc timestamp**. Schema change cần kích hoạt review.

### 27.2. Thay người nhận

Tập dữ liệu có thể ít rủi ro với nhóm chỉ có quyền xem, nhưng người nhận mới có **dữ liệu phụ hoặc động cơ khác**. Không kế thừa approval của đối tác trước vô điều kiện.

### 27.3. Kết hợp hai báo cáo

Hai release riêng lẻ có thể không nguy hiểm, nhưng **join hoặc chênh lệch** có thể làm lộ cá nhân. Cần lịch sử phát hành/khả năng truy vấn liên quan, không đánh giá từng file trong cô lập.

### 27.4. Thay dữ liệu theo thời gian

Một cohort từng có 40 người có thể giảm còn 2 sau khi lọc theo kỳ hoặc tiêu chí mới. Rủi ro nhóm nhỏ có thể xuất hiện **mà pipeline code không thay đổi**.

### 27.5. Vendor đổi hệ thống hoặc tính năng

Khi một nhà cung cấp thêm tính năng join, export, AI hoặc vùng xử lý mới, đánh giá hiện tại cần được rà soát theo **cam kết sản phẩm và quyền thực tế**.

## 28. Anonymization, retention và xóa dữ liệu

### 28.1. Dữ liệu được biến đổi không tự làm biến mất nguồn

Một bảng tổng hợp an toàn hơn không đồng nghĩa **raw event, file gốc, bản export, log và bảng ánh xạ** đã bị xóa. Retention schedule cần bao gồm tất cả.

### 28.2. Sau khi hết mục đích ban đầu

Nếu không còn cần dữ liệu cá nhân chi tiết, có thể cân nhắc **xóa nguồn/giảm trường và chỉ giữ thống kê phù hợp** theo quyết định. Không dùng “đã ẩn danh một bản” để giữ nguyên bản nguồn vô thời hạn.

### 28.3. Nếu kết quả được đánh giá thực sự ẩn danh

Cách luật áp dụng đối với kết quả có thể khác dữ liệu cá nhân; nhưng vẫn cần bảo vệ **chất lượng, quyền phân phối, bí mật thương mại, nghĩa vụ hợp đồng và rủi ro tái nhận diện khi bối cảnh thay đổi**.

### 28.4. Xóa theo yêu cầu quyền

Khi yêu cầu quyền liên quan bản nguồn còn là dữ liệu cá nhân, không được lấy lý do **có bản tổng hợp đã ẩn danh** để bỏ đánh giá/hành động với nguồn hoặc các bản giả danh hóa còn nhận diện được.

### 28.5. Xóa bản đã phát hành công khai có giới hạn

Nếu dữ liệu từng được công bố ở dạng có thể nhận diện lại, việc thu hồi website không chắc xóa các bản tải. Cần **đánh giá sự cố, bên nhận và nghĩa vụ liên quan**, tránh hứa xóa mọi bản ngoài kiểm soát.

## 29. Anonymization và quyền chủ thể dữ liệu

### 29.1. Người dùng có thể có quyền đối với dữ liệu nguồn

Tổ chức vẫn có thể giữ source personal data, bảng mapping, logs và hồ sơ quyết định; quyền được biết, truy cập, đính chính, xóa hoặc hạn chế có thể liên quan theo luật. Không tự dùng nhãn anonymous của một bảng để từ chối toàn bộ yêu cầu.

### 29.2. Không tái nhận diện chỉ để trả lời trong mọi trường hợp

Nếu một tập thực sự được đánh giá không còn khả năng nhận diện và không có mapping, có thể không thể xác định bản ghi nào thuộc một người. Điều này không tự buộc tổ chức **tạo lại khả năng nhận diện**; nghĩa vụ cụ thể cần đối chiếu luật và bối cảnh.

### 29.3. Dữ liệu giả danh hóa vẫn cần xử lý quyền

Nếu có bảng ánh xạ an toàn, hệ thống có thể cần truy bản ghi theo subject khi có quyết định hợp lệ. Quản trị mapping phải vừa **bảo vệ khỏi người không có thẩm quyền** vừa đáp ứng các quy trình quyền thích hợp.

### 29.4. Nhóm nhỏ và trẻ em

Báo cáo học tập của một lớp rất nhỏ có thể tiết lộ thông tin học viên ngay cả khi không hiển thị tên. Cần chú trọng **tác động đến người học, nhóm dễ chịu ảnh hưởng và dữ liệu nhạy cảm**.

### 29.5. Không dùng output để quyết định cá nhân khi không phù hợp

Một báo cáo được tạo với mục đích thống kê và có noise có thể không phù hợp để **đánh giá điểm hay quyền lợi của từng học viên**. Privacy by Design cần đi cùng **mục đích sử dụng chính xác và công bằng**.

## 30. Nhà cung cấp, chia sẻ dữ liệu và chuyển xuyên biên giới

### 30.1. Chọn loại dữ liệu chia sẻ theo đúng nhu cầu

Đối tác nghiên cứu chỉ cần **tỷ lệ hoàn thành theo nhóm** không nên nhận toàn bộ row-level personal data để tự tổng hợp. Giảm dữ liệu trước chuyển giảm rủi ro và phạm vi quản trị.

### 30.2. Không dựa vào nhãn anonymous từ vendor

Một SDK hoặc API có thể quảng cáo “anonymous analytics” nhưng vẫn gửi **IP, device ID, session metadata hoặc event path duy nhất**. Cần xem payload thật, quyền, nơi xử lý, bản sao và định nghĩa thuật ngữ trong hợp đồng.

### 30.3. Pseudonymized data chuyển cho vendor vẫn cần xem nghĩa vụ

Nếu token ổn định, bảng dữ liệu bổ trợ hoặc mô hình khả năng nhận diện còn tồn tại, việc chuyển vẫn có thể là **xử lý/chuyển dữ liệu cá nhân** theo luật áp dụng. Không tự tuyên bố miễn nghĩa vụ vì đối tác không thấy họ tên.

### 30.4. Data residency không tự làm dữ liệu ẩn danh

Một bảng có email đặt ở region nội địa vẫn là dữ liệu cá nhân; một bảng đã tổng hợp nhưng có nhóm một người đặt ở region khác cũng có thể còn nhận diện được. **Vị trí dữ liệu và mức nhận diện là hai trục đánh giá khác nhau**.

### 30.5. Onward sharing và hợp đồng

Nếu đã chia sẻ dataset với bên nhận, phải biết họ có được **join với nguồn khác, tái công bố, huấn luyện model, cấp cho subprocessor hoặc tải dữ liệu** hay không. Điều kiện hợp đồng và quy định có thể giảm rủi ro nhưng không tự chuyển trạng thái dữ liệu.

### 30.6. Thu hồi dữ liệu không phải lúc nào cũng thực hiện được

Với bản đã phát công khai, khả năng thu hồi rất hạn chế. Do đó **quy trình đánh giá trước phát hành** phải có mức chặt tương xứng với độ rộng người nhận.


## 31. Case study: công bố tỷ lệ hoàn thành khóa học

**Bối cảnh giả định:** Một đơn vị đào tạo muốn hiển thị công khai số học viên hoàn thành theo chương trình. Hệ thống có bảng gốc gồm learner ID, tuổi, điểm, khóa, ngày hoàn thành, trạng thái hỗ trợ và sự kiện học.

### 31.1. Yêu cầu nghiệp vụ

Ban đầu nhóm Product muốn xuất toàn bộ CSV rồi xóa hai cột ID và email. Nhưng mục đích thật sự chỉ là **thống kê tỷ lệ hoàn thành theo chương trình và quý**.

### 31.2. Rủi ro

- Một chương trình có đúng một học viên trong quý.
- Có nhóm chỉ vài người và người ngoài biết danh sách tham dự.
- Ngày hoàn thành chi tiết cho phép liên kết với bài đăng chứng nhận.
- Status hỗ trợ là thông tin riêng không cần để tính tỷ lệ.
- API cho phép lọc sâu theo nhiều thuộc tính.
- Các báo cáo quý trước và sau có thể tạo chênh lệch làm lộ một người.

### 31.3. Thiết kế lại dữ liệu đầu ra

1. Chỉ lấy **số tham gia và hoàn thành** cho mục đích đã duyệt.
2. Loại trường định danh, raw clickstream, điểm cá nhân và status hỗ trợ khỏi output.
3. Đánh giá kích thước nhóm và các bộ lọc có thể tạo nhóm hiếm.
4. Giảm mức chi tiết về thời gian/khóa nếu cần để tránh suy luận.
5. Hạn chế lọc tùy ý hoặc dùng cơ chế bảo vệ thống kê được thiết kế đúng.
6. Kiểm tra chênh lệch giữa các bản phát hành và nguồn bổ trợ.
7. Ghi sai số và giới hạn thống kê khi sử dụng bảo vệ ngẫu nhiên.
8. Phê duyệt đúng bản công bố và kiểm soát những thay đổi tiếp theo.

### 31.4. Điều không nên làm

Không gắn **anonymous=true** chỉ sau khi xóa learner ID hoặc khi nhóm đạt một ngưỡng k đơn lẻ. Không nói “không thể tái nhận diện” nếu chưa đánh giá người nhận và các báo cáo khác.

### 31.5. Giá trị học được

Phương án tốt bắt đầu từ **mục đích cần số liệu tổng**, hạn chế ngay từ dữ liệu đầu vào, rồi kiểm tra nguy cơ còn lại của chính **cách phát hành**.

## 32. Case study: dữ liệu nghiên cứu với mã học viên giả

**Bối cảnh giả định:** Một đối tác nghiên cứu muốn tìm mối liên hệ giữa thời lượng học và điểm cuối khóa. Đơn vị cung cấp xóa email/họ tên, thay bằng token ổn định và giữ tuổi, khóa học, giờ đăng nhập, điểm, mã vùng.

### 32.1. Tại sao bản này chưa chắc ẩn danh?

- Token cho phép **liên kết mọi hoạt động cùng người**.
- Tuổi, mã vùng, khóa và giờ học có thể tạo tổ hợp hiếm.
- Đối tác có thể biết danh sách người tham dự.
- Một số người học có lịch học công khai.
- Nếu tổ chức giữ bảng ánh xạ, dữ liệu vẫn có thể liên kết ngược.
- Có thể xuất hiện thông tin nhạy cảm trong trường bài làm nếu nhận thêm.

### 32.2. Giải pháp tùy mục đích

- Đánh giá có cần **bản ghi từng người** không, hay thống kê mô hình đủ.
- Giảm độ chính xác thời gian và vị trí.
- Hạn chế các trường không cần cho mục tiêu nghiên cứu.
- Nếu cần phân tích theo cá nhân, xem **pseudonymization + môi trường an toàn + hợp đồng/quyền** thay vì gọi là anonymous.
- Đánh giá inference/linkability trong bối cảnh bên nghiên cứu.
- Có review việc đối tác kết hợp bảng khác hoặc tạo model.
- Ghi hạn/điều kiện xử lý dữ liệu nguồn, mapping và bản xuất.

### 32.3. Một quyết định có thể hoàn toàn hợp lý mà không gọi là ẩn danh

Tổ chức có thể xác định chia sẻ **dữ liệu giả danh hóa** là cần thiết, có điều kiện xử lý/luật và kiểm soát phù hợp. **Tên gọi chính xác giảm nhầm lẫn về quyền và nghĩa vụ.**

### 32.4. Điểm cần kiểm chứng

Bảng mapping, mã định danh ổn định, các tập bổ trợ, chính sách tái công bố và quyền truy cập của vendor đều là thành phần của đánh giá; không chỉ kiểm tra CSV trước khi gửi.

## 33. Case study: dữ liệu synthetic cho thử nghiệm AI

**Bối cảnh:** Nhóm ML muốn mô phỏng dữ liệu kết quả khóa học để test model. Họ huấn luyện bộ sinh synthetic trên lịch sử học viên thật rồi xuất bảng giống dữ liệu gốc.

### 33.1. Rủi ro cần xem

- Một học viên hiếm có đặc điểm rất khác và model có thể ghi nhớ.
- Một hàng synthetic gần trùng với row cá nhân thật.
- Những giá trị quá đặc thù bị phát lại.
- Có khả năng suy đoán một người từng có mặt trong tập huấn luyện.
- Mô hình sinh hoặc logs được giữ tại cloud vendor khác.
- Model artifact và notebook cache vẫn liên quan dữ liệu nguồn.

### 33.2. Những lựa chọn có thể tốt hơn

- Tạo **bộ dữ liệu giả theo quy tắc** nếu chỉ test schema, giao diện hoặc tải.
- Dùng thống kê tổng hợp cần thiết để sinh dữ liệu thử, không dùng raw record trực tiếp khi không cần.
- Nếu học trực tiếp từ dữ liệu cá nhân, quản lý mục đích/điều kiện xử lý và data minimization.
- Xem cơ chế sinh với **DP có bảo đảm được triển khai và kiểm chứng đúng** khi phù hợp.
- Kiểm thử memorization, membership, exact match, các nhóm hiếm và utility.
- Xác định kênh phát hành, bên nhận và quyền tải.
- Có retention/disposal cho dữ liệu nguồn, bản trung gian và synthetic output.

### 33.3. Vì sao dữ liệu “giống thật” vừa hữu ích vừa nguy hiểm?

Nếu bộ dữ liệu mô phỏng rất giống hồ sơ thật, nó có thể giúp test chính xác hơn nhưng cũng có thể chứa **dấu vết cần bảo vệ**. Mức giống nên được đánh giá cùng **rủi ro suy ra thông tin người thật**, không chỉ mức chính xác ML.

## 34. Case study: free text hỗ trợ học viên

**Bối cảnh:** Bộ phận hỗ trợ muốn chia sẻ các đoạn hội thoại đã bỏ tên với đối tác để cải thiện tài liệu hướng dẫn.

### 34.1. Tại sao bỏ tên không đủ?

Người dùng có thể viết: “Tôi là học viên duy nhất của lớp cuối tuần, đang điều trị bệnh X và đã trao đổi với giảng viên Y”. Câu này vẫn có thể **nêu danh tính qua mô tả và thuộc tính riêng**, dù email và tên tài khoản đã bị xóa.

### 34.2. Những biện pháp có thể cân nhắc

- Nếu mục đích chỉ là phân tích chủ đề yêu cầu, **tổng hợp các nhóm vấn đề** thay raw chat.
- Loại nội dung cá nhân tự do và thông tin người thứ ba.
- Redaction theo nhiều lớp và kiểm tra chất lượng với dữ liệu giả/được phép.
- Không giữ timestamp chính xác hoặc số ticket hiếm nếu không cần.
- Kiểm tra prompt/model vendor khi dùng AI để phân loại/tóm tắt.
- Hạn chế người nhận, quyền và việc tái công bố.
- Đánh giá lại sau khi có một tập đoạn hội thoại mới.

### 34.3. Không chỉ tin vào model tóm tắt

Một bản tóm tắt có thể giữ nguyên **tình huống hiếm**, suy diễn nhạy cảm hoặc tên riêng. “AI đã viết lại” không đồng nghĩa anonymization.

### 34.4. Quyết định thích hợp

Có thể lựa chọn không chia sẻ row-level transcript, mà xuất **danh mục vấn đề, số lượng theo nhóm phù hợp và mô tả minh họa hoàn toàn giả**.

## 35. Vai trò và trách nhiệm trong tổ chức

| Vai trò | Trách nhiệm tham khảo |
| --- | --- |
| **Product/Business owner** | Nêu mục đích, chỉ số cần, kênh chia sẻ và lợi ích/giới hạn. |
| **Data owner** | Xác nhận nguồn, loại dữ liệu, nhóm người, phép kết hợp và bản sao. |
| **Privacy/Legal/DPO theo thực tế** | Xem điều kiện xử lý, mục tiêu ẩn danh, luật áp dụng, rủi ro và quyền. |
| **Security/Privacy engineering** | Threat model, kiểm thử tiết lộ, access control, logs và phát hiện sai lệch. |
| **Data science/Analytics** | Phương pháp biến đổi, utility, nhóm nhỏ, thống kê và DP khi phù hợp. |
| **ML/AI owner** | Synthetic generation, model memorization, embeddings và training data lineage. |
| **Platform/SRE** | Vùng lưu, pipeline, quyền, retention, release gate và backup. |
| **Vendor management** | Recipient, hợp đồng, subprocessor, quyền kết hợp và onward sharing. |
| **Approver có thẩm quyền** | Quyết định có phạm vi, điều kiện và mức rủi ro còn lại. |
| **Audit/reviewer độc lập khi cần** | Kiểm tra phương pháp, bằng chứng và giới hạn kết luận. |

### 35.1. Reviewer phải hiểu giả định

Một phê duyệt “đã ẩn danh” không có mục đích, recipient, nguồn phụ, test và hạn chế không đủ mạnh để hỗ trợ quyết định chia sẻ rủi ro cao.

### 35.2. Người thực thi và người duyệt có thể khác nhau

Data engineer có thể triển khai pipeline, nhưng việc quyết định dataset **đủ điều kiện công bố hoặc thuộc phạm vi luật nào** cần nguồn có thẩm quyền theo quy trình tổ chức.

### 35.3. Ownership của dữ liệu sau phát hành

Đầu ra vẫn cần người chịu trách nhiệm **monitor drift, khiếu nại, lỗi biến đổi, nguồn phụ mới và kênh thu hồi/cảnh báo** khi có vấn đề.

## 36. Ma trận kiểm thử chất lượng anonymization

| Nhóm kiểm thử | Kịch bản | Điều cần kiểm chứng |
| --- | --- | --- |
| **Input classification** | Cột không gắn nhãn chứa ID hoặc free text. | Không bỏ qua nguồn định danh. |
| **Quasi-ID** | Tổ hợp tuổi/khóa/giờ hiếm. | Đánh giá singling-out và linkage. |
| **Direct identifiers** | Email/tên trong output hoặc metadata. | Không phát hành ngoài scope. |
| **Free text** | Mô tả có biệt danh/người thân/địa điểm. | Redaction và review không bỏ sót rủi ro. |
| **Images/media** | Metadata EXIF hoặc khuôn mặt/giọng. | Kiểm tra nội dung lẫn metadata. |
| **Small groups** | Bộ lọc tạo 1–2 người. | Cơ chế xử lý rủi ro nhóm nhỏ hoạt động. |
| **Differencing** | Hai báo cáo chỉ khác một người. | Không rò qua phép hiệu/truy vấn lặp. |
| **Multiple releases** | Ghép tháng trước với tháng mới. | Review rủi ro tích lũy. |
| **Linkage** | Token/ID ổn định hoặc timestamp. | Không nhầm pseudonymization với anonymity. |
| **Sensitive inference** | Cả nhóm chia sẻ một thuộc tính. | Không dựa chỉ vào k. |
| **DP budget** | Hỏi lặp hoặc tăng phân đoạn. | Budget/contribution bounds đúng thiết kế. |
| **DP unit** | Một người có nhiều events. | Cơ chế bảo vệ theo đơn vị đã duyệt. |
| **Synthetic** | Sinh gần trùng row/đặc điểm hiếm. | Membership/memorization risk được đánh giá. |
| **Utility** | Nhóm hiếm có sai số lớn. | Output được diễn giải đúng, không dùng sai mục đích. |
| **Recipient** | Chuyển từ nội bộ sang public. | Kích hoạt review mới. |
| **Schema drift** | Thêm timestamp chính xác. | Release gate phát hiện thay đổi rủi ro. |
| **Retention** | Bảng tạm còn raw input. | Không coi output là lý do giữ source vô hạn. |
| **Vendor** | SDK gửi IP/device ID. | Không tự tin nhãn “anonymous telemetry”. |
| **Access** | Có thể tải row-level dù UI chỉ tổng hợp. | Kiểm tra backend export/API quyền. |
| **Audit** | Evidence ghi lại full raw dataset. | Metadata tối thiểu và retention riêng. |
| **Unknown data** | Dataset mới thiếu phân loại. | Hold for review, không auto-publish. |

### 36.1. Test cả đường lỗi và export

Một dashboard có thể che ô nhóm nhỏ, nhưng nút **Download CSV**, endpoint API hoặc email scheduled export vẫn tiết lộ. Test phải kiểm tra **mọi kênh kết quả rời hệ thống**, không chỉ màn hình.

### 36.2. Test đối tượng không cần biến đổi

Nếu biến đổi làm sai tổng hoàn thành toàn khóa hoặc số học viên được tính nhiều lần, output không còn phục vụ mục đích. Privacy control phải được cân bằng với **chất lượng có thể dùng được**, không chỉ khả năng che thông tin.

### 36.3. Test sai lệch phiên bản

Một schema/ETL mới có thể làm kết quả cũ không còn bảo đảm. Cần **contract tests và release version**, không sao chép kết luận theo nhãn của pipeline.

## 37. Acceptance criteria bằng Gherkin

~~~gherkin
Feature: Đánh giá và kiểm soát phát hành dữ liệu được tuyên bố ẩn danh

  Scenario: Bỏ tên nhưng vẫn có tổ hợp quasi-ID hiếm
    Given bảng học viên giả đã được xóa email và họ tên
    And tổ hợp khóa hiếm và thời điểm hoàn thành chỉ xuất hiện một lần
    When đánh giá bản phát hành cho người nhận dự kiến
    Then hệ thống không tự xác nhận dữ liệu đã ẩn danh
    And tạo kết quả đánh giá singling-out và nguồn phụ cần xem
    And bản phát hành vẫn chờ người có thẩm quyền duyệt

  Scenario: Một nhóm được tạo từ bộ lọc hẹp
    Given báo cáo có số liệu theo khóa và quý
    When người xem áp thêm bộ lọc tạo nhóm rất nhỏ
    Then release policy xử lý rủi ro theo phương án đã duyệt
    And không tự phát giá trị nhận diện qua ô bị ẩn
    And kết quả từ các truy vấn liên quan được tính trong đánh giá

  Scenario: Hai truy vấn có thể tạo phép chênh lệch
    Given một API trả số người hoàn thành theo các bộ lọc
    When hai truy vấn chỉ khác đóng góp của một học viên giả
    Then cơ chế kiểm soát truy vấn hoặc bảo vệ thống kê hoạt động theo thiết kế
    And không coi một ngưỡng trên từng truy vấn là bảo đảm đủ
    And có test nguy cơ suy luận qua phép hiệu

  Scenario: Token hóa định danh nhưng còn bảng ánh xạ
    Given một dataset dùng token ổn định thay email
    And tổ chức giữ mapping token sang học viên
    When đánh giá trạng thái dữ liệu
    Then hệ thống không tự gắn nhãn anonymous từ việc thay token
    And dữ liệu được quản trị như pseudonymized nếu còn nhận diện theo bối cảnh
    And mapping được phân quyền và giữ theo mục đích riêng

  Scenario: Cấu hình DP cho dữ liệu nhiều sự kiện mỗi người
    Given một học viên giả có nhiều event
    When nhóm kỹ thuật thiết kế công bố thống kê có DP
    Then phải xác định privacy unit và contribution bounds
    And phải ghi cơ chế, thông số và cách quản lý privacy budget
    And không ghi bảo đảm DP nếu thiếu các điều kiện đó

  Scenario: Kênh tải khác màn hình dashboard
    Given dashboard chỉ hiển thị số liệu tổng hợp đã được review
    When người xem thử xuất CSV hoặc gọi reporting API
    Then dữ liệu xuất bị giới hạn theo cùng release policy
    And không rò bảng row-level từ endpoint phụ
    And kết quả kiểm thử có phạm vi và version

  Scenario: Dataset synthetic từ dữ liệu nguồn thật
    Given mô hình sinh dữ liệu được huấn luyện từ bảng cá nhân được phép
    When chuẩn bị công bố tập synthetic
    Then có review memorization, membership và dữ liệu hiếm
    And không tự coi synthetic là anonymous
    And nguồn và bản trung gian vẫn có retention và access policy

  Scenario: Model tóm tắt giữ lại dữ kiện nhận diện
    Given một ticket hỗ trợ giả chứa mô tả hiếm
    When AI tạo bản tóm tắt không có tên
    Then kiểm tra ngữ cảnh, dữ kiện còn nhận diện và metadata
    And không tự công bố chỉ vì kết quả đã được viết lại

  Scenario: Bản phát hành được duyệt cho một nhóm hẹp
    Given assessment có recipient và release model cụ thể
    When nhóm Product đề nghị đăng cùng dữ liệu lên website công khai
    Then yêu cầu review lại rủi ro và điều kiện xử lý
    And không kế thừa approval nội bộ một cách tự động

  Scenario: Thay đổi schema thêm trường mới
    Given pipeline v1 chỉ xuất số hoàn thành theo quý
    When v2 bổ sung timestamp học chính xác
    Then review trigger ghi nhận thay đổi
    And release gate không tự cho phép v2 theo chứng cứ của v1

  Scenario: Lưu bản trung gian chứa dữ liệu gốc
    Given pipeline xuất một báo cáo được đánh giá an toàn hơn
    And notebook tạm vẫn chứa row-level personal data
    When dọn dữ liệu sau tác vụ
    Then notebook và source được xử lý theo retention riêng
    And không tự ghi rằng mọi dữ liệu gốc đã bị ẩn danh

  Scenario: Đánh giá chưa có kết luận
    Given một dataset mới có free text chưa được kiểm tra
    When người dùng chọn phát hành với nhãn anonymous
    Then release status phải giữ pending hoặc blocked theo policy
    And có owner và bước review tiếp theo
    And không tuyên bố anonymous_status approved
~~~

Các scenario là **mẫu tiêu chí hệ thống**, không thay đánh giá khoa học hoặc pháp lý về tính ẩn danh. Tổ chức cần xác định **phương pháp kiểm tra và mức rủi ro** phù hợp trước khi dùng cho release gate thật.

## 38. Đo lường chất lượng, không chỉ số lượng dataset “anonymous”

| Chỉ số | Cách theo dõi | Tránh diễn giải sai |
| --- | --- | --- |
| **Coverage đánh giá** | Tập phát hành có assessment/version hợp lệ. | Có giấy tờ chưa chứng minh kiểm soát thực tế. |
| **Quasi-ID coverage** | Trường và tổ hợp đã được xem xét. | Không chỉ dựa vào tên cột. |
| **Small-group exposure** | Báo cáo có bộ lọc tạo nhóm nhỏ. | Số 0 có thể do thiếu logging/kiểm thử. |
| **Linkage risk** | Những khả năng ghép với nguồn phụ được mô hình hóa/test. | Không thể chứng minh không có nguồn phụ nào. |
| **Multi-release risk** | Bộ báo cáo có lịch sử và differencing tests. | Không chỉ review từng bản riêng. |
| **Redaction misses** | Dữ kiện nhận diện còn trong text/media test. | Bộ phát hiện có false negative. |
| **Synthetic memorization** | Exact/near matches và membership test theo scope. | Không dùng một test để khẳng định an toàn tuyệt đối. |
| **DP accounting completeness** | Unit, mechanism, budget và composition có bằng chứng. | Epsilon không phải xác suất lộ danh tính. |
| **Utility fitness** | Sai số/chỉ tiêu phục vụ nghiệp vụ. | Không dùng dữ liệu nhiễu như giá trị chính xác của cá nhân. |
| **Release drift** | Bản có thay schema, recipient, filters hoặc cohort. | Thay đổi dữ liệu cũng quan trọng như thay code. |
| **Source retention compliance** | Raw/bản trung gian được xử lý đúng lịch. | Output được duyệt không xóa nghĩa vụ ở nguồn. |
| **Incident correction** | Bản phát hành phải sửa/thu hồi do rủi ro mới. | Tăng số sự cố có thể do phát hiện tốt hơn. |
| **Evidence minimization** | Assessment không chứa raw PII thừa. | Đừng tạo kho dữ liệu cá nhân mới để đo KPI. |

Mỗi chỉ số cần **owner, nguồn số liệu, phạm vi, cách diễn giải và hành động khi vượt mức**. Tối ưu tỷ lệ nhãn “anonymous” không phải mục tiêu; mục tiêu là **giảm rủi ro thực và đáp ứng nhu cầu sử dụng hợp lệ**.

## 39. Những sai lầm thường gặp

| Ngộ nhận | Vấn đề | Cách hiểu phù hợp |
| --- | --- | --- |
| “Xóa họ tên là đã ẩn danh.” | Quasi-ID và nguồn phụ còn nhận diện. | Đánh giá toàn bộ dataset/bối cảnh. |
| “Băm email là anonymous.” | Hash có thể dò, liên kết. | Xem như pseudonymous nếu còn nhận diện được. |
| “Mã hóa làm dữ liệu hết tính cá nhân.” | Có khóa và plaintext sau giải mã. | Security khác anonymization. |
| “Token là ngẫu nhiên nên đã ẩn danh.” | Mapping và liên kết ổn định vẫn có. | Phân biệt pseudonymization và kết quả ẩn danh. |
| “K-anonymity bảo đảm không lộ thuộc tính.” | Đồng nhất thuộc tính hoặc background knowledge. | Xem inference, diversity và nguồn bổ trợ. |
| “Có k=5 thì rủi ro tái nhận diện đúng 20%.” | Mô hình đơn giản, prior và ngoài giả định. | Không đổi k thành xác suất tuyệt đối. |
| “Chỉ cần nhóm đủ lớn.” | Differencing, nhiều lần công bố. | Xem query model và release history. |
| “Thêm noise là differential privacy.” | Thiếu định nghĩa, sensitivity, budget và cơ chế. | DP cần bảo đảm có căn cứ. |
| “Epsilon là xác suất lộ.” | Diễn giải sai tham số. | Hiểu DP theo phân bố và composition. |
| “Synthetic không chứa thông tin người thật.” | Model có thể ghi nhớ/reproduce. | Test membership và memorization. |
| “AI tóm tắt đã loại tên nên an toàn.” | Mô tả hiếm và suy diễn còn. | Kiểm tra ngữ cảnh, dữ liệu người thứ ba. |
| “Dataset an toàn cho nội bộ thì công khai được.” | Người nhận và nguồn phụ khác. | Review lại mô hình phát hành. |
| “Dữ liệu gốc đã ẩn danh vì output là tổng.” | Bản nguồn vẫn chứa PII. | Quản trị nguồn/bản trung gian riêng. |
| “NDA của vendor biến data thành anonymous.” | Hợp đồng kiểm soát hành vi, không đổi nội dung. | Xem cả tính nhận diện và nghĩa vụ. |
| “Không có tên là không có quyền chủ thể.” | Nguồn/mapping vẫn có thể là personal data. | Xem đúng dataset và quyền theo luật. |
| “Một review dùng vĩnh viễn.” | Data, schema, nguồn phụ, kênh có thể đổi. | Version và trigger đánh giá lại. |
| “Ẩn danh hóa cho phép thu mọi dữ liệu trước.” | Xử lý nguồn vẫn cần điều kiện/mục đích. | Privacy by Design và minimization trước thu. |
| “Kết quả test không tái nhận diện tức tuyệt đối không thể.” | Phương pháp thử có giới hạn. | Ghi residual risk và context. |

## 40. Tình huống luyện tập

### Tình huống A — Danh sách điểm không tên

Một bảng điểm đã bỏ email và tên nhưng giữ ngày sinh, nhóm lớp nhỏ và giờ kiểm tra.

**Gợi ý:** Quasi-ID có thể liên kết với lịch học và người tham gia; cần purpose, minimization và risk assessment.

### Tình huống B — Email được SHA-256

Nhóm phân tích thay email bằng SHA-256 cố định rồi phát bảng ra ngoài.

**Gợi ý:** Có thể dò theo danh sách ứng viên và liên kết nhiều dataset; không tự là ẩn danh.

### Tình huống C — Một học viên trong lớp đặc biệt

Báo cáo ghi “100% học viên khóa hiếm hoàn thành với điểm cao”.

**Gợi ý:** Nếu chỉ một người trong khóa, người biết danh sách có thể suy ra thông tin; xem nhóm nhỏ và công bố.

### Tình huống D — Hai lần tải báo cáo

Đầu tháng bảng có 18 người đạt, cuối tháng có 19; mọi người đều biết ai mới tham gia.

**Gợi ý:** Rò rỉ qua differencing/dữ liệu theo thời gian dù từng bảng chỉ tổng hợp.

### Tình huống E — Token ổn định nhiều năm

Một dataset dùng mã token thay email để theo dõi tiến độ nhiều khóa.

**Gợi ý:** Linkability mạnh; dữ liệu có thể là pseudonymized và cần quyền/retention riêng.

### Tình huống F — Dữ liệu synthetic sinh từ người học thật

Model sinh ra một record có các thuộc tính hiếm giống hệt một người thật.

**Gợi ý:** Xem memorization, membership inference và việc phát hành, không tự coi synthetic an toàn.

### Tình huống G — Transcript chat được viết lại

Bản chat không có tên nhưng nhắc đến một sự kiện riêng tư chỉ một người từng trải qua.

**Gợi ý:** Redaction theo ngữ nghĩa và kiểm tra thông tin bổ trợ, không chỉ NER.

### Tình huống H — Bảng ảnh đã làm mờ mặt

Ảnh còn biển tên, vị trí GPS và bảng lớp trên tường.

**Gợi ý:** Metadata và bối cảnh trực quan vẫn có khả năng nhận diện.

### Tình huống I — Đặt k=3 cho lớp có thuộc tính giống nhau

Mỗi nhóm ba người đều có cùng một thuộc tính nhạy cảm.

**Gợi ý:** K-anonymity không giải quyết suy luận thuộc tính; cần đánh giá inference.

### Tình huống J — API DP bị gọi liên tục

Cơ chế sinh kết quả có noise nhưng client được truy vấn không giới hạn số lần.

**Gợi ý:** Cần thiết kế privacy accounting, composition, contribution bounds và quyền truy vấn.

### Tình huống K — Dashboard nội bộ đổi thành public

Product đăng báo cáo cũ lên Internet vì đánh giá nội bộ từng ghi low risk.

**Gợi ý:** Người nhận, nguồn phụ và khả năng thu hồi thay đổi; phải review phát hành mới.

### Tình huống L — Dữ liệu đã tổng hợp, raw CSV vẫn còn

Nhóm vận hành giữ file raw ở folder mở rộng quyền sau khi công bố báo cáo tổng.

**Gợi ý:** Source và bản trung gian vẫn là dữ liệu cá nhân, cần quản lý mục đích, quyền và retention.

### Tình huống M — Nghiên cứu yêu cầu hồ sơ từng người

Đối tác khẳng định họ cần bảng row-level để kiểm tra thuật toán.

**Gợi ý:** Xem phương án pseudonymization có điều kiện, safe environment và kiểm soát; không tự gắn nhãn anonymous để đơn giản hợp đồng.

### Tình huống N — Dữ liệu trẻ em trong nhóm nhỏ

Báo cáo trường chỉ vài học viên có nhu cầu hỗ trợ học tập đặc biệt.

**Gợi ý:** Rủi ro tác động cao, khả năng suy luận từ nhóm và nghĩa vụ áp dụng; giảm chi tiết/giới hạn công bố.

### Tình huống O — Bằng chứng đánh giá lưu toàn bộ source

Một audit folder chứa bản gốc từng học viên để chứng minh pipeline đã xóa tên.

**Gợi ý:** Evidence minimization và quyền/retention; không tạo bản sao PII dư.

### Tình huống P — Đổi endpoint của vendor analytics

SDK trước chỉ nhận số liệu tổng, bản mới thêm IP, device ID và event timestamp.

**Gợi ý:** Xem payload thực, mục đích, recipient và trạng thái personal data; “anonymous analytics” trong marketing không đủ.

## 41. Câu hỏi tự kiểm tra

**Câu 1.** Anonymization khác việc xóa tên như thế nào?

*Gợi ý:* Cần đánh giá khả năng nhận diện bằng tổ hợp dữ liệu, nguồn phụ và người nhận.

**Câu 2.** Pseudonymization có luôn làm dữ liệu hết tính cá nhân không?

*Gợi ý:* Không; mapping và dữ liệu bổ trợ có thể cho phép liên kết lại.

**Câu 3.** Singling out khác linkability ra sao?

*Gợi ý:* Một bên tách được một cá nhân; một bên liên kết các bản ghi/nguồn về cùng cá nhân.

**Câu 4.** Inference có thể xảy ra khi không biết tên người không?

*Gợi ý:* Có; biết thuộc nhóm có thể tiết lộ thuộc tính khi nhóm đồng nhất.

**Câu 5.** Quasi-identifier có phải chỉ là tuổi và địa chỉ?

*Gợi ý:* Không; tùy ngữ cảnh, timestamp, khóa hiếm, chuỗi hành vi, device đều có thể góp phần.

**Câu 6.** K-anonymity bảo đảm điều gì và không bảo đảm điều gì?

*Gợi ý:* Bảo đảm nhóm theo quasi-ID đã chọn trong mô hình; không bảo vệ mọi inference/nguồn phụ/phát hành.

**Câu 7.** Epsilon trong DP có phải xác suất dữ liệu cá nhân bị lộ?

*Gợi ý:* Không; cần hiểu bảo đảm về phân bố đầu ra và các giả định.

**Câu 8.** Vì sao nhiều truy vấn DP cần quản lý budget?

*Gợi ý:* Composition và khả năng tổng hợp thông tin qua nhiều kết quả.

**Câu 9.** Synthetic data có luôn ẩn danh không?

*Gợi ý:* Không; model có thể ghi nhớ hoặc tái tạo đặc điểm từ nguồn thật.

**Câu 10.** Vì sao việc công bố báo cáo nhiều kỳ có thể lộ thông tin?

*Gợi ý:* Chênh lệch và liên kết nguồn phụ.

**Câu 11.** Masking trên dashboard đã bảo vệ dữ liệu gửi cho vendor trước đó chưa?

*Gợi ý:* Không nhất thiết; cần kiểm soát tại điểm dữ liệu rời vùng tin cậy.

**Câu 12.** Một tập đã tổng hợp có làm mọi bản nguồn hết dữ liệu cá nhân?

*Gợi ý:* Không; raw source và bản trung gian còn cần quản trị riêng.

**Câu 13.** Điều gì thay đổi khi chuyển bảng từ nội bộ sang công khai?

*Gợi ý:* Người nhận, nguồn phụ, thời gian tồn tại, khả năng kết hợp và thu hồi.

**Câu 14.** Có nên tái nhận diện một tập được đánh giá ẩn danh để đáp ứng mọi yêu cầu quyền không?

*Gợi ý:* Không tự quyết; xem trạng thái dữ liệu, mapping, quyền, nghĩa vụ và luật áp dụng.

**Câu 15.** Vì sao không thể tuyên bố “100% không tái nhận diện” từ một bài test?

*Gợi ý:* Giới hạn mô hình đối thủ, nguồn phụ, thời điểm và phương pháp.

**Câu 16.** Privacy by Design hỗ trợ anonymization từ lúc nào?

*Gợi ý:* Ngay khi xác định mục đích, dữ liệu cần, kênh phát hành và phương án không thu/chia sẻ dữ liệu thô.

## 42. Checklist đánh giá trước khi công bố dữ liệu

### 42.1. Mục đích và nguồn

- [ ] Mục đích phân tích/chia sẻ được xác định và có owner.
- [ ] Đã xem có thể đáp ứng mục đích bằng **số liệu tổng hợp ít chi tiết hơn** không.
- [ ] Loại dữ liệu, người liên quan, độ nhạy cảm và nguồn đã được kiểm kê.
- [ ] Có đánh giá điều kiện xử lý dữ liệu nguồn theo luật/bối cảnh.
- [ ] Không thu thêm trường ngoài nhu cầu chỉ vì có kế hoạch ẩn danh sau.
- [ ] Có data lineage tới logs, file, AI, warehouse và bản sao.
- [ ] Có đánh giá dữ liệu trẻ em/nhóm dễ chịu tác động khi liên quan.

### 42.2. Khả năng nhận diện lại

- [ ] Đã loại/giảm direct identifiers trong phạm vi được duyệt.
- [ ] Quasi-identifiers và tổ hợp hiếm được xác định.
- [ ] Đã đánh giá singling out, linkability và inference.
- [ ] Có mô hình nguồn bổ trợ và người nhận thực tế.
- [ ] Đã xem rủi ro nhóm nhỏ, thuộc tính đồng nhất và tổ hợp bộ lọc.
- [ ] Có test chênh lệch giữa các báo cáo, nhiều lần phát hành và query lặp.
- [ ] Free text, hình ảnh, âm thanh và metadata đã được kiểm tra nếu có.
- [ ] Không xem hashing, masking, tokenization hoặc encryption tự là ẩn danh.
- [ ] K-anonymity/l-diversity/t-closeness nếu dùng có giả định và giới hạn rõ.
- [ ] DP nếu dùng có cơ chế, unit, sensitivity, budget và composition.
- [ ] Synthetic nếu dùng có test memorization/membership/rare records.
- [ ] Rủi ro còn lại được ghi đúng, không tuyên bố vô điều kiện.

### 42.3. Kênh phát hành

- [ ] Người nhận, mục đích, quyền và mô hình công bố được ghi.
- [ ] Dashboard, API, export, email và raw downloads đều theo policy.
- [ ] Không có endpoint phụ lộ row-level dataset.
- [ ] Có cơ chế kiểm soát truy vấn nếu cho phép filter tùy ý.
- [ ] Đã xem khả năng kết hợp bảng khác, re-publication và onward sharing.
- [ ] Đã đánh giá riêng nếu chuyển từ nội bộ sang công khai.
- [ ] Vendor/product terms và vùng xử lý được đối chiếu khi cần.
- [ ] Có release ID, version, ngày và người phê duyệt.
- [ ] Kênh phân phối và khả năng thu hồi/hạn chế đã được xem xét.

### 42.4. Kiểm thử, bằng chứng và vòng đời

- [ ] Đã dùng dữ liệu giả hoặc dữ liệu được phép trong test.
- [ ] Có test negative-path cho nhóm nhỏ, linkage và differencing.
- [ ] Utility đáp ứng mục đích và sai số được thông báo đúng.
- [ ] Có assessment ID, transformation version và audit metadata tối thiểu.
- [ ] Không lưu full raw dataset vào hồ sơ bằng chứng không cần.
- [ ] Bảng mapping, nguồn, bản trung gian và model artifact có retention riêng.
- [ ] Không mặc định output được duyệt làm mất nghĩa vụ với nguồn cá nhân.
- [ ] Có quy trình xử lý yêu cầu quyền đối với bản nguồn/pseudonymized còn nhận diện.
- [ ] Có trigger review khi schema, người nhận, cohort, model hoặc nguồn phụ thay đổi.
- [ ] Có runbook nếu phát hiện rò rỉ khả năng nhận diện sau phát hành.
- [ ] Kết luận của assessment có phạm vi, giả định, owner và hạn xem lại.

## 43. Cách xử lý khi phát hiện rủi ro nhận diện lại

Một bản công bố trước đó có thể bị phát hiện **có thể ghép với nguồn khác** hoặc để lộ một nhóm học viên rất nhỏ. Đừng chỉ thay tên tập dữ liệu rồi coi sự cố đã được xử lý.

### Bước 1 — Xác nhận dữ kiện

Xác định bản phát hành, phiên bản, kênh và thông tin có thể nhận diện. Kiểm thử bằng **tập dữ liệu/định danh giả hoặc phạm vi có quyền**, không mở rộng việc liên kết danh tính người thật không cần thiết.

### Bước 2 — Giảm tiếp tục phân phối

Tùy thẩm quyền và thiết kế, tạm dừng tải hoặc truy vấn, hạn chế API/filter, thu hồi quyền và thông báo cho bên nhận khi phù hợp. Với dữ liệu đã tải công khai, **không tự giả định thu hồi hết**.

### Bước 3 — Đánh giá người bị ảnh hưởng và khả năng liên kết

Xem nhóm dữ liệu, cách tấn công, nguồn phụ, mức độ nhạy cảm, các bản chia sẻ và phạm vi dữ liệu có thể bị suy ra. Ghi những điều chưa thể xác minh.

### Bước 4 — Phối hợp Security/Privacy/Legal

Xác định liệu đây là **sai lệch thiết kế, sự cố an toàn dữ liệu hoặc tình huống phát sinh nghĩa vụ báo cáo/thông báo** theo luật áp dụng. Không khẳng định mọi nguy cơ linkage đều có một nghĩa vụ giống nhau.

### Bước 5 — Khắc phục sản phẩm dữ liệu

Giảm chi tiết, gom nhóm, thay đổi filter, áp biện pháp bảo vệ thống kê phù hợp, ngừng phát hành hoặc thay bằng dữ liệu giả, cùng các biện pháp hợp lệ được duyệt. Không chỉ xóa tên một lần nữa.

### Bước 6 — Xử lý bản đã phát hành

Tra các bên nhận, báo cáo đã tải và khả năng thu hồi/giới hạn sử dụng. Ghi nhận **đã yêu cầu, đã nhận xác nhận, đã kiểm tra và phần chưa thể kiểm soát**, không tự viết “mọi bản sao đã xóa”.

### Bước 7 — Sửa quy trình release

Bổ sung test nguồn phụ, cross-release, small-group, output channel, evidence và change triggers. Mở lại assessment khi phạm vi thay đổi.

### Bước 8 — Đóng với bằng chứng

Chỉ ghi kết luận dựa trên **phương pháp và mức kiểm chứng** có thật. Nếu còn residual risk, phải nêu chủ sở hữu và biện pháp tiếp tục thay vì tạo thông báo “anonymization fixed 100%”.

## 44. Các nguyên tắc quyết định nhanh

Khi đối mặt một yêu cầu “hãy ẩn danh dataset này”, có thể tự hỏi:

1. **Có cần dataset theo từng người không, hay chỉ số tổng đã đủ?**
2. **Có cách tránh thu hoặc tránh chia sẻ dữ liệu gốc không?**
3. **Dữ liệu còn chứa direct/quasi identifiers, text/metadata nhận diện không?**
4. **Người nhận biết gì và có thể ghép với nguồn khác không?**
5. **Có thể tách một người, liên kết lịch sử hoặc suy ra thuộc tính nhạy cảm không?**
6. **Nếu phát hành nhiều lần hoặc lọc tự do, rủi ro thay đổi thế nào?**
7. **Kỹ thuật nào phù hợp mục đích và có giới hạn gì?**
8. **Kết quả còn hữu ích và không gây hiểu nhầm số liệu không?**
9. **Ai có thẩm quyền phê duyệt, bằng chứng và kế hoạch review?**
10. **Nguồn, mapping, logs và bản trung gian được quản trị ra sao?**

Nếu chưa có câu trả lời có căn cứ, kết quả phù hợp thường là **chưa đủ điều kiện tuyên bố dữ liệu ẩn danh**, dù đã thực hiện nhiều phép biến đổi.

## 45. Tổng kết

**Anonymization** là quá trình nhằm tạo ra **dữ liệu không còn gắn với cá nhân có thể được nhận diện theo đánh giá và khung pháp lý áp dụng**, chứ không đơn thuần xóa tên, email hoặc thay bằng token. Để hiểu đúng, phải xem **quasi-identifiers, thông tin bổ trợ, singling out, linkability và inference**, cũng như kênh công bố và những bản phát hành có thể kết hợp.

Các công cụ như **generalization, suppression, aggregation, k-anonymity, l-diversity, t-closeness, synthetic data và differential privacy** có những vai trò và giới hạn khác nhau. Không có một nhãn kỹ thuật hoặc con số duy nhất thay được **threat model, kiểm thử, đánh giá tiện ích, phê duyệt theo phạm vi và theo dõi sau phát hành**. **Pseudonymization, mã hóa, băm và kiểm soát quyền** có thể bảo vệ dữ liệu tốt hơn nhưng không tự biến dữ liệu thành anonymous.

Trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**, ẩn danh hóa là một thực hành của **Privacy by Design trong toàn vòng đời**: xác định mục đích trước thu thập, giảm dữ liệu, chọn cách chia sẻ ít rủi ro, quản lý bên nhận và chuyển giao, thực hiện quyền với nguồn còn nhận diện, lưu giữ/xóa bản trung gian và đánh giá tác động khi thay đổi.

**Kết luận:** Trước khi gọi một tập dữ liệu là ẩn danh, cần chứng minh **ai có thể nhìn thấy gì, những khả năng nhận diện lại nào đã được xem xét, biện pháp và kiểm thử nào đã áp dụng, rủi ro còn lại ra sao và bối cảnh nào khiến kết luận phải được đánh giá lại**. Cách tiếp cận tốt nhất thường bắt đầu bằng **không thu hoặc không chia sẻ dữ liệu cá nhân chi tiết khi mục đích không thực sự cần**.

## Gợi ý nguồn tham khảo để đối chiếu

Các tài liệu dưới đây dùng để tìm hiểu khái niệm và phương pháp. Khi áp dụng cho dự án thực tế, cần kiểm tra **phiên bản, phạm vi pháp luật, mô hình dữ liệu và điều kiện cụ thể**.

1. **GDPR, Article 4(5) và Recital 26** — khái niệm giả danh hóa và tiêu chí liên quan tới tính có thể nhận diện của cá nhân: [EUR-Lex Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **Article 29 Working Party, Opinion 05/2014 on Anonymisation Techniques** — phân tích nguy cơ tách riêng, liên kết và suy luận trong đánh giá ẩn danh hóa: [Trang tài liệu của cơ quan EU](https://ec.europa.eu/justice/article-29/documentation/opinion-recommendation/files/2014/wp216_en.pdf).
3. **NIST, Privacy Framework** — khung quản trị và đánh giá rủi ro quyền riêng tư: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
4. **NIST, De-Identification of Personal Information (NISTIR 8053)** — khái niệm và phương pháp giảm nhận diện: [NISTIR 8053](https://nvlpubs.nist.gov/nistpubs/ir/2015/NIST.IR.8053.pdf).
5. **NIST, Differential Privacy publications/resources** — các khái niệm và đánh giá trong privacy-preserving statistics: [NIST Privacy Engineering](https://www.nist.gov/itl/applied-cybersecurity/privacy-engineering).
6. **ENISA, Pseudonymisation and anonymisation resources** — thực hành bảo vệ dữ liệu và phân tích rủi ro: [ENISA publications](https://www.enisa.europa.eu/publications).

**Nhắc lại:** Bản thân một tài liệu tham khảo, kỹ thuật hoặc chứng chỉ không tự cấp nhãn “đã ẩn danh”. Kết luận phải dựa trên **dữ liệu, mục đích, nguồn phụ, người nhận và khả năng xử lý cụ thể**, với review theo luật áp dụng.


