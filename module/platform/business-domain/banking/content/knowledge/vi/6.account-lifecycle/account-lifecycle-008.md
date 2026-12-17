# Xử lý tiền chuyển đến sau khi tài khoản đã đóng

Khi ngân hàng nhận được tiền chuyển đến một tài khoản đã đóng, cần xác định tài khoản đã thực sự đóng tại thời điểm nào, khoản tiền đang ở trạng thái nào và ngân hàng đã nhận quyết toán hay chưa. Tài khoản đóng không còn là tài khoản thanh toán đang hoạt động để tiếp tục ghi có như bình thường. Tuy nhiên, tiền có thể vẫn được gửi đến do người chuyển dùng thông tin cũ, lệnh định kỳ chưa được cập nhật, khoản hoàn trả phát sinh muộn hoặc thông điệp thanh toán đến sau thời điểm đóng.

Ngân hàng phải xử lý khoản tiền theo đúng trạng thái tài khoản và quy tắc của kênh: từ chối trước khi quyết toán nếu có thể; trả lại qua tuyến thanh toán phù hợp khi tiền đã đến; hoặc theo dõi ở khoản phải trả chờ xử lý nếu đã nhận được giá trị nhưng chưa đủ căn cứ hoàn trả. Không tự động mở lại tài khoản, chuyển tiền sang tài khoản khác của cùng khách hàng hoặc ghi có vào một tài khoản đã đóng chỉ để giải quyết nhanh khoản tiền đến.

Bài này tập trung vào tài khoản thanh toán đã đóng và các khoản tiền đến sau thời điểm đóng có hiệu lực. Cần đối chiếu điều khoản tài khoản, quy định pháp luật, quy tắc hệ thống thanh toán và chính sách ngân hàng tại ngày phát sinh giao dịch. Các bút toán dưới đây là mô hình nghiệp vụ khái niệm; tên tài khoản kế toán và thời điểm ghi nhận thực tế phải theo hệ thống tài khoản và quy trình được ngân hàng phê duyệt.

## 1. Xác định đúng trạng thái tài khoản

Trong vận hành, các trạng thái “đóng”, “đang đóng”, “khóa”, “phong tỏa” và “ngủ đông” có thể cùng làm khách hàng không sử dụng được một số chức năng, nhưng chúng không có cùng ý nghĩa pháp lý và kế toán. Trước khi xử lý tiền đến, phải tra cứu trạng thái tài khoản có hiệu lực tại thời điểm giao dịch.

### 1.1. Đóng tài khoản đã có hiệu lực

Đây là trạng thái ngân hàng đã hoàn tất thủ tục đóng theo yêu cầu hợp lệ của khách hàng hoặc theo căn cứ được phép. Tài khoản không còn được dùng để thực hiện giao dịch ghi nợ/ghi có thông thường. Số dư cuối cùng thường đã được chi trả, chuyển theo chỉ thị hợp lệ hoặc xử lý theo cơ chế riêng.

Nếu khoản tiền đến sau thời điểm đóng có hiệu lực, ngân hàng không ghi có như một giao dịch bình thường. Phải kiểm tra khả năng từ chối/trả lại theo kênh. Nếu tiền đã được quyết toán vào ngân hàng, theo dõi khoản phải trả chờ xử lý và thực hiện hoàn trả hoặc hướng xử lý khác theo căn cứ.

### 1.2. Yêu cầu đóng đang chờ xử lý

Khách hàng đã gửi yêu cầu đóng nhưng ngân hàng chưa hoàn tất. Tài khoản có thể đang trong giai đoạn kiểm tra số dư, khoản giữ, lệnh định kỳ, thẻ, khoản vay, giao dịch chờ quyết toán hoặc nghĩa vụ khác. Trong thời gian này, tài khoản chưa nhất thiết đã ở trạng thái đóng.

Ngân hàng phải áp dụng quy tắc của trạng thái “đang đóng”: có thể tạm ngừng một số chức năng ghi nợ, chặn phát sinh lệnh mới hoặc vẫn cho phép nhận một số khoản theo hợp đồng. Mốc đóng có hiệu lực phải được xác định và thông báo rõ. Không lấy ngày khách hàng gửi yêu cầu làm ngày đóng nếu quy trình chưa hoàn tất.

### 1.3. Tài khoản bị khóa hoặc phong tỏa

Khóa tài khoản có thể là biện pháp bảo vệ khi nghi ngờ gian lận, mất quyền truy cập, giấy tờ hết hiệu lực hoặc yêu cầu kiểm soát. Phong tỏa có thể phát sinh theo căn cứ pháp luật hoặc chỉ thị có thẩm quyền. Tùy loại khóa/phong tỏa, tài khoản có thể bị chặn ghi nợ, ghi có hoặc cả hai.

Không xử lý khoản tiền đến như trường hợp tài khoản đóng nếu tài khoản chỉ đang bị khóa. Cần xác định phạm vi hạn chế và căn cứ. Một lệnh phong tỏa không mặc nhiên cho phép trả tiền về ngân hàng gửi; khoản tiền có thể phải được ghi nhận và xử lý theo đúng phạm vi lệnh.

### 1.4. Tài khoản không hoạt động hoặc ngủ đông

Tài khoản không phát sinh giao dịch trong một thời gian có thể bị chuyển sang trạng thái không hoạt động theo chính sách. Tài khoản vẫn có thể tồn tại và có số dư; quyền sử dụng có thể cần xác minh hoặc kích hoạt lại. Tiền đến tài khoản không hoạt động có thể được ghi có hoặc xử lý hạn chế theo quy định và sản phẩm.

Không đồng nhất tài khoản ngủ đông với tài khoản đã đóng. Trước khi từ chối tiền đến, phải kiểm tra tài khoản còn tồn tại và chính sách có cho phép nhận tiền hay không.

### 1.5. Bảng trạng thái và hướng xử lý

| Trạng thái | Tài khoản còn tồn tại/hiệu lực? | Hướng xử lý khoản tiền đến |
|---|---|---|
| Đóng đã có hiệu lực | Đã chấm dứt sử dụng theo quy trình | Từ chối hoặc trả lại theo kênh; nếu đã quyết toán thì theo dõi khoản phải trả chờ xử lý |
| Đang chờ đóng | Chưa hoàn tất đóng | Áp dụng quyền của trạng thái đang đóng; xác định mốc hiệu lực trước khi ghi có |
| Khóa ghi nợ | Tài khoản còn tồn tại, bị hạn chế ghi nợ | Kiểm tra có được ghi có không; không suy ra bị chặn nhận tiền |
| Khóa cả ghi nợ và ghi có | Tài khoản còn tồn tại nhưng mọi biến động bị chặn theo phạm vi khóa | Xử lý theo căn cứ khóa; không tự trả lại nếu không có căn cứ |
| Phong tỏa | Tài khoản còn tồn tại, bị hạn chế theo lệnh/căn cứ | Thực hiện đúng đối tượng, số tiền và phạm vi phong tỏa |
| Không hoạt động/ngủ đông | Tài khoản còn tồn tại | Áp dụng quy tắc nhận tiền của tài khoản không hoạt động; có thể cần xác minh trước khi sử dụng |
| Đã đóng nhưng còn khoản phải trả/chưa chi hết số dư | Tài khoản đóng, nghĩa vụ tiền gửi hoặc nghĩa vụ khác còn phải xử lý | Theo dõi nghĩa vụ còn lại theo hồ sơ đóng; không tự mở tài khoản trở lại |

## 2. Xác định mốc đóng có hiệu lực

### 2.1. Các mốc trong quy trình đóng tài khoản

Hồ sơ đóng tài khoản cần lưu tối thiểu ngày khách hàng yêu cầu, ngày ngân hàng tiếp nhận, ngày hoàn tất kiểm tra, ngày chấp thuận, ngày đóng có hiệu lực và thời điểm các kênh được cập nhật. Các mốc này có thể khác nhau.

Ví dụ, khách hàng gửi yêu cầu đóng vào ngày 10; ngân hàng cần chờ một giao dịch thẻ đang quyết toán và chỉ hoàn tất đóng vào ngày 12. Giao dịch tiền đến ngày 11 phải được xét theo trạng thái tài khoản tại ngày 11, không tự động coi tài khoản đã đóng từ ngày 10.

### 2.2. Giao dịch được khởi tạo trước nhưng đến sau khi đóng

Một khoản chuyển có thể được người gửi khởi tạo trước ngày đóng nhưng thông điệp chỉ đến ngân hàng thụ hưởng sau ngày đóng. Cần xác định thời điểm nào có ý nghĩa theo quy tắc kênh: thời điểm ngân hàng gửi chấp nhận lệnh, thời điểm hệ thống thanh toán quyết toán, thời điểm ngân hàng thụ hưởng nhận thông điệp hay thời điểm ghi có.

Không dùng riêng thời điểm người gửi bấm nút chuyển để kết luận tiền đã thuộc về tài khoản trước khi đóng. Cũng không chỉ dựa vào ngày thông điệp đến nếu quy tắc thanh toán xác định nghĩa vụ đã phát sinh ở một mốc khác. Hồ sơ cần lưu dấu thời gian của từng chặng và quy tắc được áp dụng.

### 2.3. Giao dịch đến sau khi đóng đã hoàn tất

Khi tài khoản đã đóng có hiệu lực trước khi ngân hàng nhận khoản tiền đến, mặc định nghiệp vụ là không ghi có vào tài khoản đóng. Ngân hàng kiểm tra khả năng từ chối trước khi nhận quyết toán; nếu đã nhận được tiền, phải xử lý khoản tiền theo cơ chế trả lại/chờ xử lý.

Trường hợp có căn cứ pháp lý, hợp đồng hoặc quy tắc kênh đặc thù cho phép xử lý khác, phải ghi rõ căn cứ và phê duyệt. Không tạo ngoại lệ chỉ vì khách hàng vẫn là chủ tài khoản cũ hoặc có một tài khoản khác tại cùng ngân hàng.

### 2.4. Mốc thời gian và dữ liệu cần lưu

| Dữ liệu thời gian | Mục đích |
|---|---|
| Thời điểm khách hàng gửi yêu cầu đóng | Chứng minh ý chí/yêu cầu của khách hàng |
| Thời điểm ngân hàng tiếp nhận và xác minh yêu cầu | Theo dõi quy trình đóng và thẩm quyền |
| Thời điểm đóng có hiệu lực | Xác định giao dịch nào được phép ghi vào tài khoản |
| Thời điểm kênh thanh toán nhận/gửi thông điệp | Truy vết luồng thanh toán |
| Thời điểm quyết toán/nhận giá trị | Xác định ngân hàng đã nhận tiền hay chưa |
| Thời điểm ghi sổ hoặc từ chối | Đối chiếu số dư và trạng thái kế toán |
| Thời điểm trả lại và nhận xác nhận | Chứng minh nghĩa vụ hoàn trả đã hoàn tất |

## 3. Vì sao tiền vẫn chuyển đến tài khoản đã đóng?

Các nguyên nhân thường gặp gồm:

- Người chuyển lưu thông tin tài khoản cũ trong danh sách người thụ hưởng và không biết tài khoản đã đóng.
- Doanh nghiệp trả lương, đối tác thanh toán hoặc cơ quan chi trả chưa cập nhật dữ liệu tài khoản.
- Lệnh chuyển định kỳ, lệnh thu/chi tự động hoặc lệnh đã lập trước ngày đóng vẫn được gửi đi.
- Ngân hàng gửi xử lý lệnh theo lịch, trong khi tài khoản nhận đã đóng trước ngày thanh toán.
- Hoàn tiền từ đơn vị bán hàng, hoàn trả giao dịch thẻ hoặc điều chỉnh thanh toán phát sinh muộn.
- Giao dịch chuyển tiền nội bộ hoặc liên ngân hàng được gửi lại sau khi phản hồi bị timeout.
- Ngân hàng gửi nhập sai số tài khoản hoặc định tuyến sai người thụ hưởng.
- Khoản thanh toán có nguồn từ lãi, cổ tức, hoàn phí, bảo hiểm hoặc khoản phải trả khác theo thỏa thuận trước đây.

Không phải mọi khoản tiền đến sau đóng đều là một lệnh chuyển tiền thông thường. Ví dụ, khoản hoàn trả giao dịch thẻ hoặc khoản điều chỉnh từ ngân hàng có thể phải xử lý theo quy tắc riêng của sản phẩm. Phải xác định bản chất và nguồn phát sinh trước khi quyết định trả lại.

## 4. Luồng xử lý tiền đến tài khoản đã đóng

### 4.1. Tiếp nhận thông điệp và tra cứu trạng thái

Khi nhận thông điệp, ngân hàng kiểm tra mã tham chiếu, tài khoản đích, người thụ hưởng, ngân hàng gửi, số tiền, loại tiền, nội dung và trạng thái thanh toán. Đồng thời tra cứu trạng thái tài khoản cùng mốc đóng có hiệu lực.

Nếu tài khoản đã đóng, giao dịch phải được đưa vào nhánh xử lý dành cho tài khoản đóng. Không tạo bút toán ghi có vào sổ khách hàng trước rồi mới tìm cách chuyển tiền ra, trừ khi một quy tắc đặc thù đã được phê duyệt và có căn cứ rõ ràng.

### 4.2. Nếu chưa quyết toán: từ chối theo kênh

Nếu thông điệp mới đến nhưng nghĩa vụ thanh toán chưa được quyết toán và kênh cho phép từ chối, ngân hàng trả mã từ chối phù hợp, nêu tài khoản đóng theo chuẩn thông điệp. Ngân hàng gửi xử lý hoàn trả tiền cho người chuyển theo quy trình của kênh.

Trong nhánh này, ngân hàng thụ hưởng chưa ghi nhận tài sản thanh toán và không ghi Có tài khoản khách hàng. Cần lưu thông điệp nhận, phản hồi từ chối, thời điểm và mã tham chiếu. Trạng thái “đã từ chối” chỉ được chốt khi phản hồi đã được gửi/ghi nhận theo quy tắc; nếu gửi phản hồi lỗi, giao dịch tiếp tục ở trạng thái chờ gửi lại.

### 4.3. Nếu đã quyết toán: theo dõi khoản phải trả chờ xử lý

Nếu ngân hàng đã nhận được giá trị thanh toán nhưng tài khoản đích đã đóng, ngân hàng vẫn phải theo dõi nghĩa vụ đối với khoản tiền đã nhận. Tùy chế độ kế toán, ghi nhận tài sản thanh toán và khoản phải trả chờ xác định/hoàn trả. Khoản này không làm tăng số dư tiền gửi của tài khoản đã đóng.

Hồ sơ cần có mã tham chiếu gốc, số tiền, loại tiền, ngân hàng gửi, lý do không ghi có, trạng thái hoàn trả và người chịu trách nhiệm. Nếu chưa đủ dữ liệu để trả lại đúng tuyến, yêu cầu ngân hàng gửi tra soát và tiếp tục theo dõi khoản phải trả.

### 4.4. Trả lại tiền qua tuyến phù hợp

Khi đã đủ căn cứ, ngân hàng tạo nghiệp vụ trả lại/hoàn trả theo quy tắc của kênh, gắn với giao dịch gốc. Phải xác định số tiền trả, loại tiền, phí được phép khấu trừ, tỷ giá nếu có, ngân hàng nhận trả và mã lý do.

Không trả tiền đến một tài khoản khác do người gửi cung cấp qua email hoặc cuộc gọi nếu chưa xác minh được yêu cầu và quyền chỉ thị. Thông thường, khoản tiền được trả về ngân hàng gửi qua tuyến và cơ chế hoàn trả của giao dịch gốc; nếu quy tắc cho phép phương thức khác, phải có căn cứ và phê duyệt.

### 4.5. Khi chưa thể trả ngay

Nếu thiếu mã tham chiếu, ngân hàng gửi chưa phản hồi, giao dịch đang tranh chấp hoặc có yêu cầu pháp lý, khoản tiền tiếp tục được quản lý trong tài khoản phải trả chờ xử lý theo quy trình. Mỗi khoản phải có tuổi khoản, lý do, đơn vị phụ trách, hạn xử lý và hành động kế tiếp. Không để khoản tiền nằm ở tài khoản treo mà không có chủ sở hữu xử lý.

## 5. Hạch toán và biến động số dư

### 5.1. Đóng tài khoản tự thân không phải là bút toán

Việc đổi trạng thái từ hoạt động sang đóng là một sự kiện quản lý tài khoản. Nó không tự làm tăng hoặc giảm tài sản, nợ phải trả hay số dư khách hàng. Bút toán chỉ phát sinh khi ngân hàng thanh toán số dư còn lại, thu phí hợp lệ, ghi nhận giao dịch cuối cùng hoặc xử lý khoản tiền đến sau đóng.

Khi đóng tài khoản có số dư 5.000.000 VND và khách hàng nhận tiền mặt, bút toán khái niệm là Nợ tiền gửi phải trả khách hàng 5.000.000 VND, Có tiền mặt 5.000.000 VND. Sau khi thanh toán và hoàn tất đối soát, số dư tài khoản bằng 0; việc đóng trạng thái được ghi nhận riêng.

### 5.2. Tiền đến đã quyết toán nhưng tài khoản đã đóng

Giả sử ngân hàng nhận được 20.000.000 VND từ ngân hàng khác. Tài khoản đích đã đóng có hiệu lực và không được ghi có. Bút toán khái niệm khi ngân hàng nhận giá trị:

| Bên ghi sổ | Nợ | Có |
|---|---|---|
| Khi nhận quyết toán | Tài sản tại tài khoản thanh toán/tiền nhận từ hệ thống: 20.000.000 VND | Khoản phải trả chờ hoàn trả do tài khoản nhận đã đóng: 20.000.000 VND |

Số dư tiền gửi của tài khoản đã đóng không thay đổi. Ngân hàng đã nhận giá trị nhưng có nghĩa vụ xử lý khoản phải trả. Không được ghi có tài khoản khách hàng rồi để khoản phải trả vẫn còn cho cùng số tiền, vì sẽ ghi nhận trùng nghĩa vụ.

### 5.3. Khi trả lại khoản tiền

Khi hoàn trả 20.000.000 VND qua tuyến thanh toán, bút toán khái niệm:

| Bên ghi sổ | Nợ | Có |
|---|---|---|
| Khi thực hiện trả lại | Khoản phải trả chờ hoàn trả: 20.000.000 VND | Tài sản tại tài khoản thanh toán: 20.000.000 VND |

Sau khi có xác nhận trả lại, khoản phải trả liên quan được tất toán. Nếu trả lại một phần do phí được phép hoặc điều chỉnh tỷ giá, phải ghi rõ số tiền gốc, số tiền thực trả, phí, chênh lệch và căn cứ. Không tự giảm tiền hoàn trả để bù phí nội bộ nếu chưa được phép.

### 5.4. Tiền đến chưa quyết toán

Nếu ngân hàng chỉ nhận thông điệp nhưng chưa nhận được giá trị thanh toán, chưa ghi nhận tài sản thanh toán và khoản phải trả như thể tiền đã đến. Theo dõi lệnh ở trạng thái chờ, từ chối theo kênh nếu đủ điều kiện và cập nhật khi có bằng chứng quyết toán hoặc hủy.

### 5.5. Bảng tác động số dư

| Tình huống | Số dư tài khoản đã đóng | Tài khoản phải trả chờ xử lý | Tác động tài sản thanh toán |
|---|---|---|---|
| Chỉ nhận thông điệp, chưa quyết toán | Không đổi | Chưa phát sinh nghĩa vụ tiền đã nhận | Chưa tăng do giao dịch này |
| Đã quyết toán, không ghi có tài khoản đóng | Không đổi | Tăng theo số tiền đã nhận | Tăng tương ứng |
| Trả lại đầy đủ | Không đổi | Giảm về 0 cho khoản đó | Giảm theo số tiền trả |
| Trả lại một phần có căn cứ | Không đổi | Còn số dư chờ xử lý phần chưa trả | Giảm theo số tiền thực trả |
| Ghi có nhầm vào tài khoản đóng do lỗi | Đang sai lệch, cần điều chỉnh | Phụ thuộc bút toán đã ghi | Phải điều chỉnh theo giao dịch gốc, không xóa dấu vết |

## 6. Các trường hợp đặc thù

### 6.1. Chuyển tiền nội bộ cùng ngân hàng

Nếu người chuyển và tài khoản đích cùng một ngân hàng, ngân hàng có thể kiểm tra trạng thái tài khoản đích trước khi ghi sổ. Nếu tài khoản đích đã đóng, từ chối lệnh và không ghi nợ tài khoản nguồn. Nếu quy trình đã ghi nợ nguồn trước rồi mới phát hiện không thể ghi có đích, phải thực hiện bút toán đảo/hoàn nguồn có liên kết với lệnh gốc; không để người chuyển mất tiền trong khi người nhận không được ghi có.

Ví dụ B chuyển 3.000.000 VND cho A nhưng tài khoản A đã đóng. Nếu phát hiện trước hạch toán, lệnh bị từ chối và số dư B không đổi. Nếu đã ghi nợ B do lỗi trình tự, ngân hàng ghi Có lại B theo bút toán điều chỉnh được phê duyệt và lưu lịch sử. Không ghi có vào một tài khoản khác của A khi chưa có chỉ thị phù hợp.

### 6.2. Chuyển tiền liên ngân hàng

Ngân hàng nhận cần trả mã từ chối nếu phát hiện tài khoản đóng trước khi quyết toán và quy tắc kênh cho phép. Nếu tiền đã được quyết toán, ngân hàng ghi nhận khoản phải trả chờ hoàn trả và thực hiện quy trình trả về ngân hàng gửi. Ngân hàng gửi chịu trách nhiệm thông báo cho người chuyển và ghi có lại theo quy trình của mình khi nhận được tiền trả.

Ngân hàng thụ hưởng không nên cam kết thời điểm tiền về tài khoản người chuyển nếu chưa có xác nhận của ngân hàng gửi. Trạng thái trả lại được chia thành đã lập yêu cầu, đã gửi, đã được chấp nhận và đã quyết toán trả; chỉ trạng thái cuối cùng mới chứng minh khoản hoàn trả đã hoàn tất.

### 6.3. Lệnh định kỳ, lương và thu/chi tự động

Khi đóng tài khoản, ngân hàng cần rà soát lệnh chuyển định kỳ, lệnh thu tự động, ủy nhiệm chi, ủy nhiệm thu, chỉ thị trả lương và các thỏa thuận nhận tiền thường xuyên có liên quan. Tùy vai trò của ngân hàng trong từng dịch vụ, phải hủy, ngừng, chuyển đổi hoặc thông báo cho bên khởi tạo theo quy trình.

Nếu bên trả lương hoặc đối tác vẫn gửi tiền sau khi tài khoản đóng, xử lý như khoản tiền đến tài khoản đóng. Không tự động chuyển lương sang tài khoản khác của khách hàng vì có thể sai chỉ thị hoặc vi phạm quyền riêng tư. Khách hàng cần cung cấp thông tin tài khoản mới cho bên trả tiền hoặc lập chỉ thị hợp lệ theo dịch vụ.

### 6.4. Hoàn tiền thẻ, hoàn phí và điều chỉnh

Khoản hoàn tiền thẻ hoặc điều chỉnh giao dịch có thể phát sinh sau khi tài khoản thanh toán liên kết đã đóng. Cần xác định nguồn hoàn, chủ thể có quyền nhận, sản phẩm gốc và quy tắc của tổ chức thẻ/đơn vị chấp nhận thanh toán. Không mặc định tất cả khoản hoàn phải trả về ngân hàng phát hành hoặc có thể ghi có vào tài khoản thanh toán đã đóng.

Nếu khoản hoàn thuộc nghĩa vụ phải trả cho khách hàng nhưng tài khoản nhận đã đóng, ngân hàng cần theo dõi khoản phải trả và liên hệ khách hàng qua kênh hợp lệ để xác định phương thức chi trả được phép. Việc chi trả bằng tiền mặt hoặc chuyển sang tài khoản khác cần có căn cứ, xác thực người nhận và phê duyệt phù hợp.

### 6.5. Lãi tiền gửi, khoản thu nhập và nghĩa vụ phát sinh muộn

Lãi tiền gửi đã được tính đến ngày đóng có thể được thanh toán trong quá trình tất toán. Nếu có khoản lãi điều chỉnh hoặc thu nhập phát sinh sau ngày đóng theo hợp đồng, ngân hàng phải xác định nghĩa vụ còn lại và phương thức chi trả hợp lệ. Không tự ghi có vào tài khoản đã đóng hoặc coi khoản tiền là không thuộc khách hàng chỉ vì tài khoản không còn hoạt động.

Tương tự, khoản hoàn phí, bồi hoàn hoặc khoản phải trả khác cần được xử lý theo hợp đồng và bản chất nghiệp vụ. Nếu không thể chi trả ngay, ghi nhận nghĩa vụ phải trả đúng tài khoản kế toán và theo dõi đến khi tất toán.

### 6.6. Tài khoản đóng có dư nợ hoặc nghĩa vụ chưa tất toán

Việc đóng tài khoản thanh toán không đồng nghĩa khoản vay, thẻ tín dụng, phí, lãi hoặc nghĩa vụ bảo đảm đã chấm dứt. Nếu có khoản tiền đến nhằm trả nợ, phải xác định đó có phải chỉ thị trả nợ hợp lệ, tài khoản thu nợ nào được phép nhận và hợp đồng tín dụng quy định ra sao. Không tự động dùng mọi khoản tiền đến tài khoản đã đóng để bù trừ nợ nếu chưa có căn cứ pháp lý/hợp đồng và quyền xử lý.

## 7. Xử lý yêu cầu khách hàng sau khi tài khoản đóng

### 7.1. Khách hàng yêu cầu chuyển tiền sang tài khoản mới

Nếu khách hàng liên hệ yêu cầu chuyển khoản tiền đến tài khoản đã đóng sang tài khoản mới, ngân hàng phải xác minh danh tính, quyền yêu cầu, chủ sở hữu tài khoản mới, nguồn tiền và trạng thái khoản tiền. Cần xác định tiền đang ở khoản phải trả chờ hoàn trả hay đã được ghi có nhầm vào tài khoản cũ.

Nếu khoản tiền đang ở tài khoản phải trả chờ xử lý và quy định cho phép chi trả cho khách hàng, có thể lập nghiệp vụ chi trả/chuyển tiền riêng theo chỉ thị hợp lệ. Nếu tiền đã thuộc tài khoản khác hoặc thuộc người thụ hưởng khác, không tự chuyển. Nếu khoản tiền phải trả lại ngân hàng gửi theo quy tắc kênh, không thay thế bằng lệnh chuyển tới tài khoản mới chỉ dựa trên yêu cầu của khách hàng.

### 7.2. Khách hàng yêu cầu mở lại tài khoản

Đóng tài khoản là kết thúc quan hệ hoặc sản phẩm theo quy trình. Việc mở lại phải theo chính sách và điều kiện pháp lý: có thể cần đăng ký mới, xác minh lại, chấp thuận thỏa thuận mới và cấp số tài khoản theo quy tắc. Không tự động khôi phục tài khoản đã đóng chỉ vì có tiền chuyển đến.

Nếu ngân hàng có quy trình tái kích hoạt tài khoản trong một số trường hợp, phải xác định tài khoản có thực sự thuộc diện được tái kích hoạt hay không, các kiểm soát đã hoàn tất chưa và quyền/hạn mức nào được cấp. Việc tái kích hoạt phải là quyết định riêng, có ngày hiệu lực và lịch sử; không hồi tố để hợp thức hóa khoản tiền đến trước đó.

### 7.3. Khách hàng không còn liên hệ được

Nếu không thể liên hệ chủ tài khoản cũ, khoản tiền phải được quản lý theo quy định về nghĩa vụ phải trả, thời hạn lưu giữ, tài sản không có người nhận và các yêu cầu báo cáo liên quan nếu có. Không tự ghi nhận thành thu nhập ngân hàng hoặc xóa số dư tài khoản phải trả chỉ vì khách hàng không phản hồi.

## 8. Gửi lại giao dịch và phân biệt khoản tiền độc lập

Khi ngân hàng gửi không nhận được phản hồi từ ngân hàng nhận, thông điệp chuyển tiền có thể được gửi lại. Ngân hàng thụ hưởng phải phân biệt bản gửi lại của cùng một giao dịch với hai khoản tiền độc lập cùng gửi vào tài khoản cũ.

### 8.1. Cùng một giao dịch được gửi lại

Nếu thông điệp có cùng mã tham chiếu, cùng định danh thanh toán và cùng nội dung, đây là một giao dịch. Ngân hàng tra cứu hồ sơ đã tồn tại và trả lại trạng thái hiện tại. Nếu khoản tiền đã được ghi nhận ở tài khoản phải trả chờ hoàn trả, lần gửi lại không được tạo thêm khoản phải trả hoặc tăng số tiền chờ lần thứ hai.

Nếu lần gửi lại có cùng mã tham chiếu nhưng số tiền, loại tiền hoặc ngân hàng gửi khác, đưa vào lỗi xung đột và tra soát. Không tự chọn bản tin đến sau để thay thế dữ liệu gốc.

### 8.2. Hai khoản tiền độc lập cùng đến tài khoản đã đóng

Hai khoản tiền có mã tham chiếu riêng và được ngân hàng gửi xác nhận là hai chỉ thị độc lập phải được quản lý riêng, dù cùng người gửi, người nhận cũ và số tiền. Nếu cả hai đã quyết toán, mỗi khoản tạo một nghĩa vụ phải trả/hoàn trả riêng. Không gộp thành một khoản duy nhất làm mất khả năng truy vết hoặc trả sai một giao dịch.

Ví dụ, tài khoản A đã đóng nhận hai khoản chuyển độc lập, mỗi khoản 8.000.000 VND, với hai mã tham chiếu khác nhau. Nếu cả hai khoản đã quyết toán nhưng không thể ghi có, ngân hàng ghi nhận tổng khoản phải trả chờ hoàn trả 16.000.000 VND, có hai chi tiết giao dịch. Khi trả lại, đối soát từng mã tham chiếu và xác nhận từng khoản.

### 8.3. Bảng phân biệt

| Trường hợp | Cách nhận diện | Tác động số dư và khoản phải trả |
|---|---|---|
| Cùng mã tham chiếu, cùng dữ liệu, gửi lại | Một giao dịch đã có hồ sơ | Chỉ một khoản phải trả và một lần trả lại |
| Cùng mã tham chiếu nhưng số tiền/loại tiền khác | Xung đột thông điệp | Không tạo khoản phải trả mới theo bản tin xung đột; tra soát |
| Hai mã tham chiếu khác nhau, hai lệnh độc lập | Hai giao dịch riêng | Ghi nhận và hoàn trả riêng từng khoản nếu đã quyết toán |
| Không rõ đã ghi nhận khoản tiền trước đó chưa | Trạng thái chưa rõ | Tra cứu sổ kế toán và kênh thanh toán trước khi hạch toán lại |
| Một khoản đã trả, khoản kia còn chờ | Hai trạng thái riêng | Tất toán khoản đã trả; giữ khoản còn lại với tuổi khoản và người phụ trách |

## 9. Đối soát cuối ngày và khoản tiền chưa rõ kết quả

Đối soát cần liên kết trạng thái tài khoản, thông điệp thanh toán, tài sản thanh toán, khoản phải trả chờ hoàn trả, bút toán trả lại và xác nhận từ ngân hàng gửi. Các trường hợp cần phát hiện:

| Tình huống | Dấu hiệu | Cách xử lý |
|---|---|---|
| Tài khoản đã đóng, thông điệp bị từ chối trước quyết toán | Có bản ghi nhận và phản hồi từ chối; chưa có tài sản thanh toán | Đóng theo dõi khi phản hồi được xác nhận theo kênh |
| Tiền đã quyết toán, chưa trả lại | Tài sản thanh toán và khoản phải trả chờ hoàn trả tăng | Theo dõi tuổi khoản, yêu cầu tra soát và lập trả lại |
| Đã gửi trả lại, chưa có xác nhận quyết toán ngược | Có lệnh trả nhưng chưa có bằng chứng hoàn tất | Giữ trạng thái đang trả; không tất toán khoản phải trả quá sớm |
| Đã trả lại nhưng phản hồi bị timeout | Bút toán trả đã hạch toán, bên gửi chưa nhận xác nhận | Gửi lại phản hồi theo cùng mã; không trả tiền lần hai |
| Cùng mã tham chiếu xuất hiện nhiều lần | Thông điệp retry hoặc bản sao | Đối chiếu bản ghi gốc; không nhân đôi nghĩa vụ phải trả |
| Hai mã khác nhau cùng số tiền | Có thể là hai giao dịch độc lập | Đối chiếu từng giao dịch; không tự động gộp |
| Tiền được ghi có nhầm vào tài khoản đã đóng | Sổ khách hàng có bút toán không phù hợp trạng thái | Điều tra, lập bút toán điều chỉnh có phê duyệt và lưu dấu vết |
| Không tìm được ngân hàng gửi/người chuyển | Dữ liệu thanh toán thiếu | Đưa vào danh sách tra soát; không tự ghi nhận thu nhập |

Báo cáo cuối ngày cần có số dư đầu ngày khoản phải trả chờ hoàn trả, tiền đến trong ngày, số tiền đã trả, số tiền điều chỉnh và số dư cuối ngày. Mỗi khoản phải có mã tham chiếu, tài khoản đích đã đóng, ngày đóng có hiệu lực, loại tiền, số tiền, ngân hàng gửi, lý do chờ, tuổi khoản và người chịu trách nhiệm. Tổng số dư khoản phải trả phải khớp sổ cái; chênh lệch phải có hồ sơ điều tra.

Nếu kết quả giao dịch chưa rõ do timeout, ngân hàng phải tra cứu trạng thái thanh toán và sổ kế toán trước khi gửi lại, ghi nhận khoản phải trả hoặc thực hiện trả tiền. Không lấy việc hết ngày làm căn cứ tự động kết luận giao dịch thất bại.

## 10. Yêu cầu khi tải giao dịch cao

### 10.1. Độ trễ theo từng mốc

Chỉ tiêu thời gian cần tách riêng:

- Thời gian tra cứu trạng thái tài khoản và mốc đóng có hiệu lực.
- Thời gian xác thực thông điệp và xác định trạng thái quyết toán.
- Thời gian từ khi nhận giá trị đến khi ghi nhận khoản phải trả chờ xử lý.
- Thời gian từ khi phát hiện tài khoản đóng đến khi gửi phản hồi từ chối/trả lại.
- Thời gian nhận xác nhận hoàn trả và tất toán khoản phải trả.
- Thời gian xử lý tra soát và đóng ngoại lệ.

Thông lượng đỉnh, p95/p99, tỷ lệ timeout và tuổi khoản phải được đo theo từng kênh nội địa/quốc tế, loại tiền và loại giao dịch. Ngưỡng cam kết cần được phê duyệt theo sản phẩm và năng lực kênh; không đặt một con số chung cho mọi luồng.

### 10.2. Nhất quán trạng thái đóng

Khi nhiều kênh cùng gửi tiền đến một tài khoản, tất cả phải tra cứu cùng trạng thái đóng có hiệu lực và cùng quy tắc thời điểm. Không để kênh này từ chối trong khi kênh khác ghi có vào tài khoản đã đóng do dữ liệu trạng thái cập nhật chậm.

Nếu giao dịch đã được chấp nhận trước mốc đóng và đang chờ quyết toán, quy tắc phải xác định rõ giao dịch được hoàn tất hay bị hủy/trả lại. Không để việc đồng bộ trạng thái chậm làm phát sinh hai kết quả khác nhau cho cùng mã tham chiếu.

### 10.3. Chống xử lý lặp và bảo đảm số dư

Một mã tham chiếu thanh toán chỉ được tạo một hồ sơ tiền đến, một khoản phải trả chờ xử lý và tối đa một nghiệp vụ trả lại thành công. Khi nhận lại cùng mã, hệ thống trả trạng thái đã có. Hai mã tham chiếu độc lập phải được ghi nhận riêng, kể cả khi cùng số tiền.

Tổng số tiền đã nhận nhưng chưa phân bổ/trả phải khớp với khoản phải trả chờ xử lý. Tổng số tiền đã trả phải khớp với bút toán giảm tài sản thanh toán và giảm nghĩa vụ phải trả. Không để một giao dịch vừa được ghi có tài khoản khách hàng vừa còn ở khoản phải trả chờ hoàn trả.

### 10.4. Theo dõi hàng đợi và trách nhiệm xử lý

Hàng đợi khoản tiền đến tài khoản đóng phải theo dõi số lượng, tổng giá trị, tuổi khoản, lý do chưa trả, kênh, ngân hàng gửi và đơn vị phụ trách. Cảnh báo khi quá hạn hoặc vượt ngưỡng phải dẫn tới hành động cụ thể như yêu cầu tra soát, xác minh dữ liệu, trình phê duyệt hoặc xử lý theo quy định về khoản phải trả không có người nhận.

## 11. Hồ sơ và dấu vết kiểm toán

Mỗi khoản tiền đến sau khi tài khoản đóng cần lưu:

| Nhóm dữ liệu | Nội dung cần lưu |
|---|---|
| Tài khoản | Mã khách hàng, số tài khoản cũ, loại tài khoản, trạng thái và ngày đóng có hiệu lực |
| Hồ sơ đóng | Yêu cầu đóng, căn cứ, ngày tiếp nhận, ngày chấp thuận, ngày hoàn tất, số dư đã chi trả và dịch vụ đã hủy |
| Thanh toán | Mã tham chiếu, ngân hàng gửi, người chuyển, người thụ hưởng, số tiền, loại tiền, ngày giá trị và nội dung |
| Trạng thái tiền | Chưa quyết toán, đã nhận, chờ hoàn trả, đã gửi trả, đã quyết toán trả hoặc đang tra soát |
| Kế toán | Tài khoản Nợ/Có, số bút toán, tài khoản phải trả chờ xử lý, tài sản thanh toán và mã lô |
| Quyết định | Lý do từ chối/trả lại, căn cứ, người phê duyệt, thời điểm và phí/tỷ giá nếu có |
| Phản hồi | Mã phản hồi, yêu cầu tra soát, xác nhận của ngân hàng gửi và kết quả cuối cùng |
| Lịch sử | Các lần nhận lại cùng mã, thay đổi trạng thái, người xử lý và liên kết giao dịch gốc |

Không xóa giao dịch gốc khi trả lại hoặc điều chỉnh. Giữ lịch sử trạng thái và bút toán để chứng minh tiền đã đi qua đâu, ngân hàng đã nhận nghĩa vụ khi nào và hoàn trả vào thời điểm nào.

## 12. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận ngân hàng xử lý đúng tiền đến sau khi tài khoản đóng, không ghi có nhầm, không làm mất khoản phải trả và không hoàn trả trùng. Mốc thời gian, thời hạn xử lý và ngưỡng cảnh báo phải được cấu hình theo cam kết của kênh và chính sách được phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-CLOSE-IN-01 | Khách hàng mới gửi yêu cầu đóng nhưng ngân hàng chưa hoàn tất | Tài khoản vẫn áp dụng trạng thái đang đóng; không coi ngày yêu cầu là ngày đóng có hiệu lực |
| BANK-CLOSE-IN-02 | Tài khoản đã đóng có hiệu lực trước khi thông điệp đến | Không ghi có vào tài khoản đã đóng; chuyển nhánh từ chối/trả lại/chờ xử lý phù hợp |
| BANK-CLOSE-IN-03 | Tài khoản chỉ bị khóa ghi nợ | Kiểm tra riêng quyền nhận tiền; không xử lý mặc định như tài khoản đã đóng |
| BANK-CLOSE-IN-04 | Tài khoản bị phong tỏa theo lệnh hợp lệ | Áp dụng đúng phạm vi, đối tượng, số tiền và thời điểm; không tự trả lại trái căn cứ |
| BANK-CLOSE-IN-05 | Tài khoản ngủ đông nhưng còn tồn tại | Áp dụng quy tắc tài khoản không hoạt động; không nhầm với trạng thái đóng |
| BANK-CLOSE-IN-06 | Thông điệp đến nhưng chưa quyết toán | Không ghi nhận tài sản thanh toán hoặc số dư khách hàng; từ chối/chờ theo quy tắc kênh |
| BANK-CLOSE-IN-07 | Tiền đã quyết toán vào ngân hàng, tài khoản đích đã đóng | Ghi nhận tài sản thanh toán và khoản phải trả chờ hoàn trả; số dư tài khoản cũ không đổi |
| BANK-CLOSE-IN-08 | Ngân hàng trả lại tiền đã nhận | Ghi giảm khoản phải trả và tài sản thanh toán đúng số tiền thực trả; liên kết giao dịch gốc |
| BANK-CLOSE-IN-09 | Giao dịch nội bộ tới tài khoản đã đóng | Từ chối và không ghi nợ nguồn; nếu đã ghi nợ thì đảo/hoàn nguồn đúng một lần |
| BANK-CLOSE-IN-10 | Người gửi yêu cầu chuyển khoản tiền đến tài khoản mới của khách hàng cũ | Xác minh quyền và căn cứ; không tự chuyển nếu kênh yêu cầu trả về nguồn hoặc chưa có chỉ thị hợp lệ |
| BANK-CLOSE-IN-11 | Khách hàng yêu cầu mở lại tài khoản | Thực hiện quy trình tái kích hoạt/mở mới riêng; không tự khôi phục vì có tiền đến |
| BANK-CLOSE-IN-12 | Lệnh chuyển được khởi tạo trước ngày đóng nhưng đến sau | Áp dụng mốc thời gian theo quy tắc kênh; lưu dấu thời gian từng chặng và quyết định |
| BANK-CLOSE-IN-13 | Lệnh lương/chuyển định kỳ vẫn gửi vào tài khoản cũ | Từ chối/trả theo quy tắc; không tự chuyển sang tài khoản khác của khách hàng |
| BANK-CLOSE-IN-14 | Khoản hoàn tiền thẻ/hoàn phí đến sau khi đóng | Xác định bản chất và quy tắc sản phẩm; theo dõi nghĩa vụ phải trả nếu không thể ghi có |
| BANK-CLOSE-IN-15 | Cùng mã tham chiếu được gửi lại nhiều lần | Chỉ tạo một khoản phải trả và một lần trả lại; phản hồi cùng trạng thái |
| BANK-CLOSE-IN-16 | Hai khoản tiền độc lập có hai mã tham chiếu khác nhau | Ghi nhận và trả lại riêng từng khoản; tổng nghĩa vụ bằng tổng tiền đã nhận |
| BANK-CLOSE-IN-17 | Cùng mã tham chiếu nhưng số tiền/loại tiền khác | Đưa vào lỗi xung đột; không thay thế dữ liệu gốc hoặc tạo nghĩa vụ trùng |
| BANK-CLOSE-IN-18 | Đã gửi trả lại nhưng chưa nhận xác nhận quyết toán ngược | Giữ trạng thái đang trả và khoản phải trả; không tất toán sớm |
| BANK-CLOSE-IN-19 | Đã trả tiền nhưng phản hồi bị timeout | Gửi lại phản hồi cùng mã; không thực hiện trả tiền lần hai |
| BANK-CLOSE-IN-20 | Giao dịch bị ghi có nhầm vào tài khoản đã đóng | Lập hồ sơ điều tra và bút toán điều chỉnh có phê duyệt; giữ dấu vết gốc |
| BANK-CLOSE-IN-21 | Khoản tiền chờ chưa xác định được ngân hàng gửi | Theo dõi tuổi khoản, số tiền, mã tham chiếu và người phụ trách; không ghi nhận thu nhập |
| BANK-CLOSE-IN-22 | Đối soát cuối ngày khoản phải trả chờ hoàn trả | Tổng số dư chi tiết khớp sổ cái; chênh lệch có hồ sơ và chủ sở hữu xử lý |
| BANK-CLOSE-IN-23 | Giao dịch đến ở tải đỉnh đã thống nhất | Đạt ngưỡng p95/p99 theo từng chặng; không mất khoản tiền hoặc ghi nhận trùng |
| BANK-CLOSE-IN-24 | Tra cứu một khoản đã từ chối, chờ trả hoặc trả hoàn tất | Hiển thị đúng lịch sử, mã tham chiếu, số tiền, bút toán, trạng thái và bằng chứng |

### Ví dụ kiểm tra tổng hợp

Tài khoản thanh toán A đã đóng có hiệu lực từ ngày 15. Khách hàng đã nhận số dư còn lại trước khi đóng. Ngày 16, ngân hàng nhận hai khoản chuyển độc lập, mỗi khoản 8.000.000 VND, với hai mã tham chiếu khác nhau. Thông điệp của khoản thứ nhất bị gửi lại do ngân hàng gửi chưa nhận phản hồi. Cả hai khoản đã được quyết toán vào ngân hàng thụ hưởng.

Kết quả cần quan sát:

1. Tài khoản A vẫn ở trạng thái đóng; không tự kích hoạt hoặc ghi có vào sổ tài khoản cũ.
2. Hai thông điệp của khoản thứ nhất được nhận diện là cùng một giao dịch; chỉ ghi nhận một khoản phải trả chờ hoàn trả 8.000.000 VND.
3. Khoản thứ hai có mã tham chiếu khác; ghi nhận một khoản phải trả riêng 8.000.000 VND.
4. Tổng khoản phải trả chờ hoàn trả là 16.000.000 VND; số dư tài khoản A không đổi.
5. Khi trả lại, ngân hàng thực hiện hai giao dịch hoàn trả theo từng mã tham chiếu. Mỗi khoản chỉ được trả một lần và chỉ tất toán khi có xác nhận theo quy tắc kênh.
6. Nếu một khoản đã trả nhưng phản hồi bị timeout, chỉ gửi lại phản hồi; không thực hiện thanh toán trả tiền lần hai.
7. Báo cáo cuối ngày thể hiện hai khoản độc lập, một lần retry của khoản thứ nhất, tổng tiền đã nhận, tổng tiền đã trả và số dư phải trả còn lại.

Khi nghiệm thu, phải đối chiếu ngày đóng có hiệu lực, trạng thái tài khoản, thông điệp thanh toán, tài sản thanh toán, khoản phải trả chờ hoàn trả, lệnh trả và xác nhận của ngân hàng gửi. Chỉ nhìn trạng thái “đã đóng” trên màn hình tài khoản hoặc trạng thái “đã gửi trả” trên màn hình thanh toán chưa đủ để kết luận nghĩa vụ đã được xử lý xong.
