# Tài khoản nhận tiền có dấu hiệu rủi ro và cách xử lý yêu cầu

Tài khoản nhận tiền có dấu hiệu rủi ro là tài khoản xuất hiện một hoặc nhiều đặc điểm không phù hợp với hồ sơ khách hàng, lịch sử giao dịch hoặc bối cảnh thanh toán, có thể liên quan đến tài khoản trung gian, lừa đảo, chiếm đoạt tài khoản, chuyển tiền bất hợp pháp hoặc giao dịch không được chủ tài khoản thực sự kiểm soát. Dấu hiệu rủi ro là căn cứ để kiểm tra và áp dụng biện pháp phù hợp; bản thân một cảnh báo không đồng nghĩa khách hàng đã thực hiện gian lận.

Khi tài khoản nhận tiền bị cảnh báo, ngân hàng phải xử lý đồng thời ba vấn đề: xác định trạng thái thực của khoản tiền vào, đánh giá yêu cầu tiếp theo của chủ tài khoản hoặc bên chuyển tiền, và quyết định phạm vi hạn chế cần thiết theo hợp đồng, quy định và thẩm quyền. Một khoản tiền đã ghi Có và khả dụng khác với khoản tiền đang chờ thanh toán; khoản tiền bị giữ để rà soát khác với khoản tiền đã bị đảo. Nếu nhầm các trạng thái này, ngân hàng có thể cho rút tiền đáng ngờ, giữ tiền hợp pháp quá lâu hoặc ghi Nợ/ghi Có sai.

Bài này tập trung vào hồ sơ tài khoản nhận, dấu hiệu giao dịch bất thường, xử lý khoản tiền vào và yêu cầu rút/chuyển/hoàn tiền, hạn chế tài khoản hoặc giữ một phần số dư, quyền phê duyệt, bút toán, biến động số dư, xử lý retry và nhiều lệnh hợp lệ, tải cao và đối soát. Kiểm soát cụ thể phải tuân theo quy định áp dụng, chính sách phòng chống gian lận, hợp đồng tài khoản và quyền của khách hàng.

## 1. Mục tiêu kiểm soát tài khoản nhận tiền

Ngân hàng cần nhận diện và xử lý sớm các tình huống như:

- Tài khoản được mở để nhận tiền từ nhiều nguồn rồi chuyển tiếp nhanh sang tài khoản khác.
- Tài khoản mới hoặc ít hoạt động đột ngột nhận nhiều khoản tiền có giá trị lớn.
- Tiền vào không phù hợp với nghề nghiệp, mục đích sử dụng hoặc lịch sử giao dịch đã biết.
- Chủ tài khoản báo không thực hiện giao dịch, bị lộ thông tin hoặc bị chiếm quyền truy cập.
- Người chuyển tiền báo bị lừa hoặc yêu cầu tra soát khoản tiền đã chuyển.
- Nhiều yêu cầu rút tiền/chuyển tiền phát sinh ngay sau các khoản tiền vào có cảnh báo.
- Tài khoản nhận tiền có liên hệ với giao dịch hoặc tài khoản đã được xác nhận rủi ro theo dữ liệu hợp lệ.

Mục tiêu là bảo vệ tiền của khách hàng, ngăn việc chuyển tiếp tiền có dấu hiệu gian lận, bảo toàn chứng cứ và xử lý khiếu nại đúng hạn. Biện pháp phải có căn cứ, đúng phạm vi và có thể truy nguyên; không được tự động kết luận một khách hàng gian lận chỉ từ một chỉ báo đơn lẻ.

## 2. Hồ sơ tài khoản nhận tiền cần có

Trước khi đánh giá một cảnh báo, ngân hàng cần đối chiếu thông tin tài khoản với hồ sơ khách hàng và lịch sử giao dịch:

| Nhóm dữ liệu | Nội dung cần kiểm tra |
|---|---|
| Chủ tài khoản | Tên, mã khách hàng, loại khách hàng, trạng thái định danh và ngày mở tài khoản. |
| Chủ sở hữu hưởng lợi/đại diện | Người kiểm soát doanh nghiệp, người đại diện, người được ủy quyền và phạm vi quyền. |
| Mục đích sử dụng | Tài khoản nhận lương, bán hàng, thu hộ, vận hành doanh nghiệp, cá nhân hoặc mục đích khác đã đăng ký. |
| Hoạt động dự kiến | Nguồn tiền, số lượng giao dịch, giá trị thường gặp, quốc gia/khu vực và đối tượng giao dịch. |
| Tài khoản liên quan | Tài khoản cùng chủ, tài khoản thụ hưởng thường dùng, tài khoản đã xác minh và liên kết hợp lệ. |
| Kênh truy cập | Internet/mobile banking, quầy, API doanh nghiệp, host-to-host hoặc kênh khác. |
| Quyền giao dịch | Người lập lệnh, người duyệt, hạn mức giao dịch, thiết bị/token và quyền ký. |
| Lịch sử kiểm soát | Cảnh báo trước, khiếu nại, tra soát, hạn chế, giải tỏa và kết quả xử lý đã được xác nhận. |

Hồ sơ phải có thời điểm cập nhật và nguồn dữ liệu. Không coi dữ liệu cũ là hiện trạng nếu khách hàng đã thay đổi người đại diện, ngành nghề, người được ủy quyền hoặc mô hình nhận tiền.

## 3. Dấu hiệu rủi ro trên tài khoản nhận tiền

Các dấu hiệu dưới đây là tín hiệu để xem xét kết hợp, không phải kết luận độc lập:

| Dấu hiệu | Ví dụ nghiệp vụ | Câu hỏi cần xác minh |
|---|---|---|
| Tăng đột biến tiền vào | Tài khoản thường nhận 2-3 khoản mỗi tuần nhưng đột ngột nhận hàng chục khoản trong thời gian ngắn. | Có hoạt động kinh doanh, chiến dịch thu hộ hoặc hợp đồng mới giải thích được không? |
| Nhiều người chuyển không có quan hệ rõ ràng | Nhiều cá nhân khác nhau chuyển tiền vào một tài khoản cá nhân. | Có hợp đồng, hóa đơn, đơn hàng hoặc vai trò thu hộ hợp lệ không? |
| Tiền vào rồi chuyển đi nhanh | Tiền vừa ghi Có đã được rút tiền mặt hoặc chuyển sang nhiều tài khoản. | Có phải thanh toán nhà cung cấp/đối tác theo hoạt động bình thường không? |
| Giá trị giao dịch lệch hồ sơ | Tài khoản cá nhân ít giao dịch nhận khoản tiền lớn lặp lại. | Nguồn tiền, mục đích và quan hệ giữa các bên là gì? |
| Tài khoản mới nhận tiền bất thường | Tài khoản mới mở nhận nhiều khoản từ người không liên quan. | Khách hàng đã bắt đầu hoạt động gì và thông tin mở tài khoản có phù hợp không? |
| Hoạt động truy cập bất thường | Đổi thiết bị, số điện thoại hoặc phương thức xác thực trước khi yêu cầu chuyển tiền. | Chủ tài khoản có thực hiện thay đổi và xác nhận giao dịch không? |
| Khiếu nại từ bên chuyển | Người chuyển báo bị giả mạo, dụ chuyển hoặc không nhận hàng/dịch vụ. | Giao dịch có chứng từ, sự đồng ý và căn cứ hoàn trả không? |
| Liên kết rủi ro đã xác nhận | Tài khoản nhận có liên quan đến hồ sơ gian lận được xác minh. | Mức độ liên hệ và căn cứ dữ liệu có chính xác, còn hiệu lực không? |
| Thay đổi người nhận/thiết bị đột ngột | Sau khi nhận tiền, khách hàng đổi thông tin thụ hưởng hoặc tạo lệnh mới bất thường. | Có nguy cơ chiếm quyền truy cập hoặc giao dịch bị thao túng không? |

Một khoản tiền lớn hoặc nhiều khoản tiền nhỏ không tự nó chứng minh gian lận. Đơn vị xử lý phải so sánh với hồ sơ, loại giao dịch, lịch sử và bằng chứng cụ thể.

## 4. Phân biệt cảnh báo gian lận, khiếu nại và kết luận

Các trạng thái cần được tách riêng:

- **Cảnh báo:** quy tắc hoặc mô hình phát hiện dấu hiệu cần xem xét.
- **Tra soát:** có yêu cầu xác minh từ khách hàng, ngân hàng chuyển hoặc bên liên quan.
- **Nghi vấn:** đã có thông tin ban đầu nhưng chưa đủ căn cứ kết luận.
- **Xác nhận gian lận:** có kết quả điều tra hoặc căn cứ đáng tin cậy theo quy trình được phê duyệt.
- **Không xác nhận rủi ro:** kiểm tra không tìm thấy căn cứ giữ hạn chế; giao dịch được xử lý theo quy tắc bình thường.
- **Chuyển xử lý pháp lý/tuân thủ:** có yêu cầu hoặc nghĩa vụ báo cáo, phong tỏa, cung cấp thông tin theo quy định.

Không dùng cùng một trạng thái “fraud” cho cảnh báo tự động, khiếu nại và kết luận đã xác minh. Trạng thái phải cho biết ai ra quyết định, căn cứ nào, thời điểm nào và phạm vi giao dịch/tài khoản nào bị ảnh hưởng.

## 5. Kiểm tra trạng thái khoản tiền vào

Khi phát hiện tiền vào có dấu hiệu rủi ro, trước hết phải xác định tiền đang ở trạng thái nào:

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Đang chờ/đang clearing | Ngân hàng chưa xác nhận hoàn tất nhận tiền. | Không coi là số dư khả dụng; tra cứu ngân hàng chuyển và trạng thái thanh toán. |
| Đã ghi Có và khả dụng | Khoản tiền đã được hạch toán và khách hàng có thể sử dụng theo quy tắc tài khoản. | Nếu phát sinh căn cứ hạn chế, áp dụng đúng quyền giữ tiền/giới hạn và kiểm tra khả năng giao dịch đã được gửi. |
| Đã ghi Có nhưng bị giữ/hạn chế | Tiền nằm trong số dư sổ cái nhưng một phần hoặc toàn bộ không khả dụng. | Theo dõi số tiền bị giữ, căn cứ, thời hạn rà soát và điều kiện giải tỏa. |
| Đã ghi Có nhưng giao dịch bị tra soát | Có yêu cầu xác minh từ bên chuyển hoặc bên liên quan. | Mở hồ sơ tra soát; không tự động đảo tiền chỉ vì có khiếu nại. |
| Đã bị trả về/đảo hợp lệ | Giao dịch gốc được điều chỉnh theo căn cứ và quy trình thanh toán. | Ghi bút toán đảo liên kết giao dịch gốc, cập nhật số dư và thông báo theo quy định. |

Không dùng từ “đã nhận tiền” nếu khoản tiền mới chỉ có thông báo trước hoặc trạng thái pending. Không dùng từ “đã hoàn tiền” nếu mới tạo lệnh trả mà chưa xác nhận thanh toán.

## 6. Phân biệt giữ một khoản tiền và phong tỏa toàn bộ tài khoản

Biện pháp kiểm soát phải đúng phạm vi:

| Biện pháp | Phạm vi | Tác động |
|---|---|---|
| Giữ một khoản tiền (amount hold) | Một số tiền cụ thể hoặc một giao dịch cụ thể. | Phần bị giữ không khả dụng; phần còn lại vẫn được sử dụng nếu không có hạn chế khác. |
| Hạn chế một loại giao dịch | Ví dụ hạn chế chuyển ra hoặc rút tiền mặt. | Các giao dịch thuộc loại bị hạn chế bị từ chối/chờ; loại khác vẫn theo quy tắc. |
| Tạm dừng kênh | Tạm dừng một kênh truy cập hoặc phương thức xác thực có nguy cơ bị chiếm quyền. | Khách hàng có thể dùng kênh khác sau khi xác minh nếu chính sách cho phép. |
| Phong tỏa tài khoản | Hạn chế theo phạm vi toàn tài khoản hoặc theo yêu cầu có thẩm quyền. | Giao dịch bị ảnh hưởng theo nội dung và phạm vi lệnh phong tỏa. |
| Đóng tài khoản | Chấm dứt quan hệ tài khoản sau khi đủ điều kiện. | Xử lý số dư, nghĩa vụ, tra soát và hồ sơ trước khi đóng. |

Không áp dụng phong tỏa toàn bộ chỉ vì một giao dịch bị cảnh báo nếu chính sách và căn cứ chỉ cho phép giữ một khoản tiền. Nếu có yêu cầu của cơ quan có thẩm quyền, phải tuân thủ đúng đối tượng, số tiền, phạm vi và thời hạn ghi trong yêu cầu.

## 7. Tính số dư khả dụng sau khi giữ tiền

Khi ngân hàng đã ghi Có khoản tiền vào sổ cái và sau đó giữ một phần, số dư sổ cái và số dư khả dụng khác nhau:

\[
\text{Số dư khả dụng}
= \text{Số dư sổ cái}
- \text{Khoản phong tỏa/giữ chỗ}
- \text{Khoản Nợ đang giữ chỗ chưa phản ánh ở số dư khả dụng}
\]

Các khoản giữ chỗ phải không trùng nhau. Nếu số dư khả dụng do core banking trả về đã trừ khoản giữ tiền hoặc lệnh Nợ, không trừ lại trong phép tính. Nếu tài khoản có hạn mức thấu chi, cần tách tiền thực có khỏi phần tín dụng còn được sử dụng theo hợp đồng.

Ví dụ:

| Thành phần | Số tiền |
|---|---:|
| Số dư sổ cái sau khi nhận tiền | 57.000.000 VND |
| Khoản giữ chỗ hợp lệ từ giao dịch trước | 2.000.000 VND |
| Lệnh Nợ đã giữ chỗ | 1.000.000 VND |
| Khoản tiền vào mới bị giữ để rà soát | 45.000.000 VND |
| **Số dư khả dụng** | **9.000.000 VND** |

Tài khoản có thể hiển thị số dư sổ cái 57 triệu VND nhưng chỉ có 9 triệu VND khả dụng. Không được ghi giảm sổ cái 45 triệu VND chỉ vì áp dụng hold; hold thay đổi quyền sử dụng tiền, còn bút toán trả lại/đảo tiền là một nghiệp vụ khác.

## 8. Tình huống thực hành: nhiều khoản tiền vào có dấu hiệu bất thường

Khách hàng cá nhân Nguyễn An có tài khoản thanh toán VND tại Ngân hàng A. Hồ sơ mở tài khoản thể hiện tài khoản dùng cho nhận lương và chi tiêu cá nhân. Trong 30 ngày trước đó, tài khoản thường nhận một khoản lương khoảng 18 triệu VND mỗi tháng và một vài khoản chuyển nhỏ từ người thân.

Ngày 12/06/2027, tài khoản nhận ba khoản tiền đã hoàn tất thanh toán:

| Mã giao dịch | Người chuyển | Số tiền | Thời điểm ghi Có |
|---|---|---:|---|
| CR-701 | Cá nhân X | 15.000.000 VND | 09:10 |
| CR-702 | Cá nhân Y | 15.000.000 VND | 09:18 |
| CR-703 | Cá nhân Z | 15.000.000 VND | 09:26 |
| **Tổng** | | **45.000.000 VND** | |

Trong cùng buổi sáng, hệ thống ghi nhận tài khoản vừa đổi thiết bị đăng nhập và tạo yêu cầu chuyển 40 triệu VND đến một tài khoản thụ hưởng chưa từng sử dụng. Ba người chuyển tiền gửi thông tin tra soát đến ngân hàng chuyển, cho biết họ có thể đã bị lừa khi mua hàng trên mạng.

Đây là tổ hợp tín hiệu cần rà soát: hồ sơ tài khoản cá nhân nhận tiền từ ba nguồn mới, tiền vào trong thời gian ngắn, thay đổi thiết bị và yêu cầu chuyển ra giá trị lớn. Những dữ kiện này chưa tự chứng minh Nguyễn An là người tổ chức gian lận; khách hàng có thể là người bị chiếm quyền hoặc người nhận tiền hợp pháp có giao dịch kinh doanh chưa cập nhật hồ sơ.

Giả định số dư trước ba khoản tiền vào là 12 triệu VND. Tài khoản có khoản giữ chỗ hợp lệ 2 triệu VND và lệnh Nợ đã được giữ chỗ 1 triệu VND. Sau khi ba khoản tiền vào được ghi Có:

\[
12.000.000 + 15.000.000 + 15.000.000 + 15.000.000
= 57.000.000\text{ VND}
\]

Nếu ngân hàng có căn cứ hợp lệ để giữ riêng 45 triệu VND đang được rà soát:

\[
57.000.000 - 2.000.000 - 1.000.000 - 45.000.000
= 9.000.000\text{ VND khả dụng}
\]

Yêu cầu chuyển 40 triệu VND không thể thực hiện từ số dư khả dụng 9 triệu VND. Đơn vị xử lý cần xác minh thiết bị, chủ tài khoản, người thụ hưởng, chứng từ giao dịch và các yêu cầu tra soát; không được kết luận chỉ từ việc ba khoản tiền vào có cùng giá trị.

## 9. Xác minh người yêu cầu và quyền thực hiện giao dịch

Khi chủ tài khoản yêu cầu rút tiền, chuyển tiền, thay đổi thông tin hoặc giải tỏa hạn chế, ngân hàng phải xác minh:

- Người yêu cầu có phải chủ tài khoản, người đại diện hoặc người được ủy quyền hợp lệ không.
- Quyền ủy quyền có bao phủ loại giao dịch và số tiền yêu cầu không.
- Phương thức xác thực có còn an toàn không; có dấu hiệu chiếm quyền thiết bị/số điện thoại không.
- Yêu cầu có được tạo bởi chủ tài khoản hay bên thứ ba đang kiểm soát kênh không.
- Tài khoản thụ hưởng đã được đăng ký/xác minh hay mới được thêm.
- Có lệnh phong tỏa, giữ tiền, tra soát hoặc hạn chế đang hiệu lực không.
- Số dư khả dụng sau khi tính tất cả khoản giữ chỗ có đủ không.

Nếu nghi ngờ tài khoản bị chiếm quyền, không dùng chính thiết bị hoặc thông tin liên hệ vừa thay đổi để làm căn cứ duy nhất xác nhận chủ tài khoản. Sử dụng quy trình xác minh độc lập theo chính sách ngân hàng.

## 10. Xử lý yêu cầu chuyển tiền ra khi tài khoản đang bị rà soát

Mỗi yêu cầu chuyển tiền phải được đánh giá theo số tiền, nguồn tiền, trạng thái tài khoản và phạm vi hạn chế:

1. Kiểm tra mã yêu cầu, chủ thể lập lệnh và xác thực.
2. Xác định giao dịch có liên quan đến khoản tiền đang bị giữ hay không.
3. Kiểm tra số dư khả dụng và khoản giữ chỗ hiện có.
4. Kiểm tra người thụ hưởng, mục đích và lịch sử giao dịch.
5. Xác định lệnh có thuộc phạm vi phong tỏa/hạn chế hay không.
6. Lấy phê duyệt theo cấp và loại rủi ro.
7. Chấp nhận, từ chối hoặc giữ chờ theo căn cứ và thời hạn xử lý.
8. Thông báo kết quả trong phạm vi được phép tiết lộ.

Nếu chỉ 45 triệu VND bị giữ và phần tiền còn lại 9 triệu VND không bị hạn chế, giao dịch hợp lệ trong giới hạn 9 triệu VND có thể được xử lý nếu không có hạn chế khác. Nếu tài khoản bị phong tỏa toàn bộ theo yêu cầu có thẩm quyền, không được cho phép giao dịch chỉ vì số dư sổ cái lớn hơn 0.

## 11. Xử lý yêu cầu tra soát từ người chuyển tiền

Ngân hàng nhận cần tiếp nhận yêu cầu tra soát từ ngân hàng chuyển hoặc khách hàng theo quy trình:

- Ghi nhận mã giao dịch gốc, số tiền, ngày giờ, tài khoản gửi và tài khoản nhận.
- Xác định trạng thái thanh toán và ngày giá trị.
- Kiểm tra tài khoản nhận có ghi Có khoản tiền hay không.
- Ghi nhận lý do tra soát: chuyển nhầm, bị lừa, không nhận hàng/dịch vụ, giả mạo hoặc lý do khác.
- Yêu cầu bằng chứng phù hợp với loại tra soát.
- Đối chiếu số tiền còn trong tài khoản và các giao dịch tiếp theo có liên quan.
- Xác định quyền giữ, trả lại hoặc điều chỉnh tiền theo hợp đồng, quy định và thỏa thuận giữa các bên.
- Ghi rõ người phê duyệt và căn cứ trước khi thực hiện bút toán trả/đảo.

Khi người chuyển báo bị lừa, ngân hàng nhận không tự động lấy tiền của người nhận và chuyển trả nếu chưa có căn cứ hoặc quyền xử lý. Ngược lại, nếu có yêu cầu phong tỏa/thu hồi hợp lệ của cơ quan hoặc cơ chế thanh toán áp dụng, phải xử lý theo đúng phạm vi và thời hạn.

## 12. Phân biệt yêu cầu hoàn trả, tra soát và đảo giao dịch

| Nghiệp vụ | Ý nghĩa | Tác động số dư |
|---|---|---|
| Tra soát | Yêu cầu xác minh thông tin/trạng thái giao dịch. | Không tự động thay đổi số dư. |
| Đề nghị hoàn trả | Bên chuyển hoặc khách hàng đề nghị trả lại tiền. | Chỉ thay đổi số dư khi có căn cứ và giao dịch hoàn trả được thực hiện. |
| Giữ tiền | Hạn chế quyền sử dụng một khoản tiền trong thời gian rà soát hoặc theo lệnh có thẩm quyền. | Giảm số dư khả dụng, thường không giảm số dư sổ cái. |
| Trả giao dịch đang clearing | Ngân hàng xử lý khoản tiền chưa hoàn tất theo quy tắc thanh toán. | Có thể không phát sinh ghi Có cuối cùng cho khách hàng; xử lý tại tài khoản clearing. |
| Đảo giao dịch đã ghi sổ | Hủy/điều chỉnh bút toán gốc theo căn cứ hợp lệ. | Ghi bút toán đảo liên kết giao dịch gốc; thay đổi số dư sổ cái. |
| Chuyển tiền trả lại độc lập | Tạo giao dịch thanh toán mới để hoàn trả. | Ghi Nợ tài khoản người trả và ghi Có tài khoản bên nhận theo giao dịch mới. |

Không dùng lệnh chuyển tiền trả lại thay cho bút toán đảo nếu bản chất là điều chỉnh giao dịch gốc. Không đảo một khoản ghi Có chỉ vì có khiếu nại chưa được xác minh.

## 13. Phạm vi giữ tiền và thời hạn rà soát

Hồ sơ giữ tiền phải ghi:

- Mã tài khoản và mã giao dịch liên quan.
- Số tiền giữ cụ thể và đồng tiền.
- Căn cứ hợp đồng, quy định, yêu cầu có thẩm quyền hoặc chính sách được phép.
- Phạm vi: giữ một khoản, hạn chế một loại giao dịch hay phong tỏa tài khoản.
- Thời điểm bắt đầu và thời điểm phải rà soát lại.
- Người phê duyệt, người thực hiện và đơn vị chịu trách nhiệm.
- Điều kiện giải tỏa, gia hạn hoặc chuyển sang biện pháp khác.
- Cách xử lý lãi, phí và giao dịch phát sinh trong thời gian giữ.

Không để trạng thái hold vô thời hạn chỉ vì hồ sơ chưa có người xử lý. Nếu hết thời hạn mà chưa có căn cứ tiếp tục, phải đánh giá và ra quyết định theo quy trình. Nếu có yêu cầu của cơ quan có thẩm quyền, thời hạn và điều kiện xử lý theo yêu cầu đó.

## 14. Quyết định cho phép, hạn chế hoặc từ chối

| Kết quả | Khi áp dụng | Hành động |
|---|---|---|
| Cho phép giao dịch | Xác minh đủ, không có hạn chế còn hiệu lực và số dư đủ. | Thực hiện lệnh; ghi nhận kết quả và đóng cảnh báo nếu đủ điều kiện. |
| Cho phép một phần | Chỉ một phần số dư không bị giữ và giao dịch có thể chia theo quy tắc. | Thực hiện phần được phép, thông báo phần còn lại chưa thực hiện. |
| Giữ chờ | Chưa đủ thông tin hoặc cần xác minh nguồn tiền/quyền giao dịch. | Giữ trạng thái pending trong thời hạn và theo dõi hồ sơ. |
| Từ chối | Không đáp ứng xác thực, số dư, quyền hoặc điều kiện giao dịch. | Không ghi Nợ; giải phóng giữ chỗ nếu không còn lý do duy trì. |
| Hạn chế tài khoản | Có căn cứ áp dụng biện pháp hạn chế theo phạm vi xác định. | Cập nhật restriction và chặn đúng loại giao dịch bị ảnh hưởng. |
| Trả/đảo khoản tiền | Có căn cứ thanh toán, điều chỉnh hoặc yêu cầu hợp lệ. | Ghi nhận giao dịch trả/đảo, liên kết giao dịch gốc và đối soát. |
| Chuyển xử lý chuyên trách | Có dấu hiệu cần điều tra gian lận, tuân thủ hoặc pháp lý. | Bảo toàn chứng cứ, chuyển hồ sơ và tuân thủ quy định báo cáo. |

Một cảnh báo có thể được đóng mà không hạn chế tài khoản nếu kiểm tra chứng minh giao dịch phù hợp. Một tài khoản có thể bị hạn chế một loại giao dịch dù chưa có kết luận gian lận, nếu có căn cứ quản trị rủi ro và quyền áp dụng phù hợp.

## 15. Phân cấp phê duyệt

Quyền xử lý nên phân biệt theo loại quyết định và mức tác động:

| Vai trò | Quyền/trách nhiệm |
|---|---|
| Hệ thống giám sát | Tạo cảnh báo, gắn giao dịch và thông tin tín hiệu; không tự kết luận gian lận. |
| Chuyên viên kiểm soát giao dịch | Kiểm tra hồ sơ, trạng thái tiền và yêu cầu; đề xuất cho phép/giữ/từ chối trong phạm vi được giao. |
| Quản lý vận hành/rủi ro | Phê duyệt hạn chế theo hạn mức và chính sách; xem xét gia hạn/giải tỏa. |
| Đơn vị điều tra gian lận | Đánh giá bằng chứng, liên kết giao dịch và kết luận theo quy trình. |
| Tuân thủ/pháp chế | Xử lý yêu cầu pháp lý, nghĩa vụ báo cáo, phong tỏa và cung cấp thông tin. |
| Người có thẩm quyền | Phê duyệt ngoại lệ, phong tỏa/giải tỏa hoặc trả tiền theo cấp được quy định. |

Người tạo cảnh báo không nên tự phê duyệt việc giải tỏa hoặc trả tiền nếu quyết định vượt quyền của mình. Lệnh có tác động lớn đến số dư hoặc quyền khách hàng cần lưu người lập, người kiểm soát, người phê duyệt và thời điểm.

## 16. Bút toán khi nhận tiền vào

Giả định ngân hàng nhận một khoản chuyển tiền 15 triệu VND đã hoàn tất thanh toán và ghi Có tài khoản khách hàng:

| Bút toán khái quát | Nợ | Có |
|---|---:|---:|
| Nhận tiền qua tài khoản thanh toán/clearing | Tiền tại ngân hàng chuyển/Nostro hoặc tài khoản clearing: 15.000.000 | — |
| Ghi Có tài khoản khách hàng | — | Tiền gửi khách hàng: 15.000.000 |

Tài khoản đối ứng thực tế phụ thuộc kênh thanh toán và hệ thống tài khoản của ngân hàng. Nếu khoản tiền mới chỉ pending, không ghi Có tiền gửi khách hàng khả dụng như giao dịch đã hoàn tất.

## 17. Bút toán khi giữ một khoản tiền để rà soát

Nếu 45 triệu VND đã ghi Có vào tài khoản và sau đó có căn cứ giữ đúng khoản này:

- Số dư sổ cái vẫn là 57 triệu VND.
- Số tiền bị giữ là 45 triệu VND.
- Các khoản giữ chỗ khác là 3 triệu VND.
- Số dư khả dụng còn 9 triệu VND.

Hold thường được quản lý bằng trạng thái hạn chế/ghi nhớ số tiền trên tài khoản hoặc sổ phụ kiểm soát; không tự tạo bút toán Nợ tiền gửi khách hàng và Có doanh thu/thu nhập chỉ vì giữ tiền. Nếu hệ thống có tài khoản kế toán kiểm soát riêng, phải ghi theo chính sách kế toán được phê duyệt và bảo đảm không làm giảm tiền gửi khách hàng sai bản chất.

Khi giải tỏa hold 45 triệu VND, số dư sổ cái vẫn 57 triệu VND; số dư khả dụng tăng từ 9 triệu lên 54 triệu VND nếu các khoản giữ chỗ 2 triệu và 1 triệu vẫn còn. Giải tỏa hold không tạo thêm tiền mới.

## 18. Bút toán khi trả lại hoặc đảo khoản tiền

Nếu có căn cứ hợp lệ để trả lại toàn bộ khoản tiền 45 triệu VND đã ghi Có:

| Bút toán khái quát | Nợ | Có |
|---|---:|---:|
| Ghi Nợ tài khoản tiền gửi khách hàng | Tiền gửi khách hàng: 45.000.000 | — |
| Trả tiền qua clearing/Nostro | — | Tiền tại ngân hàng chuyển/Nostro hoặc tài khoản clearing: 45.000.000 |

Nếu là đảo bút toán gốc, phải tham chiếu mã giao dịch ghi Có ban đầu và dùng cặp bút toán đảo phù hợp với kênh thanh toán. Nếu là lệnh chuyển tiền trả lại độc lập, phải có mã lệnh trả riêng và kiểm tra số dư khả dụng/quyền ghi Nợ.

Nếu khách hàng đã sử dụng một phần tiền và số dư không đủ, không tự tạo số dư âm hoặc ghi Nợ vượt quyền. Phải xác định căn cứ truy đòi, nghĩa vụ hoàn trả và phê duyệt theo hợp đồng/quy định. Khi khoản tiền chưa hoàn tất clearing, xử lý trả lại trong clearing theo quy tắc; không ghi Nợ tài khoản khách hàng nếu khoản tiền chưa từng được ghi Có.

## 19. Tác động đến số dư và trạng thái tài khoản

Với số dư đầu kỳ 12 triệu VND, ba khoản tiền vào tổng 45 triệu VND, hai khoản giữ chỗ khác tổng 3 triệu VND:

| Sự kiện | Số dư sổ cái | Hold rủi ro | Số dư khả dụng |
|---|---:|---:|---:|
| Trước tiền vào | 12.000.000 | 0 | 9.000.000 |
| Sau CR-701/702/703 | 57.000.000 | 0 | 54.000.000 |
| Giữ 45 triệu để rà soát | 57.000.000 | 45.000.000 | 9.000.000 |
| Giải tỏa hold | 57.000.000 | 0 | 54.000.000 |
| Trả lại đủ 45 triệu theo căn cứ hợp lệ | 12.000.000 | 0 | 9.000.000 |

Số dư khả dụng ở bảng đã trừ khoản giữ chỗ trước đó 2 triệu và lệnh Nợ 1 triệu. Khi trả lại tiền, phải tính lại số dư và các khoản giữ chỗ theo trạng thái thực tế, không dùng lại snapshot cũ.

## 20. Yêu cầu của chủ tài khoản xin giải tỏa hạn chế

Khi khách hàng đề nghị giải tỏa, cần:

- Xác minh danh tính và quyền yêu cầu.
- Xác định hold/hạn chế nào đang áp dụng, số tiền và giao dịch liên quan.
- Kiểm tra hồ sơ đã được xử lý đến đâu và còn yêu cầu tra soát nào chưa hoàn tất.
- Thu thập chứng từ chứng minh nguồn tiền/mục đích giao dịch nếu phù hợp.
- Kiểm tra có yêu cầu của cơ quan có thẩm quyền hoặc lệnh hạn chế khác không.
- Lấy phê duyệt giải tỏa đúng cấp.
- Cập nhật trạng thái, thời điểm hiệu lực và số dư khả dụng.
- Thông báo kết quả trong phạm vi không tiết lộ thông tin điều tra hoặc dữ liệu của bên khác.

Nếu hold chỉ áp dụng cho một khoản tiền và hồ sơ đã xác minh không còn căn cứ, giải tỏa đúng số tiền đó. Không cần giữ toàn bộ tài khoản nếu không có căn cứ khác. Nếu vẫn còn lệnh phong tỏa độc lập, việc giải tỏa một hold không làm mất hiệu lực lệnh còn lại.

## 21. Phân biệt retry với hai khoản tiền vào độc lập

Tài khoản nhận có thể nhận nhiều thông báo cho cùng một giao dịch hoặc nhiều khoản tiền hợp lệ riêng biệt. Phải phân biệt theo định danh và nghĩa vụ gốc:

| Tiêu chí | Retry/thông báo lặp cùng khoản tiền vào | Hai khoản tiền vào độc lập |
|---|---|---|
| Mã giao dịch gốc | Cùng mã tham chiếu/end-to-end ID hoặc khóa giao dịch gốc. | Hai mã giao dịch gốc riêng. |
| Chỉ thị thanh toán | Một chỉ thị từ ngân hàng chuyển được gửi lại/thông báo lại. | Hai chỉ thị thanh toán riêng. |
| Số tiền thực nhận | Một lần tiền thực nhận. | Có hai lần tiền thực nhận riêng. |
| Ghi Có tài khoản | Tối đa một lần cho cùng giao dịch gốc. | Mỗi giao dịch ghi Có một lần nếu hợp lệ. |
| Hồ sơ tra soát | Liên kết về cùng giao dịch gốc. | Có thể có hồ sơ riêng cho từng giao dịch. |
| Tác động hold | Không nhân đôi hold chỉ vì nhận thông báo lặp. | Đánh giá riêng từng khoản; có thể giữ cả hai nếu có căn cứ. |

Ví dụ CR-701 15 triệu VND đã ghi Có thành công. Thông báo CR-701 được gửi lại do timeout không được tạo thêm 15 triệu VND trong sổ cái. CR-702 là khoản tiền khác có mã giao dịch gốc riêng, dù cùng số tiền 15 triệu VND và cùng tài khoản nhận, phải được ghi nhận độc lập.

Không dùng riêng cặp thông tin “cùng tài khoản nhận + cùng số tiền” để kết luận trùng. Cần đối chiếu mã giao dịch gốc, ngân hàng gửi, tài khoản nguồn, thời điểm, nội dung và xác nhận thanh toán.

## 22. Phân biệt hai lệnh chuyển tiền hợp lệ cùng ghi Nợ một tài khoản

Ngân hàng cũng phải tránh nhầm hai yêu cầu chuyển tiền độc lập với retry:

| Tiêu chí | Retry cùng lệnh chuyển ra | Hai lệnh chuyển ra độc lập |
|---|---|---|
| Mã chỉ thị gốc | Cùng mã lệnh và cùng nghĩa vụ thanh toán. | Hai mã chỉ thị riêng. |
| Người thụ hưởng | Thường trùng nhưng phải kiểm tra toàn bộ khóa nghiệp vụ. | Có thể giống hoặc khác. |
| Chứng từ/mục đích | Một chứng từ hoặc nghĩa vụ được gửi lại. | Hai hóa đơn/đơn hàng/nghĩa vụ riêng. |
| Phê duyệt | Trả trạng thái của lệnh gốc. | Mỗi lệnh có phê duyệt phù hợp. |
| Ghi Nợ | Tối đa một lần cho lệnh gốc. | Ghi Nợ riêng nếu tổng số tiền khả dụng và hạn mức cho phép. |

Ví dụ tài khoản có 20 triệu VND khả dụng không bị giữ:

| Lệnh | Mục đích | Số tiền |
|---|---|---:|
| OUT-801 | Thanh toán hóa đơn A đã xác minh | 6.000.000 VND |
| OUT-802 | Thanh toán hóa đơn B đã xác minh | 5.000.000 VND |

Hai lệnh có chứng từ và phê duyệt riêng, không thuộc phạm vi hold rủi ro và tổng 11 triệu VND nằm trong số dư khả dụng. Ngân hàng có thể ghi Nợ hai lần, số dư khả dụng còn 9 triệu VND. Nếu OUT-801 bị gửi lại sau timeout, phải tra cứu lệnh gốc và không ghi Nợ thêm 6 triệu VND.

Nếu hold rủi ro bao phủ toàn bộ số tiền hoặc toàn tài khoản, cả hai lệnh phải được đánh giá theo phạm vi hạn chế. Nếu hold chỉ áp dụng 45 triệu VND của khoản tiền vào, hai lệnh có thể chỉ sử dụng phần khả dụng còn lại nếu chính sách, lệnh hạn chế và quyền giao dịch cho phép.

## 23. Xử lý khiếu nại chủ tài khoản là nạn nhân

Chủ tài khoản nhận có thể là người bị chiếm quyền truy cập, bị dụ mở tài khoản hoặc bị sử dụng tài khoản trái ý muốn. Khi khách hàng phản ánh:

- Xác minh khách hàng qua kênh độc lập và ghi nhận thời điểm phát hiện.
- Kiểm tra lịch sử đăng nhập, thay đổi thiết bị, số điện thoại, người thụ hưởng và lệnh giao dịch.
- Xác định giao dịch khách hàng nhận biết/không nhận biết.
- Tạm dừng phương thức truy cập có nguy cơ nếu đủ căn cứ và thẩm quyền.
- Kiểm tra các khoản tiền vào, lệnh chuyển ra và yêu cầu tra soát liên quan.
- Bảo toàn nhật ký và chứng từ theo chính sách lưu trữ.
- Thông báo biện pháp bảo vệ và cách khách hàng tiếp tục xác minh.
- Phân biệt tài khoản bị chiếm quyền với tài khoản cố ý tham gia gian lận; không kết luận trước khi có bằng chứng.

Nếu khách hàng yêu cầu chuyển toàn bộ tiền sang tài khoản mới để “an toàn”, phải xác minh quyền sở hữu tài khoản mới và kiểm tra xem lệnh có làm chuyển tiếp khoản tiền đang bị giữ hoặc đang tra soát hay không.

## 24. Xử lý yêu cầu từ ngân hàng chuyển và bên thứ ba

Yêu cầu từ ngân hàng chuyển, người gửi tiền, đơn vị trung gian hoặc cơ quan có thẩm quyền có căn cứ và phạm vi khác nhau. Hồ sơ cần ghi:

- Đơn vị gửi yêu cầu và tư cách yêu cầu.
- Mã giao dịch gốc và thông tin xác định khoản tiền.
- Loại yêu cầu: tra soát, đề nghị thu hồi, cảnh báo gian lận, phong tỏa hoặc yêu cầu pháp lý.
- Căn cứ và thời hạn phản hồi.
- Số tiền và phạm vi tài khoản bị ảnh hưởng.
- Quyết định của ngân hàng nhận và cấp phê duyệt.
- Thông tin được phép phản hồi cho bên yêu cầu.

Không cung cấp dữ liệu khách hàng vượt phạm vi được phép. Không tự động thực hiện yêu cầu thu hồi chỉ vì một bên gửi email hoặc điện thoại; phải xác minh kênh, thẩm quyền và quy tắc thanh toán.

## 25. Xử lý khi khoản tiền vào đã được chuyển tiếp

Nếu tiền đã được chuyển ra trước khi ngân hàng nhận cảnh báo:

- Tra cứu thời điểm ghi Có, thời điểm số dư trở nên khả dụng và thời điểm nhận lệnh chuyển ra.
- Xác định lệnh chuyển ra đã được chấp nhận, giữ chỗ, ghi Nợ hay đã thanh toán cuối cùng.
- Nếu lệnh chưa hoàn tất, xử lý dừng/giữ theo quyền và quy tắc áp dụng.
- Nếu lệnh đã hoàn tất, mở tra soát với ngân hàng nhận tiếp theo theo quy trình.
- Không ghi Nợ ngược tài khoản khách hàng chỉ vì tiền đã đi; cần căn cứ thu hồi/đảo hoặc nghĩa vụ hoàn trả.
- Lưu chuỗi tài khoản và giao dịch liên quan trong hồ sơ điều tra theo quyền truy cập.
- Cập nhật số tiền còn lại trong tài khoản và số tiền đã chuyển tiếp.

Ngân hàng nhận tiền không được khẳng định có thể thu hồi chắc chắn tiền đã chuyển sang ngân hàng khác. Kết quả phụ thuộc trạng thái thanh toán, số dư, quy tắc thu hồi và phản hồi của ngân hàng liên quan.

## 26. Quản lý trạng thái hồ sơ rủi ro

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Mới phát hiện | Có tín hiệu từ hệ thống hoặc yêu cầu bên ngoài. | Tạo hồ sơ và liên kết giao dịch. |
| Đang xác minh | Chuyên viên đang kiểm tra khách hàng, nguồn tiền và lệnh. | Thu thập chứng từ, tra soát và đánh giá phạm vi. |
| Đang giữ tiền | Một số tiền hoặc tài khoản bị hạn chế theo căn cứ. | Theo dõi số tiền, thời hạn và điều kiện giải tỏa. |
| Chờ khách hàng/bên liên quan | Đang chờ thông tin hoặc phản hồi. | Theo dõi hạn phản hồi; không để pending không thời hạn. |
| Cho phép giao dịch | Không còn căn cứ hạn chế đối với giao dịch được xét. | Thực hiện lệnh và lưu kết quả. |
| Từ chối giao dịch | Lệnh không đáp ứng điều kiện hoặc thuộc phạm vi hạn chế. | Không ghi Nợ; thông báo theo quy định. |
| Đã giải tỏa | Hold/hạn chế cụ thể đã được gỡ. | Cập nhật số dư khả dụng và thông báo phù hợp. |
| Đã trả/đảo tiền | Giao dịch trả/đảo hoàn tất. | Đối chiếu bút toán và mã giao dịch gốc. |
| Đóng hồ sơ | Đã có kết luận và các hành động cần thiết hoàn tất. | Lưu bằng chứng, kết quả và lý do đóng. |
| Chuyển pháp lý/tuân thủ | Có yêu cầu hoặc nghĩa vụ xử lý chuyên trách. | Theo dõi theo quy trình và quyền truy cập riêng. |

Mỗi lần chuyển trạng thái phải lưu người thực hiện, thời điểm, lý do, dữ liệu tham chiếu, người phê duyệt và số tiền bị ảnh hưởng. Không đóng hồ sơ chỉ vì cảnh báo đã hết thời gian hiển thị nếu giao dịch hoặc yêu cầu tra soát vẫn chưa được xử lý.

## 27. Xử lý timeout và kết quả giao dịch chưa rõ

Timeout có thể xảy ra khi nhận tiền, áp dụng hold, xử lý lệnh chuyển ra, gửi yêu cầu thu hồi hoặc giải tỏa. Timeout không có nghĩa nghiệp vụ đã thất bại.

Khi chưa rõ kết quả, cần tra cứu theo mã gốc:

1. Mã giao dịch nhận tiền hoặc mã lệnh chuyển ra.
2. Tài khoản nguồn, tài khoản nhận, số tiền, đồng tiền và ngày giá trị.
3. Trạng thái clearing, ghi Có/Nợ và giữ chỗ.
4. Mã hold/restriction và số tiền đang bị giữ.
5. Trạng thái phê duyệt và người ra quyết định.
6. Sao kê tài khoản và bút toán liên quan.
7. Mã tra soát/thu hồi và phản hồi từ ngân hàng đối tác.
8. Giao dịch trả/đảo đã hoàn tất hay mới được tạo lệnh.

Nếu giao dịch đã thành công, trả trạng thái gốc và không ghi nhận lần hai. Nếu chưa thực hiện và xác nhận thất bại, xử lý theo quy tắc để thử lại. Nếu chưa rõ, giữ trạng thái pending, không tạo lệnh mới cùng nghĩa vụ, không nhân đôi hold và không giải tỏa khi chưa xác định trạng thái.

## 28. Tải cao, độ trễ và tính đúng của số dư

Trong thời điểm có nhiều cảnh báo hoặc sự cố lừa đảo diện rộng, hàng nghìn khoản tiền vào và yêu cầu chuyển ra có thể đồng thời cần rà soát. Ngân hàng cần đặt SLA theo từng công đoạn:

- Thời gian nhận và phân loại cảnh báo.
- Thời gian đối chiếu hồ sơ khách hàng và trạng thái giao dịch.
- Thời gian áp dụng hold sau khi có căn cứ/phê duyệt.
- Thời gian xác minh yêu cầu chuyển tiền hoặc rút tiền.
- Thời gian phản hồi tra soát và yêu cầu từ ngân hàng đối tác.
- Thời gian giải tỏa khi đã có quyết định.
- Thời gian đối soát các giao dịch pending/timeout.

Đơn vị nghiệp vụ có thể đặt mục tiêu tham khảo cho cảnh báo tự động: p95 được tạo hồ sơ trong 2 giây và p99 trong 10 giây từ khi nhận sự kiện; hold được áp dụng trong 1 giây sau khi quyết định hợp lệ được phê duyệt. Đây là SLA minh họa để phê duyệt theo năng lực và kênh, không phải chuẩn chung. Điều tra thủ công và phản hồi ngân hàng đối tác phải có SLA riêng.

Yêu cầu tính đúng:

- Không cho giao dịch sử dụng khoản tiền đã bị giữ.
- Không giữ nhiều lần cùng một khoản tiền chỉ vì thông báo cảnh báo lặp.
- Không ghi Có hai lần cho một khoản tiền vào bị gửi lại.
- Hai khoản tiền vào độc lập được ghi nhận riêng nếu có mã giao dịch gốc riêng và đã hoàn tất thanh toán.
- Hai lệnh chuyển ra độc lập được thực hiện riêng nếu hợp lệ, đủ số dư và không thuộc phạm vi hạn chế.
- Retry cùng lệnh không ghi Nợ lần hai.
- Tổng số tiền bị giữ không vượt số tiền có thể giữ theo căn cứ và số dư liên quan.
- Hold không tự làm giảm số dư sổ cái nếu chưa có nghiệp vụ trả/đảo.
- Khi giải tỏa, số dư khả dụng tăng đúng số tiền hold được gỡ, sau khi tính các hạn chế khác.
- Giao dịch đồng thời không được sử dụng trùng cùng một phần số dư khả dụng.
- Mọi quyết định giữ, trả, đảo, từ chối và giải tỏa phải có căn cứ, thẩm quyền và dấu vết.

## 29. Đối soát cuối ngày

Đối soát cần kết nối dữ liệu giao dịch, tài khoản và hồ sơ rủi ro:

- Số dư sổ cái và số dư khả dụng đầu/cuối ngày.
- Các khoản tiền vào theo mã giao dịch gốc và trạng thái clearing.
- Các khoản đã ghi Có, đang pending, bị giữ hoặc bị trả/đảo.
- Tổng hold theo từng giao dịch và tổng hold theo tài khoản.
- Các lệnh chuyển ra/rút tiền, trạng thái chấp nhận, giữ chỗ, ghi Nợ và thanh toán.
- Yêu cầu tra soát từ người chuyển, ngân hàng chuyển và khách hàng nhận.
- Các yêu cầu thu hồi, trả tiền, đảo và bằng chứng phê duyệt.
- Trạng thái hạn chế tài khoản, thời hạn rà soát và quyết định giải tỏa.
- Cảnh báo được đóng, chuyển điều tra hoặc xác nhận rủi ro.
- Khiếu nại của khách hàng và thông báo đã gửi.
- Các giao dịch retry, timeout, pending và sai lệch chưa xử lý.

Với tình huống Nguyễn An:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư đầu kỳ | 12.000.000 VND |
| Ba khoản tiền vào đã ghi Có | 45.000.000 VND |
| Số dư sổ cái sau ghi Có | 57.000.000 VND |
| Khoản giữ chỗ trước đó | 2.000.000 VND |
| Lệnh Nợ đã giữ chỗ | 1.000.000 VND |
| Hold rủi ro được phê duyệt | 45.000.000 VND |
| Số dư khả dụng sau hold | 9.000.000 VND |

Tổng tiền giữ chỗ và hold là 48 triệu VND; số dư khả dụng 9 triệu VND cộng 48 triệu VND bị hạn chế bằng số dư sổ cái 57 triệu VND. Nếu thông báo CR-701 được gửi lại, số dư sổ cái vẫn 57 triệu VND, không tăng thành 72 triệu VND. Nếu CR-702 là giao dịch độc lập đã hoàn tất, khoản 15 triệu VND của CR-702 phải được ghi Có riêng.

Nếu hold được giải tỏa, số dư sổ cái vẫn 57 triệu VND và số dư khả dụng tăng lên 54 triệu VND, giả định hai khoản giữ chỗ cũ vẫn còn. Nếu trả lại 45 triệu VND theo căn cứ hợp lệ, số dư sổ cái giảm còn 12 triệu VND và số dư khả dụng còn 9 triệu VND sau khi tính các khoản giữ chỗ.

## 30. Ngoại lệ nghiệp vụ

| Tình huống | Cách xử lý |
|---|---|
| Cảnh báo do khách hàng có hoạt động kinh doanh mới | Yêu cầu chứng từ/hồ sơ phù hợp; đánh giá lại hồ sơ, không tự kết luận gian lận. |
| Tiền vào chưa hoàn tất clearing | Không ghi nhận là số dư khả dụng; theo dõi trạng thái pending. |
| Tiền đã ghi Có và có căn cứ giữ riêng một khoản | Giữ đúng số tiền/phạm vi, cập nhật available balance và thời hạn rà soát. |
| Chỉ có khiếu nại từ người chuyển | Mở tra soát; không tự động đảo tiền nếu chưa có căn cứ. |
| Có yêu cầu phong tỏa hợp lệ | Áp dụng đúng tài khoản, số tiền, phạm vi và thời hạn trong yêu cầu. |
| Khách hàng báo bị chiếm quyền truy cập | Xác minh độc lập, bảo vệ kênh và kiểm tra các lệnh chưa hoàn tất. |
| Khách hàng yêu cầu chuyển toàn bộ tiền sang tài khoản mới | Xác minh chủ sở hữu tài khoản mới, nguồn tiền và phạm vi hold trước khi xử lý. |
| Tiền đã chuyển tiếp sang ngân hàng khác | Mở tra soát/thu hồi theo quy trình; không khẳng định có thể thu hồi chắc chắn. |
| Một thông báo tiền vào bị gửi lại | Tra cứu mã gốc; không ghi Có lần hai hoặc nhân đôi hold. |
| Hai khoản tiền vào độc lập cùng giá trị | Ghi Có riêng nếu mã gốc và trạng thái thanh toán riêng; đánh giá rủi ro từng khoản. |
| Hai lệnh chuyển ra độc lập cùng tài khoản | Ghi Nợ riêng nếu đủ số dư, quyền và không thuộc phạm vi hạn chế. |
| Retry cùng lệnh chuyển ra | Tra cứu lệnh gốc; không ghi Nợ lần hai. |
| Hold hết thời hạn rà soát | Đánh giá căn cứ gia hạn hoặc giải tỏa theo thẩm quyền; không để hold không thời hạn. |
| Giao dịch đã ghi Nợ nhưng phản hồi timeout | Tra cứu sao kê và mã lệnh gốc; không gửi lại để thử. |
| Khách hàng không đủ số dư để trả lại khoản tiền | Xác định quyền truy đòi và xử lý theo hợp đồng/quy định; không tự tạo số dư âm. |
| Hold và phong tỏa khác cùng áp dụng | Theo dõi từng căn cứ; gỡ một biện pháp không tự gỡ biện pháp còn lại. |

## 31. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Tài khoản cá nhân thường nhận lương, đột ngột nhận ba khoản 15 triệu từ nguồn mới | Tạo cảnh báo kết hợp hồ sơ và lịch sử; không tự kết luận gian lận. |
| Ba khoản CR-701/702/703 đã hoàn tất, mỗi khoản 15 triệu | Ghi Có tổng 45 triệu VND, mỗi khoản có mã tham chiếu riêng. |
| Thông báo CR-701 bị gửi lại | Không ghi Có thêm 15 triệu; trả trạng thái giao dịch gốc. |
| Số dư đầu kỳ 12 triệu và ba khoản tiền vào 45 triệu | Số dư sổ cái sau ghi Có là 57 triệu VND. |
| Có hold 45 triệu, giữ chỗ 2 triệu và lệnh Nợ 1 triệu | Số dư khả dụng còn 9 triệu VND. |
| Chủ tài khoản yêu cầu chuyển 40 triệu trong khi chỉ có 9 triệu khả dụng | Không thực hiện vượt số dư khả dụng; kiểm tra thêm phạm vi hạn chế và quyền giao dịch. |
| Hold 45 triệu được giải tỏa, hai giữ chỗ cũ còn | Số dư sổ cái giữ nguyên 57 triệu; khả dụng tăng lên 54 triệu VND. |
| Có khiếu nại từ người chuyển nhưng chưa có căn cứ đảo | Mở tra soát; không tự động ghi Nợ/đảo khoản tiền đã ghi Có. |
| Có yêu cầu phong tỏa hợp lệ 45 triệu | Giữ đúng phạm vi, lưu căn cứ, người duyệt, thời điểm và thời hạn. |
| Có yêu cầu phong tỏa toàn tài khoản | Áp dụng theo đúng nội dung và thẩm quyền; không chỉ giữ một phần nếu yêu cầu bao phủ toàn bộ. |
| Hai lệnh OUT-801 6 triệu và OUT-802 5 triệu có chứng từ riêng, khả dụng 20 triệu | Ghi Nợ hai lần, tổng 11 triệu, còn 9 triệu nếu không có hạn chế khác. |
| OUT-801 bị gửi lại sau timeout | Tra cứu mã gốc; không ghi Nợ thêm 6 triệu. |
| Tiền vào mới chỉ pending | Không cộng vào số dư khả dụng và không coi đã ghi Có cuối cùng. |
| Giao dịch đã được ghi Có nhưng bị giữ | Sổ cái không giảm do hold; available balance giảm đúng số tiền bị giữ. |
| Trả lại 45 triệu có căn cứ hợp lệ | Ghi Nợ tiền gửi và Có clearing/Nostro hoặc bút toán đảo liên kết; cập nhật số dư. |
| Tiền đã chuyển tiếp trước khi có cảnh báo | Tra cứu lệnh, mở quy trình thu hồi/tra soát; không tự ghi Nợ ngược nếu thiếu căn cứ. |
| Hai hold cùng tham chiếu một giao dịch gốc | Không cộng trùng số tiền giữ; tổng hold không vượt số tiền được phép. |
| Đối soát cuối ngày | Tổng ghi Có, hold, lệnh ra, trả/đảo, số dư và hồ sơ rủi ro khớp hoặc có sai lệch truy nguyên được. |

Xử lý tài khoản nhận tiền có dấu hiệu rủi ro đúng khi ngân hàng phân biệt được cảnh báo với kết luận, xác định đúng trạng thái tiền vào, áp dụng hạn chế đúng số tiền và căn cứ, xác minh quyền của người yêu cầu, và ghi nhận đầy đủ bút toán cùng biến động số dư. Một khoản tiền bị giữ không đồng nghĩa đã bị đảo; một khiếu nại không tự động cho phép trả tiền; một thông báo lặp không tạo giao dịch mới. Hai khoản tiền vào hoặc hai lệnh chuyển ra độc lập vẫn phải được ghi nhận riêng nếu có nghĩa vụ, mã giao dịch và phê duyệt riêng. Mọi giao dịch chưa rõ kết quả phải được tra cứu theo mã gốc trước khi thử lại và được đối soát cuối ngày.
