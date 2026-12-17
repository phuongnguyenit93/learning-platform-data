# Bảo vệ phương án trước hội đồng và trả lời phản biện bằng số liệu có giới hạn

## 1. Mục tiêu của buổi bảo vệ

Bảo vệ phương án không phải là làm cho mọi người đồng ý với BA. Mục tiêu là giúp người có thẩm quyền chọn một hành động, hiểu căn cứ của hành động đó và biết khi nào phải xem xét lại.

Trong phân tích nghiệp vụ, một đề xuất có thể đi từ khảo sát nhu cầu, mô hình quy trình BPMN, bảng quyết định DMN đến đặc tả và UAT. Nhưng chuỗi tài liệu chỉ có giá trị khi nối được **vấn đề → yêu cầu → bằng chứng → tác động → quyết định**. UAT đạt một phần không tự động chứng minh dữ liệu chuyển đổi đúng, toàn bộ giải pháp sẵn sàng triển khai hay giá trị dài hạn đã được xác nhận.

Sau bài này, bạn có thể:

- Trình bày một khuyến nghị có phạm vi và điều kiện rõ ràng.
- Dùng số liệu trước và sau mà không phóng đại quan hệ nhân quả.
- Phân biệt nghiệm thu chức năng, sẵn sàng chuyển đổi và quyết định triển khai.
- Trả lời phản biện bằng bằng chứng, phần chưa biết và bước kiểm tra tiếp theo.
- Ghi lại trách nhiệm và mốc xem xét lại thay vì nhận thay quyền quyết định.

## 2. Tình huống xuyên suốt: rút ngắn thời gian duyệt mua hàng

Đây là dữ liệu giả lập của tình huống **ho-so-nang-luc-ba**, không phải hồ sơ thực của một tổ chức.

Một BA khảo sát quy trình, lập bảng quyết định và thiết kế ca UAT. Nhóm phát triển cấu hình luồng; chủ quy trình duyệt chính sách; hội đồng quyết định triển khai. Không được biến đóng góp phân tích của BA thành quyền ban hành chính sách hay quyền tự quyết định đưa hệ thống vào vận hành.

### Quy tắc cần bảo vệ

Thứ tự xử lý là một phần của yêu cầu, không chỉ là cách trình bày:

1. Kiểm tra số tiền là **số nguyên dương**. Không hợp lệ thì dừng luồng duyệt thông thường và xử lý lỗi đầu vào theo yêu cầu đã thống nhất.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ, dưới 20 triệu đồng do trưởng bộ phận duyệt; từ 20 triệu đồng do giám đốc duyệt.
4. Người đề nghị không tự duyệt. Nếu người đề nghị trùng người có thẩm quyền theo ngưỡng, cần cơ chế xử lý xung đột được chủ quy trình phê duyệt; BA không tự đặt người thay thế.

Ví dụ, phiếu đúng 20 triệu đồng nhưng thiếu chứng từ phải trả bổ sung, chưa giao cho giám đốc. Phiếu đúng 20 triệu đồng, hợp lệ và đủ chứng từ mới thuộc ngưỡng giám đốc.

### Bằng chứng đang có

| Nhóm bằng chứng | Dữ liệu giả lập |
|---|---|
| Thời gian chờ trước thay đổi | 8, 12, 10, 14 giờ |
| Thời gian chờ sau thay đổi | 5, 7, 6, 6 giờ |
| Mục tiêu | Giảm ít nhất 30% thời gian chờ |
| Sai cấp được phát hiện | Trước: một phiếu 20 triệu đồng chuyển sai cấp; sau: không ghi nhận sai cấp trong mẫu |
| Chuyển đổi dữ liệu | Chuyển 12 phiếu, số dòng khớp nhưng C07 trùng và C09 thiếu |
| Bất đồng | Quản lý muốn triển khai vì UAT đạt; kế toán phản đối vì danh sách chuyển đổi lệch |

Không có dữ liệu về công thao tác, chi phí lao động, khối lượng dài hạn hay thời hạn sửa lỗi. Vì vậy, không được tự quy đổi thành tiết kiệm lương, cam kết ngày triển khai hoặc khẳng định lợi ích đã bền vững.

## 3. Đưa yêu cầu quyết định lên đầu

Một bài bảo vệ tốt cần trả lời sớm: **Hội đồng đang được đề nghị quyết định điều gì?**

“Tình hình dự án tốt” không phải yêu cầu quyết định. “Đề nghị nghiệm thu phần luồng duyệt đã có bằng chứng đạt, nhưng hoãn chuyển đổi cho đến khi xử lý C07/C09 và đối soát lại đạt” là một khuyến nghị có thể xem xét.

Có thể tổ chức phần mở đầu trong một phút theo năm ý:

| Ý | Nội dung cần nói |
|---|---|
| Quyết định cần xin | Nghiệm thu phần nào; hoãn hoặc cho phép hoạt động nào |
| Giá trị quan sát | Mẫu thời gian chờ giảm từ trung bình 11 xuống 6 giờ |
| Rủi ro còn mở | Danh sách chuyển đổi khớp số dòng nhưng sai thành phần khóa |
| Khuyến nghị | Tách nghiệm thu chức năng khỏi điều kiện triển khai và chuyển dữ liệu |
| Điều kiện xem xét lại | Đối soát đủ khóa, đúng đối tượng và số liệu; có xác nhận theo thẩm quyền |

Đừng giấu C07/C09 ở trang cuối để làm câu chuyện đẹp hơn. Sai lệch này trực tiếp thay đổi quyết định mà hội đồng đang cân nhắc.

## 4. Tính đúng và nói đúng số liệu

### 4.1. Trung bình thời gian chờ

Với mỗi giai đoạn, tổng thời gian chờ chia cho số phiếu trong mẫu:

~~~text
Trước = (8 + 12 + 10 + 14) / 4 = 11 giờ
Sau   = (5 + 7 + 6 + 6) / 4   = 6 giờ

Giảm tuyệt đối = 11 - 6 = 5 giờ/phiếu trong mẫu
Giảm tương đối = (11 - 6) / 11 × 100% ≈ 45,45%
~~~

Kết quả quan sát vượt mục tiêu giảm ít nhất 30% trong mẫu này. Có thể nói mức giảm cao hơn mục tiêu khoảng **15,45 điểm phần trăm**, không phải “cao hơn 15,45%”.

Cách phát biểu phù hợp:

> Trong hai mẫu, mỗi mẫu bốn phiếu, thời gian chờ trung bình giảm từ 11 xuống 6 giờ, tương đương khoảng 45,45%. Đây là kết quả quan sát trong mẫu, chưa đủ để suy rộng cho toàn bộ vận hành.

Cách phát biểu không phù hợp:

> Giải pháp đã chứng minh giảm 45,45% chi phí nhân sự.

Sai ở hai chỗ: thời gian chờ không phải công thao tác, và dữ liệu trước/sau ít quan sát chưa tách được ảnh hưởng của giải pháp khỏi khác biệt về loại phiếu, tải công việc hoặc điều kiện đo.

### 4.2. Chốt cách đo trước khi kết luận

Nếu trước thay đổi tính từ lúc gửi phiếu, còn sau thay đổi chỉ tính từ lúc đủ chứng từ, mức giảm không còn so sánh cùng một đại lượng. BA cần ghi rõ:

- Thời điểm bắt đầu và kết thúc của “thời gian chờ”.
- Dùng giờ liên tục hay giờ làm việc; hai giai đoạn phải nhất quán.
- Cách xử lý phiếu trả bổ sung, gửi lại, hủy hoặc chưa hoàn thành.
- Cách chọn mẫu và các khác biệt đáng chú ý giữa hai giai đoạn.
- Nguồn thời gian, phiên bản dữ liệu và người xác nhận.

Với dữ kiện bài tập, ta tính được trung bình theo số đã cho. Nhưng để dùng kết quả trong quyết định triển khai thật, cần xác minh các định nghĩa đo trên. Không thể điền bằng giả định rồi trình bày như sự thật đã kiểm chứng.

### 4.3. Tỷ lệ sai cấp cần mẫu số có ý nghĩa

Có thể định nghĩa:

~~~text
Tỷ lệ sai cấp =
  Số phiếu được giao sai cấp theo quy tắc đã duyệt
  / Số phiếu thuộc phạm vi cần giao cấp duyệt và được kiểm tra
  × 100%
~~~

Phạm vi này cần tách khỏi phiếu số tiền không hợp lệ hoặc phiếu đang thiếu chứng từ. Việc giao cấp duyệt khi chưa đủ điều kiện cũng là một vi phạm cần ghi nhận, không được làm biến mất bằng cách loại khỏi báo cáo.

**Nếu** cả bốn phiếu mỗi giai đoạn đều hợp lệ, đủ chứng từ và đã được đối chiếu cấp duyệt, tỷ lệ sai cấp trong mẫu là 1/4 = 25% trước và 0/4 = 0% sau. Khi trình bày phải xác nhận điều kiện mẫu số này; dữ liệu thời gian chờ tự nó chưa chứng minh điều kiện đó.

“Không phát hiện lỗi trong bốn phiếu” không đồng nghĩa “hệ thống không thể sai cấp”. Cần bằng chứng UAT cho ngưỡng 20 triệu đồng, thứ tự kiểm tra chứng từ và kiểm soát tự duyệt, chứ không chỉ một tỷ lệ tổng hợp.

## 5. Lập bản đồ bằng chứng thay vì liệt kê tài liệu

Hội đồng không cần nghe toàn bộ tài liệu BA. Họ cần biết mỗi kết luận dựa vào đâu và khoảng trống nào có thể đổi quyết định.

| Nhận định muốn bảo vệ | Bằng chứng cần chỉ ra | Giới hạn phải nói |
|---|---|---|
| Luồng đáp ứng chính sách | Quy tắc được chủ quy trình duyệt, mô hình và ca UAT truy vết tới từng quy tắc | Cấu hình đúng ngưỡng chưa chứng minh dữ liệu chuyển đổi đúng |
| Thời gian chờ đã cải thiện trong mẫu | Dữ liệu gốc, định nghĩa đo và phép tính 11 → 6 giờ | Mỗi giai đoạn chỉ có bốn quan sát |
| Kiểm soát cấp duyệt có tiến bộ | Phiếu lỗi trước, kết quả kiểm tra sau, phạm vi và mẫu số | Không có lỗi quan sát không phải không còn rủi ro |
| Chưa sẵn sàng chuyển dữ liệu | Đối soát nguồn/đích theo khóa, C07 trùng và C09 thiếu | Khớp 12 dòng không xác nhận đủ 12 phiếu đúng |
| Có thể nghiệm thu riêng phần duyệt | Phạm vi UAT, kết quả thực thi, lỗi mở và người xác nhận | Không dùng chữ “nghiệm thu” để mở rộng sang toàn bộ dự án |

BPMN giúp chỉ ra bước trả bổ sung và điểm kiểm soát trong quy trình. Bảng quyết định DMN giúp làm rõ điều kiện và đầu ra theo thứ tự nghiệp vụ. Ca UAT chứng minh hành vi trong các tình huống đã chạy. Đối soát dữ liệu, bằng SQL hoặc công cụ phù hợp, kiểm tra khóa, đối tượng và số liệu. Không tài liệu nào thay thế tất cả các loại bằng chứng còn lại.

Khi dùng bằng chứng trong hồ sơ năng lực hoặc buổi phỏng vấn, giữ dữ liệu giả lập hoặc đã được phép ẩn danh. Nêu đúng phần cá nhân thực hiện, người cấu hình và người ký duyệt.

## 6. Tách hai phương án và đánh đổi

Trong tình huống này, có thể đưa hai phương án quyết định sau. Đây là các phương án cho buổi bảo vệ, không phải bài Fit-Gap CRM hay bài chấm nhà cung cấp.

| Nội dung | A. Triển khai ngay dựa trên UAT đạt | B. Nghiệm thu phần duyệt, hoãn chuyển đổi |
|---|---|---|
| Điểm thuận lợi | Có thể đưa chức năng vào dùng sớm hơn nếu triển khai được chấp thuận | Giữ lại kết quả chức năng đã chứng minh, chặn sai lệch dữ liệu đã biết |
| Rủi ro | C07 trùng, C09 thiếu vẫn tồn tại; có thể xử lý nhầm hoặc bỏ sót phiếu | Lợi ích vận hành đầy đủ bị chậm; cần công sửa và đối soát lại |
| Bằng chứng còn thiếu | Chưa có căn cứ coi chuyển đổi là đạt | Cần kết quả sửa, đối soát lại và xác nhận điều kiện triển khai |
| Khuyến nghị BA | Không khuyến nghị dựa trên hồ sơ hiện có | Khuyến nghị có điều kiện, trình hội đồng quyết định |

Đừng gán sẵn số tiền thiệt hại cho C07 hoặc C09 vì chưa có số tiền và trạng thái từng phiếu. Có thể giải thích cơ chế ảnh hưởng: trùng có thể dẫn đến xử lý lặp; thiếu có thể làm bỏ sót hồ sơ. Mức ảnh hưởng cụ thể cần kiểm tra thêm.

### Điều kiện chặn chuyển đổi

“Đã sửa dữ liệu” quá mơ hồ. Điều kiện xem xét lại nên kiểm tra được:

1. Tập nguồn được chốt để đối soát có đủ 12 khóa phiếu duy nhất.
2. Tập đích khớp tập khóa nguồn, không trùng, không thiếu và không thừa; kiểm tra riêng C07 và C09.
3. Mỗi khóa gắn đúng đối tượng, số tiền và các trường nghiệp vụ đã thống nhất phải đối soát.
4. Có bằng chứng xử lý nguyên nhân sai lệch và kết quả chạy kiểm tra lại.
5. Người có thẩm quyền xác nhận dữ liệu và quyết định triển khai theo phân công đã chốt.

Không sửa tên C07 thành C09 chỉ để số khóa trông đủ. Phải khôi phục đúng bản ghi từ nguồn kiểm soát và xác minh nội dung.

Nếu hội đồng chưa chốt người xác nhận hoặc phạm vi trường cần đối soát, ghi đây là quyết định còn thiếu. Không đánh dấu điều kiện đã đạt.

## 7. Trả lời phản biện theo bốn bước

Một cấu trúc ngắn giúp tránh nói vòng hoặc bảo vệ ý kiến bằng uy tín cá nhân:

1. **Làm rõ:** Người hỏi đang phản đối số liệu, phạm vi nghiệm thu hay quyền quyết định?
2. **Trả lời trực tiếp:** Nêu điều biết chắc, không né câu hỏi.
3. **Dẫn bằng chứng và giới hạn:** Chỉ số, ca kiểm thử hoặc sai lệch nào hỗ trợ kết luận?
4. **Đề xuất bước tiếp theo:** Ai cần kiểm tra gì, điều kiện nào đóng vấn đề?

### Phản biện 1: “UAT đạt rồi, sao chưa triển khai?”

> UAT đạt cho phần luồng duyệt không xác nhận chuyển đổi dữ liệu đạt. Danh sách đích khớp 12 dòng nhưng C07 bị trùng và C09 thiếu. Tôi đề nghị ghi nhận nghiệm thu phần duyệt trong phạm vi đã kiểm thử, hoãn chuyển đổi và trình lại khi đối soát theo khóa, đối tượng và số liệu đều đạt. Hội đồng quyết định triển khai; BA cung cấp căn cứ và điều kiện.

Điểm mạnh của câu trả lời là phân biệt hai loại quyết định, không phủ nhận công sức của nhóm phát triển và không gạt phản đối của kế toán sang “lỗi nhỏ”.

### Phản biện 2: “Giảm 45,45% thì tiết kiệm bao nhiêu lương?”

> Chưa đủ dữ liệu để tính tiết kiệm lương. Con số này đo thời gian chờ, không đo thời gian nhân viên thao tác. Muốn ước lượng công lao động cần đo riêng thời gian thao tác và khối lượng phù hợp; không lấy năm giờ chờ giảm được nhân ngay với đơn giá lao động.

Không cần bịa một giá trị để trông có định hướng kinh doanh. Chỉ ra dữ liệu cần thu thập là một câu trả lời có ích.

### Phản biện 3: “Sau thay đổi không sai cấp, vậy kiểm soát đã hoàn tất?”

> Chỉ có thể nói không ghi nhận sai cấp trong mẫu sau. Tôi cần xác nhận mẫu số, đồng thời đối chiếu kết quả UAT cho số tiền không hợp lệ, thiếu chứng từ, mốc 20 triệu đồng và trường hợp người đề nghị trùng người duyệt. Chưa có bằng chứng thì chưa kết luận kiểm soát hoàn tất.

### Phản biện 4: “Kế toán chỉ lo một bản ghi thiếu và một bản ghi trùng?”

> Đây không chỉ là chênh số lượng. C07 và C09 cho thấy danh sách có thể sai thành phần dù tổng dòng khớp. Cần xác định phiếu nào bị ảnh hưởng và kiểm tra nội dung theo khóa. Chưa có dữ liệu để khẳng định giá trị tiền bị ảnh hưởng, nhưng đã có đủ căn cứ không coi chuyển đổi là đạt.

### Phản biện 5: “Nếu phải hoãn, bao giờ xem lại và quay về thế nào?”

> Đề nghị chốt người phụ trách sửa và thời hạn cung cấp kết quả ngay tại cuộc họp. Mốc xem xét lại chỉ thực hiện khi có báo cáo đối soát lại đạt. Trước khi triển khai cần thống nhất điểm dừng, người có quyền kích hoạt quay về và cách kiểm soát các phiếu đã xử lý, tránh thao tác lặp khi trở lại trạng thái trước.

Dữ liệu bài tập chưa có ngày cụ thể hoặc phương án quay về đã phê duyệt. Vì thế đây là đề xuất cần thống nhất, không phải lời khẳng định đội dự án đã chuẩn bị xong.

## 8. Chốt cuộc họp bằng bản ghi quyết định

Một cuộc họp có thể đạt đồng thuận về chức năng nhưng chưa đạt đồng thuận về triển khai. Biên bản phải giữ được khác biệt đó.

Mẫu ghi ngắn:

| Trường | Cách ghi trong tình huống |
|---|---|
| Quyết định cần chốt | Nghiệm thu riêng phần duyệt; điều kiện chuyển đổi và triển khai |
| Khuyến nghị của BA | Chưa chuyển dữ liệu khi C07/C09 chưa được xử lý và đối soát đạt |
| Căn cứ | Kết quả UAT theo phạm vi, số liệu chờ 11 → 6 giờ, sai lệch nguồn/đích |
| Giới hạn | Mẫu bốn phiếu mỗi giai đoạn; chưa chứng minh tiết kiệm lương hoặc hiệu quả dài hạn |
| Người quyết định | Hội đồng theo thẩm quyền; không ghi BA là người phê duyệt thay |
| Việc còn mở | Chốt người sửa, người xác nhận, thời hạn, điều kiện kiểm tra lại và quay về |
| Trạng thái | Ghi đúng quyết định thực tế; nếu chưa họp thì ghi “đề xuất/chưa phê duyệt” |

Phân định trách nhiệm:

- BA phân tích, truy vết, làm rõ bất đồng và trình khuyến nghị.
- Nhóm phát triển cấu hình luồng và cung cấp bằng chứng kỹ thuật theo phân công.
- Chủ quy trình phê duyệt chính sách và giải quyết khoảng trống chính sách.
- Người xác nhận dữ liệu phải được chỉ định; không mặc định kế toán có mọi quyền chỉ vì họ phát hiện sai lệch.
- Hội đồng quyết định triển khai trong thẩm quyền của mình.

## 9. Bài thực hành: bảo vệ trong 15 phút

### Đề bài

Dùng duy nhất hồ sơ giả lập ở mục 2. Không bổ sung hồ sơ thật hay giả định đã có phê duyệt.

Chuẩn bị một trang quyết định gồm:

1. Khuyến nghị trong tối đa ba câu, tách nghiệm thu phần duyệt và triển khai.
2. Phép tính thời gian chờ, kết luận có thể rút ra và hai điều chưa thể kết luận.
3. Cách báo cáo sai cấp, nêu rõ điều kiện của mẫu số.
4. So sánh hai phương án A/B với ít nhất một đánh đổi của mỗi phương án.
5. Ba điều kiện tối thiểu để trình xem xét lại chuyển đổi.
6. Vai trò của BA, người duyệt chính sách và người quyết định triển khai.

Diễn tập:

- 3 phút trình bày khuyến nghị và bằng chứng.
- 8 phút phản biện: một người đóng vai quản lý muốn triển khai, một người đóng vai kế toán phản đối dữ liệu.
- 4 phút chốt điều kiện, trách nhiệm còn thiếu, mốc xem xét lại và nguyên tắc quay về.

Trong diễn tập, người hỏi thêm: “Phiếu thiếu chứng từ đúng 20 triệu thì ai duyệt?” và “Đủ 12 dòng vì sao chưa đạt?”. Người trình bày phải trả lời bằng quy tắc và bằng chứng, không dựa vào cảm giác.

### Tự đối chiếu sau khi làm

Một câu trả lời đạt cần có các điểm sau:

- Trung bình trước 11 giờ, sau 6 giờ; giảm 5 giờ, khoảng 45,45% trong mẫu, vượt mục tiêu 30% trong mẫu.
- Không suy rộng từ bốn phiếu mỗi giai đoạn; không biến thời gian chờ thành công lao động hoặc lợi ích tiền.
- Nếu xác nhận bốn phiếu đều thuộc phạm vi đối chiếu cấp duyệt, tỷ lệ sai cấp là 25% trước và 0% sau; nếu chưa xác nhận thì phải ghi điều kiện, không dùng số như kết luận chắc chắn.
- Phiếu số tiền hợp lệ nhưng thiếu chứng từ được trả bổ sung trước khi chọn cấp duyệt, kể cả đúng 20 triệu đồng.
- C07 trùng và C09 thiếu làm đối soát không đạt dù có 12 dòng. Đòi đủ khóa duy nhất, đúng đối tượng và số liệu, không chỉ đếm dòng.
- Có thể đề xuất nghiệm thu riêng phần duyệt đã có bằng chứng, nhưng không tự đồng nhất với quyền triển khai hay coi toàn bộ dự án đã đạt.
- Có người chịu trách nhiệm, điều kiện kiểm tra lại và nguyên tắc quay về cần phê duyệt; không tự bịa tên người hoặc ngày hoàn thành.

Tự chấm 0–2 điểm mỗi tiêu chí:

| Tiêu chí | 0 điểm | 1 điểm | 2 điểm |
|---|---|---|---|
| Vai trò và thẩm quyền | Nhận thay quyền quyết định hoặc không phân biệt vai trò | Có nêu vai trò nhưng chưa rõ người chốt | Tách người đề xuất, cấu hình, duyệt chính sách và quyết định triển khai |
| Truy vết bằng chứng | Chỉ khẳng định, không có căn cứ | Có số liệu nhưng thiếu điều kiện hoặc dấu vết | Nối kết luận với dữ liệu, UAT, quy tắc và đối soát; nêu khoảng trống |
| Phân tích đánh đổi | Chỉ trình bày một phía | Có hai phương án nhưng đánh đổi chung chung | So sánh được lợi ích, rủi ro và điều kiện của cả hai |
| Giải thích tác động và giới hạn | Phóng đại kết quả hoặc né tác động | Có tác động nhưng chưa rõ giới hạn | Giải thích đúng kết quả trong mẫu, rủi ro C07/C09 và điều chưa biết |

Nếu chưa chỉ ra đóng góp cá nhân, chưa phân biệt quyền quyết định hoặc bỏ qua C07/C09, cần bổ sung trước khi dùng bài trình bày trong hồ sơ năng lực.

## 10. Checklist trước buổi bảo vệ

- Tôi đang xin một quyết định cụ thể hay chỉ báo cáo tiến độ?
- Mỗi con số có đơn vị, phạm vi, mẫu số và cách đo nhất quán không?
- Tôi đã nói rõ “quan sát được” khác “đã chứng minh nguyên nhân” chưa?
- Thứ tự kiểm tra số tiền, chứng từ và cấp duyệt có được giữ đúng không?
- C07/C09 có xuất hiện trong khuyến nghị và điều kiện xem xét lại không?
- UAT, đối soát và quyền triển khai có được tách biệt không?
- Việc chưa biết có người xử lý và điều kiện đóng rõ ràng không?
- Biên bản có ghi đúng điều đã được phê duyệt, thay vì biến đề xuất thành quyết định không?

**Nguyên tắc cốt lõi:** Bảo vệ phương án bằng số liệu có giới hạn là nói đủ chắc về điều đã biết, đủ rõ về điều chưa biết và đủ cụ thể về quyết định nên làm tiếp theo.
