# Thẻ thông minh, PIN và trải nghiệm xác thực người dùng

Thẻ thông minh (smart card) có thể lưu khóa riêng và chứng chỉ số trong một chip bảo mật. Khi người dùng cần đăng nhập hoặc truy cập dịch vụ, hệ thống yêu cầu họ đưa thẻ vào đầu đọc và nhập mã PIN. Thẻ kiểm tra PIN theo cơ chế của mình, sau đó cho phép sử dụng khóa riêng để tạo bằng chứng mật mã cho phiên xác thực. Bên xác minh kiểm tra chữ ký bằng khóa công khai trong chứng chỉ và đánh giá danh tính theo chính sách PKI.

Thiết kế này kết hợp **thẻ và khóa riêng** thuộc nhóm yếu tố sở hữu (something you have) với **PIN** thuộc nhóm yếu tố tri thức (something you know). Khi PIN thực sự được yêu cầu để kích hoạt thao tác khóa và bộ xác thực đáp ứng các yêu cầu bảo vệ liên quan, thẻ thông minh có thể cung cấp xác thực đa yếu tố. Trải nghiệm người dùng phụ thuộc vào cách hệ thống hướng dẫn chọn thẻ, nhập PIN, xử lý lỗi, quản lý phiên và khôi phục khi thẻ bị mất hoặc bị khóa.

Bài học tập trung vào thẻ thông minh, PIN và trải nghiệm xác thực người dùng trong PKI nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Thành phần của một hệ thống xác thực bằng thẻ thông minh

Một hệ thống điển hình có các thành phần:

- **Thẻ thông minh:** thiết bị có chip bảo mật, lưu hoặc sử dụng khóa riêng và có thể chứa một hay nhiều chứng chỉ.
- **Đầu đọc thẻ:** kết nối thẻ với máy tính hoặc thiết bị đầu cuối.
- **Ứng dụng trung gian (middleware):** giúp hệ điều hành hoặc ứng dụng giao tiếp với thẻ theo giao diện được hỗ trợ.
- **Bộ xác thực phía người dùng:** chọn chứng chỉ, yêu cầu PIN và điều phối thao tác mật mã.
- **Dịch vụ xác minh:** nhận chứng chỉ và bằng chứng chữ ký, sau đó kiểm tra PKI và chính sách.
- **CA và hạ tầng PKI:** phát hành, gia hạn, thu hồi chứng chỉ và quản lý trust anchor.
- **Ứng dụng hoặc dịch vụ đích:** áp dụng chính sách truy cập sau khi danh tính đã được xác thực.

~~~text
Người dùng
   |
   | đưa thẻ vào đầu đọc
   | nhập PIN khi được yêu cầu
   v
Thẻ thông minh <----> Đầu đọc / Middleware
   |
   | sử dụng khóa riêng để ký challenge
   v
Ứng dụng / Client
   |
   | chứng chỉ + bằng chứng mật mã
   v
Dịch vụ xác minh
   |
   | kiểm tra chữ ký, đường dẫn, thời hạn,
   | thu hồi, danh tính và chính sách
   v
Ứng dụng được bảo vệ
~~~

Các thành phần có thể nằm trên cùng một thiết bị hoặc được phân tách qua mạng. Dù kiến trúc khác nhau, nguyên tắc cốt lõi vẫn là khóa riêng được kiểm soát bởi bộ xác thực, PIN chỉ được dùng theo cơ chế kích hoạt đã thiết kế, còn bên xác minh kiểm tra bằng chứng mật mã và chứng chỉ.

## 2. Thẻ, chứng chỉ và khóa riêng có vai trò khác nhau

Cần phân biệt ba đối tượng:

| Đối tượng | Vai trò | Có phải bí mật không? |
|---|---|---|
| Thẻ thông minh | Vật mang bộ xác thực và có thể chứa phần cứng bảo vệ khóa | Bản thân thẻ không phải dữ liệu bí mật, nhưng cần được kiểm soát vật lý |
| Chứng chỉ X.509 | Liên kết khóa công khai với danh tính hoặc thuộc tính | Thường là dữ liệu công khai |
| Khóa riêng | Thực hiện phép ký hoặc thao tác mật mã chứng minh quyền kiểm soát khóa | Là bí mật cần bảo vệ |

Chứng chỉ có thể được sao chép và gửi cho bên xác minh. Việc chỉ đọc được chứng chỉ không chứng minh người dùng đang có thẻ. Bên xác minh cần challenge mới hoặc một giao thức xác thực tương đương để chứng minh người tham gia có khả năng sử dụng khóa riêng tương ứng.

Trong thiết kế thẻ thông minh, khóa riêng thường được tạo ngay bên trong chip và được cấu hình không cho xuất ra ngoài. Khi cần xác thực, chip thực hiện phép ký nội bộ rồi trả về chữ ký. Khóa riêng không cần rời khỏi thẻ.

Không phải mọi thẻ đều có cùng mức bảo vệ. Có loại lưu khóa có thể xuất, có loại hỗ trợ nhiều miền sử dụng, có loại yêu cầu PIN cho từng thao tác và có loại cache trạng thái PIN trong một khoảng thời gian. Cần xem hồ sơ kỹ thuật và đánh giá bảo mật của bộ xác thực cụ thể.

## 3. Vì sao cần PIN?

PIN là một bí mật ngắn mà người dùng biết. Trong mô hình smart card, PIN thường được dùng để mở quyền sử dụng một khóa hoặc một nhóm thao tác trên thẻ.

Không có PIN, người nhặt được thẻ có thể thử sử dụng thẻ để xác thực. Khi thẻ yêu cầu PIN trước khi cho phép thao tác khóa, kẻ cầm thẻ còn cần biết bí mật đó.

PIN không thay thế khóa riêng và cũng không được dùng như chữ ký. Nó là điều kiện kích hoạt quyền sử dụng khóa bên trong bộ xác thực.

Một thiết kế tốt cần bảo đảm:
- PIN được kiểm tra bởi thẻ hoặc thành phần xác thực được bảo vệ theo hồ sơ đã đánh giá.
- Khóa riêng chỉ được sử dụng khi điều kiện PIN đạt.
- Có giới hạn số lần thử sai.
- PIN không được ghi vào log hoặc gửi tới dịch vụ từ xa như một mật khẩu thông thường.
- Có quy trình đổi PIN, mở khóa và cấp lại thẻ an toàn.
- Người dùng được thông báo rõ khi PIN bị sai hoặc thẻ đã khóa.

### PIN không phải lúc nào cũng được kiểm tra giống nhau

Tùy loại thẻ và đầu đọc, PIN có thể được nhập qua bàn phím của thiết bị chủ rồi chuyển tới thẻ, hoặc nhập qua PIN pad an toàn tích hợp trên đầu đọc. Một số hệ thống dùng cơ chế bảo vệ đường nhập PIN; một số có thể để PIN đi qua môi trường máy chủ. Mức bảo vệ phụ thuộc kiến trúc thực tế.

Khi yêu cầu bảo đảm cao, cần xem xét đầu đọc có hỗ trợ secure PIN entry hay không, dữ liệu PIN có thể bị tiến trình trên máy chủ quan sát hay không và thành phần nào thực hiện phép kiểm tra. Không nên mặc định rằng cứ có smart card thì PIN luôn được bảo vệ khỏi malware hoặc keylogger.

## 4. Thẻ và PIN có thể đáp ứng MFA khi nào?

Trong mô hình phổ biến:

- Thẻ và khóa riêng: yếu tố sở hữu.
- PIN: yếu tố tri thức.

Mô hình có thể đáp ứng MFA nếu PIN thực sự cần thiết để bộ xác thực sử dụng khóa riêng và các yêu cầu về độc lập, bảo vệ, kiểm soát thử sai và chứng nhận của bộ xác thực được đáp ứng.

Các trường hợp không đủ cơ sở để gọi là MFA:
- Người dùng chỉ cắm thẻ, không có PIN hoặc yếu tố kích hoạt thứ hai.
- PIN chỉ mở một màn hình trên máy nhưng không cần cho thao tác sử dụng khóa.
- PIN được nhập nhưng không được kiểm tra.
- Thẻ và PIN được lưu cùng nhau trong cấu hình dễ bị lấy cắp.
- Hệ thống chấp nhận chữ ký từ khóa mà không yêu cầu trạng thái PIN theo chính sách.
- Bước nhập PIN chỉ là thông báo giao diện và có thể bỏ qua.

Một bộ xác thực có thể chỉ tạo ra một chữ ký cho dịch vụ, nhưng chữ ký đó được tạo sau khi thẻ đã kiểm tra nhiều yếu tố ở bên trong. Khi đó, backend cần dựa trên profile hoặc chứng nhận phù hợp để biết bộ xác thực đáp ứng yêu cầu MFA; không thể suy ra chỉ từ sự hiện diện của chứng chỉ.

## 5. Luồng xác thực người dùng từ đầu đến cuối

Trải nghiệm xác thực cần hướng dẫn người dùng theo đúng thứ tự, giảm thao tác thừa và không làm lộ thông tin bảo mật.

~~~text
Mở dịch vụ
    |
    v
Dịch vụ yêu cầu xác thực bằng chứng chỉ
    |
    v
Người dùng đưa thẻ vào đầu đọc
    |
    v
Ứng dụng phát hiện thẻ và đọc chứng chỉ
    |
    v
Chọn chứng chỉ phù hợp
    |
    v
Yêu cầu PIN nếu bộ xác thực chưa được mở
    |
    v
Thẻ xác minh PIN và cho phép dùng khóa riêng
    |
    v
Thẻ ký challenge của phiên
    |
    v
Dịch vụ kiểm tra chứng chỉ và chữ ký
    |
    v
Áp dụng chính sách truy cập
    |
    v
Hiển thị kết quả và trạng thái phiên
~~~

Không phải mọi lần xác thực đều cần hiển thị từng bước. Nếu chỉ có một chứng chỉ phù hợp và thẻ đã được mở theo chính sách, hệ thống có thể giảm số màn hình. Tuy nhiên, người dùng vẫn cần hiểu khi nào họ đang xác thực, thẻ nào đang được sử dụng và điều gì xảy ra nếu họ hủy.

## 6. Phát hiện thẻ và hướng dẫn người dùng

Khi dịch vụ cần xác thực bằng chứng chỉ, ứng dụng cần cho người dùng biết rõ họ phải làm gì. Thông báo nên ngắn, cụ thể và có trạng thái.

Ví dụ:

- “Hãy đưa thẻ xác thực vào đầu đọc.”
- “Đang nhận diện thẻ…”
- “Đã nhận thẻ. Đang kiểm tra chứng chỉ.”
- “Có nhiều chứng chỉ phù hợp. Hãy chọn chứng chỉ dùng cho dịch vụ này.”
- “Nhập PIN của thẻ để tiếp tục.”
- “Không phát hiện thẻ. Kiểm tra đầu đọc hoặc thử kết nối lại.”

Tránh các thông báo mơ hồ như “Authentication failed” trong mọi trường hợp. Nếu không có thẻ, lỗi đầu đọc, chứng chỉ không phù hợp và PIN sai là những nguyên nhân khác nhau, cần hướng dẫn khác nhau.

### Không yêu cầu PIN quá sớm

Chỉ yêu cầu PIN khi hệ thống đã xác định có một thao tác cần sử dụng khóa riêng. Nếu ứng dụng hỏi PIN ngay khi người dùng mở trang, trước khi biết dịch vụ có cần chứng chỉ hay không, người dùng có thể nhập PIN không cần thiết hoặc nhầm đây là yêu cầu của một ứng dụng giả mạo.

Tốt hơn là hiển thị tên dịch vụ hoặc ngữ cảnh xác thực trước khi yêu cầu người dùng kích hoạt thẻ. Nếu giao thức hoặc hệ điều hành hiển thị prompt riêng, nội dung cần đủ rõ để người dùng biết ứng dụng nào đang yêu cầu xác thực.

## 7. Chọn chứng chỉ khi thẻ có nhiều chứng chỉ

Một thẻ có thể chứa nhiều chứng chỉ, chẳng hạn chứng chỉ đăng nhập, ký tài liệu, mã hóa hoặc xác thực với các miền khác nhau. Ứng dụng không nên chọn chứng chỉ đầu tiên mà không kiểm tra mục đích.

Quá trình chọn cần xét:
- Chứng chỉ có nằm trong trust domain được chấp nhận không?
- EKU có phù hợp với mục đích xác thực không?
- Key Usage có cho phép thao tác cần thiết không?
- Chứng chỉ còn hạn và trạng thái thu hồi đáp ứng chính sách không?
- Thuật toán và khóa có được giao thức hỗ trợ không?
- Subject/SAN có ánh xạ được tới danh tính mong đợi không?
- Chứng chỉ có thuộc đúng tài khoản hoặc tổ chức không?

Nếu chỉ có một chứng chỉ hợp lệ, ứng dụng có thể chọn tự động và hiển thị tên dịch vụ. Nếu có nhiều lựa chọn, giao diện cần trình bày thông tin phân biệt có ý nghĩa như tên tổ chức, loại chứng chỉ hoặc tài khoản đã đăng ký. Không hiển thị quá nhiều trường kỹ thuật khiến người dùng khó chọn.

### Không để người dùng tự đoán mục đích

Nếu một thẻ có chứng chỉ ký tài liệu và chứng chỉ xác thực, tên hiển thị nên phân biệt rõ. Việc chọn nhầm chứng chỉ có thể dẫn đến lỗi handshake hoặc dùng khóa sai mục đích. Ứng dụng nên lọc trước các chứng chỉ không phù hợp theo profile và chỉ yêu cầu người dùng chọn trong số các ứng viên hợp lệ.

## 8. Trải nghiệm nhập PIN

Màn hình PIN cần cho biết:
- Thẻ hoặc tài khoản đang được sử dụng, nếu có nhiều lựa chọn.
- Dịch vụ hoặc hành động đang yêu cầu xác thực.
- Trường nhập PIN và trạng thái hiển thị phù hợp.
- Nút tiếp tục và hủy.
- Thông báo về số lần thử còn lại nếu bộ xác thực cho phép cung cấp an toàn.
- Cách xử lý khi quên PIN hoặc thẻ bị khóa.

Không nên hiển thị PIN rõ trên màn hình theo mặc định. Cũng không nên ghi PIN vào log, telemetry, crash report hoặc lịch sử thao tác. Nếu có tùy chọn hiện/ẩn ký tự, phải đánh giá rủi ro môi trường và tránh để giá trị bị lưu lại.

### Thông báo lỗi PIN

Thông báo nên cụ thể nhưng không làm lộ dữ liệu nhạy cảm. Ví dụ:

| Trạng thái | Thông báo phù hợp | Hành động |
|---|---|---|
| PIN sai | “PIN không đúng. Hãy thử lại.” | Cho phép thử lại nếu còn lượt |
| Còn ít lượt | “PIN không đúng. Thẻ còn số lượt thử giới hạn.” | Nhắc người dùng kiểm tra trước khi thử |
| Thẻ bị khóa | “Thẻ đã khóa do vượt quá số lần nhập sai.” | Hướng dẫn liên hệ bộ phận cấp thẻ |
| Không giao tiếp được với thẻ | “Không thể xác minh PIN với thẻ.” | Kiểm tra đầu đọc và kết nối |
| Người dùng hủy | “Bạn đã hủy xác thực.” | Quay về trạng thái chưa xác thực |
| Hết thời gian | “Yêu cầu xác thực đã hết hạn.” | Bắt đầu phiên xác thực mới |

Không nên tự động gửi lại PIN nhiều lần khi giao tiếp bị lỗi. Một lần thử lại ở lớp giao thức có thể làm tăng bộ đếm sai của thẻ nếu ứng dụng không phân biệt timeout với PIN bị từ chối.

## 9. Bộ đếm thử sai và khóa thẻ

Nhiều smart card có bộ đếm số lần nhập PIN sai. Khi số lần thử vượt giới hạn, thẻ có thể khóa quyền sử dụng một hoặc nhiều chức năng.

Cơ chế này làm giảm nguy cơ đoán PIN, nhưng cũng có thể gây gián đoạn cho người dùng. Vì vậy:
- Hiển thị cảnh báo khi số lượt thử còn ít nếu thông tin được thẻ cung cấp.
- Không cho ứng dụng tự động lặp lại PIN.
- Tránh thử nhiều chứng chỉ hoặc nhiều PIN liên tiếp một cách không kiểm soát.
- Phân biệt lỗi xác thực PIN với lỗi đọc thẻ hoặc lỗi truyền thông.
- Có quy trình mở khóa được quản trị và xác minh danh tính.
- Không để người dùng tự reset bộ đếm bằng cách không có kiểm soát.

Một số thẻ có mã mở khóa riêng (PUK hoặc unblock code), mã quản trị hoặc quy trình cấp lại. Đây là bí mật có quyền cao hơn PIN thông thường và cần được bảo vệ riêng. Không nên hướng dẫn người dùng thử các mã mặc định hoặc đoán mã mở khóa.

## 10. PIN được cache và thời điểm yêu cầu nhập lại

Một số thẻ hoặc middleware có thể ghi nhớ trạng thái PIN đã xác minh trong một khoảng thời gian hoặc trong phiên làm việc. Điều này giảm số lần người dùng phải nhập PIN, nhưng làm thay đổi mức bảo vệ khi thiết bị bị bỏ quên hoặc phiên kéo dài.

Các chính sách có thể gồm:

- Yêu cầu PIN cho mỗi thao tác ký.
- Cache PIN verification trong một khoảng thời gian ngắn.
- Cache cho tới khi thẻ bị tháo.
- Cache trong phiên đăng nhập của hệ điều hành.
- Yêu cầu nhập lại PIN cho thao tác có mức rủi ro cao.
- Hủy trạng thái đã mở khi khóa màn hình hoặc người dùng đăng xuất.

Không có một chính sách phù hợp cho mọi môi trường. Cần cân bằng giữa khả năng sử dụng và hậu quả nếu người khác tiếp cận thiết bị đang mở khóa.

### Các sự kiện nên làm mất trạng thái PIN đã mở

Tùy năng lực thẻ và chính sách, có thể cần yêu cầu xác minh lại khi:
- Thẻ bị tháo khỏi đầu đọc.
- Người dùng đăng xuất hoặc khóa phiên.
- Thiết bị chuyển người dùng.
- Hết thời gian không hoạt động.
- Ứng dụng chuyển sang thao tác nhạy cảm hơn.
- Phát hiện thay đổi trạng thái thiết bị hoặc sự kiện bảo mật.
- Bộ xác thực báo trạng thái PIN không còn hợp lệ.

Ứng dụng cần biết trạng thái cache được quản lý bởi thẻ, middleware hay hệ điều hành. Không nên giả định nút “đăng xuất” của một ứng dụng luôn xóa được trạng thái PIN đã mở trong phần cứng.

## 11. PIN pad an toàn và nguy cơ trên thiết bị chủ

Nếu người dùng nhập PIN trên bàn phím thông thường, phần mềm độc hại hoặc keylogger trên thiết bị chủ có thể quan sát dữ liệu trước khi nó đến thẻ. Một đầu đọc có PIN pad an toàn có thể cho phép nhập PIN trực tiếp trên thiết bị đọc, giảm việc PIN đi qua môi trường chủ.

Tuy nhiên, PIN pad chỉ hữu ích nếu:
- Đầu đọc và đường truyền PIN được đánh giá phù hợp.
- Phần mềm trung gian sử dụng đúng chế độ secure PIN entry.
- Người dùng được hướng dẫn nhập PIN trên đúng thiết bị.
- Thiết bị không hiển thị prompt giả trên máy chủ để lấy PIN.
- Quản lý firmware và thiết bị đọc có kiểm soát.

Một biểu tượng khóa trên đầu đọc không đủ chứng minh đường nhập PIN an toàn. Tổ chức cần dựa vào tài liệu, chứng nhận và cấu hình thực tế của thiết bị.

## 12. Hủy, timeout và tháo thẻ giữa chừng

Người dùng có thể hủy prompt PIN, rút thẻ, đóng ứng dụng hoặc mất kết nối trong khi xác thực. Hệ thống cần xử lý nhất quán.

| Sự kiện | Hành vi mong đợi |
|---|---|
| Người dùng nhấn Hủy | Hủy giao dịch hiện tại, không tạo phiên đã xác thực |
| Prompt PIN hết thời gian | Hủy challenge và yêu cầu bắt đầu lại |
| Thẻ bị tháo trước khi ký | Dừng thao tác và thông báo cần đưa thẻ lại |
| Thẻ bị tháo sau khi ký nhưng trước khi phản hồi | Không giả định giao dịch đã thành công; kiểm tra trạng thái phiên |
| Đầu đọc mất kết nối | Dừng thao tác, không tự gửi lại PIN |
| Ứng dụng đóng | Hủy yêu cầu đang chờ và giải phóng tài nguyên |
| Dịch vụ từ xa timeout | Không coi timeout là xác thực thành công; xử lý challenge theo thời hạn |
| Người dùng chuyển sang thẻ khác | Hủy ngữ cảnh cũ và xác minh lại chứng chỉ mới |

Challenge cần có thời hạn và không được tái sử dụng sau khi giao dịch bị hủy. Nếu người dùng rút thẻ sau khi xác thực thành công, chính sách phiên cần xác định liệu phiên đang mở tiếp tục hay bị kết thúc. Việc rút thẻ không tự động thu hồi mọi token đã phát hành nếu hệ thống không có cơ chế liên kết và xử lý sự kiện đó.

## 13. Luồng xác thực qua TLS client authentication

Smart card thường được dùng với TLS client authentication. Máy chủ gửi yêu cầu chứng chỉ, client chọn chứng chỉ phù hợp và thẻ dùng khóa riêng để tạo bằng chứng chữ ký trong handshake.

Luồng khái quát:

~~~text
Client / Smart Card                         TLS Server
       |                                         |
       |------------- ClientHello -------------->|
       |<------------ ServerHello ---------------|
       |<------------ CertificateRequest --------|
       |                                         |
       | chọn chứng chỉ phù hợp                  |
       | yêu cầu PIN nếu cần                     |
       | thẻ xác minh PIN                         |
       | thẻ ký transcript bằng khóa riêng       |
       |                                         |
       |------------- Certificate ------------->|
       |------------- CertificateVerify ------->|
       |------------- Finished ---------------->|
       |                                         |
       |                      Validate certificate path
       |                      Verify CertificateVerify
       |                      Check identity and policy
       |                                         |
       |<------------ Handshake result ----------|
~~~

Trong TLS 1.3, Certificate và CertificateVerify được gửi trong phần handshake đã mã hóa sau ServerHello. Trình tự thực tế có thể khác tùy handshake, phiên tiếp tục, yêu cầu chứng chỉ và các extension được thương lượng.

Máy chủ cần kiểm tra:
- Đường dẫn chứng chỉ tới trust anchor.
- Chữ ký và thuật toán.
- Thời hạn và trạng thái thu hồi.
- SAN hoặc định danh tham chiếu phù hợp.
- Key Usage và EKU.
- Chữ ký CertificateVerify gắn với transcript hiện tại.
- Chính sách tài khoản và quyền truy cập.

PIN không được gửi như một trường của TLS handshake tới máy chủ. Máy chủ nhận chứng chỉ và bằng chứng mật mã; trạng thái PIN đã được xác minh là một phần của cơ chế bảo vệ bộ xác thực ở phía người dùng.

## 14. Xác thực đăng nhập hệ điều hành và xác thực trong ứng dụng

Thẻ thông minh có thể được dùng ở nhiều lớp:

- Đăng nhập vào thiết bị hoặc hệ điều hành.
- Xác thực người dùng với dịch vụ mạng.
- Xác thực máy khách tới API hoặc cổng truy cập.
- Ký tài liệu hoặc phê duyệt giao dịch.
- Xác thực workload hoặc thiết bị trong môi trường quản trị.

Không nên mặc định đăng nhập hệ điều hành bằng thẻ sẽ tự động xác thực người dùng với mọi ứng dụng. Ứng dụng có thể cần một handshake riêng, token hoặc assertion từ dịch vụ định danh.

Tương tự, việc ứng dụng yêu cầu PIN cho một thao tác ký không nhất thiết mở khóa toàn bộ phiên đăng nhập. Cần mô tả rõ phạm vi xác thực:
- Xác thực cho một lần đăng nhập.
- Xác thực cho một kết nối TLS.
- Xác thực cho một giao dịch ký.
- Xác thực lại cho thao tác nhạy cảm.
- Trạng thái PIN được cache ở mức thẻ hoặc phiên.

Trải nghiệm tốt giúp người dùng biết thao tác nào đang được xác thực và liệu thẻ/PIN có còn được yêu cầu cho thao tác tiếp theo.

## 15. Hướng dẫn người dùng khi có nhiều thẻ hoặc đầu đọc

Một người dùng có thể kết nối nhiều đầu đọc, có nhiều thẻ hoặc dùng một thẻ với nhiều chứng chỉ. Ứng dụng nên tránh lựa chọn mơ hồ.

Giao diện có thể:
- Hiển thị tên đầu đọc hoặc vị trí kết nối.
- Hiển thị tên chủ thể hoặc tổ chức ở mức cần thiết.
- Cho biết loại chứng chỉ hoặc mục đích sử dụng.
- Đánh dấu chứng chỉ không phù hợp và giải thích ngắn gọn.
- Cho phép người dùng đổi thẻ trước khi nhập PIN.
- Không tự động thử PIN trên mọi thẻ.
- Không hiển thị số sê-ri hoặc fingerprint đầy đủ nếu không cần.

Nếu có nhiều thẻ cùng tên, ứng dụng cần một thông tin phân biệt an toàn và dễ hiểu. Tránh yêu cầu người dùng tự so sánh chuỗi hex dài hoặc DN phức tạp.

## 16. Khả năng tiếp cận và trải nghiệm trên nhiều môi trường

Trải nghiệm xác thực phải hỗ trợ người dùng có nhu cầu khác nhau và các môi trường thiết bị khác nhau.

Các nguyên tắc:
- Có hướng dẫn bằng văn bản, không chỉ dùng màu hoặc biểu tượng.
- Hỗ trợ bàn phím và công nghệ hỗ trợ khi có thể.
- Prompt có nhãn rõ, thứ tự focus hợp lý và thông báo lỗi dễ hiểu.
- Không tự động đóng thông báo quá nhanh.
- Cho phép người dùng hủy thao tác.
- Cung cấp hướng dẫn khi đầu đọc không được nhận diện.
- Có phương án hỗ trợ người dùng không thể thao tác với đầu đọc hoặc nhập PIN theo cách thông thường.
- Không làm lộ PIN trong thông báo, log hoặc nội dung hỗ trợ.
- Giữ trải nghiệm nhất quán khi chuyển giữa các thiết bị được quản lý.

Phương án thay thế phải đạt mức bảo đảm phù hợp. Không nên tự động hạ xuống mật khẩu đơn yếu hơn chỉ vì người dùng gặp khó khăn với thẻ. Tổ chức cần quy trình hỗ trợ hoặc phương thức thay thế đã được đánh giá.

## 17. Thông báo lỗi và hỗ trợ người dùng

Một lỗi tốt cần trả lời ba câu hỏi: điều gì xảy ra, người dùng có thể làm gì và khi nào cần hỗ trợ.

| Lỗi | Cách diễn đạt | Bước tiếp theo |
|---|---|---|
| Không thấy thẻ | “Chưa phát hiện thẻ xác thực.” | Kiểm tra thẻ, đầu đọc và kết nối |
| Thẻ không được hỗ trợ | “Thẻ này không phù hợp với dịch vụ.” | Chọn thẻ đã đăng ký |
| Không có chứng chỉ phù hợp | “Không tìm thấy chứng chỉ xác thực hợp lệ trên thẻ.” | Liên hệ bộ phận cấp chứng chỉ |
| Chứng chỉ hết hạn | “Chứng chỉ đã hết hạn.” | Gia hạn hoặc cấp lại |
| Chứng chỉ bị thu hồi | “Chứng chỉ không còn được chấp nhận.” | Liên hệ đơn vị quản lý credential |
| PIN sai | “PIN không đúng.” | Kiểm tra và thử lại nếu còn lượt |
| PIN bị khóa | “Thẻ đã khóa chức năng PIN.” | Dùng quy trình mở khóa chính thức |
| Đầu đọc lỗi | “Không thể giao tiếp với đầu đọc.” | Kết nối lại hoặc dùng đầu đọc được hỗ trợ |
| Dịch vụ không phản hồi | “Không thể hoàn tất xác thực lúc này.” | Thử lại sau hoặc liên hệ hỗ trợ |
| Người dùng hủy | “Bạn đã hủy xác thực.” | Bắt đầu lại khi sẵn sàng |

Không tiết lộ chi tiết nội bộ có thể giúp kẻ tấn công dò tài khoản hoặc trạng thái credential. Tuy nhiên, cũng không nên gộp mọi lỗi thành một thông báo vô ích. Có thể cung cấp hướng dẫn cụ thể cho người dùng đã được xác thực thiết bị hoặc qua kênh hỗ trợ an toàn.

## 18. Enrollment: cấp và kích hoạt thẻ cho người dùng

Trải nghiệm tốt bắt đầu từ quy trình cấp thẻ. Nếu enrollment không rõ ràng, người dùng có thể nhận nhầm thẻ, không biết PIN ban đầu hoặc không hiểu cách mở khóa.

Quy trình có thể gồm:
1. Xác minh danh tính và quyền nhận thẻ.
2. Xác định mục đích sử dụng: đăng nhập, client authentication, ký hay mục đích khác.
3. Tạo khóa trong thẻ hoặc bộ xác thực được phê duyệt.
4. Gửi yêu cầu cấp chứng chỉ và kiểm tra profile.
5. CA phát hành chứng chỉ phù hợp.
6. Liên kết chứng chỉ với tài khoản và thiết bị.
7. Thiết lập PIN theo quy trình an toàn.
8. Yêu cầu người dùng đổi PIN ban đầu nếu chính sách quy định.
9. Thực hiện xác thực thử và kiểm tra trạng thái thu hồi.
10. Hướng dẫn bảo quản thẻ, sử dụng đầu đọc và báo mất.

Không nên gửi PIN ban đầu và thẻ qua cùng một kênh không được bảo vệ. Cần kiểm soát việc bàn giao, xác nhận người nhận và lưu dấu vết cấp phát.

## 19. Đổi PIN, mở khóa và khôi phục

PIN có thể bị quên hoặc bị khóa sau nhiều lần nhập sai. Cần phân biệt:
- **Đổi PIN:** người dùng biết PIN hiện tại và thay bằng PIN mới.
- **Mở khóa PIN:** khôi phục quyền sử dụng sau khi bộ đếm thử sai đạt giới hạn, thường cần mã hoặc quyền quản trị riêng.
- **Cấp lại thẻ:** phát hành credential mới khi thẻ hỏng, mất hoặc không thể khôi phục.
- **Thu hồi chứng chỉ:** làm cho chứng chỉ cũ không còn được chấp nhận theo chính sách.

Một quy trình khôi phục an toàn:
1. Xác minh danh tính người yêu cầu qua kênh được phê duyệt.
2. Kiểm tra trạng thái thẻ và tài khoản.
3. Xác định có dấu hiệu mất thẻ hoặc lộ PIN không.
4. Thu hồi chứng chỉ nếu credential có nguy cơ bị xâm phạm.
5. Mở khóa bằng quy trình quản trị được kiểm soát hoặc cấp thẻ mới.
6. Thiết lập PIN mới qua kênh an toàn.
7. Kiểm tra chứng chỉ, quyền và trạng thái hoạt động.
8. Thu hồi phiên và token cũ nếu cần.
9. Ghi audit và thông báo cho người dùng.

Không hướng dẫn người dùng thử mã mặc định, PUK đoán được hoặc quy trình bypass bộ đếm. Nếu tổ chức dùng mã mở khóa, mã này cần được quản lý như một bí mật có quyền cao.

## 20. Mất thẻ và nghi ngờ lộ PIN

Khi người dùng báo mất thẻ, tổ chức cần xử lý như sự cố credential. Chỉ khóa ứng dụng trên máy người dùng có thể không đủ nếu chứng chỉ vẫn còn hiệu lực và khóa riêng có thể được sử dụng từ thẻ bị mất.

Các bước:
- Ghi nhận thời điểm mất và phạm vi sử dụng.
- Xác định chứng chỉ, issuer, serial và tài khoản liên quan.
- Thu hồi chứng chỉ theo chính sách và cập nhật thông tin trạng thái.
- Vô hiệu hóa hoặc thu hồi phiên, token và quyền liên quan.
- Kiểm tra log xác thực sau thời điểm mất.
- Cấp thẻ và cặp khóa mới qua enrollment được xác minh.
- Không tái sử dụng khóa riêng cũ nếu có nguy cơ lộ.
- Hướng dẫn người dùng thiết lập PIN mới.
- Kiểm tra các hệ thống phụ thuộc vào chứng chỉ cũ.

Nếu chỉ nghi ngờ lộ PIN nhưng thẻ vẫn được kiểm soát, cần đánh giá liệu khóa có thể đã bị sử dụng trái phép hay không. Tùy thiết kế, có thể đổi PIN, thu hồi credential hoặc thực hiện cả hai.

## 21. Quản lý vòng đời chứng chỉ và phiên

Thẻ thông minh không thay thế quy trình quản lý vòng đời PKI. Chứng chỉ có thể hết hạn, bị thu hồi, sai mục đích hoặc gắn với tài khoản đã ngừng hoạt động.

Cần có chính sách cho:
- Gia hạn trước khi hết hạn.
- Cấp lại khi khóa hoặc thẻ thay đổi.
- Thu hồi khi mất thẻ, lộ khóa hoặc người dùng rời tổ chức.
- Cập nhật trust store và trạng thái thu hồi.
- Hết hạn hoặc thu hồi session ticket, token và phiên liên quan.
- Xử lý thẻ đã bị thay thế nhưng vẫn còn chứng chỉ cũ.
- Xác minh lại khi người dùng đổi vai trò hoặc thiết bị.

Một phiên được tạo khi chứng chỉ còn hợp lệ có thể tiếp tục tồn tại sau khi chứng chỉ bị thu hồi nếu hệ thống không chủ động xử lý. Dịch vụ cần xác định có kiểm tra lại trạng thái theo chu kỳ, trước hành động nhạy cảm hay khi nhận sự kiện thu hồi hay không.

## 22. Bảo vệ quyền riêng tư và dữ liệu PIN

PIN và dữ liệu xác thực cần được bảo vệ ở mọi giai đoạn:
- Không lưu PIN ở dạng rõ.
- Không đưa PIN vào log, telemetry, crash dump hoặc báo cáo lỗi.
- Không gửi PIN tới dịch vụ xác minh từ xa nếu kiến trúc không yêu cầu và không được đánh giá.
- Không hiển thị PIN trong thông báo hoặc nội dung clipboard.
- Hạn chế quyền truy cập vào dữ liệu chứng chỉ và định danh cá nhân.
- Chỉ chuyển tiếp thuộc tính chứng chỉ cần thiết.
- Bảo vệ log về issuer, serial và hoạt động xác thực.
- Xóa dữ liệu nhạy cảm khỏi bộ nhớ ứng dụng khi không còn cần thiết theo khả năng của nền tảng.

Ứng dụng nên tránh thu thập PIN để phân tích hành vi. Có thể đo số lần xác thực thành công, tỷ lệ lỗi PIN hoặc lỗi đầu đọc mà không ghi lại bí mật thực tế.

## 23. Kiểm thử trải nghiệm và bảo mật

Kiểm thử cần bao phủ cả hành vi người dùng và điều kiện mật mã.

| Tình huống | Kết quả mong đợi |
|---|---|
| Đưa thẻ hợp lệ vào đầu đọc | Thẻ được phát hiện và chứng chỉ được đọc |
| Thẻ có một chứng chỉ phù hợp | Chứng chỉ được chọn theo chính sách |
| Thẻ có nhiều chứng chỉ | Người dùng thấy lựa chọn rõ hoặc hệ thống lọc đúng |
| Nhập PIN đúng | Thẻ cho phép thao tác khóa theo chính sách |
| Nhập PIN sai | Không tạo chữ ký; bộ đếm sai được xử lý đúng |
| Nhập PIN sai đến giới hạn | PIN bị khóa theo cơ chế thẻ |
| Hủy prompt PIN | Không tạo phiên đã xác thực |
| Tháo thẻ trước khi ký | Thao tác dừng và có hướng dẫn |
| Tháo thẻ sau xác thực | Phiên xử lý theo chính sách đã định |
| Chứng chỉ hết hạn | Dịch vụ từ chối |
| Chứng chỉ bị thu hồi | Dịch vụ từ chối theo chính sách trạng thái |
| SAN hoặc EKU không phù hợp | Không chấp nhận chứng chỉ cho mục đích đó |
| Chữ ký challenge sai hoặc phát lại | Từ chối xác thực |
| Đầu đọc mất kết nối | Không tự gửi lại PIN hoặc coi là thành công |
| PIN verification được cache | Hết cache hoặc tháo thẻ làm mất trạng thái theo chính sách |
| Đổi người dùng trên cùng thiết bị | Không dùng nhầm trạng thái PIN hoặc phiên cũ |
| Mất thẻ | Credential cũ được thu hồi và phiên được xử lý |
| Khôi phục PIN | Chỉ thành công qua quy trình có thẩm quyền |
| Thiết bị không hỗ trợ secure PIN entry | Hệ thống áp dụng chính sách thiết bị phù hợp |
| Công nghệ hỗ trợ được dùng | Prompt và thao tác có thể truy cập, không làm yếu bảo mật |

Ngoài kiểm thử chức năng, cần thử các tình huống vận hành như thẻ bị hỏng, đầu đọc chập chờn, middleware lỗi, nhiều thẻ cùng lúc, thay đổi chứng chỉ và mất kết nối tới CA/OCSP.

## 24. Ví dụ một trải nghiệm xác thực rõ ràng

Giả sử người dùng truy cập một dịch vụ nội bộ yêu cầu mTLS và thẻ thông minh.

**Bước 1 — Thông báo mục đích**

Ứng dụng hiển thị: “Dịch vụ này yêu cầu thẻ xác thực của tổ chức. Hãy đưa thẻ vào đầu đọc.”

**Bước 2 — Nhận diện chứng chỉ**

Ứng dụng tìm chứng chỉ phù hợp với client authentication. Nếu có nhiều chứng chỉ, giao diện hiển thị tên tổ chức và tài khoản đã đăng ký.

**Bước 3 — Nhập PIN**

Ứng dụng hiển thị tên dịch vụ và yêu cầu PIN. Người dùng nhập PIN trên thiết bị nhập được hỗ trợ. Ứng dụng không lưu hoặc ghi log PIN.

**Bước 4 — Thực hiện bằng chứng mật mã**

Thẻ kiểm tra PIN và sử dụng khóa riêng để ký dữ liệu handshake. Khóa riêng không rời khỏi thẻ.

**Bước 5 — Xác minh phía máy chủ**

Máy chủ kiểm tra chứng chỉ, chữ ký, đường dẫn, thời hạn, trạng thái thu hồi, SAN, EKU và chính sách tài khoản.

**Bước 6 — Phản hồi**

Nếu thành công, ứng dụng hiển thị dịch vụ đã được xác thực và phiên được cấp. Nếu thất bại, thông báo nêu nguyên nhân có thể hành động, ví dụ chứng chỉ hết hạn hoặc PIN bị khóa.

**Bước 7 — Kết thúc phiên**

Khi người dùng đăng xuất hoặc thẻ bị thu hồi, hệ thống xử lý phiên, token và quyền theo chính sách. Người dùng được thông báo nếu cần tháo thẻ hoặc thực hiện thao tác khác.

## 25. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi việc đưa thẻ vào là đủ | Không có bằng chứng người dùng biết PIN | Yêu cầu PIN hoặc yếu tố kích hoạt theo profile |
| Coi chứng chỉ là bí mật | Người dùng có thể nhầm việc gửi tệp chứng chỉ với xác thực | Yêu cầu proof of possession bằng challenge |
| Gửi PIN tới backend | Tăng phạm vi lộ bí mật | Xác minh PIN trong bộ xác thực theo kiến trúc được đánh giá |
| Không giới hạn thử PIN | Tăng nguy cơ đoán PIN | Dùng retry counter và chính sách khóa |
| Tự động thử lại sau timeout | Có thể làm tăng bộ đếm sai | Phân biệt timeout với PIN bị từ chối |
| Yêu cầu PIN trước khi có ngữ cảnh | Người dùng dễ bị lừa nhập PIN | Hiển thị dịch vụ và mục đích trước prompt |
| Chọn chứng chỉ đầu tiên | Có thể dùng sai chứng chỉ | Lọc theo EKU, Key Usage, trust và danh tính |
| Cache PIN vô thời hạn | Người khác có thể dùng thẻ khi thiết bị bị bỏ quên | Giới hạn cache và hủy theo sự kiện |
| Không xử lý tháo thẻ | Trạng thái phiên không nhất quán | Định nghĩa rõ hành vi trước và sau xác thực |
| Thông báo lỗi quá chung | Người dùng không biết cách khắc phục | Phân loại lỗi và hướng dẫn hành động |
| Recovery yếu hơn xác thực chính | Kẻ tấn công bỏ qua thẻ và PIN | Xác minh danh tính và quản lý cấp lại an toàn |
| Không thu hồi khi mất thẻ | Credential bị mất vẫn được chấp nhận | Thu hồi chứng chỉ và xử lý phiên |
| Ghi PIN vào log | Lộ bí mật xác thực | Chỉ ghi trạng thái và mã lỗi |
| Giả định mọi đầu đọc đều an toàn | PIN có thể bị lộ trên thiết bị chủ | Đánh giá secure PIN entry và môi trường đầu cuối |

## 26. Checklist triển khai

Trước khi đưa xác thực bằng thẻ thông minh vào sử dụng, hãy kiểm tra:

- Thẻ lưu khóa riêng hay chỉ lưu dữ liệu chứng chỉ?
- Khóa riêng có được tạo và giữ trong chip không?
- PIN có thực sự cần thiết để kích hoạt thao tác khóa?
- PIN được kiểm tra ở đâu và có được bảo vệ trên đường nhập không?
- Có retry counter và quy trình khóa/mở khóa không?
- Có phân biệt PIN người dùng với mã quản trị hoặc mã mở khóa không?
- Ứng dụng có hiển thị rõ mục đích trước khi yêu cầu PIN không?
- Có lọc chứng chỉ theo trust, EKU, Key Usage và danh tính không?
- Có xử lý nhiều thẻ, nhiều đầu đọc và nhiều chứng chỉ không?
- Challenge có mới và gắn với đúng phiên không?
- Máy chủ có kiểm tra đầy đủ đường dẫn, thời hạn, thu hồi và chữ ký không?
- PIN cache có giới hạn và bị hủy theo chính sách không?
- Hủy, timeout, tháo thẻ và mất kết nối có hành vi rõ ràng không?
- Có thông báo lỗi có thể hành động và hỗ trợ tiếp cận không?
- Có quy trình enrollment, đổi PIN, mở khóa, mất thẻ và cấp lại không?
- Phiên và token có được xử lý khi chứng chỉ bị thu hồi không?
- Log có tránh lưu PIN và dữ liệu nhạy cảm không?
- Có kiểm thử thiết bị, đầu đọc, middleware và các tình huống người dùng thực tế không?

## 27. Tình huống luyện tập

**Tình huống 1: Chỉ đưa thẻ, không nhập PIN**

Một người dùng đưa thẻ vào đầu đọc. Ứng dụng đọc được chứng chỉ và tự động hoàn tất xác thực bằng khóa riêng mà không yêu cầu PIN hoặc yếu tố kích hoạt khác. Có thể gọi đây là MFA không?

Không thể kết luận là MFA. Thẻ cung cấp yếu tố sở hữu; nếu không có yếu tố tri thức hoặc yếu tố độc lập khác được yêu cầu, đây thường là xác thực một yếu tố.

**Tình huống 2: PIN sai nhưng ứng dụng vẫn gửi chữ ký**

Người dùng nhập PIN sai. Ứng dụng nhận lỗi nhưng vẫn tiếp tục dùng một chữ ký cache từ lần trước. Hành vi này có an toàn không?

Không. Chữ ký phải gắn với challenge mới và phiên hiện tại. Không được dùng lại bằng chứng cũ để bỏ qua điều kiện PIN của lần xác thực mới.

**Tình huống 3: Người dùng nhập sai PIN gần hết lượt**

Thẻ chỉ còn một lượt thử. Ứng dụng không hiển thị cảnh báo và tự động gửi lại PIN do timeout. Có vấn đề gì?

Ứng dụng không phân biệt lỗi truyền thông với PIN sai và có thể làm thẻ bị khóa. Cần tránh retry tự động khi chưa xác định kết quả, hiển thị số lượt còn lại nếu có thể và hướng dẫn người dùng kiểm tra trước khi thử.

**Tình huống 4: Thẻ có chứng chỉ ký tài liệu và chứng chỉ đăng nhập**

Ứng dụng chọn chứng chỉ đầu tiên trong thẻ, nhưng đó là chứng chỉ ký tài liệu không có mục đích client authentication. Kết quả có thể là gì?

Máy chủ có thể từ chối vì EKU hoặc Key Usage không phù hợp. Ứng dụng nên lọc chứng chỉ theo mục đích và chỉ hiển thị các lựa chọn hợp lệ.

**Tình huống 5: PIN được cache sau khi người dùng rời bàn**

Người dùng nhập PIN, sau đó rời bàn nhưng thẻ vẫn nằm trong đầu đọc và trạng thái PIN vẫn được mở. Người khác có thể tiếp tục dùng khóa. Cần kiểm soát nào?

Cần giới hạn thời gian cache, hủy trạng thái khi khóa phiên hoặc đăng xuất, và xem xét yêu cầu PIN lại cho thao tác nhạy cảm. Có thể kết hợp chính sách khóa thiết bị và tháo thẻ.

**Tình huống 6: Mất thẻ nhưng chỉ đổi mật khẩu**

Người dùng báo mất thẻ. Bộ phận hỗ trợ chỉ đổi mật khẩu tài khoản, không thu hồi chứng chỉ. Rủi ro còn lại là gì?

Thẻ bị mất vẫn có thể được dùng nếu người khác biết PIN hoặc có thể khai thác trạng thái PIN đã mở. Cần thu hồi chứng chỉ, xử lý phiên và token liên quan, điều tra sự kiện và cấp credential mới theo quy trình an toàn.

**Tình huống 7: PIN nhập trên bàn phím không được bảo vệ**

Một máy tính công cộng yêu cầu PIN thẻ thông minh qua bàn phím thông thường. Người dùng lo ngại keylogger. Có thể khẳng định khóa riêng không bị ảnh hưởng vì nó nằm trong chip không?

Không. Khóa riêng có thể không rời khỏi chip nhưng PIN vẫn có thể bị ghi lại trước khi tới thẻ. Cần đánh giá thiết bị đầu cuối và dùng secure PIN entry hoặc môi trường được quản lý khi yêu cầu bảo đảm cao.

**Tình huống 8: Người dùng hủy prompt PIN**

Người dùng nhấn Hủy khi prompt PIN xuất hiện. Ứng dụng vẫn tạo phiên đăng nhập ở trạng thái đã xác thực. Đây có phải hành vi đúng không?

Không. Hủy phải kết thúc giao dịch hiện tại và không cấp phiên đã xác thực. Nếu người dùng muốn tiếp tục, ứng dụng cần bắt đầu một challenge mới theo chính sách.

## 28. Quy trình ra quyết định

Khi thiết kế trải nghiệm xác thực bằng thẻ thông minh và PIN, hãy thực hiện theo trình tự:

1. **Xác định mục đích:** làm rõ thẻ được dùng để đăng nhập, xác thực client, ký hay phê duyệt giao dịch.
2. **Xác định bộ xác thực:** kiểm tra khóa riêng được lưu và bảo vệ thế nào, thẻ có yêu cầu PIN hay yếu tố kích hoạt khác không.
3. **Xác định mức MFA:** phân loại thẻ/khóa là yếu tố sở hữu và PIN là yếu tố tri thức; kiểm tra điều kiện tiêu chuẩn.
4. **Thiết kế luồng người dùng:** thông báo mục đích, phát hiện thẻ, chọn chứng chỉ, yêu cầu PIN và hiển thị kết quả.
5. **Bảo vệ PIN:** xác định nơi kiểm tra, secure PIN entry, retry counter, cache và xử lý khóa thẻ.
6. **Chọn chứng chỉ:** lọc theo trust, EKU, Key Usage, danh tính và thuật toán.
7. **Xác minh mật mã:** dùng challenge mới, kiểm tra chữ ký, đường dẫn, thời hạn, thu hồi và chính sách.
8. **Xử lý ngoại lệ:** định nghĩa hành vi khi hủy, timeout, tháo thẻ, lỗi đầu đọc, PIN sai hoặc chứng chỉ không hợp lệ.
9. **Quản lý vòng đời:** enrollment, đổi PIN, mở khóa, mất thẻ, thu hồi và cấp lại.
10. **Bảo vệ phiên:** quy định cache PIN, thời hạn phiên, xác thực lại và xử lý token khi credential bị thu hồi.
11. **Kiểm thử trải nghiệm:** thử với nhiều thẻ, đầu đọc, người dùng và nhu cầu tiếp cận; xác nhận không có đường bỏ qua MFA.
12. **Kiểm toán:** ghi trạng thái và lý do lỗi cần thiết mà không lưu PIN hoặc khóa riêng.

Thẻ thông minh cung cấp yếu tố sở hữu dựa trên khả năng sử dụng khóa riêng; PIN bổ sung yếu tố tri thức khi nó thực sự kiểm soát việc kích hoạt khóa. Một trải nghiệm an toàn cần kết hợp bảo vệ PIN, xác minh chứng chỉ, thông báo rõ ràng, xử lý lỗi có kiểm soát và quy trình khôi phục đáng tin cậy. Người dùng cần hiểu họ đang xác thực cho dịch vụ nào, đang dùng thẻ nào và phải làm gì khi thẻ hoặc PIN gặp sự cố.
