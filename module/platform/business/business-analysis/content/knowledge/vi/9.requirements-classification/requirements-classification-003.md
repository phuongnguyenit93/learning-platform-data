# Nhận diện yêu cầu chuyển đổi chỉ cần trong giai đoạn chuyển tiếp

Một hệ thống mới có thể đáp ứng đúng chức năng nhưng chưa sẵn sàng thay thế cách làm cũ. Dữ liệu đang xử lý có thể chưa chuyển được, người dùng chưa biết thao tác mới, hoặc hai hệ thống cùng nhận giao dịch mà chưa phân định bên chịu trách nhiệm. Những nhu cầu giúp tổ chức đi từ hiện trạng sang trạng thái tương lai cần được nhận diện riêng, với điều kiện hoàn tất rõ ràng.

Bài học thuộc chương **Phân loại yêu cầu** của module **BUSINESS_ANALYSIS**. Yêu cầu chuyển đổi nối các phân tích về quy trình BPMN, quy tắc DMN, dữ liệu, đặc tả và nghiệm thu với việc đưa thay đổi vào sử dụng. Nó còn xuất hiện khi chuyển CRM, đổi nhà cung cấp, chuyển giao trách nhiệm API và chuẩn bị dữ liệu đánh giá sau thay đổi.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt yêu cầu chuyển đổi với yêu cầu vận hành lâu dài và đầu việc kế hoạch.
- Nhận diện nhu cầu về chuyển dữ liệu, công việc đang mở, sẵn sàng người dùng và tính liên tục.
- Viết yêu cầu chuyển đổi có phạm vi, điều kiện áp dụng, tiêu chí chấp nhận và điểm kết thúc.
- Giữ riêng cơ chế tạm thời với dữ liệu hoặc nghĩa vụ cần duy trì sau chuyển đổi.
- Đối chiếu một bộ phiếu giả lập trước khi quyết định kết thúc giai đoạn chuyển tiếp.

## 2. Yêu cầu chuyển đổi là gì?

Yêu cầu chuyển đổi mô tả năng lực hoặc điều kiện cần để đi từ trạng thái hiện tại sang trạng thái tương lai, nhưng không còn cần như một yêu cầu chuyển tiếp khi việc chuyển đổi đã hoàn tất. IIBA nêu các chủ đề điển hình như chuyển đổi dữ liệu, đào tạo và duy trì hoạt động liên tục. [Nguồn: IIBA – Understanding Requirements and Designs](https://www.iiba.org/knowledgehub/the-business-analysis-standard/4-implementing-business-analysis/4-4-understanding-requirements-and-designs/).

Điểm phân biệt là **mục đích và thời hạn sử dụng của năng lực hoặc điều kiện**, không phải việc nó do nhóm dự án hay vận hành thực hiện. Một chức năng báo cáo xây trong dự án vẫn có thể phục vụ lâu dài. Một điều kiện chuẩn bị người dùng chỉ áp dụng cho đợt chuyển sang cách làm mới có thể là yêu cầu chuyển đổi.

### 2.1. Ba câu hỏi nhận diện

1. Điều này tồn tại vì đang chuyển từ cách làm hoặc giải pháp nào sang cách nào?
2. Sau khi chuyển xong, hoạt động thường xuyên còn cần năng lực hoặc điều kiện này không?
3. Bằng chứng nào cho phép xác nhận mục đích chuyển tiếp đã hoàn tất, và phần nào phải tiếp tục được duy trì?

Nếu chưa trả lời được câu thứ ba, yêu cầu có thể bị treo vô thời hạn. Nếu câu thứ hai cho thấy vẫn cần hằng ngày, nên tách phần vận hành lâu dài thay vì gọi toàn bộ là tạm thời.

### 2.2. Tạm thời không có nghĩa bằng chứng hoặc kết quả bị xóa

Cơ chế nhập dữ liệu ban đầu có thể chỉ chạy trong đợt chuyển. Dữ liệu đã nhập, quan hệ mã, lịch sử và bằng chứng đối soát có thể phải tiếp tục tồn tại theo yêu cầu vận hành hoặc cơ chế quản lý thông tin đã xác nhận.

Vì vậy, “kết thúc yêu cầu chuyển đổi” không đồng nghĩa xóa mọi dữ liệu hoặc công cụ liên quan. Cần quyết định phần ngừng dùng, phần lưu, người quản lý và điều kiện truy cập. Không tự đặt thời hạn lưu trữ khi chưa có căn cứ trong bối cảnh thực tế.

## 3. Phân biệt bằng các cặp ví dụ

| Nội dung | Cách phân loại phù hợp | Lý do |
|---|---|---|
| Tự chọn cấp đúng cho mọi phiếu đủ điều kiện sau khi đưa vào dùng. | Yêu cầu giải pháp về chức năng. | Hành vi phải tiếp tục trong vận hành. |
| Chuyển các phiếu đang mở ở thời điểm được chốt sang nơi xử lý mới, có đối soát đầy đủ. | Yêu cầu chuyển đổi. | Cần cho tập công việc tồn tại khi đổi cách làm. |
| Lưu lịch sử phiếu để người vận hành truy lại. | Yêu cầu giải pháp về thông tin và khả năng truy cập. | Tiếp tục cần sau chuyển tiếp. |
| Kiểm tra một lần rằng lịch sử thuộc phạm vi chuyển đã sang đầy đủ và đúng nghĩa. | Yêu cầu chuyển đổi. | Là điều kiện hoàn tất việc chuyển tập dữ liệu. |
| Hướng dẫn nhóm đang dùng hệ thống cũ đạt khả năng xử lý các ca cần thiết trước chuyển giao. | Yêu cầu chuyển đổi về sẵn sàng người dùng. | Hướng vào đợt thay đổi cụ thể. |
| Duy trì tài liệu và hỗ trợ cho nhân viên mới trong vận hành thường xuyên. | Nhu cầu lâu dài; cần đặc tả trách nhiệm hoặc giải pháp phù hợp. | Không hết chỉ vì đợt triển khai ban đầu xong. |
| Chạy công việc chuyển dữ liệu lúc 19:00, do nhóm A thực hiện. | Một phần kế hoạch triển khai. | Nêu ai và khi nào, chưa nêu kết quả chuyển phải đáp ứng. |
| Trong cửa sổ chuyển được chấp thuận, giao dịch phải có đúng một bên xử lý có thẩm quyền và không bị bỏ sót. | Có thể là yêu cầu chuyển đổi về liên tục và trách nhiệm. | Nêu điều kiện phải bảo đảm khi chuyển giao; cần phạm vi và tiêu chí cụ thể. |

Một câu có thể chứa nhiều loại. “Chuyển lịch sử trước 19:00 và cho người dùng tra cứu lâu dài” gồm yêu cầu chuyển, một mốc cần xác minh là ràng buộc hay kế hoạch và một năng lực truy cập lâu dài. Tách chúng giúp nghiệm thu và phân công rõ hơn.

## 4. Những nơi thường phát sinh yêu cầu chuyển đổi

### 4.1. Dữ liệu và công việc đang mở

Cần khảo sát dữ liệu nào chuyển, dữ liệu nào giữ ở nguồn, dữ liệu nào chưa đủ điều kiện và các mã liên kết. Tình trạng hiện tại không chỉ là danh sách bản ghi: một phiếu có thể đang chờ bổ sung, đang trong hàng chờ, đang được xử lý hoặc đã có quyết định.

Cần làm rõ quy tắc xử lý từng trạng thái theo chính sách chuyển được đúng người chấp thuận. Không tự mở lại phiếu đã duyệt, tự phê duyệt phiếu đang chờ hoặc làm lại giao dịch đã hoàn tất chỉ vì muốn dữ liệu đích đồng nhất.

### 4.2. Người dùng và đơn vị vận hành

Người dùng cần thực hiện được những nhiệm vụ nào trước khi chuyển? Nhóm hỗ trợ có biết nhận và xử lý vấn đề không? Người duyệt có đúng quyền không? Ai xác nhận mức sẵn sàng?

“Tổ chức một buổi đào tạo” là hoạt động. Yêu cầu chuyển đổi nên nói điều kiện cần đạt, chẳng hạn các vai trò thuộc phạm vi có thể thực hiện các tình huống được xác định và biết nơi nhận hỗ trợ, được kiểm tra theo cách đã thống nhất. Không tự đặt chuẩn điểm hoặc tỷ lệ hoàn thành khi chưa có dữ kiện.

### 4.3. Chuyển giao trách nhiệm giữa hệ thống hoặc đối tác

Khi hai bên cùng tồn tại trong một khoảng, phải biết ai được nhận giao dịch mới, ai tiếp tục xử lý công việc cũ, thông tin nào đồng bộ và ai giải quyết xung đột. “Chạy song song” chưa đủ nếu cả hai cùng có thể phát lệnh cho một giao dịch.

Có thể cần yêu cầu về dấu mốc chuyển, nguồn có thẩm quyền và cách đối soát những giao dịch đi qua mốc. Cơ chế kỹ thuật cụ thể là phương án thiết kế; BA làm rõ kết quả nghiệp vụ và trách nhiệm cần được bảo đảm.

### 4.4. Dữ liệu đo và đường cơ sở

Sau chuyển đổi, mã, trạng thái hoặc cách ghi sự kiện có thể thay đổi. Cần biết những chỉ số nào còn so sánh được, lịch sử nào đủ dùng và phần thiếu được công bố ra sao.

Một lần chuyển dữ liệu không tạo lại được sự kiện quá khứ chưa từng được ghi. Thời điểm nhập bản ghi vào hệ thống mới không tự trở thành thời điểm vào hàng chờ ban đầu. Cần giữ nguồn và nghĩa dấu thời gian để không làm đẹp thời gian chờ hoặc xóa dấu vết sai cấp trước đây.

## 5. Viết yêu cầu chuyển đổi có thể kiểm chứng

Có thể dùng mẫu:

```text
Mã và mục đích:
Trạng thái hiện tại → trạng thái tương lai:
Đối tượng, thời điểm và phạm vi áp dụng:
Năng lực hoặc điều kiện cần đạt:
Quy tắc, dữ liệu và ngoại lệ:
Bằng chứng/tiêu chí chấp nhận:
Người thực hiện, người xác nhận và người quyết định:
Điều kiện bắt đầu và phụ thuộc:
Điều kiện kết thúc cơ chế chuyển tiếp:
Phần phải tiếp tục duy trì sau đó:
```

### 5.1. Ví dụ yêu cầu dữ liệu ban đầu

**TR-DATA-01 dự thảo:** “Trước khi chuyển quyền xử lý các phiếu thuộc danh sách nguồn được chốt, mỗi mã nguồn phải được đối chiếu với đúng một hồ sơ đích hoặc một trường hợp ngoại lệ được quản lý và đúng thẩm quyền xử lý. Các trường tiền, chứng từ, trạng thái và mã liên kết phải được kiểm tra theo quy tắc đã thống nhất. Không được tự làm tròn, bỏ bản ghi hoặc đưa phiếu thiếu điều kiện vào hàng chờ để hoàn tất chuyển.”

Yêu cầu này còn phải được cụ thể hóa bằng tập dữ liệu, thời điểm, mapping trạng thái, người có quyền và bằng chứng chấp nhận. Nó nêu kết quả, chưa bắt buộc một câu lệnh, công cụ hay định dạng file duy nhất.

### 5.2. Yêu cầu khác với bước kế hoạch và thiết kế

| Lớp | Ví dụ |
|---|---|
| Yêu cầu | Mỗi phiếu nguồn trong phạm vi được đối chiếu đầy đủ, không mất hoặc tạo trùng công việc. |
| Thiết kế | Dùng bảng ánh xạ mã nguồn–mã đích và một cơ chế nhập có kiểm soát. |
| Kế hoạch | Ai chuẩn bị, kiểm tra, chạy thử, chạy chính và báo kết quả lúc nào. |
| Bằng chứng | Danh sách đối chiếu từng phiếu, số lượng, trạng thái, trường sai và quyết định ngoại lệ. |
| Quyết định chuyển giao | Người đủ quyền chấp nhận kết quả và cho phép đổi bên xử lý theo điều kiện. |

Một bảng đếm đủ số bản ghi chưa chứng minh đúng toàn bộ. Có thể thiếu một phiếu và trùng một phiếu khác mà tổng vẫn bằng nhau. Cần khóa liên kết và đối chiếu những trường, trạng thái, quan hệ quan trọng.

## 6. Tình huống chính: chuyển tập phiếu đang mở

### 6.1. Quy tắc nghiệp vụ không thay đổi do chuyển hệ thống

Áp dụng đầy đủ:

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Số tiền hợp lệ nhưng thiếu chứng từ: **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Các hành vi này là yêu cầu vận hành sau chuyển đổi, không hết hiệu lực khi việc nhập dữ liệu ban đầu hoàn tất.

### 6.2. Chính sách chuyển giả lập riêng của bài

Để có đủ dữ kiện thực hành, giả sử người có thẩm quyền đã chấp thuận chính sách sau cho bài này:

- Chuyển sáu phiếu đang mở trong danh sách được chốt tại T0; chưa phiếu nào có quyết định duyệt cuối cùng hoặc giao dịch thanh toán.
- Trước khi cho xử lý tiếp ở nơi mới, đánh giá lại điều kiện và chọn cấp theo quy tắc hiện hành. Đây là chính sách riêng của tập bài, không mặc định áp dụng mọi dự án thực.
- Mỗi phiếu nguồn có một hồ sơ đích giữ liên kết mã và dữ liệu nguồn. Số tiền không hợp lệ được giữ để sửa theo trách nhiệm, chưa tạo lượt duyệt; thiếu chứng từ được đưa về bổ sung, chưa chọn cấp.
- Chỉ mở xử lý ở đích sau khi đối chiếu tập nguồn và trạng thái đạt kết quả đã xác nhận. Trong lúc kiểm tra, nguồn/đích không được cùng phát sinh thao tác duyệt cho cùng phiếu; cách thực hiện kỹ thuật do nhóm chịu trách nhiệm thiết kế.
- Giữ riêng trạng thái nguồn và sự kiện đánh giá lại khi chuyển. Không sửa lịch sử thành có vẻ luôn đúng hoặc coi đánh giá lại là lần định tuyến đầu tiên trong toàn bộ đời phiếu.

Các giả định về quyền và chính sách được nêu rõ để giải bài. Khi áp dụng thực, BA phải khảo sát công việc đang mở, quyết định có hiệu lực và thẩm quyền, không tự ban hành cách đánh giá lại.

### 6.3. Dữ liệu nguồn

Mỗi dòng là một phiếu duy nhất tại T0. Cột hàng chờ là trạng thái hiện tại ở nguồn, chưa đủ để biết lịch sử lần chọn cấp đầu tiên. Tình trạng chứng từ đã được cung cấp như dữ kiện; chưa có danh mục chi tiết hoặc dấu thời gian chờ.

| Mã nguồn | Số tiền (đồng) | Chứng từ | Trạng thái/hàng chờ tại nguồn |
|---|---:|---|---|
| M01 | 0 | Đủ | Chờ trưởng bộ phận |
| M02 | 25.000.000 | Thiếu | Chờ giám đốc |
| M03 | 19.999.999 | Đủ | Chờ giám đốc |
| M04 | 20.000.000 | Đủ | Chờ trưởng bộ phận |
| M05 | 30.000.000 | Đủ | Chờ giám đốc |
| M06 | 1.000.000,5 | Đủ | Chờ trưởng bộ phận |

Dấu chấm phân tách hàng nghìn, dấu phẩy biểu thị thập phân. M06 có phần lẻ, không được tự làm tròn. Bảng cố ý chứa trạng thái nguồn không phù hợp để luyện kiểm tra; việc nguồn đang giữ trạng thái đó chưa làm nó trở thành kết quả đúng ở đích.

## 7. Bài thực hành: phân loại và đặc tả yêu cầu chuyển tiếp

### 7.1. Đề bài

Từ mục 6, hãy làm trước khi xem tự đối chiếu:

1. Xác định trạng thái cần có cho M01–M06 sau đánh giá lại, trước mở xử lý ở đích.
2. Lập ít nhất bốn yêu cầu chuyển đổi, mỗi yêu cầu có mục đích, phạm vi, bằng chứng chấp nhận và điều kiện hoàn tất.
3. Viết hai yêu cầu vận hành lâu dài liên quan, giải thích vì sao chưa được đóng cùng yêu cầu chuyển đổi.
4. Phân biệt điều kiện kết thúc nhập dữ liệu, điều kiện mở xử lý và điều kiện kết thúc hỗ trợ chuyển tiếp.
5. Chỉ ra dữ liệu nào không được tự tạo hoặc ghi đè để làm báo cáo sau chuyển đổi.
6. Phân loại các mục sau:

| Mục | Nội dung |
|---|---|
| C1 | Đối chiếu sáu mã nguồn với sáu hồ sơ đích, đủ dữ liệu và trạng thái trước chuyển giao. |
| C2 | Hệ thống mới định tuyến mọi phiếu đủ điều kiện theo đúng ngưỡng trong vận hành. |
| C3 | Nhóm A chạy thử chuyển dữ liệu vào buổi chiều đã được thống nhất. |
| C4 | Trong đợt chuyển này, các vai trò được giao phải hoàn thành nhiệm vụ mô phỏng đã xác định trước khi nhận công việc tại đích. |
| C5 | Người vận hành có thể truy lại lịch sử phiếu sau chuyển tiếp theo quyền được giao. |
| C6 | Trước mở xử lý, chứng minh chuyển lại có thể thực hiện theo phương án đã được chấp thuận nếu kết quả đối soát không đạt. |
| C7 | Duy trì tiếp nhận và hướng dẫn người mới tham gia trong hoạt động thường xuyên. |

C6 là tình huống yêu cầu chuẩn bị và kiểm chứng, không yêu cầu bạn thực hiện bất kỳ chuyển hệ thống thật nào. Phạm vi, điều kiện và người quyết định phương án trở lại cần được làm rõ khi đặc tả thực tế.

## 8. Tự đối chiếu

### 8.1. Trạng thái đích theo chính sách bài

| Mã | Kết quả sau đánh giá lại | Điều cần giữ riêng |
|---|---|---|
| M01 | Số tiền không hợp lệ; trạng thái cần sửa; chưa chọn cấp và chưa tạo lượt duyệt. | Giá trị nguồn bằng 0 và hàng chờ nguồn, không tự đổi số tiền. |
| M02 | Trả lại bổ sung chứng từ; chưa chọn cấp và chưa tạo lượt duyệt. | Liên kết nguồn và thông tin việc bổ sung. |
| M03 | Chọn trưởng bộ phận. | Lưu việc đánh giá lại, không xóa dấu vết nguồn từng ở giám đốc. |
| M04 | Chọn giám đốc. | Đúng tại mốc 20 triệu; giữ lịch sử nguồn riêng. |
| M05 | Chọn giám đốc. | Chuyển đúng hồ sơ, không tạo hai công việc duyệt. |
| M06 | Số tiền không nguyên; trạng thái cần sửa; chưa chọn cấp và chưa tạo lượt duyệt. | Giữ số tiền có phần lẻ, không làm tròn hoặc bỏ phiếu. |

Có sáu hồ sơ đích liên kết sáu mã nguồn: hai hồ sơ cần sửa tiền, một hồ sơ bổ sung chứng từ và ba hồ sơ đủ điều kiện. Trong ba hồ sơ đủ điều kiện, một đến trưởng bộ phận và hai đến giám đốc. Đây là đối chiếu trạng thái sau đánh giá lại, không phải tỷ lệ sai cấp lần đầu trong lịch sử.

Đối chiếu cần kiểm tra từng mã đúng một hồ sơ, các giá trị nguồn, trạng thái và sự kiện mới. Sáu dòng ở nguồn và sáu ở đích chưa đủ nếu một mã bị trùng và mã khác bị thiếu.

### 8.2. Bốn yêu cầu chuyển đổi mẫu

| Mã | Yêu cầu dự thảo và bằng chứng | Điều kiện hoàn tất chuyển tiếp của mục |
|---|---|---|
| TR01 | Đối chiếu mỗi mã M01–M06 với đúng một hồ sơ đích, giữ nguồn và dữ liệu cần thiết theo mapping đã xác nhận. Bằng chứng gồm danh sách từng mã, trường và ngoại lệ. | Người được giao xác nhận đối soát chấp nhận kết quả của tập đã chốt; phần lệch được xử lý trước mở theo chính sách bài. |
| TR02 | Trước mở xử lý, sáu hồ sơ được đánh giá lại theo đúng thứ tự và có kết quả như bảng mục 8.1. Bằng chứng kiểm tra cả việc không tạo lượt duyệt cho M01, M02, M06. | Kết quả được đúng vai trò nghiệp vụ xác nhận; log đánh giá lại gắn với nguồn và tách lịch sử. |
| TR03 | Trong cửa sổ chuyển giao, mỗi phiếu có đúng một bên được phép phát sinh thao tác duyệt; các thay đổi phát sinh quanh T0 được xác định và đối chiếu theo chính sách đã chấp thuận. | Phân định trách nhiệm đã chuyển sang đích, không còn công việc nguồn chưa được quản lý; có xác nhận của vận hành và người quyết định. |
| TR04 | Các vai trò được chỉ định cho đợt chuyển có khả năng xử lý ca sai tiền, thiếu chứng từ, đủ điều kiện và biết cách tiếp nhận sự cố trước nhận việc ở đích. | Bằng chứng nhiệm vụ và hướng dẫn hỗ trợ đáp ứng tiêu chí được thống nhất; đầu mối vận hành chấp nhận bàn giao. |

TR03 cần bổ sung chính sách xử lý thay đổi phát sinh quanh T0 trước khi thực hiện thật; dữ kiện chỉ xác định tập nguồn ban đầu. Không thể chỉ “dừng hệ thống” rồi giả định không còn giao dịch đang truyền hoặc thao tác đã bắt đầu. Đây là điểm phải phân tích với kỹ thuật và nghiệp vụ.

TR04 không được đóng chỉ vì đã gửi tài liệu hoặc tổ chức một buổi. Bằng chứng cần khớp điều kiện sẵn sàng đã chọn; chuẩn và quyền chấp nhận phải được thống nhất, không tự thêm số điểm trong đáp án.

Hai yêu cầu lâu dài có thể là giữ đúng điều kiện và ngưỡng định tuyến mọi phiếu sau chuyển, cùng khả năng truy lại lịch sử/quan hệ mã theo quyền. Dữ liệu và trách nhiệm duy trì tiếp tục tồn tại dù công việc đối soát ban đầu đã kết thúc.

### 8.3. Phân loại C1–C7

| Mục | Phân loại và lý do |
|---|---|
| C1 | Yêu cầu chuyển đổi: điều kiện đối soát tập ban đầu. |
| C2 | Yêu cầu giải pháp lâu dài: hành vi định tuyến thường xuyên. |
| C3 | Đầu việc kế hoạch; cần liên kết với yêu cầu và bằng chứng, không thay chúng. |
| C4 | Yêu cầu chuyển đổi về sẵn sàng cho đợt cụ thể; cần tiêu chí nhiệm vụ và quyền xác nhận. |
| C5 | Yêu cầu vận hành lâu dài về thông tin/truy cập. Việc nhập lịch sử ban đầu là yêu cầu khác. |
| C6 | Yêu cầu chuyển đổi về khả năng xử lý tình huống không đạt trong cửa sổ chuyển; cần điều kiện kích hoạt và trách nhiệm. |
| C7 | Nhu cầu hỗ trợ liên tục; chưa hết sau đợt chuyển, cần phân tích trách nhiệm hoặc giải pháp thường xuyên. |

C6 không tự nghĩa là cứ có lỗi thì nhóm nào cũng được chuyển lại ngay. Cần người có quyền quyết định, nguồn dữ liệu có thẩm quyền và cách xử lý giao dịch mới đã xuất hiện nếu có. Kết quả cần kiểm chứng trước cam kết triển khai; kế hoạch chi tiết và thiết kế phải đáp ứng yêu cầu đó.

### 8.4. Ba điểm hoàn tất khác nhau

**Hoàn tất nhập:** dữ liệu đã được nạp theo kỹ thuật, chưa tự chứng minh đúng mapping hoặc trạng thái.

**Đủ điều kiện mở xử lý:** đối soát và các điều kiện sẵn sàng đã được đúng người chấp nhận; quyền xử lý được chuyển theo cơ chế. Chưa tự chấm dứt mọi hỗ trợ chuyển tiếp nếu còn thời gian hoặc điều kiện theo dõi đã thống nhất.

**Kết thúc hỗ trợ chuyển tiếp:** các điều kiện bàn giao, tồn đọng và trách nhiệm lâu dài được xác nhận; cơ chế tạm thời có thể ngừng theo quyết định. Những lỗi hoặc nhu cầu thường xuyên chưa hết cần có chủ sở hữu tiếp nhận, không biến mất theo việc đóng dự án.

Không có một số ngày mặc định trong dữ kiện bài. Không tự nói sau bảy ngày là hết chuyển tiếp nếu chưa có tiêu chí và người chấp nhận.

## 9. Đo chờ và sai cấp sau khi chuyển mà không làm sai lịch sử

Có thể đề xuất cách đo cho vận hành thường xuyên:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần xác định phạm vi “lần đầu” của toàn đời phiếu, lượt mới hay giai đoạn sau chuyển; đây là những chỉ số khác nhau nếu đổi đơn vị đếm. Trong bài, cột nguồn chỉ là hàng chờ hiện tại nên chưa biết lịch sử lần chọn đầu. Không dùng bảng mục 6.3 để tính một tỷ lệ sai cấp lịch sử rồi đặt tên như đã có dữ liệu đầy đủ.

Tương tự, chưa có mốc vào/bắt đầu xử lý nên chưa tính được chờ. Không gán T0 hoặc thời điểm nhập làm mốc bắt đầu của mọi phiếu để xóa khoảng đã chờ. Nếu không thể khôi phục nguồn đủ tin cậy, ghi giới hạn và tách cách đánh giá phần có dữ liệu theo quyết định phù hợp.

Trong vận hành thật cần thống nhất giờ làm việc hay giờ liên tục, gửi lại, dữ liệu thiếu và phiếu còn chờ. Phiếu chưa đủ điều kiện vẫn bị chọn cấp là vi phạm tiếp nhận cần theo dõi riêng. Mẫu số bằng 0 thì báo không có tập đánh giá, không coi là sai cấp 0%.

Yêu cầu chuyển đổi có thể là xác minh, chuyển và đối chiếu lịch sử theo tập đã chốt. Yêu cầu ghi nhận sự kiện cho những lượt mới và báo cáo đúng nghĩa là phần tiếp tục cần trong giải pháp tương lai.

## 10. Yêu cầu chuyển đổi trong những tình huống độc lập khác

### 10.1. Hoàn tiền và trạng thái đã xử lý

Đơn 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Nếu hai lần hợp lệ đã hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng.

Khi chuyển dữ liệu, yêu cầu chuyển đổi có thể cần giữ mã yêu cầu, trạng thái hoàn và bằng chứng để không phát lại một lần hoàn đã xong. Điều này phải được đặc tả theo trạng thái thật và quyền xử lý; không tự chạy lại lệnh chỉ vì dữ liệu vừa nhập. Khả năng ngăn tác động trùng đối với các bản gửi lại trong vận hành mới là yêu cầu lâu dài, khác đối soát bộ lịch sử ban đầu.

### 10.2. Chuyển CRM và lựa chọn nhà cung cấp

Bài Fit–Gap so hai phương án CRM cần xem không chỉ chức năng sau triển khai, mà cả khả năng chuyển dữ liệu, công việc đang mở và chuẩn bị người dùng. Tuy nhiên, công sức chuyển một lần và chi phí duy trì thường xuyên phải được tách để đánh giá đúng.

Bài lựa chọn nhà cung cấp có ba hồ sơ độc lập với Fit–Gap. Bên chưa chứng minh đủ điều kiện bị loại trước chấm điểm. Một đề nghị “sẽ hoàn thiện điều kiện trong giai đoạn chuyển đổi” chưa tự cho phép bỏ cổng bắt buộc. Cần phân biệt bằng chứng đủ điều kiện lúc xét chọn với yêu cầu chuyển sau khi có phương án đủ điều kiện và được lựa chọn.

### 10.3. Chuyển luồng API giao hàng

Sự kiện giao có thể sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện. Khi đổi bên nhận hoặc xử lý, có thể cần yêu cầu chuyển về tập sự kiện đang truyền, mã đã xử lý, nguồn kỳ vọng và mốc trách nhiệm. Chỉ chuyển trạng thái cuối mà mất mã sự kiện có thể khiến bản gửi lại tạo tác động trùng.

Cơ chế tạm thời để đối chiếu phần sự kiện đi qua mốc chuyển khác với khả năng xử lý sai thứ tự, trùng và khôi phục thiếu phải tiếp tục trong vận hành. Kết luận thất lạc cần nguồn kỳ vọng cùng điều kiện chờ đã thống nhất; không tự lấy lúc chuyển làm bằng chứng mọi sự kiện chưa thấy đều mất.

## 11. Truy vết và đóng yêu cầu chuyển đổi

Mỗi yêu cầu chuyển nên liên kết với nhu cầu thay đổi, quy tắc/giải pháp tương lai, dữ liệu hoặc nhóm người bị ảnh hưởng, nhiệm vụ triển khai và bằng chứng chấp nhận. Nếu phạm vi giải pháp thay đổi, cần đánh giá tác động đến chuyển dữ liệu, hướng dẫn, đối soát và cơ chế tạm thời.

Trước khi đóng, kiểm tra mục đích đã đạt, ai xác nhận, còn ngoại lệ nào và trách nhiệm nào được chuyển sang vận hành. Ghi rõ phần ngừng, phần tiếp tục và bằng chứng cần giữ theo cơ chế được xác nhận. Không đóng một yêu cầu chỉ vì mốc dự án đã đến hoặc xóa nó khỏi danh sách vì không còn là tính năng được dùng thường xuyên.

Trong hồ sơ năng lực BA, có thể lưu một bảng phân loại, mapping trạng thái và mẫu biên bản đối soát bằng dữ liệu giả lập. Sản phẩm này cần cho thấy bạn đã làm rõ điều kiện để tổ chức chuyển cách làm mà vẫn giữ đúng công việc, dữ liệu và trách nhiệm, thay vì chỉ có kế hoạch cài đặt hệ thống mới.