# Thực hành theo dõi khoản tiền từ cảnh báo đến xử lý tra soát

Theo dõi khoản tiền trong một vụ việc nghi gian lận là quá trình nối cảnh báo với giao dịch gốc, lần theo các dòng tiền tiếp theo, xác định số tiền còn có thể ngăn chặn, yêu cầu thu hồi phần đã chuyển ra ngoài và đối chiếu kết quả cuối cùng. Mỗi khoản phải được nhận diện bằng mã giao dịch và bút toán; mỗi tài khoản phải có số dư trước/sau và trạng thái phong tỏa/giữ tiền riêng. Cảnh báo chỉ là dấu hiệu cần kiểm tra, không tự chứng minh khách hàng hoặc người nhận đã thực hiện hành vi gian lận.

Mục tiêu nghiệp vụ là trả lời được: tiền bắt đầu từ tài khoản nào; lệnh nào đã ghi nợ; tiền đã đi qua những tài khoản/kênh nào; hiện còn ở đâu; khoản nào đang được giữ; khoản nào đã ra khỏi ngân hàng; yêu cầu thu hồi đã được bên liên quan tiếp nhận chưa; cuối cùng thu hồi được bao nhiêu và số dư nào còn phải tra soát. Việc giữ tiền, hạn chế tài khoản, liên hệ ngân hàng nhận hoặc hoàn tiền phải dựa trên thẩm quyền, hợp đồng và quy định áp dụng; không được suy ra quyền phong tỏa chỉ từ một cảnh báo tự động.

## 1. Phân biệt cảnh báo, vụ việc, giao dịch và khoản tiền

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Cảnh báo (alert) | Tín hiệu phát sinh từ quy tắc, mô hình hoặc phản ánh của khách hàng cần được đánh giá. | Một tài khoản nhận tiền rồi chuyển tiếp gần như ngay sau đó. |
| Vụ việc (case) | Hồ sơ tập hợp một hoặc nhiều cảnh báo, giao dịch, tài khoản và hoạt động xử lý có liên quan. | Hồ sơ điều tra dòng tiền từ tài khoản A qua B, C và D. |
| Giao dịch | Một chỉ thị thanh toán/thu chi có mã, số tiền, tài khoản và trạng thái riêng. | Lệnh chuyển tiền T-001 trị giá 120 triệu VND. |
| Bút toán | Dòng ghi sổ làm thay đổi số dư hoặc ghi nhận khoản phải thu/phải trả. | Ghi nợ tiền gửi A và ghi có tiền gửi B. |
| Dòng tiền (fund flow) | Quan hệ nguồn–đích giữa các giao dịch liên tiếp. | Tiền từ A sang B, từ B sang C và từ C sang E. |
| Khoản tiền đang giữ | Số tiền bị hạn chế sử dụng theo cơ chế giữ/phong tỏa hợp lệ. | 20 triệu VND còn trong B và đang bị giữ. |
| Khoản tiền thu hồi | Tiền đã thực sự được trả lại/nhận về và ghi nhận đúng trạng thái. | 40 triệu VND được ngân hàng nhận hoàn trả sau yêu cầu recall. |

Không gộp các đối tượng này thành một trạng thái “đã xử lý”. Một cảnh báo có thể đóng sau khi đánh giá là không đáng ngờ; một vụ việc có thể còn mở dù giao dịch gốc đã hoàn tất; một khoản tiền bị giữ chưa phải là tiền thu hồi; một yêu cầu recall đã gửi chưa chứng minh tiền đã quay về.

## 2. Vòng đời từ cảnh báo đến đóng vụ việc

| Giai đoạn | Việc cần làm | Đầu ra nghiệp vụ |
|---|---|---|
| Phát sinh cảnh báo | Nhận tín hiệu từ hệ thống giám sát, nhân viên hoặc khách hàng. | Alert ID, thời điểm, lý do và giao dịch/tài khoản liên quan. |
| Phân loại ban đầu | Kiểm tra mức độ rủi ro, giá trị, thời gian và khả năng tiền đang tiếp tục di chuyển. | Mức ưu tiên, người xử lý và thời hạn phản hồi theo chính sách. |
| Mở vụ việc | Gom các cảnh báo cùng sự kiện và xác định phạm vi cần tra soát. | Case ID và danh sách đối tượng liên quan. |
| Xác minh giao dịch gốc | Kiểm tra chỉ thị, xác thực, ghi nợ, ghi có, ngày giá trị và trạng thái thanh toán. | Giao dịch gốc được xác định hoặc trạng thái chưa rõ. |
| Lần theo dòng tiền | Nối các giao dịch tiếp theo, tài khoản trung gian và điểm rút/chuyển tiền. | Sơ đồ dòng tiền và số dư còn lại tại từng điểm. |
| Ngăn chặn trong phạm vi quyền hạn | Giữ/phong tỏa/hạn chế đúng tài khoản và số tiền khi có căn cứ. | Quyết định, phạm vi, thời điểm hiệu lực và số tiền đang giữ. |
| Yêu cầu thu hồi/tra soát | Gửi yêu cầu qua kênh thanh toán/ngân hàng nhận/đơn vị liên quan. | Mã yêu cầu, thời điểm gửi, bên nhận và trạng thái phản hồi. |
| Xử lý khiếu nại và chứng cứ | Tiếp nhận thông tin khách hàng, xác minh tranh chấp và lưu hồ sơ. | Kết luận từng giao dịch và hành động được phê duyệt. |
| Đối soát | Khớp tiền giữ, tiền thu hồi, tiền chưa rõ, bút toán và số dư. | Bảng đối soát cuối cùng và phần chênh lệch còn mở. |
| Đóng vụ việc/giám sát | Đóng khi đạt điều kiện; chuyển theo dõi nếu còn nghĩa vụ hoặc rủi ro. | Lý do đóng, kết quả, người duyệt và việc cần tiếp tục. |

Các giai đoạn có thể diễn ra song song khi cần xử lý khẩn cấp. Ví dụ, yêu cầu giữ khoản tiền còn trong tài khoản có thể được trình duyệt trong lúc bộ phận thanh toán gửi tra soát giao dịch đã chuyển ra ngân hàng khác. Tuy vậy, mỗi hành động phải có dấu thời gian và trạng thái riêng.

## 3. Tiếp nhận và phân loại cảnh báo

Một cảnh báo cần được đánh giá dựa trên tín hiệu cụ thể và bối cảnh tài khoản. Các dấu hiệu thường gặp gồm:

- Tiền vào rồi chuyển tiếp nhanh qua một hoặc nhiều tài khoản.
- Tần suất hoặc giá trị chuyển tiền thay đổi bất thường so với lịch sử đã biết.
- Nhiều người gửi không liên quan chuyển tiền vào cùng một tài khoản nhận.
- Tài khoản nhận mới được sử dụng để nhận và rút/chuyển phần lớn số tiền trong thời gian ngắn.
- Khách hàng báo không thực hiện giao dịch hoặc không nhận biết người thụ hưởng.
- Thông tin xác thực, thiết bị, kênh hoặc hành vi sử dụng có dấu hiệu bất thường theo chính sách ngân hàng.
- Giao dịch có liên quan đến tài khoản đã được cảnh báo hoặc vụ việc đang điều tra.

Không kết luận gian lận chỉ dựa trên một dấu hiệu. Cần xem xét giao dịch hợp lệ theo hoạt động kinh doanh, lịch sử khách hàng, chứng từ, người thụ hưởng và xác nhận của chủ tài khoản. Mức ưu tiên nên xét đồng thời số tiền, tốc độ di chuyển, khả năng thu hồi, mức độ lan rộng và thời gian còn lại để ngăn tiền.

| Mức ưu tiên minh họa | Tình huống | Hướng xử lý |
|---|---|---|
| Khẩn cấp | Tiền đang tiếp tục chuyển/rút; khách hàng xác nhận không thực hiện; giá trị lớn hoặc nhiều tài khoản nhận liên quan. | Chuyển ngay đến đầu mối xử lý gian lận và thanh toán; đánh giá biện pháp ngăn chặn có thẩm quyền. |
| Cao | Giao dịch đã ghi nợ, tiền có thể còn ở ngân hàng nhận hoặc tài khoản nội bộ. | Mở vụ việc, truy vết giao dịch và gửi yêu cầu tra soát/thu hồi sớm. |
| Thông thường | Dấu hiệu yếu, không có luồng tiền tiếp diễn và chưa có phản ánh khách hàng. | Kiểm tra hồ sơ, so sánh lịch sử và theo dõi theo quy tắc. |

Thời hạn xử lý cụ thể phải lấy từ SLA nội bộ, loại kênh thanh toán và quy định áp dụng. Không tự gán một mốc giờ chung cho mọi loại giao dịch.

## 4. Mở hồ sơ vụ việc và xác định phạm vi

Một vụ việc cần có một mã duy nhất để liên kết cảnh báo, giao dịch, tài khoản, yêu cầu thu hồi và kết quả. Khi nhiều cảnh báo cùng phản ánh một sự kiện, có thể liên kết vào một case; không xóa cảnh báo gốc.

Thông tin hồ sơ tối thiểu:

| Nhóm | Trường dữ liệu cần lưu |
|---|---|
| Nhận diện | Case ID, Alert ID, thời điểm mở, đơn vị/nhân viên tiếp nhận, mức ưu tiên. |
| Khách hàng | Mã khách hàng, vai trò trong giao dịch (người chuyển/người nhận/chủ tài khoản), kênh liên hệ được phép. |
| Giao dịch | Transaction ID, mã tham chiếu, số tiền, đồng tiền, thời điểm tạo, ngày hạch toán, ngày giá trị, trạng thái. |
| Tài khoản | Tài khoản nguồn/đích, ngân hàng gửi/nhận, chủ tài khoản theo dữ liệu được phép truy cập. |
| Cảnh báo | Quy tắc/tín hiệu kích hoạt, dữ kiện liên quan và kết quả đánh giá ban đầu. |
| Dòng tiền | Giao dịch cha/con, tài khoản trung gian, số tiền còn lại và trạng thái tại mỗi nút. |
| Biện pháp | Giữ tiền, hạn chế tài khoản, recall, yêu cầu hoàn trả, người phê duyệt và thời điểm. |
| Chứng cứ | Chỉ thị khách hàng, xác thực, nhật ký giao dịch, bút toán, trao đổi và tài liệu nhận được. |
| Kết quả | Số tiền giữ được, thu hồi được, chưa rõ, đã mất/đã sử dụng, kết luận và lý do đóng. |

Phạm vi cần ghi rõ giao dịch nào đang bị khiếu nại, giao dịch nào chỉ được liên kết để truy vết và giao dịch nào đã xác định là hợp lệ. Không đưa toàn bộ giao dịch của khách hàng vào diện nghi gian lận chỉ vì một giao dịch bị cảnh báo.

## 5. Xác minh giao dịch gốc trước khi lần theo tiền

Giao dịch gốc là điểm bắt đầu của dòng tiền cần kiểm tra. Phải xác định đây là lệnh do khách hàng khởi tạo, giao dịch thẻ, trích nợ tự động, giao dịch tại quầy hay một bút toán điều chỉnh.

| Nội dung | Cần xác minh |
|---|---|
| Ý định giao dịch | Khách hàng có yêu cầu/chấp thuận giao dịch không; có chỉ thị hoặc bằng chứng tương ứng không? |
| Định danh | Mã lệnh gốc, mã giao dịch, mã tham chiếu thanh toán và mã retry. |
| Người thực hiện | Chủ tài khoản, người dùng được ủy quyền, người lập/duyệt hoặc đơn vị thu. |
| Kênh | Mobile, Internet Banking, quầy, thẻ, ATM, API hoặc kênh khác. |
| Xác thực/phê duyệt | Kết quả xác thực, quyền giao dịch, hạn mức và lượt phê duyệt liên quan. |
| Tài khoản | Nguồn, đích, trạng thái và quyền ghi nợ/ghi có tại thời điểm xử lý. |
| Số tiền | Số tiền yêu cầu, số tiền ghi nợ thực tế, phí và số tiền bên nhận được ghi có. |
| Thời gian | Thời điểm yêu cầu, thời điểm ghi sổ, ngày giá trị, cut-off và trạng thái clearing. |
| Bút toán | Dòng ghi nợ, ghi có, tài khoản trung gian, đảo/hoàn và số dư trước/sau. |

Nếu khách hàng phủ nhận giao dịch, cần ghi nhận lời khai theo quy trình và đối chiếu bằng chứng xác thực. Việc giao dịch có xác thực thành công không tự động chứng minh chính chủ đã tự nguyện thực hiện; cũng không tự động chứng minh gian lận. Kết luận phải dựa trên toàn bộ dữ liệu và quy tắc áp dụng.

## 6. Lần theo dòng tiền theo từng giao dịch

Theo dõi dòng tiền theo quan hệ nguồn–đích của từng giao dịch, không chỉ dựa vào tên chủ tài khoản hoặc số tiền. Với mỗi giao dịch tiếp theo, xác định phần tiền có thể liên quan đến khoản ban đầu và phần tiền đã trộn với nguồn khác.

Các bước nghiệp vụ:

1. Bắt đầu từ giao dịch gốc đã được xác minh và số tiền thực tế đã ghi nợ.
2. Xác định tài khoản nhận trực tiếp và số tiền thực nhận sau phí/khấu trừ nếu có.
3. Tìm các giao dịch ghi nợ tiếp theo từ tài khoản nhận trong khoảng thời gian liên quan.
4. Nối từng giao dịch đến tài khoản đích, ngân hàng nhận, điểm rút tiền hoặc đơn vị thanh toán.
5. Ghi nhận số dư còn lại tại từng tài khoản sau mỗi giao dịch.
6. Phân biệt tiền còn khả dụng, tiền đang giữ, tiền đang clearing, tiền đã rút và tiền đã chuyển ra ngoài.
7. Đối chiếu nguồn tiền khác được ghi có vào tài khoản trung gian để tránh quy toàn bộ số dư cho giao dịch gốc.
8. Cập nhật sơ đồ dòng tiền khi có phản hồi từ ngân hàng nhận hoặc chứng từ bổ sung.

Ví dụ, một tài khoản nhận 100 triệu rồi chuyển 60 triệu sang C và 30 triệu sang D. Không thể kết luận 10 triệu còn lại là số tiền duy nhất còn truy vết nếu tài khoản còn có giao dịch khác. Cần đối chiếu số dư đầu kỳ, các khoản ghi có/ghi nợ khác và thời điểm từng bút toán.

## 7. Phân biệt dòng tiền liên quan với quan hệ khách hàng liên quan

Một người có quan hệ với người nhận không chứng minh họ là người kiểm soát tài khoản; một giao dịch đi qua cùng ngân hàng không có nghĩa toàn bộ số dư là tiền từ vụ việc.

| Loại liên kết | Ý nghĩa | Bằng chứng phù hợp |
|---|---|---|
| Liên kết giao dịch | Giao dịch sau có thể nhận tiền từ giao dịch trước. | Mã tham chiếu, số tiền, ngày giá trị và lịch sử số dư. |
| Liên kết tài khoản | Tài khoản có quan hệ chuyển tiền trực tiếp/gián tiếp. | Bút toán ghi có/ghi nợ và dữ liệu thanh toán. |
| Liên kết chủ thể | Người dùng/chủ tài khoản/người đại diện có quan hệ với tài khoản. | Hồ sơ khách hàng và thông tin được phép xác minh. |
| Liên kết thiết bị/kênh | Nhiều giao dịch dùng chung dấu hiệu kênh/thiết bị. | Nhật ký hệ thống theo quyền truy cập và chính sách lưu trữ. |
| Liên kết vụ việc | Nhiều cảnh báo thuộc cùng một chuỗi sự kiện. | Case ID, thời điểm, mô tả và căn cứ gộp. |

Trong báo cáo cần dùng nhãn rõ: “đã xác minh”, “có liên hệ giao dịch”, “có dấu hiệu liên quan” hoặc “chưa đủ dữ kiện”. Không nâng mức nghi vấn thành kết luận chỉ vì có một liên kết gián tiếp.

## 8. Xác định số tiền còn ở từng điểm

Với mỗi tài khoản trong chuỗi, cần lập bảng số dư tại các mốc trước và sau giao dịch. Số dư sổ cái, số dư khả dụng và số tiền bị giữ là các đại lượng khác nhau.

| Chỉ tiêu | Ý nghĩa khi truy vết |
|---|---|
| Số dư sổ cái | Số tiền đã ghi sổ tại tài khoản ở thời điểm chốt. |
| Số dư khả dụng | Số tiền có thể sử dụng sau khi tính các khoản giữ/phong tỏa và hạn chế. |
| Khoản giữ/phong tỏa | Số tiền bị hạn chế sử dụng; chưa phải tiền đã chuyển về ngân hàng gửi. |
| Giao dịch chờ | Lệnh đã tiếp nhận nhưng chưa hoàn tất ghi sổ/clearing. |
| Tiền đã rút | Tiền mặt đã giao cho người rút; khả năng thu hồi phụ thuộc biện pháp khác. |
| Tiền chuyển ra ngoài | Khoản đã ghi nợ/chuyển đến ngân hàng hoặc đơn vị khác; cần yêu cầu tra soát/recall. |
| Tiền đã hoàn/thu hồi | Tiền đã thực nhận lại và có bút toán ghi nhận. |
| Tiền chưa phân bổ | Tiền đã về nhưng chưa xác định được giao dịch/vụ việc/người có quyền nhận. |

Không cộng khoản giữ vào tiền đã thu hồi. Không coi lệnh recall đang chờ là tiền đã về. Không dùng số dư sổ cái của tài khoản trung gian để khẳng định toàn bộ tiền đó thuộc vụ việc nếu có nguồn tiền khác.

## 9. Biện pháp giữ tiền và hạn chế tài khoản

Biện pháp ngăn chặn phải dựa trên quyền hạn của ngân hàng, chỉ thị hợp lệ, điều khoản dịch vụ hoặc yêu cầu của cơ quan có thẩm quyền. Cảnh báo gian lận có thể là căn cứ để đánh giá/đề xuất nhưng không tự động thay thế phê duyệt hoặc căn cứ pháp lý.

| Biện pháp | Tác động nghiệp vụ | Kiểm soát bắt buộc |
|---|---|---|
| Giữ một khoản tiền | Giảm số dư khả dụng trong phạm vi số tiền giữ; số dư sổ cái thường không đổi nếu chỉ là memo hold. | Mã yêu cầu, số tiền, tài khoản, lý do, người phê duyệt, thời hạn và điều kiện giải phóng. |
| Phong tỏa tài khoản/phần tiền | Hạn chế giao dịch theo phạm vi được phép. | Căn cứ, phạm vi ghi nợ/ghi có, thời điểm hiệu lực và thông báo theo quy định. |
| Tạm dừng một kênh | Ngăn giao dịch qua kênh bị ảnh hưởng. | Xác định lệnh đang tồn tại và kênh khác có còn được phép hay không. |
| Tăng cường xác minh | Yêu cầu xác minh bổ sung trước hành động tiếp theo. | Nêu rõ dịch vụ/hành động bị tạm dừng và cách khôi phục. |
| Chặn người thụ hưởng | Ngăn lệnh mới đến người nhận cụ thể theo chính sách/căn cứ. | Không sửa hoặc hủy giao dịch đã hoàn tất bằng cách thay danh sách người nhận. |

Không phong tỏa toàn bộ tài khoản hoặc mọi tài khoản của khách hàng nếu căn cứ chỉ liên quan một khoản tiền và quy tắc cho phép áp dụng biện pháp hẹp hơn. Nếu chưa đủ căn cứ giữ tiền, tiếp tục tra soát và trình cấp có thẩm quyền; không ghi nhận đã ngăn chặn thành công.

## 10. Tác động của giữ tiền đến số dư

Giữ tiền thường làm giảm số dư khả dụng nhưng không nhất thiết làm giảm số dư sổ cái. Phải phân biệt khoản giữ với bút toán ghi nợ.

Ví dụ: tài khoản B có số dư sổ cái 20 triệu VND, số dư khả dụng 20 triệu. Ngân hàng đặt giữ hợp lệ 20 triệu.

| Chỉ tiêu | Trước khi giữ | Sau khi giữ |
|---|---:|---:|
| Số dư sổ cái | 20.000.000 | 20.000.000 |
| Khoản giữ | 0 | 20.000.000 |
| Số dư khả dụng | 20.000.000 | 0 |
| Tiền đã thu hồi | 0 | 0 |

Nếu sau đó ngân hàng nhận được hoàn trả 20 triệu, phải ghi nhận giao dịch hoàn/thu hồi theo đúng tài khoản và tham chiếu. Không chuyển khoản giữ thành khoản thu chỉ bằng cách đổi trạng thái trên hồ sơ.

## 11. Gửi yêu cầu tra soát và thu hồi tiền

Yêu cầu tra soát/recall phải tham chiếu đúng giao dịch gốc và nêu rõ lý do, số tiền, trạng thái và hành động đề nghị. Khả năng thu hồi phụ thuộc loại thanh toán, trạng thái settlement, quy định mạng lưới, ngân hàng nhận và việc tiền còn ở tài khoản nhận.

Thông tin cần có trong yêu cầu:

- Mã giao dịch gốc và mã tham chiếu liên ngân hàng.
- Ngày giờ, số tiền, đồng tiền, tài khoản gửi/nhận và ngân hàng liên quan.
- Lý do tra soát: khách hàng phủ nhận, nghi gian lận, gửi nhầm hoặc nguyên nhân khác.
- Số tiền yêu cầu thu hồi toàn phần/một phần.
- Căn cứ/ủy quyền và tài liệu hỗ trợ được phép chia sẻ.
- Tài khoản nhận tiền hoàn trả và hướng dẫn phản hồi.
- Mã case nội bộ, đầu mối xử lý và thời hạn phản hồi theo SLA.

Trạng thái yêu cầu cần được theo dõi riêng: chuẩn bị, đã gửi, bên nhận đã tiếp nhận, đang xem xét, chấp thuận, từ chối, hoàn trả một phần, hoàn trả đủ hoặc hết thời hạn/chưa có phản hồi. “Đã gửi recall” không đồng nghĩa “đã thu hồi”.

## 12. Phân biệt yêu cầu recall với giao dịch hoàn tiền

Recall là yêu cầu đề nghị bên liên quan dừng/hoàn trả một giao dịch theo cơ chế thanh toán; refund/return là giao dịch hoặc kết quả hoàn trả thực tế. Hai đối tượng cần có mã và trạng thái riêng.

| Sự kiện | Ý nghĩa | Tác động số dư |
|---|---|---|
| Gửi recall | Gửi yêu cầu đến ngân hàng nhận/đơn vị thanh toán. | Chưa làm tăng số dư tài khoản nguồn. |
| Ngân hàng nhận xác nhận tiếp nhận | Đã nhận yêu cầu, đang kiểm tra. | Chưa phải tiền hoàn. |
| Ngân hàng nhận giữ tiền | Tiền bị hạn chế ở phía nhận nếu họ có căn cứ/quyền. | Chưa ghi có về tài khoản nguồn. |
| Chấp thuận hoàn trả | Bên nhận đồng ý hoàn toàn/một phần. | Chưa chắc đã settlement; chờ tiền thực về. |
| Tiền hoàn về clearing/tài khoản ngân hàng | Đã nhận tiền hoặc có xác nhận settlement theo quy tắc. | Ghi nhận theo trạng thái và tài khoản nhận thực tế. |
| Ghi có cho khách hàng | Tiền được phân bổ/ghi có cho tài khoản khách hàng theo quyết định. | Tăng số dư theo bút toán hoàn trả. |

Không ghi có cho khách hàng chỉ dựa trên thư chấp thuận nếu tiền chưa về và chính sách không cho phép ứng trước. Nếu ngân hàng quyết định ứng hoàn theo chính sách riêng, cần ghi nhận đây là khoản ứng/chi trả của ngân hàng, không giả định đã thu hồi được từ ngân hàng nhận.

## 13. Theo dõi tiền đi qua nhiều tài khoản

Khi tiền được chuyển qua nhiều tài khoản, cần tạo quan hệ giao dịch cha–con để không mất dấu nguồn. Mỗi giao dịch con phải được theo dõi độc lập.

| Trường dữ liệu | Mục đích |
|---|---|
| Parent transaction ID | Giao dịch trước cung cấp nguồn tiền cho giao dịch sau. |
| Child transaction ID | Giao dịch chuyển tiếp cụ thể. |
| Tài khoản nguồn/đích | Xác định nút đi và nút đến trong chuỗi. |
| Số tiền liên quan | Phần tiền có căn cứ liên hệ với giao dịch gốc. |
| Số dư trước/sau | Kiểm tra biến động tại tài khoản. |
| Ngày giá trị | Xác định thứ tự kinh tế của dòng tiền. |
| Trạng thái settlement | Xác định tiền đã thực sự chuyển/nhận hay còn chờ. |
| Căn cứ liên kết | Mã tham chiếu, số tiền, thời gian, xác nhận ngân hàng nhận hoặc chứng cứ khác. |

Nếu một tài khoản nhận nhiều khoản tiền và sau đó chuyển một khoản tổng hợp, cần áp dụng quy tắc phân bổ/trace được ngân hàng phê duyệt. Không tùy tiện gán toàn bộ giao dịch đi ra cho một nguồn nếu có nhiều nguồn tiền và không đủ dữ liệu để xác định.

## 14. Xử lý tiền bị chia nhỏ hoặc trộn lẫn

Một khoản tiền có thể được chia thành nhiều giao dịch; nhiều nguồn tiền cũng có thể trộn trong cùng một tài khoản trước khi chuyển tiếp. Báo cáo phải nêu rõ phần nào truy vết trực tiếp, phần nào là ước tính theo quy tắc phân bổ và phần nào chưa xác định.

| Tình huống | Cách xử lý |
|---|---|
| Một giao dịch gốc chia thành nhiều khoản chuyển tiếp | Theo dõi từng nhánh và cộng số tiền liên quan; kiểm tra không vượt số tiền gốc. |
| Nhiều giao dịch gốc cùng vào một tài khoản | Tạo nhánh riêng theo từng mã gốc; không gộp nếu cần xác định từng khách hàng bị ảnh hưởng. |
| Tiền vụ việc trộn với tiền khác | Dùng quy tắc truy vết được phê duyệt; ghi rõ giả định và mức độ chắc chắn. |
| Tài khoản có giao dịch ghi có/ghi nợ xen kẽ | Lập sổ biến động theo thời gian và ngày giá trị; không chỉ lấy số dư cuối ngày. |
| Một giao dịch bị hoàn một phần | Tách phần đã hoàn, phần còn chờ và phần bị từ chối. |

Tổng số tiền được gắn với dòng tiền gốc không được vượt số tiền đã ghi nợ ban đầu sau khi điều chỉnh các khoản hoàn/đảo có liên quan. Nếu không thể xác định chính xác, ghi nhận khoản chưa phân định và chuyển cấp xử lý theo chính sách.

## 15. Phối hợp với ngân hàng nhận và đơn vị thanh toán

Khi tiền đã ra khỏi ngân hàng gửi, việc ngăn chặn/thu hồi có thể cần phối hợp với ngân hàng nhận, mạng lưới thanh toán, tổ chức thẻ hoặc đơn vị trung gian.

| Bên phối hợp | Nội dung trao đổi |
|---|---|
| Ngân hàng nhận | Xác minh trạng thái ghi có, số tiền còn lại, khả năng giữ/hoàn và mã tham chiếu. |
| Đơn vị thanh toán/clearing | Xác định giao dịch đang ở trạng thái nào, có thể hủy/recall/return hay không. |
| Tổ chức thẻ | Tra soát giao dịch thẻ, yêu cầu chargeback/điều chỉnh theo quy tắc mạng lưới. |
| Đơn vị ví/cổng thanh toán | Xác minh tài khoản ví, trạng thái tiền và quy trình hoàn/giữ. |
| Cơ quan có thẩm quyền | Cung cấp thông tin/thực hiện yêu cầu theo quy trình và phạm vi pháp lý. |
| Đơn vị nội bộ | Fraud operations, thanh toán, vận hành tài khoản, pháp chế/tuân thủ và chăm sóc khách hàng. |

Thông tin chia sẻ phải đúng phạm vi, có căn cứ và được lưu dấu. Không gửi dữ liệu khách hàng vượt quá mục đích tra soát hoặc kênh được phép.

## 16. Tiếp nhận khiếu nại của khách hàng

Khách hàng có thể báo giao dịch không nhận biết, chuyển nhầm, bị lừa đảo, bị chiếm quyền truy cập hoặc chưa nhận được hàng hóa/dịch vụ. Cần phân loại đúng bản chất để áp dụng quy trình tương ứng.

| Loại phản ánh | Nội dung cần xác minh |
|---|---|
| Không nhận biết giao dịch | Chủ tài khoản có tạo/chấp thuận không; xác thực, thiết bị/kênh và lịch sử liên quan. |
| Bị lừa chuyển tiền | Khách hàng có tự thực hiện lệnh dưới sự dẫn dụ không; nội dung trao đổi và người nhận theo thông tin được cung cấp. |
| Chuyển nhầm | Thông tin người nhận, chỉ thị ban đầu, thời điểm phát hiện và khả năng thu hồi. |
| Giao dịch bị trừ nhưng người nhận chưa nhận | Trạng thái ghi nợ, clearing, ngân hàng nhận và khả năng hoàn tự động/tra soát. |
| Tranh chấp hàng hóa/dịch vụ | Hợp đồng, chứng từ mua bán và quy tắc chargeback/hoàn tiền nếu là giao dịch thẻ. |
| Giao dịch trùng | Mã lệnh, mã retry, số lần ghi nợ và hai chỉ thị riêng nếu có. |

Không xếp mọi phản ánh thành gian lận. Ví dụ, tranh chấp chất lượng hàng hóa có thể thuộc quy trình khiếu nại thương mại; giao dịch gửi lại do timeout có thể là vấn đề trạng thái thanh toán; giao dịch không nhận biết có thể cần điều tra gian lận. Các quy trình có thể phối hợp nhưng phải giữ kết luận riêng.

## 17. Bảo toàn chứng cứ và dấu vết xử lý

Hồ sơ phải cho phép người kiểm tra sau này tái lập được giao dịch, quyền đã áp dụng, quyết định giữ tiền và kết quả thu hồi. Chứng cứ cần được lưu theo chính sách bảo mật, thời hạn lưu trữ và quyền truy cập.

| Chứng cứ | Nội dung cần lưu |
|---|---|
| Chỉ thị giao dịch | Mã yêu cầu, nội dung lệnh, người lập và thời điểm gửi. |
| Xác thực/phê duyệt | Kết quả xác thực, quyền, hạn mức, người duyệt và thời điểm. |
| Bút toán | Số tiền ghi nợ/ghi có, tài khoản, ngày hạch toán/ngày giá trị và tham chiếu. |
| Nhật ký trạng thái | Các lần đổi trạng thái, người/hệ thống thực hiện và lý do. |
| Cảnh báo | Tín hiệu, quy tắc, dữ kiện và phiên bản áp dụng. |
| Tra soát | Nội dung yêu cầu, bên nhận, phản hồi, thời gian và mã tham chiếu. |
| Quyết định ngăn chặn | Căn cứ, phạm vi, số tiền, người phê duyệt, thời hạn và thời điểm hiệu lực. |
| Liên hệ khách hàng | Thời điểm, kênh, người tiếp nhận và nội dung được phép ghi nhận. |
| Thu hồi/hoàn trả | Bằng chứng tiền về, bút toán và người duyệt phân bổ. |

Không sửa trực tiếp chứng cứ gốc để phù hợp kết luận. Nếu dữ liệu được đính chính, phải giữ bản gốc, bản điều chỉnh, người sửa, lý do và thời điểm.

## 18. Trạng thái cần theo dõi độc lập

Không dùng một trường trạng thái duy nhất cho cảnh báo, vụ việc, giao dịch và khoản tiền.

| Đối tượng | Các trạng thái minh họa |
|---|---|
| Alert | Mới, đang phân loại, liên kết case, không đáng ngờ, chuyển điều tra, đã đóng. |
| Case | Mới, đang điều tra, chờ chứng cứ, đang ngăn chặn, đang thu hồi, chờ kết luận, đã đóng. |
| Transaction | Nháp, tiếp nhận, đã ghi nợ, clearing, đã ghi có, thất bại, bị hủy, đảo, hoàn, chưa rõ. |
| Hold/restriction | Đề nghị, chờ duyệt, đang hiệu lực, hết hạn, giải phóng, chuyển thành biện pháp khác theo căn cứ. |
| Recall/request | Chuẩn bị, đã gửi, đã tiếp nhận, đang xử lý, chấp thuận, từ chối, hoàn một phần, hoàn đủ, hết hạn. |
| Fund portion | Khả dụng, bị giữ, đã chuyển tiếp, đã rút, đang clearing, đã hoàn về, chưa xác định. |

Trạng thái “đã đóng” của cảnh báo không được tự động đóng vụ việc nếu còn giao dịch chưa rõ kết quả. Trạng thái “đã giữ tiền” không được hiển thị thành “đã thu hồi”. Trạng thái “đã chấp thuận recall” không được hiển thị thành “đã hoàn tiền” khi chưa có tiền thực nhận.

## 19. Bút toán và biến động số dư trong quá trình xử lý

Biện pháp giữ tiền và giao dịch thu hồi có bản chất kế toán khác nhau. Ví dụ dưới đây dùng mô hình đơn giản; tài khoản kế toán cụ thể phụ thuộc sơ đồ kế toán và hệ thống thanh toán của ngân hàng.

### 19.1. Chuyển tiền nội bộ từ A sang B

Khách hàng A chuyển 120 triệu VND cho B:

```text
Nợ: Tiền gửi thanh toán khách hàng A          120.000.000
  Có: Tiền gửi thanh toán khách hàng B        120.000.000
```

Số dư A giảm 120 triệu; số dư B tăng 120 triệu. Giao dịch phải có một mã gốc và hai vế bút toán khớp nhau.

### 19.2. Chuyển tiền từ B sang tài khoản ngoài ngân hàng

B chuyển 40 triệu VND đến D ở ngân hàng khác:

```text
Nợ: Tiền gửi thanh toán khách hàng B           40.000.000
  Có: Tài khoản thanh toán/clearing liên ngân hàng 40.000.000
```

Khi thanh toán liên ngân hàng hoàn tất, tài khoản clearing được tất toán theo cơ chế settlement. Ghi nợ B không tự chứng minh D đã ghi có; cần xác minh trạng thái ở ngân hàng nhận.

### 19.3. Đặt giữ tiền trong tài khoản

Nếu hệ thống dùng memo hold, việc giữ 20 triệu trong B thường không tạo bút toán giảm tiền gửi:

```text
Memo/hold: Hạn chế sử dụng 20.000.000 VND trên tài khoản B
```

Số dư sổ cái B không đổi; số dư khả dụng giảm 20 triệu. Nếu sản phẩm dùng cơ chế kế toán khác, phải phản ánh đúng bản chất và không ghi nhận khoản giữ như tiền đã thu hồi.

### 19.4. Nhận tiền hoàn trả

Khi 40 triệu được ngân hàng nhận chuyển trả về và ngân hàng gửi xác nhận nhận tiền, ghi nhận vào tài khoản phù hợp theo trạng thái:

```text
Nợ: Tiền/clearing nhận hoàn trả                 40.000.000
  Có: Tài khoản chờ phân bổ/khách hàng liên quan 40.000.000
```

Sau khi xác minh quyền nhận và quyết định xử lý, phân bổ/ghi có khách hàng hoặc tài khoản liên quan. Không ghi có trước khi tiền thực nhận trừ khi có chính sách ứng hoàn riêng được phê duyệt.

## 20. Phân biệt retry một lệnh chuyển tiền với hai lệnh hợp lệ cùng trừ tiền

Đây là kiểm soát trọng yếu khi tra soát gian lận. Một lệnh bị gửi lại do timeout phải chỉ tạo một lần ghi nợ; hai lệnh riêng có xác nhận riêng có thể cùng trừ tiền trên một tài khoản nếu cả hai đều hợp lệ.

| Tiêu chí | Retry cùng lệnh | Hai lệnh hợp lệ độc lập |
|---|---|---|
| Ý định khách hàng | Một lần chuyển tiền được truyền lại. | Hai lần chuyển tiền riêng, mỗi lần có chỉ thị/xác nhận. |
| Mã yêu cầu | Cùng mã gốc/idempotency key và nội dung. | Hai mã yêu cầu/giao dịch riêng. |
| Bằng chứng | Một chỉ thị gốc, nhiều lần gửi/nhận phản hồi. | Hai chỉ thị hoặc xác nhận riêng. |
| Ghi nợ | Chỉ một lần cho cùng ý định. | Hai lần ghi nợ nếu cả hai lệnh hợp lệ và đủ số dư/hạn mức. |
| Hạn mức | Không tiêu thụ thêm do retry. | Mỗi lệnh tiêu thụ hạn mức theo quy tắc. |
| Đối soát | Tất cả phản hồi gửi lại phải trỏ về giao dịch gốc. | Mỗi giao dịch có bút toán và trạng thái riêng. |

Ví dụ: tài khoản A gửi 30 triệu cho B bằng mã `TRF-9001`. Ngân hàng đã ghi nợ nhưng kênh timeout. Khách hàng gửi lại cùng mã `TRF-9001`; ngân hàng phải trả trạng thái gốc và không ghi nợ lần hai. Nếu khách hàng chủ động tạo lệnh `TRF-9002` chuyển thêm 30 triệu, có xác nhận riêng, đây là lệnh độc lập. Ngân hàng phải kiểm tra số dư khả dụng sau giao dịch đầu và ghi nhận giao dịch thứ hai riêng.

Không kết luận giao dịch trùng chỉ vì cùng số tiền, tài khoản nguồn và người nhận. Cũng không kết luận hai giao dịch độc lập chỉ vì mã khác nhau nếu kênh tạo mã mới cho cùng một ý định gửi lại. Phải đối chiếu chỉ thị, idempotency key, thời điểm, trạng thái ghi nợ, tham chiếu thanh toán và bút toán.

## 21. Phân biệt retry yêu cầu giữ tiền/recall với hai yêu cầu độc lập

Yêu cầu giữ tiền hoặc recall cũng có thể được gửi lại do không nhận được phản hồi. Hai yêu cầu độc lập có thể cùng tồn tại nếu nhắm đến hai giao dịch hoặc hai phần tiền khác nhau.

| Tiêu chí | Retry cùng yêu cầu | Hai yêu cầu độc lập |
|---|---|---|
| Định danh | Cùng mã yêu cầu gốc và cùng phạm vi. | Hai mã yêu cầu riêng, có căn cứ riêng. |
| Đối tượng | Cùng tài khoản/giao dịch/số tiền. | Có thể khác giao dịch, tài khoản hoặc phần tiền. |
| Tác động | Không tạo thêm khoản giữ hoặc recall trùng. | Mỗi yêu cầu được kiểm tra phạm vi và không vượt số tiền liên quan. |
| Phê duyệt | Dùng kết quả phê duyệt của yêu cầu gốc nếu còn hiệu lực. | Mỗi yêu cầu có thẩm quyền/phê duyệt riêng nếu cần. |
| Trạng thái | Trả trạng thái yêu cầu gốc. | Theo dõi riêng từng yêu cầu. |

Không đặt hai khoản giữ chồng lấn trên cùng một phần tiền khiến số dư khả dụng bị giảm hai lần. Nếu cần mở rộng số tiền giữ hoặc thêm tài khoản liên quan, tạo yêu cầu thay đổi có căn cứ và phê duyệt phù hợp.

## 22. Xử lý tài khoản nhận có nhiều giao dịch độc lập

Một tài khoản nhận có thể nhận nhiều khoản tiền hợp lệ từ nhiều khách hàng, rồi thực hiện nhiều giao dịch đi. Không được coi mọi giao dịch đi từ tài khoản đó đều thuộc cùng một vụ việc.

Ví dụ: B nhận 120 triệu từ A trong vụ việc X và nhận thêm 50 triệu từ khách hàng khác trong giao dịch Y. B chuyển 60 triệu sang C, 40 triệu sang D và 70 triệu để thanh toán một nghĩa vụ khác. Tổng ghi nợ 170 triệu lớn hơn khoản 120 triệu từ A; cần xác định nguồn tiền theo dữ liệu và quy tắc phân bổ. Không gán toàn bộ 170 triệu cho vụ việc X.

Nếu không thể xác định chính xác phần tiền liên quan do đã trộn lẫn, hồ sơ phải ghi rõ giả định, phương pháp và mức độ chắc chắn. Việc giữ tiền chỉ được thực hiện trong phạm vi có căn cứ và thẩm quyền.

## 23. Xử lý tiền mặt đã rút

Khi tiền đã được rút tiền mặt, khả năng thu hồi khác với tiền còn trong tài khoản. Hồ sơ cần ghi nhận giao dịch rút, kênh, thời điểm, số tiền và kết quả tra soát liên quan.

| Trạng thái | Cách theo dõi |
|---|---|
| Lệnh rút đã lập nhưng chưa hoàn tất | Kiểm tra khả năng hủy và trạng thái thiết bị/kênh. |
| Tiền đã được ATM chi | Ghi nhận tiền mặt đã chi; đối chiếu nhật ký ATM và quyết toán thiết bị theo quy trình. |
| Rút tại quầy | Đối chiếu chứng từ, người nhận, xác minh và nhật ký giao dịch. |
| Rút một phần | Tách số tiền đã chi và phần giao dịch bị hủy/hoàn. |
| ATM báo lỗi nhưng tài khoản đã ghi nợ | Đối chiếu nhật ký ATM, clearing và bút toán hoàn; không yêu cầu khách hàng khiếu nại nhiều lần cho cùng mã. |

Tiền mặt đã chi không thể được đánh dấu là “đã thu hồi” chỉ vì hồ sơ đã chuyển cơ quan xử lý. Chỉ ghi nhận thu hồi khi có tiền hoặc tài sản thực tế quay về và được xác nhận.

## 24. Xử lý giao dịch thẻ và thanh toán qua trung gian

Với giao dịch thẻ, ví hoặc cổng thanh toán, trạng thái có thể gồm cấp phép, giữ tiền, clearing, settlement, reversal và chargeback. Cần xác định giai đoạn hiện tại trước khi yêu cầu hoàn.

| Trạng thái | Ý nghĩa và hành động |
|---|---|
| Authorization/giữ hạn mức | Có thể chỉ giữ hạn mức thẻ; chưa chắc đã ghi sổ cuối cùng. |
| Clearing | Giao dịch được gửi quyết toán; cần theo dõi file/đợt quyết toán. |
| Settlement | Tiền được thanh toán giữa các bên theo quy tắc mạng lưới. |
| Reversal | Hủy/đảo giao dịch cấp phép hoặc giao dịch theo cơ chế cho phép; tham chiếu giao dịch gốc. |
| Refund | Đơn vị chấp nhận thanh toán thực hiện hoàn tiền; theo dõi đến khi tiền về. |
| Chargeback/dispute | Tra soát theo quy tắc tổ chức thẻ; cần chứng cứ và thời hạn riêng. |

Không coi authorization reversal là tiền đã thu hồi sau settlement. Không tạo refund hoặc chargeback trùng chỉ vì yêu cầu ban đầu timeout; cần kiểm tra mã gốc và trạng thái mạng lưới.

## 25. Xử lý nhiều khách hàng bị ảnh hưởng bởi cùng một chuỗi

Một tài khoản nhận tiền có thể liên quan nhiều giao dịch gốc từ nhiều khách hàng. Cần quản lý một vụ việc tổng thể và các nhánh khiếu nại/tiền riêng cho từng người chuyển.

| Thành phần | Cách quản lý |
|---|---|
| Vụ việc tổng thể | Một Case ID cho chuỗi tài khoản/giao dịch liên quan nếu có căn cứ. |
| Khiếu nại từng khách hàng | Mỗi khách hàng có mã yêu cầu, số tiền và giao dịch gốc riêng. |
| Phần tiền từng nguồn | Theo dõi phần liên quan đến từng giao dịch gốc; không gộp mất nguồn. |
| Thu hồi | Ghi rõ khoản hoàn được phân bổ cho khiếu nại/giao dịch nào. |
| Thông báo | Thông tin cho từng khách hàng theo phạm vi được phép; không tiết lộ dữ liệu người khác. |
| Kết luận | Có thể đóng một khiếu nại nhưng giữ vụ việc tổng thể mở nếu nhánh khác chưa xong. |

Không phân bổ một khoản hoàn cho nhiều khách hàng vượt tổng tiền nhận. Nếu tiền thu hồi chỉ đủ một phần, áp dụng thứ tự/tiêu chí phân bổ được ngân hàng phê duyệt và lưu căn cứ.

## 26. Tải cao, độ trễ và tính đúng của số dư

Khi nhiều cảnh báo phát sinh đồng thời hoặc tiền được chuyển qua nhiều tài khoản trong thời gian ngắn, dữ liệu số dư và trạng thái thanh toán có thể cập nhật không cùng thời điểm. Ngân hàng phải bảo đảm mỗi quyết định giữ/thu hồi dựa trên trạng thái mới nhất có thể xác minh và không ghi nhận trùng.

Yêu cầu nghiệp vụ cần bảo đảm:

- Mỗi alert, case, giao dịch, yêu cầu giữ và recall có mã định danh riêng và liên kết rõ ràng.
- Số dư trước/sau phải được ghi theo thời điểm, ngày giá trị và nguồn dữ liệu.
- Một khoản tiền chỉ được giữ một lần trong cùng phạm vi; thay đổi số tiền giữ phải có phiên bản và căn cứ.
- Retry cùng mã giao dịch không ghi nợ/ghi có hoặc tiêu thụ hạn mức lần hai.
- Hai giao dịch độc lập cùng tài khoản phải được xử lý tuần tự theo số dư và hạn mức sau giao dịch trước.
- Khi nhiều vụ việc cùng yêu cầu giữ một khoản tiền, phải có quy tắc ưu tiên/phối hợp để không vượt số dư hoặc phong tỏa trùng.
- Dữ liệu từ ngân hàng nhận/clearing chậm phải được thể hiện là chưa xác nhận; không suy ra tiền đã thu hồi.
- Mục tiêu p95/p99 cần được quy định cho phát hiện cảnh báo, truy vấn giao dịch, tính dòng tiền, áp dụng giữ, gửi recall và cập nhật trạng thái.
- Khi timeout xảy ra sau ghi nợ, tra cứu mã gốc và sổ trước khi gửi lại; không tạo mã mới để thử lại cùng ý định.
- Khi một nhánh trong chuỗi lỗi, không đánh dấu toàn bộ vụ việc đã thu hồi hoặc thất bại; theo dõi từng nhánh.
- Báo cáo phải khớp số tiền gốc, phần đang giữ, phần đã chuyển, phần đã rút, phần đã hoàn và phần chưa xác định.

Ví dụ: hai cảnh báo cùng chỉ đến tài khoản B có số dư khả dụng 20 triệu. Nếu hai nhóm xử lý độc lập cùng đặt giữ 20 triệu mà không chia sẻ trạng thái, hệ thống có thể ghi nhận tổng giữ 40 triệu trong khi số dư chỉ 20 triệu. Cần khóa/điều phối theo tài khoản và cập nhật khoản giữ đã có trước khi chấp nhận yêu cầu tiếp theo.

## 27. Giao dịch chưa rõ kết quả và đối soát cuối ngày

Đối soát phải trả lời được tổng tiền từ giao dịch gốc đã đi đâu, bao nhiêu còn ở ngân hàng, bao nhiêu đang ở ngân hàng khác, bao nhiêu đã rút, bao nhiêu đã thu hồi và còn chênh lệch nào.

Đối chiếu tối thiểu:

1. Alert ID, Case ID và lý do cảnh báo.
2. Giao dịch gốc, mã yêu cầu, mã thanh toán và bằng chứng chỉ thị/xác thực.
3. Tài khoản nguồn, tài khoản nhận trực tiếp và ngân hàng liên quan.
4. Từng giao dịch chuyển tiếp, tài khoản trung gian, người nhận và số tiền.
5. Số dư đầu kỳ, từng bút toán ghi có/ghi nợ và số dư cuối kỳ của mỗi tài khoản liên quan.
6. Số dư sổ cái, số dư khả dụng, khoản giữ/phong tỏa và giao dịch đang chờ.
7. Tiền đã rút, giao dịch thẻ/ATM, giao dịch qua ví/cổng thanh toán và trạng thái settlement.
8. Yêu cầu recall/tra soát, thời điểm gửi, bên nhận, phản hồi và số tiền được chấp thuận.
9. Tiền hoàn thực nhận, tài khoản nhận, ngày giá trị và bút toán ghi có.
10. Giao dịch retry cùng mã và các giao dịch độc lập có chỉ thị riêng.
11. Khoản tiền chưa phân bổ, chênh lệch và người chịu trách nhiệm xử lý.
12. Quyết định giữ/giải phóng tiền, căn cứ, người duyệt và thời hạn.
13. Kết luận từng giao dịch và trạng thái vụ việc tổng thể.

Sai lệch cần phát hiện:

- Cảnh báo bị đóng nhưng giao dịch liên quan vẫn chưa xác định trạng thái.
- Tiền bị giữ được báo cáo thành tiền thu hồi.
- Recall được chấp thuận nhưng chưa có tiền thực nhận.
- Giao dịch nguồn ghi nợ nhưng không có vế ghi có/clearing phù hợp.
- Một khoản tiền bị gán cho hai nhánh hoặc hai khách hàng.
- Tổng tiền được truy vết vượt giao dịch gốc.
- Retry cùng mã tạo bút toán thứ hai.
- Hai giao dịch hợp lệ riêng bị gộp thành một giao dịch trùng.
- Giao dịch bị rút tiền mặt nhưng báo cáo vẫn ghi “còn trong tài khoản”.
- Khoản giữ vượt số dư hoặc không có căn cứ/thẩm quyền.
- Bút toán hoàn đã ghi nhưng số dư khả dụng/báo cáo vụ việc chưa cập nhật.
- Tiền hoàn về chưa được phân bổ hoặc bị ghi có nhầm khách hàng.
- Phí/FX bị tính hai lần hoặc thiếu trong đối chiếu số tiền thực nhận.

Nếu trạng thái thanh toán chưa rõ, giữ nhánh giao dịch ở trạng thái chờ và tra soát theo mã gốc, tài khoản nguồn/nhận, clearing và ngày giá trị. Không gửi lại bằng mã mới hoặc kết luận đã mất tiền khi chưa có phản hồi cuối cùng. Nếu cần điều chỉnh, sử dụng bút toán đảo/hoàn có tham chiếu và lưu lịch sử.

## 28. Điều kiện đóng vụ việc

Một vụ việc chỉ được đóng khi các giao dịch và khoản tiền liên quan đã có kết luận hoặc đã được chuyển sang trạng thái theo dõi/đơn vị chịu trách nhiệm rõ ràng theo chính sách.

| Điều kiện | Bằng chứng |
|---|---|
| Giao dịch gốc đã xác minh | Chỉ thị, xác thực, quyền, hạn mức, bút toán và trạng thái thanh toán. |
| Dòng tiền đã truy vết trong phạm vi có thể | Sơ đồ tài khoản/giao dịch và phần chưa xác định được nêu rõ. |
| Biện pháp giữ đã được xử lý | Quyết định giữ/giải phóng/chuyển biện pháp và người phê duyệt. |
| Yêu cầu thu hồi có kết quả | Tiền thực nhận, từ chối hoặc trạng thái cuối theo quy trình; không chỉ là yêu cầu đã gửi. |
| Số dư và bút toán khớp | Đối chiếu sổ cái, clearing, tài khoản nhận, khoản giữ và hoàn trả. |
| Khiếu nại đã có kết luận | Kết quả thông báo khách hàng và quyền tiếp tục khiếu nại nếu có. |
| Chênh lệch còn lại có chủ sở hữu | Mã theo dõi, người chịu trách nhiệm, thời hạn và hành động tiếp theo. |
| Phê duyệt đóng | Người có thẩm quyền, ngày giờ, lý do và trạng thái cuối. |

Không đóng vụ việc chỉ vì đã gửi đủ email/điện tra soát hoặc vì không còn giao dịch mới. Nếu tiền chưa rõ kết quả, phải giữ case mở hoặc chuyển sang trạng thái chờ theo dõi với người chịu trách nhiệm và thời hạn cụ thể.

## 29. Tình huống thực hành: theo dõi 120 triệu VND qua nhiều tài khoản

Tình huống sau dùng số liệu giả định để thực hành nối cảnh báo với giao dịch, tính số tiền còn ở từng điểm và xác định hành động tra soát. Giả định không có giao dịch nào khác ngoài các giao dịch được liệt kê; các tài khoản B, C, E và F có số dư đầu kỳ bằng 0. Giao dịch A→B là chuyển nội bộ; B→D là chuyển liên ngân hàng. Các khoản giữ được đặt sau khi xác minh căn cứ và có phê duyệt hợp lệ.

### 29.1. Dữ kiện giao dịch

| Mã | Thời điểm | Tài khoản nguồn | Tài khoản đích/kênh | Số tiền | Trạng thái |
|---|---|---|---|---:|---|
| T-001 | 09:58 | A | B, chuyển nội bộ | 120.000.000 VND | Đã ghi nợ A, ghi có B |
| T-002 | 10:02 | B | C, chuyển nội bộ | 60.000.000 VND | Đã ghi nợ B, ghi có C |
| T-003 | 10:03 | B | D, ngân hàng khác | 40.000.000 VND | Đã ghi nợ B; trạng thái ghi có tại D cần xác minh |
| T-004 | 10:04 | C | E, chuyển nội bộ | 35.000.000 VND | Đã ghi nợ C, ghi có E |
| T-005 | 10:05 | E | Rút tiền mặt | 20.000.000 VND | ATM xác nhận đã chi |
| T-006 | 10:06 | E | F, chuyển nội bộ | 15.000.000 VND | Đã ghi nợ E, ghi có F |

Lúc 10:07, hệ thống phát cảnh báo về chuỗi nhận tiền rồi chuyển tiếp nhanh. Nhóm xử lý xác minh T-001 và các giao dịch con; tại 10:08, theo căn cứ và thẩm quyền đã được xác nhận, ngân hàng giữ 20 triệu còn ở B, 25 triệu còn ở C và 15 triệu còn ở F. Đồng thời, ngân hàng gửi yêu cầu tra soát/recall 40 triệu của T-003 đến ngân hàng nhận. Tiền mặt 20 triệu đã được ATM chi.

### 29.2. Tính biến động số dư

| Tài khoản | Ghi có từ chuỗi | Ghi nợ/chuyển ra | Số dư cuối theo dữ kiện | Trạng thái sau biện pháp |
|---|---:|---:|---:|---|
| A | 0 | 120.000.000 | 80.000.000 nếu đầu kỳ 200 triệu | Không bị giữ trong ví dụ |
| B | 120.000.000 | 60.000.000 + 40.000.000 | 20.000.000 | Giữ 20 triệu; khả dụng 0 |
| C | 60.000.000 | 35.000.000 | 25.000.000 | Giữ 25 triệu; khả dụng 0 |
| D/nhánh liên ngân hàng | 40.000.000 đã ghi nợ tại B theo T-003; chưa xác nhận ghi có tại D | Chưa có dữ liệu giao dịch đi | Vị trí cuối chưa xác định | Recall 40 triệu đang chờ; chưa tính là thu hồi |
| E | 35.000.000 | 20.000.000 tiền mặt + 15.000.000 chuyển F | 0 | 20 triệu đã rút; không còn số dư theo dữ kiện |
| F | 15.000.000 | 0 | 15.000.000 | Giữ 15 triệu; khả dụng 0 |

Đối chiếu số tiền gốc 120 triệu:

\[
20 + 25 + 15 + 40 + 20 = 120\text{ triệu VND}
\]

Trong đó:

- 60 triệu đang bị giữ tại B, C và F; đây chưa phải tiền đã hoàn về A.
- 40 triệu đã ghi nợ tại B theo T-003 và đang ở nhánh liên ngân hàng; chưa xác nhận ghi có tại D, recall đang chờ và chưa được tính là thu hồi.
- 20 triệu đã được ATM chi; hiện chưa có bằng chứng tiền quay lại.

Tổng các nhánh khớp 120 triệu theo giả định tình huống. Nếu ngân hàng nhận xác nhận chỉ còn 30 triệu tại D và 10 triệu đã được chuyển tiếp, phải mở rộng truy vết nhánh 10 triệu; không thay số liệu cũ bằng một số dư giả định.

### 29.3. Hành động cần ghi nhận

| Đối tượng | Hành động | Kết quả phải theo dõi |
|---|---|---|
| T-001 | Xác minh chỉ thị, quyền, xác thực và hai vế bút toán. | Xác định giao dịch gốc và nguồn 120 triệu. |
| B | Giữ 20 triệu theo căn cứ/phê duyệt. | Số dư sổ cái 20 triệu; khả dụng 0; chưa ghi nhận thu hồi. |
| C | Giữ 25 triệu theo căn cứ/phê duyệt. | Số dư sổ cái 25 triệu; khả dụng 0. |
| F | Giữ 15 triệu theo căn cứ/phê duyệt. | Số dư sổ cái 15 triệu; khả dụng 0. |
| D/ngân hàng nhận | Gửi recall 40 triệu và yêu cầu xác minh giao dịch tiếp theo. | Trạng thái tiếp nhận, tiền còn lại, tiền giữ/hoàn và nhánh chuyển tiếp. |
| T-005 | Đối chiếu nhật ký ATM và quyết toán. | Xác nhận 20 triệu đã chi; xử lý theo quy trình tranh chấp nếu có. |
| A/khách hàng | Tiếp nhận phản ánh và cập nhật tiến độ trong phạm vi được phép. | Kết luận giao dịch, phần tiền đang giữ/đang tra soát/chưa thu hồi. |

Không ghi có 60 triệu cho A ngay khi đặt giữ B, C và F. Chỉ ghi nhận khoản hoàn khi tiền thực nhận hoặc có căn cứ ứng hoàn riêng được phê duyệt. Nếu tiền thu hồi được một phần, cập nhật số dư và case theo đúng số tiền thực tế.

## 30. Ngoại lệ nghiệp vụ thường gặp

| Ngoại lệ | Kiểm tra | Kết quả cần bảo đảm |
|---|---|---|
| Cảnh báo không đủ căn cứ | Giao dịch, lịch sử, chứng từ và xác nhận khách hàng. | Đóng cảnh báo hoặc tiếp tục theo dõi có lý do; không tự gắn nhãn gian lận. |
| Khách hàng phủ nhận giao dịch | Chỉ thị, xác thực, quyền, thiết bị/kênh và bút toán. | Mở tra soát; giữ trạng thái kết luận ở mức phù hợp chứng cứ. |
| Tiền đã chuyển ra ngân hàng khác | Mã tham chiếu, clearing và trạng thái ngân hàng nhận. | Gửi yêu cầu tra soát/recall; không ghi nhận thu hồi trước khi tiền về. |
| Tiền đã bị rút | Nhật ký ATM/quầy và quyết toán. | Ghi nhận đã chi; xử lý nhánh thu hồi riêng, không coi còn trong tài khoản. |
| Tài khoản nhận có nhiều nguồn tiền | Số dư đầu kỳ và toàn bộ biến động liên quan. | Không gán toàn bộ số dư/giao dịch đi cho một nguồn nếu thiếu căn cứ. |
| Một giao dịch chia nhiều nhánh | Parent/child transaction ID và số tiền từng nhánh. | Tổng nhánh không vượt tiền gốc sau điều chỉnh. |
| Nhiều cảnh báo cùng một sự kiện | Mã giao dịch, tài khoản và thời điểm. | Liên kết vào case phù hợp; không xóa alert gốc. |
| Một cảnh báo liên quan nhiều khách hàng | Giao dịch gốc và phần tiền từng nguồn. | Theo dõi khiếu nại/thu hồi riêng từng khách hàng. |
| Recall được chấp thuận nhưng tiền chưa về | Trạng thái settlement và tài khoản nhận. | Giữ ở trạng thái chờ; không ghi có khách hàng nếu chưa đủ căn cứ. |
| Giao dịch thẻ mới chỉ authorization | Trạng thái authorization/clearing/settlement. | Xử lý đúng giai đoạn; không gọi authorization là tiền đã thu hồi. |
| Giữ tiền trùng lặp | Mã hold, tài khoản, số tiền và phạm vi. | Không giữ vượt số dư hoặc giảm khả dụng hai lần. |
| Retry cùng giao dịch | Mã gốc, idempotency key và bút toán. | Một lần ghi nợ/ghi có; trả trạng thái gốc. |
| Hai lệnh riêng cùng số tiền | Hai chỉ thị, hai mã và xác nhận riêng. | Ghi nhận hai giao dịch nếu hợp lệ; không gộp chỉ vì số tiền giống nhau. |
| Timeout sau ghi nợ | Tài khoản nguồn, clearing, tài khoản nhận và mã tham chiếu. | Tra soát trước khi gửi lại; không ghi nợ lần hai. |
| Kết quả cuối ngày chưa rõ | Trạng thái từng nhánh và phản hồi đối tác. | Giữ case/nhánh mở, chỉ định người xử lý và thời hạn tiếp theo. |

## 31. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận ngân hàng có thể theo dõi khoản tiền từ cảnh báo đến kết quả tra soát, bảo đảm số dư và trạng thái thu hồi phản ánh đúng thực tế.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Phát sinh cảnh báo. | Lưu Alert ID, thời điểm, tín hiệu, giao dịch/tài khoản và mức ưu tiên. |
| AC-02 | Mở vụ việc. | Tạo Case ID và liên kết các cảnh báo/giao dịch liên quan mà không xóa dữ liệu gốc. |
| AC-03 | Xác minh giao dịch gốc. | Có mã lệnh, chỉ thị, quyền/xác thực, tài khoản, số tiền, ngày giá trị và trạng thái. |
| AC-04 | Lần theo giao dịch tiếp theo. | Mỗi nhánh có mã giao dịch cha/con, tài khoản nguồn/đích và số tiền. |
| AC-05 | Tính số dư từng tài khoản. | Khớp số dư đầu kỳ, bút toán ghi có/ghi nợ, khoản giữ và số dư cuối. |
| AC-06 | Phân biệt số dư sổ cái/khả dụng. | Khoản giữ làm giảm khả dụng theo quy tắc; không bị coi là tiền đã thu hồi. |
| AC-07 | Áp dụng giữ/phong tỏa. | Có căn cứ, thẩm quyền, phạm vi, số tiền, thời hạn, người duyệt và thời điểm hiệu lực. |
| AC-08 | Có nhiều yêu cầu giữ cùng tài khoản. | Không giữ trùng hoặc vượt số dư; các yêu cầu có quan hệ và thứ tự xử lý rõ. |
| AC-09 | Gửi yêu cầu recall/tra soát. | Dùng đúng mã giao dịch gốc, số tiền, lý do, bên nhận và bằng chứng gửi. |
| AC-10 | Recall được chấp thuận. | Chưa ghi nhận thu hồi cho đến khi tiền thực nhận hoặc có cơ chế ứng hoàn riêng được duyệt. |
| AC-11 | Tiền hoàn về. | Có mã tham chiếu, ngày giá trị, tài khoản nhận, bút toán và phân bổ đúng khách hàng/vụ việc. |
| AC-12 | Tiền chỉ bị giữ tại tài khoản nhận. | Trạng thái thể hiện đang giữ ở bên nhận; không báo đã hoàn về ngân hàng gửi. |
| AC-13 | Tiền đã rút qua ATM/quầy. | Đối chiếu nhật ký/biên nhận và ghi nhận nhánh đã chi riêng. |
| AC-14 | Tiền đi qua nhiều tài khoản. | Truy vết từng nhánh, không cộng vượt số tiền gốc và nêu phần chưa xác định. |
| AC-15 | Tiền bị trộn với nguồn khác. | Ghi rõ phương pháp phân bổ, giả định và mức độ chắc chắn; không quy toàn bộ số dư thiếu căn cứ. |
| AC-16 | Khách hàng khiếu nại. | Phân loại đúng giao dịch không nhận biết, lừa chuyển, chuyển nhầm, tranh chấp thương mại hoặc giao dịch trùng. |
| AC-17 | Retry cùng lệnh chuyển tiền. | Chỉ một lần ghi nợ/ghi có; mọi lần gửi lại trả trạng thái giao dịch gốc. |
| AC-18 | Hai lệnh hợp lệ độc lập cùng tài khoản. | Hai mã/chỉ thị riêng; kiểm tra số dư/hạn mức sau giao dịch trước và ghi nhận riêng. |
| AC-19 | Retry yêu cầu giữ/recall. | Không tạo khoản giữ/recall trùng; trả trạng thái yêu cầu gốc. |
| AC-20 | Giao dịch thẻ/clearing. | Phân biệt authorization, clearing, settlement, reversal, refund và chargeback. |
| AC-21 | Nhiều khách hàng trong một chuỗi. | Theo dõi tiền và khiếu nại riêng từng giao dịch gốc; không phân bổ một khoản hoàn nhiều lần. |
| AC-22 | Tải cao, nhiều nhánh giao dịch đồng thời. | Độ trễ p95/p99 đạt mục tiêu; số dư/giữ/thu hồi không trùng hoặc vượt. |
| AC-23 | Giao dịch timeout/chưa rõ kết quả. | Tra cứu mã gốc, clearing, tài khoản nhận và bút toán; không gửi lệnh mới tùy tiện. |
| AC-24 | Đối soát cuối ngày. | Tổng tiền gốc khớp phần giữ, chuyển tiếp, rút, hoàn và chưa xác định; chênh lệch có người xử lý. |
| AC-25 | Đóng vụ việc. | Có kết luận từng giao dịch, số tiền thu hồi thực tế, phần còn mở, người duyệt và lý do đóng. |

Một vụ việc chỉ được coi là xử lý xong khi giao dịch gốc và các nhánh đã được xác minh trong phạm vi dữ liệu có thể tiếp cận, số tiền đang giữ/đã chuyển/đã rút/đã hoàn được tách riêng, yêu cầu tra soát có kết quả hoặc có người chịu trách nhiệm theo dõi tiếp, và bút toán/số dư đối chiếu được. Khoản giữ không phải tiền thu hồi; yêu cầu recall không phải giao dịch hoàn tiền. Retry cùng mã chỉ đại diện một ý định và không được ghi nợ lần hai; hai lệnh có chỉ thị độc lập phải được ghi nhận riêng. Khi trạng thái chưa rõ, phải tra cứu mã gốc, tài khoản nguồn/nhận, clearing, ngày giá trị và bút toán trước khi gửi lại, hoàn tiền hoặc đóng vụ việc.
