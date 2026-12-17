# Bệnh có sẵn, bệnh đặc biệt và bằng chứng thời điểm phát bệnh

> **Trọng tâm bài học:** Chuyển điều khoản về bệnh và thời điểm thành một quyết định bảo hiểm có thể giải thích, không phải tự chẩn đoán bệnh cho người được bảo hiểm. **Nguyên tắc cốt lõi:** Một chẩn đoán xuất hiện sau ngày hiệu lực chưa đủ chứng minh bệnh mới phát sinh; ngược lại, một triệu chứng cũ chưa đủ để kết luận bệnh có sẵn hoặc khách hàng cố ý kê khai sai.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt bệnh có sẵn, bệnh đặc biệt, bệnh hiểm nghèo và bệnh bẩm sinh trong ngữ cảnh từng sản phẩm sức khỏe thương mại.
2. Tách ngày có triệu chứng, ngày khám, ngày chẩn đoán, ngày điều trị và ngày doanh nghiệp nhận bằng chứng; chọn đúng mốc mà điều khoản yêu cầu.
3. Lập một chuỗi bằng chứng có nguồn gốc, mức độ xác minh và khoảng thời gian chưa chắc chắn thay vì ép mọi hồ sơ về một ngày phát bệnh duy nhất.
4. Phân tích độc lập việc xác định bệnh có sẵn, thời gian chờ, loại trừ riêng và nghĩa vụ cung cấp thông tin.
5. Đặc tả cách bổ sung hồ sơ, xử lý mâu thuẫn và mở lại kết quả mà không ghi đè bằng chứng cũ hoặc trả trùng một chi phí.
6. Tính phần chi trả sau khi đã xác định phạm vi bảo hiểm, kể cả hồ sơ bổ sung và nhiều người cùng dùng một hạn mức.

## 1. Bối cảnh và phạm vi

Bài thuộc nghiệp vụ bảo hiểm sức khỏe và y tế của module BUSINESS_DOMAIN_INSURANCE. Kiến thức BA nền tảng như phỏng vấn, mô hình hóa yêu cầu hay quản lý backlog không được trình bày lại. Mục tiêu ở đây là biết cần mô hình hóa điều gì để hệ thống thẩm định, giải quyết quyền lợi và tái tục không làm sai nghĩa hợp đồng.

Phạm vi chính là bảo hiểm sức khỏe thương mại bồi hoàn chi phí y tế. Bảo hiểm y tế do Nhà nước tổ chức và quyền lợi chi trả một khoản tiền cố định có cơ chế riêng; không áp dụng máy móc công thức bồi hoàn trong bài cho các cơ chế đó. Bài không hướng dẫn điều trị, không thay ý kiến của bác sĩ, chuyên viên thẩm định y khoa hoặc pháp chế đối với một hồ sơ thực tế.

Các mã hợp đồng, nhân vật, thời điểm, danh mục bệnh và số tiền trong tình huống thực hành đều là dữ liệu giả lập. Không có hợp đồng thật hoặc dữ liệu sức khỏe cá nhân thật được sử dụng.

## 2. Bốn câu hỏi phải tách trước khi xử lý hồ sơ

Một yêu cầu điều trị bệnh có thể đồng thời đặt ra bốn câu hỏi khác nhau:

| Câu hỏi nghiệp vụ | Cần xác định | Không được thay bằng |
|---|---|---|
| Bệnh này có thuộc định nghĩa bệnh có sẵn không? | Điều kiện của định nghĩa, mốc tham chiếu, bằng chứng đáp ứng từng điều kiện | Chỉ nhìn ngày ghi mã chẩn đoán |
| Bệnh này có thuộc nhóm bệnh đặc biệt không? | Danh mục và điều kiện của đúng phiên bản sản phẩm | Đánh giá cảm tính rằng bệnh nặng, hiếm hay chi phí cao |
| Sự kiện đã vượt thời gian chờ chưa? | Loại thời gian chờ, ngày bắt đầu tính, mốc sự kiện được so sánh | Ngày người bệnh nộp hồ sơ hoặc ngày xuất viện mặc định |
| Có vấn đề về cung cấp thông tin khi giao kết không? | Câu hỏi đã được hỏi, câu trả lời, thông tin đã có, điều kiện pháp lý và thẩm quyền xử lý | Tự động gắn nhãn gian lận vì có bệnh trước hợp đồng |

Bốn câu trả lời có thể kết hợp theo nhiều cách. Một bệnh đặc biệt có thể không phải bệnh có sẵn nhưng vẫn phát sinh trong thời gian chờ. Một bệnh đã có trước hợp đồng có thể đã được kê khai và được chấp thuận với điều kiện riêng. Một dấu hiệu được ghi trong bệnh sử có thể cần xác minh thêm nhưng chưa cho phép kết luận bất lợi.

### 2.1. Bệnh có sẵn là kết quả áp dụng một định nghĩa

Trong phân tích nghiệp vụ, không nên lưu duy nhất cờ `pre_existing = true` rồi dùng nó cho mọi sản phẩm. Cần lưu câu hỏi đầy đủ: **bệnh hoặc tình trạng nào, đối với người nào, theo điều khoản nào, tại mốc tham chiếu nào, dựa trên bằng chứng gì?**

Định nghĩa của sản phẩm có thể đề cập đến chẩn đoán, điều trị, tư vấn y tế hoặc dấu hiệu và triệu chứng trước một mốc nhất định. Có định nghĩa có khoảng nhìn lại; có định nghĩa đặt thêm điều kiện về tính đặc thù của triệu chứng hoặc ảnh hưởng đến quyết định thẩm định. BA phải bảo toàn các từ nối như “hoặc”, “và”, “trong khoảng”, “trước”, “kể từ”, không rút gọn thành một phép so sánh ngày.

Ví dụ logic minh họa, không phải quy tắc pháp luật chung:

```text
Điều kiện A: Đã có chẩn đoán hoặc điều trị bệnh X trước mốc M.
HOẶC
Điều kiện B:
  Có triệu chứng đặc thù liên quan bệnh X trong khoảng nhìn lại trước M;
  VÀ quan hệ triệu chứng - bệnh X được người có chuyên môn xác nhận;
  VÀ đáp ứng điều kiện ảnh hưởng đến chấp thuận bảo hiểm được nêu trong định nghĩa.
```

Nếu chỉ có một ghi nhận “đau bụng” chưa rõ nguyên nhân, hệ thống chưa có đủ dữ kiện để coi điều kiện B là đúng. Nếu đã có kết quả chẩn đoán bệnh X trước mốc M và nguồn đã xác minh, có thể không cần suy luận ngược từ triệu chứng nữa, nhưng vẫn phải kiểm tra điều khoản và các chấp thuận riêng.

### 2.2. Bệnh đặc biệt là một nhóm theo hợp đồng

Tên gọi “đặc biệt” không tự mang ý nghĩa bệnh có trước hợp đồng hoặc bị loại trừ vĩnh viễn. Đây có thể là nhóm bệnh được liệt kê nhằm áp dụng thời gian chờ, giới hạn hoặc điều kiện riêng.

Danh mục cần có mã, phiên bản, ngày áp dụng và quy tắc ánh xạ chẩn đoán. Nếu điều khoản mô tả cả một nhóm bệnh, việc ánh xạ không thể chỉ dựa trên tìm chuỗi chữ trong tên chẩn đoán. Những tên gần nhau có thể thuộc nhóm khác nhau; cùng một tên rút gọn có thể chưa đủ thông tin về vị trí, loại tổn thương hoặc kết quả giải phẫu bệnh.

Một người được bảo hiểm có thể có đồng thời:

- Một bệnh đặc biệt thuộc phạm vi bảo hiểm sau thời gian chờ.
- Một bệnh khác đã được chấp thuận loại trừ riêng từ lúc phát hành.
- Một triệu chứng đang chờ bác sĩ xác định có liên quan đến một trong hai bệnh trên hay không.

Không gộp cả ba thành nhãn “khách hàng có bệnh đặc biệt, từ chối toàn bộ”.

### 2.3. Không đồng nhất với bệnh hiểm nghèo hoặc bệnh bẩm sinh

Bệnh hiểm nghèo thường gắn với một quyền lợi và định nghĩa sự kiện riêng, có thể gồm tiêu chuẩn chẩn đoán, mức độ hoặc điều kiện khác theo sản phẩm. Không suy ra đủ điều kiện nhận quyền lợi bệnh hiểm nghèo chỉ vì tên bệnh nằm trong danh mục bệnh đặc biệt của bảo hiểm chi phí y tế.

Bệnh bẩm sinh là một khái niệm khác nữa. Việc một bệnh được phát hiện ở tuổi trưởng thành không tự phủ định hoặc khẳng định tính bẩm sinh. Phần xác nhận y khoa thuộc người có chuyên môn; phần áp dụng điều khoản thuộc người có thẩm quyền bảo hiểm.

### 2.4. Một đối chứng từ nguồn chính thức

Quy tắc Sống Chất 2.0 của Sun Life, Điều 23, phân biệt định nghĩa bệnh có sẵn và danh mục bệnh đặc biệt. Nhánh triệu chứng của định nghĩa bệnh có sẵn có khoảng nhìn lại 36 tháng cùng điều kiện về tác động tới chấp thuận bảo hiểm; tài liệu còn quy định các mốc liên quan khôi phục hoặc tăng quyền lợi. Không được cắt riêng con số 36 tháng thành một quy tắc cho mọi bệnh. [Quy tắc Sống Chất 2.0, Điều 23](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-dieu-khoan-song-chat-2.0.pdf#page=25).

Ngay trên trang sản phẩm chính thức, Bảo Việt An Gia trình bày thời gian chờ riêng cho bệnh có sẵn và bệnh đặc biệt. Đây là đối chứng rằng cách xử lý phải lấy từ sản phẩm và bộ hợp đồng áp dụng, không từ một “chuẩn 90 ngày” chung của thị trường. Trang giới thiệu không thay thế hồ sơ hợp đồng của người tham gia. [Bảo Việt An Gia, mục thời gian chờ](https://baovietonline.com.vn/vi/bao-hiem-ca-nhan/1/bao-viet-an-gia.htm.html).

## 3. Khóa phiên bản hợp đồng trước khi đọc ngược bệnh sử

### 3.1. Bộ căn cứ cần được chọn đúng thời điểm

Hồ sơ giải quyết quyền lợi cần liên kết ít nhất:

| Thành phần | Câu hỏi phải trả lời |
|---|---|
| Giấy chứng nhận hoặc đơn bảo hiểm | Người đang yêu cầu có phải người được bảo hiểm và quyền lợi có hiệu lực không? |
| Quy tắc, điều khoản sản phẩm | Định nghĩa bệnh có sẵn và bệnh đặc biệt nằm ở bản nào? |
| Bảng quyền lợi | Hạn mức, khấu trừ, đồng chi trả và đơn vị tính là gì? |
| Chấp thuận có điều kiện | Có tăng phí, loại trừ riêng hay chấp thuận bệnh đã khai không? Phạm vi chính xác là gì? |
| Sửa đổi, bổ sung | Thay đổi nào đã có hiệu lực trước sự kiện? Thay đổi nào chỉ áp dụng từ một thời điểm sau? |
| Lịch sử hiệu lực | Có mất hiệu lực, khôi phục, tham gia thêm hoặc tăng quyền lợi làm phát sinh mốc đánh giá riêng không? |

Ngày xử lý hồ sơ không phải ngày chọn mọi điều khoản mới nhất. Phải dùng phiên bản hợp đồng có hiệu lực tại ngày xảy ra sự kiện theo định nghĩa của quyền lợi, đồng thời đọc các điều khoản chuyển tiếp nếu có. Một tài liệu bệnh viện được nhận muộn có thể làm thay đổi điều đã biết về sự kiện cũ, nhưng không tự biến sự kiện đó thành sự kiện của kỳ hợp đồng mới.

### 3.2. Đừng lấy một mốc cho toàn bộ quyền lợi

Trong một hợp đồng có tăng quyền lợi, có thể phải đánh giá riêng lớp quyền lợi cũ và lớp tăng thêm. Mốc bắt đầu xem xét bệnh có sẵn hoặc thời gian chờ của từng lớp phải lấy từ điều khoản, không suy ra chỉ từ ngày ký hợp đồng đầu tiên.

Mẫu hồ sơ quyết định nên phân biệt:

```text
Ngày sự kiện theo quyền lợi: 12/05/2026
Bộ điều khoản điều chỉnh sự kiện: MH-SK26/V1
Mốc tham chiếu bệnh có sẵn: 01/01/2026, theo quy tắc giả lập
Mốc bắt đầu thời gian chờ: 01/01/2026
Ngày nhận bằng chứng mới: 26/05/2026
Ngày ra quyết định: 28/05/2026
```

Các giá trị trên có thể khác nhau hoàn toàn. Chúng phải được giữ độc lập để giải thích và kiểm tra lại được.

### 3.3. Phát hiện bệnh không đồng nghĩa vi phạm kê khai

Luật Kinh doanh bảo hiểm yêu cầu điều khoản loại trừ được quy định, giải thích rõ cùng bằng chứng xác nhận việc giải thích. Điều 22 phân biệt nghĩa vụ thông tin và trường hợp cố ý cung cấp thiếu hoặc sai thông tin nhằm giao kết để được bồi thường, trả tiền bảo hiểm. Vì vậy, một kết quả phân loại bệnh có sẵn không tự là kết luận đáp ứng mọi điều kiện hủy bỏ hợp đồng. [Luật Kinh doanh bảo hiểm, VBHN 31/VBHN-VPQH, Điều 19 và 22](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

Trong thiết kế nghiệp vụ, đây phải là hai nhánh quyết định riêng. Chuyên viên quyền lợi có thể đề nghị chuyển xem xét việc cung cấp thông tin, nhưng không được tự động chấm dứt mọi quyền lợi còn lại chỉ bằng việc sửa một trường phân loại bệnh. Nhánh pháp lý cần căn cứ và thẩm quyền riêng, bao gồm việc xem lại câu hỏi sức khỏe, câu trả lời, tài liệu đã cung cấp và cách doanh nghiệp đã xử lý thông tin lúc phát hành.

## 4. Dòng thời gian phát bệnh: bằng chứng nói được điều gì?

### 4.1. Phân biệt các loại ngày

| Loại ngày | Ví dụ nguồn | Ý nghĩa đúng | Giới hạn |
|---|---|---|---|
| Ngày triệu chứng theo lời khai | Bệnh sử do người bệnh kể khi khám | Nội dung người bệnh báo lại ở thời điểm ghi nhận | Có thể là ước lượng, cần xác định người nói và cách ghi |
| Ngày ghi nhận dấu hiệu khách quan | Kết quả xét nghiệm, hình ảnh hoặc khám | Dấu hiệu đã được ghi nhận vào ngày đó | Không mặc nhiên xác định ngày bắt đầu bệnh |
| Ngày bác sĩ chẩn đoán | Phiếu khám, ra viện, giải phẫu bệnh | Chẩn đoán được ghi nhận tại mốc đó | Không đồng nghĩa đây là ngày bệnh khởi phát |
| Ngày điều trị đầu tiên được biết | Đơn thuốc, thủ thuật, hồ sơ điều trị | Có hoạt động điều trị cho tình trạng đã nêu | Cần kiểm tra chỉ định, người bệnh và quan hệ với bệnh yêu cầu |
| Ngày nhập, xuất viện | Hồ sơ nội trú | Thời gian một đợt điều trị | Có thể muộn hơn khởi phát hoặc chẩn đoán |
| Ngày lập tài liệu | Ngày bác sĩ ký tường trình | Thời điểm lập tài liệu | Có thể mô tả sự kiện cũ |
| Ngày nhận tài liệu | Nhật ký tiếp nhận | Doanh nghiệp có tài liệu từ thời điểm nào | Không làm thay đổi thời điểm phát bệnh được mô tả |
| Ngày hiệu lực, khôi phục, tăng quyền lợi | Hồ sơ hợp đồng | Mốc dùng để đối chiếu theo điều khoản | Không lấy ngày thu phí thay thế khi chưa kiểm tra điều kiện hiệu lực |

Ngày điều trị là một sự kiện hành chính, y khoa cụ thể. Ngày phát bệnh đôi khi chỉ xác định được trong một khoảng. Hệ thống tốt không buộc chuyên viên biến một câu “khoảng cuối năm trước” thành ngày 31/12 chỉ để trường dữ liệu không trống.

### 4.2. Giữ đồng thời sự thật được ghi và kết luận được duyệt

Nên có hai lớp dữ liệu:

- **Ghi nhận nguồn:** “Bệnh sử bản tiếp nhận ngày 18/05 ghi ra máu khoảng sáu tháng”, có bản tài liệu và vị trí trích xuất.
- **Kết luận nghiệp vụ:** “Chưa chốt mốc khởi phát do mâu thuẫn với lần khám ngày 12/05; chờ cơ sở y tế làm rõ”.

OCR hoặc nhân viên tiếp nhận có thể trích xuất nhầm. Vì vậy cần tách thêm giá trị nhận dạng máy với giá trị đã kiểm tra bằng mắt. Bản OCR không trở thành chứng cứ y khoa mới; nó chỉ là một cách biểu diễn tài liệu nguồn.

### 4.3. Khoảng thời gian và logic ba trạng thái

Giả sử điều khoản xét dấu hiệu trước mốc M = 01/01/2026:

| Khoảng khởi phát được hỗ trợ | Quan hệ thời gian với M | Hướng xử lý |
|---|---|---|
| 10/12/2025 đến 20/12/2025 | Toàn bộ trước M | Kiểm tra tiếp các điều kiện còn lại của định nghĩa, không chỉ dừng ở ngày |
| 10/01/2026 đến 15/01/2026 | Toàn bộ sau M | Không dùng khoảng này để kết luận có triệu chứng trước M |
| 20/12/2025 đến 10/01/2026 | Cắt qua M | Chưa xác định được điều kiện trước M; cần làm rõ nếu có ý nghĩa quyết định |
| Không có nguồn đủ tin cậy | Chưa xác định | Không đổi thành “không có bệnh”; cũng không mặc định thành “có sẵn” |

Giá trị `chưa xác định` không phải trạng thái từ chối. Nó có thể dẫn tới yêu cầu bổ sung có mục tiêu, rà soát y khoa hoặc chuyển cấp quyết định. Thông báo cần nói rõ đang thiếu kết luận nào, không yêu cầu khách hàng “chứng minh không có mọi bệnh trước đây”.

### 4.4. Kiểm tra quan hệ y khoa thay vì tự suy diễn

Có ít nhất ba quan hệ khác nhau:

1. Triệu chứng cũ có thể tương thích với nhiều bệnh.
2. Hồ sơ chuyên môn xác nhận triệu chứng cũ có liên quan tới bệnh đang yêu cầu.
3. Hồ sơ chuyên môn còn xác nhận thời điểm và mức độ đủ đáp ứng định nghĩa hợp đồng.

Quan hệ thứ nhất chưa đủ thay thế hai quan hệ sau. Chẳng hạn, một lần đau đầu cũ không tự chứng minh mọi bệnh thần kinh được chẩn đoán sau đó đều có sẵn. Ngược lại, một chẩn đoán được lập muộn vẫn có thể kèm tài liệu rõ ràng cho thấy bệnh đã được điều trị trước mốc hiệu lực.

BA không thiết kế một bộ luật “cùng mã ICD thì cùng bệnh, khác mã thì bệnh mới” làm kết luận cuối cùng. Mã phục vụ sàng lọc và đối chiếu; chuyên môn y khoa và điều khoản quyết định mối liên hệ có ý nghĩa bảo hiểm.

## 5. Gói bằng chứng tối thiểu và cách giải quyết mâu thuẫn

### 5.1. Mỗi bằng chứng phải có địa chỉ truy ngược

Một bản ghi bằng chứng nên chứa:

| Nhóm dữ liệu | Nội dung cần lưu |
|---|---|
| Nhận diện | Mã bằng chứng, người được bảo hiểm, mã cơ sở y tế, đợt điều trị |
| Nội dung | Loại tài liệu, trang hoặc mục, nguyên văn phần liên quan ngắn gọn, chẩn đoán hoặc triệu chứng được nói đến |
| Thời gian | Ngày sự kiện được mô tả, ngày lập, ngày ký, ngày nhận; khoảng ngày nếu không chính xác |
| Nguồn | Cơ sở phát hành, người ghi hoặc ký theo tài liệu, kênh nhận và phương thức xác minh |
| Quan hệ | Bổ sung cho tài liệu nào, sửa nội dung nào, có xung đột với bằng chứng nào |
| Kiểm soát | Giá trị băm hoặc định danh bản tài liệu, phiên bản, người kiểm tra, kết quả kiểm tra |
| Sử dụng | Tiêu chí điều khoản nào được bằng chứng hỗ trợ hoặc phản bác; ai kết luận |

Không nên phát tán toàn bộ bệnh án cho mọi vai trò chỉ vì cùng tham gia xử lý yêu cầu. Nhân viên thanh toán có thể chỉ cần quyết định được duyệt và thông tin người nhận; chuyên viên y khoa cần phần hồ sơ liên quan. Đây là nguyên tắc thiết kế tối thiểu hóa truy cập trong bài, không thay thế việc xác định đầy đủ nghĩa vụ bảo vệ dữ liệu áp dụng cho hệ thống thực tế.

### 5.2. Không xếp hạng nguồn một cách máy móc

Bệnh án được lập gần thời điểm khám thường hữu ích, nhưng vẫn có thể ghi nhầm. Một thư giải trình lập muộn có thể làm rõ sai sót, nhưng cũng cần xác thực. Không có quy tắc tuyệt đối “bản mới nhất luôn đúng” hoặc “bệnh án đầu tiên không bao giờ sai”.

Trình tự đề xuất khi gặp mâu thuẫn có ảnh hưởng đến quyền lợi:

1. Chỉ ra đúng câu mâu thuẫn và quyết định có thể bị ảnh hưởng.
2. Kiểm tra có nhầm người, nhầm đợt điều trị hoặc lỗi OCR không.
3. Xác minh tài liệu theo quy trình và quyền truy cập hợp lệ.
4. Nếu cần, yêu cầu cơ sở phát hành làm rõ thông qua quy trình liên hệ được phép; không tự sửa tài liệu của cơ sở y tế.
5. Giữ bản gốc và gắn bản đính chính hoặc giải trình với nó.
6. Để người có thẩm quyền đánh giá tổng thể thay vì tự động lấy ngày sớm nhất.
7. Lưu lý do chấp nhận hoặc chưa chấp nhận việc giải trình, và tác động lên kết luận.

Trong hệ thống thực tế, việc yêu cầu thông tin từ bên ngoài phải đi đúng thẩm quyền, căn cứ và quy trình của doanh nghiệp. Tình huống học tập không tự tạo quyền truy cập bệnh án ngoài phạm vi được phép.

### 5.3. Yêu cầu bổ sung phải gắn với một khoảng trống

Yêu cầu kém: “Bổ sung toàn bộ hồ sơ bệnh tật từ trước đến nay”.

Yêu cầu có mục tiêu trong quy trình giả lập: “Hồ sơ tiếp nhận ngày 18/05 và phiếu khám ngày 12/05 mô tả thời gian xuất hiện triệu chứng khác nhau. Cần tài liệu làm rõ thời điểm triệu chứng liên quan đến chẩn đoán đang yêu cầu và nguồn của nội dung bệnh sử ngày 18/05”.

Chuyên viên cần phân biệt tài liệu bắt buộc theo điều khoản với tài liệu làm rõ một mâu thuẫn cụ thể. Mỗi yêu cầu bổ sung có mã, nội dung thiếu, lý do, ngày gửi, người tiếp nhận, kết quả đã nhận và trạng thái đánh giá. Nhận đủ một tệp đính kèm chưa đồng nghĩa đã giải quyết được khoảng trống.

### 5.4. Không đóng hồ sơ âm thầm vì đang xác minh

Trạng thái nên thể hiện đúng việc đang chờ:

- `CHO_BO_SUNG`: đã xác định tài liệu hoặc thông tin còn thiếu.
- `CHO_XAC_MINH_NGUON`: có tài liệu nhưng chưa xác nhận nguồn hoặc tính toàn vẹn.
- `CHO_Y_KIEN_Y_KHOA`: cần kết luận chuyên môn về quan hệ bệnh và thời điểm.
- `CHO_PHE_DUYET`: đủ căn cứ cho đề xuất, chưa có quyết định của cấp có thẩm quyền.
- `DA_QUYET_DINH`: đã chốt một phiên bản kết quả; có thể vẫn còn quy trình xem xét lại theo quy định.

Đây là bộ trạng thái thiết kế minh họa, không phải mã bắt buộc cho mọi doanh nghiệp. Đồng hồ xử lý, thông báo và thời hạn phải lấy từ luật, điều khoản và quy trình áp dụng. Không mặc định mọi lần bổ sung đều cho phép dừng hoặc đặt lại toàn bộ thời hạn.

## 6. Luồng ra quyết định cho một tình trạng bệnh

```mermaid
flowchart TD
    A[Nhận yêu cầu và nhận diện người được bảo hiểm] --> B[Liên kết sự kiện và đợt điều trị]
    B --> C[Chọn bộ hợp đồng có hiệu lực tại sự kiện]
    C --> D[Chốt định nghĩa và các mốc tham chiếu]
    D --> E[Lập dòng thời gian bằng chứng]
    E --> F{Đủ và nhất quán cho tiêu chí quyết định?}
    F -- Chưa --> G[Yêu cầu bổ sung đúng khoảng trống]
    G --> H[Xác minh nguồn và ý kiến y khoa khi cần]
    H --> E
    F -- Có --> I[Đánh giá từng nhánh định nghĩa bệnh có sẵn]
    I --> J[Đối chiếu chấp thuận riêng và loại trừ]
    J --> K[Phân loại bệnh đặc biệt theo phiên bản]
    K --> L[Kiểm tra thời gian chờ đúng mốc]
    L --> M{Chi phí thuộc phạm vi được xem xét?}
    M -- Không --> N[Lập lý do theo điều khoản và bằng chứng]
    M -- Có --> O[Tính tích lũy khấu trừ và hạn mức]
    O --> P[Kiểm tra trùng và cam kết hạn mức dùng chung]
    P --> Q[Phê duyệt và xác định người nhận]
    N --> R[Lưu quyết định và thông báo có giải thích]
    Q --> R
    R --> S{Có bằng chứng mới liên quan?}
    S -- Có --> T[Mở phiên bản xem xét lại có liên kết]
    T --> E
```

Luồng không cho phép vòng bổ sung vô hạn. Người phụ trách hồ sơ phải biết đang cần giải quyết tiêu chí nào, đã làm gì và khi nào chuyển cấp nếu chưa thể kết luận. Một lý do từ chối phải gắn với khoản chi hoặc quyền lợi bị ảnh hưởng; không dùng lý do mơ hồ “do bệnh sử” cho toàn bộ yêu cầu.

Đánh giá nghĩa vụ cung cấp thông tin có thể chạy song song theo một quy trình riêng. Nó không được bí mật thay đổi trạng thái hợp đồng bên dưới một quyết định quyền lợi mà không có quyết định, căn cứ và thẩm quyền tương ứng.

## 7. Mô hình kết quả: kết luận nào cần được lưu?

### 7.1. Bản đánh giá theo điều khoản

Thay vì một nhãn chung, nên lưu một bảng đánh giá có thể đọc được:

| Tiêu chí | Kết quả cho phép | Bằng chứng và lý do cần có |
|---|---|---|
| Đúng người và đúng bệnh | Có / Không / Chưa xác định | Liên kết nhận diện, chẩn đoán, đợt điều trị |
| Chẩn đoán hoặc điều trị trước mốc | Có / Không đủ căn cứ / Chưa xác định | Tài liệu, ngày, kết quả xác minh |
| Triệu chứng đáp ứng nhánh định nghĩa | Có / Không / Chưa xác định | Tính đặc thù, khoảng nhìn lại, quan hệ y khoa, các điều kiện bổ sung |
| Có chấp thuận riêng liên quan | Có / Không / Chưa xác định | Văn bản và phạm vi chấp thuận |
| Thuộc danh mục bệnh đặc biệt | Có / Không / Chưa xác định | Mục danh mục và phiên bản |
| Qua thời gian chờ | Có / Không / Chưa xác định / Không áp dụng | Mốc bắt đầu, ranh giới và ngày sự kiện |
| Phạm vi chi phí | Toàn bộ / Một phần / Không / Chưa quyết định | Tách theo dòng chi phí và quan hệ với bệnh |

“Không đủ căn cứ kết luận có sẵn” cần được dùng chính xác. Nó không phải một xác nhận y khoa rằng bệnh chắc chắn chưa tồn tại về mặt sinh học. Trong hồ sơ bảo hiểm, điều cần quyết định là đã có đủ cơ sở áp dụng đúng điều khoản hay chưa.

### 7.2. Tách kết luận bệnh và kết luận tiền

Một hồ sơ có thể đã xác định không thuộc loại trừ bệnh có sẵn nhưng số tiền vẫn chưa tính xong vì thiếu hóa đơn hoặc hạn mức đang được đối chiếu. Ngược lại, có đủ hóa đơn không có nghĩa bệnh đã thuộc phạm vi bảo hiểm.

Các đầu ra cần tách:

```text
Kết quả về điều kiện bảo hiểm
  -> Điều khoản áp dụng, bệnh, sự kiện, bằng chứng, người duyệt.
Kết quả về chi phí
  -> Chi phí yêu cầu, chi phí được xem xét, khoản bị loại, lý do.
Kết quả về hạn mức
  -> Khấu trừ còn lại, tỷ lệ chi trả, số tiền đã dùng, cam kết đang có.
Kết quả thanh toán
  -> Số được duyệt, số đã trả, người nhận, mã giao dịch, số còn phải trả.
```

Không dùng trường “số tiền đã trả” để ghi cả dự kiến, được duyệt và thực trả. Sự nhập nhằng này rất dễ làm một hồ sơ đang xác minh bệnh sử chiếm hoặc giải phóng sai hạn mức gia đình.

## 8. Ví dụ hoàn chỉnh: chẩn đoán sau hiệu lực, bệnh sử mâu thuẫn

### 8.1. Hợp đồng và vai trò giả lập

Hợp đồng học tập `GD-26-017` có bên mua bảo hiểm là chị Hương. Hai người được bảo hiểm là anh An và anh Bình. Người thụ hưởng Minh được chỉ định cho quyền lợi tử vong riêng; việc chỉ định này không tự làm Minh thành người nhận hoàn trả chi phí y tế của An.

Đối với quyền lợi chi phí y tế trong tình huống, điều khoản giả lập quy định thanh toán hoàn trả cho người được bảo hiểm đã chi trả chi phí, trừ trường hợp ủy quyền hợp lệ hoặc thanh toán trực tiếp theo thỏa thuận bảo lãnh. An trực tiếp trả viện phí, không có ủy quyền và không sử dụng bảo lãnh. Vì vậy người nhận khoản hoàn trả đang xét là An, không phải Hương chỉ vì Hương đóng phí và không phải Minh chỉ vì Minh có tên trong một chỉ định thụ hưởng khác.

Toàn bộ sự kiện dưới đây xảy ra trong thời gian hợp đồng liên tục có hiệu lực. Không có khoản BHYT, doanh nghiệp bảo hiểm khác hoặc nguồn tài trợ khác thanh toán cho các chi phí đang tính.

### 8.2. Bộ quy tắc giả lập MH-SK26/V1

Để người học tự giải được bài, sử dụng đúng các giả định sau, không nhập quy tắc của sản phẩm thật vào tình huống:

| Nội dung | Quy tắc chỉ dùng cho tình huống |
|---|---|
| Thời hạn năm bảo hiểm | Từ 00:00 ngày 01/01/2026 đến trước 00:00 ngày 01/01/2027, giờ Việt Nam |
| Sự kiện cho một đợt bệnh | Mốc triệu chứng khởi phát của đợt bệnh được kết luận dựa trên hồ sơ chuyên môn; chi phí có liên quan của đợt đó đi theo mốc này |
| Bệnh có sẵn, nhánh A | Bệnh đã được bác sĩ chẩn đoán hoặc điều trị trước 01/01/2026 |
| Bệnh có sẵn, nhánh B | Có triệu chứng đặc thù trong 36 tháng trước 01/01/2026; quan hệ với bệnh được y khoa xác nhận; và thẩm định xác nhận nếu đã biết thì phải từ chối hoặc chấp thuận có điều kiện |
| Hệ quả có sẵn | Loại trừ chi phí liên quan, trừ khi có văn bản chấp thuận riêng cho đúng tình trạng; không tự hủy toàn bộ hợp đồng |
| Nhóm đặc biệt trong bài | Polyp, khối u và sỏi hệ tiết niệu, theo danh mục giả lập đã được gắn mã; không coi đây là danh mục thật đầy đủ |
| Ranh giới chờ bệnh thường | Sự kiện từ 00:00 ngày 31/01/2026 trở đi mới vượt chờ |
| Ranh giới chờ bệnh đặc biệt | Sự kiện từ 00:00 ngày 01/04/2026 trở đi mới vượt chờ |
| Hạn mức | 50.000.000 đồng chi trả bảo hiểm/năm, dùng chung cho An và Bình |
| Khấu trừ | 6.000.000 đồng chi phí hợp lệ/người/năm; chỉ chi phí thuộc phạm vi được tính vào mức khấu trừ |
| Đồng chi trả | Sau khấu trừ, doanh nghiệp trả 80%, người được bảo hiểm chịu 20% |
| Thứ tự tính | Xác định chi phí hợp lệ → khấu trừ cá nhân còn lại → nhân 80% → giới hạn bởi hạn mức chi trả chung còn lại |
| Giới hạn phụ | Không có giới hạn phụ khác đối với các dòng chi phí trong bài |
| Hồ sơ bổ sung | Gắn cùng đợt bệnh và tính lại tích lũy; chỉ thanh toán phần tăng thêm chưa trả, không thu lại khấu trừ đã tính |
| Ưu tiên hạn mức | Chi phí được xem xét theo ngày phát sinh chi phí hợp lệ; trước lúc cam kết chi trả phải đối chiếu các hồ sơ cùng hạn mức. Toàn bộ hồ sơ bổ sung của An trong bài đã nhận và xử lý trước sự kiện mới của Bình |

Phiên bản V2 có hiệu lực với sự kiện từ 01/07/2026, nâng mức tối đa dành cho các sự kiện đủ điều kiện của V2 lên 80.000.000 đồng và thay đổi khấu trừ. V2 không áp dụng hồi tố cho các sự kiện trước ngày này, không đặt lại số đã dùng trong năm và không tạo một hạn mức gia đình mới tách rời. Các sự kiện cần tính trong bài đều trước 01/07; vì vậy không cần suy diễn cách phân bổ giữa các sự kiện V1 và V2 để giải bài.

Không có loại trừ riêng cho An. Tờ khai sức khỏe đã được lưu, không có thông tin chẩn đoán polyp trước hiệu lực trong phần tài liệu đã xác minh. Chưa có kết luận nào về cố ý kê khai sai.

### 8.3. Tài liệu tiếp nhận và điểm mâu thuẫn

| Mã | Ngày tài liệu / sự kiện | Nội dung giả lập và mức độ xác minh |
|---|---|---|
| E01 | 15/12/2025 | Phiếu khám vì khó tiêu, không ghi nhận chảy máu hoặc chẩn đoán polyp. Nguồn được xác minh; chuyên viên y khoa xác nhận không đủ cơ sở liên hệ riêng triệu chứng này với polyp đang yêu cầu |
| E02 | 12/05/2026 | Phiếu khám ghi người bệnh báo bắt đầu đi ngoài ra máu trong ngày; bác sĩ chỉ định kiểm tra. Nhân thân và nguồn đã xác minh |
| E03 | 16/05/2026 | Nội soi phát hiện polyp đại tràng; chẩn đoán được đối chiếu với kết quả chuyên môn liên quan |
| E04-bản gốc | 18/05/2026 | Phiếu tiếp nhận trước thủ thuật ghi bệnh sử “ra máu khoảng sáu tháng”; xung đột với E02 và có thể kéo mốc về trước hiệu lực |
| E05 | 20/05/2026 | Hồ sơ thủ thuật và điều trị; tổng hóa đơn ban đầu 44.000.000 đồng |
| E06 | Nhận 26/05/2026 | Văn bản làm rõ của cơ sở phát hành E04 xác nhận sai sót nhập liệu; nội dung đúng là sáu ngày trước ngày 18/05, liên kết đúng E04, người bệnh và người lập. Đã xác thực theo quy trình |
| E07 | 27/05/2026 | Người có thẩm quyền y khoa đánh giá E02, E03, E04, E06 và E01; kết luận mốc khởi phát của đợt yêu cầu là 12/05/2026, không có bằng chứng đáp ứng nhánh B trước hiệu lực |
| E08 | 28/05/2026 | Kết quả thẩm định hồ sơ xác nhận không có tài liệu chẩn đoán hoặc điều trị polyp trước 01/01; không đủ căn cứ áp dụng nhánh A; phê duyệt kết quả điều kiện bảo hiểm cho đợt này |

Việc E06 được chấp nhận không chỉ vì nó mới hơn. Căn cứ gồm: đúng cơ sở phát hành, đúng tài liệu cần làm rõ, xác định nội dung sai và nội dung đúng, nguồn được kiểm tra, và đánh giá y khoa đối chiếu được với các tài liệu khác. Nếu chỉ có một thư không xác minh được nguồn thì hồ sơ chưa đạt cùng mức căn cứ.

Mốc 12/05 là kết luận cho đợt yêu cầu theo quy tắc giả lập, không phải khẳng định polyp mới hình thành về mặt sinh học trong ngày đó. Không suy ra ngày phát bệnh bằng cách lấy kích thước tổn thương chia cho một tốc độ phát triển bệnh tự giả định.

### 8.4. Phân tích trước và sau khi làm rõ

Tại thời điểm chỉ có E01 đến E05:

- Nhánh A chưa có tài liệu chẩn đoán hoặc điều trị trước hiệu lực.
- Nhánh B có mâu thuẫn đáng kể về thời điểm; E04 không được bỏ qua nhưng cũng chưa đủ để kết luận khi đang xung đột với E02.
- Trạng thái phù hợp là chờ làm rõ bằng chứng có mục tiêu, không tự động từ chối và không tự động chấp nhận.
- Phần được duyệt chi trả chưa được ghi nhận là thực trả hoặc trừ vĩnh viễn vào hạn mức.

Sau khi E06 được xác minh và E07, E08 được phê duyệt:

| Kiểm tra | Kết quả trong tình huống | Lý do |
|---|---|---|
| Bệnh có sẵn nhánh A | Không có đủ căn cứ áp dụng | Không có chẩn đoán, điều trị polyp trước mốc trong hồ sơ đã xác minh |
| Bệnh có sẵn nhánh B | Không đáp ứng theo kết quả đánh giá | Ghi nhận sáu tháng đã được làm rõ là lỗi; khó tiêu tháng 12 không đủ quan hệ đặc thù; kết luận chuyên môn hỗ trợ ngày 12/05 |
| Bệnh đặc biệt | Có | Polyp thuộc danh mục giả lập V1 |
| Vượt thời gian chờ | Có | Ngày 12/05 sau ranh giới 01/04 |
| Bộ hợp đồng | V1 | Sự kiện xảy ra trước 01/07; việc xử lý hoặc bổ sung sau không đổi phiên bản |
| Loại trừ riêng | Không có trong dữ kiện | Không tự tạo loại trừ từ nhận định sau phát hành |
| Nhánh cung cấp thông tin | Không có kết luận vi phạm | Không được đồng nhất bệnh sử cần làm rõ với cố ý kê khai sai |

Kết quả này chỉ cho phép chuyển sang đánh giá chi phí trong phạm vi. Nó không tự chấp nhận mọi khoản trên hóa đơn.

### 8.5. Lần giải quyết ban đầu

Trước hồ sơ của An, hồ sơ `B-00` của Bình đã được trả 15.000.000 đồng từ hạn mức gia đình. Với B-00, chi phí hợp lệ là 24.750.000 đồng, khấu trừ cá nhân của Bình là 6.000.000 đồng, số trả là `(24.750.000 − 6.000.000) × 80% = 15.000.000`. Vì vậy khấu trừ năm của Bình đã đủ, còn khấu trừ của An chưa được sử dụng.

Hồ sơ `A-01` của An có:

| Khoản | Số tiền | Xử lý |
|---|---:|---|
| Chi phí điều trị thuộc phạm vi | 40.000.000 | Được đưa vào cơ sở tính |
| Dịch vụ tiện ích ngoài phạm vi theo dữ kiện | 4.000.000 | Không được bảo hiểm, không tính vào khấu trừ |
| Tổng yêu cầu ban đầu | 44.000.000 | Không lấy toàn bộ làm chi phí hợp lệ |

Công thức lần đầu:

```text
Hạn mức gia đình còn trước A-01 = 50.000.000 − 15.000.000 = 35.000.000
Khấu trừ còn lại của An = 6.000.000
Sau khấu trừ = 40.000.000 − 6.000.000 = 34.000.000
Số tính theo tỷ lệ = 34.000.000 × 80% = 27.200.000
A-01 được duyệt = min(27.200.000; 35.000.000) = 27.200.000
Hạn mức còn sau khi A-01 đã trả = 7.800.000
```

Đồng chi trả của An trên phần sau khấu trừ là 6.800.000 đồng. Tổng An tự chịu ở lần đầu là `4.000.000 + 6.000.000 + 6.800.000 = 16.800.000 đồng`. Đối chiếu: `44.000.000 − 27.200.000 = 16.800.000`.

### 8.6. Hồ sơ bổ sung không phải một đợt bệnh mới

Ngày 10/06, An gửi chứng từ `S-01` cho 8.000.000 đồng chi phí hợp lệ liên quan cùng đợt điều trị. Một bản của S-01 đến qua ứng dụng, một bản qua kênh tiếp nhận khác. Hai bản có cùng người bệnh, cơ sở, số hóa đơn, ngày phát sinh và nội dung chi phí; đối chiếu xác nhận là cùng chứng từ, không phải hai khoản 8.000.000 đồng.

Phải liên kết S-01 vào A-01, ghi cả hai lần nhận nhưng chỉ nhận một khoản chi phí. Sau khi xác minh chi phí và quan hệ cùng đợt:

```text
Chi phí hợp lệ tích lũy của A-01 = 40.000.000 + 8.000.000 = 48.000.000
Khấu trừ năm của An đã tính cho đợt này = 6.000.000
Số theo tỷ lệ tích lũy = (48.000.000 − 6.000.000) × 80% = 33.600.000
Đã trả cho A-01 = 27.200.000
Phần tăng thêm trước giới hạn = 33.600.000 − 27.200.000 = 6.400.000
Hạn mức còn trước bổ sung = 7.800.000
Trả bổ sung = min(6.400.000; 7.800.000) = 6.400.000
Hạn mức gia đình còn lại = 1.400.000
```

Không tính `(8.000.000 − 6.000.000) × 80%` vì sẽ thu lại khấu trừ của An. Cũng không trả lại cả 33.600.000 đồng vì đó là số tích lũy, trong đó 27.200.000 đồng đã được trả.

Sau bổ sung, tổng hóa đơn của An là 52.000.000 đồng, tổng bảo hiểm chi trả 33.600.000 đồng. An tự chịu 18.400.000 đồng, gồm 4.000.000 ngoài phạm vi, 6.000.000 khấu trừ và 8.400.000 đồng chi trả. Bản chứng từ trùng không làm tăng tổng nào.

### 8.7. Một hồ sơ khác cùng dùng hạn mức

Ngày 25/06, Bình có sự kiện độc lập `B-02`, đã xác định đủ điều kiện bảo hiểm theo V1, chi phí hợp lệ 10.000.000 đồng và không có chi phí ngoài phạm vi. Không cộng đợt bệnh của Bình với đợt bệnh của An để xét bệnh có sẵn hoặc thời gian chờ. Hai hồ sơ chỉ liên hệ ở sổ hạn mức gia đình.

Khấu trừ năm của Bình đã đủ từ B-00, nên số tính theo tỷ lệ là 8.000.000 đồng. Do hạn mức còn 1.400.000 đồng, B-02 chỉ được trả 1.400.000 đồng; Bình tự chịu 8.600.000 đồng cho B-02.

| Ghi nhận chi trả | Số tiền bảo hiểm trả | Tổng đã dùng hạn mức | Hạn mức còn |
|---|---:|---:|---:|
| B-00 của Bình | 15.000.000 | 15.000.000 | 35.000.000 |
| A-01 lần đầu | 27.200.000 | 42.200.000 | 7.800.000 |
| A-01 bổ sung S-01 | 6.400.000 | 48.600.000 | 1.400.000 |
| B-02 của Bình | 1.400.000 | 50.000.000 | 0 |

Nếu hai chuyên viên cùng xử lý bổ sung A-01 và B-02 trước khi sổ được cập nhật, việc cả hai cùng thấy 7.800.000 đồng còn lại có thể gây duyệt vượt. Hệ thống phải kiểm tra lại trong cùng thao tác cam kết hạn mức, theo quy tắc ưu tiên giả lập đã nêu. Chỉ đọc số dư ở màn hình đầu rồi thanh toán sau là không đủ.

Khoản giữ chỗ nghiệp vụ cho một quyết định đang chờ trả phải phân biệt với đã trả. Khi chuyển giữ chỗ thành đã trả, không được trừ hạn mức lần thứ hai. “Giữ chỗ” ở đây là kiểm soát vận hành khoản sắp chi, không phải hướng dẫn hạch toán dự phòng nghiệp vụ bảo hiểm.

### 8.8. Ba lựa chọn thiết kế và lý do

**Lựa chọn 1: giữ E04 gốc, thêm quan hệ đính chính E06.** Nếu chỉ ghi đè “sáu tháng” thành “sáu ngày”, người kiểm tra sau không biết vì sao hồ sơ từng bị chờ và vì sao kết luận thay đổi. Giữ cả hai cho phép tái lập dòng thời gian và người có thẩm quyền chịu trách nhiệm về cách sử dụng chúng.

**Lựa chọn 2: lưu riêng đánh giá y khoa, áp dụng điều khoản và tính tiền.** Một bác sĩ có thể xác nhận quan hệ triệu chứng nhưng không tự quyết định hạn mức gia đình. Một nhân viên tính tiền không được suy ra bệnh có sẵn từ hóa đơn. Tách ba đầu ra làm rõ trách nhiệm, không phải để tạo ba kết quả mâu thuẫn không ai điều phối.

**Lựa chọn 3: tính bổ sung trên số tích lũy và liên kết một sổ hạn mức.** Điều này ngăn thu lại khấu trừ, trả lại phần đã trả và để nhiều hồ sơ tiêu cùng một số dư. Từng bước vẫn phải giữ dữ liệu chi phí gốc để giải thích vì sao số tích lũy thay đổi.

## 9. Các biến thể độc lập: đổi dữ kiện nào, đổi kết luận đó

Các biến thể dưới đây không cộng dồn vào sổ tiền ở mục 8. Mỗi biến thể bắt đầu lại từ dữ kiện riêng được nêu.

### 9.1. Có chẩn đoán trước hiệu lực nhưng đã khai đầy đủ

Giả sử có phiếu chẩn đoán đúng bệnh ngày 15/12/2025 và An đã nộp phiếu này cùng tờ khai. Có văn bản chấp thuận riêng trước phát hành, xác định bệnh được nhận bảo hiểm nhưng chỉ đủ điều kiện với sự kiện từ 01/04/2026 và vẫn chịu các giới hạn V1.

Khi sự kiện xảy ra 12/05/2026, không được từ chối chỉ vì nhánh A xác định có bệnh trước hiệu lực. Cần áp dụng đúng nội dung chấp thuận riêng và điều kiện còn lại. Đồng thời, đây không phải bằng chứng An cố ý giấu bệnh, vì dữ kiện cho biết bệnh đã được kê khai.

Nếu văn bản chỉ là thư xác nhận “đã nhận hồ sơ” thì không được coi là chấp thuận bảo hiểm cho bệnh. Phải xác minh đúng loại văn bản và thẩm quyền phát hành.

### 9.2. Bệnh đặc biệt phát sinh trong chờ, điều trị sau chờ

Theo đúng quy tắc giả lập V1, một đợt polyp có mốc sự kiện đã được xác định là 20/03/2026, thủ thuật 10/04/2026. Mốc sự kiện nằm trước ranh giới 01/04, nên việc điều trị sau ranh giới không tự làm đợt đó vượt chờ.

Kết luận này dựa trên giả định V1 xét mốc khởi phát của đợt bệnh. Không dùng nó cho sản phẩm khác có cách định nghĩa sự kiện hoặc thời gian chờ khác. Cũng không mặc định một lần điều trị muộn luôn thuộc cùng đợt; quan hệ đợt bệnh phải có căn cứ riêng.

### 9.3. Tài liệu bổ sung không giải quyết mâu thuẫn

Giả sử An gửi thêm hóa đơn có dấu nhưng không có E06 và không có kết luận làm rõ bệnh sử. Hóa đơn có thể giúp xác minh chi phí, không chứng minh câu “sáu tháng” trong E04 là sai. Hồ sơ bệnh sử vẫn chưa đủ để chốt mốc.

Chuyên viên cần phản hồi rằng đã nhận bổ sung về chi phí nhưng điểm mâu thuẫn thời gian chưa được giải quyết. Không mở lại yêu cầu hóa đơn đã đáp ứng; không đánh dấu toàn bộ gói bổ sung là “không hợp lệ” khiến khách hàng phải nộp lại những phần đã được xác minh.

### 9.4. Khoảng khởi phát cắt qua ngày hiệu lực

Một hồ sơ khác chỉ đủ xác định triệu chứng đặc thù xuất hiện trong khoảng 20/12/2025 đến 10/01/2026. Nếu nhánh định nghĩa yêu cầu triệu chứng trước ngày 01/01, khoảng này chưa trả lời được điều kiện đó.

Không chọn 20/12 vì “thận trọng cho doanh nghiệp”, cũng không chọn 10/01 vì “có lợi cho khách hàng”. Phải ghi rõ bất định, xem có nguồn đủ sức thu hẹp khoảng hay không và chuyển người có thẩm quyền quyết định theo quy trình nếu chưa làm rõ được. BA không tự đặt một quy tắc phân xử bất lợi trong đặc tả.

### 9.5. Bằng chứng mới sau khi đã trả

Giả sử một tài liệu được xác thực sau thanh toán có vẻ mâu thuẫn với căn cứ cũ. Hệ thống tạo phiên bản xem xét lại, không sửa lịch sử để biến giao dịch đã trả thành chưa từng xảy ra. Trước khi thu hồi, bù trừ hoặc thay đổi trạng thái hợp đồng phải có kết luận và thẩm quyền thích hợp theo căn cứ áp dụng.

Về dữ liệu, cần giữ số đã trả, khoản đang tranh luận, kết quả xem xét mới và giao dịch điều chỉnh nếu được phê duyệt. Không phát sinh một khoản “âm” tự động chỉ vì mô hình sàng lọc vừa thay đổi phân loại bệnh.

## 10. Đặc tả yêu cầu nghiệp vụ và tiêu chí chấp nhận

### 10.1. Các quy tắc cần diễn đạt rõ

| Mã | Yêu cầu nghiệp vụ trong thiết kế minh họa |
|---|---|
| BR-01 | Đánh giá bệnh gắn với người được bảo hiểm, tình trạng bệnh, lớp quyền lợi và phiên bản hợp đồng; không dùng nhãn ở cấp khách hàng cho mọi yêu cầu |
| BR-02 | Mỗi tiêu chí về bệnh có sẵn có thể là đúng, không đáp ứng hoặc chưa xác định; thiếu dữ liệu không được chuyển ngầm thành đúng hoặc sai |
| BR-03 | Mốc triệu chứng, chẩn đoán, điều trị, lập tài liệu và nhận tài liệu được lưu riêng, hỗ trợ khoảng ngày |
| BR-04 | Mọi kết luận về mốc phát bệnh dùng để quyết định phải có nguồn, lý do và người có thẩm quyền phê duyệt |
| BR-05 | Danh mục bệnh đặc biệt được quản lý phiên bản; ánh xạ không đủ chắc chắn phải chuyển rà soát chuyên môn |
| BR-06 | Tài liệu đính chính liên kết bản gốc; bản gốc không bị ghi đè hoặc xóa khỏi chuỗi kiểm tra |
| BR-07 | Yêu cầu bổ sung có khoảng trống cụ thể; mỗi tài liệu nhận được có kết quả đánh giá riêng |
| BR-08 | Từ chối, chấp nhận một phần hoặc đề nghị xem xét lại phải có lý do theo quyền lợi và phần chi phí bị tác động |
| BR-09 | Nghi vấn nghĩa vụ kê khai không tự động hủy hợp đồng hoặc từ chối các bệnh khác |
| BR-10 | Bổ sung chi phí cùng đợt được tính tích lũy; kiểm tra trùng chứng từ trước khi cập nhật tổng |
| BR-11 | Kiểm soát hạn mức dùng chung ở thời điểm cam kết chi, phân biệt giữ chỗ, đã duyệt và đã trả |
| BR-12 | Thay đổi kết luận không xóa phiên bản quyết định trước; giao dịch điều chỉnh cần liên kết và phê duyệt |

### 10.2. Tiêu chí chấp nhận cụ thể

**AC-01: chẩn đoán muộn không tự động là bệnh mới.** Cho hồ sơ có chẩn đoán 16/05 và tài liệu điều trị cùng bệnh đã xác minh ngày 15/12 năm trước, khi đánh giá theo định nghĩa giả lập V1 thì hệ thống phải đưa bằng chứng điều trị trước mốc vào nhánh A. Không được bỏ qua bằng chứng chỉ vì ngày chẩn đoán hiện tại sau hiệu lực.

**AC-02: triệu chứng không đặc thù không tự thành bệnh có sẵn.** Cho E01 với kết luận chuyên môn không đủ liên hệ riêng tới polyp, hệ thống không được tự gán nhánh B là đúng chỉ vì E01 trước 01/01. Nếu còn tiêu chí chưa có kết quả thì hiển thị đúng tiêu chí đó, không tạo một kết luận y khoa thay người phụ trách.

**AC-03: mâu thuẫn quan trọng ngăn chốt tự động.** Với E02 và E04 gốc, chưa có E06, khi hai mốc có khả năng thay đổi kết quả trước hoặc sau hiệu lực thì hồ sơ cần được đưa vào luồng làm rõ; nhật ký ghi rõ xung đột và nguồn. Không phát hành kết quả tự động chỉ dựa trên ngày sớm hơn.

**AC-04: đính chính có truy vết.** Khi nhận E06, hệ thống giữ E04 gốc, tạo quan hệ làm rõ, lưu kết quả xác minh E06 và yêu cầu phê duyệt kết luận mới. Người xem được cấp quyền có thể tái lập được chuỗi E04 → E06 → E07 → E08.

**AC-05: dùng đúng bản sự kiện cũ.** Với sự kiện 12/05, hồ sơ bổ sung được xử lý sau 01/07 nhưng không có căn cứ chuyển tiếp hồi tố, hệ thống vẫn dùng V1 để tính A-01. Không dùng hạn mức V2 hoặc đặt lại khấu trừ.

**AC-06: không trừ hai lần khấu trừ.** Với A-01 đã trả 27.200.000 và bổ sung S-01 hợp lệ 8.000.000, không có chi trả chen giữa, kết quả bổ sung là 6.400.000. Số tính theo tỷ lệ tích lũy là 33.600.000; phần đã trả không được thanh toán lại.

**AC-07: một chứng từ đến hai kênh.** Khi nhận S-01 lần hai, hệ thống giữ thêm lần nhận nhưng tổng chi phí hợp lệ A-01 vẫn là 48.000.000. Nếu hai bản chỉ giống số tiền mà khác số hóa đơn hoặc nội dung chưa rõ, chỉ cảnh báo cần đối chiếu chứ không tự xóa một bản.

**AC-08: hạn mức dùng chung.** Sau B-00, A-01 và bổ sung đã trả, B-02 có số theo tỷ lệ 8.000.000 nhưng chỉ được cam kết 1.400.000. Hai thao tác đồng thời phải không làm tổng đã trả cộng cam kết chưa trả vượt hạn mức áp dụng.

**AC-09: nhận bổ sung khác với giải quyết điểm thiếu.** Khi có hóa đơn mới nhưng chưa có bằng chứng làm rõ thời gian, phần chi phí được đánh dấu đã nhận hoặc đã kiểm tra; điểm thiếu về mốc bệnh vẫn còn. Không đặt lại mọi điểm thiếu thành chưa nhận.

**AC-10: người nhận không suy từ người đóng phí.** Với dữ kiện An trực tiếp trả viện phí, không có ủy quyền hoặc bảo lãnh, người nhận hoàn trả là An theo quy tắc giả lập. Thay người nhận phải qua kiểm tra căn cứ, không chỉ sửa tài khoản theo người nộp hồ sơ.

**AC-11: thay đổi kết luận sau thanh toán.** Khi có bằng chứng mới được xác minh, hệ thống tạo phiên bản xem xét lại nhưng số đã trả 33.600.000 của An vẫn là một sự kiện lịch sử. Không tự ghi một khoản thu hồi hoặc thay đổi hiệu lực hợp đồng nếu chưa có quyết định riêng được phê duyệt.

### 10.3. Câu hỏi phải chốt với chủ sản phẩm và bộ phận chuyên môn

Trước khi triển khai, BA phải có câu trả lời được phê duyệt cho các điểm cụ thể:

- Định nghĩa bệnh có sẵn của từng lớp quyền lợi có yêu cầu người được bảo hiểm đã biết bệnh không, hay có điều kiện khác?
- Khoảng nhìn lại tính từ ngày nào? Có áp dụng lại khi khôi phục hoặc tăng quyền lợi không, và cho phần nào?
- Mốc để so thời gian chờ là phát bệnh, chẩn đoán, điều trị, nhập viện hay một định nghĩa sự kiện khác?
- Danh mục bệnh đặc biệt có điều kiện bổ sung hoặc loại trừ phạm vi nào không?
- Chấp thuận riêng có thể làm thay đổi điều gì, do ai phê duyệt, hiệu lực từ lúc nào?
- Chứng cứ mâu thuẫn được chuyển cấp ra sao? Ai có quyền kết luận y khoa, ai áp dụng điều khoản?
- Điều kiện xác định hồ sơ đầy đủ, thời hạn giải quyết và cách xử lý chậm do bổ sung được căn cứ ở đâu?
- Thứ tự ưu tiên hạn mức dùng chung và xử lý hồ sơ bổ sung đến muộn là gì?
- Khi có quyết định điều chỉnh, ai được phép thu hồi, bù trừ hoặc thay đổi hiệu lực và thông báo thế nào?

Đây là các khoảng trống cần được chốt, không phải chỗ BA tự dùng một quy tắc “thông lệ” để điền.

## Lỗi thường gặp và cách sửa

| Làm sai | Hậu quả trong bảo hiểm | Cách sửa |
|---|---|---|
| Lấy ngày nhập viện làm ngày phát bệnh cho mọi sản phẩm | Bỏ lọt điều kiện thời gian chờ hoặc gắn sai năm bảo hiểm | Lưu các mốc độc lập, chọn mốc theo định nghĩa sự kiện |
| Có tên bệnh sau hiệu lực thì mặc định không có sẵn | Bỏ qua chẩn đoán, điều trị hoặc triệu chứng trước đó đáp ứng định nghĩa | Đánh giá từng nhánh và từng nguồn bằng chứng |
| Một triệu chứng chung trước hiệu lực thì từ chối | Gán quan hệ y khoa không có căn cứ, dễ từ chối sai | Cần kết luận chuyên môn và đủ điều kiện của nhánh triệu chứng |
| Coi bệnh đặc biệt là bệnh có sẵn | Áp dụng sai loại trừ hoặc bỏ qua chấp thuận | Lưu hai phân loại riêng theo điều khoản |
| Coi bệnh đặc biệt là bệnh hiểm nghèo được trả khoản cố định | Duyệt sai quyền lợi và tiêu chuẩn sự kiện | Đọc đúng quyền lợi, danh mục và định nghĩa tương ứng |
| Chọn ngày sớm nhất từ mọi tài liệu | Biến nhầm lẫn nhập liệu thành kết luận bất lợi | Xử lý xung đột, xác minh và lưu lý do chọn căn cứ |
| Bản đính chính mới đến thì xóa bản gốc | Mất dấu cơ sở quyết định, không tái lập được hồ sơ | Giữ bản gốc và quan hệ đính chính có thẩm quyền |
| Nhận thêm một tệp là đóng mọi yêu cầu bổ sung | Khoảng trống về bệnh sử vẫn còn nhưng hồ sơ bị chốt sớm | Theo dõi từng điểm thiếu và kết quả đánh giá |
| Bệnh có sẵn thì gắn gian lận và hủy hợp đồng tự động | Lẫn điều kiện bảo hiểm với nghĩa vụ thông tin và hậu quả pháp lý | Tách quy trình, căn cứ, thẩm quyền và thông báo |
| Dùng điều khoản đang bán tại ngày xử lý | Áp dụng sai định nghĩa, chờ hoặc hạn mức cho sự kiện cũ | Khóa bộ căn cứ theo sự kiện và điều khoản chuyển tiếp |
| Bổ sung chi phí thì áp lại toàn bộ khấu trừ | Người được bảo hiểm bị chịu khấu trừ hai lần | Tính tích lũy theo đúng đơn vị khấu trừ, trừ phần đã trả |
| Mỗi người trong gia đình đều được dùng toàn bộ hạn mức chung | Chi vượt tổng trách nhiệm đã thỏa thuận | Dùng một sổ hạn mức có khóa cam kết và liên kết mọi hồ sơ |
| Cùng số tiền là chứng từ trùng | Loại nhầm hai chi phí độc lập | Đối chiếu người bệnh, hóa đơn, cơ sở, ngày, dòng dịch vụ và quan hệ chứng từ |
| Tiết lộ cả bệnh án cho người nhận thanh toán | Lộ thông tin vượt nhu cầu công việc | Tách quyền xem tài liệu với quyền xem kết quả và thanh toán |

## Bài thực hành

### Bài 1. Chẩn đoán sau hiệu lực nhưng có điều trị trước đó

Hợp đồng giả lập có hiệu lực 01/01/2026. Nhánh A định nghĩa bệnh có sẵn là bệnh đã được bác sĩ chẩn đoán hoặc điều trị trước ngày này. Hồ sơ hiện tại có chẩn đoán bệnh X ngày 10/02/2026; phiếu điều trị ngày 10/12/2025 đã được xác minh là của cùng người, cùng bệnh X. Người bệnh đã khai bệnh X lúc tham gia. Chưa có dữ liệu về văn bản chấp thuận riêng.

Hãy trả lời: nhánh A có căn cứ không, đã được phép kết luận gian lận chưa, và cần kiểm tra gì trước khi kết luận phạm vi?

<details>
<summary>Đáp án gợi ý Bài 1</summary>

Có căn cứ cho nhánh A theo định nghĩa giả lập vì có điều trị đúng bệnh trước hiệu lực, không phụ thuộc việc chẩn đoán trong hồ sơ hiện tại được lập sau đó. Không được kết luận gian lận từ dữ kiện này; đề cho biết bệnh đã được khai. Cần lấy đúng bộ hợp đồng, văn bản chấp thuận hoặc loại trừ riêng, điều kiện thời gian chờ và phạm vi chi phí. Thiếu dữ liệu về chấp thuận không đồng nghĩa chắc chắn không có chấp thuận.

</details>

### Bài 2. Khoảng triệu chứng chưa đủ chính xác

Một điều khoản giả lập xét triệu chứng đặc thù trước 01/01/2026, đồng thời yêu cầu quan hệ y khoa với bệnh yêu cầu. Tài liệu xác minh chỉ hỗ trợ khoảng xuất hiện triệu chứng 25/12/2025 đến 08/01/2026. Bác sĩ đã xác nhận quan hệ với bệnh, nhưng chưa thể thu hẹp ngày hơn. Không có chẩn đoán hoặc điều trị trước hiệu lực.

Có thể tự chọn ngày 25/12 để từ chối không? Cần lưu những gì và chuyển việc gì?

<details>
<summary>Đáp án gợi ý Bài 2</summary>

Không. Quan hệ y khoa đã có nhưng điều kiện triệu chứng trước mốc vẫn chưa xác định vì khoảng cắt qua mốc. Lưu khoảng ngày, nguồn, kết luận quan hệ, phần còn bất định và ảnh hưởng dự kiến tới quyền lợi. Kiểm tra còn nguồn hợp lệ nào giải quyết được điểm thiếu hay không; nếu không, chuyển người có thẩm quyền theo quy trình. Không thay sự thiếu chắc chắn bằng ngày có lợi cho một bên và không coi thiếu tài liệu tự động là hành vi gian lận.

</details>

### Bài 3. Bệnh đặc biệt và ranh giới chờ

Sản phẩm giả lập coi polyp là bệnh đặc biệt. Chỉ sự kiện từ 00:00 ngày 01/04/2026 trở đi mới vượt chờ; sự kiện được xác định bằng mốc khởi phát của đợt bệnh. Hồ sơ C có mốc đã xác định 31/03/2026, phẫu thuật 05/04/2026. Hồ sơ D độc lập có mốc đã xác định 01/04/2026, điều trị 07/04/2026. Cả hai không có bệnh có sẵn, không có loại trừ riêng.

Hồ sơ nào vượt điều kiện chờ? Việc vượt chờ đã bảo đảm trả toàn bộ hóa đơn chưa?

<details>
<summary>Đáp án gợi ý Bài 3</summary>

C không vượt chờ; D vượt điều kiện chờ ở ranh giới đã cho. Không lấy ngày phẫu thuật của C để dời mốc. D vẫn phải qua các điều kiện phạm vi khác và tính chi phí, khấu trừ, đồng chi trả, hạn mức. Đây là kết quả theo quy tắc giả lập, không phải quy tắc ranh giới dùng chung cho mọi sản phẩm thật.

</details>

### Bài 4. Bổ sung và chứng từ trùng

Một người được bảo hiểm có khấu trừ 4.000.000 đồng/người/năm, doanh nghiệp trả 75% phần sau khấu trừ, hạn mức còn đủ và không có giới hạn khác. Đợt Q lần đầu có chi phí hợp lệ 20.000.000 đồng, đã trả 12.000.000 đồng. Sau đó có thêm một hóa đơn hợp lệ 8.000.000 đồng cho cùng đợt, gửi hai kênh; xác minh là cùng một hóa đơn. Không có chi phí ngoài phạm vi.

Tính số trả bổ sung và tổng số tự chịu. Nêu hai lỗi tính thường gặp.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

Tổng hợp lệ là 28.000.000 đồng, không phải 36.000.000. Tổng theo tỷ lệ là `(28.000.000 − 4.000.000) × 75% = 18.000.000`. Bổ sung là `18.000.000 − 12.000.000 = 6.000.000`. Tổng tự chịu là `28.000.000 − 18.000.000 = 10.000.000`, gồm 4.000.000 khấu trừ và 6.000.000 đồng chi trả. Hai lỗi là thu lại khấu trừ 4.000.000 ở lần bổ sung hoặc tính hai bản hóa đơn thành hai chi phí; một lỗi khác là thanh toán lại toàn bộ số tích lũy 18.000.000.

</details>

### Bài 5. Hai hồ sơ và một số dư

Một gia đình còn 9.000.000 đồng hạn mức chi trả chung, chưa có cam kết chưa trả. Hồ sơ U có số dự kiến được trả 6.000.000; hồ sơ V độc lập có số dự kiến 7.000.000. Cả hai đã vượt điều kiện bệnh sử và thời gian chờ. Quy tắc giả lập ưu tiên theo ngày phát sinh chi phí hợp lệ; chi phí của U trước V. Hai chuyên viên bấm duyệt gần như đồng thời.

Nêu số tối đa được cam kết cho từng hồ sơ và điều kiện hệ thống phải bảo vệ. Nếu U mới ở trạng thái chờ xác minh bệnh sử thì có được ghi ngay là đã trả 6.000.000 không?

<details>
<summary>Đáp án gợi ý Bài 5</summary>

Theo thứ tự đã cho, U được cam kết 6.000.000, V tối đa 3.000.000. Tổng cam kết và đã trả từ số dư này không vượt 9.000.000; hệ thống kiểm tra và ghi nhận trong một thao tác kiểm soát chung thay vì hai lần đọc số dư độc lập. Khi giữ chỗ chuyển thành thực trả không trừ lần nữa. Nếu U còn chờ xác minh thì không được ghi là đã trả; mọi cơ chế giữ chỗ trong lúc chờ phải có quy tắc riêng và không được làm giả lịch sử thanh toán.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bệnh được chẩn đoán sau ngày hiệu lực vẫn có thể cần xem xét điều khoản bệnh có sẵn?
2. Một bệnh thuộc danh mục đặc biệt có tự bị loại trừ vĩnh viễn không?
3. Tại sao ngày nhận tài liệu không được dùng thay ngày xảy ra sự kiện?
4. Trong tình huống An, vì sao phiếu khó tiêu tháng 12 chưa đủ kết luận polyp có sẵn?
5. E06 làm rõ E04 như thế nào mà vẫn cần E07 và E08?
6. Vì sao tiền đã trả cho Bình không làm khấu trừ cá nhân của An được coi là đã đủ?
7. Ai là người nhận khoản hoàn trả chi phí y tế của An theo dữ kiện, và ai không tự có quyền nhận chỉ vì đóng phí hoặc được chỉ định ở quyền lợi khác?
8. Khi bằng chứng mới xuất hiện sau thanh toán, những dữ liệu lịch sử nào không được xóa?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–8</summary>

1. Định nghĩa có thể xét chẩn đoán, điều trị hoặc triệu chứng đáp ứng điều kiện trước mốc; ngày chẩn đoán hiện tại chỉ là một mốc bằng chứng.
2. Không. Phải đọc hệ quả của danh mục, thời gian chờ, chấp thuận riêng và loại trừ của đúng sản phẩm.
3. Tài liệu có thể được nộp muộn để mô tả một sự kiện cũ; ngày doanh nghiệp biết thông tin không tự đổi bộ điều khoản của sự kiện.
4. Nguồn đúng nhưng triệu chứng không đủ đặc thù và chưa được xác nhận quan hệ cần thiết với bệnh đang yêu cầu; thời gian trước hiệu lực một mình chưa đủ.
5. E06 xác thực việc sửa nội dung bệnh sử; E07 đánh giá tổng thể chuyên môn và mốc đợt bệnh; E08 phê duyệt việc áp dụng tiêu chí bảo hiểm. Không coi đính chính là lệnh tự động trả tiền.
6. Khấu trừ tính theo người, hạn mức tính chung gia đình. B-00 dùng khấu trừ của Bình và làm giảm hạn mức chung, không dùng khấu trừ của An.
7. An nhận theo quy tắc giả lập vì đã trả viện phí, không có ủy quyền hoặc bảo lãnh. Hương và Minh không tự có quyền nhận khoản này chỉ từ các vai trò đã nêu.
8. Bằng chứng gốc, phiên bản quyết định, số đã duyệt, số thực trả và giao dịch liên quan phải được giữ. Mọi điều chỉnh cần kết luận mới, liên kết và thẩm quyền phù hợp.

</details>

## Checklist nghiệm thu

- [ ] Đã nhận diện đúng người được bảo hiểm và đúng đợt điều trị.
- [ ] Đã tách vai trò bên mua, người được bảo hiểm, người thụ hưởng và người nhận thanh toán.
- [ ] Đã xác định sự kiện theo định nghĩa của quyền lợi, không tự lấy ngày nhập viện.
- [ ] Đã chọn đúng phiên bản hợp đồng có hiệu lực với sự kiện.
- [ ] Đã kiểm tra sửa đổi, khôi phục, tăng quyền lợi và điều khoản chuyển tiếp liên quan.
- [ ] Đã đọc nguyên vẹn các nhánh định nghĩa bệnh có sẵn, kể cả điều kiện bổ sung.
- [ ] Đã xác định danh mục bệnh đặc biệt và phiên bản, không suy từ độ nặng của bệnh.
- [ ] Đã tách phân loại bệnh đặc biệt với bệnh hiểm nghèo và bệnh bẩm sinh.
- [ ] Đã lưu riêng ngày triệu chứng, chẩn đoán, điều trị, lập và nhận tài liệu.
- [ ] Đã giữ khoảng ngày và trạng thái chưa xác định khi nguồn chưa đủ chính xác.
- [ ] Đã xác minh người bệnh, nguồn tài liệu và nội dung có ảnh hưởng đến quyết định.
- [ ] Đã xử lý mâu thuẫn; không tự động chọn ngày sớm nhất hoặc tài liệu mới nhất.
- [ ] Đã giữ bản gốc và liên kết bản bổ sung, giải trình hoặc đính chính.
- [ ] Đã có đánh giá chuyên môn cho quan hệ triệu chứng và bệnh khi cần.
- [ ] Đã kiểm tra chấp thuận có điều kiện hoặc loại trừ riêng, đúng phạm vi và hiệu lực.
- [ ] Đã tính thời gian chờ đúng mốc và ranh giới theo điều khoản.
- [ ] Đã tách vấn đề bệnh có sẵn với xem xét nghĩa vụ cung cấp thông tin.
- [ ] Đã phân loại từng khoản chi phí trước khi tính tiền.
- [ ] Đã kiểm tra chứng từ trùng và tính bổ sung theo số tích lũy chưa trả.
- [ ] Đã kiểm tra khấu trừ đúng đơn vị và hạn mức dùng chung với mọi hồ sơ liên quan.
- [ ] Đã phân biệt giữ chỗ, đã duyệt và đã trả, không tiêu cùng số dư hai lần.
- [ ] Đã lưu căn cứ, người phê duyệt và lý do thông báo theo từng phần bị ảnh hưởng.
- [ ] Đã giới hạn quyền xem hồ sơ y tế theo nhu cầu công việc.
- [ ] Đã xác định cách tiếp nhận bằng chứng mới hoặc đề nghị xem xét lại mà không xóa lịch sử.

## Tài liệu tham khảo

1. [Luật Kinh doanh bảo hiểm, Văn bản hợp nhất 31/VBHN-VPQH năm 2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Đọc Điều 19 và 22 để phân biệt căn cứ loại trừ, nghĩa vụ thông tin và hậu quả pháp lý; không dùng một cờ bệnh có sẵn thay cho việc đánh giá đầy đủ các điều kiện luật định.
2. [Sun Life Việt Nam, Quy tắc và Điều khoản Sống Chất 2.0](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-dieu-khoan-song-chat-2.0.pdf). Đối chiếu định nghĩa tại Điều 23, trang 25 và phần thời gian chờ ở cuối tài liệu. Đây là ví dụ một bộ quy tắc cụ thể, không phải mẫu điều khoản cho toàn thị trường.
3. [Bảo hiểm Bảo Việt, trang chính thức sản phẩm Bảo Việt An Gia](https://baovietonline.com.vn/vi/bao-hiem-ca-nhan/1/bao-viet-an-gia.htm.html). Đối chiếu mục thời gian chờ và đường dẫn tài liệu sản phẩm; trang giới thiệu được dùng làm đối chứng cách phân nhóm, không thay bộ hợp đồng đã giao kết.

Các nguồn được đối chiếu ngày 17/12/2026. Tình huống MH-SK26, các trạng thái, công thức, ranh giới ngày và tiêu chí chấp nhận trong bài là thiết kế học tập độc lập, đã nêu giả định để tự giải. Khi áp dụng vào sản phẩm thật phải thay bằng điều khoản, bộ hồ sơ và kết luận chuyên môn có thẩm quyền tương ứng; không mang con số hoặc kết luận của An sang hồ sơ khác.
