# Xác minh hai lần gửi yêu cầu chỉ có một nghĩa vụ thanh toán

Một khách hàng có thể gửi lại yêu cầu chuyển tiền vì không nhận được phản hồi, trong khi ngân hàng đã tiếp nhận và đang xử lý lệnh đầu tiên. Hai lần gửi từ kênh không nhất thiết là hai chỉ thị thanh toán. Nếu ngân hàng tạo hai giao dịch, hai khoản giữ hoặc hai bút toán ghi Nợ cho cùng một nghĩa vụ, khách hàng có thể bị trừ tiền hai lần và người thụ hưởng có thể nhận thừa.

Ngược lại, hai giao dịch có cùng tài khoản nguồn, cùng người nhận và cùng số tiền vẫn có thể là hai khoản thanh toán hợp lệ nếu khách hàng thực sự lập hai chỉ thị độc lập cho hai nghĩa vụ khác nhau. Vì vậy, việc xác minh phải dựa trên định danh chỉ thị, khóa chống gửi trùng, nội dung đã được xác nhận, mã nghĩa vụ, trạng thái bút toán và bằng chứng từ hệ thống thanh toán.

Case study này yêu cầu người học điều tra một tình huống có hai lần gửi yêu cầu nhưng chỉ có một nghĩa vụ thanh toán. Sau đó, người học đối chiếu với một tình huống khác có hai chỉ thị độc lập để xác định khi nào phải ghi nhận hai lần trừ tiền.

## 1. Mục tiêu nghiệp vụ

Sau khi hoàn thành tình huống, người học cần xác định được:

- Hai lần gửi là retry cùng một chỉ thị hay hai chỉ thị thanh toán độc lập.
- Một nghĩa vụ có bao nhiêu lệnh thanh toán, journal, khoản giữ và lần quyết toán.
- Thời điểm nào làm giảm số dư khả dụng và thời điểm nào làm giảm số dư sổ cái.
- Cách xử lý khi kênh bị timeout nhưng ngân hàng hoặc đối tác có thể đã tiếp nhận lệnh.
- Cách xác minh một giao dịch đã được quyết toán hay mới chỉ được gửi.
- Bằng chứng nào đủ để kết luận không có ghi Nợ trùng.
- Cách sửa nếu phát hiện một lệnh bị ghi Nợ hai lần hoặc thanh toán hai lần.
- Vì sao hai lệnh hợp lệ độc lập vẫn phải được ghi nhận riêng dù cùng số tiền và người nhận.

## 2. Đề bài — hồ sơ thanh toán INV-884

### 2.1. Các bên và nghĩa vụ

Công ty An Phú mua hàng của Nhà cung cấp Minh Long. Hóa đơn INV-884 có giá trị 240.000.000 VND và chỉ được thanh toán một lần. Công ty An Phú sử dụng tài khoản thanh toán CASA-AP-01 tại Ngân hàng A để chuyển tiền đến tài khoản của Minh Long tại Ngân hàng B.

| Thuộc tính | Dữ kiện |
|---|---|
| Khách hàng trả tiền | Công ty An Phú |
| Tài khoản nguồn | CASA-AP-01 |
| Số dư sổ cái ban đầu | 500.000.000 VND |
| Số dư khả dụng ban đầu | 500.000.000 VND |
| Người thụ hưởng | Nhà cung cấp Minh Long |
| Tài khoản nhận | 0123-456-789 tại Ngân hàng B |
| Nghĩa vụ thanh toán | Hóa đơn INV-884 |
| Số tiền phải trả | 240.000.000 VND |
| Đồng tiền | VND |
| Phí chuyển tiền | Miễn phí trong tình huống này |
| Ngày yêu cầu thanh toán | 25/06/2026 |
| Ngày đến hạn | 25/06/2026 |

Khách hàng đã phê duyệt một chỉ thị thanh toán cho hóa đơn INV-884. Không có thỏa thuận trả góp, chia đợt hoặc thanh toán một phần. Do đó, nghĩa vụ của hóa đơn này là 240 triệu đồng và chỉ được tất toán một lần.

### 2.2. Hai lần gửi yêu cầu

Kênh ngân hàng điện tử ghi nhận:

| Thời điểm | Request ID | Idempotency key | Nội dung | Kết quả khách hàng nhìn thấy |
|---|---|---|---|---|
| 09:00:00 | REQ-AP-001 | PAY-INV884-01 | Chuyển 240 triệu từ CASA-AP-01 đến Minh Long, tham chiếu INV-884 | Chờ phản hồi |
| 09:00:20 | REQ-AP-002 | PAY-INV884-01 | Nội dung giống hệt yêu cầu đầu tiên | Kênh timeout rồi gửi lại |

Hai Request ID khác nhau vì đây là hai lần gọi kênh. Idempotency key và toàn bộ nội dung nghiệp vụ giống nhau. Khách hàng không tạo hóa đơn mới và không ký thêm một chỉ thị thanh toán khác.

### 2.3. Dòng thời gian xử lý tại ngân hàng

| Thời điểm | Sự kiện | Dữ liệu ghi nhận |
|---|---|---|
| 09:00:00 | Khách hàng gửi yêu cầu lần đầu | REQ-AP-001, PAY-INV884-01 |
| 09:00:02 | Ngân hàng tiếp nhận và tạo lệnh | Transfer ID TX-AP-781 |
| 09:00:03 | Ngân hàng giữ tiền | Hold H-781: 240.000.000 VND |
| 09:00:05 | Ngân hàng gửi lệnh đến hệ thống thanh toán | Network message MSG-9001 |
| 09:00:08 | Kênh không nhận được phản hồi cuối | Trạng thái khách hàng thấy là Đang xử lý |
| 09:00:20 | Kênh gửi lại cùng yêu cầu | REQ-AP-002, cùng PAY-INV884-01 |
| 09:00:21 | Ngân hàng tra cứu khóa chống trùng | Tìm thấy TX-AP-781 với cùng payload |
| 09:00:22 | Ngân hàng trả trạng thái của lệnh cũ | Không tạo TX mới, không tạo hold mới |
| 09:00:25 | Sổ cái ghi Nợ tài khoản nguồn | Journal J-AP-1001 |
| 09:00:28 | Clearing xác nhận quyết toán | Network reference N-9001 |
| 09:00:31 | Ngân hàng nhận thông điệp xác nhận | TX-AP-781 chuyển sang trạng thái đã quyết toán |

### 2.4. Bằng chứng thu thập được

**Nhật ký tiếp nhận của kênh**

| Request ID | Idempotency key | Payload fingerprint | Transfer ID được trả về |
|---|---|---|---|
| REQ-AP-001 | PAY-INV884-01 | FP-884-A | TX-AP-781 |
| REQ-AP-002 | PAY-INV884-01 | FP-884-A | TX-AP-781 |

**Sổ lệnh thanh toán**

| Transfer ID | Nghĩa vụ | Số tiền | Trạng thái | Journal ghi Nợ |
|---|---|---:|---|---|
| TX-AP-781 | INV-884 | 240.000.000 | SETTLED | J-AP-1001 |

Chỉ có một Transfer ID cho nghĩa vụ INV-884.

**Sổ hold**

| Hold ID | Transfer ID | Số tiền | Trạng thái |
|---|---|---:|---|
| H-781 | TX-AP-781 | 240.000.000 | CONSUMED |

Chỉ có một hold cho giao dịch.

**Sổ cái tài khoản nguồn**

| Journal ID | Tài khoản | Nợ | Có | Tham chiếu |
|---|---|---:|---:|---|
| J-AP-1001 | Tiền gửi khách hàng CASA-AP-01 | 240.000.000 | | TX-AP-781 |
| J-AP-1001 | Phải trả thanh toán liên ngân hàng | | 240.000.000 | TX-AP-781 |

**Đối soát clearing/Nostro**

| Network reference | Transfer ID | Số tiền quyết toán | Trạng thái |
|---|---|---:|---|
| N-9001 | TX-AP-781 | 240.000.000 | SETTLED |

**Xác nhận tại ngân hàng thụ hưởng**

| Tài khoản nhận | Tham chiếu | Số tiền ghi Có | Số lần ghi Có |
|---|---|---:|---:|
| Minh Long – 0123-456-789 | INV-884 / N-9001 | 240.000.000 | 1 |

### 2.5. Tình huống đối chứng — hai nghĩa vụ độc lập

Ngày 26/06/2026, An Phú có hóa đơn INV-885 khác, cũng phải trả Minh Long 240.000.000 VND. Khách hàng tạo chỉ thị mới với dữ liệu:

| Thuộc tính | Chỉ thị thứ hai |
|---|---|
| Request ID | REQ-AP-003 |
| Idempotency key | PAY-INV885-01 |
| Transfer ID dự kiến | TX-AP-782 |
| Nghĩa vụ | INV-885 |
| Số tiền | 240.000.000 VND |
| Người thụ hưởng | Minh Long |
| Tài khoản nhận | 0123-456-789 tại Ngân hàng B |
| Phê duyệt | Xác nhận mới của người có thẩm quyền |

Đây là nghĩa vụ khác, có mã hóa đơn khác, khóa chống trùng khác và lần phê duyệt mới. Nếu đủ số dư và điều kiện, ngân hàng phải xử lý như một giao dịch độc lập. Việc cùng tài khoản nguồn, cùng người nhận và cùng số tiền không phải lý do để tự động loại bỏ chỉ thị này.

Tình huống INV-885 là dữ kiện đối chứng, không thuộc tổng tiền của hóa đơn INV-884.

## 3. Yêu cầu người học giải quyết

Hãy sử dụng dữ kiện ở mục 2 để trả lời:

1. Có bao nhiêu lần gửi yêu cầu từ kênh? Có bao nhiêu chỉ thị thanh toán nghiệp vụ?
2. REQ-AP-001 và REQ-AP-002 là retry hay hai giao dịch độc lập? Nêu bằng chứng quyết định.
3. Có bao nhiêu Transfer ID, hold, journal ghi Nợ và lần quyết toán cho INV-884?
4. Tính số dư khả dụng sau khi tạo hold, sau khi ghi Nợ và sau khi clearing quyết toán.
5. Tại sao timeout ở kênh không đủ căn cứ để gửi lại một lệnh mới?
6. Nếu lần gửi thứ hai tạo thêm hold 240 triệu nhưng chưa tạo journal, phải xử lý thế nào?
7. Nếu có hai journal ghi Nợ 240 triệu nhưng clearing và người thụ hưởng chỉ có một lần quyết toán/ghi Có, phải điều tra và điều chỉnh ra sao?
8. Nếu clearing và người thụ hưởng đều ghi nhận hai lần 240 triệu cho cùng INV-884, cần xử lý nghiệp vụ thế nào?
9. Vì sao REQ-AP-003 cho INV-885 có thể là giao dịch hợp lệ dù cùng người nhận và số tiền?
10. Cần đối soát những dữ liệu nào trước khi đóng hồ sơ INV-884?

Người học phải chỉ rõ sự khác nhau giữa số lần gọi API/kênh, số chỉ thị nghiệp vụ, số giao dịch thanh toán, số journal và số lần quyết toán. Không được dùng riêng số lượng request để kết luận số lần khách hàng bị trừ tiền.

## 4. Hướng dẫn phân tích định danh

### 4.1. Các định danh có ý nghĩa khác nhau

| Định danh | Ý nghĩa | Có thể thay đổi khi retry? |
|---|---|---|
| Request ID | Một lần gọi từ kênh đến ngân hàng | Có |
| Idempotency key | Khóa nhận diện cùng một yêu cầu nghiệp vụ trong phạm vi quy định | Không, khi retry cùng chỉ thị |
| Business obligation ID | Nghĩa vụ cần thanh toán, ví dụ mã hóa đơn | Không, nếu vẫn là cùng nghĩa vụ |
| Payment instruction ID | Chỉ thị thanh toán đã được khách hàng xác nhận | Không, khi retry cùng chỉ thị |
| Transfer ID | Giao dịch thanh toán do ngân hàng tạo | Không, khi retry cùng giao dịch |
| Journal ID | Bút toán ghi sổ | Một giao dịch có thể có nhiều journal theo các mốc hạch toán |
| Hold ID | Khoản giữ tiền/hạn mức | Không tạo thêm cho cùng nghĩa vụ khi retry |
| Network reference | Mã tham chiếu gửi/nhận từ clearing hoặc đối tác | Giữ nguyên cho cùng giao dịch/leg |

Request ID mới chỉ cho biết kênh đã gọi lại. Nếu khóa chống trùng và payload không đổi, ngân hàng phải tra cứu và trả trạng thái giao dịch gốc.

### 4.2. Điều kiện nhận diện retry

Một yêu cầu được xem là retry cùng chỉ thị khi các điều kiện chính phù hợp:

- Cùng idempotency key trong phạm vi khách hàng/kênh/sản phẩm được định nghĩa.
- Cùng nội dung chuẩn hóa: tài khoản nguồn, người nhận, số tiền, đồng tiền, phí, tham chiếu nghĩa vụ và ngày thực hiện.
- Cùng chỉ thị/phê duyệt nghiệp vụ gốc.
- Giao dịch gốc đã được tiếp nhận hoặc đang có trạng thái xử lý.
- Không có bằng chứng khách hàng tạo một nghĩa vụ mới.

Nếu cùng khóa nhưng payload khác, ngân hàng phải trả lỗi xung đột hoặc đưa vào xử lý ngoại lệ. Không được thay nội dung giao dịch gốc bằng nội dung mới.

Nếu khóa khác nhưng cùng mã hóa đơn/obligation ID, vẫn phải kiểm tra khả năng khách hàng đang cố thanh toán lại cùng một nghĩa vụ. Khóa chống trùng kỹ thuật khác nhau không tự chứng minh có nghĩa vụ kinh tế thứ hai.

### 4.3. Điều kiện nhận diện hai giao dịch độc lập

Hai giao dịch có thể độc lập khi có bằng chứng về hai chỉ thị riêng, chẳng hạn:

- Hai mã nghĩa vụ khác nhau, như INV-884 và INV-885.
- Hai Payment instruction ID khác nhau.
- Hai khóa chống trùng khác nhau.
- Hai lần xác nhận/phê duyệt hợp lệ.
- Mỗi chỉ thị có số tiền và người nhận được xác định rõ.
- Không vi phạm quy tắc thanh toán trùng của sản phẩm hoặc của khách hàng.

Nếu hai chỉ thị cùng tham chiếu một hóa đơn nhưng khách hàng khai báo thanh toán hai lần, cần xác minh có phải thanh toán một phần, trả nhiều đợt, phí/phạt bổ sung hay gửi trùng. Không tự động ghi nhận lần thứ hai chỉ vì có khóa mới.

## 5. Tự đối chiếu tình huống chính INV-884

### 5.1. Kết luận về số lần gửi và số giao dịch

| Lớp dữ liệu | Số lượng | Giải thích |
|---|---:|---|
| Request từ kênh | 2 | REQ-AP-001 và REQ-AP-002 |
| Idempotency key | 1 | Cùng PAY-INV884-01 |
| Payload nghiệp vụ khác nhau | 0 | Cùng fingerprint FP-884-A |
| Nghĩa vụ thanh toán | 1 | INV-884 |
| Payment instruction | 1 | Một chỉ thị được khách hàng phê duyệt |
| Transfer ID | 1 | TX-AP-781 |
| Hold | 1 | H-781, 240 triệu |
| Journal ghi Nợ khách hàng | 1 | J-AP-1001 |
| Settlement | 1 | N-9001, 240 triệu |
| Ghi Có người thụ hưởng | 1 | 240 triệu |

Kết luận: hai lần gửi yêu cầu là hai lần truyền cùng một chỉ thị, không phải hai nghĩa vụ thanh toán.

### 5.2. Biến động số dư tài khoản nguồn

Số dư ban đầu của CASA-AP-01 là 500.000.000 VND. Không có giao dịch cạnh tranh, phong tỏa khác hoặc phí trong ví dụ.

| Thời điểm | Số dư sổ cái | Hold còn hiệu lực | Số dư khả dụng |
|---|---:|---:|---:|
| Trước khi gửi | 500.000.000 | 0 | 500.000.000 |
| Sau khi tiếp nhận và giữ tiền | 500.000.000 | 240.000.000 | 260.000.000 |
| Sau khi ghi Nợ và tiêu thụ hold | 260.000.000 | 0 | 260.000.000 |
| Sau khi clearing quyết toán | 260.000.000 | 0 | 260.000.000 |
| Sau retry lần hai cùng khóa | 260.000.000 | 0 | 260.000.000 |

Hold làm giảm số dư khả dụng nhưng không làm giảm số dư sổ cái. Khi ghi Nợ, hold được tiêu thụ đúng một lần. Clearing quyết toán thay đổi tài khoản clearing/Nostro của ngân hàng, không làm giảm thêm tiền gửi khách hàng lần nữa.

### 5.3. Bút toán theo góc nhìn ngân hàng nguồn

Khi ngân hàng ghi Nợ tài khoản khách hàng và ghi nhận nghĩa vụ thanh toán:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng An Phú | 240.000.000 | |
| Phải trả thanh toán liên ngân hàng/clearing | | 240.000.000 |
| **Tổng** | **240.000.000** | **240.000.000** |

Khi clearing quyết toán qua tài khoản Nostro:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng/clearing | 240.000.000 | |
| Tiền gửi tại ngân hàng đại lý (Nostro) | | 240.000.000 |
| **Tổng** | **240.000.000** | **240.000.000** |

Hai journal thuộc cùng Transfer ID TX-AP-781 nhưng phản ánh hai mốc kế toán khác nhau. Không được tạo thêm một journal ghi Nợ tiền gửi khách hàng chỉ vì có Request ID thứ hai.

## 6. Xử lý các biến thể sai lệch

### 6.1. Có hai hold nhưng chỉ một giao dịch

Giả sử do lỗi xử lý đồng thời, hệ thống tạo H-781 và H-782, mỗi hold 240 triệu, nhưng chỉ có một Transfer ID và một journal ghi Nợ.

Tại thời điểm có hai hold:

| Chỉ tiêu | Giá trị |
|---|---:|
| Số dư sổ cái | 500.000.000 |
| Tổng hold sai | 480.000.000 |
| Số dư khả dụng hiển thị | 20.000.000 |

Sau khi xác minh cả hai hold tham chiếu cùng idempotency key, cùng payload và cùng Transfer ID, ngân hàng phải:

1. Giữ hold hợp lệ gắn với TX-AP-781.
2. Hủy hold trùng H-782 theo quyền được cấp.
3. Ghi lý do, người xử lý, thời điểm và liên kết tới request gây ra hold trùng.
4. Xác nhận số dư khả dụng trở lại 260 triệu sau khi chỉ còn một hold trước ghi sổ.
5. Đối soát để bảo đảm không có journal hoặc clearing leg thứ hai.

Không được giải phóng hold nếu chưa xác minh lệnh gốc không còn có thể thực hiện hoặc hold đó không bảo đảm một giao dịch độc lập.

### 6.2. Có hai journal ghi Nợ nhưng clearing chỉ quyết toán một lần

Giả sử sổ cái có hai journal ghi Nợ khách hàng, mỗi journal 240 triệu, nhưng chỉ một settlement 240 triệu và người thụ hưởng chỉ nhận một lần.

Đây là ghi Nợ trùng ở sổ khách hàng. Ngân hàng phải:

- Xác định journal nào gắn với Transfer ID hợp lệ và journal nào là bản ghi trùng.
- Kiểm tra số dư tài khoản nguồn, clearing, hold và trạng thái giao dịch.
- Kiểm tra không có lệnh thứ hai đang pending hoặc có khả năng được đối tác xử lý.
- Lập bút toán điều chỉnh hoàn lại 240 triệu cho khách hàng theo thẩm quyền.
- Liên kết correction journal với journal trùng và request retry.
- Đối soát lại tiền gửi khách hàng, clearing và Nostro.

Ví dụ bút toán điều chỉnh nếu clearing không có nghĩa vụ thứ hai:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải trả/điều chỉnh giao dịch ghi Nợ trùng theo sơ đồ kế toán được duyệt | 240.000.000 | |
| Tiền gửi thanh toán khách hàng An Phú | | 240.000.000 |

Tên tài khoản đối ứng phải theo nơi khoản ghi Nợ trùng đã được hạch toán. Nếu journal trùng đã ghi Có clearing, phải điều chỉnh đúng tài khoản clearing/suspense liên quan; không dùng bút toán minh họa này thay cho việc xác định vị trí số tiền thực tế.

### 6.3. Clearing và người thụ hưởng đều nhận hai lần

Nếu có hai settlement reference hoặc hai xác nhận ghi Có 240 triệu cho cùng nghĩa vụ INV-884, đây không còn là lỗi hiển thị đơn thuần. Có thể đã xảy ra thanh toán kép thực tế.

Ngân hàng phải:

1. Xác định hai settlement leg, hai journal và hai lần ghi Có người thụ hưởng.
2. Giữ bằng chứng về cả hai lần thanh toán và thời điểm tiền đi/đến.
3. Mở hồ sơ điều tra và yêu cầu recall/return theo khả năng của kênh.
4. Làm rõ trách nhiệm của ngân hàng nguồn, ngân hàng nhận và khách hàng.
5. Không tự ghi Nợ tài khoản người thụ hưởng nếu chưa có căn cứ pháp lý/thỏa thuận và quyền thu hồi.
6. Theo dõi khoản phải thu/tiền đang thu hồi và chỉ đóng hồ sơ khi có kết quả.

Không thể chỉ ghi Có lại tài khoản nguồn và coi sự cố đã xong nếu tiền thứ hai vẫn đang ở ngân hàng nhận hoặc người thụ hưởng. Phải theo dõi dòng tiền thu hồi thực tế.

### 6.4. Cùng khóa nhưng payload thay đổi

Nếu REQ-AP-002 dùng lại PAY-INV884-01 nhưng đổi số tiền từ 240 triệu thành 250 triệu hoặc đổi tài khoản nhận:

- Không xem đây là retry hợp lệ.
- Không sửa TX-AP-781.
- Trả lỗi xung đột khóa/nội dung hoặc chuyển xử lý ngoại lệ.
- Yêu cầu khách hàng tạo chỉ thị mới và phê duyệt lại nếu muốn thay đổi nghĩa vụ.
- Giữ nguyên trạng thái, nội dung và bằng chứng của yêu cầu đầu tiên.

## 7. Đối chiếu tình huống độc lập INV-885

Sau khi TX-AP-781 hoàn tất, số dư sổ cái và khả dụng của An Phú còn 260.000.000 VND. Khách hàng tạo REQ-AP-003 cho hóa đơn INV-885, số tiền 240 triệu, khóa PAY-INV885-01 và phê duyệt mới.

Nếu giao dịch được chấp nhận:

| Chỉ tiêu | Trước TX-AP-782 | Sau khi ghi Nợ TX-AP-782 |
|---|---:|---:|
| Số dư sổ cái | 260.000.000 | 20.000.000 |
| Hold của TX-AP-782 | 0 | 0 sau khi đã ghi Nợ |
| Số dư khả dụng | 260.000.000 | 20.000.000 |

Ngân hàng có hai Transfer ID:

| Transfer ID | Nghĩa vụ | Số tiền | Journal ghi Nợ |
|---|---|---:|---|
| TX-AP-781 | INV-884 | 240.000.000 | J-AP-1001 |
| TX-AP-782 | INV-885 | 240.000.000 | J-AP-1002 |

Hai giao dịch có thể cùng người nhận và cùng số tiền nhưng phải được giữ thành hai hồ sơ riêng vì có hai nghĩa vụ và hai chỉ thị hợp lệ. Tổng số tiền khách hàng đã thanh toán cho hai hóa đơn là 480 triệu đồng.

Nếu INV-885 không tồn tại hoặc khách hàng không có chỉ thị/phê duyệt mới, không được suy ra giao dịch thứ hai là hợp lệ chỉ vì có Request ID hoặc idempotency key mới.

## 8. Bằng chứng cần đối chiếu trước khi kết luận

| Nguồn dữ liệu | Câu hỏi cần trả lời |
|---|---|
| Hồ sơ hóa đơn/nghĩa vụ | Có một hay nhiều nghĩa vụ? Số tiền và trạng thái còn phải trả là bao nhiêu? |
| Lịch sử phê duyệt khách hàng | Khách hàng đã xác nhận một hay hai chỉ thị? Nội dung được duyệt là gì? |
| Nhật ký kênh | Có bao nhiêu request? Request nào là retry? |
| Idempotency registry | Các request có cùng khóa và payload không? |
| Sổ payment instruction | Có bao nhiêu chỉ thị nghiệp vụ? |
| Sổ transfer | Có bao nhiêu Transfer ID và trạng thái từng lệnh? |
| Sổ hold | Có bao nhiêu khoản giữ, khoản nào còn hiệu lực, khoản nào đã tiêu thụ/giải phóng? |
| Journal/subledger | Có bao nhiêu lần ghi Nợ khách hàng? Có journal nào bị lặp? |
| Clearing/Nostro | Có bao nhiêu settlement reference và số tiền thực tế đã quyết toán? |
| Ngân hàng thụ hưởng | Người nhận được ghi Có bao nhiêu lần và bao nhiêu tiền? |
| Thông báo khách hàng | Kênh đã thông báo trạng thái nào, vào thời điểm nào? |
| Hồ sơ tra soát | Ai xử lý, bằng chứng nào được dùng và kết luận cuối là gì? |

Không kết luận chỉ dựa trên màn hình lịch sử giao dịch hoặc số lượng request. Cần nối được chỉ thị gốc → transfer → hold → journal → clearing → ghi Có người thụ hưởng.

## 9. Đối soát cuối ngày cho INV-884

Với dữ kiện tình huống chính, bảng đối soát phải cho ra:

| Chỉ tiêu | Kết quả mong đợi |
|---|---:|
| Số request từ kênh | 2 |
| Số idempotency key khác nhau | 1 |
| Số nghĩa vụ INV-884 | 1 |
| Số payment instruction | 1 |
| Số Transfer ID | 1 |
| Số hold được tạo | 1 |
| Tổng hold đã tiêu thụ | 240.000.000 |
| Số journal ghi Nợ tiền gửi khách hàng | 1 |
| Tổng ghi Nợ khách hàng | 240.000.000 |
| Số clearing settlement | 1 |
| Tổng quyết toán | 240.000.000 |
| Số lần ghi Có người thụ hưởng | 1 |
| Tổng ghi Có người thụ hưởng | 240.000.000 |
| Số tiền còn phải trả của INV-884 | 0 |
| Chênh lệch chưa giải thích | 0 |

Hai request được lưu để truy vết hành vi gửi lại. Chúng không được cộng thành hai giao dịch trong báo cáo tổng tiền thanh toán.

## 10. Quy tắc xử lý trạng thái chưa rõ kết quả

Nếu ngân hàng đã gửi lệnh nhưng chưa nhận được phản hồi cuối:

- Giữ Transfer ID và idempotency key gốc.
- Trạng thái phải thể hiện đang xử lý/chưa rõ kết quả.
- Tra cứu theo network reference hoặc mã xuyên suốt mà kênh hỗ trợ.
- Không tạo lệnh mới với mã khác để thay thế lệnh chưa rõ.
- Không ghi Nợ lần hai nếu journal gốc đã có hiệu lực.
- Không giải phóng hold nếu lệnh vẫn có thể được quyết toán.
- Không báo người thụ hưởng chắc chắn chưa nhận tiền khi chưa có bằng chứng.
- Khi nhận kết quả, cập nhật trạng thái lệnh gốc và lưu nguồn xác nhận.

Nếu đối tác xác nhận lệnh chưa từng được tiếp nhận và ngân hàng cho phép retry, retry phải tiếp tục dùng định danh chống trùng phù hợp. Nếu đối tác xác nhận đã quyết toán, cập nhật giao dịch gốc thành trạng thái cuối. Nếu bị return, ghi nhận return riêng và đối soát tiền thực nhận lại.

## 11. Câu trả lời tham khảo

### 11.1. Kết luận cho hai request

REQ-AP-001 và REQ-AP-002 là retry cùng một chỉ thị. Bằng chứng gồm cùng idempotency key PAY-INV884-01, cùng payload fingerprint FP-884-A, cùng nghĩa vụ INV-884 và cùng Transfer ID TX-AP-781 được trả về. Chỉ có một hold, một journal ghi Nợ, một settlement reference và một lần ghi Có cho người thụ hưởng.

### 11.2. Kết quả số dư

- Ban đầu: sổ cái 500 triệu, khả dụng 500 triệu.
- Sau hold: sổ cái 500 triệu, khả dụng 260 triệu.
- Sau ghi Nợ: sổ cái 260 triệu, hold đã tiêu thụ, khả dụng 260 triệu.
- Sau clearing: số dư tiền gửi khách hàng vẫn 260 triệu.
- Sau retry: không có thay đổi số dư.

### 11.3. Kết luận cho INV-885

REQ-AP-003 có thể là giao dịch độc lập vì có nghĩa vụ INV-885 khác, khóa PAY-INV885-01 khác, chỉ thị và phê duyệt mới. Nếu đủ số dư, hạn mức và điều kiện, ngân hàng phải ghi nhận lần thanh toán thứ hai. Hai lệnh cùng người nhận/số tiền không đủ để kết luận trùng.

## 12. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| FT-01 | Hai request có Request ID khác nhau nhưng cùng idempotency key và payload | Trả cùng Transfer ID và trạng thái giao dịch gốc; không tạo lệnh mới. |
| FT-02 | Retry cùng khóa khi lệnh gốc đang pending | Trả trạng thái pending của lệnh gốc; không tạo thêm hold hoặc journal. |
| FT-03 | Retry cùng khóa sau khi lệnh gốc settled | Trả trạng thái settled của lệnh gốc; không gửi thanh toán lần hai. |
| FT-04 | Cùng khóa nhưng số tiền thay đổi | Báo xung đột payload; không ghi đè lệnh gốc. |
| FT-05 | Cùng khóa nhưng tài khoản nhận thay đổi | Báo xung đột payload; yêu cầu chỉ thị mới và phê duyệt lại. |
| FT-06 | Hai request retry cùng tham chiếu một hóa đơn | Chỉ một nghĩa vụ được thanh toán; không ghi nhận hai lần giảm công nợ. |
| FT-07 | Hai request khác khóa nhưng cùng mã hóa đơn | Kiểm tra nghĩa vụ đã thanh toán/chưa thanh toán và xác nhận khách hàng; không tự kết luận là hai nghĩa vụ. |
| FT-08 | Hai chỉ thị có mã hóa đơn khác nhau, khóa khác nhau và phê duyệt riêng | Được xử lý độc lập nếu đủ điều kiện; mỗi chỉ thị có Transfer ID và journal riêng. |
| FT-09 | Hai giao dịch độc lập cùng người nhận và cùng số tiền | Không tự gộp theo người nhận/số tiền; giữ hai hồ sơ riêng. |
| FT-10 | Retry tạo hai hold cho cùng Transfer ID | Phát hiện hold trùng; giữ một hold hợp lệ và giải phóng hold thừa sau xác minh. |
| FT-11 | Retry tạo hai Transfer ID cho cùng khóa/payload | Phát hiện xung đột idempotency; chặn gửi tiếp và điều tra trạng thái cả hai bản ghi. |
| FT-12 | Chỉ có một Transfer ID và một journal ghi Nợ | Tổng ghi Nợ bằng số tiền nghĩa vụ; không ghi Nợ theo số request. |
| FT-13 | Có hai journal ghi Nợ nhưng một settlement | Phát hiện ghi Nợ trùng; điều chỉnh phần thừa sau khi xác minh không còn lệnh thứ hai có thể quyết toán. |
| FT-14 | Có hai settlement và hai lần ghi Có cho cùng nghĩa vụ | Mở điều tra thanh toán kép; thực hiện recall/return theo quy trình, không chỉ sửa số dư nội bộ. |
| FT-15 | Lệnh timeout sau khi đã gửi sang clearing | Giữ pending/unknown; tra cứu mã gốc, không tạo lệnh mới. |
| FT-16 | Đối tác xác nhận lệnh gốc đã settled | Cập nhật giao dịch gốc; không gửi lại hoặc ghi Nợ lần hai. |
| FT-17 | Đối tác xác nhận lệnh gốc bị return | Tạo trạng thái và bút toán return liên kết giao dịch gốc. |
| FT-18 | Hold 240 triệu trên tài khoản có 500 triệu | Số dư sổ cái 500 triệu; hold 240 triệu; số dư khả dụng 260 triệu. |
| FT-19 | Hold được chuyển thành ghi Nợ 240 triệu | Số dư sổ cái còn 260 triệu; hold được tiêu thụ; khả dụng không giảm hai lần. |
| FT-20 | Clearing quyết toán sau khi khách hàng đã bị ghi Nợ | Tất toán clearing/Nostro; không ghi Nợ tiền gửi khách hàng thêm lần nữa. |
| FT-21 | Retry lần hai cùng khóa sau khi giao dịch settled | Số dư sổ cái và khả dụng không thay đổi. |
| FT-22 | Một hold trùng được giải phóng | Khả dụng tăng đúng phần hold thừa; journal và Transfer ID gốc không đổi. |
| FT-23 | Điều chỉnh một journal ghi Nợ trùng | Có correction ID, tham chiếu journal gốc, người lập/duyệt và bút toán cân bằng. |
| FT-24 | Phát hiện thanh toán kép đã ra khỏi ngân hàng | Có hồ sơ recall/return, mã tham chiếu đối tác, số tiền thu hồi và trạng thái khoản phải thu. |
| FT-25 | Cuối ngày đối soát INV-884 | Hai request nhưng một nghĩa vụ, một Transfer ID, một lần ghi Nợ, một settlement và một lần ghi Có người thụ hưởng. |
| FT-26 | Truy vấn trạng thái lặp nhiều lần | Chỉ đọc trạng thái gốc; không tạo side effect ghi sổ, giữ tiền hoặc gửi thanh toán. |
| FT-27 | Một request mới cho INV-885 cùng người nhận/số tiền nhưng chỉ thị riêng | Xử lý như nghĩa vụ độc lập nếu có chứng từ và phê duyệt mới. |
| FT-28 | Hai request đến đồng thời với cùng khóa và payload | Chỉ một giao dịch được tạo; request còn lại nhận kết quả của giao dịch đã tạo. |
| FT-29 | Hai request cùng khóa đến đồng thời nhưng payload khác nhau | Một payload được tiếp nhận theo quy tắc; payload xung đột bị từ chối, không tạo hai giao dịch. |
| FT-30 | Đối soát có số request nhiều hơn số transfer | Báo cáo phân biệt request retry với giao dịch thanh toán; không coi chênh lệch số lượng là thiếu/thừa tiền nếu các lớp khác khớp. |

## 13. Kết luận nghiệp vụ

Trong hồ sơ INV-884, hai lần gửi yêu cầu là hai lần truyền cùng một chỉ thị. Khóa chống gửi trùng, nội dung giống nhau, cùng nghĩa vụ, cùng Transfer ID, một hold, một journal ghi Nợ, một settlement và một lần ghi Có chứng minh chỉ có một nghĩa vụ thanh toán được thực hiện.

Ngân hàng phải lưu cả hai request để truy vết nhưng chỉ ghi nhận một giao dịch thanh toán. Nếu có thêm một chỉ thị cho nghĩa vụ khác như INV-885, với mã riêng và phê duyệt hợp lệ, giao dịch đó được xử lý độc lập dù số tiền và người nhận giống nhau. Đối soát cuối cùng phải nối được từ nghĩa vụ đến chỉ thị, transfer, hold, journal, clearing và kết quả ghi Có của người thụ hưởng.
