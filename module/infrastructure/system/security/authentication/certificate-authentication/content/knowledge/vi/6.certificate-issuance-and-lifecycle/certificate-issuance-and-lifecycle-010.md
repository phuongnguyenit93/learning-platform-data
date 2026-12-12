# Xác thực thiết bị hoặc dịch vụ ở lần cấp phát ban đầu khi tự động hóa

Khi một thiết bị hoặc dịch vụ mới tham gia hệ thống, nó thường chưa có chứng chỉ do tổ chức tin cậy cấp. Đây là bài toán khởi tạo niềm tin (initial trust hoặc bootstrap): hệ thống phải xác định đúng chủ thể, xác minh chủ thể có quyền đăng ký, kiểm tra chủ thể đang kiểm soát khóa riêng tương ứng và chỉ sau đó mới cấp chứng chỉ. Nếu quy trình tự động bỏ qua bước xác minh ban đầu, kẻ tấn công có thể đăng ký thiết bị giả, chiếm danh tính của dịch vụ hợp lệ hoặc lấy chứng chỉ để mạo danh một thành phần khác.

Tự động hóa giúp cấp phát chứng chỉ nhanh, nhất quán và có thể mở rộng cho số lượng lớn thiết bị hoặc workload. Tuy nhiên, tự động hóa không tự tạo ra niềm tin. Quy trình vẫn cần một cơ sở xác thực ban đầu được bảo vệ, chính sách xác định ai được đăng ký, bằng chứng kiểm soát khóa, giới hạn quyền cấp phát và khả năng thu hồi khi có sự cố.

Bài học trình bày các nguyên tắc bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Bài toán khởi tạo niềm tin

Sau khi một thiết bị hoặc dịch vụ đã có chứng chỉ hợp lệ, nó có thể dùng chứng chỉ đó để xác thực trong những lần kết nối hoặc gia hạn tiếp theo, tùy chính sách. Nhưng ở lần cấp phát đầu tiên, chứng chỉ chưa tồn tại. Hệ thống không thể yêu cầu chủ thể chứng minh danh tính bằng chính chứng chỉ đang cần được cấp.

Vì vậy, cần một phương thức xác thực bootstrap khác để trả lời các câu hỏi:

1. Chủ thể nào đang yêu cầu đăng ký: thiết bị, dịch vụ, workload hay một thực thể khác?
2. Chủ thể có thực sự thuộc tổ chức hoặc miền quản trị được phép cấp chứng chỉ không?
3. Chủ thể có quyền yêu cầu đúng tên hoặc định danh mà nó khai báo không?
4. Chủ thể có kiểm soát khóa riêng tương ứng với khóa công khai trong yêu cầu cấp chứng chỉ không?
5. Yêu cầu có đúng mục đích, phạm vi, thời hạn và chính sách của loại chứng chỉ được phép cấp không?

Đây là các kiểm tra khác nhau. Một mã đăng ký hợp lệ có thể chứng minh người gửi sở hữu thông tin bootstrap, nhưng chưa chắc chứng minh thiết bị thuộc đúng nhóm tài sản. Một chữ ký trên yêu cầu cấp chứng chỉ có thể chứng minh quyền kiểm soát khóa riêng, nhưng không tự chứng minh danh tính tổ chức. Hệ thống cần kết hợp các bằng chứng phù hợp.

## 2. Các thành phần trong quy trình cấp phát tự động

Một kiến trúc cấp phát chứng chỉ tự động thường có các vai trò sau:

| Thành phần | Trách nhiệm |
| --- | --- |
| Thiết bị hoặc dịch vụ đăng ký | Tạo hoặc tiếp nhận khóa, gửi yêu cầu cấp chứng chỉ và chứng minh quyền kiểm soát khóa. |
| Cơ chế bootstrap | Cung cấp bằng chứng ban đầu như mã đăng ký, khóa cài sẵn, chứng chỉ nhà sản xuất hoặc danh tính được xác minh ngoài băng. |
| Registration Authority (RA) | Kiểm tra danh tính, quyền đăng ký, chính sách và tính hợp lệ của yêu cầu trước khi cho phép cấp. |
| Certificate Authority (CA) | Phát hành chứng chỉ, ký chứng chỉ và quản lý số sê-ri, thời hạn, thu hồi theo chính sách. |
| Dịch vụ quản lý tài sản hoặc danh tính | Cung cấp dữ liệu tham chiếu về thiết bị, dịch vụ, chủ sở hữu, nhóm và phạm vi được phép. |
| Bên xác minh | Kiểm tra chứng chỉ, chuỗi tin cậy, danh tính, mục đích sử dụng và trạng thái trước khi chấp nhận kết nối. |

Trong hệ thống nhỏ, một thành phần có thể đảm nhiệm nhiều vai trò. Dù triển khai tập trung hay phân tán, cần giữ rõ ranh giới trách nhiệm: ai xác minh danh tính, ai quyết định quyền cấp, ai ký chứng chỉ và ai quản lý trust anchor.

## 3. Những cách tạo bằng chứng tin cậy ban đầu

Không có một phương thức bootstrap phù hợp cho mọi môi trường. Việc lựa chọn phụ thuộc vào cách thiết bị hoặc dịch vụ được tạo ra, phân phối, cài đặt và quản lý.

### 3.1. Thông tin đăng ký được cấp trước

Tổ chức có thể tạo một mã đăng ký, token dùng một lần hoặc bí mật ban đầu cho từng thiết bị hay từng phiên đăng ký. Thông tin này được phân phối qua kênh đã xác thực, gắn với hồ sơ tài sản và có thời hạn ngắn.

Khi đăng ký, chủ thể gửi token để chứng minh đang sở hữu thông tin bootstrap. Hệ thống phải kiểm tra token chưa được sử dụng, chưa hết hạn, thuộc đúng thiết bị hoặc nhóm được phép và chưa bị thu hồi. Sau khi cấp phát thành công, token cần bị vô hiệu hóa hoặc giới hạn theo chính sách để tránh tái sử dụng.

Token dùng chung cho cả lô thiết bị làm tăng phạm vi ảnh hưởng nếu bị lộ. Ưu tiên thông tin riêng cho từng chủ thể hoặc từng lần đăng ký, giới hạn quyền và có thể thu hồi độc lập.

### 3.2. Khóa hoặc chứng chỉ được cài đặt trước

Thiết bị có thể được cấp một danh tính ban đầu trước khi đến môi trường vận hành, ví dụ chứng chỉ nhà sản xuất, chứng chỉ cài đặt hoặc khóa định danh được đăng ký trong quá trình sản xuất. Tổ chức xác minh chứng chỉ hoặc khóa đó theo chuỗi tin cậy và chính sách đã chấp nhận.

Phương thức này giúp thiết bị chứng minh nguồn gốc hoặc danh tính ban đầu mà không cần chia sẻ một bí mật chung. Tuy nhiên, chứng chỉ nhà sản xuất không tự động có nghĩa thiết bị được phép tham gia mọi mạng hoặc nhận mọi loại chứng chỉ nội bộ. Tổ chức vẫn cần kiểm tra số sê-ri tài sản, model, trạng thái, quyền sở hữu, chính sách bảo mật và mục đích sử dụng.

### 3.3. Danh tính phần cứng hoặc khóa được bảo vệ

Một thiết bị có thể giữ khóa riêng trong phần tử bảo mật, mô-đun bảo mật phần cứng hoặc vùng lưu trữ có kiểm soát truy cập. Khóa công khai tương ứng có thể được liên kết với hồ sơ thiết bị thông qua quy trình đăng ký đáng tin cậy.

Việc khóa không thể xuất ra khỏi phần cứng giúp giảm nguy cơ sao chép khóa, nhưng không tự xác minh toàn bộ trạng thái thiết bị. Cần xem xét cách tạo khóa, quyền gọi phép toán ký, khả năng chống can thiệp, quy trình thay thiết bị và cách thu hồi khi phần cứng bị mất hoặc bị xâm phạm.

### 3.4. Xác minh ngoài băng hoặc phê duyệt của người quản trị

Trong môi trường nhạy cảm, lần đăng ký đầu có thể cần người quản trị xác nhận thông qua một kênh độc lập: đối chiếu hồ sơ tài sản, xác nhận người phụ trách, quét nhãn định danh hoặc phê duyệt yêu cầu đang chờ. Kênh này phải độc lập với chính yêu cầu đăng ký để kẻ tấn công không thể tự xác nhận yêu cầu của mình.

Phê duyệt thủ công có thể giảm rủi ro cấp nhầm nhưng không nên trở thành thao tác hình thức. Giao diện phê duyệt cần hiển thị rõ danh tính, mục đích, phạm vi, dấu vân tay khóa công khai và bằng chứng bootstrap để người duyệt đánh giá đúng đối tượng.

### 3.5. Attestation hoặc bằng chứng trạng thái thiết bị

Một số hệ thống có thể thu thập bằng chứng về trạng thái khởi động, cấu hình hoặc thuộc tính phần cứng/phần mềm của thiết bị (attestation). Bằng chứng này có thể giúp đánh giá thiết bị có đáp ứng yêu cầu an toàn trước khi được cấp quyền.

Attestation cần được xác minh bằng nguồn tin cậy, kiểm tra tính mới của thử thách và diễn giải theo chính sách. Một kết quả attestation hợp lệ có thể chứng minh một số thuộc tính kỹ thuật tại thời điểm kiểm tra, nhưng không nhất thiết chứng minh quyền sở hữu thiết bị hoặc quyền sử dụng một tên dịch vụ. Nó nên bổ sung cho xác thực danh tính, không thay thế toàn bộ quy trình xác minh.

## 4. Yêu cầu cấp chứng chỉ và bằng chứng kiểm soát khóa

Sau khi có bằng chứng bootstrap, thiết bị hoặc dịch vụ thường tạo cặp khóa mới và gửi yêu cầu ký chứng chỉ (Certificate Signing Request - CSR) chứa khóa công khai cùng các thông tin được đề nghị. Yêu cầu thường được ký bằng khóa riêng tương ứng.

Chữ ký trên CSR giúp RA hoặc CA xác minh người gửi kiểm soát khóa riêng tương ứng với khóa công khai được đề nghị. Đây là bằng chứng kiểm soát khóa (proof of possession). Tuy nhiên, chữ ký CSR không tự xác minh tên SAN, quyền thuộc tổ chức hay quyền yêu cầu một định danh cụ thể. Các trường tên và thuộc tính do bên yêu cầu khai báo phải được xem là dữ liệu đầu vào chưa đáng tin cho đến khi được kiểm tra theo chính sách.

Ví dụ, một dịch vụ yêu cầu chứng chỉ có SAN `payments.internal`. Hệ thống không nên cấp tên đó chỉ vì CSR có chứa nó. RA cần đối chiếu yêu cầu với hồ sơ dịch vụ, chủ sở hữu, namespace và quyền được gán. Sau đó CA mới tạo chứng chỉ theo profile được phê duyệt.

Quy trình nên tách các quyết định:

- **Xác thực yêu cầu:** ai gửi yêu cầu và bằng chứng bootstrap có hợp lệ không?
- **Proof of possession:** bên gửi có kiểm soát khóa riêng tương ứng không?
- **Ủy quyền định danh:** bên gửi có quyền nhận SAN hoặc định danh được yêu cầu không?
- **Phê duyệt profile:** loại chứng chỉ, KU, EKU, thời hạn và thuật toán có phù hợp không?
- **Phát hành:** CA ký nội dung đã được phê duyệt và ghi nhận giao dịch.

## 5. Luồng cấp phát ban đầu tự động

Một luồng tổng quát có thể diễn ra như sau:

```text
Thiết bị / dịch vụ mới
        |
        v
Nhận bằng chứng bootstrap
        |
        v
Tạo cặp khóa và CSR
        |
        v
Gửi yêu cầu + bằng chứng bootstrap
        |
        v
RA xác minh nguồn gốc và quyền đăng ký
        |
        v
Kiểm tra proof of possession
        |
        v
Đối chiếu danh tính, SAN và certificate profile
        |
        v
CA phát hành và ghi nhật ký
        |
        v
Phân phối chứng chỉ và chuỗi trung gian
        |
        v
Chủ thể xác minh chứng chỉ và bắt đầu sử dụng
```

Các bước cần có thứ tự và liên kết với cùng một giao dịch đăng ký. Bằng chứng bootstrap, CSR, nonce và quyết định phê duyệt phải được ràng buộc để không thể lấy bằng chứng của một yêu cầu rồi áp dụng cho yêu cầu khác.

### 5.1. Kiểm tra thử thách và chống phát lại

Nếu hệ thống dùng challenge-response, RA có thể tạo nonce ngẫu nhiên, duy nhất cho yêu cầu và có thời hạn ngắn. Chủ thể ký dữ liệu thử thách cùng ngữ cảnh đăng ký, chẳng hạn định danh giao dịch, khóa công khai hoặc dấu băm của CSR. RA xác minh chữ ký và đánh dấu thử thách đã sử dụng.

Việc này giúp ngăn kẻ tấn công phát lại một phản hồi cũ để đăng ký lại hoặc lấy chứng chỉ khác. Thử thách cần được ràng buộc với đúng phiên, đúng chủ thể và đúng mục đích; chỉ dùng một chuỗi cố định hoặc token không có thời hạn sẽ làm suy yếu khả năng chống phát lại.

### 5.2. Cấp phát theo lô

Khi đăng ký nhiều thiết bị, hệ thống có thể tự động hóa việc đối chiếu danh sách tài sản và cấp chứng chỉ theo lô. Tuy nhiên, mỗi thiết bị vẫn cần một danh tính và khóa riêng, bằng chứng riêng hoặc cơ chế phân bổ được kiểm soát, cùng bản ghi kết quả độc lập.

Không nên cấp một chứng chỉ duy nhất rồi sao chép cùng khóa riêng sang nhiều thiết bị chỉ để giảm công sức. Cách làm này khiến các thiết bị không thể phân biệt trong kiểm toán, một thiết bị bị xâm phạm có thể ảnh hưởng tất cả và việc thu hồi một thiết bị có thể làm gián đoạn toàn bộ nhóm.

## 6. Chính sách quyết định thiết bị hoặc dịch vụ được cấp gì

Xác thực thành công không đồng nghĩa với việc được cấp bất kỳ chứng chỉ nào mà chủ thể yêu cầu. RA và CA cần áp dụng chính sách cấp phát theo loại tài sản, môi trường và mức độ rủi ro.

Một quyết định cấp phát có thể dựa trên:

| Thuộc tính | Câu hỏi chính sách |
| --- | --- |
| Danh tính tài sản | Thiết bị hoặc dịch vụ có tồn tại trong hồ sơ được quản lý không? |
| Chủ sở hữu | Đơn vị hoặc người chịu trách nhiệm là ai? |
| Trạng thái | Tài sản có đang hoạt động, bị khóa, mất, thanh lý hoặc bị cách ly không? |
| Môi trường | Chủ thể thuộc môi trường sản xuất, thử nghiệm hay phát triển? |
| Định danh yêu cầu | SAN hoặc URI có nằm trong namespace và phạm vi chủ thể được phép kiểm soát không? |
| Mục đích | Chứng chỉ dùng cho xác thực máy chủ, máy khách, ký dữ liệu hay mục đích khác? |
| Mức bảo vệ khóa | Khóa có được bảo vệ phù hợp với độ nhạy cảm của dịch vụ không? |
| Thời hạn | Thời hạn chứng chỉ có phù hợp vòng đời và tần suất kiểm tra không? |

Chính sách nên giới hạn quyền theo nguyên tắc tối thiểu. Một thiết bị cảm biến không nên được cấp định danh hoặc EKU dành cho dịch vụ quản trị. Một workload thử nghiệm không nên nhận chứng chỉ có quyền xác thực tên dịch vụ sản xuất. Các điều kiện này cần được kiểm tra tự động từ nguồn dữ liệu đáng tin cậy, không chỉ dựa trên trường do người đăng ký tự khai.

## 7. Phân phối và bảo vệ chứng chỉ sau khi cấp

Sau khi CA phát hành, chủ thể cần nhận chứng chỉ đầu cuối và các thông tin cần thiết để sử dụng, chẳng hạn chứng chỉ CA trung gian hoặc hướng dẫn xây dựng chuỗi. Khóa riêng không được gửi ngược về CA hoặc phân phối qua kênh không an toàn nếu chính sách yêu cầu khóa được tạo và giữ tại chủ thể.

Các nguyên tắc phân phối:

- Chỉ gửi chứng chỉ đến đúng thực thể đã xác thực trong giao dịch đăng ký.
- Bảo vệ tính toàn vẹn và xác thực của kênh phân phối.
- Liên kết kết quả cấp phát với mã giao dịch, dấu vân tay khóa công khai và số sê-ri chứng chỉ.
- Không ghi khóa riêng, token bí mật hoặc dữ liệu nhạy cảm vào nhật ký thông thường.
- Nếu phản hồi cấp phát bị mất, hỗ trợ truy vấn trạng thái hoặc tải lại chứng chỉ theo giao dịch đã xác thực; tránh cấp chứng chỉ mới ngoài ý muốn.
- Xác nhận chủ thể đã cài đặt hoặc nhận được chứng chỉ, nhưng không coi việc nhận thành công là bằng chứng duy nhất cho việc sử dụng an toàn.

CA và RA nên ghi nhật ký những sự kiện cần thiết: ai hoặc thiết bị nào yêu cầu, phương thức bootstrap, kết quả kiểm tra, profile được áp dụng, người/phân hệ phê duyệt, khóa công khai hoặc dấu vân tay, số sê-ri, thời hạn và kết quả phát hành. Nhật ký phải được bảo vệ khỏi sửa đổi trái phép và tránh lưu bí mật không cần thiết.

## 8. Các mối đe dọa đối với đăng ký tự động

Quy trình cấp phát ban đầu là mục tiêu có giá trị vì nó tạo ra danh tính được hệ thống tin cậy. Một số rủi ro thường gặp:

| Mối đe dọa | Cách xảy ra | Biện pháp kiểm soát |
| --- | --- | --- |
| Đánh cắp token bootstrap | Token bị lộ qua vận chuyển, lưu trữ hoặc nhật ký. | Token riêng cho từng chủ thể, thời hạn ngắn, dùng một lần, ràng buộc giao dịch và có thể thu hồi. |
| Đăng ký giả mạo | Kẻ tấn công tự khai một tên thiết bị hoặc dịch vụ hợp lệ. | Đối chiếu hồ sơ tài sản và quyền sở hữu định danh từ nguồn độc lập. |
| Phát lại yêu cầu | Một CSR hoặc phản hồi xác thực cũ được gửi lại. | Nonce mới, thời hạn ngắn, mã giao dịch duy nhất và trạng thái đã sử dụng. |
| Chiếm quyền cấp phát | Tài khoản hoặc thành phần RA bị xâm phạm. | Phân tách nhiệm vụ, quyền tối thiểu, xác thực mạnh và kiểm toán. |
| Cấp SAN quá rộng | Chủ thể yêu cầu tên ngoài phạm vi được quản lý. | Danh sách namespace, quy tắc ủy quyền và đối chiếu chủ sở hữu. |
| Sao chép khóa giữa nhiều thiết bị | Một khóa riêng được dùng chung để đơn giản hóa vận hành. | Tạo khóa riêng theo từng thiết bị và bảo vệ khóa tại chủ thể. |
| Thay thế thiết bị trong chuỗi cung ứng | Thiết bị giả được đưa vào trước khi đăng ký. | Đối chiếu danh tính nhà sản xuất, hồ sơ tài sản và kiểm tra tiếp nhận độc lập. |
| Làm giả bằng chứng attestation | Bằng chứng cũ hoặc không đúng thiết bị được phát lại. | Xác minh chuỗi chứng thực, nonce, nguồn tin cậy và trạng thái mới nhất. |
| Lạm dụng cấp phát hàng loạt | Tạo số lượng lớn chứng chỉ trái phép hoặc làm cạn tài nguyên CA. | Giới hạn tốc độ, quota, giám sát bất thường và quy trình khóa khẩn cấp. |

Không một biện pháp đơn lẻ nào giải quyết tất cả rủi ro. Ví dụ, token một lần giảm nguy cơ phát lại nhưng nếu token bị đánh cắp trước khi sử dụng, kẻ tấn công vẫn có thể đăng ký. Vì vậy, token cần được ràng buộc với tài sản, khóa hoặc quy trình phê duyệt phù hợp.

## 9. Khi nào nên từ chối hoặc tạm dừng cấp phát?

Hệ thống cần có kết quả rõ ràng cho các trường hợp không đủ bằng chứng. Nên từ chối hoặc chuyển sang quy trình xem xét khi:

- Token bootstrap không hợp lệ, đã dùng, hết hạn hoặc không thuộc đúng tài sản.
- Chứng chỉ hoặc khóa cài sẵn không nối được đến nguồn tin cậy được chấp nhận.
- Chữ ký CSR không hợp lệ hoặc không chứng minh được quyền kiểm soát khóa riêng.
- SAN hoặc định danh yêu cầu nằm ngoài phạm vi được ủy quyền.
- Hồ sơ tài sản không tồn tại, bị khóa, bị thu hồi hoặc có trạng thái mâu thuẫn.
- Attestation không đạt chính sách hoặc bằng chứng không đủ mới.
- Thuật toán, loại khóa hoặc tham số không được phép.
- Có dấu hiệu phát lại, đăng ký trùng, hành vi bất thường hoặc vượt quota.

Không nên hạ thấp yêu cầu xác minh chỉ để đạt mục tiêu cấp phát nhanh. Nếu dịch vụ xác minh tạm thời không khả dụng, hệ thống cần chính sách rõ ràng về việc dừng, xếp hàng hoặc chuyển sang phê duyệt thủ công. Mọi ngoại lệ phải có giới hạn, người chịu trách nhiệm và dấu vết kiểm toán.

## 10. Từ cấp phát ban đầu đến gia hạn và thu hồi

Sau khi chứng chỉ đầu tiên được cấp, những lần gia hạn tiếp theo có thể dùng chứng chỉ hiện tại để xác thực chủ thể, nếu chứng chỉ còn hợp lệ và chính sách cho phép. Điều này tạo ra một chuỗi tin cậy liên tục: bootstrap thiết lập danh tính ban đầu, chứng chỉ cấp phát trở thành thông tin xác thực cho các lần vận hành tiếp theo.

Tuy nhiên, hệ thống không nên giả định một chứng chỉ hợp lệ luôn đủ để gia hạn vô điều kiện. Trước khi gia hạn, cần kiểm tra trạng thái tài sản, quyền sở hữu, mục đích, trạng thái thu hồi, bằng chứng kiểm soát khóa và các thay đổi chính sách. Nếu khóa có dấu hiệu bị lộ hoặc thiết bị bị mất, phải dừng gia hạn và thực hiện quy trình xử lý sự cố.

Các sự kiện cần quản lý gồm:

- **Cấp lần đầu:** xác minh bootstrap và phát hành chứng chỉ mới.
- **Gia hạn:** xác thực bằng danh tính hiện có hoặc cơ chế được phê duyệt, kiểm tra lại quyền và có thể tạo cặp khóa mới.
- **Thay khóa:** phát hành chứng chỉ mới cho khóa mới, cập nhật quan hệ với danh tính và vô hiệu hóa khóa cũ theo chính sách.
- **Thu hồi:** vô hiệu hóa chứng chỉ khi khóa bị lộ, thiết bị bị mất, dịch vụ ngừng hoạt động hoặc quyền đăng ký không còn.
- **Thanh lý:** xóa hoặc vô hiệu hóa thông tin bootstrap còn tồn tại, thu hồi chứng chỉ và xử lý khóa theo quy trình an toàn.

## 11. Ví dụ tình huống: đưa một thiết bị mới vào mạng nội bộ

Một tổ chức nhận một thiết bị mới và muốn thiết bị có chứng chỉ để xác thực với dịch vụ quản lý. Quy trình có thể được thiết kế như sau:

1. Hồ sơ tài sản ghi nhận mã thiết bị, chủ sở hữu, nhóm sử dụng và trạng thái được phép đăng ký.
2. Khi tiếp nhận, tổ chức đối chiếu mã tài sản với bằng chứng xuất xứ hoặc thông tin định danh được cài đặt trước.
3. Thiết bị tạo khóa riêng mới trong vùng lưu trữ được bảo vệ và tạo CSR chứa khóa công khai.
4. Thiết bị gửi CSR cùng token bootstrap riêng, kèm phản hồi cho một challenge mới.
5. RA kiểm tra token, challenge, hồ sơ tài sản, trạng thái thiết bị và proof of possession.
6. RA xác định SAN và profile được phép; nếu yêu cầu định danh vượt phạm vi, yêu cầu bị từ chối.
7. CA phát hành chứng chỉ với KU/EKU, thời hạn và số sê-ri theo profile.
8. Thiết bị nhận chứng chỉ, xác minh khóa công khai khớp với khóa riêng đang giữ và hoàn tất đăng ký.
9. Hệ thống ghi nhận chứng chỉ trong kho kiểm kê và theo dõi trạng thái để gia hạn hoặc thu hồi.

Nếu token bị sử dụng trước khi thiết bị hợp lệ đăng ký, hệ thống phải phát hiện token đã dùng và không cấp chứng chỉ lần nữa. Nếu thiết bị bị thay thế trong quá trình vận chuyển, bằng chứng xuất xứ hoặc đối chiếu tài sản có thể không khớp; yêu cầu phải được chuyển sang xem xét. Nếu thiết bị mất sau khi cấp chứng chỉ, tổ chức cần thu hồi chứng chỉ và vô hiệu hóa thông tin bootstrap còn lại.

## 12. Danh sách kiểm tra thiết kế quy trình bootstrap

Trước khi đưa cấp phát tự động vào vận hành, hãy xác nhận:

1. Có nguồn tin cậy ban đầu được thiết lập độc lập với yêu cầu cấp chứng chỉ đang xử lý.
2. Mỗi thiết bị hoặc dịch vụ có định danh và bằng chứng bootstrap phù hợp, được phân phối an toàn.
3. Token hoặc bí mật bootstrap có thời hạn, phạm vi, giới hạn sử dụng và quy trình thu hồi.
4. Yêu cầu cấp chứng chỉ chứng minh được quyền kiểm soát khóa riêng tương ứng.
5. CSR và các trường SAN do chủ thể gửi được xem là dữ liệu yêu cầu, phải xác minh theo chính sách.
6. RA kiểm tra hồ sơ tài sản, quyền sở hữu định danh và trạng thái trước khi cho phép CA phát hành.
7. Challenge, CSR và quyết định phê duyệt được ràng buộc cùng một giao dịch và chống phát lại.
8. Mỗi chủ thể có khóa riêng và chứng chỉ riêng; không sao chép khóa dùng chung giữa các thiết bị.
9. Profile giới hạn SAN, KU, EKU, thuật toán và thời hạn theo vai trò.
10. Có giới hạn tốc độ, quota, kiểm toán và giám sát hành vi cấp phát bất thường.
11. Kết quả cấp phát được phân phối an toàn và có thể truy vấn lại mà không làm phát sinh cấp trùng.
12. Có quy trình gia hạn, thay khóa, thu hồi, mất thiết bị và thanh lý.

Xác thực ở lần cấp phát ban đầu là nền tảng của toàn bộ vòng đời chứng chỉ. Cơ chế tự động chỉ an toàn khi nó dựa trên bằng chứng bootstrap đáng tin cậy, xác minh độc lập danh tính và quyền yêu cầu, kiểm tra proof of possession, áp dụng profile tối thiểu và lưu vết đầy đủ. Khi những điều kiện này được thiết kế rõ, thiết bị hoặc dịch vụ mới có thể nhận danh tính mật mã một cách nhất quán mà không biến quy trình cấp phát thành điểm yếu của hệ thống PKI.
