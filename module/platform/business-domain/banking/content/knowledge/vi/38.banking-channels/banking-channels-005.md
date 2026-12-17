# Khách hàng chuyển kênh khi giao dịch trước chưa rõ kết quả

## 1. Bản chất nghiệp vụ

Khách hàng có thể bắt đầu một giao dịch trên Mobile Banking, Internet Banking, ATM, quầy hoặc kênh doanh nghiệp, nhưng không nhận được kết quả rõ ràng do mất kết nối, hết phiên, timeout hoặc kênh trung gian chưa phản hồi. Khách hàng sau đó mở một kênh khác để kiểm tra hoặc tiếp tục giao dịch.

Rủi ro chính là ngân hàng không nhận diện được yêu cầu mới là:

- Lần gửi lại của cùng một chỉ thị thanh toán đã được gửi ở kênh trước; hay
- Một chỉ thị thanh toán mới, độc lập mà khách hàng thực sự muốn thực hiện.

Hai trường hợp này có kết quả tài chính khác nhau. Một chỉ thị bị gửi lại chỉ được tạo một hiệu lực tài chính, dù xuất hiện nhiều lần ở các kênh. Hai chỉ thị độc lập được khách hàng xác nhận riêng phải được xử lý riêng nếu từng chỉ thị hợp lệ, được cấp quyền và có đủ số dư/hạn mức.

Không thể kết luận giao dịch thất bại chỉ vì ứng dụng hiển thị timeout. Kênh có thể mất phản hồi sau khi Core Banking đã ghi sổ; hoặc Core Banking đã nhận lệnh nhưng còn chờ hệ thống thanh toán bên ngoài. Ngược lại, thông báo “đã gửi yêu cầu” cũng không chứng minh tiền đã bị trích.

Vì vậy, khi khách hàng chuyển kênh, ngân hàng phải tra cứu trạng thái của chỉ thị ban đầu, dùng cùng một mã tham chiếu nghiệp vụ xuyên suốt các kênh, kiểm tra số dư và khoản giữ, xác định kết quả ghi sổ rồi mới quyết định bước tiếp theo.

Bài này tập trung vào kênh giao dịch ngân hàng, trạng thái chuyển tiền đa kênh, xác thực và hạn mức, số dư, bút toán, retry, hai chỉ thị độc lập và đối soát. Các kênh và SLA trong ví dụ là giả định đào tạo; quy định sản phẩm, hợp đồng và chính sách của ngân hàng quyết định cách triển khai thực tế.

## 2. Phân biệt kênh, phiên giao dịch và chỉ thị nghiệp vụ

### 2.1. Kênh giao dịch

Kênh là phương thức khách hàng hoặc người được ủy quyền dùng để yêu cầu ngân hàng thực hiện nghiệp vụ.

| Kênh | Ví dụ nghiệp vụ | Bằng chứng xác thực thường gặp |
|---|---|---|
| Quầy giao dịch | Chuyển tiền, nộp/rút tiền, yêu cầu tra soát | Giấy tờ, chữ ký mẫu, chữ ký người đại diện, kiểm soát giao dịch viên |
| ATM/CDM | Rút tiền, chuyển tiền hoặc nộp tiền theo tính năng thiết bị | Thẻ, PIN, xác thực bổ sung theo sản phẩm |
| Mobile Banking | Chuyển tiền, thanh toán hóa đơn, quản lý người thụ hưởng | Thiết bị đăng ký, PIN, sinh trắc học, OTP hoặc xác thực tăng cường |
| Internet Banking | Chuyển tiền, thanh toán, lập lệnh doanh nghiệp | Thông tin đăng nhập, OTP/chữ ký số, phương thức phê duyệt |
| Contact Center | Tra cứu, khóa dịch vụ, một số yêu cầu được phép | Xác minh danh tính và xác thực theo mức rủi ro |
| Kênh doanh nghiệp/API/Host-to-Host | Lệnh chi lương, thanh toán nhà cung cấp, lệnh theo lô | Chứng thư số, khóa/kênh xác thực, người lập và người duyệt |

Danh sách chức năng không mặc định giống nhau ở mọi ngân hàng. Ví dụ, Contact Center có thể chỉ được tra cứu và khóa dịch vụ, không được quyền tạo lệnh chuyển tiền.

### 2.2. Phiên kênh và chỉ thị thanh toán

Một giao dịch có thể xuất hiện dưới nhiều phiên kênh:

- Phiên Mobile Banking có mã phiên riêng.
- Phiên Internet Banking có mã phiên khác.
- Kênh quầy có số tiếp nhận/chứng từ riêng.

Các mã phiên này không phải là mã định danh duy nhất của chỉ thị thanh toán. Ngân hàng cần một mã tham chiếu nghiệp vụ ổn định để liên kết mọi lần gửi, tra cứu và phản hồi của cùng một chỉ thị.

Ví dụ:

| Thuộc tính | Giá trị |
|---|---|
| Mã khách hàng | CUS-MP-038 |
| Tài khoản nguồn | 100-200-300 |
| Mã chỉ thị thanh toán | TRF-MP-20270601-001 |
| Phiên Mobile Banking | MOB-SESSION-8821 |
| Phiên Internet Banking | WEB-SESSION-4107 |
| Số tiền | 30.000.000 VND |
| Người thụ hưởng | CTY Vận tải Minh Long |
| Nội dung | Thanh toán hóa đơn ML-0601 |

Nếu khách mở Internet Banking để kiểm tra lệnh Mobile, mã chỉ thị TRF-MP-20270601-001 vẫn giữ nguyên. Phiên Internet chỉ là kênh truy cập mới để tra cứu chỉ thị đó.

### 2.3. Cùng một chỉ thị và hai chỉ thị độc lập

| Dấu hiệu | Cùng một chỉ thị được gửi lại | Hai chỉ thị độc lập |
|---|---|---|
| Ý định của khách hàng | Một lần thanh toán | Hai lần thanh toán riêng |
| Mã tham chiếu nghiệp vụ | Giữ nguyên | Mỗi chỉ thị có mã riêng |
| Số tiền/người thụ hưởng | Có thể giống nhau | Có thể giống hoặc khác nhau |
| Phiên kênh | Có thể khác nhau | Có thể khác nhau |
| Xử lý số dư | Chỉ một lần ghi Nợ | Mỗi chỉ thị hợp lệ ghi Nợ một lần |
| Kết quả khi gửi lại | Trả trạng thái của chỉ thị gốc | Thực hiện chỉ thị mới nếu đủ điều kiện |

Không thể kết luận giao dịch trùng chỉ bằng số tài khoản, số tiền, người thụ hưởng hoặc thời điểm. Hai hóa đơn khác nhau có thể cùng số tiền và cùng người nhận; ngược lại, một chỉ thị bị gửi lại có thể đến từ một kênh khác với phiên và mã yêu cầu kỹ thuật mới.

## 3. Hồ sơ khách hàng và chính sách kênh mẫu

### 3.1. Hồ sơ khách hàng

Ngân hàng phục vụ khách hàng cá nhân Nguyễn Minh Phát:

| Thuộc tính | Giá trị |
|---|---|
| Mã khách hàng | CUS-MP-038 |
| Tài khoản thanh toán | 100-200-300 |
| Đồng tiền | VND |
| Số dư kế toán đầu tình huống | 100.000.000 |
| Khoản tiền đang giữ | 10.000.000 |
| Số dư khả dụng đầu tình huống | 90.000.000 |
| Trạng thái tài khoản | Hoạt động, được phép ghi Nợ |
| Trạng thái Mobile Banking | Đã đăng ký |
| Trạng thái Internet Banking | Đã đăng ký |
| Người thụ hưởng | CTY Vận tải Minh Long |

Khoản tiền giữ 10 triệu được dành cho một nghĩa vụ khác và không thể sử dụng cho chuyển tiền trong tình huống này. Ví dụ không có thấu chi và không tính phí chuyển tiền để tập trung vào biến động số dư gốc.

### 3.2. Hạn mức mẫu

| Loại hạn mức | Mức giới hạn |
|---|---:|
| Hạn mức chuyển tiền trong ngày của khách hàng | 100.000.000 |
| Hạn mức mỗi giao dịch qua Mobile Banking | 50.000.000 |
| Hạn mức mỗi giao dịch qua Internet Banking | 80.000.000 |
| Hạn mức mỗi giao dịch tại quầy | Theo hồ sơ/chính sách phê duyệt |
| Hạn mức thấu chi | 0 |

Hạn mức trong ngày là hạn mức tổng của khách hàng theo chính sách mẫu, không phải hạn mức riêng có thể sử dụng lại khi đổi kênh. Một khoản chuyển đã ghi sổ trên Mobile vẫn tiêu thụ hạn mức ngày khi khách tiếp tục giao dịch trên Internet hoặc tại quầy.

### 3.3. Kiểm tra trước khi thực hiện

Mỗi kênh phải áp dụng các điều kiện chung và điều kiện riêng:

- Tài khoản nguồn hoạt động và được phép ghi Nợ.
- Số dư khả dụng đủ cho số tiền và phí nếu có.
- Người yêu cầu có quyền trên tài khoản.
- Chỉ thị thuộc phạm vi ủy quyền và chữ ký hợp lệ.
- Người thụ hưởng và mục đích chuyển tiền đáp ứng quy định.
- Hạn mức giao dịch, hạn mức ngày và hạn mức theo kênh còn đủ.
- Giao dịch không bị chặn bởi trạng thái phong tỏa, cảnh báo hoặc kiểm soát bắt buộc.
- Phương thức xác thực phù hợp với số tiền, người nhận và mức rủi ro.

Đổi kênh không làm mất hiệu lực các điều kiện này. Khách hàng không thể dùng hạn mức Internet để vượt hạn mức tổng trong ngày, hoặc chuyển sang quầy để bỏ qua một lệnh đang bị kiểm soát.

## 4. Tình huống chính: Mobile timeout, khách chuyển sang Internet

### 4.1. Diễn biến

Ngày 01/06/2027, khách hàng tạo lệnh chuyển 30.000.000 VND trên Mobile Banking:

| Thuộc tính | Giá trị |
|---|---|
| Mã chỉ thị | TRF-MP-20270601-001 |
| Kênh khởi tạo | Mobile Banking |
| Tài khoản nguồn | 100-200-300 |
| Người thụ hưởng | CTY Vận tải Minh Long |
| Số tiền | 30.000.000 |
| Nội dung | Thanh toán hóa đơn ML-0601 |
| Hạn mức còn lại trước giao dịch | 100.000.000 |

Khách đã xác thực và nhấn xác nhận. Mobile Banking gửi yêu cầu nhưng kết nối bị ngắt trước khi hiển thị kết quả. Màn hình báo “Không nhận được phản hồi, vui lòng kiểm tra trạng thái giao dịch”.

Khách mở Internet Banking và thấy chưa có thông báo thành công. Khách chọn tra cứu giao dịch theo mã tham chiếu ban đầu.

### 4.2. Kết quả đúng khi chỉ thị đã được Core Banking chấp nhận

Internet Banking tra cứu TRF-MP-20270601-001 và nhận trạng thái “Đang xử lý”. Kênh phải hiển thị đây là chỉ thị cũ đang chờ kết quả, không tạo một lệnh chuyển tiền mới.

Sau đó Core Banking xác nhận đã ghi sổ:

- Tài khoản nguồn bị ghi Nợ 30.000.000 VND đúng một lần.
- Người thụ hưởng được ghi Có hoặc lệnh được chuyển sang trạng thái chờ thanh toán liên ngân hàng tùy loại chuyển tiền.
- Hạn mức ngày giảm 30.000.000 VND.
- Trạng thái của cùng mã chỉ thị chuyển thành “Đã ghi sổ” hoặc trạng thái hoàn tất tương ứng.
- Internet Banking và Mobile Banking cùng hiển thị kết quả của chỉ thị đó.

### 4.3. Biến động số dư

Trước giao dịch:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư kế toán | 100.000.000 |
| Tiền đang giữ | 10.000.000 |
| Số dư khả dụng | 90.000.000 |

Sau khi ghi Nợ 30 triệu:

| Chỉ tiêu | Trước | Biến động | Sau |
|---|---:|---:|---:|
| Số dư kế toán | 100.000.000 | -30.000.000 | 70.000.000 |
| Tiền đang giữ | 10.000.000 | 0 | 10.000.000 |
| Số dư khả dụng | 90.000.000 | -30.000.000 | 60.000.000 |
| Hạn mức chuyển trong ngày đã dùng | 0 | +30.000.000 | 30.000.000 |
| Hạn mức ngày còn lại | 100.000.000 | -30.000.000 | 70.000.000 |

Khoản giữ 10 triệu không được giải phóng bởi giao dịch chuyển tiền. Số dư khả dụng sau chuyển là 60 triệu.

## 5. Khi trạng thái chỉ thị ban đầu chưa rõ

### 5.1. Các trạng thái cần phân biệt

| Trạng thái | Ý nghĩa nghiệp vụ | Hành động khi khách chuyển kênh |
|---|---|---|
| Nháp | Khách mới nhập thông tin, chưa xác nhận | Có thể tiếp tục hoặc hủy theo phiên |
| Chờ xác thực | Đã nhập lệnh, chưa hoàn tất xác thực | Tiếp tục xác thực theo chính sách; không ghi Nợ |
| Đã xác thực | Đã đáp ứng xác thực, chưa chắc đã ghi sổ | Tra cứu cùng mã chỉ thị |
| Đã tiếp nhận | Ngân hàng đã nhận chỉ thị | Không tạo chỉ thị khác chỉ vì thiếu phản hồi |
| Đang xử lý | Đang kiểm tra, giữ tiền hoặc gửi hệ thống thanh toán | Giữ trạng thái chờ và tra cứu kết quả gốc |
| Đã giữ tiền | Số tiền được dành cho chỉ thị, chưa nhất thiết đã ghi sổ | Không cho chỉ thị khác sử dụng cùng phần tiền |
| Đã ghi sổ | Đã có hiệu lực tài chính trên sổ | Không trích lần nữa |
| Đang chờ thanh toán ngoài | Đã ghi nhận phần ngân hàng nhưng chờ mạng/đối tác xác nhận | Tiếp tục theo dõi cùng mã |
| Thành công | Đã đạt điều kiện hoàn tất theo loại chuyển tiền | Hiển thị kết quả gốc ở mọi kênh |
| Bị từ chối | Có kết quả từ chối cuối cùng, chưa phát sinh hiệu lực tài chính | Có thể tạo chỉ thị mới sau khi khách xác nhận |
| Đã đảo | Giao dịch đã ghi sổ nhưng sau đó có bút toán đảo hợp lệ | Hiển thị cả giao dịch gốc và giao dịch đảo |
| Chưa rõ kết quả | Chưa đủ bằng chứng để kết luận thành công hay thất bại | Không gửi lệnh mới thay thế; đưa vào đối soát |

“Đã tiếp nhận” không đồng nghĩa “đã ghi sổ”. “Đang xử lý” cũng không đồng nghĩa “thất bại”. Kênh phải thể hiện đúng trạng thái để khách không tạo giao dịch thứ hai do hiểu nhầm.

### 5.2. Khi có khoản giữ tiền

Nếu ngân hàng đã giữ 30 triệu cho chỉ thị nhưng chưa ghi sổ:

- Số dư kế toán có thể vẫn là 100 triệu.
- Tiền đang giữ tăng từ 10 triệu lên 40 triệu.
- Số dư khả dụng giảm từ 90 triệu xuống 60 triệu.
- Hạn mức ngày có thể được dành trước theo chính sách, nhưng phải phân biệt hạn mức đã dùng và hạn mức đang giữ.
- Khi lệnh thành công, khoản giữ được chuyển thành bút toán ghi Nợ; không trừ thêm 30 triệu lần thứ hai khỏi số dư khả dụng.
- Khi lệnh bị từ chối cuối cùng, khoản giữ được giải phóng và hạn mức đang giữ được trả lại.

Nếu chưa xác định lệnh có thành công hay không, không giải phóng khoản giữ chỉ vì khách đã đóng ứng dụng. Giải phóng sớm có thể cho phép khách sử dụng cùng số tiền cho một lệnh khác trong khi lệnh cũ vẫn đang được xử lý.

### 5.3. Khi đã ghi Nợ nhưng chờ kết quả bên ngoài

Với chuyển tiền liên ngân hàng, ngân hàng có thể đã ghi Nợ tài khoản nguồn và gửi lệnh ra hệ thống thanh toán, nhưng chưa nhận xác nhận cuối cùng từ ngân hàng thụ hưởng.

Trong trường hợp đó:

- Không ghi Nợ tài khoản nguồn lần thứ hai.
- Không tự hoàn tiền chỉ vì chưa có phản hồi.
- Giữ mã giao dịch, mã tham chiếu thanh toán và trạng thái chờ.
- Đối chiếu phản hồi từ hệ thống thanh toán/ngân hàng thụ hưởng.
- Chỉ ghi bút toán đảo hoặc hoàn khi có kết quả thất bại/trả về hợp lệ.

## 6. Quy tắc chuyển kênh

### 6.1. Khách chọn tra cứu giao dịch cũ

Khi khách mở kênh mới để xem trạng thái:

1. Xác định khách hàng và quyền truy cập.
2. Tra cứu bằng mã chỉ thị nghiệp vụ hoặc mã giao dịch đã cấp.
3. Hiển thị ngày giờ, số tiền, tài khoản nguồn đã che một phần, người thụ hưởng và trạng thái.
4. Nếu đang xử lý, hiển thị hướng dẫn chờ hoặc tra soát theo chính sách.
5. Nếu đã ghi sổ/thành công, hiển thị chứng từ và mã tham chiếu gốc.
6. Nếu bị từ chối cuối cùng, hiển thị lý do phù hợp và cho phép khách tạo chỉ thị mới sau khi xác nhận.

Kênh tra cứu không được tự thay đổi người thụ hưởng, số tiền hoặc nội dung của chỉ thị đã xác nhận.

### 6.2. Khách muốn gửi lại cùng chỉ thị

Nếu khách bấm “Gửi lại” do không thấy phản hồi:

- Kênh phải tra cứu trạng thái chỉ thị gốc trước.
- Nếu đang xử lý hoặc chưa rõ kết quả, trả trạng thái hiện tại và không phát hành lệnh tài chính mới.
- Nếu đã ghi sổ/thành công, trả lại kết quả giao dịch gốc.
- Nếu đã bị từ chối cuối cùng và chưa có hiệu lực tài chính, cho phép khách khởi tạo chỉ thị mới với xác nhận rõ ràng.
- Nếu chỉ thị đã đảo/hoàn, hiển thị giao dịch gốc và kết quả đảo/hoàn; không tự coi như lệnh chưa từng tồn tại.

Việc gửi lại một thông điệp kỹ thuật có thể tạo một mã phiên hoặc mã yêu cầu kênh mới, nhưng phải giữ liên kết với cùng mã chỉ thị nghiệp vụ.

### 6.3. Khách muốn tạo chỉ thị thanh toán mới

Nếu khách thực sự muốn thanh toán thêm một lần:

- Khách tạo một chỉ thị mới và xác nhận rõ số tiền, người thụ hưởng, nội dung.
- Ngân hàng cấp mã chỉ thị mới.
- Kiểm tra lại số dư khả dụng và hạn mức tổng trong ngày.
- Xác thực theo số tiền và mức rủi ro của chỉ thị mới.
- Ghi nhận đây là giao dịch độc lập.

Nếu khách nói “tôi muốn trả thêm 30 triệu nữa”, ngân hàng không được tự suy ra đó là retry. Cần có xác nhận chỉ thị mới, mã mới và bằng chứng ủy quyền riêng.

## 7. Hai lệnh hợp lệ cùng trừ tiền trên một tài khoản

### 7.1. Tình huống hai chỉ thị độc lập

Khách hàng có số dư khả dụng 90 triệu và chủ động lập hai lệnh:

| Thuộc tính | Chỉ thị A | Chỉ thị B |
|---|---|---|
| Mã chỉ thị | TRF-MP-20270601-101 | TRF-MP-20270601-102 |
| Kênh | Mobile Banking | Internet Banking |
| Số tiền | 20.000.000 | 20.000.000 |
| Người thụ hưởng | CTY Vận tải Minh Long | CTY Vận tải Minh Long |
| Nội dung | Hóa đơn ML-0601A | Hóa đơn ML-0601B |
| Xác nhận của khách | Riêng | Riêng |

Hai chỉ thị khác mã, khác nội dung và được khách xác nhận độc lập. Nếu cả hai đều hợp lệ, hạn mức và số dư cho phép, ngân hàng phải thực hiện cả hai.

Sau khi ghi sổ:

| Chỉ tiêu | Trước | Sau chỉ thị A | Sau chỉ thị B |
|---|---:|---:|---:|
| Số dư kế toán | 100.000.000 | 80.000.000 | 60.000.000 |
| Tiền đang giữ | 10.000.000 | 10.000.000 | 10.000.000 |
| Số dư khả dụng | 90.000.000 | 70.000.000 | 50.000.000 |
| Hạn mức ngày đã dùng | 0 | 20.000.000 | 40.000.000 |
| Hạn mức ngày còn lại | 100.000.000 | 80.000.000 | 60.000.000 |

Đây là hai lần ghi Nợ hợp lệ. Không được gộp thành một lần chỉ vì cùng tài khoản, cùng người thụ hưởng, cùng số tiền và cùng ngày.

### 7.2. Một chỉ thị bị gửi lại qua hai kênh

Nếu chỉ thị A được tạo trên Mobile, sau đó khách mở Internet và bấm gửi lại cùng mã TRF-MP-20270601-101, ngân hàng chỉ thực hiện một lần chuyển 20 triệu. Việc đổi kênh không tạo ra chỉ thị B.

### 7.3. Không deduplicate theo thuộc tính giao dịch

Không dùng riêng các thuộc tính sau để kết luận giao dịch trùng:

- Cùng tài khoản nguồn.
- Cùng số tiền.
- Cùng người thụ hưởng.
- Cùng nội dung chuyển tiền.
- Cùng ngày hoặc gần nhau về thời gian.
- Cùng kênh hoặc khác kênh.

Các thuộc tính này có thể giúp cảnh báo khách hàng hoặc hỗ trợ điều tra, nhưng định danh chỉ thị phải dựa trên mã nghiệp vụ, bằng chứng xác nhận và liên kết của lần gửi lại.

### 7.4. Hai chỉ thị độc lập nhưng không đủ số dư

Giả sử số dư khả dụng chỉ còn 35 triệu, khách tạo hai chỉ thị độc lập, mỗi chỉ thị 20 triệu:

- Chỉ thị A được giữ tiền/ghi sổ trước, số dư khả dụng còn 15 triệu.
- Chỉ thị B được kiểm tra lại trên số dư mới.
- Nếu không cho phép thấu chi và không cho phép thu một phần, B bị từ chối do thiếu tiền.
- Nếu chính sách cho phép giữ một phần, chỉ thị B chỉ được xử lý phần được khách cho phép và theo quy tắc sản phẩm; không tự chia giao dịch nếu khách chưa đồng ý.
- Retry chỉ thị A cùng mã không được trừ thêm 20 triệu.

Hai chỉ thị là độc lập về ý định, nhưng vẫn phải tuân thủ giới hạn số dư và hạn mức tại thời điểm xử lý.

## 8. Xác thực, quyền phê duyệt và hạn mức giữa các kênh

### 8.1. Quyền trên tài khoản

Ngân hàng phải xác định ai có quyền tạo, xác thực, phê duyệt và tra cứu giao dịch:

- Chủ tài khoản cá nhân hoặc người được ủy quyền.
- Người đại diện pháp luật/người được ủy quyền của doanh nghiệp.
- Người lập lệnh và người duyệt lệnh trên kênh doanh nghiệp.
- Giao dịch viên và người kiểm soát tại quầy theo phân quyền.
- Người có quyền tra cứu nhưng không có quyền tạo lệnh.

Việc một khách hàng đăng nhập được kênh không đồng nghĩa mọi tài khoản liên kết đều cho phép ghi Nợ hoặc mọi loại giao dịch đều được cấp quyền.

### 8.2. Xác thực gắn với nội dung chỉ thị

Kết quả xác thực phải gắn với các thông tin trọng yếu:

- Chủ thể thực hiện.
- Tài khoản nguồn.
- Số tiền và đồng tiền.
- Người thụ hưởng.
- Loại giao dịch.
- Thời hạn hiệu lực của xác thực.
- Mức hạn mức và cấp phê duyệt cần thiết.

Nếu khách chuyển sang kênh khác và thay đổi số tiền hoặc người thụ hưởng, ngân hàng phải đánh giá lại yêu cầu xác thực. Không tái sử dụng một mã OTP/chữ ký cho một chỉ thị có nội dung khác nếu chính sách không cho phép.

### 8.3. Hạn mức theo kênh và hạn mức tổng

Ví dụ khách có:

- Hạn mức Mobile: 50 triệu/giao dịch.
- Hạn mức Internet: 80 triệu/giao dịch.
- Hạn mức tổng trong ngày: 100 triệu.

Khách đã chuyển 45 triệu trên Mobile. Sau đó khách tạo lệnh 60 triệu trên Internet:

- 60 triệu không vượt hạn mức riêng Internet 80 triệu.
- Nhưng tổng 45 + 60 = 105 triệu vượt hạn mức tổng 100 triệu.
- Lệnh mới phải bị từ chối hoặc yêu cầu quy trình phê duyệt nâng hạn mức hợp lệ.

Không reset hạn mức tổng khi khách đổi từ Mobile sang Internet, ATM hoặc quầy. Giao dịch đã ghi sổ, giao dịch đang giữ hạn mức và giao dịch bị từ chối phải được tính theo quy tắc hạn mức đã công bố.

### 8.4. Người duyệt doanh nghiệp

Với tài khoản doanh nghiệp có mô hình hai người duyệt:

- Người lập lệnh tạo chỉ thị.
- Người duyệt thứ nhất xác nhận.
- Người duyệt thứ hai hoàn tất phê duyệt nếu quy định yêu cầu.
- Chỉ thị được gửi xử lý sau khi đủ cấp phê duyệt.

Nếu người duyệt chuyển từ Internet Banking sang ứng dụng doanh nghiệp để phê duyệt, đó vẫn là cùng chỉ thị. Không tạo một lệnh mới chỉ vì thay đổi kênh phê duyệt.

## 9. Ghi sổ và tác động đến số dư

### 9.1. Chuyển tiền nội bộ

Khi chuyển 30 triệu từ tài khoản khách hàng sang tài khoản người thụ hưởng cùng ngân hàng, ví dụ bút toán giản lược:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng nguồn | 30.000.000 | |
| Tiền gửi khách hàng thụ hưởng | | 30.000.000 |

Tài khoản nguồn giảm 30 triệu; tài khoản thụ hưởng tăng 30 triệu. Cả hai bút toán phải liên kết cùng mã chỉ thị.

### 9.2. Chuyển tiền liên ngân hàng

Khi chuyển ra ngân hàng khác, ví dụ giản lược:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng nguồn | 30.000.000 | |
| Phải trả thanh toán liên ngân hàng | | 30.000.000 |

Khi thanh toán qua hệ thống liên ngân hàng, ngân hàng xử lý tài khoản thanh toán/tiền gửi tại ngân hàng trung gian theo quy trình kế toán tương ứng. Bút toán cụ thể phụ thuộc hệ thống thanh toán và chính sách kế toán.

Điểm nghiệp vụ cần phân biệt:

- Đã ghi Nợ tài khoản nguồn: tiền khách hàng đã bị trích.
- Đã gửi lệnh ra hệ thống thanh toán: lệnh đã rời kênh nội bộ.
- Đã được ngân hàng thụ hưởng ghi Có: kết quả nhận tiền cuối cùng theo bằng chứng thanh toán.

Ba mốc này có thể không đồng thời.

### 9.3. Chỉ giữ tiền, chưa ghi sổ

Nếu ngân hàng giữ 30 triệu nhưng chưa ghi Nợ:

- Số dư kế toán chưa thay đổi.
- Số dư khả dụng giảm 30 triệu.
- Có bản ghi khoản giữ liên kết với mã chỉ thị.
- Khi ghi sổ, khoản giữ được chuyển thành hiệu lực tài chính theo thiết kế sản phẩm.
- Khi từ chối cuối cùng, giải phóng khoản giữ.

Không tạo bút toán giảm tiền gửi lần nữa nếu khoản tiền đã được trích khi chuyển trạng thái từ giữ sang ghi sổ.

### 9.4. Giao dịch bị đảo hoặc trả về

Nếu chuyển tiền đã ghi sổ nhưng sau đó bị ngân hàng thụ hưởng trả về:

- Giao dịch gốc vẫn tồn tại với mã và bút toán ban đầu.
- Giao dịch trả về/đảo có mã riêng và tham chiếu giao dịch gốc.
- Ghi Có lại tài khoản khách hàng theo ngày giá trị của giao dịch hoàn trả.
- Hoàn phí nếu điều khoản/chính sách yêu cầu.
- Hạn mức ngày được điều chỉnh theo quy tắc hoàn/đảo đã công bố.

Không xóa giao dịch gốc hoặc sửa trạng thái lịch sử thành “chưa từng xảy ra”. Khách hàng cần nhìn thấy cả lệnh gốc và kết quả trả về/đảo.

## 10. Trạng thái hiển thị thống nhất trên các kênh

### 10.1. Nội dung tra cứu tối thiểu

Khi khách chuyển kênh, màn hình tra cứu cần hiển thị:

- Mã chỉ thị hoặc mã giao dịch.
- Ngày giờ tạo lệnh.
- Kênh khởi tạo.
- Tài khoản nguồn được che một phần.
- Người thụ hưởng được che theo chính sách.
- Số tiền và đồng tiền.
- Trạng thái hiện tại.
- Ngày giá trị nếu đã xác định.
- Mã tham chiếu thanh toán nếu có.
- Hướng dẫn tiếp theo nếu giao dịch đang xử lý hoặc chưa rõ.

Không hiển thị dữ liệu tài khoản/người thụ hưởng vượt quyền của người đang tra cứu.

### 10.2. Ngôn ngữ trạng thái

| Trạng thái nội bộ | Nội dung khách hàng có thể thấy |
|---|---|
| Đã tiếp nhận | Ngân hàng đã nhận yêu cầu |
| Đang xác thực | Vui lòng hoàn tất xác thực |
| Đang xử lý | Giao dịch đang được xử lý; vui lòng không tạo lệnh thanh toán mới cho cùng yêu cầu |
| Đã giữ tiền | Ngân hàng đã tạm giữ số tiền cho giao dịch |
| Đã ghi sổ | Tài khoản đã được ghi Nợ |
| Đang chờ ngân hàng thụ hưởng | Ngân hàng đã gửi lệnh, đang chờ kết quả |
| Thành công | Giao dịch đã hoàn tất |
| Bị từ chối | Giao dịch không được thực hiện; số tiền giữ đã/đang được giải phóng theo trạng thái |
| Chưa rõ kết quả | Ngân hàng đang xác minh; không gửi lại cùng giao dịch |
| Đã trả về/đảo | Khoản tiền đã được hoàn lại theo giao dịch liên kết |

Không dùng cùng một nhãn “Thành công” cho cả trạng thái đã tiếp nhận, đã ghi Nợ và người thụ hưởng đã nhận tiền. Mức xác nhận phải phù hợp loại chuyển tiền và bằng chứng hiện có.

## 11. Quy trình xử lý khi khách chuyển kênh

| Bước | Nghiệp vụ | Kết quả cần lưu |
|---|---|---|
| 1. Xác minh khách | Xác thực người đang đăng nhập/đến quầy | Chủ thể và kênh tra cứu |
| 2. Nhận diện chỉ thị | Tra cứu mã nghiệp vụ, mã giao dịch hoặc tham chiếu | Mã chỉ thị gốc |
| 3. Lấy trạng thái chuẩn | Đọc trạng thái Core Banking và hệ thống thanh toán | Trạng thái hiện tại, thời điểm cập nhật |
| 4. Kiểm tra hiệu lực tài chính | Kiểm tra bút toán Nợ/Có và khoản giữ | Số tiền đã trích/đang giữ |
| 5. Kiểm tra hạn mức | Xác định hạn mức đã dùng/đang giữ trong ngày | Hạn mức còn lại |
| 6. Trả kết quả trên kênh mới | Hiển thị trạng thái của chỉ thị gốc | Mã chỉ thị, nội dung, hướng dẫn |
| 7. Nếu khách yêu cầu giao dịch mới | Thu nhận chỉ thị mới và xác nhận riêng | Mã mới, bằng chứng xác nhận |
| 8. Kiểm tra số dư và quyền | Kiểm tra lại số dư, hạn mức, xác thực, người thụ hưởng | Kết quả kiểm tra |
| 9. Thực hiện hoặc từ chối | Ghi sổ đúng một lần cho từng chỉ thị độc lập | Bút toán, trạng thái |
| 10. Đối soát | Khớp kênh, Core Banking và hệ thống thanh toán | Kết quả/ngoại lệ |

## 12. Ngoại lệ và cách xử lý

| Tình huống | Cách xử lý nghiệp vụ | Tác động số dư/hạn mức |
|---|---|---|
| Mobile timeout sau khi Core đã ghi Nợ | Tra cứu mã gốc, trả kết quả đã ghi sổ | Không trích lần hai |
| Mobile timeout khi lệnh đang xử lý | Hiển thị chờ kết quả trên mọi kênh | Giữ tiền/hạn mức nếu chính sách đã giữ |
| Khách gửi lại trên Internet cùng mã | Liên kết với chỉ thị cũ | Một hiệu lực tài chính |
| Khách tạo lệnh mới có mã riêng | Kiểm tra quyền, số dư và hạn mức như giao dịch mới | Có thể ghi Nợ thêm nếu hợp lệ |
| Kênh mới chưa thấy giao dịch cũ | Tra cứu nguồn trạng thái chuẩn theo mã gốc | Không kết luận thất bại chỉ vì danh sách kênh chưa đồng bộ |
| Đã giữ tiền nhưng bị từ chối cuối cùng | Giải phóng khoản giữ và hạn mức giữ | Khả dụng tăng lại |
| Đã ghi Nợ, chờ ngân hàng thụ hưởng | Theo dõi cùng mã và đối soát | Không ghi Nợ lần nữa |
| Hệ thống thanh toán trả về | Ghi giao dịch hoàn/đảo liên kết | Cộng lại tiền theo ngày giá trị |
| Người thụ hưởng sai | Từ chối trước ghi sổ hoặc xử lý tra soát nếu đã gửi | Không tự đổi người nhận trên lệnh cũ |
| Khách đổi số tiền sau xác thực | Tạo chỉ thị mới hoặc xác thực lại theo chính sách | Kiểm tra lại hạn mức |
| Khách đổi tài khoản nguồn | Xem là chỉ thị mới nếu nội dung nguồn thay đổi | Kiểm tra số dư tài khoản mới |
| Hạn mức Mobile còn nhưng hạn mức tổng hết | Từ chối giao dịch mới | Không được vượt hạn mức tổng khi đổi kênh |
| Tài khoản bị phong tỏa khi lệnh chờ | Xử lý theo thời điểm và căn cứ phong tỏa | Không tự giải phóng/ghi Nợ trái quy định |
| Hai lệnh độc lập cùng lúc | Kiểm tra số dư và giữ chỗ tuần tự/nhất quán | Không dùng trùng số dư |
| Thiếu mã tham chiếu từ khách | Tìm theo thông tin được phép và xác minh | Không tạo lệnh mới khi chưa rõ |
| Kênh báo thành công nhưng Core chưa ghi sổ | Kiểm tra trạng thái nguồn; điều chỉnh thông báo | Không coi là đã trích |
| Core đã ghi sổ nhưng kênh báo thất bại | Đồng bộ trạng thái và thông báo lại | Không đảo chỉ vì lỗi hiển thị |
| Khách khiếu nại bị trừ hai lần | Đối chiếu mã lệnh, bút toán và sao kê | Hoàn/điều chỉnh nếu xác nhận trùng |

## 13. Đối soát giao dịch chưa rõ kết quả

### 13.1. Các nguồn đối chiếu

| Nguồn | Dữ liệu cần kiểm tra |
|---|---|
| Nhật ký kênh | Mã phiên, mã yêu cầu, thời điểm gửi và phản hồi |
| Hồ sơ chỉ thị nghiệp vụ | Mã chỉ thị, khách hàng, tài khoản, số tiền, người thụ hưởng |
| Core Banking | Trạng thái lệnh, khoản giữ, bút toán và số dư |
| Hệ thống thanh toán | Mã tham chiếu, trạng thái gửi, chấp nhận, từ chối hoặc trả về |
| Tài khoản khách hàng | Số dư kế toán, số dư khả dụng, khoản giữ và giao dịch ghi Nợ |
| Hạn mức | Số đã dùng, số đang giữ, số được giải phóng |
| Thông báo khách hàng | Nội dung và trạng thái thông báo trên từng kênh |

### 13.2. Quy tắc kết luận

| Bằng chứng | Kết luận nghiệp vụ |
|---|---|
| Có bút toán Nợ và trạng thái Core đã ghi sổ | Chỉ thị đã có hiệu lực ghi Nợ |
| Có khoản giữ, chưa có bút toán Nợ | Chỉ thị đang giữ tiền, chưa kết luận đã ghi sổ |
| Có xác nhận từ chối cuối cùng và không có bút toán | Chỉ thị không được thực hiện |
| Có bút toán Nợ và thông điệp thanh toán đang chờ | Đã trích, đang chờ kết quả thanh toán |
| Có bút toán hoàn/đảo tham chiếu giao dịch gốc | Tiền đã được hoàn/đảo theo giao dịch liên kết |
| Kênh timeout nhưng chưa có bằng chứng Core/kênh thanh toán | Chưa rõ kết quả, cần điều tra |

Không dùng riêng nhật ký giao diện để kết luận hiệu lực tài chính. Bằng chứng phải được đối chiếu với sổ tiền và hệ thống thanh toán.

### 13.3. Quy trình điều tra cuối ngày

1. Lập danh sách chỉ thị đã tiếp nhận nhưng chưa có kết quả cuối cùng.
2. Gom các lần gửi từ Mobile, Internet, ATM, quầy hoặc API theo mã chỉ thị gốc.
3. Kiểm tra mỗi mã chỉ thị có bao nhiêu bút toán ghi Nợ.
4. Kiểm tra khoản giữ có bị tạo nhiều lần hoặc chưa được giải phóng không.
5. Đối chiếu hạn mức đã dùng và hạn mức đang giữ.
6. Đối chiếu mã tham chiếu của hệ thống thanh toán.
7. Xác định thành công, từ chối, đang chờ hoặc đã trả về.
8. Nếu phát hiện ghi Nợ trùng, lập giao dịch điều chỉnh/hoàn theo thẩm quyền và tham chiếu các bút toán liên quan.
9. Nếu chưa đủ bằng chứng, giữ trạng thái cần đối soát, phân công đơn vị xử lý và thời hạn.

### 13.4. Phương trình kiểm tra số dư

\[
\text{Số dư kế toán cuối}
= \text{Số dư đầu}
+ \text{Tiền vào}
- \text{Tiền ra}
\pm \text{Điều chỉnh hợp lệ}
\]

\[
\text{Số dư khả dụng}
= \text{Số dư kế toán}
- \text{Tiền đang giữ/phong tỏa}
- \text{Khoản giữ chỗ khác}
\]

Đối với một chỉ thị chuyển tiền, tổng số bút toán ghi Nợ có hiệu lực không được vượt số tiền được chấp nhận của chỉ thị đó, trừ phí hợp lệ được hạch toán riêng. Nếu có giao dịch đảo/hoàn, phải liên kết với bút toán gốc.

## 14. Bút toán minh họa

### 14.1. Chuyển tiền nội bộ thành công

Chỉ thị TRF-MP-20270601-001 chuyển 30 triệu trong cùng ngân hàng:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng Nguyễn Minh Phát | 30.000.000 | |
| Tiền gửi khách hàng CTY Vận tải Minh Long | | 30.000.000 |

Chỉ một cặp bút toán được ghi cho chỉ thị, dù khách đã xem hoặc gửi lại từ hai kênh.

### 14.2. Chuyển tiền liên ngân hàng đã ghi Nợ, chờ kết quả

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng nguồn | 30.000.000 | |
| Phải trả thanh toán liên ngân hàng | | 30.000.000 |

Khi thanh toán qua hệ thống liên ngân hàng, ngân hàng xử lý tài khoản thanh toán/tiền gửi tại ngân hàng trung gian theo quy trình. Bút toán cụ thể phụ thuộc hệ thống thanh toán và chính sách kế toán.

### 14.3. Giao dịch bị đảo

Khi có căn cứ hoàn 30 triệu:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải thu/tiền nhận hoàn từ hệ thống thanh toán | 30.000.000 | |
| Tiền gửi khách hàng nguồn | | 30.000.000 |

Đây là bút toán hoàn/đảo có tham chiếu giao dịch gốc, không phải xóa bút toán Nợ đã phát sinh.

## 15. Tải cao và yêu cầu độ trễ

Vào thời điểm trả lương, cuối tháng hoặc các đợt thanh toán lớn, cùng một tài khoản có thể phát sinh nhiều lệnh trên nhiều kênh. Ngân hàng cần bảo đảm:

- Trạng thái của một mã chỉ thị được tra cứu thống nhất trên mọi kênh.
- Trạng thái đã ghi sổ được phản ánh kịp thời; trạng thái chưa rõ không bị hiển thị thành thất bại.
- Một chỉ thị chỉ tạo một hiệu lực ghi Nợ, dù có nhiều lần gửi hoặc nhiều phiên kênh.
- Hai chỉ thị độc lập được giữ riêng và được kiểm tra số dư/hạn mức riêng.
- Kiểm tra số dư và giữ tiền không cho phép hai lệnh đồng thời sử dụng cùng một khoản khả dụng.
- Hạn mức tổng trong ngày được cập nhật xuyên kênh.
- Giao dịch đang chờ thanh toán ngoài không bị gửi lại thành một chỉ thị mới.
- Giao dịch đảo/hoàn được liên kết và phản ánh đúng số dư, hạn mức.
- Nhật ký kênh, Core Banking và hệ thống thanh toán có thể đối chiếu theo mã tham chiếu.

Có thể đặt mục tiêu tham chiếu p95 dưới 2 giây cho truy vấn trạng thái một chỉ thị và p99 dưới 5 giây cho phản hồi tra cứu trên kênh khác trong điều kiện tải bình thường. Có thể đặt mục tiêu trạng thái mới được phổ biến đến các kênh trong vòng 5 giây. Đây là giả định SLA để kiểm thử, không phải chuẩn chung cho mọi ngân hàng.

Nếu trạng thái chưa thể xác định trong SLA, kênh phải tiếp tục hiển thị “Chưa rõ kết quả/Đang đối soát”, cung cấp mã tham chiếu và hướng dẫn khách hàng. Không đánh dấu thất bại để cho phép gửi lại, không tự giải phóng khoản giữ và không ghi Nợ thêm để rút ngắn thời gian phản hồi.

## 16. Tình huống thực hành

### 16.1. Đề bài

Dựa trên hồ sơ CUS-MP-038:

1. Tài khoản 100-200-300 có số dư kế toán 100 triệu VND.
2. Có khoản giữ 10 triệu VND; số dư khả dụng 90 triệu VND.
3. Hạn mức tổng chuyển tiền trong ngày là 100 triệu VND.
4. Hạn mức mỗi giao dịch Mobile là 50 triệu; Internet là 80 triệu.
5. Khách tạo chỉ thị TRF-MP-20270601-001 chuyển 30 triệu trên Mobile Banking, xác thực thành công nhưng màn hình timeout.
6. Khách mở Internet Banking để tra cứu chỉ thị cũ.

Yêu cầu:

- Xác định việc chuyển kênh có tạo một chỉ thị thanh toán mới không.
- Nêu bằng chứng cần kiểm tra để kết luận lệnh đã ghi Nợ hay chưa.
- Tính số dư kế toán, số dư khả dụng và hạn mức sau khi lệnh thành công.
- Xử lý trường hợp chỉ có khoản giữ mà chưa ghi sổ.
- Phân biệt với tình huống khách tạo hai lệnh riêng, mỗi lệnh 20 triệu, có hai mã chỉ thị và xác nhận riêng.
- Nêu cách xử lý khi hai lệnh độc lập cùng lúc nhưng số dư khả dụng không đủ.

### 16.2. Hướng dẫn tự đối chiếu

Với một chỉ thị 30 triệu đã ghi sổ:

- Số dư kế toán: 100 - 30 = 70 triệu.
- Khoản giữ: 10 triệu.
- Số dư khả dụng: 70 - 10 = 60 triệu.
- Hạn mức ngày đã dùng: 30 triệu.
- Hạn mức ngày còn lại: 70 triệu.
- Chuyển sang Internet để tra cứu không tạo thêm bút toán.

Nếu mới giữ tiền mà chưa ghi sổ:

- Số dư kế toán vẫn là 100 triệu.
- Khoản giữ gồm 10 triệu ban đầu và 30 triệu cho lệnh đang xử lý.
- Số dư khả dụng còn 60 triệu.
- Chưa kết luận đã ghi Nợ.

Với hai lệnh độc lập 20 triệu mỗi lệnh:

- Nếu cả hai được xác nhận riêng và đều đủ điều kiện, tổng ghi Nợ là 40 triệu.
- Số dư kế toán còn 60 triệu.
- Khoản giữ vẫn là 10 triệu.
- Số dư khả dụng còn 50 triệu.
- Nếu chỉ thị đầu đã thành công và được gửi lại cùng mã, lần gửi lại không tạo khoản ghi Nợ thứ hai.

## 17. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| CH-01 | Khách tạo lệnh trên Mobile rồi tra cứu trên Internet | Tra cứu được cùng mã chỉ thị nghiệp vụ |
| CH-02 | Mỗi kênh có mã phiên riêng | Mã phiên không tạo thành chỉ thị tài chính mới |
| CH-03 | Khách không có quyền tạo lệnh trên Contact Center | Chỉ cho phép chức năng tra cứu được cấp quyền |
| CH-04 | Khách chuyển từ kênh này sang kênh khác | Không bỏ qua kiểm tra tài khoản, xác thực, hạn mức |
| ID-01 | Gửi lại cùng mã chỉ thị qua kênh khác | Chỉ một hiệu lực tài chính |
| ID-02 | Hai chỉ thị có mã riêng, khách xác nhận riêng | Xử lý như hai giao dịch độc lập nếu đủ điều kiện |
| ID-03 | Hai chỉ thị cùng số tiền/người nhận/ngày | Không deduplicate chỉ dựa trên thuộc tính giao dịch |
| ID-04 | Thông điệp gửi lại có mã yêu cầu kênh mới nhưng cùng mã nghiệp vụ | Liên kết với chỉ thị gốc |
| ST-01 | Kênh timeout sau khi Core ghi Nợ | Tra cứu trả trạng thái đã ghi sổ; không ghi Nợ lần hai |
| ST-02 | Chỉ thị đang xử lý | Hiển thị chờ kết quả trên kênh mới |
| ST-03 | Chỉ thị đã giữ tiền nhưng chưa ghi sổ | Hiển thị đã giữ; số dư kế toán chưa giảm |
| ST-04 | Chỉ thị bị từ chối cuối cùng và chưa có bút toán | Có thể tạo chỉ thị mới sau xác nhận |
| ST-05 | Đã ghi Nợ, chờ ngân hàng thụ hưởng | Không gửi lệnh mới thay thế |
| ST-06 | Giao dịch bị trả về sau ghi sổ | Có giao dịch hoàn/đảo tham chiếu lệnh gốc |
| ST-07 | Kênh chưa đồng bộ trạng thái | Tra cứu nguồn trạng thái chuẩn, không kết luận thất bại |
| BAL-01 | Số dư 100 triệu, giữ 10 triệu | Số dư khả dụng 90 triệu |
| BAL-02 | Ghi Nợ 30 triệu | Số dư kế toán còn 70 triệu |
| BAL-03 | Sau ghi Nợ 30 triệu, giữ 10 triệu | Số dư khả dụng còn 60 triệu |
| BAL-04 | Chỉ giữ thêm 30 triệu, chưa ghi sổ | Số dư kế toán vẫn 100 triệu, khả dụng còn 60 triệu |
| BAL-05 | Giải phóng khoản giữ sau từ chối cuối cùng | Số dư khả dụng tăng lại đúng 30 triệu |
| LIM-01 | Chuyển 30 triệu qua Mobile | Hạn mức ngày đã dùng tăng 30 triệu |
| LIM-02 | Đổi sang Internet trong cùng ngày | Hạn mức tổng vẫn giữ phần đã dùng trên Mobile |
| LIM-03 | Mobile 45 triệu, Internet 60 triệu, hạn mức tổng 100 triệu | Lệnh thứ hai bị chặn vì tổng 105 triệu |
| LIM-04 | Hạn mức theo kênh còn nhưng hạn mức tổng hết | Không cho phép vượt hạn mức tổng |
| LIM-05 | Hai lệnh độc lập cùng lúc | Tổng giữ/ghi sổ không vượt hạn mức và số dư |
| AUTH-01 | Thay đổi số tiền/người thụ hưởng sau xác thực | Đánh giá lại xác thực theo chính sách |
| AUTH-02 | Doanh nghiệp có hai cấp duyệt | Chỉ gửi xử lý khi đủ phê duyệt |
| AUTH-03 | Người chỉ có quyền tra cứu | Không tạo được chỉ thị mới |
| LED-01 | Chuyển tiền nội bộ 30 triệu | Nợ tiền gửi nguồn/Có tiền gửi thụ hưởng 30 triệu |
| LED-02 | Chuyển liên ngân hàng đã ghi Nợ | Có khoản phải trả thanh toán, không ghi Nợ lại |
| LED-03 | Giao dịch đã ghi sổ nhưng bị trả về | Ghi bút toán hoàn/đảo có tham chiếu |
| LED-04 | Chỉ giữ tiền chưa ghi sổ | Không ghi bút toán giảm tiền gửi |
| REC-01 | Đối chiếu mã chỉ thị giữa các kênh | Các phiên gửi lại cùng tham chiếu về một chỉ thị |
| REC-02 | Đối chiếu chỉ thị với sổ tiền gửi | Số bút toán ghi Nợ khớp hiệu lực tài chính |
| REC-03 | Đối chiếu khoản giữ | Mỗi chỉ thị có một khoản giữ hiệu lực, không giữ trùng |
| REC-04 | Đối chiếu hạn mức ngày | Tổng đã dùng/đang giữ phản ánh mọi kênh |
| REC-05 | Timeout chưa rõ kết quả | Giữ trạng thái chờ đối soát, không retry bằng mã mới |
| REC-06 | Tiền đã ghi Nợ nhưng chưa có kết quả bên ngoài | Theo dõi mã thanh toán đến khi có kết quả |
| PERF-01 | Truy vấn trạng thái từ kênh khác | Đạt SLA p95/p99 đã thống nhất |
| PERF-02 | Trạng thái thay đổi trên Core | Phổ biến đến các kênh trong SLA đã thống nhất |
| PERF-03 | Nhiều lệnh đồng thời trên một tài khoản | Không sử dụng trùng số dư khả dụng |
| PERF-04 | Retry đồng thời cùng mã từ hai kênh | Chỉ một hiệu lực ghi Nợ |
| PERF-05 | Hai chỉ thị độc lập cùng lúc | Xử lý riêng, kiểm tra lại số dư và hạn mức |
| PERF-06 | Trạng thái chưa rõ khi tải cao | Không hiển thị thất bại giả, không ghi Nợ lần hai |

## 18. Kết luận mẫu hồ sơ

Khách hàng CUS-MP-038 có tài khoản 100-200-300 với số dư kế toán 100 triệu VND, khoản giữ 10 triệu và số dư khả dụng 90 triệu. Khách tạo chỉ thị TRF-MP-20270601-001 chuyển 30 triệu trên Mobile Banking, xác thực thành công nhưng kênh timeout. Khi khách chuyển sang Internet Banking, ngân hàng phải tra cứu cùng mã chỉ thị và hiển thị trạng thái chuẩn từ Core Banking/hệ thống thanh toán.

Nếu chỉ thị đã ghi sổ, tài khoản nguồn chỉ bị ghi Nợ 30 triệu một lần; số dư kế toán còn 70 triệu, số dư khả dụng còn 60 triệu và hạn mức ngày đã dùng 30 triệu. Nếu chỉ có khoản giữ, số dư kế toán vẫn là 100 triệu, số dư khả dụng còn 60 triệu và giao dịch chưa được kết luận đã ghi Nợ.

Nếu khách chủ động tạo hai chỉ thị độc lập, mỗi chỉ thị 20 triệu, có mã riêng và xác nhận riêng, cả hai có thể cùng được thực hiện khi số dư và hạn mức cho phép. Khi đó tổng ghi Nợ là 40 triệu, số dư kế toán còn 60 triệu, số dư khả dụng còn 50 triệu. Không gộp hai chỉ thị hợp lệ chỉ vì cùng tài khoản, số tiền hoặc người thụ hưởng.

Hồ sơ được coi là khớp khi mã chỉ thị, phiên kênh, xác thực, hạn mức, khoản giữ, bút toán, trạng thái thanh toán và số dư giải thích cùng một kết quả. Timeout hoặc thiếu phản hồi không phải bằng chứng thất bại. Giao dịch chưa rõ kết quả phải được đối soát trước khi gửi lại hoặc đóng trạng thái.

## 19. Những điểm cần nhớ

- Kênh giao dịch và chỉ thị nghiệp vụ là hai khái niệm khác nhau.
- Một chỉ thị có thể xuất hiện trên nhiều phiên và nhiều kênh nhưng chỉ có một hiệu lực tài chính.
- Hai chỉ thị độc lập có mã và xác nhận riêng có thể cùng trừ tiền nếu đủ số dư, hạn mức và quyền.
- Không deduplicate chỉ dựa vào số tiền, tài khoản, người thụ hưởng hoặc thời điểm.
- Timeout không đồng nghĩa giao dịch thất bại.
- Đã tiếp nhận, đã giữ tiền, đã ghi sổ và đã hoàn tất là các trạng thái khác nhau.
- Số dư kế toán chỉ giảm khi có bút toán ghi Nợ; khoản giữ làm giảm số dư khả dụng.
- Hạn mức tổng phải được tính xuyên kênh, không reset khi đổi Mobile sang Internet hoặc quầy.
- Nếu đã ghi Nợ và đang chờ thanh toán ngoài, không trích lần hai.
- Giao dịch trả về/đảo phải có bút toán riêng liên kết với giao dịch gốc.
- Đối soát phải nối nhật ký kênh, mã chỉ thị, Core Banking, sổ tiền và hệ thống thanh toán.
