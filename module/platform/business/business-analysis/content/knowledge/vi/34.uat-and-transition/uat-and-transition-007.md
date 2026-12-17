# Xác nhận sửa lỗi và chọn phạm vi kiểm thử hồi quy theo tác động

Một ca từng sai nay cho kết quả đúng là bằng chứng quan trọng, nhưng chưa trả lời mọi câu hỏi sau sửa. Bản sửa có thể khắc phục ranh giới tiền và đồng thời làm đổi nhánh chứng từ, cách phân công hoặc dữ kiện báo cáo. Ngược lại, chạy lại mọi ca của sản phẩm sau mỗi thay đổi nhỏ có thể tiêu tốn công sức mà chưa tập trung vào điểm có khả năng bị ảnh hưởng.

BA cần phối hợp với kiểm thử, kỹ thuật và nghiệp vụ để làm rõ hai câu hỏi: **lỗi gốc đã được khắc phục trong phạm vi nào, và những hành vi nào khác cần được kiểm tra do tác động của thay đổi?** Phạm vi hồi quy phải có lý do, dữ kiện và giới hạn có thể giải thích.

Bài dùng lỗi, bản dựng và kết quả giả lập để học cách phân tích. Không có kiểm thử phần mềm thật được thực hiện hoặc tuyên bố trong bài.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt xác nhận sửa lỗi với kiểm thử hồi quy.
- Chuẩn bị điều kiện và bằng chứng để chạy lại đúng tình huống lỗi.
- Lần theo tác động từ phần thay đổi tới quy trình, quy tắc, dữ liệu, tích hợp và báo cáo.
- Chọn ca cần chạy, ca cần bổ sung và phần có căn cứ chưa phải chạy lại.
- Phân biệt cập nhật mã, kiểm chứng thành phần và kiểm chứng hành vi đầu cuối.
- Xử lý ca bị chặn, lỗi tái xuất hiện và lỗi mới phát hiện sau sửa.
- Báo kết quả đúng phiên bản và phạm vi, phục vụ quyết định nghiệm thu có căn cứ.

ISTQB phân biệt xác nhận sửa lỗi là kiểm tra lỗi gốc đã được sửa thành công, còn hồi quy xem thay đổi có gây hệ quả bất lợi cho phần liên quan hay không. Phân tích tác động giúp xác định phạm vi hồi quy, có thể gồm chính thành phần sửa, phần khác hoặc hệ thống kết nối. [ISTQB CTFL 4.0.1 — Confirmation Testing and Regression Testing](https://istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf#page=30)

Các bảng bên dưới là cách thực hành cho BA, không đặt tỷ lệ đạt, số ca, SLA hoặc quy trình ký chung cho mọi tổ chức.

## 2. Hai mục đích cần quản lý riêng

| Nội dung | Xác nhận sửa lỗi | Kiểm thử hồi quy |
|---|---|---|
| Câu hỏi | Lỗi đã ghi nhận còn xảy ra không? | Thay đổi có làm sai hành vi liên quan không? |
| Điểm bắt đầu | Tình huống, dữ kiện và lỗi có căn cứ | Phần thay đổi và đường tác động |
| Phạm vi | Ca lỗi gốc và các biến thể cần để kiểm tra bản sửa | Các hành vi có thể bị ảnh hưởng |
| Bằng chứng | Kết quả trên bản sửa theo tiêu chí nguồn | Kết quả các ca được chọn, lý do chọn và giới hạn |
| Không đủ để kết luận | Mọi phần khác đều an toàn | Lỗi gốc đã được chạy lại nếu bộ hồi quy không chứa nó |

Một ca có thể phục vụ cả hai mục đích nếu nó kiểm tra lỗi gốc và nằm trong tập hành vi cần giữ. Không cần chạy hai lần cùng dữ kiện chỉ vì có hai nhãn, khi cùng lần chạy và bằng chứng đã đủ cho cả hai. Hồ sơ vẫn phải cho thấy hai câu hỏi đã được trả lời đến đâu.

### 2.1. “Đã sửa” là thông tin về công việc, chưa phải kết quả kiểm chứng

Một người phát triển có thể báo đã sửa và đưa bản dựng. Đó là đầu vào để xác nhận, không tự là bằng chứng hành vi nghiệp vụ đã đúng.

Cần biết:

- Bản sửa nằm trong bản dựng/cấu hình nào.
- Phần nào thực sự thay đổi.
- Ca lỗi có đủ tiền đề để kiểm tra lại không.
- Kết quả mong đợi vẫn dựa trên nguồn nào.
- Ai cung cấp và ai đánh giá bằng chứng theo trách nhiệm thực tế.

Không tự đóng lỗi chỉ vì một trạng thái công việc đổi sang Done. Cũng không bỏ qua bằng chứng kiểm thử sẵn có nếu nó phù hợp và kiểm tra lại được; xác định đúng mức và phạm vi thay vì yêu cầu làm lại mọi thứ.

### 2.2. Hồi quy không chỉ là chạy lại tất cả ca cũ

Có ca cũ không còn phản ánh quy tắc đang áp dụng; có hành vi mới hoặc đường phụ thuộc chưa từng có ca. Cần:

- Giữ các ca còn phù hợp và có tác động liên quan.
- Sửa ca khi căn cứ thực sự đổi, kèm lịch sử và lý do.
- Bổ sung ca cho khoảng trống bản sửa làm lộ.
- Không tự bỏ một ca đang thất bại chỉ để tỷ lệ đạt tăng.

Không mặc định chỉ thay một dòng thì chỉ cần một ca. Số dòng mã hoặc số ô bảng thay đổi chưa thể hiện đầy đủ ảnh hưởng nghiệp vụ.

### 2.3. Kết quả đúng khác nguyên nhân đã được chứng minh

Nếu ca lỗi không còn xảy ra, có thể xác nhận kết quả trong phạm vi dữ kiện và bản dựng đã kiểm tra. Muốn khẳng định nguyên nhân được loại bỏ trên mọi đường gọi cần bằng chứng tác động và các kiểm tra phù hợp.

Một lỗi không tái hiện do dữ liệu đã đổi hoặc người dùng không còn quyền không phải bằng chứng bản sửa đã khắc phục logic. Phải giữ điều kiện có ý nghĩa tương đương ca gốc.

## 3. Chuẩn bị hồ sơ lỗi để xác nhận được

### 3.1. Lỗi cần có căn cứ và quan sát riêng

| Thành phần | Nội dung |
|---|---|
| Mã và phạm vi | Lỗi ở hành vi/nhóm đối tượng nào |
| Bộ căn cứ | Quy tắc/yêu cầu, phiên bản và tiêu chí |
| Bản dựng/môi trường | Nơi lỗi đã được quan sát |
| Dữ liệu đầu | Mã mẫu, giá trị, trạng thái và quan hệ cần thiết |
| Người/quyền | Vai trò, hành động và phạm vi đối tượng theo nguồn |
| Bước thực hiện | Đủ để kiểm tra lại, không chỉ “màn hình sai” |
| Mong đợi | Kết quả theo nguồn nghiệp vụ |
| Thực tế | Quan sát độc lập, gồm tác động nếu có |
| Bằng chứng | Dữ liệu, màn hình, sự kiện hoặc log đúng chặng |
| Thay đổi đề nghị/thực hiện | Phần sửa và phụ thuộc đã biết |
| Giới hạn | Điều chưa tái hiện hoặc chưa đủ dữ kiện |

Không suy nguyên nhân từ một ảnh màn hình nếu lỗi có thể nằm ở dữ kiện, điểm gọi hoặc hành động phía sau. Người sửa cần biết điều quan sát được; giả thuyết nguyên nhân phải được ghi là giả thuyết cho đến khi có bằng chứng.

### 3.2. Giữ ca gốc và chuẩn bị dữ liệu có thể dùng lại

Có thể dùng lại cùng đối tượng nếu trạng thái còn phù hợp và được phép, hoặc tạo đối tượng mới tương đương. Nếu ca gốc đã hoàn tất một nghiệp vụ, gửi lại tùy ý có thể không còn tái tạo cùng điều kiện.

Cần giữ:

- Dữ kiện tạo ra lỗi.
- Những điều kiện cốt lõi không đổi.
- Những khác biệt của lần chạy lại.
- Nguồn kỳ vọng và phiên bản.
- Bằng chứng trước/sau.

Không xóa nhật ký hoặc sửa dữ kiện lịch sử để làm lỗi biến mất. Nếu dữ liệu chuẩn bị ban đầu sai, ghi lại điều đó và chỉnh cách chuẩn bị qua cơ chế phù hợp; kết luận phải phản ánh đúng nguồn của vấn đề.

### 3.3. Xác minh đúng bản sửa

Một bản dựng có thể chứa nhiều thay đổi. Cần biết bản được triển khai thực tế và cấu hình/mô hình liên quan, không chỉ tên tệp gửi trong trao đổi.

Nếu môi trường vẫn chạy bản cũ, ca tiếp tục thất bại chưa tự chứng minh bản sửa không đúng. Nếu chỉ một thành phần đã cập nhật còn nơi gọi chưa đổi, phạm vi thực thi có thể chưa đầy đủ.

Lượt kiểm tra tiền đề nên xác minh bộ đang dùng trước khi diễn giải kết quả, đồng thời ghi phần chưa xác minh. Không tự chạy qua một bản bất kỳ rồi gắn bằng chứng cho bản ứng viên.

## 4. Lần theo tác động để chọn phạm vi

### 4.1. Bắt đầu bằng phần chênh lệch có nghĩa

Hỏi bên thực hiện và người quản lý nội dung:

1. Điều kiện, dữ kiện, đầu ra hoặc thứ tự nào đã thay đổi?
2. Thay đổi là sửa theo quy tắc cũ hay áp một quy tắc mới?
3. Thành phần hoặc mô hình nào dùng chung?
4. Những đường gọi nào đi qua phần đó?
5. Kết quả đi tiếp tới đâu và được dùng làm gì?
6. Dữ liệu lịch sử, hồ sơ đang mở hoặc cấu hình nào liên quan?
7. Có phụ thuộc nào chưa được xác minh không?

Không cần BA đọc mọi dòng mã để đóng góp. BA cung cấp nghĩa nghiệp vụ và quan hệ; kỹ thuật cung cấp phần thay đổi thực tế và phụ thuộc hiện thực; kiểm thử kết nối chúng với ca và bằng chứng.

### 4.2. Ma trận tác động thực hành

| Lớp | Câu hỏi | Loại ca có thể cần |
|---|---|---|
| Quy tắc/DMN | Điều kiện, ngưỡng, miền dùng hoặc đầu ra đổi gì? | Biên, nhánh và trường hợp không đủ điều kiện |
| Quy trình To-Be | Thứ tự, vai trò hoặc ngoại lệ có bị ảnh hưởng? | Luồng liên quan và điểm bàn giao |
| Giao diện | Hiển thị, nhập liệu hoặc hành động có còn đúng nghĩa? | Tác vụ người dùng trong phạm vi |
| Dữ liệu | Kiểu, đơn vị, nguồn, lịch sử có đổi? | Ánh xạ, null, quan hệ và trạng thái |
| Dịch vụ/API | Hợp đồng, điểm gọi hoặc xử lý lỗi có đổi? | Đầu vào/đầu ra và tương tác liên quan |
| Thành phần dùng chung | Những nơi nào cùng sử dụng logic? | Đường gọi và phạm vi tiêu thụ |
| Báo cáo | Cách tính kỳ vọng, mẫu số hoặc mốc có ảnh hưởng? | Đối soát dữ liệu, lỗi đầu và nhóm chưa biết |
| Môi trường/cấu hình | Khác biệt có thể đổi hành vi không? | Bộ cấu hình/môi trường chịu ảnh hưởng |
| Chuyển tiếp | Có dữ liệu hoặc hồ sơ đang dùng căn cứ cũ? | Phiên bản/phân nhóm nếu đã được xác nhận |

Bảng giúp đặt câu hỏi, không tự yêu cầu kiểm thử tất cả các loại ở mọi lần sửa. Mỗi ca được chọn cần có đường tác động hoặc rủi ro cụ thể.

## 5. Chọn ca hồi quy và giải thích phần chưa chọn

### 5.1. Một ca được chọn cần có lý do

Có thể chọn ca vì:

- Kiểm chứng trực tiếp điều kiện vừa sửa.
- Bảo vệ nhánh lân cận hoặc điều kiện tiên quyết có thể bị thay đổi.
- Đi qua thành phần hoặc dữ liệu dùng chung.
- Kiểm tra nơi dùng đầu ra của phần sửa.
- Có hệ quả nghiệp vụ đáng kể nếu sai.
- Có khoảng trống bằng chứng cần xử lý.
- Phát hiện tương tác giữa nhiều thay đổi trong cùng bản dựng.

Một ca cũ thuận tiện để chạy nhưng không đi qua phần liên quan có thể cung cấp ít bằng chứng. Một ca biên nhỏ lại có thể quan trọng vì nó phân biệt hai kết quả nghiệp vụ.

### 5.2. Mẫu bảng lựa chọn

| Ca/nhóm ca | Quan hệ với thay đổi | Hệ quả nếu sai | Lựa chọn | Bằng chứng hoặc giới hạn |
|---|---|---|---|---|
| Ca lỗi gốc | Trực tiếp | Lỗi chưa được khắc phục | Xác nhận sửa | Đúng bản dựng và điều kiện gốc |
| Nhánh ngay cạnh | Cùng biểu thức/miền | Sửa một phía làm sai phía còn lại | Hồi quy nếu chịu ảnh hưởng | Ca có dữ kiện phân biệt |
| Đường gọi dùng chung | Cùng thành phần | Một giao diện đúng, đường khác vẫn sai | Hồi quy theo phạm vi thực tế | Danh mục nơi dùng được xác minh |
| Dữ liệu/kết quả phía sau | Dùng đầu ra đã đổi | Hành động hoặc báo cáo khác nghĩa | Chọn ca phù hợp | Nguồn hành động thực tế |
| Phần không có quan hệ đã xác minh | Không đi qua phần sửa | Chưa thấy đường tác động trong phạm vi | Có thể chưa chọn lần này | Ghi căn cứ và điều kiện cần xem lại |
| Phụ thuộc chưa rõ | Chưa đủ thông tin | Không biết phạm vi có thể lan tới đâu | Làm rõ hoặc mở rộng kiểm chứng hợp lý | Không gán “không ảnh hưởng” vì thiếu thông tin |

“Chưa chọn lần này” không có nghĩa không bao giờ cần kiểm tra hoặc chắc chắn không có lỗi. Nó là lựa chọn trong phạm vi và thông tin hiện tại.

### 5.3. Ưu tiên theo rủi ro và phụ thuộc

Có thể thực hiện sớm các ca ngắn giúp phát hiện lỗi sửa chưa đúng trước khi chạy các luồng dài phụ thuộc. Với ca có hệ quả quan trọng, cần bảo đảm có bằng chứng phù hợp chứ không chỉ một dấu ưu tiên.

Nếu ca A cần đầu ra B, thứ tự thực hiện phải giữ phụ thuộc. Không ưu tiên A trên giấy nhưng dùng dữ kiện B chưa được chuẩn bị.

Không có một số điểm rủi ro hoặc tỷ lệ bao phủ bắt buộc được đặt trong bài. Nếu dùng thang điểm, nhóm phải thống nhất ý nghĩa, nguồn và giới hạn; thiếu thông tin không được tự thành điểm rủi ro thấp.

### 5.4. Chọn mức kiểm thử phù hợp câu hỏi

| Mức bằng chứng | Có thể kiểm tra | Giới hạn |
|---|---|---|
| Rà soát quy tắc/thiết kế | Nội dung sửa và quan hệ có đúng nguồn không? | Chưa chứng minh thực thi |
| Kiểm thử thành phần | Logic ở phần sửa với các dữ kiện | Chưa chắc điểm gọi và hành động toàn luồng đúng |
| Kiểm thử tích hợp | Dữ liệu, hợp đồng và kết quả giữa các bên | Chưa tự bao phủ mọi nhiệm vụ người dùng |
| UAT/luồng nghiệp vụ | Vai trò thực hiện công việc và kết quả có nghĩa | Không thay mọi kiểm tra kỹ thuật chuyên biệt |
| Đối soát dữ liệu sau thực thi | Tác động thực tế, lịch sử và chỉ số | Phụ thuộc nguồn và phạm vi dữ liệu |

Không cần cùng một ca được chạy thủ công ở tất cả các mức nếu bằng chứng hiện có đã đáp ứng mục đích. Cũng không lấy kiểm thử thành phần làm bằng chứng duy nhất cho lỗi vốn nằm ở điểm nối.

### 5.5. Tự động hóa hỗ trợ, không tự quyết định phạm vi

Một bộ tự động có thể chạy nhanh và lặp lại tốt, nhưng cần biết nó kiểm tra gì, trên bộ phiên bản nào và dùng mong đợi có nguồn không.

- Có thể tận dụng ca tự động phù hợp làm bằng chứng.
- Cần bổ sung ca cho nhánh chưa được bao phủ.
- Không đổi kiểm thử sang mong đợi sai chỉ để báo xanh.
- Không gọi tất cả hành vi an toàn chỉ vì một pipeline đã qua.
- Nếu cần UAT về phần việc người dùng, dữ kiện và quan sát phải đáp ứng câu hỏi đó.

Bài không yêu cầu xây thêm một bộ tự động mới cho mọi bản sửa. Chọn phương tiện theo giá trị bằng chứng và công việc thực tế.

## 6. Ví dụ chính: sửa lỗi tại ranh giới 20 triệu

### 6.1. Quy tắc nguồn

Tình huống giả lập:

1. **Tiền phải là số nguyên dương, được kiểm tra trước tiên.**
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ và đủ chứng từ:
   - **Dưới 20.000.000 đồng:** trưởng bộ phận duyệt.
   - **Từ 20.000.000 đồng**, gồm bằng ngưỡng: giám đốc duyệt.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Không có danh mục chứng từ, nguồn xác nhận đầy đủ, ánh xạ người nhận, SLA, mục tiêu, ngày hiệu lực hoặc thẩm quyền thay quy tắc được cung cấp. Không tự thêm.

### 6.2. Hồ sơ lỗi gốc giả lập

**DEF-20M** là nhãn học tập. Giả sử bản dựng B1 đã được mô phỏng cho kết quả:

| Thành phần | Nội dung của ví dụ |
|---|---|
| Dữ kiện | Phiếu TEST-20, tiền nguyên dương 20.000.000 VND, chứng từ đầy đủ trong mẫu |
| Hành động | Thực hiện chọn cấp trong phạm vi ca |
| Mong đợi | Giám đốc |
| Quan sát giả lập | Cấp được chọn là trưởng bộ phận |
| Căn cứ | Quy tắc từ 20.000.000 đồng |
| Giới hạn | Chưa khẳng định việc phân công thật nếu ca chỉ quan sát kết quả chọn cấp |

Đây là **lỗi của bản ứng viên so với nguồn**, không phải một chính sách cũ từng cho trưởng bộ phận duyệt đúng 20 triệu. Không bịa lịch sử quy tắc để giải thích lỗi.

### 6.3. Thông tin bản sửa cần làm rõ

Giả định bổ sung: bên thực hiện cho biết B2 sửa điều kiện ranh giới trong một thành phần chọn cấp dùng chung. Cần xác minh:

- Thành phần nào và bản nào được triển khai.
- Những đường gọi nào thực sự dùng thành phần đó.
- Điều kiện tiền/chứng từ được giữ ở đâu.
- Đầu ra và mã vai trò có đổi không.
- Cấu hình hoặc bản sao nào còn dùng logic riêng.
- Các bước phân công, dữ liệu và báo cáo có quan hệ với thay đổi không.

Không mặc định mọi màn hình, API và báo cáo đều dùng chung; thông tin đó phải có bằng chứng. Cũng không giả định chỉ một màn hình chịu ảnh hưởng nếu thành phần thật được nhiều nơi dùng.

### 6.4. Ca xác nhận sửa lỗi

**CF-01:**

- Cho trước đúng điều kiện tương đương ca gốc.
- Kiểm tra bản dựng B2 và cấu hình liên quan đã có.
- Với tiền nguyên dương đúng 20.000.000 VND, chứng từ đầy đủ, thực hiện chọn cấp.
- Mong đợi giám đốc.
- Thu dữ kiện đầu, kết quả thực tế, nhận diện bản dựng và nguồn bằng chứng.
- Nếu phạm vi lỗi gốc gồm phân công thật, phải đối chiếu cấp giao thực tế, không chỉ nhãn hiển thị.

Không dùng phiếu đã bị đổi tiền hoặc chứng từ sau lần trước mà không ghi khác biệt. Không lấy một ảnh đã chuẩn bị sẵn làm kết quả thực thi.

Nếu B2 cho giám đốc trong phạm vi này, có thể ghi **ca xác nhận đạt**. Chưa vì vậy kết luận hồi quy đã hoàn tất hoặc mọi đường dùng thành phần đều đúng.

### 6.5. Các ca hồi quy trực tiếp quanh ranh giới

| Ca | Tiền VND | Chứng từ | Kết quả nguồn | Lý do chọn |
|---|---:|---|---|---|
| RG-01 | 19.999.999 | Đầy đủ | Trưởng bộ phận | Sửa bằng ngưỡng không làm nhánh dưới chuyển sai |
| CF-01 | 20.000.000 | Đầy đủ | Giám đốc | Xác nhận lỗi gốc |
| RG-02 | 20.000.001 | Đầy đủ | Giám đốc | Giữ nhánh trên khi sửa ranh giới |

CF-01 không cần chạy lại lần thứ hai chỉ để có tên RG nếu cùng lần chạy và bộ căn cứ đã đáp ứng cả hai mục đích.

### 6.6. Các điều kiện tiên quyết không được bỏ

| Ca | Dữ kiện | Kết quả nguồn | Đường tác động cần kiểm tra |
|---|---|---|---|
| RG-03 | 20 triệu hợp lệ, thiếu chứng từ | Trả bổ sung trước chọn cấp | Bản sửa không chuyển chọn cấp lên trước chứng từ |
| RG-04 | Tiền 0, chứng từ đầy đủ trong mẫu | Không đạt kiểm tra tiền đầu tiên; chưa chọn cấp | Không bỏ kiểm tra dương |
| RG-05 | Tiền âm, chứng từ thiếu | Không đạt tiền trước xét các điều kiện tiếp | Giữ thứ tự nghiệp vụ |
| RG-06 | Giá trị số không nguyên 1,5 | Không đạt số nguyên dương | Không chỉ kiểm tra dương mà bỏ nguyên |

Đây là dữ kiện số, chưa chốt định dạng nhập chuỗi. Chi tiết thông báo, lưu nháp hoặc quyền sửa cần nguồn riêng nếu thuộc phạm vi.

Nếu một ca thiếu chứng từ vẫn nhận kết quả giám đốc, cần xem điểm gọi/điều kiện. Hai dòng ngưỡng có thể đúng riêng trong miền đủ điều kiện nhưng bị gọi sai; không tự sửa ngưỡng để giải quyết lỗi đó.

### 6.7. Theo dõi đường dùng chung

Ví dụ bảng thu thập, chưa khẳng định kiến trúc thật:

| Đường sử dụng cần xác minh | Câu hỏi | Cách chọn kiểm chứng nếu có tác động |
|---|---|---|
| Màn hình gửi phiếu | Có dùng cùng bộ quy tắc và giá trị VND không? | Ca người dùng và hành động trong phạm vi |
| API tiếp nhận phiếu | Có dùng cùng thành phần hoặc logic riêng không? | Ca đầu vào/đầu ra và điều kiện của API |
| Luồng xử lý nền | Có bỏ qua điều kiện trước chọn cấp không? | Dữ kiện/điểm gọi và kết quả thực tế |
| Bước phân công | Đầu ra giám đốc có ánh xạ thành đúng cấp giao không? | Bằng chứng phân công, không chỉ kết luận logic |
| Đối soát/báo cáo | Cấp đúng có được tính theo cùng căn cứ không? | Mẫu dữ liệu chứa đúng ngưỡng và cấp đầu |
| Bản cấu hình khác | Có phiên bản riêng cùng phạm vi không? | Kiểm tra nơi triển khai thực sự bị ảnh hưởng |

Nếu xác minh một phần không liên quan thay đổi và không có đường tác động trong phạm vi, có thể ghi chưa chọn kiểm thử lại lần này, kèm căn cứ. Không tự kéo ca CRM, hoàn tiền hay giao hàng vào hồi quy chỉ vì chúng cùng có trong chương trình học.

## 7. Diễn giải kết quả sau sửa

### 7.1. Một kết quả xác nhận đạt nhưng hồi quy còn lỗi

**Bảng giả lập để luyện cách báo cáo, không phải ca đã chạy:**

| Ca/nhóm | Kết quả giả lập | Kết luận có căn cứ trong ví dụ |
|---|---|---|
| CF-01: đúng 20 triệu đủ chứng từ | Đạt trên B2 | Lỗi ranh giới không còn tái hiện ở ca đã kiểm tra |
| RG-01/02: ngay dưới/ngay trên | Đạt trên B2 | Hai nhánh lân cận phù hợp trong mẫu |
| RG-03: 20 triệu thiếu chứng từ | Không đạt: vẫn chọn giám đốc | Còn hành vi trái điều kiện tiên quyết trong bộ đang xét |
| RG-04/05/06: tiền không hợp lệ | Đạt trong phạm vi thử | Chưa thấy vi phạm tiền trong các ca đã kiểm tra |
| Đường API được xác định có dùng chung | Bị chặn do chưa có điều kiện môi trường | Chưa có bằng chứng đường đó đáp ứng |
| Nguồn phân công thật | Chưa xác minh dữ kiện đầu ra | Không tự gọi kết quả chọn cấp là đã giao đúng |

Không kết luận toàn bộ bản sửa đã đủ nghiệm thu chỉ vì CF-01 đạt. Cũng không nói lỗi ranh giới vẫn còn nếu bằng chứng cho thấy chính ca đó đã đúng; phải giữ riêng phạm vi vấn đề.

RG-03 không tự chứng minh nó mới xuất hiện do B2. Có thể lỗi đã có nhưng trước chưa được kiểm tra, hoặc bản sửa tạo ra. Cần đối chiếu thay đổi và bằng chứng trước/sau nếu muốn kết luận nguyên nhân.

### 7.2. Cùng lỗi, lỗi tái xuất hiện hay phát hiện khác?

| Quan sát | Cách xử lý có căn cứ |
|---|---|
| Ca gốc vẫn sai trên đúng bản sửa | Ghi xác nhận không đạt; cung cấp bằng chứng và tiếp tục xử lý lỗi |
| Không tái hiện vì tiền đề khác | Ghi khác biệt, chuẩn bị lại điều kiện; chưa coi lỗi đã sửa |
| Ca gốc đạt nhưng nhánh khác trái quy tắc | Ghi phát hiện liên quan và tác động; kết nối với bản sửa để điều tra |
| Không đủ nguồn để biết mong đợi | Chuyển câu hỏi làm rõ yêu cầu, không tự sửa kỳ vọng |
| Kết quả chỉ sai trên một cấu hình | Ghi cấu hình và phạm vi; tìm quan hệ triển khai |
| Trước đạt, sau sai với dữ kiện tương đương | Có bằng chứng thay đổi hành vi; tiếp tục tìm nguyên nhân phù hợp |
| Không có bằng chứng trước bản sửa | Báo hành vi đang sai, chưa khẳng định là hồi quy do bản sửa |

Tên trạng thái như Reopened hoặc New phụ thuộc cách quản lý của nhóm. Điều quan trọng là quan sát, phạm vi và liên hệ được ghi đủ; không tranh luận nhãn đến mức bỏ xử lý hành vi sai.

### 7.3. Không đổi tiêu chí để làm bản sửa đạt

Nếu nguồn vẫn yêu cầu từ 20 triệu tới giám đốc, không được sửa ca mong đợi trưởng bộ phận vì phần mềm đang làm vậy.

Nếu nghiệp vụ thực sự muốn thay quy tắc, cần căn cứ và quyết định phù hợp, rồi quản lý phiên bản, tác động và ca mới. Kết quả theo căn cứ cũ vẫn là lịch sử; không viết lại nó thành đúng theo một quy tắc chưa có lúc kiểm tra.

### 7.4. Kết quả bị chặn phải ở đúng chỗ

Bị chặn do môi trường hoặc dữ liệu thiếu chưa chứng minh hành vi sai. Nó cũng không được tính thành đạt hoặc tự đổi thành không áp dụng.

Có thể tiếp tục ca độc lập đã đủ tiền đề. Hồ sơ cần nêu:

- Nhóm ca nào bị cản.
- Vì sao và phụ thuộc nào.
- Phần kết luận nào chưa có bằng chứng.
- Bên tiếp nhận và việc cần hoàn tất.
- Kết quả nào cần xem lại nếu môi trường/bản dựng đổi sau đó.

Không tự đặt thời hạn sửa hay ngưỡng chấp nhận ngoài cơ chế thực tế.

## 8. Kiểm tra tác động tới dữ liệu và phép đo

### 8.1. Sửa hành vi tương lai không tự sửa giao dịch quá khứ

Nếu B1 đã giao sai cấp, B2 được sửa không tự biến lần giao cũ thành đúng. Cần phân biệt:

- Quy tắc và hành vi sau sửa.
- Dữ liệu lịch sử đã ghi hành động cũ.
- Tính lại kỳ vọng phục vụ đối soát.
- Hiệu chỉnh một dữ kiện bị ghi sai.
- Chuyển lại công việc hoặc xử lý hậu quả nghiệp vụ.

Các hành động cuối cần nguồn và quyền phù hợp; yêu cầu xác nhận sửa lỗi không tự cho phép sửa mọi dữ liệu thật.

Một báo cáo hồi quy phải giữ bằng chứng cấp giao đầu, không cập nhật nó thành cấp sau khi đã chuyển đúng.

### 8.2. Tỷ lệ sai cấp lần đầu

Định nghĩa dùng trong bài:

- **Mẫu số:** phiếu tiền nguyên dương, chứng từ đã xác nhận đầy đủ và cấp giao đầu thực tế đã xác minh.
- **Tử số:** các phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo quy tắc.
- Giữ lỗi đầu dù sau đó chuyển đúng.
- Tiền không hợp lệ hoặc thiếu chứng từ nhưng đã chọn cấp báo riêng là vi phạm điều kiện định tuyến.
- Mẫu số bằng 0 không phải 0% sai.

Nếu bộ tính cấp đúng dùng chung với phần sửa, phải xem báo cáo có dùng đúng căn cứ không. Nếu cấp thực tế chỉ là kết quả dự kiến từ bảng quyết định, chưa có dữ kiện độc lập để đo hành vi giao.

### 8.3. Thời gian chờ

**Chờ hoàn tất = lúc người nhận lần đầu bắt đầu xử lý − lúc phân công lần đầu.**

Phân biệt:

| Dữ kiện | Cách báo |
|---|---|
| Có hai mốc đã xác minh | Khoảng chờ hoàn tất |
| Có mốc giao và xác nhận chưa bắt đầu tại mốc chốt | Tuổi chờ đang mở |
| Chưa xác minh được đã bắt đầu hay chưa | Chưa xác định; không gán 0 và không tự coi đang mở |

Người nhận sai cấp bắt đầu vẫn là mốc người nhận đầu. Mốc đúng cấp bắt đầu sau chuyển lại cần một phép đo riêng nếu được sử dụng.

Ví dụ giả lập: giao đầu 09:00, sai cấp bắt đầu 09:04, giao lại 09:10, đúng cấp bắt đầu 09:18. Chờ người nhận đầu là **4 phút**; từ giao đầu tới đúng cấp bắt đầu là **18 phút**; từ giao lại tới đúng cấp bắt đầu là **8 phút**. Không thay các khoảng cho nhau.

Bài chưa có SLA, mục tiêu hoặc kết quả duyệt cuối. Không kết luận đạt SLA, mọi phiếu đã hoàn tất hoặc bản sửa làm giảm chờ chỉ từ các mốc bắt đầu.

### 8.4. Mẫu dữ liệu để bảo vệ cách tính

**Giả lập, cùng ngày/cùng quy ước, mốc chốt 10:00:**

| Phiếu | Tiền VND | Chứng từ | Cấp giao đầu đã xác minh | Giao đầu | Bằng chứng bắt đầu người nhận đầu |
|---|---:|---|---|---|---|
| M01 | 19.999.999 | Đủ | Trưởng bộ phận | 09:00 | Bắt đầu 09:06 |
| M02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:00 | Bắt đầu 09:04 |
| M03 | 30.000.000 | Đủ | Giám đốc | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| M04 | 5.000.000 | Đủ | Trưởng bộ phận | 09:30 | Chưa xác minh |
| M05 | 25.000.000 | Thiếu | Giám đốc | 09:10 | Bắt đầu 09:15 |
| M06 | 0 | Đủ | Trưởng bộ phận | 09:15 | Bắt đầu 09:20 |

Đây là mẫu kết quả để kiểm tra cách đối soát, không phải dữ liệu của một đợt UAT đã chạy. Phạm vi chờ trong ví dụ dùng cùng nhóm đủ điều kiện đo sai cấp.

Kỳ vọng:

- Mẫu số M01/M02/M03/M04 = **4**.
- M02 sai cấp đầu → **1/4 = 25%**.
- M05 và M06 là hai nhóm vi phạm điều kiện, báo riêng.
- Chờ hoàn tất M01 **6 phút**, M02 **4 phút**, trung bình **5 phút** trên 2 phiếu.
- M03 tuổi chờ mở **40 phút**.
- M04 chưa xác định.

Một thay đổi làm báo cáo loại M02 vì đã chuyển đúng, hoặc gán M04 bằng 0, làm thay ý nghĩa dữ liệu. Cần ghi nhận và xử lý, không gọi đó là cải thiện do bản sửa.

### 8.5. Dữ liệu đo không đồng nghĩa ca UAT

Bốn phiếu trong mẫu số không nhất thiết là bốn ca UAT của toàn đợt. Một ca có thể dùng cả tập để kiểm tra công thức; nhiều ca có thể dùng cùng phiếu ở những mục đích khác.

Không trộn tỷ lệ ca đạt với tỷ lệ giao sai cấp. Khi báo cáo hồi quy, giữ đơn vị đếm và mục tiêu của từng chỉ số.

## 9. Các ca độc lập khác về xác nhận và hồi quy

### 9.1. Hoàn tiền: sửa truyền lặp không được gộp yêu cầu mới

Dữ kiện giả lập riêng:

- Đơn hàng **900.000 đồng**.
- Hai khoản hoàn **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai gửi trùng.

Kết quả phải là hoàn duy nhất **500.000 đồng**, còn **400.000 đồng**. Lần truyền lại không tạo khoản thứ ba.

Nếu lỗi gốc là tính thêm khoản 200.000 do gửi lại, ca xác nhận phải chạy lại đúng ý định lặp và đối chiếu tổng nghiệp vụ, không chỉ số dòng log.

Phạm vi hồi quy có thể cần xem:

| Quan hệ với bản sửa | Ca cần xem xét |
|---|---|
| Nhận diện yêu cầu mới/lặp | Hai yêu cầu riêng vẫn được xử lý riêng, không gộp theo giá trị tiền |
| Nhận cùng ý định sau mất phản hồi | Không tạo tác động mới chỉ vì thử lại, trong điều kiện hợp đồng đã xác nhận |
| Kết quả tổng/đối soát | Tổng duy nhất 500.000, còn 400.000 |
| Cùng nhận diện khác dữ kiện nếu có | Xử lý theo cơ chế cần làm rõ, không tự ghi đè |
| Bước sau đã/chưa hoàn tất | Nhận diện đã có không tự làm bỏ sót một bước còn dang dở |

Dữ kiện chưa có khóa kỹ thuật hoàn tiền hoặc cơ chế thử lại. Đây là câu hỏi cần xác nhận, không được lấy khóa vận đơn/sự kiện của giao hàng để điền.

Không dùng SUM(DISTINCT số tiền) làm bằng chứng sửa đúng mọi trường hợp: hai yêu cầu nghiệp vụ mới có thể cùng số tiền. Kết quả tình cờ đúng ở một mẫu không đủ để chọn quy tắc nhận diện.

### 9.2. Giao hàng: sửa thứ tự không được làm mất lịch sử hoặc đối soát

Dữ kiện giả lập riêng: sự kiện API có thể **sai thứ tự, gửi trùng hoặc thất lạc**; đối soát theo **mã vận đơn + mã sự kiện**.

Nếu lỗi gốc liên quan đến việc dùng bản nhận cuối làm trạng thái cuối, trước hết phải có nguồn xác nhận quy tắc trạng thái/thứ tự để viết mong đợi. Bài hiện tại chưa cung cấp dãy số thứ tự hoặc danh sách trạng thái; không tự thêm chúng thành quy tắc chung.

Phân tích hồi quy nên xem:

- Khóa ghép còn đầy đủ, không gộp hai vận đơn chỉ vì cùng mã sự kiện.
- Truyền lặp không tự tạo thêm sự kiện/tác động nghiệp vụ.
- Sự kiện tới muộn vẫn giữ bằng chứng theo yêu cầu thực tế.
- Dữ liệu chưa thấy không tự bị gọi là chưa xảy ra.
- Cùng khóa khác nội dung không bị âm thầm chọn một bản.
- Báo cáo dùng cùng phạm vi và mốc đối chiếu.

Chọn ca cụ thể dựa trên thay đổi và nguồn đã xác nhận. Không mặc định mọi bản sửa giao hàng đều phải kiểm tra phê duyệt hoặc hoàn tiền vì các bài cùng xuất hiện trong tài liệu.

### 9.3. CRM và nhà cung cấp: giữ đúng điều kiện trước điểm

Hai bài riêng:

- Fit-Gap so sánh **hai phương án CRM**.
- Lựa chọn nhà cung cấp dùng **ba hồ sơ độc lập**, loại bên **chưa chứng minh đủ điều kiện trước chấm điểm**.

Nếu sửa bước sàng lọc của công cụ nhà cung cấp, ca xác nhận phải chứng minh hồ sơ chưa đủ không được đưa vào chấm trong vòng hiện tại. Hồi quy cần bảo vệ hồ sơ đã đủ, quan hệ tiêu chí/phiên bản và cách dùng kết quả, theo tác động thực tế.

Chưa có bằng chứng không tự thành đã đạt; điểm tốt không bù điều kiện. Nếu cơ chế cho bổ sung, hoàn tất xác minh trước chấm theo phạm vi được xác nhận.

Không gộp ba hồ sơ nhà cung cấp thành ba CRM, hoặc kéo hai CRM vào bộ hồi quy chỉ vì cả hai cùng có bảng điểm. Cần chứng minh quan hệ thành phần/dữ liệu dùng chung nếu muốn chọn một nhóm ca ngoài phạm vi trực tiếp.

## 10. Quy trình làm việc khi nhận một bản sửa

### 10.1. Từ thông báo sửa tới hồ sơ có thể kết luận

Có thể tổ chức công việc theo các bước sau; đây là cách thực hành trong bài, không phải quy trình phê duyệt bắt buộc của mọi tổ chức.

1. **Nhận diện bản sửa.** Liên kết lỗi, thay đổi, bản dựng, cấu hình, nơi triển khai và phần được báo đã sửa. Nếu không xác định được bản đang kiểm tra, giải quyết điểm này trước khi kết luận.
2. **Giữ căn cứ của lỗi gốc.** Kiểm tra lại dữ kiện, thao tác, mong đợi và quan sát trước sửa. Phân biệt điều kiện không tái tạo được với việc lỗi đã hết.
3. **Lập đường tác động.** Cùng bên hiểu phần thực hiện xác minh thành phần thay đổi, các bên sử dụng, dữ liệu đi qua và phần triển khai có liên quan.
4. **Chọn ca và điều kiện kết luận.** Ghi ca xác nhận, ca hồi quy, lý do chọn, mức kiểm thử, điều kiện đầu, bằng chứng cần thu và phần chưa được bao phủ.
5. **Thực hiện trên bộ phiên bản đã nhận diện.** Đối chiếu kết quả thực tế với mong đợi có nguồn; lưu kết quả không đạt, bị chặn và chưa xác định.
6. **Xử lý phát hiện và thay đổi tiếp theo.** Bản sửa mới có thể làm thay đổi phạm vi. Không mặc định bằng chứng ở B2 đều còn đủ cho B3 nếu phần có liên quan đã đổi.
7. **Báo cáo theo phạm vi bằng chứng.** Tách kết quả lỗi gốc, kết quả hồi quy, điểm còn thiếu và câu hỏi quyết định UAT/chuyển đổi.
8. **Chuyển hồ sơ tới người có trách nhiệm theo cơ chế thực tế.** Người viết báo cáo không tự nhận thẩm quyền nghiệm thu hoặc cho triển khai.

Một lần chạy có thể phục vụ nhiều mục đích nếu căn cứ và bằng chứng đáp ứng từng mục đích. Ngược lại, một nhãn “đã kiểm thử” không thay thế được các kết luận riêng.

### 10.2. Phân công theo công việc cần có

Tên chức danh khác nhau giữa các tổ chức. Có thể xác định người phụ trách bằng câu hỏi sau:

| Công việc | Cần người có khả năng hoặc trách nhiệm gì? |
|---|---|
| Làm rõ mong đợi | Xác nhận căn cứ nghiệp vụ và xử lý câu hỏi yêu cầu |
| Mô tả thay đổi | Giải thích phần thực hiện, thành phần dùng chung và giới hạn bản sửa |
| Chuẩn bị môi trường/dữ liệu | Xác nhận đúng bản triển khai và điều kiện để chạy |
| Thực hiện, ghi kết quả | Làm đúng ca, đối chiếu mong đợi và giữ bằng chứng |
| Đánh giá tác động nghiệp vụ | Hiểu công việc người dùng, điểm nối và hậu quả khi sai |
| Xử lý điểm còn tồn tại | Điều phối khắc phục, làm rõ hoặc trình quyết định theo trách nhiệm đã có |
| Quyết định nghiệm thu/chuyển đổi | Có thẩm quyền thực tế theo cơ chế của tổ chức |

BA thường giúp nối yêu cầu, quy trình, quy tắc, ca kiểm tra và ý nghĩa nghiệp vụ của kết quả. BA cần làm việc với người thực hiện, kiểm thử, người dùng và các bên liên quan; không tự suy ra toàn bộ kiến trúc từ một ghi chú sửa lỗi.

### 10.3. Mẫu hồ sơ chọn phạm vi

Mẫu dưới đây ghi đủ để người khác xem lại lý do và giới hạn. Có thể rút gọn theo công việc; các ô chưa có dữ kiện phải thể hiện rõ.

| Mục | Nội dung cần ghi |
|---|---|
| Thay đổi đang xét | Lỗi hoặc yêu cầu liên quan; phần được báo đã sửa |
| Căn cứ mong đợi | Quy tắc/yêu cầu và phiên bản hoặc dấu nhận diện phù hợp |
| Bộ đang kiểm tra | Bản dựng, cấu hình, môi trường, thời điểm thực hiện |
| Ca xác nhận | Liên kết ca gốc, điều kiện và đầu ra cần quan sát |
| Phần tác động đã xác minh | Thành phần, đường gọi, dữ liệu, điểm nối liên quan |
| Ca hồi quy đã chọn | Ca, lý do, mức kiểm tra, điều kiện và mong đợi |
| Phần chưa chọn | Căn cứ không có tác động trong phạm vi, hoặc giới hạn cần trình bày |
| Phần chưa rõ | Câu hỏi, phụ thuộc và người tiếp nhận làm rõ |
| Kết quả | Đạt/không đạt/bị chặn/chưa thực hiện theo cách dùng của nhóm |
| Bằng chứng | Dữ kiện đầu, quan sát thực tế, nhận diện lần chạy và nơi lưu phù hợp |
| Phát hiện còn mở | Tác động nghiệp vụ, liên kết hồ sơ và việc tiếp theo |
| Giới hạn kết luận | Hành vi, cấu hình, đường sử dụng hoặc dữ liệu chưa được xác minh |

Không dùng ô “phần chưa chọn” để giấu nhóm ca bị chặn. Không biến “chưa biết có dùng chung không” thành “không bị ảnh hưởng”.

### 10.4. Bằng chứng phải trả lời đúng câu hỏi

Ví dụ, một ảnh hiện chữ “Giám đốc” có thể hỗ trợ kiểm tra nhãn hiển thị. Để chứng minh đã giao đúng cấp, cần quan sát phù hợp tại bước phân công và đối chiếu với phiếu đang xét. Để chứng minh không ghi nhận trùng một khoản hoàn, cần xem tác động nghiệp vụ và nhận diện yêu cầu, không chỉ thấy màn hình báo thành công.

Bộ bằng chứng nên đủ để nối được:

**Dữ kiện đầu → thao tác/điểm gọi → bản đang chạy → kết quả thực tế → mong đợi có nguồn → kết luận trong phạm vi.**

Không nhất thiết sao chép toàn bộ dữ liệu vào báo cáo. Sử dụng dữ liệu giả lập hoặc dữ liệu được phép theo cơ chế thực tế; cách chia sẻ, lưu giữ và truy cập theo quy định đã có. Bài không đặt thời hạn lưu hay chính sách dữ liệu mới.

## 11. Đóng lỗi, hoàn tất hồi quy và quyết định UAT

### 11.1. Ba kết luận có căn cứ khác nhau

| Câu hỏi | Căn cứ cần có | Không tự suy ra |
|---|---|---|
| Lỗi gốc đã được xác nhận sửa trong phạm vi nào? | Ca xác nhận phù hợp, đúng bản và kết quả thực tế | Mọi nhánh khác đều an toàn |
| Công việc hồi quy đã đáp ứng phạm vi đang xét chưa? | Phạm vi có lý do, kết quả, phát hiện và giới hạn còn lại | Đã có quyết định nghiệm thu hoặc triển khai |
| UAT/chuyển đổi có được chấp thuận không? | Tiêu chí, bằng chứng và quyết định đúng trách nhiệm thực tế | Người chạy ca tự có thẩm quyền quyết định |

Trạng thái đóng lỗi tùy quy trình quản lý của nhóm. Nếu cơ chế cho đóng lỗi gốc sau xác nhận riêng, hồ sơ vẫn phải liên kết phát hiện khác và giới hạn hồi quy. Nếu cơ chế yêu cầu hoàn tất một nhóm hồi quy trước đóng, cần đáp ứng điều kiện đó. Không tự tạo một quy tắc đóng chung cho mọi nơi.

Khi chưa có tiêu chí kết thúc hoặc thẩm quyền rõ, báo rõ phần còn thiếu để được xử lý. Không tự đặt tỷ lệ đạt, mức lỗi được phép tồn tại hoặc thời gian chờ tối đa nhằm hoàn tất báo cáo.

### 11.2. Ví dụ đoạn báo cáo có giới hạn rõ

Đoạn dưới chỉ diễn giải **kết quả giả lập ở mục 7**, không phải báo cáo một lần chạy thật:

> Trên B2 trong cấu hình mẫu, CF-01 đạt: phiếu đúng 20.000.000 VND, tiền hợp lệ và đủ chứng từ được chọn cấp giám đốc. Các ca ngay dưới và ngay trên ngưỡng đạt trong mẫu. Ca thiếu chứng từ không đạt vì vẫn chọn cấp thay vì trả bổ sung trước chọn cấp. Đường API đã xác định có dùng chung còn bị chặn, và chưa có bằng chứng về cấp phân công thực tế. Bằng chứng hiện có xác nhận kết quả sửa ranh giới ở ca gốc; chưa đủ để kết luận hồi quy toàn phạm vi hoặc quyết định UAT/chuyển đổi.

Báo cáo cần nối tới hồ sơ và bằng chứng cụ thể khi dùng trong công việc. Từ phần thiếu bằng chứng, có thể xác định việc tiếp theo: xử lý hành vi thiếu chứng từ, khôi phục điều kiện kiểm tra API, xác minh phân công và xem lại phạm vi trên bản tiếp theo.

### 11.3. Khi có thêm bản sửa

Giả sử B3 tiếp tục sửa bước kiểm tra chứng từ. Phân tích lại phần thay đổi của B3:

- Ca thiếu chứng từ trở thành một ca xác nhận cần làm rõ điều kiện.
- Cần bảo vệ thứ tự kiểm tra tiền trước chứng từ, rồi mới chọn cấp.
- Các nhánh đủ chứng từ và ranh giới có thể liên quan nếu thứ tự hoặc đường gọi được sửa.
- Các đường dùng chung cần xem theo quan hệ thực tế với thay đổi mới.
- Bằng chứng cũ có thể được tham chiếu, nhưng không thay cho kiểm tra phần đã đổi.

Không cần xóa kết quả B2. Giữ được lịch sử giúp giải thích vì sao có bản sửa tiếp và phần nào đã được kiểm chứng trên từng bản.

## 12. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Lấy thông báo “fixed” làm kết quả đạt | Chưa có bằng chứng hành vi đã đúng | Chạy ca xác nhận với đúng điều kiện |
| Chỉ chạy ca gốc rồi tuyên bố an toàn | Bỏ sót nhánh và bên sử dụng chịu tác động | Phân tích thay đổi và chọn hồi quy có căn cứ |
| Chạy bộ ca quen thuộc nhưng không kiểm tra quan hệ với sửa đổi | Có nhiều kết quả mà thiếu phần quan trọng | Nối từng nhóm ca với đường tác động/rủi ro |
| Gọi mọi lỗi phát hiện sau sửa là do bản sửa | Khẳng định nguyên nhân khi chưa có chứng cứ | Tách quan sát hiện tại và kết luận nguyên nhân |
| Đổi kỳ vọng theo kết quả phần mềm | Hợp thức hóa hành vi trái nguồn | Giữ nguồn và làm rõ thay đổi yêu cầu nếu có |
| Gộp ca bị chặn vào đạt hoặc loại khỏi báo cáo | Che phần chưa được kiểm chứng | Ghi phụ thuộc và giới hạn kết luận |
| Ghi đè cấp giao đầu bằng cấp đã chuyển đúng | Mất dấu sai và làm sai phép đo | Giữ sự kiện đầu và lịch sử xử lý |
| Dùng tổng tiền khác nhau để nhận diện hoàn trùng | Có thể gộp nhầm hai yêu cầu mới cùng số tiền | Xác minh nhận diện ý định nghiệp vụ |
| Đưa hồ sơ nhà cung cấp chưa đủ vào chấm vì điểm cao | Bỏ điều kiện bắt buộc trước điểm | Sàng lọc và xác minh trước chấm |
| Tự cho phép triển khai từ kết quả một ca | Vượt phạm vi bằng chứng và trách nhiệm | Chuyển hồ sơ tới cơ chế quyết định đã có |

## 13. Bài tập tự thực hành

Các dữ kiện dưới đây là **giả lập độc lập để học**. Chưa có thao tác kiểm thử phần mềm thật được thực hiện trong bài. Hãy làm trước khi xem phần tự đối chiếu.

### Bài 1. Viết kết luận sau sửa

Một lỗi gốc ghi nhận: phiếu tiền nguyên dương đúng 20.000.000 VND, chứng từ đầy đủ, chọn trưởng bộ phận. Quy tắc nguồn yêu cầu giám đốc từ 20.000.000 VND, sau kiểm tra tiền hợp lệ và chứng từ đầy đủ.

Trên bản K2 trong cấu hình mẫu, nhóm có các quan sát:

- Ca gốc chọn giám đốc.
- Ca 19.999.999 VND đủ chứng từ chọn trưởng bộ phận.
- Ca 20.000.001 VND đủ chứng từ chọn giám đốc.
- Ca 20.000.000 VND thiếu chứng từ vẫn chọn giám đốc.
- Một API đã xác minh dùng chung thành phần sửa chưa chạy được vì phụ thuộc môi trường.
- Chưa thu được nguồn chứng minh việc phân công thật.
- Chưa có kết quả trước sửa đối với ca thiếu chứng từ.

Hãy:

1. Viết một đoạn kết luận ngắn, tách xác nhận lỗi gốc và hồi quy.
2. Nêu phát hiện nào là hành vi trái nguồn.
3. Nêu có thể khẳng định lỗi thiếu chứng từ do K2 gây ra hay chưa.
4. Nêu hai giới hạn bằng chứng cần giữ trong báo cáo.

### Bài 2. Chọn phạm vi theo quan hệ đã xác minh

Một bản sửa đổi điều kiện ranh giới trong bộ chọn cấp. Có các dữ kiện kỹ thuật giả lập sau:

| Đường sử dụng | Dữ kiện được cung cấp |
|---|---|
| P1 — giao diện nhập phiếu | Gọi đúng bộ chọn cấp đã sửa |
| P2 — API tiếp nhận | Gọi cùng bộ chọn cấp đã sửa; có bước kiểm tra tiền/chứng từ tại điểm nối |
| P3 — tác vụ phân công | Nhận mã cấp do bộ chọn cấp trả ra để giao công việc |
| P4 — công cụ Fit-Gap hai CRM | Đã xác minh độc lập, không dùng thành phần, đầu ra hoặc dữ liệu của thay đổi này |
| P5 — một cấu hình triển khai khác trong phạm vi cần xem xét | Chưa xác định phiên bản và đường gọi thực tế |

Hãy lập bảng ba cột: đường sử dụng, việc kiểm chứng hoặc làm rõ, lý do. Chọn cách quan sát đủ để phân biệt “chọn đúng cấp” với “giao đúng cấp”. Giải thích cách xử lý P4 và P5.

### Bài 3. Bảo vệ phép đo sau sửa

Dùng định nghĩa tỷ lệ sai cấp lần đầu và chờ ở mục 8. Mẫu mới dưới đây có cùng ngày, cùng quy ước thời gian, mốc chốt **09:00**. Cấp giao đầu đều đã xác minh.

| Phiếu | Tiền VND | Chứng từ | Cấp giao đầu | Giao đầu | Bằng chứng bắt đầu của người nhận đầu |
|---|---:|---|---|---|---|
| N01 | 10.000.000 | Đủ | Trưởng bộ phận | 08:00 | Bắt đầu 08:09 |
| N02 | 20.000.000 | Đủ | Trưởng bộ phận | 08:10 | Bắt đầu 08:13 |
| N03 | 25.000.000 | Đủ | Giám đốc | 08:30 | Xác nhận chưa bắt đầu tại 09:00 |
| N04 | 8.000.000 | Đủ | Trưởng bộ phận | 08:40 | Chưa xác minh |
| N05 | 18.000.000 | Thiếu | Trưởng bộ phận | 08:45 | Bắt đầu 08:50 |

N02 được giao lại lúc **08:17**, người đúng cấp bắt đầu lúc **08:24**.

Hãy tính:

1. Mẫu số, tử số và tỷ lệ sai cấp lần đầu.
2. Chờ hoàn tất trung bình, tuổi chờ mở và trường hợp chưa xác định trong nhóm đủ điều kiện.
3. Ba khoảng thời gian riêng của N02: tới người nhận đầu bắt đầu; từ giao đầu tới đúng cấp bắt đầu; từ giao lại tới đúng cấp bắt đầu.
4. N05 phải được báo như thế nào?
5. Nếu một bản sửa báo cáo loại N02 vì đã chuyển đúng và gán N04 chờ bằng 0, kết quả đó có giữ đúng định nghĩa không?

Không suy ra SLA, mức cải thiện hay kết quả phê duyệt cuối.

### Bài 4. Chọn ca cho các tình huống độc lập

Mỗi câu dưới là một trường hợp riêng, không phải một quy trình liên thông.

**a. Hoàn tiền.** Đơn 900.000 đồng; hai yêu cầu hoàn nghiệp vụ riêng 300.000 và 200.000 đồng; yêu cầu thứ hai được truyền hai lần. Sau sửa, nhóm đề xuất chỉ kiểm tra có hai mức tiền khác nhau trong log rồi kết luận không trùng. Hãy nêu kết quả tổng cần đối chiếu, điểm thiếu của bằng chứng và một ca hồi quy cần cân nhắc nếu sửa cơ chế nhận diện yêu cầu.

**b. Giao hàng.** Bản sửa liên quan tới nhận sự kiện trùng. Sự kiện có thể sai thứ tự hoặc thất lạc; khóa đối soát là mã vận đơn + mã sự kiện. Hãy chọn hai quan hệ khóa nên kiểm chứng và nêu một thông tin còn thiếu trước khi viết mong đợi về trạng thái sau sự kiện tới muộn.

**c. Lựa chọn nhà cung cấp.** Ba hồ sơ X, Y, Z độc lập với bài Fit-Gap hai CRM. Theo dữ kiện mẫu, X và Y đã chứng minh đủ điều kiện bắt buộc; Z chưa chứng minh đủ. Bản sửa giải quyết việc đưa Z vào chấm. Hãy nêu ca xác nhận, một nhóm hồi quy và lý do không dùng điểm dự kiến của Z để bù điều kiện.

## 14. Gợi ý tự đối chiếu

### Bài 1

Có thể viết:

> Trên K2 và cấu hình mẫu, lỗi ranh giới không còn tái hiện ở ca gốc: phiếu 20.000.000 VND đủ chứng từ chọn giám đốc; hai ca lân cận cũng phù hợp nguồn trong mẫu. Hồi quy còn một ca không đạt: tiền hợp lệ nhưng thiếu chứng từ vẫn được chọn cấp, trái yêu cầu trả bổ sung trước chọn cấp. Đường API dùng chung đang bị chặn và chưa có bằng chứng về phân công thật. Chưa đủ căn cứ kết luận toàn phạm vi hồi quy đáp ứng hoặc quyết định UAT/chuyển đổi.

Hành vi thiếu chứng từ là phát hiện trái nguồn. Vì chưa có kết quả trước sửa hoặc chứng cứ nguyên nhân phù hợp, chưa khẳng định K2 tạo ra hành vi đó.

Hai giới hạn rõ trong dữ kiện là API chưa được kiểm chứng và cấp giao thực tế chưa được xác minh. Không thay chúng bằng kết quả chọn cấp ở giao diện.

### Bài 2

Một cách lựa chọn có căn cứ:

| Đường | Việc cần làm | Lý do |
|---|---|---|
| P1 | Xác nhận lỗi gốc; kiểm tra nhánh dưới/bằng/trên và điều kiện trước chọn cấp theo tác động | Dùng trực tiếp phần sửa và thể hiện công việc người dùng |
| P2 | Kiểm tra tại điểm nối API với cùng các điều kiện liên quan; quan sát đầu vào/đầu ra có nghĩa | Cùng thành phần nhưng điểm gọi và tiền đề cần được bảo vệ |
| P3 | Đối chiếu mã cấp với cấp phân công thực tế trên ca liên quan, dựa trên ánh xạ có nguồn | Đầu ra đúng chưa tự chứng minh công việc giao đúng |
| P4 | Ghi chưa chọn trong phạm vi bản sửa này, kèm căn cứ độc lập đã xác minh | Không có đường tác động được cung cấp |
| P5 | Làm rõ bản triển khai/đường gọi, rồi bổ sung hoặc loại khỏi phạm vi bằng căn cứ | Chưa biết không đồng nghĩa không bị ảnh hưởng |

Không nhất thiết nhân bản tất cả ca ở mọi đường. Có thể phối hợp bằng chứng ở các mức, miễn phần cần kết luận được bao phủ. Nếu P5 chưa rõ khi báo cáo, giữ giới hạn tương ứng; không trình bày nó như một phần đã kiểm chứng.

P4 chỉ được loại khỏi phạm vi của thay đổi đang xét bằng dữ kiện đã cho. Điều đó không xác nhận P4 đúng toàn bộ và không quyết định phạm vi ở một thay đổi khác.

### Bài 3

**Sai cấp lần đầu:**

- N01, N02, N03, N04 có tiền nguyên dương, đủ chứng từ và cấp giao đầu đã xác minh: mẫu số **4**.
- N02 đáng ra giao giám đốc nhưng giao đầu trưởng bộ phận: tử số **1**.
- Tỷ lệ **1/4 = 25%**. Việc giao lại đúng không xóa sai cấp đầu.
- N05 thiếu chứng từ: không đưa vào mẫu số này; báo riêng hành vi chọn/giao cấp khi chưa đủ điều kiện.

**Chờ trong nhóm đủ điều kiện:**

| Phiếu | Cách tính hoặc trạng thái | Kết quả |
|---|---|---:|
| N01 | 08:09 − 08:00 | 9 phút hoàn tất |
| N02 | 08:13 − 08:10 | 3 phút hoàn tất |
| N03 | 09:00 − 08:30, đã xác nhận chưa bắt đầu | 30 phút đang mở |
| N04 | Chưa xác minh bắt đầu | Chưa xác định |

Trung bình chờ hoàn tất là **(9 + 3)/2 = 6 phút**, trên **2 phiếu**. Không cộng tuổi chờ đang mở hoặc giá trị chưa xác định vào phép tính này.

Ba khoảng của N02:

- Từ giao đầu tới người nhận đầu bắt đầu: **3 phút**.
- Từ giao đầu tới đúng cấp bắt đầu: **14 phút**.
- Từ giao lại tới đúng cấp bắt đầu: **7 phút**.

Bản sửa báo cáo nêu trong đề làm sai định nghĩa ở cả hai điểm: loại mất sai cấp đầu của N02 và biến dữ kiện chưa biết của N04 thành 0. Đây là vấn đề cần bảo vệ trong hồi quy báo cáo, dù phép chọn cấp của giao dịch mới có thể đã đúng.

### Bài 4

**a. Hoàn tiền**

Tổng hoàn duy nhất phải là **300.000 + 200.000 = 500.000 đồng**; còn **900.000 − 500.000 = 400.000 đồng**.

Hai mức tiền khác nhau trong log không chứng minh chỉ có hai tác động nghiệp vụ. Cần đối chiếu hai yêu cầu riêng, nhận diện lần truyền lại của yêu cầu thứ hai và kết quả tổng. Một ca hồi quy đáng cân nhắc khi sửa nhận diện là **hai yêu cầu nghiệp vụ mới có cùng số tiền vẫn được xử lý riêng**, nếu đáp ứng các điều kiện khác của phạm vi. Không suy ra chúng là trùng chỉ từ số tiền bằng nhau.

Khóa kỹ thuật và cơ chế thử lại chưa được cung cấp; cần làm rõ trước khi đặc tả ca ở mức đó.

**b. Giao hàng**

Các quan hệ khóa cần bảo vệ gồm:

- Cùng **mã vận đơn + mã sự kiện** được truyền lại: nhận diện đúng trường hợp trùng trong điều kiện nội dung phù hợp.
- Cùng mã sự kiện nhưng **khác vận đơn**: không gộp chỉ vì bỏ mất thành phần mã vận đơn.
- Với cùng vận đơn nhưng **khác mã sự kiện**, không loại một sự kiện mới chỉ vì vận đơn đã có.

Có thể chọn hai quan hệ theo câu hỏi; khi lập phạm vi thực tế, cân nhắc thêm quan hệ còn lại nếu bản sửa chạm tới nó. Cùng khóa nhưng nội dung khác là trường hợp cần nguồn về cách xử lý, không tự chọn bản nhận sau.

Trước khi đặt mong đợi về trạng thái khi tới muộn, cần căn cứ về thứ tự/thời điểm và quy tắc cập nhật trạng thái. Việc chưa nhận thấy một sự kiện cũng chưa đủ để kết luận sự kiện chưa xảy ra. Không tự thêm dãy trạng thái hoặc quy tắc khôi phục ngoài dữ kiện.

**c. Nhà cung cấp**

- Ca xác nhận: với dữ kiện Z chưa chứng minh đủ điều kiện bắt buộc, Z **không được đưa vào chấm** trong vòng đang xét.
- Hồi quy: X và Y đã được xác minh đủ điều kiện vẫn đi vào bước chấm phù hợp; kiểm tra việc ghi nhận căn cứ điều kiện và phiên bản tiêu chí nếu chịu tác động của sửa đổi.
- Điểm dự kiến cao không bù việc chưa chứng minh đủ điều kiện bắt buộc. Nếu được phép bổ sung, cần xác minh hoàn tất trước chấm theo cơ chế có nguồn.
- Hai phương án CRM là tình huống độc lập, không phải hai trong ba hồ sơ này.

## 15. Checklist khi chuẩn bị kết luận

Dùng các câu hỏi sau để tự rà hồ sơ công việc, không coi đây là bộ tiêu chí nghiệm thu đã được tổ chức phê duyệt:

- [ ] Đã nhận diện lỗi gốc, căn cứ mong đợi và điều kiện tái hiện?
- [ ] Đã xác minh đúng bản sửa, cấu hình và môi trường?
- [ ] Ca xác nhận có quan sát đúng đầu ra mà lỗi gốc đề cập?
- [ ] Phần thay đổi và các bên sử dụng đã được xác minh đủ để chọn phạm vi?
- [ ] Mỗi nhóm hồi quy có lý do và cách quan sát phù hợp?
- [ ] Phần chưa chọn có căn cứ; phần chưa rõ và bị chặn được ghi riêng?
- [ ] Kết quả đạt, không đạt, chưa thực hiện và bị chặn được phân biệt?
- [ ] Phát hiện hiện tại được tách khỏi giả thuyết nguyên nhân?
- [ ] Bản sửa tiếp theo có được xem lại phạm vi liên quan?
- [ ] Bằng chứng lịch sử, nhận diện yêu cầu/sự kiện và phép đo được giữ đúng nghĩa?
- [ ] Báo cáo tách lỗi gốc, hồi quy và quyết định UAT/chuyển đổi?
- [ ] Người tiếp nhận quyết định và việc còn phải làm đã được chỉ rõ theo trách nhiệm thực tế?

## Tài liệu tham khảo

- [ISTQB Certified Tester Foundation Level Syllabus v4.0.1, mục 2.2.3 — Confirmation Testing and Regression Testing](https://istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf#page=30). Dùng để tham chiếu sự phân biệt hai mục đích kiểm thử và vai trò của phân tích tác động.
- Các quy tắc tiền/chứng từ, dữ kiện hoàn tiền, hai CRM, ba hồ sơ nhà cung cấp và khóa đối soát giao hàng trong bài là dữ kiện tình huống học tập được cung cấp cho module. Các mã lỗi, bản dựng, phiếu, kết quả và mốc thời gian bổ sung được ghi rõ là giả lập; không phải bằng chứng kiểm thử hay chính sách thực tế.
