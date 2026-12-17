# Lệnh gửi lại qua kênh khác hoặc sau thời điểm chuyển ngày

Khách hàng có thể khởi tạo một lệnh chuyển tiền trên ứng dụng ngân hàng số, không nhận được phản hồi rồi gọi tổng đài, đến quầy hoặc đăng nhập kênh doanh nghiệp để hỏi và gửi lại. Một tình huống tương tự xảy ra khi lệnh được tạo trước giờ chốt ngày nhưng phản hồi chỉ xuất hiện sau nửa đêm hoặc sau khi ngân hàng chuyển sang ngày làm việc tiếp theo. Nếu ngân hàng coi lần gửi sau là một lệnh mới mà không tra cứu lệnh gốc, cùng một ý chí thanh toán có thể làm tài khoản bị ghi Nợ hai lần.

Ngược lại, hai lệnh có cùng tài khoản nguồn, cùng người thụ hưởng và cùng số tiền vẫn có thể là hai giao dịch hợp lệ nếu khách hàng chủ động xác nhận hai chỉ thị độc lập. Không được tự động gộp chúng chỉ vì nội dung giống nhau. Cần xác định **chỉ thị nghiệp vụ gốc**, **lần gửi qua từng kênh**, **trạng thái xử lý và bút toán** để phân biệt retry với một yêu cầu thanh toán mới.

Thời điểm chuyển ngày làm vấn đề phức tạp hơn vì ngày khách hàng gửi lệnh, ngày nghiệp vụ của ngân hàng, ngày ghi sổ và ngày giá trị có thể khác nhau. Một lệnh được tiếp nhận vào ngày D nhưng còn chờ xử lý sang ngày D+1 vẫn là lệnh gốc nếu khách hàng không tạo ý chí thanh toán mới. Việc đổi ngày trên lịch không tự tạo ra một giao dịch mới.

## 1. Phân biệt chỉ thị, lần gửi và giao dịch tài chính

Một yêu cầu chuyển tiền có thể xuất hiện nhiều lần trên các kênh nhưng chỉ có một chỉ thị nghiệp vụ. Ngân hàng cần phân biệt ba cấp:

| Cấp | Ý nghĩa | Ví dụ |
|---|---|---|
| Chỉ thị nghiệp vụ | Ý chí thanh toán mà khách hàng xác nhận, gồm người trả, người nhận, số tiền và điều kiện | Chuyển 8.000.000 đồng cho nhà cung cấp X |
| Lần gửi/kênh tiếp nhận | Một lần khách hàng hoặc kênh truyền chỉ thị tới ngân hàng | Gửi trên mobile lúc 23:58; hỏi và gửi lại tại quầy lúc 00:06 |
| Giao dịch tài chính | Lần ngân hàng giữ tiền, ghi Nợ, chuyển tiền, ghi Có hoặc hoàn/đảo | Một lần ghi Nợ 8.000.000 đồng và một kết quả thanh toán |

Một chỉ thị có thể có nhiều lần gửi hoặc nhiều lần tra cứu trạng thái. Các lần gửi đó phải liên kết với cùng mã chỉ thị gốc nếu chúng chỉ là retry. Mỗi khoản thanh toán thực tế vẫn có mã giao dịch và bút toán riêng để đối soát.

### Mã nhận diện cần duy trì

| Mã | Phạm vi | Mục đích |
|---|---|---|
| Mã chỉ thị nghiệp vụ | Xuyên suốt ngân hàng và các kênh | Nhận diện một ý chí thanh toán |
| Mã yêu cầu của kênh | Riêng từng lần gửi từ mobile, web, quầy, API hoặc tổng đài | Tra cứu dấu vết từng lần tiếp nhận |
| Mã giao dịch ngân hàng | Giao dịch được ngân hàng quản lý | Liên kết trạng thái, giữ tiền và bút toán |
| Mã tham chiếu hệ thống thanh toán | Giao dịch gửi qua kênh thanh toán/đối tác | Tra cứu kết quả thanh toán |
| Mã lần thử | Mỗi lần gửi lại hoặc xử lý lại trong cùng chỉ thị | Theo dõi lịch sử retry mà không tạo chỉ thị mới |
| Mã bút toán | Mỗi lần hạch toán Nợ/Có/hoàn/đảo | Đối soát sổ cái và sổ phụ |

Mã yêu cầu của kênh có thể khác nhau qua các lần gửi. Điều đó không có nghĩa chỉ thị nghiệp vụ đã thay đổi. Ngân hàng phải có liên kết từ mã yêu cầu của kênh đến mã chỉ thị và giao dịch gốc.

### Không nhận diện retry chỉ bằng nội dung giống nhau

Không dùng riêng tổ hợp tài khoản nguồn, người thụ hưởng, số tiền, nội dung và ngày để tự động kết luận hai lệnh là một. Khách hàng có thể thanh toán hai hóa đơn cùng giá trị cho cùng một nhà cung cấp trong cùng ngày. Ngược lại, cùng một chỉ thị có thể được gửi lại qua kênh khác với mã yêu cầu mới.

Các căn cứ nhận diện gồm mã chỉ thị gốc, tham chiếu giao dịch, bằng chứng khách hàng đã xác nhận, thông tin kênh và trạng thái tài chính. Nếu khách hàng không cung cấp mã gốc khi chuyển kênh, nhân viên phải tra cứu lịch sử và xác nhận ý định. Khi chưa đủ bằng chứng, đưa vào trạng thái cần xác minh; không tự gộp hoặc thực hiện thêm một lệnh.

## 2. Retry qua kênh khác

### Tình huống thường gặp

Khách hàng lập lệnh trên ứng dụng ngân hàng số nhưng màn hình quay lâu hoặc mất kết nối. Họ không biết ngân hàng đã nhận lệnh hay chưa nên chuyển sang Internet Banking, gọi tổng đài hoặc đến quầy. Kênh thứ hai có thể không nhìn thấy mã yêu cầu của kênh đầu nếu hai kênh không chia sẻ cùng màn hình tra cứu.

Về nghiệp vụ, ngân hàng cần tìm lệnh gốc trước khi cho phép tạo thêm chỉ thị. Nếu đã xác định đây là cùng một ý chí thanh toán, kênh thứ hai chỉ được:

- Tra cứu trạng thái của lệnh gốc.
- Gửi lại cùng chỉ thị với liên kết tới mã gốc theo quy tắc ngân hàng.
- Yêu cầu khách hàng xác nhận tiếp tục xử lý lệnh gốc nếu chính sách yêu cầu.
- Hướng dẫn khách hàng chờ hoặc mở tra soát nếu kết quả chưa rõ.

Kênh thứ hai không được tạo một khoản ghi Nợ mới chỉ vì mã yêu cầu của kênh thứ hai khác mã yêu cầu đầu tiên.

### Dữ liệu cần đối chiếu giữa các kênh

- Khách hàng/chủ tài khoản và người có quyền khởi tạo.
- Tài khoản nguồn và loại tiền.
- Người thụ hưởng, tài khoản nhận và ngân hàng nhận.
- Số tiền, phí, bên chịu phí và nội dung chuyển tiền.
- Ngày yêu cầu thực hiện, ngày đến hạn hoặc lịch thanh toán.
- Mã chỉ thị nghiệp vụ, mã yêu cầu của kênh trước và mã tham chiếu nếu đã gửi đi.
- Phương thức xác thực và bằng chứng xác nhận của khách hàng.
- Trạng thái giữ tiền, ghi Nợ, gửi đi, đối tác chấp nhận, quyết toán và ghi Có.

Nếu dữ liệu tài chính giống nhau nhưng khách hàng nói đây là một khoản thanh toán khác, cần lấy căn cứ phân biệt như số hóa đơn, hợp đồng, kỳ lương hoặc mục đích chi. Nếu khách hàng xác nhận chỉ muốn kiểm tra hoặc tiếp tục lệnh cũ, không tạo chỉ thị mới.

### Ví dụ: gửi trên mobile rồi gửi lại tại quầy

Khách hàng A có số dư khả dụng 25.000.000 đồng. Lúc 23:58 ngày D, A lập lệnh chuyển 8.000.000 đồng cho nhà cung cấp X trên mobile. Ngân hàng đã tiếp nhận lệnh và ghi nhận mã chỉ thị TX-001, nhưng phản hồi tới ứng dụng bị mất. Lúc 00:06 ngày D+1, A đến quầy và đề nghị “gửi lại khoản 8 triệu vừa chuyển”.

Giao dịch viên tra cứu TX-001 và thấy lệnh đã ghi Nợ, đang chờ xác nhận từ ngân hàng nhận. Cách xử lý đúng:

1. Xác nhận với A rằng đây là lệnh TX-001 đã gửi ngày D.
2. Thông báo số tiền 8.000.000 đồng đã bị ghi Nợ và trạng thái hiện tại đang chờ.
3. Cấp mã tra cứu hoặc mở tra soát trên TX-001 nếu cần.
4. Không tạo lệnh TX-002 và không ghi Nợ thêm 8.000.000 đồng.
5. Khi có kết quả, cập nhật TX-001 và thông báo qua kênh phù hợp.

Việc quầy tiếp nhận yêu cầu vào ngày D+1 không làm ngày khởi tạo của TX-001 đổi thành D+1.

### Khi khách hàng thực sự muốn chuyển thêm một khoản

Nếu A xác nhận khoản chuyển tại quầy là một khoản thanh toán khác, có hóa đơn hoặc mục đích độc lập và chủ động xác nhận lệnh mới, ngân hàng có thể tạo chỉ thị TX-002. Trước khi thực hiện phải kiểm tra số dư khả dụng, hạn mức ngày D+1, quyền phê duyệt và các khoản đang giữ/đã ghi Nợ. Nếu TX-001 vẫn chưa rõ kết quả, giao dịch viên cần nói rõ rủi ro và áp dụng chính sách xác nhận giao dịch mới; không tự coi việc khách hàng nói “gửi lại” là bằng chứng của ý chí thứ hai.

## 3. Retry sau thời điểm chuyển ngày

### Các khái niệm ngày cần phân biệt

| Khái niệm | Ý nghĩa nghiệp vụ |
|---|---|
| Ngày lịch | Ngày theo lịch dân sự, đổi tại nửa đêm |
| Ngày nghiệp vụ/ngày hạch toán | Ngày ngân hàng dùng để ghi nhận giao dịch theo lịch vận hành và quy tắc chốt ngày |
| Giờ chốt giao dịch (cut-off) | Thời điểm sau đó một số lệnh được xử lý theo phiên hoặc ngày nghiệp vụ tiếp theo |
| Ngày giá trị (value date) | Ngày dùng để xác định hiệu lực tài chính, tính lãi hoặc nghĩa vụ thanh toán theo quy tắc áp dụng |
| Ngày quyết toán | Ngày nghĩa vụ giữa các ngân hàng được quyết toán theo kênh |
| Ngày tiếp nhận | Ngày/giờ ngân hàng nhận được chỉ thị từ khách hàng |

Các mốc này có thể trùng nhau nhưng không được mặc định là một. Giờ chốt có thể khác nhau theo kênh, loại tiền, hệ thống thanh toán, ngày làm việc và sản phẩm. Ngân hàng phải công bố và áp dụng lịch xử lý phù hợp.

### Lệnh trước giờ chốt, phản hồi sau giờ chốt

Nếu lệnh được tiếp nhận và đủ điều kiện trước giờ chốt nhưng kết quả thanh toán đến sau, giao dịch vẫn là chỉ thị gốc. Hệ thống phải giữ mã giao dịch, thời điểm tiếp nhận, ngày nghiệp vụ và ngày giá trị theo quy tắc. Khi khách hàng gửi lại sau giờ chốt, ngân hàng tra cứu trạng thái cũ.

### Lệnh sau giờ chốt được chuyển sang ngày làm việc tiếp theo

Nếu lệnh chưa được gửi/ghi Nợ và chính sách quy định chuyển sang phiên kế tiếp, trạng thái cần thể hiện đang chờ thực hiện vào ngày nghiệp vụ tiếp theo. Không tự động tạo một lệnh mới vào ngày D+1. Nếu khách hàng muốn đổi ngày thực hiện, cần ghi nhận thay đổi và xác định có phải phê duyệt lại hay không.

### Lệnh chờ qua ngày nghỉ hoặc cuối tuần

Nếu lệnh được tiếp nhận trước kỳ nghỉ nhưng chỉ được xử lý vào ngày làm việc tiếp theo, ngày tiếp nhận vẫn được giữ trong lịch sử. Ngày ghi sổ và ngày giá trị áp dụng theo điều khoản của kênh và sản phẩm. Retry trong kỳ nghỉ không tạo lệnh mới; chỉ tra cứu hoặc tiếp tục lệnh gốc.

### Lệnh chưa rõ kết quả tại thời điểm chốt ngày

Khi hệ thống chốt ngày mà lệnh vẫn đang chờ phản hồi, không được tự kết luận thành công hoặc thất bại chỉ để đóng sổ. Giao dịch cần được chuyển vào danh sách tồn cuối ngày, có mã tham chiếu, số tiền, trạng thái giữ/ghi Nợ, tài khoản trung gian, người phụ trách và hạn xử lý.

## 4. Quy tắc giữ nguyên hoặc thay đổi ngày và điều kiện lệnh

### Giữ nguyên chỉ thị gốc

Khi retry chỉ nhằm tiếp tục một lệnh đã lập, các thuộc tính nghiệp vụ gốc phải được giữ nguyên:

- Tài khoản nguồn và người thụ hưởng.
- Số tiền và loại tiền.
- Nội dung/mục đích thanh toán.
- Bên chịu phí và lựa chọn dịch vụ.
- Ngày yêu cầu thực hiện hoặc lịch thanh toán đã xác nhận.
- Điều kiện tỷ giá/giá trị nếu đã được chốt và còn hiệu lực.
- Phê duyệt gắn với đúng dữ liệu lệnh.

Ngày thực hiện thực tế có thể dịch chuyển theo quy tắc cut-off, ngày nghỉ hoặc kênh thanh toán. Nếu thay đổi này làm thay đổi quyền lợi, phí, tỷ giá, ngày giá trị hoặc nghĩa vụ của khách hàng, ngân hàng phải thông báo và lấy xác nhận theo điều khoản.

### Khi nào cần tạo phiên bản hoặc phê duyệt lại?

Các thay đổi trọng yếu gồm:

- Thay tài khoản nguồn hoặc người thụ hưởng.
- Thay tài khoản nhận/ngân hàng nhận.
- Thay số tiền hoặc loại tiền.
- Thay đổi mục đích làm thay đổi kiểm soát.
- Thay đổi ngày thực hiện theo yêu cầu mới của khách hàng.
- Thay đổi bên chịu phí hoặc tổng tiền trích.
- Thay tỷ giá hoặc điều kiện quy đổi đã được khách hàng chấp thuận.

Nếu thay đổi chỉ là chuyển lệnh gốc sang phiên xử lý kế tiếp theo chính sách đã công bố, có thể không cần tạo ý chí thanh toán mới. Tuy nhiên, nếu phê duyệt hết hiệu lực hoặc hạn mức cần kiểm tra lại tại ngày chạy, ngân hàng phải thực hiện bước xác nhận/phê duyệt bổ sung. Phê duyệt lại không có nghĩa ghi Nợ lần hai.

### Phí và tỷ giá khi lệnh qua ngày

Phí có thể phụ thuộc kênh, ngày thực hiện, loại dịch vụ hoặc bên nhận phí. Tỷ giá có thể được khóa tại thời điểm khách hàng xác nhận hoặc áp dụng tại thời điểm xử lý tùy sản phẩm. Ngân hàng phải xác định:

- Phí đã được thu hay mới được dự tính/giữ.
- Retry có làm phát sinh phí mới không.
- Tỷ giá cũ còn hiệu lực hay đã hết thời hạn báo giá.
- Có phải báo lại số tiền quy đổi và xin khách hàng xác nhận không.
- Nếu lệnh thất bại, khoản phí nào được hoàn và khoản phí nào được giữ theo điều khoản.

Không thu phí hai lần cho cùng một chỉ thị chỉ vì lệnh được gửi lại qua kênh khác. Không âm thầm áp dụng tỷ giá mới làm số tiền nguồn hoặc số tiền nhận thay đổi.

## 5. Tác động đến số dư khi retry

Ngân hàng cần biết lệnh đang ở giai đoạn nào để xác định có giữ tiền, ghi Nợ hoặc hoàn/đảo hay không. Cùng một chỉ thị không được làm giảm số dư khả dụng hai lần hoặc tạo hai bộ bút toán thanh toán.

### Chưa giữ tiền, chưa ghi Nợ

Nếu lệnh mới được tiếp nhận nhưng chưa qua bước giữ tiền/ghi Nợ, số dư sổ cái và khả dụng chưa đổi. Retry cùng chỉ thị chỉ tra cứu hoặc tiếp tục lệnh gốc. Nếu lệnh được chấp nhận sau đó, ngân hàng mới giữ tiền hoặc ghi Nợ theo quy tắc.

### Đã giữ tiền nhưng chưa ghi Nợ

Khi giữ 8.000.000 đồng:

- Số dư sổ cái không đổi.
- Số dư khả dụng giảm 8.000.000 đồng.
- Retry qua kênh khác không được tạo thêm một khoản giữ 8.000.000 đồng.
- Khi ghi Nợ, khoản giữ chuyển thành bút toán ghi Nợ; số dư khả dụng không giảm lần thứ hai.
- Nếu lệnh bị từ chối, giải phóng khoản giữ đúng một lần.

Nếu khoản giữ có thời hạn và hết hạn qua đêm, ngân hàng phải tra cứu trạng thái thanh toán trước khi giải phóng hoặc tạo khoản giữ mới. Không dựa riêng vào việc khoản giữ biến mất trên màn hình để kết luận lệnh chưa được thực hiện.

### Đã ghi Nợ, chưa xác nhận người nhận

Ví dụ ngân hàng đã ghi Nợ 8.000.000 đồng của A nhưng ngân hàng nhận chưa xác nhận ghi Có. Bút toán khái quát tại ngân hàng gửi có thể là:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 8.000.000 | |
| Khoản chuyển tiền chờ quyết toán/phải trả | | 8.000.000 |

Khoản chờ cần được theo dõi bằng mã TX-001 và mã tham chiếu của kênh. Retry qua kênh khác hoặc sau chuyển ngày không tạo thêm bút toán Nợ. Nếu ngân hàng nhận xác nhận ghi Có, ngân hàng gửi hoàn tất đối chiếu khoản chuyển theo cơ chế thanh toán. Nếu giao dịch thất bại và tiền được trả lại, thực hiện bút toán hoàn/đảo có liên kết với TX-001.

### Đã ghi Có người thụ hưởng

Nếu người nhận đã được ghi Có, retry phải trả lại trạng thái giao dịch gốc. Không ghi Nợ người gửi thêm và không ghi Có người nhận thêm. Nếu người nhận chưa sử dụng được tiền do phong tỏa, đây là trạng thái khả dụng của tài khoản nhận; không phải lý do để chạy lại khoản chuyển.

### Đã thất bại và hoàn tiền

Nếu có bằng chứng lệnh thất bại, khoản giữ đã được giải phóng hoặc tiền đã được hoàn cho người gửi, lệnh gốc có thể ở trạng thái kết thúc. Nếu khách hàng vẫn muốn thanh toán, ngân hàng cần xác nhận đây là lần thực hiện tiếp theo của cùng ý chí hay một chỉ thị mới theo chính sách. Nếu ngày, số tiền, phí hoặc tỷ giá thay đổi, phải lưu sự đồng ý mới và phê duyệt tương ứng.

## 6. Kiểm tra số dư, hạn mức và quyền khi chuyển ngày

### Số dư khả dụng

Tại thời điểm tiếp nhận, kiểm tra số dư khả dụng và khoản giữ hiện tại. Tại thời điểm thực hiện, kiểm tra lại nếu chính sách yêu cầu hoặc lệnh đã qua ngày. Không lấy số dư khả dụng trước khi giữ tiền làm căn cứ cho một lệnh retry mới.

Nếu một lệnh gốc đã giữ 8 triệu đồng và khách hàng tạo thêm một chỉ thị độc lập 8 triệu đồng, hệ thống phải tính khoản giữ đầu tiên khi kiểm tra khả năng chi của lệnh thứ hai. Nếu số dư khả dụng không đủ, lệnh thứ hai bị từ chối hoặc xử lý theo hạn mức thấu chi hợp lệ.

### Hạn mức ngày và ngày nghiệp vụ

Hạn mức có thể được tính theo ngày lịch, ngày nghiệp vụ, ngày ghi Nợ hoặc theo chu kỳ riêng của sản phẩm. Ngân hàng phải xác định ngày nào được dùng để cộng dồn giao dịch.

- Retry cùng chỉ thị không được tính như một giao dịch chi mới lần thứ hai.
- Nếu lệnh được ghi Nợ ở ngày D+1, quy tắc hạn mức phải xác định khoản đó tính vào ngày D hay D+1.
- Nếu lệnh được giữ tiền ở ngày D và ghi Nợ ở D+1, không cộng trùng cả khoản giữ lẫn khoản ghi Nợ vào hạn mức nếu chính sách định nghĩa đây là cùng nghĩa vụ.
- Hai chỉ thị riêng được xác nhận độc lập phải được tính riêng vào hạn mức theo ngày/quy tắc áp dụng.
- Nếu hạn mức đã thay đổi hoặc bị thu hồi qua ngày, phải áp dụng quy tắc hiệu lực và kiểm tra lại trước khi thực hiện.

### Hiệu lực phê duyệt

Phê duyệt phải gắn với chỉ thị và phiên bản dữ liệu. Nếu lệnh qua ngày nhưng không đổi nội dung, phê duyệt có thể tiếp tục hiệu lực nếu chính sách cho phép. Nếu phê duyệt hết hạn, người duyệt bị thu hồi quyền hoặc điều kiện giao dịch thay đổi, cần phê duyệt/xác nhận lại.

Việc xác nhận lại do hết hạn không được tạo ra khoản ghi Nợ mới. Hệ thống phải giữ liên kết với lệnh gốc và kiểm soát rằng chỉ một lần thực hiện tài chính được phép phát sinh.

### Tài khoản nguồn bị khóa hoặc phong tỏa sau khi gửi

Nếu tài khoản bị khóa sau khi lệnh được tiếp nhận nhưng trước ghi Nợ, phải xét thời điểm hiệu lực của quyết định khóa và quy tắc lệnh đang chờ. Nếu đã ghi Nợ trước thời điểm khóa, không tự đảo chỉ vì tài khoản bị khóa sau đó. Mọi quyết định phải căn cứ thời gian và trạng thái giao dịch.

## 7. Phân biệt retry với hai lệnh hợp lệ

Đây là kiểm soát cốt lõi. Cùng một tài khoản có thể bị ghi Nợ hai lần hợp lệ nếu khách hàng xác nhận hai lệnh riêng. Ngược lại, một lệnh bị gửi lại nhiều lần chỉ được tạo một lần tác động tài chính.

### Một lệnh được gửi lại qua kênh khác

Khách hàng xác nhận chuyển 6.000.000 đồng cho đối tác Y trên Internet Banking. Ngân hàng đã ghi Nợ nhưng phản hồi bị timeout. Khách hàng đăng nhập mobile và gửi lại cùng khoản với mục đích tiếp tục lệnh trước. Hai lần gửi phải liên kết cùng mã chỉ thị nghiệp vụ. Kết quả đúng là một lần ghi Nợ 6.000.000 đồng và một kết quả thanh toán.

### Hai lệnh hợp lệ cùng trừ một tài khoản

Khách hàng có số dư khả dụng 30.000.000 đồng. Họ xác nhận hai khoản thanh toán độc lập: 6.000.000 đồng cho hóa đơn Y-101 và 6.000.000 đồng cho hóa đơn Y-102. Hai chỉ thị có mã riêng và được xác nhận riêng, dù cùng người nhận. Nếu đủ số dư và hạn mức, ngân hàng ghi Nợ tổng cộng 12.000.000 đồng. Đây là hai giao dịch hợp lệ.

### Bảng phân biệt

| Dấu hiệu | Retry cùng chỉ thị | Hai lệnh hợp lệ |
|---|---|---|
| Ý chí khách hàng | Một lần xác nhận; các lần sau nhằm kiểm tra/tiếp tục lệnh đó | Hai lần xác nhận độc lập |
| Mã chỉ thị nghiệp vụ | Cùng mã gốc | Hai mã riêng |
| Mã yêu cầu kênh | Có thể khác nhau giữa mobile, web, quầy | Có thể khác nhau và gắn với hai chỉ thị |
| Ngày tiếp nhận | Có thể qua hai ngày lịch/ngày nghiệp vụ | Có thể cùng ngày hoặc khác ngày |
| Ghi Nợ | Tối đa một lần cho lệnh gốc | Mỗi lệnh một lần |
| Giữ tiền | Một khoản giữ cho chỉ thị; không giữ lặp | Mỗi chỉ thị giữ riêng nếu sản phẩm áp dụng |
| Hạn mức | Không tính retry như giao dịch mới lần hai | Cộng dồn cả hai theo quy tắc |
| Đối soát | Một bộ bút toán với nhiều dấu vết lần gửi | Hai bộ bút toán và hai mã giao dịch |

### Khi dữ liệu giống nhau nhưng không rõ ý định

Nếu hai yêu cầu có cùng tài khoản nguồn, người thụ hưởng, số tiền và nội dung nhưng không có mã chỉ thị liên kết, nhân viên cần hỏi khách hàng và tra cứu các kênh. Không tự động gộp chỉ vì dữ liệu trùng. Nếu khách hàng xác nhận đó là hai khoản riêng, lưu bằng chứng xác nhận và tạo hai chỉ thị. Nếu xác nhận là lệnh cũ, gắn yêu cầu mới vào mã gốc và trả trạng thái cũ.

## 8. Trạng thái nghiệp vụ xuyên kênh và qua ngày

Các kênh phải hiển thị nhất quán trạng thái của cùng một chỉ thị. Một trạng thái ở mobile không được nói “thất bại” trong khi quầy nhìn thấy “đã ghi Nợ, chờ đối tác”, trừ khi thông báo giải thích đúng phạm vi.

| Trạng thái | Ý nghĩa | Cách xử lý khi khách hàng retry |
|---|---|---|
| Mới tạo/chưa tiếp nhận | Chưa có bằng chứng ngân hàng nhận lệnh | Kiểm tra kênh và mã yêu cầu; chỉ tạo chỉ thị khi xác nhận chưa có lệnh gốc |
| Đã tiếp nhận | Ngân hàng đã nhận chỉ thị | Tra cứu lệnh gốc, không tạo lệnh mới |
| Chờ xác thực/phê duyệt | Chưa đủ điều kiện thực hiện | Tiếp tục xác thực/phê duyệt trên lệnh gốc |
| Đã giữ tiền | Số dư khả dụng đã giảm | Không tạo khoản giữ thứ hai |
| Đã ghi Nợ | Số dư sổ cái người gửi đã giảm | Tra cứu kết quả thanh toán; không ghi Nợ lại |
| Đã gửi/đối tác chấp nhận | Lệnh đang ở kênh thanh toán hoặc đối tác | Tra cứu mã tham chiếu và trạng thái cuối |
| Chờ quyết toán/ghi Có | Chưa có kết quả cuối | Giữ trạng thái chờ, mở tra soát khi quá hạn |
| Đã ghi Có người nhận | Tài khoản đích đã tăng số dư | Trả kết quả cũ; không gửi lại khoản thanh toán |
| Bị từ chối trước ghi Nợ | Chưa phát sinh ghi Nợ | Có thể lập lại theo quy trình nếu khách hàng xác nhận, liên kết lịch sử |
| Đã hoàn/đảo | Tiền đã được hoàn theo căn cứ | Lệnh cũ kết thúc; lệnh mới phải có chỉ thị riêng hoặc tái xác nhận theo chính sách |
| Chưa rõ kết quả | Chưa đủ bằng chứng xác định | Không tạo lệnh mới; tra cứu và đối soát trước |
| Chờ ngày thực hiện tiếp theo | Lệnh được xếp vào phiên/ngày sau theo quy tắc | Tiếp tục lệnh gốc; không tạo lệnh mới vì đổi ngày |

Không dùng một trạng thái FAILED cho mọi trường hợp timeout. Timeout chỉ nói rằng kênh chưa nhận được phản hồi trong thời gian mong đợi; không chứng minh giao dịch không được xử lý.

## 9. Xử lý giao dịch chưa rõ kết quả sau chuyển ngày

### Các nguồn cần tra cứu

- Lịch sử lệnh tại kênh đầu tiên và kênh retry.
- Mã chỉ thị gốc, mã yêu cầu từng kênh và mã giao dịch ngân hàng.
- Trạng thái giữ tiền, ghi Nợ và số dư tài khoản nguồn.
- Mã tham chiếu của hệ thống thanh toán/đối tác.
- Kết quả chấp nhận, quyết toán, ghi Có hoặc trả lại.
- Sổ phụ tài khoản, sổ cái và tài khoản chuyển tiền chờ.
- Ngày nghiệp vụ, ngày ghi sổ, ngày giá trị và lịch cut-off.
- Phí, tỷ giá và trạng thái phê duyệt.

### Nếu lệnh đã ghi Nợ nhưng chưa rõ kết quả

Giữ nguyên mã lệnh gốc và mở tra soát. Không tạo chỉ thị mới để thử lại. Xác định tiền đang ở tài khoản chuyển chờ, đã quyết toán hay đã ghi Có tại ngân hàng nhận. Nếu kết quả thành công, cập nhật lệnh gốc. Nếu thất bại và tiền được trả lại, ghi nhận hoàn/đảo một lần. Nếu chưa thể kết luận, tiếp tục theo dõi với người phụ trách và thời hạn.

### Nếu lệnh chỉ được giữ tiền

Tra cứu trạng thái thực hiện trước khi giải phóng khoản giữ, nhất là khi khoản giữ qua thời điểm hết hạn hoặc chuyển ngày. Nếu lệnh chưa được gửi và bị hủy hợp lệ, giải phóng giữ. Nếu lệnh đã được gửi nhưng phản hồi chậm, không giải phóng chỉ vì đã qua nửa đêm nếu quy tắc yêu cầu giữ cho đến khi có kết quả.

### Nếu ngân hàng nhận đã ghi Có nhưng phản hồi bị mất

Ngân hàng gửi tra cứu theo mã gốc. Khi nhận bằng chứng ghi Có, cập nhật lệnh ban đầu và phát hành thông báo/xác nhận lại cho khách hàng. Không ghi Nợ người gửi hoặc ghi Có người nhận lần nữa.

### Nếu lệnh bị từ chối chắc chắn trước ghi Nợ

Thông báo lý do từ chối và xác nhận số dư không bị trừ. Nếu khách hàng vẫn muốn chuyển tiền, tiếp nhận lệnh mới hoặc lần thử mới theo quy trình, kiểm tra lại ngày thực hiện, hạn mức, phí và tỷ giá. Lịch sử từ chối của lệnh trước vẫn phải được lưu để tra cứu.

## 10. Bút toán và đối soát khi lệnh qua ngày

### Bút toán giữ tiền

Khoản giữ thường làm giảm số dư khả dụng nhưng chưa làm thay đổi số dư sổ cái. Nếu hệ thống kế toán theo dõi ngoại bảng hoặc sổ phụ giữ tiền, khoản này phải có mã tham chiếu, số tiền và thời hạn.

Ví dụ tài khoản A có số dư sổ cái 25.000.000 đồng. Ngân hàng giữ 8.000.000 đồng cho TX-001:

| Chỉ tiêu | Trước giữ | Sau giữ |
|---|---:|---:|
| Số dư sổ cái | 25.000.000 | 25.000.000 |
| Khoản giữ TX-001 | 0 | 8.000.000 |
| Số dư khả dụng (không có khoản khác) | 25.000.000 | 17.000.000 |

Retry cùng TX-001 vào ngày D+1 không làm khoản giữ tăng lên 16.000.000 đồng.

### Bút toán ghi Nợ

Khi lệnh được ghi Nợ, bút toán minh họa:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 8.000.000 | |
| Tiền chuyển đi/chờ quyết toán | | 8.000.000 |

Khoản giữ được tất toán khi chuyển thành ghi Nợ. Số dư sổ cái và khả dụng giảm theo đúng số tiền; không trừ thêm lần nữa do retry.

### Bút toán hoàn tiền

Nếu lệnh thất bại sau khi đã ghi Nợ và tiền được hoàn về, bút toán khái quát:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền nhận trả về/tài khoản chuyển chờ | 8.000.000 | |
| Tiền gửi phải trả khách hàng A | | 8.000.000 |

Nếu tiền chưa thực sự quay về nhưng có căn cứ ghi nhận khoản phải thu, cách hạch toán phải theo chính sách kế toán và phê duyệt; không tự ghi Có khách hàng để làm số dư khớp. Bút toán hoàn phải tham chiếu TX-001 và mã giao dịch trả lại.

### Đối soát giữa ngày D và D+1

Cuối ngày D, lập danh sách lệnh đã tiếp nhận nhưng chưa kết thúc, gồm trạng thái giữ tiền, ghi Nợ, gửi đi, đối tác chấp nhận, quyết toán và ghi Có. Đầu ngày D+1, đối chiếu danh sách này với:

- Giao dịch đã ghi sổ trong ngày D+1.
- Phản hồi đến muộn từ ngân hàng nhận hoặc hệ thống thanh toán.
- Các khoản giữ còn hiệu lực hoặc đã giải phóng.
- Tài khoản chuyển tiền chờ và khoản trả lại.
- Các yêu cầu retry qua kênh khác.

Không tạo lại giao dịch chỉ vì danh sách ngày D chưa có kết quả cuối. Không bỏ sót giao dịch do bộ lọc ngày D+1 không hiển thị các lệnh khởi tạo ngày D. Mã chỉ thị gốc phải cho phép tìm kiếm xuyên ngày.

## 11. Phí, tỷ giá và ngày giá trị

Khi một lệnh qua ngày, các điều kiện tài chính có thể thay đổi. Ngân hàng phải xác định hợp đồng quy định giữ nguyên điều kiện ban đầu hay áp dụng điều kiện tại ngày thực hiện.

### Phí

Nếu phí đã thu khi ghi Nợ, retry không thu phí lần hai. Nếu phí mới chỉ được dự tính hoặc giữ, cần chuyển trạng thái khoản phí cùng với khoản giữ. Nếu lệnh bị từ chối trước khi phát sinh sự kiện thu phí, không thu phí hoàn tất. Nếu có phí tra soát hoặc phí xử lý riêng, phải có căn cứ và thông báo.

### Tỷ giá

Nếu tỷ giá đã khóa khi khách hàng xác nhận và còn hiệu lực, giữ điều kiện đã thỏa thuận. Nếu tỷ giá chỉ có hiệu lực trong một khoảng thời gian và đã hết hạn, phải báo tỷ giá mới và xin xác nhận trước khi thực hiện nếu số tiền quy đổi thay đổi. Không tự tạo một giao dịch mới với tỷ giá mới trong khi lệnh cũ vẫn đang ở trạng thái chưa rõ.

### Ngày giá trị

Ngày giá trị không tự động bằng ngày khách hàng retry. Nếu lệnh được tiếp nhận ngày D nhưng thực hiện ngày D+1 do cut-off, ngày giá trị phải theo quy tắc kênh và điều khoản sản phẩm. Nếu khách hàng chủ động đổi ngày thanh toán, ghi nhận thay đổi như một điều chỉnh có xác nhận và phê duyệt phù hợp.

## 12. Khi tải giao dịch tăng cao

Trong giờ cao điểm hoặc thời điểm chốt ngày, nhiều kênh có thể gửi cùng một chỉ thị gần như đồng thời. Ngân hàng cần bảo đảm một chỉ thị chỉ có một tác động tài chính, kể cả khi mobile, web, quầy và API cùng gửi lại. Đồng thời, hai chỉ thị độc lập phải được xử lý riêng nếu khách hàng thực sự xác nhận cả hai.

Các yêu cầu nghiệp vụ cần giữ:

- Mã chỉ thị nghiệp vụ phải dùng chung xuyên kênh; mã yêu cầu kênh được liên kết về mã gốc.
- Retry đồng thời cùng mã không tạo thêm khoản giữ, ghi Nợ, ghi Có hoặc thu phí.
- Hai mã chỉ thị riêng được xác nhận độc lập phải kiểm tra số dư và hạn mức như hai giao dịch riêng.
- Số dư khả dụng phải tính cả các khoản giữ và giao dịch đã cam kết nhưng chưa ghi sổ theo quy tắc.
- Khi lệnh qua ngày, hệ thống phải giữ ngày tiếp nhận, ngày nghiệp vụ, ngày ghi sổ và ngày giá trị riêng biệt.
- Hạn mức ngày phải được tính theo quy tắc đã công bố; retry không bị cộng hai lần.
- Nếu phê duyệt hết hiệu lực hoặc điều kiện phí/tỷ giá thay đổi, yêu cầu xác nhận lại nhưng vẫn liên kết lệnh gốc.
- Timeout sau khi gửi đi phải đưa lệnh vào trạng thái chưa rõ kết quả, không mặc định thất bại.
- Tra cứu trạng thái phải hoạt động xuyên kênh và xuyên ngày bằng mã chỉ thị gốc.
- Đối soát cuối ngày phải tìm được các lệnh từ ngày trước còn chờ, khoản giữ tồn, khoản chuyển chờ và phản hồi đến muộn.

Ngân hàng nên đặt mục tiêu độ trễ theo từng kênh cho tiếp nhận, tra cứu trạng thái, ghi Nợ và cập nhật kết quả. Theo dõi p95/p99, tỷ lệ timeout, tỷ lệ retry, số lệnh trùng được phát hiện, số lần ghi Nợ trùng, tuổi khoản chờ và thời gian đối soát. Không đánh giá hiệu năng chỉ bằng tốc độ trả phản hồi nếu số dư hoặc trạng thái tài chính không chính xác.

## 13. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra retry xuyên kênh, chuyển ngày, số dư, hạn mức, phí và kết quả thanh toán. Giờ cut-off, lịch ngày làm việc, thời hạn giữ tiền, ngày giá trị và hiệu lực phê duyệt phải lấy từ sản phẩm và quy định của ngân hàng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| RI-01 | Khách hàng gửi một lệnh trên mobile và không nhận phản hồi | Có mã chỉ thị gốc để tra cứu; không tự kết luận thất bại |
| RI-02 | Khách hàng gửi lại cùng ý chí trên Internet Banking với mã yêu cầu kênh mới | Liên kết về chỉ thị gốc; không tạo khoản ghi Nợ mới |
| RI-03 | Khách hàng mang lệnh mobile đến quầy sau nửa đêm | Giao dịch viên tra cứu mã gốc; không tạo lệnh thứ hai nếu khách hàng muốn tiếp tục lệnh cũ |
| RI-04 | Cùng chỉ thị được gửi đồng thời từ hai kênh | Chỉ một lần giữ tiền/ghi Nợ; hai kênh nhận cùng trạng thái gốc |
| RI-05 | Hai chỉ thị riêng có cùng tài khoản nguồn, người nhận và số tiền | Xử lý riêng nếu khách hàng xác nhận độc lập và đủ điều kiện |
| RI-06 | Cùng số tiền/người nhận nhưng không rõ là retry hay lệnh mới | Chuyển xác minh; không tự động gộp hoặc ghi Nợ thêm |
| RI-07 | Lệnh được tiếp nhận trước cut-off, phản hồi đến sau cut-off | Giữ mã và ngày tiếp nhận gốc; cập nhật kết quả muộn trên cùng giao dịch |
| RI-08 | Lệnh sau cut-off được xếp sang ngày nghiệp vụ tiếp theo | Hiển thị chờ ngày xử lý tiếp theo; không tạo lệnh mới |
| RI-09 | Retry vào ngày nghỉ hoặc sau cuối tuần | Tra cứu/tiếp tục lệnh gốc; áp dụng lịch xử lý theo kênh |
| RI-10 | Lệnh đã giữ tiền trước chuyển ngày | Số dư khả dụng chỉ giảm một lần; retry không tạo khoản giữ thứ hai |
| RI-11 | Khoản giữ hết hạn nhưng kết quả lệnh chưa rõ | Tra cứu trạng thái thanh toán trước khi giải phóng hoặc giữ lại |
| RI-12 | Lệnh đã ghi Nợ ngày D, retry ngày D+1 | Không ghi Nợ lần hai; cập nhật trạng thái của lệnh ngày D |
| RI-13 | Lệnh đã ghi Có người nhận nhưng phản hồi bị mất | Tra cứu và trả trạng thái cũ; không ghi Có lần hai |
| RI-14 | Lệnh bị từ chối chắc chắn trước ghi Nợ | Không thay đổi số dư; nếu khách hàng lập lại, lưu liên kết với lịch sử từ chối |
| RI-15 | Lệnh đã ghi Nợ và bị trả lại sau đó | Hoàn/đảo một lần, tham chiếu giao dịch gốc |
| RI-16 | Lệnh qua ngày nhưng phê duyệt còn hiệu lực và nội dung không đổi | Tiếp tục theo chính sách; không yêu cầu tạo chỉ thị mới |
| RI-17 | Phê duyệt hết hiệu lực trước ngày thực hiện | Yêu cầu phê duyệt lại theo quyền; không ghi Nợ trước phê duyệt |
| RI-18 | Thay đổi tài khoản nhận hoặc số tiền sau khi gửi | Tạo thay đổi/phiên bản có xác nhận và phê duyệt phù hợp; không ghi đè lệnh gốc |
| RI-19 | Hạn mức tính theo ngày nghiệp vụ và lệnh chuyển từ D sang D+1 | Tính hạn mức đúng ngày theo chính sách; retry không tính thành giao dịch thứ hai |
| RI-20 | Hai lệnh riêng cùng tài khoản nguồn được xử lý qua hai ngày | Mỗi lệnh được tính hạn mức theo ngày ghi nhận quy định; không gộp hai ý chí |
| RI-21 | Phí đã thu ở lần xử lý đầu | Retry không thu phí lần hai |
| RI-22 | Tỷ giá khóa ban đầu còn hiệu lực khi retry | Dùng đúng tỷ giá đã thỏa thuận |
| RI-23 | Tỷ giá cũ hết hiệu lực và số tiền quy đổi thay đổi | Thông báo và lấy xác nhận mới theo chính sách; vẫn liên kết lệnh gốc |
| RI-24 | Giao dịch chưa rõ kết quả tại thời điểm chốt ngày | Đưa vào danh sách tồn, có mã, số tiền, trạng thái và người phụ trách |
| RI-25 | Đầu ngày D+1 có phản hồi muộn cho lệnh ngày D | Cập nhật cùng mã gốc; không tạo giao dịch mới |
| RI-26 | Đối soát cuối ngày phát hiện lệnh đã ghi Nợ nhưng chưa có ghi Có | Theo dõi tài khoản chuyển chờ và mở tra soát; không tự ghi Nợ lại |
| RI-27 | Nhiều lệnh đồng thời dùng cùng số dư khả dụng | Không chấp nhận tổng cam kết vượt số dư/hạn mức được phép |
| RI-28 | Tải cao làm timeout trên một kênh | Kênh khác tra cứu được trạng thái gốc; retry không tạo bút toán trùng |
| RI-29 | Khách hàng xác nhận rõ lệnh thứ hai là khoản thanh toán mới | Tạo mã chỉ thị riêng và kiểm tra số dư/hạn mức như giao dịch mới |
| RI-30 | Kết quả tra soát xác nhận giao dịch đã hoàn tất | Lưu phản hồi, cập nhật trạng thái gốc và thông báo khách hàng qua các kênh |

Một ca nghiệm thu cần kiểm tra mã chỉ thị nghiệp vụ, mã yêu cầu từng kênh, thời điểm tiếp nhận, ngày nghiệp vụ, ngày ghi sổ, ngày giá trị, trạng thái giữ tiền/ghi Nợ/ghi Có, số dư sổ cái, số dư khả dụng, hạn mức, phí, tỷ giá, phê duyệt và mã tham chiếu thanh toán. Với giao dịch qua ngày, phải kiểm tra cả danh sách tồn ngày D và kết quả cập nhật ngày D+1.

## 14. Những lỗi nghiệp vụ cần tránh

- Tạo lệnh mới khi khách hàng chỉ muốn tra cứu hoặc gửi lại lệnh gốc qua kênh khác.
- Coi mã yêu cầu của kênh mới là bằng chứng khách hàng có ý chí thanh toán mới.
- Tự gộp hai lệnh hợp lệ vì trùng số tiền, người thụ hưởng và ngày.
- Coi timeout hoặc không nhận được phản hồi trước cut-off là giao dịch thất bại.
- Coi ngày lịch đổi sang D+1 là lệnh gốc tự kết thúc.
- Ghi Nợ hoặc giữ tiền hai lần khi cùng chỉ thị được gửi qua nhiều kênh.
- Thu phí hai lần hoặc áp dụng tỷ giá mới mà không thông báo/xác nhận.
- Tính retry thành giao dịch mới trong hạn mức ngày.
- Dùng ngày tiếp nhận thay cho ngày ghi sổ hoặc ngày giá trị.
- Giải phóng khoản giữ qua đêm khi chưa tra cứu trạng thái thanh toán.
- Để lệnh ngày D không được tra cứu trong danh sách tồn ngày D+1.
- Dùng phê duyệt hết hạn hoặc đã bị thu hồi để thực hiện lệnh sau chuyển ngày.
- Hoàn tiền khi chưa xác định giao dịch đã được ghi Có hay quyết toán chưa.
- Chỉ đối soát tổng ngày mà không truy vết từng mã chỉ thị và bút toán.

Retry qua kênh khác hoặc sau chuyển ngày phải tiếp tục cùng chỉ thị nghiệp vụ nếu khách hàng không tạo ý chí thanh toán mới. Ngân hàng cần giữ liên kết mã xuyên kênh, bảo toàn điều kiện đã xác nhận, kiểm tra lại hạn mức và phê duyệt theo ngày thực hiện, đồng thời chỉ ghi Nợ một lần. Hai lệnh riêng được khách hàng xác nhận độc lập vẫn phải được xử lý và đối soát riêng, kể cả khi chúng giống nhau về tài khoản, người nhận và số tiền.
