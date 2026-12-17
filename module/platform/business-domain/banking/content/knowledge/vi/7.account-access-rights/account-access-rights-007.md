# Thu hồi ủy quyền và xử lý lệnh đã được tiếp nhận

Ủy quyền trên tài khoản cho phép một người thực hiện một số hành động thay chủ tài khoản trong phạm vi được xác lập. Khi chủ tài khoản thu hồi ủy quyền, ngân hàng phải chấm dứt quyền của người được ủy quyền theo đúng chủ thể, phạm vi và thời điểm có hiệu lực; đồng thời xác định các lệnh người đó đã gửi trước thời điểm thu hồi đang ở trạng thái nào.

Thu hồi ủy quyền có tác động đến quyền đưa ra chỉ thị trong tương lai. Việc này không tự động xóa lệnh đã được ngân hàng tiếp nhận, không tự đảo bút toán đã ghi sổ và không làm thay đổi số dư hoặc nghĩa vụ hợp đồng. Một lệnh đang chờ có thể cần dừng nếu chưa vượt qua điểm không thể hủy; một lệnh đã ghi nợ hoặc đã gửi sang hệ thống thanh toán phải được xử lý theo trạng thái thực tế và quy tắc tra soát.

Ngân hàng cần tách bạch ba đối tượng: **quyền ủy quyền**, **chỉ thị giao dịch** và **kết quả hạch toán/thanh toán**. Quyền ủy quyền quyết định ai được phép khởi tạo hoặc phê duyệt hành động; chỉ thị giao dịch là yêu cầu cụ thể của khách hàng; bút toán và trạng thái thanh toán phản ánh tiền đã thực sự biến động đến đâu. Không dùng trạng thái của một đối tượng để suy ra trạng thái của hai đối tượng còn lại.

## 1. Xác định quyền ủy quyền trên tài khoản

Ủy quyền phải xác định được ai trao quyền, ai nhận quyền, tài khoản hoặc sản phẩm nào chịu tác động, người được ủy quyền được thực hiện hành động gì và quyền có hiệu lực trong khoảng thời gian nào.

### Các bên và căn cứ ủy quyền

| Thành phần | Nội dung cần xác định |
|---|---|
| Chủ tài khoản/người có quyền trao ủy quyền | Người có quyền hợp pháp đối với tài khoản và có thẩm quyền xác lập hoặc thu hồi ủy quyền |
| Người được ủy quyền | Danh tính, giấy tờ định danh, thông tin liên hệ và trạng thái xác minh |
| Căn cứ ủy quyền | Văn bản ủy quyền, hồ sơ đại diện, thỏa thuận hoặc phương thức xác lập được ngân hàng chấp nhận |
| Phạm vi | Tài khoản, sản phẩm, loại giao dịch, số tiền, kênh, quyền xem thông tin, quyền tạo lệnh, quyền ký hoặc phê duyệt |
| Thời hạn | Ngày bắt đầu, ngày kết thúc, điều kiện chấm dứt và thời điểm hiệu lực theo múi giờ nghiệp vụ |
| Điều kiện kiểm soát | Chữ ký, xác thực, yêu cầu đồng thuận, hạn mức, cấp phê duyệt và các giới hạn khác |
| Lịch sử | Người lập, người kiểm tra, người phê duyệt, thời điểm và bằng chứng thay đổi |

Người được ủy quyền không trở thành chủ tài khoản chỉ vì được quyền giao dịch. Tiền trên tài khoản vẫn thuộc quyền lợi của chủ tài khoản theo hợp đồng và pháp luật áp dụng. Người được ủy quyền không được vượt quá phạm vi, thời hạn hoặc giới hạn đã được chấp thuận.

### Các dạng quyền thường gặp

| Dạng quyền | Ví dụ | Điều cần kiểm soát |
|---|---|---|
| Tra cứu | Xem số dư, sao kê hoặc thông tin tài khoản | Phạm vi dữ liệu được xem và thời hạn truy cập |
| Khởi tạo giao dịch | Lập lệnh chuyển tiền hoặc yêu cầu dịch vụ | Tài khoản nguồn, người thụ hưởng, hạn mức và kênh |
| Ký/chấp thuận | Xác nhận lệnh hoặc chứng từ | Mẫu chữ ký, phương thức xác thực và quy tắc đồng ký |
| Giao dịch tại quầy | Rút tiền, nộp hồ sơ hoặc yêu cầu thay đổi thông tin | Danh tính, phạm vi được ghi trong văn bản và loại giao dịch |
| Quản lý sản phẩm | Yêu cầu thay đổi thông tin hoặc xử lý tiền gửi theo phạm vi được phép | Quyền thay đổi điều kiện sản phẩm và yêu cầu phê duyệt |

Một giấy ủy quyền có thể chỉ cho phép tra cứu và nộp hồ sơ, không cho phép rút tiền hoặc chuyển tiền. Ngân hàng phải kiểm tra hành động cụ thể đang yêu cầu thay vì chỉ xác nhận rằng người đó “có ủy quyền”.

### Phân biệt ủy quyền với các quyền khác

- **Đồng chủ tài khoản:** quyền của từng chủ tài khoản phát sinh từ hợp đồng và quy tắc đồng sở hữu; không phải mọi trường hợp đều là ủy quyền.
- **Người đại diện theo pháp luật/người giám hộ:** quyền được xác lập theo căn cứ pháp lý tương ứng, phạm vi và thời hạn có thể khác giấy ủy quyền thông thường.
- **Người được ủy quyền:** quyền phụ thuộc văn bản hoặc phương thức ủy quyền được ngân hàng chấp nhận.
- **Người thụ hưởng:** người nhận tiền của một giao dịch, không vì thế có quyền thao tác trên tài khoản nguồn.
- **Nhân viên ngân hàng:** quyền truy cập và xử lý phát sinh từ vai trò nội bộ; không phải quyền thay mặt khách hàng đưa ra chỉ thị.

Thu hồi một giấy ủy quyền không tự chấm dứt quyền độc lập của đồng chủ tài khoản hoặc người đại diện khác. Nếu nhiều người có quyền cùng lúc, cần xác định quyền nào bị thu hồi và quyền nào tiếp tục có hiệu lực.

## 2. Điều kiện và thời điểm thu hồi

### Ai có quyền yêu cầu thu hồi?

Ngân hàng phải xác minh người yêu cầu có thẩm quyền thu hồi. Thông thường, đó là chủ tài khoản hoặc người có quyền hợp pháp đã xác lập ủy quyền; trong trường hợp đặc biệt có thể là người đại diện hợp pháp, cơ quan có thẩm quyền hoặc chủ thể khác theo quy định áp dụng.

Người được ủy quyền có thể đề nghị chấm dứt quyền của chính mình theo quy trình của ngân hàng. Việc người được ủy quyền trả lại giấy tờ hoặc thông báo không tiếp tục làm việc không thay thế việc ngân hàng cập nhật trạng thái và thông báo kết quả thu hồi cho các bên liên quan.

Nhân viên tiếp nhận không được tự thu hồi quyền chỉ dựa trên lời nói của người không được xác minh. Nếu có tranh chấp, thông tin về mất năng lực, qua đời, thay đổi người đại diện, quyết định của cơ quan có thẩm quyền hoặc dấu hiệu lạm dụng, phải chuyển cấp kiểm soát để xác định căn cứ và phạm vi xử lý.

### Thông tin cần ghi nhận

Yêu cầu thu hồi cần gắn với:

- Mã khách hàng/CIF và tài khoản/sản phẩm liên quan.
- Mã ủy quyền hoặc căn cứ xác lập quyền.
- Danh tính người yêu cầu và cách xác minh.
- Người được ủy quyền bị thu hồi.
- Toàn bộ quyền bị thu hồi hoặc phần quyền bị thu hẹp.
- Lý do thu hồi và bằng chứng kèm theo.
- Thời điểm tiếp nhận yêu cầu, thời điểm xác minh, thời điểm phê duyệt và thời điểm có hiệu lực.
- Lệnh đang chờ, lệnh định kỳ và giao dịch đã được người đó khởi tạo.

Nếu chỉ thu hồi quyền chuyển tiền nhưng vẫn giữ quyền tra cứu sao kê, phải ghi rõ quyền nào tiếp tục. Nếu thu hồi toàn bộ quyền, hệ thống cần vô hiệu hóa tất cả chức năng thuộc phạm vi ủy quyền đã xác định, gồm quyền tại quầy và kênh điện tử nếu các kênh cùng dựa trên một quyền.

### Thời điểm có hiệu lực

Ngân hàng phải quy định rõ thời điểm quyền bị thu hồi có hiệu lực: khi tiếp nhận hợp lệ, khi xác minh xong, khi cấp có thẩm quyền phê duyệt hay tại thời điểm khác theo căn cứ pháp lý và chính sách. Không tự động lấy thời điểm nhân viên nhập dữ liệu làm thời điểm hiệu lực nếu quy trình quy định mốc khác.

Nếu khách hàng yêu cầu thu hồi có hiệu lực ngay, ngân hàng cần xử lý khẩn theo quy trình và ghi nhận thời điểm thực tế. Nếu yêu cầu có hiệu lực trong tương lai, hệ thống lưu lịch chờ hiệu lực và không áp dụng sớm. Nếu việc thu hồi có hiệu lực hồi tố theo quyết định hợp pháp, phải chuyển kiểm soát để đánh giá riêng các lệnh đã xử lý; không tự sửa lịch sử hệ thống hoặc xóa bút toán.

### Các trạng thái thu hồi

| Trạng thái | Ý nghĩa | Xử lý |
|---|---|---|
| Mới tiếp nhận | Đã nhận đề nghị nhưng chưa xác minh | Ghi nhận người yêu cầu và mã ủy quyền |
| Chờ xác minh | Đang kiểm tra chủ thể, căn cứ và phạm vi | Chưa kết luận thu hồi hợp lệ |
| Chờ phê duyệt | Đủ thông tin nhưng cần cấp có thẩm quyền duyệt | Chờ quyết định |
| Đã duyệt, chờ hiệu lực | Quyết định đã được chấp thuận nhưng chưa đến thời điểm áp dụng | Theo dõi lịch hiệu lực |
| Có hiệu lực | Quyền đã bị thu hồi theo phạm vi và thời điểm được duyệt | Chặn chỉ thị mới thuộc quyền đã thu hồi |
| Thu hồi một phần | Một số quyền bị chấm dứt, quyền khác vẫn còn | Cập nhật chính xác từng quyền còn lại |
| Bị từ chối | Không đủ căn cứ hoặc người yêu cầu không có thẩm quyền | Lưu lý do và thông báo phù hợp |
| Đã hủy yêu cầu | Người có thẩm quyền rút yêu cầu trước khi có hiệu lực | Giữ lịch sử, quyền hiện hành theo trạng thái hợp lệ trước đó |

Trạng thái yêu cầu thu hồi và trạng thái quyền ủy quyền phải được quản lý riêng. Yêu cầu đang chờ không đồng nghĩa quyền đã bị thu hồi; quyền đã có hiệu lực không phụ thuộc việc khách hàng đã đọc thông báo hay chưa nếu quy tắc hiệu lực đã được xác định.

## 3. Quy trình thu hồi ủy quyền

### Bước 1: Tiếp nhận và xác định đúng quyền

Nhân viên tra cứu CIF, tài khoản, mã ủy quyền, người được ủy quyền, phạm vi và thời hạn hiện tại. Nếu khách hàng có nhiều tài khoản hoặc nhiều văn bản ủy quyền, xác định chính xác quyền cần thu hồi để tránh thu hồi nhầm.

Tạo mã yêu cầu thu hồi ổn định. Nếu khách hàng hoặc nhân viên gửi lại cùng yêu cầu do mất phản hồi, tra cứu mã gốc để không tạo nhiều yêu cầu thu hồi độc lập hoặc cập nhật quyền nhiều lần.

### Bước 2: Xác minh người yêu cầu và căn cứ

Đối chiếu giấy tờ, chữ ký hoặc phương thức xác thực của chủ tài khoản. Kiểm tra quyền đại diện của người yêu cầu nếu người đó không phải chủ tài khoản. Đối chiếu văn bản ủy quyền hiện tại, các điều khoản chấm dứt và yêu cầu đồng thuận nếu tài khoản có nhiều chủ sở hữu.

Nếu có tranh chấp hoặc căn cứ không rõ, chuyển kiểm soát. Không tự kết luận rằng một email hoặc cuộc gọi từ số chưa xác minh đủ để chấm dứt quyền.

### Bước 3: Xác định phạm vi và thời điểm

Lập danh sách quyền bị thu hồi theo từng tài khoản, sản phẩm và kênh. Xác định quyền nào tiếp tục, quyền nào dừng, thời điểm hiệu lực và có cần thông báo cho đơn vị vận hành khác hay không.

Nếu thu hồi một phần, kiểm tra các tổ hợp quyền còn lại có còn đáp ứng quy tắc sản phẩm hay không. Ví dụ, nếu một tài khoản yêu cầu hai chữ ký để duyệt lệnh, việc thu hồi một người ký có thể khiến lệnh mới không còn đủ điều kiện phê duyệt cho đến khi chủ tài khoản đăng ký lại người có quyền.

### Bước 4: Rà soát lệnh và chỉ thị đang tồn tại

Tra cứu các lệnh do người được ủy quyền khởi tạo, đã ký hoặc đang chờ duyệt; các lệnh chuyển tiền định kỳ; yêu cầu rút tiền, tất toán, thay đổi thông tin và yêu cầu dịch vụ khác. Với mỗi lệnh, ghi trạng thái tại thời điểm thu hồi và khả năng dừng theo quy trình.

Không đánh đồng “đã gửi”, “đã tiếp nhận”, “đã phê duyệt”, “đã ghi nợ” và “đã thanh toán”. Đây là các mốc nghiệp vụ khác nhau và quyết định xử lý khác nhau.

### Bước 5: Phê duyệt và cập nhật quyền

Người đúng thẩm quyền phê duyệt yêu cầu theo chính sách. Khi đến thời điểm có hiệu lực, hệ thống cập nhật trạng thái quyền, vô hiệu hóa thông tin xác thực hoặc liên kết quyền trên các kênh thuộc phạm vi và lưu lịch sử.

Nếu người được ủy quyền có quyền truy cập trên nhiều kênh, phải kiểm tra tất cả kênh dùng chung quyền: quầy, ngân hàng số, lệnh định kỳ, hồ sơ dịch vụ và chức năng phê duyệt. Không chỉ xóa quyền trên một màn hình mà để kênh khác tiếp tục chấp nhận chỉ thị.

### Bước 6: Xử lý lệnh theo trạng thái

Đối chiếu từng lệnh với thời điểm hiệu lực thu hồi. Dừng lệnh chưa được chấp nhận hoặc chưa vượt qua bước kiểm tra bắt buộc nếu người khởi tạo không còn quyền. Với lệnh đã được chấp nhận, đã phê duyệt hoặc đã ghi sổ, áp dụng quy tắc tại phần 4; không tự động hủy mọi lệnh cũ.

### Bước 7: Thông báo và hoàn tất

Thông báo cho chủ tài khoản và người được ủy quyền theo chính sách, nêu phạm vi và thời điểm thu hồi. Đơn vị vận hành cần nhận được thông tin về các lệnh còn mở và người chịu trách nhiệm xử lý.

Hoàn tất khi quyền đã được cập nhật trên các kênh liên quan, lịch sử thu hồi được lưu, lệnh tồn đọng đã được phân loại và trạng thái yêu cầu phản ánh đúng kết quả. Nếu có lệnh chưa rõ kết quả, yêu cầu thu hồi quyền có thể hoàn tất nhưng vụ việc giao dịch phải tiếp tục được theo dõi riêng.

## 4. Xử lý lệnh đã được tiếp nhận theo trạng thái

Thu hồi quyền không có cùng tác động lên mọi lệnh. Cần xét thời điểm chỉ thị được ngân hàng tiếp nhận, thời điểm kiểm tra quyền, thời điểm phê duyệt, thời điểm ghi nợ và kết quả thanh toán.

### Ma trận xử lý

| Trạng thái lệnh tại thời điểm thu hồi có hiệu lực | Cách xử lý nghiệp vụ | Tác động tiền |
|---|---|---|
| Chưa gửi/đang soạn | Người được ủy quyền không còn quyền gửi; từ chối khi lệnh được gửi sau thời điểm hiệu lực | Không giữ tiền, không ghi nợ |
| Đã gửi nhưng chưa được ngân hàng tiếp nhận hợp lệ | Kiểm tra quyền tại điểm tiếp nhận; từ chối nếu người gửi không còn quyền | Không phát sinh bút toán nếu chưa giữ/ghi nợ |
| Đã tiếp nhận, chờ xác minh hoặc chờ phê duyệt | Đánh giá quy tắc về thời điểm kiểm tra quyền; dừng hoặc chuyển kiểm soát nếu lệnh chưa đủ điều kiện | Không ghi nợ nếu chưa qua bước ghi sổ; giải phóng khoản giữ nếu lệnh bị dừng và không còn nghĩa vụ giữ |
| Đã được phê duyệt nhưng chưa ghi nợ | Kiểm tra thời điểm phê duyệt và quy tắc thu hồi; nếu có thể dừng hợp lệ thì dừng trước ghi nợ | Không ghi nợ; giải phóng khoản giữ đúng một lần nếu có |
| Đã giữ tiền nhưng chưa ghi nợ | Xác định lệnh có được tiếp tục không; nếu bị dừng, chuyển trạng thái cuối và giải phóng giữ | Số dư sổ cái không đổi; số dư khả dụng tăng lại khi giữ được giải phóng |
| Đã ghi nợ, đang chờ kết quả thanh toán | Không tự đảo; tra cứu kết quả và thực hiện tra soát theo lệnh gốc | Số dư sổ cái đã giảm; chỉ hoàn/đảo khi có căn cứ |
| Đã gửi sang hệ thống thanh toán, chưa rõ kết quả | Giữ trạng thái chưa rõ; tra cứu đối tác và sổ cái | Không ghi nợ lần hai; không tự hoàn tiền khi chưa rõ |
| Đã thanh toán/hoàn tất trước thời điểm thu hồi | Giữ kết quả và lịch sử; thu hồi chỉ tác động đến chỉ thị trong tương lai | Không thay đổi bút toán đã hoàn tất |

Điểm quyết định là quy tắc ngân hàng đã công bố về thời điểm quyền phải được kiểm tra và thời điểm lệnh trở nên ràng buộc. Không được tự suy luận rằng mọi lệnh đã được gửi trước thời điểm thu hồi đều phải tiếp tục, cũng không được tự suy luận rằng mọi lệnh chưa thanh toán đều có thể hủy.

### Lệnh mới sau thời điểm thu hồi

Khi người đã bị thu hồi quyền gửi lệnh mới, ngân hàng phải từ chối hoặc yêu cầu người có quyền hợp lệ thực hiện lại. Phản hồi cần nêu rõ quyền không còn hiệu lực hoặc không đủ phạm vi, nhưng không tiết lộ dữ liệu nhạy cảm vượt quá nhu cầu thông báo.

Nếu người đó vẫn còn quyền tra cứu nhưng không còn quyền chuyển tiền, hệ thống có thể cho phép tra cứu theo phạm vi còn hiệu lực và chặn riêng hành động chuyển tiền. Không vô hiệu hóa mọi quyền còn lại nếu quyết định chỉ thu hồi một phần.

### Lệnh đã được tiếp nhận trước khi thu hồi

Một lệnh đã được tiếp nhận cần có bản ghi độc lập gồm mã giao dịch, người khởi tạo, quyền được kiểm tra, thời điểm tiếp nhận, tài khoản, số tiền, loại tiền, người thụ hưởng, trạng thái phê duyệt, khoản giữ và bút toán. Khi thu hồi quyền, hệ thống sử dụng bản ghi này để quyết định lệnh tiếp tục, dừng hoặc tra soát.

Nếu chính sách yêu cầu quyền còn hiệu lực tại thời điểm phê duyệt, lệnh đang chờ phê duyệt phải được kiểm tra lại trước khi duyệt. Nếu chính sách quy định lệnh được xem là hợp lệ khi đã được ngân hàng tiếp nhận và xác thực đầy đủ, việc thu hồi sau đó không tự làm mất hiệu lực lệnh; ngân hàng vẫn phải xử lý theo trạng thái thanh toán và các quyền hủy/thu hồi lệnh đã thỏa thuận.

### Lệnh đã ghi nợ

Khi bút toán ghi nợ đã được ghi sổ, số dư sổ cái đã thay đổi. Thu hồi ủy quyền không tự tạo bút toán ghi có để hoàn tiền. Nếu giao dịch thành công, giữ nguyên kết quả. Nếu giao dịch thất bại, thực hiện hoàn/đảo theo quy tắc thanh toán và tham chiếu đến giao dịch gốc. Nếu chưa rõ kết quả, giữ trạng thái chờ tra soát.

Nếu có căn cứ cho rằng người được ủy quyền đã gian lận hoặc vượt phạm vi, chuyển kiểm soát và xử lý khiếu nại/tra soát riêng. Không xóa bút toán hoặc sửa người khởi tạo trong lịch sử để che lấp sự kiện đã xảy ra.

## 5. Lệnh định kỳ và chỉ thị được lập trước

Ủy quyền có thể được dùng để lập chỉ thị lặp lại như chuyển tiền định kỳ, trích nợ, thanh toán hóa đơn hoặc yêu cầu tái tục. Khi thu hồi quyền, cần phân biệt **quyền của người lập chỉ thị** với **chỉ thị định kỳ mà chủ tài khoản đã chấp thuận**.

### Phân loại chỉ thị định kỳ

| Trường hợp | Cách xử lý khi thu hồi ủy quyền |
|---|---|
| Người được ủy quyền chỉ lập yêu cầu nhưng chủ tài khoản chưa xác nhận | Dừng yêu cầu; không kích hoạt chỉ thị định kỳ |
| Chỉ thị định kỳ được lập và phê duyệt hợp lệ theo quyền trước đó | Kiểm tra thỏa thuận: chỉ thị có tiếp tục theo ý chí của chủ tài khoản hay phụ thuộc quyền của người lập |
| Chỉ thị định kỳ gắn trực tiếp với quyền của người được ủy quyền | Dừng các kỳ chưa phát sinh sau thời điểm thu hồi theo quy tắc đã công bố |
| Kỳ thanh toán đã được tạo thành lệnh riêng | Xử lý từng lệnh theo trạng thái tiếp nhận, phê duyệt, ghi nợ và thanh toán |
| Chỉ thị do chính chủ tài khoản xác lập độc lập | Không tự hủy chỉ vì một ủy quyền khác bị thu hồi |

Nếu chỉ thị định kỳ tiếp tục có hiệu lực sau khi thu hồi quyền của người lập, ngân hàng phải có bằng chứng cho thấy chủ tài khoản đã chấp thuận việc tiếp tục. Nếu chỉ thị phụ thuộc quyền của người được ủy quyền, các kỳ chưa tạo lệnh phải dừng. Một kỳ đã tạo thành lệnh giao dịch cần được xử lý riêng theo trạng thái của lệnh đó.

### Lệnh định kỳ đã phát sinh kỳ hiện tại

Ví dụ, lệnh chuyển 3 triệu đồng vào ngày 25 hằng tháng đã được người được ủy quyền lập và phê duyệt. Ngày 24, chủ tài khoản thu hồi ủy quyền; kỳ thanh toán ngày 25 chưa được tạo thành lệnh riêng.

Ngân hàng phải kiểm tra điều khoản chỉ thị định kỳ. Nếu quyền người lập là điều kiện để tiếp tục, dừng kỳ ngày 25 và các kỳ sau, thông báo cho chủ tài khoản. Nếu chủ tài khoản đã phê duyệt chỉ thị như một chỉ thị thường trực độc lập, xử lý theo thỏa thuận đã xác lập và quyền hủy chỉ thị của chủ tài khoản. Không mặc định mọi chỉ thị định kỳ đều tiếp tục hoặc đều bị hủy.

Nếu kỳ ngày 25 đã được tạo thành lệnh, áp dụng ma trận trạng thái ở phần 4. Nếu lệnh đã ghi nợ hoặc kết quả chưa rõ, không tạo lệnh thay thế bằng mã mới.

## 6. Bút toán, số dư và hạn mức

### Thu hồi ủy quyền không phải giao dịch tiền

Thay đổi trạng thái quyền không làm phát sinh bút toán tiền gửi. Nếu không có giao dịch tài chính khác:

- Số dư sổ cái không thay đổi.
- Số dư khả dụng không thay đổi, trừ khi một khoản giữ được giải phóng hợp lệ do lệnh bị dừng.
- Dư nợ, lãi đã phát sinh, phí và nghĩa vụ hợp đồng không tự thay đổi.
- Hạn mức sản phẩm không tự tăng hoặc giảm chỉ vì người được ủy quyền bị thu hồi.
- Quyền tạo lệnh, ký hoặc phê duyệt của người đó bị chấm dứt theo phạm vi và thời điểm hiệu lực.

Nếu hạn mức riêng được cấp cho người được ủy quyền, hạn mức đó có thể bị vô hiệu hóa cùng quyền. Đây là thay đổi hạn mức/quyền sử dụng, không phải bút toán giảm tiền hoặc giảm dư nợ.

### Ví dụ: lệnh bị dừng khi mới giữ tiền

Tài khoản có số dư sổ cái 30 triệu đồng. Người được ủy quyền lập lệnh chuyển 8 triệu đồng; ngân hàng đã giữ 8 triệu đồng nhưng chưa ghi nợ. Số dư khả dụng là 22 triệu đồng.

Thu hồi ủy quyền có hiệu lực và quy tắc cho phép dừng lệnh trước ghi nợ. Ngân hàng chuyển lệnh sang trạng thái bị hủy/dừng, giải phóng khoản giữ đúng một lần. Sau khi giải phóng:

- Số dư sổ cái vẫn là 30 triệu đồng.
- Số dư khả dụng trở lại 30 triệu đồng.
- Không phát sinh bút toán ghi nợ và bút toán hoàn tiền.
- Lịch sử giữ tiền và giải phóng tiền vẫn được lưu để đối soát.

### Ví dụ: lệnh đã ghi nợ trước khi thu hồi

Tài khoản có số dư sổ cái 30 triệu đồng. Lệnh chuyển 8 triệu đồng đã được ghi nợ trước thời điểm thu hồi; số dư sổ cái còn 22 triệu đồng.

Thu hồi ủy quyền không đưa số dư trở lại 30 triệu đồng. Nếu lệnh thành công, giữ nguyên bút toán. Nếu lệnh thất bại và có căn cứ hoàn tiền, ghi bút toán hoàn có liên kết giao dịch gốc. Nếu chưa rõ, giữ trạng thái chờ đối soát; không tự gửi lại lệnh hoặc ghi có tạm để làm số dư hiển thị tăng lên.

### Phân biệt giữ tiền, ghi nợ và hoàn tiền

| Sự kiện | Số dư sổ cái | Số dư khả dụng | Bút toán |
|---|---|---|---|
| Tạo lệnh, chưa giữ tiền | Không đổi | Không đổi | Chưa có bút toán tiền |
| Giữ tiền 8 triệu đồng | Không đổi | Giảm 8 triệu đồng | Ghi nhận khoản giữ theo cơ chế ngân hàng |
| Ghi nợ 8 triệu đồng | Giảm 8 triệu đồng | Giảm theo bút toán và khoản giữ được tất toán | Ghi nợ tiền gửi, ghi nhận đối ứng theo kênh thanh toán |
| Giải phóng khoản giữ chưa ghi nợ | Không đổi | Tăng 8 triệu đồng | Giải phóng giữ; không phải bút toán hoàn tiền |
| Hoàn/đảo sau khi đã ghi nợ | Tăng theo số tiền hoàn được ghi sổ | Tăng tương ứng sau xử lý | Bút toán hoàn/đảo tham chiếu lệnh gốc |

### Hạn mức và quyền phê duyệt

Nếu người được ủy quyền có hạn mức giao dịch riêng, phải vô hiệu hóa hạn mức cùng quyền hoặc điều chỉnh về phạm vi còn được phép tại thời điểm hiệu lực. Hạn mức của chủ tài khoản và hạn mức của người được ủy quyền cần phân biệt. Thu hồi người ký trong mô hình đồng ký có thể khiến lệnh mới không đủ số chữ ký; ngân hàng phải chặn phê duyệt cho đến khi cấu hình người ký hợp lệ.

Không thay đổi hạn mức của toàn bộ tài khoản nếu chỉ thu hồi quyền của một người. Không tự động chuyển quyền phê duyệt sang nhân viên hoặc người được ủy quyền khác. Việc bổ sung người ký mới là một yêu cầu cấp quyền riêng, phải được xác minh và phê duyệt độc lập.

## 7. Phân biệt gửi lại một lệnh và hai lệnh hợp lệ

Khi người được ủy quyền gửi một lệnh nhưng không nhận được phản hồi, họ có thể thử gửi lại. Ngân hàng phải xác định đó là cùng một chỉ thị hay một chỉ thị mới. Thu hồi quyền trong lúc này càng cần giữ mã lệnh gốc để không ghi nợ trùng.

| Tình huống | Dấu hiệu | Kết quả nghiệp vụ |
|---|---|---|
| Retry cùng một lệnh | Cùng mã chỉ thị/mã giao dịch nghiệp vụ; lần gửi sau do timeout hoặc mất phản hồi | Trả trạng thái lệnh gốc; tối đa một lần ghi nợ |
| Hai lệnh hợp lệ | Hai chỉ thị riêng, có mã khác nhau, người có quyền xác nhận riêng từng lệnh | Xử lý độc lập; có thể ghi nợ hai lần nếu đủ số dư, hạn mức và quyền |
| Lệnh gốc chưa rõ kết quả | Đã tiếp nhận hoặc có thể đã ghi nợ nhưng chưa có kết quả cuối | Giữ trạng thái chờ đối soát; không tạo lệnh mới bằng mã khác |

Ví dụ, tài khoản có số dư khả dụng 20 triệu đồng. Người được ủy quyền hợp lệ lập một lệnh 5 triệu đồng. Ngân hàng đã ghi nợ nhưng phản hồi bị mất; người đó gửi lại cùng mã chỉ thị. Hệ thống phải trả trạng thái lệnh gốc và không ghi nợ thêm. Nếu chủ tài khoản trước đó đã xác nhận hai lệnh riêng, mỗi lệnh 5 triệu đồng với hai mã chỉ thị khác nhau, thì hai khoản ghi nợ tổng cộng 10 triệu đồng là hợp lệ nếu mỗi lệnh đáp ứng điều kiện.

Không suy luận hai lệnh là trùng chỉ vì cùng số tiền, tài khoản nguồn và người thụ hưởng. Cũng không coi nhiều thông điệp có cùng mã chỉ thị là nhiều ý chí thanh toán riêng. Bằng chứng xác nhận của chủ thể có quyền và mã chỉ thị là căn cứ để phân biệt.

### Thu hồi quyền khi có lệnh đang chờ

Nếu quyền bị thu hồi trong khi lệnh đang chờ, cần lưu:

- Mã chỉ thị và mã giao dịch gốc.
- Người khởi tạo và căn cứ quyền tại thời điểm gửi.
- Thời điểm tiếp nhận và kết quả kiểm tra quyền.
- Trạng thái phê duyệt, người phê duyệt và thời điểm.
- Thời điểm thu hồi có hiệu lực.
- Trạng thái giữ tiền, ghi nợ và kết quả thanh toán.
- Quyết định tiếp tục, dừng hoặc tra soát cùng người phê duyệt.

Nếu lệnh bị dừng, các lần retry tiếp theo phải nhận cùng trạng thái dừng và không được tạo một lệnh mới. Nếu lệnh đã ràng buộc theo quy tắc ngân hàng, thu hồi quyền chỉ áp dụng cho lệnh tương lai; lệnh hiện tại tiếp tục theo quy trình.

## 8. Giao dịch chưa rõ kết quả và đối soát

### Trạng thái chưa rõ

Giao dịch chưa rõ kết quả có thể phát sinh khi ngân hàng đã ghi nợ hoặc gửi lệnh ra ngoài nhưng không nhận được phản hồi cuối cùng. Thu hồi ủy quyền trong thời gian này không làm rõ kết quả thanh toán. Ngân hàng phải giữ trạng thái chưa rõ và tra cứu bằng mã gốc.

Thông tin cần đối chiếu:

- Mã giao dịch và mã chỉ thị.
- Tài khoản nguồn, số tiền, loại tiền và người thụ hưởng.
- Thời điểm tiếp nhận, thời điểm ghi nợ và tham chiếu hệ thống thanh toán.
- Khoản giữ còn tồn tại hay đã được chuyển thành ghi nợ.
- Kết quả từ ngân hàng nhận hoặc đơn vị thanh toán.
- Người khởi tạo, người phê duyệt và hiệu lực ủy quyền tại các thời điểm liên quan.

Nếu xác nhận thành công, cập nhật lệnh gốc và giữ bút toán đã ghi nhận. Nếu xác nhận thất bại, giải phóng khoản giữ hoặc hoàn/đảo theo trạng thái thực tế. Nếu chưa xác định được, chuyển tra soát, chỉ định người phụ trách và thời hạn xử lý. Không đánh dấu thất bại chỉ để đóng yêu cầu thu hồi; cũng không đánh dấu thành công chỉ vì đối tác đã nhận thông điệp.

### Đối soát cuối ngày

Cuối ngày, đối chiếu danh sách quyền bị thu hồi với lệnh do người được ủy quyền tạo hoặc duyệt. Tìm các sai lệch:

- Lệnh mới được chấp nhận sau thời điểm quyền đã hết hiệu lực.
- Lệnh đang chờ chưa được phân loại sau khi thu hồi.
- Lệnh bị dừng nhưng khoản giữ chưa được giải phóng.
- Lệnh đã ghi nợ nhưng bị hủy trong màn hình mà không có bút toán/tra soát phù hợp.
- Một chỉ thị có nhiều bút toán ghi nợ do retry hoặc xử lý đồng thời.
- Hai chỉ thị độc lập bị gộp nhầm.
- Lệnh định kỳ vẫn tiếp tục dù điều kiện ủy quyền yêu cầu phải dừng.
- Kênh quầy và kênh điện tử có trạng thái quyền không đồng nhất.
- Người được ủy quyền vẫn còn quyền truy cập hoặc phê duyệt ở một hệ thống liên quan.

Mỗi sai lệch cần mã vụ việc, mã quyền, mã lệnh, số tiền, tài khoản, thời điểm, nguồn đối chiếu, nguyên nhân, người xử lý, kết quả và bút toán điều chỉnh nếu có. Không sửa trực tiếp số dư tổng hoặc xóa lịch sử quyền để làm báo cáo khớp.

### Khi tải giao dịch tăng cao

Ngân hàng cần đặt mục tiêu độ trễ riêng cho tiếp nhận yêu cầu thu hồi, xác minh, phê duyệt, cập nhật quyền trên các kênh và kiểm tra lệnh đang chờ. Theo dõi p95/p99, tỷ lệ timeout, số yêu cầu thu hồi tồn đọng, số lệnh được gửi trong khoảng giao thoa với thời điểm hiệu lực và thời gian đóng các vụ việc chưa rõ kết quả.

Trong mọi mức tải:

- Khi quyền thu hồi có hiệu lực, các kênh phải áp dụng nhất quán cùng thời điểm và cùng phạm vi.
- Một lệnh gửi lại phải giữ mã chỉ thị và không được ghi nợ lần hai.
- Hai lệnh độc lập được xác nhận hợp lệ phải được xử lý riêng.
- Kiểm tra quyền phải gắn với đúng thời điểm của bước nghiệp vụ được quy định; không dùng dữ liệu quyền cũ đã lưu đệm sau khi hết hiệu lực.
- Lệnh đang xử lý phải được đối chiếu với mốc thu hồi, không tự hủy hoặc tiếp tục chỉ dựa vào trạng thái giao diện.
- Số dư, khoản giữ và bút toán phải chính xác ngay cả khi cập nhật quyền và lệnh giao dịch diễn ra đồng thời.
- Nếu phản hồi timeout, tra cứu trạng thái thu hồi hoặc lệnh gốc trước khi gửi lại.

Độ trễ thấp không có ý nghĩa nếu một kênh vẫn cho người đã bị thu hồi quyền gửi lệnh, hoặc nếu hệ thống ghi nợ hai lần khi nhận retry. Nghiệm thu tải cao phải đo cả thời gian cập nhật quyền và tính đúng của số dư, trạng thái lệnh, kết quả thanh toán.

## 9. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra hiệu lực thu hồi, lệnh đang xử lý, quyền còn lại và biến động tiền. Thời hạn, cấp phê duyệt, thời điểm ràng buộc của lệnh và quyền hủy phải theo hợp đồng cùng chính sách được ngân hàng phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| AR-01 | Chủ tài khoản hợp lệ yêu cầu thu hồi đúng mã ủy quyền | Xác minh đúng người, tài khoản, người được ủy quyền và phạm vi |
| AR-02 | Người không có quyền yêu cầu thu hồi gửi đề nghị | Không cập nhật quyền; lưu lý do từ chối |
| AR-03 | Thu hồi một phần quyền tra cứu/chuyển tiền | Chỉ vô hiệu hóa quyền được chỉ định; quyền còn lại tiếp tục nếu hợp lệ |
| AR-04 | Thu hồi toàn bộ quyền trên nhiều kênh | Chặn quyền tương ứng tại quầy, kênh điện tử và chức năng liên quan từ đúng thời điểm |
| AR-05 | Yêu cầu đã duyệt nhưng hiệu lực trong tương lai | Giữ lịch chờ; quyền hiện tại tiếp tục đến đúng thời điểm |
| AR-06 | Yêu cầu thu hồi đang chờ xác minh | Không hiển thị là đã có hiệu lực; giữ lịch sử và trạng thái chờ |
| AR-07 | Người được ủy quyền gửi lệnh mới sau thời điểm thu hồi | Từ chối hành động thuộc quyền đã thu hồi |
| AR-08 | Lệnh được tiếp nhận trước thời điểm thu hồi, đang chờ phê duyệt | Xử lý theo quy tắc thời điểm kiểm tra quyền; dừng hoặc chuyển kiểm soát khi cần |
| AR-09 | Lệnh đã phê duyệt nhưng chưa ghi nợ | Áp dụng quy tắc dừng trước ghi nợ; nếu dừng thì không ghi nợ và giải phóng giữ đúng một lần |
| AR-10 | Lệnh đã giữ 8 triệu đồng, chưa ghi nợ, bị dừng | Số dư sổ cái không đổi; số dư khả dụng tăng lại 8 triệu đồng sau khi giải phóng giữ |
| AR-11 | Lệnh đã ghi nợ trước thời điểm thu hồi | Không tự đảo bút toán; tiếp tục theo kết quả thanh toán và quy trình tra soát |
| AR-12 | Lệnh đã thanh toán thành công trước khi thu hồi | Giữ kết quả và lịch sử; thu hồi chỉ tác động quyền trong tương lai |
| AR-13 | Lệnh đã ghi nợ nhưng chưa rõ kết quả | Chuyển chờ đối soát; không ghi nợ lại hoặc tự hoàn tiền |
| AR-14 | Chỉ thị định kỳ phụ thuộc quyền người được ủy quyền | Dừng các kỳ chưa phát sinh sau thời điểm hiệu lực theo thỏa thuận |
| AR-15 | Chỉ thị định kỳ được chủ tài khoản xác lập độc lập | Không tự hủy chỉ vì một ủy quyền khác bị thu hồi |
| AR-16 | Một lệnh chuyển tiền được gửi lại nhiều lần cùng mã chỉ thị | Trả trạng thái lệnh gốc; tối đa một lần ghi nợ |
| AR-17 | Hai lệnh riêng có mã khác nhau và được xác nhận riêng | Xử lý độc lập; ghi nợ từng lệnh nếu đủ số dư, hạn mức và quyền |
| AR-18 | Thu hồi một người ký trong cơ chế đồng ký | Lệnh mới không được duyệt nếu thiếu số chữ ký hợp lệ |
| AR-19 | Người được ủy quyền có hạn mức riêng | Vô hiệu hóa hạn mức gắn với quyền bị thu hồi; không tự thay đổi hạn mức chủ tài khoản |
| AR-20 | Cập nhật thu hồi hoàn tất | Lưu người yêu cầu, người duyệt, phạm vi, thời điểm hiệu lực, lý do và lịch sử trước/sau |
| AR-21 | Hai kênh nhận lệnh đồng thời với thời điểm thu hồi | Áp dụng nhất quán thời điểm hiệu lực; lệnh được phân loại đúng theo thời điểm kiểm tra quyền |
| AR-22 | Đối soát cuối ngày phát hiện lệnh sau thu hồi hoặc khoản giữ chưa giải phóng | Tạo vụ việc có người xử lý, tham chiếu và kết quả điều chỉnh |

Một ca nghiệm thu phải kiểm tra đồng thời trạng thái ủy quyền, thời điểm hiệu lực, người khởi tạo, quyền tại thời điểm tiếp nhận/phê duyệt, trạng thái lệnh, số dư sổ cái, số dư khả dụng, khoản giữ, bút toán và kết quả thanh toán. Chỉ xác nhận thu hồi thành công khi quyền đã được chặn trên các kênh thuộc phạm vi; các giao dịch cũ phải có trạng thái xử lý riêng.

## 10. Những lỗi nghiệp vụ cần tránh

- Coi người được ủy quyền là chủ tài khoản hoặc người thụ hưởng.
- Thu hồi toàn bộ quyền khi khách hàng chỉ yêu cầu thu hồi một chức năng.
- Coi việc tiếp nhận yêu cầu thu hồi là quyền đã hết hiệu lực khi chưa đến mốc theo quy định.
- Chỉ cập nhật quyền ở quầy nhưng để kênh điện tử hoặc lệnh định kỳ tiếp tục sử dụng quyền cũ.
- Hủy tất cả lệnh đã tiếp nhận mà không xét thời điểm, trạng thái và thỏa thuận ràng buộc.
- Tiếp tục phê duyệt lệnh mới bằng quyền đã hết hiệu lực.
- Tự đảo bút toán đã ghi nợ chỉ vì người khởi tạo bị thu hồi ủy quyền.
- Giải phóng khoản giữ nhiều lần hoặc bỏ sót khoản giữ khi lệnh bị dừng.
- Gửi lại lệnh bằng mã mới khi kết quả lệnh cũ chưa rõ.
- Coi hai lệnh riêng là retry hoặc coi retry cùng mã là hai chỉ thị hợp lệ.
- Tự chuyển quyền phê duyệt sang người khác khi chưa có yêu cầu và phê duyệt cấp quyền mới.
- Xóa lịch sử ủy quyền, người khởi tạo hoặc dấu vết phê duyệt sau khi thu hồi.

Thu hồi ủy quyền đạt yêu cầu khi ngân hàng xác định đúng người có quyền thu hồi, phạm vi và thời điểm hiệu lực; ngăn các chỉ thị mới vượt quyền; phân loại chính xác lệnh đã được tiếp nhận; bảo toàn số dư, khoản giữ và bút toán; đồng thời tiếp tục tra soát các giao dịch chưa rõ kết quả bằng mã tham chiếu gốc.
