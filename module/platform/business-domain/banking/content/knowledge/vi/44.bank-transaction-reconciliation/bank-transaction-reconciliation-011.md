# Xác nhận chênh lệch đã xử lý bằng hồ sơ và bút toán

Một chênh lệch đối soát chỉ được coi là đã xử lý khi ngân hàng chứng minh được nguyên nhân, xác định đúng giao dịch/tài khoản bị ảnh hưởng, có hồ sơ nguồn và bút toán phù hợp, đồng thời số dư sau xử lý khớp giữa các hệ thống liên quan. Việc hai tổng số tình cờ bằng nhau hoặc một dòng biến mất khỏi danh sách ngoại lệ chưa đủ để đóng chênh lệch.

Đối với một khoản chuyển tiền, cần nối được chỉ thị khách hàng, giao dịch trên sổ phụ, journal trên sổ cái (GL), lệnh thanh toán, clearing/nostro và sao kê. Đối với khoản tiền gửi hoặc khoản vay, phải nối được hồ sơ sản phẩm, biến động tài khoản khách hàng, tài khoản kế toán và cách tính lãi/phí. Mỗi điều chỉnh phải giữ được liên kết với sự kiện gốc và thể hiện rõ số dư trước/sau.

Bài tập trung vào cách xác nhận một chênh lệch đã được xử lý bằng hồ sơ và bút toán. Các số tiền và tên tài khoản kế toán là minh họa; mã GL, thời điểm hạch toán, ngưỡng phê duyệt và thời hạn xử lý phải theo hệ thống tài khoản và chính sách ngân hàng có hiệu lực.

## 1. Thế nào là chênh lệch đã xử lý?

Một chênh lệch được xác nhận đã xử lý khi đáp ứng đồng thời:

- Nguyên nhân được phân loại và có bằng chứng đủ tin cậy.
- Giao dịch gốc được nhận diện bằng mã tham chiếu, tài khoản, số tiền, đồng tiền và ngày liên quan.
- Xác định rõ hệ thống nào ghi đúng, hệ thống nào sai hoặc còn thiếu.
- Cách xử lý phù hợp với bản chất: chờ settlement, bổ sung bút toán, điều chỉnh, đảo/hoàn, tái phân bổ hoặc sửa mapping.
- Bút toán đã được phê duyệt và ghi nhận đúng tài khoản, đúng số tiền, đúng đồng tiền và đúng ngày.
- Sổ phụ, GL, clearing/nostro và chứng từ bên ngoài khớp theo phạm vi đối soát.
- Số dư trước/sau và tác động đến lãi, phí, hạn mức hoặc DPD được kiểm tra.
- Có bằng chứng đối soát sau điều chỉnh, người thực hiện, người duyệt và thời điểm.
- Không còn khoản treo thuộc cùng nguyên nhân mà chưa có chủ xử lý hoặc thời hạn.

Không đóng chênh lệch chỉ vì đã tạo yêu cầu điều chỉnh, đã gửi email cho đối tác, đã nhập journal ở trạng thái nháp hoặc đã đánh dấu “resolved” trên màn hình. Phải xác nhận bút toán đã ghi sổ và kết quả đối chiếu sau xử lý.

## 2. Ba lớp dữ liệu cần đối chiếu

Đối soát giao dịch ngân hàng thường nối ít nhất ba lớp:

| Lớp | Nội dung | Bằng chứng thường dùng |
|---|---|---|
| Sổ phụ khách hàng | Giao dịch và số dư chi tiết tài khoản tiền gửi/khoản vay | Lịch sử tài khoản, sao kê, mã giao dịch core banking |
| Sổ cái GL | Bút toán tổng hợp, tài khoản kiểm soát, phí, lãi, clearing, suspense | Journal ID, báo cáo GL, posting batch |
| Dòng tiền/đối tác | Tiền thực nhận/thực chi, settlement, sao kê nostro hoặc phản hồi clearing | Sao kê ngân hàng đại lý, thông điệp thanh toán, mã settlement |

Một số nghiệp vụ cần thêm lớp hồ sơ sản phẩm: hợp đồng tiền gửi, lịch trả nợ, lệnh chuyển tiền, chứng từ quầy, bảng phí hoặc hồ sơ phê duyệt. Đây là căn cứ xác định giao dịch đúng phải như thế nào.

### Ví dụ quan hệ ba lớp

Khách hàng chuyển 5.000.000 VND ra ngân hàng khác:

1. Sổ phụ khách hàng ghi Nợ 5.000.000 VND.
2. GL ghi Nợ tiền gửi khách hàng và Có phải trả clearing.
3. Khi settlement hoàn tất, GL ghi Nợ clearing và Có tài khoản nostro.

Nếu sổ phụ đã ghi Nợ nhưng clearing chưa quyết toán, đây có thể là khoản đang chờ đúng quy trình. Nếu sao kê nostro đã thể hiện tiền đi mà GL vẫn còn clearing phải trả, cần kiểm tra journal settlement bị thiếu. Hai tình huống có cùng số tiền nhưng cách xử lý khác nhau.

## 3. Phân biệt khớp, đã xử lý và được phép đóng

| Trạng thái | Ý nghĩa | Có thể đóng? |
|---|---|---|
| Matched/khớp | Các dòng đã được ghép đúng theo khóa đối chiếu và số tiền/ngày | Có thể không cần điều chỉnh nếu không có ngoại lệ |
| Timing item/chênh lệch thời điểm | Hai hệ thống ghi nhận ở các ngày khác nhau theo quy tắc | Chưa đóng nếu settlement hoặc bút toán còn chờ; theo dõi đến hạn |
| Investigating/đang xác minh | Chưa đủ bằng chứng hoặc chưa xác định nguyên nhân | Không |
| Adjustment pending/chờ điều chỉnh | Đã duyệt phương án nhưng journal chưa ghi sổ | Không |
| Adjusted/đã điều chỉnh | Journal điều chỉnh đã post | Chưa chắc; phải đối soát lại |
| Reconciled/đã đối soát sau xử lý | Số dư và giao dịch đã khớp, bằng chứng đầy đủ | Có thể trình đóng |
| Closed/đã đóng | Người có thẩm quyền xác nhận hoàn tất và lưu hồ sơ | Có |
| Waived/được chấp nhận ngoại lệ | Chênh lệch không điều chỉnh do có căn cứ và người có thẩm quyền chấp thuận | Chỉ đóng theo chính sách, phải lưu lý do và thời hạn nếu còn rủi ro |

Một timing item hợp lệ không phải lỗi kế toán, nhưng cũng không được gọi là đã xử lý xong nếu tiền chưa quyết toán. Nó phải có ngày dự kiến, tuổi tồn, người phụ trách và tiêu chí tự động chuyển thành quá hạn khi chưa hoàn tất.

## 4. Phân loại nguyên nhân trước khi chọn bút toán

Không dùng một loại bút toán để xử lý mọi chênh lệch. Phân loại tối thiểu:

| Loại chênh lệch | Ví dụ | Hướng xử lý |
|---|---|---|
| Chênh lệch thời điểm | Sổ phụ ghi Nợ hôm nay, settlement ngày mai | Theo dõi clearing/nostro đến settlement |
| Thiếu bút toán | Sổ phụ đã ghi phí nhưng GL thiếu phần phí | Bổ sung journal còn thiếu |
| Ghi thừa/trùng | Retry cùng lệnh tạo hai lần ghi Nợ | Xác định journal trùng và lập đảo/hoàn có căn cứ |
| Sai số tiền | Ghi Nợ 5.030.000 thay vì 5.003.000 | Điều chỉnh phần chênh lệch, giữ liên kết gốc |
| Sai tài khoản | Ghi vào sai GL control hoặc sai tài khoản khách hàng | Tái phân loại/điều chỉnh theo chứng từ |
| Sai ngày | Posting date hoặc value date không đúng | Điều chỉnh ngày theo quyền và chính sách |
| Sai đồng tiền/tỷ giá | Số tiền VND quy đổi không khớp | Kiểm tra tỷ giá, làm tròn, FX và journal |
| Sai phí/thuế | Thu sai biểu phí hoặc thiếu thuế | Tính lại phí/thuế và điều chỉnh phần liên quan |
| Sai trạng thái | Ứng dụng báo thành công nhưng chưa có bút toán | Xác minh trạng thái lõi; không tạo bút toán giả |
| Sai mapping/batch | Journal vào sai GL hoặc thiếu dòng | Sửa mapping hoặc bổ sung theo phạm vi được duyệt |

Chỉ sau khi phân loại mới xác định cần journal bổ sung, journal đảo, journal điều chỉnh, giải phóng hold hay chỉ cập nhật trạng thái.

## 5. Hồ sơ bằng chứng cần có

Hồ sơ đóng chênh lệch phải cho người kiểm tra độc lập tái dựng được giao dịch và cách xử lý.

### Bằng chứng giao dịch gốc

- Lệnh/phiếu giao dịch hoặc dữ liệu điện tử được khách hàng xác nhận.
- Mã giao dịch, mã yêu cầu kênh và mã tham chiếu thanh toán.
- Tài khoản nguồn/nhận, khách hàng và sản phẩm.
- Số tiền, đồng tiền, phí và thuế.
- Ngày khởi tạo, tiếp nhận, hạch toán, giá trị và quyết toán.
- Trạng thái phê duyệt và người có thẩm quyền.

### Bằng chứng hệ thống

- Sổ phụ trước và sau xử lý.
- Journal ID và chi tiết từng dòng Nợ/Có.
- GL control account và tài khoản đối ứng.
- Báo cáo batch/posting và trạng thái từng dòng.
- Hold, phong tỏa, clearing hoặc suspense liên quan.
- Nhật ký retry, timeout, reversal và thay đổi dữ liệu.

### Bằng chứng bên ngoài

- Sao kê nostro/ngân hàng đại lý.
- Thông điệp clearing/settlement.
- Xác nhận của ngân hàng đối tác hoặc tổ chức thanh toán.
- Chứng từ quầy, biên nhận tiền mặt hoặc xác nhận thu hộ.
- Chứng từ trả lại/hoàn tiền nếu có.

### Bằng chứng xử lý

- Phiếu xác minh nguyên nhân và kết luận.
- Phương án xử lý được duyệt.
- Journal điều chỉnh/đảo đã post.
- Kết quả đối soát sau điều chỉnh.
- Người lập, người kiểm tra, người phê duyệt và timestamp.
- Thông báo khách hàng/đối tác nếu quy trình yêu cầu.

Ảnh chụp màn hình có thể hỗ trợ giải thích nhưng không thay thế journal, sao kê hoặc thông điệp có mã tham chiếu khi các bằng chứng nguồn đó bắt buộc phải có.

## 6. Khóa đối chiếu và liên kết giao dịch

Một giao dịch có thể có nhiều mã ở các hệ thống. Cần giữ ánh xạ:

| Mã | Hệ thống | Vai trò |
|---|---|---|
| Channel request ID | Quầy/app/API | Nhận diện yêu cầu đầu vào |
| Transaction ID | Core banking | Nhận diện giao dịch nghiệp vụ |
| Journal ID | GL/subledger accounting | Nhận diện bộ bút toán |
| Payment instruction ID | Hệ thống thanh toán | Nhận diện lệnh gửi/nhận |
| Clearing/settlement reference | Đối tác/scheme | Đối chiếu tiền quyết toán |
| Statement reference | Sao kê ngân hàng/nostro | Nối dòng tiền trên sao kê |
| Reversal/refund ID | Hệ thống điều chỉnh | Liên kết giao dịch đảo/hoàn |
| Case/discrepancy ID | Hệ thống đối soát | Theo dõi hồ sơ chênh lệch |

Khóa ghép thường cần kết hợp mã tham chiếu, tài khoản, số tiền, đồng tiền, ngày và đối tác. Không ghép chỉ bằng số tiền và ngày vì hai giao dịch hợp lệ có thể giống nhau. Không tự sửa mã gốc khi điều chỉnh; tạo mã journal/case mới và liên kết với giao dịch ban đầu.

## 7. Quy trình xác nhận chênh lệch đã xử lý

Một luồng nghiệp vụ có thể gồm:

1. Phát hiện chênh lệch và cấp Discrepancy ID.
2. Đóng băng bằng chứng nguồn tại thời điểm phát hiện.
3. Ghép giao dịch bằng mã tham chiếu và khóa đối chiếu.
4. Phân loại timing, thiếu/thừa, trùng, sai ngày, sai tài khoản, sai phí hoặc FX.
5. Xác định hệ thống ghi đúng và hệ thống cần sửa.
6. Tính tác động đến tài khoản khách hàng, GL, clearing, số dư, lãi/phí và hạn mức.
7. Lập phương án xử lý và journal dự kiến.
8. Phê duyệt theo giá trị, loại sai lệch và quyền tài khoản.
9. Ghi journal/đảo/hoàn hoặc cập nhật trạng thái theo phương án.
10. Đối chiếu lại tất cả hệ thống bị tác động.
11. Kiểm tra số dư trước/sau và các giao dịch liên quan.
12. Người kiểm tra độc lập xác nhận hồ sơ đủ và trình đóng.
13. Đóng hồ sơ, lưu bằng chứng và theo dõi báo cáo.

Nếu phát hiện nguyên nhân mới sau khi đã điều chỉnh, phải mở lại hồ sơ hoặc tạo hồ sơ liên quan theo chính sách; không âm thầm sửa kết luận cũ.

## 8. Chênh lệch sổ phụ khách hàng và GL

Đối với tài khoản tiền gửi, sổ phụ ghi chi tiết từng tài khoản khách hàng; GL control account ghi tổng nghĩa vụ tiền gửi theo sản phẩm, đồng tiền và pháp nhân. Tổng sổ phụ phải khớp GL control account cùng phạm vi và thời điểm.

### Ví dụ thiếu phần phí trên GL

Khách hàng chuyển 5.000.000 VND, phí 3.000 VND thu riêng. Sổ phụ khách hàng đã ghi Nợ tổng 5.003.000 VND. GL hiện có:

| Dòng GL đã ghi | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng – control account | Nợ | 5.000.000 |
| Phải trả thanh toán liên ngân hàng/clearing | Có | 5.000.000 |

Đối chiếu phát hiện GL chưa ghi phần phí 3.000 VND. Nếu xác minh biểu phí và sổ phụ đúng, journal bổ sung minh họa:

| Tài khoản GL | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng – control account | Nợ | 3.000 |
| Thu nhập phí dịch vụ | Có | 3.000 |

Sau khi post, tổng ghi Nợ control account là 5.003.000 VND, khớp sổ phụ; clearing vẫn là 5.000.000 VND, không bị tăng theo phí. Hồ sơ phải kèm biểu phí, giao dịch gốc, journal bổ sung và báo cáo đối chiếu sau xử lý.

Không ghi thêm một giao dịch khách hàng 3.000 VND nếu sổ phụ đã thu phí đúng. Điều cần bổ sung là phần GL còn thiếu.

### Trường hợp GL đã ghi nhưng sổ phụ thiếu

Nếu GL đã ghi Nợ tiền gửi khách hàng/Có clearing nhưng tài khoản khách hàng chưa giảm, phải xác định sổ phụ bị lỗi đồng bộ hay GL đã ghi sai. Không ghi journal GL lần nữa. Phương án có thể là khôi phục entry sổ phụ từ transaction ID gốc hoặc đảo GL nếu journal không có căn cứ. Chỉ đóng sau khi tổng sổ phụ và control account khớp.

## 9. Chênh lệch clearing và sao kê nostro

Clearing phản ánh nghĩa vụ phải thu/phải trả đang trong quá trình thanh toán; nostro phản ánh tiền gửi của ngân hàng tại ngân hàng khác. Khi có settlement, hai hệ thống phải khớp.

### Settlement đã có trên sao kê nhưng GL còn clearing

Giả sử lệnh 8.000.000 VND đã ghi Nợ khách hàng và Có phải trả clearing. Sao kê nostro cho thấy tiền đã đi, nhưng GL chưa có journal settlement.

Journal cần ghi bổ sung theo mô hình minh họa:

| Tài khoản GL | Nợ/Có | Số tiền |
|---|---|---:|
| Phải trả thanh toán liên ngân hàng/clearing | Nợ | 8.000.000 |
| Tiền gửi thanh toán tại ngân hàng khác/nostro | Có | 8.000.000 |

Sau khi post, clearing giảm đúng 8 triệu và khớp trạng thái settlement. Không ghi Nợ tài khoản khách hàng lần nữa vì sổ phụ đã phản ánh giao dịch.

### Clearing còn treo nhưng chưa có settlement

Nếu sao kê nostro chưa thể hiện tiền đi và đối tác chưa xác nhận, đây có thể là timing item. Không ghi journal settlement giả để làm clearing về 0. Hồ sơ phải có mã lệnh, thời điểm gửi, trạng thái đối tác, tuổi tồn và ngày dự kiến. Nếu quá hạn, chuyển tra soát/escalation.

## 10. Tiền nhận chưa xác định người hưởng

Ngân hàng nhận 12.000.000 VND vào nostro nhưng thiếu thông tin tài khoản thụ hưởng. Bút toán ban đầu có thể là:

| Tài khoản GL | Nợ/Có | Số tiền |
|---|---|---:|
| Nostro/tiền nhận clearing | Nợ | 12.000.000 |
| Tiền nhận chờ xác định người hưởng (suspense liability) | Có | 12.000.000 |

Khi xác minh đúng người nhận và có đủ căn cứ ghi Có:

| Tài khoản GL | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền nhận chờ xác định người hưởng | Nợ | 12.000.000 |
| Tiền gửi khách hàng | Có | 12.000.000 |

Để đóng chênh lệch, cần thông điệp thanh toán, bằng chứng xác minh người nhận, phê duyệt nếu yêu cầu, journal chuyển suspense và dòng ghi Có sổ phụ. Không đóng chỉ vì suspense đã giảm về 0 nếu tiền được chuyển nhầm sang một tài khoản khách hàng không có căn cứ.

## 11. Chênh lệch số tiền, phí và thuế

Đối chiếu số tiền phải tách phần gốc, phí, thuế, lãi và các khoản đối tác khấu trừ.

Ví dụ lệnh chuyển 5.000.000 VND, phí 3.000 VND:

- Số tiền lệnh thanh toán: 5.000.000 VND.
- Tổng ghi Nợ tài khoản khách hàng nếu thu phí riêng: 5.003.000 VND.
- Số tiền clearing: 5.000.000 VND.
- Thu nhập phí/phải thu phí: 3.000 VND trước khi tách thuế nếu có.

Nếu sao kê khách hàng ghi Nợ 5.003.000 nhưng clearing chỉ 5.000.000, đó không phải chênh lệch nếu 3.000 là phí hợp lệ và có journal phí. Nếu GL chỉ ghi Nợ tiền gửi 5.000.000 và không có phí, cần bổ sung phần phí theo chứng từ.

### Thu sai phí

Nếu biểu phí hợp lệ là 2.000 VND nhưng khách hàng bị ghi Nợ 3.000 VND, phần sai là 1.000 VND. Nếu đã thu phí, hoàn phần sai bằng bút toán Có tiền gửi khách hàng/Nợ thu nhập phí hoặc tài khoản phải trả phí theo chính sách. Không đảo toàn bộ lệnh chuyển tiền 5 triệu.

### Thuế

Nếu phí chịu thuế hoặc có khoản phải nộp, phải đối chiếu tổng khách hàng bị thu với phần thu nhập phí và phần thuế/phải nộp. Không ghi toàn bộ số tiền thu vào thu nhập phí nếu một phần là nghĩa vụ thuế.

## 12. Chênh lệch ngày hạch toán và ngày giá trị

Một giao dịch có thể có posting date khác value date. Trước khi điều chỉnh, xác định:

- Ngày khởi tạo/tiếp nhận.
- Business date.
- Posting date.
- Value date.
- Settlement date.
- Kỳ kế toán đang mở hay đã đóng.
- Căn cứ hợp đồng/scheme cho ngày giá trị.

Nếu posting date đúng và chỉ value date sai, điều chỉnh value date và tính lại lãi/phí theo quy tắc. Nếu posting date sai, phải áp dụng quy trình điều chỉnh kỳ. Không dùng bút toán tiền để sửa một lỗi hiển thị ngày nếu bản chất tiền và journal đúng.

Ví dụ tiền gửi được ghi sổ ngày 01/07 nhưng value date hợp lệ là 30/06. Nếu sản phẩm tính lãi theo value date, tính lại lãi từ ngày 30/06. Không ghi Có thêm tiền gốc vào tài khoản nếu số tiền gốc đã được ghi nhận ngày 01/07.

## 13. Chênh lệch ngoại tệ và tỷ giá

Đối với giao dịch ngoại tệ, phải đối chiếu theo đồng tiền gốc và giá trị quy đổi:

- Số tiền gốc và đồng tiền của lệnh.
- Tỷ giá được khách hàng xác nhận.
- Nguồn và thời điểm chốt tỷ giá.
- Quy tắc làm tròn.
- Phí ngân hàng và phí đại lý.
- Số tiền clearing/nostro thực tế.
- Tài khoản vị thế ngoại tệ và lãi/lỗ tỷ giá.

Không cộng trực tiếp số tiền khác đồng tiền để kết luận journal cân bằng. Nếu 1.000 USD được đổi theo tỷ giá 25.000 VND/USD, đối chiếu 1.000 USD với số tiền VND tương ứng theo journal và quy tắc quy đổi, không coi hai con số là cùng đơn vị.

Nếu chênh lệch phát sinh do tỷ giá settlement khác tỷ giá giao dịch, phải xác định hợp đồng quy định ai chịu chênh lệch và tài khoản GL nào ghi nhận. Không tự điều chỉnh số tiền khách hàng đã xác nhận nếu không có căn cứ.

## 14. Chênh lệch do ghi trùng và retry

Retry là việc gửi lại cùng yêu cầu do timeout, mất phản hồi hoặc xử lý chưa rõ kết quả. Hai giao dịch hợp lệ độc lập có thể cùng số tiền, cùng tài khoản và cùng người thụ hưởng. Phải dùng mã và chỉ thị nguồn để phân biệt.

| Trường hợp | Dấu hiệu | Kết quả đối soát |
|---|---|---|
| Retry cùng yêu cầu | Cùng transaction ID/idempotency key, cùng nội dung | Chỉ một lần giữ chỗ/ghi sổ; lần gửi lại trả trạng thái gốc |
| Cùng mã nhưng payload khác | Cùng mã nhưng đổi số tiền/tài khoản/ngày | Báo xung đột; không ghi đè |
| Hai lệnh độc lập | Hai mã yêu cầu riêng, có xác nhận riêng | Hai giao dịch và hai bộ journal hợp lệ |
| Hai journal cùng tham chiếu một lệnh | Cùng transaction ID nhưng hai journal ghi cùng tác động | Xác định journal trùng, lập đảo/hoàn theo căn cứ |
| Một giao dịch gốc và một journal điều chỉnh | Mã journal khác, có adjustment reference | Không coi là giao dịch khách hàng thứ hai; đối chiếu tác động ròng |

### Ví dụ hai lần ghi Nợ do retry

Giao dịch TX-700 chuyển 5.000.000 VND. Do timeout, hệ thống ghi hai journal:

- J-700A: Nợ tiền gửi khách hàng 5.000.000, Có clearing 5.000.000.
- J-700B: Nợ tiền gửi khách hàng 5.000.000, Có clearing 5.000.000.

Chỉ có một chỉ thị khách hàng và một lệnh thanh toán hợp lệ. Chênh lệch là một lần ghi trùng. Cần xác định journal nào gắn với lệnh thanh toán thật, kiểm tra tiền đã đi bao nhiêu lần, sau đó lập journal đảo cho phần ghi trùng và xử lý clearing theo kết quả thực tế. Không đảo máy móc nếu tiền đã được thanh toán hai lần; khi đó có thể phát sinh khoản phải thu/tra soát với ngân hàng nhận.

### Ví dụ hai lệnh hợp lệ độc lập

TX-701 và TX-702 đều chuyển 5.000.000 VND cho cùng người nhận để thanh toán hai hóa đơn khác nhau. Hai mã, hai chỉ thị và hai lần xác nhận riêng. Hai lần ghi Nợ là hợp lệ. Không đảo một giao dịch chỉ vì số tiền và người nhận giống nhau.

## 15. Chênh lệch do đảo/hoàn

Giao dịch đảo/hoàn phải liên kết với giao dịch gốc và phản ánh đúng tiền thực tế được trả lại hoặc sai sót cần triệt tiêu.

Giao dịch chuyển khoản nội bộ gốc:

| Tài khoản | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng A | Nợ | 5.000.000 |
| Tiền gửi khách hàng B | Có | 5.000.000 |

Nếu đủ căn cứ đảo toàn bộ:

| Tài khoản | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng B | Nợ | 5.000.000 |
| Tiền gửi khách hàng A | Có | 5.000.000 |

Nếu người nhận đã sử dụng tiền và ngân hàng chưa thu hồi được, không ghi Có lại tài khoản A chỉ dựa trên yêu cầu hoàn. Phải theo dõi khoản phải thu/tra soát và chỉ hoàn khi có căn cứ tiền được thu hồi hoặc chính sách cho phép ngân hàng chịu trách nhiệm.

Không xóa journal gốc. Hồ sơ phải giữ mã gốc, mã đảo, lý do, số tiền đảo toàn phần/một phần, ngày hạch toán, ngày giá trị và người duyệt.

## 16. Phân biệt chênh lệch thực và sai khác hiển thị

Không phải mọi khác biệt giữa các màn hình đều là sai lệch tài chính.

| Hiện tượng | Có phải chênh lệch tiền? | Cách xác nhận |
|---|---|---|
| Ứng dụng chưa cập nhật nhưng sổ phụ và GL đã post đúng | Thường không | Kiểm tra timestamp đồng bộ/cache |
| Sao kê chưa có lệnh pending | Không nhất thiết | So sánh phạm vi kỳ và trạng thái ghi sổ |
| Quầy hiển thị phí riêng, sao kê gộp phí vào dòng chuyển | Không nếu tổng đúng | Đối chiếu chi tiết phí và tổng ghi Nợ |
| Số dư khả dụng thấp hơn sổ cái do hold hợp lệ | Không nhất thiết | Đối chiếu hold/phong tỏa |
| Số dư sổ phụ khác GL control account | Có chênh lệch cần xác minh | Đối chiếu tổng sổ phụ cùng phạm vi |
| Sao kê nostro khác GL nostro | Có thể là timing item hoặc lỗi | Đối chiếu statement date/value date và journal |

Nếu chỉ là lỗi cache hoặc diễn giải, xử lý đồng bộ/hiển thị theo quyền. Không tạo journal tiền để sửa một sai khác giao diện.

## 17. Bút toán điều chỉnh phải cân bằng và đúng bản chất

Mỗi journal điều chỉnh phải có tổng Nợ bằng tổng Có theo đồng tiền hoặc cơ chế quy đổi được quy định. Cần kiểm tra:

- Tài khoản Nợ/Có đúng bản chất.
- Số tiền và đồng tiền đúng.
- Phí, thuế, lãi và gốc được tách đúng.
- Posting date/value date đúng theo phương án.
- Transaction ID, journal gốc và Discrepancy ID được liên kết.
- Không tạo lại tác động đã ghi đúng ở hệ thống khác.
- Không đưa chênh lệch vào suspense chỉ để cân journal mà thiếu căn cứ.

### Bổ sung journal và đảo journal khác nhau

- Bổ sung journal: ghi phần còn thiếu khi nghiệp vụ gốc đúng nhưng một thành phần chưa được hạch toán.
- Điều chỉnh journal: sửa phần ghi sai bằng bút toán có dấu vết.
- Đảo journal: tạo bút toán ngược để triệt tiêu một phần/toàn bộ journal gốc.
- Hoàn tiền: ghi nhận dòng tiền trả lại theo sự kiện thực tế.

Không dùng journal đảo toàn bộ khi chỉ sai một khoản phí nhỏ; không ghi bổ sung nếu journal gốc đã đầy đủ và vấn đề chỉ là settlement chưa về.

## 18. Số dư trước và sau xử lý

Để xác nhận chênh lệch đã giải quyết, phải chứng minh tác động số dư:

### Số dư sổ phụ tiền gửi

Số dư cuối = Số dư đầu + Tổng ghi Có khách hàng - Tổng ghi Nợ khách hàng

### Số dư GL theo bản chất

Với tài khoản có số dư thông thường bên Nợ:

Số dư Nợ cuối = Số dư Nợ đầu + Phát sinh Nợ - Phát sinh Có

Với tài khoản có số dư thông thường bên Có:

Số dư Có cuối = Số dư Có đầu + Phát sinh Có - Phát sinh Nợ

### Số dư khả dụng

Số dư khả dụng = Số dư sổ phụ đã ghi sổ - Hold - Phong tỏa/hạn chế + Hạn mức được phép sử dụng (nếu có)

Hold phải được giải phóng đúng khi chuyển sang ghi sổ hoặc khi giao dịch thất bại theo quy tắc. Không tính cùng một khoản vừa là hold vừa là ghi Nợ sau khi posting.

### Bảng số dư trước/sau cho ví dụ phí

Giả sử tài khoản khách hàng có 20.000.000 VND trước giao dịch:

| Thành phần | Trước | Tác động đúng | Sau |
|---|---:|---:|---:|
| Số dư sổ phụ | 20.000.000 | Nợ chuyển 5.000.000 và phí 3.000 | 14.997.000 |
| GL tiền gửi control | Số dư Có tương ứng | Giảm 5.003.000 | Giảm đúng bằng sổ phụ |
| GL clearing | Số dư theo lệnh đang chờ | Tăng Có 5.000.000 khi ghi Nợ nguồn | 5.000.000 chờ settlement |
| GL thu nhập phí | Số dư hiện tại | Tăng Có 3.000 | Tăng đúng phí đã thu |

Khi settlement, clearing giảm 5 triệu và nostro giảm 5 triệu. Không thay đổi thêm số dư khách hàng.

## 19. Phê duyệt và phân tách nhiệm vụ khi xử lý chênh lệch

Người phát hiện, người lập điều chỉnh, người duyệt và người đối soát sau xử lý có thể là các vai trò khác nhau. Phải áp dụng maker-checker theo chính sách.

| Vai trò | Trách nhiệm |
|---|---|
| Đơn vị phát hiện | Ghi nhận ngoại lệ, mã giao dịch và bằng chứng |
| Người điều tra | Xác định nguyên nhân và hệ thống sai |
| Người lập điều chỉnh | Tạo journal hoặc yêu cầu xử lý theo phương án |
| Người duyệt | Kiểm tra căn cứ, số tiền, tài khoản, ngày và thẩm quyền |
| Vận hành/kế toán | Post journal đúng nội dung được duyệt |
| Người đối soát độc lập | Xác nhận số dư và bằng chứng sau xử lý |
| Người đóng hồ sơ | Xác nhận đủ điều kiện đóng theo chính sách |

Người lập không tự phê duyệt nếu chính sách yêu cầu tách biệt. Người post journal không được tự đổi số tiền hoặc tài khoản so với nội dung đã duyệt. Nếu journal bị sửa, phải tạo phiên bản mới hoặc yêu cầu phê duyệt lại.

## 20. Khi nào cần điều chỉnh và khi nào chỉ cần theo dõi?

| Điều kiện | Xử lý |
|---|---|
| Hai hệ thống khác ngày nhưng vẫn trong thời hạn settlement | Theo dõi timing item, chưa tạo journal điều chỉnh |
| Settlement đã hoàn tất, GL thiếu journal settlement | Bổ sung journal settlement |
| Sổ phụ và GL cùng ghi đúng nhưng ứng dụng chậm | Sửa đồng bộ/hiển thị, không tạo bút toán tiền |
| Sổ phụ thu đúng phí, GL thiếu doanh thu phí | Bổ sung phần phí GL |
| Sổ phụ ghi trùng một giao dịch | Xác minh lệnh thanh toán và lập đảo/hoàn phần trùng |
| Hai giao dịch độc lập cùng số tiền | Giữ cả hai, không đảo theo suy đoán |
| Người nhận chưa xác định | Giữ suspense và tra soát; chưa ghi Có khách hàng |
| Giao dịch đã bị trả lại và tiền đã về | Ghi bút toán hoàn/đảo theo kết quả thực tế |
| Chênh lệch chỉ do hold hợp lệ | Giữ hold đến khi hết hiệu lực; không sửa GL nếu chưa có bút toán |

Timing item phải có ngày dự kiến và hạn theo dõi. Khi quá hạn, cần điều tra lại; không tự động chuyển thành chi phí hoặc thu nhập để làm sạch danh sách.

## 21. Tuổi tồn, escalation và trách nhiệm xử lý

Mỗi chênh lệch cần có Discrepancy ID và tối thiểu:

- Ngày phát hiện và ngày phát sinh gốc.
- Số tiền, đồng tiền, tài khoản và sản phẩm.
- Loại chênh lệch và mức độ ảnh hưởng.
- Hệ thống/bên đối tác đang chờ.
- Transaction ID, Journal ID và payment reference.
- Người/đơn vị phụ trách.
- Ngày dự kiến xử lý và SLA.
- Lịch sử yêu cầu thông tin, phê duyệt và cập nhật.
- Trạng thái cuối và bằng chứng đóng.

Phân nhóm tuổi tồn theo quy định nội bộ, ví dụ trong ngày, 1–2 ngày làm việc, 3–5 ngày và quá hạn. Ngưỡng cụ thể phụ thuộc loại giao dịch và scheme; giao dịch thanh toán nhanh không nên dùng cùng SLA với tra soát quốc tế.

Escalate khi:

- Chênh lệch ảnh hưởng số dư khách hàng hoặc gây ghi Nợ/Có sai.
- Tiền đã đi/đến nhưng không xác định được đối tượng.
- Clearing/nostro tồn quá thời hạn.
- Có dấu hiệu journal trùng hoặc gian lận.
- Thiếu chứng từ để chứng minh quyền giao dịch.
- Điều chỉnh có thể ảnh hưởng kỳ đã đóng, lãi, phí, DPD hoặc báo cáo đã phát hành.

## 22. Giao dịch chưa rõ kết quả

Khi hệ thống timeout hoặc phản hồi đối tác chưa về, không được mặc định giao dịch thất bại. Cần giữ trạng thái tra soát theo mã gốc.

Hồ sơ cần có:

- Channel request ID và Transaction ID.
- Journal ID nếu đã post.
- Payment instruction và clearing reference.
- Số dư sổ phụ, GL, hold và clearing.
- Timestamp gửi/nhận và phản hồi gần nhất.
- Bằng chứng từ nostro/đối tác.
- Người xử lý và thời hạn.

Nếu journal đã tồn tại, không post lại. Nếu tiền đã ghi Nợ nhưng chưa rõ settlement, theo dõi clearing và tra soát. Nếu tiền thực sự bị trả lại, lập bút toán hoàn liên kết gốc. Chỉ đóng khi có kết quả cuối hoặc ngoại lệ được người có thẩm quyền chấp thuận theo chính sách.

## 23. Đối soát tải cao và chạy lại batch

Ngày trả lương, cuối tháng hoặc giờ cao điểm có thể phát sinh nhiều giao dịch, retry và file gửi lại. Cần đối soát theo cả cấp batch và cấp dòng.

Yêu cầu:

- Mỗi batch có mã, phiên bản, ngày nghiệp vụ, số dòng và tổng tiền theo đồng tiền.
- Mỗi dòng có transaction ID riêng.
- Dòng đã post phải được giữ trạng thái và không post lại khi chạy lại batch.
- Dòng pending phải được tra soát theo mã gốc.
- Dòng lỗi phải có mã lỗi và nguyên nhân.
- Journal điều chỉnh phải liên kết với dòng gốc và discrepancy ID.
- Tổng Nợ/Có phải cân theo từng journal và batch.
- Không bù trừ chênh lệch giữa các khách hàng hoặc các đồng tiền khác nhau.
- Số dư khả dụng phải tính đúng hold, phong tỏa và giao dịch đã post.
- Báo cáo phải tách chênh lệch thực, timing item và lỗi hiển thị.

### Ví dụ batch 1.000 giao dịch

Một batch có 1.000 lệnh chuyển tiền:

- 990 lệnh đã ghi sổ thành công.
- 5 lệnh bị từ chối trước ghi sổ.
- 3 lệnh đang chờ xác nhận settlement.
- 2 lệnh có mã phản hồi trùng do đối tác gửi lại.

Khi batch timeout và được chạy lại:

- 990 lệnh thành công không được ghi sổ lần hai.
- 5 lệnh bị từ chối giữ trạng thái thất bại và giải phóng hold nếu có.
- 3 lệnh chờ được tra soát theo payment reference.
- 2 thông điệp trùng được nhận diện, không tạo journal mới.
- Tổng số dòng và tổng tiền theo trạng thái phải đối chiếu được với file nguồn.

### Độ trễ và SLA

Theo dõi riêng:

1. Thời gian phát hiện đến khi phân loại chênh lệch.
2. Thời gian thu thập chứng từ và xác minh nguyên nhân.
3. Thời gian phê duyệt journal điều chỉnh.
4. Thời gian post và cập nhật sổ phụ/GL.
5. Thời gian đối tác xác nhận settlement/hoàn tiền.
6. Thời gian xử lý timing item và suspense.
7. Thời gian đối soát sau điều chỉnh và đóng hồ sơ.

SLA nên có p95/p99 theo loại giao dịch, tỷ lệ chênh lệch quá hạn, tuổi tồn clearing/suspense, tỷ lệ journal điều chỉnh bị trả lại, tỷ lệ retry tạo trùng và tỷ lệ hồ sơ đóng thiếu bằng chứng. Không đánh giá đạt chỉ bằng số lượng hồ sơ được đóng nếu còn chênh lệch tiền chưa được giải quyết.

## 24. Tiêu chí xác nhận đóng chênh lệch

Một hồ sơ chỉ được đóng khi có thể trả lời “có” cho các câu hỏi:

- Giao dịch gốc và phạm vi đối chiếu đã được nhận diện đúng?
- Nguyên nhân chênh lệch đã được chứng minh bằng bằng chứng nguồn?
- Đã xác định hệ thống nào đúng/sai và vì sao?
- Phương án xử lý có đúng bản chất nghiệp vụ và được duyệt?
- Journal điều chỉnh/đảo đã post, cân bằng và liên kết gốc?
- Sổ phụ, GL, clearing/nostro và sao kê khớp sau xử lý?
- Số dư trước/sau, lãi, phí, DPD và hạn mức đã được kiểm tra?
- Không còn retry hoặc giao dịch độc lập bị phân loại nhầm?
- Timing item còn lại có thời hạn và người phụ trách?
- Người kiểm tra độc lập đã xác nhận hồ sơ?

Nếu một câu trả lời là “chưa”, hồ sơ phải ở trạng thái đang xử lý/đang theo dõi hoặc được chuyển cấp; không đánh dấu đóng để đạt chỉ tiêu.

## 25. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra khả năng chứng minh nguyên nhân, xử lý bằng hồ sơ và bút toán, rồi xác nhận kết quả đối soát. Mã GL, thời hạn và ngưỡng phê duyệt lấy từ chính sách ngân hàng có hiệu lực.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| TR-01 | Tạo hồ sơ chênh lệch giữa sổ phụ, GL và clearing | Có Discrepancy ID và liên kết mã giao dịch gốc |
| TR-02 | Một hồ sơ có nhiều mã hệ thống | Lưu ánh xạ channel ID, transaction ID, journal ID và payment reference |
| TR-03 | Xác minh chênh lệch bằng chứng từ gốc | Hồ sơ có lệnh/phiếu, số tiền, đồng tiền, tài khoản và timestamp |
| TR-04 | Chênh lệch chỉ do settlement chưa đến hạn | Phân loại timing item, có ngày dự kiến và chủ xử lý; không tạo journal giả |
| TR-05 | Settlement đã có trên sao kê nostro nhưng GL còn clearing | Bổ sung journal settlement; clearing giảm đúng, khách hàng không bị ghi Nợ lần hai |
| TR-06 | Sổ phụ đã ghi Nợ 5.003.000, GL mới ghi Nợ tiền gửi 5.000.000 | Xác định thiếu phí 3.000 và bổ sung Dr tiền gửi/Cr thu nhập phí theo biểu phí |
| TR-07 | Phí 3.000 không có căn cứ biểu phí | Không ghi thu nhập phí; yêu cầu xác minh hoặc điều chỉnh theo chính sách |
| TR-08 | Thu thừa phí 1.000 | Hoàn/điều chỉnh đúng 1.000; không đảo toàn bộ lệnh chuyển |
| TR-09 | GL đã post nhưng sổ phụ chưa cập nhật | Không post GL lần hai; khôi phục/đối chiếu sổ phụ theo transaction ID |
| TR-10 | Sổ phụ đã post nhưng GL thiếu journal | Bổ sung phần GL thiếu; sổ phụ không bị ghi lại |
| TR-11 | Tổng sổ phụ tiền gửi khác GL control account | So sánh cùng sản phẩm, đồng tiền, pháp nhân và thời điểm; xác định item cụ thể |
| TR-12 | Tiền nhận chưa xác định người hưởng | Ghi suspense và giữ hồ sơ tra soát; không ghi Có khách hàng suy đoán |
| TR-13 | Xác minh đúng người hưởng của khoản suspense | Dr suspense/Cr tiền gửi khách hàng, liên kết bằng chứng và journal |
| TR-14 | Clearing còn số dư nhưng chưa có settlement | Giữ timing item, tuổi tồn và SLA; không ép clearing về 0 |
| TR-15 | Một journal điều chỉnh được lập | Tổng Nợ bằng tổng Có và đúng đồng tiền/tài khoản |
| TR-16 | Journal điều chỉnh được post | Có Journal ID, posting date, người duyệt và liên kết Discrepancy ID |
| TR-17 | Chênh lệch do sai tài khoản GL | Tái phân loại đúng tài khoản; số dư tổng không bị thay đổi ngoài tác động hợp lệ |
| TR-18 | Chênh lệch do sai posting date | Xử lý theo kỳ mở/đóng và thẩm quyền; lưu ngày cũ/mới |
| TR-19 | Chênh lệch do sai value date | Điều chỉnh value date và tính lại lãi theo quy tắc; không ghi Có tiền gốc lần hai |
| TR-20 | Chênh lệch ngoại tệ | Đối chiếu đồng tiền gốc, tỷ giá, làm tròn và journal FX; không cộng hai đồng tiền trực tiếp |
| TR-21 | Phản hồi thanh toán đến muộn cho lệnh gốc | Cập nhật giao dịch gốc/clearing, không tạo journal khách hàng mới |
| TR-22 | Retry cùng transaction ID tạo hai journal | Nhận diện journal trùng và xử lý phần trùng bằng bút toán có căn cứ |
| TR-23 | Hai giao dịch độc lập cùng số tiền/người nhận | Giữ hai giao dịch riêng khi có hai mã/chỉ thị hợp lệ |
| TR-24 | Cùng transaction ID nhưng payload thay đổi | Báo xung đột, không ghi đè giao dịch gốc |
| TR-25 | Giao dịch gốc bị trả lại và tiền đã về | Ghi bút toán hoàn/đảo liên kết gốc, giữ lịch sử gốc |
| TR-26 | Người nhận đã sử dụng tiền, chưa thu hồi được | Không ghi Có lại người gửi khi chưa có căn cứ; theo dõi phải thu/tra soát |
| TR-27 | Chênh lệch chỉ do ứng dụng cache chậm | Xử lý đồng bộ/hiển thị, không tạo journal tiền |
| TR-28 | Số dư khả dụng khác sổ cái do hold hợp lệ | Đối chiếu hold/phong tỏa; không coi là chênh lệch GL nếu sổ phụ/GL đúng |
| TR-29 | Điều chỉnh làm thay đổi số dư khách hàng | Có bảng số dư trước/sau và kiểm tra công thức biến động |
| TR-30 | Điều chỉnh làm thay đổi lãi/phí/DPD | Tính lại đúng sản phẩm, ngày giá trị và hợp đồng |
| TR-31 | Journal đảo toàn bộ giao dịch | Có mã đảo, lý do, người duyệt và tham chiếu journal gốc |
| TR-32 | Chỉ một thành phần phí sai | Điều chỉnh phần phí, không đảo phần chuyển tiền đúng |
| TR-33 | Người lập journal cũng là người duyệt trong quy trình maker-checker | Chặn tự phê duyệt |
| TR-34 | Người post thay đổi tài khoản/số tiền so với phê duyệt | Yêu cầu duyệt lại; không post nội dung khác |
| TR-35 | Hồ sơ có đủ chứng từ nhưng journal còn nháp | Không cho đóng hồ sơ |
| TR-36 | Journal đã post nhưng chưa đối soát lại | Trạng thái adjusted, chưa được đóng |
| TR-37 | Đối soát sau điều chỉnh khớp sổ phụ và GL | Lưu báo cáo kết quả, thời điểm và người xác nhận |
| TR-38 | Sao kê nostro xác nhận settlement | Khớp payment reference, số tiền, đồng tiền và ngày |
| TR-39 | Clearing còn dư sau settlement | Tạo ngoại lệ và xác định journal/đối tác còn thiếu |
| TR-40 | Suspense giảm về 0 sau chuyển khoản | Chỉ đóng khi người nhận và bút toán đích được chứng minh |
| TR-41 | Timing item còn trong SLA | Theo dõi với ngày dự kiến, không đánh dấu đã xử lý xong |
| TR-42 | Timing item vượt SLA | Escalate, lưu lịch sử liên hệ và chủ xử lý |
| TR-43 | Một hồ sơ có nhiều giao dịch độc lập | Mỗi transaction ID có kết luận và bút toán riêng |
| TR-44 | Một giao dịch có nhiều journal hợp lệ (gốc, phí, settlement) | Tất cả journal liên kết cùng giao dịch và không trùng tác động |
| TR-45 | Chạy lại batch 1.000 dòng có 990 dòng đã post | Không post lại 990 dòng; xử lý riêng dòng lỗi/pending/trùng |
| TR-46 | Đối chiếu tổng Nợ/Có của batch | Cân theo từng đồng tiền và trạng thái xử lý |
| TR-47 | Hồ sơ điều chỉnh kỳ đã đóng | Có căn cứ, phê duyệt, posting date thực tế và đánh giá báo cáo |
| TR-48 | Hồ sơ đóng chênh lệch | Có nguyên nhân, bằng chứng, journal, kết quả sau xử lý và người đóng |
| TR-49 | Nhiều chênh lệch xử lý đồng thời | Không bù trừ giữa khách hàng/đồng tiền; mỗi hồ sơ có chủ và SLA |
| TR-50 | Tải cao, timeout và retry trong đối soát | p95/p99, tỷ lệ trùng, tuổi tồn và tính đúng số dư được theo dõi; không đóng thiếu bằng chứng |

### Những lỗi nghiệp vụ cần tránh

- Đóng chênh lệch chỉ vì tổng số dư bằng nhau mà không đối chiếu từng giao dịch.
- Coi timing item là lỗi hoặc coi khoản chưa settlement là đã xử lý xong.
- Tạo journal để sửa lỗi hiển thị/cache.
- Ghi Nợ khách hàng lần hai khi chỉ thiếu journal GL hoặc settlement.
- Ghi thêm phí vào sổ phụ khi khách hàng đã bị thu phí đúng.
- Đảo toàn bộ giao dịch khi chỉ sai một phần phí/thuế.
- Coi hai lệnh cùng số tiền/người nhận là giao dịch trùng nếu có hai chỉ thị hợp lệ.
- Coi retry cùng mã là giao dịch mới.
- Gộp clearing, suspense và tài khoản tiền gửi khách hàng để làm hết số dư treo.
- Chuyển suspense sang khách hàng không có bằng chứng người hưởng.
- Ghi journal không cân hoặc dùng suspense làm tài khoản đối ứng không có căn cứ.
- Bù trừ chênh lệch giữa khách hàng hoặc giữa các đồng tiền khác nhau.
- Đóng hồ sơ khi journal mới ở trạng thái nháp hoặc chưa đối soát sau post.
- Để người lập tự duyệt hoặc người post tự thay nội dung đã được duyệt.
- Không kiểm tra lại số dư, lãi, phí, hạn mức và DPD sau điều chỉnh.

Chênh lệch chỉ thực sự được xác nhận đã xử lý khi hồ sơ chứng minh được nguyên nhân, journal phản ánh đúng bản chất và đã ghi sổ, các hệ thống liên quan khớp sau điều chỉnh, số dư trước/sau được kiểm tra và người có thẩm quyền đã xác nhận kết quả. Retry cùng yêu cầu không được tạo tác động tài chính lần hai; hai giao dịch độc lập phải được giữ riêng. Những khoản còn chờ settlement hoặc chứng từ phải tiếp tục được quản lý như timing item/ngoại lệ với người phụ trách và thời hạn rõ ràng.
