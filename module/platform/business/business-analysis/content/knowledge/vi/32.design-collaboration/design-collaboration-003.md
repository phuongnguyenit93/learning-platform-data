# Làm rõ ranh giới giữa yêu cầu và quyết định thiết kế giải pháp

Trong một cuộc trao đổi, người dùng có thể nói “thêm một nút duyệt nhanh”, BA ghi thành yêu cầu, nhóm phát triển chọn cách xử lý bằng một API mới, rồi mọi người coi cả ba là điều bắt buộc. Khi phương án không giải quyết được vấn đề chờ đợi, nhóm khó biết phải xem lại nhu cầu, quy tắc hay cách thiết kế.

Ranh giới giữa yêu cầu và thiết kế giúp các bên biết **điều gì cần được đáp ứng, điều gì đã bị ràng buộc bởi một quyết định có hiệu lực và điều gì vẫn còn có thể lựa chọn**. Ranh giới này không dùng để cấm BA tham gia thiết kế hoặc cấm kỹ thuật phát hiện yêu cầu. Nó giúp nhóm hợp tác mà không biến giả định thành nghĩa vụ và không âm thầm thay đổi nhu cầu trong lúc chọn giải pháp.

Bài học thuộc chương **Phối hợp thiết kế** của BUSINESS_ANALYSIS. Nội dung nối khảo sát nhu cầu, quy trình và quy tắc nghiệp vụ với đặc tả, nghiệm thu, đối soát dữ liệu và phân định trách nhiệm giữa các hệ thống. Các mã, vai trò, phương án và ngưỡng bổ sung trong ví dụ đều là **giả lập phục vụ học tập**, cần được xác nhận trong dự án thật trước khi trở thành ràng buộc.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt mục tiêu kinh doanh, yêu cầu, ràng buộc và phương án thiết kế bằng căn cứ và phạm vi, thay vì chỉ nhìn câu chữ.
- Phát hiện một phương án đã bị ghi nhầm thành yêu cầu hoặc một yêu cầu bị làm yếu đi bởi quyết định thiết kế.
- Viết yêu cầu đủ rõ để kiểm chứng mà vẫn giữ những lựa chọn thiết kế chưa cần khóa.
- Nhận ra trường hợp một chi tiết công nghệ hoặc giao diện là ràng buộc hợp lệ và cần được quản lý như yêu cầu đối với phạm vi đang xét.
- Liên kết quyết định thiết kế với nhu cầu, tiêu chí, bằng chứng và người có thẩm quyền.
- Xử lý phát hiện mới, xung đột và thay đổi trong quá trình phối hợp thiết kế.

## 2. Không chỉ là “yêu cầu nói làm gì, thiết kế nói làm thế nào”

Cách nói “yêu cầu là làm gì, thiết kế là làm thế nào” hữu ích khi bắt đầu trao đổi, nhưng chưa đủ để phân loại mọi trường hợp.

Một yêu cầu có thể rất cụ thể: “phiếu đúng 20.000.000 đồng phải chọn cấp giám đốc”. Sự cụ thể này xuất phát từ quy tắc nghiệp vụ, không làm nó trở thành thiết kế. Một quyết định thiết kế cũng có thể ở mức rất rộng: “tách xử lý hoàn tiền thành một dịch vụ riêng”. Mức khái quát không tự biến nó thành nhu cầu kinh doanh.

Một tổ chức có thể đã chọn nền tảng định danh chung. Với nhóm đang thiết kế một ứng dụng con, việc phải dùng nền tảng đó là ràng buộc có hiệu lực nếu có căn cứ và thẩm quyền phù hợp. Cùng một chi tiết từng là quyết định thiết kế ở phạm vi tổ chức có thể trở thành đầu vào bắt buộc ở phạm vi ứng dụng.

Vì vậy, cần hỏi đồng thời:

1. Câu này xuất phát từ vấn đề, quy tắc, hợp đồng, chính sách hay từ một phương án vừa được đề xuất?
2. Ai có quyền xác nhận và trong phạm vi nào?
3. Điều bắt buộc nằm ở kết quả, thuộc tính chất lượng hay một cách thực hiện cụ thể?
4. Nếu có cách khác đạt cùng kết quả, có được phép dùng không? Nếu không, vì sao?
5. Bằng chứng nào chứng minh điều bắt buộc đã được đáp ứng?

Câu trả lời “vì người dùng nói vậy” là đầu vào để tìm hiểu, chưa phải lúc nào cũng đủ căn cứ khóa thiết kế. Ngược lại, câu trả lời “đây là chi tiết kỹ thuật” cũng không đủ để bỏ qua một ràng buộc đã có hiệu lực.

## 3. Các loại phát biểu cần giữ rõ trong hồ sơ

| Loại phát biểu | Nội dung chính | Ví dụ |
|---|---|---|
| Mục tiêu/kết quả kinh doanh | Giá trị hoặc thay đổi mong muốn | Giảm chờ xử lý mà không để phiếu đi sai cấp |
| Nhu cầu của bên liên quan | Công việc, khó khăn hoặc khả năng họ cần | Người duyệt nhận biết được phiếu đang chờ thuộc trách nhiệm của mình |
| Quy tắc nghiệp vụ | Điều kiện và quyết định phải tuân thủ | Phiếu đủ điều kiện từ 20.000.000 đồng chọn cấp giám đốc |
| Yêu cầu chức năng | Hành vi hệ thống phải cung cấp | Kiểm tra số tiền trước khi đi tiếp sang bước chứng từ/cấp duyệt |
| Yêu cầu chất lượng | Mức chất lượng cần đạt trong điều kiện xác định | Phép đo phản hồi phải đạt ngưỡng với tải, dữ liệu và cửa sổ đã được chốt |
| Ràng buộc | Giới hạn bắt buộc đối với các lựa chọn | Phải tích hợp với hệ thống định danh đã được tổ chức quyết định áp dụng, nếu có quyết định hợp lệ |
| Giả định | Điều tạm coi là đúng nhưng chưa đủ xác nhận | Người duyệt kiểm tra hàng đợi ít nhất một lần mỗi giờ |
| Phương án/ quyết định thiết kế | Cách tổ chức giải pháp để đáp ứng yêu cầu trong các ràng buộc | Hiển thị hàng đợi theo tuổi chờ; dùng một cơ chế lưu trạng thái để ngăn ghi nhận hoàn trùng |

Một câu có thể chứa nhiều lớp. “Gửi email mỗi 15 phút để giảm thời gian chờ” gồm một kết quả mong muốn và một cách thực hiện. BA tách chúng để xác nhận: người nào cần biết điều gì, khi nào cần biết, email có phù hợp không và có thật sự giảm chờ không.

Không cần gắn một nhãn duy nhất cho mọi dòng bằng mọi giá. Một yêu cầu bảo mật có thể dẫn đến hành vi chức năng cụ thể và các ràng buộc kỹ thuật. Điều quan trọng là các phần bắt buộc, giả định, cách kiểm chứng và quyền quyết định không bị lẫn.

## 4. Sáu dấu hiệu một phương án đang bị biến thành yêu cầu

### 4.1. Có cách làm nhưng thiếu vấn đề cần giải quyết

“Thêm nút đỏ trên trang chủ” chưa cho biết ai dùng, trong tình huống nào và kết quả nào cần đạt. BA hỏi về tác vụ và hậu quả khi không có nút đó. Một mẫu giao diện có thể hữu ích để người dùng diễn đạt nhu cầu, nhưng vẫn cần tìm hiểu nghĩa vụ phía sau mẫu.

### 4.2. Không giải thích được vì sao phải dùng đúng cách đó

Nếu nhiều cách đáp ứng cùng điều kiện đều có thể chấp nhận, phần cách làm có thể là phương án thiết kế. Nếu chỉ một cách được phép vì hợp đồng, chuẩn nội bộ hoặc hạn chế vận hành, ghi căn cứ và phạm vi ràng buộc thay vì xóa chi tiết đó khỏi yêu cầu.

### 4.3. Tiêu chí nghiệm thu chỉ kiểm tra đã xây đúng phương án

“Có bộ đếm màu đỏ trên màn hình” chứng minh một thành phần đã tồn tại, nhưng chưa chứng minh người duyệt tìm được phiếu cần xử lý. Nhóm có thể cần kiểm tra cả cấu phần được chốt và tác vụ/kết quả mà nó phải hỗ trợ.

### 4.4. Người đề xuất phương án bị hiểu là người phê duyệt nghĩa vụ

Một lập trình viên có thể đề xuất một cơ chế, người dùng có thể vẽ màn hình và BA có thể phác thảo luồng tương tác. Những đóng góp đó không tự chuyển thành ràng buộc đã được người có thẩm quyền chấp thuận.

### 4.5. Từ “phải” xuất hiện trước khi xác nhận giả định

“Phải gửi nhắc mỗi 15 phút vì nếu không người duyệt không biết có phiếu” dựa trên một giả định về hành vi. Cần kiểm tra nguồn thông tin và nhu cầu thông báo, kể cả khả năng nhiều thông báo gây quá tải. Không mặc định phương án sai; cũng không mặc định nó đã cần thiết.

### 4.6. Một quyết định cục bộ làm thay đổi nghiệp vụ nhưng không ai ghi nhận

Nhóm thiết kế có thể chọn cấp trước rồi mới kiểm tra chứng từ để tái sử dụng màn hình sẵn có. Nếu quy tắc bắt buộc yêu cầu bổ sung trước chọn cấp, đây không còn là lựa chọn nội bộ không ảnh hưởng nghiệp vụ. Cần nhận diện xung đột và sửa phương án hoặc xử lý đề nghị thay đổi đúng thẩm quyền; không âm thầm đổi nghĩa yêu cầu.

## 5. Không làm yêu cầu trở nên mơ hồ chỉ để giữ tự do thiết kế

Giữ không gian lựa chọn không có nghĩa viết “hệ thống xử lý hợp lý”. Một yêu cầu tốt nêu rõ kết quả, điều kiện và giới hạn bắt buộc; nó chỉ để mở những phần cách làm chưa bị ràng buộc.

So sánh:

| Câu | Vấn đề hoặc ý nghĩa |
|---|---|
| “Hệ thống duyệt phiếu phù hợp” | Chưa rõ quy tắc và kết quả cần kiểm chứng |
| “Dùng hai trang màn hình liên tiếp, trang một kiểm tra chứng từ, trang hai chọn cấp” | Đã chọn cấu trúc giao diện; cần biết đó là phương án hay ràng buộc được xác nhận |
| “Với số tiền hợp lệ nhưng thiếu chứng từ, trả phiếu để bổ sung trước khi chọn hoặc tạo cấp duyệt” | Nêu hành vi và thứ tự bắt buộc, vẫn để mở số trang và bố cục màn hình |
| “Không hiển thị nút chọn cấp khi thiếu chứng từ” | Có thể là một phần hành vi giao diện; riêng điều này chưa chứng minh hệ thống không chọn cấp ở phía xử lý |

BA cần mô tả cả trạng thái nghiệp vụ và tác động mà nhóm phải tránh. Nếu chỉ cấm hiển thị một nút, một tác vụ nền vẫn có thể tạo cấp trước khi đủ điều kiện. Nếu chỉ mô tả xử lý phía máy chủ, người dùng có thể thiếu phản hồi để biết cách bổ sung. Những lớp này liên quan nhưng không thay thế nhau.

Một bản mẫu giao diện, mô hình BPMN, bảng quyết định DMN và đặc tả API có thể cùng tham gia làm rõ. Mỗi tài liệu cần được ghi đúng vai trò và phiên bản. Không mặc định hình vẽ đẹp hơn được ưu tiên hơn quy tắc đã xác nhận khi hai phần mâu thuẫn.

## 6. Tình huống chính: ranh giới trong quy trình duyệt phiếu

### 6.1. Dữ kiện bắt buộc

Quy trình dùng đồng Việt Nam và có thứ tự:

1. Kiểm tra số tiền là **số nguyên dương**. Không tự làm tròn số thập phân để coi là hợp lệ.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với số tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.

| Số tiền, đồng | Chứng từ | Kết quả theo dữ kiện |
|---:|---|---|
| 0 | Đủ | Không hợp lệ; không đi tiếp sang chọn cấp |
| -10 | Đủ | Không hợp lệ |
| 1,5 | Đủ | Không hợp lệ vì không phải số nguyên |
| 19.999.999 | Thiếu | Trả bổ sung; chưa chọn cấp |
| 19.999.999 | Đủ | Chọn trưởng bộ phận |
| 20.000.000 | Đủ | Chọn giám đốc |

Dấu chấm là dấu tách hàng nghìn; 1,5 là số thập phân trong bảng. Định dạng chuỗi nhập và cách chuẩn hóa giá trị cần được làm rõ riêng; không dùng sự mơ hồ định dạng để sửa dữ kiện nghiệp vụ.

Chọn đúng **cấp** chưa chứng minh một cá nhân cụ thể có quyền duyệt. Quy tắc phạm vi đơn vị, danh tính và ủy quyền nếu cần phải được xác nhận riêng. Bài không tự suy ra một chính sách quyền chi tiết chỉ từ ngưỡng tiền.

### 6.2. Các phần bắt buộc và phần còn mở

| Nội dung | Cách xử lý trong hồ sơ | Không gian lựa chọn còn lại |
|---|---|---|
| Chỉ chấp nhận số tiền nguyên dương cho luồng tiếp theo | Quy tắc/yêu cầu cần kiểm chứng | Kiểm tra thêm ở giao diện để phản hồi sớm, cách diễn đạt lỗi, tổ chức mã xử lý; kiểm soát hệ thống vẫn phải bảo đảm quy tắc |
| Thiếu chứng từ thì bổ sung trước chọn cấp | Quy tắc thứ tự bắt buộc | Một trang hay nhiều trang, mẫu thông báo, cách dẫn đến bổ sung |
| Ngưỡng dưới/từ 20.000.000 đồng | Quy tắc quyết định bắt buộc | Biểu diễn bằng bảng quy tắc, cấu hình hoặc mã; cần quản lý phiên bản và kiểm tra đúng biên |
| Người duyệt nhận ra phiếu thuộc trách nhiệm | Nhu cầu cần đặc tả phạm vi quyền, thông tin và tác vụ | Danh sách, bộ lọc, tìm kiếm hoặc thông báo, sau khi so sánh phù hợp |
| Đo chờ và sai cấp | Yêu cầu thông tin cần định nghĩa đủ | Cách thu sự kiện, lưu dữ liệu, tính và trình bày báo cáo |
| Sử dụng đúng một loại cơ sở dữ liệu vì nhóm quen | Ban đầu là đề xuất/ưu tiên kỹ thuật, chưa tự trở thành ràng buộc nghiệp vụ | So sánh với yêu cầu và ràng buộc thực; nếu có quyết định nền tảng hợp lệ thì ghi căn cứ |

Cột “còn mở” không có nghĩa BA mặc định mọi phương án đều đạt. Nhóm cần đánh giá chất lượng, vận hành, chi phí, bảo mật và giới hạn của từng cách làm. Chỉ những phương án đáp ứng phần bắt buộc mới đáng tiếp tục so sánh.

### 6.3. Một thiết kế có vẻ hợp lý nhưng không đáp ứng

Phương án giả lập A cho người dùng chọn cấp ngay khi nhập số tiền, sau đó mới kiểm tra chứng từ khi bấm gửi. Nhóm giải thích rằng “phiếu cuối cùng vẫn bị trả lại nếu thiếu”.

Phương án này không đáp ứng thứ tự trong dữ kiện. Kiểm soát không chỉ quy định trạng thái cuối mà còn quy định **chưa được chọn cấp trước khi bổ sung**. Không thể chấp nhận bằng cách nói đây là chi tiết trải nghiệm hoặc chi tiết cài đặt.

Một phương án giả lập B kiểm tra số tiền, kiểm tra chứng từ và chỉ chọn cấp khi phiếu đủ điều kiện. Nó phù hợp với thứ tự nêu trên, nhưng chưa đủ bằng chứng để kết luận toàn bộ thiết kế đạt: còn cần xác nhận quyền, trạng thái lỗi, cách ghi nhận sự kiện, kiểm thử và các thuộc tính chất lượng liên quan.

Điều này cho thấy hai mức đánh giá: loại một phương án vi phạm điều kiện bắt buộc; rồi tiếp tục so sánh/kiểm chứng các phương án còn lại. Một phương án không sai trình tự chưa tự động là phương án tốt nhất.

## 7. Chỉ số cũng có ranh giới giữa yêu cầu và cách đo

Bối cảnh yêu cầu đo **thời gian chờ** và **tỷ lệ sai cấp**. Đây là nhu cầu thông tin nghiệp vụ; các bên phải chốt nghĩa trước khi chọn bảng dữ liệu hoặc công cụ báo cáo.

### 7.1. Định nghĩa cần giữ ổn định

Trong tình huống này:

    Thời gian chờ = thời điểm người duyệt thực sự bắt đầu xem xét
                     − thời điểm phân công ban đầu vào hàng đợi

Nếu phân công sai rồi sửa lại, vẫn giữ mốc phân công ban đầu. Nếu chưa bắt đầu tại thời điểm chốt, báo số phiếu và tuổi chờ. Nếu đã bắt đầu nhưng thiếu mốc, báo thiếu dữ liệu; không gán bằng không, không giả làm phiếu chưa bắt đầu và không thay bằng thời điểm hoàn tất.

Thời gian bổ sung chứng từ trước lúc phiếu đủ điều kiện vào hàng đợi được đo riêng nếu cần đánh giá cả hành trình. API phản hồi nhanh không đồng nghĩa người duyệt bắt đầu sớm; hai chỉ số có mốc và yếu tố ảnh hưởng khác nhau.

    Tỷ lệ sai cấp ban đầu = số phiếu đủ điều kiện chọn sai cấp ở lần phân công đầu
                            / số phiếu đủ điều kiện đã được phân công lần đầu

Đếm theo mã phiếu duy nhất trong cùng nhóm và cửa sổ quan sát. Phiếu có số tiền không hợp lệ hoặc thiếu chứng từ mà vẫn được phân công là lỗi kiểm soát đầu vào, báo riêng. Sửa cấp không xóa lần sai ban đầu. Mẫu số bằng không nghĩa là chỉ số chưa xác định, không phải 0%.

### 7.2. Thiết kế thu thập dữ liệu phải bảo vệ ý nghĩa này

Nhóm có thể cân nhắc các cách ghi sự kiện, lưu lịch sử, trích xuất và tổng hợp. Dù chọn cách nào, phải trả lời được: dữ liệu nào chứng minh phân công đầu, sửa phân công, bắt đầu xem xét và phiên bản quy tắc?

Một thiết kế chỉ lưu người duyệt hiện tại có thể không đủ để tính tỷ lệ sai cấp ban đầu. Một thiết kế ghi đè thời điểm phân công sau mỗi lần đổi người duyệt có thể làm giảm thời gian chờ giả tạo. Một thiết kế dùng sự kiện mở danh sách để suy ra bắt đầu xử lý cần được kiểm tra với nghiệp vụ; việc tải nền chưa chứng minh con người thực sự bắt đầu xem xét.

Nếu thiết kế không cung cấp được thông tin cần cho phép đo, không tự đổi công thức báo cáo để hợp với dữ liệu đang có. Nhóm cần bổ sung thiết kế hoặc ghi nhận đề nghị thay đổi yêu cầu, với tác động và thẩm quyền rõ ràng.

## 8. Dùng nguyên mẫu để khám phá, không biến nó thành bằng chứng hoàn tất

Một nguyên mẫu có thể giúp người dùng nhận ra dữ liệu còn thiếu, trạng thái khó hiểu và điểm chuyển trách nhiệm chưa rõ. BA và người thiết kế cùng dùng nó để đặt câu hỏi:

- Người lập hiểu được vì sao phiếu dừng ở kiểm tra tiền hay ở bổ sung chứng từ không?
- Người duyệt biết phiếu nào thuộc trách nhiệm và phiếu nào đang chờ lâu không?
- Nếu số tiền đúng 20.000.000 đồng, trạng thái và cấp hiển thị có nhất quán với quy tắc không?
- Nếu hệ thống không nhận đủ phản hồi khi gửi, người dùng có biết trạng thái và bước kiểm tra tiếp theo không?
- Người dùng có thể hoàn thành tác vụ với thiết bị và nhu cầu tiếp cận thuộc phạm vi dự án không?

Ghi phản hồi theo lớp: nhu cầu được phát hiện, vấn đề về hành vi, lựa chọn bố cục, giả định cần kiểm tra và quyết định đã được xác nhận. Không chuyển mọi sở thích của một người thành yêu cầu chung cho tất cả.

Nguyên mẫu có thể mô phỏng luồng đúng nhưng không có xử lý thật, phân quyền hay lịch sử thật. Kết quả người dùng thao tác được trên nguyên mẫu không chứng minh bản triển khai đã bảo đảm quy tắc ở máy chủ, ngăn dữ liệu trùng hoặc đáp ứng tải vận hành.

Nếu một nguyên mẫu đã được chốt làm một phần đặc tả, cần nêu phiên bản và những phần có tính ràng buộc: nội dung bắt buộc, thứ tự tác vụ, hành vi lỗi hoặc bố cục cụ thể. Những yếu tố minh họa như dữ liệu mẫu, màu tạm và cỡ màn hình mặc định cần được ghi đúng phạm vi để tránh hiểu nhầm.

## 9. Tình huống độc lập: hoàn tiền và yêu cầu gửi trùng

### 9.1. Dữ kiện và các giả định bổ sung

Tình huống được cung cấp: đơn hàng trị giá **900.000 đồng**, có hai lần hoàn tiền **300.000 đồng** và **200.000 đồng**; yêu cầu thứ hai được gửi trùng.

Đây là ca độc lập với quy trình duyệt phiếu. Không áp dụng ngưỡng 20.000.000 đồng hoặc dữ liệu thời gian chờ của phiếu vào ca hoàn tiền.

Để phân tích rõ ranh giới trong ví dụ, bổ sung các **giả định học tập** sau:

- Hai lần hoàn là hai ý định hoàn tiền hợp lệ khác nhau, được phép theo nghiệp vụ giả lập.
- Lần thứ nhất mang mã ý định RF-01, số tiền 300.000 đồng; lần thứ hai mang mã RF-02, số tiền 200.000 đồng. Bản gửi trùng vẫn là **cùng ý định RF-02**, không phải một lần hoàn thứ ba.
- Cả hai ý định thực sự hoàn thành thành công đúng một lần; không có giao dịch hoàn khác, phí, đổi tiền hoặc điều chỉnh khác trong phép tính.
- Dấu vết trao đổi và kết quả cuối cho phép xác nhận việc hoàn thành. Đây là giả định để tính số dư, chưa phải bằng chứng một nhà cung cấp thật đã xử lý.

Từ dữ kiện và các giả định này:

    Tổng hoàn đúng = 300.000 + 200.000 = 500.000 đồng
    Giá trị còn lại = 900.000 − 500.000 = 400.000 đồng

Nếu ghi nhận bản gửi trùng như một lần hoàn mới, tổng hoàn bị ghi thành 700.000 đồng và giá trị còn lại bị ghi thành 200.000 đồng. Việc tổng hoàn sai 700.000 đồng vẫn nhỏ hơn 900.000 đồng cho thấy **chỉ kiểm tra không vượt giá trị đơn hàng chưa đủ ngăn hoàn trùng**.

### 9.2. Điều gì là yêu cầu, điều gì là cơ chế?

| Phát biểu | Phân tích |
|---|---|
| Một ý định hoàn hợp lệ không được tạo thêm tác động tài chính khi cùng yêu cầu được gửi lại | Kết quả nghiệp vụ cần bảo vệ; cần định nghĩa phạm vi và cách nhận diện cùng ý định |
| RF-01 và RF-02 phải được giữ là hai lần hoàn riêng | Quy tắc nhận dạng trong dữ liệu giả lập, không gộp chỉ vì cùng đơn hàng |
| Phải dùng mã yêu cầu ổn định khi gửi lại cùng ý định | Có thể trở thành yêu cầu hợp đồng giao tiếp sau khi thống nhất trách nhiệm và vòng đời mã; không tự giả định mọi bên đã hỗ trợ |
| Dùng một bảng cơ sở dữ liệu có ràng buộc duy nhất cho mã ý định | Một cơ chế thiết kế có thể góp phần ngăn trùng cục bộ; chưa tự chứng minh tác động bên ngoài không xảy ra hai lần |
| Khóa nút hoàn tiền sau lần bấm đầu | Một biện pháp giao diện; không đủ bảo vệ trước gửi lại từ mạng, tác vụ nền hoặc hai phiên đồng thời |
| Dùng hàng đợi, khóa, giao dịch, bộ nhớ đệm hoặc cơ chế tại nhà cung cấp | Các lựa chọn/biện pháp cần đánh giá theo phạm vi; tên công nghệ không thay thế bằng chứng về kết quả |

Mã RF-02 trong bài là mã ý định giả lập được cung cấp để phân tích. Trong hệ thống thực tế, BA và kỹ thuật cần làm rõ bên tạo mã, tính ổn định qua gửi lại, phạm vi duy nhất, thời hạn lưu nhận dạng, quyền truy cập và cách xử lý cùng mã nhưng khác nội dung. Không tự lấy “cùng số tiền và cùng đơn hàng” làm bằng chứng chắc chắn của một bản gửi trùng: có thể tồn tại hai ý định hợp lệ cùng số tiền nếu nghiệp vụ cho phép.

Một quy tắc giao tiếp đề xuất có thể là: cùng mã ý định và cùng nội dung được liên kết về một kết quả xử lý; cùng mã nhưng nội dung khác bị phát hiện và không được âm thầm tạo tác động mới. Đây là **đề xuất cần thống nhất với các bên**, không phải dữ kiện đã có của một API cụ thể.

### 9.3. Vượt ranh giới hệ thống làm xuất hiện yêu cầu cần làm rõ

Ứng dụng có thể nhận một timeout sau khi gửi lệnh hoàn đến bên xử lý thanh toán. Timeout chỉ cho biết bên gọi chưa nhận được kết quả trong thời hạn; chưa đủ để kết luận bên ngoài chưa hoàn tiền.

Nếu thiết kế tự tạo mã mới rồi gửi lại, nó có thể biến cùng ý định thành hai tác động. Nếu thiết kế chỉ đánh dấu thất bại rồi không đối soát, trạng thái nội bộ có thể khác trạng thái bên ngoài. Cần xác định cách tra cứu, nhận thông báo, đối soát và xử lý ngoại lệ theo năng lực thực của bên tích hợp.

BA không cần tự chọn thuật toán phân tán để tham gia được cuộc trao đổi. BA cần làm rõ những câu hỏi nghiệp vụ và trách nhiệm:

1. Ai khởi tạo ý định hoàn và ai được phép gửi lại?
2. Trạng thái nào được hiển thị khi kết quả chưa biết? Người vận hành phải làm gì trước khi thử lại?
3. Bên nào xác nhận kết quả tài chính cuối cùng theo hợp đồng giao tiếp đã thống nhất?
4. Mã nào cho phép nối ý định, các lần gửi và giao dịch tài chính?
5. Khi dữ liệu hai bên khác nhau, ai điều tra, ai quyết định cách xử lý và bằng chứng nào phải giữ?
6. Phạm vi lịch sử cần giữ là gì để một bản gửi lại muộn vẫn không bị hiểu sai? Thời hạn cụ thể cần được người có thẩm quyền xác nhận.

Một cơ chế chống trùng cục bộ cần được đánh giá trong toàn bộ luồng. “Có khóa duy nhất” không đủ để tuyên bố một tác động bên ngoài luôn đúng một lần; phải xét thứ tự ghi trạng thái, gửi lệnh, kết quả không rõ và phục hồi sau lỗi. Ngược lại, không cần ghi mọi chi tiết thiết kế đó vào một câu yêu cầu nghiệp vụ duy nhất; có thể liên kết các yêu cầu dẫn xuất, hợp đồng giao tiếp và hồ sơ quyết định.

### 9.4. Thiết kế làm lộ yêu cầu thiếu

Khi nhóm kỹ thuật hỏi “nếu cùng RF-02 đến hai nơi gần như đồng thời thì sao?”, đây có thể là một phát hiện cần bổ sung vào đặc tả và kế hoạch kiểm chứng. Không nên trả lời “đó là việc kỹ thuật” rồi bỏ qua kết quả tài chính phải bảo vệ.

Yêu cầu được làm rõ có thể nêu cùng một ý định, dù có nhiều lần nhận hoặc đồng thời, chỉ có một kết quả nghiệp vụ được ghi nhận là hoàn thành; các lần nhận phải truy lại được. Nhóm thiết kế đề xuất cơ chế đáp ứng và giới hạn. Nếu phụ thuộc bên ngoài chưa có năng lực cần thiết, phải đưa giới hạn và phương án xử lý vào quyết định, thay vì cam kết kết quả vượt khả năng kiểm soát.

Khi yêu cầu mới thực chất làm thay đổi phạm vi hoặc chi phí, BA ghi căn cứ phát hiện, đánh giá ảnh hưởng và lấy quyết định phù hợp. Phát hiện muộn không phải lý do để âm thầm đưa thêm nghĩa vụ vào bản thiết kế mà người có thẩm quyền chưa được biết.

## 10. Yêu cầu chất lượng và ràng buộc thiết kế

Những câu như “nhanh”, “an toàn” và “dễ bảo trì” thường là nơi ranh giới bị mờ. Người đề xuất có thể chỉ ra một công nghệ được cho là giải pháp, trong khi mức chất lượng cần đạt chưa được xác nhận.

Một yêu cầu chất lượng cần nêu rõ đối tượng, điều kiện, chỉ số, ngưỡng và cách đánh giá. Một câu “dùng bộ nhớ đệm để màn hình nhanh” có thể được tách thành:

- Nhu cầu: người duyệt tìm và mở được phiếu cần xử lý trong bối cảnh công việc đã xác định.
- Yêu cầu chất lượng đề xuất: thời gian phản hồi của hành trình được đo theo hồ sơ tải/dữ liệu và ngưỡng do người có thẩm quyền xác nhận.
- Lựa chọn thiết kế: có dùng bộ nhớ đệm hay không, cho dữ liệu nào và làm mới ra sao.
- Câu hỏi ảnh hưởng: dữ liệu cũ có thể làm hiển thị sai trạng thái, sai quyền hoặc gây quyết định dựa trên thông tin đã thay đổi không?

Không tự đưa một con số quen thuộc vào yêu cầu rồi coi là đã được chấp thuận. Có thể ghi ngưỡng đề xuất với căn cứ và trạng thái chờ xác nhận. Nếu chưa biết tải hoặc mức chậm chấp nhận được, đó là điểm mở ảnh hưởng so sánh phương án.

Một ràng buộc như “dữ liệu phải ở một vị trí lưu trữ được quy định” cần có nguồn chính sách/hợp đồng, phạm vi dữ liệu, người xác nhận và phiên bản áp dụng. Không tự viện một quy định pháp lý chưa được cung cấp để khóa kiến trúc. Bài học không đặt ra một nghĩa vụ pháp lý hoặc chuẩn kỹ thuật cụ thể cho tình huống.

### Ràng buộc cũng cần được truy vấn khi thiếu căn cứ

Nếu một người nói “bắt buộc dùng nền tảng X”, BA làm rõ đây là quyết định có hiệu lực hay một ưu tiên. Cần ghi:

| Thông tin | Mục đích |
|---|---|
| Nguồn và người có quyền | Biết ai có thể xác nhận hoặc cho xem xét thay đổi |
| Phạm vi | Tránh áp dụng ràng buộc của một hệ thống cho mọi hệ thống |
| Lý do | Đánh giá ảnh hưởng nếu điều kiện gốc thay đổi |
| Thời điểm/phiên bản | Biết quyết định còn hiệu lực và áp dụng cho giai đoạn nào |
| Ngoại lệ, nếu cơ chế cho phép | Nêu đúng cách xem xét; không tự tạo ngoại lệ |
| Cách kiểm chứng | Biết thiết kế và triển khai đáp ứng ràng buộc đến đâu |

Có căn cứ không có nghĩa ràng buộc vĩnh viễn không thể thay đổi. Khi nó khiến mục tiêu không khả thi hoặc tạo xung đột, nhóm ghi vấn đề và trình đúng người có quyền; trong thời gian đó không tự coi ràng buộc đã hết hiệu lực.

## 11. Quyền quyết định và trách nhiệm phối hợp

Phân vai dựa trên cơ chế quản trị thực tế. Bảng sau là khung trao đổi, không mặc định chức danh nào trong mọi tổ chức đều có cùng thẩm quyền.

| Vai trò | Đóng góp thường cần | Quyền cần xác nhận rõ |
|---|---|---|
| Chủ quy trình/đại diện nghiệp vụ | Giải thích quy tắc, hậu quả và ngoại lệ nghiệp vụ | Xác nhận hoặc thay đổi quy tắc nào, trong phạm vi nào |
| Người quản lý sản phẩm/phạm vi | Cân đối giá trị, thứ tự ưu tiên và nguồn lực | Chấp thuận phạm vi và đánh đổi nào |
| BA | Khai thác nhu cầu, mô hình hóa, phát hiện mâu thuẫn, duy trì truy vết | Có quyền xác nhận nội dung nào hay chủ yếu điều phối |
| Thiết kế trải nghiệm | Làm rõ tác vụ, tương tác và khả năng sử dụng | Quyết định bố cục/hành vi nào trong giới hạn đã thống nhất |
| Kiến trúc/kỹ thuật | Đánh giá khả thi, đề xuất và giải thích cơ chế | Quyết định kỹ thuật nào được ủy quyền; xung đột nào cần trình lại |
| Kiểm thử | Làm rõ tiêu chí và cung cấp bằng chứng | Kết luận phạm vi thử và giới hạn; không mặc định quyền thay đổi nhu cầu |
| Vận hành, dữ liệu, bảo mật/kiểm soát | Cung cấp yêu cầu vận hành, dữ liệu và giới hạn liên quan | Xác nhận ràng buộc/ngoại lệ trong phạm vi có thẩm quyền |

BA có thể cùng người thiết kế phác thảo màn hình và cùng kỹ thuật phân tích trạng thái. Việc tham gia này cần thiết khi nó giúp làm rõ nhu cầu và tác động. Tuy nhiên, nếu BA đề xuất dùng một công nghệ, đề xuất đó cũng phải chịu đánh giá và quyền quyết định như mọi phương án khác.

Kỹ thuật có thể phát hiện một yêu cầu chưa đầy đủ và đề nghị sửa. Việc này không có nghĩa nhóm kỹ thuật tự chọn lại quy tắc tiền hoặc xóa một kiểm soát bắt buộc để thuận triển khai. Cần dẫn ra phần xung đột, các lựa chọn và quyết định cần có.

Một quyết định tốt có cả căn cứ nghiệp vụ và giải thích kỹ thuật đủ để người liên quan hiểu hậu quả. Không ép chủ quy trình phê duyệt chi tiết thuật toán mà họ không có trách nhiệm đánh giá; cũng không ép kỹ thuật chịu trách nhiệm một mức rủi ro kinh doanh mà họ không được giao quyền chấp nhận.

## 12. Hồ sơ quyết định thiết kế tối thiểu

Khi một lựa chọn ảnh hưởng nhiều yêu cầu hoặc có chi phí thay đổi lớn, ghi một hồ sơ ngắn thay vì chỉ giữ trong trao đổi miệng.

| Trường | Nội dung cần có |
|---|---|
| Mã, trạng thái, phiên bản | Đề xuất, đang đánh giá, đã quyết định hoặc bị thay thế |
| Vấn đề cần quyết định | Lựa chọn nào đang cần chốt và vì sao lúc này |
| Yêu cầu/quy tắc liên kết | Phần bắt buộc mà mọi phương án phải đáp ứng |
| Ràng buộc và giả định | Cái nào có hiệu lực, cái nào còn cần xác nhận |
| Các phương án thực sự xem xét | Cách làm, phạm vi và khác biệt quan trọng |
| Cơ sở đánh giá | Kết quả nghiệp vụ, chất lượng, chi phí, vận hành, khả năng thay đổi và dữ liệu cần có |
| Kết quả loại/giữ | Phương án nào vi phạm bắt buộc; phương án nào còn khả thi |
| Quyết định và lý do | Chọn gì trong phạm vi nào, do ai có quyền xác nhận |
| Đánh đổi và giới hạn | Hậu quả đã biết, điều chưa chứng minh và biện pháp theo dõi |
| Kế hoạch kiểm chứng | Bằng chứng nào cần trước hoặc sau khi thực hiện |
| Điều kiện xem xét lại | Giả định nào thay đổi hoặc kết quả nào khiến phải đánh giá lại |

### Ví dụ DD-01 — Bảo đảm trình tự kiểm soát phiếu

- **Trạng thái:** đề xuất thiết kế trong tình huống giả lập, chưa phải quyết định dự án thực.
- **Vấn đề:** phản hồi lỗi sớm cho người lập nhưng vẫn bảo đảm số tiền/chứng từ/cấp duyệt đúng thứ tự.
- **Phần bắt buộc:** ba bước nghiệp vụ tại mục 6; không tạo cấp trước khi phiếu đủ điều kiện.
- **Phương án loại:** chỉ kiểm tra trên giao diện và để phía xử lý tin mọi dữ liệu gửi đến; phương án này không đủ căn cứ bảo đảm quy tắc với các đường truy cập khác.
- **Phương án để đánh giá:** phản hồi sớm trên giao diện, đồng thời xử lý có thẩm quyền kiểm tra lại điều kiện trước khi chuyển trạng thái và chọn cấp; thống nhất thông điệp và phiên bản quy tắc để tránh khác nhau giữa hai nơi.
- **Lý do:** bảo vệ kết quả nghiệp vụ ở đường xử lý thực, đồng thời giúp người dùng nhận biết lỗi.
- **Điểm còn mở:** xác định thành phần có trách nhiệm thực thi; quyền truy cập; cách xử lý thay đổi chứng từ/số tiền trong lúc thao tác; độ trễ và bằng chứng lịch sử.
- **Kiểm chứng cần có:** ca không qua giao diện, dữ liệu biên, thiếu chứng từ, lỗi giữa các bước và đối soát tác động theo mã phiếu. Kế hoạch cụ thể cần chốt cùng kỹ thuật/kiểm thử.

Đây là mô tả một hướng phối hợp, chưa chỉ định cấu trúc dịch vụ, cơ sở dữ liệu hoặc số màn hình. Nếu sau đó nhóm chọn cơ chế cụ thể, bổ sung quyết định và bằng chứng tương ứng thay vì ngầm coi các điểm còn mở đã được giải quyết.

### Ví dụ DD-02 — Xử lý bản gửi lại cùng ý định hoàn

- **Trạng thái:** đang phân tích, dùng ca độc lập ở mục 9.
- **Yêu cầu liên kết:** RF-02 gửi lại không tạo thêm tác động hoàn; RF-01 và RF-02 vẫn là hai ý định riêng; trạng thái chưa biết phải được điều tra/đối soát.
- **Phương án không đủ:** khóa nút sau lần bấm đầu hoặc chỉ kiểm tra tổng hoàn không vượt 900.000 đồng.
- **Các điểm cần thiết kế:** mã ý định ổn định, quản lý trạng thái/nhận trùng, xử lý đồng thời, liên kết kết quả từ bên ngoài, gửi lại và đối soát khi chưa biết kết quả.
- **Phụ thuộc cần xác nhận:** khả năng nhận dạng yêu cầu gửi lại, truy vấn và thông báo của bên xử lý thanh toán; không giả định mọi API đều cung cấp cùng năng lực.
- **Kiểm chứng:** bản RF-02 gửi lại, gửi đồng thời, kết quả đến muộn, lỗi giữa gửi và ghi trạng thái; đối chiếu số tác động tài chính theo ý định.
- **Quyết định còn thiếu:** chưa được ghi là “đã chọn giải pháp” trước khi nhóm có phương án đáp ứng được các phụ thuộc và người có quyền xác nhận phạm vi.

Hồ sơ này giúp chỉ ra việc nào đã là yêu cầu, việc nào là lựa chọn và điều gì chưa đủ thông tin. Nó tránh dùng một tên cơ chế làm kết luận thay cho phân tích.

## 13. Truy vết hai chiều giữa yêu cầu và thiết kế

Truy vết không chỉ là gắn mã yêu cầu vào một màn hình. Nhóm cần thấy một yêu cầu được đáp ứng bởi những thành phần nào và một lựa chọn thiết kế đang phục vụ điều gì.

| Mã minh họa | Phần bắt buộc | Thiết kế/thành phần liên quan | Bằng chứng cần có | Điều không nên suy ra |
|---|---|---|---|---|
| RQ-IN | Số tiền nguyên dương trước bước tiếp theo | Kiểm tra nhập và đường xử lý có thẩm quyền | Ca 0, âm, thập phân, hợp lệ; kiểm tra đường gọi trực tiếp và tác động | Có thông báo lỗi trên màn hình nghĩa là mọi đường đều được bảo vệ |
| RQ-DOC | Bổ sung trước chọn cấp | Luồng trạng thái và điều kiện chuyển bước | Lịch sử cho thấy chưa tạo cấp/phân công khi thiếu chứng từ | Trạng thái cuối “trả bổ sung” đủ chứng minh đúng trình tự |
| RQ-TIER | Dưới/từ 20.000.000 đồng | Thành phần thực thi bảng quy tắc hoặc cơ chế được chọn | Ca dưới biên, đúng biên, trên biên và phiên bản quy tắc | Chỉ một ca trên 20 triệu đạt nghĩa là đúng tại biên |
| RQ-WAIT | Giữ mốc phân công đầu để tính chờ | Lịch sử/sự kiện và công cụ tính | Sửa phân công không xóa mốc; báo đúng pending và thiếu dữ liệu | Cột “ngày cập nhật” có thể thay mọi mốc nghiệp vụ |
| RQ-REFUND | Cùng ý định gửi lại không tạo thêm hoàn | Cơ chế nhận dạng/trạng thái và phối hợp bên ngoài | Số tác động cuối, các lần gửi và liên kết ý định | Có một dòng nội bộ nghĩa là bên ngoài chắc chắn chỉ hoàn một lần |

Các dòng thuộc quy trình phiếu và hoàn tiền là những nhánh riêng, không phải một quy trình ghép. Bảng được dùng để minh họa cùng một cách truy vết.

### 13.1. Phát hiện phần thiết kế không có căn cứ

Nếu một thành phần không liên kết được với nhu cầu, yêu cầu hoặc ràng buộc nào, hỏi vì sao nó tồn tại. Nó có thể là phần hỗ trợ vận hành hợp lệ chưa được ghi nhận, một lựa chọn nền tảng hoặc một phần thêm không cần thiết. Không tự xóa chỉ vì thiếu mã; làm rõ căn cứ rồi cập nhật hoặc loại bỏ có quyết định.

Ngược lại, một yêu cầu không có thiết kế và kế hoạch kiểm chứng liên kết là dấu hiệu chưa được giải quyết. Không gắn một màn hình bất kỳ vào hàng truy vết chỉ để làm bảng đầy đủ.

### 13.2. Khi thiết kế tạo ra yêu cầu dẫn xuất

Một quyết định tách xử lý thành nhiều thành phần có thể làm xuất hiện nhu cầu về trao đổi trạng thái, quyền truy cập, thời gian chờ, giám sát và phục hồi. Những điều này có thể trở thành yêu cầu dẫn xuất ở cấp thành phần hoặc tích hợp.

Cần ghi nguồn dẫn xuất là quyết định nào, lý do cần có, người xác nhận và ảnh hưởng. Nếu thay quyết định kiến trúc, kiểm tra yêu cầu dẫn xuất nào vẫn cần vì nghiệp vụ, yêu cầu nào cần sửa và yêu cầu nào chỉ tồn tại để hỗ trợ thiết kế cũ. Không xóa mù quáng toàn bộ hoặc giữ tất cả như nghĩa vụ kinh doanh vĩnh viễn.

## 14. Phối hợp khi yêu cầu và thiết kế xung đột

Có thể dùng trình tự làm việc sau:

1. **Nêu xung đột bằng dữ kiện.** Chỉ rõ câu yêu cầu, phiên bản thiết kế và trường hợp không tương thích. Ví dụ: thiếu chứng từ nhưng có bản ghi chọn cấp trước khi trả bổ sung.
2. **Xác nhận nguồn bắt buộc.** Đây là quy tắc đã có hiệu lực, giả định hay sở thích? Ai có quyền làm rõ hoặc thay đổi?
3. **Tìm lựa chọn trong giới hạn hiện tại.** Điều chỉnh cách thực hiện để đáp ứng phần bắt buộc trước khi kết luận phải đổi nghiệp vụ.
4. **Đánh giá ảnh hưởng.** Xem chức năng, chất lượng, dữ liệu, trách nhiệm vận hành, chi phí và kế hoạch kiểm chứng.
5. **Trình đúng quyết định.** Nếu cần đổi phạm vi hoặc ràng buộc, ghi phương án, căn cứ và người có quyền. Một đội không tự chấp thuận thay bên chịu hậu quả.
6. **Cập nhật các tài liệu liên quan.** Đồng bộ quy trình, quy tắc, nguyên mẫu, hợp đồng giao tiếp, tiêu chí và hồ sơ quyết định; giữ lịch sử phiên bản.
7. **Kiểm chứng điều đã chốt.** Thực hiện đúng kế hoạch, nêu kết quả và giới hạn; không coi việc đã họp xong là bằng chứng giải pháp đáp ứng.

### Một cách trao đổi cụ thể

Thay vì nói “đây là yêu cầu, cứ làm theo”, BA có thể nói:

> Quy tắc hiện tại yêu cầu trả bổ sung trước chọn cấp. Trong phương án này, cấp đã được tạo trước bước kiểm tra chứng từ. Chúng ta cần một cách giữ đúng trình tự; nhóm kỹ thuật có thể nêu các lựa chọn và tác động để cùng quyết định không gian thiết kế còn lại.

Thay vì nói “kỹ thuật quyết rồi nên phải đổi nghiệp vụ”, người thiết kế có thể nêu:

> Phương án đang xét gặp giới hạn này trong điều kiện đã mô tả. Có thể sửa cơ chế theo hướng A hoặc B; nếu muốn thay quy tắc thì cần một quyết định nghiệp vụ riêng. Chưa có căn cứ coi quy tắc đã đổi.

Các câu này làm rõ việc cần giải quyết mà không quy kết động cơ hay kéo một bên ra khỏi thảo luận. Nếu dữ kiện thiếu, ghi điểm mở và người cung cấp thông tin; không dùng một giải pháp chắc giọng để che điều chưa biết.

## 15. Tổ chức một phiên phối hợp thiết kế có kết quả

### 15.1. Trước phiên làm việc

BA chuẩn bị mục tiêu quyết định, phiên bản yêu cầu, điểm còn mở, nguyên mẫu hoặc mô hình cần xem, các ràng buộc đã được xác nhận và giả định đang chờ kiểm tra. Người tham gia cần biết phiên này để khám phá, so sánh hay chốt phương án; ba mục đích này cần đầu ra khác nhau.

Không gửi một bản mẫu rồi yêu cầu “mọi người duyệt” mà chưa nói phần nào có tính ràng buộc. Với một luồng hoàn tiền, có thể chỉ cần xác nhận trạng thái và trách nhiệm xử lý khi chưa biết kết quả, trong khi cơ chế lưu và đồng bộ vẫn do nhóm kỹ thuật tiếp tục phân tích.

### 15.2. Trong phiên làm việc

Đi theo một vài kịch bản có ý nghĩa: đầu vào hợp lệ, biên, thiếu dữ liệu, lỗi hoặc kết quả không rõ. Với mỗi kịch bản, hỏi:

- Kết quả nghiệp vụ bắt buộc là gì và căn cứ ở đâu?
- Phương án tạo ra kết quả và tác động nào ở từng bước?
- Giả định nào đang giúp phương án có vẻ đúng?
- Ai chịu trách nhiệm khi không có kết quả như mong muốn?
- Bằng chứng nào sẽ chứng minh yêu cầu được đáp ứng?

Những câu hỏi này giúp phát hiện điểm thiếu mà một sơ đồ chỉ có luồng thành công dễ bỏ qua. Không cần chốt mọi chi tiết trong cùng một cuộc họp; cần biết phần nào đã được quyết định và phần nào chưa.

### 15.3. Sau phiên làm việc

Ghi kết luận theo đối tượng: yêu cầu nào được làm rõ, phương án nào bị loại, quyết định nào được xác nhận, giả định nào cần kiểm tra và công việc nào có người chịu trách nhiệm. Nêu ngày giờ và phiên bản, cùng điều kiện xem xét lại.

Nếu chỉ có đồng thuận về một hướng để nghiên cứu tiếp, ghi đúng trạng thái đó. Không ghi “đã chọn giải pháp” khi chưa có phân tích phụ thuộc cần thiết hoặc người có thẩm quyền chưa xác nhận. Việc gửi biên bản, một người tham gia họp hoặc không phản hồi chưa tự chứng minh mọi bên đã chấp thuận toàn bộ nội dung.

## 16. Bài tập thực hành

Phần này chỉ nêu đề bài; phần tự đối chiếu ở mục 17. Các bài B và D dùng quy trình phiếu; bài C dùng ca hoàn tiền độc lập. Không cộng số liệu hoặc ghép chúng thành một luồng nghiệp vụ.

### A. Phân loại có căn cứ

Với từng phát biểu, hãy xác định thành phần yêu cầu/quy tắc, ràng buộc, giả định hoặc phương án thiết kế. Nếu thiếu thông tin, ghi câu hỏi cần làm rõ thay vì đoán một trạng thái đã được phê duyệt.

| Mã | Phát biểu và ngữ cảnh |
|---|---|
| A1 | “Phiếu đủ điều kiện đúng 20.000.000 đồng chọn giám đốc”, theo dữ kiện bắt buộc của tình huống |
| A2 | “Danh sách phải tô đỏ phiếu chờ lâu”, do một người dùng vừa đề xuất trong phiên khám phá; chưa có tác vụ hoặc ngưỡng đã xác nhận |
| A3 | “Dùng nền tảng định danh chung”, có quyết định nền tảng đã được người có thẩm quyền xác nhận và áp dụng đúng phạm vi ứng dụng đang thiết kế |
| A4 | “Dùng nền tảng định danh chung”, chỉ là đề xuất của một thành viên vì đã từng dùng; chưa có quyết định hoặc đánh giá cho phạm vi này |
| A5 | “Gửi email mỗi 15 phút sẽ giảm chờ”, chưa có quan sát hành vi hoặc thử nghiệm |
| A6 | “Lưu lịch sử phân công ban đầu để không mất thông tin tính sai cấp và chờ”, đã được chủ quy trình xác nhận như một nghĩa vụ thông tin |
| A7 | “Lưu lịch sử bằng cấu trúc bảng T1, T2”, kỹ thuật đang so sánh các cách làm |
| A8 | “Cùng ý định RF-02 gửi lại không tạo thêm hoàn tiền”, theo mục tiêu cần bảo vệ trong ca giả lập |
| A9 | “Khóa nút hoàn tiền là đủ chống mọi bản gửi trùng”, mới được nêu, chưa có phân tích các đường gửi khác |
| A10 | “Màn hình nhanh”, chưa có điều kiện, chỉ số hoặc ngưỡng |

Chọn A2 và A5, viết lại thành: nhu cầu cần làm rõ; giả định cần kiểm tra; phương án để đánh giá; người cần tham gia xác nhận. Không tự thêm một kết quả thử nghiệm đã thành công.

### B. Đánh giá hai phương án phiếu

Cả hai phương án đều phải đáp ứng ba bước bắt buộc ở mục 6.

**Phương án P1:** kiểm tra số tiền; nếu hợp lệ thì chọn cấp từ số tiền và tạo một bản ghi phân công; sau đó kiểm tra chứng từ. Nếu thiếu, hiển thị “trả bổ sung” và ẩn cấp đã chọn trên giao diện. Lịch sử vẫn có bản ghi phân công đã tạo.

**Phương án P2:** kiểm tra số tiền; với số tiền hợp lệ, kiểm tra chứng từ trước; nếu thiếu thì trả bổ sung mà chưa chọn/tạo cấp. Với phiếu đủ điều kiện mới chọn đúng cấp theo ngưỡng. Phương án chưa mô tả quyền cá nhân, thay đổi đồng thời, lỗi giữa các bước hoặc dữ liệu lịch sử.

Hãy:

1. Chỉ ra phương án nào vi phạm điều bắt buộc và bằng chứng trong mô tả.
2. Xác định có thể chọn P2 là “giải pháp đã được phê duyệt toàn bộ” ngay không; nêu phần cần làm rõ/kiểm chứng.
3. Viết một dòng yêu cầu độc lập với số màn hình.
4. Đề xuất các nhóm ca để kiểm tra số tiền, chứng từ và ngưỡng. Nếu dùng tích kết hợp của các giá trị 0; -10; 1,5; 1; 19.999.999; 20.000.000; 20.000.001 với chứng từ đủ/thiếu, hãy tính số ca và phân loại kết quả kỳ vọng. Đây là thiết kế tập ca, chưa phải kết quả đã chạy.

### C. Phân tích hoàn tiền gửi trùng

Dùng ca đơn hàng 900.000 đồng, RF-01 hoàn 300.000 đồng, RF-02 hoàn 200.000 đồng và một bản gửi trùng cùng RF-02. Áp dụng các giả định ở mục 9: hai ý định hợp lệ đều hoàn thành đúng một lần, không có khoản điều chỉnh khác.

Nhóm đề xuất ba phương án:

- H1: khóa nút sau lần bấm đầu, không có quy tắc nhận dạng bản gửi lại ở các đường khác.
- H2: mỗi lần nhận được lệnh đều tạo giao dịch mới, miễn tổng hoàn sau đó không vượt 900.000 đồng.
- H3: thiết kế nhận dạng ý định ổn định, quản lý trạng thái và phối hợp với bên xử lý thanh toán; hiện chưa xác nhận năng lực nhận dạng/truy vấn của bên ngoài hoặc cách xử lý timeout và đồng thời.

Hãy trả lời:

1. Tổng hoàn và giá trị còn lại đúng là bao nhiêu? Nếu bản trùng bị tính thêm thì các giá trị bị ghi thành bao nhiêu?
2. Vì sao H1 và H2 không đủ bảo vệ yêu cầu? H3 đã đủ để tuyên bố đạt chưa?
3. Viết hai yêu cầu kết quả nghiệp vụ và ba câu hỏi cần làm rõ trước khi chốt thiết kế.
4. Khi cùng một số tiền 200.000 đồng xuất hiện hai lần, có thể tự coi lần sau là trùng không? Cần những thông tin nào?
5. Nếu máy khách timeout, có được tự tạo mã ý định mới để gửi lại và coi lần cũ chưa xảy ra không? Nêu việc cần làm rõ mà không tự giả định một API cụ thể hỗ trợ mọi khả năng.

### D. Phát hiện báo cáo đã đổi nghĩa yêu cầu

Yêu cầu đo chờ giữ mốc phân công ban đầu và ghi sai cấp theo lần phân công đầu. Nhóm thiết kế báo cáo đề xuất:

- Chỉ lưu người duyệt hiện tại và một cột “thời điểm cập nhật”.
- Khi sửa cấp, ghi đè thời điểm cũ bằng thời điểm sửa.
- Dùng thời điểm hoàn tất làm “bắt đầu xử lý” vì trường này sẵn có.
- Phiếu chưa hoàn tất không hiển thị trong báo cáo chờ; phiếu thiếu mốc được ghi bằng không.

Hãy chỉ ra những thông tin bị mất, chỉ số bị thay đổi và cách ghi vấn đề để nhóm xử lý. Nêu phần thuộc yêu cầu cần bảo vệ và phần thiết kế vẫn còn có thể lựa chọn. Không tự tính một mức cải thiện hoặc nguyên nhân từ mô tả này.

## 17. Gợi ý tự đối chiếu

### A. Phân loại dựa vào nguồn và phạm vi

| Mã | Gợi ý phân tích |
|---|---|
| A1 | Quy tắc nghiệp vụ bắt buộc, dẫn đến hành vi hệ thống và ca đúng ngưỡng |
| A2 | Đề xuất giao diện chứa một nhu cầu chưa được làm rõ; cần biết người dùng cần nhận biết/tác động gì với phiếu chờ lâu, không khóa màu đỏ ngay |
| A3 | Ràng buộc có hiệu lực đối với phạm vi ứng dụng theo ngữ cảnh đã cho; nguồn gốc của nó có thể là một quyết định thiết kế ở cấp khác |
| A4 | Phương án/ưu tiên đang đề xuất, chưa trở thành ràng buộc chỉ vì cách viết giống A3 |
| A5 | Phương án thông báo kèm giả thuyết về tác động; chưa có bằng chứng để kết luận giảm chờ |
| A6 | Nghĩa vụ thông tin đã xác nhận; cần làm rõ trường/sự kiện và cách kiểm chứng đầy đủ, không tùy ý ghi đè |
| A7 | Lựa chọn cấu trúc dữ liệu đang so sánh; phải chứng minh đáp ứng A6 và các yêu cầu liên quan |
| A8 | Kết quả nghiệp vụ cần bảo vệ trong ca giả lập; cần đặc tả phạm vi nhận dạng và trạng thái |
| A9 | Một biện pháp thiết kế và một tuyên bố chưa có căn cứ về mức bảo vệ; cần đánh giá gửi lại, đồng thời và đường gọi khác |
| A10 | Mong muốn chất lượng chưa đủ để kiểm chứng; cần xác định hành trình, tải, dữ liệu, chỉ số, ngưỡng và người xác nhận |

Với A2, có thể ghi nhu cầu đề xuất: người duyệt nhận ra các phiếu thuộc trách nhiệm đang chờ đến mức cần chú ý. Các điểm còn mở gồm nghĩa của “chờ lâu”, hành động cần thực hiện, nhóm người dùng, quyền xem và tác vụ cần hoàn thành. Màu đỏ là một phương án; có thể so sánh thêm nhãn, sắp xếp, bộ lọc hoặc tổ hợp phù hợp, kể cả khả năng tiếp cận. Chủ quy trình, người duyệt đại diện, thiết kế trải nghiệm và kiểm thử cùng làm rõ; người có thẩm quyền xác nhận nhu cầu/ngưỡng trong phạm vi dự án.

Với A5, cần làm rõ ai thiếu thông tin, thiếu vào lúc nào và vì sao không nhận biết được phiếu. Giả định cần kiểm tra là thông báo theo chu kỳ sẽ giúp người đó bắt đầu xử lý sớm hơn mà không gây quá tải. Email mỗi 15 phút là một phương án để đánh giá cùng các lựa chọn phù hợp khác. Chưa có dữ liệu thì không ghi “đã giảm chờ”; nếu thử, phải chốt cách đo và điều kiện để hiểu giới hạn kết quả.

### B. Điều bắt buộc và lựa chọn còn lại

P1 vi phạm vì đã chọn cấp và tạo phân công trước khi kiểm tra đủ chứng từ. Việc ẩn cấp và trả bổ sung ở trạng thái cuối không xóa tác động cũng không thay đổi yêu cầu trình tự.

P2 phù hợp với trình tự mô tả, nhưng chưa đủ căn cứ chấp thuận toàn bộ giải pháp. Cần làm rõ và kiểm chứng quyền, trạng thái/tác động khi có thay đổi hoặc lỗi, lịch sử, dữ liệu đo và yêu cầu chất lượng liên quan. Kết luận phù hợp là có thể tiếp tục đánh giá P2 trong không gian lựa chọn, không tự ghi đã được người có quyền phê duyệt.

Một dòng yêu cầu:

> Với phiếu có số tiền nguyên dương nhưng thiếu chứng từ, hệ thống trả về bước bổ sung và không chọn hoặc tạo cấp/phân công trước khi phiếu đủ điều kiện.

Dòng này cần liên kết với định nghĩa chứng từ, trạng thái và tiêu chí liên quan trong hồ sơ đầy đủ; nó không bắt buộc một hay hai trang màn hình.

Bảy giá trị tiền kết hợp hai trạng thái chứng từ tạo **14 ca**:

- Ba giá trị không hợp lệ 0, -10 và 1,5 × hai trạng thái chứng từ = **sáu ca** dừng ở kiểm tra số tiền, không đi tiếp chọn cấp.
- Bốn giá trị nguyên dương × chứng từ thiếu = **bốn ca** trả bổ sung trước chọn cấp.
- Bốn giá trị nguyên dương × chứng từ đủ = **bốn ca** chọn cấp: 1 và 19.999.999 chọn trưởng bộ phận; 20.000.000 và 20.000.001 chọn giám đốc.

Tổng 6 + 4 + 4 = 14. Tập này bao phủ các điểm đã nêu nhưng không thay thế mọi thử nghiệm về định dạng, quyền, đồng thời, sự cố hoặc dữ liệu khác thuộc phạm vi. Chưa thực hiện thì chỉ ghi đây là tập ca dự kiến.

### C. Giữ đúng ý định và tác động tài chính

Tổng đúng **500.000 đồng** và giá trị còn lại **400.000 đồng**. Nếu ghi thêm bản trùng RF-02, tổng bị ghi **700.000 đồng**, còn lại **200.000 đồng**. Kiểm soát không vượt 900.000 đồng vẫn cho qua sai lệch này, nên H2 không đủ.

H1 chỉ kiểm soát một tương tác giao diện, chưa bảo vệ đường gửi lại hoặc đồng thời ở nơi khác. H3 nêu đúng các nhóm vấn đề cần giải quyết nhưng chưa là phương án hoàn chỉnh được chứng minh đáp ứng; các phụ thuộc, cơ chế, lỗi và bằng chứng còn thiếu.

Hai yêu cầu kết quả minh họa:

1. Trong phạm vi đã định nghĩa, các lần nhận lại cùng một ý định hoàn hợp lệ phải liên kết về một kết quả, không tạo thêm tác động hoàn tiền cho ý định đó.
2. Các ý định hợp lệ RF-01 và RF-02 được giữ riêng, có thể truy vết từ ý định qua các lần gửi đến kết quả cuối; bản gửi trùng RF-02 không được ghi thành ý định thứ ba.

Các câu này cần được hoàn thiện về phạm vi, nhận dạng, quyền, thời hạn và tiêu chí; không tự là một hợp đồng API đã được các bên chấp thuận.

Câu hỏi quan trọng gồm: ai tạo và giữ mã ổn định; cùng mã khác nội dung xử lý ra sao; bên ngoài hỗ trợ nhận dạng/truy vấn/đối soát gì; cách xử lý đồng thời, timeout và bản gửi lại muộn; ai chịu trách nhiệm điều tra khi hai bên khác trạng thái.

Hai lần cùng 200.000 đồng chưa đủ chứng minh trùng. Cần định danh ý định, liên kết yêu cầu gốc, nội dung, người/tác nhân và ngữ cảnh đã được thống nhất; có thể có hai ý định riêng cùng số tiền nếu nghiệp vụ cho phép. Trong dữ kiện RF-02 của bài, đã biết lần sau là bản gửi trùng cùng ý định nên không cộng thêm tác động.

Timeout không chứng minh chưa hoàn. Tự đổi sang mã ý định mới có thể khiến cơ chế nhận trùng không nhận ra cùng công việc. Cần làm rõ tra cứu/trạng thái/đối soát và quy tắc gửi lại theo năng lực giao tiếp thực; giữ dấu vết của ý định gốc và các lần gửi. Không tự tuyên bố một kỹ thuật cụ thể đã giải quyết toàn bộ khi chưa có thiết kế và kiểm chứng.

### D. Không đổi công thức để hợp dữ liệu sẵn có

Thiết kế đề xuất làm mất phân công và thời điểm ban đầu, khiến lỗi đã sửa không còn nhìn thấy và thời gian chờ có thể bị tính từ mốc muộn hơn. Thời điểm hoàn tất không phải bắt đầu xem xét; dùng nó sẽ đo một đại lượng khác. Loại phiếu chưa hoàn tất che khuất nhóm còn chờ; gán thiếu mốc bằng không tạo dữ liệu giả.

BA có thể ghi phát hiện:

> Phương án báo cáo BR-01 chưa cung cấp bằng chứng cần để tính các chỉ số đã xác nhận: không giữ phân công đầu, không có mốc bắt đầu xem xét và không báo đúng nhóm chưa bắt đầu/thiếu dữ liệu. Cần điều chỉnh thiết kế thu thập, lưu và tổng hợp để giữ ý nghĩa tại mục 7; nếu đề nghị thay chỉ số thì phải nêu rõ thay đổi, ảnh hưởng và lấy quyết định có thẩm quyền.

Phần cần bảo vệ là định nghĩa sự kiện/mốc, phân công ban đầu, mã phiếu duy nhất, nhóm đủ điều kiện, cách báo pending và thiếu dữ liệu. Cách tổ chức bảng, ghi sự kiện, trích xuất, công cụ báo cáo và bố cục trình bày vẫn có thể lựa chọn nếu đáp ứng yêu cầu, chất lượng và ràng buộc liên quan.

Chưa có dữ liệu quan sát đầy đủ thì không kết luận thiết kế này đã làm tăng/giảm chờ một số phần trăm hoặc chỉ ra nguyên nhân sự cố cụ thể. Mô tả đủ để phát hiện không tương thích với yêu cầu thông tin, không đủ để tạo số đo thực tế.

## 18. Mẫu làm rõ ranh giới cho một vấn đề thiết kế

Mẫu dưới đây dùng trong thảo luận hoặc hồ sơ quyết định. Nếu một mục chưa được xác nhận, ghi rõ trạng thái và người cần làm rõ; không điền một lựa chọn tạm như thể đã có hiệu lực.

| Mục | Nội dung cần ghi |
|---|---|
| Vấn đề/tác vụ | Ai cần làm gì, khó khăn hoặc hậu quả nào đang được giải quyết? |
| Kết quả cần bảo vệ | Điều bắt buộc phải đạt hoặc tác động phải tránh là gì? |
| Nguồn và thẩm quyền | Ai/cái gì xác nhận điều bắt buộc, phiên bản và phạm vi áp dụng? |
| Yêu cầu/quy tắc | Điều kiện, kết quả, thứ tự và trường hợp biên đủ để kiểm chứng |
| Ràng buộc | Giới hạn đã có hiệu lực, căn cứ và người có quyền xem xét thay đổi |
| Giả định | Điều chưa xác nhận, ảnh hưởng nếu sai và cách kiểm tra |
| Không gian lựa chọn | Phần cách làm nào còn mở? |
| Phương án | Các lựa chọn cụ thể, ưu/nhược và phụ thuộc có căn cứ |
| Xung đột | Phần nào không đáp ứng điều bắt buộc hoặc mâu thuẫn với quyết định khác? |
| Quyết định | Chọn/loại/tiếp tục nghiên cứu gì, do ai, trong phạm vi nào? |
| Truy vết và bằng chứng | Liên kết từ nhu cầu đến thiết kế, tiêu chí, kết quả và phiên bản |
| Xem xét lại | Thay đổi hoặc kết quả nào khiến phải đánh giá lại lựa chọn? |

Trước khi chốt một phương án, người tham gia cần hiểu phần bắt buộc và phần còn được lựa chọn. Sau khi chốt, họ cần biết quyết định dựa trên căn cứ nào và sẽ được chứng minh bằng gì. Khi giữ được mối liên hệ đó, BA và nhóm thiết kế có thể cùng tìm cách thực hiện phù hợp, phát hiện yêu cầu còn thiếu và thay đổi giải pháp mà vẫn bảo vệ đúng kết quả nghiệp vụ.
