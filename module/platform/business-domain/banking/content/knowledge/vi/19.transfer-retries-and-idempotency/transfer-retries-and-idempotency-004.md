# Phạm vi hiệu lực của mã lệnh và mã tham chiếu khách hàng

Trong nghiệp vụ chuyển tiền, một lệnh có thể được gửi lại nhiều lần vì khách hàng không nhận được phản hồi, ứng dụng bị gián đoạn hoặc ngân hàng chưa nhận được xác nhận từ mạng thanh toán. Ngân hàng phải nhận diện những lần gửi đó là cùng một chỉ thị để tránh ghi Nợ, thu phí hoặc gửi thanh toán lặp. Đồng thời, ngân hàng phải cho phép khách hàng tạo hai lệnh hợp lệ có nội dung giống nhau, ví dụ cùng chuyển 5 triệu đồng đến một người nhận hai lần theo hai chỉ thị riêng.

Để phân biệt hai trường hợp, cần xác định rõ **mã lệnh định danh chỉ thị nào, mã có hiệu lực trong phạm vi khách hàng/kênh/nghiệp vụ nào, mã tham chiếu khách hàng dùng để làm gì, dữ liệu nào phải giống nhau khi gửi lại và thời gian lưu dấu vết chống trùng kéo dài bao lâu**. Một mã chỉ có ý nghĩa khi phạm vi duy nhất và quy tắc sử dụng của nó được công bố rõ.

## 1. Các loại mã cần phân biệt

Một giao dịch chuyển tiền có thể mang nhiều mã khác nhau. Không dùng các mã này thay thế cho nhau vì chúng được tạo ở những thời điểm và phục vụ các mục đích khác nhau.

| Loại mã | Ai tạo | Định danh | Mục đích nghiệp vụ |
|---|---|---|---|
| Mã lệnh ngân hàng | Ngân hàng | Chỉ thị chuyển tiền đã được ngân hàng tiếp nhận | Tra cứu vòng đời lệnh, bút toán và xử lý nội bộ |
| Khóa chống gửi trùng (idempotency key) | Kênh khách hàng hoặc ngân hàng theo thỏa thuận | Một ý định thực hiện giao dịch trong một phạm vi xác định | Nhận diện lần gửi lại của cùng chỉ thị và trả lại kết quả đã có |
| Mã tham chiếu khách hàng | Khách hàng hoặc hệ thống doanh nghiệp | Hóa đơn, hợp đồng, khoản phải trả hoặc hồ sơ nội bộ của khách hàng | Giúp khách hàng đối chiếu giao dịch trên hệ thống của họ |
| Mã tham chiếu ngân hàng (bank reference) | Ngân hàng | Giao dịch hoặc chứng từ theo quy tắc tra cứu của ngân hàng | Tra cứu với tổng đài, chi nhánh và bộ phận vận hành |
| Mã tham chiếu mạng thanh toán | Mạng thanh toán/ngân hàng đối tác | Thông điệp hoặc giao dịch trong mạng liên ngân hàng | Tra soát giữa các ngân hàng và xác nhận quyết toán |
| Mã bút toán | Hệ thống kế toán | Một bút toán ghi Nợ, ghi Có, phí, đảo hoặc điều chỉnh | Đối chiếu sổ phụ, sổ cái và kiểm toán |
| Mã giao dịch hoàn trả/đảo | Ngân hàng hoặc đối tác | Một hành động hoàn trả hoặc đảo có liên hệ giao dịch gốc | Theo dõi dòng tiền quay lại và bút toán điều chỉnh |

Mã lệnh ngân hàng không nhất thiết giống khóa chống gửi trùng. Khóa chống gửi trùng thường được cung cấp cùng yêu cầu để ngân hàng biết một lần gửi mới có phải là lần gửi lại của chỉ thị cũ hay không. Sau khi tiếp nhận hợp lệ, ngân hàng có thể cấp mã lệnh riêng để quản lý giao dịch trong toàn bộ vòng đời.

Mã tham chiếu khách hàng thường là mã hóa đơn hoặc mã thanh toán trong hệ thống kế toán của doanh nghiệp. Mã này giúp hai bên đối chiếu nhưng không tự động chứng minh hai lần gửi là cùng một chỉ thị. Một hóa đơn có thể được thanh toán một lần, thanh toán nhiều đợt hoặc thanh toán bởi nhiều lệnh; ngân hàng phải dựa vào quy tắc sản phẩm và xác nhận của khách hàng để xác định ý nghĩa.

## 2. Mã lệnh định danh một chỉ thị, không chỉ định danh nội dung giao dịch

Một chỉ thị chuyển tiền là yêu cầu cụ thể của khách hàng về việc ghi Nợ một tài khoản để chuyển một số tiền đến người thụ hưởng theo điều kiện đã xác nhận. Hai chỉ thị có thể có cùng tài khoản nguồn, cùng người nhận, cùng số tiền, cùng nội dung và cùng ngày nhưng vẫn là hai giao dịch độc lập nếu khách hàng đã tạo và xác nhận riêng.

Ví dụ:

| Thuộc tính | Lệnh A | Lệnh B |
|---|---|---|
| Mã lệnh | TRF-9001 | TRF-9002 |
| Tài khoản nguồn | 001-123 | 001-123 |
| Người thụ hưởng | Công ty Minh An | Công ty Minh An |
| Số tiền | 5.000.000 đồng | 5.000.000 đồng |
| Mã hóa đơn khách hàng | INV-2026-88 | INV-2026-88 |
| Xác nhận của khách hàng | Chỉ thị lần thứ nhất | Chỉ thị lần thứ hai |
| Kết quả | Có thể ghi Nợ một lần | Có thể ghi Nợ thêm một lần nếu đủ điều kiện |

Hai lệnh trên có mã lệnh khác nhau và hai lần xác nhận riêng. Ngân hàng không được tự gộp hoặc loại bỏ lệnh B chỉ vì các trường nghiệp vụ giống lệnh A. Nếu khách hàng gửi lại TRF-9001 do không nhận được phản hồi, đó mới là lần gửi lại cùng chỉ thị A.

Mã lệnh cần được tạo hoặc xác lập tại thời điểm ngân hàng tiếp nhận một chỉ thị hợp lệ. Mã phải được giữ nguyên khi lệnh chuyển qua các trạng thái chờ duyệt, đã ghi Nợ, đã gửi mạng, quyết toán, từ chối hoặc hoàn trả. Một lệnh có thể phát sinh nhiều bút toán, nhưng các bút toán đó phải cùng tham chiếu mã lệnh gốc.

## 3. Phạm vi duy nhất của khóa chống gửi trùng

Khóa chống gửi trùng chỉ có tác dụng khi ngân hàng biết khóa đó duy nhất trong phạm vi nào. Nếu phạm vi quá hẹp, cùng một chỉ thị gửi qua kênh khác có thể bị xử lý thành giao dịch mới. Nếu phạm vi quá rộng, hai chỉ thị hợp lệ của khách hàng có thể bị coi nhầm là trùng.

Các chiều phạm vi thường cần xem xét:

| Chiều phạm vi | Câu hỏi cần quy định | Ví dụ |
|---|---|---|
| Pháp nhân/ngân hàng | Mã có dùng chung giữa các pháp nhân hoặc ngân hàng trong tập đoàn không? | Một khách hàng có tài khoản ở hai ngân hàng thành viên |
| Khách hàng | Mã có duy nhất theo CIF, mã doanh nghiệp hoặc chủ thể hợp đồng không? | Hai khách hàng khác nhau cùng dùng mã 10001 |
| Tài khoản nguồn | Mã có bị giới hạn trong một tài khoản không? | Một doanh nghiệp dùng cùng mã ở hai tài khoản thanh toán |
| Kênh/ứng dụng | Mã có dùng chung giữa Mobile, Internet Banking, API và quầy không? | Ứng dụng gửi lại qua API dự phòng |
| Đơn vị tích hợp | Mã có thuộc một đối tác API hoặc một hệ thống ERP cụ thể không? | Hai hệ thống ERP độc lập cùng gửi mã PAY-01 |
| Loại nghiệp vụ | Mã có dùng chung cho chuyển tiền, thanh toán hóa đơn và thu phí không? | Cùng khóa được gửi vào hai dịch vụ khác nhau |
| Đồng tiền | Mã có tách theo đồng tiền không? | Một yêu cầu USD và một yêu cầu VND |
| Thời hạn hiệu lực | Khóa được giữ trong bao lâu và khi nào được phép dùng lại? | Khóa được giữ đến khi giao dịch kết thúc và hết thời hạn tra soát |

Một phạm vi có thể dùng trong thỏa thuận dịch vụ là: pháp nhân ngân hàng + khách hàng/đơn vị tích hợp + loại nghiệp vụ + khóa chống gửi trùng. Tài khoản nguồn và kênh có thể là thuộc tính kiểm tra nội dung thay vì thành phần tạo phạm vi duy nhất, nếu ngân hàng muốn nhận diện cùng một chỉ thị khi khách hàng gửi lại qua kênh khác.

Ngân hàng phải quyết định rõ có cho phép cùng khóa được dùng ở kênh khác hay không. Nếu cho phép, việc gửi lại qua kênh khác phải trả trạng thái của chỉ thị gốc. Nếu khóa được giới hạn theo kênh, phải thông báo rõ cho khách hàng; tuy nhiên, phạm vi theo kênh có thể không bảo vệ được khỏi việc khách hàng vô tình gửi cùng chỉ thị qua hai kênh.

Không có một phạm vi duy nhất phù hợp cho mọi ngân hàng. Phạm vi phải được ghi trong điều khoản dịch vụ, tài liệu tích hợp và quy tắc vận hành để khách hàng biết cách tạo và tái sử dụng khóa.

## 4. Mã tham chiếu khách hàng có phạm vi riêng

Mã tham chiếu khách hàng được dùng để nối giao dịch ngân hàng với hồ sơ kế toán hoặc nghiệp vụ của khách hàng. Ví dụ mã hóa đơn, mã hợp đồng, mã đơn hàng, mã lương hoặc mã yêu cầu thanh toán.

Ngân hàng cần xác định:

- Ai tạo mã tham chiếu: khách hàng cá nhân, doanh nghiệp, đơn vị trả lương hay hệ thống tích hợp.
- Mã có bắt buộc không và độ dài/định dạng được hỗ trợ.
- Mã duy nhất theo khách hàng, theo tài khoản, theo hợp đồng, theo ngày hay theo lô.
- Mã có thể được dùng lại cho nhiều lần thanh toán không.
- Mã có được sửa sau khi lệnh đã xác nhận không.
- Mã có được chuyển tiếp tới ngân hàng thụ hưởng hoặc chỉ lưu nội bộ.
- Mã có xuất hiện trên sao kê, biên lai và báo cáo đối soát không.

Ví dụ, một doanh nghiệp có hóa đơn INV-2026-88 trị giá 10 triệu đồng và trả thành hai đợt, mỗi đợt 5 triệu đồng. Hai lệnh có thể cùng mang mã tham chiếu INV-2026-88 nhưng phải có mã lệnh ngân hàng và khóa chống gửi trùng riêng cho từng đợt. Nếu ngân hàng coi mã hóa đơn là khóa duy nhất cho mọi giao dịch, lệnh thanh toán đợt hai có thể bị từ chối sai.

Ngược lại, nếu hợp đồng quy định mỗi mã hóa đơn chỉ được thanh toán một lần, ngân hàng có thể kiểm tra mã tham chiếu đã được sử dụng để cảnh báo hoặc yêu cầu xác nhận. Quy tắc đó là kiểm soát thanh toán theo hóa đơn, khác với chống gửi lại cùng một yêu cầu. Cần phân biệt cảnh báo nghiệp vụ với việc tự động chặn giao dịch.

## 5. Nội dung nào phải giống nhau khi gửi lại cùng khóa

Khi một khóa chống gửi trùng đã được dùng, ngân hàng phải so sánh nội dung yêu cầu mới với chỉ thị gốc. Nếu nội dung giống nhau, trả trạng thái hoặc kết quả đã lưu. Nếu nội dung khác nhau, không được âm thầm dùng lại khóa cho một lệnh khác.

Các thuộc tính thường được coi là trọng yếu:

| Thuộc tính | Khi gửi lại cùng khóa | Lý do |
|---|---|---|
| Khách hàng/đơn vị tích hợp | Phải cùng chủ thể trong phạm vi khóa | Ngăn một khách hàng đọc hoặc tác động giao dịch của khách hàng khác |
| Loại nghiệp vụ | Phải cùng loại giao dịch | Không dùng khóa chuyển tiền cho một nghiệp vụ khác |
| Tài khoản nguồn | Phải giống | Xác định nghĩa vụ ghi Nợ |
| Người thụ hưởng và tài khoản nhận | Phải giống | Tránh chuyển cùng khóa sang người nhận khác |
| Ngân hàng nhận/định tuyến | Phải giống | Tránh thay đổi tuyến thanh toán |
| Số tiền và đồng tiền | Phải giống | Bảo toàn số tiền đã được khách hàng xác nhận |
| Ngày thực hiện/ngày giá trị yêu cầu | Phải giống hoặc theo quy tắc chuẩn hóa đã công bố | Không thay đổi thời điểm thực hiện ngoài ý chí khách hàng |
| Phí và phương thức chịu phí | Phải giống hoặc theo điều khoản đã xác nhận | Tránh ghi Nợ tổng tiền khác dự kiến |
| Nội dung/mục đích thanh toán | Phải giống nếu là dữ liệu đã được xác nhận hoặc gửi tới đối tác | Bảo toàn chỉ thị và hồ sơ tra soát |
| Mã tham chiếu khách hàng | Phải giống nếu thuộc nội dung chỉ thị gốc | Giữ liên kết với hồ sơ của khách hàng |

Nếu khách hàng cần thay đổi một thuộc tính trọng yếu, phải dùng quy trình sửa lệnh được phép trước khi xử lý hoặc hủy lệnh cũ và tạo chỉ thị mới. Chỉ thị mới phải có mã lệnh và khóa chống gửi trùng mới. Không được dùng cùng khóa nhưng thay số tiền, tài khoản nguồn hoặc người thụ hưởng.

Một số trường mô tả không ảnh hưởng nghĩa vụ thanh toán có thể được chuẩn hóa theo quy tắc, ví dụ khoảng trắng, chữ hoa/chữ thường hoặc cách biểu diễn ngày. Quy tắc chuẩn hóa phải xác định trước. Không tự bỏ qua khác biệt ở trường tài chính hoặc người thụ hưởng chỉ vì cho rằng đó là lỗi định dạng.

## 6. Kết quả khi cùng khóa được gửi lại

Khi nhận yêu cầu có khóa đã tồn tại trong phạm vi còn hiệu lực, ngân hàng cần trả lại thông tin của chỉ thị gốc theo trạng thái hiện tại. Không tạo lệnh mới và không tạo tác động tài chính mới.

| Trạng thái của lệnh gốc | Kết quả cho lần gửi lại cùng khóa | Tác động tài chính |
|---|---|---|
| Đã tiếp nhận, chờ phê duyệt | Trả mã lệnh gốc và trạng thái chờ duyệt | Không tạo thêm yêu cầu duyệt hoặc ghi Nợ |
| Đã duyệt, chờ ngày thực hiện | Trả trạng thái đã duyệt/chờ thực hiện | Không tạo thêm lịch hoặc giữ chỗ |
| Đang giữ chỗ | Trả số tiền và trạng thái giữ chỗ gốc | Không giữ chỗ thêm |
| Đã ghi Nợ, chờ gửi mạng | Trả trạng thái ghi Nợ/chờ gửi | Không ghi Nợ hoặc thu phí lần hai |
| Đã gửi, chờ phản hồi | Trả trạng thái chưa rõ/chờ đối tác | Không gửi thêm một chỉ thị thanh toán |
| Đã quyết toán hoặc hoàn tất | Trả kết quả thành công của lệnh gốc | Không ghi Nợ, ghi Có hoặc thu phí thêm |
| Bị từ chối | Trả lý do từ chối của lệnh gốc | Không tạo giao dịch mới |
| Đã hoàn trả | Trả trạng thái hoàn trả và mã tham chiếu liên quan | Không hoàn trả lần hai |

Phản hồi cho lần gửi lại có thể được tạo mới về mặt thời điểm trả lời, nhưng nội dung nghiệp vụ phải chỉ đến cùng mã lệnh và cùng kết quả. Thời điểm gửi lại không được thay ngày lập lệnh, ngày hạch toán, ngày giá trị hoặc ngày quyết toán của giao dịch gốc.

Nếu khóa đã tồn tại nhưng nội dung yêu cầu khác, ngân hàng phải trả lỗi xung đột khóa hoặc trạng thái tương đương. Không trả kết quả giao dịch gốc như thể nội dung mới đã được chấp nhận; cũng không tạo lệnh mới dưới khóa cũ.

## 7. Mã tham chiếu khách hàng trùng nhưng lệnh có thể hợp lệ

Hai lệnh có cùng mã tham chiếu khách hàng chưa chắc là gửi lại. Mã tham chiếu có thể đại diện cho một hóa đơn, hợp đồng hoặc khoản thu được thanh toán nhiều lần theo thỏa thuận.

| Tình huống | Mã lệnh/khóa chống gửi trùng | Mã tham chiếu khách hàng | Xử lý |
|---|---|---|---|
| Gửi lại cùng chỉ thị | Giống | Giống | Trả kết quả lệnh gốc, không ghi Nợ lần hai |
| Hai đợt thanh toán cùng hóa đơn | Khác | Có thể giống | Hai lệnh độc lập nếu khách hàng xác nhận riêng và hợp đồng cho phép |
| Hai hóa đơn khác nhau | Khác | Khác | Hai lệnh độc lập |
| Khách hàng tái sử dụng mã hóa đơn do hệ thống ERP tạo sai | Khác | Giống | Cảnh báo hoặc tra soát theo quy tắc tham chiếu; không tự coi là retry |
| Cùng khóa chống gửi trùng nhưng đổi số tiền | Giống | Có thể giống hoặc khác | Xung đột nội dung; không xử lý như lệnh mới |
| Cùng mã tham chiếu, cùng số tiền, hai xác nhận riêng | Khác | Giống | Không tự động chặn; kiểm tra quy tắc nghiệp vụ và ý chí khách hàng |

Ví dụ, doanh nghiệp gửi hai khoản thanh toán lương có cùng mã kỳ lương PAYROLL-2026-12 nhưng mỗi khoản là một lệnh theo nhóm nhân viên khác nhau. Mã tham chiếu kỳ lương có thể giống nhau, trong khi mã lệnh của từng tệp hoặc từng nhóm phải khác. Nếu mỗi lệnh được xác nhận riêng và đủ điều kiện, ngân hàng xử lý độc lập.

Nếu doanh nghiệp quy định mã tham chiếu phải duy nhất cho từng dòng thanh toán, ngân hàng cần kiểm tra ở phạm vi đó. Không mở rộng quy tắc duy nhất của dòng thanh toán thành quy tắc duy nhất toàn ngân hàng hoặc toàn thời gian nếu hợp đồng không quy định.

## 8. Hiệu lực theo thời gian và thời điểm hết hạn của khóa

Khóa chống gửi trùng phải được lưu đủ lâu để nhận diện các lần gửi lại có thể xảy ra. Nếu xóa khóa quá sớm, một yêu cầu cũ có thể được gửi lại sau đó và tạo ra khoản ghi Nợ mới. Nếu giữ vô thời hạn mà không có quy tắc, khách hàng có thể không sử dụng lại khóa khi đã tạo một chỉ thị mới hợp lệ.

Chính sách thời hạn cần xác định:

- Thời điểm bắt đầu hiệu lực: lúc nhận yêu cầu, lúc xác thực hay lúc chấp nhận chỉ thị.
- Thời gian giữ khóa khi yêu cầu còn chờ phê duyệt.
- Thời gian giữ khóa khi đã ghi Nợ hoặc gửi mạng.
- Thời gian giữ khóa khi kết quả chưa rõ và đang tra soát.
- Thời điểm kết thúc chống gửi trùng sau khi thành công, từ chối hoặc hoàn trả.
- Cách xử lý khi khách hàng gửi lại sau thời hạn lưu khóa.
- Có cho phép tái sử dụng khóa sau khi lệnh bị từ chối trước khi phát sinh tác động tài chính không.

Không nên giải phóng khóa chỉ vì hết thời gian phản hồi của một kênh. Nếu lệnh đã gửi mạng hoặc kết quả còn chưa rõ, ngân hàng phải giữ dấu vết chống trùng cho đến khi có kết luận và qua thời hạn tra soát được quy định.

Ví dụ, khách hàng gửi lệnh lúc 10:00, ngân hàng đã ghi Nợ nhưng chưa nhận phản hồi từ mạng. Kênh khách hàng timeout sau 30 giây. Việc hết 30 giây không làm khóa chống gửi trùng hết hiệu lực. Nếu khách hàng gửi lại cùng khóa lúc 10:05, ngân hàng trả trạng thái lệnh gốc và tiếp tục tra soát giao dịch đó.

Khi lệnh bị từ chối trước khi ghi Nợ hoặc gửi mạng, chính sách có thể cho phép khách hàng tạo lệnh mới với khóa mới. Không tự tái sử dụng khóa cũ nếu thỏa thuận quy định mỗi chỉ thị có một khóa riêng.

## 9. Phạm vi khóa trong chuyển tiền theo lô

Chuyển tiền theo lô có thể có mã lô, mã dòng thanh toán, mã lệnh ngân hàng và mã tham chiếu khách hàng. Cần phân biệt khóa chống gửi trùng cho toàn tệp với khóa cho từng dòng.

| Cấp định danh | Mục đích | Quy tắc cần xác định |
|---|---|---|
| Mã lô/tệp | Định danh một lần gửi tệp hoặc một nhóm chỉ thị | Gửi lại cùng tệp có được coi là cùng lô không; cách xử lý tệp đã nhận một phần |
| Mã dòng thanh toán | Định danh từng chỉ thị trong lô | Một dòng có khóa riêng; hai dòng khác nhau có thể có nội dung giống nhau |
| Khóa chống gửi trùng của dòng | Nhận diện lần gửi lại của cùng dòng | Giữ nguyên khi gửi lại tệp hoặc gửi lại dòng |
| Mã tham chiếu khách hàng | Liên kết với hóa đơn/lương/hợp đồng | Có thể giống giữa các dòng nếu nghiệp vụ cho phép |
| Mã giao dịch ngân hàng | Định danh lệnh sau khi ngân hàng tiếp nhận | Dùng tra cứu trạng thái và bút toán của từng dòng |

Ví dụ một tệp có 100 dòng thanh toán. Ngân hàng nhận tệp và xử lý thành công 80 dòng, 10 dòng bị từ chối do thông tin người nhận sai, 10 dòng chưa rõ kết quả do gián đoạn. Khi khách hàng gửi lại tệp:

- 80 dòng đã thành công phải trả lại trạng thái cũ, không ghi Nợ lần hai.
- 10 dòng bị từ chối phải trả lý do cũ hoặc cho phép khách hàng tạo chỉ thị mới sau khi sửa dữ liệu theo quy tắc.
- 10 dòng chưa rõ phải được tra cứu theo khóa của từng dòng; không gửi lại như giao dịch mới.
- Mã lô có thể được giữ nguyên để nhận diện lần gửi lại tệp, nhưng mỗi dòng vẫn phải có trạng thái và mã lệnh riêng.

Nếu khách hàng sửa một dòng trong tệp, ngân hàng phải xác định đó là phiên bản tệp mới hoặc chỉ thị mới cho dòng đó. Không ghi đè nội dung dòng đã được ghi Nợ hoặc gửi thanh toán.

## 10. Quan hệ giữa khóa chống gửi trùng, mã lệnh và bút toán

Một lệnh chuyển tiền có thể tạo nhiều bút toán: ghi Nợ tài khoản nguồn, thu phí, ghi nhận khoản phải trả thanh toán, tất toán qua tài khoản thanh toán, ghi Có tài khoản nhận, hoàn trả hoặc điều chỉnh. Chống trùng phải áp dụng ở cấp chỉ thị, đồng thời bảo đảm từng bút toán chỉ được ghi nhận theo đúng sự kiện của nó.

Ví dụ chuyển 5.000.000 đồng, phí 10.000 đồng:

**Khi ghi Nợ khách hàng và ghi nhận nghĩa vụ thanh toán:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 5.000.000 | |
| Phải trả chuyển tiền liên ngân hàng | | 5.000.000 |

**Khi thu phí riêng:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 10.000 | |
| Thu phí dịch vụ | | 10.000 |

**Khi quyết toán qua tài khoản thanh toán:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải trả chuyển tiền liên ngân hàng | 5.000.000 | |
| Tài khoản thanh toán tại ngân hàng trung ương/ngân hàng đại lý | | 5.000.000 |

Các tài khoản cụ thể phụ thuộc sơ đồ kế toán của ngân hàng. Mã lệnh gốc phải liên kết với tất cả bút toán trên. Khi khách hàng gửi lại cùng khóa, ngân hàng không tạo lại bất kỳ bút toán nào. Khi hoàn trả, ngân hàng tạo bút toán hoàn trả riêng có mã giao dịch mới và tham chiếu lệnh gốc; khóa chống gửi trùng của lệnh ban đầu không được dùng để chặn hành động hoàn trả hợp lệ.

Không được coi mọi bút toán cùng tham chiếu một lệnh là trùng. Một lệnh có thể có nhiều chân kế toán hợp lệ, nhưng mỗi chân phải được ghi nhận đúng một lần cho sự kiện tương ứng.

## 11. Thay đổi nội dung và xung đột khóa

Nếu cùng một khóa được gửi với nội dung khác, ngân hàng phải xác định đó là lỗi sử dụng khóa hay yêu cầu sửa lệnh.

| Tình huống | Kết quả nên áp dụng |
|---|---|
| Cùng khóa, cùng nội dung, lệnh đang chờ | Trả mã lệnh và trạng thái chờ gốc |
| Cùng khóa, cùng nội dung, lệnh thành công | Trả kết quả thành công gốc |
| Cùng khóa, khác số tiền | Trả lỗi xung đột khóa; yêu cầu chỉ thị mới nếu khách hàng muốn số tiền khác |
| Cùng khóa, khác tài khoản nguồn | Trả lỗi xung đột; không ghi Nợ tài khoản mới |
| Cùng khóa, khác người thụ hưởng | Trả lỗi xung đột; không thay đổi người nhận của lệnh gốc |
| Cùng khóa, khác đồng tiền | Trả lỗi xung đột; không tự quy đổi theo yêu cầu mới |
| Cùng khóa, khác ngày thực hiện | Áp dụng quy tắc sửa lệnh nếu còn được phép; nếu không, hủy/tạo lệnh mới |
| Cùng khóa, khác mã tham chiếu khách hàng | So sánh theo hợp đồng; nếu tham chiếu là phần nội dung đã xác nhận thì coi là xung đột |

Lỗi xung đột phải giúp khách hàng biết trường nào không khớp và cần dùng khóa mới hay thực hiện quy trình sửa. Không trả một thông báo chung “giao dịch đã tồn tại” nếu khách hàng cần biết đây là lệnh gốc của họ hay dữ liệu mới bị xung đột.

Nếu khách hàng sửa một chỉ thị trước khi lệnh được xử lý, ngân hàng cần lưu phiên bản cũ và phiên bản mới, người yêu cầu, người duyệt và thời điểm hiệu lực. Nếu lệnh đã ghi Nợ hoặc gửi mạng, việc đổi người thụ hưởng/số tiền thường phải thực hiện bằng quy trình thu hồi hoặc lệnh mới sau khi xác định kết quả cũ.

## 12. Mã tham chiếu khách hàng trên sao kê và tra soát

Mã tham chiếu khách hàng nên được lưu và trả lại trên biên lai, sao kê hoặc báo cáo giao dịch nếu dịch vụ hỗ trợ. Điều này giúp khách hàng nối giao dịch ngân hàng với hóa đơn hoặc hồ sơ nội bộ.

Các quy tắc hiển thị:

- Giữ nguyên mã tham chiếu do khách hàng cung cấp trong giới hạn ký tự và định dạng đã công bố.
- Nếu phải rút gọn hoặc chuẩn hóa, lưu giá trị gốc và giá trị hiển thị để tra soát.
- Không thay mã tham chiếu khách hàng bằng mã lệnh ngân hàng.
- Hiển thị cả mã tham chiếu ngân hàng để khách hàng liên hệ khi cần.
- Với chuyển tiền theo lô, cung cấp mã tham chiếu ở cấp dòng, không chỉ mã tệp.
- Với hoàn trả/đảo, giữ liên kết tới mã tham chiếu gốc và thêm mã tham chiếu của giao dịch hoàn.

Nếu khách hàng dùng cùng mã hóa đơn cho hai lệnh hợp lệ, sao kê có thể hiển thị hai dòng có cùng mã tham chiếu khách hàng nhưng khác mã lệnh ngân hàng, ngày hạch toán hoặc số tiền. Đây không phải lỗi nếu quy tắc thanh toán cho phép.

Khi tra soát, nhân viên phải tìm được lệnh theo mã lệnh ngân hàng, khóa chống gửi trùng, mã tham chiếu khách hàng hoặc mã tham chiếu mạng trong phạm vi quyền truy cập. Kết quả tra cứu cần chỉ rõ mã nào được dùng và lệnh nào được trả về để tránh nhầm hai hồ sơ cùng mã tham chiếu.

## 13. Giao dịch chưa rõ kết quả và thời hạn lưu dấu vết

Giao dịch chưa rõ kết quả xảy ra khi ngân hàng đã nhận lệnh hoặc đã gửi thanh toán nhưng không có phản hồi đủ để xác định thành công hay thất bại. Đây là trạng thái nghiệp vụ cần quản lý riêng; không được xem là thất bại chỉ vì quá thời gian phản hồi của kênh.

| Tình huống | Mã cần tra cứu | Hành động |
|---|---|---|
| Kênh timeout sau khi gửi yêu cầu | Khóa chống gửi trùng và mã lệnh ngân hàng nếu đã cấp | Trả trạng thái lệnh gốc; không tiếp nhận thành lệnh mới |
| Đã ghi Nợ nhưng chưa biết đã gửi mạng chưa | Mã lệnh, mã bút toán, mã thông điệp | Đối chiếu sổ và hàng đợi gửi; giữ nguyên trạng thái chưa rõ |
| Đã gửi mạng nhưng chưa nhận phản hồi | Mã tham chiếu mạng và mã lệnh gốc | Tra soát đối tác; không gửi một chỉ thị thanh toán mới |
| Mạng xác nhận quyết toán nhưng chưa biết người nhận đã ghi Có | Mã tham chiếu mạng, ngân hàng nhận và mã người thụ hưởng | Xác minh chặng nhận; không hoàn tiền khi chưa có căn cứ |
| Đã có kết quả thành công nhưng khách hàng gửi lại | Khóa chống gửi trùng và mã lệnh gốc | Trả kết quả thành công; không ghi Nợ hoặc thu phí lần hai |
| Đã bị từ chối và hoàn trả | Mã lệnh gốc và mã hoàn trả | Trả trạng thái từ chối/hoàn trả; không thực hiện lại cùng khóa |

Thời gian lưu khóa chống gửi trùng không nên kết thúc trước thời hạn mà khách hàng có thể gửi lại hoặc thời hạn tra soát cần thiết. Với lệnh chưa rõ, dấu vết phải được giữ cho đến khi có kết luận và hoàn tất đối chiếu. Hồ sơ giao dịch, bút toán và chứng từ phải được lưu theo thời hạn lưu trữ hồ sơ của ngân hàng và quy định áp dụng.

Nếu ngân hàng cần xóa dữ liệu khóa chi tiết sau thời hạn lưu trữ, vẫn phải bảo đảm quy trình lưu trữ hoặc tra cứu dấu vết tối thiểu phù hợp để ngăn một yêu cầu cũ được xử lý lại trái phép. Chính sách này phải được phê duyệt và thông báo cho đơn vị vận hành.

## 14. Tải cao, độ trễ và phạm vi chống trùng

Trong giờ cao điểm, khách hàng có thể gửi lại cùng lệnh nhiều lần trong khi ngân hàng vẫn đang xử lý lần đầu. Hai lệnh hợp lệ khác nhau cũng có thể được gửi đồng thời từ cùng một tài khoản. Phạm vi mã và khóa phải đủ rõ để ngăn ghi Nợ lặp mà không loại bỏ chỉ thị hợp lệ.

Các yêu cầu nghiệp vụ:

- Mọi lần gửi cùng khóa trong cùng phạm vi phải được đối chiếu với chỉ thị đầu tiên, kể cả khi yêu cầu đến gần như đồng thời.
- Cùng khóa và cùng nội dung chỉ tạo một mã lệnh ngân hàng, một lần giữ chỗ và một bộ tác động tài chính.
- Cùng khóa nhưng khác nội dung phải bị đưa vào trạng thái xung đột; không chọn ngẫu nhiên một nội dung để thực hiện.
- Hai khóa khác nhau phải được xem là hai chỉ thị độc lập, sau đó kiểm tra số dư, hạn mức và quyền theo thứ tự xử lý.
- Không dùng mã tham chiếu khách hàng làm khóa chống trùng duy nhất nếu mã đó có thể lặp hợp lệ.
- Đo p95 và p99 từ lúc nhận lệnh đến khi cấp mã lệnh, ghi Nợ, gửi mạng và xác định kết quả; phản hồi nhanh không được đồng nghĩa bỏ qua tra soát.
- Khi chưa rõ kết quả, giữ khóa và trạng thái gốc; không giải phóng khóa chỉ vì timeout.
- Số dư có thể sử dụng phải phản ánh các khoản giữ chỗ/ghi Nợ đã được chấp nhận trước khi kiểm tra lệnh mới.

Ví dụ tài khoản có 10 triệu đồng. Hai lệnh độc lập A và B, mỗi lệnh 7 triệu đồng, có hai khóa khác nhau và được xác nhận riêng. Ngân hàng phải xử lý cạnh tranh số dư: nếu A được chấp nhận và giữ chỗ/ghi Nợ trước, B phải được kiểm tra trên số dư còn lại 3 triệu đồng và không được ghi Nợ thêm 7 triệu đồng nếu không có thấu chi hợp lệ. Nếu A được gửi lại ba lần cùng khóa, ba lần gửi lại phải trả trạng thái của cùng lệnh A và không tạo thêm ba khoản giữ chỗ.

Độ trễ mục tiêu phải được ngân hàng xác định theo kênh và loại dịch vụ. Dù phản hồi chậm, ngân hàng vẫn phải giữ đúng phạm vi khóa, số dư và trạng thái; giao dịch chưa rõ kết quả cần được đối soát theo mã lệnh và mã tham chiếu mạng.

## 15. Đối soát mã lệnh, mã tham chiếu và bút toán

Đối soát cuối ngày cần kiểm tra không chỉ tổng số tiền mà cả mối liên kết giữa chỉ thị, khóa chống gửi trùng, mã tham chiếu khách hàng, thông điệp thanh toán và bút toán.

Các nội dung tối thiểu:

1. Danh sách khóa chống gửi trùng đã được tiếp nhận, phạm vi khách hàng/kênh/nghiệp vụ và thời điểm tạo.
2. Danh sách mã lệnh ngân hàng được cấp cho từng khóa.
3. Các lần gửi lại, số lần gửi, thời điểm và nội dung phản hồi đã trả.
4. Mã tham chiếu khách hàng và quy tắc duy nhất áp dụng cho từng sản phẩm.
5. Dấu vết xung đột khóa do cùng khóa nhưng khác nội dung.
6. Các lệnh độc lập có cùng mã tham chiếu khách hàng hoặc nội dung giống nhau.
7. Mã tham chiếu mạng, trạng thái gửi, xác nhận, quyết toán, từ chối và hoàn trả.
8. Bút toán ghi Nợ, phí, khoản phải trả, quyết toán, ghi Có và hoàn trả.
9. Giao dịch chưa rõ kết quả, thời gian chờ, người phụ trách và hạn xử lý.

Nếu cùng một khóa có nhiều mã lệnh ngân hàng, cần xác định đó là lỗi tạo lệnh trùng hay các phạm vi khóa khác nhau được phép. Nếu hai mã lệnh khác nhau cùng có mã tham chiếu khách hàng, cần xác định khách hàng có chỉ thị hai lần hay có lỗi tham chiếu. Không tự động điều chỉnh số dư hoặc xóa một giao dịch để làm báo cáo khớp.

Một ngoại lệ chỉ được đóng khi đã xác định lệnh gốc, trạng thái cuối, số tiền ghi Nợ/Ghi Có, phí, mã tham chiếu mạng và các bút toán liên quan. Nếu có giao dịch ghi Nợ trùng, việc hoàn tiền phải có mã hoàn trả riêng, tham chiếu từng bút toán sai và có phê duyệt.

## 16. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| IDP-01 | Khách hàng gửi một lệnh với khóa mới trong phạm vi hợp lệ | Ngân hàng cấp một mã lệnh; lưu phạm vi khóa, mã tham chiếu khách hàng và nội dung chỉ thị. |
| IDP-02 | Cùng khóa, cùng nội dung được gửi lại khi lệnh đang chờ duyệt | Trả mã lệnh và trạng thái gốc; không tạo lệnh hoặc yêu cầu duyệt thứ hai. |
| IDP-03 | Cùng khóa, cùng nội dung được gửi lại sau khi đã ghi Nợ | Trả trạng thái ghi Nợ của lệnh gốc; không ghi Nợ, giữ chỗ hoặc thu phí thêm. |
| IDP-04 | Cùng khóa, cùng nội dung được gửi lại sau khi đã thành công | Trả kết quả thành công và mã tham chiếu gốc; không gửi thông điệp hoặc ghi sổ lần hai. |
| IDP-05 | Cùng khóa nhưng khác số tiền | Trả lỗi xung đột khóa; không thay số tiền của lệnh gốc hoặc tạo lệnh mới. |
| IDP-06 | Cùng khóa nhưng khác tài khoản nguồn | Trả lỗi xung đột; không ghi Nợ tài khoản mới. |
| IDP-07 | Cùng khóa nhưng khác người thụ hưởng hoặc tài khoản nhận | Trả lỗi xung đột; không định tuyến tiền theo nội dung mới. |
| IDP-08 | Cùng khóa nhưng khác đồng tiền hoặc ngày thực hiện | Xử lý theo quy tắc xung đột/sửa lệnh đã công bố; không âm thầm đổi nội dung gốc. |
| IDP-09 | Hai khách hàng khác nhau dùng cùng chuỗi khóa | Mỗi khách hàng được xử lý trong phạm vi riêng; không trả thông tin hoặc kết quả của khách hàng còn lại. |
| IDP-10 | Một khách hàng dùng cùng khóa ở hai kênh được quy định chung phạm vi | Lần gửi qua kênh thứ hai trả trạng thái của lệnh gốc; không tạo lệnh mới. |
| IDP-11 | Khóa được quy định riêng theo kênh | Ngân hàng áp dụng đúng phạm vi đã công bố; ghi nhận rõ nguy cơ cùng chỉ thị được gửi qua hai phạm vi khác nhau. |
| IDP-12 | Hai lệnh độc lập cùng tài khoản, cùng người nhận và cùng số tiền nhưng có khóa khác nhau | Xử lý như hai chỉ thị riêng; mỗi lệnh kiểm tra số dư/hạn mức và có thể ghi Nợ một lần nếu đủ điều kiện. |
| IDP-13 | Hai lệnh độc lập cùng mã tham chiếu hóa đơn | Không tự coi là retry; áp dụng quy tắc thanh toán một lần/nhiều đợt của hợp đồng và yêu cầu xác nhận khi cần. |
| IDP-14 | Hai đợt thanh toán cùng hóa đơn có hai khóa riêng | Mỗi đợt được định danh riêng; mã tham chiếu hóa đơn có thể giống nếu nghiệp vụ cho phép. |
| IDP-15 | Cùng mã tham chiếu khách hàng nhưng hai mã lệnh khác nhau | Hiển thị và đối soát riêng; không tự gộp hai lệnh. |
| IDP-16 | Một mã tham chiếu khách hàng được quy định duy nhất theo dòng thanh toán bị sử dụng lại | Cảnh báo hoặc từ chối theo chính sách tham chiếu; phân biệt lỗi tham chiếu với retry cùng khóa. |
| IDP-17 | Khách hàng gửi lại khóa sau timeout trong khi lệnh đã gửi mạng nhưng chưa có phản hồi | Trả trạng thái chưa rõ của lệnh gốc; giữ dấu vết khóa và tra soát; không gửi thêm chỉ thị. |
| IDP-18 | Khóa hết thời gian phản hồi của kênh nhưng giao dịch chưa rõ kết quả | Không giải phóng khóa chỉ vì timeout; tiếp tục giữ đến khi có kết luận theo thời hạn chính sách. |
| IDP-19 | Một lệnh tạo bút toán ghi Nợ, phí và quyết toán | Tất cả bút toán tham chiếu cùng mã lệnh; retry không tạo lại các bút toán đã phát sinh. |
| IDP-20 | Lệnh bị từ chối và tiền được hoàn trả sau đó | Hoàn trả có mã giao dịch riêng, tham chiếu lệnh gốc; retry khóa cũ chỉ trả trạng thái từ chối/hoàn trả. |
| IDP-21 | Tệp chuyển tiền theo lô được gửi lại sau khi xử lý một phần | Dòng đã thành công không ghi Nợ lại; dòng bị từ chối và chưa rõ được xử lý theo trạng thái riêng; không xử lý lại toàn bộ tệp như mới. |
| IDP-22 | Hai dòng trong cùng tệp có nội dung giống nhau nhưng khóa dòng khác nhau | Xét như hai chỉ thị độc lập nếu khách hàng xác nhận riêng và quy tắc lô cho phép. |
| IDP-23 | Nhiều yêu cầu cùng khóa đến gần như đồng thời | Chỉ một lệnh gốc được tạo; các lần còn lại nhận cùng mã lệnh/trạng thái và không tạo tác động tài chính lặp. |
| IDP-24 | Hai khóa khác nhau đồng thời cạnh tranh số dư không đủ | Cập nhật/giữ chỗ số dư theo thứ tự xử lý; không ghi Nợ vượt số dư và hạn mức hợp lệ. |
| IDP-25 | Đối soát cuối ngày phát hiện một khóa liên kết với nhiều mã lệnh | Lập ngoại lệ theo phạm vi khóa, thời điểm, nội dung và bút toán; chỉ điều chỉnh sau khi xác định giao dịch trùng thực sự. |
| IDP-26 | Đối soát phát hiện hai lệnh khác mã có cùng mã tham chiếu khách hàng | Kiểm tra chỉ thị và quy tắc tham chiếu; giữ cả hai nếu là giao dịch độc lập hợp lệ, không tự xóa một lệnh. |

Phạm vi hiệu lực của mã lệnh và mã tham chiếu đạt yêu cầu khi khóa chống gửi trùng nhận diện đúng một chỉ thị trong phạm vi đã công bố, nội dung khác nhau không được dùng lại cùng khóa, mã tham chiếu khách hàng được hiểu theo đúng mục đích đối chiếu, hai chỉ thị độc lập vẫn được xử lý riêng, và mọi bút toán/giao dịch chưa rõ kết quả đều truy vết được đến lệnh gốc.
