# Nhiều người phê duyệt theo thứ tự hoặc theo tổ hợp được chấp nhận

Một giao dịch ngân hàng có thể cần nhiều người xác nhận trước khi được thực hiện. Quyền phê duyệt có thể yêu cầu người thứ nhất duyệt rồi mới đến người thứ hai, hoặc yêu cầu đủ một tổ hợp người ký mà không phụ thuộc thứ tự. Hai cách này có ý nghĩa khác nhau đối với hiệu lực ủy quyền, trạng thái giao dịch, hạn mức, thời điểm giữ tiền và quyền thực hiện.

Ngân hàng phải xác định tổ hợp phê duyệt từ hồ sơ tài khoản, văn bản ủy quyền, điều lệ/quyết định của tổ chức, hợp đồng dịch vụ và ma trận thẩm quyền đang có hiệu lực. Không suy ra “hai người bất kỳ” chỉ vì giao dịch có hai chữ ký; cũng không coi đủ số lượng người duyệt là hợp lệ nếu thiếu đúng vai trò hoặc sai thứ tự.

Phê duyệt là xác nhận giao dịch được phép tiếp tục theo quyền đã cấp. Phê duyệt không tự động đồng nghĩa với ghi Nợ, ghi Có hoặc quyết toán. Số dư chỉ thay đổi khi ngân hàng thực hiện giữ chỗ theo quy tắc sản phẩm hoặc ghi nhận bút toán hợp lệ.

Các ví dụ trong bài dùng quy tắc và số liệu giả định. Tổ hợp người ký, hạn mức, thời hạn hiệu lực, quyền ủy quyền, quy tắc giữ chỗ và bút toán thực tế phải căn cứ hồ sơ khách hàng và chính sách của ngân hàng.

## 1. Vì sao giao dịch cần nhiều người phê duyệt

Nhiều người phê duyệt thường được áp dụng với tài khoản doanh nghiệp, tài khoản đồng chủ, giao dịch giá trị lớn, thanh toán theo lô, giao dịch ngoại tệ hoặc giao dịch cần tách người lập và người kiểm soát.

Mục tiêu nghiệp vụ:

- Bảo đảm người ra lệnh có thẩm quyền đối với tài khoản và loại giao dịch.
- Kiểm soát giao dịch theo hạn mức và cấp phê duyệt.
- Thực hiện đúng điều lệ hoặc mandate do khách hàng đăng ký với ngân hàng.
- Ngăn một người tự tạo và tự duyệt giao dịch khi chính sách yêu cầu tách vai trò.
- Bảo đảm giao dịch chỉ được thực hiện khi đủ đúng số người, đúng nhóm và đúng thứ tự.
- Giữ được bằng chứng ai đã duyệt nội dung nào, vào thời điểm nào và theo văn bản nào.

Một doanh nghiệp có thể yêu cầu Giám đốc tài chính và một Giám đốc bất kỳ cùng ký. Một doanh nghiệp khác yêu cầu Kế toán trưởng duyệt trước, sau đó Tổng giám đốc duyệt. Cả hai đều là cơ chế nhiều người phê duyệt, nhưng không thể dùng chung một cách kiểm tra.

## 2. Phân biệt phê duyệt tuần tự và phê duyệt theo tổ hợp

### Phê duyệt tuần tự (sequential approval)

Người phê duyệt phải thực hiện theo thứ tự đã được quy định. Bước sau chỉ có hiệu lực khi bước trước đã hoàn tất.

Ví dụ mandate quy định:

1. Kế toán trưởng kiểm tra và duyệt.
2. Giám đốc tài chính duyệt.
3. Tổng giám đốc duyệt cuối cùng nếu giao dịch vượt ngưỡng.

Nếu Tổng giám đốc bấm duyệt trước khi Kế toán trưởng hoàn tất, hành động đó không được tính là đã hoàn thành bước cuối. Hệ thống phải chờ đúng bước hoặc ghi nhận yêu cầu duyệt sai thứ tự theo quy trình.

### Phê duyệt theo tổ hợp (combined approval)

Ngân hàng chỉ cần xác nhận đủ một tổ hợp người ký hợp lệ; thứ tự có thể không quan trọng.

Ví dụ mandate quy định:

- Một người trong nhóm A gồm Giám đốc A hoặc Giám đốc B; và
- Một người trong nhóm B gồm Giám đốc tài chính hoặc Kế toán trưởng.

Khi một người thuộc nhóm A và một người thuộc nhóm B đã duyệt cùng phiên bản giao dịch, điều kiện đủ người được đáp ứng dù ai duyệt trước.

### Các kiểu tổ hợp thường gặp

| Quy tắc | Điều kiện đạt | Ví dụ |
|---|---|---|
| All-of | Tất cả người được chỉ định phải duyệt | A và B cùng duyệt |
| Any-one | Một người bất kỳ trong nhóm được quyền duyệt | A hoặc B |
| M-of-N | Đủ M người khác nhau trong nhóm N người | Bất kỳ 2 trong 3 người A, B, C |
| One-from-each-group | Mỗi nhóm phải có ít nhất một người duyệt | Một người nhóm A và một người nhóm B |
| Ordered chain | Đủ các bước theo thứ tự bắt buộc | A rồi B rồi C |
| Combination with threshold | Tổ hợp thay đổi theo giá trị giao dịch | Dưới ngưỡng cần 1 người; từ ngưỡng trở lên cần 2 nhóm |

Các quy tắc có thể kết hợp. Ví dụ phải có một người trong nhóm A và một người trong nhóm B, đồng thời người nhóm A phải duyệt trước. Khi đó vừa có điều kiện tổ hợp vừa có điều kiện thứ tự.

Không được rút gọn “một người nhóm A và một người nhóm B” thành “bất kỳ hai người”. Nếu một cá nhân có tên trong cả hai nhóm, việc người đó có thể đáp ứng cả hai vai trò hay không phải được mandate cho phép rõ ràng; mặc định không tính một người thành hai người ký độc lập.

## 3. Mandate tài khoản là căn cứ xác định người ký

Mandate là hồ sơ ngân hàng chấp nhận về người có quyền giao dịch và cách họ phối hợp để tạo chỉ thị hợp lệ. Mandate có thể đến từ:

- Hồ sơ mở tài khoản và mẫu đăng ký chữ ký.
- Điều lệ, nghị quyết hoặc quyết định của tổ chức.
- Giấy ủy quyền và văn bản phân quyền.
- Hợp đồng sử dụng ngân hàng điện tử doanh nghiệp.
- Văn bản thay đổi người đại diện hoặc người ký.
- Quyết định hạn mức và ma trận phê duyệt theo sản phẩm.

Hồ sơ phải thể hiện ít nhất:

- Chủ tài khoản và người có quyền ký.
- Vai trò/nhóm của từng người.
- Phạm vi tài khoản và loại giao dịch được phép.
- Hạn mức theo từng người hoặc tổ hợp.
- Quy tắc thứ tự hoặc tổ hợp chữ ký.
- Điều kiện giao dịch cần phê duyệt bổ sung.
- Thời điểm bắt đầu và kết thúc hiệu lực.
- Quy tắc ủy quyền/thay thế khi người ký vắng mặt.
- Cách xử lý thay đổi hoặc thu hồi quyền.

Ngân hàng phải dùng phiên bản mandate có hiệu lực tại thời điểm giao dịch được xác nhận theo quy tắc áp dụng. Không dùng danh sách người ký cũ chỉ vì ứng dụng doanh nghiệp chưa đồng bộ hồ sơ mới.

### Ví dụ mandate tài khoản doanh nghiệp

Tài khoản thanh toán của Công ty Minh Phát đăng ký:

- Nhóm A: Giám đốc điều hành hoặc Phó giám đốc.
- Nhóm B: Giám đốc tài chính hoặc Kế toán trưởng.
- Giao dịch đến 200.000.000 VND: cần một người nhóm A và một người nhóm B.
- Giao dịch trên 200.000.000 VND: cần một người nhóm A, một người nhóm B và thêm phê duyệt của người có thẩm quyền cấp cao theo quyết định hạn mức.

Giao dịch 150.000.000 VND được duyệt bởi Giám đốc điều hành và Giám đốc tài chính là đủ theo ví dụ. Hai người nhóm A cùng duyệt không đáp ứng vì thiếu người nhóm B. Một người duyệt hai lần dưới hai tài khoản đăng nhập cũng không đáp ứng yêu cầu hai người khác nhau.

### Tài khoản đồng chủ và quy tắc “một trong hai” hoặc “cả hai”

Với tài khoản đồng chủ, hồ sơ có thể quy định một trong các dạng:

- Mỗi đồng chủ được tự mình ra lệnh.
- Cần chữ ký của tất cả đồng chủ.
- Cần một đồng chủ thuộc nhóm thứ nhất và một người thuộc nhóm thứ hai.
- Một người được quyền giao dịch thường ngày, nhưng giao dịch vượt ngưỡng cần thêm đồng chủ còn lại.

Không mặc định tài khoản có hai chủ thì mọi giao dịch đều cần hai chữ ký. Cũng không mặc định một người có thể giao dịch một mình nếu hồ sơ yêu cầu đồng thuận. Quy tắc phải được lưu theo từng tài khoản và loại giao dịch; thay đổi mandate phải có văn bản và ngày hiệu lực.

### Phê duyệt của khách hàng và phê duyệt nội bộ ngân hàng

Hai lớp phê duyệt có mục đích khác nhau:

| Lớp phê duyệt | Người thực hiện | Xác nhận điều gì? | Có thay thế lớp còn lại không? |
|---|---|---|---|
| Phê duyệt của khách hàng | Chủ tài khoản, đồng chủ, người đại diện/người ký được ủy quyền | Khách hàng đã ra chỉ thị hợp lệ theo mandate tài khoản | Không |
| Phê duyệt nội bộ ngân hàng | Giao dịch viên, kiểm soát viên, quản lý chi nhánh, cấp duyệt nghiệp vụ theo phân quyền | Ngân hàng chấp thuận ngoại lệ hoặc xác nhận điều kiện nội bộ | Không |

Ví dụ giao dịch vượt ngưỡng cần hai chữ ký của doanh nghiệp nhưng nhân viên ngân hàng đã được quản lý chi nhánh duyệt ngoại lệ phí. Phê duyệt nội bộ về phí không thay thế chữ ký thứ hai của khách hàng. Ngược lại, khách hàng đủ hai chữ ký không cho phép nhân viên bỏ qua bước kiểm soát nội bộ bắt buộc.

Phê duyệt nội bộ có thể áp dụng cho miễn/giảm phí, điều chỉnh lãi, vượt hạn mức theo thẩm quyền, sửa lỗi, hoàn/đảo giao dịch hoặc xử lý cảnh báo. Mỗi lớp phải có ma trận quyền, ngưỡng, lý do và dấu vết riêng.

## 4. Xác định điều kiện phê duyệt theo loại giao dịch và giá trị

Không phải mọi giao dịch trên một tài khoản đều có cùng quy tắc. Mandate và ma trận thẩm quyền có thể khác theo:

- Chuyển khoản nội bộ hay liên ngân hàng.
- Thanh toán trong nước hay quốc tế.
- Chuyển tiền theo lô hay từng lệnh.
- Chi lương, thuế, thanh toán nhà cung cấp hoặc giao dịch đầu tư.
- Đồng tiền và giá trị quy đổi.
- Tài khoản nguồn, tài khoản thụ hưởng và loại sản phẩm.
- Giá trị từng lệnh hay tổng giá trị lô.
- Giao dịch thường hay giao dịch rủi ro cao.

### Giá trị dùng để so ngưỡng phải được định nghĩa

Một ngưỡng có thể dựa trên:

- Số tiền chuyển cho người thụ hưởng.
- Tổng số tiền ghi Nợ tài khoản nguồn, bao gồm phí.
- Giá trị quy đổi sang đồng tiền cơ sở.
- Tổng giá trị các lệnh trong một lô.
- Tổng giá trị giao dịch trong ngày hoặc trong một khoảng thời gian.

Nếu mandate không nói rõ cơ sở tính, phải dùng quy tắc sản phẩm được phê duyệt và giải thích nhất quán. Không tự lấy số tiền chuyển trước phí trong trường hợp chính sách quy định ngưỡng dựa trên tổng số tiền ghi Nợ.

### Ví dụ theo ngưỡng

Giả sử ma trận phê duyệt:

| Giá trị chuyển | Điều kiện |
|---|---|
| Đến 50.000.000 VND | Một người nhóm A hoặc B theo mandate |
| Trên 50.000.000 đến 200.000.000 VND | Một người nhóm A và một người nhóm B |
| Trên 200.000.000 VND | Một người nhóm A, một người nhóm B và một cấp phê duyệt bổ sung |

Giao dịch 200.000.000 VND thuộc khoảng thứ hai nếu ngưỡng được định nghĩa là “đến 200 triệu”. Giao dịch 200.000.001 VND thuộc khoảng thứ ba. Phải xử lý rõ dấu bằng ở từng ngưỡng để tránh khoảng trống hoặc chồng lấn.

### Giao dịch ngoại tệ

Nếu giao dịch USD nhưng ngưỡng phê duyệt bằng VND, phải xác định nguồn tỷ giá, thời điểm quy đổi, cách làm tròn và biên độ áp dụng. Cùng một lệnh không được đổi nhóm phê duyệt chỉ vì các màn hình dùng tỷ giá khác nhau. Giá trị quy đổi phải được chốt theo quy tắc trước khi lấy chữ ký và lưu trong phiên bản giao dịch.

## 5. Tách người lập, người kiểm tra và người phê duyệt

Trong ngân hàng điện tử doanh nghiệp, người lập lệnh (maker) thường khác người phê duyệt (checker/approver). Tùy sản phẩm, có thể có thêm người kiểm tra chứng từ, người phê duyệt hạn mức hoặc người thực hiện thanh toán.

| Vai trò | Trách nhiệm | Không mặc nhiên có quyền |
|---|---|---|
| Người lập lệnh | Nhập tài khoản, người thụ hưởng, số tiền, nội dung và chứng từ | Tự phê duyệt lệnh do mình tạo nếu mandate yêu cầu tách |
| Người kiểm tra | Soát dữ liệu, hồ sơ và điều kiện trước phê duyệt | Thay đổi nội dung lệnh mà không tạo phiên bản mới |
| Người phê duyệt | Xác nhận giao dịch theo mandate và hạn mức | Ghi Nợ tài khoản hoặc bỏ qua điều kiện còn thiếu |
| Người kiểm soát ngân hàng | Kiểm tra ngoại lệ, hồ sơ hoặc phê duyệt theo thẩm quyền ngân hàng | Thay thế chữ ký khách hàng nếu không có quyền |
| Hệ thống thực hiện | Ghi sổ, gửi thanh toán và cập nhật kết quả khi đủ điều kiện | Tự bỏ qua quorum hoặc mandate |

Một người có thể giữ nhiều vai trò trong một số sản phẩm nếu chính sách cho phép. Nếu yêu cầu kiểm soát bốn mắt hoặc tách biệt nhiệm vụ, người lập không được tính vào số người duyệt. Quy tắc phải được áp dụng nhất quán trên quầy và kênh số.

Đối với phê duyệt nội bộ, phải tách người nhập yêu cầu ngoại lệ, người kiểm tra căn cứ và người có thẩm quyền duyệt. Không dùng chữ ký của khách hàng để thay thế phê duyệt nội bộ của ngân hàng; cũng không dùng phê duyệt của nhân viên để thay thế chỉ thị của khách hàng.

### Người lập không phải là người ký thứ nhất

Nếu người lập chỉ nhập dữ liệu và người ký thứ nhất là Kế toán trưởng, việc người lập bấm “gửi” không được tính là một phê duyệt. Hệ thống phải lưu riêng sự kiện tạo lệnh và sự kiện duyệt.

### Không tính một cá nhân hai lần

Một người dùng có nhiều vai trò hoặc được ủy quyền thay người khác vẫn chỉ là một cá nhân. Chỉ được tính thành nhiều vai trò nếu mandate cho phép rõ và không vi phạm yêu cầu độc lập người ký. Không dùng hai tài khoản đăng nhập của cùng một người để đạt quorum hai người.

## 6. Phê duyệt tuần tự: thứ tự và trạng thái từng bước

Với chuỗi tuần tự, mỗi bước có người/nhóm đủ điều kiện, điều kiện bắt đầu và kết quả. Bước sau chỉ mở khi bước trước hoàn tất hợp lệ.

Ví dụ quy tắc:

1. Người lập tạo lệnh.
2. Kế toán trưởng duyệt bước kiểm tra.
3. Giám đốc tài chính duyệt bước kiểm soát.
4. Lệnh chuyển sang chờ thực hiện.

| Bước | Người/nhóm | Trạng thái trước | Điều kiện chuyển bước |
|---|---|---|---|
| Tạo lệnh | Maker | Chưa có yêu cầu | Dữ liệu hợp lệ, lưu phiên bản giao dịch |
| Bước 1 | Kế toán trưởng | Chờ bước 1 | Người ký hợp lệ và mandate còn hiệu lực |
| Bước 2 | Giám đốc tài chính | Chờ bước 2 | Bước 1 đã duyệt; giao dịch không thay đổi |
| Thực hiện | Hệ thống/ngân hàng | Đủ phê duyệt | Số dư, hạn mức, tài khoản và điều kiện thanh toán còn hợp lệ |

### Duyệt sai thứ tự

Nếu Giám đốc tài chính cố duyệt trước Kế toán trưởng, hệ thống phải:

- Từ chối hành động vì chưa đến bước; hoặc
- Cho phép ghi nhận ý kiến nhưng không tính là phê duyệt có hiệu lực cho bước 2, nếu quy trình cho phép.

Không được tự động coi chữ ký đến sớm là đã duyệt trước và mở khóa bước sau. Cách xử lý phải được định nghĩa trong mandate/quy trình.

### Bước bị từ chối

Nếu Kế toán trưởng từ chối, lệnh chuyển sang trạng thái bị từ chối hoặc cần sửa theo quy tắc. Bước Giám đốc tài chính không còn đủ điều kiện để tiếp tục duyệt phiên bản đó. Không giữ chữ ký bước sau để tái sử dụng cho lệnh đã thay đổi.

### Một người không có mặt

Nếu người ký bước 2 nghỉ phép, chỉ người thay thế có văn bản ủy quyền còn hiệu lực và đúng phạm vi mới được thực hiện. Không cho phép maker tự chọn một người khác trong danh bạ để thay vị trí.

## 7. Phê duyệt theo tổ hợp: nhóm và quorum

Với phê duyệt theo tổ hợp, hệ thống cần đánh giá tập người đã duyệt có đáp ứng điều kiện hay không, bất kể thứ tự nếu mandate không quy định thứ tự.

### Ví dụ một người mỗi nhóm

Mandate quy định:

- Nhóm A: Giám đốc điều hành, Phó giám đốc.
- Nhóm B: Giám đốc tài chính, Kế toán trưởng.
- Cần ít nhất một người nhóm A và một người nhóm B.

Các tổ hợp hợp lệ:

- Giám đốc điều hành + Giám đốc tài chính.
- Giám đốc điều hành + Kế toán trưởng.
- Phó giám đốc + Giám đốc tài chính.
- Phó giám đốc + Kế toán trưởng.

Hai người nhóm A không hợp lệ. Hai người nhóm B không hợp lệ. Một người thuộc cả hai nhóm chỉ được tính cho cả hai nếu văn bản mandate nêu rõ cho phép; nếu không, phải có hai cá nhân khác nhau.

### Ví dụ hai trong ba

Mandate quy định bất kỳ hai trong ba người A, B, C được duyệt giao dịch. Khi A và B đã duyệt, quorum đạt. Nếu C cũng duyệt sau đó, hệ thống không được tạo thêm lần thực hiện hoặc ghi nhận thêm tác động tài chính.

### Quorum không đồng nghĩa đủ vai trò

Nếu chính sách yêu cầu một người từ nhóm A và một người từ nhóm B, tổng số hai chữ ký là chưa đủ để kết luận hợp lệ. Cần kiểm tra điều kiện nhóm. Tương tự, nếu cần hai người khác nhau, hai chữ ký của cùng một cá nhân qua hai thiết bị không đáp ứng.

### Tổ hợp và thứ tự có thể kết hợp

Mandate có thể yêu cầu:

- Một người nhóm A duyệt trước.
- Sau đó một người nhóm B duyệt.
- Trong nhóm B, bất kỳ một trong hai người có thẩm quyền đều được chọn.

Đây không phải tổ hợp không thứ tự hoàn toàn. Hệ thống phải kiểm tra cả thứ tự giữa nhóm và lựa chọn người trong nhóm.

## 8. Kiểm tra người phê duyệt có đủ điều kiện

Một người có tên trong danh sách chưa chắc đủ quyền duyệt giao dịch cụ thể. Cần kiểm tra:

- Danh tính người dùng đã được xác thực.
- Người dùng còn hiệu lực và chưa bị khóa quyền.
- Quyền được gắn đúng khách hàng, tài khoản và loại giao dịch.
- Quyền có hiệu lực tại thời điểm phê duyệt.
- Người dùng thuộc đúng nhóm/vị trí trong mandate.
- Hạn mức cá nhân và hạn mức tổ hợp còn phù hợp.
- Ủy quyền/thay thế còn hiệu lực và đúng phạm vi.
- Không vi phạm tách biệt người lập/người duyệt.
- Không có xung đột lợi ích hoặc điều kiện loại trừ theo chính sách.

### Người ký bị thu hồi quyền

Nếu quyền của người ký đã bị thu hồi trước khi họ duyệt, hành động phải bị từ chối. Nếu quyền bị thu hồi sau khi một giao dịch đã được duyệt nhưng trước khi thực hiện, ngân hàng phải áp dụng quy tắc về thời điểm kiểm tra lại quyền. Với giao dịch chưa thực hiện, chính sách có thể yêu cầu kiểm tra mandate lần cuối trước khi ghi sổ.

### Người ký được ủy quyền

Hồ sơ ủy quyền cần nêu người ủy quyền, người được ủy quyền, phạm vi, tài khoản, hạn mức, loại giao dịch, thời hạn và điều kiện chấm dứt. Người được ủy quyền chỉ được tính vào nhóm/vị trí được ủy quyền; không tự động thay thế mọi quyền của người ủy quyền.

### Ủy quyền hết hạn trong khi giao dịch đang chờ

Nếu người ký đã duyệt khi ủy quyền còn hiệu lực nhưng giao dịch chỉ đủ quorum sau khi ủy quyền hết hạn, phải áp dụng quy tắc hiệu lực của mandate. Ngân hàng cần xác định phê duyệt được đánh giá tại thời điểm từng chữ ký hay phải còn hiệu lực đến lúc đủ quorum/thực hiện. Không tự chọn mốc có lợi cho việc thông qua giao dịch.

## 9. Hạn mức phê duyệt và hạn mức tài khoản

Phải tách các loại hạn mức:

| Loại hạn mức | Ý nghĩa |
|---|---|
| Hạn mức người ký | Giá trị tối đa người đó được phép duyệt |
| Hạn mức tổ hợp | Giá trị tối đa mà một tổ hợp người ký có thể chấp thuận |
| Hạn mức tài khoản | Giá trị giao dịch hoặc tổng giá trị sử dụng từ tài khoản |
| Hạn mức kênh | Giới hạn của quầy/ngân hàng điện tử |
| Hạn mức ngày | Tổng giá trị giao dịch được phép trong ngày |
| Hạn mức loại giao dịch | Giới hạn riêng cho chuyển tiền, lương, ngoại tệ hoặc giao dịch khác |
| Hạn mức tín dụng/thấu chi | Khả năng sử dụng nguồn vốn vượt số dư tiền gửi nếu được cấp |

Đủ chữ ký không làm tăng hạn mức tài khoản. Ngược lại, còn hạn mức tài khoản không có nghĩa người ký đủ thẩm quyền. Giao dịch chỉ được thực hiện khi đồng thời đáp ứng cả mandate, ma trận phê duyệt, hạn mức và điều kiện số dư.

### Ví dụ hạn mức người ký và tổ hợp

Giả sử:

- Người A được duyệt tối đa 100 triệu VND.
- Người B được duyệt tối đa 300 triệu VND.
- Tổ hợp A+B được duyệt tối đa 500 triệu VND.
- Tài khoản có hạn mức giao dịch ngày còn lại 400 triệu VND.

Giao dịch 250 triệu VND cần A+B theo mandate. Dù tổ hợp có hạn mức 500 triệu, giao dịch vẫn phải được kiểm tra trên hạn mức tài khoản/ngày 400 triệu và số dư khả dụng. Không lấy hạn mức cá nhân của B 300 triệu để bỏ qua yêu cầu có A.

### Tổng giá trị lô

Nếu một lô gồm 100 lệnh, mandate có thể quy định phê duyệt theo tổng giá trị lô hoặc theo từng lệnh. Hệ thống phải biết ngưỡng áp dụng. Không chỉ kiểm tra từng lệnh dưới ngưỡng nếu tổng lô vượt ngưỡng được quy định.

Nếu lô đã được duyệt nhưng một lệnh con bị sửa hoặc bị loại, phải xác định phê duyệt lô còn hiệu lực cho các lệnh còn lại hay phải duyệt lại toàn bộ. Không tự suy ra.

## 10. Phê duyệt gắn với phiên bản nội dung giao dịch

Người ký phải biết chính xác nội dung họ đang duyệt. Mỗi lần thay đổi thông tin trọng yếu phải tạo phiên bản giao dịch mới hoặc yêu cầu duyệt lại theo quy tắc.

Thông tin trọng yếu thường gồm:

- Tài khoản nguồn.
- Người thụ hưởng và tài khoản nhận.
- Ngân hàng nhận.
- Số tiền và đồng tiền.
- Loại giao dịch và mục đích.
- Phí hoặc cách phân bổ phí nếu ảnh hưởng tổng ghi Nợ.
- Ngày giá trị/lịch thực hiện.
- Nội dung thanh toán hoặc chứng từ làm căn cứ.
- Số lượng lệnh và tổng giá trị lô.

### Thay đổi trọng yếu sau khi đã có một phần phê duyệt

Nếu người lập thay số tiền từ 100 triệu lên 180 triệu sau khi Kế toán trưởng đã duyệt, chữ ký cũ không tự động áp dụng cho nội dung mới. Phải tạo phiên bản mới và tính lại người duyệt/hạn mức. Nếu thay tài khoản thụ hưởng, phải yêu cầu xác thực và phê duyệt lại theo chính sách.

### Thay đổi không trọng yếu

Một số thay đổi định dạng hoặc ghi chú có thể không làm thay đổi nghĩa vụ tài chính. Chỉ được giữ lại chữ ký cũ nếu chính sách nêu rõ trường nào không ảnh hưởng phê duyệt và có lưu lịch sử. Không tự coi mọi thay đổi văn bản là không trọng yếu.

### Phê duyệt cũ không được tái sử dụng

Một phê duyệt đã gắn với giao dịch bị hủy hoặc phiên bản hết hiệu lực không được dùng để duyệt giao dịch mới chỉ vì số tiền giống nhau. Phải lưu phiên bản, mã phê duyệt và trạng thái hết hiệu lực.

## 11. Trạng thái giao dịch trong quá trình phê duyệt

Một chuỗi trạng thái tham khảo:

| Trạng thái | Ý nghĩa | Tác động số dư |
|---|---|---|
| Nháp | Người lập đang nhập | Không thay đổi |
| Chờ gửi | Đã lưu, chưa gửi yêu cầu phê duyệt | Không thay đổi |
| Chờ bước 1 | Chưa đủ phê duyệt tuần tự | Không ghi sổ |
| Chờ tổ hợp | Đang thiếu người/nhóm trong quorum | Không ghi sổ |
| Đã có một phần phê duyệt | Có chữ ký hợp lệ nhưng chưa đủ điều kiện | Không ghi sổ; hold chỉ nếu sản phẩm quy định |
| Đủ phê duyệt | Đáp ứng mandate và ma trận thẩm quyền | Chưa tự động đồng nghĩa đã ghi Nợ |
| Chờ kiểm tra thực hiện | Chờ kiểm tra số dư, hạn mức, tài khoản và điều kiện cuối | Có thể giữ chỗ theo quy tắc |
| Đang thực hiện | Đã bắt đầu ghi sổ/gửi thanh toán | Theo dõi trạng thái tài chính riêng |
| Đã ghi sổ/đã gửi | Bút toán hoặc lệnh thanh toán đã được tạo | Số dư thay đổi theo bút toán/hold |
| Hoàn tất | Đạt định nghĩa thành công của sản phẩm | Có kết quả tài chính cuối |
| Bị từ chối/hủy/hết hạn | Không tiếp tục thực hiện | Giải phóng hold nếu có |
| Đang tra soát | Kết quả thực hiện chưa rõ | Không gửi lặp; đối soát theo mã gốc |

Không dùng trạng thái “đã đủ chữ ký” thay cho “đã thanh toán”. Phê duyệt chỉ xác nhận quyền tiếp tục; ngân hàng vẫn phải kiểm tra các điều kiện thực hiện.

## 12. Thời điểm giữ chỗ tiền và tiêu thụ hạn mức

Quy tắc giữ chỗ phụ thuộc sản phẩm và kênh. Có ngân hàng giữ tiền ngay khi giao dịch được gửi đi, có ngân hàng chỉ giữ sau khi đủ phê duyệt, có giao dịch ghi Nợ ngay sau khi được duyệt và có giao dịch chỉ kiểm tra số dư tại thời điểm thực hiện.

Phải xác định:

- Khi nào giao dịch tiêu thụ hạn mức ngày.
- Khi nào tạo hold trên số dư khả dụng.
- Hold có bao gồm phí hay không.
- Hold tồn tại bao lâu khi chờ phê duyệt.
- Khi nào giải phóng hold nếu bị từ chối/hết hạn.
- Khi nào chuyển hold thành bút toán ghi Nợ.
- Cách xử lý khi số dư giảm do giao dịch khác trong lúc chờ đủ phê duyệt.

### Ví dụ giữ chỗ khi chờ người ký cuối

Tài khoản có số dư sổ cái 500.000.000 VND. Lệnh chuyển 120.000.000 VND, phí 5.000 VND. Chính sách giả định giữ chỗ tổng 120.005.000 VND sau khi có phê duyệt đầu tiên.

| Giai đoạn | Số dư sổ cái | Hold | Số dư khả dụng |
|---|---:|---:|---:|
| Trước lệnh | 500.000.000 | 0 | 500.000.000 |
| Có phê duyệt đầu, chờ người ký cuối và đã hold | 500.000.000 | 120.005.000 | 379.995.000 |
| Đủ phê duyệt, đang ghi sổ | 500.000.000 | 120.005.000 | 379.995.000 |
| Ghi Nợ thành công, hold được giải phóng | 379.995.000 | 0 | 379.995.000 |

Nếu ngân hàng không giữ chỗ ở giai đoạn phê duyệt, số dư khả dụng vẫn là 500 triệu cho đến khi có sự kiện giữ chỗ hoặc ghi Nợ. Ví dụ này không áp dụng cho mọi sản phẩm.

### Không giữ chỗ hoặc trừ hạn mức hai lần

Khi đủ phê duyệt và chuyển sang thực hiện, phải chuyển hold sang posting đúng một lần. Không giữ nguyên hold rồi trừ thêm số tiền tương ứng khỏi khả dụng. Không tiêu thụ hạn mức lần hai chỉ vì giao dịch đổi trạng thái từ “đủ phê duyệt” sang “đang thực hiện”.

## 13. Đủ phê duyệt nhưng giao dịch vẫn có thể không thực hiện

Sau khi đủ chữ ký, ngân hàng vẫn cần kiểm tra:

- Tài khoản còn hoạt động và được phép giao dịch.
- Không bị phong tỏa hoặc hạn chế loại giao dịch.
- Số dư khả dụng đủ hoặc hạn mức thấu chi được phép.
- Hạn mức giao dịch/ngày chưa bị vượt.
- Người thụ hưởng và thông tin thanh toán hợp lệ.
- Lệnh chưa hết hạn hoặc bị hủy.
- Không có cảnh báo cần xử lý theo quy trình kiểm soát của ngân hàng.
- Hệ thống thanh toán và tài khoản clearing sẵn sàng theo quy tắc.

Nếu số dư giảm trong lúc chờ phê duyệt, ngân hàng có thể từ chối thực hiện hoặc yêu cầu khách hàng bổ sung tiền. Đủ chữ ký không tạo quyền ghi Nợ vượt số dư.

### Ví dụ

Tài khoản có 150 triệu VND. Lệnh 120 triệu đã đủ phê duyệt nhưng không giữ chỗ. Trong lúc chờ thực hiện, khách hàng thực hiện giao dịch khác làm số dư khả dụng còn 100 triệu. Lệnh 120 triệu phải được kiểm tra lại; không tự động ghi Nợ 120 triệu chỉ vì đã đủ chữ ký.

## 14. Bút toán phê duyệt và bút toán thực hiện

Sự kiện phê duyệt thường được lưu trong hồ sơ kiểm soát/audit, không phải bút toán tiền. Bút toán phát sinh khi ngân hàng giữ tiền theo cơ chế kế toán, ghi Nợ/Có hoặc quyết toán.

### Chỉ phê duyệt, chưa giữ tiền

Khi người ký cuối cùng phê duyệt, hồ sơ giao dịch đổi sang đủ điều kiện thực hiện. Không ghi Nợ tài khoản khách hàng chỉ vì có chữ ký cuối.

### Có hold nhưng chưa ghi sổ

Hold làm giảm số dư khả dụng. Tùy hệ thống, đây có thể là trạng thái hạn chế số dư hoặc tài khoản theo dõi ngoài sổ; không mặc định là bút toán ghi Nợ tiền gửi.

### Ghi Nợ chuyển khoản liên ngân hàng

Với lệnh 120.000.000 VND và phí 5.000 VND, bút toán minh họa khi ghi Nợ:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng – tài khoản nguồn | Nợ | 120.000.000 VND |
| Phải trả thanh toán liên ngân hàng/clearing | Có | 120.000.000 VND |
| Tiền gửi khách hàng – tài khoản nguồn | Nợ | 5.000 VND |
| Thu nhập phí/phải thu phí | Có | 5.000 VND |

Khi quyết toán:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Phải trả thanh toán liên ngân hàng/clearing | Nợ | 120.000.000 VND |
| Tiền thanh toán tại ngân hàng khác/nostro | Có | 120.000.000 VND |

Chiều tài khoản cụ thể phụ thuộc hệ thống tài khoản. Điểm kiểm soát là bút toán phải gắn cùng mã giao dịch và chỉ ghi một lần sau khi điều kiện phê duyệt và thực hiện đạt.

### Giao dịch bị từ chối sau khi hold

Nếu hold 120.005.000 VND nhưng giao dịch bị từ chối trước ghi sổ, giải phóng đúng khoản hold. Không tạo bút toán hoàn tiền nếu chưa có bút toán ghi Nợ; nếu đã ghi Nợ thì phải tạo giao dịch đảo/hoàn liên kết gốc.

## 15. Từ chối, hết hạn và thu hồi phê duyệt

Mỗi người ký có thể duyệt, từ chối hoặc yêu cầu sửa theo quyền được cấp. Hệ thống phải phân biệt các hành động này.

| Hành động | Ý nghĩa | Hệ quả |
|---|---|---|
| Duyệt | Chấp thuận phiên bản giao dịch | Ghi nhận chữ ký và tiến trình |
| Từ chối | Không chấp thuận giao dịch | Dừng quy trình hoặc chuyển trạng thái theo chính sách |
| Yêu cầu sửa | Trả lại người lập để điều chỉnh | Phiên bản mới cần xác định lại chữ ký |
| Thu hồi phê duyệt | Hủy hiệu lực chữ ký theo điều kiện cho phép | Có thể làm giao dịch quay lại chờ duyệt |
| Hủy giao dịch | Khách hàng/người có quyền yêu cầu dừng | Xử lý theo trạng thái thực hiện; không đảm bảo hủy nếu đã gửi đi |
| Hết hạn | Quá thời hạn chờ phê duyệt/thực hiện | Đóng phiên bản và giải phóng hold theo quy tắc |

### Từ chối ở bước giữa chuỗi

Nếu chuỗi A rồi B rồi C, B từ chối thì C không được tiếp tục duyệt phiên bản đó. Các phê duyệt trước đó được lưu lịch sử nhưng không tự động dùng cho phiên bản sửa đổi.

### Một người rút lại chữ ký

Nếu mandate hoặc quy trình cho phép rút lại chữ ký trước khi thực hiện, hệ thống phải xác định giao dịch còn đủ quorum hay không. Nếu không đủ, chuyển về chờ phê duyệt và giữ/giải phóng hold theo chính sách. Sau khi đã ghi Nợ hoặc gửi thanh toán, không xóa phê duyệt; xử lý bằng yêu cầu thu hồi/đảo nếu có căn cứ.

### Hết hạn khi còn một người chưa duyệt

Nếu thời hạn phê duyệt kết thúc trước khi đủ quorum, lệnh hết hạn. Chữ ký đã có không được dùng lại cho lệnh mới trừ khi quy trình tái xác nhận cho phép và người ký xác nhận lại đúng phiên bản.

## 16. Sửa nội dung sau một phần phê duyệt

Sửa đổi có thể làm thay đổi người có quyền, số người cần duyệt hoặc hạn mức. Phải xác định trường thay đổi và phạm vi ảnh hưởng.

| Thay đổi | Cách xử lý tham khảo |
|---|---|
| Tài khoản nguồn | Đánh giá lại quyền, số dư và mandate; yêu cầu duyệt lại |
| Người thụ hưởng/tài khoản nhận | Đánh giá lại rủi ro và yêu cầu chữ ký lại |
| Số tiền tăng | Tính lại ngưỡng, hạn mức, quorum và hold |
| Số tiền giảm | Tính lại tổng ghi Nợ; xử lý chữ ký cũ theo chính sách phiên bản |
| Đồng tiền thay đổi | Tính lại quy đổi và ngưỡng phê duyệt |
| Phí/cách chịu phí thay đổi | Đánh giá lại tổng ghi Nợ nếu ảnh hưởng hạn mức |
| Ngày thực hiện thay đổi | Kiểm tra hiệu lực mandate, tỷ giá, ngày giá trị và hết hạn |
| Ghi chú không trọng yếu | Chỉ giữ phê duyệt cũ nếu chính sách xác định không ảnh hưởng nội dung được duyệt |

### Ví dụ thay đổi số tiền

Lệnh 80 triệu cần một người nhóm A và một người nhóm B. Sau khi nhóm A duyệt, người lập sửa số tiền thành 250 triệu; ma trận yêu cầu thêm cấp phê duyệt thứ ba. Hệ thống phải tạo phiên bản mới, tính lại quorum và yêu cầu phê duyệt theo ngưỡng 250 triệu. Chữ ký nhóm A của phiên bản cũ không tự động đáp ứng phiên bản mới.

### Thay đổi người thụ hưởng

Đổi số tài khoản nhận có thể chuyển tiền sang người khác. Đây là thay đổi trọng yếu; không được dùng chữ ký trước đó để thực hiện nội dung mới. Phải lưu người sửa, thời điểm, giá trị cũ/mới và toàn bộ chuỗi phê duyệt mới theo chính sách.

## 17. Ủy quyền, thay thế và thay đổi mandate

Quyền ủy quyền có thể được thiết lập theo cá nhân, chức danh, nhóm hoặc thời gian. Cần xác định:

- Người ủy quyền và người nhận ủy quyền.
- Phạm vi tài khoản, sản phẩm và loại giao dịch.
- Hạn mức tối đa và đồng tiền.
- Vai trò được thay thế trong chuỗi/tổ hợp.
- Thời gian bắt đầu và kết thúc.
- Có được ủy quyền lại hay không.
- Điều kiện hủy hoặc thu hồi.
- Tác động đến giao dịch đang chờ.

### Không thay thế sai nhóm

Nếu mandate yêu cầu một người nhóm A và một người nhóm B, người được ủy quyền thay người nhóm A không tự được tính vào nhóm B. Việc thay thế phải đúng vai trò được ủy quyền.

### Mandate mới có hiệu lực

Khi khách hàng thay đổi người ký hoặc quy tắc tổ hợp, ngân hàng cần xác minh văn bản và thời điểm hiệu lực. Giao dịch chưa được thực hiện phải được đánh giá theo quy tắc chuyển tiếp. Không thay đổi lịch sử phê duyệt đã hoàn tất hoặc tự động áp dụng mandate mới hồi tố nếu không có căn cứ.

### Giao dịch đang chờ khi người ký bị thu hồi

Phải có quy tắc cho biết:

- Chữ ký đã hoàn tất trước ngày thu hồi có còn giá trị không?
- Người ký bị thu hồi có được tiếp tục phê duyệt bước sau không?
- Có phải yêu cầu người thay thế duyệt lại?
- Giao dịch đủ quorum nhưng chưa thực hiện có phải kiểm tra lại mandate?

Các câu hỏi này phải được quyết định từ hồ sơ và chính sách, không xử lý tùy tiện theo người vận hành.

## 18. Giao dịch theo lô và phê duyệt nhiều cấp

Thanh toán lương hoặc thanh toán nhà cung cấp theo lô có thể có hàng trăm lệnh con. Mandate phải xác định người ký duyệt tổng lô hay từng lệnh.

Các mô hình:

- Duyệt tổng giá trị lô, từng lệnh con không cần duyệt riêng nếu chính sách cho phép.
- Duyệt từng lệnh con.
- Duyệt lô và duyệt bổ sung cho lệnh vượt ngưỡng.
- Duyệt lô theo nhóm, nhưng từng lệnh con vẫn phải kiểm tra tài khoản, người thụ hưởng và hạn mức.

### Sửa một lệnh con sau khi lô đã duyệt

Nếu sửa tài khoản nhận hoặc số tiền một lệnh con, phải xác định phê duyệt lô có còn bao phủ lệnh đó không. Thường phải đưa lệnh con về trạng thái chờ duyệt lại; không nhất thiết làm mất hiệu lực toàn bộ các lệnh con không thay đổi nếu chính sách cho phép tách.

### Một lệnh con bị từ chối

Trạng thái lô phải phản ánh số lệnh thành công, bị từ chối, chờ xử lý và đang tra soát. Không hiển thị cả lô “thành công” nếu còn lệnh con thất bại hoặc chưa rõ kết quả.

### Tổng giá trị lô và hạn mức

Nếu mandate quy định tổng lô trên 1 tỷ VND cần ba cấp duyệt, không chia lô thành nhiều phần nhỏ để né ngưỡng nếu chính sách cộng gộp theo cùng đợt/ngày/đối tượng. Cách cộng gộp phải được định nghĩa và có dữ liệu đối chiếu.

## 19. Phê duyệt giao dịch định kỳ và lệnh tương lai

Lệnh định kỳ có thể được khách hàng phê duyệt trước cho một chuỗi lần thực hiện, hoặc cần phê duyệt từng lần. Phải xác định phạm vi chấp thuận ban đầu:

- Số tiền cố định hay số tiền thay đổi.
- Người thụ hưởng cố định hay được sửa.
- Ngày thực hiện và thời hạn lệnh.
- Số lần tối đa hoặc ngày kết thúc.
- Phí và tỷ giá áp dụng từng lần.
- Có yêu cầu xác nhận lại khi số tiền vượt ngưỡng hay không.
- Mandate nào được kiểm tra tại lúc tạo lệnh và lúc thực hiện.

Nếu lệnh định kỳ đã được duyệt nhưng mandate bị thay đổi trước kỳ tiếp theo, phải áp dụng quy tắc hiệu lực cho giao dịch tương lai. Không mặc định chữ ký ban đầu có hiệu lực vô hạn.

Mỗi kỳ thực hiện cần mã giao dịch riêng. Retry cùng kỳ không tạo lần trừ tiền thứ hai; kỳ tháng sau là giao dịch độc lập.

## 20. Retry hành động phê duyệt và phân biệt giao dịch độc lập

Người duyệt có thể bấm nút nhiều lần do mạng chậm hoặc không thấy phản hồi. Hệ thống phải phân biệt retry của cùng hành động với chữ ký mới hoặc một giao dịch mới.

| Tình huống | Dấu hiệu | Kết quả đúng |
|---|---|---|
| Retry cùng hành động duyệt | Cùng mã giao dịch, người duyệt, bước/quorum, phiên bản và mã yêu cầu phê duyệt | Trả trạng thái duyệt gốc; không tăng số chữ ký |
| Cùng người duyệt bấm hai lần | Cùng danh tính và cùng phiên bản | Chỉ một sự kiện phê duyệt có hiệu lực |
| Cùng mã nhưng thay phiên bản giao dịch | Nội dung được duyệt khác | Báo xung đột; yêu cầu duyệt phiên bản mới |
| Hai người khác nhau duyệt cùng giao dịch | Hai danh tính và hai quyền hợp lệ | Ghi nhận hai phê duyệt riêng |
| Hai giao dịch độc lập cùng số tiền | Hai mã giao dịch, nội dung và xác nhận riêng | Tính quorum cho từng giao dịch |
| Một người duyệt hai giao dịch độc lập | Hai mã giao dịch riêng, người đó có quyền ở cả hai | Mỗi giao dịch có sự kiện duyệt riêng |
| Một người dùng hai tài khoản để đạt quorum | Cùng cá nhân hoặc vi phạm tách biệt vai trò | Không tính thành hai người |

### Ví dụ retry phê duyệt

Giao dịch PAY-500 cần A và B. A đã duyệt, hệ thống lưu thành công nhưng phản hồi bị timeout. A bấm duyệt lại.

Kết quả đúng:

- Hệ thống tra cứu mã hành động và phiên bản PAY-500.
- Trả trạng thái A đã duyệt.
- Không tính A thành hai người.
- Giao dịch vẫn chờ B.
- Không ghi Nợ tài khoản vì chỉ mới có một phê duyệt.

### Hai giao dịch độc lập

Khách hàng tạo PAY-501 và PAY-502, mỗi lệnh 80 triệu VND cho hai hóa đơn khác nhau. Cả hai cần A và B. A và B phải duyệt riêng từng mã giao dịch. Duyệt PAY-501 không tự động duyệt PAY-502 chỉ vì số tiền giống nhau.

### Đủ quorum đồng thời

Nếu hai người ký cuối cùng gửi phê duyệt gần như cùng lúc, hệ thống chỉ được chuyển giao dịch sang “đủ phê duyệt” một lần. Một sự kiện duy nhất được phép khởi chạy thực hiện; không được tạo hai lệnh thanh toán hoặc hai bút toán.

## 21. Giao dịch chưa rõ kết quả sau khi đủ phê duyệt

Một giao dịch có thể đủ chữ ký nhưng phản hồi ghi sổ hoặc thanh toán bị timeout. Không được yêu cầu khách hàng ký lại hoặc tạo lệnh mới chỉ vì kênh chưa nhận phản hồi.

Thông tin tra soát:

- Mã giao dịch và phiên bản được duyệt.
- Danh sách người duyệt, vai trò, bước/quorum và thời điểm.
- Mã hành động phê duyệt.
- Mã lệnh thanh toán và mã bút toán.
- Trạng thái số dư/hold.
- Thời điểm ghi Nợ, gửi lệnh, nhận phản hồi.
- Kết quả clearing/đối tác/nostro.
- Chủ xử lý, thời hạn và kết quả cuối.

Nếu đã ghi Nợ nhưng chưa rõ người thụ hưởng đã nhận, giữ nguyên giao dịch gốc ở trạng thái tra soát. Nếu chưa ghi Nợ và chưa gửi lệnh, không tự kết luận thành công. Nếu bị từ chối, giải phóng hold hoặc đảo bút toán theo trạng thái thực tế.

## 22. Đối soát phê duyệt, hạn mức, số dư và bút toán

Đối soát cuối ngày phải chứng minh mỗi giao dịch đã thực hiện đều có đủ quyền phê duyệt hợp lệ và mỗi giao dịch chưa thực hiện không bị ghi sổ trái phép.

### Đối soát hồ sơ và phê duyệt

- Mã giao dịch và phiên bản nội dung.
- Mandate/ma trận thẩm quyền áp dụng.
- Người lập và người phê duyệt.
- Nhóm/vai trò của từng người.
- Thứ tự các bước hoặc điều kiện quorum.
- Thời điểm phê duyệt và hiệu lực ủy quyền.
- Sự kiện từ chối, thu hồi, hết hạn hoặc sửa đổi.
- Bằng chứng xác thực và kênh thực hiện.

### Đối soát hạn mức

- Hạn mức cá nhân và tổ hợp.
- Hạn mức tài khoản/kênh/ngày.
- Tổng giá trị lô.
- Khoản giữ chỗ và hạn mức đã tiêu thụ.
- Giao dịch bị hủy/từ chối đã giải phóng hạn mức.
- Giao dịch thành công chỉ tiêu thụ hạn mức một lần.

### Đối soát số dư

Số dư sổ cái cuối ngày = Số dư sổ cái đầu ngày + Tổng ghi Có đã hạch toán - Tổng ghi Nợ đã hạch toán

Số dư khả dụng = Số dư sổ cái - Hold - Phong tỏa/hạn chế + Hạn mức được phép sử dụng (nếu có)

Hold chỉ được trừ khỏi số dư khả dụng khi còn hiệu lực. Khi đã chuyển sang ghi sổ, phải giải phóng hold đúng số tiền để không trừ hai lần.

### Đối soát bút toán

- Mỗi giao dịch đủ điều kiện chỉ có một bộ bút toán ghi Nợ/Có tương ứng.
- Phí được ghi nhận riêng hoặc gộp nhưng phải truy được số tiền.
- Giao dịch bị trả lại có bút toán đảo/hoàn liên kết gốc.
- Phê duyệt không tạo bút toán tiền nếu chưa có sự kiện giữ chỗ/ghi sổ.
- Giao dịch chờ phê duyệt không có bút toán cuối cùng trái quy tắc.

### Danh sách ngoại lệ

Mỗi ngoại lệ phải có mã giao dịch, số tiền, trạng thái phê duyệt, trạng thái tài chính, nguyên nhân, người xử lý và thời hạn. Các trường hợp cần chú ý:

- Đã ghi Nợ nhưng thiếu chữ ký hợp lệ.
- Đủ chữ ký nhưng không có bút toán/không gửi thanh toán.
- Hold treo sau khi từ chối hoặc hết hạn.
- Giao dịch được thực hiện hai lần sau hai sự kiện quorum.
- Hạn mức bị tiêu thụ hai lần.
- Phê duyệt gắn với phiên bản cũ nhưng thực hiện phiên bản mới.
- Người ký bị thu hồi quyền nhưng vẫn được tính vào quorum.

## 23. Tải cao, độ trễ và kiểm soát đồng thời

Vào cuối ngày, ngày trả lương hoặc kỳ thanh toán nhà cung cấp, nhiều người có thể phê duyệt đồng thời hàng nghìn giao dịch. Ngân hàng phải bảo đảm quorum, hạn mức, hold và bút toán không bị cập nhật thiếu hoặc lặp.

Yêu cầu nghiệp vụ:

- Mỗi giao dịch có mã và phiên bản nội dung duy nhất.
- Mỗi hành động duyệt có mã riêng gắn với người, bước/quorum và phiên bản.
- Retry cùng mã chỉ trả trạng thái đã lưu; không tăng số chữ ký.
- Một người không được tính hai lần trong quorum nếu mandate yêu cầu người khác nhau.
- Người thuộc nhóm sai không được dùng để đủ điều kiện nhóm khác.
- Các phê duyệt đồng thời phải được tổng hợp một lần theo đúng quorum.
- Chỉ một sự kiện chuyển trạng thái từ thiếu quorum sang đủ quorum được phép khởi chạy thực hiện.
- Kiểm tra hạn mức và giữ chỗ phải tính cả các giao dịch đồng thời của cùng tài khoản.
- Giao dịch sửa nội dung phải được gắn phiên bản mới và đánh giá lại phê duyệt.
- Thu hồi quyền/ủy quyền phải có thời điểm hiệu lực và được kiểm tra nhất quán.
- Giao dịch đủ quorum nhưng chưa thực hiện phải kiểm tra lại điều kiện tài khoản, số dư và hạn mức theo chính sách.
- Giao dịch chưa rõ kết quả phải được tra soát theo mã gốc; không tạo lệnh thay thế gây ghi Nợ trùng.
- Báo cáo cuối ngày phải phân biệt chờ phê duyệt, đủ phê duyệt, đang thực hiện, thành công, từ chối, hết hạn và tra soát.

### Ví dụ hai giao dịch đồng thời trên một tài khoản

Tài khoản có số dư khả dụng 300.000.000 VND. Hai giao dịch độc lập PAY-A 180.000.000 VND và PAY-B 150.000.000 VND đều đủ phê duyệt gần như cùng lúc.

Nếu cả hai cùng kiểm tra số dư cũ 300 triệu mà không giữ chỗ/ghi Nợ tuần tự, tổng 330 triệu vượt số dư 30 triệu. Kết quả đúng là ngân hàng chỉ thực hiện giao dịch trong phạm vi số dư và hạn mức được phép; giao dịch còn lại phải kiểm tra lại số dư mới, bị từ chối hoặc chờ khách hàng bổ sung tiền theo quy tắc.

Việc PAY-A đủ quorum không tự dành số dư cho PAY-B. Nếu PAY-A đã tạo hold 180 triệu, số dư khả dụng còn 120 triệu; PAY-B 150 triệu không thể tiếp tục nếu không có hạn mức thấu chi hợp lệ.

### Độ trễ và SLA

Theo dõi riêng:

1. Thời gian gửi yêu cầu phê duyệt đến từng người.
2. Thời gian người ký hoàn tất hành động.
3. Thời gian cập nhật quorum và trạng thái giao dịch.
4. Thời gian kiểm tra lại mandate, hạn mức và số dư.
5. Thời gian giữ chỗ hoặc ghi Nợ sau khi đủ phê duyệt.
6. Thời gian gửi và nhận kết quả thanh toán.
7. Thời gian xử lý retry và giao dịch chưa rõ kết quả.
8. Thời gian giải phóng hold khi bị từ chối/hết hạn.

SLA nên có p95/p99 theo kênh và loại giao dịch, tỷ lệ giao dịch chờ người ký quá hạn, tỷ lệ quorum bị tính sai, giao dịch thực hiện trùng, hold treo, sai lệch hạn mức và tuổi tồn tra soát. Không đánh giá đạt chỉ bằng thời gian phản hồi nút duyệt nếu bút toán hoặc trạng thái số dư sai.

## 24. Thông báo và bằng chứng phê duyệt

Khách hàng cần biết ai đã duyệt, giao dịch còn chờ ai và vì sao chưa được thực hiện. Thông tin hiển thị phải phù hợp quyền truy cập.

Thông báo có thể thể hiện:

- Mã giao dịch và phiên bản.
- Số tiền, đồng tiền, người thụ hưởng được phép hiển thị.
- Tổng số người/nhóm cần duyệt.
- Số phê duyệt đã có và số còn thiếu.
- Bước tiếp theo trong chuỗi hoặc nhóm còn thiếu trong quorum.
- Thời hạn phê duyệt.
- Trạng thái giữ chỗ và số dư khả dụng nếu được phép.
- Trạng thái thực hiện riêng sau khi đủ chữ ký.
- Lý do từ chối/hết hạn/sửa đổi trong phạm vi được cung cấp.

Biên nhận phê duyệt cần lưu:

- Danh tính và vai trò người duyệt.
- Phương thức xác thực.
- Mã giao dịch/phiên bản.
- Nội dung đã duyệt hoặc dấu kiểm soát nội dung.
- Thời điểm và kênh duyệt.
- Quy tắc mandate và phiên bản chính sách.
- Kết quả duyệt/từ chối.

Không hiển thị thông tin chữ ký hoặc dữ liệu cá nhân của người khác vượt phạm vi quyền của người tra cứu.

## 25. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra phê duyệt tuần tự, tổ hợp, mandate, hạn mức, số dư, phiên bản giao dịch, retry và đối soát. Số người ký, nhóm, ngưỡng và thời hạn phải lấy từ hồ sơ/mandate có hiệu lực.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| TA-01 | Mandate quy định A rồi B | Chỉ cho B duyệt sau khi A đã duyệt hợp lệ |
| TA-02 | B gửi phê duyệt trước A trong chuỗi tuần tự | Không tính là hoàn tất bước B; giữ trạng thái đúng quy tắc |
| TA-03 | A duyệt, B từ chối | Dừng chuỗi; không thực hiện giao dịch |
| TA-04 | Mandate yêu cầu một người nhóm A và một người nhóm B | Chỉ đủ quorum khi có người hợp lệ từ cả hai nhóm |
| TA-05 | Hai người nhóm A cùng duyệt | Không đạt quorum nếu còn thiếu nhóm B |
| TA-06 | Mandate yêu cầu hai trong ba người A, B, C | Bất kỳ hai cá nhân hợp lệ khác nhau đạt quorum |
| TA-07 | Một cá nhân có tên ở hai nhóm nhưng mandate không cho phép kiêm vai | Không tính một người thành hai người ký |
| TA-08 | Một người dùng hai tài khoản đăng nhập để ký | Không đạt yêu cầu hai cá nhân độc lập |
| TA-09 | Mandate yêu cầu all-of A và B | Thiếu một người thì giao dịch vẫn chờ |
| TA-10 | Mandate yêu cầu any-one trong nhóm | Một người hợp lệ trong nhóm đủ điều kiện nhóm |
| TA-11 | Mandate kết hợp nhóm và thứ tự | Kiểm tra đúng cả nhóm và thứ tự giữa các bước |
| TA-12 | Người ký có tên trong hồ sơ nhưng quyền đã hết hiệu lực | Từ chối phê duyệt |
| TA-13 | Người ký bị thu hồi quyền trước thời điểm duyệt | Không tính chữ ký vào quorum |
| TA-14 | Người ký được ủy quyền đúng phạm vi và còn hiệu lực | Chấp nhận chữ ký theo vai trò được ủy quyền |
| TA-15 | Ủy quyền hết hạn trước khi người đó thực hiện bước duyệt | Không chấp nhận chữ ký mới |
| TA-16 | Người được ủy quyền thuộc nhóm A nhưng được chọn thay người nhóm B | Không tính vào nhóm B nếu văn bản không cho phép |
| TA-17 | Người lập lệnh tự duyệt trong quy trình bắt buộc tách vai | Từ chối hoặc không tính vào quorum |
| TA-18 | Giao dịch vượt hạn mức cá nhân của người ký | Không chấp nhận chỉ dựa vào chữ ký đó |
| TA-19 | Tổ hợp A+B có hạn mức 500 triệu, tài khoản chỉ còn hạn mức ngày 400 triệu | Giao dịch không được thực hiện vượt hạn mức tài khoản |
| TA-20 | Giá trị giao dịch đúng bằng ngưỡng 200 triệu | Áp dụng đúng khoảng ngưỡng đã định nghĩa, không có khoảng trống |
| TA-21 | Giao dịch vượt ngưỡng do phí được tính vào tổng ghi Nợ | Chọn quorum theo cơ sở tính ngưỡng đã quy định |
| TA-22 | Giao dịch ngoại tệ cần quy đổi sang VND để chọn cấp duyệt | Dùng đúng nguồn tỷ giá, thời điểm và quy tắc làm tròn |
| TA-23 | Lô thanh toán có tổng vượt ngưỡng nhưng từng lệnh nhỏ | Áp dụng quy tắc tổng lô nếu mandate quy định |
| TA-24 | Một lệnh con trong lô bị sửa sau phê duyệt | Đánh giá lại phê duyệt của lệnh con theo phạm vi ảnh hưởng |
| TA-25 | Nội dung giao dịch thay đổi số tiền sau một phần phê duyệt | Tạo phiên bản mới và tính lại quorum/hạn mức |
| TA-26 | Thay tài khoản thụ hưởng sau phê duyệt | Yêu cầu xác thực/phê duyệt lại theo chính sách; không dùng chữ ký cũ cho nội dung mới |
| TA-27 | Thay đổi ghi chú không trọng yếu | Chỉ giữ phê duyệt cũ nếu chính sách cho phép và có lịch sử |
| TA-28 | Phê duyệt gắn với phiên bản đã hủy | Không tái sử dụng cho giao dịch mới |
| TA-29 | Một người duyệt tuần tự hai lần do retry cùng mã | Chỉ ghi nhận một phê duyệt tại đúng bước |
| TA-30 | A đã duyệt nhưng phản hồi timeout, A gửi lại | Trả trạng thái gốc; giao dịch vẫn chỉ có một chữ ký A |
| TA-31 | Hai người duyệt đồng thời tạo đủ quorum | Chỉ một lần chuyển sang đủ phê duyệt và chỉ một lần khởi chạy thực hiện |
| TA-32 | Hai giao dịch độc lập cùng số tiền cần A+B | Mỗi giao dịch có quorum và mã phê duyệt riêng |
| TA-33 | Giao dịch đủ chữ ký nhưng tài khoản bị phong tỏa trước thực hiện | Không ghi Nợ nếu điều kiện tài khoản không cho phép |
| TA-34 | Giao dịch đủ chữ ký nhưng số dư khả dụng không đủ | Từ chối/chờ bổ sung theo quy tắc; không ghi Nợ vượt số dư |
| TA-35 | Hold được tạo sau phê duyệt đầu tiên | Số dư khả dụng giảm đúng hold; số dư sổ cái chưa đổi nếu chưa posting |
| TA-36 | Hold chuyển thành ghi Nợ sau khi đủ quorum | Giải phóng hold và ghi sổ đúng một lần |
| TA-37 | Giao dịch bị từ chối khi đang hold | Giải phóng đúng hold; không tạo bút toán hoàn nếu chưa ghi Nợ |
| TA-38 | Phê duyệt cuối cùng hoàn tất nhưng chưa có sự kiện thực hiện | Không coi là đã thanh toán hoặc tự ghi Nợ |
| TA-39 | Lệnh 120 triệu và phí 5 nghìn được thực hiện | Ghi Nợ gốc/phí đúng số tiền và liên kết mã giao dịch |
| TA-40 | Giao dịch bị trả lại sau ghi Nợ | Tạo bút toán hoàn/đảo liên kết giao dịch gốc, không xóa lịch sử |
| TA-41 | Người ký từ chối ở bước giữa chuỗi | Bước sau không được tiếp tục cho phiên bản bị từ chối |
| TA-42 | Giao dịch hết hạn khi thiếu một người duyệt | Đóng phiên bản, xử lý hold và chữ ký cũ theo quy tắc |
| TA-43 | Người ký rút lại chữ ký trước thực hiện, chính sách cho phép | Tính lại quorum và trạng thái; không tự thực hiện nếu thiếu điều kiện |
| TA-44 | Mandate mới có hiệu lực trong lúc giao dịch đang chờ | Áp dụng quy tắc chuyển tiếp và lưu phiên bản mandate |
| TA-45 | Lệnh định kỳ được duyệt trước nhưng mandate thay đổi trước kỳ tiếp theo | Kiểm tra quyền tại kỳ thực hiện theo quy tắc; mỗi kỳ có mã riêng |
| TA-46 | Retry cùng hành động duyệt trên nhiều kênh | Chỉ một sự kiện phê duyệt có hiệu lực |
| TA-47 | Giao dịch đã đủ quorum nhưng phản hồi thanh toán timeout | Tra soát theo mã gốc; không gửi lệnh hoặc ghi Nợ lần hai |
| TA-48 | Đối soát giao dịch đã thực hiện với mandate | Mỗi giao dịch có đúng người, nhóm, thứ tự và phiên bản phê duyệt |
| TA-49 | Đối soát hạn mức, hold và bút toán cuối ngày | Không tiêu thụ hạn mức/giữ chỗ/ghi Nợ hai lần |
| TA-50 | Tải cao có nhiều giao dịch và phê duyệt đồng thời | Quorum, số dư, hạn mức và bút toán vẫn đúng; ngoại lệ có mã và chủ xử lý |
| TA-51 | Tài khoản đồng chủ quy định cả hai chủ phải ký | Chỉ thực hiện khi có đủ chữ ký của đúng hai đồng chủ còn hiệu lực |
| TA-52 | Quản lý chi nhánh duyệt ngoại lệ phí nhưng khách hàng còn thiếu chữ ký theo mandate | Không coi phê duyệt nội bộ là chữ ký khách hàng; giao dịch vẫn chờ đủ mandate |
| TA-53 | Khách hàng đủ chữ ký nhưng thiếu phê duyệt nội bộ bắt buộc cho ngoại lệ | Không thực hiện ngoại lệ cho đến khi cấp nội bộ có thẩm quyền phê duyệt |

### Những lỗi nghiệp vụ cần tránh

- Coi đủ số chữ ký là đủ nếu sai nhóm hoặc sai thứ tự.
- Coi hai tài khoản đăng nhập của cùng một người là hai người ký.
- Dùng người ký đã hết hạn hoặc bị thu hồi quyền.
- Cho maker tự duyệt khi mandate yêu cầu tách biệt.
- Dùng hạn mức cá nhân thay cho hạn mức tổ hợp hoặc hạn mức tài khoản.
- Không xác định rõ ngưỡng tính theo số tiền chuyển hay tổng ghi Nợ.
- Dùng tỷ giá khác nhau để chọn nhóm phê duyệt cho cùng một giao dịch.
- Giữ phê duyệt cũ sau khi thay người thụ hưởng/số tiền mà không đánh giá lại.
- Coi phê duyệt là bút toán ghi Nợ hoặc thanh toán thành công.
- Giữ hold sau khi đã ghi Nợ hoặc giải phóng hold hai lần.
- Để hai sự kiện quorum đồng thời cùng khởi chạy một giao dịch.
- Tính retry cùng mã thành thêm một chữ ký.
- Gộp hai giao dịch độc lập chỉ vì cùng số tiền/người nhận.
- Cho phép lệnh định kỳ dùng quyền đã hết hiệu lực mà không kiểm tra lại.
- Đóng trạng thái thành công khi giao dịch còn đang tra soát.
- Đối soát số chữ ký mà không đối chiếu phiên bản giao dịch, mandate và bút toán.

Một giao dịch nhiều người phê duyệt chỉ hợp lệ khi đúng người, đúng vai trò, đúng thứ tự hoặc tổ hợp, đúng ngưỡng và đúng phiên bản nội dung theo mandate có hiệu lực. Sau khi đủ phê duyệt, ngân hàng vẫn phải kiểm tra tài khoản, hạn mức, số dư và trạng thái thanh toán trước khi ghi sổ. Retry cùng hành động không làm tăng quorum; hai giao dịch độc lập phải được phê duyệt và hạch toán riêng. Khi có thay đổi quyền, giao dịch chưa rõ hoặc tải cao, ngân hàng phải giữ được lịch sử và đối soát từ quyết định phê duyệt đến biến động số dư cuối cùng.
