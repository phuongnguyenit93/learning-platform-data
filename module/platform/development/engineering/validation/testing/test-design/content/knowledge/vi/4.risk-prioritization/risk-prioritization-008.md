# Ghi nhận rủi ro còn lại và lý do chưa thiết kế test

Trong **VALIDATION_TESTING_TEST_DESIGN**, kế hoạch kiểm thử không chỉ liệt kê những test case sẽ thực hiện. Nhóm còn cần giải thích những rủi ro nào chưa được kiểm tra, vì sao chưa thiết kế test, ai chịu trách nhiệm và điều kiện nào khiến quyết định phải được xem xét lại. Việc ghi nhận rõ ràng giúp tránh bỏ sót rủi ro trong im lặng và giúp người ra quyết định hiểu giới hạn của bằng chứng kiểm thử.

Rủi ro còn lại là phần rủi ro vẫn tồn tại sau khi đã áp dụng các biện pháp kiểm soát hoặc xử lý. Kiểm thử có thể phát hiện lỗi và cung cấp bằng chứng về hành vi, nhưng bản thân kiểm thử không bảo đảm loại bỏ hoàn toàn rủi ro. Một số rủi ro chưa thể kiểm thử do thiếu yêu cầu rõ ràng, thiếu môi trường, phụ thuộc bên ngoài hoặc chi phí kiểm thử không tương xứng. Những trường hợp đó cần được ghi nhận với lý do, bằng chứng, phương án xử lý và người có thẩm quyền quyết định.

Sau bài học, người học có thể:

- Phân biệt rủi ro ban đầu, biện pháp kiểm soát và rủi ro còn lại.
- Ghi nhận rủi ro chưa có test case cùng lý do và bằng chứng.
- Phân biệt quyết định hoãn kiểm thử, dùng biện pháp xác minh thay thế và chấp nhận rủi ro.
- Xác định người sở hữu rủi ro, người phê duyệt và điều kiện xem xét lại.
- Duy trì khả năng truy vết từ yêu cầu, rủi ro đến quyết định kiểm thử và kết quả.

## 1. Rủi ro còn lại là gì?

Khi nhận diện một rủi ro, nhóm thường đánh giá khả năng xảy ra và hậu quả trước khi áp dụng biện pháp kiểm soát. Đây là **rủi ro ban đầu**. Sau khi bổ sung kiểm tra quyền, giới hạn dữ liệu, cơ chế thử lại an toàn, giám sát hoặc kiểm thử, rủi ro có thể giảm nhưng thường không biến mất hoàn toàn. Phần vẫn tồn tại được gọi là **rủi ro còn lại**.

Ví dụ, một dịch vụ thanh toán có thể không phản hồi sau khi đã ghi nhận giao dịch. Nhóm bổ sung mã định danh giao dịch, tra cứu trạng thái trước khi gửi lại và đối soát định kỳ. Những biện pháp này giảm khả năng thu tiền trùng và giúp phát hiện sai lệch. Tuy nhiên, rủi ro vẫn có thể tồn tại nếu nhà cung cấp không trả được trạng thái đáng tin cậy hoặc đối soát bị chậm.

Phân biệt các khái niệm:

| Khái niệm | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Rủi ro ban đầu | Rủi ro trước khi áp dụng biện pháp kiểm soát | Nếu không có kiểm soát, điều gì có thể xảy ra? |
| Biện pháp kiểm soát | Hành động làm giảm xác suất, ảnh hưởng hoặc khả năng lan truyền | Hệ thống hoặc quy trình đang làm gì để ngăn ngừa/phát hiện sự cố? |
| Rủi ro còn lại | Rủi ro vẫn tồn tại sau các biện pháp kiểm soát | Sau kiểm soát, điều gì vẫn có thể xảy ra và hậu quả là gì? |
| Rủi ro thứ cấp | Rủi ro mới phát sinh do biện pháp xử lý | Cơ chế thử lại hoặc khóa giao dịch có tạo lỗi mới không? |
| Rủi ro được chấp nhận | Rủi ro còn lại mà người có thẩm quyền đồng ý tiếp tục chịu trong điều kiện xác định | Ai đã chấp nhận, dựa trên bằng chứng nào và tới khi nào? |

Không nên gọi một rủi ro là “đã xử lý” chỉ vì đã có test case. Test case thành công chứng minh hành vi trong điều kiện đã kiểm tra; nó không chứng minh mọi điều kiện vận hành đều an toàn.

## 2. Vì sao có rủi ro chưa được thiết kế test?

Không phải mọi rủi ro đều có thể hoặc cần được kiểm thử bằng một test case riêng trong cùng thời điểm. Tuy nhiên, lý do chưa thiết kế phải cụ thể, có thể xem xét và không được dùng để che giấu một khoảng trống quan trọng.

### Yêu cầu chưa đủ rõ để xác định kết quả mong đợi

Nếu chưa biết hệ thống phải làm gì trong một tình huống, người thiết kế không thể tạo oracle đáng tin cậy để kết luận pass hoặc fail. Ví dụ, yêu cầu nói “giao dịch sẽ được xử lý nhanh” nhưng không xác định thời hạn, điều kiện tải hay cách đo.

Hành động phù hợp là ghi câu hỏi làm rõ, xác định người sở hữu quyết định và đánh dấu test bị chặn. Đây là **khoảng trống yêu cầu**, không phải bằng chứng rằng rủi ro thấp hoặc đã được chấp nhận.

### Không có môi trường hoặc dữ liệu phù hợp

Một số tình huống cần nhà cung cấp bên ngoài, dữ liệu lớn, cấu hình đặc biệt, thiết bị chuyên dụng hoặc quyền truy cập mà môi trường hiện tại không có. Ví dụ, nhóm không thể tái tạo chính xác sự cố nhà cung cấp thanh toán đã ghi nhận giao dịch nhưng làm mất phản hồi.

Ghi rõ môi trường hoặc dữ liệu còn thiếu, tác động của giới hạn và phương án thay thế. Có thể dùng mô phỏng có kiểm soát, kiểm thử hợp đồng tích hợp, thử nghiệm trong môi trường được nhà cung cấp hỗ trợ hoặc kiểm tra đối soát. Cần nêu rõ phần hành vi nào vẫn chưa được xác minh bằng phương án thay thế.

### Phụ thuộc bên ngoài nằm ngoài quyền kiểm soát

Một hệ thống bên ngoài có thể không cung cấp sandbox, dữ liệu lỗi hoặc khả năng điều khiển thời điểm phản hồi. Khi đó, nhóm có thể kiểm tra hợp đồng giao tiếp, phản hồi giả lập, cơ chế timeout, xử lý lặp và giám sát ở phía mình.

Không được suy rộng kết quả mô phỏng thành bằng chứng rằng nhà cung cấp thật luôn hoạt động như mô phỏng. Ghi rõ ranh giới trách nhiệm và phần phụ thuộc chưa thể xác minh.

### Kiểm thử trùng lặp mà không tạo thêm bằng chứng

Một test case có thể đã bao phủ cùng quy tắc, cùng điều kiện và cùng kết quả với test case khác. Nếu test mới không tạo thêm giá trị phát hiện hoặc bằng chứng, nhóm có thể không cần thiết kế thêm.

Quyết định này cần liên kết tới test case đang bao phủ và chỉ rõ điều kiện tương đương. Không gộp hai trường hợp chỉ vì chúng có cùng tên chức năng nếu dữ liệu, quyền, trạng thái hoặc hậu quả khác nhau.

### Chi phí kiểm thử không tương xứng với lợi ích dự kiến

Một số rủi ro thấp có thể đòi hỏi môi trường rất tốn kém hoặc dữ liệu khó tạo. Nhóm có thể chọn kiểm soát khác, lấy mẫu hoặc giám sát thay vì xây dựng một bộ kiểm thử chuyên biệt.

Phải ghi chi phí, lợi ích dự kiến, mức rủi ro còn lại và người phê duyệt. Nếu hậu quả có thể nghiêm trọng, chi phí cao không tự động là lý do đủ để bỏ kiểm thử. Cần xem xét phương án giảm thiểu khác và quyết định của người có thẩm quyền.

### Nằm ngoài phạm vi đã thống nhất

Một tình huống có thể thuộc hệ thống khác, phiên bản khác hoặc giai đoạn khác. Ghi rõ ranh giới phạm vi, chủ sở hữu bên ngoài và nơi rủi ro được theo dõi. “Ngoài phạm vi” không có nghĩa rủi ro không tồn tại; nó chỉ xác định trách nhiệm xử lý nằm ở đâu.

## 3. Phân biệt hoãn kiểm thử, thay thế kiểm thử và chấp nhận rủi ro

Ba quyết định này có hậu quả khác nhau và cần được ghi riêng.

| Quyết định | Khi nào dùng | Điều cần ghi |
|---|---|---|
| Hoãn kiểm thử | Test cần thiết nhưng chưa đủ điều kiện thực hiện | Lý do chặn, người xử lý, hạn hoặc sự kiện cần chờ, điều kiện để tiếp tục |
| Dùng xác minh thay thế | Không thể chạy test dự kiến nhưng có phương pháp khác cung cấp một phần hoặc toàn bộ bằng chứng cần thiết | Phương pháp thay thế, phạm vi bằng chứng, giới hạn và phần chưa xác minh |
| Không thiết kế test riêng | Đã có test khác bao phủ tương đương hoặc lợi ích tăng thêm không đáng kể và được đánh giá phù hợp | Test liên quan, lý do không trùng lặp, rủi ro còn lại |
| Chấp nhận rủi ro | Người có thẩm quyền quyết định tiếp tục dù rủi ro còn tồn tại | Người phê duyệt, cơ sở quyết định, thời hạn, điều kiện và biện pháp theo dõi |
| Loại bỏ hoặc giảm rủi ro bằng thay đổi | Thay đổi yêu cầu, thiết kế hoặc quy trình để loại bỏ nguyên nhân hoặc giảm hậu quả | Thay đổi được thực hiện, bằng chứng xác nhận và rủi ro sau thay đổi |

**Hoãn kiểm thử** là trạng thái tạm thời. Cần có điều kiện để mở lại công việc, chẳng hạn khi môi trường tích hợp được cấp hoặc chủ nghiệp vụ xác nhận quy tắc.

**Xác minh thay thế** có thể gồm review thiết kế, kiểm tra hợp đồng API, phân tích cấu hình, mô phỏng lỗi, kiểm tra nhật ký hoặc đối soát dữ liệu. Cần nêu phương pháp đó chứng minh được điều gì và không chứng minh được điều gì.

**Chấp nhận rủi ro** là quyết định quản trị, không phải kết quả kỹ thuật của một test case. Người thiết kế kiểm thử có thể đề xuất và cung cấp bằng chứng, nhưng không tự chấp nhận rủi ro vượt thẩm quyền.

Nếu rủi ro liên quan đến yêu cầu pháp lý, hợp đồng, an toàn hoặc chính sách bảo mật bắt buộc, không được tự coi chi phí hoặc khó khăn kiểm thử là căn cứ để bỏ qua nghĩa vụ. Cần chuyển đúng người có thẩm quyền để xác định phương án tuân thủ.

## 4. Nội dung cần có trong bản ghi rủi ro còn lại

Một bản ghi tốt phải đủ thông tin để người khác hiểu quyết định mà không cần hỏi lại người đã tạo bản ghi. Tùy quy trình của dự án, có thể dùng các trường sau:

| Trường | Nội dung |
|---|---|
| Risk ID | Mã duy nhất, ổn định qua các lần cập nhật |
| Nguồn yêu cầu | Mã yêu cầu, quy tắc, phiên bản hoặc quyết định nghiệp vụ |
| Mô tả rủi ro | Điều kiện, lỗi có thể xảy ra và hậu quả |
| Phạm vi ảnh hưởng | Người dùng, giao dịch, dữ liệu, dịch vụ hoặc quy trình bị tác động |
| Rủi ro ban đầu | Xác suất, ảnh hưởng và cơ sở đánh giá trước kiểm soát |
| Biện pháp kiểm soát | Kiểm tra, giới hạn, giám sát, cơ chế phục hồi hoặc quy trình vận hành đang áp dụng |
| Bằng chứng hiện có | Test case, kết quả, review, mô phỏng, log, sự cố hoặc tài liệu liên quan |
| Rủi ro còn lại | Xác suất, ảnh hưởng và giới hạn sau kiểm soát |
| Trạng thái kiểm thử | Đã kiểm thử, hoãn, bị chặn, thay thế, không có test riêng hoặc chờ quyết định |
| Lý do chưa thiết kế test | Lý do cụ thể và bằng chứng hỗ trợ |
| Phương án xử lý | Giảm thiểu, xác minh thay thế, theo dõi, chuyển giao hoặc chấp nhận |
| Người sở hữu | Người chịu trách nhiệm theo dõi và xử lý rủi ro |
| Người phê duyệt | Người có thẩm quyền chấp nhận hoặc quyết định phạm vi |
| Hạn xem xét | Ngày, mốc phát hành hoặc sự kiện phải đánh giá lại |
| Lịch sử | Ngày cập nhật, người cập nhật và lý do thay đổi |

Không phải dự án nào cũng dùng đúng tên trường này. Điều quan trọng là giữ được dấu vết của rủi ro, quyết định, bằng chứng, trách nhiệm và điều kiện xem xét lại.

### Viết lý do chưa thiết kế test sao cho có thể đánh giá

Một lý do yếu: “Không cần test vì xác suất thấp.”

Một lý do có thể đánh giá: “Chưa thiết kế test tích hợp trực tiếp cho tình huống nhà cung cấp ghi nhận giao dịch nhưng mất phản hồi vì môi trường thử nghiệm hiện tại không hỗ trợ điều khiển trạng thái này. Nhóm đã kiểm tra xử lý timeout bằng mô phỏng, xác minh cơ chế tra cứu trạng thái và kiểm tra đối soát. Hành vi thực tế của nhà cung cấp trong tình huống này vẫn chưa được xác minh; Risk Owner theo dõi kết quả đối soát và xem xét lại khi nhà cung cấp cung cấp môi trường thử nghiệm phù hợp.”

Lý do thứ hai xác định tình huống, giới hạn, bằng chứng đã có, khoảng trống còn lại, người chịu trách nhiệm và điều kiện xem xét lại. Nó không tuyên bố rủi ro đã biến mất.

## 5. Ví dụ: ghi nhận rủi ro còn lại trong thanh toán

Giả sử quy trình đặt hàng có tình huống sau:

1. Hệ thống gửi yêu cầu thanh toán tới nhà cung cấp.
2. Nhà cung cấp có thể ghi nhận giao dịch nhưng phản hồi không tới hệ thống do timeout.
3. Nếu hệ thống gửi lại yêu cầu thu tiền như một giao dịch mới, khách hàng có thể bị tính phí hai lần.

### Bản ghi minh họa

| Trường | Giá trị |
|---|---|
| Risk ID | R-PAY-07 |
| Nguồn | Quy tắc xử lý kết quả thanh toán không xác định, phiên bản yêu cầu hiện hành |
| Mô tả | Khi nhà cung cấp đã ghi nhận giao dịch nhưng phản hồi bị mất, hệ thống có thể gửi lại yêu cầu và tạo khoản thu trùng |
| Ảnh hưởng | Khách hàng bị thu tiền nhiều lần; trạng thái đơn và sổ đối soát không nhất quán |
| Rủi ro ban đầu | Xác suất ước lượng thấp; ảnh hưởng nghiêm trọng |
| Kiểm soát | Mã định danh giao dịch ổn định, tra cứu trạng thái trước khi gửi lại, đối soát định kỳ và cảnh báo giao dịch bất thường |
| Bằng chứng hiện có | Test mô phỏng timeout, kiểm tra cùng mã giao dịch khi thử lại, kiểm tra không tạo đơn hoặc khoản thu trùng trong mô phỏng |
| Rủi ro còn lại | Vẫn có thể xảy ra khi nhà cung cấp trả trạng thái không đầy đủ hoặc dữ liệu đối soát đến muộn |
| Trạng thái kiểm thử | Xác minh thay thế; kiểm thử trực tiếp với nhà cung cấp đang bị chặn |
| Lý do chưa thiết kế test trực tiếp | Môi trường thử nghiệm hiện tại không cho phép tạo tình huống đã ghi nhận giao dịch nhưng làm mất phản hồi |
| Phương án | Tiếp tục kiểm thử mô phỏng, theo dõi đối soát, yêu cầu nhà cung cấp xác nhận khả năng thử nghiệm tình huống |
| Người sở hữu | Chủ sở hữu tích hợp thanh toán |
| Người phê duyệt | Vai trò có thẩm quyền chấp nhận rủi ro phát hành theo quy trình dự án |
| Điều kiện xem xét lại | Khi có sandbox phù hợp, thay đổi hợp đồng tích hợp hoặc phát sinh giao dịch đối soát bất thường |

Ví dụ này minh họa cách tách **bằng chứng đã có** khỏi **bằng chứng còn thiếu**. Mô phỏng có thể xác nhận logic phía hệ thống, nhưng không xác nhận mọi hành vi của nhà cung cấp thật. Nếu mức rủi ro còn lại vượt ngưỡng chấp nhận của tổ chức, phát hành cần được giữ lại hoặc có biện pháp giảm thiểu khác được phê duyệt.

### Một ví dụ khác: không thiết kế test riêng vì đã được bao phủ

Giả sử test case TC-PAY-12 đã kiểm tra việc từ chối giao dịch khi mã tiền tệ không được hỗ trợ qua cùng điểm xử lý, cùng điều kiện và cùng kết quả. Một đề xuất test mới chỉ thay đổi tên kịch bản nhưng không thay đổi dữ liệu, điều kiện, đường đi hoặc bằng chứng cần thu thập.

Nhóm có thể ghi “không thiết kế test riêng” nếu đã xác nhận TC-PAY-12 bao phủ đầy đủ yêu cầu đó. Bản ghi cần liên kết tới TC-PAY-12 và giải thích phạm vi tương đương. Nếu một đường đi khác gọi API trực tiếp, dùng vai trò khác hoặc có tác động dữ liệu khác, không được kết luận là trùng lặp chỉ dựa trên tên lỗi.

## 6. Ma trận quyết định khi chưa có test case

Trước khi quyết định bỏ hoặc hoãn một test, hãy trả lời lần lượt:

| Câu hỏi | Nếu câu trả lời là Có | Hành động gợi ý |
|---|---|---|
| Yêu cầu và kết quả mong đợi đã rõ chưa? | Có | Tiếp tục đánh giá khả năng và lợi ích thiết kế test. |
| Có thể thực hiện test trong môi trường hiện tại không? | Không | Xác định điều kiện chặn, phương án thay thế và người xử lý. |
| Có test hiện hữu bao phủ cùng điều kiện và kết quả không? | Có | Liên kết test hiện hữu và ghi rõ lý do không tạo test trùng. |
| Rủi ro còn lại có thấp và nằm trong ngưỡng được duyệt không? | Có | Ghi bằng chứng, biện pháp theo dõi và người phê duyệt nếu cần. |
| Hậu quả có thể nghiêm trọng hoặc thuộc yêu cầu bắt buộc không? | Có | Đưa ra quyết định ưu tiên riêng; không tự bỏ qua vì xác suất thấp. |
| Có phương pháp xác minh thay thế tạo được bằng chứng hữu ích không? | Có | Ghi phương pháp, phạm vi và giới hạn của bằng chứng. |

Nếu yêu cầu chưa rõ, hãy làm rõ yêu cầu trước khi chốt kết quả mong đợi. Nếu test bị chặn bởi môi trường, ghi trạng thái hoãn và điều kiện mở lại. Nếu đã có kiểm thử tương đương, giữ liên kết tới test đó. Nếu đề xuất chấp nhận rủi ro, chuyển người có thẩm quyền phê duyệt.

Không nên dùng một trạng thái chung như “N/A” cho mọi lý do. Trạng thái cụ thể giúp báo cáo phân biệt công việc đã hoàn tất, công việc bị chặn và rủi ro được chấp nhận.

## 7. Theo dõi rủi ro còn lại trong suốt vòng đời

Rủi ro và quyết định kiểm thử thay đổi theo sản phẩm. Một rủi ro từng được đánh giá thấp có thể tăng lên khi số người dùng tăng, tích hợp thay đổi hoặc xuất hiện sự cố mới. Ngược lại, một kiểm soát mới có thể làm giảm rủi ro và thay đổi độ sâu kiểm thử cần thiết.

### Các sự kiện cần kích hoạt xem xét lại

- Yêu cầu, quy tắc nghiệp vụ hoặc tiêu chí chấp nhận thay đổi.
- Có lỗi nghiêm trọng, sự cố vận hành hoặc khiếu nại mới.
- Số lượng giao dịch, nhóm người dùng hoặc phạm vi dữ liệu tăng đáng kể.
- Nhà cung cấp thay đổi hợp đồng, API, cơ chế xác thực hoặc môi trường.
- Biện pháp kiểm soát không còn hoạt động hoặc không tạo được bằng chứng như dự kiến.
- Một test bị hoãn đã có đủ môi trường, dữ liệu hoặc quyền để thực hiện.
- Thời hạn chấp nhận rủi ro sắp hết hoặc mốc phát hành mới bắt đầu.

### Quy trình xem xét lại

1. Đối chiếu rủi ro với dữ liệu và sự cố mới.
2. Kiểm tra biện pháp kiểm soát còn hiệu lực và bằng chứng còn phù hợp không.
3. Đánh giá lại xác suất, ảnh hưởng và phạm vi phơi nhiễm.
4. Quyết định thiết kế test, bổ sung kiểm soát, tiếp tục hoãn hoặc đóng rủi ro.
5. Cập nhật người sở hữu, người phê duyệt, thời hạn và lịch sử quyết định.

Nếu một rủi ro được đóng, ghi rõ bằng chứng cho thấy nguyên nhân đã được loại bỏ hoặc rủi ro đã giảm tới mức được chấp nhận. Không đóng chỉ vì không còn test case đang mở.

## 8. Truy vết từ rủi ro tới test và quyết định

Truy vết hai chiều giúp nhóm giải thích tại sao một test được tạo, tại sao một test chưa được tạo và bằng chứng nào hỗ trợ quyết định.

| Thành phần | Thông tin cần liên kết |
|---|---|
| Yêu cầu | Mã yêu cầu, phiên bản và chủ sở hữu |
| Rủi ro | Risk ID, mô tả, xác suất, ảnh hưởng và biện pháp kiểm soát |
| Test case | Test ID, điều kiện, dữ liệu, kết quả mong đợi và Risk ID |
| Kết quả thực thi | Pass/fail, bằng chứng, môi trường và phiên bản |
| Quyết định chưa thiết kế test | Lý do, phương án thay thế, khoảng trống và người phê duyệt |
| Rủi ro còn lại | Mức sau kiểm soát, người sở hữu, hạn và điều kiện xem xét |

Ví dụ ma trận:

| Risk ID | Test hoặc bằng chứng | Trạng thái | Rủi ro còn lại / hành động |
|---|---|---|---|
| R-PAY-07 | TC-PAY-31 mô phỏng timeout; báo cáo đối soát | Xác minh thay thế | Chờ kiểm thử trực tiếp khi sandbox hỗ trợ tình huống; theo dõi giao dịch bất thường |
| R-PAY-08 | TC-PAY-12 kiểm tra tiền tệ không hỗ trợ | Được bao phủ bởi test hiện hữu | Không tạo test trùng; xem xét lại khi điểm xử lý hoặc hợp đồng thay đổi |
| R-SEC-03 | Chưa có test cho vai trò mới | Bị chặn do ma trận quyền chưa được xác nhận | Chủ sở hữu nghiệp vụ xác nhận quyền trước khi thiết kế và thực thi |

Khi một test thất bại, cập nhật rủi ro liên quan và đánh giá xem mức ưu tiên có thay đổi không. Khi một rủi ro chưa có test, người xem xét vẫn phải tìm được bản ghi và hiểu ai đang xử lý.

## 9. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Ghi “xác suất thấp” mà không có cơ sở | Không thể đánh giá mức tin cậy của quyết định | Ghi dữ liệu, mẫu quan sát hoặc nhận định chuyên gia và giới hạn của nó. |
| Coi test mô phỏng là bằng chứng đầy đủ cho hệ thống ngoài | Đánh giá quá cao phạm vi đã xác minh | Ghi rõ ranh giới mô phỏng và hành vi nhà cung cấp chưa được kiểm tra. |
| Dùng “N/A” hoặc “không cần” mà không giải thích | Rủi ro biến mất khỏi báo cáo | Ghi lý do, bằng chứng, trạng thái và người chịu trách nhiệm. |
| Hoãn test nhưng không có điều kiện mở lại | Công việc bị quên và rủi ro tồn tại vô thời hạn | Gắn người xử lý, hạn hoặc sự kiện kích hoạt. |
| Người thiết kế tự chấp nhận rủi ro nghiêm trọng | Quyết định vượt thẩm quyền và thiếu trách nhiệm giải trình | Chuyển người có thẩm quyền phê duyệt. |
| Đóng rủi ro khi test pass | Bỏ qua giới hạn phạm vi và điều kiện chưa kiểm tra | Đánh giá rủi ro còn lại sau tất cả kiểm soát và bằng chứng. |
| Không cập nhật sau sự cố hoặc thay đổi | Xếp hạng và kế hoạch kiểm thử trở nên lỗi thời | Xem xét lại khi có sự kiện kích hoạt. |

## 10. Checklist ghi nhận rủi ro còn lại

- [ ] Rủi ro có mã định danh và liên kết tới yêu cầu hoặc quy tắc nguồn.
- [ ] Điều kiện, lỗi có thể xảy ra và hậu quả được mô tả cụ thể.
- [ ] Rủi ro ban đầu và biện pháp kiểm soát được ghi riêng.
- [ ] Bằng chứng hiện có và giới hạn của bằng chứng được nêu rõ.
- [ ] Mức rủi ro còn lại được đánh giá sau kiểm soát.
- [ ] Trạng thái chưa thiết kế test được phân biệt với hoãn hoặc chấp nhận rủi ro.
- [ ] Lý do chưa thiết kế test có căn cứ và có thể xem xét lại.
- [ ] Phương án thay thế hoặc giảm thiểu được ghi cùng giới hạn của nó.
- [ ] Người sở hữu và người phê duyệt được xác định đúng thẩm quyền.
- [ ] Có hạn hoặc điều kiện kích hoạt việc xem xét lại.
- [ ] Test case, kết quả thực thi và quyết định có thể truy vết hai chiều.
- [ ] Rủi ro nghiêm trọng hoặc yêu cầu bắt buộc không bị bỏ qua chỉ vì khó kiểm thử.

## Kết luận

Ghi nhận rủi ro còn lại và lý do chưa thiết kế test giúp kế hoạch kiểm thử phản ánh trung thực cả bằng chứng đã có lẫn khoảng trống chưa giải quyết. Mỗi quyết định cần có căn cứ, người chịu trách nhiệm, phương án xử lý và điều kiện xem xét lại. Nhờ đó, nhóm có thể ưu tiên đúng rủi ro, giải thích phạm vi kiểm thử và tránh để các tình huống quan trọng biến mất khỏi quá trình quản lý chất lượng.
