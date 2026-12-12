# Phân biệt quyền yêu cầu danh tính với khả năng chứng minh sở hữu khóa

Trong quy trình cấp chứng chỉ số, hai điều kiện thường bị nhầm lẫn: **được phép yêu cầu chứng chỉ cho một danh tính** và **chứng minh đang kiểm soát khóa riêng tương ứng với khóa công khai được đề nghị đưa vào chứng chỉ**. Đây là hai kiểm tra độc lập. Một người có thể tạo cặp khóa và chứng minh kiểm soát khóa riêng nhưng không có quyền yêu cầu chứng chỉ mang danh tính của tổ chức khác. Ngược lại, một nhân viên được tổ chức cho phép yêu cầu chứng chỉ cho công việc của mình vẫn phải chứng minh kiểm soát khóa riêng nếu chính sách cấp phát yêu cầu.

Quy trình cấp phát an toàn cần trả lời riêng ba câu hỏi:

1. **Ai đang gửi yêu cầu và người đó có quyền yêu cầu không?** Đây là xác thực người yêu cầu và kiểm tra quyền đăng ký hoặc đại diện cho chủ thể.
2. **Danh tính được ghi trong chứng chỉ có đúng và được xác minh không?** Đây là bước kiểm chứng thông tin chủ thể, chẳng hạn tên cá nhân, tổ chức, thiết bị hoặc tên dịch vụ.
3. **Có bằng chứng kiểm soát khóa riêng tương ứng với khóa công khai được yêu cầu cấp chứng chỉ không?** Đây là proof of possession (PoP), tức bằng chứng sở hữu hoặc kiểm soát khóa.

Các bước có thể được thực hiện theo thứ tự khác nhau tùy chính sách và giao thức, nhưng không nên coi kết quả của bước này là bằng chứng thay thế cho bước khác. Nội dung áp dụng cho PKI nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Các vai trò trong quy trình cấp chứng chỉ

Trước khi phân tích quyền và bằng chứng khóa, cần xác định ai tham gia quy trình:

- **Người yêu cầu (requester):** cá nhân, tổ chức hoặc dịch vụ gửi yêu cầu cấp chứng chỉ. Người yêu cầu có thể là chính chủ thể sẽ được ghi trong chứng chỉ hoặc một bên đại diện được ủy quyền.
- **Chủ thể (subject):** cá nhân, thiết bị, dịch vụ hoặc tổ chức mà chứng chỉ mô tả. Chủ thể không nhất thiết trùng với người gửi yêu cầu.
- **Người hoặc thành phần kiểm chứng (registration authority, RA):** thực hiện hoặc phối hợp xác minh danh tính, quyền đại diện và điều kiện cấp phát theo chính sách.
- **Cơ quan cấp chứng chỉ (certification authority, CA):** quyết định phát hành và ký chứng chỉ theo thẩm quyền, chính sách và quy trình của mình.
- **Bên dựa vào chứng chỉ (relying party):** bên kiểm tra và sử dụng chứng chỉ sau khi phát hành.

Ví dụ, một quản trị viên có thể gửi yêu cầu cấp chứng chỉ cho một máy chủ do tổ chức quản lý. Quản trị viên là requester; máy chủ hoặc dịch vụ là subject; tổ chức có thể xác minh quyền của quản trị viên; CA phát hành chứng chỉ; các dịch vụ khác là relying parties. Khóa riêng có thể được tạo và lưu tại máy chủ hoặc thiết bị bảo vệ khóa, không nhất thiết do quản trị viên trực tiếp nắm giữ.

Việc phân biệt vai trò giúp tránh giả định rằng người gửi yêu cầu, chủ thể trong chứng chỉ và người kiểm soát khóa luôn là cùng một người.

## 2. Quyền yêu cầu chứng chỉ cho một danh tính

Quyền yêu cầu (enrollment authorization) xác định một requester có được phép yêu cầu chứng chỉ với thông tin chủ thể, loại chứng chỉ và mục đích cụ thể hay không. Đây là quyết định quản trị và chính sách, không phải phép kiểm tra mật mã trên khóa công khai.

Chính sách có thể giới hạn quyền yêu cầu theo:

- Danh tính và vai trò của người yêu cầu.
- Quan hệ của requester với chủ thể, chẳng hạn chủ sở hữu thiết bị, quản trị viên được ủy quyền hoặc bộ phận phụ trách nhân sự.
- Loại chứng chỉ được yêu cầu và mục đích sử dụng.
- Tên chủ thể hoặc không gian tên được phép, chẳng hạn tên miền, mã thiết bị hoặc đơn vị tổ chức.
- Phạm vi quản lý, đơn vị, môi trường hoặc nhóm tài nguyên.
- Quy trình phê duyệt bổ sung đối với chứng chỉ có quyền hạn cao hoặc danh tính nhạy cảm.

Một requester đã được xác thực vẫn có thể không có quyền yêu cầu mọi loại chứng chỉ. Ví dụ, nhân viên có tài khoản hợp lệ trong tổ chức có thể được phép yêu cầu chứng chỉ người dùng của chính mình, nhưng không được yêu cầu chứng chỉ CA hoặc chứng chỉ cho tên miền thanh toán của tổ chức.

Quyền yêu cầu cũng cần được kiểm tra khi một người đại diện cho người khác. Việc một quản trị viên có quyền quản lý thiết bị không nhất thiết cho phép họ yêu cầu chứng chỉ mang danh tính của bất kỳ thiết bị hoặc dịch vụ nào. Chính sách phải xác định rõ phạm vi ủy quyền và cách kiểm tra phạm vi đó.

## 3. Xác minh danh tính của chủ thể

Thông tin chủ thể trong yêu cầu cấp chứng chỉ không tự trở thành sự thật chỉ vì requester đã điền vào biểu mẫu hoặc gửi một yêu cầu có chữ ký hợp lệ. CA hoặc RA cần xác minh các thuộc tính được đề nghị ghi trong chứng chỉ bằng nguồn và quy trình phù hợp.

Ví dụ về xác minh danh tính:

- **Cá nhân:** đối chiếu danh tính với hồ sơ đã được tổ chức xác minh, kiểm tra quan hệ công việc và trạng thái còn đủ điều kiện.
- **Tổ chức:** xác minh tên pháp lý, tư cách đại diện và quyền sử dụng tên tổ chức theo chính sách.
- **Tên miền hoặc dịch vụ:** xác minh requester có quyền kiểm soát hoặc được ủy quyền quản lý tên miền, tên dịch vụ hoặc tài nguyên tương ứng.
- **Thiết bị:** xác minh thiết bị thuộc danh mục được quản lý, có nguồn gốc phù hợp và được phép tham gia hệ thống.

Phương pháp xác minh phụ thuộc vào loại danh tính và mức độ rủi ro. Một phép thử chứng minh quyền kiểm soát tên miền có thể phù hợp với chứng chỉ máy chủ, nhưng không chứng minh danh tính pháp lý của một cá nhân. Hồ sơ nhân sự có thể hỗ trợ xác minh nhân viên, nhưng không chứng minh một thiết bị cụ thể đang kiểm soát khóa riêng nào.

Kết quả xác minh danh tính cần gắn với đúng thuộc tính sẽ xuất hiện trong chứng chỉ. Ví dụ, xác minh quyền kiểm soát một tên miền không tự động xác minh mọi tên miền con, tên tổ chức hoặc danh tính cá nhân khác được đưa vào cùng yêu cầu.

## 4. Proof of Possession: chứng minh kiểm soát khóa riêng

Proof of possession (PoP) là bằng chứng cho thấy bên yêu cầu hoặc chủ thể được chỉ định có khả năng sử dụng khóa riêng tương ứng với khóa công khai được gửi trong yêu cầu. Mục tiêu là ngăn một bên đưa khóa công khai của người khác vào yêu cầu rồi xin chứng chỉ mà không có quyền sử dụng khóa riêng đó.

Một cách phổ biến là tạo yêu cầu ký chứng chỉ (certificate signing request, CSR) có chữ ký số. CSR chứa khóa công khai, thông tin chủ thể được đề nghị và chữ ký được tạo bằng khóa riêng tương ứng. CA hoặc RA kiểm tra chữ ký CSR bằng khóa công khai nằm trong yêu cầu. Nếu chữ ký hợp lệ, điều đó cung cấp bằng chứng rằng bên tạo CSR có khả năng sử dụng khóa riêng tại thời điểm tạo yêu cầu.

PoP có thể được thực hiện bằng những cơ chế khác, tùy giao thức cấp phát. Chẳng hạn, bên yêu cầu có thể ký một giá trị thử thách duy nhất do bên xác minh cung cấp. Bên xác minh kiểm tra chữ ký bằng khóa công khai đang được yêu cầu chứng nhận. Giá trị thử thách cần gắn với phiên hoặc yêu cầu cụ thể, có thời hạn phù hợp và không thể tái sử dụng theo cách cho phép phát lại.

PoP không chứng minh tất cả các điều sau:

- Người tạo chữ ký là người có tên trong trường Subject.
- Người tạo chữ ký có quyền đại diện cho tổ chức hoặc tên miền được ghi trong chứng chỉ.
- Khóa riêng chỉ có một người kiểm soát hoặc chưa từng bị sao chép.
- Khóa riêng được bảo vệ an toàn hoặc không bị xâm phạm.
- Chứng chỉ được yêu cầu có mục đích sử dụng phù hợp với chính sách.

PoP chỉ chứng minh khả năng kiểm soát khóa riêng tương ứng với khóa công khai trong phạm vi phép thử. Việc xác định ai có quyền sử dụng khóa và khóa có an toàn hay không vẫn cần chính sách và biện pháp quản lý riêng.

## 5. CSR hợp lệ không đồng nghĩa danh tính đã được xác minh

Một CSR có thể chứa tên chủ thể tùy ý và được ký bằng khóa riêng tương ứng với khóa công khai trong CSR. Chữ ký hợp lệ giúp kiểm tra tính toàn vẹn của yêu cầu và bằng chứng kiểm soát khóa, nhưng không xác nhận các tên hoặc thuộc tính chủ thể là chính xác.

Ví dụ, một người có thể tự tạo khóa, lập CSR đề nghị cấp chứng chỉ cho `secure.example` và ký CSR bằng khóa riêng của mình. Chữ ký CSR hợp lệ chỉ chứng minh người đó kiểm soát khóa tương ứng. Nếu người đó không chứng minh được quyền kiểm soát hoặc quyền đại diện hợp lệ đối với `secure.example`, CA không nên cấp chứng chỉ mang tên đó.

Ngược lại, một quản trị viên có thể được tổ chức cho phép yêu cầu chứng chỉ cho `secure.example`, nhưng CSR gửi lên lại chứa khóa công khai mà quản trị viên không kiểm soát và không có cơ chế PoP hợp lệ. Quyền yêu cầu tên miền không thay thế bằng chứng khóa. CA cần yêu cầu một PoP hợp lệ hoặc từ chối yêu cầu.

| Điều kiện | Bằng chứng có thể sử dụng | Điều kiện đó không chứng minh |
| --- | --- | --- |
| Quyền gửi yêu cầu | Danh tính requester, vai trò, phê duyệt hoặc ủy quyền | Requester kiểm soát khóa riêng |
| Danh tính chủ thể | Hồ sơ nhân sự, hồ sơ tài sản, xác minh tên miền hoặc tài liệu theo chính sách | Chủ thể kiểm soát khóa riêng trong CSR |
| Proof of Possession | Chữ ký CSR hoặc chữ ký trên thử thách duy nhất | Danh tính trong chứng chỉ là đúng hoặc requester có quyền yêu cầu danh tính đó |
| Quyền sử dụng chứng chỉ | Chính sách phát hành, vai trò và phê duyệt | Chứng chỉ đã được phát hành đúng hoặc khóa không bị lộ |

## 6. Luồng cấp phát kết hợp kiểm tra quyền và PoP

Một quy trình tổng quát có thể diễn ra như sau:

1. Requester xác thực với hệ thống đăng ký.
2. Hệ thống kiểm tra requester có quyền yêu cầu loại chứng chỉ và danh tính được đề nghị hay không.
3. RA hoặc CA xác minh các thuộc tính danh tính của subject bằng nguồn phù hợp.
4. Bên yêu cầu gửi khóa công khai và bằng chứng PoP, chẳng hạn CSR được ký hợp lệ.
5. Hệ thống kiểm tra PoP gắn với đúng khóa công khai và đúng yêu cầu hiện tại.
6. CA áp dụng chính sách phát hành: mục đích, KU/EKU, thời hạn, tên chủ thể, giới hạn và các thuộc tính khác.
7. CA phát hành và ký chứng chỉ nếu tất cả điều kiện bắt buộc đều đạt.
8. Chứng chỉ được phân phối tới chủ thể hoặc bên quản lý được ủy quyền; khóa riêng vẫn được bảo vệ tại nơi kiểm soát khóa.

```text
Requester          RA / hệ thống đăng ký             CA
    |                         |                        |
    |--- xác thực ----------->|                        |
    |                         |                        |
    |--- yêu cầu danh tính -->|                        |
    |                         |--- kiểm tra quyền      |
    |                         |--- xác minh subject    |
    |                         |                        |
    |--- CSR / PoP ---------->|                        |
    |                         |--- kiểm tra PoP        |
    |                         |--- kiểm tra chính sách ->|
    |                         |                        |
    |                         |<--- quyết định cấp -----|
    |<--- chứng chỉ nếu đạt --|                        |
```

Trong thực tế, RA và CA có thể là các vai trò riêng hoặc được tổ chức trong cùng một hệ thống. Dù cách phân công thế nào, quyết định về quyền yêu cầu, xác minh danh tính và PoP vẫn cần được phân biệt và có thể kiểm toán.

## 7. Các tình huống cần phân tích

### Người dùng yêu cầu chứng chỉ cho chính mình

Người dùng đăng nhập vào quy trình đăng ký và yêu cầu chứng chỉ cá nhân. Hệ thống kiểm tra tài khoản, trạng thái nhân sự và quyền yêu cầu loại chứng chỉ đó. Người dùng hoặc thiết bị được ủy quyền tạo cặp khóa và cung cấp CSR có chữ ký hợp lệ. Tổ chức đã xác minh danh tính người dùng; PoP xác nhận bên yêu cầu kiểm soát khóa riêng tương ứng. Cả hai điều kiện đều cần thiết nếu chính sách yêu cầu.

### Quản trị viên yêu cầu chứng chỉ cho máy chủ

Quản trị viên được giao quản lý một dịch vụ có thể có quyền gửi yêu cầu thay mặt dịch vụ. Hệ thống cần kiểm tra phạm vi ủy quyền đối với đúng tên máy chủ hoặc tài nguyên. Dịch vụ hoặc thiết bị tạo khóa và cung cấp PoP. Nếu quản trị viên có quyền yêu cầu nhưng không có bằng chứng kiểm soát khóa, yêu cầu vẫn chưa đủ điều kiện phát hành.

### Người yêu cầu kiểm soát khóa nhưng không có quyền với danh tính

Một người tạo khóa riêng, ký CSR hợp lệ và yêu cầu chứng chỉ cho một tên tổ chức mà họ không đại diện. PoP thành công nhưng quyền yêu cầu và xác minh danh tính thất bại. CA phải từ chối yêu cầu đối với danh tính đó.

### Khóa được tạo và lưu bởi thiết bị chuyên dụng

Một tổ chức cho phép thiết bị tạo khóa bên trong vùng bảo vệ và không xuất khóa riêng ra ngoài. Chủ thể quản trị có thể gửi CSR hoặc yêu cầu thay mặt thiết bị. PoP chứng minh thiết bị có thể sử dụng khóa tương ứng, trong khi hồ sơ tài sản và quyền quản trị xác minh danh tính cùng thẩm quyền yêu cầu. Không cần giả định người vận hành trực tiếp biết hoặc sao chép khóa riêng.

### Người đại diện yêu cầu chứng chỉ cho chủ thể khác

Một bộ phận quản trị danh tính gửi yêu cầu cấp chứng chỉ cho nhân viên hoặc thiết bị. Hệ thống phải xác minh cả danh tính requester, phạm vi ủy quyền, danh tính subject và PoP đối với khóa sẽ được chứng nhận. Việc requester có quyền đại diện không có nghĩa họ tự động kiểm soát khóa riêng của subject.

## 8. Rủi ro khi gộp quyền yêu cầu và PoP

Nếu chỉ kiểm tra quyền yêu cầu mà bỏ qua PoP, requester có thể đưa khóa công khai không thuộc quyền kiểm soát của mình vào chứng chỉ. Điều này có thể dẫn đến chứng chỉ được phát hành nhưng chủ thể hợp lệ không kiểm soát khóa, hoặc một bên khác có thể sử dụng khóa theo cách không mong muốn.

Nếu chỉ kiểm tra PoP mà bỏ qua quyền yêu cầu và xác minh danh tính, bất kỳ ai tạo được khóa đều có thể yêu cầu chứng chỉ cho danh tính của người khác hoặc tên tài nguyên không thuộc quyền quản lý của họ. Chữ ký CSR không xác nhận requester có quyền đại diện cho Subject.

Nếu bỏ qua phân biệt requester và subject, quy trình ủy quyền có thể bị lạm dụng. Một quản trị viên có quyền gửi yêu cầu có thể cấp chứng chỉ ngoài phạm vi trách nhiệm nếu hệ thống không kiểm tra từng danh tính và mục đích cụ thể.

Nếu PoP chỉ kiểm tra một chữ ký cũ hoặc thử thách có thể phát lại, bằng chứng có thể không gắn với yêu cầu hiện tại. Cần ràng buộc PoP với khóa công khai, nội dung yêu cầu, phiên giao dịch và giá trị thử thách phù hợp.

## 9. Kiểm soát và vận hành an toàn

**Đối với quyền yêu cầu:**

- Xác thực requester bằng cơ chế phù hợp với mức độ rủi ro.
- Áp dụng quyền tối thiểu theo loại chứng chỉ, subject, tên miền, nhóm tài sản và mục đích sử dụng.
- Kiểm tra quyền đại diện cho subject riêng biệt với quyền đăng nhập vào hệ thống đăng ký.
- Yêu cầu phê duyệt bổ sung đối với chứng chỉ CA, danh tính đặc quyền hoặc không gian tên nhạy cảm.
- Thu hồi quyền yêu cầu khi vai trò hoặc quan hệ quản lý kết thúc.

**Đối với xác minh danh tính:**

- Chọn nguồn xác minh phù hợp với loại subject.
- Kiểm tra từng thuộc tính sẽ được ghi vào chứng chỉ, không suy rộng từ một thuộc tính đã xác minh.
- Lưu lại nguồn, thời điểm, người hoặc bộ phận phê duyệt và kết quả xác minh theo chính sách kiểm toán.
- Xác minh lại khi danh tính, quyền sở hữu hoặc quan hệ đại diện thay đổi.

**Đối với proof of possession:**

- Kiểm tra chữ ký bằng chính khóa công khai được đề nghị ghi trong chứng chỉ.
- Gắn thử thách với đúng yêu cầu và ngăn tái sử dụng hoặc phát lại.
- Không yêu cầu gửi khóa riêng cho RA hoặc CA.
- Bảo vệ khóa tại nơi tạo và sử dụng; PoP không thay thế kiểm soát lưu trữ, truy cập và luân chuyển khóa.
- Khi có dấu hiệu khóa bị lộ, xử lý sự cố, thay khóa và thu hồi chứng chỉ liên quan theo chính sách.

**Đối với phát hành và kiểm toán:**

- Chỉ phát hành khi quyền yêu cầu, xác minh danh tính, PoP và các chính sách chứng chỉ đều đạt.
- Ghi nhận riêng kết quả từng kiểm tra để có thể xác định lý do từ chối hoặc cấp phát.
- Phân tách nhiệm vụ đối với yêu cầu nhạy cảm, tránh một người tự yêu cầu, tự phê duyệt và tự cấp chứng chỉ có quyền cao.
- Theo dõi yêu cầu bất thường, yêu cầu hàng loạt hoặc yêu cầu vượt phạm vi quản lý.

## 10. Trường hợp kiểm thử nên có

| Trường hợp | Quyền yêu cầu / danh tính | PoP | Kết quả mong đợi |
| --- | --- | --- | --- |
| Requester được phép, subject được xác minh, CSR ký hợp lệ | Đạt | Đạt | Có thể tiếp tục các kiểm tra chính sách và phát hành |
| Requester không có quyền yêu cầu danh tính đó | Không đạt | Đạt | Từ chối dù PoP hợp lệ |
| Requester được phép nhưng CSR không có chữ ký hợp lệ | Đạt | Không đạt | Từ chối hoặc yêu cầu PoP hợp lệ |
| CSR hợp lệ nhưng subject không được xác minh | Không đạt | Đạt | Từ chối cấp chứng chỉ cho subject đó |
| Người đại diện được ủy quyền nhưng PoP không gắn với khóa trong yêu cầu | Đạt | Không đạt | Từ chối |
| PoP hợp lệ nhưng thử thách đã hết hạn hoặc bị dùng lại | Có thể đạt | Không đạt theo kiểm tra phiên | Từ chối bằng chứng cũ |
| Requester có quyền với một tên miền nhưng yêu cầu tên miền khác | Không đạt trong phạm vi tên | Đạt | Từ chối danh tính ngoài phạm vi |
| Khóa được tạo trong thiết bị và thiết bị ký thử thách hợp lệ | Đạt nếu requester và thiết bị được ủy quyền | Đạt | Có thể tiếp tục chính sách phát hành |
| Quyền requester đã bị thu hồi nhưng tài khoản vẫn đăng nhập được | Không đạt | Có thể đạt | Từ chối yêu cầu do không còn thẩm quyền |
| Cả quyền yêu cầu và PoP đều đạt nhưng EKU hoặc thời hạn vi phạm chính sách | Đạt | Đạt | Từ chối theo chính sách chứng chỉ |

Các bài kiểm thử nên thay đổi riêng từng điều kiện. Khi PoP thất bại, kết quả cần chỉ ra lỗi bằng chứng khóa; khi quyền yêu cầu thất bại, kết quả cần chỉ ra requester hoặc subject nằm ngoài phạm vi. Không nên dùng một thông báo chung khiến người vận hành không thể phân biệt lỗi thẩm quyền với lỗi khóa.

## Ghi nhớ

- Quyền yêu cầu chứng chỉ xác định requester có được phép yêu cầu một danh tính, loại chứng chỉ và mục đích cụ thể hay không.
- Xác minh danh tính kiểm tra các thuộc tính subject bằng nguồn phù hợp; dữ liệu trong CSR không tự được coi là đã xác minh.
- Proof of Possession chứng minh khả năng sử dụng khóa riêng tương ứng với khóa công khai trong yêu cầu.
- Chữ ký CSR hợp lệ không chứng minh requester có quyền với danh tính trong Subject.
- Quyền đại diện cho subject không tự chứng minh requester hoặc thiết bị kiểm soát khóa riêng.
- Chỉ phát hành khi quyền yêu cầu, xác minh danh tính, PoP và các điều kiện chính sách liên quan đều đạt.
