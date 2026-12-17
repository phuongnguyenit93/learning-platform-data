# Mở tài khoản từ xa và các kết quả xác minh chưa hoàn tất

Mở tài khoản từ xa cho phép khách hàng bắt đầu và hoàn thành một phần hoặc toàn bộ thủ tục mở tài khoản mà không cần đến quầy. Trong nghiệp vụ ngân hàng, điểm quyết định không phải là ứng dụng đã nhận đủ màn hình thông tin hay đã cấp một dãy số tài khoản, mà là ngân hàng đã hoàn tất những bước xác minh bắt buộc, chấp thuận quan hệ tài khoản và kích hoạt đúng phạm vi quyền giao dịch hay chưa.

Một hồ sơ có thể đi qua nhiều kết quả: dữ liệu được nhận nhưng chưa xác minh, giấy tờ đọc được nhưng danh tính chưa khớp, xác minh tự động không kết luận được, cần kiểm tra thủ công, đã xác minh danh tính nhưng còn kiểm soát khác, hoặc đã được chấp thuận và kích hoạt. Mỗi kết quả phải dẫn tới quyền nghiệp vụ rõ ràng. Nếu trạng thái chưa hoàn tất mà vẫn cho phép nhận tiền, chuyển tiền hoặc phát hành dịch vụ, ngân hàng phải có căn cứ pháp lý và chính sách cụ thể cho quyền đó.

Bài này tập trung vào mở tài khoản ngân hàng từ xa, chủ yếu là tài khoản thanh toán cá nhân và các trường hợp tổ chức cần người đại diện thực hiện hồ sơ. Quy định về nhận biết khách hàng, xác thực điện tử, tài khoản thanh toán, dữ liệu định danh và phòng chống rửa tiền có thể thay đổi theo thời gian. Khi triển khai tại Việt Nam, ngân hàng phải đối chiếu văn bản có hiệu lực tại ngày mở tài khoản, loại khách hàng, phương thức xác minh và sản phẩm cụ thể. Các mô hình trạng thái, bút toán và tiêu chí dưới đây là khung nghiệp vụ để làm rõ kết quả cần kiểm soát, không thay thế điều kiện pháp lý của từng ngân hàng.

## 1. Phạm vi và kết quả của việc mở tài khoản từ xa

### 1.1. Mở hồ sơ, mở tài khoản và kích hoạt là các mốc khác nhau

Trong hành trình số, khách hàng có thể nhìn thấy một mã hồ sơ hoặc số tài khoản trước khi toàn bộ quy trình hoàn tất. Cần phân biệt:

| Mốc | Ý nghĩa nghiệp vụ | Quyền có thể có |
|---|---|---|
| Tạo hồ sơ đăng ký | Ngân hàng nhận thông tin ban đầu và cấp mã theo dõi | Tiếp tục khai báo, tải giấy tờ, xác thực; chưa mặc nhiên có tài khoản thanh toán |
| Xác minh danh tính | Ngân hàng đã kiểm tra danh tính theo phương thức được phép và lưu kết quả | Có thể chuyển sang bước phê duyệt mở tài khoản nếu các điều kiện khác đạt |
| Chấp thuận mở tài khoản | Ngân hàng xác nhận đã đáp ứng điều kiện mở tài khoản và chấp nhận thỏa thuận | Có thể cấp số tài khoản chính thức và thiết lập trạng thái tài khoản theo quy định |
| Kích hoạt | Tài khoản được bật các chức năng đã được chấp thuận | Chỉ sử dụng các chức năng, kênh và hạn mức đã được cấp |
| Mở rộng quyền sử dụng | Khách hàng hoàn tất điều kiện bổ sung hoặc xác thực tăng cường | Ngân hàng có thể mở thêm chức năng/hạn mức sau khi kiểm tra và phê duyệt |

Các mốc trên có thể được gộp hoặc sắp xếp khác nhau theo sản phẩm. Tuy nhiên, hồ sơ phải xác định được mốc nào đã hoàn thành và quyền nào được cấp. Một mã hồ sơ không phải là tài khoản; một số tài khoản đã được cấp cũng không có nghĩa mọi kênh giao dịch đã sẵn sàng.

### 1.2. Xác minh danh tính không đồng nghĩa với chấp thuận mọi dịch vụ

Xác minh danh tính trả lời câu hỏi khách hàng có đúng là người hoặc tổ chức đã khai báo hay không. Ngân hàng còn phải kiểm tra điều kiện mở tài khoản, người đại diện, quyền ký, mục đích quan hệ, sàng lọc và các kiểm soát bắt buộc khác. Một khách hàng xác minh danh tính thành công vẫn có thể cần kiểm tra AML, thông tin thuế, chủ sở hữu hưởng lợi hoặc điều kiện sản phẩm.

Ngược lại, một lỗi kỹ thuật đọc giấy tờ không tự động chứng minh khách hàng gian lận. Hệ thống phải phân biệt lỗi chất lượng ảnh, lỗi thiết bị, dữ liệu không khớp, không thể xác minh và dấu hiệu giả mạo để đưa ra hướng xử lý phù hợp.

### 1.3. Mở từ xa áp dụng cho loại khách hàng nào

Điều kiện mở từ xa phụ thuộc quy định, loại tài khoản và chính sách của ngân hàng. Với cá nhân, quy trình thường xác minh người đứng tên, giấy tờ định danh, khuôn mặt hoặc phương thức xác thực điện tử được chấp nhận. Với tổ chức, cần xác minh pháp nhân, người đại diện, quyền đại diện, người được ủy quyền và chủ sở hữu hưởng lợi khi thuộc phạm vi yêu cầu.

Không được mặc định một phương thức dành cho cá nhân có thể dùng nguyên trạng cho pháp nhân. Người đại diện hoàn thành xác thực của chính mình chưa đủ để chứng minh tổ chức đã được xác minh và người đó có quyền mở tài khoản thay tổ chức.

## 2. Hồ sơ và dữ liệu đầu vào

### 2.1. Hồ sơ cá nhân

Thông tin thường cần cho hồ sơ mở tài khoản cá nhân gồm:

- Họ tên, ngày sinh, quốc tịch và thông tin định danh theo giấy tờ được chấp nhận.
- Số giấy tờ, ngày cấp, ngày hết hạn, cơ quan cấp và các dữ liệu cần thiết để kiểm tra tính hợp lệ.
- Địa chỉ cư trú, địa chỉ liên hệ và thông tin liên lạc theo yêu cầu của sản phẩm/quy định.
- Hình ảnh giấy tờ hoặc dữ liệu định danh điện tử được phép khai thác.
- Dữ liệu xác thực khách hàng: ảnh khuôn mặt, kết quả kiểm tra sự hiện diện hoặc phương thức tương đương theo quy định.
- Thông tin nghề nghiệp, mục đích mở tài khoản, nhu cầu sử dụng và dữ liệu khác cần thiết cho kiểm soát rủi ro.
- Thỏa thuận mở và sử dụng tài khoản, lựa chọn dịch vụ, biểu phí, điều khoản thông báo và xác nhận chấp thuận.

Ngân hàng phải xác định trường nào bắt buộc, trường nào chỉ cần trong trường hợp nhất định và trường nào được phép để trống. Không yêu cầu dữ liệu vượt quá mục đích hoặc lưu trữ bản sao giấy tờ/biometric ngoài phạm vi cần thiết và căn cứ được phép.

### 2.2. Hồ sơ tổ chức và người đại diện

Hồ sơ tổ chức thường cần thông tin pháp nhân, mã số đăng ký/mã số thuế, địa chỉ, ngành nghề, người đại diện theo pháp luật, người được ủy quyền và quyền sử dụng tài khoản. Tùy loại hình, ngân hàng còn phải xác minh chủ sở hữu hưởng lợi, cơ cấu sở hữu và các cá nhân kiểm soát tổ chức.

Các kiểm tra cần tách biệt:

- Pháp nhân có tồn tại và đang ở trạng thái pháp lý phù hợp không?
- Người đại diện có đúng là người có thẩm quyền theo hồ sơ pháp lý không?
- Người thao tác mở tài khoản có phải người đại diện hoặc người được ủy quyền hợp lệ không?
- Phạm vi ủy quyền có bao gồm mở tài khoản, đăng ký dịch vụ và xác lập người sử dụng không?
- Quy tắc chữ ký/phê duyệt của tổ chức yêu cầu một hay nhiều người chấp thuận?
- Chủ sở hữu hưởng lợi và người kiểm soát đã được xác định theo yêu cầu áp dụng chưa?

Nếu người đại diện được xác minh thành công nhưng giấy ủy quyền hết hạn hoặc không bao gồm quyền mở tài khoản, hồ sơ tổ chức chưa đủ điều kiện để chấp thuận. Không dùng kết quả xác minh cá nhân thay cho xác minh tư cách đại diện.

### 2.3. Sự đồng ý và bằng chứng chấp thuận

Hồ sơ phải lưu phiên bản điều khoản khách hàng đã xem và chấp thuận, thời điểm, phương thức xác nhận, thông tin tài khoản/sản phẩm liên quan và bằng chứng về người chấp thuận. Nếu khách hàng thay đổi loại tài khoản, loại tiền hoặc dịch vụ trước khi hoàn tất, cần xác định có phải lấy lại chấp thuận hay không.

Một nút bấm hoặc dấu tích chỉ có giá trị khi được gắn với đúng khách hàng, đúng phiên giao dịch, đúng nội dung điều khoản và phương thức xác thực được chấp nhận. Không ghi nhận khách hàng đã đồng ý nếu ứng dụng chỉ tải trang điều khoản mà không có hành động xác nhận hợp lệ.

## 3. Các bước nghiệp vụ trong hành trình mở từ xa

### 3.1. Khởi tạo hồ sơ và kiểm tra dữ liệu cơ bản

Khách hàng chọn loại tài khoản, nhập thông tin và cung cấp dữ liệu theo hướng dẫn. Ngân hàng tạo mã hồ sơ duy nhất để theo dõi toàn bộ quá trình. Trước khi chuyển sang xác minh, hệ thống kiểm tra trường bắt buộc, định dạng, tính nhất quán cơ bản và dấu hiệu hồ sơ đã tồn tại.

Nếu khách hàng bỏ dở, hồ sơ được lưu ở trạng thái nháp hoặc hết hạn theo chính sách. Không tạo tài khoản hoạt động hoặc ghi nhận tiền gửi chỉ vì khách hàng đã nhập đủ một số trường. Khi khách hàng tiếp tục, ngân hàng cần xác định dữ liệu nào còn hiệu lực, dữ liệu nào cần xác minh lại và liệu phiên xác thực cũ còn hợp lệ.

### 3.2. Thu nhận và kiểm tra giấy tờ

Khách hàng chụp, tải lên hoặc chia sẻ dữ liệu giấy tờ qua phương thức được ngân hàng chấp nhận. Kiểm tra chất lượng đầu vào gồm ảnh có đủ sáng, rõ nét, không mất góc, không bị che, đúng mặt giấy tờ và có thể đọc được.

Nhận dạng ký tự (OCR) có thể trích xuất họ tên, số giấy tờ, ngày sinh và ngày hết hạn. OCR chỉ là bước đọc dữ liệu; không phải bằng chứng độc lập rằng giấy tờ thật hoặc thuộc về người đang thao tác. Dữ liệu trích xuất cần được đối chiếu với ảnh, dữ liệu xác thực hoặc nguồn dữ liệu hợp pháp khác.

Kết quả kiểm tra giấy tờ nên phân biệt:

- Đọc thành công, dữ liệu nhất quán và giấy tờ đáp ứng điều kiện kiểm tra.
- Ảnh không đạt chất lượng, cần chụp lại.
- Không đọc được một hoặc nhiều trường, cần bổ sung dữ liệu.
- Giấy tờ hết hạn hoặc không thuộc loại được chấp nhận.
- Dữ liệu không khớp với nguồn xác minh hoặc hồ sơ hiện có.
- Có dấu hiệu chỉnh sửa, giả mạo hoặc sử dụng giấy tờ của người khác, cần chuyển kiểm tra chuyên trách.

Không chuyển tất cả kết quả lỗi thành “từ chối”. Ảnh mờ cần khách hàng chụp lại; giấy tờ hết hạn cần loại giấy tờ hợp lệ; dấu hiệu giả mạo cần xử lý theo luồng rủi ro.

### 3.3. Xác thực người đang mở tài khoản

Ngân hàng có thể sử dụng đối chiếu khuôn mặt, kiểm tra sự hiện diện (liveness), dữ liệu chip điện tử hoặc phương thức xác thực khác được pháp luật và chính sách cho phép. Mục tiêu là xác định người đang thực hiện quy trình phù hợp với chủ thể trên giấy tờ và chống việc sử dụng ảnh chụp, video phát lại, mặt nạ hoặc dữ liệu giả mạo.

Kết quả xác thực cần lưu phương thức, thời điểm, phiên bản quy tắc, kết quả và lý do cần kiểm tra lại. Một điểm số so khớp không đạt ngưỡng có thể do chất lượng ảnh hoặc điều kiện chụp; cần có ngưỡng chuyển kiểm tra thủ công và cách xử lý khách hàng không thể hoàn tất phương thức tự động.

Nếu sử dụng chip/định danh điện tử hoặc dữ liệu từ nguồn xác thực bên ngoài, phải ghi nhận nguồn dữ liệu, trạng thái phản hồi, thời điểm truy vấn và phạm vi thông tin được phép sử dụng. Không tự suy diễn rằng đã đọc được chip đồng nghĩa mọi kiểm tra AML hoặc điều kiện mở tài khoản đều hoàn tất.

### 3.4. Kiểm tra trùng lặp và hồ sơ hiện hữu

Trước khi tạo quan hệ tài khoản mới, ngân hàng cần kiểm tra khách hàng đã có hồ sơ hoặc tài khoản hay chưa theo định danh được phép sử dụng. Mục đích là tránh tạo hồ sơ trùng, phát hiện giấy tờ bị sử dụng nhiều lần và bảo đảm chính sách về số lượng tài khoản.

Kết quả có thể là khách hàng đã tồn tại và được phép mở thêm tài khoản, hồ sơ cũ cần cập nhật, dữ liệu trùng nhưng chưa đủ để xác định cùng người, hoặc dấu hiệu sử dụng danh tính bất thường. Không tự động gộp hai hồ sơ chỉ vì tên giống nhau; cũng không tạo khách hàng mới khi định danh duy nhất đã khớp một hồ sơ hiện hữu mà chưa kiểm tra.

### 3.5. Sàng lọc và kiểm soát rủi ro

Ngân hàng thực hiện các kiểm tra bắt buộc về AML, cấm vận, danh sách cảnh báo, mục đích quan hệ, người có liên quan và các điều kiện pháp lý khác. Kết quả có thể cần phân giải trùng tên, yêu cầu thông tin bổ sung hoặc phê duyệt chuyên trách.

Sàng lọc hoàn tất không có nghĩa khách hàng không có rủi ro; nó chỉ cho biết kết quả của lần kiểm tra theo dữ liệu và danh sách tại thời điểm đó. Hồ sơ cần lưu phiên bản danh sách/quy tắc hoặc mã tham chiếu kết quả, thời điểm kiểm tra và cách xử lý cảnh báo. Nếu danh sách cập nhật hoặc phát sinh sự kiện mới trước khi kích hoạt, ngân hàng áp dụng quy tắc kiểm tra lại đã phê duyệt.

### 3.6. Phê duyệt mở tài khoản và thiết lập sản phẩm

Khi các điều kiện bắt buộc đã đạt, ngân hàng chấp thuận mở tài khoản. Hồ sơ cần liên kết khách hàng, loại tài khoản, loại tiền, biểu phí, điều khoản, ngày hiệu lực, đơn vị phê duyệt và kết quả kiểm soát.

Việc cấp số tài khoản, liên kết hồ sơ khách hàng và thiết lập quyền sử dụng phải được thực hiện nhất quán. Nếu ngân hàng cấp trước số tài khoản để phục vụ quy trình, cần đánh dấu rõ số đó là tạm thời hay chính thức, có được dùng để nhận tiền hay không và thời điểm có hiệu lực. Không cho khách hàng hoặc bên chuyển hiểu nhầm số tham chiếu đăng ký là tài khoản có thể nhận tiền.

### 3.7. Kích hoạt và cấp quyền giao dịch

Sau khi mở tài khoản, ngân hàng cấu hình các chức năng theo mức xác minh và chính sách sản phẩm. Có thể có các mốc như chỉ xem thông tin, đổi mật khẩu, nhận tiền, chuyển tiền nội bộ, chuyển liên ngân hàng, giao dịch ngoại tệ, phát hành thẻ hoặc đăng ký ngân hàng số. Quyền cụ thể phải dựa trên quy định hiện hành và quyết định của ngân hàng.

Không mặc định khách hàng đã mở tài khoản thì được sử dụng mọi chức năng. Hạn mức giao dịch, kênh và phương thức xác thực có thể khác nhau theo mức xác minh. Khi khách hàng hoàn tất bước bổ sung, ngân hàng phải kiểm tra lại điều kiện, phê duyệt thay đổi và lưu thời điểm quyền mới có hiệu lực.

## 4. Trạng thái xác minh chưa hoàn tất và hướng xử lý

### 4.1. Mô hình trạng thái gợi ý

| Trạng thái hồ sơ | Ý nghĩa | Hành động tiếp theo | Quyền tài khoản |
|---|---|---|---|
| `DRAFT` | Khách hàng đang nhập dữ liệu | Tiếp tục khai báo hoặc hết hạn hồ sơ | Chưa có quyền tài khoản |
| `SUBMITTED` | Đã gửi hồ sơ, chờ kiểm tra đầu vào | Kiểm tra trường bắt buộc và tính nhất quán | Chưa được coi là đã mở tài khoản |
| `DOCUMENT_RETRY` | Ảnh hoặc dữ liệu giấy tờ không đạt chất lượng | Yêu cầu chụp/tải lại trường cụ thể | Chưa kích hoạt |
| `IDENTITY_PENDING` | Chờ xác minh danh tính hoặc phản hồi từ nguồn xác thực | Tiếp tục truy vấn hoặc chờ kết quả | Chưa cấp quyền phụ thuộc vào xác minh |
| `MANUAL_REVIEW` | Kết quả tự động chưa đủ kết luận | Chuyển kiểm tra viên có thẩm quyền | Giữ ở mức quyền đã được phép, thường chưa kích hoạt |
| `ADDITIONAL_INFO_REQUIRED` | Thiếu thông tin hoặc chứng từ cụ thể | Gửi yêu cầu bổ sung và theo dõi hạn | Theo chính sách của loại thiếu sót; không mặc định được giao dịch |
| `RISK_REVIEW` | Có cảnh báo cần phân giải | Chuyển bộ phận AML/kiểm soát | Áp dụng biện pháp theo căn cứ, không tự động mở rộng quyền |
| `APPROVED` | Điều kiện mở tài khoản đã được chấp thuận | Tạo/liên kết tài khoản và thiết lập sản phẩm | Theo quyết định mở tài khoản |
| `ACTIVE_LIMITED` | Tài khoản hoạt động với một số giới hạn | Hoàn tất điều kiện còn lại hoặc rà soát định kỳ | Chỉ dùng chức năng được cấp rõ ràng |
| `ACTIVE` | Tài khoản được kích hoạt theo phạm vi đầy đủ đã phê duyệt | Duy trì, giám sát và cập nhật hồ sơ | Dùng trong phạm vi sản phẩm/hạn mức |
| `REJECTED` | Hồ sơ bị từ chối có căn cứ | Thông báo trong phạm vi được phép, lưu lý do | Không mở tài khoản |
| `EXPIRED` | Hồ sơ đăng ký hết hiệu lực | Khách hàng khởi tạo lại nếu được phép | Không phát sinh quyền tài khoản |

Tên trạng thái chỉ là gợi ý. Ngân hàng có thể sử dụng bộ trạng thái khác nhưng phải bảo đảm mỗi trạng thái có định nghĩa, điều kiện vào/ra, quyền được phép và lịch sử chuyển trạng thái.

### 4.2. Phân biệt lỗi có thể khắc phục và kết quả không đạt điều kiện

| Kết quả xác minh | Ví dụ | Xử lý |
|---|---|---|
| Lỗi chất lượng đầu vào | Ảnh mờ, thiếu mặt sau, chói sáng | Yêu cầu chụp lại đúng phần thiếu |
| Thiếu dữ liệu | Chưa nhập địa chỉ hoặc thiếu trường bắt buộc | Yêu cầu bổ sung dữ liệu và xác nhận |
| Giấy tờ không hợp lệ | Hết hạn, sai loại giấy tờ | Yêu cầu giấy tờ hợp lệ hoặc dừng hồ sơ nếu không đáp ứng |
| Không khớp danh tính | Họ tên/ngày sinh/số định danh không khớp | Kiểm tra nguồn, cho phép sửa nếu là lỗi nhập liệu; chuyển kiểm tra nếu có nghi vấn |
| Không thể xác thực tự động | Nguồn dữ liệu tạm thời không phản hồi, ảnh khuôn mặt không đủ chất lượng | Thử lại theo giới hạn hoặc chuyển phương thức/kiểm tra thủ công hợp lệ |
| Nghi vấn giả mạo | Dấu hiệu chỉnh sửa giấy tờ, phát lại video, sử dụng danh tính người khác | Chuyển tuyến chuyên trách, giữ hồ sơ và xử lý theo chính sách |
| Không đáp ứng điều kiện mở | Chủ thể không thuộc nhóm được mở sản phẩm hoặc không thể hoàn thiện điều kiện bắt buộc | Từ chối có căn cứ và lưu lịch sử |

Hệ thống cần cho khách hàng biết hành động cần thực hiện khi có thể công bố. Không hiển thị mã cảnh báo nội bộ, tiêu chí phát hiện gian lận hoặc thông tin báo cáo bị hạn chế tiết lộ.

### 4.3. Hạn chế quyền phải cụ thể

Nếu ngân hàng cho phép mở tài khoản với giới hạn, hồ sơ phải chỉ rõ:

- Tài khoản đã được mở hợp lệ hay chỉ mới tạo hồ sơ/số tham chiếu.
- Được nhận tiền, ghi có, rút tiền hoặc chuyển tiền hay không.
- Kênh nào được sử dụng và phương thức xác thực nào bắt buộc.
- Hạn mức giao dịch đơn lẻ/ngày và các loại giao dịch bị chặn.
- Điều kiện để mở rộng quyền, cấp phê duyệt và thời điểm quyền mới có hiệu lực.
- Cách xử lý giao dịch đến trong thời gian bị hạn chế.

Không sử dụng một cờ chung “tài khoản hạn chế” nếu các chức năng có quyền khác nhau. Ví dụ, có thể cho phép khách hàng xem thông tin nhưng chặn chuyển tiền; hoặc cho phép nhận tiền nhưng hạn chế sử dụng. Các cấu hình đó phải phù hợp pháp luật, hợp đồng và chính sách sản phẩm.

## 5. Tiền ban đầu và giao dịch đến trong quá trình mở tài khoản

### 5.1. Không có bút toán tiền khi chỉ tạo hồ sơ

Khách hàng gửi thông tin đăng ký nhưng chưa nộp tiền hoặc chưa phát sinh giao dịch thanh toán thì ngân hàng chưa ghi nhận số dư tiền gửi. Mã hồ sơ, số tài khoản dự kiến hoặc thông báo “đăng ký thành công” không phải là bút toán.

Nếu khách hàng nộp khoản tiền ban đầu tại quầy hoặc qua một tài khoản thanh toán khác sau khi tài khoản được mở hợp lệ, ngân hàng ghi nhận tài sản nhận tiền và nghĩa vụ tiền gửi theo nghiệp vụ thực tế. Nếu khoản tiền đến trước khi tài khoản được chấp thuận hoặc chưa xác định được tài khoản đích, phải theo dõi theo quy trình khoản chờ/hoàn trả; không tự tạo số dư khách hàng.

### 5.2. Tiền nộp ban đầu sau khi tài khoản được mở

Giả sử tài khoản thanh toán đã được mở và kích hoạt. Khách hàng nộp 1.000.000 VND tiền mặt làm số dư ban đầu. Bút toán khái niệm phía ngân hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền mặt | 1.000.000 VND | |
| Tiền gửi phải trả khách hàng | | 1.000.000 VND |

Số dư sổ cái tăng 1.000.000 VND; số dư khả dụng tăng theo số tiền được sử dụng, trừ khi có khoản giữ hoặc hạn chế riêng. Nếu khoản nộp chưa được xác nhận/đếm xong, chưa được coi là tiền đã nhận cuối cùng.

### 5.3. Tiền chuyển đến khi hồ sơ chưa được chấp thuận

Nếu khách hàng gửi cho người chuyển một số tài khoản dự kiến trong lúc hồ sơ còn `IDENTITY_PENDING` hoặc `MANUAL_REVIEW`, ngân hàng phải xác định số tài khoản đó có phải tài khoản thanh toán chính thức và được phép nhận tiền hay không. Nếu chỉ là mã hồ sơ hoặc số tạm chưa có quyền nhận, tiền đến không được ghi có vào tài khoản khách hàng.

Nếu tiền đã được quyết toán vào ngân hàng nhưng chưa đủ căn cứ ghi có, có thể phải ghi nhận khoản phải trả chờ xác định theo quy trình kế toán và kênh thanh toán. Hồ sơ phải liên kết mã tham chiếu, số tiền, ngân hàng gửi, lý do chờ và người xử lý. Nếu kênh chưa quyết toán, chỉ theo dõi trạng thái lệnh; không ghi nhận tài sản đã nhận hoặc nghĩa vụ tiền gửi trước thời điểm có căn cứ.

### 5.4. Tài khoản được mở nhưng một số quyền chưa kích hoạt

Trong trường hợp pháp luật và chính sách cho phép, tài khoản có thể được mở và nhận tiền nhưng chưa cho phép khách hàng sử dụng một số chức năng cho đến khi hoàn tất xác thực tăng cường. Khi đó, phải phân biệt số dư sổ cái và số dư khả dụng.

Ví dụ tài khoản đã được mở hợp lệ, số dư ban đầu là 1.000.000 VND và nhận thêm 5.000.000 VND. Nếu 5.000.000 VND được ghi có nhưng bị hạn chế sử dụng theo căn cứ đã xác định:

| Chỉ tiêu | Trước khi nhận tiền | Sau khi ghi có và giữ khoản đến |
|---|---:|---:|
| Số dư sổ cái | 1.000.000 VND | 6.000.000 VND |
| Khoản hạn chế | 0 VND | 5.000.000 VND |
| Số dư khả dụng | 1.000.000 VND | 1.000.000 VND |

Khi khách hàng hoàn tất bước xác minh và ngân hàng phê duyệt mở quyền, số dư sổ cái không đổi; số dư khả dụng tăng 5.000.000 VND. Nếu tài khoản chưa được phép nhận tiền, ví dụ này không áp dụng: khoản đến phải được xử lý theo quy trình chờ hoặc trả lại.

### 5.5. Phí mở tài khoản và dịch vụ đi kèm

Nếu sản phẩm có phí hợp lệ, phải công bố, lấy chấp thuận và thu theo biểu phí áp dụng. Phí mở tài khoản, phí phát hành thẻ, phí duy trì và phí chuyển tiền là các loại phí khác nhau; không gộp thành một khoản không giải thích được. Không thu phí của dịch vụ chưa được cung cấp hoặc chưa đủ điều kiện kích hoạt nếu thỏa thuận/quy định không cho phép.

Nếu thu phí từ số dư ban đầu, bút toán thu phí phải có mã giao dịch riêng hoặc liên kết rõ với giao dịch thu tiền. Số dư khách hàng sau phí phải bằng số tiền đã nhận trừ phí được phép thu và các khoản hợp lệ khác. Khi hồ sơ bị từ chối, việc hoàn phí (nếu có) thực hiện theo điều khoản và quy trình, không xóa dấu vết thu ban đầu.

## 6. Quyền giao dịch, hạn mức và phê duyệt

### 6.1. Thiết lập quyền theo mức hoàn tất

Ngân hàng cần xác định ma trận quyền cho từng trạng thái. Một mô hình minh họa:

| Chức năng | Hồ sơ đang xác minh | Tài khoản đã mở có giới hạn | Tài khoản hoạt động đầy đủ |
|---|---|---|---|
| Xem tiến độ hồ sơ | Có | Có | Có thể tra cứu lịch sử |
| Xem số tài khoản | Chỉ khi có căn cứ và nhãn trạng thái rõ | Có | Có |
| Nhận tiền | Không mặc định; chỉ khi tài khoản hợp lệ và được phép | Theo quyền đã phê duyệt | Theo sản phẩm |
| Rút/chuyển tiền | Chưa cấp nếu chưa đủ điều kiện | Chỉ khi chức năng được cho phép | Theo hạn mức và chính sách |
| Đăng ký thẻ/ngân hàng số | Chưa cấp hoặc chờ xác minh | Theo điều kiện từng dịch vụ | Theo sản phẩm |
| Tăng hạn mức | Không | Sau khi hoàn tất điều kiện và phê duyệt | Theo chính sách và đánh giá rủi ro |

Đây là ví dụ cách tổ chức quyền, không phải kết luận rằng mọi ngân hàng được phép cho tài khoản đang xác minh nhận tiền. Ngân hàng phải cấu hình theo từng loại tài khoản và điều kiện pháp lý.

### 6.2. Hạn mức giao dịch ban đầu

Hạn mức có thể phụ thuộc phương thức xác minh, loại thiết bị, kênh, loại giao dịch, loại tiền và mức rủi ro. Cần phân biệt hạn mức của tài khoản với hạn mức của người dùng, kênh và sản phẩm. Nếu khách hàng hoàn tất xác thực bổ sung, hạn mức mới chỉ có hiệu lực sau khi ngân hàng ghi nhận kết quả và phê duyệt.

Không tăng hạn mức chỉ vì khách hàng gửi thêm ảnh giấy tờ. Hệ thống phải kiểm tra kết quả xác minh đã đạt, trạng thái AML không còn chờ xử lý, quyền sản phẩm phù hợp và các phê duyệt cần thiết.

### 6.3. Phê duyệt thủ công và kiểm soát ngoại lệ

Các trường hợp chuyển kiểm tra thủ công gồm dữ liệu không khớp nhưng có thể do lỗi nhập, chất lượng sinh trắc học thấp, giấy tờ đặc thù, người đại diện tổ chức cần xác minh thêm hoặc cảnh báo cần phân giải. Người kiểm tra phải có quyền phù hợp và không tự phê duyệt ngoại lệ vượt thẩm quyền.

Hồ sơ phê duyệt cần gắn với mã đăng ký, khách hàng, loại tài khoản, dữ liệu và tài liệu đã xem, kết quả kiểm tra, quyết định, người phê duyệt, thời điểm và lý do. Nếu khách hàng thay giấy tờ hoặc thay đổi dữ liệu trọng yếu sau khi phê duyệt, cần xác định có phải chạy lại kiểm tra và xin phê duyệt mới không.

## 7. Ngoại lệ và cách xử lý

| Tình huống | Nguyên nhân có thể | Hướng xử lý nghiệp vụ |
|---|---|---|
| Ảnh giấy tờ mờ hoặc mất góc | Điều kiện chụp không đạt | Yêu cầu chụp lại phần cụ thể; giữ hồ sơ ở trạng thái chờ |
| OCR đọc sai họ tên/số giấy tờ | Chất lượng ảnh hoặc lỗi nhận dạng | Cho khách hàng xác nhận/sửa theo quy trình và đối chiếu ảnh/nguồn xác thực |
| Giấy tờ hết hạn | Khách hàng dùng giấy tờ không còn hiệu lực | Yêu cầu giấy tờ hợp lệ; không chấp thuận dựa trên giấy hết hạn nếu quy định không cho phép |
| Khuôn mặt không khớp | Khác biệt ảnh, thay đổi ngoại hình hoặc rủi ro giả mạo | Thử lại theo giới hạn, chuyển kiểm tra thủ công hoặc từ chối có căn cứ |
| Không hoàn tất liveness | Camera/thiết bị hoặc hành vi không đạt | Hướng dẫn thực hiện lại hoặc phương thức thay thế được chấp nhận |
| Nguồn dữ liệu xác minh không phản hồi | Lỗi kết nối hoặc dịch vụ ngoài tạm thời | Đưa vào chờ, thử lại theo chính sách; không coi timeout là xác minh thành công |
| Đã có hồ sơ trùng | Khách hàng đã tồn tại hoặc định danh bị sử dụng lại | Đối chiếu hồ sơ; dùng hồ sơ hiện hữu hoặc chuyển điều tra nếu nghi giả mạo |
| Người đại diện không có quyền | Giấy ủy quyền thiếu/hết hạn hoặc sai phạm vi | Yêu cầu tài liệu hợp lệ; chưa chấp thuận tài khoản tổ chức |
| Thiếu chủ sở hữu hưởng lợi | Chưa đủ dữ liệu về người kiểm soát | Yêu cầu bổ sung và chuyển kiểm tra theo quy định; không bỏ qua kiểm soát bắt buộc |
| Có cảnh báo AML/cấm vận | Trùng tên hoặc tín hiệu rủi ro | Phân giải và chuyển bộ phận chuyên trách; áp dụng biện pháp đúng căn cứ |
| Khách hàng bỏ dở hồ sơ | Không hoàn tất trong thời hạn | Đánh dấu hết hạn theo chính sách; không kích hoạt tài khoản |
| Khách hàng gửi tiền vào số tài khoản tạm | Nhầm mã hồ sơ với tài khoản hoạt động | Tra cứu trạng thái, theo dõi khoản tiền chờ hoặc trả lại theo quy tắc kênh |
| Tài khoản đã mở nhưng chức năng chuyển tiền chưa bật | Chưa hoàn tất xác thực tăng cường | Cho phép đúng quyền đã cấp; không tự bật chuyển tiền |
| Mở tài khoản trùng do gửi lại yêu cầu | Khách hàng retry sau timeout | Tra cứu theo mã yêu cầu; trả cùng kết quả, không tạo tài khoản thứ hai |

### 7.1. Khách hàng gửi lại yêu cầu mở tài khoản

Một yêu cầu mở tài khoản có thể được gửi lại do ứng dụng không nhận được phản hồi. Nếu cùng mã yêu cầu đăng ký, cùng định danh khách hàng và cùng nội dung, ngân hàng phải trả trạng thái của hồ sơ đã tồn tại. Không tạo thêm hồ sơ khách hàng, số tài khoản, hợp đồng hoặc khoản thu phí lần thứ hai.

Nếu cùng mã yêu cầu nhưng dữ liệu định danh hoặc loại tài khoản thay đổi, đưa vào lỗi xung đột hoặc yêu cầu khách hàng cập nhật hồ sơ theo quy trình. Không tự ghi đè dữ liệu đã được khách hàng chấp thuận hoặc đã được dùng trong bước xác minh.

### 7.2. Hai yêu cầu mở tài khoản độc lập

Hai yêu cầu có mã đăng ký khác nhau có thể là hai chỉ thị riêng, chẳng hạn khách hàng mở hai loại tài khoản hoặc mở thêm tài khoản sau khi đã có tài khoản thanh toán. Ngân hàng phải kiểm tra chính sách số lượng tài khoản, mục đích, định danh và sản phẩm. Không tự động gộp hai yêu cầu chỉ vì cùng khách hàng.

Nếu hai hồ sơ được gửi gần nhau nhưng một hồ sơ đang chờ xác minh, hồ sơ còn lại cần tham chiếu trạng thái định danh hiện hữu để tránh tạo hai khách hàng trùng. Tuy nhiên, việc dùng chung một hồ sơ khách hàng không đồng nghĩa hai yêu cầu mở tài khoản là một giao dịch.

## 8. Hạch toán và đối soát trong hành trình mở tài khoản

### 8.1. Các sự kiện không làm thay đổi số dư

Nhập dữ liệu, tải ảnh giấy tờ, xác thực khuôn mặt, kiểm tra OCR, sàng lọc, phê duyệt mở tài khoản hoặc cấp số tài khoản tự thân không làm tăng/giảm tiền gửi nếu không có giao dịch tiền. Hệ thống phải tránh tạo bút toán giả chỉ vì tài khoản chuyển từ trạng thái `APPROVED` sang `ACTIVE`.

Các sự kiện có thể làm thay đổi tiền gồm nộp tiền ban đầu, chuyển tiền đến đã được nhận và ghi có, thu phí hợp lệ, hoàn phí, trả lại tiền hoặc điều chỉnh bút toán. Mỗi sự kiện phải có mã giao dịch và bằng chứng tương ứng.

### 8.2. Bảng tác động kế toán

| Sự kiện | Bút toán khái niệm | Tác động số dư khách hàng |
|---|---|---|
| Tạo hồ sơ đăng ký | Không có bút toán tiền | Không đổi |
| Xác minh danh tính thành công | Không có bút toán tiền | Không đổi |
| Chấp thuận/kích hoạt tài khoản | Không có bút toán tiền | Không đổi |
| Nộp tiền mặt ban đầu | Nợ tiền mặt; Có tiền gửi phải trả khách hàng | Số dư sổ cái tăng |
| Chuyển tiền đến đã quyết toán và đủ điều kiện ghi có | Nợ tài sản thanh toán; Có tiền gửi phải trả khách hàng | Số dư sổ cái tăng |
| Tiền đã quyết toán nhưng chưa xác định được người nhận | Nợ tài sản thanh toán; Có khoản phải trả chờ xác định | Số dư tài khoản khách hàng không đổi |
| Thu phí hợp lệ | Nợ tiền gửi khách hàng/tiền thu; Có thu nhập phí phải thu | Số dư giảm theo phí |
| Hoàn phí | Nợ khoản hoàn phí/chi phí hoặc tài khoản phù hợp; Có tiền gửi khách hàng | Số dư tăng theo khoản hoàn |
| Trả lại tiền đang ở khoản phải trả chờ | Nợ khoản phải trả chờ; Có tài sản thanh toán | Không tác động tài khoản khách hàng nếu chưa ghi có |

Tên tài khoản kế toán và thời điểm ghi nhận phụ thuộc chế độ kế toán, hệ thống tài khoản và quy trình của ngân hàng. Bảng chỉ thể hiện bản chất tăng/giảm để tránh nhầm sự kiện KYC với giao dịch tiền.

### 8.3. Đối soát số tài khoản và hồ sơ

Khi cấp số tài khoản, phải bảo đảm số tài khoản liên kết đúng mã khách hàng, mã hồ sơ đăng ký, loại tiền, loại tài khoản và trạng thái hiệu lực. Nếu khách hàng bị từ chối sau khi số tạm đã được cấp, số đó phải được đánh dấu không hoạt động/không được sử dụng và không được cấp lại cho người khác trái quy tắc quản lý số tài khoản.

Nếu có tiền đến số tài khoản tạm hoặc số tài khoản đã bị đóng do hồ sơ không hoàn tất, phải đối chiếu trạng thái tại thời điểm nhận tiền, trạng thái thanh toán và quy tắc của kênh. Không chuyển tiền sang tài khoản mới của khách hàng mà không có căn cứ và chỉ thị phù hợp.

### 8.4. Đối soát cuối ngày

Đối soát cần liên kết danh sách hồ sơ mở tài khoản, danh sách tài khoản được cấp, trạng thái kích hoạt, giao dịch nộp tiền ban đầu, tiền chuyển đến, phí và các khoản chờ. Các chênh lệch cần nhận diện gồm:

- Hồ sơ đã được chấp thuận nhưng chưa có tài khoản được cấp.
- Tài khoản đã được cấp nhưng trạng thái hệ thống kênh chưa đồng nhất.
- Tài khoản bị từ chối/hết hạn nhưng vẫn nhận được thông điệp chuyển tiền.
- Tiền đã quyết toán nhưng chưa đủ căn cứ ghi có cho khách hàng.
- Một hồ sơ retry tạo nhiều mã tài khoản hoặc nhiều khoản thu phí.
- Bút toán ghi có đã phát sinh nhưng phản hồi tới ngân hàng gửi bị timeout.
- Phí đã thu nhưng hồ sơ bị từ chối hoặc dịch vụ không được kích hoạt.

Mỗi khoản chờ cần có mã hồ sơ, mã giao dịch, số tiền, loại tiền, ngày nhận, trạng thái, lý do, tuổi khoản và người chịu trách nhiệm. Tổng số dư khoản phải trả chờ xác định phải khớp sổ kế toán. Các khoản chưa rõ kết quả phải tiếp tục theo dõi sang ngày sau, không tự đóng khi hết ngày.

## 9. Yêu cầu khi tải cao và xác minh chưa có kết quả

### 9.1. Độ trễ theo từng chặng

Không dùng một chỉ tiêu duy nhất cho toàn bộ hành trình. Cần đo riêng:

- Thời gian khách hàng gửi hồ sơ đến khi nhận xác nhận tiếp nhận.
- Thời gian kiểm tra chất lượng giấy tờ và trích xuất dữ liệu.
- Thời gian xác thực danh tính và nhận phản hồi từ nguồn dữ liệu liên quan.
- Thời gian sàng lọc, kiểm tra thủ công và phê duyệt ngoại lệ.
- Thời gian từ khi chấp thuận đến khi cấp số tài khoản và kích hoạt quyền.
- Thời gian xử lý giao dịch tiền ban đầu hoặc tiền chuyển đến.

Chỉ tiêu thông lượng đỉnh, p95/p99, tỷ lệ timeout, tỷ lệ chuyển kiểm tra thủ công và tuổi hồ sơ chờ cần được xác định theo loại khách hàng, phương thức xác minh và kênh. Không tự đặt ngưỡng thời gian chung khi chưa có cam kết sản phẩm và năng lực dịch vụ xác minh.

### 9.2. Retry và chống tạo hồ sơ/tài khoản trùng

Nếu khách hàng gửi lại cùng yêu cầu do timeout, hệ thống phải tra cứu theo mã yêu cầu ổn định. Một yêu cầu chỉ tạo một hồ sơ đăng ký, một quyết định mở tài khoản và tối đa số tài khoản được sản phẩm/chính sách cho phép. Các bước thu phí, ký thỏa thuận và kích hoạt không được thực hiện lặp do retry.

Hai yêu cầu độc lập có mã khác nhau phải được xử lý riêng, kể cả cùng khách hàng. Kiểm tra trùng định danh giúp liên kết đúng hồ sơ khách hàng nhưng không được tự động gộp các chỉ thị mở tài khoản khác nhau.

### 9.3. Nhất quán trạng thái và quyền

Khi nhiều kênh cùng xử lý hồ sơ, trạng thái xác minh, trạng thái tài khoản và quyền giao dịch phải nhất quán. Không để ứng dụng hiển thị `ACTIVE` trong khi kênh thanh toán vẫn coi tài khoản chưa được kích hoạt; không bật chuyển tiền trước khi điều kiện xác thực và phê duyệt đã hoàn tất.

Nếu nguồn xác minh timeout, trạng thái phải là chờ hoặc lỗi có thể thử lại; không coi không có phản hồi là thành công. Nếu hệ thống đã tạo tài khoản nhưng bước kích hoạt thất bại, phải có quy trình phục hồi hoặc hủy kích hoạt rõ ràng và kiểm tra không phát sinh số dư/thu phí sai.

### 9.4. Tính đúng của tiền và khoản chờ

Nếu tiền đến trong lúc hồ sơ đang xác minh, ngân hàng phải áp dụng đúng trạng thái tài khoản tại mốc nghiệp vụ được quy định. Một mã tham chiếu thanh toán chỉ tạo một khoản tiền đến, kể cả khi thông điệp được gửi lại nhiều lần. Hai mã tham chiếu độc lập phải được đối soát riêng.

Không ghi có vào tài khoản chưa đủ điều kiện chỉ để rút ngắn thời gian xử lý. Không giữ tiền ở tài khoản chờ vô thời hạn mà không có tuổi khoản, người phụ trách và hành động tiếp theo. Khi kết quả thanh toán chưa rõ, tra cứu theo mã tham chiếu trước khi gửi lại, ghi có hoặc trả tiền.

## 10. Hồ sơ cần lưu và dấu vết kiểm toán

Hồ sơ mở tài khoản từ xa phải cho phép truy vết ai đã cung cấp dữ liệu, ai/nguồn nào xác minh, ngân hàng đã quyết định gì và quyền nào được cấp. Tối thiểu lưu:

| Nhóm | Dữ liệu cần lưu |
|---|---|
| Đăng ký | Mã hồ sơ, kênh, thời điểm bắt đầu/gửi, loại tài khoản, loại tiền và phiên bản biểu mẫu |
| Khách hàng | Mã khách hàng, thông tin định danh, địa chỉ và dữ liệu liên hệ cần thiết |
| Giấy tờ | Loại giấy tờ, số tham chiếu, ngày cấp/hết hạn, nguồn nhận và kết quả kiểm tra |
| Xác thực | Phương thức, thời điểm, kết quả, lý do lỗi/chuyển kiểm tra và mã tham chiếu nguồn xác minh |
| Sàng lọc | Kết quả, cảnh báo, thời điểm, danh sách/quy tắc áp dụng và quyết định xử lý |
| Chấp thuận | Phiên bản điều khoản, bằng chứng đồng ý, người/quy tắc phê duyệt và thời điểm |
| Tài khoản | Số tài khoản, loại tiền, ngày hiệu lực, trạng thái, quyền, hạn mức và lịch sử thay đổi |
| Tài chính | Tiền nộp ban đầu, tiền đến, phí, bút toán, số dư trước/sau và khoản giữ |
| Ngoại lệ | Tài liệu bổ sung, người xử lý, phê duyệt, lý do từ chối và thời điểm kết thúc |

Không lưu dữ liệu sinh trắc học hoặc bản sao giấy tờ vượt quá mục đích, thời hạn và căn cứ được phép. Cần kiểm soát quyền truy cập, nhật ký xem/sửa và quy trình xử lý dữ liệu theo chính sách bảo mật của ngân hàng. Khi chỉnh sửa hồ sơ, giữ lịch sử giá trị trước/sau, người thực hiện, thời điểm và căn cứ.

## 11. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận quy trình mở từ xa quản lý đúng trạng thái xác minh, tài khoản, quyền và dòng tiền. Ngưỡng thời gian, hạn mức, danh sách giấy tờ và điều kiện pháp lý phải được điền theo quy định và sản phẩm được phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-OPEN-01 | Khách hàng mới bắt đầu nhập hồ sơ | Tạo mã hồ sơ; chưa tạo số dư hoặc quyền tài khoản |
| BANK-OPEN-02 | Khách hàng gửi hồ sơ thiếu trường bắt buộc | Chuyển yêu cầu bổ sung; chưa chấp thuận mở tài khoản |
| BANK-OPEN-03 | Ảnh giấy tờ không đạt chất lượng | Nêu phần cần chụp lại; không kết luận giả mạo chỉ từ ảnh mờ |
| BANK-OPEN-04 | OCR trích xuất được dữ liệu nhưng chưa có xác minh độc lập | Giữ trạng thái chờ xác minh; không coi OCR là kết quả KYC cuối cùng |
| BANK-OPEN-05 | Giấy tờ hết hạn hoặc không thuộc loại được chấp nhận | Yêu cầu giấy tờ hợp lệ hoặc từ chối có căn cứ; không kích hoạt tài khoản |
| BANK-OPEN-06 | Dữ liệu định danh không khớp với nguồn xác minh | Hiển thị trường không khớp cho kiểm tra; cho phép sửa nếu lỗi nhập theo quy trình |
| BANK-OPEN-07 | Xác thực khuôn mặt/liveness không hoàn tất do chất lượng đầu vào | Cho phép thử lại theo giới hạn hoặc chuyển phương thức kiểm tra hợp lệ |
| BANK-OPEN-08 | Nguồn xác minh timeout | Giữ trạng thái chờ/lỗi có thể thử lại; không coi timeout là thành công |
| BANK-OPEN-09 | Có hồ sơ khách hàng hiện hữu trùng định danh | Liên kết/kiểm tra hồ sơ hiện hữu; không tạo khách hàng trùng |
| BANK-OPEN-10 | Người đại diện tổ chức đã xác thực nhưng thiếu quyền đại diện | Chưa chấp thuận tài khoản tổ chức; yêu cầu giấy tờ/thẩm quyền hợp lệ |
| BANK-OPEN-11 | Thiếu dữ liệu chủ sở hữu hưởng lợi thuộc trường hợp bắt buộc | Chuyển bổ sung/kiểm tra; không bỏ qua điều kiện bắt buộc |
| BANK-OPEN-12 | Có cảnh báo AML/cấm vận cần phân giải | Chuyển đúng tuyến kiểm soát; không tự động kích hoạt hoặc tự động phong tỏa nếu chưa có căn cứ |
| BANK-OPEN-13 | Khách hàng đã chấp thuận điều khoản hợp lệ | Lưu đúng phiên bản, thời điểm và bằng chứng chấp thuận gắn với hồ sơ |
| BANK-OPEN-14 | Hồ sơ đạt điều kiện và được phê duyệt mở tài khoản | Cấp/liên kết số tài khoản chính thức, loại tiền, ngày hiệu lực và trạng thái |
| BANK-OPEN-15 | Hồ sơ mới được cấp mã đăng ký hoặc số tham chiếu tạm | Không hiển thị như tài khoản chính thức có thể nhận tiền nếu chưa được phép |
| BANK-OPEN-16 | Tài khoản đã mở nhưng chỉ được cấp quyền giới hạn | Chỉ bật chức năng và hạn mức được phê duyệt; các chức năng khác vẫn bị chặn |
| BANK-OPEN-17 | Khách hàng hoàn tất xác minh bổ sung | Cập nhật trạng thái, phê duyệt và thời điểm hiệu lực quyền mới; lưu lịch sử |
| BANK-OPEN-18 | Chỉ tạo hồ sơ/xác minh/phê duyệt, không có giao dịch tiền | Số dư tiền gửi không thay đổi và không phát sinh bút toán tiền |
| BANK-OPEN-19 | Nộp tiền ban đầu 1.000.000 VND sau khi tài khoản được mở hợp lệ | Ghi Nợ tiền mặt/tài sản nhận tiền và ghi Có tiền gửi phải trả đúng 1.000.000 VND |
| BANK-OPEN-20 | Tiền đến số tham chiếu khi hồ sơ chưa được chấp thuận | Không ghi có vào tài khoản chưa đủ điều kiện; theo dõi khoản chờ/trả theo quy tắc |
| BANK-OPEN-21 | Tài khoản hợp lệ được phép nhận nhưng khoản tiền bị hạn chế sử dụng | Số dư sổ cái tăng; số dư khả dụng chỉ tăng theo phần được phép sử dụng |
| BANK-OPEN-22 | Khách hàng gửi lại cùng mã yêu cầu mở tài khoản sau timeout | Trả cùng hồ sơ/kết quả; không tạo thêm tài khoản, hợp đồng hoặc thu phí trùng |
| BANK-OPEN-23 | Hai yêu cầu mở tài khoản độc lập có mã khác nhau | Kiểm tra và xử lý riêng theo chính sách; không tự động gộp vì cùng khách hàng |
| BANK-OPEN-24 | Phí mở tài khoản/dịch vụ được thu hợp lệ | Thu đúng biểu phí, có chấp thuận và mã giao dịch; số dư sau phí khớp |
| BANK-OPEN-25 | Hồ sơ bị từ chối sau khi đã thu phí | Xử lý hoàn phí theo điều khoản; giữ dấu vết thu và hoàn |
| BANK-OPEN-26 | Tài khoản đã được tạo nhưng kích hoạt thất bại | Trạng thái và quyền được đồng bộ; không cho giao dịch khi chưa kích hoạt |
| BANK-OPEN-27 | Thông điệp tiền đến bị gửi lại cùng mã tham chiếu | Chỉ tạo một khoản tiền đến và một lần ghi có/ghi nhận chờ |
| BANK-OPEN-28 | Hai khoản tiền đến độc lập có mã tham chiếu khác nhau | Đối soát riêng và ghi nhận từng khoản nếu đủ điều kiện |
| BANK-OPEN-29 | Đối soát cuối ngày có tiền đến chưa xác định được người nhận | Báo cáo đủ mã tham chiếu, số tiền, tuổi khoản, lý do và người phụ trách |
| BANK-OPEN-30 | Giao dịch mở tài khoản ở tải đỉnh đã thống nhất | Đạt ngưỡng p95/p99 theo từng chặng; không mất hồ sơ, tạo trùng hoặc sai số dư |

### Ví dụ kiểm tra tổng hợp

Khách hàng A bắt đầu mở tài khoản từ xa. Hồ sơ được gửi với mã `ONB-2026-001`, ảnh giấy tờ đọc được nhưng nguồn xác minh danh tính chưa phản hồi. Ứng dụng bị timeout nên A gửi lại cùng mã. Trong thời gian này, A đã chia sẻ một số tài khoản dự kiến cho người thân chuyển 5.000.000 VND. Sau đó nguồn xác minh trả kết quả thành công và ngân hàng phê duyệt mở tài khoản.

Kết quả cần quan sát:

1. Hai lần gửi `ONB-2026-001` được nhận diện là cùng một hồ sơ; không tạo hai khách hàng hoặc hai tài khoản.
2. Khi nguồn xác minh chưa phản hồi, hồ sơ ở trạng thái chờ; OCR thành công không tự chuyển hồ sơ sang đã xác minh.
3. Trước khi ngân hàng chấp thuận và kích hoạt tài khoản, phải xác định số tài khoản dự kiến có được phép nhận tiền không. Nếu chỉ là số tạm/mã đăng ký, khoản 5.000.000 VND không được ghi có vào tài khoản khách hàng.
4. Nếu tiền đã quyết toán vào ngân hàng nhưng chưa đủ căn cứ ghi có, theo dõi khoản phải trả chờ xác định và tra soát theo mã tham chiếu. Nếu thông điệp chưa quyết toán, chỉ theo dõi trạng thái lệnh.
5. Sau khi xác minh và phê duyệt mở tài khoản, ngân hàng chỉ ghi có khoản tiền nếu tài khoản đích, quyền nhận và trạng thái thanh toán đáp ứng điều kiện; bút toán và phản hồi phải liên kết với mã tham chiếu gốc.
6. Nếu chính sách cho phép tài khoản đã mở nhận tiền nhưng hạn chế sử dụng, số dư sổ cái tăng 5.000.000 VND và số dư khả dụng phản ánh đúng khoản giữ. Khi giải tỏa, số dư sổ cái không đổi và số dư khả dụng tăng đúng số tiền được giải tỏa.
7. Đối soát cuối ngày chứng minh chỉ có một hồ sơ mở tài khoản, một tài khoản chính thức và tối đa một lần ghi nhận khoản tiền đến.

Khi nghiệm thu, phải kiểm tra đồng thời hồ sơ đăng ký, bằng chứng xác minh, điều khoản chấp thuận, quyết định mở, số tài khoản, quyền giao dịch, bút toán và xác nhận thanh toán. Trạng thái “đăng ký thành công” trên ứng dụng không đủ để kết luận tài khoản đã được mở và kích hoạt hợp lệ.
