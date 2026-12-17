# Đọc một hồ sơ giao dịch cùng chứng từ và biến động số dư

Trong nghiệp vụ ngân hàng, một giao dịch chỉ được hiểu đúng khi có thể nối được **chỉ thị của khách hàng**, **quyền thực hiện**, **bút toán ghi sổ** và **biến động trên tài khoản**. Trạng thái hiển thị trên kênh giao dịch hay một biên nhận riêng lẻ chưa đủ để kết luận tiền đã được ghi nợ, người thụ hưởng đã nhận tiền hoặc giao dịch đã quyết toán.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, trong phạm vi phân tích nghiệp vụ ngân hàng từ mở tài khoản, tiền gửi và tín dụng đến chuyển tiền, ghi sổ và đối soát cuối ngày. Trọng tâm là xác định từng giao dịch tác động thế nào đến số dư, hạn mức và quyền phê duyệt; dùng hồ sơ, chứng từ và bút toán để giải thích kết quả, ngoại lệ và tiêu chí nghiệm thu.

## 1. Hồ sơ giao dịch cho biết điều gì?

Hồ sơ giao dịch là tập hợp bằng chứng cho phép lần theo một chỉ thị từ lúc khách hàng tạo lệnh đến khi ngân hàng ghi sổ, chuyển tiền và xác nhận kết quả. Một hồ sơ đầy đủ thường có các nhóm thông tin sau:

| Nhóm thông tin hoặc chứng từ | Cần xác minh điều gì? | Giới hạn khi sử dụng |
|---|---|---|
| Lệnh gốc của khách hàng | Tài khoản nguồn, người thụ hưởng, số tiền, loại tiền, nội dung, phí, thời điểm và ngày hiệu lực | Bản nháp hoặc màn hình nhập liệu chưa chứng minh lệnh đã được gửi và chấp thuận |
| Bằng chứng xác thực và ủy quyền | Ai tạo lệnh, ai xác thực, ai phê duyệt; phương thức xác thực có gắn với đúng lệnh và đúng số tiền hay không | Đăng nhập thành công không đồng nghĩa người dùng có quyền duyệt mọi giao dịch |
| Kết quả kiểm tra tài khoản, số dư và hạn mức | Tài khoản có được phép giao dịch; số dư khả dụng có đủ; hạn mức đơn lẻ và hạn mức cộng dồn còn lại bao nhiêu | Kết quả kiểm tra tại thời điểm tạo lệnh có thể thay đổi trước lúc ghi sổ nếu tài khoản có giao dịch đồng thời |
| Dấu vết xử lý lệnh | Mã lệnh nghiệp vụ, mã lần gửi, khóa chống gửi trùng, mã giao dịch lõi, thời điểm và các lần đổi trạng thái | Một lần gửi yêu cầu không nhất thiết tương ứng với một lệnh nghiệp vụ mới |
| Chứng từ ghi sổ | Mã bút toán, tài khoản Nợ/Có, số tiền, loại tiền, ngày hạch toán, ngày giá trị và trạng thái ghi sổ | Biên nhận tiếp nhận lệnh không thay thế được bằng chứng bút toán đã được ghi nhận |
| Biên nhận và thông báo cho khách hàng | Ngân hàng đã tiếp nhận, đang xử lý hay đã hoàn tất; mã tham chiếu để tra cứu | Cần đọc đúng nội dung trạng thái; chữ “thành công” trên một kênh có thể chỉ có nghĩa là yêu cầu đã được tiếp nhận |
| Sao kê và chứng từ của hệ thống thanh toán | Tài khoản đã bị ghi Nợ hay chưa; ngân hàng nhận hoặc hệ thống thanh toán đã xác nhận gì | Với chuyển tiền liên ngân hàng, ghi Nợ tài khoản nguồn và quyết toán liên ngân hàng có thể xảy ra ở các thời điểm khác nhau |
| Kết quả đối soát | Lệnh, bút toán, thông tin từ hệ thống thanh toán và số liệu kế toán có khớp nhau không | Một giao dịch chưa có kết quả cuối cùng phải được theo dõi như một ngoại lệ, không tự suy ra thành công hoặc thất bại |

Không có một chứng từ đơn lẻ nào chứng minh toàn bộ vòng đời giao dịch. Ví dụ, biên nhận có thể chứng minh ngân hàng đã nhận lệnh; bút toán chứng minh số tiền đã được ghi sổ trên tài khoản; xác nhận của hệ thống thanh toán hoặc ngân hàng nhận cung cấp bằng chứng về bước chuyển tiền bên ngoài. Khi kết luận, cần chỉ rõ bằng chứng nào hỗ trợ cho từng trạng thái.

### Các mã định danh không có cùng ý nghĩa

Khi đọc hồ sơ, cần phân biệt các mã thường xuất hiện:

| Mã | Ý nghĩa nghiệp vụ | Cách dùng khi tra soát |
|---|---|---|
| Mã lệnh nghiệp vụ (order ID) | Định danh chỉ thị chuyển tiền mà khách hàng đã tạo | Xác định một ý định giao dịch cần được xử lý một lần |
| Mã lần gửi (request/attempt ID) | Định danh một lần kênh hoặc ứng dụng gửi yêu cầu | Nhận biết việc gửi lại, gửi tiếp hoặc yêu cầu tra cứu |
| Khóa chống gửi trùng (idempotency key) | Khóa ổn định gắn với cùng một lệnh nghiệp vụ qua các lần gửi lại | Nhận diện lần gửi lại của cùng lệnh và ngăn phát sinh bút toán lần thứ hai |
| Mã giao dịch lõi (transaction ID) | Định danh giao dịch được hệ thống ngân hàng tiếp nhận và xử lý | Nối trạng thái nghiệp vụ với kết quả xử lý trong ngân hàng |
| Mã bút toán (journal ID) | Định danh chứng từ ghi sổ | Kiểm tra số tiền thực sự được ghi Nợ/Có |
| Mã tham chiếu hệ thống thanh toán | Định danh giao dịch trên mạng thanh toán hoặc ngân hàng đối tác | Đối chiếu việc gửi, nhận, quyết toán hoặc hoàn trả |

Các mã này có thể liên kết với nhau nhưng không được dùng thay thế cho nhau. Một lệnh có thể có nhiều mã lần gửi, trong khi chỉ có một giao dịch lõi và một bộ bút toán hợp lệ. Một giao dịch chuyển tiền ra ngoài cũng có thể có thêm mã tham chiếu của mạng thanh toán.

## 2. Đọc trạng thái cùng với bằng chứng ghi sổ

Tên trạng thái cụ thể tùy ngân hàng và sản phẩm, nhưng ý nghĩa nghiệp vụ thường có thể phân thành các giai đoạn sau:

| Giai đoạn | Ý nghĩa | Tác động thường gặp đến tài khoản nguồn |
|---|---|---|
| Đã tiếp nhận | Ngân hàng đã nhận được yêu cầu và cấp mã tra cứu | Chưa chắc đã giữ tiền hoặc ghi Nợ |
| Đã kiểm tra | Lệnh vượt qua các kiểm tra về cấu trúc, tài khoản, người thụ hưởng và điều kiện sản phẩm | Có thể chưa có thay đổi số dư |
| Đã xác thực/phê duyệt | Người thực hiện có quyền và lệnh đã đủ phê duyệt theo quy định | Có thể chuyển sang bước giữ tiền |
| Đã giữ tiền | Ngân hàng dành trước một khoản cho lệnh đang xử lý | Số dư khả dụng giảm; số dư sổ cái thường chưa đổi |
| Đã ghi sổ | Bút toán Nợ/Có đã được ghi nhận | Số dư sổ cái thay đổi; khoản giữ tiền tương ứng được giải tỏa |
| Đã gửi/đang chờ quyết toán | Lệnh đã được chuyển đến hệ thống thanh toán hoặc ngân hàng đối tác | Có thể đã ghi Nợ tài khoản nguồn nhưng kết quả phía nhận còn chờ xác nhận |
| Đã hoàn tất | Các điều kiện hoàn tất theo sản phẩm và kênh thanh toán đã được thỏa mãn | Kết quả cuối cùng phải khớp với bút toán và bằng chứng thanh toán |
| Bị từ chối/hủy | Lệnh không được thực hiện hoặc đã được hủy hợp lệ | Khoản giữ tiền và phần hạn mức đã dành trước phải được giải tỏa theo quy tắc |
| Đảo/hoàn trả | Một bút toán đã ghi trước đó được xử lý bằng giao dịch bù trừ hoặc khoản tiền được trả lại | Phát sinh bút toán mới; lịch sử ban đầu vẫn phải được giữ để tra soát |
| Chưa rõ kết quả | Chưa đủ bằng chứng để xác định giao dịch đã được thực hiện hay chưa | Phải tra cứu và đối soát; không được tự coi là thất bại để tạo lệnh mới |

**Đã tiếp nhận**, **đã ghi sổ** và **đã quyết toán** là ba kết luận khác nhau. Với chuyển tiền nội bộ, việc ghi sổ tài khoản nguồn và tài khoản nhận có thể hoàn tất trong cùng quy trình. Với chuyển tiền liên ngân hàng, ngân hàng có thể ghi Nợ tài khoản nguồn trước khi nhận được xác nhận quyết toán cuối cùng từ hệ thống thanh toán. Hồ sơ phải thể hiện rõ sản phẩm đang dùng định nghĩa “hoàn tất” ở bước nào.

Ngày giao dịch, ngày hạch toán và ngày giá trị cũng có thể khác nhau. Ngày giao dịch phản ánh thời điểm khách hàng tạo hoặc thực hiện lệnh; ngày hạch toán phản ánh ngày bút toán được ghi vào sổ; ngày giá trị dùng cho việc tính lãi hoặc quyền lợi liên quan theo quy định sản phẩm. Không nên suy ra ngày giá trị chỉ từ dấu thời gian trên biên nhận.

## 3. Đọc bút toán và tính biến động số dư

### Số dư sổ cái và số dư khả dụng

Đối với tài khoản tiền gửi thanh toán, cần phân biệt:

- **Số dư sổ cái**: số dư được hình thành từ các bút toán đã ghi sổ.
- **Số dư khả dụng**: số tiền khách hàng có thể sử dụng tại thời điểm tra cứu, sau khi tính các khoản giữ tiền, phong tỏa hoặc hạn chế sử dụng và phần thấu chi còn được phép sử dụng nếu sản phẩm có hỗ trợ.

Một cách biểu diễn phổ biến là:

**Số dư khả dụng = Số dư sổ cái − Khoản giữ tiền − Khoản bị hạn chế + Hạn mức thấu chi còn khả dụng.**

Đây là công thức khái quát. Quy tắc của từng sản phẩm phải xác định rõ khoản tiền nào được tính, thời điểm cập nhật và cách xử lý giao dịch đang chờ. Ví dụ, một khoản tiền chuyển đến chưa được xác nhận có thể chưa được tính vào số dư khả dụng.

Khi ngân hàng giữ tiền cho một lệnh chuyển khoản, số dư khả dụng giảm nhưng số dư sổ cái có thể chưa đổi. Khi lệnh được ghi sổ, ngân hàng ghi Nợ tài khoản nguồn và giải tỏa khoản giữ tương ứng. Không được vừa trừ khoản giữ vừa trừ lại cùng khoản tiền như hai lần giảm khả dụng.

### Bút toán nhìn từ sổ sách ngân hàng

Trong kế toán ngân hàng, tiền gửi của khách hàng là một khoản nợ phải trả của ngân hàng. Vì vậy, khi khách hàng chuyển tiền đi, tài khoản tiền gửi của khách hàng được ghi **Nợ** trên sổ sách ngân hàng; khi người thụ hưởng nhận tiền vào tài khoản tiền gửi, tài khoản tiền gửi của người thụ hưởng được ghi **Có**.

Ví dụ chuyển nội bộ 20.000.000 VND từ tài khoản A sang tài khoản B, phí 5.000 VND:

| Bút toán | Tài khoản kế toán | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| Ghi nhận tiền chuyển | Tiền gửi khách hàng A | 20.000.000 |  |
| Ghi nhận tiền chuyển | Tiền gửi khách hàng B |  | 20.000.000 |
| Thu phí | Tiền gửi khách hàng A | 5.000 |  |
| Thu phí | Thu nhập phí dịch vụ |  | 5.000 |
| **Tổng cộng** |  | **20.005.000** | **20.005.000** |

Tài khoản A giảm tổng cộng 20.005.000 VND; tài khoản B tăng 20.000.000 VND; ngân hàng ghi nhận 5.000 VND doanh thu phí. Tổng Nợ bằng tổng Có trong cùng loại tiền. Trên sao kê khách hàng, ngân hàng có thể hiển thị một dòng tổng tiền hoặc tách dòng tiền chuyển và dòng phí; cách trình bày phải nhất quán với chứng từ ghi sổ và biểu phí đã công bố.

Với chuyển tiền liên ngân hàng, bút toán ở ngân hàng gửi thường ghi Nợ tiền gửi khách hàng và ghi Có khoản phải trả thanh toán/clearing tương ứng. Khi quyết toán, khoản phải trả được tất toán theo dòng tiền thực tế. Cách hạch toán chi tiết phụ thuộc hệ thống thanh toán, thỏa thuận và quy định kế toán áp dụng; hồ sơ cần nối được mã lệnh với tài khoản trung gian và chứng từ quyết toán.

### Những quy tắc phải giữ

1. Mỗi bộ bút toán đã ghi sổ phải cân bằng Nợ/Có theo từng loại tiền và theo quy tắc hạch toán áp dụng.
2. Tổng số tiền ghi Nợ tài khoản khách hàng phải khớp với tiền gốc, phí và các khoản thu hợp lệ đã được thông báo.
3. Một khoản giữ tiền phải được giải tỏa, chuyển thành ghi sổ hoặc xử lý theo trạng thái cuối cùng; không được tồn tại vô thời hạn mà không có chủ sở hữu xử lý.
4. Không xóa bút toán đã ghi sổ để sửa lịch sử. Nếu giao dịch cần đảo hoặc hoàn trả, phải có bút toán đối ứng và chứng từ liên quan.
5. Số dư sau giao dịch phải được tính từ số dư trước giao dịch cùng toàn bộ bút toán và khoản giữ có hiệu lực, không chỉ từ trạng thái trên màn hình.

## 4. Ví dụ đọc một hồ sơ chuyển tiền

Các số liệu dưới đây là dữ liệu minh họa, dùng VND và giả định tài khoản không có thấu chi hoặc khoản phong tỏa khác.

**Thông tin lệnh**

| Trường | Giá trị minh họa |
|---|---|
| Tài khoản nguồn | A |
| Tài khoản thụ hưởng | B |
| Số tiền chuyển | 20.000.000 VND |
| Phí | 5.000 VND |
| Tổng tiền tài khoản nguồn phải chịu | 20.005.000 VND |
| Mã lệnh nghiệp vụ | ORD-1001 |
| Khóa chống gửi trùng | IDEM-1001 |
| Mã giao dịch lõi | TX-9001 |
| Mã bút toán | JRN-9001 |
| Số dư sổ cái ban đầu của A | 100.000.000 VND |

Hồ sơ cần có lệnh chuyển tiền của khách hàng, bằng chứng xác thực và phê duyệt, kết quả kiểm tra số dư/hạn mức, dấu vết giữ tiền, chứng từ ghi sổ JRN-9001, sao kê tài khoản A và bằng chứng ghi Có tài khoản B. Nếu đây là chuyển tiền liên ngân hàng, cần thêm mã tham chiếu và kết quả đối chiếu từ hệ thống thanh toán.

| Thời điểm/sự kiện | Số dư sổ cái A | Tiền đang giữ | Số dư khả dụng A | Diễn giải |
|---|---:|---:|---:|---|
| Trước khi tạo lệnh | 100.000.000 | 0 | 100.000.000 | Chưa có giao dịch |
| Lệnh ORD-1001 được giữ tiền | 100.000.000 | 20.005.000 | 79.995.000 | Khả dụng giảm; sổ cái chưa đổi |
| Lệnh ORD-1001 được ghi sổ | 79.995.000 | 0 | 79.995.000 | Ghi Nợ 20.000.000 tiền gốc và 5.000 phí; giải tỏa khoản giữ |
| Khách hàng gửi lại cùng lệnh | 79.995.000 | 0 | 79.995.000 | Trả lại kết quả của ORD-1001; không tạo bút toán mới |

Sau khi đọc hồ sơ, có thể kết luận tài khoản A đã giảm 20.005.000 VND đúng một lần. Mã lệnh ORD-1001, khóa IDEM-1001, giao dịch TX-9001 và bút toán JRN-9001 phải liên kết nhất quán. Lần gửi lại có mã lần gửi mới nhưng phải tham chiếu về cùng lệnh nghiệp vụ và kết quả đã có.

## 5. Phân biệt gửi lại một lệnh với hai lệnh hợp lệ

Đây là quy tắc trọng yếu khi tra soát chuyển tiền. **Một lệnh bị gửi lại do mất phản hồi chỉ được tạo một hiệu ứng tài chính. Hai lệnh độc lập, mỗi lệnh có chỉ thị và phê duyệt hợp lệ, phải được ghi nhận riêng dù cùng trừ tiền trên một tài khoản và có thể có cùng số tiền, người thụ hưởng.**

### Trường hợp A: cùng một lệnh được gửi lại

Khách hàng tạo lệnh ORD-1001, ngân hàng đã ghi sổ nhưng phản hồi về ứng dụng bị gián đoạn. Ứng dụng hoặc kênh gửi lại yêu cầu với cùng mã lệnh và khóa chống gửi trùng. Hồ sơ có thể xuất hiện hai mã lần gửi:

| Dấu vết | Lần gửi đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh nghiệp vụ | ORD-1001 | ORD-1001 |
| Khóa chống gửi trùng | IDEM-1001 | IDEM-1001 |
| Mã lần gửi | REQ-01 | REQ-02 |
| Kết quả xử lý | Đã ghi sổ | Trả lại kết quả đã có |
| Mã giao dịch lõi | TX-9001 | TX-9001 |
| Mã bút toán | JRN-9001 | JRN-9001, không tạo bộ mới |
| Tổng tiền bị ghi Nợ | 20.005.000 VND | Không tăng thêm |

Quy tắc nghiệp vụ:

- Cùng khóa chống gửi trùng và cùng nội dung lệnh đã chuẩn hóa phải trả về cùng kết quả của lệnh gốc.
- Nếu cùng khóa nhưng số tiền, tài khoản nguồn, người thụ hưởng hoặc nội dung trọng yếu bị thay đổi, ngân hàng phải từ chối do xung đột dữ liệu hoặc yêu cầu tra cứu lệnh gốc; không âm thầm biến yêu cầu thành lệnh mới.
- Lần gửi lại có thể dùng mã lần gửi khác, nhưng không được tạo thêm mã giao dịch ghi sổ hoặc bộ bút toán tài chính cho cùng lệnh.
- Nếu lần gửi đầu chưa rõ kết quả, lần gửi sau phải tra cứu hoặc tiếp tục xử lý theo đúng mã lệnh và khóa ban đầu.

### Trường hợp B: hai lệnh hợp lệ cùng trừ tiền

Sau ORD-1001, khách hàng chủ động tạo một lệnh mới ORD-1002 để chuyển tiếp 20.000.000 VND cho cùng người thụ hưởng. Lệnh mới có chỉ thị riêng, được xác thực/phê duyệt riêng, có khóa chống gửi trùng riêng và vượt qua kiểm tra số dư, hạn mức. Đây là giao dịch thứ hai hợp lệ.

| Thuộc tính | Lệnh thứ nhất | Lệnh thứ hai |
|---|---|---|
| Mã lệnh nghiệp vụ | ORD-1001 | ORD-1002 |
| Khóa chống gửi trùng | IDEM-1001 | IDEM-1002 |
| Chỉ thị của khách hàng | Chỉ thị thứ nhất | Chỉ thị thứ hai độc lập |
| Bằng chứng xác thực/phê duyệt | Gắn với ORD-1001 | Gắn với ORD-1002 |
| Mã giao dịch lõi | TX-9001 | TX-9002 |
| Mã bút toán | JRN-9001 | JRN-9002 |
| Tổng tiền ghi Nợ | 20.005.000 VND | 20.005.000 VND |

Diễn biến số dư:

| Thời điểm/sự kiện | Số dư sổ cái A | Tiền đang giữ | Số dư khả dụng A |
|---|---:|---:|---:|
| Sau khi ORD-1001 đã ghi sổ | 79.995.000 | 0 | 79.995.000 |
| ORD-1002 được giữ tiền | 79.995.000 | 20.005.000 | 59.990.000 |
| ORD-1002 được ghi sổ | 59.990.000 | 0 | 59.990.000 |

Sau hai lệnh hợp lệ, tài khoản A giảm tổng cộng 40.010.000 VND, còn 59.990.000 VND. Có hai giao dịch lõi và hai bộ bút toán, mỗi bộ cân bằng độc lập.

### Không dùng số tiền và thời gian làm khóa chống trùng

Hai lệnh cùng tài khoản nguồn, cùng người thụ hưởng, cùng số tiền và được tạo gần nhau vẫn có thể là hai chỉ thị hợp lệ. Vì vậy, không được tự động gộp lệnh chỉ dựa trên tổ hợp tài khoản, người thụ hưởng, số tiền hoặc khoảng thời gian.

Ngược lại, chỉ có hai mã lệnh khác nhau cũng chưa đủ để kết luận khách hàng đã chủ động yêu cầu hai giao dịch. Cần đối chiếu chỉ thị gốc, lần xác nhận của khách hàng, dấu vết xác thực/phê duyệt và quan hệ giữa mã lệnh với các lần gửi. Nếu kênh tạo mã lệnh mới mỗi lần người dùng bấm lại sau khi mất phản hồi, hồ sơ có thể biểu hiện hai mã nhưng thực chất chỉ có một ý định giao dịch. Trường hợp thiếu bằng chứng phải được tra soát, không tự kết luận theo suy đoán.

## 6. Hạn mức, số dư và quyền phê duyệt

Một lệnh đủ tiền vẫn có thể không được thực hiện nếu vượt hạn mức hoặc người tạo lệnh không có quyền phê duyệt. Khi đọc hồ sơ, cần đối chiếu ít nhất các quy tắc sau:

| Quy tắc | Câu hỏi nghiệp vụ cần trả lời |
|---|---|
| Hạn mức mỗi giao dịch | Mức tối đa áp dụng theo loại tài khoản, khách hàng, kênh, loại giao dịch và loại tiền là bao nhiêu? |
| Hạn mức ngày/kỳ | Cộng dồn theo ngày lịch, ngày làm việc hay cửa sổ thời gian nào; múi giờ nào được dùng? |
| Cách tính hạn mức | Hạn mức tính trên tiền gốc hay tổng tiền gốc cộng phí; giao dịch đang chờ có chiếm hạn mức không? |
| Dành trước hạn mức | Khi lệnh được tiếp nhận hoặc giữ tiền, hạn mức còn lại có bị giảm tạm thời không? |
| Giải tỏa hạn mức | Khi lệnh bị từ chối, hủy hoặc hết hiệu lực, phần hạn mức đã dành được trả lại khi nào? |
| Quyền tạo và duyệt | Người dùng được tạo lệnh, tự duyệt hay phải có người duyệt khác? |
| Ngưỡng phê duyệt | Số tiền, loại người thụ hưởng hoặc loại giao dịch nào yêu cầu một hay nhiều cấp phê duyệt? |
| Trạng thái tài khoản | Tài khoản đang hoạt động, bị hạn chế, phong tỏa, đóng hoặc có điều kiện đặc biệt nào ảnh hưởng đến lệnh? |

Với khách hàng doanh nghiệp, hồ sơ phải thể hiện đúng vai trò của người lập lệnh và người duyệt theo giấy ủy quyền hoặc ma trận thẩm quyền còn hiệu lực. Không được coi việc người lập lệnh đăng nhập thành công là bằng chứng đã đủ phê duyệt. Nếu lệnh cần hai người duyệt, phải kiểm tra đủ số lượng, đúng vai trò, đúng ngưỡng và đúng nội dung lệnh được duyệt.

Hạn mức cộng dồn cần được kiểm soát cùng thời điểm giữ tiền và ghi sổ. Ví dụ, nếu hạn mức còn lại là 30.000.000 VND, hai lệnh độc lập mỗi lệnh 20.000.000 VND không thể cùng được chấp nhận chỉ vì mỗi lệnh riêng lẻ nhỏ hơn hạn mức còn lại ban đầu. Khi lệnh thứ nhất đã dành hoặc tiêu thụ hạn mức, lệnh thứ hai phải được đánh giá trên phần hạn mức còn lại theo quy định sản phẩm.

## 7. Ngoại lệ và cách xử lý

| Ngoại lệ | Dấu hiệu trong hồ sơ | Cách xử lý nghiệp vụ cần thể hiện |
|---|---|---|
| Không đủ số dư khả dụng | Lệnh hợp lệ về thông tin nhưng số dư khả dụng thấp hơn tổng tiền phải trả | Từ chối hoặc yêu cầu khách hàng bổ sung tiền; không ghi Nợ một phần nếu sản phẩm không cho phép |
| Vượt hạn mức | Số dư đủ nhưng hạn mức đơn lẻ/cộng dồn không đáp ứng | Từ chối hoặc chuyển đúng cấp phê duyệt nếu quy định cho phép; ghi rõ loại hạn mức bị vượt |
| Thiếu quyền phê duyệt | Người tạo/duyệt không đúng vai trò hoặc thiếu cấp duyệt | Không ghi sổ; giữ dấu vết người tạo và trạng thái chờ/từ chối theo chính sách |
| Tài khoản bị hạn chế | Tài khoản nguồn hoặc tài khoản thụ hưởng có trạng thái không cho phép giao dịch | Áp dụng đúng quy tắc theo loại hạn chế; không bỏ qua chỉ vì số dư đủ |
| Người thụ hưởng không hợp lệ | Sai thông tin định tuyến, tài khoản đóng hoặc ngân hàng nhận từ chối | Trả trạng thái và lý do phù hợp; xác định tiền đã bị ghi Nợ hay mới chỉ bị giữ |
| Gửi lại cùng lệnh | Nhiều lần gửi có cùng khóa chống gửi trùng và cùng dữ liệu | Trả lại trạng thái của lệnh gốc; bảo đảm chỉ có một hiệu ứng tài chính |
| Cùng khóa nhưng khác nội dung | Khóa giống nhau nhưng tài khoản, số tiền hoặc người thụ hưởng khác | Từ chối do xung đột và yêu cầu tra cứu; không ghi sổ theo nội dung mới |
| Hết thời gian chờ, chưa rõ kết quả | Kênh không nhận được phản hồi cuối cùng; trạng thái ở ngân hàng hoặc hệ thống thanh toán chưa xác định | Đánh dấu chưa rõ kết quả, tra cứu theo mã gốc và đối soát; không tạo lệnh mới với khóa mới để thử lại |
| Đã ghi Nợ nhưng bị từ chối/hoàn trả sau đó | Sao kê có bút toán ghi Nợ, sau đó có thông báo từ chối hoặc trả tiền | Xác định thời điểm và căn cứ hoàn trả; ghi bút toán bù trừ khi đủ điều kiện, giữ liên kết với giao dịch gốc |
| Bút toán không cân bằng hoặc thiếu đối ứng | Tổng Nợ/Có không bằng nhau hoặc thiếu tài khoản đối ứng | Đưa vào luồng xử lý sai lệch kế toán; không xác nhận hoàn tất chỉ dựa trên trạng thái kênh |

### Giao dịch chưa rõ kết quả

Đây là tình huống cần xử lý cẩn trọng nhất. Ví dụ, ngân hàng đã gửi lệnh sang hệ thống thanh toán nhưng kết nối bị gián đoạn trước khi nhận được phản hồi. Không thể kết luận lệnh thất bại chỉ vì kênh không nhận được phản hồi; hệ thống thanh toán có thể đã nhận và xử lý lệnh.

Quy tắc xử lý cần có các bước nghiệp vụ rõ ràng:

1. Giữ nguyên mã lệnh nghiệp vụ và khóa chống gửi trùng ban đầu để tra cứu.
2. Đánh dấu trạng thái chưa rõ kết quả, lưu thời điểm gửi, mã tham chiếu, số tiền, loại tiền, tài khoản nguồn và người thụ hưởng.
3. Tra cứu trạng thái tại ngân hàng lõi và hệ thống thanh toán/đối tác bằng mã tham chiếu phù hợp.
4. Đối chiếu xem đã có bút toán ghi Nợ, bút toán đối ứng, xác nhận nhận tiền hoặc quyết toán hay chưa.
5. Nếu đã thực hiện, cập nhật kết quả cho đúng lệnh và trả lại cùng kết quả cho mọi lần gửi lại.
6. Nếu có bằng chứng lệnh chưa được thực hiện và quy tắc của kênh cho phép gửi tiếp, tiếp tục bằng mã lệnh/khóa ban đầu. Không tạo một lệnh nghiệp vụ mới chỉ để thử lại.
7. Nếu chưa thể xác định trong thời hạn quy định, chuyển vào danh sách ngoại lệ có người hoặc bộ phận chịu trách nhiệm, thời hạn xử lý và dấu vết cập nhật.

Khoản tiền bị giữ hoặc đã ghi Nợ phải được xử lý theo trạng thái thực tế và chính sách của sản phẩm. Không giải tỏa tiền quá sớm khi lệnh có thể đã được thanh toán; cũng không giữ tiền vô thời hạn mà không có thời hạn tra soát và cơ chế thông báo. Khi cần hoàn trả, phải có căn cứ và bút toán tương ứng.

## 8. Đối soát cuối ngày

Đối soát cuối ngày cần nối tối thiểu ba lớp dữ liệu:

1. **Lệnh nghiệp vụ**: khách hàng đã yêu cầu gì, số tiền/loại tiền nào, lệnh thuộc trạng thái nào và có đủ phê duyệt không.
2. **Sổ cái ngân hàng**: giao dịch lõi và các bút toán Nợ/Có đã ghi nhận ra sao, số dư tài khoản thay đổi thế nào.
3. **Hệ thống thanh toán hoặc đối tác**: lệnh đã được gửi, chấp nhận, quyết toán, từ chối hay hoàn trả; mã tham chiếu và số tiền có khớp không.

Đối với chuyển tiền nội bộ, trọng tâm là đối chiếu lệnh, bút toán tài khoản nguồn, bút toán tài khoản nhận, phí và số dư hai tài khoản. Đối với chuyển tiền liên ngân hàng, cần đối chiếu thêm tài khoản thanh toán/clearing, báo cáo của hệ thống thanh toán, chứng từ quyết toán và các khoản đang treo.

Các dạng sai lệch thường gặp:

| Sai lệch | Điều cần xác minh |
|---|---|
| Có lệnh nhưng không có bút toán | Lệnh còn chờ, bị từ chối, bị bỏ sót hay bút toán chưa được ghi nhận? |
| Có bút toán nhưng không tìm thấy lệnh | Bút toán thuộc giao dịch nào; có sai mã liên kết hoặc hạch toán ngoài luồng không? |
| Một lệnh có nhiều bộ bút toán giống nhau | Có gửi trùng gây ghi Nợ hai lần hay đây là nhiều lệnh độc lập? |
| Đã ghi Nợ nhưng thiếu đối ứng | Tiền đang nằm ở tài khoản trung gian, đang chờ quyết toán hay có lỗi hạch toán? |
| Hệ thống thanh toán báo thành công nhưng sổ cái chưa ghi | Giao dịch đã đến bước nào; có cần ghi nhận theo quy trình phục hồi và kiểm soát kế toán không? |
| Số tiền hoặc loại tiền không khớp | Sai lệch do phí, quy đổi, làm tròn, ngày giá trị hay lỗi dữ liệu? |
| Trạng thái nội bộ khác trạng thái đối tác | Nguồn nào đang có bằng chứng cuối cùng; cần cập nhật trạng thái và lưu dấu vết nào? |

Mỗi sai lệch cần có mã tra soát, số tiền, loại tiền, mã lệnh, mã giao dịch, mã bút toán, mã tham chiếu đối tác, thời điểm phát hiện, trạng thái xử lý và đơn vị chịu trách nhiệm. Khoản chưa xác định được đối ứng phải được theo dõi trong tài khoản chờ/treo phù hợp với quy định kế toán. Không tự điều chỉnh số dư khách hàng hoặc xóa bút toán chỉ để làm cho báo cáo khớp.

Một giao dịch có thể còn chờ quyết toán sau thời điểm khóa sổ trong ngày. Khi đó, báo cáo phải phân biệt rõ giao dịch đã ghi sổ nhưng chờ đối tác, giao dịch chưa ghi sổ nhưng đang được giữ tiền và giao dịch chưa rõ kết quả. Các khoản này cần được chuyển tiếp sang kỳ đối soát tiếp theo cùng thời hạn xử lý; không ép mọi trạng thái về thành công hoặc thất bại chỉ vì kết thúc ngày.

## 9. Yêu cầu khi tải giao dịch cao

Khi số lượng lệnh tăng mạnh, yêu cầu nghiệp vụ cần bảo vệ đồng thời tốc độ phản hồi và tính đúng của tiền. Một phản hồi nhanh nhưng ghi Nợ trùng, vượt số dư hoặc mất dấu giao dịch chưa rõ kết quả là không đạt yêu cầu.

### Độ trễ phải được định nghĩa theo từng mốc

Không nên dùng một con số “thời gian xử lý” cho toàn bộ vòng đời chuyển tiền. Cần tách:

- **Độ trễ tiếp nhận**: từ khi khách hàng xác nhận gửi lệnh đến khi ngân hàng trả mã tiếp nhận và trạng thái có thể tra cứu.
- **Độ trễ quyết định nghiệp vụ**: thời gian kiểm tra tài khoản, số dư, hạn mức, quyền phê duyệt và đưa ra kết quả chấp nhận/từ chối.
- **Độ trễ ghi sổ**: thời gian từ khi lệnh đủ điều kiện đến khi bút toán và số dư được cập nhật.
- **Độ trễ hoàn tất thanh toán**: thời gian chờ hệ thống thanh toán hoặc ngân hàng nhận xác nhận cuối cùng.

Với mỗi kênh và loại chuyển tiền, cần thống nhất ngưỡng P95/P99 cho phản hồi tiếp nhận, quyết định và ghi sổ; đồng thời xác định thời hạn cuối cùng cho trạng thái thanh toán. Ví dụ minh họa để thảo luận yêu cầu: phản hồi tiếp nhận có P95 không quá 2 giây và P99 không quá 5 giây ở tải đỉnh đã thỏa thuận. Đây không phải chuẩn chung cho mọi ngân hàng; ngưỡng chính thức phải theo SLA của sản phẩm, kênh và mạng thanh toán. Với chuyển tiền liên ngân hàng bất đồng bộ, thời hạn hoàn tất phải theo cam kết của kênh thanh toán và được đo riêng với thời gian phản hồi tiếp nhận.

### Tính đúng của số dư trong giao dịch đồng thời

Giả sử tài khoản có 30.000.000 VND khả dụng và nhận đồng thời hai lệnh độc lập, mỗi lệnh cần ghi Nợ 20.000.000 VND. Nếu cả hai lệnh cùng kiểm tra trên một số dư cũ rồi cùng được chấp nhận, tổng tiền bị giữ hoặc ghi Nợ sẽ vượt số dư. Quy tắc nghiệp vụ phải bảo đảm việc kiểm tra và dành tiền có hiệu lực như một quyết định nhất quán trên tài khoản.

Các điều kiện nghiệm thu ở tải đỉnh gồm:

- Không có hai lệnh cùng sử dụng một phần số dư khả dụng vượt quá số tiền được phép sử dụng hoặc hạn mức thấu chi.
- Mỗi lệnh nghiệp vụ hợp lệ chỉ tạo tối đa một hiệu ứng ghi sổ, kể cả khi có nhiều lần gửi lại đồng thời.
- Hai lệnh độc lập, có đủ chỉ thị và phê duyệt, được xử lý riêng; lệnh này không bị gộp với lệnh kia chỉ vì số tiền và người thụ hưởng giống nhau.
- Tổng số dư, khoản giữ tiền và hạn mức còn lại luôn phản ánh đầy đủ các giao dịch đã được chấp nhận, đang chờ và đã ghi sổ.
- Mỗi bút toán có đủ đối ứng và có thể tra cứu từ mã lệnh; không mất giao dịch trong khi tăng tải hoặc phục hồi sau gián đoạn.
- Kết quả tra cứu và sao kê không hiển thị trạng thái hoàn tất trước khi điều kiện ghi sổ/thanh toán tương ứng được đáp ứng.

### Đối soát khi có tải cao hoặc gián đoạn

Tải cao có thể làm phản hồi đến chậm, khiến khách hàng gửi lại lệnh hoặc khiến một số giao dịch ở trạng thái chưa rõ kết quả. Hồ sơ phải giữ được mã lệnh gốc, khóa chống gửi trùng, mã tham chiếu thanh toán, thời điểm gửi và kết quả tra cứu. Sau khi dịch vụ phục hồi, các giao dịch chưa rõ kết quả phải được đối chiếu với sổ cái và dữ liệu đối tác trước khi quyết định gửi tiếp, giải tỏa tiền hoặc hoàn trả.

Chỉ tiêu tải cần được nghiệm thu cùng số lượng lệnh đồng thời, tốc độ phát sinh lệnh, tỷ lệ gửi lại, tỷ lệ giao dịch chờ và thời gian đối soát tồn đọng. Đạt độ trễ mục tiêu nhưng phát sinh ghi Nợ trùng hoặc sai số dư là không đạt. Tính đúng đắn của số dư và khả năng truy vết phải được duy trì ở cả tải bình thường, tải đỉnh và giai đoạn phục hồi.

## 10. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây có thể dùng để kiểm tra hồ sơ, sao kê và kết quả xử lý của một dịch vụ chuyển tiền. Giá trị độ trễ cụ thể cần được chốt theo SLA của sản phẩm.

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| AC-01 | Khách hàng tạo một lệnh hợp lệ, đủ số dư, hạn mức và phê duyệt | Có một mã lệnh nghiệp vụ, một kết quả xử lý nhất quán và chứng từ tra cứu được |
| AC-02 | Một lệnh được gửi lại nhiều lần với cùng khóa và cùng dữ liệu | Tất cả lần gửi lại trả về cùng kết quả; chỉ có một giao dịch ghi sổ và một hiệu ứng ghi Nợ |
| AC-03 | Một khóa chống gửi trùng được dùng lại với dữ liệu trọng yếu khác | Yêu cầu bị từ chối do xung đột hoặc được chuyển tra cứu; không phát sinh bút toán mới |
| AC-04 | Hai lệnh độc lập có chỉ thị và phê duyệt riêng, cùng tài khoản nguồn và cùng số tiền | Mỗi lệnh có mã nghiệp vụ, giao dịch và bút toán riêng; số dư giảm đúng tổng tiền của cả hai |
| AC-05 | Lệnh có phí | Tổng ghi Nợ khớp tiền gốc cộng phí hợp lệ; phí và tài khoản đối ứng được hạch toán đúng |
| AC-06 | Lệnh được giữ tiền rồi ghi sổ | Số dư khả dụng giảm khi giữ tiền; khi ghi sổ, sổ cái giảm và khoản giữ được giải tỏa, không trừ hai lần |
| AC-07 | Lệnh bị từ chối hoặc hủy trước ghi sổ | Không có bút toán ghi Nợ tiền gốc; khoản giữ tiền và hạn mức dành trước được giải tỏa theo thời hạn quy định |
| AC-08 | Lệnh vượt số dư, hạn mức hoặc thiếu phê duyệt | Lệnh không được ghi sổ; lý do và bằng chứng kiểm tra có thể tra cứu |
| AC-09 | Nhiều lệnh đến đồng thời trên cùng tài khoản | Không chấp nhận tổng tiền vượt số dư khả dụng và hạn mức được phép; kết quả từng lệnh được xác định rõ |
| AC-10 | Ngân hàng mất phản hồi sau khi gửi lệnh ra hệ thống thanh toán | Giao dịch ở trạng thái chưa rõ kết quả; tra cứu bằng mã gốc; không tạo lệnh mới gây thanh toán trùng |
| AC-11 | Giao dịch đã ghi sổ cần đảo hoặc được hoàn trả | Có bút toán bù trừ/hoàn trả với căn cứ và liên kết đến giao dịch gốc; lịch sử ban đầu được giữ |
| AC-12 | Đối soát cuối ngày | Lệnh, bút toán, số dư và dữ liệu thanh toán được khớp hoặc được ghi nhận thành ngoại lệ có người phụ trách và thời hạn |
| AC-13 | Tải đạt mức đỉnh đã thỏa thuận | P95/P99 của từng mốc đáp ứng SLA; không phát sinh ghi Nợ trùng, mất lệnh, sai số dư hoặc mất dấu vết tra soát |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — gửi lại sau khi mất phản hồi**

- Cho tài khoản A có số dư sổ cái và khả dụng 100.000.000 VND.
- Khách hàng tạo ORD-1001, chuyển 20.000.000 VND, phí 5.000 VND. Ngân hàng ghi sổ thành công nhưng phản hồi bị mất.
- Kênh gửi lại ORD-1001 với cùng khóa IDEM-1001.
- Kết quả đạt: tài khoản A chỉ giảm 20.005.000 VND, còn 79.995.000 VND; chỉ có một bộ bút toán JRN-9001; lần gửi lại nhận được kết quả của TX-9001.

**Tình huống 2 — hai chỉ thị độc lập**

- Bắt đầu với tài khoản A có 100.000.000 VND khả dụng.
- Khách hàng tạo ORD-1001 và ORD-1002 như hai chỉ thị riêng, mỗi lệnh chuyển 20.000.000 VND và phí 5.000 VND; cả hai được xác thực, phê duyệt và đáp ứng hạn mức.
- Kết quả đạt: có hai giao dịch lõi và hai bộ bút toán; tổng ghi Nợ là 40.010.000 VND; số dư còn 59.990.000 VND.

**Tình huống 3 — hai lệnh cạnh tranh số dư**

- Tài khoản có 30.000.000 VND khả dụng.
- Hai lệnh độc lập, mỗi lệnh yêu cầu tổng ghi Nợ 20.000.000 VND, được gửi gần như đồng thời.
- Kết quả đạt: ngân hàng chỉ chấp nhận số lệnh mà tổng số tiền được giữ/ghi Nợ không vượt số dư khả dụng và hạn mức hợp lệ. Lệnh còn lại nhận trạng thái từ chối hoặc chờ theo quy tắc sản phẩm; không để số dư khả dụng âm ngoài thỏa thuận thấu chi.

**Tình huống 4 — chưa rõ kết quả ở hệ thống thanh toán**

- Lệnh đã được gửi đi nhưng ngân hàng chưa nhận được phản hồi cuối cùng.
- Khách hàng gửi lại yêu cầu do hết thời gian chờ.
- Kết quả đạt: hệ thống tra cứu theo lệnh gốc và khóa ban đầu, đối chiếu mã tham chiếu với dữ liệu thanh toán và bút toán; không tạo thanh toán thứ hai. Nếu chưa thể xác định, giao dịch tiếp tục nằm trong danh sách ngoại lệ có thời hạn và người chịu trách nhiệm.

## 11. Checklist đọc nhanh một hồ sơ

Khi rà soát một giao dịch cụ thể, hãy lần lượt xác nhận:

1. Lệnh gốc là chỉ thị nào, do ai tạo, vào thời điểm nào, từ tài khoản nào và với số tiền/loại tiền nào?
2. Người tạo và người phê duyệt có đúng quyền; xác thực có gắn với đúng nội dung lệnh không?
3. Tài khoản có đủ điều kiện; số dư khả dụng, khoản giữ và hạn mức tại thời điểm chấp nhận là bao nhiêu?
4. Các mã lệnh, mã lần gửi, khóa chống gửi trùng, mã giao dịch và mã bút toán liên kết với nhau thế nào?
5. Lệnh đang được tiếp nhận, giữ tiền, ghi sổ, chờ quyết toán, hoàn tất hay chưa rõ kết quả?
6. Số dư trước và sau giao dịch có khớp với tiền gốc, phí, khoản giữ và các bút toán không?
7. Nếu có lần gửi lại, đó là cùng một lệnh hay một chỉ thị mới có bằng chứng độc lập?
8. Nếu là chuyển tiền liên ngân hàng, dữ liệu đối tác và chứng từ quyết toán xác nhận điều gì?
9. Nếu còn sai lệch, mã tra soát, đơn vị xử lý, thời hạn và cách cập nhật khách hàng đã được xác định chưa?

Một hồ sơ chỉ có thể được xem là đủ căn cứ khi người rà soát giải thích được **khách hàng đã yêu cầu gì, ai có quyền thực hiện, ngân hàng đã ghi nhận những bút toán nào, số dư thay đổi bao nhiêu và kết quả thanh toán được xác nhận bằng chứng nào**. Đây là cơ sở để phân biệt giao dịch gửi lại với giao dịch độc lập, bảo vệ tính chính xác của số dư và nghiệm thu quy trình chuyển tiền.
