# Thông báo tiếp nhận, ghi nợ, ghi có và hoàn trả

## 1. Mục tiêu nghiệp vụ

Trong các kênh ngân hàng như quầy, ATM, POS, Internet Banking, Mobile Banking, QR, cổng thanh toán và API đối tác, khách hàng cần biết ngân hàng đã nhận chỉ thị, đã chấp nhận xử lý, đã ghi Nợ, đã ghi Có hay đã hoàn trả giao dịch. Các thông báo này có ý nghĩa khác nhau và không được dùng thay thế cho nhau.

Một thông báo “đã tiếp nhận” chỉ xác nhận yêu cầu đã đến kênh/ngân hàng và được ghi nhận để xử lý. Nó không chứng minh tiền đã bị trừ hoặc người nhận đã được ghi Có. Thông báo “đã ghi Nợ” phải gắn với bút toán làm giảm số dư tài khoản nguồn. Thông báo “đã ghi Có” phải phản ánh bút toán tăng số dư tài khoản đích theo trạng thái có hiệu lực. Thông báo “hoàn trả” phải liên kết với giao dịch gốc và cho biết phần tiền được trả lại, đảo bút toán hoặc giải phóng khoản giữ.

Phân tích nghiệp vụ cần làm rõ:

- Khách hàng gửi yêu cầu qua kênh nào, ngân hàng nhận lúc nào và trả mã tham chiếu nào?
- Thông báo đang xác nhận tiếp nhận, kiểm tra hợp lệ, phê duyệt, giữ tiền, ghi Nợ, ghi Có hay quyết toán?
- Số dư sổ cái, số dư khả dụng và khoản đang giữ thay đổi ra sao?
- Giao dịch có một hay nhiều bút toán, bút toán nào làm thay đổi số dư khách hàng?
- Nếu giao dịch bị timeout hoặc thông báo đến chậm, ngân hàng xác định kết quả từ đâu?
- Một yêu cầu bị gửi lại có phải cùng một chỉ thị đã xử lý hay là hai chỉ thị hợp lệ?
- Khi hoàn trả, ngân hàng đảo giao dịch gốc, trả tiền theo lệnh mới hay giải phóng khoản giữ?
- Cuối ngày, kênh, sổ cái, hệ thống thanh toán và thông báo khách hàng được đối chiếu thế nào?

Nội dung tập trung vào nghiệp vụ thông báo và biến động số dư trong các kênh ngân hàng. Trạng thái cuối cùng phụ thuộc loại giao dịch, sản phẩm, thỏa thuận và quy tắc của mạng thanh toán. Một khoản ghi Có có thể là tạm thời hoặc có điều kiện theo quy tắc cụ thể; không mặc định mọi khoản tiền hiển thị đều đã quyết toán không thể đảo.

## 2. Phân biệt các trạng thái mà thông báo có thể xác nhận

| Trạng thái | Ý nghĩa nghiệp vụ | Tác động số dư |
|---|---|---|
| Đã gửi yêu cầu | Kênh đã gửi chỉ thị từ khách hàng | Chưa nhất thiết có tác động |
| Đã tiếp nhận | Ngân hàng/kênh nhận được yêu cầu và tạo mã tham chiếu | Không tự ghi Nợ/Ghi Có |
| Đã kiểm tra hợp lệ | Các trường bắt buộc và điều kiện ban đầu đạt | Chưa nhất thiết có bút toán |
| Chờ xác thực/phê duyệt | Chờ OTP, sinh trắc học, chữ ký hoặc cấp duyệt | Có thể chưa thay đổi sổ cái; có thể có khoản giữ nếu sản phẩm quy định |
| Đã chấp nhận xử lý | Ngân hàng nhận xử lý chỉ thị theo điều kiện | Có thể chuyển sang chờ xử lý; không mặc nhiên là đã ghi sổ |
| Đã giữ tiền/đặt chỗ | Một khoản được dành riêng, giảm số dư khả dụng | Số dư sổ cái có thể chưa đổi; số dư khả dụng giảm |
| Đã ghi Nợ | Bút toán Nợ tài khoản khách hàng đã được ghi nhận | Số dư sổ cái tài khoản nguồn giảm |
| Đã ghi Có | Bút toán Có tài khoản khách hàng đã được ghi nhận | Số dư sổ cái tài khoản đích tăng |
| Đang clearing/settlement | Đang hoàn tất thanh toán giữa các ngân hàng/bên tham gia | Có thể còn khoản phải thu/phải trả; trạng thái phụ thuộc luồng |
| Đã hoàn tất | Các bước nghiệp vụ được yêu cầu đã đạt trạng thái hoàn tất | Theo bút toán và quy tắc sản phẩm |
| Bị từ chối | Yêu cầu không được chấp nhận hoặc không thể thực hiện | Không ghi bút toán tài chính, trừ phí hợp lệ đã phát sinh |
| Đã hủy | Chỉ thị được hủy trước khi hoàn tất theo quy tắc | Giải phóng khoản giữ nếu có; không mặc nhiên hoàn bút toán đã ghi |
| Đã đảo/hoàn trả | Có giao dịch đảo, trả lại hoặc hoàn tiền liên kết với giao dịch gốc | Tăng/giảm số dư theo bút toán hoàn trả thực tế |

Không dùng một trạng thái chung như “thành công” cho mọi bước. Nếu kênh hiển thị “thành công”, nội dung phải nói rõ thành công ở bước nào, ví dụ “đã tiếp nhận yêu cầu”, “đã trừ tiền” hoặc “người nhận đã được ghi Có”.

## 3. Bốn khái niệm thông báo trọng tâm

### 3.1. Thông báo tiếp nhận

Thông báo tiếp nhận xác nhận:

- Yêu cầu đã đến hệ thống/kênh ngân hàng.
- Ngân hàng đã ghi nhận một mã tham chiếu hoặc mã giao dịch.
- Thời điểm tiếp nhận.
- Trạng thái hiện tại và bước tiếp theo nếu có.

Thông báo này không xác nhận:

- Tài khoản nguồn đã bị ghi Nợ.
- Tài khoản đích đã được ghi Có.
- Giao dịch liên ngân hàng đã quyết toán.
- Giao dịch chắc chắn không thể bị từ chối/hoàn trả.

Ví dụ nội dung phù hợp: “Ngân hàng đã tiếp nhận yêu cầu chuyển 5.000.000 VND, mã TX-001. Giao dịch đang được xử lý; vui lòng tra cứu trạng thái trước khi gửi lại.”

### 3.2. Thông báo ghi Nợ

Thông báo ghi Nợ phải phản ánh việc tài khoản nguồn đã bị ghi Nợ theo bút toán có hiệu lực. Nội dung cần nêu số tiền, đồng tiền, tài khoản được che một phần, thời điểm, mã giao dịch và số dư liên quan nếu sản phẩm cho phép.

Phân biệt với thông báo giữ tiền:

- Giữ tiền/authorization làm giảm số dư khả dụng nhưng có thể chưa tạo bút toán ghi Nợ trên sổ cái.
- Ghi Nợ làm giảm số dư sổ cái tài khoản nguồn.
- Khi chuyển từ giữ tiền sang ghi Nợ, hệ thống phải giải phóng khoản giữ tương ứng để không trừ khả dụng hai lần.

### 3.3. Thông báo ghi Có

Thông báo ghi Có xác nhận tài khoản đích đã được tăng số dư theo bút toán. Cần nêu trạng thái tiền:

- Ghi Có đã hạch toán và được phép sử dụng.
- Ghi Có tạm thời/đang chờ xác minh hoặc có điều kiện.
- Ghi Có do ngân hàng nội bộ chuyển tiền.
- Ghi Có từ giao dịch liên ngân hàng sau khi nhận được kết quả thanh toán.

Không thông báo “người nhận đã nhận tiền” nếu ngân hàng chỉ mới gửi lệnh hoặc ngân hàng nhận chưa xác nhận ghi Có.

### 3.4. Thông báo hoàn trả

“Hoàn trả” có thể chỉ các nghiệp vụ khác nhau:

- Đảo giao dịch (reversal): ghi bút toán đối ứng để hủy tác động của giao dịch gốc theo quy tắc.
- Trả lại giao dịch thanh toán (return): ngân hàng nhận/mạng thanh toán trả lại khoản tiền do không thể ghi Có hoặc do lý do hợp lệ.
- Hoàn tiền (refund): người bán/đơn vị chấp nhận thanh toán hoặc bên nhận khởi tạo một giao dịch mới để trả tiền cho khách sau giao dịch mua bán đã hoàn tất.
- Giải phóng khoản giữ: bỏ reservation/authorization hold khi giao dịch không tiếp tục.

Thông báo phải gọi đúng loại nghiệp vụ, không gộp tất cả thành “hoàn tiền” vì ngày hiệu lực, số tiền, phí, bút toán và quyền khiếu nại có thể khác nhau.

## 4. Thông tin tối thiểu trên một thông báo

Tùy kênh và quy định bảo mật, thông báo nên có:

| Trường | Mục đích |
|---|---|
| Mã giao dịch | Tra cứu và liên kết với giao dịch gốc |
| Mã yêu cầu/kênh | Nhận diện chỉ thị và nơi phát sinh |
| Loại thông báo | Tiếp nhận, giữ tiền, ghi Nợ, ghi Có, từ chối, hoàn trả |
| Trạng thái nghiệp vụ | Nêu rõ đã xử lý đến bước nào |
| Số tiền/đồng tiền | Số tiền của sự kiện được thông báo |
| Tài khoản nguồn/đích | Nhận diện tài khoản theo dạng che thông tin |
| Người thụ hưởng/đơn vị chấp nhận | Giúp khách xác định giao dịch |
| Thời điểm | Thời điểm sự kiện xảy ra và thời điểm thông báo |
| Ngày giá trị | Ngày tiền có hiệu lực theo quy tắc |
| Số dư liên quan | Số dư trước/sau hoặc số dư khả dụng nếu được phép |
| Phí | Phí đã thu hoặc dự kiến thu, nêu rõ |
| Mã giao dịch gốc | Bắt buộc khi thông báo đảo/hoàn/trả lại |
| Lý do | Mã/lý do từ chối, trả lại hoặc hoàn |
| Hướng xử lý | Chờ, tra cứu, liên hệ ngân hàng hoặc cung cấp chứng từ |

Thông báo ngắn qua SMS/push có thể rút gọn nội dung nhưng phải dẫn đến nơi tra cứu đầy đủ. Không hiển thị toàn bộ số tài khoản, thông tin xác thực, dữ liệu thẻ hoặc thông tin nhạy cảm không cần thiết.

## 5. Phân biệt số dư sổ cái, số dư khả dụng và tiền đang giữ

### 5.1. Số dư sổ cái

Số dư sổ cái (ledger/book balance) phản ánh các bút toán đã ghi nhận vào tài khoản theo quy tắc kế toán và sản phẩm. Giao dịch chỉ mới được tiếp nhận hoặc đang giữ tiền có thể chưa làm thay đổi số dư này.

### 5.2. Số dư khả dụng

Số dư khả dụng (available balance) là số tiền khách có thể sử dụng tại thời điểm tra cứu, sau khi tính các khoản giữ, phong tỏa, giao dịch chờ được tính vào khả dụng, hạn mức thấu chi và các quy tắc của tài khoản.

Một biểu thức minh họa:

~~~text
Số dư khả dụng
= Số dư sổ cái
  - Khoản giữ/phong tỏa
  + Khoản ghi Có chờ được phép sử dụng (nếu sản phẩm cho phép)
  + Hạn mức thấu chi còn khả dụng (nếu có)
  - Các khoản chờ khác được quy tắc sản phẩm tính vào
~~~

Không phải ngân hàng nào cũng tính giống nhau. Thông báo phải dùng số dư được định nghĩa cho sản phẩm và nêu thời điểm của số dư.

### 5.3. Khoản giữ tiền

Khoản giữ thường xuất hiện ở thẻ, đặt chỗ, giao dịch ATM hoặc một số giao dịch cần dành sẵn tiền. Khoản giữ làm giảm khả năng sử dụng tiền nhưng chưa nhất thiết là khoản đã ghi Nợ.

Khi giao dịch được ghi sổ:

- Ghi Nợ tài khoản theo số tiền cuối cùng.
- Giải phóng khoản giữ tương ứng.
- Nếu số tiền ghi Nợ khác số tiền giữ, điều chỉnh phần chênh lệch.
- Không vừa giữ toàn bộ khoản cũ vừa ghi Nợ thêm toàn bộ khoản mới trong số dư khả dụng.

### 5.4. Ví dụ số dư

Giả định tài khoản có:

| Thành phần | Số tiền |
|---|---:|
| Số dư sổ cái | 20.000.000 VND |
| Khoản giữ cho giao dịch thẻ | 3.000.000 VND |
| Hạn mức thấu chi còn khả dụng | 0 VND |
| Số dư khả dụng | 17.000.000 VND |

Nếu giao dịch thẻ 3.000.000 VND được ghi Nợ và khoản giữ được giải phóng:

| Thành phần | Trước ghi Nợ | Sau ghi Nợ và giải phóng giữ |
|---|---:|---:|
| Số dư sổ cái | 20.000.000 | 17.000.000 |
| Khoản giữ | 3.000.000 | 0 |
| Số dư khả dụng | 17.000.000 | 17.000.000 |

Số dư khả dụng không giảm thêm lần nữa tại thời điểm chuyển khoản giữ thành bút toán ghi Nợ. Nếu số tiền cuối cùng là 2.800.000 VND, ngân hàng ghi Nợ 2.800.000 và giải phóng toàn bộ 3.000.000 VND đã giữ; số dư khả dụng tăng 200.000 VND so với thời điểm giữ.

## 6. Vòng đời thông báo theo giao dịch

Một giao dịch có thể trải qua các sự kiện:

1. Khách tạo chỉ thị trên kênh.
2. Kênh gửi yêu cầu và nhận mã tiếp nhận.
3. Ngân hàng kiểm tra tài khoản, hạn mức, quyền giao dịch và thông tin người thụ hưởng.
4. Khách hoàn tất xác thực/phê duyệt nếu cần.
5. Ngân hàng chấp nhận xử lý hoặc từ chối.
6. Có thể giữ tiền hoặc ghi Nợ theo loại giao dịch.
7. Gửi lệnh thanh toán/clearing nếu là giao dịch liên ngân hàng.
8. Nhận kết quả ghi Có, từ chối hoặc trả lại.
9. Ghi nhận bút toán tương ứng và cập nhật số dư.
10. Gửi thông báo kết quả cuối cùng.
11. Nếu phát sinh đảo/hoàn trả, liên kết sự kiện mới với giao dịch gốc và thông báo thay đổi.

Không phải giao dịch nào cũng đi qua tất cả bước. Chuyển khoản nội bộ có thể ghi Nợ và ghi Có trong cùng một nhóm hạch toán; giao dịch thẻ có bước authorization và clearing; tiền gửi tại quầy có thể ghi Có sau khi kiểm đếm tiền mặt.

## 7. Thông báo theo từng kênh giao dịch

### 7.1. Quầy giao dịch

Khi khách nộp tiền mặt:

- Biên nhận tiếp nhận xác nhận quầy đã nhận tiền để kiểm đếm/xử lý.
- Biên nhận ghi Có xác nhận tài khoản đã tăng số dư.
- Nếu tiền cần xác minh, biên nhận phải thể hiện trạng thái chờ và không hứa đã ghi Có.

Khi khách rút tiền:

- Xác nhận yêu cầu và kiểm tra giấy tờ/chữ ký.
- Ghi Nợ tài khoản theo thời điểm hạch toán.
- Xác nhận tiền mặt đã giao cho khách.
- Nếu tài khoản đã ghi Nợ nhưng quầy chưa giao đủ tiền, lập sự kiện tra soát và xử lý phần chênh lệch.

Biên nhận quầy cần có số giao dịch, ngày giờ, tài khoản, số tiền, loại giao dịch, phí và trạng thái.

### 7.2. ATM

Với rút tiền ATM, cần phân biệt:

- Yêu cầu rút tiền được ATM tiếp nhận.
- Ngân hàng phát hành thẻ phê duyệt và có thể giữ tiền.
- ATM xác nhận đã nhả tiền, nhả một phần hoặc không nhả.
- Tài khoản bị ghi Nợ.
- Giao dịch được đối chiếu với nhật ký ATM và lượng tiền thực tế trong cassette.

Nếu tài khoản đã bị ghi Nợ nhưng ATM không nhả tiền, khách cần mã tham chiếu và thông báo đang tra soát. Ngân hàng xác minh nhật ký switch/ATM, trạng thái dispenser, tiền bị giữ trong máy và đối soát cassette trước khi quyết định đảo/hoàn.

Nếu ATM nhả thiếu tiền, số tiền hoàn/đảo phải là phần chênh lệch được xác minh, không mặc định hoàn toàn bộ giao dịch.

### 7.3. POS và thanh toán thẻ

Một giao dịch thẻ thường có:

- Authorization: kiểm tra thẻ, hạn mức và khả năng thanh toán; có thể tạo khoản giữ.
- Clearing/presentment: đơn vị chấp nhận gửi số tiền giao dịch cuối cùng.
- Posting: ngân hàng ghi Nợ tài khoản/thẻ theo số tiền được quyết toán.
- Reversal: hủy authorization hoặc đảo theo quy tắc khi giao dịch không tiếp tục.
- Refund: đơn vị chấp nhận khởi tạo khoản hoàn sau giao dịch mua bán đã hoàn tất.

Số tiền giữ có thể khác số tiền quyết toán do tiền boa, tỷ giá, điều chỉnh hoặc quy tắc ngành hàng. Thông báo cần phân biệt số tiền giữ ban đầu và số tiền ghi Nợ cuối cùng.

### 7.4. Internet Banking và Mobile Banking

Thông báo trên kênh số nên phân biệt:

- Đã tiếp nhận yêu cầu.
- Đang chờ OTP/sinh trắc học/phê duyệt.
- Đã chấp nhận xử lý.
- Đã ghi Nợ tài khoản nguồn.
- Đã ghi Có tài khoản đích hoặc đang chờ ngân hàng nhận.
- Bị từ chối/đã trả lại.

Không hiển thị “chuyển tiền thành công” khi chỉ có mã tiếp nhận. Nếu chưa có kết quả cuối, cung cấp mã tra cứu và hướng dẫn kiểm tra trạng thái trước khi gửi lại.

### 7.5. QR và cổng thanh toán

Với thanh toán QR/cổng thanh toán:

- Mã đơn hàng của đơn vị bán phải liên kết với mã giao dịch ngân hàng.
- Thông báo ngân hàng ghi Nợ phải khớp số tiền được xác nhận.
- Thông báo cho đơn vị bán chỉ xác nhận đã thanh toán khi trạng thái ngân hàng/đơn vị thanh toán đạt điều kiện đã thỏa thuận.
- Nếu khách đã bị ghi Nợ nhưng đơn vị bán chưa nhận callback, hai bên phải tra cứu cùng mã tham chiếu.
- Không tạo đơn hàng mới chỉ vì callback bị gửi lại hoặc bị chậm.

### 7.6. API đối tác và thu hộ/chi hộ

Đối với đối tác:

- Phân biệt nhận yêu cầu, chấp nhận xử lý, kết quả ghi sổ và callback.
- Mỗi yêu cầu cần có mã tham chiếu của đối tác và mã ngân hàng.
- Callback gửi lại phải trả cùng kết quả, không tạo thêm giao dịch tài chính.
- Báo cáo đối soát phải thể hiện số lượng, tổng tiền, phí, hoàn trả và giao dịch đang chờ.

### 7.7. Trích nợ tự động và lệnh định kỳ

Thông báo cần nêu rõ:

- Lệnh đã được lập theo ủy quyền hay đã thực sự thực hiện.
- Ngày dự kiến trích và ngày trích thực tế.
- Số tiền yêu cầu, số tiền thực trích và phí.
- Nếu thiếu số dư, lệnh bị từ chối, chờ thử lại hay chỉ thu một phần theo thỏa thuận.
- Nếu lệnh được gửi lại, đó là retry cùng kỳ hay kỳ thu độc lập tiếp theo.

## 8. Khi nào được gửi thông báo ghi Nợ?

Thông báo ghi Nợ chỉ được phát ra khi hệ thống có căn cứ rằng bút toán Nợ đã được ghi nhận theo quy tắc tài khoản. Tùy sản phẩm, có thể có thông báo riêng cho authorization/hold.

Trước khi gửi, cần xác định:

- Tài khoản nguồn đúng và đang hoạt động.
- Số tiền và đồng tiền.
- Phí đã thu hay chưa.
- Bút toán Nợ có trạng thái đã ghi sổ hay chỉ đang chờ.
- Ngày hạch toán và ngày giá trị.
- Số dư sau giao dịch được lấy từ cùng trạng thái đã cập nhật.
- Giao dịch có bị từ chối/đảo ngay sau đó không.

Nếu bút toán đã ghi Nợ nhưng thông báo không gửi được, không được ghi Nợ lại để “gửi lại thông báo”. Gửi lại thông báo là thao tác truyền thông; ghi Nợ là sự kiện tài chính riêng.

## 9. Khi nào được gửi thông báo ghi Có?

Thông báo ghi Có cần phân biệt:

- Tiền đã được ghi Có tài khoản người nhận.
- Tiền đã nhận nhưng đang chờ xác minh/được giữ.
- Tiền mới chỉ được thông báo từ ngân hàng gửi nhưng chưa vào sổ ngân hàng nhận.
- Khoản ghi Có tạm thời có thể bị đảo theo quy tắc.

Với chuyển khoản nội bộ, ngân hàng có thể ghi Nợ tài khoản nguồn và ghi Có tài khoản đích trong cùng một quy trình. Với chuyển khoản liên ngân hàng, ngân hàng gửi và ngân hàng nhận có thể có các thời điểm ghi sổ khác nhau. Không thông báo người thụ hưởng đã nhận tiền chỉ dựa trên việc ngân hàng gửi đã phát lệnh.

Nếu tài khoản nhận bị đóng, phong tỏa, sai thông tin hoặc không thể ghi Có, khoản tiền có thể được đưa vào tài khoản chờ/treo hoặc trả lại theo quy tắc. Thông báo cho người gửi phải phản ánh đúng trạng thái đó.

## 10. Phân biệt từ chối, hủy, đảo, trả lại và hoàn tiền

| Thuật ngữ | Thời điểm thường gặp | Ý nghĩa | Tác động tài chính |
|---|---|---|---|
| Từ chối (Reject) | Trước khi ghi sổ hoặc trước khi thanh toán hoàn tất | Yêu cầu không được chấp nhận | Không có bút toán chính; giải phóng giữ nếu đã tạo |
| Hủy (Cancel) | Chỉ thị được hủy theo điều kiện | Ngừng xử lý yêu cầu | Nếu chưa ghi sổ, bỏ yêu cầu và giải phóng giữ; nếu đã ghi sổ cần quy trình khác |
| Đảo (Reversal) | Sau khi có authorization hoặc bút toán cần đảo | Hủy tác động của sự kiện gốc | Ghi bút toán đối ứng/liên kết với giao dịch gốc |
| Trả lại (Return) | Sau khi lệnh chuyển đã vào mạng thanh toán | Ngân hàng nhận/mạng trả lại khoản tiền | Tiền quay về theo luồng trả lại, có thể kèm phí |
| Hoàn tiền (Refund) | Sau khi giao dịch mua bán/thanh toán đã hoàn tất | Bên bán/đơn vị chấp nhận trả tiền bằng giao dịch mới | Ghi Có khoản hoàn riêng, không xóa giao dịch mua gốc |
| Giải phóng giữ | Authorization không còn hiệu lực hoặc được điều chỉnh | Bỏ khoản tiền đã dành riêng | Tăng số dư khả dụng; không phải bút toán hoàn tiền nếu chưa ghi Nợ |

Một giao dịch bị từ chối trước ghi Nợ không cần “hoàn tiền” vì chưa có tiền bị trừ. Một giao dịch đã ghi Nợ rồi mới được hoàn phải có sự kiện đảo/return/refund phù hợp và liên kết với giao dịch gốc.

## 11. Quy trình xử lý hoàn trả

1. Nhận sự kiện trả lại/đảo/hoàn từ kênh, ngân hàng nhận, mạng thẻ hoặc đơn vị chấp nhận.
2. Xác định mã giao dịch gốc, mã sự kiện hoàn và bên khởi tạo.
3. Kiểm tra giao dịch gốc đã ghi Nợ, ghi Có, đang giữ hay đang clearing.
4. Xác định lý do, số tiền và đồng tiền được hoàn.
5. Xác định hoàn toàn bộ hay một phần.
6. Kiểm tra phí, tỷ giá và phần tiền đã quyết toán.
7. Lập bút toán đảo/hoàn hoặc giải phóng khoản giữ đúng loại nghiệp vụ.
8. Cập nhật số dư sổ cái, số dư khả dụng và nghĩa vụ liên quan.
9. Cập nhật trạng thái giao dịch gốc và trạng thái sự kiện hoàn.
10. Gửi thông báo cho các bên liên quan.
11. Đối chiếu với clearing, ngân hàng đối tác, switch hoặc đơn vị chấp nhận.
12. Đưa trường hợp không khớp vào hàng đợi tra soát.

Không xóa giao dịch gốc hoặc sửa trực tiếp số tiền đã ghi sổ. Hoàn trả phải có sự kiện/bút toán riêng để lưu được lịch sử và kiểm toán.

## 12. Ví dụ: chuyển khoản nội bộ và thông báo

### 12.1. Dữ kiện giả định

Khách A chuyển 5.000.000 VND cho khách B cùng ngân hàng. Không có phí. Hai tài khoản hoạt động bình thường, giao dịch được phê duyệt và ghi sổ thành công.

Trước giao dịch:

| Tài khoản | Số dư sổ cái |
|---|---:|
| A | 12.000.000 VND |
| B | 3.000.000 VND |

### 12.2. Bút toán

~~~text
Nợ  Tiền gửi khách hàng A       5.000.000
Có  Tiền gửi khách hàng B       5.000.000
~~~

Sau giao dịch:

| Tài khoản | Trước | Biến động | Sau |
|---|---:|---:|---:|
| A | 12.000.000 | -5.000.000 | 7.000.000 |
| B | 3.000.000 | +5.000.000 | 8.000.000 |

### 12.3. Thông báo phù hợp

- A nhận thông báo ghi Nợ 5.000.000 VND, mã TX-001, trạng thái đã ghi sổ.
- B nhận thông báo ghi Có 5.000.000 VND, mã TX-001, trạng thái đã ghi sổ.
- Cả hai thông báo có thời điểm, nội dung giao dịch và số dư theo quyền hiển thị.

Nếu hệ thống chỉ mới tiếp nhận yêu cầu, thông báo cho A phải nói “đã tiếp nhận/đang xử lý”, không nói đã ghi Nợ; B chưa nhận thông báo ghi Có.

## 13. Ví dụ: chuyển khoản liên ngân hàng chưa rõ kết quả

### 13.1. Dữ kiện

Khách A chuyển 10.000.000 VND từ ngân hàng X sang tài khoản B tại ngân hàng Y. Ngân hàng X đã ghi Nợ A và gửi lệnh qua hệ thống thanh toán, nhưng chưa nhận được kết quả cuối từ ngân hàng Y. Kênh Mobile Banking bị timeout trước khi hiển thị kết quả.

### 13.2. Trạng thái đúng

- Yêu cầu đã được tiếp nhận.
- Tài khoản A đã bị ghi Nợ nếu bút toán đã được ghi sổ.
- Lệnh đang chờ kết quả thanh toán/ghi Có.
- Chưa được xác nhận B đã được ghi Có.
- Thông báo cho A phải nói rõ tiền đã bị trừ nhưng người nhận đang chờ xác nhận, kèm mã tra cứu.

### 13.3. Xử lý tiếp

- Tra cứu mã TX-002 trên hệ thống ngân hàng X.
- Kiểm tra bút toán Nợ và trạng thái clearing.
- Tra cứu phản hồi của hệ thống thanh toán/ngân hàng Y.
- Không tạo lệnh mới với mã khác chỉ vì màn hình timeout.
- Nếu Y xác nhận ghi Có, cập nhật hoàn tất và thông báo.
- Nếu Y trả lại, ghi nhận return/hoàn tiền, cập nhật số dư A và thông báo lý do.

### 13.4. Bút toán minh họa

Khi ghi Nợ khách A và chuyển sang khoản phải trả/clearing:

~~~text
Nợ  Tiền gửi khách hàng A
Có  Phải trả thanh toán liên ngân hàng
~~~

Khi thanh toán liên ngân hàng được quyết toán, ngân hàng X ghi giảm tài sản thanh toán/nostro và giảm khoản phải trả clearing theo sơ đồ kế toán. Nếu giao dịch bị trả lại, ghi nhận tiền nhận lại và hoàn vào tài khoản A bằng bút toán có tham chiếu TX-002.

## 14. Ví dụ: giao dịch ATM đã ghi Nợ nhưng không nhả tiền

### 14.1. Dữ kiện

Khách rút 2.000.000 VND tại ATM. Tài khoản bị ghi Nợ, nhưng máy ATM không nhả tiền do lỗi dispenser. Khách nhận thông báo ghi Nợ và gửi tra soát.

### 14.2. Hồ sơ cần đối chiếu

- Mã giao dịch ATM và mã switch.
- Thời điểm yêu cầu/phê duyệt/ghi Nợ.
- Trạng thái phản hồi của ATM.
- Nhật ký dispenser và cassette.
- Số tiền thực tế đã nhả.
- Tiền bị giữ lại trong máy hoặc giao dịch bị đảo tự động.
- Sao kê tài khoản và bút toán.

### 14.3. Xử lý

Nếu xác minh ATM không nhả tiền và giao dịch không được đảo tự động, ngân hàng lập bút toán hoàn/đảo 2.000.000 VND theo quy trình. Nếu ATM nhả 1.500.000 VND, chỉ xử lý chênh lệch 500.000 VND sau khi đối chiếu.

Thông báo hoàn phải dẫn chiếu giao dịch ATM gốc và nêu số tiền thực tế được hoàn. Không ghi nhận hoàn chỉ dựa trên lời khai nếu chưa qua quy trình xác minh, nhưng phải cung cấp mã tiếp nhận tra soát và thời hạn xử lý.

## 15. Ví dụ: thẻ POS có giữ tiền và hoàn tiền

### 15.1. Dữ kiện

Khách thanh toán 1.000.000 VND tại POS. Ngân hàng phát hành thẻ cấp authorization và giữ 1.000.000 VND. Đơn vị chấp nhận sau đó gửi clearing 950.000 VND. Giao dịch được ghi Nợ 950.000 VND và khoản giữ 1.000.000 VND được giải phóng.

### 15.2. Biến động số dư

Giả định số dư sổ cái trước authorization là 8.000.000 VND:

| Thời điểm | Số dư sổ cái | Khoản giữ | Số dư khả dụng |
|---|---:|---:|---:|
| Trước giao dịch | 8.000.000 | 0 | 8.000.000 |
| Sau authorization | 8.000.000 | 1.000.000 | 7.000.000 |
| Sau clearing/posting | 7.050.000 | 0 | 7.050.000 |

### 15.3. Hoàn tiền sau mua hàng

Nếu cửa hàng hoàn 200.000 VND sau đó, đây là giao dịch refund mới:

~~~text
Nợ  Khoản phải thu/clearing từ đơn vị chấp nhận    200.000
Có  Tiền gửi/thẻ của khách hàng                    200.000
~~~

Số dư khách tăng 200.000 VND khi khoản refund được ghi Có. Giao dịch mua ban đầu vẫn được giữ trong lịch sử; refund liên kết đến giao dịch gốc và không xóa khoản ghi Nợ 950.000 VND.

## 16. Phân biệt retry với hai giao dịch hợp lệ cùng trừ tiền

### 16.1. Một yêu cầu bị gửi lại

Khách A tạo lệnh chuyển 2.000.000 VND, mã yêu cầu CH-100. Ngân hàng đã ghi Nợ và hoàn tất chuyển tiền, nhưng thông báo phản hồi bị timeout. Kênh gửi lại cùng mã CH-100.

Đây là retry cùng một chỉ thị:

- Tra cứu CH-100 và trả lại trạng thái giao dịch gốc.
- Không ghi Nợ A lần hai.
- Không gửi lệnh thanh toán lần hai.
- Không tạo thêm phí cho cùng sự kiện nếu biểu phí không quy định.
- Không gửi thêm thông báo ghi Nợ như một giao dịch mới.

### 16.2. Hai giao dịch hợp lệ cùng số tiền

Khách A chủ động tạo hai lệnh:

- CH-101: chuyển 2.000.000 VND cho B, xác thực và xác nhận riêng.
- CH-102: chuyển 2.000.000 VND cho B, xác thực và xác nhận riêng.

Đây là hai chỉ thị độc lập nếu có hai lần xác nhận hợp lệ và hai giao dịch được ngân hàng chấp nhận. Tài khoản A được ghi Nợ tổng cộng 4.000.000 VND; B được ghi Có hai khoản, hoặc một khoản tổng hợp nhưng phải truy vết được hai tham chiếu.

### 16.3. Không dùng số tiền và thời điểm làm căn cứ duy nhất

Hai giao dịch có thể:

- Cùng số tiền.
- Cùng tài khoản nguồn.
- Cùng người thụ hưởng.
- Được tạo cách nhau vài giây.

Điều đó không tự chứng minh là giao dịch trùng. Cần đối chiếu mã yêu cầu, mã giao dịch gốc, lần xác thực, chỉ thị khách hàng, mã kênh, tham chiếu thanh toán và bằng chứng dòng tiền.

Ngược lại, hai mã khác nhau cũng chưa chắc là hai giao dịch độc lập nếu kênh đã tạo mã mới cho cùng một ý định do timeout. Khi đó cần tra soát bằng dữ liệu gốc và dòng tiền, không chỉ nhìn mã.

### 16.4. Bảng phân biệt

| Tiêu chí | Retry cùng yêu cầu | Hai giao dịch độc lập |
|---|---|---|
| Ý định của khách | Một chỉ thị | Hai chỉ thị riêng |
| Mã tham chiếu | Cùng mã gốc hoặc nhận diện cùng chỉ thị | Mỗi lệnh có mã riêng |
| Xác thực | Một lần xác nhận gốc | Hai lần xác nhận hợp lệ |
| Dòng tiền | Một hiệu ứng tài chính | Hai hiệu ứng tài chính |
| Bút toán Nợ | Một lần | Hai lần |
| Thông báo | Trả lại trạng thái giao dịch gốc | Mỗi giao dịch có thông báo riêng |
| Xử lý | Không ghi Nợ/ghi Có lần hai | Ghi nhận cả hai nếu hợp lệ |

## 17. Xử lý giao dịch chưa rõ kết quả

### 17.1. Timeout không đồng nghĩa thất bại

Timeout chỉ cho biết kênh chưa nhận được phản hồi trong thời gian chờ. Giao dịch có thể đã:

- Chưa đến ngân hàng.
- Đã tiếp nhận nhưng chưa xử lý.
- Đã xác thực và đang chờ.
- Đã ghi Nợ nhưng thông báo chưa về.
- Đã gửi clearing nhưng chưa nhận kết quả.
- Đã ghi Có tại ngân hàng nhận nhưng callback bị mất.
- Đã bị từ chối hoặc trả lại nhưng thông báo đến chậm.

Không kết luận trạng thái tài chính từ trạng thái kết nối của ứng dụng.

### 17.2. Trình tự tra cứu

1. Tra cứu mã yêu cầu gốc và mã giao dịch ngân hàng.
2. Kiểm tra trạng thái tiếp nhận.
3. Kiểm tra kết quả xác thực/phê duyệt.
4. Kiểm tra khoản giữ và bút toán Nợ.
5. Kiểm tra lệnh clearing/đối tác.
6. Kiểm tra bút toán Có tại ngân hàng nhận nếu có thể truy vấn.
7. Kiểm tra sự kiện return/reversal/refund.
8. Xác định số dư sổ cái và khả dụng hiện tại.
9. Trả thông báo kết quả mới nhất và thời điểm cập nhật.

### 17.3. Khách chủ động gửi lại

Nếu khách quay lại màn hình và bấm gửi lại:

- Cùng mã yêu cầu: trả trạng thái giao dịch gốc.
- Mã mới nhưng có liên kết cùng ý định do kênh retry: tra cứu và ngăn hiệu ứng tài chính trùng.
- Mã mới và khách xác nhận rõ một chỉ thị độc lập: xử lý như giao dịch mới nếu tài khoản, hạn mức và điều kiện đáp ứng.
- Không rõ: hiển thị cảnh báo trạng thái lệnh trước và hướng dẫn tra cứu; không khẳng định giao dịch đầu đã thất bại.

### 17.4. Giao dịch bị từ chối sau khi đã giữ tiền

Nếu giao dịch bị từ chối sau authorization:

- Không ghi Nợ sổ cái nếu chưa có posting.
- Giải phóng khoản giữ theo quy tắc.
- Gửi thông báo từ chối và thời điểm giải phóng dự kiến/thực tế.
- Nếu khoản giữ chưa giải phóng, đưa vào theo dõi và tra soát.

### 17.5. Giao dịch đã ghi Nợ nhưng không hoàn tất

Nếu tiền đã bị ghi Nợ nhưng giao dịch không đến người nhận:

- Không tạo một giao dịch hoàn giả để thay thế tra soát.
- Tra cứu clearing và phản hồi ngân hàng nhận.
- Xác định có return hay cần bút toán điều chỉnh.
- Chỉ hoàn khi có căn cứ và số tiền được xác định.
- Liên kết bút toán hoàn với giao dịch gốc.

## 18. Thông báo khi có phí, ngoại tệ hoặc ghi Có tạm thời

### 18.1. Phí giao dịch

Thông báo phải tách số tiền chuyển và phí:

~~~text
Số tiền chuyển: 5.000.000 VND
Phí:              5.500 VND
Tổng ghi Nợ:  5.005.500 VND
~~~

Nếu phí được thu riêng hoặc thu sau, thông báo phải thể hiện đúng thời điểm và bút toán. Không ghi tổng tiền chuyển thành 5.005.500 VND nếu người thụ hưởng chỉ nhận 5.000.000 VND.

### 18.2. Ngoại tệ

Khi chuyển đổi ngoại tệ, thông báo cần tách:

- Số tiền và đồng tiền khách yêu cầu.
- Tỷ giá áp dụng và thời điểm xác định nếu được phép hiển thị.
- Số tiền ghi Nợ tài khoản nguồn.
- Số tiền người nhận dự kiến/đã nhận.
- Phí ngân hàng và phí trung gian nếu biết.
- Trạng thái tỷ giá/settlement nếu còn điều chỉnh.

Không thông báo số tiền người nhận đã nhận chính xác nếu ngân hàng đại lý còn có thể khấu trừ phí hoặc tỷ giá chưa chốt.

### 18.3. Ghi Có tạm thời

Một số khoản có thể được ghi Có tạm thời theo sản phẩm/quy tắc, ví dụ séc hoặc khoản chuyển có điều kiện. Thông báo phải nêu rõ:

- Tiền đã được ghi Có tạm thời.
- Có thể bị đảo/thu hồi nếu không thu được tiền hoặc có lý do hợp lệ.
- Khi nào trạng thái dự kiến được xác nhận cuối.
- Khách có được sử dụng tiền ngay hay bị hạn chế.

Không dùng từ “đã nhận tiền cuối cùng” nếu khoản ghi Có vẫn có thể bị thu hồi theo quy tắc.

## 19. Bút toán và tác động số dư theo loại giao dịch

Tài khoản cụ thể phụ thuộc sơ đồ kế toán và luồng thanh toán. Các bút toán dưới đây minh họa bản chất nghiệp vụ.

### 19.1. Chuyển khoản nội bộ

~~~text
Nợ  Tiền gửi khách hàng nguồn
Có  Tiền gửi khách hàng nhận
~~~

Tài khoản nguồn giảm, tài khoản nhận tăng. Nếu phí thu riêng:

~~~text
Nợ  Tiền gửi khách hàng nguồn
Có  Thu nhập phí dịch vụ
~~~

### 19.2. Chuyển khoản liên ngân hàng

Khi ghi Nợ khách hàng và hình thành khoản phải trả thanh toán:

~~~text
Nợ  Tiền gửi khách hàng nguồn
Có  Phải trả thanh toán liên ngân hàng
~~~

Khi quyết toán, ghi giảm khoản phải trả và tài sản thanh toán/nostro theo luồng tiền thực tế. Khi nhận return, ghi nhận tiền quay lại và khoản hoàn cho khách hàng bằng bút toán có tham chiếu giao dịch gốc.

### 19.3. Nhận chuyển khoản

Khi ngân hàng nhận tiền và ghi Có khách:

~~~text
Nợ  Tiền thanh toán/clearing nhận tiền
Có  Tiền gửi khách hàng nhận
~~~

Nếu chưa xác định được người nhận hoặc tài khoản đích, ghi nhận vào tài khoản chờ phù hợp; không ghi Có nhầm tài khoản.

### 19.4. Nộp tiền mặt tại quầy

~~~text
Nợ  Tiền mặt tại quỹ
Có  Tiền gửi khách hàng
~~~

Chỉ ghi Có khách theo số tiền đã kiểm đếm và được chấp nhận. Nếu tiền mặt thiếu/không hợp lệ, lập biên bản và xử lý phần chênh lệch theo quy trình.

### 19.5. Rút tiền mặt tại quầy/ATM

~~~text
Nợ  Tiền gửi khách hàng
Có  Tiền mặt tại quỹ/tiền mặt ATM
~~~

Nếu đã ghi Nợ nhưng tiền không được giao/nhả, xử lý đảo/hoàn theo kết quả xác minh. Không xóa bút toán gốc.

### 19.6. Giao dịch thẻ

Authorization/hold thường được theo dõi ở lớp giữ tiền/hạn mức, không nhất thiết tạo bút toán sổ cái. Khi clearing/posting:

~~~text
Nợ  Tiền gửi/thẻ của khách hàng
Có  Phải trả đơn vị thanh toán/clearing thẻ
~~~

Refund là bút toán mới ghi Có khách hàng khi tiền hoàn được xác nhận; liên kết với giao dịch mua ban đầu.

### 19.7. Bút toán đảo

Nếu cần đảo toàn bộ giao dịch gốc, bút toán đảo phải đối ứng với bút toán gốc:

~~~text
Nợ  Tài khoản đối ứng đã Có ở giao dịch gốc
Có  Tài khoản đã Nợ ở giao dịch gốc
~~~

Nếu đảo một phần, số tiền đảo bằng phần được xác minh. Bút toán đảo có mã riêng và tham chiếu giao dịch gốc.

## 20. Phí và số tiền hoàn trả

Khi hoàn trả, không mặc định khách nhận lại đúng tổng số tiền đã bị trừ. Cần phân loại:

- Số tiền gốc giao dịch.
- Phí ngân hàng nguồn.
- Phí ngân hàng trung gian.
- Phí ngân hàng nhận.
- Chênh lệch tỷ giá.
- Phần tiền được trả lại.
- Phần phí không hoàn theo điều khoản (nếu hợp lệ).

Ví dụ khách bị ghi Nợ 5.005.500 VND gồm 5.000.000 VND chuyển và 5.500 VND phí. Nếu ngân hàng nhận trả lại 5.000.000 VND và phí không hoàn theo biểu phí/thỏa thuận, thông báo phải nói rõ 5.000.000 VND được hoàn, 5.500 VND phí được xử lý theo điều khoản. Không thông báo “hoàn toàn bộ 5.005.500 VND”.

Nếu phí phải hoàn theo quy tắc hoặc giao dịch thất bại do lỗi ngân hàng, thực hiện bút toán hoàn phí riêng. Phải có căn cứ và tham chiếu.

## 21. Trạng thái và nội dung thông báo theo sự kiện

| Sự kiện | Thông báo cho khách gửi | Thông báo cho khách nhận |
|---|---|---|
| Tiếp nhận yêu cầu | Đã tiếp nhận, mã tham chiếu, đang xử lý | Chưa gửi thông báo ghi Có |
| Chờ xác thực | Yêu cầu cần OTP/sinh trắc học/phê duyệt | Chưa có |
| Giữ tiền | Đã giữ số tiền, số dư khả dụng thay đổi | Chưa có |
| Ghi Nợ | Tài khoản nguồn đã bị ghi Nợ | Chưa có nếu ngân hàng nhận chưa ghi Có |
| Gửi clearing | Đang chuyển qua hệ thống thanh toán | Có thể đang chờ |
| Ghi Có đích | Tiền đã ghi Có tài khoản nhận | Thông báo ghi Có |
| Từ chối trước ghi Nợ | Yêu cầu bị từ chối, không ghi Nợ | Không có |
| Từ chối sau giữ tiền | Từ chối và giải phóng khoản giữ | Không có |
| Return sau ghi Nợ | Giao dịch bị trả lại, số tiền hoàn và ngày dự kiến/thực tế | Nếu đã từng ghi Có, thông báo đảo/thu hồi theo quy tắc |
| Refund | Khoản hoàn đã được nhận/ghi Có | Người nhận ban đầu có thể được thông báo theo kênh |
| Đảo | Giao dịch gốc đã được đảo một phần/toàn bộ | Thông báo liên kết với mã gốc |

Nội dung thông báo phải phản ánh sự kiện đã xảy ra. Không gửi thông báo ghi Có cho người nhận chỉ vì ngân hàng gửi đã ghi Nợ người chuyển.

## 22. Bằng chứng và lịch sử tra soát

Hồ sơ giao dịch cần giữ:

- Mã yêu cầu từ kênh.
- Mã giao dịch ngân hàng.
- Mã tham chiếu mạng thanh toán/đối tác.
- Thời điểm tiếp nhận, xác thực, ghi sổ, gửi clearing và nhận kết quả.
- Tài khoản nguồn/đích dạng bảo mật.
- Số tiền, đồng tiền, phí và tỷ giá.
- Số dư trước/sau hoặc ảnh chụp trạng thái số dư theo thời điểm.
- Bút toán Nợ/Có.
- Sự kiện giữ tiền/giải phóng.
- Thông báo đã gửi và kết quả giao nhận.
- Sự kiện retry, từ chối, return, reversal hoặc refund.
- Người xử lý, phê duyệt và lý do điều chỉnh.

Khi khách khiếu nại “đã bị trừ tiền nhưng người nhận chưa nhận”, ngân hàng phải tra được từ thông báo đến bút toán và clearing. Không yêu cầu khách cung cấp lại dữ liệu mà ngân hàng đã có trong hồ sơ giao dịch nếu có thể tra cứu bằng mã tham chiếu.

## 23. Các ngoại lệ thường gặp

| Tình huống | Rủi ro | Hướng xử lý |
|---|---|---|
| Có thông báo tiếp nhận nhưng không có ghi Nợ | Khách hiểu tiền đã chuyển | Hiển thị đang xử lý/chưa ghi Nợ |
| Có ghi Nợ nhưng chưa có ghi Có đích | Khách nghĩ tiền mất | Tra cứu clearing, thông báo trạng thái chờ |
| Ghi Có tạm thời | Khách dùng tiền trước khi quyết toán | Nêu rõ tính tạm thời và khả năng đảo |
| Push/SMS đến chậm | Khách gửi lại lệnh | Tra cứu mã gốc, không dựa vào thông báo chậm |
| Thông báo bị gửi hai lần | Khách hiểu có hai giao dịch | Dùng cùng mã giao dịch và phân biệt bản gửi lại |
| Hai giao dịch hợp lệ cùng số tiền | Gộp nhầm giao dịch | Kiểm tra hai chỉ thị, xác thực và dòng tiền |
| Timeout sau ghi Nợ | Giao dịch chưa rõ kết quả | Tra cứu bút toán và clearing |
| ATM không nhả tiền | Khách bị ghi Nợ nhưng không nhận tiền | Đối chiếu nhật ký ATM/cassette, hoàn phần thiếu |
| POS giữ tiền nhưng không clearing | Số dư khả dụng bị giảm lâu | Tra cứu authorization, giải phóng giữ khi hết hiệu lực |
| POS clearing khác số giữ | Ghi Nợ sai hoặc giữ dư | Ghi Nợ số cuối, giải phóng chênh lệch |
| Chuyển khoản bị return | Tiền quay lại nhưng thông báo thiếu | Liên kết return với giao dịch gốc |
| Refund một phần | Hoàn nhầm toàn bộ giao dịch | Ghi đúng số tiền refund và số dư còn lại |
| Phí không được hoàn | Khách hiểu hoàn thiếu | Tách phí và giải thích căn cứ |
| Sai tài khoản nhận | Ghi Có nhầm người | Tra soát, xử lý thu hồi theo quy trình |
| Giao dịch nhận vào tài khoản đóng/phong tỏa | Tiền treo | Ghi nhận chờ/return theo quy tắc |
| Bút toán đã ghi nhưng thông báo thất bại | Ghi Nợ lặp khi thử lại | Gửi lại thông báo, không lặp bút toán |
| Return đến sau ngày khóa sổ | Sổ ngày cũ và ngày mới lệch | Ghi bút toán ở ngày hiệu lực và đối chiếu giao dịch gốc |
| Hai kênh cùng trừ tài khoản | Trừ quá số dư hoặc vượt hạn mức | Đối chiếu số dư mới nhất và từng chỉ thị |
| Tài khoản có phong tỏa | Số dư khả dụng tính sai | Áp dụng thứ tự phong tỏa/giữ theo sản phẩm |
| Giao dịch ngoại tệ có phí trung gian | Số tiền nhận thấp hơn dự kiến | Hiển thị số tiền gửi, phí và số tiền nhận nếu có xác nhận |

## 24. Retry và giao dịch độc lập qua nhiều kênh

### 24.1. Retry cùng chỉ thị qua cùng kênh

Khách gửi yêu cầu chuyển tiền trên Mobile Banking. Ứng dụng không nhận phản hồi và gửi lại cùng mã yêu cầu. Ngân hàng phải trả trạng thái đã lưu của yêu cầu gốc, không tạo thêm bút toán.

### 24.2. Retry cùng chỉ thị qua kênh khác

Khách gửi lệnh tại Mobile Banking, sau đó gọi tổng đài/quầy vì không thấy kết quả. Nếu nhân viên tạo một lệnh mới cho cùng chỉ thị khi lệnh đầu đã được ghi Nợ hoặc đang chờ clearing, có thể phát sinh chuyển tiền trùng. Cần tra cứu mã tham chiếu và xác nhận ý định trước khi tạo lệnh mới.

### 24.3. Hai chỉ thị riêng qua cùng hoặc khác kênh

Khách chủ động tạo một lệnh trên Mobile Banking và một lệnh tại quầy, mỗi lệnh có chỉ thị, xác thực và mã riêng. Nếu cả hai đều hợp lệ, ngân hàng thực hiện cả hai và ghi Nợ hai lần. Không gộp vì cùng tài khoản, người nhận và số tiền.

### 24.4. Dữ liệu nhận diện

Để phân biệt, cần đối chiếu:

- Mã chỉ thị/mã idempotency của yêu cầu gốc.
- Mã giao dịch ngân hàng và tham chiếu mạng thanh toán.
- Kênh, thiết bị/điểm giao dịch và thời điểm.
- Nội dung xác nhận của khách.
- Người thụ hưởng và tài khoản đích.
- Số tiền, đồng tiền và phí.
- Kết quả xác thực/phê duyệt.
- Bút toán và dòng tiền thực tế.

Số tiền và thời điểm giống nhau là dấu hiệu tra soát, không đủ để kết luận trùng.

## 25. Tải cao, độ trễ và tính đúng của số dư

Trong giờ cao điểm, ngày trả lương, ngày thanh toán hóa đơn hoặc cuối tháng, ngân hàng có thể xử lý lượng lớn giao dịch và thông báo. Mục tiêu không chỉ là gửi thông báo nhanh mà còn phải bảo đảm nội dung thông báo khớp với trạng thái tài chính thực tế.

### 25.1. Chỉ số độ trễ

Theo dõi riêng:

- Thời gian từ khi khách xác nhận đến khi ngân hàng tiếp nhận.
- Thời gian xác thực và phê duyệt.
- Thời gian ghi Nợ tài khoản nguồn.
- Thời gian gửi clearing và nhận phản hồi.
- Thời gian ghi Có tài khoản đích.
- Thời gian gửi thông báo qua push/SMS/email/API.
- Thời gian giải phóng khoản giữ hoặc ghi nhận hoàn trả.
- Thời gian tra cứu giao dịch chưa rõ kết quả.

Theo dõi p50, p95, p99 và tỷ lệ timeout theo kênh, loại giao dịch, ngân hàng đối tác và khung giờ. SLA cụ thể do ngân hàng xác định; ví dụ mục tiêu nội bộ minh họa p95 thông báo ghi Nợ sau khi bút toán được ghi sổ dưới 5 giây và p95 tra cứu trạng thái giao dịch nội bộ dưới 2 giây. Đây không phải chuẩn chung cho mọi ngân hàng.

### 25.2. Thông báo chậm không được làm thay đổi giao dịch

Nếu bút toán đã ghi Nợ nhưng dịch vụ SMS/push lỗi:

- Giao dịch tài chính vẫn giữ trạng thái đã ghi Nợ.
- Hệ thống thông báo được phép gửi lại cùng nội dung/mã.
- Không ghi Nợ lại để thử gửi thông báo.
- Khi khách tra cứu, trả trạng thái mới nhất từ hồ sơ giao dịch.

### 25.3. Số dư phải được cập nhật đúng

Khi nhiều giao dịch đồng thời tác động một tài khoản:

- Mỗi giao dịch phải kiểm tra số dư khả dụng/hạn mức theo trạng thái đã được xác nhận.
- Không để hai giao dịch cùng dùng một số dư cũ rồi cùng được ghi Nợ vượt điều kiện.
- Khoản giữ và khoản ghi Nợ phải được chuyển đổi đúng, không trừ khả dụng hai lần.
- Giao dịch ghi Có chỉ tăng số dư khi đạt điều kiện ghi nhận.
- Bút toán đảo/hoàn phải liên kết giao dịch gốc và không tạo số dư tăng hai lần.

### 25.4. Ví dụ hai lệnh đồng thời

Tài khoản A có số dư khả dụng 15.000.000 VND. Hai lệnh độc lập, mỗi lệnh 10.000.000 VND, được gửi gần như đồng thời:

- Nếu quy tắc tài khoản không cho phép thấu chi và cả hai cùng kiểm tra số dư cũ, không được chấp nhận cả hai rồi tạo số dư âm.
- Một lệnh có thể được chấp nhận và ghi Nợ 10 triệu; lệnh còn lại bị từ chối do không đủ số dư.
- Nếu sản phẩm có hạn mức thấu chi, chỉ chấp nhận trong giới hạn được duyệt và phải phản ánh phần sử dụng hạn mức.

Nếu hai lệnh thực sự được khách xác nhận độc lập, chúng không phải retry; nhưng vẫn phải áp dụng kiểm tra số dư và hạn mức cho từng giao dịch.

### 25.5. Giao dịch chưa rõ kết quả

Không tự động gửi lại với mã mới khi giao dịch gốc đang chờ. Duy trì hàng đợi tra cứu có:

- Mã giao dịch gốc.
- Tài khoản nguồn/đích.
- Số tiền và đồng tiền.
- Thời điểm gửi/tiếp nhận.
- Trạng thái bút toán Nợ/Có.
- Trạng thái clearing.
- Ngân hàng/đối tác liên quan.
- Thời điểm truy vấn gần nhất.
- Người phụ trách và thời hạn xử lý.

### 25.6. Nhất quán giữa thông báo và sổ cái

Thông báo phải được tạo từ sự kiện tài chính đã xác nhận hoặc ghi rõ là thông báo tiếp nhận/chờ xử lý. Nếu sổ cái đã cập nhật nhưng thông báo chưa gửi, khi gửi lại phải dùng đúng mã và số tiền của sự kiện gốc. Nếu có bút toán đảo sau đó, gửi thông báo mới liên kết giao dịch gốc; không sửa nội dung thông báo cũ như thể giao dịch chưa từng xảy ra.

## 26. Đối soát cuối ngày

Đối soát cần nối được bốn lớp: yêu cầu từ kênh, sự kiện tài chính, dòng tiền thanh toán và thông báo gửi khách.

### 26.1. Đối soát yêu cầu kênh

- Mã yêu cầu và mã giao dịch.
- Kênh phát sinh.
- Thời điểm khách gửi và ngân hàng tiếp nhận.
- Kết quả xác thực/phê duyệt.
- Trạng thái hiển thị trên kênh.
- Các lần retry và callback gửi lại.

### 26.2. Đối soát sổ cái và số dư

- Bút toán Nợ/Có theo mã giao dịch.
- Số dư sổ cái trước/sau.
- Số dư khả dụng trước/sau.
- Khoản giữ/phong tỏa và thời điểm giải phóng.
- Phí, thuế, tỷ giá và chênh lệch.
- Bút toán đảo/hoàn và tham chiếu giao dịch gốc.

### 26.3. Đối soát clearing/đối tác

- Mã tham chiếu thanh toán.
- Số tiền gửi/nhận.
- Trạng thái clearing/settlement.
- Phản hồi ngân hàng nhận/đối tác.
- Giao dịch return và lý do.
- Giao dịch đang chờ hoặc không khớp.

### 26.4. Đối soát thông báo

- Sự kiện nào đã tạo thông báo.
- Nội dung và mã giao dịch trên thông báo.
- Kênh gửi: SMS, push, email, ứng dụng, API.
- Thời điểm gửi và trạng thái giao nhận.
- Số dư hiển thị và thời điểm số dư.
- Thông báo gửi lại có cùng mã sự kiện không.
- Thông báo hoàn/đảo có liên kết giao dịch gốc không.

### 26.5. Các ngoại lệ cần theo dõi

- Có thông báo ghi Nợ nhưng không có bút toán Nợ.
- Có bút toán Nợ nhưng chưa có thông báo/tra cứu được.
- Có thông báo ghi Có nhưng không có bút toán Có.
- Bút toán Có đã ghi nhưng thông báo nói đang chờ.
- Có khoản giữ quá hạn chưa giải phóng.
- Giao dịch return đã nhận nhưng chưa hoàn cho khách.
- Giao dịch hoàn đã ghi Có nhưng không có tham chiếu giao dịch gốc.
- Một mã yêu cầu tạo hai bút toán tài chính.
- Hai giao dịch độc lập bị gộp thành một.
- Hai lệnh đồng thời làm số dư vượt hạn mức.
- Số tiền hoàn không khớp số tiền được xác nhận.
- Số dư hiển thị trên thông báo không khớp thời điểm sự kiện.
- Giao dịch đã ghi sổ nhưng kênh vẫn hiển thị pending.

Mỗi ngoại lệ cần có mã giao dịch, tài khoản, số tiền, đồng tiền, kênh, thời điểm, nguyên nhân, người phụ trách và thời hạn. Không điều chỉnh số dư bằng tay chỉ để làm khớp báo cáo; phải có bút toán và căn cứ xử lý.

## 27. Mẫu bảng theo dõi thông báo và biến động số dư

| Trường | Nội dung |
|---|---|
| Transaction ID | Mã giao dịch ngân hàng |
| Channel Request ID | Mã yêu cầu từ kênh |
| Channel | Quầy, ATM, POS, Mobile, Internet, QR, API |
| Event Type | Tiếp nhận, giữ tiền, ghi Nợ, ghi Có, return, reversal, refund |
| Event Status | Trạng thái nghiệp vụ |
| Source Account | Tài khoản nguồn đã che |
| Destination Account | Tài khoản đích đã che |
| Amount/Currency | Số tiền và đồng tiền |
| Fee/FX | Phí và tỷ giá |
| Value Date | Ngày giá trị |
| Posting Date/Time | Ngày giờ hạch toán |
| Ledger Balance Before/After | Số dư sổ cái trước/sau |
| Available Balance Before/After | Số dư khả dụng trước/sau |
| Hold Amount | Số tiền giữ |
| Original Transaction ID | Mã giao dịch gốc nếu đảo/hoàn |
| Clearing Reference | Tham chiếu thanh toán |
| Notice ID/Channel | Mã thông báo và kênh gửi |
| Notice Delivery Status | Trạng thái gửi/nhận thông báo |
| Return Reason | Lý do trả lại/hoàn |
| Reconciliation Status | Trạng thái đối soát |
| Operator/Approval | Người xử lý và phê duyệt |

Một giao dịch có thể có nhiều sự kiện và nhiều thông báo. Bảng cần giữ quan hệ giữa giao dịch gốc, bút toán và thông báo thay vì ghi đè trạng thái cũ.

## 28. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra nội dung thông báo và tác động tài chính của các kênh. Trạng thái cuối cùng phải theo quy tắc sản phẩm, hợp đồng và mạng thanh toán.

### 28.1. Tiếp nhận và trạng thái

1. **Tiếp nhận:** Thông báo tiếp nhận có mã tham chiếu và thời điểm, không khẳng định đã ghi Nợ/Ghi Có.
2. **Kiểm tra hợp lệ:** Phân biệt kiểm tra đầu vào với chấp nhận xử lý.
3. **Xác thực:** Thể hiện rõ đang chờ OTP/sinh trắc học/phê duyệt nếu có.
4. **Giữ tiền:** Thông báo khoản giữ riêng với ghi Nợ.
5. **Ghi Nợ:** Chỉ gửi sau khi có bút toán Nợ có hiệu lực.
6. **Ghi Có:** Chỉ xác nhận ghi Có khi tài khoản đích đã được hạch toán theo quy tắc.
7. **Clearing:** Không thông báo người nhận đã nhận tiền khi chỉ mới gửi lệnh.
8. **Từ chối/hủy:** Nêu rõ trạng thái, lý do và cách xử lý khoản giữ.

### 28.2. Số dư và bút toán

9. **Số dư sổ cái:** Biến động khớp bút toán.
10. **Số dư khả dụng:** Tính đúng khoản giữ, phong tỏa và hạn mức.
11. **Chuyển giữ sang ghi Nợ:** Không trừ khả dụng hai lần.
12. **Ghi Có tạm thời:** Nêu rõ điều kiện và khả năng đảo nếu có.
13. **Phí:** Tách số tiền giao dịch, phí và tổng ghi Nợ.
14. **Ngoại tệ:** Tách đồng tiền nguồn, tỷ giá, số tiền nhận và phí trung gian.
15. **Đảo:** Bút toán đối ứng liên kết giao dịch gốc.
16. **Refund:** Ghi nhận là giao dịch hoàn mới, không xóa giao dịch mua gốc.

### 28.3. Hoàn trả và từng kênh

17. **Return:** Ghi nhận lý do, số tiền và tham chiếu lệnh gốc.
18. **ATM:** Đối chiếu nhật ký ATM, tiền nhả và bút toán trước khi hoàn.
19. **POS:** Phân biệt authorization, clearing, posting, reversal và refund.
20. **Quầy:** Biên nhận tiếp nhận khác biên nhận ghi Có/giao tiền.
21. **Kênh số:** Trạng thái hiển thị khớp trạng thái nghiệp vụ mới nhất.
22. **QR/API:** Callback gửi lại không tạo hiệu ứng tài chính mới.
23. **Trích nợ tự động:** Phân biệt lệnh dự kiến, lệnh thực hiện và kỳ thu độc lập.
24. **Thông báo hoàn:** Nêu đúng phần gốc, phí và số tiền thực hoàn.

### 28.4. Retry và giao dịch chưa rõ

25. **Retry cùng mã:** Trả trạng thái gốc, không ghi Nợ/Ghi Có lần hai.
26. **Retry khác mã cùng ý định:** Tra cứu liên kết trước khi tạo hiệu ứng mới.
27. **Hai lệnh hợp lệ:** Hai chỉ thị được xác thực riêng được xử lý riêng nếu đủ số dư/hạn mức.
28. **Không nhận diện bằng số tiền:** Cùng số tiền/thời điểm không tự kết luận trùng.
29. **Timeout:** Không coi timeout là thành công/thất bại; tra cứu mã gốc.
30. **Giao dịch đang chờ:** Không gửi lệnh mới trước khi xác định trạng thái nếu có nguy cơ trùng.
31. **Return sau ghi Nợ:** Khôi phục số dư bằng bút toán có tham chiếu.
32. **Khoản giữ:** Giải phóng đúng số tiền và không tạo bút toán hoàn giả.

### 28.5. Tải cao, thông báo và đối soát

33. **Đồng thời:** Nhiều lệnh không sử dụng cùng một số dư cũ để vượt điều kiện.
34. **Độ trễ:** Có p50, p95, p99 cho tiếp nhận, ghi sổ, clearing, thông báo và hoàn trả.
35. **Thông báo chậm:** Gửi lại thông báo không tạo giao dịch tài chính.
36. **Số dư trong thông báo:** Có thời điểm tham chiếu và khớp sự kiện.
37. **Nhất quán:** Kênh, core ledger, clearing và kế toán dùng cùng mã giao dịch.
38. **Đối soát:** Tiền nhận/gửi, bút toán, khoản giữ và return khớp.
39. **Ngoại lệ:** Giao dịch chưa rõ, thiếu thông báo, thông báo sai và return treo có hàng đợi xử lý.
40. **Dấu vết:** Lưu yêu cầu, sự kiện, bút toán, thông báo, retry, người xử lý và phê duyệt.

## 29. Nguyên tắc vận hành xuyên suốt

Thông báo tiếp nhận chỉ xác nhận ngân hàng đã nhận yêu cầu. Thông báo giữ tiền phản ánh số dư khả dụng bị giảm nhưng chưa nhất thiết có ghi Nợ. Thông báo ghi Nợ và ghi Có phải dựa trên bút toán đã được ghi nhận theo quy tắc. Trạng thái clearing hoặc chờ phản hồi phải được diễn đạt rõ; không nói người nhận đã có tiền khi ngân hàng nhận chưa xác nhận ghi Có.

Đảo, trả lại, refund và giải phóng khoản giữ là các nghiệp vụ khác nhau. Mỗi sự kiện hoàn phải liên kết giao dịch gốc, đúng số tiền, đúng ngày giá trị và có bút toán riêng. Lịch sử giao dịch gốc không bị xóa. Retry cùng một chỉ thị chỉ trả trạng thái gốc và không tạo thêm hiệu ứng tài chính; hai lệnh hợp lệ có xác thực riêng vẫn là hai giao dịch dù cùng số tiền và cùng người nhận.

Khi tải cao, độ trễ thông báo không được làm thay đổi kết quả tài chính. Số dư sổ cái, số dư khả dụng, khoản giữ và hạn mức phải được cập nhật nhất quán cho từng giao dịch đồng thời. Đối soát cuối ngày phải nối được yêu cầu từ kênh, bút toán Nợ/Có, clearing, hoàn trả và thông báo gửi khách; mọi giao dịch chưa rõ kết quả phải có mã tra cứu, người phụ trách và thời hạn xử lý.
