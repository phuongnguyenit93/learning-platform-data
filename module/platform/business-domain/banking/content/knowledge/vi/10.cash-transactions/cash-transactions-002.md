# Rút tiền tại quầy và kiểm tra quyền nhận tiền

Rút tiền tại quầy là giao dịch làm giảm số dư tiền gửi của khách hàng và làm giảm tiền mặt do ngân hàng quản lý. Trước khi giao tiền, ngân hàng phải xác định đúng tài khoản, người yêu cầu, người thực nhận, quyền định đoạt tài khoản, số tiền được phép rút và trạng thái hạn chế đang có hiệu lực. Việc người đến quầy cầm giấy rút tiền hoặc biết số tài khoản không tự chứng minh họ có quyền nhận tiền.

Trong nghiệp vụ này cần phân biệt ba vai trò: **chủ tài khoản** là chủ thể có quyền đối với tài khoản; **người yêu cầu rút tiền** là người lập và xác thực lệnh; **người nhận tiền mặt** là người thực tế nhận tiền tại quầy. Ba vai trò có thể là cùng một người hoặc khác nhau. Khi người đại diện, người được ủy quyền, người giám hộ hoặc người được tổ chức chỉ định đến nhận tiền, ngân hàng phải kiểm tra đúng căn cứ và phạm vi quyền của người đó.

Một giao dịch chỉ hoàn tất khi ngân hàng xác thực được quyền rút, kiểm tra đủ số dư và hạn mức, ghi nhận bút toán hợp lệ, giao đúng số tiền mặt và lưu bằng chứng bàn giao. Nếu hệ thống đã ghi nợ nhưng khách hàng chưa nhận tiền, phải xử lý như một tình huống giao dịch chưa hoàn tất và đối soát theo mã tham chiếu; không yêu cầu khách hàng gửi lại một lệnh mới khi trạng thái cũ chưa rõ.

## 1. Xác định người có quyền yêu cầu và nhận tiền

Ngân hàng cần kiểm tra người xuất hiện tại quầy có tư cách nào đối với tài khoản. Tư cách này quyết định tài liệu cần xem, quy tắc chữ ký và giới hạn giao dịch.

| Người yêu cầu/nhận tiền | Căn cứ quyền cần kiểm tra | Phạm vi cần lưu ý |
|---|---|---|
| Chủ tài khoản cá nhân | Định danh, đối chiếu người có mặt với hồ sơ và phương thức xác thực được ngân hàng chấp nhận | Được giao dịch trong phạm vi tài khoản, hợp đồng, trạng thái và hạn mức |
| Người đồng chủ tài khoản | Hồ sơ đồng chủ và quy tắc chữ ký của tài khoản | Có thể được giao dịch độc lập hoặc phải có đủ chữ ký theo thỏa thuận |
| Người đại diện theo pháp luật của tổ chức | Hồ sơ pháp lý, chức danh, phạm vi đại diện và thông tin người ký đã đăng ký | Phải tuân thủ điều lệ, quy tắc chữ ký và giới hạn phê duyệt của tổ chức |
| Người được ủy quyền | Văn bản ủy quyền còn hiệu lực, người ủy quyền có quyền, phạm vi và phương thức xác thực | Chỉ được rút trong phạm vi tài khoản, loại giao dịch, số tiền, thời hạn và điều kiện đã ủy quyền |
| Người giám hộ/đại diện hợp pháp | Căn cứ xác lập tư cách đại diện và hồ sơ của người được đại diện | Thực hiện quyền theo phạm vi pháp luật và quy định sản phẩm; không mặc nhiên trở thành chủ tài khoản |
| Người được tổ chức chỉ định nhận tiền | Quyết định hoặc văn bản chỉ định hợp lệ, đối chiếu người nhận và điều kiện bàn giao | Chỉ nhận khoản tiền được chỉ định; không mặc nhiên có quyền lập lệnh hoặc thay đổi tài khoản |
| Người mang giấy rút tiền nhưng không có tư cách hợp lệ | Không có căn cứ quyền phù hợp | Không giao tiền chỉ dựa vào việc cầm chứng từ hoặc biết thông tin tài khoản |

### Chủ tài khoản và người thực nhận có thể khác nhau

Ví dụ, Công ty Minh Phát đứng tên tài khoản thanh toán. Bà Hoa là người đại diện theo pháp luật, ông Nam là người được ủy quyền lập và ký lệnh rút tiền trong phạm vi 100 triệu đồng mỗi lần. Nhân viên giao nhận của công ty là anh Bình được chỉ định đến nhận tiền mặt theo lệnh đã được ký hợp lệ.

Trong tình huống này:

- Công ty Minh Phát là chủ tài khoản và là chủ thể có số dư tiền gửi.
- Bà Hoa có quyền đại diện theo hồ sơ pháp lý và quy tắc của công ty.
- Ông Nam được lập/ký lệnh trong phạm vi ủy quyền.
- Anh Bình chỉ là người thực nhận tiền nếu giấy chỉ định và quy trình cho phép.

Ngân hàng phải kiểm tra quyền lập/ký lệnh và quyền nhận tiền riêng. Việc anh Bình được chỉ định nhận tiền không tự cho anh quyền sửa số tiền, thay đổi tài khoản nguồn hoặc lập lệnh rút khác.

### Tài khoản đồng chủ

Với tài khoản có hai hoặc nhiều chủ, hồ sơ phải thể hiện quy tắc định đoạt:

- Mỗi chủ được rút độc lập.
- Cần đủ chữ ký của hai hoặc nhiều chủ.
- Chỉ một chủ được rút trong giới hạn nhất định.
- Một số giao dịch phải có xác nhận chung hoặc điều kiện riêng.

Không suy luận rằng mọi đồng chủ đều có thể tự rút toàn bộ số dư. Khi một đồng chủ yêu cầu rút, giao dịch phải được kiểm tra theo đúng quy tắc đã đăng ký và còn hiệu lực tại thời điểm tiếp nhận.

### Tổ chức và quy tắc người ký

Đối với doanh nghiệp, cần kiểm tra ma trận người ký: ai được lập lệnh, ai được ký, ai được duyệt và tổ hợp chữ ký nào có hiệu lực. Có thể có quy tắc một người ký đến một ngưỡng, hai người ký chung vượt ngưỡng, hoặc người lập lệnh không được là người duyệt cuối cùng.

Hạn mức nội bộ của tổ chức không được suy ra từ chức danh. Giám đốc hoặc kế toán trưởng chỉ có quyền giao dịch theo hồ sơ pháp lý, điều lệ, văn bản ủy quyền và đăng ký tại ngân hàng. Nếu thay đổi người ký nhưng hồ sơ chưa được xác minh và cập nhật có hiệu lực, không dùng thông tin do người đến quầy tự khai làm căn cứ thay thế.

## 2. Xác minh danh tính và tính hợp lệ của chứng từ

Trước khi nhận lệnh, nhân viên quầy phải xác minh người có mặt theo quy trình định danh được ngân hàng chấp nhận. Loại giấy tờ, cách kiểm tra, sinh trắc học hoặc phương thức xác thực cụ thể phụ thuộc quy định hiện hành và chính sách ngân hàng; không áp dụng một danh sách giấy tờ cố định cho mọi nhóm khách hàng.

Thông tin cần đối chiếu gồm:

- Họ tên và dữ liệu định danh với hồ sơ khách hàng.
- Ảnh/chân dung hoặc yếu tố xác thực được quy định, khi áp dụng.
- Tình trạng hiệu lực của giấy tờ và dấu hiệu giả mạo, sửa chữa.
- Chữ ký trên chứng từ với mẫu chữ ký hoặc phương thức ký đã đăng ký, nếu sản phẩm sử dụng chữ ký.
- Tư cách đại diện/ủy quyền và hiệu lực văn bản.
- Sự thống nhất giữa người yêu cầu, người ký lệnh và người nhận tiền.

### Kiểm tra giấy rút tiền

Giấy rút tiền hoặc lệnh rút tại quầy thường cần xác định:

| Thông tin | Nội dung kiểm tra |
|---|---|
| Chủ tài khoản | Tên và mã tài khoản có khớp hồ sơ không? |
| Đồng tiền | Rút đúng đồng tiền tài khoản hay có yêu cầu quy đổi? |
| Số tiền | Số tiền bằng số và bằng chữ có khớp không? |
| Người yêu cầu | Có đúng chủ tài khoản hoặc người có quyền lập lệnh không? |
| Người ký | Đủ chữ ký, mẫu ký và quy tắc đồng ký không? |
| Người nhận tiền | Có phải người yêu cầu hay người được chỉ định hợp lệ? |
| Ngày và địa điểm | Lệnh còn giá trị, đúng chi nhánh/kênh nếu có giới hạn không? |
| Nội dung và mục đích | Có thông tin bắt buộc theo sản phẩm hoặc quy định không? |
| Sửa đổi trên chứng từ | Có tẩy xóa, sửa số tiền hoặc dấu hiệu không nhất quán không? |

Nếu số tiền bằng số và bằng chữ khác nhau, chứng từ bị sửa không đúng quy tắc, chữ ký không khớp hoặc người ký không đủ thẩm quyền, nhân viên phải dừng xử lý và yêu cầu lập lại/xác minh theo quy trình. Không tự chọn con số lớn hơn, nhỏ hơn hoặc sửa chứng từ thay khách hàng.

### Ủy quyền và thời hạn

Văn bản ủy quyền cần được kiểm tra tối thiểu về người ủy quyền, người được ủy quyền, căn cứ quyền của người ủy quyền, tài khoản/phạm vi áp dụng, loại giao dịch, hạn mức, thời hạn, phương thức ký và điều kiện chấm dứt. Nếu ủy quyền đã hết hạn, bị thu hồi hoặc có dấu hiệu không hợp lệ, không giao tiền theo văn bản đó.

Ủy quyền rút tiền không mặc nhiên bao gồm quyền thay đổi thông tin khách hàng, đổi người ký, đóng tài khoản, chuyển quyền sở hữu hoặc rút tiền từ mọi tài khoản. Nếu văn bản chỉ cho phép nhận một khoản tiền cụ thể, ngân hàng phải đối chiếu đúng số tiền và giao dịch được nêu.

### Người giám hộ và người chưa thành niên

Khi người đại diện hợp pháp yêu cầu rút tiền từ tài khoản của người chưa thành niên hoặc người cần đại diện, ngân hàng phải kiểm tra tư cách đại diện và các giới hạn áp dụng cho chủ tài khoản. Có thể có yêu cầu về mục đích sử dụng, sự đồng ý của chủ thể liên quan hoặc chứng từ bổ sung tùy loại tài khoản. Không tự coi người giám hộ là chủ tài khoản hoặc cho phép rút vượt phạm vi đại diện.

## 3. Kiểm tra tài khoản và điều kiện được rút

Ngay cả khi người yêu cầu có quyền hợp lệ, lệnh rút vẫn phải qua kiểm tra trạng thái tài khoản, đồng tiền, số dư, khoản giữ chỗ, hạn mức và các hạn chế đang áp dụng.

### Trạng thái tài khoản

| Trạng thái | Cách xử lý lệnh rút tiền |
|---|---|
| Hoạt động bình thường | Tiếp tục kiểm tra số dư, quyền và hạn mức |
| Hạn chế ghi nợ | Từ chối hoặc chuyển xử lý theo ngoại lệ được phê duyệt; không mặc định cho phép rút tại quầy |
| Phong tỏa toàn bộ | Không giao tiền trong phạm vi tài sản bị phong tỏa |
| Phong tỏa một phần | Chỉ xem xét phần không bị phong tỏa nếu quyết định cho phép và không có hạn chế khác |
| Tạm khóa để xác minh | Áp dụng đúng phạm vi và thời hạn của quyết định nội bộ |
| Tài khoản không hoạt động/ngủ đông | Xác minh điều kiện khôi phục hoặc xác thực bổ sung trước khi rút theo chính sách |
| Tài khoản đã đóng | Không xử lý như tài khoản hoạt động; tra cứu quy trình xử lý số dư còn lại hoặc khoản đến sau |
| Tài khoản có tranh chấp hoặc yêu cầu pháp lý | Chuyển kiểm tra theo căn cứ, phạm vi và cấp có thẩm quyền |

Không dùng một nhãn “khóa” chung cho mọi trường hợp. Phong tỏa, hạn chế ghi nợ, khóa kênh, tài khoản không hoạt động và đóng tài khoản có tác động khác nhau đến quyền rút tiền.

### Số dư đã ghi sổ và số dư khả dụng

Số dư đã ghi sổ phản ánh các bút toán đã được ghi nhận. Số dư khả dụng phản ánh số tiền có thể sử dụng sau khi tính các khoản giữ chỗ, phong tỏa, cam kết chi và hạn mức được phép.

Một cách biểu diễn phổ biến:

\[
\text{Số dư khả dụng}
= \text{Số dư đã ghi sổ}
- \text{Khoản giữ chỗ}
- \text{Khoản phong tỏa}
- \text{Cam kết chi chưa ghi sổ}
+ \text{Hạn mức thấu chi còn được phép sử dụng}
\]

Công thức chi tiết tùy sản phẩm. Không trừ hai lần một khoản giữ chỗ đã được tính trong cam kết chi. Nếu tài khoản đang bị chặn toàn bộ ghi nợ, số dư khả dụng dương không có nghĩa khách hàng được phép rút.

Ví dụ, tài khoản có số dư đã ghi sổ 180 triệu đồng, giữ chỗ 20 triệu đồng và phong tỏa 50 triệu đồng. Nếu các khoản tách biệt, số dư khả dụng trước khi xét hạn mức thấu chi là 110 triệu đồng. Khách hàng yêu cầu rút 120 triệu đồng thì lệnh không đủ số dư khả dụng. Nếu quyết định phong tỏa chặn toàn bộ ghi nợ, lệnh phải bị từ chối dù số dư khả dụng lớn hơn số tiền yêu cầu.

### Hạn mức rút tiền

Hạn mức có thể được xác định theo:

- Mỗi giao dịch.
- Tổng số tiền trong ngày hoặc trong kỳ.
- Loại tài khoản hoặc phân khúc khách hàng.
- Kênh/chi nhánh và đồng tiền.
- Người yêu cầu hoặc người ký trong tài khoản tổ chức.
- Hạn mức thấu chi được cấp.
- Quyết định phê duyệt riêng cho giao dịch lớn.

Nhân viên phải xác định hạn mức còn lại tại thời điểm xử lý, các giao dịch đã được tính vào hạn mức trong kỳ và khoản giữ chỗ liên quan. Không chỉ kiểm tra số tiền trên lệnh so với hạn mức tối đa, mà phải kiểm tra tổng số đã sử dụng và quy tắc làm mới hạn mức.

Ví dụ, hạn mức rút tiền mặt tại quầy trong ngày là 300 triệu đồng. Khách hàng đã rút hợp lệ 120 triệu đồng trước đó. Hạn mức còn lại là 180 triệu đồng nếu quy tắc tính cả giao dịch trước đó. Lệnh tiếp theo 200 triệu đồng cần được từ chối, chia nhỏ chỉ khi chính sách cho phép và khách hàng lập/xác nhận các lệnh phù hợp, hoặc chuyển cấp phê duyệt nếu có cơ chế ngoại lệ.

### Khả năng cung ứng tiền mặt

Số dư đủ không đồng nghĩa quầy có đủ tiền mặt theo mệnh giá và đồng tiền khách hàng yêu cầu. Nhân viên cần kiểm tra khả năng chi trả của quỹ tại quầy/chi nhánh, hạn mức tồn quỹ, yêu cầu báo trước và quy tắc điều chuyển tiền.

Nếu chi nhánh không đủ tiền mặt, cần thông báo rõ và đề xuất lịch nhận, địa điểm khác hoặc phương án chi trả phù hợp. Chỉ thực hiện rút một phần khi khách hàng đồng ý và lệnh được điều chỉnh/xác nhận hợp lệ. Không tự giảm số tiền chi so với lệnh đã được chấp thuận.

## 4. Kiểm tra hạn chế và các nghĩa vụ liên quan

Trước khi ghi nợ, nhân viên cần kiểm tra các hạn chế đang gắn với tài khoản hoặc khách hàng:

- Phong tỏa theo quyết định có thẩm quyền.
- Hạn chế ghi nợ do ngân hàng áp dụng theo chính sách.
- Khoản tiền ký quỹ, cầm cố hoặc bảo đảm nghĩa vụ.
- Lệnh giữ chỗ từ giao dịch thẻ hoặc thanh toán đang chờ.
- Yêu cầu xác minh bổ sung hoặc trạng thái KYC có ảnh hưởng đến quyền giao dịch.
- Cảnh báo gian lận hoặc giao dịch cần rà soát theo quy trình.
- Trạng thái pháp lý hoặc điều kiện sản phẩm làm hạn chế việc rút tiền.

Không phải mọi cảnh báo đều tự động là căn cứ phong tỏa. Nhân viên phải xem loại quyết định, phạm vi, thời điểm hiệu lực và người phê duyệt. Nếu chưa rõ một cảnh báo có chặn giao dịch tại quầy hay không, chuyển đầu mối được phân công; không tự bỏ qua hoặc mở rộng hạn chế.

### Tiền gửi có kỳ hạn

Nếu khách hàng yêu cầu rút tiền từ tiền gửi có kỳ hạn trước ngày đáo hạn, cần kiểm tra điều khoản rút trước hạn, quyền của người yêu cầu, cách tính lãi và khoản tiền được tất toán. Số tiền nhận có thể gồm gốc và lãi được hưởng theo quy tắc, không mặc nhiên bằng gốc cộng toàn bộ lãi dự tính đến ngày đáo hạn.

Nếu chỉ rút một phần, phải kiểm tra sản phẩm có cho phép rút một phần hay không, phần còn lại có giữ nguyên kỳ hạn/lãi suất hay bị điều chỉnh. Lệnh rút một phần phải thể hiện rõ số tiền gốc rút, phần gốc còn lại và cách tính lãi.

### Khoản vay và tài khoản thu nợ

Nếu tài khoản được dùng để thu nợ, nhân viên cần phân biệt yêu cầu rút tiền mặt của khách hàng với khoản trích nợ theo hợp đồng. Việc có khoản vay đến hạn không tự động cho phép nhân viên tự lấy tiền mặt khách hàng mang đến hoặc ghi nợ tài khoản ngoài phạm vi ủy quyền/hợp đồng. Ngược lại, khách hàng rút tiền mặt không làm giảm dư nợ khoản vay nếu không có giao dịch thu nợ được ghi nhận riêng.

## 5. Quy trình rút tiền tại quầy

Một giao dịch rút tiền cần đi qua các bước có thể truy vết từ lúc tiếp nhận đến lúc bàn giao tiền:

1. **Tiếp nhận yêu cầu:** nhận giấy rút tiền hoặc lệnh tại quầy, tạo mã giao dịch và ghi nhận tài khoản, đồng tiền, số tiền, người yêu cầu và người nhận.
2. **Xác minh danh tính:** kiểm tra người có mặt và phương thức xác thực theo chính sách.
3. **Kiểm tra quyền:** xác định người yêu cầu có quyền lập/ký lệnh; kiểm tra ủy quyền, đồng chủ, quy tắc chữ ký và quyền nhận tiền.
4. **Kiểm tra chứng từ:** kiểm tra nội dung, số tiền, chữ ký, ngày và các trường bắt buộc.
5. **Kiểm tra tài khoản:** kiểm tra trạng thái, số dư đã ghi sổ, số dư khả dụng, giữ chỗ, phong tỏa, hạn mức và nghĩa vụ liên quan.
6. **Kiểm tra tiền mặt:** xác định quỹ có đủ tiền và mệnh giá; nếu cần phê duyệt giao dịch lớn hoặc điều chuyển quỹ, hoàn tất bước đó trước khi cam kết chi.
7. **Phê duyệt:** thực hiện kiểm soát hai người hoặc cấp duyệt bổ sung nếu giao dịch vượt ngưỡng/quy tắc.
8. **Ghi nhận giao dịch:** ghi nợ tài khoản khách hàng và ghi nhận giảm tiền mặt của ngân hàng theo đúng thời điểm cam kết giao tiền.
9. **Kiểm đếm và bàn giao:** đếm tiền theo mệnh giá, xác nhận tổng tiền, bàn giao cho đúng người nhận và lấy xác nhận theo quy trình.
10. **Hoàn tất và lưu chứng từ:** trả biên nhận, cập nhật trạng thái, lưu mã giao dịch, bằng chứng xác thực và thông tin người giao/nhận.

Thứ tự chính xác giữa ghi sổ và bàn giao phải được quy định trong quy trình vận hành để tránh trường hợp đã trừ tiền nhưng chưa giao tiền, hoặc giao tiền khi chưa có bút toán. Nếu ghi sổ trước khi giao, phải có cơ chế hủy/đảo an toàn khi khách hàng không nhận tiền hoặc phát hiện sai lệch trước bàn giao.

### Kiểm soát giao dịch giá trị lớn

Với giao dịch vượt ngưỡng quy định, có thể cần kiểm tra nguồn tiền/mục đích, phê duyệt cấp cao hơn, kiểm đếm độc lập hoặc thông báo trước để chuẩn bị tiền mặt. Ngưỡng và tài liệu cần thu thập phải theo chính sách và quy định áp dụng. Không tự đặt một ngưỡng tiền mặt chung cho mọi ngân hàng.

Nếu cần hai nhân viên kiểm soát, phải phân biệt người lập/kiểm tra/phê duyệt và người giữ quỹ. Một người không được tự xác nhận thay toàn bộ các vai trò khi quy trình yêu cầu phân tách nhiệm vụ.

## 6. Kiểm đếm, bàn giao và quản lý quỹ

Rút tiền tại quầy vừa là giao dịch trên tài khoản khách hàng, vừa là nghiệp vụ xuất tiền mặt từ quỹ. Hai lớp này phải khớp nhau.

### Kiểm đếm trước khi giao

Nhân viên quỹ cần:

- Chuẩn bị đúng đồng tiền và mệnh giá theo yêu cầu đã xác nhận.
- Kiểm đếm theo quy trình, có thể dùng máy đếm và kiểm tra thủ công khi cần.
- Kiểm tra tình trạng tiền, nghi ngờ tiền giả hoặc tiền không đủ tiêu chuẩn lưu thông theo quy định.
- Đếm lại tổng tiền trước khi bàn giao, nhất là giao dịch lớn hoặc có kiểm soát kép.
- Đặt tiền và chứng từ theo cách giảm nhầm lẫn giữa các khách hàng.

Khách hàng cần có cơ hội kiểm đếm tiền theo quy định tại quầy. Nếu khách hàng phát hiện thiếu/thừa trước khi rời quầy, nhân viên phải dừng hoàn tất, kiểm đếm lại và lập biên bản nếu có chênh lệch.

### Xác nhận bàn giao

Biên nhận hoặc chứng từ cần cho phép xác định:

- Mã giao dịch, tài khoản và số tiền đã rút.
- Đồng tiền và mệnh giá nếu sản phẩm/quy trình yêu cầu lưu.
- Thời điểm và chi nhánh/quầy thực hiện.
- Người yêu cầu, người nhận và tư cách nhận tiền.
- Người giao tiền và người kiểm soát nếu có.
- Trạng thái ghi sổ và trạng thái bàn giao.
- Chữ ký/xác nhận của người nhận theo phương thức được chấp nhận.

Không đánh dấu “đã giao tiền” chỉ vì bút toán đã ghi nợ. Cũng không đánh dấu “hoàn tất” nếu người nhận chưa nhận đủ tiền hoặc có tranh chấp chưa được giải quyết.

### Đối chiếu quỹ cuối ca

Quỹ của từng giao dịch viên cần được đối chiếu:

\[
\text{Tiền mặt cuối ca}
= \text{Tiền mặt đầu ca}
+ \text{Tiền nhận từ kho quỹ}
+ \text{Tiền mặt thu vào}
- \text{Tiền mặt đã chi}
- \text{Tiền nộp trả kho quỹ}
\]

Đây là phương trình kiểm soát tồn quỹ theo mệnh giá/đồng tiền. Tổng tiền thực đếm cuối ca phải khớp số dư sổ quỹ. Việc chuyển tiền giữa kho quỹ và quầy là luân chuyển tiền mặt nội bộ, không phải giao dịch rút tiền của khách hàng.

Nếu thừa hoặc thiếu quỹ, phải lập biên bản, xác định giao dịch và thời điểm liên quan, kiểm tra chứng từ, nhật ký quầy và quy trình bàn giao. Không tự ghi thêm một giao dịch rút/nộp của khách hàng để làm khớp tiền quỹ.

## 7. Bút toán và biến động số dư

Rút tiền mặt hợp lệ làm giảm tiền gửi khách hàng và giảm tài sản tiền mặt của ngân hàng. Cần phân biệt bút toán của ngân hàng với cách hiển thị trên sao kê khách hàng.

### Ví dụ rút tiền mặt VND

Khách hàng có số dư đã ghi sổ và số dư khả dụng 75 triệu đồng, không có khoản giữ chỗ hoặc hạn chế. Người yêu cầu có quyền hợp lệ và rút 20 triệu đồng tại quầy.

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán của khách hàng | Nợ | 20.000.000 VND |
| Tiền mặt tại quỹ | Có | 20.000.000 VND |

Theo góc nhìn khách hàng, tài khoản bị ghi nợ 20 triệu đồng và số dư còn 55 triệu đồng. Theo sổ cái, khoản nợ phải trả tiền gửi của ngân hàng giảm, đồng thời tài sản tiền mặt giảm.

Nếu có phí rút tiền 5.000 đồng và biểu phí quy định thu riêng, ngân hàng ghi nhận thêm:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán của khách hàng | Nợ | 5.000 VND |
| Thu nhập phí dịch vụ hoặc tài khoản đối ứng phù hợp | Có | 5.000 VND |

Số dư khách hàng còn 54.995.000 VND. Nếu gói dịch vụ miễn phí rút tiền và giao dịch đủ điều kiện, không tạo bút toán thu phí rồi hoàn lại; khoản phí phải bằng 0 ngay từ bước tính phí.

### Rút tiền ngoại tệ

Nếu khách hàng rút đúng đồng tiền của tài khoản ngoại tệ, bút toán ghi nợ tiền gửi và ghi có tiền mặt theo cùng đồng tiền, với điều kiện sản phẩm và quy định cho phép. Nếu khách hàng yêu cầu nhận đồng tiền khác với đồng tiền tài khoản, cần có giao dịch quy đổi riêng hoặc cấu phần ngoại hối được chấp nhận:

- Xác nhận đồng tiền nguồn và đồng tiền nhận.
- Chốt tỷ giá, thời điểm áp dụng, phí và quy tắc làm tròn.
- Hiển thị số tiền bị trừ khỏi tài khoản và số tiền mặt thực nhận.
- Ghi nhận bút toán hai đồng tiền và tài khoản đối ứng theo quy tắc kế toán.

Không tự quy đổi theo tỷ giá tham khảo hoặc dùng tỷ giá đã hết hiệu lực. Nếu khách hàng không đồng ý tỷ giá/chi phí cuối cùng, không tiếp tục giao dịch quy đổi.

### Từ chối trước khi ghi sổ

Nếu lệnh bị từ chối vì người yêu cầu không đủ quyền, tài khoản bị phong tỏa, số dư không đủ hoặc vượt hạn mức và chưa ghi sổ:

- Không phát sinh bút toán ghi nợ tiền gửi.
- Không phát sinh bút toán xuất quỹ.
- Không ghi nhận giao dịch là khoản rút tiền đã hoàn tất.
- Lưu lý do từ chối, mã lệnh, thời điểm và nhân viên xử lý.
- Giải phóng khoản giữ chỗ nếu có và không còn nghĩa vụ chờ xử lý.

### Đã ghi nợ nhưng chưa giao tiền

Nếu tài khoản đã bị ghi nợ nhưng quầy chưa bàn giao tiền do máy đếm lỗi, mất kết nối, khách hàng đổi ý hoặc phát hiện sai lệch, ngân hàng phải xử lý theo trạng thái thực tế:

- Nếu giao dịch có thể hủy trước khi xuất tiền, hủy theo quy trình và tạo bút toán đảo/ghi có liên kết giao dịch gốc nếu đã ghi sổ.
- Nếu tiền đã được giao một phần, xác định số tiền thực giao và phần còn lại; điều chỉnh theo biên bản và phê duyệt.
- Nếu không rõ đã giao hay chưa, tạm dừng kết luận, kiểm tra chứng từ, trạng thái giao dịch, quỹ và bằng chứng bàn giao.

Không xóa bút toán gốc hoặc tạo giao dịch nộp tiền giả để bù. Bút toán điều chỉnh phải có mã tham chiếu, lý do, tài khoản đối ứng và người phê duyệt.

## 8. Phân biệt một lệnh rút gửi lại với hai lần rút hợp lệ

Khi khách hàng hoặc nhân viên không nhận được phản hồi từ hệ thống, một lệnh rút có thể được gửi lại. Ngân hàng phải xác định yêu cầu có cùng mã lệnh/khóa chống trùng hay là hai lệnh độc lập. Số tiền và thời điểm giống nhau không đủ để kết luận đó là một giao dịch.

| Tình huống | Dấu hiệu | Kết quả đúng |
|---|---|---|
| Một lệnh rút gửi lại do timeout | Cùng mã giao dịch/khóa chống trùng và cùng nội dung | Tra cứu và trả trạng thái lệnh gốc; không ghi nợ hoặc xuất tiền lần hai |
| Cùng mã nhưng số tiền/tài khoản thay đổi | Nội dung yêu cầu không khớp với lệnh gốc | Báo xung đột; không ghi đè lệnh đã tiếp nhận |
| Hai lệnh rút độc lập | Hai mã lệnh riêng, mỗi lệnh được xác thực và phê duyệt riêng | Xử lý từng lệnh nếu đủ quyền, số dư, hạn mức và tiền mặt |
| Một lệnh bị từ chối, khách hàng lập lệnh mới sau đó | Mã lệnh mới và thời điểm mới | Kiểm tra lại trạng thái tài khoản và điều kiện tại thời điểm lệnh mới |

Ví dụ, tài khoản có 100 triệu đồng. Khách hàng yêu cầu rút 30 triệu đồng; giao dịch đã ghi nợ và tiền đã giao nhưng phản hồi trên màn hình quầy bị mất. Nếu nhân viên gửi lại cùng mã lệnh, hệ thống phải trả trạng thái đã hoàn tất, không ghi nợ thêm hoặc xuất thêm 30 triệu đồng. Số dư còn 70 triệu đồng.

Nếu khách hàng thực sự yêu cầu hai lần rút riêng, mỗi lần 30 triệu đồng, hai lệnh có mã riêng, được xác thực riêng và đều đủ điều kiện, ngân hàng có thể ghi nợ tổng 60 triệu đồng và giao tiền hai lần. Số dư còn 40 triệu đồng nếu không có giao dịch khác. Không gộp hai lệnh hợp lệ chỉ vì cùng số tiền và cùng người nhận.

Khóa chống trùng phải gắn với mã lệnh, tài khoản, kênh/chi nhánh và loại nghiệp vụ theo phạm vi thiết kế. Cùng khóa nhưng nội dung khác phải được coi là xung đột, không thay đổi lệnh gốc. Lệnh rút đã ghi sổ nhưng chưa giao tiền cũng cần trả đúng trạng thái chưa hoàn tất, không được trả thành công chỉ dựa vào bút toán.

## 9. Các ngoại lệ tại quầy

| Ngoại lệ | Cách xử lý nghiệp vụ | Tác động cần kiểm soát |
|---|---|---|
| Giấy tờ tùy thân hết hạn hoặc không khớp | Xác minh theo quy định, yêu cầu giấy tờ hợp lệ hoặc chuyển cấp kiểm tra | Không giao tiền khi chưa xác thực được người nhận |
| Chữ ký không khớp | Dừng giao dịch, đối chiếu hồ sơ và xác minh theo quy trình | Không ghi nợ chỉ dựa vào lời xác nhận |
| Ủy quyền hết hạn/bị thu hồi | Từ chối theo quyền đã hết hiệu lực; cập nhật hồ sơ nếu có căn cứ mới | Không giao tiền cho người không còn thẩm quyền |
| Thiếu chữ ký đồng chủ/người duyệt | Yêu cầu đủ chữ ký theo quy tắc tài khoản | Không vượt quy tắc chỉ vì người đến quầy là một đồng chủ |
| Số dư không đủ | Thông báo số tiền có thể rút theo số dư khả dụng hoặc từ chối | Không tự tạo thấu chi hoặc ghi nợ vượt hạn mức |
| Tài khoản bị phong tỏa/hạn chế ghi nợ | Kiểm tra quyết định và phạm vi; chuyển đầu mối nếu có ngoại lệ | Không giao tiền trái quyết định |
| Quỹ không đủ tiền/mệnh giá | Đề xuất thời điểm/địa điểm khác hoặc rút một phần khi khách hàng đồng ý | Không tự giảm số tiền trên lệnh |
| Tiền mặt đếm thiếu/thừa trước bàn giao | Đếm lại, kiểm tra máy và lập biên bản nếu cần | Chỉ ghi nhận số tiền thực giao theo quy trình |
| Khách hàng đổi ý sau khi đã ghi nợ | Kiểm tra tiền đã giao chưa; hủy/đảo nếu đủ điều kiện | Không xóa bút toán; không ghi có khi tiền đã được giao |
| Mất kết nối sau khi ghi nợ | Tra cứu mã giao dịch và quỹ trước khi thao tác lại | Không gửi lệnh mới hoặc xuất tiền lần hai khi trạng thái chưa rõ |
| Khách hàng tranh chấp số tiền nhận | Giữ nguyên bằng chứng, kiểm đếm/quỹ và chứng từ; chuyển tra soát | Không sửa số dư thủ công hoặc kết luận khi chưa đối chiếu |
| Phát hiện tiền nghi giả | Thực hiện quy trình xử lý tiền nghi giả và lập chứng từ theo quy định | Không trả lại tiền nghi giả theo cách trái quy trình |
| Giao dịch giá trị lớn cần phê duyệt | Chuyển cấp duyệt và chuẩn bị tiền theo quy trình | Chưa giao tiền hoặc ghi sổ trước khi đủ phê duyệt cần thiết |
| Người nhận không phải người ký lệnh | Đối chiếu chỉ định nhận tiền và danh tính người nhận | Không giao tiền nếu thiếu căn cứ chỉ định hợp lệ |

### Khách hàng yêu cầu rút ít hơn số tiền đã lập

Nếu khách hàng muốn nhận ít hơn số tiền trên chứng từ, nhân viên cần xác định giao dịch đã được ghi sổ hay chưa. Trước ghi sổ, lập lại hoặc sửa lệnh theo quy trình và xác nhận lại. Sau ghi sổ nhưng trước bàn giao, hủy/điều chỉnh phần chưa giao bằng bút toán có kiểm soát. Sau khi đã giao tiền, không được coi phần chênh lệch là khoản chưa rút nếu người nhận đã nhận đủ số tiền đã xác nhận.

### Rút tiền thay mặt người khác

Nếu người đến quầy không phải chủ tài khoản, phải xác định họ đang thực hiện quyền gì: ký lệnh theo ủy quyền, nhận khoản tiền đã được chủ tài khoản chỉ định, hay đại diện hợp pháp. Các quyền này không thể thay thế cho nhau. Nếu văn bản chỉ định một người nhận tiền nhưng không xác định quyền lập lệnh, ngân hàng cần có lệnh rút hợp lệ do người có quyền lập/ký.

### Rút tiền từ tài khoản doanh nghiệp

Một nhân viên cầm giấy giới thiệu của công ty không mặc nhiên có quyền rút tiền. Ngân hàng cần kiểm tra người ký lệnh, quy tắc chữ ký và văn bản chỉ định người nhận. Nếu yêu cầu vượt hạn mức ủy quyền, cần chữ ký hoặc phê duyệt bổ sung trước khi giao tiền.

## 10. Tải cao, độ trễ và tính đúng của số dư

Khi quầy đông khách hoặc nhiều kênh cùng rút từ một tài khoản, ngân hàng phải bảo đảm các lệnh không cùng sử dụng một số dư cũ. Một giao dịch viên đang kiểm đếm tiền có thể khiến lệnh đã giữ chỗ tồn tại trong một khoảng thời gian; trong lúc đó, ứng dụng, ATM hoặc quầy khác cũng có thể gửi yêu cầu rút.

Các yêu cầu nghiệp vụ:

- Kiểm tra số dư khả dụng, hạn mức và ghi nhận/giữ chỗ phải nhất quán theo tài khoản.
- Khi một lệnh rút được giữ chỗ, các lệnh khác phải tính phần tiền đã cam kết để không chi vượt số dư.
- Một lệnh gửi lại cùng khóa không tạo khoản giữ chỗ, bút toán hoặc lần xuất quỹ thứ hai.
- Hai lệnh độc lập được xác thực riêng phải được kiểm tra riêng; nếu tổng vượt số dư/hạn mức, chỉ các lệnh được chấp nhận theo thứ tự và quy tắc đã công bố mới được thực hiện.
- Trạng thái quyền của người yêu cầu, ủy quyền và hạn chế tài khoản phải được kiểm tra tại thời điểm có hiệu lực.
- Số tiền thực giao, bút toán ghi nợ và biến động quỹ phải khớp theo từng mã giao dịch.

### Độ trễ và SLA tại quầy

Chỉ tiêu thời gian nên tách các mốc:

- Thời gian xác minh danh tính và quyền nhận tiền.
- Thời gian kiểm tra trạng thái tài khoản, số dư và hạn mức.
- Thời gian xin phê duyệt bổ sung nếu cần.
- Thời gian chuẩn bị, kiểm đếm và bàn giao tiền.
- Thời gian ghi sổ và cập nhật số dư.

Ngân hàng có thể đặt ngưỡng p95/p99 cho thời gian xử lý tại quầy và thời gian phản hồi kiểm tra tài khoản. Giá trị mục tiêu phải dựa trên loại giao dịch, giá trị tiền, kiểm soát cần thực hiện và SLA chi nhánh. Không được rút ngắn bước xác minh hoặc kiểm đếm để đạt chỉ tiêu thời gian.

Đối với giao dịch có phê duyệt thủ công hoặc thiếu tiền mặt, thời gian chờ phải được ghi nhận riêng để không làm sai chỉ tiêu thời gian xử lý giao dịch thông thường. Khách hàng cần được thông báo trạng thái đang chờ và điều kiện tiếp tục.

### Đối soát cuối ca và giao dịch chưa rõ kết quả

Cuối ca, phải đối chiếu tối thiểu:

- Mã lệnh rút đã tiếp nhận, bị từ chối, đã ghi sổ, đã giao tiền hoặc đang chờ.
- Tổng ghi nợ tài khoản khách hàng theo từng đồng tiền.
- Tổng tiền mặt thực chi theo từng giao dịch viên và mệnh giá.
- Tồn quỹ đầu ca, tiền nhận từ kho quỹ, tiền thu vào, tiền chi ra, tiền nộp trả và tồn quỹ cuối ca.
- Phí rút tiền đã thu, được miễn hoặc còn phải thu.
- Các khoản giữ chỗ còn tồn và bút toán đảo/hoàn.

Nếu hệ thống timeout sau khi giao dịch viên đã ghi nợ hoặc giao tiền, cần tra cứu cùng mã giao dịch tại hệ thống giao dịch, sổ chi tiết tài khoản, nhật ký quầy và sổ quỹ. Xác định riêng ba câu hỏi: tài khoản đã bị ghi nợ chưa; tiền mặt đã ra khỏi quỹ chưa; khách hàng/người nhận đã nhận tiền chưa.

| Kết quả tra soát | Cách xử lý |
|---|---|
| Chưa ghi nợ, chưa xuất tiền | Có thể tiếp nhận lệnh mới sau khi xác nhận lệnh cũ chưa được xử lý |
| Đã ghi nợ, chưa xuất tiền | Không gửi lệnh mới; hủy/đảo giao dịch gốc theo quy trình |
| Đã ghi nợ và đã giao đủ tiền | Trả trạng thái hoàn tất của lệnh gốc; không ghi nợ hoặc giao tiền lần hai |
| Đã ghi nợ, chỉ giao một phần | Đối chiếu số tiền thực giao; xử lý phần chênh bằng điều chỉnh có chứng từ |
| Chưa ghi nợ nhưng đã giao tiền | Sai lệch nghiêm trọng; báo cấp quản lý, kiểm tra chứng từ và ghi nhận điều chỉnh theo thẩm quyền |
| Không xác định được đã giao tiền hay chưa | Giữ trạng thái tra soát, kiểm tra quỹ/chứng từ và bằng chứng; không kết luận hoặc phát lệnh thay thế khi chưa rõ |

Không dùng thao tác gửi lại để thử xem giao dịch đã chạy chưa. Không ghi có hoàn tiền nếu chưa xác định tiền mặt chưa được giao hoặc khoản ghi nợ cần được đảo. Mọi điều chỉnh phải giữ liên kết với giao dịch gốc và có người chịu trách nhiệm.

## 11. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận ngân hàng giao tiền đúng người, đúng số tiền, đúng quyền và ghi nhận chính xác số dư/quỹ. Giấy tờ, hạn mức, ngưỡng phê duyệt, phương thức xác thực và SLA cụ thể phải lấy từ quy định hiện hành và chính sách sản phẩm.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| CASH-01 | Chủ tài khoản cá nhân đến quầy với giấy tờ hợp lệ và lệnh rút đúng mẫu | Xác minh danh tính, quyền, trạng thái tài khoản, số dư/hạn mức rồi mới xử lý |
| CASH-02 | Người đến quầy chỉ cầm giấy rút tiền nhưng không chứng minh được quyền | Từ chối giao tiền; không ghi nợ; lưu lý do và mã yêu cầu |
| CASH-03 | Người được ủy quyền có văn bản còn hiệu lực, đúng tài khoản và hạn mức | Chấp nhận trong phạm vi ủy quyền sau khi kiểm tra danh tính và các điều kiện khác |
| CASH-04 | Văn bản ủy quyền hết hạn hoặc đã bị thu hồi | Từ chối theo quyền cũ; không giao tiền |
| CASH-05 | Người nhận tiền khác người ký lệnh | Chỉ giao khi có chỉ định nhận hợp lệ và xác minh đúng người thực nhận |
| CASH-06 | Tài khoản đồng chủ yêu cầu rút theo quy tắc cần hai chữ ký | Chỉ tiếp tục khi đủ chữ ký/phê duyệt còn hiệu lực |
| CASH-07 | Tổ chức yêu cầu rút tiền qua nhân viên được chỉ định | Kiểm tra riêng quyền lập/ký lệnh và quyền nhận tiền; không dùng giấy giới thiệu thay cho quyền ký |
| CASH-08 | Người giám hộ yêu cầu rút từ tài khoản người được đại diện | Xác minh tư cách, phạm vi đại diện và điều kiện sản phẩm; không đổi chủ tài khoản |
| CASH-09 | Chữ ký hoặc thông tin định danh không khớp | Dừng giao dịch và xác minh; không ghi nợ hoặc giao tiền |
| CASH-10 | Tài khoản có số dư 180 triệu, giữ chỗ 20 triệu, phong tỏa 50 triệu | Số dư khả dụng tối đa 110 triệu trước các yếu tố khác; lệnh 120 triệu bị từ chối |
| CASH-11 | Tài khoản bị chặn toàn bộ ghi nợ nhưng số dư khả dụng dương | Không rút tiền, trừ ngoại lệ có căn cứ và phê duyệt |
| CASH-12 | Lệnh rút vượt hạn mức còn lại trong ngày | Từ chối hoặc chuyển cấp duyệt theo chính sách; không tính hạn mức sai |
| CASH-13 | Số dư đủ nhưng quỹ chi nhánh không đủ tiền mặt | Thông báo và đề xuất lịch/địa điểm khác; chỉ rút một phần khi khách hàng đồng ý |
| CASH-14 | Khách hàng yêu cầu rút trước hạn tiền gửi có kỳ hạn | Tính gốc/lãi theo điều khoản rút trước hạn và xác nhận số tiền thực nhận |
| CASH-15 | Rút tiền mặt VND 20 triệu từ tài khoản có 75 triệu | Ghi nợ tiền gửi và ghi có tiền mặt 20 triệu; số dư còn 55 triệu trước phí |
| CASH-16 | Giao dịch có phí 5.000 đồng theo biểu phí | Thu phí đúng một lần; số dư giảm thêm 5.000 đồng; miễn phí thì không phát sinh bút toán phí |
| CASH-17 | Rút ngoại tệ đúng đồng tiền tài khoản | Ghi nợ tiền gửi và xuất quỹ đúng đồng tiền/số tiền |
| CASH-18 | Khách hàng nhận tiền mặt bằng đồng tiền khác đồng tiền tài khoản | Có xác nhận tỷ giá, phí, số tiền nguồn và số tiền thực nhận; bút toán quy đổi cân bằng |
| CASH-19 | Một lệnh rút đã ghi nợ và đã giao tiền bị gửi lại cùng mã | Trả trạng thái hoàn tất gốc; không ghi nợ hoặc xuất tiền lần hai |
| CASH-20 | Hai lệnh rút độc lập cùng số tiền, có mã và xác thực riêng | Đánh giá riêng; có thể giao cả hai nếu đủ số dư, hạn mức và tiền mặt |
| CASH-21 | Cùng mã lệnh được gửi lại nhưng nội dung số tiền thay đổi | Báo xung đột; không ghi đè lệnh gốc |
| CASH-22 | Đã ghi nợ nhưng khách hàng chưa nhận tiền | Giữ trạng thái chưa hoàn tất; hủy/đảo có kiểm soát nếu đủ điều kiện |
| CASH-23 | Giao tiền một phần so với số tiền đã ghi nợ | Đối chiếu số thực giao và lập điều chỉnh phần chênh có chứng từ |
| CASH-24 | Cuối ca, tổng tiền thực đếm khác số dư sổ quỹ | Lập biên bản chênh lệch, truy vết giao dịch và không tạo giao dịch khách hàng giả |
| CASH-25 | Tải cao với nhiều yêu cầu rút đồng thời trên cùng tài khoản | Không chi vượt số dư/hạn mức; khoản giữ chỗ và ghi nợ được tính nhất quán |
| CASH-26 | Đo SLA xác minh, kiểm tra số dư, ghi sổ và bàn giao | p95/p99 đạt ngưỡng đã cấu hình mà không bỏ qua xác thực/kiểm đếm |
| CASH-27 | Giao dịch timeout, chưa rõ đã giao tiền hay chưa | Tra cứu mã lệnh, sổ tài khoản, nhật ký quầy và sổ quỹ; không gửi lệnh mới hoặc hoàn tiền mù |
| CASH-28 | Đối soát cuối ca giữa sổ tài khoản, giao dịch viên và quỹ | Tổng ghi nợ khớp tiền thực chi; tồn quỹ khớp phương trình đầu ca và phát sinh |

### Những lỗi nghiệp vụ cần tránh

- Giao tiền chỉ vì người đến quầy biết số tài khoản hoặc cầm giấy rút tiền.
- Đồng nhất người lập lệnh, người ký và người thực nhận.
- Coi giấy giới thiệu là văn bản ủy quyền rút tiền.
- Bỏ qua quy tắc chữ ký chung của tài khoản đồng chủ hoặc tổ chức.
- Dùng số dư đã ghi sổ thay cho số dư khả dụng.
- Bỏ qua phong tỏa, hạn chế ghi nợ, khoản giữ chỗ hoặc hạn mức còn lại.
- Tự giảm số tiền chi vì quỹ thiếu mà không có xác nhận của khách hàng.
- Ghi nợ nhưng chưa có kiểm soát bàn giao tiền, hoặc giao tiền khi chưa có căn cứ ghi sổ.
- Ghi nợ hai lần khi một lệnh được gửi lại; hoặc gộp hai lệnh độc lập vì cùng số tiền.
- Coi timeout là thất bại dù tiền có thể đã giao.
- Xóa bút toán gốc khi hủy/hoàn thay vì tạo bút toán điều chỉnh có liên kết.
- Làm khớp tồn quỹ bằng cách tạo giao dịch nộp/rút giả.

Rút tiền tại quầy chỉ được coi là hoàn tất khi ngân hàng chứng minh được người nhận có quyền, tài khoản đủ điều kiện, số tiền được phê duyệt, bút toán khớp với tiền thực giao và quỹ được đối chiếu. Khi giao dịch có trạng thái chưa rõ, mã tham chiếu và bằng chứng bàn giao phải giúp ngân hàng xác định chính xác tiền đã bị ghi nợ, đã rời quỹ và đã đến tay ai.
