# Ghi nhận chứng chỉ, khóa, chủ sở hữu và vị trí triển khai theo từng vai trò

Một chứng chỉ số có thể được phát hành đúng quy trình nhưng vẫn gây rủi ro nếu tổ chức không biết chứng chỉ đó thuộc về chủ thể nào, khóa riêng được bảo vệ ở đâu, ai chịu trách nhiệm, và chứng chỉ đang được triển khai tại những hệ thống nào. Khi xảy ra sự cố, thiếu thông tin này khiến việc xác định phạm vi ảnh hưởng, thu hồi, thay thế và khôi phục trở nên chậm chạp.

Quản lý chứng chỉ vì vậy cần một hồ sơ tài sản có liên kết giữa **chứng chỉ, cặp khóa, chủ thể, các vai trò chịu trách nhiệm và vị trí triển khai**. Những thông tin này liên quan với nhau nhưng không đồng nhất. Chứng chỉ công khai có thể được phân phối đến nhiều bên; khóa riêng cần được bảo vệ và kiểm soát quyền sử dụng; chủ sở hữu nghiệp vụ chịu trách nhiệm về nhu cầu; người vận hành có thể quản lý nơi triển khai; CA chịu trách nhiệm phát hành theo chính sách.

Bài học này trình bày cách thiết kế hồ sơ, xác định vai trò, ghi nhận vị trí, quản lý thay đổi và sử dụng dữ liệu kiểm kê trong toàn bộ vòng đời chứng chỉ. Nội dung áp dụng cho chứng chỉ của cá nhân, tổ chức, thiết bị và dịch vụ, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Vì sao phải quản lý chứng chỉ và khóa như tài sản có vòng đời?

Chứng chỉ và khóa thường xuất hiện ở nhiều hệ thống, nhóm vận hành và miền tin cậy. Nếu chỉ lưu chứng chỉ trong hồ sơ cấp phát mà không theo dõi nơi sử dụng, tổ chức có thể gặp các tình huống:

- Chứng chỉ đã được thay thế nhưng một endpoint vẫn tiếp tục sử dụng bản cũ.
- Khóa riêng được sao chép sang một môi trường khác mà chủ sở hữu không biết.
- Không xác định được ai có quyền yêu cầu gia hạn hoặc thu hồi.
- Một dịch vụ ngừng hoạt động nhưng chứng chỉ và khóa vẫn còn hiệu lực.
- Khi khóa bị nghi lộ, không biết những hệ thống nào đang giữ hoặc sử dụng khóa đó.
- Chứng chỉ bị thu hồi nhưng bên phụ thuộc chưa cập nhật hoặc chưa kiểm tra trạng thái thu hồi.
- Nhiều nhóm cùng quản lý một chứng chỉ nhưng không có người chịu trách nhiệm cuối cùng.

Một hồ sơ kiểm kê tốt giúp trả lời nhanh:

1. Chứng chỉ nào đang được sử dụng?
2. Chứng chỉ đại diện cho chủ thể nào và được cấp cho mục đích gì?
3. Khóa công khai nào tương ứng với chứng chỉ?
4. Khóa riêng tương ứng được tạo, lưu trữ và sử dụng ở đâu?
5. Ai là chủ sở hữu nghiệp vụ, ai quản lý kỹ thuật và ai có quyền phê duyệt?
6. Chứng chỉ và khóa được triển khai tại những vị trí nào?
7. Khi thay đổi hoặc xảy ra sự cố, ai phải hành động và những tài sản nào bị ảnh hưởng?

Mục tiêu không phải thu thập càng nhiều dữ liệu càng tốt. Mục tiêu là có đủ dữ liệu chính xác để quản lý quyền sở hữu, kiểm soát sử dụng, duy trì dịch vụ và ứng phó sự cố.

## 2. Phân biệt chứng chỉ, khóa và bản triển khai

Trước khi thiết kế hồ sơ, cần phân biệt các đối tượng được quản lý.

| Đối tượng | Nội dung | Cách quản lý |
|---|---|---|
| Chứng chỉ (certificate) | Tệp hoặc cấu trúc dữ liệu được CA ký, liên kết danh tính với khóa công khai và các thuộc tính | Theo dõi số serial, issuer, fingerprint, subject, thời hạn, trạng thái và chính sách |
| Khóa công khai | Thành phần công khai của cặp khóa, thường được chứa trong chứng chỉ | Có thể phân phối để xác minh hoặc mã hóa theo mục đích |
| Khóa riêng | Thành phần bí mật dùng để ký, giải mã hoặc chứng minh quyền kiểm soát khóa | Bảo vệ bí mật, kiểm soát quyền sử dụng, vị trí lưu và vòng đời |
| Cặp khóa | Quan hệ toán học giữa khóa công khai và khóa riêng | Liên kết bằng định danh khóa hoặc fingerprint công khai; không cần lưu bí mật trong hồ sơ kiểm kê |
| Hồ sơ chủ thể | Thông tin về cá nhân, thiết bị, tổ chức hoặc dịch vụ mà chứng chỉ đại diện | Liên kết với nguồn danh tính và chủ sở hữu có thẩm quyền |
| Bản triển khai | Một nơi chứng chỉ hoặc khóa được cài đặt, nạp, tham chiếu hoặc sử dụng | Ghi nhận hệ thống, môi trường, vai trò, vị trí và thời điểm triển khai |

Một chứng chỉ có thể được sao chép đến nhiều endpoint, nhưng điều đó không có nghĩa khóa riêng cũng được phép sao chép đến tất cả các endpoint đó. Một số mô hình chỉ phân phối chứng chỉ và khóa công khai; khóa riêng được giữ trong một thiết bị bảo vệ hoặc dịch vụ ký tập trung. Một số mô hình khác cần khóa riêng hiện diện tại từng thiết bị. Chính sách phải xác định mô hình nào được phép.

**Không đưa giá trị khóa riêng, seed, PIN hoặc bí mật truy cập vào hồ sơ kiểm kê.** Hồ sơ chỉ lưu định danh tham chiếu, loại cơ chế bảo vệ và vị trí quản lý phù hợp. Người có quyền xem hồ sơ không vì thế được cấp quyền sử dụng khóa.

## 3. Xác định các vai trò và trách nhiệm

Một tài sản mật mã có thể có nhiều bên tham gia. Tổ chức nên chỉ định vai trò rõ ràng thay vì ghi một tên người duy nhất vào trường “owner”.

| Vai trò | Trách nhiệm chính | Ví dụ |
|---|---|---|
| Chủ thể được chứng nhận | Cá nhân, thiết bị, tổ chức hoặc dịch vụ mà chứng chỉ đại diện | Nhân viên, máy chủ, dịch vụ thanh toán |
| Chủ sở hữu nghiệp vụ | Chịu trách nhiệm về nhu cầu, mục đích và tác động nghiệp vụ | Chủ sở hữu dịch vụ hoặc quản lý đơn vị |
| Chủ sở hữu tài sản | Chịu trách nhiệm về tài sản hoặc hồ sơ được quản lý | Đơn vị quản lý thiết bị hoặc danh mục chứng chỉ |
| Người quản lý khóa | Chịu trách nhiệm về bảo vệ, quyền sử dụng, sao lưu và hủy khóa theo chính sách | Nhóm quản lý mật mã hoặc quản trị kho khóa |
| Người vận hành triển khai | Cài đặt, cấu hình, thay thế và theo dõi chứng chỉ tại môi trường | Nhóm vận hành hệ thống |
| Người yêu cầu | Khởi tạo yêu cầu cấp mới, gia hạn hoặc thay đổi | Chủ thể hoặc người được ủy quyền |
| Người xác minh / RA | Xác minh danh tính, quyền đại diện và bằng chứng | Chức năng đăng ký hoặc đơn vị xác minh |
| CA | Phát hành, ký và quản lý chứng chỉ theo chính sách | Tổ chức phát hành chứng chỉ |
| Người phê duyệt | Cho phép cấp, thay đổi, gia hạn hoặc thu hồi theo thẩm quyền | Chủ sở hữu nghiệp vụ hoặc người quản lý rủi ro |
| Bên dựa vào chứng chỉ | Dùng chứng chỉ để xác minh hoặc thiết lập tin cậy | Ứng dụng, đối tác, hệ thống xác thực |

Các vai trò có thể do một nhóm hoặc cá nhân đảm nhiệm trong tổ chức nhỏ, nhưng trách nhiệm và quyền hạn vẫn phải được xác định. Với khóa có ảnh hưởng lớn, nên tách quyền yêu cầu, phê duyệt, vận hành và sử dụng khóa. Nếu không thể tách hoàn toàn, cần có kiểm soát bù như phê duyệt nhiều người, ghi nhật ký và rà soát độc lập.

### Chủ sở hữu không đồng nghĩa người đang giữ khóa

Một nhóm vận hành có thể quản lý thiết bị chứa khóa nhưng không phải chủ sở hữu nghiệp vụ của dịch vụ. Ngược lại, chủ sở hữu dịch vụ chịu trách nhiệm về nhu cầu chứng chỉ nhưng không nhất thiết có quyền truy cập kho khóa.

Cần ghi riêng:

- Ai chịu trách nhiệm về mục đích và tính hợp lệ nghiệp vụ?
- Ai chịu trách nhiệm về tài sản và hồ sơ?
- Ai có quyền quản lý hoặc yêu cầu thao tác với khóa?
- Ai có quyền thay đổi cấu hình triển khai?
- Ai phê duyệt thay đổi ảnh hưởng đến tin cậy hoặc tính liên tục dịch vụ?

Không nên trao quyền truy cập khóa riêng chỉ vì một người được ghi tên là chủ sở hữu nghiệp vụ.

## 4. Mô hình hồ sơ kiểm kê có liên kết

Một hồ sơ nên có mã định danh ổn định và liên kết đến các bản ghi liên quan. Không nên dùng tên tệp hoặc tên hiển thị làm khóa chính vì chúng có thể thay đổi hoặc trùng nhau.

Có thể tổ chức dữ liệu theo các nhóm:

### 4.1. Hồ sơ chứng chỉ

Các trường hữu ích:

- Mã hồ sơ chứng chỉ nội bộ.
- Fingerprint của chứng chỉ và thuật toán băm dùng để tính fingerprint.
- Issuer, serial number, Subject và Subject Alternative Name.
- Loại chứng chỉ và mục đích sử dụng.
- Key Usage, Extended Key Usage và Certificate Policies liên quan.
- Thuật toán khóa công khai và kích thước hoặc tham số khóa.
- Thời điểm bắt đầu và kết thúc hiệu lực.
- Trạng thái: yêu cầu, đã phát hành, đang sử dụng, sắp hết hạn, bị thu hồi, hết hạn hoặc lưu trữ.
- CA phát hành và hồ sơ yêu cầu tương ứng.
- Mã định danh khóa công khai hoặc fingerprint SPKI để liên kết với cặp khóa.

Fingerprint chứng chỉ nhận diện một bản chứng chỉ cụ thể. Fingerprint của Subject Public Key Info (SPKI) có thể giúp nhận diện khóa công khai được nhúng trong chứng chỉ. Hai chứng chỉ khác nhau có thể chứa cùng khóa công khai nhưng có issuer, serial, thời hạn hoặc thuộc tính khác nhau. Vì vậy, không nên dùng một fingerprint duy nhất để đại diện đồng thời cho chứng chỉ, khóa và bản triển khai.

### 4.2. Hồ sơ khóa

Hồ sơ khóa chỉ lưu metadata không bí mật và tham chiếu an toàn:

- Mã định danh khóa nội bộ.
- Loại khóa và thuật toán.
- Tham số hoặc mức an toàn theo chính sách.
- Vai trò: ký, xác thực, mã hóa, trao đổi khóa hoặc mục đích khác.
- Fingerprint hoặc định danh khóa công khai.
- Ngày tạo, ngày đưa vào sử dụng, ngày hết hạn hoặc ngày dự kiến thay thế.
- Trạng thái khóa: chờ sử dụng, đang hoạt động, chỉ xác minh/giải mã dữ liệu cũ, bị vô hiệu hóa, bị nghi lộ hoặc đã hủy.
- Loại bảo vệ: phần cứng bảo mật, kho khóa được kiểm soát, thiết bị chuyên dụng hoặc cơ chế được phê duyệt.
- Mã tham chiếu đến vị trí lưu trữ, không phải bí mật truy cập.
- Chủ thể và chứng chỉ liên quan.
- Quy trình sao lưu, khôi phục và hủy bỏ áp dụng.

Không ghi nội dung khóa riêng hoặc seed vào trường mô tả, tệp đính kèm, nhật ký hay ghi chú tự do. Nếu cần thao tác với khóa, người vận hành phải dùng quy trình và hệ thống được cấp quyền riêng.

### 4.3. Hồ sơ chủ thể và chủ sở hữu

Ghi nhận:

- Mã định danh chủ thể trong nguồn có thẩm quyền.
- Loại chủ thể: cá nhân, tổ chức, thiết bị hoặc dịch vụ.
- Tên hiển thị và định danh được chứng nhận.
- Chủ sở hữu nghiệp vụ và đơn vị chịu trách nhiệm.
- Người hoặc nhóm được ủy quyền yêu cầu.
- Nguồn xác nhận danh tính và thời điểm xác minh gần nhất.
- Trạng thái chủ thể: hoạt động, tạm ngừng, chuyển giao hoặc chấm dứt.
- Kênh liên hệ vận hành và kênh liên hệ sự cố.

Thông tin cá nhân cần được tối thiểu hóa và bảo vệ theo chính sách dữ liệu. Hồ sơ kiểm kê thường không cần lưu toàn bộ tài liệu định danh gốc; có thể lưu mã tham chiếu đến hồ sơ xác minh được bảo vệ ở hệ thống khác.

### 4.4. Hồ sơ vị trí triển khai

Một chứng chỉ có thể có nhiều bản triển khai. Mỗi bản cần được ghi nhận riêng:

- Mã định danh bản triển khai.
- Mã chứng chỉ và mã khóa liên quan.
- Tên hệ thống, dịch vụ hoặc thiết bị.
- Môi trường: phát triển, thử nghiệm, tiền sản xuất hoặc sản xuất.
- Vai trò sử dụng: xác thực máy chủ, xác thực client, ký, xác minh hoặc mục đích khác.
- Vị trí logic: endpoint, dịch vụ, miền, cụm hệ thống hoặc thành phần.
- Vị trí lưu khóa riêng nếu có, theo mã tham chiếu an toàn.
- Đơn vị vận hành và người chịu trách nhiệm.
- Thời điểm triển khai, thay thế, gỡ bỏ và xác minh gần nhất.
- Trạng thái triển khai: dự kiến, hoạt động, ngừng hoạt động, chờ gỡ bỏ hoặc chưa xác minh.
- Hệ thống phụ thuộc và bên dựa vào chứng chỉ.

Vị trí triển khai không nhất thiết là đường dẫn tệp hoặc địa chỉ vật lý. Nó có thể là một định danh logic đủ để đội vận hành tìm đúng tài sản mà không làm lộ cấu trúc nhạy cảm.

## 5. Phân biệt vị trí chứng chỉ với vị trí khóa riêng

Đây là phân biệt quan trọng để tránh ghi nhận sai rủi ro.

Chứng chỉ thường chứa dữ liệu công khai và có thể được phân phối đến các bên cần xác minh. Khóa riêng cần được bảo vệ. Trong một số kiến trúc, khóa riêng không bao giờ rời khỏi thiết bị hoặc mô-đun bảo mật; thành phần khác chỉ gửi yêu cầu ký hoặc giải mã đến nơi giữ khóa.

| Tình huống | Chứng chỉ | Khóa riêng |
|---|---|---|
| Xác thực máy chủ | Có thể được cài tại nhiều điểm kết thúc kết nối | Được giữ tại thành phần thực hiện thao tác chứng minh quyền kiểm soát khóa |
| Ký số tập trung | Có thể được phân phối cho bên xác minh | Giữ trong kho khóa hoặc mô-đun ký tập trung |
| Thiết bị cá nhân | Có thể được cài cùng hồ sơ thiết bị | Có thể được giữ trong phần cứng bảo mật của thiết bị |
| Dịch vụ dùng chung | Có thể được sao chép hoặc tham chiếu tại nhiều thành phần | Cần xác định có một khóa dùng chung hay khóa riêng theo từng thành phần; kiểm soát theo chính sách |
| Chứng chỉ CA | Chứng chỉ CA được phân phối để xây dựng và xác thực đường dẫn | Khóa CA phải được bảo vệ theo quy trình vận hành CA |

Nếu một chứng chỉ xuất hiện tại năm endpoint, hồ sơ cần có năm bản triển khai hoặc quan hệ triển khai tương ứng. Nếu khóa riêng chỉ tồn tại ở một mô-đun bảo mật và các endpoint gửi yêu cầu ký đến đó, hồ sơ phải thể hiện đúng mô hình tập trung này. Không được suy luận rằng mọi nơi có chứng chỉ đều có khóa riêng.

### Ghi nhận vị trí mà không làm lộ bí mật

Có thể ghi một tham chiếu như “kho khóa của dịch vụ ký thuộc miền vận hành A” hoặc mã tài sản của thiết bị bảo vệ khóa. Quyền xem vị trí chi tiết có thể được giới hạn theo vai trò. Tuyệt đối không ghi:

- Giá trị khóa riêng hoặc seed.
- PIN, mật khẩu, mã mở khóa hoặc thông tin xác thực.
- Bí mật truy cập kho khóa.
- Dữ liệu có thể tái tạo khóa.
- Nội dung nhạy cảm của cấu hình bảo vệ khóa nếu không cần cho kiểm kê.

Mục đích của hồ sơ là cho phép người có thẩm quyền tìm và quản lý tài sản, không tạo thêm một kho chứa bí mật.

## 6. Một chứng chỉ có thể được triển khai ở nhiều vị trí

Việc phân phối chứng chỉ công khai đến nhiều nơi có thể cần thiết. Tuy nhiên, mỗi bản triển khai cần có chủ sở hữu vận hành và trạng thái riêng.

Ví dụ, chứng chỉ máy chủ cho một dịch vụ có thể được triển khai tại nhiều điểm kết thúc kết nối. Một số thành phần có thể tham chiếu đến cùng kho khóa tập trung; một số khác có thể có khóa riêng độc lập. Khi gia hạn, cần xác định tất cả vị trí cần cập nhật và thứ tự thay thế để tránh gián đoạn.

Một bản ghi triển khai nên phân biệt:

- **Đã được phê duyệt:** vị trí này được phép sử dụng chứng chỉ.
- **Đã triển khai:** chứng chỉ thực sự hiện diện hoặc được cấu hình tại vị trí đó.
- **Đã xác minh:** có bằng chứng gần đây cho thấy vị trí đang sử dụng đúng chứng chỉ và khóa theo chính sách.
- **Đã gỡ bỏ:** chứng chỉ không còn được sử dụng tại vị trí đó và đã được kiểm tra.
- **Chưa rõ:** chưa có bằng chứng đủ tin cậy về trạng thái thực tế.

Không đánh dấu “đã gỡ bỏ” chỉ vì yêu cầu thay thế đã được gửi. Cần có xác nhận từ hệ thống vận hành hoặc kiểm tra độc lập phù hợp.

### Phát hiện triển khai ngoài danh mục

Đối chiếu định kỳ giữa hồ sơ kiểm kê và trạng thái thực tế giúp phát hiện chứng chỉ không được đăng ký, chứng chỉ cũ còn tồn tại hoặc bản triển khai sai môi trường. Có thể dùng các nguồn như danh mục tài sản, dữ liệu cấu hình, kết quả kiểm tra endpoint và báo cáo từ hệ thống quản lý khóa.

Dữ liệu phát hiện tự động cần được xác minh trước khi sửa hồ sơ chuẩn. Một chứng chỉ xuất hiện trong bản sao lưu hoặc kho lưu trữ có thể không còn được sử dụng. Ngược lại, chứng chỉ được tham chiếu gián tiếp qua dịch vụ có thể không xuất hiện như tệp riêng. Phải phân biệt tồn tại vật lý với trạng thái sử dụng thực tế.

## 7. Liên kết chứng chỉ với chủ sở hữu và trách nhiệm theo vai trò

Một hồ sơ không nên chỉ có trường “owner” dạng văn bản tự do. Nên dùng các quan hệ vai trò có định danh và thời hạn:

| Quan hệ | Ví dụ thông tin cần lưu |
|---|---|
| Chủ thể được chứng nhận | Mã người dùng, mã thiết bị hoặc mã dịch vụ |
| Chủ sở hữu nghiệp vụ | Mã đơn vị, người chịu trách nhiệm, thời gian hiệu lực vai trò |
| Chủ sở hữu tài sản | Đơn vị quản lý hồ sơ và danh mục |
| Người quản lý khóa | Nhóm được phép vận hành khóa, phạm vi quyền và cơ chế phê duyệt |
| Người vận hành triển khai | Đơn vị quản lý từng endpoint hoặc môi trường |
| Người phê duyệt | Người có thẩm quyền và mã quyết định |
| Bên dựa vào chứng chỉ | Các hệ thống hoặc đối tác phụ thuộc |

Vai trò cần có thời hạn hoặc sự kiện kết thúc. Khi nhân sự chuyển đơn vị hoặc dịch vụ chuyển chủ sở hữu, tổ chức phải cập nhật quan hệ trách nhiệm, không chỉ sửa tên hiển thị.

Một người có thể quản lý nhiều chứng chỉ, và một chứng chỉ có thể liên quan đến nhiều hệ thống phụ thuộc. Do đó, mô hình dữ liệu thường là quan hệ nhiều-nhiều giữa chứng chỉ, khóa, chủ thể, vai trò và bản triển khai. Không nên nhồi tất cả vào một trường văn bản dài khó truy vấn.

### Trách nhiệm không tự động chuyển theo chứng chỉ

Khi chuyển chứng chỉ từ môi trường cũ sang môi trường mới, người vận hành mới không tự động trở thành chủ sở hữu nghiệp vụ. Khi chuyển giao dịch vụ, cần có quyết định bàn giao và chấp nhận trách nhiệm. Khi thay người quản lý khóa, phải cập nhật quyền truy cập và kiểm tra việc thu hồi quyền cũ.

Hồ sơ nên lưu thời điểm bắt đầu và kết thúc của từng quan hệ vai trò, cùng bằng chứng hoặc mã phê duyệt. Điều này giúp xác định ai chịu trách nhiệm tại thời điểm một sự kiện xảy ra.

## 8. Trạng thái và vòng đời của chứng chỉ, khóa và bản triển khai

Không nên dùng một trường trạng thái duy nhất cho mọi đối tượng. Chứng chỉ có thể đã bị thu hồi trong khi khóa riêng vẫn đang được giữ để giải mã dữ liệu cũ; một bản triển khai có thể đã gỡ bỏ trong khi chứng chỉ vẫn còn hiệu lực ở nơi khác.

### Trạng thái chứng chỉ

Có thể dùng các trạng thái nghiệp vụ như:

- Yêu cầu: hồ sơ đang được xử lý.
- Đã phát hành: CA đã tạo chứng chỉ.
- Đang sử dụng: ít nhất một bản triển khai đang hoạt động.
- Sắp hết hạn: cần lập kế hoạch gia hạn hoặc thay thế.
- Đã hết hạn: chứng chỉ không còn hiệu lực theo thời gian.
- Đã thu hồi: CA hoặc cơ chế có thẩm quyền đã công bố trạng thái thu hồi.
- Lưu trữ: hồ sơ giữ lại để kiểm toán hoặc xác minh lịch sử.

Trạng thái “đã phát hành” không đồng nghĩa “đã triển khai”. Trạng thái “đã thu hồi” cũng không đồng nghĩa mọi hệ thống đã ngừng sử dụng chứng chỉ; cần theo dõi các bản triển khai và bên dựa vào chứng chỉ.

### Trạng thái khóa

Khóa có vòng đời riêng:

- Được tạo nhưng chưa đưa vào sử dụng.
- Đang hoạt động.
- Chỉ dùng cho xác minh chữ ký hoặc giải mã dữ liệu cũ theo chính sách.
- Đang chờ thay thế hoặc di chuyển.
- Bị nghi lộ hoặc bị xâm phạm.
- Đã vô hiệu hóa.
- Đã hủy theo quy trình.

Không xóa metadata khóa đã hủy nếu còn nghĩa vụ kiểm toán, nhưng phải đảm bảo bí mật thực sự không còn khả năng sử dụng theo chính sách. Với khóa cần giữ để giải mã dữ liệu lưu trữ, phải giới hạn quyền và mục đích rõ ràng.

### Trạng thái bản triển khai

Mỗi vị trí có trạng thái riêng: dự kiến, hoạt động, lỗi, chờ thay thế, chờ gỡ bỏ, đã gỡ bỏ hoặc chưa xác minh. Việc quản lý theo từng bản triển khai tránh tình trạng một endpoint đã thay chứng chỉ nhưng endpoint khác vẫn dùng bản cũ.

## 9. Quy trình thay thế và gia hạn có kiểm soát

Gia hạn hoặc thay khóa là thay đổi có ảnh hưởng đến nhiều thành phần. Một quy trình tốt cần liên kết yêu cầu, phê duyệt, khóa mới, chứng chỉ mới, các bản triển khai và việc gỡ bỏ tài sản cũ.

Quy trình tham khảo:

1. **Khởi tạo thay đổi:** ghi lý do gia hạn hoặc thay thế, chứng chỉ hiện tại, chủ sở hữu, mục đích và hạn hoàn thành.
2. **Rà soát danh mục:** xác định mọi bản triển khai, bên dựa vào chứng chỉ và phụ thuộc.
3. **Xác minh trách nhiệm:** xác nhận chủ sở hữu nghiệp vụ, người quản lý khóa và người vận hành vẫn đúng.
4. **Phê duyệt profile:** xác nhận thuật toán, tham số, thời hạn, định danh và mục đích chứng chỉ.
5. **Tạo hoặc chọn khóa:** thực hiện theo chính sách sinh khóa; không sao chép khóa cũ nếu không có cơ sở và phê duyệt rõ ràng.
6. **Phát hành chứng chỉ mới:** liên kết hồ sơ chứng chỉ mới với khóa, chủ thể và yêu cầu thay đổi.
7. **Triển khai theo kế hoạch:** cập nhật từng vị trí, xác minh cấu hình và kiểm tra chức năng.
8. **Theo dõi chuyển tiếp:** ghi nhận vị trí nào đã chuyển, vị trí nào còn dùng chứng chỉ cũ và thời điểm kết thúc chuyển tiếp.
9. **Gỡ bỏ hoặc thu hồi:** xử lý chứng chỉ cũ theo chính sách, thu hồi khi cần và xác nhận mọi bản triển khai đã được xử lý.
10. **Đóng thay đổi:** cập nhật trạng thái, chủ sở hữu, vị trí, bằng chứng kiểm tra và bài học vận hành.

Với dịch vụ quan trọng, có thể triển khai theo từng nhóm hoặc vùng để kiểm tra trước khi mở rộng. Kế hoạch phải có phương án quay lui an toàn, nhưng quay lui không được làm sống lại khóa đã bị nghi lộ hoặc chứng chỉ đã bị thu hồi.

## 10. Xử lý sự cố: mất khóa, lộ khóa hoặc không rõ vị trí

Khi khóa riêng bị nghi lộ, tổ chức cần nhanh chóng xác định phạm vi sử dụng. Hồ sơ kiểm kê phải hỗ trợ truy vấn theo khóa, chứng chỉ, chủ thể, chủ sở hữu và vị trí triển khai.

Các bước xử lý thường gồm:

1. Xác định mã khóa, fingerprint khóa công khai và các chứng chỉ liên quan.
2. Xác định mọi vị trí có thể sử dụng khóa, bao gồm nơi giữ khóa và nơi gửi yêu cầu sử dụng khóa.
3. Xác định chủ sở hữu nghiệp vụ, người quản lý khóa và người vận hành từng vị trí.
4. Đánh giá mức độ lộ, thời điểm bắt đầu nghi vấn và hành động đã được thực hiện.
5. Cô lập hoặc vô hiệu hóa quyền sử dụng khóa theo kế hoạch ứng phó.
6. Thu hồi chứng chỉ liên quan và cập nhật trạng thái đến các bên dựa vào chứng chỉ.
7. Tạo khóa mới và phát hành chứng chỉ thay thế theo quy trình được phê duyệt.
8. Xác minh các bản triển khai cũ đã được gỡ bỏ hoặc không còn sử dụng khóa.
9. Lưu bằng chứng, nhật ký và quyết định xử lý.

Nếu không biết khóa đang ở đâu, cần coi đây là một khoảng trống kiểm soát. Không nên kết luận khóa đã bị xóa chỉ vì không tìm thấy trong một vị trí. Có thể còn bản sao dự phòng, môi trường khôi phục, thiết bị ngoại tuyến hoặc dịch vụ dùng khóa từ xa. Phải đánh giá phạm vi theo dữ liệu triển khai và cơ chế sử dụng thực tế.

## 11. Bảo vệ dữ liệu kiểm kê và quyền truy cập

Hồ sơ kiểm kê chứa thông tin có giá trị cho cả vận hành lẫn kẻ tấn công. Nó có thể tiết lộ hệ thống quan trọng, CA được tin cậy, vị trí dịch vụ ký, chủ sở hữu và nơi lưu khóa. Vì vậy, kiểm kê cũng là một tài sản cần bảo vệ.

Các nguyên tắc:

- Chỉ cấp quyền xem và sửa theo vai trò, phạm vi công việc và nhu cầu.
- Tách quyền xem metadata khỏi quyền sử dụng khóa.
- Hạn chế chi tiết vị trí nhạy cảm đối với người không cần biết.
- Ghi nhật ký truy cập, thay đổi và xuất dữ liệu kiểm kê.
- Bảo vệ tính toàn vẹn của hồ sơ và có quy trình phê duyệt thay đổi.
- Sao lưu dữ liệu kiểm kê và kiểm thử khả năng khôi phục.
- Có thời hạn lưu giữ, quy trình lưu trữ và xóa dữ liệu phù hợp.
- Tối thiểu hóa thông tin cá nhân và không lưu bí mật xác thực.

Thay đổi người quản lý khóa hoặc chủ sở hữu nghiệp vụ phải được ghi nhận như một sự kiện có thể kiểm toán. Không nên để người có quyền quản trị hồ sơ tự ý thay đổi cả chủ sở hữu và quyền sử dụng khóa mà không có kiểm soát bổ sung.

## 12. Ví dụ hồ sơ tài sản cho một dịch vụ

Giả sử một dịch vụ cần chứng chỉ để xác thực với các bên kết nối. Khóa riêng được giữ trong một kho khóa được kiểm soát; chứng chỉ công khai được triển khai tại hai điểm kết thúc kết nối.

Một hồ sơ tóm tắt có thể như sau:

| Nhóm | Thông tin minh họa |
|---|---|
| Chứng chỉ | ID nội bộ CERT-204; fingerprint chứng chỉ; issuer; serial; subject/SAN; mục đích xác thực |
| Khóa | ID KEY-204; định danh SPKI; thuật toán và tham số; tham chiếu kho khóa; trạng thái đang hoạt động |
| Chủ thể | Dịch vụ thanh toán nội bộ; định danh dịch vụ đã xác minh |
| Chủ sở hữu nghiệp vụ | Đơn vị sở hữu dịch vụ và người chịu trách nhiệm |
| Người quản lý khóa | Nhóm quản lý mật mã được ủy quyền |
| Người vận hành | Nhóm vận hành điểm kết thúc A và B |
| Bản triển khai 1 | Endpoint A; môi trường sản xuất; chứng chỉ đã xác minh; khóa được gọi qua kho khóa |
| Bản triển khai 2 | Endpoint B; môi trường sản xuất; chứng chỉ đã xác minh; khóa được gọi qua kho khóa |
| Bên phụ thuộc | Các dịch vụ kết nối đã được phê duyệt |
| Thay đổi gần nhất | Mã yêu cầu, người phê duyệt, thời điểm và kết quả xác minh |

Ví dụ này không chứa giá trị khóa riêng hoặc bí mật truy cập. Nếu cần điều tra, người có thẩm quyền dùng ID khóa và tham chiếu kho khóa để xác định nơi cần kiểm tra. Hai bản triển khai được theo dõi riêng, dù chúng cùng tham chiếu một chứng chỉ.

Nếu một endpoint được thay thế, hồ sơ của endpoint đó chuyển sang trạng thái chờ gỡ bỏ rồi đã gỡ bỏ sau khi xác minh. Endpoint còn lại vẫn hoạt động. Trạng thái của chứng chỉ tổng thể không nên bị chuyển thành “đã gỡ bỏ” chỉ vì một trong hai bản triển khai đã kết thúc.

## 13. Đối soát và kiểm toán định kỳ

Hồ sơ chính xác tại thời điểm tạo có thể trở nên lỗi thời. Cần có lịch đối soát với các nguồn dữ liệu và hệ thống vận hành.

Đối soát có thể bao gồm:

- Chứng chỉ sắp hết hạn, đã hết hạn hoặc đã bị thu hồi.
- Khóa đang hoạt động nhưng không có chứng chỉ hoặc mục đích hợp lệ.
- Chứng chỉ đã phát hành nhưng chưa có chủ sở hữu hoặc chưa xác định vị trí triển khai.
- Bản triển khai không còn được phê duyệt.
- Vị trí có chứng chỉ thực tế nhưng không có trong danh mục.
- Chủ sở hữu hoặc người vận hành đã chuyển vai trò.
- Khóa được tham chiếu ở nhiều môi trường ngoài phạm vi đã duyệt.
- Chứng chỉ cũ vẫn được bên dựa vào chứng chỉ chấp nhận.
- Hồ sơ không có bằng chứng xác minh gần đây.

Tần suất đối soát nên dựa trên mức rủi ro, thời hạn chứng chỉ, tốc độ thay đổi hệ thống và yêu cầu quản trị. Tài sản quan trọng cần được rà soát thường xuyên hơn. Các thay đổi lớn như chuyển dịch vụ, thay CA hoặc thay kho khóa cần kích hoạt đối soát ngoài lịch định kỳ.

Kết quả đối soát nên ghi nhận sai lệch, người chịu trách nhiệm, thời hạn xử lý và trạng thái khắc phục. Chỉ sửa hồ sơ khi có bằng chứng; không tự động xóa bản ghi chỉ vì không tìm thấy trong một nguồn dữ liệu.

## 14. Những lỗi quản lý thường gặp

| Lỗi | Hậu quả | Biện pháp kiểm soát |
|---|---|---|
| Chỉ ghi chứng chỉ, không ghi khóa liên quan | Không xác định được phạm vi khóa khi sự cố | Liên kết bằng định danh khóa công khai hoặc SPKI |
| Dùng một trường owner cho mọi vai trò | Không rõ ai chịu trách nhiệm nghiệp vụ, kỹ thuật và khóa | Ghi quan hệ vai trò riêng |
| Ghi vị trí chứng chỉ nhưng bỏ qua vị trí khóa riêng | Đánh giá sai rủi ro lộ khóa | Quản lý vị trí khóa và chứng chỉ độc lập |
| Giả định mọi nơi có chứng chỉ đều có khóa riêng | Có thể bỏ sót kho khóa tập trung hoặc bản sao ngoài danh mục | Ghi rõ mô hình sử dụng và tham chiếu khóa |
| Chỉ theo dõi một bản triển khai | Endpoint cũ có thể tiếp tục sử dụng chứng chỉ | Mỗi vị trí là một bản ghi riêng |
| Không cập nhật khi đổi chủ sở hữu | Yêu cầu thu hồi hoặc gia hạn không đến đúng người | Gắn cập nhật vai trò với quy trình nhân sự và thay đổi dịch vụ |
| Lưu khóa riêng trong hồ sơ | Tạo thêm nơi rò rỉ bí mật | Chỉ lưu metadata và tham chiếu an toàn |
| Đánh dấu gỡ bỏ khi chưa xác minh | Hồ sơ sai khác với thực tế | Yêu cầu bằng chứng gỡ bỏ |
| Không đối soát định kỳ | Chứng chỉ cũ hoặc triển khai trái phép tồn tại lâu | Đối soát theo rủi ro và theo sự kiện |
| Không ghi bên phụ thuộc | Thay chứng chỉ có thể gây gián đoạn | Liên kết chứng chỉ với hệ thống và đối tác phụ thuộc |

## 15. Ma trận kiểm thử hồ sơ và trách nhiệm

Có thể kiểm thử chất lượng kiểm kê bằng cách tạo các tình huống giả lập và xác nhận hệ thống quản lý phản ánh đúng quan hệ:

| Tình huống | Điều cần xác minh | Kết quả mong đợi |
|---|---|---|
| Một chứng chỉ tại nhiều endpoint | Có ghi đủ từng bản triển khai không? | Mỗi vị trí có trạng thái, môi trường và người vận hành riêng |
| Chứng chỉ được phân phối nhưng khóa tập trung | Hồ sơ có phân biệt vị trí chứng chỉ và khóa không? | Chứng chỉ có thể ở nhiều nơi; khóa riêng chỉ tham chiếu kho được phép |
| Một khóa có nhiều chứng chỉ theo thời gian | Có phân biệt fingerprint chứng chỉ và khóa công khai không? | Liên kết khóa được giữ, từng chứng chỉ có bản ghi và thời hạn riêng |
| Chủ sở hữu chuyển đơn vị | Quan hệ trách nhiệm có thời gian hiệu lực không? | Vai trò cũ kết thúc, vai trò mới được phê duyệt và ghi nhận |
| Người quản lý khóa rời nhiệm vụ | Quyền cũ có bị thu hồi và quyền mới được cấp không? | Có bằng chứng bàn giao và rà soát quyền |
| Một endpoint không còn được quản lý | Có phát hiện bản triển khai không còn được phê duyệt không? | Tạo sai lệch và yêu cầu xử lý |
| Khóa bị nghi lộ | Có truy vấn được mọi chứng chỉ và vị trí liên quan không? | Phạm vi ảnh hưởng được xác định và có người chịu trách nhiệm |
| Chứng chỉ hết hạn nhưng endpoint vẫn dùng | Trạng thái thực tế có được đối soát không? | Cảnh báo sai lệch và xử lý endpoint |
| Chứng chỉ đã thu hồi nhưng bản triển khai chưa gỡ | Hồ sơ có phân biệt trạng thái chứng chỉ và triển khai không? | Chứng chỉ thu hồi; bản triển khai vẫn được đánh dấu cần xử lý |
| Hồ sơ có chứa bí mật | Quy tắc bảo vệ dữ liệu có phát hiện không? | Từ chối lưu hoặc xử lý sự cố theo chính sách |
| Không tìm thấy nguồn xác nhận chủ sở hữu | Có cho phép tự gán owner không? | Chuyển trạng thái chưa xác minh, không tự kết luận |
| Khôi phục từ bản sao lưu | Metadata và quan hệ có toàn vẹn không? | Hồ sơ khôi phục đầy đủ, có dấu thời gian và đối soát |

## 16. Checklist thiết kế và vận hành

Trước khi đưa quy trình kiểm kê vào sử dụng, hãy xác nhận:

1. Mỗi chứng chỉ có mã nội bộ ổn định và fingerprint nhận diện.
2. Chứng chỉ được liên kết với đúng khóa công khai và hồ sơ chủ thể.
3. Khóa riêng không xuất hiện trong hồ sơ, log hoặc tệp đính kèm.
4. Vị trí lưu khóa riêng được tham chiếu an toàn và có kiểm soát truy cập.
5. Chủ sở hữu nghiệp vụ, chủ sở hữu tài sản, người quản lý khóa và người vận hành được ghi riêng.
6. Người yêu cầu và người phê duyệt được xác định theo thẩm quyền.
7. Mỗi bản triển khai có môi trường, mục đích, trạng thái và người chịu trách nhiệm.
8. Chứng chỉ công khai và khóa riêng được theo dõi như hai đối tượng liên quan nhưng khác nhau.
9. Các hệ thống và bên phụ thuộc được liên kết để đánh giá ảnh hưởng.
10. Trạng thái chứng chỉ, khóa và bản triển khai không bị gộp thành một trường.
11. Gia hạn, thay thế, thu hồi và hủy khóa có quy trình được phê duyệt.
12. Có đối soát định kỳ và đối soát khi xảy ra thay đổi lớn.
13. Hồ sơ được bảo vệ, ghi nhật ký và lưu giữ theo chính sách dữ liệu.
14. Có thể truy vấn nhanh mọi vị trí và trách nhiệm khi xảy ra sự cố.

## Kết luận

Quản lý chứng chỉ hiệu quả đòi hỏi liên kết đúng giữa chứng chỉ, khóa, chủ thể, chủ sở hữu và từng vị trí triển khai. Các vai trò cần được phân tách để xác định ai chịu trách nhiệm nghiệp vụ, ai quản lý khóa, ai vận hành và ai phê duyệt. Chứng chỉ công khai có thể được triển khai ở nhiều nơi, trong khi khóa riêng phải được theo dõi và bảo vệ theo vị trí, quyền sử dụng và vòng đời riêng.

Một hồ sơ kiểm kê tốt không lưu bí mật khóa. Nó cung cấp định danh và quan hệ đủ chính xác để tổ chức tìm được tài sản, xác định người chịu trách nhiệm, đối soát trạng thái thực tế và xử lý thay đổi hoặc sự cố. Duy trì những quan hệ này theo từng vai trò giúp PKI có thể vận hành, kiểm toán và khôi phục với phạm vi ảnh hưởng rõ ràng.
