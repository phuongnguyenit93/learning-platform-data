# Rút lại yêu cầu mở tài khoản trước khi kích hoạt

Rút lại yêu cầu mở tài khoản là việc người đề nghị mở tài khoản yêu cầu dừng hồ sơ khi ngân hàng chưa kích hoạt tài khoản để khách hàng sử dụng. Nghiệp vụ này chấm dứt quy trình mở tài khoản đang chờ, xử lý các khoản tiền hoặc phí đã thu (nếu có), thu hồi các quyền xử lý hồ sơ và lưu dấu vết quyết định. Đây là nghiệp vụ khác với đóng tài khoản: đóng tài khoản áp dụng khi tài khoản đã được mở và kích hoạt, có thể đã phát sinh số dư, giao dịch, lãi, phí hoặc nghĩa vụ còn tồn tại.

Điểm quyết định là **thời điểm rút yêu cầu được ngân hàng tiếp nhận và xác nhận so với thời điểm kích hoạt tài khoản**. Một yêu cầu đã gửi nhưng chưa được kiểm tra không tự động làm hồ sơ dừng. Ngược lại, khi ngân hàng đã chấp nhận rút trước khi kích hoạt, hồ sơ không được tiếp tục chuyển sang trạng thái hoạt động chỉ vì một bước xử lý cũ vẫn còn trong hàng đợi.

## 1. Phân biệt các trạng thái của hồ sơ mở tài khoản

Hồ sơ mở tài khoản và tài khoản là hai đối tượng có vòng đời liên quan nhưng không đồng nhất. Hồ sơ có thể đang được kiểm tra trong khi tài khoản chưa được tạo; tài khoản có thể đã được cấp số hoặc khởi tạo ở trạng thái chờ nhưng chưa cho phép giao dịch.

| Trạng thái hồ sơ | Ý nghĩa nghiệp vụ | Quyền xử lý tiếp theo |
|---|---|---|
| Nháp/chưa gửi | Người đề nghị mới nhập thông tin, chưa gửi ngân hàng tiếp nhận. | Người lập có thể xóa hoặc bỏ hồ sơ theo chính sách kênh. |
| Đã gửi/đã tiếp nhận | Ngân hàng đã nhận yêu cầu và cấp mã tham chiếu. | Có thể bổ sung hồ sơ, kiểm tra hoặc tiếp nhận yêu cầu rút. |
| Đang xác minh | Ngân hàng đang kiểm tra định danh, KYC, tư cách đại diện và điều kiện sản phẩm. | Tiếp tục xác minh hoặc tạm dừng để xử lý yêu cầu rút. |
| Chờ phê duyệt | Các kiểm tra cần thiết đã hoàn tất, đang chờ cấp có thẩm quyền quyết định. | Chỉ tiếp tục khi phê duyệt hợp lệ; yêu cầu rút phải được xử lý trước khi kích hoạt. |
| Chờ kích hoạt | Hồ sơ được chấp thuận, có thể đã cấp số tài khoản hoặc tạo bản ghi tài khoản chờ. | Có thể kích hoạt nếu không có yêu cầu rút hợp lệ đang chờ xử lý. |
| Đang xử lý rút yêu cầu | Ngân hàng đã tiếp nhận yêu cầu rút và đang xác minh người yêu cầu, thời điểm, tiền và các bước đang chạy. | Tạm dừng kích hoạt và giao dịch mới gắn với hồ sơ; hoàn tất quyết định rút hoặc từ chối yêu cầu rút. |
| Đã rút yêu cầu | Ngân hàng xác nhận dừng hồ sơ trước khi tài khoản được kích hoạt. | Không tiếp tục mở/kích hoạt từ hồ sơ này; chỉ tra cứu hoặc xử lý nghĩa vụ còn lại như hoàn tiền. |
| Bị ngân hàng từ chối | Ngân hàng không chấp thuận mở tài khoản theo điều kiện áp dụng. | Thông báo lý do theo quy định và xử lý tiền đã nhận nếu có. Đây không phải là rút yêu cầu của khách hàng. |
| Hết hiệu lực/hết thời hạn | Hồ sơ không được hoàn tất trong thời hạn quy định. | Đóng hồ sơ theo quy tắc hết hạn; xử lý tiền và chứng từ còn tồn tại. |
| Đã kích hoạt | Tài khoản đã được đưa vào sử dụng theo điều kiện sản phẩm. | Nếu khách hàng muốn chấm dứt, phải xử lý theo nghiệp vụ đóng tài khoản. |

Không dùng một trạng thái `CANCELLED` chung cho mọi trường hợp. Hồ sơ khách hàng tự rút, hồ sơ bị ngân hàng từ chối, hồ sơ hết hạn và tài khoản đã kích hoạt rồi được đóng có ý nghĩa, căn cứ và cách xử lý tiền khác nhau.

## 2. Điều kiện để được rút yêu cầu trước khi kích hoạt

Ngân hàng cần xác định trạng thái thực tế tại thời điểm tiếp nhận yêu cầu. Việc hồ sơ hiển thị “chờ kích hoạt” trên một kênh chưa đủ để kết luận tài khoản chưa được kích hoạt ở hệ thống vận hành. Cần đối chiếu trạng thái tài khoản có thẩm quyền và lịch sử thời điểm kích hoạt.

Các điều kiện cơ bản gồm:

- Có mã hồ sơ mở tài khoản và xác định được người đề nghị, loại tài khoản, chi nhánh/kênh tiếp nhận.
- Người yêu cầu rút là người đã đề nghị mở tài khoản hoặc người đại diện có thẩm quyền theo hồ sơ hợp lệ. Người liên hệ hoặc người nộp tiền hộ không mặc nhiên có quyền rút yêu cầu.
- Hồ sơ chưa được kích hoạt thành tài khoản có thể sử dụng. Nếu tài khoản đã kích hoạt, phải chuyển sang quy trình đóng tài khoản.
- Không có lệnh hoặc nghĩa vụ đang được xử lý mà việc dừng có thể gây mất tiền hoặc làm sai lệch sổ sách; nếu có, phải xác định và xử lý các khoản đó trước khi đóng hồ sơ.
- Với tài khoản đồng sở hữu hoặc hồ sơ có nhiều người đề nghị, phải áp dụng điều kiện đồng thuận/ủy quyền theo thỏa thuận mở tài khoản và chính sách ngân hàng.
- Với khách hàng tổ chức, yêu cầu phải do người đại diện hoặc người được ủy quyền có phạm vi phù hợp thực hiện; kiểm tra văn bản, nghị quyết hoặc quyết định nội bộ nếu hồ sơ mở tài khoản yêu cầu.

Đối với người chưa thành niên hoặc người cần đại diện, việc rút yêu cầu phải do người đại diện hợp pháp thực hiện trong phạm vi được phép. Nếu hồ sơ mở tài khoản do nhiều chủ thể cùng ký, ngân hàng phải xác định có cần tất cả các bên đồng ý rút hay không theo hợp đồng và quy định áp dụng.

### Mốc xác định tài khoản đã kích hoạt

Ngân hàng phải có định nghĩa nghiệp vụ thống nhất về “kích hoạt”. Ví dụ, tài khoản được coi là kích hoạt khi trạng thái vận hành chính thức chuyển sang cho phép thực hiện ít nhất các giao dịch được quy định cho sản phẩm và khách hàng đã được thông báo tài khoản sẵn sàng sử dụng. Việc cấp số tài khoản, tạo bản ghi kỹ thuật, in thẻ hoặc tạo thông tin đăng nhập riêng lẻ không nhất thiết đồng nghĩa tài khoản đã kích hoạt.

Nếu một tài khoản đã được kích hoạt nhưng chưa có giao dịch, yêu cầu rút hồ sơ vẫn không được xử lý như hủy mở tài khoản. Ngân hàng phải xác định các điều kiện đóng tài khoản, số dư, phí, sản phẩm đi kèm và nghĩa vụ liên quan trước khi chấp nhận đóng.

## 3. Quyền yêu cầu rút và kiểm tra hồ sơ

Người yêu cầu phải được xác thực theo mức phù hợp với kênh và loại khách hàng. Ngân hàng cần đối chiếu:

- Mã hồ sơ và thông tin người đề nghị.
- Phương thức xác thực đã dùng khi mở hồ sơ và phương thức xác thực khi rút.
- Tư cách đại diện, phạm vi ủy quyền và thời hạn hiệu lực.
- Số lượng người đề nghị/chủ thể phải đồng thuận theo hồ sơ mở tài khoản.
- Lý do rút (nếu sản phẩm hoặc chính sách yêu cầu ghi nhận) và thời điểm khách hàng đề nghị.
- Chữ ký, dấu, nghị quyết hoặc chứng từ kèm theo đối với khách hàng tổ chức khi cần.

Nếu người yêu cầu không đủ thẩm quyền, ngân hàng phải từ chối yêu cầu rút và thông báo cách bổ sung căn cứ phù hợp. Không tự ý rút hồ sơ chỉ vì một người liên hệ qua điện thoại đề nghị, hoặc vì người đó đã nộp khoản tiền ban đầu.

Khi yêu cầu được tiếp nhận, ngân hàng cần cấp mã tham chiếu riêng hoặc gắn với mã hồ sơ mở tài khoản để khách hàng tra cứu. Thông tin cần lưu gồm người gửi, kênh gửi, thời điểm, nội dung yêu cầu, kết quả xác thực, người xử lý, quyết định và lý do từ chối nếu có.

## 4. Quy trình rút yêu cầu trước khi kích hoạt

Quy trình nghiệp vụ có thể được thực hiện theo trình tự sau:

1. **Tiếp nhận yêu cầu:** ghi nhận mã hồ sơ, người yêu cầu, thời điểm, kênh và nội dung rút. Trả mã tham chiếu để khách hàng tra cứu.
2. **Xác thực chủ thể:** kiểm tra người đề nghị hoặc người đại diện có quyền rút theo hồ sơ mở tài khoản. Với hồ sơ nhiều chủ thể, kiểm tra điều kiện đồng thuận.
3. **Kiểm tra mốc kích hoạt:** truy vấn trạng thái tài khoản tại nguồn có thẩm quyền, xác định đã kích hoạt hay chưa và có lệnh kích hoạt đang chờ thực hiện hay không.
4. **Tạm dừng bước mở tiếp theo:** khi yêu cầu rút đủ điều kiện tiếp nhận, chặn các bước kích hoạt mới trong phạm vi hồ sơ để tránh vừa rút vừa mở thành công.
5. **Kiểm kê tiền và phí:** xác định khoản tiền nộp ban đầu, phí đã thu, giao dịch chuyển tiền đang chờ, khoản giữ và chứng từ tiền mặt. Đối chiếu từng khoản theo đồng tiền và tham chiếu.
6. **Quyết định rút:** chấp nhận hoặc từ chối theo thẩm quyền. Nếu chấp nhận, chuyển hồ sơ sang “đã rút yêu cầu”; nếu không, thông báo lý do và trạng thái tiếp tục xử lý hồ sơ.
7. **Hoàn trả/điều chỉnh tiền:** trả tiền theo đúng chủ thể, tài khoản và phương thức được xác minh; hoàn/giữ phí theo điều kiện đã công bố; xử lý bút toán theo sổ sách.
8. **Thu hồi các bước chuẩn bị:** hủy yêu cầu phát hành thẻ, đăng ký dịch vụ số, lệnh gửi thông tin kích hoạt hoặc các yêu cầu phụ thuộc chưa hoàn tất. Ghi rõ mục nào đã hoàn tất và cần xử lý riêng.
9. **Thông báo và lưu hồ sơ:** gửi xác nhận rút thành công, số tiền hoàn, phí không hoàn (nếu có căn cứ), thời gian dự kiến hoàn và trạng thái các khoản còn chờ.

Việc tiếp nhận yêu cầu rút và việc hoàn tiền có thể là hai bước có thời gian hoàn tất khác nhau. Hồ sơ có thể đã ở trạng thái “đã rút yêu cầu” trong khi khoản hoàn đang chờ ngân hàng thanh toán. Không giữ trạng thái hồ sơ mở chỉ vì khoản hoàn cần thêm thời gian, nhưng phải theo dõi nghĩa vụ hoàn tiền đến khi hoàn tất.

## 5. Xử lý tiền nộp ban đầu và các khoản phí

Một số sản phẩm yêu cầu số dư ban đầu hoặc khoản tiền nộp khi mở tài khoản. Khoản tiền này cần được phân biệt với phí mở tài khoản, phí phát hành thẻ, phí dịch vụ và khoản tiền chuyển đến từ bên thứ ba. Việc khách hàng đã nộp tiền không có nghĩa tài khoản đã kích hoạt.

### Các tình huống tiền thường gặp

| Tình huống | Cách xử lý khi rút trước kích hoạt |
|---|---|
| Chưa nhận tiền ban đầu | Không phát sinh hoàn tiền; xác nhận hồ sơ được rút. |
| Tiền đã nhận vào tài khoản chờ/thu hộ | Đối chiếu chứng từ và số tiền; hoàn cho đúng người nộp hoặc chủ thể có quyền nhận theo điều kiện giao dịch và quy định. |
| Tiền được chuyển từ tài khoản khác của chính khách hàng | Ưu tiên hoàn về tài khoản nguồn đã xác minh nếu giao dịch và quy định cho phép; lưu tham chiếu chuyển và hoàn. |
| Tiền được chuyển từ bên thứ ba | Xác minh người chuyển, mục đích và quy tắc hoàn; không tự động chuyển cho người đề nghị mở tài khoản nếu người này không phải chủ thể có quyền nhận khoản tiền. |
| Lệnh chuyển tiền đầu vào đang chờ | Tra soát trạng thái với ngân hàng gửi/hệ thống thanh toán; không coi tiền chưa nhận là số dư có thể hoàn. |
| Tiền mặt đã thu | Đối chiếu phiếu thu, quỹ và người nộp; hoàn bằng chứng từ chi/phiếu hoàn hợp lệ, đúng người nhận. |
| Phí mở tài khoản hoặc phí dịch vụ đã thu | Xác định sự kiện thu phí đã phát sinh chưa và điều kiện hoàn/không hoàn theo biểu phí, hợp đồng và quy định. |
| Phí đã được thu nhưng chưa ghi nhận sổ | Đối chiếu khoản phải thu/giữ; không ghi nhận hoàn phí trước khi xác định số tiền thực tế đã thu. |

Nếu ngân hàng chưa kích hoạt tài khoản và khoản tiền đang nằm trong tài khoản chờ hoặc tài khoản trung gian, việc hoàn trả phải có bút toán giảm khoản phải trả/giảm số tiền đang giữ theo đúng bản chất. Không ghi nợ một tài khoản khách hàng chưa được kích hoạt nếu tài khoản đó chưa được phép giao dịch hoặc chưa có số dư sổ cái hợp lệ.

### Ví dụ số tiền hoàn trả

Giả định khách hàng nộp 1.000.000 VND làm số dư ban đầu vào tài khoản chờ mở. Phí mở tài khoản 20.000 VND đã được thu riêng và điều khoản sản phẩm quy định phí này không hoàn khi ngân hàng đã thực hiện dịch vụ xử lý hồ sơ. Khách hàng rút yêu cầu trước khi kích hoạt.

| Khoản mục | Số tiền | Xử lý |
|---|---:|---|
| Tiền nộp ban đầu | 1.000.000 VND | Hoàn lại theo đúng chủ thể và phương thức được xác minh. |
| Phí mở tài khoản đã thu | 20.000 VND | Xử lý theo điều khoản phí đã công bố; ví dụ này giả định không hoàn. |
| Tổng số tiền hoàn trong ví dụ | 1.000.000 VND | Không tự động hoàn thêm 20.000 VND khi không có căn cứ. |

Nếu phí chỉ phát sinh khi tài khoản được kích hoạt mà tài khoản chưa kích hoạt, sự kiện thu phí chưa xảy ra; ngân hàng không được giữ khoản phí đó. Nếu phí xử lý hồ sơ đã phát sinh theo hợp đồng, cần thông báo rõ căn cứ và số tiền trước khi hoàn phần còn lại. Không được lấy phí từ tiền nộp ban đầu khi điều khoản không cho phép.

### Bút toán minh họa

Giả định 1.000.000 VND được nhận vào tài khoản trung gian/chờ xử lý, chưa ghi có vào tài khoản thanh toán đã kích hoạt của khách hàng. Khi nhận tiền, ngân hàng ghi nhận khoản phải trả/chờ phân bổ theo hệ thống tài khoản phù hợp. Khi rút yêu cầu và hoàn tiền:

| Sự kiện | Nợ | Có |
|---|---|---|
| Nhận khoản tiền chờ mở tài khoản | Tiền mặt/tiền thanh toán nhận được | Khoản phải trả hoặc tiền chờ phân bổ |
| Hoàn tiền cho người có quyền nhận | Khoản phải trả hoặc tiền chờ phân bổ | Tiền mặt/tiền thanh toán chi ra |

Đây là mô tả khái quát. Tài khoản kế toán cụ thể phụ thuộc nguồn tiền, kênh thu và chính sách kế toán của ngân hàng. Điểm bắt buộc là khoản tiền hoàn phải đối chiếu được với khoản tiền đã nhận, không tạo số dư giả trên tài khoản chưa kích hoạt và không ghi nhận doanh thu phí khi chưa có căn cứ.

## 6. Phân biệt rút yêu cầu với các nghiệp vụ gần giống

| Nghiệp vụ | Thời điểm và bản chất | Tác động đến tài khoản |
|---|---|---|
| Khách hàng rút yêu cầu mở tài khoản | Trước khi tài khoản được kích hoạt; khách hàng chủ động yêu cầu dừng hồ sơ. | Không có tài khoản hoạt động được đưa vào sử dụng; xử lý khoản tiền/phí đã nhận. |
| Ngân hàng từ chối mở tài khoản | Ngân hàng quyết định không chấp thuận do điều kiện sản phẩm, KYC, pháp lý hoặc rủi ro. | Hồ sơ kết thúc theo lý do từ chối; xử lý tiền theo quy định và thông báo phù hợp. |
| Hồ sơ hết hạn | Khách hàng không hoàn tất hồ sơ trong thời hạn hoặc hồ sơ không còn đủ điều kiện tiếp tục. | Đóng hồ sơ theo quy tắc hết hạn; xử lý tiền và dữ liệu còn tồn tại. |
| Hủy thao tác nháp | Người dùng bỏ một yêu cầu chưa gửi hoặc chưa được ngân hàng tiếp nhận. | Không phát sinh nghĩa vụ mở tài khoản hoặc hoàn tiền nếu chưa có tiền thu. |
| Đóng tài khoản | Tài khoản đã kích hoạt; khách hàng yêu cầu chấm dứt quan hệ tài khoản. | Phải kiểm tra số dư, giao dịch chờ, phí, lãi, phong tỏa và nghĩa vụ trước khi đóng. |
| Phong tỏa tài khoản | Tài khoản đã tồn tại nhưng bị hạn chế theo yêu cầu hoặc quyết định có thẩm quyền. | Tài khoản vẫn tồn tại; chỉ các thao tác nằm trong phạm vi phong tỏa bị hạn chế. |

Không chuyển yêu cầu rút trước kích hoạt thành lệnh đóng tài khoản để né việc xác định mốc kích hoạt. Ngược lại, nếu tài khoản đã kích hoạt, ngân hàng không được ghi nhận “rút yêu cầu” để bỏ qua số dư và giao dịch đã phát sinh.

## 7. Ngoại lệ và cách xử lý

| Tình huống | Quy tắc xử lý |
|---|---|
| Yêu cầu rút đến khi hồ sơ đang chờ phê duyệt | Tiếp nhận, xác thực người yêu cầu và tạm dừng bước phê duyệt/kích hoạt theo phạm vi cho phép; không tiếp tục mở khi yêu cầu hợp lệ đang chờ quyết định. |
| Yêu cầu rút đến đồng thời với lệnh kích hoạt | Xác định thứ tự nghiệp vụ theo mốc được ghi nhận tại nguồn có thẩm quyền. Nếu rút được chấp nhận trước kích hoạt, dừng kích hoạt; nếu kích hoạt đã hoàn tất trước khi yêu cầu rút được chấp nhận, chuyển sang quy trình đóng tài khoản. |
| Tài khoản đã kích hoạt nhưng kênh hiển thị chờ kích hoạt | Đối chiếu trạng thái vận hành; không xử lý dựa trên màn hình cũ. Nếu đã kích hoạt, áp dụng quy trình đóng tài khoản. |
| Một trong các đồng chủ yêu cầu rút | Kiểm tra điều khoản về quyền rút và sự đồng thuận của các bên; không mặc định một đồng chủ có quyền đơn phương rút hồ sơ. |
| Người đại diện doanh nghiệp đã thay đổi | Kiểm tra thời điểm hiệu lực của thay đổi và thẩm quyền của người yêu cầu; nếu hồ sơ đại diện chưa rõ, tạm dừng quyết định. |
| Người nộp tiền khác người đề nghị mở tài khoản | Xác minh quyền nhận lại tiền và nguồn tiền; không hoàn tự động cho người đề nghị hoặc người nộp khi chưa đủ căn cứ. |
| Tiền đầu vào đang chờ quyết toán | Giữ trạng thái khoản tiền chờ; tra soát với nguồn gửi trước khi hoàn hoặc xác nhận không nhận được. |
| Đã phát hành thẻ hoặc đăng ký dịch vụ phụ | Hủy/thu hồi yêu cầu phát hành hoặc dịch vụ chưa kích hoạt; nếu đã phát sinh phí hoặc đã bàn giao vật phẩm, xử lý theo điều kiện riêng. |
| Yêu cầu rút không đủ xác thực | Từ chối yêu cầu rút, ghi nhận lý do và tiếp tục giữ hồ sơ theo trạng thái trước đó nếu không có căn cứ dừng khác. |
| Phát hiện dấu hiệu gian lận hoặc yêu cầu từ cơ quan có thẩm quyền | Chuyển xử lý theo quy trình kiểm soát tương ứng; không hoàn tiền hoặc tiết lộ thông tin trái với hạn chế đang áp dụng. |
| Rút yêu cầu đã được chấp nhận nhưng tiền hoàn chưa hoàn tất | Giữ trạng thái hồ sơ đã rút và trạng thái hoàn tiền đang chờ; theo dõi nghĩa vụ đến khi hoàn tất, không mở lại hồ sơ tự động. |

### Xử lý khi kết quả chưa rõ

Nếu ngân hàng đã nhận yêu cầu rút nhưng hệ thống chưa trả kết quả cuối cùng, hồ sơ phải ở trạng thái “đang xử lý rút yêu cầu” hoặc “chờ xác minh”. Kênh giao dịch cần tra cứu theo mã tham chiếu gốc. Không tạo một yêu cầu mở mới hoặc một lệnh hoàn tiền mới với mã khác chỉ vì chưa nhận được phản hồi.

Khi kiểm tra được kết quả, cần xác định riêng ba câu hỏi: yêu cầu rút đã được chấp nhận chưa; tài khoản đã kích hoạt chưa; tiền đã được hoàn/đang được giữ ở đâu. Ba trạng thái này có thể khác nhau và phải được thông báo chính xác cho khách hàng.

## 8. Tác động đến quyền phê duyệt và hồ sơ khách hàng

Rút yêu cầu không làm thay đổi lịch sử KYC hoặc xóa hồ sơ khách hàng. Ngân hàng vẫn cần lưu các chứng từ đã tiếp nhận, kết quả xác minh, lý do rút, quyết định, chứng từ thu/hoàn tiền và lịch sử xử lý theo thời hạn lưu trữ áp dụng. Quyền truy cập hồ sơ sau khi rút phải phù hợp mục đích tra soát, tuân thủ và lưu trữ.

Thẩm quyền chấp nhận rút có thể phụ thuộc vào:

- Giá trị tiền đã nhận và số tiền cần hoàn.
- Tình trạng hồ sơ KYC và cảnh báo tuân thủ.
- Tài khoản đã được cấp số, đã tạo bản ghi hay đã kích hoạt.
- Loại khách hàng, sản phẩm và kênh mở.
- Có đồng chủ, người đại diện, người giám hộ hoặc bên thứ ba nộp tiền hay không.
- Có khoản phí đã thu, khoản hoàn ngoại lệ hoặc yêu cầu từ bộ phận kiểm soát hay không.

Nếu yêu cầu rút chỉ là ý chí của khách hàng và chưa có tiền, thường có thể xử lý theo thẩm quyền vận hành thông thường. Nếu có tiền phải hoàn, phí ngoại lệ, tranh chấp chủ thể hoặc dấu hiệu tuân thủ, cần chuyển cấp có thẩm quyền tương ứng. Không sử dụng việc khách hàng rút hồ sơ để tự động xóa cảnh báo hoặc bỏ qua yêu cầu rà soát đang tồn tại.

## 9. Tải cao, độ trễ và tính đúng của trạng thái

Khi nhiều kênh cùng xử lý hồ sơ mở tài khoản, ngân hàng cần xác định mục tiêu độ trễ cho tiếp nhận yêu cầu rút, xác thực, tra trạng thái kích hoạt, dừng bước mở và hoàn tiền. Theo dõi p95/p99 riêng cho từng chặng giúp nhận diện việc chậm xác nhận hoặc chậm hoàn. Thời gian phản hồi cho khách hàng phải phân biệt với thời gian thực tế để ngân hàng và hệ thống thanh toán hoàn tất hoàn tiền.

Các yêu cầu nghiệp vụ cần bảo đảm:

- Một yêu cầu rút có cùng mã tham chiếu khi được gửi lại chỉ được ghi nhận một lần; lần gửi lại trả về trạng thái và kết quả đã có, không tạo hai lần hoàn tiền hoặc hai lần đóng hồ sơ.
- Hai yêu cầu mở tài khoản độc lập của cùng một khách hàng vẫn là hai hồ sơ riêng. Việc rút một hồ sơ không tự động rút hồ sơ còn lại nếu khách hàng không yêu cầu và điều kiện không quy định như vậy.
- Khi yêu cầu rút hợp lệ đã được ghi nhận trước kích hoạt, không được kích hoạt tài khoản do một lệnh xử lý cũ đến muộn.
- Nếu kích hoạt đã hoàn tất trước khi yêu cầu rút được chấp nhận, phải chuyển sang quy trình đóng tài khoản và đối soát số dư/giao dịch; không ghi nhận rút trước kích hoạt.
- Việc hoàn tiền phải được kiểm soát để không hoàn vượt số tiền đã nhận hoặc hoàn nhiều lần. Nhiều yêu cầu hoàn đồng thời phải cùng xét số tiền còn phải hoàn.
- Trạng thái hồ sơ, trạng thái tài khoản và trạng thái hoàn tiền phải độc lập nhưng liên kết cùng mã hồ sơ. Không hiển thị hoàn tất toàn bộ khi nghĩa vụ hoàn tiền vẫn đang chờ.
- Nếu có tiền mặt hoặc lệnh chuyển tiền đang chờ, số tiền đó không được tính là đã hoàn cho đến khi chứng từ chi hoặc xác nhận thanh toán thành công.

Khi xảy ra timeout, cần giữ trạng thái chưa rõ và tra cứu yêu cầu rút, trạng thái tài khoản và bút toán hoàn theo mã gốc. Không thử lại bằng cách tạo yêu cầu mới với mã khác vì có thể gây kích hoạt ngoài ý muốn hoặc hoàn tiền hai lần.

## 10. Đối soát cuối ngày và kiểm soát tồn đọng

Cuối ngày, ngân hàng cần đối chiếu danh sách hồ sơ đã rút với trạng thái tài khoản, khoản tiền nhận, khoản tiền hoàn, phí và các dịch vụ phụ. Những điểm cần kiểm tra gồm:

- Hồ sơ đã rút không còn lệnh kích hoạt đang chờ hoặc dịch vụ phụ chưa được hủy/thu hồi.
- Không có tài khoản hoạt động được tạo từ hồ sơ đã rút trước thời điểm kích hoạt.
- Mỗi khoản tiền nhận có một kết quả: hoàn, đang chờ hoàn, được xử lý theo căn cứ hợp lệ hoặc đang tra soát.
- Tổng số tiền hoàn không vượt số tiền thực nhận và không bị ghi nhận nhiều lần.
- Phí đã thu, miễn, giảm hoặc hoàn có đúng phiên bản biểu phí và căn cứ.
- Khoản tiền đầu vào chưa rõ kết quả được theo dõi theo mã giao dịch gốc, đồng tiền và ngân hàng gửi.
- Các hồ sơ rút không thành công do thiếu thẩm quyền hoặc đã kích hoạt được chuyển đúng quy trình, không bị đóng nhầm.

Các trường hợp sai lệch nên được phân loại thành: hồ sơ đã rút nhưng tài khoản vẫn kích hoạt; tài khoản đã kích hoạt trước khi rút; tiền đã nhận nhưng chưa hoàn; hoàn tiền trùng; phí thu sai; dịch vụ phụ chưa hủy; hoặc hồ sơ đã kết thúc nhưng còn lệnh xử lý. Mỗi sai lệch phải có đơn vị xử lý, người phụ trách, thời hạn và kết quả khắc phục.

## 11. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Khách hàng rút hồ sơ khi đang xác minh, chưa có tài khoản | Hồ sơ chuyển sang đã rút sau khi xác thực thẩm quyền; không phát sinh tài khoản hoạt động. |
| Khách hàng rút khi hồ sơ chờ kích hoạt | Kích hoạt bị dừng nếu yêu cầu rút được chấp nhận trước mốc kích hoạt; hồ sơ lưu đầy đủ thời điểm và người quyết định. |
| Người liên hệ không có quyền đại diện yêu cầu rút | Yêu cầu bị từ chối; hồ sơ mở vẫn giữ trạng thái trước đó và có lý do từ chối. |
| Một đồng chủ yêu cầu rút hồ sơ | Ngân hàng kiểm tra điều kiện đồng thuận theo hồ sơ; không tự động rút nếu chưa đủ thẩm quyền. |
| Người đại diện doanh nghiệp yêu cầu rút | Quyền đại diện và hiệu lực văn bản được xác minh trước khi chấp nhận. |
| Tài khoản đã kích hoạt nhưng kênh hiển thị chờ | Không xử lý như rút yêu cầu; chuyển quy trình đóng tài khoản và kiểm tra số dư/giao dịch. |
| Đã nộp 1.000.000 VND vào tài khoản chờ mở | Hoàn đúng 1.000.000 VND cho chủ thể có quyền nhận; không tạo số dư trên tài khoản chưa kích hoạt. |
| Phí chỉ phát sinh khi kích hoạt nhưng hồ sơ bị rút trước kích hoạt | Không thu khoản phí vì sự kiện chưa xảy ra. |
| Phí xử lý hồ sơ đã phát sinh theo điều khoản | Xử lý hoàn/không hoàn đúng điều kiện đã công bố; lưu căn cứ và thông báo cho khách hàng. |
| Tiền đầu vào đang chờ quyết toán | Không xác nhận đã hoàn; tra soát với nguồn gửi và theo dõi đến kết quả cuối cùng. |
| Cùng một yêu cầu rút được gửi lại | Chỉ một quyết định rút và tối đa một lần hoàn cho mỗi khoản phải hoàn; trả lại trạng thái gốc. |
| Khách hàng có hai hồ sơ mở độc lập | Rút một hồ sơ không tự động đóng hồ sơ còn lại. |
| Yêu cầu rút đến đồng thời với lệnh kích hoạt | Kết quả dựa trên thứ tự nghiệp vụ được ghi nhận; nếu kích hoạt hoàn tất trước, chuyển quy trình đóng tài khoản. |
| Đối soát cuối ngày | Không có tài khoản hoạt động từ hồ sơ đã rút; tiền nhận, tiền hoàn, phí và dịch vụ phụ được đối chiếu đầy đủ, chênh lệch có người xử lý. |

Nghiệp vụ rút yêu cầu được xem là hoàn tất khi ngân hàng xác định đúng người có quyền rút, chứng minh tài khoản chưa kích hoạt tại mốc chấp nhận, dừng được các bước mở tiếp theo, xử lý đúng tiền và phí, thu hồi các yêu cầu phụ thuộc, thông báo kết quả và đối soát được toàn bộ nghĩa vụ còn lại. Nếu tài khoản đã kích hoạt hoặc tiền hoàn chưa hoàn tất, trạng thái phải phản ánh đúng bước còn tồn đọng để tránh nhầm lẫn giữa việc dừng hồ sơ và việc hoàn tất mọi nghĩa vụ tài chính.
