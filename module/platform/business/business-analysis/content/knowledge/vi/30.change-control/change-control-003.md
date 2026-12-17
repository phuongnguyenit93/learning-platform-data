# Phân tích tác động đến mục tiêu, quy trình, dữ liệu và quyết định

Một đề nghị “chọn cấp duyệt sớm hơn để giảm chờ” có thể chỉ cần sửa một màn hình về mặt kỹ thuật, nhưng lại thay đổi thứ tự kiểm soát, trách nhiệm xử lý, dữ liệu phân công và cách tính tỷ lệ sai cấp. Nếu BA chỉ ghi “ảnh hưởng giao diện phê duyệt”, người quyết định chưa nhìn thấy hậu quả của thay đổi.

Phân tích tác động giúp trả lời: thay đổi này phục vụ mục tiêu gì, tác động lan đến đâu, dựa trên bằng chứng nào, cần điều kiện gì để thực hiện và còn điều gì chưa biết. Kết quả dùng để lựa chọn cách xử lý đề nghị thay đổi; nó không tự thay thế quyết định có thẩm quyền.

Bài học sử dụng các tình huống giả lập. Những đề xuất, mã và phương án minh họa không phải chính sách của một tổ chức. Phần nào là dữ kiện đã cho, phần nào là suy luận hoặc cần xác nhận sẽ được nêu riêng.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Diễn đạt chính xác phần chênh lệch giữa hiện trạng đã xác nhận và thay đổi đang đề xuất.
- Lần theo tác động qua mục tiêu, quy trình, dữ liệu và logic quyết định.
- Phân biệt tác động trực tiếp, tác động qua phụ thuộc và tác động trong giai đoạn chuyển đổi.
- Ghi rõ bằng chứng, giả định, thông tin chưa biết và giới hạn của kết luận.
- So sánh phương án xử lý thay đổi mà không đánh đồng lợi ích dự kiến với kết quả đã chứng minh.
- Chuẩn bị hồ sơ tác động có thể dùng để quyết định, triển khai, nghiệm thu và đánh giá sau thay đổi.

IIBA mô tả việc đánh giá thay đổi yêu cầu và thiết kế là xem xét hệ quả của đề xuất, sự phù hợp với định hướng và giá trị giải pháp, từ đó đưa ra khuyến nghị xử lý. Điều này đòi hỏi phân tích trước khi coi một đề xuất là phần đã được chấp thuận trong phạm vi công việc. [IIBA — Assess Requirement and Design Changes](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=40)

## 2. Phân tích tác động khác với liệt kê tài liệu cần sửa

Một danh sách “sửa BPMN, sửa bảng quyết định, sửa API, sửa kiểm thử” cho biết nơi có thể phải làm việc. Nó chưa giải thích:

- Hành vi nghiệp vụ sẽ khác thế nào.
- Người hoặc hệ thống nào nhận thêm trách nhiệm.
- Quy tắc nào bị giữ nguyên, bị sửa hoặc bị vi phạm bởi đề xuất.
- Dữ liệu nào cần thêm và dữ liệu lịch sử sẽ được hiểu ra sao.
- Lợi ích dự kiến đến từ cơ chế nào.
- Điều kiện nào chưa có bằng chứng để kết luận.

Vì vậy, mỗi tác động nên được viết thành một lập luận ngắn:

**Thay đổi cụ thể → tài sản hoặc bên chịu ảnh hưởng → hành vi/hệ quả → bằng chứng hoặc thông tin cần xác nhận → cách xử lý đề xuất.**

Ví dụ giả lập:

> Đề xuất chọn cấp trước khi xác nhận đủ chứng từ làm xuất hiện phân công cho hồ sơ chưa đủ điều kiện. Điều này trái thứ tự kiểm soát đã cho và có thể tạo công việc xử lý lại. Cần giữ bước kiểm tra chứng từ trước chọn cấp trong phương án tuân thủ quy tắc hiện tại; chưa có dữ liệu để định lượng số phút tăng hoặc giảm.

Cách viết này có thể được đánh giá và phản biện. Câu “ảnh hưởng quy trình, mức độ cao” đơn lẻ chưa đủ căn cứ.

### 2.1. Ba phạm vi thời gian

| Phạm vi | Cần xem xét điều gì? | Ví dụ giả lập |
|---|---|---|
| Khi chuẩn bị và triển khai | Công việc bổ sung, phụ thuộc triển khai, dữ liệu và đào tạo cần thiết | Cập nhật mô hình và xác minh các bên dùng cùng phiên bản |
| Trong giai đoạn chuyển tiếp | Hồ sơ đang chạy, phiên bản cũ/mới, sự kiện đến muộn | Một hồ sơ đã phân công trước khi cơ chế ghi nhận mới được bật |
| Khi vận hành ổn định | Hành vi, trách nhiệm và kết quả dài hạn | Báo cáo có đủ dữ liệu để tính sai cấp lần đầu |

Chỉ nhìn trạng thái cuối có thể bỏ sót hồ sơ đang xử lý. Chỉ nhìn chi phí triển khai có thể bỏ sót công việc vận hành phát sinh sau đó.

### 2.2. Ba mức độ chắc chắn

Có thể dùng cách phân biệt sau trong hồ sơ:

- **Đã xác nhận:** có quy tắc, dữ kiện hoặc bằng chứng cụ thể.
- **Hệ quả suy ra:** lập luận từ điều kiện đã biết, kèm cơ chế giải thích.
- **Chưa biết hoặc giả định:** cần xác minh; chưa dùng làm kết luận chắc chắn.

Ví dụ: “hồ sơ thiếu chứng từ chưa được chọn cấp” là quy tắc đã cho trong tình huống phê duyệt. “Chọn cấp sớm có thể tăng chuyển lại” là khả năng cần kiểm chứng về tần suất và quy mô. “Giảm 30% thời gian chờ” sẽ là một con số không có căn cứ nếu chưa có dữ liệu, mô hình hoặc thỏa thuận mục tiêu.

## 3. Xác định đúng thay đổi trước khi phân tích

### 3.1. Lập mô tả chênh lệch

Một đề nghị thay đổi tối thiểu cần làm rõ:

| Thành phần | Câu hỏi |
|---|---|
| Vấn đề hoặc cơ hội | Vì sao có đề nghị; ai đang gặp khó khăn gì? |
| Nguồn đề nghị | Ai nêu; nguồn nào xác nhận dữ kiện? |
| Hiện trạng làm căn cứ | Quy tắc, phiên bản hoặc hành vi nào đang được đối chiếu? |
| Nội dung đề xuất | Điều kiện, bước, dữ liệu hoặc kết quả nào sẽ đổi? |
| Phạm vi | Quy trình, đối tượng, hệ thống và nhóm giao dịch nào liên quan? |
| Mục tiêu kỳ vọng | Kết quả nào muốn cải thiện; bằng cách nào? |
| Ràng buộc | Những điều kiện đã được xác nhận phải tiếp tục đáp ứng? |
| Phần còn mở | Câu hỏi nào chưa được trả lời, ai cần làm rõ? |

Nếu đề nghị chỉ là “làm nhanh hơn”, BA có thể tiếp tục khảo sát điểm chờ và nguồn dữ liệu, nhưng chưa nên tự chọn một bước để bỏ.

### 3.2. Đừng trộn ba hiện trạng khác nhau

Trong thực tế có thể tồn tại:

1. Yêu cầu đã được xác nhận.
2. Tài liệu hoặc mô hình đang được lưu.
3. Hành vi hệ thống và người dùng thực sự đang thực hiện.

Ba thứ này có thể không khớp. Nếu phần mềm chọn sai cấp, hành vi đó không tự trở thành quy tắc đúng. Nếu một tài liệu cũ chưa cập nhật, nó cũng không tự phủ nhận quyết định mới đã có căn cứ.

Hồ sơ phân tích cần chỉ rõ nguồn dùng làm căn cứ và ghi sai lệch quan sát được. Khi chưa biết đâu là nguồn có thẩm quyền, ghi rõ cần xác nhận thay vì âm thầm chọn một bản thuận tiện.

### 3.3. Phân biệt vấn đề với giải pháp được nêu sẵn

“Thời gian chờ dài” là vấn đề cần tìm nguyên nhân. “Chọn cấp trước khi đủ chứng từ” là một giải pháp được đề xuất. Các nguyên nhân có thể nằm ở chất lượng đầu vào, cách phân công, tải công việc hoặc dữ liệu ghi nhận; chưa có bằng chứng thì không chọn một nguyên nhân làm sự thật.

BA nên giữ liên hệ giữa vấn đề và các phương án. Nếu phương án gây xung đột với quy tắc hiện tại, vẫn có thể tìm cách khác phục vụ mục tiêu mà giữ điều kiện đã xác nhận.

## 4. Bốn góc nhìn tác động liên kết với nhau

### 4.1. Mục tiêu: thay đổi có giúp đạt kết quả mong muốn không?

Hỏi theo ba lớp:

1. **Kết quả:** người dùng hoặc tổ chức muốn đạt điều gì?
2. **Cơ chế:** thay đổi dự kiến tạo kết quả đó bằng cách nào?
3. **Bằng chứng:** dữ liệu nào sẽ cho biết kết quả đã xuất hiện?

Ví dụ giả lập: thêm một nút “xem tiến độ” là đầu ra sản phẩm. Giảm nhu cầu hỏi thủ công hoặc giúp người dùng biết hồ sơ đang ở đâu có thể là kết quả mong muốn. Số lượt bấm nút chưa tự chứng minh thời gian xử lý đã giảm.

Khi phân tích, cần xem:

- Mục tiêu có còn phù hợp với nhu cầu ban đầu không?
- Phương án có làm tốt một phép đo nhưng làm xấu một kết quả khác không?
- Có chuyển công việc chờ từ một nhóm sang nhóm khác không?
- Có đủ dữ liệu để phân biệt cải thiện thực với thay đổi cách ghi nhận không?
- Mức cải thiện là kỳ vọng, mục tiêu đã thống nhất hay kết quả quan sát?

Không tự điền SLA hoặc một tỷ lệ đích. Nếu chưa có mục tiêu định lượng, ghi nhu cầu xác nhận mục tiêu và trước mắt mô tả cơ chế, rủi ro, nguồn đo.

### 4.2. Quy trình: việc gì, ai làm và khi nào?

Tác động quy trình không chỉ là số bước tăng hoặc giảm. Cần xem:

- Sự kiện bắt đầu và điều kiện kết thúc.
- Thứ tự kiểm tra và điều kiện đi qua từng bước.
- Vai trò nhận công việc và quyền thực hiện.
- Nhánh trả bổ sung, từ chối, lỗi và xử lý lại.
- Công việc chờ giữa các vai trò hoặc hệ thống.
- Hồ sơ đang mở tại lúc chuyển đổi.
- Hướng dẫn vận hành và cách xử lý tình huống chưa có dữ liệu.

BPMN có thể giúp biểu diễn luồng và trách nhiệm. Tuy nhiên, vẽ lại sơ đồ chưa đủ: điều kiện trên luồng phải nhất quán với quy tắc và dữ liệu được dùng để quyết định.

### 4.3. Dữ liệu: có đủ dữ kiện đáng tin cho hành vi mới không?

Xem cả dữ liệu dùng để vận hành và dữ liệu dùng để chứng minh kết quả:

| Khía cạnh | Câu hỏi thực hành |
|---|---|
| Nghĩa | Trường dữ liệu có nghĩa gì; có bị dùng khác nhau giữa các hệ thống không? |
| Miền giá trị | Đơn vị, kiểu, ranh giới và tính hợp lệ đã rõ chưa? |
| Nguồn | Ai hoặc hệ thống nào cung cấp và xác nhận? |
| Thời điểm | Giá trị được ghi lúc nào; có thể thay đổi sau đó không? |
| Định danh | Khóa nào gắn dữ kiện với đúng hồ sơ hoặc sự kiện? |
| Chất lượng | Thiếu, trùng, mâu thuẫn hoặc đến muộn được nhận biết ra sao? |
| Lịch sử | Có tái dựng được dữ kiện và quyết định tại thời điểm trước không? |
| Sử dụng | API, báo cáo, đối soát và kiểm thử nào đang phụ thuộc? |

Một trường mới trong giao diện không bảo đảm nguồn dữ liệu mới đã sẵn sàng. Một trường hiện có trong cơ sở dữ liệu cũng chưa bảo đảm đủ tin cậy cho quyết định nghiệp vụ.

### 4.4. Quyết định: điều kiện và kết quả nào thay đổi?

Trong bài này, “quyết định” có hai nghĩa cần phân biệt:

- **Quyết định nghiệp vụ:** chẳng hạn hồ sơ thuộc cấp duyệt nào.
- **Quyết định xử lý thay đổi:** chấp thuận, điều chỉnh, hoãn hoặc không thực hiện đề xuất theo thẩm quyền.

Phân tích logic nghiệp vụ bằng bảng quyết định hoặc mô hình DMN không tự cho BA quyền phê duyệt việc thay đổi logic đó.

Với mỗi quyết định nghiệp vụ, hãy làm rõ đầu vào, điều kiện tiên quyết, quy tắc, đầu ra, ngoại lệ và nguồn có thẩm quyền. Khi một đầu vào đổi nghĩa hoặc không còn được xác nhận, tác động có thể lan đến mọi quyết định phụ thuộc vào nó.

## 5. Dùng ma trận tác động để tránh bỏ sót

Ma trận không thay thế suy luận; nó buộc người phân tích nhìn cùng một thay đổi qua các loại tài sản và bên liên quan khác nhau. Một hàng nên mô tả một tác động có thể kiểm tra được, không gom toàn bộ hệ thống vào một nhãn “cao”.

| Hạng mục | Hiện trạng làm căn cứ | Thay đổi đề xuất | Tác động hoặc rủi ro | Bằng chứng cần có | Người cần xác nhận |
|---|---|---|---|---|---|
| Mục tiêu | Kết quả đang theo dõi và lý do | Kết quả mong muốn | Có thể đạt một mục tiêu nhưng làm xấu kiểm soát khác | Định nghĩa kết quả, dữ liệu trước/sau | Chủ sở hữu mục tiêu |
| Quy trình | Bước, điều kiện, vai trò | Bước hoặc thứ tự mới | Bỏ kiểm soát, phát sinh chờ, đổi trách nhiệm | BPMN, hướng dẫn, quan sát | Chủ quy trình và vận hành |
| Dữ liệu | Trường, nguồn, mốc thời gian | Thêm, đổi nghĩa hoặc đổi nguồn | Thiếu, trùng, không so sánh được lịch sử | Từ điển dữ liệu, mẫu sự kiện, truy vấn | Chủ dữ liệu và hệ thống |
| Quyết định | Điều kiện và đầu ra | Quy tắc hoặc ngưỡng mới | Chọn sai cấp, sai trạng thái, thiếu ngoại lệ | Bảng quyết định, ca kiểm thử | Chủ quy tắc hoặc vai trò có thẩm quyền |
| Con người | Vai trò, kỹ năng, tải hiện tại | Công việc hoặc quyền mới | Chuyển gánh nặng, cần đào tạo, không đủ quyền | RACI thực tế, phỏng vấn, bằng chứng giao việc | Quản lý và người thực thi |
| Công nghệ | Tích hợp, phiên bản, giới hạn | Thay đổi cấu hình hoặc giao diện | Dữ liệu không đồng bộ, lỗi tương thích | Hợp đồng API, log, kiểm thử | Chủ hệ thống |
| Kiểm soát | Bằng chứng, kiểm tra, đối soát | Cách kiểm soát mới | Không phát hiện lỗi hoặc khó điều tra | Kết quả kiểm soát, lịch sử thay đổi | Kiểm soát/tuân thủ |
| Vận hành sau thay đổi | Cách hỗ trợ và báo cáo | Chỉ số hoặc tuyến xử lý mới | Vấn đề không có người tiếp nhận | Hướng dẫn, luồng sự cố, định nghĩa KPI | Chủ vận hành |

Một ô có thể ghi “chưa biết” thay vì phỏng đoán. Chẳng hạn chưa có dữ kiện về khả năng ghi nhận thời điểm người nhận bắt đầu xử lý thì chưa thể kết luận thời gian chờ sẽ giảm. Ghi khoảng trống giúp quyết định đúng mức độ chắc chắn.

### 5.1. Phân loại mức độ tác động

Một tổ chức có thể dùng thang điểm riêng, nhưng BA nên giữ ý nghĩa của điểm. Có thể phân loại định tính:

- **Thấp:** thay đổi không làm đổi hành vi, dữ liệu hoặc trách nhiệm ngoài phạm vi nhỏ đã xác minh.
- **Trung bình:** có phụ thuộc hoặc nhóm người/hệ thống cần phối hợp, nhưng có thể kiểm soát trong kế hoạch đã biết.
- **Cao:** đổi quy tắc, ranh giới trách nhiệm, dữ liệu lịch sử, kiểm soát, hệ thống tích hợp hoặc phạm vi lớn.
- **Chưa phân loại:** thiếu thông tin quan trọng; chưa nên gán mức thấp chỉ vì chưa thấy lỗi.

Nếu dùng một điểm số, cần lưu tiêu chí, người chấm và thông tin tại thời điểm chấm. “Cao” là tín hiệu cần quản trị kỹ hơn, không tự có nghĩa là đề xuất bị từ chối.

### 5.2. Truy vết hai chiều

IREB định nghĩa truy vết là khả năng thiết lập quan hệ giữa các sản phẩm công việc, lần ngược về nguồn, tiến tới thiết kế/mã/kiểm thử và nối với yêu cầu phụ thuộc. [IREB — CPRE Glossary, Traceability](https://cpre.ireb.org/en/downloads-and-resources/glossary)

Áp dụng cho phân tích tác động:

- Từ đề nghị thay đổi lần ngược tới vấn đề, mục tiêu, nguồn và căn cứ.
- Từ yêu cầu bị thay đổi tiến tới BPMN/DMN, thiết kế, API, dữ liệu, kiểm thử và hướng dẫn.
- Từ một tài sản bị ảnh hưởng lần ngược lại các yêu cầu khác cùng dùng nó.
- Từ quyết định chấp thuận tiến tới phiên bản được triển khai và bằng chứng sau triển khai.

Mỗi liên kết cần có loại quan hệ. “Liên quan” quá mơ hồ để biết tài sản phụ thuộc, bị thay thế hay chỉ tham khảo. Có thể ghi các loại như “thực hiện”, “kiểm chứng”, “cung cấp dữ liệu”, “phụ thuộc”, “thay thế”, “tham chiếu”, miễn là định nghĩa trong cách quản lý của tổ chức.

## 6. Ví dụ chính: phân tích đề nghị thay đổi quy trình phê duyệt chi phí

### 6.1. Dữ kiện đã xác nhận trong tình huống

Đây là bộ dữ kiện giả lập dùng trong bài:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ:
   - **Dưới 20.000.000 đồng:** trưởng bộ phận duyệt.
   - **Từ 20.000.000 đồng, gồm đúng ngưỡng:** giám đốc duyệt.
4. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Tình huống không cung cấp danh mục chứng từ cụ thể, SLA, mục tiêu định lượng, ngày hiệu lực hay thẩm quyền thay đổi quy tắc. Không tự điền các phần đó.

Mã dưới đây chỉ minh họa cách truy vết:

| Mã | Nội dung |
|---|---|
| EXP-VAL-01 | Kiểm tra số tiền là số nguyên dương trước khi xét điều kiện tiếp theo |
| EXP-DOC-01 | Với tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp |
| EXP-ROUTE-01 | Chọn trưởng bộ phận hoặc giám đốc theo ngưỡng đã cho khi phiếu hợp lệ và đủ chứng từ |
| EXP-MET-01 | Ghi sự kiện cần thiết để đo thời gian chờ và sai cấp |

### 6.2. Đề nghị thay đổi giả lập

Giả sử nhóm vận hành nêu: “Để giảm thời gian chờ, hãy gửi phiếu tới một cấp duyệt ngay khi nhập số tiền; kiểm tra chứng từ sau đó.” Đây là một **đề xuất**, chưa phải quy tắc mới.

Phân tích bước đầu:

- Mục tiêu được nêu là giảm thời gian chờ, nhưng chưa có định nghĩa mốc bắt đầu/kết thúc hay mục tiêu cụ thể.
- Đề xuất đổi thứ tự giữa kiểm tra chứng từ và chọn cấp.
- Quy tắc đã cho yêu cầu phiếu thiếu chứng từ phải trả bổ sung trước khi chọn cấp.
- Có thể phát sinh phân công và công việc xử lý cho hồ sơ chưa đủ điều kiện.
- Chưa biết cấp nhận sớm sẽ làm gì khi hồ sơ bị trả, ai chịu trách nhiệm và dữ liệu nào ghi nhận việc chuyển lại.
- Nếu vẫn muốn xem xét, cần tìm phương án khác phục vụ mục tiêu mà giữ điều kiện đã xác nhận hoặc có quyết định thay đổi quy tắc theo thẩm quyền.

Kết luận tạm thời không phải “đề xuất bị cấm” theo một chính sách không được nêu. Kết luận là **đề xuất hiện xung đột với quy tắc nghiệp vụ đã cho và cần được xem xét ở cấp quyết định phù hợp trước khi triển khai**.

### 6.3. Ma trận cho đề nghị phê duyệt

| Góc nhìn | Tác động của đề xuất gửi sớm | Câu hỏi/bằng chứng cần làm rõ |
|---|---|---|
| Mục tiêu | Có thể rút ngắn thời điểm phân công nhưng chưa chắc rút ngắn thời điểm xử lý hoàn tất | Thời gian chờ đo từ đâu đến đâu; mục tiêu nào được chấp thuận? |
| Quy trình | Đổi thứ tự, khiến phiếu thiếu chứng từ có thể đi vào nhánh chọn cấp | Có còn bảo toàn điều kiện trả bổ sung trước chọn cấp không? Nếu không, ai quyết định thay đổi? |
| Dữ liệu | Cần ghi tình trạng chứng từ tại lúc phân công và các lần chuyển lại | Có sự kiện phân công, trả bổ sung, bắt đầu xử lý và chuyển cấp đủ tin cậy không? |
| Quyết định | Cấp có thể được chọn khi điều kiện tiên quyết chưa đạt | Bảng quyết định mới là gì; xử lý số tiền không hợp lệ ra sao? |
| Vai trò | Cấp duyệt nhận hồ sơ chưa đủ dữ kiện, có thể phải phân loại hoặc trả lại | Quyền và trách nhiệm của người nhận được xác nhận chưa? |
| Đo lường | Có nguy cơ làm thay đổi mẫu số tỷ lệ sai cấp và mốc thời gian chờ | Định nghĩa trước và sau thay đổi có so sánh được không? |
| Kiểm soát | Việc trả bổ sung trước chọn cấp bị suy yếu hoặc biến thành xử lý ngoại lệ | Kiểm soát nào phát hiện hồ sơ thiếu chứng từ đã bị chọn cấp? |

Đây là phân tích tác động của một đề xuất, chưa phải kế hoạch triển khai. Một quyết định có thể yêu cầu nghiên cứu phương án khác, thử nghiệm có kiểm soát hoặc giữ nguyên hiện trạng.

### 6.4. Trường hợp thay đổi có thể phù hợp hơn

Một đề nghị khác là hiển thị sớm cho người nộp biết phiếu đang thiếu chứng từ, nhưng không gửi tới cấp duyệt trước khi đủ. Tác động có thể nhỏ hơn:

- Mục tiêu cải thiện phản hồi sớm được giữ ở giao diện hoặc luồng thông báo.
- Điều kiện trả bổ sung trước chọn cấp vẫn được bảo toàn.
- Dữ liệu cần ghi việc thông báo, không nhất thiết đổi người nhận công việc.
- Cần kiểm tra quyền xem thông tin và cách tránh gửi dữ liệu nhạy cảm sai người.

Không kết luận phương án này chắc chắn tốt hơn nếu chưa biết nhu cầu, chi phí và cách đo. Điểm cần học là phân tích mục tiêu giúp tìm nhiều cách giải quyết thay vì mặc nhiên chấp nhận giải pháp đầu tiên.

## 7. Phân tích phép đo bị ảnh hưởng

### 7.1. Định nghĩa tỷ lệ sai cấp lần đầu

Để đánh giá định tuyến trong tình huống đã cho, dùng định nghĩa:

- **Mẫu số:** phiếu có số tiền là số nguyên dương, đã xác nhận đủ chứng từ và xác minh được cấp thực tế được giao lần đầu.
- **Tử số:** các phiếu trong mẫu số có cấp giao lần đầu khác cấp đúng theo quy tắc.
- Giữ lỗi lần đầu ngay cả khi sau đó chuyển lại đúng cấp.
- Phiếu số tiền không hợp lệ hoặc thiếu chứng từ nhưng đã bị chọn cấp là vi phạm điều kiện đầu vào/định tuyến; báo riêng.
- Mẫu số bằng 0 không phải tỷ lệ sai 0%.

Nếu đề xuất thay đổi điều kiện đưa vào mẫu số, số liệu trước và sau có thể không còn so sánh trực tiếp. Hồ sơ thay đổi phải ghi phiên bản định nghĩa, không chỉ ghi tên báo cáo “tỷ lệ sai cấp”.

### 7.2. Định nghĩa thời gian chờ

Với phép đo thời gian chờ đã được xác định trong bài:

**Thời gian chờ đã hoàn tất = thời điểm người nhận lần đầu bắt đầu xử lý − thời điểm phân công lần đầu.**

Phân biệt:

- Hồ sơ có đủ hai mốc: tính thời gian chờ hoàn tất.
- Hồ sơ đã xác nhận chưa bắt đầu tại thời điểm chốt: báo tuổi chờ đang mở.
- Hồ sơ chưa xác minh được có bắt đầu hay chưa: báo chưa xác định, không gán 0 và không tự xếp vào đang mở.
- Người nhận sai cấp bắt đầu xử lý vẫn là mốc của người nhận lần đầu; không thay bằng thời điểm đúng cấp bắt đầu.

Nếu đề xuất thay đổi cách phát sinh sự kiện, cần đánh giá khả năng so sánh với dữ liệu lịch sử. Không suy ra SLA hay mục tiêu đạt/không đạt nếu tình huống không cung cấp.

### 7.3. Bộ dữ liệu kiểm tra tác động

Có thể xây dựng ca kiểm thử biên, độc lập với dữ liệu vận hành:

- Số tiền 19.999.999 đồng, đủ chứng từ → trưởng bộ phận.
- Số tiền 20.000.000 đồng, đủ chứng từ → giám đốc.
- Số tiền 20.000.001 đồng, đủ chứng từ → giám đốc.
- Số tiền 20.000.000 đồng, thiếu chứng từ → trả bổ sung trước chọn cấp.
- Số tiền 0 đồng hoặc số không nguyên → không đạt bước kiểm tra số tiền.

Các ca này giúp phát hiện tác động lên DMN, BPMN, mã và báo cáo. Chúng không tự quyết định hệ thống phải hiển thị thông báo nào hoặc giữ dữ liệu trong bao lâu.

### 7.4. Ví dụ số liệu để kiểm tra định nghĩa

Giả sử thời điểm chốt là 10:00 và dữ kiện giả lập gồm:

| Mã | Số tiền | Chứng từ | Cấp giao lần đầu | Mốc phân công | Mốc bắt đầu |
|---|---:|---|---|---|---|
| P01 | 19.999.999 | Đủ | Trưởng bộ phận | 09:00 | 09:06 |
| P02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:04 |
| P03 | 25.000.000 | Thiếu | Giám đốc | 09:10 | 09:15 |
| P04 | 0 | Đủ | Trưởng bộ phận | 09:15 | 09:20 |
| P05 | 30.000.000 | Đủ | Giám đốc | 09:20 | Chưa bắt đầu tại 10:00 |
| P06 | 5.000.000 | Đủ | Trưởng bộ phận | 09:30 | Chưa xác minh |

P02 được chuyển sang giám đốc lúc 09:10 và giám đốc bắt đầu lúc 09:18.

- Mẫu số tỷ lệ sai cấp lần đầu: P01, P02, P05, P06 = 4.
- Tử số: P02 = 1 vì 20.000.000 đồng phải tới giám đốc.
- Tỷ lệ sai cấp lần đầu: 1/4 = **25%**.
- P03 báo riêng vì thiếu chứng từ nhưng đã được chọn cấp.
- P04 báo riêng vì số tiền không phải số nguyên dương.
- Thời gian chờ hoàn tất: P01 = 6 phút; P02 = 4 phút.
- P05 có tuổi chờ đang mở 40 phút tại 10:00.
- P06 chưa xác định.
- Trung bình của hai khoảng chờ hoàn tất là 5 phút.
- Mốc 09:18 của giám đốc không xóa mốc 09:04 của người nhận lần đầu cho phép đo đã định nghĩa.

Phân tích tác động phải giữ nguyên ý nghĩa các nhóm này nếu đề xuất thay đổi cách phân công. Nếu sau thay đổi hệ thống chỉ ghi thời điểm đúng cấp bắt đầu, việc so sánh với phép đo cũ cần được đánh dấu là hạn chế.

## 8. Đào sâu tác động dữ liệu và quyết định

### 8.1. Thay đổi nghĩa dữ liệu có thể lớn hơn đổi cấu trúc

Nếu một trường “đã phân công” trước đây có nghĩa hồ sơ đủ điều kiện đã được chuyển đến cấp duyệt, nhưng sau thay đổi có nghĩa hệ thống mới dự đoán một cấp tương lai, tên trường giữ nguyên mà nghĩa đã đổi.

Tác động cần xem:

- Báo cáo cũ có tiếp tục hiểu nó như phân công thực tế không?
- Tích hợp có phát sinh tác vụ cho người nhận không?
- Thời gian chờ có bắt đầu tính quá sớm không?
- Điều tra một hồ sơ có phân biệt dự đoán và thực hiện không?
- Dữ liệu lịch sử và mới có cần cách diễn giải khác nhau không?

Có thể cần dữ kiện hoặc sự kiện riêng cho “kết quả dự kiến” và “phân công thực tế”, nhưng đây là phương án thiết kế cần xác nhận, không phải kết luận bắt buộc cho mọi hệ thống.

### 8.2. Kiểm tra quan hệ dữ liệu – quy tắc

Một quyết định có thể đúng theo bảng nhưng sai do dữ liệu đầu vào sai hoặc bị hiểu khác. Với phê duyệt chi phí:

- “Số tiền” phải được hiểu cùng đơn vị và điều kiện số nguyên dương.
- “Đủ chứng từ” cần nguồn xác nhận.
- “Cấp giao lần đầu” phải là dữ kiện thực tế, không phải kết quả dự kiến.
- “Bắt đầu xử lý” cần sự kiện đủ tin cậy, không tự đồng nhất với mở màn hình.
- Phiên bản quy tắc cần gắn với phạm vi áp dụng để đánh giá đúng/sai.

Nếu đổi nguồn xác nhận chứng từ từ người kiểm tra sang một hệ thống, không chỉ có tác động API. Cần kiểm tra ý nghĩa kết quả, trách nhiệm xác nhận, lỗi đồng bộ và cách xử lý khi nguồn không trả lời.

### 8.3. Không sửa lịch sử để làm đẹp kết quả

Sau thay đổi, nhóm có thể muốn tính lại các hồ sơ cũ theo quy tắc mới. Việc phân tích lại phục vụ học tập có thể hữu ích nếu được gắn nhãn đúng, nhưng không được nhầm với quyết định thực tế tại thời điểm đó.

Nên phân biệt:

- Kết quả thực tế đã ghi nhận.
- Đánh giá đúng/sai theo phiên bản đã áp dụng khi giao dịch xảy ra.
- Kết quả giả lập nếu quy tắc mới được áp dụng.
- Thông tin điều chỉnh hoặc bổ sung có dấu vết.

Một báo cáo mô phỏng không chứng minh hệ thống đã hành xử như vậy trong quá khứ. Cần giữ được căn cứ cho các cách diễn giải khác nhau.

### 8.4. Quyết định nghiệp vụ và hệ thống thực thi

Khi quy tắc thay đổi, hỏi ai quản lý quy tắc, ai gọi quyết định, ai nhận đầu ra và ai thực hiện hành động. Ví dụ:

- Ứng dụng tiếp nhận thu thập số tiền và trạng thái chứng từ.
- Một thành phần đưa ra cấp duyệt theo dữ kiện.
- Một thành phần phân công tạo công việc.
- Báo cáo sử dụng sự kiện phân công và bắt đầu xử lý.

Đây là cách chia trách nhiệm giả lập để phân tích, không khẳng định kiến trúc thực tế của tình huống. Trong dự án thật, cần xác nhận ranh giới hệ thống.

Nếu chỉ sửa bảng quyết định nhưng ứng dụng gọi vẫn bỏ qua kiểm tra điều kiện tiên quyết, hành vi tổng thể có thể vẫn sai. Vì thế, phạm vi kiểm thử phải bao phủ luồng xuyên hệ thống phù hợp, không chỉ một hàm tính cấp.

## 9. Các ví dụ độc lập về tác động dữ liệu

### 9.1. Hoàn tiền: không đổi số lần truyền thành số khoản nghiệp vụ

**Dữ kiện giả lập độc lập:** đơn hàng 900.000 đồng có hai khoản hoàn 300.000 đồng và 200.000 đồng; yêu cầu thứ hai gửi trùng.

- Tổng hoàn tiền duy nhất: **300.000 + 200.000 = 500.000 đồng**.
- Số tiền còn lại: **900.000 − 500.000 = 400.000 đồng**.
- Lần gửi trùng không tạo thêm một khoản hoàn tiền.

Giả sử có đề xuất thay cơ chế tiếp nhận hoàn tiền. Phân tích tác động phải xem:

| Góc nhìn | Nội dung cần bảo toàn hoặc xác nhận |
|---|---|
| Mục tiêu | Ghi nhận đúng số khoản hoàn và số tiền còn lại |
| Quy trình | Phân biệt yêu cầu mới với truyền lại; xác định cách xử lý trường hợp không chắc chắn |
| Dữ liệu | Nhận diện khoản nghiệp vụ, lần truyền và dấu vết xử lý |
| Quyết định | Khi nào ghi nhận khoản hoàn, khi nào nhận biết đã xử lý |
| Đối soát | Tổng duy nhất 500.000 đồng; không cộng trùng lần truyền |
| Kiểm thử | Gửi một lần, truyền lặp và kiểm tra kết quả không tạo khoản thứ ba |

Tình huống chưa cho biết cơ chế kỹ thuật nhận diện trùng. BA không tự đặt tên khóa hoặc quy tắc tạo khóa thành dữ kiện đã được xác nhận. Thay cơ chế kỹ thuật vẫn phải làm rõ cách giữ tính đúng đắn nghiệp vụ.

Không dùng ngưỡng phê duyệt chi phí để quyết định việc hoàn tiền; đây là hai tình huống độc lập.

### 9.2. API giao hàng: thứ tự tiếp nhận khác thứ tự nghiệp vụ

**Dữ kiện giả lập độc lập:** sự kiện API giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo **mã vận đơn + mã sự kiện**.

Giả sử đề xuất mới là “lấy sự kiện đến cuối làm trạng thái cuối”. Phân tích cho thấy:

- Do sự kiện có thể đến sai thứ tự, thời điểm nhận cuối không tự chứng minh trạng thái nghiệp vụ mới nhất.
- Cặp mã vận đơn + mã sự kiện giúp nhận diện và đối soát sự kiện, nhưng không tự chứng minh tập dữ liệu đầy đủ.
- Sự kiện thiếu cần được phân biệt với việc không có sự kiện trong nghiệp vụ.
- Phải làm rõ quy tắc xác định trạng thái, nguồn đối chiếu và trách nhiệm xử lý chênh lệch.
- Không tự đặt một thứ tự trạng thái, thời hạn chờ hay bảo đảm của nhà vận chuyển chưa có dữ kiện.

Nếu thay đổi API hoặc đổi bên cung cấp, tác động có thể lan tới khóa đối soát, ánh xạ trạng thái, nhật ký, cảnh báo, báo cáo, xử lý sự cố và vận đơn đang theo dõi. Không kết luận xong việc chỉ từ kiểm thử “gọi API thành công”.

Một bảng phân loại dữ kiện có thể hữu ích:

| Quan sát | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Cùng mã vận đơn và mã sự kiện xuất hiện lặp | Có lần truyền cần nhận biết/đối soát trùng theo khóa đã cho | Có thêm một sự kiện nghiệp vụ mới |
| Một sự kiện đến sau sự kiện khác | Thứ tự tiếp nhận đã biết | Thứ tự nghiệp vụ tương ứng |
| Không có sự kiện trong dữ liệu nhận | Tập dữ liệu nhận thiếu quan sát đó | Sự kiện chắc chắn không xảy ra |
| Có đủ phản hồi kỹ thuật cho một lần gọi | Lần gọi có phản hồi theo giao thức | Toàn bộ chuỗi sự kiện của vận đơn đã đầy đủ |

Các câu kết luận chỉ có giá trị trong giới hạn dữ kiện quan sát được. Đây là lý do phân tích tác động cần giữ rõ điều đã biết và điều chưa biết.

## 10. Tác động khi so sánh phương án

Phân tích tác động còn dùng khi thay đổi lựa chọn giải pháp hoặc nhà cung cấp. Hai bài toán sau độc lập; không dùng hồ sơ hay điểm của bài này làm dữ liệu cho bài kia.

### 10.1. Fit-Gap: đúng hai phương án CRM

**Ví dụ giả lập.** Bài Fit-Gap so sánh **hai phương án CRM**, gọi là CRM-A và CRM-B. Mục tiêu là hiểu mỗi phương án đáp ứng, cấu hình hoặc cần xử lý chênh lệch với nhu cầu nào. Bài này không cung cấp tính năng đã được chứng minh của một sản phẩm thương mại.

Một thay đổi yêu cầu có thể làm kết quả Fit-Gap đổi. Ví dụ, bổ sung nhu cầu ghi lại lịch sử chuyển phụ trách sẽ tác động tới:

- Mục tiêu kiểm soát việc bàn giao.
- Quy trình đổi người phụ trách và xử lý hồ sơ đang mở.
- Dữ liệu lịch sử, lý do chuyển và mốc thời gian.
- Quyết định ai được chuyển, trong điều kiện nào.
- Khả năng cấu hình hoặc tùy chỉnh của từng phương án.
- Nghiệm thu và chi phí vận hành dữ liệu.

Bảng đánh giá nên phản ánh bằng chứng:

| Nhu cầu | CRM-A | CRM-B | Tác động cần phân tích |
|---|---|---|---|
| Giữ lịch sử chuyển phụ trách | Chưa có bằng chứng | Chưa có bằng chứng | Yêu cầu trình diễn, mẫu dữ liệu và cách truy xuất |
| Áp quyền chuyển theo vai trò | Chưa xác nhận | Chưa xác nhận | Kiểm tra quyền, ngoại lệ và trách nhiệm |
| Dùng dữ liệu cho báo cáo bàn giao | Chưa xác nhận | Chưa xác nhận | Kiểm tra tính đầy đủ và nghĩa trường |

“Chưa có bằng chứng” không đồng nghĩa sản phẩm không hỗ trợ, cũng không đồng nghĩa đáp ứng. BA cần tránh tự điền “Fit” từ lời hứa chung chung. Nếu phát hiện Gap, phân tích cách xử lý và hậu quả trước khi coi phương án là chấp nhận được.

### 10.2. Lựa chọn nhà cung cấp: ba hồ sơ độc lập

**Ví dụ giả lập khác:** có **ba hồ sơ nhà cung cấp** V1, V2, V3. Đây là bài lựa chọn nhà cung cấp, không phải hồ sơ của hai phương án CRM phía trên.

Giả sử bài toán thực tế có một điều kiện bắt buộc được bên có thẩm quyền xác định. Tình huống minh họa không đặt nội dung điều kiện đó.

| Hồ sơ | Bằng chứng đáp ứng điều kiện bắt buộc | Xử lý trước chấm điểm |
|---|---|---|
| V1 | Đã chứng minh theo tiêu chí được xác định | Có thể vào bước chấm điểm các tiêu chí tiếp theo |
| V2 | Chưa chứng minh đủ | Loại khỏi bước chấm điểm tại vòng đánh giá hiện tại |
| V3 | Đã chứng minh theo tiêu chí được xác định | Có thể vào bước chấm điểm các tiêu chí tiếp theo |

Điểm giá hoặc tính năng cao không bù cho việc chưa chứng minh đủ điều kiện bắt buộc. Nếu cơ chế đánh giá cho phép bổ sung, hồ sơ vẫn cần hoàn tất xác minh điều kiện trước khi được chấm điểm; không tự coi đang chờ bổ sung là đã đủ.

Một đề nghị thay đổi tiêu chí đánh giá có thể tác động tới tính so sánh, bằng chứng cần thu thập, công bằng đánh giá và thẩm quyền quyết định. Không tự sửa tiêu chí để giúp một hồ sơ vượt qua vòng điều kiện. Cần phân tích và áp dụng cơ chế thay đổi tiêu chí đã được xác nhận.

Điểm cốt lõi là phân biệt **đủ điều kiện tham gia chấm** với **mức độ tốt theo tiêu chí chấm**. Cả hai đều có thể bị tác động khi yêu cầu thay đổi, nhưng không được gộp thành một phép cộng điểm.

## 11. Từ phân tích sang khuyến nghị có thể quyết định

### 11.1. So sánh phương án cùng một cơ sở

Một hồ sơ tác động nên cân nhắc phương án giữ nguyên khi phù hợp, điều chỉnh đề xuất, triển khai một phần hoặc triển khai toàn bộ. Không phải trường hợp nào cũng cần nhiều phương án, nhưng người quyết định cần hiểu điều gì xảy ra nếu chưa thay đổi.

| Phương án minh họa cho phê duyệt | Khả năng phục vụ mục tiêu | Tác động/rủi ro | Thông tin còn cần |
|---|---|---|---|
| Giữ thứ tự hiện tại, bổ sung quan sát dữ liệu | Giúp xác định đúng điểm chờ trước khi đổi hành vi | Cần công việc thu thập và đối soát | Có nguồn sự kiện đủ tin cậy không? |
| Phản hồi sớm tình trạng thiếu chứng từ, không chọn cấp sớm | Có thể giảm chờ do hồ sơ chưa đầy đủ mà giữ quy tắc hiện tại | Có thể cần thay giao diện/thông báo | Nguồn xác nhận đầy đủ, nhu cầu người dùng |
| Chọn cấp trước khi đủ chứng từ | Đẩy sớm một hành động phân công, chưa chứng minh giảm tổng chờ | Xung đột quy tắc đã cho; có thể gây công việc xử lý lại | Thẩm quyền thay quy tắc, quy trình mới, chi phí và cách đo |

Bảng không tuyên bố phương án nào chắc chắn có hiệu quả. Nó làm rõ khác biệt và điều kiện để đánh giá tiếp.

### 11.2. Ghi rõ loại khuyến nghị

Có thể kết luận:

- Có đủ căn cứ để trình quyết định thực hiện.
- Cần điều chỉnh đề xuất để giữ điều kiện đã xác nhận.
- Cần khảo sát hoặc thử nghiệm thêm trước khi quyết định.
- Chưa phù hợp với mục tiêu hoặc phạm vi hiện tại.
- Chưa đủ thông tin để đưa khuyến nghị có trách nhiệm.

Khuyến nghị nên có lý do, giới hạn và câu hỏi quyết định. Ví dụ:

> Chưa đề nghị triển khai phương án chọn cấp trước kiểm tra chứng từ vì nó thay đổi thứ tự kiểm soát đã cho. Nên xác minh điểm chờ bằng dữ liệu và đánh giá phương án phản hồi sớm, đồng thời xác định thẩm quyền nếu vẫn cần xem xét đổi quy tắc. Chưa có căn cứ ước lượng mức giảm thời gian.

Câu này khác với “không làm được” hoặc “sẽ giảm chờ”. Nó cho biết vì sao và cần gì để tiếp tục.

### 11.3. Mẫu hồ sơ phân tích tác động

Một mẫu gọn có thể gồm:

1. **Định danh:** mã đề nghị, tên, nguồn, ngày ghi nhận, người chủ trì phân tích.
2. **Vấn đề và mục tiêu:** điều muốn cải thiện, người chịu ảnh hưởng, bằng chứng ban đầu.
3. **Căn cứ hiện trạng:** yêu cầu, phiên bản, mô hình, dữ liệu và hành vi quan sát.
4. **Chênh lệch đề xuất:** thêm, bỏ hoặc đổi điều gì; phạm vi áp dụng.
5. **Tác động:** mục tiêu, quy trình, dữ liệu, quyết định, con người, công nghệ và kiểm soát.
6. **Phụ thuộc:** tài sản, bên sử dụng, việc cần phối hợp.
7. **Thông tin chưa biết:** giả định, độ tin cậy, câu hỏi và nguồn cần xác nhận.
8. **Phương án:** lợi ích kỳ vọng, chi phí/rủi ro, điều kiện và giới hạn.
9. **Chuyển tiếp:** hồ sơ đang mở, phiên bản, dữ liệu lịch sử, sự kiện đến muộn.
10. **Nghiệm thu và đo lường:** hành vi cần chứng minh, nguồn bằng chứng, cách diễn giải.
11. **Khuyến nghị:** phương án đề xuất, lý do, điều kiện hoặc việc cần bổ sung.
12. **Quyết định:** ai quyết định, nội dung thực sự được chấp thuận, điều kiện hiệu lực và bằng chứng.

Các trường chưa có thông tin nên ghi rõ tình trạng. Không tự tạo ngày hiệu lực, danh sách chứng từ hay người có quyền quyết định để mẫu trông đầy đủ.

### 11.4. Ước lượng và độ chắc chắn

Phân tích tác động có thể cần ước lượng công sức, chi phí, thời gian, số hồ sơ ảnh hưởng hoặc tải xử lý. Các con số nên gắn với:

- Phạm vi đã tính.
- Nguồn dữ liệu hoặc người ước lượng.
- Giả định sử dụng.
- Khoảng bất định phù hợp.
- Các phụ thuộc có thể làm ước lượng thay đổi.

Không cộng một con số vận hành với một con số kỹ thuật nếu chúng biểu thị hai phạm vi không tương thích. Không xem “chưa ước lượng” là 0 chi phí. Khi chỉ có bằng chứng định tính, hãy nói rõ thay vì gắn một tỷ lệ chính xác giả.

## 12. Thực hiện phân tích theo một luồng làm việc

```mermaid
flowchart TD
    A["Làm rõ vấn đề và chênh lệch đề xuất"] --> B["Xác định nguồn hiện trạng và phạm vi"]
    B --> C["Lần theo mục tiêu, quy trình, dữ liệu, quyết định"]
    C --> D["Kiểm tra phụ thuộc và giai đoạn chuyển tiếp"]
    D --> E["Thu thập bằng chứng; ghi phần chưa biết"]
    E --> F["So sánh phương án và chuẩn bị khuyến nghị"]
    F --> G["Quyết định theo thẩm quyền đã xác định"]
    G --> H{"Nội dung nào được chấp thuận?"}
    H -->|"Thực hiện có điều kiện"| I["Cập nhật yêu cầu, mô hình, triển khai và kiểm thử"]
    H -->|"Cần bổ sung"| E
    H -->|"Không thực hiện/hoãn"| J["Ghi quyết định và căn cứ; giữ trạng thái thực tế"]
    I --> K["Đánh giá hành vi và kết quả sau thay đổi"]
    K --> L["Ghi sai lệch và điều chỉnh theo cơ chế thay đổi"]
```

Không cần chờ mọi thông tin hoàn hảo mới bắt đầu phân tích. Có thể làm rõ độc lập những phần đã biết, đồng thời ghi câu hỏi quan trọng chưa trả lời. Tuy nhiên, một thông tin có thể làm đổi căn bản tính hợp lệ hoặc phạm vi thì phải xuất hiện rõ trước quyết định.

### 12.1. Các bên tham gia theo loại câu hỏi

| Loại câu hỏi | Bên có thể cung cấp thông tin hoặc xác nhận |
|---|---|
| Mục tiêu, giá trị, ưu tiên | Chủ nhu cầu, chủ sản phẩm hoặc vai trò được tổ chức giao |
| Hành vi thực tế và chờ đợi | Người thực thi, vận hành, người dùng |
| Quy tắc và thẩm quyền | Chủ quy tắc, người có thẩm quyền theo cơ chế quản trị |
| Nghĩa và nguồn dữ liệu | Chủ dữ liệu, phân tích dữ liệu, đại diện hệ thống |
| Kiến trúc và tích hợp | Chủ hệ thống, kỹ thuật, đối tác liên quan |
| Nghiệm thu | Người đại diện nhu cầu, kiểm thử, vận hành và bên được giao quyền |
| Nghĩa vụ áp dụng | Bên pháp chế/tuân thủ hoặc quản lý hồ sơ khi thực sự có liên quan |

Bảng là gợi ý tìm đúng loại thông tin. Không phải tổ chức nào cũng có đủ các chức danh này. Cần xác định người thực tế và trách nhiệm thực tế; tránh mời nhiều bên nhưng không ai biết ai quyết định.

### 12.2. Điểm dừng đủ để trình quyết định

Một hồ sơ sẵn sàng trình khi người quyết định hiểu được:

- Đề xuất cụ thể nào đang được xét.
- Nó phục vụ mục tiêu gì và xung đột với ràng buộc nào.
- Tác động chính và các phụ thuộc đã nhận diện.
- Phương án khả thi, thông tin chưa biết và hệ quả của việc chưa thay đổi.
- Điều kiện thực hiện, chuyển tiếp và bằng chứng để xác nhận kết quả.
- Nội dung cần họ quyết định, trong đúng phạm vi quyền của họ.

Sẵn sàng trình không có nghĩa mọi rủi ro bằng 0. Nó có nghĩa giới hạn được nhìn thấy và không có sự chắc chắn giả trong cách trình bày.

## 13. Nghiệm thu và đánh giá sau thay đổi

### 13.1. Tách ba câu hỏi kiểm chứng

1. **Đã triển khai đúng nội dung được chấp thuận chưa?**
2. **Hành vi mới có đáp ứng nhu cầu và giữ điều kiện cần thiết không?**
3. **Kết quả vận hành có cải thiện như kỳ vọng không?**

Một bản phát hành qua kiểm thử kỹ thuật trả lời được một phần câu hỏi đầu. Nó chưa tự chứng minh giá trị sau thay đổi.

Với ví dụ phê duyệt, nghiệm thu cần kiểm chứng thứ tự kiểm tra, các nhánh thiếu chứng từ, ranh giới 20 triệu, cấp nhận thực tế và dữ liệu ghi nhận phép đo. Đánh giá vận hành cần dữ liệu đủ điều kiện và cách diễn giải không làm mất lỗi chuyển sai lần đầu.

### 13.2. Kiểm tra phạm vi chuyển đổi

Trước khi kết luận hoàn tất, hãy đối chiếu:

- Các phiên bản yêu cầu, BPMN/DMN và cấu hình có nhất quán không?
- Những hệ thống phụ thuộc đã chuyển đúng phần được chấp thuận chưa?
- Hồ sơ đang mở được xử lý đúng phương án đã quyết định chưa?
- Dữ liệu lịch sử vẫn giải thích được chứ?
- Kiểm thử có bao phủ lỗi, ngoại lệ và ranh giới quan trọng không?
- Các phép đo có đủ bằng chứng và tách nhóm chưa biết không?

Nếu kho đã ghi “đã triển khai” nhưng một hệ thống còn hành vi cũ, đó là sai lệch phải phản ánh. Không sửa mô tả để làm sai lệch biến mất.

### 13.3. Đánh giá nguyên nhân thay vì chỉ nhìn một tỷ lệ

Tỷ lệ sai cấp có thể giảm vì hệ thống định tuyến tốt hơn, hoặc vì nhóm đưa vào mẫu số đã khác. Thời gian chờ trung bình có thể giảm vì các hồ sơ lâu chưa bắt đầu bị loại khỏi nhóm hoàn tất.

Để kết luận có trách nhiệm:

- Giữ định nghĩa và phạm vi so sánh rõ ràng.
- Tách khoảng chờ hoàn tất, đang mở và chưa xác định.
- Xem quy mô và thành phần dữ liệu.
- Kiểm tra thay đổi ở cách ghi nhận sự kiện.
- Không quy mọi chênh lệch cho đề xuất nếu có nhiều yếu tố cùng thay đổi.
- Ghi giới hạn thay vì phát biểu quan hệ nhân quả vượt bằng chứng.

Nếu kết quả không như kỳ vọng, dùng dữ liệu để tìm nguyên nhân và tạo đề nghị điều chỉnh phù hợp. Không tự coi nghiệm thu trước đó là bằng chứng giá trị luôn được bảo đảm.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Chỉ liệt kê tệp cần sửa | Không thấy hành vi và trách nhiệm đổi thế nào | Mô tả cơ chế tác động và bằng chứng |
| Coi đề nghị là quy tắc mới | Triển khai trước quyết định | Gắn nhãn đề xuất, giữ nguồn và tình trạng |
| Dùng hành vi sai hiện tại làm chuẩn | Hợp thức hóa lỗi | Đối chiếu quy tắc đã xác nhận và ghi sai lệch |
| Tập trung vào “nhanh hơn” mà bỏ điều kiện | Cải thiện một mốc nhưng mất kiểm soát | Kiểm tra mục tiêu cùng ràng buộc |
| Bỏ qua trường hợp đúng 20 triệu | Định tuyến sai ranh giới | Kiểm tra dưới, bằng, trên ngưỡng |
| Dùng cấp cuối cùng tính sai cấp | Che lỗi định tuyến ban đầu | Giữ lịch sử cấp giao lần đầu |
| Coi dữ liệu thiếu là 0 | Báo cáo đẹp giả | Tách chưa xác định và đang mở |
| Cộng lần truyền lặp như nghiệp vụ mới | Hoàn tiền hoặc sự kiện bị đếm trùng | Phân biệt giao dịch/sự kiện với lần truyền |
| Lấy thứ tự nhận làm thứ tự nghiệp vụ | Trạng thái giao hàng sai | Giữ quy tắc và bằng chứng xác định thứ tự |
| Chấm điểm hồ sơ chưa qua điều kiện | Điểm tốt bù sai cho điều kiện bắt buộc | Loại khỏi bước chấm khi chưa chứng minh đủ |
| Chỉ kiểm tra trạng thái cuối | Bỏ sót hồ sơ đang chạy | Phân tích riêng chuyển tiếp |
| Gán “tác động thấp” vì chưa có thông tin | Đánh giá thiếu chắc chắn thành an toàn | Dùng “chưa phân loại”, nêu thông tin cần làm rõ |

## 15. Bài tập tự thực hành

Các tình huống trong phần này đều giả lập. Chưa có dữ kiện về SLA, thẩm quyền cụ thể, danh mục chứng từ hoặc thời điểm hiệu lực ngoài những gì được nêu.

### Bài 1. Viết chênh lệch và ma trận tác động

Quy tắc hiện có:

- Kiểm tra số tiền là số nguyên dương trước.
- Nếu hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp.
- Phiếu hợp lệ, đủ chứng từ dưới 20.000.000 đồng tới trưởng bộ phận; từ 20.000.000 đồng tới giám đốc.

Đề xuất: “Ngay khi người nộp nhập số tiền, tạo công việc cho cấp duyệt; kiểm tra chứng từ sau.”

Yêu cầu:

1. Viết chênh lệch bằng hai câu.
2. Lập ít nhất một tác động cho mỗi góc nhìn: mục tiêu, quy trình, dữ liệu, quyết định.
3. Nêu hai thông tin chưa biết cần xác nhận.
4. Đưa một khuyến nghị có giới hạn, không tự phê duyệt thay đổi quy tắc.

### Bài 2. Phân biệt dữ kiện, suy luận và giả định

Đánh giá các phát biểu:

1. “Đúng 20.000.000 đồng và đủ chứng từ phải chuyển giám đốc.”
2. “Chọn cấp trước khi đủ chứng từ chắc chắn giảm 30% thời gian chờ.”
3. “Ghi thời điểm phân công sớm hơn có thể làm thay đổi nghĩa phép đo thời gian chờ.”
4. “Không thấy sự kiện giao hàng nghĩa là sự kiện chưa xảy ra.”
5. “Một hồ sơ chưa chứng minh đủ điều kiện bắt buộc vẫn có thể thắng nếu giá thấp.”
6. “Yêu cầu hoàn 200.000 đồng gửi lại lần nữa làm tổng hoàn của ca 900.000 đồng thành 700.000 đồng.”

Với mỗi phát biểu, nêu điều gì đúng/sai hoặc chưa có căn cứ và cách viết lại phù hợp.

### Bài 3. Kiểm tra tác động phép đo

Trong một tập dữ liệu giả lập có:

- Tám phiếu có số tiền nguyên dương, chứng từ đã xác nhận đầy đủ và cấp thực tế đầu tiên đã xác minh.
- Hai trong tám phiếu bị giao sai cấp lần đầu; một phiếu đã chuyển lại đúng cấp sau đó.
- Một phiếu khác thiếu chứng từ nhưng đã được chọn cấp.
- Một phiếu khác có số tiền 0 nhưng đã được chọn cấp.
- Trong tám phiếu đủ điều kiện nêu trên, bốn phiếu có thời gian chờ hoàn tất lần lượt 4, 6, 8, 10 phút.
- Hai phiếu đã xác nhận chưa bắt đầu tại thời điểm chốt, có tuổi chờ 20 và 30 phút.
- Hai phiếu chưa xác minh được đã bắt đầu hay chưa.

Yêu cầu:

1. Tính tỷ lệ sai cấp lần đầu.
2. Tính trung bình thời gian chờ cho riêng nhóm hoàn tất.
3. Báo các nhóm dữ liệu còn lại.
4. Giải thích tác động nếu báo cáo mới chỉ dùng cấp cuối cùng hoặc tự gán 0 cho dữ liệu chưa xác định.

### Bài 4. Hai tình huống dữ liệu độc lập

**Hoàn tiền:** đơn hàng 900.000 đồng có hai khoản hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Một thay đổi cơ chế tiếp nhận không còn phân biệt lần truyền lại.

**API giao hàng:** sự kiện có thể sai thứ tự, trùng hoặc thất lạc; đối soát theo mã vận đơn + mã sự kiện. Một đề xuất muốn chỉ lưu sự kiện đến cuối.

Với mỗi tình huống, viết:

- Một tác động tới mục tiêu.
- Một tác động tới dữ liệu/quyết định.
- Một ca kiểm thử hoặc bằng chứng cần thu thập.
- Một điều chưa thể tự kết luận.

Không gộp hai ca và không tự áp khóa đối soát giao hàng sang hoàn tiền.

### Bài 5. Phân biệt hai bài toán lựa chọn

Bạn có hai bộ hồ sơ giả lập:

- Fit-Gap: hai phương án CRM-A và CRM-B.
- Lựa chọn nhà cung cấp: ba hồ sơ V1, V2, V3 độc lập; V1 và V3 đã chứng minh điều kiện bắt buộc, V2 chưa chứng minh đủ.

Đề nghị mới bổ sung một nhu cầu lưu lịch sử chuyển phụ trách trong bài CRM và có người đề nghị vẫn chấm V2 vì giá dự kiến thấp.

Yêu cầu:

1. Nêu việc cần làm để cập nhật Fit-Gap của hai phương án CRM.
2. Nêu cách xử lý V2 trước chấm điểm.
3. Nêu một sai lầm nếu trộn hai bộ hồ sơ.
4. Nêu thông tin cần giữ để quyết định có thể giải thích được sau này.

## 16. Gợi ý tự đối chiếu

### Bài 1

Một cách viết chênh lệch:

> Hiện trạng yêu cầu số tiền nguyên dương và chứng từ đầy đủ trước khi chọn cấp. Đề xuất tạo công việc cho cấp duyệt ngay khi nhập tiền, vì vậy đổi điều kiện và thứ tự dẫn tới phân công.

Tác động cần có:

| Góc nhìn | Nội dung phù hợp |
|---|---|
| Mục tiêu | Chưa có bằng chứng giảm tổng chờ; có thể chỉ đổi mốc phân công |
| Quy trình | Cho phép hồ sơ thiếu chứng từ đi vào nhánh chọn cấp, trái trình tự đã cho |
| Dữ liệu | Cần phân biệt tình trạng chứng từ tại lúc phân công, lịch sử chuyển và mốc bắt đầu |
| Quyết định | Cấp được chọn khi điều kiện tiên quyết chưa đạt; cần kiểm tra cả đầu vào không hợp lệ |

Thông tin chưa biết có thể là nguồn xác nhận đầy đủ chứng từ, định nghĩa mục tiêu, nguồn mốc thời gian hoặc thẩm quyền đổi quy tắc. Không bắt buộc câu trả lời giống hệt danh sách, nhưng cần có liên hệ tới quyết định.

Khuyến nghị có giới hạn:

> Chưa triển khai đề xuất như đang mô tả vì nó xung đột với thứ tự đã cho. Trước hết làm rõ mục tiêu và dữ liệu điểm chờ; đánh giá phương án phản hồi sớm mà không chọn cấp sớm. Nếu vẫn muốn đổi trình tự kiểm soát, cần quyết định đúng thẩm quyền và phân tích đầy đủ chuyển tiếp, trách nhiệm, phép đo.

### Bài 2

1. **Đúng theo quy tắc đã cho**, với điều kiện số tiền là số nguyên dương và phiếu đủ chứng từ. Khi viết đầy đủ cần giữ các điều kiện này.
2. **Không có căn cứ định lượng.** Có thể viết: “Đề xuất nhằm giảm chờ; mức cải thiện chưa được chứng minh và cần định nghĩa, dữ liệu để đánh giá.”
3. **Suy luận hợp lý cần kiểm tra.** Mốc phân công là một thành phần của phép đo, nên đổi cách phát sinh mốc có thể đổi ý nghĩa kết quả.
4. **Suy luận không đủ căn cứ.** Không có dữ liệu nhận không chứng minh sự kiện không xảy ra, vì có khả năng thất lạc.
5. **Sai với nguyên tắc điều kiện bắt buộc đã cho.** Hồ sơ chưa chứng minh đủ phải bị loại khỏi bước chấm điểm ở vòng hiện tại; giá thấp không bù điều kiện.
6. **Sai.** Tổng hoàn duy nhất vẫn là 500.000 đồng, còn 400.000 đồng. Lần truyền lại không tạo khoản nghiệp vụ mới.

### Bài 3

- Tỷ lệ sai cấp lần đầu: **2 / 8 × 100% = 25%**.
- Việc một phiếu được sửa sau đó không làm tử số giảm còn 1.
- Hai phiếu vi phạm điều kiện đầu vào/định tuyến được báo riêng: một phiếu thiếu chứng từ, một phiếu số tiền 0.
- Trung bình chờ của bốn phiếu đã hoàn tất: **(4 + 6 + 8 + 10) / 4 = 7 phút**.
- Hai phiếu đang mở có tuổi chờ 20 và 30 phút; không gộp vào trung bình hoàn tất.
- Hai phiếu chưa xác định cần báo riêng; không gán 0 hoặc tự coi là đang mở.

Nếu chỉ dùng cấp cuối cùng, lỗi ban đầu có thể bị che và tỷ lệ giảm giả tạo. Nếu tự gán 0 cho hai phiếu chưa xác định, một trung bình sai có thể thành 28/6 ≈ 4,67 phút, làm báo cáo có vẻ tốt hơn mà không có bằng chứng tương ứng. Đây là lỗi định nghĩa và xử lý dữ liệu, không phải cải thiện nghiệp vụ.

### Bài 4

**Hoàn tiền:**

- Mục tiêu bị đe dọa là ghi nhận đúng số tiền hoàn duy nhất.
- Không phân biệt truyền lại có thể làm khoản 200.000 bị cộng thêm lần nữa, tạo kết quả sai 700.000 đồng.
- Ca kiểm thử: gửi khoản 200.000 lặp và xác nhận tổng duy nhất vẫn 500.000, còn 400.000.
- Chưa đủ dữ kiện để đặt cơ chế kỹ thuật hoặc tên khóa nhận diện trùng.

**Giao hàng:**

- Mục tiêu bị đe dọa là trạng thái và đối soát đáng tin cậy của vận đơn.
- Chỉ giữ sự kiện đến cuối có thể mất dấu vết và dùng sai thứ tự tiếp nhận làm thứ tự nghiệp vụ.
- Bằng chứng/kiểm thử: nhận một tập sự kiện không theo thứ tự, có lặp theo mã vận đơn + mã sự kiện; kiểm tra vẫn giữ được nhận diện và phát hiện chênh lệch theo quy tắc đã xác nhận.
- Chưa thể tự đặt thứ tự trạng thái, thời hạn phát hiện thiếu hoặc kết luận toàn bộ sự kiện đã đầy đủ.

### Bài 5

1. Cập nhật ma trận nhu cầu cho **hai** CRM, thu thập bằng chứng từng phương án về lịch sử chuyển phụ trách, quyền, dữ liệu và báo cáo; phân loại Fit/Gap/Chưa xác nhận theo cơ chế đang dùng, rồi phân tích cách xử lý Gap.
2. V2 chưa chứng minh đủ điều kiện bắt buộc nên **loại khỏi bước chấm điểm hiện tại**. Nếu được phép bổ sung, phải hoàn tất xác minh trước khi chấm.
3. Không được coi V1/V2/V3 là phiên bản của CRM-A/CRM-B hoặc lấy điểm nhà cung cấp để chứng minh chức năng CRM.
4. Giữ nhu cầu và tiêu chí phiên bản nào, bằng chứng nguồn nào, kết quả điều kiện, kết quả đánh giá, câu hỏi chưa rõ và quyết định thực sự được đưa ra.

## 17. Bảng kiểm trước khi trình phân tích tác động

- Đề nghị được mô tả bằng thay đổi cụ thể, không chỉ bằng mục tiêu chung.
- Hiện trạng có nguồn và phiên bản; sai lệch giữa tài liệu với vận hành được ghi.
- Mục tiêu có cơ chế tạo lợi ích và nguồn đo; kỳ vọng khác với kết quả đã quan sát.
- Quy trình được xem ở thứ tự, điều kiện, trách nhiệm và ngoại lệ.
- Dữ liệu được xem ở nghĩa, nguồn, khóa, chất lượng, thời điểm và lịch sử.
- Quyết định nghiệp vụ được kiểm tra ở đầu vào, điều kiện, ranh giới và đầu ra.
- Phụ thuộc hệ thống, tài liệu, kiểm thử và các bên sử dụng đã được lần theo.
- Giai đoạn chuyển tiếp và hồ sơ đang mở có phương án hoặc câu hỏi rõ ràng.
- Phép đo có mẫu số, mốc thời gian, dữ liệu chưa biết và giới hạn so sánh.
- Thông tin đã xác nhận, suy luận và giả định được phân biệt.
- Khuyến nghị cho biết điều kiện và giới hạn, không tự thay quyền quyết định.
- Hồ sơ ghi rõ nội dung cần quyết định, căn cứ và bằng chứng sau triển khai.

Một phân tích tác động có ích cho phép người khác nhìn thấy đường đi từ thay đổi nhỏ đến hệ quả lớn, hiểu giới hạn dữ kiện và chọn hành động phù hợp. Độ dài hồ sơ không thay thế được sự rõ ràng của các liên hệ đó.

## Tài liệu tham khảo

- [IIBA — The Business Analysis Standard, mục Assess Requirement and Design Changes](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=40): cơ sở về đánh giá hệ quả thay đổi và khuyến nghị xử lý.
- [IREB — CPRE Online Glossary, Traceability](https://cpre.ireb.org/en/downloads-and-resources/glossary): tham chiếu về quan hệ truy vết giữa nguồn, yêu cầu, triển khai, kiểm thử và phụ thuộc.

Các quy trình, bảng và mã trong bài là công cụ học tập giả lập. Khi dùng vào công việc thực tế, cần điền bằng nguồn, thẩm quyền và nghĩa vụ áp dụng của bối cảnh cụ thể.
