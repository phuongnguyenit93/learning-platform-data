# So sánh phương án thay đổi số tiền bảo hiểm hoặc mức khấu trừ

> Một phương án có phí thấp hơn chưa chắc chuyển giao được nhiều rủi ro hơn: phần tiết kiệm có thể đến từ trần bảo hiểm thấp hơn hoặc phần tổn thất khách hàng phải tự chịu cao hơn. Bảng so sánh có ích phải giải thích cả chênh lệch phí, số tiền chi trả minh họa, phần tự chịu và điều kiện để các con số đó có hiệu lực.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt số tiền bảo hiểm, giới hạn trách nhiệm, giới hạn phụ, mức khấu trừ và phần tổn thất tự chịu.
2. Thiết lập mặt bằng so sánh để nhận biết tác động của việc thay đổi một tham số hoặc đồng thời nhiều tham số.
3. Lập bảng minh họa theo nhiều mức tổn thất, không đánh đồng quyền lợi tối đa với số tiền chắc chắn được chi trả.
4. Nhận diện trường hợp thay đổi số tiền bảo hiểm kéo theo thay đổi mức khấu trừ tính theo tỷ lệ, giới hạn phụ, điều kiện thẩm định hoặc phạm vi bảo hiểm.
5. Xác định phiên bản hợp đồng áp dụng theo thời điểm sự kiện và phân biệt báo giá với thay đổi đã có hiệu lực.
6. Kiểm chứng ảnh hưởng của hồ sơ bổ sung, yêu cầu trùng và nhiều hồ sơ sử dụng chung một hạn mức.
7. Viết điều kiện nghiệp vụ và tiêu chí nghiệm thu cho chức năng so sánh phương án bảo hiểm.

## 1. Bối cảnh và phạm vi bài học

Bài học thuộc nghiệp vụ **báo giá và minh họa bảo hiểm**. Không nhắc lại cách viết yêu cầu BA tổng quát; trọng tâm là ý nghĩa bảo hiểm của các dữ liệu, phép tính và quyết định cần thể hiện.

Các doanh nghiệp, hợp đồng, mức phí, xác suất và điều khoản trong ví dụ đều **giả lập để học tập**, không phải báo giá thị trường hoặc tư vấn chọn sản phẩm cho một cá nhân. Các công thức chỉ đúng khi thỏa mãn bộ giả định được công bố bên cạnh. Kết quả minh họa không thay thế thẩm định, quy tắc sản phẩm, hợp đồng đã giao kết hoặc quyết định giải quyết quyền lợi.

## 2. Hai đòn bẩy khác nhau: trần bảo vệ và phần giữ lại

### 2.1. Không đọc tất cả các con số như cùng một loại hạn mức

| Khái niệm | Câu hỏi nghiệp vụ | Điều cần ghi rõ khi so sánh |
|---|---|---|
| Số tiền bảo hiểm | Đối tượng hoặc quyền lợi được bảo hiểm với số tiền bao nhiêu? | Theo người, tài sản, địa điểm, quyền lợi hay cả hợp đồng; đồng tiền và thời kỳ |
| Giới hạn mỗi sự kiện | Với một sự kiện thuộc phạm vi, doanh nghiệp bảo hiểm có thể trả tối đa bao nhiêu? | Là trần khoản chi trả hay trần cơ sở tính trước khấu trừ |
| Tổng hạn mức trong kỳ | Nhiều sự kiện cùng kỳ có thể sử dụng tổng cộng bao nhiêu? | Kỳ tích lũy, cách giảm trừ, cơ chế khôi phục nếu có |
| Giới hạn phụ | Một loại tổn thất cụ thể bị giới hạn riêng thế nào? | Nằm trong hay ngoài giới hạn chính; là số cố định hay tỷ lệ của số tiền bảo hiểm |
| Mức khấu trừ | Phần nào của tổn thất thuộc phạm vi được giữ lại cho bên được bảo hiểm tự chịu? | Số cố định, tỷ lệ, mức tối thiểu/tối đa; áp dụng mỗi sự kiện hay tích lũy trong kỳ |
| Phần tự chịu minh họa | Sau khi xét toàn bộ giả định, bên chịu tổn thất còn phải gánh bao nhiêu? | Có thể gồm khấu trừ, vượt trần, phần không được bảo hiểm và các khoản khác |
| Phí bảo hiểm | Chi phí để có phương án trong thời kỳ báo giá là bao nhiêu? | Phí cả kỳ hay phí bổ sung; thuế, phụ phí, giảm phí và lịch thanh toán |

**Mức khấu trừ không phải toàn bộ phần tự chịu.** Nếu tổn thất thuộc phạm vi là 1.200 triệu đồng, khấu trừ 10 triệu nhưng trần chi trả chỉ 1.000 triệu, phần tự chịu trong mô hình của bài là 200 triệu, không phải 10 triệu.

Cũng không mặc định số tiền bảo hiểm bằng giới hạn mỗi sự kiện hoặc tổng hạn mức năm. Trong tình huống chính của bài, ba đại lượng này được đặt bằng nhau để dễ phân tích; đó là cấu hình giả lập, không phải định nghĩa chung.

### 2.2. Thay đổi số tiền bảo hiểm trả lời câu hỏi nào?

Tăng số tiền bảo hiểm có thể mở rộng khả năng đáp ứng tổn thất lớn nếu các điều kiện khác cho phép. Tuy nhiên, mức tăng danh nghĩa chưa cho biết mức tăng thực tế của khoản chi trả:

- Tổn thất nhỏ có thể vẫn chịu cùng khấu trừ nên khoản chi trả không đổi.
- Một giới hạn phụ không tăng có thể tiếp tục chặn khoản chi trả.
- Một loại rủi ro bị loại trừ không trở thành được bảo hiểm chỉ vì số tiền bảo hiểm tăng.
- Nếu tổng hạn mức còn lại thấp, trần mới chưa chắc sử dụng được đầy đủ.
- Nếu có cơ chế bảo hiểm dưới giá trị hoặc điều khoản tỷ lệ, tác động có thể không chỉ xuất hiện ở tổn thất toàn bộ.
- Việc tăng số tiền có thể cần thẩm định lại, tài liệu giá trị tài sản hoặc chấp thuận mới.

Với bảo hiểm tài sản, giá trị mua bán và chi phí sửa chữa hoặc tái lập không phải lúc nào cũng là cùng một cơ sở. Moneysmart lưu ý việc ước lượng thiếu chi phí tái lập, bỏ sót chi phí liên quan hoặc không cập nhật tài sản có thể tạo ra khoảng thiếu bảo hiểm. Không lấy một con số định giá bất kỳ để suy ra mức bảo vệ thực tế. [Moneysmart: Home underinsurance](https://moneysmart.gov.au/home-insurance/home-underinsurance).

### 2.3. Thay đổi khấu trừ trả lời câu hỏi nào?

Tăng khấu trừ nghĩa là tăng phần giữ lại theo đúng cơ chế của sản phẩm. Nó thường được dùng trong so sánh đánh đổi giữa phí và phần tổn thất tự chịu, nhưng mức giảm phí phải lấy từ báo giá hợp lệ, không suy ra bằng tỷ lệ tự đặt. Moneysmart khuyến nghị so sánh phí trên cùng loại và mức bảo vệ, đồng thời kiểm tra mức tự chịu và các giới hạn liên quan. [Moneysmart: Choosing home insurance](https://moneysmart.gov.au/home-insurance/choosing-home-insurance).

Hai câu “tiết kiệm 2 triệu phí mỗi năm” và “tự chịu thêm tối đa 20 triệu trong một số tình huống sự kiện” cần xuất hiện cạnh nhau. Chỉ nêu câu đầu sẽ làm mất phần quan trọng của đánh đổi.

## 3. Xác định đúng chủ thể và quyền thay đổi

Bảng so sánh được gửi cho ai, người nào có quyền chọn phương án và người nào chịu tác động không phải luôn là cùng một người.

| Chủ thể | Vai trò cần phân biệt | Ví dụ thông tin phải xác minh |
|---|---|---|
| Bên mua bảo hiểm | Giao kết và thực hiện nghĩa vụ theo hợp đồng, trong đó có nghĩa vụ phí theo thỏa thuận | Có quyền yêu cầu sửa đổi không; người đại diện có thẩm quyền không |
| Người được bảo hiểm | Người có đối tượng hoặc quyền lợi được bảo hiểm theo sản phẩm | Đối tượng nào được tăng số tiền; có cần khai báo hoặc thẩm định mới không |
| Người thụ hưởng | Người được nhận quyền lợi khi đáp ứng điều kiện áp dụng | Sự thay đổi ảnh hưởng quyền lợi nào; có điều kiện đồng ý hoặc quy định riêng không |
| Bên nhận tiền theo chỉ định hoặc quyền lợi liên quan | Có thể là đơn vị sửa chữa, cơ sở cung cấp dịch vụ hoặc bên có quyền nhận tiền theo hồ sơ | Không tự gán họ thành người thụ hưởng chỉ vì họ nhận một khoản thanh toán |

Trong bảo hiểm tài sản doanh nghiệp ở ví dụ chính, công ty giả lập vừa là bên mua vừa là người được bảo hiểm. Bài không tự đặt một cá nhân làm người thụ hưởng. Với bảo hiểm con người, ba vai trò trên có thể thuộc ba người khác nhau; chức năng so sánh cần dùng đúng mô hình vai trò của sản phẩm.

**Ranh giới quan trọng:** chọn một phương án trên màn hình không tự động làm thay đổi hợp đồng. Cần phân biệt ít nhất: phương án dự thảo, báo giá đã được cung cấp, yêu cầu sửa đổi, chấp thuận thẩm định và thay đổi đã có hiệu lực.

## 4. Thiết lập mặt bằng so sánh trước khi tính tiền

### 4.1. Khóa các điều kiện không định thay đổi

Một phép so sánh “chỉ tăng số tiền bảo hiểm” phải giữ được các yếu tố còn lại, hoặc chỉ rõ yếu tố nào bắt buộc thay đổi theo cấu hình sản phẩm:

- Cùng đối tượng, địa điểm, mục đích sử dụng và thông tin rủi ro.
- Cùng thời hạn, ngày bắt đầu dự kiến và đồng tiền.
- Cùng phạm vi bảo hiểm, loại trừ, quyền lợi bổ sung và điều kiện áp dụng.
- Cùng cơ sở xác định giá trị tổn thất: sửa chữa, tái lập, giá trị còn lại hoặc cơ sở khác.
- Cùng cách áp dụng khấu trừ, giới hạn phụ và tổng hạn mức.
- Cùng phiên bản sản phẩm, biểu phí và dữ liệu đầu vào đã được xác nhận.
- Cùng cách thể hiện thuế, phụ phí, giảm phí và phí thanh toán nhiều kỳ.
- Cùng trạng thái thẩm định, hoặc làm nổi bật phương án còn điều kiện chấp thuận.

Nếu một dòng khác nhau ngoài tham số cần nghiên cứu, đánh dấu **“có yếu tố thay đổi kèm theo”**. Không dùng nhãn “so sánh tương đương” khi một phương án loại trừ rủi ro mà phương án khác bảo hiểm.

### 4.2. Tách tác động thay vì gộp kết luận

Giả sử có ba phương án:

- A: số tiền bảo hiểm thấp hơn, khấu trừ thấp.
- B: tăng số tiền bảo hiểm, giữ khấu trừ như A.
- C: số tiền bảo hiểm như B, tăng khấu trừ.

Khi đó:

- **A → B** giúp nhìn tác động của tăng số tiền bảo hiểm, nếu các điều kiện khác thực sự giữ nguyên.
- **B → C** giúp nhìn tác động của tăng khấu trừ trên cùng số tiền bảo hiểm.
- **A → C** là một gói thay đổi hai tham số, không đủ cơ sở quy toàn bộ chênh lệch phí cho riêng tham số nào.

Nếu muốn có ma trận đầy đủ hai mức số tiền × hai mức khấu trừ thì cần báo giá thứ tư. Không được tự nội suy một mức phí cho ô chưa được doanh nghiệp bảo hiểm báo giá.

### 4.3. Phân biệt thay đổi tại tái tục và thay đổi giữa kỳ

Bảng chính trong bài dùng **phí cho cả kỳ bảo hiểm mới một năm**. Với thay đổi giữa kỳ, đầu ra cần tách thêm:

1. Phí tham khảo cả năm của cấu hình mới, nếu có.
2. Phần phí bổ sung hoặc hoàn lại được tính theo quy tắc sửa đổi.
3. Thời gian còn lại, mốc hiệu lực, thuế và khoản phí không hoàn lại nếu có.
4. Trạng thái chấp thuận và điều kiện để sửa đổi có hiệu lực.

Không lấy phí cả năm mới trừ phí cả năm cũ rồi coi đó luôn là số phải thu ngay. Quy tắc tính phí giữa kỳ, làm tròn và hoàn phí phải có nguồn từ sản phẩm hoặc thỏa thuận áp dụng.

## 5. Bộ dữ liệu tối thiểu của một lần so sánh

Đây là hợp đồng dữ liệu nghiệp vụ, không phải thiết kế cơ sở dữ liệu bắt buộc.

| Nhóm | Dữ liệu tối thiểu | Vì sao cần |
|---|---|---|
| Định danh | Mã lần so sánh, mã báo giá và phiên bản của từng phương án | Có thể tái hiện đúng báo giá đã xem |
| Sản phẩm | Mã sản phẩm, phiên bản quy tắc, loại quyền lợi | Không dùng nhầm công thức giữa sản phẩm |
| Chủ thể | Bên mua, người được bảo hiểm, vai trò nhận quyền lợi nếu áp dụng | Không thay đổi nhầm đối tượng hoặc người có quyền |
| Thời gian | Ngày lập, hạn hiệu lực báo giá, kỳ bảo hiểm, ngày dự kiến thay đổi | Chống dùng báo giá hết hạn hoặc giả định hồi tố |
| Giá trị bảo vệ | Số tiền bảo hiểm; giới hạn mỗi sự kiện; tổng hạn mức kỳ | Không gộp ba đại lượng thành một trường không rõ nghĩa |
| Hạn mức phụ | Mức, cơ sở tính, thứ tự áp dụng, quan hệ với trần chính | Tăng số tiền chưa chắc tăng mọi quyền lợi |
| Khấu trừ | Loại, giá trị, cơ sở tính tỷ lệ, mức sàn/trần, phạm vi tích lũy | “1%” không đủ để tính tiền |
| Phí | Phí cả kỳ; thuế/phụ phí; phí sửa đổi; lịch thanh toán | So sánh cùng đơn vị thời gian và cách trình bày |
| Điều kiện | Loại trừ, thẩm định, tài liệu còn thiếu, yêu cầu đồng ý | Phương án chưa được chấp thuận không thể coi là bảo vệ chắc chắn |
| Kịch bản | Tổn thất toàn bộ, phần thuộc phạm vi, số sự kiện, ngày sự kiện | Minh họa có đầu vào rõ ràng |
| Số dư | Ngày giờ chụp số dư, khoản đã trả, phần giữ chỗ theo quy tắc | Kết quả thay đổi khi nhiều hồ sơ dùng chung hạn mức |
| Dấu vết | Phiên bản máy tính phí/quyền lợi, lý do điều chỉnh, nguồn điều khoản | Giải thích được kết quả khi có thắc mắc |

Ô chưa biết không được điền bằng 0. Chẳng hạn, “chưa xác nhận giới hạn phụ” khác hoàn toàn “giới hạn phụ bằng 0”. Tùy mức thiếu, màn hình có thể cho xem chênh lệch tham số nhưng phải dừng tính khoản chi trả với trạng thái **chưa đủ dữ liệu**.

## 6. Chọn đúng mô hình chi trả minh họa

### 6.1. Mô hình giả lập được dùng trong bài

Đặt:

- `L`: tổn thất đã xác nhận thuộc phạm vi, tính bằng triệu đồng.
- `N`: tổn thất không thuộc phạm vi, cũng tính bằng triệu đồng.
- `D`: khấu trừ cố định cho một sự kiện.
- `C`: giới hạn mỗi sự kiện, được định nghĩa trong mô hình này là **trần khoản chi trả sau khấu trừ**.
- `R`: tổng hạn mức kỳ còn có thể sử dụng cho hồ sơ, theo quy tắc và thời điểm chụp số dư.
- `P`: phí cả kỳ, tách riêng khỏi phép tính quyền lợi.

Giả định không có bảo hiểm dưới giá trị theo tỷ lệ, đồng bảo hiểm, thu hồi, khấu hao, quyền lợi ngoài trần, giới hạn phụ hoặc cơ chế khôi phục hạn mức. Một sự kiện tương ứng một lần khấu trừ; các chứng từ của cùng sự kiện không tạo lần khấu trừ mới.

```text
Cơ sở sau khấu trừ = max(0, L - D)
Chi trả minh họa   = min(Cơ sở sau khấu trừ, C, R)
Phần tự chịu      = N + L - Chi trả minh họa
Gánh nặng kỳ minh họa = P + tổng Phần tự chịu của các sự kiện trong kỳ
```

Phần tự chịu là chênh lệch theo mô hình, không phải cam kết rằng mọi khoản đó đều được tính vào một giới hạn tự trả của bảo hiểm sức khỏe. Không cộng phí vào khấu trừ, không trừ phí từ hạn mức và không tính phí lại cho từng sự kiện trong cùng kỳ.

### 6.2. Thứ tự phép tính là một phần của điều khoản

Với `L = 1.200`, `D = 10`, `C = 1.000`, `R = 1.000`:

- Mô hình đang dùng: `min(max(0, 1.200 - 10), 1.000, 1.000) = 1.000`.
- Một mô hình khác, nếu hợp đồng quy định giới hạn cơ sở trước khấu trừ: `max(0, min(1.200, 1.000) - 10) = 990`.

Hai kết quả khác nhau không thể phân xử bằng cách chọn phép tính quen tay. BA phải xác nhận trần là trần của đại lượng nào, rồi ghi lại thứ tự áp dụng. Sản phẩm thực còn có thể đặt thứ tự riêng cho giới hạn phụ, đồng bảo hiểm, tỷ lệ bảo hiểm dưới giá trị hoặc khoản chi phí bổ sung.

NAIC chỉ ra rằng trang thông tin hợp đồng thể hiện các giới hạn, phí, ngày hiệu lực và khấu trừ; khấu trừ có thể là số tiền hoặc tỷ lệ. Vì vậy, một dòng báo giá tách rời điều khoản áp dụng không đủ để tái lập phép tính. [NAIC: Understanding Your Homeowners or Renter's Policy](https://content.naic.org/article/consumer-insight-understanding-your-homeowners-or-renters-policy).

### 6.3. Không chuyển công thức này sang mọi loại bảo hiểm

| Loại quyền lợi | Nội dung cần kiểm tra trước khi so sánh |
|---|---|
| Bồi thường tổn thất tài sản | Cơ sở định giá, khấu hao, bảo hiểm dưới giá trị, khấu trừ, trần và giới hạn phụ |
| Bảo hiểm trách nhiệm | Phạm vi trách nhiệm được bảo hiểm, cách gộp yêu cầu, chi phí bảo vệ có nằm trong trần không, cơ chế kích hoạt bảo hiểm |
| Hoàn trả chi phí y tế | Chi phí hợp lệ, mức tích lũy khấu trừ, đồng chi trả, giới hạn quyền lợi, mạng lưới và kỳ tích lũy |
| Quyền lợi trả số tiền xác định | Điều kiện sự kiện, số tiền theo quyền lợi và các điều chỉnh được hợp đồng quy định, không lấy chi phí hóa đơn làm công thức mặc định |

Đối với tình huống giả lập trong bài, ngày xảy ra sự kiện là căn cứ chọn phiên bản bảo hiểm. Khi phân tích sản phẩm có cơ chế kích hoạt đặc thù, phải thu thập thêm ngày yêu cầu, ngày thông báo hoặc các mốc khác nếu điều khoản yêu cầu; không tự mở rộng mô hình một sản phẩm sang sản phẩm khác.

## 7. Sản phẩm mẫu: so sánh ba phương án cho một kho hàng

### 7.1. Đầu vào đã được xác nhận

Công ty giả lập **Kho Mây** muốn so sánh bảo hiểm tài sản cho cùng một kho, cùng kỳ một năm dự kiến bắt đầu ngày 01/01/2027. Giá trị tái lập tham chiếu của tài sản là 1.500 triệu đồng. Công ty vừa là bên mua vừa là người được bảo hiểm; không có người thụ hưởng riêng được giả định trong bài.

Ba báo giá dùng cùng phạm vi, loại trừ, cơ sở định giá và thông tin rủi ro. Phí dưới đây là tổng phí giả lập cho cả kỳ, đã gồm mọi thành phần phí của ví dụ. Không còn thuế hoặc phụ phí chưa trình bày.

| Tham số, triệu đồng | A: hiện trạng so sánh | B: tăng bảo vệ | C: tăng bảo vệ và khấu trừ |
|---|---:|---:|---:|
| Số tiền bảo hiểm `S` | 1.000 | 1.500 | 1.500 |
| Giới hạn mỗi sự kiện `C` | 1.000 | 1.500 | 1.500 |
| Tổng hạn mức cả kỳ ban đầu | 1.000 | 1.500 | 1.500 |
| Khấu trừ mỗi sự kiện `D` | 10 | 10 | 30 |
| Phí cả kỳ `P` | 8 | 11 | 9 |
| Bảo hiểm dưới giá trị theo tỷ lệ | Không áp dụng trong mô hình | Không áp dụng trong mô hình | Không áp dụng trong mô hình |
| Khôi phục hạn mức sau chi trả | Không | Không | Không |
| Giới hạn phụ cho kịch bản chính | Không có | Không có | Không có |

Không coi tỷ lệ `1.000 / 1.500` là công thức giảm bồi thường của A: ví dụ **đã loại bỏ điều khoản tỷ lệ** để tách riêng tác động của trần. Nếu sản phẩm thật có điều khoản đó thì phải xây dựng mô hình bổ sung, không dùng nguyên bảng dưới đây.

### 7.2. Bước 1: đọc chênh lệch tham số và phí

- A → B: tăng 500 triệu số tiền bảo hiểm, tăng cùng mức ở hai trần trong cấu hình này, giữ khấu trừ 10 triệu; phí tăng 3 triệu.
- B → C: giữ số tiền và các trần, tăng khấu trừ thêm 20 triệu mỗi sự kiện; phí giảm 2 triệu.
- A → C: tăng số tiền 500 triệu đồng thời tăng khấu trừ 20 triệu; phí tăng 1 triệu. Đây là thay đổi kép.

Các mức phí là đầu vào báo giá giả lập, không được chứng minh bằng một công thức “phí tỷ lệ thuận với số tiền”. Không suy ra phí phương án `S = 1.000, D = 30` vì phương án đó chưa được báo giá.

### 7.3. Bước 2: kiểm tra nhiều mức tổn thất

Mỗi dòng dưới đây là **một kịch bản độc lập**, gồm duy nhất một sự kiện trong kỳ, `N = 0`, chưa có khoản chi trả hoặc giữ chỗ trước đó. Không cộng các dòng thành một năm nhiều sự kiện.

| `L`, triệu đồng | A trả | A tự chịu | B trả | B tự chịu | C trả | C tự chịu |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 8 | 0 | 8 | 0 | 8 | 0 | 8 |
| 20 | 10 | 10 | 10 | 10 | 0 | 20 |
| 200 | 190 | 10 | 190 | 10 | 170 | 30 |
| 1.200 | 1.000 | 200 | 1.190 | 10 | 1.170 | 30 |
| 1.500 | 1.000 | 500 | 1.490 | 10 | 1.470 | 30 |

Ví dụ tính ở `L = 1.200`:

```text
A: min(1.200 - 10, 1.000, 1.000) = 1.000; tự chịu = 200
B: min(1.200 - 10, 1.500, 1.500) = 1.190; tự chịu = 10
C: min(1.200 - 30, 1.500, 1.500) = 1.170; tự chịu = 30
```

Ba nhận xét nghiệp vụ:

1. **Tăng trần không cải thiện mọi tổn thất:** A và B có cùng khoản chi trả ở các dòng 8, 20 và 200 triệu.
2. **Tăng khấu trừ có thể làm một tổn thất mất toàn bộ khoản chi trả:** ở 20 triệu, C trả 0 thay vì 10 triệu như B.
3. **Khoản tiết kiệm phí không biểu diễn được khoảng thiếu khi tổn thất lớn:** tại 1.500 triệu, A tự chịu 500 triệu dù khấu trừ danh nghĩa chỉ 10 triệu.

Ngoại lệ cần nói rõ: chênh lệch B và C không luôn bằng 20 triệu. Ở tổn thất 8 triệu, cả hai đều không trả; ở 20 triệu, chênh lệch là 10 triệu. Khi các trần khác cùng chặn, chênh lệch còn có thể bị thu hẹp theo cách khác.

### 7.4. Bước 3: đặt phí cạnh phần tự chịu

| Kịch bản độc lập | A: phí + tự chịu | B: phí + tự chịu | C: phí + tự chịu |
|---|---:|---:|---:|
| Không có tổn thất trong kỳ | 8 | 11 | 9 |
| Một tổn thất 20 triệu | 18 | 21 | 29 |
| Một tổn thất 200 triệu | 18 | 21 | 39 |
| Một tổn thất 1.200 triệu | 208 | 21 | 39 |
| Một tổn thất 1.500 triệu | 508 | 21 | 39 |

Đơn vị là triệu đồng cho cả kỳ. Đây là cách nhìn phần chi phí và tổn thất còn giữ lại của công ty trong mô hình, không phải phép tính lợi nhuận đầu tư của bảo hiểm.

Bảng không kết luận một phương án luôn tốt nhất. A có phí thấp nhất và gánh nặng thấp hơn ở một số kịch bản nhỏ, nhưng khoảng thiếu ở tổn thất lớn cao hơn nhiều. B và C cùng trần nhưng phân bổ phí và phần giữ lại khác nhau.

Nếu doanh nghiệp cung cấp tiêu chí lựa chọn, đầu ra có thể chỉ ra phương án nào thỏa tiêu chí đó. Nếu chưa có tiêu chí, kết quả đúng là **bảng đánh đổi có điều kiện**, không tự đặt khẩu vị rủi ro thay doanh nghiệp.

### 7.5. Bước 4: phân tích kỳ vọng, chỉ khi có giả định xác suất

Đây là nhánh độc lập dùng lại điều khoản của ba phương án. Giả sử một mô hình học tập chỉ có ba khả năng loại trừ nhau trong năm:

- 80%: không có tổn thất.
- 15%: đúng một tổn thất thuộc phạm vi 20 triệu.
- 5%: đúng một tổn thất thuộc phạm vi 1.200 triệu.

Tổng xác suất là 100%; không có khả năng nhiều sự kiện trong nhánh này. Đây là xác suất giả lập, **không lấy từ lịch sử hoặc dự báo thị trường**.

```text
Tổn thất kỳ vọng = 0,80 × 0 + 0,15 × 20 + 0,05 × 1.200 = 63

A tự chịu kỳ vọng = 0,15 × 10 + 0,05 × 200 = 11,5
B tự chịu kỳ vọng = 0,15 × 10 + 0,05 × 10  = 2
C tự chịu kỳ vọng = 0,15 × 20 + 0,05 × 30  = 4,5

A: phí + tự chịu kỳ vọng = 8 + 11,5 = 19,5
B: phí + tự chịu kỳ vọng = 11 + 2   = 13
C: phí + tự chịu kỳ vọng = 9 + 4,5  = 13,5
```

Theo **chính bộ xác suất giả lập này**, B có tổng kỳ vọng thấp nhất. Đây không phải bằng chứng B tối ưu với mọi doanh nghiệp, vì thay xác suất, số sự kiện, điều khoản hoặc năng lực tự chịu sẽ thay kết quả. Kỳ vọng 13 triệu cũng không có nghĩa doanh nghiệp chỉ cần chuẩn bị 13 triệu tiền mặt cho mọi tình huống.

Khi báo cáo kỳ vọng, luôn kèm bảng kịch bản và nguồn của giả định. Không hiển thị một con số “tiết kiệm dự kiến” mà giấu phân bố tổn thất hoặc các tình huống cực đoan ngoài mô hình.

### 7.6. Bước 5: hoàn tất bộ kết quả và chuyển đúng trạng thái

Để kết thúc tình huống đầu-cuối, bổ sung các dữ kiện **giả lập** sau: lần so sánh `CMP-KM-01` được lập ngày 17/12/2026; ba báo giá `Q-A-v1`, `Q-B-v1`, `Q-C-v1` còn hạn đến hết 31/12/2026, cùng dùng bộ quy tắc `KM-DEMO-01`. Những mã này chỉ định danh mô hình của bài, không phải tên sản phẩm thị trường. Các kịch bản ở bảng 7.3 đều dùng **số dư khởi đầu giả định** của kỳ mới, không phải số dư hợp đồng đang chạy tại ngày lập bảng.

Đại diện có thẩm quyền của Kho Mây cung cấp hai tiêu chí theo thứ tự: (1) tự chịu không quá 30 triệu trong kịch bản một tổn thất 1.200 triệu; (2) trong các phương án đạt tiêu chí 1, chọn phương án có phí cả kỳ cộng tự chịu thấp nhất ở kịch bản một tổn thất 200 triệu. Đây là hai kịch bản độc lập, không cộng vào cùng năm và không dùng xác suất ở bước 4 để thay tiêu chí.

| Phương án | Tự chịu tại L = 1.200 | Đạt tiêu chí 1? | Phí + tự chịu tại L = 200 | Kết quả theo thứ tự tiêu chí |
|---|---:|---|---:|---|
| A | 200 | Không | 18 | Loại dù phí thấp hơn |
| B | 10 | Có | 21 | Chọn trong hai phương án đủ điều kiện |
| C | 30 | Có, đúng tại biên | 39 | Đạt tiêu chí bảo vệ nhưng không thắng tiêu chí 2 |

**Bản ghi bàn giao hoàn chỉnh của lần so sánh:**

| Trường bàn giao | Giá trị được lưu |
|---|---|
| Danh tính và vai trò | Kho Mây là bên mua và người được bảo hiểm; không có người thụ hưởng riêng trong dữ kiện; đại diện đã được kiểm tra thẩm quyền |
| Phạm vi so sánh | Một kho, kỳ mới bắt đầu 01/01/2027; đồng tiền VND, mọi bảng tính theo triệu đồng; phạm vi, loại trừ và cơ sở định giá cùng nhau |
| Nguồn tính | `KM-DEMO-01`; ba báo giá và phiên bản nêu trên; công thức mục 6; số dư khởi đầu giả định; không có điều khoản tỷ lệ hoặc trần phụ trong nhánh chính |
| Kết quả giữ lại | Bảng đầu vào, bảng chi trả/tự chịu, bảng phí + tự chịu; tiêu chí có thứ tự và kết quả B; các nhánh kỳ vọng và nhiều sự kiện được gắn nhãn riêng |
| Phương án được đại diện chọn | `Q-B-v1`: S = 1.500, C = 1.500, tổng hạn mức kỳ = 1.500, D = 10 mỗi sự kiện, phí cả kỳ = 11 |
| Hành động được xác nhận | Ghi nhận lựa chọn và tạo yêu cầu tái tục `REN-KM-01` theo B; trạng thái yêu cầu là chờ xử lý/chấp thuận, không phải hợp đồng đã có hiệu lực |
| Điểm kết thúc chức năng so sánh | Đã lưu ảnh chụp so sánh và bàn giao yêu cầu; chỉ quy trình phát hành/tái tục có thẩm quyền mới xác nhận bảo vệ có hiệu lực sau khi đủ điều kiện |

Bộ đầu ra này kết thúc **chức năng so sánh và bàn giao**, không giả lập rằng bảo hiểm đã được phát hành. Việc đại diện chọn B dựa trên tiêu chí đã cho không phải kết luận B tốt nhất trong mọi hoàn cảnh.

### 7.7. Quyết định thiết kế và tiêu chí nghiệm thu của sản phẩm mẫu

Ba quyết định thiết kế có thể kiểm chứng:

1. **Lưu riêng S, C và tổng hạn mức:** ở nhánh chính chúng bằng nhau nhưng ý nghĩa khác nhau; tách trường giúp không cấp lại tổng hạn mức cho từng sự kiện và cho phép kiểm thử sản phẩm có cấu hình khác.
2. **Lưu kết quả theo mã kịch bản độc lập:** L = 200 và L = 1.200 dùng cùng trạng thái khởi đầu. Cách này ngăn dòng trước tiêu hao hạn mức của dòng sau và giữ được căn cứ của hai tiêu chí lựa chọn.
3. **Tách ảnh chụp báo giá, lựa chọn và yêu cầu tái tục:** lần xem lại vẫn tái hiện đúng điều kiện đã hiển thị, nhưng không biến ảnh chụp cũ thành cam kết hay để lựa chọn tự sửa phạm vi bảo vệ.

| Mã | Given — dữ kiện đã có | When — thao tác | Then — đầu ra đạt yêu cầu |
|---|---|---|---|
| KM-AC-01 | Ba báo giá và giả định bảng 7.1; một sự kiện L = 1.200, N = 0, số dư khởi đầu đủ | Tạo bảng so sánh | Chi trả A/B/C là 1.000/1.190/1.170; tự chịu là 200/10/30; không gắn chênh lệch số tiền 500 với khoản chắc chắn trả thêm 500 |
| KM-AC-02 | Tiêu chí 1 là tự chịu không quá 30 tại L = 1.200; tiêu chí 2 như mục 7.6 | Áp dụng hai tiêu chí theo thứ tự | A bị loại; C vẫn đạt tại đúng biên 30; B được chọn vì 21 nhỏ hơn 39, không vì phí B thấp nhất |
| KM-AC-03 | Bảng so sánh hợp lệ, đại diện được xác minh và chọn B khi báo giá còn hạn | Gửi yêu cầu tái tục | Lưu ảnh chụp `CMP-KM-01`, lựa chọn `Q-B-v1` và yêu cầu `REN-KM-01`; chưa đổi hợp đồng sang đã có hiệu lực |
| KM-AC-04 | Báo giá B đã quá hạn tại lúc gửi, dù ảnh chụp cũ còn lưu | Xác nhận theo ảnh chụp cũ | Dừng bước gửi dựa trên báo giá cũ, yêu cầu báo giá còn hiệu lực và xác nhận lại nếu điều kiện thay đổi; không tự giữ phí 11 |
| KM-AC-05 | Thiếu quy tắc giới hạn phụ hoặc chưa xác định mốc hiệu lực cần áp dụng | Yêu cầu tính khoản chi trả liên quan | Hiển thị chưa đủ dữ liệu và phần cần xác minh; không điền 0 thay dữ liệu thiếu, không chọn phiên bản có lợi hơn tùy ý |

KM-AC-04 và KM-AC-05 là các **nhánh ngoại lệ** của quy trình, còn biên tự chịu bằng 30 trong KM-AC-02 kiểm chứng toán tử “không quá”. Nhờ có đầu vào, đầu ra và trạng thái kết thúc rõ, người kiểm thử có thể kiểm tra cả số tiền lẫn việc hệ thống không phát sinh bảo vệ ngoài thẩm quyền.

## 8. Các cấu hình khấu trừ làm thay đổi kết luận

### 8.1. Khấu trừ tính theo tỷ lệ của số tiền bảo hiểm

Xét nhánh độc lập: khấu trừ mỗi sự kiện bằng `1% × S`, tối thiểu 5 triệu đồng; không có mức tối đa. Các điều kiện khác giữ nguyên, chưa xét phí.

| `S`, triệu đồng | Phép tính | Khấu trừ thực tế |
|---:|---|---:|
| 1.000 | `max(5, 1% × 1.000)` | 10 |
| 1.500 | `max(5, 1% × 1.500)` | 15 |

Giao diện chỉ viết “giữ nguyên khấu trừ 1%” sẽ che mất việc phần tự chịu danh nghĩa tăng thêm 5 triệu. Phải hiển thị cả tỷ lệ, cơ sở tính và số tiền quy đổi theo từng phương án.

Nếu tỷ lệ là 1% **của tổn thất** thay vì của số tiền bảo hiểm, mức quy đổi phải tính theo từng kịch bản. Hai loại này không được dùng chung một nhãn “khấu trừ 1%” không có giải thích.

### 8.2. Khấu trừ theo sự kiện, theo hồ sơ và theo kỳ

- **Mỗi sự kiện:** nhiều chứng từ cùng một sự kiện thường cần được liên kết để áp dụng đúng số lần khấu trừ theo điều khoản. Không lấy số hồ sơ kỹ thuật thay số sự kiện nghiệp vụ.
- **Tích lũy trong kỳ:** cần số dư khấu trừ đã tích lũy và xác định khoản nào được tính vào số dư đó. Không reset khi đổi thiết bị hoặc bổ sung chứng từ.
- **Theo từng người hoặc cả nhóm:** phải biết ai sử dụng chung bộ tích lũy; không suy từ tổng phí của hợp đồng.
- **Theo loại rủi ro:** có thể có khấu trừ riêng cho một nhóm sự kiện; không dùng khấu trừ chung cho mọi dòng.

Bài không khẳng định mọi sản phẩm có cả bốn cơ chế. Nhiệm vụ phân tích là nhận diện cơ chế đang tồn tại trong sản phẩm cụ thể và mô hình hóa đúng phạm vi áp dụng.

### 8.3. Khấu trừ có trừ tiền khác với ngưỡng miễn thường không khấu trừ

Để thấy ranh giới, xét hai **quy tắc giả lập riêng biệt** với ngưỡng 10 triệu:

- Quy tắc X: luôn trừ 10 triệu khỏi tổn thất thuộc phạm vi, chặn kết quả dưới 0.
- Quy tắc Y: không trả nếu tổn thất không vượt 10 triệu; khi vượt ngưỡng thì không trừ ngưỡng đó, trước khi xét các trần khác.

Với tổn thất 12 triệu và chưa vướng trần, X trả 2 triệu còn Y trả 12 triệu. Hai cơ chế không thể thay thế nhau chỉ vì cùng có con số 10 triệu. Tên thuật ngữ và cách xử lý đúng tại biên phải lấy từ điều khoản; ví dụ này đã quy định rõ “không vượt” để không bỏ ngỏ trường hợp bằng ngưỡng.

## 9. Giới hạn phụ và bảo hiểm dưới giá trị

### 9.1. Giới hạn phụ có tăng theo số tiền bảo hiểm không?

Nhánh độc lập: một quyền lợi phụ có trần **khoản chi trả** bằng 10% số tiền bảo hiểm. Tổn thất thuộc riêng quyền lợi này là 180 triệu, khấu trừ 10 triệu, tổng hạn mức đủ dùng; khấu trừ trước rồi áp trần phụ.

- Khi `S = 1.000`, trần phụ là 100; khoản chi trả `min(180 - 10, 100) = 100`.
- Khi `S = 1.500`, trần phụ là 150; khoản chi trả `min(180 - 10, 150) = 150`.

Nếu thay bằng giới hạn phụ **cố định 100 triệu** ở cả hai phương án thì khoản chi trả vẫn chỉ là 100 triệu. Vì vậy, cột “tăng số tiền bảo hiểm 50%” không đồng nghĩa mọi quyền lợi tăng 50%.

Cần hỏi thêm quyền lợi phụ nằm trong tổng hạn mức hay được trả ngoài tổng hạn mức. Một phép tính đúng ở từng dòng vẫn có thể sai toàn bộ hợp đồng nếu cộng các dòng mà bỏ qua trần dùng chung.

### 9.2. Không tự áp hoặc tự bỏ điều khoản tỷ lệ

Với tài sản có giá trị tham chiếu 1.500 triệu nhưng số tiền bảo hiểm 1.000 triệu, BA cần nhận diện nguy cơ không đủ mức bảo vệ. Tuy nhiên, cách tính bồi thường khi bảo hiểm dưới giá trị phải lấy từ đúng điều khoản, gồm cơ sở định giá, tỷ lệ yêu cầu, ngoại lệ, mức dung sai và thứ tự khấu trừ nếu có.

Không tự dùng công thức `tổn thất × 1.000 / 1.500` chỉ vì nhìn thấy hai số đó. Ngược lại, cũng không dùng bảng ở mục 7 để khẳng định một sản phẩm có điều khoản tỷ lệ sẽ trả đủ tổn thất nhỏ sau khấu trừ.

Đầu ra phù hợp khi thiếu điều khoản là:

> “Đã so sánh số tiền và phí. Chưa xác định khoản chi trả trong trường hợp bảo hiểm dưới giá trị do chưa có quy tắc và cơ sở định giá được xác nhận.”

Một cảnh báo như vậy tốt hơn con số rất chính xác về số học nhưng sai cơ chế bảo hiểm.

## 10. Thời điểm thay đổi: báo giá mới không sửa quá khứ

Xét **một hợp đồng giả lập khác** của Kho Mây, không cộng với các kịch bản ở mục 7:

| Phiên bản | Khoảng hiệu lực giả định | Số tiền/trần chi trả mỗi sự kiện | Khấu trừ |
|---|---|---:|---:|
| V1 | Từ 00:00 ngày 01/01/2027 đến trước 00:00 ngày 01/07/2027 | 1.000 triệu | 10 triệu |
| V2 | Từ 00:00 ngày 01/07/2027 đến hết kỳ | 1.500 triệu | 30 triệu |

Các mốc dùng cùng múi giờ đã được hợp đồng giả lập xác định. V2 đã được chấp thuận và có hiệu lực như bảng. Hệ thống vẫn phải lưu V1, không ghi đè dữ liệu cũ bằng V2.

Sự kiện xảy ra ngày **28/06/2027**, hồ sơ được nộp ngày **05/07/2027**, tổn thất thuộc phạm vi 1.200 triệu. Giả định V1 còn đủ tổng hạn mức:

```text
Phiên bản áp dụng cho sự kiện: V1
Chi trả minh họa = min(1.200 - 10, 1.000, 1.000) = 1.000 triệu
Phần tự chịu = 200 triệu
```

Không lấy ngày nộp hồ sơ để chọn V2. Nếu đặt câu hỏi giả định “sự kiện đó được tính theo cấu hình V2 thì sao”, kết quả 1.170 triệu chỉ được hiển thị ở vùng **so sánh giả định**, không ghi vào quyết định quyền lợi của sự kiện cũ.

Điều kiện kiểm soát:

1. Lưu ngày xảy ra sự kiện và bằng chứng hỗ trợ, không thay bằng ngày tiếp nhận.
2. Truy xuất đúng phiên bản có hiệu lực tại mốc áp dụng của sản phẩm.
3. Kiểm tra loại trừ, giới hạn phụ và số dư liên quan đến phiên bản đó.
4. Không tự tăng số dư còn lại của sự kiện cũ chỉ vì có phiên bản mới.
5. Với sự kiện sát mốc chuyển phiên bản hoặc chưa xác định được thời điểm, chuyển xử lý thiếu dữ liệu hoặc ngoại lệ, không chọn phiên bản có lợi hơn theo ý người dùng.

Nếu sửa đổi giữa kỳ ảnh hưởng tổng hạn mức chung, phải có quy tắc rõ cách chuyển số đã sử dụng và số còn lại. Không mặc định phiên bản mới tạo một hạn mức năm hoàn toàn mới và cũng không mặc định mọi thay đổi chỉ cộng phần chênh lệch.

## 11. Hồ sơ bổ sung, yêu cầu trùng và hạn mức dùng chung

### 11.1. Một sự kiện có nhiều chứng từ không phải nhiều quyền lợi độc lập

Nhánh độc lập này dùng điều khoản của phương án B: khấu trừ 10 triệu mỗi sự kiện, tổng hạn mức kỳ 1.500 triệu, không khôi phục và không có khoản giữ chỗ khác trong chuỗi cơ sở.

| Bước | Diễn biến | Phép tính đúng | Tác động lên tổng đã trả |
|---|---|---|---:|
| 1 | Sự kiện E1 có tổn thất hợp lệ 200 | `200 - 10 = 190` | 190 |
| 2 | Bổ sung chứng từ mới hợp lệ 40 cho chính E1 | Tổng E1 là 240; quyền lợi lũy kế `240 - 10 = 230`; trả thêm `230 - 190 = 40` | 230 |
| 3 | Gửi lại đúng hóa đơn đã dùng ở bước 2 | Không tạo thêm chi phí hợp lệ, giữ nguyên quyền lợi E1 | 230 |
| 4 | Sự kiện E2 độc lập có tổn thất hợp lệ 1.400 | Trước E2 còn `1.500 - 230 = 1.270`; trả `min(1.400 - 10, 1.500, 1.270) = 1.270` | 1.500 |

Ở E2, phần tự chịu là `1.400 - 1.270 = 130` triệu, không chỉ 10 triệu. Tổng hạn mức đã hết sau bước 4; không thể cấp lại 1.500 triệu riêng cho E2.

Sai lầm dễ gặp với bước 2:

- Xem 40 triệu là sự kiện mới rồi trừ thêm 10, chỉ trả thêm 30 triệu.
- Tính tổng quyền lợi mới là 230 nhưng lại trả thêm toàn bộ 230, không trừ 190 đã trả.
- Nhận hóa đơn trùng ở bước 3 thành 40 triệu tổn thất mới.

Khi bổ sung hồ sơ muộn, phải tính lại **quyền lợi lũy kế của sự kiện**, đối chiếu khoản đã giải quyết và số dư thực tế. Nếu tổng hạn mức đã bị sự kiện khác sử dụng, việc bổ sung không đương nhiên tạo thêm tiền; áp dụng thứ tự và cơ chế phân bổ đã được xác nhận cho sản phẩm.

### 11.2. Giữ chỗ và trả tiền không được trừ lặp

Xét nhánh thay thế **ngay trước E2**, không cộng thêm vào chuỗi cơ sở trên: đã trả E1 là 230 triệu và đang giữ chỗ 100 triệu cho E3. Giả định hệ thống dùng số giữ chỗ đã được phê duyệt để xác định khả năng cam kết mới:

```text
Khả năng cam kết còn lại = 1.500 - 230 - 100 = 1.170 triệu
E2 có thể được phân bổ minh họa = min(1.390, 1.500, 1.170) = 1.170 triệu
```

Đây là phép tính khả năng phân bổ theo **quy tắc giữ chỗ giả lập**, không phải tuyên bố mọi hợp đồng đều giảm hạn mức pháp lý ngay khi mở hồ sơ. Màn hình phải phân biệt rõ “còn lại theo quyền lợi”, “đang giữ chỗ” và “có thể cam kết mới”.

Khi chuyển một khoản giữ chỗ thành khoản đã trả, chuyển trạng thái tương ứng thay vì đồng thời giữ nguyên khoản giữ chỗ và trừ thêm khoản trả. Khi giải phóng giữ chỗ, số có thể cam kết được tính lại, nhưng không tự động phát sinh lệnh trả thêm cho hồ sơ khác.

### 11.3. Kiểm soát tranh chấp số dư

Hai hồ sơ cùng đọc một số dư 100 triệu không được mỗi hồ sơ cam kết 80 triệu độc lập. Yêu cầu nghiệp vụ cần bảo đảm tại thời điểm xác nhận, tổng khoản đã phân bổ không vượt nguồn hạn mức dùng chung theo quy tắc sản phẩm.

Từ góc độ chức năng so sánh:

- Cho biết số dư là ảnh chụp tại thời điểm nào.
- Cảnh báo kết quả cần tính lại nếu số dư thay đổi trước khi xác nhận.
- Không trình bày số tiền bảo hiểm gốc như “số tiền còn có thể trả”.
- Không gán tất cả hồ sơ của cùng khách hàng vào một hạn mức; phải khớp đúng hợp đồng, quyền lợi, đối tượng và kỳ tích lũy.
- Phát hiện khả năng trùng để kiểm chứng, không tự kết luận gian lận chỉ từ hai tệp giống nhau.

## 12. Luồng nghiệp vụ của chức năng so sánh

```mermaid
flowchart TD
    A[Chọn hợp đồng hoặc yêu cầu báo giá] --> B[Xác nhận đối tượng và kỳ so sánh]
    B --> C[Khóa phạm vi và phiên bản quy tắc]
    C --> D[Lấy báo giá từng cấu hình]
    D --> E{Đủ dữ liệu và cùng mặt bằng?}
    E -- Không --> F[Nêu khác biệt hoặc dừng phần chưa tính được]
    E -- Có --> G[Tính các kịch bản và phần tự chịu]
    G --> H[Kiểm tra phiên bản hiệu lực và hạn mức dùng chung]
    H --> I[Hiển thị phí cùng đánh đổi và điều kiện]
    I --> J[Lưu ảnh chụp so sánh và lựa chọn nếu có]
    J --> K[Xử lý yêu cầu thay đổi theo thẩm quyền]
    K --> L[Chỉ cập nhật bảo vệ khi thay đổi có hiệu lực]
```

Tại bước F, không nhất thiết chặn toàn bộ màn hình. Có thể cho xem phần chênh lệch đã xác nhận, nhưng phải ẩn hoặc đánh dấu chưa tính được ở phần thiếu cơ sở. Ví dụ có phí và số tiền mới nhưng chưa có quy tắc bảo hiểm dưới giá trị thì không được sinh khoản chi trả tưởng như đã được kiểm chứng.

Tại bước K, người dùng đang yêu cầu thay đổi hợp đồng, không chỉ đổi một tham số của biểu đồ. Nếu cần thẩm định, trạng thái phải phản ánh đang chờ thẩm định; nếu báo giá hết hạn, phải lấy lại báo giá theo quy trình trước khi xử lý tiếp.

## 13. Thiết kế bảng kết quả không gây hiểu nhầm

### 13.1. Bốn vùng thông tin cần nhìn cùng nhau

1. **Đang so sánh cái gì:** đối tượng, kỳ bảo hiểm, phiên bản báo giá và ngày hiệu lực dự kiến.
2. **Tham số và phí:** số tiền, từng loại trần, khấu trừ đầy đủ cơ sở tính, phí cùng đơn vị thời gian.
3. **Kết quả theo tình huống:** tổn thất đầu vào, phần thuộc phạm vi, khoản chi trả và phần tự chịu của từng phương án.
4. **Điều kiện và giới hạn kết luận:** loại trừ, thẩm định, giả định số dư, khác biệt chưa chuẩn hóa, việc báo giá chưa làm thay đổi hợp đồng.

Nên có dòng “thay đổi so với phương án gốc”, nhưng không chỉ dùng dấu cộng hoặc màu xanh. Với khấu trừ, tăng 20 triệu có thể là tăng gánh nặng giữ lại chứ không phải tăng lợi ích. Dùng nhãn có nghĩa nghiệp vụ như **“tự chịu danh nghĩa tăng 20 triệu/sự kiện”**.

### 13.2. Ví dụ phần kết luận có điều kiện

> “So với A, B tăng số tiền bảo hiểm và hai trần trong mô hình từ 1.000 lên 1.500 triệu; phí cả kỳ tăng 3 triệu, khấu trừ giữ 10 triệu. Với một tổn thất thuộc phạm vi 1.200 triệu và đủ hạn mức còn lại, khoản chi trả minh họa tăng từ 1.000 lên 1.190 triệu. C có cùng trần như B, phí giảm 2 triệu nhưng khấu trừ tăng từ 10 lên 30 triệu; ở tổn thất 20 triệu, C không chi trả trong mô hình. Việc thay đổi thực tế còn phụ thuộc quy trình chấp thuận và hiệu lực hợp đồng.”

Đoạn này giải thích được cả phần tăng bảo vệ lẫn phần đánh đổi. Không dùng câu “B trả thêm 500 triệu” khi ví dụ chỉ tạo chênh lệch 190 triệu; 500 triệu là chênh lệch số tiền/trần, không phải khoản chắc chắn được trả thêm.

### 13.3. Dấu vết cần lưu khi người dùng xác nhận

Lưu phiên bản từng phương án, dữ liệu kịch bản, giả định, thời điểm số dư và nội dung điều kiện đã hiển thị. Lưu riêng hành động chọn phương án với hành động gửi yêu cầu sửa đổi và kết quả chấp thuận. Mục đích là tái hiện được **người dùng đã xem điều gì**, không biến việc đánh dấu “đã đọc” thành căn cứ tự mở rộng quyền lợi.

## 14. Quy tắc nghiệp vụ và tiêu chí nghiệm thu mẫu

Các quy tắc dưới đây áp dụng cho mô hình giả lập của bài, cần điều chỉnh theo sản phẩm thực.

| Mã | Quy tắc | Dấu hiệu nghiệm thu |
|---|---|---|
| CMP-01 | So sánh cùng mặt bằng hoặc công bố rõ khác biệt | Khác loại trừ phải xuất hiện trong kết quả, không bị ẩn dưới chênh lệch phí |
| CMP-02 | Không suy ra phí khi chưa có báo giá | Ô cấu hình chưa báo giá không xuất hiện phí nội suy |
| CMP-03 | Khấu trừ tỷ lệ phải có cơ sở tính | Với `1% × S`, tăng S từ 1.000 lên 1.500 hiển thị D từ 10 lên 15 |
| CMP-04 | Phần tự chịu gồm cả vượt trần trong mô hình | A tại L = 1.200 hiển thị tự chịu 200, không phải 10 |
| CMP-05 | Sự kiện cũ dùng phiên bản hiệu lực tương ứng | Sự kiện 28/06, nộp 05/07 dùng V1 trong tình huống mục 10 |
| CMP-06 | Bổ sung cùng sự kiện tính quyền lợi lũy kế | E1 từ L = 200 lên 240 trả thêm 40 sau khi đã trả 190 |
| CMP-07 | Hồ sơ trùng không tạo thêm tổn thất | Gửi lại hóa đơn bước 3 không tăng tổng hợp lệ hoặc tổng đã trả |
| CMP-08 | Không vượt tổng hạn mức dùng chung | Chuỗi E1, E2 cơ sở có tổng đã trả cuối bằng 1.500 |
| CMP-09 | Ảnh chụp số dư không là cam kết vĩnh viễn | Khi số dư thay đổi, yêu cầu xác nhận phải được kiểm tra lại |
| CMP-10 | Chọn báo giá chưa làm thay đổi bảo vệ | Trạng thái hợp đồng không đổi chỉ vì chọn B hoặc C trên màn hình |
| CMP-11 | Dữ liệu thiếu khác số 0 | Chưa xác nhận giới hạn phụ dẫn tới trạng thái chưa đủ dữ liệu ở phép tính liên quan |
| CMP-12 | Các kịch bản độc lập không tiêu hao lẫn nhau | Dòng L = 1.500 trong bảng mục 7 vẫn bắt đầu với hạn mức đầy đủ |

Một số kiểm thử biên cần thiết:

- Với D = 10, L bằng 0, 9, 10 và 11 thì khoản chi trả trước trần lần lượt là 0, 0, 0 và 1 triệu.
- Với mô hình trần sau khấu trừ, C = 1.000, D = 10, khoản chi trả đạt trần ở L = 1.010 nếu R đủ.
- Với R = 0 và không có quyền lợi trả ngoài trần, khoản chi trả bằng 0 dù S cao.
- Với N > 0, phần không thuộc phạm vi vẫn nằm trong tự chịu; không tự biến nó thành khoản được bảo hiểm khi tăng S.
- Với tham số âm, thiếu đồng tiền hoặc không xác định được kỳ tích lũy, không chạy phép tính như dữ liệu hợp lệ.

## 15. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả nghiệp vụ | Cách sửa |
|---|---|---|
| Chỉ xếp phương án theo phí thấp nhất | Người đọc không thấy khoản tổn thất lớn còn giữ lại | Đặt phí cạnh tự chịu ở cả tình huống nhỏ và lớn |
| Gọi mọi phần tự chịu là khấu trừ | Che khuất vượt trần, loại trừ hoặc thiếu bảo hiểm | Tách khấu trừ danh nghĩa khỏi tự chịu tính theo kịch bản |
| Tăng S rồi tự tăng mọi giới hạn phụ | Hứa quá quyền lợi thực tế | Đọc quan hệ cấu hình của từng giới hạn phụ |
| Dùng một công thức cho mọi sản phẩm | Quyền lợi con người, y tế hoặc trách nhiệm bị tính sai | Phân loại quyền lợi trước, gắn phép tính với đúng quy tắc |
| Nói “giữ nguyên 1%” mà không nêu cơ sở | Không nhìn thấy số tiền khấu trừ tăng theo S | Hiển thị tỷ lệ, cơ sở, mức sàn/trần và số quy đổi |
| Tính khấu trừ theo số tệp hoặc số lần nộp | Bổ sung hồ sơ bị trừ lặp | Liên kết theo sự kiện, tính lại quyền lợi lũy kế |
| Dùng phiên bản mới nhất cho mọi hồ sơ | Có thể áp sai phạm vi, D và trần của sự kiện cũ | Lưu lịch sử hiệu lực, chọn phiên bản theo mốc áp dụng |
| Lấy số tiền bảo hiểm gốc làm số dư | Nhiều hồ sơ cam kết vượt tổng hạn mức | Dùng sổ theo dõi đã trả/giữ chỗ theo quy tắc và thời điểm |
| Trộn nhánh giả định với chuỗi sự kiện thật | Tiêu hao hạn mức hoặc cộng phí nhiều lần | Gắn nhãn độc lập, tách mô phỏng với quyết định quyền lợi |
| Tự nội suy phí và gọi là báo giá | Người dùng ra quyết định trên số chưa được chấp thuận | Gọi đúng là chưa có báo giá, lấy báo giá hợp lệ |
| Dùng kỳ vọng làm mức tiền mặt tối đa cần có | Bỏ qua biến động và tổn thất nặng ngoài kỳ vọng | Trình bày kỳ vọng cùng kịch bản căng thẳng, không biến thành bảo đảm |
| Coi chọn phương án là sửa hợp đồng thành công | Người dùng tưởng đã được bảo vệ trong khi còn chờ | Tách trạng thái chọn, yêu cầu, chấp thuận và hiệu lực |

## 16. Bài thực hành

Mỗi bài dưới đây là **độc lập**. Chỉ dùng mô hình khấu trừ trước, trần khoản chi trả sau khấu trừ đã nêu; đơn vị là triệu đồng. Không cộng số dư hoặc phí từ bài này sang bài khác.

### Bài tập 1: tách tác động hai tham số

Ba phương án cùng phạm vi và kỳ bảo hiểm: A có S = C = R = 1.000, D = 10, phí cả kỳ 8; B có S = C = R = 1.500, D = 10, phí 11; C có S = C = R = 1.500, D = 30, phí 9. Với một tổn thất thuộc phạm vi 600, N = 0, chưa sử dụng hạn mức:

1. Tính khoản chi trả và tự chịu của ba phương án.
2. Cặp nào dùng để phân tích riêng tăng số tiền; cặp nào phân tích riêng tăng khấu trừ?
3. Có thể khẳng định phần phí tăng từ A sang C chỉ do tăng số tiền bảo hiểm không?

<details>
<summary>Gợi ý đối chiếu bài tập 1</summary>

1. A trả `min(600 - 10, 1.000, 1.000) = 590`, tự chịu 10. B trả `min(590, 1.500, 1.500) = 590`, tự chịu 10. C trả `min(600 - 30, 1.500, 1.500) = 570`, tự chịu 30.
2. A/B giữ D = 10, phân tích tăng số tiền và các trần đi kèm trong cấu hình. B/C cùng S và trần, phân tích tăng khấu trừ.
3. Không. A/C đồng thời thay đổi S, các trần và D; phải dùng hai phép đối chiếu có kiểm soát, không gán toàn bộ chênh lệch cho một nguyên nhân.

</details>

### Bài tập 2: khấu trừ theo tỷ lệ

Hai phương án có S lần lượt 800 và 1.200. Khấu trừ bằng 2% số tiền bảo hiểm, tối thiểu 20 và tối đa 30. Trần khoản chi trả mỗi sự kiện và R bằng S; N = 0; một tổn thất thuộc phạm vi 100.

1. Tính D ở từng phương án.
2. Tính khoản chi trả.
3. Ghi một câu cảnh báo phải hiển thị dù tỷ lệ 2% không đổi.

<details>
<summary>Gợi ý đối chiếu bài tập 2</summary>

1. Phương án 800: `min(30, max(20, 2% × 800)) = 20`. Phương án 1.200: `min(30, max(20, 2% × 1.200)) = 24`.
2. Khoản chi trả tương ứng là `100 - 20 = 80` và `100 - 24 = 76`, chưa vướng trần.
3. Có thể viết: “Tỷ lệ khấu trừ giữ 2% nhưng số tiền khấu trừ theo cấu hình tăng từ 20 lên 24 triệu cho sự kiện này; tăng số tiền bảo hiểm không làm tăng khoản chi trả ở mức tổn thất 100 triệu trong mô hình.”

</details>

### Bài tập 3: bổ sung và yêu cầu trùng

Một sản phẩm giả lập có D = 5 mỗi sự kiện, trần mỗi sự kiện 500, tổng hạn mức kỳ 700. Chưa có khoản giữ chỗ. Sự kiện X đã được trả 95 trên tổn thất hợp lệ 100. Sau đó có chứng từ mới hợp lệ 30 của X và một bản gửi lại trùng chứng từ 30 đó. Cuối cùng, sự kiện Y độc lập có tổn thất thuộc phạm vi 600.

1. Trả thêm bao nhiêu cho X?
2. Bản trùng có làm tăng chi trả không?
3. Trước Y còn bao nhiêu tổng hạn mức, Y trả bao nhiêu và tự chịu bao nhiêu?

<details>
<summary>Gợi ý đối chiếu bài tập 3</summary>

1. Tổng hợp lệ của X là 130, quyền lợi lũy kế là `130 - 5 = 125`; đã trả 95 nên trả thêm 30.
2. Không. Phải kiểm chứng trùng; khi đã xác nhận đúng là bản trùng của khoản đã tính thì không cộng thêm chi phí hợp lệ.
3. Tổng đã trả sau X là 125, còn `700 - 125 = 575`. Y trả `min(600 - 5, 500, 575) = 500`, tự chịu `600 - 500 = 100`. Sau Y, tổng đã trả là 625 và tổng hạn mức còn 75. Trường hợp này bị chặn bởi trần mỗi sự kiện, không phải số dư tổng kỳ.

</details>

### Bài tập 4: phiên bản và khoảng trống bảo vệ

V1 có hiệu lực trước 01/08/2027, C = 400 và D = 10. V2 có hiệu lực từ 01/08/2027, C = 700 và D = 25. Sự kiện xảy ra ngày 30/07, nộp ngày 03/08, tổn thất thuộc phạm vi L = 500 và phần không thuộc phạm vi N = 40. V1 còn R = 350. Dùng cơ chế ngày sự kiện của ví dụ.

1. Chọn phiên bản nào?
2. Tính khoản chi trả và toàn bộ phần tự chịu trong mô hình.
3. Chỉ ra hai lý do phần tự chịu không bằng D.

<details>
<summary>Gợi ý đối chiếu bài tập 4</summary>

1. Chọn V1 theo ngày sự kiện 30/07, không theo ngày nộp 03/08.
2. Chi trả `min(500 - 10, 400, 350) = 350`. Tổng tổn thất là `500 + 40 = 540`; tự chịu `540 - 350 = 190`.
3. Phần 40 không thuộc phạm vi vẫn tự chịu; khoản chi trả còn bị giới hạn bởi số dư R = 350, thấp hơn cả trần C và cơ sở sau khấu trừ. Trong 150 triệu của phần L chưa được trả đã có ảnh hưởng khấu trừ và các giới hạn, không cộng riêng D thêm lần nữa vào 190.

</details>

### Bài tập 5: thiết kế bộ kết quả và kiểm soát xác nhận

Phương án M có phí 6, D = 5, C = R = 300. Phương án N có phí 5, D = 20, C = R = 300. Cùng phạm vi và kỳ một năm. Minh họa riêng một sự kiện L = 15 và riêng một sự kiện L = 100, phần tổn thất không thuộc phạm vi bằng 0 ở cả hai kịch bản.

1. Tính chi trả của M và N trong từng kịch bản.
2. Viết tối đa ba câu giải thích đánh đổi, không gọi N “tốt hơn vì rẻ hơn”.

3. Tạo một bản ghi bàn giao gồm mã hai báo giá, kỳ và phạm vi, giả định tính, hai kịch bản độc lập, kết luận, lựa chọn chưa được cung cấp và trạng thái chờ lựa chọn. Mã báo giá giả lập là `Q-M-01` và `Q-N-01`; cả hai còn hiệu lực tới hết 20/12/2026.
4. Viết ba tiêu chí Given–When–Then cho việc xuất kết quả đúng, chặn báo giá hết hạn khi xác nhận và không coi chọn phương án là thay đổi hợp đồng đã có hiệu lực. Không tự chọn M hoặc N thay đại diện khi chưa có tiêu chí lựa chọn.

<details>
<summary>Gợi ý đối chiếu bài tập 5</summary>

1. L = 15: M trả 10, tự chịu 5; N trả 0, tự chịu 15. L = 100: M trả 95, tự chịu 5; N trả 80, tự chịu 20. Mỗi kịch bản bắt đầu với đủ R = 300.
2. Ví dụ: “N giảm 1 triệu phí cả kỳ nhưng tăng khấu trừ từ 5 lên 20 triệu mỗi sự kiện, trong khi trần chi trả giữ nguyên. Ở tổn thất 15 triệu, M trả 10 còn N không trả; ở tổn thất 100 triệu, khoản chi trả của N thấp hơn M 15 triệu. Cần đối chiếu phần tiết kiệm phí với khả năng giữ lại tổn thất và tiêu chí của bên mua trước khi lựa chọn.”

3. Bản ghi đạt yêu cầu có: `Q-M-01`/`Q-N-01`; cùng phạm vi, kỳ một năm; đơn vị triệu đồng; D cố định mỗi sự kiện, trần sau khấu trừ, chưa sử dụng R; hai dòng L = 15 và L = 100 độc lập cùng kết quả ở câu 1; kết luận ở câu 2; lựa chọn để trống có nhãn **chưa được cung cấp**, trạng thái **chờ đại diện lựa chọn**. Lưu hạn báo giá 20/12/2026 và điều kiện không tự phát sinh hiệu lực. Để trống lựa chọn không phải thiếu sót: dữ kiện chưa có tiêu chí hay hành động chọn của bên mua.
4. Ba tiêu chí mẫu:
   - **Given** đúng dữ kiện M/N và đủ R = 300 cho từng kịch bản, **When** xuất bảng, **Then** dòng L = 15 có chi trả 10/0 và tự chịu 5/15; dòng L = 100 có chi trả 95/80 và tự chịu 5/20, không tiêu hao nối tiếp giữa hai dòng.
   - **Given** `Q-M-01` hoặc `Q-N-01` đã hết hạn sau 20/12/2026, **When** người dùng xác nhận dựa trên báo giá đó, **Then** dừng bước gửi theo báo giá cũ, yêu cầu báo giá còn hiệu lực và cho xác nhận lại phần thay đổi; không tự nội suy phí.
   - **Given** báo giá còn hạn và đại diện hợp lệ đã chọn một phương án, **When** ghi nhận lựa chọn, **Then** lưu lựa chọn cùng ảnh chụp và chuyển tới quy trình yêu cầu có thẩm quyền; không tự đổi hợp đồng sang đã có hiệu lực. Điều này tách quyết định so sánh khỏi bảo vệ thực tế.

</details>

## 17. Câu hỏi tự kiểm tra

1. Vì sao tăng số tiền bảo hiểm 50% không có nghĩa mọi khoản chi trả tăng 50%?
2. Một mức khấu trừ được ghi “1%” còn thiếu ít nhất ba loại thông tin gì?
3. Bổ sung hóa đơn cho cùng sự kiện có nhất thiết tạo thêm một lần khấu trừ không?
4. Trong bảng kịch bản độc lập, vì sao không trừ số tiền đã trả ở dòng trước khỏi số dư dòng sau?
5. Trong tình huống V1/V2 ở mục 10, báo giá hoặc phiên bản mới có thể tự làm tăng quyền lợi của sự kiện 28/06 không?
6. Một khoản giữ chỗ được chuyển thành khoản đã trả phải được phản ánh thế nào để tránh giảm số dư hai lần?
7. Nếu chưa biết có điều khoản bảo hiểm dưới giá trị hay không, có nên tạm dùng tỷ lệ S/giá trị tài sản rồi đưa ra con số chi trả không?
8. Con số tổng chi phí kỳ vọng thấp nhất có đủ để kết luận một phương án tốt nhất cho mọi bên mua không?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Vì còn có tổn thất thực tế, khấu trừ, loại trừ, trần phụ và số dư. Tổn thất nhỏ có thể không đổi khoản chi trả; quyền lợi phụ có thể giữ trần cố định.
2. Cần cơ sở tính tỷ lệ, mức sàn/trần nếu có và phạm vi áp dụng/tích lũy. Còn phải biết loại rủi ro áp dụng, thứ tự với trần và quy tắc làm tròn khi có liên quan.
3. Không. Nếu cơ chế khấu trừ theo sự kiện như ví dụ, tính lại tổng quyền lợi của cùng sự kiện và trừ phần đã trả. Cần kiểm chứng chứng từ mới hợp lệ và không trùng.
4. Vì mỗi dòng là một khả năng giả định riêng bắt đầu từ cùng trạng thái ban đầu, không phải chuỗi nhiều sự kiện trong một năm. Chỉ chuỗi sự kiện được định nghĩa rõ mới tiêu hao số dư nối tiếp.
5. Không. Chọn đúng phiên bản có hiệu lực tại thời điểm áp dụng cho sự kiện; trong ví dụ là V1. Kết quả theo V2 chỉ là so sánh giả định, không phải quyền lợi thật cho sự kiện đó.
6. Giảm hoặc tất toán khoản giữ chỗ tương ứng, đồng thời ghi nhận khoản đã trả theo quy tắc; không giữ nguyên cả hai cho cùng một nghĩa vụ. Cần đối chiếu định danh hồ sơ và hạn mức để tránh trừ lặp.
7. Không. Thiếu cơ chế điều khoản thì phải công bố chưa đủ dữ liệu cho phần tính đó, không tự áp hoặc tự bỏ tỷ lệ. Có thể so sánh các tham số đã được xác nhận.
8. Không. Kết quả phụ thuộc xác suất, mô hình số sự kiện và điều khoản; còn phải xét khoảng thiếu ở tình huống lớn, khả năng tự chịu và tiêu chí của bên mua. Kỳ vọng không bảo đảm mức chi thực tế tối đa.

</details>

## 18. Checklist nghiệm thu bảng so sánh

- [ ] Đã xác định đúng bên mua, người được bảo hiểm và vai trò nhận quyền lợi nếu sản phẩm có áp dụng.
- [ ] Đã xác định cùng đối tượng, kỳ bảo hiểm, đồng tiền và phạm vi so sánh.
- [ ] Đã tách số tiền bảo hiểm, trần mỗi sự kiện, tổng hạn mức và giới hạn phụ.
- [ ] Đã ghi đầy đủ cơ chế khấu trừ, không chỉ một số tiền hoặc tỷ lệ rời rạc.
- [ ] Đã chỉ ra yếu tố thay đổi kèm theo khi tăng số tiền hoặc thay khấu trừ.
- [ ] Đã lấy phí từ báo giá hợp lệ và không nội suy ô cấu hình chưa báo giá.
- [ ] Đã tách phí cả kỳ với phí sửa đổi giữa kỳ, thuế và phụ phí liên quan.
- [ ] Đã xác nhận công thức, thứ tự khấu trừ/trần và giả định bảo hiểm dưới giá trị.
- [ ] Đã có kịch bản không tổn thất, dưới khấu trừ, vượt khấu trừ và tổn thất lớn.
- [ ] Đã hiển thị phần tự chịu, không chỉ khoản chi trả và phí tiết kiệm.
- [ ] Đã phân biệt các kịch bản độc lập với chuỗi sự kiện cùng tiêu hao hạn mức.
- [ ] Đã dùng phiên bản hợp đồng có hiệu lực tại mốc áp dụng cho sự kiện, không dùng bản mới nhất theo ngày xử lý.
- [ ] Đã kiểm chứng bổ sung hồ sơ, yêu cầu trùng và quyền lợi lũy kế của cùng sự kiện.
- [ ] Đã kiểm soát số dư dùng chung, khoản giữ chỗ và tình huống hai hồ sơ xác nhận đồng thời.
- [ ] Đã công bố thời điểm chụp số dư, giới hạn mô hình và dữ liệu chưa được xác nhận.
- [ ] Đã tách lựa chọn báo giá khỏi sửa đổi hợp đồng đã được chấp thuận và có hiệu lực.
- [ ] Đã lưu dấu vết đủ tái hiện bảng so sánh và lý do của kết quả.

**Ghi nhớ:** so sánh số tiền bảo hiểm là nhìn phần bảo vệ có thể đạt tới; so sánh khấu trừ là nhìn phần rủi ro giữ lại theo cơ chế cụ thể. Một kết quả đáng tin phải cho thấy cả hai, đặt cạnh phí, phiên bản hiệu lực và số dư thực sự còn dùng được.

## 19. Tài liệu tham khảo

1. [NAIC — Understanding Your Homeowners or Renter's Policy](https://content.naic.org/article/consumer-insight-understanding-your-homeowners-or-renters-policy): tham khảo cách đọc ngày hiệu lực, giới hạn, phí, phụ lục sửa đổi và khấu trừ thể hiện trên hợp đồng. Tài liệu về bảo hiểm nhà ở của Hoa Kỳ, không phải quy tắc bắt buộc cho mọi sản phẩm tại Việt Nam.
2. [ASIC Moneysmart — Choosing home insurance](https://moneysmart.gov.au/home-insurance/choosing-home-insurance): tham khảo việc đặt phí cạnh mức tự chịu, phạm vi, loại trừ và giới hạn khi so sánh phương án. Bối cảnh bảo hiểm nhà ở tại Australia.
3. [ASIC Moneysmart — Home underinsurance](https://moneysmart.gov.au/home-insurance/home-underinsurance): tham khảo rủi ro ước lượng thiếu chi phí tái lập và nhu cầu xem lại cơ sở số tiền bảo hiểm. Không dùng ví dụ nước ngoài làm công thức bồi thường mặc định cho sản phẩm khác.

Các nguồn trên được đối chiếu ngày 17/12/2026 và dùng cho khái niệm nền. Toàn bộ số liệu, mức phí, xác suất, phiên bản và cơ chế chi trả cụ thể trong bài là mô hình học tập tự dựng; khi triển khai phải xác nhận lại bằng điều khoản, cấu hình sản phẩm và quy trình có thẩm quyền đang áp dụng.

