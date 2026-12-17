# Kiểm tra sao kê sau một giao dịch bị hoàn tác

Khi một giao dịch tiền gửi bị hoàn tác, sao kê thường vẫn giữ dòng ghi Có ban đầu và thêm một dòng ghi Nợ hoàn tác có tham chiếu đến giao dịch gốc. Người kiểm tra phải xác định dòng nào là khoản tiền thực sự khách hàng đã nộp, dòng nào là khoản ghi trùng hoặc ghi sai, và bút toán hoàn tác đã triệt tiêu đúng phần sai hay chưa. Không xóa dòng gốc khỏi lịch sử và không kết luận số dư đúng chỉ vì tổng cuối kỳ trông hợp lý.

Bài thực hành này dùng tình huống một khoản nộp tiền mặt 15.000.000 VND bị gửi lại sau timeout, khiến hệ thống ghi Có hai lần dù khách hàng chỉ nộp tiền một lần. Một journal trùng được hoàn tác. Người học sẽ kiểm tra sao kê, số dư chạy, phiếu thu, sổ phụ, GL, tài khoản quỹ/clearing và liên kết audit để xác định số dư cuối đúng. Bài cũng đối chiếu với tình huống hai khoản nộp cùng số tiền nhưng là hai giao dịch hợp lệ độc lập.

Các tài khoản kế toán và số liệu là giả định học tập. Tên tài khoản GL, thời điểm ghi sổ/ngày giá trị, cách tính lãi, quyền hoàn tác và thời hạn xử lý phải theo sản phẩm và chính sách ngân hàng có hiệu lực.

## 1. Mục tiêu kiểm tra

Khi kiểm tra sao kê sau hoàn tác, cần trả lời được:

- Khách hàng đã thực hiện bao nhiêu chỉ thị nộp tiền thực tế?
- Có bao nhiêu phiếu thu/chứng từ nhận tiền và số tiền thực nhận là bao nhiêu?
- Vì sao một giao dịch bị gửi lại hoặc ghi trùng?
- Dòng ghi Có nào đại diện cho khoản tiền thực tế?
- Dòng ghi Có nào bị ghi thừa và đã được hoàn tác bằng mã nào?
- Bút toán hoàn tác có đảo đúng journal gốc, đúng số tiền và đúng tài khoản đối ứng không?
- Số dư đầu, từng biến động và số dư cuối có khớp không?
- Số dư sổ phụ có khớp GL kiểm soát tiền gửi và tài khoản quỹ/clearing không?
- Ngày hạch toán, ngày giá trị và lãi tiền gửi có bị ảnh hưởng không?
- Có hold, phong tỏa, phí hoặc khoản lãi nào cần điều chỉnh riêng không?
- Có bằng chứng cho thấy giao dịch đã được phê duyệt và hoàn tác đúng thẩm quyền không?

Một giao dịch chỉ được coi là hoàn tác đúng khi xác định được giao dịch gốc, lý do, phạm vi số tiền, bút toán đảo và kết quả đối chiếu sau hoàn tác.

## 2. Tình huống thực hành

Khách hàng có tài khoản tiền gửi thanh toán với số dư đầu ngày 80.000.000 VND. Khách hàng nộp tiền mặt 15.000.000 VND tại quầy. Máy trạm của giao dịch viên bị timeout sau khi gửi yêu cầu, nên cùng yêu cầu được gửi lại. Do lỗi xử lý, core banking tạo hai giao dịch ghi Có cho cùng một phiếu thu. Sau khi phát hiện, ngân hàng hoàn tác một giao dịch trùng.

| Dữ kiện | Giá trị |
|---|---|
| Tài khoản khách hàng | 0123-456789 |
| Số dư đầu ngày | 80.000.000 VND |
| Tiền mặt khách hàng nộp thực tế | 15.000.000 VND |
| Phiếu thu | RCP-501 |
| Channel Request ID | REQ-501 |
| Idempotency Key | IDEM-501 |
| Giao dịch ghi Có lần đầu | TX-501A |
| Journal lần đầu | J-501A |
| Giao dịch ghi Có trùng | TX-501B |
| Journal ghi Có trùng | J-501B |
| Giao dịch hoàn tác | REV-501B |
| Journal hoàn tác | J-501B-R |
| Lý do hoàn tác | Ghi Có trùng do cùng yêu cầu được gửi lại sau timeout |
| Số tiền hoàn tác | 15.000.000 VND |

### Dòng thời gian

| Thời điểm | Sự kiện |
|---|---|
| 09:00 | Số dư đầu ngày được xác định là 80.000.000 VND |
| 10:05 | Giao dịch viên nhận tiền mặt 15.000.000 VND và lập phiếu thu RCP-501 |
| 10:05:10 | Kênh gửi REQ-501 với IDEM-501 |
| 10:05:20 | Core banking tạo TX-501A và journal J-501A |
| 10:05:30 | Phản hồi về quầy timeout; trạng thái trên màn hình chưa rõ |
| 10:06 | Kênh gửi lại cùng REQ-501 và IDEM-501 |
| 10:06:05 | Lỗi chống trùng khiến hệ thống tạo TX-501B và journal J-501B |
| 11:10 | Đối soát phát hiện hai dòng ghi Có nhưng chỉ có một phiếu thu |
| 11:15 | Người có thẩm quyền duyệt hoàn tác TX-501B |
| 11:20 | REV-501B và J-501B-R được ghi sổ |

Điểm cần xác minh: hai Transaction ID không tự chứng minh có hai lần nộp tiền. Hồ sơ nguồn cho thấy chỉ có một phiếu thu, một lần nhận tiền mặt và một Idempotency Key được gửi lại.

## 3. Dữ kiện sao kê cần kiểm tra

Giả sử sao kê tài khoản hiển thị các dòng sau theo ngày hạch toán:

| Ngày/giờ | Mã tham chiếu | Diễn giải | Ghi Nợ | Ghi Có | Số dư sau giao dịch |
|---|---|---|---:|---:|---:|
| 01/07 09:00 | OPEN-0107 | Số dư đầu ngày | – | – | 80.000.000 |
| 01/07 10:05 | TX-501A | Nộp tiền mặt RCP-501 | – | 15.000.000 | 95.000.000 |
| 01/07 10:06 | TX-501B | Nộp tiền mặt, cùng yêu cầu REQ-501 | – | 15.000.000 | 110.000.000 |
| 01/07 11:20 | REV-501B | Hoàn tác ghi Có trùng TX-501B | 15.000.000 | – | 95.000.000 |

Sao kê cho thấy tổng ghi Có là 30.000.000 VND, tổng ghi Nợ hoàn tác là 15.000.000 VND. Biến động ròng trong ngày là:

30.000.000 - 15.000.000 = 15.000.000 VND.

Số dư cuối ngày:

80.000.000 + 15.000.000 = 95.000.000 VND.

Đây là kết quả phù hợp với một lần nộp tiền thực tế 15.000.000 VND. Tuy nhiên, phép tính số dư mới là một kiểm tra cần thiết; vẫn phải xác minh giao dịch gốc, journal bị hoàn tác và nguồn tiền.

## 4. Cách đọc từng dòng sao kê

### Dòng TX-501A – khoản nộp thực tế

Kiểm tra:

- Có phiếu thu RCP-501 hợp lệ.
- Giao dịch viên và quầy có quyền nhận tiền.
- Số tiền kiểm đếm là 15.000.000 VND.
- Sổ phụ ghi Có 15.000.000 VND.
- Journal J-501A đã post.
- Tài khoản GL đối ứng phản ánh tiền mặt thực nhận hoặc tài khoản trung gian đúng.

Nếu các bằng chứng khớp, TX-501A là khoản ghi Có giữ lại.

### Dòng TX-501B – khoản ghi Có trùng

Kiểm tra:

- Cùng REQ-501 và IDEM-501 với lần gửi đầu.
- Không có phiếu thu thứ hai.
- Không có lần nhận tiền mặt thứ hai.
- Không có chỉ thị nộp tiền độc lập thứ hai của khách hàng.
- J-501B có cùng nội dung tài chính với J-501A.

Các bằng chứng này cho thấy TX-501B là lần ghi nhận trùng của cùng yêu cầu.

### Dòng REV-501B – bút toán hoàn tác

Kiểm tra:

- REV-501B tham chiếu đúng TX-501B.
- J-501B-R tham chiếu đúng J-501B.
- Số tiền hoàn tác đúng 15.000.000 VND.
- Chiều Nợ/Có ngược với journal bị hoàn tác.
- Không hoàn tác TX-501A là khoản nộp thực tế.
- Journal đã ở trạng thái posted, không chỉ là draft/approved.

Nếu REV-501B tham chiếu nhầm TX-501A, hồ sơ sẽ để lại khoản ghi Có trùng TX-501B và triệt tiêu khoản nộp thật TX-501A. Số dư có thể vẫn bằng 95 triệu nhưng bản chất giao dịch và chứng từ sẽ sai. Vì vậy, kiểm tra tham chiếu quan trọng không kém kiểm tra tổng số.

## 5. Đối chiếu sổ phụ với bút toán GL

Tài khoản tiền gửi của khách hàng thường là nợ phải trả của ngân hàng. Khi khách hàng nộp tiền mặt, số dư tiền gửi tăng nên sổ phụ khách hàng ghi Có; ở GL, tiền mặt tăng bên Nợ và nghĩa vụ tiền gửi tăng bên Có.

### Journal J-501A – lần nộp tiền hợp lệ

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền mặt tại quỹ/teller cash | Nợ | 15.000.000 |
| Tiền gửi khách hàng – tài khoản 0123-456789 | Có | 15.000.000 |

### Journal J-501B – lần ghi Có trùng

Nếu hệ thống tạo lại đúng bộ bút toán tiền gửi, journal trùng có thể thể hiện:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền mặt tại quỹ hoặc tài khoản đối ứng gốc | Nợ | 15.000.000 |
| Tiền gửi khách hàng – tài khoản 0123-456789 | Có | 15.000.000 |

Tài khoản đối ứng của J-501B phải lấy từ journal thực tế. Nếu lần ghi trùng đi qua tài khoản chờ/clearing thay vì tiền mặt, không được tự đổi sang tài khoản tiền mặt khi lập hoàn tác.

### Journal J-501B-R – hoàn tác đúng journal trùng

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng – tài khoản 0123-456789 | Nợ | 15.000.000 |
| Tiền mặt tại quỹ hoặc tài khoản đối ứng gốc | Có | 15.000.000 |

J-501B-R phải đảo đúng các dòng của J-501B. Tổng Nợ bằng tổng Có 15.000.000 VND. Sau khi J-501B và J-501B-R triệt tiêu nhau, tác động còn lại là J-501A.

### Kiểm tra GL kiểm soát tiền gửi

Tổng biến động nợ phải trả tiền gửi của tài khoản khách hàng:

- J-501A: Có 15.000.000 VND.
- J-501B: Có 15.000.000 VND.
- J-501B-R: Nợ 15.000.000 VND.
- Biến động ròng: Có 15.000.000 VND.

Tổng sổ phụ và GL control account phải khớp trong cùng phạm vi sản phẩm, đồng tiền, pháp nhân và ngày. Nếu sổ phụ cuối ngày là 95 triệu nhưng GL control account chỉ tăng 0 hoặc tăng 30 triệu, cần điều tra journal thiếu/trùng hoặc sai mapping.

## 6. Đối chiếu tiền mặt và tài khoản quỹ

Đối với nộp tiền mặt, phải xác minh tiền thực nhận tại quầy:

- Phiếu thu RCP-501 có đúng số tiền 15.000.000 VND.
- Nhật ký quỹ ghi nhận tiền vào một lần.
- Bảng kiểm kê/quỹ cuối ca có phần tiền tăng tương ứng.
- Không có phiếu thu thứ hai hoặc chứng từ nhận tiền thứ hai.
- Tài khoản GL tiền mặt/quỹ sau hoàn tác phản ánh đúng tiền thực tế.

Nếu J-501B ghi Nợ tiền mặt lần thứ hai dù không có tiền thực nhận lần hai, J-501B-R phải đảo đúng phần ghi Nợ tiền mặt giả tạo cùng phần ghi Có tiền gửi trùng. Sau hoàn tác, GL tiền mặt chỉ tăng ròng 15 triệu, khớp với tiền thực tế nhận.

Nếu J-501B ghi Nợ một tài khoản clearing hoặc suspense, cần kiểm tra tài khoản đó đã được giải tỏa/đối chiếu chưa. Không dùng bút toán tiền mặt để cân một journal mà đối ứng gốc là clearing.

## 7. Vì sao không xóa dòng ghi Có bị trùng?

Khi một journal đã post, lịch sử kế toán phải giữ được:

- Dòng ghi Có ban đầu.
- Dòng hoàn tác.
- Mã giao dịch và journal gốc.
- Mã giao dịch và journal hoàn tác.
- Lý do, người lập, người duyệt và thời điểm.
- Số dư trước/sau.

Sao kê có thể hiển thị TX-501B với trạng thái “đã hoàn tác” hoặc hiển thị cả dòng ghi Có và dòng ghi Nợ hoàn tác. Cách trình bày phụ thuộc định dạng sao kê, nhưng khách hàng và nhân viên phải hiểu được biến động ròng.

Không xóa TX-501B khỏi lịch sử hoặc sửa số tiền của TX-501B về 0 mà không có bản ghi điều chỉnh. Nếu xóa dấu vết, ngân hàng không thể chứng minh tại sao số dư tạm thời từng tăng lên 110 triệu và ai đã xử lý sai lệch.

## 8. Phân biệt hoàn tác, hủy trước ghi sổ, hoàn tiền và rút tiền

Các thao tác có ý nghĩa khác nhau:

| Thao tác | Khi áp dụng | Dấu vết trên sao kê/sổ |
|---|---|---|
| Hủy trước ghi sổ (void/cancel) | Lệnh chưa tạo bút toán cuối cùng | Có thể không có dòng ghi Có; hold được giải phóng nếu đã tạo |
| Hoàn tác bút toán (reversal) | Journal đã post sai/trùng | Giữ journal gốc và tạo dòng Nợ/Có ngược tham chiếu gốc |
| Hoàn tiền (refund/return) | Tiền được trả lại theo một sự kiện hoàn riêng | Có giao dịch hoàn và bằng chứng tiền thực trả |
| Rút tiền | Khách hàng chủ động sử dụng/rút tiền đã gửi | Là giao dịch mới, có chỉ thị rút và chứng từ chi tiền |
| Điều chỉnh một phần | Chỉ một phần số tiền hoặc phí bị ghi sai | Bút toán điều chỉnh phần sai, không đảo toàn bộ khoản đúng |

Khách hàng nộp 15 triệu rồi hôm sau yêu cầu rút 15 triệu là hai nghiệp vụ riêng: nộp tiền và rút tiền. Không gọi giao dịch rút là hoàn tác khoản nộp ban đầu.

Nếu khoản tiền nộp thực tế đã được nhận và hợp lệ, ngân hàng không được dùng hoàn tác để làm mất nghĩa vụ tiền gửi chỉ vì khách hàng muốn rút tiền. Việc trả tiền phải đi theo giao dịch rút/hoàn hợp lệ và chứng từ tương ứng.

## 9. Phân biệt một yêu cầu gửi lại với hai khoản nộp độc lập

Đây là kiểm tra then chốt khi có hai dòng ghi Có cùng số tiền.

### Trường hợp A – một khoản nộp, yêu cầu bị gửi lại

| Bằng chứng | Kết quả |
|---|---|
| Một phiếu thu RCP-501 | Chỉ có một lần nhận tiền |
| Một lần kiểm đếm tiền mặt 15 triệu | Tiền thực tế nhận một lần |
| Một Request ID và một Idempotency Key được gửi lại | Cùng yêu cầu bị retry |
| Hai Transaction ID nhưng cùng chỉ thị | Dấu hiệu tạo giao dịch trùng |
| Một journal được hoàn tác | Một tác động trùng được triệt tiêu |

Kết quả số dư: tăng ròng 15 triệu.

### Trường hợp B – hai khoản nộp độc lập

Khách hàng thực hiện hai lần nộp tiền, mỗi lần 15.000.000 VND:

- RCP-601 và RCP-602 là hai phiếu thu riêng.
- Có hai lần nhận/kiểm đếm tiền thực tế.
- Có hai Request ID và hai chỉ thị độc lập.
- Có hai Transaction ID và hai journal hợp lệ.
- Không có bút toán hoàn tác.

Số dư cuối:

80.000.000 + 15.000.000 + 15.000.000 = 110.000.000 VND.

Không hoàn tác một khoản chỉ vì hai dòng có cùng số tiền, cùng tài khoản, cùng ngày và cùng giao dịch viên.

### Bảng so sánh

| Tiêu chí | Retry cùng yêu cầu | Hai khoản nộp độc lập |
|---|---|---|
| Chỉ thị khách hàng | Một chỉ thị gửi lại | Hai chỉ thị |
| Phiếu thu | Một phiếu | Hai phiếu |
| Tiền mặt thực nhận | Một lần | Hai lần |
| Request/Idempotency Key | Cùng khóa | Khóa riêng |
| Transaction ID | Có thể phát sinh hai ID do lỗi; phải liên kết cùng yêu cầu | Hai ID độc lập |
| Tác động hợp lệ | Một lần ghi Có | Hai lần ghi Có |
| Hoàn tác | Đảo phần ghi trùng nếu đã post | Không hoàn tác nếu cả hai hợp lệ |

## 10. Kiểm tra ngày hạch toán và ngày giá trị

Sao kê có thể có các cột ngày giao dịch, ngày hạch toán và ngày giá trị. Khi hoàn tác, phải xác định ngày nào được dùng cho từng bút toán:

- Posting date của TX-501A.
- Posting date của TX-501B.
- Posting date của REV-501B.
- Value date của khoản nộp thực tế.
- Value date của khoản ghi trùng và bút toán đảo.

Nếu giao dịch trùng và hoàn tác trong cùng ngày, chính sách có thể đặt value date để triệt tiêu tác động lãi của phần trùng. Nếu hoàn tác ở ngày sau, phải tính lãi theo quy tắc sản phẩm và ngày hiệu lực được phê duyệt; không tự backdate journal chỉ để số dư lịch sử trông như chưa từng có giao dịch trùng.

### Tác động lãi tiền gửi

Nếu tài khoản được tính lãi theo số dư cuối ngày, khoản ghi Có trùng có thể làm tăng số dư tính lãi nếu chưa được điều chỉnh đúng value date. Cần:

1. Xác định thời gian TX-501B làm tăng số dư.
2. Xác định value date được áp dụng cho TX-501B và REV-501B.
3. Tính lại số dư đủ điều kiện hưởng lãi theo từng ngày.
4. Xác định lãi đã trả/dự trả có bị tăng do khoản ghi trùng không.
5. Tạo bút toán điều chỉnh lãi riêng nếu phát sinh chênh lệch.

Không tự động thu hồi lãi đã trả nếu chưa xác định hợp đồng, chính sách và thẩm quyền. Lãi phải được tính theo số dư và ngày giá trị hợp lệ sau khi sửa sai.

## 11. Kiểm tra phí và thuế

Nộp tiền mặt có thể miễn phí hoặc có khoản phí theo biểu phí. Nếu có phí, phải xác định:

- Phí phát sinh từ giao dịch nộp thực tế hay từ mỗi lần gửi yêu cầu.
- Có thu phí hai lần do retry không.
- Phí được ghi Nợ tài khoản khách hàng hay thu tiền mặt riêng.
- Thuế/phải nộp có được tách khỏi thu nhập phí không.
- Bút toán hoàn tác có đảo cả phí trùng hay chỉ đảo tiền gốc.

Ví dụ nếu một lần nộp 15 triệu có phí 2.000 VND nhưng hệ thống thu phí hai lần do retry, hoàn tác giao dịch tiền gốc không tự động giải quyết phí. Phải xác định journal phí nào trùng và tạo điều chỉnh phí riêng 2.000 VND nếu có căn cứ.

Không đảo phí hợp lệ của TX-501A khi chỉ hoàn tác TX-501B.

## 12. Kiểm tra số dư khả dụng, hold và phong tỏa

Nộp tiền mặt thường làm tăng số dư tiền gửi khi giao dịch được ghi sổ. Tuy nhiên, một số sản phẩm/kênh có thể áp dụng hold hoặc thời gian chờ sử dụng tiền theo quy tắc riêng. Cần phân biệt:

| Chỉ tiêu | Ý nghĩa |
|---|---|
| Số dư sổ cái | Tổng số tiền đã ghi sổ trên tài khoản |
| Số dư khả dụng | Số tiền có thể sử dụng sau hold/phong tỏa/hạn mức |
| Hold | Khoản tạm giữ cho một giao dịch |
| Phong tỏa | Hạn chế sử dụng theo căn cứ và phạm vi |
| Số dư tính lãi | Số dư được dùng để tính lãi theo value date và quy tắc sản phẩm |

Nếu TX-501B tạo hold hoặc tăng khả dụng sai, hoàn tác phải xử lý cả hold liên quan theo trạng thái. Nếu journal đã ghi Nợ tài khoản tiền gửi để hoàn tác, không để hold trùng tiếp tục làm giảm khả dụng. Nếu tài khoản đang bị phong tỏa, việc ghi Nợ hoàn tác phải tuân theo phạm vi phong tỏa và quyền xử lý.

## 13. Trường hợp khách hàng đã sử dụng khoản ghi Có trùng

Nếu khách hàng đã rút/chuyển một phần tiền phát sinh từ khoản ghi Có trùng trước khi ngân hàng phát hiện, hoàn tác có thể làm số dư xuống thấp hơn số dư khả dụng hoặc phát sinh số dư âm.

Không mặc định rằng có thể ghi Nợ lại toàn bộ khoản trùng mà không kiểm tra:

- Số dư hiện tại và số tiền khách hàng đã sử dụng.
- Giao dịch nào đã tiêu dùng khoản tiền.
- Điều khoản tài khoản và căn cứ pháp lý/chính sách thu hồi.
- Hạn mức thấu chi có hiệu lực hay không.
- Có cần khóa giao dịch tiếp theo hoặc lập khoản phải thu/tra soát không.
- Ai có thẩm quyền phê duyệt cách thu hồi.

Nếu không thể ghi Nợ đủ số tiền theo quy tắc, hồ sơ phải ghi rõ phần chưa thu hồi, khoản phải thu/ngoại lệ và người xử lý. Không ghi một journal giả để làm số dư GL khớp.

## 14. Hoàn tác toàn phần và hoàn tác một phần

### Hoàn tác toàn phần

Nếu toàn bộ journal TX-501B là ghi trùng 15.000.000 VND, REV-501B phải đảo đủ 15.000.000 VND và toàn bộ các dòng Nợ/Có tương ứng.

### Hoàn tác một phần

Nếu chỉ 5.000.000 VND trong khoản ghi Có 15.000.000 VND bị ghi thừa, cần:

- Xác định thành phần 10 triệu hợp lệ và 5 triệu sai.
- Tạo bút toán điều chỉnh 5 triệu theo đúng tài khoản đối ứng.
- Giữ nguyên phần 10 triệu hợp lệ.
- Liên kết adjustment ID với journal gốc.
- Kiểm tra số dư và lãi theo value date của phần sai.

Không dùng reversal toàn phần 15 triệu rồi ghi lại 10 triệu nếu chính sách yêu cầu điều chỉnh phần sai; nếu phải đảo và ghi lại, cần liên kết rõ hai bước và tránh khoảng thời gian làm sai số dư.

## 15. Thẩm quyền hoàn tác

Hoàn tác đã post có thể làm giảm tiền gửi khách hàng và ảnh hưởng số dư khả dụng. Quyền thực hiện cần theo loại nguyên nhân, số tiền, tài khoản và chính sách.

Hồ sơ phải lưu:

- Người phát hiện và người lập yêu cầu.
- Lý do hoàn tác và bằng chứng giao dịch trùng/sai.
- Transaction ID và Journal ID gốc.
- Số tiền, đồng tiền và tài khoản đối ứng.
- Người kiểm tra và người phê duyệt.
- Quyền của người duyệt tại thời điểm hành động.
- Người/tiến trình thực hiện post reversal.
- Kết quả đối soát sau hoàn tác.

Người lập không tự phê duyệt nếu quy trình yêu cầu maker-checker. Người thực hiện không được thay đổi số tiền hoặc tài khoản so với nội dung đã duyệt. Nếu thay đổi, cần phê duyệt lại.

## 16. Audit trail của giao dịch và hoàn tác

Để chứng minh TX-501B đã được hoàn tác đúng, phải có:

| Sự kiện | Thông tin cần giữ |
|---|---|
| Gửi yêu cầu lần đầu | REQ-501, IDEM-501, timestamp, kênh |
| Timeout | Mã lỗi, thời điểm và kết quả kênh |
| Retry | Cùng Request ID/Idempotency Key, nội dung payload |
| Tạo TX-501A | Transaction ID, Journal ID, tài khoản và số tiền |
| Tạo TX-501B | Transaction ID, Journal ID, tham chiếu yêu cầu gốc |
| Phát hiện trùng | Case ID, người phát hiện, bằng chứng một phiếu thu |
| Phê duyệt hoàn tác | Approval ID, người duyệt, vai trò, lý do, phiên bản |
| Post REV-501B | Reversal ID, Journal ID, tham chiếu J-501B |
| Đối soát sau xử lý | Số dư trước/sau, GL, quỹ, kết quả và người xác nhận |

Không sửa đè hoặc xóa log TX-501B. Audit trail phải giữ giá trị trước/sau, actor, timestamp, reason và liên kết sự kiện. Không lưu OTP, mật khẩu hoặc bí mật xác thực vào hồ sơ; chỉ lưu phương thức/kết quả xác thực và tham chiếu an toàn theo chính sách.

## 17. Giao dịch chưa rõ kết quả khi phát hiện timeout

Nếu sau timeout chưa biết TX-501A đã được tạo hay chưa, không gửi một yêu cầu mới với mã khác. Trước hết tra cứu REQ-501, IDEM-501, Transaction ID và Journal ID.

Các trường hợp:

| Kết quả tra cứu | Hành động |
|---|---|
| Chưa có transaction, chưa có journal, tiền đã nhận tại quầy | Kiểm tra hồ sơ nguồn rồi tiếp tục yêu cầu gốc theo quy tắc |
| Có TX-501A và J-501A | Trả trạng thái giao dịch gốc; không gửi lệnh mới |
| Có hai transaction/journal cho cùng request | Mở hồ sơ duplicate; xác định journal giữ lại và journal cần hoàn tác |
| Chưa rõ journal đã post hay chưa | Đối chiếu sổ phụ và GL; giữ trạng thái tra soát |
| Đã hoàn tác nhưng chưa đối chiếu GL/quỹ | Không đóng; kiểm tra journal và số dư đối ứng |

Timeout mô tả việc không nhận được phản hồi, không chứng minh giao dịch thất bại. Retry cùng yêu cầu phải giữ cùng khóa idempotency theo hợp đồng kênh.

## 18. Đối chiếu sao kê, sổ phụ, GL và quỹ sau hoàn tác

Sau khi REV-501B được post, kiểm tra các nguồn:

| Nguồn | Kết quả mong đợi |
|---|---|
| Sao kê tài khoản khách hàng | Có TX-501A, TX-501B và REV-501B; biến động ròng +15 triệu |
| Sổ phụ khách hàng | Số dư cuối 95 triệu; TX-501B được đánh dấu đã hoàn tác |
| GL control account tiền gửi | Biến động ròng Có 15 triệu |
| GL tiền mặt/quỹ hoặc tài khoản đối ứng gốc | Biến động ròng phản ánh một lần nhận 15 triệu |
| Phiếu thu/quỹ vật lý | Một phiếu thu và một lần nhận 15 triệu |
| Audit log | Một request bị retry; journal trùng và reversal có tham chiếu |
| Báo cáo ngoại lệ | Case được đóng sau khi mọi nguồn khớp |

Nếu một nguồn chưa cập nhật do độ trễ đồng bộ, phải giữ trạng thái pending reconciliation với thời hạn và người phụ trách. Không coi lệch tạm thời là đã xử lý xong.

## 19. Bảng đối chiếu số dư trước và sau

| Chỉ tiêu | Số dư đầu | TX-501A | TX-501B | REV-501B | Số dư cuối |
|---|---:|---:|---:|---:|---:|
| Sổ phụ tiền gửi khách hàng | 80.000.000 | +15.000.000 | +15.000.000 | -15.000.000 | 95.000.000 |
| GL tiền gửi khách hàng (nghĩa vụ Có) | 80.000.000 | +15.000.000 | +15.000.000 | -15.000.000 | 95.000.000 |
| Tiền mặt/quỹ hoặc đối ứng gốc | Theo GL đầu ngày | +15.000.000 | +15.000.000 | -15.000.000 | Tăng ròng 15.000.000 |

Đây là bảng biến động minh họa, giả định số dư đầu của các tài khoản đối chiếu tương ứng và journal trùng dùng cùng tài khoản đối ứng. Khi thực hiện thật, phải lấy số dư GL đầu và mapping thực tế; không mặc định tài khoản tiền mặt và clearing là một.

## 20. Kiểm tra sao kê nếu reversal sang ngày hôm sau

Nếu TX-501B ghi Có ngày 01/07 nhưng REV-501B chỉ post ngày 02/07, sao kê ngày 01/07 có thể tạm thể hiện số dư 110.000.000 VND và ngày 02/07 ghi Nợ 15.000.000 VND, đưa số dư về 95.000.000 VND.

Người kiểm tra cần:

- Xác nhận ngày phát hiện và ngày phê duyệt hoàn tác.
- Xác định posting date và value date của reversal.
- Kiểm tra số dư cuối ngày từng ngày.
- Tính lại lãi nếu ngày giá trị làm khoản ghi trùng ảnh hưởng số dư tính lãi.
- Kiểm tra có giao dịch sử dụng khoản ghi Có trùng trong khoảng thời gian đó không.
- Đảm bảo báo cáo ngày trước không bị sửa âm thầm.

Không nhất thiết phải làm sao kê ngày 01/07 biến mất dòng TX-501B. Sao kê cần phản ánh lịch sử đã xảy ra và bút toán điều chỉnh ở ngày được phép, kèm tham chiếu.

## 21. Xử lý khi reversal bị ghi trùng

Reversal cũng có thể bị retry và tạo hai journal Nợ tiền gửi cho cùng một khoản ghi Có trùng. Khi đó:

- Kiểm tra Reversal ID, Idempotency Key và Journal ID.
- Xác định có một hay hai chỉ thị hoàn tác hợp lệ.
- Đối chiếu số tiền đã bị ghi Nợ khách hàng.
- Nếu reversal bị ghi trùng, mở hồ sơ sai lệch mới và hoàn tác phần reversal thừa theo quy trình.
- Không xóa reversal gốc; tạo bút toán đảo liên kết đúng journal.

Ví dụ TX-501B đã được đảo 15 triệu bằng J-501B-R. Do retry, hệ thống tạo thêm J-501B-R2 cũng Nợ tiền gửi 15 triệu. Nếu chỉ có một phê duyệt hoàn tác, J-501B-R2 là tác động trùng; cần đảo J-501B-R2, không đảo TX-501A hoặc J-501B-R.

## 22. Tiêu chí đóng hồ sơ

Hồ sơ chỉ được đóng khi:

- Có bằng chứng một lần nhận tiền thực tế 15 triệu.
- TX-501A được xác định là giao dịch ghi Có hợp lệ.
- TX-501B được xác định là giao dịch trùng của cùng yêu cầu.
- REV-501B tham chiếu đúng TX-501B/J-501B.
- Journal reversal đã post và cân bằng.
- Sao kê và số dư chạy cuối đúng 95 triệu.
- Sổ phụ và GL control account khớp.
- Tiền mặt/quỹ hoặc tài khoản đối ứng gốc khớp chứng từ.
- Hold, phí, lãi và ngày giá trị đã được kiểm tra nếu có.
- Không còn reversal retry hoặc callback trùng chưa xử lý.
- Người kiểm tra độc lập xác nhận và người có thẩm quyền đóng case.

Nếu clearing/GL hoặc hệ thống đối tác chưa cập nhật, hồ sơ phải giữ trạng thái đang đối soát; không đánh dấu hoàn tất chỉ vì sao kê khách hàng đã về 95 triệu.

## 23. Tải cao, độ trễ và tính đúng của số dư

Trong giờ cao điểm, timeout, retry và callback trùng có thể làm phát sinh nhiều Transaction ID hoặc Journal ID cho một chỉ thị. Kiểm soát cần có:

- Một Request ID/Idempotency Key chỉ tạo một tác động ghi Có hợp lệ.
- Retry trả trạng thái của giao dịch gốc; không tạo lần ghi Có mới.
- Reversal có mã riêng, idempotency key riêng và tham chiếu journal bị đảo.
- Retry reversal không tạo lần ghi Nợ thứ hai.
- Hai khoản nộp độc lập có chỉ thị/phiếu thu riêng phải được ghi nhận riêng.
- Số dư chạy được tính theo thứ tự posting và không bị cập nhật lùi ngoài quy tắc.
- Sổ phụ, GL, quỹ/clearing và sao kê đồng bộ theo SLA.
- Callback đến sai thứ tự không làm lùi trạng thái đã hoàn tất.
- Batch chạy lại phải bỏ qua dòng đã post và giữ kết quả từng dòng.
- Lệnh chưa rõ có Case ID, tuổi tồn, chủ xử lý và thời hạn.

### Độ trễ và SLA

Theo dõi riêng:

1. p95/p99 từ nhận tiền đến ghi Có tài khoản.
2. p95/p99 từ ghi sổ đến phản hồi về kênh.
3. Thời gian phát hiện và phân loại duplicate posting.
4. Thời gian phê duyệt và post reversal.
5. Thời gian đồng bộ sổ phụ với GL.
6. Thời gian đối chiếu GL quỹ với tiền thực tế.
7. Tỷ lệ retry tạo duplicate transaction/journal.
8. Tỷ lệ reversal bị gửi lặp.
9. Tuổi tồn các case chưa rõ kết quả.

Không đánh giá đạt chỉ bằng việc màn hình phản hồi nhanh. Số dư khả dụng, số dư sổ phụ, GL và tiền thực tế phải đúng; các giao dịch chưa rõ phải được quản lý đến khi có kết quả.

## 24. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây dùng để kiểm tra sao kê sau hoàn tác và các bằng chứng liên quan. Số tài khoản GL, ngày giá trị và quyền hoàn tác lấy theo chính sách ngân hàng.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| DC-01 | Số dư đầu 80 triệu, một khoản nộp thực tế 15 triệu | Số dư cuối đúng phải tăng ròng 15 triệu |
| DC-02 | Một phiếu thu RCP-501 nhưng có hai dòng ghi Có 15 triệu | Phát hiện nghi vấn ghi trùng; chưa kết luận chỉ từ số tiền |
| DC-03 | Hai dòng ghi Có có cùng Request ID/Idempotency Key | Liên kết cùng yêu cầu và điều tra retry |
| DC-04 | Có một phiếu thu và một lần kiểm đếm tiền | Chỉ một lần nhận tiền thực tế được chứng minh |
| DC-05 | TX-501A có chứng từ và journal hợp lệ | Giữ TX-501A là khoản nộp thật |
| DC-06 | TX-501B cùng chỉ thị với TX-501A nhưng không có phiếu thu thứ hai | Xác định TX-501B là ghi Có trùng nếu các bằng chứng khác khớp |
| DC-07 | REV-501B tham chiếu TX-501B | Hoàn tác đúng giao dịch trùng |
| DC-08 | REV-501B tham chiếu nhầm TX-501A | Không cho đóng; mở điều tra sai liên kết |
| DC-09 | Số dư chạy 80m, +15m, +15m, -15m | Số dư cuối 95 triệu |
| DC-10 | Tổng ghi Có 30 triệu, tổng ghi Nợ hoàn tác 15 triệu | Biến động ròng là +15 triệu |
| DC-11 | J-501A ghi Nợ tiền mặt/Có tiền gửi 15 triệu | Journal cân bằng |
| DC-12 | J-501B là journal ghi trùng | Có đủ dòng Nợ/Có và liên kết REQ-501 |
| DC-13 | J-501B-R hoàn tác J-501B | Chiều Nợ/Có đảo ngược đúng và số tiền 15 triệu |
| DC-14 | Tài khoản đối ứng của J-501B là clearing | Reversal dùng đúng tài khoản đối ứng gốc, không tự đổi sang tiền mặt |
| DC-15 | Tổng sổ phụ tiền gửi sau reversal | Khớp GL control account cùng phạm vi |
| DC-16 | Tiền mặt thực nhận một lần | GL quỹ sau reversal tăng ròng đúng 15 triệu |
| DC-17 | Không có phiếu thu thứ hai nhưng GL tiền mặt tăng hai lần trước reversal | Xác định và đảo đúng phần ghi tăng giả tạo |
| DC-18 | Reversal còn ở trạng thái draft | Không kết luận đã hoàn tác |
| DC-19 | Reversal đã approved nhưng chưa posted | Chưa cập nhật kết quả số dư như đã hoàn tất |
| DC-20 | Reversal đã posted | Sổ phụ, GL và sao kê phản ánh dòng hoàn tác |
| DC-21 | Hai phiếu thu RCP-601/RCP-602, mỗi phiếu 15 triệu | Hai khoản nộp độc lập hợp lệ nếu các bằng chứng khác khớp |
| DC-22 | Hai khoản nộp độc lập cùng ngày và cùng số tiền | Không đảo chỉ vì giống số tiền/ngày |
| DC-23 | Một Request ID bị gửi lại cùng Idempotency Key | Không tạo tác động ghi Có lần hai |
| DC-24 | Cùng Request ID nhưng payload khác số tiền | Báo xung đột; không ghi đè giao dịch gốc |
| DC-25 | Hủy lệnh trước khi ghi sổ | Không tạo journal reversal cho khoản chưa từng post |
| DC-26 | Khách hàng rút tiền sau khi đã nộp | Ghi nhận giao dịch rút riêng, không gọi là reversal |
| DC-27 | Hoàn tác toàn phần 15 triệu | Đảo toàn bộ journal trùng, không tác động journal hợp lệ |
| DC-28 | Chỉ 5 triệu trong 15 triệu bị ghi thừa | Điều chỉnh phần sai 5 triệu theo căn cứ, giữ phần đúng |
| DC-29 | Reversal post ngày hôm sau | Kiểm tra posting date, value date và số dư từng ngày |
| DC-30 | Value date của duplicate/reversal ảnh hưởng lãi | Tính lại lãi theo số dư đủ điều kiện và quy tắc sản phẩm |
| DC-31 | Phí bị thu hai lần do retry | Xác định journal phí trùng và điều chỉnh riêng |
| DC-32 | Chỉ reversal tiền gốc nhưng phí trùng còn tồn | Không đóng hồ sơ cho đến khi xử lý phí hoặc có kết luận hợp lệ |
| DC-33 | Hold được tạo cho giao dịch nộp tiền | Kiểm tra trạng thái hold và giải phóng/tiêu thụ đúng |
| DC-34 | Reversal ghi Nợ nhưng hold vẫn active | Giải phóng hold đúng một lần; không giảm khả dụng hai lần |
| DC-35 | Tài khoản bị phong tỏa | Kiểm tra phạm vi phong tỏa và quyền thực hiện reversal |
| DC-36 | Khách hàng đã sử dụng khoản ghi Có trùng | Đánh giá số dư, căn cứ thu hồi, hạn mức và phương án phải thu/tra soát |
| DC-37 | Không đủ số dư để hoàn tác toàn phần | Không tạo bút toán giả; chuyển xử lý ngoại lệ theo chính sách |
| DC-38 | Reversal bị retry hai lần | Nhận diện journal reversal trùng và xử lý phần trùng |
| DC-39 | Hai giao dịch nộp tiền độc lập cùng số tiền | Giữ hai Transaction ID và hai phiếu thu riêng |
| DC-40 | Audit log của lần gửi đầu và retry | Có timestamp, Request ID, Idempotency Key và payload/reference |
| DC-41 | Audit log của reversal | Có actor, lý do, Approval ID, journal gốc và journal đảo |
| DC-42 | Người lập cũng là người duyệt theo quy trình maker-checker | Chặn tự phê duyệt |
| DC-43 | Số tiền reversal khác nội dung đã duyệt | Yêu cầu duyệt lại; không post thay đổi |
| DC-44 | GL control account khác tổng sổ phụ | Tạo ngoại lệ và xác định journal gây chênh lệch |
| DC-45 | Sao kê khách hàng đúng 95 triệu nhưng GL chưa khớp | Không đóng case; tiếp tục đối soát GL/quỹ |
| DC-46 | Reversal đã post nhưng báo cáo sao kê chưa đồng bộ | Giữ trạng thái pending reconciliation theo SLA |
| DC-47 | Callback reversal đến hai lần | Chỉ một tác động tài chính; lưu và nhận diện callback trùng |
| DC-48 | Batch ghi Có bị timeout sau khi một dòng đã post | Tra cứu dòng gốc; không chạy lại gây ghi Có trùng |
| DC-49 | Hồ sơ hoàn tác đã đối soát | Có phiếu thu, journal gốc/đảo, sao kê, số dư và người xác nhận |
| DC-50 | Tải cao có retry, reversal và hai khoản nộp độc lập | Số dư đúng; retry không ghi trùng, giao dịch độc lập không bị đảo nhầm; p95/p99 và tuổi tồn được theo dõi |

### Những lỗi cần tránh

- Xóa dòng ghi Có trùng thay vì giữ dòng gốc và tạo reversal có tham chiếu.
- Hoàn tác khoản nộp thật thay vì journal trùng.
- Chỉ nhìn số dư cuối mà bỏ qua phiếu thu và journal.
- Dùng hai Transaction ID làm bằng chứng chắc chắn có hai lần nộp tiền.
- Dùng cùng số tiền/ngày làm bằng chứng chắc chắn là retry.
- Đảo sai tài khoản đối ứng so với journal gốc.
- Đảo tiền gốc nhưng bỏ sót phí hoặc lãi bị ghi trùng.
- Giữ hold sau khi đã ghi Nợ hoàn tác.
- Hoàn tác khi tiền đã được sử dụng mà chưa kiểm tra số dư và căn cứ thu hồi.
- Coi yêu cầu hoàn tác đã duyệt là journal đã post.
- Coi giao dịch rút tiền là hoàn tác giao dịch nộp tiền.
- Đóng hồ sơ khi GL, quỹ hoặc clearing chưa khớp.
- Gửi lại reversal do timeout và tạo thêm lần ghi Nợ.
- Không kiểm tra ngày giá trị và lãi tiền gửi sau hoàn tác.

Sao kê sau hoàn tác phải cho thấy lịch sử có thể kiểm tra: khoản nộp thật được giữ lại, khoản ghi trùng được đảo đúng một lần, số dư chạy và số dư cuối khớp với chứng từ tiền thực nhận, sổ phụ và GL. Một yêu cầu retry chỉ được tạo một tác động tài chính; hai khoản nộp độc lập phải được giữ riêng. Hồ sơ chỉ đóng khi journal reversal đã post, các tài khoản đối ứng khớp và người kiểm tra độc lập xác nhận đầy đủ bằng chứng.
