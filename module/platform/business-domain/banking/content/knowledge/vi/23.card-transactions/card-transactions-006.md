# Giao dịch đến quyết toán khi không có khoản giữ tiền tương ứng

Một giao dịch thẻ có thể đến bước quyết toán (clearing/presentment) dù hệ thống ngân hàng phát hành không tìm thấy khoản giữ tiền (authorization hold) tương ứng. Tình huống này không tự động có nghĩa giao dịch giả mạo hoặc dữ liệu sai. Một số giao dịch được chấp nhận ngoại tuyến, được xử lý theo cơ chế stand-in, đến quyết toán muộn sau khi khoản giữ đã hết hiệu lực, hoặc có dữ liệu tham chiếu không khớp. Cũng có trường hợp ngân hàng thực sự bỏ sót bước giữ tiền hoặc nhận một bản quyết toán trùng.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Giao dịch thẻ**. Nội dung tập trung vào cách phân loại giao dịch quyết toán không có hold, xác định căn cứ chấp nhận hoặc tra soát, ghi Nợ tài khoản/dư nợ, xử lý số tiền khác với khoản cấp phép, phân biệt một giao dịch bị gửi lại với hai giao dịch mua độc lập và đối soát clearing. Trọng tâm là số dư, hạn mức, bút toán và trách nhiệm theo quy tắc thẻ; không được dùng việc thiếu hold làm lý do duy nhất để tự động từ chối một presentment hợp lệ.

## 1. Phân biệt cấp phép, giữ tiền, ghi sổ và quyết toán

Một giao dịch thẻ có nhiều mốc nghiệp vụ. Các mốc có thể gần nhau hoặc cách nhau nhiều ngày; không được coi chúng là một trạng thái.

| Mốc | Ý nghĩa | Tác động thường gặp |
|---|---|---|
| Authorization/cấp phép | Ngân hàng phát hành hoặc bên được ủy quyền phản hồi chấp thuận/từ chối yêu cầu thanh toán | Nếu chấp thuận, hệ thống có thể tạo khoản giữ |
| Authorization hold/khoản giữ | Dành trước một phần số dư hoặc hạn mức cho giao dịch dự kiến | Giảm số dư khả dụng/hạn mức khả dụng; thường chưa làm giảm số dư sổ cái |
| Capture/hoàn tất giao dịch tại đơn vị chấp nhận | Đơn vị chấp nhận xác nhận số tiền thực tế cần thu | Có thể bằng, thấp hơn hoặc cao hơn số tiền cấp phép trong giới hạn quy tắc |
| Clearing/presentment | Đơn vị chấp nhận/ngân hàng thanh toán gửi dữ liệu tài chính để quyết toán | Tạo căn cứ ghi sổ và thanh toán giữa các bên theo quy tắc mạng |
| Settlement/quyết toán | Tiền được chuyển giữa các ngân hàng/thành viên theo kết quả clearing | Làm thay đổi số dư tài khoản thanh toán liên ngân hàng/nostro |
| Posting/ghi sổ chủ thẻ | Ngân hàng phát hành ghi giao dịch vào tài khoản tiền gửi hoặc dư nợ thẻ | Số dư sổ cái hoặc dư nợ thay đổi |

**Không có hold** chỉ mô tả rằng ngân hàng không tìm thấy khoản giữ còn hiệu lực tại thời điểm kiểm tra. Điều đó khác với các kết luận: chưa từng có authorization, authorization bị từ chối, giao dịch đã bị reversal, hoặc giao dịch là gian lận. Cần tìm bằng chứng ở từng mốc.

### Ví dụ đơn giản

Chủ thẻ ghi nợ mua hàng 2.000.000 VND. Thiết bị chấp nhận thẻ xử lý giao dịch ngoại tuyến theo điều kiện của tuyến; ngân hàng phát hành không tạo hold trực tuyến. Sau đó presentment 2.000.000 VND được gửi đến và hợp lệ theo quy tắc. Ngân hàng phát hành có thể phải ghi Nợ tài khoản theo kết quả quyết toán dù trước đó không có khoản giữ.

Ngược lại, nếu cùng presentment đã được ghi sổ một lần và bản tin được gửi lại do lỗi truyền, ngân hàng phải nhận diện bản tin trùng và không ghi Nợ lần hai.

## 2. Vì sao presentment không có hold tương ứng?

Trước khi kết luận sai lệch, cần xác định giao dịch thuộc trường hợp nghiệp vụ nào.

| Nhóm nguyên nhân | Ví dụ | Ý nghĩa khi tra soát |
|---|---|---|
| Không yêu cầu authorization trực tuyến | Giao dịch offline được chấp nhận theo quy tắc chip/thiết bị hoặc ngưỡng áp dụng | Có thể không có hold; kiểm tra dữ liệu giao dịch và quy tắc tuyến |
| Giao dịch được chấp nhận theo cơ chế stand-in | Mạng/tổ chức thẻ hoặc bên được ủy quyền phản hồi thay ngân hàng phát hành | Ngân hàng phát hành có thể không thấy authorization trong hệ thống nội bộ; tra cứu dữ liệu stand-in |
| Giao dịch theo mô hình đặc thù | Một số giao dịch vận tải công cộng, đỗ xe, giao dịch không người phục vụ hoặc mô hình được mạng cho phép | Hold có thể không được tạo theo cách thông thường; kiểm tra loại giao dịch và quy tắc sản phẩm |
| Presentment đến muộn | Giao dịch được cấp phép trước đó nhưng presentment đến sau thời gian hold còn hiệu lực | Hold đã tự hết hạn/được giải phóng; presentment vẫn cần được đánh giá theo thời hạn và quy tắc clearing |
| Tham chiếu không khớp | ARN/RRN, STAN, mã authorization, token hoặc mã merchant không được ánh xạ đúng | Hold có thể tồn tại dưới tham chiếu khác; cần đối chiếu nhiều trường |
| Giao dịch nhiều giai đoạn | Khách sạn, thuê xe, giao hàng nhiều đợt, giao dịch có tip hoặc incremental authorization | Số tiền capture có thể khác số tiền hold ban đầu hoặc có nhiều presentment hợp lệ |
| Reversal/giải phóng hold trước presentment | Khoản giữ đã được giải phóng sau thông điệp reversal hoặc hết hạn | Việc giải phóng hold không tự chứng minh nghĩa vụ mua bán đã bị hủy |
| Lỗi tiếp nhận/ghi nhận authorization | Mạng gián đoạn, timeout, lỗi đồng bộ hoặc thiếu sự kiện tạo hold | Cần xác định authorization ở mạng và trạng thái thực tế của giao dịch |
| Presentment trùng | Đơn vị chấp nhận gửi lại cùng giao dịch tài chính | Không được ghi sổ hai lần; phải so sánh định danh và số liệu |
| Giao dịch không có căn cứ | Presentment không khớp giao dịch mua, vượt thời hạn hoặc vi phạm quy tắc | Chuyển tra soát/tranh chấp; không mặc nhiên chấp nhận |

### Không nhầm stand-in với giao dịch không được cấp phép

Nếu mạng hoặc bên xử lý được phép chấp nhận giao dịch thay ngân hàng phát hành, dữ liệu có thể thể hiện cơ chế stand-in, mã phản hồi và các giới hạn riêng. Việc hệ thống authorization nội bộ không có bản ghi không đủ để kết luận giao dịch chưa được cấp phép. Cần tra cứu nguồn dữ liệu của mạng, mã xử lý và điều kiện sản phẩm.

### Không nhầm hold hết hạn với giao dịch bị hủy

Khoản giữ có thể hết hiệu lực để giải phóng số dư khả dụng. Nếu hàng hóa/dịch vụ đã được cung cấp và presentment được gửi hợp lệ, giao dịch vẫn có thể đến ghi sổ. Ngược lại, nếu giao dịch mua đã bị hủy và merchant đã gửi reversal/void đúng quy trình, presentment sau đó cần được kiểm tra kỹ. Hold hết hạn tự nó không quyết định giao dịch mua có còn nghĩa vụ thanh toán hay không.

## 3. Phân loại sai lệch trước khi ghi sổ

Không nên gom tất cả presentment không có hold vào một hàng đợi lỗi duy nhất. Phân loại giúp xác định giao dịch nào có thể ghi sổ bình thường, giao dịch nào cần tra cứu và giao dịch nào phải tranh chấp.

| Loại tình huống | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Hợp lệ, không cần hold | Dữ liệu chỉ ra offline/stand-in hoặc loại giao dịch được miễn authorization trực tuyến | Kiểm tra giới hạn và dữ liệu tài chính; ghi sổ theo quy tắc |
| Hợp lệ, hold đã hết hạn | Tìm thấy authorization gốc nhưng hold đã được giải phóng trước presentment | Đối chiếu thời hạn, số tiền, reversal và presentment; ghi sổ nếu hợp lệ |
| Hợp lệ, hold không khớp tham chiếu | Có dấu hiệu cùng giao dịch qua token/merchant/acquirer reference khác | Ánh xạ bằng nhiều trường; không tạo hold mới chỉ để khớp |
| Số tiền capture khác hold | Tip, điều chỉnh, incremental hoặc partial capture | Kiểm tra giới hạn cho phép và ghi nhận phần chênh |
| Có hold nhưng hold đã được dùng cho presentment khác | Một authorization có nhiều capture hoặc nhiều dòng clearing | Đối chiếu tổng capture được phép với số tiền cấp phép và quy tắc |
| Presentment trùng | Cùng ARN/financial reference hoặc cùng bộ dữ liệu giao dịch gốc | Loại bản trùng; giữ một hiệu ứng tài chính |
| Thiếu căn cứ hoặc dữ liệu mâu thuẫn | Không xác định được giao dịch, merchant hoặc số tiền | Đưa vào suspense/tra soát theo quy trình; không tự sửa dữ liệu |
| Nghi ngờ gian lận/không được phép | Chủ thẻ phủ nhận, dữ liệu xác thực bất thường hoặc sai quy tắc | Mở hồ sơ tranh chấp/rủi ro; xử lý theo quy định và thời hạn áp dụng |

Ngân hàng cần phân biệt “không có hold” với “không có authorization” và “không có căn cứ giao dịch”. Ba kết luận này có hệ quả nghiệp vụ khác nhau.

## 4. Dữ liệu cần đối chiếu giữa authorization và clearing

Tìm kiếm theo một mã duy nhất có thể không đủ. Dữ liệu cần liên kết từ giao dịch thẻ, hệ thống authorization, mạng thanh toán, clearing và sổ cái.

| Nhóm dữ liệu | Trường có thể cần | Mục đích |
|---|---|---|
| Thẻ | Token/PAN tham chiếu đã che, mã thẻ nội bộ, loại thẻ | Xác định đúng thẻ và chủ thể |
| Chủ thẻ | CIF, tài khoản/hợp đồng tín dụng liên kết | Xác định tài khoản hoặc hạn mức chịu tác động |
| Authorization | Mã authorization, STAN, RRN, thời điểm, kết quả, số tiền và loại tiền | Tìm khoản giữ hoặc phản hồi cấp phép gốc |
| Clearing | ARN/financial reference, mã batch, ngày presentment, ngày giao dịch, số tiền | Nhận diện bản ghi tài chính cần quyết toán |
| Merchant | Tên, mã merchant, MCC, quốc gia, đơn vị chấp nhận | Kiểm tra bản chất và nơi phát sinh |
| Acquirer/network | Mã ngân hàng thanh toán, mã mạng, dữ liệu stand-in nếu có | Xác định tuyến và nguồn chấp thuận |
| Token/thiết bị | Token requestor, thiết bị hoặc phương thức xác thực theo phạm vi được phép | Ánh xạ giao dịch token hóa |
| Tiền tệ | Tiền tệ giao dịch, tiền tệ quyết toán, tỷ giá và phí | Kiểm tra chênh lệch quy đổi |
| Reversal/adjustment | Mã tham chiếu giao dịch gốc, số tiền đảo, thời điểm | Xác định hold đã được giải phóng hay giao dịch đã bị đảo |
| Sổ cái | Mã journal, tài khoản Nợ/Có, số tiền, ngày giá trị | Xác nhận tác động tài chính đã ghi |
| Tra soát | Mã hồ sơ, reason code, chứng từ, kết quả xử lý | Quản lý tranh chấp và quyết định cuối |

Không đưa đầy đủ PAN hoặc dữ liệu xác thực nhạy cảm vào báo cáo nghiệp vụ. Chỉ sử dụng định danh đã che hoặc mã tham chiếu được phép.

### Thứ tự tra cứu gợi ý

1. Tìm theo ARN hoặc mã financial reference của presentment.
2. Tìm theo RRN/STAN, mã authorization và ngày giờ giao dịch.
3. Đối chiếu token/thẻ, merchant, acquirer và số tiền.
4. Kiểm tra authorization nội bộ, stand-in, reversal và lịch sử hết hạn hold.
5. Kiểm tra các presentment khác đã dùng cùng authorization.
6. Kiểm tra journal và sao kê settlement để xác định giao dịch đã được ghi sổ chưa.

Nếu dữ liệu không đủ để kết luận, giữ trạng thái ngoại lệ. Không tự tạo authorization giả hoặc gắn presentment vào một hold chỉ vì số tiền giống nhau.

## 5. Quy trình xử lý tại ngân hàng phát hành

Khi nhận presentment không có hold tương ứng, ngân hàng phát hành cần xác định giao dịch có hợp lệ theo quy tắc mạng, hợp đồng thẻ và chính sách rủi ro hay không.

### Bước 1: kiểm tra tính đầy đủ của presentment

- Có đủ mã mạng, acquirer, merchant, ngày giao dịch, ngày quyết toán và loại tiền không?
- Có mã tham chiếu tài chính duy nhất hoặc thông tin truy vết tương đương không?
- Số tiền có hợp lệ về định dạng, dấu, đơn vị và loại giao dịch không?
- Có dữ liệu reversal, adjustment, partial capture hoặc giao dịch gốc liên quan không?
- Bản tin có phải bản gửi lại của một presentment đã nhận không?

Nếu thiếu dữ liệu bắt buộc, xử lý theo quy tắc tiếp nhận và ngoại lệ clearing. Không tự bổ sung giá trị nghiệp vụ từ giao dịch gần giống.

### Bước 2: tìm nguyên nhân thiếu hold

Kiểm tra authorization nội bộ, dữ liệu mạng/stand-in, hold hết hạn, reversal, token mapping và loại giao dịch. Cần lưu kết quả tìm kiếm cùng nguồn dữ liệu và thời điểm tra cứu để có thể giải thích quyết định.

### Bước 3: xác định nghĩa vụ và quyền xử lý

Xác định giao dịch có nằm trong quy tắc mà ngân hàng phát hành phải thanh toán hay không; có quyền từ chối/chargeback không; có dấu hiệu giao dịch không được phép hoặc presentment quá hạn không. Không tự động từ chối một khoản hợp lệ chỉ vì hệ thống chưa có hold.

### Bước 4: kiểm tra số dư/hạn mức và tác động ghi sổ

Đối với thẻ ghi nợ, kiểm tra số dư khả dụng hiện tại, trạng thái tài khoản, thỏa thuận thấu chi và quy tắc xử lý khoản clearing đến. Đối với thẻ tín dụng, kiểm tra hạn mức tổng, dư nợ, hạn mức khả dụng và cách xử lý giao dịch vượt hạn mức do presentment đến muộn.

Số dư/hạn mức là dữ liệu quan trọng để xác định cách thu nợ và xử lý ngoại lệ. Tuy nhiên, việc không còn đủ số dư sau khi giao dịch đã được chấp nhận theo quy tắc thanh toán không tự xóa nghĩa vụ settlement của ngân hàng phát hành.

### Bước 5: ghi sổ hoặc chuyển tra soát

- Nếu presentment hợp lệ và không trùng: ghi sổ theo quy tắc.
- Nếu cần xác minh thêm nhưng vẫn phải quyết toán theo quy tắc: ghi nhận đúng khoản phải trả/clearing và mở ngoại lệ tra soát riêng.
- Nếu có căn cứ từ chối: gửi phản hồi/chargeback đúng mã lý do và thời hạn.
- Nếu là bản trùng: loại bản ghi trùng, không tạo journal thứ hai.

### Bước 6: thông báo và theo dõi

Thông tin cho chủ thẻ phải phân biệt giao dịch đã ghi sổ, giao dịch đang tra soát, khoản hold đã giải phóng và khoản tiền thực tế bị ghi Nợ. Không thông báo “đã trừ tiền hai lần” khi mới có một presentment và một khoản giữ cũ đã được đối trừ.

## 6. Tác động số dư với thẻ ghi nợ khi không có hold

Với thẻ ghi nợ, hold thường làm giảm số dư khả dụng trước khi giao dịch được ghi sổ. Khi không có hold, số dư khả dụng có thể chưa giảm trong thời gian giữa giao dịch và presentment. Khi presentment hợp lệ được ghi sổ, tài khoản tiền gửi bị ghi Nợ.

### Ví dụ số dư

Tài khoản thanh toán có:

| Chỉ tiêu trước presentment | Số tiền |
|---|---:|
| Số dư sổ cái | 15.000.000 VND |
| Hold đang tồn tại khác | 2.000.000 VND |
| Số dư khả dụng | 13.000.000 VND |

Một giao dịch offline 5.000.000 VND đến clearing nhưng không có hold. Nếu presentment hợp lệ và được ghi sổ:

- Số dư sổ cái giảm từ 15.000.000 xuống 10.000.000 VND.
- Hold khác vẫn là 2.000.000 VND.
- Số dư khả dụng sau ghi sổ là 8.000.000 VND.

Không trừ 5.000.000 VND khỏi số dư khả dụng hai lần. Vì trước đó không có hold cho giao dịch này, khoản ghi Nợ khi posting là tác động đầu tiên của nó lên số dư tài khoản.

### Bút toán minh họa

Giả sử presentment 5.000.000 VND được chấp nhận và ghi Nợ tài khoản khách hàng:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-CARD-01 | Tiền gửi khách hàng | 5.000.000 |  |
| JRN-CARD-01 | Phải trả tổ chức thẻ/clearing |  | 5.000.000 |

Khoản giữ không có journal riêng trong ví dụ này. Nếu giao dịch đã có hold ở một hệ thống khác nhưng không được ánh xạ, ngân hàng phải tìm và giải phóng/đối trừ hold đúng một lần khi posting.

### Khi số dư khả dụng không đủ

Giả sử số dư sổ cái trước posting là 3.000.000 VND, không có hold hoặc phong tỏa khác và presentment hợp lệ là 5.000.000 VND. Số dư khả dụng trước posting là 3.000.000 VND; giao dịch vượt số dư 2.000.000 VND.

Ngân hàng phải áp dụng điều khoản tài khoản và quy tắc settlement:

- Nếu tài khoản có thấu chi được cấp, ghi nhận phần sử dụng thấu chi trong hạn mức và tính phí/lãi theo thỏa thuận.
- Nếu sản phẩm/quy tắc cho phép xử lý khoản phải thu âm hoặc số dư âm, ghi nhận phần thiếu vào đúng tài khoản/tiểu khoản phải thu và theo dõi thu hồi.
- Nếu không có quyền tạo thấu chi, không tự ý biến phần thiếu thành khoản vay mới; xử lý theo chính sách tài khoản, nghĩa vụ settlement và quy trình thu hồi nợ được phê duyệt.
- Nếu giao dịch có căn cứ từ chối theo quy tắc mạng, thực hiện dispute/chargeback đúng hạn; không thay thế bằng bút toán xóa nợ tùy tiện.

Bút toán minh họa khi sản phẩm cho phép ghi nhận phần thiếu 2.000.000 VND thành khoản phải thu thấu chi:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-CARD-02 | Tiền gửi khách hàng | 3.000.000 |  |
| JRN-CARD-02 | Phải thu thấu chi/khách hàng | 2.000.000 |  |
| JRN-CARD-02 | Phải trả tổ chức thẻ/clearing |  | 5.000.000 |

Ví dụ này giả định sản phẩm cho phép phát sinh khoản phải thu 2.000.000 VND. Nếu không có căn cứ hợp đồng/phê duyệt, không được tự áp dụng bút toán thấu chi này.

## 7. Tác động hạn mức với thẻ tín dụng khi không có hold

Với thẻ tín dụng, authorization hold thường làm giảm hạn mức khả dụng. Nếu không có hold, hạn mức có thể vẫn hiển thị chưa sử dụng trong khoảng thời gian trước khi clearing đến. Khi presentment hợp lệ được ghi sổ, dư nợ tăng và hạn mức khả dụng giảm.

### Ví dụ

Hợp đồng thẻ có hạn mức 50.000.000 VND, dư nợ đã ghi sổ 42.000.000 VND và không có hold cho giao dịch đang đến. Presentment hợp lệ là 6.000.000 VND:

- Hạn mức khả dụng trước posting: 8.000.000 VND.
- Dư nợ sau posting: 48.000.000 VND.
- Hạn mức khả dụng sau posting: 2.000.000 VND.

Nếu presentment là 10.000.000 VND, dư nợ sau posting thành 52.000.000 VND, vượt hạn mức 2.000.000 VND. Ngân hàng cần áp dụng điều khoản và quy tắc sản phẩm về giao dịch offline/stand-in hoặc presentment vượt hạn mức. Không tự giảm số tiền merchant đã present chỉ để làm dư nợ khớp hạn mức.

### Bút toán minh họa

Theo góc nhìn ngân hàng phát hành, presentment 6.000.000 VND làm tăng khoản phải thu chủ thẻ và nghĩa vụ thanh toán với tổ chức thẻ:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-CREDIT-01 | Phải thu chủ thẻ/dư nợ thẻ tín dụng | 6.000.000 |  |
| JRN-CREDIT-01 | Phải trả tổ chức thẻ/clearing |  | 6.000.000 |

Khi chủ thẻ thanh toán dư nợ, ngân hàng ghi giảm khoản phải thu theo nguồn tiền và quy tắc phân bổ thanh toán. Hạn mức khả dụng chỉ được cập nhật theo thời điểm ghi nhận khoản thanh toán được sản phẩm quy định.

### Presentment vượt hạn mức

Kiểm tra:

- Hạn mức tại thời điểm authorization (nếu có).
- Hạn mức hiện tại và các giao dịch đã ghi sổ.
- Giao dịch offline/stand-in có nằm trong giới hạn cho phép không.
- Có tip, incremental capture, điều chỉnh tỷ giá hoặc phí hợp lệ không.
- Điều khoản xử lý overlimit, phí và quyền sử dụng tiếp theo.

Giao dịch vượt hạn mức có thể làm phát sinh dư nợ vượt hạn mức theo điều khoản/quy tắc áp dụng. Việc ghi nhận khoản vượt, phí và hạn chế giao dịch tiếp theo phải được xử lý đúng chính sách; không tự tạo hạn mức mới hoặc xóa giao dịch đã quyết toán.

## 8. Presentment có số tiền khác khoản authorization/hold

Không có hold và số tiền presentment khác hold là hai vấn đề khác nhau. Khi tìm thấy authorization nhưng số tiền khác, cần xác định đây là điều chỉnh hợp lệ, capture một phần, capture bổ sung hay sai lệch.

| Trường hợp | Ví dụ | Cách kiểm tra |
|---|---|---|
| Presentment thấp hơn hold | Hold 3.000.000, capture 2.700.000 VND | Ghi sổ 2.700.000; giải phóng phần hold thừa theo quy tắc |
| Presentment bằng hold | Hold và capture đều 3.000.000 VND | Đối trừ hold và posting một lần |
| Presentment cao hơn hold do tip | Hold 1.000.000, hóa đơn cuối 1.150.000 VND | Kiểm tra loại merchant, giới hạn tip và quy tắc mạng |
| Incremental authorization | Khách sạn tăng thời gian lưu trú hoặc thuê xe kéo dài | Liên kết các authorization bổ sung và tổng capture |
| Partial capture nhiều lần | Một giao dịch mua được giao thành nhiều đợt | Đối chiếu tổng capture với số tiền được phép và số dư authorization |
| Chênh lệch tỷ giá | Giao dịch ngoại tệ, tiền quyết toán khác tiền giao dịch | Đối chiếu tỷ giá, ngày giá trị, phí và quy tắc chuyển đổi |
| Presentment vượt số tiền được phép | Không có căn cứ tip/điều chỉnh | Tra soát hoặc chargeback phần sai lệch theo quy tắc |

### Ví dụ capture thấp hơn hold

Merchant xin giữ 3.000.000 VND nhưng chỉ capture 2.700.000 VND. Khi posting:

- Ghi Nợ chủ thẻ 2.700.000 VND.
- Giải phóng 300.000 VND còn lại của hold.
- Không để 300.000 VND tiếp tục giảm số dư khả dụng sau khi giao dịch đã hoàn tất.

### Ví dụ tip cao hơn hold

Nhà hàng giữ 1.000.000 VND và present 1.150.000 VND sau khi cộng tip. Ngân hàng phải kiểm tra MCC/loại merchant và giới hạn cho phép của mạng. Nếu phần tip được phép và dữ liệu hợp lệ, ghi sổ số tiền presentment theo quy tắc; nếu vượt giới hạn, tranh chấp phần vượt theo cơ chế áp dụng. Không áp dụng một tỷ lệ tip chung cho mọi quốc gia và mạng thẻ.

### Một authorization, nhiều capture

Một authorization có thể hỗ trợ nhiều lần capture trong một số mô hình. Tổng capture phải được đối chiếu với số tiền authorization và các phần bổ sung hợp lệ. Khi một capture đã sử dụng một phần authorization, phần còn lại không được coi như một hold hoàn toàn mới. Nếu tổng capture vượt giới hạn, cần xác định căn cứ bổ sung hoặc chuyển ngoại lệ.

## 9. Hold đã bị reversal hoặc hết hạn nhưng presentment vẫn đến

Reversal là thông điệp yêu cầu giải phóng toàn bộ/một phần khoản giữ hoặc hủy hiệu lực cấp phép theo quy tắc. Reversal không nhất thiết đồng nghĩa merchant đã hủy việc bán hàng hoặc không còn quyền gửi presentment.

### Các trường hợp cần phân biệt

- **Void trước capture**: merchant hủy giao dịch trước khi hoàn tất; thường không nên có presentment hợp lệ cho khoản đã hủy, nhưng cần kiểm tra nếu clearing vẫn đến.
- **Authorization reversal**: giải phóng khoản giữ; giao dịch tài chính có thể vẫn xuất hiện nếu merchant đã capture hoặc có nghĩa vụ hợp lệ.
- **Hold hết hạn**: số dư khả dụng được khôi phục theo thời gian; presentment đến sau vẫn cần đánh giá theo thời hạn clearing và quy tắc.
- **Reversal sai tham chiếu**: hold có thể chưa được giải phóng hoặc bị giải phóng nhầm; cần tra cứu giao dịch gốc.
- **Presentment sau reversal**: kiểm tra thời điểm capture, nội dung bán hàng, quy tắc mạng và reason code; không tự động chấp nhận hoặc từ chối chỉ dựa vào reversal.

### Tác động lên số dư

Nếu hold 4.000.000 VND đã được reversal và số dư khả dụng đã tăng lại, presentment hợp lệ 4.000.000 VND đến sau sẽ làm giảm số dư khả dụng khi ghi Nợ. Ngân hàng không được vừa giữ lại hold cũ vừa ghi Nợ presentment, nếu không sẽ giảm khả dụng hai lần. Nếu hold đã được giải phóng đúng, posting chỉ tạo một tác động ghi sổ.

Nếu reversal bị gửi nhầm và hold vẫn tồn tại, ngân hàng cần đối chiếu authorization gốc, reversal và clearing để giải phóng hoặc đối trừ chính xác. Không giải phóng một khoản hold khác có cùng số tiền chỉ để bù.

## 10. Phân biệt presentment gửi lại với hai giao dịch độc lập

Một presentment có thể được truyền lại do lỗi kết nối hoặc xử lý batch. Hai lần mua riêng có thể có cùng thẻ, merchant, số tiền và ngày. Cần phân biệt theo định danh tài chính và bằng chứng giao dịch, không chỉ dựa vào số tiền.

### Một presentment bị gửi lại

Chủ thẻ mua hàng 2.400.000 VND tại merchant M. Giao dịch được chấp nhận và sau đó presentment được gửi đến ngân hàng phát hành. Do batch không nhận được phản hồi kỹ thuật, cùng bản ghi clearing được gửi lại:

| Dấu vết | Bản tin đầu | Bản tin gửi lại |
|---|---|---|
| Mã thẻ tham chiếu | CARD-01 | CARD-01 |
| ARN/financial reference | ARN-7001 | ARN-7001 |
| RRN/STAN | RRN-7001 | RRN-7001 |
| Merchant | M-100 | M-100 |
| Ngày giao dịch | 15/12/2026 | 15/12/2026 |
| Số tiền | 2.400.000 VND | 2.400.000 VND |
| Mã batch/request | BATCH-01 | BATCH-02 |
| Tác động ghi sổ | Một journal 2.400.000 | Không tạo journal thứ hai |

Mã batch hoặc request khác nhau không đủ để chứng minh giao dịch tài chính mới. Nếu ARN/financial reference và dữ liệu giao dịch gốc trùng khớp, hệ thống phải trả kết quả đã xử lý hoặc loại bản tin trùng.

### Hai giao dịch mua độc lập

Chủ thẻ mua hai món hàng riêng, mỗi món 2.400.000 VND, tại cùng merchant và cùng ngày. Hai giao dịch có hai mã authorization/financial reference và hai chứng từ bán hàng:

| Dấu vết | Giao dịch 1 | Giao dịch 2 |
|---|---|---|
| ARN/financial reference | ARN-7001 | ARN-7002 |
| RRN/STAN | RRN-7001 | RRN-7002 |
| Thời điểm | 10:05 | 10:18 |
| Số tiền | 2.400.000 VND | 2.400.000 VND |
| Chứng từ | Receipt-01 | Receipt-02 |
| Tác động tài chính | Ghi Nợ 2.400.000 | Ghi Nợ thêm 2.400.000 |

Nếu hai giao dịch đều hợp lệ, tổng số tiền ghi Nợ là 4.800.000 VND. Không loại một giao dịch chỉ vì hai khoản có cùng số tiền và merchant.

### Các tiêu chí so sánh

- ARN/financial reference và mã giao dịch gốc.
- RRN/STAN và mã authorization nếu có.
- Merchant, terminal, acquirer và MCC.
- Thời điểm, ngày giao dịch, ngày clearing và loại tiền.
- Số tiền, tip, phí và dữ liệu điều chỉnh.
- Chứng từ bán hàng hoặc bằng chứng hai lần mua riêng.
- Số lượng journal đã tạo và số dòng settlement.

Nếu một presentment đã ghi sổ nhưng bản tin được gửi lại, không tạo thêm ghi Nợ/dư nợ. Nếu có hai presentment độc lập, xử lý riêng khi mỗi giao dịch có căn cứ. Nếu chưa phân biệt được, đưa vào hàng đợi nghi trùng và giữ trạng thái đối soát; không tự gộp.

## 11. Giao dịch offline, stand-in và trách nhiệm quyết toán

Một số giao dịch thẻ được chấp nhận mà ngân hàng phát hành không trực tiếp cấp phép trực tuyến. Điều kiện này có thể đến từ khả năng offline của thiết bị, ngưỡng chấp nhận, quy tắc của mạng hoặc cơ chế stand-in.

### Giao dịch offline

Thiết bị/merchant có thể chấp nhận giao dịch trong phạm vi cho phép khi không kết nối trực tuyến với ngân hàng phát hành. Presentment được gửi sau. Ngân hàng cần kiểm tra:

- Loại thiết bị/phương thức giao dịch có cho phép offline không.
- Dữ liệu chip/terminal và chỉ báo giao dịch offline theo định dạng mạng.
- Giá trị giao dịch và giới hạn áp dụng.
- Ngày giao dịch, ngày gửi clearing và thời hạn presentment.
- Dấu hiệu giả mạo hoặc giao dịch vượt điều kiện chấp nhận.

Việc không có hold là đặc điểm của luồng offline; không phải bằng chứng tự thân cho thấy giao dịch không hợp lệ.

### Stand-in processing

Stand-in là cơ chế một bên được mạng hoặc hệ thống thanh toán ủy quyền phản hồi thay issuer khi issuer không sẵn sàng. Ngân hàng cần tra cứu:

- Giao dịch có được đánh dấu stand-in không.
- Mức tiền/loại giao dịch có nằm trong giới hạn stand-in không.
- Các tham số rủi ro và trạng thái thẻ tại thời điểm xử lý.
- Mã phản hồi và dữ liệu authorization do bên stand-in cung cấp.
- Trách nhiệm phân bổ rủi ro theo hợp đồng mạng.

Nếu dữ liệu stand-in cho thấy giao dịch đã được chấp nhận hợp lệ, việc không có bản ghi authorization nội bộ không đủ để loại presentment.

### Trách nhiệm của các bên

| Bên | Trách nhiệm nghiệp vụ |
|---|---|
| Chủ thẻ | Bảo quản thẻ/thông tin xác thực; kiểm tra sao kê; thông báo giao dịch không được phép theo thời hạn |
| Đơn vị chấp nhận | Tuân thủ quy tắc chấp nhận, xác thực, capture và gửi presentment |
| Ngân hàng thanh toán/acquirer | Kiểm tra dữ liệu merchant, gửi clearing và xử lý tra soát theo vai trò |
| Tổ chức thẻ/mạng | Quy định định dạng, thời hạn, stand-in, clearing, settlement và dispute |
| Ngân hàng phát hành | Quản lý thẻ, authorization/hold, ghi sổ chủ thẻ, tra soát và nghĩa vụ settlement |

Việc phân bổ trách nhiệm cuối cùng phụ thuộc quy tắc mạng, hợp đồng thành viên, luật áp dụng và bằng chứng giao dịch. Không suy luận rằng issuer luôn phải chịu mọi presentment không có hold, hoặc merchant luôn chịu mọi rủi ro offline.

## 12. Presentment trùng, sai dữ liệu và giao dịch không được phép

Khi presentment không có hold, cần kiểm tra đồng thời khả năng giao dịch trùng và khả năng giao dịch không được phép.

### Presentment trùng

Nếu cùng một giao dịch tài chính được gửi hai lần:

- Nhận diện bản ghi gốc bằng ARN/financial reference và các trường liên quan.
- Kiểm tra journal đã ghi sổ.
- Giữ một bản ghi có hiệu lực và đánh dấu bản còn lại là trùng.
- Không tạo thêm khoản phải trả, ghi Nợ chủ thẻ hoặc phí.
- Lưu cả hai lần nhận để phục vụ kiểm toán/tra soát.

### Sai dữ liệu nhưng có thể sửa

Nếu presentment có lỗi định dạng hoặc tham chiếu nhưng bản chất giao dịch xác định được, xử lý theo quy tắc sửa chữa dữ liệu của mạng. Mọi thay đổi phải lưu dữ liệu gốc, dữ liệu sửa, căn cứ và người duyệt. Không tự đổi số tiền hoặc merchant để ép khớp authorization.

### Giao dịch không được phép hoặc sai quy tắc

Nếu chủ thẻ phủ nhận giao dịch, giao dịch không đáp ứng điều kiện offline/stand-in, presentment quá hạn hoặc có sai lệch không được phép:

- Tiếp nhận khiếu nại và xác thực người khiếu nại.
- Thu thập dữ liệu authorization, clearing, xác thực và merchant.
- Xác định reason code và thời hạn dispute/chargeback áp dụng.
- Xem xét ghi nhận tạm thời/hoàn tạm theo quy định và chính sách.
- Theo dõi kết quả dispute, phí và bút toán cuối.

Không tự động xóa giao dịch đã ghi sổ chỉ vì chủ thẻ gọi điện phản ánh. Cũng không trì hoãn quyền khiếu nại của khách hàng chỉ vì giao dịch không có hold.

## 13. Phí, tỷ giá và số tiền quyết toán

Số tiền trên authorization, presentment, settlement và sao kê có thể khác nhau do tiền tệ và thời điểm quy đổi.

### Phân biệt các số tiền

| Thành phần | Ý nghĩa |
|---|---|
| Số tiền authorization | Số tiền được yêu cầu cấp phép; có thể chỉ là ước tính |
| Số tiền hold | Số tiền thực tế được dành trước trên tài khoản/hạn mức |
| Số tiền capture/presentment | Số tiền merchant gửi yêu cầu thanh toán |
| Số tiền settlement | Số tiền được quyết toán giữa các thành viên sau quy tắc quy đổi/phí |
| Số tiền ghi sổ chủ thẻ | Số tiền ghi Nợ tài khoản hoặc ghi tăng dư nợ theo quy tắc sản phẩm |
| Phí/chênh lệch | Phí mạng, phí giao dịch, phí ngoại tệ hoặc điều chỉnh được phép |

### Ví dụ giao dịch ngoại tệ

Chủ thẻ thực hiện giao dịch 100 USD. Giả sử ngân hàng phát hành áp dụng tỷ giá quy đổi theo điều khoản là 25.200 VND/USD tại thời điểm ghi sổ:

\[
100 \times 25.200 = 2.520.000\text{ VND}
\]

Nếu phí giao dịch ngoại tệ theo biểu phí là 1% trên số tiền quy đổi:

\[
2.520.000 \times 1\% = 25.200\text{ VND}
\]

Tổng ghi Nợ giả định là 2.545.200 VND. Ngân hàng phải lưu số tiền giao dịch gốc, tiền tệ settlement, tỷ giá, thời điểm áp dụng và phí. Không lấy tỷ giá hiển thị lúc authorization làm tỷ giá cuối nếu điều khoản quy định tỷ giá tại thời điểm khác.

Nếu presentment đến muộn và tỷ giá thay đổi, số tiền VND ghi sổ có thể khác giá trị ước tính trước đó. Đây không tự động là ghi Nợ trùng; cần đối chiếu tỷ giá và quy tắc chuyển đổi.

## 14. Trạng thái xử lý và quản lý ngoại lệ

Trạng thái giao dịch tài chính phải tách khỏi trạng thái hold. Một giao dịch có thể không còn hold nhưng vẫn đang chờ clearing hoặc đã được ghi sổ.

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Chưa có authorization | Không tìm thấy phản hồi cấp phép | Tìm stand-in/offline hoặc xác định nguyên nhân |
| Đã cấp phép, chưa có hold | Có phản hồi nhưng chưa ghi nhận khoản giữ | Kiểm tra lỗi đồng bộ và quy tắc sản phẩm |
| Hold còn hiệu lực | Tiền/hạn mức đang được giữ | Chờ presentment, reversal hoặc hết hạn |
| Hold đã reversal | Khoản giữ đã được giải phóng theo thông điệp | Kiểm tra presentment sau reversal |
| Hold hết hạn | Khoản giữ đã được giải phóng theo thời gian | Tiếp tục đối chiếu clearing nếu presentment đến |
| Presentment mới nhận | Có dữ liệu tài chính đến | Kiểm tra định dạng, trùng và căn cứ |
| Chờ đối chiếu authorization | Chưa tìm được hold/authorization khớp | Tra cứu mạng, stand-in, token và tham chiếu |
| Đã ghi sổ | Số dư/dư nợ đã thay đổi | Đối chiếu settlement và sao kê |
| Đang tranh chấp | Có căn cứ nghi ngờ hoặc khiếu nại | Theo dõi reason code, thời hạn và chứng từ |
| Bị chargeback/từ chối | Có kết quả dispute theo quy tắc | Ghi nhận khoản điều chỉnh và phí liên quan |
| Presentment trùng | Đã nhận bản tin trùng giao dịch tài chính | Không tạo journal mới |
| Chưa rõ kết quả | Chưa xác định ghi sổ/settlement hoặc bản tin đã được xử lý chưa | Tra cứu mã gốc; không gửi lại như giao dịch mới |

## 15. Đối soát cuối ngày

Đối soát phải nối authorization, hold, reversal, presentment, settlement và journal. Nếu không có hold, khoản presentment vẫn phải có kết quả phân loại và bằng chứng quyết định.

### Dữ liệu đối chiếu

1. Nhật ký authorization nội bộ và phản hồi từ mạng/stand-in.
2. Danh sách hold đang mở, hold hết hạn và reversal.
3. File clearing/presentment và các bản tin gửi lại.
4. Báo cáo settlement của tổ chức thẻ/acquirer.
5. Journal ghi Nợ tài khoản tiền gửi hoặc ghi tăng dư nợ tín dụng.
6. Tài khoản clearing/phải trả tổ chức thẻ và tài khoản nostro.
7. Phí, tỷ giá và chênh lệch quy đổi.
8. Danh sách presentment không có hold và kết quả phân loại.
9. Danh sách presentment trùng, bị từ chối, tranh chấp hoặc chưa rõ.
10. Sao kê và khiếu nại của chủ thẻ.

### Câu hỏi đối soát

- Có presentment nào không có hold nhưng thuộc luồng offline/stand-in hợp lệ không?
- Có authorization gốc nhưng hold đã hết hạn hoặc bị reversal không?
- Có hold nào nằm dưới mã tham chiếu khác do token hoặc mapping không?
- Số tiền presentment có khớp capture và giới hạn điều chỉnh không?
- Một authorization có nhiều capture; tổng capture có hợp lệ không?
- Có presentment nào bị gửi lại và đã ghi sổ trước đó không?
- Hai presentment giống số tiền có phải hai lần mua độc lập không?
- Tổng ghi Nợ tài khoản/dư nợ có khớp clearing và settlement không?
- Khoản giữ nào chưa được giải phóng sau posting/reversal?
- Có presentment chưa rõ căn cứ, chưa có journal hoặc chưa có settlement không?
- Phí/tỷ giá được áp dụng đúng điều khoản và thời điểm không?

### Công thức kiểm soát số dư

Với thẻ ghi nợ, khi presentment không có hold và được ghi sổ:

\[
\text{Số dư sổ cái sau posting}
= \text{Số dư sổ cái trước posting}
- \text{Số tiền ghi Nợ}
\]

Số dư khả dụng cần tính thêm các khoản giữ khác còn hiệu lực:

\[
\text{Số dư khả dụng}
= \text{Số dư sổ cái}
- \text{Hold còn hiệu lực}
- \text{Khoản phong tỏa/nghĩa vụ khác}
\]

Không trừ một hold đã hết hạn hoặc đã được giải phóng. Không trừ thêm một hold cho cùng giao dịch nếu presentment đã được ghi Nợ và hold đã được đối trừ.

Với thẻ tín dụng:

\[
\text{Hạn mức khả dụng}
= \text{Hạn mức tổng}
- \text{Dư nợ đã ghi sổ}
- \text{Hold còn hiệu lực}
- \text{Khoản chiếm dụng hợp lệ khác}
\]

Presentment được ghi sổ làm tăng dư nợ; nếu hold tương ứng không còn tồn tại, chỉ cập nhật dư nợ một lần. Không vừa giữ lại hold cũ vừa giảm hạn mức do posting cho cùng giao dịch.

## 16. Giao dịch chưa rõ kết quả và kiểm soát tải cao

Khi tải lớn, presentment có thể đến trước khi hệ thống đồng bộ xong authorization hoặc hold; file clearing có thể được gửi lại; nhiều giao dịch cùng merchant có thể có số tiền giống nhau. Ngân hàng phải duy trì hàng đợi ngoại lệ có định danh và trạng thái rõ.

### Độ trễ cần đo

- Thời gian nhận file clearing và xác nhận batch.
- Thời gian tìm authorization/hold/reversal tương ứng.
- Thời gian phân loại presentment không có hold.
- Thời gian kiểm tra trùng và tính hợp lệ số tiền.
- Thời gian ghi sổ và cập nhật số dư/hạn mức.
- Thời gian đối chiếu settlement và journal.
- Thời gian mở, phân công và xử lý ngoại lệ/chargeback.

SLA cần có P95/P99 theo kích thước batch, mạng thẻ và loại giao dịch. Ví dụ minh họa, kiểm tra trùng và đối chiếu tham chiếu nội bộ cho một presentment có thể đặt mục tiêu P95 không quá 2 giây, P99 không quá 5 giây trong tải mục tiêu; thời gian chờ dữ liệu từ mạng/đối tác cần SLA riêng. Đây là ngưỡng ví dụ để mô tả cách đặt yêu cầu, không phải chuẩn chung cho mọi ngân hàng.

### Kiểm soát số dư khi nhiều presentment đồng thời

- Mỗi presentment tài chính chỉ được ghi sổ một lần theo định danh giao dịch gốc.
- Nhiều giao dịch độc lập cùng thẻ phải cạnh tranh cùng số dư/hạn mức tổng.
- Presentment không có hold không được tự tạo một hold hồi tố rồi đồng thời ghi Nợ.
- Hold cũ phải được đối trừ hoặc giải phóng đúng một lần.
- Không dùng số dư khả dụng cũ để chấp nhận nhiều giao dịch vượt khả năng tài khoản.
- Giao dịch offline/stand-in phải được áp dụng giới hạn và quy tắc rủi ro tương ứng.
- Giao dịch chưa rõ phải nằm trong danh sách ngoại lệ, không bị bỏ qua khi batch hoàn tất.
- Không tạo lại presentment như giao dịch mới khi chỉ đang retry truyền nhận.

### Quy trình sau timeout hoặc gián đoạn

1. Giữ mã batch, ARN/financial reference và mã giao dịch gốc.
2. Kiểm tra batch đã được nhận và ghi sổ đến đâu.
3. So sánh danh sách presentment với journal đã tạo.
4. Xác định presentment nào chưa xử lý, đã xử lý hoặc bị gửi lại.
5. Tra cứu authorization/hold/reversal cho các khoản chưa khớp.
6. Ghi sổ hoặc loại trùng theo kết quả, không phát sinh hiệu ứng lần hai.
7. Đối chiếu tổng clearing, settlement và tài khoản phải trả.
8. Giữ các khoản chưa rõ với người phụ trách, lý do và thời hạn.

## 17. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| CT-01 | Presentment đến không có hold | Hệ thống phân loại ngoại lệ; không tự động từ chối chỉ vì thiếu hold |
| CT-02 | Giao dịch offline hợp lệ | Kiểm tra chỉ báo offline, giới hạn và dữ liệu mạng; ghi sổ theo quy tắc |
| CT-03 | Giao dịch stand-in | Tra cứu dữ liệu stand-in và giới hạn; không kết luận chưa cấp phép chỉ vì thiếu bản ghi nội bộ |
| CT-04 | Authorization có hold đã hết hạn | Xác định hold đã giải phóng; đánh giá presentment độc lập theo thời hạn/quy tắc |
| CT-05 | Hold đã reversal | Đối chiếu reversal với giao dịch gốc; không coi reversal tự động hủy nghĩa vụ mua bán |
| CT-06 | Tham chiếu authorization không khớp | Tra cứu ARN/RRN/STAN/token/merchant và không gắn nhầm hold |
| CT-07 | Presentment thấp hơn hold | Ghi sổ số tiền hợp lệ và giải phóng phần hold thừa |
| CT-08 | Presentment bằng hold | Đối trừ hold và posting một lần; không giảm khả dụng hai lần |
| CT-09 | Presentment cao hơn hold do tip/điều chỉnh | Kiểm tra loại merchant, giới hạn và quy tắc; xử lý phần chênh đúng |
| CT-10 | Một authorization có nhiều capture | Tổng capture được kiểm soát theo số tiền/điều kiện được phép |
| CT-11 | Presentment vượt căn cứ | Chuyển tra soát/chargeback theo reason code và thời hạn |
| CT-12 | Thẻ ghi nợ không có hold | Khi posting hợp lệ, ghi Nợ tài khoản một lần và cập nhật số dư khả dụng |
| CT-13 | Số dư khả dụng không đủ | Áp dụng đúng thấu chi/khoản phải thu/điều khoản; không tự tạo khoản vay trái phép |
| CT-14 | Thẻ tín dụng không có hold | Khi posting hợp lệ, tăng dư nợ và giảm hạn mức khả dụng một lần |
| CT-15 | Presentment vượt hạn mức | Áp dụng điều khoản overlimit và quy tắc mạng; không tự giảm số tiền |
| CT-16 | Presentment gửi lại cùng giao dịch | Nhận diện ARN/financial reference; không tạo journal hoặc ghi Nợ lần hai |
| CT-17 | Hai giao dịch độc lập cùng số tiền | Giữ hai định danh riêng và ghi sổ riêng nếu cả hai hợp lệ |
| CT-18 | Dữ liệu clearing thiếu hoặc mâu thuẫn | Đưa vào ngoại lệ/suspense theo quy tắc; lưu lý do và người phụ trách |
| CT-19 | Giao dịch chủ thẻ phủ nhận | Mở dispute, lưu bằng chứng và áp dụng thời hạn/reason code |
| CT-20 | Phí/tỷ giá khác thời điểm authorization | Tính theo điều khoản; lưu tiền tệ, tỷ giá, thời điểm và phí |
| CT-21 | Đối soát cuối ngày | Authorization, hold, reversal, presentment, settlement và journal khớp hoặc có ngoại lệ |
| CT-22 | Tải cao | P95/P99 đạt SLA; không ghi Nợ trùng, không giữ hold trùng và không bỏ sót ngoại lệ |
| CT-23 | Khôi phục sau gián đoạn | So sánh batch với journal theo mã gốc trước khi chạy lại; retry không tạo giao dịch mới |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — presentment offline không có hold**

- Tài khoản ghi nợ có số dư sổ cái 15.000.000 VND và hold khác 2.000.000 VND.
- Presentment offline hợp lệ 5.000.000 VND đến mà không có hold tương ứng.
- Kết quả đạt: ghi Nợ 5.000.000 VND; số dư sổ cái còn 10.000.000 VND; số dư khả dụng còn 8.000.000 VND; không tạo hold hồi tố và không ghi Nợ hai lần.

**Tình huống 2 — hold hết hạn, presentment đến muộn**

- Authorization trước đó giữ 3.000.000 VND; hold đã hết hạn và được giải phóng.
- Presentment hợp lệ 2.700.000 VND đến sau.
- Kết quả đạt: đánh giá presentment theo quy tắc; ghi sổ 2.700.000 VND nếu hợp lệ; không giữ lại khoản hold đã hết hạn.

**Tình huống 3 — presentment vượt hold do tip**

- Nhà hàng đã giữ 1.000.000 VND và present 1.150.000 VND.
- Kết quả đạt: kiểm tra MCC/giới hạn tip; ghi số tiền được phép hoặc tranh chấp phần vượt theo quy tắc; không tự áp dụng tỷ lệ chung.

**Tình huống 4 — presentment bị gửi lại**

- ARN-7001 trị giá 2.400.000 VND đã ghi sổ; batch sau gửi lại cùng ARN và RRN.
- Kết quả đạt: nhận diện bản trùng; giữ một journal và không ghi Nợ lần hai.

**Tình huống 5 — hai giao dịch độc lập cùng số tiền**

- Hai lần mua riêng tại cùng merchant, mỗi lần 2.400.000 VND, có ARN và chứng từ khác nhau.
- Kết quả đạt: ghi nhận hai giao dịch riêng; tổng ghi Nợ 4.800.000 VND nếu cả hai hợp lệ.

**Tình huống 6 — thẻ tín dụng không có hold và presentment vượt hạn mức**

- Hạn mức 50.000.000 VND, dư nợ 42.000.000 VND, không có hold; presentment hợp lệ 10.000.000 VND đến.
- Kết quả đạt: ghi nhận dư nợ 52.000.000 VND nếu quy tắc yêu cầu thanh toán; xử lý phần vượt 2.000.000 VND theo điều khoản overlimit và chính sách; không tự xóa presentment.

## 18. Checklist xử lý presentment không có hold

Khi nhận giao dịch đến clearing mà không tìm thấy hold, cần xác nhận:

1. Presentment có đủ ARN/financial reference, RRN/STAN, merchant, acquirer, số tiền và loại tiền không?
2. Đây là giao dịch offline, stand-in, giao dịch đặc thù hay có authorization trực tuyến?
3. Có authorization gốc nhưng hold đã hết hạn hoặc bị reversal không?
4. Có hold nằm dưới tham chiếu khác do token hoặc mapping không?
5. Có partial capture, incremental authorization, tip hoặc điều chỉnh số tiền không?
6. Tổng capture có nằm trong giới hạn và quy tắc áp dụng không?
7. Presentment có bị gửi lại và đã ghi sổ trước đó không?
8. Hai presentment giống số tiền có phải hai giao dịch độc lập không?
9. Tài khoản ghi nợ còn số dư/thấu chi được phép hay thẻ tín dụng còn hạn mức nào?
10. Bút toán ghi Nợ/dư nợ và clearing/settlement có khớp không?
11. Hold cũ có được đối trừ/giải phóng đúng một lần không?
12. Có căn cứ dispute/chargeback hoặc giao dịch không được phép không?
13. Phí, tỷ giá và ngày giá trị có đúng điều khoản không?
14. Ngoại lệ chưa rõ có mã tham chiếu, người phụ trách và thời hạn xử lý không?
15. Sau retry hoặc khôi phục batch, có phát sinh journal/ghi Nợ trùng không?

Một presentment không có hold chỉ được xử lý đúng khi ngân hàng xác định được **vì sao không có khoản giữ, giao dịch có căn cứ quyết toán hay không, số tiền phải ghi sổ, tài khoản/hạn mức chịu tác động và cách đối soát với settlement**. Không có hold không đồng nghĩa không có nghĩa vụ thanh toán; nhưng một presentment không đủ căn cứ hoặc bị gửi trùng cũng không được ghi sổ thêm lần nữa.
