# Thương tật toàn bộ vĩnh viễn và điều kiện công nhận

> **Điểm cần giữ:** Công nhận tình trạng thương tật là một kết luận theo điều kiện quyền lợi, không phải phép suy luận tự động từ tên bệnh hoặc số ngày nằm viện. Tính được số tiền cũng chưa đủ để ra lệnh chi nếu chưa xác định đúng người nhận và chưa kiểm soát khoản đã trả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt thương tật toàn bộ vĩnh viễn với thương tật bộ phận, mất khả năng lao động và chi phí điều trị.
2. Tách các nhánh công nhận theo tổn thất bộ phận, mất chức năng không hồi phục và tỷ lệ tổn thương cơ thể.
3. Xác định những mốc ngày khác nhau, không dùng ngày tiếp nhận hồ sơ để thay ngày xảy ra sự kiện bảo hiểm.
4. Lập bảng điều kiện công nhận và danh mục bằng chứng cho từng sản phẩm, không áp một ngưỡng chung cho toàn bộ danh mục.
5. Tính quyền lợi còn phải trả từ đúng số tiền bảo hiểm, khoản đã thanh toán và giới hạn có liên quan.
6. Xử lý hồ sơ bổ sung, hồ sơ có dấu hiệu trùng và nhiều yêu cầu cùng sử dụng một hạn mức mà không chi vượt.
7. Mô tả kết quả quyết định, người nhận quyền lợi và tác động đến hợp đồng sao cho có thể truy vết, giải thích và kiểm thử.

## 1. Bối cảnh và phạm vi

Trong nghiệp vụ bảo hiểm nhân thọ và tai nạn, một hồ sơ có chẩn đoán nặng chưa đồng nghĩa với một yêu cầu thương tật toàn bộ vĩnh viễn được chấp thuận. Người phân tích nghiệp vụ phải nối được điều kiện của đúng quyền lợi với bằng chứng đủ thẩm quyền, đúng thời điểm, đúng người được bảo hiểm và đúng phiên bản hợp đồng.

Bài học tập trung vào phân tích nghiệp vụ bảo hiểm. Các kỹ thuật BA cơ bản như phỏng vấn, viết yêu cầu hay lập sơ đồ đã có trong module BUSINESS_ANALYSIS nên không được giảng lại ở đây.

Các tình huống, con người, mã hồ sơ và số tiền minh họa bên dưới đều là dữ liệu giả lập. Không dùng ví dụ để tự chẩn đoán, tự giám định thương tật hoặc dự đoán quyền lợi của một hợp đồng thật.

## 2. Một thuật ngữ, nhiều câu hỏi nghiệp vụ

### 2.1. “Toàn bộ” và “vĩnh viễn” không phải hai ô đánh dấu tùy ý

**Thương tật toàn bộ vĩnh viễn**, viết tắt TTTBVV, là tên gọi của một nhóm điều kiện được quy định trong sản phẩm. “Toàn bộ” phải được đọc theo định nghĩa được dẫn chiếu: tổ hợp bộ phận nào, mức mất chức năng nào, hoặc ngưỡng tổn thương nào. “Vĩnh viễn” phải có căn cứ về tính không thể phục hồi theo nhánh điều kiện đang xét.

Một người không thể tiếp tục công việc đang làm chưa chắc đã đáp ứng định nghĩa TTTBVV. Ngược lại, một người đáp ứng một nhánh định nghĩa của hợp đồng không nhất thiết phải chứng minh rằng mình đã mất mọi hoạt động sinh hoạt hoặc mọi nguồn thu nhập, nếu hợp đồng không đặt ra yêu cầu đó.

Hệ thống không nên có duy nhất một trường `disabled = true` rồi dùng trường này cho mọi sản phẩm. Trường như vậy làm mất ít nhất bốn nội dung: loại tình trạng, căn cứ công nhận, phạm vi quyền lợi và thời điểm điều kiện được đáp ứng.

### 2.2. Phân biệt những khái niệm dễ bị nhập làm một

| Khái niệm | Câu hỏi cần trả lời | Không được tự suy ra |
|---|---|---|
| Tổn thương cơ thể | Cơ quan chuyên môn kết luận tổn thương ở mức nào, theo cơ sở nào? | Mọi tỷ lệ cao đều được trả toàn bộ số tiền bảo hiểm của mọi sản phẩm |
| Mất bộ phận cơ thể | Bộ phận và mức tổn thất có thuộc tổ hợp được liệt kê không? | Mất bất kỳ bộ phận nào cũng là TTTBVV |
| Mất chức năng không hồi phục | Chức năng nào, mức mất nào, tính vĩnh viễn đã được chứng minh chưa? | Tạm thời không sử dụng được là không bao giờ phục hồi |
| Mất khả năng làm nghề hiện tại | Có đáp ứng điều kiện của quyền lợi nghề nghiệp cụ thể không? | Đây luôn là một cách định nghĩa TTTBVV |
| Thương tật bộ phận vĩnh viễn | Có bảng tỷ lệ và quyền lợi riêng nào áp dụng không? | Được nâng thành toàn bộ chỉ vì số tiền điều trị lớn |
| Chi phí điều trị | Chi phí hợp lệ, mức khấu trừ, đồng chi trả và hạn mức còn lại là gì? | Được trả bằng số tiền bảo hiểm TTTBVV |
| Tàn tật hoặc khuyết tật theo một thủ tục khác | Kết luận đó có thuộc loại bằng chứng được hợp đồng chấp nhận không? | Mọi giấy xác nhận đều thay thế được kết luận giám định cần thiết |

Từ góc nhìn sản phẩm, hãy tách **định nghĩa sự kiện**, **điều kiện được bảo hiểm**, **bằng chứng**, **công thức chi trả** và **hệ quả sau chi trả**. Năm lớp này liên quan với nhau nhưng không thay thế nhau.

Ví dụ giả lập: một quyền lợi tai nạn trả theo bảng thương tật bộ phận có thể trả 20% số tiền bảo hiểm cho một tổn thất cụ thể. Con số 20% ấy là tỷ lệ chi trả của bảng sản phẩm, không phải tỷ lệ tổn thương cơ thể của một kết luận giám định và cũng không tự tạo ra điều kiện TTTBVV.

## 3. Căn cứ pháp lý và điều khoản: đọc có ranh giới

### 3.1. Nguồn nào trả lời câu hỏi nào?

Luật Kinh doanh bảo hiểm quy định nền tảng về hợp đồng, quyền và nghĩa vụ, thời hạn yêu cầu và thời hạn trả tiền. Định nghĩa cụ thể, điều kiện quyền lợi và hồ sơ phải được đối chiếu tiếp với bộ hợp đồng áp dụng. Không dùng trang giới thiệu sản phẩm hoặc câu trả lời tư vấn làm bản thay thế cho quy tắc, điều khoản đã giao kết.

Về thời hạn, Điều 30 quy định mốc một năm và những trường hợp tính thời gian đặc thù; Điều 31 ưu tiên thời hạn thỏa thuận, nếu không có thỏa thuận thì là 15 ngày từ khi nhận đủ hồ sơ hợp lệ. Vì vậy, thời gian xác nhận tính vĩnh viễn và thời hạn nộp yêu cầu phải được theo dõi riêng, không được hướng dẫn khách “cứ chờ đủ ngày rồi mới thông báo”. Tham chiếu [Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf), Điều 30–31.

Bài học không đưa ra ý kiến pháp lý cho tranh chấp cụ thể. Nếu ngày sự kiện, cách tính thời hạn hoặc xung đột điều khoản chưa rõ, BA phải ghi nhận điểm chưa quyết định và chuyển đúng thẩm quyền, không tự bổ sung quy tắc bất lợi cho khách hàng.

### 3.2. Hai ví dụ để thấy vì sao không được dùng một bộ quy tắc chung

Trong [điều khoản Manulife Xanh Ước Mơ, sản phẩm liên kết chung phiên bản 3](https://www.manulife.com.vn/content/dam/insurance/vn/documents/service-docs/san-pham/xanh-uoc-mo/Full-TnC-ULP50.pdf), Điều 9 tách nhánh mất bộ phận/chức năng và nhánh tổn thương cơ thể. Yêu cầu về cơ quan xác nhận, thời điểm chứng nhận và điều kiện độ tuổi phải được đọc theo từng nhánh; Điều 11 còn quy định cách xác định tiền và giới hạn. Không thể chỉ lấy tiêu đề “TTTBVV” để cấu hình một phép trả tiền duy nhất.

Trong [điều khoản SUN–Sống Sáng](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-dieu-khoan-sun-song-sang.pdf), mục 1.19 nêu các nhánh định nghĩa; Điều 18.1.3 quy định thứ tự nhận quyền lợi TTTBVV khác nhau khi bên mua là cá nhân hoặc tổ chức. Điều này bác bỏ hai mặc định thường gặp: mọi tình trạng nặng đều qua cùng một nhánh và người thụ hưởng tử vong luôn là người nhận tiền TTTBVV.

Đây là ví dụ về cách đọc nguồn gốc, không phải cam kết về hợp đồng của người học. Các đường dẫn được đối chiếu ngày 17/12/2026; hồ sơ thật phải giữ bản tài liệu và sửa đổi thực sự áp dụng cho chính hợp đồng đó, vì nội dung tại cùng một đường dẫn có thể được nhà bảo hiểm cập nhật.

### 3.3. Quy tắc truy vết một kết luận

Mỗi điều kiện dùng để xét hồ sơ nên trả lời được chuỗi sau:

`quyền lợi → phiên bản điều khoản → điều/khoản → điều kiện → dữ kiện đã xác minh → người có thẩm quyền kết luận`.

Nếu chỉ ghi “theo quy định công ty” mà không chỉ ra phiên bản và điều khoản thì người khác khó kiểm tra quyết định. Nếu chỉ đính kèm một PDF dài mà không chỉ ra dữ kiện nào chứng minh điều kiện nào thì cũng chưa đủ truy vết.

Một giới hạn do chính sách quản trị nội bộ đặt ra không được tự biến thành loại trừ của hợp đồng. Một yêu cầu xác minh bổ sung cũng không đồng nghĩa với một điều kiện bảo hiểm mới.

## 4. Ba nhóm điều kiện công nhận cần phân tích riêng

### 4.1. Nhánh mất hoàn toàn bộ phận theo tổ hợp

Đối với nhánh này, phải đọc chính xác tổ hợp được bảo hiểm và ranh giới giải phẫu mà điều khoản sử dụng. “Một bộ phận bị ảnh hưởng” không thể thay cho “một tổ hợp đáp ứng định nghĩa”.

BA không xác định mức tổn thương bằng quan sát ảnh hoặc diễn giải lại hồ sơ y tế. Công việc của BA là chỉ ra hệ thống phải lưu kết luận gì, do ai phát hành, kết luận áp dụng cho người nào, và kết luận đó được đối chiếu với nhánh quyền lợi nào.

Những câu hỏi cần chốt với bộ phận sản phẩm và bồi thường:

- Tổ hợp được liệt kê là danh sách đóng hay còn nhánh khác độc lập?
- “Mất” được định nghĩa ra sao trong đúng phiên bản này?
- Có cho công nhận ngay sau sự kiện hoặc sau kết thúc điều trị hay không?
- Loại tài liệu nào đủ chứng minh tổn thất thuộc tổ hợp?
- Cần lưu ngày tổn thất, ngày phẫu thuật, ngày xác nhận hay nhiều ngày đồng thời?
- Tình trạng đã tồn tại trước khi tham gia được xử lý theo điều khoản nào?

Không áp thời gian theo dõi của nhánh mất chức năng vào mọi trường hợp mất bộ phận. Cũng không bỏ điều kiện thời gian chỉ vì hồ sơ có một thủ thuật, nếu nhánh đang được đề nghị thực chất là mất chức năng.

### 4.2. Nhánh mất chức năng hoàn toàn và không thể phục hồi

Nhánh này cần tách **mức mất chức năng** và **tính không hồi phục**. Một giấy ra viện ghi hạn chế vận động chưa đủ để thay cho kết luận phù hợp về tính vĩnh viễn. Thời gian theo dõi, cơ quan xác nhận và nội dung kết luận phải được kiểm tra theo sản phẩm.

Một khoảng xác nhận, chẳng hạn 180 ngày nếu đúng điều khoản áp dụng yêu cầu như vậy, không phải bộ đếm tự động biến tình trạng tạm thời thành vĩnh viễn. Đủ ngày nhưng chưa có kết luận đáp ứng yêu cầu vẫn là thiếu căn cứ. Có kết luận nhưng ngày xác nhận quá sớm so với điều kiện của nhánh cũng chưa thể coi là đã đáp ứng.

Không được tự động từ chối cuối cùng chỉ vì chứng từ đầu tiên đến sớm. Cần phân biệt:

1. Tiếp nhận thông báo sự kiện và mở hồ sơ.
2. Ghi nhận tài liệu đã có và điều kiện còn thiếu.
3. Hướng dẫn bổ sung đúng loại chứng từ, đúng mốc đủ điều kiện.
4. Xác minh tài liệu mới khi đến hạn.
5. Ra quyết định dựa trên toàn bộ bằng chứng hợp lệ tại thời điểm xét.

Các bước trên không cho phép giữ hồ sơ vô thời hạn. Mỗi trạng thái chờ phải có lý do, người phụ trách, mốc rà soát và cách thông tin cho người yêu cầu.

### 4.3. Nhánh tỷ lệ tổn thương cơ thể

Nếu hợp đồng có nhánh theo tỷ lệ, dữ liệu cần giữ không chỉ là một số phần trăm. Tối thiểu phải có người được giám định, cơ quan kết luận, loại kết luận, ngày giám định, ngày cấp, cơ sở được dẫn chiếu và phạm vi kết luận.

Không cộng bằng tay các tỷ lệ từ nhiều giấy khám để tạo ra tỷ lệ tổng hợp. Không lấy tỷ lệ mất sức lao động từ một thủ tục khác làm tỷ lệ tổn thương cơ thể nếu chưa có căn cứ cho phép. Không đổi một kết luận có thời hạn thành kết luận vĩnh viễn bằng cách chờ hết hạn.

Một ngưỡng xuất hiện trong sản phẩm này không được sao chép sang sản phẩm khác. Cần cấu hình cả phép so sánh, cách làm tròn nếu có căn cứ, phạm vi bệnh/tai nạn, cơ quan chấp nhận và yêu cầu thời điểm. Nếu văn bản không quy định làm tròn thì hệ thống không tự làm tròn một kết quả dưới ngưỡng để cho qua.

### 4.4. Khi nhiều nhánh cùng có vẻ phù hợp

Các nhánh có thể là những đường thay thế để công nhận cùng một quyền lợi, không phải các quyền lợi được cộng tiền. Vì vậy, phải tách:

- `recognition_branch`: nhánh dùng để chứng minh điều kiện.
- `benefit_code`: quyền lợi được xét và công thức của nó.
- `payment_component`: từng cấu phần tiền thực sự được phép thanh toán.

Một hồ sơ đáp ứng hai nhánh không tự tạo hai lần chi trả. Nếu sản phẩm có nhiều quyền lợi độc lập thì việc cộng, khấu trừ hoặc loại trừ lẫn nhau phải dựa trên điều khoản của chính các quyền lợi đó.

## 5. Những điều kiện “vòng ngoài” không được bỏ qua

Công nhận tình trạng y khoa chỉ giải quyết một phần yêu cầu bảo hiểm. Hồ sơ còn phải qua các điều kiện phạm vi và hợp đồng.

| Nhóm điều kiện | Nội dung cần xác minh | Kết quả cần lưu |
|---|---|---|
| Đúng đối tượng | Người trong giấy chứng nhận có đúng người được bảo hiểm của quyền lợi? | Liên kết định danh đã xác minh, sai lệch nếu có |
| Đúng quyền lợi | Quyền lợi chính, bổ trợ, tai nạn hay miễn đóng phí? | Mã quyền lợi và thời hạn riêng |
| Hiệu lực | Hiệu lực tại mốc mà điều khoản yêu cầu; lịch sử mất và khôi phục hiệu lực | Khoảng hiệu lực được sử dụng và căn cứ |
| Tuổi | Độ tuổi, cách tính tuổi và ngày kiểm tra theo điều khoản | Tuổi được xác định tại mốc thích hợp |
| Nguyên nhân | Bệnh hay tai nạn; có thuộc phạm vi quyền lợi? | Nguyên nhân đã xác minh, chưa kết luận nếu thiếu |
| Thời gian chờ | Có áp dụng cho nguyên nhân và quyền lợi này không? | Mốc bắt đầu, kết thúc, căn cứ ngoại lệ |
| Loại trừ | Có chứng cứ cho một điều khoản loại trừ cụ thể không? | Điều khoản, dữ kiện và người quyết định |
| Bằng chứng công nhận | Đúng nhánh, đúng cơ quan, đúng thời điểm? | Từng điều kiện đã đạt hoặc đang thiếu |
| Tiền và giới hạn | Đúng phiên bản, khoản đã trả, hạn mức riêng hoặc dùng chung? | Bảng tính và số dư trước/sau |
| Người nhận | Ai có quyền nhận tiền của loại quyền lợi này? | Căn cứ tư cách nhận và xác minh tài khoản |

Không dùng việc thiếu tài liệu để suy đoán một loại trừ đã xảy ra. “Chưa đủ bằng chứng để kết luận” khác với “đã có căn cứ từ chối theo điều khoản X”.

Một hợp đồng hiện đang mất hiệu lực không tự trả lời được mọi yêu cầu liên quan đến sự kiện quá khứ. Ngược lại, hợp đồng đang hiệu lực hôm nay cũng không chứng minh sự kiện ở quá khứ nằm trong phạm vi. Phải dựng đúng lịch sử và mốc kiểm tra của điều khoản.

## 6. Phân biệt các mốc ngày và hai loại khoảng chờ

### 6.1. Từ điển thời gian tối thiểu

| Mốc | Ý nghĩa nghiệp vụ | Lỗi khi dùng sai |
|---|---|---|
| Ngày hiệu lực quyền lợi | Bắt đầu trách nhiệm theo thỏa thuận và điều kiện hiệu lực | Dùng ngày ký thay ngày hiệu lực thực tế |
| Ngày khôi phục hiệu lực | Mốc khôi phục và các điều kiện đi kèm | Bỏ qua yêu cầu riêng của phần khôi phục |
| Ngày tai nạn | Sự kiện nguyên nhân trong hồ sơ tai nạn | Dùng cho mọi bệnh không có tai nạn |
| Ngày chẩn đoán xác định | Mốc y khoa có thể được điều khoản dẫn chiếu | Dùng ngày nhập viện như ngày chẩn đoán |
| Ngày xảy ra sự kiện bảo hiểm | Mốc được xác định theo định nghĩa quyền lợi cụ thể | Tự động lấy ngày tải tài liệu lên |
| Ngày sớm nhất có thể chứng nhận | Kết quả áp dụng điều kiện thời gian cho nhánh đang xét | Coi đến ngày này là đương nhiên đủ điều kiện |
| Ngày giám định hoặc đánh giá | Ngày cơ quan chuyên môn thực hiện công việc | Nhầm với ngày giấy được ký hoặc gửi |
| Ngày cấp chứng nhận | Ngày phát hành tài liệu dùng làm căn cứ | Dùng thay toàn bộ các mốc trong hợp đồng |
| Ngày tiếp nhận yêu cầu | Mốc quản lý hồ sơ, liên lạc và thời hạn liên quan | Chọn lại số tiền bảo hiểm theo phiên bản hiện tại |
| Ngày nhận đủ hồ sơ hợp lệ | Mốc cần quản lý riêng để tính thời hạn giải quyết theo căn cứ áp dụng | Tự đặt lại sau mọi thao tác nội bộ |
| Ngày quyết định | Ngày người có thẩm quyền phê duyệt kết quả | Mặc định đây là ngày chấm dứt hợp đồng |
| Ngày thanh toán | Ngày thực hiện nghĩa vụ tiền theo trạng thái thực tế | Dùng để giải phóng khoản đã duyệt nhưng chưa chuyển |

Cần ghi cả nguồn của từng ngày. Nếu các tài liệu mâu thuẫn, giữ nguyên dấu vết nguồn và trạng thái xác minh thay vì sửa một ngày cho “khớp” mà không có căn cứ.

### 6.2. Thời gian chờ bảo hiểm khác thời gian xác nhận tính vĩnh viễn

**Thời gian chờ bảo hiểm** là điều kiện phạm vi gắn với hiệu lực hoặc khôi phục, nguyên nhân và quyền lợi. **Khoảng xác nhận tính vĩnh viễn** là điều kiện về thời điểm hoặc quá trình chứng minh một tình trạng đủ tiêu chí công nhận.

Ví dụ giả lập: sản phẩm T có thời gian chờ bệnh 90 ngày từ hiệu lực, tai nạn không chịu khoảng chờ này; nhánh mất chức năng lại yêu cầu chứng nhận không sớm hơn 180 ngày từ mốc nguyên nhân được quy định. Một tai nạn ở ngày thứ 20 có thể không bị loại bởi chờ bệnh, nhưng giấy xác nhận mất chức năng lập ngay ngày thứ 21 vẫn phải xét điều kiện của nhánh công nhận.

Không cộng máy móc thành “phải chờ 270 ngày”. Hai khoảng bắt đầu từ những mốc khác nhau và phục vụ những câu hỏi khác nhau. Những con số trong ví dụ chỉ là giả định học tập, không phải quy tắc chung của thị trường.

### 6.3. Khi “ngày sự kiện” là một điểm cần quyết định

Có sản phẩm gắn trách nhiệm với tai nạn hoặc ngày chẩn đoán; có sản phẩm sử dụng ngày được chứng nhận cho những nội dung cụ thể. Ngay trong một quyền lợi, ngày tính tuổi, ngày xác định số tiền và ngày chấm dứt có thể không giống nhau.

BA cần lập bảng **điều khoản nào dùng mốc nào**, thay vì ép tất cả vào một trường `event_date`. Chỉ sau khi xác định đúng ngày sự kiện theo điều khoản mới lựa chọn phiên bản hợp đồng có hiệu lực tại ngày đó; nếu công thức có thêm mốc định giá riêng thì phải lưu và áp dụng mốc đó riêng biệt.

Không được đổi định nghĩa ngày sự kiện chỉ để làm cho một phiên bản tăng quyền lợi có thể áp dụng hoặc để khiến một hồ sơ trở thành quá hạn.

## 7. Bảng điều kiện công nhận dùng được trong vận hành

Một bảng nghiệp vụ tốt phải hỗ trợ cả quyết định thuận và quyết định chưa thể kết luận. Bảng sau là **khung phân tích**, không phải bộ điều kiện của bất kỳ doanh nghiệp thật nào.

| Mã | Câu hỏi | Nếu đạt | Nếu chưa đủ dữ liệu | Nếu có căn cứ không đạt |
|---|---|---|---|---|
| R01 | Đúng người được bảo hiểm? | Xét quyền lợi | Xác minh định danh | Chuyển sai đối tượng, không gắn vào người khác |
| R02 | Quyền lợi tồn tại tại mốc kiểm tra? | Xét phạm vi | Dựng lịch sử hiệu lực | Trình quyết định ngoài phạm vi |
| R03 | Nguyên nhân thuộc phạm vi? | Chọn nhánh phù hợp | Xác minh nguyên nhân | Nêu căn cứ loại trừ hoặc ngoài phạm vi |
| R04 | Nhánh công nhận được điều khoản cho phép? | Kiểm tra từng tiêu chí nhánh | Xin ý kiến nghiệp vụ | Không tự tạo nhánh mới |
| R05 | Tổn thất hoặc kết luận đạt ngưỡng? | Xét tính vĩnh viễn và thời điểm | Bổ sung kết luận đúng loại | Ghi điều kiện chưa đạt, xem quyền lợi khác nếu thích hợp |
| R06 | Cơ quan và thẩm quyền chứng nhận phù hợp? | Đối chiếu tính xác thực | Xác minh nơi cấp | Không dùng tài liệu sai loại làm căn cứ cuối |
| R07 | Đủ điều kiện thời gian của nhánh? | Xét toàn bộ bằng chứng | Theo dõi mốc và hướng dẫn bổ sung | Không sửa ngày tài liệu để cho qua |
| R08 | Có điều khoản hạn chế hoặc loại trừ đã chứng minh? | Áp dụng đúng căn cứ | Chuyển người có thẩm quyền | Không suy đoán thay chứng cứ |
| R09 | Không trả trùng và còn quyền lợi? | Tính tiền còn trả | Đối soát giao dịch/hạn mức | Chặn phần trùng hoặc vượt, giải thích phần hợp lệ |
| R10 | Đúng người nhận và đủ căn cứ chi? | Phê duyệt theo phân quyền | Hoàn tất tư cách nhận | Không chuyển sang tài khoản tùy tiện |

Tại R05, một tài liệu cho thấy chưa đạt ngưỡng tại thời điểm đánh giá không có nghĩa mọi tài liệu tương lai chắc chắn không thể thay đổi kết luận. Nhưng cũng không được cam kết trước rằng tái đánh giá chắc chắn dẫn đến chấp thuận.

Nên tách kết quả từng điều kiện thành `đạt`, `không đạt có căn cứ`, `thiếu bằng chứng`, `cần ý kiến chuyên môn`. Không dùng một ô `rejected` để thay cả bốn trạng thái.

## 8. Quy trình từ thông báo đến quyết định

```mermaid
flowchart TD
    A[Tiếp nhận thông báo hoặc yêu cầu] --> B[Kiểm tra người và quyền lợi]
    B --> C[Liên kết sự kiện và rà dấu hiệu trùng]
    C --> D[Xác định các mốc theo điều khoản]
    D --> E[Khóa phiên bản hợp đồng áp dụng]
    E --> F[Kiểm tra hiệu lực phạm vi tuổi và loại trừ]
    F --> G[Chọn nhánh công nhận]
    G --> H[Kiểm tra chứng nhận thẩm quyền và thời điểm]
    H --> I{Đủ bằng chứng để kết luận?}
    I -->|Chưa| J[Yêu cầu bổ sung có mục đích và thời hạn]
    J --> K[Xác minh tài liệu bổ sung]
    K --> H
    I -->|Có| L[Người có thẩm quyền quyết định điều kiện]
    L --> M{Đáp ứng điều kiện quyền lợi?}
    M -->|Không| N[Thông báo căn cứ và cách đề nghị xem xét]
    M -->|Có| O[Tính tiền và kiểm tra giới hạn cùng khoản đã trả]
    O --> P[Xác định người nhận và giữ chỗ nghĩa vụ]
    P --> Q[Phê duyệt thanh toán]
    Q --> R[Đối soát kết quả chuyển tiền]
    R --> S[Cập nhật quyền lợi hợp đồng và lịch sử]
```

Sơ đồ không có nhánh “hệ thống tự kết luận y khoa”. Cơ chế tự động có thể kiểm tra dữ liệu bắt buộc, tính ngày theo quy tắc đã duyệt và phát hiện mâu thuẫn; kết luận chuyên môn vẫn thuộc thẩm quyền được quy định.

Nếu việc chi trả làm chấm dứt hợp đồng hoặc quyền lợi, cần lưu **ngày quyết định** và **ngày hiệu lực chấm dứt** thành hai dữ kiện riêng. Không phát sinh thêm một quyết định chấm dứt chỉ vì lệnh chuyển tiền được gửi lại sau lỗi kỹ thuật.

Hồ sơ yêu cầu xem xét lại phải liên kết quyết định trước, căn cứ mới và phần quyết định được thay đổi. Không xóa kết quả cũ như thể chưa từng có quyết định.

## 9. Phân biệt bên mua, người được bảo hiểm và người nhận tiền

### 9.1. Ba vai trò nền tảng

- **Bên mua bảo hiểm** tham gia giao kết và có các quyền, nghĩa vụ hợp đồng theo thỏa thuận và pháp luật.
- **Người được bảo hiểm** là người có sức khỏe, tính mạng hoặc đối tượng liên quan được bảo hiểm theo quyền lợi.
- **Người thụ hưởng** được xác định để nhận quyền lợi theo căn cứ áp dụng; chỉ định thụ hưởng cần được đọc cùng loại quyền lợi và điều khoản nhận tiền.

Một người có thể kiêm nhiều vai trò nhưng không được gộp vai trò trong dữ liệu. Cũng không suy luận người đã đóng phí luôn là người có quyền nhận mọi khoản chi.

Ví dụ: chị Mai là bên mua, anh Nam là người được bảo hiểm, con của hai người được chỉ định thụ hưởng tử vong. Khi anh Nam yêu cầu TTTBVV, hệ thống phải đọc điều khoản người nhận của quyền lợi TTTBVV; không tự chuyển tiền cho con chỉ vì tên con nằm trên mục thụ hưởng tử vong.

### 9.2. Bất tiện về vận động không tự làm mất năng lực hoặc đổi người nhận

Người bị thương tật có thể cần người hỗ trợ nộp giấy tờ nhưng điều đó không tự trao quyền nhận tiền cho người hỗ trợ. Cần phân biệt người nộp hồ sơ, người được ủy quyền giao dịch, người đại diện hợp pháp, người có quyền hưởng và chủ tài khoản nhận.

Nếu có ủy quyền hoặc đại diện, cần xác minh phạm vi, thời hạn, tính hợp lệ và tình trạng còn hiệu lực theo quy trình được phê duyệt. BA không tự kết luận một người mất năng lực hành vi chỉ từ tên tình trạng sức khỏe.

### 9.3. Dữ liệu tối thiểu cho bước xác định người nhận

| Dữ kiện | Lý do cần giữ |
|---|---|
| Loại quyền lợi đang chi | Tránh dùng thứ tự nhận tiền của quyền lợi khác |
| Căn cứ xác định người có quyền nhận | Giải thích được vì sao người này được nhận |
| Vai trò của người nộp hồ sơ | Không nhầm người liên hệ với người hưởng |
| Tư cách đại diện hoặc ủy quyền nếu có | Đảm bảo đúng phạm vi xử lý và nhận tiền |
| Định danh và tài khoản đã xác minh | Tránh chi sai người hoặc chi vào tài khoản chưa được phép |
| Trường hợp tranh chấp hoặc chưa rõ | Có luồng chờ xử lý, không ép chọn một người để đóng hồ sơ |

Chỉ thu thập dữ liệu cần cho mục đích xử lý, giới hạn người được xem hồ sơ y tế và lưu nhật ký truy cập theo quy định áp dụng. Báo cáo tiến độ thông thường không nên phát tán toàn bộ bệnh án cho những người chỉ cần biết trạng thái.

## 10. Hồ sơ chứng minh: đủ mục đích, không chỉ đủ số lượng

### 10.1. Nhóm tài liệu và điều kiện được chứng minh

| Nhóm | Nội dung điển hình cần đối chiếu | Không được coi là đã chứng minh chỉ bằng |
|---|---|---|
| Định danh | Người trong yêu cầu, hợp đồng và chứng nhận khớp nhau | Tên giống nhau nhưng thiếu căn cứ liên kết |
| Yêu cầu quyền lợi | Người yêu cầu có tư cách, quyền lợi được đề nghị rõ ràng | Một tin nhắn của người không rõ vai trò |
| Nguyên nhân | Tai nạn hoặc bệnh và diễn biến liên quan | Nội dung mô tả chưa xác minh trên đơn |
| Quá trình điều trị | Tài liệu điều trị liên quan, mốc chẩn đoán nếu cần | Chỉ một hóa đơn tổng tiền |
| Kết luận công nhận | Nội dung, thẩm quyền và thời điểm phù hợp nhánh | Giấy nghỉ làm hay giấy ra viện bất kỳ |
| Lịch sử quyền lợi | Khoản đã duyệt, đã trả, hoàn trả hoặc điều chỉnh | Chỉ số dư hiện tại không rõ cách hình thành |
| Người nhận | Tư cách hưởng và tài khoản phù hợp | Tài khoản người nộp hồ sơ mặc định |

Danh sách trên là khung phân tích. Không được biến mọi dòng thành yêu cầu bắt buộc trong mọi ca; tài liệu thực tế phải theo hợp đồng, quy định áp dụng và mục đích xác minh cần thiết.

### 10.2. Kiểm chứng chứng nhận

Việc kiểm tra tài liệu cần bao gồm tính toàn vẹn, nguồn phát hành, định danh người được xác nhận và sự phù hợp nội dung. Nếu có nghi vấn về tính xác thực, chuyển xác minh theo kênh được phép, không gắn nhãn gian lận ngay từ khác biệt định dạng.

Nên giữ riêng:

- Ngày tài liệu được cơ quan phát hành.
- Ngày doanh nghiệp nhận được bản tài liệu đó.
- Tài liệu gốc hay bản bổ sung/thay thế.
- Kết quả kiểm tra và người kiểm tra.
- Điều kiện nào được tài liệu đáp ứng.
- Dữ kiện nào vẫn cần ý kiến y khoa hoặc pháp chế.

Tài liệu mới hơn không mặc nhiên đúng hơn tài liệu cũ. Nếu kết luận mới sửa một lỗi định danh, cần đánh dấu quan hệ sửa lỗi; nếu là đánh giá mới với tình trạng khác, cần giữ cả diễn biến. Hai trường hợp này có ý nghĩa thời gian khác nhau.

### 10.3. Yêu cầu bổ sung có chất lượng

Thay vì ghi “thiếu hồ sơ giám định”, yêu cầu bổ sung nên nói rõ tài liệu hiện có chưa chứng minh điều kiện nào và loại bằng chứng phù hợp cần cung cấp. Không yêu cầu người dân sửa nội dung chuyên môn của cơ quan cấp để phù hợp mong muốn của doanh nghiệp.

Một thông báo giả lập có thể nêu: “Giấy ngày 02/04 xác nhận tình trạng tại thời điểm đó nhưng chưa đáp ứng mốc chứng nhận của nhánh đang đề nghị. Hồ sơ đã được tiếp nhận; cần bổ sung kết luận được phát hành đúng điều kiện thời gian và đúng cơ quan theo điều khoản R1. Các tài liệu đã nộp vẫn được giữ trong hồ sơ.”

Thông báo cần có mốc theo dõi và kênh trao đổi. Không dùng câu trên cho hợp đồng thật nếu chưa kiểm tra điều khoản, thời hạn và thẩm quyền.

## 11. Hồ sơ bổ sung không phải một yêu cầu mới để trả lại từ đầu

### 11.1. Ba loại “bổ sung” khác nhau

1. **Bổ sung bằng chứng:** cùng sự kiện, cùng quyền lợi, thêm chứng nhận để đủ cơ sở xét; chưa chắc làm tăng số tiền.
2. **Bổ sung phần chi phí hoặc khoản quyền lợi hợp lệ:** cần tính lại tổng nghĩa vụ của cùng phạm vi rồi trừ phần đã giải quyết.
3. **Yêu cầu cho sự kiện hoặc quyền lợi khác:** có thể cần hồ sơ riêng nhưng phải giữ liên kết và kiểm tra giới hạn liên quan.

Nếu coi cả ba là hồ sơ mới độc lập, doanh nghiệp có thể trả trùng hoặc bỏ qua quyết định trước. Nếu gộp tất cả vào hồ sơ cũ, doanh nghiệp có thể áp sai phạm vi của một sự kiện mới.

### 11.2. Nguyên tắc tính phần tăng thêm

Với một quyền lợi mà hợp đồng cho phép giải quyết bổ sung, cách nhìn nghiệp vụ là:

`phần còn phải giải quyết = tổng nghĩa vụ hợp lệ sau đánh giá mới − phần nghĩa vụ đã được giải quyết cho cùng phạm vi`.

Cần phân biệt phần đã phê duyệt, đã trả, đang chuyển và đã hoàn trả; một số tiền đã duyệt nhưng đang chuyển vẫn có thể đang chiếm dụng giới hạn. Công thức trên không được dùng để tự tạo quyền đòi lại khi kết quả mới nhỏ hơn kết quả cũ; trường hợp điều chỉnh giảm phải theo quy trình và căn cứ riêng.

Nếu bổ sung chỉ hoàn thiện một điều kiện công nhận TTTBVV, không có nghĩa được trả thêm một lần toàn bộ số tiền bảo hiểm. Chỉ có một nghĩa vụ đối với quyền lợi và sự kiện đó, trừ khi điều khoản quy định cấu phần khác thực sự độc lập.

### 11.3. Giữ nguyên lịch sử

Mỗi lần bổ sung cần có số thứ tự, tài liệu đi kèm, ngày nhận, người xử lý và tác động đến quyết định. Kết quả ban đầu không nên bị ghi đè thành kết quả cuối mà mất nguyên nhân thay đổi.

Một hồ sơ đóng vì thiếu tài liệu, sau đó được đề nghị mở lại với chứng nhận mới, cần kiểm tra điều kiện mở lại và thời hạn theo căn cứ áp dụng. Không tự tạo sự kiện mới với ngày hôm nay để né vấn đề thời hạn.

## 12. Phát hiện yêu cầu trùng mà không kết tội nhầm

### 12.1. Khóa đối soát nghiệp vụ

Có thể dùng tổ hợp người được bảo hiểm, hợp đồng, quyền lợi, sự kiện nguyên nhân, mốc liên quan và tài liệu để gợi ý liên kết. Nhưng không dùng duy nhất ngày tai nạn hoặc số chứng nhận làm bằng chứng chắc chắn hai yêu cầu trùng nhau.

Ví dụ cùng một tai nạn có thể phát sinh quyền lợi viện phí, trợ cấp nằm viện và TTTBVV. Đó có thể là nhiều quyền lợi hợp lệ. Trong khi đó, cùng quyền lợi TTTBVV được gửi qua ứng dụng và đại lý có thể chỉ là hai lần tiếp nhận của một yêu cầu.

### 12.2. Các kết quả đối soát cần có

| Kết quả | Cách xử lý |
|---|---|
| Trùng thông báo cùng yêu cầu | Liên kết vào hồ sơ chính, không tạo nghĩa vụ chi lần hai |
| Bổ sung của hồ sơ đã có | Gắn vào lần bổ sung phù hợp, giữ ngày nhận riêng |
| Cùng sự kiện nhưng khác quyền lợi | Xét độc lập điều kiện, kiểm tra quy tắc liên quan giữa quyền lợi |
| Khác sự kiện nhưng cùng hạn mức | Giữ hồ sơ riêng, dùng chung sổ theo dõi hạn mức |
| Chưa rõ quan hệ | Đưa vào bước xác minh, không tự từ chối vì nghi trùng |

Không tự kết luận gian lận chỉ vì khách gửi lại sau khi chưa nhận được phản hồi. Có thể đóng đường tạo giao dịch trùng trong khi vẫn tiếp tục hỗ trợ người yêu cầu theo hồ sơ gốc.

### 12.3. Tính duy nhất của thanh toán

Mỗi nghĩa vụ được phê duyệt phải có định danh ổn định. Khi kênh chuyển tiền phản hồi chậm, việc gửi lại yêu cầu xử lý không được sinh thêm nghĩa vụ mới. Trước khi thử lại, phải xác định trạng thái giao dịch trước: thất bại chắc chắn, thành công hay chưa rõ.

Không giảm số dư nghĩa vụ lần thứ hai khi chỉ đổi trạng thái từ “đã gửi” sang “đã thành công”. Một bản ghi đối soát là bằng chứng của giao dịch, không phải một khoản quyền lợi mới.

## 13. Số tiền bảo hiểm, mức khấu trừ và hạn mức không phải một số dư chung

### 13.1. Tách sản phẩm định mức và sản phẩm theo chi phí

TTTBVV có thể được chi theo số tiền hoặc công thức quyền lợi đã thỏa thuận. Không mặc định phải có hóa đơn điều trị tương ứng để trả đủ một quyền lợi định mức; cũng không áp hóa đơn thật làm căn cứ tăng tiền vượt công thức.

Quyền lợi chi phí y tế thường có logic khác: chi phí hợp lệ, mức khấu trừ, tỷ lệ đồng chi trả và các giới hạn. Chỉ áp những thành phần thực sự tồn tại trong quyền lợi đang xét.

**Mức khấu trừ** cũng khác **khoản đã ứng hoặc đã trả trước**. Mức khấu trừ có thể áp theo vụ, năm hoặc phạm vi riêng; khoản trả trước cần liên kết nghĩa vụ và căn cứ khấu trừ. Không trừ cả hai chỉ vì chúng cùng xuất hiện trong dữ liệu khách hàng.

### 13.2. Những câu hỏi phải chốt trước khi tính

- Số tiền bảo hiểm được xác định tại mốc nào của điều khoản?
- Có hệ số tuổi hoặc công thức khác áp dụng không?
- Có cấu phần giá trị tài khoản, cộng thêm hoặc khoản giảm trừ nào thật sự thuộc sản phẩm không?
- Quyền lợi được trả một lần, theo đợt hay là ứng trước của quyền lợi khác?
- Giới hạn áp theo người, hợp đồng, quyền lợi, sự kiện, năm hay nhiều sản phẩm?
- Khoản TTTBVV đã trả có làm giảm quyền lợi tử vong không; nếu có, giảm khoản nào?
- Có một giới hạn dùng chung được quy định rõ không, hay chỉ có các giới hạn độc lập?
- Sau khi nhận đủ quyền lợi, quyền lợi nào hoặc hợp đồng nào chấm dứt và từ ngày nào?

Không tự suy ra rằng mọi hợp đồng cùng một người đều dùng chung một hạn mức. Cũng không mặc định mỗi hợp đồng luôn độc lập nếu điều khoản có giới hạn theo người được bảo hiểm trên nhiều sản phẩm.

### 13.3. Sổ hạn mức và xử lý đồng thời

Đối với hạn mức dùng chung, cần quản lý ít nhất: tổng giới hạn, số đã tiêu dùng, số đang giữ chỗ, số đã hoàn trả hợp lệ và số khả dụng. Dữ liệu phải xác định rõ khoản nào chỉ là dự phòng ước tính và khoản nào thực sự khóa khả năng chi theo quy trình.

Hai hồ sơ được duyệt gần nhau không được cùng đọc số khả dụng cũ rồi cùng chi hết số đó. Tại thời điểm chốt nghĩa vụ cần có cơ chế kiểm tra và giữ chỗ nhất quán; quy tắc ưu tiên phân bổ phải được nghiệp vụ phê duyệt, không phụ thuộc việc nhân viên nào bấm nhanh hơn.

Nếu chuyển tiền thất bại, không giải phóng hạn mức chỉ vì màn hình chưa hiển thị thành công. Cần biết nghĩa vụ đã hủy, đang thử lại hay còn chờ đối soát; nếu giải phóng quá sớm, hồ sơ khác có thể tiêu hết phần đã cam kết.

## 14. Ví dụ hoàn chỉnh: chứng nhận đến sau, quyền lợi không được tính theo phiên bản mới

### 14.1. Bối cảnh và hợp đồng giả lập HĐ-TPD-026

Các quy tắc của tình huống này được đặt riêng để học phân tích nghiệp vụ, không mô phỏng đầy đủ bất kỳ sản phẩm thương mại nào.

- Bên mua: chị Mai; người được bảo hiểm: anh Nam, 40 tuổi tại ngày tai nạn.
- Con của hai người được chỉ định nhận quyền lợi tử vong; điều khoản TTTBVV của hợp đồng giả lập quy định người nhận là anh Nam. Chị Mai chỉ hỗ trợ nộp hồ sơ, chưa có ủy quyền nhận thay.
- Quyền lợi TPD-01 có hiệu lực liên tục từ 01/01/2025, không mất hoặc khôi phục hiệu lực trong giai đoạn xét.
- R1 áp dụng cho sự kiện từ 01/01/2026 đến hết 31/07/2026: số tiền TTTBVV là 1.000 triệu đồng, trả một lần, không có mức khấu trừ, không có khoản ứng trước trong ca này.
- R2 tăng số tiền lên 1.200 triệu đồng cho sự kiện từ 01/08/2026. Việc tăng đã được chấp thuận hợp lệ, không hồi tố cho sự kiện cũ.
- Hợp đồng giả lập định nghĩa ngày sự kiện của nhánh tai nạn này là ngày tai nạn gây ra tình trạng sau đó được công nhận. Số tiền, tuổi và phạm vi dùng phiên bản tại ngày sự kiện đó.
- Nhánh mất chức năng cần kết luận của cơ quan giám định được hợp đồng chấp nhận, xác nhận mất hoàn toàn và không thể phục hồi chức năng theo tổ hợp được quy định. Chứng nhận phải được lập không sớm hơn 180 ngày kể từ tai nạn.
- Quyền lợi này không áp thời gian chờ tai nạn; không có loại trừ được chứng minh trong dữ kiện đề bài.
- Trong ca giả lập, TPD-01 chấm dứt từ ngày doanh nghiệp phê duyệt trả đủ quyền lợi. Các trách nhiệm phát sinh trước ngày đó được xem xét theo điều khoản riêng; không tự xóa hồ sơ đang giải quyết.
- Có quyền lợi y tế MED-26 độc lập cho năm 2026. Tiền TPD-01 không tiêu dùng hạn mức MED-26; MED-26 có sổ hạn mức riêng mô tả tại mục 15.

Quy tắc ngày chấm dứt và người nhận ở trên là giả định cụ thể của ca học tập. Không được sao chép sang sản phẩm thật.

### 14.2. Dòng thời gian

| Ngày | Dữ kiện được cung cấp | Ý nghĩa xử lý |
|---|---|---|
| 02/01/2026 | Tai nạn thuộc phạm vi giả lập; thông tin người và nguyên nhân đã được xác minh | Ngày sự kiện theo R1 của ca này |
| 05/01/2026 | Chị Mai thông báo qua kênh tiếp nhận | Mở hồ sơ sự kiện, chưa có căn cứ công nhận vĩnh viễn |
| 02/04/2026 | Có giấy chuyên môn mô tả mất chức năng, lập sau tai nạn 90 ngày | Giữ làm bằng chứng diễn biến; chưa đáp ứng mốc chứng nhận của R1 |
| 02/07/2026 | Cơ quan được R1 chấp nhận cấp kết luận đáp ứng đúng tổ hợp, mất hoàn toàn và không hồi phục | Sau tai nạn 181 ngày; cần kiểm tra xác thực và toàn bộ điều kiện còn lại |
| 01/08/2026 | R2 bắt đầu hiệu lực cho sự kiện mới | Không đổi quyền lợi của sự kiện 02/01 |
| 01/09/2026 | Bổ sung kết luận 02/07 vào hồ sơ đã mở | Không tạo một sự kiện mới ngày 01/09 |
| 03/09/2026 | Hồ sơ được xác nhận đủ và hợp lệ theo căn cứ áp dụng cho ca | Ghi mốc xử lý riêng, không thay ngày sự kiện |
| 10/09/2026 | Người có thẩm quyền phê duyệt TPD-01 | Phát sinh nghĩa vụ 1.000 triệu đồng và tác động hợp đồng theo ca |
| 12/09/2026 | Ngân hàng xác nhận đã chuyển đủ một lần vào tài khoản anh Nam đã xác minh | Đối soát nghĩa vụ; không phát sinh khoản chi mới |

Khoảng ngày được tính theo chênh lệch ngày lịch trong ví dụ; không dùng phép tính “sáu tháng bằng 180 ngày”. Với ranh giới hợp đồng thật cần xác nhận cách tính ngày áp dụng và kiểm thử cả trường hợp sát mốc.

### 14.3. Lập luận quyết định

**Bước 1: Nhận diện đúng yêu cầu.** Yêu cầu tháng 9 là bổ sung bằng chứng cho sự kiện đã thông báo tháng 1, không phải yêu cầu cho một tai nạn mới. TPD-01 là quyền lợi đang xét; hồ sơ MED-26 nếu có vẫn là quyền lợi khác.

**Bước 2: Khóa căn cứ.** R1 xác định ngày sự kiện là 02/01/2026 và quy định chọn quyền lợi tại ngày này. Bản R2 đang hiển thị trên màn hình tháng 9 không được dùng thay R1. Cần lưu bản hợp đồng/sửa đổi, không chỉ lưu chuỗi tên “R1”.

**Bước 3: Xét nhánh công nhận.** Giấy 02/04 không bị xóa nhưng chưa đủ điều kiện về thời điểm chứng nhận. Kết luận 02/07 được đối chiếu đúng cơ quan, nội dung và ngày cấp; 181 ngày đáp ứng điều kiện thời gian giả lập. Số ngày chỉ giải quyết điều kiện thời gian, không thay nội dung kết luận.

**Bước 4: Xét vòng ngoài.** Đối tượng đúng; quyền lợi liên tục hiệu lực; tuổi theo R1 đạt; nguyên nhân tai nạn thuộc phạm vi; dữ kiện không có căn cứ áp loại trừ. Không được tự thêm câu hỏi về hóa đơn viện phí để chặn một quyền lợi định mức không yêu cầu căn cứ đó.

**Bước 5: Xác định tiền và người nhận.** Tổng quyền lợi hợp lệ là 1.000 triệu đồng. Chưa có khoản cùng nghĩa vụ đã trả hoặc giữ chỗ, không có khấu trừ theo R1, nên còn phải trả 1.000 triệu đồng. Anh Nam là người nhận theo giả định TPD-01; chị Mai không tự có quyền nhận thay và chỉ định thụ hưởng tử vong cho con không được áp sang đây.

**Bước 6: Ghi tác động.** Phê duyệt ngày 10/09, TPD-01 chấm dứt từ ngày đó theo ca. Cần cập nhật đúng quyền lợi và các liên hệ hợp đồng được quy định, không khóa mọi hồ sơ MED-26 đã có sự kiện trước đó chỉ vì màn hình hợp đồng vừa đổi trạng thái.

### 14.4. Bảng tính có thể tự đối chiếu

| Thành phần | Triệu đồng | Căn cứ trong ca |
|---|---:|---|
| Số tiền tại sự kiện R1 | 1.000 | Tai nạn ngày 02/01, R1 đang hiệu lực |
| Khoản cộng thêm | 0 | Không có cấu phần được giả định |
| Mức khấu trừ | 0 | TPD-01 của ca không có khấu trừ |
| Khoản cùng nghĩa vụ đã trả | 0 | Đã đối soát hồ sơ gốc |
| Khoản đang chuyển hoặc giữ chỗ trước phê duyệt này | 0 | Chưa phát sinh giao dịch khác |
| Còn phải trả | **1.000** | Không dùng số 1.200 của R2 |
| Khoản tiêu dùng hạn mức MED-26 bởi TPD-01 | **0** | Hai quyền lợi không có hạn mức dùng chung trong ca |

Sai số 200 triệu nếu dùng R2 không phải lỗi làm tròn mà là lỗi chọn căn cứ thời gian. Sửa lỗi phải sửa quyết định và bảng tính có truy vết, không chỉ đổi con số trên lệnh chuyển tiền.

### 14.5. Ba quyết định thiết kế và lý do

1. **Giữ cả ngày tai nạn lẫn ngày chứng nhận.** Nếu chỉ giữ một ngày, hệ thống không thể vừa chọn R1 đúng vừa kiểm tra khoảng 180 ngày; việc nhận đủ tài liệu trong tháng 9 không được viết đè hai mốc này.
2. **Liên kết lần bổ sung vào sự kiện gốc.** Điều này bảo toàn ngày thông báo, lịch sử hướng dẫn và kết quả đối soát; đồng thời tránh tạo một hạn mức TPD-01 mới cho cùng nghĩa vụ.
3. **Tách sổ TPD-01 khỏi MED-26.** Chỉ dùng chung khi có điều khoản quy định; việc hai quyền lợi cùng liên quan một tai nạn không đủ để trừ tiền của quyền lợi này khỏi giới hạn quyền lợi kia.

### 14.6. Ba ngoại lệ độc lập để thử mô hình

Các ngoại lệ sau thay đổi dữ kiện riêng, không cộng dồn vào kết quả chính.

- **Ngoại lệ A: kết luận 02/07 thiếu căn cứ cơ quan phát hành.** Dù đủ 181 ngày, điều kiện bằng chứng chưa hoàn tất. Chuyển xác minh thẩm quyền/tính xác thực, không lập tức chi và cũng không tự kết luận tài liệu giả.
- **Ngoại lệ B: cùng kết luận được gửi qua ứng dụng ngày 01/09 và đại lý ngày 02/09.** Đối soát cho thấy cùng người, quyền lợi và sự kiện. Hai lần tiếp nhận liên kết vào một hồ sơ; nghĩa vụ vẫn 1.000 triệu đồng, không thành 2.000 triệu đồng.
- **Ngoại lệ C: giả sử có khoản ứng TPD-01 150 triệu đồng đã trả đúng điều khoản của một phiên bản giả lập khác.** Chỉ nếu điều khoản cho phép khoản này được trừ vào cùng quyền lợi thì tổng nghĩa vụ 1.000 triệu còn 850 triệu phải trả. Không tự trừ một khoản trợ cấp viện phí 150 triệu hoặc một khoản của hợp đồng độc lập chỉ vì có cùng người nhận.

Nếu một thay đổi giả định làm mất căn cứ xác định ngày sự kiện hoặc nhánh công nhận, kết quả đúng là cần làm rõ căn cứ, không phải chọn ngày đem lại kết quả tài chính thuận tiện nhất.

## 15. Nhánh song song MED-26: bổ sung và nhiều hồ sơ cùng dùng một hạn mức

### 15.1. Dữ kiện độc lập với khoản TPD-01

Để kiểm tra việc quản lý quyền lợi và hạn mức, tiếp tục ca giả lập với MED-26 nhưng không đem tiền TPD-01 vào phép tính này.

- MED-26 có tổng giới hạn năm 2026 là 120 triệu đồng, dùng chung cho các yêu cầu thuộc quyền lợi này của anh Nam.
- Chỉ áp dụng cho chi phí thuộc phạm vi và đã xác minh; tất cả sự kiện trong nhánh này xảy ra trước 10/09/2026 và đề bài xác nhận đủ điều kiện hiệu lực liên quan.
- Mỗi sự kiện có mức khấu trừ 5 triệu đồng; sau đó doanh nghiệp trả 80% phần còn lại trước khi áp giới hạn năm. Khấu trừ áp một lần cho cùng sự kiện, không áp lại cho từng lần nộp bổ sung.
- Đầu thời điểm xét, số đã tiêu dùng hợp lệ là 70 triệu đồng, đã bao gồm 12 triệu đồng của hồ sơ C1. Không có khoản giữ chỗ nào khác.
- Quy tắc ghi nhận tiêu dùng là phần nghĩa vụ được duyệt của MED-26; tiền TPD-01 và giao dịch trùng không được ghi vào đây.
- Thứ tự phân bổ khi C2 và C3 cùng đến giai đoạn chốt đã được phê duyệt là C2 trước C3 theo thứ tự hồ sơ đủ điều kiện ghi nhận trong ca, không phải theo thứ tự nhân viên mở màn hình.

### 15.2. Bổ sung C1: tính lại toàn sự kiện, không trả lại toàn bộ

C1 ban đầu có chi phí hợp lệ 20 triệu đồng:

`(20 − 5) × 80% = 12 triệu đồng`.

Sau khi nhận tài liệu bổ sung hợp lệ, tổng chi phí cùng sự kiện tăng lên 30 triệu đồng. Tổng nghĩa vụ trước giới hạn năm là:

`(30 − 5) × 80% = 20 triệu đồng`.

C1 đã được duyệt và trả 12 triệu, vì vậy phần tăng thêm là:

`20 − 12 = 8 triệu đồng`.

Không tính `(10 − 5) × 80% = 4 triệu` cho phần bổ sung vì làm khấu trừ hai lần. Cũng không trả thêm 20 triệu vì khoản đó đã bao gồm 12 triệu giải quyết trước.

Sau khi duyệt bổ sung 8 triệu, số tiêu dùng MED-26 tăng từ 70 lên 78 triệu; khả dụng còn `120 − 78 = 42 triệu`.

### 15.3. C2 và C3 cùng chạm giới hạn

Hồ sơ C2 có nghĩa vụ hợp lệ sau khấu trừ và đồng chi trả, trước giới hạn năm là 30 triệu đồng. C3 tương tự là 25 triệu đồng. Hai con số đã là kết quả sau khi tính đúng khấu trừ của từng sự kiện; không trừ thêm lần nữa.

| Bước ghi nhận | Nghĩa vụ trước giới hạn năm | Khả dụng trước | Được phân bổ | Khả dụng sau |
|---|---:|---:|---:|---:|
| Sau bổ sung C1 | — | — | — | 42 |
| C2 theo thứ tự đã quy định | 30 | 42 | 30 | 12 |
| C3 tiếp theo | 25 | 12 | 12 | 0 |

Tổng tiêu dùng cuối là `70 + 8 + 30 + 12 = 120 triệu đồng`. Phần C3 không được phân bổ do giới hạn năm là 13 triệu, không được gắn nhãn “chi phí không hợp lệ” nếu bản chất chi phí đã đủ điều kiện; lý do khác nhau phải được giải thích khác nhau.

Nếu C2 và C3 đều đọc số 42 mà không khóa ghi nhận, tổng được ghi có thể thành 55, vượt 13 triệu. Đây là lỗi kiểm soát đồng thời, không phải lý do để thu hồi tùy tiện từ khách sau khi hệ thống đã chi sai.

### 15.4. Một chứng từ gửi lại không làm tăng chi phí hợp lệ

Giả sử bản bổ sung C1 có một hóa đơn đã được tính trong tổng 20 triệu ban đầu. Phải xác định phần trùng trước khi chốt tổng chi phí mới; con số 30 triệu chỉ được dùng nếu đã loại phần trùng và xác minh phần bổ sung thực sự hợp lệ.

Mã hóa đơn giống nhau là dấu hiệu cần kiểm tra, không phải kết luận duy nhất. Cần xét đơn vị phát hành, ngày, người điều trị, dòng chi phí và quan hệ chứng từ thay thế/điều chỉnh.

Nếu C1 được điều chỉnh sau khi C2/C3 đã chiếm hết hạn mức, không được tự viết lại lịch sử theo thứ tự mới để vượt tổng 120 triệu. Cần luồng xem xét lại, xác định nghĩa vụ và cách phân bổ theo chính sách đã được phê duyệt, lưu đầy đủ quyết định thay đổi.

## 16. Mô hình dữ liệu nghiệp vụ tối thiểu

Không cần bắt đầu bằng một lược đồ kỹ thuật lớn. Trước hết phải giữ được các đối tượng sau cùng quan hệ của chúng.

| Đối tượng | Thông tin quan trọng | Rủi ro nếu thiếu |
|---|---|---|
| Người và vai trò hợp đồng | Bên mua, người được bảo hiểm, thụ hưởng, người nộp, người nhận | Chi sai người hoặc lộ thông tin |
| Quyền lợi tham gia | Mã, thời hạn, số tiền, điều kiện riêng | Lấy nhầm quyền lợi chính/bổ trợ |
| Phiên bản và sửa đổi | Khoảng hiệu lực, nội dung, căn cứ áp dụng | Dùng quyền lợi mới cho sự kiện cũ |
| Sự kiện | Nguyên nhân, ngày theo từng mục đích và nguồn xác minh | Trùng sự kiện, sai mốc tuổi hoặc phạm vi |
| Yêu cầu quyền lợi | Hồ sơ chính, trạng thái, quan hệ bổ sung | Tạo nhiều nghĩa vụ cho cùng yêu cầu |
| Bằng chứng | Loại, nơi cấp, ngày, tình trạng xác minh, quan hệ thay thế | Không giải thích được công nhận |
| Đánh giá điều kiện | Nhánh, từng tiêu chí, kết luận, người có thẩm quyền | Chỉ còn một trạng thái đen/trắng |
| Quyết định | Kết quả, căn cứ, phiên bản bảng tính, ngày phê duyệt | Thay kết quả mà mất lịch sử |
| Nghĩa vụ và thanh toán | Khoản được duyệt, người nhận, đã trả, đang chuyển, hoàn/hủy | Gửi lại thành trả hai lần |
| Sổ giới hạn | Phạm vi hạn mức, tiêu dùng, giữ chỗ, giải phóng | Nhiều hồ sơ vượt hạn mức |
| Tác động hợp đồng | Quyền lợi bị ảnh hưởng, ngày hiệu lực, nguồn quyết định | Đóng sai hợp đồng hoặc bỏ sót trách nhiệm quá khứ |

Một tài liệu có thể hỗ trợ nhiều điều kiện hoặc nhiều quyền lợi nhưng không nhất thiết được sao chép thành nhiều bản độc lập. Cần giữ quyền truy cập phù hợp và quan hệ sử dụng của tài liệu để khi có sửa đổi có thể xác định quyết định nào cần xem xét lại.

Nếu tổ chức phân biệt “dự phòng ước tính” với “giữ chỗ giới hạn”, không nhập hai số này làm một. Mục đích tài chính và mục đích ngăn chi vượt có thể khác nhau; tên trường giống nhau không chứng minh cùng bản chất.

## 17. Tiêu chí chấp nhận mẫu cho yêu cầu hệ thống

Các tiêu chí dưới đây diễn đạt kết quả nghiệp vụ cần quan sát. Chúng là ví dụ cho ca giả lập, không thay thế phê duyệt sản phẩm.

1. **Chọn đúng phiên bản:** Với sự kiện 02/01 và R2 hiệu lực 01/08, khi nhận bổ sung 01/09 thì bảng tính vẫn dùng R1 và hiển thị căn cứ ngày sự kiện.
2. **Không ghi đè ngày:** Khi người xử lý cập nhật ngày nhận chứng nhận, ngày tai nạn và ngày cấp chứng nhận không tự đổi theo.
3. **Không tự công nhận theo bộ đếm:** Khi đã qua 180 ngày nhưng chưa có kết luận phù hợp, hệ thống không tự đặt điều kiện vĩnh viễn thành đạt.
4. **Xử lý tài liệu sớm:** Giấy 02/04 được giữ trong lịch sử, đánh dấu chưa đủ mốc của nhánh R1, không bị xóa và không tạo từ chối cuối cùng tự động.
5. **Kiểm tra đúng cơ quan:** Chứng nhận đủ ngày nhưng chưa xác minh thẩm quyền phải đi vào trạng thái cần xác minh, không được lướt qua bước này chỉ vì đủ tỷ lệ.
6. **Kiểm soát nhánh thay thế:** Một hồ sơ đáp ứng hai nhánh của cùng TPD-01 chỉ tạo một tổng nghĩa vụ của quyền lợi, trừ trường hợp điều khoản có cấu phần độc lập.
7. **Bảo toàn lần bổ sung:** Tài liệu 01/09 được gắn với hồ sơ mở 05/01, có ngày nhận riêng, không tạo hạn mức hoặc ngày sự kiện mới.
8. **Không trả trùng kênh:** Hai lần nộp cùng yêu cầu qua ứng dụng và đại lý được liên kết; chỉ một nghĩa vụ có thể được chốt cho cùng kết quả xét.
9. **Đúng người nhận:** Việc chị Mai nộp hồ sơ hoặc tên con ở chỉ định tử vong không tự thay anh Nam trong lệnh chi TPD-01.
10. **Đúng số tiền:** Ca chính ra nghĩa vụ 1.000 triệu đồng, không phải 1.200; không áp thêm khấu trừ của MED-26 vào TPD-01.
11. **Đúng phần bổ sung C1:** Với tổng nghĩa vụ mới 20 và đã trả 12, phần tăng thêm là 8; không trả 20 và không áp lại khấu trừ để ra 4.
12. **Không vượt hạn mức:** Sau C1, C2 và C3 theo thứ tự đã định được ghi nhận 30 và 12; tổng MED-26 không vượt 120 dù xử lý đồng thời.
13. **Thử lại không chi lần hai:** Khi phản hồi ngân hàng chưa rõ, một yêu cầu kiểm tra hoặc thử lại không tạo thêm nghĩa vụ hoặc trừ hạn mức lần thứ hai.
14. **Đúng tác động và truy vết:** Quyết định 10/09 lưu ngày tác động TPD-01 theo ca; hồ sơ quá khứ của quyền lợi khác không bị từ chối hàng loạt và toàn bộ căn cứ cũ vẫn tra cứu được.

Các trường hợp sát ranh giới phải có dữ kiện rõ: trước, đúng và sau ngày hiệu lực; trước, đúng và sau mốc chứng nhận; khoản đã trả bằng, nhỏ hơn hoặc có mâu thuẫn với tổng nghĩa vụ mới. Nếu chưa chốt cách tính ranh giới, tiêu chí chấp nhận phải ghi đây là điểm chưa quyết định thay vì bịa kết quả.

## 18. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa |
|---|---|---|
| Dùng một cờ thương tật cho mọi sản phẩm | Nhận sai điều kiện và trả sai quyền lợi | Tách quyền lợi, nhánh, phiên bản và bằng chứng |
| Coi không làm được nghề hiện tại là TTTBVV | Thêm định nghĩa không có trong hợp đồng | Đối chiếu đúng định nghĩa của quyền lợi |
| Tự cộng tỷ lệ từ nhiều giấy khám | Sinh kết luận không thuộc thẩm quyền | Dùng kết luận hợp lệ, chuyển giám định khi cần |
| Đủ ngày thì tự chuyển thành vĩnh viễn | Chi khi chưa có chứng nhận phù hợp | Điều kiện ngày và nội dung chứng nhận phải đạt riêng |
| Gộp chờ bệnh với khoảng xác nhận | Đẩy sai mốc hoặc hướng dẫn khách nộp muộn | Lưu từng khoảng, căn cứ và mốc bắt đầu |
| Dùng ngày tiếp nhận để chọn số tiền | Hồi tố tăng hoặc giảm quyền lợi trái căn cứ | Khóa phiên bản theo ngày quy định của điều khoản |
| Thiếu tài liệu bị coi là loại trừ | Từ chối không có căn cứ và khó khiếu nại | Tách chờ bằng chứng khỏi không đạt đã chứng minh |
| Người nộp hồ sơ mặc định là người nhận | Chi sai người, phát sinh tranh chấp | Xác định tư cách nhận theo loại quyền lợi |
| Hồ sơ bổ sung trở thành yêu cầu mới | Trả lại toàn bộ hoặc cấp thêm hạn mức | Tính lại tổng nghĩa vụ, trừ phần đã giải quyết |
| Cùng tai nạn bị coi là trùng mọi quyền lợi | Bỏ sót quyền lợi độc lập | Đối soát theo cả sự kiện lẫn quyền lợi |
| Trừ tiền TTTBVV vào hạn mức viện phí không có căn cứ | Thiếu tiền của quyền lợi khác | Chỉ dùng chung theo điều khoản, tách sổ đúng phạm vi |
| Hai hồ sơ cùng đọc số dư cũ | Chi vượt hạn mức dùng chung | Kiểm tra và giữ chỗ nhất quán tại bước chốt |
| Thanh toán chưa rõ trạng thái đã cho gửi mới | Trả hai lần hoặc giải phóng sai số dư | Đối soát và dùng định danh nghĩa vụ ổn định |
| Chấm dứt hôm nay rồi bác mọi sự kiện trước đó | Bỏ sót trách nhiệm đã phát sinh | Giữ ngày tác động và xét lịch sử từng quyền lợi |

Một cách sửa chỉ có tác dụng nếu giữ lại được căn cứ và dữ liệu gốc. Việc sửa bảng tính mà xóa lịch sử hoặc thay ngày tài liệu để qua kiểm tra chỉ che lỗi, không giải quyết lỗi.

## 19. Bài thực hành

Mỗi bài dưới đây độc lập. Không lấy khoản đã trả hoặc hạn mức của bài trước chuyển sang bài sau.

### Bài 1. Ba ngày, một phiên bản

Sản phẩm giả lập A quy định sự kiện là ngày tai nạn; tiền TTTBVV dùng số tiền tại ngày này. A1 có số tiền 800 triệu đồng đến hết 30/06; A2 tăng lên 1.100 triệu từ 01/07. Tai nạn xảy ra 15/06, chứng nhận đáp ứng điều kiện được cấp 20/12, hồ sơ đủ hợp lệ 28/12. Giả định tuổi, hiệu lực, phạm vi và người nhận đều đã đạt, chưa trả khoản nào.

Hãy xác định phiên bản, số tiền và ba dữ kiện thời gian phải lưu. Ngày chứng nhận có được dùng để áp A2 không?

<details>
<summary>Tự đối chiếu bài 1</summary>

Dùng A1 và tổng quyền lợi 800 triệu đồng theo đúng giả định công thức. Ngày tai nạn 15/06 xác định sự kiện và phiên bản; ngày chứng nhận 20/12 phục vụ điều kiện công nhận; ngày đủ hồ sơ 28/12 phục vụ quản lý giải quyết theo căn cứ áp dụng. Không thay mốc này bằng mốc kia. A2 không hồi tố chỉ vì chứng nhận được cấp sau 01/07. Nếu điều khoản của sản phẩm khác quy định mốc xác định tiền khác, phải phân tích lại theo sản phẩm đó chứ không coi kết quả này là quy tắc phổ quát.

</details>

### Bài 2. Đủ thời gian nhưng thiếu đúng loại bằng chứng

Nhánh F giả lập yêu cầu kết luận của hội đồng được chỉ định trong hợp đồng, lập không sớm hơn 180 ngày sau ngày chẩn đoán xác định. Hồ sơ gửi ở ngày thứ 190 gồm giấy ra viện và giấy xác nhận nghỉ việc dài hạn; không có kết luận công nhận theo yêu cầu. Nhân viên đề nghị cho qua vì “đã hơn sáu tháng”.

Bạn cần phân biệt điều kiện nào đã có thể kiểm tra và điều kiện nào chưa đạt căn cứ. Nên đưa hồ sơ vào trạng thái nào?

<details>
<summary>Tự đối chiếu bài 2</summary>

Có thể kiểm tra mốc ngày, nhưng phải xác minh ngày chẩn đoán làm gốc và cách tính phù hợp. Ngay cả khi ngày 190 đáp ứng điều kiện thời gian, hai giấy hiện có không tự thay kết luận của cơ quan được yêu cầu và không tự chứng minh tính vĩnh viễn. Trạng thái phù hợp là cần bổ sung/xác minh bằng chứng theo quy trình, kèm yêu cầu cụ thể, mốc theo dõi và bảo toàn ngày tiếp nhận. Không tự chấp thuận do đủ ngày; cũng không tự từ chối cuối cùng chỉ vì lần nộp hiện tại thiếu kết luận.

</details>

### Bài 3. Vai trò không trùng nhau

Trong hợp đồng giả lập B, doanh nghiệp X là bên mua, chị H là người được bảo hiểm, chồng chị H được chỉ định nhận quyền lợi tử vong. Điều khoản B quy định TTTBVV trả cho người được bảo hiểm. Nhân sự công ty X nộp đủ hồ sơ, đề nghị chuyển tiền vào tài khoản công ty vì công ty đóng phí. Không có ủy quyền nhận tiền hay căn cứ chuyển quyền nào khác.

Ai là người nhận theo dữ kiện? Cần làm gì với đề nghị của công ty?

<details>
<summary>Tự đối chiếu bài 3</summary>

Chị H là người nhận theo điều khoản giả lập B. Công ty X là bên mua và người nộp không đồng nghĩa có quyền nhận khoản này; chồng chị H ở vai trò thụ hưởng tử vong cũng không tự là người nhận TTTBVV. Không chi theo đề nghị tài khoản công ty chỉ dựa trên việc đóng phí. Phải hoàn tất xác minh người nhận/tài khoản phù hợp hoặc xử lý một căn cứ đại diện/ủy quyền hợp lệ nếu sau đó thực sự được cung cấp và được quy trình cho phép. Không mặc định quy tắc của B áp cho mọi hợp đồng nhóm.

</details>

### Bài 4. Bổ sung chi phí và khấu trừ theo sự kiện

Quyền lợi M giả lập có khấu trừ 2 triệu mỗi sự kiện, sau khấu trừ trả 75%, không có giới hạn năm gây hạn chế trong bài. Ban đầu chi phí hợp lệ cùng sự kiện là 10 triệu, đã duyệt và trả 6 triệu. Tài liệu bổ sung làm tổng chi phí hợp lệ, sau loại trùng, thành 18 triệu.

Tính tổng nghĩa vụ mới và phần cần duyệt thêm. Vì sao không áp khấu trừ thêm một lần cho số tiền tăng?

<details>
<summary>Tự đối chiếu bài 4</summary>

Nghĩa vụ ban đầu là `(10 − 2) × 75% = 6 triệu`, khớp phần đã trả. Tổng nghĩa vụ mới là `(18 − 2) × 75% = 12 triệu`; phần cần duyệt thêm là `12 − 6 = 6 triệu`. Khấu trừ theo sự kiện đã được áp trong tổng nghĩa vụ mới, không áp lại theo từng lần nộp. Nếu tính phần chi phí tăng 8 rồi trừ thêm 2 sẽ ra 4,5 triệu và thiếu 1,5 triệu. Nếu trả thêm toàn bộ 12 sẽ trả trùng 6 triệu. Kết quả dựa trên giả định chi phí đã hợp lệ và đã loại trùng.

</details>

### Bài 5. Hai hồ sơ cùng giới hạn, một thông báo gửi lại

Quyền lợi N giả lập có hạn mức năm 100 triệu, đã tiêu dùng 65, không có giữ chỗ. D1 có nghĩa vụ hợp lệ trước hạn mức năm là 22 triệu, D2 là 20 triệu. Quy tắc đã duyệt cho D1 được ghi nhận trước D2. D1 được gửi thêm một lần qua đại lý nhưng đối soát xác nhận chỉ là bản gửi lại cùng yêu cầu. Các nghĩa vụ nêu trong đề đã qua khấu trừ và đồng chi trả.

Tính phân bổ D1, D2 và số dư cuối. Nêu một kiểm soát chống chi vượt và một kiểm soát chống trả trùng.

<details>
<summary>Tự đối chiếu bài 5</summary>

Khả dụng đầu là 35 triệu. D1 được 22, còn 13; D2 được 13, còn 0. Tổng tiêu dùng cuối là `65 + 22 + 13 = 100 triệu`. Phần 7 triệu của D2 chưa được phân bổ do giới hạn năm, không phải tự động là chi phí không hợp lệ. Cần kiểm tra/giữ chỗ nhất quán khi chốt để hai hồ sơ không cùng dùng 35 triệu cũ. Bản gửi lại của D1 phải liên kết hồ sơ chính và không tạo nghĩa vụ thanh toán thứ hai. Nếu kênh chuyển tiền trả trạng thái chưa rõ, đối soát nghĩa vụ cũ trước khi thử lại.

</details>

## 20. Câu hỏi tự kiểm tra

1. Tại sao một tỷ lệ tổn thương không tự quyết định số tiền TTTBVV?
2. Ngày đủ 180 ngày có tự trở thành ngày công nhận không?
3. Hợp đồng hiện tại tăng số tiền có đủ để tính lại sự kiện quá khứ không?
4. Người thụ hưởng tử vong có luôn nhận TTTBVV không?
5. Khi nào hai yêu cầu cùng một tai nạn chưa phải là trùng nghĩa vụ?
6. Vì sao một khoản đã duyệt nhưng chưa chuyển xong có thể vẫn chiếm dụng hạn mức?
7. Bổ sung tài liệu có luôn làm phát sinh khoản chi tăng thêm không?
8. Chấm dứt quyền lợi có đồng nghĩa mọi hồ sơ chưa xong đều bị từ chối không?

<details>
<summary>Gợi ý trả lời</summary>

1. Tỷ lệ chỉ có thể là một phần điều kiện của một nhánh; còn phải xét đúng sản phẩm, bằng chứng, thời điểm, phạm vi, công thức tiền và giới hạn.
2. Không. Khoảng ngày chỉ là điều kiện thời gian nếu được quy định; cần nội dung kết luận, thẩm quyền và các điều kiện khác.
3. Không. Phải xác định mốc theo điều khoản và phiên bản có hiệu lực tại sự kiện; không hồi tố nếu không có căn cứ.
4. Không. Người nhận được xác định theo loại quyền lợi và căn cứ hợp đồng, không theo nhãn thụ hưởng chung trên màn hình.
5. Khi chúng xét các quyền lợi độc lập hoặc các cấu phần được phép; vẫn phải kiểm tra điều khoản liên quan và hạn mức dùng chung nếu có.
6. Vì nghĩa vụ có thể đã được cam kết và đang chuyển. Giải phóng sớm có thể làm tiền được phân bổ cho hồ sơ khác trước khi giao dịch đầu hoàn tất.
7. Không. Có thể chỉ hoàn thiện bằng chứng hoặc gửi lại tài liệu cũ; chỉ phần nghĩa vụ hợp lệ tăng thêm mới được giải quyết thêm theo căn cứ áp dụng.
8. Không. Cần xét ngày tác động, quyền lợi nào chấm dứt và trách nhiệm đã phát sinh; không suy từ trạng thái hiện tại ra toàn bộ lịch sử.

</details>

## 21. Checklist nghiệm thu

- [ ] Xác định đúng quyền lợi TTTBVV, không nhầm với tai nạn bộ phận hoặc viện phí.
- [ ] Có định nghĩa và nhánh công nhận từ phiên bản điều khoản áp dụng.
- [ ] Phân biệt mất bộ phận với mất chức năng không hồi phục.
- [ ] Không tự tính hoặc cộng tỷ lệ giám định thay cơ quan chuyên môn.
- [ ] Giữ riêng các mốc tai nạn, chẩn đoán, chứng nhận, tiếp nhận, đủ hồ sơ và quyết định.
- [ ] Biết điều kiện nào dùng ngày sự kiện và điều kiện nào dùng mốc khác.
- [ ] Chọn đúng phiên bản, sửa đổi, số tiền và phạm vi theo ngày được quy định.
- [ ] Kiểm tra hiệu lực và khôi phục theo lịch sử, không chỉ trạng thái hiện tại.
- [ ] Tách thời gian chờ bảo hiểm khỏi khoảng xác nhận tính vĩnh viễn.
- [ ] Kiểm tra đúng cơ quan, nội dung và thời điểm chứng nhận.
- [ ] Tách thiếu bằng chứng khỏi không đạt đã có căn cứ.
- [ ] Thông báo bổ sung có mục đích, mốc theo dõi và không yêu cầu lại tài liệu không cần thiết.
- [ ] Phân biệt bên mua, người được bảo hiểm, thụ hưởng, người nộp và người nhận tiền.
- [ ] Xác minh căn cứ đại diện/ủy quyền nếu có, không suy từ tình trạng thương tật.
- [ ] Hồ sơ bổ sung liên kết sự kiện gốc và không cấp lại nghĩa vụ đầy đủ.
- [ ] Dấu hiệu trùng được xác minh theo cả sự kiện và quyền lợi, không tự gắn nhãn gian lận.
- [ ] Công thức tiền phân biệt khấu trừ, đồng chi trả, khoản đã trả và giới hạn.
- [ ] Nhiều hồ sơ cùng hạn mức có quy tắc phân bổ và kiểm soát đồng thời.
- [ ] Trạng thái giao dịch chưa rõ được đối soát trước khi thử lại hoặc giải phóng giới hạn.
- [ ] Quyết định, tác động hợp đồng và lịch sử thay đổi được giữ nguyên vết, giải thích được.

## 22. Kết luận

Một mô hình TTTBVV đúng phải trả lời được năm câu: **điều kiện nào**, **bằng chứng nào**, **đúng mốc nào**, **còn bao nhiêu tiền**, **ai được nhận**. Không câu nào có thể được thay bằng một cờ “thương tật” hoặc trạng thái hợp đồng hiện tại.

Tư duy xuyên suốt là khóa căn cứ trước khi tính: xác định đúng sự kiện và phiên bản; kiểm tra nhánh công nhận bằng chứng cứ hợp lệ; tính nghĩa vụ cùng khoản đã giải quyết và giới hạn; xác định đúng người nhận; ghi lại tác động và lịch sử. Hồ sơ bổ sung, hồ sơ trùng và hồ sơ cùng hạn mức đều phải quay lại chuỗi này thay vì được xử lý như những ngoại lệ thủ công không có quy tắc.

Các mô hình dữ liệu, bảng quyết định, tiêu chí chấp nhận và phép tính tình huống là nội dung phân tích giả lập của bài học. Khi triển khai sản phẩm thật, bộ phận sản phẩm, bồi thường, y khoa và pháp chế phải xác nhận căn cứ áp dụng; không dùng bài học để thay văn bản hợp đồng hoặc kết luận chuyên môn.

## 23. Tài liệu tham khảo

Nguồn gốc dùng để đối chiếu cách đọc, truy cập ngày 17/12/2026:

1. [Luật Kinh doanh bảo hiểm, văn bản hợp nhất 31/VBHN-VPQH](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf): nền tảng hợp đồng và thời hạn, đặc biệt Điều 30–31 cho nội dung được dẫn trong bài.
2. [Manulife, quy tắc điều kiện điều khoản sản phẩm liên kết chung phiên bản 3, Xanh Ước Mơ](https://www.manulife.com.vn/content/dam/insurance/vn/documents/service-docs/san-pham/xanh-uoc-mo/Full-TnC-ULP50.pdf): đọc phối hợp Điều 9 và Điều 11, không tách định nghĩa khỏi cách chi trả.
3. [Sun Life, quy tắc và điều khoản SUN–Sống Sáng](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-dieu-khoan-sun-song-sang.pdf): mục 1.19 và Điều 18 cho ví dụ về nhánh định nghĩa và thứ tự nhận quyền lợi.
