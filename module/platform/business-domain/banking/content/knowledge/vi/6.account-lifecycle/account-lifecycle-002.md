# Tài khoản chưa kích hoạt, đang hoạt động và tạm ngừng

## 1. Ý nghĩa của trạng thái tài khoản trong nghiệp vụ ngân hàng

Trạng thái tài khoản cho biết ngân hàng đang cho phép tài khoản tham gia những nghiệp vụ nào tại một thời điểm. Trạng thái này ảnh hưởng trực tiếp đến khả năng ghi nợ, ghi có, sử dụng kênh giao dịch, thu phí, trả lãi, xử lý lệnh định kỳ và thực hiện các nghĩa vụ liên quan.

Ba trạng thái cần phân biệt trong vòng đời tài khoản là:

- **Chưa kích hoạt:** tài khoản đã được tạo hoặc đã hoàn tất một phần quy trình mở, nhưng chưa được đưa vào sử dụng theo điều kiện sản phẩm.
- **Đang hoạt động:** tài khoản đã đáp ứng điều kiện kích hoạt và được phép thực hiện các nghiệp vụ trong phạm vi hợp đồng, hạn mức và quyền hiện hành.
- **Tạm ngừng:** ngân hàng tạm thời hạn chế một phần hoặc toàn bộ hoạt động của tài khoản theo yêu cầu hợp lệ, quyết định có thẩm quyền, điều kiện kiểm soát hoặc quy tắc sản phẩm.

Trạng thái không chỉ là nhãn hiển thị. Nó là căn cứ để quyết định giao dịch nào được tiếp nhận, giao dịch nào được ghi sổ, khoản tiền nào khả dụng và khoản nào phải chờ xử lý. Khi thay đổi trạng thái, ngân hàng cần xác định ảnh hưởng đến từng hướng giao dịch và từng loại nghiệp vụ, không chỉ đổi một trường trạng thái rồi để các giao dịch đang chờ tự xử lý theo mặc định.

### 1.1. Phân biệt trạng thái tài khoản với trạng thái khách hàng và kênh

Một khách hàng có thể có nhiều tài khoản với trạng thái khác nhau. Hồ sơ khách hàng có thể hoạt động nhưng một tài khoản cụ thể đang tạm ngừng; tài khoản thanh toán có thể hoạt động trong khi thẻ gắn với tài khoản bị khóa; một kênh ngân hàng số có thể bị vô hiệu hóa trong khi khách hàng vẫn giao dịch tại quầy.

| Đối tượng | Trạng thái mô tả điều gì? | Ví dụ |
|---|---|---|
| Hồ sơ khách hàng | Điều kiện định danh và phục vụ khách hàng | Hồ sơ KYC cần cập nhật hoặc đang hoạt động |
| Tài khoản | Khả năng ghi nợ, ghi có và tham gia các nghiệp vụ của tài khoản | Tài khoản chưa kích hoạt, đang hoạt động hoặc tạm ngừng |
| Thẻ | Khả năng sử dụng công cụ thanh toán | Thẻ chưa kích hoạt, bị khóa hoặc hết hạn |
| Kênh giao dịch | Khả năng truy cập một kênh cụ thể | Ngân hàng số bị khóa nhưng tài khoản vẫn nhận tiền |
| Sản phẩm tiền gửi/khoản vay | Tình trạng hợp đồng và nghĩa vụ sản phẩm | Tiền gửi đang trong kỳ hạn, khoản vay quá hạn hoặc đã tất toán |

Không được suy ra tài khoản đã tạm ngừng chỉ vì thẻ bị khóa, hoặc suy ra mọi tài khoản của khách hàng bị tạm ngừng chỉ vì một tài khoản bị hạn chế. Ngược lại, khi có quyết định ở cấp khách hàng hoặc yêu cầu pháp lý áp dụng cho nhiều tài khoản, ngân hàng phải xác định đầy đủ phạm vi sản phẩm và tài khoản chịu ảnh hưởng.

### 1.2. Tạm ngừng khác với không hoạt động lâu ngày và đóng tài khoản

Ba khái niệm này có thể có biểu hiện giống nhau trên một số kênh nhưng bản chất nghiệp vụ khác nhau:

- **Chưa kích hoạt:** tài khoản chưa bắt đầu vòng sử dụng theo điều kiện sản phẩm.
- **Không hoạt động lâu ngày/ngủ yên:** tài khoản đã từng hoạt động nhưng không có giao dịch chủ động trong một khoảng thời gian theo chính sách hoặc quy định.
- **Tạm ngừng:** tài khoản bị áp dụng một biện pháp hạn chế có căn cứ và có thời điểm bắt đầu, phạm vi, người quyết định và điều kiện gỡ bỏ.
- **Đóng tài khoản:** quan hệ tài khoản đã chấm dứt theo quy trình; việc mở lại thường cần quy trình mở mới hoặc xử lý riêng theo chính sách.

Tài khoản không có giao dịch trong nhiều tháng không tự động trở thành tài khoản tạm ngừng nếu chưa có quy tắc hoặc quyết định tương ứng. Tương tự, một tài khoản tạm ngừng không được coi là đã đóng và không được xóa lịch sử hoặc bỏ qua nghĩa vụ còn tồn tại.

## 2. Trạng thái chưa kích hoạt

Tài khoản chưa kích hoạt là tài khoản đã được tạo định danh trong hệ thống nhưng chưa đủ điều kiện để cung cấp đầy đủ dịch vụ. Tài khoản có thể được tạo sau khi ngân hàng tiếp nhận hồ sơ và hoàn tất các bước mở, nhưng vẫn cần xác nhận hợp đồng, hoàn tất kiểm tra, nộp tiền ban đầu, xác thực kênh hoặc điều kiện khác tùy sản phẩm.

Không có một điều kiện kích hoạt duy nhất cho mọi tài khoản. Một tài khoản thanh toán, tài khoản nhận lương, tài khoản tiền gửi có kỳ hạn và tài khoản phục vụ khoản vay có thể có các điều kiện khác nhau. Ngân hàng phải công bố và lưu rõ điều kiện nào là bắt buộc trước khi tài khoản được phép ghi nợ hoặc ghi có.

### 2.1. Các nguyên nhân thường khiến tài khoản chưa kích hoạt

| Nguyên nhân | Tình huống | Điều kiện cần hoàn tất |
|---|---|---|
| Chưa hoàn tất hồ sơ | Thiếu giấy tờ, thiếu xác minh hoặc thông tin chưa khớp | Bổ sung và xác minh theo yêu cầu sản phẩm |
| Chưa hoàn tất hợp đồng | Khách hàng chưa chấp thuận điều khoản hoặc chưa hoàn tất chữ ký | Hoàn thành xác nhận hợp đồng đúng thẩm quyền |
| Chờ phê duyệt | Hồ sơ cần cấp có thẩm quyền chấp thuận | Có quyết định phê duyệt hợp lệ |
| Chưa hoàn tất điều kiện ban đầu | Sản phẩm yêu cầu khoản nộp ban đầu hoặc tài liệu bổ sung | Hoàn thành điều kiện theo hợp đồng |
| Chưa xác nhận kênh | Khách hàng chưa hoàn tất xác thực hoặc đăng ký dịch vụ | Hoàn thành bước xác thực kênh; việc này có thể chỉ kích hoạt kênh, không nhất thiết kích hoạt tài khoản |
| Chưa đến ngày hiệu lực | Hợp đồng quy định ngày bắt đầu sử dụng trong tương lai | Đến thời điểm hiệu lực và đáp ứng các điều kiện còn lại |
| Có kiểm tra cần xử lý | Có dấu hiệu trùng hồ sơ hoặc cảnh báo cần rà soát | Hoàn tất quyết định theo quy trình có thẩm quyền |

Ngân hàng cần phân biệt **tài khoản đã được tạo**, **hợp đồng đã có hiệu lực** và **tài khoản đã được phép giao dịch**. Ba mốc này có thể trùng nhau nhưng không mặc định luôn trùng.

### 2.2. Giao dịch nào được phép trước kích hoạt?

Phạm vi giao dịch trước kích hoạt phải được định nghĩa theo sản phẩm. Có sản phẩm không cho phép ghi nợ hoặc ghi có trước khi kích hoạt; có sản phẩm cho phép nhận khoản tiền ban đầu hoặc nhận tiền chờ nhưng chưa cho phép khách hàng sử dụng. Một số khoản ghi có kỹ thuật như hoàn tiền, điều chỉnh hoặc trả lãi có thể được xử lý theo quy tắc riêng.

| Nghiệp vụ | Quy tắc cần xác định |
|---|---|
| Nộp tiền ban đầu | Có được nhận trước khi kích hoạt không? Khoản tiền được ghi có ngay hay giữ chờ? |
| Nhận chuyển khoản | Có được ghi có vào tài khoản chưa kích hoạt không? Nếu có, khách hàng có được rút hoặc chuyển tiếp không? |
| Ghi nợ chuyển tiền | Thông thường phải bị chặn nếu tài khoản chưa đủ điều kiện sử dụng; mọi ngoại lệ phải có căn cứ rõ ràng |
| Rút tiền mặt | Chỉ cho phép nếu sản phẩm và trạng thái quy định rõ quyền rút trước kích hoạt |
| Thu phí | Chỉ thu nếu phí đã phát sinh theo hợp đồng và điều khoản cho phép thu ở giai đoạn này |
| Trả lãi | Xác định ngày bắt đầu tính lãi, điều kiện sản phẩm và cách hạch toán |
| Hoàn tiền/điều chỉnh | Có thể cần ghi có để sửa giao dịch trước đó; phải có mã tham chiếu và căn cứ riêng |
| Lệnh định kỳ/trích nợ tự động | Không tự chạy nếu tài khoản chưa được phép sử dụng hoặc chưa có ủy quyền có hiệu lực |

Ví dụ, khách hàng mở tài khoản nhận lương và ngân hàng cho phép đơn vị sử dụng lao động gửi khoản lương vào tài khoản trước ngày kích hoạt kênh ngân hàng số. Tiền có thể được ghi có nếu sản phẩm cho phép, nhưng khách hàng chưa thể chuyển tiền qua ứng dụng cho đến khi hoàn tất xác thực kênh. Trạng thái tài khoản và trạng thái kênh phải được thể hiện riêng.

### 2.3. Điều kiện kích hoạt

Khi chuyển tài khoản sang trạng thái hoạt động, ngân hàng cần xác nhận:

- Hồ sơ khách hàng và chủ thể sở hữu đã được xác minh theo yêu cầu.
- Hợp đồng hoặc điều khoản sản phẩm đã được chấp thuận hợp lệ.
- Các phê duyệt bắt buộc đã hoàn tất.
- Điều kiện ban đầu của sản phẩm đã được đáp ứng.
- Không có quyết định hạn chế hoặc cảnh báo chưa xử lý ngăn việc kích hoạt.
- Tài khoản được liên kết đúng CIF, chủ sở hữu, đồng chủ sở hữu hoặc người đại diện.
- Quyền giao dịch, hạn mức và kênh được thiết lập theo chỉ dẫn hợp lệ.
- Ngày, giờ có hiệu lực và người/cơ chế phê duyệt được lưu lại.

Việc kích hoạt không tự tạo số dư. Nếu tài khoản cần nộp tiền ban đầu, khoản nộp là một giao dịch riêng và phải có chứng từ, mã tham chiếu và bút toán. Không được tăng số dư chỉ vì trường trạng thái được đổi từ chưa kích hoạt sang hoạt động.

### 2.4. Ví dụ số dư khi kích hoạt

Khách hàng mở tài khoản thanh toán với điều kiện nộp ban đầu 1.000.000 đồng. Khi nộp tiền:

~~~text
Nợ  Tiền mặt / tài khoản thanh toán nhận tiền     1.000.000
Có  Tiền gửi khách hàng - tài khoản mới             1.000.000
~~~

Sau khi khoản nộp được ghi sổ, số dư sổ cái là 1.000.000 đồng. Nếu không có khoản phong tỏa hoặc giữ chỗ, số dư khả dụng có thể bằng 1.000.000 đồng khi tài khoản đã được kích hoạt. Nếu ngân hàng ghi nhận tiền trước nhưng giữ trạng thái chờ kích hoạt, số dư sổ cái và số dư khả dụng có thể khác nhau theo mô hình sản phẩm; phải thể hiện rõ khách hàng được quyền sử dụng số tiền đó hay chưa.

## 3. Trạng thái đang hoạt động

Tài khoản đang hoạt động là tài khoản đã đáp ứng điều kiện mở và kích hoạt, được phép thực hiện các nghiệp vụ trong phạm vi hợp đồng và các giới hạn hiện hành. Đây không phải trạng thái cho phép mọi giao dịch vô điều kiện.

Mỗi giao dịch vẫn phải kiểm tra:

- Tài khoản có cho phép hướng ghi nợ hoặc ghi có tương ứng không?
- Chủ thể yêu cầu có quyền trên tài khoản không?
- Số dư khả dụng và hạn mức có đủ không?
- Có khoản phong tỏa, giữ chỗ hoặc lệnh chờ nào ảnh hưởng không?
- Giao dịch có thuộc phạm vi sản phẩm, kênh và biểu phí không?
- Có yêu cầu phê duyệt hoặc kiểm tra tuân thủ bổ sung không?

Một tài khoản hoạt động có thể bị từ chối một lệnh chuyển tiền vì số dư không đủ, vượt hạn mức, người thao tác hết quyền hoặc người thụ hưởng không đáp ứng điều kiện. Việc từ chối một giao dịch không tự động làm tài khoản chuyển sang tạm ngừng.

### 3.1. Các nghiệp vụ trên tài khoản hoạt động

| Nghiệp vụ | Ảnh hưởng tài chính | Điều kiện cần kiểm tra |
|---|---|---|
| Nộp tiền/nhận chuyển khoản | Tăng số dư khi ghi có | Thông tin tài khoản nhận, trạng thái cho phép ghi có, kiểm soát giao dịch |
| Rút tiền/chuyển tiền | Giảm số dư khi ghi nợ | Quyền, số dư khả dụng, hạn mức, phê duyệt |
| Thu phí | Giảm số dư tài khoản trả phí | Biểu phí, thỏa thuận, tài khoản thu phí và số dư |
| Trả lãi | Tăng số dư hoặc phát sinh khoản phải trả | Điều kiện tính lãi, ngày giá trị và sản phẩm |
| Trích nợ tự động | Giảm số dư để trả hóa đơn hoặc nghĩa vụ | Ủy quyền, kỳ thu, số tiền, ngày đến hạn và khả năng thanh toán |
| Hoàn tiền/đảo giao dịch | Tăng hoặc giảm số dư theo bút toán điều chỉnh | Giao dịch gốc, lý do, người phê duyệt và trạng thái thanh toán |
| Phong tỏa/giữ chỗ | Giảm số dư khả dụng, có thể không đổi số dư sổ cái | Căn cứ, số tiền, phạm vi, thời hạn và điều kiện giải tỏa |
| Chuyển sang tiền gửi/khoản vay | Tạo biến động giữa các sản phẩm và nghĩa vụ | Hợp đồng, tài khoản nhận, chỉ dẫn và điều kiện sản phẩm |

### 3.2. Số dư sổ cái và số dư khả dụng

Trạng thái hoạt động không đồng nghĩa toàn bộ số dư sổ cái có thể sử dụng. Cần phân biệt:

- **Số dư sổ cái:** số tiền đã được ghi nhận qua các bút toán.
- **Số dư khả dụng:** số tiền được phép sử dụng tại thời điểm kiểm tra sau khi tính khoản phong tỏa, giữ chỗ, giao dịch chờ và thấu chi hợp lệ nếu có.
- **Khoản giữ chỗ:** số tiền tạm thời dành cho một giao dịch đang xử lý, ví dụ giao dịch thẻ hoặc lệnh chuyển đang chờ kết quả.
- **Khoản phong tỏa:** số tiền bị hạn chế sử dụng theo căn cứ và phạm vi cụ thể.

Một cách diễn đạt minh họa:

~~~text
Số dư khả dụng
= Số dư sổ cái
  - khoản phong tỏa
  - khoản giữ chỗ hợp lệ
  + hạn mức thấu chi còn được sử dụng (nếu có)
~~~

Công thức thực tế phải theo sản phẩm. Không trừ một khoản giữ chỗ hai lần, không tiếp tục trừ một giao dịch đã hạch toán như giao dịch chờ và không tính phần thấu chi đã bị sử dụng vào số dư khả dụng lần nữa.

Ví dụ, tài khoản có số dư sổ cái 20.000.000 đồng, khoản phong tỏa 3.000.000 đồng và giữ chỗ cho lệnh chuyển 2.000.000 đồng. Không có thấu chi. Số dư khả dụng là 15.000.000 đồng. Nếu lệnh chuyển thành công và khoản giữ chỗ được chuyển thành ghi nợ, số dư sổ cái còn 18.000.000 đồng, khoản giữ chỗ không còn tồn tại và số dư khả dụng vẫn là 15.000.000 đồng, giả sử khoản phong tỏa không đổi.

### 3.3. Thay đổi trạng thái hoạt động không phải bút toán

Các sự kiện như kích hoạt tài khoản, cập nhật thông tin liên hệ, đổi kênh ưu tiên hoặc xác nhận lại hợp đồng không tự làm tăng/giảm số dư. Nếu một sự kiện trạng thái đi kèm giao dịch tiền, phải có giao dịch riêng.

Ví dụ:

- Kích hoạt tài khoản: thay đổi trạng thái và thời điểm được phép giao dịch; không tạo số dư.
- Nhận tiền ban đầu: ghi có tiền gửi khách hàng; làm tăng số dư.
- Phong tỏa 5.000.000 đồng: thay đổi số dư khả dụng; có thể không thay đổi số dư sổ cái.
- Giải tỏa phong tỏa: tăng lại số dư khả dụng; không ghi có thêm tiền nếu không có giao dịch tài chính khác.

## 4. Trạng thái tạm ngừng

Tạm ngừng là biện pháp tạm thời hạn chế khả năng sử dụng tài khoản. Lý do có thể là yêu cầu của khách hàng, nghi ngờ mất an toàn, quyết định của cơ quan có thẩm quyền, vi phạm điều kiện sản phẩm, yêu cầu cập nhật hồ sơ hoặc biện pháp kiểm soát rủi ro theo chính sách.

Tạm ngừng phải có căn cứ, phạm vi và thời điểm hiệu lực. Không nên dùng một trạng thái chung không thể giải thích để chặn mọi nghiệp vụ. Một số quyết định chỉ hạn chế ghi nợ; một số chặn cả ghi nợ và ghi có; một số chỉ khóa kênh số; một số yêu cầu giữ nguyên số dư nhưng cho phép các bút toán lãi, phí hoặc hoàn trả theo quy định.

### 4.1. Các nguyên nhân tạm ngừng thường gặp

| Nguyên nhân | Ví dụ | Nội dung cần lưu |
|---|---|---|
| Yêu cầu của khách hàng | Khách hàng báo mất thông tin truy cập và đề nghị tạm ngừng giao dịch | Người yêu cầu, xác thực, phạm vi và thời hạn |
| Nghi ngờ gian lận hoặc chiếm quyền | Có dấu hiệu truy cập trái phép hoặc giao dịch không do khách hàng thực hiện | Căn cứ cảnh báo, người xử lý, biện pháp áp dụng |
| Quyết định có thẩm quyền | Có yêu cầu phong tỏa hoặc hạn chế theo văn bản hợp lệ | Cơ quan/đơn vị ban hành, phạm vi, ngày hiệu lực, điều kiện gỡ |
| Hồ sơ cần xác minh | Có mâu thuẫn trọng yếu hoặc cần cập nhật thông tin | Nội dung cần bổ sung, giao dịch bị ảnh hưởng, người phê duyệt |
| Vi phạm điều kiện sản phẩm | Khách hàng không đáp ứng điều kiện duy trì theo hợp đồng | Điều khoản, thời gian khắc phục và phạm vi hạn chế |
| Tranh chấp quyền sở hữu/đại diện | Có tranh chấp về người có quyền ra lệnh | Căn cứ tranh chấp, tài khoản và quyền bị ảnh hưởng |
| Rủi ro vận hành | Sự cố ảnh hưởng đến an toàn xử lý tài khoản | Phạm vi hệ thống/dịch vụ, thời điểm và phương án xử lý |

Ngân hàng phải phân biệt yêu cầu tạm ngừng toàn bộ tài khoản với yêu cầu khóa một phương tiện thanh toán. Nếu khách hàng báo mất thẻ, có thể chỉ cần khóa thẻ; không nhất thiết ngừng mọi giao dịch trên tài khoản nếu không có dấu hiệu ảnh hưởng đến tài khoản.

### 4.2. Tạm ngừng toàn phần và tạm ngừng một phần

| Phạm vi | Ví dụ tác động | Câu hỏi phải xác định |
|---|---|---|
| Chặn ghi nợ | Không cho rút tiền, chuyển tiền ra hoặc thanh toán từ tài khoản | Có cho phép ghi có và hoàn tiền không? |
| Chặn ghi có | Không nhận khoản tiền mới hoặc không ghi có một loại giao dịch | Xử lý tiền đến đang chờ hoặc tiền hoàn như thế nào? |
| Chặn cả ghi nợ và ghi có | Tạm dừng toàn bộ giao dịch chủ động theo quyết định | Lãi, phí, điều chỉnh bắt buộc và bút toán nội bộ có được phép không? |
| Chặn một kênh | Không cho giao dịch trên ứng dụng nhưng vẫn cho phép tại quầy | Kênh thay thế nào được phép và xác thực ra sao? |
| Chặn một loại giao dịch | Không cho chuyển tiền quốc tế hoặc rút tiền mặt | Những nghiệp vụ khác có tiếp tục không? |
| Giới hạn số tiền | Chỉ cho phép giao dịch trong phạm vi nhất định | Hạn mức mới, thời hạn và người phê duyệt là gì? |

Một quyết định tạm ngừng phải chỉ rõ hướng giao dịch và loại nghiệp vụ. Ví dụ, nếu chỉ chặn ghi nợ, khoản tiền đến hợp lệ có thể vẫn được ghi có theo quy định. Số dư sổ cái tăng nhưng khách hàng không nhất thiết được sử dụng số tiền đó.

### 4.3. Thông tin bắt buộc của quyết định tạm ngừng

Hồ sơ tạm ngừng nên có:

- Mã quyết định hoặc mã yêu cầu.
- Tài khoản, sản phẩm, CIF hoặc kênh bị ảnh hưởng.
- Nguyên nhân và căn cứ.
- Phạm vi: ghi nợ, ghi có, kênh, loại giao dịch hoặc toàn bộ.
- Số tiền bị hạn chế nếu chỉ phong tỏa một phần.
- Ngày giờ bắt đầu và thời điểm có hiệu lực.
- Thời hạn hoặc điều kiện rà soát lại.
- Người đề nghị, người phê duyệt và cấp thẩm quyền.
- Quy tắc đối với giao dịch đang xử lý và khoản giữ chỗ hiện hữu.
- Điều kiện, người có quyền và quy trình gỡ tạm ngừng.
- Thông tin thông báo cho khách hàng, trong phạm vi được phép.

Nếu quyết định có thời hạn, tài khoản không nên tự động trở lại hoạt động khi hết thời gian nếu còn điều kiện pháp lý hoặc rủi ro chưa được xử lý. Hệ thống cần yêu cầu rà soát hoặc áp dụng quy tắc hết hạn đã được phê duyệt. Ngược lại, không nên giữ hạn chế vô thời hạn nếu căn cứ đã hết và quy trình yêu cầu gỡ.

### 4.4. Ảnh hưởng đến các nghiệp vụ trong thời gian tạm ngừng

| Nghiệp vụ | Tạm ngừng ghi nợ | Tạm ngừng ghi có | Tạm ngừng toàn phần |
|---|---|---|---|
| Rút tiền/chuyển tiền ra | Bị chặn theo phạm vi | Có thể vẫn bị chặn nếu quyết định có phạm vi riêng | Bị chặn |
| Nhận chuyển khoản | Có thể vẫn được ghi có | Bị chặn hoặc xử lý theo quy tắc tiền đến | Bị chặn theo quyết định |
| Hoàn tiền | Có thể được ghi có nếu được phép | Cần quy tắc xử lý riêng | Chỉ xử lý theo ngoại lệ được phê duyệt |
| Thu phí | Không được ghi nợ nếu thuộc phạm vi chặn | Có thể ghi nợ nếu quyết định không chặn ghi nợ, nhưng phải kiểm tra căn cứ | Theo điều khoản và quyết định |
| Trả lãi | Có thể ghi có nếu sản phẩm và quyết định cho phép | Bị ảnh hưởng nếu chặn ghi có | Theo quy tắc sản phẩm và căn cứ tạm ngừng |
| Trích nợ tự động | Thường bị chặn nếu là ghi nợ | Không liên quan đến ghi có, trừ nghiệp vụ hoàn trả | Theo phạm vi và quy tắc xử lý lệnh đang chờ |
| Giải ngân khoản vay | Cần kiểm tra tài khoản nhận và điều kiện giải ngân | Bị ảnh hưởng nếu tài khoản nhận bị chặn ghi có | Không tự giải ngân khi tài khoản nhận không đủ điều kiện |
| Trả nợ khoản vay | Nếu tài khoản nguồn bị chặn ghi nợ, cần phương thức trả thay hợp lệ | Không liên quan đến ghi có vào tài khoản nguồn | Theo quyết định và quy trình khoản vay |

Không được tự động bỏ qua nghĩa vụ lãi, phí hoặc khoản trả nợ chỉ vì tài khoản bị tạm ngừng. Cần xác định nghĩa vụ nào vẫn phát sinh theo hợp đồng, nguồn thu nào còn được phép và cách khách hàng thực hiện nghĩa vụ bằng phương thức hợp lệ khác.

## 5. Chuyển trạng thái và điều kiện hiệu lực

Vòng đời tài khoản có thể có các bước trung gian như chờ hoàn tất hồ sơ, chờ kích hoạt, chờ gỡ hạn chế hoặc chờ đóng. Đề bài tập trung vào ba trạng thái chính, nhưng khi vận hành cần quản lý sự kiện và điều kiện chuyển đổi rõ ràng.

### 5.1. Các chuyển đổi phổ biến

~~~text
Đã tạo / Chưa kích hoạt
        |
        | Hoàn tất điều kiện mở và kích hoạt
        v
    Đang hoạt động
        |
        | Có căn cứ tạm ngừng và phê duyệt
        v
    Tạm ngừng
        |
        | Căn cứ được xử lý, có quyết định gỡ
        v
    Đang hoạt động

Từ trạng thái đang hoạt động hoặc tạm ngừng:
        |
        | Hoàn tất quy trình chấm dứt quan hệ
        v
      Đã đóng
~~~

Sơ đồ chỉ mô tả luồng phổ biến. Một tài khoản có thể bị tạm ngừng trước khi từng được kích hoạt nếu căn cứ phát sinh trong giai đoạn mở. Trạng thái đóng là kết quả riêng và không phải một dạng tạm ngừng kéo dài.

### 5.2. Chuyển từ chưa kích hoạt sang đang hoạt động

Điều kiện:

1. Hồ sơ và hợp đồng đạt yêu cầu.
2. Phê duyệt mở tài khoản hoàn tất.
3. Các điều kiện ban đầu của sản phẩm đã được đáp ứng.
4. Không có hạn chế đang có hiệu lực ngăn kích hoạt.
5. Quan hệ chủ sở hữu, người đại diện và quyền giao dịch được thiết lập đúng.
6. Ngày giờ hiệu lực được xác định và lưu.

Sau khi chuyển trạng thái, ngân hàng phải xác định chính xác thời điểm bắt đầu chấp nhận lệnh. Một lệnh được gửi trước thời điểm kích hoạt không tự động trở thành lệnh hợp lệ sau khi trạng thái đổi, trừ khi quy tắc sản phẩm cho phép khách hàng gửi lại hoặc xác nhận lại.

### 5.3. Chuyển từ đang hoạt động sang tạm ngừng

Khi có căn cứ tạm ngừng:

1. Xác định đúng tài khoản và phạm vi quyết định.
2. Kiểm tra thẩm quyền của người yêu cầu và người phê duyệt.
3. Xác định thời điểm hiệu lực.
4. Phân loại giao dịch mới, giao dịch đã tiếp nhận, giao dịch đã giữ chỗ, giao dịch đã ghi sổ và giao dịch đang chờ thanh toán.
5. Áp dụng chặn đúng hướng giao dịch và kênh.
6. Giữ nguyên lịch sử và số dư sổ cái đã ghi nhận.
7. Ghi nhận khoản phong tỏa hoặc giữ chỗ theo căn cứ riêng nếu có.
8. Thông báo và đưa vào lịch rà soát theo quy định.

Không được hủy hoặc đảo mọi giao dịch đang chờ chỉ vì trạng thái tài khoản thay đổi. Mỗi giao dịch phải được xử lý theo mốc đã đạt và quy tắc thanh toán. Nếu tiền đã ghi sổ hoặc đã thanh toán, việc sửa sai cần một quy trình và bút toán riêng.

### 5.4. Chuyển từ tạm ngừng sang đang hoạt động

Việc gỡ tạm ngừng phải dựa trên việc căn cứ đã được giải quyết và quyết định gỡ hợp lệ. Cần kiểm tra:

- Căn cứ ban đầu đã hết, được rút lại hoặc được xác định không còn áp dụng.
- Các yêu cầu bổ sung hồ sơ đã hoàn tất.
- Không còn quyết định khác đang có hiệu lực trên cùng tài khoản.
- Người phê duyệt có thẩm quyền gỡ theo loại hạn chế.
- Phạm vi được gỡ đúng với phạm vi đang áp dụng.
- Ngày giờ hiệu lực được ghi nhận.
- Các khoản giữ chỗ, phong tỏa và lệnh đang chờ được xử lý riêng.

Gỡ tạm ngừng không đồng nghĩa giải tỏa mọi khoản phong tỏa. Một khoản tiền có thể vẫn bị giữ theo căn cứ độc lập dù tài khoản đã được phép giao dịch trở lại. Ngược lại, giải tỏa một khoản phong tỏa không nhất thiết khôi phục kênh hoặc quyền giao dịch nếu tài khoản vẫn bị tạm ngừng.

## 6. Giao dịch đang xử lý khi trạng thái thay đổi

Đây là tình huống quan trọng vì trạng thái tài khoản có thể thay đổi trong khi khách hàng đang chuyển tiền, rút tiền, thanh toán hoặc thực hiện trích nợ. Ngân hàng cần xác định thời điểm kiểm tra trạng thái và mốc giao dịch đã đạt.

### 6.1. Các mốc nghiệp vụ của một giao dịch

Một giao dịch có thể đi qua các mốc:

1. Khách hàng khởi tạo yêu cầu.
2. Ngân hàng tiếp nhận và cấp mã tham chiếu.
3. Xác thực người thao tác và kiểm tra quyền.
4. Kiểm tra trạng thái tài khoản, hạn mức và số dư.
5. Giữ chỗ hoặc ghi nợ theo quy trình.
6. Chuyển lệnh đến hệ thống thanh toán hoặc bên nhận.
7. Nhận kết quả thanh toán.
8. Ghi sổ hoàn tất hoặc xử lý hoàn trả/đảo giao dịch.

Trạng thái tài khoản có thể đổi giữa các mốc này. Quy tắc phải xác định mốc nào là điểm chốt quyền giao dịch và trường hợp nào phải kiểm tra lại trước khi ghi sổ.

### 6.2. Lệnh chưa được chấp nhận trước khi tạm ngừng

Nếu tài khoản bị tạm ngừng trước khi lệnh được chấp nhận hoặc trước điểm chốt theo quy tắc sản phẩm, lệnh mới thuộc phạm vi bị chặn phải bị từ chối. Hệ thống phải trả lý do phù hợp và không tạo bút toán.

Ví dụ, khách hàng nhập lệnh chuyển 10.000.000 đồng nhưng chưa xác nhận. Trước khi khách hàng xác nhận, tài khoản bị tạm ngừng ghi nợ. Khi khách hàng gửi lệnh, ngân hàng kiểm tra trạng thái mới và từ chối. Không được dùng kết quả kiểm tra cũ từ lúc khách hàng mở màn hình.

### 6.3. Lệnh đã giữ chỗ nhưng chưa hoàn tất

Nếu lệnh đã giữ chỗ trước khi tạm ngừng, ngân hàng cần kiểm tra quyết định có yêu cầu hủy lệnh đang chờ hay không và quy tắc thanh toán cho phép hủy ở mốc nào.

- Nếu lệnh có thể hủy và việc hủy được phê duyệt, giải phóng khoản giữ chỗ đúng một lần.
- Nếu lệnh đã được gửi đến hệ thống thanh toán và không thể hủy, tiếp tục tra cứu trạng thái theo quy tắc của giao dịch.
- Nếu kết quả chưa rõ, giữ trạng thái chờ tra soát; không giải phóng giữ chỗ khi chưa có căn cứ vì có thể làm số dư khả dụng tăng sai.
- Nếu lệnh hoàn tất, ghi nhận kết quả theo giao dịch gốc; không ghi nợ lần nữa.

### 6.4. Lệnh đã ghi sổ trước thời điểm tạm ngừng

Lệnh đã ghi sổ hợp lệ trước thời điểm tạm ngừng không tự bị xóa hoặc đảo. Nếu cần thu hồi tiền hoặc sửa sai, phải có căn cứ và bút toán điều chỉnh riêng. Trạng thái tạm ngừng ảnh hưởng đến giao dịch mới hoặc giao dịch chưa đạt mốc chốt theo quy tắc; không làm thay đổi lịch sử tài chính đã hoàn tất.

### 6.5. Ghi có trong thời gian tạm ngừng

Nếu quyết định chỉ chặn ghi nợ, khoản tiền đến có thể vẫn được ghi có. Ngân hàng phải thể hiện:

- Số dư sổ cái sau ghi có.
- Số dư khả dụng sau khi áp dụng hạn chế.
- Khoản tiền nào bị giữ hoặc không được sử dụng.
- Căn cứ cho phép nhận tiền trong khi tài khoản tạm ngừng ghi nợ.

Nếu quyết định chặn cả ghi có, khoản tiền đến cần được xử lý theo quy tắc của hệ thống thanh toán: từ chối, trả lại, giữ chờ hoặc chuyển sang tài khoản xử lý phù hợp. Không tự ghi có vào tài khoản đang bị chặn rồi để khách hàng rút tiền qua kênh khác.

## 7. Phí, lãi, khoản vay và lệnh định kỳ khi tài khoản tạm ngừng

Tạm ngừng tài khoản không tự động xóa nghĩa vụ theo hợp đồng. Cần phân biệt giao dịch do khách hàng chủ động khởi tạo với bút toán do sản phẩm, ngân hàng hoặc nghĩa vụ hợp lệ tạo ra.

### 7.1. Phí tài khoản và phí dịch vụ

Khi tài khoản tạm ngừng, ngân hàng phải xác định:

- Phí duy trì hoặc phí dịch vụ có tiếp tục phát sinh theo hợp đồng không?
- Phí có được thu trong thời gian chặn ghi nợ không?
- Nếu không thu được, phí chuyển sang trạng thái chờ thu hay được miễn theo chính sách?
- Có được thu từ tài khoản khác đã được chỉ định hợp lệ không?
- Khi gỡ tạm ngừng, phí chưa thu được xử lý theo thứ tự nào?

Không mặc định tạm ngừng đồng nghĩa miễn phí. Cũng không mặc định mọi khoản phí vẫn được ghi nợ khi tài khoản bị chặn ghi nợ. Cần áp dụng đúng điều khoản và phạm vi quyết định.

### 7.2. Lãi tiền gửi

Với tiền gửi có lãi, việc tạm ngừng giao dịch không nhất thiết làm dừng tính lãi. Lãi tiếp tục được tính hoặc trả theo điều khoản sản phẩm, trừ khi căn cứ pháp lý hoặc hợp đồng quy định khác.

Nếu lãi đến kỳ trong thời gian tạm ngừng:

- Xác định tài khoản nhận lãi có bị hạn chế ghi có không.
- Nếu được phép ghi có, hạch toán theo lịch và hợp đồng.
- Nếu không được phép ghi có, xử lý theo quy tắc giữ chờ hoặc tài khoản trung gian được phê duyệt.
- Lưu số lãi, ngày giá trị, bút toán và trạng thái khoản tiền.

Không tự thay đổi lãi suất hoặc ngày đáo hạn chỉ vì tài khoản nhận tiền bị tạm ngừng.

### 7.3. Trả nợ khoản vay

Nếu tài khoản thanh toán dùng để trích nợ trả khoản vay bị tạm ngừng ghi nợ, ngân hàng cần xác định phương thức thanh toán thay thế và thông báo cho khách hàng theo quy trình. Việc tài khoản không thể ghi nợ không tự động xóa nghĩa vụ trả nợ hoặc thay đổi ngày đến hạn.

Nếu khoản vay được thanh toán từ tài khoản khác, phải có căn cứ trích nợ và quyền hợp lệ. Không tự động chuyển nguồn thu nợ sang một tài khoản khác của khách hàng nếu chưa được chỉ định hoặc chưa có điều khoản cho phép.

### 7.4. Lệnh định kỳ và thanh toán tự động

Lệnh định kỳ có thể được tạo trước khi tài khoản bị tạm ngừng. Tại mỗi kỳ thực hiện, ngân hàng cần kiểm tra lại:

- Lệnh còn hiệu lực không?
- Tài khoản nguồn có bị chặn ghi nợ không?
- Người thụ hưởng và mục đích có còn hợp lệ không?
- Có căn cứ ưu tiên hoặc ngoại lệ được phê duyệt không?
- Nếu không thực hiện được, có cần thông báo hoặc tạo nghĩa vụ chờ không?

Không nên coi ủy quyền trích nợ tự động là quyền vượt qua mọi quyết định tạm ngừng. Nếu quyết định có hiệu lực chặn ghi nợ, lệnh định kỳ trong phạm vi đó phải được xử lý theo quyết định.

## 8. Phân biệt gửi lại cùng lệnh với hai lệnh hợp lệ

Khi tài khoản hoạt động hoặc chuyển sang tạm ngừng trong lúc có nhiều yêu cầu chuyển tiền, ngân hàng phải phân biệt việc kênh gửi lại cùng một lệnh với khách hàng chủ động tạo hai lệnh riêng. Đây là hai tình huống có tác động số dư khác nhau.

### 8.1. Một lệnh được gửi lại

Khách hàng tạo lệnh chuyển 4.000.000 đồng từ tài khoản A. Ngân hàng đã ghi sổ nhưng phản hồi bị mất. Ứng dụng gửi lại cùng mã tham chiếu và cùng nội dung.

Đây vẫn là một lệnh. Ngân hàng phải trả trạng thái của giao dịch ban đầu, không ghi nợ thêm 4.000.000 đồng. Nếu tài khoản được tạm ngừng sau khi lệnh ban đầu đã ghi sổ, lần gửi lại không được coi là một giao dịch mới cần ghi nợ; chỉ trả lại kết quả đã có.

Nếu cùng mã tham chiếu được gửi lại với số tiền hoặc người thụ hưởng khác, yêu cầu phải bị từ chối như xung đột tham chiếu và được ghi nhận để tra soát.

### 8.2. Hai lệnh hợp lệ cùng trừ tiền

Khách hàng có số dư khả dụng 15.000.000 đồng và chủ động xác nhận:

- Lệnh X chuyển 4.000.000 đồng cho người nhận X.
- Lệnh Y chuyển 5.000.000 đồng cho người nhận Y.

Hai lệnh có mã tham chiếu riêng. Nếu tài khoản vẫn hoạt động, cả hai đáp ứng quyền, hạn mức và số dư, ngân hàng xử lý cả hai. Tổng ghi nợ là 9.000.000 đồng; số dư khả dụng còn 6.000.000 đồng, giả sử không có khoản giữ chỗ hoặc phí khác.

Nếu tài khoản bị tạm ngừng ghi nợ sau khi lệnh X đã hoàn tất nhưng trước khi lệnh Y được chấp nhận, lệnh X giữ nguyên kết quả và lệnh Y bị từ chối theo phạm vi hạn chế. Không được gộp hai lệnh thành một hoặc đảo lệnh X chỉ vì trạng thái tài khoản thay đổi sau đó.

### 8.3. Hai lệnh độc lập đến đồng thời

Giả sử tài khoản có số dư khả dụng 10.000.000 đồng và hai lệnh riêng, mỗi lệnh 7.000.000 đồng, đến gần như đồng thời. Mỗi lệnh có mã riêng nên không phải gửi lại cùng một lệnh. Tuy nhiên, tổng yêu cầu là 14.000.000 đồng.

Ngân hàng phải bảo đảm việc kiểm tra số dư và giữ chỗ hoặc ghi nợ được thực hiện theo một quyết định nguyên tử. Nếu lệnh đầu tiên được chấp nhận, số dư khả dụng còn 3.000.000 đồng; lệnh thứ hai phải bị từ chối do không đủ tiền, trừ khi tài khoản có thấu chi hợp lệ.

Khi có quyết định tạm ngừng trong cùng thời điểm, quy tắc phải xác định thứ tự hiệu lực giữa việc chốt lệnh và áp dụng hạn chế. Không được để một lệnh dùng kết quả trạng thái cũ sau khi quyết định tạm ngừng đã có hiệu lực.

## 9. Tải cao, độ trễ và tính đúng của trạng thái/số dư

Trong thời điểm cao điểm, nhiều giao dịch và quyết định thay đổi trạng thái có thể xảy ra đồng thời. Ngân hàng cần bảo đảm phản hồi đủ nhanh nhưng vẫn giữ đúng quyền giao dịch và số dư.

### 9.1. Độ trễ cần theo dõi

Nên theo dõi độ trễ riêng cho:

- Tra cứu trạng thái tài khoản và phạm vi hạn chế.
- Kiểm tra quan hệ khách hàng, chủ tài khoản và người đại diện.
- Kiểm tra số dư khả dụng và hạn mức.
- Ghi nhận yêu cầu tạm ngừng hoặc gỡ tạm ngừng.
- Tiếp nhận lệnh, giữ chỗ, ghi sổ và trả trạng thái.
- Tra cứu giao dịch chưa rõ kết quả và đối soát cuối ngày.

Các chỉ số nên có p50, p95, p99, tỷ lệ timeout và tỷ lệ giao dịch phải tra soát theo kênh, sản phẩm và khung giờ. Mục tiêu cụ thể do ngân hàng xác định theo SLA và mức độ rủi ro. Ví dụ minh họa: p95 tra cứu trạng thái dưới 1 giây, p95 phản hồi tiếp nhận lệnh dưới 3 giây. Đây không phải chuẩn chung cho mọi ngân hàng.

Phải phân biệt thời gian phản hồi tiếp nhận với thời gian ghi sổ và thời gian hoàn tất thanh toán. Không thông báo giao dịch thành công chỉ vì hệ thống đã nhận lệnh.

### 9.2. Tính nhất quán khi trạng thái thay đổi đồng thời với giao dịch

Ngân hàng cần bảo đảm:

- Lệnh mới kiểm tra trạng thái có hiệu lực tại điểm chốt giao dịch.
- Quyết định tạm ngừng được áp dụng đúng thời điểm và đúng phạm vi.
- Không có lệnh ghi nợ mới vượt qua hạn chế đã có hiệu lực.
- Lệnh đã chốt hợp lệ trước hạn chế được xử lý theo trạng thái thanh toán, không bị ghi nợ lặp.
- Số dư khả dụng tính cả giữ chỗ và phong tỏa còn hiệu lực.
- Khoản giữ chỗ được chuyển thành bút toán hoặc giải phóng đúng một lần.
- Gỡ tạm ngừng không tự động giải tỏa các khoản phong tỏa độc lập.
- Một tài khoản không bị kích hoạt hoặc gỡ hạn chế hai lần theo cách tạo tác động tài chính lặp.

Nếu tài khoản có hai lệnh ghi nợ độc lập đồng thời, mỗi lệnh phải kiểm tra số dư mới nhất. Nếu một quyết định tạm ngừng xuất hiện giữa hai lệnh, lệnh thứ hai phải kiểm tra trạng thái mới và tuân thủ phạm vi quyết định.

### 9.3. Xử lý giao dịch chưa rõ kết quả

Nếu kênh bị timeout sau khi gửi lệnh, ngân hàng không thể kết luận lệnh thất bại chỉ từ việc mất phản hồi. Cần:

1. Giữ nguyên mã tham chiếu của lệnh ban đầu.
2. Tra cứu trạng thái tiếp nhận, trạng thái ghi sổ, giữ chỗ và trạng thái thanh toán.
3. Đối chiếu mã bút toán, tài khoản nguồn, số tiền, người thụ hưởng và thời điểm.
4. Nếu đã ghi sổ, trả kết quả ban đầu và không tạo bút toán thứ hai.
5. Nếu chưa ghi sổ và không còn xử lý dở dang, tiếp tục cùng lệnh theo quy tắc được phép.
6. Nếu chưa thể xác định, giữ trạng thái chờ tra soát; không yêu cầu khách hàng tạo lệnh mới với mã khác.
7. Khi có kết quả, cập nhật trạng thái, số dư, khoản giữ chỗ và thông báo phù hợp.

Nếu tài khoản bị tạm ngừng trong lúc giao dịch chưa rõ kết quả, ngân hàng cần giữ nguyên việc tra cứu và đối soát. Tạm ngừng không làm mất mã lệnh hoặc biến một giao dịch chưa rõ thành thất bại. Khi xác định lệnh đã hoàn tất trước thời điểm hạn chế, ghi nhận kết quả gốc; nếu chưa chốt và thuộc phạm vi bị chặn, xử lý theo quyết định.

### 9.4. Đối soát cuối ngày

Đối soát tài khoản và trạng thái cần kiểm tra:

- Trạng thái tài khoản tại thời điểm nhận lệnh và thời điểm chốt.
- Thời điểm hiệu lực của quyết định kích hoạt, tạm ngừng hoặc gỡ.
- Mã giao dịch, tài khoản nguồn/nhận, số tiền và người thụ hưởng.
- Bút toán ghi nợ, ghi có và mã giao dịch thanh toán.
- Khoản giữ chỗ, phong tỏa, giải tỏa hoặc chuyển đổi thành ghi nợ.
- Giao dịch bị từ chối nhưng vẫn có bút toán.
- Giao dịch được chấp nhận trước khi tạm ngừng nhưng kết quả thanh toán chưa về.
- Giao dịch nhận tiền trong thời gian chỉ chặn ghi nợ.
- Phí, lãi, trích nợ tự động và khoản phải thu trong thời gian tạm ngừng.

Các trường hợp sai lệch phải có mã tham chiếu, số tiền, trạng thái, nguyên nhân sơ bộ, người phụ trách và thời hạn xử lý. Không sửa trực tiếp trạng thái hoặc số dư để làm khớp báo cáo nếu chưa có căn cứ và bút toán điều chỉnh.

## 10. Ngoại lệ nghiệp vụ

| Tình huống | Rủi ro | Cách xử lý |
|---|---|---|
| Khách hàng nộp tiền nhưng tài khoản chưa kích hoạt | Tiền đã nhận nhưng khách hàng không thể sử dụng | Xác định sản phẩm có cho phép ghi có trước kích hoạt không; lưu tiền chờ và điều kiện giải ngân |
| Kích hoạt khi còn cảnh báo chưa xử lý | Cho phép sử dụng tài khoản chưa đủ điều kiện | Chặn kích hoạt theo phạm vi và chuyển cấp xử lý |
| Đổi trạng thái nhưng không lưu thời điểm hiệu lực | Không xác định được lệnh nào hợp lệ | Lưu thời điểm, múi giờ, người phê duyệt và căn cứ |
| Tạm ngừng toàn phần nhưng vẫn ghi có | Sai phạm vi hoặc sai cấu hình | Kiểm tra hướng giao dịch và xử lý tiền đến theo quyết định |
| Chỉ chặn ghi nợ nhưng chặn cả ghi có | Từ chối nhầm khoản tiền đến hợp lệ | Phân biệt rõ ghi nợ và ghi có trong quyết định |
| Tạm ngừng kênh nhưng khóa nhầm tài khoản | Khách hàng mất quyền giao dịch qua kênh khác | Tách trạng thái kênh và trạng thái tài khoản |
| Tài khoản có khoản giữ chỗ khi tạm ngừng | Giải phóng sai làm tăng số dư khả dụng | Tra cứu giao dịch gốc và mốc thanh toán trước khi giải phóng |
| Gỡ tạm ngừng nhưng còn phong tỏa độc lập | Khách hàng hiểu nhầm toàn bộ tiền đã khả dụng | Giữ nguyên phong tỏa và hiển thị đúng số dư khả dụng |
| Tạm ngừng khi lệnh đang chuyển tiền | Không rõ lệnh có được tiếp tục không | Dựa trên mốc chốt, trạng thái clearing và phạm vi quyết định |
| Tài khoản nhận tiền trong thời gian bị chặn ghi nợ | Số dư tăng nhưng không sử dụng được | Ghi có nếu được phép; giữ nguyên hạn chế sử dụng |
| Phí định kỳ đến hạn khi tài khoản bị tạm ngừng | Thu phí trái hạn chế hoặc bỏ sót nghĩa vụ | Áp dụng điều khoản, phạm vi chặn ghi nợ và phương án thu hợp lệ |
| Khoản vay đến hạn nhưng tài khoản trả nợ bị tạm ngừng | Khách hàng có nguy cơ quá hạn | Thông báo và sử dụng phương thức trả nợ thay thế được chấp nhận |
| Tạm ngừng hết thời hạn nhưng căn cứ chưa được xử lý | Tự động mở lại trái quyết định | Yêu cầu rà soát hoặc áp dụng quy tắc gia hạn hợp lệ |
| Tài khoản bị tạm ngừng do yêu cầu giả mạo | Kẻ gian có thể tự gỡ hạn chế | Xác thực người yêu cầu và kiểm tra thẩm quyền độc lập |
| Hai lệnh đồng thời cùng sử dụng số dư cũ | Ghi nợ vượt số dư khả dụng | Kiểm tra và giữ chỗ nguyên tử trên tài khoản |
| Gửi lại cùng lệnh sau timeout | Ghi nợ hai lần | Dùng mã tham chiếu và nội dung lệnh để trả kết quả cũ |
| Gỡ hạn chế và giao dịch mới đến đồng thời | Giao dịch được xử lý theo trạng thái không nhất quán | Xác định thời điểm hiệu lực và kiểm tra lại tại điểm chốt |

## 11. Ví dụ nghiệp vụ xuyên suốt

### 11.1. Tài khoản mới được kích hoạt

Chị Hương mở tài khoản thanh toán. Hồ sơ đã được xác minh, hợp đồng đã ký nhưng tài khoản chưa kích hoạt vì cần hoàn tất bước xác nhận cuối cùng. Trạng thái tài khoản là chưa kích hoạt; khách hàng chưa được chuyển tiền ra.

Ngân hàng nhận khoản nộp ban đầu 2.000.000 đồng theo quy tắc sản phẩm cho phép ghi có trước kích hoạt. Khoản tiền được ghi nhận và liên kết với tài khoản. Sau khi hoàn tất xác nhận, tài khoản chuyển sang hoạt động. Việc kích hoạt không ghi có thêm 2.000.000 đồng; số dư vẫn phản ánh khoản nộp ban đầu.

Nếu khách hàng gửi lệnh chuyển tiền trước thời điểm kích hoạt, lệnh bị từ chối theo quy tắc. Sau khi kích hoạt, khách hàng phải tạo và xác nhận lệnh mới; ngân hàng không tự thực hiện lệnh cũ đã bị từ chối.

### 11.2. Tài khoản đang hoạt động bị tạm ngừng ghi nợ

Anh Minh có tài khoản với số dư sổ cái 40.000.000 đồng, khoản phong tỏa 5.000.000 đồng và giữ chỗ lệnh chuyển 3.000.000 đồng. Số dư khả dụng là 32.000.000 đồng. Ngân hàng nhận yêu cầu tạm ngừng ghi nợ hợp lệ có hiệu lực ngay.

Sau thời điểm hiệu lực:

- Lệnh chuyển mới bị từ chối.
- Khoản tiền đến hợp lệ vẫn có thể được ghi có nếu quyết định chỉ chặn ghi nợ.
- Khoản giữ chỗ 3.000.000 đồng được xử lý theo trạng thái lệnh gốc; không tự động giải phóng nếu lệnh đã gửi sang hệ thống thanh toán.
- Khoản phong tỏa 5.000.000 đồng tiếp tục tồn tại theo căn cứ riêng.
- Số dư sổ cái và số dư khả dụng được cập nhật theo bút toán và khoản giữ chỗ thực tế, không đổi chỉ vì trạng thái tài khoản chuyển sang tạm ngừng.

Nếu lệnh cũ hoàn tất, ngân hàng ghi nhận kết quả gốc. Nếu lệnh thất bại và không có bút toán, khoản giữ chỗ được giải phóng đúng một lần.

### 11.3. Gỡ tạm ngừng nhưng vẫn còn khoản phong tỏa

Sau khi hoàn tất xác minh, ngân hàng có quyết định gỡ tạm ngừng ghi nợ. Tuy nhiên, khoản phong tỏa 5.000.000 đồng vẫn còn hiệu lực theo căn cứ độc lập. Tài khoản chuyển lại trạng thái hoạt động nhưng số dư khả dụng vẫn thấp hơn số dư sổ cái 5.000.000 đồng cộng các khoản giữ chỗ còn hiệu lực.

Khách hàng có thể thực hiện giao dịch trong phạm vi số dư khả dụng và hạn mức. Không được giải tỏa khoản phong tỏa chỉ vì trạng thái tài khoản đã hoạt động trở lại.

### 11.4. Hai lệnh độc lập và một lần gửi lại

Tài khoản của chị Lan có số dư khả dụng 12.000.000 đồng. Chị chủ động tạo lệnh A chuyển 4.000.000 đồng và lệnh B chuyển 5.000.000 đồng, hai mã tham chiếu riêng. Nếu cả hai đủ điều kiện, tổng ghi nợ là 9.000.000 đồng và số dư khả dụng còn 3.000.000 đồng.

Phản hồi của lệnh B bị mất. Ứng dụng gửi lại cùng mã B và cùng nội dung. Ngân hàng trả kết quả lệnh B đã có; không ghi nợ thêm 5.000.000 đồng.

Nếu tài khoản bị tạm ngừng ghi nợ sau khi lệnh A đã ghi sổ nhưng trước khi lệnh B được chấp nhận, lệnh A giữ nguyên kết quả; lệnh B bị từ chối nếu chưa đạt mốc chốt và thuộc phạm vi bị chặn. Kết quả phải dựa trên thời điểm hiệu lực và trạng thái xử lý của từng lệnh.

## 12. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau tập trung vào trạng thái tài khoản, điều kiện giao dịch, tác động số dư và khả năng đối soát. Điều kiện cụ thể của từng sản phẩm và phạm vi hạn chế phải lấy từ hợp đồng, chính sách và quyết định đã được phê duyệt.

### 12.1. Chưa kích hoạt và kích hoạt

1. **Tạo tài khoản chưa kích hoạt:** Khi hồ sơ đã tạo nhưng còn thiếu điều kiện kích hoạt, tài khoản được giữ ở trạng thái chưa kích hoạt và các giao dịch bị chặn đúng phạm vi.
2. **Không tự phát sinh số dư:** Khi trạng thái chuyển từ chưa kích hoạt sang hoạt động, số dư không tự thay đổi nếu không có giao dịch tiền riêng.
3. **Ghi có trước kích hoạt:** Nếu sản phẩm cho phép nhận tiền trước kích hoạt, khoản tiền được ghi nhận đúng và trạng thái khả dụng phản ánh đúng quyền sử dụng.
4. **Chặn ghi nợ trước kích hoạt:** Lệnh chuyển tiền mới bị từ chối khi tài khoản chưa được phép ghi nợ.
5. **Điều kiện đầy đủ:** Chỉ kích hoạt khi hồ sơ, hợp đồng, phê duyệt và điều kiện sản phẩm đã đạt.
6. **Ngày hiệu lực:** Hệ thống lưu thời điểm kích hoạt và áp dụng đúng cho các lệnh đến trước/sau thời điểm đó.
7. **Tách trạng thái kênh:** Khi tài khoản hoạt động nhưng kênh số chưa kích hoạt, khách hàng không thể giao dịch qua kênh đó nhưng các kênh được phép khác vẫn hoạt động.

### 12.2. Đang hoạt động và tạm ngừng

8. **Kiểm tra từng giao dịch:** Tài khoản hoạt động vẫn kiểm tra quyền, số dư, hạn mức và cảnh báo trước khi chấp nhận giao dịch.
9. **Tạm ngừng có căn cứ:** Mỗi quyết định tạm ngừng lưu nguyên nhân, phạm vi, người phê duyệt và thời điểm hiệu lực.
10. **Chặn đúng hướng:** Khi chỉ chặn ghi nợ, giao dịch ghi nợ bị từ chối và giao dịch ghi có hợp lệ được xử lý theo quyết định.
11. **Tạm ngừng toàn phần:** Khi quyết định chặn cả ghi nợ và ghi có, các nghiệp vụ thuộc phạm vi bị chặn không được ghi sổ.
12. **Tách kênh và tài khoản:** Khi chỉ khóa thẻ hoặc kênh ngân hàng số, tài khoản không tự chuyển sang tạm ngừng toàn bộ.
13. **Không tự đóng:** Khi tài khoản tạm ngừng, lịch sử và số dư được bảo toàn; tài khoản không bị chuyển sang đóng nếu chưa hoàn tất quy trình.
14. **Gỡ đúng thẩm quyền:** Chỉ gỡ tạm ngừng khi có căn cứ và phê duyệt hợp lệ.
15. **Phong tỏa độc lập:** Khi gỡ tạm ngừng nhưng còn phong tỏa theo căn cứ khác, số dư khả dụng vẫn trừ khoản phong tỏa.

### 12.3. Số dư, phí và giao dịch đang xử lý

16. **Số dư khả dụng:** Khi có phong tỏa và giữ chỗ, số dư khả dụng được tính đúng và không trừ lặp.
17. **Giữ chỗ chuyển thành ghi nợ:** Khi lệnh thành công, khoản giữ chỗ chuyển thành ghi nợ mà không làm giảm số dư lần thứ hai.
18. **Giải phóng giữ chỗ:** Khi lệnh thất bại và chưa ghi sổ, khoản giữ chỗ được giải phóng đúng một lần.
19. **Phí trong thời gian tạm ngừng:** Phí chỉ được thu nếu hợp đồng và phạm vi quyết định cho phép; nếu chưa thu được, trạng thái phải phản ánh đúng.
20. **Lãi tiền gửi:** Lãi được tính và trả theo điều khoản sản phẩm; việc tạm ngừng không tự thay đổi lãi suất hoặc ngày đáo hạn.
21. **Trả nợ:** Khi tài khoản trả nợ bị chặn ghi nợ, hệ thống không tự trích nợ trái quyết định và cung cấp phương thức xử lý theo quy định sản phẩm.
22. **Lệnh đang xử lý:** Khi tài khoản tạm ngừng trong lúc lệnh đang chờ, hệ thống xác định mốc chốt và trạng thái thanh toán trước khi hủy, tiếp tục hoặc giải phóng giữ chỗ.

### 12.4. Chống trùng, tải cao và đối soát

23. **Gửi lại cùng lệnh:** Khi cùng mã tham chiếu và nội dung được gửi lại sau timeout, hệ thống trả kết quả ban đầu và không tạo bút toán thứ hai.
24. **Hai lệnh độc lập:** Hai lệnh có mã riêng và được khách hàng xác nhận riêng được xử lý độc lập nếu đủ điều kiện, dù cùng tài khoản và số tiền.
25. **Cạnh tranh số dư:** Hai lệnh đồng thời không được cùng sử dụng một số dư khả dụng cũ để ghi nợ vượt tiền.
26. **Trạng thái thay đổi đồng thời:** Lệnh chưa đạt điểm chốt phải kiểm tra trạng thái tài khoản mới nhất; quyết định tạm ngừng có hiệu lực được áp dụng đúng phạm vi.
27. **Độ trễ:** Báo cáo vận hành có p50, p95, p99 và tỷ lệ timeout cho tra cứu trạng thái, tiếp nhận lệnh, ghi sổ và đối soát.
28. **Kết quả chưa rõ:** Khi timeout xảy ra, khách hàng và nhân viên tra cứu được theo mã tham chiếu; timeout không tự động bị coi là thất bại.
29. **Đối soát:** Giao dịch lệch trạng thái, thiếu bút toán, giữ chỗ không giải phóng hoặc ghi nợ sau thời điểm tạm ngừng được đưa vào danh sách ngoại lệ.
30. **Lịch sử và dấu vết:** Mọi thay đổi trạng thái, quyết định, phê duyệt, điều chỉnh số dư và kết quả tra soát có thể truy xuất theo thời điểm và người xử lý.

## 13. Nguyên tắc quản lý trạng thái tài khoản

Trạng thái tài khoản phải mô tả chính xác quyền sử dụng tại thời điểm giao dịch. Chưa kích hoạt có nghĩa là chưa đủ điều kiện bắt đầu sử dụng theo sản phẩm; đang hoạt động có nghĩa là được giao dịch trong phạm vi hợp đồng, quyền và hạn mức; tạm ngừng có nghĩa là đang áp dụng một biện pháp hạn chế có căn cứ, phạm vi và thời điểm hiệu lực.

Mỗi lần thay đổi trạng thái cần được liên kết với chủ tài khoản, tài khoản, sản phẩm, quyết định, giao dịch đang chờ và các khoản tiền bị giữ. Ngân hàng phải giữ đúng số dư sổ cái, số dư khả dụng, khoản phong tỏa và khoản giữ chỗ; không biến thay đổi trạng thái thành bút toán tiền.

Khi giao dịch chưa rõ kết quả, phải tra cứu và đối soát theo mã tham chiếu trước khi cho phép gửi lệnh mới. Một lệnh được gửi lại không được ghi nợ lần thứ hai; hai lệnh hợp lệ có mã riêng vẫn được xử lý độc lập nếu đủ điều kiện. Trong tải cao, yêu cầu độ trễ phải đi cùng tính đúng của số dư và khả năng xác định trạng thái cuối cùng. Đây là cơ sở để khách hàng, vận hành và kế toán giải thích được vì sao một giao dịch được thực hiện, bị từ chối hoặc còn chờ xử lý.
