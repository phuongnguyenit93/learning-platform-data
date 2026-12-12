# Thu hồi chứng chỉ, vô hiệu hóa tài khoản và xử lý kết nối đang tồn tại

Một chứng chỉ số có thể hợp lệ khi được cấp nhưng không còn được phép sử dụng về sau. Khóa riêng có thể bị lộ, thiết bị có thể thất lạc, nhân viên có thể rời tổ chức hoặc quyền truy cập có thể bị thu hồi. Khi đó, tổ chức cần ngăn việc sử dụng chứng chỉ và danh tính liên quan, đồng thời xử lý các phiên và kết nối đã được xác thực trước khi thay đổi xảy ra.

Ba hành động thường bị nhầm lẫn là **thu hồi chứng chỉ**, **vô hiệu hóa tài khoản** và **kết thúc kết nối đang tồn tại**. Thu hồi chứng chỉ thay đổi trạng thái chấp nhận chứng chỉ trong cơ chế PKI. Vô hiệu hóa tài khoản thay đổi trạng thái danh tính và quyền đăng nhập trong hệ thống quản lý danh tính. Kết thúc kết nối hoặc phiên đang tồn tại yêu cầu hệ thống ứng dụng, máy chủ hoặc cổng truy cập chủ động đóng hoặc vô hiệu hóa trạng thái đã được thiết lập.

Một hành động không tự động thực hiện hai hành động còn lại. Ví dụ, thu hồi chứng chỉ không nhất thiết đóng một kết nối TLS đang mở; vô hiệu hóa tài khoản cũng không nhất thiết làm token hoặc phiên ứng dụng đang hoạt động mất hiệu lực ngay lập tức. Quy trình xử lý sự cố phải phối hợp các lớp này để ngăn truy cập mới và chấm dứt quyền truy cập đã được cấp trước đó.

Nội dung trình bày các nguyên tắc PKI và quản lý truy cập tổng quát, độc lập với ngôn ngữ lập trình hoặc nền tảng triển khai.

## 1. Phân biệt ba lớp kiểm soát

| Hành động | Đối tượng bị tác động | Tác dụng chính | Điều không tự động được bảo đảm |
|---|---|---|---|
| Thu hồi chứng chỉ | Một chứng chỉ được CA phát hành | Đánh dấu chứng chỉ không còn được chấp nhận theo chính sách PKI | Không tự đóng mọi kết nối hoặc thu hồi mọi token đã tạo trước đó |
| Vô hiệu hóa tài khoản | Danh tính người dùng, thiết bị hoặc dịch vụ | Ngăn xác thực mới hoặc loại bỏ quyền theo chính sách danh tính | Không tự làm mọi phiên, token hay kết nối hiện tại biến mất |
| Kết thúc phiên/kết nối | Phiên ứng dụng, kết nối mạng hoặc trạng thái xác thực đang hoạt động | Ngăn tiếp tục sử dụng trạng thái truy cập đã được thiết lập | Không tự thu hồi chứng chỉ ở CA hoặc vô hiệu hóa tài khoản tại mọi hệ thống |

Các lớp này liên quan với nhau nhưng có vòng đời và cơ chế thực thi riêng:

- PKI quản lý việc phát hành, thời hạn và trạng thái chứng chỉ.
- Hệ thống danh tính quản lý tài khoản, nhóm, vai trò, trạng thái nhân sự hoặc thiết bị.
- Ứng dụng và hạ tầng truy cập quản lý phiên đăng nhập, token, kết nối TLS, VPN, API session hoặc kết nối dài hạn.

Một quy trình phản ứng hiệu quả phải xác định rõ hệ thống nào là nguồn trạng thái có thẩm quyền và hệ thống nào cần nhận thông báo thay đổi. Nếu chỉ cập nhật một nơi, quyền truy cập có thể vẫn tồn tại ở những nơi khác.

## 2. Khi nào cần thu hồi chứng chỉ?

Thu hồi (revocation) là việc CA hoặc cơ chế quản lý chứng chỉ đánh dấu một chứng chỉ đã phát hành là không còn được chấp nhận trước thời điểm hết hạn. Thu hồi thường cần thiết khi có lý do khiến chứng chỉ không còn đáng tin cậy hoặc không còn được phép sử dụng.

Các tình huống thường gặp:

- **Khóa riêng bị lộ hoặc nghi ngờ bị lộ:** người không được phép có thể tạo chữ ký hoặc thực hiện xác thực bằng khóa đó.
- **Thiết bị thất lạc, bị đánh cắp hoặc bị xâm nhập:** chứng chỉ của thiết bị có thể bị sử dụng từ môi trường không còn được kiểm soát.
- **Danh tính hoặc quyền thay đổi:** nhân viên rời tổ chức, nhà thầu hết hợp đồng, thiết bị bị loại khỏi quản lý hoặc dịch vụ không còn được phép hoạt động.
- **Cấp phát sai:** chứng chỉ được cấp nhầm Subject, SAN, mục đích, Key Usage, EKU hoặc cho sai chủ thể.
- **CA hoặc khóa CA bị xâm phạm:** cần đánh giá và xử lý một phạm vi lớn chứng chỉ được phát hành từ miền tin cậy bị ảnh hưởng.
- **Thuật toán hoặc tham số không còn được chấp nhận:** chứng chỉ có thể phải được thay thế theo chính sách bảo mật.
- **Chứng chỉ bị thay thế:** một chứng chỉ mới được cấp và chứng chỉ cũ không còn được phép sử dụng.

Không phải mọi thay đổi đều cần thu hồi. Nếu chứng chỉ cũ vẫn được phép sử dụng đến hết hạn và không có rủi ro, tổ chức có thể để nó hết hạn theo chính sách. Tuy nhiên, khi khóa bị lộ, cấp sai hoặc quyền đã bị rút, chờ hết hạn có thể để lại cửa sổ truy cập không an toàn.

### Thu hồi khác hết hạn

- **Hết hạn:** chứng chỉ vượt quá thời điểm `notAfter`; bên xác minh phải từ chối theo kiểm tra thời hạn thông thường.
- **Thu hồi:** chứng chỉ bị đánh dấu không còn được chấp nhận trước khi hết hạn.
- **Vô hiệu hóa tài khoản:** danh tính bị chặn hoặc hạn chế tại hệ thống quản lý tài khoản.
- **Thay chứng chỉ:** phát hành chứng chỉ mới; việc này không tự động thu hồi chứng chỉ cũ nếu quy trình không thực hiện rõ ràng.

Một chứng chỉ đã hết hạn vẫn có thể có chữ ký CA hợp lệ về mặt mật mã. Tương tự, một chứng chỉ đã bị thu hồi có thể vẫn nằm trên thiết bị và tiếp tục được trình bày trong kết nối. Trạng thái phải được kiểm tra theo chính sách của bên xác minh.

## 3. Các lý do thu hồi trong PKI

X.509 và các hồ sơ PKI định nghĩa những mã lý do thu hồi để mô tả vì sao chứng chỉ bị thu hồi. Một số lý do thường gặp gồm:

| Lý do | Ý nghĩa khái quát |
|---|---|
| `keyCompromise` | Khóa riêng tương ứng đã bị lộ hoặc có dấu hiệu bị xâm phạm |
| `cACompromise` | Khóa của CA bị xâm phạm |
| `affiliationChanged` | Mối liên hệ tổ chức hoặc vai trò của chủ thể đã thay đổi |
| `superseded` | Chứng chỉ được thay thế bởi chứng chỉ khác |
| `cessationOfOperation` | Chủ thể hoặc dịch vụ ngừng hoạt động |
| `certificateHold` | Tạm thời đặt chứng chỉ vào trạng thái giữ theo chính sách |
| `privilegeWithdrawn` | Quyền hoặc đặc quyền liên quan đến chứng chỉ đã bị rút |
| `unspecified` | Không cung cấp lý do cụ thể |

Lý do thu hồi giúp CA, bên xác minh và đội ứng cứu hiểu ngữ cảnh. Nó không thay thế hành động kỹ thuật cần thiết. Ví dụ, `keyCompromise` cần kích hoạt quy trình thay khóa, điều tra phạm vi ảnh hưởng và đánh giá các chữ ký hoặc giao dịch đã được tạo bằng khóa đó.

`certificateHold` có thể được dùng trong một số chính sách để tạm giữ chứng chỉ và có khả năng gỡ giữ sau khi đánh giá. Việc gỡ giữ phải được hỗ trợ bởi cơ chế và chính sách áp dụng; không nên coi mọi lý do thu hồi đều có thể đảo ngược. Khi có nghi ngờ khóa bị lộ, cần xử lý theo mức rủi ro cao và không dựa vào giả định rằng có thể phục hồi trạng thái cũ.

## 4. CRL: danh sách chứng chỉ bị thu hồi

Certificate Revocation List (CRL) là danh sách do CA ký, chứa thông tin về các chứng chỉ bị thu hồi mà CA công bố. Mỗi mục thường nhận diện chứng chỉ bằng số sê-ri trong phạm vi CA phát hành và có thể kèm thời điểm, lý do thu hồi.

Một CRL thường có các thành phần như:

- Issuer: CA phát hành CRL.
- This Update: thời điểm CRL hiện tại được phát hành.
- Next Update: thời điểm dự kiến có bản cập nhật tiếp theo.
- Danh sách serial number của chứng chỉ bị thu hồi.
- Thông tin lý do hoặc phần mở rộng liên quan.
- Chữ ký số của CA hoặc thực thể phát hành CRL theo hồ sơ áp dụng.

Bên xác minh tải CRL, kiểm tra chữ ký và nguồn phát hành, đánh giá thời hạn cập nhật, sau đó kiểm tra chứng chỉ cần xác minh có nằm trong danh sách hay không.

### Ưu điểm và giới hạn của CRL

| Ưu điểm | Giới hạn |
|---|---|
| Có thể tải một lần và dùng để kiểm tra nhiều chứng chỉ | Danh sách có thể lớn, tốn băng thông và bộ nhớ |
| Có chữ ký nên có thể kiểm tra tính toàn vẹn và nguồn phát hành | Chỉ phản ánh trạng thái tại thời điểm CRL được tạo |
| Có thể lưu cache để giảm truy vấn lặp lại | Cache cũ làm chậm khả năng nhận biết thu hồi mới |
| Có thể hoạt động khi đã tải CRL về trước | Không biết được thay đổi mới nếu không nhận được bản cập nhật |

CRL đầy đủ có thể được kết hợp với Delta CRL để phân phối phần thay đổi kể từ một CRL nền, giúp giảm dữ liệu phải truyền trong môi trường phù hợp. Việc kết hợp cần tuân theo quy tắc của chuẩn và CA; không thể ghép tùy ý hai danh sách khác nguồn hoặc khác cơ sở.

Nếu CRL đã quá hạn theo chính sách, bên xác minh cần xử lý như trạng thái không còn đủ mới để tin cậy. Việc tiếp tục dùng CRL cũ có thể bỏ sót chứng chỉ vừa bị thu hồi.

## 5. OCSP: truy vấn trạng thái chứng chỉ

Online Certificate Status Protocol (OCSP) cho phép bên xác minh truy vấn trạng thái của một chứng chỉ tới dịch vụ phản hồi OCSP. Thay vì tải toàn bộ danh sách CRL, bên xác minh gửi thông tin nhận diện chứng chỉ và nhận một phản hồi trạng thái.

Các trạng thái cơ bản:

- **good:** responder cho biết không có thông tin thu hồi đối với chứng chỉ được truy vấn theo phạm vi và thời điểm phản hồi. Không nên hiểu đây là xác nhận đầy đủ rằng mọi điều kiện khác của chứng chỉ đều hợp lệ.
- **revoked:** chứng chỉ đã bị thu hồi; phản hồi có thể kèm thời điểm và lý do.
- **unknown:** responder không có thông tin đủ để trả lời trạng thái chứng chỉ đó.

Phản hồi OCSP cần được xác minh chữ ký, danh tính responder, phạm vi ủy quyền, thời gian phản hồi và các trường thời gian như `thisUpdate`, `nextUpdate` hoặc `producedAt` theo hồ sơ áp dụng.

### OCSP Stapling

Với OCSP stapling, máy chủ có thể lấy phản hồi OCSP được ký từ trước và gửi kèm trong quá trình thiết lập kết nối TLS. Bên nhận kiểm tra phản hồi đó thay vì phải tự truy vấn responder trong mọi lần kết nối.

Stapling có thể giảm truy vấn trực tiếp, cải thiện quyền riêng tư và giảm phụ thuộc vào tính sẵn sàng của responder tại thời điểm kết nối. Tuy nhiên, phản hồi được staple vẫn cần được kiểm tra chữ ký và độ mới. Một phản hồi cũ hoặc không hợp lệ không thể được chấp nhận chỉ vì nó được máy chủ gửi kèm.

### CRL và OCSP khác nhau thế nào?

| Tiêu chí | CRL | OCSP |
|---|---|---|
| Cách lấy trạng thái | Tải danh sách đã ký | Truy vấn trạng thái chứng chỉ |
| Dữ liệu | Nhiều chứng chỉ bị thu hồi | Trạng thái cho một chứng chỉ hoặc yêu cầu cụ thể |
| Cache | Cache toàn bộ/delta CRL | Cache phản hồi theo chứng chỉ và thời gian |
| Tính cập nhật | Phụ thuộc lịch phát hành CRL | Phụ thuộc responder và thời gian phản hồi |
| Phụ thuộc mạng | Có thể kiểm tra offline trong thời hạn CRL đã tải | Thường cần responder, trừ khi có phản hồi staple hoặc cache hợp lệ |
| Rủi ro vận hành | CRL lớn hoặc lỗi cập nhật | Responder chậm, không khả dụng hoặc phản hồi không mới |

Không có cơ chế nào bảo đảm mọi bên trên Internet hoặc trong tổ chức đều biết ngay lập tức về một lần thu hồi. Độ trễ phân phối, cache, chính sách soft-fail/hard-fail và khả năng truy cập responder đều ảnh hưởng đến thời điểm trạng thái mới được thực thi.

## 6. Soft-fail và hard-fail khi không kiểm tra được trạng thái

Bên xác minh có thể không truy cập được CRL hoặc OCSP vì mạng lỗi, responder ngừng hoạt động, DNS không phân giải được hoặc dữ liệu cập nhật chưa có. Hệ thống phải có chính sách rõ ràng cho tình trạng này.

- **Hard-fail:** nếu không thể xác minh trạng thái theo yêu cầu, từ chối chứng chỉ hoặc giao dịch.
- **Soft-fail:** nếu dịch vụ trạng thái không khả dụng, tiếp tục theo chính sách dù chưa xác định được chứng chỉ có bị thu hồi hay không.

Hard-fail giảm nguy cơ chấp nhận chứng chỉ đã bị thu hồi khi không thể kiểm tra, nhưng có thể gây gián đoạn nếu dịch vụ trạng thái gặp sự cố. Soft-fail tăng tính sẵn sàng nhưng tạo cửa sổ rủi ro nếu chứng chỉ thực sự đã bị thu hồi.

Không có lựa chọn đúng cho mọi hệ thống. Chính sách nên xét:

- Mức độ nhạy cảm của tài nguyên.
- Loại chứng chỉ và quyền mà nó cấp.
- Khả năng dự phòng của CRL/OCSP.
- Thời gian cache tối đa được chấp nhận.
- Hậu quả của việc từ chối nhầm so với chấp nhận nhầm.
- Biện pháp bù trừ như giới hạn quyền, giám sát hoặc chặn theo danh sách khẩn cấp.

Kết quả `unknown` khác với `good`. Không được tự chuyển `unknown` thành `good` nếu chính sách yêu cầu xác minh trạng thái rõ ràng. Tương tự, lỗi truy cập responder không phải bằng chứng rằng chứng chỉ chưa bị thu hồi.

## 7. Vô hiệu hóa tài khoản và thay đổi trạng thái danh tính

Vô hiệu hóa tài khoản (account disablement) là hành động tại hệ thống quản lý danh tính nhằm ngăn hoặc giới hạn việc sử dụng một danh tính. Tùy hệ thống, tài khoản có thể được đánh dấu disabled, locked, suspended, expired hoặc chuyển sang trạng thái không còn được phép xác thực.

Các lý do phổ biến:

- Nhân viên rời tổ chức hoặc thay đổi vai trò.
- Tài khoản bị chiếm quyền hoặc có hoạt động đáng ngờ.
- Thiết bị không còn đáp ứng yêu cầu quản lý.
- Tài khoản dịch vụ không còn cần thiết.
- Nhà thầu hoặc đối tác hết thời hạn truy cập.
- Quyền truy cập bị rút theo quyết định quản trị hoặc quy trình tuân thủ.

Vô hiệu hóa tài khoản có thể ngăn lần xác thực mới nếu hệ thống kiểm tra trạng thái tài khoản tại thời điểm đăng nhập. Nhưng các thành phần khác có thể đã tạo ra trạng thái truy cập riêng: token truy cập, refresh token, cookie phiên, vé xác thực, kết nối VPN hoặc kết nối dịch vụ dài hạn.

Do đó, quy trình disable cần xác định rõ các hệ thống phụ thuộc có kiểm tra trạng thái tài khoản liên tục hay chỉ kiểm tra tại thời điểm đăng nhập. Nếu chỉ kiểm tra lúc đăng nhập, phiên đã phát hành có thể tiếp tục hoạt động cho tới khi hết hạn hoặc bị thu hồi bằng một cơ chế khác.

### Account disable không đồng nghĩa certificate revocation

Một tài khoản có thể bị vô hiệu hóa nhưng chứng chỉ của nó vẫn còn trong thời hạn và chưa bị CA thu hồi. Ngược lại, một chứng chỉ có thể bị thu hồi trong khi tài khoản vẫn được phép hoạt động bằng phương thức xác thực khác.

| Trạng thái | Hệ quả |
|---|---|
| Tài khoản disabled, chứng chỉ chưa thu hồi | Hệ thống kiểm tra tài khoản có thể từ chối đăng nhập mới; hệ thống chỉ kiểm tra chứng chỉ có thể vẫn chấp nhận chứng chỉ |
| Chứng chỉ revoked, tài khoản còn hoạt động | Xác thực bằng chứng chỉ đó phải bị từ chối theo chính sách; tài khoản có thể vẫn dùng phương thức khác |
| Cả tài khoản và chứng chỉ đều bị vô hiệu hóa/thu hồi | Ngăn cả danh tính và thông tin xác thực tương ứng, nhưng vẫn cần xử lý phiên hiện có |
| Tài khoản được bật lại nhưng chứng chỉ cũ đã thu hồi | Cần quy trình cấp lại chứng chỉ và khóa phù hợp; không tự khôi phục chứng chỉ đã thu hồi |

Tổ chức cần xác định liệu việc disable tài khoản có tự động kích hoạt thu hồi tất cả chứng chỉ gắn với danh tính hay không. Quy tắc này phải được thiết kế trong quy trình vòng đời, không nên giả định rằng CA tự biết trạng thái nhân sự hoặc tài khoản.

## 8. Vì sao kết nối đang tồn tại có thể tiếp tục hoạt động?

Xác thực bằng chứng chỉ thường diễn ra tại một thời điểm cụ thể, chẳng hạn trong quá trình bắt tay TLS hoặc khi thiết lập một phiên xác thực. Sau khi kết nối được thiết lập, hai bên có thể tiếp tục trao đổi dữ liệu trên trạng thái đã xác thực mà không kiểm tra lại chứng chỉ ở mỗi thông điệp.

Vì vậy, việc thu hồi chứng chỉ sau khi kết nối đã mở không nhất thiết làm kết nối đó tự động dừng.

Ví dụ:

1. Một thiết bị dùng chứng chỉ hợp lệ để thiết lập kết nối mTLS tới dịch vụ.
2. Máy chủ xác minh chứng chỉ và chấp nhận kết nối.
3. Sau đó, khóa riêng của thiết bị bị phát hiện đã lộ và CA thu hồi chứng chỉ.
4. Trạng thái thu hồi được công bố qua CRL hoặc OCSP.
5. Kết nối mTLS đã thiết lập có thể vẫn tiếp tục truyền dữ liệu nếu máy chủ không chủ động kiểm tra lại hoặc đóng kết nối.

CRL/OCSP thường được dùng khi xác minh chứng chỉ trong quá trình thiết lập hoặc đánh giá đường dẫn. Chúng không phải một kênh điều khiển tự động gửi lệnh đóng mọi kết nối đang mở. Muốn chấm dứt kết nối, hệ thống cần cơ chế quản lý phiên, thông báo sự kiện hoặc chính sách tái xác thực riêng.

### Những trạng thái có thể tồn tại sau khi thu hồi

- Kết nối TLS hoặc mTLS đang mở.
- Phiên đăng nhập ứng dụng được tạo sau xác thực.
- Access token hoặc refresh token còn hiệu lực.
- Kết nối VPN hoặc tunnel dài hạn.
- WebSocket, stream hoặc kết nối API kéo dài.
- Phiên làm việc trên thiết bị hoặc tác vụ nền.
- Vé hoặc thông tin xác thực có thể dùng để tiếp tục phiên mà không thực hiện lại toàn bộ xác thực ban đầu.

Một số hệ thống có cơ chế tái xác thực định kỳ hoặc kiểm tra trạng thái danh tính trong mỗi yêu cầu. Một số khác chỉ kiểm tra lúc bắt đầu phiên. Cần hiểu hành vi thực tế của từng lớp để xác định phạm vi còn truy cập sau khi thu hồi.

## 9. Phiên ứng dụng, token và kết nối dài hạn

Ứng dụng thường tạo một phiên riêng sau khi xác thực thành công. Phiên có thể được đại diện bằng cookie, token, session identifier hoặc trạng thái phía máy chủ. Nó không nhất thiết phụ thuộc trực tiếp vào chứng chỉ sau khi đã được tạo.

| Trạng thái truy cập | Cách xử lý khi danh tính/chứng chỉ bị thu hồi |
|---|---|
| Cookie phiên phía máy chủ | Đánh dấu session bị thu hồi hoặc xóa trạng thái phiên |
| Access token tự chứa | Dùng thời hạn ngắn, denylist, kiểm tra trạng thái hoặc cơ chế xác minh bổ sung |
| Refresh token | Thu hồi token và token family liên quan, yêu cầu xác thực lại |
| Token tham chiếu (opaque/reference token) | Cập nhật trạng thái tại nơi introspection hoặc kho token có thẩm quyền |
| VPN tunnel | Gửi lệnh ngắt phiên, xóa trạng thái xác thực và chặn kết nối mới |
| WebSocket/stream | Đóng kết nối hoặc yêu cầu xác thực lại theo chính sách |
| Kết nối mTLS dài hạn | Đánh dấu danh tính bị cấm và đóng kết nối liên quan theo định danh đã xác thực |

Với token tự chứa, bên xác minh có thể kiểm tra chữ ký và thời hạn mà không hỏi máy chủ phát hành ở mỗi yêu cầu. Nếu token chưa hết hạn, việc vô hiệu hóa tài khoản không nhất thiết làm token tự mất hiệu lực. Có thể dùng thời hạn token ngắn, danh sách thu hồi, token introspection hoặc một cơ chế kiểm tra trạng thái theo rủi ro.

Với kết nối dài hạn, cần một cơ chế liên kết phiên với danh tính và chứng chỉ đã xác thực. Nếu chỉ lưu địa chỉ IP, việc xác định phiên của một danh tính có thể không chính xác vì nhiều người dùng hoặc thiết bị có thể dùng chung địa chỉ. Nên lưu định danh phiên, chủ thể, issuer/serial hoặc fingerprint chứng chỉ, thiết bị, thời điểm xác thực và các thuộc tính cần thiết để tìm đúng kết nối.

## 10. TLS session resumption và xác thực lại

TLS có các cơ chế tiếp tục phiên (session resumption) để giảm chi phí thiết lập kết nối. Tùy giao thức, phiên được tiếp tục có thể dùng session ticket hoặc thông tin phiên đã lưu. Việc tiếp tục phiên có thể không thực hiện lại toàn bộ quy trình xác thực chứng chỉ như một handshake mới.

Vì vậy, khi chứng chỉ bị thu hồi, không nên mặc định mọi kết nối tiếp theo đều kiểm tra lại trạng thái chứng chỉ theo cùng cách. Cần đánh giá:

- Cơ chế session resumption có ràng buộc với danh tính hoặc chứng chỉ ban đầu không?
- Máy chủ có giới hạn thời gian sống của session ticket không?
- Việc thu hồi có làm vô hiệu hóa ticket hoặc trạng thái phiên đã cấp không?
- Handshake tiếp tục có thực hiện xác thực lại client certificate hay dựa trên trạng thái cũ?
- Ứng dụng có kiểm tra trạng thái tài khoản hoặc quyền sau khi phiên được tiếp tục không?

Một chính sách phản ứng có thể yêu cầu vô hiệu hóa ticket hoặc phiên liên quan, giảm thời gian sống của phiên, buộc handshake đầy đủ hoặc đóng các kết nối đang mở. Cách thực hiện phụ thuộc khả năng của giao thức và hạ tầng; điều quan trọng là kiểm thử được hiệu lực thực tế sau khi thu hồi.

## 11. Quy trình phối hợp khi tài khoản hoặc chứng chỉ bị xâm phạm

Khi phát hiện một danh tính hoặc khóa bị xâm phạm, cần xử lý đồng thời nhiều lớp. Chỉ thu hồi chứng chỉ có thể không đủ; chỉ disable tài khoản cũng có thể để lại phiên đang mở.

Một quy trình phản ứng tổng quát:

1. **Xác nhận sự kiện và phạm vi:** xác định danh tính, chứng chỉ, issuer, serial number, khóa, thiết bị, tài khoản và dịch vụ có liên quan.
2. **Ngăn xác thực mới:** disable hoặc khóa tài khoản; chặn chứng chỉ hoặc khóa theo chính sách; ngăn cấp phát mới nếu CA hoặc quy trình enrollment bị ảnh hưởng.
3. **Thu hồi chứng chỉ:** gửi yêu cầu thu hồi tới CA có thẩm quyền, chọn lý do phù hợp và xác nhận trạng thái đã được ghi nhận.
4. **Công bố trạng thái:** cập nhật CRL/OCSP hoặc cơ chế trạng thái tương ứng; kiểm tra các điểm phân phối và cache.
5. **Thu hồi phiên và token:** vô hiệu hóa session, refresh token, token family, vé xác thực hoặc credential liên quan.
6. **Đóng kết nối đang tồn tại:** ngắt VPN, mTLS, WebSocket, tunnel, stream và kết nối dài hạn được liên kết với danh tính bị ảnh hưởng.
7. **Chặn ở lớp mạng hoặc ứng dụng khi cần:** áp dụng denylist hoặc chính sách tạm thời để giảm rủi ro trong lúc trạng thái PKI lan truyền.
8. **Điều tra và bảo toàn bằng chứng:** xác định thời điểm xâm phạm, giao dịch đã thực hiện và hệ thống đã truy cập.
9. **Thay khóa và cấp lại:** tạo cặp khóa mới trong môi trường an toàn, xác minh lại danh tính và cấp chứng chỉ mới nếu chủ thể vẫn được phép.
10. **Khôi phục có kiểm soát:** chỉ bật lại tài khoản hoặc kết nối sau khi nguyên nhân được xử lý, quyền được phê duyệt và trạng thái mới được xác minh.

### Sơ đồ phối hợp

```mermaid
flowchart TD
    A[Phát hiện tài khoản hoặc khóa bị xâm phạm] --> B[Xác định danh tính, chứng chỉ và phiên liên quan]
    B --> C[Ngăn xác thực và cấp phát mới]
    C --> D[Thu hồi chứng chỉ tại CA]
    C --> E[Disable tài khoản và thu hồi token]
    C --> F[Đóng kết nối đang hoạt động]
    D --> G[Cập nhật CRL / OCSP và cache]
    E --> H[Kiểm tra trạng thái phiên ứng dụng]
    F --> I[Xác nhận tunnel và kết nối đã đóng]
    G --> J[Điều tra, thay khóa và cấp lại nếu được phép]
    H --> J
    I --> J
    J --> K[Khôi phục theo phê duyệt và giám sát]
```

Trong thực tế, các bước có thể chạy song song khi có sự cố khẩn cấp. Tuy nhiên, cần có người hoặc hệ thống điều phối để xác nhận từng hành động đã hoàn tất và không nhầm lẫn giữa yêu cầu thu hồi được gửi đi với trạng thái thu hồi đã có hiệu lực.

## 12. Xác định đúng các kết nối và phiên cần chấm dứt

Để đóng phiên chính xác, hệ thống phải liên kết được phiên đang hoạt động với danh tính hoặc chứng chỉ đã dùng để xác thực.

Các thuộc tính có thể ghi nhận khi tạo phiên:

- Định danh tài khoản hoặc chủ thể.
- Issuer và serial number của chứng chỉ, hoặc fingerprint được chọn theo chính sách.
- Định danh khóa công khai (ví dụ fingerprint SPKI) nếu cần liên kết qua lần cấp lại.
- Định danh thiết bị hoặc workload.
- Mã phiên, token family hoặc định danh tunnel.
- Thời điểm xác thực và thời hạn phiên.
- Phương thức xác thực và mức bảo đảm.
- Dịch vụ, tài nguyên và quyền đã được cấp.

Không nên dùng riêng Subject DN làm khóa nhận diện duy nhất nếu có thể thay đổi, trùng lặp hoặc có nhiều chứng chỉ cùng Subject. Serial number cũng chỉ có ý nghĩa trong phạm vi issuer; khi tra cứu chứng chỉ phải kết hợp issuer với serial number. Fingerprint toàn bộ chứng chỉ giúp nhận diện một bản chứng chỉ cụ thể, còn fingerprint SPKI nhận diện khóa công khai và có thể giữ nguyên qua một số lần cấp chứng chỉ khác nhau.

Nếu một khóa được dùng bởi nhiều chứng chỉ hoặc nhiều tài khoản, quy trình phải đánh giá toàn bộ phạm vi liên quan. Việc chặn một serial number có thể không chặn các chứng chỉ khác dùng cùng khóa.

## 13. Độ trễ thu hồi và truyền trạng thái

Thu hồi không phải lúc nào cũng có hiệu lực đồng thời ở mọi nơi. Sau khi CA ghi nhận yêu cầu, trạng thái mới có thể cần thời gian để được công bố, tải về, cache và áp dụng.

Các nguồn độ trễ thường gặp:

- CA xử lý yêu cầu thu hồi hoặc chờ phê duyệt.
- CRL chỉ được phát hành theo chu kỳ hoặc cần tạo bản cập nhật khẩn cấp.
- OCSP responder có cache riêng hoặc dữ liệu chưa đồng bộ.
- Bên xác minh giữ cache CRL/OCSP đến khi hết thời hạn.
- Một số hệ thống dùng chính sách soft-fail khi responder không khả dụng.
- Kết nối đã mở không thực hiện kiểm tra lại trạng thái.
- Token và phiên ứng dụng có thời hạn độc lập với chứng chỉ.

Vì vậy, tổ chức cần định nghĩa mục tiêu thời gian thu hồi (revocation latency) cho từng loại chứng chỉ và tài nguyên. Ví dụ, chứng chỉ dùng cho quyền quản trị hoặc khóa nghi bị lộ có thể cần xử lý khẩn cấp với việc đóng phiên và chặn ở lớp truy cập, trong khi chứng chỉ ít rủi ro có thể theo quy trình thông thường.

Không nên chỉ dựa vào `nextUpdate` của CRL hoặc OCSP để suy ra thời gian tối đa mà mọi hệ thống sẽ nhận trạng thái mới. Cache cục bộ, chính sách xác minh và trạng thái kết nối cần được tính đến trong kiểm thử thực tế.

## 14. Biện pháp giảm cửa sổ truy cập sau thu hồi

Để giảm thời gian một credential đã bị thu hồi vẫn có thể được sử dụng, có thể kết hợp nhiều biện pháp:

- **Chứng chỉ có thời hạn ngắn:** giảm khoảng thời gian chứng chỉ bị bỏ sót nếu trạng thái thu hồi chưa lan truyền. Cách này không thay thế thu hồi khi cần xử lý khẩn cấp.
- **Kiểm tra CRL/OCSP phù hợp rủi ro:** quy định thời gian cache, hard-fail hoặc soft-fail rõ ràng.
- **OCSP stapling hoặc cơ chế trạng thái hiệu quả:** giảm độ trễ truy vấn và phụ thuộc responder khi được hỗ trợ.
- **Phiên và token có thời hạn ngắn:** giới hạn thời gian quyền truy cập còn tồn tại nếu chưa có cơ chế thu hồi tức thời.
- **Introspection hoặc kiểm tra trạng thái trực tuyến:** phù hợp với token hoặc danh tính cần khả năng vô hiệu hóa nhanh.
- **Session revocation:** lưu trạng thái phiên phía máy chủ và cho phép vô hiệu hóa theo tài khoản, chứng chỉ hoặc thiết bị.
- **Tái xác thực định kỳ:** yêu cầu kiểm tra danh tính và quyền lại sau khoảng thời gian hoặc trước thao tác nhạy cảm.
- **Đóng kết nối theo sự kiện:** hệ thống quản lý danh tính hoặc PKI phát sự kiện để gateway, ứng dụng và dịch vụ đóng các phiên liên quan.
- **Denylist khẩn cấp:** chặn issuer/serial, fingerprint, tài khoản, khóa hoặc thiết bị tại lớp thực thi khi cần.
- **Giám sát hành vi:** phát hiện credential bị thu hồi vẫn tiếp tục được dùng hoặc có kết nối mới bất thường.

Biện pháp phải được lựa chọn theo ngữ cảnh. Ví dụ, kiểm tra trạng thái trực tuyến cho mọi yêu cầu có thể tăng độ trễ và tạo phụ thuộc vào dịch vụ trung tâm. Một hệ thống có thể dùng token ngắn hạn và kiểm tra bổ sung cho thao tác rủi ro cao để cân bằng hiệu năng và khả năng thu hồi.

## 15. Tài khoản bị vô hiệu hóa nhưng phiên vẫn tồn tại

Một ví dụ điển hình là nhân viên rời tổ chức. Hệ thống nhân sự cập nhật trạng thái nghỉ việc và tài khoản đăng nhập bị disable. Tuy nhiên, người đó có thể vẫn có:

- Phiên trình duyệt đang mở.
- Refresh token chưa bị thu hồi.
- Access token còn thời hạn.
- Kết nối VPN đang hoạt động.
- Phiên ứng dụng trên thiết bị di động.
- Kết nối tới hệ thống nội bộ bằng chứng chỉ máy khách.
- Tác vụ nền đang chạy dưới danh tính dịch vụ hoặc thông tin xác thực đã cấp.

Nếu các hệ thống chỉ kiểm tra trạng thái tài khoản lúc đăng nhập, việc disable không tự chấm dứt những trạng thái này. Quy trình offboarding cần truyền sự kiện tới hệ thống quản lý phiên và ứng dụng liên quan.

Một checklist offboarding có thể gồm:

1. Vô hiệu hóa tài khoản chính và các tài khoản phụ thuộc.
2. Thu hồi phiên đăng nhập và refresh token.
3. Thu hồi chứng chỉ người dùng hoặc thiết bị khi chính sách yêu cầu.
4. Ngắt VPN và các kết nối từ xa.
5. Đóng phiên ứng dụng và kết nối dài hạn.
6. Thu hồi khóa API, token dịch vụ hoặc thông tin xác thực khác.
7. Xác nhận quyền truy cập đã bị loại bỏ tại các hệ thống quan trọng.
8. Lưu bằng chứng hoàn tất và xử lý ngoại lệ.

Không phải mọi chứng chỉ đều gắn với một tài khoản con người. Chứng chỉ máy chủ, thiết bị hoặc workload cần được liên kết với chủ sở hữu và quy trình quản lý tương ứng. Khi một nhân viên rời tổ chức, không nên thu hồi tự động mọi chứng chỉ máy chủ mà họ từng vận hành nếu chứng chỉ đó thuộc tài sản tổ chức và đã được chuyển giao cho người quản trị mới. Cần xác định chủ thể thực sự và quyền kiểm soát khóa.

## 16. Thu hồi chứng chỉ CA và sự cố diện rộng

Khi khóa của CA trung gian hoặc CA gốc bị xâm phạm, phạm vi ảnh hưởng có thể lớn hơn một chứng chỉ đầu cuối. Cần đánh giá toàn bộ chứng chỉ được phát hành trong phạm vi CA đó và các đường dẫn tin cậy phụ thuộc.

Với CA trung gian, CA cấp trên có thể thu hồi chứng chỉ CA trung gian. Bên xác minh cần nhận trạng thái thu hồi và không chấp nhận các đường dẫn phụ thuộc vào CA đó theo chính sách.

Với trust anchor gốc, xử lý có thể khác. Trust anchor thường được quản lý trực tiếp trong kho tin cậy; việc phát hành CRL bởi chính root không nhất thiết khiến mọi bên tự loại bỏ root khỏi trust store. Tổ chức có thể phải phân phối cấu hình loại bỏ hoặc thay thế trust anchor qua kênh quản trị tin cậy.

Khi xảy ra sự cố CA, cần:

- Xác định thời điểm và phạm vi khóa bị xâm phạm.
- Xác định CA con, chứng chỉ đầu cuối và hệ thống phụ thuộc.
- Dừng hoặc giới hạn hoạt động ký/cấp phát của CA bị ảnh hưởng.
- Thu hồi chứng chỉ CA trung gian hoặc cập nhật trust store theo trường hợp.
- Phân phối trạng thái mới tới các bên xác minh.
- Cấp CA và khóa thay thế qua quy trình thiết lập tin cậy đã xác minh.
- Đánh giá các chữ ký, phiên và giao dịch đã được tin cậy trong khoảng thời gian bị ảnh hưởng.
- Lưu bằng chứng, thông báo và kế hoạch khôi phục.

Không nên chỉ xóa một tệp chứng chỉ khỏi máy chủ CA rồi cho rằng toàn bộ miền tin cậy đã bị loại bỏ. Trust store, cache, phiên đang hoạt động và các hệ thống phụ thuộc cần được xử lý riêng.

## 17. Kiểm thử thu hồi và kết thúc phiên

Kiểm thử cần chứng minh cả trạng thái chứng chỉ, trạng thái tài khoản và trạng thái kết nối đều được xử lý đúng.

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Chứng chỉ hợp lệ, chưa thu hồi | Được chấp nhận nếu các kiểm tra khác đạt |
| Chứng chỉ xuất hiện trong CRL hợp lệ | Bị từ chối theo chính sách |
| OCSP trả `revoked` | Bị từ chối |
| OCSP trả `unknown` | Xử lý theo chính sách trạng thái không xác định; không tự coi là `good` |
| CRL hoặc OCSP quá cũ | Không dùng trạng thái cũ như bằng chứng mới |
| Responder không khả dụng | Áp dụng soft-fail/hard-fail đã định nghĩa và ghi nhận |
| Tài khoản bị disable trước lần đăng nhập mới | Xác thực mới bị từ chối |
| Tài khoản bị disable khi phiên đang mở | Phiên bị thu hồi hoặc giới hạn theo chính sách |
| Refresh token bị thu hồi | Không thể tạo phiên mới bằng token đó |
| Chứng chỉ client bị thu hồi khi mTLS đang mở | Kết nối được phát hiện và đóng theo cơ chế xử lý phiên |
| Session ticket được dùng sau sự cố | Bị từ chối hoặc yêu cầu xác thực lại theo chính sách |
| Chứng chỉ CA trung gian bị thu hồi | Đường dẫn phụ thuộc không còn được chấp nhận |
| Trust anchor bị loại bỏ khỏi cấu hình | Các đường dẫn mới dựa vào anchor đó bị từ chối sau khi cấu hình lan truyền |

Ngoài kiểm thử đơn lẻ, cần kiểm tra độ trễ đầu cuối: từ lúc yêu cầu thu hồi được phê duyệt đến lúc CRL/OCSP cập nhật, cache được làm mới, tài khoản bị disable, token bị vô hiệu hóa và các kết nối thực sự đóng.

Một kiểm thử tốt cần quan sát được trạng thái ở từng lớp, thay vì chỉ kiểm tra một thông báo “revoke success” từ CA.

## 18. Kiểm toán và bằng chứng xử lý sự cố

Quy trình thu hồi cần lưu bằng chứng để có thể xác định điều gì đã xảy ra và thời điểm nào quyền truy cập thực sự bị loại bỏ.

Thông tin cần ghi nhận có thể gồm:

- Danh tính hoặc tài sản bị ảnh hưởng.
- Issuer, serial number, fingerprint chứng chỉ và định danh khóa liên quan.
- Lý do thu hồi và người/hệ thống phê duyệt.
- Thời điểm yêu cầu, phê duyệt và CA ghi nhận thu hồi.
- Thời điểm CRL/OCSP công bố trạng thái mới.
- Trạng thái cache hoặc các điểm phân phối quan trọng.
- Thời điểm tài khoản bị disable và các hệ thống đã nhận sự kiện.
- Các token, phiên và kết nối bị vô hiệu hóa hoặc đóng.
- Các phiên không thể xác định hoặc không thể kết thúc ngay.
- Kết quả kiểm tra lại sau xử lý.
- Khóa mới, chứng chỉ mới và phê duyệt khôi phục nếu có.

Log cần bảo vệ tính toàn vẹn, đồng bộ thời gian và giới hạn quyền truy cập. Không lưu khóa riêng, token bí mật hoặc thông tin xác thực ở dạng rõ trong nhật ký. Nếu có ngoại lệ như soft-fail hoặc một kết nối chưa thể đóng, phải ghi nhận lý do, người chịu trách nhiệm và thời hạn xử lý tiếp theo.

## 19. Checklist vận hành

Khi xây dựng quy trình thu hồi chứng chỉ và xử lý truy cập đang tồn tại, hãy kiểm tra:

- Có xác định được chủ thể, tài khoản, chứng chỉ, issuer và serial number cần xử lý không?
- Lý do thu hồi có được chọn và ghi nhận phù hợp không?
- CA có xác nhận trạng thái thu hồi đã được ghi nhận không?
- CRL/OCSP hoặc cơ chế trạng thái có được cập nhật và phân phối không?
- Chính sách cache, soft-fail và hard-fail đã được định nghĩa chưa?
- Tài khoản có bị disable tại nguồn danh tính có thẩm quyền không?
- Access token, refresh token, session cookie và token family có được xử lý không?
- Kết nối VPN, mTLS, WebSocket, stream và kết nối dài hạn có được tìm và đóng không?
- Session resumption hoặc ticket cũ có thể tiếp tục cấp quyền không?
- Có cơ chế denylist khẩn cấp khi trạng thái PKI chưa lan truyền không?
- Có xác nhận rằng quyền truy cập đã bị loại bỏ tại các hệ thống quan trọng không?
- Có kế hoạch thay khóa, cấp chứng chỉ mới và khôi phục quyền khi được phê duyệt không?
- Có audit trail ghi lại thời điểm yêu cầu, trạng thái và kết quả thực thi không?

## 20. Tình huống luyện tập

**Tình huống 1: Chứng chỉ đã bị thu hồi nhưng kết nối TLS vẫn mở**

Một thiết bị dùng chứng chỉ client để thiết lập mTLS. Sau đó CA thu hồi chứng chỉ vì nghi ngờ khóa bị lộ. Kết nối hiện tại vẫn truyền dữ liệu. Điều này có mâu thuẫn với việc thu hồi không?

Không nhất thiết. Thu hồi cập nhật trạng thái chấp nhận chứng chỉ; nó không tự gửi lệnh đóng kết nối TLS đã thiết lập. Máy chủ hoặc hệ thống quản lý phiên cần phát hiện sự kiện và chủ động chấm dứt kết nối liên quan.

**Tình huống 2: Tài khoản bị disable nhưng access token còn hạn**

Một nhân viên bị vô hiệu hóa tài khoản. Access token tự chứa của họ còn thời hạn và ứng dụng chỉ kiểm tra chữ ký cùng thời hạn. Người đó có thể tiếp tục truy cập không?

Có thể. Nếu ứng dụng không kiểm tra trạng thái tài khoản hoặc trạng thái token, token có thể tiếp tục được chấp nhận đến khi hết hạn. Cần thu hồi token, dùng introspection/denylist hoặc giới hạn thời hạn và kiểm tra trạng thái theo chính sách.

**Tình huống 3: OCSP responder không khả dụng**

Một hệ thống không truy cập được OCSP responder. Nó tiếp tục chấp nhận chứng chỉ theo chính sách soft-fail. Có thể kết luận chứng chỉ chưa bị thu hồi không?

Không. Hệ thống chỉ quyết định tiếp tục dù chưa xác định được trạng thái. Cần ghi nhận trạng thái không xác định, áp dụng biện pháp bù trừ và thử kiểm tra lại theo chính sách.

**Tình huống 4: Nhân viên rời tổ chức nhưng chứng chỉ thiết bị vẫn cần dùng**

Một nhân viên rời tổ chức và tài khoản cá nhân bị disable. Họ từng quản lý một máy chủ có chứng chỉ TLS thuộc tài sản công ty. Có nên thu hồi chứng chỉ máy chủ chỉ vì tài khoản nhân viên bị disable không?

Không tự động. Cần xác định ai kiểm soát tài sản và khóa hiện tại, chuyển giao quyền quản trị, thay thông tin xác thực cá nhân và đánh giá nguy cơ lộ khóa. Nếu khóa máy chủ vẫn an toàn và chứng chỉ thuộc tổ chức, có thể tiếp tục sử dụng theo chính sách.

**Tình huống 5: Chứng chỉ mới được cấp nhưng chứng chỉ cũ vẫn hoạt động**

Một thiết bị được cấp chứng chỉ mới sau khi luân chuyển khóa. Chứng chỉ cũ chưa bị thu hồi và vẫn còn hạn. Có thể mặc định chứng chỉ cũ không còn được sử dụng không?

Không. Phát hành chứng chỉ mới không tự thu hồi chứng chỉ cũ. Cần thu hồi hoặc áp dụng chính sách loại bỏ chứng chỉ cũ, cập nhật trạng thái và đóng các phiên đã xác thực bằng credential cũ nếu yêu cầu bảo mật đòi hỏi.

**Tình huống 6: CA gốc bị xâm phạm**

Một tổ chức phát hiện khóa riêng CA gốc có thể đã bị lộ. Chỉ phát hành CRL mới có đủ để loại bỏ rủi ro không?

Không nhất thiết. Trust anchor gốc thường được quản lý trong kho tin cậy; cần loại bỏ hoặc thay thế nó qua kênh quản trị tin cậy, đánh giá các chứng chỉ phụ thuộc, thay CA/khóa và xử lý phiên hoặc giao dịch bị ảnh hưởng.

## 21. Quy trình ra quyết định

Khi cần xử lý chứng chỉ, tài khoản hoặc kết nối bị mất tin cậy, hãy đi theo trình tự:

1. **Xác định phạm vi:** tìm chủ thể, tài khoản, chứng chỉ, khóa, thiết bị, dịch vụ và phiên liên quan.
2. **Đánh giá mức độ khẩn cấp:** phân biệt khóa bị lộ, thay đổi vai trò, cấp phát sai hoặc sự cố CA để chọn mức phản ứng.
3. **Ngăn truy cập mới:** disable tài khoản, chặn credential hoặc giới hạn quyền theo chính sách.
4. **Thu hồi chứng chỉ:** cập nhật trạng thái tại CA và xác nhận lý do, issuer, serial number.
5. **Phân phối trạng thái:** cập nhật CRL/OCSP, làm mới cache và kiểm tra chính sách xác minh.
6. **Thu hồi phiên:** vô hiệu hóa token, session, ticket và trạng thái xác thực đã phát hành.
7. **Đóng kết nối:** ngắt tunnel, mTLS, stream và kết nối dài hạn liên quan.
8. **Xác minh kết quả:** thử xác thực mới, kiểm tra phiên hiện tại và đo độ trễ lan truyền.
9. **Thay khóa và cấp lại:** chỉ cấp chứng chỉ mới sau khi danh tính và môi trường được xác minh an toàn.
10. **Khôi phục và kiểm toán:** bật lại quyền theo phê duyệt, lưu bằng chứng và xử lý các ngoại lệ còn tồn tại.

Thu hồi chứng chỉ, vô hiệu hóa tài khoản và kết thúc kết nối đang tồn tại là ba lớp kiểm soát bổ sung cho nhau. PKI cập nhật trạng thái credential; hệ thống danh tính thay đổi quyền của chủ thể; ứng dụng và hạ tầng truy cập phải thu hồi phiên hoặc đóng kết nối đã thiết lập. Chỉ khi phối hợp cả ba lớp, tổ chức mới có thể giảm nguy cơ một credential đã mất tin cậy tiếp tục được dùng để duy trì quyền truy cập.
