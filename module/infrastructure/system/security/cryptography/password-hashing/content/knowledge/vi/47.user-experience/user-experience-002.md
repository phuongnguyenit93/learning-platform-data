# Không ép quy tắc gây yếu

## Mục tiêu

Sau bài này, bạn có thể thiết kế chính sách mật khẩu dễ sử dụng mà vẫn bảo vệ tài khoản. Bạn sẽ nhận biết những quy tắc hình thức thường khiến người dùng chọn mật khẩu dễ đoán, biết cách đặt yêu cầu về độ dài và danh sách mật khẩu bị cấm, hỗ trợ password manager và passphrase, cũng như thiết kế luồng đăng ký, đổi và đặt lại mật khẩu rõ ràng.

Trong module SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING, trải nghiệm người dùng là một phần của bảo mật lưu trữ mật khẩu. Password hashing mạnh giúp chống dò đoán ngoại tuyến sau khi dữ liệu bị lộ; chính sách và giao diện hợp lý giúp người dùng chọn, nhập và bảo vệ mật khẩu tốt hơn, giảm hành vi né tránh hoặc lặp lại mật khẩu.

## 1. Vì sao quy tắc hình thức có thể làm mật khẩu yếu hơn?

Một chính sách mật khẩu thường gặp yêu cầu người dùng phải có chữ hoa, chữ thường, chữ số và ký tự đặc biệt, đồng thời đổi mật khẩu sau mỗi 30 hoặc 90 ngày. Những yêu cầu này trông có vẻ nghiêm ngặt, nhưng có thể khiến người dùng chọn mẫu dễ đoán hoặc lặp lại một quy tắc quen thuộc.

Ví dụ, khi một mật khẩu hết hạn, người dùng có thể đổi từ Summer2025! sang Summer2026!. Họ đã tuân thủ yêu cầu đổi mật khẩu và ký tự đặc biệt, nhưng mật khẩu mới có thể đoán được từ mật khẩu cũ. Người dùng khác có thể ghi mật khẩu ra giấy, lưu trong file không bảo vệ hoặc dùng chung một mẫu cho nhiều dịch vụ vì khó nhớ nhiều chuỗi phức tạp.

Một chính sách tốt tập trung vào khả năng chống đoán và bảo vệ luồng xác thực. Độ dài, tính khó đoán, kiểm tra mật khẩu phổ biến hoặc đã bị lộ, giới hạn thử đăng nhập, MFA và password hashing phù hợp tạo ra lớp bảo vệ thực chất. Quy tắc về thành phần ký tự và lịch đổi định kỳ không nên được dùng như thước đo duy nhất của độ mạnh.

| Quy tắc gây khó khăn | Hành vi người dùng có thể phát sinh | Cách thiết kế tốt hơn |
|---|---|---|
| Bắt buộc có chữ hoa, chữ thường, số và ký tự đặc biệt | Thêm ký tự theo mẫu dễ đoán như chữ cái đầu viết hoa và số ở cuối | Khuyến khích mật khẩu dài, khó đoán; kiểm tra danh sách mật khẩu phổ biến và bị lộ |
| Bắt buộc đổi mật khẩu theo lịch cố định | Thay một ký tự hoặc tăng số ở cuối chuỗi cũ | Chỉ yêu cầu đổi khi có dấu hiệu lộ, bị chiếm quyền hoặc có lý do rủi ro cụ thể |
| Giới hạn mật khẩu quá ngắn | Không thể dùng passphrase dài hoặc mật khẩu do password manager tạo | Hỗ trợ mật khẩu dài và đặt giới hạn trên đủ rộng |
| Cấm dán mật khẩu hoặc autofill | Người dùng phải gõ lại, dễ nhập sai và giảm khả năng dùng password manager | Hỗ trợ paste, autofill và password manager |
| Từ chối khoảng trắng hoặc ký tự Unicode không có lý do | Người dùng phải biến đổi passphrase thành chuỗi khó nhớ | Hỗ trợ các ký tự hợp lệ và xử lý nhất quán |
| Báo lỗi mơ hồ như “mật khẩu không hợp lệ” | Người dùng thử nhiều mẫu ngẫu nhiên hoặc bỏ cuộc | Giải thích rõ yêu cầu thực sự và cách sửa |

Các ví dụ trên không có nghĩa mọi quy tắc bổ sung đều vô ích trong mọi hệ thống. Tổ chức có thể có yêu cầu riêng theo mức rủi ro hoặc tiêu chuẩn áp dụng. Tuy nhiên, mỗi yêu cầu nên có căn cứ rõ ràng và được đánh giá tác động tới hành vi người dùng.

## 2. Ưu tiên độ dài và tính khó đoán

Mật khẩu dài thường tạo không gian phỏng đoán lớn hơn, đặc biệt khi người dùng chọn cụm từ dài, ngẫu nhiên hoặc được password manager sinh. Độ dài cũng giúp passphrase dễ nhớ hơn so với một chuỗi ngắn chứa nhiều ký tự đặc biệt.

Một passphrase có thể gồm nhiều từ không liên quan, chẳng hạn một chuỗi từ được chọn ngẫu nhiên. Cụm từ lấy từ câu nói nổi tiếng, lời bài hát, tên sản phẩm, ngày sinh hoặc thông tin cá nhân có thể dễ đoán hơn vẻ ngoài của nó. Không nên đánh giá độ mạnh chỉ bằng số từ hoặc số ký tự; cần xét khả năng đoán và việc mật khẩu có xuất hiện trong các danh sách đã biết hay không.

Khi thiết kế chính sách:

- Đặt độ dài tối thiểu phù hợp với phương thức xác thực và tiêu chuẩn mà tổ chức áp dụng.
- Cho phép mật khẩu dài; một giới hạn trên quá thấp có thể ngăn password manager tạo mật khẩu ngẫu nhiên.
- Không áp đặt quy tắc thành phần ký tự như điều kiện bắt buộc chung.
- Cho phép khoảng trắng và các ký tự mà hệ thống có thể xử lý an toàn, nhất quán.
- Không âm thầm cắt ngắn mật khẩu khi nhận request.
- Dùng danh sách chặn các mật khẩu phổ biến, dễ đoán hoặc đã xuất hiện trong dữ liệu rò rỉ.
- Không buộc người dùng thay đổi mật khẩu theo lịch cố định nếu không có bằng chứng về nguy cơ.

Một số tiêu chuẩn hiện hành đưa ra ngưỡng độ dài tối thiểu khác nhau tùy mật khẩu là yếu tố duy nhất hay được dùng cùng MFA. Vì vậy, hãy ghi rõ tiêu chuẩn và mô hình xác thực đang áp dụng trong chính sách. Nếu một hệ thống dùng mật khẩu làm yếu tố duy nhất, không được tùy tiện hạ ngưỡng chỉ để giảm số lần người dùng gặp lỗi. Khi chính sách thay đổi, đánh giá cả khả năng tương thích với tài khoản hiện tại và kế hoạch nâng cấp.

## 3. Chặn mật khẩu phổ biến và đã bị lộ

Một mật khẩu có đủ chữ hoa, chữ số và ký tự đặc biệt vẫn có thể phổ biến hoặc đã xuất hiện trong các vụ rò rỉ. Ví dụ, thêm một số và ký tự dấu chấm than vào một từ thông dụng không biến nó thành mật khẩu khó đoán.

Khi người dùng tạo hoặc đổi mật khẩu, hệ thống nên kiểm tra mật khẩu với danh sách chặn phù hợp. Danh sách có thể bao gồm:

- Mật khẩu phổ biến và các biến thể rất dễ đoán.
- Mật khẩu đã xuất hiện trong các bộ dữ liệu credential bị lộ mà tổ chức có thể kiểm tra hợp pháp.
- Tên dịch vụ, tên công ty, tên đăng nhập hoặc các biến thể trực tiếp gắn với tài khoản.
- Các mẫu mặc định hoặc mật khẩu khởi tạo thường bị bỏ quên.

Việc kiểm tra phải diễn ra ở phía máy chủ. Kiểm tra chỉ ở trình duyệt có thể bị bỏ qua bằng cách gọi API trực tiếp. Máy chủ cần áp dụng cùng chính sách cho đăng ký, đổi mật khẩu, reset và các luồng quản trị có đặt mật khẩu.

Nếu mật khẩu bị từ chối, giải thích lý do ở mức đủ giúp người dùng hành động, ví dụ: “Mật khẩu này quá phổ biến hoặc đã xuất hiện trong dữ liệu rò rỉ. Hãy chọn một cụm từ dài khác hoặc tạo mật khẩu mới bằng trình quản lý mật khẩu.” Không hiển thị danh sách nguồn rò rỉ, không xác nhận một địa chỉ email cụ thể có trong một bộ dữ liệu bị lộ và không ghi lại mật khẩu người dùng vừa nhập.

Nếu kiểm tra bằng dịch vụ bên ngoài, đánh giá cách gửi dữ liệu, quyền riêng tư, khả năng lưu trữ và điều khoản xử lý. Có thể dùng cơ chế tra cứu bảo vệ quyền riêng tư hoặc danh sách cục bộ được cập nhật theo quy trình. Không gửi mật khẩu rõ qua một API bên thứ ba chỉ để kiểm tra độ phổ biến.

## 4. Hỗ trợ password manager và passphrase

Password manager giúp tạo và lưu mật khẩu riêng cho từng dịch vụ. Việc cấm dán hoặc ngăn autofill có thể làm người dùng quay lại mật khẩu ngắn, lặp lại hoặc ghi ở nơi không an toàn.

Giao diện nên:

- Cho phép dán mật khẩu từ clipboard.
- Hỗ trợ autofill và các thuộc tính autocomplete phù hợp cho trình duyệt.
- Không chặn thao tác của password manager bằng JavaScript hoặc sự kiện bàn phím tùy biến.
- Cho phép người dùng dùng passphrase có khoảng trắng.
- Hiển thị tùy chọn xem/ẩn mật khẩu để người dùng kiểm tra lỗi gõ.
- Dùng nhãn và thông báo rõ ràng cho trường mật khẩu hiện tại, mật khẩu mới và xác nhận mật khẩu.
- Tránh xóa nội dung đã nhập khi có lỗi ở trường khác trong biểu mẫu.

Ví dụ HTML minh họa cho các trường đăng ký:

~~~html
<label for="new-password">Mật khẩu</label>
<input
  id="new-password"
  name="new-password"
  type="password"
  autocomplete="new-password"
  required
/>

<label for="confirm-password">Nhập lại mật khẩu</label>
<input
  id="confirm-password"
  name="confirm-password"
  type="password"
  autocomplete="new-password"
  required
/>
~~~

Đây là ví dụ giao diện; máy chủ vẫn phải xác minh chính sách. Trường xác nhận mật khẩu giúp phát hiện lỗi gõ nhưng có thể gây khó khăn khi password manager tự điền. Nếu dùng trường xác nhận, hãy kiểm tra khả năng tương thích trên trình duyệt và thiết bị mục tiêu. Không yêu cầu người dùng gõ mật khẩu hai lần nếu thiết kế sản phẩm có cách xác nhận khác đáng tin cậy và dễ sử dụng hơn.

Tùy chọn hiện mật khẩu phải có nhãn truy cập được bằng trình đọc màn hình, trạng thái rõ ràng và không tự bật khi tải trang. Khi người dùng ẩn lại, trường vẫn giữ giá trị. Không gửi nội dung mật khẩu vào analytics, công cụ ghi phiên thao tác, log frontend hoặc báo cáo lỗi.

## 5. Xử lý độ dài, Unicode và khoảng trắng nhất quán

Một lỗi phổ biến là trình duyệt đếm số ký tự theo một cách trong khi máy chủ đếm theo số byte. Với tiếng Việt có dấu và các ngôn ngữ khác, một ký tự nhìn thấy có thể được biểu diễn bằng nhiều code point hoặc nhiều byte UTF-8. Nếu hai phía áp dụng cách đếm khác nhau, người dùng có thể thấy mật khẩu hợp lệ ở giao diện nhưng bị từ chối khi gửi.

Hệ thống cần định nghĩa rõ cách đo độ dài và áp dụng nhất quán. Nếu hỗ trợ Unicode, nên chuẩn hóa chuỗi theo NFC trước khi tạo hash và xác minh, đồng thời dùng cùng quy tắc ở mọi luồng. Không chuẩn hóa mật khẩu ở một bước nhưng lại bỏ qua ở bước khác. Mọi thay đổi cách chuẩn hóa cần được xem như thay đổi tương thích vì nó có thể khiến người dùng không xác minh được mật khẩu đã lưu.

Một số nguyên tắc triển khai:

- Hỗ trợ các ký tự mà hệ thống và thư viện có thể xử lý an toàn.
- Xử lý khoảng trắng đầu/cuối theo một quy tắc rõ ràng; không tự ý trim mật khẩu nếu việc đó làm thay đổi đầu vào người dùng chọn.
- Không chuyển chữ hoa thành chữ thường hoặc thay thế ký tự đặc biệt.
- Xác định đơn vị đếm độ dài và dùng nhất quán giữa frontend, API và backend.
- Cho phép mật khẩu dài đủ để password manager hoạt động; giới hạn trên phải được công bố và kiểm thử.
- Nếu có giới hạn byte vì bảo vệ tài nguyên, thông báo rõ và từ chối toàn bộ đầu vào vượt giới hạn; không cắt chuỗi một cách im lặng.

Không để độ dài cực lớn khiến API tiêu tốn tài nguyên không kiểm soát. Đặt giới hạn hợp lý, kiểm tra sớm trước khi gọi password hashing tốn CPU/bộ nhớ, và bảo đảm giới hạn đủ rộng cho nhu cầu thực tế. Việc giới hạn phải nhất quán với thư viện, định dạng lưu trữ và chính sách xác thực.

## 6. Thiết kế thông báo lỗi hữu ích

Thông báo lỗi nên nói rõ người dùng cần làm gì tiếp theo. Tránh thông báo kỹ thuật, mã nội bộ hoặc quy tắc bí mật không cần thiết.

| Tình huống | Thông báo nên dùng | Tránh dùng |
|---|---|---|
| Mật khẩu quá ngắn | “Hãy dùng mật khẩu dài hơn theo yêu cầu hiển thị.” | “Invalid password format.” |
| Mật khẩu nằm trong danh sách chặn | “Mật khẩu này quá phổ biến hoặc đã bị lộ. Hãy chọn mật khẩu khác.” | Hiển thị nguồn rò rỉ hoặc mật khẩu tương tự trong danh sách |
| Hai trường không khớp | “Hai mật khẩu chưa khớp. Hãy kiểm tra lại.” | Xóa cả hai trường mà không giải thích |
| Mật khẩu mới trùng mật khẩu hiện tại | “Hãy chọn mật khẩu mới khác mật khẩu hiện tại.” | Tiết lộ chi tiết trạng thái tài khoản cho người chưa xác thực |
| Đăng nhập thất bại | “Thông tin đăng nhập không chính xác hoặc không thể xác minh lúc này.” | Nói rõ tài khoản có tồn tại hay không trước khi xác thực |
| Yêu cầu reset bị giới hạn | “Nếu tài khoản phù hợp, hướng dẫn đặt lại sẽ được gửi. Vui lòng thử lại sau.” | Xác nhận email có đăng ký hay không |

Thông báo đăng nhập cần cân bằng giữa khả năng hỗ trợ và chống dò tài khoản. Nếu hệ thống trả “không tồn tại tài khoản” cho một email và “sai mật khẩu” cho email khác, kẻ tấn công có thể dùng giao diện để thu thập danh sách tài khoản. Dùng thông báo tổng quát cho các trạng thái mà người chưa xác thực không được phép phân biệt.

Thông báo về chính sách mật khẩu có thể cụ thể hơn sau khi người dùng đã vào luồng đăng ký hoặc reset. Hiển thị yêu cầu trước khi gửi form, đánh dấu trường lỗi và giữ lại các trường không nhạy cảm để giảm thao tác lặp lại. Không bao giờ đưa giá trị mật khẩu vào thông báo lỗi hoặc URL.

## 7. Đổi mật khẩu khi có lý do rõ ràng

Đổi mật khẩu định kỳ không dựa trên dấu hiệu rủi ro có thể khiến người dùng chỉ thay đổi nhỏ, tạo ra chuỗi mật khẩu dễ đoán qua thời gian. Nên yêu cầu đổi khi có lý do cụ thể như:

- Có bằng chứng hoặc nghi ngờ đáng tin cậy rằng mật khẩu bị lộ.
- Tài khoản có dấu hiệu bị chiếm quyền.
- Người dùng yêu cầu đổi mật khẩu.
- Mật khẩu khởi tạo hoặc mật khẩu tạm thời cần được thay bằng bí mật do người dùng kiểm soát.
- Có thay đổi trong đánh giá rủi ro hoặc yêu cầu tuân thủ được phê duyệt.

Trong luồng đổi mật khẩu khi người dùng đã đăng nhập, yêu cầu xác minh phù hợp với mức rủi ro, chẳng hạn mật khẩu hiện tại hoặc step-up MFA. Sau khi đổi thành công, tạo hash mới với salt mới và chính sách hiện tại. Cập nhật credential theo transaction hoặc thao tác có điều kiện để tránh ghi đè thay đổi đồng thời.

Quyết định giữ hay thu hồi các phiên hiện tại cần được định nghĩa rõ. Nếu đổi mật khẩu do nghi ngờ tài khoản bị chiếm quyền, thu hồi các phiên và refresh token khác là biện pháp quan trọng. Nếu người dùng chỉ chủ động thay đổi mật khẩu trong điều kiện bình thường, sản phẩm có thể thông báo về các phiên còn hiệu lực hoặc yêu cầu đăng nhập lại theo chính sách rủi ro. Ghi nhận sự kiện đổi mật khẩu và kết quả thu hồi phiên nhưng không ghi mật khẩu cũ hoặc mới.

## 8. Thiết kế luồng đặt lại mật khẩu an toàn và dễ hiểu

Luồng reset thường là mục tiêu hấp dẫn vì có thể cho phép thay mật khẩu mà không cần biết mật khẩu hiện tại. Giao diện đơn giản cần đi kèm kiểm soát bảo mật ở backend.

Một luồng hợp lý gồm:

1. Người dùng nhập địa chỉ hoặc định danh tài khoản cần khôi phục.
2. Máy chủ trả thông báo không tiết lộ tài khoản có tồn tại hay không.
3. Nếu tài khoản phù hợp, hệ thống gửi liên kết hoặc mã khôi phục dùng một lần qua kênh đã xác minh.
4. Token reset có thời hạn, có entropy đủ cao, được lưu dưới dạng an toàn và chỉ dùng một lần.
5. Trang reset cho phép tạo mật khẩu mới theo cùng chính sách đang áp dụng.
6. Sau khi thành công, token reset bị vô hiệu hóa, mật khẩu được hash bằng chính sách hiện tại và sự kiện được ghi nhận.
7. Hệ thống thông báo cho người dùng và áp dụng chính sách thu hồi phiên phù hợp.

Không yêu cầu người dùng trả lời câu hỏi bảo mật dựa trên thông tin cá nhân dễ tìm hoặc dễ đoán. Không gửi mật khẩu mới qua email hoặc tin nhắn. Không tự động đăng nhập người dùng sau reset nếu điều đó làm suy yếu quy trình xác minh; nếu có phiên mới, phải tạo theo luồng xác thực đã được kiểm soát.

Thông báo reset cần rõ ràng: liên kết hết hạn lúc nào, phải làm gì nếu không yêu cầu reset và cách liên hệ hỗ trợ. Không đưa token reset vào analytics hoặc log truy cập. Cấu hình referrer policy và các biện pháp phù hợp để token không bị chuyển tiếp sang bên thứ ba qua URL hoặc tài nguyên nhúng.

## 9. Kết hợp chính sách với password hashing và bảo vệ đăng nhập

Trải nghiệm người dùng tốt không thay thế các biện pháp ở backend. Sau khi mật khẩu được chọn, máy chủ phải tạo hash bằng thuật toán password hashing được phê duyệt, dùng salt riêng và tham số đã benchmark. Khi xác minh, dùng API verify của thư viện phù hợp; không tự so sánh chuỗi hash và không dùng SHA-256 đơn lẻ để lưu mật khẩu.

Khi người dùng nhập sai, hệ thống cần rate limit và giám sát để hạn chế brute force, password spraying và credential stuffing. Cân nhắc giới hạn theo tài khoản, nguồn, thiết bị và tín hiệu rủi ro, nhưng tránh khóa tài khoản cứng quá dễ bị lợi dụng để gây từ chối dịch vụ. MFA giúp giảm tác động khi mật khẩu bị lộ hoặc bị tái sử dụng.

Khi người dùng tạo mật khẩu mới, có thể kiểm tra xem hash cũ có cần nâng cấp hay không sau lần xác minh thành công. Rehash chỉ thực hiện khi mật khẩu vừa nhập đã được xác minh; cập nhật hash và metadata chính sách cùng nhau. Nếu rehash thất bại, xử lý theo chính sách lỗi và không làm mất hash hiện tại.

Giao diện cũng cần tránh thu thập bí mật. Không gửi mật khẩu vào log, telemetry, crash report, analytics, session replay hoặc thông tin debug. Kiểm tra cả ứng dụng di động, trang web, SDK và hệ thống hỗ trợ khách hàng vì dữ liệu có thể bị ghi ở nhiều lớp.

## 10. Ví dụ luồng đăng ký

Một luồng đăng ký thân thiện có thể hiển thị yêu cầu ngắn gọn trước khi người dùng nhập mật khẩu:

~~~text
Tạo mật khẩu

Dùng mật khẩu dài và khó đoán. Bạn có thể dùng một cụm từ hoặc
tạo mật khẩu bằng trình quản lý mật khẩu.

- Dùng ít nhất [ngưỡng theo chính sách] ký tự.
- Có thể dùng khoảng trắng.
- Không dùng mật khẩu phổ biến hoặc đã bị lộ.
- Bạn có thể dán mật khẩu hoặc dùng tính năng tự điền.

[Mật khẩu ____________________] [Hiện]
[                                      ]
[Thanh đánh giá tùy chọn              ]

[ Tạo tài khoản ]
~~~

Thanh đánh giá chỉ là gợi ý, không phải bằng chứng mật khẩu chống được mọi kiểu tấn công. Tránh các thang điểm đơn giản chỉ đếm chữ hoa, số và ký tự đặc biệt. Nếu dùng strength estimator, chọn công cụ có hiểu biết về từ điển, mẫu phổ biến và chuỗi dễ đoán; không gửi mật khẩu đến dịch vụ bên ngoài không được phê duyệt.

Khi form được gửi, backend kiểm tra độ dài, danh sách chặn, quy tắc chuẩn hóa và giới hạn đầu vào; sau đó tạo hash theo policy hiện tại. Nếu không đạt, trả về lỗi có thể hành động được mà không ghi giá trị mật khẩu vào log. Nếu đạt, lưu hash và metadata trong cùng transaction, rồi tạo tài khoản theo luồng thông thường.

## 11. Ví dụ kiểm tra phía máy chủ

Pseudocode dưới đây minh họa thứ tự xử lý. Các hàm cần được thay bằng API thực tế của ứng dụng và thư viện đã được phê duyệt.

~~~python
def register_password(account_id, password):
    if not password_length_is_allowed(password):
        return validation_error("password_length")

    if password_is_blocklisted(password, account_context=account_id):
        return validation_error("password_too_common_or_compromised")

    # The hasher generates a unique cryptographic salt.
    encoded_hash = password_hasher.hash(
        password,
        policy=CURRENT_PASSWORD_POLICY,
    )

    credential_store.create(
        account_id=account_id,
        password_hash=encoded_hash,
        hash_policy=CURRENT_PASSWORD_POLICY.id,
    )

    return success()
~~~

Điểm cần lưu ý:

- password_length_is_allowed phải dùng cách đếm và chuẩn hóa đã thống nhất.
- password_is_blocklisted chạy ở server và không ghi mật khẩu vào log.
- password_hasher.hash dùng thư viện password hashing chuyên dụng, salt riêng và tham số của policy.
- credential_store.create lưu hash và mã chính sách một cách nguyên tử.
- Các lỗi kỹ thuật được ghi nhận bằng mã lỗi đã chuẩn hóa; không ghi request body hoặc password.

Pseudocode này không thể thay thế kiểm thử bảo mật. Cần kiểm tra các trường hợp Unicode, khoảng trắng, mật khẩu dài, paste/autofill, blocklist, rate limit và lỗi lưu trữ trong môi trường tương thích với production.

## 12. Kiểm thử trải nghiệm và khả năng tiếp cận

Chính sách có thể an toàn về mặt kỹ thuật nhưng vẫn thất bại nếu người dùng không thể hoàn thành luồng. Kiểm thử nên có người dùng và thiết bị đại diện, gồm trình duyệt desktop, trình duyệt di động, trình đọc màn hình, bàn phím, password manager phổ biến và các ngôn ngữ được hỗ trợ.

| Hạng mục | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| Độ dài | Nhập mật khẩu ở ngưỡng tối thiểu, tối đa và ngay ngoài giới hạn | Thông báo chính xác, không cắt ngắn |
| Passphrase | Nhập nhiều từ có khoảng trắng | Được xử lý nhất quán |
| Unicode | Nhập tiếng Việt có dấu và ký tự ngoài ASCII | Frontend và backend đưa ra cùng kết quả |
| Password manager | Tạo, tự điền và lưu mật khẩu | Không bị chặn hoặc làm sai giá trị |
| Paste | Dán mật khẩu dài | Hoạt động bình thường |
| Hiện/ẩn | Bật tắt chế độ xem mật khẩu bằng chuột và bàn phím | Có nhãn truy cập được, không mất giá trị |
| Blocklist | Nhập mật khẩu phổ biến hoặc bị lộ trong môi trường test | Bị từ chối với hướng dẫn rõ |
| Reset | Dùng token hết hạn hoặc đã sử dụng | Bị từ chối an toàn, có hướng dẫn yêu cầu liên kết mới |
| Rate limit | Thử nhiều lần trong môi trường test | Có kiểm soát mà không khóa hàng loạt người dùng hợp lệ |
| Telemetry | Kiểm tra log, analytics và crash report | Không có mật khẩu hoặc token |

Kiểm tra nội dung thông báo bằng ngôn ngữ dễ hiểu, không phụ thuộc màu sắc để thể hiện lỗi, có liên kết nhãn với trường nhập và đưa focus tới lỗi đầu tiên khi cần. Không tự động xóa toàn bộ form sau một lỗi xác thực. Trên thiết bị di động, kiểm tra bàn phím phù hợp, khả năng paste và việc password manager có thể nhận diện đúng trường.

## 13. Tình huống thực hành: bỏ quy tắc ký tự và đổi định kỳ

Một dịch vụ đang áp dụng các quy tắc sau: tối thiểu 8 ký tự, bắt buộc chữ hoa, chữ thường, số và ký tự đặc biệt; người dùng phải đổi mật khẩu mỗi 60 ngày; không cho phép paste. Bộ phận hỗ trợ nhận thấy nhiều người dùng chỉ đổi số cuối khi mật khẩu hết hạn và thường xuyên yêu cầu reset.

Khi đánh giá, hãy trả lời:

1. Quy tắc nào tạo thêm thao tác nhưng không chứng minh được khả năng chống đoán?
2. Những hành vi nào cho thấy người dùng đang né chính sách?
3. Có thể thay yêu cầu thành độ dài tối thiểu phù hợp, giới hạn trên đủ rộng và kiểm tra blocklist như thế nào?
4. Làm thế nào để cho phép password manager, paste và passphrase mà vẫn bảo vệ API?
5. Những tín hiệu nào sẽ kích hoạt yêu cầu đổi mật khẩu ngoài lịch định kỳ?
6. Cần kiểm thử những gì trước khi bỏ quy tắc cũ để bảo đảm các tài khoản hiện tại vẫn đăng nhập được?

Một kế hoạch cải tiến có thể gồm: bỏ yêu cầu thành phần ký tự bắt buộc; ngừng đổi định kỳ nếu không có dấu hiệu lộ; tăng giới hạn độ dài theo tiêu chuẩn đang áp dụng; bật paste và autofill; triển khai blocklist phía máy chủ; kiểm tra Unicode và cách đếm độ dài; thêm rate limit và MFA theo rủi ro; truyền thông cho người dùng về passphrase và password manager.

Sau khi phát hành, theo dõi tỷ lệ đăng ký thành công, lỗi xác thực do chính sách, số lần reset hỗ trợ, tỷ lệ mật khẩu bị blocklist từ chối và các chỉ số tấn công đăng nhập. Đánh giá cả phản hồi người dùng và tín hiệu bảo mật. Nếu số lần reset giảm nhưng credential stuffing tăng, cần xem lại blocklist, MFA, rate limit và các nguồn rủi ro khác thay vì khôi phục máy móc các quy tắc thành phần cũ.

## 14. Checklist chính sách mật khẩu thân thiện

- [ ] Chính sách ưu tiên độ dài và tính khó đoán.
- [ ] Không bắt buộc quy tắc thành phần ký tự chung nếu không có căn cứ cụ thể.
- [ ] Không yêu cầu đổi mật khẩu định kỳ nếu không có dấu hiệu lộ hoặc lý do rủi ro.
- [ ] Có danh sách chặn mật khẩu phổ biến, dễ đoán và đã bị lộ.
- [ ] Cho phép passphrase, khoảng trắng, paste, autofill và password manager.
- [ ] Hỗ trợ mật khẩu dài và không cắt ngắn đầu vào âm thầm.
- [ ] Quy tắc Unicode, chuẩn hóa và đếm độ dài nhất quán ở frontend và backend.
- [ ] Thông báo lỗi rõ ràng, không tiết lộ trạng thái tài khoản hoặc bí mật.
- [ ] Luồng đổi và reset mật khẩu có xác minh, token dùng một lần và xử lý phiên phù hợp.
- [ ] Backend tạo hash bằng thuật toán, salt và tham số được phê duyệt.
- [ ] Log, analytics và telemetry không thu thập mật khẩu hoặc token.
- [ ] Có kiểm thử khả năng tiếp cận, password manager, thiết bị di động và hành vi thực tế.

Một chính sách mật khẩu tốt giúp người dùng tạo và quản lý bí mật riêng cho từng dịch vụ, đồng thời giữ các kiểm soát mạnh ở backend. Khi bỏ những quy tắc hình thức không cần thiết, hỗ trợ passphrase và password manager, kiểm tra mật khẩu đã bị lộ, giới hạn thử đăng nhập và dùng password hashing phù hợp, hệ thống có thể giảm hành vi né tránh mà vẫn duy trì khả năng chống dò đoán ngoại tuyến.
