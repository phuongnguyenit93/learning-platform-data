# Sai thông tin giao dịch và sai số tiền hạch toán

Điều chỉnh giao dịch ngân hàng là việc sửa một sai lệch đã phát sinh trong dữ liệu hoặc trong sổ kế toán, đồng thời bảo đảm số dư, quyền của khách hàng và dấu vết kiểm tra phản ánh đúng sự kiện thực tế. Sai thông tin giao dịch và sai số tiền hạch toán có thể xuất hiện ở nhiều bước: khách hàng lập lệnh, nhân viên nhập liệu, ngân hàng tiếp nhận, định tuyến người thụ hưởng, tính phí, quy đổi ngoại tệ, quyết toán hoặc ghi sổ.

Trước khi sửa, phải xác định lỗi thuộc về chỉ thị ban đầu của khách hàng hay do ngân hàng xử lý sai. Nếu khách hàng đã xác nhận một lệnh 120 triệu nhưng sau đó cho rằng họ chỉ định chuyển 100 triệu, đó có thể là tranh chấp hoặc yêu cầu thu hồi; không tự coi là lỗi hạch toán của ngân hàng. Nếu chỉ thị hợp lệ là 100 triệu nhưng ngân hàng ghi Nợ 120 triệu, đây là sai lệch cần điều chỉnh theo quy trình.

Nếu giao dịch chưa ghi sổ, có thể sửa hoặc hủy lệnh theo trạng thái và quyền phê duyệt. Nếu đã ghi sổ, không xóa hoặc viết đè giao dịch gốc. Phải tạo bút toán điều chỉnh, đảo hoặc ghi lại có liên kết với giao dịch ban đầu, giữ nguyên lịch sử ai đã làm gì, vì sao và khi nào. Điều chỉnh phải khôi phục đúng số dư và hạn mức, xử lý phí/lãi/tỷ giá liên quan, đồng thời được đối soát với sao kê và hệ thống thanh toán.

Các số tiền, tài khoản và quy tắc trong bài là giả định học tập. Sơ đồ tài khoản, quyền sửa sai, thời điểm ghi nhận, cách thu hồi tiền và việc ghi nhận khoản phải thu phải theo hợp đồng, quy định kế toán, quy tắc thanh toán và thẩm quyền được phê duyệt.

## 1. Phân biệt sai dữ liệu và sai bút toán

### 1.1. Sai thông tin không làm thay đổi số tiền

Ví dụ: nội dung chuyển tiền bị nhập sai mã hóa đơn, tên người thụ hưởng hiển thị thiếu dấu, ghi nhầm mô tả chi nhánh hoặc thiếu thông tin tham chiếu. Nếu số tiền, tài khoản ghi Nợ, tài khoản ghi Có và các bút toán đều đúng, có thể chỉ cần điều chỉnh dữ liệu nghiệp vụ hoặc thông tin phụ.

Điều chỉnh dữ liệu phải lưu giá trị cũ, giá trị mới, lý do, chứng từ và người phê duyệt. Không tạo bút toán Nợ/Có nếu không có tác động tài chính. Nếu thông tin sai ảnh hưởng quyền sở hữu tiền, tài khoản nhận, nghĩa vụ thanh toán hoặc báo cáo pháp lý thì không được coi là lỗi mô tả đơn giản.

### 1.2. Sai số tiền hoặc sai tài khoản hạch toán

Đây là lỗi ảnh hưởng trực tiếp đến số dư hoặc nghĩa vụ:

- Ghi Nợ khách hàng nhiều hơn số tiền đã được ủy quyền.
- Ghi Nợ thiếu số tiền phải thu hoặc phải thanh toán.
- Ghi Có sai tài khoản người thụ hưởng.
- Ghi Có sai số tiền hoặc ghi Có hai lần.
- Ghi Nợ/Có nhầm tài khoản GL hoặc tài khoản trung gian.
- Hạch toán sai đồng tiền, tỷ giá hoặc ngày giá trị.
- Tính phí/lãi sai làm số dư khách hàng hoặc doanh thu ngân hàng sai.

Phải xác định chính xác bút toán gốc, số tiền sai, tài khoản bị ảnh hưởng và số tiền cần điều chỉnh. Không chỉ sửa số dư hiển thị hoặc cập nhật trạng thái giao dịch mà bỏ qua bút toán kế toán.

### 1.3. Sai chỉ thị của khách hàng và sai xử lý của ngân hàng

| Trường hợp | Bản chất | Hướng xử lý |
|---|---|---|
| Khách hàng xác nhận sai số tiền hoặc sai người nhận | Chỉ thị có thể đã hợp lệ theo dữ liệu khách hàng xác nhận | Tra soát, yêu cầu thu hồi/hoàn trả theo quy tắc; không tự ghi nhận là lỗi posting của ngân hàng. |
| Nhân viên nhập khác chỉ thị có chứng từ | Lỗi nhập liệu/vận hành | Điều chỉnh theo quyền; lưu chỉ thị gốc và bằng chứng sai lệch. |
| Hệ thống định tuyến sai tài khoản dù lệnh hợp lệ | Lỗi xử lý ngân hàng | Khắc phục dòng tiền và bút toán; đánh giá trách nhiệm và tác động khách hàng. |
| Bút toán GL sai nhưng dòng tiền thanh toán đúng | Lỗi kế toán/posting | Điều chỉnh tài khoản GL, giữ nguyên sự kiện thanh toán và đối chiếu lại sổ phụ. |
| Ngân hàng gửi/nhận xử lý khác chỉ thị do dữ liệu liên ngân hàng sai | Sai lệch cần tra soát giữa các bên | Liên kết mã giao dịch, yêu cầu điều chỉnh/thu hồi và chỉ ghi nhận khi có bằng chứng. |

Chứng cứ quyết định gồm chỉ thị đã xác thực, nội dung khách hàng duyệt, bản tin gửi đi, xác nhận của đối tác, sao kê và bút toán. Không chỉ dựa vào lời giải thích sau giao dịch.

## 2. Các loại sai lệch thường gặp

### 2.1. Sai số tiền

- Số tiền trên lệnh khác số tiền khách hàng xác nhận.
- Hệ thống nhân/chia sai đơn vị tiền, ví dụ nhập 100.000 thay vì 100 triệu.
- Sai dấu thập phân hoặc số chữ số.
- Ghi Nợ đúng nhưng ghi Có sai.
- Ghi Nợ và ghi Có cùng sai số tiền nhưng vẫn cân tổng Nợ/Có.
- Ghi trùng toàn bộ giao dịch hoặc chỉ trùng một vế bút toán.

Việc tổng Nợ bằng tổng Có không chứng minh giao dịch đúng. Một bút toán cân vẫn có thể ghi sai khách hàng, sai số tiền hoặc sai tài khoản đối ứng.

### 2.2. Sai tài khoản hoặc người thụ hưởng

- Ghi Có nhầm khách hàng nội bộ.
- Định tuyến sai số tài khoản ngân hàng nhận.
- Nhập sai chi nhánh/ngân hàng thụ hưởng.
- Dùng mapping tài khoản ảo đã hết hiệu lực.
- Ghi Nợ nhầm tài khoản nguồn.
- Ghi sai tài khoản GL hoặc tài khoản clearing.

Nếu tiền đã được chuyển ra ngoài ngân hàng, việc sửa tên người nhận trên màn hình không làm thay đổi người đã nhận tiền. Phải xử lý dòng tiền qua tra soát/thu hồi thực tế.

### 2.3. Sai nội dung và tham chiếu

Ví dụ mã hóa đơn, mã hợp đồng, nội dung chuyển tiền, mã khách hàng hoặc mã giao dịch liên kết bị sai. Nếu người nhận và số tiền đã đúng, có thể cập nhật thông tin tham chiếu theo quy trình. Nếu sai tham chiếu khiến tiền được ghi Có nhầm người hoặc phân bổ nhầm khoản phải thu, phải sửa cả dữ liệu và các bút toán có liên quan.

### 2.4. Sai ngày giá trị hoặc ngày ghi sổ

Ngày khởi tạo, ngày tiếp nhận, ngày quyết toán, ngày giá trị và ngày posting có thể khác nhau. Ghi sai ngày có thể làm sai lãi tiền gửi, lãi vay, phí chậm trả, hạn mức theo ngày và báo cáo kỳ.

Không sửa ngày gốc mà không lưu dấu vết. Cần xác định ngày đúng theo quy tắc sản phẩm/kênh, mức độ ảnh hưởng đến kỳ đã khóa và thẩm quyền back-value hoặc điều chỉnh kỳ.

### 2.5. Sai đồng tiền, tỷ giá hoặc phí

Sai đồng tiền có thể làm sai cả số tiền gốc lẫn giá trị quy đổi. Sai tỷ giá có thể làm lệch số tiền ghi Có, chênh lệch tỷ giá và số dư tài khoản ngoại tệ. Sai phí có thể làm khách hàng bị ghi Nợ thừa hoặc ngân hàng ghi nhận doanh thu phí sai.

Phải giữ đồng tiền gốc, tỷ giá đã áp dụng, nguồn tỷ giá, thời điểm chốt, phí và số tiền ròng. Không dùng tỷ giá hiện tại để ghi đè giao dịch đã quyết toán theo tỷ giá khác nếu không có căn cứ.

## 3. Vòng đời và trạng thái điều chỉnh

### 3.1. Trước khi ghi sổ

Nếu lệnh mới được khởi tạo hoặc đã giữ tiền nhưng chưa được gửi/settle/post, có thể:

- Sửa dữ liệu lệnh nếu chính sách cho phép và khách hàng xác nhận lại.
- Hủy lệnh và giải phóng khoản giữ.
- Tạo lệnh mới sau khi lệnh cũ được xác nhận đã hủy hoặc không thể thực hiện.
- Yêu cầu phê duyệt lại nếu số tiền, người nhận, đồng tiền hoặc mục đích thay đổi.

Không sửa một trường quan trọng sau khi khách hàng đã xác thực mà không yêu cầu xác thực/phê duyệt lại theo chính sách. Nếu lệnh đã gửi và trạng thái chưa rõ, không tạo lệnh mới trước khi tra cứu lệnh gốc.

### 3.2. Sau khi ghi sổ

Khi bút toán đã post, điều chỉnh cần có mã riêng và liên kết với giao dịch gốc. Các cách thường dùng:

- **Điều chỉnh một phần:** ghi bút toán cho phần chênh lệch, khi bản chất và quy định cho phép.
- **Đảo toàn bộ và ghi lại:** đảo chính xác bút toán gốc, sau đó tạo bút toán đúng; dùng khi toàn bộ giao dịch sai hoặc không thể tách phần sai.
- **Đảo một phần:** đảo phần bị sai, giữ phần đúng; phải kiểm soát số tiền còn lại và liên kết từng phần.
- **Bút toán tái phân loại:** chuyển số dư giữa tài khoản GL/khách hàng khi dòng tiền và tổng nghĩa vụ không đổi, nếu có căn cứ.
- **Thu hồi/hoàn trả:** xử lý dòng tiền đã chuyển đi hoặc đã được người nhận sử dụng; không đồng nhất với sửa bút toán nội bộ.

### 3.3. Trạng thái tham khảo

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Reported | Sai lệch được báo cáo | Có mã giao dịch và mô tả ban đầu. |
| Under investigation | Đang kiểm tra chứng từ, chỉ thị và bút toán | Xác định nguyên nhân và số tiền ảnh hưởng. |
| Correction proposed | Đã lập phương án điều chỉnh | Có bút toán dự kiến và căn cứ. |
| Pending approval | Chờ người có thẩm quyền duyệt | Chưa được ghi bút toán điều chỉnh. |
| Approved | Đã được phê duyệt | Chuyển cho vận hành/kế toán thực hiện. |
| Posted | Bút toán điều chỉnh đã ghi sổ | Đối chiếu số dư và tài khoản đối ứng. |
| Recovery pending | Đang yêu cầu thu hồi tiền từ người nhận/ngân hàng khác | Theo dõi đến khi có tiền về hoặc kết quả cuối. |
| Partially corrected | Một phần sai lệch đã được xử lý | Phần còn lại phải có số tiền và người phụ trách. |
| Reconciled | Sổ cái, sổ phụ, sao kê và hồ sơ điều chỉnh khớp | Có bằng chứng đối soát và người đóng vụ việc. |
| Rejected/closed-no-change | Yêu cầu điều chỉnh bị từ chối hoặc không có cơ sở | Lưu lý do và thông báo theo quy trình. |

Không đánh dấu hoàn tất chỉ vì bút toán đã post. Nếu tiền vẫn ở ngân hàng khác, còn phí/lãi phải tính lại hoặc còn break chưa giải quyết, vụ việc vẫn có thể ở trạng thái recovery pending/partially corrected.

## 4. Quy trình xác định và sửa sai

### 4.1. Bảo toàn giao dịch gốc

Ngay khi phát hiện sai lệch:

- Ghi nhận mã giao dịch gốc, thời điểm và kênh.
- Lưu bản chỉ thị khách hàng đã xác thực.
- Lưu dữ liệu trước và sau khi ngân hàng xử lý.
- Lưu bút toán Nợ/Có gốc, mã batch và tài khoản đối ứng.
- Kiểm tra trạng thái settlement, người thụ hưởng và số dư liên quan.
- Nếu cần, giữ giao dịch tiếp theo hoặc chặn xử lý trùng trong phạm vi được phép.

Không xóa bản ghi gốc hoặc thay nội dung cũ bằng dữ liệu mới để che mất nguyên nhân.

### 4.2. Xác định nguyên nhân và trách nhiệm

Phân loại lỗi tối thiểu:

- Khách hàng nhập sai hoặc xác nhận sai.
- Nhân viên nhập sai so với chứng từ.
- Mapping khách hàng/tài khoản/người thụ hưởng sai.
- Quy tắc phí, tỷ giá hoặc ngày giá trị sai.
- Lỗi xử lý lệnh hoặc lỗi posting.
- Bản tin đối tác bị sai, lặp hoặc thiếu.
- Giao dịch hợp lệ nhưng dữ liệu báo cáo/hiển thị sai.

Nguyên nhân quyết định cách khắc phục và trách nhiệm thông báo/bồi hoàn. Không kết luận lỗi của khách hàng hoặc ngân hàng khi chưa so sánh chỉ thị, bản tin và sao kê.

### 4.3. Tính số tiền cần điều chỉnh

Tính theo từng tài khoản và từng đồng tiền:

\[
CorrectionAmount = CorrectAmount - PostedAmount
\]

Nếu kết quả dương, phần ghi sổ cần tăng theo hướng thích hợp; nếu âm, cần giảm phần đã ghi thừa. Dấu Nợ/Có phụ thuộc bản chất tài khoản và giao dịch, không suy ra chỉ từ dấu cộng/trừ của công thức.

Với giao dịch nhiều vế, tính riêng số tiền đúng cho từng tài khoản đối ứng. Kiểm tra tổng Nợ bằng tổng Có trước và sau điều chỉnh; nếu lệch, phải tìm nguyên nhân chứ không thêm một dòng cân đối không có căn cứ.

### 4.4. Xác định phương án

Chọn phương án theo trạng thái:

- Chưa post: sửa/hủy lệnh và xác thực lại.
- Đã post nội bộ, người nhận chưa sử dụng và quy tắc cho phép: điều chỉnh hoặc đảo phần sai.
- Đã post nhưng tài khoản nhận không còn đủ tiền: xử lý thu hồi/ khoản phải thu theo căn cứ và chính sách.
- Đã chuyển liên ngân hàng: tra soát/recall, không giả định ngân hàng nhận sẽ trả lại.
- Đã qua kỳ khóa sổ: xử lý late adjustment/back-value theo quyền.
- Chỉ sai dữ liệu phụ: sửa dữ liệu có audit trail, không tạo bút toán tài chính.

### 4.5. Phê duyệt và thực hiện

Người lập yêu cầu không tự phê duyệt và tự thực hiện điều chỉnh nếu quy định yêu cầu phân tách nhiệm vụ. Người phê duyệt phải xem được:

- Giao dịch gốc và chứng từ.
- Nguyên nhân và bên chịu trách nhiệm.
- Số tiền, tài khoản và đồng tiền bị ảnh hưởng.
- Bút toán điều chỉnh dự kiến.
- Ảnh hưởng số dư, hạn mức, lãi, phí và báo cáo.
- Khả năng thu hồi tiền và rủi ro còn lại.

Sau khi duyệt, kế toán/vận hành thực hiện đúng phương án đã phê duyệt. Nếu thực tế khác phương án, dừng và xin duyệt lại.

## 5. Sửa sai trước khi ghi sổ

### 5.1. Sai số tiền trong lệnh đang chờ

Nếu khách hàng chỉ thị 100 triệu nhưng màn hình nhập lệnh hiển thị 120 triệu và chưa xác thực, nhân viên có thể sửa về 100 triệu theo quy trình. Nếu khách hàng đã xác thực 120 triệu, không tự sửa thành 100 triệu mà không có xác nhận mới.

### 5.2. Sai người thụ hưởng

Nếu lệnh chưa gửi đi, hủy hoặc sửa người nhận theo yêu cầu đã xác minh. Nếu lệnh đã gửi nhưng chưa có kết quả, tra cứu trạng thái và gửi yêu cầu hủy/recall theo quy tắc. Không tạo lệnh mới sang người nhận đúng trong khi lệnh cũ vẫn có thể thanh toán, vì có nguy cơ trả tiền hai lần.

### 5.3. Giải phóng khoản giữ

Khi hủy lệnh chưa post, giải phóng đúng khoản hold gắn với lệnh:

- Số dư sổ cái không thay đổi nếu chưa có bút toán.
- Số dư khả dụng tăng lại bằng phần hold được giải phóng.
- Trạng thái hold phải chuyển sang released/cancelled.
- Lần retry của lệnh hủy không giải phóng thêm một lần.

Nếu lệnh đang ở trạng thái unknown, không giải phóng chỉ vì chưa nhận được phản hồi. Cần xác định lệnh không còn khả năng được thực hiện hoặc có kết quả từ hệ thống thanh toán.

## 6. Điều chỉnh sai số tiền đã ghi sổ

### 6.1. Nguyên tắc bút toán

Với tiền gửi khách hàng, số dư tiền gửi là nghĩa vụ của ngân hàng:

- Ghi Nợ tài khoản tiền gửi khách hàng làm giảm nghĩa vụ tiền gửi.
- Ghi Có tài khoản tiền gửi khách hàng làm tăng nghĩa vụ tiền gửi.

Khi sửa giao dịch chuyển nội bộ, phải xác định cả tài khoản nguồn và tài khoản nhận. Điều chỉnh một vế mà không xử lý vế đối ứng có thể làm sai số dư hoặc tạo chênh lệch giữa sổ phụ và GL.

### 6.2. Ghi Nợ khách hàng nhiều hơn chỉ thị

Giả định khách hàng A chỉ thị chuyển 100 triệu cho khách hàng B, nhưng ngân hàng đã ghi Nợ A 120 triệu và ghi Có B 120 triệu. Giao dịch là chuyển nội bộ trong cùng ngân hàng; B còn đủ tiền và điều khoản/quyền cho phép điều chỉnh.

Giả sử trước giao dịch, A có số dư 500 triệu và B có 80 triệu, không có khoản giữ khác.

Bút toán gốc:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán khách hàng A | Tiền gửi thanh toán khách hàng B | 120.000.000 |

Phần ghi thừa là 20 triệu. Bút toán điều chỉnh:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán khách hàng B | Tiền gửi thanh toán khách hàng A | 20.000.000 |

Sau điều chỉnh, tác động ròng là A giảm 100 triệu và B tăng 100 triệu. Bút toán gốc 120 triệu vẫn được lưu; bút toán điều chỉnh 20 triệu liên kết với mã giao dịch gốc và mã case sửa sai.

| Tài khoản | Trước giao dịch | Sau bút toán gốc120m | Sau điều chỉnh20m |
|---|---:|---:|---:|
| A | 500 triệu | 380 triệu | 400 triệu |
| B | 80 triệu | 200 triệu | 180 triệu |

Kết quả cuối khớp với chỉ thị 100 triệu: A giảm100 triệu và B tăng100 triệu. Nếu có khoản giữ, phải tính lại số dư khả dụng riêng; không coi số dư sổ cái và số dư khả dụng là một.

### 6.3. Ghi Nợ khách hàng ít hơn chỉ thị

Nếu chỉ thị hợp lệ là 100 triệu nhưng ngân hàng mới ghi Nợ A và ghi Có B 80 triệu, phần thiếu là 20 triệu. Chỉ ghi thêm 20 triệu khi:

- Chỉ thị gốc cho phép thanh toán đủ 100 triệu.
- Không có lệnh hủy hoặc tranh chấp.
- Số dư/hạn mức còn đủ.
- Việc ghi bổ sung được phê duyệt theo chính sách.

Bút toán bổ sung:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán khách hàng A | Tiền gửi thanh toán khách hàng B | 20.000.000 |

Nếu giao dịch đã bị từ chối hoặc khách hàng đã hủy phần còn lại, không tự ghi Nợ thêm.

### 6.4. Ghi Có người nhận nhiều hơn nhưng không ghi Nợ nguồn tương ứng

Ví dụ hệ thống ghi Có B 120 triệu nhưng chỉ ghi Nợ A 100 triệu. Không thể chỉ ghi Nợ B 20 triệu mà bỏ qua việc xác định tài khoản đối ứng ban đầu. Cần truy nguyên bút toán GL, clearing hoặc tài khoản trung gian đã tạo ra phần Có thừa; sau đó ghi điều chỉnh đúng cặp Nợ/Có.

Nếu phần Có thừa là khoản ngân hàng đã ứng/chi trả, có thể phát sinh khoản phải thu hoặc tổn thất tùy căn cứ. Không tự coi phần lệch là tiền gửi của khách hàng khác hoặc doanh thu.

### 6.5. Sai số tiền ở giao dịch liên ngân hàng đã quyết toán

Nếu ngân hàng đã gửi 120 triệu và ngân hàng nhận đã quyết toán 120 triệu, nhưng chỉ thị hợp lệ là 100 triệu:

- Không thể sửa bản tin đã quyết toán thành 100 triệu bằng cách đổi dữ liệu nội bộ.
- Xác định lỗi thuộc ngân hàng gửi, khách hàng hay dữ liệu đối tác.
- Gửi tra soát/recall phần 20 triệu theo quy tắc thanh toán.
- Theo dõi khoản 20 triệu chờ thu hồi và bằng chứng ngân hàng nhận.
- Chỉ ghi nhận tiền thu hồi khi có xác nhận dòng tiền về.
- Nếu có căn cứ pháp lý và chính sách kế toán cho phép ghi nhận khoản phải thu, thực hiện đúng thẩm quyền; không mặc định khách hàng/ngân hàng nhận phải trả khi chưa có cơ sở.

Nếu ngân hàng đã ghi Nợ khách hàng 120 triệu nhưng chỉ thị đúng 100 triệu, phải khôi phục quyền lợi khách hàng theo quy trình ngay cả khi việc thu hồi từ ngân hàng nhận chưa hoàn tất, nhưng cách hạch toán phần chênh lệch và trách nhiệm tổn thất phải được phê duyệt. Không để khách hàng chịu sai lệch của ngân hàng chỉ vì bên nhận chưa hoàn tiền.

Nếu kết luận ngân hàng phải hoàn lại 20 triệu cho khách hàng và có quyền thu hồi được ghi nhận theo chính sách kế toán, bút toán khôi phục khách hàng có thể là:

| Nợ | Có | Số tiền |
|---|---|---:|
| Phải thu thu hồi từ người nhận/ngân hàng nhận | Tiền gửi thanh toán khách hàng A | 20.000.000 |

Khi thực nhận lại 20 triệu:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền tại ngân hàng thanh toán/tài sản quyết toán | Phải thu thu hồi từ người nhận/ngân hàng nhận | 20.000.000 |

Chỉ ghi nhận khoản phải thu khi có quyền thu hồi và đáp ứng điều kiện ghi nhận theo chính sách; việc đã gửi recall chưa tự tạo ra tài sản phải thu chắc chắn. Nếu không có quyền thu hồi được xác lập, xử lý phần tổn thất theo quy định kế toán và thẩm quyền, không treo khoản phải thu giả định vô thời hạn.

## 7. Sai tài khoản người thụ hưởng hoặc sai khách hàng

### 7.1. Ghi Có nhầm tài khoản nội bộ

Giả định khoản tiền đến 75 triệu đã được quyết toán và lẽ ra ghi Có khách hàng C2, nhưng do mapping sai đã ghi Có C1. Nếu cả hai tài khoản trong cùng ngân hàng, C1 chưa sử dụng tiền và quy tắc cho phép chuyển điều chỉnh:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán khách hàng C1 | Tiền gửi thanh toán khách hàng C2 | 75.000.000 |

Bút toán này giảm nghĩa vụ tiền gửi với C1 và tăng nghĩa vụ với C2; không tạo thêm dòng tiền vào ngân hàng. Phải giữ mapping sai, bằng chứng mapping đúng tại ngày giá trị và lịch sử thay đổi.

### 7.2. Người nhận đã sử dụng tiền

Nếu C1 đã rút/chuyển tiền hoặc không đủ số dư, không tự ghi Nợ tài khoản C1 nếu không có quyền theo hợp đồng/pháp luật. Cần:

- Xác định số tiền còn có thể thu hồi.
- Liên hệ/tra soát theo kênh được phép.
- Đánh giá căn cứ đòi hoàn trả và trách nhiệm ngân hàng.
- Theo dõi phần chưa thu hồi bằng khoản phải thu/tổn thất theo chính sách được duyệt.
- Bảo đảm C2 được xử lý quyền lợi theo kết luận trách nhiệm và quy định.

### 7.3. Chuyển nhầm sang ngân hàng khác

Nếu tiền đã được quyết toán cho tài khoản tại ngân hàng khác, ngân hàng gửi phải dùng quy trình tra soát/thu hồi liên ngân hàng. Không sửa người thụ hưởng trên dữ liệu gốc rồi coi như tiền đã chuyển đúng. Chỉ đóng sai lệch khi có tiền thu hồi, xác nhận xử lý hoặc quyết định cuối cùng theo quy trình.

### 7.4. Tài khoản ảo hoặc mã khách hàng sai

Nếu mapping tài khoản ảo sai làm tiền được ghi Có nhầm khách hàng, cần xác định mapping có hiệu lực tại thời điểm giao dịch, người phê duyệt mapping và tất cả khoản tiền bị ảnh hưởng. Không chỉ sửa mapping hiện tại; phải xác định và xử lý các giao dịch lịch sử liên quan.

## 8. Sai ngày giá trị, đồng tiền, phí và lãi

### 8.1. Sai ngày giá trị

Ngày giá trị ảnh hưởng đến lãi, phí, ngày quá hạn và hạn mức theo ngày. Khi phát hiện sai:

- Xác minh ngày đúng từ chỉ thị, quy tắc sản phẩm và bằng chứng settlement.
- Xác định kỳ đã khóa hay chưa.
- Tính lại lãi/thu nhập/chi phí liên quan.
- Tạo bút toán điều chỉnh phần chênh lệch theo chính sách.
- Giữ cả ngày giá trị gốc đã ghi và ngày giá trị điều chỉnh.
- Xin phê duyệt back-value hoặc điều chỉnh kỳ nếu cần.

Không đổi ngày trên giao dịch gốc mà không lưu lịch sử. Nếu ngày posting thực tế khác ngày giá trị, phải lưu cả hai.

### 8.2. Sai đồng tiền hoặc tỷ giá

Nếu giao dịch ngoại tệ sai đồng tiền, sai tỷ giá hoặc sai số tiền quy đổi, cần tái lập số tiền gốc và giá trị quy đổi theo thỏa thuận. Xác định phần chênh lệch thuộc khách hàng, ngân hàng hay đối tác. Bút toán có thể liên quan tài khoản tiền gửi ngoại tệ, tài khoản thanh toán, chênh lệch tỷ giá và phí.

Không dùng tỷ giá ngày sửa sai để thay thế tỷ giá gốc một cách tự động. Phải xác định quy tắc áp dụng: tỷ giá ban đầu nếu lỗi posting, tỷ giá mới nếu khách hàng lập giao dịch mới, hoặc phương pháp điều chỉnh theo chính sách nếu đã quyết toán.

### 8.3. Sai phí

Nếu khách hàng bị thu thừa phí 100.000 đồng, bút toán hoàn phí có thể là:

| Nợ | Có | Số tiền |
|---|---|---:|
| Thu nhập phí/ khoản phải thu phí liên quan | Tiền gửi thanh toán khách hàng | 100.000 |

Tài khoản Nợ thực tế phụ thuộc phí đã ghi nhận và sơ đồ kế toán. Nếu phí chưa ghi nhận doanh thu mà còn ở tài khoản phải thu, phải đảo đúng tài khoản đó. Không hoàn phí bằng cách sửa số tiền giao dịch gốc nếu dòng tiền gốc đúng.

### 8.4. Sai lãi tiền gửi hoặc lãi vay

Tính lại lãi theo số dư, lãi suất, ngày giá trị, cơ sở ngày và quy tắc sản phẩm đúng. So sánh số đã hạch toán với số đúng; ghi điều chỉnh phần chênh lệch, không tính lại toàn bộ kỳ nếu chỉ một ngày hoặc một giao dịch bị ảnh hưởng. Với khoản vay, xem xét lãi trong hạn/quá hạn, lịch trả nợ và phân bổ tiền trả gốc/lãi/phí.

## 9. Đảo toàn bộ, điều chỉnh một phần và ghi lại

### 9.1. Khi nào đảo toàn bộ?

Đảo toàn bộ thường phù hợp khi giao dịch gốc không hợp lệ, sai toàn bộ người nhận/đồng tiền hoặc không thể tách phần sai khỏi phần đúng. Bút toán đảo phải đảo đúng từng tài khoản, số tiền, đồng tiền và tham chiếu của bút toán gốc. Sau đó, chỉ ghi giao dịch mới khi có chỉ thị/phê duyệt hợp lệ và bảo đảm không thực hiện trùng.

### 9.2. Khi nào điều chỉnh một phần?

Điều chỉnh một phần phù hợp khi giao dịch có phần đúng và phần sai tách được, ví dụ chuyển 120 triệu thay vì 100 triệu nhưng người nhận nội bộ còn đủ tiền và việc điều chỉnh 20 triệu được phép. Chỉ điều chỉnh chênh lệch; giữ nguyên phần đúng.

### 9.3. Khi nào phải ghi lại?

Nếu giao dịch đã bị đảo toàn bộ và vẫn cần thực hiện, tạo giao dịch mới có mã mới, chỉ thị mới hoặc căn cứ tái thực hiện được phê duyệt. Liên kết giao dịch mới với giao dịch gốc và bút toán đảo. Không tái sử dụng mã idempotency cũ để tạo ra một nghĩa vụ mới.

### 9.4. Không dùng đảo để che lỗi

Đảo giao dịch không xóa trách nhiệm hoặc lịch sử. Lý do đảo, người đề xuất, người duyệt, người thực hiện, thời điểm và kết quả phải được lưu. Nếu một giao dịch bị đảo rồi ghi lại nhiều lần, phải có giải thích và kiểm soát để tránh vòng lặp sửa sai.

## 10. Audit trail và chứng từ bắt buộc

### 10.1. Thông tin phải lưu

Mỗi yêu cầu điều chỉnh cần có:

- Correction Case ID.
- Transaction ID gốc và các mã settlement/statement liên quan.
- Mã bút toán gốc, batch ID và tài khoản GL.
- Customer ID, Account ID, người thụ hưởng và tài khoản đối ứng.
- Số tiền, đồng tiền, ngày khởi tạo, ngày giá trị và ngày posting.
- Giá trị cũ và giá trị đúng cho từng trường bị sửa.
- Nguyên nhân, loại lỗi và bên chịu trách nhiệm theo kết luận.
- Chứng từ/chỉ thị đã xác thực và bằng chứng ngân hàng/đối tác.
- Số tiền điều chỉnh, bút toán Nợ/Có dự kiến và thực tế.
- Tác động đến số dư sổ cái, số dư khả dụng, hạn mức, phí và lãi.
- Người yêu cầu, người phê duyệt, người thực hiện và thời điểm từng bước.
- Trạng thái thu hồi, hoàn trả, reversal và đối soát.
- Kết quả cuối, lý do đóng và tài liệu chứng minh.

### 10.2. Lịch sử phải có tính truy nguyên

Không ghi đè giá trị cũ. Lịch sử phải cho biết:

- Trường nào đã thay đổi.
- Giá trị trước và sau.
- Ai yêu cầu, ai duyệt và ai thực hiện.
- Thời điểm theo múi giờ rõ ràng.
- Lý do và chứng từ.
- Giao dịch/bút toán nào được tạo thêm để sửa sai.

Người kiểm tra phải có thể đi từ giao dịch gốc đến correction case, bút toán điều chỉnh, sao kê và kết quả đối soát, rồi quay lại mà không mất liên kết.

### 10.3. Chứng từ và phân tách nhiệm vụ

Chứng từ có thể gồm chỉ thị khách hàng, xác nhận OTP/chữ ký, bản tin thanh toán, sao kê, hợp đồng, yêu cầu tra soát, xác nhận của ngân hàng nhận, phê duyệt và bảng tính chênh lệch. Với điều chỉnh trọng yếu, người lập, người phê duyệt và người ghi sổ cần tách biệt theo ma trận quyền.

Không cho phép cùng một người vừa sửa dữ liệu người thụ hưởng, tự phê duyệt ngoại lệ và ghi bút toán điều chỉnh nếu chính sách yêu cầu kiểm soát chéo.

## 11. Phân biệt retry sửa sai với giao dịch mới độc lập

### 11.1. Retry của yêu cầu điều chỉnh

Một yêu cầu điều chỉnh đã được tiếp nhận nhưng phản hồi bị timeout. Hệ thống gửi lại cùng Correction Request ID hoặc cùng mã chỉ thị gốc:

- Tra cứu correction case đã tồn tại.
- Trả lại trạng thái và kết quả của yêu cầu gốc.
- Không tạo thêm bút toán điều chỉnh.
- Không ghi Có/ghi Nợ thêm lần nữa.
- Không giải phóng hoặc tạo thêm hold ngoài số tiền gốc.

### 11.2. Hai giao dịch mới độc lập

Khách hàng có thể chủ động tạo hai lệnh chuyển cùng tài khoản nguồn, cùng người nhận và cùng số tiền. Nếu có hai chỉ thị riêng, xác thực riêng và hai nghĩa vụ thanh toán riêng, phải ghi nhận cả hai. Không coi giao dịch thứ hai là retry chỉ vì giống số tiền hoặc thời điểm.

### 11.3. Bảng phân biệt

| Dấu hiệu | Retry cùng yêu cầu | Hai giao dịch độc lập |
|---|---|---|
| Request/Instruction ID | Cùng ID gốc hoặc liên kết retry | Hai ID riêng |
| Chứng từ xác thực | Một chỉ thị gốc được truyền lại | Hai chỉ thị/xác thực riêng |
| Mục đích | Tiếp tục xử lý cùng yêu cầu | Hai nghĩa vụ thanh toán |
| Bút toán điều chỉnh | Một lần cho correction case | Mỗi giao dịch/case có bút toán riêng |
| Hold/reservation | Không tạo thêm | Tạo riêng theo từng lệnh nếu cần |
| Đối soát | Nhiều thông điệp, một yêu cầu | Hai giao dịch thực tế |

Không deduplicate chỉ theo tài khoản nguồn, số tiền, người thụ hưởng hoặc nội dung. Cũng không mặc định mã thông điệp khác nhau là hai yêu cầu nếu chúng cùng tham chiếu một chỉ thị gốc.

## 12. Ngoại lệ và cách xử lý

| Tình huống | Kiểm tra nghiệp vụ | Kết quả mong đợi |
|---|---|---|
| Khách hàng nói đã nhập sai số tiền sau khi giao dịch hợp lệ | Đối chiếu chỉ thị đã xác thực | Xử lý tra soát/recall theo quy tắc; không tự coi là lỗi posting ngân hàng. |
| Nhân viên nhập 120m thay vì 100m theo chứng từ | Đối chiếu chỉ thị và log nhập liệu | Điều chỉnh 20m theo thẩm quyền; giữ lịch sử giao dịch gốc. |
| Giao dịch chưa post, số tiền sai | Kiểm tra trạng thái và xác thực | Sửa/hủy, yêu cầu xác thực lại; cập nhật hold. |
| Giao dịch đã post, ghi Nợ và ghi Có cùng thừa 20m nội bộ | Kiểm tra số dư người nhận và quyền điều chỉnh | Ghi bút toán điều chỉnh 20m hai vế; không sửa đè giao dịch gốc. |
| Người nhận đã tiêu phần tiền ghi thừa | Kiểm tra quyền thu hồi và căn cứ pháp lý | Mở recovery; không tự ghi Nợ người nhận nếu không có quyền. |
| Giao dịch liên ngân hàng đã settled sai số tiền | Đối chiếu settlement và chỉ thị | Recall/tra soát; theo dõi thu hồi, không giả định tiền đã về. |
| Ghi Có nhầm khách hàng nội bộ | Kiểm tra mapping và trạng thái số dư người nhận sai | Chuyển điều chỉnh nếu được phép; nếu thiếu tiền, xử lý recovery. |
| Ghi Có sai invoice nhưng đúng tài khoản khách hàng | Kiểm tra sổ phụ công nợ và chỉ thị | Điều chỉnh phân bổ; không tạo thêm dòng tiền ngân hàng. |
| Sai nội dung chuyển tiền nhưng bút toán đúng | Kiểm tra tác động đến quyền và báo cáo | Sửa metadata có audit trail; không tạo bút toán nếu không có tác động tiền. |
| Ghi trùng cả hai vế bút toán | Đối chiếu transaction ID, batch và statement | Đảo đúng giao dịch trùng; giữ giao dịch hợp lệ. |
| Chỉ một vế bút toán bị trùng | Truy nguyên tài khoản đối ứng và GL | Điều chỉnh đúng tài khoản lệch; không tạo bút toán cân giả. |
| Sai ngày giá trị sau khi khóa sổ | Kiểm tra bằng chứng và kỳ kế toán | Tính lại lãi/phí và điều chỉnh theo quyền; giữ ngày gốc và ngày sửa. |
| Sai tỷ giá | Kiểm tra nguồn tỷ giá và thời điểm chốt | Tính chênh lệch theo chính sách; không dùng tỷ giá hiện tại tùy tiện. |
| Thu thừa phí | Kiểm tra biểu phí và bút toán phí | Hoàn phần phí thừa bằng bút toán riêng. |
| Tính thiếu lãi tiền gửi | Tính lại theo ngày giá trị và số dư | Ghi bổ sung phần lãi thiếu; lưu bảng tính. |
| Tính thừa lãi vay | Kiểm tra lịch trả nợ, lãi suất và ngày | Điều chỉnh khoản thu thừa theo hợp đồng và quyền. |
| Điều chỉnh bị gửi lại cùng Correction ID | Tra cứu case và bút toán gốc | Trả trạng thái gốc; không post lần hai. |
| Hai giao dịch cùng số tiền nhưng hai Instruction ID | Kiểm tra hai chỉ thị và hai dòng tiền | Ghi nhận hai giao dịch độc lập nếu hợp lệ. |
| Người phê duyệt không đủ thẩm quyền | Kiểm tra ma trận quyền | Dừng posting; xin phê duyệt đúng cấp. |
| Bút toán điều chỉnh đã post nhưng sao kê chưa cập nhật | Đối chiếu thời điểm và kênh | Giữ trạng thái reconciliation pending; không ghi lần hai. |
| Khoản thu hồi chỉ thành công một phần | Đối chiếu tiền thực nhận lại | Cập nhật partially recovered; giữ phần còn thiếu. |
| Giao dịch gốc đang unknown | Tra cứu ngân hàng nhận và clearing | Không điều chỉnh hoặc tạo lệnh mới trước khi xác định kết quả. |

## 13. Tác động đến số dư, hạn mức, phí và lãi

### 13.1. Số dư sổ cái và khả dụng

Điều chỉnh bút toán tiền gửi phải làm rõ:

- Số dư sổ cái trước giao dịch gốc.
- Tác động ròng của giao dịch gốc.
- Khoản hold/reservation liên quan.
- Bút toán điều chỉnh đã post.
- Số dư sổ cái sau điều chỉnh.
- Số dư khả dụng sau khi giải phóng/duy trì hold.

Nếu sửa sai trước posting, ledger có thể không đổi; chỉ hold và available balance thay đổi. Nếu sửa sau posting, ledger thay đổi theo bút toán điều chỉnh; hold phải được giải phóng hoặc duy trì theo trạng thái lệnh.

### 13.2. Hạn mức

Với hạn mức chuyển tiền, tín dụng hoặc cam kết, điều chỉnh có thể:

- Giải phóng phần hạn mức bị chiếm dụng thừa.
- Bổ sung phần hạn mức đã sử dụng thiếu.
- Khôi phục hạn mức sau khi lệnh bị hủy/từ chối.
- Không thay đổi hạn mức nếu chỉ sửa nội dung tham chiếu.

Không giải phóng reservation khi lệnh cũ vẫn có thể được quyết toán. Nếu giao dịch đã post, chuyển reservation sang usage theo đúng nghĩa vụ; không vừa giữ vừa tính usage.

### 13.3. Phí và lãi

Nếu số tiền hoặc ngày giá trị thay đổi, tính lại phí theo biểu phí và lãi theo sản phẩm. Xác định bên chịu chênh lệch và có cần hoàn phí, thu bổ sung hay bồi hoàn. Không gộp phí vào số tiền gốc để che nguyên nhân.

### 13.4. Thuế và báo cáo

Nếu điều chỉnh ảnh hưởng hóa đơn, báo cáo thuế, báo cáo giao dịch hoặc báo cáo quản trị đã phát hành, cần xác định phạm vi kỳ, cách lập báo cáo điều chỉnh và người phê duyệt. Không sửa dữ liệu lịch sử để làm cho báo cáo cũ có vẻ đúng mà không lưu phiên bản.

## 14. Tải cao, độ trễ và tính đúng khi sửa sai

Khi cuối ngày có nhiều file sao kê, giao dịch realtime, batch posting và yêu cầu điều chỉnh, cùng một giao dịch có thể bị nhiều nguồn báo lỗi hoặc được gửi lại nhiều lần. Ngân hàng phải tránh sửa trùng, đảo nhầm giao dịch hợp lệ hoặc giải phóng khoản giữ sai.

### 14.1. Chỉ số theo dõi

- P95/P99 từ khi tiếp nhận correction case đến khi phân loại nguyên nhân.
- P95/P99 từ khi đủ chứng từ đến khi phê duyệt và posting.
- Tuổi tồn các case chưa xác định nguyên nhân, đang chờ phê duyệt hoặc recovery pending.
- Tỷ lệ điều chỉnh thành công, điều chỉnh bị từ chối và điều chỉnh bị đảo tiếp.
- Tỷ lệ duplicate correction, duplicate posting và reversal mismatch.
- Tổng giá trị sai lệch đang mở theo đồng tiền và mức trọng yếu.
- Thời gian đối soát bút toán điều chỉnh với sao kê và sổ phụ.
- Số lượng điều chỉnh back-value hoặc sau khóa sổ.

### 14.2. Kiểm soát tính đúng

- Một Correction Case ID chỉ được ghi nhận một lần cho cùng yêu cầu.
- Bút toán điều chỉnh tham chiếu transaction ID và posting ID gốc.
- Tổng Nợ bằng tổng Có trong từng bút toán và từng batch.
- Số tiền điều chỉnh không vượt phần sai đã được chứng minh/phê duyệt.
- Hai giao dịch độc lập không bị gộp chỉ vì giống tài khoản và số tiền.
- Retry cùng yêu cầu không tạo thêm bút toán hoặc hold.
- Bút toán gốc không bị xóa hoặc ghi đè.
- Tài khoản khách hàng chỉ bị ghi Nợ khi có căn cứ và quyền hợp lệ.
- Số dư khả dụng phản ánh chính xác hold còn hiệu lực.
- Các điều chỉnh phí, lãi, tỷ giá và ngày giá trị được đối chiếu riêng.

### 14.3. Giao dịch chưa rõ kết quả

Nếu giao dịch gốc timeout, tra cứu transaction ID, instruction ID, settlement reference, hold và sao kê. Không điều chỉnh số tiền theo suy đoán khi chưa biết giao dịch đã post hay chưa.

Nếu correction request timeout sau khi gửi, tra cứu Correction Case ID và posting ID. Không gửi lại bằng mã mới để tạo một điều chỉnh thứ hai. Nếu đã post nhưng phản hồi chưa về, kiểm tra sổ cái và trạng thái posting trước khi thử lại.

Nếu thu hồi liên ngân hàng chưa có kết quả, giữ recovery pending và báo cáo phần tổn thất/rủi ro còn mở theo chính sách. Không đóng case chỉ vì đã gửi yêu cầu thu hồi.

## 15. Đối soát sau điều chỉnh

### 15.1. Đối soát giao dịch gốc và điều chỉnh

Đối chiếu:

1. Chỉ thị khách hàng đã xác thực.
2. Dữ liệu lệnh ngân hàng tiếp nhận.
3. Bản tin gửi đi và xác nhận đối tác.
4. Sao kê/settlement thực tế.
5. Bút toán gốc và bút toán điều chỉnh/đảo.
6. Số dư tài khoản nguồn, người thụ hưởng và GL.
7. Phí, lãi, tỷ giá, ngày giá trị và ngày posting.

### 15.2. Đối soát sổ phụ và GL

Sổ phụ khách hàng phải khớp GL sau khi tính cả bút toán gốc và điều chỉnh. Nếu điều chỉnh chỉ sửa metadata, tổng số dư không thay đổi. Nếu điều chỉnh số tiền, phải giải thích được tác động ròng đến từng tài khoản.

### 15.3. Đối soát thu hồi

Với giao dịch đã chuyển ra ngoài:

- So sánh số tiền yêu cầu thu hồi với số tiền thực nhận lại.
- Kiểm tra ngày giá trị và phí.
- Liên kết return/recall reference với giao dịch gốc.
- Theo dõi phần chưa thu hồi.
- Chỉ ghi giảm khoản phải thu/recovery khi có căn cứ.

### 15.4. Sai lệch cần phát hiện

- Correction đã post nhưng chưa liên kết giao dịch gốc.
- Bút toán điều chỉnh bị ghi hai lần.
- Giao dịch gốc bị xóa hoặc sửa đè.
- Số dư khách hàng đã được điều chỉnh nhưng GL chưa cập nhật.
- GL đã điều chỉnh nhưng sổ phụ khách hàng chưa cập nhật.
- Hold chưa giải phóng sau khi lệnh bị hủy hoặc đã post.
- Khoản thu hồi bị ghi nhận trước khi tiền thực sự về.
- Phí/lãi/tỷ giá chưa được tính lại.
- Sai ngày giá trị làm lệch báo cáo kỳ.
- Người phê duyệt không đúng thẩm quyền.
- Điều chỉnh một phần bị đóng như đã xử lý toàn bộ.
- Hai giao dịch độc lập bị coi nhầm là retry.

Mỗi break cần Correction Case ID, Transaction ID gốc, Posting ID, số tiền, đồng tiền, ngày giá trị, tài khoản, người phụ trách và thời hạn xử lý.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các số tiền và tình huống dưới đây là giả định để kiểm tra quy tắc. Ngưỡng phê duyệt, thời hạn thu hồi và cách ghi nhận tổn thất phải theo chính sách thực tế.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| CA-01 | Sai nội dung chuyển tiền nhưng tài khoản và số tiền đúng | Chỉ sửa metadata có audit trail; không tạo bút toán tiền. |
| CA-02 | Chỉ thị khách hàng là100m nhưng ngân hàng ghi Nợ/ghi Có120m nội bộ | Xác định phần ghi thừa20m và lập correction case. |
| CA-03 | B có đủ tiền và điều chỉnh được phép | Nợ tiền gửi B20m, Có tiền gửi A20m; net A-100m/B+100m. |
| CA-04 | Chỉ thị100m nhưng ngân hàng mới ghi80m, lệnh vẫn hợp lệ | Có thể ghi bổ sung20m sau kiểm tra số dư, chỉ thị và phê duyệt. |
| CA-05 | Khách hàng thực tế đã xác thực lệnh120m rồi yêu cầu sửa thành100m | Xử lý tranh chấp/recall; không tự coi là lỗi posting ngân hàng. |
| CA-06 | Lệnh chưa post và số tiền sai | Sửa/hủy theo quyền, xác thực lại; cập nhật hold. |
| CA-07 | Lệnh đã gửi nhưng unknown | Tra cứu lệnh gốc; không tạo lệnh mới hoặc giải phóng hold khi chưa có kết quả. |
| CA-08 | Ghi Có nhầm C1 thay vì C2, cả hai nội bộ và có quyền điều chỉnh | Nợ tiền gửi C1, Có tiền gửi C2 đúng số tiền; giữ bút toán gốc. |
| CA-09 | C1 đã sử dụng tiền ghi Có nhầm | Mở recovery; không tự ghi Nợ C1 khi chưa có căn cứ. |
| CA-10 | Tiền đã quyết toán sang ngân hàng khác | Thực hiện recall/tra soát; không coi sửa dữ liệu là thu hồi tiền. |
| CA-11 | Ghi trùng toàn bộ giao dịch | Đảo đúng giao dịch trùng, giữ một giao dịch hợp lệ. |
| CA-12 | Chỉ một vế bút toán bị trùng | Truy nguyên tài khoản đối ứng; điều chỉnh đúng GL, không tạo bút toán cân giả. |
| CA-13 | Sai ngày giá trị đã qua khóa sổ | Tính lại lãi/phí và xử lý back-value theo quyền; lưu cả ngày cũ/mới. |
| CA-14 | Sai tỷ giá ngoại tệ | Tính chênh lệch theo tỷ giá và quy tắc áp dụng; không dùng tỷ giá hiện tại tùy tiện. |
| CA-15 | Thu thừa phí100.000 đồng | Hoàn phí bằng bút toán riêng; không sửa số tiền giao dịch gốc. |
| CA-16 | Lãi tiền gửi bị tính thiếu | Tính lại theo số dư/ngày/lãi suất và ghi bổ sung phần thiếu. |
| CA-17 | Sai mã hóa đơn nhưng tài khoản khách hàng đã ghi Có đúng | Điều chỉnh phân bổ công nợ; không tạo thêm dòng tiền. |
| CA-18 | Correction Request cùng ID được gửi lại sau timeout | Trả trạng thái case gốc; không post điều chỉnh lần hai. |
| CA-19 | Hai lệnh mới cùng tài khoản và số tiền, có hai Instruction ID riêng | Ghi nhận hai giao dịch độc lập nếu cả hai được xác thực hợp lệ. |
| CA-20 | Người tạo yêu cầu cũng là người phê duyệt trong trường hợp cần maker-checker | Từ chối hoặc yêu cầu phê duyệt độc lập theo ma trận quyền. |
| CA-21 | Bút toán điều chỉnh một phần20m đã post | Case vẫn mở nếu phần còn lại chưa xử lý; không đóng toàn bộ. |
| CA-22 | Thu hồi liên ngân hàng mới được gửi, chưa có tiền về | Giữ recovery pending; không ghi nhận đã thu hồi. |
| CA-23 | Thu hồi chỉ nhận lại15m trên phần cần thu20m | Ghi nhận recovered15m; còn recovery pending5m. |
| CA-24 | Giao dịch gốc và correction đã post | Giữ liên kết Transaction ID, Correction ID và Posting ID. |
| CA-25 | Bút toán điều chỉnh được tạo | Tổng Nợ bằng tổng Có; số tiền khớp phương án đã duyệt. |
| CA-26 | Điều chỉnh ảnh hưởng số dư khả dụng | Cập nhật hold/available đúng một lần; không double debit. |
| CA-27 | Điều chỉnh làm thay đổi hạn mức | Chuyển reservation/usage đúng trạng thái; không vừa giữ vừa ghi sử dụng. |
| CA-28 | Có điều chỉnh phí/lãi/tỷ giá | Hạch toán riêng, lưu cơ sở tính và chứng từ. |
| CA-29 | Khối lượng correction tăng mạnh cuối ngày | P95/P99, backlog và duplicate correction được theo dõi; không ghi trùng. |
| CA-30 | Kết thúc điều chỉnh | GL, sổ phụ, sao kê, số dư, phí/lãi và audit trail khớp; có người phê duyệt đóng case. |

## 17. Checklist trước khi đóng một vụ việc sửa sai

- [ ] Đã xác định lỗi thuộc chỉ thị khách hàng, dữ liệu tiếp nhận, xử lý hay posting.
- [ ] Đã lưu chỉ thị gốc, chứng từ và dữ liệu giao dịch trước/sau.
- [ ] Đã xác định trạng thái initiated, held, sent, settled, posted, returned hoặc reversed.
- [ ] Đã xác định chính xác số tiền, đồng tiền, tài khoản và ngày giá trị sai.
- [ ] Đã tính số tiền chênh lệch cho từng tài khoản/vế bút toán.
- [ ] Đã kiểm tra quyền điều chỉnh, khả năng thu hồi và trạng thái tiền người nhận.
- [ ] Đã chọn đúng phương án sửa dữ liệu, điều chỉnh một phần, đảo toàn bộ, ghi lại hoặc recovery.
- [ ] Đã có phê duyệt đúng thẩm quyền và phân tách nhiệm vụ.
- [ ] Bút toán điều chỉnh liên kết với transaction/posting gốc.
- [ ] Giao dịch gốc không bị xóa hoặc ghi đè.
- [ ] Retry cùng Correction ID không tạo bút toán lần hai.
- [ ] Hai giao dịch độc lập không bị gộp theo số tiền/tài khoản.
- [ ] Đã tính lại số dư sổ cái, số dư khả dụng và hạn mức.
- [ ] Đã tính lại phí, lãi, tỷ giá và tác động báo cáo nếu có.
- [ ] Đã đối chiếu GL, sổ phụ, sao kê và trạng thái thu hồi.
- [ ] Case còn mở nếu recovery hoặc một phần điều chỉnh chưa hoàn tất.
- [ ] Audit trail có người yêu cầu, người duyệt, người thực hiện, thời điểm và lý do.

Điều chỉnh đúng phải sửa được sai lệch tài chính nhưng vẫn giữ nguyên lịch sử sự kiện. Cần phân biệt lỗi dữ liệu với lỗi bút toán, lỗi chỉ thị khách hàng với lỗi xử lý của ngân hàng, và điều chỉnh sổ nội bộ với thu hồi tiền đã chuyển ra ngoài. Mỗi bút toán sửa sai phải có căn cứ, đúng tài khoản đối ứng, đúng số tiền và quyền phê duyệt; sau cùng phải khớp sổ cái, sổ phụ, sao kê và dấu vết kiểm tra. Retry cùng yêu cầu chỉ tiếp tục một correction case; hai lệnh độc lập phải được xử lý riêng khi có hai chỉ thị và nghĩa vụ thanh toán thực tế.
