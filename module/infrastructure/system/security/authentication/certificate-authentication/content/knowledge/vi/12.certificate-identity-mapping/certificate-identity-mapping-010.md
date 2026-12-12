# Xử lý thay chủ sở hữu, tài khoản bị khóa và danh tính không còn hợp lệ

Chứng chỉ số có thể còn trong thời hạn và có chữ ký CA hợp lệ trong khi danh tính mà nó đại diện đã thay đổi. Người dùng có thể rời tổ chức, tài khoản bị khóa, thiết bị được chuyển cho người khác, tên miền đổi chủ sở hữu hoặc một dịch vụ được bàn giao cho nhóm vận hành mới. Nếu hệ thống chỉ kiểm tra chứng chỉ mà không xem xét trạng thái hiện tại của chủ thể và quyền đại diện, chứng chỉ cũ có thể tiếp tục ánh xạ đến một tài khoản hoặc workload không còn được phép sử dụng.

Vì vậy, ánh xạ danh tính cần được quản lý cùng vòng đời của người dùng, thiết bị, máy chủ và dịch vụ. Khi quyền sở hữu hoặc trạng thái thay đổi, tổ chức phải quyết định liệu principal cũ còn hợp lệ, chứng chỉ có cần thu hồi hoặc thay thế, các phiên đang hoạt động có phải kết thúc và quy trình khôi phục nào được phép. Bài học này trình bày các nguyên tắc an toàn thông tin chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, bạn có thể:

- Phân biệt trạng thái chứng chỉ với trạng thái hiện tại của principal.
- Xử lý việc người dùng rời tổ chức, tài khoản bị khóa hoặc quyền sử dụng bị thu hồi.
- Đánh giá việc chuyển giao quyền sở hữu thiết bị, tên miền, máy chủ và dịch vụ.
- Ngăn danh tính cũ hoặc thuộc tính được tái sử dụng ánh xạ nhầm sang principal khác.
- Phối hợp vô hiệu hóa principal, thu hồi chứng chỉ, thay khóa và kết thúc phiên.
- Thiết kế quy trình khôi phục, tái kích hoạt và kiểm toán thay đổi danh tính.

## 1. Chứng chỉ hợp lệ không đảm bảo chủ thể còn được phép truy cập

Chứng chỉ phản ánh thông tin và quyết định cấp phát tại một thời điểm. Sau khi phát hành, trạng thái thực tế của chủ thể có thể thay đổi mà chứng chỉ không tự cập nhật. Ví dụ:

- Một nhân viên đã rời tổ chức nhưng chứng chỉ người dùng chưa hết hạn.
- Tài khoản bị khóa sau một cảnh báo bảo mật, nhưng chứng chỉ vẫn có chữ ký CA hợp lệ.
- Một thiết bị bị mất hoặc chuyển cho người khác trong khi chứng chỉ cũ vẫn nằm trong kho khóa.
- Tên miền được chuyển nhượng nhưng chứng chỉ cũ vẫn chứa DNS SAN của tên miền đó.
- Một dịch vụ được bàn giao cho nhóm khác nhưng chứng chỉ vẫn ánh xạ đến principal hoặc quyền của nhóm cũ.

Do đó, cần kiểm tra riêng ít nhất bốn khía cạnh:

1. **Trạng thái chứng chỉ:** còn hiệu lực, chưa bị thu hồi và đáp ứng mục đích sử dụng không?
2. **Trạng thái principal:** tài khoản, thiết bị hoặc workload còn tồn tại và được phép xác thực không?
3. **Quyền sở hữu/đại diện:** người yêu cầu hoặc chủ thể hiện tại còn quyền sử dụng định danh đó không?
4. **Trạng thái phiên:** phiên hoặc thông tin xác thực đã được thiết lập trước khi trạng thái thay đổi có còn được phép tiếp tục không?

Chỉ khi các kiểm tra cần thiết đều đạt, hệ thống mới nên chấp nhận principal cho hoạt động hiện tại.

## 2. Phân biệt trạng thái chứng chỉ và trạng thái principal

Chứng chỉ và principal có vòng đời riêng, dù chúng được liên kết trong quy tắc ánh xạ.

| Trạng thái | Ví dụ | Ý nghĩa đối với xác thực |
|---|---|---|
| Chứng chỉ còn hạn, principal hoạt động | Người dùng vẫn thuộc tổ chức và chứng chỉ chưa bị thu hồi | Có thể tiếp tục nếu mọi kiểm tra khác đạt |
| Chứng chỉ còn hạn, principal bị khóa | Tài khoản bị khóa nhưng chứng chỉ chưa hết hạn | Từ chối theo chính sách principal; cân nhắc thu hồi chứng chỉ |
| Chứng chỉ bị thu hồi, principal vẫn hoạt động | Khóa cũ bị nghi ngờ lộ và đang được thay thế | Từ chối chứng chỉ cũ; principal có thể dùng chứng chỉ mới sau xác minh |
| Chứng chỉ còn hạn, quyền sở hữu thay đổi | Thiết bị hoặc tên miền được chuyển giao | Không tự động giữ ánh xạ cũ; cần xác minh chủ sở hữu mới và xử lý chứng chỉ |
| Principal đã xóa, chứng chỉ còn hạn | Tài khoản hoặc workload đã ngừng hoạt động | Từ chối; không tự tạo lại principal từ chứng chỉ cũ |
| Chứng chỉ hết hạn, principal hoạt động | Người dùng vẫn làm việc nhưng chứng chỉ chưa gia hạn | Yêu cầu cấp hoặc gia hạn theo quy trình; không bỏ qua thời hạn |

Không nên dùng một trạng thái duy nhất như “active” để biểu diễn cả chứng chỉ, tài khoản và quyền sở hữu. Mỗi thực thể cần trạng thái và lịch sử riêng, sau đó chính sách xác thực kết hợp chúng.

## 3. Khi người dùng rời tổ chức hoặc thay đổi vai trò

Khi một người dùng rời tổ chức, chuyển đơn vị hoặc không còn được phép truy cập, tổ chức cần cập nhật principal và các chứng chỉ liên quan. Chỉ khóa tài khoản ở một hệ thống có thể chưa đủ nếu cùng chứng chỉ còn được chấp nhận ở nhiều dịch vụ hoặc miền quản trị.

### Quy trình khi người dùng rời tổ chức

1. Nhận sự kiện rời tổ chức từ nguồn quản lý nhân sự hoặc quy trình có thẩm quyền.
2. Xác định principal nội bộ, chứng chỉ đang gắn với principal và các hệ thống chấp nhận chúng.
3. Vô hiệu hóa hoặc khóa principal theo thời điểm chính sách yêu cầu.
4. Thu hồi chứng chỉ còn hiệu lực nếu người dùng không còn quyền sử dụng; cập nhật CRL/OCSP hoặc cơ chế trạng thái tương ứng.
5. Kết thúc hoặc đánh giá lại các phiên đang hoạt động, token và thông tin xác thực dẫn xuất.
6. Thu hồi quyền truy cập vào kho khóa, thiết bị hoặc phương tiện xác thực thuộc tổ chức.
7. Lưu bằng chứng về nguồn sự kiện, người thực hiện, thời điểm và kết quả.

Nếu người dùng chuyển vai trò nhưng vẫn thuộc tổ chức, không phải lúc nào cũng cần thu hồi mọi chứng chỉ. Cần đánh giá mục đích, định danh và quyền gắn với chứng chỉ. Nếu chứng chỉ chỉ xác thực danh tính ổn định, principal có thể giữ nguyên nhưng phân quyền phải được cập nhật. Nếu chứng chỉ chứa thuộc tính vai trò hoặc quyền đại diện đã thay đổi, cần cấp lại hoặc thu hồi theo chính sách.

### Tài khoản bị khóa tạm thời

Tài khoản có thể bị khóa do nhiều lần xác thực thất bại, nghi ngờ bị chiếm quyền hoặc yêu cầu điều tra. Trong thời gian khóa, hệ thống không nên tiếp tục chấp nhận chứng chỉ chỉ vì nó còn hạn. Chính sách cần xác định:

- Khóa có hiệu lực ngay hay theo thời điểm được chỉ định.
- Chứng chỉ có cần thu hồi hay chỉ cần chặn principal tạm thời.
- Các phiên đã xác thực có bị kết thúc không.
- Những hệ thống phụ thuộc có thể nhận thông tin khóa bằng cách nào.
- Ai có quyền mở khóa và bằng chứng nào cần có.

Việc khóa tài khoản và thu hồi chứng chỉ có mục đích khác nhau. Khóa principal có thể ngăn truy cập trong một miền ứng dụng; thu hồi giúp các relying party kiểm tra trạng thái chứng chỉ trên phạm vi PKI. Tùy mức độ sự cố, có thể cần cả hai.

## 4. Khi quyền sở hữu thiết bị thay đổi

Chứng chỉ thiết bị thường đại diện cho một tài sản hoặc thiết bị đã đăng ký. Khi thiết bị bị mất, bán, thanh lý, sửa chữa, tái cấp phát hoặc chuyển cho người dùng khác, cần xác định danh tính thiết bị và danh tính người sử dụng có được giữ nguyên hay không.

### Chuyển thiết bị cho người dùng khác

Nếu thiết bị được chuyển giao nội bộ, không nên mặc định chứng chỉ cũ có thể tiếp tục dùng mà không thay đổi. Quy trình cần:

- Xác minh quyết định chuyển giao và người nhận mới.
- Kiểm tra thiết bị có được làm sạch, tái cấu hình và đăng ký lại theo chính sách không.
- Xác định chứng chỉ đại diện cho chính thiết bị hay gắn với người dùng cũ.
- Thu hồi chứng chỉ gắn với người dùng cũ hoặc chứng chỉ không còn phù hợp.
- Tạo khóa/chứng chỉ mới nếu quy trình yêu cầu, đồng thời liên kết với bản ghi tài sản hiện tại.
- Xóa hoặc vô hiệu hóa thông tin xác thực và phiên của người dùng cũ.

Nếu chứng chỉ đại diện cho định danh phần cứng ổn định, principal thiết bị có thể được giữ sau khi tái đăng ký và xác minh. Tuy nhiên, quyền của người dùng mới phải được thiết lập riêng. Không được để quyền cá nhân của người dùng cũ tự động đi theo thiết bị.

### Thiết bị mất hoặc bị đánh cắp

Khi thiết bị mất, cần coi khóa riêng lưu trên thiết bị có nguy cơ bị truy cập cho đến khi có bằng chứng ngược lại. Tổ chức nên khóa bản ghi thiết bị, thu hồi chứng chỉ liên quan, vô hiệu hóa phiên và thông tin xác thực dẫn xuất, đồng thời điều tra dữ liệu hoặc hệ thống có thể đã bị truy cập.

Chỉ xóa thiết bị khỏi danh sách quản lý không đảm bảo các relying party khác sẽ ngừng tin chứng chỉ. Cần phối hợp trạng thái principal, thu hồi chứng chỉ và cập nhật chính sách tại các hệ thống sử dụng.

## 5. Khi tên miền hoặc dịch vụ đổi chủ sở hữu

DNS SAN, URI SAN hoặc định danh dịch vụ có thể được cấp cho một tổ chức hoặc workload. Khi quyền kiểm soát tên miền, namespace hoặc dịch vụ thay đổi, chứng chỉ cũ có thể trở thành bằng chứng sai về quyền đại diện.

### Tên miền chuyển chủ

Khi tên miền được chuyển nhượng hoặc quyền quản lý DNS thay đổi:

1. Xác định các chứng chỉ còn hiệu lực có chứa DNS SAN thuộc tên miền đó.
2. Xác minh thời điểm và phạm vi chuyển quyền.
3. Thu hồi chứng chỉ cũ theo chính sách và thông báo cho các bên liên quan.
4. Xóa hoặc cập nhật ánh xạ tên miền sang principal cũ.
5. Chỉ cấp chứng chỉ mới sau khi chủ sở hữu mới chứng minh quyền kiểm soát và hoàn tất quy trình cấp phát.
6. Theo dõi cache trạng thái và phiên đang hoạt động để giảm cửa sổ chấp nhận chứng chỉ cũ.

Không nên coi việc DNS hiện trỏ đến máy chủ mới là đủ để tự động chuyển principal. Việc chuyển giao cần có bằng chứng quyền sở hữu và quyết định quản trị độc lập.

### Dịch vụ được chuyển cho nhóm khác

Khi một dịch vụ được chuyển quyền vận hành, cần phân biệt danh tính của workload với người hoặc nhóm chịu trách nhiệm. Nếu định danh dịch vụ vẫn giữ nguyên, principal workload có thể được duy trì, nhưng chủ sở hữu, quyền quản trị và người được phép yêu cầu cấp lại chứng chỉ phải được cập nhật. Nếu workload hoặc phạm vi tin cậy thay đổi, có thể cần principal và chứng chỉ mới.

Không nên để chứng chỉ dịch vụ cũ tiếp tục được sử dụng bởi nhóm cũ sau khi bàn giao. Cần rà soát quyền truy cập khóa, quyền gọi dịch vụ, quyền quản trị CA và các phiên đã mở.

## 6. Danh tính không còn hợp lệ hoặc không thể xác minh

Một định danh có thể không còn hợp lệ dù chứng chỉ chưa hết hạn. Ví dụ, email đã được cấp lại cho người khác, DNS SAN không còn thuộc tổ chức, URI SAN bị loại khỏi namespace hoặc mã thiết bị đã được tái sử dụng.

Các dấu hiệu cần xử lý:

- Nguồn quản lý chính thức xác nhận chủ thể đã bị xóa, khóa hoặc rời tổ chức.
- Định danh trong chứng chỉ không còn thuộc quyền kiểm soát của chủ thể.
- Dữ liệu ánh xạ có xung đột hoặc nhiều principal cùng khớp.
- Chủ sở hữu hiện tại không xác nhận chứng chỉ hoặc quyền đại diện.
- Định danh đã được tái sử dụng cho chủ thể khác.
- Không thể xác minh nguồn hoặc tính toàn vẹn của bản ghi chủ thể.

Trong những trường hợp này, hệ thống không nên suy đoán hoặc chọn principal gần giống nhất. Cần từ chối ánh xạ, khóa principal hoặc yêu cầu xác minh lại qua quy trình có thẩm quyền.

### Không tái sử dụng định danh ngay lập tức

Nếu một email, tên DNS, mã tài sản hoặc URI được tái sử dụng, ánh xạ cũ có thể khiến chủ thể mới nhận nhầm danh tính hoặc quyền của chủ thể trước. Nên có quy tắc về thời gian chờ, xác minh quyền sở hữu mới, thu hồi chứng chỉ cũ và cập nhật toàn bộ bản ghi liên quan trước khi cho phép định danh được dùng lại.

Định danh nội bộ ổn định nên không được tái cấp cho một principal khác. Nếu cần thay đổi hoặc hợp nhất principal, phải có lịch sử và quan hệ chuyển đổi rõ ràng để tránh làm mất khả năng truy vết.

## 7. Thứ tự xử lý khi có xung đột trạng thái

Một chứng chỉ có thể hợp lệ về mật mã nhưng principal bị khóa; hoặc principal vẫn hoạt động nhưng chứng chỉ đã bị thu hồi. Chính sách nên quy định rõ thứ tự đánh giá và kết quả khi các trạng thái không đồng nhất.

Một cách tiếp cận an toàn là:

1. Xác minh chứng chỉ, chuỗi tin cậy, định danh, mục đích, thời hạn và trạng thái thu hồi.
2. Xác minh bằng chứng kiểm soát khóa riêng trong phiên.
3. Ánh xạ sang đúng một principal theo quy tắc có thẩm quyền.
4. Kiểm tra trạng thái hiện tại của principal, quyền sở hữu và quan hệ tổ chức.
5. Nếu bất kỳ điều kiện bắt buộc nào không đạt hoặc không thể xác định, từ chối xác thực hoặc áp dụng quy trình ngoại lệ được phê duyệt.
6. Chỉ sau khi xác thực hoàn tất mới áp dụng phân quyền.

Không nên cho phép một trạng thái “tốt” ở bước này ghi đè một trạng thái “không hợp lệ” ở bước khác. Ví dụ, CRL không báo thu hồi không có nghĩa tài khoản bị khóa phải được phép truy cập. Tương tự, principal đang hoạt động không làm cho chứng chỉ bị thu hồi trở nên hợp lệ.

## 8. Thu hồi chứng chỉ và kết thúc phiên đang hoạt động

Thu hồi chứng chỉ không nhất thiết tự động kết thúc mọi phiên đã được thiết lập trước đó. Một phiên TLS hoặc phiên ứng dụng có thể tiếp tục cho đến khi hết hạn, bị đóng hoặc được kiểm tra lại, tùy giao thức và thiết kế hệ thống.

Khi chủ thể bị khóa hoặc chứng chỉ bị thu hồi, cần xác định:

- Phiên kết nối đang mở có cần đóng ngay không?
- Token hoặc thông tin xác thực được cấp sau xác thực có cần vô hiệu hóa không?
- Cơ chế session resumption có thể tiếp tục phiên dựa trên trạng thái cũ không?
- Dịch vụ có kiểm tra lại trạng thái principal theo chu kỳ hoặc trước hành động nhạy cảm không?
- Cache ánh xạ danh tính và trạng thái tài khoản được làm mới trong bao lâu?
- Có thể thông báo thay đổi đến mọi relying party đang sử dụng principal không?

Với hệ thống nhạy cảm, có thể cần cơ chế thu hồi phiên tập trung, thời hạn phiên ngắn, kiểm tra lại principal trước giao dịch quan trọng hoặc buộc xác thực mới sau thay đổi trạng thái. Không nên giả định cập nhật CRL/OCSP sẽ lập tức đóng các phiên đang hoạt động.

## 9. Quy trình ứng cứu khi phát hiện thay đổi hoặc mất hiệu lực danh tính

Một quy trình ứng cứu có thể gồm các bước sau:

1. **Tiếp nhận sự kiện:** nhận thông báo từ quản lý nhân sự, quản lý tài sản, chủ sở hữu tên miền, quản trị dịch vụ hoặc hệ thống phát hiện sự cố.
2. **Xác minh thẩm quyền:** kiểm tra nguồn sự kiện và người có quyền yêu cầu thay đổi.
3. **Xác định phạm vi:** tìm principal, chứng chỉ, issuer, serial number, khóa, hệ thống và phiên có liên quan.
4. **Đánh giá rủi ro:** xác định đây là thay đổi thông thường, khóa tài khoản tạm thời, chuyển giao quyền sở hữu hay sự cố nghi ngờ lộ khóa.
5. **Ngăn truy cập:** khóa principal, chặn ánh xạ hoặc kết thúc phiên theo mức khẩn cấp.
6. **Xử lý chứng chỉ:** thu hồi, thay thế hoặc giữ nguyên chứng chỉ theo quyết định được ghi nhận.
7. **Cập nhật ánh xạ:** xóa, vô hiệu hóa hoặc chuyển liên kết theo quy trình; không tái gán định danh cũ tự động.
8. **Thông báo:** cập nhật cho các relying party và đơn vị chịu trách nhiệm vận hành.
9. **Kiểm tra sau thay đổi:** xác nhận chứng chỉ cũ bị từ chối, principal mới được ánh xạ đúng và quyền được cấp theo chính sách.
10. **Lưu bằng chứng:** ghi thời điểm, người quyết định, lý do, hành động, kết quả và ngoại lệ nếu có.

Với sự cố khẩn cấp, bước ngăn truy cập có thể cần thực hiện ngay trong khi điều tra tiếp tục. Tuy nhiên, quyết định khẩn cấp phải được ghi nhận và hậu kiểm bởi người có thẩm quyền độc lập.

## 10. Khôi phục và tái kích hoạt danh tính

Khóa tài khoản hoặc vô hiệu hóa principal không phải lúc nào cũng vĩnh viễn. Một người dùng có thể được mở khóa sau điều tra; thiết bị có thể được tìm thấy và kiểm tra; dịch vụ có thể được đưa trở lại hoạt động. Việc khôi phục cần xác minh rằng nguyên nhân vô hiệu hóa đã được giải quyết.

### Điều kiện khôi phục

- Có yêu cầu từ người hoặc bộ phận có thẩm quyền.
- Danh tính và quyền sở hữu hiện tại được xác minh lại.
- Nguyên nhân khóa hoặc thu hồi đã được xử lý.
- Khóa riêng còn an toàn; nếu có nghi ngờ lộ khóa, phải tạo khóa mới.
- Chứng chỉ cũ còn được phép sử dụng theo chính sách hay cần cấp chứng chỉ mới.
- Các relying party, phiên và cache đã được cập nhật phù hợp.
- Có phê duyệt và hồ sơ khôi phục.

### Không tự động bỏ thu hồi

Một chứng chỉ đã bị thu hồi thường không nên được “kích hoạt lại” bằng cách chỉ thay trạng thái principal. Nếu chủ thể được phép hoạt động trở lại, quy trình thông thường là xác minh lại và cấp chứng chỉ mới. Việc xử lý trạng thái tạm giữ có thể khác tùy chuẩn và chính sách, nhưng phải được thực hiện bởi CA có thẩm quyền và lưu đầy đủ bằng chứng.

## 11. Bằng chứng và kiểm toán thay đổi quyền sở hữu

Mọi thay đổi có ảnh hưởng đến ánh xạ danh tính nên có hồ sơ đủ để trả lời: ai yêu cầu thay đổi, căn cứ nào, principal nào bị ảnh hưởng, chứng chỉ nào được xử lý và khi nào thay đổi có hiệu lực.

Hồ sơ nên bao gồm:

- Mã sự kiện hoặc yêu cầu thay đổi.
- Nguồn xác nhận: nhân sự, tài sản, tên miền, chủ sở hữu dịch vụ hoặc sự cố bảo mật.
- Principal cũ và principal mới nếu có, cùng tenant/namespace liên quan.
- Chứng chỉ bị ảnh hưởng: issuer, serial number, dấu vân tay, SAN và thời hạn.
- Quyết định khóa principal, thu hồi, thay thế hoặc giữ nguyên chứng chỉ.
- Người xác minh, người phê duyệt và người thực hiện.
- Thời điểm sự kiện, thời điểm xử lý và thời điểm các relying party cập nhật.
- Trạng thái phiên, token và cache sau khi xử lý.
- Kết quả kiểm tra sau thay đổi và mọi ngoại lệ được phê duyệt.

Không lưu khóa riêng, mật khẩu hoặc bí mật phiên trong hồ sơ. Log cần được bảo vệ tính toàn vẹn, giới hạn quyền đọc và lưu giữ theo chính sách. Với thay đổi khẩn cấp, hồ sơ phải ghi cả lý do hành động trước phê duyệt thông thường và kết quả hậu kiểm.

## 12. Ví dụ tổng hợp: chuyển giao một thiết bị

Một nhân viên rời tổ chức và máy tính được bàn giao cho người dùng mới. Máy tính có chứng chỉ thiết bị còn hạn, đồng thời người dùng cũ từng có chứng chỉ cá nhân trên cùng thiết bị.

Quy trình hợp lý có thể là:

1. Xác minh sự kiện nghỉ việc và quyết định chuyển giao tài sản.
2. Khóa principal người dùng cũ và xử lý chứng chỉ cá nhân của người đó.
3. Kết thúc phiên, token và quyền truy cập của người dùng cũ.
4. Đưa thiết bị qua quy trình kiểm tra, làm sạch và đăng ký lại theo chính sách.
5. Xác định chứng chỉ thiết bị cũ còn đại diện cho đúng tài sản và khóa có còn an toàn không.
6. Nếu cần, thu hồi chứng chỉ thiết bị cũ, tạo khóa mới và cấp chứng chỉ mới.
7. Ánh xạ principal thiết bị theo bản ghi tài sản hiện tại; đăng ký riêng principal người dùng mới.
8. Kiểm tra rằng người dùng mới không nhận quyền hoặc dữ liệu xác thực của người dùng cũ.
9. Lưu hồ sơ chuyển giao và xác nhận các relying party đã nhận trạng thái mới.

Ví dụ này cho thấy danh tính thiết bị và danh tính người dùng là hai principal khác nhau. Chuyển giao tài sản không tự chuyển quyền cá nhân, và chứng chỉ còn hạn không tự chứng minh chủ sở hữu cũ vẫn được phép truy cập.

## 13. Lỗi thường gặp và cách phòng tránh

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ kiểm tra thời hạn chứng chỉ | Tài khoản đã khóa vẫn được chấp nhận | Kiểm tra trạng thái principal và quyền sở hữu hiện tại |
| Chỉ khóa tài khoản nhưng không xử lý chứng chỉ | Chứng chỉ có thể còn được chấp nhận ở hệ thống khác | Đánh giá thu hồi và cập nhật mọi relying party liên quan |
| Chuyển thiết bị nhưng giữ nguyên ánh xạ người dùng cũ | Người dùng mới có thể nhận quyền cũ | Tách principal thiết bị và principal người dùng; đăng ký lại theo chính sách |
| Tên miền đổi chủ nhưng chứng chỉ cũ vẫn được tin | Chủ cũ có thể tiếp tục đại diện tên miền | Thu hồi chứng chỉ cũ và xác minh chủ sở hữu mới trước khi cấp lại |
| Tái sử dụng email hoặc mã định danh ngay lập tức | Chủ thể mới có thể ánh xạ vào tài khoản cũ | Dùng định danh ổn định, quy trình tái cấp và thời gian chờ phù hợp |
| Cho phép principal không rõ trạng thái | Ánh xạ sai hoặc truy cập ngoài chính sách | Từ chối khi không xác minh được trạng thái bắt buộc |
| Cho rằng thu hồi sẽ đóng mọi phiên ngay | Phiên cũ hoặc token dẫn xuất vẫn hoạt động | Có cơ chế kết thúc phiên, vô hiệu hóa token và kiểm tra lại principal |
| Tái kích hoạt chứng chỉ đã thu hồi | Khóa cũ có thể vẫn bị lộ hoặc không còn an toàn | Xác minh lại và cấp chứng chỉ mới khi cần |

## 14. Checklist xử lý thay đổi danh tính

### Tiếp nhận và xác minh thay đổi

- [ ] Sự kiện thay đổi đến từ nguồn có thẩm quyền.
- [ ] Đã xác định principal, chứng chỉ và các relying party bị ảnh hưởng.
- [ ] Đã phân biệt thay đổi chủ sở hữu, khóa tài khoản, kết thúc hoạt động và nghi ngờ lộ khóa.
- [ ] Đã xác định thời điểm thay đổi có hiệu lực và mức khẩn cấp.

### Vô hiệu hóa và cập nhật

- [ ] Principal cũ được khóa hoặc vô hiệu hóa khi cần.
- [ ] Chứng chỉ được thu hồi hoặc thay thế theo chính sách.
- [ ] Khóa riêng và các bản sao được xử lý phù hợp.
- [ ] Phiên, token, cache và cơ chế session resumption được đánh giá.
- [ ] Ánh xạ mới chỉ được tạo sau khi xác minh chủ sở hữu và định danh.
- [ ] Không tái sử dụng principal hoặc thuộc tính định danh theo cách gây nhầm lẫn.

### Khôi phục và kiểm toán

- [ ] Tái kích hoạt cần phê duyệt và xác minh lại.
- [ ] Chứng chỉ đã thu hồi không được tự động khôi phục trạng thái tin cậy.
- [ ] Có kiểm tra sau thay đổi tại các relying party liên quan.
- [ ] Hồ sơ ghi người yêu cầu, người duyệt, thời điểm, lý do và kết quả.
- [ ] Không lưu khóa riêng hoặc bí mật phiên trong nhật ký.

## 15. Tình huống tự đánh giá

**Tình huống 1: Tài khoản người dùng bị khóa nhưng chứng chỉ còn hạn và chưa xuất hiện trong CRL.** Có nên chấp nhận đăng nhập không?

Không nếu chính sách yêu cầu principal đang hoạt động. Trạng thái tài khoản là kiểm tra riêng với trạng thái thu hồi; cần từ chối và đánh giá việc thu hồi chứng chỉ tùy nguyên nhân khóa.

**Tình huống 2: Một tên miền được chuyển cho chủ sở hữu mới nhưng chứng chỉ cũ chưa hết hạn.** Chủ cũ có thể tiếp tục dùng chứng chỉ để đại diện tên miền không?

Không sau khi quyền kiểm soát đã được chuyển giao theo quyết định có thẩm quyền. Cần thu hồi chứng chỉ cũ, cập nhật ánh xạ và chỉ cấp chứng chỉ mới sau khi chủ sở hữu mới xác minh quyền kiểm soát.

**Tình huống 3: Một thiết bị được bàn giao cho người dùng khác.** Có nên chuyển nguyên principal người dùng cũ sang người dùng mới không?

Không. Principal thiết bị và principal người dùng phải được quản lý riêng. Người dùng mới cần được xác minh và cấp quyền theo danh tính của chính họ.

**Tình huống 4: Người dùng được mở khóa sau điều tra nhưng chứng chỉ đã bị thu hồi vì nghi ngờ lộ khóa.** Có nên dùng lại chứng chỉ cũ không?

Không nên. Mở khóa principal không làm khóa riêng cũ an toàn trở lại. Cần tạo khóa mới, xác minh lại và cấp chứng chỉ mới theo quy trình.

**Tình huống 5: Principal đã bị vô hiệu hóa nhưng phiên TLS trước đó vẫn mở.** Việc cập nhật trạng thái principal có chắc chắn đóng phiên không?

Không. Hệ thống cần chính sách và cơ chế riêng để kết thúc phiên, vô hiệu hóa token hoặc buộc xác thực lại. Không nên giả định thu hồi chứng chỉ hay khóa tài khoản tự động kết thúc mọi phiên hiện hữu.

## 16. Kết luận

Thay đổi chủ sở hữu, khóa tài khoản và danh tính không còn hợp lệ là các sự kiện vòng đời cần được phản ánh trong ánh xạ chứng chỉ. Chứng chỉ còn hạn hoặc có chữ ký CA hợp lệ không đủ để chứng minh principal hiện tại vẫn được phép truy cập. Hệ thống cần kiểm tra riêng trạng thái chứng chỉ, principal, quyền sở hữu và phiên đang hoạt động.

Quy trình an toàn kết hợp xác minh nguồn thay đổi, khóa hoặc vô hiệu hóa principal, thu hồi/thay thế chứng chỉ khi cần, xử lý khóa và phiên, cập nhật ánh xạ, rồi kiểm tra lại tại các relying party. Tái kích hoạt phải có phê duyệt và xác minh lại; chứng chỉ đã thu hồi không được tự động tin cậy trở lại. Lưu bằng chứng xuyên suốt giúp tổ chức giải thích quyết định, ngăn danh tính cũ được tái sử dụng sai và duy trì khả năng truy vết trong toàn bộ vòng đời xác thực.
