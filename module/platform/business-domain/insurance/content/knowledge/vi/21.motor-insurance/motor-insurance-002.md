# Định danh xe bằng biển số, số khung và số máy

> **Trọng tâm bài học:** Tìm được một xe theo biển số không đồng nghĩa đã xác định đúng xe được bảo hiểm tại ngày xảy ra sự kiện. **Nguyên tắc cốt lõi:** Nối biển số, số khung, số máy, chứng cứ và phiên bản hợp đồng theo thời gian trước khi cho phép sử dụng quyền lợi hoặc hạn mức.

Một khách hàng gửi yêu cầu bồi thường kèm biển số đang có trên ảnh tai nạn. Hệ thống tìm ra hợp đồng còn hiệu lực mang biển số ấy, nhưng hợp đồng đó lại bảo hiểm cho xe khách hàng mua sau tai nạn. Ở chiều ngược lại, một yêu cầu chính đáng bị treo vì số máy trên dữ liệu bán hàng còn là số cũ, dù việc thay máy đã được xác minh và ghi nhận trước sự kiện. Cả hai vấn đề đều không giải quyết được bằng cách thêm một ô “biển số chuẩn”.

Bài học tập trung vào quyết định nghiệp vụ bảo hiểm xe cơ giới: xe nào là đối tượng của hợp đồng, chứng cứ nào cho phép kết luận, thay đổi nào cần xử lý và giới hạn nào được sử dụng. Đây không phải hướng dẫn thực hiện thủ tục đăng ký xe, kiểm định kỹ thuật, xác nhận nguồn gốc xe hoặc kết luận gian lận. Các cấu trúc dữ liệu và trạng thái dưới đây là đề xuất phân tích, phải được doanh nghiệp bảo hiểm phê duyệt trước khi dùng trong vận hành.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt vai trò định danh của biển số, số khung, số máy và mã xe nội bộ.
2. Chỉ ra vì sao tra cứu hiện tại không đủ cho việc giải quyết một sự kiện trong quá khứ.
3. Lập gói chứng cứ để phân biệt sai nhập liệu, thay đổi hợp pháp, thiếu dữ liệu và mâu thuẫn chưa giải quyết.
4. Đặc tả chuẩn hóa không làm mất ký tự có nghĩa hoặc tự sửa một xe thành xe khác.
5. Thiết kế quan hệ xe–biển số–động cơ–chủ xe–hợp đồng có thời gian hiệu lực và lịch sử xác minh.
6. Giải thích tác động của định danh tới yêu cầu bổ sung, yêu cầu trùng, khấu trừ và nhiều hồ sơ cùng dùng một hạn mức.
7. Viết tiêu chí chấp nhận và tình huống kiểm thử cho cả kết quả khớp, không khớp và chưa đủ bằng chứng.

## 1. Phạm vi nguồn và nguyên tắc ra quyết định

### 1.1. Ba lớp nguồn không thay thế nhau

| Lớp nguồn | Trả lời câu hỏi nào? | Không tự trả lời câu hỏi nào? |
|---|---|---|
| Quy định, dữ liệu và kết quả xác minh của cơ quan có thẩm quyền | Thông tin đăng ký, quan hệ nhận dạng và thay đổi chính thức được ghi nhận ra sao? | Doanh nghiệp phải bồi thường bao nhiêu theo một hợp đồng cụ thể? |
| Hồ sơ giao kết và điều khoản bảo hiểm | Xe nào được nhận bảo hiểm, quyền lợi nào có hiệu lực, nghĩa vụ thông báo và cách giải quyết là gì? | Một dấu số trên xe có nguyên thủy hoặc hợp pháp về kỹ thuật hay không? |
| Chứng cứ của sự kiện và hồ sơ vận hành | Xe nào xuất hiện trong sự kiện, dữ liệu được thu thập lúc nào, thiếu hoặc mâu thuẫn ở đâu? | Tự tạo quyền lợi ngoài hợp đồng hoặc thay quyết định của cơ quan đăng ký |

Thông tư 79/2024/TT-BCA, bản gốc tại Điều 3 khoản 3, mô tả biển số định danh theo chủ xe và có cơ chế thu hồi, giữ lại số để cấp cho xe khác, kèm ngoại lệ. Điều 19 đề cập hồ sơ cho trường hợp thay tổng thành máy, khung. Hai điểm này cho thấy không nên coi biển số là thuộc tính bất biến của một vật thể. Khi đặc tả thủ tục hiện hành phải đối chiếu cả văn bản sửa đổi, không dùng bản gốc như một bản hợp nhất mới nhất. [Bản công bố chính thức Thông tư 79/2024/TT-BCA](https://congbao.chinhphu.vn/van-ban/thong-tu-so-79-2024-tt-bca-43337/53043.htm).

**Đối chiếu sửa đổi năm 2026:** Thông tư 37/2026/TT-BCA, Điều 1–2, cập nhật việc nhận kết quả và dữ liệu chuyển quyền điện tử; Thông tư 62/2026/TT-BCA, Điều 7, tiếp tục sửa các nội dung của Thông tư 79, trong đó có lựa chọn chứng nhận vật lý hoặc dữ liệu điện tử và thủ tục thu hồi. Không biến bản chụp màn hình bất kỳ thành chứng cứ đã xác minh, cũng không mặc định chỉ giấy mới được tiếp nhận. BA cần xác nhận nguồn điện tử, phạm vi dữ liệu, phiên bản quy định và điều khoản chuyển tiếp với đầu mối có thẩm quyền; đây không phải hướng dẫn thủ tục đăng ký. [Thông tư 37/2026, Chương I](https://xdcs.cdnchinhphu.vn/446259493575335936/2026/4/29/37-bca-17774475322131775956925.pdf#page=1); [Thông tư 62/2026, Điều 7 và Điều 9](https://bocongan.gov.vn/media/bca-media/library-20260605151532-9df9cbdd-ea88-469d-a39a-a3aa772a0d17-thong-tu-62-2026.pdf#page=9).

Khuyến cáo ngày 24/10/2026 của Phòng CSGT Công an TP.HCM nêu tình trạng số khung, số máy thiếu ký tự hoặc không thống nhất giữa chứng nhận, cơ sở dữ liệu và thực tế. Với dấu số mờ hoặc mâu thuẫn, chủ xe cần liên hệ cơ quan đăng ký để đối chiếu; không tự sửa dấu nhận dạng. Bài học chỉ dùng nguồn này để xác định đường chuyển xác minh, không giao cho nhân viên bảo hiểm thẩm quyền chỉnh sửa đăng ký. [Khuyến cáo chính thức về rà soát dữ liệu xe](https://csgt-congan.hochiminhcity.gov.vn/wps/portal/Home/trang-chu/noi-dung-chi-tiet/tin-tuc-hoat-dong/doi4-tuyentuyencapdoidangkyxe2026).

Quy tắc vật chất ô tô Bảo Việt theo Quyết định 969/QĐ-BHBV năm 2026, Điều 1 và Điều 7, minh họa việc hợp đồng gồm nhiều tài liệu và hồ sơ bồi thường cần đối chiếu tài liệu về xe, bảo hiểm, chuyển quyền hoặc kiểm định tùy trường hợp. Đây là ví dụ của một sản phẩm, không phải bộ hồ sơ bắt buộc chung cho mọi doanh nghiệp và mọi sự kiện. [Quy tắc chính thức, Điều 1 và Điều 7](https://baovietonline.com.vn/uploads/attachment/quy-tac-bao-hiem-vat-chat-o-to-comprehensive-vehicle-insurance-en.pdf#page=4).

Cổng tra cứu Bảo Minh hiển thị riêng thông tin bên mua, chủ xe, biển số, số khung và số máy; giao diện tra cứu yêu cầu thêm thông tin đối chiếu ngoài thông tin phương tiện. Điều này minh họa hai vấn đề khác nhau: tìm đúng chứng nhận và bảo vệ thông tin khi cung cấp kết quả. Không suy từ giao diện ấy ra thuật toán đối sánh nội bộ của doanh nghiệp. [Cổng tra cứu chính thức Bảo Minh](https://cnbh.baominh.vn/tnds).

### 1.2. Nguyên tắc không được bỏ qua

> **Nguyên tắc nghiệp vụ:** Định danh xác nhận “đúng đối tượng”, còn trách nhiệm bảo hiểm cần thêm đúng hợp đồng, thời điểm, phạm vi, điều kiện và giới hạn. Không dùng một kết quả khớp dữ liệu để thay toàn bộ quyết định bồi thường; cũng không dùng một sai khác chưa rõ nguyên nhân để tự động kết luận gian lận hoặc từ chối.

Nguồn hành chính, điều khoản sản phẩm và mô hình học tập phải được ghi rõ trong đặc tả. Một con số xuất hiện ở ví dụ không được đưa vào cấu hình sản phẩm thật nếu chưa có căn cứ. Tương tự, thay đổi thông tin trên hệ thống bảo hiểm không phải là thao tác làm thay đổi hiệu lực của đăng ký xe.

## 2. Bốn lớp định danh và các chủ thể liên quan

### 2.1. Biển số: điểm tìm kiếm mạnh nhưng có lịch sử

Biển số thuận tiện vì người dùng dễ nhớ và ảnh sự kiện thường có thể hiện. Tuy nhiên, cùng một xe có thể có lịch sử biển số; cùng một số biển cũng có thể liên quan các xe khác nhau ở những giai đoạn khác nhau theo kết quả đăng ký. Vì vậy, câu hỏi cần đặt là “biển số này gắn với xe nào ở thời điểm đang xét?”, không chỉ là “xe hiện tại có biển số này là xe nào?”.

Một hệ thống chỉ lưu `bien_so_hien_tai` sẽ đánh mất ít nhất ba thông tin: mối liên hệ trước đó, ngày chuyển quan hệ và chứng cứ cho việc chuyển. Một hệ thống lấy biển số làm khóa duy nhất của đối tượng bảo hiểm còn có thể dồn lịch sử tổn thất của hai xe vật lý vào một hồ sơ.

Không mặc định thay biển số là thay xe, và không mặc định giữ biển số là giữ nguyên xe. Mỗi kết luận đều cần đối chiếu số khung, số máy, hồ sơ liên quan và thời điểm.

### 2.2. Số khung: đầu mối quan trọng để nối vật thể với hồ sơ

Số khung trên chứng từ hoặc kết quả kiểm tra được dùng làm bằng chứng quan trọng về phương tiện. Với xe có VIN chuẩn hóa, phải phân biệt quy tắc của loại mã đó với trường số khung tổng quát. Không áp một điều kiện “mọi số khung đều phải có đúng 17 ký tự” cho mọi loại xe, đời xe, thị trường và nguồn dữ liệu khi chưa có bộ quy tắc được xác minh.

Số khung khớp vẫn không phải bằng chứng duy nhất cho mọi quyết định. Có thể tồn tại lỗi chép lại giữa nhiều hệ thống, dữ liệu bị rút gọn hoặc mâu thuẫn với hồ sơ gốc. Hai bản ghi cùng sao chép từ một ảnh không phải hai nguồn độc lập. BA cần chỉ rõ cách kiểm tra và người có thẩm quyền kết luận, thay vì mô tả một phép so sánh chuỗi rồi gọi đó là xác minh xe.

Khi số khung thay đổi hoặc có dấu hiệu can thiệp, không xử lý như đổi tên hiển thị. Phải dừng đường tự động liên kết và chuyển quy trình xác minh thích hợp; kết quả sau đó mới quyết định giữ, tách hay thay quan hệ đối tượng bảo hiểm.

### 2.3. Số máy: nhận dạng cấu phần, không phải khóa duy nhất của toàn bộ xe

Số máy bổ sung khả năng kiểm chứng, đặc biệt khi biển số hoặc số khung trên chứng từ có vấn đề. Nhưng động cơ là cấu phần có thể có lịch sử thay thế theo hồ sơ được chấp nhận. “Số máy khác” cần được phân loại thành lỗi dữ liệu, thay đổi đã xác minh, thay đổi chưa rõ hoặc nghi vấn cần chuyển chuyên môn; không gộp tất cả thành một kết luận.

Với loại phương tiện không có cùng kiểu số máy như xe động cơ đốt trong, đặc tả phải căn cứ tài liệu hợp lệ của loại xe đó. Không tự ghi chuỗi `KHONGCO`, `0` hoặc lấy số pin thay số máy để vượt qua trường bắt buộc. Giá trị không áp dụng phải có loại lý do, nguồn xác nhận và quy tắc tiếp nhận riêng.

### 2.4. Mã xe nội bộ: điểm neo của hồ sơ, không phải chứng cứ pháp lý

Mã xe nội bộ giúp một doanh nghiệp liên kết lịch sử hợp đồng, thay đổi, giám định và yêu cầu bồi thường của một đối tượng đã được xác minh. Mã này không được sinh lại chỉ vì đổi biển số; cũng không được giữ cho một vật thể khác chỉ vì khách hàng tái sử dụng biển.

Nó là khóa quản lý do doanh nghiệp thiết kế, không thay số khung hay chứng nhận đăng ký. Nếu gộp nhầm hai xe, việc cấp cùng một mã nội bộ không làm cho chúng trở thành cùng xe. Cần có quy trình sửa liên kết và khôi phục phụ thuộc, thay vì chỉ sửa một trường tên.

| Thành phần | Vai trò đề xuất trong bảo hiểm | Điều không được suy diễn |
|---|---|---|
| Biển số | Tìm ứng viên và kiểm tra quan hệ tại một thời điểm | Khóa bất biến của vật thể xe |
| Số khung/VIN khi phù hợp | Đối chiếu nhận dạng phương tiện qua nguồn được chấp nhận | Chuỗi nhập đúng định dạng đồng nghĩa xe đã được xác minh |
| Số máy | Đối chiếu cấu phần và lịch sử thay đổi | Số máy phải luôn bất biến hoặc một mình xác nhận toàn bộ xe |
| Mã xe nội bộ | Liên kết hồ sơ doanh nghiệp sau quyết định xác minh | Giá trị pháp lý thay cho giấy tờ hoặc kết quả cơ quan có thẩm quyền |
| Số hợp đồng/chứng nhận | Xác định một quan hệ bảo hiểm và phạm vi tài liệu | Một xe chỉ có một hợp đồng trong suốt vòng đời |
| Mã sự kiện tổn thất | Gom các yêu cầu liên quan một sự kiện đã xác định | Cùng xe thì mọi tổn thất là một sự kiện |

### 2.5. Tách người với xe và tách vai trò với quyền nhận tiền

Bên mua ký kết và đóng phí theo quan hệ hợp đồng. Người được bảo hiểm có quyền lợi được bảo hiểm theo hồ sơ. Chủ xe, người sử dụng và người điều khiển có thể là các chủ thể khác nhau. Người thụ hưởng nếu có, bên nhận tiền theo chỉ định hợp lệ, ngân hàng có quyền lợi hoặc garage nhận thanh toán theo thỏa thuận cũng không mặc nhiên là cùng một người.

Khi doanh nghiệp M mua bảo hiểm cho xe do người khác sở hữu hoặc khi có ngân hàng tài trợ, phải lưu căn cứ cho từng vai trò. Không lấy tên người đang giữ biển số làm tên người có quyền nhận mọi khoản bồi thường. Chuyển quyền xe cũng không tự động sửa hồi tố người được bảo hiểm của một sự kiện trước chuyển quyền.

## 3. Chứng cứ, chuẩn hóa và mức độ chắc chắn

### 3.1. Lập bảng nguồn theo từng trường, không chỉ theo tài liệu

Một chứng từ có thể rõ biển số nhưng mờ số khung. Vì vậy, “đã có đăng ký xe” không đủ mô tả chất lượng của mọi trường. Gói chứng cứ cần ghi nội dung nhìn thấy, mức độ đầy đủ, mốc thời gian mà thông tin phản ánh và cách xác minh.

| Nguồn trong hồ sơ | Có thể hỗ trợ | Giới hạn cần ghi nhận |
|---|---|---|
| Chứng nhận hoặc dữ liệu đăng ký được tiếp nhận hợp lệ | Quan hệ xe, chủ xe, biển số, số khung, số máy theo nội dung và thời điểm của nguồn | Bản cũ có thể không phản ánh thay đổi mới; bản ảnh có thể thiếu mặt hoặc mờ |
| Tài liệu nguồn gốc, giao nhận, thay thế được chấp nhận | Nhận dạng xe hoặc cấu phần ở giai đoạn liên quan | Không tự thay quyết định đăng ký hoặc điều chỉnh bảo hiểm |
| Hồ sơ kiểm định phù hợp | Thông tin phương tiện và thời hạn trên tài liệu đó | Không chứng minh mọi thay đổi bảo hiểm đã được thông báo |
| Biên bản kiểm tra, giám định và ảnh được thu thập đúng quy trình | Dấu nhận dạng, đặc điểm xe và mối liên hệ với sự kiện | Không giao nhân viên quyền phán quyết về dấu số ngoài chuyên môn |
| Chứng nhận bảo hiểm, phụ lục, yêu cầu và xác nhận giao kết | Xe khai báo, phạm vi nhận bảo hiểm và thay đổi đã chấp thuận | Có thể chứa lỗi nhập liệu cần xử lý, không nên xóa bản ban đầu |
| Khai báo của khách hàng hoặc garage | Tín hiệu, diễn biến và yêu cầu cần xác minh | Không mặc định là chứng cứ đủ để đổi đối tượng bảo hiểm |
| Dữ liệu nhập lại, dữ liệu từ đại lý | Thông tin phục vụ tìm kiếm và so sánh | Có thể cùng nguồn với các bản khác, không tăng độ độc lập của bằng chứng |

Không yêu cầu tất cả nguồn cho mọi hồ sơ. Cần chọn nguồn tối thiểu đủ trả lời nghi vấn cụ thể, theo sản phẩm và quy trình đã duyệt. Nếu chỉ thiếu trang thể hiện số máy, yêu cầu bổ sung có thể nhắm đúng trang hoặc xác nhận đó, thay vì bắt nộp lại cả bộ hồ sơ không liên quan.

### 3.2. Phân biệt bốn giá trị trước khi lưu

Với mỗi trường nhận dạng, nên phân biệt:

- **Giá trị quan sát:** nội dung đúng như trên tài liệu hoặc ảnh, kể cả dấu cách hay phần không đọc được.
- **Giá trị chuẩn hóa để tìm kiếm:** biến đổi theo quy tắc được duyệt nhằm giảm khác biệt trình bày.
- **Giá trị đã xác minh:** kết quả được chấp nhận sau đối chiếu, gắn với căn cứ và khoảng hiệu lực.
- **Giá trị đang tranh chấp:** ứng viên chưa được chấp nhận hoặc bị thay thế, vẫn giữ để giải thích lịch sử.

Ví dụ, `00A-001.23` và `00A 00123` là hai biểu diễn giả lập dùng để học. Nếu quy tắc của nhóm biển tương ứng cho phép bỏ dấu ngăn cách để tìm kiếm, chúng có thể tạo cùng khóa tìm kiếm. Điều này chỉ tạo ứng viên; nó không tự xác nhận nơi cấp, tính hợp lệ, chủ xe hay hợp đồng. Không dùng những chuỗi ví dụ này để lập chứng nhận thật.

Tương tự, chuỗi số máy có số `0` đầu phải được lưu như văn bản. Việc ép sang số rồi mất `0` không phải chuẩn hóa vô hại. Với dấu gạch hoặc ký tự đặc biệt trong số khung, số máy, phải xác định đó là định dạng trình bày hay thành phần có nghĩa của hệ mã trước khi loại bỏ.

### 3.3. Các quy tắc chuẩn hóa cần đặc tả rõ

1. Giữ bản nhập gốc và nguồn, không ghi đè bằng bản đã xử lý.
2. Loại khoảng trắng thừa ở đầu, cuối nếu không làm thay đổi ý nghĩa; ghi rõ quy tắc cho khoảng trắng ở giữa.
3. Chuyển chữ hoa cho mục đích tìm kiếm chỉ theo nhóm mã phù hợp, không xem đây là việc sửa chứng từ.
4. Không tự đổi `O` thành `0`, `I` thành `1`, `B` thành `8` trong giá trị đã xác minh.
5. Kết quả nhận dạng ký tự từ ảnh phải được xem là dữ liệu máy đọc, chưa phải xác nhận của con người có thẩm quyền.
6. Không bổ sung ký tự thiếu bằng dự đoán từ hãng xe, đời xe hoặc bản ghi gần giống.
7. Không bỏ số `0` đầu, không ép kiểu số và không cắt phần đầu chỉ vì hệ thống cũ giới hạn độ dài.
8. Tách trạng thái chưa có, chưa thu thập, không đọc được, không áp dụng và bị mâu thuẫn; không gom thành một giá trị rỗng.
9. Phân biệt số đầy đủ với giá trị đã che bớt. Chuỗi có dấu `*` không được coi là một số khung đầy đủ.
10. Gắn phiên bản quy tắc chuẩn hóa; thay quy tắc tìm kiếm không tự thay kết luận hồ sơ trước đó.
11. Lỗi định dạng chỉ là lỗi dữ liệu đầu vào cho tới khi có căn cứ rộng hơn; không tự chuyển thành lỗi hợp đồng hoặc kết luận gian lận.
12. Bất kỳ thay đổi có ý nghĩa nhận dạng nào đều phải có người xử lý, lý do và nguồn chấp thuận.

### 3.4. Mức độ khớp phải là kết quả có lý do

Không dùng một nhãn `MATCH=true` cho tất cả trường hợp. Bộ trạng thái học tập sau tách được các đường xử lý:

| Kết quả định danh | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Đã xác minh cùng xe tại mốc xét | Căn cứ đủ theo quy trình, không còn mâu thuẫn trọng yếu chưa giải quyết | Chuyển sang kiểm tra trách nhiệm bảo hiểm |
| Có ứng viên, còn thiếu căn cứ | Có tín hiệu phù hợp nhưng chưa đủ kết luận | Bổ sung có mục tiêu hoặc chuyển người phụ trách |
| Mâu thuẫn trọng yếu | Nguồn đáng tin đang chỉ về các xe hoặc lịch sử khác nhau | Dừng tự động gán, xác minh và lưu quyết định |
| Đã xác minh khác xe | Căn cứ cho thấy đối tượng yêu cầu không phải xe trong quan hệ đang xét | Tìm quan hệ đúng hoặc xử lý theo thẩm quyền, không tự lấy hạn mức của xe cũ |
| Chưa thể xác định | Chưa có ứng viên hoặc dữ liệu không đủ để so sánh | Tiếp nhận thông tin và hướng dẫn tiếp theo, không bịa quan hệ |

Kết quả có thể khác nhau giữa ngày hiện tại và ngày sự kiện. Một quan hệ bị đóng sau bán xe vẫn có thể là quan hệ đúng để giải quyết tổn thất trước đó.

## 4. Thiết kế lịch sử nhận dạng theo thời gian

### 4.1. Tách thời điểm có hiệu lực với thời điểm biết thông tin

Một thay đổi động cơ có hiệu lực theo hồ sơ từ ngày 01/03 nhưng đến ngày 05/03 doanh nghiệp mới ghi nhận. Một tài liệu điều chỉnh lỗi đánh máy phát hành ngày 10/08 có thể xác nhận giá trị đúng của giai đoạn tháng 5. Hai trường hợp không được ép thành cùng một thao tác “sửa ngày hôm nay”.

Cần hỏi riêng:

- Quan hệ này được xác minh là đúng cho khoảng thời gian nào?
- Doanh nghiệp nhận chứng cứ khi nào?
- Ai chấp thuận kết quả và vào lúc nào?
- Kết quả có làm thay đổi một quyết định bảo hiểm đã có không?
- Việc hiệu chỉnh dữ liệu có được phép cập nhật vào chứng nhận hoặc cần phụ lục riêng?

Lưu lịch sử nhận dạng không có nghĩa cho phép tự lùi ngày hiệu lực bảo hiểm. Nếu có tranh chấp về thời điểm thay đổi hoặc chấp thuận, phải dùng quy trình được duyệt và giữ nguyên dấu vết; BA không được đặt một mốc thuận tiện để làm cho hồ sơ qua kiểm tra.

### 4.2. Các quan hệ nên được mô tả riêng

| Quan hệ nghiệp vụ | Nội dung tối thiểu | Kiểm soát quan trọng |
|---|---|---|
| Xe–biển số | Xe nội bộ, số biển, loại quan hệ, thời gian được xác minh, nguồn | Không gộp xe chỉ vì cùng biển ở hai giai đoạn |
| Xe–số khung | Giá trị, loại mã, tình trạng đầy đủ, căn cứ, khoảng liên quan | Mâu thuẫn trọng yếu không tự sửa bằng kết quả gần đúng |
| Xe–động cơ/số máy | Giá trị cũ/mới, nguồn thay đổi, mốc áp dụng, trạng thái chấp thuận | Không xóa máy cũ; không tự coi thay máy là thay xe hoặc ngược lại |
| Xe–chủ thể | Chủ xe, người sử dụng hoặc người điều khiển, vai trò và mốc thời gian | Không đồng nhất chủ xe với bên mua, người được bảo hiểm hay người nhận tiền |
| Hợp đồng–xe | Đối tượng được nhận bảo hiểm, quyền lợi, phụ lục, thời hạn và phiên bản | Sửa hồ sơ xe không tự sửa phạm vi đã giao kết |
| Sự kiện–xe | Xe được xác minh trong sự kiện, thời điểm, chứng cứ và quyết định | Không đổi xe sự kiện chỉ vì tìm kiếm hiện tại trả về xe khác |
| Yêu cầu–sự kiện–quyền lợi | Quan hệ hồ sơ, lần bổ sung, chi phí, quyết định và hạn mức | Cùng xe không đủ để khẳng định trùng yêu cầu |

Trong thời gian chờ xác minh, có thể lưu nhiều ứng viên. Nhưng ứng viên không được đóng vai trò quan hệ đã chấp thuận trong bước duyệt chi. Nếu nghiệp vụ cho phép một phần xử lý trước, phải chỉ rõ phần đó không phụ thuộc nghi vấn nào và ai có quyền cho phép; không mặc định mọi hồ sơ đều được thanh toán một phần.

### 4.3. Biểu diễn mốc biên nhất quán

Khi cần phân biệt hai quan hệ liên tiếp, đặc tả phải quy ước ranh giới rõ ràng. Ví dụ học tập dùng khoảng bắt đầu có tính, kết thúc không tính: quan hệ cũ kết thúc tại thời điểm T, quan hệ mới bắt đầu tại T. Đây là quy ước mô hình, không thay nội dung thời hạn trên giấy tờ thật.

Nếu nguồn chỉ ghi ngày, còn sự kiện nằm đúng ngày chuyển quan hệ, không tự thêm giờ để có đáp án. Cần kiểm tra loại mốc được nguồn xác nhận, cách áp dụng đã duyệt và khả năng phải bổ sung. “Không rõ trước hay sau” là một kết quả có ý nghĩa, không phải lỗi cần giấu bằng giá trị mặc định.

### 4.4. Sửa liên kết nhầm cần đánh giá dây chuyền

Khi hai xe bị gộp nhầm, việc tách phải rà các phụ thuộc: hợp đồng, ảnh, sự kiện, yêu cầu trùng, khấu trừ, hạn mức, khoản đã duyệt, khoản đã chi và báo cáo lịch sử tổn thất. Chỉ sửa màn hình xe mà để các khoản chi vẫn nối sai sẽ tạo hồ sơ trông đúng nhưng số tiền sai.

Người xử lý cần biết đối tượng trước sửa, đối tượng sau sửa, danh sách phụ thuộc, ảnh hưởng tài chính và quyết định duyệt. Bản ghi ban đầu không bị xóa khỏi lịch sử kiểm toán. Nếu có khoản đã chi sai, phải chuyển quy trình điều chỉnh hoặc thu hồi được phê duyệt; không âm thầm trừ vào một hồ sơ khác.

## 5. Luồng đối sánh và bảng quyết định

### 5.1. Hai câu hỏi được giải quyết theo thứ tự

**Câu hỏi A: đúng xe chưa?** Thu thập mốc sự kiện, ứng viên theo các mã, quan hệ lịch sử và căn cứ. Kết luận phải nêu cùng xe, khác xe hoặc còn thiếu/mâu thuẫn.

**Câu hỏi B: hợp đồng này có trách nhiệm gì?** Sau khi xác định xe, kiểm tra người có quyền lợi, thời hạn, điều kiện hiệu lực, phạm vi, loại trừ, khấu trừ, giới hạn và số đã sử dụng theo đúng phiên bản. Câu trả lời A đúng không làm câu trả lời B tự động là có chi trả.

Với xe có cả bảo hiểm vật chất và trách nhiệm dân sự, cùng một nhận dạng xe có thể được tái sử dụng làm chứng cứ chung nhưng các quan hệ quyền lợi vẫn khác nhau. Không trừ chi phí sửa xe mình vào giới hạn trách nhiệm đối với bên thứ ba chỉ vì cùng một vụ việc.

### 5.2. Bảng quyết định cho các tình huống thường gặp

| Tình huống | Điều chưa được phép kết luận | Hướng xử lý cần đặc tả |
|---|---|---|
| Cùng biển, số khung và máy phù hợp tại ngày sự kiện | Chắc chắn có trách nhiệm bảo hiểm | Chốt kết quả định danh nếu đủ căn cứ, tiếp tục xét hợp đồng |
| Cùng biển nhưng số khung khác | Một xe chỉ bị sai một ký tự | Kiểm tra lịch sử biển, chứng từ và khả năng khác xe; chặn tự động gán |
| Khác biển, số khung khớp, có nguồn về đổi biển | Là xe khác hoặc tự động đủ quyền lợi | Xác minh khoảng quan hệ, kiểm tra phụ lục/nghĩa vụ liên quan |
| Số máy khác, có hồ sơ thay máy được chấp thuận | Số máy cũ trên mọi hồ sơ đều phải xóa | Giữ lịch sử, xác định máy tại ngày sự kiện và ảnh hưởng bảo hiểm |
| Số máy khác, chưa có căn cứ | Đương nhiên gian lận | Yêu cầu đúng tài liệu, chuyển xác minh và lưu câu hỏi đang mở |
| Số khung chỉ có vài ký tự cuối | Đủ duy nhất vì danh sách hiện tại chỉ có một ứng viên | Bổ sung hoặc đối chiếu nguồn đầy đủ; không dùng hậu tố làm khóa chắc chắn |
| Kết quả từ ảnh khác dữ liệu đã xác minh | Ảnh đọc máy luôn đúng hơn hồ sơ | Kiểm tra ảnh gốc và chất lượng đọc; giữ cả giá trị quan sát |
| Hai bản dữ liệu giống nhau nhưng cùng nguồn nhập | Có hai nguồn độc lập | Ghi quan hệ nguồn gốc, không nhân đôi độ tin cậy |
| Chỉ tìm được hợp đồng mới sau tái tục | Dùng quyền lợi mới để xét sự kiện cũ | Tìm phiên bản tại sự kiện và kỳ hạn mức liên quan |
| Biển đã chuyển sang xe khác sau ngày sự kiện | Chuyển yêu cầu quá khứ sang xe mới | Tìm theo lịch sử, giữ xe và hợp đồng của sự kiện |
| Xe chưa có biển ở khâu yêu cầu bảo hiểm | Được phép cấp mọi sản phẩm hoặc phải từ chối mọi sản phẩm | Kiểm tra điều kiện sản phẩm, nguồn định danh thay thế và quy trình được duyệt |
| Dữ liệu chứng nhận bị sai nhưng xe đã được chứng minh | Nhân viên được tự sửa hồi tố hoặc hợp đồng tự vô hiệu | Phân loại sai sót, xin quyết định theo thẩm quyền, giữ chứng cứ và phiên bản |

### 5.3. Sơ đồ có đường thiếu và mâu thuẫn

```mermaid
flowchart TD
    A[Tiếp nhận thông tin phương tiện và sự kiện] --> B[Xác định mốc thời gian cần đối chiếu]
    B --> C[Giữ dữ liệu gốc và lập khóa tìm kiếm]
    C --> D[Tìm ứng viên theo biển khung máy và lịch sử]
    D --> E{Có ứng viên đủ để đối chiếu?}
    E -->|Không| F[Bổ sung có mục tiêu hoặc xác minh nguồn]
    F --> C
    E -->|Có| G[Đối chiếu từng trường với chứng cứ]
    G --> H{Có mâu thuẫn trọng yếu?}
    H -->|Có| I[Dừng tự động gán và chuyển người có thẩm quyền]
    I --> J{Đã có kết quả xác minh?}
    J -->|Chưa| K[Giữ trạng thái chờ và theo dõi hồ sơ]
    K --> I
    J -->|Có| L{Cùng xe tại ngày sự kiện?}
    H -->|Không| L
    L -->|Không| M[Tìm quan hệ đúng hoặc xử lý khác xe]
    M --> N[Lưu quyết định và căn cứ]
    L -->|Có| O[Khóa xe và phiên bản hợp đồng của sự kiện]
    O --> P[Kiểm tra phạm vi điều kiện và vai trò]
    P --> Q{Đủ căn cứ xét quyền lợi?}
    Q -->|Chưa| R[Yêu cầu bổ sung cho điều kiện còn thiếu]
    R --> P
    Q -->|Đủ| S[Kiểm tra trùng khấu trừ và hạn mức dùng chung]
    S --> T[Lập quyết định chi trả hoặc không chi theo căn cứ]
    T --> N
```

Đường “không chi” trong quyết định cuối phải có căn cứ và thẩm quyền riêng, không được suy ra từ việc hồ sơ từng đi qua trạng thái chờ. Thời gian chờ xác minh, thời hạn xử lý và các việc tiếp tục được phép làm phải theo quy trình áp dụng; sơ đồ không tạo một cơ chế trì hoãn không giới hạn.

## 6. Định danh trong từng bước của vòng đời bảo hiểm

### 6.1. Tư vấn, báo phí và yêu cầu bảo hiểm

Thông tin sơ bộ đủ cho một báo phí tham khảo có thể chưa đủ cho giao kết. BA phải tách trạng thái báo phí ước tính, yêu cầu chờ xác minh và hợp đồng đã phát hành. Nếu một sản phẩm có luồng cho xe chưa có biển, phải nêu nguồn nhận dạng thay thế được chấp nhận, bước kiểm tra và cách bổ sung biển sau đó; không tự thiết kế lối bỏ qua điều kiện sản phẩm.

Một nhân viên nhập thiếu số khung không nên tạo mã xe thứ hai ngay khi khách gửi thêm ký tự. Hệ thống cần tìm ứng viên và chuyển xác minh cập nhật, nhưng không tự gộp khi xuất hiện mâu thuẫn. Số hợp đồng tạm, báo giá và mã xe phải có quan hệ rõ, tránh phát hành trùng cho cùng một yêu cầu mà không ai nhận ra.

### 6.2. Phát hành và hiệu chỉnh sai nhập liệu

Trước phát hành, đối chiếu nguồn và xác nhận dữ liệu theo quy trình giúp giảm sai đối tượng. Sau phát hành, cần phân biệt sửa cách trình bày, sửa lỗi nhập liệu có chứng cứ và thay đổi thật của rủi ro được bảo hiểm. Ba việc này có thể có người duyệt, tài liệu và ảnh hưởng hiệu lực khác nhau.

Không để người nhập tự sửa số khung trên chứng nhận đã phát hành chỉ vì khách gọi điện. Gói đề nghị hiệu chỉnh phải cho thấy giá trị trước, giá trị đề nghị, nguồn chứng minh, hợp đồng liên quan và tác động tới hồ sơ đang mở. Quyết định chấp thuận hoặc không chấp thuận cần lưu được, thay vì chỉ để lại giá trị cuối.

### 6.3. Đổi biển, thay máy và thay chủ xe

Ba biến cố có thể diễn ra độc lập. Một xe đổi biển không nhất thiết đổi chủ; một xe thay máy không nhất thiết đổi biển; khách giữ biển để sử dụng cho xe khác không làm hợp đồng xe cũ tự chuyển sang vật thể mới. Người phân tích phải hỏi đúng biến cố thay vì dùng chung loại yêu cầu “cập nhật thông tin xe”.

Đặc tả nên có: lý do, chứng cứ, thời điểm thực tế được xác minh, thời điểm thông báo, tác động được thẩm định và văn bản bảo hiểm ghi nhận nếu cần. Thẩm quyền bảo hiểm xem xét ảnh hưởng tới rủi ro không thay thẩm quyền hành chính về đăng ký. Việc cơ quan đăng ký đã ghi nhận thay đổi cũng không tự chứng minh mọi nghĩa vụ theo hợp đồng bảo hiểm đã hoàn tất.

### 6.4. Tiếp nhận tổn thất và hồ sơ bổ sung

Yêu cầu cần giữ cả mã xe đã xác minh và ảnh chụp thông tin nhận dạng được dùng khi ra quyết định. Nếu khách nộp đăng ký mới sau sự kiện, nguồn đó được dùng để làm rõ lịch sử, không tự thay trường nhận dạng của sự kiện bằng giá trị hiện tại.

Một bộ hồ sơ bổ sung có thể là tài liệu làm rõ xe, hóa đơn mới, điều chỉnh chi phí hoặc quyết định thay thế chứng từ sai. Mỗi loại ảnh hưởng khác nhau. Chỉ bổ sung chứng cứ số máy không được tự tạo một sự kiện mới hoặc làm khấu trừ lần hai. Chỉ thay tên file hóa đơn cũng không được làm một khoản đã chi trở thành khoản mới.

### 6.5. Tái tục và lịch sử tổn thất

Khi tái tục, phải nối đúng vật thể xe và quan hệ rủi ro, không chỉ sao chép biển số cuối kỳ. Nếu biển chuyển sang xe khác, đưa lịch sử tổn thất của xe cũ sang xe mới có thể làm sai cả đánh giá rủi ro và quyền lợi. Nếu chỉ đổi biển cho cùng xe, cắt lịch sử lại làm mất thông tin cần thiết.

Sự kiện trước tái tục tiếp tục xét theo phiên bản có hiệu lực tại sự kiện và cách quy thuộc kỳ hạn mức của sản phẩm đó. Không lấy mức khấu trừ thấp hơn hoặc hạn mức mới lớn hơn chỉ vì hồ sơ bổ sung đến sau ngày tái tục. Ngược lại, việc nối lịch sử không có nghĩa tự cộng dồn giới hạn qua nhiều kỳ.

## 7. Ví dụ hoàn chỉnh: biển hiện tại dẫn tới sai xe, hồ sơ cũ vẫn phải xét đúng kỳ

### 7.1. Dữ kiện và quy tắc hoàn toàn giả lập

Toàn bộ mã, chủ thể, mốc, số tiền và quyền lợi trong ví dụ là dữ liệu học tập. Các chuỗi `BS-P1`, `KH-A001`, `MA-A0` chỉ là nhãn, không phải biển số, VIN hay số máy hợp lệ để sử dụng thật. Bài không khẳng định sản phẩm thực tế nào có các giới hạn này.

Doanh nghiệp bảo hiểm giả lập có hai xe vật lý:

| Thành phần | Xe A | Xe B |
|---|---|---|
| Mã xe nội bộ sau xác minh | XE-A | XE-B |
| Số khung nhãn học tập | KH-A001 | KH-B002 |
| Số máy ban đầu | MA-A0 | MA-B0 |
| Số máy sau thay đổi được xác minh | MA-A1 từ 01/03/2026 | Không thay đổi trong ca |
| Biển số nhãn học tập | BS-P1 trước 15/06/2026; BS-P2 từ 15/06/2026 | BS-P1 từ 01/07/2026 |
| Chủ thể sở hữu trong giai đoạn liên quan | Doanh nghiệp M trước 15/06; Lan sau chuyển quyền theo hồ sơ ca | Doanh nghiệp M từ khi mua xe B |

Các quan hệ biển và chuyển quyền nêu trên **được giả định đã có kết quả xác minh hợp lệ**, không mô phỏng toàn bộ thủ tục hành chính. Giai đoạn 15/06 đến trước 01/07 không có quan hệ đã chấp thuận giữa BS-P1 và một xe đang dùng trong ca. Không được tự kéo dài quan hệ XE-A cho kín lịch.

Hợp đồng giả lập của XE-A:

- Kỳ cũ `HD-A-CU`: từ 01/06/2025 đến trước 01/06/2026; xe đã được xác minh là KH-A001.
- Việc thay máy MA-A0 sang MA-A1 được ca giả định đã hoàn tất xác minh và được bảo hiểm ghi nhận: mốc áp dụng 01/03/2026, quyết định lưu ngày 05/03/2026.
- Quyền lợi sửa chữa đang xét có khấu trừ 2 triệu đồng mỗi sự kiện, giới hạn 50 triệu đồng mỗi sự kiện.
- Giới hạn dùng chung của quyền lợi trong kỳ cũ là 80 triệu đồng. Trước các hồ sơ đang xét đã chi 40 triệu đồng; không còn cam kết chưa chi nào khác.
- Quy tắc ca quy thuộc tổn thất theo ngày xảy ra sự kiện, kể cả hồ sơ bổ sung đến sau tái tục.
- Kỳ tái tục `HD-A-MOI`: bắt đầu 01/06/2026, giới hạn riêng 120 triệu đồng, khấu trừ 1 triệu đồng mỗi sự kiện. Không có chuyển số dư giữa hai kỳ trong ca.
- Hợp đồng `HD-B` của XE-B bắt đầu 01/07/2026, có giới hạn dùng chung riêng 60 triệu đồng. Không có thỏa thuận chuyển bảo hiểm từ A sang B.

Trong sự kiện A01 ngày 20/05/2026, doanh nghiệp M là bên mua và người được bảo hiểm theo hồ sơ giả lập; người lái là Dũng. Xe được ghi nhận trong chứng cứ sự kiện là KH-A001, máy MA-A1, biển BS-P1. Người nhận khoản thanh toán được quyết định theo chỉ dẫn hợp lệ trong hồ sơ A01, không đổi chỉ vì sau đó Lan mua xe hoặc M dùng biển cho xe B. Không giả định một người thụ hưởng riêng nếu hồ sơ ca không có.

Một sự kiện độc lập A02 của cùng XE-A xảy ra ngày 25/05/2026 cũng thuộc kỳ cũ và cùng giới hạn 80 triệu đồng. Mọi điều kiện trách nhiệm bảo hiểm khác của A01, A02 đều được giả định đã được bộ phận có thẩm quyền xác nhận; ca chỉ tập trung định danh và kiểm soát số tiền.

### 7.2. Dòng thời gian và các nguồn gây nhầm

| Mốc | Diễn biến | Hậu quả nếu chỉ nhìn dữ liệu hiện tại |
|---|---|---|
| 01/03/2026 | Xe A chuyển từ máy MA-A0 sang MA-A1 theo bộ hồ sơ giả lập đã xác minh | Dữ liệu bán hàng cũ vẫn có thể còn máy MA-A0 |
| 05/03/2026 | Doanh nghiệp lưu quyết định ghi nhận thay máy | Không được nhầm ngày nhập quyết định với ngày thay đổi đã xác minh |
| 20/05/2026 | A01 xảy ra: A, biển P1, máy A1 | Hợp đồng mới chưa bắt đầu |
| 25/05/2026 | A02 xảy ra, độc lập với A01 | Cùng xe không biến A02 thành hồ sơ trùng |
| 01/06/2026 | A tái tục sang kỳ mới | Hồ sơ cũ không được lấy giới hạn 120 |
| 15/06/2026 | A chuyển quyền; P2 gắn với A theo dữ liệu giả lập đã xác minh | Tên chủ hiện tại không tự thay chủ thể của sự kiện tháng 5 |
| 01/07/2026 | P1 gắn với xe B theo dữ liệu giả lập đã xác minh | Tra cứu P1 hiện tại trả về B |
| 10/07/2026 | Tiếp nhận hồ sơ A01, máy trên phiếu nhập lại là A0 | Có hai sai hướng: gán xe B hoặc coi khác máy là khác xe |
| 12/07/2026 | Đối chiếu lại chứng cứ sự kiện và quyết định ngày 05/03 | Xác nhận A01 đúng XE-A, máy A1 tại sự kiện; giữ phiếu sai làm dấu vết |

Kết quả định danh phải nêu rõ: **A01 liên quan XE-A tại ngày 20/05, không phải XE-B tại ngày tiếp nhận**. Hợp đồng áp dụng cho quyền lợi đang xét là HD-A-CU. Mã xe, quan hệ sự kiện, hợp đồng, bộ khấu trừ và kỳ giới hạn phải được khóa nhất quán trong quyết định, không chỉ sửa tên xe ở đầu trang.

### 7.3. Ba lựa chọn thiết kế và lý do

**Lựa chọn 1: dùng mã XE-A làm điểm neo nhưng tra quan hệ tại ngày sự kiện.** Lý do là biển P1 đã có quan hệ khác về sau. Chỉ tra biển hiện tại sẽ tìm đúng dữ liệu ngày hôm nay nhưng sai đối tượng của tổn thất tháng 5.

**Lựa chọn 2: giữ phiếu nhập MA-A0 và kết quả hiệu chỉnh MA-A1 riêng.** Lý do là sai phiếu không làm mất giá trị của bộ hồ sơ thay máy đã xác minh. Giữ lịch sử giúp giải thích người xử lý đã dựa vào đâu, đồng thời không biến một hiệu chỉnh hệ thống thành hành vi sửa chứng từ gốc.

**Lựa chọn 3: khóa cả kỳ giới hạn và cách nhận diện sự kiện trước khi tính bổ sung.** Lý do là cùng XE-A có hai kỳ hợp đồng và hai sự kiện. Nếu chỉ khóa xe mà không khóa quyền lợi, sự kiện và kỳ, hệ thống vẫn có thể trừ nhầm hoặc chi vượt.

### 7.4. Lần đầu A01 và bổ sung lũy kế

Ngày 15/07, chi phí sửa chữa được chấp nhận của A01 là 30 triệu đồng. Công thức **riêng của ca giả lập** là chi phí chấp nhận trừ khấu trừ một lần, rồi áp giới hạn sự kiện và giới hạn kỳ còn dùng được. Không có đồng chi trả hoặc điều kiện tỷ lệ khác trong ca.

```text
Đơn vị: triệu đồng
A01 lần đầu: chi phí chấp nhận = 30
Sau khấu trừ sự kiện = 30 - 2 = 28
Giới hạn mỗi sự kiện = 50
Giới hạn kỳ còn lại trước A01 = 80 - 40 = 40
Nghĩa vụ lũy kế A01 lần đầu = min(28, 50, 40) = 28
Đã thanh toán A01 sau quyết định lần đầu = 28
Giới hạn kỳ còn lại sau khoản chi = 80 - 40 - 28 = 12
```

Ngày 01/08, garage bổ sung chi phí hợp lệ 10 triệu đồng của chính A01. Biển trên hóa đơn mới là P2 vì chứng từ lập sau thay đổi, nhưng đối chiếu công việc sửa chữa, xe và sự kiện cho thấy đây vẫn là A01, XE-A. Kết quả này là giả định đã được người có thẩm quyền xác nhận; biển khác không tự đủ để nối hóa đơn.

```text
Chi phí chấp nhận lũy kế A01 = 30 + 10 = 40
Nghĩa vụ theo chi phí, trước xét phần kỳ còn dùng được = 40 - 2 = 38
Đã chi A01 = 28
Phần bổ sung cần xem xét = 38 - 28 = 10
Không trừ khấu trừ thêm lần nữa.
```

Nếu tính riêng hóa đơn mới 10 rồi trừ thêm 2, hệ thống sẽ chỉ chi thêm 8 và làm sai nghĩa vụ. Nếu coi P2 là xe khác rồi tạo sự kiện mới, lỗi định danh còn kéo theo sai khấu trừ và sai kiểm tra trùng.

### 7.5. Hai hồ sơ cạnh tranh cùng 12 triệu đồng còn lại

Giả định quy trình phân bổ của ca quy định thứ tự theo quyết định phê duyệt giữ hạn mức có kiểm soát, không theo ngày tạo bản nháp. A01 bổ sung được phê duyệt giữ 10 triệu đồng trước; sau đó A02 được chấp nhận nghĩa vụ 8 triệu đồng nhưng phải xét mức khả dụng còn lại. A02 không phải hồ sơ bổ sung A01 và có khấu trừ riêng đã được tính trong con số 8.

| Bước đã được chấp thuận trong ca | Đã chi kỳ cũ | Cam kết chưa chi | Khả dụng của kỳ cũ |
|---|---:|---:|---:|
| Sau lần đầu A01 | 40 + 28 = 68 | 0 | 12 |
| Giữ 10 cho A01 bổ sung | 68 | 10 | 2 |
| Giữ 2 cho A02 | 68 | 12 | 0 |
| Trả 10 bổ sung A01, đồng thời giải phóng giữ chỗ tương ứng | 78 | 2 | 0 |
| Trả 2 cho A02, đồng thời giải phóng giữ chỗ tương ứng | 80 | 0 | 0 |

Trong bảng, cam kết là **phần chưa chi**, không bao gồm khoản đã trả. Thanh toán 10 chuyển trạng thái từ giữ chỗ sang đã chi, không vừa giữ 10 vừa cộng thêm 10 vào tổng sử dụng. Việc kiểm tra khả dụng và xác nhận giữ chỗ cần không cho hai phê duyệt đồng thời cùng tiêu 12 triệu đồng.

A02 còn 6 triệu đồng chưa được thanh toán do giới hạn của ca; cần ghi lý do và hướng xử lý theo điều khoản giả lập, không tạo khoản phải trả vô điều kiện nếu sản phẩm không có cơ chế đó. Quy trình giả lập không được hiểu là quy định ưu tiên áp dụng chung cho thị trường.

### 7.6. Trùng, phát sinh thêm và tái tục

Sau đó có ba tình huống:

1. **Gửi lại đúng hóa đơn bổ sung 10 triệu đồng:** nối vào lần bổ sung A01 đã có, không tăng chi phí hoặc nghĩa vụ. Tên file khác hoặc biển hiển thị P2 không làm thành chi phí mới.
2. **Có chứng từ mới hợp lệ thêm 7 triệu đồng của A01:** chi phí lũy kế thành 47, sau khấu trừ một lần là 45, vẫn dưới trần sự kiện 50. Tuy nhiên kỳ cũ đã dùng hết 80, nên không phát sinh khoản chi thêm theo giả định của ca. Giữ sự khác biệt giữa chi phí được chấp nhận và số còn được trả.
3. **Nhân viên đề nghị dùng kỳ mới hoặc HD-B:** không chấp nhận chuyển hạn mức. HD-A-MOI có 120 và HD-B có 60 là hai quan hệ khác, không tài trợ cho A01/A02 tháng 5 theo quy tắc đã nêu.

Sau toàn bộ các bước, A01 đã nhận 38; A02 đã nhận 2; các khoản trước đó là 40. Tổng kỳ cũ bằng 80. Trong ca này, kỳ mới của A và hợp đồng B chưa bị sử dụng bởi các khoản nêu trên.

### 7.7. Năm ngoại lệ làm thay đổi đường xử lý

- **Chưa xác minh được mốc chuyển biển:** không tự chọn A hoặc B. Hồ sơ giữ trạng thái cần xác minh, chỉ tiếp tục những công việc được quy trình cho phép và không phụ thuộc kết luận đang thiếu.
- **Tài liệu về thay máy chưa được chấp thuận:** MA-A1 chưa là giá trị đã xác minh. Phải làm rõ ảnh hưởng nhận dạng và hợp đồng, không áp kết quả thuận lợi của nhánh chính.
- **Số khung trên chứng cứ sự kiện thực sự là KH-B002:** có thể đã chọn sai xe hoặc sai hồ sơ; cần điều tra liên kết theo thẩm quyền, không sửa ký tự cho khớp hợp đồng A.
- **Phát hiện khoản 40 đã chi trước kỳ đang bị ghi nhầm xe:** phải xác minh và điều chỉnh quyết định phụ thuộc trước khi tính lại khả dụng. Không đơn giản xóa khoản 40 để mở hạn mức.
- **Tài liệu bổ sung cho thấy một phần chi phí thuộc sự kiện mới:** tách phần theo căn cứ và quy tắc sự kiện của sản phẩm; không giữ chung A01 chỉ để tránh khấu trừ hoặc giới hạn.

## 8. Đầu ra BA cần bàn giao

### 8.1. Bộ dữ liệu quyết định tối thiểu

Không cần chép toàn bộ thông tin xe vào mọi bảng. Nhưng quyết định phải có cách truy lại được:

| Nhóm | Nội dung cần có trong đặc tả |
|---|---|
| Đối tượng | Mã xe, nhóm phương tiện, loại nhận dạng, các quan hệ đã xác minh liên quan |
| Thời gian | Ngày hoặc thời điểm sự kiện, khoảng hiệu lực nguồn, lúc nhận, lúc chấp thuận |
| Chứng cứ | Nguồn, phiên bản, trường được hỗ trợ, chất lượng và quan hệ với nguồn khác |
| Đối sánh | Ứng viên, giá trị gốc/chuẩn hóa/xác minh, mâu thuẫn và lý do kết luận |
| Hợp đồng | Chứng nhận, phiên bản, phụ lục, đối tượng bảo hiểm, quyền lợi và hiệu lực |
| Vai trò | Bên mua, người được bảo hiểm, chủ xe, người lái, người thụ hưởng nếu có, người nhận tiền và căn cứ |
| Tổn thất | Mã sự kiện, yêu cầu gốc, lần bổ sung, chi phí và quan hệ trùng |
| Tiền | Khấu trừ, giới hạn, kỳ, số đã chi, cam kết chưa chi và phần khả dụng |
| Trách nhiệm | Người xác minh, thẩm quyền chấp thuận, điểm chuyển xử lý, kết quả và thông báo |
| Kiểm soát thay đổi | Giá trị trước/sau, lý do, quyết định ảnh hưởng, khả năng xem xét lại |

Khóa hạn mức phải phản ánh đúng định nghĩa sản phẩm. Có thể bao gồm hợp đồng, xe, quyền lợi, kỳ và nhóm giới hạn; không mặc định tất cả sản phẩm đều có một “hạn mức năm theo biển”. Nếu có giới hạn chia sẻ giữa nhiều xe trong hợp đồng đội xe, đó phải là quy tắc riêng được nêu rõ, không suy từ việc cùng chủ xe.

### 8.2. Ma trận trách nhiệm theo quyết định

| Quyết định | Vai trò tham gia đề xuất | Điểm BA phải xác nhận với đơn vị vận hành |
|---|---|---|
| Chấp nhận dữ liệu nhập và chất lượng nguồn | Người tiếp nhận, bộ phận dữ liệu | Trường nào bắt buộc ở từng giai đoạn, ai kiểm tra bản gốc |
| Kết luận cùng/khác xe khi không có tranh chấp | Người xác minh được phân quyền | Bộ chứng cứ tối thiểu, quyền tự động hóa và giới hạn |
| Giải quyết mâu thuẫn về dấu nhận dạng | Bộ phận chuyên môn và cơ quan có thẩm quyền khi cần | Đường chuyển, người theo dõi, tiêu chí quay lại |
| Chấp thuận thay đổi đối tượng/rủi ro | Thẩm định hoặc bộ phận quản lý hợp đồng | Hiệu lực, phụ lục, phí và tác động hồ sơ mở |
| Xác định trách nhiệm và số tiền | Bộ phận bồi thường theo phân quyền | Phiên bản, căn cứ, khoản bị giới hạn và quyền xem xét lại |
| Sửa gộp nhầm hoặc khoản đã chi | Đầu mối nghiệp vụ, kiểm soát, tài chính khi liên quan | Phạm vi điều chỉnh, phê duyệt và đối soát phụ thuộc |

Đây là vai trò gợi ý để thảo luận, không phải sơ đồ quyền hạn bắt buộc của mọi doanh nghiệp. BA không tự cấp cho một vai trò quyền sửa dữ liệu hành chính hay quyền duyệt tiền chỉ vì vai trò đó đang sử dụng màn hình.

### 8.3. Tiêu chí chấp nhận nghiệp vụ

1. Khi cùng biển số trả về hai xe ở các giai đoạn khác nhau, hệ thống trình bày khoảng thời gian và không tự chọn xe hiện tại cho sự kiện quá khứ.
2. Khi có ngày sự kiện nhưng thiếu giờ trong đúng ngày thay quan hệ, quy trình không tự bịa giờ; phải dùng quy tắc mốc đã duyệt hoặc chuyển làm rõ.
3. Khi dữ liệu nhập có số `0` đầu, lưu và đọc lại vẫn giữ đủ ký tự.
4. Khi nguồn chỉ có số khung rút gọn, trạng thái không được tự chuyển thành đã xác minh theo số đầy đủ.
5. Khi số máy thay đổi đã có căn cứ được chấp thuận, lịch sử máy cũ còn xem được và sự kiện được đối chiếu với máy đúng giai đoạn.
6. Khi xuất hiện mâu thuẫn số khung trọng yếu, chặn tự động gán hợp đồng; người xử lý thấy câu hỏi và nguồn cần làm rõ.
7. Khi sửa lỗi nhập liệu trên hợp đồng, giữ bản trước, lý do, thẩm quyền và dấu vết của tài liệu bảo hiểm điều chỉnh nếu có.
8. Khi cùng dữ liệu được sao chép qua hai kênh, đánh giá chứng cứ không mặc định coi đó là hai nguồn độc lập.
9. Khi sự kiện trước tái tục được khai báo sau tái tục, dùng đúng phiên bản và quy tắc kỳ của sự kiện, không mặc định dùng hợp đồng đang hiện hành.
10. Khi gửi lại cùng chứng từ dưới tên file hoặc biển số hiển thị khác, không tự tăng nghĩa vụ; có kết quả kiểm tra trùng theo chứng cứ chi phí.
11. Khi bổ sung chi phí thuộc cùng sự kiện, tính nghĩa vụ lũy kế và trừ phần đã chi phù hợp, không trừ lại khấu trừ một lần của sự kiện.
12. Khi hai yêu cầu cùng dùng một giới hạn, tổng đã chi cộng cam kết chưa chi không vượt giới hạn theo quy trình phân bổ đã duyệt.
13. Khi chuyển một khoản từ cam kết sang thanh toán, giảm cam kết đúng số tương ứng và không trừ hạn mức hai lần.
14. Khi sửa liên kết xe cho hồ sơ đã có quyết định, hệ thống yêu cầu đánh giá phụ thuộc tài chính thay vì chỉ sửa thông tin hiển thị.
15. Khi người tra cứu chỉ biết biển số, không mặc định được xem toàn bộ thông tin cá nhân, hợp đồng và lịch sử tổn thất của mọi ứng viên.
16. Khi kết luận định danh là đã khớp, quyết định chi trả vẫn yêu cầu đầy đủ các cổng điều kiện trách nhiệm và căn cứ theo sản phẩm.

## Lỗi thường gặp và cách sửa

1. **Dùng biển số làm khóa vĩnh viễn của xe.** Hậu quả là xe mới nhận lịch sử, hợp đồng hoặc hạn mức của xe cũ. Sửa bằng điểm neo nội bộ và quan hệ biển có thời gian, chứng cứ.
2. **Đổi biển là tạo xe mới vô điều kiện.** Cùng vật thể bị tách lịch sử, mất liên hệ tổn thất. Sửa bằng bước xác minh thay đổi trước khi quyết định giữ hay tách mã xe.
3. **Khớp số khung là tự động duyệt quyền lợi.** Bỏ qua hiệu lực, phạm vi và người có quyền lợi. Sửa bằng tách kết quả nhận dạng khỏi kết quả trách nhiệm bảo hiểm.
4. **Mọi số khung đều phải dài 17 ký tự.** Có thể loại dữ liệu hợp lệ của nhóm xe chưa được áp đúng chuẩn. Sửa bằng danh mục quy tắc theo loại mã và nguồn đã kiểm chứng.
5. **Tự đổi ký tự gần giống để làm khớp.** Hệ thống có thể biến mâu thuẫn thật thành “đúng xe”. Sửa bằng giữ dữ liệu gốc, chỉ tạo ứng viên, yêu cầu đối chiếu.
6. **Lưu số máy ở kiểu số.** Mất ký tự đầu và không biểu diễn được mã chữ. Sửa bằng lưu chuỗi cùng loại mã, không ép kiểu tùy tiện.
7. **Máy khác là từ chối ngay.** Không phân biệt thay máy hợp lệ với dữ liệu cũ. Sửa bằng quy trình xác minh lịch sử và ảnh hưởng hợp đồng.
8. **Chỉ giữ bản đăng ký mới nhất.** Không chứng minh được quan hệ tại sự kiện cũ. Sửa bằng nguồn và khoảng hiệu lực, bảo lưu chứng cứ đã dùng.
9. **Đếm bản sao là nguồn độc lập.** Tăng độ chắc chắn giả tạo khi mọi bản đều chép từ cùng lỗi. Sửa bằng lưu nguồn gốc và cách tạo tài liệu.
10. **Sửa mã xe mà không rà số tiền.** Khoản chi và cam kết vẫn chiếm nhầm giới hạn. Sửa bằng danh sách phụ thuộc, phê duyệt điều chỉnh và đối soát.
11. **Cùng xe là cùng sự kiện.** Có thể làm mất khấu trừ hoặc trộn giới hạn sự kiện độc lập. Sửa bằng xác định sự kiện theo sản phẩm và chứng cứ diễn biến.
12. **Biển khác là hóa đơn mới không trùng.** Chi trả lại khoản đã thanh toán. Sửa bằng kiểm tra chi phí, nhà cung cấp, công việc, sự kiện và chứng từ thay thế, không chỉ chuỗi biển.
13. **Hồ sơ bổ sung đến sau tái tục dùng quyền lợi mới.** Mở sai kỳ hoặc khấu trừ. Sửa bằng khóa phiên bản tại sự kiện và quy tắc quy thuộc kỳ.
14. **Tính cả khoản đã chi trong cam kết chưa chi.** Khả dụng bị trừ hai lần. Sửa bằng trạng thái tiền tách biệt và chuyển trạng thái có đối soát.
15. **Gắn người giữ biển với mọi khoản nhận tiền.** Trả sai chủ thể sau chuyển quyền. Sửa bằng vai trò theo thời điểm và căn cứ nhận tiền riêng.
16. **Công khai toàn bộ hợp đồng khi biết biển số.** Lộ thông tin khách hàng và ứng viên không liên quan. Sửa bằng phân quyền, thông tin đối chiếu phù hợp và giới hạn kết quả theo mục đích.

## Bài thực hành

Các bài sau độc lập, trừ khi đề bài dẫn lại ca ở mục 7. Không cộng số tiền giữa các bài và không xem giả định học tập là điều khoản thật.

### Bài 1. Kết quả tìm kiếm đúng nhưng hồ sơ được gán sai

Ngày 10/07, tra cứu biển P1 trả về XE-B với hợp đồng bắt đầu 01/07. Hồ sơ tổn thất ghi ngày 20/05, ảnh và tài liệu sự kiện có KH-A001. Dữ liệu lịch sử đã xác minh cho thấy P1 gắn với XE-A tại ngày 20/05. Đề xuất của nhân viên là “chọn hợp đồng B vì hệ thống tìm thấy và đang hiệu lực”.

Hãy nêu: xe nào cần xét, hợp đồng nào cần tìm tiếp, kết luận nào chưa thể rút ra chỉ từ định danh, và các trường cần sửa hoặc bảo vệ để tránh tiếp tục duyệt sai.

<details>
<summary>Đáp án gợi ý bài 1</summary>

Đối tượng sự kiện là XE-A theo căn cứ đã cho, không phải xe mang P1 hiện tại. Cần tìm hợp đồng/phiên bản bảo hiểm XE-A tại 20/05 và quy tắc quy thuộc kỳ. Kết quả cùng xe chưa chứng minh mọi điều kiện chi trả. Phải kiểm tra liên kết xe, sự kiện, hợp đồng, quyền lợi, khấu trừ và khóa hạn mức; không chỉ đổi tên hiển thị. Giữ lại lần gán nhầm trong lịch sử xử lý và rà phụ thuộc nếu đã có quyết định hoặc giữ tiền.

</details>

### Bài 2. Khác ký tự và thiếu nguồn

Nguồn nhập bán hàng có số máy `00AB120`; kết quả đọc máy từ ảnh mờ là `OOAB12O`; trường trong hệ thống cũ là `AB120`. Hai bản chụp được đính kèm nhưng đều xuất phát từ cùng một ảnh. Chưa có kết quả đối chiếu rõ số máy từ nguồn phù hợp.

Hãy phân loại ba chuỗi, chỉ ra những chuẩn hóa không được tự làm, và viết một yêu cầu bổ sung có mục tiêu. Có được đánh dấu “khác xe” hoặc “đã khớp” ngay không?

<details>
<summary>Đáp án gợi ý bài 2</summary>

Giữ ba giá trị quan sát với nguồn của chúng; `OOAB12O` là đầu ra đọc máy chưa xác minh, `AB120` có khả năng đã mất ký tự đầu nhưng chưa được tự phục hồi. Không tự đổi O/0 hoặc thêm 00 để kết luận. Hai bản sao không tạo hai chứng cứ độc lập. Có thể yêu cầu bản thể hiện rõ trường số máy hoặc nguồn đối chiếu được quy trình chấp nhận, kèm câu hỏi chính xác về các ký tự còn mờ. Trạng thái phù hợp là cần xác minh; chưa đủ căn cứ kết luận cùng hay khác xe.

</details>

### Bài 3. Thay máy thật hay sai nhập liệu?

Trong một ca độc lập, hợp đồng ghi máy C0. Khách nộp tài liệu cho biết đã thay sang C1 trước sự kiện; một nguồn khác lại ghi thay sau sự kiện. Người bán đề nghị sửa trường máy thành C1 từ ngày bắt đầu hợp đồng để hệ thống qua kiểm tra. Chưa có quyết định về mâu thuẫn thời gian hoặc tác động bảo hiểm.

Hãy lập bốn câu hỏi cần làm rõ và nêu điều không được phép thực hiện trước khi có kết quả.

<details>
<summary>Đáp án gợi ý bài 3</summary>

Cần làm rõ: thời điểm và xe liên quan trong từng nguồn; tình trạng xác minh thay động cơ/đăng ký; thời điểm doanh nghiệp được thông báo và căn cứ chấp thuận theo hợp đồng; các hồ sơ, quyết định hoặc khoản tiền đang phụ thuộc giá trị cũ. Không được lùi hiệu lực để làm khớp, xóa C0, coi sửa dữ liệu là chấp thuận bảo hiểm hoặc tự kết luận gian lận. Phân loại mâu thuẫn trọng yếu và chuyển đúng thẩm quyền; sau kết quả mới xác định quan hệ tại sự kiện và tác động hợp đồng.

</details>

### Bài 4. Bổ sung qua tái tục và hai hồ sơ dùng một giới hạn

Dùng đúng ca mục 7: kỳ cũ giới hạn 80, đã chi trước A01 là 40; A01 lần đầu chi 28. Bổ sung A01 làm nghĩa vụ lũy kế thành 38, được giữ thêm 10 trước. A02 có nghĩa vụ 8 sau khấu trừ và được phê duyệt sau. Kỳ mới có 120, hợp đồng B có 60.

Tính mức giữ cho A02, tổng A01/A02 sau thanh toán, số sử dụng kỳ cũ và ảnh hưởng lên hai giới hạn mới. Giải thích vì sao bổ sung A01 không được trừ khấu trừ lần hai.

<details>
<summary>Đáp án gợi ý bài 4</summary>

Sau A01 lần đầu còn 80 − 40 − 28 = 12. Giữ thêm 10 cho A01 còn khả dụng 2; A02 chỉ được giữ 2 theo thứ tự phân bổ đã giả định. Sau chi, A01 tổng 38, A02 là 2, cộng khoản trước đó 40 thành 80. Kỳ mới 120 và hợp đồng B 60 không bị trừ bởi các hồ sơ này. Bổ sung A01 cùng sự kiện và ca quy định khấu trừ một lần; phải tính nghĩa vụ lũy kế 38 rồi trừ đã chi 28, không áp khấu trừ lên riêng hóa đơn 10.

</details>

### Bài 5. Tách hai xe từng bị gộp nhầm

Một kiểm tra phát hiện XE-A và XE-B đã dùng chung mã nội bộ do trùng biển ở các giai đoạn khác nhau. Có hai hợp đồng, ba yêu cầu đang mở, một khoản giữ hạn mức và một khoản đã chi. Nhóm dữ liệu đề nghị chỉ tạo mã mới cho B rồi di chuyển ảnh xe.

Hãy lập phạm vi đối soát cần có trước khi coi việc tách hoàn tất, và viết hai tiêu chí chấp nhận cho nghiệp vụ sửa liên kết này.

<details>
<summary>Đáp án gợi ý bài 5</summary>

Phải rà chứng cứ, khoảng quan hệ biển/máy/chủ xe, hợp đồng và phiên bản, sự kiện, yêu cầu, trùng, khấu trừ, khóa hạn mức, cam kết, đã chi, người nhận tiền và báo cáo lịch sử tổn thất. Ảnh chỉ là một phụ thuộc. Tiêu chí thứ nhất: mỗi quyết định còn truy lại được đối tượng trước/sau sửa, căn cứ và người phê duyệt. Tiêu chí thứ hai: trước đóng việc tách, tiền và giới hạn của các hồ sơ phụ thuộc đã được đối soát; khoản đã chi sai nếu có đi qua quy trình điều chỉnh, không bị âm thầm chuyển hoặc xóa. Cần thử cả trường hợp kết quả xác minh vẫn chưa đủ để di chuyển một yêu cầu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao biển số là đầu vào tìm kiếm tốt nhưng không nên là khóa bất biến của xe?
2. Phân biệt giá trị chuẩn hóa và giá trị đã xác minh bằng một ví dụ.
3. Số khung khác một ký tự có được tự động sửa theo hợp đồng đang có không?
4. Thời điểm nhận tài liệu khác thời điểm quan hệ có hiệu lực như thế nào?
5. Khi thay máy đã được ghi nhận hợp lệ, có cần xóa số máy cũ khỏi lịch sử không?
6. Vì sao cùng xe chưa đủ để xác định yêu cầu trùng?
7. Một khoản cam kết chuyển sang đã chi phải tác động hạn mức thế nào?
8. Kết quả định danh đúng có xác nhận người được nhận tiền và mọi điều kiện chi trả không?

<details>
<summary>Đáp án tự kiểm tra 1–8</summary>

1. Biển số dễ thu thập nhưng có quan hệ theo thời gian; cùng số có thể gắn với xe khác ở giai đoạn khác. Cần đối chiếu xe và mốc sự kiện.
2. Bỏ dấu ngăn cách trong biển theo quy tắc để tìm ứng viên là chuẩn hóa. Kết luận biển ấy gắn với XE-A tại ngày sự kiện dựa trên chứng cứ được chấp thuận là xác minh.
3. Không. Chỉ được tạo cảnh báo/ứng viên và đối chiếu nguồn; sửa một ký tự có thể làm sai vật thể hoặc che mâu thuẫn thật.
4. Ngày nhận cho biết lúc doanh nghiệp biết thông tin; mốc hiệu lực cho biết giai đoạn thông tin được xác minh là đúng. Không dùng ngày nhập để tự tạo hay lùi hiệu lực bảo hiểm.
5. Không xóa. Giữ quan hệ máy cũ, máy mới, khoảng thời gian và căn cứ để xét các sự kiện trước/sau thay đổi.
6. Một xe có thể có nhiều sự kiện độc lập, còn một sự kiện có nhiều lần bổ sung. Cần đối chiếu sự kiện, chi phí, chứng từ và phạm vi yêu cầu.
7. Giảm cam kết chưa chi đúng phần chuyển và tăng đã chi tương ứng; tổng mức đã sử dụng không tăng lần hai chỉ vì đổi trạng thái thanh toán.
8. Không. Vai trò, quyền nhận tiền, hiệu lực hợp đồng, phạm vi, điều kiện và giới hạn phải được kiểm tra riêng theo căn cứ áp dụng.

</details>

## Checklist nghiệm thu đặc tả

- [ ] Mục tiêu là nhận dạng đối tượng bảo hiểm, không thay thủ tục đăng ký hoặc kiểm định.
- [ ] Biển số, số khung, số máy và mã xe nội bộ có vai trò riêng.
- [ ] Có loại mã và nguồn, không áp quy tắc 17 ký tự vô điều kiện.
- [ ] Giá trị gốc, chuẩn hóa và xác minh được phân biệt.
- [ ] Không mất số 0 đầu hoặc tự thay ký tự gần giống.
- [ ] Dữ liệu thiếu, che bớt, mờ và không áp dụng có trạng thái khác nhau.
- [ ] Nguồn sao chép không bị tính là nguồn độc lập.
- [ ] Quan hệ biển có thời gian và chứng cứ.
- [ ] Lịch sử máy được giữ khi có thay đổi.
- [ ] Mốc hiệu lực, nhận thông tin và phê duyệt không bị gộp.
- [ ] Ngày chuyển quan hệ thiếu độ chính xác có đường xử lý rõ.
- [ ] Chủ xe, bên mua, người được bảo hiểm và người lái không bị đồng nhất.
- [ ] Người thụ hưởng nếu có và người nhận tiền có căn cứ riêng.
- [ ] Mâu thuẫn trọng yếu chặn tự động gán xe/hợp đồng.
- [ ] Có đầu mối, thẩm quyền và cách theo dõi hồ sơ cần xác minh.
- [ ] Sự kiện quá khứ không bị gán bằng biển hiện tại.
- [ ] Phiên bản hợp đồng và quy tắc kỳ tại sự kiện được khóa.
- [ ] Cùng xe không bị mặc định là cùng sự kiện.
- [ ] Bổ sung chi phí được xét lũy kế, khấu trừ đúng đơn vị áp dụng.
- [ ] Kiểm tra trùng không chỉ dựa trên tên file hoặc biển hiển thị.
- [ ] Đã chi và cam kết chưa chi không trùng nhau.
- [ ] Phân bổ đồng thời không vượt giới hạn dùng chung.
- [ ] Sửa gộp nhầm có đối soát phụ thuộc, tiền và lịch sử quyết định.
- [ ] Kết quả tra cứu được giới hạn theo quyền truy cập và mục đích sử dụng.

## Tổng kết

Định danh xe trong bảo hiểm là một quyết định có chứng cứ và thời gian, không phải việc chọn một chuỗi làm khóa tìm kiếm. Biển số hỗ trợ tìm ứng viên; số khung và số máy hỗ trợ đối chiếu; mã xe nội bộ giữ liên kết doanh nghiệp sau xác minh. Mỗi thành phần đều phải được đặt trong quan hệ lịch sử phù hợp.

Đặc tả tốt giữ được khác biệt giữa đúng xe, đúng hợp đồng, đúng quyền lợi và đúng số tiền. Nhờ vậy, đổi biển không cắt mất lịch sử của một xe, tái sử dụng biển không gộp nhầm hai xe, thay máy không bị xử lý máy móc và hồ sơ bổ sung không mở sai kỳ hoặc tiêu nhầm hạn mức.

## Tài liệu tham khảo

1. [Công báo Chính phủ — Thông tư 79/2024/TT-BCA](https://congbao.chinhphu.vn/van-ban/thong-tu-so-79-2024-tt-bca-43337/53043.htm). Tra bản gốc Điều 3 khoản 3 về biển số định danh, Điều 19 về hồ sơ liên quan thay tổng thành; phải đối chiếu văn bản sửa đổi khi xây quy trình hiện hành.
2. [Phòng CSGT Công an TP.HCM — Khuyến cáo rà soát dữ liệu xe, 24/10/2026](https://csgt-congan.hochiminhcity.gov.vn/wps/portal/Home/trang-chu/noi-dung-chi-tiet/tin-tuc-hoat-dong/doi4-tuyentuyencapdoidangkyxe2026). Tra các trường hợp sai lệch số khung, số máy và đường liên hệ xác minh, không tự chỉnh dấu nhận dạng.
3. [Bảo Việt — Quy tắc bảo hiểm vật chất ô tô theo Quyết định 969/QĐ-BHBV năm 2026](https://baovietonline.com.vn/uploads/attachment/quy-tac-bao-hiem-vat-chat-o-to-comprehensive-vehicle-insurance-en.pdf). Tra Điều 1 về bộ tài liệu hợp đồng, Điều 7 về hồ sơ theo từng trường hợp. Chỉ là ví dụ sản phẩm, không phải quy tắc chung thị trường.
4. [Bảo Minh — Cổng tra cứu thông tin chứng nhận bảo hiểm xe](https://cnbh.baominh.vn/tnds). Xem cách tách trường thông tin xe, bên mua và thông tin đối chiếu khi tra cứu; giao diện công khai không phải đặc tả thuật toán đối sánh nội bộ.

5. [Bộ Công an — Thông tư 37/2026/TT-BCA, Chương I](https://xdcs.cdnchinhphu.vn/446259493575335936/2026/4/29/37-bca-17774475322131775956925.pdf#page=1). Tra sửa đổi liên quan dữ liệu đăng ký và chuyển quyền điện tử; đối chiếu cùng các sửa đổi khác, không thay bằng bản gốc Thông tư 79.
6. [Bộ Công an — Thông tư 62/2026/TT-BCA, Điều 7 và Điều 9](https://bocongan.gov.vn/media/bca-media/library-20260605151532-9df9cbdd-ea88-469d-a39a-a3aa772a0d17-thong-tu-62-2026.pdf#page=9). Tra lựa chọn kết quả đăng ký, dữ liệu thu hồi điện tử và điều khoản chuyển tiếp khi xác định nguồn chứng cứ.

Các nguồn được đối chiếu ngày 17/12/2026. Tất cả công thức, trạng thái và số tiền của ca học tập là giả lập; trước triển khai phải thay bằng quy định, điều khoản và phân quyền được doanh nghiệp phê duyệt.
