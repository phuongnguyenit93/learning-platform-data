# Các chủ thể được xác thực: người dùng, thiết bị, máy chủ và dịch vụ

Xác thực bằng chứng chỉ số không chỉ dành cho máy chủ web. Trong một hệ thống có hạ tầng khóa công khai (PKI), chứng chỉ có thể đại diện cho người dùng, thiết bị, máy chủ hoặc một dịch vụ. Điều cần làm rõ là chứng chỉ đang xác nhận danh tính nào, bên nào kiểm tra chứng chỉ và bằng chứng nào cho thấy chủ thể đang kết nối thực sự kiểm soát khóa riêng tương ứng.

Bài học này trình bày các chủ thể thường gặp trong xác thực bằng chứng chỉ, cách xác minh danh tính của từng loại, và những điểm cần xem xét khi thiết kế chính sách tin cậy. Phạm vi là an toàn thông tin nói chung, áp dụng cho nhiều nền tảng và môi trường vận hành.

Sau bài học, bạn có thể:

- Phân biệt chứng chỉ đại diện cho người dùng, thiết bị, máy chủ và dịch vụ.
- Giải thích vai trò của tổ chức cấp chứng chỉ (CA), khóa công khai, khóa riêng và chuỗi tin cậy.
- Mô tả cách một bên xác minh chứng chỉ và bằng chứng sở hữu khóa riêng.
- Phân biệt xác thực danh tính với quyết định cấp quyền truy cập.
- Nhận diện rủi ro khi ánh xạ danh tính, cấp phát, lưu trữ và thu hồi chứng chỉ.

## 1. Chứng chỉ xác nhận điều gì?

Chứng chỉ số, thường theo định dạng X.509, liên kết một danh tính hoặc một số thuộc tính nhận dạng với khóa công khai. Chứng chỉ được CA ký để bên kiểm tra có thể xác minh rằng chứng chỉ được phát hành bởi một CA mà bên đó tin cậy và nội dung chứng chỉ không bị thay đổi sau khi ký.

Một chứng chỉ thường chứa các thông tin như:

- **Subject:** chủ thể được chứng chỉ đại diện. Cách biểu diễn có thể là tên phân biệt (Distinguished Name) hoặc thông tin nhận dạng trong phần mở rộng.
- **Subject Alternative Name (SAN):** tên DNS, địa chỉ IP, địa chỉ email, URI hoặc loại định danh khác tùy mục đích chứng chỉ.
- **Public key:** khóa công khai dùng để xác minh chữ ký hoặc thiết lập cơ chế mật mã phù hợp.
- **Issuer:** CA phát hành chứng chỉ.
- **Validity:** thời điểm bắt đầu và kết thúc hiệu lực.
- **Key Usage và Extended Key Usage (EKU):** giới hạn mục đích sử dụng khóa và chứng chỉ.
- **Basic Constraints:** xác định chứng chỉ có thể đại diện cho CA hay không và các giới hạn liên quan.
- **Serial number và thông tin thu hồi:** hỗ trợ nhận diện chứng chỉ và kiểm tra trạng thái thu hồi.

Chứng chỉ tự nó không chứng minh rằng người đang kết nối là chủ thể được nêu trong chứng chỉ. Trong quá trình xác thực, bên kết nối còn phải chứng minh quyền kiểm soát khóa riêng tương ứng, thường bằng cách ký một dữ liệu bắt tay hoặc phản hồi một thử thách mật mã. Khóa riêng không được gửi cho bên xác minh.

Do đó, cần phân biệt ba câu hỏi:

1. Chứng chỉ có được phát hành bởi một CA nằm trong chuỗi tin cậy được chấp nhận không?
2. Chứng chỉ có hợp lệ cho danh tính và mục đích kết nối hiện tại không?
3. Bên đang kết nối có chứng minh được quyền kiểm soát khóa riêng tương ứng không?

Chỉ khi các kiểm tra phù hợp đều đạt, hệ thống mới có cơ sở xác thực chủ thể theo chính sách đã đặt ra.

## 2. Người dùng: xác thực một cá nhân hoặc tài khoản

Chứng chỉ người dùng thường được cấp cho một cá nhân hoặc một tài khoản trong tổ chức. Chứng chỉ có thể được dùng để đăng nhập vào cổng nội bộ, truy cập mạng riêng, ký giao dịch hoặc xác thực với một hệ thống hỗ trợ chứng chỉ phía máy khách.

### Cách danh tính người dùng được liên kết

Quá trình cấp phát cần xác minh danh tính người nhận trước khi CA hoặc hệ thống cấp chứng chỉ phát hành chứng chỉ. Tùy mức bảo đảm, việc xác minh có thể dựa trên quy trình nhận diện trực tiếp, tài khoản tổ chức đã được kiểm soát, quy trình phê duyệt hoặc một phương thức xác minh danh tính khác.

Chứng chỉ có thể chứa tên, địa chỉ email, mã nhân viên hoặc một định danh trong Subject/SAN. Hệ thống xác thực sau đó ánh xạ thông tin đó sang một tài khoản nội bộ. Việc ánh xạ nên dựa trên định danh ổn định và duy nhất, có kiểm tra tính duy nhất, trạng thái tài khoản và phạm vi tổ chức. Chỉ dựa vào tên hiển thị hoặc email có thể gây nhầm lẫn khi tên thay đổi, địa chỉ được tái sử dụng hoặc có nhiều tài khoản trùng thông tin.

### Ví dụ luồng xác thực người dùng

1. Người dùng chọn chứng chỉ được cấp cho tài khoản của mình trong thiết bị hoặc kho chứng chỉ.
2. Hệ thống yêu cầu xác thực bằng chứng chỉ, chẳng hạn trong một phiên TLS có xác thực phía máy khách.
3. Thiết bị sử dụng khóa riêng để tạo chữ ký chứng minh quyền kiểm soát khóa; khóa riêng không rời khỏi nơi lưu trữ được bảo vệ.
4. Máy chủ kiểm tra chữ ký, chuỗi CA, thời hạn, mục đích sử dụng và trạng thái thu hồi theo chính sách.
5. Máy chủ ánh xạ định danh trong chứng chỉ sang tài khoản người dùng.
6. Sau khi xác thực thành công, hệ thống mới áp dụng chính sách cấp quyền cho tài khoản đó.

Chứng chỉ người dùng không tự động trao quyền quản trị. Một người dùng được xác thực đúng danh tính vẫn chỉ được truy cập tài nguyên mà chính sách phân quyền cho phép.

## 3. Thiết bị: xác thực một máy hoặc một tài sản được quản lý

Chứng chỉ thiết bị đại diện cho một thiết bị cụ thể như máy tính, điện thoại, thiết bị mạng, bộ điều khiển công nghiệp hoặc thiết bị IoT. Chứng chỉ giúp hệ thống phân biệt một thiết bị đã đăng ký với một thiết bị không rõ nguồn gốc.

### Danh tính thiết bị

Danh tính có thể gắn với mã tài sản, mã thiết bị, định danh phần cứng hoặc một định danh do hệ thống quản lý thiết bị cấp. Chứng chỉ thường được cài đặt trong kho khóa của thiết bị hoặc phần cứng bảo mật. Khi có thể, khóa riêng nên được tạo ngay trên thiết bị và được bảo vệ bởi phần cứng bảo mật, TPM, secure element hoặc cơ chế tương đương để hạn chế sao chép.

### Thiết bị chứng minh quyền kiểm soát khóa

Trong một kết nối có xác thực chứng chỉ, thiết bị trình chứng chỉ và thực hiện thao tác mật mã bằng khóa riêng. Bên xác minh kiểm tra chứng chỉ cùng chữ ký của thiết bị. Tùy chính sách, hệ thống còn kiểm tra thiết bị có đang được quản lý, còn được phép hoạt động, có đáp ứng trạng thái tuân thủ và chưa bị vô hiệu hóa hay không.

Ví dụ, một mạng doanh nghiệp có thể yêu cầu thiết bị trình chứng chỉ trước khi cho phép kết nối vào mạng nội bộ. Chứng chỉ cho biết thiết bị thuộc tổ chức và đã trải qua quy trình đăng ký; hệ thống quản lý thiết bị có thể cung cấp thêm thông tin về trạng thái cập nhật, mã hóa ổ đĩa hoặc cấu hình bảo mật. Những thuộc tính tuân thủ này là dữ liệu chính sách bổ sung, không nên suy ra chỉ từ việc chứng chỉ hợp lệ.

### Các rủi ro riêng

- Thiết bị bị mất hoặc bị đánh cắp trong khi khóa riêng chưa được bảo vệ đủ tốt.
- Một bản sao khóa riêng bị trích xuất và sử dụng trên thiết bị khác.
- Thiết bị đã ngừng sử dụng nhưng chứng chỉ vẫn còn hiệu lực.
- Mã định danh thiết bị bị tái sử dụng hoặc ánh xạ sai sang bản ghi tài sản.
- Quy trình cấp lại chứng chỉ không xác minh thiết bị đang yêu cầu đúng là thiết bị đã đăng ký.

Khi thiết bị bị mất, bị xâm nhập hoặc rời khỏi tổ chức, cần có quy trình vô hiệu hóa tài khoản thiết bị, thu hồi chứng chỉ hoặc chặn định danh tương ứng.

## 4. Máy chủ: xác thực đầu cuối mà người dùng đang kết nối

Chứng chỉ máy chủ thường được dùng để giúp trình duyệt, ứng dụng hoặc hệ thống khách xác minh rằng nó đang kết nối đến đúng máy chủ dự kiến. Trong HTTPS, máy chủ gửi chứng chỉ trong quá trình thiết lập TLS. Phía khách xác minh chuỗi chứng chỉ và kiểm tra tên máy chủ mà người dùng yêu cầu có khớp với định danh trong SAN hay không.

Ví dụ, khi truy cập `https://portal.example.com`, trình duyệt cần kiểm tra tên `portal.example.com` có khớp với một DNS SAN hợp lệ trong chứng chỉ. Một chứng chỉ được CA tin cậy ký nhưng chỉ chứa tên của máy chủ khác không đủ để xác thực máy chủ đích.

Các kiểm tra quan trọng gồm:

- Chuỗi chứng chỉ dẫn đến một trust anchor mà phía khách chấp nhận.
- Chữ ký của từng chứng chỉ trong chuỗi hợp lệ.
- Chứng chỉ còn trong thời hạn hiệu lực.
- SAN khớp với tên máy chủ hoặc định danh mà phía khách cần xác minh.
- Key Usage và EKU cho phép sử dụng chứng chỉ để xác thực máy chủ.
- Các giới hạn CA, chính sách chứng chỉ và trạng thái thu hồi phù hợp với chính sách tin cậy.

Tên Common Name (CN) không nên được dùng thay cho kiểm tra SAN trong các hệ thống hiện đại. Kiểm tra tên máy chủ là một phần thiết yếu của xác thực; chỉ kiểm tra chữ ký CA mà bỏ qua tên đích có thể khiến khách hàng chấp nhận chứng chỉ hợp lệ nhưng được cấp cho một máy chủ khác.

Chứng chỉ máy chủ xác thực đầu cuối hoặc danh tính máy chủ theo tên đã công bố. Nó không chứng minh rằng toàn bộ ứng dụng phía sau an toàn, dữ liệu được xử lý đúng hoặc người vận hành máy chủ đáng tin trong mọi khía cạnh.

## 5. Dịch vụ: xác thực danh tính giữa các thành phần phần mềm

Trong kiến trúc có nhiều dịch vụ, một dịch vụ có thể gọi dịch vụ khác qua mạng. Chứng chỉ dịch vụ giúp bên nhận xác định workload hoặc thành phần đang kết nối. Cách này thường được gọi là xác thực hai chiều bằng TLS (mutual TLS, mTLS) khi cả máy khách và máy chủ đều trình chứng chỉ cho nhau.

### Định danh dịch vụ

Định danh dịch vụ nên phản ánh danh tính workload ổn định trong một phạm vi quản lý. Ví dụ, một URI SAN có thể biểu diễn tên dịch vụ theo miền định danh của tổ chức. Một DNS SAN có thể được dùng khi danh tính dịch vụ được gắn với tên DNS. Chính sách cần xác định rõ định dạng định danh nào được chấp nhận và cách ánh xạ nó sang service account, workload hoặc vai trò.

Không nên dựa vào địa chỉ IP đơn thuần làm danh tính lâu dài nếu địa chỉ có thể thay đổi hoặc được tái sử dụng. Cũng không nên cho phép một chứng chỉ có định danh quá rộng đại diện cho nhiều dịch vụ nếu không có lý do và kiểm soát rõ ràng.

### Luồng mTLS giữa hai dịch vụ

```text
Dịch vụ A (client)                         Dịch vụ B (server)
      |                                          |
      |------ yêu cầu kết nối TLS -------------->|
      |<----- chứng chỉ máy chủ ----------------|
      |                                          |
      | xác minh CA, thời hạn, SAN, EKU          |
      |                                          |
      |------ chứng chỉ máy khách -------------->|
      |                                          | xác minh CA, SAN, EKU,
      |                                          | trạng thái và chính sách
      |------ bằng chứng sở hữu khóa riêng ----->|
      |<----- kết quả bắt tay TLS ---------------|
      |                                          |
      |------ yêu cầu ứng dụng đã xác thực ----->|
```

Trong luồng này, dịch vụ A xác minh danh tính máy chủ B; dịch vụ B xác minh danh tính máy khách A. Sau khi bắt tay thành công, dịch vụ B vẫn phải kiểm tra quyền của A đối với API hoặc tài nguyên được yêu cầu. Xác thực mTLS trả lời “dịch vụ nào đang kết nối”; phân quyền trả lời “dịch vụ đó được phép làm gì”.

### Quản lý vòng đời danh tính dịch vụ

- Cấp chứng chỉ tự động cho workload đã được xác minh danh tính.
- Giới hạn thời gian sống và phạm vi sử dụng của chứng chỉ.
- Gia hạn trước khi hết hạn để tránh gián đoạn dịch vụ.
- Thu hồi hoặc vô hiệu hóa danh tính khi workload bị xóa, xâm nhập hoặc chuyển quyền sở hữu.
- Tránh dùng chung một khóa riêng cho nhiều dịch vụ độc lập.
- Theo dõi việc cấp phát, gia hạn, thu hồi và các lần xác thực thất bại.

## 6. So sánh bốn loại chủ thể

| Chủ thể | Chứng chỉ đại diện cho | Bên thường xác minh | Ví dụ sử dụng |
|---|---|---|---|
| Người dùng | Cá nhân hoặc tài khoản | Cổng truy cập, VPN, ứng dụng doanh nghiệp | Đăng nhập bằng chứng chỉ người dùng |
| Thiết bị | Máy hoặc tài sản được đăng ký | Mạng doanh nghiệp, hệ thống quản lý thiết bị | Xác thực thiết bị trước khi cấp kết nối |
| Máy chủ | Đầu cuối dịch vụ theo tên DNS/IP hoặc định danh được công bố | Trình duyệt, ứng dụng khách, máy chủ khác | HTTPS/TLS xác thực máy chủ |
| Dịch vụ | Workload hoặc thành phần trong hệ thống | Dịch vụ ngang hàng, gateway, service mesh | mTLS giữa các dịch vụ |

Điểm khác nhau chủ yếu nằm ở quy trình cấp phát, loại định danh trong chứng chỉ, nơi lưu khóa riêng, bên xác minh và chính sách phân quyền sau xác thực. Cả bốn loại đều cần kiểm tra chuỗi tin cậy, thời hạn, mục đích sử dụng và bằng chứng kiểm soát khóa riêng.

## 7. Chuỗi tin cậy và quy trình xác minh chung

Một bên xác minh chứng chỉ thường thực hiện các bước sau, với thứ tự và chi tiết phụ thuộc vào giao thức và chính sách triển khai:

1. **Nhận chứng chỉ:** nhận chứng chỉ của chủ thể qua giao thức xác thực.
2. **Xây dựng đường dẫn chứng chỉ:** tìm chuỗi từ chứng chỉ chủ thể qua các CA trung gian đến trust anchor được cấu hình.
3. **Kiểm tra chữ ký và giới hạn:** xác minh chữ ký, Basic Constraints, Key Usage, EKU và các chính sách liên quan trên đường dẫn.
4. **Kiểm tra thời hạn:** xác nhận thời điểm hiện tại nằm trong khoảng hiệu lực; đồng hồ hệ thống cần được đồng bộ đáng tin cậy.
5. **Kiểm tra định danh:** so khớp DNS SAN, URI SAN, email hoặc định danh theo loại chủ thể và mục đích xác thực.
6. **Kiểm tra trạng thái:** xem xét CRL, OCSP hoặc cơ chế trạng thái khác theo chính sách; nếu không thể kiểm tra trạng thái, hệ thống cần có quy tắc rõ ràng về việc tiếp tục hay từ chối.
7. **Xác minh quyền kiểm soát khóa:** kiểm tra chữ ký hoặc bằng chứng mật mã trong phiên kết nối để xác nhận bên đang kết nối có khóa riêng tương ứng.
8. **Ánh xạ danh tính:** chuyển định danh đã xác minh thành principal, tài khoản hoặc workload nội bộ.
9. **Phân quyền:** áp dụng chính sách truy cập dựa trên principal, tài nguyên, hành động, ngữ cảnh và trạng thái cần thiết.

Việc tin cậy một CA gốc không có nghĩa là chấp nhận mọi chứng chỉ mà CA đó có thể phát hành cho mọi mục đích. Trust store, CA trung gian, chính sách cấp phát, EKU, SAN và quy tắc ánh xạ danh tính phải được cấu hình phù hợp với từng vai trò.

## 8. Xác thực không đồng nghĩa với phân quyền

Đây là một ranh giới thiết kế quan trọng:

- **Xác thực (authentication):** xác minh chủ thể đang kết nối là ai hoặc đại diện cho danh tính nào, dựa trên chứng chỉ và bằng chứng kiểm soát khóa.
- **Phân quyền (authorization):** quyết định chủ thể đã xác thực được phép thực hiện hành động nào trên tài nguyên nào.

Ví dụ, chứng chỉ xác nhận một dịch vụ có định danh `inventory-api` đã kết nối thành công. Chính sách có thể cho phép dịch vụ đó đọc dữ liệu tồn kho nhưng không được sửa cấu hình thanh toán. Không nên cấp quyền chỉ vì chứng chỉ được ký bởi một CA nội bộ; phải ánh xạ danh tính cụ thể và áp dụng quyền tối thiểu cần thiết.

Một người dùng có chứng chỉ hợp lệ vẫn có thể bị từ chối nếu tài khoản đã khóa, đã rời tổ chức, không có quyền với tài nguyên hoặc phiên đăng nhập không đáp ứng chính sách bổ sung. Tương tự, chứng chỉ thiết bị hợp lệ không chứng minh thiết bị hiện đang tuân thủ mọi yêu cầu bảo mật.

## 9. Rủi ro và biện pháp kiểm soát

| Rủi ro | Tác động | Biện pháp kiểm soát |
|---|---|---|
| Khóa riêng bị đánh cắp | Kẻ tấn công có thể giả mạo chủ thể trong phạm vi chứng chỉ | Lưu khóa trong kho bảo vệ, TPM/HSM/secure element; giới hạn quyền truy cập và theo dõi sử dụng |
| CA cấp sai chứng chỉ | Danh tính không đúng được hệ thống tin cậy chấp nhận | Kiểm soát quy trình đăng ký, xác minh danh tính, phê duyệt và phân quyền CA |
| Kiểm tra SAN hoặc mục đích sai | Chấp nhận chứng chỉ cho sai máy chủ hoặc sai vai trò | Kiểm tra định danh và EKU đúng theo loại kết nối |
| Không kiểm tra thu hồi | Chứng chỉ bị lộ hoặc không còn được phép vẫn có thể được chấp nhận | Có quy trình CRL/OCSP, thời hạn ngắn và chính sách xử lý khi không truy vấn được trạng thái |
| Ánh xạ danh tính yếu | Chứng chỉ hợp lệ gắn nhầm tài khoản hoặc vai trò | Dùng định danh duy nhất, kiểm tra trạng thái và kiểm soát thay đổi ánh xạ |
| Chứng chỉ hết hạn | Kết nối hợp lệ bị gián đoạn hoặc hệ thống có xu hướng bỏ qua kiểm tra | Giám sát thời hạn, cảnh báo và tự động gia hạn |
| Chứng chỉ dùng chung | Khó quy trách nhiệm và tăng phạm vi ảnh hưởng khi lộ khóa | Cấp định danh/khóa riêng theo chủ thể hoặc workload |
| Bỏ qua xác thực khi có lỗi | Cho phép truy cập khi kiểm tra chứng chỉ thất bại | Thiết kế fail-closed cho các đường truy cập cần xác thực bắt buộc |

Không phải mọi tình huống đều cần cùng mức kiểm soát. Hệ thống cần phân loại mức độ nhạy cảm của tài nguyên, hậu quả khi giả mạo chủ thể và khả năng vận hành PKI để chọn thời hạn chứng chỉ, cơ chế bảo vệ khóa, kiểm tra thu hồi và quy trình ứng cứu phù hợp.

## 10. Checklist thiết kế và vận hành

Trước khi đưa xác thực bằng chứng chỉ vào sử dụng, hãy xác nhận các câu hỏi sau:

### Danh tính và cấp phát

- [ ] Đã xác định rõ chứng chỉ đại diện cho người dùng, thiết bị, máy chủ hay dịch vụ.
- [ ] Quy trình đăng ký xác minh đúng chủ thể trước khi cấp chứng chỉ.
- [ ] Định danh trong Subject/SAN là duy nhất, có ý nghĩa và phù hợp với mục đích sử dụng.
- [ ] Quy trình cấp lại, gia hạn, thay thế và thu hồi đã được xác định.

### Khóa và chứng chỉ

- [ ] Khóa riêng được tạo, lưu và sử dụng trong môi trường được bảo vệ phù hợp.
- [ ] Chứng chỉ có thời hạn và mục đích sử dụng phù hợp; Key Usage/EKU được kiểm tra.
- [ ] Trust store chỉ chứa CA cần thiết; quyền phát hành chứng chỉ được giới hạn.
- [ ] Có quy trình xử lý khi khóa bị lộ hoặc CA bị xâm nhập.

### Xác minh và phân quyền

- [ ] Chuỗi tin cậy, chữ ký, thời hạn và định danh được kiểm tra đầy đủ.
- [ ] Bằng chứng kiểm soát khóa riêng được xác minh trong giao thức.
- [ ] Trạng thái thu hồi được kiểm tra theo chính sách đã công bố.
- [ ] Danh tính chứng chỉ được ánh xạ chính xác sang tài khoản hoặc principal.
- [ ] Quyền truy cập được cấp riêng theo nguyên tắc quyền tối thiểu.

### Vận hành và kiểm thử

- [ ] Có giám sát chứng chỉ sắp hết hạn và lỗi gia hạn.
- [ ] Có nhật ký đủ để điều tra xác thực thành công/thất bại mà không ghi lộ khóa riêng hoặc bí mật.
- [ ] Đã kiểm thử chứng chỉ hợp lệ, hết hạn, sai CA, sai SAN, sai EKU và bị thu hồi.
- [ ] Đã kiểm thử khóa không chứng minh được quyền kiểm soát hoặc chữ ký không hợp lệ.
- [ ] Đã kiểm thử tài khoản/thiết bị/dịch vụ bị vô hiệu hóa sau khi chứng chỉ được cấp.
- [ ] Đã xác định hành vi khi dịch vụ kiểm tra trạng thái chứng chỉ không khả dụng.

## 11. Các tình huống tự đánh giá

**Tình huống 1: Chứng chỉ máy chủ được ký bởi CA tin cậy nhưng SAN không khớp tên miền người dùng truy cập.** Có nên chấp nhận không?

Không. Chữ ký CA hợp lệ chỉ xác nhận đường dẫn tin cậy; nó không chứng minh chứng chỉ đại diện cho đúng máy chủ đích. Phía khách phải từ chối vì kiểm tra định danh không đạt.

**Tình huống 2: Một thiết bị có chứng chỉ còn hạn nhưng đã bị đánh cắp.** Chứng chỉ còn hiệu lực có đủ để cho phép kết nối không?

Không. Trạng thái vận hành và nguy cơ khóa riêng bị lộ phải được xem xét. Tổ chức cần vô hiệu hóa danh tính thiết bị và thu hồi hoặc chặn chứng chỉ theo quy trình ứng cứu.

**Tình huống 3: Hai dịch vụ xác thực mTLS thành công.** Dịch vụ gọi có thể truy cập mọi API của dịch vụ nhận không?

Không. mTLS xác thực danh tính hai đầu. Dịch vụ nhận vẫn phải kiểm tra quyền của danh tính gọi đối với từng tài nguyên và hành động.

**Tình huống 4: Người dùng có chứng chỉ hợp lệ nhưng tài khoản đã bị khóa.** Có nên cho đăng nhập không?

Không. Chứng chỉ có thể vẫn hợp lệ về mặt mật mã, nhưng ánh xạ tài khoản và chính sách trạng thái phải từ chối chủ thể đã bị khóa.

## 12. Kết luận

Chứng chỉ số có thể đại diện cho người dùng, thiết bị, máy chủ hoặc dịch vụ. Điểm chung là bên xác minh phải kiểm tra chuỗi tin cậy, thời hạn, mục đích sử dụng, định danh và bằng chứng kiểm soát khóa riêng. Điểm khác biệt nằm ở cách đăng ký chủ thể, cách biểu diễn định danh, nơi bảo vệ khóa và chính sách vận hành.

Thiết kế an toàn cần tách xác thực khỏi phân quyền, quản lý vòng đời chứng chỉ từ cấp phát đến thu hồi, và kiểm thử cả trường hợp chứng chỉ sai lẫn trạng thái chủ thể thay đổi. Khi xác định rõ chứng chỉ đang đại diện cho ai, bên nào xác minh và quyền nào được cấp sau xác thực, hệ thống có thể dùng PKI nhất quán cho cả người dùng, thiết bị, máy chủ và các dịch vụ.
