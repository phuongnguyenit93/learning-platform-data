# Kích hoạt một phần dịch vụ khi các điều kiện khác còn thiếu

Trong nghiệp vụ mở tài khoản, việc tạo hồ sơ khách hàng, cấp số tài khoản, ký thỏa thuận, kích hoạt tài khoản và cho phép từng dịch vụ hoạt động là các mốc khác nhau. Một khách hàng có thể đã được nhận diện và có mã CIF nhưng chưa đủ điều kiện mở tài khoản; tài khoản có thể đã được tạo nhưng chưa được phép ghi Nợ; một số dịch vụ có thể được kích hoạt trong khi dịch vụ khác vẫn chờ hồ sơ hoặc phê duyệt bổ sung.

Kích hoạt một phần chỉ có ý nghĩa khi ngân hàng xác định rõ dịch vụ nào được phép sử dụng, dịch vụ nào bị chặn, giao dịch nào được nhận và tiền được hạch toán ra sao. Đây là tập quyền có giới hạn gắn với khách hàng, tài khoản, sản phẩm, kênh và thời điểm hiệu lực. Không được hiểu “mở một phần” là bỏ qua điều kiện định danh bắt buộc hoặc cho phép khách hàng giao dịch trước khi có căn cứ pháp lý.

Khi xử lý trường hợp còn thiếu điều kiện, cần phân biệt:

- **Hồ sơ khách hàng đã tạo:** ngân hàng đã ghi nhận dữ liệu nhận diện và cấp mã CIF hoặc mã hồ sơ. Điều này chưa chứng minh khách hàng đã đủ điều kiện mở tài khoản.
- **Tài khoản đã được khởi tạo:** ngân hàng đã tạo mã tài khoản hoặc giữ trước số tài khoản theo quy trình. Tài khoản có thể chưa được kích hoạt để hạch toán giao dịch.
- **Tài khoản được phép hoạt động:** tài khoản đã đáp ứng điều kiện mở và có trạng thái cho phép thực hiện các nghiệp vụ được quy định.
- **Dịch vụ được kích hoạt:** một quyền cụ thể như tra cứu, nhận tiền, chuyển tiền, thẻ hoặc ngân hàng điện tử được bật khi điều kiện riêng của dịch vụ đã đạt.
- **Giao dịch được phép:** từng lệnh vẫn phải đáp ứng trạng thái tài khoản, số dư, hạn mức, quyền người dùng, kiểm soát rủi ro và điều kiện của kênh tại thời điểm xử lý.

Không phải mọi ngân hàng hoặc mọi sản phẩm đều có cùng trạng thái “kích hoạt một phần”. Tên trạng thái có thể khác nhau; điều bắt buộc là quy tắc nghiệp vụ và giới hạn quyền phải rõ ràng, có căn cứ, có thời hạn và truy vết được.

## 1. Khi nào có thể kích hoạt một phần

Ngân hàng chỉ xem xét kích hoạt một phần khi các điều kiện bắt buộc để mở quan hệ hoặc cung cấp dịch vụ cụ thể đã được đáp ứng, còn thiếu sót nằm ở một dịch vụ khác hoặc một tiện ích có thể tách biệt. Mỗi điều kiện phải được phân loại thành:

| Nhóm điều kiện | Ví dụ | Cách xử lý |
|---|---|---|
| Điều kiện bắt buộc để xác lập quan hệ | Xác minh danh tính theo quy định, căn cứ đại diện hợp lệ, chấp thuận điều khoản cần thiết. | Chưa đạt thì không được coi quan hệ/tài khoản đã đủ điều kiện hoạt động. Không dùng kích hoạt một phần để bỏ qua. |
| Điều kiện riêng của dịch vụ | Đăng ký thẻ, xác nhận địa chỉ nhận thẻ, mẫu chữ ký, hồ sơ người dùng ngân hàng điện tử, đăng ký người thụ hưởng. | Chỉ dịch vụ liên quan bị chờ; các dịch vụ khác có thể hoạt động nếu độc lập và đủ điều kiện. |
| Điều kiện bổ sung theo rủi ro | Làm rõ nguồn tiền, bổ sung thông tin hoạt động, xác minh chủ sở hữu hưởng lợi hoặc kết quả rà soát tăng cường. | Áp dụng giới hạn theo quyết định và quy định; không tự suy ra có thể cho phép ghi Nợ hoặc ghi Có. |
| Điều kiện vận hành | Chưa phát hành thẻ vật lý, chưa giao thiết bị xác thực, chưa hoàn tất liên kết kênh. | Có thể cung cấp dịch vụ khác đã đủ điều kiện; không bật kênh đang thiếu điều kiện. |
| Điều kiện hợp đồng hoặc phê duyệt sản phẩm | Chưa hoàn tất phê duyệt hạn mức thấu chi, chưa ký phụ lục tín dụng, chưa có tài sản bảo đảm hợp lệ. | Không kích hoạt hạn mức hoặc dịch vụ phụ thuộc; tài khoản thanh toán cơ sở có thể hoạt động theo thỏa thuận riêng. |

Ví dụ, khách hàng cá nhân đã hoàn tất định danh và mở tài khoản thanh toán, nhưng chưa đăng ký thẻ ghi nợ. Ngân hàng có thể cho phép giao dịch tại quầy hoặc qua kênh ngân hàng điện tử nếu các điều kiện của những dịch vụ đó đã đạt; thẻ vẫn ở trạng thái chưa phát hành hoặc chưa kích hoạt. Ngược lại, nếu danh tính chưa được xác minh theo yêu cầu bắt buộc, ngân hàng không được coi việc cấp số tài khoản hoặc nhận hồ sơ là căn cứ để mở quyền giao dịch.

## 2. Tách trạng thái khách hàng, tài khoản và dịch vụ

Một khách hàng có thể có nhiều tài khoản và mỗi tài khoản có nhiều dịch vụ. Trạng thái tổng thể không nên làm mất trạng thái chi tiết của từng đối tượng.

| Đối tượng | Trạng thái tham khảo | Ý nghĩa nghiệp vụ |
|---|---|---|
| Hồ sơ khách hàng/CIF | Nháp, chờ xác minh, đã xác minh, cần bổ sung, bị từ chối, cần rà soát. | Cho biết dữ liệu định danh và đánh giá khách hàng đã đạt đến đâu. |
| Hồ sơ mở tài khoản | Đang lập, chờ phê duyệt, được duyệt, bị từ chối, hết hiệu lực. | Cho biết đề nghị mở tài khoản đã đáp ứng điều kiện và thẩm quyền hay chưa. |
| Tài khoản | Đã giữ số, chờ kích hoạt, hoạt động, hạn chế, tạm khóa, phong tỏa, đóng. | Cho biết tài khoản có thể ghi sổ và chịu các hạn chế nào. |
| Dịch vụ | Chưa đăng ký, chờ điều kiện, chờ kích hoạt, hoạt động, tạm dừng, hết hiệu lực, hủy. | Cho biết quyền cụ thể như thẻ, chuyển tiền, nhận tiền hoặc ngân hàng điện tử có được sử dụng không. |
| Người dùng/kênh | Chưa đăng ký, chờ xác thực, hoạt động, bị khóa, thu hồi quyền. | Cho biết cá nhân hoặc thiết bị nào có thể khởi tạo và duyệt lệnh trên tài khoản. |
| Giao dịch | Đã tiếp nhận, đang kiểm tra, chờ phê duyệt, đã giữ tiền, đã hạch toán, chờ quyết toán, hoàn tất, từ chối, chưa rõ kết quả. | Cho biết một nghĩa vụ cụ thể đang ở mốc nào và đã tác động đến tiền ra sao. |

Tài khoản ở trạng thái hoạt động không đồng nghĩa tất cả dịch vụ đều hoạt động. Dịch vụ chuyển tiền có thể chưa được kích hoạt trong khi khách hàng vẫn xem được số dư. Một tài khoản bị hạn chế ghi Nợ vẫn có thể được phép nhận ghi Có nếu quyết định và quy định cho phép. Trạng thái dịch vụ không được dùng để ghi đè trạng thái phong tỏa hoặc hạn chế pháp lý ở cấp tài khoản.

## 3. Điều kiện mở tài khoản theo nhóm khách hàng

### 3.1. Cá nhân trong nước

Hồ sơ cần xác minh danh tính, thông tin liên hệ và các dữ liệu bắt buộc theo sản phẩm/kênh. Ngân hàng phải xác định khách hàng là chủ tài khoản, người được ủy quyền hay người đại diện cho chủ thể khác. Khi các điều kiện mở tài khoản đã đạt, tài khoản có thể được kích hoạt theo thỏa thuận; thẻ, ngân hàng điện tử, chuyển tiền hạn mức cao hoặc tiện ích khác vẫn cần đáp ứng điều kiện riêng.

Nếu thiếu thông tin chỉ phục vụ một tiện ích phụ trợ, có thể giữ tiện ích đó ở trạng thái chờ. Nếu thiếu bằng chứng định danh bắt buộc, khách hàng chưa đủ điều kiện để được cấp quyền hoạt động mà pháp luật hoặc chính sách yêu cầu phải xác minh trước.

### 3.2. Người nước ngoài và người không cư trú

Ngân hàng cần xác định giấy tờ định danh được chấp nhận, tình trạng cư trú, thời hạn lưu trú và điều kiện sản phẩm áp dụng. Một số dịch vụ hoặc loại giao dịch có thể yêu cầu thông tin bổ sung về địa chỉ, mục đích sử dụng hoặc điều kiện cư trú. Không mặc định có thể kích hoạt mọi dịch vụ chỉ vì đã nhận hộ chiếu; phải căn cứ vào hồ sơ hợp lệ và điều kiện của từng sản phẩm.

Nếu tài khoản được mở hợp lệ nhưng dịch vụ chuyển tiền quốc tế đang chờ chứng từ mục đích hoặc điều kiện riêng, ngân hàng phải khóa đúng phạm vi giao dịch đó. Không nên chặn hoặc cho phép các dịch vụ khác theo suy đoán; phải đối chiếu với quy định và quyết định phê duyệt.

### 3.3. Người chưa thành niên hoặc người có đại diện

Hồ sơ phải xác định cả chủ thể đứng tên và người đại diện hợp pháp, căn cứ đại diện, phạm vi quyền và thời hạn. Ngân hàng chỉ bật dịch vụ mà người đại diện hoặc khách hàng được phép sử dụng theo hồ sơ và quy định. Thẻ, chuyển tiền trực tuyến, rút tiền hoặc thay đổi thông tin có thể có điều kiện riêng.

Khi khách hàng đạt độ tuổi hoặc điều kiện pháp lý làm thay đổi quyền tự giao dịch, ngân hàng cần cập nhật quyền và phương thức xác thực trước khi cho phép thực hiện các giao dịch tương ứng. Không tự động duy trì quyền đại diện đã hết hiệu lực.

### 3.4. Tổ chức và doanh nghiệp

Hồ sơ tổ chức cần xác minh tư cách pháp lý, người đại diện, người được ủy quyền, người ký và chủ sở hữu hưởng lợi theo yêu cầu. Ngân hàng phải lưu quy tắc chữ ký, hạn mức phê duyệt và phạm vi giao dịch. Có thể kích hoạt tài khoản thanh toán cơ sở sau khi các điều kiện bắt buộc đạt, trong khi ngân hàng điện tử doanh nghiệp, chi lương hàng loạt, quản lý dòng tiền, bảo lãnh hoặc hạn mức tín dụng chờ hồ sơ/phê duyệt riêng.

Một doanh nghiệp có thể cho phép kế toán lập lệnh nhưng cần hai người duyệt. Nếu chưa đăng ký đủ người ký hoặc chưa hoàn tất xác thực người dùng, không được bật chức năng duyệt lệnh cho tài khoản. Tài khoản được tạo không đồng nghĩa người lập hoặc người duyệt đã có quyền.

### 3.5. Tài khoản đồng chủ sở hữu

Phải xác minh từng chủ tài khoản và ghi nhận cách thức vận hành: một người được giao dịch hay cần chữ ký của nhiều người. Nếu một chủ tài khoản chưa hoàn tất hồ sơ hoặc có căn cứ hạn chế quyền, ngân hàng phải áp dụng đúng điều khoản đồng sở hữu. Không mặc định chủ tài khoản đã hoàn tất hồ sơ có thể tự mình rút hoặc chuyển toàn bộ tiền.

## 4. Ma trận kích hoạt dịch vụ và điều kiện còn thiếu

Ngân hàng cần định nghĩa rõ từng dịch vụ, điều kiện bắt buộc, giới hạn và cách xử lý khi thiếu điều kiện. Bảng sau là khung nghiệp vụ tham khảo; quyết định cuối cùng phải theo pháp luật, hợp đồng và chính sách sản phẩm có hiệu lực.

| Dịch vụ/quyền | Điều kiện cần xem xét | Khi điều kiện riêng chưa đạt |
|---|---|---|
| Tra cứu thông tin tài khoản | Quan hệ đã được xác lập, người dùng/kênh được xác thực và có quyền xem. | Có thể chỉ cho xem thông tin ở phạm vi được phép; ẩn dữ liệu nhạy cảm nếu quy định yêu cầu. |
| Nhận tiền ghi Có | Tài khoản được phép nhận tiền; thông tin tài khoản hợp lệ; không có lệnh cấm ghi Có. | Từ chối, hoàn trả hoặc đưa vào quy trình chờ xử lý theo quy định; không tự ghi Có vào tài khoản không đủ điều kiện. |
| Nộp tiền mặt | Tài khoản và giao dịch nộp tiền đáp ứng yêu cầu; người nộp và nguồn tiền được kiểm tra khi cần. | Có thể yêu cầu bổ sung thông tin hoặc xử lý theo quy trình tiền chờ; không hứa số tiền đã khả dụng nếu chưa ghi sổ. |
| Ghi Nợ/chuyển tiền | Tài khoản cho phép ghi Nợ, KYC và quyền người gửi đạt, đủ số dư/hạn mức, lệnh hợp lệ. | Chặn ghi Nợ hoặc giới hạn loại giao dịch; không tạo bút toán ghi Nợ khi điều kiện chưa đạt. |
| Chuyển tiền hạn mức cao/quốc tế | Hồ sơ nguồn tiền, mục đích, cư trú, người thụ hưởng và phê duyệt bổ sung nếu cần. | Giữ quyền giao dịch thuộc phạm vi đó; các giao dịch khác chỉ tiếp tục nếu được phép độc lập. |
| Thẻ ghi nợ | Đăng ký thẻ, chủ thẻ, địa chỉ giao nhận, phương thức xác thực và điều kiện phát hành. | Tài khoản có thể hoạt động nhưng thẻ ở trạng thái chưa phát hành/chưa kích hoạt; không cho phép giao dịch thẻ. |
| Ngân hàng điện tử cá nhân | Đăng ký dịch vụ, xác thực thiết bị, số điện thoại hoặc phương thức bảo mật theo chính sách. | Có thể chưa cấp quyền giao dịch trực tuyến; không dùng quyền xem để mặc nhiên bật quyền chuyển tiền. |
| Ngân hàng điện tử doanh nghiệp | Danh sách người dùng, vai trò, ma trận lập/duyệt, chữ ký và hạn mức. | Chỉ bật vai trò đã đủ điều kiện; chặn lập hoặc duyệt nếu thiếu quyền cần thiết. |
| Tiền gửi có kỳ hạn | Thỏa thuận tiền gửi, chủ sở hữu, kỳ hạn, lãi suất và chỉ thị trích tiền hợp lệ. | Không tạo khoản tiền gửi có kỳ hạn khi chưa có thỏa thuận hoặc nguồn tiền hợp lệ; tài khoản thanh toán cơ sở có thể hoạt động riêng. |
| Thấu chi/hạn mức tín dụng | Hợp đồng, phê duyệt hạn mức, điều kiện giải ngân và tài sản bảo đảm nếu có. | Không cộng hạn mức vào số dư khả dụng và không cho phép sử dụng khi chưa có hiệu lực. |
| Giải ngân khoản vay | Hợp đồng tín dụng, điều kiện giải ngân, người nhận và chứng từ mục đích. | Không giải ngân; không tạo dư nợ chỉ vì hồ sơ tài khoản đã mở. |
| Lệnh định kỳ/ghi nợ tự động | Ủy quyền trích nợ, người thụ hưởng, lịch và điều kiện dịch vụ. | Không lập lịch trích tiền khi chưa có ủy quyền hợp lệ. |

Ma trận phải phân biệt quyền đọc và quyền giao dịch; ghi Có và ghi Nợ; giao dịch tại quầy và giao dịch qua kênh số; giao dịch một lần và giao dịch định kỳ; quyền lập lệnh và quyền phê duyệt. Cùng một khách hàng có thể được phép xem số dư nhưng không được chuyển tiền, hoặc được nhận tiền nhưng không được ghi Nợ trong một thời hạn nhất định.

## 5. Quy trình kích hoạt một phần

### 5.1. Tiếp nhận và kiểm tra điều kiện bắt buộc

Ngân hàng ghi nhận đề nghị mở tài khoản, nhóm khách hàng, sản phẩm, kênh mở và danh mục dịch vụ khách hàng yêu cầu. Hồ sơ phải xác định rõ các tài liệu đã nhận, tài liệu đã xác minh, tài liệu còn thiếu và điều kiện không thể bỏ qua.

Trước khi quyết định kích hoạt một phần, ngân hàng xác định:

1. Khách hàng đã được nhận diện và xác minh đến mức pháp luật yêu cầu cho việc mở quan hệ hay chưa.
2. Người yêu cầu mở tài khoản có quyền đại diện và ký thỏa thuận hay không.
3. Điều khoản tài khoản và dịch vụ cơ sở đã được chấp thuận hợp lệ chưa.
4. Có cảnh báo, hạn chế hoặc quyết định pháp lý nào ảnh hưởng đến việc mở hoặc sử dụng tài khoản không.
5. Dịch vụ nào đã đáp ứng điều kiện độc lập và dịch vụ nào còn thiếu.

Nếu điều kiện bắt buộc chưa đạt, hồ sơ ở trạng thái chờ bổ sung hoặc từ chối theo quy trình; không tạo quyền giao dịch chỉ để hoàn tất chỉ tiêu mở tài khoản.

### 5.2. Phê duyệt phạm vi kích hoạt

Quyết định kích hoạt một phần cần chỉ rõ dịch vụ được bật, dịch vụ bị giữ, giới hạn giao dịch, kênh được phép, ngày bắt đầu và điều kiện hết hiệu lực. Người phê duyệt phải có thẩm quyền theo sản phẩm và mức rủi ro. Nếu việc hạn chế liên quan đến yêu cầu pháp lý hoặc rủi ro đặc biệt, phải có phê duyệt đúng cấp theo chính sách.

Không dùng ghi chú tự do như “mở tạm”, “cho dùng trước” mà không có phạm vi. Quyết định phải nêu rõ tài khoản được phép ghi Có hay ghi Nợ, có được nộp tiền hay không, có được chuyển tiền ra hay không, có được sử dụng tại quầy hay kênh số và hạn mức cụ thể nếu có.

### 5.3. Tạo tài khoản và cấu hình quyền

Sau khi phê duyệt, ngân hàng tạo hoặc kích hoạt tài khoản theo trạng thái được duyệt, liên kết CIF, sản phẩm, chủ tài khoản và hồ sơ quyền. Các dịch vụ độc lập được bật theo ma trận; dịch vụ chưa đủ điều kiện vẫn ở trạng thái chờ hoặc bị khóa. Tài khoản phải hiển thị trạng thái tổng thể và lý do hạn chế để nhân viên không hiểu nhầm.

### 5.4. Thông báo cho khách hàng

Thông báo cần nêu tài khoản đã được mở ở trạng thái nào, dịch vụ nào dùng được, dịch vụ nào chưa dùng được, tài liệu còn thiếu, cách bổ sung và thời hạn nếu có. Cần giải thích rõ việc có số tài khoản không đồng nghĩa mọi dịch vụ đã hoạt động.

Nếu tài khoản có thể nhận tiền nhưng chưa được phép chuyển tiền ra, thông báo phải nói rõ điều kiện và cách xử lý khoản tiền nhận vào. Nếu tài khoản chưa được phép nhận tiền, không quảng bá số tài khoản như một tài khoản có thể sử dụng để nhận thanh toán.

## 6. Tác động đến số dư, tiền nộp ban đầu và khoản tiền đến

Kích hoạt một phần có thể xảy ra trước hoặc sau khi khách hàng nộp tiền. Cần phân biệt số dư kế toán với số dư khả dụng và trạng thái của khoản tiền.

| Tình huống | Số dư sổ cái | Số dư khả dụng | Quy tắc cần kiểm soát |
|---|---|---|---|
| Chỉ giữ trước số tài khoản, chưa mở tài khoản hạch toán | Không phát sinh số dư tài khoản khách hàng. | Không có số dư khả dụng. | Không coi số tài khoản dự kiến là tài khoản đã nhận tiền. |
| Tài khoản đã hoạt động, chưa có tiền | Bằng 0 hoặc số dư hiện có. | Theo số dư và hạn mức thực tế. | Dịch vụ có thể hoạt động nhưng giao dịch ghi Nợ phải kiểm tra số dư. |
| Nộp tiền và hạch toán thành công | Tăng theo bút toán ghi Có. | Tăng nếu khoản tiền không bị giữ hoặc hạn chế. | Lưu chứng từ nộp tiền và thời điểm tiền khả dụng. |
| Được phép nhận tiền nhưng khoản tiền đang chờ xác minh | Chỉ tăng khi đã ghi Có theo quy tắc. | Có thể thấp hơn số dư sổ cái nếu khoản tiền bị giữ. | Thể hiện rõ tiền đang chờ, lý do và điều kiện giải phóng. |
| Tài khoản không được phép nhận tiền | Không tự ghi Có vào tài khoản. | Không tăng. | Từ chối/hoàn trả hoặc xử lý vào tài khoản chờ theo quy định và có dấu vết. |
| Tài khoản được nhận tiền nhưng bị hạn chế ghi Nợ | Tăng khi ghi Có hợp lệ. | Không được dùng để chuyển ra nếu hạn chế áp dụng. | Số dư vẫn phải chính xác; không để khách hàng dùng kênh khác vượt hạn chế. |
| Tài khoản có khoản giữ cho giao dịch đang chờ | Số dư sổ cái không giảm chỉ vì giữ tiền. | Giảm theo khoản giữ chưa được hạch toán. | Không trừ khoản giữ lần hai khi giao dịch chuyển sang ghi Nợ. |

Nếu ngân hàng cho phép một khoản tiền đến tài khoản đang bị hạn chế, phải có căn cứ cho phép nhận và quy tắc sử dụng tiền đó. Không được tự ý đưa tiền vào tài khoản trung gian hoặc phong tỏa chỉ vì hồ sơ còn thiếu nếu quy trình và căn cứ không cho phép. Khi không thể ghi Có vào tài khoản, phải áp dụng quy trình trả lại hoặc tài khoản chờ đã được phê duyệt, lưu người gửi, số tiền, thời điểm, lý do và hướng xử lý.

### 6.1. Số dư khả dụng

Với tài khoản thanh toán, số dư khả dụng thường được xác định từ số dư sổ cái sau khi trừ các khoản giữ và nghĩa vụ ghi Nợ chưa hạch toán, cộng phần hạn mức được phép sử dụng. Mỗi nghĩa vụ chỉ được trừ một lần. Khoản ghi Có đang chờ chỉ được cộng vào số dư khả dụng khi sản phẩm và chính sách cho phép sử dụng trước khi hoàn tất.

Khi một dịch vụ chưa được kích hoạt, không được cộng hạn mức hoặc quyền sử dụng dự kiến vào số dư khả dụng. Ví dụ, hồ sơ thấu chi đang chờ phê duyệt thì số dư khả dụng không được cộng hạn mức dự kiến; nếu sau đó được phê duyệt và hợp đồng có hiệu lực, hạn mức mới được đưa vào phép tính theo ngày hiệu lực.

### 6.2. Phí mở tài khoản và phí dịch vụ

Phí mở, phí duy trì hoặc phí tiện ích phải căn cứ biểu phí, thỏa thuận và sự kiện dịch vụ thực tế. Nếu thẻ hoặc ngân hàng điện tử chưa được kích hoạt, không tự động thu phí của dịch vụ đó trừ khi điều khoản và quy định cho phép thu tại thời điểm đăng ký hoặc phát hành. Nếu đã thu trước nhưng dịch vụ không được cung cấp và khách hàng hủy hợp lệ, xử lý hoàn phí theo chính sách, đồng thời điều chỉnh chứng từ nếu cần.

## 7. Tác động đến quyền phê duyệt và hạn mức

Kích hoạt một phần phải được áp dụng cùng ma trận quyền. Tài khoản có thể hoạt động nhưng một người dùng chưa có quyền; một dịch vụ có thể được bật nhưng hạn mức giao dịch vẫn bằng 0 cho đến khi có phê duyệt.

Đối với tài khoản cá nhân, cần kiểm tra người đứng tên, người đại diện, phương thức xác thực và giới hạn theo kênh. Đối với tổ chức, cần kiểm tra người lập lệnh, người duyệt, số lượng chữ ký, hạn mức từng người và điều kiện đồng kiểm soát. Việc xác minh KYC của một người không tự động cấp quyền duyệt giao dịch.

Hạn mức phải phân biệt:

- Hạn mức được đề nghị, hạn mức đã phê duyệt và hạn mức đã có hiệu lực.
- Hạn mức theo tài khoản, khách hàng, kênh, người dùng và loại giao dịch.
- Hạn mức đã sử dụng, khoản đang giữ và phần còn khả dụng.
- Hạn mức tạm thời, hạn mức có thời hạn và hạn mức bị tạm ngừng.

Khi hồ sơ bổ sung được chấp nhận, ngân hàng chỉ nâng quyền hoặc hạn mức từ thời điểm phê duyệt có hiệu lực. Không áp dụng ngược cho giao dịch trước đó nếu không có căn cứ. Khi điều kiện hết hạn hoặc bị thu hồi, phải giảm hoặc dừng quyền tương ứng; các giao dịch đã hạch toán vẫn giữ nguyên lịch sử.

## 8. Thay đổi trạng thái và kết thúc kích hoạt một phần

Một hồ sơ kích hoạt một phần cần có điều kiện kết thúc. Các tình huống thường gặp:

| Sự kiện | Hành động nghiệp vụ |
|---|---|
| Khách hàng bổ sung đủ hồ sơ | Xác minh tài liệu mới, phê duyệt nếu cần, cập nhật trạng thái hồ sơ và chỉ bật dịch vụ đủ điều kiện. |
| Khách hàng không bổ sung trong thời hạn | Nhắc bổ sung, hết hiệu lực yêu cầu hoặc chuyển trạng thái theo chính sách; không tự mở rộng quyền. |
| Tài liệu mới không hợp lệ | Giữ hạn chế, nêu rõ lý do, yêu cầu bằng chứng thay thế hoặc từ chối theo thẩm quyền. |
| Phát sinh cảnh báo hoặc quyết định hạn chế | Đánh giá phạm vi, áp dụng hạn chế đúng tài khoản/dịch vụ/chiều giao dịch và lưu căn cứ. |
| Thay đổi người đại diện hoặc người ký | Xác minh căn cứ mới, cập nhật ma trận quyền và thời điểm hiệu lực. |
| Khách hàng yêu cầu đóng tài khoản | Kiểm tra số dư, khoản giữ, phí, giao dịch chờ, nghĩa vụ tín dụng và điều kiện đóng; xử lý theo quy trình tất toán. |
| Dịch vụ được kích hoạt đầy đủ | Xác nhận điều kiện cuối cùng, bật quyền tương ứng và thông báo phạm vi mới cho khách hàng. |

Không chuyển trạng thái “một phần” sang “đầy đủ” chỉ vì đã hết thời gian chờ. Chỉ cập nhật khi điều kiện đã đạt và có bằng chứng. Nếu không đạt, tài khoản hoặc dịch vụ tiếp tục bị giới hạn, bị từ chối hoặc được đóng theo quy trình.

## 9. Ngoại lệ trong quá trình kích hoạt

### 9.1. Đã tạo tài khoản nhưng chưa xác minh xong

Nếu ngân hàng chỉ cấp mã hồ sơ hoặc giữ số tài khoản trước khi xác minh, trạng thái phải phản ánh tài khoản chưa hoạt động. Không cho phép khách hàng hiểu nhầm có thể nhận và chuyển tiền. Nếu đã phát sinh tiền do quy trình đặc thù, xử lý theo trạng thái tiền chờ và quy định áp dụng; không tự hạch toán như tài khoản hoạt động.

### 9.2. Chỉ một dịch vụ bị thiếu điều kiện

Ví dụ, tài khoản thanh toán đã đủ điều kiện nhưng hồ sơ phát hành thẻ chưa hoàn tất. Ngân hàng có thể giữ thẻ ở trạng thái chờ, trong khi các dịch vụ khác đã được duyệt vẫn hoạt động. Khi bật thẻ sau này, cần xác minh chủ thẻ, giao nhận và phương thức kích hoạt theo chính sách.

### 9.3. Tài khoản nhận tiền nhưng không được ghi Nợ

Nếu được phép nhận tiền nhưng bị hạn chế ghi Nợ, khoản tiền ghi Có phải được hạch toán đúng và số dư khả dụng phải phản ánh hạn chế. Không được để khách hàng chuyển tiền qua kênh khác, rút tiền tại quầy hoặc dùng thẻ để vượt giới hạn. Nếu tiền đến trong khi tài khoản không được phép nhận, áp dụng quy trình từ chối/hoàn trả hoặc chờ xử lý được phê duyệt.

### 9.4. Lệnh đang chờ khi quyền thay đổi

Nếu quyền dịch vụ bị thu hồi trong lúc lệnh đang chờ, ngân hàng phải xác định lệnh đã được tiếp nhận, phê duyệt, giữ tiền, hạch toán hay gửi thanh toán. Lệnh chưa hạch toán có thể bị dừng theo quy định; lệnh đã hạch toán không được xóa hoặc tự đánh dấu thất bại. Với lệnh liên ngân hàng chưa rõ kết quả, tiếp tục tra cứu mã tham chiếu và đối soát trước khi hoàn tiền.

### 9.5. Gửi lại cùng yêu cầu mở tài khoản

Khi kênh gửi lại cùng yêu cầu do timeout, ngân hàng phải tra cứu bằng mã yêu cầu hoặc khóa nhận diện và trả lại cùng hồ sơ/tài khoản đã tạo. Không tạo thêm CIF, tài khoản, khoản phí mở tài khoản hoặc quyền dịch vụ cho cùng một yêu cầu. Nếu cùng khóa nhưng dữ liệu định danh hoặc sản phẩm khác, yêu cầu phải được xử lý như xung đột để làm rõ; không âm thầm ghi đè hồ sơ cũ.

### 9.6. Hai yêu cầu mở tài khoản hợp lệ

Một khách hàng có thể chủ động yêu cầu hai tài khoản khác nhau, ví dụ tài khoản thanh toán VND và tài khoản ngoại tệ, nếu sản phẩm cho phép. Hai yêu cầu có mã riêng và mục đích riêng không được gộp thành một chỉ vì cùng CIF. Mỗi tài khoản phải có điều kiện, thỏa thuận, trạng thái và phí riêng; số dư không được trộn lẫn giữa các tài khoản.

## 10. Đối soát hồ sơ, quyền và giao dịch

Đối soát sau khi kích hoạt một phần cần bảo đảm ba lớp thông tin nhất quán:

| Lớp đối chiếu | Dữ liệu cần khớp |
|---|---|
| Hồ sơ và quyết định | CIF, hồ sơ mở tài khoản, tài liệu còn thiếu, người phê duyệt, dịch vụ được bật/tắt, giới hạn và thời điểm hiệu lực. |
| Tài khoản và quyền dịch vụ | Trạng thái tài khoản, quyền ghi Nợ/ghi Có, kênh, thẻ, người dùng, hạn mức và trạng thái khóa. |
| Giao dịch và sổ sách | Mã lệnh, mã giao dịch, trạng thái, khoản giữ, bút toán, số dư sổ cái/khả dụng và kết quả thanh toán. |

Các sai lệch thường gặp:

- Hồ sơ ghi dịch vụ đang chờ nhưng kênh đã cho phép giao dịch: khóa quyền sai phạm vi và kiểm tra giao dịch đã phát sinh.
- Hồ sơ ghi đã kích hoạt nhưng tài khoản vẫn bị chặn: xác định điều kiện còn thiếu hoặc lỗi cập nhật, không tự ý mở quyền ngoài thẩm quyền.
- Tài khoản bị hạn chế ghi Nợ nhưng một kênh khác vẫn chuyển tiền được: kiểm tra phạm vi áp dụng của hạn chế trên mọi kênh.
- Tài khoản được phép nhận tiền nhưng khoản tiền đến chưa được ghi nhận: đối chiếu thông điệp thanh toán, tài khoản nhận và quy trình tiền chờ.
- Phí đã thu dù dịch vụ chưa được cung cấp: kiểm tra điều khoản, sự kiện tính phí, hoàn phí và chứng từ.
- Lệnh đã hạch toán nhưng trạng thái giao dịch còn chờ: đối chiếu sổ phụ, sổ cái và hệ thống thanh toán; không ghi Nợ lần nữa.

Mỗi sai lệch cần mã hồ sơ hoặc mã giao dịch, thời điểm, nguyên nhân, số tiền ảnh hưởng, dịch vụ liên quan, người phụ trách và bước xử lý. Không đóng ngoại lệ chỉ bằng cách sửa nhãn trạng thái mà không xác định tác động đến tiền và quyền.

## 11. Yêu cầu khi tải mở tài khoản và giao dịch cao

Khi có chiến dịch mở tài khoản hàng loạt, ngân hàng có thể đồng thời tiếp nhận hồ sơ, xác minh, tạo tài khoản, kích hoạt dịch vụ và xử lý khoản nộp ban đầu. Tải cao không được làm sai trạng thái hoặc cấp quyền vượt điều kiện.

**Độ trễ:** cần đo riêng thời gian tiếp nhận hồ sơ, tra cứu trạng thái, hoàn tất tạo tài khoản và kích hoạt từng dịch vụ. Có thể đặt mục tiêu tham khảo cho tra cứu trạng thái tài khoản/dịch vụ là p95 trong 2 giây và p99 trong 5 giây ở tải thiết kế. Thời gian xác minh thủ công và phê duyệt cần SLA riêng. Ngưỡng chính thức phải được chốt theo loại kênh, sản phẩm và năng lực vận hành.

**Tính đúng của số dư:** nhiều giao dịch nộp tiền, chuyển tiền hoặc thu phí đồng thời trên cùng tài khoản phải được kiểm tra theo số dư và hạn mức tại thời điểm ghi nhận. Không để hai lệnh cùng đọc số dư cũ rồi cùng ghi Nợ vượt khả năng chi trả. Khoản giữ và nghĩa vụ đang chờ chỉ được tính một lần; khi chuyển sang hạch toán phải giải phóng/chuyển đổi đồng thời.

**Tính đúng của quyền:** trạng thái dịch vụ và quyền người dùng phải có thời điểm hiệu lực rõ. Không để một kênh cũ tiếp tục cho phép giao dịch sau khi quyền bị thu hồi; cũng không bật quyền mới trước khi hồ sơ và phê duyệt đạt. Nếu nhiều yêu cầu cập nhật cùng lúc, phải giữ lịch sử và không ghi đè quyết định mới bằng dữ liệu cũ.

**Giao dịch chưa rõ kết quả:** nếu kênh timeout sau khi gửi yêu cầu mở tài khoản hoặc giao dịch đầu tiên, phải tra cứu cùng mã yêu cầu. Không tạo tài khoản thứ hai hoặc ghi Nợ/nộp tiền lần nữa chỉ vì chưa nhận được phản hồi. Sau khi hệ thống phục hồi, đối chiếu hồ sơ, quyền dịch vụ, giao dịch, khoản giữ, bút toán và thông điệp thanh toán để xử lý các bản ghi chưa khớp.

## 12. Ví dụ xuyên suốt: mở tài khoản thanh toán và chờ kích hoạt thẻ

Khách hàng cá nhân A hoàn tất hồ sơ định danh và đề nghị mở tài khoản thanh toán VND, đồng thời đăng ký thẻ ghi nợ. Ngân hàng xác minh đủ điều kiện mở tài khoản, nhưng thông tin giao nhận thẻ chưa được xác nhận.

1. **Tạo CIF:** ngân hàng ghi nhận hồ sơ A, kiểm tra không trùng và hoàn tất xác minh danh tính.
2. **Mở tài khoản:** A chấp thuận điều khoản tài khoản; ngân hàng cấp số tài khoản và chuyển trạng thái tài khoản sang hoạt động theo quy định.
3. **Kích hoạt dịch vụ cơ sở:** quyền tra cứu và giao dịch tại quầy được bật nếu điều kiện tương ứng đã đạt. Nếu A đăng ký ngân hàng điện tử, quyền này chỉ bật sau khi hoàn tất xác thực kênh.
4. **Thẻ đang chờ:** thẻ ghi nợ ở trạng thái chờ xác nhận địa chỉ giao nhận; A chưa thể sử dụng thẻ. Trạng thái thẻ không làm tài khoản thanh toán mất hiệu lực.
5. **Nộp tiền ban đầu:** A nộp 10.000.000 đồng. Nếu giao dịch nộp tiền hợp lệ và được hạch toán, số dư sổ cái tăng 10.000.000 đồng. Số dư khả dụng bằng số dư sổ cái trừ khoản giữ hoặc hạn chế áp dụng.
6. **Hoàn tất hồ sơ thẻ:** A xác nhận địa chỉ và phương thức nhận thẻ; ngân hàng kiểm tra, phát hành và kích hoạt thẻ theo quy trình. Quyền thẻ có thời điểm hiệu lực riêng.
7. **Đối soát:** ngân hàng kiểm tra CIF, tài khoản, trạng thái dịch vụ, phí nếu có, bút toán nộp tiền và trạng thái thẻ. Không thu phí thường niên hoặc phí phát hành trước thời điểm được quy định trong thỏa thuận/biểu phí.

Nếu A gửi lại yêu cầu mở tài khoản vì kênh timeout sau bước 2, ngân hàng trả về cùng số tài khoản và trạng thái đã tạo, không tạo CIF hoặc tài khoản thứ hai. Nếu A chủ động đề nghị mở thêm tài khoản ngoại tệ bằng một yêu cầu mới, đó là sản phẩm riêng cần được kiểm tra điều kiện và thỏa thuận riêng.

## 13. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| AO-010-01 | Khách hàng đã tạo CIF nhưng chưa đạt điều kiện định danh bắt buộc. | Hồ sơ ở trạng thái chờ/bị từ chối theo quy định; không cấp quyền tài khoản giao dịch trái điều kiện. |
| AO-010-02 | Khách hàng đủ điều kiện mở tài khoản nhưng chưa đủ điều kiện phát hành thẻ. | Tài khoản có thể hoạt động trong phạm vi được duyệt; thẻ vẫn chờ và không thể giao dịch. |
| AO-010-03 | Tài khoản được phép tra cứu nhưng chưa được phép chuyển tiền. | Khách hàng xem được thông tin được phép; mọi lệnh ghi Nợ bị chặn và không tạo bút toán ghi Nợ. |
| AO-010-04 | Tài khoản được phép nhận tiền nhưng bị hạn chế ghi Nợ. | Khoản ghi Có hợp lệ được xử lý theo quy định; số dư sổ cái và khả dụng phản ánh hạn chế; không thể chuyển ra qua kênh khác. |
| AO-010-05 | Tài khoản chưa được phép nhận tiền nhưng có khoản chuyển đến. | Thực hiện từ chối/hoàn trả hoặc quy trình tiền chờ được phê duyệt; không tự ghi Có vào tài khoản chưa đủ điều kiện. |
| AO-010-06 | Hồ sơ doanh nghiệp chưa hoàn tất người ký/người duyệt. | Không bật chức năng lập/duyệt vượt quyền; tài khoản chỉ sử dụng dịch vụ cơ sở đã đủ điều kiện. |
| AO-010-07 | Hạn mức thấu chi đang chờ phê duyệt. | Không cộng hạn mức dự kiến vào số dư khả dụng; chỉ áp dụng khi quyết định và hợp đồng có hiệu lực. |
| AO-010-08 | Khách hàng bổ sung đủ hồ sơ cho một dịch vụ. | Chỉ dịch vụ đó được chuyển sang hoạt động sau xác minh/phê duyệt; lưu thời điểm hiệu lực và người phê duyệt. |
| AO-010-09 | Khách hàng gửi lại cùng yêu cầu mở tài khoản sau timeout. | Trả về cùng mã hồ sơ/tài khoản; không tạo CIF, tài khoản, phí hoặc quyền trùng lặp. |
| AO-010-10 | Khách hàng chủ động mở hai tài khoản bằng hai yêu cầu riêng. | Mỗi tài khoản có mã, thỏa thuận, trạng thái, số dư và biểu phí riêng; không gộp chỉ vì cùng CIF. |
| AO-010-11 | Quyền người đại diện hoặc người ký bị thu hồi. | Chặn giao dịch mới sau thời điểm hiệu lực; giữ nguyên lịch sử và xử lý lệnh đang chờ theo trạng thái thực tế. |
| AO-010-12 | Tài khoản có khoản giữ và giao dịch đang chờ khi dịch vụ bị hạn chế. | Không làm mất khoản giữ, không ghi Nợ lần hai; số dư khả dụng và trạng thái giao dịch được cập nhật đúng. |
| AO-010-13 | Thu phí dịch vụ chưa được kích hoạt. | Chỉ thu nếu thỏa thuận và biểu phí cho phép tại thời điểm đó; nếu thu sai, hoàn phí và điều chỉnh chứng từ theo quy định. |
| AO-010-14 | Chạy tải mở tài khoản và giao dịch tại mức tải thiết kế. | Đạt SLA p95/p99 đã thống nhất; không tạo tài khoản trùng, cấp quyền sai hoặc làm sai số dư/hạn mức. |
| AO-010-15 | Đối soát cuối ngày có giao dịch chưa rõ kết quả. | Có mã tham chiếu, tuổi tồn đọng, trạng thái tiền, người phụ trách và bước xử lý; không tự kết luận thành công/thất bại. |

Khi nghiệm thu cần kiểm tra cả trạng thái hiển thị và tác động thực tế. Tài khoản có nhãn “hoạt động một phần” nhưng vẫn cho phép chuyển tiền qua một kênh khác là chưa đạt. Tương tự, hồ sơ đã đủ điều kiện nhưng tài khoản vẫn bị khóa sai phạm vi cũng là lỗi cần xử lý. Các phép thử phải bao gồm cả số dư sổ cái, số dư khả dụng, khoản giữ, hạn mức, quyền người dùng và bút toán.

## 14. Thuật ngữ nghiệp vụ

- **CIF:** hồ sơ khách hàng dùng để liên kết thông tin định danh và các quan hệ sản phẩm của khách hàng.
- **Tài khoản đã khởi tạo:** tài khoản đã được tạo mã hoặc giữ số nhưng chưa chắc đã có quyền hạch toán giao dịch.
- **Kích hoạt một phần:** cho phép một số dịch vụ đã đủ điều kiện hoạt động trong khi dịch vụ khác còn chờ hoặc bị hạn chế theo quyết định có căn cứ.
- **Quyền dịch vụ (entitlement):** phạm vi hành động mà khách hàng hoặc người dùng được phép thực hiện trên tài khoản/sản phẩm.
- **Hạn chế ghi Nợ:** giới hạn hoặc cấm các giao dịch làm giảm số dư tài khoản theo phạm vi quyết định.
- **Hạn chế ghi Có:** giới hạn hoặc cấm các giao dịch làm tăng số dư tài khoản theo phạm vi quyết định.
- **Khoản giữ (hold):** số tiền được dành riêng cho nghĩa vụ đang chờ, làm giảm số dư khả dụng nhưng chưa nhất thiết thay đổi số dư sổ cái.
- **Số dư khả dụng:** số tiền khách hàng có thể sử dụng sau khi xét khoản giữ, nghĩa vụ đang chờ và hạn mức được phép.

Điều kiện pháp lý, thành phần hồ sơ, giới hạn giao dịch và quyền được kích hoạt phải căn cứ quy định hiện hành, hợp đồng và chính sách của ngân hàng. Nguyên tắc xuyên suốt là chỉ bật dịch vụ khi điều kiện của dịch vụ đó đã đạt; nêu rõ giới hạn và thời điểm hiệu lực; bảo toàn số dư, hạn mức và bút toán; đồng thời tra cứu và đối soát giao dịch chưa rõ kết quả trước khi xác nhận với khách hàng.
