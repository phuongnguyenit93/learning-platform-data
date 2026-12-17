# Phê duyệt ngoại lệ và hồ sơ căn cứ của quyết định

Trong hoạt động ngân hàng, một giao dịch có thể đáp ứng phần lớn điều kiện thông thường nhưng vẫn phát sinh ngoại lệ cần người có thẩm quyền xem xét. Ví dụ: lệnh chuyển tiền vượt hạn mức ngày đã đăng ký, đề nghị miễn phí, tỷ giá nằm ngoài biên độ thông thường hoặc yêu cầu xử lý sau giờ cut-off. Quyết định ngoại lệ phải dựa trên hồ sơ cụ thể, đúng phạm vi thẩm quyền và có thể truy nguyên đến giao dịch, số dư, hạn mức cùng kết quả ghi sổ.

Phê duyệt ngoại lệ không có nghĩa mọi điều kiện đều được bỏ qua. Ngân hàng phải phân biệt giới hạn chính sách có thể xin ngoại lệ với điều kiện bắt buộc không được vượt, như phong tỏa hợp pháp, lệnh của cơ quan có thẩm quyền, thiếu quyền định đoạt tài khoản hoặc yêu cầu kiểm soát mà pháp luật không cho phép miễn. Một quyết định hợp lệ chỉ xử lý đúng ngoại lệ đã nêu; nó không thay thế xác thực khách hàng, quyền ra lệnh, kiểm tra số dư, kiểm tra người thụ hưởng hay điều kiện thanh toán.

Bài này dùng tình huống chuyển tiền doanh nghiệp vượt hạn mức ngày 50 triệu đồng để làm rõ hồ sơ, quyền phê duyệt, tác động đến số dư và hạn mức, bút toán, trạng thái, xử lý retry và đối soát.

## 1. Phân biệt giao dịch thông thường, ngoại lệ và điều kiện chặn

Một yêu cầu cần được phân loại trước khi trình duyệt:

| Loại tình huống | Ví dụ | Cách xử lý |
|---|---|---|
| Giao dịch thông thường | Đủ số dư, đúng quyền, trong hạn mức và đúng điều kiện sản phẩm. | Xử lý theo luồng phê duyệt thông thường. |
| Ngoại lệ chính sách có thể xem xét | Vượt hạn mức khách hàng trong biên độ được phép; đề nghị miễn phí trong thẩm quyền; tỷ giá cần phê duyệt bổ sung. | Lập hồ sơ, đánh giá rủi ro và trình đúng cấp có quyền. |
| Điều kiện bắt buộc không thể miễn | Tài khoản bị phong tỏa hợp pháp; người yêu cầu không có quyền; thiếu điều kiện pháp lý bắt buộc; cảnh báo cấm giao dịch chưa được giải quyết. | Dừng hoặc từ chối theo quy định; không dùng phê duyệt ngoại lệ để bỏ qua. |
| Dữ liệu chưa đủ để quyết định | Chưa xác minh được chủ tài khoản, mục đích, người thụ hưởng hoặc trạng thái giao dịch trước đó. | Chờ bổ sung hoặc tra soát; không phê duyệt trên dữ liệu chưa rõ. |

Không gọi mọi trường hợp bị hệ thống từ chối là ngoại lệ có thể override. Trước khi trình duyệt phải biết quy tắc nào bị vi phạm, quy tắc đó thuộc thẩm quyền nào và có được phép miễn/điều chỉnh hay không.

## 2. Phân biệt phê duyệt giao dịch và phê duyệt ngoại lệ

Phê duyệt giao dịch xác nhận người có thẩm quyền cho phép thực hiện một chỉ thị cụ thể. Phê duyệt ngoại lệ cho phép xử lý một sai khác cụ thể so với chính sách thông thường, trong phạm vi được ủy quyền.

Một lệnh có thể cần cả hai:
- Người có quyền duyệt giao dịch xác nhận chỉ thị chuyển tiền.
- Người có quyền duyệt ngoại lệ chấp thuận phần vượt hạn mức 50 triệu.
- Hệ thống tiếp tục kiểm tra số dư, tài khoản nguồn/nhận, trạng thái và các điều kiện không được miễn.
- Chỉ khi tất cả điều kiện đạt, lệnh mới được ghi sổ.

Phê duyệt ngoại lệ không tự tạo chỉ thị của khách hàng. Nếu khách hàng chưa ký hoặc chưa xác thực lệnh, quyết định nội bộ của ngân hàng không đủ để ghi nợ tài khoản.

## 3. Các loại ngoại lệ thường gặp trong nghiệp vụ ngân hàng

| Nhóm ngoại lệ | Ví dụ | Hồ sơ căn cứ cần xem | Giới hạn quyết định |
|---|---|---|---|
| Hạn mức giao dịch | Lệnh vượt hạn mức ngày hoặc hạn mức theo người dùng. | Hạn mức hiện tại, mức đã sử dụng, lý do, dòng tiền và lịch sử giao dịch. | Chỉ được tăng trong biên độ và cấp thẩm quyền cho phép. |
| Phí dịch vụ | Miễn/giảm phí cho khách hàng doanh nghiệp theo chương trình. | Biểu phí, điều kiện ưu đãi, doanh số, thời hạn và người chịu phí. | Không miễn thuế hoặc khoản thu bắt buộc nếu không có căn cứ. |
| Tỷ giá | Tỷ giá đề nghị nằm ngoài biên độ báo giá thông thường. | Báo giá, thời điểm, đồng tiền, số tiền, nguồn giá và mức rủi ro. | Phải đúng thẩm quyền kinh doanh ngoại hối và giới hạn rủi ro. |
| Thời điểm xử lý | Đề nghị xử lý sau cut-off hoặc vào ngày nghỉ. | Thời điểm nhận lệnh, tuyến thanh toán, ngày giá trị và khả năng xử lý. | Không tự ý ghi lùi ngày hoặc cam kết thời gian tuyến không bảo đảm. |
| Người thụ hưởng | Thanh toán lần đầu cho người nhận mới hoặc thay đổi tài khoản nhận. | Hợp đồng, hóa đơn, xác nhận độc lập và hồ sơ người nhận. | Không bỏ qua xác thực người nhận hoặc kiểm soát gian lận bắt buộc. |
| Hạn mức tín dụng | Đề nghị vượt thấu chi hoặc hạn mức đã cấp. | Hợp đồng tín dụng, hạn mức còn lại, tài sản bảo đảm và quyết định tín dụng. | Phải theo thẩm quyền tín dụng; phê duyệt thanh toán không thay thế phê duyệt cấp tín dụng. |
| Giải tỏa khoản giữ | Đề nghị giải phóng khoản giữ trên tài khoản. | Mã khoản giữ, giao dịch gốc, căn cứ giải tỏa và quyền của bên yêu cầu. | Không giải tỏa lệnh phong tỏa hợp pháp hoặc khoản giữ chưa đủ điều kiện. |
| Đảo/hoàn giao dịch | Đề nghị đảo giao dịch đã ghi sổ do nhập sai. | Giao dịch gốc, bút toán, nguyên nhân, số tiền và kết quả tra soát. | Phải tạo giao dịch đảo/hoàn có tham chiếu; không xóa lịch sử. |

Một số tình huống cần quyết định ở cấp tín dụng, tuân thủ, vận hành hoặc kinh doanh ngoại hối. Không dùng một quyền phê duyệt chung để thay thế các thẩm quyền chuyên môn đó.

## 4. Điều kiện không được bỏ qua bằng phê duyệt ngoại lệ

Các điều kiện sau phải được xử lý theo quy định bắt buộc và không được biến thành ngoại lệ thương mại:
- Lệnh phong tỏa hoặc hạn chế giao dịch có hiệu lực.
- Tài khoản không thuộc quyền định đoạt của người yêu cầu.
- Thiếu chữ ký hoặc ủy quyền bắt buộc.
- Không hoàn tất yêu cầu xác minh khách hàng hoặc chủ sở hữu hưởng lợi khi phải thực hiện.
- Cảnh báo tuân thủ hoặc yêu cầu chặn giao dịch chưa được xử lý theo quy trình.
- Tài khoản nguồn không đủ số dư khả dụng và không có hạn mức tín dụng hợp lệ.
- Giao dịch đã được thực hiện nhưng người dùng đang cố gửi lại như lệnh mới mà chưa tra cứu kết quả.
- Chỉ thị có dấu hiệu giả mạo hoặc dữ liệu người thụ hưởng không đáng tin cậy.
- Vượt giới hạn pháp luật hoặc giới hạn tuyệt đối mà ngân hàng không có quyền miễn.

Nếu một điều kiện bắt buộc chưa đạt, hồ sơ phải ghi rõ lý do dừng. Người duyệt ngoại lệ không được ghi “chấp thuận” để làm mất hiệu lực của điều kiện bắt buộc.

## 5. Hồ sơ căn cứ của một quyết định ngoại lệ

Hồ sơ phải cho người duyệt thấy điều gì đang xảy ra, quy tắc nào bị vượt, hậu quả nếu chấp thuận và cách kiểm soát rủi ro. Hồ sơ tối thiểu gồm:

| Nhóm dữ liệu | Nội dung cần có |
|---|---|
| Nhận diện giao dịch | Mã giao dịch, mã yêu cầu ngoại lệ, kênh, thời điểm, chi nhánh/đơn vị xử lý. |
| Khách hàng | CIF, tên pháp lý, loại khách hàng, người đại diện và trạng thái hồ sơ. |
| Tài khoản nguồn | Số tài khoản, chủ tài khoản, đồng tiền, số dư sổ, số dư khả dụng, khoản giữ và hạn chế. |
| Người thụ hưởng | Tên, tài khoản, ngân hàng nhận, quan hệ với khách hàng và lịch sử giao dịch nếu phù hợp. |
| Chỉ thị | Số tiền, đồng tiền, nội dung, mục đích, ngày giá trị và bằng chứng khách hàng xác nhận. |
| Quy tắc thông thường | Hạn mức, biểu phí, cut-off hoặc điều kiện bị vi phạm; phiên bản và ngày hiệu lực. |
| Mức ngoại lệ | Số tiền vượt, phần phí đề nghị miễn, tỷ giá chênh hoặc điều kiện được đề nghị thay đổi. |
| Lý do | Nhu cầu kinh doanh, tính cấp thiết, nguyên nhân phát sinh và lý do không dùng phương án thông thường. |
| Bằng chứng | Hợp đồng, hóa đơn, lệnh thanh toán, xác nhận đối tác, sao kê hoặc tài liệu liên quan. |
| Đánh giá rủi ro | Khả năng gian lận, nguồn tiền, người nhận, ảnh hưởng thanh khoản, lịch sử và dấu hiệu bất thường. |
| Phương án thay thế | Chia lịch thanh toán hợp lệ, chờ ngày làm việc, bổ sung hồ sơ hoặc dùng hạn mức khác đã được cấp. |
| Kiểm soát bổ sung | Xác minh độc lập, gọi lại theo thông tin đã đăng ký, giới hạn hiệu lực hoặc duyệt kép. |
| Đề xuất | Chấp thuận, từ chối hoặc chấp thuận có điều kiện; nêu rõ phạm vi và thời hạn. |
| Kết quả | Người duyệt, thời điểm, điều kiện, mã quyết định và trạng thái thực hiện sau duyệt. |

Không đính kèm hồ sơ chung chung như “khách hàng quan trọng” hoặc “giao dịch gấp” mà không có dữ kiện chứng minh. Tính cấp thiết cần gắn với thời hạn thanh toán, hậu quả nếu trễ và bằng chứng từ hợp đồng hoặc đối tác.

## 6. Đánh giá rủi ro trước khi duyệt

Người duyệt cần xem xét ít nhất các yếu tố:
- Khách hàng có đúng chủ tài khoản và còn quyền ra lệnh không.
- Người lập và người duyệt có đúng ma trận quyền không.
- Số tiền có phù hợp quy mô giao dịch và lịch sử hoạt động không.
- Tài khoản có đủ số dư khả dụng sau khi tính khoản giữ và phí không.
- Hạn mức còn lại là bao nhiêu và phần vượt cụ thể là bao nhiêu.
- Người thụ hưởng mới hay đã từng nhận tiền; thông tin có được xác minh độc lập không.
- Mục đích chuyển có khớp hợp đồng, hóa đơn hoặc nghĩa vụ thanh toán không.
- Có giao dịch tương tự vừa được gửi, đang chờ hoặc chưa rõ kết quả không.
- Việc chấp thuận có làm tăng rủi ro thanh khoản hoặc tập trung không.
- Có phương án ít rủi ro hơn nhưng vẫn đáp ứng thời hạn không.
- Ngoại lệ có tạo tiền lệ hoặc vượt tổng quyền phê duyệt của người duyệt không.

Một quyết định đúng phải có lý do tương xứng với mức rủi ro. Giao dịch càng lớn, người nhận càng mới hoặc dữ liệu càng bất thường thì mức xác minh và cấp phê duyệt cần càng phù hợp.

## 7. Ma trận thẩm quyền và nguyên tắc maker-checker

Ma trận dưới đây chỉ là ví dụ minh họa. Ngân hàng phải dùng ma trận đã được phê duyệt theo sản phẩm, khách hàng, loại ngoại lệ và cấp rủi ro.

| Tình huống | Người lập | Người kiểm soát | Người phê duyệt minh họa |
|---|---|---|---|
| Giao dịch thông thường trong hạn mức | Nhân viên/quản trị viên được ủy quyền hoặc khách hàng | Kiểm tra tự động hoặc kiểm soát viên theo chính sách | Người có quyền duyệt giao dịch thông thường |
| Ngoại lệ hạn mức nhỏ trong biên độ cho phép | Đơn vị kinh doanh/khách hàng theo quy trình | Vận hành thanh toán kiểm tra số dư và hạn mức | Quản lý có thẩm quyền với giới hạn ngoại lệ |
| Ngoại lệ hạn mức lớn hơn | Đơn vị kinh doanh | Vận hành và quản trị rủi ro | Cấp phê duyệt cao hơn hoặc hội đồng theo quy định |
| Miễn/giảm phí | Đơn vị kinh doanh | Kiểm tra biểu phí và điều kiện ưu đãi | Người có quyền về giá/phí |
| Tỷ giá ngoài biên độ | Giao dịch viên ngoại hối | Kiểm soát rủi ro thị trường | Cấp có thẩm quyền kinh doanh ngoại hối |
| Giải tỏa khoản giữ | Đơn vị yêu cầu | Đối chiếu giao dịch gốc và căn cứ giải tỏa | Người có quyền giải tỏa theo loại khoản giữ |
| Đảo giao dịch đã ghi sổ | Đơn vị vận hành | Kế toán/kiểm soát giao dịch | Người có quyền duyệt điều chỉnh |

Nguyên tắc cần giữ:
- Người lập không tự duyệt ngoại lệ do mình đề xuất khi quy định yêu cầu tách biệt.
- Người duyệt phải có quyền theo loại ngoại lệ và số tiền, không chỉ theo chức danh.
- Người kiểm soát kiểm tra dữ liệu và bằng chứng, không chỉ xác nhận đã xem hồ sơ.
- Quyền ủy quyền phải còn hiệu lực tại thời điểm duyệt.
- Không dùng tài khoản dùng chung để duyệt.
- Thay đổi ma trận quyền phải có ngày hiệu lực và lịch sử.
- Một người không được chia nhỏ quyết định để né cấp duyệt cao hơn.

## 8. Ví dụ xuyên suốt: chuyển tiền doanh nghiệp vượt hạn mức ngày 50 triệu

Công ty An Phát yêu cầu chuyển 850.000.000 đồng từ tài khoản thanh toán doanh nghiệp đến tài khoản nhà cung cấp. Hồ sơ dịch vụ quy định hạn mức chuyển tiền trong ngày là 1.000.000.000 đồng. Trong ngày, khách hàng đã thực hiện thành công 200.000.000 đồng, nên hạn mức còn lại thông thường là 800.000.000 đồng.

Chính sách sản phẩm cho phép cấp có thẩm quyền xem xét ngoại lệ tối đa 50.000.000 đồng trong trường hợp có căn cứ. Hạn mức tối đa mỗi giao dịch là 1.000.000.000 đồng, vì vậy lệnh 850 triệu không vượt giới hạn mỗi giao dịch. Ngoại lệ chỉ áp dụng cho phần vượt 50 triệu so với hạn mức ngày còn lại.

Thông tin số dư:
- Số dư sổ tài khoản nguồn: 1.200.000.000 đồng.
- Khoản giữ cho giao dịch khác đang chờ: 100.000.000 đồng.
- Số dư khả dụng: 1.100.000.000 đồng.
- Số tiền chuyển: 850.000.000 đồng.
- Phí: 5.000 đồng.
- Thuế trên phí theo giả định: 500 đồng.
- Tổng tiền cần ghi nợ: 850.005.500 đồng.

Giả định hạn mức ngày tính trên tiền gốc chuyển, không tính phí; biểu phí và thuế được tính riêng. Nếu chính sách thực tế tính phí vào hạn mức, phải tính lại theo quy tắc được phê duyệt.

## 9. Xác định chính xác phần ngoại lệ

| Chỉ tiêu | Giá trị |
|---|---:|
| Hạn mức ngày thông thường | 1.000.000.000 |
| Đã sử dụng trong ngày | 200.000.000 |
| Hạn mức còn lại | 800.000.000 |
| Số tiền lệnh mới | 850.000.000 |
| Phần vượt cần xin duyệt | 50.000.000 |
| Hạn mức mỗi giao dịch | 1.000.000.000 |
| Tổng sử dụng ngày nếu duyệt | 1.050.000.000 |

Hồ sơ ngoại lệ phải nêu đúng 50 triệu đồng cần chấp thuận. Không trình “duyệt lệnh 850 triệu” mà không giải thích vì sao hạn mức còn 800 triệu và phần vượt là bao nhiêu.

Nếu người duyệt chỉ chấp thuận ngoại lệ 30 triệu, lệnh 850 triệu vẫn chưa đủ điều kiện. Khách hàng có thể sửa chỉ thị thành tối đa 830 triệu nếu chấp thuận số tiền mới và quy trình cho phép; khi số tiền thay đổi, cần cập nhật hồ sơ và xác nhận lại. Không tự giảm số tiền chuyển mà không có chỉ thị của khách hàng.

## 10. Kiểm tra số dư và khoản giữ trước khi phê duyệt

Số dư sổ là 1,2 tỷ đồng; khoản giữ hiện có 100 triệu nên số dư khả dụng là 1,1 tỷ. Tổng tiền cần ghi nợ 850.005.500 đồng thấp hơn số dư khả dụng 1,1 tỷ.

Nếu ngân hàng tạo khoản giữ cho lệnh đang chờ duyệt:
- Khoản giữ cũ: 100.000.000 đồng.
- Khoản giữ mới: 850.005.500 đồng.
- Tổng khoản giữ: 950.005.500 đồng.
- Số dư sổ vẫn là 1.200.000.000 đồng.
- Số dư khả dụng còn 249.994.500 đồng.

Khoản giữ chỉ chiếm dụng khả năng sử dụng tiền; nó chưa phải bút toán ghi nợ cuối cùng. Nếu yêu cầu bị từ chối hoặc hết hiệu lực, khoản giữ mới phải được giải phóng theo quy tắc. Không để khoản giữ tồn tại vô thời hạn sau khi quyết định đã bị từ chối.

Nếu có một khoản giữ khác phát sinh trước thời điểm ghi sổ, phải tính lại số dư khả dụng. Phê duyệt ngoại lệ hạn mức không được hiểu là phê duyệt vượt số dư.

## 11. Hồ sơ căn cứ trong ví dụ

Hồ sơ gửi người duyệt cần có:
- Mã giao dịch TRF-AP-001 và mã yêu cầu ngoại lệ EXC-001.
- Chủ tài khoản nguồn và người lập lệnh.
- Tài khoản nhà cung cấp, tên người nhận và kết quả xác minh.
- Hợp đồng mua hàng hoặc hóa đơn 850 triệu đồng.
- Thời hạn thanh toán và hậu quả nếu chậm.
- Hạn mức ngày 1 tỷ, đã dùng 200 triệu, còn 800 triệu.
- Phần vượt đề nghị 50 triệu.
- Số dư sổ 1,2 tỷ, khoản giữ 100 triệu, khả dụng 1,1 tỷ.
- Phí 5.000 đồng và thuế giả định 500 đồng.
- Lịch sử giao dịch và các lệnh đang chờ trong ngày.
- Kết quả kiểm tra tài khoản, quyền ký, người thụ hưởng và cảnh báo.
- Đánh giá rủi ro và phương án thay thế.
- Đề xuất chấp thuận ngoại lệ một lần, tối đa 50 triệu, chỉ cho TRF-AP-001.
- Thời hạn hiệu lực của quyết định và điều kiện trước ghi sổ.

Người duyệt phải thấy cùng một phiên bản chỉ thị mà khách hàng đã xác nhận. Không dùng ảnh chụp màn hình rời rạc hoặc email không xác thực làm bằng chứng duy nhất cho tài khoản nhận và số tiền.

## 12. Quyết định chấp thuận, từ chối và chấp thuận có điều kiện

Quyết định cần nêu rõ:
- Chấp thuận hay từ chối.
- Ngoại lệ nào được chấp thuận.
- Số tiền/biên độ tối đa.
- Giao dịch, khách hàng và tài khoản áp dụng.
- Thời điểm bắt đầu và hết hiệu lực.
- Điều kiện phải hoàn tất trước ghi sổ.
- Người phê duyệt và căn cứ thẩm quyền.
- Lý do và rủi ro đã xem xét.
- Hành động nếu điều kiện không được đáp ứng.

Ví dụ chấp thuận:
- Cho phép vượt hạn mức ngày 50 triệu đồng.
- Chỉ áp dụng một lần cho TRF-AP-001.
- Không thay đổi hạn mức chuẩn của khách hàng cho các ngày sau.
- Hiệu lực đến hết ngày làm việc hiện tại hoặc đến thời điểm quy định.
- Chỉ thực hiện khi xác minh người thụ hưởng và chữ ký doanh nghiệp hoàn tất.
- Không miễn phí, không thay đổi số tiền và không bỏ qua kiểm tra số dư.

Nếu từ chối, không ghi nợ tài khoản. Nếu đã tạo khoản giữ, giải phóng khoản giữ. Nếu chấp thuận có điều kiện, lệnh tiếp tục ở trạng thái chờ đến khi điều kiện hoàn tất; không ghi sổ trước.

## 13. Tác động đến hạn mức sau khi chấp thuận

Sau khi ngoại lệ 50 triệu được duyệt và giao dịch ghi sổ thành công:
- Đã sử dụng trước đó: 200 triệu.
- Lệnh mới: 850 triệu.
- Tổng sử dụng trong ngày: 1.050 triệu.
- Hạn mức thông thường: 1.000 triệu.
- Phần vượt được chấp thuận: 50 triệu.
- Số tiền vượt chưa được phép sử dụng thêm: 0 đồng cho chính ngày đó theo giả định ngoại lệ chỉ một lần.

Hệ thống phải lưu riêng hạn mức chuẩn 1 tỷ và phần ngoại lệ 50 triệu. Không sửa hạn mức chuẩn thành 1,05 tỷ vĩnh viễn. Ngày hôm sau, hạn mức chuẩn quay lại theo chính sách; quyết định ngoại lệ cũ không được tái sử dụng.

Nếu lệnh bị từ chối hoặc hủy trước ghi sổ, phần hạn mức giữ chỗ phải được giải phóng. Nếu đã ghi sổ rồi đảo giao dịch, việc khôi phục hạn mức phải theo chính sách và ngày giá trị; không tự xóa lịch sử sử dụng hạn mức.

## 14. Bút toán khi giao dịch được duyệt và ghi sổ

Giả định chuyển tiền nội bộ trong cùng ngân hàng, phí và thuế được thu cùng lúc. Sau khi đủ phê duyệt và ghi sổ:
- Tài khoản nguồn bị ghi nợ 850.005.500 đồng.
- Tài khoản nhà cung cấp được ghi có 850.000.000 đồng.
- Phí được ghi nhận 5.000 đồng.
- Thuế trên phí được ghi nhận 500 đồng.

Bút toán minh họa:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản doanh nghiệp An Phát | Tiền gửi khách hàng: 850.005.500 | |
| Ghi có tài khoản nhà cung cấp | | Tiền gửi khách hàng: 850.000.000 |
| Ghi nhận phí chuyển tiền | | Thu nhập phí: 5.000 |
| Ghi nhận thuế trên phí | | Thuế phải nộp: 500 |
| **Tổng** | **850.005.500** | **850.005.500** |

Số dư tài khoản nguồn:
- Trước giao dịch: 1.200.000.000 đồng.
- Ghi nợ: 850.005.500 đồng.
- Sau giao dịch: 349.994.500 đồng.
- Khoản giữ cũ 100 triệu vẫn tồn tại.
- Số dư khả dụng sau giao dịch: 249.994.500 đồng.

Bút toán trên chỉ là ví dụ bản chất. Nếu chuyển liên ngân hàng hoặc phí thu riêng, tài khoản đối ứng và thời điểm ghi nhận có thể khác. Phí và thuế phải được tách riêng theo sơ đồ kế toán và quy định áp dụng.

## 15. Khi ngoại lệ bị từ chối hoặc hết hiệu lực

Nếu EXC-001 bị từ chối:
- Lệnh chuyển không được ghi sổ.
- Tài khoản nguồn không bị ghi nợ 850.005.500 đồng.
- Khoản giữ mới 850.005.500 đồng được giải phóng nếu đã tạo.
- Hạn mức ngày chỉ còn phần sử dụng thực tế 200 triệu; phần giữ chỗ được giải phóng theo quy tắc.
- Khách hàng được thông báo lý do phù hợp và phương án hợp lệ nếu có.

Nếu quyết định được duyệt nhưng hết hiệu lực trước khi ghi sổ, lệnh phải quay lại trạng thái cần phê duyệt hoặc bị từ chối theo chính sách. Không tự kéo dài thời hạn quyết định. Nếu khách hàng vẫn muốn giao dịch, cần kiểm tra lại số dư, hạn mức, người nhận, mục đích và hồ sơ tại thời điểm mới.

## 16. Thay đổi nội dung sau khi được phê duyệt

Quyết định ngoại lệ gắn với đúng chỉ thị đã thẩm định. Những thay đổi sau được xem là thay đổi trọng yếu:
- Số tiền.
- Tài khoản nguồn.
- Người thụ hưởng hoặc tài khoản nhận.
- Đồng tiền.
- Mục đích thanh toán.
- Ngày giá trị hoặc thời điểm xử lý.
- Phí hoặc điều kiện được miễn.
- Phạm vi vượt hạn mức.

Nếu một trường trọng yếu thay đổi, phải đánh giá lại và có quyết định mới hoặc phê duyệt sửa đổi theo quy trình. Không lấy quyết định duyệt cho nhà cung cấp A để chuyển tiền sang nhà cung cấp B.

Nếu chỉ thay đổi trường không trọng yếu, vẫn phải lưu lịch sử và xác định chính sách có yêu cầu phê duyệt lại hay không. Không tự đánh giá một thay đổi là nhỏ nếu nó ảnh hưởng quyền, số tiền, rủi ro hoặc nghĩa vụ khách hàng.

## 17. Phân biệt retry yêu cầu phê duyệt với hai yêu cầu độc lập

Một yêu cầu phê duyệt có thể được gửi lại do timeout, mất kết nối hoặc người dùng không thấy phản hồi. Retry cùng mã không tạo quyết định thứ hai và không làm giao dịch được ghi sổ hai lần.

| Tiêu chí | Retry cùng yêu cầu | Hai yêu cầu độc lập |
|---|---|---|
| Mã yêu cầu | Cùng mã EXC-001 hoặc mã giao dịch gốc. | Hai mã riêng, ví dụ EXC-001 và EXC-002. |
| Nội dung | Cùng chỉ thị, số tiền, tài khoản và ngoại lệ. | Có chỉ thị và lý do riêng. |
| Quyết định | Tra cứu trạng thái quyết định gốc. | Mỗi yêu cầu được thẩm định/phê duyệt riêng. |
| Hạn mức | Chỉ giữ/chấp thuận một lần. | Tính cộng dồn theo từng giao dịch độc lập. |
| Ghi sổ | Một giao dịch gốc chỉ ghi sổ một lần. | Mỗi lệnh được ghi sổ một lần nếu đủ điều kiện. |
| Dấu vết | Các lần gửi lại tham chiếu mã gốc. | Hai bộ hồ sơ và quyết định riêng. |

Ví dụ TRF-AP-001 đã được duyệt ngoại lệ và ghi sổ thành công, nhưng phản hồi về ứng dụng bị mất. Khi khách hàng hoặc nhân viên gửi lại cùng mã:
- Tra cứu quyết định EXC-001 và trạng thái TRF-AP-001.
- Nếu đã ghi sổ, trả lại kết quả gốc.
- Không ghi nợ tài khoản lần thứ hai.
- Không sử dụng thêm 50 triệu hạn mức ngoại lệ.
- Không thu phí lần thứ hai.

Nếu khách hàng tạo TRF-AP-002 với một chỉ thị độc lập, dù cùng người nhận và số tiền, đây là lệnh mới. Lệnh mới phải kiểm tra lại số dư và hạn mức; không được tự dùng quyết định ngoại lệ EXC-001 nếu quyết định chỉ áp dụng cho TRF-AP-001.

Nếu cùng mã giao dịch được gửi lại nhưng đổi số tiền hoặc người nhận, phải báo xung đột nội dung. Không ghi đè dữ liệu gốc.

## 18. Giao dịch chưa rõ kết quả sau khi đã được duyệt

Phê duyệt có thể đã thành công trong khi kết quả ghi sổ chưa rõ; hoặc giao dịch đã ghi sổ nhưng kênh không nhận được phản hồi. Cần tách trạng thái quyết định và trạng thái giao dịch.

Quy trình xử lý:
1. Tra cứu mã giao dịch và mã yêu cầu ngoại lệ.
2. Kiểm tra quyết định còn hiệu lực và đúng phiên bản chỉ thị.
3. Kiểm tra khoản giữ trên tài khoản nguồn.
4. Tra cứu bút toán ghi nợ và ghi có.
5. Tra cứu hạn mức đã sử dụng và phần ngoại lệ đã tiêu thụ.
6. Nếu đã ghi sổ, trả kết quả của giao dịch gốc; không tạo lệnh mới.
7. Nếu chưa ghi sổ nhưng còn khoản giữ, tiếp tục xử lý theo trạng thái và thời hạn phê duyệt.
8. Nếu quyết định hết hạn, không tự dùng lại; trình duyệt lại nếu khách hàng vẫn yêu cầu.
9. Nếu chỉ một phía đã ghi nhận, giữ trạng thái tra soát và xử lý theo mã gốc.
10. Ghi lại người xử lý, thời điểm và kết quả cuối.

Không tạo một yêu cầu ngoại lệ mới chỉ vì kênh không nhận được phản hồi. Không giải phóng khoản giữ trước khi xác định giao dịch chưa ghi sổ hoặc đã bị từ chối/hủy.

## 19. Đảo giao dịch sau khi đã ghi sổ

Nếu giao dịch đã ghi sổ nhưng phát hiện sai sót, việc đảo phải là một quyết định riêng theo thẩm quyền:
- Xác định mã giao dịch gốc và bút toán.
- Xác định lý do đảo và bên chịu trách nhiệm.
- Kiểm tra tiền đã ghi có người thụ hưởng chưa.
- Kiểm tra có thể thu hồi tiền hay phải chờ người nhận hoàn trả.
- Tính số tiền đảo, phí và thuế liên quan.
- Phê duyệt theo ma trận quyền điều chỉnh.
- Tạo bút toán đảo/hoàn liên kết giao dịch gốc.
- Cập nhật hạn mức theo quy tắc và ngày giá trị.
- Thông báo khách hàng và đối soát.

Không xóa giao dịch đã ghi sổ hoặc sửa trực tiếp bút toán cũ. Nếu chỉ đảo được một phần, phải ghi rõ phần tiền đã thu hồi và phần còn chưa thu hồi.

## 20. Trạng thái quyết định và trạng thái giao dịch

Hai đối tượng cần có trạng thái riêng:

| Đối tượng | Trạng thái | Ý nghĩa |
|---|---|---|
| Yêu cầu ngoại lệ | Mới tạo | Chưa gửi duyệt. |
| Yêu cầu ngoại lệ | Chờ bổ sung | Thiếu hồ sơ hoặc bằng chứng. |
| Yêu cầu ngoại lệ | Chờ kiểm soát | Đang được kiểm tra nội dung. |
| Yêu cầu ngoại lệ | Chờ phê duyệt | Đã đủ hồ sơ, chờ người có quyền quyết định. |
| Yêu cầu ngoại lệ | Được duyệt | Ngoại lệ được chấp thuận trong phạm vi nêu rõ. |
| Yêu cầu ngoại lệ | Được duyệt có điều kiện | Chưa được thực hiện cho đến khi điều kiện hoàn tất. |
| Yêu cầu ngoại lệ | Bị từ chối | Không được phép áp dụng ngoại lệ. |
| Yêu cầu ngoại lệ | Hết hiệu lực | Quá thời hạn hoặc điều kiện không còn đúng. |
| Yêu cầu ngoại lệ | Bị hủy | Yêu cầu không còn được khách hàng/đơn vị duy trì. |
| Giao dịch | Chờ xác thực | Chưa có chỉ thị hợp lệ hoàn chỉnh. |
| Giao dịch | Chờ phê duyệt | Chưa đủ cấp duyệt giao dịch. |
| Giao dịch | Chờ ghi sổ | Đã đủ điều kiện nhưng chưa hạch toán. |
| Giao dịch | Đã ghi sổ | Bút toán và số dư đã cập nhật. |
| Giao dịch | Bị từ chối | Không thực hiện. |
| Giao dịch | Chưa rõ kết quả | Thiếu xác nhận cuối, cần tra soát. |
| Giao dịch | Đã đảo/hoàn | Có giao dịch điều chỉnh liên kết mã gốc. |

Yêu cầu ngoại lệ được duyệt không đồng nghĩa giao dịch đã thành công. Giao dịch bị từ chối cũng không nhất thiết làm yêu cầu ngoại lệ bị từ chối nếu quyết định đã có nhưng điều kiện khác không đạt; hai trạng thái phải giải thích được độc lập.

## 21. Lưu vết quyết định và chống thay đổi sau duyệt

Mỗi quyết định cần lưu:
- Mã yêu cầu ngoại lệ và mã giao dịch.
- Nội dung chỉ thị tại thời điểm trình duyệt.
- Số tiền, tài khoản nguồn, người thụ hưởng, đồng tiền và mục đích.
- Hạn mức trước/sau, phần vượt và số dư khả dụng.
- Quy tắc bị vi phạm và phiên bản chính sách.
- Hồ sơ bằng chứng, phiên bản tài liệu và thời điểm tiếp nhận.
- Người lập, người kiểm soát, người duyệt và vai trò.
- Quyết định, lý do, điều kiện và thời hạn.
- Dữ liệu nào được thay đổi sau khi duyệt.
- Kết quả ghi sổ, bút toán, phí, hạn mức và trạng thái cuối.

Nếu thay đổi dữ liệu trọng yếu, quyết định cũ phải được đánh dấu không còn áp dụng cho phiên bản mới. Không sửa đè nội dung đã duyệt để làm cho dữ liệu khớp với giao dịch thực tế.

## 22. Quyền phê duyệt, xung đột lợi ích và kiểm soát kép

Ngân hàng cần kiểm soát:
- Người đề xuất ngoại lệ có quyền đại diện đơn vị và có lý do rõ ràng.
- Người kiểm soát không chỉ là người cùng nhập dữ liệu.
- Người duyệt có thẩm quyền đúng loại ngoại lệ và số tiền.
- Người lập không tự duyệt trong trường hợp phải tách nhiệm vụ.
- Người duyệt không có xung đột lợi ích với khách hàng hoặc người thụ hưởng.
- Giao dịch liên quan người nội bộ hoặc bên liên quan phải theo quy trình tăng cường.
- Quyền khẩn cấp phải có thời hạn, phạm vi và hậu kiểm.
- Quyết định ngoài giờ phải có cơ chế xác minh người duyệt và lưu bằng chứng.
- Mọi lần sử dụng quyền ngoại lệ phải được báo cáo và rà soát.

Không dùng một cuộc gọi miệng làm bằng chứng duy nhất cho quyết định. Nếu có phê duyệt khẩn cấp bằng kênh dự phòng, phải ghi lại nội dung, người duyệt, thời gian và xác nhận lại theo quy trình.

## 23. Tải cao, độ trễ và tính đúng của hạn mức

Trong ngày cao điểm, nhiều lệnh có thể cùng yêu cầu vượt hạn mức hoặc cùng sử dụng một khoản số dư. Ngân hàng cần đảm bảo:
- Một khoản ngoại lệ chỉ được tiêu thụ cho giao dịch đã nêu.
- Hạn mức ngày được cộng dồn giữa các kênh và đơn vị.
- Khoản đang chờ duyệt hoặc chờ ghi sổ chiếm dụng hạn mức theo đúng chính sách.
- Hai lệnh độc lập phải kiểm tra hạn mức sau khi lệnh trước đã giữ/ghi sổ.
- Retry cùng mã không tạo thêm lần chiếm hạn mức.
- Người duyệt không thể phê duyệt hai yêu cầu cùng dựa trên một phần hạn mức còn lại.
- Số dư khả dụng được kiểm tra lại tại thời điểm ghi sổ.
- Quyết định hết hạn không được sử dụng lại.
- Trạng thái duyệt và trạng thái ghi sổ đồng bộ theo mã giao dịch.

Các chỉ tiêu cần theo dõi:
- Thời gian tạo và trình hồ sơ ngoại lệ.
- Thời gian người duyệt phản hồi.
- Thời gian kiểm tra hạn mức và số dư.
- Thời gian từ khi duyệt đến khi ghi sổ.
- Tỷ lệ xử lý theo p95/p99.
- Số yêu cầu hết hạn, bị từ chối hoặc cần bổ sung.
- Số giao dịch dùng ngoại lệ sai phạm vi.
- Số lần ghi nợ trùng, tiêu thụ hạn mức trùng hoặc trạng thái lệch.

Ngưỡng cụ thể phụ thuộc SLA. Ví dụ minh họa: 95% quyết định ngoại lệ tự động đủ hồ sơ được tra cứu trong 2 giây; 99% giao dịch đã ghi sổ phản ánh trạng thái cuối trên các kênh trong 5 giây; yêu cầu cần người duyệt thủ công có thời hạn xử lý riêng. Không đánh đổi tính đúng hạn mức hoặc số dư để đạt thời gian phản hồi.

## 24. Đối soát và báo cáo quản trị ngoại lệ

Đối soát phải nối được hồ sơ, quyết định, giao dịch, số dư, hạn mức và bút toán.

Các nội dung cần kiểm tra:
- Mã yêu cầu ngoại lệ và mã giao dịch gốc.
- Quy tắc bị vượt và phiên bản chính sách.
- Mức ngoại lệ được đề xuất, được duyệt và thực tế sử dụng.
- Người lập, người kiểm soát, người duyệt và thời điểm.
- Điều kiện trước ghi sổ đã hoàn tất chưa.
- Số dư sổ, số dư khả dụng, khoản giữ và số tiền ghi nợ.
- Hạn mức chuẩn, mức đã sử dụng, phần vượt và phần còn lại.
- Phí, thuế và khoản miễn/giảm.
- Bút toán Nợ/Có và ngày giá trị.
- Trạng thái giao dịch, retry, hủy, đảo/hoàn và tra soát.
- Quyết định đã hết hạn nhưng còn được sử dụng hay không.
- Giao dịch thay đổi nội dung sau duyệt.

Báo cáo quản trị nên có số lượng và giá trị ngoại lệ theo loại, khách hàng, đơn vị, người duyệt, kênh, thời gian; tỷ lệ được duyệt/từ chối; số ngoại lệ lặp lại; mức sử dụng hạn mức vượt; số quyết định hết hạn; số giao dịch đảo/hoàn; và số chênh lệch chưa xử lý.

Không chỉ đếm số quyết định được duyệt. Một quyết định có thể được duyệt nhưng giao dịch chưa ghi sổ; một giao dịch có thể đã ghi sổ nhưng trạng thái ngoại lệ chưa cập nhật. Báo cáo phải phân biệt quyết định với kết quả thực hiện.

## 25. Hồ sơ và dấu vết kiểm toán

| Nhóm dữ liệu | Thông tin cần lưu |
|---|---|
| Khách hàng | CIF, pháp nhân, chủ tài khoản, người đại diện và trạng thái hồ sơ. |
| Giao dịch | Mã, kênh, tài khoản nguồn/nhận, số tiền, đồng tiền, mục đích và thời điểm. |
| Quy tắc | Hạn mức, phí, cut-off, điều kiện sản phẩm và phiên bản chính sách. |
| Ngoại lệ | Loại, mức vượt, phạm vi, lý do và thời hạn đề nghị. |
| Bằng chứng | Hợp đồng, hóa đơn, sao kê, xác nhận người nhận và kết quả xác minh. |
| Rủi ro | Nguồn tiền, lịch sử, dấu hiệu bất thường, phương án thay thế và kiểm soát bổ sung. |
| Phê duyệt | Người lập, kiểm soát, người duyệt, vai trò, thời điểm và quyết định. |
| Điều kiện | Điều kiện trước ghi sổ, trạng thái hoàn tất và người xác nhận. |
| Số dư/hạn mức | Số dư trước/sau, khoản giữ, hạn mức chuẩn, phần vượt và mức đã dùng. |
| Kế toán | Bút toán Nợ/Có, phí, thuế, ngày hạch toán và ngày giá trị. |
| Điều chỉnh | Retry, hủy, đảo, hoàn, thay đổi payload và quyết định liên quan. |
| Đối soát | Chênh lệch, trạng thái cuối, người xử lý và bằng chứng đóng. |

Hồ sơ phải cho phép dựng lại ai đề xuất, quy tắc nào bị vượt, bằng chứng nào được xem xét, ai phê duyệt, quyết định áp dụng cho giao dịch nào và tiền thực tế đã đi đâu.

## 26. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Giao dịch trong hạn mức | Lệnh 500 triệu, hạn mức còn 800 triệu, đủ số dư và quyền. | Đi theo luồng thông thường; không tạo ngoại lệ không cần thiết. |
| Vượt hạn mức có thể xin duyệt | Hạn mức còn 800 triệu, lệnh 850 triệu, chính sách cho phép ngoại lệ 50 triệu. | Hồ sơ ghi rõ phần vượt 50 triệu; trình đúng thẩm quyền. |
| Vượt giới hạn tuyệt đối | Lệnh vượt giới hạn pháp luật hoặc giới hạn không được miễn. | Từ chối; không có quyết định ngoại lệ nào được dùng để bỏ qua. |
| Phong tỏa hợp pháp | Tài khoản nguồn có lệnh phong tỏa áp dụng cho giao dịch. | Dừng giao dịch; không cho phép override bằng phê duyệt thương mại. |
| Thiếu quyền ra lệnh | Người lập không có quyền trên tài khoản doanh nghiệp. | Từ chối hoặc yêu cầu ủy quyền hợp lệ; không trình ngoại lệ hạn mức thay thế. |
| Hồ sơ ngoại lệ thiếu bằng chứng | Chỉ có lý do “gấp” mà không có chứng từ. | Trạng thái chờ bổ sung; chưa trình quyết định cuối. |
| Đủ bằng chứng mục đích | Có hợp đồng/hóa đơn và hạn thanh toán xác minh được. | Hồ sơ ghi rõ mục đích, người nhận, số tiền và hậu quả nếu trễ. |
| Số dư đủ kể cả phí | Khả dụng 1,1 tỷ, tổng ghi nợ 850.005.500. | Đạt kiểm tra số dư; khoản giữ và ghi sổ cập nhật đúng. |
| Số dư thiếu | Khả dụng 850 triệu nhưng tổng ghi nợ 850.005.500. | Từ chối hoặc chờ nguồn hợp lệ; không dùng ngoại lệ hạn mức để vượt số dư. |
| Maker tự duyệt | Người lập đồng thời tự phê duyệt khi chính sách yêu cầu tách biệt. | Chặn quyết định; yêu cầu người duyệt độc lập. |
| Sai thẩm quyền | Người duyệt có quyền duyệt giao dịch thường nhưng không có quyền miễn phí/duyệt vượt hạn mức. | Từ chối quyền duyệt ngoại lệ; chuyển đúng cấp. |
| Duyệt có điều kiện | Chấp thuận nhưng còn chờ xác minh người nhận. | Giao dịch chưa được ghi sổ cho đến khi điều kiện hoàn tất. |
| Quyết định hết hiệu lực | Ngoại lệ đã duyệt nhưng hết hạn trước khi ghi sổ. | Không sử dụng lại; trình duyệt mới nếu khách hàng còn yêu cầu. |
| Thay đổi số tiền sau duyệt | TRF-AP-001 đổi từ 850 lên 900 triệu. | Đánh dấu quyết định cũ không áp dụng cho payload mới; thẩm định lại. |
| Thay đổi người nhận | Lệnh đã duyệt đổi sang tài khoản nhà cung cấp khác. | Yêu cầu xác minh và phê duyệt lại; không sửa đè. |
| Ghi sổ thành công | EXC-001 duyệt vượt 50 triệu; lệnh 850 triệu đủ điều kiện. | Ghi nợ 850.005.500; ghi có 850 triệu; phí 5.000, thuế 500; bút toán cân bằng. |
| Cập nhật hạn mức | Trước đó dùng 200 triệu, lệnh mới 850 triệu. | Ghi nhận tổng sử dụng 1,05 tỷ; phần vượt 50 triệu gắn đúng quyết định; không sửa hạn mức chuẩn lâu dài. |
| Từ chối ngoại lệ | EXC-001 bị từ chối khi đang giữ tiền. | Không ghi sổ; giải phóng khoản giữ; không tiêu thụ hạn mức thực tế. |
| Retry cùng yêu cầu | EXC-001/TRF-AP-001 đã duyệt và ghi sổ, phản hồi mất; gửi lại cùng mã. | Tra cứu kết quả gốc; không ghi nợ, thu phí hoặc dùng ngoại lệ lần hai. |
| Hai lệnh độc lập | TRF-AP-001 và TRF-AP-002 có chỉ thị riêng. | Mỗi lệnh có hồ sơ và quyết định riêng; hạn mức được cộng dồn. |
| Cùng mã đổi nội dung | Cùng mã gửi lại nhưng đổi số tiền hoặc người nhận. | Báo xung đột; không ghi đè hồ sơ đã duyệt. |
| Hai lệnh đồng thời | Hai lệnh cùng sử dụng phần hạn mức còn lại. | Lệnh sau kiểm tra lại hạn mức và số dư sau phần đã giữ/ghi sổ của lệnh trước. |
| Giao dịch chưa rõ kết quả | Đã duyệt và có thể đã ghi nợ nhưng kênh timeout. | Tra cứu mã gốc, bút toán và khoản giữ; không tạo giao dịch mới. |
| Đảo sau ghi sổ | Giao dịch đã ghi sổ và có căn cứ đảo. | Tạo quyết định và bút toán đảo liên kết; không xóa lịch sử. |
| Miễn phí | Đề nghị miễn phí 5.000 đồng. | Có quyền duyệt phí, căn cứ chương trình và ngày hiệu lực; không miễn thuế nếu không có căn cứ. |
| Tỷ giá ngoài biên độ | Giao dịch ngoại tệ vượt biên độ thông thường. | Chuyển đúng thẩm quyền ngoại hối; lưu tỷ giá và thời điểm chấp thuận. |
| Tải cao | Nhiều yêu cầu ngoại lệ và giao dịch đồng thời. | Không tiêu thụ hạn mức trùng, không ghi nợ trùng; p95/p99 trong SLA đã thống nhất. |
| Đối soát cuối ngày | Có yêu cầu duyệt, từ chối, ghi sổ, retry và đảo. | Khớp hồ sơ, quyết định, hạn mức, số dư, bút toán và trạng thái; mọi chênh lệch có người xử lý. |

Nghiệm thu chỉ đạt khi ngân hàng phân biệt được ngoại lệ có thể xem xét với điều kiện bắt buộc không thể miễn; hồ sơ có bằng chứng và đúng thẩm quyền; quyết định gắn với đúng chỉ thị và thời hạn; số dư và hạn mức được kiểm tra lại trước ghi sổ; bút toán phản ánh chính xác tiền chuyển, phí và thuế; retry không tạo lần ghi nợ thứ hai; hai lệnh độc lập được xử lý riêng; và mọi quyết định, giao dịch chưa rõ kết quả cùng bút toán đảo đều truy nguyên và đối soát được.
