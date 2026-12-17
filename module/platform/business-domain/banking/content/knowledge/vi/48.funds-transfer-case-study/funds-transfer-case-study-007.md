# Giải quyết tình huống người gửi bị trừ tiền nhưng người nhận chưa có

Khi người gửi thấy tài khoản đã bị ghi Nợ nhưng người nhận chưa thấy tiền, ngân hàng phải xác định giao dịch đang dừng ở chặng nào và tiền hiện được ghi nhận ở đâu. Dòng ghi Nợ trên tài khoản người gửi chứng minh ngân hàng đã hạch toán khoản tiền đó; nó chưa tự chứng minh ngân hàng nhận đã ghi Có cho người thụ hưởng. Tương tự, người nhận chưa nhìn thấy số dư tăng không đủ để kết luận lệnh chuyển tiền đã thất bại.

Tình huống này thường xuất hiện khi phản hồi bị timeout, thông điệp đang chờ xử lý, ngân hàng nhận đã tiếp nhận nhưng chưa ghi Có, thông tin người thụ hưởng không hợp lệ, hoặc giao dịch đã bị trả lại nhưng thông tin trả về chưa được ghép với lệnh gốc. Cần theo dõi một chuỗi tham chiếu từ chỉ thị khách hàng qua kênh, core banking, hệ thống thanh toán, clearing, ngân hàng nhận và sao kê.

Nguyên tắc xử lý là **không yêu cầu khách hàng tạo lệnh mới, không ghi Nợ lần hai và không hoàn tiền khi chưa xác định kết quả của lệnh gốc**. Khi chưa có bằng chứng cuối cùng, giữ trạng thái unknown/đang tra soát, kiểm tra khoản hold và bút toán, đồng thời phối hợp các bên theo mã tham chiếu gốc. Nếu giao dịch đã được ghi Có, hướng xử lý là xác nhận kết quả và cung cấp mã tra cứu. Nếu bị từ chối/trả lại và tiền đã quay về, hoàn trả theo đúng số tiền, phí và chính sách.

## 1. Mục tiêu xử lý và các trạng thái cần phân biệt

Không dùng một trạng thái chung như “đã gửi” hoặc “thành công” cho mọi chặng.

| Trạng thái | Ý nghĩa | Điều chưa thể kết luận |
|---|---|---|
| Received/Accepted by channel | Kênh đã tiếp nhận yêu cầu của khách hàng | Core chưa chắc đã ghi Nợ |
| Validated/Approved | Chỉ thị qua kiểm tra nghiệp vụ và phê duyệt | Chưa chứng minh đã gửi ra mạng thanh toán |
| Debited/Posted at sender | Tài khoản người gửi đã bị ghi Nợ | Chưa chứng minh người nhận đã được ghi Có |
| Sent to rail | Ngân hàng gửi đã phát thông điệp ra hệ thống thanh toán | Chưa chứng minh rail/ngân hàng nhận đã tiếp nhận |
| Accepted by rail/receiving bank | Mạng hoặc ngân hàng nhận xác nhận đã tiếp nhận/xử lý theo trạng thái của thông điệp | Không mặc định tiền đã vào số dư người thụ hưởng |
| Credited to beneficiary | Core ngân hàng nhận đã ghi Có đúng tài khoản người thụ hưởng | Cần kiểm tra sao kê và thông báo nếu khách hàng chưa nhìn thấy |
| Settled between participants | Nghĩa vụ thanh toán giữa các thành viên đã được quyết toán theo cơ chế rail | Không phải lúc nào cũng đồng nghĩa thời điểm ghi Có tài khoản khách hàng |
| Rejected | Giao dịch bị từ chối, chưa được thực hiện theo kết quả xác nhận | Cần kiểm tra có khoản tiền/hold nào cần giải phóng hay không |
| Returned | Khoản tiền đã được trả lại theo quy trình và tham chiếu giao dịch gốc | Phải xác nhận tiền đã thực sự về ngân hàng gửi trước khi hoàn cho khách |
| Unknown/Pending investigation | Chưa có bằng chứng đủ tin cậy về kết quả cuối | Không được tự coi là thành công hoặc thất bại |

Một số rail có thể gộp hoặc đặt tên trạng thái khác nhau. Khi phân tích phải dùng ý nghĩa trong đặc tả của rail và hợp đồng dịch vụ; không suy luận chỉ từ nhãn trạng thái.

## 2. Hồ sơ tình huống

### Các bên tham gia

- **Ngân hàng A:** ngân hàng giữ tài khoản người gửi và khởi tạo lệnh.
- **Chị Lan:** khách hàng chuyển tiền.
- **Ngân hàng B:** ngân hàng nhận lệnh thanh toán.
- **Anh Minh:** người thụ hưởng được chỉ định trong lệnh.
- **Đơn vị chuyển mạch/clearing:** hệ thống trung gian tiếp nhận, chuyển tiếp, đối soát hoặc quyết toán theo rail.

Đây là tình huống minh họa. Tên người, số tài khoản, mã tham chiếu và thời điểm không đại diện cho khách hàng hay ngân hàng có thật.

### Dữ kiện lệnh chuyển tiền

| Thuộc tính | Dữ kiện |
|---|---|
| Người gửi | Chị Lê Thu Lan |
| Tài khoản nguồn | Ngân hàng A, tài khoản kết thúc 4821 |
| Số dư trước giao dịch | 80.000.000 đồng |
| Người thụ hưởng | Anh Nguyễn Gia Minh |
| Ngân hàng nhận | Ngân hàng B |
| Tài khoản thụ hưởng được nhập | Tài khoản kết thúc 7890 |
| Số tiền chuyển | 35.000.000 đồng |
| Phí chuyển tiền | 7.000 đồng |
| Tổng tiền ghi Nợ người gửi | 35.007.000 đồng |
| Mã chỉ thị gốc | TRF-A-20261215-0081 |
| Idempotency key | IDEM-LAN-0081 |
| EndToEndId | E2E-20261215-0081 |
| Core transaction ID | CORE-A-781204 |
| Journal ID | JRN-A-551902 |
| Message ID lần gửi đầu | MSG-A-99001 |
| Message ID lần retry | MSG-A-99002 |
| Clearing reference | CLR-20261215-77108 |
| Receiving bank reference | RCV-B-440918 |

Ngân hàng B xác minh tài khoản thụ hưởng kết thúc 7890 đã đóng. Ngân hàng B không ghi Có tài khoản này và phát sinh yêu cầu trả lại có tham chiếu đến clearing reference và EndToEndId của giao dịch gốc.

### Diễn biến theo thời gian

Bảng dưới đây là dòng thời gian được tái dựng sau khi vụ việc kết thúc, gồm cả sự kiện mà Ngân hàng A chỉ nhận được qua tra soát sau đó. Tại thời điểm chị Lan gọi lúc 09:20, nhân viên Ngân hàng A chưa nhận được thông điệp từ chối lúc 09:11 của Ngân hàng B; dữ liệu sẵn có mới dừng ở trạng thái tiếp nhận và chưa có kết quả cuối.

| Thời điểm | Sự kiện | Bằng chứng/trạng thái |
|---|---|---|
| 09:00:00 | Chị Lan xác nhận lệnh chuyển 35 triệu | Có một chỉ thị gốc TRF-A-20261215-0081 |
| 09:00:01 | Core Ngân hàng A kiểm tra và ghi Nợ 35.007.000 đồng | Có CORE-A-781204, JRN-A-551902 |
| 09:00:02 | Ngân hàng A gửi thông điệp ra rail | MSG-A-99001, gắn E2E-20261215-0081 |
| 09:00:08 | Kênh không nhận được phản hồi đúng hạn | Timeout; kết quả bên ngoài chưa rõ |
| 09:00:12 | Kênh gửi lại cùng yêu cầu | MSG-A-99002, cùng mã chỉ thị và idempotency key |
| 09:00:14 | Rail trả trạng thái tiếp nhận | Có CLR-20261215-77108; chưa phải xác nhận ghi Có người thụ hưởng |
| 09:01:30 | Ngân hàng B tiếp nhận lệnh | Có RCV-B-440918, trạng thái đang kiểm tra |
| 09:11:00 | Ngân hàng B xác minh tài khoản thụ hưởng đã đóng | Từ chối ghi Có và khởi tạo return, tham chiếu lệnh gốc |
| 10:04:00 | Clearing xác nhận khoản trả lại đã quyết toán về Ngân hàng A | Có thông tin return gắn CLR-20261215-77108 |
| 10:06:00 | Ngân hàng A nhận được dữ liệu trả lại và ghép với lệnh gốc | Đủ bằng chứng nhận lại 35 triệu đồng |
| 10:07:00 | Ngân hàng A hoàn tiền gốc và phí theo chính sách giả định của case | Hai bút toán hoàn được liên kết với journal gốc |

### Số dư người gửi

| Chỉ tiêu | Trước chuyển | Sau ghi Nợ ban đầu | Sau hoàn trả |
|---|---:|---:|---:|
| Số dư kế toán | 80.000.000 | 44.993.000 | 80.000.000 |
| Tiền gốc chuyển đi | 0 | 35.000.000 | 0 (đã hoàn) |
| Phí | 0 | 7.000 | 0 (đã hoàn theo giả định) |

Giả định chính sách sản phẩm trong case quy định phí được hoàn khi giao dịch bị ngân hàng nhận từ chối và khoản tiền gốc đã quay về. Đây là dữ kiện của tình huống; khi áp dụng thực tế phải kiểm tra biểu phí và điều kiện hoàn phí của ngân hàng.

## 3. Bài tập cần giải quyết

Đóng vai chuyên viên vận hành thanh toán tại Ngân hàng A. Chị Lan gọi đến lúc 09:20 và phản ánh:

> Tài khoản của tôi đã bị trừ 35.007.000 đồng. Người nhận nói chưa có tiền. Ứng dụng của tôi chỉ hiển thị “Đang xử lý”. Tôi có nên chuyển lại không?

Hãy xử lý các yêu cầu sau:

1. Xác định những gì đã biết và những gì chưa thể kết luận tại 09:20.
2. Kiểm tra chuỗi mã tham chiếu từ chỉ thị khách hàng đến ngân hàng nhận.
3. Đối chiếu số dư, hold, bút toán ghi Nợ và trạng thái thanh toán.
4. Phân biệt hai Message ID là retry của cùng lệnh hay hai lệnh độc lập.
5. Xác định ai cần tra soát và cần yêu cầu bằng chứng gì từ clearing/ngân hàng B.
6. Nêu hành động được phép và hành động phải chờ khi kết quả vẫn unknown.
7. Khi ngân hàng B từ chối và clearing trả tiền về, xác định số tiền hoàn, phí và bút toán.
8. Viết nội dung cập nhật cho khách hàng ở hai thời điểm: khi chưa rõ kết quả và khi đã xác nhận return.

Không dùng việc người nhận chưa nhìn thấy tiền làm căn cứ duy nhất để gửi lại lệnh hoặc hoàn tiền.

## 4. Phân tích tại thời điểm 09:20

### Điều đã xác nhận

- Chị Lan đã xác nhận một chỉ thị chuyển tiền.
- Ngân hàng A đã ghi Nợ tài khoản 35.007.000 đồng.
- Core transaction và journal gốc tồn tại.
- Ngân hàng A đã gửi thông điệp đầu tiên.
- Kênh đã gửi lại yêu cầu nhưng dùng cùng mã chỉ thị và idempotency key.
- Dữ liệu tra cứu ban đầu cho thấy rail đã tiếp nhận và có clearing reference.
- Ngân hàng A có mã tiếp nhận tại ngân hàng nhận nhưng chưa nhận được kết quả xử lý cuối.
- Người thụ hưởng chưa xác nhận nhận tiền.

### Điều chưa xác nhận

- Ngân hàng B đã ghi Có tài khoản người thụ hưởng hay chưa.
- Ngân hàng B đã từ chối hay vẫn đang xử lý; Ngân hàng A chưa nhận được thông điệp kết quả cuối.
- Clearing đã quyết toán nghĩa vụ hay mới tiếp nhận.
- Có return/reversal được khởi tạo hay không.
- Tiền đã quay về Ngân hàng A hay vẫn đang ở tài khoản thanh toán/clearing trung gian.

### Quyết định tại 09:20

Giữ trạng thái UNKNOWN/PENDING INVESTIGATION. Không yêu cầu chị Lan tạo lệnh mới. Không ghi Nợ lần hai, không hoàn tiền và không giải phóng khoản tiền liên quan chỉ vì timeout. Mở tra soát theo chỉ thị gốc, lấy trạng thái clearing và yêu cầu Ngân hàng B xác minh tài khoản thụ hưởng.

Nếu số tiền đã được ghi Nợ và không còn hold riêng, số dư kế toán của chị Lan là 44.993.000 đồng. Không trừ thêm 35 triệu vì retry. Phí 7.000 đồng được theo dõi theo chính sách sản phẩm trong khi giao dịch đang được tra soát.

## 5. Cách tra soát theo từng hệ thống

### Kênh ngân hàng A

Kiểm tra:

- Hai request có cùng mã chỉ thị gốc TRF-A-20261215-0081 không.
- Idempotency key có giống nhau và đúng namespace không.
- Payload của hai request có giống nhau về tài khoản nguồn, tài khoản đích, số tiền, đồng tiền, phí và nội dung không.
- Ứng dụng đang hiển thị trạng thái của giao dịch gốc hay tạo hai giao dịch.
- Kênh đã nhận kết quả cuối từ core chưa.

Kết quả mong đợi: hai lần gửi liên kết cùng một chỉ thị; kênh hiển thị một giao dịch, một lần ghi Nợ.

### Core banking và sổ cái ngân hàng A

Kiểm tra:

- CORE-A-781204 có trạng thái ghi Nợ thành công không.
- JRN-A-551902 có cân Nợ/Có không.
- Có một hay nhiều journal ghi Nợ cho cùng chỉ thị.
- Có hold riêng nào còn tồn tại ngoài khoản đã ghi Nợ không.
- Có giao dịch đảo/điều chỉnh nào đã phát sinh chưa.
- Số dư trước/sau có khớp sao kê và nhật ký tài khoản không.

Kết quả mong đợi tại 09:20: một journal gốc, tổng ghi Nợ 35.007.000 đồng, chưa có bút toán hoàn. Nếu xuất hiện hai journal ghi Nợ cùng chỉ thị, phải mở sự cố ghi sổ trùng và chặn tác động tiếp theo.

### Gateway/hệ thống thanh toán ngân hàng A

Kiểm tra:

- MSG-A-99001 và MSG-A-99002 có cùng chỉ thị gốc không.
- Retry được đánh dấu là retransmission hay một request mới.
- EndToEndId có được giữ nguyên theo quy tắc rail không.
- Có clearing reference và trạng thái tương ứng không.
- Có mã từ chối, mã tra soát, return reference hoặc phản hồi cuối chưa được cập nhật vào core không.
- Thời điểm gửi, nhận, timeout và lần truy vấn trạng thái.

Không dùng việc Message ID khác nhau để kết luận có hai khoản thanh toán. Mỗi Message ID nhận diện một thông điệp; chỉ thị gốc và mã tham chiếu nghiệp vụ mới cho biết chúng thuộc cùng giao dịch hay không.

### Clearing/switch

Yêu cầu xác nhận:

- Clearing reference có đúng với lệnh gốc không.
- Trạng thái là received, accepted, settled, rejected hay returned theo định nghĩa của rail.
- Ngân hàng nhận nào đã nhận lệnh và thời điểm nào.
- Có return instruction không; nếu có, mã return và original reference là gì.
- Khoản tiền đã được quyết toán về ngân hàng gửi chưa, số tiền và ngày giá trị là bao nhiêu.

Một thông điệp accepted không được diễn giải thành “đã ghi Có người nhận”. Phải xác định accepted ở bước nào của quy trình.

### Ngân hàng B

Yêu cầu Ngân hàng B tra cứu bằng clearing reference, EndToEndId và receiving bank reference. Cần nhận được:

- Trạng thái tiếp nhận và trạng thái cuối.
- Tài khoản đích có hợp lệ và đang hoạt động không.
- Có phát sinh bút toán ghi Có cho người thụ hưởng không.
- Nếu không ghi Có, lý do từ chối và thời điểm.
- Có return không, mã return và tham chiếu giao dịch gốc.
- Số tiền return, đồng tiền, ngày giá trị và trạng thái quyết toán.

Không yêu cầu ngân hàng nhận tiết lộ thông tin khách hàng ngoài phạm vi tra soát được phép. Chỉ trao đổi dữ liệu cần thiết qua kênh nghiệp vụ bảo mật.

## 6. Bản đồ tham chiếu và cách ghép

| Lớp | Mã | Quan hệ |
|---|---|---|
| Chỉ thị khách hàng | TRF-A-20261215-0081 | Một yêu cầu gốc |
| Idempotency | IDEM-LAN-0081 | Nhận diện retry của cùng yêu cầu |
| End-to-end | E2E-20261215-0081 | Tham chiếu thanh toán xuyên chặng nếu rail bảo toàn |
| Core ngân hàng A | CORE-A-781204 | Một giao dịch ghi nhận tại ngân hàng gửi |
| Journal ngân hàng A | JRN-A-551902 | Bút toán gốc của giao dịch |
| Message lần 1 | MSG-A-99001 | Thông điệp đầu tiên |
| Message lần 2 | MSG-A-99002 | Thông điệp retry, cùng chỉ thị gốc |
| Clearing | CLR-20261215-77108 | Mã giao dịch trong rail |
| Ngân hàng B | RCV-B-440918 | Mã tiếp nhận tại ngân hàng nhận |
| Return | RET-B-20261215-0088 | Mã trả lại, tham chiếu clearing và chỉ thị gốc |

Mã return có thể khác mã giao dịch gốc. Bảng mapping phải lưu quan hệ original instruction → clearing reference → receiving bank reference → return reference; không ghi đè mã gốc bằng mã return.

### Cardinality

Trong case này:

- Một chỉ thị gốc có hai thông điệp gửi.
- Một chỉ thị gốc có một giao dịch core và một journal ghi Nợ.
- Một chỉ thị gốc có một clearing reference.
- Ngân hàng B tạo một receiving bank reference.
- Giao dịch bị từ chối và tạo một return reference liên kết về lệnh gốc.

Không được tạo hai giao dịch thanh toán chỉ vì có hai Message ID.

## 7. Phân biệt retry với hai lệnh hợp lệ

### Retry cùng một lệnh

Các dấu hiệu:

- Cùng mã chỉ thị gốc.
- Cùng idempotency key trong phạm vi đã quy định.
- Cùng tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền và nội dung.
- Cùng EndToEndId nếu rail sử dụng trường này.
- Hai Message ID có quan hệ gửi lại.
- Một Core Transaction ID và một lần ghi Nợ.

Kết quả: một khoản tiền gốc 35 triệu được gửi đi, một phí 7.000 đồng theo chính sách, không có lần ghi Nợ thứ hai.

### Hai lệnh độc lập

Nếu chị Lan thực sự xác nhận hai lệnh riêng, ví dụ một lệnh 35 triệu cho anh Minh và một lệnh 35 triệu cho một người thụ hưởng khác, hai lệnh phải có hai mã chỉ thị gốc và hai xác nhận riêng. Mỗi lệnh có thể tạo một Core Transaction ID, journal và chuỗi tham chiếu clearing riêng. Nếu cả hai thành công, tài khoản có hai lần ghi Nợ tiền gốc và phí theo từng lệnh.

### Không kết luận chỉ từ số tiền

Hai lệnh có cùng số tiền, cùng tài khoản nguồn hoặc thậm chí cùng người thụ hưởng vẫn có thể là hai chỉ thị độc lập nếu khách hàng xác nhận hai lần. Ngược lại, hai Message ID khác nhau có thể chỉ là hai lần truyền của một chỉ thị. Phải xem mã gốc, idempotency, payload, lịch sử xác nhận và bút toán.

## 8. Kết quả cuối của case: tài khoản thụ hưởng đã đóng và tiền được trả lại

Tại 09:20, chưa có căn cứ hoàn tiền. Sau khi tra soát, ngân hàng B xác nhận tài khoản thụ hưởng đã đóng, không có bút toán ghi Có. Clearing xác nhận khoản 35 triệu đã được trả về Ngân hàng A tại 10:04 và cung cấp return reference liên kết giao dịch gốc.

### Quyết định

Ngân hàng A:

1. Xác minh return reference gắn đúng clearing reference và chỉ thị gốc.
2. Xác nhận số tiền 35 triệu đã thực sự về tài khoản thanh toán/clearing của Ngân hàng A.
3. Kiểm tra Ngân hàng B chưa ghi Có người thụ hưởng.
4. Ghi Có lại 35 triệu tiền gốc vào tài khoản chị Lan.
5. Hoàn 7.000 đồng phí theo giả định chính sách của case.
6. Cập nhật trạng thái giao dịch gốc thành RETURNED/REFUNDED, lưu cả mã return.
7. Thông báo kết quả và lý do từ chối theo nội dung được phép cung cấp.

### Bút toán gốc tại ngân hàng A

Giả định phí được thu cùng lúc và được ghi nhận là thu nhập phí:

| Tài khoản mô tả | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng của chị Lan | 35.007.000 | |
| Phải trả thanh toán đi/clearing | | 35.000.000 |
| Thu nhập phí | | 7.000 |

Đây là sơ đồ minh họa; tài khoản đối ứng thực tế phụ thuộc mô hình hạch toán và thời điểm ghi nhận nghĩa vụ thanh toán của ngân hàng.

### Khi nhận lại tiền gốc

| Tài khoản mô tả | Nợ | Có |
|---|---:|---:|
| Tiền thanh toán/clearing nhận về | 35.000.000 | |
| Tiền gửi khách hàng của chị Lan | | 35.000.000 |

### Khi hoàn phí

| Tài khoản mô tả | Nợ | Có |
|---|---:|---:|
| Thu nhập phí điều chỉnh/hoàn phí | 7.000 | |
| Tiền gửi khách hàng của chị Lan | | 7.000 |

Nếu phí đã được ghi nhận vào khoản phải thu thay vì thu nhập phí, bút toán hoàn phải tất toán khoản phải thu theo sơ đồ tài khoản của ngân hàng. Không ghi nhận hoàn phí hai lần.

### Kết quả số dư

| Thành phần | Số tiền |
|---|---:|
| Số dư trước giao dịch | 80.000.000 |
| Ghi Nợ ban đầu (gốc + phí) | -35.007.000 |
| Hoàn tiền gốc | +35.000.000 |
| Hoàn phí theo chính sách case | +7.000 |
| Số dư sau hoàn | 80.000.000 |

Giao dịch gốc vẫn được giữ trong lịch sử với trạng thái trả lại. Bút toán hoàn là giao dịch điều chỉnh riêng, tham chiếu giao dịch gốc; không xóa hoặc sửa trực tiếp dòng ghi Nợ ban đầu.

## 9. Nếu kết quả tra soát khác thì xử lý thế nào?

| Kết quả xác minh | Hành động nghiệp vụ | Xử lý số dư người gửi |
|---|---|---|
| Ngân hàng B đã ghi Có đúng tài khoản | Xác nhận giao dịch hoàn tất; cung cấp mã tham chiếu và thời điểm ghi Có | Giữ nguyên khoản ghi Nợ; không hoàn |
| Ngân hàng B đã ghi Có nhưng ứng dụng người nhận chưa cập nhật | Yêu cầu người nhận kiểm tra sao kê/kênh khác; ngân hàng A cung cấp bằng chứng tra soát | Không ghi Có lại cho người gửi |
| Ngân hàng B đã tiếp nhận nhưng chưa ghi Có, đang kiểm tra | Tiếp tục tra soát, theo dõi thời hạn xử lý của rail và ngân hàng nhận | Giữ giao dịch unknown/pending theo chính sách; không ghi Nợ lần hai |
| Ngân hàng B từ chối nhưng tiền chưa về Ngân hàng A | Theo dõi return qua clearing; xác minh số tiền và ngày giá trị | Chưa hoàn tiền gốc trước khi có căn cứ tiền đã quay về hoặc cơ chế hoàn được phê duyệt |
| Return đã về Ngân hàng A và khớp lệnh gốc | Ghi nhận return, hoàn tiền gốc và phí theo chính sách | Ghi Có đúng một lần |
| Tài khoản thụ hưởng sai nhưng đang hoạt động và đã được ghi Có | Mở tra soát/recall theo quy tắc; phối hợp ngân hàng nhận và các bên liên quan | Không tự động ghi Có lại cho người gửi; xử lý theo kết quả thu hồi |
| Không tìm thấy giao dịch tại ngân hàng nhận và clearing xác nhận chưa tiếp nhận | Xác minh không có nghĩa vụ thanh toán ngoài ngân hàng; xử lý đảo/giải phóng theo quy trình | Chỉ hoàn sau khi đủ bằng chứng giao dịch chưa được thực hiện và bút toán được xử lý đúng |
| Có hai journal ghi Nợ cùng một chỉ thị | Khóa xử lý tiếp, điều tra posting trùng, xác định một giao dịch tài chính thực tế | Điều chỉnh phần ghi Nợ trùng sau khi đối chiếu đầy đủ |
| Có hai chỉ thị độc lập và cả hai đã được xác nhận | Xử lý riêng từng chỉ thị | Hai lần ghi Nợ có thể hợp lệ nếu đủ điều kiện |

### Tài khoản sai nhưng vẫn hoạt động

Nếu tiền đã được ghi Có vào một tài khoản hợp lệ nhưng không phải tài khoản khách hàng dự định, đây không còn là trường hợp “ngân hàng nhận chưa ghi Có”. Ngân hàng gửi cần khởi tạo tra soát/recall theo quy tắc của rail. Việc thu hồi có thể phụ thuộc ngân hàng nhận, tình trạng tiền và quy định áp dụng. Không cam kết chắc chắn thu hồi được và không tự ghi Có lại cho người gửi khi chưa có căn cứ xử lý.

### Ngân hàng nhận xác nhận đã ghi Có

Nếu ngân hàng B cung cấp bằng chứng ghi Có đúng tài khoản, ngân hàng A phải thông báo trạng thái hoàn tất cho chị Lan. Nếu anh Minh chưa thấy tiền, cần kiểm tra tài khoản, ngày giá trị, sao kê và kênh hiển thị của ngân hàng B. Không tạo lệnh thứ hai để “thử lại”.

## 10. Xử lý khoản hold và phí

### Trường hợp có hold trước khi ghi Nợ

Một số sản phẩm có thể giữ chỗ số tiền chuyển trước khi ghi Nợ. Khi ghi Nợ thành công, hold phải được tất toán tương ứng; không vừa trừ hold vừa ghi Nợ làm giảm khả dụng hai lần.

### Trường hợp đã ghi Nợ

Trong case này, 35.007.000 đồng đã được ghi Nợ vào số dư kế toán. Không tạo thêm hold 35 triệu cho lần retry. Nếu có hold riêng do luồng xử lý, phải đối chiếu và giải phóng đúng một lần khi trạng thái cho phép.

### Phí

Phí có thể được thu cùng lúc, thu riêng, hoặc chỉ thu khi giao dịch hoàn tất tùy biểu phí và hợp đồng. Cần xác định:

- Phí đã được ghi Nợ chưa.
- Phí có gắn mã riêng hay nằm trong tổng ghi Nợ.
- Điều kiện hoàn phí khi từ chối/return.
- Có phí tra soát hoặc phí ngân hàng trung gian không.
- Ai chịu phí return theo quy tắc rail và chính sách.

Không mặc định mọi giao dịch bị trả lại đều được hoàn toàn bộ phí. Trong case chính, hoàn 7.000 đồng là giả định đã nêu trong hồ sơ.

## 11. Trao đổi với khách hàng

### Mẫu cập nhật lúc 09:20 khi chưa rõ kết quả

> Ngân hàng đã xác nhận tài khoản của chị được ghi Nợ 35.007.000 đồng cho lệnh chuyển tiền có mã tham chiếu TRF-A-20261215-0081. Hệ thống thanh toán đã tiếp nhận yêu cầu, nhưng hiện ngân hàng chưa nhận được xác nhận cuối cùng về việc ghi Có tại ngân hàng thụ hưởng. Ngân hàng đang tra soát với đơn vị thanh toán và ngân hàng nhận. Chị vui lòng chưa tạo lệnh chuyển tiền mới để tránh phát sinh giao dịch trùng. Ngân hàng sẽ cập nhật kết quả theo mã tham chiếu này.

### Mẫu cập nhật lúc 10:07 khi đã xác nhận return

> Ngân hàng đã nhận xác nhận khoản chuyển 35.000.000 đồng bị ngân hàng thụ hưởng từ chối do tài khoản nhận đã đóng và tiền đã được trả về Ngân hàng A. Ngân hàng đã ghi Có lại 35.000.000 đồng tiền gốc và hoàn 7.000 đồng phí theo điều kiện áp dụng. Số dư tài khoản của chị đã trở về 80.000.000 đồng. Giao dịch gốc vẫn được lưu trong lịch sử với trạng thái trả lại để chị tiện tra cứu.

Thông tin gửi khách hàng phải phản ánh trạng thái đã được xác minh. Không thông báo “đã hoàn tiền” trước khi bút toán ghi Có lại thành công; không tiết lộ dữ liệu của người thụ hưởng ngoài phạm vi được phép.

## 12. Bằng chứng cần lưu trong hồ sơ tra soát

- Chỉ thị gốc, nội dung khách hàng đã xác nhận và thời điểm xác nhận.
- Idempotency key, namespace và toàn bộ lịch sử request/retry.
- EndToEndId hoặc mã tương đương theo rail.
- Core transaction ID, journal ID và chi tiết các dòng Nợ/Có.
- Message ID của từng thông điệp yêu cầu/phản hồi.
- Clearing reference, trạng thái rail và settlement cycle.
- Receiving bank reference và kết quả tra cứu của ngân hàng nhận.
- Return reference/original reference nếu có.
- Số tiền, đồng tiền, phí, tỷ giá nếu có, ngày hạch toán và ngày giá trị.
- Số dư trước/sau, hold/phong tỏa và các lần cập nhật.
- Bằng chứng ngân hàng nhận đã ghi Có hoặc chưa ghi Có.
- Bằng chứng tiền return đã về ngân hàng gửi.
- Người xử lý, đơn vị phối hợp, thời điểm, quyết định và phê duyệt.
- Nội dung đã thông báo cho khách hàng và thời điểm thông báo.

Không chỉ lưu ảnh màn hình trạng thái. Cần lưu mã tham chiếu và bằng chứng nguồn đủ để tái dựng đường đi của tiền.

## 13. Câu hỏi tự kiểm tra

1. Tại 09:20, những dữ kiện nào chứng minh ngân hàng A đã ghi Nợ? Dữ kiện nào còn thiếu để khẳng định anh Minh đã nhận tiền?
2. Vì sao hai Message ID không có nghĩa hai lần chuyển tiền?
3. Ngân hàng A cần hỏi clearing và ngân hàng B những thông tin nào?
4. Vì sao không được hoàn tiền ngay khi chị Lan báo người nhận chưa thấy tiền?
5. Nếu ngân hàng B xác nhận đã ghi Có đúng tài khoản nhưng ứng dụng của anh Minh chưa cập nhật, hướng xử lý là gì?
6. Nếu ngân hàng B từ chối do tài khoản đóng nhưng return chưa về Ngân hàng A, có thể hoàn tiền gốc ngay không?
7. Khi return 35 triệu đã về, bút toán hoàn tiền gốc và hoàn phí phải liên kết với những mã nào?
8. Nếu chị Lan xác nhận hai lệnh độc lập cùng số tiền, cần bằng chứng nào để phân biệt với retry?
9. Nếu tiền đã ghi Có nhầm vào một tài khoản đang hoạt động, vì sao không tự động ghi Có lại cho chị Lan?
10. Khi kết thúc tra soát, trạng thái, số dư và hồ sơ nào phải được cập nhật?

### Gợi ý đối chiếu câu trả lời

1. Core transaction ID và journal ID chứng minh bút toán ghi Nợ tại Ngân hàng A. Cần xác nhận ghi Có từ ngân hàng B hoặc bằng chứng trạng thái cuối của rail mới kết luận người thụ hưởng nhận tiền.
2. Message ID nhận diện từng lần truyền. Hai message có cùng chỉ thị gốc và idempotency key là retry; cần đối chiếu payload, EndToEndId, core transaction và journal.
3. Hỏi trạng thái accepted/settled/rejected/returned theo định nghĩa rail, receiving bank reference, trạng thái ghi Có, lý do từ chối, return reference, số tiền và ngày giá trị.
4. Vì giao dịch có thể đã được ghi Có hoặc đang trên đường quyết toán. Hoàn sớm có thể làm ngân hàng ghi Có lại cho người gửi trong khi người nhận vẫn nhận tiền.
5. Xác nhận giao dịch hoàn tất, cung cấp mã tham chiếu và hướng dẫn người nhận kiểm tra sao kê/ngày giá trị/kênh hiển thị; không hoàn cho người gửi.
6. Chưa hoàn tiền gốc nếu chưa có bằng chứng tiền đã quay về hoặc cơ chế hoàn được phê duyệt theo quy trình. Theo dõi return.
7. Return reference, clearing reference, EndToEndId/chỉ thị gốc, Core Transaction ID và Journal ID; hoàn phí có bút toán và tham chiếu riêng nhưng liên kết cùng giao dịch gốc.
8. Hai lần xác nhận riêng, hai mã chỉ thị gốc, idempotency key riêng, payload và chuỗi core/clearing riêng. Không chỉ dựa vào số tiền hoặc Message ID.
9. Vì tiền có thể đã được ghi Có cho bên nhận sai nhưng giao dịch tài chính đã hoàn tất ở chặng đó. Phải recall/tra soát theo rail; ghi Có lại ngay có thể tạo tổn thất kép.
10. Cập nhật trạng thái cuối (credited, returned/refunded hoặc kết quả khác), số dư và phí, bút toán điều chỉnh, mã tham chiếu, bằng chứng các bên, người xử lý và nội dung thông báo khách hàng.

## 14. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| FT-01 | Khách hàng xác nhận một lệnh chuyển tiền | Có một mã chỉ thị gốc và nội dung đã xác nhận |
| FT-02 | Core ghi Nợ người gửi | Có Core Transaction ID, Journal ID và số tiền/đồng tiền |
| FT-03 | Tổng tiền gồm gốc và phí | Hiển thị rõ tiền gốc 35 triệu và phí 7.000 đồng |
| FT-04 | Kênh timeout sau ghi Nợ | Trạng thái là unknown/pending; không tự kết luận thất bại |
| FT-05 | Kênh gửi lại cùng yêu cầu | Cùng mã gốc/idempotency key; không ghi Nợ lần hai |
| FT-06 | Retry có Message ID mới | Lưu cả hai message và liên kết về cùng chỉ thị |
| FT-07 | Retry cùng key nhưng payload khác | Chặn hoặc yêu cầu chỉ thị mới theo quy tắc |
| FT-08 | Rail trả accepted | Không hiển thị đã ghi Có người thụ hưởng nếu chưa có xác nhận |
| FT-09 | Ngân hàng nhận đã tiếp nhận | Có receiving bank reference và trạng thái cụ thể |
| FT-10 | Ngân hàng nhận chưa ghi Có | Giữ pending/unknown và mở tra soát |
| FT-11 | Ngân hàng nhận ghi Có đúng tài khoản | Xác nhận hoàn tất; không hoàn tiền người gửi |
| FT-12 | Người nhận chưa thấy thông báo nhưng sao kê đã ghi Có | Kiểm tra kênh hiển thị/ngày giá trị; không gửi lệnh mới |
| FT-13 | Tài khoản nhận đã đóng | Nhận lý do từ chối và trạng thái không ghi Có |
| FT-14 | Tài khoản nhận sai nhưng đang hoạt động | Khởi tạo recall/tra soát; không tự hoàn ngay |
| FT-15 | Ngân hàng nhận từ chối và tạo return | Có return reference tham chiếu giao dịch gốc |
| FT-16 | Clearing xác nhận return đã về | Có số tiền, đồng tiền, ngày giá trị và bằng chứng quyết toán |
| FT-17 | Return khớp giao dịch gốc | Ghép đúng original instruction, clearing và receiving bank reference |
| FT-18 | Hoàn tiền gốc | Chỉ ghi Có một lần sau khi đủ căn cứ |
| FT-19 | Hoàn phí | Áp dụng biểu phí/chính sách; không hoàn phí hai lần |
| FT-20 | Giao dịch bị từ chối trước khi gửi ra rail | Giải phóng hold và hoàn/không thu phí theo quy tắc |
| FT-21 | Giao dịch unknown đã ghi Nợ | Không tạo lệnh mới, không hoàn sớm |
| FT-22 | Một chỉ thị có hai Message ID | Một giao dịch tài chính gốc, một lần ghi Nợ |
| FT-23 | Hai chỉ thị độc lập cùng số tiền | Hai mã gốc và hai chuỗi giao dịch riêng |
| FT-24 | Một chỉ thị có hai Journal ghi Nợ | Cảnh báo posting trùng và chuyển xử lý ngoại lệ |
| FT-25 | Có hold trước ghi Nợ | Hold được tất toán đúng một lần khi chuyển sang posting |
| FT-26 | Có hold và đã ghi Nợ | Không tính giảm khả dụng hai lần |
| FT-27 | Bút toán gốc | Tổng Nợ/Có cân theo sơ đồ kế toán áp dụng |
| FT-28 | Bút toán hoàn tiền | Tham chiếu giao dịch gốc và return reference |
| FT-29 | Bút toán hoàn phí | Liên kết phí gốc và giao dịch return |
| FT-30 | Phí thu riêng | Đối soát bằng mã phí riêng, không gộp sai với tiền gốc |
| FT-31 | Clearing chưa trả trạng thái cuối | Có thời hạn tra soát, người phụ trách và tuổi tồn đọng |
| FT-32 | Ngân hàng nhận không phản hồi | Tiếp tục tra soát bằng clearing/end-to-end reference |
| FT-33 | Return chưa về ngân hàng gửi | Không đánh dấu hoàn tiền đã hoàn tất |
| FT-34 | Return một phần | Chỉ hoàn số tiền thực nhận và theo dõi phần còn lại |
| FT-35 | Ngày hạch toán khác ngày giá trị | Lưu và đối chiếu cả hai ngày |
| FT-36 | Chênh lệch phí/tỷ giá | Phân loại theo điều khoản, không kết luận sai lệch tiền gốc |
| FT-37 | Khách hàng hỏi có nên chuyển lại | Hướng dẫn không tạo lệnh mới khi giao dịch gốc unknown |
| FT-38 | Cập nhật trạng thái cho khách hàng | Nội dung khớp bằng chứng đã xác minh |
| FT-39 | Đóng tra soát | Lưu mã tham chiếu, bút toán, bằng chứng, quyết định và người xử lý |
| FT-40 | Tải cao làm tăng timeout | Không bỏ kiểm soát số dư; không ghi Nợ trùng; theo dõi p95/p99 và unknown |

## 15. Những lỗi cần tránh

- Coi ghi Nợ tài khoản người gửi là bằng chứng người nhận đã được ghi Có.
- Coi trạng thái accepted của rail là trạng thái credited của tài khoản người thụ hưởng.
- Coi timeout là thất bại chắc chắn.
- Yêu cầu khách hàng gửi lệnh mới trong khi lệnh gốc đang unknown.
- Dùng Message ID làm mã giao dịch tài chính.
- Không giữ liên kết giữa chỉ thị, idempotency key, EndToEndId, core, clearing và return.
- Hoàn tiền khi chưa xác minh tiền đã quay về hoặc giao dịch chưa được thực hiện.
- Ghi Nợ hai lần do retry.
- Hoàn tiền hai lần khi return và tra soát cùng cập nhật.
- Hoàn phí không theo biểu phí/chính sách.
- Nhầm giao dịch ghi Có sai người nhận với giao dịch chưa ghi Có.
- Xóa giao dịch gốc khi có return hoặc reversal.
- Chỉ kiểm tra màn hình khách hàng mà không đối chiếu core, journal và clearing.
- Đóng hồ sơ unknown mà không có bằng chứng cuối.
- Không thông báo cho khách hàng theo trạng thái đã xác minh.

Kết quả xử lý phải trả lời được ba câu hỏi: **tiền đang ở đâu, giao dịch đang ở trạng thái nào, và bằng chứng nào cho phép ngân hàng thực hiện bước tiếp theo**. Khi chưa có câu trả lời, tiếp tục tra soát theo mã gốc và bảo toàn số dư. Khi đã xác nhận người nhận được ghi Có, đóng khiếu nại theo kết quả đó. Khi tiền được trả lại, ghi Có lại đúng số tiền và phí theo chính sách, liên kết bút toán hoàn với giao dịch gốc để có thể kiểm toán toàn bộ vòng đời.
