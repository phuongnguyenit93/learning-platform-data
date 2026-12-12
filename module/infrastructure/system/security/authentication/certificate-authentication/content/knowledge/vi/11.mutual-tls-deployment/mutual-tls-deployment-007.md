# Cấu hình chứng chỉ máy khách gửi và quyền sử dụng khóa riêng

Trong xác thực TLS hai chiều (mutual TLS hoặc mTLS), máy chủ yêu cầu máy khách trình chứng chỉ để chứng minh danh tính. Máy khách gửi chứng chỉ công khai và các chứng chỉ trung gian cần thiết; khóa riêng tương ứng vẫn được giữ ở phía máy khách. Trong quá trình bắt tay, máy khách dùng khóa riêng để tạo bằng chứng mật mã rằng nó đang kiểm soát khóa đó. Máy chủ xác minh bằng khóa công khai trong chứng chỉ và kiểm tra chứng chỉ theo chính sách tin cậy của mình.

Để mTLS hoạt động an toàn, chứng chỉ máy khách phải phù hợp với mục đích xác thực máy khách, được chọn đúng cho yêu cầu của máy chủ và liên kết với một danh tính mà máy chủ có thể kiểm tra. Đồng thời, tiến trình máy khách phải có quyền sử dụng đúng khóa riêng, nhưng quyền này cần được giới hạn ở đúng tài khoản hoặc thành phần được ủy quyền. Cấu hình chứng chỉ chính xác mà không bảo vệ khóa riêng vẫn có thể dẫn đến mạo danh; bảo vệ khóa riêng tốt nhưng gửi sai chứng chỉ cũng khiến xác thực thất bại.

Bài học trình bày các nguyên tắc triển khai mTLS ở mức bảo mật tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Vai trò của chứng chỉ máy khách trong mTLS

Trong TLS thông thường có xác thực máy chủ, máy khách xác minh chứng chỉ của máy chủ để chắc chắn đang kết nối đến dịch vụ dự định truy cập. Với mTLS, máy chủ cũng yêu cầu máy khách chứng minh danh tính bằng chứng chỉ. Hai bên xác minh chứng chỉ theo các chính sách và kho tin cậy tương ứng.

Hai hướng xác thực có vai trò riêng:

| Hướng xác thực | Bên trình chứng chỉ | Bên xác minh | Mục đích |
| --- | --- | --- | --- |
| Máy chủ | Máy chủ | Máy khách | Xác minh dịch vụ mà máy khách đang kết nối. |
| Máy khách | Máy khách | Máy chủ | Xác minh người dùng, thiết bị hoặc workload đang kết nối. |

Kho tin cậy dùng để xác minh máy chủ ở phía máy khách có thể khác kho tin cậy dùng để xác minh máy khách ở phía máy chủ. Ví dụ, máy khách có thể tin cậy các CA công cộng để xác minh dịch vụ bên ngoài, trong khi máy chủ chỉ chấp nhận chứng chỉ máy khách do CA nội bộ hoặc một nhóm CA được phê duyệt phát hành.

Chứng chỉ máy khách không tự cấp quyền truy cập vào mọi tài nguyên. Nó cung cấp danh tính mật mã theo chính sách chứng chỉ. Sau khi xác minh thành công, máy chủ vẫn cần ánh xạ danh tính sang tài khoản, thiết bị hoặc workload và áp dụng quy tắc phân quyền cho từng thao tác.

## 2. Chọn chứng chỉ máy khách phù hợp

Khi máy chủ muốn xác thực máy khách, nó gửi thông điệp yêu cầu chứng chỉ (`CertificateRequest`) trong quá trình bắt tay. Tùy phiên bản TLS và cấu hình, yêu cầu có thể chỉ ra một số thông tin để máy khách lựa chọn chứng chỉ, chẳng hạn:

- Các thuật toán chữ ký mà máy chủ chấp nhận.
- Các CA hoặc tên issuer được chấp nhận cho chứng chỉ máy khách.
- Các loại chứng chỉ hoặc định danh cần thiết theo giao thức.
- Các bộ lọc hoặc chính sách liên quan đến chứng chỉ, nếu phiên bản và cấu hình hỗ trợ.

Máy khách cần chọn chứng chỉ đáp ứng yêu cầu của máy chủ và chính sách cục bộ. Việc lựa chọn có thể dựa trên loại khóa, thuật toán chữ ký, chuỗi CA, thời hạn, mục đích sử dụng, danh tính và quyền của tiến trình đang kết nối.

Không nên gửi một chứng chỉ bất kỳ chỉ vì nó có sẵn trong kho chứng chỉ. Chứng chỉ cần đại diện đúng danh tính của máy khách trong ngữ cảnh hiện tại và có khóa riêng mà tiến trình được phép sử dụng.

### 2.1. Các thuộc tính cần kiểm tra khi chọn chứng chỉ

| Thuộc tính | Điều cần xác nhận |
| --- | --- |
| Subject hoặc SAN | Chứng chỉ đại diện đúng người dùng, thiết bị hoặc workload cần kết nối. |
| Issuer và chuỗi | Chuỗi có thể được máy chủ xây dựng đến CA mà máy chủ chấp nhận. |
| Validity | Chứng chỉ còn trong thời hạn hiệu lực. |
| Extended Key Usage | Nếu extension hiện diện và profile yêu cầu, có mục đích `clientAuth`. |
| Key Usage | Cho phép thao tác mật mã mà kiểu xác thực sử dụng; với xác thực dựa trên chữ ký, thường cần `digitalSignature` nếu KU được chỉ định. |
| Thuật toán và khóa | Đáp ứng thuật toán chữ ký, loại khóa và mức an toàn được hai bên chấp nhận. |
| Khóa riêng tương ứng | Máy khách có thể sử dụng khóa riêng khớp với khóa công khai trong chứng chỉ. |
| Trạng thái | Chứng chỉ chưa bị thu hồi và đáp ứng chính sách trạng thái của máy chủ. |

EKU `clientAuth` có OID `1.3.6.1.5.5.7.3.2`. Nếu chứng chỉ có EKU, bên xác minh cần áp dụng giới hạn mục đích được ghi trong extension. Chứng chỉ chỉ dành cho `serverAuth` không nên được dùng làm chứng chỉ máy khách nếu chính sách yêu cầu `clientAuth`.

### 2.2. Một danh tính, một chứng chỉ hay nhiều chứng chỉ?

Một chủ thể có thể có nhiều chứng chỉ cho các mục đích khác nhau, ví dụ chứng chỉ cho máy chủ, chứng chỉ cho máy khách và chứng chỉ ký dữ liệu. Tách chứng chỉ theo vai trò giúp giới hạn phạm vi sử dụng và giảm tác động khi một khóa bị lộ.

Không nên dùng cùng một khóa riêng cho nhiều vai trò chỉ để giảm số lượng khóa phải quản lý. Nếu khóa máy khách cũng được dùng để ký tài liệu hoặc xác thực máy chủ, việc thu hồi và điều tra sẽ phức tạp hơn. Profile riêng giúp xác định rõ SAN, KU, EKU, thời hạn và chính sách cho từng mục đích.

## 3. Chuỗi chứng chỉ máy khách được gửi như thế nào?

Máy khách thường gửi chứng chỉ đầu cuối của mình cùng các chứng chỉ CA trung gian cần thiết để máy chủ xây dựng đường dẫn. Máy khách không cần gửi khóa riêng. Root CA thường được quản lý trong trust store của máy chủ và không trở nên đáng tin chỉ vì máy khách gửi kèm.

Ví dụ chuỗi được gửi:

```text
Chứng chỉ máy khách
        |
        v
CA trung gian phát hành
        |
        v
Điểm neo tin cậy trong kho của máy chủ
```

Máy chủ kiểm tra chữ ký, thời hạn, giới hạn CA, mục đích sử dụng và các chính sách khác. Nếu máy khách bỏ thiếu chứng chỉ trung gian, máy chủ có thể không xây dựng được đường dẫn dù chứng chỉ đầu cuối còn hợp lệ. Nếu máy khách gửi một root CA lạ, máy chủ không được tự động thêm root đó vào kho tin cậy.

Máy chủ cũng cần xác minh danh tính trong chứng chỉ. Việc chuỗi nối được đến một CA đáng tin cậy không có nghĩa mọi danh tính do CA đó cấp đều được phép truy cập dịch vụ cụ thể.

## 4. Chứng minh máy khách kiểm soát khóa riêng

Chứng chỉ chứa khóa công khai, không chứa khóa riêng. Bất kỳ ai nhận được chứng chỉ đều có thể sao chép phần công khai; vì vậy chỉ gửi chứng chỉ không chứng minh người gửi đang kiểm soát khóa riêng.

Trong xác thực máy khách dựa trên chữ ký, máy khách dùng khóa riêng để ký dữ liệu bắt tay theo quy tắc TLS. Trong TLS 1.3, thông điệp `CertificateVerify` chứa chữ ký gắn với transcript và ngữ cảnh vai trò của bên gửi. Máy chủ dùng khóa công khai trong chứng chỉ máy khách để xác minh chữ ký. Trong các kiểu xác thực chứng chỉ có chữ ký của TLS 1.2, thông điệp `CertificateVerify` cũng cung cấp bằng chứng kiểm soát khóa riêng theo quy tắc của phiên bản đó.

Quy trình khái quát:

1. Máy chủ gửi `CertificateRequest`.
2. Máy khách chọn chứng chỉ phù hợp và gửi chứng chỉ cùng chuỗi cần thiết.
3. Máy khách dùng khóa riêng tương ứng để tạo chữ ký cho ngữ cảnh bắt tay theo giao thức.
4. Máy chủ xác minh chữ ký bằng khóa công khai trong chứng chỉ.
5. Máy chủ tiếp tục kiểm tra chuỗi, danh tính, mục đích, thời hạn và trạng thái chứng chỉ.

Khóa riêng không được truyền qua mạng trong quy trình này. Chỉ bằng chứng chữ ký được gửi. Nếu máy khách không có quyền sử dụng khóa riêng, không thể tạo bằng chứng hợp lệ và bắt tay xác thực máy khách sẽ thất bại.

### 4.1. Phân biệt proof of possession với quyền truy cập nghiệp vụ

Chữ ký `CertificateVerify` chứng minh máy khách đang kiểm soát khóa riêng tương ứng trong phiên. Nó không tự chứng minh người dùng có quyền đọc dữ liệu, gọi API quản trị hoặc thực hiện giao dịch tài chính.

Máy chủ cần ánh xạ danh tính đã xác minh sang chính sách phân quyền. Ví dụ, chứng chỉ có thể xác định một workload `payments-worker`, nhưng quyền gọi một thao tác cụ thể còn phụ thuộc vai trò, phạm vi, trạng thái workload và chính sách dịch vụ.

## 5. Khóa riêng của máy khách cần được bảo vệ ở đâu?

Khóa riêng có thể được lưu trong một tệp được bảo vệ, kho khóa do hệ thống quản lý, thẻ thông minh, phần tử bảo mật hoặc mô-đun bảo mật phần cứng (HSM). Cách lưu trữ ảnh hưởng đến cách cấp quyền sử dụng, khả năng sao lưu và nguy cơ khóa bị sao chép.

Một thiết kế cần xác định:

- Ai hoặc tiến trình nào là chủ sở hữu khóa?
- Khóa có thể xuất ra khỏi vùng lưu trữ hay chỉ được dùng thông qua thao tác mật mã?
- Những tiến trình nào được phép ký bằng khóa?
- Có cần yêu cầu người dùng hiện diện hoặc phê duyệt trước khi sử dụng không?
- Khóa được sao lưu, khôi phục, luân chuyển và thu hồi như thế nào?
- Làm thế nào phát hiện việc sử dụng khóa ngoài mục đích hoặc ngoài giờ vận hành?

Không phải mọi chứng chỉ máy khách đều cần HSM. Tuy nhiên, khóa có quyền truy cập rộng, đại diện cho dịch vụ quan trọng hoặc được dùng trong thời gian dài cần mức bảo vệ tương ứng với hậu quả khi bị lộ.

## 6. Quyền sử dụng khóa riêng theo danh tính tiến trình

Trong môi trường tự động, một dịch vụ thường chạy dưới một danh tính tiến trình hoặc tài khoản dịch vụ. Danh tính này cần được cấp quyền sử dụng đúng khóa máy khách.

Ví dụ, một tiến trình gọi API nội bộ có thể cần dùng khóa của workload để xác thực mTLS. Tiến trình ghi log, tiến trình giám sát hoặc một dịch vụ khác không cần đọc hoặc sử dụng khóa đó.

Nguyên tắc quyền tối thiểu áp dụng như sau:

1. Chỉ tài khoản hoặc tiến trình được chỉ định mới có quyền sử dụng khóa.
2. Nếu khóa được lưu thành tệp, quyền đọc phải được giới hạn; quyền ghi, xóa và thay thế cần được giới hạn riêng.
3. Quyền trên thư mục chứa khóa và các thư mục cha cũng phải được kiểm soát.
4. Tài khoản dịch vụ không nên có quyền quản trị toàn hệ thống chỉ để đọc khóa.
5. Không chia sẻ một tài khoản có quyền sử dụng khóa cho nhiều dịch vụ không liên quan.
6. Quyền cũ cần được thu hồi khi tiến trình, dịch vụ hoặc nhân sự không còn nhiệm vụ.

### 6.1. Phân biệt quyền đọc tệp với quyền sử dụng khóa

Nếu khóa được lưu dưới dạng tệp có thể xuất, quyền đọc tệp thường đồng nghĩa với khả năng lấy vật liệu khóa và sao chép nó. Với kho khóa hoặc phần cứng bảo mật, hệ thống có thể cho phép một tiến trình gọi thao tác ký mà không cho phép đọc hoặc xuất khóa riêng.

Hai mô hình có khác biệt:

| Mô hình | Quyền được cấp | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Khóa riêng dạng tệp | Đọc tệp để lấy hoặc nạp khóa vào tiến trình | Tệp hoặc bản sao có thể bị sao chép nếu tài khoản bị chiếm quyền. |
| Khóa không xuất được trong kho bảo mật | Gọi thao tác ký hoặc xác thực theo chính sách | Tiến trình được phép vẫn có thể bị lạm dụng để ký dữ liệu trái phép. |

Không xuất được khóa làm giảm nguy cơ lấy cắp vật liệu khóa, nhưng không loại bỏ rủi ro lạm dụng quyền ký. Cần kiểm soát nội dung được ký, danh tính tiến trình, mục đích sử dụng và tần suất thao tác.

### 6.2. Tránh nhúng khóa riêng vào gói phân phối

Không nên đóng gói khóa riêng dùng chung trong phần mềm máy khách, ảnh triển khai hoặc gói cài đặt được phân phối đến nhiều thiết bị. Người nhận có thể sao chép gói và trích xuất bí mật, khiến mọi bản cài đặt dùng chung danh tính bị ảnh hưởng.

Mỗi thiết bị hoặc workload nên tạo hoặc được cấp khóa riêng phù hợp với danh tính riêng. Nếu một khóa được dùng cho nhiều chủ thể, việc xác định chủ thể nào đã thực hiện thao tác và thu hồi riêng lẻ sẽ khó khăn.

## 7. Quyền sử dụng khóa trong môi trường người dùng và dịch vụ

Chứng chỉ máy khách có thể đại diện cho người dùng tương tác hoặc cho một dịch vụ tự động. Hai trường hợp cần chính sách sử dụng khóa khác nhau.

### 7.1. Máy khách đại diện cho người dùng

Với chứng chỉ cá nhân, khóa có thể nằm trong thiết bị hoặc kho khóa gắn với hồ sơ người dùng. Chính sách có thể yêu cầu xác nhận của người dùng, mã mở khóa, yếu tố hiện diện hoặc thiết bị bảo mật trước khi ký.

Không nên cho tài khoản người dùng khác hoặc tiến trình chạy nền không liên quan sử dụng khóa cá nhân. Khi người dùng rời tổ chức, thiết bị bị mất hoặc danh tính bị khóa, quyền sử dụng và chứng chỉ cần được xử lý theo quy trình thu hồi.

### 7.2. Máy khách đại diện cho dịch vụ hoặc workload

Với workload tự động, khóa thường được sử dụng bởi một tiến trình không có người dùng trực tiếp. Quyền cần gắn với danh tính workload và phạm vi triển khai cụ thể. Nếu nhiều bản sao của cùng dịch vụ cần xác thực, cần quyết định dùng danh tính riêng theo từng instance hay một danh tính dịch vụ chung có kiểm soát.

Danh tính dùng chung có thể đơn giản hóa vận hành nhưng làm giảm khả năng quy trách nhiệm và tăng phạm vi ảnh hưởng khi một bản sao bị xâm phạm. Danh tính riêng giúp thu hồi hoặc cô lập một instance dễ hơn, nhưng cần cơ chế cấp phát và kiểm kê phù hợp.

Không nên để tiến trình tự động đọc khóa từ vị trí mà người dùng hoặc workload khác có thể thay thế. Quyền thư mục, quyền kế thừa, đường dẫn và nguồn cung cấp khóa cần được kiểm tra cùng với danh tính tiến trình.

## 8. Chứng chỉ máy khách và chính sách phía máy chủ

Máy chủ mTLS cần cấu hình rõ các CA được phép phát hành chứng chỉ máy khách. Khi nhận chứng chỉ, máy chủ nên kiểm tra:

- Chuỗi chứng chỉ kết thúc tại trust anchor được máy chủ chấp nhận.
- Chứng chỉ còn hiệu lực tại thời điểm xác minh.
- Trạng thái thu hồi được kiểm tra theo chính sách.
- EKU và KU phù hợp với xác thực máy khách và thao tác chữ ký.
- Thuật toán và độ mạnh khóa đáp ứng chính sách.
- Danh tính trong Subject hoặc SAN có thể ánh xạ đến một chủ thể được quản lý.
- Chứng chỉ không thuộc môi trường, nhóm hoặc namespace bị cấm.

Máy chủ không nên chấp nhận mọi chứng chỉ từ mọi CA công cộng nếu mục tiêu là xác thực một tập thiết bị hoặc workload nội bộ. Trust store dành cho client authentication nên được giới hạn theo miền quản trị và loại danh tính cần chấp nhận.

### 8.1. Ánh xạ danh tính sau xác minh

Sau khi xác minh chứng chỉ, máy chủ cần quyết định danh tính đó tương ứng với thực thể nào trong hệ thống. Có thể dùng SAN, định danh URI, mã thiết bị hoặc một thuộc tính đã được CA xác minh. Việc ánh xạ cần tránh dựa trên trường có thể bị chủ thể tự khai mà không có kiểm tra.

Nếu hai chứng chỉ khác nhau cùng ánh xạ đến một tài khoản do cấu hình lỏng lẻo, một chứng chỉ bị lộ có thể tạo quyền như danh tính khác. Quy tắc ánh xạ cần rõ ràng, duy nhất trong phạm vi cần thiết và được kiểm thử với chứng chỉ giả, chứng chỉ hết hạn, chứng chỉ từ CA không được phép và định danh gần giống.

### 8.2. Xác thực khác với phân quyền

mTLS trả lời câu hỏi “đối tác đang kết nối là ai theo chính sách chứng chỉ?”. Phân quyền trả lời “đối tác đó được phép làm gì?”. Hai bước nên được tách biệt.

Ví dụ, một chứng chỉ hợp lệ của `inventory-agent` có thể cho phép kết nối đến cổng dịch vụ, nhưng không có nghĩa nó được phép đọc dữ liệu thanh toán hoặc quản lý tài khoản. Máy chủ cần kiểm tra quyền theo vai trò và tài nguyên ở mỗi thao tác phù hợp.

## 9. Quy trình cấu hình và triển khai chứng chỉ máy khách

Một quy trình tổng quát có thể gồm:

1. Xác định danh tính máy khách: người dùng, thiết bị hay workload.
2. Chọn certificate profile phù hợp, gồm SAN, EKU, KU, thuật toán và thời hạn.
3. Tạo khóa riêng tại nơi sẽ sử dụng khóa; ưu tiên nơi có khả năng bảo vệ và kiểm soát quyền phù hợp.
4. Tạo yêu cầu chứng chỉ chứa khóa công khai và các định danh được đề nghị.
5. Xác minh quyền yêu cầu các định danh và phát hành chứng chỉ theo profile.
6. Phân phối chứng chỉ cùng chuỗi trung gian cần thiết; giữ khóa riêng ở phía máy khách.
7. Cấp quyền sử dụng khóa cho đúng tài khoản hoặc tiến trình.
8. Cấu hình máy khách chọn chứng chỉ phù hợp với yêu cầu của máy chủ.
9. Cấu hình máy chủ trust store, chính sách xác minh và ánh xạ danh tính.
10. Kiểm thử bắt tay mTLS, kiểm tra log và xác nhận không có tiến trình không liên quan sử dụng được khóa.
11. Theo dõi thời hạn, trạng thái thu hồi, thay đổi quyền và các lần sử dụng khóa.

Quy trình triển khai nên có thể lặp lại và kiểm toán. Không nên xử lý khóa riêng qua kênh phân phối thông thường hoặc ghi khóa vào cấu hình, nhật ký hay gói hỗ trợ.

## 10. Luân chuyển, gia hạn và thu hồi khóa máy khách

Chứng chỉ máy khách có thời hạn và có thể cần thay mới trước khi hết hạn. Khóa riêng cũng có thể phải thay khi nghi ngờ bị lộ, khi thiết bị thay đổi hoặc khi chính sách yêu cầu luân chuyển định kỳ.

Quy trình luân chuyển nên:

- Xác minh lại danh tính và quyền của chủ thể trước khi cấp mới.
- Tạo khóa mới theo thuật toán và chính sách hiện hành.
- Cấp chứng chỉ mới với định danh và mục đích đúng.
- Xác nhận khóa riêng mới khớp khóa công khai trong chứng chỉ.
- Cập nhật tiến trình máy khách sang sử dụng cặp khóa mới.
- Thu hồi hoặc ngừng sử dụng chứng chỉ cũ theo kế hoạch.
- Xóa hoặc vô hiệu hóa bản sao khóa cũ theo quy trình phù hợp.
- Rà soát quyền truy cập và cập nhật kiểm kê.

Nếu khóa riêng bị lộ, chỉ cấp một chứng chỉ mới mà không thu hồi chứng chỉ cũ là chưa đủ. Bên xác minh có thể tiếp tục chấp nhận chứng chỉ cũ cho đến khi trạng thái thu hồi được cập nhật và kiểm tra đúng cách. Cần đánh giá phạm vi hệ thống đã chấp nhận chứng chỉ bị ảnh hưởng và thực hiện ứng phó sự cố tương ứng.

## 11. Các lỗi cấu hình thường gặp

| Lỗi | Hệ quả | Cách kiểm soát |
| --- | --- | --- |
| Gửi chứng chỉ máy chủ thay cho chứng chỉ máy khách | EKU hoặc danh tính không phù hợp yêu cầu xác thực máy khách. | Dùng profile có mục đích `clientAuth` theo chính sách. |
| Chọn chứng chỉ bất kỳ trong kho | Máy chủ có thể từ chối do CA, thuật toán, danh tính hoặc mục đích không khớp. | Lọc theo yêu cầu CertificateRequest và chính sách cục bộ. |
| Gửi thiếu chứng chỉ trung gian | Máy chủ không xây dựng được chuỗi tin cậy. | Gửi chứng chỉ đầu cuối và các intermediate cần thiết. |
| Gửi root lạ rồi kỳ vọng máy chủ tin cậy | Bên nhận có thể từ chối hoặc cấu hình tin cậy sai nếu tự động nhập root. | Quản lý trust anchor độc lập ở phía máy chủ. |
| Không cấp quyền sử dụng khóa cho tiến trình | Máy khách không tạo được chữ ký chứng minh kiểm soát khóa. | Cấp quyền tối thiểu cho đúng danh tính tiến trình. |
| Cấp quyền đọc/ghi khóa cho nhóm quá rộng | Khóa có thể bị sao chép hoặc thay thế. | Giới hạn ACL và kiểm soát cả thư mục cha. |
| Dùng chung một khóa giữa nhiều máy khách | Khó quy trách nhiệm và khó thu hồi riêng lẻ. | Dùng khóa riêng theo danh tính hoặc phạm vi được kiểm soát. |
| Nhúng khóa riêng trong gói cài đặt | Mọi nơi nhận gói có thể trích xuất khóa. | Tạo hoặc cấp khóa riêng cho từng chủ thể tại vùng bảo vệ. |
| Chỉ xác thực chứng chỉ mà bỏ qua phân quyền | Danh tính hợp lệ có thể thực hiện thao tác vượt quyền. | Ánh xạ danh tính và kiểm tra quyền ở tầng dịch vụ. |
| Không thu hồi chứng chỉ khi khóa bị lộ | Chứng chỉ cũ tiếp tục có thể bị chấp nhận. | Thu hồi, cập nhật trạng thái và kiểm tra lại toàn bộ phạm vi ảnh hưởng. |

## 12. Chẩn đoán khi mTLS thất bại

Khi xác thực máy khách thất bại, nên phân loại nguyên nhân theo từng bước:

1. **Không nhận được yêu cầu chứng chỉ:** máy chủ chưa bật hoặc chưa áp dụng chính sách yêu cầu client authentication cho kết nối đó.
2. **Không tìm được chứng chỉ phù hợp:** kho chứng chỉ không có chứng chỉ đúng CA, EKU, thuật toán hoặc danh tính.
3. **Không truy cập được khóa riêng:** tài khoản tiến trình thiếu quyền, khóa không khả dụng hoặc cơ chế bảo vệ yêu cầu xác nhận bổ sung.
4. **Không tạo được bằng chứng chữ ký:** khóa không khớp chứng chỉ, thuật toán không tương thích hoặc thao tác ký bị từ chối.
5. **Máy chủ không xây dựng được chuỗi:** thiếu intermediate, trust anchor không được chấp nhận hoặc chính sách CA không phù hợp.
6. **Máy chủ từ chối chứng chỉ:** chứng chỉ hết hạn, bị thu hồi, sai EKU/KU, thuật toán yếu hoặc danh tính không được ánh xạ.
7. **Xác thực thành công nhưng thao tác bị từ chối:** danh tính đã được xác minh nhưng không có quyền nghiệp vụ cần thiết.

Nhật ký nên ghi giai đoạn thất bại, mã lỗi, định danh chứng chỉ hoặc dấu vân tay, CA phát hành và danh tính tiến trình liên quan. Không ghi nội dung khóa riêng, passphrase hoặc bí mật mở khóa vào log. Không tắt xác minh chứng chỉ hoặc nới quyền khóa rộng rãi chỉ để làm cho kết nối thành công.

## 13. Ví dụ: workload gọi dịch vụ nội bộ bằng mTLS

Một workload `report-worker` cần gọi API nội bộ. Tổ chức cấp chứng chỉ máy khách có URI SAN đại diện cho workload, EKU `clientAuth` và KU phù hợp với thao tác chữ ký trong TLS. Khóa riêng được tạo và lưu trong vùng bảo vệ mà chỉ tiến trình `report-worker` có quyền sử dụng.

Quá trình diễn ra:

1. Workload kết nối đến API và xác minh chứng chỉ máy chủ theo trust store của nó.
2. API gửi yêu cầu chứng chỉ máy khách với các thuật toán và CA được chấp nhận.
3. Workload chọn chứng chỉ có URI SAN phù hợp, chuỗi được API tin cậy và khóa riêng sẵn sàng.
4. Workload gửi chứng chỉ cùng intermediate cần thiết.
5. Workload ký dữ liệu bắt tay bằng khóa riêng; khóa không rời vùng lưu trữ bảo vệ.
6. API xác minh chữ ký, chuỗi chứng chỉ, thời hạn, EKU/KU, trạng thái và danh tính workload.
7. API ánh xạ URI SAN sang hồ sơ `report-worker` và kiểm tra quyền gọi endpoint được yêu cầu.
8. Nếu tất cả điều kiện đạt, kết nối mTLS hoàn tất và API cho phép các thao tác nằm trong phạm vi quyền.

Nếu tiến trình khác trên cùng môi trường cố sử dụng khóa, quyền truy cập phải bị từ chối. Nếu chứng chỉ hợp lệ nhưng URI SAN ánh xạ đến workload không có quyền gọi API, máy chủ vẫn từ chối thao tác ở bước phân quyền.

## 14. Danh sách kiểm tra triển khai

Trước khi đưa mTLS client authentication vào vận hành, hãy xác nhận:

1. Loại chủ thể và danh tính máy khách được xác định rõ.
2. Chứng chỉ có SAN hoặc thuộc tính danh tính phù hợp với quy tắc ánh xạ.
3. EKU cho phép `clientAuth` khi profile yêu cầu; KU cho phép thao tác mật mã thực tế.
4. Thuật toán, khóa và thời hạn đáp ứng chính sách.
5. Máy khách chọn đúng chứng chỉ theo CertificateRequest và chính sách cục bộ.
6. Máy khách gửi chuỗi cần thiết nhưng không gửi khóa riêng.
7. Máy chủ quản lý trust anchor riêng và xác minh chuỗi, trạng thái, danh tính và mục đích.
8. Máy khách chứng minh kiểm soát khóa riêng bằng cơ chế chữ ký của TLS.
9. Chỉ đúng tài khoản hoặc tiến trình được phép sử dụng khóa.
10. Quyền đọc, ghi, xóa, thay thế và quyền thư mục được giới hạn; bản sao lưu cũng được bảo vệ.
11. Khóa không bị nhúng trong gói phân phối hoặc chia sẻ không cần thiết giữa các chủ thể.
12. Danh tính chứng chỉ được ánh xạ sang quyền nghiệp vụ riêng biệt.
13. Có quy trình cấp mới, gia hạn, luân chuyển, thu hồi và xử lý khi khóa bị lộ.
14. Nhật ký hỗ trợ chẩn đoán nhưng không chứa khóa riêng hoặc bí mật mở khóa.
15. Đã kiểm thử cả trường hợp thành công, chứng chỉ sai, khóa không truy cập được, chuỗi thiếu và danh tính không có quyền.

Chứng chỉ máy khách xác định danh tính mật mã được trình bày trong mTLS; bằng chứng chữ ký xác nhận máy khách đang kiểm soát khóa riêng tương ứng. Để xác thực có ý nghĩa, chứng chỉ phải đúng mục đích và chuỗi được máy chủ tin cậy, còn khóa riêng phải chỉ được sử dụng bởi chủ thể được ủy quyền. Khi kết hợp chọn chứng chỉ đúng, quản lý quyền khóa tối thiểu, xác minh danh tính và phân quyền riêng biệt, mTLS có thể xác thực thiết bị hoặc dịch vụ một cách nhất quán mà vẫn giới hạn tác động khi một thành phần bị xâm phạm.
