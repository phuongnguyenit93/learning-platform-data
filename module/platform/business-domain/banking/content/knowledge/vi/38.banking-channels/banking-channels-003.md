# Thông tin người thụ hưởng đã lưu và thay đổi thông tin nhận tiền

Thông tin người thụ hưởng đã lưu cho phép khách hàng chọn lại người nhận tiền mà không phải nhập lại toàn bộ thông tin trong mỗi lần chuyển khoản. Hồ sơ này là dữ liệu chỉ dẫn thanh toán: nó giúp xác định người nhận, ngân hàng nhận và tài khoản đích. Việc thêm, sửa hoặc khóa hồ sơ người thụ hưởng tự nó không làm phát sinh bút toán ghi Nợ tài khoản khách hàng. Bút toán chỉ phát sinh khi khách hàng lập và xác nhận một lệnh thanh toán hợp lệ.

Thay đổi số tài khoản, ngân hàng nhận hoặc tên người thụ hưởng có thể làm tiền chuyển đến một chủ thể khác. Vì vậy, ngân hàng phải xác minh yêu cầu thay đổi, kiểm tra quyền của người thao tác, lưu lịch sử phiên bản và xác định thay đổi ảnh hưởng thế nào đến lệnh chuyển đang chờ, lệnh định kỳ và mẫu thanh toán đã lập.

Ví dụ, khách hàng đã lưu người thụ hưởng Nguyễn An tại Ngân hàng A, tài khoản kết thúc bằng 4821. Người thụ hưởng thông báo đổi sang tài khoản mới kết thúc bằng 7390. Ngân hàng phải xác thực khách hàng yêu cầu thay đổi, xác minh thông tin nhận tiền theo dịch vụ hiện có, áp dụng kiểm soát bổ sung nếu rủi ro cao và thông báo kết quả. Một lệnh chuyển đã được khách hàng xác nhận trước khi thay đổi có hiệu lực phải tiếp tục tham chiếu thông tin đích đã chốt cho chính lệnh đó, theo quy tắc sản phẩm; không được âm thầm đổi đích của lệnh cũ sang tài khoản mới.

Bài học tập trung vào hồ sơ người thụ hưởng, xác minh khi thêm/sửa, thẩm quyền cá nhân và doanh nghiệp, trạng thái và hiệu lực, tác động đến lệnh chờ/lệnh định kỳ, bút toán chuyển tiền, retry và đối soát. Không đi vào phương pháp BA hoặc kiến trúc kỹ thuật chung.

## 1. Phân biệt hồ sơ người thụ hưởng với lệnh thanh toán

Hai đối tượng có vai trò khác nhau:

- **Hồ sơ người thụ hưởng đã lưu:** dữ liệu dùng lại để khách hàng chọn người nhận và điền thông tin cho lệnh mới.
- **Lệnh thanh toán:** chỉ thị cụ thể về số tiền, đồng tiền, tài khoản nguồn, người thụ hưởng, tài khoản đích, thời điểm và nội dung thanh toán.

Hồ sơ người thụ hưởng có thể được thêm, sửa, khóa hoặc xóa mà không làm phát sinh giao dịch tiền. Lệnh thanh toán phải được xác nhận theo đúng quyền, kiểm tra số dư/hạn mức và ghi nhận trạng thái riêng.

| Sự kiện | Tác động lên hồ sơ người thụ hưởng | Tác động lên tiền/sổ khoản |
|---|---|---|
| Thêm người thụ hưởng | Tạo hồ sơ mới, chờ xác minh hoặc kích hoạt | Không ghi Nợ tài khoản |
| Đổi tên hiển thị/biệt danh | Cập nhật nhãn theo quy tắc | Không thay đổi tài khoản đích; không ghi bút toán |
| Đổi số tài khoản nhận | Tạo phiên bản thông tin đích mới sau xác minh | Không tự đổi lệnh đã xác nhận; không ghi bút toán |
| Đổi ngân hàng nhận | Cập nhật định tuyến sau xác minh | Lệnh mới dùng thông tin mới khi có hiệu lực |
| Tạm khóa người thụ hưởng | Ngăn sử dụng cho lệnh mới theo phạm vi khóa | Không tự hủy giao dịch đã gửi/đã ghi sổ |
| Xóa/ẩn hồ sơ | Ngừng hiển thị hoặc ngừng sử dụng theo chính sách | Không xóa lịch sử giao dịch đã phát sinh |
| Tạo lệnh chuyển tiền | Lập chỉ thị thanh toán riêng | Có thể giữ tiền/ghi Nợ theo trạng thái và quy tắc thanh toán |

Một hồ sơ người thụ hưởng có thể được dùng trong nhiều lệnh thanh toán. Một lệnh thanh toán phải lưu được dữ liệu người thụ hưởng đã được khách hàng xác nhận tại thời điểm lập lệnh. Nếu chỉ lưu một con trỏ đến hồ sơ hiện tại mà không lưu phiên bản/thông tin đích đã chốt, việc sửa hồ sơ có thể làm thay đổi sai người nhận của lệnh cũ.

## 2. Thông tin cần lưu trong hồ sơ người thụ hưởng

Trường dữ liệu tùy kênh, loại giao dịch và thị trường. Ngân hàng cần lưu đủ để định tuyến, xác minh và tra soát; không thu thập thông tin không cần thiết cho dịch vụ.

| Nhóm thông tin | Trường thường dùng | Mục đích |
|---|---|---|
| Định danh hồ sơ | Mã người thụ hưởng, mã khách hàng sở hữu, biệt danh | Phân biệt hồ sơ và chủ hồ sơ |
| Loại người thụ hưởng | Cá nhân, doanh nghiệp, tổ chức, tài khoản của chính khách hàng | Áp dụng yêu cầu xác minh và quyền phù hợp |
| Tên người nhận | Tên chủ tài khoản hoặc tên tổ chức | Kiểm tra khớp tên nếu dịch vụ hỗ trợ |
| Tài khoản nhận | Số tài khoản, IBAN hoặc định danh tài khoản tương ứng | Xác định đích tiền |
| Ngân hàng nhận | Mã ngân hàng, mã chi nhánh/routing code nếu cần | Định tuyến thanh toán |
| Đồng tiền | Đồng tiền tài khoản/đồng tiền nhận | Kiểm tra khả năng thanh toán và quy đổi |
| Địa chỉ/quốc gia | Thông tin theo yêu cầu của chuyển tiền quốc tế | Đáp ứng định tuyến, tra soát và nghĩa vụ áp dụng |
| Quan hệ với người trả | Cá nhân, nhà cung cấp, nhân viên, người thân, tài khoản của mình | Hỗ trợ kiểm soát theo sản phẩm |
| Thông tin tham chiếu | Nội dung mặc định, mã hóa đơn hoặc mã khách hàng bên nhận | Giảm sai sót khi lập lệnh |
| Nguồn xác minh | Dịch vụ truy vấn tên, chứng từ hoặc xác nhận khác | Chứng minh thông tin đã được kiểm tra |
| Trạng thái | Nháp, chờ xác minh, hoạt động, hạn chế, tạm khóa, hết hiệu lực | Quyết định có được dùng cho lệnh mới không |
| Lịch sử | Người tạo/sửa, thời điểm, phiên bản, lý do, kết quả xác minh | Kiểm toán và tra soát |

### 2.1. Cá nhân và doanh nghiệp

Với người thụ hưởng cá nhân, thông tin thường gồm tên chủ tài khoản, số tài khoản và ngân hàng nhận. Tên hiển thị do khách hàng đặt (ví dụ “Tiền thuê nhà”) chỉ là biệt danh; không thay thế tên chủ tài khoản được ngân hàng nhận xác nhận.

Với người thụ hưởng là doanh nghiệp/tổ chức, có thể cần tên pháp lý, mã số doanh nghiệp/mã định danh, tài khoản nhận, ngân hàng nhận và người liên hệ. Việc xác minh phải dựa trên thông tin của tổ chức và chứng từ phù hợp; tên thương mại hoặc tên viết tắt không nhất thiết là tên pháp lý của chủ tài khoản.

Nếu tài khoản nhận thuộc một cá nhân nhưng khách hàng khai báo người thụ hưởng là công ty, cần làm rõ sự khác biệt trước khi lưu hoặc sử dụng theo quy tắc dịch vụ. Không tự coi người liên hệ của doanh nghiệp là chủ tài khoản.

### 2.2. Tài khoản của chính khách hàng

Một khách hàng có thể lưu tài khoản khác do chính mình sở hữu, ví dụ tài khoản tại ngân hàng khác. Hồ sơ vẫn phải được xác minh theo quy trình; không mặc định cùng tên đăng nhập đồng nghĩa tài khoản đích thuộc cùng người. Với tài khoản đồng sở hữu hoặc tài khoản doanh nghiệp có nhiều người đại diện, phải xét quyền sở hữu và quyền giao dịch theo hồ sơ hợp lệ.

### 2.3. Thông tin hiển thị và thông tin định tuyến

Biệt danh, ghi chú và ảnh đại diện (nếu kênh có) phục vụ khách hàng nhận diện hồ sơ. Số tài khoản, mã ngân hàng, tên chủ tài khoản và đồng tiền là thông tin có thể làm thay đổi nơi nhận tiền. Quy trình sửa biệt danh có thể nhẹ hơn; thay đổi thông tin định tuyến phải được xác minh lại và có thể cần phê duyệt bổ sung.

Không cho phép người dùng sửa trường tên hiển thị để che giấu kết quả tên chủ tài khoản không khớp. Kết quả xác minh và tên định tuyến cần được lưu tách biệt với biệt danh do khách hàng tự đặt.

## 3. Thêm người thụ hưởng mới

Một hồ sơ mới chỉ được dùng cho lệnh thanh toán khi đáp ứng điều kiện xác minh và trạng thái cho phép sử dụng.

### 3.1. Thông tin đầu vào

Khách hàng cung cấp:

- Loại người thụ hưởng.
- Tên người nhận/chủ tài khoản.
- Số tài khoản hoặc định danh tài khoản.
- Ngân hàng nhận và mã định tuyến cần thiết.
- Đồng tiền nhận nếu sản phẩm yêu cầu.
- Quốc gia/địa chỉ/thông tin bổ sung nếu chuyển tiền quốc tế.
- Biệt danh do khách hàng tự đặt.
- Nội dung mặc định hoặc thông tin tham chiếu nếu muốn.

Kênh phải hiển thị lại các thông tin định tuyến quan trọng để khách hàng kiểm tra trước khi lưu.

### 3.2. Xác minh thông tin

Tùy khả năng của hệ thống thanh toán và quy định, ngân hàng có thể:

- Truy vấn tên người thụ hưởng từ ngân hàng nhận/dịch vụ tra cứu tài khoản.
- Kiểm tra cấu trúc số tài khoản, mã ngân hàng và đồng tiền.
- Đối chiếu chứng từ do khách hàng cung cấp với tên và thông tin tài khoản.
- Yêu cầu xác nhận bổ sung đối với tài khoản doanh nghiệp hoặc người nhận rủi ro cao.
- Áp dụng xác thực tăng cường cho khách hàng khi thêm người thụ hưởng.

Xác thực khách hàng bằng OTP/biometric chứng minh người thao tác đã vượt qua bước xác thực theo kênh; tự nó không chứng minh tài khoản đích thuộc về người có tên được khai báo. Tương tự, kiểm tra định dạng số tài khoản không chứng minh tài khoản đang hoạt động hoặc có thể nhận tiền.

Nếu dịch vụ truy vấn tên không hỗ trợ ngân hàng nhận, không được ghi trạng thái “đã xác minh chủ tài khoản” chỉ dựa trên việc số tài khoản có định dạng hợp lệ. Cần ghi rõ loại kiểm tra đã thực hiện và giới hạn của kết quả.

### 3.3. Kết quả xác minh

| Kết quả | Xử lý hồ sơ |
|---|---|
| Tên khớp theo quy tắc dịch vụ | Có thể chuyển sang bước kích hoạt nếu các kiểm soát khác đạt |
| Tên gần khớp/khác cách viết | Hiển thị kết quả và yêu cầu khách hàng xác nhận hoặc bổ sung theo chính sách |
| Tên không khớp | Từ chối hoặc giữ chờ xử lý; không tự ghi đè tên chủ tài khoản |
| Không truy vấn được | Ghi trạng thái chưa xác minh, yêu cầu phương thức kiểm tra khác nếu cần |
| Tài khoản không tồn tại/không nhận tiền | Từ chối kích hoạt hoặc đánh dấu không hợp lệ |
| Kết quả không rõ | Giữ chờ xác minh; không cho dùng nếu chính sách yêu cầu xác minh trước |

Không được tự suy diễn “tên gần khớp” là cùng một người. Quy tắc chấp nhận tên gần khớp, viết tắt hoặc khác dấu phải được quy định theo dịch vụ và thị trường.

### 3.4. Kích hoạt và thông báo

Khi hồ sơ được phép sử dụng, ngân hàng lưu ngày giờ kích hoạt, phương thức xác minh, kết quả, người/đơn vị thực hiện và phiên bản thông tin. Khách hàng được thông báo hồ sơ đã thêm hoặc chưa thể sử dụng.

Với người thụ hưởng mới hoặc thay đổi thông tin đích có rủi ro cao, ngân hàng có thể áp dụng thời gian chờ, giới hạn giao dịch đầu tiên hoặc xác thực tăng cường. Điều kiện và thời gian phải được công bố theo chính sách; không tự đặt thời gian áp dụng giống nhau cho mọi khách hàng/sản phẩm.

## 4. Thay đổi thông tin người thụ hưởng

Không phải mọi thay đổi đều có mức rủi ro như nhau. Ngân hàng cần phân biệt thay đổi nhãn hiển thị với thay đổi làm chuyển hướng tiền.

### 4.1. Thay đổi ít ảnh hưởng đến định tuyến

Ví dụ:

- Đổi biệt danh “Nhà cung cấp A” thành “Công ty A”.
- Sửa ghi chú nội bộ.
- Sửa nội dung chuyển khoản mặc định.

Các thay đổi này không thay đổi chủ tài khoản, số tài khoản hoặc ngân hàng nhận. Vẫn cần xác thực phiên thao tác và lưu lịch sử, nhưng có thể áp dụng luồng đơn giản theo chính sách.

### 4.2. Thay đổi trọng yếu

Ví dụ:

- Đổi số tài khoản.
- Đổi IBAN hoặc mã định danh tài khoản.
- Đổi ngân hàng nhận hoặc mã định tuyến.
- Đổi tên chủ tài khoản khi có thay đổi pháp lý.
- Đổi đồng tiền nhận hoặc quốc gia nhận.
- Chuyển từ cá nhân sang tổ chức hoặc ngược lại.

Thay đổi trọng yếu phải được xác minh lại. Nếu tên chủ tài khoản thay đổi nhưng số tài khoản giữ nguyên, cần xác minh căn cứ thay đổi tên; không mặc định là sửa lỗi chính tả. Nếu số tài khoản đổi, phải xác định đó là tài khoản mới hay thay đổi thông tin của cùng một chủ thể.

### 4.3. Quy trình thay đổi

1. Xác thực khách hàng/người thao tác theo kênh.
2. Chọn hồ sơ và hiển thị thông tin hiện tại để khách hàng nhận biết.
3. Nhập thông tin mới và lý do thay đổi nếu chính sách yêu cầu.
4. Kiểm tra trường nào thay đổi và phân loại mức độ rủi ro.
5. Xác minh lại tên, số tài khoản, ngân hàng và các thông tin định tuyến liên quan.
6. Thực hiện phê duyệt bổ sung nếu thuộc nhóm cần maker-checker hoặc cấp có thẩm quyền.
7. Tạo phiên bản thông tin mới, xác định thời điểm hiệu lực và trạng thái.
8. Thông báo khách hàng và các bên được phép nhận thông báo theo quy định.
9. Kiểm tra các lệnh chờ/lệnh định kỳ bị ảnh hưởng và xử lý theo điều khoản, chỉ thị khách hàng.

Không sửa trực tiếp bản ghi đang được tham chiếu bởi lệnh đã xác nhận. Hồ sơ mới phải có phiên bản riêng; lịch sử cũ được giữ để giải thích giao dịch trước đó.

## 5. Quyền thao tác và phê duyệt

Quyền thêm/sửa người thụ hưởng phụ thuộc loại khách hàng, kênh, hạn mức và thỏa thuận sử dụng dịch vụ.

### 5.1. Khách hàng cá nhân

Khách hàng cá nhân có thể tự thêm/sửa hồ sơ trong giới hạn kênh. Với thay đổi trọng yếu, ngân hàng có thể yêu cầu xác thực tăng cường, xác minh lại hoặc thời gian chờ. Nếu có dấu hiệu tài khoản bị chiếm quyền, ngân hàng có thể tạm dừng thay đổi hoặc khóa khả năng chuyển tiền theo quy trình bảo vệ khách hàng.

### 5.2. Khách hàng doanh nghiệp

Doanh nghiệp có thể phân quyền người lập và người duyệt danh sách người thụ hưởng:

- Người lập tạo mới hoặc sửa thông tin.
- Người kiểm tra xác minh chứng từ và thông tin định tuyến.
- Người duyệt chấp thuận kích hoạt theo ma trận thẩm quyền.
- Người lập lệnh thanh toán chọn người thụ hưởng đã được phép sử dụng.
- Người duyệt thanh toán phê duyệt lệnh theo hạn mức riêng.

Quyền duyệt người thụ hưởng và quyền duyệt lệnh chuyển tiền là hai quyền khác nhau. Một người có quyền thêm người nhận không nhất thiết có quyền duyệt chuyển tiền đến người đó. Nếu chính sách yêu cầu tách người lập và người duyệt, một người không được tự tạo rồi tự phê duyệt thay đổi của chính mình.

### 5.3. Thay đổi người đại diện/ủy quyền

Nếu người thao tác là người đại diện hoặc người được ủy quyền, phải kiểm tra hiệu lực giấy tờ và phạm vi ủy quyền. Việc doanh nghiệp đổi nhân sự không tự động cập nhật quyền trên kênh. Cần có hồ sơ hợp lệ và ngày hiệu lực; quyền cũ chỉ bị thu hồi theo quy trình và bằng chứng được chấp thuận.

### 5.4. Kiểm soát bổ sung theo rủi ro

Ngân hàng có thể yêu cầu:

- Xác thực tăng cường khi đổi tài khoản nhận.
- Thông báo qua kênh độc lập đã đăng ký.
- Thời gian chờ trước khi cho chuyển số tiền lớn đến người nhận mới.
- Hạn mức thấp hơn cho lần chuyển đầu.
- Phê duyệt hai cấp với hồ sơ doanh nghiệp hoặc người nhận rủi ro cao.
- Kiểm tra cảnh báo gian lận, danh sách hạn chế hoặc nghĩa vụ tuân thủ có liên quan.

Các kiểm soát này phải dựa trên chính sách, mức rủi ro và quy định áp dụng. Không được dùng một bước OTP duy nhất như bằng chứng đã xác minh chủ tài khoản hoặc quyền đại diện doanh nghiệp.

## 6. Trạng thái và vòng đời hồ sơ người thụ hưởng

Hồ sơ cần trạng thái rõ ràng để quyết định có thể chọn cho lệnh mới hay không.

| Trạng thái | Ý nghĩa | Có dùng cho lệnh mới? |
|---|---|---|
| Nháp | Khách hàng đang nhập, chưa gửi xác minh | Không |
| Chờ xác minh | Đã gửi thông tin nhưng chưa có kết quả đủ điều kiện | Theo chính sách; mặc định không nếu yêu cầu xác minh trước |
| Chờ duyệt | Đã xác minh nhưng cần người/cấp khác phê duyệt | Không |
| Hoạt động | Hồ sơ đã đáp ứng điều kiện sử dụng | Có, trong phạm vi dịch vụ |
| Hạn chế | Có giới hạn về số tiền/kênh/thời gian | Chỉ trong phạm vi được phép |
| Tạm khóa | Tạm dừng sử dụng do yêu cầu hoặc rủi ro | Không |
| Không hợp lệ | Thông tin không đáp ứng điều kiện | Không |
| Hết hiệu lực | Thông tin/giấy tờ hoặc quyền sử dụng đã hết hạn | Không |
| Đã thay thế | Có phiên bản mới thay thế | Không dùng cho lệnh mới; vẫn tra cứu lịch sử |
| Đã xóa/ẩn | Không còn hiển thị/sử dụng theo chính sách | Không; giữ dữ liệu lịch sử theo quy định |

Trạng thái hồ sơ không phải trạng thái giao dịch. Một người thụ hưởng bị khóa sau khi lệnh chuyển tiền đã được gửi không tự động làm lệnh đó thất bại hoặc bị hoàn. Lệnh phải được theo dõi theo trạng thái riêng của hệ thống thanh toán.

## 7. Phiên bản thông tin và hiệu lực thay đổi

Mỗi lần thay đổi thông tin định tuyến phải tạo dấu vết phiên bản:

- Mã hồ sơ người thụ hưởng.
- Số phiên bản.
- Thông tin trước và sau thay đổi theo cách lưu trữ được phép.
- Trường nào thay đổi.
- Người yêu cầu, người lập, người duyệt.
- Thời điểm yêu cầu, xác minh, phê duyệt và hiệu lực.
- Nguồn xác minh và kết quả.
- Lý do thay đổi.
- Trạng thái và phạm vi sử dụng.

### 7.1. Thời điểm hiệu lực

Thời điểm hiệu lực phải được xác định rõ. Có thể là ngay sau khi phê duyệt, sau thời gian chờ hoặc tại ngày/giờ được thỏa thuận. Không dùng ngày tạo bản ghi làm ngày hiệu lực nếu còn bước xác minh hoặc phê duyệt.

Ví dụ:

| Sự kiện | Thời điểm |
|---|---|
| Khách hàng gửi yêu cầu đổi số tài khoản | 09:00 |
| Xác minh tài khoản mới hoàn tất | 09:03 |
| Người duyệt chấp thuận | 09:10 |
| Hết thời gian chờ theo chính sách | 15:10 |
| Phiên bản mới được phép dùng | 15:10 |

Trước 15:10, lệnh mới phải tuân theo trạng thái và chính sách của phiên bản cũ; nếu phiên bản cũ bị khóa thì không được sử dụng. Sau 15:10, lệnh mới có thể chọn phiên bản mới. Mốc thời gian chỉ là ví dụ minh họa, không phải thời gian chờ bắt buộc.

### 7.2. Lệnh đã xác nhận trước khi đổi thông tin

Một lệnh thanh toán đã được khách hàng xác nhận phải giữ thông tin người nhận đã chốt cho lệnh đó, bao gồm số tài khoản, ngân hàng nhận, tên người nhận, đồng tiền và các trường định tuyến cần thiết. Sửa hồ sơ người thụ hưởng không được âm thầm thay đổi đích của lệnh đã xác nhận.

Nếu lệnh chưa được gửi đi và khách hàng muốn dùng thông tin mới, phải có thao tác sửa/hủy lệnh rõ ràng và xác nhận lại theo quy trình. Nếu lệnh đã gửi vào hệ thống thanh toán, việc sửa hoặc thu hồi phụ thuộc khả năng và quy tắc của kênh; không sửa đích bằng cách thay hồ sơ lưu.

### 7.3. Lệnh định kỳ và lệnh đặt lịch

Với lệnh định kỳ, ngân hàng phải quy định lệnh tương lai:

- Dùng phiên bản người thụ hưởng tại thời điểm khách hàng tạo lịch; hoặc
- Lấy phiên bản đang hoạt động tại mỗi ngày thực hiện; hoặc
- Yêu cầu khách hàng xác nhận lại khi thông tin định tuyến thay đổi.

Quy tắc này phải rõ với khách hàng. Nếu người thụ hưởng bị khóa hoặc thay đổi số tài khoản trước ngày chạy lịch, hệ thống phải áp dụng đúng chính sách: tạm dừng lệnh, yêu cầu xác nhận lại hoặc dùng phiên bản mới nếu khách hàng đã cho phép. Không tự chuyển tiền vào tài khoản mới chỉ vì hồ sơ đã được cập nhật.

## 8. Tác động đến lệnh chuyển tiền và bút toán

Hồ sơ người thụ hưởng là dữ liệu tham chiếu. Bản thân việc thêm/sửa hồ sơ không làm thay đổi số dư tài khoản nguồn, số dư người thụ hưởng hoặc hạn mức chuyển tiền.

Khi khách hàng tạo lệnh chuyển tiền, ngân hàng kiểm tra:

- Người thụ hưởng đang ở trạng thái được phép sử dụng.
- Thông tin đích của lệnh khớp phiên bản đã chọn và được khách hàng xác nhận.
- Tài khoản nguồn thuộc khách hàng và đủ số dư khả dụng.
- Hạn mức theo kênh, người dùng, người thụ hưởng và loại giao dịch.
- Quyền phê duyệt của khách hàng cá nhân/doanh nghiệp.
- Các kiểm soát bổ sung áp dụng cho người thụ hưởng mới/thay đổi.

### 8.1. Ví dụ lệnh chuyển khoản

Khách hàng có tài khoản VND với số dư khả dụng 50.000.000 VND. Khách hàng chọn người thụ hưởng đã lưu và xác nhận chuyển 12.000.000 VND.

Khi lệnh được chấp nhận và ghi Nợ theo quy tắc sản phẩm:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 12.000.000 | |
| Tài khoản thanh toán/clearing chuyển đi | | 12.000.000 |

Nếu có phí chuyển tiền 5.000 VND thu riêng, hạch toán phí theo biểu phí và chính sách kế toán. Việc hồ sơ người thụ hưởng được lưu từ trước không tạo bút toán. Khi bên nhận được ghi Có, ngân hàng nhận thực hiện hạch toán theo luồng thanh toán tương ứng.

### 8.2. Sửa hồ sơ sau khi lệnh đã ghi Nợ

Nếu khách hàng sửa số tài khoản người thụ hưởng sau khi lệnh 12 triệu đã được gửi:

- Lệnh cũ vẫn tham chiếu số tài khoản đích đã xác nhận.
- Phiên bản hồ sơ mới áp dụng cho lệnh mới theo ngày hiệu lực.
- Không ghi thêm hoặc đảo bút toán chỉ vì hồ sơ thay đổi.
- Nếu khách hàng muốn thu hồi lệnh cũ, phải tạo yêu cầu tra soát/thu hồi riêng; kết quả phụ thuộc trạng thái thanh toán và ngân hàng nhận.

Nếu lệnh cũ đã chuyển thành công đến tài khoản cũ, thay đổi hồ sơ không làm tiền tự chuyển sang tài khoản mới.

## 9. Thay đổi người thụ hưởng và các lệnh đang chờ

Khi thay đổi thông tin, phải rà soát các giao dịch có liên quan nhưng xử lý riêng theo trạng thái:

| Trạng thái lệnh | Cách xử lý khi hồ sơ người thụ hưởng thay đổi |
|---|---|
| Chưa lập lệnh | Lệnh mới dùng phiên bản đang có hiệu lực |
| Đang soạn, chưa xác nhận | Hiển thị thông tin mới; khách hàng kiểm tra và xác nhận lại |
| Đã xác nhận, chưa gửi | Theo quy tắc đã công bố; nếu đích thay đổi phải yêu cầu sửa/hủy và xác nhận lại |
| Đã gửi, đang xử lý | Giữ thông tin đích đã chốt; tra soát/thu hồi nếu có căn cứ |
| Đã ghi Nợ, chờ thanh toán | Không tự đổi đích; theo dõi trạng thái lệnh và xử lý thu hồi riêng |
| Thành công | Giữ nguyên lịch sử và chứng từ người nhận đã dùng |
| Thất bại/đã hoàn tiền | Ghi nhận kết quả; lệnh mới phải dùng thông tin đang có hiệu lực |
| Lệnh định kỳ tương lai | Áp dụng quy tắc phiên bản của lệnh định kỳ; có thể cần tạm dừng/xác nhận lại |

Khóa người thụ hưởng có thể ngăn tạo lệnh mới nhưng không tự động hủy mọi lệnh đang chạy. Nếu ngân hàng cần dừng lệnh đã gửi vì rủi ro gian lận, phải dùng quy trình chặn/thu hồi thanh toán phù hợp, lưu căn cứ và theo dõi kết quả.

## 10. Rủi ro và kiểm soát khi thay đổi thông tin nhận tiền

Thay đổi thông tin người thụ hưởng có thể bị lợi dụng trong các tình huống lừa đảo:

- Kẻ gian chiếm quyền truy cập và thay số tài khoản nhận.
- Khách hàng nhận email/tin nhắn giả mạo yêu cầu đổi tài khoản nhà cung cấp.
- Nhân viên doanh nghiệp bị lừa sửa thông tin tài khoản đối tác.
- Người dùng đổi tên hiển thị để che giấu sự không khớp của chủ tài khoản.
- Kẻ gian thêm người thụ hưởng mới rồi chuyển tiền ngay.
- Thông tin tài khoản bị thay đổi trong lúc một lệnh thanh toán đang chờ.

Kiểm soát có thể gồm:

- Xác thực tăng cường khi thay đổi thông tin định tuyến.
- Xác minh tên chủ tài khoản qua dịch vụ phù hợp nếu có.
- Thông báo thay đổi qua kênh độc lập đã đăng ký.
- Thời gian chờ hoặc hạn mức thấp cho lần chuyển đầu sau thay đổi.
- Phê duyệt hai cấp với khách hàng doanh nghiệp.
- Kiểm tra bất thường về thiết bị, địa chỉ truy cập, thời gian và mẫu giao dịch theo chính sách.
- Tạm khóa hồ sơ hoặc lệnh mới khi có cảnh báo đáng tin cậy, đồng thời có quy trình xác minh/giải tỏa.

Không dùng việc gửi thông báo như bằng chứng khách hàng đã nhận và hiểu thay đổi. Không dùng việc khách hàng nhập OTP để kết luận tài khoản nhận thuộc đúng người nếu dịch vụ xác minh chủ tài khoản chưa thực hiện.

## 11. Xử lý sai thông tin người thụ hưởng

Khi phát hiện sai số tài khoản, sai ngân hàng hoặc tên người nhận không khớp, cách xử lý phụ thuộc trạng thái giao dịch:

### 11.1. Lệnh chưa gửi

- Dừng xác nhận/gửi lệnh.
- Hiển thị trường sai và yêu cầu khách hàng sửa.
- Xác minh lại thông tin định tuyến nếu thay đổi trọng yếu.
- Lập lệnh mới hoặc yêu cầu khách hàng xác nhận lại.

### 11.2. Lệnh đã gửi nhưng chưa quyết toán

- Tạo yêu cầu tra soát/thu hồi theo quy tắc của kênh.
- Liên hệ ngân hàng nhận qua kênh nghiệp vụ.
- Theo dõi trạng thái yêu cầu và thời hạn phản hồi.
- Không hứa chắc thu hồi thành công khi ngân hàng nhận chưa xác nhận.

### 11.3. Lệnh đã ghi Có người nhận

Ngân hàng xử lý theo quy trình tra soát, yêu cầu hoàn trả hoặc tranh chấp. Việc sửa hồ sơ người thụ hưởng không tự thu hồi được tiền đã ghi Có. Nếu tiền được hoàn, phải có giao dịch hoàn/ghi Có lại tài khoản khách hàng theo kết quả và phí hợp lệ.

### 11.4. Tên chủ tài khoản không khớp

Nếu dịch vụ trả về tên khác với tên khách hàng nhập:

- Không tự ghi đè tên được xác minh bằng biệt danh.
- Hiển thị cảnh báo theo chính sách và cho khách hàng quyết định tiếp tục hay hủy nếu được phép.
- Với mức không khớp nghiêm trọng hoặc dấu hiệu rủi ro, chặn và yêu cầu xác minh bổ sung.
- Lưu kết quả tra cứu, thông tin khách hàng đã thấy và quyết định tiếp tục/hủy.

## 12. Phân biệt retry một lệnh chuyển với hai lệnh hợp lệ cùng trừ tiền

Một khách hàng có thể bấm nút chuyển tiền nhiều lần do ứng dụng chậm hoặc không nhận được phản hồi. Ngân hàng phải phân biệt việc gửi lại cùng lệnh với hai chỉ thị chuyển tiền riêng biệt.

**Retry cùng lệnh:** cùng mã yêu cầu gốc/idempotency key, cùng tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền, nội dung và chỉ thị đã xác thực. Lần gửi lại phải truy vấn hoặc tiếp tục trạng thái lệnh gốc; không giữ tiền, ghi Nợ, thu phí hoặc chuyển tiền lần thứ hai.

**Hai lệnh hợp lệ:** khách hàng xác nhận hai chỉ thị riêng, mỗi lệnh có mã riêng. Cùng tài khoản nguồn có thể bị trừ hai lần nếu khách hàng thực sự xác nhận hai khoản chuyển độc lập, số dư và hạn mức cho phép. Cùng người thụ hưởng và cùng số tiền không đủ để kết luận hai lệnh là trùng.

| Dấu hiệu | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Mã yêu cầu gốc | Cùng mã | Hai mã riêng |
| Chỉ thị khách hàng | Một chỉ thị được gửi lại | Hai chỉ thị xác nhận độc lập |
| Người thụ hưởng | Cùng dữ liệu đích đã chốt | Có thể cùng người nhận hoặc khác |
| Giữ tiền/ghi Nợ | Một lần | Mỗi lệnh một lần |
| Phí chuyển tiền | Thu một lần theo lệnh gốc | Thu theo từng lệnh nếu biểu phí quy định |
| Trạng thái | Một kết quả cuối cho lệnh gốc | Hai kết quả độc lập |
| Đối soát | Mọi lần gửi nối về mã gốc | Đối chiếu từng mã lệnh và bút toán |

Ví dụ, khách hàng gửi lệnh A chuyển 5 triệu đồng đến người thụ hưởng X. Ứng dụng timeout nhưng ngân hàng đã ghi Nợ. Khách hàng bấm gửi lại đúng chỉ thị A: đây là retry, không được ghi Nợ lần hai. Nếu khách hàng sau đó chủ động lập lệnh B chuyển thêm 5 triệu đồng đến X với xác nhận độc lập, đây là lệnh thứ hai hợp lệ nếu số dư, hạn mức và kiểm soát đều đạt.

Không kết luận hai lệnh là retry chỉ vì cùng tài khoản nguồn, người thụ hưởng và số tiền. Cũng không coi hai thông điệp là hai lệnh hợp lệ chỉ vì mã truyền tải khác nhau nếu chúng cùng xuất phát từ một chỉ thị gốc.

## 13. Timeout và trạng thái giao dịch chưa rõ

Timeout có thể xảy ra sau khi khách hàng xác nhận, sau khi tài khoản nguồn bị ghi Nợ, hoặc sau khi ngân hàng gửi lệnh sang hệ thống thanh toán. Không được yêu cầu khách hàng gửi lại một lệnh mới trước khi tra cứu trạng thái gốc.

Thông tin cần tra cứu:

- Mã yêu cầu gốc và mã lệnh thanh toán.
- Mã người thụ hưởng và phiên bản thông tin đã dùng.
- Tài khoản nguồn, số tiền, đồng tiền và phí.
- Thời điểm xác nhận, thời điểm ghi Nợ và ngày giá trị.
- Mã tham chiếu ngân hàng nhận/clearing/settlement.
- Trạng thái tại hệ thống thanh toán và ngân hàng nhận.
- Bút toán Nợ/Có, tài khoản trung gian và khoản chờ.
- Lịch sử gửi lại và các phản hồi nhận được.

### 13.1. Trạng thái hồ sơ và trạng thái lệnh

Hồ sơ người thụ hưởng có trạng thái riêng; lệnh chuyển tiền có trạng thái riêng:

- Hồ sơ: nháp, chờ xác minh, chờ duyệt, hoạt động, hạn chế, tạm khóa, hết hiệu lực, đã thay thế.
- Lệnh: mới tạo, chờ duyệt, đã xác nhận, đang xử lý, đã ghi Nợ, đã gửi, thành công, thất bại, đang tra soát, đã hoàn.

Hồ sơ hoạt động không chứng minh lệnh đã thanh toán. Hồ sơ bị khóa sau khi lệnh đã gửi không chứng minh lệnh thất bại. Cần tra cứu trạng thái của cả hai đối tượng và liên kết đúng phiên bản.

### 13.2. Quy tắc xử lý kết quả

- Nếu lệnh đã thành công: giữ bút toán và dữ liệu người nhận của lệnh gốc; không gửi lại.
- Nếu lệnh thất bại cuối cùng và tiền đã hoàn: ghi nhận hoàn tiền, giải phóng khoản giữ và cho phép khách hàng tạo lệnh mới.
- Nếu tiền đã bị ghi Nợ nhưng chưa có kết quả: giữ trạng thái tra soát; không ghi Nợ lần hai.
- Nếu ngân hàng nhận đã ghi Có sai tài khoản: mở tra soát/thu hồi; không sửa hồ sơ người thụ hưởng để coi như tiền đã chuyển đúng.

## 14. Bảo vệ dữ liệu và lịch sử thay đổi

Thông tin tài khoản nhận tiền là dữ liệu nhạy cảm về giao dịch. Ngân hàng cần giới hạn người được xem/sửa và hiển thị vừa đủ cho khách hàng nhận diện:

- Che bớt số tài khoản trên màn hình danh sách; hiển thị đầy đủ khi khách hàng cần xác nhận và đã xác thực.
- Không đưa toàn bộ số tài khoản vào thông báo SMS/email nếu không cần thiết.
- Chỉ nhân sự có nhiệm vụ mới được xem/sửa thông tin chi tiết.
- Lưu người thao tác, thời điểm, lý do, trường thay đổi và kết quả phê duyệt.
- Giữ lịch sử phiên bản phục vụ tra soát theo thời hạn lưu trữ áp dụng.
- Không cho phép sửa/xóa lịch sử giao dịch đã ghi sổ.

Nếu khách hàng yêu cầu xóa người thụ hưởng, ngân hàng có thể ẩn hoặc ngừng sử dụng hồ sơ theo chính sách, nhưng vẫn phải giữ dữ liệu cần thiết để tra soát giao dịch cũ và đáp ứng nghĩa vụ lưu trữ. Việc xóa khỏi danh sách hiển thị không được xóa chứng từ người nhận của lệnh đã phát sinh.

## 15. Ngoại lệ nghiệp vụ

| Ngoại lệ | Rủi ro | Cách xử lý |
|---|---|---|
| Số tài khoản sai định dạng | Lệnh không định tuyến được | Kiểm tra cấu trúc theo ngân hàng/đồng tiền; chưa kích hoạt |
| Tên người nhận không khớp | Chuyển nhầm người | Hiển thị kết quả xác minh; chặn hoặc yêu cầu xác nhận bổ sung theo chính sách |
| Không truy vấn được tên | Hiểu nhầm là đã xác minh | Ghi rõ chưa xác minh; áp dụng phương thức khác hoặc giới hạn sử dụng |
| Khách hàng đổi biệt danh | Gây nhầm lẫn nếu ghi đè tên chủ tài khoản | Tách biệt danh với tên định danh |
| Đổi số tài khoản nhưng không xác minh lại | Tiền chuyển đến tài khoản không đúng | Tạo phiên bản mới, xác minh và duyệt trước khi kích hoạt |
| Đổi người nhận pháp lý | Hồ sơ cũ vẫn bị sử dụng | Kiểm tra chứng từ thay đổi chủ thể và hiệu lực |
| Doanh nghiệp tự duyệt thay đổi của mình trái phân quyền | Thay đổi trái thẩm quyền | Áp dụng maker-checker và ma trận quyền |
| Người được ủy quyền hết hạn | Người cũ vẫn sửa người nhận | Kiểm tra hiệu lực và phạm vi ủy quyền |
| Người thụ hưởng bị khóa khi lệnh đang xử lý | Hủy nhầm hoặc cho lệnh tiếp tục trái quy tắc | Tách trạng thái hồ sơ khỏi lệnh; xử lý lệnh theo trạng thái thanh toán |
| Lệnh định kỳ dùng phiên bản cũ | Chuyển vào tài khoản không còn phù hợp | Áp dụng quy tắc phiên bản đã công bố; yêu cầu xác nhận nếu cần |
| Lệnh cũ bị đổi đích do sửa hồ sơ | Sai người nhận và mất dấu kiểm toán | Giữ snapshot thông tin đích của lệnh đã xác nhận |
| Retry cùng lệnh | Trừ tiền và chuyển tiền hai lần | Tra cứu mã yêu cầu gốc; chỉ xử lý một lần |
| Hai lệnh hợp lệ cùng số tiền | Bị gộp nhầm thành trùng | Xác minh hai chỉ thị; kiểm tra số dư/hạn mức riêng |
| Timeout sau khi ghi Nợ | Khách hàng gửi lệnh mới và bị trừ hai lần | Tra cứu clearing/settlement và bút toán trước khi retry |
| Hồ sơ bị xóa khỏi danh sách | Không tra soát được giao dịch cũ | Giữ dữ liệu lịch sử theo chính sách lưu trữ |
| Thông báo thay đổi gửi sai kênh | Khách hàng không biết thông tin đã bị đổi | Dùng kênh liên hệ đã đăng ký và lưu kết quả gửi |

## 16. Đối soát hồ sơ người thụ hưởng và lệnh thanh toán

Đối soát cần xác định đúng phiên bản người thụ hưởng được dùng và chứng minh tiền đã đi đến đúng đích được khách hàng xác nhận.

### 16.1. Đối soát hồ sơ

- Mã hồ sơ và chủ sở hữu hồ sơ.
- Loại người thụ hưởng và tên định danh.
- Số tài khoản, ngân hàng nhận, đồng tiền và mã định tuyến.
- Kết quả xác minh và nguồn xác minh.
- Phiên bản, ngày tạo, ngày phê duyệt và ngày hiệu lực.
- Người lập, người duyệt, lý do thay đổi và thông báo.
- Trạng thái hiện tại và lịch sử trạng thái.

### 16.2. Đối soát lệnh

- Mã lệnh và mã yêu cầu gốc.
- Phiên bản người thụ hưởng/snapshot thông tin đích.
- Tài khoản nguồn, số tiền, đồng tiền và phí.
- Chỉ thị và bằng chứng xác nhận của khách hàng.
- Quyền phê duyệt, hạn mức và kết quả kiểm soát.
- Bút toán ghi Nợ, tài khoản trung gian và ngày giá trị.
- Mã tham chiếu thanh toán, trạng thái ngân hàng nhận.
- Kết quả thành công/thất bại/hoàn/tra soát.

### 16.3. Ví dụ đối soát thay đổi tài khoản

Khách hàng có phiên bản 1 của người thụ hưởng với tài khoản kết thúc 4821. Lúc 10:00 khách hàng xác nhận lệnh chuyển 12 triệu đồng; lệnh được gửi đi lúc 10:01. Lúc 10:05 phiên bản 2 với tài khoản kết thúc 7390 được phê duyệt và có hiệu lực.

Kết quả đối soát phải thể hiện:

- Lệnh 10:00 dùng phiên bản 1, tài khoản đích 4821.
- Phiên bản 2 chỉ áp dụng cho lệnh mới sau 10:05.
- Bút toán và trạng thái của lệnh 10:00 không bị thay đổi do cập nhật hồ sơ.
- Nếu khách hàng muốn chuyển lại vào tài khoản 7390, phải tạo lệnh mới sau khi kiểm tra kết quả lệnh cũ và tránh thanh toán trùng.

## 17. Yêu cầu khi tải cao

Trong giờ cao điểm, doanh nghiệp có thể tải lên nhiều người thụ hưởng, sửa hàng loạt thông tin nhà cung cấp hoặc gửi nhiều lệnh thanh toán. Ngân hàng phải giữ đúng quyền, phiên bản, trạng thái và số dư.

- **Độ trễ xác minh:** đo thời gian từ khi gửi yêu cầu thêm/sửa đến khi có kết quả xác minh và phê duyệt; theo dõi SLA, p95/p99 và số hồ sơ chờ quá hạn.
- **Độ trễ kích hoạt:** đo thời gian từ khi phê duyệt đến khi phiên bản mới được phép sử dụng; mọi kênh phải áp dụng cùng thời điểm hiệu lực.
- **Tính nhất quán phiên bản:** lệnh đã xác nhận giữ snapshot người nhận cũ; lệnh mới chỉ dùng phiên bản đang có hiệu lực.
- **Kiểm soát đồng thời:** nhiều người trong doanh nghiệp sửa cùng hồ sơ phải tránh ghi đè thay đổi đã được duyệt; thay đổi cần được phân biệt theo phiên bản.
- **Không ảnh hưởng số dư do sửa hồ sơ:** thêm/sửa/khóa người thụ hưởng không tạo bút toán tiền hoặc giải phóng khoản giữ của lệnh đang xử lý.
- **Retry an toàn:** gửi lại cùng mã lệnh không tạo lần trích tiền, phí hoặc thanh toán thứ hai.
- **Hai lệnh độc lập:** mỗi lệnh được kiểm tra số dư khả dụng và hạn mức mới nhất; không dùng cùng một số dư cũ để chấp nhận vượt khả năng thanh toán.
- **Kết quả chưa rõ:** tra cứu mã lệnh, snapshot người nhận, sao kê, tài khoản trung gian, clearing/settlement và phản hồi ngân hàng nhận trước khi gửi lại.
- **Thông báo:** khách hàng/doanh nghiệp nhận thông tin thay đổi và cảnh báo rủi ro theo kênh đã đăng ký; không để thông báo gửi trễ khiến người dùng không nhận biết thay đổi bất thường.
- **Đối soát:** phát hiện lệnh dùng phiên bản không còn hiệu lực, hồ sơ bị khóa nhưng vẫn cho tạo lệnh mới hoặc lệnh đã ghi Nợ nhưng chưa có kết quả cuối.

SLA cần tách thời gian xác minh hồ sơ, phê duyệt, kích hoạt phiên bản, xác nhận lệnh, ghi Nợ và hoàn tất thanh toán. Phản hồi đã lưu người thụ hưởng không phải bằng chứng lệnh chuyển tiền đã thành công.

## 18. Tiêu chí nghiệm thu nghiệp vụ

Chức năng lưu và thay đổi thông tin người thụ hưởng được nghiệm thu khi đáp ứng:

1. **Đúng chủ hồ sơ:** mỗi hồ sơ liên kết đúng khách hàng cá nhân/doanh nghiệp sở hữu.
2. **Đủ trường định tuyến:** tên chủ tài khoản, số tài khoản/IBAN, ngân hàng, mã định tuyến và đồng tiền được lưu theo loại dịch vụ.
3. **Tách biệt danh:** tên hiển thị do khách hàng đặt không thay thế tên chủ tài khoản đã xác minh.
4. **Xác minh đúng bản chất:** phân biệt xác thực khách hàng, kiểm tra định dạng và xác minh chủ tài khoản.
5. **Tên không khớp:** có quy tắc xử lý tên khớp/gần khớp/không khớp/không truy vấn được; không tự ghi đè kết quả xác minh.
6. **Đúng quyền cá nhân:** chỉ chủ tài khoản hoặc người được ủy quyền hợp lệ được thêm/sửa theo kênh.
7. **Đúng quyền doanh nghiệp:** quyền lập, kiểm tra, duyệt người thụ hưởng và duyệt lệnh thanh toán được phân biệt.
8. **Thay đổi trọng yếu được xác minh lại:** đổi số tài khoản, ngân hàng, tên pháp lý, đồng tiền hoặc quốc gia phải qua kiểm soát phù hợp.
9. **Phiên bản mới:** mỗi thay đổi định tuyến tạo phiên bản có người thao tác, thời điểm, lý do, kết quả xác minh và ngày hiệu lực.
10. **Hiệu lực rõ:** hồ sơ chờ xác minh/chờ duyệt/hết thời gian chờ không được dùng trái chính sách.
11. **Trạng thái riêng:** trạng thái hồ sơ người thụ hưởng không bị dùng thay trạng thái lệnh thanh toán.
12. **Lệnh cũ giữ snapshot:** sửa hồ sơ không thay đổi đích của lệnh đã xác nhận/đã gửi.
13. **Lệnh định kỳ rõ quy tắc:** xác định dùng phiên bản cố định hay phiên bản hiện hành và có xác nhận lại khi thay đổi nếu cần.
14. **Khóa/xóa đúng phạm vi:** ngăn sử dụng cho lệnh mới nhưng không xóa lịch sử hoặc tự hủy lệnh đã gửi.
15. **Không phát sinh bút toán khi sửa hồ sơ:** thêm/sửa/khóa người thụ hưởng không làm thay đổi số dư/hạn mức hoặc tạo phí nếu không có giao dịch tiền riêng.
16. **Bút toán chuyển tiền đúng:** chỉ lệnh thanh toán hợp lệ mới ghi Nợ, thu phí và chuyển tiền theo trạng thái.
17. **Retry an toàn:** cùng mã yêu cầu gốc chỉ tạo một lần giữ tiền/ghi Nợ/phí/thanh toán.
18. **Hai lệnh độc lập:** hai chỉ thị được xác nhận riêng có thể cùng trừ tài khoản nếu số dư/hạn mức đủ; mỗi lệnh có mã và bút toán riêng.
19. **Timeout:** tra cứu mã gốc, snapshot người nhận, sao kê, tài khoản trung gian và clearing/settlement trước khi gửi lại.
20. **Thông báo thay đổi:** thông báo đến kênh đã đăng ký, nêu thay đổi quan trọng và kết quả xử lý.
21. **Bảo vệ dữ liệu:** che thông tin trên màn hình/danh sách theo chính sách, phân quyền truy cập và lưu trữ đúng thời hạn.
22. **Đối soát:** phiên bản người nhận, chỉ thị khách hàng, lệnh, bút toán, trạng thái ngân hàng nhận và kết quả cuối khớp.
23. **SLA tải cao:** đo p95/p99 cho xác minh, phê duyệt, kích hoạt và thanh toán; không dùng phiên bản cũ hoặc số dư cũ khi xử lý đồng thời.
24. **Lịch sử kiểm toán:** truy được ai thêm/sửa/duyệt/khóa, trường nào đổi, khi nào có hiệu lực và lệnh nào đã dùng phiên bản đó.

## 19. Bài tập tự kiểm tra

Các tình huống dưới đây độc lập; không cộng dồn dữ kiện giữa các câu:

1. Khách hàng lưu người thụ hưởng Nguyễn An với tài khoản kết thúc 4821, sau đó yêu cầu đổi sang tài khoản kết thúc 7390. Liệt kê trường phải xác minh, trạng thái cần đi qua và bằng chứng phải lưu.
2. Khách hàng đã xác nhận lệnh chuyển 12 triệu đồng trước khi phiên bản người thụ hưởng mới có hiệu lực. Xác định lệnh cũ dùng thông tin nào và cách xử lý nếu khách hàng muốn chuyển vào tài khoản mới.
3. Doanh nghiệp có người lập và người duyệt. Người lập tạo người thụ hưởng mới rồi muốn tự phê duyệt. Xác định quyền nào cần kiểm tra và trạng thái hồ sơ trong khi chờ duyệt.
4. Một lệnh chuyển 5 triệu đồng timeout sau khi tài khoản nguồn bị ghi Nợ. Khách hàng gửi lại cùng chỉ thị. Nêu mã và bằng chứng cần tra cứu để tránh trừ tiền lần hai.
5. Khách hàng sau đó chủ động xác nhận thêm một lệnh riêng 5 triệu đồng đến cùng người thụ hưởng. Xác định điều kiện để đây là lệnh thứ hai hợp lệ và cách đối soát hai lệnh.

Khi giải, cần nêu mã hồ sơ, phiên bản, tên định danh và biệt danh, số tài khoản/ngân hàng, kết quả xác minh, quyền thao tác, ngày hiệu lực, snapshot lệnh, số dư, hạn mức, bút toán và bằng chứng đối soát. Không coi thay đổi hồ sơ người thụ hưởng là giao dịch tiền và không coi hai lệnh cùng số tiền là một lệnh trùng nếu có hai chỉ thị hợp lệ riêng.

## 20. Kết luận

Hồ sơ người thụ hưởng đã lưu là dữ liệu chỉ dẫn thanh toán được tái sử dụng; thêm, sửa, khóa hoặc xóa hồ sơ không tự tạo bút toán. Thay đổi thông tin định tuyến phải được xác minh, phê duyệt theo quyền, lưu phiên bản và xác định thời điểm hiệu lực. Biệt danh khách hàng đặt phải được tách khỏi tên chủ tài khoản và dữ liệu xác minh.

Lệnh đã xác nhận phải giữ thông tin người nhận đã chốt. Lệnh định kỳ cần có quy tắc rõ về việc dùng phiên bản cũ hay phiên bản hiện hành và yêu cầu xác nhận lại. Khi retry, hai lệnh độc lập hoặc timeout, ngân hàng phải tra cứu mã yêu cầu gốc, snapshot người nhận, sao kê, tài khoản trung gian và trạng thái thanh toán trước khi gửi lại để tránh chuyển nhầm hoặc trừ tiền hai lần.
