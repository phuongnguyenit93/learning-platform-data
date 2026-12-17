# Quyền lợi tai nạn theo tỷ lệ thương tật và bảng tỷ lệ áp dụng

> Một kết luận y khoa có tỷ lệ tổn thương không tự động trở thành tỷ lệ chi trả bảo hiểm. Muốn tính đúng quyền lợi, phải xác định đúng sự kiện, phiên bản hợp đồng, dòng trong bảng quyền lợi, quan hệ giữa các thương tật và phần hạn mức còn sử dụng được.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt tỷ lệ đánh giá y khoa, tỷ lệ chi trả theo hợp đồng và số tiền thực tế được duyệt.
2. Xác định đúng bảng tỷ lệ, số tiền bảo hiểm và các điều kiện áp dụng cho một sự kiện tai nạn.
3. Mô tả cách xử lý nhiều thương tật có quan hệ bao hàm, độc lập hoặc thuộc một dòng kết hợp.
4. Tách yêu cầu mới, hồ sơ bổ sung và yêu cầu trùng để tránh chi trả lặp.
5. Tính quyền lợi tăng thêm khi đánh giá thay đổi mà không cộng lại toàn bộ quyền lợi cũ.
6. Theo dõi hạn mức dùng chung khi nhiều hồ sơ đang được giải quyết đồng thời.
7. Đặc tả dữ liệu, quyết định và tình huống kiểm thử có thể truy nguyên đến điều khoản.

## 1. Bối cảnh và phạm vi bài học

Bài học thuộc phân tích nghiệp vụ bảo hiểm nhân thọ và tai nạn. Trọng tâm là quyền lợi chi trả theo bảng tỷ lệ, không phải hướng dẫn giám định thương tật hay phương pháp xác định trách nhiệm tai nạn. Kiến thức BA cơ bản được coi là đã có; các bảng và luồng dưới đây chỉ phục vụ bài toán nghiệp vụ bảo hiểm.

Trong bài, “hồ sơ” là đơn vị tiếp nhận và xử lý yêu cầu; “sự kiện” là tai nạn đã được định danh; “quyền lợi” là cam kết bảo hiểm đang xét. Ba đơn vị này không đồng nhất. Một tai nạn có thể có nhiều lần bổ sung hồ sơ và phát sinh nhiều quyền lợi; một chứng từ có thể liên quan nhiều quyền lợi nhưng không vì thế được tính tiền nhiều lần cho cùng một nghĩa vụ.

Các ca có mã bắt đầu bằng **MINH-HỌA** và toàn bộ số liệu đi kèm là dữ liệu tự xây dựng. Chúng không mô phỏng bảng tỷ lệ của bất kỳ doanh nghiệp nào, không dùng để tự xác định mức bồi thường thực tế.

## 2. Đọc đúng ý nghĩa của “tỷ lệ thương tật”

### 2.1. Ba lớp không được đánh đồng

| Lớp thông tin | Trả lời câu hỏi | Ví dụ cách ghi | Ai chịu trách nhiệm làm rõ |
|---|---|---|---|
| Kết luận chuyên môn y khoa | Tình trạng, vị trí, mức độ, tính ổn định hoặc vĩnh viễn của thương tật là gì? | Kết luận, ngày đánh giá, bên cơ thể, tài liệu chứng minh | Bộ phận y khoa/giám định theo thẩm quyền |
| Phân loại theo hợp đồng | Tình trạng đó có đáp ứng định nghĩa của dòng quyền lợi nào không? | Mã bảng, phiên bản, mã dòng, điều kiện đạt/chưa đạt | Người xét duyệt có thẩm quyền, phối hợp y khoa |
| Kết quả tài chính | Được chấp thuận bao nhiêu sau các quy tắc kết hợp và hạn mức? | Tổng quyền lợi được duyệt, phần tăng thêm, phần chưa thanh toán | Bộ phận giải quyết quyền lợi và thanh toán |

Một giấy giám định ghi tỷ lệ 28% không có nghĩa hệ thống được lấy ngay 28% nhân số tiền bảo hiểm. Hợp đồng có thể sử dụng bảng quyền lợi riêng theo tình trạng cụ thể, thay vì dùng trực tiếp tỷ lệ trong giấy giám định. Ngược lại, nếu hợp đồng quy định sử dụng một kết luận hay bảng đánh giá cụ thể thì phải thể hiện đúng cơ chế đó, không tự thay bằng bảng nội bộ khác.

BA phải làm rõ sự chuyển đổi giữa ba lớp trên, nhưng không tự đưa ra kết luận y khoa. Khi bằng chứng chưa đủ để ánh xạ một thương tật vào dòng quyền lợi, kết quả thích hợp là “chờ làm rõ chuyên môn”, không phải một tỷ lệ do hệ thống nội suy.

### 2.2. Phân biệt quyền lợi theo bảng với hoàn trả chi phí

Quyền lợi theo bảng thường bắt đầu từ một cơ sở tính như số tiền bảo hiểm rồi áp dụng tỷ lệ và điều kiện của sản phẩm. Quyền lợi hoàn trả chi phí lại bắt đầu từ chi phí hợp lệ trong phạm vi bảo hiểm. Đây là hai hướng tính khác nhau cần xác nhận theo hợp đồng.

Ví dụ thuần túy minh họa: một quyền lợi theo bảng được xác định là 60 triệu đồng không tự giảm xuống 15 triệu đồng chỉ vì hóa đơn viện phí là 15 triệu đồng. Cũng không được kết luận chắc chắn rằng khách hàng nhận cả hai khoản chỉ vì có hai tên quyền lợi. Cần kiểm tra điều khoản tương tác, giới hạn, cơ chế chi trả và hồ sơ của từng quyền lợi.

Các khái niệm sau phải được lưu riêng:

- **Số tiền bảo hiểm làm cơ sở:** số tiền dùng để nhân tỷ lệ; chưa chắc bằng hạn mức chi trả còn lại.
- **Tỷ lệ của dòng bảng:** tỷ lệ gắn với một tình trạng đã thỏa định nghĩa.
- **Trần theo dòng:** giới hạn riêng cho một loại thương tật, nếu có.
- **Trần theo sự kiện:** mức tối đa cho các quyền lợi thuộc cùng một tai nạn.
- **Trần theo kỳ:** giới hạn theo năm hợp đồng, kỳ bảo hiểm hoặc khoảng thời gian được điều khoản xác định.
- **Trần trong toàn bộ thời hạn:** không được tự đặt lại khi bước sang năm mới.
- **Khoản khấu trừ:** chỉ áp dụng nếu quyền lợi và điều khoản thực sự có quy định; không tự dùng khấu trừ của quyền lợi viện phí cho quyền lợi theo bảng.
- **Khấu trừ quyền lợi đã chi trả:** quan hệ riêng giữa các quyền lợi hoặc các lần giải quyết, khác với mức miễn thường/khấu trừ thông thường.

### 2.3. Vì sao không có một bảng tỷ lệ dùng chung cho mọi sản phẩm?

Bảng quyền lợi là một phần của cấu hình hợp đồng cụ thể. Hai sản phẩm cùng có tên “tai nạn” vẫn có thể khác về định nghĩa, tỷ lệ, cơ sở tính, thời điểm lấy số tiền bảo hiểm, cách cộng nhiều thương tật, người nhận và cách dùng hạn mức.

Một minh chứng hẹp: Điều 8.2 của **Phú–Tâm An, bản V5_072020** quy định tổng quyền lợi thương tật vĩnh viễn do cùng tai nạn và giới hạn của quyền lợi này trong toàn bộ thời hạn hợp đồng. Điều 8.4, 8.5 dùng các bảng quyền lợi khác cho gãy xương và phỏng. Đây là ví dụ về cấu trúc của đúng tài liệu đó, không phải quy tắc chung cho mọi bảo hiểm tai nạn. [Điều khoản chính thức Prudential, Điều 8.2–8.5](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/tai-lieu-bieu-mau/phu-tam-an-dieu-kien-dieu-khoan.pdf#page=10).

Khi khảo sát một sản phẩm thật, phải tìm bộ điều khoản đã cấp cho hợp đồng đang xét. Không dùng bảng mới nhất trên trang bán hàng để thay thế tự động cho hợp đồng cũ.

## 3. Người được bảo hiểm không đồng nghĩa với người nhận tiền

| Vai trò | Liên hệ với bài toán | Kiểm tra bắt buộc |
|---|---|---|
| Bên mua bảo hiểm | Giao kết và thực hiện nghĩa vụ theo hợp đồng | Định danh, tư cách, thay đổi đã có hiệu lực |
| Người được bảo hiểm | Người có sức khỏe/thân thể chịu sự kiện tai nạn | Có đúng người trong quyền lợi đang xét không? |
| Người thụ hưởng | Người được chỉ định hưởng quyền lợi theo thỏa thuận áp dụng | Quyền lợi nào được hưởng, chỉ định nào có hiệu lực? |
| Người nộp hồ sơ | Gửi yêu cầu và bổ sung tài liệu | Có quyền yêu cầu hoặc đại diện hợp lệ không? |
| Người nhận quyền lợi | Chủ thể thực tế có quyền nhận khoản đang giải quyết | Căn cứ chi trả của chính quyền lợi này là gì? |
| Người nhận thay/đại diện | Thực hiện thủ tục hoặc nhận theo quyền đại diện | Phạm vi, hiệu lực và chứng cứ đại diện |

Không suy ra người nhận tiền từ tài khoản đã dùng đóng phí, số điện thoại nộp hồ sơ hay chỉ định thụ hưởng của một quyền lợi khác.

Để đối chiếu từ ngữ, khoản 24–26 Điều 4 Luật Kinh doanh bảo hiểm số 08/2022/QH15, bản ban hành năm 2022, phân biệt ba chủ thể: bên mua, người được bảo hiểm và người thụ hưởng. Luật không thay cho bảng quyền lợi riêng của sản phẩm. Khi xử lý hồ sơ thực tế, phải kiểm tra văn bản sửa đổi và quy định có hiệu lực tương ứng, không mặc định bản gốc năm 2022 là bản hợp nhất hiện hành. [Toàn văn bản ban hành trên Cổng Thông tin điện tử Chính phủ](https://xaydungchinhsach.chinhphu.vn/toan-van-luat-kinh-doanh-bao-hiem-119240130070753445.htm).

Tính khác biệt thể hiện ngay trong một bộ điều khoản cụ thể: bản sản phẩm bổ trợ tai nạn gia hạn hằng năm của **Manulife, tài liệu được phê chuẩn năm 2017**, tách người nhận quyền lợi thương tật và quyền lợi tử vong tại Điều 2.9. Điều 2.7 còn quy định thời điểm lấy số tiền bảo hiểm và tuổi làm căn cứ tính. Khi thiết kế, phải đọc nguyên văn điều khoản đang áp dụng thay vì mặc định người bị tai nạn luôn là người nhận tiền. [Điều khoản chính thức Manulife, Điều 2.7–2.9](https://www.manulife.com.vn/content/dam/insurance/vn/documents/ridders/bh-tu-vong-va-thuong-tat-do-tai-nan-gia-han-hang-nam.pdf#page=4).

Hai tài liệu trên là các phiên bản công bố dùng để đối chiếu phương pháp đọc. Bài học không khẳng định chúng là bộ quy tắc đang bán mới tại thời điểm người học sử dụng tài liệu.

## 4. Chốt phiên bản hợp đồng trước khi chốt tỷ lệ

### 4.1. Bộ căn cứ phải được giữ nguyên trong quyết định

Một quyết định có thể tính lại được cần ít nhất:

1. Hợp đồng, người được bảo hiểm và quyền lợi bổ trợ cụ thể.
2. Ngày giờ xảy ra tai nạn và mức độ tin cậy của thông tin này.
3. Phiên bản hợp đồng/phụ lục có hiệu lực tại ngày xảy ra sự kiện.
4. Lịch sử tăng, giảm, khôi phục hoặc chấm dứt quyền lợi có liên quan.
5. Mã bộ điều khoản và bảng tỷ lệ áp dụng cho quyền lợi đó.
6. Quy tắc riêng về mốc lấy tuổi, số tiền bảo hiểm hoặc trạng thái thương tật.
7. Kết quả kiểm tra phạm vi bảo hiểm, định nghĩa tai nạn, điều kiện và loại trừ.
8. Hạn mức, khoản khấu trừ và lịch sử quyền lợi liên quan.

Điểm xuất phát là **phiên bản có hiệu lực tại ngày xảy ra sự kiện**, không phải phiên bản hiện tại khi mở hồ sơ. Trong phiên bản đã chọn, tiếp tục áp dụng đúng mốc thời gian mà điều khoản quy định cho từng yếu tố tính toán. Không đồng nhất ngày tai nạn, ngày xác định thương tật vĩnh viễn, ngày tiếp nhận chứng từ và ngày thanh toán.

Nếu ngày sự kiện chưa rõ và hai ngày khả dĩ dẫn đến hai phiên bản khác nhau, phải chờ xác minh. Không chọn ngày tạo hồ sơ để tiện tính, cũng không dùng mặc định có lợi hoặc bất lợi cho khách hàng mà thiếu căn cứ và thẩm quyền.

### 4.2. Ma trận thời gian cần làm rõ

| Mốc | Công dụng | Điều không được tự suy ra |
|---|---|---|
| Ngày tai nạn | Liên kết sự kiện với trạng thái hợp đồng và bộ quy tắc | Không tự thay bằng ngày khám đầu tiên |
| Ngày phát sinh/được xác định tình trạng thương tật | Kiểm tra định nghĩa và điều kiện của quyền lợi | Không luôn bằng ngày tai nạn |
| Ngày phát hành chứng từ | Quản lý bằng chứng và trình tự thông tin | Không tự chuyển sự kiện sang phiên bản mới |
| Ngày nhận hồ sơ bổ sung | Theo dõi việc bổ sung và thời hạn xử lý liên quan | Không tạo tai nạn mới chỉ vì có lần nộp mới |
| Ngày quyết định | Lưu ảnh chụp căn cứ xét duyệt và lịch sử phê duyệt | Không thay đổi bộ điều khoản gốc chỉ vì quyết định muộn |
| Ngày thanh toán | Đối soát nghĩa vụ đã thực hiện | Không là mốc đặt lại hạn mức nếu hợp đồng không quy định |
| Ngày điều chỉnh hợp đồng có hiệu lực | Chọn lịch sử quyền lợi phù hợp | Không mặc nhiên hồi tố về tai nạn trước đó |

Cần tách “có điều kiện còn thiếu” với “không được bảo hiểm”. Ví dụ chưa có kết luận về tính vĩnh viễn chưa đủ để kết luận chắc chắn quyền lợi bằng không; có thể hồ sơ đang chờ điều kiện chứng minh. Quyết định từ chối chỉ được tạo theo căn cứ và thẩm quyền đã xác định.

## 5. Từ bảng tỷ lệ đến quy tắc có thể vận hành

### 5.1. Không chỉ nhập hai cột tên thương tật và phần trăm

Một dòng quyền lợi cần được hiểu trong ngữ cảnh của cả bảng. Các chú thích có thể quyết định việc một dòng được dùng độc lập, thay thế dòng khác hay bị một trần chung khống chế.

| Thành phần | Ý nghĩa nghiệp vụ | Câu hỏi cần chốt |
|---|---|---|
| Mã bảng và phiên bản | Xác định đúng bộ quy tắc | Bảng thuộc sản phẩm, quyền lợi và khoảng hiệu lực nào? |
| Mã dòng | Dấu vết kết quả phân loại | Dòng này có ổn định qua các phiên bản không? |
| Mô tả và định nghĩa | Điều kiện để được dùng tỷ lệ | Chỉ cần chẩn đoán hay cần thêm mức độ/tính chất xác định? |
| Vị trí, bên, nhóm bộ phận | Phát hiện quan hệ chồng lấn | Cùng bên hay khác bên có ảnh hưởng không? |
| Tỷ lệ và cơ sở tính | Tính số tiền sơ bộ | Nhân với số tiền bảo hiểm nào? |
| Trần tiền riêng | Khống chế một dòng nếu có | Áp dụng trước hay sau kết hợp các dòng? |
| Nhóm loại trừ/bao hàm | Tránh cộng trùng một hậu quả | Dòng lớn có thay thế các dòng nhỏ không? |
| Dòng kết hợp | Một tổ hợp có mức riêng | Dùng tỷ lệ kết hợp hay tổng các dòng đơn? |
| Điều kiện kết hợp | Xác định được cộng hay không | Cùng tai nạn, cùng nhóm hay toàn thời hạn? |
| Dẫn chiếu điều khoản | Giải thích quyết định | Cả dòng bảng và chú thích nào đã được sử dụng? |

Không mặc định các trường này đều tồn tại ở mọi sản phẩm. Đây là danh sách khảo sát; chỉ cấu hình những quy tắc đã có căn cứ. Một sản phẩm chưa có trần theo dòng phải thể hiện “không quy định trong cấu hình áp dụng”, không dùng số 0 để thay cho thiếu thông tin.

### 5.2. Bốn quan hệ giữa các thương tật

**Quan hệ độc lập được phép cộng:** hai tình trạng cùng thỏa điều kiện và điều khoản cho phép cộng. Tính từng dòng rồi áp dụng giới hạn liên quan.

**Quan hệ bao hàm:** một tình trạng rộng hơn đã bao gồm tình trạng được đánh giá trước. Nếu bộ quy tắc quy định thay thế, không cộng cả quyền lợi nhỏ và lớn. Việc phát hiện quan hệ này cần cả phân loại chuyên môn và quy tắc hợp đồng.

**Quan hệ có dòng kết hợp:** bảng quy định riêng cho một tổ hợp. Phải ưu tiên hoặc lựa chọn đúng như điều khoản yêu cầu; không tự lấy tổng tỷ lệ đơn chỉ vì hệ thống dễ cộng.

**Quan hệ chưa rõ:** chưa xác định hai kết luận mô tả cùng hậu quả hay hai hậu quả riêng. Giữ trạng thái cần làm rõ, không lấy tỷ lệ cao nhất làm giải pháp mặc định nếu chưa có quy tắc.

“Lấy mức cao nhất” không phải nguyên tắc phổ quát. “Cộng tất cả” cũng không phải nguyên tắc phổ quát. Kết quả phải truy nguyên được đến quan hệ đã được định nghĩa trong sản phẩm.

### 5.3. Tổn thương có từ trước và tai nạn sau

Khi có tình trạng đã tồn tại trước tai nạn, cần làm rõ hậu quả nào gắn với sự kiện đang yêu cầu và hợp đồng xử lý tình trạng có trước ra sao. Không tự lấy tỷ lệ sau trừ tỷ lệ trước; phép trừ này chỉ được dùng nếu đúng phương pháp hợp đồng cho phép và đã có đánh giá chuyên môn phù hợp.

Khi có hai tai nạn khác nhau, việc cùng một bộ phận cơ thể bị ảnh hưởng không đủ để gộp chúng thành một sự kiện. Cũng không đủ để khẳng định quyền lợi lần hai luôn được trả đầy đủ. Cần kiểm tra quan hệ nhân quả, định nghĩa quyền lợi, điều kiện tái diễn và hạn mức còn lại của đúng sản phẩm.

## 6. Hồ sơ bổ sung, yêu cầu trùng và sự kiện mới

### 6.1. Định danh theo nhiều lớp

Đề xuất quản lý tối thiểu các mã sau:

- `insured_id`: người được bảo hiểm.
- `policy_benefit_id`: quyền lợi cụ thể thuộc hợp đồng.
- `accident_id`: sự kiện tai nạn đã xác lập.
- `claim_id`: hồ sơ yêu cầu, có thể liên kết nhiều lần nộp.
- `submission_id`: từng lần tiếp nhận tài liệu hoặc yêu cầu.
- `assessment_version`: phiên bản đánh giá quyền lợi.
- `decision_id`: quyết định nghiệp vụ đã phê duyệt.
- `payment_instruction_id`: lệnh thanh toán có định danh không lặp.

Những mã này phục vụ việc phân biệt nghĩa vụ, không phải thay thế kiểm tra nghiệp vụ. Hai hồ sơ khác mã vẫn có thể yêu cầu cùng nghĩa vụ; hai chứng từ cùng mã bệnh viện vẫn có thể chứa thông tin bổ sung hợp lệ.

### 6.2. Bảng phân luồng

| Tình huống | Cách xử lý đề xuất | Điều không nên làm |
|---|---|---|
| Gửi lại đúng tài liệu và yêu cầu đã nhận | Ghi nhận lần gửi, liên kết hồ sơ gốc, không tạo nghĩa vụ mới | Cộng lại số tiền đã duyệt |
| Bổ sung kết luận mới cho cùng tai nạn | Tạo phiên bản đánh giá kế tiếp, so với tổng đã duyệt của sự kiện | Xóa quyết định cũ và mất lịch sử |
| Phát hiện thương tật khác từ cùng tai nạn | Kiểm tra có độc lập/bao hàm/kết hợp rồi tính lại tổng quyền lợi | Tạo hạn mức sự kiện mới |
| Cùng người, cùng ngày nhưng có chứng cứ hai tai nạn | Xác minh định danh sự kiện, xét theo quy tắc từng sự kiện | Gộp tự động chỉ theo ngày |
| Hai người được bảo hiểm cùng tai nạn | Tách người và quyền lợi; kiểm tra có hạn mức nhóm thật sự hay không | Dùng hạn mức của người này cho người kia không có căn cứ |
| Một tai nạn yêu cầu nhiều quyền lợi | Xét từng quyền lợi và quan hệ tương tác giữa chúng | Loại tất cả hồ sơ thứ hai vì “trùng tai nạn” |
| Tài liệu mâu thuẫn về vị trí hoặc mức độ | Chuyển làm rõ, ghi rõ mâu thuẫn cần giải quyết | Chọn tài liệu có tỷ lệ cao hơn/thấp hơn một cách máy móc |

### 6.3. Gói chứng cứ cho lần bổ sung

Không chỉ hỏi “đã đủ hồ sơ chưa?”. Cần xác định:

1. Tài liệu mới bổ sung điều gì so với lần đã xét?
2. Tài liệu đó liên quan đúng người và đúng tai nạn không?
3. Có thay đổi phân loại chuyên môn, thời điểm hoặc điều kiện không?
4. Có chứng cứ phủ định kết luận trước hay chỉ hoàn thiện bằng chứng?
5. Những dòng quyền lợi nào được giữ, thay thế hoặc thêm mới?
6. Số tiền nào đã duyệt, đã trả, đang chờ trả và đang giữ chỗ?
7. Quyết định mới thay đổi tổng quyền lợi hay chỉ cập nhật cách thanh toán?
8. Ai có thẩm quyền phê duyệt thay đổi và khách hàng được giải thích như thế nào?

Kết quả “không tăng số tiền” vẫn có thể là xử lý hồ sơ bổ sung hợp lệ. Ví dụ tài liệu mới xác nhận lại đúng tình trạng đã được duyệt; không tăng tiền không đồng nghĩa hồ sơ gian lận hoặc hồ sơ không được tiếp nhận.

## 7. Tính đúng tổng quyền lợi và phần tăng thêm

### 7.1. Chuỗi tính toán phải có thứ tự

Một chuỗi đề xuất để đặc tả, cần điều chỉnh theo điều khoản thật:

1. Xác minh người, sự kiện, hiệu lực và quyền lợi.
2. Chọn phiên bản hợp đồng, số tiền bảo hiểm và bảng tỷ lệ.
3. Xác định các dòng đủ điều kiện từ bằng chứng đã được chấp thuận.
4. Xử lý quan hệ bao hàm, loại trừ hoặc kết hợp giữa các dòng.
5. Tính số tiền từng dòng và áp dụng trần riêng nếu có.
6. Áp dụng giới hạn theo nhóm và theo sự kiện đúng thứ tự.
7. Kiểm tra hạn mức dùng chung và các nghĩa vụ đã có.
8. Xác định tổng quyền lợi được duyệt mới của sự kiện.
9. So với tổng đã duyệt trước để xác định thay đổi cần phê duyệt.
10. Tách nghĩa vụ còn phải thanh toán khỏi phần tăng thêm do đánh giá mới.

Nếu thứ tự áp dụng một trần chưa được điều khoản hoặc quy trình được phê duyệt làm rõ, phải nêu là câu hỏi cần quyết định. Không để hai hệ thống tự áp dụng hai thứ tự khác nhau rồi xử lý chênh lệch bằng tay.

### 7.2. Ba con số dễ nhầm

Trong tình huống chỉ có điều chỉnh tăng, không có đảo quyết định:

```text
Tổng quyền lợi được duyệt mới của sự kiện = E_mới
Tổng quyền lợi đã duyệt của sự kiện trước lần này = E_cũ
Tổng tiền đã thanh toán thành công cho sự kiện = P

Phần tăng thêm cần ghi nhận = E_mới - E_cũ
Nghĩa vụ còn chưa thanh toán = E_mới - P
```

Hai kết quả cuối không giống nhau nếu một phần quyền lợi cũ chưa được trả. Không tạo lệnh trả tiền chỉ từ công thức nghĩa vụ còn lại mà bỏ qua các lệnh thanh toán đang xử lý.

Nếu đã có lệnh đang xử lý số tiền `Q`, phần có thể lập lệnh mới còn phải xét `Q` và trạng thái đối soát. Không coi lệnh chưa có kết quả là thất bại. Một lệnh thanh toán chỉ được ghi nhận thành công một lần dù nhận nhiều thông báo kết quả.

Khi đánh giá mới thấp hơn tổng đã duyệt cũ, không dùng công thức `max(0, E_mới - E_cũ)` rồi âm thầm bỏ qua chênh lệch. Đó là tình huống điều chỉnh giảm cần quy trình riêng: làm rõ căn cứ, thẩm quyền, quyền khiếu nại, việc sửa nghĩa vụ chưa trả và khả năng xử lý khoản đã trả theo quy định áp dụng. Hệ thống không tự trừ tiền của khách hàng hoặc tự thu hồi bằng một lệnh thanh toán âm.

### 7.3. Hạn mức dùng chung không chỉ là số đã trả

Để kiểm soát xử lý đồng thời, một thiết kế có thể sử dụng sổ theo dõi gồm:

- **Đã cam kết:** nghĩa vụ được duyệt đang tiêu thụ hạn mức theo chính sách ghi nhận đã được phê duyệt.
- **Giữ chỗ:** lượng hạn mức tạm khóa cho giao dịch đang chờ quyết định; chưa phải quyền lợi đã duyệt.
- **Đã thanh toán:** phần nghĩa vụ đã được thực hiện thành công.
- **Đã giải phóng/điều chỉnh:** thay đổi có quyết định, lý do và dấu vết.

Việc giữ chỗ là biện pháp kiểm soát nội bộ để tránh hai hồ sơ cùng dùng một phần hạn mức; không tự tạo thêm quyền từ chối theo hợp đồng. Cần quy định hồ sơ nào được ưu tiên, thời điểm nào được ghi nhận, ai được gia hạn giữ chỗ và khi nào phải giải phóng. Không mặc định “hồ sơ gửi trước” luôn có ưu tiên nếu chưa có chính sách hợp lệ.

Với một quỹ hạn mức minh họa có trần `L`, dùng một cơ sở tiền nhất quán:

```text
Khả dụng trước giao dịch = L - tổng cam kết hiện hành - tổng giữ chỗ còn hiệu lực
```

Trong tổng cam kết, một khoản đã trả không được cộng thêm lần nữa nếu nó đã nằm trong nghĩa vụ được duyệt. Khi chuyển giữ chỗ sang cam kết, phải thay thế hai trạng thái tương ứng trong cùng một cập nhật, không vừa giữ chỗ vừa trừ cam kết cho cùng số tiền.

Hợp đồng có thể quy định cách tính tiêu hao theo một cơ sở khác. Khi đó, sổ nội bộ phải phản ánh đúng cơ sở quyền lợi và vẫn kiểm soát được các nghĩa vụ chưa trả; không lấy ví dụ kỹ thuật này thay cho điều khoản.

## 8. Ví dụ hoàn chỉnh: MINH-HỌA-194

### 8.1. Dữ kiện và quy tắc giả lập

Mọi mã dòng, tỷ lệ và hạn mức dưới đây **chỉ là quy tắc giả lập để luyện phân tích**, không phải kết luận y khoa hoặc quyền lợi của sản phẩm thật.

- Bên mua bảo hiểm: chị Lan.
- Người được bảo hiểm: anh Huy.
- Người thụ hưởng quyền lợi tử vong được chỉ định: con của anh Huy.
- Theo điều khoản giả lập của quyền lợi thương tật đang xét, anh Huy là người nhận quyền lợi; chị Lan được nộp hồ sơ theo giấy đại diện hợp lệ. Chỉ định tử vong không quyết định người nhận khoản thương tật này.
- Quyền lợi đang xét: `ACC-194`; không có khấu trừ cho quyền lợi theo bảng trong ca này.
- Năm quyền lợi: từ 01/01 đến hết 31/12 của năm giả lập N; mọi tai nạn trong ca đều thuộc cùng kỳ này.
- Tai nạn `A1` xảy ra ngày 15/07/N; hợp đồng và quyền lợi có hiệu lực tại ngày đó.
- Phiên bản `V1` có hiệu lực đến hết 31/07/N: số tiền bảo hiểm 500 triệu đồng, bảng `T1`.
- Phiên bản `V2` từ 01/08/N tăng số tiền bảo hiểm lên 800 triệu đồng. Văn bản thay đổi không có hiệu lực hồi tố.
- Quy tắc giả lập xác định số tiền bảo hiểm và bảng tỷ lệ theo ngày tai nạn. Vì vậy A1 luôn dùng `V1`, 500 triệu đồng và `T1`, kể cả khi bổ sung hồ sơ sau 01/08.
- Với A1, trần sự kiện bằng 60% của 500 triệu đồng, tức 300 triệu đồng.
- Hạn mức chung năm N của nhóm quyền lợi trong ca là số tiền cố định 400 triệu đồng; tăng số tiền bảo hiểm giữa năm không làm đổi trần này.
- Một tai nạn trước đó `A0` đã có tổng quyền lợi được duyệt và đã thanh toán là 140 triệu đồng từ đúng quỹ hạn mức năm N.
- Tất cả điều kiện phạm vi, quan hệ nhân quả và hồ sơ định danh trong ca đã được người có thẩm quyền chấp thuận. Các kết luận phân loại dưới đây cũng đã được duyệt; người học không cần tự chẩn đoán thương tật.
- Sổ hạn mức của ca ghi nhận toàn bộ nghĩa vụ đã được duyệt; số đã trả là thông tin thực hiện nghĩa vụ, không bị trừ lần thứ hai.

**Bảng giả lập T1:**

| Mã | Phân loại đã được chấp thuận | Tỷ lệ giả lập | Quan hệ tính tiền |
|---|---|---:|---|
| K-A | Tình trạng thành phần A, nhóm G1 | 12% | Bị K-B thay thế nếu cùng nhóm G1 của cùng hậu quả |
| K-B | Tình trạng rộng hơn B, nhóm G1 | 40% | Bao hàm K-A; chỉ tính K-B cho nhóm G1 khi đã đủ điều kiện |
| K-C | Tình trạng C độc lập, nhóm G2 | 10% | Được cộng với kết quả của G1 trong cùng tai nạn |

Bảng này không dùng tên tổn thương giải phẫu để tránh nhầm các tỷ lệ giả lập thành bảng y khoa thực. Người học tập trung vào quan hệ bao hàm, độc lập và lịch sử giải quyết.

### 8.2. Diễn biến A1 qua ba phiên bản đánh giá

**Lần 1:** Bằng chứng được duyệt xác định K-A. Chưa có điều kiện áp dụng K-B hoặc K-C.

```text
Quyền lợi sơ bộ = 12% × 500 = 60 triệu đồng
Trần sự kiện = 300 triệu đồng
Hạn mức năm còn trước A1 = 400 - 140 = 260 triệu đồng
Tổng A1 được duyệt = min(60, 300, 260) = 60 triệu đồng
```

Sau đó 60 triệu đồng được thanh toán thành công. Tổng cam kết năm là 200 triệu đồng, gồm A0 140 và A1 60. Tổng đã trả cũng là 200 triệu đồng tại mốc này.

**Lần 2:** Hồ sơ bổ sung chứng minh thêm K-C độc lập. K-A vẫn giữ nguyên; K-B chưa đủ căn cứ.

```text
Tổng A1 theo bảng = (12% + 10%) × 500 = 110 triệu đồng
Tổng A1 được duyệt mới = 110 triệu đồng
Tăng thêm so với lần 1 = 110 - 60 = 50 triệu đồng
A1 đã trả = 60 triệu đồng
A1 chưa thanh toán = 110 - 60 = 50 triệu đồng
```

Khoản tăng thêm 50 triệu đồng được duyệt nhưng chưa thanh toán. Tổng cam kết năm lúc này là 250 triệu đồng. Không được hiển thị còn 200 triệu đồng hạn mức chỉ vì tổng tiền đã trả mới là 200 triệu đồng; theo cơ chế giả lập đã chốt, còn khả dụng là 150 triệu đồng.

**Lần 3:** Kết luận bổ sung được duyệt xác định tình trạng G1 phải dùng K-B, thay thế K-A; K-C vẫn độc lập và được giữ.

```text
Tổng A1 theo bảng = (40% + 10%) × 500 = 250 triệu đồng
Không tính (12% + 40% + 10%) × 500
Không dùng số tiền bảo hiểm hiện tại 800 triệu đồng
Trần sự kiện = 300 triệu đồng
Khả năng phân bổ tối đa cho A1 trong quỹ năm = 400 - 140 = 260 triệu đồng
Tổng A1 được duyệt mới = min(250, 300, 260) = 250 triệu đồng
Tăng thêm riêng ở lần 3 = 250 - 110 = 140 triệu đồng
```

Tại thời điểm ngay sau lần 3, A1 mới trả 60 triệu đồng. Vì thế nghĩa vụ chưa thanh toán là `250 - 60 = 190 triệu đồng`, gồm 50 triệu đồng đã duyệt từ lần 2 và 140 triệu đồng tăng thêm lần 3. Không ghi một nghĩa vụ mới 250 triệu đồng ngoài nghĩa vụ A1 đang có.

### 8.3. Bảng đối chiếu không được bỏ qua

Đơn vị: triệu đồng. Chưa có giữ chỗ khác tại các mốc trong bảng này.

| Mốc | Tổng A1 được duyệt | Tăng thêm của mốc | A1 đã trả | A1 chưa trả | Tổng cam kết quỹ năm gồm A0 | Quỹ năm còn |
|---|---:|---:|---:|---:|---:|---:|
| Trước A1 | 0 | 0 | 0 | 0 | 140 | 260 |
| Lần 1, đã trả | 60 | 60 | 60 | 0 | 200 | 200 |
| Lần 2, chưa trả bổ sung | 110 | 50 | 60 | 50 | 250 | 150 |
| Lần 3, chưa trả bổ sung | 250 | 140 | 60 | 190 | 390 | 10 |

Ba phép kiểm tra chéo:

1. `140 + 250 + 10 = 400`: quỹ năm được bảo toàn.
2. `60 + 50 + 140 = 250`: các lần tăng thêm bằng tổng quyền lợi A1.
3. `60 + 190 = 250`: tiền A1 đã trả cộng nghĩa vụ chưa trả bằng tổng A1 được duyệt.

### 8.4. A2 và A3 cùng đòi phần hạn mức còn lại

Sau lần 3 của A1, hai tai nạn mới độc lập A2 và A3 cùng thuộc quỹ năm N. A2 có kết quả đủ điều kiện trước hạn mức là 30 triệu đồng; A3 là 20 triệu đồng. Giả sử ca có chính sách phân bổ đã được phê duyệt: A2 đã hoàn tất điều kiện để giữ chỗ trước A3. Chính sách này chỉ là dữ kiện ca, không phải thứ tự ưu tiên bắt buộc cho sản phẩm thật.

1. Trước A2/A3, khả dụng bằng `400 - 390 = 10` triệu đồng.
2. Giao dịch A2 giữ chỗ 10 triệu đồng và ghi rõ 20 triệu đồng bị giới hạn bởi quỹ năm.
3. Khi A3 kiểm tra, khả dụng bằng `400 - 390 - 10 = 0`.
4. A3 không được tạo thêm giữ chỗ hoặc cam kết vượt trần. Kết quả phải nói rõ quyền lợi trước hạn mức là 20 nhưng phần phân bổ hiện tại là 0.
5. Nếu A2 được duyệt 10, chuyển giữ chỗ 10 thành cam kết 10 trong cùng cập nhật. Tổng cam kết thành 400; giữ chỗ về 0; khả dụng vẫn là 0.
6. Nếu A2 không được duyệt và giữ chỗ được giải phóng theo quyết định hợp lệ, phải tái xét các hồ sơ bị ảnh hưởng theo chính sách, không để A3 mắc kẹt ở kết quả cũ.

Không diễn giải “A3 chưa có phần hạn mức phân bổ” thành “tai nạn A3 không thuộc phạm vi bảo hiểm”. Kết quả phạm vi và kết quả tiền sau giới hạn là hai thông tin khác nhau.

### 8.5. Thanh toán A1 và kết quả chưa rõ

Giả sử đã thực hiện bước A2 được duyệt 10 triệu đồng. A1 có 190 triệu đồng chưa trả; hệ thống lập lệnh 100 triệu đồng và nhận xác nhận thành công.

- A1 đã trả thành công tăng từ 60 lên 160 triệu đồng.
- A1 còn nghĩa vụ chưa thanh toán là 90 triệu đồng.
- Tổng quyền lợi A1 vẫn là 250 triệu đồng.
- Cam kết quỹ năm không giảm vì việc trả tiền chỉ thực hiện nghĩa vụ đã ghi nhận.
- Hạn mức không được “hoàn lại” 100 triệu đồng sau khi trả.

Nếu lệnh trả 90 triệu đồng tiếp theo chưa rõ kết quả, phải đối soát đúng lệnh đó. Không tự phát lại một lệnh 90 triệu đồng với mã mới chỉ vì hết thời gian chờ. Khi thông báo thành công đến hai lần cho cùng mã lệnh, tổng đã trả A1 vẫn chỉ tăng một lần lên 250 triệu đồng.

### 8.6. Ba quyết định thiết kế và sản phẩm đầu ra

1. **Khóa căn cứ theo sự kiện nhưng giữ lịch sử đánh giá:** A1 dùng V1/T1 xuyên suốt; mỗi lần bổ sung tạo đánh giá mới, không sửa mất lần cũ. Cách này vừa tránh áp nhầm 800 triệu vừa giải thích được vì sao K-A từng hợp lệ nhưng sau đó bị K-B thay thế.
2. **Tính lại tổng trước khi ghi phần tăng:** quyết định lần 3 lưu tổng 250 triệu, tổng cũ 110 triệu, tăng 140 triệu và nghĩa vụ chưa trả 190 triệu. Bốn con số phục vụ bốn câu hỏi khác nhau; tách chúng ngăn bộ phận thanh toán hiểu “tổng mới” thành một khoản phải trả mới độc lập.
3. **Tách phân bổ hạn mức khỏi thực hiện thanh toán:** A2 chỉ được chuyển 10 triệu giữ chỗ thành 10 triệu cam kết trong một cập nhật nhất quán; trả 100 triệu cho A1 không mở lại hạn mức. Cách này bảo vệ cả hồ sơ xử lý đồng thời lẫn hồ sơ đã duyệt nhưng chưa được chuyển tiền.

Sản phẩm đầu ra của ca là bảng quyết định và sổ đối chiếu tại 8.3–8.5, có thể nghiệm thu cùng ảnh chụp dữ liệu ở 10.2 và AC01–AC16 ở mục 11. Tại nhánh A2 được duyệt và lệnh cuối A1 đã xác nhận thành công, trạng thái kết thúc là:

| Đầu ra | Giá trị chốt | Giải thích khách hàng/kiểm toán cần thấy |
|---|---|---|
| Căn cứ A1 | V1, T1, số tiền bảo hiểm 500 triệu | Phiên bản V2 không hồi tố |
| Phân loại A1 | K-B và K-C; K-A bị thay thế | Không cộng hai lần nhóm G1 |
| Quyết định A1 | Tổng 250 triệu; tăng lần 3 là 140 triệu | Không tạo nghĩa vụ cộng thêm 250 triệu |
| Người nhận A1 | Anh Huy theo điều khoản giả lập | Chị Lan là người đại diện nộp, không tự thành người nhận |
| Thanh toán A1 | Thành công tổng 250 triệu, còn phải trả 0 | 60 + 100 + 90; thông báo lặp không cộng thêm |
| Phân bổ A2/A3 | A2 được 10 triệu, A3 hiện được 0 | Trước hạn mức lần lượt 30 và 20; không nhầm với kết luận ngoài phạm vi |
| Sổ năm N | A0 140 + A1 250 + A2 10 = 400 triệu cam kết | Không có giữ chỗ còn hiệu lực; khả dụng 0; không suy ra A2 đã trả |

### 8.7. Nhánh ngoại lệ độc lập: ngày tai nạn chưa được xác minh

Không cộng dữ kiện nhánh này vào sổ MINH-HỌA-194 ở trên. Một yêu cầu khác có ngày tai nạn khả dĩ 31/07/N hoặc 01/08/N; V1/T1 cơ sở 500 triệu hết hiệu lực ngày 31/07, V2/T2 cơ sở 800 triệu bắt đầu ngày 01/08, và chưa có xác minh ngày nào đúng. Tài liệu đang có chỉ xác nhận ngày khám là 02/08.

Kết quả phải là **chờ xác minh thời điểm sự kiện**, kèm hai phiên bản ứng viên và thông tin cần làm rõ; chưa chốt dòng bảng, số tiền hay nghĩa vụ phải trả. Ngày khám không tự thay được ngày tai nạn. Khi bằng chứng có thẩm quyền xác định 31/07 thì chọn V1/T1; nếu xác định 01/08 thì khảo sát và áp dụng V2/T2, không tái dùng tỷ lệ T1 chỉ vì đã có sẵn. Lưu chứng cứ và lý do chọn phiên bản rồi mới đi tiếp luồng xét duyệt.

## 9. Luồng nghiệp vụ từ tiếp nhận đến thanh toán

```mermaid
flowchart TD
    A["Nhận yêu cầu và chứng từ"] --> B["Định danh người và quyền lợi"]
    B --> C["Liên kết sự kiện và hồ sơ đã có"]
    C --> D{"Chỉ là lần gửi trùng?"}
    D -- Có --> E["Ghi nhận lần gửi và liên kết kết quả gốc"]
    D -- Không --> F["Chọn phiên bản hợp đồng theo sự kiện"]
    F --> G{"Đủ căn cứ về hiệu lực và phạm vi?"}
    G -- Thiếu --> H["Chờ làm rõ đúng thông tin còn thiếu"]
    G -- Không thuộc --> I["Quyết định theo căn cứ và thẩm quyền"]
    G -- Có --> J["Đánh giá chuyên môn và ánh xạ bảng"]
    J --> K{"Đủ căn cứ phân loại?"}
    K -- Chưa --> H
    K -- Đủ --> L["Xử lý bao hàm và dòng kết hợp"]
    L --> M["Tính tổng quyền lợi và giới hạn sự kiện"]
    M --> N["Kiểm tra quỹ hạn mức dùng chung"]
    N --> O["Kiểm soát phân bổ đồng thời"]
    O --> P["So sánh với tổng đã duyệt trước"]
    P --> Q["Phê duyệt và lưu phiên bản quyết định"]
    Q --> R["Tách phần tăng thêm và nghĩa vụ chưa trả"]
    R --> S["Kiểm tra người nhận và lệnh đang xử lý"]
    S --> T["Thanh toán hoặc đối soát lệnh chưa rõ"]
    T --> U["Cập nhật kết quả và thông báo có giải thích"]
```

Nhánh chờ làm rõ phải giữ được thông tin đã xác minh; khi chứng từ đến, tiếp tục đúng hồ sơ và phiên bản đánh giá. Nếu phát hiện căn cứ chọn phiên bản ban đầu sai, tạo điều chỉnh có dấu vết, không âm thầm sửa ảnh chụp quyết định đã ban hành.

Quyết định tiền bằng 0 vẫn cần kiểm tra lý do: gửi trùng, không phát sinh tăng thêm, chưa đủ bằng chứng, không thuộc phạm vi hoặc hết hạn mức là các tình huống khác nhau. Không dùng chung một mã “từ chối” cho tất cả.

## 10. Bộ dữ liệu và dấu vết quyết định

### 10.1. Dữ liệu cốt lõi

| Nhóm | Trường cần thể hiện | Ý nghĩa kiểm soát |
|---|---|---|
| Căn cứ bảo hiểm | Hợp đồng, quyền lợi, phiên bản, thời gian hiệu lực | Tránh dùng cấu hình hiện tại cho sự kiện cũ |
| Sự kiện | Mã tai nạn, thời điểm, người, kết quả liên kết sự kiện | Không tạo thêm hạn mức vì tách hồ sơ |
| Chứng cứ | Mã tài liệu, nguồn, ngày nhận, nội dung làm rõ, phiên bản | Biết lần bổ sung đã thay đổi điều gì |
| Phân loại | Mã bảng/dòng, nhóm, bên, kết luận được duyệt, người đánh giá | Không để tỷ lệ tách rời căn cứ chuyên môn |
| Quy tắc kết hợp | Dòng giữ lại, dòng bị thay thế, lý do, dẫn chiếu | Ngăn cộng chồng các tình trạng bao hàm |
| Cơ sở tài chính | Số tiền bảo hiểm, tỷ lệ, trần, khấu trừ nếu có | Tái hiện phép tính bằng đúng dữ liệu thời điểm |
| Hạn mức | Quỹ, kỳ, cam kết, giữ chỗ, điều chỉnh, số phiên bản sổ | Ngăn vượt trần do xử lý song song |
| Quyết định | Tổng cũ, tổng mới, tăng/giảm, thẩm quyền, thời điểm | Tách thay đổi nghĩa vụ khỏi thao tác cập nhật |
| Thanh toán | Người có quyền nhận, tài khoản đã xác minh, mã lệnh, trạng thái | Không nhầm người nộp hồ sơ với người nhận |

Cần hạn chế quyền xem hồ sơ y tế theo vai trò. Tài liệu dành cho giải thích quyền lợi chỉ nên chứa thông tin cần thiết; không đưa toàn bộ bệnh án vào thông báo thanh toán hoặc nhật ký vận hành thông thường.

### 10.2. Ví dụ ảnh chụp quyết định ở lần 3 của ca

```yaml
case_type: SYNTHETIC_LEARNING_ONLY
accident_id: A1
benefit_id: ACC-194
contract_version: V1
benefit_table_version: T1
assessment_version: 3
currency: VND
sum_insured_basis: 500000000
included_rows:
  - code: K-B
    rate: 0.40
    group: G1
  - code: K-C
    rate: 0.10
    group: G2
replaced_rows:
  - code: K-A
    reason: INCLUDED_IN_K_B_UNDER_SYNTHETIC_RULE
before_event_limit: 250000000
event_limit: 300000000
shared_pool_limit: 400000000
other_accidents_committed: 140000000
other_active_reservations: 0
previous_accident_entitlement: 110000000
new_accident_entitlement: 250000000
entitlement_increase: 140000000
accident_paid_successfully: 60000000
accident_unpaid_obligation: 190000000
shared_pool_available_after_decision: 10000000
```

Đây là dữ liệu minh họa của một quyết định, không phải cấu trúc triển khai bắt buộc. Mã dòng cần liên kết được đến nội dung bảng và căn cứ phê duyệt; chỉ lưu tỷ lệ 0,40 mà mất phiên bản T1 là chưa đủ.

### 10.3. Giải thích kết quả cho khách hàng

Nội dung giải thích nên trả lời được:

- Quyền lợi nào đang được xét cho tai nạn nào?
- Bộ điều khoản/bảng tỷ lệ nào được dùng?
- Tình trạng nào được chấp thuận, tình trạng nào chờ làm rõ?
- Có dòng nào thay thế dòng đã được duyệt trước không?
- Số tiền trước và sau hạn mức khác nhau thế nào?
- Tổng đã duyệt trước, phần tăng thêm và tiền còn phải trả là bao nhiêu?
- Người nhận và trạng thái thanh toán đã được xác định chưa?
- Khách hàng cần bổ sung hoặc yêu cầu xem xét lại theo kênh nào của quy trình thực tế?

Ví dụ diễn giải riêng cho lần 3: “Tổng quyền lợi được chấp thuận cho A1 là 250 triệu đồng, thay cho tổng 110 triệu đồng đã duyệt trước. Phần tăng thêm ở lần xét này là 140 triệu đồng. Đã thanh toán 60 triệu đồng, còn 190 triệu đồng chưa thanh toán.” Không viết “được nhận thêm 250 triệu đồng”.

## 11. Tiêu chí chấp nhận và kiểm thử nghiệp vụ

Các tiêu chí dưới đây áp dụng cho quy tắc giả lập của bài; khi dùng cho sản phẩm thật phải thay bằng căn cứ đã xác nhận.

| Mã | Cho trước | Khi | Kết quả cần quan sát |
|---|---|---|---|
| AC01 | A1 xảy ra khi V1 có hiệu lực | Nhận chứng từ sau ngày V2 bắt đầu | Dùng V1, T1 và cơ sở 500 triệu; lưu được lý do |
| AC02 | Có giấy giám định ghi một tỷ lệ y khoa | Chưa có ánh xạ dòng được duyệt | Không tự lấy tỷ lệ đó nhân số tiền bảo hiểm |
| AC03 | K-A và K-B cùng nhóm G1, cùng hậu quả | K-B được chấp thuận | Chỉ giữ K-B theo quy tắc giả lập, lưu K-A bị thay thế |
| AC04 | K-C đã được xác định độc lập | Xét cùng K-B | Giữ cả K-B và K-C, tổng theo bảng 250 triệu |
| AC05 | Lần 2 tổng A1 là 110 triệu | Lần 3 tổng mới 250 triệu | Ghi tăng thêm 140 triệu, không ghi thêm toàn bộ 250 triệu |
| AC06 | A1 đã trả 60 triệu | Lần 3 được duyệt | Nghĩa vụ chưa trả là 190 triệu, khác tăng thêm lần 3 |
| AC07 | Tổng cam kết quỹ năm 390 triệu | Hai hồ sơ mới cùng xin phân bổ | Tổng cam kết và giữ chỗ không vượt 400 triệu |
| AC08 | A2 giữ chỗ 10 triệu | Chuyển thành duyệt 10 triệu | Giữ chỗ giảm 10, cam kết tăng 10, khả dụng không đổi |
| AC09 | A2 không được duyệt, giữ chỗ được giải phóng | A3 đã bị ảnh hưởng | A3 được đưa vào bước tái xét theo chính sách hợp lệ |
| AC10 | Hồ sơ và tài liệu đã được tiếp nhận đầy đủ | Gửi lại nguyên trạng qua kênh khác | Liên kết hồ sơ cũ, không tăng nghĩa vụ hoặc hạn mức |
| AC11 | Một tài liệu mới cùng tai nạn, cùng người | Có thông tin chuyên môn bổ sung | Tạo phiên bản đánh giá, không gắn nhãn trùng chỉ vì cùng tai nạn |
| AC12 | Người thụ hưởng tử vong không phải Huy | Duyệt quyền lợi thương tật giả lập | Xác định Huy theo điều khoản riêng, không dùng chỉ định tử vong |
| AC13 | Một lệnh trả 90 triệu đang chưa rõ kết quả | Hết thời gian chờ | Chuyển đối soát, không tạo lệnh mới để trả lại cùng nghĩa vụ |
| AC14 | Nhận lặp thông báo thành công cùng mã lệnh | Xử lý thông báo lần hai | Không tăng lần hai số tiền đã trả |
| AC15 | Kết quả mới thấp hơn tổng đã duyệt | Người xét duyệt cập nhật đánh giá | Chuyển quy trình điều chỉnh có thẩm quyền, không tự thu hồi |
| AC16 | Quỹ hạn mức bằng 0 nhưng phạm vi đạt | Xuất kết quả hồ sơ | Tách kết quả phạm vi và kết quả tiền sau giới hạn |

Ngoài kết quả tiền, cần kiểm tra lịch sử: phiên bản trước còn tra cứu được, chứng từ cũ không bị xóa, lý do thay dòng được giữ lại và tổng sổ hạn mức khớp với tổng quyết định hiện hành.

Các biên quan trọng gồm số tiền đúng bằng trần, tăng thêm bằng 0, không còn hạn mức, hai giao dịch đồng thời, cùng một chứng từ gửi qua nhiều kênh, ngày sự kiện sát ngày thay đổi quyền lợi và đánh giá mới làm giảm nghĩa vụ. Đây là các biên nghiệp vụ, không chỉ là kiểm thử giao diện nhập liệu.

## 12. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa đặc tả |
|---|---|---|
| Dùng trực tiếp tỷ lệ y khoa | Sai cơ sở chi trả | Yêu cầu ánh xạ đúng bảng và người duyệt |
| Chỉ cấu hình tên thương tật và tỷ lệ | Bỏ mất định nghĩa, nhóm, trần và chú thích | Mô hình hóa cả điều kiện và quan hệ giữa các dòng |
| Chọn bảng hiện hành lúc nhận hồ sơ | Áp sai phiên bản cho sự kiện cũ | Khóa bộ căn cứ theo sự kiện và quy tắc thời gian |
| Tự cộng thương tật lớn với phần đã bao hàm | Tăng sai tổng quyền lợi | Lưu quan hệ thay thế và tính lại tổng sự kiện |
| Luôn lấy tỷ lệ cao nhất | Bỏ sót quyền lợi độc lập hoặc dòng kết hợp | Dùng đúng quy tắc của sản phẩm, không dùng mẹo chung |
| Bổ sung hồ sơ thành tai nạn mới | Có thêm hạn mức sự kiện không đúng | Liên kết hồ sơ vào định danh tai nạn gốc |
| Mọi hồ sơ cùng tai nạn đều là trùng | Bỏ sót tài liệu hoặc quyền lợi hợp lệ | So sánh nghĩa vụ đang yêu cầu, không chỉ mã tai nạn |
| Tính lần bổ sung bằng tổng mới | Chi lặp phần đã duyệt trước | Tách tổng mới, phần tăng và nghĩa vụ chưa trả |
| Chỉ trừ số tiền đã trả khỏi hạn mức | Nhiều quyết định cùng dùng một phần quỹ | Ghi nhận nghĩa vụ và kiểm soát giữ chỗ nhất quán |
| Trừ cả cam kết và số đã trả của cùng nghĩa vụ | Hạn mức bị tiêu hao hai lần | Phân biệt sổ nghĩa vụ với sổ thực hiện thanh toán |
| Gộp tất cả quyền lợi vào một hạn mức chung | Từ chối sai hoặc vượt giới hạn riêng | Chốt phạm vi quỹ theo đúng sản phẩm và nhóm quyền lợi |
| Tự đặt lại trần toàn thời hạn khi sang năm | Mở lại quyền lợi không có căn cứ | Lưu loại chu kỳ và quy tắc kết thúc của từng giới hạn |
| Chuyển người thụ hưởng tử vong sang khoản thương tật | Trả sai người | Xác định quyền nhận riêng cho từng khoản |
| Thanh toán thành công rồi hoàn hạn mức | Cho dùng lại tiền đã tiêu hao không đúng quy tắc | Tách trạng thái trả tiền khỏi tiêu hao quyền lợi |
| Tự phát lại lệnh chưa rõ kết quả | Khách hàng có thể nhận hai lần | Đối soát và tái sử dụng đúng định danh nghĩa vụ/lệnh |
| Đánh giá giảm thì tự tạo khoản thu hồi | Vượt thẩm quyền, mất dấu tranh chấp | Có luồng điều chỉnh và phê duyệt riêng |

## 13. Bài thực hành

Các bài tập là những ca độc lập. Không cộng hạn mức hay số tiền giữa các bài. Chỉ sử dụng quy tắc ghi trong từng đề; thiếu điều khoản thì nêu câu hỏi cần làm rõ thay vì tự bổ sung quy tắc.

### Bài 1. Chọn phiên bản và tránh cộng bao hàm

Một sản phẩm giả lập chốt bảng và số tiền bảo hiểm theo ngày tai nạn. Tại ngày tai nạn, số tiền bảo hiểm là 500 triệu đồng; khi nhận hồ sơ đã tăng thành 800 triệu nhưng không hồi tố. Bảng áp dụng có K-A là 12%, K-B là 40% thay thế hoàn toàn K-A cùng nhóm, còn K-C là 10% độc lập và được cộng với K-B. K-B và K-C đã được người có thẩm quyền duyệt. Tổng quyền lợi đã duyệt trước là 60 triệu đồng cho K-A, đã trả đủ 60 triệu, không có lệnh đang xử lý. Trần sự kiện là 300 triệu, quỹ dùng chung còn đủ 500 triệu cho ca này, không có trần dòng hay khấu trừ khác. Hãy lập kết quả gồm phiên bản cơ sở tính, các dòng được giữ/thay thế, tổng mới, phần tăng thêm và nghĩa vụ chưa trả.

<details>
<summary>Đáp án Bài 1 để tự đối chiếu</summary>

Chọn bảng và cơ sở 500 triệu tại ngày tai nạn, không dùng mức 800 triệu của lần thay đổi sau. Giữ K-B, K-C và đánh dấu K-A bị thay thế. Tổng mới là `(40% + 10%) × 500 = 250` triệu đồng. Không cộng thêm K-A. Phần tăng thêm và nghĩa vụ chưa trả đều là `250 - 60 = 190` triệu đồng trong bài này, vì số đã duyệt cũ đã trả hết. Hai con số bằng nhau do dữ kiện cụ thể, không phải luôn bằng nhau.

</details>

### Bài 2. Tổng đã duyệt khác tổng đã trả

Một sự kiện đã duyệt 90 triệu đồng, mới trả thành công 40 triệu. Sau bổ sung, tổng đủ điều kiện và được duyệt tăng lên 150 triệu. Chưa có lệnh thanh toán nào đang xử lý. Hỏi phần tăng thêm, nghĩa vụ còn chưa trả và sai số nếu lập thêm nghĩa vụ mới bằng 150 triệu?

<details>
<summary>Đáp án Bài 2 để tự đối chiếu</summary>

Phần tăng thêm là `150 - 90 = 60` triệu đồng. Nghĩa vụ chưa trả là `150 - 40 = 110` triệu đồng, gồm 50 triệu cũ và 60 triệu mới. Nếu cộng thêm 150 vào nghĩa vụ cũ 90 thì tổng bị ghi thành 240 triệu, cao hơn tổng đúng 90 triệu. Không được dùng 150 như một nghĩa vụ độc lập mới của cùng sự kiện.

</details>

### Bài 3. Trần theo dòng và trần sự kiện

Sản phẩm giả lập khác có số tiền bảo hiểm 600 triệu đồng. Hai dòng độc lập X và Y lần lượt là 20% và 30%. Dòng X có trần tiền 100 triệu; Y không có trần riêng. Điều khoản giả lập quy định áp trần từng dòng trước, sau đó cộng và áp trần sự kiện 250 triệu. Không có nghĩa vụ trước, quỹ kỳ còn 400 triệu, không có khấu trừ. Hỏi số được duyệt?

<details>
<summary>Đáp án Bài 3 để tự đối chiếu</summary>

X trước trần là 120 triệu, sau trần riêng là 100 triệu. Y là 180 triệu. Cộng sau trần dòng được 280 triệu; áp trần sự kiện còn 250 triệu. Quỹ kỳ còn 400 triệu nên không giảm thêm. Kết quả duyệt là 250 triệu, không phải 300 triệu và cũng không phải 280 triệu. Thứ tự này chỉ đúng vì đề đã quy định rõ.

</details>

### Bài 4. Hai hồ sơ dùng cùng phần còn lại

Quỹ hạn mức 300 triệu đồng đã có cam kết 260 triệu, trong đó 80 triệu chưa trả. Không còn giữ chỗ cũ. H1 và H2 đủ điều kiện trước hạn mức lần lượt 35 và 30 triệu. Theo chính sách giả lập đã phê duyệt, H1 được giữ chỗ trước H2. Hỏi phân bổ tối đa của hai hồ sơ và điều gì xảy ra khi H1 được duyệt?

<details>
<summary>Đáp án Bài 4 để tự đối chiếu</summary>

Khả dụng ban đầu là 40 triệu, không phải 120 triệu. H1 giữ chỗ 35; H2 chỉ còn khả năng giữ chỗ 5. Khi H1 được duyệt 35, chuyển giữ chỗ đó thành cam kết: cam kết thành 295, giữ chỗ H1 về 0, giữ chỗ H2 vẫn 5, khả dụng vẫn 0. Khoản 80 triệu chưa trả đã nằm trong cam kết 260 nên không trừ thêm lần nữa.

</details>

### Bài 5. Không đủ căn cứ về dòng và người nhận

Người nộp gửi bản chụp kết luận có tỷ lệ y khoa 35%, yêu cầu dùng số tiền bảo hiểm hiện tại. Tai nạn có thể xảy ra trước hoặc sau một lần thay đổi quyền lợi, chưa được xác minh. Người nộp là bên mua, còn người bị tai nạn là người khác. Hồ sơ có chỉ định người thụ hưởng tử vong nhưng chưa rõ quy định người nhận quyền lợi thương tật. Có thể tính và chuyển tiền ngay không? Nêu bốn nhóm việc cần làm rõ.

<details>
<summary>Đáp án Bài 5 để tự đối chiếu</summary>

Chưa đủ căn cứ để tính và trả. Cần làm rõ: thời điểm tai nạn để chọn phiên bản; bộ điều khoản và bảng áp dụng cùng ánh xạ chuyên môn hợp lệ; định danh sự kiện/lịch sử hồ sơ và các giới hạn liên quan; quyền nộp/đại diện và người có quyền nhận đúng khoản thương tật. Không tự dùng 35%, số tiền bảo hiểm hiện tại hoặc người thụ hưởng tử vong làm giá trị mặc định.

</details>

## 14. Câu hỏi tự kiểm tra

1. Một giấy giám định ghi 35% có đủ để tính quyền lợi bằng 35% số tiền bảo hiểm không?
2. Vì sao dòng thương tật lớn xuất hiện sau có thể không được cộng với dòng nhỏ đã duyệt trước?
3. Vì sao không được dùng số tiền bảo hiểm hiện tại cho mọi hồ sơ nhận hôm nay?
4. “Đã duyệt thêm” khác “còn chưa trả” như thế nào?
5. Tại sao hai hồ sơ khác mã vẫn có thể yêu cầu trùng một nghĩa vụ?
6. Một hồ sơ bổ sung không làm tăng tiền có nhất thiết là hồ sơ trùng không?
7. Vì sao trừ hạn mức chỉ theo số đã trả có thể làm vượt trần?
8. Khi người nộp hồ sơ là bên mua, có được mặc định họ là người nhận quyền lợi thương tật không?

<details>
<summary>Gợi ý trả lời</summary>

1. Không; cần biết hợp đồng sử dụng tỷ lệ/định nghĩa nào và có ánh xạ được chấp thuận.
2. Vì có thể cùng một hậu quả trong quan hệ bao hàm hoặc thuộc quy tắc thay thế; phải đọc bảng và chú thích.
3. Sự kiện có thể thuộc phiên bản khác; trước hết chọn phiên bản có hiệu lực tại sự kiện và áp dụng mốc tính của điều khoản đó.
4. Đã duyệt thêm so với tổng nghĩa vụ cũ; chưa trả so với tổng đã thanh toán thành công, còn phải xét lệnh đang xử lý.
5. Mã tiếp nhận không xác định duy nhất sự kiện và nghĩa vụ; gửi qua hai kênh vẫn có thể là cùng yêu cầu.
6. Không; có thể là bằng chứng mới hợp lệ nhưng không làm thay đổi tổng được duyệt.
7. Nghĩa vụ đã duyệt nhưng chưa trả vẫn có thể đang tiêu thụ cùng hạn mức và phải được kiểm soát theo quy tắc ghi nhận đã chốt.
8. Không; phải xác định quyền nhận của chính quyền lợi này và quyền đại diện nếu có.

</details>

## 15. Checklist nghiệm thu quyết định quyền lợi

- [ ] Đúng người được bảo hiểm, hợp đồng và quyền lợi bổ trợ.
- [ ] Phân biệt bên mua, người bị tai nạn, người nộp, người thụ hưởng và người nhận khoản này.
- [ ] Thời điểm tai nạn có căn cứ; không thay bằng ngày tạo hồ sơ.
- [ ] Đúng phiên bản hợp đồng/phụ lục có hiệu lực tại sự kiện.
- [ ] Đúng số tiền bảo hiểm và mốc lấy cơ sở tính theo phiên bản áp dụng.
- [ ] Đúng mã bảng, phiên bản và dòng tỷ lệ.
- [ ] Đủ điều kiện về phạm vi, định nghĩa, loại trừ và chứng cứ cần thiết.
- [ ] Không thay tỷ lệ hợp đồng bằng tỷ lệ y khoa khi chưa có căn cứ.
- [ ] Quan hệ độc lập, bao hàm, kết hợp đã được xử lý rõ.
- [ ] Tình trạng có trước hoặc tai nạn khác được đánh giá theo đúng quy tắc, không tự trừ tỷ lệ.
- [ ] Hồ sơ bổ sung liên kết sự kiện gốc, không tạo thêm trần sự kiện.
- [ ] Yêu cầu trùng được nhận diện theo nghĩa vụ, không chỉ theo mã hồ sơ.
- [ ] Trần dòng, nhóm, sự kiện, kỳ và toàn thời hạn được tách riêng.
- [ ] Khấu trừ chỉ áp dụng khi có căn cứ cho quyền lợi đang xét.
- [ ] Quỹ dùng chung có đúng phạm vi người, sản phẩm, quyền lợi và chu kỳ.
- [ ] Nghĩa vụ đã duyệt và giữ chỗ được kiểm soát để tránh phân bổ đồng thời vượt trần.
- [ ] Không trừ hai lần cùng khoản dưới dạng cam kết và đã trả.
- [ ] Tổng cũ, tổng mới, tăng thêm, đã trả và chưa trả đều khớp.
- [ ] Lệnh thanh toán chưa rõ kết quả đã được đối soát, không tự phát lại.
- [ ] Quyết định, người duyệt, căn cứ và lời giải thích có thể truy nguyên.

## 16. Tài liệu tham khảo

Hai bộ điều khoản chính thức và một nguồn văn bản pháp luật dưới đây dùng để kiểm chứng cách đọc hợp đồng, chủ thể và bảng quyền lợi; không ghép thành một bảng tỷ lệ chung. Các nguồn đều là phiên bản được nêu rõ, không phải khẳng định về sản phẩm đang bán mới hoặc pháp luật hiện hành:

1. **Prudential Việt Nam, Phú–Tâm An, V5_072020:** đối chiếu phần quyền lợi theo bảng và các giới hạn tại Điều 8.2–8.5. [Mở tài liệu chính thức](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/tai-lieu-bieu-mau/phu-tam-an-dieu-kien-dieu-khoan.pdf).
2. **Manulife Việt Nam, sản phẩm bổ trợ bảo hiểm tử vong và thương tật do tai nạn nâng cao – gia hạn hằng năm, tài liệu phê chuẩn năm 2017:** đối chiếu căn cứ thời điểm tính và người nhận tại Điều 2.7–2.9. [Mở tài liệu chính thức](https://www.manulife.com.vn/content/dam/insurance/vn/documents/ridders/bh-tu-vong-va-thuong-tat-do-tai-nan-gia-han-hang-nam.pdf).

3. **[Luật Kinh doanh bảo hiểm số 08/2022/QH15, bản ban hành năm 2022, toàn văn trên Cổng Thông tin điện tử Chính phủ](https://xaydungchinhsach.chinhphu.vn/toan-van-luat-kinh-doanh-bao-hiem-119240130070753445.htm):** tra cứu khoản 24–26 Điều 4 để phân biệt các chủ thể. Khi áp dụng thực tế phải kiểm tra sửa đổi và hiệu lực tương ứng, không dùng nguồn này làm bảng tỷ lệ thương tật.

Khi nhận một sản phẩm thực tế, hãy yêu cầu đúng bộ tài liệu đã áp dụng cho hợp đồng: điều khoản, bảng quyền lợi, phụ lục thay đổi, chứng nhận quyền lợi và quyết định nghiệp vụ có liên quan. Đọc chúng theo cùng chuỗi: **ai được bảo hiểm → sự kiện nào → phiên bản nào → dòng bảng nào → kết hợp ra sao → còn bao nhiêu hạn mức → đã có nghĩa vụ gì → trả cho ai**.

Điểm kết thúc của phân tích không phải một phép nhân phần trăm, mà là một quyết định có thể giải thích, tính lại và đối soát mà không làm mất quyền lợi hợp lệ hoặc trả lặp cùng nghĩa vụ.
