# Lịch sử chuyển trạng thái và căn cứ quyết định nghiệp vụ

> Một nhãn “đang hiệu lực” hoặc “đã xử lý” chỉ có ích khi biết nó nói về đối tượng nào, khoảng thời gian nào và dựa trên quyết định nào. Lịch sử tốt phải giải thích được cả điều hệ thống biết lúc xử lý lẫn kết luận hiện nay sau khi có thông tin mới, mà không sửa mất bằng chứng cũ hoặc chiếm hạn mức thêm một lần.

## Mục tiêu học tập

- Tách lịch sử xử lý hồ sơ, quyết định nghiệp vụ, phạm vi bảo hiểm và giao dịch tiền của cùng một quan hệ bảo hiểm.
- Xác định đúng bên mua, người được bảo hiểm, người thụ hưởng và tư cách của tác nhân thực hiện từng chuyển trạng thái.
- Phân biệt ngày sự kiện, ngày tác dụng, ngày quyết định, ngày tiếp nhận và ngày ghi nhận để trả lời đúng câu hỏi lịch sử.
- Thiết kế bản ghi chuyển trạng thái có nguồn, phiên bản, lý do, quyền quyết định và kết quả thực hiện có thể kiểm chứng.
- Xử lý hồ sơ bổ sung, yêu cầu trùng, sự kiện đến muộn và bản sửa mà không tạo lịch sử bảo hiểm giả.
- Nối kết luận theo phiên bản hợp đồng tại ngày sự kiện với sổ giữ, đã trả và số tiền còn khả dụng dùng chung.
- Viết tiêu chí nghiệm thu cho truy vấn lịch sử, thay quyết định, bàn giao và xử lý đồng thời.

## 1. Phạm vi: lịch sử phải giải thích được một quyết định bảo hiểm

Bài học tập trung vào lịch sử nghiệp vụ bảo hiểm, không trình bày lại kỹ thuật BA cơ bản, không chọn một kiến trúc lưu trữ bắt buộc. Một dự án có thể dùng bảng lịch sử, hồ sơ quyết định có phiên bản hoặc một nền tảng sự kiện; kết quả vẫn phải trả lời được những câu hỏi nghiệp vụ như:

- Tại sao quyền lợi H của Minh bị hiển thị chấm dứt hôm nay nhưng hồ sơ tổn thất tháng trước vẫn đang được chi trả?
- Tại sao yêu cầu thay đổi đã hoàn thành ở cổng dịch vụ nhưng quyền lợi tăng thêm chưa bắt đầu?
- Căn cứ nào cho phép thay kết luận của lần xét trước? Ai có quyền và ai đã tiếp nhận phần việc tiếp theo?
- Vì sao hai thông báo cùng nội dung không tạo hai lần giữ hạn mức?
- Nếu lấy lại báo cáo mà chuyên viên đã dùng hôm trước, kết quả có còn tái dựng được hay chỉ nhìn thấy dữ liệu mới nhất?

Không phải mọi dòng lịch sử đều là một thay đổi của hợp đồng. Tệp bổ sung được nhận, điều kiện được kiểm tra, lệnh được gửi và tiền được chuyển là các sự kiện khác nhau. Có thể có sự kiện quan trọng không làm đổi nhãn trạng thái, ví dụ nhận một bằng chứng mới khiến quyết định cũ cần được xem xét lại.

**Ranh giới sử dụng:** mọi mã hợp đồng, người, hạn mức, thời gian và quy tắc vận hành trong ví dụ, bảng quyết định, bài tập của tài liệu này đều là giả lập. Chúng không phải điều khoản của một doanh nghiệp bảo hiểm cụ thể. Với hồ sơ thật, phải xác định sản phẩm, bộ hợp đồng, pháp luật áp dụng và thẩm quyền tương ứng; không dùng bài học để tự hủy, khôi phục hoặc từ chối một quyền lợi.

Về căn cứ pháp lý Việt Nam, Điều 17–18 của Luật Kinh doanh bảo hiểm trong bản hợp nhất 31/VBHN-VPQH đề cập nội dung hợp đồng, thời điểm hiệu lực và bằng chứng giao kết. Điều 20 khoản 2 có các nghĩa vụ lưu trữ hồ sơ và bảo mật thông tin. Đây là cơ sở để truy về hồ sơ có thật, không phải quy định bắt buộc một mô hình cơ sở dữ liệu hay một thời hạn lưu lịch sử duy nhất. [Nguồn chính thức, Điều 17–20](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/30/469116-1774605511_v1_1774865125_signed.pdf#page=11).

## 2. Bốn lịch sử khác nhau dưới cùng một số hợp đồng

### 2.1 Đừng gộp thành một cột trạng thái

| Lớp lịch sử | Đơn vị được theo dõi | Ví dụ chuyển trạng thái | Không được tự suy ra |
|---|---|---|---|
| Xử lý yêu cầu | Một ý định tham gia, thay đổi, khôi phục hoặc yêu cầu quyền lợi | Đã nhận → chờ bổ sung → đủ để xét → kết thúc xử lý | Hợp đồng đã bắt đầu hoặc đã chấm dứt |
| Quyết định nghiệp vụ | Một quyết định có phạm vi và bộ căn cứ | Dự thảo → được duyệt → bị thay thế bằng quyết định khác | Quyết định đã được thực hiện ở hệ thống nguồn |
| Trách nhiệm bảo hiểm | Hợp đồng, phần tham gia, người/quyền lợi và khoảng tác dụng | Chưa bắt đầu → có trách nhiệm → chấm dứt đúng phạm vi | Mọi sự kiện trước hoặc sau đều được trả tiền |
| Thực hiện và tiền | Lệnh, khoản giữ, giao dịch chi/thu/hoàn | Chờ ghi → nguồn xác nhận giữ → chuyển sang đã trả | Thay đổi điều khoản hoặc người có quyền nhận tiền |

“Hồ sơ hoàn thành” có thể chỉ nghĩa là đã nhận đủ tài liệu và chuyển cho bộ phận có thẩm quyền. “Quyết định đã duyệt” có thể còn chờ bên mua chấp thuận một phương án sửa đổi. “Đã chi” không có nghĩa sổ hợp đồng đã cập nhật đúng; cần bằng chứng từ nguồn quản lý giao dịch.

### 2.2 Đúng cấp độ trước khi đọc chuỗi

Một hợp đồng gia đình có quyền lợi tử vong D cho Minh, quyền lợi sức khỏe H cho Minh và quyền lợi H cho một người phụ thuộc. Chấm dứt H của Minh không mặc nhiên chấm dứt D hay phần tham gia của người phụ thuộc.

Khóa nghiệp vụ của lịch sử nên đủ để phân biệt tối thiểu:

- Hợp đồng gốc và kỳ bảo hiểm.
- Người hoặc tài sản được bảo hiểm bằng định danh ổn định, không chỉ tên hiển thị.
- Phần tham gia, quyền lợi và lớp tăng thêm nếu sản phẩm có.
- Hồ sơ yêu cầu và ý định nghiệp vụ, bao gồm các lần gửi lại.
- Hạn mức hoặc sổ tiền dùng chung theo đúng phạm vi cấu hình.

Không dùng một số giấy chứng nhận vừa cấp lại như thể đó là một trách nhiệm bảo hiểm hoàn toàn mới. Lịch sử chứng từ phải liên kết tới phần tham gia cũ nếu chỉ thay bản thể hiện.

## 3. Đúng chủ thể, đúng quyền và đúng tư cách ở từng thời điểm

Bên mua, người được bảo hiểm và người thụ hưởng có thể là ba người khác nhau. Cùng một người cũng có thể giữ nhiều vai trò, nhưng không vì thế được bỏ thông tin vai trò khỏi bằng chứng.

| Chủ thể/tác nhân | Điều cần chứng minh trong lịch sử | Cách ghi dễ gây sai |
|---|---|---|
| Bên mua | Tư cách yêu cầu và nội dung phản hồi trong phạm vi được quyền | “Khách hàng đồng ý” nhưng không rõ ai đồng ý điều gì |
| Người được bảo hiểm | Đúng đối tượng và sự đồng ý cần thiết của người đó theo tình huống | Dùng chữ ký bên mua để thay mọi xác nhận của người được bảo hiểm |
| Người thụ hưởng | Phiên bản chỉ định, phạm vi quyền lợi và tư cách nhận nếu phát sinh | Coi người thụ hưởng là người được quyền đổi toàn hợp đồng |
| Người đại diện | Căn cứ đại diện, phạm vi và thời gian có giá trị | Chỉ lưu một ảnh giấy ủy quyền nhưng không gắn lần sử dụng |
| Chuyên viên quyết định | Quyền theo sản phẩm, mức trách nhiệm và loại giao dịch lúc chốt | Lấy chức danh hiện tại để suy quyền của quyết định năm trước |
| Người ghi/chuyển kết quả | Quyền thực hiện hành động riêng, bộ nguồn và kết quả nguồn | Coi quyền lập dự thảo là quyền duyệt hoặc gửi |
| Hệ thống tự động | Danh tính dịch vụ, bộ quy tắc và phạm vi được giao quyền | Ghi tác nhân “SYSTEM” cho mọi sự kiện mà không biết quy tắc nào |

Có hai kiểm tra thời gian khác nhau:

1. **Kiểm tra lịch sử:** người đã quyết định tại thời điểm cũ có quyền khi đó hay không? Việc họ chuyển công tác hôm nay không tự xóa hiệu lực của quyết định hợp lệ trước đây.
2. **Kiểm tra hành động mới:** người đang sửa, chuyển hoặc ghi khoản giữ hôm nay có quyền tại lần hành động mới hay không? Có quyền hôm trước không đủ để dùng quyền đã bị thu hồi hôm nay.

Một phát hiện về quyền phải được xử lý theo phạm vi: nghi vấn một tác nhân không có quyền gửi chưa tự chứng minh quyết định thẩm định sai hoặc toàn bộ hợp đồng vô hiệu. Lịch sử phải ghi rõ việc gì đang được xác minh, không biến một cờ kỹ thuật thành phán quyết pháp lý.

## 4. Sáu loại thời gian và hai câu hỏi lịch sử

### 4.1 Các mốc cần tách

| Mốc | Câu hỏi mà mốc trả lời | Ví dụ |
|---|---|---|
| Ngày sự kiện bảo hiểm | Điều gì xảy ra, khi nào, để chọn phạm vi và điều kiện? | Tai nạn lúc 10:00 ngày 30/04 |
| Thời điểm tác dụng | Từ khi nào quyết định/điều khoản áp dụng đúng phạm vi? | Phụ lục H/v2 tác dụng 00:00 ngày 01/05 |
| Thời điểm quyết định | Khi nào người có quyền chốt nội dung? | Duyệt phụ lục ngày 28/04 |
| Thời điểm tiếp nhận nguồn | Khi nào kênh/hệ thống được chỉ định thực sự nhận thông tin? | Hệ thống nguồn nhận phản hồi ngày 29/04 |
| Thời điểm ghi nhận tại hệ thống đang xem | Khi nào bản ghi trở thành dữ liệu đã biết ở đây? | Đồng bộ phụ lục vào ngày 03/05 |
| Thời điểm thực hiện/nguồn xác nhận | Khi nào chuyển đổi hoặc giao dịch đã được nguồn xác nhận? | Sổ hạn mức xác nhận giữ lúc 09:05 ngày 04/05 |

Mỗi mốc cần nguồn thời gian và múi giờ. Trường chỉ có ngày không nên được tự nâng thành một giờ chính xác. Khi quy tắc tính theo ngày, phải nêu cách áp dụng ngày biên; khi theo thời điểm, phải nêu giờ và múi giờ tương ứng.

### 4.2 Câu hỏi A: tại lúc đó, hệ thống biết gì?

Ví dụ: “Lúc 18:00 ngày 02/05, màn hình vận hành đã biết H/v2 chưa?” Câu trả lời lấy các nguồn đã được ghi nhận vào mốc đó. Nếu H/v2 chỉ được đồng bộ ngày 03/05, báo cáo tái dựng góc nhìn ngày 02/05 không được âm thầm chứa H/v2.

Điều này không tự chứng minh báo cáo cũ là kết luận cuối đúng về trách nhiệm bảo hiểm. Nó chỉ giải thích đầu vào mà người xử lý đã có, phục vụ điều tra, đối soát hoặc đánh giá chất lượng xử lý.

### 4.3 Câu hỏi B: hiện nay xác định phạm vi nào cho sự kiện quá khứ?

Ví dụ: “Theo bộ căn cứ đã được kiểm chứng hiện nay, sự kiện ngày 02/05 thuộc H/v1 hay H/v2?” Câu trả lời phải dùng khoảng tác dụng đã được xác định có căn cứ, đồng thời nêu quyết định xác minh nào cho phép dùng nguồn được ghi nhận muộn.

**Ghi nhận muộn không phải là quyền tự ghi lùi ngày.** Có thể tồn tại một thỏa thuận hợp lệ từ trước nhưng tích hợp vào hệ thống chậm; cũng có thể chỉ có yêu cầu chưa được chấp thuận. Hai trường hợp không được coi như nhau. Khi căn cứ hiệu lực còn tranh chấp, đầu ra là phần đã biết và phần cần xác minh, không tự chọn ngày có lợi cho một bên.

Một màn hình lịch sử tốt cho phép chọn rõ “góc nhìn đã biết tại ngày” hoặc “kết luận hiện nay cho ngày sự kiện”. Không đặt hai kết quả khác nhau dưới cùng nhãn “trạng thái ngày 02/05” mà không giải thích.

## 5. Bản ghi chuyển trạng thái: từ lý do đến kết quả thật

### 5.1 Bộ dữ liệu nghiệp vụ tối thiểu

| Nhóm | Dữ liệu phải truy nguyên được | Ý nghĩa |
|---|---|---|
| Định danh | Mã chuyển, hợp đồng/phần tham gia, người/quyền lợi, kỳ | Không nối sự kiện đúng vào sai người |
| Trục trạng thái | Loại đối tượng, trạng thái trước/sau, phạm vi tác động | Không nhầm thay đổi hồ sơ với thay đổi trách nhiệm |
| Thời gian | Các mốc thích hợp ở mục 4 và nguồn của chúng | Tái dựng được cả tác dụng và thời điểm đã biết |
| Nguyên nhân | Mã lý do có phiên bản, diễn giải theo dữ kiện | Không dùng mã “khác” không thể giải thích |
| Căn cứ | Quyết định, điều khoản/phụ lục, bộ chứng cứ và phiên bản | Không chỉ liên kết tới tệp mới nhất |
| Quyền | Người yêu cầu, người duyệt, người ghi/chuyển và căn cứ quyền | Phân biệt đề nghị với phê duyệt và thực hiện |
| Quan hệ | Lần gửi, ý định, bản bổ sung, bản sửa/thay thế/đảo tương ứng | Kiểm soát trùng và không xóa lịch sử |
| Nguồn/kết quả | Mã nguồn, mã giao dịch, trạng thái xác nhận, lỗi hoặc kết quả một phần | Không đánh dấu thành công từ việc đã gửi |
| Ảnh hưởng | Quyền lợi/hồ sơ/ledger liên quan, việc phải xem xét lại | Biết quyết định mới có ảnh hưởng đến đâu |
| Truy vấn | Bộ phiên bản và mốc được dùng để trả lời, thời điểm dựng kết quả | Không nhầm bản xem với bản nguồn đã chốt |

Không phải mọi trường đều là cột bắt buộc trên một bảng. Điều bắt buộc về mặt nghiệm thu là truy ra được các thông tin đã cam kết theo đúng phạm vi, không tự điền những mốc không có nguồn.

### 5.2 Lý do có thể giải thích phải có chuỗi căn cứ

Thay vì chỉ ghi “tạm dừng do thiếu phí”, một bản ghi cần chỉ ra:

- Nghĩa vụ phí nào, kỳ nào, phiên bản nào được xét.
- Khoản thu, phân bổ và điều chỉnh nào đã được kiểm chứng.
- Điều kiện hợp đồng/quy định nào được áp dụng và điểm còn mở.
- Ai được quyền chốt kết quả, kết quả tác dụng đối với phần nào.
- Những yêu cầu quyền lợi lịch sử nào không được quyết định chỉ từ nhãn hiện tại.

Lý do không nhất thiết chứa toàn bộ thông tin tài chính hoặc sức khỏe trong một ô văn bản. Có thể lưu mô tả đủ dùng và tham chiếu có kiểm soát tới nguồn; người không có quyền xem nội dung chi tiết vẫn có thể biết “căn cứ đang chờ xác minh”, thay vì nhìn thấy dữ liệu nhạy cảm.

### 5.3 Bản ghi thất bại cũng quan trọng nhưng không phải lịch sử thành công

Một lệnh ghi quyền lợi bị từ chối do nền đã thay đổi cần được lưu với kết quả thất bại/chưa thực hiện. Không đặt trạng thái đích vào dòng thời gian hiệu lực như thể lệnh đã thành công.

Nếu nguồn đã ghi nhưng phản hồi bị mất, trạng thái thực hiện là chưa rõ tại bên gửi. Cần đối soát theo mã ý định/giao dịch trước khi thử lại. “Không nhận ACK” không đồng nghĩa “chưa ghi” và cũng không đủ để khẳng định “đã ghi”.

## 6. Bằng chứng có phiên bản, bản sửa và quyết định thay thế

### 6.1 Ba việc không được dùng chung một nút sửa

| Tình huống | Cách xử lý được đề xuất | Lịch sử cần giữ |
|---|---|---|
| Sửa lỗi nhập/trích xuất | Ghi bản sửa liên kết bản gốc, nguồn và người xác minh | Giá trị đã nhập, giá trị sửa, ai sửa, khi nào và vì sao |
| Bổ sung dữ kiện | Nhận bản bằng chứng mới, đánh giá ảnh hưởng rồi cập nhật kết luận nếu có quyền | Lần nhận và phạm vi nội dung mới; không coi tự động là sự kiện mới |
| Thay quyết định nghiệp vụ | Có quyết định mới với căn cứ, quyền và thời điểm tác dụng rõ | Quyết định cũ, quan hệ thay thế, phạm vi còn áp dụng và kết quả thực hiện mới |

Một tệp bị sửa nội dung nhưng giữ nguyên tên không còn là cùng bộ chứng cứ đã đọc. Một quyết định mới có thể giữ nguyên trạng thái “đủ điều kiện” nhưng thay mức được chi hoặc căn cứ. Vì thế chỉ so trước/sau bằng nhãn trạng thái là chưa đủ.

### 6.2 Không xóa điều đã biết để tạo vẻ nhất quán

Khi bản nguồn được sửa, cần bảo toàn khả năng trả lời:

- Lần xét cũ đã dùng nguồn nào và đã ra kết quả gì?
- Bản sửa xác nhận điều gì, từ thời điểm nào và ai chịu trách nhiệm?
- Kết quả cũ còn được dùng cho mục đích nào, mục đích nào phải dừng?
- Tác vụ tiếp theo đã được chặn hay mới gửi yêu cầu chặn?
- Có khoản giữ hoặc khoản trả phải đánh giá lại không; ai được quyền phê duyệt việc đó?

Việc thay quyết định không tự đảo giao dịch đã trả. Nếu cần điều chỉnh tiền, phải có quy trình và quyền riêng, liên kết tới giao dịch gốc. Cũng không được tự động giải phóng mọi khoản giữ chỉ vì người dùng sửa phần mô tả của quyết định.

### 6.3 Hợp đồng hiệu lực tại ngày sự kiện khác phiên bản màn hình

Một phụ lục ngày 01/05 có thể tác động một quyền lợi, không tác động toàn bộ hợp đồng. Khi xét sự kiện ngày 30/04, không lấy mức mới của quyền lợi đó chỉ vì màn hình hôm nay hiển thị mức mới nhất.

Ngược lại, phần chứng từ được cấp lại ngày 10/05 do sai tên không mặc nhiên dời ngày bắt đầu bảo hiểm. Cần biết thay đổi là bản thể hiện, sửa dữ liệu gốc hay sửa nội dung bảo hiểm đã được các bên chấp thuận. Mỗi loại cần dòng lịch sử khác nhau.

## 7. Luồng từ sự kiện đến lịch sử có thể sử dụng

```mermaid
flowchart TD
    A["Nhận sự kiện hoặc bản bổ sung"] --> B["Xác định hợp đồng, người, quyền lợi và ý định"]
    B --> C{"Đúng nguồn, đúng quyền và không phải gửi trùng?"}
    C -->|"Chưa"| D["Làm rõ hoặc nối lần gửi vào ý định đã có"]
    C -->|"Đúng"| E["Khóa bộ căn cứ, phiên bản và các mốc thời gian"]
    E --> F["Đánh giá thay đổi trên từng trục trạng thái"]
    F --> G["Xác định tác động tới sự kiện cũ và sổ hạn mức"]
    G --> H{"Đủ thẩm quyền và nền vẫn hợp lệ khi chốt?"}
    H -->|"Không"| I["Giữ lịch sử, chặn hành động mới và chuyển đúng tuyến"]
    H -->|"Có"| J["Ghi quyết định và lệnh thực hiện có liên kết"]
    J --> K["Đối soát kết quả nguồn theo mã ý định"]
    K --> L["Cập nhật góc nhìn lịch sử và bàn giao đúng phạm vi"]
    L --> M["Theo dõi phần còn mở, không suy thành đã trả hoặc đã nhận"]
```

Luồng này không có nghĩa BA phải bắt toàn bộ hệ thống cùng dùng một giao dịch kỹ thuật. BA phải đặc tả điều kiện để không công bố một kết quả nghiệp vụ nửa vời là đã hoàn thành và để có đường xử lý phần đã thành công.

Ví dụ, quyết định đã ghi thành công nhưng chưa có biên nhận chuyển quyền lợi thì phải hiển thị hai kết quả riêng. Không phát lại lệnh ghi quyết định chỉ để sửa lỗi gửi biên nhận. Nếu khoản giữ đã tồn tại, thử lại phải tìm đúng khoản giữ đó trước khi phát sinh ý định mới.

## 8. Hồ sơ bổ sung, trùng và sự kiện đến không theo thứ tự

### 8.1 Phân biệt bốn loại trùng

1. **Trùng vận chuyển:** cùng thông điệp nguồn đến hai lần. Giữ dấu lần nhận nhưng không chạy lại tác động tiền.
2. **Trùng yêu cầu:** người dùng bấm gửi nhiều lần cho cùng ý định. Nối vào yêu cầu chính sau khi kiểm chứng, không mặc nhiên xóa vì trùng tên.
3. **Trùng bằng chứng:** cùng hóa đơn được bổ sung vào một hồ sơ hoặc nhiều hồ sơ. Cần kiểm chứng danh tính chứng từ và khoản đã được dùng; không chỉ so tên tệp.
4. **Nhiều yêu cầu hợp lệ:** hai sự kiện khác nhau hoặc hai quyền lợi khác nhau của cùng người. Không gộp chỉ vì cùng số hợp đồng.

Khóa chống trùng thông điệp không đủ để chứng minh hai hồ sơ là cùng sự kiện bảo hiểm. Ngược lại, hai thông điệp có mã khác vẫn có thể là hai lần gửi cho cùng một ý định.

### 8.2 Đến muộn không có nghĩa phải xếp đè lên cuối về tác dụng

Một sự kiện nguồn ngày 01/05 chỉ được nhận ngày 03/05 cần được đặt vào cả hai thứ tự:

- Thứ tự nhận để giải thích hệ thống đã biết gì và đã xử lý theo đầu vào nào.
- Quan hệ tác dụng/nguyên nhân để xác định nó thay đổi phạm vi từ đâu, nếu căn cứ cho phép.

Không chỉ lấy thông điệp đến cuối làm giá trị thắng. Nếu nhận quyết định chấm dứt trước bản kích hoạt do đường truyền khác nhau, hệ thống phải nhận diện thiếu mắt xích và đối soát, không dựng một dòng thời gian không thể xảy ra hoặc tự kích hoạt lại khi thông điệp cũ đến sau.

### 8.3 Bổ sung không tự biến thành một hồ sơ mới

Bổ sung chi phí cho sự kiện A cần liên kết tới A và bản trước. Nếu số được duyệt tăng từ 60 lên 75, tác động tăng khoản giữ, nếu đủ điều kiện và còn khả dụng, là 15; không giữ thêm 75 bên cạnh 60. Nếu kết quả vẫn 60 do giới hạn đã chạm, ghi nhận việc nhận và xét bổ sung nhưng không thay số tiền chỉ để thể hiện “đã xử lý”.

Khi tài liệu không thuộc hồ sơ đang mở, phải chặn gắn sai hoặc đưa ra tuyến làm rõ. Không tạo một kết luận gian dối chỉ từ việc nguồn gửi nhầm hồ sơ.

## 9. Sổ hạn mức: lịch sử quyền lợi không thay thế lịch sử tiền

Để tính tiền còn khả dụng, phải biết đơn vị dùng chung: người/quyền lợi/năm, một nhóm gia đình, một hợp đồng gốc hoặc một sự kiện theo cấu hình sản phẩm. Không sao chép số “còn lại” ra từng hồ sơ như các ngân sách độc lập.

Với ví dụ giả lập có hạn mức năm không thay đổi:

```text
Khả dụng = Hạn mức năm áp dụng − Số đã trả có hiệu lực − Số đang giữ có hiệu lực
```

Đây không phải công thức áp dụng cho mọi sản phẩm. Một khoản hoàn, thu hồi hoặc đảo giao dịch chỉ tăng lại khả dụng khi quy tắc và quyết định có thẩm quyền cho phép nguồn ghi nhận tác động đó. Nhiều sản phẩm có thêm giới hạn phụ, khấu trừ, đồng chi trả, lớp tăng hoặc giới hạn theo sự kiện cần được kiểm tra riêng.

Các yêu cầu nghiệm thu quan trọng:

- Lịch sử bảo hiểm chọn điều khoản đúng ngày sự kiện; sổ tiền xác nhận số đang sử dụng tại lúc ghi giữ hoặc trả.
- Bản đọc sổ có revision; nếu hai người cùng xét một số còn lại, chỉ được chốt khi nền vẫn đúng hoặc được nguồn tính lại an toàn.
- Chuyển khoản giữ 75 thành đã trả 75 không làm tổng sử dụng tăng thành 150.
- Khi cập nhật khoản giữ từ 75 xuống 65, chỉ giải phóng 10 theo quyết định đúng phạm vi, không xóa mọi lịch sử của khoản giữ cũ.
- Hiển thị “đã duyệt” khác “đã giữ”; có đủ phạm vi chưa tự có đủ số tiền năm còn lại.
- Thay hợp đồng hiện tại không được tự sửa danh tính sự kiện hoặc xóa khoản đã trả của quá khứ.

Hồ sơ đã kết thúc xử lý có thể vẫn liên quan một giao dịch đối soát còn mở. Hợp đồng hiện tại chấm dứt có thể vẫn có các yêu cầu cho sự kiện trước mốc chấm dứt cần được xét theo căn cứ thích hợp, không từ chối chỉ từ nhãn hiện tại. Điều 26–27 của luật nêu các trường hợp và hệ quả chấm dứt; áp dụng thực tế phải xác định đúng trường hợp, không suy một quy tắc chung từ mọi dòng “chấm dứt”. [Nguồn chính thức, Điều 26–27](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/30/469116-1774605511_v1_1774865125_signed.pdf#page=17).

## 10. Ví dụ hoàn chỉnh: hiện tại đã chấm dứt, hai hồ sơ cũ vẫn khác trạng thái tiền

### 10.1 Bộ dữ kiện giả lập và phạm vi đã được xác minh

Bộ hợp đồng `POL-H125` có Lan là bên mua, Minh là người được bảo hiểm của D và H. Phương là người thụ hưởng quyền lợi tử vong D; không được vì vậy suy Phương có quyền nhận tiền hoàn chi phí H. Theo điều khoản giả lập `PAY-H/1`, khoản hoàn chi phí H của case trả cho Minh; tư cách và đích nhận đã được kiểm chứng riêng.

| Thành phần | Dữ kiện đã cho |
|---|---|
| Quyền lợi D | Đang có trách nhiệm; không bị thay đổi trong case này |
| H/v1 | Tác dụng từ 00:00 ngày 01/02/2027; giới hạn mỗi sự kiện 100 triệu; khấu trừ mỗi sự kiện 2 triệu |
| H/v2 | Phụ lục hợp lệ tăng giới hạn mỗi sự kiện lên 160 triệu từ 00:00 ngày 01/05/2027; khấu trừ vẫn 2 triệu |
| Hạn mức năm dùng chung H | 300 triệu cho Minh trong kỳ 01/02/2027–31/01/2028; không đặt lại khi H/v2 bắt đầu |
| Nguồn hiệu lực H/v2 | DEC-H2 ngày 28/04, ACC-H2 ngày 29/04, GATE-H2 ngày 30/04 và TERM-H/2 đã được đơn vị có thẩm quyền kiểm chứng |
| Ghi nhận muộn | Phụ lục H/v2 được hệ thống đang xem ghi nhận ngày 03/05; không phải người nhập tự chọn ngày lùi |
| Hồ sơ A | Sự kiện 30/04 lúc 10:00, chi phí đủ điều kiện ban đầu 120 triệu; bổ sung sau nâng tổng lên 135 triệu |
| Hồ sơ B | Sự kiện 02/05 lúc 09:00, chi phí đủ điều kiện ban đầu 112 triệu; bổ sung sau nâng tổng lên 127 triệu |
| Các điều kiện khác | Đúng người, phạm vi sự kiện, chứng từ, điều kiện chờ và loại trừ của A/B đã được chuyên viên có quyền xác minh là đạt trong case; không suy diễn y khoa |
| Sổ đầu | LEDGER-H/r10 đã trả 20 triệu cho sự kiện trước, chưa có khoản giữ khác |
| Chấm dứt H | TERM-H3 và xác nhận hợp lệ của các bên chỉ tác động H từ 00:00 ngày 15/05; ghi nhận 09/05; không tác động D |
| Ngày bàn giao cuối | 16/05/2027, sau mốc chấm dứt H |

Thời điểm tác dụng của H/v2 và TERM-H3 là dữ kiện đã được kiểm chứng trong kịch bản. Không dùng ví dụ để kết luận rằng mọi phụ lục hoặc yêu cầu chấm dứt đều được ghi nhận có tác dụng từ một ngày trước ngày nhập.

### 10.2 Hai góc nhìn lịch sử không được trộn

| Câu hỏi | Bộ đầu vào thích hợp | Kết quả có giới hạn rõ |
|---|---|---|
| Hệ thống đang xem đã biết gì lúc 18:00 ngày 02/05? | Chỉ nguồn đã được hệ thống này ghi nhận trước mốc đó | Chỉ có H/v1; báo cáo góc nhìn đã biết chưa phản ánh phụ lục H/v2 |
| Theo căn cứ hiện nay, A thuộc phiên bản nào? | Sự kiện 30/04 và khoảng tác dụng đã xác minh | H/v1, giới hạn sự kiện 100 triệu |
| Theo căn cứ hiện nay, B thuộc phiên bản nào? | Sự kiện 02/05 và H/v2 được xác minh dù nhập muộn | H/v2, giới hạn sự kiện 160 triệu |
| Ngày 16/05, H hiện tại có trách nhiệm cho sự kiện mới không? | TERM-H3 và khoảng tác dụng chấm dứt chỉ của H | H đã chấm dứt theo kịch bản; không lấy D đang có trách nhiệm để bật lại H |
| Ngày 16/05, có bỏ A/B chỉ vì H hiện tại chấm dứt không? | Ngày A/B, phiên bản áp dụng, kết luận và sổ tiền riêng | Không; giữ các kết luận đã được kiểm chứng và tiếp tục phần thực hiện còn mở |

Báo cáo góc nhìn ngày 02/05 được giữ để giải thích việc chậm đồng bộ. Báo cáo hiện tại không được giả vờ rằng dữ liệu H/v2 đã có sẵn ở hệ thống này ngày 02/05; cũng không được bỏ H/v2 chỉ vì nó đến muộn sau sự kiện B.

### 10.3 Tính tiền và diễn biến sổ dùng chung

Quy tắc tính giả lập: số được xét cho một sự kiện bằng chi phí đủ điều kiện trừ khấu trừ 2 triệu, không âm, rồi giới hạn bởi trần mỗi sự kiện của phiên bản áp dụng. Sau đó kiểm tra khả dụng của sổ năm dùng chung.

- A lần đầu: `min(120 − 2, 100) = 100` triệu, không phải 118 hay 160.
- A sau bổ sung: `min(135 − 2, 100) = 100` triệu; không phát sinh tiền tăng vì vẫn chạm trần cũ.
- B lần đầu: `min(112 − 2, 160) = 110` triệu.
- B sau bổ sung: `min(127 − 2, 160) = 125` triệu; chênh tăng cần ghi giữ là 15 triệu, không phải 125 triệu mới.

| Bước đã được nguồn xác nhận | Revision sau bước | Đã trả | Giữ A | Giữ B | Khả dụng năm | Bằng chứng |
|---|---|---:|---:|---:|---:|---|
| Nền trước A/B | r10 | 20 | 0 | 0 | 280 | LEDGER-H/r10 |
| Giữ A theo A-DEC/1 | r11 | 20 | 100 | 0 | 180 | HOLD-A/1 |
| Nhận lại cùng ý định A | r11 không đổi | 20 | 100 | 0 | 180 | DUP-A/1 nối về A-REQ/1 |
| Giữ B theo B-DEC/1 | r12 | 20 | 100 | 110 | 70 | HOLD-B/1 |
| Xét bổ sung A theo A-DEC/2, số vẫn 100 | r12 không đổi về tiền | 20 | 100 | 110 | 70 | A-SUP/2, A-DEC/2, NO-DELTA-A/2 |
| Tăng giữ B theo B-DEC/2 | r13 | 20 | 100 | 125 | 55 | HOLD-B/2 thay số của HOLD-B/1, tăng 15 |
| Trả A, chuyển từ giữ sang đã trả | r14 | 120 | 0 | 125 | 55 | PAY-A/1 xác nhận 100, HOLD-A/1 đã chuyển |

Đơn vị trong bảng là triệu đồng. Bản B-DEC/2 giữ nguyên liên kết ý định, không tạo thêm một khoản giữ 125 cạnh khoản 110. Nguồn từ chối một lần thử cùng nền r12 đến sau khi r13 đã ghi; bên gửi đối soát thấy HOLD-B/2 đã tồn tại, không ghi thêm 15.

Tại ngày bàn giao 16/05, B chưa có bằng chứng đã trả. Không được tự thêm dòng PAY-B chỉ để làm case “đóng hết”. Khả dụng 55 triệu là trạng thái ngân sách đã ghi, không có nghĩa người mua còn được phát sinh sự kiện mới của H sau ngày chấm dứt.

### 10.4 Dòng thời gian quyết định và thực hiện

| Mốc | Trục bị tác động | Điều thực sự đã xảy ra |
|---|---|---|
| 28–30/04 | Quyết định/điều kiện phụ lục | DEC-H2, ACC-H2 và GATE-H2 hoàn thành theo quyền; căn cứ TERM-H/2 đã xác minh |
| 01/05, 00:00 | Phạm vi H | H/v2 bắt đầu theo căn cứ case, không đặt lại năm hạn mức |
| 03/05, 08:30 | Nhận/ghi dữ liệu | Hệ thống đang xem nhận phụ lục; bắt đầu hiển thị H/v2 với cả ngày tác dụng và ngày nhập |
| 04/05, 09:05 | Quyền lợi/ledger | HOLD-A/1 được nguồn xác nhận tại r11 |
| 04/05, 10:05 | Quyền lợi/ledger | HOLD-B/1 được nguồn xác nhận tại r12 |
| 05/05 | Bổ sung A/quyết định | A-SUP/2 được kiểm chứng; A-DEC/2 thay kết luận chi phí, số vẫn 100; giữ nguyên sử dụng tiền |
| 06/05 | Bổ sung B/ledger | B-DEC/2 duyệt 125; tăng giữ 15, r13; một lần thử trùng/nền cũ bị chặn |
| 07/05 | Thanh toán A | Nguồn xác nhận PAY-A/1 thành công 100; r14; không vừa giữ 100 vừa đã trả thêm 100 |
| 09/05 | Quyết định/ghi lịch H | TERM-H3 được ghi với mốc tác dụng 15/05; trước mốc đó không hiển thị H đã chấm dứt hiện tại |
| 15/05, 00:00 | Trách nhiệm hiện tại H | H chuyển sang chấm dứt đúng phạm vi; D không đổi; không giải phóng HOLD-B/2 tự động |
| 16/05, 10:20 | Nghiệm thu/bàn giao | OPS-H ghi HANDOFF-H125/01; CLM-07 xác nhận tiếp nhận bằng RCPT-H125/01 cho đúng gói |

Quyền theo `AUTH-H/4` trong case: OPS-H được nghiệm thu và chuyển lịch sử; UW-H2 có quyền quyết định phụ lục; CLM-H có quyền duyệt A/B và đề nghị giữ; PAY-H có quyền gửi lệnh trả; CLM-07 có quyền tiếp nhận phần B còn mở. Không tác nhân nào dùng quyền xem lịch sử để tự đổi TERM-H3 hoặc giao dịch PAY-A/1.

### 10.5 Ba quyết định thiết kế và lý do

**Quyết định 1: lưu hai góc nhìn thời gian, không sửa báo cáo cũ.** Nhập phụ lục muộn làm thay kết luận hiện nay cho B nhưng không làm biến mất sự cố đồng bộ. Điều này bảo toàn cả việc xem xét trách nhiệm và việc kiểm tra vì sao chuyên viên đã nhìn thấy H/v1 lúc trước.

**Quyết định 2: tách kết luận nội dung khỏi tác động tiền.** A-DEC/2 có dữ kiện mới nhưng không tăng tiền; B-DEC/2 tăng tiền đúng 15. Trạng thái “đã bổ sung” không được dùng làm công tắc phát lệnh giữ mới nguyên số.

**Quyết định 3: giữ trách nhiệm lịch sử của từng quyền lợi khi trạng thái hiện tại đổi.** TERM-H3 chỉ chấm dứt H cho khoảng sau mốc đã xác định. A đã trả, B đang giữ và D đang có trách nhiệm là các sự thật khác nhau cần cùng tồn tại, không ép về một nhãn hợp đồng duy nhất.

### 10.6 Bản bàn giao đã hoàn chỉnh

Các mã bằng chứng dưới đây là dữ kiện được cho trong case học tập, không phải bằng chứng có thật ngoài đời hoặc giá trị tự suy từ tên trường.

| Thành phần HANDOFF-H125/01 | Giá trị và kết luận đã xác định |
|---|---|
| Phạm vi | POL-H125, Minh, quyền lợi H, kỳ 01/02/2027–31/01/2028; D ngoài phạm vi thay đổi |
| Ngày chốt | 16/05/2027 10:20, múi giờ Asia/Ho_Chi_Minh |
| Lịch hợp đồng | H/v1 trước 01/05; H/v2 từ 01/05 đến trước 15/05; TERM-H3 chấm dứt H từ 15/05 |
| Lịch đã biết | H/v2 được hệ thống đang xem ghi ngày 03/05; góc nhìn trước đó chỉ có v1; nguyên nhân chậm đồng bộ được gắn INCIDENT-SYNC/1 |
| A | Sự kiện 30/04; A-DEC/2 xác nhận trần v1 là 100; PAY-A/1 đã trả 100, không có khoản giữ A còn hiệu lực |
| B | Sự kiện 02/05; B-DEC/2 xác nhận 125 theo v2; HOLD-B/2 giữ 125; chưa có bằng chứng trả B |
| Sổ năm | LEDGER-H/r14: đã trả 120 gồm 20 trước đó và 100 A; đang giữ 125 B; khả dụng 55 |
| Nguồn/phiên bản | POL-H125, H/v1, H/v2, TERM-H/2, TERM-H3, DEC-H2, ACC-H2, GATE-H2, EV-A/1–2, EV-B/1–2, A-DEC/1–2, B-DEC/1–2, AUTH-H/4, các giao dịch trong bảng sổ |
| Cổng chốt | SNAP-H125/r14 khóa đúng bộ nguồn trên, quan hệ thay thế và kết quả nguồn; tại lúc ghi không có bản sửa mới chưa đánh giá, quyền nghiệm thu/chuyển/tiếp nhận còn hợp lệ |
| Kết quả chuyển | HANDOFF-H125/01 đã ghi thành công; RCPT-H125/01 chứng minh CLM-07 nhận đúng gói và nhận trách nhiệm theo dõi B |
| Việc còn mở | B chờ bước thực hiện thanh toán theo quyền; không tự coi biên nhận bàn giao là PAY-B |
| Việc không được làm | Không dùng trạng thái H chấm dứt để xóa B; không dùng Phương thay đích nhận H; không thêm hạn mức do v2 hoặc do gửi trùng |

**Cổng chốt đa nguồn và biên nhận đúng phiên bản:** hậu tố r14 trong tên SNAP-H125/r14 chỉ giúp đối chiếu sổ tiền, không chứng minh mọi nguồn khác còn nguyên. Đặc tả cần xác định cả tập nguồn thuộc phạm vi gói, không chỉ kiểm tra các bản đã có trong ảnh chụp cũ.

| Kiểm tra lúc chốt | Bằng chứng đủ trong case | Khi không đạt |
|---|---|---|
| Đủ tập nguồn và đúng phiên bản | Danh mục nguồn của gói khớp phạm vi H, A/B, kỳ; không có nguồn mới, bản sửa, bản bị rút hoặc quan hệ thay thế chưa đánh giá | Dừng dùng ảnh chụp cũ, đánh giá tác động và dựng bản mới; r14 không đổi vẫn có thể là nền nội dung đã cũ |
| Quyền theo từng hành động | Quyền nghiệm thu, chuyển và tiếp nhận được đối chiếu lại tại hành động tương ứng | Chặn đúng hành động mất quyền, không xóa quyết định hay khoản giữ đã được xác nhận |
| Biên nhận khớp kết quả chuyển | RCPT-H125/01 gắn đúng ý định, mã/phiên bản gói, phạm vi, bên nhận và phần việc B còn mở | Biên nhận của gói cũ hoặc sai bên nhận không đóng bước tiếp nhận; giữ dấu gửi và đối soát phần thiếu |

Nếu nguồn đã ghi gói thành công nhưng biên nhận không khớp, ghi riêng “đã ghi/chuyển theo xác nhận nguồn” và “chưa chứng minh nhận đúng gói”. Chỉ xử lý lại phần tiếp nhận còn thiếu sau khi kiểm tra quyền và nền hiện tại; không phát lại quyết định, giữ hoặc trả tiền để sửa trạng thái bàn giao.

### 10.7 Nhánh ngoại lệ và tiêu chí nghiệm thu

Các biến thể sau độc lập với kết quả hoàn chỉnh ở trên, không cộng dồn vào r14.

| Biến thể | Xử lý đúng | Điều không được ghi |
|---|---|---|
| H/v2 chỉ là đề nghị, chưa chứng minh ACC-H2/GATE-H2 | Chuyển làm rõ căn cứ tác dụng; chưa khẳng định B thuộc trần 160 | Không tự điền xác nhận hoặc ghi lùi |
| Ngày sự kiện B sửa thành 30/04 có căn cứ mới | Tạo bản đánh giá ảnh hưởng, xét v1 cho B theo nguồn đã sửa; giữ lịch sử kết luận 125 cũ để truy nguyên | Không tự đảo tiền/giải phóng giữ nếu chưa có quyền và kết quả nguồn |
| Hai lần xét B cùng đọc r12 | Nguồn chỉ chốt theo nền hợp lệ; lần sau đối soát r13/HOLD-B/2 | Không giữ thêm 15 lần hai |
| Mất phản hồi PAY-A/1 | Đối soát nguồn theo mã lệnh, bảo toàn trạng thái chưa rõ ở bên gửi | Không phát lệnh trả mới chỉ vì chưa nhận phản hồi |
| TERM-H3 đến sau khi đã trả A | Gắn vào lịch H đúng căn cứ và thời điểm; A vẫn có quan hệ sự kiện quá khứ riêng | Không tự thu hồi A hoặc bật H lại |
| Quyền OPS-H bị thu hồi sau kiểm tra, trước chuyển | Chặn quyền cũ, giữ kết quả nguồn đã có; bàn giao qua tác nhân hợp lệ | Không giả biên nhận CLM-07 hoặc xóa HOLD-B/2 |

Các AC mẫu:

| Mã | Given | When | Then |
|---|---|---|---|
| AC01 | H/v2 chỉ được hệ thống đang xem ghi ngày 03/05 | Truy vấn góc nhìn đã biết lúc 18:00 ngày 02/05 | Không xuất v2 như đã biết; nêu giới hạn góc nhìn và mốc truy vấn |
| AC02 | TERM-H/2 có căn cứ đã xác minh, A xảy ra 30/04 | Xét lại A ngày 16/05 | Chọn v1, trần 100, khấu trừ 2; không dùng trần v2 |
| AC03 | B xảy ra 02/05 và bộ căn cứ v2 đầy đủ | Xét phạm vi B hiện nay | Dùng v2, phân biệt ghi nhận muộn với ngày tác dụng |
| AC04 | A-SUP/2 nâng chi phí lên 135, trần v1 vẫn 100 | Hoàn thành xét bổ sung | Ghi bản quyết định mới và số 100; không phát sinh giữ tăng |
| AC05 | B tăng từ 110 lên 125 và r12 còn hợp lệ | Ghi giữ theo B-DEC/2 | Tổng giữ B là 125, tăng đúng 15, còn 55 trên sổ |
| AC06 | HOLD-B/2 đã tồn tại tại r13 | Nhận lại cùng ý định hoặc lần thử nền r12 | Liên kết/đối soát kết quả đã có, không ghi tăng lần hai |
| AC07 | A đang giữ 100, nguồn xác nhận trả A thành công | Cập nhật r14 | Đã trả tăng 100, giữ A giảm 100, khả dụng vẫn 55 |
| AC08 | H chấm dứt từ 15/05, D không đổi | Xem trạng thái 16/05 và hồ sơ B | H hiện tại chấm dứt; B đang giữ 125 cho sự kiện cũ; D không bị đổi theo |
| AC09 | Chỉ có lệnh PAY-A/1 đã gửi, chưa rõ nguồn | Xem lịch sử thanh toán | Chưa khẳng định đã trả hay chưa ghi; có tuyến đối soát theo mã lệnh |
| AC10 | Bộ căn cứ hoặc quyền chuyển thay đổi trước lúc ghi bàn giao | Chốt HANDOFF từ ảnh chụp cũ | Chặn hành động mới bằng nền cũ; giữ lịch sử/khoản đã xác nhận và yêu cầu đánh giá lại |
| AC11 | RCPT-H125/01 xác nhận CLM-07 nhận đúng gói | Đóng bước bàn giao | Ghi hoàn tất chuyển trách nhiệm; không tự ghi B đã trả |
| AC12 | Người xem không có quyền với tài liệu sức khỏe gốc | Mở lịch sử lý do A/B | Thấy kết luận trong phạm vi được phép và trạng thái nguồn; không lộ nội dung hạn chế |
| AC13 | Nguồn đã xác nhận ghi gói mới, biên nhận chỉ khớp gói cũ | Đóng bước tiếp nhận gói mới | Giữ kết quả ghi đã có, chưa công bố nhận đúng gói mới; đối soát theo ý định/phiên bản, không lặp tác động tiền |

## 11. Truy vấn, báo cáo và bản xuất phải nói cùng một nghĩa

Một kết quả lịch sử cần có cả câu hỏi và phạm vi. Mẫu đầu ra ngắn:

```text
Đối tượng: POL-H125 / Minh / H / kỳ 2027
Câu hỏi: kết luận hiện nay cho sự kiện 02/05/2027 09:00
Nguồn hợp đồng: H/v2, tác dụng 01/05; ghi tại hệ thống này 03/05
Trạng thái hiện tại H: chấm dứt từ 15/05 theo TERM-H3
Hồ sơ B: quyết định 125; giữ 125 đã xác nhận; chưa có chứng cứ đã trả
Sổ tham chiếu: r14, khả dụng năm 55
Giới hạn trả lời: không xác nhận bảo vệ cho sự kiện mới sau 15/05
```

Bản xuất cho kiểm tra nội bộ nên giữ mốc tạo, nguồn và phiên bản được dùng. Bản xuất cho khách hàng cần được rà đúng đối tượng, thẩm quyền chia sẻ và phạm vi nội dung; không đưa nguyên hồ sơ sức khỏe, danh tính người kiểm tra nội bộ hoặc thông tin thành viên khác chỉ vì chúng có trong bản bàn giao.

Các chỉ số cũng phải định nghĩa rõ:

- Số yêu cầu hoàn tất không bằng số hợp đồng bắt đầu bảo hiểm.
- Số chuyển trạng thái không bằng số người được bảo hiểm duy nhất.
- Số lần nhận tài liệu không bằng số sự kiện bảo hiểm.
- Số quyết định duyệt không bằng số giao dịch đã trả.
- Tổng các con số “còn lại” được lặp trên từng hồ sơ không phải ngân sách thực của sổ dùng chung.

Nếu màn hình và báo cáo dựng từ các nguồn chậm khác nhau, cần thể hiện độ mới và phần chưa đối soát. Không giấu sự không đồng nhất bằng cách ghi đè lịch sử nguồn hoặc khẳng định dữ liệu chưa đồng bộ là không tồn tại.

## 12. Bảo toàn lịch sử nhưng không công khai mọi dữ liệu

Bảo vệ lịch sử bao gồm tính nguyên vẹn, quyền xem và khả năng giải thích. Các tham chiếu kỹ thuật như NIST SP 800-53 Rev. 5 cung cấp gợi ý về nội dung bản ghi, dấu thời gian, bảo vệ thông tin kiểm toán và hạn chế dữ liệu cá nhân; đó không phải điều khoản bảo hiểm Việt Nam. BA có thể dùng chúng để đặt yêu cầu kiểm soát rồi điều chỉnh theo rủi ro, phạm vi hệ thống và quy định áp dụng. [NIST, nhóm AU](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf#page=94).

Các yêu cầu nghiệp vụ được đề xuất cho hệ thống bảo hiểm:

1. Người sửa dữ liệu hợp đồng không mặc nhiên có quyền sửa/xóa dấu vết việc sửa của mình.
2. Người xem lịch sử một người được bảo hiểm không tự được xem tài liệu của người khác trong hợp đồng nhóm.
3. Nội dung hiển thị lý do được phân lớp: khách hàng, chuyên viên, pháp chế và kiểm tra có thể cần mức chi tiết khác nhau.
4. Thay bản thể hiện thông tin cá nhân không xóa liên kết tới quyết định và giao dịch đã được sử dụng hợp lệ.
5. Yêu cầu điều chỉnh, hạn chế truy cập, thời hạn lưu và việc giữ hồ sơ tranh chấp phải được đánh giá theo quy trình có thẩm quyền; không tự hứa giữ vĩnh viễn hoặc xóa mọi dấu vết ngay lập tức.
6. Khi thiếu một phần lịch sử do sự cố, phải ghi nhận khoảng thiếu và giới hạn tin cậy; không tái tạo bằng cách tự sáng tác sự kiện thành công.

Tài liệu NIST SP 800-92 là tài liệu tham khảo quản trị nhật ký ở mức tổng quan. Bài này không lấy nhật ký an ninh thay cho bằng chứng giao kết, quyết định nghiệp vụ hoặc kết quả nguồn thanh toán. [NIST SP 800-92](https://csrc.nist.gov/pubs/sp/800/92/final).

## 13. Các quy tắc nghiệm thu cần thống nhất trước khi phát triển

| Quy tắc đề xuất | Cách quan sát kết quả đạt |
|---|---|
| Chuyển trạng thái có phạm vi | Mỗi kết quả chỉ rõ hợp đồng, người, quyền lợi/đối tượng và trục bị đổi |
| Căn cứ theo phiên bản | Mở lại lần xét cũ ra đúng nội dung đã dùng, không chỉ tệp mới nhất |
| Phân biệt thời gian | Ngày tác dụng và ngày ghi đều tồn tại khi khác nhau; truy vấn không trộn nghĩa |
| Quyết định khác thực hiện | Lệnh gửi, kết quả nguồn và biên nhận trách nhiệm có trạng thái riêng |
| Bổ sung có quan hệ | Bản bổ sung nối đúng sự kiện/ý định, có kết luận thay hay không thay và lý do |
| Chống trùng có phạm vi | Gửi trùng không nhân khoản giữ; nhiều sự kiện hợp lệ không bị gộp chỉ vì cùng người |
| Tiền gắn revision | Giữ/trả chỉ chốt trên nền hợp lệ; thay khoản giữ ghi đúng chênh lệch |
| Bản sửa không xóa dấu | Lần xét trước còn truy nguyên, có quan hệ sửa/thay thế và tác động được duyệt |
| Quyền tại hành động | Tái kiểm tra quyền tương ứng lúc duyệt, ghi/chuyển hoặc thực hiện tiền |
| Phản hồi không chắc chắn | Không suy thành công/thất bại khi chưa đủ bằng chứng; có đường đối soát |
| Phần thành công được giữ | Chuyển giao lỗi không làm phát lại phần đã ghi hoặc đã trả |
| Tác dụng lịch sử có căn cứ | Không tự dùng lần nhập mới để ghi lùi, hủy hoặc khôi phục bảo hiểm |
| Chia sẻ theo quyền | Bản xem/bản xuất không lộ thông tin vượt đối tượng và mục đích được phép |

Không cần ép mọi sự kiện vào một trạng thái cuối chung. Có thể đóng công việc thu nhận nhưng còn chờ xét bổ sung; có thể hoàn tất bàn giao nhưng vẫn còn nghĩa vụ trả; có thể chấm dứt trách nhiệm hiện tại nhưng tiếp tục xử lý sự kiện cũ. Sự nhất quán phải nằm trong quan hệ và bằng chứng, không phải mọi ô đều cùng chữ “hoàn tất”.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ lưu trạng thái mới nhất | Không biết tại sao quyền lợi bị đổi | Có bản lịch sử gắn quyết định và phạm vi |
| Dùng một chuỗi cho cả hồ sơ và bảo hiểm | Hồ sơ đóng bị hiểu là bảo hiểm chấm dứt | Tách trục xử lý, trách nhiệm và tiền |
| Chỉ lưu ngày nhập | Sự kiện cũ bị xét theo phiên bản sai | Lưu ngày tác dụng có căn cứ và ngày ghi nhận |
| Ghi đè tệp cũ bằng bản bổ sung | Không tái dựng được quyết định trước | Giữ các bản có quan hệ và kết luận ảnh hưởng |
| Xếp thông điệp đến cuối làm trạng thái thắng | Thông điệp cũ đến muộn bật lại phạm vi đã chấm dứt | Đối chiếu nguyên nhân, phiên bản và khoảng tác dụng |
| Lấy quyền hiện tại suy quyền quá khứ | Quyết định cũ bị phủ nhận hoặc hợp thức hóa sai | Kiểm tra quyền đúng mốc; hành động mới kiểm tra quyền mới |
| Bổ sung được coi là một lần giữ nguyên số mới | Chiếm hạn mức hai lần | Cập nhật khoản giữ cũ theo kết quả và chênh lệch |
| Mất phản hồi được coi là chưa ghi | Trả hoặc giữ trùng | Đối soát mã ý định tại nguồn rồi mới quyết định thử lại |
| Chuyển giữ sang trả mà không giảm giữ | Giảm khả dụng thêm một lần | Nguồn xác nhận chuyển đúng khoản và bảo toàn tổng sử dụng |
| Tự giải phóng giữ khi hiện tại chấm dứt | Mất kiểm soát nghĩa vụ sự kiện quá khứ | Xét tác động có thẩm quyền theo từng hồ sơ |
| Mọi người cùng họ tên bị gộp lịch sử | Sai người, sai khoản chi và lộ dữ liệu | Dùng định danh ổn định và xác minh vai trò |
| Dùng nhãn “đủ điều kiện” để kết luận đã trả | Báo sai nghĩa vụ đã hoàn thành | Phân biệt nội dung xét, giữ, lệnh và nguồn trả |
| Trả báo cáo ngày cũ bằng dữ liệu hiện nay không gắn nhãn | Không thấy sai lệch vận hành đã xảy ra | Tách góc nhìn đã biết và kết luận hiện nay |
| Lưu lý do bằng toàn bộ hồ sơ nhạy cảm | Người xem lịch sử thấy dữ liệu vượt quyền | Dùng mô tả đủ dùng và tham chiếu có kiểm soát |
| “Sửa lịch sử” bằng xóa dòng sai | Không giải thích được giao dịch dựa trên dòng đó | Đính chính có quan hệ, giữ dấu và đánh giá hậu quả riêng |

## 15. Bài thực hành

Mỗi bài dưới đây độc lập, không kế thừa số liệu từ ví dụ POL-H125 hoặc từ bài trước. Mọi quy tắc và bằng chứng được nêu là giả lập; không tự thêm xác nhận, giao dịch hay kết luận chưa được cho.

### Bài 1 — Đọc đúng bốn trục trạng thái

Ngày 10/06, yêu cầu khôi phục `REST-1` của bên mua Hạnh cho quyền lợi H của Nam có các dữ kiện:

- Công việc kiểm tra hồ sơ hoàn thành và chuyển đi lúc 09:00.
- Chưa có quyết định chấp thuận khôi phục từ người có thẩm quyền.
- Khoản tiền 8 triệu được nguồn xác nhận đã nhận nhưng đang chờ phân bổ, không có giao dịch phân bổ.
- Nguồn lịch H vẫn ghi chấm dứt từ 01/06; chưa có bản hiệu lực mới.

**Yêu cầu đầu ra:** viết bốn dòng kết luận cho xử lý hồ sơ, quyết định, trách nhiệm H và tiền. Chỉ ra một câu thông báo sai cần chặn và bằng chứng cần có trước khi đổi kết luận trách nhiệm; không tự đặt ngày khôi phục.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

- Xử lý: đã hoàn tất kiểm tra và chuyển bộ hồ sơ; nếu chưa có biên nhận bên nhận thì chưa khẳng định họ đã tiếp nhận.
- Quyết định: chưa có chấp thuận khôi phục được chứng minh.
- Trách nhiệm H: nguồn hiện hành còn ghi chấm dứt từ 01/06; chưa đủ căn cứ khẳng định đã bắt đầu lại.
- Tiền: đã nhận 8 triệu nhưng chưa phân bổ; không gọi là đã hoàn tất nghĩa vụ phí khôi phục.
- Câu sai: “Yêu cầu đã hoàn thành nên Nam đã được bảo hiểm lại từ 10/06.” Cần quyết định có quyền, điều kiện/điều khoản áp dụng, các điều kiện thực hiện và kết quả nguồn xác định mốc; không lấy riêng một nhãn xử lý hay biên lai để bù các căn cứ còn thiếu.

</details>

### Bài 2 — Hai góc nhìn về một phụ lục nhập muộn

Quyền lợi tài sản `F` có phiên bản F/v1 giới hạn mỗi sự kiện 200 triệu đến trước 00:00 ngày 01/09/2027. Một phụ lục F/v2 giới hạn 300 triệu từ 00:00 ngày 01/09 đã được người có quyền xác minh đủ căn cứ và điều kiện ngày 31/08. Hệ thống báo cáo chỉ nhận phụ lục vào 08:00 ngày 04/09.

Sự kiện Z xảy ra ngày 02/09 lúc 11:00. Không có tranh chấp danh tính, phạm vi, điều kiện khác hoặc số đã sử dụng trong bài này. Chưa yêu cầu tính số chi cụ thể.

**Yêu cầu đầu ra:** lập bảng ba dòng cho: báo cáo góc nhìn đã biết ở hệ thống báo cáo lúc 18:00 ngày 03/09; kết luận hiện nay cho Z sau xác minh; nhận xét về chất lượng đồng bộ. Nêu hai mốc phải được giữ và điều không được làm với báo cáo cũ.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

| Câu hỏi | Kết luận |
|---|---|
| Đã biết tại 18:00 ngày 03/09 ở hệ thống báo cáo | Chỉ có F/v1 trong dữ liệu đã nhận; bản tái dựng phải ghi rõ giới hạn này, không khẳng định đó là kết luận pháp lý cuối cho Z |
| Hiện nay xác định phiên bản của Z | F/v2 vì nguồn đã xác minh tác dụng từ 01/09 và Z xảy ra 02/09; giới hạn mỗi sự kiện là 300 triệu, chưa suy số chi cụ thể |
| Đồng bộ | Có khoảng chậm tới 04/09 cần truy nguyên; sửa nguồn hiện nay không được xóa dấu việc hệ thống báo cáo chưa biết v2 lúc trước |

Giữ ít nhất thời điểm tác dụng 01/09 00:00 và thời điểm hệ thống báo cáo nhận 04/09 08:00, cùng nguồn/chứng cứ. Không ghi lại báo cáo góc nhìn cũ như thể phụ lục đã có sẵn ngày 03/09. Cũng không coi ngày nhập 04/09 là ngày bắt đầu mới thay cho căn cứ đã xác minh.

</details>

### Bài 3 — Bổ sung khác gửi trùng, giữ khác trả

Hồ sơ A đã có quyết định 60 triệu và nguồn xác nhận khoản giữ `HOLD-A/1=60`. Hồ sơ B độc lập đang giữ 30. Sổ năm X/r5 có hạn mức 180, đã trả 40, không có khoản giữ khác. Bản bổ sung A được đúng người kiểm chứng nâng số được duyệt lên 75; đủ phạm vi bảo hiểm và thẩm quyền. Hai thông điệp S1 và S2 cùng mang ý định cập nhật A/2 và cùng bản bằng chứng; nguồn xác nhận chỉ S1 ghi thành công thành r6, S2 chưa được xử lý.

Sau đó nguồn xác nhận trả A đủ 75 thành công, thay khoản giữ A bằng đã trả tại r7. Không có thay đổi B.

**Yêu cầu đầu ra:** lập bảng r5/r6/r7 với đã trả, giữ A, giữ B và khả dụng; nêu tác động S2 và hai quan hệ cần lưu để giải thích lần bổ sung và lần trả.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

| Sổ | Đã trả | Giữ A | Giữ B | Khả dụng |
|---|---:|---:|---:|---:|
| r5 | 40 | 60 | 30 | 50 |
| r6 | 40 | 75 | 30 | 35 |
| r7 | 115 | 0 | 30 | 35 |

Đơn vị là triệu đồng. Cập nhật A tăng đúng 15, không giữ thêm 75 bên cạnh 60. S2 phải đối soát và nối vào ý định A/2/kết quả r6; không tiếp tục tăng 15 hoặc tạo khoản giữ mới. Ở r7, tổng sử dụng vẫn 145, chỉ chuyển cấu phần của A từ giữ sang đã trả.

Cần quan hệ bản bổ sung và quyết định A/2 thay kết luận/số của A/1; đồng thời giao dịch trả A phải liên kết tới đúng khoản giữ đã chuyển và mã ý định trả. Giữ lịch sử của r5/r6, không sửa chúng thành như r7.

</details>

### Bài 4 — Lịch sử nào thay đổi khi sửa ngày sự kiện?

`POL-R` có R/v1 giới hạn mỗi sự kiện 80 triệu trước 01/07 và R/v2 giới hạn 120 triệu từ 01/07. Không có khấu trừ. Sổ năm chung là 250 triệu; nguồn hiện tại r9 đã trả 50 cho sự kiện khác và giữ Z=100, còn lại 100; không có khoản giữ khác.

Z ban đầu ghi ngày 03/07, chi phí đủ điều kiện 100, nên quyết định Z/1 chọn v2 và đã giữ 100. Ngày 08/07, cơ sở cung cấp chứng từ đính chính xác nhận sự kiện đúng ngày 29/06. Người có quyền đã xác minh bản đính chính là thật nhưng chưa duyệt quyết định đánh giá ảnh hưởng, chưa cho lệnh giảm giữ và chưa có kết quả nguồn tiền mới. Người đang xem chỉ có quyền phân tích/đề xuất, không có quyền sửa hợp đồng hoặc giải phóng giữ.

**Yêu cầu đầu ra:** ghi kết luận đang có, đề xuất tính lại và các hành động chưa được làm. Chỉ ra cách biểu diễn nguồn đính chính và số khả dụng hiện tại, rồi nêu số khả dụng dự kiến nếu sau này quyết định mới và giảm giữ đúng phạm vi được nguồn xác nhận, các dữ kiện khác không đổi.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

- Lịch sử còn giữ Z/1, ngày khai cũ và căn cứ đã dùng để giữ 100; không xóa nó.
- Bản đính chính Z-EV/2 liên kết chứng từ trước và kết quả xác minh; đặt Z vào tuyến đánh giá ảnh hưởng, không coi mọi việc đã kết thúc vì nhận một tệp thật.
- Theo dữ kiện mới, đề xuất xét v1 do sự kiện 29/06; số dự kiến `min(100,80)=80`. Đây là đề xuất chờ quyết định có quyền, không phải lệnh tiền đã thực hiện.
- Hiện tại sổ vẫn r9: đã trả 50, đang giữ 100, khả dụng 100. Không xuất 120 khả dụng như một kết quả nguồn đã có.
- Chỉ khi quyết định phù hợp và nguồn xác nhận giảm giữ Z từ 100 xuống 80 thì giải phóng đúng 20; số dự kiến khi đó là `250−50−80=120`. Không đảo khoản đã trả 50, không sửa hiệu lực hợp đồng, không tự từ chối mọi yêu cầu của Z.

</details>

### Bài 5 — Thiết kế bàn giao khi lịch hiện tại, lịch sử và quyền chuyển không giống nhau

Bộ dữ kiện độc lập của `POL-K`, người được bảo hiểm An, quyền lợi K, kỳ 01/01–31/12/2027:

- K/v1 giới hạn mỗi sự kiện 90 triệu trước 01/06; K/v2 là 130 triệu từ 01/06, khấu trừ 5 triệu mỗi sự kiện ở cả hai bản. Hiệu lực v2 có căn cứ END-K/2, đồng bộ vào hệ thống ngày 03/06.
- Sự kiện X ngày 30/05, chi phí đủ điều kiện 110; sự kiện Y ngày 02/06, chi phí đủ điều kiện 120. Danh tính, phạm vi, điều kiện chờ/loại trừ và quyền nhận đã được kiểm chứng bằng SCOPE-K/4 cho hai sự kiện.
- Các quyết định hợp lệ DEC-X/1 và DEC-Y/1 đã xác nhận số tính theo các quy tắc trên. Nguồn sổ r8 đã trả 40 cho sự kiện trước, giữ X=90 và Y=115. Hạn mức năm chung 300, không đặt lại khi v2 bắt đầu; không có khoản khác.
- Nguồn lịch xác nhận TERM-K/3 chấm dứt K từ 15/06; hiện tại là 18/06. Main M của cùng hợp đồng vẫn có trách nhiệm, không nằm trong quyết định chấm dứt K.
- Chưa có chứng cứ trả X hoặc Y. Bên nhận CLM-K chưa có biên nhận tiếp nhận gói bàn giao.
- Tác nhân OPS-K có quyền xem/nghiệm thu và chuyển kết quả theo AUTH-K/4 tại 09:00; người duyệt nội dung là CLM-S, người nhận có quyền là CLM-K. Nền nguồn còn đúng tại lúc chuẩn bị.

Bốn biến thể độc lập cho hành động chốt lúc 09:05, không cộng dồn:

A. Mọi căn cứ và quyền vẫn đúng; nguồn xác nhận gói bàn giao đã ghi và RCPT-K/1 của CLM-K xác nhận đúng gói.

B. Quyền chuyển của OPS-K bị thu hồi lúc 09:03, nhưng quyền xem còn; sổ r8 và quyết định không thay đổi. Không có người thay thế hoặc biên nhận mới được cho.

C. Tại 09:04 nhận bản sửa EV-Y/2 đã được xác minh, ngày Y đổi thành 31/05; chưa có quyết định đánh giá ảnh hưởng và sổ vẫn r8. Quyền chuyển còn nhưng phạm vi nguồn của gói chuẩn bị đã đổi.

D. Mọi nguồn và quyền vẫn hợp lệ như nền. Nguồn xác nhận đã ghi gói HANDOFF-K/2 theo đúng ý định chuyển, nhưng biên nhận nhận được chỉ gắn HANDOFF-K/1 có bộ nguồn khác; chưa có bằng chứng CLM-K nhận gói /2. Không có giao dịch tiền mới.

**Yêu cầu đầu ra:**

1. Lập bản bàn giao dự kiến đã điền từ dữ kiện, gồm phạm vi, phiên bản cho X/Y, trạng thái hiện tại, tiền và việc còn mở; không tự tạo biên nhận.
2. Tính lại số X/Y ở nền và khả dụng r8; trong C tính đề xuất của Y và khả dụng dự kiến sau điều chỉnh được duyệt/thực hiện, nhưng tách khỏi sổ thật hiện tại.
3. Lập bảng quyết định A–D, phân biệt dừng quyền chuyển, dừng dùng bộ căn cứ cũ, tiếp nhận sai phiên bản và phủ nhận quyết định bảo hiểm.
4. Viết tối thiểu năm GWT bao phủ góc nhìn trước đồng bộ, ngày sự kiện, chấm dứt hiện tại, thu hồi quyền và bản sửa chứng cứ. Nêu cách xử lý nếu lần ghi không rõ kết quả mà không phát sinh thêm khoản giữ.

<details>
<summary>Gợi ý tự đối chiếu bài 5</summary>

**Nền và bản bàn giao dự kiến:**

| Thành phần | Giá trị đúng từ dữ kiện |
|---|---|
| Phạm vi | POL-K, An, K, kỳ 2027; M không bị chấm dứt theo TERM-K/3 |
| X | Ngày 30/05, v1, `min(110−5,90)=90`; giữ 90, chưa có trả |
| Y | Ngày 02/06, v2, `min(120−5,130)=115`; giữ 115, chưa có trả |
| Hiện tại 18/06 | K chấm dứt từ 15/06; M vẫn có trách nhiệm; không xóa hai sự kiện cũ |
| Sổ đã xác nhận | r8 đã trả 40, giữ tổng 205, khả dụng `300−40−90−115=55` |
| Bộ căn cứ cần khóa | POL-K, v1/v2, END-K/2, TERM-K/3, EV-X/1, EV-Y/1, SCOPE-K/4, DEC-X/1, DEC-Y/1, kết quả giữ r8 và AUTH-K/4 |
| Trạng thái bàn giao trước 09:05 | Mới chuẩn bị, chưa được gán “đã nhận” vì chưa có bằng chứng |
| Việc còn mở | Thực hiện/đối soát X/Y theo thẩm quyền; không lấy việc kết thúc K hiện tại thay cho xét sự kiện lịch sử |

Các nhãn EV-X/1 và EV-Y/1 trong đáp án là cách đặt tên bản nguồn ban đầu của dữ kiện; không được dùng tên này như bằng chứng ngoài dữ kiện hoặc giả chữ ký đã có. Khi triển khai thật phải tham chiếu đúng mã nguồn thực tế.

| Biến thể | Kết quả đúng tại chốt | Không suy ra |
|---|---|---|
| A | Ghi nhận bàn giao thành công và CLM-K đã nhận đúng gói nhờ RCPT-K/1; sổ vẫn r8 trừ khi có giao dịch tiền mới riêng | Không coi X/Y đã trả từ biên nhận |
| B | Chặn OPS-K chuyển bằng quyền cũ; giữ quyền xem, quyết định và khoản giữ đã xác nhận; chờ tác nhân có quyền | Không tự hủy K/v2, xóa DEC-Y/1 hoặc giải phóng khoản giữ |
| C | Chặn dùng snapshot cũ để khẳng định Y vẫn thuộc v2; mở đánh giá ảnh hưởng và xin quyết định đúng quyền | Không tự ghi sổ thành số dự kiến hoặc tự biến bản sửa thành quyết định giảm tiền |
| D | Giữ xác nhận đã ghi HANDOFF-K/2 nhưng chưa đóng tiếp nhận; lưu RCPT của /1 đúng quan hệ và đối soát việc nhận /2 theo ý định, phiên bản, phạm vi và CLM-K | Không tái dùng biên nhận /1 cho /2, không phát lại phần ghi đã thành công hoặc phát sinh giữ X/Y lần nữa |

Ở C, ngày Y 31/05 dẫn tới đề xuất v1, `min(120−5,90)=90`. Nếu quyết định mới được duyệt và nguồn giảm giữ đúng 25, sổ dự kiến có giữ X=90, Y=90, đã trả 40, khả dụng 80. Trước khi có kết quả đó, sổ thật vẫn r8 và khả dụng 55. Không cộng 80 vào 55 hoặc giữ thêm 90 bên cạnh 115.

**GWT minh họa:**

1. Given END-K/2 chỉ được hệ thống này nhận 03/06; When xem góc nhìn đã biết cuối 02/06; Then không trình bày v2 như dữ liệu đã nhận, đồng thời không dùng góc nhìn thiếu đó làm kết luận cuối về trách nhiệm Y.
2. Given X ngày 30/05 và Y ngày 02/06 ở nền; When chọn phiên bản xét; Then dùng v1 cho X, v2 cho Y, cùng sổ năm r8, không đặt lại 300.
3. Given K đã chấm dứt từ 15/06 và X/Y đều trước mốc; When xem 18/06; Then tách K hiện tại khỏi hồ sơ lịch sử và giữ M riêng.
4. Given OPS-K mất quyền chuyển 09:03; When chuyển 09:05; Then chặn quyền cũ, không tạo biên nhận hoặc đảo khoản giữ.
5. Given EV-Y/2 đến 09:04 sửa ngày Y; When chốt từ snapshot trước đó; Then không dùng ảnh chụp cũ để xác nhận Y/v2, chuyển đánh giá ảnh hưởng; r8 chưa đổi.
6. Given A có RCPT-K/1 đúng gói; When đóng bước bàn giao; Then ghi đã tiếp nhận trách nhiệm, không ghi đã thanh toán.
7. Given D đã ghi gói /2 nhưng biên nhận chỉ khớp /1; When nghiệm thu tiếp nhận; Then chưa đóng việc nhận /2, bảo toàn kết quả ghi và sổ r8 với khả dụng 55, chỉ đối soát phần tiếp nhận còn thiếu.

Nếu mất phản hồi ghi/chuyển, đối soát theo mã ý định và bộ nội dung. Phần đã ghi thành công không được phát lại như ý định mới; đặc biệt không lặp lệnh giữ X/Y vì sổ đã chứng minh chúng đang giữ. Nếu nguồn xác minh chưa ghi, thử lại cần kiểm tra lại phiên bản và quyền hiện tại, không mặc nhiên dùng quyền 09:00 ở thời điểm muộn hơn.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao “đã hoàn tất xử lý yêu cầu” không chứng minh “đã bắt đầu trách nhiệm bảo hiểm”?
2. Hai câu hỏi “hệ thống đã biết gì lúc đó” và “hiện nay xác định gì cho sự kiện cũ” khác nhau ở đâu?
3. Bản bổ sung làm chi phí tăng nhưng số được chi không đổi thì có cần ghi lịch sử không?
4. Tại sao chỉ lưu đường dẫn tới tệp mới nhất không đủ để giải thích một quyết định cũ?
5. Mất phản hồi ghi khoản giữ có cho phép tạo một ý định giữ mới không?
6. Khi người duyệt cũ nghỉ việc, phải kiểm tra quyền của họ tại thời điểm nào; còn lần chuyển mới thì sao?
7. Vì sao chấm dứt hiện tại không đồng nghĩa xóa mọi khoản giữ cho sự kiện quá khứ?
8. Bản sửa ngày sự kiện đã được xác minh có tự cho phép người xem lịch sử sửa sổ tiền không?

<details>
<summary>Gợi ý tự đối chiếu tám câu hỏi</summary>

1. Hai nhãn thuộc hai đối tượng/quy tắc khác nhau; hồ sơ có thể chỉ hoàn tất thu nhận hoặc chuyển tuyến. Trách nhiệm cần căn cứ, điều kiện và mốc của đúng sản phẩm/phần bảo hiểm.
2. Góc nhìn đã biết dùng nguồn đã được ghi nhận ở hệ thống/phạm vi xác định tại mốc hỏi; kết luận hiện nay có thể dùng căn cứ mới được kiểm chứng cho ngày sự kiện. Phải giữ cả nguồn thời gian và giới hạn của câu trả lời.
3. Có. Phải lưu tài liệu, kết quả xét, phiên bản quyết định và lý do số không đổi, ví dụ đã chạm trần. Không cần tạo tác động tiền giả để chứng minh đã xử lý bổ sung.
4. Nội dung nguồn có thể đã bị thay; người kiểm tra không biết chuyên viên đã dùng bản nào. Cần bản nguồn/quan hệ phiên bản đủ để tái dựng, theo quyền và quy định lưu phù hợp.
5. Không. Cần đối soát mã ý định/giao dịch và kết quả nguồn để phân biệt chưa ghi, đã ghi hoặc kết quả một phần trước khi quyết định thử lại.
6. Quyền của quyết định cũ được xét tại lần chốt cũ; hành động chuyển mới phải có quyền ở lần hành động mới. Không dùng một kiểm tra để thay cho cả hai.
7. Khoản giữ có thể gắn nghĩa vụ từ sự kiện trước chấm dứt và phiên bản phù hợp. Muốn thay đổi phải đánh giá tác động theo quyền và có kết quả nguồn, không tự giải phóng từ nhãn hiện tại.
8. Không. Xác minh dữ kiện, quyết định ảnh hưởng và ghi thay đổi tiền là các bước có quyền riêng. Phải biểu diễn số dự kiến tách khỏi sổ đã xác nhận và giữ dấu vết quyết định trước.

</details>

## 17. Checklist nghiệm thu đặc tả

- [ ] Mỗi lịch sử gắn đúng hợp đồng, người/tài sản, phần tham gia, quyền lợi và kỳ.
- [ ] Bên mua, người được bảo hiểm và người thụ hưởng không bị gộp thành một ô khách hàng.
- [ ] Lịch sử xử lý, quyết định, trách nhiệm và tiền được phân biệt rõ.
- [ ] Ngày sự kiện, tác dụng, quyết định, tiếp nhận, ghi nhận và thực hiện không bị dùng lẫn.
- [ ] Múi giờ, nguồn thời gian và cách xử lý ngày biên được nêu.
- [ ] Góc nhìn đã biết tại mốc cũ khác với kết luận hiện nay cho sự kiện cũ.
- [ ] Phiên bản điều khoản và phụ lục tại ngày sự kiện truy nguyên được.
- [ ] Mỗi quyết định có lý do, bộ nguồn, quyền và phạm vi thích hợp.
- [ ] Bản sửa/bổ sung/thay thế có quan hệ với nguồn và kết luận trước.
- [ ] Thông điệp đến muộn không tự ghi đè trạng thái theo thứ tự nhận.
- [ ] Phân biệt gửi trùng với nhiều sự kiện hoặc quyền lợi hợp lệ.
- [ ] Sổ dùng chung có revision và kiểm soát lúc ghi, không chỉ lúc đọc.
- [ ] Cập nhật giữ sử dụng chênh lệch; chuyển giữ sang trả không tính hai lần.
- [ ] Thay trạng thái hiện tại không tự xóa nghĩa vụ sự kiện quá khứ.
- [ ] Lệnh gửi, nguồn xác nhận và biên nhận chuyển trách nhiệm là các kết quả riêng.
- [ ] Có tuyến xử lý thất bại trước ghi, mất phản hồi và thành công một phần.
- [ ] Quyền được kiểm tra tại đúng hành động, không suy từ chức danh hiện tại.
- [ ] Bản bàn giao giữ phần còn mở; đối chiếu đủ tập nguồn và phiên bản lúc chốt, biên nhận phải khớp đúng ý định/gói/phạm vi/bên nhận, không tự tạo chứng cứ hoàn tất.
- [ ] Màn hình/báo cáo/bản xuất ghi rõ câu hỏi, mốc và giới hạn dữ liệu.
- [ ] Quyền truy cập, thông tin nhạy cảm và lưu trữ được xử lý theo phạm vi có thẩm quyền.

## 18. Tài liệu tham khảo và giới hạn sử dụng

1. **Văn phòng Quốc hội, bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, Luật Kinh doanh bảo hiểm.** [Trang văn bản của Chính phủ](https://vanban.chinhphu.vn/?docid=217203&pageid=27160), [toàn văn chính thức trên Công báo](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/30/469116-1774605511_v1_1774865125_signed.pdf). Đối chiếu Điều17–18 về nội dung/bằng chứng hợp đồng, khoản2 Điều20 về hồ sơ và thông tin, Điều26–27 theo đúng trường hợp chấm dứt. Văn bản không đưa ra mã trạng thái, công thức sổ hay thời hạn vận hành giả lập của bài.
2. **NIST SP 800-53 Rev.5, Security and Privacy Controls for Information Systems and Organizations.** [Trang công bố và cập nhật](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final), [bản PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf). Tham khảo AU-3, AU-8 và AU-9 về dấu vết kiểm toán; không thay căn cứ giao kết hoặc điều khoản bảo hiểm. Trang công bố có ghi chú cập nhật Release5.2.0; khi dùng cho thiết kế kiểm soát thực tế cần chọn bộ phiên bản áp dụng.
3. **NIST SP 800-92, Guide to Computer Security Log Management, 2006.** [Trang chính thức](https://csrc.nist.gov/pubs/sp/800/92/final). Nguồn tổng quan về quản trị nhật ký, không phải quy trình trạng thái bảo hiểm hoặc chuẩn bắt buộc về hồ sơ quyền lợi tại Việt Nam.

Các bảng trạng thái, khóa, ảnh chụp, biên nhận, mức tiền và tình huống thực hành trong bài do tác giả dựng để học phân tích nghiệp vụ. Phải kiểm chứng quy tắc thật theo sản phẩm, hợp đồng, thời điểm và thẩm quyền trước khi áp dụng; không biến một lịch sử nhập liệu hoặc một công thức minh họa thành kết luận quyền lợi của khách hàng.
