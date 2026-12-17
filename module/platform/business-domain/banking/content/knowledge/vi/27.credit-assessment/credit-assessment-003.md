# Thông tin lịch sử tín dụng và cách xử lý dữ liệu chưa khớp

Thông tin lịch sử tín dụng giúp ngân hàng đánh giá khách hàng đã và đang thực hiện nghĩa vụ vay, trả nợ, sử dụng thẻ, thấu chi, bảo lãnh hoặc các cam kết tín dụng như thế nào. Dữ liệu thường đến từ hồ sơ nội bộ, hệ thống khoản vay/thẻ, tài khoản thanh toán, nguồn thông tin tín dụng bên ngoài (ví dụ CIC hoặc tổ chức thông tin tín dụng phù hợp), hồ sơ khách hàng cung cấp và xác minh từ tổ chức cho vay khác.

Một báo cáo tín dụng có thể chưa phản ánh giao dịch mới nhất, dùng mã khách hàng khác, ghi nhận khoản vay theo ngày chốt dữ liệu khác hoặc thể hiện dư nợ khác với số khách hàng đang nhìn thấy trên ứng dụng. Chênh lệch không tự động chứng minh khách hàng gian lận hoặc khoản nợ đã được tất toán. Ngân hàng phải xác định đúng chủ thể, đúng khoản cấp tín dụng, đúng mốc thời gian, đúng trạng thái và đúng nguồn dữ liệu trước khi dùng thông tin đó để tính nghĩa vụ trả nợ, hạn mức hoặc quyền phê duyệt.

Trong nghiệp vụ thẩm định, cần phân biệt **dữ liệu lịch sử tín dụng**, **nghĩa vụ tín dụng hiện tại**, **khoản nợ quá hạn**, **hạn mức chưa sử dụng**, **nghĩa vụ bảo lãnh/đồng trả nợ** và **kết quả xác minh sai lệch**. Báo cáo tín dụng là đầu vào của quyết định cấp tín dụng; bản thân việc truy vấn hoặc cập nhật báo cáo không làm phát sinh dư nợ, không ghi Nợ tài khoản và không thay đổi hạn mức đã giải ngân. Các tác động tài chính chỉ phát sinh khi ngân hàng ra quyết định, ký kết và thực hiện giao dịch tín dụng tương ứng.

## 1. Lịch sử tín dụng được dùng để đánh giá điều gì?

Ngân hàng xem xét lịch sử tín dụng để hiểu mức độ tuân thủ nghĩa vụ trong quá khứ, quy mô nợ hiện tại, mức độ sử dụng hạn mức, tần suất vay mới, tình trạng quá hạn và các nghĩa vụ có thể ảnh hưởng đến khả năng trả nợ. Một khoản nợ đã đóng vẫn có thể là dữ liệu lịch sử có ích; khoản vay đang hoạt động cần được tính vào tổng nghĩa vụ hiện tại; khoản bảo lãnh chưa phát sinh thanh toán vẫn có thể tạo phơi nhiễm tiềm ẩn theo chính sách.

| Nhóm thông tin | Dữ liệu thường gặp | Câu hỏi nghiệp vụ |
|---|---|---|
| Nhận diện khách hàng | Mã định danh, họ tên, ngày sinh, giấy tờ cũ/mới, thông tin doanh nghiệp | Báo cáo có đúng người vay/đúng pháp nhân đang thẩm định không? |
| Khoản vay đang hoạt động | Tổ chức cho vay, loại sản phẩm, ngày mở, kỳ hạn, dư nợ, lịch trả | Khách hàng đang có nghĩa vụ trả nợ nào và phải trả bao nhiêu mỗi kỳ? |
| Hạn mức tín dụng | Hạn mức thẻ, thấu chi, hạn mức quay vòng, phần đã sử dụng/chưa sử dụng | Phần hạn mức nào được tính vào phơi nhiễm hoặc nghĩa vụ theo chính sách? |
| Lịch sử thanh toán | Ngày đến hạn, ngày trả thực tế, số ngày quá hạn, số tiền chậm trả | Khách hàng có trả đúng hạn và có dấu hiệu quá hạn lặp lại không? |
| Nợ quá hạn/nợ xấu | Dư nợ quá hạn, nhóm phân loại, thời gian quá hạn, ngày cập nhật | Tình trạng được ghi nhận tại mốc nào và còn hiệu lực không? |
| Cơ cấu/gia hạn nợ | Cơ cấu kỳ hạn, điều chỉnh lịch, miễn/giảm lãi, thời điểm hiệu lực | Khoản nợ đã được điều chỉnh theo quyết định hợp lệ chưa? |
| Xóa nợ/xử lý rủi ro | Khoản đã xử lý kế toán, khoản còn phải thu, thu hồi sau xử lý | Xử lý kế toán có bị hiểu nhầm là khách hàng đã hết nghĩa vụ không? |
| Đồng vay/bảo lãnh | Người đồng vay, người bảo lãnh, nghĩa vụ bảo lãnh và trạng thái | Khách hàng có nghĩa vụ trực tiếp hay nghĩa vụ tiềm ẩn nào? |
| Truy vấn tín dụng | Đơn vị truy vấn, thời điểm, mục đích và số lần truy vấn | Có yêu cầu vay mới bất thường hoặc truy vấn trùng do gửi lại không? |
| Tranh chấp dữ liệu | Khoản nợ đang khiếu nại, mã yêu cầu sửa dữ liệu, phản hồi nguồn | Thông tin nào đang được xác minh và có ảnh hưởng trọng yếu đến quyết định không? |

### 1.1. Lịch sử quá khứ và nghĩa vụ hiện tại

Một khoản vay đã tất toán đúng hạn có thể là dấu hiệu tích cực về hành vi trả nợ, nhưng không còn được cộng vào dư nợ hiện tại nếu nghĩa vụ đã được xác nhận tất toán. Ngược lại, khoản vay đang hoạt động có dư nợ nhỏ nhưng kỳ trả hàng tháng lớn vẫn có thể ảnh hưởng đáng kể đến DSR/khả năng trả nợ.

Ngân hàng không nên dùng tổng dư nợ duy nhất thay cho nghĩa vụ trả nợ định kỳ. Đối với thẩm định, cần xác định ít nhất số dư gốc, lãi/phí đến hạn, khoản trả định kỳ, hạn mức đang sử dụng và các cam kết có thể chuyển thành nghĩa vụ thanh toán.

### 1.2. Hạn mức chưa sử dụng

Hạn mức thẻ tín dụng hoặc thấu chi có thể chưa được sử dụng hết nhưng vẫn là cam kết tín dụng. Chính sách phải nêu rõ cách tính: dùng dư nợ đã sử dụng, tỷ lệ phần hạn mức chưa dùng, hạn mức được cấp hay nghĩa vụ thanh toán tối thiểu. Không tự cộng toàn bộ hạn mức chưa dùng thành dư nợ gốc; cũng không bỏ qua mọi hạn mức chưa dùng nếu chính sách yêu cầu tính một phần phơi nhiễm.

### 1.3. Bảo lãnh và nghĩa vụ của người liên quan

Người bảo lãnh không mặc nhiên là người vay chính. Tuy nhiên, nếu khách hàng đang bảo lãnh cho khoản vay khác, ngân hàng có thể cần xem xét nghĩa vụ tiềm ẩn theo điều khoản bảo lãnh và chính sách rủi ro. Với người đồng vay, nghĩa vụ có thể là nghĩa vụ trực tiếp; cần tránh tính trùng toàn bộ khoản vay cho từng người nếu chính sách xác định cách phân bổ nghĩa vụ khác.

## 2. Nguồn dữ liệu và mốc thời gian

Một thông tin tín dụng chỉ có ý nghĩa khi biết nó đến từ đâu và phản ánh dữ liệu tại thời điểm nào. Báo cáo của tổ chức thông tin tín dụng có thể được tổng hợp theo kỳ; hệ thống nội bộ có thể cập nhật ngay khi giao dịch được ghi sổ; chứng từ khách hàng cung cấp có thể là ảnh chụp tại thời điểm khác. Không có một nguồn duy nhất luôn mới nhất cho mọi trường dữ liệu.

| Nguồn | Trường dữ liệu thường có | Điểm cần lưu ý |
|---|---|---|
| Hệ thống khoản vay nội bộ | Dư nợ gốc, lãi, lịch trả, ngày quá hạn, trạng thái khoản vay | Phải đối chiếu ngày hạch toán, giao dịch đang chờ và tài khoản vay |
| Hệ thống thẻ/thấu chi | Hạn mức, dư nợ, số tiền tối thiểu phải trả, giao dịch chờ ghi sổ | Phân biệt giao dịch được cấp phép với giao dịch đã ghi sổ |
| Hệ thống tài khoản thanh toán | Dòng tiền trả nợ, lệnh chuyển tiền, số dư và khoản giữ | Một lệnh trả nợ đang chờ không đồng nghĩa khoản vay đã được giảm dư nợ |
| Tổ chức thông tin tín dụng | Khoản vay do các thành viên báo cáo, lịch sử quá hạn, truy vấn, tình trạng đóng/mở | Có độ trễ cập nhật, quy tắc định danh và phạm vi dữ liệu riêng |
| Khách hàng cung cấp | Sao kê, xác nhận tất toán, lịch trả nợ, hợp đồng và chứng từ thanh toán | Cần xác minh tính xác thực, phạm vi và thời điểm chứng từ |
| Tổ chức cho vay khác | Xác nhận dư nợ, ngày trả gần nhất, lịch trả, tình trạng khoản vay | Chỉ sử dụng theo căn cứ chia sẻ dữ liệu và quyền truy cập phù hợp |
| Nguồn pháp lý/đăng ký liên quan | Thông tin phá sản, thi hành án, tài sản bảo đảm hoặc hạn chế nếu có | Phải kiểm tra đúng chủ thể, hiệu lực và phạm vi áp dụng |

### 2.1. Mốc dữ liệu (as-of date)

Mỗi bản ghi cần lưu ngày dữ liệu có hiệu lực hoặc ngày chốt (as-of date), thời điểm nguồn gửi và thời điểm ngân hàng nhận. Ví dụ báo cáo tín dụng nhận ngày 15/12 có thể phản ánh dư nợ tại ngày chốt 30/11; hệ thống nội bộ đã ghi nhận khách hàng trả nợ ngày 10/12. Hai số dư khác nhau có thể cùng đúng tại hai mốc khác nhau.

Khi so sánh, phải quy về cùng mốc hoặc giải thích rõ chênh lệch thời gian. Không ghi đè báo cáo cũ bằng dữ liệu mới mà không giữ phiên bản, vì cần biết quyết định thẩm định được đưa ra dựa trên dữ liệu nào.

### 2.2. Ngày giao dịch, ngày hạch toán và ngày giá trị

Khoản trả nợ có thể có ngày khách hàng chuyển tiền, ngày ngân hàng nhận tiền, ngày phân bổ vào khoản vay và ngày giá trị khác nhau. Dư nợ trên hệ thống khoản vay giảm khi giao dịch được phân bổ theo quy tắc, không nhất thiết ngay lúc khách hàng tạo lệnh chuyển. Khi báo cáo tín dụng chưa cập nhật, cần kiểm tra giao dịch thu nợ và ngày phân bổ trước khi kết luận dữ liệu nguồn sai.

### 2.3. Bản chụp dữ liệu dùng cho quyết định

Hồ sơ thẩm định cần lưu phiên bản báo cáo, mã truy vấn, ngày giờ truy vấn, ngày dữ liệu, nguồn và các kết quả xác minh bổ sung. Nếu khách hàng bổ sung chứng từ sau khi phê duyệt, phải ghi nhận dữ liệu nào thay đổi và có cần thẩm định/phê duyệt lại hay không. Không thay thế âm thầm bản báo cáo đã dùng trong quyết định cũ.

## 3. Nhận diện đúng khách hàng và khoản tín dụng

Sai lệch định danh có thể khiến ngân hàng gắn nhầm khoản vay của người khác vào khách hàng đang thẩm định hoặc bỏ sót nghĩa vụ thực tế. Tên giống nhau, số điện thoại trùng, địa chỉ cũ hoặc giấy tờ thay đổi không đủ để tự động kết luận hai hồ sơ là một người.

### 3.1. Trường định danh cần đối chiếu

- Mã định danh cá nhân/giấy tờ tùy thân và lịch sử thay đổi giấy tờ.
- Họ tên đầy đủ, ngày sinh, giới tính và các trường nhận diện theo quy định.
- Mã khách hàng nội bộ (CIF), mã hồ sơ tín dụng và mã quan hệ tại tổ chức báo cáo.
- Đối với doanh nghiệp: mã số doanh nghiệp/mã số thuế, tên pháp lý, địa chỉ đăng ký và thông tin đại diện.
- Quan hệ đồng vay, bảo lãnh, người đại diện hoặc chủ sở hữu có liên quan.
- Dữ liệu lịch sử để nhận diện trường hợp đổi tên, thay đổi giấy tờ hoặc cập nhật thông tin pháp nhân.

### 3.2. Quy tắc ghép hồ sơ

| Kết quả ghép | Dấu hiệu | Hành động |
|---|---|---|
| Khớp chắc chắn | Mã định danh chính xác và các trường bổ trợ nhất quán | Liên kết bản ghi vào hồ sơ khách hàng theo quy tắc |
| Khớp có điều kiện | Giấy tờ cũ/mới có căn cứ nối, một số trường đã thay đổi | Yêu cầu xác minh lịch sử giấy tờ và lưu căn cứ liên kết |
| Không khớp | Mã định danh khác hoặc dữ liệu cốt lõi mâu thuẫn | Không gắn khoản vay vào khách hàng; chuyển xác minh |
| Chưa đủ dữ liệu | Thiếu mã định danh hoặc nguồn trả về dữ liệu rút gọn | Để trạng thái chờ định danh; không tự suy đoán |
| Có nhiều hồ sơ phù hợp | Tên/ngày sinh tương tự hoặc dữ liệu nguồn không duy nhất | Yêu cầu thêm thông tin hoặc xác minh nguồn; không chọn hồ sơ gần nhất theo cảm tính |

Không dùng điểm tương đồng tên hoặc số điện thoại làm căn cứ duy nhất để ghép nợ. Nếu nguồn trả về khoản vay có mã định danh khác, ngân hàng phải xác minh lịch sử đổi giấy tờ hoặc yêu cầu tổ chức báo cáo điều chỉnh trước khi tính vào nghĩa vụ khách hàng.

### 3.3. Phân biệt người vay, đồng vay và người bảo lãnh

Một khoản vay có thể xuất hiện trong báo cáo của nhiều cá nhân do quan hệ đồng vay hoặc bảo lãnh. Ngân hàng cần xác định vai trò trong hợp đồng và phạm vi nghĩa vụ của từng người. Không cộng toàn bộ khoản vay vào nghĩa vụ của cả người vay chính, đồng vay và người bảo lãnh như ba khoản nợ độc lập nếu đó là cùng một nghĩa vụ.

Nếu chính sách yêu cầu tính nghĩa vụ bảo lãnh theo tỷ lệ hoặc theo khả năng phát sinh, ghi rõ cách tính và căn cứ. Khi khoản bảo lãnh đã được gọi và người bảo lãnh phải thanh toán, trạng thái nghĩa vụ cần được cập nhật theo dữ liệu xác minh.

## 4. Đọc đúng bản ghi khoản vay và trạng thái tín dụng

Các hệ thống có thể dùng mã trạng thái khác nhau. Khi thẩm định, cần quy đổi về ý nghĩa nghiệp vụ thống nhất và lưu mã gốc để tra soát.

| Trạng thái/khái niệm | Ý nghĩa cần hiểu | Điều không được suy diễn |
|---|---|---|
| Đang hoạt động | Khoản vay/hạn mức còn hiệu lực hoặc còn nghĩa vụ | Không đồng nghĩa toàn bộ hạn mức đã sử dụng |
| Đã tất toán/đóng | Nguồn xác nhận nghĩa vụ đã được thanh toán/đóng theo phạm vi báo cáo | Không suy ra khách hàng không còn khoản vay khác hoặc không còn nghĩa vụ liên quan |
| Đang quá hạn | Có khoản đến hạn chưa thanh toán tại mốc dữ liệu | Cần biết số ngày, số tiền và ngày chốt; không dùng trạng thái cũ như hiện tại |
| Đã cơ cấu/điều chỉnh kỳ hạn | Lịch trả nợ được thay đổi theo quyết định | Không mặc định là đã trả đúng hạn theo lịch gốc hoặc đã hết rủi ro |
| Đã xử lý rủi ro/xóa sổ kế toán | Khoản nợ được xử lý theo nghiệp vụ kế toán/quản trị rủi ro | Không tự kết luận nghĩa vụ khách hàng đã được miễn hoặc tất toán |
| Đang tranh chấp | Có yêu cầu xác minh hoặc khiếu nại | Không mặc định thông tin đúng hoặc sai trước khi có kết quả |
| Hạn mức chưa sử dụng | Phần hạn mức còn có thể rút theo điều kiện | Không phải dư nợ đã giải ngân; có thể vẫn là cam kết cần tính theo chính sách |
| Giao dịch chờ ghi sổ | Giao dịch được khởi tạo/cấp phép nhưng chưa vào sổ cuối | Không coi là khoản đã thanh toán hoặc khoản nợ đã giảm |

### 4.1. Phân biệt dư nợ gốc, lãi, phí và khoản đến hạn

Một báo cáo có thể hiển thị dư nợ gốc 200.000.000 đồng, lãi phải trả 1.500.000 đồng và khoản thanh toán kỳ này 8.000.000 đồng. Ba số này không thể cộng hoặc thay thế cho nhau mà không biết mục đích. Dư nợ gốc là số dư khoản vay; lãi/phí là nghĩa vụ riêng; khoản thanh toán kỳ này là dòng tiền phải trả theo lịch.

Để tính khả năng trả nợ, ngân hàng thường cần nghĩa vụ trả định kỳ; để xác định tổng phơi nhiễm, cần dư nợ và hạn mức/cam kết; để xác định quá hạn, cần khoản đến hạn chưa trả và số ngày quá hạn.

### 4.2. Số ngày quá hạn (DPD)

DPD (days past due) thường được xác định từ ngày đến hạn của khoản phải trả chưa được thanh toán đến ngày báo cáo theo quy tắc nguồn. Cần kiểm tra ngày đến hạn, ngày thanh toán được phân bổ, ngày chốt và quy tắc tính ngày. Một khoản trả vào ngày nghỉ hoặc qua kênh có thời gian xử lý có thể được ghi nhận khác nhau giữa ngày khách hàng tạo lệnh và ngày khoản vay nhận được tiền.

Không tự tính DPD từ ngày khách hàng nói đã chuyển tiền nếu chưa xác định ngày giá trị/ngày phân bổ theo hợp đồng. Nếu nguồn báo cáo và hệ thống nội bộ dùng quy tắc ngày khác nhau, ghi rõ sự khác biệt và yêu cầu đối chiếu.

### 4.3. Cơ cấu nợ và thay đổi lịch trả

Khi khoản vay được cơ cấu hợp lệ, cần lưu lịch cũ, quyết định cơ cấu, lịch mới, ngày hiệu lực, trạng thái phê duyệt và cách báo cáo. Không dùng lịch mới để viết lại lịch sử các kỳ trước; không coi việc nộp hồ sơ xin cơ cấu là đã được chấp thuận. Nếu báo cáo bên ngoài chưa phản ánh cơ cấu mới, dùng hồ sơ quyết định và xác nhận nguồn để đánh giá trong khi chờ cập nhật.

### 4.4. Khoản nợ đã xử lý rủi ro

Xử lý rủi ro/xóa sổ kế toán là sự kiện kế toán, không mặc nhiên xóa nghĩa vụ pháp lý của khách hàng. Cần xác định khoản nợ còn phải thu, đã bán/chuyển giao, đã miễn/giảm hay đã tất toán. Nếu khách hàng đã trả sau xử lý rủi ro, phải kiểm tra giao dịch thu hồi và xác nhận trạng thái mới.

## 5. Các loại dữ liệu chưa khớp thường gặp

Sai lệch cần được phân loại theo nguyên nhân và mức độ trọng yếu. Không phải mọi chênh lệch đều là lỗi nguồn; có trường hợp do thời điểm chốt, phạm vi nghĩa vụ, cách phân loại hoặc giao dịch đang xử lý.

| Loại sai lệch | Ví dụ | Kiểm tra trước tiên |
|---|---|---|
| Sai định danh | Báo cáo có khoản vay của người tên gần giống | Mã định danh, lịch sử giấy tờ, CIF và dữ liệu nguồn |
| Khác ngày chốt | Báo cáo bên ngoài cao hơn nội bộ vì chưa cập nhật khoản trả gần đây | As-of date, ngày hạch toán và ngày phân bổ trả nợ |
| Khác số dư | Dư nợ báo cáo khác số dư khoản vay nội bộ | Gốc/lãi/phí, giao dịch chờ, ngày giá trị, khoản thu đang treo và phạm vi số liệu |
| Khác trạng thái | Nội bộ báo đã đóng, nguồn ngoài báo đang hoạt động | Ngày tất toán, xác nhận đóng, khoản phí/lãi còn lại và kỳ báo cáo |
| Khác DPD | Hai nguồn báo số ngày quá hạn khác nhau | Ngày đến hạn, lịch cơ cấu, ngày phân bổ thanh toán và quy tắc tính ngày |
| Khoản vay trùng | Cùng khoản vay xuất hiện hai bản ghi | Mã hợp đồng, mã khoản vay nguồn, tổ chức cho vay, ngày mở và đồng tiền |
| Bỏ sót khoản vay | Khách hàng khai có khoản vay nhưng báo cáo không có | Nguồn truy vấn, phạm vi tổ chức báo cáo, dữ liệu mới và chứng từ khách hàng |
| Sai vai trò | Khoản vay của người bảo lãnh bị tính như khoản vay chính | Hợp đồng, vai trò người vay/đồng vay/bảo lãnh và phạm vi nghĩa vụ |
| Khác hạn mức | Hệ thống nội bộ hiển thị hạn mức khác báo cáo | Hạn mức được cấp, hạn mức hiện hành, phần đã sử dụng và thời điểm thay đổi |
| Khác đồng tiền | Số dư ngoại tệ được quy đổi khác nhau | Đồng tiền gốc, tỷ giá báo cáo, ngày quy đổi và cách làm tròn |
| Khác trạng thái trả nợ | Khách hàng có chứng từ chuyển tiền nhưng khoản vay vẫn quá hạn | Mã thanh toán, tài khoản nhận, phân bổ khoản thu và trạng thái hạch toán |
| Khác thông tin truy vấn | Báo cáo có truy vấn khách hàng không nhận biết | Đơn vị truy vấn, thời điểm, mục đích và lịch sử gửi lại |

## 6. Quy trình xử lý một sai lệch dữ liệu tín dụng

Khi phát hiện sai lệch, ngân hàng cần xác định thông tin nào đang không khớp, nó ảnh hưởng đến đánh giá khả năng trả nợ/hạn mức ra sao và có đủ căn cứ để ra quyết định hay chưa. Sai lệch trọng yếu về danh tính, dư nợ hoặc tình trạng quá hạn cần được làm rõ trước khi kết luận; sai lệch không trọng yếu có thể được ghi nhận và xử lý theo chính sách nhưng vẫn phải có dấu vết.

```mermaid
flowchart TD
    A[Nhận báo cáo tín dụng và dữ liệu hồ sơ] --> B[Ghép đúng khách hàng và khoản tín dụng]
    B --> C{Định danh chắc chắn?}
    C -- Không --> D[Chờ xác minh; không gắn nhầm nghĩa vụ]
    C -- Có --> E[So sánh mốc dữ liệu, trạng thái, số dư và lịch trả]
    E --> F{Có sai lệch?}
    F -- Không --> G[Tổng hợp nghĩa vụ và đánh giá tín dụng]
    F -- Có --> H[Phân loại sai lệch và mức độ trọng yếu]
    H --> I[Thu thập sao kê, xác nhận, hợp đồng và giao dịch gốc]
    I --> J{Đủ bằng chứng?}
    J -- Chưa --> K[Giữ trạng thái chờ; yêu cầu bổ sung/đối chiếu nguồn]
    J -- Đủ --> L[Xác định dữ liệu đúng tại mốc áp dụng]
    L --> M{Nguồn báo cáo cần sửa?}
    M -- Có --> N[Gửi yêu cầu tra soát/điều chỉnh, theo dõi phản hồi]
    M -- Không --> O[Lưu giải trình và dữ liệu đã xác minh]
    N --> P[Cập nhật hồ sơ thẩm định có phiên bản]
    O --> P
    P --> Q[Đánh giá lại nghĩa vụ, hạn mức và cấp phê duyệt]
    Q --> R[Quyết định, lưu căn cứ và thông báo theo quyền]
```

### 6.1. Bước 1: Xác định đúng bản ghi bị sai lệch

Ghi lại mã báo cáo, tổ chức báo cáo, mã khoản vay, loại sản phẩm, số tiền, đồng tiền, ngày chốt và trường dữ liệu không khớp. Không chỉ ghi “CIC sai” hoặc “khách hàng không có nợ”; cần nêu bản ghi nào, giá trị nào và giá trị đối chiếu nào.

### 6.2. Bước 2: Xác định sai lệch có trọng yếu không

Sai định danh có thể làm thay đổi hoàn toàn người chịu nghĩa vụ. Sai dư nợ hoặc DPD có thể làm thay đổi DSR, phân loại rủi ro hoặc quyền phê duyệt. Sai địa chỉ liên hệ không nhất thiết ảnh hưởng trực tiếp đến số dư nợ nhưng có thể ảnh hưởng việc xác minh. Mức độ trọng yếu phải xét cả giá trị tiền, trạng thái pháp lý, khả năng trả nợ, hạn mức và chính sách.

### 6.3. Bước 3: Thu thập bằng chứng phù hợp

Tùy loại sai lệch, có thể cần sao kê khoản vay, xác nhận tất toán, hợp đồng tín dụng, lịch trả nợ, chứng từ thu nợ, mã giao dịch thanh toán, giấy tờ định danh cũ/mới, xác nhận của tổ chức cho vay hoặc phản hồi của tổ chức thông tin tín dụng. Ảnh chụp màn hình do khách hàng cung cấp là đầu mối kiểm tra; nếu có thể, phải xác minh với nguồn phát hành.

### 6.4. Bước 4: Đối chiếu theo cùng phạm vi và thời điểm

Đảm bảo hai giá trị đang so sánh cùng nói về một khoản vay, cùng đồng tiền, cùng loại số dư và cùng ngày chốt. Ví dụ dư nợ gốc không so trực tiếp với tổng số tiền thanh toán kỳ này; số dư thẻ đã ghi sổ không so trực tiếp với tổng giao dịch được cấp phép; hạn mức được cấp không so với dư nợ đã sử dụng.

### 6.5. Bước 5: Yêu cầu nguồn dữ liệu điều chỉnh khi cần

Nếu dữ liệu do tổ chức bên ngoài báo cáo sai, ngân hàng hỗ trợ khách hàng gửi yêu cầu tra soát theo kênh và thẩm quyền phù hợp hoặc liên hệ đơn vị báo cáo để xác minh. Nếu dữ liệu nội bộ sai, ngân hàng phải sửa theo quy trình quản trị dữ liệu và hạch toán; không chờ nguồn bên ngoài cập nhật mới sửa sổ nội bộ.

Không tự sửa bản báo cáo gốc do tổ chức bên ngoài phát hành. Hồ sơ thẩm định có thể lưu kết quả xác minh và cách xử lý tạm thời, nhưng phải phân biệt dữ liệu nguồn với kết luận nội bộ.

### 6.6. Bước 6: Cập nhật quyết định tín dụng

Khi sai lệch được làm rõ, tính lại tổng nghĩa vụ, DSR/khả năng trả nợ, hạn mức và điều kiện cấp tín dụng. Nếu thay đổi làm vượt ngưỡng hoặc ảnh hưởng quyết định đã phê duyệt, trình cấp có thẩm quyền phê duyệt lại. Không giữ nguyên kết quả phê duyệt cũ nếu căn cứ trọng yếu đã thay đổi.

## 7. Xử lý các tình huống dữ liệu chưa khớp

### 7.1. Khách hàng đã trả nợ nhưng báo cáo vẫn còn dư nợ

Ví dụ hệ thống khoản vay nội bộ ghi nhận khách hàng đã thanh toán 50.000.000 đồng ngày 10/12, nhưng báo cáo bên ngoài có ngày chốt 30/11 và vẫn thể hiện dư nợ trước khi trả. Đây có thể là chênh lệch thời điểm, không phải lỗi báo cáo.

Ngân hàng kiểm tra mã thanh toán, số tiền thực nhận, ngày giá trị, cách phân bổ vào gốc/lãi/phí và số dư sau hạch toán. Nếu khoản thu mới chỉ ở trạng thái chờ, chưa phân bổ hoặc chuyển nhầm tài khoản, chưa được coi là đã giảm dư nợ gốc. Nếu đã tất toán và nguồn bên ngoài chưa cập nhật, lưu xác nhận nội bộ, yêu cầu cập nhật khi phù hợp và tính nghĩa vụ hiện tại theo dữ liệu đã xác minh.

### 7.2. Báo cáo có khoản vay khách hàng khẳng định không phải của mình

Trước tiên kiểm tra định danh, giấy tờ cũ/mới, vai trò đồng vay/bảo lãnh và tổ chức báo cáo. Nếu không khớp người, không đưa khoản vay đó vào nghĩa vụ của khách hàng; tạo yêu cầu xác minh/đính chính và lưu trạng thái tranh chấp. Nếu chưa đủ bằng chứng, không tự xóa bản ghi khỏi đánh giá; ghi rõ mức độ chưa chắc chắn và chuyển cấp có thẩm quyền quyết định việc tiếp tục thẩm định.

Không tự động kết luận khách hàng gian lận chỉ vì họ phủ nhận khoản vay; cũng không bỏ qua dữ liệu trọng yếu chỉ dựa trên lời khai.

### 7.3. Dư nợ nội bộ khác báo cáo bên ngoài

Kiểm tra loại số dư (gốc, gốc cộng lãi, dư nợ thẻ, số tiền thanh toán tối thiểu), ngày chốt, đồng tiền, giao dịch mới, khoản thu đang chờ và điều chỉnh. Nếu hệ thống nội bộ đã ghi nhận điều chỉnh, lưu mã bút toán và ngày hiệu lực. Nếu nguồn ngoài sai, yêu cầu tổ chức báo cáo kiểm tra; không dùng một con số trung bình giữa hai nguồn.

### 7.4. DPD khác nhau giữa hai nguồn

Đối chiếu lịch trả nợ gốc, ngày đến hạn sau cơ cấu, ngày khách hàng nộp tiền, ngày tiền được phân bổ, quy tắc ngày nghỉ và ngày chốt báo cáo. Nếu khách hàng trả một phần, xác định phần nghĩa vụ còn quá hạn và cách nguồn tính DPD. Không lấy DPD nhỏ hơn chỉ vì có lợi cho quyết định; cũng không lấy DPD lớn hơn nếu chưa xác minh mốc.

### 7.5. Khoản vay xuất hiện hai lần

So sánh mã hợp đồng, mã khoản vay, tổ chức cho vay, ngày giải ngân, đồng tiền, số dư và vai trò khách hàng. Hai bản ghi có thể là một khoản vay được báo cáo qua hai mã hoặc hai khế ước rút vốn độc lập trong cùng hạn mức. Nếu là trùng dữ liệu, yêu cầu nguồn hợp nhất/điều chỉnh và chỉ tính nghĩa vụ một lần sau khi có căn cứ. Nếu là hai khế ước riêng, tính từng nghĩa vụ theo lịch trả.

### 7.6. Khoản vay không có trong báo cáo

Khách hàng khai có khoản vay nhưng báo cáo không hiển thị. Kiểm tra phạm vi truy vấn, tổ chức cho vay có báo cáo vào nguồn đó hay không, thời điểm mở khoản vay, dữ liệu chưa đến kỳ cập nhật và giấy tờ khách hàng cung cấp. Không kết luận khoản vay không tồn tại chỉ vì không xuất hiện trong một báo cáo.

### 7.7. Hạn mức thẻ khác số dư nợ

Thẻ tín dụng có thể có hạn mức 100.000.000 đồng, dư nợ đã ghi sổ 20.000.000 đồng và giao dịch được cấp phép chưa clearing 5.000.000 đồng. Dư nợ báo cáo có thể là 20.000.000 đồng, trong khi hạn mức khả dụng chỉ còn 75.000.000 đồng. Hai con số phản ánh hai khái niệm khác nhau. Khi tính nghĩa vụ trả nợ, dùng khoản thanh toán theo kỳ và cách tính phơi nhiễm của chính sách; không cộng hạn mức và dư nợ thành hai khoản nợ độc lập.

### 7.8. Khoản vay đã xử lý rủi ro nhưng vẫn được báo cáo

Kiểm tra quyết định xử lý kế toán, số tiền còn phải thu, quyền đòi nợ, giao dịch bán/chuyển giao nợ, khoản đã miễn/giảm và lịch sử thu hồi. Nếu nghĩa vụ pháp lý vẫn tồn tại, không coi khoản vay đã xử lý kế toán là đã tất toán. Nếu đã được miễn hoặc thanh toán đầy đủ, cần có văn bản/xác nhận phù hợp và yêu cầu nguồn cập nhật.

### 7.9. Khách hàng đang khiếu nại một bản ghi

Lưu mã yêu cầu khiếu nại, ngày gửi, nội dung, nguồn đang xác minh và thời hạn phản hồi theo quy trình. Phân biệt “đã tiếp nhận khiếu nại” với “đã xác nhận dữ liệu sai”. Nếu bản ghi ảnh hưởng trọng yếu đến hạn mức hoặc điều kiện cấp tín dụng, quyết định cần thể hiện trạng thái chưa rõ và cấp có thẩm quyền xem xét; không tự coi khiếu nại đã làm bản ghi mất hiệu lực.

### 7.10. Có truy vấn tín dụng khách hàng không nhận biết

Kiểm tra đơn vị truy vấn, ngày giờ, mục đích, mã yêu cầu nội bộ và lịch sử retry. Một lần truy vấn bị gửi lại có thể tạo nhiều bản ghi kỹ thuật tùy cơ chế nguồn; cần phân biệt retry cùng hồ sơ thẩm định với nhiều yêu cầu tín dụng độc lập. Nếu truy vấn không có căn cứ hoặc không thuộc quy trình được phép, chuyển kiểm tra quyền truy cập và báo cáo theo quy định nội bộ.

## 8. Tính nghĩa vụ trả nợ sau khi dữ liệu đã được xác minh

Kết quả thẩm định phải phản ánh nghĩa vụ hiện tại tại cùng mốc thời gian. Không cộng trùng một khoản vay xuất hiện ở báo cáo tín dụng, sao kê nội bộ và chứng từ khách hàng; các nguồn đó có thể là ba cách nhìn về cùng một nghĩa vụ.

### 8.1. Lập danh mục nghĩa vụ

Mỗi nghĩa vụ cần có mã khoản vay/hạn mức, tổ chức cho vay, vai trò khách hàng, đồng tiền, dư nợ gốc, khoản trả định kỳ, ngày đến hạn, trạng thái, ngày dữ liệu và nguồn xác minh. Tách các khoản:

- Khoản vay trả góp có kỳ trả gốc/lãi.
- Khoản vay trả lãi định kỳ, gốc cuối kỳ.
- Thẻ tín dụng và khoản thanh toán tối thiểu theo chính sách.
- Thấu chi và hạn mức quay vòng.
- Khoản vay đồng nghĩa vụ/đồng trả nợ.
- Nghĩa vụ bảo lãnh có khả năng phát sinh.
- Khoản nợ quá hạn, cơ cấu hoặc tranh chấp.

### 8.2. Tính DSR minh họa

Giả sử thu nhập ròng đã xác minh của khách hàng là 60.000.000 đồng/tháng. Các nghĩa vụ trả định kỳ đã xác minh gồm khoản vay A 8.000.000 đồng/tháng, thẻ tín dụng được tính nghĩa vụ 2.000.000 đồng/tháng theo chính sách và khoản vay B 5.000.000 đồng/tháng. Khoản vay mới đề xuất cần trả 10.000.000 đồng/tháng.

\[
DSR = \frac{8.000.000 + 2.000.000 + 5.000.000 + 10.000.000}{60.000.000} \times 100\% = 41,67\%
\]

Nếu báo cáo tín dụng có thêm một bản ghi trùng khoản vay A, không cộng thêm 8.000.000 đồng lần nữa. Nếu khoản vay B được xác nhận đã tất toán trước mốc thẩm định, loại nghĩa vụ hiện tại khỏi phép tính nhưng vẫn giữ lịch sử tín dụng trong hồ sơ.

Tỷ lệ sử dụng thực tế và ngưỡng chấp nhận phụ thuộc chính sách sản phẩm. Không coi DSR là tiêu chí duy nhất; cần xem xét thu nhập biến động, chi phí thiết yếu, người phụ thuộc, kỳ hạn, lãi suất thả nổi và các nghĩa vụ chưa đến hạn.

### 8.3. Xử lý nghĩa vụ bằng ngoại tệ

Nếu khoản vay hiện hữu bằng USD nhưng thu nhập và khoản vay mới bằng VND, ngân hàng phải quy đổi theo tỷ giá/mốc báo cáo được chính sách quy định. Lưu đồng tiền gốc, tỷ giá, ngày áp dụng và số tiền quy đổi. Không cộng số tiền USD trực tiếp vào VND hoặc dùng tỷ giá hiện tại để thay cho tỷ giá quy đổi đã được quy định trong hồ sơ thẩm định.

### 8.4. Hạn mức và phơi nhiễm tổng thể

Tổng phơi nhiễm có thể bao gồm dư nợ gốc, hạn mức chưa sử dụng theo tỷ lệ chuyển đổi, thấu chi, thẻ, bảo lãnh và cam kết tín dụng. Cần tách tổng phơi nhiễm với nghĩa vụ trả nợ định kỳ. Một hạn mức chưa dùng có thể làm tăng phơi nhiễm nhưng không nhất thiết làm tăng DSR bằng toàn bộ hạn mức.

## 9. Ảnh hưởng của sai lệch đến quyết định tín dụng và quyền phê duyệt

Không phải sai lệch nào cũng cần dừng toàn bộ hồ sơ. Cần đánh giá mức độ ảnh hưởng đến người chịu nghĩa vụ, số tiền, tình trạng quá hạn, khả năng trả nợ, hạn mức và điều kiện sản phẩm.

| Mức độ | Ví dụ | Hướng xử lý nghiệp vụ |
|---|---|---|
| Trọng yếu | Có khoản nợ quá hạn lớn chưa xác định đúng chủ thể; sai dư nợ làm vượt DSR; khoản vay bị gắn nhầm người | Tạm dừng kết luận/phê duyệt liên quan; xác minh nguồn và trình cấp có thẩm quyền nếu cần ngoại lệ |
| Trung bình | Dư nợ chênh do ngày chốt; khoản trả nợ mới đang chờ phân bổ; hạn mức thẻ chưa cập nhật | Thu thập chứng từ, tính theo mốc thống nhất, ghi rõ giả định và theo dõi cập nhật |
| Thấp | Sai khác trường mô tả không ảnh hưởng định danh/nghĩa vụ; địa chỉ liên hệ cũ đã có căn cứ cập nhật | Ghi nhận, cập nhật hồ sơ theo quy trình và tiếp tục thẩm định nếu chính sách cho phép |

### 9.1. Không tự động từ chối chỉ vì có sai lệch

Sai lệch có thể là do độ trễ, định danh hoặc cách phân loại. Ngân hàng cần xác minh và đánh giá tác động. Tuy nhiên, nếu dữ liệu chưa rõ có thể làm thay đổi đáng kể quyết định hoặc tạo nguy cơ cấp tín dụng vượt khả năng trả nợ, không nên giải ngân trước khi có kết luận hoặc phê duyệt ngoại lệ hợp lệ.

### 9.2. Không tự động bỏ qua bản ghi đang tranh chấp

Khách hàng có thể yêu cầu điều chỉnh nhưng nguồn chưa xác nhận. Hồ sơ cần thể hiện bản ghi đang tranh chấp, bằng chứng khách hàng cung cấp, xác minh nội bộ, mức độ tin cậy và tác động nếu bản ghi là đúng/sai. Người có thẩm quyền quyết định có thể tiếp tục thẩm định với điều kiện bổ sung, giảm hạn mức, yêu cầu xác minh thêm hoặc tạm dừng.

### 9.3. Điều chỉnh hạn mức sau xác minh

Nếu phát hiện thêm nghĩa vụ trả nợ 6.000.000 đồng/tháng, DSR phải được tính lại và hạn mức có thể giảm. Nếu xác nhận khoản nợ bị gắn nhầm người hoặc đã tất toán trước mốc thẩm định, nghĩa vụ có thể được loại khỏi tính toán hiện tại. Mọi thay đổi hạn mức phải có phiên bản quyết định, người phê duyệt, căn cứ và ngày hiệu lực.

### 9.4. Ngoại lệ và thẩm quyền

Nhân viên tiếp nhận hồ sơ có thể ghi nhận sai lệch và thu thập bằng chứng, nhưng không tự sửa kết quả nguồn hoặc tự bỏ qua tiêu chí tín dụng. Cấp phê duyệt ngoại lệ phải có quyền theo hạn mức và loại rủi ro. Nếu sai lệch làm thay đổi mức phơi nhiễm, DSR, phân loại rủi ro hoặc tài sản bảo đảm, cần trình lại đúng cấp đã phê duyệt hoặc cấp cao hơn theo ma trận quyền.

## 10. Tác động đến hồ sơ khoản vay, hạn mức và bút toán

Tra cứu lịch sử tín dụng và ghi nhận sai lệch là hoạt động thẩm định; không tạo bút toán Nợ/Có trên tài khoản tiền gửi hoặc tài khoản cho vay. Ngân hàng phải tách giai đoạn thẩm định khỏi giai đoạn cấp hạn mức, ký hợp đồng và giải ngân.

### 10.1. Trước khi phê duyệt

Hồ sơ có thể lưu kết quả truy vấn, danh mục nghĩa vụ, DSR, tổng phơi nhiễm, trạng thái tranh chấp và đề xuất hạn mức. Chưa có dư nợ gốc phát sinh chỉ vì ngân hàng đã truy vấn báo cáo hoặc phê duyệt nguyên tắc.

### 10.2. Khi phê duyệt hạn mức

Quyết định tín dụng ghi nhận hạn mức, thời hạn, lãi suất, điều kiện, nghĩa vụ cần hoàn tất và quyền phê duyệt. Nếu chưa giải ngân, dư nợ gốc vẫn bằng 0; phần cam kết chưa sử dụng được theo dõi riêng theo chính sách.

### 10.3. Khi giải ngân

Khi khoản vay được giải ngân hợp lệ, ngân hàng mới ghi nhận dư nợ gốc và dòng tiền giải ngân. Ví dụ giải ngân 300.000.000 đồng vào tài khoản khách hàng:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Cho vay khách hàng - dư nợ gốc | 300.000.000 |  |
| Tiền gửi thanh toán khách hàng |  | 300.000.000 |
| **Tổng** | **300.000.000** | **300.000.000** |

Nếu phát hiện dữ liệu lịch sử tín dụng sai sau giải ngân, không xóa bút toán giải ngân để sửa báo cáo thẩm định. Cần đánh giá rủi ro, cập nhật hồ sơ, áp dụng biện pháp quản lý khoản vay và sửa dữ liệu nguồn/nội bộ theo quy trình.

### 10.4. Khi khách hàng trả nợ

Khi khoản trả nợ được nhận và phân bổ hợp lệ, dư nợ gốc/lãi giảm theo số tiền thực tế. Nếu báo cáo tín dụng chưa cập nhật, dùng mã giao dịch thu nợ và bút toán nội bộ để xác minh mốc mới; không tự giảm dư nợ trên hồ sơ thẩm định nếu khoản thu còn `PENDING` hoặc đang bị trả lại.

### 10.5. Sửa sai dữ liệu không phải sửa bút toán tùy tiện

Nếu báo cáo bên ngoài sai nhưng sổ khoản vay nội bộ đúng, yêu cầu nguồn bên ngoài điều chỉnh và lưu kết quả. Nếu sổ nội bộ sai, thực hiện điều chỉnh theo quy trình kế toán với bút toán có tham chiếu, không sửa trực tiếp số dư gốc. Nếu khoản thu nợ bị hạch toán nhầm, phải xác định giao dịch gốc, bút toán sai và bút toán điều chỉnh; không chỉ thay con số dư nợ để làm khớp báo cáo.

## 11. Quản lý yêu cầu tra soát và điều chỉnh dữ liệu

Một bản ghi sai có thể được khách hàng khiếu nại nhiều lần hoặc được nhiều bộ phận xác minh. Ngân hàng cần quản lý một yêu cầu gốc với các lần bổ sung, tác vụ gửi nguồn và kết quả riêng. Gửi lại cùng yêu cầu vì chưa nhận phản hồi không phải yêu cầu sửa dữ liệu mới.

### 11.1. Hồ sơ yêu cầu điều chỉnh

Mỗi yêu cầu cần có:

- Mã yêu cầu, người yêu cầu, tư cách/ủy quyền, kênh và thời điểm.
- Mã khách hàng, mã bản ghi tín dụng và tổ chức cung cấp dữ liệu.
- Trường dữ liệu bị khiếu nại, giá trị hiện tại và giá trị khách hàng đề nghị sửa.
- Lý do, chứng từ và bằng chứng xác minh.
- Trạng thái: tiếp nhận, xác minh, chờ khách hàng, chờ nguồn, đã xác nhận đúng, đã điều chỉnh, từ chối hoặc đóng.
- Người phụ trách, thời hạn, lịch sử phản hồi và quyết định liên quan.

### 11.2. Phân biệt retry và yêu cầu mới

| Tình huống | Cách nhận diện | Cách xử lý |
|---|---|---|
| Gửi lại cùng yêu cầu do timeout | Cùng mã yêu cầu/khóa idempotency và cùng nội dung | Trả mã cũ, trạng thái hiện tại; không tạo yêu cầu/tra soát nguồn trùng |
| Bổ sung chứng từ cho yêu cầu đang mở | Cùng bản ghi, thêm tài liệu hoặc thông tin | Gắn tài liệu vào yêu cầu gốc, lưu phiên bản và nguồn |
| Khiếu nại trường khác trên cùng bản ghi | Phạm vi khác, ví dụ sai DPD thay vì sai dư nợ | Tạo nhánh/yêu cầu con riêng hoặc mở rộng có kiểm soát; không ghi đè nội dung cũ |
| Yêu cầu mới cho khoản vay khác | Mã khoản vay/bản ghi khác | Tạo hồ sơ riêng, liên kết khách hàng nhưng không gộp nghĩa vụ |
| Hai khách hàng cùng khiếu nại bản ghi có quan hệ đồng vay | Người yêu cầu và quyền khác nhau | Xác minh quyền của từng người; phản hồi riêng theo phạm vi |

### 11.3. Phản hồi nguồn dữ liệu

Khi gửi yêu cầu cho tổ chức báo cáo, ngân hàng cần tham chiếu đúng mã bản ghi và trường cần điều chỉnh. Nếu nguồn phản hồi “đã tiếp nhận” thì chưa phải kết luận dữ liệu đã sửa. Chỉ cập nhật trạng thái cuối khi có xác nhận điều chỉnh hoặc kết quả xác minh rõ ràng.

### 11.4. Lưu lịch sử và tính toàn vẹn

Không xóa bản báo cáo cũ, phản hồi nguồn hoặc quyết định đã dùng. Lưu phiên bản trước/sau, thời điểm, người cập nhật, lý do và tài liệu. Nếu thay đổi dữ liệu làm ảnh hưởng quyết định tín dụng đã ban hành, lưu liên kết giữa bản quyết định cũ và quyết định sửa đổi.

## 12. Quyền truy cập, bảo mật và sử dụng dữ liệu

Thông tin lịch sử tín dụng là dữ liệu nhạy cảm về tài chính. Việc truy vấn, xem, chia sẻ và sử dụng phải có căn cứ hợp lệ, đúng mục đích và đúng vai trò. Ngân hàng cần tuân thủ quy định pháp luật hiện hành, thỏa thuận với khách hàng, quy chế bảo mật và điều kiện của nguồn dữ liệu.

| Hoạt động | Kiểm soát nghiệp vụ |
|---|---|
| Truy vấn báo cáo | Có mục đích tín dụng hợp lệ, căn cứ/đồng ý cần thiết và người dùng có quyền |
| Xem dữ liệu | Chỉ hiển thị phần cần thiết cho vai trò thẩm định/kiểm soát |
| Tải/xuất báo cáo | Ghi nhật ký người tải, thời điểm, hồ sơ và lý do; hạn chế bản sao ngoài hệ thống |
| Chia sẻ nội bộ | Chia sẻ trong phạm vi hồ sơ và đơn vị có trách nhiệm; không gửi qua kênh cá nhân không được phép |
| Gửi tổ chức khác | Có căn cứ, mục đích, phạm vi và dữ liệu tối thiểu cần thiết |
| Sửa dữ liệu | Chỉ cập nhật kết quả đã xác minh; giữ lịch sử nguồn và phiên bản |
| Lưu trữ/hủy | Theo thời hạn pháp luật, chính sách hồ sơ tín dụng và yêu cầu kiểm toán; không tự xóa khi còn nghĩa vụ lưu |

Không dùng lịch sử tín dụng cho mục đích ngoài phạm vi đã được phép. Người xử lý hồ sơ không được sửa hoặc che giấu bản ghi bất lợi chỉ để đạt điều kiện phê duyệt. Khách hàng cần được hướng dẫn kênh tra soát và quyền yêu cầu sửa dữ liệu theo quy trình áp dụng.

## 13. Tình huống minh họa tổng hợp

### 13.1. Khoản trả nợ mới chưa xuất hiện trên báo cáo bên ngoài

Khách hàng đề nghị vay mới. Báo cáo tín dụng chốt ngày 30/11 thể hiện dư nợ khoản A là 200.000.000 đồng và khoản trả hàng tháng 8.000.000 đồng. Khách hàng cung cấp xác nhận đã trả 50.000.000 đồng ngày 10/12. Hệ thống nội bộ của ngân hàng đang thẩm định không quản lý khoản A; khách hàng cung cấp sao kê từ tổ chức cho vay khác.

Ngân hàng cần xác minh chứng từ do tổ chức cho vay phát hành, số tiền đã trả được phân bổ vào gốc hay lãi, ngày giá trị, dư nợ còn lại và lịch trả sau thanh toán. Nếu chỉ có bằng chứng chuyển tiền nhưng tổ chức cho vay chưa phân bổ, không tự giảm dư nợ 50.000.000 đồng. Nếu có xác nhận chính thức, cập nhật nghĩa vụ hiện tại và lưu báo cáo cũ cùng bản xác minh mới.

### 13.2. Bản ghi khoản vay của người khác bị gắn vào khách hàng

Báo cáo có khoản vay quá hạn 90 ngày, nhưng mã giấy tờ của khoản vay khác với giấy tờ hiện tại của khách hàng. Khách hàng cho biết đã đổi giấy tờ và khoản vay không phải của mình.

Ngân hàng kiểm tra giấy tờ cũ/mới, lịch sử định danh, ngày sinh và xác nhận tổ chức báo cáo. Nếu chứng minh là cùng người do thay đổi giấy tờ, khoản nợ vẫn phải được tính theo trạng thái thật. Nếu chứng minh là người khác, không gắn nghĩa vụ vào khách hàng; yêu cầu nguồn sửa và lưu bằng chứng. Nếu chưa rõ, đánh dấu tranh chấp và xem xét ảnh hưởng trọng yếu trước khi phê duyệt.

### 13.3. Khoản vay xuất hiện hai lần trong báo cáo

Hai dòng đều ghi cùng tổ chức cho vay, cùng ngày mở, cùng đồng tiền và gần cùng dư nợ. Ngân hàng đối chiếu mã hợp đồng, mã khoản vay, lịch giải ngân và số tiền. Nếu là cùng một khoản bị báo cáo lặp, tính nghĩa vụ một lần sau khi xác minh; nếu là hai khế ước rút vốn riêng trong hạn mức, tính từng lịch trả và tổng dư nợ. Không lấy một dòng tùy ý bỏ qua.

### 13.4. Khoản vay đã xử lý kế toán nhưng chưa hết nghĩa vụ

Báo cáo cho thấy khoản vay được xử lý rủi ro, khách hàng cho rằng không còn phải trả. Ngân hàng cần kiểm tra quyết định xử lý, văn bản miễn/giảm, chuyển giao khoản nợ, số dư còn phải thu và xác nhận của chủ nợ hiện tại. Nếu chỉ xóa sổ kế toán mà quyền đòi nợ còn tồn tại, khoản nghĩa vụ vẫn cần được xem xét theo chính sách. Nếu đã được miễn/tất toán hợp lệ, lưu chứng từ và yêu cầu cập nhật dữ liệu.

### 13.5. Thẻ tín dụng có dư nợ và giao dịch chờ

Thẻ có hạn mức 100.000.000 đồng, dư nợ đã ghi sổ 20.000.000 đồng, giao dịch cấp phép chưa clearing 5.000.000 đồng và số tiền thanh toán tối thiểu kỳ này 2.000.000 đồng. Báo cáo tín dụng có thể chỉ thể hiện dư nợ 20.000.000 đồng tại ngày chốt. Ngân hàng thẩm định cần tính nghĩa vụ trả định kỳ theo chính sách, đồng thời xét giao dịch chờ khi tính hạn mức khả dụng/phơi nhiễm. Không ghi nhận giao dịch chờ thành dư nợ đã ghi sổ nếu chưa clearing.

### 13.6. Hai khoản vay độc lập cùng số tiền

Khách hàng có hai khoản vay tại cùng tổ chức, mỗi khoản dư nợ 100.000.000 đồng, mã hợp đồng và lịch trả riêng. Dù số tiền bằng nhau, đây là hai nghĩa vụ độc lập. Nếu báo cáo lặp lại một trong hai khoản do gửi lại dữ liệu, phải xác định theo mã hợp đồng và tham chiếu nguồn trước khi tính tổng. Không gộp hai khoản hợp lệ thành một.

## 14. Tải cao, độ trễ và tính đúng dữ liệu tín dụng

Trong giờ cao điểm, ngân hàng có thể nhận nhiều hồ sơ vay, truy vấn tín dụng và cập nhật dữ liệu đồng thời cho cùng một khách hàng. Một lần truy vấn có thể bị gửi lại do timeout; nhiều khoản vay độc lập cũng có thể được mở trong cùng thời gian. Cần bảo đảm dữ liệu không bị ghép nhầm, nghĩa vụ không bị tính trùng và quyết định không dùng một bản báo cáo đã lỗi thời mà không biết.

### 14.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian gửi truy vấn và nhận phản hồi từ tổ chức thông tin tín dụng.
- Thời gian ghép định danh và liên kết bản ghi với hồ sơ khách hàng.
- Thời gian cập nhật khoản vay/thẻ nội bộ sau giải ngân, trả nợ, cơ cấu hoặc tất toán.
- Thời gian tiếp nhận và xử lý yêu cầu tra soát/điều chỉnh dữ liệu.
- Thời gian cập nhật kết quả nguồn và tính lại nghĩa vụ/DSR/hạn mức.
- Thời gian phê duyệt lại khi dữ liệu trọng yếu thay đổi.
- Thời gian phản hồi trạng thái cho khách hàng và đơn vị thẩm định.

Chỉ tiêu p95/p99 cần được xác định theo kênh, nguồn dữ liệu và loại truy vấn. Phải phân biệt thời gian ngân hàng nhận phản hồi với ngày dữ liệu mà phản hồi phản ánh. Một phản hồi nhanh nhưng có ngày chốt cũ vẫn có thể không phản ánh nghĩa vụ mới nhất.

### 14.2. Tính đúng khi nhiều truy vấn và cập nhật đồng thời

- Cùng một yêu cầu truy vấn được gửi lại phải trả cùng mã yêu cầu/kết quả hoặc liên kết đến cùng lần truy vấn; không coi retry là nhu cầu vay mới.
- Hai hồ sơ vay độc lập của cùng khách hàng vẫn có thể cần hai lần truy vấn theo chính sách; không gộp chỉ vì cùng CIF.
- Bản ghi phải được ghép đúng khách hàng và đúng vai trò người vay/đồng vay/bảo lãnh.
- Một khoản vay xuất hiện ở nhiều nguồn chỉ được tính một lần trong tổng nghĩa vụ sau khi xác minh cùng mã khoản vay.
- Hai khoản vay có mã hợp đồng riêng phải được tính riêng dù số tiền và tổ chức cho vay giống nhau.
- Cập nhật trả nợ chỉ giảm dư nợ khi giao dịch được nhận và phân bổ hợp lệ.
- Giao dịch đang chờ/đang cấp phép không được coi là đã ghi sổ hoặc đã tất toán.
- Dữ liệu thay đổi phải có phiên bản, mốc hiệu lực và nguồn; không ghi đè lịch sử dùng cho quyết định cũ.
- Khi sai lệch trọng yếu chưa rõ, trạng thái thẩm định phải thể hiện chờ xác minh/ngoại lệ; không tự chọn giá trị có lợi.
- Tính DSR, hạn mức và phơi nhiễm trên cùng mốc dữ liệu và quy tắc quy đổi tiền tệ.

### 14.3. Đối soát trong ngày và cuối ngày

Đối soát cần phát hiện truy vấn bị gửi lặp, khoản vay ghép nhầm khách hàng, dư nợ nội bộ khác nguồn, khoản trả nợ chưa phân bổ, bản ghi trùng và yêu cầu điều chỉnh quá hạn. Cuối ngày, danh sách ngoại lệ cần có mã khách hàng, mã khoản vay, nguồn, trường sai lệch, hai giá trị, ngày dữ liệu, số tiền/DPD ảnh hưởng, trạng thái xác minh, người phụ trách và quyết định bị ảnh hưởng.

Không dùng số lượng bản ghi hoặc số lượng truy vấn để suy ra số khoản vay. Không cộng dư nợ từ các bản sao cùng một nghĩa vụ. Không đóng yêu cầu tra soát chỉ vì đã gửi yêu cầu đến nguồn; cần có phản hồi hoặc trạng thái xử lý được ghi nhận theo quy trình.

## 15. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Truy vấn lịch sử tín dụng cho khách hàng cá nhân | Lưu mã truy vấn, mục đích, người thực hiện, thời điểm, nguồn và ngày dữ liệu |
| AC-02 | Truy vấn cho khách hàng doanh nghiệp | Ghép theo mã pháp nhân và thông tin đăng ký; không dùng tên thương mại làm định danh duy nhất |
| AC-03 | Báo cáo khớp mã định danh chính và các trường bổ trợ | Liên kết đúng hồ sơ khách hàng, lưu nguồn và phiên bản báo cáo |
| AC-04 | Báo cáo có mã giấy tờ cũ nhưng khách hàng đã đổi giấy tờ | Chỉ ghép sau khi có căn cứ nối giấy tờ cũ/mới; lưu lịch sử định danh |
| AC-05 | Báo cáo có khoản vay với mã định danh khác | Không tự gắn khoản vay vào khách hàng; chuyển xác minh nguồn |
| AC-06 | Nhiều hồ sơ có tên/ngày sinh tương tự | Không tự chọn bản ghi gần nhất; yêu cầu thêm dữ liệu định danh |
| AC-07 | Một khoản vay xuất hiện ở báo cáo ngoài và sao kê khách hàng | Nhận diện cùng nghĩa vụ theo mã khoản vay/hợp đồng; không cộng dư nợ hai lần |
| AC-08 | Hai khoản vay độc lập cùng số tiền tại cùng tổ chức | Tính hai nghĩa vụ riêng theo mã hợp đồng và lịch trả |
| AC-09 | Báo cáo có ngày chốt 30/11, khách hàng trả nợ ngày 10/12 | So sánh theo mốc dữ liệu; không coi chênh lệch thời gian là lỗi nguồn nếu hai giá trị đúng tại hai mốc |
| AC-10 | Khách hàng cung cấp chứng từ chuyển trả nợ nhưng khoản vay chưa phân bổ tiền | Chưa giảm dư nợ cho đến khi xác minh tiền nhận và quy tắc phân bổ |
| AC-11 | Khoản vay nội bộ đã tất toán, báo cáo ngoài còn mở | Kiểm tra gốc/lãi/phí và xác nhận đóng; tạo yêu cầu cập nhật nguồn nếu cần |
| AC-12 | Dư nợ gốc khác số tiền thanh toán kỳ này | Phân biệt đúng dư nợ, lãi/phí và khoản đến hạn; không thay thế lẫn nhau |
| AC-13 | DPD khác nhau giữa nguồn và hệ thống nội bộ | Đối chiếu ngày đến hạn, ngày phân bổ, lịch cơ cấu và ngày chốt; lưu kết luận |
| AC-14 | Khoản vay đã cơ cấu nhưng nguồn chưa cập nhật | Kiểm tra quyết định, lịch mới và ngày hiệu lực; không coi yêu cầu cơ cấu đang chờ là đã duyệt |
| AC-15 | Khoản vay đã xử lý rủi ro nhưng chưa có xác nhận miễn/tất toán | Không mặc định nghĩa vụ đã hết; xác minh số dư còn phải thu và chủ nợ hiện tại |
| AC-16 | Khách hàng phủ nhận khoản vay trên báo cáo | Xác minh định danh, vai trò và tổ chức báo cáo; đánh dấu tranh chấp nếu chưa kết luận |
| AC-17 | Khách hàng khiếu nại bản ghi DPD | Lưu mã yêu cầu, giá trị bị khiếu nại, bằng chứng và trạng thái nguồn; không tự xóa DPD |
| AC-18 | Hạn mức thẻ 100 triệu, dư nợ ghi sổ 20 triệu, giao dịch chờ 5 triệu | Tách dư nợ 20 triệu, hold 5 triệu và hạn mức khả dụng; không cộng hold thành dư nợ ghi sổ |
| AC-19 | Hạn mức thấu chi chưa sử dụng | Tính phơi nhiễm theo tỷ lệ/chính sách; không ghi nhận thành dư nợ đã giải ngân |
| AC-20 | Khách hàng là người bảo lãnh cho khoản vay khác | Ghi nhận vai trò và nghĩa vụ tiềm ẩn theo chính sách; không coi tự động là khoản vay chính |
| AC-21 | Khách hàng là đồng vay | Phân bổ nghĩa vụ theo hợp đồng/chính sách; không cộng trùng toàn bộ cùng nghĩa vụ cho từng người |
| AC-22 | Có khoản vay ngoại tệ khi tính DSR bằng VND | Quy đổi theo tỷ giá và ngày áp dụng đã quy định; lưu đồng tiền gốc và số tiền quy đổi |
| AC-23 | Báo cáo thiếu khoản vay khách hàng khai báo | Kiểm tra phạm vi truy vấn, nguồn báo cáo, ngày cập nhật và chứng từ; không kết luận khoản vay không tồn tại chỉ từ việc thiếu bản ghi |
| AC-24 | Cùng mã yêu cầu tra soát được gửi lại do timeout | Trả mã yêu cầu cũ và trạng thái hiện tại; không tạo yêu cầu nguồn trùng |
| AC-25 | Khách hàng bổ sung chứng từ cho yêu cầu đang mở | Gắn vào yêu cầu gốc, lưu nguồn/thời điểm/phiên bản; không tạo yêu cầu độc lập nếu chỉ bổ sung |
| AC-26 | Khách hàng khiếu nại trường khác trên cùng bản ghi | Tạo nhánh/yêu cầu có phạm vi riêng; giữ lịch sử và trạng thái từng nội dung |
| AC-27 | Nguồn xác nhận đã tiếp nhận yêu cầu sửa dữ liệu | Trạng thái là đã tiếp nhận/chờ xử lý; chưa đánh dấu dữ liệu đã được sửa |
| AC-28 | Nguồn xác nhận điều chỉnh bản ghi | Lưu phản hồi, phiên bản trước/sau, thời điểm hiệu lực và cập nhật hồ sơ thẩm định |
| AC-29 | Dữ liệu xác minh làm DSR vượt ngưỡng chính sách | Tính lại nghĩa vụ và trình cấp có thẩm quyền; không giữ nguyên hạn mức cũ mà thiếu quyết định |
| AC-30 | Xác minh khoản nợ bị gắn nhầm người | Loại khỏi nghĩa vụ hiện tại của khách hàng sau khi có căn cứ; giữ lịch sử tranh chấp và kết quả nguồn |
| AC-31 | Sai lệch trọng yếu chưa được giải quyết | Đánh dấu chờ xác minh/ngoại lệ; không tự chọn giá trị thấp hơn để phê duyệt |
| AC-32 | Sai lệch không trọng yếu đã được xác định nguyên nhân | Lưu giải trình và tiếp tục theo chính sách; không làm sai tổng nghĩa vụ |
| AC-33 | Nhân viên không có quyền truy vấn báo cáo | Chặn truy vấn và ghi nhận kiểm soát truy cập |
| AC-34 | Người dùng xuất báo cáo tín dụng | Ghi nhật ký người dùng, hồ sơ, thời điểm và mục đích; giới hạn chia sẻ |
| AC-35 | Thay đổi dữ liệu sau khi quyết định tín dụng đã ban hành | Giữ bản quyết định/dữ liệu cũ, tạo phiên bản đánh giá mới và trình phê duyệt lại nếu trọng yếu |
| AC-36 | Phê duyệt hạn mức nhưng chưa giải ngân | Dư nợ gốc vẫn bằng 0; hạn mức cam kết được theo dõi riêng |
| AC-37 | Giải ngân 300.000.000 đồng sau khi đủ điều kiện | Ghi Nợ dư nợ cho vay 300.000.000 và Có tài khoản nhận 300.000.000; lưu mã giải ngân |
| AC-38 | Khách hàng trả nợ được ghi nhận và phân bổ hợp lệ | Giảm đúng dư nợ gốc/lãi theo phân bổ; lưu mã thanh toán và ngày giá trị |
| AC-39 | Cùng truy vấn tín dụng bị gửi lại nhiều lần khi tải cao | Nhận diện cùng yêu cầu; không coi retry là nhiều nhu cầu vay; p95/p99 theo mục tiêu |
| AC-40 | Hai hồ sơ vay độc lập cùng khách hàng được xử lý đồng thời | Giữ hai mã hồ sơ; tổng nghĩa vụ và hạn mức được tính nhất quán, không gộp sai |
| AC-41 | Cuối ngày còn bản ghi tín dụng chưa khớp | Có mã khách hàng/khoản vay, nguồn, hai giá trị, ngày dữ liệu, tác động, trạng thái và người phụ trách |
| AC-42 | Đóng yêu cầu tra soát dữ liệu tín dụng | Có kết quả nguồn hoặc căn cứ kết luận, bằng chứng, người xử lý và lịch sử phản hồi |

### Checklist dữ liệu cần có cho thẩm định và xử lý sai lệch

- Mã khách hàng/CIF, mã định danh, lịch sử giấy tờ cũ/mới và mã pháp nhân nếu là doanh nghiệp.
- Mã truy vấn, mục đích, người thực hiện, nguồn dữ liệu, thời điểm truy vấn và ngày chốt dữ liệu.
- Mã khoản vay/hợp đồng, tổ chức cho vay, loại sản phẩm, vai trò người vay/đồng vay/bảo lãnh.
- Dư nợ gốc, lãi/phí, hạn mức, phần đã sử dụng/chưa sử dụng và đồng tiền.
- Lịch trả nợ, ngày đến hạn, số tiền kỳ, ngày thanh toán/phân bổ và DPD.
- Trạng thái khoản vay, cơ cấu, xử lý rủi ro, tất toán và ngày hiệu lực.
- Mã giao dịch thu nợ, bút toán Nợ/Có, tài khoản nhận và số dư trước/sau nếu thuộc dữ liệu nội bộ.
- Trường sai lệch, giá trị từng nguồn, mốc thời gian, mức độ trọng yếu và nguyên nhân dự kiến.
- Chứng từ khách hàng, xác nhận tổ chức cho vay, phản hồi tổ chức thông tin tín dụng và phiên bản trước/sau.
- Tổng nghĩa vụ, DSR, phơi nhiễm, hạn mức đề xuất, điều kiện và cấp phê duyệt.
- Mã yêu cầu tra soát, trạng thái, người phụ trách, thời hạn và bằng chứng đóng.
- Quyết định tín dụng đã ban hành, phiên bản dữ liệu sử dụng và quyết định sửa đổi nếu có.

Khi các dữ liệu này được liên kết đầy đủ, ngân hàng có thể phân biệt một khoản nợ thực tế với bản ghi trùng hoặc bản ghi gắn nhầm người, tính đúng nghĩa vụ trả nợ và hạn mức tại cùng mốc dữ liệu, đồng thời giải thích vì sao một chênh lệch được chấp nhận, cần tra soát hay phải chuyển cấp phê duyệt. Việc gửi lại cùng yêu cầu tra soát không tạo thêm khoản nợ hoặc truy vấn độc lập; hai khoản vay và hai yêu cầu tín dụng độc lập vẫn được quản lý riêng theo mã, nghĩa vụ và quyết định tương ứng.
