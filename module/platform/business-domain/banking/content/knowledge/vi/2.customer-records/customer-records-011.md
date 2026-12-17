# Thực hành nối hồ sơ khách hàng với các tài khoản đang hoạt động

Trong ngân hàng, hồ sơ khách hàng và tài khoản là hai đối tượng nghiệp vụ khác nhau. Hồ sơ khách hàng lưu thông tin nhận diện, KYC và trạng thái quan hệ của một cá nhân hoặc tổ chức với ngân hàng. Tài khoản lưu số dư, đồng tiền, sản phẩm, trạng thái vận hành và các giao dịch phát sinh. Một khách hàng có thể sở hữu nhiều tài khoản; một tài khoản đồng sở hữu có thể liên kết với nhiều khách hàng. Vì vậy, việc tìm đúng các tài khoản đang hoạt động phải dựa trên quan hệ khách hàng–tài khoản có hiệu lực và đúng vai trò, không chỉ dựa vào tên hoặc số giấy tờ.

Mục tiêu nghiệp vụ là để giao dịch, tra cứu số dư, tính hạn mức và kiểm soát phê duyệt luôn xác định được: khách hàng nào có quan hệ với tài khoản nào, quan hệ đó có hiệu lực khi nào, khách hàng được thực hiện quyền gì và tài khoản đang ở trạng thái nào.

## 1. Ba đối tượng cần phân biệt

| Đối tượng | Nội dung quản lý | Câu hỏi nghiệp vụ cần trả lời |
|---|---|---|
| **Hồ sơ khách hàng** (*Customer/CIF*) | Mã khách hàng, loại khách hàng, thông tin định danh, thông tin liên hệ, hồ sơ KYC, phân loại rủi ro và trạng thái quan hệ với ngân hàng. | Đây là cá nhân hay tổ chức nào? Hồ sơ đã được xác minh và có được phép tiếp tục sử dụng dịch vụ không? |
| **Tài khoản** (*Account*) | Số tài khoản, sản phẩm, đồng tiền, chủ thể đứng tên, chi nhánh quản lý, trạng thái, số dư sổ cái, số dư khả dụng, hạn mức và các giao dịch. | Tài khoản nào đang tồn tại? Có được ghi nợ, ghi có hoặc sử dụng dịch vụ tại thời điểm này không? |
| **Quan hệ khách hàng–tài khoản** (*Customer-Account Relationship*) | Mối liên kết giữa một CIF và một tài khoản, vai trò của khách hàng, phạm vi quyền, ngày bắt đầu/kết thúc và trạng thái quan hệ. | Khách hàng liên quan đến tài khoản với tư cách gì? Quyền nào còn hiệu lực tại thời điểm giao dịch? |

Quan hệ khách hàng–tài khoản thường là quan hệ nhiều–nhiều. Một cá nhân có thể có tài khoản thanh toán, tiết kiệm, tiền gửi có kỳ hạn và khoản vay. Một tài khoản đồng sở hữu có thể có hai hoặc nhiều CIF cùng đứng tên. Không nên đặt giả định “mỗi khách hàng chỉ có một tài khoản” hoặc “mỗi tài khoản chỉ thuộc một khách hàng”.

Mã CIF là định danh hồ sơ trong ngân hàng, không phải số tài khoản và cũng không tự chứng minh quyền giao dịch. Một khách hàng có thể được cấp nhiều CIF do mở hồ sơ tại các đơn vị khác nhau hoặc do sai lệch dữ liệu; việc hợp nhất CIF phải được kiểm soát riêng, không được tự động gộp tài khoản chỉ vì thông tin cá nhân giống nhau.

## 2. Xác định đúng chủ thể và vai trò trên tài khoản

Khi nối hồ sơ với tài khoản, cần ghi nhận vai trò nghiệp vụ. Các vai trò phổ biến gồm:

| Vai trò | Ý nghĩa | Quyền giao dịch mặc định cần hiểu |
|---|---|---|
| **Chủ tài khoản** | Cá nhân hoặc tổ chức đứng tên mở và sở hữu quyền, nghĩa vụ theo hợp đồng tài khoản. | Có quyền theo hợp đồng, trạng thái tài khoản và chính sách ngân hàng. |
| **Đồng chủ tài khoản** | Một trong nhiều chủ thể cùng đứng tên tài khoản theo thỏa thuận. | Quyền ký đơn lẻ, đồng ký hoặc theo điều kiện khác phải căn cứ hồ sơ mở tài khoản. Không mặc định mọi đồng chủ đều có quyền riêng lẻ như nhau. |
| **Người đại diện theo pháp luật** | Người đại diện tổ chức theo quy định và hồ sơ pháp lý được ngân hàng chấp nhận. | Chỉ thực hiện quyền trong phạm vi đại diện và điều kiện hồ sơ còn hiệu lực; vai trò này không tự động thay thế cấu hình người ký giao dịch. |
| **Người được ủy quyền/người ký được đăng ký** | Người được chủ tài khoản hoặc tổ chức ủy quyền thực hiện một số giao dịch. | Quyền bị giới hạn theo phạm vi, thời hạn, ngưỡng tiền, loại giao dịch và quy tắc ký đã đăng ký. |
| **Người giám hộ/đại diện cho người chưa thành niên hoặc người cần đại diện** | Người thực hiện quyền theo hồ sơ pháp lý và quy định áp dụng. | Chỉ thực hiện các hành vi được phép trong phạm vi đại diện. |
| **Chủ sở hữu hưởng lợi** | Cá nhân cuối cùng sở hữu hoặc kiểm soát tổ chức theo tiêu chí áp dụng. | Là thông tin phục vụ KYC, AML và đánh giá rủi ro; không tự động là người có quyền rút tiền hoặc ký lệnh trên tài khoản. |

Điểm cần giữ rõ: **có liên kết với tài khoản không đồng nghĩa có quyền sử dụng tài khoản**. Một người liên hệ, kế toán doanh nghiệp, người được thông báo biến động số dư hoặc chủ sở hữu hưởng lợi có thể được lưu trong hồ sơ nhưng không vì thế trở thành người được phép ghi nợ tài khoản.

Quyền giao dịch phải được xác định từ vai trò, phạm vi ủy quyền, điều kiện đồng ký, loại giao dịch và hiệu lực tại thời điểm xử lý. Nếu một tài khoản doanh nghiệp yêu cầu hai người ký cùng phê duyệt, việc một người có CIF và được liên kết với tài khoản không đủ để hoàn tất lệnh.

## 3. Dữ liệu tối thiểu của quan hệ khách hàng–tài khoản

Một quan hệ cần có đủ dữ liệu để truy xuất, xác định quyền và chứng minh lịch sử thay đổi:

| Nhóm dữ liệu | Thông tin nghiệp vụ cần lưu |
|---|---|
| Định danh liên kết | Mã CIF, số tài khoản hoặc mã tài khoản nội bộ, mã quan hệ duy nhất. |
| Vai trò | Chủ tài khoản, đồng chủ, người đại diện, người được ủy quyền, người ký hoặc vai trò khác đã được ngân hàng định nghĩa. |
| Phạm vi quyền | Tra cứu, nhận sao kê, nộp tiền, rút tiền, chuyển tiền, tất toán, thay đổi thông tin hoặc phê duyệt; kèm giới hạn nếu có. |
| Quy tắc phê duyệt | Ký đơn lẻ/đồng ký, số lượng chữ ký cần thiết, thứ tự hoặc tổ hợp người ký hợp lệ, ngưỡng giao dịch. |
| Hiệu lực | Ngày giờ bắt đầu, ngày giờ kết thúc, trạng thái chờ hiệu lực/đang hiệu lực/hết hiệu lực/bị thu hồi. |
| Căn cứ | Hợp đồng mở tài khoản, văn bản ủy quyền, hồ sơ pháp lý, quyết định thay đổi người đại diện hoặc chứng từ được ngân hàng chấp nhận. |
| Kiểm soát | Đơn vị tạo, người kiểm tra/phê duyệt, thời điểm cập nhật, lý do thay đổi và tham chiếu hồ sơ. |

Ngày bắt đầu và kết thúc phải được hiểu theo thời điểm hiệu lực nghiệp vụ, không chỉ theo thời điểm nhân viên nhập dữ liệu. Ví dụ, giấy ủy quyền được lập hôm nay nhưng có hiệu lực từ ngày mai thì người được ủy quyền chưa thể giao dịch hôm nay. Khi giấy ủy quyền hết hạn, quyền giao dịch phải hết hiệu lực dù liên kết lịch sử vẫn được lưu để tra soát.

Không xóa quan hệ cũ khi thay đổi người đại diện hoặc thu hồi ủy quyền. Cần đóng hiệu lực quan hệ cũ và tạo quan hệ mới có căn cứ, thời điểm và người phê duyệt rõ ràng. Cách lưu này giúp xác định ai đã có quyền tại thời điểm một giao dịch trong quá khứ được thực hiện.

## 4. Thực hành nối hồ sơ với tài khoản đang hoạt động

Quy trình nghiệp vụ nên được thực hiện theo trình tự sau:

1. **Xác định đúng hồ sơ khách hàng:** tìm CIF theo định danh đã xác minh và loại khách hàng. Với cá nhân, đối chiếu giấy tờ định danh và dữ liệu nhận diện theo chính sách. Với tổ chức, đối chiếu tên pháp lý, mã số đăng ký, hồ sơ thành lập và người đại diện.
2. **Kiểm tra tình trạng hồ sơ:** xác định hồ sơ đã hoàn tất KYC chưa, giấy tờ còn hiệu lực không, có yêu cầu cập nhật hoặc hạn chế quan hệ nào không. Trạng thái “đang hoạt động” của CIF không thay thế việc kiểm tra các cảnh báo và hạn chế cụ thể.
3. **Tìm các tài khoản liên quan:** truy xuất theo mã CIF qua quan hệ đã đăng ký. Không chỉ tìm theo tên chủ tài khoản vì tên có thể trùng, thay đổi hoặc được nhập theo nhiều cách.
4. **Kiểm tra trạng thái tài khoản:** xác định tài khoản đã mở và đang hoạt động, đang tạm khóa, phong tỏa, ngủ đông, chờ đóng hay đã đóng. Kiểm tra riêng khả năng ghi nợ và ghi có vì một số hạn chế chỉ cấm một chiều giao dịch.
5. **Kiểm tra vai trò và hiệu lực:** xác định quan hệ có đúng vai trò cần thiết, quyền có hiệu lực tại thời điểm yêu cầu và có đáp ứng điều kiện đồng ký hay không.
6. **Hiển thị danh sách đúng mục đích:** nhân viên hoặc kênh khách hàng chỉ được xem tài khoản và thông tin theo quyền truy cập, mục đích nghiệp vụ và chính sách bảo mật. Không hiển thị số dư cho người chỉ có quyền liên hệ hoặc nhận thông báo.
7. **Đối chiếu kết quả:** bảo đảm mỗi tài khoản được nối đúng CIF, đúng vai trò và không bị nhân đôi trong danh sách do có nhiều quan hệ hoặc dữ liệu nguồn lặp.

### Điều kiện để một tài khoản xuất hiện trong danh sách “đang hoạt động”

Không nên chỉ lọc `account_status = ACTIVE`. Một danh sách phục vụ giao dịch cần kết hợp ít nhất các điều kiện:

- Tài khoản đã được mở hợp lệ và chưa đóng tại thời điểm tra cứu.
- Quan hệ khách hàng–tài khoản tồn tại, có hiệu lực và chưa bị thu hồi.
- Vai trò của khách hàng phù hợp với mục đích danh sách: chủ tài khoản, người được ủy quyền hay người ký.
- Trạng thái hồ sơ và các hạn chế KYC/tuân thủ cho phép thực hiện nghiệp vụ đang xét.
- Trạng thái tài khoản cho phép loại thao tác cần thực hiện. Tài khoản có thể được phép nhận tiền nhưng bị cấm rút/chuyển tiền.
- Người dùng hoặc kênh truy cập có quyền xem thông tin của tài khoản đó.

Vì vậy, “đang hoạt động” phải được hiểu theo ngữ cảnh. Danh sách tài khoản để tra cứu quan hệ có thể bao gồm tài khoản đang bị hạn chế; danh sách tài khoản được phép chuyển tiền phải loại các tài khoản không đủ điều kiện ghi nợ.

## 5. Ví dụ thực hành với khách hàng cá nhân

Giả sử khách hàng Nguyễn An có CIF `CIF-10025`, đã hoàn tất KYC và có ba tài khoản:

| Tài khoản | Sản phẩm | Đồng tiền | Trạng thái tài khoản | Vai trò của CIF-10025 |
|---|---|---|---|---|
| `ACC-001` | Thanh toán | VND | Đang hoạt động | Chủ tài khoản |
| `ACC-002` | Tiền gửi có kỳ hạn | VND | Đang hoạt động | Chủ tiền gửi/chủ tài khoản theo hợp đồng |
| `ACC-003` | Vay cá nhân | VND | Đang hoạt động | Khách hàng vay/bên có nghĩa vụ trả nợ |

Khi An mở màn hình chuyển tiền, danh sách tài khoản nguồn không được tự động đưa cả ba tài khoản vào lựa chọn. `ACC-001` có thể được dùng để ghi nợ nếu số dư khả dụng và hạn mức đáp ứng. `ACC-002` chỉ là tiền gửi có kỳ hạn; việc rút trước hạn hoặc tất toán phải theo điều kiện hợp đồng và quy trình riêng. `ACC-003` là tài khoản/khoản vay dùng để theo dõi dư nợ, không phải tài khoản thanh toán có thể tùy ý ghi nợ cho lệnh chuyển tiền.

Khi An tra cứu tổng quan quan hệ, ngân hàng có thể hiển thị cả ba sản phẩm theo quyền được cấp, nhưng phải phân biệt số dư tiền gửi, số dư thanh toán và dư nợ. Không cộng số dư tài sản với dư nợ thành một số dư tài khoản duy nhất.

Nếu An được cấp thêm quyền nhận sao kê cho tài khoản của người thân, quan hệ đó phải được lưu với vai trò và phạm vi chỉ nhận thông tin. Tài khoản của người thân không trở thành tài khoản thuộc sở hữu của An và không được xuất hiện như nguồn tiền An có thể chuyển.

## 6. Ví dụ thực hành với khách hàng doanh nghiệp và đồng chủ tài khoản

Doanh nghiệp Minh Phát có CIF `CIF-20080`. Hồ sơ doanh nghiệp ghi nhận người đại diện theo pháp luật là bà Lan. Tài khoản thanh toán `ACC-88001` yêu cầu hai người ký trong danh sách người ký đã đăng ký: bà Lan và ông Huy, Giám đốc tài chính.

Quan hệ cần được ghi nhận riêng:

| CIF | Chủ thể | Vai trò trên hồ sơ/tài khoản | Phạm vi |
|---|---|---|---|
| `CIF-20080` | Công ty Minh Phát | Chủ tài khoản | Chủ thể đứng tên tài khoản và chịu nghĩa vụ theo hợp đồng. |
| `CIF-20081` | Bà Lan | Người đại diện theo pháp luật, người ký thứ nhất | Ký theo phạm vi và hiệu lực hồ sơ. |
| `CIF-20082` | Ông Huy | Người ký được đăng ký | Ký theo phạm vi, ngưỡng và hiệu lực đã đăng ký. |
| `CIF-20083` | Ông Nam | Chủ sở hữu hưởng lợi | Phục vụ KYC/AML; không tự có quyền ký lệnh. |

Khi công ty lập lệnh chuyển tiền, việc kiểm tra phải xác nhận người ký thuộc danh sách còn hiệu lực, lệnh đáp ứng quy tắc hai chữ ký và hạn mức áp dụng. Nếu ông Huy đã hết ủy quyền, chữ ký của bà Lan một mình không đủ để hoàn tất lệnh khi quy tắc tài khoản vẫn yêu cầu hai người ký. Việc ông Nam là chủ sở hữu hưởng lợi không làm ông trở thành người ký.

Nếu công ty thay người đại diện theo pháp luật, ngân hàng phải tiếp nhận và xác minh hồ sơ pháp lý, cập nhật vai trò người đại diện, rà soát danh sách người ký và điều kiện phê duyệt. Không được tự động cấp quyền giao dịch cho người đại diện mới chỉ từ một thay đổi tên trong hồ sơ khách hàng; cần hoàn tất bước đăng ký và phê duyệt quyền trên từng tài khoản theo quy định.

## 7. Quan hệ này ảnh hưởng đến giao dịch, số dư và hạn mức như thế nào?

Liên kết khách hàng–tài khoản là căn cứ để xác định ai được yêu cầu giao dịch và giao dịch nào được tính vào hạn mức của chủ thể nào. Tuy nhiên, liên kết không làm thay đổi số dư. Số dư chỉ thay đổi khi có bút toán hợp lệ trên tài khoản.

### Kiểm tra quyền trước khi ghi sổ

Trước một lệnh ghi nợ, ngân hàng cần xác định đồng thời:

- CIF của chủ thể yêu cầu giao dịch và trạng thái hồ sơ tại thời điểm xử lý.
- Tài khoản nguồn và trạng thái cho phép ghi nợ.
- Quan hệ giữa CIF và tài khoản có hiệu lực, đúng vai trò và đủ phạm vi quyền.
- Người thực hiện có quyền đại diện/ký và lệnh đáp ứng điều kiện đơn ký hoặc đồng ký.
- Số dư khả dụng, hạn mức tài khoản, hạn mức khách hàng và hạn mức giao dịch còn đủ.

Nếu bất kỳ điều kiện bắt buộc nào không đạt, giao dịch phải bị từ chối hoặc chuyển phê duyệt/tra soát theo quy tắc. Không được ghi nợ trước rồi mới kiểm tra xem người yêu cầu có quyền hay không.

### Phân biệt số dư tài khoản và hạn mức khách hàng

Số dư thuộc về từng tài khoản và được quản lý theo đồng tiền tài khoản. Hạn mức có thể được áp dụng ở nhiều cấp:

- **Cấp tài khoản:** số dư tối thiểu, hạn mức thấu chi, giới hạn rút tiền hoặc giới hạn chuyển tiền của chính tài khoản.
- **Cấp khách hàng:** hạn mức tổng hợp của một CIF trên nhiều tài khoản hoặc sản phẩm, theo chính sách ngân hàng.
- **Cấp nhóm khách hàng/doanh nghiệp liên quan:** hạn mức tín dụng hoặc rủi ro được tổng hợp theo quan hệ sở hữu/kiểm soát đã xác minh.
- **Cấp người dùng/người ký:** giới hạn giao dịch mà cá nhân được phép khởi tạo hoặc phê duyệt.

Không được cộng số dư của nhiều tài khoản khác đồng tiền để kiểm tra hạn mức nếu chưa có quy tắc quy đổi rõ ràng. Với tài khoản đồng sở hữu, cách tính hạn mức theo CIF, theo tài khoản hay theo nhóm chủ tài khoản phải căn cứ chính sách sản phẩm; không tự chia đều số dư hoặc hạn mức cho các đồng chủ.

### Bút toán và trách nhiệm chủ thể

Khi một lệnh chuyển tiền được chấp nhận, bút toán ghi nợ phát sinh trên tài khoản nguồn và ghi có/ghi nhận nghĩa vụ thanh toán theo quy trình thanh toán. Quan hệ CIF–tài khoản giúp xác định chủ thể có quyền khởi tạo hoặc ký lệnh và chủ thể được ghi nhận trong hồ sơ. Nó không tạo thêm bút toán và không làm số dư của các CIF liên quan cùng giảm.

Với khoản vay, hồ sơ khách hàng liên kết với hợp đồng/khoản vay và tài khoản thu nợ. Người vay là bên có nghĩa vụ trả nợ; người được phép nộp tiền hộ không mặc nhiên trở thành người vay hoặc được quyền sửa đổi hợp đồng. Khi thu nợ tự động, ngân hàng phải kiểm tra tài khoản thu nợ được chỉ định và quyền trích nợ theo thỏa thuận, không dựa đơn thuần vào việc tài khoản có liên kết với CIF người vay.

## 8. Vòng đời quan hệ và các ngoại lệ thường gặp

| Tình huống | Xử lý nghiệp vụ |
|---|---|
| Mở tài khoản mới cho khách hàng hiện hữu | Tái sử dụng CIF đã xác minh; tạo quan hệ mới với đúng vai trò và căn cứ hợp đồng. Không tạo CIF mới chỉ vì khách hàng mở sản phẩm khác. |
| Phát hiện hai CIF cùng một khách hàng | Xác minh định danh và lịch sử; xử lý hợp nhất theo quy trình được phê duyệt, giữ tham chiếu CIF cũ và kiểm tra các tài khoản, khoản vay, hạn mức, tranh chấp liên quan. |
| Tài khoản đồng sở hữu | Tạo một quan hệ cho từng chủ thể; lưu quy tắc ký và quyền riêng; không coi một CIF là chủ duy nhất nếu hợp đồng có nhiều đồng chủ. |
| Ủy quyền hết hạn hoặc bị thu hồi | Chấm dứt hiệu lực quyền từ thời điểm được xác nhận; chặn giao dịch mới của người được ủy quyền; giữ lịch sử các giao dịch trước đó. |
| Người đại diện doanh nghiệp thay đổi | Xác minh tài liệu pháp lý, cập nhật hồ sơ tổ chức và rà soát quyền trên từng tài khoản; xử lý người ký cũ theo quyết định có hiệu lực. |
| Khách hàng đổi tên hoặc giấy tờ định danh | Cập nhật thông tin trên cùng CIF sau khi xác minh; không tạo quan hệ tài khoản mới chỉ vì tên hoặc số giấy tờ thay đổi. |
| Khách hàng qua đời hoặc mất năng lực hành vi theo xác định có thẩm quyền | Áp dụng hạn chế và quy trình xử lý theo hồ sơ pháp lý, loại tài khoản và quy định liên quan; không tự chuyển quyền sở hữu cho người thân. |
| CIF bị hạn chế KYC hoặc rà soát tuân thủ | Áp dụng đúng phạm vi hạn chế lên giao dịch và tài khoản liên quan; không mặc định mọi tài khoản đều bị đóng hoặc mọi giao dịch đều bị cấm nếu quyết định chỉ giới hạn một số hành vi. |
| Tài khoản ngủ đông, phong tỏa hoặc đóng | Giữ liên kết lịch sử nhưng loại khỏi danh sách được phép giao dịch theo trạng thái và loại thao tác. Tài khoản đóng không được trở lại hoạt động chỉ vì CIF còn hoạt động. |
| Quan hệ bị nhập trùng hoặc gắn nhầm CIF | Dừng sử dụng liên kết sai, kiểm tra giao dịch đã phát sinh, điều chỉnh bằng quy trình có phê duyệt và lưu vết; không sửa âm thầm lịch sử. |

### Trạng thái phải được quản lý độc lập

Không dùng một cờ `active` chung cho cả hồ sơ, tài khoản và quan hệ. Có thể gặp các tổ hợp sau:

| Hồ sơ khách hàng | Quan hệ với tài khoản | Tài khoản | Kết quả nghiệp vụ |
|---|---|---|---|
| Đang hoạt động | Đang hiệu lực | Đang hoạt động | Có thể tiếp tục xét quyền và điều kiện giao dịch. |
| Đang hoạt động | Đã hết hạn | Đang hoạt động | Khách hàng không còn quyền theo quan hệ đó; tài khoản vẫn có thể hoạt động cho chủ thể khác. |
| Bị hạn chế | Đang hiệu lực | Đang hoạt động | Phải áp dụng hạn chế của hồ sơ trước khi cho phép nghiệp vụ; không suy ra được phép chỉ vì quan hệ còn hiệu lực. |
| Đang hoạt động | Đang hiệu lực | Phong tỏa | Không cho phép thao tác bị phong tỏa; có thể vẫn cho phép thao tác khác nếu quyết định phong tỏa quy định. |
| Đã đóng quan hệ với ngân hàng | Còn liên kết lịch sử | Đã đóng | Chỉ tra cứu lịch sử theo quyền; không tạo giao dịch mới trên tài khoản đã đóng. |

Kết quả cho phép giao dịch là tổng hợp các điều kiện tại thời điểm xử lý, bao gồm trạng thái hồ sơ, quan hệ, tài khoản, quyền người thực hiện và chính sách của nghiệp vụ cụ thể.

## 9. Đối soát hồ sơ khách hàng với danh sách tài khoản

Ngân hàng cần đối chiếu định kỳ giữa dữ liệu CIF, danh sách tài khoản, hợp đồng sản phẩm và quan hệ quyền để phát hiện liên kết thiếu hoặc sai. Các trường hợp cần đưa vào danh sách xử lý gồm:

- Tài khoản đang hoạt động nhưng không có quan hệ chủ tài khoản hợp lệ.
- CIF đã đóng hoặc bị hạn chế nhưng vẫn còn quyền giao dịch đang hiệu lực không phù hợp với quyết định.
- Quan hệ chủ tài khoản trỏ đến CIF không khớp hồ sơ hợp đồng.
- Người ký đã hết hạn ủy quyền nhưng vẫn xuất hiện trong danh sách người ký được chấp nhận.
- Một tài khoản xuất hiện nhiều lần trong danh sách tài khoản của cùng CIF do dữ liệu liên kết trùng.
- Một CIF bị gắn vào tài khoản không có căn cứ, hoặc một CIF được hợp nhất nhưng tài khoản chưa được chuyển tham chiếu đúng.
- Số lượng tài khoản và trạng thái trong màn hình quan hệ không khớp nguồn tài khoản hoặc sổ phụ tại cùng thời điểm chốt.

Khi đối soát, cần dùng mã CIF, mã tài khoản, mã quan hệ và mốc thời gian hiệu lực. Tên khách hàng chỉ là thuộc tính hỗ trợ kiểm tra, không phải khóa duy nhất. Sai lệch phải có người/đơn vị chịu trách nhiệm, lý do, chứng từ và trạng thái xử lý. Không tự động xóa quan hệ hoặc đổi chủ tài khoản để làm cho báo cáo khớp.

## 10. Yêu cầu khi tải cao và cập nhật quyền đồng thời

Tra cứu tài khoản theo CIF có thể phát sinh với tần suất cao ở quầy, ngân hàng số, tổng đài và hệ thống thanh toán. Ngân hàng cần xác định mục tiêu độ trễ riêng cho tra cứu hồ sơ, danh sách tài khoản, kiểm tra quyền và truy vấn số dư; theo dõi các phân vị như p95/p99 để nhận diện chặng chậm. Mục tiêu phản hồi nhanh không được làm quyền đã thu hồi tiếp tục được sử dụng do dữ liệu cũ.

Các yêu cầu nghiệp vụ quan trọng gồm:

- Khi quyền ký hoặc ủy quyền bị thu hồi, các giao dịch mới phải kiểm tra theo phiên bản quyền có hiệu lực mới nhất theo thời điểm xử lý. Không dựa vào danh sách người ký cũ còn lưu trên màn hình.
- Nếu thông tin hồ sơ hoặc quan hệ đang cập nhật, không trả về danh sách một phần rồi cho phép giao dịch dựa trên dữ liệu chưa hoàn tất. Trạng thái cập nhật phải rõ ràng.
- Khi nhiều yêu cầu đồng thời thay đổi vai trò hoặc hiệu lực ủy quyền, phải xác định thứ tự hiệu lực và tránh để hai phiên bản quyền cùng được coi là hợp lệ ngoài ý muốn.
- Tra cứu số dư phải lấy từ nguồn số dư có thẩm quyền và tại mốc thời gian xác định. Dữ liệu cache phục vụ hiển thị không được dùng để quyết định ghi nợ nếu không đáp ứng yêu cầu độ mới và kiểm soát của nghiệp vụ.
- Việc liên kết thêm CIF với tài khoản đồng sở hữu không được làm nhân đôi số dư hoặc nhân đôi bút toán. Mỗi biến động tài chính chỉ ghi nhận trên tài khoản một lần, dù tài khoản có nhiều chủ thể liên quan.
- Khi thay đổi quan hệ thất bại giữa chừng, hệ thống phải thể hiện rõ trạng thái chờ xử lý hoặc thất bại; không để hồ sơ hiển thị quyền mới trong khi danh sách người ký và kiểm soát giao dịch vẫn dùng quyền cũ mà không có cảnh báo.

Nếu truy vấn bị timeout, kênh giao dịch phải giữ trạng thái chưa xác định và kiểm tra lại kết quả theo mã yêu cầu. Không tạo thêm quan hệ hoặc lệnh giao dịch mới chỉ vì chưa nhận được phản hồi. Đối soát sau đó cần xác định thay đổi quan hệ đã được ghi nhận hay chưa, phiên bản nào có hiệu lực và giao dịch nào đã được chấp nhận theo phiên bản đó.

## 11. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Một CIF có nhiều tài khoản đang hoạt động | Danh sách hiển thị đủ tài khoản liên quan, mỗi tài khoản một lần, có đúng sản phẩm, đồng tiền và trạng thái. |
| Một tài khoản có hai đồng chủ | Cả hai CIF được liên kết với vai trò đồng chủ; quyền đơn ký/đồng ký theo đúng hợp đồng; số dư tài khoản không bị nhân đôi. |
| Người được ủy quyền chỉ có quyền nhận sao kê | Người đó được xem thông tin trong phạm vi được phép nhưng không thể tạo lệnh ghi nợ hoặc thay đổi chủ tài khoản. |
| Ủy quyền đã hết hiệu lực | Người được ủy quyền bị từ chối khi thực hiện giao dịch mới; lịch sử quyền và giao dịch cũ vẫn tra cứu được theo quyền phù hợp. |
| Người đại diện doanh nghiệp thay đổi | Hồ sơ mới được xác minh; quyền người đại diện và người ký được cập nhật theo căn cứ; người ký cũ không tiếp tục được chấp nhận sau thời điểm thu hồi có hiệu lực. |
| CIF còn hoạt động nhưng tài khoản bị phong tỏa | Danh sách quan hệ có thể vẫn thể hiện tài khoản, nhưng thao tác bị phong tỏa phải bị từ chối theo phạm vi quyết định. |
| Tài khoản đang hoạt động nhưng CIF bị hạn chế KYC | Giao dịch được đánh giá theo hạn chế của CIF; không cho phép chỉ dựa vào trạng thái tài khoản. |
| Hai CIF nghi trùng cùng một cá nhân | Không tự động gộp; yêu cầu xác minh và phê duyệt hợp nhất, đồng thời bảo toàn lịch sử tài khoản và giao dịch. |
| Một CIF bị gắn nhầm vào tài khoản | Không cho phép CIF đó giao dịch dựa trên liên kết sai; điều chỉnh có phê duyệt và lưu vết. |
| Nhiều yêu cầu đồng thời cập nhật hoặc thu hồi quyền | Chỉ phiên bản quan hệ có hiệu lực theo thứ tự đã xác định được dùng để xét giao dịch; không chấp nhận quyền đã thu hồi. |
| Tra cứu tài khoản khi tải cao hoặc timeout | Thời gian phản hồi được đo theo mục tiêu p95/p99; timeout không tạo quan hệ trùng hoặc giao dịch ghi nợ lặp; trạng thái chưa rõ được tra soát theo mã yêu cầu. |
| Đối soát danh sách tài khoản cuối ngày | Mỗi tài khoản, CIF, vai trò và trạng thái quan hệ khớp dữ liệu nguồn tại mốc chốt; sai lệch có danh sách và trạng thái xử lý rõ ràng. |

Một liên kết được xem là đúng khi ngân hàng chứng minh được chủ thể, tài khoản, vai trò, phạm vi quyền, căn cứ và thời điểm hiệu lực; đồng thời danh sách tài khoản, số dư và quyền giao dịch nhất quán với hồ sơ, hợp đồng và trạng thái vận hành. Khi có thay đổi hoặc ngoại lệ, ngân hàng phải truy được lịch sử để xác định ai có quyền gì tại đúng thời điểm giao dịch phát sinh.
