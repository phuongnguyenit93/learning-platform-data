# Hồ sơ khách hàng dùng chung cho nhiều sản phẩm

Trong ngân hàng, một khách hàng có thể đồng thời sở hữu tài khoản thanh toán, tiền gửi có kỳ hạn, thẻ, khoản vay và nhiều dịch vụ khác. Hồ sơ khách hàng dùng chung giúp ngân hàng nhận diện đúng một cá nhân hoặc tổ chức xuyên suốt các sản phẩm, quản lý thông tin định danh và nghĩa vụ xác minh nhất quán, đồng thời giữ được lịch sử quan hệ với từng sản phẩm.

Hồ sơ khách hàng không phải là tài khoản và cũng không phải sổ cái. Hồ sơ trả lời câu hỏi **ai đang có quan hệ với ngân hàng và với tư cách nào**. Hồ sơ sản phẩm xác định hợp đồng, tài khoản, hạn mức và điều kiện riêng. Sổ cái ghi nhận các bút toán làm thay đổi số dư. Ba lớp này liên kết với nhau bằng mã định danh ổn định, nhưng có vòng đời và quy tắc riêng.

## 1. Cấu trúc hồ sơ khách hàng trong ngân hàng

Ngân hàng thường quản lý một mã khách hàng duy nhất, thường gọi là CIF hoặc mã hồ sơ khách hàng. Mã này định danh một cá nhân hoặc một pháp nhân trong phạm vi ngân hàng. Mã CIF cần ổn định trong suốt vòng đời quan hệ; thay đổi tên, địa chỉ, giấy tờ hoặc thông tin liên hệ không làm phát sinh mã CIF mới nếu chủ thể pháp lý vẫn là một.

Một hồ sơ dùng chung thường có các nhóm dữ liệu sau:

| Nhóm dữ liệu | Nội dung nghiệp vụ | Quy tắc quản lý |
|---|---|---|
| Định danh | CIF, loại chủ thể, họ tên hoặc tên pháp nhân, ngày sinh hoặc ngày thành lập, quốc tịch hoặc nơi đăng ký, giấy tờ định danh, mã số thuế | Lưu nguồn xác minh, ngày hiệu lực, ngày hết hạn và lịch sử thay đổi; không dùng tên hiển thị làm khóa nhận diện duy nhất. |
| Liên hệ | Địa chỉ cư trú, địa chỉ đăng ký, địa chỉ nhận thư, số điện thoại, email | Phân biệt mục đích sử dụng và trạng thái xác minh; cho phép lưu nhiều địa chỉ hoặc kênh liên hệ còn hiệu lực. |
| Pháp lý và đại diện | Người đại diện, người được ủy quyền, chủ sở hữu hưởng lợi, người kiểm soát pháp nhân | Lưu vai trò, phạm vi đại diện, căn cứ ủy quyền và thời hạn; không mặc định người đại diện là chủ tài khoản. |
| KYC và rủi ro | Trạng thái nhận biết khách hàng, hồ sơ chứng từ, kết quả rà soát, phân loại rủi ro, cảnh báo và hạn chế | Có ngày rà soát tiếp theo, căn cứ và người phê duyệt; phân biệt trạng thái hồ sơ với trạng thái của từng sản phẩm. |
| Quan hệ sản phẩm | Liên kết CIF với tài khoản, hợp đồng tiền gửi, khoản vay, thẻ hoặc dịch vụ | Mỗi liên kết phải có vai trò, ngày bắt đầu, ngày kết thúc và trạng thái riêng. |
| Đồng ý và tùy chọn | Đồng ý nhận thông tin, mục đích xử lý dữ liệu, kênh liên hệ được phép | Lưu theo mục đích và kênh; việc đồng ý nhận tiếp thị không đồng nghĩa với đồng ý cho mọi hoạt động xử lý dữ liệu. |
| Kiểm soát và lịch sử | Nguồn tạo, thời điểm cập nhật, người thao tác, người duyệt, dữ liệu trước và sau thay đổi | Truy vết được ai thay đổi thông tin nào, dựa trên chứng từ gì và thay đổi có hiệu lực từ thời điểm nào. |

Thông tin định danh và KYC là dữ liệu dùng chung, nhưng điều kiện mở hoặc duy trì từng sản phẩm vẫn có thể khác nhau. Ví dụ, một cá nhân có hồ sơ KYC hợp lệ vẫn phải đáp ứng điều kiện riêng để vay vốn; một doanh nghiệp có CIF không có nghĩa mọi người đại diện của doanh nghiệp đều được quyền ký lệnh trên tài khoản.

### Phân biệt bốn loại hồ sơ

| Loại hồ sơ | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Hồ sơ khách hàng | Chủ thể là ai? | CIF của bà Nguyễn An hoặc Công ty Minh Phát. |
| Hồ sơ quan hệ | Chủ thể tham gia với vai trò gì? | Chủ tài khoản, đồng chủ tài khoản, người vay, người bảo lãnh, người đại diện được ủy quyền. |
| Hồ sơ sản phẩm | Khách hàng có hợp đồng hoặc tài khoản nào và điều kiện ra sao? | Tài khoản thanh toán, tiền gửi kỳ hạn, khoản vay, hạn mức thấu chi. |
| Hồ sơ giao dịch và sổ cái | Giao dịch đã được tiếp nhận, hạch toán, hoàn trả hay đối soát ở trạng thái nào? | Lệnh chuyển tiền, bút toán ghi Nợ/Ghi Có, phí và bút toán đảo. |

Không ghi số dư tài khoản vào hồ sơ khách hàng như một giá trị gốc có thể tự chỉnh sửa. Số dư phải được xác định từ các bút toán đã hạch toán và các khoản giữ chỗ hoặc phong tỏa đang có hiệu lực theo quy tắc của sản phẩm.

## 2. Một khách hàng, nhiều sản phẩm và nhiều vai trò

Một CIF có thể liên kết với nhiều sản phẩm. Ngược lại, một sản phẩm cũng có thể liên kết với nhiều CIF. Tài khoản đồng sở hữu có thể có hai hoặc nhiều chủ tài khoản; khoản vay có thể có người vay chính, người đồng vay và người bảo lãnh; tài khoản doanh nghiệp có pháp nhân là chủ tài khoản và nhiều cá nhân được phân quyền giao dịch.

Vì vậy, liên kết giữa CIF và sản phẩm phải thể hiện rõ vai trò thay vì chỉ lưu một cờ “có quan hệ”. Các vai trò thường gặp gồm:

- **Chủ sở hữu hoặc đồng sở hữu:** có quyền và nghĩa vụ đối với tài khoản hoặc khoản tiền gửi theo hợp đồng.
- **Người vay hoặc đồng vay:** chịu nghĩa vụ trả nợ theo hợp đồng tín dụng.
- **Người bảo lãnh:** chịu nghĩa vụ trong phạm vi cam kết bảo lãnh; không mặc nhiên là người vay.
- **Người đại diện hoặc người được ủy quyền:** được thực hiện một số hành vi trong phạm vi và thời hạn được chấp thuận.
- **Người thụ hưởng:** nhận tiền từ một giao dịch; không nhất thiết là khách hàng đã có CIF tại ngân hàng.
- **Chủ sở hữu hưởng lợi:** cá nhân có quyền sở hữu hoặc kiểm soát cuối cùng đối với pháp nhân theo quy định áp dụng; vai trò này phục vụ nhận diện và kiểm soát rủi ro, không tự tạo quyền giao dịch trên tài khoản.

Mỗi liên kết cần xác định ít nhất: CIF, mã sản phẩm hoặc tài khoản, vai trò, phạm vi quyền, ngày bắt đầu hiệu lực, ngày kết thúc, trạng thái, căn cứ xác lập và lịch sử phê duyệt. Khi giấy ủy quyền hết hạn, quyền giao dịch của người được ủy quyền phải kết thúc theo phạm vi tài khoản liên quan; điều đó không làm thay đổi quyền sở hữu tài khoản của khách hàng.

Đối với khách hàng tổ chức, phải phân biệt pháp nhân, người đại diện theo pháp luật, người được ủy quyền, người ký lệnh và chủ sở hữu hưởng lợi. Việc thay người đại diện trên hồ sơ pháp nhân không tự động thay đổi danh sách người được ký trên mọi tài khoản. Từng tài khoản hoặc hợp đồng phải áp dụng quy trình cập nhật thẩm quyền tương ứng và lưu lại phê duyệt.

## 3. Tạo mới CIF và nhận diện khách hàng trùng

Trước khi tạo CIF mới, ngân hàng cần tìm hồ sơ hiện hữu để tránh một người hoặc một pháp nhân có nhiều mã khách hàng ngoài ý muốn. Việc nhận diện phải dựa trên chứng cứ phù hợp với loại chủ thể và quy định KYC đang áp dụng.

Với cá nhân, các dữ liệu đối chiếu có thể gồm số giấy tờ định danh, loại giấy tờ, cơ quan cấp, ngày cấp, ngày hết hạn, ngày sinh, quốc tịch và họ tên đã chuẩn hóa. Với pháp nhân, cần đối chiếu mã số đăng ký hoặc mã số thuế, tên pháp lý, địa chỉ đăng ký và thông tin đại diện. Tên gần giống hoặc cùng số điện thoại không đủ để kết luận hai hồ sơ là một người.

Quy tắc xử lý nên phân thành ba trường hợp:

1. **Khớp chắc chắn:** thông tin định danh có căn cứ trùng với hồ sơ đã xác minh. Dùng CIF hiện hữu và tạo quan hệ sản phẩm mới trên CIF đó.
2. **Có khả năng trùng nhưng chưa đủ căn cứ:** đưa vào hàng chờ xác minh hoặc yêu cầu bổ sung chứng từ. Không tự động hợp nhất hai hồ sơ chỉ vì tên hoặc thông tin liên hệ giống nhau.
3. **Không tìm thấy hồ sơ phù hợp:** tạo CIF mới sau khi hoàn thành các kiểm tra bắt buộc, ghi nhận nguồn dữ liệu và chứng từ xác minh.

Nếu phát hiện CIF trùng sau khi khách hàng đã có sản phẩm, việc hợp nhất phải được kiểm soát. Ngân hàng xác định CIF chính, lập bảng ánh xạ CIF cũ sang CIF chính, chuyển các quan hệ sản phẩm theo phê duyệt và giữ nguyên dấu vết của các mã cũ. Mã tài khoản, mã hợp đồng, mã giao dịch và bút toán lịch sử phải tiếp tục tra cứu được. Không sửa lại lịch sử giao dịch để làm như thể giao dịch đã phát sinh dưới một mã CIF khác ngay từ đầu.

Nếu hai người hoặc hai pháp nhân bị gộp nhầm, cần quy trình tách hồ sơ có phê duyệt, khôi phục quan hệ đúng và lưu dấu vết của lần hợp nhất sai. Trong cả hai trường hợp, việc sửa hồ sơ không được tự ý làm thay đổi quyền sở hữu tiền, nghĩa vụ trả nợ hoặc số dư đã hạch toán.

## 4. Trạng thái khách hàng, KYC và trạng thái sản phẩm

Không dùng một trường trạng thái duy nhất để đại diện cho mọi điều kiện nghiệp vụ. Ít nhất cần phân biệt:

- **Trạng thái hồ sơ khách hàng:** hồ sơ đang được lập, chờ xác minh, đang hoạt động, ngừng quan hệ hoặc ở trạng thái đặc biệt theo chính sách ngân hàng.
- **Trạng thái KYC:** chưa hoàn tất, hợp lệ, cần rà soát, hết hạn hoặc không đạt yêu cầu.
- **Hạn chế và cảnh báo:** phong tỏa, hạn chế giao dịch, yêu cầu phê duyệt bổ sung hoặc cảnh báo cần xử lý. Mỗi hạn chế phải có phạm vi, căn cứ, thời điểm hiệu lực và thẩm quyền áp dụng.
- **Trạng thái sản phẩm:** tài khoản đang hoạt động, tạm khóa, phong tỏa, đóng; khoản vay đang trong hạn, quá hạn, tất toán; tiền gửi đang trong kỳ hạn hoặc đã đáo hạn.

Một CIF có thể đang hoạt động nhưng một tài khoản cụ thể bị phong tỏa. Một sản phẩm có thể đã đóng trong khi khách hàng vẫn còn tài khoản khác. Tương tự, hồ sơ KYC hết hạn có thể làm dừng một số hành vi cần xác minh lại, nhưng việc khóa, hạn chế hoặc chấm dứt từng sản phẩm phải tuân theo quy định và điều khoản áp dụng; không suy diễn rằng mọi sản phẩm tự động đóng cùng lúc.

Khi một cảnh báo hoặc hạn chế được áp dụng, hồ sơ cần thể hiện rõ phạm vi ảnh hưởng: toàn bộ quan hệ khách hàng, một nhóm sản phẩm, một tài khoản hay một loại giao dịch. Người xử lý phải kiểm tra phạm vi này trước khi mở khóa hoặc cho phép giao dịch. Việc gỡ hạn chế cần có căn cứ, người có thẩm quyền và thời điểm hiệu lực; không xóa lịch sử cảnh báo cũ.

## 5. Cập nhật thông tin và duy trì hồ sơ

Thông tin khách hàng thay đổi theo thời gian: giấy tờ mới, đổi tên, chuyển địa chỉ, đổi người đại diện hoặc thay đổi chủ sở hữu hưởng lợi. Ngân hàng cần lưu cả giá trị hiện tại và lịch sử có hiệu lực để xác định thông tin nào đúng tại thời điểm mở tài khoản hoặc thực hiện giao dịch.

Một lần cập nhật nên ghi nhận:

- Trường dữ liệu thay đổi, giá trị trước và sau thay đổi.
- Chứng từ hoặc nguồn xác minh, người yêu cầu và thời điểm tiếp nhận.
- Người kiểm tra, người phê duyệt và thời điểm có hiệu lực.
- Những sản phẩm hoặc vai trò bị ảnh hưởng và các bước cập nhật còn chờ xử lý.

Thông tin liên hệ có thể được cập nhật trong hồ sơ dùng chung, nhưng các quyền giao dịch phải được quản lý ở quan hệ tài khoản hoặc hợp đồng. Ví dụ, thay số điện thoại không tự thay đổi người có quyền ký lệnh; thay địa chỉ của doanh nghiệp không tự thay đổi người đại diện; thay tên pháp lý không được làm mất khả năng tra cứu hợp đồng và giao dịch lịch sử.

Với thay đổi có ảnh hưởng đến quyền sở hữu hoặc nghĩa vụ, ngân hàng phải xử lý theo hồ sơ pháp lý của sản phẩm. Việc thêm đồng chủ tài khoản, thay người vay, thay người bảo lãnh hoặc thay người được ủy quyền cần có chứng từ và phê duyệt riêng. Chỉ cập nhật trường tên hoặc vai trò trong CIF là chưa đủ để thay đổi quyền và nghĩa vụ theo hợp đồng.

Khi một giao dịch đã được ghi sổ, thông tin khách hàng cập nhật sau đó không được viết đè lên chứng từ hoặc bút toán lịch sử. Báo cáo lịch sử có thể hiển thị tên hiện tại kèm thông tin định danh đã lưu tại thời điểm giao dịch theo quy tắc truy vết, nhưng phải phân biệt rõ hai mốc dữ liệu này.

## 6. Ảnh hưởng của hồ sơ dùng chung đến từng sản phẩm

| Sản phẩm hoặc nghiệp vụ | Quan hệ cần xác định | Kiểm tra và dữ liệu phải giữ riêng |
|---|---|---|
| Mở tài khoản thanh toán | Chủ tài khoản, đồng chủ tài khoản, người đại diện hoặc người được ủy quyền | Kiểm tra định danh, KYC, điều kiện mở tài khoản và thẩm quyền ký. Số tài khoản, loại tiền, trạng thái và số dư thuộc hồ sơ tài khoản. |
| Tiền gửi | Người gửi tiền, chủ sở hữu tiền gửi, người được ủy quyền nhận hoặc tất toán | Kỳ hạn, lãi suất, ngày đáo hạn, chỉ thị tái tục và điều kiện tất toán thuộc hợp đồng tiền gửi. CIF giúp nhận diện chủ thể và tổng hợp quan hệ. |
| Tín dụng | Người vay, đồng vay, người bảo lãnh, bên cung cấp tài sản bảo đảm | Hạn mức, dư nợ, lịch trả nợ, tài sản bảo đảm, điều kiện giải ngân và quyền phê duyệt thuộc hồ sơ tín dụng. Tổng hợp mức độ rủi ro phải tính theo vai trò và quy tắc hợp nhất được phê duyệt. |
| Chuyển tiền | Chủ tài khoản nguồn, người khởi tạo, người duyệt, người thụ hưởng | Lệnh chuyển tiền phải tham chiếu tài khoản nguồn, tài khoản nhận, số tiền, loại tiền, phí, mã tham chiếu và trạng thái xử lý. CIF không thay thế mã lệnh hoặc mã tài khoản. |
| Đối soát và kế toán | CIF liên quan, tài khoản kế toán, tài khoản khách hàng và giao dịch | Bút toán, ngày hạch toán, ngày giá trị, mã tham chiếu và trạng thái đối soát là dữ liệu nghiệp vụ kế toán. Hồ sơ khách hàng chỉ cung cấp chiều thông tin để tra cứu và báo cáo. |

Ngân hàng có thể cung cấp báo cáo tổng hợp quan hệ hoặc tài sản của một CIF, nhưng cần nêu rõ phạm vi. Không cộng trực tiếp các số dư khác loại tiền thành một số có thể sử dụng; không cộng tài khoản đồng sở hữu vào tài sản của từng người mà không áp dụng quy tắc phân bổ; không xem dư nợ bảo lãnh là dư nợ vay trực tiếp nếu chính sách báo cáo phân biệt hai vai trò.

Đối với tín dụng, hạn mức tổng hợp theo khách hàng hoặc nhóm khách hàng liên quan phải dựa trên định nghĩa và quy tắc hợp nhất đã được phê duyệt. Quan hệ người bảo lãnh, người đồng vay, chủ sở hữu hưởng lợi và pháp nhân liên quan có thể ảnh hưởng đến đánh giá rủi ro, nhưng không được cộng hoặc gán nghĩa vụ theo cách làm sai bản chất hợp đồng.

## 7. Liên kết hồ sơ với số dư và bút toán

Hồ sơ khách hàng cung cấp mã chủ thể để truy vấn các tài khoản và giao dịch liên quan. Số dư được xác định ở cấp tài khoản hoặc hợp đồng theo sổ cái và các khoản giữ chỗ đang có hiệu lực. Mỗi bút toán phải truy ngược được đến giao dịch, tài khoản, loại tiền, ngày hạch toán và chủ thể liên quan.

Với một lệnh chuyển tiền nội bộ, nghiệp vụ thường tạo bút toán ghi Nợ tài khoản thanh toán của bên chuyển và ghi Có tài khoản của bên nhận. Nếu có phí, phí phải được thể hiện bằng bút toán riêng hoặc dòng hạch toán có phân loại rõ. Nếu chuyển tiền liên ngân hàng, thời điểm ghi Nợ khách hàng, ghi nhận khoản phải trả thanh toán và xác nhận quyết toán phải theo mô hình hạch toán của ngân hàng. Không được coi trạng thái “đã nhận lệnh” là bằng chứng rằng tiền đã được ghi Có cho người nhận.

Các khái niệm số dư cần được phân biệt:

- **Số dư sổ cái:** số dư đã được ghi nhận bằng các bút toán đã hạch toán.
- **Số dư khả dụng:** số tiền khách hàng có thể sử dụng sau khi tính các khoản giữ chỗ, phong tỏa và hạn mức thấu chi được phép.
- **Khoản giữ chỗ:** số tiền được dành cho một giao dịch đang xử lý; chưa nhất thiết là bút toán ghi Nợ cuối cùng.
- **Bút toán đảo hoặc hoàn trả:** giao dịch kế toán mới để đảo tác động của bút toán trước theo quy trình; không xóa bút toán gốc.

Ví dụ, tài khoản có số dư sổ cái 20 triệu đồng và đang giữ chỗ 5 triệu đồng cho một lệnh chuyển tiền hợp lệ. Nếu không có hạn mức thấu chi, số dư khả dụng là 15 triệu đồng. Nếu lệnh bị từ chối trước khi hạch toán, khoản giữ chỗ phải được giải phóng. Nếu lệnh đã hạch toán rồi mới phát sinh hoàn trả, ngân hàng ghi nhận giao dịch hoàn trả hoặc bút toán đảo có tham chiếu đến giao dịch gốc; không sửa trực tiếp số dư hoặc xóa dấu vết ghi Nợ ban đầu.

## 8. Phân biệt gửi lại một lệnh và hai lệnh chuyển tiền hợp lệ

Đây là quy tắc quan trọng khi khách hàng thao tác lại do ứng dụng chậm, mất kết nối hoặc chưa nhận được thông báo kết quả. Việc hai yêu cầu có cùng CIF, cùng tài khoản nguồn, cùng người thụ hưởng và cùng số tiền chưa đủ để kết luận chúng là một lệnh. Ngân hàng phải dựa trên mã định danh của chỉ thị nghiệp vụ và bằng chứng khách hàng đã khởi tạo, xác nhận từng lệnh.

| Tình huống | Dấu hiệu nghiệp vụ | Cách xử lý đúng | Tác động số dư |
|---|---|---|---|
| Gửi lại cùng một lệnh | Cùng mã lệnh hoặc mã tham chiếu nghiệp vụ được giữ nguyên; yêu cầu sau là lần gửi lại do chưa nhận được phản hồi | Tra cứu trạng thái của lệnh đã có và trả lại kết quả hiện tại. Không tạo một lệnh mới hoặc hạch toán lần hai. Nếu nội dung gửi lại khác nội dung đã đăng ký dưới cùng mã lệnh, từ chối và đưa vào xử lý ngoại lệ. | Chỉ có tối đa một lần ghi Nợ và một bộ bút toán tương ứng cho lệnh đó. |
| Tạo hai lệnh hợp lệ | Hai mã lệnh riêng biệt; mỗi lệnh được khách hàng khởi tạo và đáp ứng xác thực, phê duyệt, hạn mức và điều kiện số dư | Xử lý từng lệnh độc lập. Nếu cả hai đều hợp lệ và đủ số dư khả dụng theo quy tắc tại thời điểm xử lý, cả hai đều được thực hiện. | Mỗi lệnh có một lần ghi Nợ riêng; tổng số tiền và phí được phản ánh đầy đủ trên tài khoản. |

Ví dụ: khách hàng tạo lệnh `TX1001` chuyển 3 triệu đồng. Ứng dụng hết thời gian chờ nên gửi lại `TX1001`. Ngân hàng phải tra cứu và trả trạng thái của `TX1001`; không ghi Nợ thêm 3 triệu đồng. Sau đó, khách hàng chủ động tạo lệnh `TX1002` cũng chuyển 3 triệu đồng đến cùng người thụ hưởng. Đây là một chỉ thị mới. Nếu lệnh `TX1002` được xác thực, được duyệt khi cần và tài khoản còn đủ số dư khả dụng, ngân hàng phải xử lý và ghi Nợ thêm 3 triệu đồng.

Không dùng CIF hoặc số tài khoản làm khóa chống gửi trùng, vì một khách hàng có thể hợp lệ khi tạo nhiều lệnh từ cùng tài khoản. Khóa nhận diện lệnh phải gắn với từng chỉ thị chuyển tiền. Cùng mã lệnh nhưng khác số tiền, tài khoản nhận hoặc nội dung trọng yếu phải được coi là xung đột dữ liệu và chuyển xử lý ngoại lệ, không âm thầm ghi đè.

## 9. Tải cao, tính đúng số dư và giao dịch chưa rõ kết quả

Khi lưu lượng giao dịch tăng cao, ngân hàng phải theo dõi độ trễ theo từng mốc nghiệp vụ: tiếp nhận lệnh, xác thực, kiểm tra hạn mức, giữ chỗ hoặc ghi Nợ, nhận phản hồi từ hệ thống thanh toán và xác nhận kết quả cuối. Ngưỡng thời gian chấp nhận được cần được quy định theo từng kênh và loại giao dịch, đồng thời đo bằng các phân vị như p95 và p99 để nhận biết nhóm giao dịch chậm. Một phản hồi tiếp nhận nhanh không được trình bày với khách hàng như xác nhận giao dịch đã hoàn tất.

Tính đúng của số dư là điều kiện bắt buộc khi nhiều lệnh cùng sử dụng một tài khoản. Việc kiểm tra số dư khả dụng và giữ chỗ hoặc ghi Nợ phải được thực hiện theo cách bảo đảm các lệnh cạnh tranh không cùng sử dụng một khoản tiền. Ví dụ, tài khoản có 5 triệu đồng khả dụng và nhận đồng thời hai lệnh độc lập, mỗi lệnh 4 triệu đồng. Nếu không có thấu chi và không có khoản tiền mới được ghi Có, tối đa một lệnh được phép sử dụng số dư đó; không được xác nhận cả hai rồi để số dư âm ngoài chính sách.

Khi chưa nhận được kết quả từ hệ thống thanh toán hoặc kết nối bị gián đoạn, trạng thái phải thể hiện rõ là **đang xử lý hoặc chưa rõ kết quả**. Nhân viên và ứng dụng cần tra cứu bằng mã lệnh gốc, đối chiếu trạng thái tại hệ thống xử lý, bút toán sổ cái và phản hồi từ đơn vị thanh toán. Không yêu cầu khách hàng tạo lệnh mới chỉ vì màn hình chưa nhận được phản hồi.

Quy trình xử lý giao dịch chưa rõ kết quả cần xác định được:

1. Lệnh đã được tiếp nhận và cấp mã tham chiếu hay chưa.
2. Tiền đã được giữ chỗ, ghi Nợ, chuyển sang tài khoản thanh toán trung gian hoặc quyết toán hay chưa.
3. Hệ thống nhận hoặc ngân hàng đối tác đã xác nhận kết quả nào.
4. Cần tiếp tục chờ, ghi nhận hoàn tất, từ chối, hoàn trả hay chuyển sang tài khoản chờ xử lý theo quy trình kế toán.
5. Ai có thẩm quyền kết luận ngoại lệ và bằng chứng nào được lưu cùng quyết định.

Đối soát cuối ngày cần so khớp danh sách lệnh, tổng số tiền, bút toán tài khoản khách hàng, bút toán tài khoản thanh toán hoặc trung gian và dữ liệu xác nhận từ mạng lưới hoặc ngân hàng đối tác. Các lệnh còn trạng thái chưa rõ phải được đưa vào danh sách ngoại lệ có người phụ trách, tuổi tồn đọng và hạn xử lý. Chỉ ghi nhận hoàn tất khi có bằng chứng phù hợp; nếu cần điều chỉnh, phải tạo bút toán điều chỉnh hoặc đảo có phê duyệt và tham chiếu đến giao dịch gốc. Không sửa tay số dư để khớp báo cáo.

## 10. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| CR-01 | Một cá nhân đã có CIF mở thêm tài khoản thanh toán và tiền gửi | Hai sản phẩm cùng liên kết đúng một CIF; mỗi sản phẩm có mã, điều kiện, trạng thái và số dư riêng. |
| CR-02 | Hai hồ sơ có tên giống nhau nhưng giấy tờ định danh khác nhau | Hệ thống không tự động hợp nhất chỉ dựa trên tên; hồ sơ được xác minh theo chứng cứ và quy tắc nhận diện. |
| CR-03 | Pháp nhân thay người đại diện | Lịch sử người đại diện được lưu; quyền ký trên từng tài khoản chỉ thay đổi sau khi hoàn tất chứng từ và phê duyệt tương ứng. |
| CR-04 | Giấy ủy quyền của một người ký lệnh hết hạn | Quyền của người đó bị ngừng trong đúng phạm vi và thời điểm hiệu lực; chủ sở hữu và số dư tài khoản không bị thay đổi. |
| CR-05 | KYC đến hạn rà soát trong khi khách hàng có nhiều sản phẩm | Trạng thái KYC và các hành động bị hạn chế được thể hiện rõ; từng sản phẩm áp dụng đúng chính sách, không tự động thay đổi trạng thái hợp đồng ngoài quy định. |
| CR-06 | Hai CIF trùng được hợp nhất sau xác minh | Các quan hệ sản phẩm được chuyển theo phê duyệt; mã cũ vẫn tra cứu được; giao dịch, bút toán và lịch sử thay đổi còn nguyên dấu vết. |
| CR-07 | Cùng một lệnh chuyển tiền được gửi lại sau khi hết thời gian chờ | Hệ thống trả trạng thái của mã lệnh gốc; tài khoản chỉ bị ghi Nợ một lần cho lệnh đó. |
| CR-08 | Khách hàng tạo hai lệnh chuyển tiền riêng biệt, cùng số tiền và cùng người thụ hưởng | Mỗi lệnh được xác thực và kiểm tra độc lập; nếu cả hai đủ điều kiện thì có hai lần ghi Nợ riêng, mỗi lần truy được đến một mã lệnh. |
| CR-09 | Hai lệnh độc lập cùng lúc cạnh tranh số dư khả dụng không đủ để thực hiện cả hai | Không có trường hợp cả hai cùng được xác nhận thành công làm vượt số dư khả dụng hoặc hạn mức được phép. |
| CR-10 | Kết nối gián đoạn sau khi lệnh đã được tiếp nhận nhưng chưa rõ kết quả hạch toán | Lệnh giữ trạng thái chưa rõ kết quả; nhân viên tra cứu và đối soát theo mã gốc; không tạo lệnh mới hoặc ghi Nợ lần hai khi chưa xác minh. |
| CR-11 | Khách hàng đổi tên sau khi đã phát sinh giao dịch | Hồ sơ hiện tại được cập nhật có chứng từ và lịch sử; giao dịch, hợp đồng và bút toán cũ vẫn truy xuất được theo dữ liệu tại thời điểm phát sinh. |
| CR-12 | Đối soát cuối ngày phát hiện lệnh chưa khớp giữa hệ thống giao dịch và sổ cái | Lệnh được đưa vào danh sách ngoại lệ; có chủ sở hữu xử lý, bằng chứng, kết luận và bút toán điều chỉnh hoặc đảo được phê duyệt nếu cần. |

Một hồ sơ khách hàng dùng chung đạt yêu cầu khi ngân hàng nhận diện nhất quán một chủ thể trên các sản phẩm, phân biệt chính xác vai trò và quyền của từng người, lưu được lịch sử thay đổi, và truy vết được từ CIF đến tài khoản, lệnh giao dịch và bút toán. Các thay đổi hồ sơ không được làm sai lệch quyền sở hữu, hạn mức, số dư hoặc lịch sử kế toán của sản phẩm liên quan.
