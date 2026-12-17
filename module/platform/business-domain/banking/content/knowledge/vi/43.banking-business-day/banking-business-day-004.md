# Giao dịch đến muộn và căn cứ xác định ngày hạch toán

Trong ngân hàng, thời điểm khách hàng khởi tạo giao dịch, thời điểm ngân hàng nhận được thông điệp, thời điểm giao dịch đủ điều kiện thực hiện, ngày ghi sổ, ngày giá trị và ngày quyết toán có thể khác nhau. Một giao dịch đến muộn không mặc nhiên được hạch toán vào ngày khách hàng tạo lệnh; cũng không mặc nhiên phải đẩy sang ngày kế tiếp. Ngày hạch toán phải được xác định theo bản chất nghiệp vụ, quy tắc sản phẩm/kênh, giờ cut-off, lịch ngày làm việc, trạng thái kỳ kế toán và căn cứ chứng từ.

Điểm kiểm soát là tách ba câu hỏi: giao dịch có hiệu lực tài chính từ ngày nào; ngân hàng thực sự ghi nhận bút toán vào sổ vào ngày nào; và dòng tiền được quyết toán vào ngày nào. Nếu ba mốc khác nhau, hệ thống phải giữ đủ dấu vết và tính đúng số dư, lãi, phí, clearing cũng như báo cáo theo từng mốc. Không sửa ngày hạch toán chỉ để làm cho sao kê hoặc báo cáo cuối ngày trông khớp.

Bài tập trung vào giao dịch đến muộn, thông điệp đến sau cut-off, file/batch đến trễ, settlement chậm và điều chỉnh sau khi kỳ kế toán đã đóng. Các ngày và số liệu minh họa; quy tắc thực tế phải theo hợp đồng, sản phẩm, kênh thanh toán, lịch hệ thống thanh toán và chính sách kế toán của ngân hàng.

## 1. Phân biệt các mốc thời gian của một giao dịch

Một giao dịch có thể mang nhiều mốc thời gian khác nhau. Không dùng một trường ngày duy nhất để thay thế toàn bộ.

| Mốc | Ý nghĩa nghiệp vụ | Ví dụ |
|---|---|---|
| Thời điểm khởi tạo (initiated at) | Khách hàng tạo lệnh tại quầy, ứng dụng hoặc file doanh nghiệp | 16:58 ngày 30/06 |
| Thời điểm tiếp nhận (received at) | Hệ thống ngân hàng nhận được yêu cầu/thông điệp | 17:02 ngày 30/06 |
| Thời điểm xác thực/phê duyệt | Lệnh hoàn tất xác thực và đủ quyền phê duyệt | 17:10 ngày 30/06 |
| Thời điểm xử lý (processed at) | Hệ thống thực hiện kiểm tra, phân bổ hoặc tạo bút toán | 08:15 ngày 01/07 |
| Ngày nghiệp vụ (business date) | Ngày nghiệp vụ ngân hàng dùng để gom xử lý và báo cáo | 01/07 |
| Ngày hạch toán (posting date) | Ngày bút toán được ghi vào sổ kế toán | 01/07 |
| Ngày giá trị (value date) | Ngày hiệu lực tài chính dùng theo quy tắc sản phẩm, thường liên quan đến tính lãi | 30/06 hoặc 01/07 tùy căn cứ |
| Ngày quyết toán (settlement date) | Ngày nghĩa vụ tiền giữa các ngân hàng/đối tác được quyết toán | 01/07 |
| Ngày lập sao kê (statement date) | Ngày hệ thống lập tài liệu sao kê hoặc chốt kỳ | 30/06 |

Ví dụ: khách hàng tạo lệnh lúc 16:58 ngày 30/06; ngân hàng nhận lúc 17:02, sau cut-off 17:00; lệnh được kiểm tra và ghi sổ ngày 01/07. Ngày giá trị có thể là 01/07 theo quy tắc kênh, hoặc vẫn là 30/06 nếu có căn cứ hợp lệ và sản phẩm quy định như vậy. Không thể suy ra value date chỉ từ posting date.

### Ngày giao dịch không phải ngày hạch toán

“Ngày giao dịch” trên giao diện có thể chỉ ngày khách hàng khởi tạo, ngày ngân hàng tiếp nhận hoặc ngày nghiệp vụ theo định nghĩa sản phẩm. Khi lập báo cáo và đối soát, phải biết rõ trường đang được hiển thị. Không dùng nhãn “ngày giao dịch” chung chung nếu có nguy cơ nhầm với ngày hạch toán hoặc ngày giá trị.

## 2. Thế nào là giao dịch đến muộn?

Giao dịch đến muộn là giao dịch hoặc thông điệp cần thiết để hoàn tất nghiệp vụ được ngân hàng nhận sau thời điểm dự kiến xử lý, sau cut-off hoặc sau thời điểm chốt nghiệp vụ. Có thể phân thành:

- **Lệnh khách hàng đến muộn:** khách hàng tạo/gửi lệnh sau cut-off.
- **Thông điệp thanh toán đến muộn:** lệnh đã được gửi nhưng phản hồi hoặc xác nhận từ hệ thống thanh toán đến chậm.
- **File/batch đến muộn:** file lương, thu hộ, trả nợ hoặc clearing được đối tác gửi sau giờ nhận file.
- **Chứng từ đến muộn:** chứng từ giấy/điện tử đến sau mốc kiểm tra hoặc sau ngày dự kiến.
- **Sự kiện hạch toán đến muộn:** nghiệp vụ đã xảy ra nhưng dữ liệu kế toán được chuyển đến hệ thống GL sau.
- **Settlement đến muộn:** nghĩa vụ đã được ghi nhận hoặc chấp nhận nhưng tiền thực tế quyết toán sau ngày dự kiến.

Các loại này có tác động khác nhau. Lệnh khách hàng đến sau cut-off có thể được xử lý vào business date kế tiếp. Thông điệp phản hồi đến muộn không nhất thiết tạo một giao dịch mới. File batch đến muộn có thể chứa nhiều giao dịch thuộc các ngày giá trị khác nhau. Settlement muộn có thể chỉ làm thay đổi clearing/nostro, không làm thay đổi ngày ghi Nợ tài khoản khách hàng nếu khoản ghi Nợ đã được hạch toán trước.

## 3. Căn cứ xác định ngày hạch toán

Ngày hạch toán phải dựa trên các căn cứ nghiệp vụ được xác định trước:

1. Loại sản phẩm và loại sự kiện kế toán: tiền gửi, chuyển tiền, thu nợ, giải ngân, thẻ, phí, lãi, ngoại hối.
2. Thời điểm tiếp nhận hợp lệ và giờ cut-off của kênh.
3. Business date hiện hành và lịch ngày làm việc/ngày nghỉ.
4. Quy tắc của hệ thống thanh toán hoặc đối tác.
5. Ngày giá trị được xác định theo hợp đồng/quy tắc sản phẩm.
6. Trạng thái phê duyệt và điều kiện để ghi sổ.
7. Ngày hiệu lực của chứng từ hoặc sự kiện kinh tế.
8. Trạng thái mở/đóng của kỳ kế toán.
9. Quy tắc sửa sai, back-value và phê duyệt điều chỉnh.
10. Thời điểm khóa sổ và phiên bản dữ liệu đã được báo cáo.

Không có một quy tắc “đến sau cut-off thì luôn sang ngày mai” cho mọi nghiệp vụ. Một số lệnh được nhận sau cut-off nhưng vẫn giữ ngày giá trị theo quy tắc thanh toán; một số giao dịch chỉ được ghi nhận vào ngày nghiệp vụ kế tiếp. Một số sự kiện có ngày giá trị từ trước nhưng chỉ được ghi sổ khi ngân hàng nhận đủ bằng chứng vào ngày sau. Phải áp dụng quy tắc của đúng sản phẩm và lưu căn cứ.

### Thứ tự ưu tiên khi xác định ngày

Một thứ tự kiểm tra thực hành:

- Xác định sự kiện kinh tế nào đã thực sự xảy ra và có bằng chứng.
- Xác định ngày giá trị mà hợp đồng/quy tắc thanh toán quy định.
- Xác định business date và kỳ kế toán được phép ghi sổ.
- Kiểm tra cut-off, lịch ngày làm việc và múi giờ.
- Kiểm tra phê duyệt, hạn mức và trạng thái tài khoản tại thời điểm cần thiết.
- Xác định posting date theo chính sách kế toán.
- Nếu posting date khác value date, đánh giá tác động đến lãi, phí, số dư theo ngày và báo cáo.

## 4. Cut-off và business date

Cut-off là mốc thời gian ngân hàng hoặc hệ thống thanh toán dùng để phân loại lệnh vào chu kỳ xử lý. Cut-off có thể khác nhau theo:

- Kênh quầy, ứng dụng, ngân hàng điện tử doanh nghiệp hoặc file host-to-host.
- Chuyển khoản nội bộ, liên ngân hàng, chuyển tiền nhanh hoặc thanh toán theo lô.
- Đồng tiền và thị trường thanh toán.
- Loại lệnh: chuyển tiền, thu hộ, trả lương, trả nợ, thanh toán quốc tế.
- Ngày thường, ngày nghỉ, ngày cuối tháng hoặc ngày cuối năm.

Business date là ngày nghiệp vụ mà hệ thống đang xử lý. Vào cuối ngày, hệ thống có thể hoàn tất batch, chốt số dư, chuyển business date sang ngày kế tiếp và mở chu kỳ mới. Thời điểm đổi business date không nhất thiết trùng 00:00 theo đồng hồ địa phương.

### Ví dụ cut-off

Giả sử kênh chuyển khoản liên ngân hàng có cut-off 17:00 ngày làm việc:

| Thời điểm tiếp nhận hợp lệ | Xử lý tham khảo |
|---|---|
| 16:55 ngày làm việc | Có thể thuộc business date hiện tại nếu đủ điều kiện |
| 17:05 ngày làm việc | Có thể chuyển sang business date kế tiếp |
| 10:00 ngày nghỉ | Có thể xếp lịch xử lý vào ngày làm việc tiếp theo hoặc đi theo cơ chế thanh toán hoạt động ngày nghỉ |
| 16:59 nhưng chưa đủ phê duyệt | Phải xét thời điểm đủ điều kiện, không chỉ thời điểm tạo lệnh |

Thời điểm tạo lệnh không tự quyết định business date nếu lệnh còn chờ phê duyệt hoặc thiếu chứng từ. Quy tắc phải nêu rõ cut-off áp dụng theo thời điểm khởi tạo, tiếp nhận, đủ phê duyệt hay thời điểm gửi lệnh thanh toán.

## 5. Múi giờ và dấu thời gian

Giao dịch có thể đến từ kênh hoặc đối tác dùng múi giờ khác nhau. Cần lưu thời điểm gốc kèm múi giờ/offset hoặc chuẩn thời gian thống nhất, đồng thời xác định ngày nghiệp vụ theo múi giờ của ngân hàng/sản phẩm.

Ví dụ:

- Khách hàng ở Việt Nam tạo lệnh lúc 23:30 ngày 30/06 theo giờ Việt Nam.
- Đối tác nước ngoài gửi thông điệp lúc 17:00 UTC cùng ngày.
- Hệ thống thanh toán quy đổi theo múi giờ và lịch hoạt động của thị trường tương ứng.

Không so sánh hai timestamp dạng chuỗi nếu chưa chuẩn hóa múi giờ. Không lấy ngày UTC làm business date Việt Nam nếu quy tắc sản phẩm dùng giờ địa phương. Mọi điều chỉnh ngày phải lưu thời điểm gốc, múi giờ, nguồn thời gian và ngày nghiệp vụ đã chọn.

## 6. Ngày nghỉ, cuối tuần và ngày làm việc tiếp theo

Lịch ngày làm việc có thể ảnh hưởng đến business date, settlement date và value date. Phải phân biệt:

- Ngày nghỉ của ngân hàng phục vụ khách hàng.
- Ngày nghỉ của hệ thống thanh toán trong nước.
- Ngày nghỉ của thị trường/đối tác nước ngoài.
- Ngày nghỉ của đồng tiền thanh toán.
- Ngày làm việc của ngân hàng đại lý hoặc tổ chức thẻ.

Một giao dịch quốc tế có thể được ngân hàng Việt Nam tiếp nhận trong ngày làm việc nhưng chưa quyết toán vì thị trường đồng tiền nghỉ. Một lệnh chuyển khoản nội bộ có thể xử lý ngay trong ngày nghỉ. Không áp dụng một lịch nghỉ duy nhất cho mọi loại giao dịch.

### Quy tắc ngày làm việc tiếp theo

Nếu quy tắc sản phẩm quy định chuyển ngày giá trị sang ngày làm việc tiếp theo, phải dùng lịch phù hợp với hệ thống thanh toán/đồng tiền. Nếu ngày đáo hạn khoản vay hoặc ngày trả lãi rơi vào ngày nghỉ, việc dịch chuyển ngày đến hạn và cách tính lãi phải theo hợp đồng; không tự suy rộng từ lịch chuyển tiền.

## 7. Giao dịch đến sau cut-off nhưng có ngày giá trị khác

Posting date và value date có thể khác nhau. Ví dụ khoản tiền được ngân hàng ghi sổ ngày 01/07 nhưng có value date 30/06 theo quy tắc được phép. Khi đó:

- Sổ cái ghi nhận journal vào posting date 01/07.
- Số dư theo ngày giá trị có thể cần tính lại cho ngày 30/06.
- Lãi tiền gửi/lãi vay có thể phải điều chỉnh cho khoảng thời gian bị ảnh hưởng.
- Báo cáo kế toán và báo cáo quản trị phải giữ được cả hai mốc.
- Sao kê cần trình bày theo quy tắc công bố của ngân hàng, không được làm sai lệch ngày hạch toán.

Không tự back-value chỉ để khách hàng có thêm lãi hoặc để tránh phí. Back-value cần có căn cứ như quy tắc thanh toán, lỗi xử lý của ngân hàng hoặc điều khoản sản phẩm; phải có thẩm quyền và dấu vết.

### Ví dụ ảnh hưởng lãi tiền gửi

Khách hàng nộp 100.000.000 VND vào tài khoản tiết kiệm. Giao dịch được ghi sổ ngày 01/07 nhưng ngày giá trị hợp lệ là 30/06. Nếu sản phẩm tính lãi từ value date, hệ thống phải tính lãi từ 30/06 theo hợp đồng. Nếu value date là 01/07, không được trả lãi cho ngày 30/06 chỉ vì khách hàng tạo lệnh ngày 30/06.

## 8. Lệnh đến muộn khác với phản hồi đến muộn

Đây là khác biệt quan trọng trong chuyển tiền:

| Tình huống | Bản chất | Cách xử lý ngày |
|---|---|---|
| Khách hàng gửi lệnh sau cut-off | Lệnh mới đến muộn | Xác định business date/value date theo quy tắc nhận lệnh |
| Ngân hàng gửi lệnh trước cut-off, phản hồi đến sau | Phản hồi đến muộn | Giữ transaction ID gốc; posting/settlement theo trạng thái và quy tắc, không tạo lệnh mới |
| Đã ghi Nợ tài khoản khách hàng, settlement đến ngày sau | Thanh toán chậm so với ghi sổ | Posting date của ghi Nợ có thể giữ nguyên; clearing/nostro cập nhật khi settlement |
| Đã gửi lệnh nhưng chưa ghi Nợ, kết quả đến sau | Chưa hoàn tất ghi sổ | Xác định điểm ghi nhận theo quy tắc sản phẩm; không suy từ thời điểm phản hồi |
| Thông điệp thành công bị gửi lại | Duplicate message/retry | Xử lý idempotent; không tạo bút toán hoặc ngày hạch toán mới |

Nếu một thông điệp đến muộn chỉ xác nhận giao dịch đã xảy ra, nó là bằng chứng cập nhật trạng thái cho giao dịch gốc. Không coi thời điểm nhận phản hồi là ngày giao dịch mới.

## 9. File và batch đến muộn

Các file lương, thu hộ, trả nợ, thẻ hoặc clearing có thể đến sau giờ dự kiến. Cần kiểm soát ở cấp file và cấp dòng giao dịch.

Thông tin file:

- Mã file/lô và bên gửi.
- Ngày tạo file và timestamp tạo.
- Ngày ngân hàng nhận file.
- Ngày nghiệp vụ được khai báo.
- Số dòng, tổng số tiền theo từng đồng tiền.
- Phiên bản file và mã checksum/control total nếu có.
- Cut-off và lịch nhận file.
- Trạng thái chấp nhận, từ chối hoặc xử lý một phần.

Mỗi dòng cần mã giao dịch riêng, tài khoản nguồn/nhận, số tiền, đồng tiền, ngày giá trị nếu được cung cấp, trạng thái kiểm tra và kết quả ghi sổ.

### File đến sau cut-off

Nếu file đến 18:00 trong khi cut-off 17:00, hệ thống có thể chuyển sang batch ngày tiếp theo. Nhưng không tự thay ngày giá trị của từng dòng nếu file chứa ngày giá trị hợp lệ hoặc hợp đồng quy định khác. Phải phân biệt ngày file đến và ngày hiệu lực từng giao dịch.

### File gửi lại

Nếu đối tác gửi lại cùng file do không nhận được ACK, ngân hàng phải nhận diện file trùng theo mã file/phiên bản và kiểm tra kết quả từng dòng. Không ghi sổ lại các dòng đã thành công. Nếu file mới có mã khác nhưng chứa một số dòng cũ, phải đối chiếu mã giao dịch từng dòng để tránh ghi trùng.

## 10. Căn cứ ngày hạch toán theo từng nghiệp vụ

Không dùng một chính sách ngày duy nhất cho mọi loại sản phẩm. Một số điểm cần kiểm tra:

| Nghiệp vụ | Căn cứ quan trọng |
|---|---|
| Nộp/rút tiền mặt | Thời điểm quầy hoàn tất thu/chi, chứng từ, business date và quy tắc quỹ |
| Chuyển khoản nội bộ | Thời điểm lệnh đủ điều kiện và bút toán ghi Nợ/Có trong core banking |
| Chuyển khoản liên ngân hàng | Cut-off, ngày gửi lệnh, ngày ghi Nợ, ngày settlement và quy tắc scheme |
| Tiền chuyển đến | Thời điểm nhận thông điệp hợp lệ, xác nhận clearing/tiền nhận và quy tắc ghi Có |
| Thu nợ vay tự động | Ngày đến hạn, thời điểm chạy batch, ngày giá trị và thứ tự phân bổ |
| Giải ngân | Ngày thỏa điều kiện giải ngân, ngày giá trị và ngày tiền được chuyển cho khách hàng/bên thụ hưởng |
| Lãi tiền gửi | Ngày giá trị, số dư đủ điều kiện và quy tắc tính lãi |
| Thẻ | Ngày giao dịch, ngày nhận clearing, ngày quyết toán và quy tắc sản phẩm thẻ |
| Ngoại hối | Ngày giao dịch, ngày giá trị, lịch thị trường và tỷ giá đã chốt |
| Phí | Sự kiện làm phát sinh phí, ngày hiệu lực biểu phí và quy tắc thu |

## 11. Nộp tiền mặt tại quầy sau giờ cut-off

Khách hàng nộp 20.000.000 VND lúc 17:10, trong khi quầy thu tiền mặt đã chốt business date 17:00.

Ngân hàng phải xác định:

- Quầy còn nhận tiền và có quyền ghi nhận giao dịch sau cut-off không?
- Tiền đã được kiểm đếm và nhận thực tế ngày nào?
- Phiếu thu thể hiện ngày nhận tiền hay ngày hạch toán?
- Giao dịch được ghi sổ vào business date hiện tại hay ngày kế tiếp?
- Value date theo sản phẩm là ngày nào?
- Tiền có được sử dụng ngay hay bị giữ đến ngày làm việc tiếp theo?

Nếu ngân hàng đã nhận tiền thực tế ngày 30/06 nhưng ghi sổ ngày 01/07, phải có quy tắc xử lý ngày giá trị và trách nhiệm giữ tiền qua đêm. Không sửa ngày phiếu thu hoặc ngày hạch toán để che việc ghi sổ trễ.

## 12. Chuyển tiền liên ngân hàng sau cut-off

Khách hàng tạo lệnh 50.000.000 VND lúc 17:05 sau cut-off 17:00. Lệnh được nhận hợp lệ, kiểm tra số dư và phê duyệt xong nhưng chỉ gửi sang hệ thống thanh toán vào ngày làm việc tiếp theo.

Có thể có các mốc:

- Initiated date: 30/06.
- Received date: 30/06.
- Posting date: 30/06 hoặc 01/07 theo cơ chế ghi Nợ.
- Value date: theo quy tắc thanh toán/sản phẩm.
- Settlement date: 01/07.

Nếu ngân hàng ghi Nợ tài khoản khách hàng ngay ngày 30/06 và ghi Có phải trả clearing, thì settlement ngày 01/07 chỉ tất toán clearing/nostro. Không ghi Nợ khách hàng lần nữa ngày 01/07.

Nếu ngân hàng chỉ ghi Nợ khi lệnh được gửi ngày 01/07, không được hiển thị như đã trừ tiền ngày 30/06. Màn hình và sao kê phải thể hiện đúng trạng thái.

## 13. Thu nợ tự động khi file/batch chạy muộn

Giả sử ngày đến hạn khoản vay là 30/06. Batch thu nợ thường chạy lúc 22:00 nhưng bị chậm, đến 00:30 ngày 01/07 mới xử lý.

Phải phân biệt:

- Ngày đến hạn theo hợp đồng.
- Ngày hệ thống tạo lệnh thu.
- Ngày tài khoản khách hàng bị ghi Nợ.
- Ngày giá trị khoản thu.
- Ngày hạch toán vào dư nợ gốc/lãi/phí.

Nếu hợp đồng/chính sách cho phép ngày giá trị khoản thu là 30/06 khi đủ điều kiện và ngân hàng xử lý trễ do lỗi vận hành, cần điều chỉnh theo căn cứ và phân quyền. Nếu quy tắc quy định khoản thu có hiệu lực ngày 01/07, không tự back-value để xóa ngày quá hạn.

### Tác động đến DPD và phí chậm trả

Nếu value date được xác nhận là 30/06, phải tính lại dư nợ quá hạn/DPD và phí lãi chậm trả theo quy tắc. Nếu value date là 01/07, khoản nợ có thể vẫn quá hạn qua ngày 30/06. Không chỉ sửa ngày trên giao dịch thu nợ mà bỏ qua lịch sử tính lãi, phân bổ gốc/lãi và báo cáo phân loại nợ.

## 14. Thẻ và giao dịch clearing đến muộn

Giao dịch thẻ có thể có ngày chủ thẻ thực hiện, ngày ngân hàng phát hành nhận clearing, ngày ghi sổ và ngày settlement. Một giao dịch được cấp phép (authorization) chưa chắc đã được clearing; clearing đến muộn có thể khác số tiền authorization do tiền tip, tỷ giá, điều chỉnh hoặc quy tắc mạng thẻ.

Phải phân biệt:

- Authorization/giữ chỗ hạn mức.
- Clearing/presentment.
- Posting lên tài khoản thẻ hoặc tài khoản thanh toán.
- Settlement với tổ chức thẻ/ngân hàng thanh toán.
- Reversal/void/refund.

Clearing đến muộn không được ghi nhận như giao dịch mua mới nếu cùng mã tham chiếu với authorization đã có. Nếu số tiền clearing khác số tiền giữ chỗ, giải phóng hold cũ và ghi nhận số tiền hợp lệ theo quy tắc thẻ. Không giữ cả hold và posting làm giảm khả dụng hai lần.

## 15. Ngày hạch toán và kỳ kế toán đã đóng

Một sự kiện đến muộn có thể liên quan đến kỳ kế toán đã khóa. Cần phân biệt:

- Kỳ kế toán đang mở và cho phép ghi sổ theo ngày nghiệp vụ hiện tại.
- Kỳ đã chốt nội bộ nhưng chưa phát hành báo cáo.
- Kỳ đã đóng chính thức theo quy trình kế toán.
- Kỳ đã phát hành báo cáo/tài liệu cho cơ quan quản lý hoặc bên liên quan.

Không tự động ghi lùi vào kỳ đã đóng. Nếu chính sách cho phép mở lại kỳ, phải có phê duyệt đúng thẩm quyền, lý do, phạm vi, thời gian mở và dấu vết. Nếu không mở lại, xử lý theo quy tắc điều chỉnh kỳ hiện tại hoặc điều chỉnh sai sót kỳ trước, đồng thời giữ tham chiếu đến ngày/sự kiện gốc.

### Ví dụ sự kiện ngày 30/06 phát hiện ngày 03/07

Ngày 03/07 ngân hàng nhận được xác nhận phí thanh toán 100.000 VND phát sinh ngày 30/06. Kỳ tháng 6 đã đóng.

Cần xác định:

- Phí thuộc nghĩa vụ tháng 6 hay tháng 7?
- Có căn cứ để ghi điều chỉnh kỳ trước không?
- Có cần mở lại kỳ tháng 6 theo thẩm quyền?
- Nếu ghi vào tháng 7, có cần phân loại điều chỉnh kỳ trước trong báo cáo?
- Tác động đến thu nhập, phải thu/phải trả và báo cáo đã phát hành?

Không sửa posting date thành 30/06 một cách thủ công khi kỳ đã đóng. Bút toán điều chỉnh phải có mã, ngày ghi sổ thực tế, ngày hiệu lực kinh tế nếu chính sách yêu cầu và tham chiếu sự kiện gốc.

## 16. Back-value và backdate: khác nhau và cần kiểm soát

Hai khái niệm thường bị nhầm:

- **Back-value:** áp dụng ngày giá trị trong quá khứ theo căn cứ hợp lệ, ảnh hưởng đến tính lãi hoặc hiệu lực tài chính.
- **Backdate posting:** ghi bút toán với ngày hạch toán lùi về ngày trước. Việc này ảnh hưởng kỳ kế toán và báo cáo, cần kiểm soát chặt hơn.

Có thể có trường hợp posting date là ngày hiện tại nhưng value date là ngày trước theo quy tắc. Không vì có back-value mà mặc nhiên được backdate journal vào kỳ đã đóng.

Mọi điều chỉnh cần:

- Mã giao dịch/điều chỉnh và liên kết giao dịch gốc.
- Ngày sự kiện, ngày nhận bằng chứng, posting date và value date.
- Lý do điều chỉnh và căn cứ hợp đồng/quy tắc.
- Số tiền và thành phần gốc/lãi/phí bị ảnh hưởng.
- Người lập, người kiểm tra và người duyệt.
- Kết quả tính lại số dư/lãi/phí và báo cáo.

## 17. Bút toán khi giao dịch đến muộn

Ngày hạch toán muộn không làm thay đổi bản chất bút toán. Nó xác định thời điểm ghi nhận vào sổ. Các tài khoản cụ thể phụ thuộc hệ thống tài khoản của ngân hàng.

### Chuyển tiền ra đã ghi Nợ khách hàng, settlement đến ngày sau

Ngày 30/06:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng | Nợ | 50.000.000 VND |
| Phải trả thanh toán liên ngân hàng/clearing | Có | 50.000.000 VND |

Ngày 01/07 khi quyết toán:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Phải trả thanh toán liên ngân hàng/clearing | Nợ | 50.000.000 VND |
| Tiền gửi thanh toán tại ngân hàng khác/nostro | Có | 50.000.000 VND |

Không ghi Nợ tiền gửi khách hàng lần hai vào ngày 01/07.

### Tiền đến đã nhận nhưng chưa xác định người hưởng

Ngày nhận tiền, nếu đã có tiền thực nhận nhưng thiếu thông tin người thụ hưởng:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Nostro/tiền nhận clearing | Nợ | 12.000.000 VND |
| Tiền nhận chờ xác định người hưởng (suspense liability) | Có | 12.000.000 VND |

Ngày 01/07 khi xác định đúng người nhận và được phép ghi Có:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền nhận chờ xác định người hưởng | Nợ | 12.000.000 VND |
| Tiền gửi khách hàng | Có | 12.000.000 VND |

Không ghi Có khách hàng trước khi đủ căn cứ theo quy tắc. Nếu value date được xác định khác posting date, phải lưu và xử lý riêng.

### Điều chỉnh lãi do value date thay đổi

Nếu điều chỉnh value date làm phát sinh thêm lãi tiền gửi, phải tính lại số lãi theo dư nợ và số ngày thực tế, sau đó ghi nhận chi phí lãi/phải trả lãi và Có tài khoản tiền gửi khách hàng theo quy trình. Nếu lãi đã được ghi nhận trước, điều chỉnh phải giảm/tăng khoản phải trả hoặc chi phí tương ứng, không ghi nhận lãi hai lần.

## 18. Giao dịch đến muộn không được tự động ghi sổ trùng

Khi timeout hoặc file đến lại, phải phân biệt:

| Tình huống | Dấu hiệu | Xử lý |
|---|---|---|
| Retry cùng yêu cầu | Cùng transaction ID/idempotency key và cùng nội dung | Trả trạng thái gốc; không tạo journal mới |
| Cùng mã nhưng đổi số tiền/tài khoản | Payload khác | Báo xung đột; không ghi đè |
| Phản hồi thanh toán đến muộn | Cùng mã lệnh gốc | Cập nhật trạng thái/clearing; không ghi Nợ khách hàng lần hai |
| File batch gửi lại | Cùng mã file hoặc dòng giao dịch đã xử lý | Bỏ qua dòng đã thành công, giữ kết quả cũ |
| Hai giao dịch độc lập | Hai mã giao dịch riêng và chỉ thị riêng | Ghi nhận riêng, dù cùng số tiền và người nhận |
| Hai giao dịch có ngày giá trị giống nhau | Mã và chỉ thị khác nhau | Không gộp chỉ vì cùng ngày giá trị |

### Ví dụ hai lệnh chuyển tiền độc lập

Khách hàng tạo TX-301 và TX-302, mỗi lệnh chuyển 10.000.000 VND cùng một người nhận nhưng thanh toán hai hóa đơn riêng. Cả hai được xác nhận riêng. Ngân hàng phải ghi nhận hai bộ bút toán. Nếu TX-301 bị gửi lại cùng mã do timeout, chỉ trả trạng thái TX-301 và không tạo lần ghi Nợ thứ hai.

## 19. Điều chỉnh khi chứng từ đến sau khi đã ghi sổ

Chứng từ đến muộn có thể xác nhận số tiền, ngày giá trị hoặc đối tượng nhận khác với thông tin tạm ghi trước đó. Không được sửa trực tiếp bút toán đã ghi mà không có dấu vết.

Quy trình:

1. Liên kết chứng từ mới với giao dịch/journal gốc.
2. Xác định trường nào khác và lý do.
3. Xác định giao dịch gốc có đúng theo dữ liệu đã biết tại thời điểm ghi sổ không.
4. Xác định điều chỉnh là tăng/giảm tiền, thay đổi ngày giá trị, đổi tài khoản hoặc chỉ cập nhật trạng thái.
5. Kiểm tra kỳ kế toán mở/đóng và thẩm quyền.
6. Tạo bút toán điều chỉnh/đảo nếu có thay đổi số tiền.
7. Tính lại lãi/phí/số dư theo ngày hiệu lực.
8. Cập nhật sao kê/báo cáo và thông báo nếu cần.

Nếu chỉ nhận được xác nhận settlement cho một giao dịch đã ghi Nợ đúng, không tạo bút toán mới vào tài khoản khách hàng. Chỉ cập nhật clearing/nostro và trạng thái thanh toán.

## 20. Đối soát cuối ngày khi có giao dịch đến muộn

Đối soát cần tách dữ liệu theo posting date, value date, settlement date và business date. Một giao dịch có thể thuộc các ngày khác nhau ở các báo cáo khác nhau, nhưng phải có giải thích và tham chiếu.

### Đối soát danh sách lệnh

- Mã giao dịch và mã yêu cầu nguồn.
- Kênh, thời điểm khởi tạo và tiếp nhận.
- Cut-off áp dụng và business date.
- Ngày hạch toán, ngày giá trị và ngày quyết toán.
- Số tiền, đồng tiền và phí.
- Trạng thái phê duyệt, ghi sổ và thanh toán.

### Đối soát sổ phụ và GL

- Sổ phụ khách hàng ghi nhận đúng posting date.
- GL có journal cân bằng cùng mã giao dịch.
- Ngày giá trị được lưu riêng nếu khác posting date.
- Giao dịch hold không bị tính như bút toán đã post.
- Clearing/nostro khớp các lệnh đang chờ hoặc đã settlement.
- Lãi/phí được tính lại nếu ngày giá trị thay đổi.

### Đối soát giao dịch đến muộn

Tạo danh sách riêng:

- Giao dịch nhận sau cut-off.
- Giao dịch có value date khác posting date.
- File/batch đến sau giờ nhận.
- Settlement chưa về.
- Phản hồi timeout hoặc đến muộn.
- Giao dịch cần back-value/backdate.
- Giao dịch ảnh hưởng kỳ đã đóng.

Mỗi dòng phải có lý do, căn cứ ngày, người duyệt ngoại lệ (nếu cần), tác động số dư/lãi/phí, người xử lý và hạn hoàn tất.

## 21. Xử lý clearing và suspense khi kết quả đến muộn

Clearing và suspense thường giữ số dư khi một phần của nghiệp vụ đã xảy ra nhưng bước tiếp theo chưa hoàn tất.

### Clearing

Nếu ngân hàng đã ghi Nợ khách hàng và Có phải trả clearing ngày 30/06, nhưng settlement chỉ đến ngày 01/07, số dư clearing cuối ngày 30/06 phải khớp các lệnh chưa quyết toán. Ngày 01/07, khi nhận bằng chứng settlement, ghi Nợ clearing/Có nostro. Không giữ clearing sau khi đã có bút toán quyết toán hợp lệ.

### Suspense

Nếu tiền đến ngày 30/06 nhưng thông tin người nhận chỉ được xác minh ngày 01/07, khoản tiền có thể được giữ trong suspense đến khi đủ căn cứ. Khi xác minh, ghi Nợ suspense/Có tiền gửi khách hàng. Nếu value date của khoản tiền là 30/06 theo quy tắc, phải xử lý lãi/hiệu lực tài chính tương ứng; không thay posting date chỉ để khớp value date.

### Tuổi tồn

Mỗi khoản clearing/suspense phải có ngày phát sinh, ngày nhận thông tin bổ sung, số ngày tồn, mã giao dịch, đồng tiền, chủ xử lý và thời hạn. Khoản tồn quá hạn phải được phân loại/escalate theo chính sách; không tự động đảo chỉ vì quá một số ngày.

## 22. Ảnh hưởng đến lãi, phí và phân loại quá hạn

Ngày giá trị có thể tác động đến:

- Lãi tiền gửi phải trả khách hàng.
- Lãi cho vay phải thu.
- Phí trả nợ, phí chậm trả hoặc phí giao dịch.
- Ngày đến hạn và số ngày quá hạn (DPD).
- Số dư cuối ngày và báo cáo quản trị.
- Tỷ giá và chênh lệch ngoại tệ.

Nếu posting date là 01/07 nhưng value date là 30/06, hệ thống phải tính lại phần lãi/phí bị ảnh hưởng theo quy tắc. Không tính lãi từ posting date khi hợp đồng yêu cầu value date, và cũng không dùng value date quá khứ nếu chưa có căn cứ.

### Ví dụ lãi tiền gửi

Số dư đủ điều kiện hưởng lãi là 100.000.000 VND, lãi suất 3%/năm, cơ sở Actual/365. Nếu value date được điều chỉnh sớm hơn một ngày, lãi tăng thêm minh họa:

100.000.000 × 3% × 1 / 365 ≈ 8.219 VND.

Đây là phép tính minh họa trước làm tròn/thuế và giả định không có thay đổi số dư khác. Phải dùng cơ sở ngày và quy tắc làm tròn của sản phẩm.

### Ví dụ lãi vay và DPD

Khoản vay đến hạn 30/06. Batch thu nợ ghi nhận tiền ngày 01/07 nhưng ngân hàng xác minh được lệnh thu đủ điều kiện và value date hợp lệ là 30/06 theo chính sách. Hệ thống phải phân bổ lại gốc/lãi theo ngày giá trị, tính lại DPD và phí/lãi quá hạn nếu phát sinh. Nếu value date là 01/07, không được xóa một ngày quá hạn chỉ vì khách hàng tạo lệnh trước đó.

## 23. Phê duyệt ngoại lệ và trách nhiệm điều chỉnh ngày

Không phải nhân viên vận hành nào cũng có quyền sửa posting date hoặc value date. Phân quyền phải theo mức độ tác động:

| Loại xử lý | Kiểm soát cần có |
|---|---|
| Áp dụng cut-off tự động theo quy tắc chuẩn | Cấu hình đã phê duyệt, lưu phiên bản và lịch hiệu lực |
| Điều chỉnh value date do lỗi ngân hàng | Chứng cứ, tính lại lãi/phí, người lập/kiểm tra/duyệt theo ngưỡng |
| Backdate posting trong kỳ đang mở | Căn cứ nghiệp vụ và quyền điều chỉnh ngày |
| Điều chỉnh liên quan kỳ đã đóng | Phê duyệt kế toán cấp cao; mở lại kỳ nếu chính sách cho phép hoặc ghi điều chỉnh kỳ hiện tại |
| Sửa ngày cho giao dịch ngoại tệ | Kiểm tra ngày giá trị, tỷ giá, thị trường và rủi ro FX |
| Điều chỉnh ngày thu nợ/DPD | Căn cứ ngày đến hạn, ngày nhận tiền, value date và hợp đồng |

Mọi thay đổi cần lưu:

- Giá trị ngày cũ và ngày mới.
- Loại ngày được sửa: posting, value, business hay settlement.
- Lý do, chứng từ và mã giao dịch.
- Tác động tiền/lãi/phí/DPD/báo cáo.
- Người lập, người duyệt, thời điểm và phiên bản quy tắc.

Không cho phép sửa trực tiếp timestamp gốc hoặc xóa lịch sử. Nếu cần điều chỉnh, tạo sự kiện mới có liên kết.

## 24. Tải cao, độ trễ và tính đúng của ngày hạch toán

Cuối tháng, cuối quý hoặc cuối năm, lượng giao dịch đến sau cut-off và file/batch trễ có thể tăng. Hệ thống phải giữ đúng quan hệ giữa ngày nhận, business date, posting date, value date và settlement date.

Yêu cầu nghiệp vụ:

- Mỗi giao dịch có mã duy nhất và giữ nguyên timestamp nguồn.
- Mỗi timestamp có múi giờ/offset hoặc quy tắc chuẩn hóa rõ ràng.
- Cut-off được quản lý theo kênh, loại giao dịch, đồng tiền và lịch ngày làm việc.
- Lệnh sau cut-off được phân loại business date nhất quán.
- Phản hồi đến muộn cập nhật giao dịch gốc; không tạo giao dịch mới.
- Posting date và value date được lưu riêng.
- Back-value/backdate phải có căn cứ, phê duyệt và dấu vết.
- Kỳ kế toán đã đóng không nhận bút toán lùi nếu chưa được mở lại đúng thẩm quyền.
- File/batch gửi lại không post lại dòng đã thành công.
- Giao dịch chờ settlement được đối chiếu qua clearing/nostro.
- Lãi, phí, DPD và số dư theo ngày được tính lại khi value date thay đổi.
- Báo cáo cuối ngày phân biệt giao dịch mới đến muộn, phản hồi đến muộn, settlement muộn và điều chỉnh kỳ trước.

### Ví dụ batch đến sau cut-off

File PAYROLL-0630 gồm 500 khoản chi lương, tổng 5.000.000.000 VND. File được tạo 16:50 ngày 30/06 nhưng ngân hàng nhận 17:15, sau cut-off 17:00. Trong đó:

- 480 dòng đủ điều kiện và có ngày giá trị 01/07.
- 10 dòng sai tài khoản thụ hưởng.
- 5 dòng trùng mã giao dịch đã xử lý trước.
- 5 dòng cần tra soát do phản hồi thanh toán chưa rõ.

Kết quả xử lý phải:

- Phân loại file theo business date nhận sau cut-off theo quy tắc.
- Ghi nhận 480 dòng đủ điều kiện theo ngày hạch toán/ngày giá trị tương ứng.
- Từ chối 10 dòng sai thông tin, không tạo bút toán tiền.
- Không ghi lại 5 dòng trùng đã xử lý.
- Giữ 5 dòng chưa rõ ở trạng thái tra soát theo mã gốc.
- Đối chiếu số dòng, tổng số tiền, phí và tổng Nợ/Có theo từng trạng thái.

Không gộp 500 dòng thành một giao dịch duy nhất nếu từng dòng có trạng thái và ngày giá trị riêng.

### Độ trễ và SLA

Theo dõi riêng:

1. Độ trễ từ khởi tạo đến tiếp nhận.
2. Độ trễ từ tiếp nhận đến phân loại business date.
3. Độ trễ từ đủ điều kiện đến posting.
4. Độ trễ từ posting đến đồng bộ sổ phụ/GL.
5. Độ trễ từ gửi lệnh đến settlement.
6. Độ trễ từ nhận file đến hoàn tất batch.
7. Thời gian tra soát phản hồi đến muộn.
8. Thời gian xử lý điều chỉnh value date/backdate.

SLA nên đo p95/p99 theo kênh và sản phẩm; tỷ lệ lệnh bị chuyển business date, tỷ lệ sai posting/value date, số clearing/suspense quá hạn, tỷ lệ batch trễ, giao dịch retry bị post trùng và thời gian cập nhật báo cáo cuối ngày. Không đánh giá đạt chỉ bằng tốc độ nhận lệnh nếu ngày hạch toán và số dư không chính xác.

## 25. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra căn cứ ngày hạch toán và cách xử lý giao dịch đến muộn. Giờ cut-off, lịch nghỉ, ngày giá trị, quyền backdate và quy tắc kỳ kế toán phải lấy từ sản phẩm/chính sách có hiệu lực.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| BD-01 | Lệnh được tạo trước cut-off và tiếp nhận hợp lệ trước cut-off | Phân loại business date theo quy tắc của kênh |
| BD-02 | Lệnh được tạo trước cut-off nhưng ngân hàng nhận sau cut-off | Dùng mốc tiếp nhận/đủ điều kiện được quy định; không mặc định ngày tạo lệnh |
| BD-03 | Lệnh được nhận sau cut-off | Chuyển sang business date phù hợp hoặc xử lý theo ngoại lệ có căn cứ |
| BD-04 | Lệnh còn chờ phê duyệt tại cut-off | Chỉ xác định ngày theo mốc đủ điều kiện được quy định; không coi lệnh nháp là giao dịch đã nhận |
| BD-05 | Timestamp đến từ đối tác ở múi giờ khác | Chuẩn hóa múi giờ và xác định business date theo lịch/múi giờ áp dụng |
| BD-06 | Ngày tạo, ngày tiếp nhận, posting date và value date khác nhau | Lưu riêng đủ các trường, không ghi đè lẫn nhau |
| BD-07 | Ngày nghỉ của ngân hàng khác ngày hoạt động của hệ thống thanh toán | Áp dụng đúng lịch theo loại giao dịch/đồng tiền |
| BD-08 | Lệnh chuyển tiền sau cut-off được gửi ngày làm việc tiếp theo | Hiển thị đúng ngày tiếp nhận, posting và settlement |
| BD-09 | Khách hàng nộp tiền mặt sau cut-off nhưng quầy đã nhận tiền thực tế | Có chứng từ nhận tiền và ngày hạch toán/value date theo chính sách |
| BD-10 | Chuyển liên ngân hàng đã ghi Nợ ngày 30/06, settlement ngày 01/07 | Ngày 01/07 chỉ tất toán clearing/nostro; không ghi Nợ khách hàng lần hai |
| BD-11 | Ngân hàng chỉ ghi Nợ khi gửi lệnh ngày 01/07 | Không hiển thị như đã ghi Nợ ngày 30/06 |
| BD-12 | Phản hồi thành công đến muộn cho lệnh gốc | Cập nhật trạng thái giao dịch gốc; không tạo journal mới |
| BD-13 | Phản hồi thất bại đến muộn sau khi đã tạo hold | Giải phóng hold theo trạng thái; không tạo bút toán hoàn nếu chưa ghi Nợ |
| BD-14 | Phản hồi đến muộn sau khi đã ghi Nợ | Tra soát/settlement theo mã gốc; không ghi Nợ thêm |
| BD-15 | File batch đến sau cut-off | Phân loại business date theo thời điểm nhận và quy tắc file |
| BD-16 | File có ngày giá trị riêng cho từng dòng | Giữ value date từng dòng; không thay bằng ngày file đến |
| BD-17 | Đối tác gửi lại cùng file do không nhận ACK | Nhận diện file/dòng trùng; không post lại dòng đã thành công |
| BD-18 | File mới có mã khác nhưng chứa dòng giao dịch cũ | Đối chiếu transaction ID từng dòng và tránh ghi trùng |
| BD-19 | Batch có dòng hợp lệ, dòng lỗi và dòng pending | Tách trạng thái và tổng tiền theo từng nhóm |
| BD-20 | Tiền đến nhưng thiếu thông tin người thụ hưởng | Ghi vào suspense/chờ xử lý; không ghi Có tài khoản suy đoán |
| BD-21 | Thông tin người nhận được xác minh ngày kế tiếp | Chuyển suspense sang tài khoản khách hàng bằng journal liên kết |
| BD-22 | Value date hợp lệ sớm hơn posting date | Tính lãi/hiệu lực theo value date và giữ posting date thực tế |
| BD-23 | Khách hàng yêu cầu back-value không có chứng cứ | Từ chối điều chỉnh hoặc yêu cầu căn cứ; không sửa ngày theo yêu cầu đơn thuần |
| BD-24 | Back-value do lỗi xử lý ngân hàng được xác nhận | Có phê duyệt, tính lại lãi/phí và lưu lịch sử ngày cũ/mới |
| BD-25 | Backdate posting trong kỳ kế toán đang mở | Chỉ thực hiện theo quyền và căn cứ được quy định |
| BD-26 | Yêu cầu backdate vào kỳ đã đóng | Không ghi lùi nếu chưa được mở lại đúng thẩm quyền; áp dụng quy tắc điều chỉnh kỳ trước |
| BD-27 | Giao dịch phát hiện sau khi báo cáo kỳ đã phát hành | Có hồ sơ điều chỉnh, tham chiếu kỳ gốc và đánh giá tác động báo cáo |
| BD-28 | Thu nợ đến hạn 30/06 nhưng batch chạy 01/07 | Xác định value date theo hợp đồng/chính sách; tính lại phân bổ, DPD và phí nếu cần |
| BD-29 | Value date khoản thu nợ được xác nhận là 30/06 | Tính lại dư nợ quá hạn/DPD theo quy tắc và lưu căn cứ |
| BD-30 | Value date khoản thu nợ là 01/07 | Không xóa ngày quá hạn 30/06 nếu hợp đồng quy định |
| BD-31 | Giao dịch thẻ được cấp phép ngày trước, clearing đến ngày sau | Phân biệt authorization, clearing, posting và settlement |
| BD-32 | Clearing thẻ đến muộn cùng mã authorization | Không ghi nhận như giao dịch mua mới trùng; xử lý hold và posting đúng |
| BD-33 | Số tiền clearing khác số tiền hold | Giải phóng hold cũ và ghi nhận số tiền hợp lệ theo quy tắc thẻ |
| BD-34 | Giao dịch FX có value date khác trade/posting date | Dùng đúng tỷ giá, lịch thị trường và ngày giá trị |
| BD-35 | Phí được xác nhận sau ngày phát sinh | Xác định kỳ và posting date theo chính sách; giữ ngày sự kiện gốc |
| BD-36 | Giao dịch cùng transaction ID được retry sau timeout | Trả trạng thái gốc; không tạo bút toán hoặc ngày hạch toán mới |
| BD-37 | Cùng mã nhưng thay số tiền/tài khoản | Báo xung đột; không ghi đè giao dịch gốc |
| BD-38 | Hai giao dịch độc lập có cùng ngày giá trị và số tiền | Ghi nhận riêng theo mã và chỉ thị; không gộp |
| BD-39 | Giao dịch đến muộn làm thay đổi lãi tiền gửi | Tính lại lãi theo value date và cơ sở ngày của sản phẩm |
| BD-40 | Giao dịch đến muộn làm thay đổi lãi vay/phí chậm trả | Tính lại lãi, phí và DPD theo hợp đồng, không chỉ sửa posting date |
| BD-41 | Giao dịch đã ghi Nợ, settlement chưa về cuối ngày | Clearing còn treo khớp danh sách giao dịch chưa settlement |
| BD-42 | Settlement về ngày kế tiếp | Ghi Nợ clearing/Có nostro theo đúng mã; không tác động lại sổ phụ khách hàng |
| BD-43 | Suspense tồn qua ngày nghiệp vụ | Có tuổi tồn, chủ xử lý, thời hạn và trạng thái tra soát |
| BD-44 | Đối soát posting date với GL | Journal thuộc đúng ngày hạch toán/kỳ kế toán và cân bằng |
| BD-45 | Đối soát value date với tính lãi | Số dư theo ngày và lãi khớp quy tắc sản phẩm |
| BD-46 | Báo cáo cuối ngày có giao dịch đến muộn | Phân loại riêng lệnh đến muộn, phản hồi muộn, settlement muộn và điều chỉnh |
| BD-47 | Một batch chạy lại sau timeout | Dòng đã post không bị ghi lần hai; dòng pending được tra soát theo mã gốc |
| BD-48 | Hai giao dịch đồng thời qua cut-off | Mỗi giao dịch có business date, posting date và trạng thái riêng theo thời điểm đủ điều kiện |
| BD-49 | Điều chỉnh ngày làm thay đổi số dư/lãi/phí | Có người lập/duyệt, lý do, chứng từ, số tiền trước/sau và liên kết giao dịch gốc |
| BD-50 | Tải cao cuối tháng/cuối năm | p95/p99, tỷ lệ sai ngày, clearing/suspense tồn và giao dịch post trùng được theo dõi; số dư vẫn đúng |

### Những lỗi nghiệp vụ cần tránh

- Dùng ngày khách hàng tạo lệnh thay cho ngày tiếp nhận hoặc ngày hạch toán mà không kiểm tra quy tắc.
- Coi cut-off là một mốc giống nhau cho mọi kênh, đồng tiền và loại giao dịch.
- Nhầm ngày hạch toán với ngày giá trị hoặc ngày quyết toán.
- Lấy ngày nhận phản hồi muộn làm ngày của một giao dịch mới.
- Ghi Nợ tài khoản khách hàng lần hai khi settlement đến ngày kế tiếp.
- Thay ngày giá trị mà không tính lại lãi, phí, DPD và số dư theo ngày.
- Back-value/backdate chỉ theo yêu cầu khách hàng, không có căn cứ/phê duyệt.
- Ghi lùi vào kỳ kế toán đã đóng mà không có quy trình mở lại/điều chỉnh.
- Coi file đến muộn là một giao dịch duy nhất, bỏ qua ngày và trạng thái từng dòng.
- Chạy lại batch khiến dòng đã thành công bị ghi sổ trùng.
- Gộp hai giao dịch độc lập vì cùng số tiền hoặc cùng ngày giá trị.
- Tự giải phóng clearing/suspense chỉ vì giao dịch đã qua một ngày.
- Dùng timestamp không có múi giờ để xác định business date.
- Đánh giá SLA chỉ theo thời gian nhận lệnh mà không kiểm tra tính đúng của posting/value date.

Ngày hạch toán đúng phải phản ánh thời điểm ghi nhận kế toán theo quy tắc của ngân hàng và trạng thái kỳ sổ; ngày giá trị phải phản ánh hiệu lực tài chính theo hợp đồng/scheme; ngày quyết toán phải phản ánh thời điểm nghĩa vụ tiền giữa các bên được hoàn tất. Khi giao dịch đến muộn, ngân hàng cần giữ nguyên timestamp và mã gốc, xác định từng mốc theo căn cứ, ghi bút toán đúng một lần, điều chỉnh lãi/phí nếu có và đối soát clearing/suspense đến khi kết quả cuối cùng rõ ràng.
