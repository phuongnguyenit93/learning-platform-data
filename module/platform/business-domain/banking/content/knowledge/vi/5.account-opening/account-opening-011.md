# Thực hành nghiệm thu hồ sơ mở tài khoản từ đăng ký đến giao dịch đầu tiên

Một hồ sơ mở tài khoản chỉ hoàn tất khi ngân hàng chứng minh được khách hàng đã đăng ký đúng chủ thể, đáp ứng điều kiện nhận biết khách hàng, chấp thuận đúng sản phẩm và biểu phí, được phê duyệt theo thẩm quyền, có tài khoản ở trạng thái cho phép sử dụng và thực hiện được giao dịch đầu tiên theo đúng quy tắc. Việc cấp số tài khoản hoặc hiển thị trạng thái “đã mở” trên một kênh chưa đủ để kết luận toàn bộ quy trình đã thành công.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Mở tài khoản**. Nội dung thực hành nghiệm thu quy trình từ đăng ký đến giao dịch đầu tiên, tập trung vào hồ sơ, trạng thái nghiệp vụ, chứng từ, số dư, phí, quyền giao dịch và các ngoại lệ. Phạm vi bao gồm khách hàng cá nhân và tổ chức; điều kiện giấy tờ, phê duyệt và sản phẩm cụ thể phải theo quy định hiện hành và chính sách ngân hàng.

## 1. Phạm vi của một hồ sơ mở tài khoản hoàn chỉnh

Một hồ sơ cần nối được các giai đoạn sau:

1. Khách hàng đăng ký mở tài khoản và chọn sản phẩm.
2. Ngân hàng thu thập, kiểm tra và xác minh thông tin khách hàng.
3. Ngân hàng xác định tư cách người đăng ký, người đại diện và người được ủy quyền nếu có.
4. Khách hàng chấp thuận điều khoản, biểu phí và phương thức sử dụng tài khoản.
5. Hồ sơ được phê duyệt theo chính sách và thẩm quyền.
6. Ngân hàng tạo hồ sơ khách hàng, tài khoản và các quyền sử dụng liên quan.
7. Tài khoản được kích hoạt hoặc chuyển sang trạng thái cho phép giao dịch theo điều kiện sản phẩm.
8. Khách hàng thực hiện giao dịch đầu tiên; ngân hàng ghi nhận chứng từ, biến động số dư và kết quả trên kênh.

Mỗi giai đoạn có bằng chứng riêng. Một biểu mẫu đăng ký chứng minh khách hàng đã cung cấp thông tin; kết quả KYC chứng minh ngân hàng đã thực hiện các bước xác minh; thỏa thuận sản phẩm chứng minh điều khoản đã được chấp thuận; quyết định phê duyệt chứng minh hồ sơ đủ thẩm quyền; chứng từ giao dịch đầu tiên chứng minh tài khoản đã được sử dụng theo quy tắc. Không dùng một trạng thái chung để thay thế tất cả các bằng chứng đó.

| Giai đoạn | Bằng chứng cần có | Câu hỏi nghiệm thu |
|---|---|---|
| Đăng ký | Mã hồ sơ, thời điểm, kênh, loại khách hàng, sản phẩm và thông tin đã khai báo | Có xác định được khách hàng đã yêu cầu mở loại tài khoản nào không? |
| Nhận biết khách hàng | Giấy tờ, kết quả xác minh, sàng lọc và kết luận KYC | Chủ thể và người thực hiện có được xác minh theo yêu cầu không? |
| Tư cách đại diện | Hồ sơ đại diện, ủy quyền, người lập lệnh và người phê duyệt | Người ký hoặc vận hành tài khoản có đúng quyền và phạm vi không? |
| Chấp thuận sản phẩm | Điều khoản, biểu phí, phương thức thông báo và bằng chứng khách hàng đồng ý | Khách hàng có chấp thuận đúng phiên bản điều khoản không? |
| Phê duyệt | Trạng thái, người/cấp duyệt, thời điểm và lý do | Có đủ cấp phê duyệt và không có xung đột quyền hạn không? |
| Tạo tài khoản | CIF, mã tài khoản, loại tiền, loại tài khoản và ngày hiệu lực | Tài khoản được tạo đúng chủ thể, sản phẩm và thông tin đăng ký không? |
| Kích hoạt/quyền sử dụng | Trạng thái tài khoản, kênh, quyền ghi Nợ/Có và giới hạn ban đầu | Tài khoản được phép thực hiện đúng loại giao dịch nào? |
| Giao dịch đầu tiên | Lệnh, mã giao dịch, chứng từ, bút toán, sao kê và thông báo | Số dư và trạng thái sau giao dịch có khớp với điều kiện sản phẩm không? |

## 2. Xác định đúng khách hàng và loại tài khoản

### Khách hàng cá nhân

Với khách hàng cá nhân, hồ sơ cần làm rõ chủ thể đứng tên tài khoản và người đang thực hiện đăng ký. Các trường thường được đối chiếu gồm:

| Nhóm | Nội dung cần xác minh |
|---|---|
| Nhận dạng | Họ tên, ngày sinh, số định danh/hộ chiếu, quốc tịch và giấy tờ phù hợp |
| Hiệu lực giấy tờ | Loại giấy tờ được chấp nhận, ngày cấp/hết hạn và tình trạng hiệu lực |
| Người đăng ký | Người xuất trình giấy tờ hoặc thực hiện xác minh từ xa có đúng chủ thể không |
| Liên hệ | Số điện thoại, email và địa chỉ liên hệ theo yêu cầu của sản phẩm |
| Mục đích | Nhu cầu sử dụng tài khoản, nguồn tiền dự kiến và thông tin bổ sung theo phân loại rủi ro |
| Tư cách đặc biệt | Người đại diện, người giám hộ hoặc người được ủy quyền nếu sản phẩm cho phép mở và vận hành theo hình thức đó |

Không mặc định người trả lời điện thoại, người nhận OTP hoặc người nộp tiền ban đầu là chủ tài khoản. Các vai trò này có thể khác nhau và phải được xử lý theo quy định sản phẩm. Nếu khách hàng là người chưa thành niên hoặc thuộc trường hợp cần đại diện, cần kiểm tra điều kiện mở tài khoản, giấy tờ của người đại diện và phạm vi quyền được thực hiện.

### Khách hàng tổ chức

Với doanh nghiệp hoặc tổ chức, ngân hàng cần xác minh cả pháp nhân và các cá nhân có quyền liên quan:

- Tên pháp lý, mã số, loại hình, địa chỉ và tình trạng hoạt động của tổ chức.
- Người đại diện theo pháp luật và căn cứ xác định chức vụ.
- Người được ủy quyền nộp hồ sơ hoặc ký thỏa thuận.
- Người lập lệnh, người phê duyệt và người được phép tra cứu tài khoản.
- Cơ cấu sở hữu và chủ sở hữu hưởng lợi theo tiêu chí pháp luật/chính sách áp dụng.
- Nghị quyết, quyết định nội bộ hoặc tài liệu tương ứng nếu loại hình tổ chức yêu cầu.

Không coi người đại diện theo pháp luật là người duy nhất được phép thao tác tài khoản trong mọi trường hợp. Tổ chức có thể đăng ký ma trận phân quyền riêng. Ví dụ, kế toán được lập lệnh, giám đốc tài chính duyệt lệnh và một người khác chỉ có quyền tra cứu. Phân quyền phải gắn với căn cứ hợp lệ, phạm vi tài khoản và thời hạn hiệu lực.

### Chọn đúng sản phẩm và loại tiền

Trước khi tạo tài khoản, cần xác nhận:

| Thuộc tính | Điều cần kiểm tra |
|---|---|
| Loại tài khoản | Thanh toán, tiền gửi có kỳ hạn, tài khoản chuyên dùng hoặc loại khác |
| Chủ thể | Cá nhân hay tổ chức; một chủ tài khoản hay hình thức đồng sở hữu nếu sản phẩm hỗ trợ |
| Loại tiền | VND hoặc ngoại tệ được phép theo sản phẩm và quy định |
| Mục đích | Nhận lương, thanh toán, kinh doanh, quản lý tiền gửi hoặc mục đích hợp lệ khác |
| Kênh sử dụng | Quầy, ATM, Internet Banking, Mobile Banking, API doanh nghiệp hoặc kênh khác |
| Điều kiện số dư | Số dư tối thiểu, số tiền gửi ban đầu, điều kiện duy trì hoặc số dư bình quân |
| Phí | Phí mở, quản lý, duy trì, giao dịch, phát hành thẻ và điều kiện miễn giảm |
| Hạn mức | Hạn mức giao dịch theo sản phẩm, kênh, phân khúc và cấp phê duyệt |
| Điều kiện đóng/tất toán | Quy tắc rút tiền, tất toán, đóng tài khoản và xử lý số dư còn lại |

Không được tạo tài khoản theo một sản phẩm chỉ vì tên hiển thị gần giống lựa chọn của khách hàng. Các điều kiện về kỳ hạn, khả năng rút tiền, lãi suất, số dư tối thiểu và phí có thể khác nhau đáng kể.

## 3. Kiểm tra KYC trước khi phê duyệt mở tài khoản

Kết quả KYC phải phản ánh mức bằng chứng đã thu thập. Cần phân biệt các trạng thái như đã tiếp nhận hồ sơ, đang xác minh, cần bổ sung, đã xác minh, thẩm định tăng cường và từ chối. Chỉ trạng thái đủ điều kiện theo chính sách mới được chuyển sang bước phê duyệt mở tài khoản.

| Kiểm tra | Điều kiện đạt | Ví dụ trường hợp chưa đạt |
|---|---|---|
| Giấy tờ nhận dạng | Đúng loại, đủ dữ liệu, còn giá trị và được xác minh theo kênh | Ảnh mờ, thiếu mặt, giấy tờ hết hạn |
| Đối chiếu dữ liệu | Các trường nhận dạng trọng yếu khớp nguồn phù hợp | Số định danh hoặc ngày sinh không khớp |
| Xác minh người thực hiện | Người đăng ký phù hợp với chủ thể hoặc có tư cách đại diện hợp lệ | Người khác dùng giấy tờ mà không có căn cứ đại diện |
| Sàng lọc rủi ro | Có kết quả xử lý theo quy trình đối với cảnh báo/danh sách liên quan | Trùng tên chưa được phân tích hoặc cảnh báo chưa được xử lý |
| Mục đích và thông tin bổ sung | Đủ thông tin theo loại khách hàng và mức rủi ro | Thiếu giải trình hoặc tài liệu cần thiết |
| Chủ sở hữu hưởng lợi | Được xác định theo tiêu chí áp dụng đối với tổ chức | Cấu trúc sở hữu còn tầng chưa làm rõ |

Một hồ sơ có thể đủ điều kiện nhận biết khách hàng nhưng vẫn cần phê duyệt sản phẩm hoặc cấp hạn mức riêng. Ngược lại, khách hàng đã có tài khoản tại ngân hàng không có nghĩa hồ sơ của tài khoản mới được tự động bỏ qua các điều kiện KYC cần thiết.

Nếu nguồn xác minh không truy cập được, cần lưu thời điểm, lỗi và nguồn thay thế được phép sử dụng. Không đánh dấu hoàn tất chỉ vì khách hàng đã tải lên tài liệu. Nếu có sai lệch trọng yếu hoặc nghi vấn giả mạo, hồ sơ phải được chuyển xử lý theo đúng cấp, không tự sửa dữ liệu để vượt qua kiểm tra.

## 4. Chấp thuận điều khoản và biểu phí

Trước khi phê duyệt, cần chứng minh khách hàng đã được cung cấp và chấp thuận các điều khoản áp dụng cho tài khoản. Hồ sơ cần lưu phiên bản điều khoản, biểu phí, thời điểm chấp thuận, phương thức xác nhận và chủ thể chấp thuận.

Các nội dung cần làm rõ:

- Quyền và nghĩa vụ của chủ tài khoản.
- Loại tiền, cách tính lãi và điều kiện hưởng lãi nếu là tài khoản có trả lãi.
- Số dư tối thiểu, số tiền mở ban đầu và điều kiện duy trì.
- Phí mở, quản lý, duy trì, chuyển tiền, rút tiền, phát hành thẻ và các dịch vụ liên quan.
- Điều kiện miễn giảm và thời hạn ưu đãi nếu khách hàng được hưởng.
- Hạn mức giao dịch và điều kiện sử dụng từng kênh.
- Cách xử lý giao dịch đang chờ, giao dịch bị từ chối, hoàn trả hoặc tra soát.
- Điều kiện tạm khóa, phong tỏa, đóng hoặc tất toán tài khoản.
- Phương thức nhận thông báo và cập nhật thông tin.

Với khách hàng tổ chức, cần lưu rõ phiên bản phân quyền và danh sách người được phép thực hiện từng hành động. Một chữ ký chấp thuận điều khoản tài khoản không tự động chứng minh từng cá nhân đã được cấp quyền lập lệnh hoặc phê duyệt giao dịch.

Nếu biểu phí thay đổi giữa thời điểm đăng ký và thời điểm tài khoản bắt đầu hoạt động, cần áp dụng điều khoản chuyển tiếp và quy tắc hiệu lực đã công bố. Không tự động lấy biểu phí mới hoặc cũ nếu chưa xác định mốc áp dụng.

## 5. Phê duyệt và tạo tài khoản

### Kiểm tra điều kiện phê duyệt

Trước khi phê duyệt mở tài khoản, người có thẩm quyền cần kiểm tra tối thiểu:

1. Hồ sơ đăng ký đủ thông tin bắt buộc.
2. Kết quả KYC đáp ứng điều kiện của sản phẩm và kênh.
3. Người đăng ký hoặc người đại diện có quyền hợp lệ.
4. Khách hàng đã chấp thuận điều khoản và biểu phí.
5. Sản phẩm, loại tiền, số dư ban đầu và điều kiện duy trì được chọn đúng.
6. Không có cảnh báo hoặc điều kiện chưa xử lý khiến hồ sơ chưa được phép phê duyệt.
7. Trường hợp cần phê duyệt tăng cường đã có quyết định đúng cấp.

Với tổ chức, phải kiểm tra ma trận thẩm quyền đối với người ký hồ sơ. Người nhập dữ liệu không được tự phê duyệt nếu quy tắc yêu cầu tách biệt. Nếu có nhiều cấp duyệt, hồ sơ phải thể hiện đủ người, vai trò, thời điểm và phạm vi nội dung đã duyệt.

### Tạo hồ sơ khách hàng và tài khoản

Khi hồ sơ được chấp thuận, ngân hàng tạo hoặc liên kết hồ sơ khách hàng (CIF) và tạo tài khoản theo sản phẩm. Cần kiểm tra:

| Trường | Kết quả cần đúng |
|---|---|
| CIF | Liên kết đúng chủ thể, không tạo trùng hoặc gộp nhầm khách hàng |
| Chủ tài khoản | Tên, mã định danh và tư cách pháp lý khớp hồ sơ đã duyệt |
| Số tài khoản | Được cấp theo quy tắc ngân hàng, không trùng và gắn đúng khách hàng |
| Loại tài khoản | Đúng sản phẩm đã đăng ký và được phê duyệt |
| Loại tiền | Đúng loại tiền được chọn và được phép mở |
| Ngày mở/ngày hiệu lực | Đúng mốc hiệu lực theo quy định sản phẩm và thỏa thuận |
| Trạng thái | Phản ánh chính xác tài khoản mới tạo, chờ kích hoạt, hoạt động hoặc bị hạn chế |
| Quyền giao dịch | Đúng quyền ghi Nợ/Có, kênh và hạn mức ban đầu |
| Điều kiện số dư | Đúng số dư tối thiểu, tiền mở ban đầu hoặc điều kiện duy trì |
| Phí và ưu đãi | Gắn đúng biểu phí, chương trình và thời hạn được duyệt |

Việc cấp số tài khoản có thể diễn ra trước khi khách hàng hoàn tất mọi bước kích hoạt. Vì vậy, số tài khoản đã tồn tại không đồng nghĩa tài khoản đã được phép rút tiền, chuyển tiền hoặc sử dụng đầy đủ các kênh.

### Trạng thái tài khoản

Tên trạng thái có thể khác nhau giữa các ngân hàng. Khi nghiệm thu, cần quy đổi theo ý nghĩa nghiệp vụ:

| Trạng thái nghiệp vụ | Ý nghĩa | Quyền sử dụng cần xác định |
|---|---|---|
| Hồ sơ đang xử lý | Chưa có quyết định mở tài khoản | Chưa được sử dụng tài khoản |
| Đã phê duyệt, chờ tạo | Đủ điều kiện nhưng tài khoản chưa được tạo hoàn chỉnh | Chưa thực hiện giao dịch |
| Đã tạo, chờ kích hoạt | Đã có số tài khoản nhưng còn điều kiện kích hoạt | Chỉ cho phép hành động được sản phẩm quy định |
| Hoạt động | Đã đáp ứng điều kiện sử dụng | Được thực hiện giao dịch trong phạm vi sản phẩm, số dư và hạn mức |
| Hạn chế | Có một hoặc nhiều quyền bị giới hạn | Cần xác định rõ quyền nào còn được phép |
| Tạm khóa/phong tỏa | Tài khoản bị chặn theo căn cứ cụ thể | Xử lý ghi Nợ/Có theo loại khóa và quy định áp dụng |
| Đóng | Không còn quan hệ tài khoản hoạt động | Không cho phép giao dịch thông thường; xử lý số dư còn lại theo quy định |

Không nên dùng một cờ “active” duy nhất để diễn giải tất cả quyền. Tài khoản có thể nhận tiền nhưng chưa được rút; có thể tra cứu nhưng chưa được chuyển tiền; hoặc bị hạn chế một số kênh. Quyền phải được xác định theo loại tài khoản, lý do hạn chế và quy định áp dụng.

## 6. Kích hoạt kênh và quyền sử dụng

Sau khi tài khoản được tạo, khách hàng có thể cần kích hoạt thẻ, đăng ký ngân hàng số, xác thực thiết bị hoặc đăng ký người dùng doanh nghiệp. Mỗi kênh có thể có điều kiện riêng.

| Kênh/quyền | Nội dung cần nghiệm thu |
|---|---|
| Tại quầy | Nhân viên có thể tra cứu đúng tài khoản và thực hiện giao dịch trong phạm vi được phân quyền |
| Mobile/Internet Banking | Người dùng được liên kết đúng CIF/tài khoản; hoàn tất điều kiện đăng ký và xác thực |
| Thẻ ghi nợ | Thẻ được phát hành/gắn đúng tài khoản; trạng thái và quyền sử dụng phù hợp |
| ATM/POS | Hạn mức rút tiền/chi tiêu, trạng thái thẻ và điều kiện PIN/xác thực được áp dụng đúng |
| API/ngân hàng điện tử doanh nghiệp | Người dùng, chứng thư hoặc phương thức xác thực được liên kết với đúng tổ chức và vai trò |
| Tra cứu sao kê | Người dùng chỉ xem được tài khoản thuộc phạm vi quyền |
| Lập lệnh | Chỉ người có quyền mới được tạo giao dịch |
| Phê duyệt | Người duyệt đúng cấp, đúng hạn mức và không vi phạm nguyên tắc phân tách nhiệm vụ |

Không đồng nhất kích hoạt ứng dụng với kích hoạt tài khoản. Một khách hàng đăng nhập thành công vào ngân hàng số có thể vẫn chưa được chuyển tiền nếu tài khoản chưa hoàn tất điều kiện, hạn mức kênh chưa được cấp hoặc có cảnh báo cần xử lý.

Với tài khoản doanh nghiệp, cần kiểm tra phân quyền thực tế sau khi tạo tài khoản: ai xem số dư, ai lập lệnh, ai duyệt lệnh, số cấp duyệt và giới hạn theo người dùng. Nếu thay đổi quyền sau khi mở, phải có căn cứ, phê duyệt và lịch sử hiệu lực.

## 7. Tiền mở tài khoản và giao dịch ghi Có đầu tiên

Không phải mọi sản phẩm đều yêu cầu nộp tiền ngay khi mở. Nếu có yêu cầu số dư ban đầu hoặc số tiền gửi tối thiểu, cần xác định đúng số tiền, thời hạn và phương thức nộp.

Các hình thức có thể bao gồm nộp tiền mặt tại quầy, chuyển khoản từ tài khoản khác hoặc nhận tiền theo phương thức hợp lệ được ngân hàng cung cấp. Mỗi hình thức cần chứng từ và quy tắc xác minh nguồn tiền phù hợp.

| Hình thức | Bằng chứng cần kiểm tra | Tác động số dư |
|---|---|---|
| Nộp tiền mặt | Phiếu nộp tiền, người nộp, tài khoản nhận, số tiền, loại tiền và xác nhận thu ngân | Ghi Có tài khoản khi giao dịch được ghi sổ |
| Chuyển khoản nội bộ | Lệnh chuyển, tài khoản nguồn, mã giao dịch và bút toán đối ứng | Tài khoản mới ghi Có khi giao dịch nội bộ hoàn tất theo quy tắc |
| Chuyển khoản từ ngân hàng khác | Mã tham chiếu, dữ liệu thanh toán và kết quả nhận tiền | Chỉ ghi Có theo trạng thái và quy tắc ghi nhận tiền đến |
| Khoản tiền mở ban đầu theo sản phẩm | Điều khoản số dư ban đầu và chứng từ nguồn tiền | Có thể là điều kiện để kích hoạt hoặc duy trì sản phẩm |

Không được dùng một dòng “số dư mở tài khoản” không có chứng từ để làm cho tài khoản đạt số dư tối thiểu. Nếu khoản tiền đến đang chờ xác nhận, cần thể hiện đúng trạng thái chờ và không tính vào số dư khả dụng nếu chính sách chưa cho phép.

### Ví dụ ghi Có tiền ban đầu

Khách hàng mở tài khoản thanh toán VND và nộp 1.000.000 VND tại quầy. Giả sử không có phí mở tài khoản và khoản tiền được ghi sổ ngay:

| Sự kiện | Số dư sổ cái | Tiền đang giữ | Số dư khả dụng |
|---|---:|---:|---:|
| Tài khoản vừa được tạo, chưa nộp tiền | 0 | 0 | 0 |
| Nộp tiền 1.000.000 VND đã ghi sổ | 1.000.000 | 0 | 1.000.000 |
| Có khoản phong tỏa 200.000 VND theo điều kiện sản phẩm | 1.000.000 | 200.000 | 800.000 |

Ví dụ giả định không có thấu chi và khoản hạn chế khác. Nếu sản phẩm yêu cầu duy trì số dư tối thiểu 500.000 VND, khách hàng chỉ có thể sử dụng phần khả dụng theo quy tắc sản phẩm; không được hiểu toàn bộ số dư sổ cái là số tiền có thể rút.

## 8. Nghiệm thu giao dịch đầu tiên

Giao dịch đầu tiên là bằng chứng quan trọng cho thấy tài khoản có thể được sử dụng, nhưng phải xác định rõ đó là giao dịch ghi Có hay ghi Nợ, loại giao dịch nào được coi là giao dịch đầu tiên và có điều kiện nào cần hoàn tất trước.

### Giao dịch ghi Có đầu tiên

Ví dụ khách hàng nhận 2.000.000 VND từ một tài khoản khác:

- Xác định tài khoản thụ hưởng đúng là tài khoản vừa mở.
- Kiểm tra tài khoản đang được phép nhận tiền.
- Đối chiếu mã tham chiếu và dữ liệu người chuyển theo yêu cầu.
- Xác nhận số tiền, loại tiền và trạng thái giao dịch.
- Kiểm tra bút toán ghi Có và số dư sau giao dịch.
- Kiểm tra sao kê và thông báo cho khách hàng.

Nếu tài khoản mới chỉ được phép nhận tiền, giao dịch ghi Có có thể thành công trong khi quyền rút hoặc chuyển tiền vẫn bị hạn chế. Nghiệm thu phải kiểm tra đúng quyền theo trạng thái, không yêu cầu hệ thống cho phép mọi loại giao dịch.

### Giao dịch ghi Nợ đầu tiên

Ví dụ khách hàng chuyển 300.000 VND từ tài khoản vừa mở, phí 3.000 VND:

| Trường | Giá trị minh họa |
|---|---|
| Số dư khả dụng trước giao dịch | 1.000.000 VND |
| Số tiền chuyển | 300.000 VND |
| Phí theo biểu phí | 3.000 VND |
| Tổng số tiền phải chịu | 303.000 VND |
| Số dư khả dụng dự kiến sau giao dịch | 697.000 VND |

Nếu ngân hàng giữ tiền trước, số dư khả dụng giảm 303.000 VND nhưng số dư sổ cái chưa đổi. Khi ghi sổ, tài khoản nguồn được ghi Nợ 300.000 VND tiền chuyển và 3.000 VND phí; khoản giữ tương ứng được giải tỏa. Nếu giao dịch bị từ chối trước ghi sổ, khoản giữ phải được giải tỏa và không được ghi Nợ tiền gốc hoặc phí nếu điều kiện thu phí chưa phát sinh.

### Bộ chứng từ giao dịch đầu tiên

| Chứng từ/dữ liệu | Mục đích |
|---|---|
| Lệnh giao dịch | Xác định ai yêu cầu, tài khoản nào, số tiền và loại giao dịch |
| Kết quả xác thực/phê duyệt | Chứng minh người thực hiện có quyền |
| Kiểm tra số dư và hạn mức | Chứng minh tài khoản đủ điều kiện tại thời điểm chấp nhận |
| Mã giao dịch | Tra cứu vòng đời giao dịch |
| Chứng từ ghi sổ | Xác định bút toán Nợ/Có và phí |
| Sao kê | Xác nhận biến động số dư hiển thị cho khách hàng |
| Biên nhận/thông báo | Xác nhận trạng thái và thông tin tra cứu |
| Kết quả đối tác (nếu có) | Xác nhận giao dịch liên ngân hàng hoặc bên ngoài |

Không được kết luận giao dịch đầu tiên thành công chỉ dựa trên thông báo “đã gửi yêu cầu”. Cần xác định trạng thái mà sản phẩm cam kết, bằng chứng ghi sổ và xác nhận thanh toán tương ứng.

## 9. Phân biệt gửi lại giao dịch với hai giao dịch độc lập

Khi khách hàng thực hiện giao dịch đầu tiên, phản hồi có thể bị mất hoặc đến chậm. Nếu khách hàng bấm gửi lại, ngân hàng cần xác định đây là lần gửi lại cùng lệnh hay một chỉ thị mới.

### Một lệnh được gửi lại

Khách hàng tạo lệnh ORD-OPEN-01 chuyển 300.000 VND, phí 3.000 VND. Ngân hàng đã ghi sổ nhưng phản hồi bị gián đoạn. Kênh gửi lại với cùng mã lệnh và khóa chống gửi trùng:

| Dấu vết | Lần gửi đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh nghiệp vụ | ORD-OPEN-01 | ORD-OPEN-01 |
| Khóa chống gửi trùng | IDEM-OPEN-01 | IDEM-OPEN-01 |
| Mã lần gửi | REQ-01 | REQ-02 |
| Mã giao dịch lõi | TX-OPEN-01 | Trả lại TX-OPEN-01 |
| Mã bút toán | JRN-OPEN-01 | Không tạo bộ mới |
| Tổng tiền ghi Nợ | 303.000 VND | Không tăng thêm |

Lần gửi lại phải trả về kết quả của lệnh gốc và không tạo bút toán thứ hai. Nếu lệnh gốc chưa rõ kết quả, phải tra cứu theo mã gốc trước khi quyết định gửi tiếp. Không tạo một lệnh mới với khóa khác chỉ để thử lại.

### Hai lệnh độc lập

Nếu khách hàng chủ động tạo ORD-OPEN-01 và ORD-OPEN-02 như hai chỉ thị riêng, có bằng chứng xác thực/phê duyệt riêng và đáp ứng điều kiện số dư/hạn mức, ngân hàng phải xử lý từng lệnh riêng. Hai lệnh có thể cùng số tiền và cùng người thụ hưởng. Mỗi lệnh có mã giao dịch, bút toán và khoản phí tương ứng theo biểu phí.

Không gộp hai giao dịch chỉ vì chúng phát sinh ngay sau khi mở tài khoản hoặc có cùng dữ liệu người thụ hưởng. Ngược lại, không coi hai lần gửi cùng một lệnh là hai giao dịch chỉ vì mã lần gửi khác nhau.

## 10. Ngoại lệ trong quy trình mở tài khoản

| Ngoại lệ | Dấu hiệu | Cách xử lý nghiệp vụ |
|---|---|---|
| Hồ sơ thiếu dữ liệu | Thiếu trường bắt buộc hoặc giấy tờ | Giữ trạng thái chờ bổ sung; không phê duyệt khi điều kiện bắt buộc chưa đủ |
| KYC chưa hoàn tất | Nguồn xác minh chưa phản hồi hoặc có sai lệch | Chuyển đúng trạng thái; không cấp quyền vượt phạm vi được phép |
| Trùng hồ sơ khách hàng | Có CIF/hồ sơ cũ cùng dữ liệu định danh | Tra soát khả năng trùng; không tự tạo mới hoặc gộp nhầm |
| Người ký sai thẩm quyền | Người nộp hồ sơ không có quyền đại diện/ủy quyền | Yêu cầu căn cứ hợp lệ hoặc chuyển cấp xử lý |
| Phê duyệt thiếu cấp | Thiếu người duyệt hoặc người duyệt không đúng vai trò | Không chuyển sang tạo/kích hoạt theo quy tắc yêu cầu đủ duyệt |
| Tạo tài khoản sai sản phẩm/loại tiền | Số tài khoản gắn sai cấu hình hoặc thông tin | Dừng kích hoạt; xử lý điều chỉnh theo quy trình có dấu vết, không che giấu lịch sử |
| Tài khoản đã tạo nhưng chưa kích hoạt | Có số tài khoản nhưng còn điều kiện | Chỉ cho phép các hành động được quy định; thông báo điều kiện còn thiếu |
| Nộp tiền ban đầu chưa xác nhận | Có lệnh chuyển đến nhưng chưa có kết quả cuối | Theo dõi giao dịch chờ; không ghi nhận số dư khả dụng trước điều kiện |
| Giao dịch đầu tiên bị từ chối | Không đủ số dư, hạn mức, quyền hoặc trạng thái tài khoản | Trả đúng lý do; giải tỏa khoản giữ nếu có; không ghi sổ trái quy tắc |
| Giao dịch đầu tiên chưa rõ kết quả | Kênh mất phản hồi sau khi gửi | Tra cứu theo mã gốc, đối chiếu bút toán và đối tác trước khi thử lại |
| Thu phí sai | Sai biểu phí, ưu đãi hoặc thời điểm hiệu lực | Tra soát, điều chỉnh/hoàn phí bằng chứng từ liên kết |
| Kích hoạt sai quyền | Người dùng được chuyển tiền hoặc duyệt lệnh vượt quyền | Hạn chế quyền bị cấp sai và xử lý dấu vết theo quy trình kiểm soát |

Mỗi ngoại lệ cần có mã hồ sơ hoặc mã giao dịch, trạng thái, lý do, tài liệu còn thiếu, người/bộ phận chịu trách nhiệm và điều kiện chuyển bước. Không được dùng một trạng thái “thất bại” chung nếu cần phân biệt từ chối, chờ bổ sung, hủy, lỗi tạo tài khoản hoặc chưa rõ kết quả giao dịch.

## 11. Đối soát hồ sơ và số dư sau giao dịch đầu tiên

Sau giao dịch đầu tiên, cần đối chiếu ít nhất bốn lớp dữ liệu:

1. **Hồ sơ mở tài khoản**: khách hàng, sản phẩm, loại tiền, điều khoản, biểu phí và quyết định phê duyệt.
2. **Thông tin tài khoản**: CIF, số tài khoản, trạng thái, ngày hiệu lực, quyền kênh và hạn mức.
3. **Giao dịch và bút toán**: lệnh gốc, mã giao dịch, mã bút toán, tài khoản Nợ/Có, tiền gốc, phí và số dư.
4. **Thông tin khách hàng nhận được**: biên nhận, sao kê, thông báo và trạng thái trên kênh.

Các câu hỏi đối soát:

- Giao dịch có phát sinh trên đúng tài khoản vừa mở không?
- Người thực hiện có quyền theo hồ sơ đã duyệt không?
- Số tiền và loại tiền có khớp lệnh không?
- Phí có khớp biểu phí và quyền ưu đãi tại thời điểm giao dịch không?
- Bút toán có đủ đối ứng và cân bằng theo quy tắc kế toán không?
- Số dư sổ cái, khoản giữ và số dư khả dụng có được cập nhật đúng không?
- Sao kê có hiển thị đúng nội dung và ngày hạch toán không?
- Nếu giao dịch qua hệ thống thanh toán bên ngoài, có mã tham chiếu và kết quả phù hợp không?

### Ví dụ đối chiếu sau giao dịch đầu tiên

Giả sử tài khoản mới nhận 1.000.000 VND, sau đó chuyển 300.000 VND và trả phí 3.000 VND:

| Sự kiện | Số dư sổ cái | Khoản giữ | Số dư khả dụng |
|---|---:|---:|---:|
| Sau khi nộp tiền ban đầu | 1.000.000 | 0 | 1.000.000 |
| Giữ tiền cho lệnh chuyển và phí | 1.000.000 | 303.000 | 697.000 |
| Ghi sổ chuyển tiền và thu phí | 697.000 | 0 | 697.000 |

Tài khoản nguồn giảm tổng cộng 303.000 VND. Nếu tài khoản thụ hưởng là tài khoản nội bộ, số dư bên nhận tăng 300.000 VND theo bút toán đối ứng; phí 3.000 VND được ghi nhận theo tài khoản thu phí của ngân hàng. Tổng Nợ/Có phải cân bằng theo cách hạch toán áp dụng.

Nếu giao dịch bị từ chối trước ghi sổ, trạng thái cuối phải phản ánh việc không phát sinh bút toán tiền gốc và khoản giữ 303.000 VND được giải tỏa. Nếu giao dịch đã ghi Nợ nhưng kết quả bên ngoài chưa rõ, cần giữ trạng thái chờ đối soát và không tạo một giao dịch thứ hai.

## 12. Yêu cầu khi tải cao và xử lý giao dịch chưa rõ kết quả

Tải cao có thể khiến nhiều hồ sơ cùng yêu cầu mở tài khoản, nhiều lệnh nộp tiền đến đồng thời hoặc nhiều giao dịch đầu tiên được gửi trên cùng tài khoản. Nghiệm thu phải đánh giá cả độ trễ và tính đúng đắn của hồ sơ, quyền giao dịch, số dư.

### Độ trễ theo từng giai đoạn

Không dùng một chỉ số “thời gian mở tài khoản” duy nhất nếu quy trình có nhiều bước phụ thuộc vào xác minh bên ngoài. Cần tách:

- Thời gian tiếp nhận đăng ký và cấp mã hồ sơ.
- Thời gian kiểm tra dữ liệu, giấy tờ và KYC.
- Thời gian phê duyệt sau khi hồ sơ đủ điều kiện.
- Thời gian tạo CIF/tài khoản sau phê duyệt.
- Thời gian kích hoạt kênh và quyền sử dụng.
- Thời gian ghi nhận giao dịch đầu tiên và cập nhật số dư.

SLA cần nêu rõ mốc bắt đầu/kết thúc, điều kiện hồ sơ đầy đủ, thời gian chờ nguồn bên ngoài và phân vị P95/P99 theo kênh. Ví dụ minh họa, ngân hàng có thể đặt mục tiêu cấp mã tiếp nhận trong vài giây và tạo tài khoản trong một khoảng thời gian xác định sau khi hồ sơ đã đủ điều kiện; con số chính thức phải theo năng lực, thỏa thuận và chính sách từng sản phẩm. Không tính thời gian chờ khách hàng bổ sung giấy tờ như thời gian xử lý nội bộ nếu SLA quy định tách riêng.

### Tính đúng số dư và quyền khi giao dịch đồng thời

Giả sử tài khoản mới có 1.000.000 VND khả dụng và nhận đồng thời hai lệnh độc lập, mỗi lệnh cần tổng ghi Nợ 700.000 VND. Nếu cả hai cùng kiểm tra trên số dư cũ rồi được chấp nhận, tổng tiền giữ vượt số dư. Quy tắc nghiệp vụ phải bảo đảm tổng tiền được giữ/ghi Nợ không vượt số dư khả dụng và hạn mức thấu chi hợp lệ.

Các điều kiện cần nghiệm thu:

- Tài khoản chỉ nhận được giao dịch khi trạng thái và loại tài khoản cho phép.
- Quyền ghi Nợ, ghi Có và kênh được áp dụng đúng theo trạng thái sau mở.
- Kiểm tra số dư và dành tiền phải nhất quán khi nhiều giao dịch đồng thời.
- Một lệnh được gửi lại chỉ tạo một hiệu ứng tài chính; hai lệnh độc lập được xử lý riêng.
- Phí và quyền ưu đãi được tính đúng một lần cho mỗi giao dịch nghiệp vụ.
- Không có giao dịch đầu tiên ghi sổ trước khi điều kiện KYC, phê duyệt và kích hoạt bắt buộc hoàn tất.
- Mọi giao dịch chưa rõ kết quả phải truy vết được từ lệnh gốc đến bút toán và dữ liệu đối tác.

### Giao dịch chưa rõ kết quả

Nếu ngân hàng gửi lệnh nhưng mất phản hồi, không thể kết luận giao dịch thất bại chỉ vì kênh không nhận được thông báo. Cần:

1. Giữ nguyên mã lệnh và khóa chống gửi trùng.
2. Lưu thời điểm, tài khoản nguồn, số tiền, loại tiền, người thụ hưởng và mã tham chiếu.
3. Tra cứu trạng thái tại ngân hàng lõi và hệ thống thanh toán/đối tác.
4. Kiểm tra bút toán ghi Nợ/Có, khoản giữ và sao kê.
5. Nếu giao dịch đã thực hiện, cập nhật kết quả cho đúng lệnh và trả lại kết quả đó khi khách hàng tra cứu/gửi lại.
6. Nếu có bằng chứng chưa thực hiện, tiếp tục theo quy tắc kênh bằng mã lệnh gốc.
7. Nếu chưa thể xác định trong thời hạn, chuyển danh sách ngoại lệ có người phụ trách và thời hạn xử lý.

Tài khoản mới mở cần được theo dõi đặc biệt ở giao dịch đầu tiên vì khách hàng có thể chưa quen trạng thái và dễ gửi lại khi phản hồi chậm. Thông báo cần phân biệt rõ đã tiếp nhận, đang xử lý, đã ghi sổ và đã hoàn tất. Không yêu cầu khách hàng tạo lệnh mới với khóa khác khi lệnh trước còn chưa rõ kết quả.

## 13. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| AO-01 | Khách hàng gửi đăng ký mở tài khoản | Có mã hồ sơ, thời điểm, kênh, loại khách hàng và sản phẩm được yêu cầu |
| AO-02 | Hồ sơ cá nhân hoặc tổ chức được tiếp nhận | Trường bắt buộc và giấy tờ phù hợp được ghi nhận; hồ sơ thiếu có trạng thái chờ |
| AO-03 | KYC chưa hoàn tất hoặc có sai lệch trọng yếu | Không chuyển hồ sơ sang trạng thái đủ điều kiện mở nếu chính sách yêu cầu KYC hoàn tất |
| AO-04 | Người đại diện/ủy quyền nộp hồ sơ | Xác minh đúng danh tính, căn cứ, phạm vi và thời hạn quyền đại diện |
| AO-05 | Khách hàng chấp thuận điều khoản và biểu phí | Lưu phiên bản, thời điểm, phương thức và chủ thể chấp thuận |
| AO-06 | Hồ sơ cần một hoặc nhiều cấp phê duyệt | Chỉ chuyển bước khi đủ người đúng vai trò và đúng thẩm quyền |
| AO-07 | Tạo CIF/tài khoản | CIF, số tài khoản, chủ thể, sản phẩm, loại tiền và ngày hiệu lực khớp hồ sơ đã duyệt |
| AO-08 | Tài khoản được tạo nhưng chưa kích hoạt | Trạng thái và quyền sử dụng phản ánh đúng điều kiện còn thiếu |
| AO-09 | Tài khoản hoạt động | Quyền ghi Nợ/Có, kênh, hạn mức và phí đúng sản phẩm |
| AO-10 | Kích hoạt ngân hàng số/thẻ/kênh doanh nghiệp | Người dùng và phương tiện xác thực gắn đúng tài khoản và vai trò |
| AO-11 | Nộp tiền ban đầu | Chứng từ và bút toán ghi Có đúng số tiền, loại tiền; số dư cập nhật đúng |
| AO-12 | Giao dịch đầu tiên là ghi Có | Tài khoản nhận tiền đúng, được phép ghi Có và trạng thái/số dư khớp chứng từ |
| AO-13 | Giao dịch đầu tiên là ghi Nợ | Kiểm tra đủ số dư, hạn mức, quyền, phí; bút toán và số dư sau giao dịch đúng |
| AO-14 | Giao dịch đầu tiên bị từ chối | Lý do rõ; không có bút toán trái quy tắc; khoản giữ được giải tỏa |
| AO-15 | Giao dịch đầu tiên được gửi lại cùng lệnh | Chỉ có một giao dịch và một hiệu ứng tài chính; trả lại kết quả gốc |
| AO-16 | Hai giao dịch đầu tiên là hai chỉ thị độc lập | Mỗi lệnh có bằng chứng riêng, mã giao dịch và bút toán riêng |
| AO-17 | Thu phí hoặc áp dụng ưu đãi | Phí đúng biểu phí/điều kiện/thời hạn; tổng tiền ghi Nợ đúng |
| AO-18 | Tài khoản tổ chức có nhiều người dùng | Quyền lập lệnh, phê duyệt, tra cứu và hạn mức theo đúng ma trận |
| AO-19 | Đối soát sau giao dịch đầu tiên | Hồ sơ, tài khoản, lệnh, bút toán, sao kê và dữ liệu đối tác khớp hoặc có ngoại lệ được quản lý |
| AO-20 | Tải cao và giao dịch đồng thời | Đáp ứng SLA đã chốt; không vượt số dư/hạn mức, không ghi Nợ trùng, không cấp quyền sai |
| AO-21 | Mất phản hồi hoặc kết quả chưa rõ | Tra cứu theo mã gốc; không tạo giao dịch mới gây trùng; ngoại lệ có người và thời hạn |
| AO-22 | Thay đổi thông tin/quyền sau khi mở | Có căn cứ, phê duyệt, thời điểm hiệu lực và lịch sử thay đổi |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — mở tài khoản cá nhân và nộp tiền ban đầu**

- Khách hàng đăng ký tài khoản thanh toán VND, hoàn tất KYC, chấp thuận điều khoản và được phê duyệt.
- Ngân hàng tạo CIF và tài khoản; khách hàng nộp 1.000.000 VND tại quầy.
- Kết quả đạt: hồ sơ và tài khoản liên kết đúng; chứng từ nộp tiền có đủ thông tin; số dư sổ cái và khả dụng tăng đúng 1.000.000 VND nếu không có khoản giữ.

**Tình huống 2 — tổ chức mở tài khoản với phân quyền maker/checker**

- Doanh nghiệp cung cấp hồ sơ pháp lý và danh sách người dùng; người A được lập lệnh, người B được phê duyệt, người C chỉ được tra cứu.
- Kết quả đạt: người dùng được gắn đúng vai trò và phạm vi; A không tự phê duyệt; C không tạo lệnh; mọi giao dịch được ghi nhận theo đúng thẩm quyền.

**Tình huống 3 — giao dịch ghi Nợ đầu tiên**

- Tài khoản có 1.000.000 VND khả dụng; khách hàng chuyển 300.000 VND, phí 3.000 VND.
- Kết quả đạt: tổng ghi Nợ là 303.000 VND; số dư còn 697.000 VND; bút toán tiền gốc và phí có đối ứng; sao kê hiển thị đúng.

**Tình huống 4 — gửi lại do mất phản hồi**

- Giao dịch đầu tiên đã ghi sổ nhưng kênh không nhận được phản hồi; khách hàng gửi lại cùng mã lệnh/khóa chống gửi trùng.
- Kết quả đạt: trả lại trạng thái giao dịch gốc; không phát sinh bút toán ghi Nợ, phí hoặc lần tiêu thụ ưu đãi thứ hai.

**Tình huống 5 — hai lệnh độc lập cạnh tranh số dư**

- Tài khoản mới có 1.000.000 VND khả dụng; hai lệnh độc lập, mỗi lệnh cần tổng ghi Nợ 700.000 VND, được gửi đồng thời.
- Kết quả đạt: chỉ chấp nhận tổng số tiền không vượt số dư khả dụng và hạn mức được phép; kết quả từng lệnh rõ ràng; không để số dư âm ngoài thỏa thuận.

**Tình huống 6 — mất phản hồi khi nhận tiền từ ngân hàng khác**

- Tài khoản mới nhận một khoản chuyển đến; ngân hàng chưa nhận được phản hồi cuối từ hệ thống thanh toán.
- Kết quả đạt: giao dịch ở trạng thái chờ/chưa rõ theo quy tắc; không hiển thị số dư khả dụng khi chưa đủ điều kiện; sau khi đối soát, ghi Có đúng một lần.

## 14. Checklist nghiệm thu từ đăng ký đến giao dịch đầu tiên

Trước khi xác nhận một hồ sơ mở tài khoản hoàn tất, hãy kiểm tra:

1. Khách hàng đã đăng ký đúng loại tài khoản, loại tiền và mục đích chưa?
2. Giấy tờ và thông tin nhận dạng đã được xác minh theo yêu cầu chưa?
3. Người đăng ký, người đại diện và người được ủy quyền có đúng tư cách và phạm vi quyền không?
4. Với tổ chức, người lập lệnh, người phê duyệt và người tra cứu đã được xác định riêng chưa?
5. Khách hàng đã chấp thuận đúng phiên bản điều khoản và biểu phí chưa?
6. Hồ sơ có đủ cấp phê duyệt và căn cứ phê duyệt không?
7. CIF, số tài khoản, sản phẩm, loại tiền và ngày hiệu lực có đúng không?
8. Trạng thái tài khoản và quyền ghi Nợ/Có có phản ánh đúng điều kiện kích hoạt không?
9. Kênh số, thẻ hoặc quyền doanh nghiệp có gắn đúng khách hàng và vai trò không?
10. Tiền mở ban đầu hoặc giao dịch ghi Có đầu tiên có chứng từ và bút toán hợp lệ không?
11. Giao dịch đầu tiên có được kiểm tra số dư, hạn mức, phí và quyền phê duyệt không?
12. Nếu có gửi lại, hủy hoặc kết quả chưa rõ, hệ thống có tránh ghi nhận trùng và có cách đối soát không?
13. Số dư sổ cái, khoản giữ, số dư khả dụng và sao kê có khớp không?
14. Mọi ngoại lệ có trạng thái, người phụ trách, thời hạn và bằng chứng xử lý không?

Hồ sơ mở tài khoản chỉ nên được nghiệm thu hoàn tất khi có thể lần theo liên tục từ **đăng ký của khách hàng, kết quả KYC, điều khoản đã chấp thuận, quyết định phê duyệt, tài khoản được tạo và kích hoạt đến giao dịch đầu tiên cùng bút toán, số dư và thông báo tương ứng**. Chuỗi bằng chứng này giúp ngân hàng chứng minh khách hàng được mở đúng sản phẩm, được cấp đúng quyền và giao dịch đầu tiên được xử lý đúng quy tắc.
