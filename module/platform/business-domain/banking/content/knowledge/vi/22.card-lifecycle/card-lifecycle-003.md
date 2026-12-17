# Phát hành thẻ chính, thẻ phụ và quyền sử dụng

Thẻ chính và thẻ phụ có thể cùng truy cập một tài khoản hoặc một hạn mức tín dụng, nhưng quyền sử dụng và trách nhiệm thanh toán không mặc nhiên giống nhau. Thẻ chính được phát hành cho chủ thể đứng tên quan hệ tài khoản/sản phẩm hoặc người được ngân hàng chấp thuận làm chủ thẻ chính. Thẻ phụ được phát hành cho người sử dụng bổ sung theo đề nghị và phạm vi cho phép của chủ thẻ chính hoặc chủ tài khoản. Thẻ phụ là một phương tiện thanh toán có định danh riêng; việc phát hành thẻ phụ không tự tạo một tài khoản tiền gửi hay một hạn mức tín dụng độc lập.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Vòng đời thẻ**. Nội dung tập trung vào hồ sơ phát hành, quan hệ giữa chủ tài khoản và chủ thẻ, quyền của thẻ chính/thẻ phụ, hạn mức dùng chung hoặc phân bổ riêng, tác động giao dịch đến số dư/dư nợ, phê duyệt, khóa/hủy và đối soát. Điều kiện độ tuổi, giấy tờ, trách nhiệm trả nợ, phí, hạn mức và quyền của từng loại thẻ phải theo quy định hiện hành, hợp đồng và chính sách sản phẩm của ngân hàng; ví dụ trong bài là mô hình nghiệp vụ minh họa.

## 1. Phân biệt chủ tài khoản, chủ thẻ chính và chủ thẻ phụ

Trước khi phát hành, ngân hàng phải xác định ai sở hữu hoặc đứng tên quan hệ tài khoản, ai chịu trách nhiệm theo hợp đồng và ai được phép sử dụng thẻ. Một người có thể đồng thời là chủ tài khoản và chủ thẻ chính, nhưng không phải mọi sản phẩm đều có cấu trúc giống nhau.

| Chủ thể | Vai trò | Quyền/nghĩa vụ cần xác định |
|---|---|---|
| Chủ tài khoản | Cá nhân/tổ chức đứng tên tài khoản tiền gửi hoặc tài khoản thanh toán | Quyền đối với tài khoản, chỉ định người được sử dụng và trách nhiệm theo hợp đồng |
| Chủ thẻ chính | Người đứng tên hợp đồng thẻ hoặc chủ thể được ngân hàng cấp thẻ chính | Nhận thẻ chính, quản lý quyền thẻ phụ theo hợp đồng, chịu nghĩa vụ thanh toán theo điều khoản sản phẩm |
| Chủ thẻ phụ | Cá nhân được cấp thẻ phụ để sử dụng trong phạm vi được phép | Sử dụng thẻ theo hạn mức/quyền được giao; không mặc nhiên có quyền sở hữu tài khoản hoặc quyền thay đổi hợp đồng |
| Người được ủy quyền của tổ chức | Người được doanh nghiệp chỉ định lập/duyệt yêu cầu thẻ | Chỉ thực hiện các thao tác trong phạm vi ủy quyền và ma trận phê duyệt |
| Người trả nợ/thanh toán | Chủ thể có nghĩa vụ thanh toán dư nợ hoặc số tiền giao dịch theo hợp đồng | Có thể là chủ thẻ chính, chủ tài khoản hoặc tổ chức theo thỏa thuận |

Thẻ phụ có tên và định danh riêng để ngân hàng nhận biết người sử dụng, nhưng khoản chi thường được hạch toán vào tài khoản hoặc hợp đồng thẻ liên kết. Trách nhiệm trả nợ, nhận sao kê, quyền tra soát và quyền yêu cầu thay đổi hạn mức phải căn cứ hợp đồng. Không suy ra chủ thẻ phụ là người vay độc lập chỉ vì tên của họ được in trên thẻ.

### Thẻ chính không đồng nghĩa với quyền sở hữu mọi tài khoản liên kết

Một chủ thẻ có thể có nhiều thẻ hoặc nhiều tài khoản thanh toán. Ngược lại, một tài khoản doanh nghiệp có thể cấp nhiều thẻ cho nhân viên theo ủy quyền. Hồ sơ phải xác định rõ:

- Tài khoản nào được dùng để ghi Nợ giao dịch thẻ ghi nợ.
- Hợp đồng tín dụng/tài khoản thẻ nào chịu dư nợ thẻ tín dụng.
- Chủ thể nào được quyền yêu cầu phát hành, khóa, cấp lại hoặc hủy thẻ phụ.
- Chủ thể nào được xem giao dịch và sao kê của từng thẻ.
- Chủ thể nào chịu trách nhiệm thanh toán và giải quyết tranh chấp.

## 2. Phân biệt thẻ ghi nợ, thẻ tín dụng và thẻ trả trước

Quyền sử dụng thẻ phụ phải được hiểu trong mô hình sản phẩm cụ thể. Cùng một yêu cầu phát hành thẻ phụ nhưng tác động số dư khác nhau giữa thẻ ghi nợ, thẻ tín dụng và thẻ trả trước.

| Loại thẻ | Nguồn tiền khi thanh toán | Tác động chính | Cấu hình thẻ phụ thường gặp |
|---|---|---|---|
| Thẻ ghi nợ | Số dư khả dụng của tài khoản tiền gửi liên kết | Giữ tiền khi cấp phép; ghi Nợ tài khoản khi giao dịch được quyết toán | Nhiều thẻ truy cập cùng tài khoản; có thể đặt hạn mức theo từng thẻ |
| Thẻ tín dụng | Hạn mức tín dụng được ngân hàng cấp | Tăng dư nợ phải trả khi giao dịch được ghi sổ; giảm hạn mức khả dụng | Thẻ phụ dùng chung hạn mức của hợp đồng thẻ hoặc được cấp tiểu hạn mức |
| Thẻ trả trước | Số dư đã nạp vào thẻ/tài khoản trả trước | Giảm số dư khả dụng trả trước khi giao dịch được ghi sổ | Có thể dùng chung số dư trả trước hoặc được phân bổ số dư riêng theo sản phẩm |

Không áp dụng công thức hạn mức tín dụng cho thẻ ghi nợ. Không coi tiền trong tài khoản tiền gửi là hạn mức tín dụng. Với thẻ trả trước, ngân hàng phải xác định số dư được dùng chung hay được phân bổ riêng cho từng thẻ phụ.

## 3. Cấu trúc quan hệ thẻ chính và thẻ phụ

Một hồ sơ phát hành nên thể hiện mối liên kết từ chủ thể đến tài khoản/hợp đồng, rồi đến từng thẻ. Cấu trúc này giúp ngân hàng biết giao dịch của thẻ nào tác động đến số dư hoặc dư nợ nào.

| Đối tượng | Thuộc tính nghiệp vụ chính | Quan hệ |
|---|---|---|
| Khách hàng | CIF, định danh, trạng thái KYC, thông tin liên hệ | Có thể đứng tên nhiều tài khoản/hợp đồng |
| Tài khoản thanh toán | Số tài khoản, loại tiền, chủ tài khoản, trạng thái, số dư | Là nguồn tiền của thẻ ghi nợ |
| Hợp đồng thẻ tín dụng | Chủ hợp đồng, hạn mức tổng, dư nợ, kỳ sao kê, ngày đến hạn | Là nguồn hạn mức của thẻ tín dụng chính/phụ |
| Thẻ chính | PAN/token tham chiếu, chủ thẻ, sản phẩm, trạng thái, hạn mức | Gắn với tài khoản hoặc hợp đồng thẻ |
| Thẻ phụ | PAN/token tham chiếu, chủ thẻ phụ, thẻ chính liên kết, quyền và tiểu hạn mức | Dùng theo phạm vi được cấp từ quan hệ gốc |
| Hồ sơ ủy quyền | Người ủy quyền, người được ủy quyền, phạm vi, hiệu lực | Căn cứ yêu cầu phát hành và quản lý thẻ phụ |
| Quyền sử dụng | Kênh, loại giao dịch, quốc gia, hạn mức, thời hạn | Giới hạn cách thẻ được dùng |

Một chủ thẻ chính có thể có nhiều thẻ phụ. Mỗi thẻ phụ phải được nhận diện riêng để khóa, mở, tra soát, giới hạn chi tiêu và đối soát giao dịch. Không dùng chung một mã thẻ hoặc một định danh giao dịch cho tất cả thẻ trong cùng tài khoản.

### Ví dụ quan hệ

Doanh nghiệp ABC đứng tên tài khoản thanh toán TK-ABC và được cấp thẻ ghi nợ doanh nghiệp. Doanh nghiệp ủy quyền cho hai nhân viên sử dụng thẻ phụ:

- Thẻ chính: do người đại diện/đầu mối được ngân hàng chấp thuận đứng tên.
- Thẻ phụ 01: cấp cho nhân viên mua vật tư, hạn mức 20.000.000 VND/ngày.
- Thẻ phụ 02: cấp cho nhân viên đi công tác, hạn mức 10.000.000 VND/ngày.
- Cả hai thẻ cùng ghi Nợ TK-ABC; mỗi giao dịch vẫn lưu mã thẻ và người sử dụng riêng.

Nhân viên không trở thành chủ sở hữu TK-ABC chỉ vì được cấp thẻ phụ. Doanh nghiệp có thể giới hạn hoặc thu hồi quyền sử dụng theo ủy quyền và hợp đồng.

## 4. Hồ sơ và điều kiện phát hành thẻ chính

Hồ sơ phát hành thẻ chính phải chứng minh danh tính, tư cách khách hàng, quyền yêu cầu sản phẩm và sự chấp thuận các điều khoản sử dụng. Bộ hồ sơ cụ thể khác nhau theo khách hàng cá nhân/doanh nghiệp và loại thẻ.

| Nhóm kiểm tra | Hồ sơ/thông tin có thể cần | Mục đích |
|---|---|---|
| Định danh khách hàng | Giấy tờ định danh hợp lệ, thông tin KYC và dữ liệu liên hệ | Xác định đúng chủ thể |
| Tài khoản liên kết | Tài khoản thanh toán hoặc hồ sơ mở tài khoản | Xác định nguồn tiền và quyền sử dụng |
| Hồ sơ tín dụng | Đề nghị cấp thẻ, đánh giá tín dụng, hạn mức được duyệt và điều kiện bảo đảm nếu có | Xác định hạn mức và nghĩa vụ trả nợ |
| Hồ sơ tổ chức | Hồ sơ pháp lý, người đại diện, điều lệ/ủy quyền và danh sách người được chỉ định | Xác định thẩm quyền yêu cầu thẻ |
| Thỏa thuận thẻ | Điều khoản phát hành, phí, lãi, ngày sao kê, trách nhiệm và quyền tra soát | Xác lập quyền/nghĩa vụ |
| Cấu hình sử dụng | Kênh, loại giao dịch, hạn mức, quốc gia, thời hạn | Kiểm soát phạm vi sử dụng |

Ngân hàng cần kiểm tra trạng thái tài khoản và khách hàng. Tài khoản bị đóng, phong tỏa hoặc hạn chế có thể không đủ điều kiện liên kết thẻ hoặc có thể cần phê duyệt ngoại lệ. Với thẻ tín dụng, hạn mức được duyệt phải có hiệu lực trước khi thẻ có thể phát sinh giao dịch.

### Kiểm tra trước khi phát hành

- Khách hàng có đủ điều kiện theo sản phẩm và quy định áp dụng không?
- Người yêu cầu có phải chủ thể hoặc người đại diện được ủy quyền không?
- Tài khoản/hợp đồng liên kết có đúng chủ thể và đúng loại tiền không?
- Sản phẩm cho phép phát hành thẻ chính theo hình thức yêu cầu không?
- Hạn mức và phí đã được phê duyệt/khách hàng chấp thuận chưa?
- Có cảnh báo rủi ro, gian lận, cấm vận hoặc hạn chế phát hành cần xử lý không?
- Thông tin trên thẻ, địa chỉ nhận thẻ và phương thức giao nhận có được xác nhận không?

## 5. Hồ sơ và điều kiện phát hành thẻ phụ

Thẻ phụ cần có yêu cầu hợp lệ từ chủ thể có quyền và thông tin định danh người sử dụng. Thẻ phụ không nên được phát hành chỉ dựa trên việc người đề nghị biết số tài khoản hoặc thông tin thẻ chính.

### Thông tin cần thu thập

| Nhóm | Dữ liệu | Điểm kiểm tra |
|---|---|---|
| Chủ thẻ chính/chủ tài khoản | CIF, hợp đồng, tài khoản, trạng thái và quyền yêu cầu | Có quyền cấp thẻ phụ không? |
| Người sử dụng thẻ phụ | Họ tên, thông tin định danh, ngày sinh/thông tin cần thiết theo sản phẩm | Có đáp ứng điều kiện người sử dụng không? |
| Quan hệ/ủy quyền | Quan hệ gia đình, quan hệ lao động hoặc giấy ủy quyền nếu áp dụng | Có căn cứ để sử dụng thẻ và phạm vi quyền không? |
| Thẻ liên kết | Mã thẻ chính/hợp đồng/tài khoản liên kết | Thẻ phụ được gắn vào đúng quan hệ gốc không? |
| Quyền giao dịch | Mua hàng, rút tiền, trực tuyến, quốc tế, không tiếp xúc, giao dịch định kỳ | Quyền nào được cho phép/cấm? |
| Hạn mức | Theo giao dịch, ngày, tháng, kênh và tiểu hạn mức | Có nằm trong hạn mức tổng và hạn mức được duyệt không? |
| Hiệu lực | Ngày bắt đầu, ngày hết hạn hoặc điều kiện chấm dứt | Khi nào thẻ phụ có thể sử dụng? |
| Chấp thuận | Chủ thẻ chính/chủ tài khoản và người sử dụng phụ theo quy định | Các bên đã chấp thuận điều khoản chưa? |

Điều kiện độ tuổi và giấy tờ của chủ thẻ phụ phụ thuộc loại thẻ, quốc gia, quy định hiện hành và chính sách ngân hàng. Không suy ra mọi người thân đều đủ điều kiện hoặc mọi nhân viên đều được phép dùng thẻ phụ. Ngân hàng phải áp dụng đúng tiêu chí sản phẩm và yêu cầu xác thực.

### Phân biệt quyền yêu cầu và quyền sử dụng

Chủ thẻ chính có thể có quyền đề nghị cấp, khóa hoặc thay đổi thẻ phụ theo hợp đồng. Chủ thẻ phụ được dùng thẻ trong phạm vi đã cấp, nhưng không mặc nhiên có quyền:

- Yêu cầu cấp thêm thẻ phụ khác.
- Thay đổi tài khoản liên kết hoặc chủ thể chịu trách nhiệm thanh toán.
- Tăng hạn mức tổng của hợp đồng thẻ.
- Thay đổi địa chỉ nhận sao kê của chủ thẻ chính.
- Yêu cầu hoàn tiền hoặc hủy giao dịch của người khác ngoài phạm vi được ủy quyền.
- Xem toàn bộ thông tin tài khoản/hợp đồng nếu quyền riêng tư không cho phép.

Ngân hàng cần phân quyền tra cứu: chủ thẻ phụ có thể xem giao dịch do thẻ mình thực hiện; việc xem toàn bộ dư nợ, sao kê tổng hoặc giao dịch của thẻ chính phải theo thỏa thuận và quyền truy cập.

## 6. Quyền sử dụng thẻ chính và thẻ phụ

Quyền sử dụng cần được mô tả theo loại giao dịch, kênh, địa bàn, hạn mức và thời gian. Chỉ ghi “được sử dụng thẻ” là chưa đủ để xác định giao dịch nào được phép.

| Nhóm quyền | Ví dụ cấu hình | Câu hỏi nghiệp vụ |
|---|---|---|
| Mua hàng tại POS | Cho phép/không cho phép giao dịch tại cửa hàng | Có được chi cho mọi nhóm hàng hay chỉ nhóm được phép? |
| Giao dịch trực tuyến | Cho phép e-commerce, xác thực bổ sung | Có cho phép thanh toán không hiện diện thẻ? |
| Rút tiền mặt | Cho phép ATM/quầy hoặc tắt | Chủ thẻ phụ có được rút tiền không? |
| Thanh toán không tiếp xúc | Bật/tắt theo sản phẩm và xác thực | Có giới hạn số tiền/lần hoặc số lần không? |
| Giao dịch quốc tế | Bật/tắt theo quốc gia/khu vực | Thẻ có được dùng ngoài lãnh thổ không? |
| Giao dịch định kỳ | Cho phép recurring payment | Ai có quyền đăng ký/hủy dịch vụ định kỳ? |
| Chuyển đổi trả góp | Cho phép chuyển giao dịch sang trả góp | Ai có quyền chọn kỳ hạn và chịu lãi/phí? |
| Tạm khóa/mở khóa | Chủ thẻ hoặc chủ tài khoản có quyền theo hợp đồng | Ai có thể mở lại và trong trường hợp nào? |
| Xem sao kê/tra soát | Xem giao dịch của thẻ hoặc toàn hợp đồng | Dữ liệu nào được hiển thị cho chủ thẻ phụ? |

### Quyền theo vai trò

| Hành động | Chủ thẻ chính/chủ tài khoản | Chủ thẻ phụ |
|---|---|---|
| Sử dụng thẻ của mình | Có | Có |
| Đề nghị phát hành thẻ phụ | Theo quyền sản phẩm | Thường không, trừ ủy quyền rõ ràng |
| Đề nghị khóa thẻ phụ | Có thể theo hợp đồng | Có thể yêu cầu khóa thẻ của chính mình |
| Thay đổi hạn mức thẻ phụ | Theo quyền và cấp duyệt | Không mặc nhiên có quyền |
| Thay đổi hạn mức tổng tín dụng | Theo quy trình cấp tín dụng | Không mặc nhiên có quyền |
| Thay đổi tài khoản liên kết | Theo quyền chủ tài khoản/hợp đồng | Không |
| Xem giao dịch thẻ phụ | Theo quyền chủ tài khoản/chủ hợp đồng | Xem giao dịch của chính mình theo chính sách |
| Chịu nghĩa vụ trả nợ | Theo hợp đồng | Theo hợp đồng; không mặc định độc lập |

Quyền có thể khác theo thẻ cá nhân, thẻ gia đình và thẻ doanh nghiệp. Với doanh nghiệp, người được ủy quyền có thể quản lý thẻ nhân viên nhưng quyền đó phải được ghi nhận trong hồ sơ ủy quyền và ma trận phê duyệt.

## 7. Hạn mức dùng chung và tiểu hạn mức

Đây là điểm quan trọng nhất khi phát hành nhiều thẻ trên cùng một tài khoản hoặc hợp đồng tín dụng. Ngân hàng cần phân biệt hạn mức tổng với hạn mức của từng thẻ.

### Hạn mức tín dụng dùng chung

Giả sử hợp đồng thẻ tín dụng có hạn mức tổng 100.000.000 VND. Chủ thẻ chính và hai thẻ phụ dùng chung hạn mức. Nếu dư nợ đã ghi sổ là 35.000.000 VND và các giao dịch đang được cấp phép giữ 12.000.000 VND, hạn mức khả dụng còn lại là:

\[
100.000.000 - 35.000.000 - 12.000.000
= 53.000.000\text{ VND}
\]

Nếu thẻ phụ được cấp tiểu hạn mức 30.000.000 VND, đã ghi sổ 8.000.000 VND và đang giữ 4.000.000 VND, phần còn lại của tiểu hạn mức là:

\[
30.000.000 - 8.000.000 - 4.000.000
= 18.000.000\text{ VND}
\]

Số tiền thẻ phụ có thể tiếp tục sử dụng bị giới hạn bởi cả hạn mức tổng còn lại và tiểu hạn mức còn lại. Trong ví dụ này, mức tối đa trước khi xét các giới hạn giao dịch khác là 18.000.000 VND.

### Hạn mức theo thẻ nhưng dùng chung tài khoản tiền gửi

Với thẻ ghi nợ, không có hạn mức tín dụng nếu sản phẩm không cấp thấu chi. Mỗi thẻ có thể có hạn mức giao dịch riêng nhưng mọi giao dịch đều cạnh tranh cùng số dư khả dụng của tài khoản liên kết.

Ví dụ TK-ABC có:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái | 50.000.000 VND |
| Khoản giữ khác | 5.000.000 VND |
| Giao dịch thẻ đang giữ | 10.000.000 VND |
| Số dư khả dụng | 35.000.000 VND |

Thẻ phụ được cấp hạn mức chi tiêu trong ngày 12.000.000 VND; đã ghi sổ 4.000.000 VND và đang giữ 3.000.000 VND. Hạn mức riêng còn lại là 5.000.000 VND. Dù tài khoản còn 35.000.000 VND khả dụng, thẻ phụ chỉ có thể tiếp tục chi tối đa 5.000.000 VND trước khi xét hạn mức mỗi giao dịch và quyền kênh.

### Hạn mức độc lập

Một sản phẩm có thể cấp hạn mức riêng cho từng thẻ phụ, nhưng vẫn phải xác định có nằm trong hạn mức tổng hay không. Nếu ngân hàng cấp một hạn mức tín dụng độc lập cho người sử dụng phụ, đó là quan hệ tín dụng riêng cần hồ sơ, thẩm định và hợp đồng tương ứng; không được suy ra từ việc phát hành thẻ phụ thông thường.

### Các lớp hạn mức cần quản lý

- Hạn mức tổng theo tài khoản/hợp đồng.
- Hạn mức theo từng thẻ.
- Hạn mức theo giao dịch, ngày, tuần hoặc kỳ sao kê.
- Hạn mức rút tiền mặt.
- Hạn mức thanh toán trực tuyến và không tiếp xúc.
- Hạn mức giao dịch quốc tế.
- Hạn mức theo nhóm ngành hàng/merchant category nếu sản phẩm hỗ trợ.
- Hạn mức theo thời gian hoặc chương trình được phê duyệt.

Một giao dịch chỉ được chấp thuận khi đồng thời thỏa mãn số dư/hạn mức tổng, hạn mức thẻ, hạn mức kênh và các điều kiện rủi ro.

## 8. Phê duyệt phát hành và thay đổi quyền

Phê duyệt phát hành thẻ phụ phải bao gồm cả người sử dụng, tài khoản/hợp đồng liên kết và phạm vi quyền. Không chỉ duyệt việc in thẻ rồi để hạn mức mặc định vượt quá yêu cầu.

### Ma trận phê duyệt tham khảo

| Tình huống | Người yêu cầu | Người/cấp phê duyệt cần xác định |
|---|---|---|
| Phát hành thẻ chính | Chủ thể đứng tên hoặc đại diện hợp lệ | Theo quy trình mở tài khoản/cấp thẻ hoặc cấp tín dụng |
| Phát hành thẻ phụ | Chủ thẻ chính/chủ tài khoản hoặc người được ủy quyền | Theo hợp đồng, hạn mức và chính sách sản phẩm |
| Tăng tiểu hạn mức thẻ phụ | Chủ thể có quyền quản lý thẻ | Cấp duyệt theo ngưỡng thay đổi và hạn mức tổng |
| Tăng hạn mức tổng tín dụng | Chủ thể có nghĩa vụ theo hợp đồng | Quy trình thẩm định/phê duyệt tín dụng |
| Mở quyền giao dịch quốc tế/rút tiền | Chủ thể có quyền | Theo mức rủi ro và chính sách |
| Thay người sử dụng thẻ phụ | Chủ thể có quyền yêu cầu | Xác minh người mới, thu hồi quyền cũ và phê duyệt lại |
| Hủy thẻ phụ | Chủ thể có quyền hoặc người sử dụng theo quy trình | Xác nhận trạng thái giao dịch đang chờ và nghĩa vụ liên quan |

### Thay đổi quyền có hiệu lực từ khi nào?

Hồ sơ phải lưu thời điểm yêu cầu, thời điểm phê duyệt, thời điểm cấu hình có hiệu lực và thời điểm hệ thống chấp nhận thay đổi. Nếu chủ thẻ chính yêu cầu giảm hạn mức thẻ phụ, ngân hàng cần xác định:

- Có giao dịch đang được cấp phép nhưng chưa quyết toán không?
- Hạn mức mới có thấp hơn số tiền đang giữ hoặc đã chi không?
- Có giao dịch định kỳ đã đăng ký không?
- Việc giảm quyền có hiệu lực ngay hay từ kỳ tiếp theo?

Giảm hạn mức không tự động xóa giao dịch đã được cấp phép hợp lệ trước đó. Giao dịch đang giữ phải được theo dõi đến khi quyết toán, đảo hoặc hết hiệu lực.

## 9. Vòng đời phát hành và kích hoạt thẻ

Thẻ chỉ được sử dụng sau khi hồ sơ, quyền và trạng thái thẻ cho phép. Trạng thái phát hành cần tách khỏi trạng thái tài khoản/hợp đồng liên kết.

| Giai đoạn | Trạng thái thẻ | Kiểm tra nghiệp vụ |
|---|---|---|
| Tiếp nhận yêu cầu | Đã tiếp nhận | Xác minh người yêu cầu và loại thẻ |
| Kiểm tra hồ sơ | Chờ xác minh | KYC, ủy quyền, tài khoản/hợp đồng và điều kiện |
| Phê duyệt | Chờ duyệt/đã duyệt | Hạn mức, quyền, phí và thẩm quyền |
| Tạo thẻ | Đang phát hành | Gắn đúng chủ thẻ, tài khoản/hợp đồng và quyền |
| Giao nhận | Đã phát hành/chờ giao | Xác minh người nhận và địa chỉ |
| Kích hoạt | Chờ kích hoạt/đã kích hoạt | Xác thực chủ thẻ và điều kiện bắt đầu sử dụng |
| Sử dụng | Hoạt động | Kiểm tra quyền, hạn mức, trạng thái tài khoản |
| Tạm khóa | Tạm khóa | Không chấp nhận giao dịch mới theo phạm vi khóa |
| Khóa vĩnh viễn | Đã khóa | Không mở lại; cần cấp thẻ mới nếu đủ điều kiện |
| Hết hạn | Hết hạn | Không chấp nhận giao dịch mới; xử lý gia hạn/thay thế |
| Hủy | Đã hủy | Thu hồi quyền, xử lý giao dịch còn treo và đóng hồ sơ |

### Kích hoạt thẻ phụ

Thẻ phụ chỉ được kích hoạt khi:

- Người sử dụng đã được xác minh theo quy định.
- Chủ thẻ chính/chủ tài khoản đã chấp thuận việc phát hành.
- Thẻ gắn đúng tài khoản/hợp đồng.
- Quyền và hạn mức được cấu hình đúng phê duyệt.
- Các bước giao nhận/xác thực/PIN cần thiết đã hoàn tất.

Việc thẻ đã được in hoặc giao không đồng nghĩa thẻ đã có quyền thanh toán. Nếu thẻ phụ bị kích hoạt trước khi hoàn tất phê duyệt, ngân hàng có thể tạo rủi ro truy cập trái phép vào tài khoản hoặc hạn mức.

### Thẻ vật lý và token

Nếu sản phẩm hỗ trợ ví điện tử/token hóa, token có thể có trạng thái và quyền riêng với thẻ vật lý. Khóa thẻ vật lý, khóa token hoặc khóa toàn bộ quan hệ phải được xác định rõ. Ngân hàng cần biết giao dịch nào được phép khi thẻ vật lý bị mất nhưng token trên thiết bị vẫn hoạt động, và ai có quyền yêu cầu khóa từng phương tiện.

## 10. Tác động của giao dịch thẻ đến số dư và dư nợ

Quyền thẻ xác định giao dịch có thể được yêu cầu; số dư/hạn mức và trạng thái tài khoản quyết định giao dịch có thể được cấp phép. Sau đó, bút toán ghi sổ quyết định tác động chính thức đến số dư hoặc dư nợ.

### Thẻ ghi nợ: giữ tiền và ghi Nợ

Giả sử chủ thẻ phụ dùng thẻ ghi nợ để mua hàng 3.000.000 VND:

1. Khi ngân hàng cấp phép, số dư khả dụng tài khoản giảm 3.000.000 VND do tạo khoản giữ.
2. Số dư sổ cái chưa giảm chỉ vì có thông điệp cấp phép.
3. Khi nhận giao dịch quyết toán hợp lệ, ngân hàng ghi Nợ tài khoản tiền gửi 3.000.000 VND và giải phóng/đối trừ khoản giữ tương ứng.
4. Nếu giao dịch bị đảo hoặc hết hiệu lực, khoản giữ được giải phóng theo quy tắc; không ghi Nợ tiền gốc nếu chưa có giao dịch quyết toán.

Bút toán minh họa khi quyết toán:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-DB-01 | Tiền gửi khách hàng | 3.000.000 |  |
| JRN-DB-01 | Phải trả tổ chức thẻ/clearing |  | 3.000.000 |

Khoản giữ khi cấp phép thường được quản lý trong số dư khả dụng hoặc sổ theo dõi authorization; không mặc định là bút toán sổ cái. Cách hạch toán chi tiết tùy hệ thống của ngân hàng.

### Thẻ tín dụng: tăng dư nợ và giảm hạn mức khả dụng

Giả sử thẻ phụ dùng chung hợp đồng tín dụng và phát sinh giao dịch 4.000.000 VND:

- Khi cấp phép, hạn mức khả dụng giảm tạm thời theo khoản giữ.
- Khi giao dịch được ghi sổ, dư nợ thẻ tăng 4.000.000 VND.
- Hạn mức khả dụng giảm tương ứng, có thể cộng thêm phí/lãi hoặc khoản điều chỉnh theo sản phẩm.
- Chủ thể chịu nghĩa vụ thanh toán được xác định theo hợp đồng thẻ, không tự động là người sử dụng thẻ phụ.

Bút toán minh họa theo góc nhìn ngân hàng phát hành:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-CC-01 | Phải thu chủ thẻ/dư nợ thẻ tín dụng | 4.000.000 |  |
| JRN-CC-01 | Phải trả tổ chức thẻ/clearing |  | 4.000.000 |

Đây là ví dụ bản chất ghi nhận khoản phải thu và nghĩa vụ thanh toán với tổ chức thẻ; tài khoản chi tiết tùy mô hình kế toán.

### Thẻ trả trước

Nếu thẻ phụ dùng chung số dư trả trước, giao dịch của thẻ phụ làm giảm số dư chung khi ghi sổ. Nếu ngân hàng phân bổ một phần số dư cho thẻ phụ, phải theo dõi:

- Số dư tổng đã nạp.
- Số dư phân bổ cho từng thẻ.
- Khoản giữ và giao dịch đã ghi sổ.
- Số dư chưa phân bổ hoặc có thể điều chuyển.

Không cho phép hai thẻ cùng sử dụng vượt tổng số dư trả trước dù mỗi thẻ riêng lẻ còn hạn mức phân bổ trên màn hình cũ.

## 11. Giao dịch của thẻ phụ và trách nhiệm trên tài khoản/hợp đồng

Mỗi giao dịch phải được ghi nhận theo đúng thẻ phát sinh, đồng thời liên kết về tài khoản/hợp đồng chịu tác động.

| Trường hợp | Tác động tài chính | Điều cần thể hiện trên sao kê |
|---|---|---|
| Thẻ chính chi tiêu | Ghi Nợ tài khoản hoặc tăng dư nợ hợp đồng | Mã thẻ chính, ngày, số tiền, đơn vị chấp nhận |
| Thẻ phụ chi tiêu | Ghi Nợ cùng tài khoản hoặc tăng dư nợ hợp đồng liên kết | Nhận diện đúng thẻ phụ/người sử dụng và chủ thể chịu nghĩa vụ |
| Hai thẻ chi cùng lúc | Cùng cạnh tranh số dư/hạn mức tổng | Hai giao dịch riêng, không vượt tổng |
| Giao dịch thẻ phụ bị từ chối | Không ghi Nợ/ghi Có người nhận theo giao dịch bị từ chối; khoản giữ nếu có được giải phóng | Lý do từ chối phù hợp và không phát sinh khoản chi đã ghi sổ |
| Giao dịch được hoàn tiền | Ghi nhận khoản hoàn theo giao dịch gốc | Liên kết giao dịch hoàn với thẻ và giao dịch mua ban đầu |

Chủ thẻ chính có thể cần xem tổng chi tiêu của cả thẻ chính và thẻ phụ để quản lý hạn mức. Chủ thẻ phụ chỉ được xem dữ liệu theo phạm vi được cấp. Với thẻ doanh nghiệp, sao kê có thể cần phân loại theo nhân viên, phòng ban, mã chi phí và mục đích chi.

### Thanh toán dư nợ thẻ tín dụng

Nếu chủ thẻ chính thanh toán dư nợ hợp đồng, khoản thanh toán làm giảm số dư phải trả và có thể khôi phục hạn mức khả dụng sau khi ngân hàng ghi nhận. Việc thanh toán không được phân bổ nhầm cho một thẻ phụ riêng nếu tất cả cùng thuộc một hợp đồng tín dụng.

Nếu hợp đồng cho phép phân bổ thanh toán theo từng khoản hoặc từng loại dư nợ, cần áp dụng thứ tự phân bổ đã công bố. Không mặc định tiền thanh toán được ưu tiên trả cho giao dịch của thẻ chính trước giao dịch thẻ phụ nếu hợp đồng không quy định.

## 12. Khóa, mở khóa, thu hồi và hủy thẻ phụ

Quản lý thẻ phụ cần hỗ trợ thay đổi quyền mà không làm sai lệch lịch sử giao dịch hoặc tác động đến thẻ chính ngoài phạm vi yêu cầu.

| Hành động | Phạm vi | Tác động và kiểm soát |
|---|---|---|
| Tạm khóa thẻ phụ | Một thẻ cụ thể | Chặn giao dịch mới của thẻ đó; giao dịch đã cấp phép có thể vẫn quyết toán |
| Khóa thẻ chính | Thẻ chính | Có thể ảnh hưởng quan hệ thẻ theo chính sách; phải xác định thẻ phụ có bị khóa theo không |
| Khóa toàn bộ quan hệ thẻ | Tất cả thẻ trong hợp đồng/tài khoản | Chặn mọi thẻ thuộc phạm vi; cần thẩm quyền và lý do rõ |
| Mở khóa | Thẻ đã tạm khóa | Xác thực người yêu cầu và điều kiện mở lại; không mở nếu còn cảnh báo |
| Hủy thẻ phụ | Chấm dứt quyền sử dụng thẻ phụ | Thu hồi quyền, xử lý token/thẻ vật lý và giao dịch còn treo |
| Thay thẻ | Cấp thẻ mới do mất/hỏng/hết hạn | Giữ liên kết đúng chủ thể; xử lý thẻ cũ và token |
| Thu hồi quyền người sử dụng | Chấm dứt ủy quyền | Xác nhận người có quyền yêu cầu, thời điểm hiệu lực và các giao dịch đang chờ |

### Hủy thẻ phụ không đồng nghĩa xóa giao dịch đã phát sinh

Nếu thẻ phụ đã có giao dịch được cấp phép nhưng chưa quyết toán, việc hủy thẻ không làm giao dịch biến mất. Ngân hàng phải tiếp tục theo dõi giao dịch đến khi:

- Được quyết toán và ghi sổ.
- Bị đảo/hủy theo thông điệp hợp lệ.
- Khoản giữ hết hiệu lực và được giải phóng.
- Có kết quả tra soát cuối cùng.

Với thẻ tín dụng, dư nợ đã ghi sổ vẫn phải được thanh toán theo hợp đồng dù thẻ phụ đã bị hủy. Với thẻ ghi nợ, giao dịch đã quyết toán vẫn làm giảm số dư tài khoản liên kết.

### Khi thẻ chính bị khóa hoặc chấm dứt

Ngân hàng cần xác định sản phẩm quy định thẻ phụ tiếp tục hoạt động hay tự động bị khóa khi thẻ chính bị khóa/hết hạn/chấm dứt. Không tự giả định tất cả thẻ phụ luôn phụ thuộc trạng thái vật lý của thẻ chính; quan hệ hợp đồng/tài khoản mới là căn cứ quyết định.

Nếu chủ thẻ chính mất quyền sử dụng hoặc hợp đồng bị chấm dứt, ngân hàng cần rà soát quyền của tất cả thẻ phụ, khoản giữ, giao dịch định kỳ và dư nợ chưa thanh toán.

## 13. Thay đổi thông tin, gia hạn và cấp lại thẻ

Thay đổi tên, giấy tờ, địa chỉ, tài khoản liên kết hoặc người sử dụng có thể ảnh hưởng đến quyền và trách nhiệm. Cần xác định thay đổi nào chỉ cập nhật hồ sơ và thay đổi nào cần phát hành lại hoặc phê duyệt lại.

| Yêu cầu | Kiểm tra | Kết quả nghiệp vụ |
|---|---|---|
| Đổi địa chỉ nhận thẻ | Người yêu cầu, địa chỉ mới và trạng thái phát hành | Cập nhật giao nhận; không thay quyền tài chính |
| Cập nhật thông tin định danh | Giấy tờ và KYC | Đồng bộ hồ sơ; phát hành lại nếu quy định yêu cầu |
| Đổi tài khoản liên kết | Chủ thể có quyền và điều kiện sản phẩm | Đánh giá lại quyền, số dư và giao dịch đang treo |
| Đổi chủ thẻ phụ | Thu hồi quyền cũ, xác minh người mới và chấp thuận | Cấp thẻ phụ mới; không chuyển lịch sử giao dịch sang người mới |
| Gia hạn thẻ | Điều kiện khách hàng, tài khoản/hợp đồng và rủi ro | Cấp thẻ mới theo chính sách, giữ/điều chỉnh quyền |
| Cấp lại do mất/hỏng | Xác minh yêu cầu, khóa thẻ cũ và kiểm tra giao dịch chưa rõ | Cấp thẻ mới; ngăn thẻ cũ tiếp tục sử dụng |

Khi cấp lại thẻ phụ, cần kiểm tra token/ví điện tử, giao dịch định kỳ và thông tin xác thực cũ. Khóa thẻ vật lý mà không xử lý token có thể để lại kênh chi tiêu còn hoạt động ngoài ý muốn.

## 14. Ngoại lệ và cách xử lý

| Ngoại lệ | Dấu hiệu | Cách xử lý nghiệp vụ |
|---|---|---|
| Chủ thẻ chính yêu cầu thẻ phụ nhưng không có quyền | Người yêu cầu không đứng tên hoặc thiếu ủy quyền | Từ chối/đề nghị bổ sung căn cứ; không phát hành |
| Người sử dụng phụ không đủ điều kiện | Thiếu giấy tờ/độ tuổi không phù hợp chính sách | Không kích hoạt cho đến khi đủ điều kiện |
| Thẻ phụ gắn nhầm tài khoản/hợp đồng | Chủ thể và nguồn tiền không khớp | Dừng phát hành, sửa theo phê duyệt và kiểm tra lại |
| Hạn mức thẻ phụ vượt hạn mức tổng | Tiểu hạn mức cộng dồn lớn hơn khả năng cấp | Điều chỉnh và duyệt lại; không để giao dịch vượt hạn mức tổng |
| Hai thẻ cùng chi tiêu đồng thời | Các yêu cầu cấp phép cạnh tranh số dư/hạn mức | Kiểm tra số dư/hạn mức tổng theo trạng thái đã giữ |
| Chủ thẻ chính giảm hạn mức khi thẻ phụ có giao dịch đang giữ | Hạn mức mới thấp hơn số đã cấp phép | Không xóa giao dịch đã cấp phép; áp dụng quy tắc với giao dịch mới |
| Thẻ phụ bị khóa nhưng giao dịch vẫn quyết toán | Có authorization trước thời điểm khóa | Đối chiếu thời điểm cấp phép và clearing; không coi tự động là giao dịch trái phép |
| Chủ thẻ phụ yêu cầu tăng hạn mức | Không có quyền phê duyệt | Chuyển chủ thể có quyền/cấp duyệt |
| Chủ thẻ chính hủy thẻ phụ đang có dư nợ | Dư nợ hợp đồng vẫn tồn tại | Hủy quyền sử dụng, giữ nghĩa vụ trả nợ theo hợp đồng |
| Thẻ chính bị khóa nhưng thẻ phụ còn hoạt động | Trạng thái thẻ và quan hệ không đồng bộ | Áp dụng quy tắc quan hệ; rà soát và đồng bộ quyền |
| Giao dịch thẻ phụ bị gửi lại | Cùng mã giao dịch/authorization hoặc khóa tham chiếu | Tra cứu giao dịch gốc; không ghi Nợ/ghi Có lần hai |
| Hai giao dịch hợp lệ cùng số tiền | Hai mã giao dịch và hai lần mua riêng | Xử lý riêng nếu đủ xác thực/hạn mức; không tự gộp |
| Hoàn tiền về thẻ đã hủy | Giao dịch gốc còn hiệu lực hoàn | Ghi nhận hoàn theo liên kết giao dịch gốc và quy tắc tài khoản |
| Thẻ mất nhưng token còn hoạt động | Thẻ vật lý khóa, token chưa khóa | Xác định phạm vi khóa; vô hiệu hóa phương tiện bị lộ |
| Giao dịch chưa rõ kết quả sau timeout | Không có phản hồi nhưng có thể đã ghi sổ | Tra cứu authorization, clearing và ledger trước khi gửi lại |

## 15. Phân biệt gửi lại một giao dịch thẻ với hai giao dịch độc lập

Một giao dịch thẻ có thể được truyền lại do mất phản hồi, lỗi kết nối hoặc gửi lại thông điệp giữa các bên. Ngân hàng phải nhận diện cùng một giao dịch gốc để tránh giữ tiền hoặc ghi sổ hai lần. Tuy nhiên, hai lần mua riêng cùng số tiền tại cùng cửa hàng vẫn có thể là hai giao dịch hợp lệ.

### Một giao dịch bị gửi lại

Chủ thẻ phụ mua hàng 2.500.000 VND tại cửa hàng M. Ngân hàng đã cấp phép nhưng phản hồi về thiết bị bị timeout. Thiết bị hoặc bên chấp nhận gửi lại cùng yêu cầu:

| Dấu vết | Lần gửi đầu | Lần gửi lại |
|---|---|---|
| Mã thẻ tham chiếu | CARD-SUP-01 | CARD-SUP-01 |
| Mã giao dịch/authorization | AUTH-7001 | AUTH-7001 |
| Mã request truyền | REQ-01 | REQ-02 |
| Số tiền | 2.500.000 VND | 2.500.000 VND |
| Kết quả cấp phép | Đã chấp thuận | Trả lại kết quả AUTH-7001 |
| Khoản giữ | 2.500.000 VND | Không tạo thêm khoản giữ |
| Bút toán quyết toán | Một bộ theo clearing gốc | Không ghi sổ lần hai |

Request ID khác nhau không chứng minh đây là hai lần mua. Ngân hàng cần dùng mã tham chiếu giao dịch/authorization, dữ liệu chấp nhận thẻ, thời điểm, số tiền và thông tin merchant để xác định retry.

### Hai giao dịch độc lập

Chủ thẻ phụ mua hai món hàng riêng, mỗi lần 2.500.000 VND, thực hiện hai lần thanh toán và có hai mã giao dịch riêng:

| Thuộc tính | Giao dịch 1 | Giao dịch 2 |
|---|---|---|
| Mã giao dịch | AUTH-7001 | AUTH-7002 |
| Mã request | REQ-01 | REQ-03 |
| Thời điểm | 10:15 | 10:22 |
| Số tiền | 2.500.000 VND | 2.500.000 VND |
| Chứng từ bán hàng | Receipt-001 | Receipt-002 |
| Tác động hạn mức | Giữ 2.500.000 VND | Giữ thêm 2.500.000 VND |
| Tác động khi ghi sổ | Ghi nhận giao dịch 1 | Ghi nhận giao dịch 2 |

Nếu cả hai giao dịch hợp lệ và hạn mức còn đủ, tổng tác động là 5.000.000 VND. Không gộp chỉ vì cùng thẻ, cùng merchant và cùng số tiền.

### Nguyên tắc xử lý giao dịch nghi ngờ trùng

- Tra cứu mã giao dịch gốc và mã authorization.
- So sánh số tiền, loại tiền, merchant, thời điểm và dữ liệu chấp nhận thẻ.
- Kiểm tra có một hay hai chứng từ bán hàng/ý định mua riêng.
- Đối chiếu số khoản giữ và số dòng clearing.
- Nếu là retry, trả kết quả giao dịch gốc và không giữ/ghi sổ lần hai.
- Nếu là hai giao dịch độc lập, giữ hai mã và xử lý riêng.
- Nếu chưa đủ bằng chứng, giữ trạng thái tra soát; không tự hủy một giao dịch chỉ vì số tiền giống nhau.

## 16. Giao dịch chưa rõ kết quả, tải cao và tính đúng số dư

Vào giờ cao điểm, nhiều thẻ phụ có thể cùng chi tiêu trên một tài khoản hoặc hạn mức tín dụng. Tất cả giao dịch phải được kiểm tra trên số dư/hạn mức tổng đã tính cả các khoản đang giữ, không chỉ dựa vào số dư cuối cùng của lần đồng bộ trước.

### Ví dụ hai thẻ chi tiêu đồng thời

Tài khoản doanh nghiệp có số dư khả dụng 20.000.000 VND. Hai thẻ phụ cùng gửi yêu cầu:

- Thẻ phụ A yêu cầu thanh toán 12.000.000 VND.
- Thẻ phụ B yêu cầu thanh toán 11.000.000 VND.

Tổng yêu cầu là 23.000.000 VND, lớn hơn số dư khả dụng 20.000.000 VND. Ngân hàng chỉ được chấp thuận các giao dịch trong phạm vi số dư/hạn mức còn lại theo thứ tự xử lý và quy tắc sản phẩm. Không thể để cả hai giao dịch đều được chấp thuận dựa trên cùng một số dư cũ rồi tạo số dư âm trái thỏa thuận.

Nếu A được cấp phép trước, số dư khả dụng còn 8.000.000 VND; yêu cầu 11.000.000 VND của B phải bị từ chối hoặc xử lý theo quy tắc thấu chi/hạn mức nếu có. Nếu B được cấp phép trước thì kết quả tương tự với A. Quy tắc ưu tiên khi hai yêu cầu đồng thời phải rõ và có thể đối soát.

### Yêu cầu độ trễ

Đo riêng:

- Thời gian kiểm tra trạng thái thẻ và quyền giao dịch.
- Thời gian kiểm tra số dư/hạn mức tổng và tiểu hạn mức.
- Thời gian phản hồi cấp phép tại POS/ATM/e-commerce.
- Thời gian tạo và giải phóng khoản giữ.
- Thời gian nhận clearing và ghi sổ giao dịch.
- Thời gian đồng bộ trạng thái khóa thẻ và token.
- Thời gian tra soát giao dịch chưa rõ kết quả.

SLA cần có P95/P99 theo kênh và loại giao dịch. Ví dụ minh họa, quyết định cấp phép nội địa có thể đặt mục tiêu P95 không quá 2 giây và P99 không quá 4 giây trong tải mục tiêu; giao dịch quốc tế hoặc xác thực bổ sung có SLA riêng. Các con số chính thức phải được ngân hàng xác định theo cam kết sản phẩm và năng lực tuyến, không phải chuẩn chung.

### Tính đúng số dư/hạn mức

- Một authorization chỉ tạo một khoản giữ cho cùng giao dịch gốc.
- Giao dịch được quyết toán phải đối trừ khoản giữ tương ứng, không giữ và ghi Nợ hai lần.
- Giao dịch bị đảo/hết hiệu lực phải giải phóng khoản giữ theo quy tắc.
- Các thẻ phụ dùng chung tài khoản/hạn mức phải cạnh tranh cùng một số dư/hạn mức tổng.
- Tiểu hạn mức của từng thẻ không được vượt hạn mức tổng được duyệt.
- Giao dịch đã cấp phép trước khi khóa thẻ phải được theo dõi đến kết quả cuối; khóa thẻ không tự xóa nghĩa vụ.
- Retry cùng giao dịch không tạo tác động mới; hai giao dịch độc lập có hai mã riêng vẫn được xử lý riêng.
- Không cập nhật hạn mức khả dụng bằng cách bỏ qua giao dịch đang chờ clearing.

### Đối soát giao dịch chưa rõ kết quả

Nếu thiết bị báo timeout nhưng khách hàng thấy tài khoản bị trừ hoặc hạn mức giảm:

1. Tra cứu mã authorization và mã giao dịch theo thẻ.
2. Kiểm tra trạng thái cấp phép: chấp thuận, từ chối, timeout hoặc reversal.
3. Kiểm tra khoản giữ trong số dư khả dụng.
4. Tra cứu clearing/settlement xem giao dịch đã được gửi quyết toán chưa.
5. Kiểm tra journal ghi Nợ/dư nợ nếu đã ghi sổ.
6. Đối chiếu dữ liệu merchant, ngày giờ, số tiền và chứng từ mua hàng.
7. Nếu giao dịch đã ghi sổ, không tạo yêu cầu thanh toán mới; xử lý tra soát/hoàn theo quy trình.
8. Nếu chỉ có khoản giữ và giao dịch không được quyết toán, giải phóng theo quy tắc và xác nhận số dư khả dụng.
9. Nếu chưa kết luận, giữ hồ sơ mở với người phụ trách và thời hạn; không ghi hoàn tiền thủ công khi chưa có căn cứ.

## 17. Đối soát và sao kê thẻ chính/thẻ phụ

Đối soát phải nối được người sử dụng, thẻ, tài khoản/hợp đồng, giao dịch cấp phép, clearing, bút toán và sao kê.

### Dữ liệu cần đối chiếu

1. Hồ sơ chủ thẻ chính/chủ tài khoản và người sử dụng thẻ phụ.
2. Hồ sơ phát hành, ủy quyền, phạm vi quyền và phiên bản hạn mức đã duyệt.
3. Trạng thái thẻ vật lý và token tại thời điểm giao dịch.
4. Mã giao dịch/authorization, merchant, số tiền, loại tiền và thời điểm.
5. Khoản giữ, số dư khả dụng hoặc hạn mức khả dụng trước/sau giao dịch.
6. Clearing/settlement và mã tham chiếu của tổ chức thẻ.
7. Journal ghi Nợ tài khoản hoặc ghi tăng dư nợ thẻ tín dụng.
8. Giao dịch hoàn, reversal, chargeback hoặc điều chỉnh nếu có.
9. Phí, lãi, chuyển đổi ngoại tệ và phân bổ thanh toán.
10. Sao kê tổng và chi tiết theo từng thẻ.

### Câu hỏi đối soát

- Giao dịch phát sinh từ thẻ chính hay thẻ phụ nào?
- Thẻ có hoạt động và có quyền cho loại giao dịch đó tại thời điểm cấp phép không?
- Tiểu hạn mức và hạn mức tổng có đủ không?
- Có khoản giữ nào chưa được giải phóng hoặc đối trừ không?
- Mỗi giao dịch cấp phép có bao nhiêu dòng clearing và bút toán ghi sổ?
- Có retry tạo khoản giữ/ghi Nợ trùng không?
- Có hai giao dịch độc lập bị gộp nhầm không?
- Dư nợ/số dư sau ghi sổ có khớp sao kê không?
- Giao dịch hoàn có liên kết đúng giao dịch gốc và đúng thẻ không?
- Sau khi hủy thẻ phụ, giao dịch còn treo và dư nợ có tiếp tục được theo dõi không?

### Trình bày sao kê

Sao kê tổng có thể hiển thị tổng dư nợ/số dư của hợp đồng; phần chi tiết nên nhận diện giao dịch của từng thẻ phụ theo phạm vi dữ liệu được phép. Với thẻ doanh nghiệp, cần hỗ trợ phân loại theo nhân viên hoặc đơn vị chi phí nếu sản phẩm cung cấp. Không tiết lộ dữ liệu giao dịch của người khác cho chủ thẻ phụ nếu họ không có quyền.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| CARD-01 | Phát hành thẻ chính | Xác minh đúng khách hàng, tài khoản/hợp đồng, điều kiện sản phẩm và chấp thuận |
| CARD-02 | Phát hành thẻ phụ | Có yêu cầu hợp lệ từ chủ thể có quyền và hồ sơ định danh người sử dụng phụ |
| CARD-03 | Người yêu cầu không có quyền | Từ chối/đề nghị bổ sung ủy quyền; không tạo thẻ hoạt động |
| CARD-04 | Thẻ phụ được liên kết | Gắn đúng tài khoản/hợp đồng và thẻ chính theo hồ sơ |
| CARD-05 | Quyền sử dụng thẻ phụ | Lưu rõ loại giao dịch, kênh, địa bàn, thời hạn và hạn mức |
| CARD-06 | Hạn mức tín dụng dùng chung | Tổng giao dịch của thẻ chính/phụ không vượt hạn mức tổng sau khi trừ dư nợ và khoản giữ |
| CARD-07 | Tiểu hạn mức thẻ phụ | Giao dịch không vượt tiểu hạn mức còn lại của thẻ |
| CARD-08 | Thẻ ghi nợ dùng chung tài khoản | Mọi thẻ cạnh tranh cùng số dư khả dụng; không ghi Nợ vượt số dư/hạn mức cho phép |
| CARD-09 | Thẻ trả trước dùng chung số dư | Tổng chi tiêu không vượt số dư trả trước còn lại |
| CARD-10 | Phê duyệt tăng hạn mức tổng | Chỉ cập nhật khi hoàn tất thẩm định/phê duyệt theo quy định tín dụng |
| CARD-11 | Thay đổi quyền thẻ phụ | Có người yêu cầu, cấp duyệt, thời điểm hiệu lực và lịch sử thay đổi |
| CARD-12 | Kích hoạt thẻ phụ | Chỉ kích hoạt khi hồ sơ, liên kết, quyền và xác thực hoàn tất |
| CARD-13 | Thẻ chưa kích hoạt/hết hạn/đã khóa | Từ chối giao dịch mới theo trạng thái và lưu lý do |
| CARD-14 | Khóa riêng thẻ phụ | Chặn giao dịch mới của thẻ đó; không tự khóa thẻ khác ngoài quy tắc quan hệ |
| CARD-15 | Khóa thẻ chính | Áp dụng đúng quy tắc ảnh hưởng đến thẻ phụ; trạng thái từng thẻ được thể hiện rõ |
| CARD-16 | Hủy thẻ phụ đang có giao dịch treo | Giữ lịch sử và tiếp tục đối soát authorization/clearing/dư nợ |
| CARD-17 | Thẻ phụ có giao dịch tín dụng | Dư nợ được ghi vào đúng hợp đồng; trách nhiệm thanh toán theo hợp đồng |
| CARD-18 | Giao dịch ghi nợ được cấp phép | Giảm số dư khả dụng bằng khoản giữ; ghi sổ khi có clearing hợp lệ |
| CARD-19 | Giao dịch thẻ tín dụng được cấp phép | Giảm hạn mức khả dụng; tăng dư nợ khi ghi sổ |
| CARD-20 | Giao dịch bị đảo/hết hiệu lực | Giải phóng khoản giữ; không ghi Nợ/dư nợ lần hai |
| CARD-21 | Một giao dịch bị gửi lại | Nhận diện mã giao dịch gốc; không tạo khoản giữ, clearing hoặc bút toán trùng |
| CARD-22 | Hai giao dịch độc lập cùng số tiền | Giữ hai mã giao dịch và xử lý riêng nếu cả hai hợp lệ |
| CARD-23 | Hai thẻ phụ giao dịch đồng thời | Kiểm soát số dư/hạn mức tổng; không chấp thuận vượt do dùng dữ liệu khả dụng cũ |
| CARD-24 | Token còn hoạt động khi thẻ vật lý bị khóa | Áp dụng đúng phạm vi khóa và vô hiệu hóa token nếu cần |
| CARD-25 | Hoàn tiền cho thẻ đã hủy | Liên kết khoản hoàn với giao dịch gốc và ghi nhận đúng tài khoản/hợp đồng |
| CARD-26 | Đối soát cuối kỳ | Authorization, hold, clearing, journal, phí, dư nợ và sao kê khớp hoặc có ngoại lệ |
| CARD-27 | Tải cao | P95/P99 cấp phép đáp ứng SLA; số dư/hạn mức không âm sai và không ghi trùng |
| CARD-28 | Giao dịch chưa rõ kết quả | Có mã tham chiếu, người phụ trách và thời hạn; tra cứu trước khi gửi lại/hoàn tiền |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — phát hành thẻ phụ dùng chung hạn mức tín dụng**

- Hợp đồng thẻ tín dụng có hạn mức 100.000.000 VND.
- Dư nợ đã ghi sổ 35.000.000 VND; giao dịch đang giữ 12.000.000 VND.
- Thẻ phụ được cấp tiểu hạn mức 30.000.000 VND; đã ghi sổ 8.000.000 VND và đang giữ 4.000.000 VND.
- Kết quả đạt: hạn mức tổng còn 53.000.000 VND; tiểu hạn mức thẻ phụ còn 18.000.000 VND; giao dịch mới của thẻ phụ bị giới hạn bởi mức nhỏ hơn và các giới hạn khác.

**Tình huống 2 — hai thẻ phụ dùng chung tài khoản ghi nợ**

- TK-ABC có số dư khả dụng 20.000.000 VND.
- Thẻ phụ A yêu cầu 12.000.000 VND và thẻ phụ B yêu cầu 11.000.000 VND gần như đồng thời.
- Kết quả đạt: tổng được cấp phép không vượt 20.000.000 VND; khoản giữ của giao dịch được chấp thuận làm giảm khả dụng trước khi xét giao dịch tiếp theo.

**Tình huống 3 — retry một giao dịch thẻ**

- Thẻ phụ mua hàng 2.500.000 VND với mã AUTH-7001; phản hồi timeout và cùng yêu cầu được gửi lại.
- Kết quả đạt: trả trạng thái AUTH-7001; chỉ có một khoản giữ và một bút toán quyết toán.

**Tình huống 4 — hai lần mua độc lập**

- Cùng thẻ phụ mua hai món hàng riêng, mỗi món 2.500.000 VND, có hai mã authorization và hai chứng từ bán hàng.
- Kết quả đạt: hai giao dịch được giữ/ghi sổ riêng nếu quyền và hạn mức cho phép; tổng tác động 5.000.000 VND.

**Tình huống 5 — hủy thẻ phụ khi còn giao dịch chờ**

- Chủ thẻ chính yêu cầu hủy thẻ phụ sau khi thẻ đã có giao dịch 3.000.000 VND được cấp phép nhưng chưa clearing.
- Kết quả đạt: khóa quyền giao dịch mới; giao dịch cũ vẫn được theo dõi đến khi clearing, reversal hoặc hết hiệu lực; không xóa khoản giữ ngay khi hủy thẻ.

**Tình huống 6 — khóa thẻ vật lý nhưng token còn hoạt động**

- Thẻ phụ bị báo mất và khóa vật lý; token trên ví điện tử vẫn còn hiệu lực.
- Kết quả đạt: kiểm tra phạm vi khóa; vô hiệu hóa token theo yêu cầu/chính sách; không để token tiếp tục chi tiêu trái ý chí chủ thể có quyền.

## 19. Checklist phát hành và quản lý thẻ chính/thẻ phụ

Khi phát hành hoặc thay đổi quyền, cần xác nhận:

1. Ai là chủ tài khoản, chủ thẻ chính, chủ thẻ phụ và chủ thể chịu nghĩa vụ thanh toán?
2. Thẻ là ghi nợ, tín dụng hay trả trước; nguồn tiền/hạn mức nằm ở đâu?
3. Người yêu cầu phát hành có đúng quyền và ủy quyền còn hiệu lực không?
4. Người sử dụng phụ đã được định danh và đáp ứng điều kiện sản phẩm chưa?
5. Thẻ phụ gắn đúng tài khoản/hợp đồng và thẻ chính chưa?
6. Quyền mua hàng, rút tiền, trực tuyến, quốc tế, không tiếp xúc và định kỳ đã rõ chưa?
7. Hạn mức tổng, tiểu hạn mức, hạn mức ngày và hạn mức kênh có nhất quán không?
8. Phê duyệt phát hành và thay đổi hạn mức có đúng cấp không?
9. Thẻ đã giao, xác thực và kích hoạt đúng thời điểm chưa?
10. Khi khóa/hủy, token và giao dịch đang chờ được xử lý thế nào?
11. Giao dịch đã cấp phép có khoản giữ, clearing hoặc bút toán chưa?
12. Một request gửi lại có phải cùng giao dịch gốc hay là giao dịch độc lập?
13. Dư nợ/số dư sau giao dịch có khớp tài khoản/hợp đồng và sao kê không?
14. Chủ thẻ phụ được xem đúng phạm vi thông tin và sao kê chưa?
15. Ngoại lệ và giao dịch chưa rõ có người phụ trách, thời hạn và bằng chứng đối soát chưa?

Phát hành thẻ chính/thẻ phụ đúng nghiệp vụ khi ngân hàng xác định rõ **ai có quyền sử dụng, ai chịu nghĩa vụ, thẻ được phép thực hiện loại giao dịch nào, giới hạn chi tiêu nằm ở đâu và giao dịch tác động đến tài khoản/hạn mức nào**. Mỗi thẻ phải có định danh riêng; mọi giao dịch được đối soát theo mã gốc để ngăn ghi Nợ trùng nhưng vẫn giữ nguyên các giao dịch độc lập hợp lệ.
