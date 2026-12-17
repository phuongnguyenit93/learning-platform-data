# Thẩm định tổng trách nhiệm trên nhiều hợp đồng của cùng đối tượng

> Một hồ sơ có thể phù hợp khi đứng riêng nhưng vượt phạm vi thẩm quyền khi đặt cạnh các hợp đồng và yêu cầu khác của cùng đối tượng. Tổng dùng cho thẩm định phải giải thích được từng khoản được cộng, bị loại, bị thay thế hoặc còn chờ xác minh; đó không phải lời hứa về tổng số tiền sẽ chi trả khi có sự kiện bảo hiểm.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định đúng người hoặc tài sản cần cộng gộp, không nhầm bên mua với người được bảo hiểm và người thụ hưởng.
- Tách tổng mức thẩm định, nghĩa vụ gộp của doanh nghiệp, phần giữ lại sau tái bảo hiểm và hạn mức quyền lợi dùng khi giải quyết yêu cầu.
- Đặc tả tập hợp hợp đồng, sản phẩm bổ trợ, thay đổi và hồ sơ đang xử lý theo một thời điểm, một phạm vi và một bộ quy tắc xác định.
- Xử lý bản sửa, yêu cầu trùng, tăng giảm số tiền, khôi phục và chuyển trạng thái mà không đếm hai lần hoặc giải phóng quá sớm.
- Lập bảng đối chiếu tổng trước, phần thay đổi và tổng sau đề nghị; đưa ra tuyến xử lý có thể kiểm chứng.
- Thiết kế cổng chốt chống dùng ảnh chụp lỗi thời khi nhiều hồ sơ của cùng đối tượng được xử lý đồng thời.
- Nối kết quả thẩm định với phát hành và giải quyết quyền lợi mà không biến ngưỡng nội bộ thành điều khoản hợp đồng.

## 1. Phạm vi: tổng trách nhiệm phục vụ quyết định nào?

Trong bài này, **tổng trách nhiệm để thẩm định** là cách doanh nghiệp quy định việc tổng hợp các khoản bảo vệ hoặc phơi nhiễm liên quan tới một đối tượng trước một quyết định nhận bảo hiểm, tăng quyền lợi hoặc khôi phục. Không mặc định tồn tại một công thức duy nhất áp dụng cho mọi sản phẩm.

BA cần hỏi ngay: con số này để kiểm tra bằng chứng y khoa, sự phù hợp tài chính, thẩm quyền phê duyệt, năng lực nhận bảo hiểm hay điều kiện thu xếp tái bảo hiểm? Một người có thể đồng thời có nhiều tổng hợp lệ vì mỗi tổng phục vụ một quyết định khác nhau.

Ví dụ, bảng tổng hợp cho quyền lợi tử vong có thể khác bảng kiểm tra bệnh hiểm nghèo. Giới hạn cho một người được bảo hiểm khác giới hạn cho cả nhóm lao động. Tổng phơi nhiễm của một kho khác tổng tập trung rủi ro của nhiều kho nằm trong cùng vùng ngập.

**Toàn bộ tên người, mã, số tiền, ngày tháng, ngưỡng, quy tắc cộng gộp và thẩm quyền trong các tình huống dưới đây đều là giả lập để học phân tích nghiệp vụ.** Không dùng chúng để tư vấn mức bảo vệ, ra quyết định thẩm định thực tế hoặc khẳng định quy tắc của một doanh nghiệp.

### 1.1 Ba lớp phải được phân biệt

| Lớp | Câu hỏi cần trả lời | Đầu ra phù hợp |
|---|---|---|
| Bằng chứng đầu vào | Những hợp đồng và đề nghị nào đã biết, xác minh đến đâu? | Danh sách nguồn, phiên bản, thời điểm và điểm còn thiếu |
| Phép tổng hợp | Theo bộ quy tắc nào, khoản nào được tính vào nhóm nào? | Tổng theo nhóm, kịch bản, phạm vi, cùng bảng giải thích |
| Quyết định | Ai có quyền xử lý kết quả đó và còn điều kiện gì? | Chuyển chuyên viên, yêu cầu bổ sung hoặc kết luận đúng thẩm quyền |

Có danh sách đầy đủ chưa có nghĩa đã chọn đúng phép tính. Có tổng đúng chưa có nghĩa hồ sơ đã được chấp thuận. Có chấp thuận thẩm định cũng chưa tự chứng minh đã đủ điều kiện phát hành hoặc bảo hiểm đã có hiệu lực.

### 1.2 Căn cứ thực tế và phần thiết kế của bài

Hồ sơ yêu cầu bảo hiểm mẫu của Prudential, phiên bản V.07/2025, mục F trang PDF 11 phân tách sản phẩm và số tiền theo từng người được bảo hiểm; mục H trang PDF 12 lưu ý riêng việc hủy hợp đồng đang hiệu lực để mua hợp đồng mới. Đây là căn cứ thực tế để nhận diện **đúng người, đúng quyền lợi và quan hệ thay thế**, không phải công thức cộng gộp hoặc quyền tự giảm tổng. Bài giới thiệu thẩm định của doanh nghiệp nêu việc xem xét mức bảo hiểm trong bối cảnh tài chính. Bộ nguồn đã biết nhiều doanh nghiệp, bảng tính và cổng chốt dưới đây là thiết kế giả lập, không phải nội dung được suy ra từ biểu mẫu hoặc một sổ tay nội bộ. [Biểu mẫu V.07/2025, mục F–H](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/bieu-mau/hsycbhnt-mau-15.pdf#page=11), [giới thiệu thẩm định](https://www.prudential.com.vn/vi/blog-nhip-song-khoe/quy-trinh-tham-dinh-bao-hiem-nhan-tho-dien-ra-nhu-the-nao/).

## 2. Đúng đối tượng trước khi tìm hợp đồng

### 2.1 Một bên mua có thể mua cho nhiều người

Giả sử chị Lan là bên mua của ba hợp đồng:

- Hợp đồng A bảo hiểm cho chị Lan.
- Hợp đồng B bảo hiểm cho chồng là anh Tuấn.
- Hợp đồng C bảo hiểm cho con là bé Mai.

Nếu mục đích là tổng mức tử vong của anh Tuấn, chỉ việc cùng bên mua Lan không làm A và C trở thành trách nhiệm đối với Tuấn. Ngược lại, hợp đồng do công ty nơi Tuấn làm việc mua cho Tuấn có thể liên quan nếu quy tắc tổng hợp của doanh nghiệp đưa quyền lợi nhóm đó vào phạm vi.

Người thụ hưởng là người có quyền nhận tiền theo điều kiện tương ứng, không phải mặc nhiên là người được dùng làm khóa tổng mức thẩm định. Hai hợp đồng có hai người thụ hưởng khác nhau vẫn có thể bảo vệ cùng một người.

### 2.2 Với tài sản, một địa chỉ chưa đủ chứng minh là cùng đối tượng

Đối tượng có thể là một tòa nhà, hàng tồn kho, dây chuyền hoặc phần quyền lợi tài sản của một bên. Cần phân biệt:

- Cùng địa chỉ nhưng bảo hiểm hai khối tài sản khác nhau.
- Cùng máy móc xuất hiện trong danh sách tài sản của hợp đồng chính và phụ lục.
- Cùng tài sản nhưng quyền lợi của chủ sở hữu và bên thuê không hoàn toàn giống nhau.
- Cùng đối tượng nhưng khác hiểm họa, thời hạn, tầng trách nhiệm hoặc phần tham gia đồng bảo hiểm.

Một bản đồ vị trí phục vụ khảo sát không thay thế sổ nhận diện tài sản và phạm vi quyền lợi. Không cộng nguyên giá trị của một địa điểm cho từng giấy chứng nhận nếu các giấy chỉ là cách trình bày cùng một quyền lợi đã được cấp.

### 2.3 Kết quả đối sánh phải có trạng thái

| Kết quả | Cách sử dụng trong tổng hợp |
|---|---|
| Đã xác nhận cùng đối tượng | Được xem xét đưa vào tập nguồn theo quy tắc |
| Chỉ là ứng viên cùng tên hoặc cùng địa chỉ | Chưa được tự gộp; cần phân giải |
| Đã xác nhận khác đối tượng | Loại khỏi tổng của đối tượng đang xét, giữ lý do |
| Định danh cũ và mới đã nối hợp lệ | Dùng một đối tượng thống nhất, không nhân đôi hợp đồng |
| Nguồn mâu thuẫn | Hiển thị phạm vi chưa chắc chắn và chặn kết luận nào cần dữ liệu đó |

BA phải chỉ rõ ai có quyền xác nhận liên kết. Người xử lý không được tùy tiện gộp người thân chỉ để làm tổng vượt ngưỡng, cũng không được tách một người thành hai hồ sơ để giữ tổng dưới ngưỡng.

## 3. Không trộn bốn loại con số

| Loại con số | Ý nghĩa trong phân tích | Điều không được suy ra |
|---|---|---|
| Tổng mức xét thẩm định | Đại lượng được quy định để kiểm tra hồ sơ hoặc thẩm quyền | Không mặc nhiên là số tiền chi trả |
| Trách nhiệm gộp của doanh nghiệp | Phần nghĩa vụ doanh nghiệp đã nhận hoặc đang xem xét, trước tác động nhượng tái | Không tự giảm chỉ vì có hợp đồng tái bảo hiểm |
| Phần giữ lại | Phần doanh nghiệp dự kiến tự chịu theo cấu trúc tái bảo hiểm áp dụng | Không đồng nghĩa quyền lợi của khách hàng bị giảm |
| Số tiền còn có thể chi trả | Kết quả áp dụng hợp đồng tại sự kiện cùng lịch sử sử dụng hạn mức | Không lấy từ ngưỡng thẩm định hoặc tổng số tiền bảo hiểm đơn thuần |

### 3.1 Tách nội bộ và toàn bộ thông tin đã khai

Một cách trình bày hữu ích là hai bảng liên quan nhưng không thay thế nhau:

1. **Bảng trách nhiệm tại doanh nghiệp đang thẩm định:** có thể dùng cho thẩm quyền nhận và năng lực nội bộ.
2. **Bảng bảo vệ đã biết tại nhiều doanh nghiệp:** có thể dùng cho xem xét nhu cầu và sự phù hợp tài chính nếu bộ quy tắc yêu cầu.

Khoản bảo hiểm ở doanh nghiệp khác không phải nghĩa vụ do doanh nghiệp đang xét phải trả. Ngược lại, việc không phải nghĩa vụ của mình không đồng nghĩa luôn được bỏ qua khi kiểm tra tổng mức đã khai.

Không giả định có một cơ sở dữ liệu toàn thị trường đầy đủ. Kết quả phải ghi rõ phạm vi nguồn được phép tiếp cận, ngày khai, tài liệu đối chiếu và độ đầy đủ. “Không tìm thấy trong hệ thống nội bộ” không có nghĩa là “không có bảo hiểm ở nơi khác”.

### 3.2 Tái bảo hiểm là một cổng riêng

Ví dụ độc lập: doanh nghiệp dự kiến nhận quyền lợi 4 tỷ, phần nhượng tái đã được xác nhận theo cấu trúc giả lập là 2,5 tỷ. Có thể trình bày gộp 4 tỷ và giữ lại 1,5 tỷ theo đúng cấu trúc này. Không được thay số tiền bảo vệ 4 tỷ trong giao diện khách hàng bằng 1,5 tỷ.

Nếu thu xếp tái bảo hiểm chưa được xác nhận, ghi trạng thái chờ; không giả định phần nhượng tái đã có hiệu lực chỉ vì đã gửi yêu cầu. Kết luận về tổng mức và kết luận về tái bảo hiểm phải chỉ rõ quan hệ phụ thuộc trước khi phát hành.

## 4. Định nghĩa hợp đồng quy tắc của phép tổng hợp

Trước khi đặc tả công thức, BA cần một **bộ quy tắc tổng hợp có phiên bản**, được chủ sở hữu nghiệp vụ phê duyệt. Tối thiểu gồm:

| Thành phần | Câu hỏi phải được quyết định |
|---|---|
| Mục đích | Xét bằng chứng, tài chính, thẩm quyền hay năng lực? |
| Đối tượng | Một người, một tài sản, một nhóm hay một cụm rủi ro? |
| Phạm vi doanh nghiệp | Chỉ nội bộ, một tập công ty hay các khoản đã khai ngoài doanh nghiệp? |
| Nhóm quyền lợi | Tử vong, tai nạn, bệnh hiểm nghèo, chi phí y tế hay nhóm riêng? |
| Kịch bản | Quyền lợi nào có thể cùng phát sinh theo kịch bản đang xét? |
| Trạng thái được tính | Đang hiệu lực, đang chờ, đã giữ, tạm ngừng, chờ khôi phục… xử lý thế nào? |
| Thời điểm | Ngày dự kiến nhận bảo hiểm và thời điểm nguồn được biết? |
| Thay đổi | Tính phần tăng, thay toàn bộ hay tách kịch bản trước/sau? |
| Nguồn ngoài | Mức xác minh nào đủ cho mục đích nào? |
| Tiền tệ | Đồng tiền, tỷ giá, ngày tỷ giá và cách làm tròn? |
| Ngưỡng | So sánh lớn hơn hay lớn hơn hoặc bằng; biên bằng ngưỡng thuộc tuyến nào? |
| Quyền quyết định | Ai được xét tổng nào, với điều kiện và thời hạn ủy quyền nào? |
| Độ mới | Khi nào ảnh chụp hết giá trị, sự kiện nào buộc tính lại? |

Không chỉ lưu `totalAmount=8`. Phải biết đó là 8 tỷ đồng, theo nhóm nào, cho đối tượng nào, ở mốc nào, đã tính yêu cầu đang xét hay chưa.

### 4.1 Công thức khái niệm

Với một nhóm và kịch bản cụ thể:

**Tổng sau đề nghị = Tổng cơ sở thuộc phạm vi + các phần tăng độc lập được tính + phần đề nghị hiện tại − các phần giảm đã đủ điều kiện ghi nhận.**

Mỗi thành phần phải đi qua quy tắc chọn nguồn và loại trùng. Công thức này chỉ mô tả cách đối chiếu; cách tính giá trị đóng góp của từng quyền lợi phải do bộ quy tắc sản phẩm xác định.

Nếu một bản đề nghị mới thay thế bản cũ của cùng ý định, dùng giá trị bản đang có hiệu lực xử lý thay cho bản cũ, không cộng cả hai. Nếu tăng số tiền từ 3 lên 3,5 tỷ mà 3 tỷ cũ đã nằm trong cơ sở, phần tăng của cùng quyền lợi là 0,5 tỷ theo quy tắc giả lập, không phải 3,5 tỷ.

### 4.2 Có nhiều quyền lợi không có nghĩa được cộng mọi số lớn nhất

Quyền lợi tử vong do tai nạn có thể là khoản trả thêm, khoản thay thế hoặc quyền lợi được xác định bằng công thức riêng tùy hợp đồng. Quyền lợi bệnh hiểm nghèo có thể độc lập hoặc làm giảm quyền lợi khác. Không suy ra từ tên bán hàng.

Cần bảng ánh xạ nhóm và kịch bản đã duyệt. Mỗi dòng đóng góp nên cho thấy:

- Giá trị gốc và loại đại lượng: số tiền bảo hiểm, mức trả thêm, giới hạn mỗi lần hay giới hạn năm.
- Quy tắc kết hợp: cộng thêm, lấy lớn hơn, chia sẻ trần hoặc xem xét riêng.
- Điều khoản hoặc cấu hình làm căn cứ.
- Nhóm/kịch bản được đưa vào và nhóm/kịch bản bị loại.

Không cộng 500 triệu mỗi lần nằm viện với 2 triệu mỗi ngày và 1 tỷ tử vong thành một con số tiền bảo vệ có ý nghĩa chung.

## 5. Trạng thái, thời gian và phiên bản làm thay đổi tập nguồn

### 5.1 Cần cả thời gian nghiệp vụ lẫn thời gian hệ thống biết

Một phụ lục giảm quyền lợi được nhập ngày 20/03 nhưng hiệu lực từ 01/04 không làm giảm mức tại ngày 25/03. Một bản xác nhận được nhận muộn cũng không được dùng để giả vờ rằng quyết định trước đó đã biết thông tin ấy.

Kết quả nên ghi:

- `evaluatedAt`: lúc thực hiện tính và các nguồn đã biết lúc đó.
- `assessmentDate`: ngày nghiệp vụ mà tổng đang mô tả.
- `sourceEffectiveFrom/To`: khoảng hiệu lực của từng khoản đóng góp.
- `sourceRevision`: phiên bản nguồn đã đọc.
- `ruleVersion`, `snapshotId`: bộ quy tắc và ảnh chụp kết quả.

Dùng khoảng thời gian có biên được quy định rõ. Nếu dữ liệu chỉ có ngày, phải quy định ý nghĩa trong múi giờ nghiệp vụ; không tự thêm độ chính xác phút, giây không có trong nguồn.

### 5.2 Ma trận trạng thái mẫu, không phải quy định chung

| Tình trạng nguồn | Hành vi cần đặc tả |
|---|---|
| Quyền lợi đang hiệu lực ở ngày xét | Tính đóng góp theo nhóm/kịch bản áp dụng |
| Hồ sơ mới đang xử lý | Tính hoặc trình bày theo chính sách đối với đề nghị chưa phát hành |
| Chấp thuận nhưng chưa phát hành | Không bỏ khỏi tổng chỉ vì chưa có số hợp đồng |
| Đã phát hành từ một hồ sơ được tính | Chuyển liên kết hồ sơ sang hợp đồng; không cộng cả hai |
| Có yêu cầu giảm hoặc hủy, chưa được xác nhận | Không mặc định giải phóng số tiền |
| Giảm đã được chấp thuận nhưng hiệu lực tương lai | Áp dụng từ đúng mốc; trước đó vẫn giữ mức tương ứng |
| Tạm mất hiệu lực hoặc chờ khôi phục | Theo quy tắc riêng; không suy ra bằng không hoặc đếm gấp đôi |
| Hồ sơ bị rút/từ chối đã hoàn tất hợp lệ | Xem điều kiện loại và giải phóng bản ghi theo quy tắc |
| Nguồn ngoài chưa xác minh | Hiển thị riêng và xử lý mức bất định, không tự đổi thành 0 |

### 5.3 Không nhầm thay thế với ý định độc lập

Đổi từ A/v1 sang A/v2 của cùng hồ sơ có thể thay thế phiên bản xử lý. Nộp thêm B cho cùng người có thể là một nhu cầu độc lập. Việc cùng người, cùng số tiền và cùng ngày không đủ chứng minh B là bản gửi trùng.

Cần phân biệt ít nhất bốn khóa:

1. Đối tượng được bảo hiểm.
2. Ý định hoặc yêu cầu nghiệp vụ.
3. Phiên bản của yêu cầu.
4. Lần gửi hoặc lần thử lại.

Một lần thử lại với cùng khóa gửi và cùng nội dung chỉ được tạo một tác động. Cùng khóa nhưng nội dung khác phải trở thành xung đột cần xử lý, không lặng lẽ nhận phiên bản bất kỳ.

## 6. Dữ liệu tối thiểu để giải thích từng khoản

| Nhóm dữ liệu | Ví dụ cần lưu |
|---|---|
| Nhận diện | Mã đối tượng chuẩn, vai trò, căn cứ xác nhận liên kết |
| Nguồn | Doanh nghiệp, hợp đồng/hồ sơ, quyền lợi, giấy chứng nhận, tài liệu |
| Quan hệ | Hồ sơ phát sinh hợp đồng nào, bản nào thay bản nào, tăng cho quyền lợi nào |
| Tiền | Số gốc, tiền tệ, đơn vị, tỷ giá có nguồn, số quy đổi và làm tròn |
| Thời gian | Ngày hiệu lực, ngày kết thúc, thời điểm nhận, thời điểm tính |
| Trạng thái | Trạng thái nguồn, trạng thái xác minh, trạng thái tham gia tổng |
| Đóng góp | Nhóm/kịch bản, giá trị được tính, quy tắc tính và lý do |
| Kiểm soát | Revision đối tượng/tập nguồn, phiên bản quy tắc, bản giữ nếu có |
| Quyết định | Ngưỡng, kết quả so sánh, quyền xử lý, điều kiện, người quyết định |
| Bằng chứng | Mã ảnh chụp, mã tài liệu, dữ liệu nguồn và phạm vi còn thiếu |

Không cần để mọi vai trò xem mọi hợp đồng. Chuyên viên có thể cần chi tiết phục vụ thẩm định; tư vấn viên chỉ cần biết có yêu cầu bổ sung hoặc phải chuyển tuyến. Màn hình bị che dữ liệu không được trình bày tổng không đầy đủ như tổng đã được xác nhận đầy đủ.

### 6.1 Ngoại tệ và sai đơn vị

Ví dụ độc lập, giả lập: quyền lợi 50.000 USD, tỷ giá quy đổi cho mục đích thẩm định được phê duyệt là 25.000 VND/USD. Giá trị quy đổi là 1.250.000.000 VND, tức 1,25 tỷ. Không được đọc 50.000 là triệu đồng hoặc dùng tỷ giá thanh toán quyền lợi của một ngày khác.

Ghi rõ tỷ giá này phục vụ phép tổng hợp nội bộ; không tự biến nó thành tỷ giá chi trả cam kết trong hợp đồng. Nếu nguồn tỷ giá không sẵn có hoặc quá hạn theo quy tắc, chặn kết luận phụ thuộc vào phép quy đổi thay vì âm thầm dùng giá trị cũ.

## 7. Luồng tổng hợp và cổng chốt

```mermaid
flowchart TD
    A["Nhận yêu cầu và phiên bản"] --> B["Xác nhận đúng đối tượng"]
    B --> C["Khóa mục đích, nhóm và mốc xét"]
    C --> D["Thu thập tập nguồn được phép"]
    D --> E["Phân giải trùng và quan hệ thay thế"]
    E --> F["Chọn đóng góp theo hiệu lực"]
    F --> G["Tính trước, thay đổi và sau đề nghị"]
    G --> H["So ngưỡng và quyền quyết định"]
    H --> I{"Đủ căn cứ để chốt?"}
    I -- "Chưa" --> J["Bổ sung hoặc chuyển chuyên viên"]
    I -- "Đủ" --> K["Kiểm tra lại revision và điều kiện"]
    K --> L{"Tập nguồn còn đúng?"}
    L -- "Không" --> D
    L -- "Có" --> M["Ghi kết quả, giữ nếu cần và bàn giao"]
```

Bước cuối phải có điều kiện thành công rõ ràng. Nếu kết quả tính đã lưu nhưng thao tác giữ phần đề nghị thất bại, không được báo hoàn tất một quyết định vốn phụ thuộc vào việc giữ đó. Nếu bên nhận chưa xác nhận tiếp nhận, phân biệt đã gửi với đã bàn giao trách nhiệm.

### 7.1 Khi nào cần tính lại?

- Có hồ sơ độc lập mới của cùng đối tượng hoặc thay đổi trạng thái nguồn có ảnh hưởng.
- Bản sửa thay số tiền, nhóm quyền lợi, ngày hiệu lực hoặc đối tượng.
- Xác minh được một nguồn ngoài trước đó chưa rõ.
- Thay đổi liên kết người hoặc tài sản sau khi phân giải định danh.
- Hủy, giảm, khôi phục hoặc chuyển hồ sơ sang hợp đồng đã có hiệu lực nghiệp vụ.
- Bộ quy tắc hoặc thẩm quyền áp dụng thay đổi theo cơ chế quản trị.
- Ảnh chụp vượt tuổi dữ liệu cho phép hoặc chốt phát hành yêu cầu kiểm tra mới.

Không phải mỗi lần tải lại màn hình đều là một quyết định mới. Lịch sử tính và lịch sử quyết định phải được phân biệt để tránh nhân bản bản giữ hoặc thông báo.

## 8. Ví dụ hoàn chỉnh: ba hợp đồng, hai đề nghị và một khoản tăng

### 8.1 Bối cảnh và bộ quy tắc giả lập

Ngày xét là **25/03/2027**. Hệ thống đang xử lý `APP-A/v2` cho người được bảo hiểm Tuấn, mã đã xác nhận `N093`. Bên mua là chị Lan; người thụ hưởng theo đề nghị là bà Hòa. Cùng người được bảo hiểm mới là căn cứ nối bảng, không phải cùng bên mua hoặc người thụ hưởng.

Bộ quy tắc giả lập `AGG-093/R1` quy định:

- Đơn vị tiền trong case là **tỷ VND**; không có ngoại tệ.
- Nhóm `D` xét quyền lợi tử vong cơ bản. Nhóm `DA` xét kịch bản tử vong do tai nạn với khoản trả thêm được nêu rõ trong dữ kiện.
- Tổng nội bộ tính các quyền lợi hiệu lực tại ngày xét và các đề nghị độc lập đang xử lý có hiệu lực dự kiến cùng ngày. Đề nghị hiện tại được tính đúng một lần.
- Khoản tăng cho quyền lợi đã nằm trong cơ sở chỉ góp phần tăng. Phiên bản mới của cùng đề nghị thay phiên bản cũ.
- Yêu cầu hủy chưa hiệu lực chưa được dùng để giảm tổng tại ngày xét.
- Chuyên viên tuyến U1 chỉ được tiếp tục nhánh thuộc thẩm quyền tổng nội bộ khi `D ≤ 8` và `DA ≤ 9`; vượt một trong hai phải chuyển U2. Đạt hai ngưỡng này vẫn chưa là chấp thuận bảo hiểm.
- Tổng D đã biết ở nhiều doanh nghiệp lớn hơn 10 phải mở thêm nhiệm vụ xem xét tài chính. Đây là ngưỡng học tập, không phải giới hạn pháp lý.
- Cổng chốt phải kiểm tra revision tập nguồn theo `N093`, không chỉ revision của APP-A.

### 8.2 Tập nguồn ở ảnh chụp S1

Các tài liệu và kết quả xác minh sau là dữ kiện giả lập đã có trong case; không phải bằng chứng ngoài đời:

| Mã nguồn tại S1 | Dữ kiện ở ngày 25/03 | D nội bộ | DA nội bộ | Giải thích |
|---|---|---:|---:|---|
| P1/DEATH/v1 | Tuấn, đang hiệu lực, D = 3 | 3,0 | 3,0 | Quyền lợi tử vong cơ sở |
| P2/DEATH/v1 | Tuấn, đang hiệu lực, D = 1,2 | 1,2 | 1,2 | Cùng đối tượng, hợp đồng độc lập |
| P2/AD/v1 | Tuấn, trả thêm khi tử vong tai nạn = 0,8 | 0 | 0,8 | Chỉ thêm trong DA theo điều khoản giả lập |
| P3/DEATH/v1 | Tuấn, D = 0,6; hủy hiệu lực từ 01/04 đã xác nhận | 0,6 | 0,6 | Ngày xét chưa tới mốc hủy |
| APP-B/v1 | Tuấn, đề nghị độc lập 0,7, đang xử lý | 0,7 | 0,7 | Không phải lần gửi lại của A |
| INC-P1/v1 | Đề nghị tăng P1 từ 3 lên 3,5, đang xử lý | 0,5 | 0,5 | 3 tỷ cơ sở đã tính, chỉ cộng phần tăng |
| APP-A/v1 | Đề nghị cũ 2,4, đã được A/v2 thay thế | 0 | 0 | Không còn là phiên bản đang xét |
| APP-A/v2 | Đề nghị hiện tại 2,0, đã xác nhận nội dung | 2,0 | 2,0 | Tính một lần sau các khoản cơ sở |
| P4/DEATH/v1 | Lan là NĐBH, Lan cũng là BMBH, D = 1 | 0 | 0 | Khác đối tượng, không phải Tuấn |
| EXT-X/v1 | Tuấn, D = 1,5 tại doanh nghiệp khác, đã đối chiếu | 0 | 0 | Tách bảng tổng đã biết nhiều doanh nghiệp |

Tại S1, `N093` có revision tập nguồn `r17`; ảnh chụp đã đối chiếu nguồn nội bộ và bản khai/tài liệu ngoài trong phạm vi liệt kê. Không khẳng định đã biết mọi hợp đồng của Tuấn trên thị trường.

### 8.3 Tính và đọc đúng kết quả S1

Trước APP-A, tổng D nội bộ theo phạm vi case là:

**3 + 1,2 + 0,6 + 0,7 + 0,5 = 6,0.**

Sau APP-A/v2:

- D nội bộ: `6,0 + 2,0 = 8,0`.
- DA nội bộ: `8,0 + 0,8 = 8,8`.
- D đã biết nhiều doanh nghiệp: `8,0 + 1,5 = 9,5`.

Kết quả S1 nằm trong hai ngưỡng tổng nội bộ của U1 và chưa kích hoạt ngưỡng tài chính 10. Chỉ có thể kết luận **vượt qua bước so ngưỡng tổng mức tại S1**, không kết luận hồ sơ đã được chấp thuận, đã có tái bảo hiểm hay đã có hiệu lực.

Không trừ P3 sớm để ra D = 7,4. Không cộng A/v1 và A/v2 để ra D = 10,4. Không cộng toàn bộ 3,5 của INC-P1 lên P1 để ra D = 11. Các lỗi đó có thể dẫn đến chuyển tuyến sai theo hai hướng đối nghịch.

### 8.4 Biến cố trước cổng chốt

Trước khi U1 chốt kết quả cho A, hệ thống tiếp nhận `APP-C/v1` của Tuấn, D = 0,8, là ý định độc lập, dự kiến cùng ngày. C đã được tiếp nhận vào tập phải xét theo R1; revision tăng thành `r18`. Không có thay đổi khác.

Cổng chốt A dùng S1/r17 phải bị chặn. Tính lại thành `S2/r18`:

| Đại lượng | S1 | Phát sinh C | S2 |
|---|---:|---:|---:|
| D nội bộ sau A | 8,0 | +0,8 | 8,8 |
| DA nội bộ sau A | 8,8 | +0,8 | 9,6 |
| D đã biết nhiều doanh nghiệp | 9,5 | +0,8 | 10,3 |

Tại S2, cả hai ngưỡng tổng nội bộ đều bị vượt, đồng thời mở nhiệm vụ xem xét tài chính. Kết quả đã xác định là **chuyển U2 và xem xét tài chính**, không phải từ chối bảo hiểm. Không tự hủy A hoặc C và không làm giảm quyền lợi P1, P2, P3 đã có.

Nếu khách hàng mới đề nghị giảm A từ 2 xuống 1,5 mà chưa xác nhận bản A/v3, S2 vẫn dùng A/v2. Ngay cả khi có v3 hợp lệ và các dữ kiện khác giữ nguyên, D sẽ là 8,3, vẫn vượt 8. Đây là biến thể tính lại, không phải kết quả đã xảy ra trong dòng chính.

### 8.5 Ba quyết định thiết kế và đánh đổi

1. **Giữ bảng đóng góp từng quyền lợi, không chỉ lưu tổng.** Tốn thêm thông tin trình bày nhưng người kiểm tra có thể phát hiện cộng cả mức tăng hoặc cộng nhầm người. Giao diện được phân quyền có thể ẩn chi tiết nhạy cảm mà vẫn giữ dấu vết cho người có quyền.
2. **Chốt theo revision tập nguồn của đối tượng.** Kiểm tra riêng A/v2 không phát hiện C. Revision tổng hợp hoặc một cơ chế tương đương phải bao phủ những thay đổi thực sự ảnh hưởng phép tính, không buộc mọi hợp đồng toàn doanh nghiệp dùng chung một khóa.
3. **Tách kết quả tính, phân tuyến và quyết định nhận bảo hiểm.** Tránh biến màu xanh của S1 thành sự chấp thuận. Khi S2 vượt ngưỡng, hồ sơ được chuyển đúng người thay vì bị hệ thống tự từ chối.

### 8.6 Bản bàn giao đã điền của dòng chính

Trong case giả lập, tác nhân `OPS-093` đã hoàn tất ghi kết quả chuyển sau khi đối chiếu lại A/v2, tập N093/r18, R1, ngày xét và quyền chuyển nhiệm vụ đang áp dụng; không có nguồn mới làm thay đổi S2 tại cổng ghi. U2 đã tiếp nhận nhiệm vụ tổng mức bằng biên nhận `RCV-U2-093/01`; nhóm tài chính đã nhận nhiệm vụ bằng `RCV-FIN-093/01`. Đây là dữ kiện hoàn tất bàn giao của dòng chính, chưa có quyết định chuyên môn cuối cùng.

| Thành phần `HANDOFF-093/02` | Giá trị/kết quả đã xác định |
|---|---|
| Đối tượng và vai trò | N093/Tuấn là NĐBH; Lan là BMBH; Hòa là người thụ hưởng theo A/v2 |
| Yêu cầu đang xét | APP-A/v2, 2 tỷ, dự kiến 25/03/2027 |
| Bộ quy tắc và mốc | AGG-093/R1; assessmentDate 25/03/2027 |
| Ảnh chụp dùng chốt | S2, tập nguồn N093/r18; S1/r17 giữ làm lịch sử, không còn dùng chốt |
| Cổng ghi đã qua trong case | A/v2, N093/r18, R1, ngày xét và quyền chuyển vẫn khớp; kết quả chuyển đã lưu, chưa có kết luận nhận bảo hiểm |
| Đối chiếu đóng góp | P1 3; P2 1,2; P3 0,6; B 0,7; tăng P1 0,5; A 2; C 0,8 |
| Tổng D và DA nội bộ | D 8,8; DA 9,6 do thêm AD của P2 0,8 |
| Bảo hiểm ngoài đã biết | EXT-X/v1 1,5; tổng D nhiều doanh nghiệp 10,3, chỉ trong tập nguồn case |
| Lý do chuyển | D > 8, DA > 9; tổng D nhiều doanh nghiệp > 10 |
| Nhiệm vụ tổng mức | Chuyển U2, đã tiếp nhận bằng RCV-U2-093/01 |
| Nhiệm vụ tài chính | Đã tiếp nhận bằng RCV-FIN-093/01, chưa có kết luận |
| Điều kiện còn mở | Kết luận chuyên môn, các điều kiện phát hành khác, kiểm tra lại nguồn nếu có thay đổi |
| Tác động không được tạo | Không giảm hợp đồng đã có; không tự cấp A; không tự bỏ C; không hứa mức chi trả |

Điểm hoàn tất ở đây là **bàn giao đúng dữ kiện và đúng trách nhiệm**, không phải hoàn tất thẩm định nhận bảo hiểm. Nếu biên nhận không tồn tại, phải ghi đang chờ tiếp nhận thay vì tự điền các mã trên; case đã cung cấp chúng như dữ kiện giả lập.

### 8.7 Nhánh ngoại lệ cần có trước khi triển khai

- **EXT-X chưa xác minh được số tiền:** giữ tổng nội bộ đã biết; tách khoản ngoài chưa rõ, yêu cầu làm rõ và không công bố 10,3 là tổng đã xác minh đầy đủ.
- **C được rút hợp lệ sau S2:** chỉ tính lại từ sự kiện rút đã được chấp thuận và ghi nhận theo R1; không xóa C khỏi lịch sử S2.
- **B trở thành hợp đồng:** thay liên kết đóng góp B/hồ sơ bằng B/hợp đồng, kiểm tra không tồn tại hai khoản 0,7 cho cùng quyền lợi.
- **Gửi sang U2 thất bại:** kết quả cần chuyển vẫn đúng nhưng trạng thái bàn giao chưa hoàn tất; thử lại không tạo hai nhiệm vụ độc lập hoặc tự trở về nhánh U1.
- **Lỗi ghi hoặc mất phản hồi tại cổng chốt:** nếu chưa xác minh được kết quả đã ghi và bản giữ phụ thuộc đã hoàn tất, báo đang đối soát, không báo bàn giao thành công; tìm lại bằng khóa nghiệp vụ và nội dung trước khi thử lại. Nếu tập nguồn đổi trong lúc đó, tính lại trên revision mới, không âm thầm gắn S2 vào dữ liệu mới.
- **Quyền của U1/U2 bị thay đổi trước quyết định:** kiểm tra thẩm quyền hiện hành ở cổng quyết định; không dùng tên người từng được giao làm bằng chứng quyền vẫn còn.

## 9. Quy tắc và tiêu chí nghiệm thu mẫu

| Mã | Given — dữ kiện | When — hành động | Then — kết quả cần có |
|---|---|---|---|
| AC01 | P4 có NĐBH Lan, A có NĐBH Tuấn | Tổng hợp cho N093 | Không cộng P4 chỉ vì cùng BMBH |
| AC02 | A/v2 đã thay A/v1 hợp lệ | Tính tổng sau A | Chỉ A/v2 góp 2, không cộng 2,4 của v1 |
| AC03 | P1 3 đã nằm trong cơ sở, đề nghị tăng lên 3,5 | Áp dụng R1 | Đóng góp tăng là 0,5, có liên kết P1 |
| AC04 | P3 hủy từ 01/04, ngày xét 25/03 | Tính tổng ngày xét | Vẫn tính 0,6 tại ngày 25/03 |
| AC05 | D nội bộ S1 = 8, DA = 8,8 | So ngưỡng có dấu ≤ | Đạt bước so ngưỡng, chưa tự chấp thuận |
| AC06 | C độc lập 0,8 đã làm r17 thành r18 | Chốt bằng S1/r17 | Chặn chốt, yêu cầu ảnh chụp mới |
| AC07 | S2 có D 8,8; DA 9,6; D nhiều doanh nghiệp 10,3 | Phân tuyến | Chuyển U2 và mở xem xét tài chính, không tự từ chối |
| AC08 | Một lần gửi lại giữ nguyên khóa và nội dung | Nhận lại yêu cầu | Một tác động, trả đúng trạng thái đã có |
| AC09 | B đã chuyển thành hợp đồng cùng quyền lợi 0,7 | Nạp tập nguồn mới | Không cộng đồng thời B/hồ sơ và B/hợp đồng |
| AC10 | Kết quả tính lưu được, bên nhận chưa xác nhận | Xem bàn giao | Phân biệt đã tính/đã gửi/chưa nhận; không báo hoàn tất trách nhiệm |
| AC11 | Đã tính S2/r18 nhưng nguồn hoặc quyền xử lý đổi trước cổng ghi, hoặc phản hồi ghi chưa xác minh được | Chốt hay thử lại | Chặn kết quả lỗi thời; đối soát một tác động đã có trước khi thử lại, không tự tạo bản giữ/nhiệm vụ hay biên nhận thứ hai |

Các tiêu chí này là ví dụ sản phẩm giả lập. Khi áp dụng dự án, mỗi hàng phải gắn bộ quy tắc được duyệt, dữ liệu kiểm thử và trạng thái đầu/cuối đủ rõ.

## 10. Nối với phát hành và giải quyết quyền lợi

### 10.1 Phát hành dùng kết quả phù hợp, không chỉ một cờ đã duyệt

Đầu vào phát hành nên tham chiếu đề nghị đã chốt, ảnh chụp tổng mức, quyền phê duyệt, điều kiện còn mở và thời hạn sử dụng. Nếu đã thay số tiền hoặc đối tượng sau phê duyệt, không sao chép cờ sang cấu hình mới.

Khi hồ sơ được cấp thành hợp đồng, cần cơ chế chuyển tiếp một đóng góp nghiệp vụ liên tục. Nếu tạm thời cả hồ sơ và hợp đồng đều hiện trong nguồn, quan hệ xuất xứ phải ngăn đếm hai lần. Nếu bản ghi hợp đồng chưa xuất hiện do đồng bộ chậm, không được giải phóng đề nghị trước rồi tạo khoảng trống khiến hồ sơ khác được duyệt trên tổng thấp giả tạo.

### 10.2 Không dùng ngưỡng thẩm định để cắt quyền lợi

Giả sử U1 có ngưỡng 8 tỷ. Điều đó không tạo một điều khoản rằng tổng mọi hợp đồng chỉ được trả 8 tỷ. Khi có yêu cầu quyền lợi, phải xác định phạm vi từng hợp đồng, phiên bản có hiệu lực tại ngày sự kiện và các điều kiện thực sự áp dụng.

Với tài sản, Điều 49 Luật Kinh doanh bảo hiểm trong bản hợp nhất 31/VBHN-VPQH quy định trường hợp bảo hiểm trùng với những điều kiện cụ thể về phạm vi, đối tượng, thời hạn, sự kiện và tổng số tiền vượt giá thị trường tại thời điểm giao kết. Không áp dụng nhãn này cho mọi trường hợp một người có nhiều hợp đồng nhân thọ. [Nguồn luật, Điều 49](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=25).

### 10.3 Ví dụ độc lập về nhiều hồ sơ cùng dùng một hạn mức

Sản phẩm sức khỏe giả lập `HL-093` có hai giấy chứng nhận G1, G2 của cùng một hợp đồng; điều khoản phiên bản V1 quy định cùng dùng **hạn mức năm 120 triệu cho một NĐBH**, không phải 120 triệu cho mỗi giấy. Không có khấu trừ, đồng chi trả hoặc giới hạn phụ trong ví dụ này. Phiên bản V2 nâng thành 150 triệu từ 01/07/2027, không hồi tố.

Sự kiện của các yêu cầu đều trong tháng 6/2027, cùng kỳ hạn mức. Tại lúc xét:

- Đã chi trả hợp lệ trong kỳ: 70 triệu.
- Một khoản giữ hợp lệ cho yêu cầu khác: 20 triệu.
- Hồ sơ X theo G1 có chi phí đủ điều kiện 25 triệu, chưa có bản giữ của chính X.
- Tài liệu bổ sung X2 thuộc X, không phải yêu cầu mới.
- Hồ sơ Y theo G2 có chi phí đủ điều kiện 15 triệu, độc lập với X.

Số còn để phân bổ ban đầu là `120 − 70 − 20 = 30 triệu`. Nếu thứ tự xử lý được quy định là X trước Y, có thể giữ 25 cho X; còn 5 để phân bổ cho Y theo quy tắc giả lập. X2 không được tạo một lần giữ 25 nữa. Hai hồ sơ cùng đến không được cùng đọc 30 rồi giữ tổng 40.

Khi chi trả từ bản giữ, giảm khoản giữ tương ứng và tăng đã trả theo đúng số đã chốt, không đồng thời trừ cả hai lần. Nếu hủy bản giữ hoặc phát sinh điều chỉnh, phải có sự kiện hợp lệ và dấu vết riêng. V2 hiệu lực tháng 7 không được dùng để nới hạn mức cho các sự kiện tháng 6 trong dữ kiện này.

Ví dụ trên tách biệt hoàn toàn với tổng mức tử vong của Tuấn. Không lấy 8 tỷ, ngưỡng U1, hay khoản đề nghị A để đưa vào sổ hạn mức sức khỏe 120 triệu.

## 11. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa |
|---|---|---|
| Nhóm theo BMBH thay vì NĐBH/đối tượng | Cộng tiền của cả gia đình hoặc bỏ hợp đồng do người khác mua | Chốt khóa đối tượng và vai trò, kiểm chứng liên kết |
| Cộng mọi quyền lợi có đơn vị tiền | Tổng không còn cùng ý nghĩa | Phân nhóm, đơn vị và kịch bản trước phép tính |
| Cộng quyền lợi chính cùng số tổng đã bao gồm bổ trợ | Đếm hai lần | Xác định hạt dữ liệu và thành phần của số tổng |
| Cộng nguyên số mới khi tăng quyền lợi | Phóng đại tổng | Dùng phần tăng hoặc phép thay thế đã định nghĩa |
| Cộng cả hồ sơ và hợp đồng sinh từ hồ sơ đó | Vượt ngưỡng giả | Giữ quan hệ xuất xứ và một đóng góp liên tục |
| Bỏ toàn bộ đề nghị chưa phát hành | Tổng thấp giả khi nhiều hồ sơ cùng chờ | Định nghĩa trạng thái được tính, bản giữ và cổng chốt |
| Giảm tổng ngay khi khách hàng gửi yêu cầu hủy | Giải phóng trước thời điểm và trước xác nhận | Dùng trạng thái, hiệu lực và căn cứ đã chấp thuận |
| Coi nguồn ngoài chưa biết là không có | Công bố tổng đầy đủ sai | Tách chưa rõ khỏi bằng không, nêu phạm vi nguồn |
| Dùng phần giữ lại sau tái bảo hiểm thay quyền lợi gộp | Nhầm nghĩa vụ và thẩm quyền | Giữ riêng các đại lượng và mục đích |
| Tái sử dụng kết quả cũ khi tập nguồn đổi | Hai quyết định cùng vượt tổng | Kiểm tra revision/điều kiện tại chốt |
| Xóa bản cũ sau khi có bản sửa | Mất khả năng giải thích quyết định đã ra | Bảo toàn ảnh chụp và quan hệ thay thế |
| Biến ngưỡng nội bộ thành trần chi trả | Xử lý quyền lợi trái căn cứ hợp đồng | Tra phiên bản hợp đồng tại sự kiện và sổ hạn mức đúng |
| Dùng năm nhận chứng từ làm năm quyền lợi | Trừ sai kỳ, sai trần | Xác định kỳ theo điều khoản áp dụng và ngày sự kiện liên quan |
| Thử lại tạo thêm bản giữ/nhiệm vụ | Tổng hoặc phần còn lại sai | Một lần tác động cho cùng yêu cầu và nội dung, xử lý xung đột rõ |

## 12. Bài thực hành

Các bài sau **độc lập**, không cộng dữ kiện giữa các bài và không cần lấy số tiền từ case Tuấn. Chỉ dùng quy tắc giả lập được nêu trong từng bài.

### Bài 1 — Chọn đúng người và tổng trước/sau

Người xét là N1. Hợp đồng H1 do M mua cho N1, D = 2 tỷ đang hiệu lực. H2 cũng do M mua nhưng bảo hiểm N2, D = 1 tỷ. N1 có đề nghị độc lập B 0,4 tỷ đang xử lý. Đề nghị A/v2 của N1 là 0,9 tỷ, đã thay A/v1 1,1 tỷ. Quy tắc tính D gồm nội bộ đang hiệu lực và các đề nghị độc lập đang xử lý, mỗi ý định một phiên bản; không có khoản nào khác.

**Đầu ra:** liệt kê khoản tính/loại và lý do; tính D trước A và sau A/v2. Giải thích vì sao kết quả chưa chứng minh chấp thuận bảo hiểm.

### Bài 2 — Mức tăng, giảm tương lai và đồng tiền

Ngày xét 20/05/2027. Đối tượng O có quyền lợi H1 1,5 tỷ VND; đang đề nghị tăng H1 lên 1,9 tỷ. H2 có 40.000 USD, còn hiệu lực ngày xét, hủy được xác nhận từ 01/06. Tỷ giá giả lập được duyệt cho phép tính là 25.000 VND/USD. Hồ sơ mới A có 0,6 tỷ VND. Quy tắc nhóm D tính toàn bộ hai quyền lợi và các đề nghị đang xử lý; phần tăng chỉ góp chênh lệch; chưa có khoản nào trùng.

**Đầu ra:** tính đóng góp H2 quy VND, tổng trước A gồm khoản tăng, tổng sau A; nêu ba thông tin phiên bản/thời gian/tỷ giá phải đi cùng kết quả. Không đổi tỷ giá thành điều khoản chi trả.

### Bài 3 — Chuyển hồ sơ thành hợp đồng và gửi lại

Tập của P gồm hợp đồng H0 2 tỷ và hồ sơ A/v1 0,5 tỷ. Quy tắc tổng xét D tính cả hợp đồng và hồ sơ đang xử lý; ngưỡng tuyến L là D ≤ 3 tỷ. A được phát hành thành H1 0,5 tỷ; do đồng bộ, dữ liệu thô có cả A và H1, quan hệ `issuedFrom=A/v1` đã xác nhận. Một thông điệp phát hành cùng khóa/cùng nội dung tới hai lần. Không có nguồn khác.

**Đầu ra:** tổng đúng sau phát hành; hai lỗi có thể xảy ra khi cộng thô hoặc giải phóng sớm; hai GWT chứng minh chuyển tiếp không đếm đôi và thử lại không sinh thêm tác động. Chỉ kết luận bước so ngưỡng, không khẳng định mọi điều kiện khác đã đạt.

### Bài 4 — Phạm vi ngoài doanh nghiệp và dữ liệu chưa rõ

Doanh nghiệp D đang xét quyền lợi tử vong mới cho người N. Theo quy tắc giả lập, tổng nội bộ 4,5 tỷ sau đề nghị dùng cho thẩm quyền L với ngưỡng ≤ 5 tỷ. N đã khai một hợp đồng tử vong 2 tỷ tại X, đã xác minh, và một hợp đồng tại Y nhưng chưa rõ số tiền/trạng thái. Mục tiêu xem xét tài chính đòi hỏi làm rõ toàn bộ các khoản N đã khai; nếu tổng đã biết sau làm rõ > 7 tỷ thì chuyển chuyên viên F. Không có quyền truy cập tự động hệ thống X/Y.

**Đầu ra:** viết kết luận nào được phép nêu ngay, số tổng đã biết tối thiểu nào có thể trình bày, điểm nào chưa được chốt và yêu cầu bổ sung cụ thể. Không giả định Y = 0, không gọi tổng 6,5 tỷ là đầy đủ, không gửi liên hệ ra ngoài thay người có thẩm quyền.

### Bài 5 — Thiết kế chốt tổng và tách sổ hạn mức

Hai nhánh trong bài này độc lập:

**Nhánh A, tổng thẩm định:** người N có tổng nội bộ cơ sở 6 tỷ. Hai đề nghị độc lập A 1,2 tỷ và B 1,1 tỷ đang xử lý và thuộc tập phải xét. Quy tắc R1 tính tất cả đề nghị đó; tuyến U chỉ có quyền khi tổng sau đề nghị ≤ 8 tỷ, nếu vượt chuyển V, không tự từ chối. Ảnh chụp cũ SA được lập trước khi B vào tập; tập hiện tại r9 đã có cả A và B. Người U chưa chốt; quyền chuyển V còn áp dụng, chưa có biên nhận bàn giao. **Biến thể độc lập A1:** sau khi tính lại trên r9 nhưng trước khi ghi kết quả, B có bản sửa hợp lệ từ 1,1 lên 1,5 tỷ, thay bản cũ, làm tập nguồn thành r10; không thay dữ kiện nào khác. **Biến thể độc lập A2:** tập vẫn r9 nhưng phản hồi lưu kết quả chuyển bị mất, chưa biết thao tác đã ghi hay chưa. Các biến thể không phải diễn biến đã xảy ra trong dòng chính và không cộng vào nhánh sức khỏe.

**Nhánh B, sổ quyền lợi sức khỏe:** một hợp đồng, một NĐBH, hai giấy chứng nhận cùng dùng trần năm 100 triệu trong phiên bản V1. V2 tăng trần lên 130 từ 01/07, không hồi tố. Hai sự kiện của X và Y đều tháng 6 cùng năm. Đã trả 50, giữ hợp lệ cho Z 10; X đủ điều kiện 30, Y đủ điều kiện 20, chưa giữ cho X/Y. Xb là hồ sơ bổ sung của X. Không có khấu trừ hay giới hạn phụ. Quy tắc giả lập xử lý X trước Y.

**Đầu ra:** thiết kế bảng quyết định tối thiểu bốn dòng cho nhánh A, gồm cổng revision, tuyến xử lý, trạng thái bàn giao; điền bản bàn giao theo đúng những bằng chứng hiện có, không tạo biên nhận. Với A1, tính lại tổng và nêu cách xử lý kết quả r9; với A2, nêu cách đối soát/thử lại; viết hai GWT tương ứng. Với nhánh B, lập sổ trước/sau phân bổ cho X và Y; thêm ba GWT chống giữ trùng do Xb, giữ vượt do đồng thời và dùng sai V2. Không cộng 6 tỷ của nhánh A vào trần sức khỏe.

## 13. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Bài 1 — Khóa đối tượng và phiên bản</summary>

Tính H1 2 tỷ và B 0,4 tỷ vào cơ sở trước A: 2,4 tỷ. H2 bảo hiểm N2 nên không vào tổng của N1 dù cùng bên mua M. A/v1 đã bị thay nên không tính thêm 1,1 tỷ. Sau A/v2 là 2,4 + 0,9 = **3,3 tỷ**. Đây chỉ là kết quả phép tổng hợp theo đề, chưa có dữ kiện về y khoa, tài chính, thẩm quyền, điều kiện hay quyết định nhận bảo hiểm.

</details>

<details>
<summary>Bài 2 — Tăng phần chênh lệch và dùng đúng ngày</summary>

H2 = 40.000 × 25.000 = 1.000.000.000 VND = **1 tỷ**. H2 còn tính ở ngày 20/05 vì mốc hủy 01/06 chưa tới. Phần tăng H1 là 1,9 − 1,5 = **0,4 tỷ**.

Tổng trước A gồm khoản tăng là 1,5 + 0,4 + 1 = **2,9 tỷ**; tổng sau A là **3,5 tỷ**. Không cộng 1,5 và 1,9 cùng lúc.

Thông tin đi cùng tối thiểu gồm ngày xét 20/05 và hiệu lực hủy 01/06; các revision của H1/H2/yêu cầu tăng và quy tắc; tỷ giá 25.000 kèm nguồn/phiên bản/ngày áp dụng và đơn vị USD/VND. Phải giữ số gốc để truy nguyên. Tỷ giá của phép tính này không tự quyết định tỷ giá chi trả hợp đồng.

</details>

<details>
<summary>Bài 3 — Một đóng góp liên tục qua hai loại bản ghi</summary>

Tổng sau phát hành là H0 2 + đóng góp A/H1 0,5 = **2,5 tỷ**, đạt bước so ngưỡng ≤ 3. A và H1 là hai trạng thái nguồn của cùng đóng góp, không phải hai nhu cầu độc lập.

Cộng thô H0 + A + H1 sẽ ra 3 tỷ và làm sai tổng, dù ví dụ này chưa vượt ngưỡng. Nếu xóa đóng góp A trước khi H1 được đưa vào, sẽ tạo giai đoạn tổng thấp giả là 2 tỷ; hồ sơ khác có thể được chốt sai trong khoảng ấy.

- Given A/v1 liên kết hợp lệ với H1 cùng quyền lợi 0,5; When chốt chuyển tiếp sau phát hành; Then tổng vẫn là 2,5, giải thích được nguồn liên tục, không có lúc được coi là đã giải phóng 0,5 để nhận thêm nhu cầu khác.
- Given thông điệp phát hành cùng khóa và nội dung đã được xử lý; When nhận lại; Then trả trạng thái đã ghi, không tạo H1 thứ hai, khoản đóng góp thứ hai hoặc tác động giải phóng lần nữa.

Không có dữ kiện để khẳng định hồ sơ khác đạt mọi điều kiện phát hành.

</details>

<details>
<summary>Bài 4 — Biết bao nhiêu phải nói đúng bấy nhiêu</summary>

Có thể nêu tổng nội bộ sau đề nghị **4,5 tỷ**, đạt bước ngưỡng thẩm quyền L ≤ 5 theo quy tắc. Tổng tử vong đã biết trong hai nguồn nội bộ và X là **6,5 tỷ**; Y chưa rõ nên tổng hoàn chỉnh phục vụ tài chính **chưa xác định**. Không suy ra “chưa vượt 7” cho toàn bộ tập.

Cần yêu cầu làm rõ doanh nghiệp/số hợp đồng tại Y, người được bảo hiểm, quyền lợi, số tiền, tiền tệ, tình trạng và mốc hiệu lực; xác nhận khai báo và tài liệu theo quy trình được phép. Nếu có mâu thuẫn thì ghi điểm mâu thuẫn, không sửa nội dung khách hàng âm thầm. Kết luận tài chính chờ bổ sung; sau xác minh mới áp ngưỡng > 7 và tuyến F. Không tự truy cập hay liên hệ doanh nghiệp khác khi chưa có cơ sở và thẩm quyền.

</details>

<details>
<summary>Bài 5 — Hai phạm vi, hai sổ, hai loại quyết định</summary>

**Nhánh A:** tổng đầy đủ theo r9 là 6 + 1,2 + 1,1 = **8,3 tỷ**. SA lập trước B không còn đủ cho cổng chốt. Vì 8,3 > 8, tuyến U phải chuyển V, không tự hủy hay từ chối A/B.

| Điều kiện | Quyết định về phép tính/tuyến | Trạng thái được báo |
|---|---|---|
| Chưa có ảnh chụp bao phủ r9 | Tính lại, không dùng SA chốt | Chờ tính trên tập đúng |
| Ảnh chụp mới bao phủ r9 và tổng 8,3 | Chuyển V | Cần chuyển, chưa có kết luận nhận |
| Có bản sửa nguồn sau ảnh chụp mới, trước chốt | Chặn kết quả cũ và tính lại | Chờ đánh giá lại, không im lặng giữ màu đạt |
| Kết quả chuyển đã lưu nhưng chưa có biên nhận | Giữ lịch sử, gửi/đối soát theo quy trình | Chưa xác nhận bàn giao trách nhiệm |
| A1: B/v2 hợp lệ thay 1,1 bằng 1,5, tập thành r10 | Tính 6 + 1,2 + 1,5 = 8,7, vẫn chuyển V | Chặn chốt từ r9; chưa tự có biên nhận mới |
| A2: mất phản hồi lưu, tập vẫn r9 | Đối soát khóa/nội dung và trạng thái đã ghi trước khi thử lại | Đang xác minh kết quả ghi, không tự kết luận thành công hoặc tạo thêm tác động |

Bản bàn giao từ dữ kiện hiện có chỉ được ghi: N; R1; tập r9; cơ sở 6; A 1,2; B 1,1; tổng yêu cầu tính lại 8,3; SA không được dùng chốt; tuyến V; trạng thái **chưa có biên nhận**. Không tự ghi mã ảnh chụp mới hoặc tên người đã nhận khi đề chưa cung cấp bằng chứng đã thực hiện.

- Given A1 có B/v2 thay bản cũ và tập r10; When U định chốt từ kết quả r9/8,3; Then chặn kết quả cũ, tính lại 8,7 theo r10 và vẫn chuyển V, không cộng cả hai bản B.
- Given A2 mất phản hồi lưu của cùng yêu cầu/nội dung; When thực hiện lại; Then đối soát kết quả đã ghi trước, chỉ hoàn tất tác động còn thiếu và không tạo bản giữ, nhiệm vụ hoặc biên nhận thứ hai.

**Nhánh B:** phải dùng V1 với trần **100 triệu** cho sự kiện tháng 6. Sổ ban đầu: đã trả 50, giữ Z 10, còn phân bổ 40. Giữ X 30 thì tổng giữ 40, còn 10. Giữ Y theo số còn lại 10 thì tổng giữ 50, còn 0; 10 triệu yêu cầu còn lại của Y không được tự giữ vượt trần. Xb không phát sinh khoản giữ độc lập.

| Mốc | Đã trả | Giữ Z | Giữ X | Giữ Y | Còn để phân bổ |
|---|---:|---:|---:|---:|---:|
| Ban đầu | 50 | 10 | 0 | 0 | 40 |
| Sau phân bổ X | 50 | 10 | 30 | 0 | 10 |
| Sau phân bổ Y | 50 | 10 | 30 | 10 | 0 |

- Given X có bản giữ 30 và Xb thuộc cùng X; When nhận Xb hoặc thử lại X; Then không tạo bản giữ độc lập thêm 30, chỉ đánh giá tác động bổ sung theo quy trình.
- Given cùng trần còn 40 và X/Y đồng thời xin giữ tổng 50; When chốt phân bổ theo thứ tự quy định; Then tổng giữ mới không vượt 40, Y chỉ được giữ 10 sau X, không lấy hai kết quả đọc cũ làm hai quyền phân bổ.
- Given sự kiện tháng 6, V2 chỉ hiệu lực từ 01/07 và không hồi tố; When nhận chứng từ vào tháng 7; Then vẫn dùng V1/100 cho các sự kiện này, không lấy ngày nhận làm ngày chọn V2.

Hai nhánh không liên thông hạn mức. Số 8,3 tỷ không phải trần quyền lợi sức khỏe và không được trừ vào sổ triệu đồng.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao cùng bên mua không đủ làm căn cứ cộng mọi hợp đồng?
2. Hai tổng đều ghi 5 tỷ nhưng khác nhóm quyền lợi có thay thế nhau không?
3. Vì sao tăng một quyền lợi từ 2 lên 2,6 không luôn góp thêm 2,6?
4. Một yêu cầu hủy đã nhận nhưng hiệu lực tháng sau ảnh hưởng tổng hôm nay thế nào?
5. Vì sao cần revision tập nguồn thay vì chỉ kiểm tra phiên bản hồ sơ hiện tại?
6. Nguồn ngoài chưa rõ có thể được ghi bằng 0 để hoàn tất thẩm định không?
7. Phần giữ lại sau tái bảo hiểm có làm giảm số tiền khách hàng được bảo vệ không?
8. Có thể dùng ngưỡng thẩm quyền nhận bảo hiểm làm trần trả tiền cho nhiều hợp đồng không?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Bên mua có thể mua cho nhiều người/tài sản; phải dùng đúng đối tượng được xét và liên kết đã xác nhận.
2. Không. Cần cùng mục đích, đơn vị, nhóm/kịch bản, thời điểm, trạng thái và phạm vi mới so hoặc thay thế được.
3. Nếu 2 đã nằm trong cơ sở và quy tắc tính phần tăng, chỉ góp 0,6; phải có liên kết cùng quyền lợi và phiên bản hợp lệ.
4. Không tự giảm hôm nay; dùng hiệu lực, xác nhận và quy tắc ở ngày xét, lưu lịch sử thay đổi.
5. Hồ sơ khác có thể thay tổng mà hồ sơ hiện tại không đổi. Kết quả cũ phải bị chặn nếu điều kiện nguồn không còn đúng.
6. Không. Tách chưa rõ với không có, ghi phạm vi đã biết và chặn kết luận cần phần chưa rõ.
7. Không thể suy ra như vậy. Phải tách nghĩa vụ gộp, thu xếp nhượng tái và phần giữ lại theo đúng cấu trúc áp dụng.
8. Không. Khi giải quyết quyền lợi, dùng từng hợp đồng/phiên bản tại sự kiện và các giới hạn thực sự áp dụng, không dùng ngưỡng phê duyệt nội bộ.

</details>

## 15. Checklist nghiệm thu đặc tả tổng trách nhiệm

- [ ] Nêu rõ mục đích của từng tổng, không dùng một nhãn “tổng trách nhiệm” cho mọi quyết định.
- [ ] Khóa đúng đối tượng, vai trò và căn cứ phân giải định danh.
- [ ] Tách dữ liệu nội bộ, nguồn ngoài đã xác minh và nguồn chưa rõ.
- [ ] Xác định đơn vị tiền, tỷ giá và cách làm tròn theo đúng mục đích.
- [ ] Có ánh xạ nhóm quyền lợi và kịch bản trả thêm/thay thế/chia sẻ trần.
- [ ] Chỉ rõ từng trạng thái được tính, được giữ hoặc được loại.
- [ ] Phân biệt ngày xét, ngày hiệu lực và thời điểm nguồn được biết.
- [ ] Không cộng cả phiên bản cũ và phiên bản thay thế của cùng đề nghị.
- [ ] Không cộng nguyên số mới của khoản tăng khi mức cũ đã trong cơ sở.
- [ ] Chuyển hồ sơ thành hợp đồng không tạo đếm đôi hoặc khoảng trống giả.
- [ ] Giảm/hủy/khôi phục có điều kiện và thời điểm áp dụng cụ thể.
- [ ] Tổng trước, phần thay đổi và tổng sau đều truy nguyên được từng dòng.
- [ ] Ngưỡng có dấu so sánh và quyền xử lý được định nghĩa ở biên bằng ngưỡng.
- [ ] Cổng chốt kiểm tra lại tập nguồn, quy tắc và thẩm quyền phù hợp.
- [ ] Thử lại, gửi trùng và xử lý đồng thời chỉ tạo tác động đúng một lần.
- [ ] Phân biệt hoàn tất tính, lưu quyết định, gửi và tiếp nhận bàn giao.
- [ ] Không biến tổng thẩm định hoặc phần giữ lại thành trần quyền lợi hợp đồng.
- [ ] Mọi sổ hạn mức chi trả dùng đúng phiên bản tại sự kiện, đúng kỳ và chống giữ/chi trùng.

## 16. Tài liệu tham khảo và giới hạn sử dụng

1. **Văn phòng Quốc hội, Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026 — Luật Kinh doanh bảo hiểm.** Xem Điều 49, trang in 25, trong phần hợp đồng bảo hiểm tài sản/thiệt hại để nhận diện đúng phạm vi bảo hiểm trùng; không áp dụng máy móc cho mọi loại quyền lợi. [Bản PDF chính thức trên Cổng Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=25).
2. **Prudential Việt Nam, “Thẩm định bảo hiểm (Underwriting) là gì? 6 điều bạn nên biết”, 12/11/2025.** Tham khảo mục thẩm định tài chính để hiểu bối cảnh xem xét số tiền bảo hiểm; đây là bài giới thiệu, không phải bộ ngưỡng hoặc thẩm quyền của tình huống trong bài. [Bài gốc](https://www.prudential.com.vn/vi/blog-nhip-song-khoe/quy-trinh-tham-dinh-bao-hiem-nhan-tho-dien-ra-nhu-the-nao/).
3. **Prudential Việt Nam, Hồ sơ yêu cầu bảo hiểm nhân thọ mẫu, phiên bản V.07/2025, áp dụng từ 01/07/2025.** Tra mục F trang PDF 11 để đối chiếu số tiền/sản phẩm theo NĐBH và mục H trang PDF 12 về thay thế hợp đồng đang hiệu lực. Không coi biểu mẫu là bộ quy tắc cộng gộp, công cụ tra cứu toàn thị trường hoặc bằng chứng một hợp đồng đã hủy. [Biểu mẫu chính thức V.07/2025](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/bieu-mau/hsycbhnt-mau-15.pdf#page=11).

Các nguồn được đối chiếu ngày 17/12/2026. Các công thức, ngưỡng, tập trạng thái, quyền phê duyệt và cổng kiểm soát của bài là mô hình học tập; khi làm dự án phải kiểm tra văn bản, sản phẩm và bộ quy tắc được phê duyệt áp dụng cho chính trường hợp đó.
