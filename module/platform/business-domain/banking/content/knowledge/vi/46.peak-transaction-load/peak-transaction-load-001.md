# Mùa cao điểm thanh toán và mức tải theo từng loại giao dịch

Mùa cao điểm ngân hàng không chỉ làm tăng số lượng giao dịch. Nó làm thay đổi đồng thời **cơ cấu giao dịch, tốc độ phát sinh, mức độ đồng thời, nhu cầu tiền mặt, tải ghi sổ, tải kiểm soát rủi ro và lượng giao dịch phải tra soát**. Một hệ thống có thể xử lý tốt nhiều truy vấn số dư nhưng vẫn quá tải khi hàng loạt lệnh chuyển tiền cần kiểm tra số dư, giữ chỗ, phê duyệt, ghi Nợ, gửi clearing và chờ phản hồi liên ngân hàng.

Phân tích tải cao phải bắt đầu từ nghiệp vụ: khách hàng đang làm loại giao dịch nào, vào thời điểm nào, qua kênh nào, giao dịch tạo ra bao nhiêu bước kiểm soát và bút toán, có cần hệ thống bên ngoài hay không, và trạng thái tiền/hạn mức phải được giữ như thế nào khi xử lý chậm. Chỉ tiêu tải phải đo theo từng loại giao dịch và từng bước của vòng đời, không lấy tổng số request làm đại diện cho số giao dịch tài chính đã hoàn tất.

Trong mọi mùa cao điểm, nguyên tắc quan trọng nhất là **độ trễ có thể tăng trong giới hạn đã thống nhất, nhưng số dư, hạn mức và số lần ghi sổ phải luôn đúng**. Nếu phản hồi cuối chưa rõ, giao dịch phải được giữ trạng thái unknown và tra soát theo mã gốc. Một lệnh gửi lại do timeout chỉ được tạo một lần biến động tài chính; hai lệnh hợp lệ do khách hàng xác nhận riêng phải được xử lý như hai chỉ thị độc lập.

## 1. Mùa cao điểm phát sinh từ đâu?

Mùa cao điểm phụ thuộc phân khúc khách hàng, sản phẩm, kênh, lịch kinh doanh và đặc điểm kinh tế của địa bàn. Một ngân hàng bán lẻ, ngân hàng phục vụ doanh nghiệp xuất nhập khẩu và ngân hàng có mạng lưới chi trả lương có thể có biểu đồ tải rất khác nhau.

### Dịp Tết và kỳ nghỉ dài

Nhu cầu rút tiền mặt, chuyển tiền cho gia đình, thanh toán mua sắm, nạp tiền, thanh toán thẻ và tất toán/đáo hạn tiền gửi có thể tăng. Chi nhánh và ATM có thể chịu tải về tiền mặt trong khi kênh số chịu tải giao dịch điện tử. Lịch nghỉ và ngày làm việc bù cũng ảnh hưởng ngày giá trị, cut-off và thời điểm xử lý các lệnh liên ngân hàng.

### Ngày trả lương và ngày nhận thu nhập

Doanh nghiệp gửi file payroll hoặc tạo lệnh chi lương; nhân viên đồng thời kiểm tra số dư, rút tiền, chuyển tiền và thanh toán hóa đơn. Tải có thể tập trung trong một khoảng ngắn sau thời điểm chi lương. Một batch trả lương có hàng nghìn dòng không tương đương một giao dịch; từng item cần trạng thái, mã tham chiếu và kết quả riêng.

### Mùa tựu trường và các kỳ thu học phí

Phụ huynh chuyển tiền học phí, trường học thu học phí qua nhiều kênh, đơn vị thu hộ đối soát theo mã học sinh/hóa đơn. Rủi ro thường gặp là cùng một hóa đơn được thanh toán nhiều lần do khách hàng không thấy phản hồi, hoặc khoản tiền đã vào tài khoản trường nhưng chưa được phân bổ đúng người học.

### Ngày hội mua sắm và chiến dịch thương mại điện tử

Giao dịch thẻ, QR, chuyển khoản đến người bán, hoàn tiền và truy vấn cấp phép tăng mạnh. Tải có thể dồn vào một số merchant, cổng thanh toán hoặc ngân hàng nhận. Một giao dịch được cấp phép, một giao dịch được quyết toán và một khoản refund là các sự kiện khác nhau, phải được liên kết đúng.

### Cuối tháng, cuối quý và cuối năm

Doanh nghiệp thanh toán nhà cung cấp, trả lương, thuế, phí, trả nợ, giải ngân và đối soát công nợ. Các giao dịch có thể lớn, nhiều bên liên quan, nhiều cấp phê duyệt và có cut-off. Tải ghi sổ và báo cáo cuối kỳ thường tăng cùng lúc với tải giao dịch khách hàng.

### Kỳ nộp thuế, bảo hiểm và nghĩa vụ định kỳ

Nhiều doanh nghiệp thanh toán tới cùng cơ quan thu hoặc cùng đơn vị thụ hưởng. Việc nhận diện đúng mã tham chiếu, kỳ thu, tiểu mục và trạng thái hạch toán quan trọng không kém tốc độ chuyển tiền.

### Chu kỳ nông nghiệp, sản xuất và xuất nhập khẩu

Tùy địa bàn và khách hàng, tải có thể tăng vào mùa thu hoạch, mùa mua nguyên liệu, lịch nhập hàng, lịch tàu hoặc thời điểm thanh toán quốc tế. Các giao dịch có thể tập trung vào một số ngày giá trị, đồng tiền hoặc đối tác.

### Sự kiện bất thường

Thiên tai, gián đoạn điện/viễn thông, thay đổi chính sách, sự cố đối tác, tin tức gây lo ngại hoặc chiến dịch lừa đảo có thể làm tăng đột biến rút tiền, truy vấn, khóa thẻ, chuyển tiền hoặc khiếu nại. Đây là tải khó dự báo và có thể đi kèm tải tra soát, không chỉ tải giao dịch thành công.

## 2. Không dùng một con số tổng để mô tả tải

Một ngày có 10 triệu request không nói lên có bao nhiêu giao dịch tài chính hoàn tất. Một lần khách hàng mở màn hình có thể tạo nhiều truy vấn; một lệnh chuyển tiền có thể tạo nhiều thông điệp, kiểm tra và bút toán; một batch có thể chứa hàng nghìn chỉ thị.

### Các lớp tải cần phân biệt

| Lớp đo | Ví dụ | Ý nghĩa nghiệp vụ |
|---|---|---|
| Phiên/kết nối | Đăng nhập, mở ứng dụng, phiên quầy | Khả năng phục vụ khách hàng và kênh |
| Request | Truy vấn số dư, tra cứu lịch sử, gửi yêu cầu | Số lần hệ thống được gọi |
| Chỉ thị nghiệp vụ | Một lệnh chuyển tiền được khách hàng xác nhận | Số yêu cầu tài chính gốc |
| Thông điệp | Message gửi lại, phản hồi, thông điệp clearing | Số lần trao đổi giữa hệ thống |
| Giao dịch tài chính | Một lần ghi Nợ/Ghi Có hoặc cấp phép/settlement theo nghiệp vụ | Tác động thực tế đến tiền hoặc nghĩa vụ |
| Dòng bút toán | Nhiều dòng Nợ/Có cho một giao dịch | Khối lượng ghi sổ |
| Dòng clearing/settlement | Item thanh toán và khoản quyết toán ròng | Khối lượng xử lý giữa các tổ chức |
| Vụ việc ngoại lệ | Unknown, duplicate, unmatched, tra soát | Tải vận hành và đối soát |

### Tách giao dịch thành công, thất bại và pending

Không cộng tất cả lệnh đã nhận vào số giao dịch thành công. Báo cáo tải cần tách:

- Chỉ thị được tiếp nhận.
- Chỉ thị được chấp nhận/duyệt.
- Chỉ thị bị từ chối.
- Chỉ thị đang giữ chỗ hoặc chờ phê duyệt.
- Chỉ thị đã ghi sổ.
- Chỉ thị đã gửi ra rail.
- Chỉ thị đã được ngân hàng nhận xác nhận.
- Chỉ thị unknown hoặc đang tra soát.

### Đo theo từng kênh và từng sản phẩm

Tối thiểu phân tách mobile/internet banking, quầy, ATM, POS/e-commerce, QR, API doanh nghiệp, file batch, hệ thống thanh toán, core banking và hệ thống thẻ. Một kênh có thể tăng mạnh nhưng một hệ thống dùng chung như ledger, kiểm tra hạn mức hoặc dịch vụ xác thực mới là nút thắt.

## 3. Cách đo mức tải và thời gian xử lý

### Số giao dịch trong khoảng thời gian

Đo số chỉ thị nghiệp vụ được tiếp nhận và số giao dịch thực sự hoàn tất trong các khoảng 1 giây, 1 phút, 5 phút, 15 phút, 1 giờ và một ngày. Chọn khoảng đo phù hợp với loại giao dịch; tải cấp phép thẻ cần nhìn theo giây, trong khi batch payroll có thể được đánh giá theo cửa sổ xử lý và thời hạn hoàn tất file.

### TPS và tốc độ đỉnh

\[
\text{TPS} = \frac{\text{Số giao dịch trong khoảng đo}}{\text{Số giây của khoảng đo}}
\]

Ví dụ, 36.000 giao dịch trong 15 phút tương đương trung bình 40 giao dịch/giây trong khoảng đó. Tuy nhiên, nếu phần lớn giao dịch tập trung vào 2 phút đầu, TPS đỉnh cao hơn nhiều so với trung bình 15 phút. Phải đo histogram theo khoảng ngắn để nhận diện burst.

### Hệ số đỉnh

\[
\text{Peak factor} =
\frac{\text{Tốc độ cao nhất trong cửa sổ ngắn}}
{\text{Tốc độ trung bình trong kỳ tham chiếu}}
\]

Hệ số đỉnh cần tính riêng cho từng sản phẩm/kênh và từng hệ thống dùng chung. Không dùng một hệ số cố định cho mọi mùa cao điểm.

### Độ trễ p50, p95 và p99

- p50 cho biết thời gian xử lý của giao dịch ở giữa phân bố.
- p95 cho biết 95% giao dịch hoàn thành trong hoặc trước thời gian này.
- p99 cho biết phần đuôi chậm, thường phản ánh tắc nghẽn, phụ thuộc đối tác hoặc ngoại lệ.

Độ trễ phải đo từ góc nhìn khách hàng và theo từng chặng: nhận lệnh, kiểm tra, giữ chỗ, phê duyệt, ghi sổ, gửi thanh toán, nhận phản hồi và cập nhật trạng thái. Phản hồi “đã nhận yêu cầu” không được tính là giao dịch đã hoàn tất.

### Tỷ lệ lỗi và tỷ lệ timeout

Tách lỗi nghiệp vụ (số dư không đủ, sai thông tin, vượt hạn mức), lỗi xác thực, từ chối của đối tác, lỗi kỹ thuật và timeout. Timeout không chứng minh giao dịch thất bại; phải thống kê riêng số giao dịch có kết quả unknown.

### Độ sâu và tuổi hàng đợi

Số lượng item đang chờ cần đi cùng tuổi của item lâu nhất và tốc độ xử lý hàng đợi. Một hàng đợi có 10.000 giao dịch nhưng xử lý được 5.000 giao dịch/phút có thể ít rủi ro hơn hàng đợi 500 giao dịch mà không có tiến triển trong 20 phút.

\[
\text{Thời gian xả hàng đợi ước tính}
= \frac{\text{Số item đang chờ}}
{\text{Tốc độ xử lý thực tế mỗi giây}}
\]

Ước tính này chỉ có ý nghĩa khi tốc độ xử lý ổn định và không có phụ thuộc chặn; phải theo dõi thời gian thực tế và thời hạn nghiệp vụ.

## 4. Dự báo tải và chuẩn bị năng lực

### Dùng lịch nghiệp vụ và lịch sử

Kết hợp lịch trả lương, ngày đáo hạn, lịch thu thuế, kỳ thanh toán doanh nghiệp, ngày nghỉ, chiến dịch thương mại, mùa vụ khách hàng và lịch bảo trì đối tác. Dữ liệu lịch sử cần phân loại theo thứ trong tuần, ngày trong tháng, ngày trước/sau nghỉ lễ, sản phẩm và kênh.

### Dự báo theo loại giao dịch

Không dự báo tổng giao dịch rồi chia tỷ lệ bình quân. Cần ước lượng riêng:

- Số truy vấn số dư/lịch sử.
- Số lệnh chuyển nội bộ và liên ngân hàng.
- Số giao dịch thẻ cấp phép, quyết toán và hoàn.
- Số lượt rút/nộp tiền mặt và yêu cầu ATM.
- Số lệnh gửi/tất toán tiền gửi.
- Số lần giải ngân/trả nợ.
- Số giao dịch ngoại tệ/thanh toán quốc tế.
- Số item batch và số file.
- Số cảnh báo gian lận, yêu cầu phê duyệt và tra soát.

### Tính headroom

Năng lực chuẩn bị phải có khoảng dự phòng cho biến động ngoài dự báo, lỗi một thành phần và việc retry hợp lệ. Headroom không chỉ là số request còn trống; phải kiểm tra năng lực ledger, kiểm tra số dư, xác thực, fraud screening, approval, clearing và đối soát.

### Kiểm tra năng lực dùng chung

Ví dụ nhiều kênh cùng gọi một dịch vụ kiểm tra số dư. Nếu dịch vụ đó đạt TPS mục tiêu nhưng ledger ghi Nợ không theo kịp, giao dịch vẫn bị pending. Phải đánh giá năng lực toàn chuỗi và từng điểm phụ thuộc, không chỉ đánh giá riêng gateway.

### Mô hình hóa khối lượng bút toán

Một chuyển tiền có thể tạo nhiều dòng Nợ/Có: tiền gửi khách hàng, clearing, phí, thuế hoặc tài khoản trung gian. Một giao dịch thẻ có thể có authorization hold, presentment, settlement và reversal. Vì vậy, dự báo tải ghi sổ phải dựa trên số lượng posting line và loại bút toán trung bình/tối đa cho từng nghiệp vụ.

## 5. Mức tải theo từng loại giao dịch

### Truy vấn số dư và lịch sử

Truy vấn thường tăng mạnh khi khách hàng vừa nhận lương, vừa chuyển tiền hoặc đang chờ giao dịch. Một truy vấn không làm thay đổi số dư nhưng phải hiển thị trạng thái nhất quán với khoản hold, bút toán mới và giao dịch pending.

Yêu cầu nghiệp vụ:

- Hiển thị rõ số dư kế toán, số dư khả dụng, khoản phong tỏa và khoản giữ chỗ.
- Không hiển thị một giao dịch đã ghi Nợ như chưa tồn tại chỉ vì màn hình lịch sử cập nhật chậm.
- Phân biệt giao dịch đang xử lý, thành công, thất bại và unknown.
- Có thời điểm dữ liệu cập nhật cuối nếu số liệu chưa đồng bộ hoàn toàn.
- Truy vấn chậm không được làm khóa hoặc trì hoãn giao dịch ghi sổ quan trọng.

### Chuyển tiền nội bộ

Chuyển nội bộ có thể tăng mạnh khi khách hàng chia tiền, thanh toán hóa đơn hoặc chuyển giữa các tài khoản của cùng ngân hàng. Nghiệp vụ phải kiểm soát tài khoản nguồn và đích, số dư khả dụng, quyền giao dịch, hạn mức, hold và hai vế hạch toán.

Khi nhiều lệnh cùng trừ một tài khoản, mỗi lệnh phải kiểm tra số dư sau khi tính các khoản giữ và giao dịch đã được chấp nhận trước đó. Hai chỉ thị độc lập có thể cùng hợp lệ nếu tổng số tiền nằm trong số dư/hạn mức cho phép; không gộp chúng chỉ vì cùng tài khoản.

### Chuyển tiền liên ngân hàng nhanh

Giao dịch phụ thuộc thời gian phản hồi của rail, switch, clearing và ngân hàng nhận. Tải cao có thể tạo nhiều timeout dù lệnh đã được xử lý ở một bên.

Yêu cầu nghiệp vụ:

- Một chỉ thị gốc có mã tham chiếu ổn định.
- Retry liên kết cùng chỉ thị và không ghi Nợ lần hai.
- Nếu trạng thái unknown, tra cứu mã gốc và clearing reference trước khi gửi lại.
- Giữ khoản tiền/hạn mức theo chính sách cho đến khi có kết quả đủ tin cậy.
- Cập nhật kết quả cuối và bút toán hoàn/đảo nếu giao dịch thất bại hoặc bị trả lại.

### Chuyển tiền theo lô và payroll

Tải có thể dồn vào thời hạn chi lương hoặc thanh toán nhà cung cấp. Đo cả thời gian nhận file, kiểm tra cấu trúc, kiểm tra từng dòng, phê duyệt lô, thực hiện, phản hồi và đối soát.

Mỗi item phải có mã tham chiếu, số tiền, người thụ hưởng và trạng thái riêng. Một file có thể có dòng thành công, thất bại và pending. Gửi lại file không được xử lý lại các item đã thành công; item pending phải tra cứu trạng thái gốc.

### Giao dịch thẻ và QR

Tải cấp phép thường cần phản hồi nhanh; clearing/settlement có chu kỳ riêng. Đo riêng authorization, reversal, presentment, settlement, refund và chargeback. Không tính một authorization hold như một khoản ghi sổ cuối cùng nếu sản phẩm chưa quyết toán.

Nếu giao dịch được cấp phép nhưng phản hồi về thiết bị bị mất, lần thử lại của cùng giao dịch phải được đối chiếu theo tham chiếu và quy tắc mạng thẻ. Hai giao dịch mua riêng của khách hàng, dù cùng số tiền và merchant, vẫn là hai giao dịch nếu có hai lần xác nhận độc lập.

### Rút tiền ATM và giao dịch tiền mặt tại quầy

Tải cao tạo áp lực lên cả hệ thống cấp phép lẫn tồn quỹ. Phải dự báo tiền mặt theo ATM/chi nhánh, mệnh giá, địa điểm và lịch tiếp quỹ. Giao dịch ATM timeout sau khi máy đã nhả tiền là trường hợp phải tra soát trạng thái dispenser, journal ATM, core và bút toán; không tự động hoàn tiền chỉ dựa trên việc khách hàng báo chưa nhận phản hồi.

Tại quầy, cần tính tải giao dịch viên, kiểm soát viên, kiểm đếm tiền, phê duyệt giao dịch lớn và thời gian phục vụ. Một quầy đông khách không nhất thiết là nút thắt core; có thể là giới hạn tồn quỹ hoặc năng lực kiểm soát.

### Nộp tiền mặt

Tải tăng theo ngày thu tiền bán hàng, mùa vụ hoặc ngày doanh nghiệp nộp tiền. Kiểm soát số tiền nhận thực tế, kiểm đếm, chứng từ, tài khoản được ghi Có và sai lệch quỹ. Không ghi Có tài khoản trước khi có căn cứ nhận tiền theo quy trình.

### Tiền gửi có kỳ hạn

Ngày đáo hạn, cuối tháng hoặc chiến dịch lãi suất có thể làm tăng yêu cầu mở mới, tái tục, tất toán và truy vấn lãi. Tải tính lãi, phí và cập nhật trạng thái tiền gửi phải nhất quán với ngày giá trị và điều khoản hợp đồng.

Khi khách hàng gửi yêu cầu tất toán nhiều lần do ứng dụng chậm, phải phân biệt retry của cùng yêu cầu với hai chỉ thị độc lập. Không tất toán và ghi Có tài khoản nhận hai lần.

### Giải ngân và trả nợ

Cuối tháng/quý có thể tăng giải ngân doanh nghiệp, trả nợ và điều chỉnh lịch trả. Kiểm tra hạn mức còn lại, điều kiện giải ngân, số dư khoản vay, lãi/phí đến hạn và phân bổ khoản trả nợ. Một khoản trả nợ có thể phân bổ vào phí, lãi trong hạn, lãi quá hạn và gốc theo thứ tự hợp đồng/chính sách; không chỉ giảm dư nợ bằng tổng tiền nhận.

### Ngoại hối và chuyển tiền quốc tế

Tải phụ thuộc cut-off, múi giờ, lịch ngân hàng đại lý, đồng tiền, tỷ giá và kiểm soát chứng từ. Đo riêng thời gian báo giá, chốt tỷ giá, phê duyệt, kiểm tra tuân thủ, gửi SWIFT/rail, phản hồi ngân hàng trung gian và đối soát.

Nếu quote hết hiệu lực hoặc tỷ giá thay đổi vượt biên độ, không dùng phê duyệt cũ. Tải cao không cho phép bỏ kiểm tra tỷ giá, hạn mức vị thế hoặc phê duyệt ngoại hối.

### Phê duyệt và rà soát gian lận

Khi giao dịch tăng, số cảnh báo và hồ sơ chờ duyệt cũng tăng. Cần dự báo tải theo số lượng cảnh báo, tỷ lệ cần xác thực tăng cường, thời gian rà soát thủ công và số giao dịch cần phê duyệt nhiều cấp. Không hạ ngưỡng kiểm soát chỉ để giảm hàng đợi nếu chưa có quyết định chính sách.

## 6. Kiểm soát số dư khi nhiều giao dịch đồng thời

Đây là yêu cầu cốt lõi trong mùa cao điểm. Nhiều kênh có thể cùng gửi lệnh trừ một tài khoản trong một thời điểm. Nếu tất cả cùng đọc số dư cũ rồi cùng chấp nhận, tổng số tiền có thể vượt số dư khả dụng.

### Ví dụ hai lệnh cùng kiểm tra một số dư

Tài khoản có số dư kế toán 100 triệu đồng, đã phong tỏa 10 triệu đồng, không có thấu chi. Số dư khả dụng là 90 triệu. Hai chỉ thị độc lập đến gần như đồng thời:

- Lệnh A chuyển 60 triệu đồng.
- Lệnh B chuyển 50 triệu đồng.

Nếu cả hai cùng đọc số dư khả dụng 90 triệu và cùng được chấp nhận mà không giữ chỗ nguyên tử, ngân hàng có thể cam kết chi tổng 110 triệu, vượt khả năng 20 triệu. Quy tắc phải đảm bảo khi giữ chỗ lệnh đầu, số dư khả dụng còn 30 triệu; lệnh thứ hai bị từ chối hoặc chờ theo chính sách.

### Hold và ghi sổ

Khi giao dịch được chấp nhận nhưng chưa ghi Nợ, khoản hold làm giảm số dư khả dụng. Khi ghi Nợ thành công, hold được chuyển thành biến động thực tế và không được trừ thêm lần nữa.

| Thời điểm | Số dư kế toán | Hold | Số dư khả dụng |
|---|---:|---:|---:|
| Ban đầu, đã phong tỏa 10 triệu | 100 triệu | 0 | 90 triệu |
| Giữ chỗ lệnh A 60 triệu | 100 triệu | 60 triệu | 30 triệu |
| Lệnh B 50 triệu đến sau | 100 triệu | 60 triệu | Không đủ 50 triệu khả dụng |
| Lệnh A ghi Nợ, hold được tất toán | 40 triệu | 0 | 30 triệu |

Số dư khả dụng sau khi lệnh A ghi Nợ là 30 triệu vì 10 triệu vẫn bị phong tỏa. Không được vừa giữ 60 triệu vừa trừ Nợ 60 triệu trong công thức khả dụng.

### Hai lệnh độc lập không phải retry

Nếu khách hàng thực sự xác nhận hai lệnh riêng, mỗi lệnh phải có mã chỉ thị riêng. Ngân hàng phải kiểm tra từng lệnh và tổng tác động đến số dư. Nếu chỉ một lệnh đủ tiền, kết quả phụ thuộc thứ tự/ưu tiên được quy định; không tự gộp hai lệnh thành một lệnh 110 triệu.

### Một lệnh bị gửi lại

Nếu lệnh A timeout và được gửi lại, lần gửi lại phải liên kết mã gốc. Nó không được tạo thêm hold 60 triệu hoặc ghi Nợ thêm 60 triệu. Nếu kết quả lệnh gốc chưa rõ, giữ trạng thái unknown và tra soát.

## 7. Tính đúng của bút toán và số dư

Tải cao làm tăng nguy cơ một phần giao dịch đã ghi sổ nhưng phần còn lại chưa cập nhật, hoặc một thông điệp retry sinh bút toán trùng.

### Bút toán phải cân

Mỗi journal phải cân Nợ/Có theo đồng tiền và quy tắc kế toán. Một giao dịch chuyển tiền có thể có nhiều tài khoản đối ứng nhưng tổng Nợ và tổng Có phải cân theo đơn vị tiền tệ/hạch toán tương ứng.

### Không đánh dấu thành công trước khi đủ điều kiện

Đã nhận yêu cầu, đã giữ chỗ, đã phê duyệt, đã gửi clearing và đã được người thụ hưởng ghi Có là các trạng thái khác nhau. Giao diện và báo cáo phải phản ánh đúng mức hoàn tất. Không hiển thị “thành công” chỉ vì đã tạo journal nội bộ nếu thanh toán bên ngoài còn pending.

### Thứ tự sự kiện

Một tài khoản có thể nhận nhiều giao dịch cùng lúc: ghi Có lương, ghi Nợ chuyển tiền, thu phí, trả nợ hoặc phong tỏa. Phải có quy tắc xác định thứ tự hiệu lực, ngày giá trị, thứ tự ưu tiên và cách xử lý khi giao dịch đến muộn. Không để một cập nhật cũ ghi đè số dư mới.

### Điều chỉnh và đảo bút toán

Không sửa trực tiếp/xóa bút toán gốc để xử lý sai lệch. Tạo bút toán điều chỉnh hoặc đảo có tham chiếu giao dịch gốc, lý do, người phê duyệt và ngày giá trị phù hợp. Đối soát phải nhìn thấy cả giao dịch gốc lẫn điều chỉnh.

## 8. Retry, timeout và giao dịch unknown trong mùa cao điểm

### Timeout không đồng nghĩa thất bại

Khi hệ thống không nhận được phản hồi đúng hạn, lệnh có thể đã được xử lý ở core, clearing hoặc ngân hàng nhận. Trạng thái phải là unknown/đang tra soát cho đến khi có bằng chứng xác định.

### Dữ liệu dùng để tra cứu

- Mã chỉ thị nghiệp vụ gốc.
- Idempotency key và phạm vi của key.
- Các Message ID và quan hệ retry.
- EndToEndId/UETR nếu rail hỗ trợ.
- Core Transaction ID và Journal/Posting ID.
- Clearing reference và Settlement ID.
- Receiving Bank Reference và dòng sao kê.
- Số tiền, đồng tiền, tài khoản nguồn/đích, phí và ngày giá trị.
- Trạng thái hold, bút toán và phản hồi của từng bên.

### Quy tắc retry

- Gửi lại cùng chỉ thị phải dùng mã gốc/idempotency key đúng phạm vi.
- Cùng key nhưng payload khác phải bị chặn hoặc yêu cầu chỉ thị mới.
- Không tạo thêm hold, ghi Nợ, clearing hoặc phí cho retry.
- Nếu giao dịch gốc đã thành công, trả lại kết quả gốc.
- Nếu đang unknown, tra cứu trước khi gửi lại.
- Nếu thất bại chắc chắn, giải phóng hold đúng một lần.

### Phân biệt hai chỉ thị độc lập

Hai lệnh cùng tài khoản, cùng số tiền và cùng người thụ hưởng vẫn có thể là hai giao dịch hợp lệ nếu khách hàng xác nhận riêng và có hai mã nghiệp vụ gốc. Cả hai được kiểm tra số dư/hạn mức riêng; nếu cùng thành công, tổng biến động là tổng hai lệnh.

### Quản lý tồn đọng unknown

Mỗi giao dịch unknown cần người phụ trách, thời hạn tra soát, đơn vị liên hệ, số tiền đang giữ/đã ghi Nợ và trạng thái mới nhất. Không đóng ngày bằng cách tự đổi unknown thành thành công/thất bại. Giao dịch pending phải được bàn giao có kiểm soát.

## 9. Phê duyệt, hạn mức và kiểm soát gian lận khi tải cao

### Hạn mức khách hàng

Hạn mức ngày, hạn mức theo sản phẩm và hạn mức chuyển tiền phải được cập nhật trên trạng thái dùng chung giữa các kênh. Không để chi nhánh, mobile banking và API doanh nghiệp cùng sử dụng một hạn mức cũ.

### Hạn mức người phê duyệt

Nếu nhiều lệnh cùng chờ một người duyệt, phải theo dõi tổng giá trị đang chờ và đã duyệt nhưng chưa thực hiện theo chính sách. Không cho phép nhiều giao dịch đồng thời cùng tiêu thụ vượt quyền phê duyệt.

### Phân cấp theo rủi ro

Giao dịch giá trị lớn, ngoại tệ, thay đổi người thụ hưởng hoặc có cảnh báo nghiêm trọng có thể cần nhiều bước kiểm tra. Trong mùa cao điểm, cần bố trí đủ nhân sự và thời gian phản hồi; không bỏ bước maker-checker để giảm hàng đợi.

### Cảnh báo sai và tỷ lệ từ chối

Khi khối lượng tăng, số cảnh báo sai tuyệt đối có thể tăng dù tỷ lệ cảnh báo sai không đổi. Theo dõi cả tỷ lệ lẫn số lượng, thời gian chờ và khiếu nại. Nếu mô hình hoặc dữ liệu chậm, áp dụng phương án dự phòng đã được phê duyệt; không mặc định chấp nhận mọi giao dịch.

### Giao dịch nghi ngờ bị thao túng

Trong các đợt cao điểm, kẻ gian có thể lợi dụng sự vội vàng, giả mạo nhân viên hoặc hướng dẫn khách hàng chuyển tiền. Nếu khách hàng xác nhận nhưng có dấu hiệu bị lừa, cần xác minh an toàn và đánh giá bối cảnh; không coi việc khách hàng bấm xác nhận là bằng chứng duy nhất giao dịch hợp lệ.

## 10. Hàng đợi, ưu tiên và thời hạn xử lý

Không phải mọi giao dịch chậm đều có cùng mức độ ảnh hưởng. Ngân hàng cần phân loại theo tính khẩn cấp và hậu quả tài chính.

### Nhóm cần phản hồi gần thời gian thực

Ví dụ cấp phép thẻ, kiểm tra số dư khả dụng, xác thực và quyết định tức thời cho giao dịch nhỏ theo chính sách. Nếu không thể trả kết quả trong SLA, phải dùng quy tắc timeout/fallback đã thống nhất với sản phẩm và mạng thanh toán.

### Nhóm có thể xử lý bất đồng bộ

Ví dụ batch payroll, đối soát file, cập nhật sao kê, tính lãi định kỳ hoặc một số báo cáo. Cần có thời hạn hoàn tất, trạng thái theo item và khả năng tra cứu tiến độ.

### Nhóm cần ưu tiên do rủi ro tiền

Giao dịch đã ghi Nợ nhưng chưa xác định người thụ hưởng, giao dịch unknown có giá trị lớn, giao dịch có nguy cơ ghi Nợ trùng, khoản giữ sắp hết hạn hoặc giao dịch cần can thiệp trước cut-off phải được đưa vào hàng đợi ưu tiên theo chính sách.

### Không để hàng đợi già hóa

Theo dõi tuổi của giao dịch lâu nhất, số lượng theo dải thời gian và tỷ lệ xử lý đúng SLA. Một hàng đợi có lượng thấp nhưng có giao dịch tồn đọng nhiều giờ có thể gây khiếu nại và sai lệch cuối ngày.

### Bàn giao giữa ca

Hồ sơ pending phải có mã giao dịch, số tiền, đồng tiền, trạng thái hold/bút toán, tham chiếu các bên, bước đã thực hiện, việc còn lại, người/đơn vị tiếp nhận và thời hạn. Không bàn giao bằng ghi chú chung như “đang kiểm tra”.

## 11. Cut-off, ngày giá trị và xử lý cuối ngày

Tải cao thường trùng với cut-off thanh toán, giờ đóng sổ hoặc ngày làm việc cuối kỳ. Một lệnh được tiếp nhận trước cut-off chưa chắc được quyết toán trong cùng ngày nếu rail hoặc ngân hàng nhận có lịch riêng.

### Phân biệt thời điểm

- Thời điểm khách hàng tạo/xác nhận chỉ thị.
- Thời điểm ngân hàng tiếp nhận.
- Thời điểm phê duyệt.
- Thời điểm ghi Nợ/Ghi Có.
- Ngày hạch toán.
- Ngày giá trị.
- Thời điểm gửi clearing.
- Thời điểm clearing quyết toán.
- Thời điểm ngân hàng nhận ghi Có.

Không thay thế các mốc này bằng một timestamp chung.

### Lệnh sau cut-off

Xác định rõ lệnh được xử lý ngay, chuyển sang ngày làm việc kế tiếp hay giữ trạng thái chờ. Thông báo cho khách hàng ngày giá trị dự kiến và điều kiện liên quan. Không ghi lùi ngày hoặc đổi ngày giá trị chỉ để đạt báo cáo.

### Đóng sổ khi còn giao dịch pending

Giao dịch pending/unknown được đưa vào danh sách tồn đọng với số dư, khoản giữ, clearing và tham chiếu tương ứng. Đối soát cuối ngày phải tách giao dịch đã hoàn tất khỏi giao dịch chưa rõ; không ép tất cả thành công/thất bại.

### Đối chiếu số dư

\[
\text{Số dư cuối kỳ}
= \text{Số dư đầu kỳ}
+ \text{Ghi Có đã hạch toán}
- \text{Ghi Nợ đã hạch toán}
\pm \text{Điều chỉnh hợp lệ}
\]

Số dư khả dụng được tính riêng:

\[
\text{Số dư khả dụng}
= \text{Số dư kế toán}
- \text{Phong tỏa}
- \text{Hold hợp lệ}
+ \text{Hạn mức thấu chi được phép}
\]

Không trừ khoản hold lần hai sau khi giao dịch đã ghi Nợ và hold được tất toán.

## 12. Quản trị tiền mặt và thanh khoản trong mùa cao điểm

Tải giao dịch tiền mặt khác tải thanh toán điện tử: ngân hàng cần có đủ tiền mặt đúng nơi, đúng mệnh giá và đúng thời điểm; đồng thời duy trì thanh khoản để đáp ứng nghĩa vụ thanh toán.

### Dự báo tiền mặt ATM/chi nhánh

Phân tích lượng rút/nộp theo địa điểm, ngày trong tuần, kỳ lương, kỳ nghỉ, mệnh giá và lịch tiếp quỹ. Cần có ngưỡng cảnh báo tồn quỹ, kế hoạch tiếp quỹ, phương án ATM ngừng hoạt động và xử lý giao dịch máy không nhả tiền.

### Không đồng nhất số dư khách hàng với tiền mặt tại quầy

Khách hàng có số dư khả dụng không có nghĩa quầy/ATM có đủ tiền mặt để chi ngay. Nếu thiếu tiền mặt, thông báo khả năng phục vụ, thời gian hoặc địa điểm thay thế theo chính sách; không ghi Nợ nếu chưa chi tiền hoặc chưa có căn cứ ghi nhận nghĩa vụ.

### Thanh khoản thanh toán

Dự báo dòng tiền ra/vào theo rail, settlement cycle, thời điểm trả lương, thuế, thanh toán doanh nghiệp và ngoại tệ. Không để việc chậm nạp thanh khoản hoặc hạn mức settlement gây ra từ chối dây chuyền khi tài khoản khách hàng đã đủ điều kiện.

### Hạn mức intraday

Theo dõi hạn mức thanh toán trong ngày, tài sản đủ điều kiện, khoản đã sử dụng và phần còn khả dụng. Giao dịch pending có thể chiếm hạn mức tùy quy tắc; phải giải phóng khi thất bại chắc chắn và chuyển sang sử dụng thực tế khi settlement.

## 13. Ví dụ tính tải theo mùa cao điểm

Các số liệu dưới đây chỉ minh họa cách tính, không phải SLA hoặc năng lực chuẩn của một ngân hàng.

### Ví dụ A: cao điểm trả lương

Một ngân hàng xử lý 180.000 item payroll trong cửa sổ 30 phút. Nếu phân bố đều:

\[
\text{TPS trung bình} = \frac{180.000}{30 \times 60} = 100
\]

Giả định tải thực tế tập trung theo burst với peak factor 2,5:

\[
\text{TPS đỉnh ước tính} = 100 \times 2,5 = 250
\]

Đơn vị vận hành cần kiểm tra không chỉ khả năng nhận 250 item/giây mà cả kiểm tra tài khoản thụ hưởng, kiểm tra hạn mức, ghi Nợ từng item, gửi clearing và cập nhật kết quả từng dòng. Nếu file có 180.000 item nhưng chỉ 170.000 thành công, 5.000 thất bại và 5.000 pending, báo cáo phải giữ nguyên ba nhóm trạng thái.

### Ví dụ B: truy vấn tăng sau khi nhận lương

Trong 10 phút sau khi trả lương, có 300.000 truy vấn số dư. TPS trung bình là 500. Nếu cùng lúc có 80.000 lệnh chuyển tiền trong 10 phút, TPS trung bình chuyển tiền là khoảng 133,3. Hai loại tải cùng dùng dịch vụ tài khoản; phải kiểm tra tổng tải đọc/ghi và khả năng giữ chỗ, không chỉ cộng TPS thành một con số.

### Ví dụ C: giao dịch thẻ trong chiến dịch mua sắm

Trong 5 phút có 90.000 yêu cầu cấp phép, trung bình 300 yêu cầu/giây. Nếu 2% timeout, có 1.800 giao dịch cần kiểm tra trạng thái. Không được tự gửi lại 1.800 giao dịch thành lệnh mua mới; cần phân loại đã cấp phép, bị từ chối, unknown và retry hợp lệ theo mã giao dịch.

### Ví dụ D: hai lệnh trên cùng tài khoản

Số dư khả dụng là 90 triệu đồng. Hai lệnh độc lập 60 triệu và 50 triệu đến gần nhau. Nếu lệnh 60 triệu giữ chỗ trước, lệnh 50 triệu không đủ số dư khả dụng. Nếu lệnh đầu thất bại chắc chắn và hold được giải phóng, lệnh thứ hai có thể được đánh giá lại theo quy tắc. Nếu lệnh đầu chỉ unknown, không giải phóng hold dựa trên timeout đơn thuần.

### Ví dụ E: hàng đợi tra soát

Có 12.000 giao dịch unknown. Đơn vị xử lý xác minh được trung bình 400 giao dịch/phút khi không có phát sinh mới:

\[
\text{Thời gian xả lý thuyết} = \frac{12.000}{400} = 30\text{ phút}
\]

Nếu trong thời gian đó tiếp tục phát sinh 100 giao dịch/phút, tốc độ giảm backlog ròng chỉ còn 300 giao dịch/phút; thời gian xả thực tế tối thiểu khoảng 40 phút. Cần cộng thêm thời gian chờ đối tác và xử lý các trường hợp phức tạp.

## 14. Kịch bản tải cao và kết quả nghiệp vụ mong đợi

| Kịch bản | Áp lực chính | Kết quả nghiệp vụ cần bảo đảm |
|---|---|---|
| Nhiều khách hàng truy vấn số dư sau trả lương | Tải đọc và cập nhật sao kê | Hiển thị số dư/hold nhất quán; truy vấn không làm nghẽn ghi sổ |
| Payroll nhiều dòng cùng lúc | Kiểm tra từng item, ghi Nợ và clearing | Trạng thái từng dòng; không xử lý trùng khi tải lại file |
| Nhiều chuyển tiền từ một tài khoản | Cạnh tranh số dư và hạn mức | Giữ chỗ đúng thứ tự; không vượt số dư khả dụng |
| Retry hàng loạt do timeout kênh | Nhiều thông điệp lặp | Một chỉ thị chỉ có một lần biến động tài chính |
| Hai lệnh độc lập cùng số tiền | Nguy cơ ghép nhầm | Hai mã gốc được xử lý riêng |
| Cấp phép thẻ tăng đột biến | SLA phản hồi và hold | Trả kết quả theo chính sách; tách authorization và settlement |
| ATM hết tiền hoặc lỗi dispenser | Tồn quỹ và giao dịch không rõ | Đối chiếu journal ATM/core; không hoàn hoặc ghi Nợ sai |
| Tất toán tiền gửi hàng loạt | Tính lãi, phí và chuyển tiền | Tất toán đúng một lần; đúng ngày giá trị và số tiền |
| Giải ngân cuối kỳ | Kiểm tra điều kiện và hạn mức | Không vượt cam kết; giảm phần chưa giải ngân đúng một lần |
| Thanh toán quốc tế gần cut-off | FX, phê duyệt, correspondent bank | Dùng quote còn hiệu lực; theo dõi từng chặng và unknown |
| Dịch vụ fraud screening chậm | Hàng đợi cảnh báo | Áp dụng fallback được duyệt; không bỏ kiểm soát bắt buộc |
| Clearing phản hồi chậm | Pending và đối soát | Tra cứu mã gốc; không gửi lệnh mới hoặc ghi Nợ lần hai |

## 15. Chỉ số giám sát theo nghiệp vụ

### Chuyển tiền

- Số chỉ thị/giây và số tiền/giây theo kênh.
- Tỷ lệ thành công, từ chối, timeout và unknown.
- p95/p99 từ tiếp nhận đến ghi Nợ và đến xác nhận ngân hàng nhận.
- Số hold, tuổi hold và số hold quá hạn.
- Số retry, tỷ lệ retry được nhận diện đúng và số bút toán trùng.
- Số giao dịch pending theo rail, ngân hàng nhận và ngày giá trị.

### Thẻ

- TPS authorization, reversal, clearing và settlement.
- p95/p99 thời gian phản hồi cấp phép.
- Tỷ lệ timeout, decline do kỹ thuật và decline do nghiệp vụ.
- Số authorization chưa quyết toán, số hold quá hạn và số chargeback.
- Chênh lệch giữa authorization amount và presentment amount.

### Tiền mặt

- Lượt rút/nộp theo ATM/chi nhánh và mệnh giá.
- Tồn quỹ, tỷ lệ ATM hết tiền và thời gian tiếp quỹ.
- Giao dịch dispenser timeout/partial dispense.
- Chênh lệch journal ATM với core và số vụ tra soát.

### Tiền gửi và tín dụng

- Số mở mới/tái tục/tất toán theo khoảng thời gian.
- Số lần tính lãi, phí và cập nhật trạng thái.
- Số lệnh giải ngân/trả nợ và thời gian phân bổ.
- Số hồ sơ pending do thiếu điều kiện hoặc chờ phê duyệt.
- Chênh lệch giữa cam kết, hạn mức còn lại và dư nợ.

### Đối soát và sổ cái

- Số journal/phút và tỷ lệ journal cân.
- Số giao dịch chưa có mã tham chiếu đối ứng.
- Số unmatched, ambiguous, duplicate và matched-with-variance.
- Số giao dịch unknown và tuổi tồn đọng.
- Chênh lệch core-clearing, clearing-bank nhận và core-sao kê.
- Thời gian hoàn tất đối soát cuối ngày.

### Kiểm soát rủi ro và phê duyệt

- Số cảnh báo/phút theo loại giao dịch.
- Tỷ lệ step-up, hold, decline, refer và cảnh báo sai.
- p95/p99 thời gian rà soát thủ công.
- Số hồ sơ chờ theo cấp phê duyệt và tuổi hồ sơ.
- Số giao dịch vượt hạn mức hoặc bị chặn do quyền.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các mục tiêu TPS, p95/p99, thời hạn xử lý và headroom phải được ngân hàng xác định theo lịch sử, cam kết dịch vụ, rail, sản phẩm và mức độ rủi ro. Những con số trong ví dụ chỉ để minh họa phép tính.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| PL-01 | Lập dự báo cho mùa cao điểm | Phân loại theo ngày, khung giờ, kênh và loại giao dịch |
| PL-02 | Có ngày trả lương hoặc file payroll lớn | Dự báo số file, item, giá trị và cửa sổ hoàn tất |
| PL-03 | Có chiến dịch thẻ/QR | Dự báo riêng authorization, reversal, settlement và refund |
| PL-04 | Có kỳ đáo hạn tiền gửi | Dự báo mở mới, tái tục, tất toán, truy vấn và tính lãi |
| PL-05 | Có kỳ giải ngân/trả nợ doanh nghiệp | Dự báo số hồ sơ, số lần rút vốn, trả nợ và phê duyệt |
| PL-06 | Có lịch cut-off hoặc ngày nghỉ | Xác định ngày hạch toán, ngày giá trị và lịch rail |
| PL-07 | Đo TPS theo cửa sổ ngắn | Nhận diện burst và peak factor theo từng nghiệp vụ |
| PL-08 | Báo cáo tổng request | Tách request, chỉ thị, message, giao dịch tài chính và posting line |
| PL-09 | Đo độ trễ | Có p50/p95/p99 từ góc nhìn khách hàng và từng chặng |
| PL-10 | Timeout tăng trong giờ cao điểm | Phân loại lỗi kỹ thuật, lỗi nghiệp vụ và unknown |
| PL-11 | Hàng đợi tăng | Báo số lượng, tuổi lâu nhất và tốc độ xả backlog |
| PL-12 | Chuẩn bị năng lực | Kiểm tra toàn chuỗi kênh, core, ledger, fraud, approval và clearing |
| PL-13 | Nhiều giao dịch cùng tài khoản | Không chấp nhận tổng hold vượt số dư khả dụng/hạn mức |
| PL-14 | Hai lệnh độc lập cùng tài khoản | Có hai mã chỉ thị; đánh giá riêng và cộng dồn biến động nếu đều thành công |
| PL-15 | Một lệnh bị retry | Một mã gốc; không giữ chỗ/ghi Nợ/ghi Có lần hai |
| PL-16 | Retry cùng idempotency key nhưng payload khác | Chặn hoặc yêu cầu chỉ thị mới theo quy tắc |
| PL-17 | Giao dịch chuyển tiền đã ghi Nợ nhưng timeout | Đặt unknown và tra cứu mã gốc; không gửi lệnh mới |
| PL-18 | Giao dịch unknown đã giữ chỗ | Duy trì hoặc giải phóng chỉ khi có căn cứ theo trạng thái |
| PL-19 | Giao dịch thất bại chắc chắn | Giải phóng hold và hạn mức đúng một lần |
| PL-20 | Giao dịch thành công sau hold | Chuyển hold thành bút toán; không trừ hai lần |
| PL-21 | Giao dịch thẻ được cấp phép | Tách authorization hold với settlement cuối |
| PL-22 | Giao dịch thẻ reversal/refund | Có mã tham chiếu gốc và điều chỉnh tương ứng |
| PL-23 | ATM timeout sau khi máy nhả tiền | Đối chiếu dispenser journal, core và tiền thực tế trước hoàn |
| PL-24 | ATM không đủ tiền | Không ghi Nợ nếu chưa chi tiền hoặc chưa có căn cứ |
| PL-25 | Nộp tiền mặt tại quầy | Ghi Có theo số tiền thực nhận và chứng từ kiểm đếm |
| PL-26 | Tất toán tiền gửi được gửi lại | Một yêu cầu gốc, một lần tất toán và một lần ghi Có |
| PL-27 | Tính lãi/đáo hạn hàng loạt | Đúng ngày giá trị, lãi, thuế/phí và trạng thái hợp đồng |
| PL-28 | Giải ngân nhiều khoản cùng hạn mức | Không vượt cam kết; giảm phần chưa giải ngân đúng một lần |
| PL-29 | Trả nợ nhiều khoản đồng thời | Phân bổ gốc/lãi/phí đúng hợp đồng và thứ tự quy định |
| PL-30 | Chuyển tiền ngoại tệ giờ cao điểm | Quote còn hiệu lực; lưu tỷ giá, nguồn và thời điểm |
| PL-31 | Giao dịch gần cut-off | Áp dụng đúng lịch rail, ngày hạch toán và ngày giá trị |
| PL-32 | Fraud screening chậm | Áp dụng phương án dự phòng được phê duyệt; không tự bỏ kiểm soát |
| PL-33 | Nhiều hồ sơ chờ một cấp phê duyệt | Không vượt hạn mức người duyệt; có tuổi hồ sơ và cảnh báo |
| PL-34 | Batch có dòng thành công/thất bại/pending | Trạng thái từng item; không đánh đồng trạng thái file |
| PL-35 | Gửi lại batch | Không xử lý lại item đã thành công |
| PL-36 | Clearing trả kết quả chậm | Tra cứu clearing reference; giữ unknown và không ghi Nợ lần hai |
| PL-37 | Ngân hàng nhận đã ghi Có nhưng chưa có ACK | Đối chiếu phía nhận và cập nhật giao dịch gốc |
| PL-38 | Nhiều giao dịch tạo nhiều dòng bút toán | Mỗi journal cân Nợ/Có theo đồng tiền và chế độ |
| PL-39 | Đối soát cuối ngày còn pending | Có danh sách, mã gốc, số tiền, trạng thái, người phụ trách và hạn tra soát |
| PL-40 | Giao dịch có phí | Tách tiền gốc và phí; không coi phần phí là chênh lệch clearing |
| PL-41 | Giao dịch ngoại tệ qua nhiều chặng | Đối chiếu tiền gốc, tỷ giá, phí và số tiền thực nhận |
| PL-42 | Số dư kế toán và khả dụng | Tính riêng hold/phong tỏa; không trừ hold sau khi đã ghi Nợ |
| PL-43 | Nhiều kênh cùng dùng hạn mức ngày | Kiểm tra trên trạng thái dùng chung, không vượt hạn mức |
| PL-44 | Giao dịch sau cut-off | Xử lý theo ngày giá trị/lịch rail và thông báo đúng trạng thái |
| PL-45 | Đóng sổ cuối ngày | Đối chiếu số dư đầu, ghi Có, ghi Nợ và điều chỉnh hợp lệ |
| PL-46 | Hệ thống phụ thuộc không sẵn sàng | Chuyển trạng thái/fallback theo chính sách; không mặc định thành công |
| PL-47 | Hàng đợi có giao dịch quá hạn | Có cảnh báo, người xử lý và thời hạn hoàn tất |
| PL-48 | Tải tăng đột biến ngoài dự báo | Theo dõi headroom, SLA và giới hạn được phê duyệt |
| PL-49 | Đối soát phát hiện posting trùng | Liên kết giao dịch gốc, chặn tác động tiếp và xử lý điều chỉnh có kiểm soát |
| PL-50 | Kết thúc mùa cao điểm | Có báo cáo tải theo loại giao dịch, SLA, sai lệch, unknown và bài học vận hành |

Một ca nghiệm thu cần nêu rõ loại giao dịch, kênh, khung thời gian, số lượng, phân bố burst, số dư ban đầu, hold/phong tỏa, hạn mức, kết quả phê duyệt, bút toán, phản hồi đối tác và trạng thái cuối. Với retry, phải chứng minh nhiều lần truyền chỉ tạo một lần biến động tài chính. Với hai chỉ thị độc lập, phải chứng minh hai mã gốc, hai lần kiểm tra và hai biến động nếu cả hai được thực hiện.

## 17. Những lỗi cần tránh khi phân tích mùa cao điểm

- Dùng tổng request/ngày thay cho phân bố giao dịch theo giây và theo loại nghiệp vụ.
- Lấy TPS trung bình làm năng lực đỉnh.
- Chỉ đo thời gian trả phản hồi tiếp nhận, không đo đến trạng thái hoàn tất.
- Gộp giao dịch thành công, thất bại, pending và unknown thành một số.
- Giả định tất cả loại giao dịch có cùng SLA và cùng độ phức tạp.
- Bỏ qua tải ghi sổ, phí, clearing, phê duyệt và đối soát.
- Chấp nhận hai lệnh cùng lúc dựa trên cùng một số dư cũ.
- Giải phóng hold chỉ vì timeout.
- Ghi Nợ lần hai khi khách hàng gửi lại lệnh.
- Gộp hai lệnh hợp lệ chỉ vì cùng số tiền/tài khoản/người nhận.
- Gửi lại toàn bộ batch dù nhiều item đã thành công.
- Coi authorization thẻ là settlement cuối cùng.
- Hoàn tiền ATM khi chưa đối chiếu dispenser và journal.
- Bỏ qua ngày giá trị và cut-off trong kỳ nghỉ.
- Hạ kiểm soát gian lận/phê duyệt chỉ để giảm backlog.
- Đóng sổ bằng cách đổi unknown thành thành công/thất bại khi chưa có bằng chứng.
- Chỉ theo dõi số lượng hàng đợi mà không đo tuổi và tốc độ xả.
- Không đối chiếu số dư khả dụng với hold và bút toán đã ghi.

Phân tích mùa cao điểm phải chỉ ra loại giao dịch nào tăng, tăng ở kênh và khung giờ nào, mỗi giao dịch đi qua những bước nào, và hệ thống cần trả kết quả trong giới hạn nào. Ngân hàng có thể điều chỉnh lịch xử lý, phân bổ nhân sự, ưu tiên hàng đợi và năng lực đối tác, nhưng mọi biện pháp phải giữ đúng số dư, hạn mức, quyền phê duyệt, bút toán và trạng thái thanh toán. Khi chưa rõ kết quả, tra soát theo mã gốc; retry không tạo lần ghi sổ thứ hai, còn hai chỉ thị độc lập vẫn được xử lý riêng.
