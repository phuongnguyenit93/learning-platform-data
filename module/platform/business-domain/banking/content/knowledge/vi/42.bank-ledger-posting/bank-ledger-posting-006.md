# Ghi sổ ngay và ghi nhận qua tài khoản trung gian

## 1. Mục tiêu nghiệp vụ

Khi một giao dịch ngân hàng phát sinh, ngân hàng phải xác định thời điểm ghi nhận vào tài khoản khách hàng, tài khoản đối ứng nào được sử dụng và khi nào khoản tiền được quyết toán. Có giao dịch được ghi trực tiếp vào tài khoản khách hàng ngay khi đủ điều kiện; có giao dịch phải đi qua tài khoản clearing, phải trả, phải thu hoặc tài khoản chờ để phản ánh tiền đang chuyển, chưa xác định được người nhận hoặc chưa có kết quả cuối cùng.

Hai cách ghi nhận có mục đích khác nhau:

- **Ghi sổ ngay (direct/immediate posting):** ghi bút toán trực tiếp vào tài khoản khách hàng và tài khoản đối ứng phù hợp khi điều kiện ghi sổ đã đạt. Ví dụ chuyển khoản nội bộ đã xác thực và được chấp nhận: ghi Nợ tài khoản người chuyển, ghi Có tài khoản người nhận trong cùng một giao dịch kế toán.
- **Ghi nhận qua tài khoản trung gian (intermediary/clearing/suspense posting):** trước hết ghi nhận khoản phải thu, phải trả, tiền đang chuyển hoặc khoản chưa xác định vào tài khoản trung gian; sau khi nhận kết quả thanh toán hoặc xác minh được đối tượng, ngân hàng mới tất toán tài khoản trung gian và ghi Có/Ghi Nợ tài khoản khách hàng tương ứng.

Tài khoản trung gian không phải tài khoản khách hàng và không phải nơi để giữ số dư không có căn cứ. Mỗi khoản phải có mã giao dịch gốc, đối tác, đồng tiền, số tiền, ngày giá trị, lý do đang chờ và điều kiện tất toán.

Phân tích nghiệp vụ phải trả lời:

- Sự kiện nào cho phép ghi Nợ hoặc ghi Có tài khoản khách hàng?
- Giao dịch đã được tiếp nhận, phê duyệt, giữ tiền, ghi sổ hay quyết toán?
- Tiền đã thực sự chuyển giữa các ngân hàng chưa?
- Nếu chưa xác định được người nhận, khoản tiền được ghi nhận vào tài khoản nào?
- Tài khoản trung gian là clearing, phải thu, phải trả, nostro/vostro hay suspense?
- Số dư sổ cái, số dư khả dụng và hạn mức thay đổi tại từng bước nào?
- Khi giao dịch bị từ chối, trả lại hoặc timeout, bút toán nào được đảo/điều chỉnh?
- Làm sao phân biệt retry cùng một chỉ thị với hai lệnh hợp lệ cùng làm giảm số dư?
- Tải cao, cuối ngày và đối soát liên ngân hàng được kiểm soát thế nào?

Nội dung tập trung vào ghi sổ ngân hàng và bản chất của tài khoản trung gian. Tên tài khoản, sơ đồ định khoản, thời điểm ghi nhận, ngày giá trị và quy tắc finality phải theo hệ thống tài khoản, sản phẩm, hợp đồng, quy định kế toán và quy tắc thanh toán áp dụng tại ngân hàng. Các bút toán dưới đây là ví dụ nghiệp vụ, không phải hệ thống tài khoản bắt buộc cho mọi ngân hàng.

## 2. Phân biệt ghi sổ khách hàng, ghi sổ cái và quyết toán

### 2.1. Ghi sổ tài khoản khách hàng

Ghi sổ tài khoản khách hàng là sự kiện làm thay đổi số dư được theo dõi trên sổ phụ/sub-ledger của khách hàng. Với tài khoản tiền gửi:

- Ghi Nợ tài khoản tiền gửi làm giảm nghĩa vụ tiền gửi của ngân hàng đối với khách hàng.
- Ghi Có tài khoản tiền gửi làm tăng nghĩa vụ tiền gửi của ngân hàng đối với khách hàng.

Một thông báo “đã tiếp nhận” hoặc “đã phê duyệt” không tự động là bút toán ghi sổ. Nếu sản phẩm tạo khoản giữ, số dư khả dụng có thể giảm trước khi số dư sổ cái thay đổi.

### 2.2. Ghi sổ cái tổng hợp

Sổ cái (general ledger) phản ánh tài sản, nợ phải trả, vốn, thu nhập và chi phí của ngân hàng. Số dư tài khoản khách hàng trong sổ phụ phải được đối chiếu với tài khoản tổng hợp tương ứng trên sổ cái.

Ví dụ tổng tiền gửi khách hàng được tổng hợp vào tài khoản nợ phải trả tiền gửi. Việc một khách hàng được ghi Có phải làm tăng nghĩa vụ tiền gửi của ngân hàng và được phản ánh nhất quán trong sổ phụ và sổ cái.

### 2.3. Clearing/settlement

Clearing là quá trình trao đổi, xác định và đối chiếu nghĩa vụ thanh toán giữa các bên tham gia. Settlement là quá trình quyết toán nghĩa vụ bằng tiền/tài sản thanh toán theo quy tắc của hệ thống.

Một giao dịch có thể đã ghi Nợ tài khoản người gửi nhưng chưa settlement giữa hai ngân hàng. Ngược lại, ngân hàng nhận có thể đã nhận tiền thanh toán nhưng chưa xác định được tài khoản người hưởng để ghi Có.

Vì vậy:

- Ghi Nợ khách hàng không nhất thiết đồng nghĩa settlement đã hoàn tất.
- Nhận thông điệp thanh toán không nhất thiết đồng nghĩa đã nhận được tiền.
- Nhận được tiền không nhất thiết đồng nghĩa đã xác định đúng người thụ hưởng.
- Ghi Có khách hàng trước settlement có thể tạo rủi ro tín dụng/thu hồi cho ngân hàng và chỉ được thực hiện theo chính sách.

### 2.4. Ngày giao dịch, ngày hạch toán và ngày giá trị

| Mốc | Ý nghĩa |
|---|---|
| Thời điểm khách tạo lệnh | Thời điểm khách gửi chỉ thị trên kênh |
| Thời điểm ngân hàng tiếp nhận | Thời điểm ngân hàng ghi nhận yêu cầu |
| Thời điểm ghi sổ (posting/booking time) | Thời điểm bút toán được ghi nhận trên sổ |
| Ngày hạch toán (accounting/booking date) | Ngày kế toán ghi nhận giao dịch theo lịch ngân hàng |
| Ngày giá trị (value date) | Ngày khoản tiền có hiệu lực tính lãi/quyền lợi theo quy tắc |
| Ngày clearing | Ngày trao đổi/đối chiếu nghĩa vụ thanh toán |
| Ngày settlement | Ngày nghĩa vụ thanh toán được quyết toán |

Các mốc có thể trùng hoặc khác nhau. Không tự đổi ngày giá trị chỉ để làm khớp thông báo hoặc báo cáo. Nếu cần điều chỉnh ngày giá trị, phải có căn cứ, phê duyệt và bút toán/điều chỉnh lãi liên quan.

## 3. Bản chất kế toán của các tài khoản thường gặp

### 3.1. Tài khoản tiền gửi khách hàng

Tiền gửi khách hàng thường là khoản nợ phải trả của ngân hàng:

- Ghi Có làm tăng số dư tiền gửi và nghĩa vụ của ngân hàng.
- Ghi Nợ làm giảm số dư tiền gửi và nghĩa vụ của ngân hàng.

Đây là điểm dễ nhầm khi đọc bút toán. “Ghi Có tài khoản khách hàng” là tiền của khách tăng, nhưng ở góc nhìn sổ cái ngân hàng, nợ phải trả tiền gửi tăng.

### 3.2. Tài khoản tiền mặt và tài sản thanh toán

Tiền mặt tại quỹ, tài khoản thanh toán tại ngân hàng trung ương hoặc tài khoản nostro tại ngân hàng đại lý thường là tài sản của ngân hàng:

- Ghi Nợ làm tăng tài sản.
- Ghi Có làm giảm tài sản.

Khi ngân hàng chuyển tiền ra qua tài khoản thanh toán, tài sản thanh toán thường giảm ở bước settlement.

### 3.3. Tài khoản phải trả thanh toán

Tài khoản phải trả clearing/interbank payable phản ánh nghĩa vụ ngân hàng còn phải thanh toán cho hệ thống hoặc đối tác. Khi nghĩa vụ được hình thành, khoản phải trả tăng; khi settlement hoàn tất, khoản phải trả giảm.

### 3.4. Tài khoản phải thu thanh toán

Tài khoản phải thu clearing/interbank receivable phản ánh khoản ngân hàng có quyền nhận từ hệ thống hoặc đối tác. Khi ngân hàng ghi Có khách trước khi tiền settlement đến, ngân hàng có thể ghi nhận một khoản phải thu nếu chính sách và quy tắc cho phép. Khoản phải thu phải được thu hồi/đối chiếu khi settlement.

### 3.5. Tài khoản clearing

Tài khoản clearing dùng để tập hợp các khoản đang đi qua một quy trình bù trừ hoặc thanh toán. Tài khoản này thường có thể có số dư tạm thời do lệch thời điểm giữa ghi sổ và settlement.

Số dư clearing phải giải thích được bằng danh sách giao dịch đang chờ, chênh lệch thời điểm hoặc ngoại lệ có người xử lý. Không được dùng tài khoản clearing như một tài khoản “để đó” cho mọi khoản không biết hạch toán vào đâu.

### 3.6. Tài khoản suspense/treo/chờ xác minh

Tài khoản suspense dùng cho khoản đã phát sinh nhưng chưa đủ thông tin để ghi nhận vào tài khoản cuối cùng hoặc chưa xác định được đối tượng xử lý. Ví dụ ngân hàng nhận được tiền nhưng nội dung chuyển khoản thiếu/sai số tài khoản.

Suspense không phải thu nhập của ngân hàng. Không chuyển số dư treo sang thu nhập hoặc xóa bỏ chỉ vì khoản tiền đã nằm lâu. Cần xác minh chủ sở hữu, căn cứ pháp lý và quy trình xử lý số dư chưa xác định.

### 3.7. Nostro và vostro

- **Nostro:** tài khoản của ngân hàng tại một ngân hàng khác; thường là tài sản của ngân hàng mở tài khoản.
- **Vostro:** tài khoản của ngân hàng khác mở tại ngân hàng mình; thường được nhìn nhận là khoản nợ phải trả của ngân hàng giữ tài khoản.

Khi tiền được chuyển qua ngân hàng đại lý, số dư nostro/vostro và sao kê đối tác là bằng chứng quan trọng để xác nhận dòng tiền. Không đồng nhất tài khoản nostro với tài khoản khách hàng.

## 4. Khi nào ghi sổ ngay?

Ghi sổ ngay phù hợp khi ngân hàng đã có đủ căn cứ để ghi nhận nghĩa vụ với khách hàng và tài khoản đối ứng được xác định rõ. Các trường hợp thường gặp:

- Chuyển khoản nội bộ giữa hai tài khoản cùng ngân hàng đã được xác thực và chấp nhận.
- Nộp tiền mặt tại quầy sau khi kiểm đếm và chấp nhận tiền.
- Rút tiền mặt khi giao dịch được duyệt và tiền được giao theo quy trình.
- Chuyển đổi giữa tài khoản thanh toán và tiền gửi có kỳ hạn khi đủ điều kiện.
- Ghi Có khoản chuyển đến khi ngân hàng nhận đã xác định được người thụ hưởng và điều kiện ghi sổ đã đạt.
- Ghi Nợ khoản thanh toán khi sản phẩm cho phép ghi Nợ ở thời điểm chấp nhận lệnh.

“Ghi sổ ngay” không có nghĩa là bỏ qua kiểm soát. Trước khi ghi sổ vẫn phải kiểm tra:

- Chỉ thị và xác thực khách hàng.
- Tài khoản nguồn/đích và trạng thái tài khoản.
- Số dư khả dụng, khoản giữ, phong tỏa và hạn mức.
- Quyền phê duyệt nếu giao dịch cần duyệt.
- Phí, đồng tiền, tỷ giá và ngày giá trị.
- Điều kiện của sản phẩm và trạng thái thanh toán.
- Không có giao dịch retry đã được ghi sổ trước đó.

Với giao dịch cần clearing liên ngân hàng, ghi Nợ khách hàng ngay có thể được kết hợp với ghi Có tài khoản phải trả clearing. Đây là ghi sổ khách hàng ngay nhưng vẫn có tài khoản trung gian ở phía đối ứng. Vì vậy, “ghi sổ ngay” và “có tài khoản trung gian” không phải lúc nào cũng là hai lựa chọn loại trừ nhau.

## 5. Khi nào cần ghi nhận qua tài khoản trung gian?

Tài khoản trung gian được dùng khi có khoảng cách về thời điểm, thông tin hoặc trách nhiệm giữa các bước nghiệp vụ. Ví dụ:

- Ngân hàng đã ghi Nợ khách gửi nhưng chưa quyết toán cho ngân hàng nhận.
- Ngân hàng đã nhận tiền nhưng chưa xác định được tài khoản người hưởng.
- Ngân hàng ghi Có khách trước settlement và cần theo dõi khoản phải thu từ hệ thống thanh toán.
- Giao dịch bị trả lại nhưng chưa đối chiếu được với giao dịch gốc.
- Một batch có các dòng đã xử lý và các dòng chưa xử lý.
- Giao dịch qua ngân hàng đại lý có chênh lệch ngày giá trị hoặc phí trung gian.
- Tiền nhận về chưa rõ là khoản vay, thanh toán hóa đơn, hoàn tiền hay chuyển nhầm.

Việc dùng tài khoản trung gian phải có mục đích cụ thể:

1. Phản ánh đúng tài sản/nợ phải trả đang tồn tại.
2. Không ghi Có/Ghi Nợ nhầm tài khoản khách hàng.
3. Theo dõi được tiền đang chuyển hoặc nghĩa vụ chưa tất toán.
4. Cho phép đối chiếu từng giao dịch với thông điệp và sao kê đối tác.
5. Có điều kiện và thời hạn tất toán.

Không đưa mọi giao dịch pending vào một tài khoản treo chung mà không phân loại. Khoản phải trả cho ngân hàng khác, khoản phải thu từ clearing và tiền nhận chưa rõ chủ sở hữu có bản chất khác nhau.

## 6. Cây quyết định chọn cách ghi nhận

| Câu hỏi nghiệp vụ | Cách xử lý thường gặp |
|---|---|
| Đã xác thực chỉ thị và đủ điều kiện ghi sổ chưa? | Nếu chưa, giữ ở trạng thái chờ/từ chối; không ghi sổ giao dịch chính |
| Tài khoản khách hàng và người hưởng đã xác định rõ chưa? | Nếu chưa, dùng tài khoản chờ phù hợp khi đã nhận tiền; không ghi Có nhầm |
| Tiền đã được nhận/quyết toán hay mới có thông điệp? | Nếu mới có thông điệp, theo dõi phải thu/đang chờ theo quy tắc |
| Giao dịch nội bộ cùng ngân hàng? | Có thể ghi Nợ/Có trực tiếp trong một journal |
| Giao dịch liên ngân hàng đã ghi Nợ khách nhưng chưa settlement? | Ghi Có phải trả clearing và theo dõi đến settlement |
| Ngân hàng có cho phép ghi Có trước settlement? | Nếu có, ghi nhận khoản phải thu và quản trị rủi ro; nếu không, chờ tiền đến |
| Giao dịch đã bị trả lại? | Ghi nhận return và đối ứng với khoản phải trả/phải thu hoặc khách hàng theo trạng thái |
| Giao dịch bị timeout chưa rõ đã ghi sổ chưa? | Tra cứu mã gốc và bút toán trước khi retry |

Quyết định cuối cùng phải theo sản phẩm, hợp đồng và quy tắc của hệ thống thanh toán. Không tự suy luận rằng mọi giao dịch liên ngân hàng đều phải ghi Nợ khách trước settlement hoặc mọi khoản nhận về đều được ghi Có ngay.

## 7. Ví dụ 1: Chuyển khoản nội bộ ghi sổ trực tiếp

### 7.1. Dữ kiện

Khách hàng A chuyển 5.000.000 VND từ tài khoản thanh toán A sang tài khoản B cùng ngân hàng. Hai tài khoản hoạt động bình thường, lệnh đã xác thực, số dư đủ, không có phí và không có điều kiện chờ.

Số dư trước giao dịch:

| Tài khoản | Số dư sổ cái |
|---|---:|
| A | 20.000.000 VND |
| B | 4.000.000 VND |

### 7.2. Bút toán trực tiếp

~~~text
Nợ  Tiền gửi khách hàng A       5.000.000
Có  Tiền gửi khách hàng B       5.000.000
~~~

Đây là một journal cân bằng. Không cần tạo khoản phải trả clearing liên ngân hàng vì tiền chỉ dịch chuyển giữa hai nghĩa vụ tiền gửi trong cùng ngân hàng.

### 7.3. Số dư sau ghi sổ

| Tài khoản | Trước | Biến động | Sau |
|---|---:|---:|---:|
| A | 20.000.000 | -5.000.000 | 15.000.000 |
| B | 4.000.000 | +5.000.000 | 9.000.000 |

Giao dịch có thể được thông báo hoàn tất ngay khi journal được ghi nhận và các điều kiện sản phẩm đạt. Nếu chỉ mới tiếp nhận lệnh mà chưa ghi journal, không được thông báo tài khoản A đã bị trừ tiền hoặc B đã được ghi Có.

### 7.4. Nếu tài khoản B không nhận được tiền

Nếu phát hiện tài khoản B đóng, sai hoặc bị hạn chế trước khi ghi sổ, ngân hàng nên từ chối hoặc yêu cầu sửa chỉ thị theo quy tắc. Nếu quy trình đã ghi Nợ A và chuyển tiền sang tài khoản phải trả nội bộ/chờ xử lý, cần giữ khoản đó với mã giao dịch gốc rồi:

- Ghi Có B nếu xác minh đủ điều kiện.
- Hoặc hoàn lại A bằng bút toán đối ứng nếu không thể ghi Có.

Không ghi Có một tài khoản khác chỉ để hoàn tất giao dịch.

## 8. Ví dụ 2: Chuyển tiền liên ngân hàng qua tài khoản phải trả clearing

### 8.1. Dữ kiện

Khách hàng A tại ngân hàng X chuyển 10.000.000 VND đến tài khoản B tại ngân hàng Y. Ngân hàng X chấp nhận lệnh và ghi Nợ A trước khi settlement liên ngân hàng hoàn tất. Ngân hàng X sử dụng tài khoản phải trả clearing để theo dõi nghĩa vụ chuyển tiền.

### 8.2. Khi ghi Nợ khách hàng

~~~text
Nợ  Tiền gửi khách hàng A                 10.000.000
Có  Phải trả thanh toán liên ngân hàng    10.000.000
~~~

Tác động:

- Số dư sổ cái A giảm 10 triệu.
- Ngân hàng X ghi nhận nghĩa vụ phải trả qua hệ thống thanh toán.
- Tiền chưa nhất thiết đã rời tài khoản settlement/nostro.
- Giao dịch cần theo dõi clearing cho đến khi có kết quả.

Thông báo cho A có thể xác nhận đã ghi Nợ, nhưng không nên khẳng định B đã được ghi Có nếu ngân hàng Y chưa xác nhận.

### 8.3. Khi settlement hoàn tất

Giả sử hệ thống thanh toán xác nhận nghĩa vụ 10 triệu đã được quyết toán và tài sản thanh toán của ngân hàng X giảm:

~~~text
Nợ  Phải trả thanh toán liên ngân hàng    10.000.000
Có  Tài khoản thanh toán/nostro           10.000.000
~~~

Tài khoản phải trả clearing được tất toán. Tài khoản thanh toán/nostro giảm vì ngân hàng đã chuyển tiền.

### 8.4. Đối chiếu

Ngân hàng X phải đối chiếu:

- Mã giao dịch khách hàng.
- Mã lệnh thanh toán.
- Số tiền/đồng tiền.
- Thông điệp gửi đi.
- Kết quả clearing.
- Sao kê tài khoản settlement/nostro.
- Bút toán ghi Nợ khách hàng và bút toán tất toán payable.

Nếu clearing đã báo hoàn tất nhưng sao kê settlement chưa có dòng tương ứng, đưa vào ngoại lệ chờ xác minh; không tự xóa payable.

## 9. Ví dụ 3: Ngân hàng nhận tiền nhưng chưa xác định được người thụ hưởng

### 9.1. Dữ kiện

Ngân hàng Y nhận 10.000.000 VND từ hệ thống thanh toán, nhưng thông tin tài khoản nhận bị thiếu một chữ số. Tiền đã vào tài khoản thanh toán của ngân hàng Y, nhưng chưa xác định được khách hàng hưởng.

### 9.2. Khi nhận tiền

~~~text
Nợ  Tài khoản thanh toán/nostro            10.000.000
Có  Tiền nhận chưa xác định người hưởng    10.000.000
~~~

Tài khoản “tiền nhận chưa xác định người hưởng” là một khoản phải trả/chờ xử lý theo sơ đồ ngân hàng. Ngân hàng đã nhận tài sản thanh toán nhưng chưa đủ căn cứ ghi Có cho khách cụ thể.

Không ghi Có vào một tài khoản gần giống số tài khoản bị thiếu chữ số.

### 9.3. Sau khi xác minh đúng người hưởng

Khi tra soát xác định chính xác tài khoản B và đáp ứng điều kiện ghi Có:

~~~text
Nợ  Tiền nhận chưa xác định người hưởng    10.000.000
Có  Tiền gửi khách hàng B                  10.000.000
~~~

Khoản suspense được tất toán; tiền gửi khách hàng B tăng 10 triệu.

### 9.4. Nếu phải trả lại

Nếu không xác định được người hưởng và quy tắc yêu cầu trả lại:

~~~text
Nợ  Tiền nhận chưa xác định người hưởng    10.000.000
Có  Tài khoản thanh toán/nostro            10.000.000
~~~

Ngân hàng chuyển tiền trả lại qua luồng thanh toán và tất toán khoản chờ. Phí trả lại (nếu hợp lệ) được xử lý riêng theo biểu phí/thỏa thuận; không tự trừ vào tiền gốc khi chưa có căn cứ.

## 10. Ví dụ 4: Ghi Có khách hàng trước settlement

### 10.1. Dữ kiện

Ngân hàng Y nhận thông điệp chuyển tiền 20.000.000 VND từ ngân hàng X. Sản phẩm/quy tắc cho phép ngân hàng Y ghi Có khách B trước khi tiền settlement đến, với điều kiện ngân hàng Y chấp nhận rủi ro khoản phải thu.

Đây không phải quy tắc mặc định cho mọi giao dịch. Chỉ dùng ví dụ khi chính sách cho phép ghi Có sớm.

### 10.2. Khi ghi Có trước

~~~text
Nợ  Phải thu thanh toán từ ngân hàng X     20.000.000
Có  Tiền gửi khách hàng B                  20.000.000
~~~

Tài khoản B tăng 20 triệu. Ngân hàng Y đồng thời ghi nhận khoản phải thu từ ngân hàng X. Khoản phải thu phải có căn cứ từ thông điệp, đối tác, mã giao dịch và điều kiện thanh toán.

### 10.3. Khi settlement đến

~~~text
Nợ  Tài khoản thanh toán/nostro            20.000.000
Có  Phải thu thanh toán từ ngân hàng X     20.000.000
~~~

Khoản phải thu được tất toán.

### 10.4. Nếu giao dịch bị từ chối/trả lại

Nếu ngân hàng Y đã ghi Có B trước nhưng sau đó nhận kết quả hợp lệ rằng khoản thanh toán không được thực hiện, ngân hàng phải xử lý quyền thu hồi và bút toán theo thỏa thuận, quy tắc và pháp luật. Không tự động ghi Nợ tài khoản B nếu tài khoản đã sử dụng tiền hoặc việc thu hồi cần căn cứ/đồng ý riêng.

Trước khi ghi Có sớm, ngân hàng phải có chính sách về:

- Đối tác và loại thanh toán đủ điều kiện.
- Giới hạn số tiền và rủi ro.
- Trạng thái có thể thu hồi.
- Điều kiện khóa/giữ số dư nếu cần.
- Quyền ghi Nợ lại/thu hồi theo hợp đồng.
- Xử lý khi đối tác không settlement.

## 11. Phân biệt clearing, suspense, phải thu và phải trả

| Loại tài khoản | Bản chất | Ví dụ số dư | Điều kiện tất toán |
|---|---|---|---|
| Clearing payable | Nghĩa vụ phải trả qua hệ thống/đối tác | Lệnh đã ghi Nợ khách nhưng chưa settlement | Settlement hoặc return hợp lệ |
| Clearing receivable | Khoản phải thu từ hệ thống/đối tác | Đã ghi Có khách sớm, chờ nhận tiền | Nhận tiền hoặc điều chỉnh theo kết quả |
| Suspense/unidentified incoming | Tiền đã nhận nhưng chưa xác định người hưởng | Nhận tiền, sai/thiếu thông tin tài khoản | Xác minh người hưởng hoặc trả lại |
| Suspense/unmatched outgoing | Khoản chi/điều chỉnh chưa ghép được với giao dịch gốc | Return/chargeback chưa xác định giao dịch | Ghép tham chiếu hoặc xử lý theo quy trình |
| Nostro/settlement asset | Tài sản thanh toán của ngân hàng | Tiền tại ngân hàng đại lý/ngân hàng trung ương | Dòng tiền vào/ra và sao kê đối tác |
| Vostro | Nghĩa vụ của ngân hàng với ngân hàng khác có tài khoản tại mình | Số dư tài khoản ngân hàng đại lý | Thanh toán/điều chỉnh theo thỏa thuận |
| Inter-branch due to/from | Khoản phải thu/phải trả giữa đơn vị/chi nhánh | Giao dịch khác đơn vị hạch toán | Đối chiếu và hợp nhất nội bộ |

Không dùng một tài khoản suspense duy nhất để chứa cả payable, receivable và tiền chưa xác định. Việc phân loại đúng giúp xác định tài sản/nợ phải trả, tuổi khoản treo và trách nhiệm xử lý.

## 12. Tài khoản trung gian trong các nghiệp vụ khác

### 12.1. Nộp tiền mặt tại quầy

Khi tiền đã kiểm đếm và được chấp nhận:

~~~text
Nợ  Tiền mặt tại quỹ
Có  Tiền gửi khách hàng
~~~

Nếu tiền chưa kiểm đếm hoặc có dấu hiệu cần xác minh, không ghi Có khách như tiền đã nhận cuối cùng nếu quy trình chưa cho phép. Có thể dùng biên nhận/chờ kiểm đếm theo quy trình quầy.

### 12.2. Rút tiền mặt tại quầy

Khi giao tiền và ghi sổ:

~~~text
Nợ  Tiền gửi khách hàng
Có  Tiền mặt tại quỹ
~~~

Nếu tài khoản đã ghi Nợ nhưng tiền mặt chưa được giao, phải xác minh trạng thái quỹ và giao dịch. Không coi phiếu chi đã lập là bằng chứng khách đã nhận tiền.

### 12.3. Rút tiền ATM

Nếu ngân hàng phát hành thẻ đã ghi Nợ khách nhưng ATM chưa xác nhận nhả tiền, có thể phát sinh khoản phải thu từ đơn vị thanh toán/đơn vị vận hành ATM hoặc khoản chờ tra soát theo luồng. Khi xác minh ATM không nhả tiền, ngân hàng xử lý đảo/hoàn cho khách bằng bút toán có tham chiếu giao dịch gốc.

Nếu ATM nhả một phần, chỉ hoàn phần chênh lệch đã xác minh. Nhật ký switch, dispenser, cassette và bút toán phải khớp.

### 12.4. Giao dịch thẻ POS

Authorization có thể chỉ tạo hold; clearing/posting mới xác định số tiền ghi Nợ cuối cùng. Tài khoản phải trả đơn vị chấp nhận hoặc clearing thẻ được tất toán khi settlement. Không ghi Nợ khách hai lần khi chuyển từ hold sang posting.

### 12.5. Giải ngân khoản vay

Khi giải ngân vào tài khoản thanh toán của chính khách hàng:

~~~text
Nợ  Cho vay khách hàng
Có  Tiền gửi thanh toán khách hàng
~~~

Nếu giải ngân trực tiếp cho nhà cung cấp, có thể ghi Có tài khoản phải trả/đơn vị nhận thanh toán theo luồng thực tế. Nếu lệnh giải ngân đã được duyệt nhưng chưa thực hiện, dư nợ chưa tăng chỉ vì trạng thái phê duyệt đã hoàn tất.

### 12.6. Thu nợ khoản vay

Khi thu gốc:

~~~text
Nợ  Tiền gửi khách hàng/tiền nhận thanh toán
Có  Cho vay khách hàng - dư nợ gốc
~~~

Lãi và phí được ghi nhận vào tài khoản tương ứng theo phân bổ và sơ đồ kế toán. Nếu tiền thu về chưa xác định được khoản vay hoặc chưa đủ căn cứ phân bổ, có thể theo dõi ở tài khoản chờ phân bổ; không tự giảm gốc sai hợp đồng.

### 12.7. Chuyển tiền giữa chi nhánh

Nếu chi nhánh hạch toán theo đơn vị riêng, có thể sử dụng tài khoản phải thu/phải trả nội bộ giữa các đơn vị. Tổng hợp toàn ngân hàng phải loại trừ/đối chiếu các khoản nội bộ; không để khoản phải thu/phải trả nội bộ tồn tại không đối ứng.

## 13. Quy tắc ghi sổ và bất biến kế toán

### 13.1. Journal phải cân bằng

Với mỗi journal trong cùng đồng tiền và đơn vị hạch toán:

~~~text
Tổng phát sinh Nợ = Tổng phát sinh Có
~~~

Nếu giao dịch có nhiều đồng tiền, cần ghi nhận từng chân tiền tệ và tài khoản chênh lệch/tỷ giá theo chính sách. Không cộng số tiền VND và USD để kiểm tra cân bằng như cùng một đơn vị.

### 13.2. Không ghi sổ một phía

Một giao dịch không được ghi Nợ khách hàng mà thiếu tài khoản đối ứng hợp lệ. Không ghi Có tài khoản khách hàng mà không có nguồn tiền, khoản phải thu hoặc căn cứ ghi nhận tương ứng.

Nếu một bước chưa hoàn tất, dùng tài khoản trung gian đúng bản chất và giữ tham chiếu giao dịch; không tạo bút toán thiếu đối ứng.

### 13.3. Không ghi đè lịch sử

Khi giao dịch sai:

- Giữ journal gốc.
- Tạo journal đảo/điều chỉnh có mã mới.
- Liên kết với journal gốc.
- Ghi lý do, người lập, người duyệt và thời điểm.
- Ghi journal đúng sau khi đủ căn cứ.

Không sửa trực tiếp số tiền hoặc tài khoản trên bút toán đã ghi sổ để làm mất dấu vết.

### 13.4. Một sự kiện tài chính, một hiệu ứng ghi sổ

Một chỉ thị bị gửi lại do timeout không được tạo thêm bút toán. Hai chỉ thị hợp lệ độc lập có thể tạo hai bút toán riêng, dù cùng số tiền và cùng tài khoản nguồn.

### 13.5. Tách phí và tiền gốc

Nếu khách chuyển 5.000.000 VND và chịu phí 5.500 VND:

~~~text
Nợ  Tiền gửi khách hàng nguồn       5.005.500
Có  Phải trả thanh toán              5.000.000
Có  Thu nhập phí dịch vụ                 5.500
~~~

Số tiền người nhận được hưởng là 5 triệu; tổng ghi Nợ khách là 5.005.500. Nếu phí được thu riêng hoặc do bên nhận chịu, bút toán và thông báo phải thể hiện đúng thỏa thuận.

### 13.6. Không dùng tài khoản trung gian để ghi nhận thu nhập

Khoản treo chưa rõ chủ sở hữu không phải thu nhập. Chỉ ghi nhận doanh thu/phí khi có căn cứ phát sinh và đủ điều kiện kế toán. Số dư treo phải được xác minh, hoàn trả hoặc xử lý theo quy định; không tự động chuyển thành thu nhập khi quá hạn.

## 14. Số dư sổ cái, số dư khả dụng và khoản đang chuyển

### 14.1. Số dư sổ cái

Phản ánh các bút toán đã ghi sổ vào tài khoản khách hàng. Một khoản phải trả clearing có thể đã phát sinh trong khi số dư tài khoản khách hàng đã giảm.

### 14.2. Số dư khả dụng

Số dư khả dụng là số tiền khách có thể sử dụng theo quy tắc sản phẩm, sau khi tính hold, phong tỏa, giao dịch chờ, hạn mức thấu chi và các điều kiện khác.

Biểu thức minh họa:

~~~text
Số dư khả dụng
= Số dư sổ cái
  - Hold/phong tỏa
  - Khoản chờ ghi Nợ được tính vào khả dụng
  + Khoản ghi Có chờ được phép sử dụng
  + Hạn mức thấu chi còn khả dụng (nếu có)
~~~

Không phải mọi ngân hàng/sản phẩm đều tính giống nhau. Tài khoản trung gian ở sổ cái không tự động làm giảm số dư khả dụng khách hàng; phải xem tài khoản khách đã bị ghi Nợ hoặc có hold chưa.

### 14.3. Khoản đang chuyển

Tiền đang chuyển là khoản đã rời một bước nhưng chưa hoàn tất bước tiếp theo. Ví dụ:

- Khách đã bị ghi Nợ nhưng clearing chưa settlement.
- Ngân hàng nhận đã nhận tiền nhưng chưa xác định người hưởng.
- Ngân hàng đã ghi Có sớm và đang chờ thu hồi khoản phải thu.
- Giao dịch đã được return nhưng chưa hoàn tiền về khách.

Khoản đang chuyển phải có mã tham chiếu và tuổi xử lý. Không xem khoản clearing chưa tất toán là tiền đã mất hoặc thu nhập.

## 15. Ngày hạch toán, ngày giá trị và cutoff

### 15.1. Ngày hạch toán

Ngày hạch toán xác định kỳ kế toán mà giao dịch được ghi nhận. Nếu giao dịch đến sau cutoff, ngân hàng có thể ghi vào ngày kế toán tiếp theo theo chính sách, dù thời điểm khách tạo lệnh là ngày trước đó.

### 15.2. Ngày giá trị

Ngày giá trị quyết định thời điểm tiền được tính lãi hoặc được coi là có hiệu lực thanh toán theo quy tắc sản phẩm. Ngày giá trị có thể khác ngày hạch toán, nhưng việc đặt ngày phải có căn cứ.

### 15.3. Cutoff thanh toán

Cutoff có thể khác theo:

- Hệ thống thanh toán.
- Đồng tiền.
- Loại giao dịch.
- Ngân hàng đại lý.
- Ngày làm việc/ngày nghỉ.
- Chi nhánh hoặc kênh.

Không áp dụng một cutoff chung cho mọi lệnh. Nếu lệnh sau cutoff được xử lý ngày kế tiếp, thông báo cần nêu trạng thái chờ và ngày giá trị dự kiến theo quy tắc.

### 15.4. Giao dịch qua ngày

Nếu khách bị ghi Nợ ngày T nhưng settlement ngày T+1:

- Ghi nhận ngày hạch toán và ngày giá trị theo chính sách.
- Giữ khoản phải trả clearing đến khi settlement.
- Không ghi giảm payable chỉ vì sang ngày mới.
- Đối chiếu sao kê và báo cáo clearing ở ngày settlement.
- Nếu có return, ghi nhận ở ngày có căn cứ và liên kết giao dịch gốc.

## 16. Quy trình xử lý giao dịch qua tài khoản trung gian

1. Nhận chỉ thị/thông điệp và tạo mã giao dịch.
2. Xác định loại luồng: nội bộ, liên ngân hàng, thẻ, tiền mặt, giải ngân hoặc thu nợ.
3. Xác thực khách hàng, tài khoản, người thụ hưởng và quyền giao dịch.
4. Kiểm tra số dư, hạn mức, hold, phong tỏa và điều kiện sản phẩm.
5. Xác định ghi sổ trực tiếp hay cần clearing/suspense/receivable/payable.
6. Ghi journal cân bằng và lưu mã tham chiếu.
7. Nếu dùng tài khoản trung gian, ghi rõ lý do, đối tác, điều kiện tất toán và thời hạn.
8. Gửi lệnh thanh toán/clearing nếu cần.
9. Nhận xác nhận settlement, return hoặc từ chối.
10. Tất toán tài khoản trung gian và ghi Có/Ghi Nợ tài khoản khách hàng khi đủ căn cứ.
11. Gửi thông báo theo đúng trạng thái tài chính.
12. Đối soát sổ phụ, sổ cái, tài khoản trung gian và sao kê đối tác.

Nếu giao dịch đã ghi sổ trực tiếp, không tạo thêm bút toán qua suspense chỉ để phản ánh cùng một khoản tiền lần nữa. Tài khoản trung gian phải đại diện cho một nghĩa vụ hoặc tài sản đang tồn tại, không phải một bản sao của giao dịch khách hàng.

## 17. Phân biệt retry với hai lệnh hợp lệ cùng trừ tiền

### 17.1. Retry cùng một chỉ thị

Khách A tạo lệnh chuyển 8.000.000 VND, mã yêu cầu TX-801. Ngân hàng đã ghi Nợ A và ghi Có phải trả clearing, nhưng phản hồi trên ứng dụng bị timeout. Ứng dụng gửi lại cùng mã TX-801.

Đây là retry:

- Tra cứu mã TX-801 và trả trạng thái gốc.
- Không ghi Nợ tài khoản A lần hai.
- Không tạo thêm khoản phải trả clearing.
- Không gửi thêm lệnh thanh toán ra mạng.
- Không tạo phí lần hai cho cùng sự kiện nếu biểu phí không quy định.
- Nếu settlement đã hoàn tất, trả trạng thái hoàn tất của giao dịch gốc.

### 17.2. Hai lệnh hợp lệ độc lập

Khách A tạo hai chỉ thị riêng:

- TX-802: chuyển 8.000.000 VND cho nhà cung cấp X.
- TX-803: chuyển 8.000.000 VND cho nhà cung cấp Y.

Hai lệnh có xác nhận riêng, người hưởng riêng và mã riêng. Nếu cả hai đủ số dư/hạn mức và được chấp nhận, ngân hàng ghi Nợ tổng cộng 16 triệu và theo dõi hai nghĩa vụ thanh toán riêng.

### 17.3. Hai mã khác nhau nhưng cùng một ý định

Nếu kênh tạo mã mới sau timeout, hai mã không tự chứng minh có hai chỉ thị độc lập. Cần kiểm tra:

- Mã yêu cầu gốc từ kênh.
- Bằng chứng khách xác nhận.
- Kết quả OTP/sinh trắc học/chữ ký.
- Tài khoản nguồn và người hưởng.
- Số tiền, đồng tiền và nội dung.
- Mã clearing/đối tác.
- Bút toán Nợ và số dư khả dụng.

Không dùng riêng số tiền và thời điểm để kết luận trùng. Cũng không dùng riêng mã khác nhau để kết luận hai lệnh độc lập.

### 17.4. Bảng phân biệt

| Tiêu chí | Retry cùng chỉ thị | Hai lệnh độc lập |
|---|---|---|
| Ý định khách hàng | Một chỉ thị | Hai chỉ thị |
| Mã gốc | Cùng mã hoặc liên kết cùng yêu cầu | Mỗi chỉ thị có mã riêng |
| Xác thực | Một lần xác nhận gốc | Xác thực riêng |
| Tài khoản trung gian | Một khoản payable/receivable | Mỗi lệnh có tham chiếu riêng |
| Bút toán khách hàng | Một hiệu ứng tài chính | Hai hiệu ứng nếu cả hai hợp lệ |
| Clearing | Một lệnh thanh toán | Hai lệnh thanh toán |
| Xử lý retry | Trả trạng thái gốc | Không gộp hai lệnh |

## 18. Từ chối, return, reversal và điều chỉnh

### 18.1. Từ chối trước khi ghi Nợ

Nếu lệnh bị từ chối trước khi ghi Nợ:

- Không tạo bút toán Nợ giao dịch chính.
- Nếu có hold, giải phóng hold theo quy tắc.
- Không tạo bút toán hoàn tiền vì chưa có khoản tiền bị trừ.
- Lưu lý do từ chối và mã tham chiếu.

### 18.2. Từ chối sau khi ghi Nợ nhưng trước settlement

Nếu đã ghi Nợ khách và ghi Có payable nhưng lệnh bị từ chối trước settlement:

~~~text
Nợ  Phải trả thanh toán liên ngân hàng
Có  Tiền gửi khách hàng nguồn
~~~

Bút toán đối ứng hoàn lại số tiền gốc, có tham chiếu journal gốc. Nếu phí không được hoàn theo điều khoản, phí được xử lý riêng; nếu lỗi ngân hàng thì áp dụng chính sách hoàn phí.

### 18.3. Return sau settlement

Nếu tiền đã settlement ra khỏi ngân hàng nhưng ngân hàng nhận trả lại:

Khi nhận tiền return:

~~~text
Nợ  Tài khoản thanh toán/nostro
Có  Phải trả khoản return
~~~

Khi xác định đúng khách nguồn:

~~~text
Nợ  Phải trả khoản return
Có  Tiền gửi khách hàng nguồn
~~~

Nếu có thể ghép trực tiếp và đủ điều kiện, ngân hàng có thể ghi Có khách trong cùng journal với tài khoản đối ứng phù hợp. Không ghi Có khách hai lần khi xử lý thông điệp return và sao kê tiền về.

### 18.4. Reversal

Reversal đảo tác động của giao dịch gốc bằng bút toán đối ứng, có thể toàn bộ hoặc một phần. Reversal không phải xóa journal gốc. Cần lưu mã gốc, mã reversal, số tiền, lý do và ngày giá trị.

### 18.5. Điều chỉnh sai tài khoản trung gian

Nếu khoản tiền bị ghi nhầm suspense thay vì payable hoặc ngược lại:

- Xác minh bản chất nghĩa vụ/tài sản.
- Tạo bút toán chuyển loại có phê duyệt.
- Liên kết bút toán điều chỉnh với giao dịch gốc.
- Cập nhật tuổi khoản treo và người xử lý.
- Không sửa trực tiếp số dư tài khoản tổng hợp.

## 19. Phí, ngoại tệ và khoản thanh toán một phần

### 19.1. Phí chuyển tiền

Phí có thể do người gửi, người nhận hoặc chia sẻ theo thỏa thuận. Tài khoản clearing phải phản ánh số tiền thực tế được chuyển; thu nhập phí ghi nhận riêng. Không gộp phí vào khoản phải trả đối tác nếu đối tác chỉ nhận số tiền gốc.

### 19.2. Giao dịch ngoại tệ

Với chuyển tiền ngoại tệ, cần theo dõi riêng:

- Đồng tiền tài khoản nguồn.
- Đồng tiền lệnh thanh toán.
- Tỷ giá và thời điểm chốt.
- Số tiền quy đổi.
- Phí ngân hàng nguồn/trung gian/nhận.
- Tài khoản nostro theo đồng tiền.
- Chênh lệch tỷ giá theo chính sách kế toán.

Không cộng số dư tài khoản USD và VND như cùng một đồng tiền. Mỗi chân bút toán ngoại tệ phải cân bằng theo đơn vị tiền tệ và quy tắc quy đổi.

### 19.3. Thanh toán một phần

Nếu đối tác settlement một phần, tài khoản phải trả còn lại phải phản ánh đúng phần chưa thanh toán. Không tất toán toàn bộ payable khi chỉ một phần tiền đã đi.

Ví dụ payable 10 triệu, settlement 7 triệu:

~~~text
Nợ  Phải trả thanh toán liên ngân hàng     7.000.000
Có  Tài khoản thanh toán/nostro            7.000.000
~~~

Số dư payable còn 3 triệu, cần tiếp tục theo dõi hoặc xử lý theo kết quả return/điều chỉnh.

### 19.4. Khấu trừ phí trung gian

Nếu ngân hàng trung gian khấu trừ phí 5 USD từ khoản 1.000 USD:

- Xác định người chịu phí theo chỉ thị.
- Ghi nhận tiền gửi đi, tiền đối tác nhận và phí theo đúng thông điệp/sao kê.
- Không ghi Có người thụ hưởng đủ 1.000 USD nếu thực tế chỉ nhận 995 USD, trừ khi ngân hàng nguồn chịu phần phí và bù đủ.
- Đối chiếu khoản phí với biểu phí và thỏa thuận.

## 20. Tài khoản trung gian và kiểm soát số dư

### 20.1. Số dư phải có giải trình

Mỗi số dư clearing/suspense phải phân tích được thành các giao dịch chi tiết. Tổng chi tiết phải khớp số dư tài khoản GL theo đồng tiền, đơn vị và ngày hạch toán.

### 20.2. Tuổi khoản treo

Phân nhóm khoản chưa tất toán:

- Trong ngày.
- Qua cutoff nhưng còn trong thời hạn settlement.
- Quá thời hạn dự kiến.
- Đang tra soát đối tác.
- Chưa xác định người hưởng.
- Chờ chứng từ/điều chỉnh.
- Có tranh chấp hoặc yêu cầu pháp lý.

Ngưỡng tuổi và SLA xử lý phải do ngân hàng quy định theo từng loại tài khoản. Suspense không được để tồn đọng vô thời hạn mà không có người phụ trách.

### 20.3. Phân công xử lý

- Bộ phận thanh toán theo dõi clearing và settlement.
- Bộ phận tài khoản xử lý khoản chưa xác định người hưởng.
- Bộ phận kế toán đối chiếu sổ cái và tài khoản trung gian.
- Bộ phận tra soát làm việc với đối tác/ngân hàng liên quan.
- Người có thẩm quyền phê duyệt bút toán điều chỉnh/ghi giảm khoản treo.

Người lập điều chỉnh không tự phê duyệt nếu chính sách yêu cầu kiểm soát độc lập.

### 20.4. Không tất toán để làm sạch số dư

Không được:

- Ghi vào thu nhập khi chưa xác định quyền sở hữu.
- Ghi Nợ chi phí để xóa chênh lệch không có căn cứ.
- Chuyển suspense sang tài khoản khách hàng không có xác minh.
- Tất toán payable dù chưa có settlement.
- Tất toán receivable dù chưa thu được tiền hoặc chưa có căn cứ xóa.

Mọi điều chỉnh cần bằng chứng, lý do, người duyệt và tham chiếu.

## 21. Đối soát tài khoản trung gian

### 21.1. Đối soát clearing payable

Đối chiếu:

- Lệnh khách hàng đã ghi Nợ.
- Thông điệp thanh toán đã gửi.
- Báo cáo clearing.
- Kết quả settlement.
- Sao kê tài khoản nostro/settlement.
- Return/reject.
- Số dư payable còn lại.

Một khoản payable còn số dư có thể hợp lệ nếu settlement chưa đến hạn hoặc lệnh đang chờ. Nhưng phải có giao dịch chi tiết chứng minh.

### 21.2. Đối soát clearing receivable

Đối chiếu:

- Khoản đã ghi Có sớm cho khách.
- Thông điệp đối tác xác nhận nghĩa vụ.
- Tiền đã nhận qua settlement.
- Return/chargeback.
- Số dư receivable còn lại.

Nếu khoản phải thu quá hạn, đánh giá rủi ro và khả năng thu hồi; không tự xóa khoản phải thu để làm khớp.

### 21.3. Đối soát suspense

Đối chiếu:

- Tiền thực nhận/thực chi.
- Nội dung thanh toán.
- Mã giao dịch gốc và đối tác.
- Khách hàng/người hưởng được xác minh.
- Quyết định ghi Có, trả lại hoặc điều chỉnh.
- Tuổi khoản và người phụ trách.

### 21.4. Đối soát nostro/vostro

Đối chiếu sổ ngân hàng với sao kê ngân hàng đại lý/ngân hàng trung ương:

- Số dư đầu ngày.
- Tiền vào/ra.
- Phí và điều chỉnh.
- Giao dịch đang chuyển.
- Chênh lệch ngày giá trị.
- Số dư cuối ngày.

Các khoản chênh lệch do thời gian truyền/settlement phải có mã giao dịch và ngày dự kiến khớp. Không bù trừ tùy tiện các khoản khác đồng tiền hoặc khác đối tác.

### 21.5. Đối soát sổ phụ với sổ cái

Tổng số dư các tài khoản khách hàng trong sổ phụ phải khớp tài khoản tổng hợp tiền gửi tương ứng trên GL theo phạm vi, đồng tiền và thời điểm. Tương tự, chi tiết giao dịch clearing/suspense phải khớp tài khoản trung gian trên GL.

Nếu lệch:

- Xác định lệch do thiếu bút toán, trùng bút toán, sai ngày, sai đồng tiền hay mapping.
- Xác định giao dịch gốc và journal liên quan.
- Tạo bút toán điều chỉnh được duyệt.
- Chạy lại đối chiếu và lưu bằng chứng.

## 22. Tình huống tải cao và ghi sổ đồng thời

Cuối ngày, giờ trả lương hoặc thời điểm thanh toán lớn, nhiều giao dịch có thể cùng ghi Nợ một tài khoản hoặc cùng làm tăng/giảm một tài khoản clearing. Yêu cầu nghiệp vụ là giữ đúng số dư, không tạo journal trùng và không để tài khoản trung gian mất dấu vết.

### 22.1. Số dư phải được kiểm tra theo trạng thái mới nhất

Nếu tài khoản A có available balance 15 triệu và nhận hai lệnh độc lập, mỗi lệnh 10 triệu:

- Không được để hai lệnh cùng dùng số dư cũ 15 triệu rồi cùng ghi Nợ.
- Một lệnh có thể được chấp nhận, lệnh còn lại bị từ chối/giữ chờ nếu không có thấu chi.
- Nếu có hạn mức thấu chi, phần sử dụng phải được ghi nhận trong giới hạn.

### 22.2. Ghi sổ một giao dịch không được nhân đôi

Khi một chỉ thị bị gửi lại:

- Cùng mã yêu cầu phải tra cứu journal đã có.
- Nếu journal đã ghi sổ, trả trạng thái gốc.
- Nếu payable/receivable đã tạo, không tạo thêm dòng.
- Nếu chỉ có hold, không tạo thêm hold.
- Nếu đang clearing, không gửi thêm lệnh thanh toán.

### 22.3. Hai lệnh độc lập vẫn tạo hai bút toán

Hai chỉ thị có xác thực riêng, mã riêng và ý định riêng có thể cùng được ghi Nợ. Hệ thống phải kiểm tra số dư/hạn mức cho từng lệnh theo thứ tự có hiệu lực, không gộp chúng chỉ vì cùng số tiền hoặc người nhận.

### 22.4. Sự kiện đến không theo thứ tự

Ví dụ thông điệp settlement đến trước callback ghi Nợ, hoặc return đến sau khi tài khoản khách đã được ghi Có. Ngân hàng phải đối chiếu mã giao dịch, thời điểm nghiệp vụ, ngày giá trị và journal để:

- Không ghi Có khách hai lần.
- Không tất toán payable trước khi có bằng chứng settlement.
- Không giải phóng hold sau khi đã capture mà không tính phần chênh lệch.
- Không hoàn tiền hai lần do return message được gửi lại.
- Không ghi nhận return thành một khoản thu nhập.

### 22.5. Chỉ số độ trễ

Theo dõi:

- Thời gian từ chấp nhận lệnh đến ghi Nợ khách.
- Thời gian tạo journal và cập nhật số dư khả dụng.
- Thời gian tạo payable/receivable.
- Thời gian gửi lệnh clearing.
- Thời gian nhận settlement/return.
- Thời gian tất toán tài khoản trung gian.
- Thời gian đối soát và xử lý ngoại lệ.

Đo p50, p95, p99, tỷ lệ timeout, tỷ lệ posting trùng, tuổi clearing/suspense và tỷ lệ chênh lệch GL/sub-ledger. SLA do ngân hàng xác định theo kênh và hệ thống thanh toán. Ví dụ mục tiêu nội bộ minh họa: p95 ghi sổ chuyển khoản nội bộ dưới 2 giây; p95 cập nhật trạng thái giao dịch liên ngân hàng sau khi nhận settlement dưới 5 giây. Đây không phải chuẩn chung.

### 22.6. Tải cao không làm giảm yêu cầu đối soát

Nếu clearing backlog tăng:

- Phân loại theo đối tác, đồng tiền, ngày giá trị và tuổi.
- Ưu tiên giao dịch gần cutoff hoặc quá hạn.
- Giữ nguyên trạng thái unknown cho khoản chưa có kết quả.
- Không tất toán hàng loạt dựa trên tổng số tiền mà thiếu tham chiếu từng giao dịch.
- Theo dõi số dư tài khoản trung gian và báo cáo các khoản lệch.

## 23. Đối soát cuối ngày

### 23.1. Đối soát giao dịch khách hàng

- Mã yêu cầu và mã giao dịch.
- Số tiền/đồng tiền.
- Tài khoản nguồn/đích.
- Trạng thái tiếp nhận, phê duyệt, giữ tiền và ghi sổ.
- Journal Nợ/Có.
- Ngày hạch toán và ngày giá trị.
- Phí và tỷ giá.

### 23.2. Đối soát tài khoản trung gian

- Số dư đầu ngày và cuối ngày.
- Phát sinh Nợ/Có.
- Danh sách giao dịch chi tiết.
- Mã clearing/settlement/đối tác.
- Khoản còn chờ và tuổi.
- Khoản return/reversal/adjustment.
- Người phụ trách và thời hạn xử lý.

### 23.3. Đối soát thanh toán bên ngoài

- Thông điệp gửi/nhận.
- Báo cáo hệ thống thanh toán.
- Sao kê nostro/vostro/settlement.
- Ngày giá trị và phí.
- Giao dịch thiếu, trùng, sai số tiền hoặc sai đồng tiền.
- Giao dịch đã settlement nhưng chưa tất toán clearing.

### 23.4. Đối soát sổ phụ và GL

- Tổng số dư tiền gửi theo đồng tiền/sản phẩm.
- Số dư tài khoản khách hàng chi tiết.
- Tổng tài khoản phải trả/phải thu clearing.
- Tổng suspense và khoản chờ.
- Tài khoản tiền mặt/nostro/vostro.
- Bút toán điều chỉnh và reversal.
- Mapping tài khoản GL.

### 23.5. Ngoại lệ phải theo dõi

- Khách đã bị ghi Nợ nhưng không có payable/đối ứng.
- Có payable nhưng không có lệnh clearing.
- Clearing báo settlement nhưng nostro chưa phản ánh.
- Ngân hàng nhận đã nhận tiền nhưng chưa ghi Có khách.
- Suspense tồn đọng không có người phụ trách.
- Một mã yêu cầu tạo hai journal.
- Hai chỉ thị độc lập bị gộp thành một journal.
- Return đã nhận nhưng khách chưa được hoàn.
- Payable/receivable bị tất toán sai số tiền.
- Phí hoặc tỷ giá không khớp thỏa thuận.
- Ngày giá trị khác ngày hạch toán không có căn cứ.
- Số dư sổ phụ không khớp GL.

Mỗi ngoại lệ phải có mã giao dịch, tài khoản trung gian, đồng tiền, số tiền, thời điểm, nguyên nhân, người phụ trách và hạn xử lý. Không điều chỉnh trực tiếp số dư tổng hợp để làm báo cáo khớp.

## 24. Mẫu bảng theo dõi tài khoản trung gian

| Trường | Nội dung |
|---|---|
| Transaction ID | Mã giao dịch ngân hàng |
| Request ID | Mã chỉ thị từ kênh |
| Posting ID | Mã journal/bút toán |
| Posting Date | Ngày hạch toán |
| Value Date | Ngày giá trị |
| Currency | Đồng tiền |
| Amount | Số tiền |
| Customer Account | Tài khoản khách hàng liên quan |
| Intermediary Account | Tài khoản clearing/suspense/receivable/payable |
| Intermediary Type | Loại tài khoản và bản chất |
| Counterparty | Ngân hàng/đối tác/hệ thống |
| Clearing Reference | Mã tham chiếu clearing |
| Settlement Reference | Mã settlement/sao kê |
| Original Transaction | Mã giao dịch gốc |
| Debit/Credit | Chiều phát sinh |
| Outstanding Amount | Số tiền còn chờ |
| Aging | Tuổi khoản treo |
| Reason Pending | Lý do chưa tất toán |
| Owner | Đơn vị/người phụ trách |
| Approval | Người duyệt điều chỉnh nếu có |
| Reconciliation Status | Trạng thái đối soát |
| Closure Reference | Mã tất toán/điều chỉnh |

Một giao dịch có thể có nhiều journal ở các bước khác nhau. Bảng theo dõi phải giữ quan hệ giữa journal gốc, journal clearing, settlement và return; không chỉ giữ một trạng thái cuối.

## 25. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra ghi sổ trực tiếp và ghi nhận qua tài khoản trung gian. Tên tài khoản và thời điểm ghi nhận phải theo sơ đồ kế toán, hợp đồng và quy tắc thanh toán của ngân hàng.

### 25.1. Chọn đúng cách ghi nhận

1. **Ghi sổ trực tiếp:** Chỉ ghi Nợ/Có khách khi điều kiện ghi sổ đã đạt.
2. **Nội bộ:** Chuyển khoản cùng ngân hàng ghi Nợ/Có hai tài khoản khách trong journal cân bằng.
3. **Liên ngân hàng:** Theo dõi nghĩa vụ clearing khi ghi Nợ khách trước settlement.
4. **Ghi Có sớm:** Nếu cho phép ghi Có trước settlement, phải ghi nhận khoản phải thu và rủi ro.
5. **Người hưởng chưa rõ:** Không ghi Có nhầm tài khoản; dùng suspense phù hợp sau khi đã nhận tiền.
6. **Không có căn cứ:** Lệnh chưa đủ điều kiện không tạo bút toán giao dịch chính.
7. **Tách trạng thái:** Tiếp nhận/phê duyệt/ghi sổ/clearing/settlement được phân biệt.
8. **Ngày:** Ngày hạch toán và ngày giá trị được lưu riêng khi khác nhau.

### 25.2. Bút toán và số dư

9. **Cân bằng:** Tổng Nợ bằng tổng Có theo đồng tiền/đơn vị hạch toán.
10. **Tiền gửi:** Chiều Nợ/Có phản ánh đúng biến động nghĩa vụ tiền gửi.
11. **Tài sản thanh toán:** Nostro/settlement tăng giảm đúng chiều.
12. **Payable:** Tăng khi nghĩa vụ phải trả hình thành, giảm khi settlement/tất toán.
13. **Receivable:** Tăng khi có quyền nhận tiền, giảm khi thu hồi/điều chỉnh hợp lệ.
14. **Suspense:** Không bị coi là thu nhập hoặc tiền gửi khách hàng chưa xác minh.
15. **Hold:** Phân biệt khoản giữ với bút toán ghi Nợ sổ cái.
16. **Available balance:** Tính đúng hold, phong tỏa và giao dịch chờ theo sản phẩm.

### 25.3. Tất toán và ngoại lệ

17. **Settlement:** Chỉ tất toán payable khi có bằng chứng quyết toán.
18. **Ghi Có người hưởng:** Chỉ ghi khi xác định đúng tài khoản và điều kiện.
19. **Return:** Có mã gốc, số tiền, lý do và bút toán liên kết.
20. **Reversal:** Không xóa journal gốc; tạo bút toán đối ứng.
21. **Một phần:** Payable/receivable còn lại đúng số tiền chưa xử lý.
22. **Phí:** Tách phí khỏi tiền gốc và ghi đúng người chịu phí.
23. **Ngoại tệ:** Theo dõi từng đồng tiền, tỷ giá và tài khoản nostro tương ứng.
24. **Tuổi suspense:** Có phân nhóm, người phụ trách và thời hạn xử lý.

### 25.4. Retry, tải cao và đối soát

25. **Retry cùng mã:** Không tạo journal/payable/receivable thứ hai.
26. **Hai lệnh độc lập:** Hai chỉ thị hợp lệ tạo hai hiệu ứng tài chính riêng.
27. **Hai mã cùng ý định:** Tra cứu chỉ thị và bút toán gốc trước khi ghi sổ.
28. **Timeout:** Tra cứu journal và clearing trước khi retry.
29. **Đồng thời:** Không dùng số dư cũ để chấp nhận vượt khả dụng/hạn mức.
30. **Độ trễ:** Có p50, p95, p99 cho posting, clearing, settlement và tất toán.
31. **Sự kiện muộn:** Return/settlement đến muộn được ghép đúng giao dịch gốc.
32. **Không tất toán giả:** Không xóa số dư trung gian khi chưa có căn cứ.
33. **Sổ phụ/GL:** Tổng số dư khớp theo tài khoản, đồng tiền và thời điểm.
34. **Nostro/vostro:** Đối chiếu được với sao kê đối tác.
35. **Clearing:** Mỗi khoản còn số dư có danh sách giao dịch giải thích.
36. **Suspense:** Có tuổi khoản, lý do và người phụ trách.
37. **Bút toán sửa:** Có phê duyệt và tham chiếu journal gốc.
38. **Thông báo:** Nội dung phù hợp trạng thái ghi sổ/settlement.
39. **Đối soát cuối ngày:** Giao dịch, tài khoản trung gian, dòng tiền và sổ cái khớp.
40. **Dấu vết:** Lưu đầy đủ mã yêu cầu, journal, clearing, settlement, return và người xử lý.

## 26. Nguyên tắc vận hành xuyên suốt

Ghi sổ ngay là ghi nhận trực tiếp vào tài khoản khách hàng khi điều kiện ghi sổ đã đạt; không có nghĩa mọi bước clearing và settlement bên ngoài đã hoàn tất. Tài khoản trung gian phản ánh một tài sản, nghĩa vụ hoặc khoản tiền chưa xác định đang tồn tại giữa các bước. Clearing payable, clearing receivable, suspense, nostro và vostro có bản chất khác nhau, phải được phân loại và đối chiếu riêng.

Với chuyển khoản nội bộ, ngân hàng có thể ghi Nợ tài khoản nguồn và ghi Có tài khoản đích trong một journal cân bằng. Với chuyển khoản liên ngân hàng, ngân hàng có thể ghi Nợ khách và ghi Có payable trước settlement; khi quyết toán, giảm payable và giảm tài sản thanh toán. Ngân hàng nhận có thể ghi Có trực tiếp khi đủ điều kiện, ghi qua suspense nếu chưa xác định người hưởng, hoặc ghi Có sớm đối ứng khoản phải thu nếu chính sách cho phép.

Mọi journal phải cân bằng, có mã tham chiếu và không bị ghi trùng. Retry cùng một chỉ thị chỉ trả trạng thái/bút toán gốc; hai chỉ thị độc lập có xác thực riêng vẫn tạo hai hiệu ứng tài chính nếu đủ số dư và hạn mức. Khi từ chối, return hoặc reversal, tạo bút toán đối ứng liên kết giao dịch gốc; không xóa lịch sử. Trong tải cao, số dư phải được cập nhật theo trạng thái mới nhất, tài khoản trung gian phải có tuổi khoản và người xử lý, và đối soát cuối ngày phải nối được sổ phụ khách hàng, GL, clearing, nostro/vostro, thông điệp thanh toán và sao kê đối tác.
