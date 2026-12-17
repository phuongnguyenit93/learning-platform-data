# Điều chỉnh hồi tố ảnh hưởng đến số dư, lãi và sao kê

Điều chỉnh hồi tố là việc sửa một thông tin hoặc kết quả nghiệp vụ đã được ghi nhận trước đó nhưng sau kiểm tra phát hiện sai lệch. Trong ngân hàng, sai lệch có thể làm thay đổi số dư tiền gửi, dư nợ, lãi phải thu/lãi phải trả, phí, ngày giá trị hoặc nội dung sao kê. Việc sửa phải khôi phục kết quả nghiệp vụ đúng, đồng thời giữ được dấu vết của giao dịch và quyết định ban đầu.

Hồi tố không có nghĩa là xóa giao dịch cũ, sửa thẳng số dư lịch sử hoặc làm cho hệ thống thể hiện như lỗi chưa từng xảy ra. Giao dịch gốc, bút toán gốc, sao kê đã phát hành và lịch sử phê duyệt phải còn truy vết được. Phần sửa được ghi nhận bằng sự kiện điều chỉnh, bút toán đảo/điều chỉnh và phiên bản sao kê phù hợp.

Bài này tập trung vào ảnh hưởng của điều chỉnh hồi tố đến:

- Số dư sổ cái và số dư khả dụng của tài khoản tiền gửi.
- Dư nợ gốc, lãi phải thu và lịch trả nợ của khoản vay.
- Lãi tiền gửi/lãi cho vay được tính theo ngày giá trị.
- Phí, thuế và các khoản phải thu/phải trả liên quan.
- Sao kê đã phát hành và lịch sử giao dịch khách hàng nhìn thấy.
- Đối soát clearing, Nostro, sổ phụ và sổ cái.

## 1. Phân biệt các mốc thời gian

Điều chỉnh hồi tố thường phát sinh vì một giao dịch có nhiều mốc thời gian. Không được dùng một trường ngày duy nhất để thay thế tất cả.

| Mốc thời gian | Ý nghĩa nghiệp vụ | Có thể thay đổi khi điều chỉnh? |
|---|---|---|
| Ngày/giờ tạo lệnh | Thời điểm khách hàng hoặc nhân viên khởi tạo yêu cầu | Không sửa lịch sử tạo lệnh; có thể lưu sự kiện sửa riêng |
| Ngày giao dịch (transaction date) | Ngày giao dịch được thực hiện theo kênh/nghiệp vụ | Chỉ điều chỉnh khi có căn cứ và đúng thẩm quyền |
| Ngày ghi sổ (posting date) | Ngày bút toán được ghi vào sổ kế toán | Phải tuân theo kỳ kế toán đang mở/đã khóa |
| Ngày giá trị (value date) | Ngày hiệu lực dùng để tính lãi hoặc xác định giá trị tiền theo sản phẩm | Có thể điều chỉnh hồi tố theo chính sách và bằng chứng |
| Ngày phát hiện sai lệch | Ngày ngân hàng/khách hàng phát hiện lỗi | Không được ghi lùi |
| Ngày yêu cầu điều chỉnh | Ngày yêu cầu sửa được tiếp nhận | Không được ghi lùi |
| Ngày phê duyệt điều chỉnh | Thời điểm người có thẩm quyền chấp thuận | Không được ghi lùi |
| Ngày phát hành sao kê sửa đổi | Ngày bản sao kê điều chỉnh được phát hành | Không thay thế ngày phát hành bản gốc |

Ví dụ: giao dịch được phát hiện ghi sai ngày giá trị 15/06 vào ngày 02/07. Ngân hàng có thể xác định ngày giá trị đúng là 14/06 nếu hồ sơ chứng minh, nhưng ngày phát hiện, ngày phê duyệt và ngày ghi nhận điều chỉnh vẫn phải là ngày thực tế trong tháng 7. Không được sửa dấu thời gian kiểm toán thành ngày 14/06.

### 1.1. Ngày giá trị và ngày ghi sổ có mục đích khác nhau

- Ngày giá trị ảnh hưởng cách tính lãi, số dư tính lãi và hiệu lực tiền theo sản phẩm.
- Ngày ghi sổ phản ánh thời điểm bút toán được ghi vào kỳ kế toán.
- Ngày phát hiện/phê duyệt phản ánh thời điểm kiểm soát và trách nhiệm xử lý.

Nếu kỳ kế toán đã khóa, không tự ghi bút toán vào kỳ cũ chỉ vì ngày giá trị cần điều chỉnh về quá khứ. Cần áp dụng quy trình mở lại kỳ hoặc ghi nhận điều chỉnh ở kỳ hiện tại theo chính sách kế toán; phần ngày giá trị và tính lãi được xử lý riêng theo quy định áp dụng.

## 2. Các loại điều chỉnh hồi tố

| Loại sai lệch | Ví dụ | Phạm vi cần đánh giá |
|---|---|---|
| Sai số tiền | Ghi Nợ 100 triệu nhưng chỉ thị hợp lệ là 90 triệu | Tiền gửi, clearing, phí, sao kê, lãi |
| Sai tài khoản | Ghi Có nhầm người thụ hưởng hoặc hạch toán nhầm tài khoản trung gian | Số dư các tài khoản, quyền sở hữu tiền, sao kê |
| Sai ngày giá trị | Giao dịch có ngày hiệu lực muộn/sớm hơn ngày đúng | Lãi tiền gửi/cho vay, phí theo ngày, sao kê |
| Sai ngày ghi sổ/kỳ kế toán | Bút toán vào sai kỳ | Sổ cái, báo cáo kỳ, quy trình kỳ đã khóa |
| Sai phân loại | Ghi vào tài khoản phí thay vì tài khoản phải thu hoặc clearing | Báo cáo kế toán, thu nhập/chi phí, đối soát |
| Sai lãi | Tính sai số ngày, lãi suất, dư nợ hoặc cơ sở ngày | Lãi phải thu/phải trả, số dư khách hàng, lịch trả nợ |
| Sai phí/thuế | Thu trùng phí hoặc tính sai thuế | Tiền gửi, thu nhập phí, thuế phải nộp |
| Giao dịch trùng | Một lệnh bị ghi sổ hai lần do retry | Số dư, clearing, phí, trạng thái giao dịch |
| Thiếu giao dịch | Lệnh hợp lệ đã thực hiện nhưng thiếu bút toán | Tiền gửi, clearing, sao kê và đối soát |
| Sai nội dung sao kê | Tài khoản/số tiền/ngày hiển thị sai nhưng bút toán đúng | Lịch sử hiển thị và bản sao kê |

Không phải mọi lỗi đều cần đảo toàn bộ giao dịch. Nếu chỉ sai phí hoặc một cấu phần, có thể cần bút toán điều chỉnh phần chênh lệch. Nếu sai đối tượng hoặc sai bản chất bút toán, có thể cần đảo phần sai và ghi lại phần đúng. Quyết định phụ thuộc sự kiện thực tế đã xảy ra, trạng thái thanh toán bên ngoài và chính sách kế toán.

## 3. Nguyên tắc khi điều chỉnh hồi tố

1. **Giữ giao dịch gốc:** không xóa hoặc ghi đè giao dịch/bút toán đã có hiệu lực.
2. **Liên kết điều chỉnh với bản gốc:** mọi bút toán sửa phải có mã giao dịch gốc, journal gốc và lý do.
3. **Tách ngày hiệu lực và ngày ghi nhận:** ngày giá trị có thể hồi tố; ngày thao tác, phê duyệt và ghi nhận điều chỉnh phản ánh thời điểm thực tế.
4. **Bảo đảm cân bằng:** mỗi bút toán điều chỉnh vẫn phải có tổng Nợ bằng tổng Có.
5. **Đánh giá đủ tác động:** xem xét số dư, lãi, phí, thuế, clearing, sao kê và báo cáo liên quan.
6. **Phê duyệt độc lập:** người yêu cầu/lập điều chỉnh không tự phê duyệt nếu chính sách yêu cầu maker-checker.
7. **Không tạo giao dịch mới ngoài ý muốn:** điều chỉnh sai lệch của lệnh gốc không được biến thành một lệnh thanh toán mới.
8. **Thông báo rõ ràng:** khách hàng phải hiểu số dư/lãi/sao kê nào được điều chỉnh và vì sao.
9. **Đối soát sau điều chỉnh:** xác minh sổ phụ, sổ chi tiết, sổ cái và đối tác đã khớp.
10. **Lưu dấu vết không thể âm thầm thay đổi:** giữ người thực hiện, thời điểm, bằng chứng, trước/sau và người phê duyệt.

## 4. Quy trình xử lý một yêu cầu điều chỉnh

Một hồ sơ điều chỉnh tham chiếu có thể đi qua các bước:

1. **Tiếp nhận:** ghi mã yêu cầu, người yêu cầu, thời điểm, giao dịch/tài khoản liên quan và nội dung khiếu nại/phát hiện.
2. **Đối chiếu bản gốc:** lấy chỉ thị khách hàng, trạng thái giao dịch, journal, sao kê, clearing và bằng chứng đối tác.
3. **Xác định sai lệch:** phân loại sai số tiền, sai ngày giá trị, sai tài khoản, sai lãi/phí hay sai hiển thị.
4. **Tính tác động:** xác định số dư đúng, lãi chênh lệch, phí/thuế, tài khoản đối ứng và kỳ kế toán.
5. **Lập phương án:** điều chỉnh chênh lệch, đảo và ghi lại, điều chỉnh ngày giá trị, hoặc chỉ sửa dữ liệu hiển thị.
6. **Kiểm tra độc lập:** checker xác minh phép tính, căn cứ và tác động tới tài khoản liên quan.
7. **Phê duyệt:** người có thẩm quyền chấp thuận theo số tiền, loại sai lệch và rủi ro.
8. **Ghi nhận điều chỉnh:** tạo bút toán/sự kiện mới có liên kết với giao dịch gốc.
9. **Tính lại lãi và số dư:** chạy lại phần bị ảnh hưởng theo ngày giá trị đúng.
10. **Cập nhật sao kê/lịch sử:** phát hành bản điều chỉnh hoặc thông tin bổ sung theo chính sách.
11. **Đối soát:** xác nhận số dư, journal, clearing và các báo cáo đã khớp.
12. **Đóng hồ sơ:** lưu bằng chứng, thông báo khách hàng, người xử lý và thời điểm hoàn tất.

Không đóng hồ sơ chỉ vì số dư hiện tại đã đúng. Cần xác nhận lãi, phí, sao kê và báo cáo liên quan cũng đã được xử lý.

## 5. Chọn cách sửa: điều chỉnh chênh lệch hay đảo và ghi lại

### 5.1. Điều chỉnh phần chênh lệch

Phù hợp khi:

- Bản chất giao dịch gốc đúng.
- Chỉ một phần số tiền, phí, lãi hoặc phân loại cần sửa.
- Các chân thanh toán đã quyết toán và không cần tạo lại dòng tiền bên ngoài.
- Có thể xác định chính xác phần chênh lệch và tài khoản đối ứng.

Ví dụ khách hàng bị ghi Nợ thừa 10 triệu nhưng khoản thanh toán bên ngoài đúng là 90 triệu. Ngân hàng có thể ghi bút toán điều chỉnh 10 triệu để tăng lại tiền gửi khách hàng và giảm phần nghĩa vụ clearing bị ghi thừa, nếu trạng thái clearing thực tế chứng minh khoản 10 triệu chưa được thanh toán.

### 5.2. Đảo bút toán và ghi lại

Phù hợp khi:

- Bút toán gốc dùng sai tài khoản đối tượng hoặc sai bản chất.
- Cấu trúc Nợ/Có không thể sửa bằng một khoản chênh lệch đơn giản.
- Cần hủy hiệu lực toàn bộ bút toán sai và tạo bộ bút toán đúng.

Bút toán đảo phải tham chiếu journal gốc. Bút toán ghi lại phải có mã điều chỉnh riêng và liên kết với cùng giao dịch nghiệp vụ. Nếu giao dịch đã quyết toán qua ngân hàng khác, không được đảo giả tạo chân Nostro/clearing đã thực sự phát sinh; chỉ điều chỉnh phần sổ sách sai và xử lý dòng tiền thực tế theo hồ sơ riêng.

### 5.3. Chỉ sửa dữ liệu hiển thị

Nếu sổ cái, subledger và số dư đều đúng nhưng mô tả sao kê bị sai, không tạo bút toán tiền. Tạo sự kiện sửa nội dung hiển thị, lưu giá trị cũ/mới, lý do, người phê duyệt và phiên bản sao kê nếu cần phát hành lại.

## 6. Ví dụ sửa sai số tiền chuyển tiền

Giả sử chỉ thị hợp lệ là 90.000.000 đồng, nhưng ngân hàng ghi Nợ khách hàng A 100.000.000 đồng. Kiểm tra clearing cho thấy ngân hàng chỉ thực sự thanh toán 90.000.000 đồng; phần 10 triệu còn lại là nghĩa vụ clearing bị ghi tăng sai.

### 6.1. Bút toán ban đầu bị ghi sai

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng A | 100.000.000 | |
| Phải trả thanh toán/clearing | | 100.000.000 |

### 6.2. Quyết toán thực tế 90 triệu

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán/clearing | 90.000.000 | |
| Tiền gửi tại ngân hàng đại lý (Nostro) | | 90.000.000 |

Sau hai bút toán, clearing còn số Có 10 triệu, thể hiện phần nghĩa vụ bị ghi thừa.

### 6.3. Điều chỉnh phần ghi thừa 10 triệu

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán/clearing | 10.000.000 | |
| Tiền gửi thanh toán khách hàng A | | 10.000.000 |

Kết quả:

- Khách hàng A chỉ bị giảm tiền gửi ròng 90 triệu.
- Clearing hết số dư liên quan đến giao dịch.
- Nostro giảm đúng 90 triệu theo quyết toán thực tế.
- Journal gốc vẫn còn; journal điều chỉnh 10 triệu có liên kết tới journal gốc.

Nếu thực tế ngân hàng đã chuyển đủ 100 triệu cho người nhận, không được dùng bút toán trên để làm như chỉ chuyển 90 triệu. Khi đó cần điều tra khoản 10 triệu đã đi đâu, trách nhiệm thu hồi/đòi lại và cách xử lý số tiền khách hàng bị ghi Nợ theo hợp đồng.

## 7. Ví dụ sửa sai tài khoản người thụ hưởng

Khách hàng A chuyển nội bộ 50 triệu cho tài khoản C, nhưng ngân hàng ghi Có nhầm tài khoản B. Tiền đã bị ghi Nợ A và ghi Có B.

### 7.1. Bút toán gốc

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng A | 50.000.000 | |
| Tiền gửi thanh toán khách hàng B | | 50.000.000 |

### 7.2. Điều chỉnh chuyển phần ghi Có sai từ B sang C

Sau khi xác minh quyền sở hữu, tình trạng tiền và thẩm quyền điều chỉnh:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng B | 50.000.000 | |
| Tiền gửi thanh toán khách hàng C | | 50.000.000 |

Kết quả:

- A vẫn bị ghi Nợ 50 triệu đúng theo chỉ thị.
- B được giảm lại 50 triệu do đã nhận nhầm.
- C được ghi Có 50 triệu.
- Giao dịch điều chỉnh có mã riêng và liên kết giao dịch gốc.

Nếu B đã rút/chuyển tiền hoặc tài khoản không đủ số dư, ngân hàng không được mặc nhiên ghi Nợ B làm số dư âm trái thỏa thuận. Phải áp dụng quy trình thu hồi tiền ghi Có nhầm, xử lý tranh chấp và trách nhiệm theo quy định.

## 8. Điều chỉnh ngày giá trị và tính lại lãi tiền gửi

Lãi tiền gửi có thể dựa trên số dư đủ điều kiện theo từng ngày. Nếu một giao dịch bị ghi sai ngày giá trị, cần tính lại số dư tính lãi cho toàn bộ khoảng thời gian bị ảnh hưởng.

### 8.1. Ví dụ ghi Nợ sớm hơn ngày đúng

Giả định:

- Tài khoản thanh toán/tiền gửi được tính lãi theo số dư cuối ngày.
- Ngân hàng ghi Nợ nhầm 10.000.000 đồng với ngày giá trị 15/06.
- Ngày giá trị đúng theo bằng chứng là 01/07.
- Lãi suất năm 3,65%.
- Cơ sở tính lãi 365 ngày.
- Khoảng thời gian bị giảm số dư tính lãi sai là 16 ngày từ 15/06 đến hết 30/06.

Lãi thiếu cho khách hàng:

\[
10.000.000\times3,65\%\times\frac{16}{365}
=16.000\text{ đồng}
\]

Nếu quy tắc sản phẩm tính ngày đầu/cuối khác, phải dùng đúng số ngày đủ điều kiện; 16 ngày ở đây là giả định của ví dụ.

### 8.2. Cách điều chỉnh

1. Ghi nhận sự kiện điều chỉnh ngày giá trị cho giao dịch gốc, lưu cả giá trị cũ và giá trị mới theo hồ sơ đã được duyệt; không xóa dấu vết ngày ban đầu.
2. Tính lại số dư đủ điều kiện tính lãi từ ngày đúng đến ngày kết thúc ảnh hưởng.
3. So sánh lãi đúng với lãi đã ghi nhận/đã trả.
4. Ghi nhận phần lãi chênh lệch 16.000 đồng theo trạng thái đã accrual hay đã trả.
5. Cập nhật lịch sử giao dịch và sao kê điều chỉnh nếu kỳ sao kê đã phát hành.

Nếu lãi chưa được ghi nhận:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Chi phí lãi tiền gửi | 16.000 | |
| Lãi phải trả khách hàng | | 16.000 |

Khi trả lãi vào tài khoản khách hàng:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Lãi phải trả khách hàng | 16.000 | |
| Tiền gửi thanh toán khách hàng | | 16.000 |

Nếu lãi đã được trả và ghi sổ trước đó, bút toán điều chỉnh phải phản ánh phần tăng thêm vào nghĩa vụ trả khách hàng và tài khoản chi phí/điều chỉnh lãi phù hợp; không ghi nhận lại toàn bộ khoản lãi đã trả.

### 8.3. Không chỉ sửa số dư hiện tại

Điều chỉnh ngày giá trị có thể ảnh hưởng:

- Số dư cuối ngày trong nhiều ngày.
- Số dư bình quân hoặc số dư thấp nhất nếu sản phẩm sử dụng.
- Bậc lãi suất và điều kiện duy trì số dư.
- Lãi đã trả/đã nhập gốc.
- Thuế khấu trừ trên lãi nếu có.
- Phí phụ thuộc số dư hoặc điều kiện tài khoản.
- Các giao dịch khác được đánh giá theo số dư khả dụng trong khoảng thời gian đó.

Phải chạy lại tất cả ngày/kỳ bị ảnh hưởng, không chỉ tính chênh lệch trên số dư ngày hiện tại.

### 8.4. Giao dịch khác đã bị từ chối trong khoảng ảnh hưởng

Điều chỉnh hồi tố số dư có thể làm thay đổi kết luận rằng một giao dịch khác từng đủ hay không đủ số dư khả dụng. Ví dụ, khoản ghi Nợ nhầm làm tài khoản thiếu tiền và khiến lệnh thanh toán sau đó bị từ chối.

- Sửa số dư và tính lại lãi không đồng nghĩa lệnh bị từ chối tự động trở thành lệnh hợp lệ.
- Giữ nguyên kết quả từ chối của lệnh cũ và bằng chứng đã thông báo cho khách hàng.
- Nếu khách hàng vẫn muốn thanh toán, cần chỉ thị mới hoặc cơ chế thực hiện lại được khách hàng chấp thuận theo điều khoản.
- Kiểm tra lại số dư, hạn mức, người thụ hưởng và trạng thái hiện tại trước khi thực hiện.
- Không tự chạy bù lệnh cũ nếu có nguy cơ thanh toán trùng hoặc nghĩa vụ đã được khách hàng thanh toán bằng kênh khác.

## 9. Điều chỉnh ngày giá trị và lãi khoản vay

Nếu ngày giá trị giải ngân hoặc thu nợ bị sai, dư nợ tính lãi theo ngày có thể bị sai.

Ví dụ khách hàng trả gốc 20 triệu vào ngày 10/08, nhưng giao dịch bị ghi nhận ngày giá trị 12/08. Trong hai ngày chênh lệch, dư nợ tính lãi cao hơn thực tế 20 triệu. Nếu lãi suất năm 12%, cơ sở 365 ngày và có đúng hai ngày chịu lãi:

\[
20.000.000\times12\%\times\frac{2}{365}
\approx13.151\text{ đồng}
\]

Ngân hàng phải:

- Xác minh ngày tiền thực sự có hiệu lực theo kênh và hợp đồng.
- Xác định khoản thu đã được phân bổ vào gốc hay đang chờ phân bổ.
- Tính lại dư nợ chịu lãi từng ngày.
- Tính lại lãi trong hạn/quá hạn và các khoản phí phụ thuộc dư nợ nếu có.
- Điều chỉnh lãi phải thu/thu nhập lãi hoặc hoàn phần thu thừa theo trạng thái đã thu.
- Cập nhật lịch trả nợ và thông tin khoản vay.

Không tự động dùng ngày khách hàng tạo lệnh làm ngày giảm dư nợ nếu tiền chưa được nhận hoặc điều khoản sản phẩm quy định ngày giá trị khác.

## 10. Điều chỉnh phí và thuế

Phí có thể bị thu sai do biểu phí, phân khúc khách hàng, chỉ thị phí, số tiền giao dịch hoặc số lần retry.

Ví dụ phí đúng là 20.000 đồng nhưng đã thu 25.000 đồng. Nếu toàn bộ 25.000 đồng đã được ghi Có vào thu nhập phí, khoản hoàn 5.000 đồng có thể được ghi:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Thu nhập phí/hoàn giảm thu nhập phí theo chính sách | 5.000 | |
| Tiền gửi thanh toán khách hàng | | 5.000 |

Nếu 5.000 đồng là thuế hoặc phí bên thứ ba, không được ghi giảm thu nhập phí của ngân hàng. Phải điều chỉnh đúng tài khoản thuế phải nộp, phải trả đối tác hoặc khoản phải thu/chi phí theo bản chất.

Nếu phí đã được ghi nhận phải thu nhưng chưa thu, điều chỉnh giảm phí phải thu thay vì ghi Có tiền gửi khách hàng. Nếu phí đã thu hai lần do retry, giữ một fee component hợp lệ và tạo điều chỉnh cho khoản thu trùng sau khi xác minh.

## 11. Điều chỉnh khi kỳ kế toán đã khóa

Ngày giá trị đúng có thể nằm trong kỳ đã khóa, trong khi ngân hàng chỉ phát hiện sai lệch ở kỳ hiện tại.

Phải phân biệt:

- **Kỳ kế toán:** kỳ mà bút toán được phép ghi nhận theo quy trình đóng/mở sổ.
- **Ngày giá trị:** ngày dùng để tính lãi và hiệu lực tiền theo sản phẩm.
- **Ngày điều chỉnh:** ngày yêu cầu/duyệt/ghi nhận sửa sai thực tế.

Nếu kỳ cũ đã khóa:

1. Không tự mở lại kỳ hoặc ghi lùi ngày ghi sổ.
2. Đánh giá mức trọng yếu và loại sai lệch theo chính sách kế toán.
3. Xin phê duyệt của đơn vị có thẩm quyền nếu cần mở lại kỳ hoặc điều chỉnh báo cáo kỳ trước.
4. Nếu ghi nhận ở kỳ hiện tại, phải lưu ngày giá trị lịch sử riêng để tính lại lãi/điều chỉnh quyền lợi khách hàng.
5. Xác định có cần lập lại báo cáo, sao kê, báo cáo quản trị hoặc thông tin thuế hay không.
6. Giữ được liên kết giữa bút toán kỳ hiện tại và sự kiện có hiệu lực ở kỳ trước.

Không dùng một trường ngày để vừa làm đẹp báo cáo kế toán vừa thể hiện ngày hiệu lực khách hàng. Mỗi mốc phải có ý nghĩa và quyền sửa riêng.

## 12. Ảnh hưởng đến sao kê đã phát hành

Sao kê là bằng chứng thông tin giao dịch đã được ngân hàng cung cấp cho khách hàng. Nếu sai lệch làm thay đổi số dư hoặc nội dung giao dịch trong kỳ đã phát hành, phải có quy tắc phát hành bản điều chỉnh.

### 12.1. Không âm thầm thay thế bản sao kê cũ

Hồ sơ sao kê nên giữ:

- Statement ID và kỳ sao kê.
- Phiên bản bản gốc và ngày phát hành.
- Phiên bản điều chỉnh và ngày phát hành lại.
- Lý do điều chỉnh và mã yêu cầu.
- Dòng sao kê gốc bị ảnh hưởng.
- Giao dịch/bút toán điều chỉnh liên quan.
- Số dư đầu kỳ/cuối kỳ trước và sau điều chỉnh.
- Người lập, người duyệt và kênh gửi.

Nếu bản gốc đã được khách hàng tải xuống, gửi cho kiểm toán hoặc dùng trong hồ sơ khác, không xóa dấu vết bản đó. Bản mới phải ghi rõ là bản điều chỉnh/thay thế và tham chiếu bản gốc.

### 12.2. Cách thể hiện trên sao kê

Tùy thiết kế sản phẩm, ngân hàng có thể:

- Hiển thị giao dịch gốc và dòng điều chỉnh riêng.
- Hiển thị số dư đã điều chỉnh cùng chú thích và liên kết tới giao dịch gốc.
- Phát hành bản sao kê phiên bản mới với bảng kê thay đổi.

Không được làm khách hàng hiểu rằng đã có hai giao dịch thanh toán độc lập nếu thực tế chỉ có một giao dịch và một bút toán sửa sai. Dòng điều chỉnh cần mô tả rõ “Điều chỉnh giao dịch …” hoặc nhãn tương đương.

### 12.3. Số dư đầu kỳ và cuối kỳ

Nếu điều chỉnh hồi tố làm thay đổi số dư đầu kỳ hoặc số dư cuối kỳ, sao kê điều chỉnh phải giải thích được:

\[
\text{Số dư cuối kỳ}
=\text{Số dư đầu kỳ}
+\text{Tổng ghi Có}
-\text{Tổng ghi Nợ}
\]

Các khoản điều chỉnh phải được đưa vào đúng phạm vi kỳ theo quy tắc hiển thị. Nếu ngày ghi sổ nằm trong kỳ hiện tại nhưng ngày giá trị thuộc kỳ trước, sao kê cần cho khách hàng biết cả hai ngày để tránh hiểu nhầm.

## 13. Audit trail: dữ liệu tối thiểu phải lưu

Nhật ký kiểm toán phải cho phép tái dựng điều gì đã xảy ra, ai thay đổi, vì sao và tác động tới tiền/lãi/sao kê. Một bản ghi điều chỉnh nên có:

| Nhóm dữ liệu | Trường cần lưu |
|---|---|
| Định danh | Correction ID, giao dịch gốc, journal gốc, tài khoản, khoản vay, statement ID |
| Loại sửa | Sai số tiền, tài khoản, ngày giá trị, lãi, phí, thuế, mô tả hoặc trạng thái |
| Giá trị trước/sau | Trường cũ, trường mới, số dư trước/sau, số tiền chênh lệch |
| Thời gian | Ngày tạo yêu cầu, phát hiện, phê duyệt, ghi sổ, ngày giá trị và phát hành sao kê |
| Căn cứ | Chỉ thị khách hàng, chứng từ, xác nhận đối tác, hợp đồng, biểu phí, phép tính |
| Người thực hiện | Maker, checker, approver, đơn vị xử lý và vai trò |
| Phê duyệt | Người duyệt, cấp thẩm quyền, thời điểm, kết quả và lý do |
| Bút toán | Journal điều chỉnh/đảo, tài khoản Nợ/Có, đồng tiền và ngày ghi sổ |
| Tác động | Số dư, lãi, phí, hạn mức, clearing, sao kê và báo cáo bị ảnh hưởng |
| Kết quả | Trạng thái, đối soát, thông báo khách hàng và thời điểm đóng |

Audit trail phải được lưu theo dạng bổ sung sự kiện (append-only) hoặc cơ chế tương đương có thể phát hiện mọi thay đổi; người thao tác nghiệp vụ không được xóa hay sửa ngược các bản ghi đã ghi nhận. Phải giữ được giá trị trước và sau. Không chỉ lưu trạng thái cuối cùng vì như vậy không thể chứng minh số dư ban đầu hoặc lý do điều chỉnh.

## 14. Kiểm soát maker-checker và thẩm quyền

Điều chỉnh hồi tố thường có rủi ro cao hơn giao dịch thường vì có thể thay đổi lịch sử số dư và lãi. Phải phân tách:

- Người phát hiện/yêu cầu sửa.
- Người lập phương án và bút toán.
- Người kiểm tra căn cứ, phép tính và tài khoản đối ứng.
- Người phê duyệt theo ngưỡng và loại điều chỉnh.
- Người thực hiện ghi sổ hoặc phát hành sao kê sửa đổi.

Các trường hợp cần phê duyệt tăng cường theo chính sách:

- Điều chỉnh số dư lớn hoặc nhiều tài khoản.
- Điều chỉnh ngày giá trị về kỳ trước.
- Điều chỉnh sau khi kỳ kế toán khóa.
- Sửa lãi/phí/thuế đã phát hành hoặc đã trả.
- Điều chỉnh tài khoản người thụ hưởng.
- Điều chỉnh giao dịch đã quyết toán clearing.
- Sửa nhiều giao dịch theo lô hoặc sửa hàng loạt.
- Ghi đè/override kết quả kiểm soát tự động.

Người lập không được tự phê duyệt điều chỉnh của mình nếu chính sách yêu cầu độc lập. Quyền quản trị kỹ thuật không tự động bao gồm quyền sửa số dư hoặc phê duyệt nghiệp vụ.

## 15. Điều chỉnh hàng loạt và xử lý nhiều tài khoản

Một lỗi cấu hình lãi suất, biểu phí hoặc ngày giá trị có thể ảnh hưởng hàng nghìn tài khoản. Khi điều chỉnh hàng loạt:

- Xác định rõ tập tài khoản/giao dịch bị ảnh hưởng và điều kiện chọn.
- Lưu phiên bản quy tắc cũ và quy tắc đúng.
- Tính tác động theo từng tài khoản và tổng danh mục.
- Kiểm tra mẫu và đối chiếu tổng trước khi chạy toàn bộ.
- Phê duyệt tổng giá trị và phạm vi ảnh hưởng.
- Tạo Correction ID chung cho đợt và ID riêng cho từng tài khoản/giao dịch.
- Ghi nhận kết quả thành công/thất bại từng bản ghi.
- Có cơ chế tiếp tục an toàn sau gián đoạn, không áp dụng điều chỉnh hai lần.
- Đối soát tổng tiền điều chỉnh với tổng các dòng chi tiết.
- Thông báo khách hàng theo phạm vi và mức độ ảnh hưởng.

Không chạy lại toàn bộ batch chỉ vì một phần bị timeout. Phải tra cứu trạng thái từng correction item để tránh hoàn/ghi bù trùng.

## 16. Phân biệt điều chỉnh với retry và giao dịch mới

| Trường hợp | Bản chất | Cách ghi nhận |
|---|---|---|
| Retry cùng lệnh | Gửi lại cùng chỉ thị do timeout/thiếu phản hồi | Tra cứu giao dịch gốc; không tạo giao dịch hoặc journal mới |
| Hai giao dịch hợp lệ | Hai chỉ thị riêng, có mã và xác nhận riêng | Hai giao dịch/journal riêng; có thể cùng ảnh hưởng một tài khoản |
| Điều chỉnh giao dịch gốc | Sửa sai số tiền/ngày/tài khoản của giao dịch đã có | Correction ID và bút toán điều chỉnh liên kết bản gốc |
| Reversal/đảo | Hủy tác động kế toán của bút toán sai hoặc giao dịch bị đảo theo quy tắc | Bút toán đảo tham chiếu journal gốc |
| Refund/hoàn tiền | Trả tiền lại cho khách hàng sau khi có căn cứ hoàn | Giao dịch hoàn riêng liên kết giao dịch gốc |
| Return từ đối tác | Tiền chuyển bị ngân hàng nhận/đối tác trả lại | Ghi nhận trạng thái return và bút toán nhận lại/hoàn theo thực tế |
| Sửa mô tả sao kê | Sổ tiền đúng, nội dung hiển thị sai | Sự kiện sửa dữ liệu hiển thị; không tạo bút toán tiền |

Ví dụ: lệnh TX-100 bị ghi Nợ hai lần do retry. Điều chỉnh phải xác định journal nào là bản ghi trùng và hoàn lại một lần ghi Nợ, liên kết correction với journal trùng. Nếu khách hàng sau đó chủ động tạo TX-101 cùng số tiền và người nhận, TX-101 là giao dịch mới; không dùng correction của TX-100 để xóa TX-101.

## 17. Tính lại lãi và các khoản phụ thuộc số dư

Khi điều chỉnh số dư hoặc ngày giá trị, cần xác định toàn bộ sản phẩm có phụ thuộc số dư theo ngày:

- Lãi tiền gửi không kỳ hạn/tiết kiệm.
- Lãi khoản vay trong hạn/quá hạn.
- Phí duy trì tài khoản hoặc phí theo bậc số dư.
- Điều kiện miễn phí theo số dư tối thiểu.
- Hạn mức thấu chi hoặc hạn mức sử dụng theo số dư bảo đảm.
- Tiền ký quỹ/tài sản bảo đảm nếu có.
- Thuế khấu trừ trên lãi và chứng từ liên quan.

Quy trình tính lại:

1. Xác định ngày bắt đầu và ngày kết thúc ảnh hưởng.
2. Lấy số dư đúng theo từng ngày, không chỉ số dư hiện tại.
3. Áp dụng lãi suất, cơ sở ngày, bậc lãi và quy tắc làm tròn đúng cho từng giai đoạn.
4. Tính số lãi/phí đúng.
5. Trừ số đã ghi nhận/đã thu/đã trả.
6. Xác định phần chênh lệch cần thu thêm, hoàn lại hoặc ghi nhận phải thu/phải trả.
7. Ghi bút toán và cập nhật lịch trả nợ/sao kê.
8. Đối soát với hệ thống tính lãi và sổ cái.

Nếu lãi suất thay đổi trong khoảng ảnh hưởng, phải chia kỳ theo từng mức lãi suất và ngày hiệu lực. Không áp dụng lãi suất hiện tại cho toàn bộ thời gian quá khứ.

## 18. Đối soát sau điều chỉnh

Một điều chỉnh chỉ hoàn tất khi tất cả lớp dữ liệu liên quan đã được xác nhận:

1. Giao dịch gốc và trạng thái thanh toán.
2. Bút toán gốc và bút toán điều chỉnh/đảo.
3. Số dư subledger và số dư sổ cái.
4. Số dư khả dụng, khoản giữ và hạn mức.
5. Lãi phải thu/lãi phải trả và lãi đã thanh toán.
6. Phí, thuế và các khoản phải thu/phải trả.
7. Clearing, Nostro và xác nhận đối tác.
8. Sao kê gốc, sao kê điều chỉnh và số dư đầu/cuối kỳ.
9. Báo cáo ngày/kỳ và dữ liệu phục vụ khách hàng.
10. Thông báo, khiếu nại và hồ sơ kiểm toán.

Nếu một lớp chưa khớp, hồ sơ phải ở trạng thái đang xử lý/đối soát, có người phụ trách và hạn hoàn tất. Không đánh dấu đóng chỉ vì journal điều chỉnh đã ghi sổ.

## 19. Tải cao, tính đồng thời và tính đúng số dư

Điều chỉnh hồi tố có thể chạy theo lô lớn, trong khi khách hàng vẫn tiếp tục giao dịch trên tài khoản. Cần bảo đảm:

- Mỗi Correction ID chỉ được áp dụng một lần.
- Một journal điều chỉnh có mã duy nhất và liên kết journal gốc.
- Retry cùng correction item không tạo thêm bút toán.
- Hai yêu cầu điều chỉnh độc lập phải được phân biệt, kể cả khi cùng số tiền/tài khoản.
- Số dư tính lãi được tính lại theo ngày và không ghi đè các giao dịch phát sinh sau đó.
- Nếu tài khoản có giao dịch mới trong lúc điều chỉnh, số dư hiện tại phải bằng số dư trước điều chỉnh cộng các giao dịch phát sinh cộng phần điều chỉnh có hiệu lực.
- Không để hai batch cùng sửa một giao dịch gốc mà không có kiểm soát xung đột.
- Tính toán lãi/phí hàng loạt phải đối chiếu tổng với từng tài khoản.
- Sao kê phiên bản mới phải khớp journal và số dư đã điều chỉnh.

Đo p95/p99 cho thời gian tiếp nhận yêu cầu, kiểm tra/phê duyệt, ghi journal, tính lại lãi và phát hành sao kê. SLA cần phân biệt điều chỉnh đơn lẻ với batch nhiều tài khoản. Tốc độ không được đánh đổi tính đúng của số dư hoặc dấu vết kiểm toán.

## 20. Hồ sơ điều chỉnh mẫu

Ví dụ cấu trúc hồ sơ cho sai ngày giá trị:

| Trường | Giá trị minh họa |
|---|---|
| Correction ID | COR-2026-00041 |
| Giao dịch gốc | TX-2026-0615-0088 |
| Journal gốc | JRN-2026-0615-0142 |
| Tài khoản | CASA-001 |
| Loại sai lệch | Sai ngày giá trị |
| Ngày giá trị cũ | 15/06/2026 |
| Ngày giá trị đúng | 01/07/2026 |
| Ngày phát hiện | 02/07/2026 |
| Ngày phê duyệt | 03/07/2026 |
| Ngày ghi sổ điều chỉnh | 03/07/2026 |
| Lãi chênh lệch | 16.000 VND theo giả định tại mục 8 |
| Bằng chứng | Chỉ thị thanh toán và xác nhận ngày hiệu lực |
| Maker/Checker/Approver | Ba cá nhân theo quyền được cấp |
| Sao kê liên quan | Statement tháng 06, phiên bản gốc và phiên bản điều chỉnh |
| Trạng thái | Đã ghi nhận điều chỉnh, chờ đối soát sao kê |

Mã và dữ liệu trong bảng chỉ là ví dụ minh họa. Hồ sơ thực tế phải dùng mã tham chiếu, tài khoản, ngày và bằng chứng thật của giao dịch.

## 21. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| CA-01 | Điều chỉnh sai số tiền đã ghi Nợ | Giữ journal gốc, tạo journal điều chỉnh phần chênh lệch và liên kết hai bản ghi. |
| CA-02 | Sai số tiền nhưng clearing đã quyết toán đúng số tiền thấp hơn | Chỉ điều chỉnh phần ghi thừa; không đảo chân Nostro đã thanh toán thực tế. |
| CA-03 | Ngân hàng đã chuyển đủ tiền nhưng khách hàng khiếu nại số tiền | Tra soát dòng tiền và trách nhiệm thu hồi; không tự ghi giảm clearing để làm như chưa chuyển. |
| CA-04 | Ghi Có nhầm người thụ hưởng nội bộ | Có căn cứ/quyền thu hồi; ghi bút toán điều chỉnh từ tài khoản nhận nhầm sang đúng người nhận; giữ giao dịch gốc. |
| CA-05 | Người nhận nhầm đã rút hết tiền | Không tự tạo số dư âm trái thỏa thuận; chuyển quy trình thu hồi/tranh chấp và ghi nhận nghĩa vụ theo chính sách. |
| CA-06 | Chỉ sai mô tả sao kê, số dư và journal đúng | Sửa dữ liệu hiển thị có audit trail; không tạo bút toán tiền. |
| CA-07 | Ngày giá trị bị ghi sớm hơn ngày đúng | Tính lại số dư đủ điều kiện và lãi cho toàn bộ khoảng thời gian bị ảnh hưởng. |
| CA-08 | Ngày giá trị bị ghi muộn hơn ngày đúng | Tính phần lãi thiếu/thu thừa và điều chỉnh theo đúng trạng thái đã accrual/đã trả. |
| CA-09 | Điều chỉnh ngày giá trị khi kỳ kế toán đã khóa | Không ghi lùi vào kỳ khóa nếu chưa có phê duyệt mở kỳ; tách ngày giá trị khỏi ngày ghi sổ. |
| CA-10 | Điều chỉnh ngày giao dịch, ngày ghi sổ và ngày giá trị | Mỗi mốc được lưu riêng, đúng ý nghĩa và có căn cứ. |
| CA-11 | Lãi tiền gửi chưa được ghi nhận | Ghi tăng chi phí lãi và lãi phải trả theo chênh lệch đúng. |
| CA-12 | Lãi tiền gửi đã trả nhưng bị thiếu | Ghi nhận phần trả bổ sung; không ghi lại toàn bộ khoản lãi cũ. |
| CA-13 | Lãi tiền gửi đã trả thừa | Tính khoản thừa và xử lý thu hồi/điều chỉnh theo hợp đồng, không tự ghi Nợ khách hàng trái quyền. |
| CA-14 | Thu nợ bị ghi sai ngày giá trị | Tính lại dư nợ theo ngày, lãi trong hạn/quá hạn và lịch trả nợ. |
| CA-15 | Lãi suất thay đổi trong khoảng điều chỉnh | Chia kỳ theo từng mức lãi suất và ngày hiệu lực; không dùng lãi suất hiện tại cho toàn kỳ. |
| CA-16 | Phí bị thu cao hơn biểu phí | Điều chỉnh đúng phần phí, thuế và bên chịu; giữ mã fee component gốc. |
| CA-17 | Phí đã ghi nhận phải thu nhưng chưa thu | Giảm khoản phải thu; không ghi Có tiền gửi khách hàng khi chưa có tiền bị trừ. |
| CA-18 | Phí bị thu trùng do retry | Xác định fee component trùng, hoàn/điều chỉnh một lần và không tạo lệnh chuyển tiền mới. |
| CA-19 | Bút toán gốc sai tài khoản đối ứng | Đảo/điều chỉnh theo phương án được duyệt; journal mới tham chiếu journal gốc. |
| CA-20 | Bút toán đã ghi sổ bị sửa trực tiếp/xóa | Bị chặn; chỉ cho phép bút toán/sự kiện điều chỉnh có audit trail. |
| CA-21 | Điều chỉnh cần maker-checker | Người lập không tự phê duyệt; ghi rõ người kiểm tra và người duyệt. |
| CA-22 | Điều chỉnh vượt hạn mức của người duyệt | Chuyển cấp có thẩm quyền; không ghi sổ trước khi đủ phê duyệt. |
| CA-23 | Điều chỉnh hàng loạt nhiều tài khoản | Có tập đối tượng, quy tắc, tổng tác động, phê duyệt, kết quả từng dòng và tổng đối soát. |
| CA-24 | Batch điều chỉnh bị timeout sau khi xử lý một phần | Tra cứu trạng thái từng item; retry chỉ tiếp tục item chưa hoàn tất, không áp dụng lần hai. |
| CA-25 | Hai yêu cầu điều chỉnh độc lập cùng tài khoản/số tiền | Có Correction ID riêng; không tự gộp hoặc loại bỏ theo số tiền. |
| CA-26 | Sao kê kỳ cũ đã phát hành bị ảnh hưởng | Giữ bản gốc; phát hành phiên bản điều chỉnh có tham chiếu và ngày phát hành mới. |
| CA-27 | Sao kê điều chỉnh làm thay đổi số dư cuối kỳ | Số dư đầu kỳ + ghi Có - ghi Nợ khớp số dư cuối kỳ và journal. |
| CA-28 | Sao kê có dòng gốc và dòng điều chỉnh | Khách hàng nhận biết đây là một giao dịch gốc cùng một điều chỉnh, không phải hai giao dịch thanh toán độc lập. |
| CA-29 | Điều chỉnh ngày giá trị làm thay đổi lãi và thuế trên lãi | Tính lại lãi và phần thuế liên quan theo quy tắc áp dụng; lưu phép tính và chứng từ. |
| CA-30 | Điều chỉnh ảnh hưởng clearing/Nostro | Đối chiếu với statement/debit advice và xác nhận đối tác; không làm sai số dư tiền thanh toán thực tế. |
| CA-31 | Một Correction ID được gửi lại | Chỉ có một lần áp dụng hiệu lực; trả trạng thái correction gốc. |
| CA-32 | Retry giao dịch gốc sau khi đã có correction | Không tạo giao dịch/journal mới; trả trạng thái gốc và correction liên quan. |
| CA-33 | Khách hàng tạo giao dịch mới cùng số tiền sau correction | Ghi nhận giao dịch mới nếu có chỉ thị riêng; không bị xóa theo correction cũ. |
| CA-34 | Audit trail của điều chỉnh | Có người, thời điểm, lý do, giá trị trước/sau, bằng chứng, phê duyệt, journal và tác động liên quan; lịch sử được lưu bổ sung và không bị xóa/sửa ngược. |
| CA-35 | Đối soát sau điều chỉnh | Số dư subledger/GL, lãi, phí, clearing, sao kê và báo cáo khớp hoặc có ngoại lệ được giao xử lý. |
| CA-36 | Tải cao có nhiều điều chỉnh đồng thời | Đo p95/p99; không mất, nhân đôi hoặc ghi đè giao dịch mới; số dư và lãi vẫn đúng. |
| CA-37 | Một lệnh khác từng bị từ chối do thiếu số dư trong khoảng bị điều chỉnh hồi tố | Không tự động thực hiện lại lệnh đã từ chối; cần chỉ thị mới/chấp thuận thực hiện lại và kiểm tra lại số dư, hạn mức, người nhận. |

Điều chỉnh hồi tố đạt yêu cầu khi ngân hàng khôi phục đúng số dư và quyền lợi khách hàng theo ngày hiệu lực hợp lệ, ghi nhận phần sửa bằng bút toán/sự kiện có liên kết, tính lại lãi và phí cho toàn bộ khoảng bị ảnh hưởng, phát hành sao kê điều chỉnh có phiên bản, và giữ audit trail đầy đủ để kiểm toán có thể tái dựng cả trạng thái trước và sau điều chỉnh.
