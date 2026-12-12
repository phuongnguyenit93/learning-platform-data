# Bảo vệ khóa riêng khi lưu trữ, truyền giao và sử dụng

Trong xác thực bằng chứng chỉ số, chứng chỉ và khóa công khai có thể được phân phối cho các bên cần xác minh. **Khóa riêng phải được bảo vệ như một bí mật có khả năng tạo chữ ký hoặc thực hiện thao tác mật mã thay mặt chủ thể.** Nếu khóa riêng bị sao chép hoặc sử dụng trái phép, kẻ tấn công có thể giả mạo chủ thể trong phạm vi mà khóa và chứng chỉ cho phép, ngay cả khi chứng chỉ vẫn còn thời hạn và chữ ký CA vẫn hợp lệ.

Bảo vệ khóa riêng không chỉ là đặt mật khẩu cho một tệp. Cần kiểm soát toàn bộ vòng đời: tạo khóa, lưu trữ, phân phối khi thực sự cần thiết, sử dụng, sao lưu, khôi phục, thay thế, thu hồi và hủy bỏ. Bài học này trình bày các nguyên tắc áp dụng cho người dùng, thiết bị, máy chủ và dịch vụ, độc lập với ngôn ngữ lập trình hay nền tảng triển khai.

Sau bài học, bạn có thể:

- Giải thích vì sao khóa riêng cần được bảo vệ nghiêm ngặt hơn chứng chỉ và khóa công khai.
- Chọn biện pháp bảo vệ khóa khi lưu trữ và kiểm soát quyền truy cập.
- Đánh giá rủi ro khi truyền giao, sao lưu và khôi phục khóa riêng.
- Giảm nguy cơ lộ khóa trong lúc sử dụng và khi xử lý dữ liệu trong bộ nhớ.
- Lập kế hoạch giám sát, luân chuyển, thu hồi và hủy khóa.

## 1. Vì sao khóa riêng là tài sản nhạy cảm?

Trong một cặp khóa bất đối xứng, khóa công khai được chia sẻ để bên khác kiểm tra chữ ký hoặc thực hiện cơ chế mật mã phù hợp. Khóa riêng được giữ bởi chủ thể và chỉ được sử dụng trong những thao tác đã được cho phép.

Khóa riêng có thể cho phép:

- Tạo chữ ký số để chứng minh quyền kiểm soát khóa trong một phiên xác thực.
- Ký dữ liệu hoặc giao dịch thay mặt chủ thể.
- Thực hiện một thao tác thỏa thuận khóa hoặc giải mã, tùy loại khóa và mục đích được phép.
- Xác thực máy chủ, người dùng, thiết bị hoặc dịch vụ trong giao thức tương ứng.

Kẻ tấn công có khóa riêng có thể tạo chữ ký hợp lệ về mặt mật mã. Bên xác minh thường không thể phân biệt chữ ký do chủ thể hợp pháp tạo ra với chữ ký do kẻ tấn công tạo ra nếu cả hai sử dụng cùng khóa. Do đó, bảo vệ khóa riêng là điều kiện cốt lõi để duy trì ý nghĩa của chứng chỉ.

### Khóa riêng khác chứng chỉ như thế nào?

| Thành phần | Có thể chia sẻ? | Rủi ro khi bị lộ |
|---|---|---|
| Chứng chỉ số | Thường có thể công bố | Có thể làm lộ một số thuộc tính nhận dạng, nhưng bản thân chứng chỉ không cho phép ký |
| Khóa công khai | Có thể công bố | Không đủ để tạo chữ ký hợp lệ nếu thuật toán và khóa được thiết kế đúng |
| Khóa riêng | Không được công bố | Có thể cho phép giả mạo chữ ký hoặc thực hiện thao tác mật mã trái phép |
| Mật khẩu/mã mở khóa khóa riêng | Chỉ được biết bởi người hoặc thành phần được phép | Có thể giúp kẻ tấn công truy cập khóa được bảo vệ |
| Bản sao lưu khóa riêng | Chỉ được lưu trong phạm vi kiểm soát nghiêm ngặt | Là một bản sao khác của bí mật, có thể mở rộng phạm vi bị xâm phạm |

Khóa riêng có thể được mã hóa khi lưu trữ, nhưng bản mã vẫn là tài sản nhạy cảm vì người có bản mã và bí mật mở khóa có thể khôi phục khóa. Cần bảo vệ cả khóa gốc, bản mã, mật khẩu, khóa bao bọc và quy trình khôi phục.

## 2. Nguyên tắc bảo vệ xuyên suốt vòng đời

Một chương trình bảo vệ khóa riêng hiệu quả nên dựa trên các nguyên tắc sau:

1. **Giảm số bản sao:** chỉ tạo, lưu và sao chép khóa khi có nhu cầu được phê duyệt.
2. **Giới hạn quyền:** chỉ chủ thể hoặc thành phần có trách nhiệm mới được sử dụng khóa; quyền đọc, xuất, ký và quản trị cần được phân biệt.
3. **Bảo vệ theo mục đích:** mỗi khóa chỉ được dùng cho đúng vai trò, chẳng hạn xác thực, ký dữ liệu hoặc thỏa thuận khóa.
4. **Ưu tiên không xuất khóa:** nếu có thể, thực hiện thao tác mật mã tại nơi khóa được bảo vệ thay vì chuyển khóa sang nơi khác.
5. **Tách quyền quản trị và quyền sử dụng:** người vận hành hệ thống không mặc nhiên cần quyền sử dụng khóa riêng.
6. **Ghi nhận và giám sát:** lưu sự kiện sử dụng và quản trị đủ để phát hiện bất thường mà không ghi lộ khóa hoặc bí mật.
7. **Chuẩn bị ứng cứu:** có quy trình thay khóa, thu hồi chứng chỉ và xử lý bản sao khi nghi ngờ bị lộ.

Mức bảo vệ cần tương xứng với hậu quả khi khóa bị lộ. Khóa ký của CA gốc, khóa ký giao dịch hoặc khóa xác thực của một dịch vụ trọng yếu cần kiểm soát chặt hơn khóa dùng trong một môi trường thử nghiệm cô lập.

## 3. Tạo khóa an toàn

Khóa riêng cần được tạo bằng bộ sinh số ngẫu nhiên mật mã phù hợp và thuật toán được chính sách chấp nhận. Nếu khóa được tạo từ nguồn ngẫu nhiên yếu, khóa có thể dễ dự đoán dù sau đó được mã hóa và lưu trong một kho bảo vệ tốt.

Khi thiết kế quy trình tạo khóa, cần xem xét:

- Thuật toán và kích thước/tham số khóa phù hợp với yêu cầu bảo mật hiện hành.
- Nguồn ngẫu nhiên có chất lượng mật mã, không dùng giá trị dễ đoán như thời gian, tên người dùng hoặc số thứ tự.
- Khóa được tạo trong phạm vi kiểm soát của chủ thể hoặc thiết bị bảo vệ khóa, nếu có thể.
- Khóa riêng không xuất hiện trong nhật ký, báo cáo lỗi, ảnh chụp màn hình hoặc hồ sơ yêu cầu cấp chứng chỉ.
- Khóa công khai được liên kết chính xác với khóa riêng trước khi tạo CSR hoặc đăng ký chứng chỉ.
- Khóa được gắn với mục đích và định danh cụ thể; không dùng chung một khóa cho nhiều chủ thể không liên quan.

Trong nhiều quy trình, khóa riêng được tạo tại thiết bị của chủ thể và chỉ khóa công khai được đưa vào CSR. Cách này giúp CA không cần nhận khóa riêng. Nếu một quy trình yêu cầu bên khác tạo khóa thay chủ thể, cần có căn cứ rõ ràng, kiểm soát bàn giao và đánh giá rủi ro vì bên tạo có thể đã từng tiếp cận bí mật.

## 4. Bảo vệ khóa riêng khi lưu trữ

Khóa riêng có thể được lưu trong phần cứng bảo vệ, kho khóa chuyên dụng hoặc dạng dữ liệu đã mã hóa. Lựa chọn phụ thuộc mức nhạy cảm, khả năng vận hành và yêu cầu sẵn sàng của hệ thống.

### Ưu tiên môi trường bảo vệ khóa

Các lựa chọn bảo vệ có thể bao gồm:

- **Phần cứng bảo mật:** thiết bị hoặc mô-đun được thiết kế để giữ khóa và thực hiện thao tác mật mã bên trong, hạn chế việc xuất khóa thô.
- **Mô-đun bảo mật phần cứng (HSM):** cung cấp vùng bảo vệ khóa, kiểm soát thao tác và có thể hỗ trợ phân tách quyền quản trị.
- **Phần tử bảo mật hoặc vùng thực thi tin cậy:** phù hợp với một số thiết bị và tài sản có khả năng giữ khóa trong phần cứng.
- **Kho khóa được bảo vệ bằng phần mềm:** có thể mã hóa khóa khi lưu, kiểm soát quyền truy cập và yêu cầu bí mật mở khóa; mức bảo vệ phụ thuộc môi trường lưu trữ và cách quản lý bí mật.

Không phải mọi khóa đều cần cùng một loại phần cứng. Tuy nhiên, với khóa CA, khóa ký có tác động lớn hoặc khóa dùng cho tài nguyên nhạy cảm, việc giữ khóa trong phần cứng bảo vệ và không cho xuất khóa thường giúp giảm đáng kể nguy cơ sao chép.

### Mã hóa khóa khi lưu trữ

Nếu phải lưu khóa riêng dưới dạng dữ liệu, cần mã hóa bằng cơ chế phù hợp và bảo vệ riêng khóa mã hóa hoặc bí mật mở khóa. Một số điểm cần kiểm tra:

- Dùng thuật toán mã hóa được chấp nhận và chế độ bảo vệ có tính toàn vẹn.
- Dùng mật khẩu đủ mạnh nếu mật khẩu tham gia bảo vệ khóa; tránh mật khẩu mặc định, dùng chung hoặc dễ đoán.
- Không lưu mật khẩu mở khóa cùng vị trí hoặc cùng quyền truy cập với bản mã.
- Hạn chế quyền đọc, sao chép, xuất và xóa theo nguyên tắc quyền tối thiểu.
- Bảo vệ bản sao tạm, tệp trung gian và bản sao lưu tương tự như bản khóa chính.
- Theo dõi truy cập bất thường và rà soát quyền định kỳ.

Mã hóa khi lưu trữ không loại bỏ rủi ro nếu hệ thống đã bị chiếm quyền trong lúc khóa được mở để sử dụng. Cần kết hợp bảo vệ nơi lưu, kiểm soát quyền và bảo vệ trong lúc sử dụng.

### Phân tách quyền quản trị

Người có quyền quản lý thiết bị hoặc hệ thống không nhất thiết phải có quyền xuất hay sử dụng khóa riêng. Với khóa nhạy cảm, có thể phân tách các quyền:

- Quản trị hạ tầng hoặc thiết bị bảo vệ.
- Quản trị chính sách và quyền sử dụng khóa.
- Người hoặc dịch vụ được phép yêu cầu thao tác ký.
- Người phê duyệt thao tác nhạy cảm.
- Kiểm toán viên có quyền xem sự kiện nhưng không có quyền thay đổi khóa.

Với thao tác quan trọng, có thể yêu cầu nhiều người cùng tham gia, phê duyệt độc lập hoặc cơ chế kiểm soát ngưỡng. Điều này giảm nguy cơ một tài khoản hoặc một cá nhân có thể tự ý sử dụng hay xuất khóa.

## 5. Bảo vệ khóa riêng khi truyền giao

Nguyên tắc ưu tiên là **không truyền khóa riêng nếu không thực sự cần thiết**. CSR chỉ chứa khóa công khai và thông tin yêu cầu; khóa riêng tương ứng nên ở lại nơi được tạo và bảo vệ.

Nếu quy trình hợp lệ bắt buộc phải chuyển khóa riêng, việc truyền cần được xem là một hoạt động có rủi ro cao và có kiểm soát riêng. Cần xác định rõ người gửi, người nhận, mục đích, phạm vi, thời điểm và cách xác nhận bàn giao.

### Các yêu cầu bảo vệ khi chuyển khóa

- Xác thực danh tính bên gửi và bên nhận qua một cơ chế đáng tin cậy.
- Bảo vệ tính bí mật và tính toàn vẹn của dữ liệu trong suốt quá trình truyền.
- Ưu tiên cơ chế đóng gói hoặc mã hóa khóa cho khóa công khai của bên nhận (key wrapping/key transport) theo chuẩn và chính sách phù hợp.
- Xác minh khóa công khai của bên nhận qua kênh độc lập trước khi dùng nó để bảo vệ khóa.
- Không gửi khóa và mật khẩu mở khóa trong cùng một kênh hoặc cùng một thông điệp.
- Giới hạn thời gian lưu trữ bản trung gian và xóa an toàn sau khi bàn giao hoàn tất.
- Ghi lại sự kiện bàn giao, người thực hiện, người nhận và kết quả xác minh mà không lưu khóa thô vào nhật ký.

Mã hóa đường truyền bảo vệ dữ liệu khi di chuyển giữa hai đầu cuối, nhưng không tự bảo vệ khóa khỏi một đầu cuối bị xâm nhập. Cần kiểm soát cả thiết bị gửi, thiết bị nhận và người có quyền truy cập tại hai đầu.

### Bàn giao khóa CA hoặc khóa vận hành

Khóa CA có phạm vi ảnh hưởng rộng nên việc chuyển giao cần quy trình nghiêm ngặt hơn. Có thể sử dụng thiết bị bảo vệ khóa, quy trình nhiều người kiểm soát, xác minh niêm phong hoặc dấu kiểm tra toàn vẹn, và biên bản bàn giao. Không nên gửi khóa CA dưới dạng tệp thông thường qua thư điện tử, ứng dụng nhắn tin hoặc kho lưu trữ không được phê duyệt.

## 6. Bảo vệ khóa riêng khi sử dụng

Ngay cả khi khóa được lưu trữ an toàn, khóa vẫn có thể bị lộ hoặc bị lạm dụng trong lúc được mở và sử dụng. Mục tiêu là giới hạn nơi, thời gian và chủ thể có thể yêu cầu thao tác mật mã.

Các biện pháp cần xem xét:

- Thực hiện thao tác ký hoặc giải mã trong phần cứng bảo vệ nếu có thể; ứng dụng chỉ gửi dữ liệu cần xử lý.
- Chỉ cho phép danh tính hoặc tiến trình đã được xác thực yêu cầu thao tác khóa.
- Ràng buộc quyền sử dụng với mục đích, loại dữ liệu, phạm vi và ngữ cảnh đã được phê duyệt.
- Không đưa khóa riêng vào biến, bộ đệm, tệp tạm hoặc thông điệp nếu thao tác có thể thực hiện trong kho bảo vệ.
- Hạn chế thời gian khóa ở trạng thái có thể sử dụng; đóng phiên hoặc khóa lại khi không còn cần thiết.
- Tránh ghi khóa, mật khẩu, dữ liệu giải mã hoặc nội dung nhạy cảm vào log, trace, crash dump hay báo cáo chẩn đoán.
- Giám sát tần suất, thời điểm, nguồn yêu cầu và loại thao tác bất thường.

### Kiểm soát thao tác ký

Nếu khóa dùng để ký, cần xác định dữ liệu nào được phép ký và ai có thể yêu cầu ký. Việc có quyền gọi một thao tác ký không đồng nghĩa dữ liệu được ký đã được phê duyệt. Với giao dịch có tác động lớn, nên có bước xác nhận nội dung, giới hạn số tiền/phạm vi hoặc phê duyệt độc lập trước khi khóa thực hiện chữ ký.

### Giảm nguy cơ lộ trong bộ nhớ

Khi khóa được giải mã trong bộ nhớ, dữ liệu có thể bị lộ qua lỗi phần mềm, quyền truy cập quá rộng, bộ nhớ hoán đổi, bản kết xuất sự cố hoặc công cụ chẩn đoán. Nếu không thể tránh việc khóa xuất hiện trong bộ nhớ, cần giảm thời gian tồn tại, giới hạn quyền đọc bộ nhớ, tránh sao chép không cần thiết và xóa vùng dữ liệu nhạy cảm khi không còn dùng. Việc xóa bộ nhớ có thể bị giới hạn bởi cơ chế runtime, hệ điều hành hoặc phần cứng; không nên coi một thao tác xóa đơn lẻ là bảo đảm tuyệt đối.

## 7. Sao lưu và khôi phục khóa riêng

Sao lưu giúp duy trì khả năng phục hồi khi thiết bị hỏng hoặc dữ liệu bị mất, nhưng mỗi bản sao là một điểm có thể bị tấn công. Không phải mọi loại khóa đều nên được sao lưu theo cùng cách.

Trước khi sao lưu, cần xác định:

- Khóa có được phép xuất hoặc sao lưu theo chính sách và loại thiết bị bảo vệ không?
- Mất khóa sẽ ảnh hưởng đến khả năng xác thực, giải mã dữ liệu cũ hay tính liên tục của dịch vụ như thế nào?
- Có thể tạo khóa mới và phát hành chứng chỉ mới thay cho việc khôi phục khóa cũ không?
- Ai được quyền tạo, lưu, khôi phục và phê duyệt bản sao?
- Bản sao có được mã hóa, phân tách quyền và lưu ở vị trí bảo vệ độc lập không?
- Có kiểm tra định kỳ khả năng khôi phục mà không làm lộ khóa không?

### Khác biệt giữa khóa ký và khóa giải mã

Khóa ký thường có thể được thay thế bằng một khóa mới và chứng chỉ mới khi cần. Tuy nhiên, cần lưu giữ bằng chứng chữ ký cũ và trạng thái chứng chỉ để phục vụ xác minh lịch sử.

Khóa giải mã có thể cần được giữ lại để đọc dữ liệu đã mã hóa trước đó. Nếu mất khóa giải mã, dữ liệu có thể không thể khôi phục. Vì vậy, chiến lược sao lưu và lưu giữ khóa giải mã cần được thiết kế cùng chiến lược lưu trữ dữ liệu, thời hạn lưu giữ và quyền truy cập.

Không nên sao lưu khóa xác thực hoặc ký chỉ vì “có thể cần sau này”. Mỗi bản sao phải có mục đích, người chịu trách nhiệm, thời hạn và quy trình hủy.

### Khôi phục có kiểm soát

Quy trình khôi phục nên yêu cầu xác minh người yêu cầu, phê duyệt độc lập, ghi nhận lý do và kiểm tra tính toàn vẹn của bản sao. Sau khi khôi phục, cần đánh giá liệu khóa có còn an toàn và đúng mục đích hay nên tạo khóa mới. Nếu bản sao lưu có thể đã bị truy cập trái phép, phải xử lý như một sự cố lộ khóa.

## 8. Luân chuyển, thay thế và thu hồi khóa

Khóa không nên được sử dụng vô thời hạn. Luân chuyển (rotation) thay khóa theo chu kỳ hoặc khi có thay đổi về rủi ro, thuật toán hay chính sách. Việc thay khóa cần phối hợp với cấp chứng chỉ mới, cập nhật bên relying party và xử lý chứng chỉ cũ.

Các nguyên nhân cần thay hoặc thu hồi khóa gồm:

- Khóa riêng bị mất, bị sao chép hoặc nghi ngờ bị lộ.
- Người dùng rời tổ chức hoặc thay đổi vai trò.
- Thiết bị bị mất, bị xâm nhập hoặc ngừng sử dụng.
- Dịch vụ được thay thế hoặc chuyển quyền sở hữu.
- Khóa hoặc thuật toán không còn đáp ứng chính sách mật mã.
- Chứng chỉ được cấp sai danh tính, SAN, EKU hoặc mục đích.
- Khóa đã đạt thời hạn sử dụng hoặc giới hạn vận hành đã quy định.

Một quy trình thay khóa nên bao gồm:

1. Xác định phạm vi khóa, chứng chỉ và chủ thể bị ảnh hưởng.
2. Tạo khóa mới trong môi trường bảo vệ phù hợp.
3. Xác minh lại danh tính và mục đích trước khi cấp chứng chỉ mới.
4. Cập nhật cấu hình và phân phối chứng chỉ mới đến các bên liên quan.
5. Thu hồi chứng chỉ cũ khi cần và thông báo trạng thái cho bên relying party.
6. Xóa hoặc vô hiệu hóa bản sao khóa cũ theo chính sách, trừ dữ liệu được phép lưu giữ có kiểm soát.
7. Lưu hồ sơ thay thế, lý do, người phê duyệt và kết quả.

Nếu có dấu hiệu lộ khóa, không nên chờ đến kỳ luân chuyển định kỳ. Cần kích hoạt quy trình ứng cứu, hạn chế sử dụng khóa ngay khi có thể và đánh giá các chữ ký hoặc phiên xác thực có thể bị ảnh hưởng.

## 9. Hủy khóa riêng khi hết nhu cầu

Khi khóa không còn được phép sử dụng, cần đảm bảo nó không thể được khôi phục hoặc sử dụng lại trái phép. Hủy khóa cần xem xét tất cả bản sao, bản xuất, bản lưu trữ, dữ liệu tạm và bản sao lưu.

Các nguyên tắc:

- Xác định tất cả vị trí lưu khóa và bản sao thuộc phạm vi hủy.
- Vô hiệu hóa quyền sử dụng trước khi hủy nếu có nguy cơ đang bị lạm dụng.
- Xóa hoặc làm mất khả năng khôi phục khóa theo đặc tính của phương tiện lưu trữ.
- Với khóa trong phần cứng bảo vệ, sử dụng quy trình xóa hoặc tái khởi tạo được nhà cung cấp và chính sách chấp nhận.
- Kiểm tra các bản sao lưu, bản sao ngoại tuyến và quy trình khôi phục để tránh khóa cũ được đưa trở lại sử dụng.
- Ghi nhận thời điểm, người thực hiện, phê duyệt và kết quả hủy.

Việc xóa một tệp khóa khỏi một thư mục không chứng minh rằng mọi bản sao đã bị hủy. Cần xem xét snapshot, bản sao lưu, phương tiện lưu trữ và bản xuất tạm theo chính sách quản lý dữ liệu.

## 10. Giám sát và ứng cứu khi nghi ngờ lộ khóa

Một số dấu hiệu có thể cho thấy khóa đang bị sử dụng bất thường:

- Có thao tác ký hoặc xác thực ngoài thời gian, vị trí hay tần suất dự kiến.
- Một khóa được sử dụng từ nhiều môi trường không liên quan.
- Có yêu cầu xuất, sao chép hoặc khôi phục khóa không được phê duyệt.
- Chứng chỉ được dùng sau khi chủ thể đã bị vô hiệu hóa.
- Có nhiều lần thử mở khóa thất bại hoặc thay đổi quyền truy cập bất thường.
- Một CA phát hành chứng chỉ không khớp yêu cầu hoặc quyết định phê duyệt.

Khi nghi ngờ lộ khóa, tổ chức cần:

1. Ghi nhận cảnh báo và bảo toàn bằng chứng liên quan.
2. Xác định khóa, chứng chỉ, chủ thể, hệ thống và dữ liệu bị ảnh hưởng.
3. Hạn chế hoặc dừng việc sử dụng khóa theo mức độ khẩn cấp.
4. Thu hồi chứng chỉ và cập nhật trạng thái tin cậy khi cần.
5. Tạo khóa mới và cấp chứng chỉ thay thế qua quy trình xác minh phù hợp.
6. Kiểm tra các chữ ký, giao dịch hoặc phiên xác thực có thể bị giả mạo.
7. Đánh giá nguyên nhân, phạm vi lộ và các bản sao có thể còn tồn tại.
8. Hoàn tất hủy khóa cũ hoặc giữ lại bằng chứng cần thiết theo cách không cho phép sử dụng khóa.
9. Ghi lại quyết định, thời điểm, người chịu trách nhiệm và bài học rút ra.

Thu hồi chứng chỉ không tự xóa được khóa riêng đã bị sao chép. Nó giúp bên relying party có cơ sở từ chối chứng chỉ theo cơ chế trạng thái được hỗ trợ. Vì vậy cần kết hợp thu hồi, chặn sử dụng khóa, thay khóa và xử lý tất cả bản sao.

## 11. Bảng rủi ro và biện pháp kiểm soát

| Giai đoạn | Rủi ro | Biện pháp kiểm soát |
|---|---|---|
| Tạo khóa | Nguồn ngẫu nhiên yếu hoặc thuật toán lỗi thời | Dùng nguồn ngẫu nhiên mật mã và chính sách thuật toán được duyệt |
| Lưu trữ | Khóa bị sao chép hoặc đọc bởi người không có quyền | Kho bảo vệ, mã hóa khi lưu, quyền tối thiểu và không xuất khóa khi có thể |
| Truyền giao | Bị nghe lén, thay thế hoặc chuyển nhầm người nhận | Tránh truyền; nếu bắt buộc thì xác thực hai đầu, mã hóa, kiểm tra toàn vẹn và ghi nhận bàn giao |
| Sử dụng | Ứng dụng hoặc tài khoản bị chiếm quyền yêu cầu ký trái phép | Ràng buộc quyền ký, xác nhận giao dịch và giám sát hành vi |
| Bộ nhớ | Khóa lộ qua bản sao, log hoặc crash dump | Giảm thời gian tồn tại, hạn chế truy cập bộ nhớ và không ghi bí mật vào log |
| Sao lưu | Bản sao trở thành điểm lộ khóa mới | Mã hóa, phân tách quyền, giới hạn số bản sao và kiểm thử khôi phục |
| Luân chuyển | Khóa cũ tiếp tục được dùng sau khi thay | Kế hoạch chuyển đổi, thu hồi và kiểm tra trạng thái |
| Hủy bỏ | Bản sao còn tồn tại hoặc khóa được khôi phục ngoài ý muốn | Kiểm kê mọi bản sao, hủy theo phương tiện và kiểm tra quy trình phục hồi |

## 12. Checklist bảo vệ khóa riêng

### Tạo và lưu trữ

- [ ] Khóa được tạo bằng nguồn ngẫu nhiên và thuật toán đáp ứng chính sách.
- [ ] Khóa gắn với một chủ thể và mục đích cụ thể.
- [ ] Nơi lưu trữ được bảo vệ; khóa không xuất ra nếu không có nhu cầu được phê duyệt.
- [ ] Nếu khóa được mã hóa khi lưu, bí mật mở khóa được quản lý riêng.
- [ ] Quyền sử dụng, xuất, sao chép và quản trị được phân tách phù hợp.

### Truyền giao và sử dụng

- [ ] Không truyền khóa riêng nếu có thể tạo khóa tại nơi sử dụng.
- [ ] Nếu bắt buộc truyền, hai đầu được xác thực và dữ liệu được bảo vệ bí mật/tính toàn vẹn.
- [ ] Bên nhận và khóa công khai bảo vệ được xác minh qua kênh đáng tin cậy.
- [ ] Thao tác khóa được giới hạn theo mục đích và danh tính được phép.
- [ ] Khóa và bí mật không xuất hiện trong log, tệp tạm hoặc báo cáo lỗi.

### Sao lưu và vòng đời

- [ ] Mỗi bản sao lưu có mục đích, người chịu trách nhiệm và quyền truy cập được giới hạn.
- [ ] Quy trình khôi phục có phê duyệt, ghi nhận và kiểm tra tính toàn vẹn.
- [ ] Có lịch luân chuyển hoặc điều kiện thay khóa theo rủi ro.
- [ ] Có quy trình thu hồi chứng chỉ khi khóa bị lộ hoặc chủ thể không còn hợp lệ.
- [ ] Có cách hủy tất cả bản sao khi khóa hết nhu cầu.
- [ ] Có giám sát và quy trình ứng cứu khi phát hiện sử dụng bất thường.

## 13. Tình huống tự đánh giá

**Tình huống 1: Một CSR cần được gửi đến CA để xin cấp chứng chỉ.** Có cần gửi khóa riêng cùng CSR không?

Không. CSR chứa khóa công khai và thông tin yêu cầu, được ký bằng khóa riêng tương ứng. Khóa riêng nên ở lại nơi tạo và được bảo vệ.

**Tình huống 2: Một khóa riêng được mã hóa bằng mật khẩu nhưng bản mã và mật khẩu được lưu trong cùng một thư mục mà nhiều người có quyền đọc.** Biện pháp này có đủ không?

Không. Người có quyền đọc cả hai có thể khôi phục khóa. Cần tách quyền, quản lý bí mật mở khóa độc lập và hạn chế truy cập bản mã.

**Tình huống 3: Một tổ chức cần bàn giao khóa cho một bên khác.** Chỉ dùng kênh truyền đã mã hóa có đủ không?

Chưa đủ. Cần xác thực đúng bên nhận, xác minh khóa công khai của bên nhận, bảo vệ tính toàn vẹn, giới hạn người truy cập tại hai đầu và ghi nhận bàn giao. Cần cân nhắc tạo khóa mới ở bên nhận thay vì chuyển khóa hiện có.

**Tình huống 4: Khóa ký của một dịch vụ bị nghi ngờ đã sao chép.** Chỉ xóa khóa trên máy chủ hiện tại có đủ không?

Không. Bản sao có thể còn ở nơi khác. Cần hạn chế sử dụng, thu hồi chứng chỉ, tạo khóa mới, kiểm tra các bản sao và đánh giá những chữ ký hoặc phiên có thể bị ảnh hưởng.

**Tình huống 5: Một khóa giải mã được dùng để bảo vệ dữ liệu lưu trữ lâu dài.** Có nên xóa ngay khi chứng chỉ hết hạn không?

Không nhất thiết. Cần xem xét nhu cầu đọc dữ liệu đã mã hóa, chính sách lưu giữ và kế hoạch khôi phục. Chứng chỉ hết hạn không tự động có nghĩa khóa giải mã không còn cần thiết; việc giữ khóa phải có thời hạn, quyền truy cập và kiểm soát phù hợp.

## 14. Kết luận

Bảo vệ khóa riêng cần được thực hiện ở mọi giai đoạn: tạo khóa đủ mạnh, lưu trữ trong môi trường kiểm soát, tránh truyền giao không cần thiết, giới hạn thao tác khi sử dụng, sao lưu có mục đích và hủy bỏ mọi bản sao khi hết nhu cầu. Mã hóa khi lưu trữ chỉ là một lớp bảo vệ; quyền truy cập, bảo vệ đầu cuối, giám sát và quy trình ứng cứu cũng quan trọng không kém.

Khi khóa bị lộ, chứng chỉ có thể vẫn mang chữ ký CA hợp lệ nhưng không còn an toàn để tin cậy. Tổ chức cần phối hợp hạn chế sử dụng khóa, thu hồi chứng chỉ, cấp khóa thay thế, xử lý bản sao và lưu bằng chứng sự cố. Một chương trình quản lý khóa có trách nhiệm rõ ràng và kiểm soát xuyên suốt vòng đời giúp duy trì độ tin cậy của xác thực bằng chứng chỉ số.
