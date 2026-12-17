# Thanh toán hóa đơn đã được thu ở một kênh khác

## 1. Bản chất nghiệp vụ

Thanh toán hóa đơn đã được thu ở một kênh khác là tình huống khách hàng đã nộp tiền hoặc bị trừ tiền tại một điểm thu, ví điện tử, ngân hàng khác, đại lý hoặc kênh thanh toán được ủy quyền; sau đó thông tin thu tiền được chuyển đến ngân hàng hoặc đơn vị thu hộ để xác nhận hóa đơn, cập nhật nghĩa vụ với nhà cung cấp dịch vụ và quyết toán tiền.

Trong nghiệp vụ này phải tách ba sự kiện:

1. **Thu tiền tại kênh nguồn:** khách hàng giao tiền mặt, bị trừ ví/thẻ/tài khoản hoặc hoàn tất một phương thức thanh toán tại kênh đã chọn.
2. **Xác nhận thanh toán hóa đơn:** hệ thống thu hộ/biller xác nhận khoản thu được gắn đúng hóa đơn và làm giảm số tiền khách hàng còn phải trả theo quy tắc hợp đồng.
3. **Quyết toán tiền giữa các bên:** kênh thu, ngân hàng/đơn vị trung gian và nhà cung cấp dịch vụ chuyển giao số tiền đã thu theo lịch và điều khoản.

Ba sự kiện có thể xảy ra gần nhau nhưng không nhất thiết đồng thời. Một hóa đơn có thể đã được xác nhận thanh toán trong khi tiền vẫn đang chờ đối soát/quyết toán từ đại lý. Ngược lại, ngân hàng có thể đã nhận được một khoản tiền tổng hợp nhưng chưa đủ dữ liệu để gắn khoản đó vào đúng hóa đơn.

Điểm quan trọng là **không thu hoặc ghi Nợ khách hàng lần thứ hai chỉ vì một kênh khác đã thu tiền**. Ngân hàng cần xác minh khoản thu nguồn và căn cứ xác nhận hóa đơn trước khi thực hiện một bút toán hoặc lệnh thanh toán mới. Việc cập nhật hóa đơn đã thanh toán không đồng nghĩa phải tạo thêm một khoản thu từ tài khoản ngân hàng của khách hàng.

Các tên tổ chức, mã giao dịch, số tiền và thời điểm trong bài là ví dụ minh họa. Điểm xác định hóa đơn được coi là đã thanh toán phải theo hợp đồng giữa nhà cung cấp dịch vụ, đơn vị thu hộ và kênh thu.

## 2. Các bên tham gia và trách nhiệm

Một luồng thanh toán hóa đơn qua kênh khác có thể có các bên:

| Bên tham gia | Vai trò và trách nhiệm |
|---|---|
| Khách hàng/người nộp tiền | Cung cấp mã hóa đơn, mã khách hàng và số tiền; thực hiện thanh toán tại kênh |
| Nhà cung cấp dịch vụ (biller) | Phát hành hóa đơn, xác định số tiền phải thu, xác nhận thanh toán và quản lý số dư công nợ |
| Kênh thu tiền | Điểm bán lẻ, đại lý, ví điện tử, ngân hàng khác, cổng thanh toán hoặc kênh được ủy quyền |
| Đơn vị tổng hợp/đối tác thu hộ | Nhận dữ liệu thu, tổng hợp giao dịch, chuyển thông tin và tiền theo hợp đồng |
| Ngân hàng | Tiếp nhận dữ liệu, xác minh, cập nhật trạng thái, quản lý khoản phải thu/phải trả và/hoặc thực hiện quyết toán |
| Ngân hàng của khách hàng | Có thể là nơi giữ tài khoản bị trừ tiền; không nhất thiết là ngân hàng đang nhận dữ liệu hóa đơn |
| Ngân hàng nhận tiền của biller | Nhận khoản quyết toán vào tài khoản của nhà cung cấp dịch vụ |

Một tổ chức có thể đảm nhiệm nhiều vai trò. Ví dụ, ngân hàng vừa là kênh thu, vừa là đơn vị tổng hợp và quyết toán. Hồ sơ phải xác định rõ ngân hàng đang làm vai trò nào trong giao dịch cụ thể để không ghi nhận sai dòng tiền.

### 2.1. Vai trò của ngân hàng khi không trực tiếp thu tiền khách hàng

Nếu khách hàng đã trả tại đại lý hoặc ví điện tử:

- Ngân hàng có thể chỉ nhận thông báo thu tiền và cập nhật trạng thái hóa đơn.
- Ngân hàng có thể nhận dữ liệu thu và đứng giữa để quyết toán tiền cho biller.
- Ngân hàng có thể nhận một khoản tiền tổng hợp từ đối tác rồi phân bổ cho nhiều hóa đơn.
- Ngân hàng có thể chỉ cung cấp kênh tra cứu/trạng thái, còn tiền đi trực tiếp từ kênh thu đến biller.

Phải xác định mô hình hợp đồng và dòng tiền thực tế. Không mặc định ngân hàng luôn nhận tiền khách hàng hoặc luôn phải ghi Nợ tài khoản thanh toán của khách hàng.

### 2.2. Phân biệt thu hộ với thanh toán bằng tài khoản ngân hàng

Nếu khách hàng trả tiền mặt tại cửa hàng, nguồn tiền là khoản thu tại cửa hàng/đại lý. Nếu khách hàng thanh toán bằng ví, nguồn tiền là giao dịch ghi Nợ ví hoặc phương tiện thanh toán của ví. Nếu khách hàng thanh toán từ tài khoản ngân hàng, nguồn tiền là bút toán ghi Nợ tài khoản đó.

Khi ngân hàng nhận dữ liệu xác nhận từ một kênh khác, không được tạo thêm giao dịch ghi Nợ trên tài khoản ngân hàng của khách hàng, trừ khi khách hàng đã đưa ra một chỉ thị thanh toán mới và khoản thu trước đó chưa được xác nhận hoặc được xử lý theo quy tắc cho phép.

## 3. Cấu trúc dữ liệu của khoản thu từ kênh khác

### 3.1. Thông tin hóa đơn

Để gắn khoản thu vào đúng nghĩa vụ, cần có:

- Mã nhà cung cấp dịch vụ/biller.
- Mã khách hàng hoặc mã hợp đồng dịch vụ.
- Mã hóa đơn/kỳ hóa đơn.
- Loại dịch vụ: điện, nước, viễn thông, học phí, phí bảo hiểm hoặc dịch vụ khác.
- Số tiền phải trả tại thời điểm thu.
- Số tiền đã thanh toán trước đó.
- Số tiền còn phải trả.
- Ngày phát hành, ngày đến hạn và trạng thái hóa đơn.
- Quy tắc cho phép thanh toán một phần, thanh toán thừa hoặc thanh toán nhiều lần.
- Mã tham chiếu do biller cung cấp.

Không dùng riêng tên khách hàng hoặc số điện thoại để xác định hóa đơn nếu biller có mã hóa đơn/mã khách hàng chuyên biệt. Một khách hàng có thể có nhiều hợp đồng hoặc nhiều hóa đơn cùng kỳ.

### 3.2. Thông tin sự kiện thu tiền

Mỗi khoản thu ở kênh ngoài cần có:

| Trường | Ý nghĩa |
|---|---|
| Mã giao dịch kênh nguồn | Định danh duy nhất giao dịch thu tại điểm thu/ví/ngân hàng khác |
| Mã đối tác/kênh thu | Xác định tổ chức đã thu tiền |
| Mã hóa đơn | Hóa đơn được thanh toán |
| Mã khách hàng | Chủ thể có nghĩa vụ thanh toán |
| Số tiền thu | Số tiền khách hàng đã nộp/bị trừ |
| Loại tiền | Loại tiền thu |
| Phí kênh | Phí do kênh thu riêng hoặc khấu trừ |
| Thời điểm thu | Timestamp và múi giờ tại kênh nguồn |
| Phương thức thu | Tiền mặt, ví, thẻ, tài khoản hoặc phương thức khác |
| Trạng thái thu | Đã thu, chờ xác nhận, thất bại, hoàn hoặc đảo |
| Mã biên nhận | Bằng chứng khách hàng nhận được |
| Mã lô/batch | Liên kết khoản thu với tệp tổng hợp nếu gửi theo lô |
| Chữ ký/checksum | Cơ chế xác thực dữ liệu theo thỏa thuận tích hợp |

Mã giao dịch nguồn phải được lưu nguyên vẹn. Nếu đối tác gửi lại cùng giao dịch do timeout, ngân hàng cần nhận diện đó là cùng một sự kiện thu.

### 3.3. Thông tin xác nhận từ biller

Kết quả xác nhận hóa đơn nên có:

- Mã yêu cầu xác nhận.
- Mã hóa đơn và mã khách hàng.
- Số tiền được chấp nhận thanh toán.
- Số tiền còn phải trả sau khoản thu.
- Trạng thái hóa đơn trước và sau.
- Thời điểm biller ghi nhận.
- Mã xác nhận từ biller.
- Lý do từ chối hoặc điều chỉnh nếu có.

Một biên nhận của đại lý chứng minh kênh đã thu tiền theo thông tin hiển thị trên biên nhận; nó không tự chứng minh biller đã cập nhật hóa đơn. Cần có phản hồi xác nhận của biller hoặc căn cứ hợp đồng quy định thời điểm khoản thu có hiệu lực.

## 4. Ba trạng thái độc lập cần quản lý

Không nên dùng một trạng thái chung “thành công” cho cả thu tiền, thanh toán hóa đơn và quyết toán. Cần tách ít nhất ba trục:

### 4.1. Trạng thái thu tiền tại kênh nguồn

| Trạng thái | Ý nghĩa |
|---|---|
| Khởi tạo | Khách hàng bắt đầu thanh toán |
| Đang xử lý | Kênh đang xác thực hoặc chờ kết quả phương tiện thanh toán |
| Đã thu/đã trừ tiền | Kênh đã xác nhận thu tiền theo quy tắc của mình |
| Chờ xác nhận | Chưa có kết quả cuối từ phương tiện thanh toán hoặc đối tác |
| Thất bại | Kênh xác nhận không thu được tiền |
| Đã đảo/hoàn | Khoản thu đã được hoàn hoặc đảo theo căn cứ |

### 4.2. Trạng thái hóa đơn tại biller

| Trạng thái | Ý nghĩa |
|---|---|
| Chưa thanh toán | Chưa có khoản thanh toán được biller công nhận |
| Thanh toán một phần | Đã ghi nhận một phần, còn số dư phải trả |
| Đã thanh toán | Nghĩa vụ của hóa đơn đã được thanh toán đủ theo quy tắc |
| Quá hạn | Đã quá hạn và vẫn còn số dư phải trả |
| Chờ xác nhận | Biller chưa xác định được khoản thu |
| Đã điều chỉnh | Hóa đơn hoặc khoản thu được điều chỉnh theo căn cứ |
| Đã hoàn/đảo | Khoản thanh toán bị hoàn hoặc đảo; công nợ được cập nhật lại theo quy tắc |

### 4.3. Trạng thái quyết toán giữa các bên

| Trạng thái | Ý nghĩa |
|---|---|
| Chờ đối soát | Có dữ liệu thu nhưng chưa khớp với báo cáo/tiền |
| Đã xác nhận phải trả | Đã xác định nghĩa vụ thanh toán cho biller |
| Chờ nhận tiền đối tác | Ngân hàng chưa nhận đủ tiền từ kênh thu |
| Đã nhận tiền | Tiền đã vào tài khoản thanh toán của bên nhận theo mô hình |
| Chờ chuyển biller | Ngân hàng đã có nghĩa vụ phải trả nhưng chưa chuyển |
| Đã quyết toán | Tiền đã chuyển/được ghi nhận quyết toán theo hợp đồng |
| Thiếu/thừa tiền | Giá trị thực nhận khác dữ liệu thu |
| Đang tra soát | Chưa xác định được khoản chênh lệch hoặc trạng thái |

### 4.4. Vì sao phải tách trạng thái?

Ví dụ đại lý thu tiền mặt 2.450.000 đồng và gửi xác nhận hợp lệ. Theo hợp đồng, biller công nhận hóa đơn đã thanh toán ngay khi hệ thống thu hộ chấp nhận sự kiện thu. Khi đó:

- Trạng thái thu tại đại lý: đã thu.
- Trạng thái hóa đơn: đã thanh toán.
- Trạng thái quyết toán tiền từ đại lý về ngân hàng: chờ nhận tiền.

Không được đổi hóa đơn về chưa thanh toán chỉ vì tiền chưa vào tài khoản quyết toán, nếu hợp đồng đã xác định đại lý chịu trách nhiệm thanh toán và biller công nhận sự kiện thu. Ngược lại, nếu hợp đồng quy định chỉ khi nhận tiền/đối soát mới công nhận, trạng thái hóa đơn phải phản ánh đúng quy tắc đó.

## 5. Xác định thời điểm hóa đơn được coi là đã thanh toán

Đây là quy tắc quan trọng nhất khi nhận khoản thu từ kênh khác. Điểm hiệu lực có thể khác nhau theo hợp đồng và loại kênh.

### 5.1. Công nhận tại thời điểm kênh thu xác nhận

Nếu đại lý được ủy quyền thu và xác nhận thanh toán có hiệu lực ngay khi chấp nhận giao dịch:

- Biller giảm công nợ tại thời điểm xác nhận.
- Ngân hàng/đơn vị thu hộ lưu bằng chứng xác nhận.
- Khoản tiền có thể vẫn đang chờ đại lý chuyển về.
- Rủi ro thiếu tiền từ đại lý được quản lý như khoản phải thu/đối tác phải quyết toán.

Hợp đồng cần nêu rõ kênh nào được quyền xác nhận, loại giao dịch nào được công nhận, giới hạn giá trị và cách xử lý khi đại lý không chuyển tiền.

### 5.2. Công nhận khi ngân hàng/đơn vị thu hộ xác nhận

Trong một số mô hình, kênh ngoài chỉ gửi yêu cầu thu; ngân hàng hoặc aggregator kiểm tra dữ liệu và gửi xác nhận cuối cho biller. Hóa đơn chỉ được coi là đã thanh toán khi có mã xác nhận cuối từ hệ thống thu hộ.

Biên nhận “đã tiếp nhận yêu cầu” tại điểm thu chưa đủ để khẳng định hóa đơn đã thanh toán. Khách hàng cần nhận trạng thái rõ ràng là đang xử lý hoặc đã thành công.

### 5.3. Công nhận khi biller xác nhận

Nếu biller là bên duy nhất có quyền xác nhận nghĩa vụ đã giảm, ngân hàng phải chờ phản hồi biller trước khi thông báo đã thanh toán. Trong thời gian chờ:

- Tiền có thể đã thu tại kênh nguồn.
- Hồ sơ thu hộ ở trạng thái đã thu/chờ biller xác nhận.
- Không được yêu cầu khách hàng trả lần hai chỉ vì phản hồi chậm.
- Cần cơ chế tra cứu và chống thu trùng trong khoảng chờ.

### 5.4. Công nhận theo quyết toán tiền

Một số hợp đồng quy định biller chỉ ghi nhận khi nhận được tiền hoặc báo cáo quyết toán đã đối soát. Nếu vậy, trạng thái “đã thu tại kênh” không tự đồng nghĩa hóa đơn đã thanh toán. Ngân hàng phải thông báo đúng trạng thái và có trách nhiệm theo dõi việc chuyển tiền.

### 5.5. Cấu hình điểm hiệu lực theo kênh/biller

Mỗi biller hoặc kênh cần cấu hình:

- Sự kiện nào làm phát sinh hiệu lực thanh toán.
- Ai có thẩm quyền xác nhận sự kiện đó.
- Bằng chứng nào được coi là đủ.
- Có cần chờ quyết toán tiền không.
- Nếu kênh thu đã báo thành công nhưng biller từ chối, ai chịu trách nhiệm hoàn tiền.
- Thời hạn đồng bộ trạng thái và cách xử lý sự cố.

Không dùng một quy tắc chung cho mọi biller nếu hợp đồng khác nhau.

## 6. Kiểm tra trước khi ghi nhận khoản thu từ kênh khác

### 6.1. Xác định đúng hóa đơn

Ngân hàng/đơn vị thu hộ cần đối chiếu:

- Mã biller.
- Mã khách hàng.
- Mã hóa đơn/kỳ hóa đơn.
- Số tiền phải trả tại thời điểm thu.
- Số tiền đã thu trước đó.
- Số tiền còn phải trả.
- Trạng thái hóa đơn mới nhất.
- Quy tắc thanh toán một phần/thanh toán thừa.

Không gắn khoản thu chỉ dựa vào số tiền trùng. Hai khách hàng có thể có cùng số tiền hóa đơn; một khách hàng có thể có nhiều hóa đơn cùng giá trị.

### 6.2. Xác thực kênh thu

Phải xác định kênh có được biller ủy quyền và dữ liệu gửi đến có hợp lệ:

- Mã đối tác/kênh thu đang hoạt động.
- Chữ ký, token, chứng thư hoặc cơ chế xác thực theo thỏa thuận.
- Mã giao dịch nguồn duy nhất.
- Thời điểm thu và múi giờ hợp lệ.
- Số tiền và loại tiền nằm trong giới hạn.
- Trạng thái thu là đã thu, không phải đang chờ/thất bại.
- Không có thông báo đảo/hoàn trước đó.

Một bản ghi được tải lên từ đối tác không tự động là bằng chứng đã thu tiền nếu chưa xác thực nguồn và tính toàn vẹn.

### 6.3. Kiểm tra hóa đơn đã được thanh toán trước đó chưa

Trước khi ghi nhận khoản thu:

- Tra cứu trạng thái hóa đơn mới nhất từ biller.
- Kiểm tra các khoản thu đã nhận từ mọi kênh.
- Kiểm tra giao dịch đang chờ xác nhận.
- Kiểm tra khoản thanh toán một phần và số dư còn lại.
- Kiểm tra sự kiện hoàn/đảo đã làm mở lại nghĩa vụ hay chưa.

Nếu hóa đơn đã thanh toán đủ, khoản thu mới không được tự động ghi nhận như một lần thanh toán bình thường. Cần xác định đây là retry của sự kiện cũ hay một khoản thu mới có thể tạo thanh toán thừa.

### 6.4. Kiểm tra số tiền

Nếu hóa đơn phải trả 2.450.000 đồng:

- Thu đúng 2.450.000 đồng: có thể thanh toán đủ nếu hóa đơn và kênh cho phép.
- Thu 1.500.000 đồng: chỉ chấp nhận nếu biller cho phép thanh toán một phần.
- Thu 2.500.000 đồng: phần vượt 50.000 đồng phải được xử lý theo quy tắc thanh toán thừa, không tự giữ lại.
- Thu 2.400.000 đồng: còn thiếu 50.000 đồng; không đánh dấu đã thanh toán đủ nếu biller không có quy tắc miễn/điều chỉnh.

Mọi so sánh phải dùng cùng loại tiền và cùng phiên bản số tiền phải thu tại thời điểm chấp nhận.

## 7. Không ghi Nợ khách hàng lần thứ hai

### 7.1. Trường hợp đã thu tiền mặt tại đại lý

Khách hàng đã nộp 2.450.000 đồng tại điểm thu được ủy quyền. Đại lý cấp biên nhận và gửi sự kiện thu đến ngân hàng/đơn vị thu hộ.

Khi ngân hàng nhận và xác thực sự kiện:

- Không ghi Nợ tài khoản thanh toán của khách hàng.
- Không yêu cầu khách hàng chuyển thêm 2.450.000 đồng.
- Gắn khoản thu vào đúng hóa đơn.
- Cập nhật trạng thái theo điểm hiệu lực trong hợp đồng.
- Theo dõi khoản phải thu từ đại lý và khoản phải trả biller nếu ngân hàng tham gia dòng tiền.

Tiền mặt đã được đại lý thu. Ghi Nợ tài khoản ngân hàng của khách hàng thêm lần nữa sẽ làm khách hàng trả hai lần.

### 7.2. Trường hợp đã bị trừ ví hoặc thẻ

Nếu ví điện tử/thẻ đã xác nhận giao dịch thu thành công:

- Sử dụng mã giao dịch của ví/thẻ để đối chiếu.
- Xác định số tiền đã capture/settle theo quy tắc phương tiện thanh toán.
- Không tạo thêm lệnh ghi Nợ trên tài khoản thanh toán tại ngân hàng chỉ để cập nhật hóa đơn.
- Nếu giao dịch thẻ mới chỉ được cấp phép giữ chỗ nhưng chưa capture, trạng thái thu cần phản ánh đúng và theo dõi đến kết quả cuối.

Một thông báo “đã cấp phép” trên thẻ có thể chỉ làm giảm khả dụng, chưa phải khoản thu cuối. Không kết luận hóa đơn đã thanh toán nếu hợp đồng yêu cầu giao dịch đã capture hoặc có xác nhận thu cuối.

### 7.3. Trường hợp đã thanh toán qua ngân hàng khác

Nếu khách hàng đã chuyển tiền từ ngân hàng khác đến kênh thu/biller:

- Dùng mã giao dịch liên ngân hàng và dữ liệu biller để xác minh.
- Không ghi Nợ tài khoản tại ngân hàng đang tiếp nhận thông tin.
- Phân biệt lệnh chuyển đã ghi Nợ với việc biller đã nhận/ghi Có.
- Nếu tiền đang trên đường, không yêu cầu khách hàng trả lần nữa trước khi tra soát.

### 7.4. Trường hợp ngân hàng chỉ nhận file xác nhận

Nếu ngân hàng nhận file từ đại lý, file là nguồn dữ liệu để đối chiếu; nó không phải chỉ thị ghi Nợ tài khoản khách hàng. Tùy mô hình hợp đồng, ngân hàng có thể tạo khoản phải thu đối tác, khoản phải trả biller hoặc chỉ cập nhật thông tin. Không tự tạo bút toán trên tài khoản khách hàng vì tên khách hàng và số tiền xuất hiện trong file.

## 8. Đối chiếu dữ liệu thu với hóa đơn

### 8.1. Khóa đối chiếu

Một khóa đối chiếu thường gồm:

~~~text
Biller ID
+ Customer/Contract Reference
+ Invoice ID hoặc Billing Period
+ Source Channel
+ Source Transaction ID
~~~

Khóa cụ thể phụ thuộc biller. Mã hóa đơn xác định nghĩa vụ; mã giao dịch nguồn xác định sự kiện thu. Cần lưu cả hai để phân biệt cùng hóa đơn được thanh toán nhiều lần với cùng một giao dịch bị gửi lại.

### 8.2. Đối chiếu chính xác và sai khác

| Dữ kiện | Cách xử lý |
|---|---|
| Đúng biller, khách hàng, hóa đơn, số tiền và mã thu | Có thể tự động đối chiếu nếu trạng thái và chữ ký hợp lệ |
| Đúng hóa đơn nhưng số tiền thấp hơn | Kiểm tra quy tắc thanh toán một phần |
| Đúng hóa đơn nhưng số tiền cao hơn | Đưa phần vượt vào quy trình thanh toán thừa |
| Mã hóa đơn không tồn tại | Từ chối/chờ xác minh; không tự gắn sang hóa đơn gần giống |
| Hóa đơn đã thanh toán đủ | Kiểm tra retry hoặc thu trùng |
| Mã giao dịch nguồn đã tồn tại | Trả kết quả sự kiện gốc, không tạo khoản thu mới |
| Đúng số tiền nhưng sai mã khách hàng | Không tự động đối chiếu |
| Đúng hóa đơn nhưng kênh không được ủy quyền | Không ghi nhận thanh toán có hiệu lực nếu thiếu căn cứ |

### 8.3. Đối chiếu tự động và xử lý thủ công

Chỉ tự động ghi nhận khi dữ liệu đạt đủ điều kiện xác định. Các trường hợp thiếu mã, sai khác tên, sai kỳ hóa đơn hoặc chênh lệch tiền cần đưa vào hàng chờ ngoại lệ.

Người xử lý thủ công phải có quyền phù hợp, căn cứ xác minh và dấu vết phê duyệt. Không tự sửa mã hóa đơn trong dữ liệu nguồn để làm cho bản ghi khớp.

## 9. Thanh toán một phần, thanh toán thừa và nhiều khoản thu

### 9.1. Thanh toán một phần

Nếu biller cho phép thanh toán một phần, mỗi khoản thu làm giảm số dư hóa đơn:

~~~text
Số dư còn phải trả
= Số tiền hóa đơn
  - tổng các khoản thu đã được biller công nhận
  + khoản đảo/hoàn làm tăng lại nghĩa vụ
~~~

Ví dụ hóa đơn 2.450.000 đồng:

- Kênh A thu 1.500.000 đồng và được xác nhận.
- Số dư còn phải trả là 950.000 đồng.
- Kênh B thu tiếp 950.000 đồng và được xác nhận.
- Hóa đơn chuyển sang đã thanh toán đủ.

Không được coi lần thu đầu là thất bại chỉ vì hóa đơn chưa được thanh toán hết. Cần lưu từng khoản thu và số dư còn lại sau mỗi lần.

### 9.2. Thanh toán thừa

Nếu hóa đơn còn 950.000 đồng nhưng kênh thu 1.000.000 đồng:

- Phần 950.000 đồng có thể được dùng để thanh toán hóa đơn.
- Phần vượt 50.000 đồng phải được xử lý theo chính sách biller: ghi có vào tài khoản khách hàng, chuyển thành số dư trả trước, hoàn tiền hoặc đưa vào tra soát.
- Không tự ghi nhận toàn bộ 1.000.000 đồng là tiền đã thu cho hóa đơn nếu hóa đơn chỉ cần 950.000 đồng.

Ngân hàng không tự quyết định giữ phần tiền thừa nếu hợp đồng không quy định. Phải có trạng thái và chủ thể chịu trách nhiệm xử lý.

### 9.3. Nhiều hóa đơn của cùng khách hàng

Một khách hàng có thể có hóa đơn điện, nước và internet cùng kỳ. Mỗi hóa đơn có mã nghĩa vụ riêng. Không phân bổ một khoản thu vào hóa đơn khác chỉ vì cùng mã khách hàng hoặc cùng số tiền.

Nếu kênh thu cho phép một giao dịch thanh toán nhiều hóa đơn, dữ liệu phải thể hiện phân bổ theo từng hóa đơn và tổng phân bổ phải khớp số tiền đã thu.

### 9.4. Hóa đơn được điều chỉnh sau khi thu

Nếu biller điều chỉnh số tiền hóa đơn sau khi khách hàng đã thanh toán, phải lưu:

- Số tiền trước điều chỉnh.
- Số tiền sau điều chỉnh.
- Thời điểm và lý do điều chỉnh.
- Khoản thu đã được công nhận.
- Số dư còn phải trả hoặc số tiền thừa.
- Quy tắc hoàn/ghi có hoặc chuyển sang hóa đơn khác nếu được phép.

Không sửa ngược số tiền lệnh gốc hoặc xóa khoản thu đã phát sinh để làm cho hóa đơn khớp với giá trị mới.

## 10. Phí thu tại kênh khác

### 10.1. Phân biệt tiền hóa đơn và phí kênh

Khách hàng có thể trả:

- Tiền hóa đơn cho biller.
- Phí dịch vụ tại điểm thu.
- Phí thanh toán do ngân hàng/đơn vị thu hộ thu.
- Phí phương tiện thanh toán như ví/thẻ nếu có.

Biên nhận cần chỉ rõ khoản nào làm giảm công nợ hóa đơn và khoản nào là phí. Nếu khách hàng nộp tổng 2.455.000 đồng, trong đó 2.450.000 đồng là tiền hóa đơn và 5.000 đồng là phí đại lý, biller chỉ được ghi nhận 2.450.000 đồng trừ khi hợp đồng quy định khác.

### 10.2. Bên chịu phí

Phải xác định ai chịu phí theo hợp đồng:

- Khách hàng chịu phí riêng.
- Doanh nghiệp/biller chịu phí.
- Đại lý chịu phí hoặc được hưởng hoa hồng.
- Ngân hàng và đối tác chia sẻ phí.

Không tự trừ phí đại lý vào tiền chuyển cho biller nếu thỏa thuận yêu cầu biller nhận đủ số tiền hóa đơn. Nếu biller chịu phí, cần hạch toán khoản phải thu/phải trả phí riêng.

### 10.3. Phí đã thu tại kênh nhưng không có trong file

Nếu khách hàng có biên nhận tổng tiền gồm phí nhưng file đối tác chỉ gửi tiền hóa đơn:

- Đối chiếu biên nhận và cấu trúc dữ liệu của đối tác.
- Xác định phí đã được thu riêng hay khấu trừ.
- Không cộng phí vào số tiền hóa đơn.
- Không ghi Nợ thêm phí vào tài khoản khách hàng.
- Yêu cầu đối tác bổ sung dữ liệu phí nếu cần đối soát.

## 11. Dòng tiền và bút toán theo mô hình tham gia

Bút toán phụ thuộc ngân hàng có thực sự nhận/giữ tiền hay chỉ nhận dữ liệu xác nhận. Cần chọn mô hình đúng với hợp đồng và tài khoản thanh toán thực tế.

### 11.1. Ngân hàng đứng giữa nhận tiền từ đại lý và trả biller

Giả sử đại lý đã thu tiền khách hàng, ngân hàng được ủy quyền xác nhận khoản thu và có nghĩa vụ thanh toán lại cho biller. Khi khoản thu được chấp nhận theo hợp đồng:

~~~text
Nợ  Phải thu đại lý/đối tác thu hộ
Có  Phải trả nhà cung cấp dịch vụ (biller)
~~~

Ý nghĩa:

- Đại lý có nghĩa vụ chuyển tiền cho ngân hàng theo số đã báo thu.
- Ngân hàng có nghĩa vụ trả biller theo số tiền đã công nhận.
- Hóa đơn có thể được ghi nhận đã thanh toán ngay tại thời điểm chấp nhận nếu hợp đồng quy định.
- Tài khoản tiền gửi của khách hàng không bị ghi Nợ tại ngân hàng.

Khi ngân hàng nhận được tiền từ đại lý:

~~~text
Nợ  Tài khoản thanh toán/clearing nhận tiền
Có  Phải thu đại lý/đối tác thu hộ
~~~

Khi ngân hàng chuyển tiền cho biller:

~~~text
Nợ  Phải trả nhà cung cấp dịch vụ
Có  Tài khoản thanh toán/clearing chi tiền
~~~

Tài khoản kế toán cụ thể tùy sơ đồ tài khoản và cách ngân hàng ghi nhận nghĩa vụ. Bút toán chỉ phản ánh mô hình ngân hàng có vai trò trung gian tài chính; không áp dụng nếu tiền đi trực tiếp giữa đại lý và biller.

### 11.2. Ngân hàng chỉ truyền dữ liệu, tiền đi trực tiếp

Nếu đại lý chuyển tiền trực tiếp cho biller và ngân hàng chỉ truyền sự kiện thu/đối chiếu:

- Ngân hàng không ghi nhận phải thu đại lý nếu không có quyền đòi tiền.
- Ngân hàng không ghi nhận phải trả biller nếu không có nghĩa vụ thanh toán.
- Không phát sinh bút toán tiền gốc trên tài khoản khách hàng.
- Có thể phát sinh doanh thu phí dịch vụ theo hợp đồng, được hạch toán riêng.

Không tạo bút toán phải thu/phải trả giả chỉ để phản ánh trạng thái hóa đơn.

### 11.3. Ngân hàng nhận tiền tổng hợp trước khi phân bổ

Đối tác có thể chuyển một khoản tổng hợp cho nhiều hóa đơn. Khi nhận tiền nhưng chưa phân bổ được từng hóa đơn:

- Ghi nhận tiền nhận và khoản chờ phân bổ/đối soát theo quy tắc kế toán.
- Chưa tự gắn toàn bộ vào một biller hoặc một hóa đơn.
- Khi xác định được chi tiết, phân bổ khoản chờ sang phải trả từng biller hoặc công nợ tương ứng.
- Khoản thiếu/thừa phải có mã ngoại lệ.

Ví dụ ngân hàng nhận 100.000.000 đồng từ đối tác, nhưng file chi tiết chỉ giải thích 99.500.000 đồng. Phần chênh 500.000 đồng phải được đưa vào tài khoản/chỉ tiêu chờ đối soát theo chính sách; không tự phân bổ vào hóa đơn bất kỳ.

### 11.4. Thu phí dịch vụ

Nếu ngân hàng thu phí dịch vụ riêng từ đối tác hoặc biller:

~~~text
Nợ  Phải thu phí đối tác/biller hoặc tiền thanh toán
Có  Thu nhập phí dịch vụ
~~~

Nếu có thuế, ghi nhận tài khoản thuế theo quy định. Không trừ phí vào tiền hóa đơn nếu hợp đồng yêu cầu chuyển đủ số tiền gốc cho biller.

### 11.5. Không ghi Nợ tài khoản khách hàng

Trong mô hình khách hàng đã trả tại kênh ngoài, không có bút toán:

~~~text
Nợ  Tiền gửi khách hàng
Có  Phải trả biller
~~~

chỉ để cập nhật hóa đơn đã thanh toán, trừ khi khách hàng thực sự phát sinh một chỉ thị thanh toán mới từ tài khoản đó. Việc tạo bút toán này sai sẽ làm khách hàng bị trừ tiền lần hai.

## 12. Xử lý hoàn tiền, đảo giao dịch và mở lại công nợ

### 12.1. Kênh nguồn báo thu thành công rồi đảo

Nếu đại lý/ví/thẻ báo giao dịch đã thu nhưng sau đó có sự kiện đảo hợp lệ:

- Xác minh mã sự kiện đảo liên kết với mã thu gốc.
- Kiểm tra hóa đơn đã được biller công nhận chưa.
- Xác định hợp đồng có cho phép biller mở lại công nợ không.
- Xác định ai chịu rủi ro nếu biller đã cấp dịch vụ trước khi tiền bị đảo.
- Ghi nhận bút toán điều chỉnh/hoàn theo mô hình.
- Cập nhật trạng thái hóa đơn và thông báo phù hợp.

Không xóa sự kiện thu gốc. Phải lưu cả sự kiện thu và sự kiện đảo để có thể giải thích vì sao công nợ thay đổi.

### 12.2. Hóa đơn đã được ghi nhận nhưng đối tác chưa chuyển tiền

Nếu biller đã công nhận hóa đơn thanh toán theo cam kết của đại lý nhưng đại lý chưa chuyển tiền:

- Hóa đơn không tự động bị mở lại nếu hợp đồng quy định rủi ro thuộc đại lý/đơn vị thu hộ.
- Ngân hàng theo dõi khoản phải thu đối tác và áp dụng quy trình xử lý vi phạm.
- Không yêu cầu khách hàng trả lần hai chỉ để bù cho việc đại lý chậm quyết toán.
- Chỉ điều chỉnh trạng thái hóa đơn nếu có căn cứ hợp đồng và phê duyệt phù hợp.

### 12.3. Hoàn tiền cho khách hàng

Nếu khoản thu bị từ chối sau khi khách hàng đã nộp tiền hoặc bị trừ:

- Xác định tiền đang ở đại lý, ví, ngân hàng hay biller.
- Xác định bên có nghĩa vụ hoàn tiền.
- Xác định số tiền thực nhận lại, phí không hoàn và thời điểm.
- Chỉ ghi Có lại phương tiện/tài khoản khách hàng khi có căn cứ và đúng bên hoàn.
- Liên kết hoàn tiền với mã giao dịch thu gốc và hóa đơn.

Nếu khách hàng nộp tiền mặt tại đại lý, ngân hàng không thể tự ghi Có tài khoản thanh toán của khách hàng nếu không có cơ chế hoàn tiền và căn cứ chi. Cần chuyển yêu cầu tới đúng đơn vị chịu trách nhiệm.

### 12.4. Hoàn một phần

Nếu biller hoàn một phần do điều chỉnh hóa đơn:

- Giữ lại khoản đã thanh toán hợp lệ.
- Ghi nhận số tiền hoàn và lý do.
- Cập nhật số dư công nợ hoặc số dư trả trước.
- Đối chiếu tiền hoàn giữa biller, ngân hàng và kênh nguồn.

Không đảo toàn bộ khoản thu nếu chỉ một phần được hoàn.

## 13. Phân biệt retry cùng giao dịch và hai khoản thu hợp lệ

Đây là kiểm soát quan trọng để tránh hóa đơn được thu hai lần hoặc bị đánh dấu thanh toán nhầm.

### 13.1. Cùng một giao dịch bị gửi lại

Khách hàng nộp 2.450.000 đồng tại đại lý A. Đại lý gửi sự kiện thu với mã COL-20261215-00871. Ngân hàng đã nhận, đối chiếu và gửi xác nhận cho biller nhưng phản hồi về đại lý bị timeout. Đại lý gửi lại cùng mã và cùng dữ liệu.

Đây là retry của cùng sự kiện thu:

- Trả lại kết quả xử lý của mã COL-20261215-00871.
- Không tạo thêm khoản phải thu đại lý.
- Không tăng thêm khoản phải trả biller.
- Không ghi nhận thêm một lần thanh toán hóa đơn.
- Không gửi thêm xác nhận thanh toán mới làm biller giảm công nợ lần hai.

Nếu cùng mã giao dịch được gửi lại nhưng khác hóa đơn, số tiền hoặc khách hàng, phải từ chối xung đột dữ liệu và đưa vào tra soát.

### 13.2. Hai khoản thu độc lập

Khách hàng có hai hóa đơn điện và nước, mỗi hóa đơn 2.450.000 đồng. Kênh thu gửi:

- Sự kiện A, mã COL-A, gắn với hóa đơn điện INV-E-1212.
- Sự kiện B, mã COL-B, gắn với hóa đơn nước INV-W-1212.

Hai khoản có mã thu và mã hóa đơn riêng. Nếu cả hai được thu và xác nhận hợp lệ, cả hai đều được ghi nhận. Không gộp thành một khoản chỉ vì số tiền giống nhau.

### 13.3. Hai khoản thu độc lập cho cùng hóa đơn

Nếu biller cho phép thanh toán một phần, khách hàng có thể trả hai lần cho cùng hóa đơn:

- Lần A: 1.500.000 đồng.
- Lần B: 950.000 đồng.
- Tổng được công nhận: 2.450.000 đồng.

Đây là hai sự kiện thu riêng, không phải retry, nếu có mã giao dịch nguồn khác nhau và biller chấp nhận thanh toán từng phần. Hóa đơn chuyển sang đã thanh toán đủ sau khi khoản B được xác nhận.

Nếu hóa đơn không cho phép thanh toán một phần, ngân hàng phải áp dụng quy tắc từ chối/tra soát đã công bố.

### 13.4. Cùng hóa đơn bị thanh toán hai lần đủ tiền

Nếu hai kênh độc lập đều thu đủ 2.450.000 đồng cho cùng hóa đơn:

- Sự kiện đầu tiên được biller chấp nhận làm hóa đơn hết công nợ.
- Sự kiện thứ hai không được tự động coi là thanh toán hóa đơn mới.
- Khoản thứ hai phải được đưa vào quy trình thanh toán thừa/thu trùng.
- Xác định bên chịu trách nhiệm hoàn hoặc ghi có trả trước.

Không âm thầm bỏ qua khoản thu thứ hai vì tiền đã được khách hàng trả tại kênh nguồn. Cần theo dõi khoản tiền và hoàn/điều chỉnh đúng chủ thể.

## 14. Thanh toán theo lô từ kênh ngoài

Đại lý hoặc đối tác có thể gửi file tổng hợp nhiều khoản thu trong một lô. Ngân hàng cần kiểm tra cả phần đầu lô và từng dòng chi tiết.

### 14.1. Phần đầu lô

Thông tin gồm:

- Mã lô và mã đối tác.
- Ngày thu hoặc khoảng thời gian thu.
- Tổng số giao dịch.
- Tổng số tiền thu theo từng loại tiền.
- Tổng phí/hoa hồng nếu có.
- Tài khoản hoặc phương thức quyết toán.
- Phiên bản file, số thứ tự và checksum/chữ ký.

### 14.2. Chi tiết từng khoản

Mỗi dòng cần có:

- Mã giao dịch nguồn.
- Mã hóa đơn/biller.
- Mã khách hàng.
- Số tiền và loại tiền.
- Phí kênh.
- Thời điểm thu.
- Phương thức thu.
- Trạng thái cuối của kênh.
- Mã biên nhận hoặc mã xác nhận.

### 14.3. Kiểm tra tổng và dòng

~~~text
Số lượng giao dịch khai báo
= số dòng chi tiết hợp lệ

Tổng tiền lô khai báo
= tổng số tiền các dòng theo từng loại tiền

Tổng quyết toán dự kiến
= tổng tiền thu
  - phí/hoa hồng được khấu trừ hợp lệ
  +/- điều chỉnh có chứng từ
~~~

Nếu số lượng hoặc tổng tiền không khớp, đưa lô vào trạng thái sai lệch. Không tự sửa một dòng hoặc tự phân bổ phần chênh để làm khớp tổng.

### 14.4. Lô có một phần lỗi

Nếu file có 1.000 khoản, trong đó 995 khoản hợp lệ và 5 khoản thiếu mã hóa đơn:

- Nếu hợp đồng cho phép xử lý một phần, 995 khoản có thể tiếp tục; 5 khoản được đưa vào ngoại lệ.
- Nếu hợp đồng yêu cầu toàn bộ hoặc không, lô phải dừng theo quy tắc.
- Trạng thái lô phải phản ánh kết quả từng khoản.
- Tổng tiền hợp lệ, chờ xử lý và bị từ chối phải đối chiếu được với tổng khai báo.

Không coi cả lô thành công chỉ vì file được nhận thành công.

## 15. Đối soát giữa dữ liệu thu, hóa đơn và tiền thực nhận

### 15.1. Ba lớp đối soát

Ngân hàng cần đối chiếu ba lớp:

1. **Sự kiện thu:** kênh nào thu, mã nào, thời điểm nào, số tiền bao nhiêu.
2. **Công nợ hóa đơn:** biller đã ghi nhận khoản thu vào hóa đơn nào, số dư còn lại bao nhiêu.
3. **Dòng tiền:** đối tác đã chuyển bao nhiêu, ngân hàng/biller thực nhận bao nhiêu và còn phải quyết toán bao nhiêu.

Ba lớp phải liên kết theo mã giao dịch nguồn, mã hóa đơn, mã đối tác và mã lô. Không lấy báo cáo thu làm bằng chứng duy nhất rằng tiền đã về tài khoản quyết toán.

### 15.2. Đối soát theo từng khoản

Với từng khoản:

- Mã giao dịch nguồn có tồn tại và duy nhất không?
- Kênh thu có được ủy quyền không?
- Trạng thái thu có phải đã thu cuối không?
- Mã hóa đơn có hợp lệ không?
- Biller đã xác nhận và cập nhật công nợ chưa?
- Số tiền thu có khớp số tiền được công nhận không?
- Phí có được tách đúng không?
- Khoản tiền đã được quyết toán chưa?
- Có sự kiện đảo/hoàn hoặc retry không?

### 15.3. Đối soát tổng

Ví dụ file đối tác báo:

- Tổng số giao dịch: 100.
- Tổng tiền thu: 245.000.000 đồng.
- Phí/hoa hồng được khấu trừ theo hợp đồng: 500.000 đồng.
- Số tiền dự kiến chuyển: 244.500.000 đồng.

Ngân hàng thực nhận 244.000.000 đồng. Chênh lệch 500.000 đồng phải được ghi nhận là thiếu tiền chờ đối soát. Không giảm công nợ biller hoặc thay đổi hóa đơn từng khách hàng để bù chênh lệch nếu chưa có phân bổ hợp lệ.

### 15.4. Đối soát khi tiền về nhưng file thiếu

Nếu ngân hàng nhận được 244.500.000 đồng nhưng file chi tiết chỉ giải thích 244.000.000 đồng:

- Ghi nhận phần chưa phân bổ vào khoản chờ đối soát theo quy tắc.
- Yêu cầu đối tác gửi lại chi tiết hoặc chứng từ.
- Không gán 500.000 đồng vào một hóa đơn bất kỳ.
- Khi nhận dữ liệu hợp lệ, phân bổ và cập nhật công nợ/đối tác.

### 15.5. Đối soát khi biller xác nhận nhưng tiền chưa về

Nếu biller đã ghi nhận hóa đơn thanh toán theo cam kết kênh nhưng tiền chưa về:

- Giữ trạng thái hóa đơn theo điểm hiệu lực đã thỏa thuận.
- Ghi nhận khoản phải thu đối tác nếu ngân hàng là bên có quyền đòi tiền.
- Theo dõi tuổi khoản phải thu và thời hạn quyết toán.
- Chuyển cấp nếu đối tác chậm hoặc thiếu tiền.

Không đảo hóa đơn chỉ để cân đối tiền ngân hàng khi rủi ro thanh toán thuộc đối tác theo hợp đồng.

## 16. Ngoại lệ nghiệp vụ và cách xử lý

| Tình huống | Rủi ro | Quy tắc xử lý |
|---|---|---|
| Kênh báo thu nhưng mã hóa đơn không tồn tại | Gắn tiền sai nghĩa vụ | Đưa vào ngoại lệ, không tự chọn hóa đơn gần giống |
| Kênh không được ủy quyền | Công nhận khoản thu không có căn cứ | Xác minh hợp đồng/quyền kênh trước khi ghi nhận |
| Giao dịch nguồn đã tồn tại | Ghi nhận thu hai lần | Trả trạng thái sự kiện gốc theo mã duy nhất |
| Cùng mã nhưng khác số tiền | Xung đột dữ liệu | Từ chối và tra soát |
| Hóa đơn đã thanh toán đủ | Thu thừa | Kiểm tra retry hay khoản thu độc lập; xử lý thanh toán thừa |
| Thu thấp hơn số phải trả | Đánh dấu đã trả đủ sai | Áp dụng quy tắc thanh toán một phần hoặc từ chối |
| Thu cao hơn số phải trả | Phát sinh tiền thừa | Ghi nhận phần vượt và xử lý theo quy tắc biller |
| Đại lý báo thành công nhưng biller chưa xác nhận | Khách hàng tưởng đã trả xong | Hiển thị trạng thái đúng điểm hiệu lực và tra cứu biller |
| Biller xác nhận nhưng tiền chưa về | Thiếu quyết toán | Theo dõi phải thu đối tác, không tự thu khách hàng lần hai |
| File lô thiếu dòng | Thiếu khoản thu | Đối chiếu số lượng, yêu cầu gửi lại phần thiếu |
| Tổng file không khớp chi tiết | Sai số tiền quyết toán | Giữ lô ở trạng thái sai lệch |
| Tiền về thiếu so với file | Thiếu tiền đối tác | Ghi nhận chênh lệch và tra soát |
| Tiền về thừa so với file | Chưa rõ chủ thể của phần thừa | Ghi khoản chờ phân bổ, không tự ghi thu nhập |
| Khoản thu bị đảo sau xác nhận | Công nợ có thể cần mở lại | Đối chiếu hợp đồng và sự kiện đảo, cập nhật có kiểm soát |
| Khách hàng yêu cầu hoàn tiền | Hoàn sai bên hoặc sai số tiền | Xác định nơi giữ tiền và bên có nghĩa vụ hoàn |
| Biller điều chỉnh hóa đơn sau thu | Sai số dư công nợ | Lưu giá trị trước/sau và căn cứ điều chỉnh |
| Kênh thu thu phí riêng | Gộp phí vào tiền hóa đơn | Tách tiền hóa đơn và phí |
| Hai kênh cùng thu một hóa đơn | Thanh toán thừa | Dùng mã sự kiện và trạng thái biller để xác định khoản thứ hai |
| Một khoản trong lô chưa rõ kết quả | Retry cả lô gây thu trùng | Tra cứu từng mã giao dịch; không gửi lại khoản đã xác nhận |
| Khác múi giờ/ngày làm việc | Gắn sai ngày thu hoặc kỳ hóa đơn | Lưu timestamp, múi giờ và ngày giá trị riêng |

## 17. Ví dụ nghiệp vụ tổng hợp

### 17.1. Khách hàng trả hóa đơn tại đại lý

Khách hàng Nguyễn An có hóa đơn điện tháng 12/2026:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Biller | Công ty Điện lực A |
| Mã khách hàng | EVN-009812 |
| Mã hóa đơn | INV-E-202612 |
| Số tiền phải trả | 2.450.000 VND |
| Kênh thu | Đại lý An Phát |
| Mã giao dịch nguồn | COL-20261215-00871 |
| Thời điểm thu | 15/12/2026 09:15 +07:00 |
| Phương thức | Tiền mặt |
| Phí đại lý | 5.000 VND, khách hàng trả riêng |

Khách hàng nộp tổng cộng 2.455.000 đồng. Biên nhận tách 2.450.000 đồng tiền hóa đơn và 5.000 đồng phí đại lý. Đại lý gửi sự kiện thu 2.450.000 đồng tới ngân hàng/đơn vị thu hộ.

Theo hợp đồng minh họa, hóa đơn được coi là đã thanh toán khi hệ thống thu hộ xác thực và chấp nhận sự kiện thu của đại lý được ủy quyền. Vì vậy, sau khi chấp nhận:

- Hóa đơn INV-E-202612 chuyển sang đã thanh toán.
- Số dư phải trả của khách hàng đối với hóa đơn bằng 0.
- Tài khoản thanh toán ngân hàng của Nguyễn An không bị Ghi Nợ.
- Khoản phải thu đại lý và phải trả biller được ghi nhận theo mô hình ngân hàng đứng giữa.
- Tiền đại lý chuyển về ngân hàng được đối soát sau theo lô.

### 17.2. Bút toán minh họa

Khi ngân hàng chấp nhận khoản thu theo hợp đồng và ghi nhận nghĩa vụ với biller:

~~~text
Nợ  Phải thu đại lý An Phát                    2.450.000
Có  Phải trả Công ty Điện lực A                2.450.000
~~~

Khi ngân hàng nhận đủ tiền quyết toán từ đại lý:

~~~text
Nợ  Tài khoản thanh toán/clearing              2.450.000
Có  Phải thu đại lý An Phát                    2.450.000
~~~

Khi ngân hàng chuyển tiền cho biller:

~~~text
Nợ  Phải trả Công ty Điện lực A                2.450.000
Có  Tài khoản thanh toán/clearing              2.450.000
~~~

Phí 5.000 đồng do khách hàng trả riêng cho đại lý không nằm trong tiền hóa đơn và không được tự ghi vào phải trả biller. Nếu ngân hàng chỉ truyền dữ liệu và đại lý chuyển tiền trực tiếp cho biller, ngân hàng không ghi nhận các bút toán phải thu/phải trả nêu trên.

### 17.3. Đại lý gửi lại cùng sự kiện thu

Đại lý không nhận được phản hồi nên gửi lại COL-20261215-00871 cùng nội dung. Ngân hàng tra cứu mã nguồn và trả kết quả đã chấp nhận. Không ghi tăng phải thu đại lý thêm 2.450.000 đồng, không tăng phải trả biller và không xác nhận hóa đơn đã thanh toán lần thứ hai.

### 17.4. Khách hàng thanh toán lần hai tại ứng dụng ngân hàng

Giả sử trạng thái hóa đơn trên ứng dụng ngân hàng chưa đồng bộ trong vài phút. Nguyễn An mở ứng dụng và thấy hóa đơn vẫn còn 2.450.000 đồng, sau đó định thanh toán lại.

Ứng dụng cần tra cứu trạng thái biller và các khoản thu đang chờ. Nếu sự kiện COL-20261215-00871 đã được biller công nhận, ứng dụng phải hiển thị hóa đơn đã thanh toán và không tạo lệnh ghi Nợ mới.

Nếu trạng thái biller chưa cập nhật nhưng ngân hàng đã có bằng chứng kênh đại lý thu thành công và hợp đồng quy định điểm hiệu lực tại sự kiện đó, ứng dụng cần thể hiện đang đồng bộ/đã được ghi nhận theo quy tắc; không khuyến khích khách hàng trả lại. Nếu không đủ bằng chứng, hiển thị đang xác minh và cung cấp mã tra cứu, không tự kết luận thành công hay thất bại.

### 17.5. Hai khoản thu độc lập cho hai hóa đơn

Nguyễn An có thêm hóa đơn nước 2.450.000 đồng. Đại lý thu hóa đơn điện với mã COL-E-001 và hóa đơn nước với mã COL-W-001. Hai khoản cùng số tiền nhưng khác biller/hóa đơn. Cả hai được chấp nhận riêng và không bị coi là trùng.

## 18. Thông tin và thông báo cho khách hàng

Khách hàng cần biết tiền đã được thu ở kênh nào, hóa đơn đã được biller công nhận chưa và còn bước quyết toán nào đang chờ.

Thông tin nên cung cấp:

- Mã hóa đơn và biller.
- Mã giao dịch nguồn/biên nhận.
- Kênh thu và thời điểm thu.
- Số tiền hóa đơn được ghi nhận.
- Phí kênh nếu có.
- Số dư hóa đơn còn phải trả.
- Trạng thái xác nhận từ biller.
- Trạng thái quyết toán tiền nếu liên quan và được phép hiển thị.
- Mã tra soát khi chưa rõ kết quả.

Không dùng một thông báo “thành công” cho cả ba trạng thái thu, xác nhận hóa đơn và quyết toán. Ví dụ:

- “Đã thu tiền tại đại lý, đang chờ biller xác nhận” nếu chưa có xác nhận.
- “Hóa đơn đã được thanh toán; khoản thu đang chờ đối tác quyết toán” nếu hợp đồng công nhận tại thời điểm chấp nhận.
- “Đã quyết toán với nhà cung cấp” khi có bằng chứng quyết toán cuối.

Không tiết lộ dữ liệu giao dịch của khách hàng khác hoặc chi tiết tài khoản quyết toán nội bộ không cần thiết.

## 19. Tải cao, độ trễ và tính đúng của trạng thái

Trong các kỳ thanh toán hóa đơn, lượng giao dịch từ đại lý, ví và ngân hàng khác có thể tăng mạnh. Hệ thống phải xử lý nhanh nhưng không đánh dấu sai hóa đơn hoặc ghi nhận khoản thu trùng.

### 19.1. Chỉ số độ trễ

Theo dõi riêng:

- Thời gian nhận và xác thực sự kiện thu từ kênh ngoài.
- Thời gian tra cứu hóa đơn và số dư công nợ.
- Thời gian gửi xác nhận cho biller.
- Thời gian biller phản hồi.
- Thời gian cập nhật trạng thái trên kênh khách hàng.
- Thời gian đối chiếu file lô và tiền quyết toán.
- Tuổi khoản thu đang chờ xác nhận hoặc chờ quyết toán.
- Tỷ lệ timeout, bản ghi trùng và khoản cần xử lý thủ công.

Theo dõi p50, p95, p99 theo biller, kênh thu, loại dịch vụ, số lượng bản ghi trong lô và khung giờ. Mục tiêu cụ thể phải theo SLA hợp đồng. Ví dụ minh họa: p95 xác thực sự kiện thu trực tuyến dưới 2 giây và p95 cập nhật trạng thái hóa đơn dưới 5 giây sau khi biller xác nhận; đây không phải chuẩn chung cho mọi hệ thống.

### 19.2. Tính đúng khi nhiều kênh cùng thu một hóa đơn

Ngân hàng/đơn vị thu hộ cần bảo đảm:

- Mã giao dịch nguồn chỉ được ghi nhận một lần.
- Một hóa đơn không bị ghi nhận vượt số dư phải trả nếu không có quy tắc thanh toán thừa.
- Hai khoản partial độc lập được cộng dồn đúng.
- Hai khoản độc lập cho hai hóa đơn khác nhau không bị gộp.
- Khoản đang chờ không bị xem là thất bại chỉ vì chưa có phản hồi.
- Sự kiện đảo/hoàn liên kết đúng khoản thu gốc.
- Không ghi Nợ tài khoản khách hàng lần hai nếu kênh ngoài đã thu.
- Tổng tiền thu, tiền đối tác chuyển và tiền biller nhận được đối soát.

### 19.3. Giao dịch chưa rõ kết quả

Nếu kênh ngoài timeout sau khi đã thu tiền hoặc ngân hàng timeout khi gửi xác nhận:

1. Giữ nguyên mã giao dịch nguồn và mã hóa đơn.
2. Tra cứu sự kiện thu tại kênh nguồn.
3. Tra cứu trạng thái hóa đơn tại biller.
4. Đối chiếu khoản thu đã ghi nhận và trạng thái quyết toán.
5. Nếu cùng mã đã được chấp nhận, trả kết quả cũ; không tạo khoản thu mới.
6. Nếu chưa rõ kênh đã thu hay chưa, không tự ghi nhận thanh toán hoặc yêu cầu khách hàng trả lại ngay.
7. Nếu hóa đơn đã được biller công nhận, không mở lại chỉ vì phản hồi quyết toán chậm, trừ khi có sự kiện đảo hợp lệ.
8. Khi có kết quả, cập nhật trạng thái thu, hóa đơn và quyết toán theo từng trục.

### 19.4. Đối soát cuối ngày

Đối soát cần khớp:

- Danh sách sự kiện thu từ từng kênh.
- Mã giao dịch nguồn và mã hóa đơn.
- Tổng số khoản và tổng tiền từng lô.
- Trạng thái biller xác nhận.
- Tổng tiền phải thu từ đối tác.
- Tiền thực nhận từ đối tác.
- Tổng tiền phải trả và đã trả biller.
- Phí/hoa hồng/thuế.
- Khoản thu trùng, thiếu, thừa, đảo và hoàn.
- Khoản đã thu nhưng chưa có xác nhận hóa đơn.
- Hóa đơn đã xác nhận nhưng tiền chưa quyết toán.

Các ngoại lệ phải có mã giao dịch, biller, kênh, số tiền, trạng thái, người phụ trách và thời hạn xử lý. Không sửa trực tiếp công nợ hoặc số dư hóa đơn để làm khớp tổng tiền.

## 20. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra việc nhận khoản thu từ kênh khác, cập nhật hóa đơn, quản lý tiền và đối soát. Điểm hiệu lực thanh toán, thời hạn và quyền xử lý phải theo hợp đồng với biller/kênh thu.

### 20.1. Nhận diện và xác thực khoản thu

1. **Đúng biller:** Mỗi khoản thu liên kết với đúng nhà cung cấp dịch vụ.
2. **Đúng hóa đơn:** Mã khách hàng, mã hóa đơn/kỳ và số tiền được đối chiếu với dữ liệu biller.
3. **Đúng kênh:** Chỉ kênh được ủy quyền mới được gửi sự kiện thu có hiệu lực.
4. **Mã nguồn duy nhất:** Mỗi giao dịch thu có mã tham chiếu nguồn duy nhất trong phạm vi đối tác.
5. **Xác thực dữ liệu:** Sự kiện thu được kiểm tra chữ ký/token/checksum hoặc cơ chế xác thực theo hợp đồng.
6. **Đúng trạng thái thu:** Chỉ sự kiện đã thu cuối theo quy tắc mới được đưa vào bước xác nhận hóa đơn.
7. **Đúng thời điểm:** Timestamp, múi giờ và ngày giá trị được lưu riêng.

### 20.2. Điểm hiệu lực và trạng thái

8. **Điểm công nhận:** Hóa đơn chuyển sang đã thanh toán đúng sự kiện hiệu lực quy định trong hợp đồng.
9. **Tách trạng thái:** Trạng thái thu, trạng thái hóa đơn và trạng thái quyết toán được quản lý riêng.
10. **Không báo thành công sớm:** Biên nhận tiếp nhận yêu cầu không được coi là xác nhận hóa đơn đã thanh toán nếu chưa đủ điều kiện.
11. **Chờ quyết toán:** Nếu biller công nhận tại thời điểm kênh thu xác nhận, hóa đơn không bị mở lại chỉ vì tiền đối tác chưa về.
12. **Từ chối:** Khoản bị biller từ chối có lý do, trạng thái và quy tắc xử lý tiền rõ ràng.
13. **Đồng bộ:** Trạng thái hóa đơn trên các kênh được cập nhật theo SLA và có cơ chế tra cứu khi chưa đồng bộ.

### 20.3. Số tiền, phí và bút toán

14. **Không ghi Nợ lần hai:** Khoản đã thu tại kênh ngoài không làm phát sinh bút toán Ghi Nợ tài khoản ngân hàng của khách hàng chỉ để cập nhật hóa đơn.
15. **Đúng số tiền hóa đơn:** Tiền hóa đơn được tách khỏi phí kênh/hoa hồng/thuế.
16. **Thanh toán một phần:** Nếu được hỗ trợ, số dư còn phải trả giảm đúng bằng tổng khoản được biller công nhận.
17. **Thanh toán thừa:** Phần vượt được ghi nhận và xử lý theo quy tắc hoàn/ghi có/trả trước.
18. **Phải thu đối tác:** Ngân hàng chỉ ghi nhận phải thu khi có quyền đòi tiền theo mô hình hợp đồng.
19. **Phải trả biller:** Ngân hàng chỉ ghi nhận nghĩa vụ phải trả biller khi có trách nhiệm theo hợp đồng.
20. **Dòng tiền trực tiếp:** Nếu tiền đi trực tiếp từ kênh thu tới biller và ngân hàng chỉ truyền dữ liệu, không tạo bút toán gốc phải thu/phải trả giả.
21. **Phí:** Phí thu riêng được hạch toán theo đúng bên chịu phí; không làm giảm tiền biller phải nhận trái thỏa thuận.
22. **Hoàn/đảo:** Sự kiện hoàn/đảo liên kết đúng khoản thu gốc và điều chỉnh công nợ theo căn cứ.

### 20.4. Retry, nhiều khoản và lô

23. **Retry cùng sự kiện:** Cùng mã giao dịch nguồn và cùng nội dung chỉ trả kết quả gốc; không tạo khoản phải thu/phải trả hoặc xác nhận hóa đơn lần hai.
24. **Xung đột mã:** Cùng mã nguồn nhưng khác hóa đơn, khách hàng hoặc số tiền bị từ chối và đưa vào tra soát.
25. **Hai khoản độc lập:** Hai mã thu riêng cho hai hóa đơn được xử lý riêng dù cùng số tiền và khách hàng.
26. **Partial cùng hóa đơn:** Hai khoản thu độc lập được cộng dồn nếu biller cho phép thanh toán một phần.
27. **Thu trùng đủ tiền:** Khoản thứ hai sau khi hóa đơn đã thanh toán đủ được đưa vào quy trình thanh toán thừa/hoàn, không bị bỏ qua.
28. **Lô:** Số lượng và tổng tiền phần đầu lô khớp chi tiết theo từng loại tiền.
29. **Lô partial:** Khi được phép xử lý một phần, kết quả từng khoản và trạng thái tổng lô phản ánh đúng thành công/chờ/từ chối.
30. **Không retry toàn lô:** Khi một số khoản đã được xác nhận, gửi lại lô không tạo khoản thu hoặc xác nhận trùng cho các khoản đó.

### 20.5. Tải cao, đối soát và kiểm soát

31. **Cạnh tranh nhiều kênh:** Nhiều kênh cùng thu một hóa đơn không làm tổng tiền được công nhận vượt nghĩa vụ nếu không có quy tắc trả trước/thừa.
32. **Độ trễ:** Báo cáo có p50, p95, p99 cho nhận sự kiện, xác thực, xác nhận biller, cập nhật trạng thái và quyết toán.
33. **Giao dịch chưa rõ:** Timeout không tự động bị coi là thất bại; tra cứu mã nguồn và hóa đơn trước retry hoặc yêu cầu khách hàng trả lại.
34. **Đối soát khoản:** Mỗi sự kiện thu khớp hóa đơn, trạng thái biller, phí và trạng thái quyết toán.
35. **Đối soát tiền:** Tổng tiền thu, tiền nhận từ đối tác và tiền chuyển biller khớp; chênh lệch được đưa vào tài khoản/chỉ tiêu chờ theo chính sách.
36. **Đối soát cuối ngày:** Khoản thu chưa xác nhận, hóa đơn đã xác nhận nhưng chưa quyết toán, thu thừa/thiếu và khoản hoàn chưa xử lý được liệt kê.
37. **Bảo mật:** Thông tin khách hàng và giao dịch chỉ được hiển thị cho người có quyền.
38. **Dấu vết:** Mọi xác nhận, điều chỉnh, hoàn, đảo và phân bổ có mã tham chiếu, thời điểm, người/cơ chế thực hiện và căn cứ.

## 21. Nguyên tắc vận hành xuyên suốt

Khi hóa đơn đã được thu ở kênh khác, ngân hàng phải theo dõi riêng sự kiện thu tiền, hiệu lực thanh toán hóa đơn và quyết toán giữa các bên. Biên nhận tại kênh thu không tự chứng minh biller đã cập nhật hóa đơn; tiền chưa về ngân hàng cũng không tự làm mất hiệu lực thanh toán nếu hợp đồng quy định biller công nhận tại thời điểm kênh được ủy quyền xác nhận.

Khoản thu từ kênh ngoài không phải chỉ thị ghi Nợ tài khoản khách hàng tại ngân hàng. Ngân hàng phải xác minh mã sự kiện, hóa đơn, số tiền, trạng thái thu và phản hồi biller trước khi cập nhật nghĩa vụ. Nếu ngân hàng đứng giữa dòng tiền, ghi nhận phải thu đại lý và phải trả biller theo đúng quyền/nghĩa vụ; nếu chỉ truyền dữ liệu, không tạo bút toán gốc không có thật.

Một sự kiện gửi lại cùng mã chỉ được ghi nhận một lần; hai khoản thu độc lập phải được đối chiếu riêng. Khi hóa đơn đã thanh toán đủ, khoản thu mới cần được xử lý như thanh toán thừa hoặc thu trùng. Trong tải cao, tốc độ đồng bộ phải đi cùng tính đúng của công nợ, số dư, trạng thái từng khoản và khả năng đối soát tiền từ kênh thu đến biller.
