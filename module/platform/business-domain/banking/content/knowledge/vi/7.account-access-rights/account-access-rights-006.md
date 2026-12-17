# Thay đổi người đại diện khi có giao dịch đang chờ duyệt

Khi khách hàng tổ chức thay đổi người đại diện, ngân hàng phải xác định ai còn quyền lập lệnh, ký và phê duyệt giao dịch trên từng tài khoản. Việc thay đổi người đại diện có thể xảy ra đúng lúc một lệnh chuyển tiền, thanh toán hoặc giải ngân đang chờ duyệt. Nếu ngân hàng tiếp tục dùng quyền của người cũ sau khi quyền đó đã hết hiệu lực, giao dịch có thể được thực hiện sai thẩm quyền. Nếu ngân hàng khóa toàn bộ quyền mà không phân biệt giao dịch đã được chấp nhận hay chưa, giao dịch hợp lệ có thể bị treo hoặc bị hủy sai.

Người đại diện theo pháp luật của doanh nghiệp, người đại diện giao dịch với ngân hàng, người được ủy quyền ký tài khoản, người lập lệnh và người phê duyệt trên kênh ngân hàng số có thể là những cá nhân khác nhau. Thay đổi người đại diện theo pháp luật không tự động làm người mới có toàn bộ quyền trên tài khoản; ngân hàng phải kiểm tra hồ sơ pháp lý, nghị quyết/quyết định, văn bản ủy quyền và đăng ký thẩm quyền giao dịch tương ứng.

Bài học tập trung vào xử lý thay đổi người đại diện trong khi giao dịch đang chờ duyệt. Cần theo dõi thời điểm hiệu lực của quyền, trạng thái từng lệnh, số dư và khoản giữ chỗ, bút toán đã ghi sổ, hạn mức và dấu vết phê duyệt. Tên gọi, điều kiện hiệu lực và thủ tục thay đổi phải tuân theo pháp luật áp dụng, điều lệ khách hàng, hợp đồng tài khoản và quy định ngân hàng tại thời điểm xử lý.

## 1. Phân biệt các vai trò và phạm vi thẩm quyền

Không thể dùng một trường “người đại diện” để thay thế mọi vai trò vận hành tài khoản. Ngân hàng cần lưu riêng từng vai trò, căn cứ và phạm vi quyền:

| Vai trò | Chức năng | Hồ sơ/căn cứ cần kiểm tra |
|---|---|---|
| Người đại diện theo pháp luật | Đại diện doanh nghiệp trong phạm vi pháp luật, điều lệ và hồ sơ pháp lý | Đăng ký doanh nghiệp, điều lệ, quyết định bổ nhiệm/miễn nhiệm, giấy tờ định danh |
| Người đại diện giao dịch với ngân hàng | Là đầu mối thực hiện các thủ tục và giao dịch được khách hàng giao | Hồ sơ mở tài khoản, văn bản chỉ định, ủy quyền và phạm vi giao dịch |
| Người được ủy quyền ký | Ký lệnh, hồ sơ hoặc chứng từ trong phạm vi và thời hạn ủy quyền | Văn bản ủy quyền, mẫu chữ ký, thời hạn, điều kiện ủy quyền lại |
| Người lập lệnh (maker) | Tạo yêu cầu chuyển tiền, thanh toán, giải ngân hoặc yêu cầu dịch vụ | Danh sách người dùng, quyền lập lệnh, hạn mức lập lệnh |
| Người phê duyệt/ký lệnh (checker/approver) | Xác nhận giao dịch theo ma trận thẩm quyền, hạn mức và quy tắc đồng ký | Nghị quyết, ma trận ký, cấu hình phê duyệt, mẫu chữ ký/xác thực |
| Người quản trị người dùng | Tạo, khóa hoặc thay đổi người dùng kênh số trong phạm vi được giao | Văn bản chỉ định, quyền quản trị và nhật ký thao tác |
| Chủ sở hữu hưởng lợi | Cá nhân cuối cùng sở hữu hoặc kiểm soát khách hàng theo tiêu chí áp dụng | Hồ sơ sở hữu và kiểm soát; không mặc nhiên có quyền giao dịch |

Một người có thể đồng thời giữ nhiều vai trò, nhưng ngân hàng phải xác minh từng vai trò riêng. Ví dụ, bà A là người đại diện theo pháp luật mới của Công ty X nhưng nghị quyết của công ty chỉ định ông B và bà C là hai người ký tài khoản theo nguyên tắc hai chữ ký. Bà A không tự động được duyệt lệnh chuyển tiền cho đến khi khách hàng hoàn tất việc chỉ định, ngân hàng xác minh và cập nhật quyền ký phù hợp.

Ngược lại, một người đại diện theo pháp luật cũ có thể không còn là người đại diện nhưng vẫn có quyền lập lệnh hoặc ký theo một văn bản ủy quyền riêng còn hiệu lực, nếu văn bản đó hợp pháp, không bị thu hồi và điều khoản ngân hàng cho phép. Vì vậy, khi nhận thông báo thay đổi, cần rà soát cả quyền phát sinh từ tư cách đại diện và quyền phát sinh từ ủy quyền/mandate riêng.

## 2. Hồ sơ thay đổi và căn cứ xác định quyền

### 2.1. Hồ sơ pháp lý và hồ sơ giao dịch tài khoản

Tùy loại hình tổ chức và quy định áp dụng, bộ hồ sơ cần kiểm tra có thể gồm:

- Giấy chứng nhận đăng ký doanh nghiệp hoặc trích lục đăng ký mới nhất thể hiện người đại diện.
- Điều lệ hiện hành, nghị quyết của hội đồng thành viên/hội đồng quản trị/chủ sở hữu hoặc quyết định của cơ quan có thẩm quyền trong doanh nghiệp.
- Quyết định miễn nhiệm người cũ, bổ nhiệm người mới và ngày có hiệu lực.
- Giấy tờ định danh và thông tin xác minh của người đại diện mới.
- Văn bản ủy quyền giao dịch với ngân hàng, danh sách người ký, quy tắc một người ký/hai người ký và giới hạn từng người.
- Mẫu chữ ký, chứng thư số, phương thức xác thực, thông tin liên hệ và đăng ký người dùng ngân hàng số.
- Các phụ lục tài khoản, hợp đồng tín dụng, bảo lãnh, dịch vụ thu hộ/chi hộ hoặc thỏa thuận khác có quy định riêng về người có thẩm quyền.

Không phải mọi trường hợp đều cần tất cả tài liệu trên. Cần căn cứ loại hình pháp lý, điều lệ, hợp đồng và quy định ngân hàng để xác định tài liệu bắt buộc. Tài liệu phải còn hiệu lực, đúng chủ thể ban hành và thống nhất với dữ liệu đăng ký chính thức.

### 2.2. Xác định thời điểm quyền thay đổi

Khi xử lý hồ sơ, cần phân biệt ít nhất bốn mốc:

1. **Ngày quyết định nội bộ có hiệu lực:** ngày doanh nghiệp ghi nhận việc miễn nhiệm/bổ nhiệm theo nghị quyết hoặc quyết định.
2. **Ngày thay đổi có hiệu lực theo pháp luật/đăng ký:** thời điểm tư cách đại diện được xác lập hoặc thay đổi theo quy định áp dụng.
3. **Ngày ngân hàng nhận và xác minh hồ sơ:** thời điểm ngân hàng có đủ bằng chứng tin cậy để xử lý thay đổi.
4. **Ngày/giờ ngân hàng cập nhật quyền giao dịch:** thời điểm cấu hình quyền mới có hiệu lực trên tài khoản và các kênh.

Các mốc có thể khác nhau. Không tự chọn ngày ngân hàng nhận hồ sơ làm ngày hiệu lực pháp lý, cũng không mặc định ngày trên nghị quyết luôn là thời điểm mọi quyền tại ngân hàng bị thu hồi. Cần xác định điều khoản thông báo, yêu cầu cập nhật và quy định pháp luật/hợp đồng. Hồ sơ phải lưu căn cứ kết luận mốc hiệu lực dùng để quyết định giao dịch.

Nếu tài liệu cho thấy người cũ đã bị miễn nhiệm có hiệu lực trước khi giao dịch được phê duyệt cuối cùng, ngân hàng phải đánh giá lại quyền của người đó. Nếu hồ sơ chưa rõ ngày hiệu lực hoặc có mâu thuẫn giữa đăng ký, nghị quyết và ủy quyền, giao dịch cần được giữ ở trạng thái chờ xác minh theo quy trình; không suy đoán có lợi cho một bên.

### 2.3. Thu hồi quyền cũ và cấp quyền mới

Việc thay đổi người đại diện thường kéo theo một hoặc nhiều thao tác nghiệp vụ:

- Thu hồi hoặc kết thúc quyền đại diện/ủy quyền cũ theo căn cứ.
- Khóa người dùng hoặc chứng thư xác thực cũ nếu không còn được phép sử dụng.
- Cập nhật người đại diện mới và xác minh định danh.
- Nhận chỉ định người ký tài khoản và ma trận phê duyệt mới.
- Xác định quyền của các cá nhân còn lại có tiếp tục hiệu lực hay không.
- Cập nhật hạn mức theo người dùng, tài khoản, kênh, loại giao dịch và nguyên tắc đồng ký.
- Thông báo trạng thái cập nhật cho khách hàng và lưu dấu vết phê duyệt.

Không xóa lịch sử quyền cũ. Cần lưu người nào có quyền gì, theo tài liệu nào, từ ngày nào đến ngày nào, ai thu hồi/cấp mới và thời điểm hệ thống áp dụng. Lịch sử này là căn cứ để xác minh tính hợp lệ của giao dịch phát sinh trước, trong và sau thời điểm thay đổi.

## 3. Phân biệt thay đổi người đại diện với thay đổi quyền ký tài khoản

Tư cách người đại diện theo pháp luật và mandate trên tài khoản là hai lớp thẩm quyền liên quan nhưng không đồng nhất. Một doanh nghiệp có thể đăng ký một người đại diện theo pháp luật nhưng giao cho nhiều người ký tài khoản; cũng có thể quy định giao dịch vượt một ngưỡng phải có hai người ký hoặc cần phê duyệt ở cấp khác.

| Tình huống | Cách xử lý nghiệp vụ |
|---|---|
| Chỉ thay người đại diện theo pháp luật, mandate ngân hàng vẫn còn hiệu lực và không phụ thuộc người cũ | Cập nhật hồ sơ pháp lý/KYC; giữ quyền của người ký khác nếu căn cứ còn hiệu lực |
| Người cũ vừa là đại diện pháp luật vừa là người ký tài khoản | Xác định thời điểm thu hồi quyền ký; cập nhật danh sách người ký theo hồ sơ mới |
| Người mới là đại diện pháp luật nhưng chưa được chỉ định ký tài khoản | Xác minh tư cách đại diện; yêu cầu hồ sơ chỉ định/đăng ký mandate trước khi cấp quyền giao dịch |
| Nghị quyết thay đổi cả người đại diện và ma trận ký | Cập nhật đồng thời các quyền bị thay đổi, kiểm tra số lượng chữ ký và hạn mức mới |
| Một trong nhiều người ký bị thay đổi | Tính lại điều kiện đủ chữ ký; không mặc định mọi người ký còn lại mất quyền |
| Chỉ thay quản trị viên ngân hàng số | Cập nhật quyền quản trị người dùng; không tự động thay người đại diện hoặc người ký pháp lý |

Ví dụ, tài khoản yêu cầu hai chữ ký trong ba người được đăng ký. Một người bị miễn nhiệm, hai người còn lại vẫn có thể đáp ứng điều kiện hai chữ ký nếu mandate còn hiệu lực và không có quy định khác. Nếu chỉ còn một người có quyền, giao dịch cần chờ cập nhật người ký mới hoặc xử lý theo phương án được khách hàng và ngân hàng phê duyệt.

## 4. Phân loại giao dịch theo trạng thái khi có thay đổi người đại diện

Điểm quyết định là giao dịch đã đạt đến trạng thái nào và thẩm quyền của người tham gia được kiểm tra ở thời điểm nào. Không nên coi tất cả giao dịch “đang chờ” là giống nhau.

| Trạng thái giao dịch | Ý nghĩa | Xử lý khi quyền người đại diện thay đổi |
|---|---|---|
| Nháp/chưa gửi | Khách hàng mới tạo nội dung, ngân hàng chưa tiếp nhận chỉ thị | Người dùng không còn quyền không được gửi; lệnh cần được người có quyền tiếp tục hoặc tạo lại |
| Đã gửi, chờ kiểm tra ban đầu | Ngân hàng tiếp nhận nhưng chưa đủ điều kiện chấp nhận | Kiểm tra lại người gửi, chữ ký và mandate theo mốc hiệu lực; yêu cầu bổ sung hoặc từ chối nếu không hợp lệ |
| Chờ phê duyệt thứ nhất | Đã có người lập hoặc một chữ ký, còn thiếu bước phê duyệt | Không dùng chữ ký của người đã bị thu hồi quyền sau thời điểm hiệu lực; chuyển bước chờ cho người có quyền nếu quy tắc cho phép |
| Đã có một phần chữ ký/phê duyệt | Một số người đã duyệt nhưng chưa đủ số lượng hoặc cấp | Đánh giá hiệu lực từng chữ ký; chữ ký hợp lệ trước đó chỉ được giữ nếu quy định cho phép và giao dịch không phải lập lại |
| Đủ phê duyệt, chờ ngân hàng chấp nhận cuối | Đã đủ bước nội bộ nhưng ngân hàng chưa chấp nhận/giải phóng lệnh | Kiểm tra điều kiện thẩm quyền cuối cùng, hạn mức, trạng thái tài khoản và lệnh hạn chế trước khi chấp nhận |
| Đã được ngân hàng chấp nhận/đã ghi sổ | Giao dịch đã có hiệu lực nghiệp vụ theo quy tắc sản phẩm; có thể đã ghi Nợ/Có | Tiếp tục xử lý/settlement theo quy tắc; thay đổi người đại diện không tự đảo bút toán đã ghi |
| Đang quyết toán/đã gửi đối tác | Lệnh đã rời ngân hàng hoặc đang chờ kết quả bên ngoài | Tra cứu theo mã gốc; chỉ dừng/thu hồi nếu tuyến thanh toán và quy định cho phép |
| Timeout/chưa rõ kết quả | Chưa xác định lệnh đã được chấp nhận hoặc hoàn tất hay chưa | Giữ trạng thái chờ xác minh; đối chiếu sổ cái, giữ chỗ và hệ thống thanh toán trước khi gửi lại hoặc hoàn tiền |

Ngân hàng cần xác định điểm “chấp nhận cuối cùng” theo từng sản phẩm. Với một số kênh, việc đủ chữ ký khách hàng chưa đồng nghĩa ngân hàng đã chấp nhận lệnh; với kênh khác, lệnh có thể được ghi nhận và giữ chỗ ngay khi tiếp nhận. Điều khoản và quy trình phải nói rõ mốc nào quyết định hiệu lực giao dịch và mốc nào quyết định quyền của người ký.

## 5. Quy tắc xử lý giao dịch đang chờ duyệt

### 5.1. Người cũ đã lập lệnh, chưa có phê duyệt

Nếu người lập lệnh đã bị thu hồi quyền trước khi lệnh được ngân hàng chấp nhận, ngân hàng phải xác định mandate có yêu cầu người lập phải còn quyền tại thời điểm tiếp nhận hay không. Nếu có, lệnh không được tiếp tục như một chỉ thị hợp lệ chỉ vì nó đã nằm trong hàng đợi. Khách hàng cần người có thẩm quyền lập lại hoặc xác nhận lại theo quy trình.

Nếu người lập vẫn còn quyền tạo lệnh nhưng không còn quyền đại diện/ký, giao dịch có thể được chuyển sang bước phê duyệt bởi người có quyền, với điều kiện quy tắc sản phẩm cho phép và nội dung lệnh chưa thay đổi. Hồ sơ phải giữ người lập ban đầu, người phê duyệt mới, căn cứ và thời điểm.

### 5.2. Người cũ đã phê duyệt một phần

Với quy tắc hai chữ ký hoặc nhiều cấp duyệt, cần đánh giá từng chữ ký theo thời điểm thực hiện và phạm vi quyền. Nếu chữ ký của người cũ được thực hiện khi quyền còn hiệu lực, có thể được giữ lại nếu điều khoản và quy trình cho phép. Nếu chữ ký được tạo sau thời điểm quyền đã bị thu hồi, chữ ký đó không được tính để đủ điều kiện phê duyệt.

Nếu việc thay đổi người đại diện đồng thời làm thay đổi toàn bộ mandate hoặc nghị quyết cũ bị thay thế, ngân hàng có thể yêu cầu hủy trạng thái phê duyệt một phần và lấy lại chữ ký theo cơ chế mới. Không được tự suy luận rằng chữ ký cũ luôn còn hiệu lực hoặc luôn mất hiệu lực; phải căn cứ hồ sơ và quy tắc ký.

### 5.3. Đã đủ chữ ký nhưng chưa được ngân hàng chấp nhận cuối

Đây là điểm kiểm soát quan trọng. Dù giao dịch đã đủ số chữ ký theo dữ liệu trước đó, ngân hàng vẫn cần xác định quyền có còn hiệu lực tại thời điểm chấp nhận cuối hay không, đặc biệt nếu ngân hàng đã nhận thông báo thay đổi hợp lệ hoặc có lệnh hạn chế tài khoản.

Nếu quyền của người ký bị thu hồi trước mốc chấp nhận cuối theo quy định áp dụng, lệnh phải được đưa về trạng thái cần xác minh, yêu cầu phê duyệt lại hoặc từ chối. Nếu quyền còn hiệu lực và mọi điều kiện đã được đáp ứng trước mốc đó, giao dịch có thể tiếp tục theo quy tắc sản phẩm.

### 5.4. Giao dịch đã được chấp nhận và ghi sổ

Khi lệnh đã được ngân hàng chấp nhận và ghi Nợ/Có theo đúng thẩm quyền tại thời điểm hiệu lực, việc thay đổi người đại diện sau đó không tự làm giao dịch mất hiệu lực. Ngân hàng tiếp tục xử lý quyết toán, trừ khi có căn cứ pháp lý hoặc yêu cầu hợp lệ khác buộc phải dừng, thu hồi hoặc phong tỏa.

Nếu cần đảo hoặc hoàn trả, phải thực hiện nghiệp vụ đảo/hoàn trả theo quy trình và liên kết với giao dịch gốc. Không xóa bút toán cũ hoặc tự ghi Có lại tài khoản chỉ vì doanh nghiệp thay người đại diện.

### 5.5. Giao dịch đang timeout

Timeout có nghĩa là ngân hàng chưa nhận được kết quả xác nhận trong thời hạn chờ; nó không chứng minh lệnh thất bại. Cần truy vấn mã giao dịch gốc, kiểm tra nhật ký phê duyệt, bút toán, khoản giữ chỗ, hàng đợi thanh toán và phản hồi của ngân hàng/đối tác. Không tạo một lệnh mới để thử lại trước khi xác định trạng thái lệnh cũ.

## 6. Tác động đến số dư, khoản giữ chỗ và bút toán

### 6.1. Thay đổi người đại diện không tự tạo bút toán

Việc cập nhật người đại diện, thu hồi chữ ký hoặc cấp quyền mới là thay đổi hồ sơ và thẩm quyền. Tự thân sự kiện này không ghi Nợ/Có tài khoản, không làm thay đổi số dư sổ cái và không chuyển quyền sở hữu số tiền của pháp nhân sang người đại diện mới.

Ví dụ, Công ty X có số dư sổ cái 500.000.000 VND. Khi ngân hàng cập nhật người đại diện từ ông A sang bà B, số dư sổ cái vẫn là 500.000.000 VND. Nếu không có giao dịch tài chính hoặc lệnh phong tỏa riêng, số dư khả dụng cũng không tự thay đổi.

### 6.2. Giao dịch đang chờ có khoản giữ chỗ

Giả sử Công ty X lập lệnh chuyển 80.000.000 VND. Hệ thống đã giữ chỗ 80.000.000 VND nhưng lệnh đang chờ chữ ký thứ hai. Số dư sổ cái là 500.000.000 VND, số dư khả dụng còn 420.000.000 VND trước các hạn chế khác.

Khi người đại diện thay đổi:

- Không tạo thêm khoản giữ chỗ chỉ vì lệnh được chuyển cho người phê duyệt mới.
- Không giải tỏa khoản giữ chỗ khi chưa xác định lệnh bị hủy/từ chối hoặc đã được tiếp tục.
- Nếu lệnh được phê duyệt hợp lệ và thực hiện, tất toán khoản giữ chỗ và ghi Nợ theo quy trình; không làm giảm số dư khả dụng hai lần.
- Nếu lệnh bị hủy/từ chối, giải tỏa đúng khoản giữ chỗ liên kết với lệnh gốc.
- Nếu kết quả chưa rõ, giữ trạng thái chờ xác minh và đối chiếu trước khi giải tỏa hoặc ghi Nợ lại.

### 6.3. Bút toán khi lệnh được thực hiện

Khi lệnh chuyển 80.000.000 VND được chấp nhận và hạch toán, bút toán tổng quát có thể là:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 80.000.000 | |
| Phải trả thanh toán/clearing | | 80.000.000 |

Nếu có phí, phí được hạch toán riêng hoặc theo cấu trúc bút toán của ngân hàng. Tên tài khoản cụ thể phụ thuộc sơ đồ kế toán. Việc thay đổi người đại diện không làm thay đổi số tiền chuyển, phí hoặc tài khoản đối ứng.

### 6.4. Nếu giao dịch đã ghi Nợ trước khi có thay đổi

Nếu lệnh đã được ghi Nợ hợp lệ, tài khoản có thể còn số dư thấp hơn dù quyền người đại diện đã thay đổi sau đó. Ngân hàng cần tiếp tục theo dõi trạng thái thanh toán. Nếu lệnh bị trả lại, khoản hoàn trả được ghi Có theo thông điệp và quy trình đối soát, liên kết với lệnh gốc. Không lấy ngày cập nhật người đại diện làm căn cứ hoàn tiền.

## 7. Hạn mức và ma trận phê duyệt sau thay đổi

Thay đổi người đại diện có thể làm thay đổi người được ký hoặc người được phép phê duyệt, nhưng không tự động thay đổi mọi hạn mức của tài khoản. Ngân hàng phải rà soát riêng:

- Hạn mức giao dịch theo tài khoản, theo người dùng và theo kênh.
- Hạn mức lập lệnh và hạn mức phê duyệt.
- Ngưỡng yêu cầu một chữ ký, hai chữ ký hoặc cấp phê duyệt bổ sung.
- Hạn mức ngày, hạn mức từng giao dịch, hạn mức cộng dồn và loại tiền.
- Danh sách người thụ hưởng được phép, giao dịch theo mẫu và hạn mức ngoại lệ.
- Hạn mức giải ngân, rút vốn, trả nợ hoặc sử dụng hạn mức tín dụng.

Nếu người cũ có hạn mức cá nhân 100 triệu đồng và người mới được khách hàng đề nghị hạn mức 300 triệu đồng, ngân hàng không được tự nâng lên 300 triệu đồng chỉ từ việc bổ nhiệm. Phải có hồ sơ chỉ định, căn cứ sản phẩm và phê duyệt đúng thẩm quyền. Trong thời gian chờ cập nhật, áp dụng quy tắc hiện hành hoặc hạn chế cần thiết theo quy trình đã được phê duyệt.

Với giao dịch đã lập trước khi thay đổi nhưng chờ duyệt sau đó, cần xác định hạn mức nào áp dụng: hạn mức của tài khoản, hạn mức của người lập, hạn mức của người duyệt tại thời điểm phê duyệt và hạn mức hiệu lực tại thời điểm ngân hàng chấp nhận. Một giao dịch chỉ được thực hiện nếu đáp ứng đồng thời các điều kiện bắt buộc. Không dùng hạn mức mới để hợp thức hóa chữ ký cũ không còn thẩm quyền.

## 8. Phân biệt gửi lại một lệnh với hai lệnh hợp lệ

Khi ứng dụng chậm hoặc không hiển thị kết quả, khách hàng có thể gửi lại lệnh chuyển tiền. Ngân hàng phải phân biệt việc gửi lại cùng một chỉ thị với việc khách hàng chủ động tạo hai lệnh độc lập.

**Gửi lại cùng lệnh:** cùng mã yêu cầu/mã lệnh gốc, cùng nội dung nghiệp vụ và cùng một lần khách hàng xác nhận. Lần gửi lại chỉ nhằm lấy lại kết quả hoặc tiếp tục xử lý lệnh cũ. Hệ thống không được tạo thêm một khoản giữ chỗ, ghi Nợ, phí hoặc lệnh thanh toán mới.

**Hai lệnh hợp lệ:** khách hàng xác nhận hai chỉ thị độc lập, mỗi chỉ thị có mã riêng và được phê duyệt theo mandate còn hiệu lực. Nếu cả hai đáp ứng điều kiện số dư, hạn mức và thẩm quyền, cả hai có thể làm giảm số dư tài khoản. Việc cùng số tiền và cùng người thụ hưởng không đủ để kết luận là trùng.

| Dấu hiệu | Gửi lại cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Mã yêu cầu | Cùng mã gốc | Hai mã riêng |
| Xác nhận của khách hàng | Một chỉ thị được gửi lại | Hai chỉ thị độc lập |
| Phê duyệt | Kế thừa/truy vấn trạng thái theo quy tắc lệnh gốc; không tự tạo chữ ký mới | Mỗi lệnh phải đủ chữ ký/phê duyệt riêng |
| Giữ chỗ và ghi Nợ | Chỉ một lần cho lệnh gốc | Mỗi lệnh một lần nếu được thực hiện |
| Xử lý khi thay đổi người đại diện | Tiếp tục rà soát đúng lệnh gốc và thẩm quyền từng bước | Rà soát độc lập từng lệnh và người phê duyệt |

Nếu lệnh đầu đang chờ duyệt hoặc timeout, việc người đại diện thay đổi không phải lý do để gửi một lệnh chuyển tiền mới. Cần truy vấn mã gốc, xác minh quyền của người lập/người duyệt và trạng thái ghi sổ. Nếu giao dịch đầu không còn hiệu lực và khách hàng muốn chuyển lại, lệnh mới phải có chỉ thị và mã định danh riêng.

## 9. Tình huống nghiệp vụ minh họa

### Tình huống: Thay đổi người đại diện khi lệnh chuyển tiền đang chờ chữ ký thứ hai

Công ty X có tài khoản thanh toán tại ngân hàng với số dư sổ cái 500.000.000 VND. Mandate hiện hành yêu cầu hai người ký cho giao dịch từ 50.000.000 VND trở lên. Ông A là người đại diện theo pháp luật và là một trong hai người ký; bà C là người ký thứ hai. Người lập lệnh là nhân viên D, được phép lập lệnh nhưng không được duyệt.

Lệnh chuyển 80.000.000 VND cho nhà cung cấp được D lập và ông A ký. Hệ thống đã giữ chỗ 80.000.000 VND; lệnh đang chờ chữ ký thứ hai của bà C. Sau đó ngân hàng nhận được hồ sơ hợp lệ cho thấy bà B thay ông A làm người đại diện, đồng thời nghị quyết mới thu hồi quyền ký tài khoản của ông A kể từ thời điểm được xác định trong hồ sơ. Bà B được đề nghị làm người ký thay nhưng ngân hàng chưa hoàn tất xác minh và cập nhật mandate.

Ngân hàng cần xử lý theo thứ tự:

1. Ghi nhận thời điểm nhận hồ sơ, kiểm tra tính hợp lệ và xác định mốc thu hồi quyền ký của ông A theo căn cứ áp dụng.
2. Đánh dấu lệnh 80.000.000 VND đang chờ rà soát thẩm quyền; không cho ông A tiếp tục ký sau mốc quyền đã bị thu hồi.
3. Giữ nguyên một khoản giữ chỗ 80.000.000 VND gắn với mã lệnh gốc trong khi xác minh; không tạo lệnh mới và không giữ chỗ lần hai.
4. Xác minh bà B, văn bản chỉ định người ký, mẫu chữ ký/xác thực và quy tắc hai chữ ký. Việc bà B là đại diện pháp luật chưa đủ nếu chưa được đăng ký làm người ký tài khoản theo thủ tục áp dụng.
5. Nếu mandate mới cho phép bà B và bà C ký, đồng thời quy tắc sản phẩm cho phép tiếp tục lệnh đã lập, ngân hàng chuyển bước phê duyệt còn thiếu cho người có thẩm quyền. Nếu thay đổi mandate làm vô hiệu toàn bộ chuỗi phê duyệt trước đó hoặc nội dung lệnh cần xác nhận lại, yêu cầu khách hàng lập/xác nhận lệnh mới theo quy trình; hủy lệnh cũ và giải tỏa khoản giữ chỗ đúng một lần.
6. Khi lệnh được phê duyệt hợp lệ và ngân hàng chấp nhận, hạch toán ghi Nợ 80.000.000 VND và tất toán khoản giữ chỗ. Nếu lệnh bị hủy/từ chối, giải tỏa giữ chỗ; số dư sổ cái vẫn giữ nguyên nếu chưa ghi Nợ.

Nếu ông A đã ký trước thời điểm thu hồi quyền nhưng lệnh vẫn chờ chữ ký thứ hai, hiệu lực của chữ ký đó phải được đánh giá theo mandate và quy tắc chuyển tiếp. Không tự động chấp nhận hoặc tự động xóa chữ ký chỉ dựa trên việc người đại diện đã thay đổi.

## 10. Ngoại lệ cần kiểm soát

### 10.1. Hồ sơ thay đổi không thống nhất

Nếu đăng ký doanh nghiệp, nghị quyết và văn bản ủy quyền ghi ngày khác nhau hoặc có nội dung mâu thuẫn, ngân hàng yêu cầu làm rõ và chuyển cấp pháp chế/nghiệp vụ theo quy trình. Giao dịch chưa được chấp nhận cuối cùng có thể phải giữ chờ xác minh. Không tự chọn tài liệu thuận tiện nhất để hợp thức hóa chữ ký.

### 10.2. Người đại diện mới chưa hoàn tất KYC

Ngân hàng phải xác minh danh tính, thẩm quyền và sàng lọc theo yêu cầu. Việc khách hàng thông báo người mới không tự động cấp quyền truy cập hoặc ký lệnh. Có thể tiếp tục duy trì các quyền của người ký khác nếu mandate và căn cứ còn hiệu lực; nếu không đủ số người ký, giao dịch cần chờ cập nhật.

### 10.3. Có nhiều người đại diện theo pháp luật

Điều lệ và hồ sơ đăng ký có thể quy định một hoặc nhiều người đại diện, phạm vi đại diện và cách phân chia quyền. Ngân hàng cần kiểm tra giao dịch thuộc phạm vi nào, có cần đồng đại diện hay không và mandate tài khoản có yêu cầu khác không. Không mặc định một người đại diện có thể tự ký mọi loại giao dịch.

### 10.4. Có lệnh phong tỏa hoặc hạn chế tài khoản

Thay đổi người đại diện không làm mất hiệu lực lệnh phong tỏa/hạn chế. Người mới không thể dùng quyền đại diện để vượt qua lệnh đang có hiệu lực. Chỉ cập nhật hoặc gỡ hạn chế khi có căn cứ và phê duyệt đúng thẩm quyền.

### 10.5. Người cũ vẫn còn quyền theo ủy quyền riêng

Nếu người cũ không còn là đại diện pháp luật nhưng có văn bản ủy quyền riêng còn hiệu lực, cần đánh giá văn bản đó có bị chấm dứt bởi sự kiện thay đổi đại diện hay không, ai có quyền thu hồi và điều khoản ngân hàng quy định thế nào. Chỉ giữ quyền khi có căn cứ pháp lý và hồ sơ đầy đủ.

### 10.6. Giao dịch định kỳ, giải ngân và khoản vay

Đối với lệnh thanh toán định kỳ, lệnh rút vốn hoặc chỉ thị giải ngân, cần kiểm tra người đã ký thỏa thuận gốc, phạm vi ủy quyền hiện tại và điều khoản về thay đổi người đại diện. Thay đổi người đại diện không tự hủy lịch thanh toán hoặc nghĩa vụ trả nợ đã phát sinh. Tuy nhiên, yêu cầu giải ngân mới hoặc sửa đổi hạn mức có thể cần phê duyệt theo mandate mới.

## 11. Yêu cầu khi tải cao và đối soát giao dịch chưa rõ

Trong thời điểm doanh nghiệp thay đổi người đại diện đồng loạt hoặc ngân hàng nhận nhiều yêu cầu phê duyệt, việc cập nhật quyền có thể chậm giữa hồ sơ KYC, hệ thống quản lý mandate, core banking và kênh ngân hàng số. Yêu cầu nghiệp vụ cần xác định:

- **Độ trễ theo từng bước:** đo thời gian từ khi tiếp nhận hồ sơ, xác minh, phê duyệt, cập nhật quyền đến khi tất cả kênh áp dụng quyền mới. Theo dõi SLA, p95/p99, tỷ lệ hồ sơ chờ và giao dịch bị giữ do thay đổi thẩm quyền. Ngưỡng cụ thể theo loại khách hàng, sản phẩm và cam kết của ngân hàng.
- **Tính nhất quán quyền:** sau mốc hiệu lực, người bị thu hồi không được tiếp tục phê duyệt qua bất kỳ kênh nào; người mới chỉ được thao tác khi đã được xác minh và cấp quyền. Các kênh phải dùng cùng phiên bản mandate và cùng thời điểm hiệu lực.
- **Tính đúng của số dư:** thay đổi quyền không tự ghi Nợ/Có. Giao dịch đang giữ chỗ chỉ có một khoản giữ chỗ; khi hoàn tất thì tất toán và ghi sổ đúng một lần; khi hủy thì giải tỏa đúng một lần.
- **Kiểm soát giao dịch đồng thời:** nếu thay đổi người đại diện và lệnh chuyển tiền xảy ra gần như đồng thời, phải xác định thứ tự theo thời điểm hiệu lực và điểm chấp nhận lệnh. Giao dịch không được chấp nhận bằng quyền đã hết hiệu lực.
- **Retry an toàn:** gửi lại cùng yêu cầu cập nhật người đại diện hoặc cùng lệnh chuyển tiền phải truy về mã gốc; không tạo hai hồ sơ thay đổi hoặc hai khoản ghi Nợ. Hai lệnh chuyển tiền riêng có xác nhận độc lập vẫn được xử lý riêng.
- **Xử lý timeout:** timeout khi cập nhật mandate hoặc phát lệnh không chứng minh thay đổi đã thành công/thất bại. Truy vấn mã yêu cầu gốc, đối chiếu hồ sơ phê duyệt, quyền hiện hành, trạng thái giao dịch và bút toán trước khi thử lại.
- **Đối soát:** so danh sách quyết định thay đổi người đại diện đã duyệt với mandate thực tế trên từng kênh; so giao dịch đang chờ với người lập/người ký, khoản giữ chỗ, bút toán và trạng thái thanh toán. Các trường hợp quyền cũ còn hiệu lực sau mốc thu hồi, quyền mới chưa đồng bộ hoặc giao dịch chưa rõ kết quả phải có đơn vị xử lý và thời hạn.

Không chỉ đo thời gian cập nhật trên màn hình quản trị. Cần xác nhận từ thời điểm hiệu lực, các lệnh mới đều được kiểm tra bằng đúng mandate; lệnh đang chờ được đánh giá theo quy tắc chuyển tiếp; số dư khả dụng không bị trừ hai lần; và mọi giao dịch chưa rõ đều có thể truy vết bằng mã gốc.

## 12. Tiêu chí nghiệm thu nghiệp vụ

Quy trình và chức năng thay đổi người đại diện khi có giao dịch đang chờ duyệt được nghiệm thu khi đáp ứng các điều kiện sau:

1. **Phân biệt đúng vai trò:** người đại diện pháp luật, người đại diện giao dịch, người được ủy quyền, người lập lệnh, người ký, người phê duyệt và chủ sở hữu hưởng lợi được lưu riêng; không tự động cấp quyền giao dịch cho người mới.
2. **Hồ sơ thay đổi đầy đủ:** tài liệu pháp lý, quyết định nội bộ, giấy tờ định danh, ủy quyền, mẫu chữ ký và mandate được kiểm tra theo loại hình khách hàng và quy định áp dụng.
3. **Xác định đúng mốc hiệu lực:** lưu ngày quyết định, ngày hiệu lực pháp lý, ngày ngân hàng nhận/xác minh và ngày cập nhật quyền; giao dịch được đánh giá theo đúng mốc đã phê duyệt.
4. **Thu hồi quyền cũ chính xác:** người cũ không thể lập/ký/duyệt giao dịch sau thời điểm quyền tương ứng bị thu hồi; quyền độc lập còn hiệu lực chỉ được giữ khi có căn cứ.
5. **Cấp quyền mới đúng phạm vi:** người mới chỉ được truy cập, lập, ký hoặc duyệt theo văn bản chỉ định, ma trận thẩm quyền, hạn mức và điều kiện xác thực đã được ngân hàng chấp nhận.
6. **Đánh giá đúng giao dịch chờ:** phân biệt nháp, đã gửi, chờ duyệt, duyệt một phần, đủ chữ ký, đã được ngân hàng chấp nhận, đã ghi sổ, đang quyết toán và timeout; mỗi trạng thái có cách xử lý rõ.
7. **Chữ ký trước thay đổi được xử lý đúng:** chữ ký của người cũ được giữ hoặc vô hiệu theo mandate, thời điểm và quy tắc chuyển tiếp; không tự động chấp nhận hoặc xóa.
8. **Số dư và giữ chỗ chính xác:** thay đổi người đại diện không tạo bút toán; khoản giữ chỗ không bị nhân đôi; hủy/hoàn tất giải phóng hoặc tất toán đúng một lần; số dư sổ cái và khả dụng khớp.
9. **Hạn mức và đồng ký đúng:** hạn mức tài khoản, người dùng, kênh và giao dịch được tính theo cấu hình hiệu lực; quy tắc một chữ ký/hai chữ ký được kiểm tra sau khi thay đổi.
10. **Phân biệt retry và lệnh riêng:** gửi lại cùng mã lệnh không tạo thêm khoản giữ chỗ, ghi Nợ hoặc phí; hai lệnh độc lập có xác nhận và phê duyệt riêng được xử lý như hai giao dịch hợp lệ.
11. **Không làm sai giao dịch đã ghi sổ:** thay đổi người đại diện không tự đảo/hoàn giao dịch đã được chấp nhận; việc đảo/hoàn trả có căn cứ, bút toán và liên kết giao dịch gốc.
12. **Xử lý timeout và đối soát:** có thể truy vấn hồ sơ thay đổi và giao dịch theo mã gốc; đối chiếu được mandate, nhật ký phê duyệt, trạng thái kênh, core banking, khoản giữ chỗ và settlement; khoản lệch có người xử lý và thời hạn.
13. **Đáp ứng SLA khi tải cao:** đo được độ trễ tiếp nhận, xác minh, cập nhật quyền và phản hồi giao dịch theo phân vị đã thống nhất; dưới tải kiểm thử không có quyền cũ tiếp tục hiệu lực sai, cấp quyền mới sớm, ghi Nợ trùng hoặc sai số dư.
14. **Có dấu vết kiểm toán:** lưu người cũ/người mới, quyền trước/sau, tài liệu, ngày hiệu lực, người lập/duyệt, giao dịch liên quan, lý do chuyển trạng thái và lịch sử xử lý ngoại lệ.

## 13. Kết luận xử lý hồ sơ

Khi thay đổi người đại diện trong lúc giao dịch đang chờ duyệt, ngân hàng phải trả lời được: ai có quyền lập lệnh, ai có quyền ký và phê duyệt, quyền nào đã hết hiệu lực, giao dịch đã được ngân hàng chấp nhận ở mốc nào và khoản tiền đã bị giữ chỗ hay ghi sổ chưa. Chỉ khi xác định được các yếu tố đó mới quyết định tiếp tục, yêu cầu phê duyệt lại, hủy hoặc từ chối lệnh.

Thay đổi người đại diện không tự làm thay đổi chủ sở hữu tài khoản, số dư hoặc bút toán. Quyền mới phải được xác minh và cập nhật theo mandate; quyền cũ phải được thu hồi đúng mốc và có lịch sử. Với giao dịch timeout, cần truy vấn mã gốc và đối soát trước khi gửi lại hoặc hoàn tiền. Cách xử lý này bảo đảm lệnh được thực hiện đúng thẩm quyền, số dư không bị tác động lặp và ngân hàng có thể giải trình quyết định tại từng thời điểm.
