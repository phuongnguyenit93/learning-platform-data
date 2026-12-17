# Thiết kế giám sát của con người theo mức độ ảnh hưởng của ứng dụng

> **Chương:** Trách nhiệm nghiên cứu  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao mức giám sát của con người phải tương xứng với hậu quả mà ứng dụng AI có thể gây ra.
2. Phân biệt human-in-the-loop, human-on-the-loop và human-over-the-loop.
3. Đánh giá mức ảnh hưởng theo mức độ nghiêm trọng, khả năng đảo ngược, nhóm bị tác động, quy mô, tính bất định và khả năng phát hiện lỗi.
4. Chọn mức tự động hóa từ giám sát định kỳ đến phê duyệt trước hành động hoặc AI chỉ đóng vai trò tư vấn.
5. Thiết kế quyền hạn, trách nhiệm, năng lực và giao diện cho người giám sát.
6. Xây dựng điều kiện chuyển cấp, từ chối tự động hóa, override, appeal và dừng hệ thống.
7. Giảm automation bias, anchoring, fatigue và việc con người chỉ phê duyệt hình thức.
8. Thiết kế nhật ký kiểm toán, chỉ số chất lượng và quy trình xử lý sự cố.
9. Áp dụng giám sát theo đặc thù ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
10. Đánh giá hệ thống bằng cả chất lượng mô hình, chất lượng quyết định của con người và hậu quả thực tế.

## 1. Vì sao cần giám sát của con người?

Mạng nơ-ron có thể phân loại ảnh, nhận dạng tiếng nói, tạo văn bản, dự báo chuỗi thời gian hoặc phân tích quan hệ trong đồ thị. Kết quả mô hình có thể hỗ trợ con người ra quyết định, tự động kích hoạt một hành động hoặc trở thành một phần của quy trình dịch vụ.

Sai số mô hình không phải lúc nào cũng có hậu quả như nhau. Một gợi ý phân loại ảnh trong thư viện cá nhân có thể dễ dàng sửa. Một dự báo sai dùng để điều phối nguồn lực có thể gây thiệt hại đáng kể. Một kết quả tự động tác động đến quyền lợi, cơ hội hoặc an toàn của con người cần cơ chế kiểm soát chặt chẽ hơn.

**Human oversight** là thiết kế để con người có khả năng hiểu, giám sát, can thiệp và chịu trách nhiệm phù hợp đối với cách hệ thống AI được sử dụng. Nó bao gồm quy trình, quyền hạn, thông tin, năng lực, công cụ và bằng chứng vận hành.

Giám sát hiệu quả cần trả lời:
- Ai có quyền xem xét kết quả AI?
- Người đó có đủ thông tin và thời gian để đánh giá không?
- Người đó có thể sửa, từ chối, trì hoãn hoặc dừng hành động không?
- Khi nào phải chuyển cấp cho chuyên gia hoặc người có thẩm quyền cao hơn?
- Hệ thống ghi lại bằng chứng nào để giải thích quyết định?
- Nếu con người và AI bất đồng, quy trình xử lý ra sao?
- Ai theo dõi lỗi, khiếu nại và tác động sau triển khai?

### 1.1. Giám sát không phải là một nút “Approve”

Một quy trình yêu cầu nhân viên nhấn nút đồng ý cho mọi dự đoán không tạo ra giám sát có ý nghĩa. Nếu người duyệt:
- Không thấy dữ liệu đầu vào hoặc ngữ cảnh cần thiết.
- Không hiểu giới hạn mô hình.
- Không có thời gian kiểm tra.
- Không có quyền override.
- Bị đánh giá hiệu suất theo số lượng phê duyệt.
- Không thể chuyển trường hợp khó cho chuyên gia.

thì con người chỉ đang hợp thức hóa output của máy.

Giám sát cần tạo ra khả năng can thiệp thực chất và được kiểm chứng. Việc có người đứng tên trong quy trình không tự động làm hệ thống an toàn hoặc có trách nhiệm.

### 1.2. Giám sát là một phần của thiết kế hệ thống

Không nên đợi đến khi mô hình đã hoàn tất mới thêm bước duyệt thủ công. Quyết định về giám sát ảnh hưởng đến:
- Loại output mà model phải cung cấp.
- Calibration và uncertainty estimation.
- Logging và data retention.
- Queue capacity và thời gian phản hồi.
- Giao diện cho reviewer.
- Quy trình escalation và appeal.
- Cách đo hiệu quả và chi phí triển khai.

Thiết kế giám sát cần bắt đầu từ giai đoạn xác định use case và tiếp tục trong toàn bộ vòng đời hệ thống.

## 2. Xác định mức ảnh hưởng của ứng dụng

Mức giám sát nên dựa trên hậu quả có thể xảy ra khi hệ thống sai, thiếu dữ liệu, bị lạm dụng hoặc vận hành ngoài điều kiện dự kiến.

Không thể chỉ dựa vào tên mô hình hay độ chính xác trung bình. Cùng một mô hình phân loại có thể được dùng cho mục đích ít ảnh hưởng hoặc mục đích tác động trực tiếp đến con người.

### 2.1. Các chiều đánh giá

| Chiều đánh giá | Câu hỏi cần đặt ra | Dấu hiệu cần tăng giám sát |
|---|---|---|
| Mức độ nghiêm trọng | Sai output có thể gây hậu quả gì? | Tổn hại sức khỏe, an toàn, quyền lợi hoặc tài sản |
| Khả năng đảo ngược | Có thể sửa hậu quả sau đó không? | Hành động khó đảo ngược hoặc không thể khôi phục |
| Quyền và cơ hội | Output có ảnh hưởng đến cơ hội của một người không? | Từ chối, hạn chế, xếp hạng hoặc phân bổ quyền lợi |
| Nhóm bị ảnh hưởng | Ai chịu tác động và họ có dễ tự bảo vệ không? | Trẻ em, người dễ bị tổn thương hoặc người ít khả năng khiếu nại |
| Quy mô | Bao nhiêu người hoặc quyết định bị ảnh hưởng? | Tự động hóa trên lượng lớn hồ sơ hoặc giao dịch |
| Tính bất định | Input có thiếu, nhiễu hoặc ngoài phân phối không? | Confidence thấp, OOD, xung đột tín hiệu |
| Khả năng phát hiện lỗi | Người dùng có nhận ra sai sót kịp thời không? | Lỗi khó quan sát hoặc chỉ xuất hiện sau thời gian dài |
| Tốc độ hành động | Có thời gian để xem xét trước khi hành động không? | Hành động tức thời, không có cơ hội dừng |
| Phụ thuộc vào AI | Người vận hành có xu hướng coi output là mặc định đúng không? | AI thay thế gần như toàn bộ đánh giá độc lập |

### 2.2. Không lấy trung bình để che khuất hậu quả nghiêm trọng

Một ứng dụng có thể có quy mô nhỏ nhưng mỗi sai sót gây hậu quả rất lớn. Một ứng dụng khác có tác động thấp trên mỗi trường hợp nhưng xử lý hàng triệu trường hợp, khiến tổng tác động đáng kể.

Vì vậy, đánh giá không nên chỉ cộng điểm rồi lấy trung bình. Một chiều có hậu quả nghiêm trọng hoặc khó đảo ngược có thể đủ để yêu cầu mức giám sát cao, dù các chiều khác có điểm thấp.

Nên ghi rõ:
- Các chiều đã đánh giá.
- Bằng chứng hỗ trợ.
- Giả định và điều chưa biết.
- Trường hợp xấu nhất có thể xảy ra.
- Người có thẩm quyền phê duyệt phân loại ảnh hưởng.
- Điều kiện phải đánh giá lại.

### 2.3. Phân biệt mức ảnh hưởng và độ tin cậy mô hình

Hai khái niệm này không thay thế nhau:
- **Mức ảnh hưởng** mô tả hậu quả nếu hệ thống được dùng sai hoặc dự đoán sai.
- **Độ tin cậy mô hình** mô tả mức chắc chắn hoặc độ phù hợp của output trong điều kiện cụ thể.

Một mô hình có confidence cao vẫn có thể sai. Một ứng dụng có mức ảnh hưởng cao vẫn cần giám sát chặt ngay cả khi metric trung bình rất tốt. Confidence thấp là một trigger hữu ích, nhưng confidence cao không phải giấy phép tự động hóa mọi hành động.

## 3. Thang mức giám sát theo ảnh hưởng

Có thể thiết kế một thang vận hành gồm năm mức. Đây là khung tham khảo để nhóm dự án xây policy; không phải phân loại pháp lý phổ quát. Tên mức và tiêu chí cụ thể cần được điều chỉnh theo lĩnh vực, hậu quả và năng lực tổ chức.

| Mức | Vai trò của AI | Vai trò của con người | Ví dụ dạng sử dụng |
|---|---|---|---|
| L0 — Tự động có giám sát định kỳ | Thực hiện tác vụ ít ảnh hưởng, dễ đảo ngược | Theo dõi metrics, lấy mẫu và xử lý lỗi | Gắn tag nội dung cá nhân |
| L1 — Tự động, duyệt theo lấy mẫu/ngoại lệ | Xử lý trường hợp thông thường | Kiểm tra mẫu đại diện và mọi trigger rủi ro | Phân loại tài liệu nội bộ |
| L2 — Hỗ trợ quyết định, duyệt ngoại lệ | Đưa gợi ý và bằng chứng | Xem xét trường hợp bất định hoặc có tác động vừa | Ưu tiên ticket hỗ trợ |
| L3 — Phê duyệt trước hành động | Đề xuất hành động nhưng chưa tự thực hiện | Người có thẩm quyền kiểm tra và quyết định | Hành động ảnh hưởng đáng kể đến quyền lợi |
| L4 — Con người dẫn dắt quyết định | Cung cấp phân tích/tham khảo | Con người tự đánh giá và chịu trách nhiệm quyết định | Tình huống có hậu quả nghiêm trọng hoặc khó đảo ngược |

### 3.1. L0 — Tự động có giám sát định kỳ

Chỉ phù hợp khi:
- Hậu quả sai sót thấp.
- Kết quả dễ sửa hoặc hoàn tác.
- Người dùng có thể nhận ra lỗi.
- Có log và cơ chế khôi phục.
- Có người chịu trách nhiệm theo dõi chất lượng.

Dù không cần duyệt từng output, vẫn cần lấy mẫu định kỳ, theo dõi drift và xử lý khi điều kiện sử dụng thay đổi.

### 3.2. L1 — Tự động với kiểm tra mẫu và ngoại lệ

Hệ thống xử lý trường hợp thông thường nhưng chuyển các trường hợp bất thường cho người xem xét.

Cần xác định:
- Tỷ lệ lấy mẫu theo rủi ro.
- Các nhóm dữ liệu phải lấy mẫu nhiều hơn.
- Trigger để đưa trường hợp vào review queue.
- Quy tắc tăng tỷ lệ kiểm tra khi phát hiện lỗi.
- Cách dừng tự động hóa khi chất lượng giảm.

Lấy mẫu ngẫu nhiên giúp phát hiện lỗi mà trigger hiện tại không nhận ra. Chỉ review các trường hợp model tự đánh dấu bất thường sẽ bỏ sót những lỗi confidence cao.

### 3.3. L2 — Hỗ trợ quyết định

AI đưa ra gợi ý, tóm tắt hoặc xếp thứ tự. Con người xem bằng chứng, cân nhắc ngữ cảnh và có thể chọn phương án khác.

Giao diện nên thể hiện:
- Output và confidence đã được calibration nếu có.
- Input hoặc vùng bằng chứng liên quan.
- Giới hạn đã biết.
- Các lựa chọn thay thế.
- Trạng thái dữ liệu thiếu hoặc OOD.
- Cách yêu cầu thêm thông tin hoặc chuyển cấp.

Người dùng không nên bị buộc phải chọn một trong các gợi ý AI nếu không có đủ bằng chứng.

### 3.4. L3 — Phê duyệt trước hành động

AI có thể chuẩn bị đề xuất, nhưng hành động ảnh hưởng đáng kể chỉ diễn ra sau khi người có thẩm quyền phê duyệt.

Ví dụ về hành động có thể cần kiểm soát:
- Từ chối hoặc hạn chế một quyền lợi.
- Kích hoạt một can thiệp có tác động lớn.
- Đưa ra quyết định nhân sự hoặc tài chính quan trọng.
- Thực hiện một thay đổi khó đảo ngược trong hệ thống vận hành.

Reviewer cần thấy nội dung đề xuất, bằng chứng, giới hạn, hậu quả và phương án thay thế. Nút approve phải đại diện cho một quyết định có suy xét, không phải bước xác nhận hình thức.

### 3.5. L4 — Con người dẫn dắt quyết định

Ở mức này, AI chỉ cung cấp thông tin hỗ trợ. Con người tự xem xét hồ sơ, áp dụng chuyên môn và chịu trách nhiệm quyết định.

Có thể chọn mức này khi:
- Hậu quả sai sót rất nghiêm trọng.
- Hành động khó hoặc không thể đảo ngược.
- Model không thể cung cấp bằng chứng đủ để kiểm tra.
- Input nằm ngoài phạm vi đã xác thực.
- Không có quy trình khiếu nại hoặc sửa sai đáng tin cậy.
- Tổ chức chưa có năng lực giám sát phù hợp.

Một số tác vụ có thể không phù hợp để tự động hóa trong điều kiện hiện tại. Có thể giới hạn AI ở việc tìm kiếm, tóm tắt hoặc trình bày dữ liệu.

## 4. Chọn mức giám sát bằng quy trình có bằng chứng

Không nên chọn mức giám sát theo cảm tính hoặc theo mức độ phức tạp của kiến trúc. Một mạng nơ-ron nhỏ vẫn có thể được dùng trong quyết định ảnh hưởng lớn; một mô hình lớn có thể chỉ hỗ trợ tác vụ ít ảnh hưởng.

Quy trình đề xuất:

1. Xác định mục đích sử dụng và hành động downstream.
2. Liệt kê người và nhóm có thể bị ảnh hưởng.
3. Mô tả các lỗi có thể xảy ra và hậu quả của từng lỗi.
4. Đánh giá khả năng đảo ngược, phát hiện và sửa sai.
5. Xem xét độ bất định, OOD và giới hạn dữ liệu.
6. Chọn mức giám sát ban đầu theo chiều rủi ro cao nhất.
7. Xác định người chịu trách nhiệm và quyền can thiệp.
8. Định nghĩa trigger review, escalation, fallback và shutdown.
9. Thử nghiệm với reviewer thật trong điều kiện tải thực tế.
10. Phê duyệt trước triển khai và đặt lịch đánh giá lại.

### 4.1. Bản ghi phân loại ảnh hưởng

Một hồ sơ có thể chứa:

| Trường | Nội dung cần ghi |
|---|---|
| Use case | Mục đích cụ thể của model |
| Decision/action | Hành động downstream được hỗ trợ |
| Affected parties | Người hoặc nhóm bị ảnh hưởng |
| Severity | Hậu quả nếu output sai |
| Reversibility | Cách và thời gian sửa sai |
| Scale | Số lượng quyết định/đối tượng |
| Uncertainty | OOD, missing data, calibration |
| Detectability | Ai có thể nhận ra lỗi và khi nào |
| Oversight level | L0–L4 và lý do |
| Owner | Người chịu trách nhiệm |
| Review date | Thời điểm đánh giá lại |

### 4.2. Đánh giá lại khi phạm vi thay đổi

Một ứng dụng ban đầu có thể ít ảnh hưởng, nhưng mức ảnh hưởng tăng khi:
- Model được dùng cho mục đích mới.
- Output được nối vào hành động tự động.
- Số người bị tác động tăng mạnh.
- Input source thay đổi.
- Model được cập nhật hoặc chuyển thiết bị.
- Có nhóm người dùng mới.
- Tổ chức bỏ bước kiểm tra thủ công trước đây.

Không được mặc định phân loại cũ còn đúng sau khi use case thay đổi.

## 5. Human-in-the-loop, human-on-the-loop và human-over-the-loop

Ba thuật ngữ mô tả vị trí của con người trong vòng điều khiển. Chúng có thể được triển khai khác nhau tùy hệ thống; không nên chỉ dựa vào tên gọi để kết luận mức giám sát đủ hay chưa.

### 5.1. Human-in-the-loop (HITL)

Con người tham gia trực tiếp vào luồng xử lý trước khi hệ thống hoàn tất một hành động hoặc quyết định.

Ví dụ:
- Reviewer duyệt kết quả phân loại trước khi ghi vào hồ sơ chính thức.
- Chuyên gia xác nhận vùng tổn thương do model đánh dấu.
- Nhân viên xác nhận transcript quan trọng trước khi gửi.

HITL phù hợp khi cần đánh giá từng trường hợp hoặc từng hành động. Hạn chế là chi phí và độ trễ tăng theo số lượng trường hợp.

### 5.2. Human-on-the-loop (HOTL)

AI xử lý tự động trong phạm vi cho phép; con người giám sát hoạt động và can thiệp khi có bất thường.

Ví dụ:
- Theo dõi dashboard chất lượng và cảnh báo drift.
- Kiểm tra các trường hợp confidence thấp.
- Dừng một pipeline khi error rate vượt ngưỡng.

HOTL đòi hỏi hệ thống quan sát tốt và trigger đáng tin cậy. Nếu người giám sát không nhận được cảnh báo kịp thời hoặc không có quyền dừng, cơ chế này chỉ tồn tại trên giấy.

### 5.3. Human-over-the-loop

Con người đặt policy, giới hạn, quyền hạn và cơ chế giám sát cho toàn hệ thống; đánh giá theo thời gian và có quyền thay đổi phạm vi tự động hóa.

Vai trò gồm:
- Phê duyệt mục đích sử dụng.
- Xác định hành động bị cấm hoặc cần phê duyệt.
- Đặt giới hạn vận hành.
- Xem xét audit và incident reports.
- Yêu cầu đánh giá lại hoặc dừng triển khai.

Đây là lớp quản trị hệ thống, không thay thế review từng trường hợp khi use case cần HITL.

### 5.4. Có thể kết hợp nhiều lớp

Một ứng dụng có thể dùng:
- HITL cho trường hợp ảnh hưởng cao.
- HOTL để theo dõi toàn bộ traffic.
- Human-over-the-loop để phê duyệt policy, model release và thay đổi phạm vi.

Thiết kế tốt thường kết hợp các lớp thay vì chọn duy nhất một thuật ngữ.

## 6. Quyền hạn và trách nhiệm của người giám sát

Giám sát chỉ có ý nghĩa khi quyền hạn được xác định trước.

### 6.1. Quyền tối thiểu

Tùy mức ảnh hưởng, reviewer có thể cần quyền:
- Xem input và ngữ cảnh được phép.
- Yêu cầu thêm dữ liệu.
- Chấp nhận hoặc từ chối gợi ý.
- Sửa output.
- Đánh dấu không đủ thông tin.
- Chuyển cấp cho chuyên gia.
- Tạm dừng hành động tự động.
- Báo lỗi hoặc sự cố.
- Yêu cầu xem xét lại quyết định.

Không phải reviewer nào cũng cần quyền quản trị hệ thống. Nhưng phải có một vai trò được chỉ định có thể dừng hoặc giới hạn hệ thống khi xuất hiện rủi ro.

### 6.2. Phân định trách nhiệm

| Vai trò | Trách nhiệm chính |
|---|---|
| Model owner | Hiệu năng, giới hạn và version của mô hình |
| Product/process owner | Mục đích sử dụng và tác động quy trình |
| Reviewer/operator | Đánh giá trường hợp theo hướng dẫn |
| Domain expert | Xử lý trường hợp khó hoặc cần chuyên môn |
| Safety/risk owner | Theo dõi rủi ro và điều phối sự cố |
| System operator | Hạ tầng, logging, rollback và shutdown |
| Governance approver | Phê duyệt phạm vi và mức tự động hóa |

Một người có thể giữ nhiều vai trò trong tổ chức nhỏ, nhưng trách nhiệm và quyền quyết định vẫn cần được ghi rõ.

### 6.3. Người review phải đủ năng lực

Năng lực không chỉ là biết dùng giao diện. Reviewer cần hiểu:
- Model được thiết kế cho mục đích nào.
- Những loại input nào không được hỗ trợ.
- False positive và false negative có hậu quả gì.
- Confidence score có ý nghĩa và giới hạn ra sao.
- Dấu hiệu OOD, missing data và output không hợp lý.
- Khi nào cần từ chối quyết định hoặc chuyển cấp.
- Cách ghi lý do và bằng chứng.

Cần đào tạo ban đầu, kiểm tra năng lực, cập nhật khi model thay đổi và có cơ chế hỗ trợ khi reviewer không chắc chắn.

## 7. Làm cho việc review có ý nghĩa

### 7.1. Cung cấp đủ bằng chứng

Reviewer nên được xem:
- Input gốc hoặc bản hiển thị phù hợp.
- Output model và các phần liên quan.
- Context cần thiết.
- Model version.
- Confidence/uncertainty đã được diễn giải đúng.
- Data quality flags.
- Giới hạn và failure modes.
- Hành động sẽ xảy ra nếu approve.

Không nên chỉ hiển thị một score hoặc nhãn mà không cho biết nó dựa trên dữ liệu nào.

### 7.2. Tách đề xuất khỏi quyết định

Giao diện cần phân biệt:
- Model prediction.
- Human assessment.
- Final action.
- Người có quyền xác nhận.

Nếu model prediction tự động điền vào final decision và reviewer chỉ cần nhấn tiếp tục, anchoring và automation bias có thể tăng.

### 7.3. Cho phép “không đủ thông tin”

Reviewer phải có lựa chọn:
- Không thể kết luận.
- Input không đạt chất lượng.
- Cần thêm bằng chứng.
- Cần ý kiến chuyên gia.
- Model không phù hợp với trường hợp này.

Ép reviewer chọn một nhãn khi bằng chứng không đủ tạo ra dữ liệu nhãn giả và quyết định thiếu căn cứ.

### 7.4. Thời gian review hợp lý

Review cần thời gian tương xứng với độ phức tạp và hậu quả. Nếu mỗi trường hợp được phân bổ vài giây trong khi cần đọc nhiều tài liệu, việc kiểm tra sẽ trở thành hình thức.

Đo thời gian review cùng độ chính xác, tỷ lệ override và kết quả audit. Không dùng số lượng case đã duyệt làm thước đo năng suất duy nhất.

## 8. Trigger để chuyển từ tự động sang review

Không phải mọi output đều cần review thủ công. Có thể dùng các trigger để đưa trường hợp rủi ro vào queue, nhưng trigger cần được kiểm chứng.

### 8.1. Trigger dựa trên model

- Confidence thấp hoặc calibration không đáng tin.
- Entropy hoặc uncertainty cao.
- Các model/ensemble bất đồng.
- Output gần decision threshold.
- Input nằm ngoài phân phối đã xác thực.
- Model phát hiện dữ liệu thiếu hoặc lỗi.
- Prediction không ổn định khi input thay đổi nhỏ.

### 8.2. Trigger dựa trên dữ liệu và ngữ cảnh

- Input mờ, nhiễu, thiếu trường hoặc sai định dạng.
- Trường hợp có đặc điểm hiếm.
- Ngữ cảnh mâu thuẫn với prediction.
- Dữ liệu có timestamp cũ hoặc nguồn không đáng tin.
- Một nhóm dữ liệu có performance degradation.
- Yêu cầu từ người dùng hoặc người bị ảnh hưởng.

### 8.3. Trigger dựa trên tác động

Ngay cả khi model confidence cao, vẫn phải review nếu:
- Hành động khó đảo ngược.
- Output có thể ảnh hưởng đáng kể đến quyền lợi.
- Có dấu hiệu thiên lệch hoặc thiếu bằng chứng.
- Policy yêu cầu phê duyệt của người có thẩm quyền.
- Trường hợp vượt giới hạn được phê duyệt.

### 8.4. Không chỉ dựa vào confidence threshold

Confidence cao không đồng nghĩa xác suất đúng đã được hiệu chuẩn. Model có thể tự tin khi gặp OOD hoặc dữ liệu sai lệch.

Một trigger đáng tin cậy thường kết hợp:
- Calibration.
- OOD/data-quality checks.
- Rule theo mức ảnh hưởng.
- Disagreement hoặc uncertainty.
- Sampling ngẫu nhiên.
- Human escalation.

### 8.5. Review queue theo mức ưu tiên

Có thể ưu tiên theo:
- Mức độ hậu quả nếu chậm hoặc sai.
- Deadline.
- Mức bất định.
- Nhóm cần chuyên gia.
- Thời gian đã chờ.
- Tình trạng khiếu nại hoặc sự cố.

Không nên để hàng đợi chỉ sắp theo confidence thấp nhất; một trường hợp có hậu quả nghiêm trọng có thể cần xử lý trước dù model confidence cao.

## 9. Escalation, override và appeal

### 9.1. Escalation

Chuyển cấp khi:
- Reviewer không đủ chuyên môn.
- Input mâu thuẫn hoặc thiếu.
- Hành động vượt quyền hạn.
- Có nguy cơ gây hậu quả nghiêm trọng.
- Model và con người bất đồng.
- Có dấu hiệu lỗi hệ thống hoặc drift.

Escalation phải chỉ rõ người/nhóm nhận, thời hạn phản hồi và hành động tạm thời trong lúc chờ.

### 9.2. Override

Override là khi người có thẩm quyền chọn kết quả khác với gợi ý AI hoặc dừng hành động.

Một quy trình override nên ghi:
- Prediction ban đầu.
- Quyết định cuối.
- Vai trò người override.
- Lý do và bằng chứng.
- Thời điểm.
- Có cần review cấp hai hay không.

Không nên phạt reviewer chỉ vì override AI. Tỷ lệ override cao có thể chỉ ra model không phù hợp, threshold sai hoặc reviewer đang xử lý một nhóm case đặc thù; cần điều tra nguyên nhân thay vì đặt mục tiêu override thấp bằng mọi giá.

### 9.3. Appeal và correction

Nếu output AI ảnh hưởng đến người dùng, cần có kênh:
- Yêu cầu giải thích ở mức phù hợp.
- Bổ sung hoặc sửa dữ liệu.
- Yêu cầu con người xem xét.
- Khiếu nại kết quả.
- Theo dõi trạng thái xử lý.
- Nhận thông báo khi quyết định được sửa.

Khiếu nại cần được nối với record gốc và model version để điều tra được.

### 9.4. Không biến appeal thành một vòng tự động khác

Nếu người dùng phản đối kết quả AI mà yêu cầu của họ chỉ được đưa qua cùng model và cùng rule mà không có con người xem xét, cơ chế appeal có thể không giải quyết được sai sót ban đầu.

## 10. Automation bias và các lỗi do yếu tố con người

Automation bias là xu hướng dựa quá nhiều vào gợi ý của hệ thống tự động, kể cả khi có bằng chứng trái ngược.

### 10.1. Anchoring

Reviewer nhìn thấy prediction trước rồi bị neo vào nhãn đó. Có thể giảm bằng:
- Yêu cầu đánh giá sơ bộ trước khi hiện gợi ý trong một số workflow.
- Hiển thị bằng chứng/input trước score.
- Cho phép ghi nhận độc lập.
- Dùng second review cho case ảnh hưởng cao.

Không phải lúc nào cũng cần ẩn prediction; cần thử nghiệm giao diện và đo tác động.

### 10.2. Automation complacency

Khi model hoạt động tốt trong thời gian dài, reviewer có thể giảm mức chú ý. Giải pháp:
- Kiểm tra mẫu ngẫu nhiên.
- Thực hành case lỗi mô phỏng.
- Đánh giá reviewer định kỳ.
- Thông báo khi model/version thay đổi.
- Theo dõi lỗi confidence cao.

### 10.3. Confirmation bias

Reviewer có thể chỉ tìm bằng chứng ủng hộ prediction. Giao diện nên yêu cầu xem xét:
- Bằng chứng ủng hộ.
- Bằng chứng mâu thuẫn.
- Dữ liệu còn thiếu.
- Các phương án khác.

### 10.4. Fatigue và throughput pressure

Review quá nhiều case tương tự gây mệt mỏi và giảm khả năng phát hiện ngoại lệ. Cần:
- Giới hạn tải phù hợp.
- Nghỉ giữa các phiên review.
- Luân phiên loại case.
- Hỗ trợ chuyên gia khi queue tăng.
- Không đặt quota phê duyệt khiến người review bỏ qua kiểm tra.

### 10.5. Deskilling

Nếu AI luôn làm phần phân tích, kỹ năng độc lập của người vận hành có thể suy giảm. Duy trì:
- Đào tạo định kỳ.
- Case review không có AI.
- Bài kiểm tra năng lực.
- Diễn tập sự cố.
- Luân phiên công việc cần đánh giá độc lập.

## 11. Giao diện cho người giám sát

Giao diện cần giúp reviewer trả lời nhanh: model thấy gì, thiếu gì, có thể sai ở đâu và điều gì xảy ra sau khi chọn hành động.

### 11.1. Các thành phần nên có

- Input và context liên quan.
- Model output và version.
- Confidence/uncertainty kèm giải thích.
- Data quality và OOD indicators.
- Bằng chứng hoặc vùng dữ liệu liên quan.
- Các lựa chọn hành động.
- Hệ quả của từng lựa chọn.
- Nút defer/escalate/override.
- Lịch sử review cần thiết.
- Hướng dẫn và policy liên quan.

### 11.2. Hiển thị uncertainty đúng cách

Không nên hiển thị confidence như thể đó là xác suất đúng nếu chưa calibration. Có thể hiển thị:
- Confidence đã calibration trên validation đại diện.
- Khoảng dự báo.
- Prediction interval.
- OOD warning.
- Model disagreement.
- “Không đủ bằng chứng” khi điều kiện không đạt.

Mô tả rõ confidence áp dụng cho task, population và input conditions nào.

### 11.3. Không quá tải thông tin

Hiển thị quá nhiều chart hoặc số liệu có thể làm reviewer khó nhận ra thông tin quan trọng. Sắp xếp theo:
1. Hành động đang được đề xuất.
2. Hậu quả nếu thực hiện.
3. Bằng chứng chính.
4. Dấu hiệu bất thường.
5. Chi tiết mở rộng khi cần.

Giao diện nên được kiểm thử với người dùng thực tế và tình huống áp lực thời gian.

## 12. Giám sát theo modality

### 12.1. Ảnh và video

Với vision model, reviewer có thể cần:
- Ảnh gốc và crop tương ứng.
- Bounding boxes, segmentation masks hoặc heatmaps.
- Confidence và class alternatives.
- Chất lượng ảnh, blur, occlusion, lighting.
- Timestamp/frame liên quan.
- Temporal context và tracking ID.

Không nên để heatmap được hiểu như bằng chứng nhân quả. Heatmap chỉ là một dạng giải thích gần đúng về vùng ảnh ảnh hưởng đến output theo phương pháp cụ thể.

Trong ứng dụng ảnh có ảnh hưởng lớn, reviewer cần kiểm tra input gốc và các vùng bị bỏ sót, không chỉ xem bounding box do model đề xuất.

### 12.2. Âm thanh và tiếng nói

Reviewer có thể cần:
- Audio segment và timestamp.
- Transcript cùng confidence.
- Alternative hypotheses.
- Speaker diarization và giới hạn của nó.
- Noise, clipping, accent hoặc code-switching flags.
- Khả năng nghe lại đoạn gốc.

Transcript có thể sai dù câu chữ trông hợp lý. Với trường hợp quan trọng, cần đối chiếu audio gốc và không tự động suy ra ý định hoặc danh tính chỉ từ giọng nói.

### 12.3. Văn bản và language models

Đối với phân loại hoặc nội dung sinh:
- Hiển thị prompt/context cần thiết.
- Nêu nguồn trích dẫn hoặc tài liệu hỗ trợ khi có.
- Tách nội dung model tạo với dữ kiện đã xác minh.
- Đánh dấu phần không có nguồn hoặc suy luận.
- Kiểm tra prompt injection và nội dung không đáng tin.
- Cho phép reviewer sửa, từ chối hoặc yêu cầu bổ sung nguồn.

Reviewer cần biết model có thể tạo nội dung trôi chảy nhưng không chính xác. Không dùng độ trôi chảy làm bằng chứng về độ đúng.

### 12.4. Chuỗi thời gian

Reviewer cần thấy:
- Khoảng thời gian input.
- Timestamp và sampling frequency.
- Missing values và imputation.
- Prediction horizon.
- Prediction interval/uncertainty.
- Các sự kiện hoặc thay đổi regime.
- Dữ liệu mới nhất được dùng tại thời điểm dự báo.

Không để reviewer nhầm dự báo với quan sát thực tế. Khi dữ liệu đến trễ hoặc có future leakage, cần cảnh báo và chuyển cấp.

### 12.5. Đồ thị

Với graph model, giao diện nên cung cấp:
- Node/edge liên quan.
- Provenance và thời điểm cập nhật.
- Neighborhood được dùng.
- Quan hệ bị thiếu hoặc không chắc chắn.
- Graph partition/snapshot version.
- Giới hạn neighbor sampling.

Một cạnh trong graph không tự động chứng minh quan hệ nhân quả hoặc hành vi. Reviewer cần hiểu nguồn và semantics của edge trước khi dùng output để quyết định.

## 13. Giám sát theo từng giai đoạn vòng đời

Human oversight không chỉ diễn ra lúc model đưa prediction.

### 13.1. Trước triển khai

Con người cần:
- Phê duyệt mục đích và phạm vi.
- Xem xét risk assessment.
- Đánh giá dữ liệu, subgroup performance và giới hạn.
- Chọn oversight level.
- Kiểm thử giao diện và quy trình escalation.
- Xác định rollback/stop conditions.
- Đào tạo người vận hành.

### 13.2. Trong vận hành

Theo dõi:
- Input drift và data quality.
- Confidence/calibration.
- Error rate và incident.
- Override và escalation.
- Reviewer workload.
- Subgroup performance.
- Model version và config.
- Tác động ngoài dự kiến.

### 13.3. Sau sự cố hoặc thay đổi

Cần xem xét lại khi:
- Có sự cố nghiêm trọng hoặc near miss.
- Khiếu nại tăng.
- Model update làm thay đổi hành vi.
- Data source hoặc user population thay đổi.
- Reviewer không thể xử lý queue.
- Trigger không phát hiện lỗi.
- Mức ảnh hưởng thực tế cao hơn dự kiến.

### 13.4. Thay đổi mức tự động hóa

Chỉ tăng mức tự động hóa khi có bằng chứng:
- Quality ổn định trên dữ liệu đại diện.
- Calibration và OOD checks được kiểm chứng.
- Reviewer có khả năng phát hiện lỗi.
- Quy trình rollback và appeal hoạt động.
- Tác động theo subgroup được đánh giá.
- Có phê duyệt của owner phù hợp.

Khi bằng chứng xấu đi, phải có khả năng giảm mức tự động hóa hoặc quay lại human-led workflow.

## 14. Metrics để đánh giá giám sát

Không nên đánh giá oversight chỉ bằng accuracy của model hoặc tỷ lệ reviewer đồng ý với AI.

### 14.1. Model metrics

- Accuracy, precision, recall, F1 hoặc task metric.
- Calibration error.
- False positive/false negative.
- OOD detection performance.
- Performance theo subgroup.
- Drift và error rate theo thời gian.

### 14.2. Human oversight metrics

- Tỷ lệ case được review đúng quy trình.
- Tỷ lệ override và lý do.
- Tỷ lệ escalation.
- Tỷ lệ “không đủ thông tin”.
- Reviewer agreement và disagreement.
- Thời gian review theo độ phức tạp.
- Tỷ lệ phát hiện lỗi trong audit sample.
- Tỷ lệ case bị xử lý quá deadline.
- Tỷ lệ appeal được giải quyết và kết quả correction.

### 14.3. Outcome metrics

- Sự cố và near miss.
- Mức độ nghiêm trọng của hậu quả.
- Quyết định sai được sửa trước/sau hành động.
- Chênh lệch tác động giữa các nhóm.
- Tác động đến người dùng và quy trình.
- Chi phí review và chi phí do lỗi.

### 14.4. Không tối ưu một metric đơn lẻ

Tỷ lệ reviewer đồng ý cao không nhất thiết là tốt; có thể reviewer đang bị automation bias. Tỷ lệ override thấp cũng không chứng minh model hoàn hảo. Thời gian review ngắn có thể phản ánh giao diện tốt hoặc reviewer đang bỏ qua bằng chứng.

Đọc các metric cùng audit định tính và outcome thực tế.

## 15. Audit trail và khả năng truy vết

Một quyết định có AI hỗ trợ cần có bằng chứng để tái dựng điều gì đã xảy ra.

Một audit record có thể gồm:
- Request/case ID.
- Timestamp.
- Model version và configuration.
- Input reference hoặc fingerprint theo policy.
- Output và confidence/uncertainty.
- Trigger đã kích hoạt.
- Bằng chứng reviewer đã xem.
- Reviewer role/identity theo quyền truy cập.
- Quyết định cuối và action được thực hiện.
- Lý do override/escalation.
- Model/policy version tại thời điểm quyết định.

### 15.1. Ghi vừa đủ và bảo vệ dữ liệu

Không phải lúc nào cũng cần lưu toàn bộ raw input. Có thể lưu reference, hash, feature metadata hoặc snapshot được kiểm soát tùy mục đích kiểm toán và yêu cầu lưu trữ.

Cần:
- Access control.
- Retention schedule.
- Encryption khi phù hợp.
- Audit access.
- Data minimization.
- Xóa/ẩn danh theo policy.
- Tách thông tin nhận dạng khỏi dữ liệu phân tích khi có thể.

Auditability không phải lý do để lưu vô thời hạn mọi dữ liệu nhạy cảm.

### 15.2. Tính toàn vẹn của audit

Log cần được bảo vệ khỏi sửa đổi không được phép. Ghi rõ khi:
- Record bị thiếu.
- Reviewer sửa kết quả.
- Model version thay đổi.
- Có thao tác thủ công ngoài workflow.
- Hệ thống không thể ghi log do lỗi.

Nếu audit logging bị gián đoạn trong một use case cần truy vết, có thể phải tạm dừng hành động tự động.

## 16. Quy trình vận hành review

Một workflow review điển hình:

~~~mermaid
flowchart TD
    A["Nhận input"] --> B["Model inference"]
    B --> C["Kiểm tra policy và risk triggers"]
    C --> D{"Có cần review?"}
    D -->|Không, trong phạm vi cho phép| E["Thực hiện hành động được phép"]
    D -->|Có| F["Đưa vào review queue"]
    F --> G["Reviewer xem input, evidence và limits"]
    G --> H{"Đủ căn cứ?"}
    H -->|Không| I["Yêu cầu thêm dữ liệu / escalation"]
    H -->|Có| J{"Chấp nhận đề xuất?"}
    J -->|Có| K["Phê duyệt hành động"]
    J -->|Không| L["Override / từ chối / defer"]
    I --> M["Chuyên gia hoặc owner xem xét"]
    K --> N["Ghi audit và outcome"]
    L --> N
    M --> N
    E --> N
~~~

### 16.1. Trạng thái case

Nên dùng trạng thái rõ ràng:
- Received.
- Model processed.
- Auto-approved within policy.
- Awaiting human review.
- In review.
- Needs more information.
- Escalated.
- Approved.
- Overridden/rejected.
- Deferred.
- Closed.
- Appealed/reopened.

Trạng thái giúp phát hiện case bị mắc kẹt hoặc bị bỏ quên trong queue.

### 16.2. SLA cho review

Đặt thời hạn theo mức ảnh hưởng và deadline thực tế. Nếu không có reviewer trước deadline:
- Không tự động approve.
- Chuyển sang fallback đã xác thực.
- Tạm giữ hành động.
- Báo người chịu trách nhiệm.
- Có thể đóng request với trạng thái chưa kết luận.

Không nên mặc định “không có người phản hồi” là đồng ý.

## 17. Quản lý tải và năng lực reviewer

### 17.1. Ước lượng review capacity

Nếu có R reviewers, mỗi người có H giờ review hữu ích trong ca và trung bình mất t phút cho một case, năng lực lý thuyết:

\[
C=\frac{R\times H\times60}{t}
\]

case mỗi ca.

Đây chỉ là ước lượng ban đầu; cần trừ thời gian nghỉ, họp, escalation và biến thiên độ khó. Không nên vận hành sát mức năng lực lý thuyết.

### 17.2. Khi queue vượt capacity

Có thể:
- Giảm phạm vi tự động hóa.
- Tăng reviewer đã được đào tạo.
- Ưu tiên case theo mức ảnh hưởng.
- Giảm traffic hoặc từ chối case mới.
- Tạm dừng hành động cần phê duyệt.
- Dùng fallback an toàn.

Không được giải quyết queue bằng cách giảm thời gian review đến mức reviewer không thể kiểm tra.

### 17.3. Chất lượng reviewer

Theo dõi:
- Độ chính xác trên bộ case đã adjudicate.
- Khả năng phát hiện lỗi model.
- Mức độ nhất quán giữa reviewer.
- Thời gian xử lý theo độ khó.
- Tỷ lệ cần hỗ trợ chuyên gia.
- Tình trạng fatigue và workload.

Disagreement giữa reviewers có thể chỉ ra policy mơ hồ hoặc case thiếu thông tin, không nhất thiết là lỗi cá nhân.

## 18. Feedback loop từ con người về mô hình

Override và reviewer labels có thể hữu ích cho cải tiến model, nhưng không nên tự động đưa mọi quyết định thủ công vào training set.

### 18.1. Vì sao override không phải ground truth tự động?

Override có thể xuất phát từ:
- Bằng chứng mới mà model không có.
- Policy khác với objective huấn luyện.
- Reviewer hiểu sai.
- Thiếu ngữ cảnh.
- Áp lực thời gian.
- Lỗi giao diện.
- Một trường hợp thực sự nằm ngoài phân phối.

Cần adjudication hoặc quality checks trước khi dùng làm nhãn huấn luyện.

### 18.2. Quản lý nhãn

Mỗi label nên có:
- Nguồn và vai trò người gán.
- Timestamp.
- Evidence reference.
- Policy version.
- Trạng thái adjudicated.
- Mức bất đồng.
- Điều kiện được phép dùng cho training/evaluation.

### 18.3. Không tạo vòng lặp xác nhận thiên lệch

Nếu reviewer luôn nhìn thấy prediction trước, labels có thể bị kéo về phía model hiện tại. Có thể dùng blind review hoặc independent review cho một phần mẫu để đo mức ảnh hưởng.

### 18.4. Feedback có kiểm soát

Quy trình:
1. Thu thập override và appeal.
2. Phân loại nguyên nhân.
3. Kiểm tra chất lượng nhãn.
4. Adjudicate trường hợp bất đồng.
5. Đưa vào tập dữ liệu có version.
6. Train/evaluate model mới.
7. So sánh subgroup và failure modes.
8. Phê duyệt release theo quy trình.

## 19. Kiểm thử thiết kế giám sát

Oversight plan cần được kiểm thử như một phần của hệ thống.

### 19.1. Scenario tests

Tạo tình huống:
- Model confidence cao nhưng sai.
- Input OOD.
- Dữ liệu thiếu hoặc mâu thuẫn.
- Reviewer bất đồng với model.
- Reviewer không đủ chuyên môn.
- Queue tăng đột biến.
- Reviewer vắng mặt.
- Audit log không ghi được.
- Model version mới gây drift.
- Người dùng khiếu nại sau quyết định.

### 19.2. Tabletop exercise

Cho nhóm vận hành diễn tập:
1. Một cảnh báo rủi ro xuất hiện.
2. Xác định ai nhận cảnh báo.
3. Quyết định có dừng tự động hóa không.
4. Chuyển cấp đúng người.
5. Ghi lại bằng chứng.
6. Thông báo cho bên bị ảnh hưởng theo policy.
7. Khôi phục sau khi có phê duyệt.

### 19.3. Human factors testing

Quan sát reviewer sử dụng giao diện:
- Có hiểu confidence không?
- Có tìm thấy bằng chứng trái chiều không?
- Có nhận ra OOD flag không?
- Có dám override không?
- Có hiểu hậu quả của nút approve không?
- Có hoàn thành trong thời gian hợp lý mà không bỏ bước không?

Không chỉ hỏi reviewer rằng họ có thích giao diện hay không; cần quan sát hiệu quả trên các case chuẩn và case cố tình gây nhầm lẫn.

## 20. Ví dụ thiết kế theo mức ảnh hưởng

### 20.1. Gắn nhãn ảnh cá nhân

Mục đích là giúp người dùng tìm ảnh trong thư viện cá nhân. Sai nhãn dễ sửa và không tự động ảnh hưởng quyền lợi.

Có thể dùng L0/L1:
- Tự động gắn nhãn.
- Cho người dùng sửa/xóa.
- Lấy mẫu kiểm tra chất lượng.
- Theo dõi nhóm ảnh model thường nhầm.
- Không dùng nhãn cho mục đích khác nếu chưa đánh giá lại.

### 20.2. Chuyển lời nói thành văn bản

Với ghi chú cá nhân, transcript có thể được hiển thị để người dùng sửa. Với nội dung được dùng trong hồ sơ quan trọng, cần tăng review:
- Đánh dấu từ/cụm từ không chắc.
- Cho nghe lại đoạn gốc.
- Hiển thị timestamp.
- Bắt buộc xác nhận phần có tác động lớn.
- Giữ bản gốc để đối chiếu theo policy.

Cùng một ASR model nhưng hai use cases có thể cần oversight khác nhau.

### 20.3. Hệ thống ưu tiên hồ sơ

Model xếp hạng hồ sơ để nhân viên xử lý trước. Nếu thứ hạng chỉ giúp điều phối công việc, reviewer có thể xem danh sách và điều chỉnh. Nếu ranking khiến một số người không được xem xét, cần đánh giá tác động, kiểm tra subgroup và có người chịu trách nhiệm đối với quyết định cuối.

### 20.4. Cảnh báo từ chuỗi thời gian

Model phát hiện bất thường từ telemetry:
- Với cảnh báo ít ảnh hưởng, có thể dùng HOTL và sampling.
- Với hành động vận hành có hậu quả lớn, cần xác minh sensor/data quality và phê duyệt trước khi kích hoạt hành động.
- Nếu sensor stale hoặc model OOD, chuyển sang quy trình dự phòng.

### 20.5. Graph risk scoring

GNN phát hiện một node có liên hệ bất thường:
- Hiển thị nguồn và thời điểm của edges.
- Cho xem neighborhood đã dùng.
- Phân biệt liên hệ quan sát được với suy luận.
- Cho phép kiểm tra dữ liệu stale hoặc duplicate.
- Không xem một edge đơn lẻ là bằng chứng đủ để kết luận hành vi.

## 21. Pseudocode: định tuyến theo mức ảnh hưởng và trigger

Ví dụ dưới đây minh họa policy router. Các mức ảnh hưởng và trigger phải do tổ chức phê duyệt; không dùng một confidence threshold chung để quyết định mọi hành động.

~~~python
from dataclasses import dataclass
from enum import IntEnum


class OversightLevel(IntEnum):
    L0_AUTOMATED_MONITORED = 0
    L1_SAMPLED_AND_EXCEPTIONS = 1
    L2_DECISION_SUPPORT = 2
    L3_HUMAN_APPROVAL = 3
    L4_HUMAN_LED = 4


@dataclass
class InferenceCase:
    oversight_level: OversightLevel
    confidence_calibrated: float | None
    is_ood: bool
    data_quality_ok: bool
    model_disagreement: bool
    action_is_hard_to_reverse: bool
    policy_requires_human: bool


def route_case(case: InferenceCase) -> str:
    # Policy and impact rules take precedence over model confidence.
    if case.oversight_level == OversightLevel.L4_HUMAN_LED:
        return "HUMAN_LED"

    if case.policy_requires_human or case.action_is_hard_to_reverse:
        return "HUMAN_APPROVAL"

    if not case.data_quality_ok or case.is_ood or case.model_disagreement:
        return "ESCALATE_TO_REVIEW"

    if case.confidence_calibrated is None:
        return "REVIEW_OR_ABSTAIN"

    if case.oversight_level == OversightLevel.L3_HUMAN_APPROVAL:
        return "HUMAN_APPROVAL"

    if case.oversight_level == OversightLevel.L2_DECISION_SUPPORT:
        return "HUMAN_DECISION_SUPPORT"

    if case.oversight_level == OversightLevel.L1_SAMPLED_AND_EXCEPTIONS:
        return "AUTO_WITH_SAMPLING"

    return "AUTO_WITH_MONITORING"
~~~

Pseudocode không thay thế policy review. Một triển khai thật cần xử lý quyền truy cập, deadline, queue capacity, audit record, cancellation và trạng thái case. Cũng cần xác định rõ hành động nào được phép tự động theo từng use case.

### 21.1. Nguyên tắc của router

- Mức ảnh hưởng và policy được xét trước confidence.
- OOD, dữ liệu lỗi hoặc model disagreement đưa case sang review.
- Thiếu calibration không được coi là confidence cao.
- Hành động khó đảo ngược cần phê duyệt phù hợp.
- Trạng thái review phải được ghi lại và theo dõi đến khi đóng.

## 22. Mẫu Human Oversight Plan

Một kế hoạch giám sát nên được lưu cùng model release và use case.

| Hạng mục | Nội dung |
|---|---|
| Use case/model version | Tên hệ thống, version, mục đích |
| Affected parties | Nhóm người có thể bị tác động |
| Impact assessment | Hậu quả, khả năng đảo ngược, quy mô |
| Oversight level | L0–L4 và lý do |
| Allowed actions | Hành động model được phép tự thực hiện |
| Prohibited actions | Hành động cần người quyết định hoặc không được phép |
| Review triggers | Confidence, OOD, data quality, policy rules |
| Reviewer roles | Vai trò và năng lực cần có |
| Authority | Quyền approve, override, defer, stop |
| Queue/SLA | Ưu tiên, thời gian và capacity |
| Evidence/UI | Thông tin cần hiển thị |
| Escalation | Người nhận và thời hạn |
| Appeal/correction | Cách yêu cầu xem xét lại |
| Audit | Log, retention, access control |
| Monitoring | Metrics, sampling, drift, incidents |
| Stop/rollback | Trigger, owner và quy trình |
| Reassessment | Thời điểm hoặc điều kiện đánh giá lại |

### 22.1. Điều kiện dừng hoặc giảm tự động hóa

Ví dụ trigger:
- Tỷ lệ lỗi nghiêm trọng vượt ngưỡng đã phê duyệt.
- Calibration degradation.
- OOD rate tăng đột biến.
- Reviewer queue vượt capacity.
- Audit log bị gián đoạn.
- Một subgroup có performance giảm mạnh.
- Có incident hoặc near miss nghiêm trọng.
- Model version không khớp policy đã duyệt.

Khi trigger xảy ra, hệ thống có thể chuyển sang review bắt buộc, fallback, tạm ngừng một chức năng hoặc rollback. Owner và quyền kích hoạt phải được chỉ định trước.

## 23. Bài tập tự kiểm tra

### Bài 1 — Chọn mức giám sát

Một model phân loại ảnh giúp người dùng sắp xếp thư viện cá nhân. Người dùng có thể sửa nhãn và không có hành động bên ngoài nào được kích hoạt.

1. Mức giám sát ban đầu nào có thể phù hợp?
2. Những kiểm tra định kỳ nào vẫn cần thiết?
3. Điều gì khiến mức giám sát phải được đánh giá lại?

### Bài 2 — Cùng model, khác use case

Một ASR model được dùng cho:
- Tạo phụ đề cá nhân.
- Tạo transcript dùng trong hồ sơ có ảnh hưởng lớn.

1. Vì sao không nên dùng cùng oversight level chỉ vì model giống nhau?
2. Thiết kế trigger review cho trường hợp thứ hai.
3. Reviewer cần được xem bằng chứng nào?

### Bài 3 — Confidence cao nhưng OOD

Model trả confidence cao nhưng input nằm ngoài phân phối đã xác thực.

1. Có nên tự động thực hiện hành động không?
2. Vì sao confidence cao không đủ?
3. Router nên chuyển case đến trạng thái nào?

### Bài 4 — Automation bias

Reviewer thường chấp nhận prediction đầu tiên mà không xem input gốc.

1. Nêu hai nguyên nhân có thể.
2. Đề xuất ba thay đổi giao diện hoặc workflow.
3. Metric nào giúp đánh giá thay đổi có hiệu quả?

### Bài 5 — Queue quá tải

Một nhóm có 4 reviewer, mỗi người có 5 giờ review hữu ích mỗi ca. Một case trung bình cần 6 phút.

1. Tính năng lực lý thuyết mỗi ca.
2. Vì sao không nên lập kế hoạch ở đúng mức năng lực này?
3. Nêu ba biện pháp khi queue vượt capacity.

### Bài 6 — Override và feedback

Reviewer override 30% output trong một nhóm dữ liệu.

1. Có thể kết luận model sai 30% không?
2. Cần phân loại nguyên nhân override như thế nào?
3. Điều kiện nào cần có trước khi dùng override làm training labels?

### Bài 7 — Graph risk scoring

Một GNN đánh dấu node có nhiều liên kết đáng ngờ.

1. Reviewer cần xem loại provenance nào?
2. Vì sao edge không tự chứng minh quan hệ nhân quả?
3. Thiết kế một trigger để chuyển case sang chuyên gia.

### Bài 8 — Thiết kế oversight plan

Một hệ thống dự báo chuỗi thời gian tạo cảnh báo và có thể kích hoạt hành động vận hành.

Hãy lập kế hoạch gồm:
- Impact assessment.
- Oversight level.
- Allowed/prohibited actions.
- OOD và missing-data triggers.
- Human authority và escalation.
- Queue capacity và SLA.
- Audit trail.
- Stop/rollback.
- Metrics và reassessment.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** L0 hoặc L1 có thể phù hợp nếu nhãn dễ sửa và không ảnh hưởng quyết định khác. Vẫn cần sampling, theo dõi lỗi theo loại ảnh, data drift, privacy và khả năng xóa/sửa. Nếu nhãn được tái sử dụng cho quyết định khác hoặc quy mô/tác động thay đổi, phải đánh giá lại.

**Bài 2.** Mục đích và hậu quả khác nhau dù model giống nhau. Transcript ảnh hưởng lớn cần review trước khi dùng, trigger cho confidence thấp, tên/số quan trọng, audio nhiễu, speaker ambiguity, OOD và model disagreement. Reviewer cần audio gốc, timestamp, transcript alternatives, context và model version.

**Bài 3.** Không tự động thực hiện hành động. Confidence có thể không calibration ngoài phân phối; model chưa được xác thực trong điều kiện đó. Router nên abstain hoặc đưa case vào review/escalation theo policy.

**Bài 4.** Reviewer có thể bị anchoring, thiếu thời gian hoặc tin model vì hiệu năng trước đây. Có thể hiển thị input/evidence trước prediction, yêu cầu ghi nhận độc lập ở một phần case, và cung cấp nút “không đủ thông tin”/override dễ dùng. Đo lỗi phát hiện trong audit sample, reviewer agreement, override rationale và quality sau review.

**Bài 5.** Năng lực lý thuyết \(4\times5\times60/6=200\) case mỗi ca. Không thể dùng hết capacity vì cần nghỉ, escalation, case khó và biến động arrival. Khi queue vượt capacity, ưu tiên theo impact/deadline, tăng reviewer đã đào tạo, giảm traffic hoặc chuyển sang fallback/tạm dừng hành động.

**Bài 6.** Không thể kết luận model sai 30%; override có thể do policy, context, lỗi reviewer hoặc thiếu dữ liệu. Phân loại theo nguyên nhân, nhóm dữ liệu, model version và evidence. Cần adjudication, provenance, quality check và policy cho phép trước khi dùng labels để train.

**Bài 7.** Cần nguồn edge, timestamp, độ tin cậy, snapshot version, node/edge types, sampling neighborhood và dữ liệu stale/duplicate. Edge biểu diễn quan hệ theo schema, không chứng minh quan hệ nhân quả hoặc hành vi. Chuyển cấp khi provenance thiếu, edges mâu thuẫn, graph snapshot cũ hoặc hành động downstream có ảnh hưởng lớn.

**Bài 8.** Đánh giá hậu quả nếu cảnh báo sai và khả năng đảo ngược hành động. Nếu hành động đáng kể, yêu cầu human approval trước kích hoạt. Định nghĩa allowed actions, OOD/missing/stale-data triggers, reviewer có quyền defer/override/stop, chuyên gia nhận escalation, queue capacity và SLA. Ghi model/input reference/output/uncertainty/reviewer/action; đặt stop conditions cho lỗi nghiêm trọng, drift, queue overload và audit failure. Theo dõi false alerts, missed events, subgroup performance, override, latency, incidents và đánh giá lại khi sensor/model/use case thay đổi.

## 24. Checklist trước khi triển khai giám sát của con người

- [ ] Mục đích sử dụng và hành động downstream được mô tả rõ.
- [ ] Các nhóm bị ảnh hưởng và hậu quả sai sót đã được đánh giá.
- [ ] Khả năng đảo ngược và phát hiện lỗi được ghi nhận.
- [ ] Mức ảnh hưởng không bị che khuất bởi điểm trung bình.
- [ ] Oversight level L0–L4 có lý do và owner phê duyệt.
- [ ] Hành động model được phép và bị cấm được định nghĩa.
- [ ] Reviewer có năng lực và đào tạo phù hợp.
- [ ] Reviewer có quyền override, defer, escalate và dừng theo vai trò.
- [ ] Giao diện hiển thị input, evidence, uncertainty và limits.
- [ ] Có lựa chọn “không đủ thông tin”.
- [ ] Trigger không chỉ dựa vào confidence threshold.
- [ ] Có review sampling để phát hiện lỗi confidence cao.
- [ ] Queue có capacity, priority, deadline và overload policy.
- [ ] Escalation có người nhận và thời hạn.
- [ ] Có appeal/correction path cho người bị ảnh hưởng.
- [ ] Đã kiểm thử automation bias, fatigue và anchoring.
- [ ] Audit trail ghi model version, output, trigger, reviewer và action.
- [ ] Logging tuân thủ data minimization và access policy.
- [ ] Override labels được kiểm tra trước khi dùng để train.
- [ ] Có scenario, tabletop và human factors testing.
- [ ] Có metrics cho model, reviewer và outcome.
- [ ] Có stop/rollback conditions và người có quyền kích hoạt.
- [ ] Có reassessment khi use case, data, model hoặc population thay đổi.

## Kết luận

Giám sát của con người cần tương xứng với hậu quả của ứng dụng AI. Mức ảnh hưởng phụ thuộc mức độ nghiêm trọng, khả năng đảo ngược, nhóm bị tác động, quy mô, độ bất định và khả năng phát hiện lỗi. Một thang vận hành từ tự động có giám sát định kỳ đến phê duyệt trước hành động và con người dẫn dắt quyết định giúp nhóm xác định rõ AI được phép làm gì và khi nào phải chuyển quyền quyết định cho con người.

HITL, HOTL và human-over-the-loop mô tả các lớp tham gia khác nhau. Chúng chỉ có ý nghĩa khi người giám sát có thông tin, năng lực, thời gian và quyền can thiệp thật sự. Confidence cao không thay thế đánh giá ảnh hưởng; review không thể chỉ là nút approve; override và appeal cần được ghi nhận, điều tra và xử lý có trách nhiệm. Giao diện, queue, escalation, audit và năng lực reviewer là các thành phần của thiết kế kỹ thuật.

Một hệ thống có trách nhiệm cần theo dõi đồng thời chất lượng model, chất lượng review và outcome thực tế. Hãy kiểm thử automation bias, fatigue, OOD, lỗi confidence cao, queue overload và khả năng dừng hệ thống trước khi triển khai. Khi model, dữ liệu, nhóm người dùng hoặc mục đích thay đổi, phải đánh giá lại mức giám sát. Mục tiêu là giữ con người có khả năng hiểu, chất vấn và kiểm soát những hành động AI được phép thực hiện, phù hợp với mức ảnh hưởng của ứng dụng.
