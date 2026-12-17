# Lập từ điển dữ liệu và định nghĩa ý nghĩa từng trường thông tin

Một trường có tên `amount`, `status` hoặc `approver` có thể được các nhóm hiểu khác nhau. `amount` tính bằng đồng hay triệu đồng? `status` nói yêu cầu đã được nhận hay giao dịch đã thành công? `approver` là cấp chuẩn, người được giao hay người thực sự quyết định? Nếu những câu hỏi này chưa rõ, cùng một dữ liệu có thể tạo ra yêu cầu, giao tiếp và báo cáo khác nghĩa.

**Từ điển dữ liệu** mô tả ý nghĩa, phạm vi, cách biểu diễn và quy tắc của từng trường hoặc nhóm thông tin. Trong module BUSINESS_ANALYSIS, nó nối glossary, mô hình thông tin, BPMN, DMN, đặc tả, nghiệm thu và đối soát SQL. Mục tiêu không chỉ là liệt kê tên cột, mà giúp người tạo và người sử dụng dữ liệu xác định cùng một nghĩa.

Sau bài học, bạn có thể:

- Viết định nghĩa trường có đối tượng, đơn vị, kiểu và nguồn rõ.
- Phân biệt giá trị thiếu, chưa biết, không áp dụng và dữ liệu không hợp lệ.
- Làm rõ định danh, phạm vi duy nhất, quan hệ và ý nghĩa thời điểm.
- Định nghĩa trường dẫn xuất cùng công thức và điều kiện tính.
- Kiểm tra từ điển bằng dữ liệu mẫu, ca biên và nhu cầu đối soát.

## 1. Từ điển dữ liệu khác danh sách tên cột

Một danh sách như “mã phiếu, số tiền, người duyệt, thời gian” mới chỉ nêu nhãn. Từ điển dùng được phải giúp trả lời:

- Trường mô tả đối tượng hoặc sự kiện nào?
- Một giá trị nói điều gì, khác với trường gần nghĩa ở đâu?
- Ai hoặc nguồn nào tạo và xác nhận?
- Giá trị nào hợp lệ, bắt buộc trong điều kiện nào?
- Đơn vị và định dạng trao đổi là gì?
- Có thể thiếu không, và thiếu có nghĩa gì?
- Giá trị được nhập, nhận từ nguồn khác hay tính ra?
- Trường được dùng để quyết định, nối dữ liệu hoặc tính chỉ số nào?

### Phân biệt các nguồn mô tả thông tin

| Nguồn | Trọng tâm | Ví dụ |
|---|---|---|
| Glossary | Khái niệm có nghĩa gì trong nghiệp vụ? | Cấp duyệt khác người được giao |
| ERD/mô hình thông tin | Những đối tượng liên hệ theo số lượng nào? | Một phiếu có nhiều lượt giao |
| Từ điển dữ liệu | Từng trường biểu diễn ý nghĩa nào và có điều kiện gì? | Thời điểm giao của một lượt, đơn vị/múi giờ và nguồn |
| Bộ quy tắc | Điều kiện dẫn tới kết quả nào? | Từ 20 triệu đồng thuộc giám đốc khi đủ điều kiện |
| Đặc tả giao tiếp | Bên nào truyền trường nào, theo cấu trúc và hành vi nào? | Mã phiếu và sự kiện được gửi từ nguồn sang đích |
| Đặc tả chỉ số | Tập đo, công thức, mốc và cách xử lý thiếu là gì? | Tỷ lệ giao lần đầu sai cấp |

Có thể lưu chúng trong cùng một kho và tham chiếu. Không cần lặp mọi quy tắc ở mọi mục; cần biết nguồn chính và phiên bản đang áp dụng.

## 2. Xác định đối tượng và đơn vị của mỗi dòng trước

Một trường chỉ có nghĩa đầy đủ trong đối tượng hoặc sự kiện nó mô tả. Ví dụ, `created_at` của phiếu khác `received_at` của bản tin, dù cả hai đều là thời điểm.

| Đơn vị dòng | Ví dụ trường liên quan | Điều không được tự suy ra |
|---|---|---|
| Một phiếu | Mã phiếu, dữ kiện đề nghị | Một phiếu chỉ có một lần gửi hoặc một lượt giao |
| Một lượt giao | Mã lượt, phiếu liên quan, người nhận và thời điểm | Mọi lượt đều là lượt đầu hoặc đúng cấp |
| Một sự kiện | Mã sự kiện, đối tượng, loại và thời điểm | Thứ tự dòng là thứ tự nghiệp vụ |
| Một lần nhận | Mã lần nhận, mã yêu cầu và thời điểm nhận | Mỗi lần nhận là một ý định mới |
| Một giao dịch | Mã giao dịch, số tiền, trạng thái | Trạng thái kỹ thuật bất kỳ đều chứng minh kết quả tài chính |

Nếu nguồn hiện tại trộn nhiều đơn vị trong một bảng, phải mô tả cách phân biệt hoặc ghi phát hiện cần làm rõ. Đừng chỉ đổi tên trường để làm cấu trúc có vẻ nhất quán.

Từ điển cũng cần biết trường là giá trị **hiện tại**, giá trị **tại thời điểm một quyết định**, hay một phần **lịch sử**. “Chứng từ hiện đã đủ” chưa chứng minh lúc giao phiếu đã đủ.

## 3. Cấu trúc một mục từ điển

| Thuộc tính | Nội dung cần nêu |
|---|---|
| Mã/tên nghiệp vụ | Tên rõ cho người sử dụng, định danh để tham chiếu |
| Tên kỹ thuật nếu có | Tên trong nguồn/giao tiếp và ánh xạ; không tự buộc mọi nguồn cùng một tên |
| Đối tượng/phạm vi | Phiếu, lượt, sự kiện, yêu cầu hoặc giao dịch nào? |
| Định nghĩa | Ý nghĩa, đặc điểm phân biệt và thời điểm được mô tả |
| Kiểu dữ liệu logic | Số nguyên, số thập phân, chuỗi định danh, thời điểm, tập giá trị… |
| Đơn vị | Đồng, phút, giây, số lượng hoặc đơn vị khác nếu áp dụng |
| Miền giá trị | Giá trị hợp lệ, danh mục, giới hạn và nguồn quy tắc |
| Bắt buộc/tùy chọn | Điều kiện phải có; ý nghĩa khi không có |
| Khóa/quan hệ | Phạm vi duy nhất, khóa ghép và trường tham chiếu |
| Nguồn và trách nhiệm | Ai/cơ chế nào tạo, cập nhật, xác nhận và duy trì |
| Dẫn xuất | Công thức, đầu vào, điều kiện tính và cách làm tròn nếu có |
| Định dạng trao đổi | Biểu diễn ngày/giờ, mã, số và quy tắc chuyển đổi khi cần |
| Vòng đời/quyền dùng | Mục đích, mức chi tiết, quyền và thời hạn đã được xác nhận hoặc nguồn tham chiếu |
| Ví dụ/phản ví dụ | Giá trị và trường hợp giúp kiểm tra nghĩa |
| Trạng thái/hiệu lực | Đề xuất, đã xác nhận, còn câu hỏi; phiên bản và thời điểm áp dụng |

Không phải trường nào cũng cần điền mọi thuộc tính bằng một đoạn dài. Có thể áp quy ước chung ở cấp nguồn hoặc đối tượng. Điều quan trọng là người đọc tìm được câu trả lời, biết phần nào chưa có căn cứ và không hiểu ô trống là đã được phép bỏ qua.

### Mức logic khác thiết kế vật lý

BA có thể xác nhận số tiền cần là số nguyên tính bằng đồng mà chưa quyết định loại cột cụ thể của một hệ quản trị. Độ dài mã, giới hạn lưu trữ, định dạng API hoặc cách mã hóa cần được xác nhận với nguồn và nhóm thực hiện khi thuộc phạm vi.

Không tự chọn chiều dài 50 ký tự hoặc một kiểu vật lý chỉ vì mẫu có chỗ trống. Nếu đã có giao tiếp được giao rõ, giữ các ràng buộc đó và mô tả ánh xạ đúng nghĩa.

## 4. Viết định nghĩa đủ để phân biệt

### 4.1. Đừng giải thích bằng chính tên trường

“Người duyệt: người duyệt phiếu” chưa cho biết cấp chuẩn, người được giao hay người quyết định. Có thể tách:

| Trường/khái niệm | Nghĩa cần giữ |
|---|---|
| Cấp chuẩn | Vai trò đúng theo quy tắc và dữ kiện tại thời điểm liên quan |
| Cấp giao thực tế | Cấp mà lượt công việc đã được giao tới, có thể khác chuẩn |
| Người được giao | Cá nhân nhận lượt công việc theo nguồn/giao tiếp đã xác nhận |
| Người thực hiện quyết định | Cá nhân thực sự đưa ra quyết định, với vai trò và điều kiện cần kiểm tra |

Các trường khác nghĩa không nên gộp vào một ô chỉ vì giao diện đang có một nhãn. Nếu nguồn chỉ có một trường, cần xác định nó chứa nghĩa nào và nghĩa nào chưa có dữ liệu.

### 4.2. Giữ đơn vị và thang biểu diễn

`amount_vnd = 20000000` và một cột “20” tính theo triệu đồng có thể biểu diễn cùng giá trị, nhưng không thể so trực tiếp nếu chưa chuyển đúng đơn vị. Đừng dùng dấu chấm/phẩy trong cách viết để tự suy ra định dạng trao đổi.

Trong bài học, “20.000.000 đồng” là cách trình bày hai mươi triệu đồng; “20.000.000,5 đồng” có phần thập phân. Khi truyền dữ liệu, phải định nghĩa cấu trúc và cách kiểm tra cụ thể, tránh nhầm dấu phân nhóm với dấu thập phân.

### 4.3. Phân biệt số với mã có ký tự số

Mã phiếu hoặc mã khách có thể chỉ dùng ký tự số nhưng vẫn là định danh, không phải đại lượng để cộng hoặc làm tròn. Nếu số 0 đầu mã có ý nghĩa, chuyển sang số nguyên có thể làm đổi mã. Nêu kiểu logic, quy tắc so sánh và phạm vi, không quyết định từ hình thức nhìn thấy.

## 5. Dữ liệu thiếu và danh mục giá trị

### 5.1. Các trường hợp không giống nhau

| Tình huống | Ví dụ | Cách xử lý trong từ điển |
|---|---|---|
| Chưa cung cấp | Người dùng chưa nhập số tiền | Nêu giá trị thiếu và hành vi kiểm tra theo quy tắc |
| Chưa xác định | Chưa có kết quả kiểm tra chứng từ | Không tự coi là đủ hoặc thiếu; cần quy tắc và trách nhiệm |
| Không áp dụng | Chưa được chọn cấp vì phiếu không đủ điều kiện | Nêu lý do không có cấp, tránh mặc định một cấp |
| Chưa xảy ra | Lượt đã giao nhưng chưa bắt đầu xử lý | Có thể chưa có mốc bắt đầu; khác lỗi ghi nhận |
| Không ghi được | Công việc đã bắt đầu nhưng nguồn thiếu mốc | Vấn đề chất lượng dữ liệu, không suy ra chưa bắt đầu |
| Không hợp lệ | Số tiền 0 hoặc có phần thập phân | Không biến thành giá trị hợp lệ bằng mặc định/làm tròn |

Giá trị trống/NULL trong một nguồn không tự phân biệt được các nghĩa này. Có thể cần trạng thái, lý do hoặc nguồn khác; quyết định cách biểu diễn phải theo phạm vi. Đừng điền một giá trị mặc định như 0 hoặc giám đốc để tránh ô trống khi nghĩa nghiệp vụ chưa cho phép.

### 5.2. Danh mục phải có nghĩa và nguồn

Một mã `OK` hoặc `SUCCESS` cần định nghĩa thành công của bước nào. Nếu dùng các giá trị “đủ”, “thiếu”, “chưa xác định”, phải biết ai tạo, khi nào đổi và quan hệ với dữ kiện chứng từ.

Không phải mọi trạng thái nghĩ được đều phải thêm vào hệ thống. Từ điển có thể ghi câu hỏi về trạng thái chưa biết để xác nhận. Tránh tự gộp các trường hợp khác nghĩa chỉ vì muốn dùng một cột boolean.

## 6. Khóa, phạm vi duy nhất và thời điểm

### 6.1. Khóa không chỉ là nhãn PK

Cần làm rõ:

- Mã duy nhất toàn nguồn hay chỉ trong một đối tượng cha?
- Có được tái sử dụng theo kỳ hoặc sau khi kết thúc không?
- Mã có thay đổi khi sửa/gửi lại không?
- Mã ở hai hệ thống có cùng nghĩa hay cần ánh xạ?
- Những trường hợp chưa có mã được nhận diện thế nào?

Ví dụ, trong một tình huống hoàn tiền, cặp mã đơn–mã yêu cầu có thể là khóa nghiệp vụ. Nối chỉ bằng mã yêu cầu có thể gộp các yêu cầu thuộc hai đơn. Cùng số tiền không thay khóa, kể cả mẫu hiện tại cho kết quả có vẻ khớp.

### 6.2. Thời điểm phải có sự kiện

| Tên rõ hơn | Nghĩa cần định nghĩa |
|---|---|
| Thời điểm tạo phiếu | Khi đối tượng được tạo theo nguồn xác nhận |
| Thời điểm gửi/nhận | Khi một yêu cầu được gửi hoặc nhận; hai mốc khác nhau |
| Thời điểm giao lượt | Khi công việc được giao theo giao tiếp đã xác nhận |
| Thời điểm bắt đầu xử lý lượt | Khi người được giao bắt đầu công việc theo nghĩa được chọn |
| Thời điểm hoàn tất | Khi kết quả nào được xác nhận là kết thúc |
| Thời điểm ghi/cập nhật | Khi nguồn lưu bản ghi; chưa tự là thời điểm nghiệp vụ |
| Thời điểm chốt | Giới hạn quan sát của báo cáo/đối soát |

Nêu múi giờ, mức chính xác và cách trao đổi theo nguồn; đừng tự coi mọi hệ thống đồng hồ giống nhau. Nếu thời gian có thể đến muộn, cần biết báo cáo có cập nhật lại và dùng mốc nào để chọn kỳ.

## 7. Từ điển mẫu cho phiếu đề nghị chi

### 7.1. Dữ kiện nghiệp vụ bắt buộc

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** thuộc trưởng bộ phận.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** thuộc giám đốc.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đủ hồ sơ thuộc giám đốc. Phiếu 25 triệu thiếu hồ sơ phải trả lại, chưa chọn cấp. Không làm tròn ngầm số không nguyên để chuyển tiếp.

Bài chưa cung cấp danh mục chứng từ, người kiểm tra, nguồn người giữ vai trò hoặc hành vi gửi lại. Phải giữ các phần đó là câu hỏi khi ảnh hưởng chi tiết đặc tả.

### 7.2. Mục dữ liệu minh họa

Các tên kỹ thuật dưới đây là gợi ý cho mô hình, không bắt buộc mọi hệ thống dùng cùng tên hoặc lưu mọi trường như cột vật lý.

| Trường | Đối tượng và nghĩa | Kiểu/miền logic | Điều kiện và câu hỏi nguồn |
|---|---|---|---|
| `request_id` | Mã phiếu đề nghị chi | Định danh | Phạm vi duy nhất, nguồn tạo và giữ khi gửi lại cần xác nhận |
| `amount_vnd` | Số tiền nghiệp vụ được chấp nhận sau kiểm tra | Số nguyên, đồng, lớn hơn 0 | Đầu vào thô có thể sai; chỉ ánh xạ sang giá trị hợp lệ khi đã kiểm tra, không làm tròn |
| `amount_validation_result` | Kết quả kiểm tra đầu vào số tiền | Đạt/không đạt theo quy tắc | Nguồn, lý do và cách biểu diễn cần đặc tả theo phạm vi |
| `documents_check_result` | Kết quả đánh giá chứng từ của phiếu tại mốc liên quan | Đủ/thiếu theo danh mục | Chưa có danh mục; nếu chưa xác định phải làm rõ nghĩa, không mặc định đủ |
| `expected_approval_role` | Cấp chuẩn khi phiếu đủ điều kiện | Trưởng bộ phận/giám đốc | Chưa có cấp ở nhánh tiền sai hoặc thiếu hồ sơ; nguồn quy tắc và thời điểm rõ |
| `assignment_id` | Định danh một lượt giao | Mã ổn định theo phạm vi | Một phiếu có thể nhiều lượt; cách nhận diện lượt đầu cần xác nhận |
| `assigned_approval_role` | Cấp thực tế nhận lượt giao | Vai trò có nguồn | Có thể khác cấp chuẩn; không dùng nó làm chuẩn |
| `assigned_at` | Mốc giao lượt theo nghĩa được xác nhận | Thời điểm | Nguồn, múi giờ và mốc xác nhận giao cần rõ |
| `started_at` | Mốc người nhận bắt đầu xử lý lượt | Thời điểm, có thể chưa có | Phân biệt chưa bắt đầu với thiếu ghi nhận; liên hệ đúng lượt |

Trường `amount_vnd` ở bảng này là giá trị nghiệp vụ đã chấp nhận. Một nhật ký đầu vào có thể giữ chuỗi thô để ghi nhận lỗi; phải định nghĩa riêng, không gọi chuỗi sai là một số nguyên hợp lệ. Ví dụ “20.000.000,5” thuộc đầu vào cần bị chặn, chưa được dùng như 20.000.001 hoặc 20.000.000.

Nếu nguồn chỉ lưu trạng thái hiện tại, chưa chắc tái lập được chứng từ hoặc cấp chuẩn tại lần giao đầu. Từ điển phải ghi giới hạn đó để người viết SQL không suy ra lịch sử từ giá trị mới nhất.

## 8. Trường dẫn xuất và công thức đo

### 8.1. Định nghĩa trước khi quyết định lưu hay tính

| Trường/chỉ số | Định nghĩa làm việc | Điều kiện tính và giới hạn |
|---|---|---|
| Chờ lượt giao đầu | Thời điểm bắt đầu xử lý trừ thời điểm giao lượt đầu, tính theo thời gian trôi qua | Cần đủ hai mốc đúng nghĩa; không đo toàn hành trình |
| Tuổi chờ tại mốc chốt | Thời điểm chốt trừ thời điểm giao của lượt được xác nhận còn chưa bắt đầu | Chưa phải chờ hoàn tất; còn tiếp tục tăng |
| Sai cấp giao đầu | Cấp giao đầu khác cấp chuẩn, với phiếu hợp lệ và đủ chứng từ | Cần dữ kiện/nguồn chuẩn tại thời điểm liên quan |
| Tỷ lệ sai cấp giao đầu | Số phiếu đủ điều kiện giao lần đầu sai cấp / tổng phiếu đủ điều kiện đã giao lần đầu trong cùng tập × 100% | Mỗi phiếu một lần; mẫu số 0 báo chưa có dữ liệu để tính |

Phiếu sai số tiền hoặc thiếu chứng từ chưa được giao không thuộc mẫu số tỷ lệ sai cấp này. Lượt giao lại hoặc bản ghi trùng không tự tạo phiếu mới. Lượt chưa bắt đầu phải được báo riêng, tránh lấy trung bình nhóm đã bắt đầu rồi kết luận mọi phiếu đều chờ ít.

Định nghĩa dẫn xuất cần nêu đầu vào, nguồn, tập đo, thời điểm, đơn vị và cách làm tròn trình bày. Quyết định lưu kết quả tính hay tính khi truy vấn là phần thiết kế cần xem nguồn, truy vết và cập nhật; không quyết định chỉ từ việc từ điển có một dòng công thức.

### 8.2. Kiểm chứng công thức bằng ví dụ

Nếu giao 09:00, bắt đầu 09:15 cùng ngày/múi giờ và đo thời gian trôi qua, chờ là 15 phút. Nếu chưa bắt đầu lúc 10:00, tuổi chờ là 60 phút, chưa phải chờ hoàn tất bằng 60 phút hoặc 0.

Nếu mốc kết thúc trước mốc đầu, cần kiểm tra nguồn, múi giờ hoặc chất lượng dữ liệu, không lấy trị tuyệt đối cho số dương mà không có căn cứ.

Không tự gán một chỉ tiêu như dưới năm phút hay sai cấp dưới một tỷ lệ cụ thể. Định nghĩa trường/chỉ số khác với mức mục tiêu; bài chưa cho mức đó.

## 9. Thực hành: sửa từ điển và tính lại số liệu

### Đề bài

Dùng quy tắc và định nghĩa ở phần 7–8. Nhóm có từ điển nháp:

| Trường nháp | Mô tả nháp |
|---|---|
| `amount` | Số tiền, kiểu number, mặc định 0; chưa ghi đơn vị hoặc điều kiện |
| `valid` | Phiếu hợp lệ, true/false; chưa rõ gồm tiền hay hồ sơ |
| `approver` | Người duyệt hiện tại; dùng luôn làm cấp chuẩn và cấp giao đầu |
| `created_at` | Thời gian; dùng cho cả giao và bắt đầu |
| `attachments` | Có tệp là đủ chứng từ, chưa có danh mục |
| `waiting` | Thời gian xử lý; ô trống thì tính 0 |

Bộ dữ liệu giả lập đã được cung cấp theo nghĩa rõ sau đây. Mỗi mã phiếu có một dòng, không trùng. Thời điểm cùng ngày/múi giờ; “cấp giao đầu” là thực tế có thể sai.

| Phiếu | Đầu vào số tiền, đồng | Chứng từ | Cấp giao đầu | Giao | Bắt đầu |
|---|---:|---|---|---|---|
| P01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:15 |
| P02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:25 |
| P03 | 0 | Đủ | Chưa giao | — | — |
| P04 | 25.000.000 | Thiếu | Chưa giao | — | — |
| P05 | 21.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |

Dữ liệu đầu vào còn có một ca độc lập **20.000.000,5 đồng, đủ chứng từ** để kiểm tra số nguyên; ca này chưa được chuyển thành bản ghi tiền hợp lệ và không thuộc bảng năm phiếu. Dấu phẩy là dấu thập phân.

Hãy thực hiện:

1. Nêu vấn đề của sáu mục nháp và tác động lên hành vi/báo cáo.
2. Viết lại ít nhất bảy mục dữ liệu có định nghĩa, kiểu/đơn vị, điều kiện thiếu, nguồn/câu hỏi và ví dụ.
3. Tách kết quả kiểm tra tiền, kết quả chứng từ, cấp chuẩn và cấp giao thực tế; xác định kết quả của P01–P05 cùng ca số không nguyên.
4. Tính chờ trung bình của nhóm đã giao/bắt đầu và tỷ lệ sai cấp giao đầu, nêu tập đo.
5. Giải thích vì sao không lấy cấp hiện tại làm lịch sử hoặc coi có tệp là đủ.
6. Nêu cách ghi những trường chưa có nguồn và điều kiện để gọi từ điển đủ dùng cho phần triển khai/đối soát.

### Tự đối chiếu: phát hiện và cách sửa

`amount` thiếu đơn vị, miền và nghĩa mặc định; 0 không được biến thành tiền hợp lệ. `valid` gộp nhiều điều kiện, làm mất thứ tự và lý do. `approver` trộn cấp/người và hiện tại/lịch sử. `created_at` không có sự kiện rõ. `attachments` tự tạo tiêu chí đủ hồ sơ. `waiting` dùng từ mơ hồ và biến thiếu dữ liệu thành 0.

Có thể viết lại theo các trường mẫu phần 7, thêm nguồn/múi giờ/hiệu lực và ví dụ phù hợp. Không cần bịa nguồn chưa cho; ghi vai trò cần xác nhận và tác động. Trường nguồn chưa có phải ở trạng thái dự thảo hoặc câu hỏi, không bị trình bày như đã được hệ thống cung cấp.

### Tự đối chiếu: xử lý và phép tính

| Phiếu/ca | Kết quả |
|---|---|
| P01 | Tiền hợp lệ, chứng từ đủ; cấp chuẩn trưởng bộ phận, giao đúng |
| P02 | Tiền hợp lệ, chứng từ đủ; cấp chuẩn giám đốc, giao đầu sai |
| P03 | Tiền 0 không hợp lệ; chưa chuyển duyệt/chọn cấp |
| P04 | Tiền hợp lệ nhưng thiếu chứng từ; trả lại trước chọn cấp |
| P05 | Tiền hợp lệ, chứng từ đủ; cấp chuẩn giám đốc, giao đúng |
| Ca 20.000.000,5 | Không phải số nguyên; chưa chuyển duyệt, không làm tròn ngầm |

```text
Tập đo đã giao lần đầu: P01, P02, P05
Chờ lần lượt: 15, 20, 30 phút
Chờ trung bình = (15 + 20 + 30) / 3 ≈ 21,67 phút
Tỷ lệ sai cấp giao đầu = 1 / 3 × 100% ≈ 33,33%
```

P03 và P04 chưa giao và không thuộc tập đủ điều kiện. Ca không nguyên độc lập không được tự thêm vào mẫu số ba phiếu hoặc tổng năm phiếu. P02 vẫn tính chờ lượt đầu theo định nghĩa, nhưng số chờ đó chưa phản ánh thời gian đến khi đúng người có thẩm quyền bắt đầu xử lý.

Số liệu chỉ mô tả tập giả lập, chưa là dữ liệu nền toàn tổ chức hoặc bằng chứng nguyên nhân. Từ điển giúp phép tính nhất quán, không tự tạo tính đại diện cho mẫu.

### Tự đối chiếu: nguồn và điều kiện bàn giao

Cấp hiện tại có thể đã thay sau chuyển lại, nên không tự là giao đầu. Có tệp chỉ nói sự hiện diện của tệp, chưa xác định đủ theo danh mục. Cần nguồn lịch sử và danh mục có người xác nhận để giải quyết hai khoảng thiếu.

Một mục chưa có nguồn nên nêu nghĩa dự kiến, mục đích, phần thiếu, vai trò có thể trả lời, mốc cần biết và hành vi/báo cáo chịu ảnh hưởng. Không tự điền `created_at` làm mốc cần tìm hoặc đặt giám đốc làm giá trị mặc định.

Từ điển đủ dùng cho phần thực hiện khi các trường ảnh hưởng kết quả đã có nghĩa, kiểu/đơn vị, nguồn, khóa, điều kiện và cách kiểm chứng ở mức không buộc người thực hiện tự đoán. Có thể bàn giao phần đã rõ cùng ranh giới; phần danh mục, lịch sử hoặc mốc chưa xác nhận phải giữ trạng thái và tác động cụ thể.

## 10. Ánh xạ dữ liệu giữa các nguồn

Khi tên/đơn vị khác nhau, lập ánh xạ theo nghĩa:

| Thành phần ánh xạ | Điều cần ghi |
|---|---|
| Nguồn và đích | Trường nào, phiên bản nào, đối tượng nào? |
| Ý nghĩa | Có cùng khái niệm hay chỉ tên giống nhau? |
| Chuyển đổi | Đơn vị, định dạng, danh mục và điều kiện nào được áp dụng? |
| Thiếu/không hợp lệ | Báo, giữ hoặc chuyển xử lý theo quy tắc nào đã xác nhận? |
| Khóa liên hệ | Có giữ đúng đối tượng, phạm vi và quan hệ không? |
| Kiểm chứng | Ca bình thường, biên, thiếu và dữ kiện không khớp |
| Trách nhiệm | Ai tạo, ai nhận, ai xử lý sai lệch và xác nhận? |

Trong sự kiện giao hàng, cần phân biệt `shipment_id`, `event_id`, thời điểm nghiệp vụ và thời điểm nhận. Đối soát theo **cặp mã vận đơn–mã sự kiện** khi đó là khóa được tình huống quy định; cùng mã sự kiện ở hai vận đơn chưa chắc là cùng sự kiện.

Nhiều lần nhận một sự kiện có thể có các mốc nhận khác nhau, còn thời điểm nghiệp vụ giữ nghĩa nguồn. Không ghi đè thời điểm xảy ra bằng thời điểm nhận cuối rồi suy ra thứ tự mới. Thiếu sự kiện ở đích tại mốc chốt cũng chưa tự chứng minh nghiệp vụ chưa xảy ra ở nguồn.

Từ điển giúp chỉ ra các khác biệt này, còn đặc tả giao tiếp và quy tắc quyết định cách xử lý. Không để người viết truy vấn tự chọn một trường gần tên khi nghĩa chưa thống nhất.

## 11. Duy trì và truy vết

Liên kết trường với thực thể, nhu cầu, quy tắc, yêu cầu, giao tiếp và chỉ số sử dụng. Khi một định nghĩa đổi, xem lại các sản phẩm phụ thuộc.

- Đổi tên giữ nguyên nghĩa khác với đổi đơn vị hoặc tập giá trị.
- Đổi ý nghĩa `status` có thể làm báo cáo lịch sử không còn so sánh trực tiếp.
- Bổ sung nguồn lịch sử có thể thay khả năng tính chỉ số; cần ghi mốc và phạm vi.
- Đổi khóa hoặc phạm vi duy nhất có thể ảnh hưởng phép nối và nhận diện gửi trùng.
- Đổi mục đích/bên nhận cần xem lại phạm vi dùng dữ liệu và vòng đời theo nguồn có thẩm quyền.

Không tự đặt thời hạn lưu hoặc quyền chia sẻ vào từ điển nếu chưa có căn cứ. Có thể liên kết nguồn quyết định và giữ câu hỏi mở. Từ điển phải làm rõ trạng thái hiểu biết, không làm phát sinh chính sách chỉ vì một ô được điền.

## 12. Kiểm tra trước khi sử dụng

- Mỗi trường có đối tượng, ý nghĩa và thời điểm rõ không?
- Tên nghiệp vụ/tên kỹ thuật có ánh xạ đúng, tránh vòng tròn không?
- Kiểu, đơn vị, miền và định dạng đã được phân biệt chưa?
- Thiếu, chưa biết, không áp dụng, chưa xảy ra và sai dữ liệu có bị gộp không?
- Khóa có đúng phạm vi, tránh nối bằng số tiền/tên hoặc thiếu mã cha không?
- Cấp chuẩn, giao thực tế và người quyết định có được tách đúng nghĩa không?
- Trường dẫn xuất có công thức, tập đo, nguồn và giới hạn không?
- Ví dụ có thử đúng ngưỡng, đầu vào không hợp lệ và dữ liệu thiếu không?
- Câu hỏi mở có tác động, vai trò xác nhận và trạng thái rõ không?
- Mô hình, quy tắc, đặc tả và SQL có tham chiếu cùng định nghĩa hiện hành không?

Từ điển dữ liệu dùng được giúp người tạo, người nhận và người phân tích hiểu cùng một trường trong cùng bối cảnh. Khi ý nghĩa, nguồn và điều kiện rõ, BA có thể đặc tả và đối soát bằng bằng chứng thay vì dựa vào tên cột hoặc các mặc định chưa được xác nhận.