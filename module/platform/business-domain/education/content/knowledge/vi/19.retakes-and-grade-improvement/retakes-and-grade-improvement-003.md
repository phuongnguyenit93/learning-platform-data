# Liên kết các lần đăng ký với cùng nghĩa vụ học phần

> **Trọng tâm bài học:** Liên kết từng lần đăng ký học ban đầu, học lại hoặc cải thiện với đúng nghĩa vụ trong chương trình áp dụng cho sinh viên, đồng thời giữ nguyên lịch sử thực học. **Nguyên tắc cốt lõi:** Nghĩa vụ là điểm tổng hợp bằng chứng theo cơ sở đào tạo, khóa và phiên bản chính sách; không gộp các lần học, không tính trùng tín chỉ và không coi lần thi hay mục chờ là một lần đăng ký mới.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, nghĩa vụ, lần đăng ký, lần thi và phiên bản kết quả trong một lịch sử học lại.
- Xác định đúng nghĩa vụ đích từ hồ sơ theo học, phiên bản chương trình và quyết định tương đương có phạm vi áp dụng.
- Thiết kế hồ sơ liên kết và quyết định tổng hợp đủ căn cứ để giải thích điểm đại diện, tín chỉ tích lũy và trạng thái đạt.
- Tính lại kết luận khi phúc khảo thay đổi kết quả, nhưng vẫn bảo toàn quyết định và bằng chứng lịch sử.
- Kiểm chứng các nhánh danh sách chờ, tranh suất cuối, đăng ký trùng nghĩa vụ và công nhận tín chỉ mà không tạo thành quả học tập giả.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một sinh viên có thể đăng ký một học phần ở nhiều kỳ: lần đầu chưa đạt, lần sau học lại, rồi đăng ký cải thiện điểm. Mỗi lần có lớp học phần, lịch học, học phí và kết quả riêng, nhưng không vì vậy mà sinh viên phải hoàn thành ba nghĩa vụ tín chỉ giống nhau.

Câu hỏi trung tâm của bài này là:

> Những lần đăng ký nào đang cung cấp bằng chứng cho cùng một nghĩa vụ trong chương trình mà sinh viên phải hoàn thành, và bằng chứng nào được dùng ở từng thời điểm?

Nếu chỉ nhóm dữ liệu theo mã học phần, hệ thống có thể bỏ sót lần học lại sau khi đổi mã. Nếu chỉ lấy lần đăng ký mới nhất, hệ thống có thể thay một điểm đạt bằng điểm thấp hơn trái quy định. Nếu cộng tín chỉ của mọi lần đạt, báo cáo xét tốt nghiệp có thể ghi nhận trùng.

Bài học tập trung vào mô hình nghiệp vụ học lại và cải thiện trong quản lý đào tạo. Các quy tắc và tên cơ sở đào tạo trong ví dụ đều **giả định để học tập**, không phải quy định áp dụng chung. Khi triển khai thực tế, từng quyết định phải dẫn được tới cơ sở đào tạo, chương trình áp dụng cho khóa và phiên bản chính sách đã phê duyệt.

## 2. Phân biệt các đối tượng trước khi liên kết

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Học phần | Đơn vị nội dung đào tạo trong danh mục | CS203 – Cơ sở dữ liệu, 3 tín chỉ |
| Yêu cầu trong chương trình | Quy định phải hoàn thành một học phần hoặc một nhóm lựa chọn của một phiên bản chương trình | Yêu cầu bắt buộc REQ-DB của CT-CNTT-K2025-v2 |
| Nghĩa vụ học phần của sinh viên | Một yêu cầu đã được áp dụng cho một sinh viên trong một hồ sơ theo học chương trình cụ thể | OBL-071: sinh viên SV025 phải hoàn thành REQ-DB |
| Kỳ học | Khoảng thời gian đào tạo và quản lý đăng ký | HK2 năm học 2025–2026 |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong một kỳ, có sức chứa và lịch riêng | LHP-CS203-04 |
| Lần đăng ký | Việc sinh viên đăng ký vào một lớp học phần, với trạng thái và lịch sử riêng | REG-202 |
| Lần thi | Một lần dự thi hoặc đánh giá theo quy định, thuộc quá trình đánh giá của một lần đăng ký | EXAM-202-02 |
| Kết quả học phần | Kết quả tổng kết của một lần đăng ký, hình thành từ các thành phần đánh giá | RESULT-202, phiên bản 1 |
| Quyết định hoàn thành nghĩa vụ | Kết luận dùng bằng chứng nào để xét đạt, tín chỉ và điểm đại diện | DEC-071-03 |

**Một lần thi bổ sung không mặc nhiên là một lần đăng ký học lại.** Nếu sinh viên chỉ thi lại trong phạm vi lần đăng ký REG-202, lần thi mới vẫn thuộc REG-202. Chỉ tạo lần đăng ký mới khi thực sự có nghiệp vụ đăng ký học phần mới theo quy định của cơ sở đào tạo.

Tương tự, phúc khảo thường tạo phiên bản kết quả hoặc quyết định điều chỉnh của lần đánh giá liên quan. Phúc khảo không tự sinh thêm một lần học.

### 2.1. “Cùng học phần” chưa chắc là “cùng nghĩa vụ”

Một sinh viên học đồng thời hai chương trình có thể gặp học phần cùng mã trong cả hai chương trình. Hai nghĩa vụ cần được nhận diện riêng theo hồ sơ theo học, dù một kết quả có thể được phép dùng làm bằng chứng cho cả hai nếu chính sách cho phép.

Ngược lại, hai học phần khác mã có thể cùng được chấp nhận để đáp ứng một nghĩa vụ khi có quyết định tương đương hoặc thay thế hợp lệ.

Vì vậy, không dùng riêng khóa `student_id + course_code` để định danh nghĩa vụ.

### 2.2. Yêu cầu lựa chọn cần được mô hình hóa đúng bản chất

Với yêu cầu “chọn một trong hai học phần CS203 hoặc IS205”, một lần đăng ký IS205 có thể đáp ứng cùng nghĩa vụ lựa chọn trước đó sinh viên đã cố gắng hoàn thành bằng CS203.

Nhưng với yêu cầu “tích lũy ít nhất 9 tín chỉ tự chọn từ nhóm G”, không nên mặc định toàn bộ nhóm chỉ là một nghĩa vụ học phần 3 tín chỉ. Cần biểu diễn yêu cầu nhóm và các phần phân bổ tín chỉ, hoặc các vị trí lựa chọn theo cách chương trình quy định. Việc thay thế một lựa chọn không được xóa bằng chứng của lựa chọn cũ hay làm tăng giả tạo tổng tín chỉ.

## 3. Xác lập gốc nghĩa vụ từ chương trình áp dụng cho khóa

Trước khi gắn lần đăng ký mới, cần trả lời được bốn câu hỏi:

1. Sinh viên đang được xét trong hồ sơ theo học chương trình nào?
2. Khóa đó áp dụng phiên bản chương trình nào, và có quyết định chuyển chương trình riêng hay không?
3. Yêu cầu nào trong phiên bản đó đang được đáp ứng?
4. Học phần đăng ký có được chấp nhận cho yêu cầu ấy theo quy tắc tương đương, thay thế hoặc công nhận nào?

Một bộ định danh nghiệp vụ có thể gồm:

| Thuộc tính | Vai trò |
|---|---|
| `student_program_id` | Phân biệt sinh viên theo từng hồ sơ theo học chương trình |
| `curriculum_version_id` | Chương trình áp dụng cho khóa hoặc theo quyết định chuyển đổi |
| `requirement_id` | Yêu cầu trong chính phiên bản chương trình đó |
| `obligation_id` | Định danh ổn định cho nghĩa vụ cá nhân |
| `requirement_snapshot` | Nội dung yêu cầu được áp dụng: loại yêu cầu, số tín chỉ, mức đạt, nhóm chấp nhận |
| `application_decision_id` | Quyết định áp dụng hoặc điều chỉnh chương trình cho sinh viên, nếu có |

Ảnh chụp yêu cầu giúp giải thích quyết định cũ; nó không thay thế tài liệu chương trình gốc. Khi chương trình thay đổi, không âm thầm sửa ảnh chụp cũ rồi diễn giải như thể quy định mới đã có từ đầu.

### Ví dụ về đổi mã học phần

Chương trình CT-CNTT-K2025-v2 quy định REQ-DB là học phần CS203, 3 tín chỉ. Từ một kỳ sau, cơ sở đào tạo mở DB203. Quyết định MAP-17 cho phép sinh viên thuộc chính chương trình này dùng DB203 để đáp ứng REQ-DB.

Khi sinh viên đăng ký DB203:

- Giữ nguyên học phần thực học là DB203 và lớp thực học tương ứng.
- Liên kết lần đăng ký mới với OBL-071.
- Lưu MAP-17 làm căn cứ chấp nhận.
- Không sửa các lần đăng ký CS203 trước đó thành DB203.
- Không suy ra DB203 được chấp nhận cho mọi khóa hoặc mọi chương trình.

Nếu DB203 có số tín chỉ hoặc nội dung khác, quyết định phải nói rõ phần được công nhận, phần còn thiếu và yêu cầu bổ sung. Trùng tên hoặc gần giống nội dung không phải là căn cứ đủ để tự động gộp nghĩa vụ.

## 4. Mô hình liên kết: giữ từng lần học, tổng hợp ở nghĩa vụ

Mô hình khái niệm tối thiểu:

```mermaid
flowchart TD
    SP["Hồ sơ theo học SP-025"] --> OBL["Nghĩa vụ OBL-071"]
    CT["CT-CNTT-K2025-v2 và REQ-DB"] --> OBL
    OBL --> LK1["Liên kết ban đầu"]
    OBL --> LK2["Liên kết học lại"]
    OBL --> LK3["Liên kết cải thiện theo MAP-17"]
    LK1 --> R1["REG-101"]
    LK2 --> R2["REG-202"]
    LK3 --> R3["REG-303"]
    R2 --> LHP["Lớp học phần và kỳ thực học"]
    R2 --> EX["Các lần thi và thành phần đánh giá"]
    R2 --> RS["Các phiên bản kết quả tổng kết"]
    R2 --> FEE["Học phí và điều chỉnh riêng"]
    R1 --> EV["Tập bằng chứng có hiệu lực"]
    RS --> EV
    R3 --> EV
    EV --> DEC["Quyết định tổng hợp theo thời điểm"]
    POL["Chính sách theo cơ sở và phiên bản"] --> DEC
    OBL --> DEC
```

Đây là liên kết bằng chứng, không phải thao tác gộp hoặc xóa bản ghi đăng ký. Mỗi lần đăng ký đều có lớp, kỳ, đánh giá và học phí riêng như nhánh REG-202; sơ đồ chỉ mở rộng một nhánh để tránh lặp hình. Tập bằng chứng chỉ nhận kết quả đủ điều kiện sử dụng, không nhận mọi phiên bản điểm từng tồn tại.

### 4.1. Dữ liệu cần giữ trên liên kết

| Nhóm dữ liệu | Nội dung cần có | Mục đích |
|---|---|---|
| Định danh | ID liên kết, nghĩa vụ, lần đăng ký | Truy ngược tới đúng lần học |
| Quan hệ nghiệp vụ | Ban đầu, học lại, cải thiện, thay thế | Giải thích lý do của lần đăng ký |
| Căn cứ chương trình | Phiên bản chương trình, yêu cầu, quyết định tương đương | Chứng minh học phần được chấp nhận |
| Căn cứ chính sách | Cơ sở đào tạo, mã và phiên bản chính sách, điều khoản | Giải thích điều kiện và cách xử lý |
| Trạng thái liên kết | Đề xuất, được chấp nhận, vô hiệu, được thay thế | Không nhầm liên kết dự kiến với bằng chứng hợp lệ |
| Thời gian | Ngày hiệu lực, ngày ghi nhận | Phân biệt hiệu lực nghiệp vụ với thời điểm nhập hệ thống |
| Kiểm soát thay đổi | Người hoặc quy trình phê duyệt, lý do, liên kết bị thay thế | Sửa sai có dấu vết |

Loại “học lại” hoặc “cải thiện” phản ánh phân loại tại thời điểm chấp nhận đăng ký. Nếu điểm cũ bị sửa sau đó, cần đánh giá lại theo quy trình, không ghi đè nhãn cũ đến mức mất căn cứ ra quyết định ban đầu.

### 4.2. Ba trạng thái không được trộn làm một

- **Trạng thái xử lý đăng ký:** yêu cầu đang chờ; lần đăng ký đã xác nhận, đã hủy, đã rút hoặc đã hoàn tất. Mục chờ riêng không được tính thành một lần đăng ký đã xác nhận.
- **Trạng thái kết quả:** chưa có, tạm tính, chính thức, bị thay thế bởi kết quả điều chỉnh.
- **Trạng thái nghĩa vụ:** chưa có bằng chứng đạt, đang học nhưng chưa đủ bằng chứng đạt, đã đạt, cần xem xét lại.

Một lần đăng ký được xác nhận không làm nghĩa vụ “đã đạt”. Một nghĩa vụ đã đạt cũng không làm lần đăng ký cải thiện đang học biến thành “hoàn tất”.

“Đang cải thiện” nên là thông tin hoạt động bổ sung. Nó có thể cùng tồn tại với trạng thái “đã đạt” của nghĩa vụ.

### 4.3. Không dùng số thứ tự lần học thay cho định danh

REG-101 và REG-202 phải có ID ổn định. Nhãn “lần 1”, “lần 2” chỉ có ý nghĩa khi định nghĩa rõ:

- Đếm tất cả yêu cầu đăng ký hay chỉ đăng ký được xác nhận?
- Lần rút học có được tính không?
- Lần chờ nhưng chưa có chỗ có được tính không?
- Thi lại trong cùng đăng ký có được tính không?

Số lần phục vụ giới hạn học lại hoặc tính phí là một kết quả theo chính sách, không nhất thiết bằng số dòng đăng ký trong cơ sở dữ liệu.

## 5. Quy trình gắn một lần đăng ký mới

### Bước 1: tìm đúng nghĩa vụ

Từ hồ sơ theo học, xác định chương trình áp dụng và yêu cầu cần hoàn thành. Nếu có nhiều nghĩa vụ phù hợp, phải phân giải bằng quy tắc phân bổ đã được phê duyệt hoặc lựa chọn có kiểm soát. Không chọn tùy tiện bản ghi đầu tiên trùng mã.

### Bước 2: kiểm tra đường chấp nhận học phần

Học phần có thể được chấp nhận trực tiếp, qua tương đương hoặc qua quyết định thay thế. Kiểm tra phạm vi khóa, cơ sở đào tạo, thời hạn hiệu lực và các điều kiện kèm theo.

Nếu chưa có căn cứ, có thể ghi nhận yêu cầu xem xét, nhưng không đánh dấu học phần đã được công nhận cho nghĩa vụ.

### Bước 3: phân loại mục đích tại thời điểm đăng ký

Đọc kết quả chính thức đang có hiệu lực tại thời điểm xét đăng ký:

- Chưa có kết quả đạt: có thể là học lại nếu đáp ứng điều kiện của chính sách.
- Đã có kết quả đạt: có thể là cải thiện nếu được phép.
- Kết quả đang phúc khảo: áp dụng đúng quy định về giá trị tạm thời của kết quả và việc cho phép đăng ký.
- Đã được công nhận tín chỉ: kiểm tra riêng việc có được học cải thiện hay không.

Việc “đã đạt” phải dựa trên quyết định có thẩm quyền, không chỉ dựa trên một điểm thành phần.

### Bước 4: kiểm tra điều kiện của lần đăng ký

Liên kết đúng nghĩa vụ vẫn chưa đủ để xác nhận đăng ký. Cần kiểm tra các điều kiện thực sự áp dụng, chẳng hạn:

- Tiên quyết theo chương trình của khóa và chính sách kiểm tra tại thời điểm đăng ký.
- Giới hạn số lần học lại, số tín chỉ đăng ký, thời hạn cải thiện.
- Trùng lịch với các lớp đã xác nhận.
- Trạng thái học vụ hoặc công nợ nếu chúng là điều kiện đăng ký.
- Có một lần đăng ký khác đang hoạt động cho cùng nghĩa vụ trong khoảng học bị cấm trùng hay không.
- Còn suất học hoặc chỉ có thể vào danh sách chờ.

Một lần thi lại trong REG-202 không được dùng làm lý do tạo REG-203 nếu quy trình chỉ cho thi bổ sung trong cùng lần đăng ký.

### Bước 5: xác nhận nhất quán với sức chứa

Giả sử sinh viên gửi đồng thời hai yêu cầu vào hai lớp khác nhau để học lại cùng OBL-071. Kiểm tra độc lập có thể cho cả hai qua vì lúc đầu chưa có đăng ký nào.

Khi xác nhận cần bảo đảm đồng thời:

1. Sinh viên chưa có đăng ký hoạt động xung đột cho nghĩa vụ theo quy định.
2. Lớp còn chỗ hoặc có một suất giữ hợp lệ thuộc yêu cầu này.
3. Điều kiện đăng ký vẫn đúng tại thời điểm xác nhận theo chính sách.
4. Một yêu cầu gửi lại không tạo thêm đăng ký hoặc giữ thêm suất.

Cơ chế kỹ thuật có thể dùng giao dịch, khóa hoặc kiểm soát tương tranh phù hợp. Yêu cầu nghiệp vụ là: **không vượt sức chứa, không xác nhận hai lần bị cấm và không mất suất do lỗi xử lý dở dang**.

Nếu dùng quy trình giữ chỗ nhiều bước, phải quy định thời hạn giữ, điều kiện hết hạn và cách trả lại suất khi thất bại.

### Bước 6: xử lý danh sách chờ như một ý định chưa hoàn tất

Một mục chờ có thể tham chiếu OBL-071 để biết sinh viên đang chờ hoàn thành nghĩa vụ nào. Tuy nhiên, mục chờ:

- Không phải bằng chứng đã học hoặc đã đạt.
- Không chiếm một suất xác nhận, trừ khi chính sách có giai đoạn giữ chỗ riêng.
- Không tự động trở thành một “lần học lại đã sử dụng”.
- Phải được kiểm tra lại trước khi chuyển thành đăng ký xác nhận.

Trong thời gian chờ, sinh viên có thể đã đăng ký lớp khác, được sửa điểm thành đạt hoặc phát sinh trùng lịch. Khi có suất cuối, việc chọn người và xác nhận phải theo thứ tự ưu tiên đã công bố, không theo thứ tự ngẫu nhiên của các yêu cầu đồng thời.

## 6. Sản phẩm mẫu: ba lần đăng ký, một nghĩa vụ

### 6.1. Bối cảnh và chính sách giả định

Cơ sở đào tạo Minh Trí áp dụng:

- Hồ sơ theo học SP-025 của sinh viên SV025, ngành CNTT, khóa K2025.
- Chương trình CT-CNTT-K2025-v2.
- Nghĩa vụ OBL-071 tương ứng REQ-DB: hoàn thành CS203, 3 tín chỉ.
- MAP-17 chấp nhận DB203 thay CS203 cho chính yêu cầu và khóa này.
- Chính sách POL-HV-MT-2026.1, được giả định có hiệu lực và áp dụng cho mọi sự kiện trong ví dụ.

Các điều khoản giả định liên quan:

1. Kết quả tổng kết chính thức từ 5,0/10 là đạt.
2. Chưa đạt được đăng ký học lại; đã đạt được đăng ký cải thiện khi còn đủ điều kiện.
3. Không xác nhận hai đăng ký cho cùng nghĩa vụ có thời gian học chồng lấn.
4. Điểm đại diện của nghĩa vụ là điểm cao nhất trong các kết quả tổng kết chính thức hợp lệ được chấp nhận. Nếu bằng điểm, chọn kết quả có ngày công bố muộn hơn.
5. Chỉ ghi nhận 3 tín chỉ tích lũy một lần khi có ít nhất một kết quả đạt.
6. Điểm đại diện này được dùng cho phần đóng góp của nghĩa vụ vào GPA theo chính sách giả định; các lần học cũ vẫn được lưu và hiển thị theo mẫu bảng điểm của cơ sở.
7. Phúc khảo đã phê duyệt thay thế phiên bản kết quả cũ của cùng lần đăng ký; phải tính lại quyết định chịu ảnh hưởng.

Đây chỉ là một cách chọn điểm. Cơ sở khác có thể dùng điểm lần cuối, giới hạn điểm cải thiện hoặc loại trừ một số kết quả. Không được biến ví dụ thành quy tắc mặc định của phần mềm.

### 6.2. Lịch sử đăng ký

| Lần đăng ký | Kỳ học | Học phần và lớp thực học | Loại lúc xác nhận | Kết quả chính thức ban đầu | Nghĩa vụ |
|---|---|---|---|---|---|
| REG-101 | HK1 2025–2026 | CS203, LHP-CS203-01 | Ban đầu | 3,0, chưa đạt | OBL-071 |
| REG-202 | HK2 2025–2026 | CS203, LHP-CS203-04 | Học lại | 6,4, đạt | OBL-071 |
| REG-303 | HK1 2026–2027 | DB203, LHP-DB203-02 | Cải thiện | 5,8, đạt | OBL-071, căn cứ MAP-17 |

Sau khi chỉ REG-101 có kết quả, nghĩa vụ chưa đạt và chưa có tín chỉ tích lũy.

Sau khi REG-202 có kết quả 6,4, nghĩa vụ đạt, điểm đại diện 6,4, tín chỉ tích lũy 3.

Khi REG-303 mới được xác nhận nhưng chưa có điểm, nghĩa vụ vẫn đạt từ REG-202. Không được đặt lại thành “chưa đạt” chỉ vì đang học cải thiện.

Sau khi REG-303 có kết quả 5,8, điểm đại diện vẫn là 6,4 theo điều khoản chọn điểm cao nhất. Tổng tín chỉ tích lũy của nghĩa vụ vẫn là 3, không phải 6 và càng không phải 9.

### 6.3. Phúc khảo làm thay đổi bằng chứng cũ

Sau khi cả ba kết quả đã có, một quyết định phúc khảo điều chỉnh REG-202 từ 6,4 xuống 4,6:

| Bằng chứng | Phiên bản được dùng sau phúc khảo | Có đạt không? |
|---|---|---|
| REG-101 | Kết quả 3,0 còn hiệu lực | Không |
| REG-202 | Phiên bản 2: 4,6; phiên bản 1: 6,4 đã bị thay thế | Không |
| REG-303 | Kết quả 5,8 còn hiệu lực | Có |

Kết luận mới:

- OBL-071 vẫn đạt nhờ REG-303.
- Điểm đại diện chuyển từ 6,4 sang 5,8.
- Tín chỉ tích lũy vẫn là 3.
- REG-202 vẫn là một lần đăng ký, không biến thành hai lần vì có hai phiên bản điểm.
- Quyết định tổng hợp cũ được giữ lại để giải thích báo cáo đã phát hành trước phúc khảo.

Một cách giải thích kết quả cần đủ cụ thể:

> OBL-071 đang dùng kết quả 5,8 của REG-303 theo POL-HV-MT-2026.1. Kết quả 6,4 trước đây của REG-202 không còn được dùng vì đã được thay thế bởi quyết định phúc khảo, kết quả mới là 4,6. DB203 được chấp nhận theo MAP-17.

### 6.4. Không nhầm ba phép tính

| Nội dung | Cách xử lý trong ví dụ |
|---|---|
| Số tín chỉ khối lượng học đã tham gia | Có thể thống kê theo các lần học thực tế, phải nêu rõ định nghĩa báo cáo |
| Tín chỉ tích lũy để đáp ứng OBL-071 | 3 tín chỉ, ghi nhận một lần |
| Học phí | Tính riêng theo từng lần đăng ký và biểu phí áp dụng, không tự xóa vì tín chỉ chỉ tích lũy một lần |

Chọn điểm cao nhất không có nghĩa là chỉ thu học phí lần có điểm cao nhất. Ngược lại, đã đóng học phí ba lần không có nghĩa được tích lũy chín tín chỉ cho cùng nghĩa vụ 3 tín chỉ.

### 6.5. Hồ sơ quyết định hoàn chỉnh sau phúc khảo

Sản phẩm đầu ra là hồ sơ nghiệp vụ sau khi xử lý chuỗi đăng ký, công bố kết quả và phúc khảo ở trên. Ký hiệu phiên bản 1/2 dưới đây chỉ áp dụng cho các kết quả của chính ví dụ, không phải số lần học.

| Thành phần hồ sơ DEC-071-04 | Giá trị được chốt |
|---|---|
| Chủ thể và phạm vi | Minh Trí; SV025; SP-025; khóa K2025; CT-CNTT-K2025-v2; REQ-DB; OBL-071 |
| Mốc chốt | Sau khi ghi nhận quyết định phúc khảo REG-202 ở phần 6.3; ba lần đăng ký đều đã có kết quả chính thức |
| Căn cứ | POL-HV-MT-2026.1, các điều khoản 1, 4, 5, 6, 7 ở phần 6.1; MAP-17 cho DB203 |
| Liên kết được chấp nhận | REG-101 → OBL-071, ban đầu; REG-202 → OBL-071, học lại; REG-303 → OBL-071, cải thiện, căn cứ MAP-17 |
| Bằng chứng hiện hành được xét | REG-101 phiên bản 1: 3,0; REG-202 phiên bản 2: 4,6; REG-303 phiên bản 1: 5,8 |
| Bằng chứng bị loại khỏi phép chọn hiện hành | REG-202 phiên bản 1: 6,4, lý do đã bị kết quả phúc khảo thay thế; vẫn giữ trong lịch sử |
| Kết luận nghĩa vụ | Đạt; chọn REG-303 phiên bản 1; điểm đại diện 5,8; ghi nhận 3 tín chỉ tích lũy |
| Quan hệ với quyết định trước | DEC-071-04 thay thế DEC-071-03 từng chọn 6,4; giữ DEC-071-03 để tra cứu báo cáo trước phúc khảo |
| Phạm vi ảnh hưởng cần rà soát | GPA, tiên quyết phụ thuộc REQ-DB và các hồ sơ xét hoàn thành đã dùng quyết định cũ; không tự hủy đăng ký hay văn bản đã phát hành |

Các điều kiện nghiệm thu cho đầu ra này:

| Mã | Given – When – Then |
|---|---|
| AC-01 | **Given** REG-101 có 3,0 và REG-202 có 6,4 chính thức, **When** xác nhận REG-303 để cải thiện, **Then** nghĩa vụ vẫn đạt từ REG-202, không phát sinh thêm tín chỉ chỉ vì có đăng ký mới. |
| AC-02 | **Given** cả ba kết quả ban đầu ở phần 6.2 còn hiệu lực, **When** tổng hợp OBL-071, **Then** chọn 6,4 từ REG-202, ghi nhận đúng 3 tín chỉ và giữ cả ba liên kết. |
| AC-03 | **Given** REG-202 có quyết định phúc khảo hợp lệ thay 6,4 bằng 4,6, **When** tính lại, **Then** chỉ xét phiên bản 2 của REG-202, chọn 5,8 từ REG-303 và tạo DEC-071-04 có dấu vết thay thế. |
| AC-04 | **Given** cùng sự kiện phúc khảo đã xử lý, **When** nhận lại chính sự kiện đó, **Then** không tạo thêm lần đăng ký, liên kết hữu hiệu hay cộng thêm 3 tín chỉ; phản hồi tham chiếu kết quả xử lý đã có. |

**Nhánh ngoại lệ độc lập:** Nếu MAP-17 chưa được phê duyệt cho CT-CNTT-K2025-v2, REG-303 vẫn là lần học DB203 thực tế nhưng chưa đủ căn cứ làm bằng chứng của OBL-071. Khi REG-202 bị điều chỉnh còn 4,6, tập bằng chứng được chấp nhận cho OBL-071 chỉ còn 3,0 và 4,6: chưa đạt, 0 tín chỉ, điểm đại diện 4,6 theo chính sách giả định. Đưa liên kết REG-303 vào diện chờ xác minh phạm vi, không tự công nhận hoặc sửa lịch sử để giữ trạng thái đạt. Nhánh này không thay kết luận chính ở bảng trên, nơi MAP-17 đã hợp lệ.

### 6.6. Vì sao chọn cách thiết kế này?

1. **Nghĩa vụ có định danh ổn định, lớp thực học không đổi:** DB203 được liên kết qua MAP-17 thay vì đổi CS203 trong lịch sử; vì vậy truy vết được cả chương trình phải hoàn thành và việc sinh viên thực sự đã học.
2. **Quyết định tổng hợp tách khỏi kết quả từng lần:** Phúc khảo thay phiên bản bằng chứng và tạo kết luận mới; không làm REG-202 trở thành hai lần học hoặc làm mất báo cáo đã phát hành.
3. **Tách tín chỉ, GPA và học phí:** Một nghĩa vụ được ghi nhận tín chỉ một lần, điểm đại diện chọn theo chính sách, còn phí vẫn theo từng đăng ký; tránh đồng nhất ba phép tính có mục đích khác nhau.
4. **Lưu cả căn cứ chấp nhận và căn cứ bị loại:** Hồ sơ giải thích được tại sao 6,4 không còn được chọn, đồng thời hỗ trợ rà soát tiên quyết và các quyết định phụ thuộc thay vì âm thầm sửa kết quả cuối.

## 7. Từ lịch sử liên kết đến quyết định sử dụng bằng chứng

Không nên chỉ lưu một cột `best_grade` trên hồ sơ sinh viên rồi bỏ qua nguồn gốc. Một quyết định tổng hợp nên chỉ ra:

- Nghĩa vụ và phiên bản yêu cầu đang xét.
- Thời điểm chốt dữ liệu.
- Tập bằng chứng được xem xét.
- Phiên bản kết quả nào có hiệu lực.
- Bằng chứng nào được chọn hoặc bị loại, kèm lý do.
- Chính sách chọn điểm và công nhận tín chỉ.
- Tín chỉ được ghi nhận, điểm đại diện và kết luận đạt.
- Quyết định trước đó bị thay thế, nếu có.

### 7.1. Tách các mục đích sử dụng

Một cơ sở đào tạo có thể quy định khác nhau cho:

1. Xác định nghĩa vụ đã hoàn thành hay chưa.
2. Chọn điểm đóng góp vào GPA.
3. Kiểm tra tiên quyết khi đăng ký học phần tiếp theo.
4. Hiển thị lịch sử trên bảng điểm.
5. Giới hạn số lần đăng ký hoặc tính mức học phí học lại.

Không mặc định một “điểm cuối” trả lời được cả năm mục đích. Trong ví dụ Minh Trí, chúng được định nghĩa đơn giản để theo dõi; hệ thống thực tế phải gắn từng kết luận với chính sách tương ứng.

### 7.2. Kiểm tra tiên quyết theo đúng mốc thời gian

Giả sử CT-CNTT-K2025-v2 yêu cầu phải đạt REQ-DB trước khi đăng ký SE301. Khi kiểm tra cho sinh viên, phải giải theo OBL-071 của chương trình này, không chỉ tìm một dòng điểm CS203 bất kỳ.

Nếu MAP-17 cho phép DB203 đáp ứng REQ-DB, kết quả DB203 có thể là bằng chứng tiên quyết theo phạm vi được phê duyệt. Điều này không đồng nghĩa DB203 tự động thỏa một tiên quyết ở chương trình khác.

Nếu phúc khảo làm thay đổi bằng chứng sau khi SE301 đã được xác nhận, cần:

- Giữ kết quả kiểm tra và căn cứ tại thời điểm xác nhận SE301.
- Tính lại điều kiện hiện tại để phát hiện ảnh hưởng.
- Áp dụng quy trình xử lý hậu kiểm nếu chính sách có yêu cầu.
- Không tự xóa đăng ký SE301 hoặc giả vờ quyết định ban đầu chưa từng xảy ra.

### 7.3. Báo cáo theo thời điểm

Hai báo cáo có thể khác nhau mà không báo cáo nào sai:

- Báo cáo “đã biết tại ngày chốt trước phúc khảo” dùng quyết định và phiên bản bằng chứng khi đó.
- Báo cáo “hiện hành sau phúc khảo” dùng kết quả điều chỉnh.

Phải nêu rõ báo cáo đang thể hiện trạng thái nào. Với bảng điểm hoặc quyết định xét tốt nghiệp đã phát hành, thay đổi kết quả có thể cần thủ tục điều chỉnh chính thức, không chỉ làm mới một màn hình.

## 8. Công nhận tín chỉ và thay đổi chương trình

### 8.1. Công nhận tín chỉ là một loại bằng chứng khác

Một quyết định công nhận kết quả từ nơi học trước có thể đáp ứng OBL-071 mà không tạo lớp học phần, lần đăng ký hay lần thi tại cơ sở đang quản lý.

Cần lưu quyết định công nhận, nguồn kết quả, học phần hoặc khối lượng được công nhận, phạm vi chương trình, số tín chỉ và cách xử lý điểm.

Ví dụ độc lập: REC-011 công nhận 3 tín chỉ cho OBL-088 theo POL-CN-MT-2026.2; quyết định ghi rõ “đạt, không đưa điểm vào GPA”. Khi đó:

- OBL-088 có thể được kết luận đạt theo quyết định.
- Không bịa một lần đăng ký nội bộ để chứa điểm.
- Không tự quy đổi thành 10 điểm hay một điểm chữ bất kỳ.
- Nếu sau đó sinh viên đăng ký học lại hoặc cải thiện, phải kiểm tra chính sách có cho phép không.
- Không cộng thêm 3 tín chỉ tích lũy khi cùng nghĩa vụ đã được đáp ứng.

Ví dụ REC-011 là một ca riêng, không cộng vào dữ liệu OBL-071 ở phần 6.

### 8.2. Chuyển phiên bản chương trình

Khi sinh viên chuyển sang chương trình mới:

1. Giữ nguyên nghĩa vụ và lịch sử thuộc chương trình cũ.
2. Xác định yêu cầu đích của chương trình mới.
3. Có quyết định chuyển đổi nói rõ kết quả nào được chuyển, công nhận bao nhiêu tín chỉ và còn thiếu gì.
4. Liên kết nghĩa vụ cũ và nghĩa vụ đích bằng quan hệ kế thừa hoặc chuyển đổi có căn cứ.
5. Chỉ xét tập nghĩa vụ còn hiệu lực của chương trình đích khi tính hoàn thành, tránh đếm cả nguồn lẫn đích như hai khoản tích lũy mới.

Không chuyển tất cả liên kết cũ bằng cách đổi hàng loạt `curriculum_version_id`. Cách đó làm mất khả năng giải thích sinh viên đã được xét theo chương trình nào tại thời điểm trước.

### 8.3. Một kết quả đáp ứng nhiều yêu cầu

Nếu cho phép dùng một kết quả cho hai yêu cầu, cần tách:

- Quyền sử dụng kết quả làm bằng chứng.
- Phân bổ số tín chỉ cho từng yêu cầu.
- Quy tắc chống tính trùng trong tổng tín chỉ của cùng chương trình.
- Quy tắc dùng chung giữa hai chương trình, nếu có.

Không giải quyết bằng cách sao chép bản ghi điểm thành nhiều lần học. Trong phạm vi ví dụ Minh Trí, một nghĩa vụ 3 tín chỉ chỉ được ghi nhận 3 tín chỉ tích lũy; mọi ngoại lệ dùng chung phải được quy định riêng.

## 9. Các tình huống biên và kết quả mong đợi

| Tình huống | Xử lý cần kiểm chứng |
|---|---|
| Đăng ký cải thiện rồi hủy trước hạn | Giữ lịch sử và liên kết, không dùng làm kết quả đạt mới; phí và cách đếm lần theo chính sách |
| Rút học có ghi nhận trên bảng điểm | Không xóa lần đăng ký; giá trị học vụ của trạng thái rút phải được định nghĩa rõ |
| Thi lại trong cùng lần đăng ký | Thêm lần thi, cập nhật kết quả theo quy trình; không tăng số lần đăng ký |
| Phúc khảo của lần học cũ làm thay đổi điểm được chọn | Tính lại quyết định, giữ cả phiên bản bị thay thế và lý do |
| Mã học phần mới nhưng chưa có quyết định tương đương | Không tự gắn thành bằng chứng hợp lệ của nghĩa vụ cũ |
| Đã đạt qua công nhận tín chỉ rồi muốn cải thiện | Kiểm tra chính sách cho trường hợp công nhận, không áp quy tắc học lại thông thường một cách máy móc |
| Hai yêu cầu tranh suất cuối cùng của một lớp | Chỉ một yêu cầu được xác nhận; yêu cầu còn lại vào chờ hoặc bị từ chối đúng quy định |
| Cùng sinh viên gửi hai lớp học lại chồng lịch | Không xác nhận cả hai khi chính sách cấm; kiểm tra cả trùng lịch và trùng nghĩa vụ |
| Sinh viên có điểm đạt trong lúc đang chờ lớp học lại | Đánh giá lại mục đích, điều kiện và lựa chọn của sinh viên trước khi chuyển chờ thành xác nhận |
| Chuyển khóa hoặc đổi chương trình | Dùng quyết định áp dụng chương trình, không suy từ năm hiện tại |
| Sửa liên kết nhầm sang nghĩa vụ khác | Vô hiệu hoặc thay thế liên kết sai có dấu vết; tính lại cả hai nghĩa vụ bị ảnh hưởng |
| Dữ liệu lịch sử chỉ có mã học phần và điểm | Đưa vào diện cần đối soát; không tự dựng lớp, kỳ hoặc số lần thi không có chứng cứ |

## 10. Bất biến nghiệp vụ để thiết kế và kiểm thử

Các bất biến sau áp dụng trong phạm vi mô hình và chính sách giả định đã nêu:

1. Mỗi lần đăng ký giữ nguyên ID và lớp thực học, dù kết quả được dùng cho nghĩa vụ nào.
2. Mọi bằng chứng được chấp nhận cho nghĩa vụ đều có căn cứ trong chương trình hoặc quyết định được phép áp dụng cho sinh viên.
3. Một cặp lần đăng ký và nghĩa vụ không bị tạo trùng liên kết hữu hiệu do gửi lại cùng yêu cầu.
4. Phiên bản kết quả đã bị thay thế không cạnh tranh như một kết quả độc lập trong phép chọn điểm hiện hành.
5. Một lần thi mới không tự tăng số lần đăng ký.
6. Danh sách chờ và điểm tạm tính không tự tạo tín chỉ tích lũy.
7. OBL-071 không vượt 3 tín chỉ tích lũy dù có nhiều lần đạt.
8. Đăng ký cải thiện chưa có điểm không tự làm mất trạng thái đạt có căn cứ trước đó.
9. Khi đổi điểm, đổi liên kết hoặc hủy quyết định công nhận, các kết luận phụ thuộc phải được đánh giá lại.
10. Mỗi quyết định có thể truy ngược tới bằng chứng và chính sách đã dùng.
11. Dữ liệu và quyết định lịch sử vẫn giải thích được sau khi chính sách hoặc chương trình đổi phiên bản.
12. Xác nhận đăng ký phải giữ đúng cả giới hạn sức chứa lẫn quy tắc không đăng ký trùng nghĩa vụ của cơ sở.

Những bất biến này nên được kiểm tra qua chuỗi sự kiện, không chỉ qua một ảnh chụp kết quả cuối. Ví dụ, kiểm thử phúc khảo phải kiểm tra cả điểm mới, bản kết quả cũ và quyết định tổng hợp bị thay thế.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gom mọi điểm theo `student_id + course_code` | Bỏ qua hồ sơ theo học và phiên bản chương trình; có thể gộp hai nghĩa vụ khác nhau hoặc bỏ sót học phần đổi mã | Xác định `student_program_id`, phiên bản chương trình và `requirement_id` trước; liên kết qua `obligation_id` cùng căn cứ tương đương. CS203 và DB203 chỉ cùng đáp ứng OBL-071 khi MAP-17 đúng phạm vi. |
| Đổi mã CS203 của lần học cũ thành DB203 để nối lịch sử | Nhầm tương đương với sửa dữ liệu thực học; bảng điểm không còn phản ánh lớp sinh viên đã học | Giữ mã và lớp từng REG; tạo liên kết REG-303 → OBL-071 theo MAP-17 thay vì sửa REG-101/REG-202. |
| Cộng tín chỉ của mọi lần đạt hoặc luôn chọn điểm của đăng ký mới nhất cho nghĩa vụ | Đồng nhất hoạt động học với thành quả tích lũy; có thể tính 6 tín chỉ cho nghĩa vụ 3 tín chỉ hoặc chọn 5,8 thay 6,4 trái chính sách | Tổng hợp tín chỉ tại nghĩa vụ; tách quy tắc chọn điểm. Với phần 6 trước phúc khảo: 3 tín chỉ, điểm đại diện 6,4, không phải 6 tín chỉ hay mặc định 5,8. |
| Phúc khảo tạo REG mới hoặc giữ cả điểm cũ và mới trong phép chọn cao nhất | Nhầm phiên bản kết quả với lần học; 6,4 đã bị thay thế vẫn có thể tiếp tục thắng 5,8 | Giữ REG-202, thay phiên bản kết quả hiệu lực; loại 6,4 khỏi phép chọn hiện hành, tạo quyết định chọn 5,8 và giữ lịch sử thay thế. |
| Coi mục chờ hoặc điểm tạm tính là bằng chứng hoàn thành | Nhầm ý định đăng ký và tiến độ đánh giá với quyết định học vụ chính thức; tiên quyết hoặc xét tốt nghiệp có thể được duyệt sớm | Tách mục chờ, REG đã xác nhận và kết quả chính thức. Chỉ nhận bằng chứng đủ điều kiện; ví dụ điểm tạm 8,0 không thay điểm chính thức 7,2 ở bài thực hành 2. |
| Hai lần kiểm tra độc lập đều xác nhận suất cuối hoặc hai lớp chồng thời gian cùng nghĩa vụ | Kiểm tra điều kiện trước xác nhận nhưng không giữ tính nhất quán tại điểm chốt; vượt sức chứa hoặc tạo hai đăng ký bị cấm | Chốt đồng thời suất lớp, xung đột lịch/nghĩa vụ và hiệu lực điều kiện; gửi lại cùng yêu cầu phải trả về đăng ký đã có, không giữ thêm suất. |
| Tự tạo một REG có điểm 10 để biểu diễn công nhận tín chỉ | Ép quyết định công nhận vào mô hình học nội bộ; bịa lần học và có thể làm sai GPA | Giữ quyết định REC riêng, số tín chỉ được công nhận và cách dùng điểm theo văn bản; REC-011 chỉ tạo bằng chứng đạt, không tạo REG hoặc điểm GPA. |

## Bài thực hành

Các bài là những ca độc lập. Chỉ dùng quy tắc giả định được chỉ định trong từng bài, không cộng dữ liệu giữa các bài hoặc cộng vào OBL-071.

### Bài 1 — Nhận diện đúng đơn vị lịch sử

Sinh viên SV101 thuộc Minh Trí, CT-CNTT-K2025-v2, có OBL-101 tương ứng REQ-DB, 3 tín chỉ; áp dụng POL-HV-MT-2026.1 ở phần 6. REG-X là đăng ký CS203 tại LHP-X ở HK1, đã hoàn tất với điểm chính thức 4,0. REG-X có EX-X-01 và EX-X-02; lần thứ hai là thi bổ sung trong chính đăng ký này. REG-Y là đăng ký CS203 tại LHP-Y ở HK2, đã xác nhận nhưng chưa có điểm và chưa có lần thi. WL-Z chỉ là mục chờ lớp HK3 cho cùng nghĩa vụ.

Yêu cầu đầu ra: lập bảng đếm lần đăng ký, lần thi, mục chờ và nghĩa vụ; chỉ ra liên kết nào cần có với OBL-101; kết luận trạng thái nghĩa vụ, điểm đại diện và tín chỉ hiện tại. Giải thích vì sao EX-X-02 không tạo thêm một lần học lại.

### Bài 2 — Tính lại sau phúc khảo

Dùng đúng chương trình, MAP-17 và POL-HV-MT-2026.1 ở phần 6. Xét một nghĩa vụ khác là OBL-090, cũng yêu cầu 3 tín chỉ REQ-DB, của một sinh viên khác trong cùng khóa. Dữ liệu độc lập, không cộng với OBL-071.

Các sự kiện diễn ra theo thứ tự:

1. REG-A hoàn tất CS203, điểm chính thức 4,0.
2. REG-B hoàn tất CS203, điểm chính thức 7,2.
3. REG-C học DB203 theo MAP-17 để cải thiện. Điểm 8,0 mới là điểm tạm tính, chưa có kết quả tổng kết chính thức.
4. Sinh viên còn một mục chờ WL-D ở một lớp khác cho cùng nghĩa vụ, chưa có suất.
5. Phúc khảo REG-B được phê duyệt, thay điểm 7,2 bằng 4,8.
6. REG-C sau đó có kết quả tổng kết chính thức 6,0.

Yêu cầu:

- Xác định số lần đăng ký trong dữ liệu, số mục chờ và số nghĩa vụ.
- Cho biết trạng thái đạt, điểm đại diện và tín chỉ tích lũy ngay sau sự kiện 3, 5 và 6.
- Nêu dữ liệu cần giữ lại khi xử lý sự kiện 5.
- Nếu WL-D được xét cấp chỗ trước sự kiện 6, có được tự động xác nhận chỉ vì REG-B không còn đạt hay không?

### Bài 3 — Suất cuối và mục chờ không còn đủ điều kiện

LHP-Q có sức chứa 40, đã có 39 đăng ký xác nhận. Sinh viên A và B đều thuộc chương trình và chính sách ở phần 6, mỗi người có một nghĩa vụ REQ-DB riêng đang chưa đạt; cả hai đủ điều kiện học lại, không có trùng lịch trước lúc xét. A được ưu tiên trước B theo thứ tự chờ đã công bố. Hai yêu cầu cấp chỗ đến đồng thời; yêu cầu A còn được gửi lại với cùng mã yêu cầu. Sau khi xử lý LHP-Q, mục chờ cũ WL-A-R của A tại LHP-R đến lượt. LHP-R có chỗ, nhưng thời gian học chồng với LHP-Q và chính sách cấm hai đăng ký hoạt động cùng nghĩa vụ trong khoảng đó.

Yêu cầu đầu ra: bảng quyết định cho A, B, bản gửi lại của A và WL-A-R; số suất xác nhận của LHP-Q sau xử lý; các điều kiện phải chốt cùng lúc để không xác nhận thừa. Với WL-A-R, dữ kiện không quy định phải hủy hay tiếp tục giữ chờ, vì vậy hãy nêu điều chắc chắn và phần cần quy tắc bổ sung.

### Bài 4 — Thiết kế hồ sơ chuyển đổi có công nhận tín chỉ

Ca giả định độc lập: SV404 tại Minh Trí chuyển từ hồ sơ chương trình SP-CU/CT-CU-v1 sang SP-MOI/CT-MOI-v2. OBL-CU là nghĩa vụ 3 tín chỉ trong chương trình cũ, từng được REG-OLD hoàn tất với 6,0. Chương trình mới có OBL-MOI yêu cầu 3 tín chỉ. Quyết định chuyển đổi TR-404 được phê duyệt cho đúng sinh viên và hai phiên bản này, cho phép dùng kết quả REG-OLD để đáp ứng toàn bộ OBL-MOI; quy định “đạt, công nhận 3 tín chỉ, không đưa điểm vào GPA chương trình mới”. Không có lần học nội bộ mới. Yêu cầu tiên quyết cho học phần NEXT ở chương trình mới chấp nhận OBL-MOI đã hoàn thành bằng công nhận tín chỉ. Chưa có điều khoản cho phép cải thiện phần được công nhận.

Yêu cầu đầu ra: thiết kế một bảng hồ sơ quyết định gồm phạm vi chương trình, nghĩa vụ nguồn/đích, bằng chứng, căn cứ chuyển đổi, tín chỉ, cách xử lý điểm và ảnh hưởng tiên quyết. Kết luận số đăng ký mới được tạo, số tín chỉ đóng góp từ ca này vào chương trình mới, cách xử lý yêu cầu cải thiện và việc giữ lịch sử chương trình cũ. Không áp điểm 6,0 vào GPA mới trái quyết định.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

| Đối tượng | Số lượng | Căn cứ |
|---|---|---|
| Lần đăng ký | 2 | REG-X và REG-Y; hai lần vào lớp khác nhau |
| Lần thi | 2 | EX-X-01 và EX-X-02 cùng thuộc REG-X; REG-Y chưa thi |
| Mục chờ | 1 | WL-Z chưa được xác nhận |
| Nghĩa vụ | 1 | Cùng OBL-101 trong đúng hồ sơ chương trình |

Cần liên kết REG-X và REG-Y với OBL-101, giữ lớp và kỳ thực học riêng. WL-Z chỉ tham chiếu nghĩa vụ như một ý định, không được nhập vào tập bằng chứng hoàn thành. Nghĩa vụ đang học nhưng chưa có bằng chứng đạt: điểm đại diện 4,0 từ REG-X, 0 tín chỉ tích lũy; REG-Y chưa có điểm nên không được chọn. EX-X-02 chỉ là thi bổ sung của REG-X theo dữ kiện, không có nghiệp vụ đăng ký lớp mới nên không tạo lần học lại thứ ba.

### Đáp án bài 2

Có **ba lần đăng ký**, một mục chờ và một nghĩa vụ. WL-D không phải lần đăng ký đã xác nhận và không phải lần thi.

| Mốc | Trạng thái nghĩa vụ | Điểm đại diện | Tín chỉ tích lũy | Lý do |
|---|---|---|---|---|
| Sau sự kiện 3 | Đạt | 7,2 từ REG-B | 3 | Điểm 8,0 của REG-C chưa chính thức |
| Sau sự kiện 5 | Chưa có bằng chứng đạt | 4,8 từ REG-B | 0 | 7,2 đã bị thay thế; REG-C chưa có kết quả chính thức |
| Sau sự kiện 6 | Đạt | 6,0 từ REG-C | 3 | DB203 được chấp nhận theo MAP-17 và đã có điểm chính thức đạt |

Sau sự kiện 5, sinh viên vẫn đang học REG-C; đó là trạng thái hoạt động, không phải bằng chứng đã đạt.

Cần giữ kết quả REG-B phiên bản cũ, phiên bản mới, quyết định phúc khảo, ngày hiệu lực, ngày ghi nhận và quyết định tổng hợp trước đó. Không xóa 7,2 khỏi lịch sử, nhưng không dùng nó trong phép tổng hợp hiện hành.

WL-D không được xác nhận chỉ vì nghĩa vụ lại chưa có bằng chứng đạt. Phải kiểm tra REG-C đang hoạt động, khoảng học có chồng lấn hay không, lịch học, sức chứa, thứ tự chờ và các điều kiện khác tại thời điểm cấp chỗ. Nếu WL-D chồng thời gian với REG-C, quy định không cho hai đăng ký hoạt động cùng nghĩa vụ sẽ ngăn xác nhận.

### Đáp án bài 3

| Đối tượng | Quyết định | Vì sao |
|---|---|---|
| A | Xác nhận đúng một đăng ký LHP-Q, liên kết với nghĩa vụ của A | Đủ điều kiện và có ưu tiên trước B khi xét suất cuối |
| B | Không xác nhận; tiếp tục chờ theo quy định | Suất cuối đã cấp cho A, không được nâng tổng xác nhận lên 41 |
| Bản gửi lại yêu cầu A | Trả kết quả đăng ký A đã có | Cùng yêu cầu không phải một ý định học khác, không tạo thêm đăng ký hoặc giữ thêm suất |
| WL-A-R | Không chuyển thành xác nhận ở thời điểm này | A đã có đăng ký LHP-Q chồng thời gian cho cùng nghĩa vụ; có chỗ không đủ để được xác nhận |

LHP-Q chốt ở **40/40**. Tại điểm xác nhận phải bảo đảm đúng thứ tự cấp chỗ, suất còn khả dụng hoặc giữ hợp lệ, không có đăng ký hoạt động xung đột của sinh viên, điều kiện học vụ còn hiệu lực và cùng yêu cầu chỉ được xử lý một lần. Quy tắc có thể giữ, tạm treo hoặc hủy WL-A-R phải được cơ sở xác định thêm; dữ kiện chỉ đủ để kết luận không được xác nhận hiện tại. Không suy diễn rằng mục chờ luôn bị xóa.

### Đáp án bài 4

| Trường hồ sơ quyết định | Nội dung đầu ra |
|---|---|
| Chủ thể và phạm vi | Minh Trí; SV404; nguồn SP-CU/CT-CU-v1; đích SP-MOI/CT-MOI-v2 |
| Quan hệ nghĩa vụ | OBL-CU → OBL-MOI theo chuyển đổi, không đổi định danh hay chương trình của nghĩa vụ nguồn |
| Bằng chứng | Kết quả REG-OLD 6,0 chính thức; truy được lần học ở chương trình cũ |
| Căn cứ chấp nhận | TR-404 đúng sinh viên, nguồn/đích và phạm vi công nhận toàn bộ 3 tín chỉ |
| Kết luận đích | OBL-MOI đạt; 3 tín chỉ được công nhận; không đưa điểm 6,0 vào GPA chương trình mới |
| Tiên quyết NEXT | Đáp ứng phần yêu cầu OBL-MOI nhờ quy tắc chấp nhận công nhận tín chỉ; vẫn kiểm tra các điều kiện đăng ký NEXT khác nếu có |
| Dấu vết | Giữ lịch sử OBL-CU và REG-OLD, lưu quyết định chuyển đổi và quyết định hoàn thành đích để giải thích từng chương trình |

Không tạo đăng ký nội bộ mới: có **0 REG mới**. Chương trình mới nhận **3 tín chỉ** từ ca này, không cộng thêm 3 tín chỉ nguồn thành 6. Điểm GPA đích là “không áp dụng theo TR-404”, không phải 0 điểm và không phải 6,0. Yêu cầu cải thiện chưa đủ căn cứ để xác nhận vì chưa có điều khoản cho phép; cần tra chính sách có thẩm quyền, không bịa đăng ký hoặc tự cho phép. Lịch sử chương trình cũ được giữ để chứng minh nguồn gốc nhưng không trở thành một khoản tích lũy thứ hai của chương trình đích.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đổi mã học phần không nhất thiết làm phát sinh nghĩa vụ mới, nhưng trùng mã học phần cũng chưa đủ để kết luận là cùng nghĩa vụ?
2. “Đã đạt” và “đang cải thiện” có thể cùng đúng với một nghĩa vụ không? Chúng phản ánh hai điều gì khác nhau?
3. Tại sao số thứ tự “lần học thứ hai” không nên thay cho ID ổn định của lần đăng ký?
4. Một kết quả được chọn làm bằng chứng hoàn thành có bắt buộc đồng thời được dùng cho GPA và hiển thị duy nhất trên bảng điểm không?
5. Vì sao hai báo cáo trước và sau phúc khảo có thể khác nhau mà đều giải thích được? Cần ghi rõ những mốc nào?
6. Khi sửa một liên kết nhầm từ nghĩa vụ A sang nghĩa vụ B, vì sao phải rà soát cả hai nghĩa vụ thay vì chỉ thêm bằng chứng cho B?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Nghĩa vụ gắn với yêu cầu của một hồ sơ chương trình, không gắn riêng mã học phần. Quyết định thay thế có thể cho mã mới đáp ứng yêu cầu cũ; ngược lại, cùng mã trong hai chương trình vẫn có hai nghĩa vụ và quy tắc phân bổ riêng.
2. Có. “Đã đạt” mô tả bằng chứng hoàn thành hiện có; “đang cải thiện” mô tả hoạt động của một đăng ký mới. Chưa có điểm cải thiện không xóa bằng chứng đạt còn hiệu lực.
3. Cách đếm có thể thay đổi theo quy tắc tính hủy, rút hoặc giới hạn học lại. ID phải ổn định để truy vết lớp, kỳ, lần thi, kết quả và học phí ngay cả khi nhãn thứ tự được tính lại.
4. Không. Hoàn thành nghĩa vụ, tính GPA và hiển thị bảng điểm có mục đích và chính sách riêng. Quyết định công nhận có thể tạo tín chỉ đạt nhưng không có điểm GPA; bảng điểm có thể giữ nhiều lần học.
5. Một báo cáo phản ánh bằng chứng đã biết ở mốc chốt cũ, báo cáo kia phản ánh điều chỉnh mới. Cần chỉ rõ mốc chốt dữ liệu, phiên bản kết quả và chính sách được dùng; lưu cả ngày hiệu lực nghiệp vụ lẫn ngày ghi nhận để phân biệt điều đã có hiệu lực với điều hệ thống biết khi phát hành.
6. A có thể mất căn cứ đạt hoặc giảm tín chỉ/điểm đại diện, còn B có thể nhận bằng chứng mới. Phải vô hiệu hoặc thay thế liên kết sai có dấu vết và tính lại các kết luận phụ thuộc của cả hai, tránh A tiếp tục giữ thành quả không còn căn cứ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nghĩa vụ xác định được hồ sơ theo học, khóa, cơ sở và phiên bản chương trình đang áp dụng; không chỉ dùng mã học phần.
- [ ] Mỗi liên kết truy được lần đăng ký, lớp và kỳ thực học cùng căn cứ chấp nhận; học phần đổi mã không bị ghi đè trong lịch sử.
- [ ] Phạm vi và hiệu lực của tương đương/thay thế đúng yêu cầu, chương trình và sinh viên được áp dụng.
- [ ] Mục chờ, đăng ký xác nhận, lần thi và phiên bản kết quả được đếm riêng; thi bổ sung không tự tạo REG mới.
- [ ] Chỉ phiên bản kết quả chính thức còn hiệu lực và đủ điều kiện mới vào phép tổng hợp; điểm tạm hoặc đã bị thay thế không được chọn.
- [ ] Nhiều lần đạt không làm tín chỉ của OBL-071 vượt 3; học phí và điểm GPA được xử lý theo quy tắc riêng đã nêu.
- [ ] Đăng ký cải thiện chưa có điểm không làm mất trạng thái đạt từ bằng chứng cũ còn hiệu lực.
- [ ] Ca tranh suất cuối không vượt sức chứa; gửi lại cùng yêu cầu không tạo thêm REG, liên kết hoặc giữ chỗ.
- [ ] Khi chuyển chờ thành xác nhận đã kiểm tra lại trùng lịch, trùng nghĩa vụ, tiên quyết và điều kiện học vụ tại điểm chốt.
- [ ] Phúc khảo/sửa liên kết tạo dấu vết thay thế và rà soát các quyết định bị ảnh hưởng; tái dựng được báo cáo tại mốc chốt cũ.
- [ ] Công nhận tín chỉ hoặc chuyển chương trình không sinh lần học giả; tổng chương trình đích không cộng trùng tín chỉ nguồn và đích.
- [ ] Mọi quyết định cuối cùng truy được tập bằng chứng đã xét, lý do chọn/loại và phiên bản chính sách; không tự suy diễn quy tắc khi còn thiếu căn cứ.

## 12. Kết luận

Điểm nối ổn định của các lần học không phải mã lớp hay kỳ học, mà là nghĩa vụ được xác lập từ chương trình áp dụng cho sinh viên. Các lần đăng ký, lần thi và phiên bản kết quả phải được giữ độc lập để bảo toàn lịch sử thực học.

Từ lịch sử đó, cơ sở đào tạo mới áp dụng đúng phiên bản chính sách để quyết định bằng chứng nào được dùng, tín chỉ nào được công nhận và điểm nào đại diện. Liên kết tốt giúp xử lý học lại, cải thiện, phúc khảo và chuyển đổi chương trình mà không mất dấu vết hoặc tính trùng thành quả học tập.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm và quy chế khi phân tích nghiệp vụ. Chúng không xác nhận các mã, mức điểm hay cách chọn điểm giả định của Minh Trí; khi triển khai cần kiểm tra văn bản còn áp dụng và quy chế riêng của cơ sở.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học.** Tra cứu quy định về đăng ký học tập, đánh giá kết quả học phần, học lại/cải thiện và công nhận kết quả học tập; đối chiếu quy chế cơ sở cho đúng khóa áp dụng. Cổng chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **European Commission — ECTS Users’ Guide (2015).** Tra cứu phần tích lũy và chuyển đổi tín chỉ, công nhận kết quả học tập và hồ sơ kết quả; dùng để phân biệt khối lượng học đã tham gia với tín chỉ được chấp nhận cho chương trình, không coi là quy tắc chọn điểm của Việt Nam. Cổng chính thức: [European Education Area](https://education.ec.europa.eu/).
3. **1EdTech Consortium — Edu-API Specification.** Tra cứu mô hình dữ liệu giáo dục đại học về người học, danh mục học phần, lần tổ chức giảng dạy và ghi danh để đối chiếu ranh giới đối tượng; chuẩn trao đổi dữ liệu không thay thế quy chế về số lần học hay cách tính điểm. Cổng tiêu chuẩn chính thức: [1EdTech](https://www.1edtech.org/).
