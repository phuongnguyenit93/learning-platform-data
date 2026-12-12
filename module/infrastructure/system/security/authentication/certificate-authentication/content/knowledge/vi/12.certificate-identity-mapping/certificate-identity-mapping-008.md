# Nhiều chứng chỉ và khóa khác nhau có thể đại diện cho cùng một chủ thể

Một chủ thể có thể cần nhiều chứng chỉ và nhiều cặp khóa trong suốt vòng đời hoạt động. Một nhân viên có thể dùng một chứng chỉ cho xác thực người dùng và một chứng chỉ khác cho ký số. Một dịch vụ có thể có chứng chỉ riêng cho từng môi trường, từng endpoint hoặc từng workload. Khi xoay vòng khóa, chứng chỉ mới có thể được cấp trước khi chứng chỉ cũ hết hạn để tránh gián đoạn. Trong những trường hợp này, nhiều credential khác nhau có thể cùng đại diện cho một chủ thể nghiệp vụ.

Điều quan trọng là phân biệt **chủ thể**, **principal**, **chứng chỉ** và **cặp khóa**. Chúng có quan hệ nhưng không phải một đối tượng. Chứng chỉ là một credential được CA ký; cặp khóa chứng minh quyền kiểm soát mật mã; principal là danh tính chuẩn mà hệ thống dùng trong chính sách truy cập. Một principal có thể liên kết với nhiều chứng chỉ và khóa, nhưng mỗi credential vẫn cần được nhận diện, đánh giá và quản lý riêng.

Nếu hệ thống gộp mọi chứng chỉ có cùng tên thành một danh tính mà không kiểm tra nguồn và phạm vi, kẻ tấn công có thể lợi dụng tên trùng hoặc chứng chỉ sai mục đích. Nếu hệ thống tạo principal mới cho mỗi chứng chỉ mà không có quy tắc liên kết, việc đổi chứng chỉ có thể làm mất lịch sử, quyền hoặc khả năng kiểm toán. Bài học này trình bày cách mô hình hóa quan hệ một chủ thể với nhiều credential, cách ánh xạ an toàn, quản lý vòng đời và xử lý các trường hợp thay khóa, thu hồi hoặc nhiều CA. Nội dung thuộc phạm vi security chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Phân biệt chủ thể, principal, chứng chỉ và khóa

Bốn khái niệm cần được quản lý riêng:

- **Chủ thể (subject):** người, tổ chức, thiết bị, dịch vụ hoặc workload mà tổ chức muốn nhận diện.
- **Principal:** danh tính chuẩn hóa trong miền quản trị, được dùng để gắn quyền, quan hệ và nhật ký.
- **Chứng chỉ (certificate):** credential được CA ký, liên kết một khóa công khai với danh tính hoặc thuộc tính theo chính sách.
- **Cặp khóa (key pair):** khóa công khai và khóa riêng có quan hệ toán học; khóa riêng được dùng để chứng minh quyền kiểm soát hoặc thực hiện thao tác mật mã.

Một chứng chỉ không phải là chủ thể. Chứng chỉ có thể hết hạn, bị thu hồi hoặc được thay thế trong khi chủ thể vẫn tồn tại. Một khóa cũng không phải là danh tính. Khóa có thể được thay mới mà không thay đổi chủ thể hoặc principal.

| Đối tượng | Định danh thường dùng | Có thể thay đổi mà không đổi chủ thể? |
|---|---|---|
| Chủ thể | Mã nhân viên, mã thiết bị, mã dịch vụ hoặc định danh pháp lý | Có thể thay thuộc tính, nhưng cần xác minh và lưu lịch sử |
| Principal | ID nội bộ ổn định trong miền quản trị | Thường nên giữ ổn định qua việc đổi credential |
| Chứng chỉ | Issuer + serial, fingerprint chứng chỉ | Có; gia hạn, cấp lại, thay CA hoặc thay thuộc tính |
| Khóa công khai | Định danh hoặc fingerprint SPKI | Có; khi xoay vòng hoặc thay khóa |
| Khóa riêng | Tham chiếu đến nơi bảo vệ khóa, không phải giá trị khóa | Có; cần bảo vệ và quản lý vòng đời riêng |

Một chủ thể có thể có nhiều principal trong những miền quản trị hoặc vai trò tách biệt nếu chính sách yêu cầu. Ngược lại, một principal có thể liên kết với nhiều chứng chỉ khi tổ chức có căn cứ xác nhận rằng các chứng chỉ đó cùng đại diện cho chủ thể đó.

## 2. Vì sao một chủ thể cần nhiều chứng chỉ?

Nhiều chứng chỉ có thể xuất hiện do nhu cầu nghiệp vụ, phân tách mục đích hoặc thay đổi kỹ thuật.

### 2.1. Phân tách mục đích sử dụng

Một chủ thể có thể dùng các chứng chỉ riêng cho:

- Xác thực người dùng hoặc thiết bị.
- Xác thực máy chủ hoặc dịch vụ.
- Ký tài liệu hoặc thông điệp.
- Bảo vệ dữ liệu theo một cơ chế mật mã.
- Giao tiếp với đối tác hoặc miền quản trị khác.
- Môi trường thử nghiệm và môi trường sản xuất.

Việc phân tách giúp giới hạn phạm vi ảnh hưởng. Nếu khóa dùng cho xác thực client bị lộ, khóa ký tài liệu có thể vẫn an toàn nếu chúng độc lập và được quản lý riêng.

### 2.2. Nhiều thiết bị hoặc workload

Một người có thể sử dụng nhiều thiết bị được quản lý. Mỗi thiết bị nên có credential riêng nếu thiết kế yêu cầu xác thực thiết bị. Tương tự, một dịch vụ lớn có thể gồm nhiều workload hoặc thành phần vận hành độc lập. Mỗi workload có thể cần chứng chỉ và khóa riêng để xác định chính xác thành phần đang kết nối.

Không nên sao chép cùng một khóa riêng đến nhiều thiết bị chỉ để đơn giản hóa cấp phát. Khi một thiết bị bị mất hoặc xâm phạm, khóa dùng chung làm tăng phạm vi ảnh hưởng và khiến việc thu hồi khó xác định.

### 2.3. Gia hạn và chuyển đổi

Chứng chỉ mới thường được phát hành trước khi chứng chỉ cũ hết hạn. Trong một khoảng chuyển tiếp, cả hai có thể cùng hợp lệ và cùng đại diện cho một principal. Việc duy trì song song có thể cần thiết để cập nhật nhiều endpoint mà không gây gián đoạn.

### 2.4. Nhiều CA hoặc miền tin cậy

Một chủ thể có thể có chứng chỉ do CA nội bộ cấp và một chứng chỉ khác do CA đối tác hoặc CA chuyên biệt cấp. Hai chứng chỉ chỉ nên được liên kết với cùng principal sau khi xác minh issuer, namespace, nguồn danh tính, mục đích và thỏa thuận tin cậy.

Cùng một tên Subject ở hai CA không đủ để chứng minh đó là cùng một chủ thể. Phải xét miền phát hành và quy trình xác minh đã tạo ra chứng chỉ.

## 3. Quan hệ một-nhiều giữa principal và credential

Mô hình quản lý nên biểu diễn một principal có thể liên kết với nhiều credential, và mỗi credential có trạng thái, mục đích, thời hạn cùng khóa riêng.

Ví dụ:

| Principal | Credential | Khóa công khai | Mục đích | Trạng thái |
|---|---|---|---|---|
| employee-204 | CERT-A | KEY-A | Xác thực người dùng | Đang hoạt động |
| employee-204 | CERT-B | KEY-B | Ký số | Đang hoạt động |
| employee-204 | CERT-C | KEY-C | Chứng chỉ cũ trong giai đoạn chuyển tiếp | Chờ gỡ bỏ |
| employee-204 | CERT-D | KEY-D | Xác thực trên thiết bị thứ hai | Đang hoạt động |

Các credential này cùng liên kết đến principal employee-204, nhưng không được coi là hoán đổi tự do. CERT-B chỉ được dùng cho mục đích ký nếu profile và chính sách cho phép; CERT-A không tự có quyền ký chỉ vì cùng principal.

Mô hình quan hệ có thể được hiểu như sau:

- Một principal có thể có nhiều credential.
- Mỗi credential gắn với một chứng chỉ cụ thể.
- Một chứng chỉ chứa một khóa công khai cụ thể.
- Một khóa công khai có thể xuất hiện trong nhiều chứng chỉ nếu được cấp lại hoặc chứng nhận bởi CA khác.
- Mỗi credential có một hoặc nhiều bản ghi triển khai hoặc thiết bị sử dụng theo chính sách.
- Một credential có thể bị thu hồi độc lập với các credential khác của principal.

### Vì sao không nên gộp mọi thứ vào một bản ghi?

Nếu chỉ lưu một trường chứng chỉ hiện tại trên hồ sơ principal, hệ thống có thể mất thông tin về credential cũ, credential chuyển tiếp, chứng chỉ ký và chứng chỉ xác thực. Khi điều tra sự cố, tổ chức sẽ khó biết khóa nào đã được dùng ở thời điểm nào.

Nên duy trì quan hệ có định danh riêng và lịch sử trạng thái. Principal là thực thể danh tính; credential là phương tiện xác thực hoặc thực hiện một mục đích mật mã cụ thể.

## 4. Cùng Subject không đồng nghĩa cùng chủ thể

Subject Distinguished Name (DN) có thể chứa tên tổ chức, đơn vị, tên chung hoặc thuộc tính khác. Tuy nhiên, giá trị Subject không nhất thiết duy nhất trên toàn bộ PKI.

Hai chứng chỉ có thể có Subject giống nhau nhưng được cấp cho hai chủ thể khác nhau. Ví dụ, hai tổ chức độc lập có thể cùng sử dụng tên hiển thị “Operations Service”. Một CA khác có thể cấp chứng chỉ với Subject trùng nhưng không có quan hệ tin cậy với CA đầu tiên.

Ngược lại, cùng một chủ thể có thể có Subject khác nhau giữa các chứng chỉ do:

- Tên pháp lý hoặc tên tổ chức được cập nhật.
- Cấu trúc DN thay đổi theo profile mới.
- Chứng chỉ mới dùng SAN làm định danh chính.
- Một chứng chỉ đại diện cho dịch vụ, chứng chỉ khác đại diện cho thiết bị.
- CA hoặc miền quản trị dùng quy ước đặt tên khác nhau.

Do đó, không nên dùng riêng Subject DN hoặc Common Name làm khóa liên kết principal.

### Các thuộc tính cần xem xét

| Thuộc tính | Vai trò | Giới hạn |
|---|---|---|
| Issuer | Xác định CA phát hành | Không nhận diện chủ thể duy nhất |
| Serial number | Nhận diện chứng chỉ trong phạm vi issuer | Không phải ID toàn cục nếu thiếu issuer |
| Certificate fingerprint | Nhận diện một bản chứng chỉ cụ thể | Thay đổi khi chứng chỉ thay đổi |
| SPKI fingerprint | Nhận diện khóa công khai được nhúng trong chứng chỉ | Không chứng minh chủ thể nếu thiếu nguồn và chính sách |
| Subject DN | Mô tả chủ thể theo chứng chỉ | Có thể trùng, thay đổi hoặc khác cách biểu diễn |
| SAN | Chứa các định danh theo kiểu được quy định | Cần xác minh theo giao thức và namespace |
| Certificate Policies / EKU | Giới hạn mục đích hoặc profile | Không tự tạo ra principal nội bộ |
| Nguồn danh tính | Liên kết chứng chỉ với hồ sơ chủ thể có thẩm quyền | Phải được xác minh và duy trì cập nhật |

Một ánh xạ an toàn thường dùng tổ hợp issuer hoặc miền tin cậy, định danh SAN đã xác minh, profile chứng chỉ và bản ghi chủ thể trong hệ thống quản lý danh tính.

## 5. Phân biệt fingerprint chứng chỉ và fingerprint khóa

Hai chứng chỉ có thể khác nhau nhưng chứa cùng khóa công khai. Ví dụ, CA cấp lại chứng chỉ với thời hạn mới hoặc một CA khác ký chứng chỉ cho cùng khóa công khai. Khi đó:

- Fingerprint chứng chỉ khác vì nội dung chứng chỉ khác.
- Issuer hoặc serial có thể khác.
- Thời hạn và extension có thể khác.
- Fingerprint SPKI có thể giống vì khóa công khai giống nhau.

Ngược lại, một chủ thể có thể được cấp chứng chỉ mới với cặp khóa mới. Khi đó fingerprint chứng chỉ và fingerprint SPKI đều thay đổi, nhưng principal có thể giữ nguyên nếu việc thay khóa được phê duyệt và xác minh đúng.

| Trường hợp | Fingerprint chứng chỉ | Fingerprint SPKI | Principal |
|---|---|---|---|
| Gia hạn chứng chỉ, giữ nguyên khóa | Thường thay đổi | Giữ nguyên | Có thể giữ nguyên |
| Thay khóa và cấp chứng chỉ mới | Thay đổi | Thay đổi | Có thể giữ nguyên |
| Cùng khóa được CA khác chứng nhận | Thay đổi | Có thể giữ nguyên | Chỉ liên kết nếu chính sách cho phép |
| Hai chứng chỉ cùng tên nhưng khác chủ thể | Khác nhau | Có thể khác hoặc trùng | Không được gộp chỉ vì tên giống |
| Một chủ thể có khóa riêng theo từng thiết bị | Khác nhau | Khác nhau | Có thể cùng principal hoặc principal con theo mô hình |

Fingerprint SPKI giúp nhận diện việc tái sử dụng khóa, nhưng không nên dùng nó làm định danh principal. Nếu một khóa bị lộ và đã được dùng trong nhiều chứng chỉ, tất cả các credential chứa khóa đó cần được rà soát.

### Tái sử dụng khóa khi cấp lại chứng chỉ

Giữ nguyên khóa khi gia hạn có thể giảm công việc triển khai, nhưng nó không tạo ra một ranh giới bảo mật mới. Nếu lý do thay chứng chỉ là nghi ngờ khóa bị xâm phạm, cấp chứng chỉ mới với cùng khóa không giải quyết được vấn đề.

Khi cần khôi phục bảo đảm sau sự cố khóa, phải tạo cặp khóa mới, phát hành chứng chỉ mới và xử lý tất cả credential cũ liên quan đến khóa đã bị nghi lộ.

## 6. Xây dựng quy tắc ánh xạ credential về principal

Ánh xạ cần có căn cứ, có thể kiểm toán và có phạm vi rõ. Không nên thực hiện bằng phép so sánh tên đơn giản.

Một quy trình tham khảo:

1. Xác minh chứng chỉ và đường dẫn đến trust anchor được chấp nhận.
2. Kiểm tra thời hạn, trạng thái thu hồi, Key Usage, EKU và Certificate Policies.
3. Đọc định danh phù hợp từ SAN hoặc profile.
4. Xác định miền phát hành và issuer được phép cho mục đích đó.
5. Tra cứu định danh trong nguồn danh tính có thẩm quyền.
6. Xác minh credential đã được đăng ký hoặc liên kết với chủ thể.
7. Kiểm tra trạng thái principal và credential.
8. Tạo ngữ cảnh xác thực chứa principal ID cùng credential ID.
9. Chuyển principal và thuộc tính đã xác minh sang bước authorization.

### Ví dụ ánh xạ

Một tổ chức có principal nội bộ cho dịch vụ đối soát:

- Principal: partner-b/reconciliation-service.
- Credential 1: chứng chỉ do CA đối tác cấp, dùng cho client authentication.
- Credential 2: chứng chỉ mới do CA chuyên biệt cấp trong giai đoạn chuyển đổi.
- Credential 3: chứng chỉ thiết bị dự phòng, dùng ở môi trường khôi phục.

Hệ thống chỉ liên kết ba credential nếu từng credential được xác minh theo profile và quy trình đăng ký đã phê duyệt. Nếu credential 3 thuộc một workload khác hoặc môi trường khác, có thể cần principal riêng dù chủ sở hữu nghiệp vụ giống nhau.

### Ánh xạ trực tiếp và ánh xạ qua registry

Có hai cách phổ biến:

- **Ánh xạ trực tiếp theo quy tắc:** issuer và SAN có cấu trúc rõ, namespace được quản lý, policy quy định principal tương ứng.
- **Ánh xạ qua registry:** một danh mục credential ghi rõ credential ID, fingerprint, principal ID, mục đích, trạng thái và thời hạn liên kết.

Registry hữu ích khi có nhiều CA, nhiều chứng chỉ, nhiều thiết bị hoặc quá trình chuyển đổi phức tạp. Nó giúp thu hồi một credential riêng mà không phải thay đổi principal nếu các credential khác vẫn hợp lệ.

## 7. Giữ lại ngữ cảnh credential sau khi ánh xạ

Khi nhiều credential cùng ánh xạ đến một principal, hệ thống không nên loại bỏ mọi thông tin về credential đã được dùng.

Ví dụ, cùng một nhân viên có:

- Chứng chỉ phần cứng trên thiết bị được quản lý.
- Chứng chỉ phần mềm trong môi trường hạn chế.
- Chứng chỉ ký số dùng cho một quy trình phê duyệt.

Nếu hệ thống chỉ giữ principal ID, nó có thể không phân biệt mức bảo đảm, thiết bị, mục đích hoặc trạng thái của credential. Chính sách có thể cần biết credential nào đã xác thực để quyết định có cho phép thao tác nhạy cảm hay không.

Một ngữ cảnh xác thực nên giữ các thông tin tối thiểu như:

- Principal ID đã chuẩn hóa.
- Credential ID hoặc fingerprint chứng chỉ.
- Issuer hoặc miền tin cậy.
- Fingerprint SPKI hoặc định danh khóa công khai khi cần.
- Mục đích và profile chứng chỉ.
- Loại chủ thể hoặc thiết bị liên quan.
- Thời điểm xác thực và kết quả kiểm tra trạng thái.
- Mức bảo đảm hoặc thuộc tính xác minh đã được chứng minh.

Không cần đưa toàn bộ chứng chỉ hoặc dữ liệu cá nhân vào mọi request. Chỉ giữ metadata cần cho quyết định và kiểm toán, đồng thời bảo vệ dữ liệu theo chính sách.

### Quyền có thể phụ thuộc credential

Cùng principal không có nghĩa mọi credential được cấp quyền giống nhau. Ví dụ:

- Chứng chỉ phần cứng đã đăng ký có thể được phép phê duyệt thao tác rủi ro cao.
- Chứng chỉ trên thiết bị chưa được quản lý chỉ được phép truy cập chức năng cơ bản.
- Chứng chỉ ký số không được dùng để xác thực client nếu profile không cho phép.
- Credential dự phòng chỉ được kích hoạt khi có quy trình khôi phục.

Chính sách cần xác định rõ khi nào quyền gắn với principal, khi nào cần xét thêm credential, thiết bị hoặc phương thức xác thực.

## 8. Phân tách credential theo mục đích và ranh giới bảo mật

Việc một chủ thể có nhiều chứng chỉ nên được dùng để phân tách rủi ro, không phải tạo ra một kho credential không kiểm soát.

Các nguyên tắc:

- Dùng cặp khóa riêng theo mục đích khi chính sách hoặc mô hình đe dọa yêu cầu.
- Không dùng chung khóa giữa ký số, xác thực client và các mục đích khác nếu không có cơ sở được phê duyệt.
- Phân tách chứng chỉ theo môi trường phát triển, thử nghiệm và sản xuất.
- Phân tách workload hoặc thiết bị khi chúng có quyền, vòng đời hoặc chủ sở hữu vận hành khác nhau.
- Giới hạn mỗi credential theo EKU, Key Usage, SAN và Certificate Policies.
- Không cấp credential dự phòng rộng quyền hơn credential chính chỉ để dễ phục hồi.
- Theo dõi quan hệ giữa các credential dùng cùng một khóa.

Nếu nhiều chứng chỉ dùng cùng một khóa riêng, việc thu hồi một chứng chỉ không loại bỏ khả năng sử dụng khóa qua các chứng chỉ khác. Vì vậy, hồ sơ cần nhận diện các chứng chỉ cùng SPKI và đánh giá phạm vi ảnh hưởng khi khóa bị lộ.

## 9. Cấp credential mới và chuyển đổi không gián đoạn

Khi thay chứng chỉ hoặc khóa, tổ chức thường cần một giai đoạn mà credential cũ và mới cùng tồn tại. Quá trình này phải được quản lý như một thay đổi có thời hạn.

Quy trình chuyển đổi tham khảo:

1. Xác định principal và credential hiện tại.
2. Xác nhận chủ sở hữu, mục đích và lý do thay đổi.
3. Tạo cặp khóa mới theo chính sách, nếu cần thay khóa.
4. Đăng ký credential mới và liên kết với principal đã được xác minh.
5. Phát hành chứng chỉ mới với profile, SAN, EKU và thời hạn phù hợp.
6. Cài đặt hoặc triển khai credential mới tại các vị trí được phê duyệt.
7. Kiểm tra handshake, xác minh định danh và quyền với credential mới.
8. Theo dõi tỷ lệ sử dụng credential mới và các lỗi còn lại.
9. Ngừng phát hành hoặc chấp nhận credential cũ theo kế hoạch.
10. Thu hồi hoặc hết hiệu lực credential cũ, gỡ bản triển khai và cập nhật registry.
11. Đóng thay đổi sau khi xác minh không còn phụ thuộc ngoài kế hoạch.

### Thời gian chồng lấn

Trong thời gian chuyển đổi, cả credential cũ và mới có thể cùng hợp lệ. Cần xác định:

- Thời điểm bắt đầu và kết thúc chấp nhận credential cũ.
- Những hệ thống nào đã nhận credential mới.
- Có cho phép cả hai credential thực hiện cùng hành động không?
- Credential nào được ưu tiên nếu cả hai cùng có mặt?
- Làm sao phát hiện credential cũ vẫn được dùng?
- Điều kiện dừng hoặc quay lui là gì?

Không nên để giai đoạn chồng lấn kéo dài vô thời hạn. Mỗi ngoại lệ cần có chủ sở hữu, lý do, thời hạn và biện pháp giảm thiểu.

## 10. Thu hồi một credential khác với vô hiệu hóa principal

Đây là điểm quan trọng khi một chủ thể có nhiều chứng chỉ.

**Thu hồi một chứng chỉ** thường loại bỏ một credential cụ thể. Các credential khác của cùng principal có thể tiếp tục hoạt động nếu chúng vẫn hợp lệ và chính sách cho phép.

**Vô hiệu hóa principal** chặn danh tính chủ thể ở cấp miền quản trị. Khi principal bị vô hiệu hóa, mọi credential ánh xạ đến principal đó cần bị từ chối, kể cả khi chứng chỉ vẫn còn hạn và chưa có thông tin thu hồi mới.

| Sự kiện | Hành động với credential | Hành động với principal |
|---|---|---|
| Một thiết bị bị mất | Thu hồi hoặc vô hiệu hóa credential của thiết bị | Có thể giữ principal người dùng nếu credential khác còn an toàn |
| Một khóa riêng bị lộ | Thu hồi mọi chứng chỉ dùng khóa đó, thay khóa | Đánh giá principal và các credential liên quan |
| Nhân viên rời tổ chức | Thu hồi hoặc vô hiệu hóa các credential của nhân viên | Vô hiệu hóa principal theo chính sách |
| Chứng chỉ hết hạn | Đánh dấu credential không còn hợp lệ | Principal có thể tiếp tục hoạt động với credential mới |
| Một credential bị cấp sai mục đích | Thu hồi credential đó và điều tra quy trình | Chỉ vô hiệu hóa principal nếu phạm vi sự cố yêu cầu |
| Đối tác kết thúc hợp tác | Thu hồi credential đối tác và gỡ trust liên quan | Vô hiệu hóa principal hoặc quan hệ đối tác |
| Chứng chỉ cũ trong quá trình rotation | Ngừng chấp nhận và gỡ bỏ theo kế hoạch | Giữ principal nếu credential mới đã được xác minh |

Nếu một khóa được tái sử dụng trong nhiều chứng chỉ, cần tìm tất cả chứng chỉ có cùng khóa công khai. Chỉ thu hồi một serial không bảo đảm các chứng chỉ khác dùng cùng khóa đã bị vô hiệu hóa.

### Chặn nhanh tại authorization layer

Trong một số sự cố, không thể chờ CRL hoặc OCSP cập nhật đến mọi bên xác minh. Hệ thống có thể vô hiệu hóa principal hoặc credential trong registry để chặn request mới ngay lập tức, đồng thời thực hiện thu hồi tại CA.

Hai lớp này bổ sung cho nhau:

- PKI revocation cập nhật trạng thái credential.
- Registry hoặc authorization store chặn principal/credential theo chính sách cục bộ.

Cần đồng bộ và kiểm toán hai hành động, tránh tình trạng chứng chỉ bị thu hồi nhưng registry vẫn cho phép, hoặc principal bị chặn nhưng credential cũ tiếp tục được chấp nhận ở một hệ thống khác.

## 11. Nhiều CA cùng cấp chứng chỉ cho một chủ thể

Một chủ thể có thể có chứng chỉ từ nhiều CA vì tổ chức đang chuyển đổi PKI, có nhiều miền tin cậy hoặc cần tương tác với đối tác. Việc liên kết các chứng chỉ đó về một principal cần thận trọng.

Trước khi chấp nhận chứng chỉ từ CA mới, cần xác minh:

- Trust anchor và đường dẫn của CA mới có được phê duyệt không?
- CA có được phép cấp loại credential và mục đích này không?
- Namespace SAN có được quản lý và không xung đột không?
- Nguồn danh tính đã xác nhận chủ thể như thế nào?
- Có thỏa thuận hoặc bằng chứng ủy quyền giữa các miền không?
- Credential mới có cùng mức bảo đảm với credential hiện tại không?
- Có cần principal riêng vì miền quản trị hoặc trách nhiệm khác nhau không?

Không được liên kết hai chứng chỉ chỉ vì Subject hoặc email giống nhau. Nếu một CA bị xâm phạm hoặc cấp sai, việc ánh xạ tự động về principal đang có có thể đưa credential giả vào một danh tính đã được tin cậy.

### Trust domain phải là một phần của quy tắc

Một định danh như “service-01” có thể tồn tại trong nhiều tổ chức. Registry cần lưu miền phát hành hoặc trust domain để tránh va chạm.

Ví dụ, hai credential có cùng SAN hiển thị nhưng một credential đến từ CA nội bộ và một credential đến từ CA đối tác. Chúng chỉ cùng principal khi có quy tắc liên kết được phê duyệt, không phải vì chuỗi định danh giống nhau.

## 12. Xử lý chứng chỉ cùng khóa nhưng khác thuộc tính

Có trường hợp một khóa công khai xuất hiện trong nhiều chứng chỉ. Điều này có thể xảy ra khi:

- Chứng chỉ được gia hạn nhưng giữ nguyên khóa.
- Một CA khác ký chứng chỉ cho cùng khóa.
- Chứng chỉ được phát hành với profile hoặc thời hạn khác.
- Chứng chỉ được dùng trong giai đoạn chuyển đổi.

Cần kiểm tra từng chứng chỉ riêng. Cùng SPKI không có nghĩa cùng issuer, cùng phạm vi, cùng thời hạn hoặc cùng mục đích. Một chứng chỉ có thể được phép dùng cho client authentication, chứng chỉ khác có thể chỉ dùng cho một mục đích khác.

Nếu khóa riêng tương ứng bị lộ, mọi chứng chỉ dựa trên khóa đó có thể bị ảnh hưởng, kể cả khi chỉ một chứng chỉ bị phát hiện hoặc thu hồi ban đầu. Đây là lý do cần liên kết chứng chỉ với khóa công khai trong inventory.

Không nên cấp nhiều chứng chỉ với cùng khóa chỉ để né giới hạn hoặc mở rộng quyền. Nếu mục đích khác nhau, hãy đánh giá việc tạo cặp khóa riêng và profile riêng.

## 13. Nhật ký và kiểm toán theo principal và credential

Khi nhiều credential cùng đại diện một principal, log cần giữ được cả hai cấp độ.

Một sự kiện xác thực hoặc truy cập nên ghi nhận tối thiểu:

- Principal ID đã chuẩn hóa.
- Credential ID hoặc fingerprint chứng chỉ.
- Issuer và serial number khi cần đối chiếu.
- Fingerprint SPKI hoặc mã tham chiếu khóa công khai nếu cần điều tra.
- Mục đích, EKU hoặc profile đã được xác minh.
- Thiết bị hoặc workload liên quan nếu được phép thu thập.
- Thời điểm xác thực và trạng thái credential.
- Action, resource và quyết định authorization.
- Mã policy hoặc phiên bản quy tắc được áp dụng.

Nhờ đó, tổ chức có thể trả lời: principal nào đã thực hiện hành động, credential nào đã được dùng và khóa nào có thể liên quan.

Không ghi khóa riêng, passphrase hoặc bí mật mở khóa vào log. Cũng không nên lưu dữ liệu cá nhân vượt quá nhu cầu kiểm toán. Fingerprint chứng chỉ và định danh credential cần được bảo vệ theo chính sách vì chúng có thể tiết lộ quan hệ giữa các hệ thống hoặc thiết bị.

## 14. Ví dụ: một chủ thể có ba credential

Một dịch vụ đối tác có principal nội bộ là partner-c/reconciliation. Trong quá trình vận hành, dịch vụ có ba credential:

| Credential | CA | Khóa | Mục đích | Trạng thái |
|---|---|---|---|---|
| CERT-OLD | CA đối tác cũ | KEY-OLD | Client authentication | Đang chuyển đổi |
| CERT-NEW | CA đối tác mới | KEY-NEW | Client authentication | Đang hoạt động |
| CERT-SIGN | CA chuyên biệt | KEY-SIGN | Ký thông điệp đối soát | Đang hoạt động |

Cả ba credential không tự động được coi là tương đương:

- CERT-OLD và CERT-NEW có thể cùng ánh xạ đến principal nếu quá trình chuyển đổi đã được phê duyệt.
- CERT-SIGN có thể cùng principal nghiệp vụ nhưng chỉ được dùng trong luồng ký thông điệp.
- KEY-OLD cần được xử lý khi kết thúc chuyển đổi.
- KEY-SIGN phải được bảo vệ riêng; việc CERT-NEW bị thu hồi không tự làm KEY-SIGN mất hiệu lực.
- Nếu KEY-OLD bị nghi lộ, cần rà soát mọi chứng chỉ chứa khóa đó và chặn credential liên quan.

Trong thời gian chồng lấn, hệ thống có thể chấp nhận CERT-OLD và CERT-NEW cho cùng principal nhưng vẫn giữ credential ID để kiểm toán. Sau khi tất cả endpoint chuyển sang CERT-NEW, CERT-OLD được ngừng chấp nhận, thu hồi hoặc hết hạn theo kế hoạch và gỡ khỏi các vị trí triển khai.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách kiểm soát |
|---|---|---|
| Dùng Subject DN làm ID principal duy nhất | Tên trùng hoặc thay đổi gây ánh xạ sai | Dùng principal ID ổn định và nguồn danh tính có thẩm quyền |
| Gộp mọi chứng chỉ của cùng CA | Credential của nhiều chủ thể có thể bị gộp | Ánh xạ theo issuer, SAN, profile và registry |
| Tạo principal mới cho mọi lần gia hạn | Mất lịch sử, quyền và liên kết kiểm toán | Giữ principal ổn định, tạo credential mới |
| Không giữ credential ID sau ánh xạ | Không biết chứng chỉ nào đã xác thực request | Giữ ngữ cảnh credential trong sự kiện |
| Coi fingerprint chứng chỉ là fingerprint khóa | Không phát hiện cùng khóa xuất hiện ở nhiều chứng chỉ | Theo dõi fingerprint chứng chỉ và SPKI riêng |
| Giữ nguyên khóa khi khóa đã bị nghi lộ | Chứng chỉ mới vẫn dùng khóa bị xâm phạm | Tạo khóa mới và xử lý mọi chứng chỉ liên quan |
| Dùng chung khóa cho nhiều mục đích | Tăng phạm vi ảnh hưởng và khó thu hồi | Phân tách khóa theo mục đích |
| Thu hồi một chứng chỉ nhưng bỏ sót chứng chỉ cùng khóa | Khóa bị lộ vẫn được sử dụng qua credential khác | Truy vấn inventory theo SPKI |
| Vô hiệu hóa principal nhưng không chặn credential ở hệ thống phụ thuộc | Một số hệ thống vẫn chấp nhận credential cũ | Đồng bộ trạng thái và rà soát mọi relying party |
| Liên kết CA mới chỉ vì tên giống | Credential giả hoặc sai miền được gắn vào principal thật | Xác minh trust domain và nguồn danh tính |
| Gộp credential có mức bảo đảm khác nhau | Quyền cao có thể bị cấp cho credential yếu hơn | Giữ thuộc tính credential và điều kiện policy |

## 16. Ma trận kiểm thử ánh xạ nhiều credential

Kiểm thử cần chứng minh hệ thống giữ được principal ổn định nhưng không làm mất sự khác biệt giữa credential.

| Tình huống | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Một principal có hai chứng chỉ hợp lệ | Hai credential đã được đăng ký và phê duyệt | Cả hai ánh xạ về cùng principal, giữ credential ID riêng |
| Hai Subject giống nhau từ hai CA | Không có quan hệ liên kết được phê duyệt | Không tự động gộp principal |
| Một chủ thể có Subject khác nhau | Có hồ sơ danh tính và liên kết được xác minh | Có thể ánh xạ cùng principal theo policy |
| Gia hạn giữ nguyên khóa | Certificate fingerprint đổi, SPKI giữ nguyên | Tạo credential mới, nhận diện khóa dùng lại |
| Thay khóa | Certificate và SPKI fingerprint đổi | Liên kết credential mới với principal sau xác minh |
| Một khóa xuất hiện trong nhiều chứng chỉ | Các certificate có cùng SPKI | Inventory phát hiện tất cả chứng chỉ dùng khóa |
| Credential sai EKU | Chứng chỉ không phù hợp mục đích | Từ chối dùng credential cho mục đích đó |
| Credential bị thu hồi | CRL/OCSP báo revoked | Chỉ credential liên quan bị từ chối; principal xử lý theo chính sách |
| Principal bị vô hiệu hóa | Các credential vẫn còn hạn | Từ chối mọi credential ánh xạ đến principal |
| Một thiết bị bị mất | Thiết bị có credential riêng | Thu hồi credential thiết bị; các credential khác xử lý độc lập |
| Credential mới trong giai đoạn overlap | Credential cũ và mới cùng hợp lệ | Cả hai được chấp nhận trong thời hạn chuyển tiếp theo policy |
| Hết thời hạn overlap | Credential cũ vẫn được trình | Từ chối credential cũ và ghi nhận |
| CA mới chưa được tin cậy | Chứng chỉ có Subject/SAN giống credential cũ | Từ chối trước khi ánh xạ principal |
| Credential có mức bảo đảm thấp hơn | Cùng principal nhưng khác thiết bị hoặc cách bảo vệ khóa | Policy giới hạn quyền theo credential |
| Log sau xác thực | Hai credential khác nhau dùng cùng principal | Log cùng principal nhưng phân biệt credential và khóa |

Nên kiểm thử cả các ca thành công và từ chối. Một bài kiểm thử chỉ chứng minh hai chứng chỉ cùng tên được chấp nhận chưa đủ; cần chứng minh chúng được liên kết bởi căn cứ có thẩm quyền và không làm gộp nhầm các chủ thể khác nhau.

## 17. Checklist thiết kế và vận hành

Trước khi triển khai ánh xạ nhiều chứng chỉ về một chủ thể, hãy xác nhận:

1. Principal có định danh ổn định, độc lập với serial hoặc fingerprint chứng chỉ.
2. Mỗi chứng chỉ có credential ID riêng và được liên kết với đúng principal.
3. Issuer hoặc trust domain được lưu để tránh xung đột tên giữa các CA.
4. Subject, SAN và nguồn danh tính được xác minh theo profile.
5. Certificate fingerprint và SPKI fingerprint được quản lý riêng.
6. Mục đích, EKU, Key Usage và mức bảo đảm của từng credential được giữ lại.
7. Khóa riêng được phân tách theo mục đích, thiết bị hoặc workload khi cần.
8. Không gộp credential chỉ vì Subject hoặc tên hiển thị giống nhau.
9. Quá trình cấp mới, gia hạn và thay khóa có kế hoạch liên kết principal.
10. Giai đoạn chồng lấn có thời hạn và điều kiện kết thúc.
11. Thu hồi một credential không bị nhầm với vô hiệu hóa toàn bộ principal.
12. Khi khóa bị lộ, có thể tìm tất cả chứng chỉ dùng cùng SPKI.
13. Quyền có thể xét cả principal và thuộc tính credential.
14. Log phân biệt principal, credential, khóa và quyết định authorization.
15. Có quy trình đồng bộ trạng thái, offboarding và kiểm thử các relying party.

## Kết luận

Một chủ thể có thể có nhiều chứng chỉ và cặp khóa vì phân tách mục đích, sử dụng nhiều thiết bị, chuyển đổi CA hoặc xoay vòng credential. Hệ thống cần giữ principal ổn định khi có căn cứ liên kết, đồng thời quản lý từng chứng chỉ và khóa như một credential riêng với issuer, mục đích, trạng thái và vòng đời riêng.

Không nên gộp danh tính chỉ dựa trên Subject hoặc tên giống nhau. Cần xác minh trust domain, SAN, profile và nguồn danh tính; phân biệt fingerprint chứng chỉ với fingerprint khóa; giữ lại credential context sau khi ánh xạ; và xử lý riêng việc thu hồi credential với vô hiệu hóa principal. Mô hình này giúp thay khóa và thay chứng chỉ an toàn, kiểm soát quyền chính xác và điều tra được phạm vi ảnh hưởng khi một credential bị xâm phạm.
