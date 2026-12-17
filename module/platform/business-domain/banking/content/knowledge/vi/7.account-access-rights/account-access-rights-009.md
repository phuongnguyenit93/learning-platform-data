# Xử lý bất đồng giữa các bên có quyền trên tài khoản

## 1. Bản chất nghiệp vụ của bất đồng quyền trên tài khoản

Một tài khoản có thể liên quan đến nhiều chủ thể: chủ tài khoản, đồng chủ tài khoản, người đại diện, người được ủy quyền, người ký, người phê duyệt, người giám hộ hoặc người có quyền theo quyết định của cơ quan có thẩm quyền. Các bên có thể không thống nhất về việc rút tiền, chuyển tiền, thay đổi thông tin, chấm dứt ủy quyền, tất toán sản phẩm hoặc quyền định đoạt số dư.

Ngân hàng phải xác định đúng **ai có quyền gì, quyền áp dụng cho tài khoản và nghiệp vụ nào, căn cứ nào đang có hiệu lực, và giao dịch đã đi đến mốc xử lý nào**. Không thể giải quyết bất đồng chỉ bằng cách xem tên người yêu cầu trên hồ sơ hoặc dựa vào việc người đó đã từng giao dịch thành công.

Bất đồng quyền có thể ảnh hưởng trực tiếp đến tiền và nghĩa vụ:

- Một lệnh ghi nợ có thể phải dừng nếu người khởi tạo không có thẩm quyền hoặc điều kiện đồng ký chưa được đáp ứng.
- Một khoản ghi có vẫn có thể được phép nếu quyết định chỉ hạn chế ghi nợ.
- Một khoản giữ chỗ có thể cần duy trì trong khi xác minh lệnh đang xử lý.
- Số dư sổ cái không tự giảm chỉ vì các bên tranh chấp quyền sở hữu.
- Hạn mức và quyền phê duyệt phải được kiểm tra theo cấu hình có hiệu lực, không suy ra từ vai trò chung của người liên quan.

Mục tiêu nghiệp vụ là bảo vệ tài sản và quyền hợp lệ của các bên, tuân thủ hợp đồng và căn cứ pháp lý, đồng thời duy trì dấu vết để giải thích mọi quyết định ghi nhận, từ chối, giữ chờ hoặc giải tỏa giao dịch.

## 2. Phân biệt các vai trò có quyền trên tài khoản

Các vai trò có thể cùng xuất hiện trong một hồ sơ nhưng không có quyền giống nhau. Ngân hàng cần lưu từng quan hệ riêng, thay vì gộp thành một trường “người liên quan”.

| Vai trò | Bản chất | Ví dụ quyền có thể có |
|---|---|---|
| Chủ tài khoản | Chủ thể đứng tên quan hệ tài khoản theo hợp đồng | Yêu cầu giao dịch, nhận thông tin và thực hiện quyền theo điều khoản |
| Đồng chủ tài khoản | Một trong nhiều chủ thể cùng sở hữu hoặc cùng đứng tên theo thỏa thuận | Tự giao dịch hoặc phải đồng ý cùng người khác, tùy chế độ vận hành |
| Người đại diện hợp pháp | Người thực hiện quyền thay mặt chủ thể theo căn cứ pháp luật hoặc hồ sơ hợp lệ | Mở, quản lý hoặc thực hiện giao dịch trong phạm vi đại diện |
| Người được ủy quyền | Người được giao thực hiện một số hành vi cụ thể | Ký lệnh, rút tiền, nhận sao kê hoặc thực hiện giao dịch theo phạm vi và thời hạn |
| Người ký/người phê duyệt của tổ chức | Cá nhân được tổ chức đăng ký để tạo hoặc phê duyệt chỉ thị | Ký đơn, đồng ký, duyệt theo cấp và hạn mức của ma trận thẩm quyền |
| Người giám hộ | Người thực hiện quyền theo căn cứ giám hộ và phạm vi được pháp luật công nhận | Thực hiện giao dịch phục vụ người được giám hộ theo điều kiện áp dụng |
| Người thụ hưởng/chủ sở hữu hưởng lợi | Người có lợi ích kinh tế hoặc quyền hưởng tài sản theo quan hệ được xác định | Có thể là thông tin cần nhận biết; không mặc nhiên có quyền ra lệnh trên tài khoản |
| Người được chỉ định nhận thông tin | Người nhận sao kê hoặc thông báo theo đăng ký | Nhận thông tin trong phạm vi cho phép; không mặc nhiên được xem hoặc sử dụng tiền |

### 2.1. Quyền sở hữu khác quyền thực hiện giao dịch

Người có quyền sở hữu hoặc lợi ích kinh tế không nhất thiết là người có quyền trực tiếp ra lệnh. Ngược lại, người được ủy quyền có thể thực hiện giao dịch nhưng không sở hữu số tiền.

Ví dụ, chủ tài khoản A ủy quyền cho nhân viên B nộp hồ sơ và rút tiền tại quầy trong giới hạn nhất định. B có quyền thực hiện một số nghiệp vụ theo ủy quyền, nhưng không trở thành chủ sở hữu tài khoản. Nếu A thu hồi ủy quyền hợp lệ, B không được tiếp tục tạo lệnh mới sau thời điểm thu hồi có hiệu lực.

Chủ sở hữu hưởng lợi của một doanh nghiệp cũng không mặc nhiên có quyền ký lệnh trên tài khoản doanh nghiệp. Ngân hàng phải căn cứ vào hồ sơ pháp nhân, người đại diện và ma trận người ký đã đăng ký.

### 2.2. Quyền xem, khởi tạo, phê duyệt và thay đổi thông tin

Một bên có thể chỉ được xem thông tin mà không có quyền định đoạt tiền. Cần phân tách:

- Quyền xem số dư, lịch sử giao dịch và sao kê.
- Quyền yêu cầu cung cấp thông tin.
- Quyền khởi tạo giao dịch ghi nợ hoặc ghi có.
- Quyền phê duyệt giao dịch đã khởi tạo.
- Quyền thay đổi người thụ hưởng, hạn mức hoặc phương thức xác thực.
- Quyền thay đổi thông tin tài khoản hoặc người liên quan.
- Quyền đóng tài khoản, tất toán tiền gửi hoặc chấm dứt dịch vụ.

Không được suy ra quyền chuyển tiền từ quyền nhận sao kê; không suy ra quyền thay đổi số điện thoại từ quyền rút tiền; và không suy ra quyền đóng tài khoản từ quyền ký một lệnh thanh toán thông thường.

## 3. Các dạng bất đồng thường gặp

| Dạng bất đồng | Ví dụ | Điểm cần xác định |
|---|---|---|
| Đồng chủ không thống nhất | Một đồng chủ muốn rút tiền, người kia yêu cầu dừng | Điều khoản vận hành tài khoản quy định một người hay tất cả đồng chủ phải đồng ý? |
| Tranh chấp quyền sở hữu | Hai bên cùng yêu cầu số dư thuộc về mình | Ngân hàng có căn cứ xác định quyền định đoạt hay cần quyết định có thẩm quyền? |
| Tranh chấp người đại diện | Chủ thể phản đối việc người đại diện tiếp tục giao dịch | Căn cứ đại diện còn hiệu lực không, có thay đổi hoặc thu hồi hợp lệ không? |
| Thu hồi ủy quyền | Người ủy quyền thông báo chấm dứt, người được ủy quyền vẫn nộp lệnh | Thời điểm nhận, xác thực và hiệu lực thu hồi là khi nào? |
| Bất đồng người ký doanh nghiệp | Hai người ký đưa ra chỉ thị trái ngược hoặc một người phản đối lệnh đã được người khác ký | Ma trận thẩm quyền, quy tắc đồng ký và nghị quyết doanh nghiệp quy định gì? |
| Thay đổi người đại diện | Hồ sơ đăng ký người đại diện mới nhưng người cũ vẫn yêu cầu giao dịch | Tài liệu nào chứng minh thay đổi, ngày hiệu lực và quyền chuyển tiếp? |
| Người thừa kế hoặc người có quyền liên quan | Nhiều người cùng yêu cầu xử lý tiền sau khi chủ tài khoản qua đời | Cần xác minh căn cứ thừa kế, người đại diện và phạm vi được phép xử lý |
| Người giám hộ hoặc người được giám hộ bất đồng | Người giám hộ yêu cầu giao dịch mà người được giám hộ phản đối | Năng lực, phạm vi giám hộ, loại tài sản và điều kiện pháp lý áp dụng |
| Tranh chấp giữa đơn vị trong nhóm công ty | Công ty mẹ muốn dừng lệnh do công ty con khởi tạo | Chủ tài khoản là ai, công ty mẹ có quyền theo hợp đồng hoặc ủy quyền không? |
| Quyết định hạn chế từ cơ quan có thẩm quyền | Có yêu cầu phong tỏa hoặc ngăn giao dịch | Phạm vi, đối tượng, số tiền và thời điểm hiệu lực trong văn bản là gì? |

Không phải mọi bất đồng đều tạo quyền cho ngân hàng tự chọn một bên đúng. Ngân hàng thực hiện vai trò quản lý tài khoản theo hợp đồng, quy định và căn cứ có thẩm quyền; không tự phân xử tranh chấp sở hữu phức tạp nếu không có cơ sở.

## 4. Căn cứ xác định quyền và thứ tự kiểm tra

Quyết định xử lý phải dựa trên tài liệu và dữ liệu có hiệu lực tại thời điểm liên quan. Nguồn căn cứ có thể gồm:

- Hợp đồng mở và sử dụng tài khoản, điều khoản đồng sở hữu và các phụ lục.
- Chỉ dẫn chữ ký, ma trận thẩm quyền, nghị quyết hoặc quyết định của tổ chức.
- Hồ sơ người đại diện, giấy ủy quyền, phạm vi và thời hạn ủy quyền.
- Hồ sơ giám hộ, đại diện theo pháp luật hoặc tài liệu chứng minh tư cách.
- Yêu cầu thay đổi hoặc thu hồi quyền đã được xác thực và tiếp nhận hợp lệ.
- Quyết định, văn bản của cơ quan có thẩm quyền theo quy định áp dụng.
- Nhật ký giao dịch, chứng từ xác thực và lịch sử phê duyệt.

### 4.1. Kiểm tra tính đầy đủ của căn cứ

Với mỗi tài liệu hoặc chỉ thị, cần xác định:

1. Chủ thể ban hành hoặc ký có đúng tư cách không?
2. Người ký có quyền ký hoặc phê duyệt loại yêu cầu này không?
3. Tài liệu có xác định rõ tài khoản, sản phẩm hoặc phạm vi quyền không?
4. Nội dung có mâu thuẫn với hợp đồng hoặc tài liệu có hiệu lực khác không?
5. Ngày lập, ngày nhận và ngày có hiệu lực là khi nào?
6. Tài liệu còn hiệu lực, đã bị thay thế, sửa đổi hoặc thu hồi chưa?
7. Có điều kiện đồng ký, chứng thực, xác minh hoặc phê duyệt bổ sung không?

Không được mặc định tài liệu mới hơn luôn có hiệu lực cao hơn nếu tài liệu đó chưa được xác minh hoặc không có thẩm quyền. Cũng không được sử dụng một bản sao không đủ điều kiện thay cho chứng từ gốc hoặc hình thức xác minh được ngân hàng chấp nhận.

### 4.2. Thời điểm nhận và thời điểm có hiệu lực

Phải phân biệt:

- **Thời điểm lập:** lúc văn bản hoặc yêu cầu được tạo.
- **Thời điểm ngân hàng nhận:** lúc ngân hàng nhận được tài liệu qua kênh hợp lệ.
- **Thời điểm xác minh:** lúc ngân hàng hoàn tất kiểm tra tính xác thực và thẩm quyền.
- **Thời điểm có hiệu lực:** thời điểm quyền bắt đầu hoặc chấm dứt theo căn cứ.
- **Thời điểm cập nhật:** lúc hệ thống ghi nhận thay đổi.

Ví dụ, giấy ủy quyền chấm dứt hiệu lực từ ngày 15, ngân hàng nhận thông báo hợp lệ ngày 16 và xác minh xong ngày 17. Việc xử lý giao dịch ngày 15 phải dựa trên căn cứ và hiệu lực của văn bản, đồng thời đánh giá nghĩa vụ của ngân hàng khi chưa nhận được thông báo. Không thể chỉ nhìn trạng thái hiện tại trên màn hình để kết luận quyền tại thời điểm giao dịch cũ.

Nếu thời điểm hiệu lực không rõ hoặc tài liệu mâu thuẫn, phải chuyển kiểm tra có thẩm quyền. Không tự đặt ngày hiệu lực hoặc sửa hồi tố lịch sử giao dịch.

## 5. Nguyên tắc xử lý khi phát sinh bất đồng

### 5.1. Bảo vệ tài khoản theo đúng phạm vi

Khi nhận được thông báo tranh chấp, ngân hàng cần xác định nhanh phạm vi rủi ro:

- Bất đồng liên quan một lệnh cụ thể hay toàn bộ quyền trên tài khoản?
- Có nguy cơ tiền bị chuyển đi ngay trước khi xác minh không?
- Có yêu cầu hợp lệ phải tạm ngừng ghi nợ, ghi có hoặc một loại giao dịch không?
- Có cần giữ lại một khoản tiền xác định hay hạn chế toàn bộ tài khoản?
- Có nghĩa vụ thanh toán, khoản vay, lãi, phí hoặc tiền đến đang chờ không?

Biện pháp phải tương xứng với căn cứ và quyền được áp dụng. Nếu tranh chấp chỉ liên quan một lệnh chưa thực hiện, có thể cần giữ lệnh đó để xác minh theo quy trình. Nếu có quyết định hợp lệ áp dụng cho toàn tài khoản, ngân hàng phải thực hiện đúng phạm vi. Không tự động phong tỏa toàn bộ số dư chỉ vì một bên phản đối, nếu chưa có căn cứ hoặc quy tắc cho phép.

### 5.2. Phân biệt tạm dừng xử lý lệnh và phong tỏa tiền

Hai biện pháp này có tác động khác nhau:

- **Tạm dừng xử lý lệnh:** ngăn một yêu cầu cụ thể đi tiếp trong lúc xác minh. Có thể chưa tạo thay đổi số dư nếu chưa giữ chỗ hoặc ghi sổ.
- **Giữ chỗ:** dành một khoản tiền cho giao dịch đang xử lý; làm giảm số dư khả dụng nhưng thường chưa thay đổi số dư sổ cái.
- **Phong tỏa:** hạn chế sử dụng một phần hoặc toàn bộ tiền theo căn cứ riêng.
- **Tạm ngừng ghi nợ:** chặn các giao dịch làm giảm số dư trong phạm vi quyết định.
- **Tạm ngừng toàn bộ:** có thể chặn cả ghi nợ và ghi có nếu căn cứ quy định như vậy.

Không dùng từ “khóa tài khoản” nếu không thể chỉ rõ khóa loại giao dịch nào, số tiền nào và trong bao lâu. Việc tạm dừng một lệnh không đồng nghĩa với phong tỏa toàn bộ số dư.

### 5.3. Bảo toàn giao dịch đã hoàn tất và chứng từ

Giao dịch đã ghi sổ hợp lệ trước khi tranh chấp được xác định không tự động bị đảo. Nếu có căn cứ yêu cầu hoàn trả, thu hồi hoặc điều chỉnh, phải tạo quy trình và bút toán riêng, liên kết với giao dịch gốc.

Ngân hàng cần bảo toàn:

- Lệnh gốc và mã tham chiếu.
- Người khởi tạo, người phê duyệt và phương thức xác thực.
- Quyền và tài liệu được sử dụng tại thời điểm giao dịch.
- Thời điểm nhận, chấp nhận, giữ chỗ, ghi sổ và thanh toán.
- Bút toán nợ/có và các khoản phí liên quan.
- Quyết định hạn chế, gỡ hạn chế và lịch sử trao đổi với các bên.

Không sửa hoặc xóa lịch sử để thể hiện như một bên chưa từng có quyền hoặc giao dịch chưa từng xảy ra.

## 6. Xử lý theo từng loại quan hệ

### 6.1. Tài khoản đồng chủ sở hữu

Điều khoản vận hành tài khoản là căn cứ chính để xác định cách một hoặc nhiều đồng chủ có thể ra lệnh. Có thể gặp:

- **Một người được quyền giao dịch:** mỗi đồng chủ có thể tự thực hiện giao dịch theo thỏa thuận.
- **Đồng ký bắt buộc:** cần đủ chữ ký hoặc phê duyệt theo điều kiện.
- **Phân quyền theo loại giao dịch:** giao dịch thông thường cần một người; rút tiền lớn, đóng tài khoản hoặc thay đổi chỉ dẫn cần nhiều người.
- **Quyền riêng theo tài khoản:** một đồng chủ có quyền xem nhưng không có quyền ghi nợ, hoặc chỉ được thực hiện nghiệp vụ nhất định.

Nếu tài khoản cho phép từng đồng chủ giao dịch độc lập, việc một người phản đối một giao dịch không tự động hủy quyền của người kia. Ngân hàng cần xem điều khoản có cơ chế tranh chấp, tạm ngừng hoặc yêu cầu đồng ý lại hay không. Nếu không có căn cứ rõ ràng, chuyển cấp pháp chế/nghiệp vụ theo quy trình thay vì tự diễn giải hợp đồng.

Nếu hợp đồng yêu cầu cả hai đồng chủ cùng ký, lệnh chỉ hợp lệ khi đủ chữ ký. Một chữ ký đơn lẻ không được chấp nhận chỉ vì người đó đã từng giao dịch thành công ở một tài khoản khác.

### 6.2. Người đại diện và người được ủy quyền

Khi có bất đồng về đại diện hoặc ủy quyền, cần kiểm tra:

- Chủ thể ủy quyền có quyền định đoạt hoặc ủy quyền không?
- Văn bản ủy quyền có đúng tài khoản, sản phẩm và nghiệp vụ không?
- Có giới hạn giá trị, số lần, kênh hoặc người nhận không?
- Thời hạn còn hiệu lực không?
- Có thông báo thu hồi hoặc thay đổi quyền đã được xác thực không?
- Người đại diện mới đã hoàn tất hồ sơ và có ngày hiệu lực chưa?

Nếu người được ủy quyền yêu cầu chuyển tiền ngoài phạm vi, lệnh phải bị từ chối dù số dư đủ. Nếu chủ tài khoản gửi yêu cầu thu hồi ủy quyền, ngân hàng phải xác thực và ghi nhận thời điểm có hiệu lực; sau mốc đó, không chấp nhận lệnh mới của người được ủy quyền trong phạm vi bị thu hồi.

Nếu có hai chỉ thị mâu thuẫn về cùng một quyền và chưa xác định được chỉ thị nào hợp lệ, phải giữ trạng thái cần xác minh và áp dụng biện pháp bảo vệ phù hợp. Không tự chọn chỉ thị có số tiền nhỏ hơn hoặc người gửi có chức danh cao hơn nếu không có căn cứ.

### 6.3. Tài khoản doanh nghiệp và ma trận chữ ký

Đối với tổ chức, quyền giao dịch có thể được phân bổ theo người đại diện, người ký, người lập lệnh và người phê duyệt. Ma trận có thể quy định:

| Điều kiện | Ví dụ quy tắc |
|---|---|
| Một chữ ký | Một người ký trong danh sách được phép có thể thực hiện giao dịch dưới ngưỡng |
| Đồng ký | Hai người thuộc hai nhóm vai trò phải cùng phê duyệt |
| Phân cấp giá trị | Giao dịch trên 500 triệu đồng cần cấp phê duyệt cao hơn |
| Theo loại nghiệp vụ | Đóng tài khoản hoặc thay đổi người ký cần nghị quyết hoặc quyết định riêng |
| Theo đơn vị | Tài khoản chi nhánh chỉ được người có thẩm quyền tại đơn vị đó vận hành |

Khi hai người ký không thống nhất, ngân hàng phải đối chiếu ma trận đang có hiệu lực. Nếu lệnh đã đủ chữ ký theo quy tắc, ý kiến phản đối riêng của người không có quyền phủ quyết không tự động làm lệnh mất hiệu lực, trừ khi hợp đồng hoặc căn cứ khác quy định. Nếu điều kiện đồng ký chưa đủ, lệnh không được chấp nhận.

Khi nhận thông báo thay đổi người đại diện hoặc người ký, ngân hàng phải xác minh tư cách tổ chức, thẩm quyền ban hành, ngày hiệu lực và các giao dịch đang chờ. Không tự suy ra người có chức danh cao nhất có quyền ký thay cho người đã đăng ký nếu hồ sơ chưa được cập nhật hợp lệ.

### 6.4. Người giám hộ và người được đại diện

Với tài khoản của người chưa thành niên hoặc người cần đại diện, cần kiểm tra căn cứ đại diện, phạm vi giao dịch và quyền lợi của người được đại diện. Một giao dịch có thể cần thêm điều kiện nếu liên quan đến tài sản lớn, chuyển quyền sở hữu hoặc giao dịch có xung đột lợi ích.

Nếu người được đại diện phản đối giao dịch, ngân hàng không tự kết luận người đó có hoặc không có năng lực quyết định. Cần căn cứ hồ sơ pháp lý và quy định áp dụng, chuyển cấp chuyên môn khi có dấu hiệu xung đột lợi ích hoặc vượt phạm vi đại diện.

### 6.5. Nhiều người yêu cầu xử lý tài khoản của người đã qua đời

Khi ngân hàng nhận được thông tin chủ tài khoản qua đời, có thể phát sinh yêu cầu từ người thân, người thừa kế, người được chỉ định hoặc người đại diện di sản. Quan hệ thân nhân không tự động trao quyền rút tiền hoặc tất toán.

Ngân hàng cần:

- Xác minh sự kiện và tài liệu theo quy trình.
- Xác định các tài khoản, tiền gửi, khoản vay, thẻ và nghĩa vụ liên quan.
- Kiểm tra quyền của người đại diện di sản hoặc người thừa kế theo chứng từ được chấp nhận.
- Xử lý giao dịch đang chờ và nghĩa vụ đến hạn theo quy định.
- Áp dụng hạn chế phù hợp nếu chưa xác định được người có quyền.
- Chỉ thanh toán hoặc chuyển quyền khi đủ căn cứ và đúng tỷ lệ/điều kiện được xác định.

Không chia số dư theo thỏa thuận miệng giữa các thành viên gia đình. Nếu nhiều người đưa ra yêu cầu trái ngược, ngân hàng cần lưu tranh chấp và yêu cầu tài liệu hoặc quyết định có thẩm quyền.

## 7. Quy trình xử lý một vụ bất đồng

### 7.1. Tiếp nhận và xác định phạm vi

Khi nhận khiếu nại hoặc chỉ thị mâu thuẫn, ngân hàng cần ghi nhận:

- Người gửi yêu cầu, vai trò và thông tin liên hệ.
- Tài khoản, sản phẩm và giao dịch bị ảnh hưởng.
- Nội dung bất đồng và quyền mà mỗi bên tuyên bố.
- Tài liệu hoặc bằng chứng được cung cấp.
- Mốc thời gian và mức độ khẩn cấp.
- Yêu cầu cụ thể: dừng một lệnh, đổi quyền, tạm ngừng tài khoản, cung cấp thông tin hay xử lý tiền.

Không ghi nhận chung chung là “có tranh chấp” mà thiếu tài khoản, phạm vi và yêu cầu cần xử lý. Cần phân biệt thông tin phản ánh từ một bên với một chỉ thị có hiệu lực yêu cầu ngân hàng thực hiện biện pháp cụ thể.

### 7.2. Xác minh quyền và căn cứ

Đối chiếu thông tin trong yêu cầu với hồ sơ quyền đang có hiệu lực, hợp đồng, chỉ dẫn chữ ký, giấy ủy quyền và tài liệu pháp lý. Nếu dữ liệu mâu thuẫn, xác định phần nào có thể xác minh ngay và phần nào cần chuyển cấp.

Việc xác minh phải lưu người thực hiện, thời điểm, nguồn kiểm tra, kết quả và tài liệu tham chiếu. Nếu cần liên hệ bên còn lại, phải sử dụng kênh phù hợp và tuân thủ yêu cầu bảo mật; không tiết lộ thông tin vượt quyền của người yêu cầu.

### 7.3. Đánh giá giao dịch và số dư đang chịu ảnh hưởng

Lập danh sách:

- Lệnh chưa tiếp nhận.
- Lệnh đã tiếp nhận nhưng chưa chấp nhận.
- Lệnh đã được phê duyệt nhưng chưa giữ chỗ.
- Lệnh đã giữ chỗ.
- Lệnh đã ghi sổ nhưng chưa hoàn tất thanh toán.
- Lệnh đã hoàn tất.
- Khoản phí, lãi, thu nợ hoặc lệnh định kỳ đang chờ.

Với mỗi lệnh, ghi số tiền, tài khoản nguồn/nhận, mã tham chiếu, trạng thái, bút toán và mốc thời gian. Không chỉ dựa trên số dư hiển thị tổng quát để quyết định số tiền đang tranh chấp.

### 7.4. Chọn biện pháp và phê duyệt

Biện pháp có thể gồm:

- Tiếp tục giao dịch vì chỉ thị đáp ứng đầy đủ quyền và điều khoản.
- Từ chối lệnh không đủ quyền hoặc thiếu chữ ký.
- Tạm dừng một lệnh cụ thể trong phạm vi quy trình cho phép.
- Hạn chế ghi nợ hoặc một nhóm giao dịch theo căn cứ.
- Phong tỏa một khoản tiền cụ thể theo quyết định hợp lệ.
- Chuyển cấp pháp chế, tuân thủ hoặc bộ phận xử lý tranh chấp.
- Yêu cầu bổ sung tài liệu hoặc quyết định của cơ quan có thẩm quyền.

Mỗi biện pháp phải có người phê duyệt đúng thẩm quyền, phạm vi, thời hạn, điều kiện rà soát và thông tin thông báo. Nhân viên tiếp nhận khiếu nại không mặc nhiên có quyền phong tỏa hoặc gỡ phong tỏa.

### 7.5. Thực hiện, thông báo và theo dõi

Sau khi có quyết định:

1. Cập nhật đúng trạng thái hoặc hạn chế trên tài khoản.
2. Xử lý các giao dịch đang chờ theo mốc và phạm vi quyết định.
3. Giữ nguyên hoặc điều chỉnh số dư/giữ chỗ chỉ khi có căn cứ.
4. Thông báo cho các bên theo quyền được biết và quy định bảo mật.
5. Theo dõi thời hạn rà soát và điều kiện gỡ hạn chế.
6. Lưu kết quả, chứng từ, người phê duyệt và các bút toán liên quan.

Nếu tranh chấp kéo dài, ngân hàng cần có trạng thái vụ việc, người chịu trách nhiệm và lịch rà soát. Không để một tài khoản bị hạn chế vô thời hạn chỉ vì hồ sơ không có người theo dõi.

## 8. Ảnh hưởng đến số dư, hạn mức và bút toán

Bất đồng quyền tự nó không làm thay đổi số dư. Chỉ các giao dịch tài chính hoặc bút toán điều chỉnh hợp lệ mới thay đổi số dư sổ cái. Một biện pháp hạn chế có thể làm giảm số dư khả dụng mà không làm thay đổi số dư sổ cái.

### 8.1. Số dư sổ cái và số dư khả dụng

Giả sử tài khoản có:

- Số dư sổ cái: 120.000.000 đồng.
- Khoản phong tỏa theo căn cứ riêng: 20.000.000 đồng.
- Khoản giữ chỗ cho lệnh đang xử lý: 10.000.000 đồng.
- Không có thấu chi.

Số dư khả dụng là 90.000.000 đồng. Nếu hai đồng chủ tranh chấp quyền sử dụng 50.000.000 đồng nhưng chưa có căn cứ phong tỏa số tiền đó, ngân hàng không được tự ghi giảm số dư sổ cái hoặc tùy ý trừ thêm 50.000.000 đồng khỏi số dư khả dụng. Nếu có quyết định hợp lệ yêu cầu giữ khoản tiền 50.000.000 đồng, ngân hàng cập nhật khoản hạn chế theo phạm vi quyết định; số dư sổ cái vẫn là 120.000.000 đồng, còn số dư khả dụng giảm tương ứng.

Một cách diễn đạt minh họa:

~~~text
Số dư khả dụng
= Số dư sổ cái
  - khoản phong tỏa còn hiệu lực
  - khoản giữ chỗ hợp lệ
  + hạn mức thấu chi còn được sử dụng (nếu có)
~~~

Không trừ cùng một khoản hai lần. Khi khoản giữ chỗ chuyển thành ghi nợ, phải loại bỏ giữ chỗ tương ứng; khi phong tỏa được gỡ, số dư khả dụng tăng lại nhưng không ghi có thêm tiền.

### 8.2. Bút toán khi có giao dịch hợp lệ

Nếu một lệnh chuyển tiền được xác định hợp lệ và thực hiện, bút toán minh họa:

~~~text
Nợ  Tiền gửi khách hàng - tài khoản nguồn
Có  Tài khoản thanh toán/clearing phải trả
~~~

Nếu ngân hàng hoàn trả một khoản đã ghi nợ theo quyết định có căn cứ:

~~~text
Nợ  Tài khoản hoàn trả/điều chỉnh theo mô hình kế toán
Có  Tiền gửi khách hàng - tài khoản nhận hoàn
~~~

Tài khoản kế toán cụ thể phụ thuộc nghiệp vụ và mô hình hạch toán. Điểm cần bảo đảm là khoản hoàn hoặc điều chỉnh phải có mã liên kết với giao dịch gốc, lý do, người phê duyệt và không tạo ra một khoản tiền mới không có căn cứ.

### 8.3. Hạn mức và quyền phê duyệt

Bất đồng có thể khiến ngân hàng phải tạm thời không chấp nhận một số giao dịch, nhưng không tự động làm thay đổi hạn mức sản phẩm. Cần phân biệt:

- Hạn mức giao dịch theo lệnh/ngày/kênh.
- Hạn mức tín dụng được phê duyệt.
- Hạn mức chi tiêu thẻ.
- Hạn mức hoặc ngưỡng phê duyệt theo người ký.
- Giới hạn riêng trong giấy ủy quyền.

Nếu một người được ủy quyền chỉ được chuyển tối đa 30.000.000 đồng mỗi lệnh, lệnh 40.000.000 đồng phải bị từ chối hoặc chuyển sang quy trình phê duyệt khác nếu chính sách cho phép. Không thể chia lệnh thành nhiều phần để lách giới hạn nếu điều khoản áp dụng hạn mức cộng dồn.

Khi ma trận người ký bị tranh chấp, ngân hàng phải xác định ma trận nào còn hiệu lực. Nếu chưa xác định được, giao dịch cần phê duyệt theo cơ chế xử lý ngoại lệ; không tự hạ số chữ ký cần thiết để tránh gián đoạn.

## 9. Giao dịch đang chờ khi có bất đồng

Thời điểm tranh chấp được ngân hàng nhận, xác minh và có hiệu lực có thể khác nhau. Cần xác định giao dịch đã đạt mốc nào trước khi quyết định tiếp tục, dừng hoặc điều chỉnh.

| Mốc giao dịch | Cách xử lý khi phát sinh bất đồng |
|---|---|
| Chưa gửi lệnh | Không tiếp nhận lệnh nếu người yêu cầu không có quyền hoặc điều kiện đã bị thay đổi |
| Đã gửi nhưng chưa xác thực | Kiểm tra lại người thao tác và trạng thái quyền; từ chối nếu không đủ điều kiện |
| Đã xác thực nhưng chưa phê duyệt | Kiểm tra điều kiện đồng ký và quyết định có hiệu lực |
| Đã phê duyệt nhưng chưa giữ chỗ | Kiểm tra điểm chốt và phạm vi hạn chế; không mặc nhiên coi đã ghi nợ |
| Đã giữ chỗ | Tra cứu trạng thái lệnh; chỉ giải phóng hoặc tiếp tục theo căn cứ |
| Đã gửi clearing | Xác định có thể hủy hoặc thu hồi ở giai đoạn nào theo quy tắc thanh toán |
| Đã ghi sổ | Bảo toàn bút toán; điều chỉnh/hoàn trả cần nghiệp vụ riêng |
| Đã hoàn tất | Lưu lịch sử; tranh chấp được xử lý qua quy trình khiếu nại, thu hồi hoặc quyết định hợp lệ |

Ví dụ, một lệnh chuyển 25.000.000 đồng đã được phê duyệt và giữ chỗ trước khi ngân hàng nhận thông báo thu hồi ủy quyền. Nếu lệnh chưa gửi clearing và quy trình cho phép dừng, ngân hàng có thể hủy theo quyết định đúng thẩm quyền và giải phóng giữ chỗ một lần. Nếu lệnh đã hoàn tất trước thời điểm thu hồi có hiệu lực, không được tự động đảo chỉ vì sau đó chủ tài khoản phản đối.

## 10. Gửi lại cùng lệnh và hai lệnh hợp lệ trong lúc có bất đồng

Ngân hàng phải phân biệt việc một lệnh được gửi lại do mất phản hồi với hai lệnh độc lập mà các bên có quyền đã xác nhận. Bất đồng giữa người có quyền không làm thay đổi nguyên tắc nhận diện lệnh và kiểm soát số dư.

### 10.1. Một lệnh bị gửi lại

Chủ tài khoản A tạo lệnh chuyển 12.000.000 đồng cho người nhận X. Ngân hàng đã ghi sổ nhưng phản hồi bị mất. Kênh gửi lại cùng mã tham chiếu và cùng nội dung. Đây là cùng một lệnh; ngân hàng phải trả trạng thái giao dịch ban đầu và không ghi nợ lần thứ hai.

Nếu trong thời gian đó một đồng chủ gửi phản đối, ngân hàng phải đánh giá yêu cầu phản đối theo hợp đồng và mốc giao dịch. Không được xem lần gửi lại là một lệnh mới để ghi nợ hoặc phê duyệt lại thành một giao dịch tài chính khác.

Nếu cùng mã tham chiếu được gửi lại với số tiền, tài khoản hoặc người thụ hưởng thay đổi, phải từ chối xung đột tham chiếu và ghi nhận tra soát.

### 10.2. Hai lệnh độc lập được phê duyệt riêng

Tài khoản có số dư khả dụng 40.000.000 đồng. Theo điều khoản, mỗi đồng chủ có quyền giao dịch độc lập. Chủ tài khoản thứ nhất tạo lệnh A chuyển 10.000.000 đồng; chủ tài khoản thứ hai tạo lệnh B chuyển 15.000.000 đồng. Hai lệnh có mã riêng, được xác thực riêng và đều nằm trong quyền.

Nếu không có cơ chế tranh chấp hoặc hạn chế hợp lệ có hiệu lực trước điểm chốt, ngân hàng xử lý cả hai. Tổng ghi nợ là 25.000.000 đồng; số dư khả dụng còn 15.000.000 đồng, giả sử không có khoản giữ chỗ khác.

Không gộp hai lệnh chỉ vì cùng tài khoản nguồn hoặc cùng thời điểm. Ngược lại, nếu hợp đồng yêu cầu đồng ký và một lệnh chỉ có một chữ ký, lệnh đó chưa đủ điều kiện dù số dư còn đủ.

### 10.3. Hai lệnh đồng thời vượt số dư

Nếu số dư khả dụng là 20.000.000 đồng và hai lệnh độc lập cùng yêu cầu 15.000.000 đồng, tổng yêu cầu là 30.000.000 đồng. Ngân hàng phải kiểm tra và giữ chỗ hoặc ghi nợ theo quyết định nguyên tử trên cùng tài khoản. Nếu lệnh đầu tiên được chấp nhận, lệnh thứ hai chỉ còn 5.000.000 đồng khả dụng và phải bị từ chối do không đủ tiền, trừ khi có thấu chi hợp lệ.

Nếu có thông báo tranh chấp hoặc tạm ngừng ghi nợ xuất hiện đồng thời, quyết định phải dựa trên thời điểm hiệu lực và trạng thái quyền tại điểm chốt. Không được cho hai lệnh cùng sử dụng số dư cũ hoặc dùng quyền đã bị thu hồi.

## 11. Tải cao, độ trễ và đối soát giao dịch chưa rõ

Trong thời điểm tải cao, ngân hàng có thể nhận nhiều lệnh và nhiều thay đổi quyền cùng lúc. Yêu cầu xử lý nhanh phải đi cùng tính đúng của quyền, số dư và trạng thái tranh chấp.

### 11.1. Chỉ số độ trễ cần theo dõi

Nên đo riêng:

- Thời gian tra cứu chủ tài khoản, đồng chủ, người đại diện và người được ủy quyền.
- Thời gian xác minh chỉ dẫn chữ ký, ma trận phê duyệt và thời hạn ủy quyền.
- Thời gian tiếp nhận và ghi nhận yêu cầu tranh chấp.
- Thời gian áp dụng tạm ngừng hoặc gỡ hạn chế.
- Thời gian kiểm tra số dư khả dụng và hạn mức.
- Thời gian tiếp nhận lệnh, giữ chỗ, ghi sổ và trả trạng thái cuối cùng.
- Thời gian xử lý giao dịch chưa rõ kết quả và hoàn tất đối soát.

Theo dõi p50, p95, p99, tỷ lệ timeout và tỷ lệ lệnh chuyển sang tra soát theo kênh, sản phẩm và khung giờ. Mục tiêu cụ thể do ngân hàng xác định theo SLA và mức độ rủi ro. Ví dụ minh họa: p95 tra cứu quyền dưới 1 giây và p95 phản hồi tiếp nhận lệnh dưới 3 giây; đây không phải chuẩn áp dụng chung cho mọi ngân hàng.

Phải phân biệt “đã tiếp nhận yêu cầu tranh chấp”, “đã áp dụng hạn chế”, “đã chặn giao dịch”, “đã ghi sổ” và “đã hoàn tất thanh toán”. Một phản hồi tiếp nhận nhanh không chứng minh thay đổi quyền đã có hiệu lực trên tất cả tài khoản hoặc giao dịch đang xử lý.

### 11.2. Tính nhất quán của quyền và số dư

Ngân hàng cần bảo đảm:

- Mỗi lệnh được đánh giá theo quyền và hạn mức có hiệu lực tại điểm chốt.
- Thay đổi quyền hoặc quyết định hạn chế được áp dụng đúng thời điểm và phạm vi.
- Không có lệnh mới được chấp nhận bằng quyền đã hết hạn hoặc bị thu hồi.
- Giao dịch đã ghi sổ không bị ghi nợ lần nữa khi kênh gửi lại.
- Hai lệnh độc lập cùng tài khoản phải cạnh tranh trên số dư khả dụng mới nhất.
- Giữ chỗ, phong tỏa và giải tỏa được tính đúng một lần.
- Số dư sổ cái, số dư khả dụng và khoản đang tranh chấp được hiển thị riêng.
- Mọi bút toán điều chỉnh có căn cứ, phê duyệt và liên kết giao dịch gốc.

Nếu quyền của một người bị thu hồi trong lúc nhiều lệnh đang chờ, ngân hàng cần xác định lệnh nào đã đạt điểm chốt trước thời điểm hiệu lực và lệnh nào phải dừng. Không dùng một bản sao quyền cũ được lưu ở màn hình hoặc kênh giao dịch để cho phép lệnh mới sau khi quyền đã bị thu hồi.

### 11.3. Giao dịch chưa rõ kết quả

Khi kênh bị timeout sau khi gửi lệnh, ngân hàng không được kết luận thất bại chỉ từ việc mất phản hồi. Cần:

1. Giữ nguyên mã tham chiếu của lệnh.
2. Tra cứu trạng thái tiếp nhận, xác thực, phê duyệt, giữ chỗ, ghi sổ và thanh toán.
3. Đối chiếu tài khoản nguồn, số tiền, người thụ hưởng, thời điểm và mã bút toán.
4. Kiểm tra quyền và quyết định tranh chấp có hiệu lực tại thời điểm chốt.
5. Nếu đã ghi sổ hoặc hoàn tất, trả kết quả ban đầu; không tạo bút toán mới.
6. Nếu xác nhận chưa ghi sổ và không còn xử lý dở dang, tiếp tục hoặc từ chối theo trạng thái quyền hiện hành.
7. Nếu chưa thể kết luận, giữ trạng thái chờ tra soát; không yêu cầu khách hàng gửi lệnh mới với mã khác.
8. Khi có kết quả, cập nhật trạng thái, số dư, khoản giữ chỗ và thông báo theo quyền được biết.

Nếu bất đồng phát sinh trong lúc giao dịch chưa rõ, không được xóa mã lệnh hoặc tự động giải phóng giữ chỗ. Cần giữ dấu vết để đối chiếu và quyết định theo mốc thời gian.

### 11.4. Đối soát cuối ngày

Đối soát cần so khớp:

- Mã vụ việc hoặc mã yêu cầu tranh chấp.
- Tài khoản, CIF và các bên có quyền.
- Phiên bản quyền, chỉ dẫn chữ ký và thời điểm hiệu lực.
- Mã lệnh, người khởi tạo, người phê duyệt và phương thức xác thực.
- Số tiền, tài khoản nguồn/nhận và người thụ hưởng.
- Bút toán ghi nợ, ghi có và mã thanh toán.
- Khoản giữ chỗ, phong tỏa, giải tỏa và số dư khả dụng.
- Quyết định tạm ngừng, thay đổi quyền và gỡ hạn chế.
- Trạng thái giao dịch ở kênh, hệ thống ghi sổ và hệ thống thanh toán.

Các ngoại lệ phải được lập danh sách riêng: lệnh được chấp nhận sau thời điểm thu hồi quyền, lệnh thiếu đồng ký nhưng vẫn ghi sổ, lệnh đã ghi sổ nhưng không có phản hồi, lệnh bị hủy nhưng giữ chỗ chưa giải phóng, giao dịch bị chặn sai phạm vi, hai lệnh cùng sử dụng số dư cũ hoặc bút toán điều chỉnh không có căn cứ.

Mỗi ngoại lệ cần có số tiền, tài khoản, mã tham chiếu, người chịu trách nhiệm, thời hạn và hướng xử lý. Khi điều chỉnh phải tạo bút toán hoặc quyết định riêng; không sửa trực tiếp nhật ký quyền hay số dư lịch sử để làm báo cáo khớp.

## 12. Phí, lãi và nghĩa vụ khác trong thời gian tranh chấp

Bất đồng quyền không tự động xóa các nghĩa vụ theo hợp đồng. Ngân hàng cần xem xét từng loại nghĩa vụ và phạm vi hạn chế.

### 12.1. Phí dịch vụ

Phí có thể tiếp tục phát sinh theo điều kiện sản phẩm, nhưng việc ghi nợ cần tuân thủ phạm vi hạn chế và quyền thu phí. Nếu tài khoản bị chặn ghi nợ, không được thu phí trái quyết định. Nếu phí được thu từ tài khoản khác, phải kiểm tra chỉ dẫn và sự đồng ý của chủ tài khoản đó; không tự chuyển nguồn thu phí vì các bên đang tranh chấp.

### 12.2. Lãi tiền gửi

Tạm ngừng giao dịch không nhất thiết làm dừng tính lãi. Lãi được tính theo hợp đồng và được ghi nhận theo quy tắc sản phẩm. Nếu tài khoản nhận lãi bị chặn ghi có, ngân hàng xử lý theo căn cứ và cơ chế giữ chờ được phê duyệt; không tự chuyển lãi cho một bên đang tranh chấp.

### 12.3. Nghĩa vụ khoản vay

Nếu tài khoản dùng để trả nợ bị hạn chế ghi nợ, ngân hàng cần thông báo và xác định phương thức thanh toán thay thế theo hợp đồng. Không tự lấy tiền từ tài khoản khác của đồng chủ hoặc người liên quan nếu chưa có quyền trích nợ hợp lệ.

### 12.4. Tiền đến và khoản hoàn trả

Nếu quyết định chỉ chặn ghi nợ, khoản tiền đến hoặc hoàn trả có thể vẫn được ghi có theo phạm vi cho phép. Tuy nhiên, ghi có không có nghĩa một bên trong tranh chấp được quyền rút tiền ngay. Cần phân biệt số dư sổ cái, số dư khả dụng và phần bị hạn chế.

## 13. Các ngoại lệ cần kiểm soát

| Tình huống | Rủi ro | Quy tắc xử lý |
|---|---|---|
| Một đồng chủ phản đối lệnh nhưng hợp đồng cho phép từng người giao dịch độc lập | Từ chối sai quyền hợp lệ hoặc tự phong tỏa tài khoản | Áp dụng đúng điều khoản; chuyển cấp nếu có căn cứ tranh chấp khác |
| Tài khoản yêu cầu đồng ký nhưng thiếu chữ ký | Ghi nợ không đủ thẩm quyền | Từ chối hoặc giữ chờ bổ sung phê duyệt theo quy trình |
| Người được ủy quyền bị thu hồi quyền | Tiếp tục giao dịch sau thời điểm hết quyền | Kiểm tra thời điểm nhận và hiệu lực; chặn lệnh mới trong phạm vi thu hồi |
| Hai văn bản đại diện mâu thuẫn | Chọn sai người có quyền | Xác minh nguồn, thẩm quyền, ngày hiệu lực và chuyển cấp |
| Người ký doanh nghiệp mới chưa được cập nhật | Chấp nhận chỉ thị không có quyền hoặc từ chối nhầm | Kiểm tra tài liệu tổ chức và quy trình cập nhật người ký |
| Người có quyền xem sao kê yêu cầu chuyển tiền | Mở rộng quyền ngoài phạm vi | Từ chối vì không có quyền khởi tạo/ghi nợ |
| Chủ sở hữu hưởng lợi yêu cầu rút tiền công ty | Nhầm lợi ích kinh tế với quyền đại diện | Kiểm tra thẩm quyền ký và hồ sơ tài khoản doanh nghiệp |
| Người thân yêu cầu rút tiền của người đã mất | Thanh toán sai người nhận | Xác minh quyền thừa kế/đại diện và căn cứ phân chia |
| Có văn bản phong tỏa nhưng không rõ phạm vi | Hạn chế quá rộng hoặc không đủ | Làm rõ tài khoản, số tiền, hướng giao dịch và hiệu lực |
| Tranh chấp chỉ liên quan một khoản tiền | Phong tỏa toàn bộ số dư không cần thiết | Xem xét biện pháp theo khoản tiền và căn cứ cụ thể |
| Lệnh đã ghi sổ trước khi tranh chấp có hiệu lực | Đảo giao dịch không có căn cứ | Giữ nguyên bút toán; xử lý thu hồi/điều chỉnh riêng nếu được phép |
| Lệnh đã giữ chỗ nhưng chưa rõ kết quả | Giải phóng tiền sai hoặc ghi nợ lần hai | Tra cứu trạng thái và đối soát trước khi xử lý |
| Hai bên gửi lệnh trái ngược gần đồng thời | Thực hiện theo dữ liệu quyền cũ | Kiểm tra thời điểm hiệu lực và điểm chốt giao dịch |
| Tạm ngừng đã hết hạn nhưng chưa có quyết định gỡ | Tự mở lại khi căn cứ còn tồn tại | Rà soát theo quy tắc; không tự suy đoán |
| Gỡ hạn chế nhưng còn phong tỏa độc lập | Cho phép sử dụng tiền chưa được giải tỏa | Giữ nguyên phong tỏa và tính đúng số dư khả dụng |
| Kênh timeout sau khi ghi sổ | Khách hàng gửi lại và bị trừ hai lần | Tra cứu mã lệnh gốc và trả kết quả cũ |

## 14. Ví dụ nghiệp vụ tổng hợp

### 14.1. Tài khoản đồng chủ yêu cầu đồng ký

Tài khoản của bà An và ông Bình có số dư sổ cái 200.000.000 đồng. Hợp đồng quy định giao dịch dưới 50.000.000 đồng có thể do một đồng chủ thực hiện; giao dịch từ 50.000.000 đồng trở lên cần cả hai đồng chủ đồng ý.

Ông Bình tạo lệnh chuyển 70.000.000 đồng nhưng chỉ có chữ ký của mình. Lệnh chưa đủ điều kiện và không được ghi nợ. Nếu ông Bình bổ sung được xác nhận hợp lệ của bà An, lệnh có thể tiếp tục sau khi kiểm tra lại số dư, hạn mức và các điều kiện khác.

Nếu bà An gửi phản đối trước khi lệnh đủ chữ ký, ngân hàng lưu yêu cầu và xử lý theo điều khoản tranh chấp. Nếu bà An gửi phản đối sau khi giao dịch đã hoàn tất hợp lệ, ngân hàng không tự động đảo bút toán; cần tiếp nhận khiếu nại và xác minh căn cứ riêng.

### 14.2. Công ty có hai cấp phê duyệt

Công ty C có tài khoản với ma trận: giao dịch đến 100.000.000 đồng cần một người ký nhóm A; trên 100.000.000 đồng cần một người nhóm A và một người nhóm B. Một lệnh 150.000.000 đồng được người nhóm A khởi tạo nhưng người nhóm B phản đối.

Vì thiếu phê duyệt nhóm B, lệnh chưa đủ điều kiện và không được ghi nợ. Nếu một lệnh khác 80.000.000 đồng được người nhóm A ký đúng thẩm quyền, việc người nhóm B không đồng ý không tự tạo quyền phủ quyết nếu ma trận không quy định. Ngân hàng phải áp dụng đúng cấu hình quyền đã được tổ chức đăng ký và xác minh.

### 14.3. Thu hồi ủy quyền trong lúc giao dịch chờ

Chủ tài khoản D ủy quyền cho E chuyển tiền trong giới hạn 20.000.000 đồng mỗi lệnh. E gửi lệnh 18.000.000 đồng và lệnh đã được giữ chỗ nhưng chưa có kết quả thanh toán. D gửi yêu cầu thu hồi ủy quyền hợp lệ có hiệu lực trước khi lệnh được gửi clearing.

Ngân hàng kiểm tra mốc xử lý và quy tắc cho phép hủy. Nếu lệnh có thể dừng, ngân hàng hủy theo thẩm quyền và giải phóng khoản giữ chỗ đúng một lần. Nếu lệnh đã chuyển đến hệ thống thanh toán và không thể hủy, ngân hàng tra cứu kết quả, không tự ghi nợ lần nữa và xử lý theo quy trình thu hồi/tra soát nếu cần.

### 14.4. Hai lệnh hợp lệ và một lần gửi lại

Tài khoản có số dư khả dụng 30.000.000 đồng. Hai người có quyền giao dịch độc lập theo hợp đồng lần lượt tạo lệnh A 8.000.000 đồng và lệnh B 10.000.000 đồng với mã riêng. Nếu cả hai hợp lệ, tổng ghi nợ là 18.000.000 đồng và số dư khả dụng còn 12.000.000 đồng.

Phản hồi của lệnh B bị mất, kênh gửi lại cùng mã B. Ngân hàng trả kết quả lệnh B đã có và không ghi nợ thêm 10.000.000 đồng. Nếu một bên gửi lệnh C mới 5.000.000 đồng, đó là giao dịch độc lập cần kiểm tra quyền và số dư hiện tại.

Nếu có quyết định tạm ngừng ghi nợ có hiệu lực trước khi lệnh C được chấp nhận, lệnh C bị chặn theo phạm vi. Lệnh A và B đã ghi sổ hợp lệ vẫn giữ nguyên lịch sử và bút toán.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác định kết quả có thể kiểm chứng khi xử lý bất đồng quyền trên tài khoản. Điều kiện cụ thể phải lấy từ hợp đồng, chỉ dẫn chữ ký, hồ sơ đại diện và quyết định có hiệu lực.

### 15.1. Nhận diện vai trò và căn cứ quyền

1. **Phân biệt vai trò:** Hồ sơ hiển thị riêng chủ tài khoản, đồng chủ, người đại diện, người được ủy quyền, người ký và người chỉ nhận thông tin.
2. **Quyền theo nghiệp vụ:** Người chỉ có quyền xem sao kê không thể khởi tạo lệnh ghi nợ hoặc thay đổi người thụ hưởng.
3. **Đúng tài khoản:** Quyền được kiểm tra theo đúng tài khoản và sản phẩm; quyền trên một tài khoản không tự động áp dụng cho tài khoản khác.
4. **Tài liệu có hiệu lực:** Hệ thống lưu căn cứ, người ký, phạm vi, ngày nhận và ngày hiệu lực của quyền.
5. **Không suy ra quyền từ quan hệ:** Người thân, chủ sở hữu hưởng lợi hoặc công ty mẹ không được giao dịch nếu không có quyền hợp lệ.
6. **Ma trận chữ ký:** Lệnh doanh nghiệp chỉ được chấp nhận khi đủ số lượng và nhóm người ký theo ma trận có hiệu lực.
7. **Đồng chủ:** Tài khoản yêu cầu đồng ký không chấp nhận lệnh thiếu chữ ký; tài khoản cho phép giao dịch độc lập áp dụng đúng quyền riêng của từng đồng chủ.

### 15.2. Xử lý bất đồng và thay đổi quyền

8. **Ghi nhận tranh chấp:** Yêu cầu phản đối được liên kết với tài khoản, bên liên quan, nội dung, thời điểm và tài liệu.
9. **Không tự phân xử:** Khi căn cứ quyền mâu thuẫn hoặc không rõ, vụ việc được chuyển cấp có thẩm quyền; không tự chọn một bên.
10. **Thu hồi ủy quyền:** Lệnh mới sau thời điểm thu hồi có hiệu lực bị từ chối trong phạm vi quyền đã thu hồi.
11. **Thời điểm hiệu lực:** Giao dịch trước và sau ngày hiệu lực được đánh giá theo quyền tương ứng tại thời điểm chốt.
12. **Phạm vi hạn chế:** Quyết định chỉ chặn ghi nợ không làm chặn ghi có hợp lệ nếu văn bản không yêu cầu.
13. **Hạn chế theo khoản tiền:** Khi căn cứ chỉ áp dụng cho một khoản tiền xác định, số tiền khác không bị phong tỏa ngoài phạm vi.
14. **Gỡ hạn chế:** Chỉ gỡ khi có căn cứ và phê duyệt đúng thẩm quyền; phong tỏa độc lập vẫn được duy trì.

### 15.3. Giao dịch, số dư và bút toán

15. **Không tự đổi số dư:** Việc tiếp nhận tranh chấp hoặc thay đổi quyền không tự tạo bút toán tiền.
16. **Số dư khả dụng:** Khi có phong tỏa và giữ chỗ, số dư khả dụng được tính đúng, không trừ lặp.
17. **Lệnh chưa đủ quyền:** Lệnh thiếu chữ ký hoặc vượt phạm vi ủy quyền không tạo bút toán ghi nợ.
18. **Lệnh đã hoàn tất:** Giao dịch đã ghi sổ hợp lệ trước khi tranh chấp có hiệu lực giữ nguyên lịch sử; điều chỉnh cần bút toán riêng.
19. **Lệnh đang chờ:** Lệnh đã giữ chỗ được tiếp tục, hủy hoặc tra soát theo mốc xử lý và quyết định; khoản giữ chỗ chỉ giải phóng một lần.
20. **Phí và nghĩa vụ:** Phí, lãi và khoản trả nợ được xử lý theo hợp đồng và phạm vi hạn chế; không tự thu từ tài khoản bên liên quan chưa đồng ý.

### 15.4. Chống trùng, tải cao và đối soát

21. **Gửi lại cùng lệnh:** Cùng mã tham chiếu và cùng nội dung được gửi lại sau timeout trả kết quả ban đầu, không ghi nợ lần hai.
22. **Hai lệnh độc lập:** Hai lệnh có mã riêng, quyền và phê duyệt riêng được xử lý độc lập nếu đủ điều kiện.
23. **Cạnh tranh số dư:** Hai lệnh đồng thời không cùng sử dụng số dư cũ để ghi nợ vượt số dư khả dụng.
24. **Thay đổi quyền đồng thời:** Lệnh chưa đạt điểm chốt phải kiểm tra quyền mới nhất và quyết định tranh chấp có hiệu lực.
25. **Độ trễ:** Báo cáo có p50, p95, p99 và tỷ lệ timeout cho tra cứu quyền, tiếp nhận lệnh, ghi sổ và đối soát.
26. **Trạng thái chưa rõ:** Timeout không tự động được coi là thất bại; có thể tra cứu theo mã lệnh và tài khoản.
27. **Đối soát cuối ngày:** Báo cáo phát hiện lệnh sau thu hồi quyền, thiếu đồng ký, giữ chỗ không giải phóng, ghi nợ sai phạm vi hoặc trạng thái lệch giữa kênh và sổ cái.
28. **Dấu vết kiểm toán:** Mọi quyết định, thay đổi quyền, phê duyệt, bút toán điều chỉnh và thông báo có thể truy xuất theo người và thời điểm.

## 16. Nguyên tắc quản lý xuyên suốt

Khi có bất đồng, ngân hàng phải xác định đúng chủ thể, đúng quyền, đúng căn cứ và đúng thời điểm. Quyền sở hữu, quyền đại diện, quyền khởi tạo, quyền phê duyệt và quyền nhận thông tin là các quan hệ riêng; không được suy ra quyền định đoạt tiền từ một vai trò không tương ứng.

Biện pháp xử lý phải đúng phạm vi: dừng một lệnh, chặn ghi nợ, phong tỏa một khoản tiền hoặc tạm ngừng toàn tài khoản có tác động khác nhau. Mọi thay đổi phải có căn cứ, người phê duyệt, thời điểm hiệu lực và lịch sử. Số dư sổ cái chỉ thay đổi khi có bút toán hợp lệ; số dư khả dụng thay đổi theo khoản giữ chỗ hoặc phong tỏa được áp dụng đúng.

Trong mọi tình huống, một lệnh được gửi lại không được tạo thêm lần ghi nợ; hai lệnh độc lập vẫn phải được xử lý riêng nếu đáp ứng quyền và số dư. Khi kết quả chưa rõ, ngân hàng cần tra cứu và đối soát theo mã tham chiếu trước khi tạo lệnh thay thế. Yêu cầu độ trễ trong tải cao phải đi cùng tính đúng của quyền, số dư và khả năng giải thích quyết định với tất cả bên có liên quan.
