# Kho khóa hệ điều hành, HSM và TPM

Khóa riêng là thành phần bí mật quyết định khả năng tạo chữ ký hoặc chứng minh quyền kiểm soát danh tính trong xác thực bằng chứng chỉ số. Nếu khóa riêng bị sao chép, người khác có thể sử dụng nó để giả mạo chủ thể cho đến khi khóa và chứng chỉ liên quan bị vô hiệu hóa hoặc không còn được chấp nhận. Vì vậy, nơi lưu trữ khóa và cách thực hiện thao tác mật mã quan trọng không kém việc chọn thuật toán hay thời hạn chứng chỉ.

Ba cơ chế thường được dùng để bảo vệ khóa riêng là **kho khóa do hệ điều hành cung cấp**, **HSM (Hardware Security Module)** và **TPM (Trusted Platform Module)**. Chúng có thể cùng xuất hiện trong một kiến trúc, nhưng có mục tiêu và ranh giới bảo vệ khác nhau. Kho khóa hệ điều hành cung cấp giao diện quản lý và kiểm soát truy cập cho ứng dụng hoặc người dùng; HSM cung cấp môi trường phần cứng chuyên dụng để tạo, lưu và sử dụng khóa; TPM cung cấp gốc tin cậy gắn với một thiết bị, hỗ trợ bảo vệ khóa và đo lường trạng thái nền tảng.

## 1. Vì sao cần bảo vệ khóa riêng ở nơi lưu trữ?

Chứng chỉ số thường chứa khóa công khai và thông tin nhận diện đã được CA ký. Khóa riêng tương ứng không nằm trong chứng chỉ và phải được bảo vệ riêng. Trong một phiên xác thực, chủ thể có thể cần ký dữ liệu bắt tay, ký một thách thức hoặc thực hiện thao tác mật mã khác để chứng minh quyền kiểm soát khóa.

Nếu khóa riêng được lưu như một tệp thông thường, bất kỳ ai có quyền đọc tệp hoặc lấy được bản sao lưu đều có thể có cơ hội sử dụng khóa. Mã độc chạy dưới cùng tài khoản, tài khoản quản trị bị xâm phạm, cấu hình quyền sai, thiết bị bị mất hoặc bản sao tệp không được bảo vệ đều có thể làm lộ khóa.

Mục tiêu của một cơ chế lưu trữ khóa an toàn gồm:

- **Bảo mật:** ngăn người không được phép đọc hoặc xuất khóa riêng.
- **Toàn vẹn:** ngăn thay thế, sửa đổi hoặc sử dụng khóa sai mục đích mà không bị phát hiện.
- **Kiểm soát sử dụng:** chỉ cho phép chủ thể, tiến trình hoặc vai trò được ủy quyền thực hiện các thao tác đã định.
- **Không thể chối bỏ trong phạm vi phù hợp:** hỗ trợ gắn thao tác ký với một khóa được kiểm soát; tuy nhiên, bằng chứng mật mã không tự chứng minh ai là người trực tiếp thao tác nếu thông tin xác thực hoặc môi trường điều khiển bị chia sẻ.
- **Khả năng kiểm toán:** ghi nhận ai hoặc thành phần nào yêu cầu sử dụng khóa, thời điểm, mục đích và kết quả, mà không ghi nội dung khóa vào nhật ký.
- **Khả năng phục hồi có kiểm soát:** bảo đảm khóa có thể được khôi phục khi cần, nhưng không tạo thêm bản sao dễ bị đánh cắp.

Không có nơi lưu trữ nào loại bỏ mọi rủi ro. Cần chọn cơ chế theo giá trị của khóa, mức độ đe dọa, khả năng vận hành và hậu quả nếu khóa bị xâm phạm.

## 2. Kho khóa do hệ điều hành cung cấp

Kho khóa hệ điều hành (operating system key store) là dịch vụ hoặc cơ chế do hệ điều hành cung cấp để tạo, lưu, tìm kiếm, bảo vệ và sử dụng khóa mật mã. Ứng dụng yêu cầu thao tác thông qua giao diện quản lý khóa thay vì tự đọc trực tiếp dữ liệu khóa từ một tệp thông thường.

Kho khóa có thể quản lý:

- Khóa riêng và khóa công khai.
- Chứng chỉ số gắn với khóa.
- Thuộc tính về chủ sở hữu, mục đích sử dụng, thuật toán và thời hạn.
- Quyền truy cập theo người dùng, nhóm, dịch vụ hoặc tiến trình.
- Chính sách cho phép hoặc cấm xuất khóa.
- Tham chiếu tới phần cứng bảo vệ khóa, nếu có.

Một kho khóa có thể được triển khai hoàn toàn bằng phần mềm, được bảo vệ bằng cơ chế bảo mật của hệ điều hành, hoặc được kết nối với phần cứng như TPM hay HSM. Vì vậy, cụm từ “lưu trong kho khóa hệ điều hành” chưa đủ để kết luận khóa nằm trong phần cứng hay không thể xuất. Cần kiểm tra chính sách và nhà cung cấp lưu trữ thực tế.

### 2.1. Các lớp bảo vệ thường gặp

Kho khóa hệ điều hành có thể kết hợp nhiều lớp:

1. **Phân tách theo danh tính:** khóa thuộc về một người dùng, dịch vụ hoặc danh tính hệ thống cụ thể.
2. **Kiểm soát quyền:** chỉ các thành phần được cấp quyền mới có thể yêu cầu thao tác với khóa.
3. **Mã hóa khi lưu trữ:** dữ liệu khóa được mã hóa khi nằm trên thiết bị lưu trữ; việc giải mã có thể phụ thuộc thông tin xác thực hoặc khóa bảo vệ của hệ điều hành.
4. **Ràng buộc mục đích:** khóa có thể chỉ được phép ký, giải mã hoặc thực hiện một nhóm thao tác nhất định.
5. **Kiểm soát khả năng xuất:** chính sách có thể cấm xuất khóa riêng ra ngoài kho hoặc chỉ cho phép xuất dưới dạng được bảo vệ.
6. **Kiểm toán:** ghi lại yêu cầu sử dụng khóa và các sự kiện quản trị quan trọng.

Những lớp này giúp giảm việc ứng dụng tự quản lý tệp khóa, nhưng hiệu quả phụ thuộc vào cấu hình, mức độ bảo vệ của hệ điều hành và ranh giới quyền hạn giữa các tiến trình.

### 2.2. Ưu điểm và giới hạn

Ưu điểm chính của kho khóa hệ điều hành là khả năng tích hợp với danh tính người dùng và dịch vụ, cơ chế phân quyền sẵn có, quản lý vòng đời tập trung trong phạm vi thiết bị và trải nghiệm sử dụng thuận tiện. Với nhiều ứng dụng thông thường, đây là lựa chọn hợp lý nếu kho khóa được cấu hình đúng và mức bảo vệ đáp ứng rủi ro.

Giới hạn cần lưu ý:

- Nếu khóa được lưu bằng phần mềm, mã độc hoặc tài khoản có đủ quyền có thể tìm cách lấy khóa sau khi kho đã giải mã.
- Mã hóa tệp khóa khi lưu trữ không ngăn được một tiến trình được phép sử dụng khóa tạo chữ ký trái phép khi tiến trình đó bị chiếm quyền.
- Tài khoản quản trị hoặc quyền hệ thống quá rộng có thể làm suy yếu ranh giới bảo vệ.
- Khả năng sao lưu, di chuyển và phục hồi có thể khiến khóa được xuất hoặc tạo thêm bản sao.
- Cơ chế bảo vệ và mức đảm bảo khác nhau theo cấu hình và phần cứng; không thể suy ra từ tên “key store”.

Điểm quan trọng là phân biệt **không thể đọc khóa** với **không thể sử dụng khóa**. Một ứng dụng có thể không lấy được giá trị khóa riêng nhưng vẫn có quyền gọi kho khóa để ký dữ liệu. Nếu ứng dụng bị xâm nhập, kẻ tấn công có thể lạm dụng quyền ký mà không cần xuất khóa.

## 3. HSM là gì?

HSM (Hardware Security Module) là thiết bị hoặc mô-đun phần cứng chuyên dụng để tạo, lưu trữ và thực hiện thao tác mật mã trong một ranh giới bảo mật được thiết kế riêng. Khóa có thể được tạo bên trong HSM và được giữ trong vùng bảo vệ của thiết bị. Ứng dụng gửi yêu cầu ký, giải mã hoặc thao tác được phép tới HSM; HSM thực hiện thao tác và trả kết quả mà không cần tiết lộ khóa riêng.

HSM thường được sử dụng khi khóa có giá trị cao, được nhiều dịch vụ dùng chung hoặc cần mức kiểm soát, kiểm toán và quản trị chặt chẽ. Ví dụ, khóa ký của CA, khóa ký cho dịch vụ xác thực quan trọng hoặc khóa dùng trong các quy trình có yêu cầu tuân thủ có thể được bảo vệ bằng HSM.

### 3.1. Các chức năng chính của HSM

- **Sinh khóa trong phần cứng:** tạo khóa bằng nguồn ngẫu nhiên và cơ chế được thiết kế để bảo vệ quá trình sinh khóa.
- **Lưu khóa trong ranh giới phần cứng:** khóa riêng có thể được đánh dấu không thể xuất ở dạng rõ.
- **Thực hiện thao tác mật mã:** ký, giải mã hoặc các phép toán được hỗ trợ diễn ra bên trong mô-đun.
- **Quản lý quyền sử dụng:** yêu cầu xác thực, phân quyền vai trò và chính sách thao tác.
- **Kiểm toán:** ghi nhận sự kiện sử dụng và quản trị theo khả năng của thiết bị.
- **Bảo vệ và phục hồi:** hỗ trợ cơ chế sao lưu khóa được mã hóa, nhân bản hoặc khôi phục theo quy trình quản trị nhiều bên, tùy thiết kế.

Một HSM có thể cung cấp mức bảo vệ vật lý và logic cao hơn kho khóa phần mềm, nhưng điều đó không có nghĩa HSM tự động bảo vệ toàn bộ ứng dụng. Nếu một dịch vụ được phép yêu cầu HSM ký bất kỳ dữ liệu nào, kẻ tấn công chiếm quyền dịch vụ vẫn có thể lạm dụng quyền đó.

### 3.2. Khóa không thể xuất và khóa có thể xuất được bảo vệ

Nhiều triển khai HSM cho phép tạo khóa không thể xuất (non-exportable). Khóa được sử dụng bên trong HSM và không thể được lấy ra dưới dạng dữ liệu khóa riêng rõ. Đây là thuộc tính quan trọng khi cần giới hạn việc sao chép khóa.

Một số quy trình cần di chuyển hoặc sao lưu khóa. HSM có thể hỗ trợ xuất khóa dưới dạng được bọc (wrapped) bằng một khóa bảo vệ khác hoặc sao lưu trong miền bảo mật. Khả năng này cần được kiểm soát bằng chính sách, quyền quản trị và quy trình nhiều người phê duyệt. “Không xuất được” và “có thể sao lưu an toàn” là hai thuộc tính khác nhau; tổ chức cần hiểu chính xác cơ chế của thiết bị đang dùng.

### 3.3. Giới hạn và chi phí vận hành

- HSM cần đầu tư, triển khai, giám sát, bảo trì và quản lý vòng đời thiết bị.
- Thao tác mật mã qua HSM có thể có giới hạn về thông lượng, độ trễ hoặc số phiên đồng thời.
- Cấu hình phân quyền và quản trị sai có thể gây khóa tài khoản, mất khả năng sử dụng khóa hoặc mở rộng quyền quá mức.
- Khả năng tương thích thuật toán và giao thức phụ thuộc loại thiết bị, phiên bản và chính sách.
- Cần kế hoạch dự phòng, tính sẵn sàng cao và phục hồi sau thảm họa; một HSM đơn lẻ có thể trở thành điểm lỗi duy nhất.
- Sao lưu khóa phải được thiết kế cẩn thận để không làm mất lợi ích của việc giữ khóa trong phần cứng.

## 4. TPM là gì?

TPM (Trusted Platform Module) là một bộ xử lý bảo mật chuyên dụng gắn với một thiết bị hoặc nền tảng. TPM cung cấp các chức năng mật mã và vùng lưu trữ được bảo vệ để hỗ trợ thiết lập gốc tin cậy cho thiết bị. Nó có thể tạo hoặc bảo vệ khóa, lưu các giá trị đo lường trạng thái khởi động và hỗ trợ chứng thực trạng thái nền tảng.

Khác với HSM thường được thiết kế để phục vụ các hoạt động mật mã có giá trị cao của tổ chức hoặc nhiều dịch vụ, TPM thường gắn với một thiết bị cụ thể và hỗ trợ bảo vệ danh tính cũng như trạng thái của thiết bị đó. TPM có thể giúp ràng buộc khả năng sử dụng khóa với nền tảng hoặc trạng thái đã được phê duyệt.

### 4.1. Các chức năng bảo mật quan trọng

- **Tạo và bảo vệ khóa:** TPM có thể tạo khóa và giữ vật liệu khóa trong ranh giới bảo vệ của nó; khóa có thể được sử dụng thông qua các thao tác được hỗ trợ.
- **Khóa được ràng buộc với nền tảng:** một số khóa có thể được tạo hoặc bảo vệ theo cấu trúc phân cấp và chính sách của TPM, khiến chúng khó hoặc không thể di chuyển sang thiết bị khác.
- **Sealing:** dữ liệu hoặc khả năng sử dụng khóa có thể được ràng buộc với các giá trị đo lường nền tảng, chẳng hạn trạng thái khởi động được mong đợi. Chỉ khi điều kiện chính sách phù hợp, TPM mới cho phép giải phóng dữ liệu hoặc sử dụng khóa.
- **PCR (Platform Configuration Registers):** các thanh ghi lưu giá trị đo lường tích lũy về trạng thái nền tảng. Chúng có thể được dùng làm đầu vào cho chính sách sealing hoặc attestation.
- **Attestation:** TPM có thể tạo bằng chứng mật mã về các giá trị đo lường hoặc trạng thái nền tảng để bên khác đánh giá thiết bị có khởi động theo trạng thái được mong đợi hay không.

Sealing không có nghĩa TPM tự hiểu mọi trạng thái của thiết bị là an toàn. Kết quả phụ thuộc vào cách tổ chức chọn phép đo, chính sách PCR, chuỗi khởi động tin cậy và cách bên xác minh diễn giải bằng chứng.

### 4.2. TPM và xác thực bằng chứng chỉ

TPM có thể bảo vệ khóa riêng tương ứng với chứng chỉ của thiết bị hoặc dịch vụ. Khóa có thể được tạo trong TPM và được sử dụng để ký bằng chứng sở hữu khóa mà không xuất khóa riêng ra bộ nhớ thông thường. Chứng chỉ do CA phát hành có thể gắn khóa công khai đó với danh tính thiết bị hoặc chủ thể theo chính sách.

TPM cũng có thể hỗ trợ attestation để một bên tin cậy đánh giá trạng thái nền tảng trước khi cấp quyền truy cập. Ví dụ khái quát:

1. Thiết bị tạo một cặp khóa được bảo vệ bởi TPM.
2. Khóa công khai được gửi trong yêu cầu cấp chứng chỉ hoặc được đăng ký với một bên quản lý danh tính.
3. CA hoặc bên đăng ký xác minh danh tính và các bằng chứng cần thiết.
4. Trong phiên xác thực, thiết bị dùng TPM để ký dữ liệu thách thức hoặc dữ liệu đo lường theo giao thức.
5. Bên tin cậy xác minh chữ ký và, nếu có yêu cầu, kiểm tra bằng chứng attestation cùng chính sách trạng thái thiết bị.

Chứng chỉ chứng minh mối liên hệ giữa khóa công khai và danh tính theo chính sách CA. Attestation cung cấp thêm thông tin về trạng thái hoặc phép đo nền tảng. Hai loại bằng chứng phục vụ mục đích khác nhau và không nên coi attestation là thay thế cho xác minh chuỗi chứng chỉ.

### 4.3. Giới hạn của TPM

- TPM thường có năng lực và thông lượng phù hợp với bảo vệ danh tính hoặc khóa của thiết bị, không nhất thiết phù hợp làm bộ xử lý mật mã trung tâm cho khối lượng lớn.
- Khóa có thể bị ràng buộc với thiết bị, khiến việc di chuyển hoặc phục hồi sau khi thiết bị hỏng phức tạp.
- Thay đổi phần cứng, cấu hình khởi động hoặc cập nhật hợp lệ có thể làm thay đổi phép đo PCR và khiến chính sách sealing không còn thỏa mãn.
- Attestation chỉ có giá trị nếu phép đo, nguồn tin cậy, quy trình xác minh và chính sách đánh giá được thiết kế đúng.
- TPM không ngăn được mọi hành vi lạm dụng nếu phần mềm được phép yêu cầu TPM ký dữ liệu tùy ý.
- TPM không thay thế việc bảo vệ tài khoản, cập nhật phần mềm, phân quyền và giám sát thiết bị.

## 5. So sánh kho khóa hệ điều hành, HSM và TPM

| Tiêu chí | Kho khóa hệ điều hành | HSM | TPM |
|---|---|---|---|
| Mục tiêu chính | Quản lý khóa gắn với người dùng, dịch vụ hoặc thiết bị | Bảo vệ khóa và thực hiện thao tác mật mã trong mô-đun chuyên dụng | Tạo gốc tin cậy cho thiết bị, bảo vệ khóa và hỗ trợ đo lường/attestation |
| Ranh giới bảo vệ | Dịch vụ và cơ chế bảo mật của hệ điều hành; có thể được phần cứng hỗ trợ | Phần cứng và firmware chuyên dụng | Bộ xử lý bảo mật gắn với nền tảng |
| Phạm vi điển hình | Một thiết bị hoặc môi trường hệ điều hành | Tổ chức, dịch vụ trọng yếu hoặc hạ tầng mật mã | Một thiết bị hoặc nền tảng cụ thể |
| Khả năng không xuất khóa | Tùy loại kho và nhà cung cấp lưu trữ | Thường có chính sách khóa không thể xuất | Khóa có thể được bảo vệ và ràng buộc với TPM; khả năng di chuyển bị giới hạn theo chính sách |
| Thực hiện phép toán | Có thể ở phần mềm hoặc chuyển tới phần cứng hỗ trợ | Thực hiện bên trong HSM | Thực hiện các thao tác được TPM hỗ trợ |
| Gắn với trạng thái thiết bị | Phụ thuộc cơ chế hệ điều hành và phần cứng | Không phải mục tiêu cốt lõi, dù có thể có cơ chế xác thực thiết bị | Có thể ràng buộc với phép đo và trạng thái nền tảng |
| Quản trị và kiểm toán | Tích hợp với danh tính và quyền hệ điều hành | Quản trị chuyên biệt, phân tách vai trò và kiểm toán | Quản trị gắn với thiết bị, chính sách khóa và attestation |
| Giới hạn chính | Có thể bị ảnh hưởng khi hệ điều hành hoặc tài khoản bị xâm phạm | Chi phí, độ phức tạp, thông lượng và phụ thuộc thiết bị | Gắn với thiết bị, giới hạn hiệu năng và phụ thuộc chính sách đo lường |

Không nên xem ba cơ chế là các lựa chọn loại trừ nhau. Kho khóa hệ điều hành có thể cung cấp giao diện thống nhất trong khi khóa thực tế được bảo vệ bởi TPM hoặc HSM. Một kiến trúc có thể dùng TPM để bảo vệ danh tính thiết bị, HSM để bảo vệ khóa CA hoặc khóa ký trung tâm, và kho khóa hệ điều hành để phân quyền cho các ứng dụng.

## 6. Mô hình kết hợp và ranh giới tin cậy

Một kiến trúc bảo vệ khóa có thể được tổ chức theo mô hình nhiều lớp:

```text
Ứng dụng / dịch vụ
        │ yêu cầu thao tác theo quyền được cấp
        ▼
Kho khóa hoặc dịch vụ quản lý khóa
        │ kiểm tra danh tính, quyền và mục đích
        ├───────────────┐
        ▼               ▼
      TPM              HSM
  Khóa gắn thiết bị   Khóa hạ tầng trọng yếu
  và attestation      và thao tác mật mã tập trung
        │               │
        └───────┬───────┘
                ▼
       Kết quả mật mã được trả về
       mà không cần xuất khóa riêng
```

Sơ đồ mô tả một cách tổ chức khái niệm; kiến trúc thực tế phụ thuộc khả năng của thiết bị và dịch vụ. Điểm cốt lõi là ứng dụng chỉ nhận quyền sử dụng khóa theo chính sách. Vật liệu khóa riêng có thể không bao giờ được trả về ứng dụng.

Mỗi lớp có ranh giới tin cậy riêng:

- **Ứng dụng:** có thể bị lỗi hoặc xâm phạm; chỉ nên có quyền yêu cầu những thao tác cần thiết.
- **Kho khóa/dịch vụ quản lý:** xác thực yêu cầu, áp dụng quyền và chính sách; cần được cấu hình để không cấp quyền rộng hơn nhu cầu.
- **TPM/HSM:** bảo vệ vật liệu khóa và thực hiện thao tác được phép; vẫn cần quản trị, cập nhật, cấu hình và giám sát.
- **Người quản trị:** có thể thay đổi chính sách hoặc cấu hình thiết bị; cần phân tách nhiệm vụ và phê duyệt phù hợp.
- **Bên tin cậy:** xác minh chứng chỉ, bằng chứng sở hữu khóa và các điều kiện bổ sung trước khi chấp nhận danh tính.

Việc đặt khóa trong phần cứng làm giảm khả năng trích xuất khóa, nhưng không tự ngăn ứng dụng được cấp quyền sử dụng khóa thực hiện thao tác trái phép. Cần giới hạn loại dữ liệu được ký, danh tính được phép gọi, tần suất, ngữ cảnh phiên và quy trình phê duyệt đối với thao tác nhạy cảm.

## 7. Chọn nơi lưu trữ theo mức độ rủi ro

Việc chọn kho khóa nên bắt đầu từ câu hỏi khóa được dùng để làm gì, hậu quả nếu bị lộ ra sao và ai cần sử dụng nó.

| Loại khóa hoặc tình huống | Cơ chế có thể phù hợp | Lý do cần cân nhắc |
|---|---|---|
| Khóa cá nhân hoặc dịch vụ có mức rủi ro vừa phải, cần phân quyền theo danh tính | Kho khóa hệ điều hành được cấu hình tốt | Tích hợp quyền người dùng/dịch vụ và quản lý thuận tiện; cần đánh giá mức bảo vệ thực tế |
| Khóa định danh thiết bị cần gắn với phần cứng và trạng thái khởi động | TPM | Có thể bảo vệ khóa gắn thiết bị và hỗ trợ attestation |
| Khóa ký CA, khóa ký gốc hoặc khóa dịch vụ có giá trị rất cao | HSM | Cần ranh giới phần cứng chuyên dụng, kiểm soát quản trị và kiểm toán chặt |
| Dịch vụ cần giao diện quản lý khóa tập trung nhưng muốn phần cứng bảo vệ | Kho khóa/dịch vụ quản lý kết hợp HSM hoặc TPM | Tách giao diện và quyền sử dụng khỏi nơi giữ vật liệu khóa |
| Thiết bị cần hoạt động ngoại tuyến và khóa phải phục hồi sau hỏng hóc | Cân nhắc kho khóa có sao lưu được bảo vệ hoặc kiến trúc HSM có dự phòng | Cần cân bằng khả năng phục hồi với rủi ro tạo bản sao khóa |

Đây là hướng dẫn khái quát, không phải quy tắc bắt buộc. Một số môi trường có thể sử dụng dịch vụ quản lý khóa từ xa hoặc mô-đun phần cứng dùng chung. Điều cần bảo đảm là cơ chế được chọn đáp ứng chính sách, mô hình đe dọa, yêu cầu sẵn sàng và khả năng vận hành.

## 8. Quyền truy cập và nguyên tắc đặc quyền tối thiểu

Khóa an toàn vẫn có thể bị lạm dụng nếu quá nhiều thành phần được phép sử dụng. Chính sách nên cấp quyền theo nguyên tắc đặc quyền tối thiểu:

- Chỉ danh tính hoặc dịch vụ cần thiết mới được yêu cầu thao tác với khóa.
- Tách quyền quản trị kho khóa, quyền phê duyệt thao tác nhạy cảm và quyền sử dụng khóa thường xuyên.
- Giới hạn mục đích sử dụng theo loại khóa, chẳng hạn chỉ ký xác thực hoặc chỉ ký chứng chỉ.
- Không dùng một khóa cho nhiều mục đích không liên quan nếu có thể tách khóa.
- Yêu cầu xác thực bổ sung hoặc phê duyệt nhiều bên đối với thao tác có tác động lớn.
- Thu hồi quyền ngay khi người dùng, dịch vụ hoặc thiết bị không còn nhiệm vụ cần sử dụng khóa.
- Kiểm toán việc thay đổi chính sách và các lần sử dụng khóa bất thường.

Phân tách nhiệm vụ đặc biệt quan trọng với khóa CA và khóa gốc. Một người không nên có toàn quyền không kiểm soát đối với việc tạo, phê duyệt, sử dụng, sao lưu và phục hồi khóa có giá trị cao. Cơ chế kiểm soát nhiều người giúp giảm rủi ro từ một tài khoản hoặc cá nhân bị xâm phạm.

## 9. Sao lưu, phục hồi và tính sẵn sàng

Khóa không thể xuất giúp giảm nguy cơ bị sao chép nhưng có thể làm tăng rủi ro mất khóa nếu thiết bị hỏng hoặc bị thay thế. Một chiến lược bảo vệ phải xem xét cả tính bí mật lẫn khả năng phục hồi.

### 9.1. Kho khóa hệ điều hành

Khả năng sao lưu phụ thuộc cách kho lưu trữ được triển khai. Nếu khóa có thể xuất, bản sao cần được mã hóa, kiểm soát quyền truy cập, ghi nhận vị trí và thời hạn lưu. Nếu khóa được ràng buộc với thiết bị hoặc phần cứng, bản sao có thể không khôi phục được trên thiết bị khác. Cần thử nghiệm quy trình phục hồi trước khi xảy ra sự cố.

### 9.2. HSM

HSM có thể hỗ trợ sao lưu và khôi phục khóa bằng cơ chế bảo vệ riêng, chẳng hạn gói sao lưu được mã hóa hoặc quy trình nhân bản giữa các thiết bị cùng miền bảo mật. Việc sao lưu cần có phân quyền, kiểm soát nhiều người và kiểm tra tính toàn vẹn. Dự phòng HSM cần được thiết kế để mất một thiết bị không làm mất khả năng sử dụng khóa trọng yếu.

Không phải mọi khóa HSM đều có thể sao lưu hoặc xuất. Với khóa không thể di chuyển, tổ chức có thể cần chiến lược thay khóa và cấp lại chứng chỉ nếu thiết bị mất. Chính sách phải xác định trước tác động này.

### 9.3. TPM

Khóa gắn với TPM thường có tính phụ thuộc thiết bị. Khi thiết bị hỏng hoặc TPM bị thay thế, khóa có thể không thể phục hồi trên phần cứng mới. Một số kiến trúc có thể dùng cơ chế phục hồi được thiết kế trước, khóa bao bọc hoặc quy trình đăng ký lại danh tính. Không nên giả định có thể sao chép nguyên trạng khóa TPM sang thiết bị khác.

### 9.4. Cân bằng bí mật và phục hồi

Sao lưu càng thuận tiện thì thường càng tạo thêm bản sao hoặc điểm có thể bị tấn công. Không sao lưu có thể làm mất khả năng phục hồi. Quyết định cần dựa trên mức độ quan trọng của khóa, khả năng tạo lại danh tính, hậu quả gián đoạn và chính sách quản trị.

## 10. Kiểm toán và giám sát sử dụng khóa

Một cơ chế bảo vệ khóa cần cung cấp đủ thông tin để phát hiện việc sử dụng bất thường mà không làm lộ bí mật. Những sự kiện nên được xem xét ghi nhận:

- Tạo khóa, nhập khóa, thay đổi thuộc tính và thay đổi chính sách.
- Cấp hoặc thu hồi quyền sử dụng khóa.
- Yêu cầu ký, giải mã hoặc thao tác mật mã quan trọng, cùng danh tính thành phần yêu cầu.
- Lỗi xác thực, yêu cầu bị từ chối và thao tác vượt quá giới hạn.
- Xuất khóa, sao lưu, phục hồi hoặc xóa khóa, nếu các thao tác này được phép.
- Thay đổi trạng thái phần cứng, cấu hình tin cậy hoặc firmware theo khả năng của cơ chế.
- Sự kiện attestation thất bại hoặc trạng thái nền tảng không đáp ứng chính sách.

Nhật ký cần được bảo vệ khỏi sửa đổi, giới hạn quyền đọc và lưu giữ theo chính sách. Không ghi giá trị khóa riêng, mật khẩu, dữ liệu giải mã hoặc thông tin xác thực có thể tái sử dụng. Cần cảnh báo khi một khóa được sử dụng từ danh tính, thời điểm, tần suất hoặc mục đích bất thường.

## 11. Quản lý vòng đời khóa trong kho khóa, HSM và TPM

Việc bảo vệ khóa không kết thúc sau khi tạo khóa. Một vòng đời đầy đủ thường gồm:

1. **Xác định yêu cầu:** loại khóa, mục đích, thuật toán, thời gian sử dụng, mức độ nhạy cảm và yêu cầu phục hồi.
2. **Tạo khóa:** dùng nguồn ngẫu nhiên và cơ chế sinh khóa được chấp nhận; ưu tiên tạo khóa trong ranh giới bảo vệ khi yêu cầu khóa không thể xuất.
3. **Đăng ký và gắn chứng chỉ:** đưa khóa công khai vào yêu cầu cấp chứng chỉ; xác minh danh tính và mục đích theo chính sách CA.
4. **Cấp quyền sử dụng:** giới hạn người dùng, dịch vụ và thao tác được phép.
5. **Sử dụng và giám sát:** thực hiện thao tác mật mã qua giao diện được bảo vệ; theo dõi và kiểm toán sự kiện.
6. **Sao lưu hoặc phục hồi:** chỉ thực hiện nếu được chính sách cho phép và có cơ chế bảo vệ tương xứng.
7. **Xoay vòng:** tạo khóa mới theo chu kỳ hoặc khi có thay đổi rủi ro; phát hành chứng chỉ mới và chuyển đổi các bên liên quan.
8. **Thu hồi:** khi khóa bị lộ hoặc không còn được phép sử dụng, thu hồi chứng chỉ và chặn các thao tác bằng khóa đó.
9. **Hủy hoặc ngừng sử dụng:** xóa khóa theo cơ chế của kho hoặc phần cứng, xử lý bản sao lưu và ghi nhận kết quả.

Với khóa ký dữ liệu dài hạn, việc ngừng sử dụng khóa không nhất thiết đồng nghĩa xóa ngay mọi bằng chứng cần cho xác minh chữ ký cũ. Cần tách việc ngăn tạo chữ ký mới khỏi việc duy trì dữ liệu cần thiết để kiểm tra chữ ký đã tạo trong quá khứ.

## 12. Các lỗi thường gặp khi lựa chọn và vận hành

- **Cho rằng kho khóa hệ điều hành luôn lưu khóa trong phần cứng:** cần xác minh nhà cung cấp lưu trữ thực tế và chính sách không xuất khóa.
- **Cho rằng HSM ngăn mọi hành vi giả mạo:** HSM bảo vệ vật liệu khóa, nhưng ứng dụng được cấp quyền vẫn có thể yêu cầu ký dữ liệu độc hại.
- **Coi TPM và HSM là cùng một loại thiết bị:** TPM thường gắn với nền tảng và attestation; HSM thường phục vụ quản lý khóa và thao tác mật mã chuyên dụng ở phạm vi tổ chức hoặc dịch vụ.
- **Chỉ bật mã hóa khi lưu trữ:** cần kiểm soát cả quyền sử dụng, quyền xuất, sao lưu, phục hồi và quản trị.
- **Không phân biệt không thể đọc với không thể sử dụng:** khóa không xuất được vẫn có thể bị lạm dụng qua API nếu quyền gọi quá rộng.
- **Không lập kế hoạch khi thiết bị hỏng:** khóa gắn TPM hoặc khóa không thể di chuyển trong HSM có thể mất khả năng phục hồi nếu không có chiến lược từ trước.
- **Sao lưu khóa không kiểm soát:** bản sao hoặc mật khẩu yếu có thể trở thành đường tấn công dễ hơn thiết bị gốc.
- **Dùng chung một khóa cho nhiều mục đích:** sự cố ở một mục đích có thể ảnh hưởng đến tất cả dịch vụ sử dụng khóa.
- **Không kiểm tra trạng thái và quyền:** người dùng hoặc dịch vụ đã rời vai trò vẫn có thể tiếp tục yêu cầu sử dụng khóa nếu quyền không được thu hồi.
- **Bỏ qua kiểm toán:** thiếu nhật ký khiến khó phát hiện lạm dụng hoặc xác định phạm vi sự cố.

## 13. Tình huống lựa chọn minh họa

| Tình huống | Cách tiếp cận có thể phù hợp | Điều cần xác minh |
|---|---|---|
| Một dịch vụ cần khóa ký riêng, phân quyền theo danh tính dịch vụ | Kho khóa hệ điều hành hoặc dịch vụ quản lý khóa có phần cứng hỗ trợ | Khóa có không thể xuất không, quyền ký được giới hạn thế nào, tài khoản dịch vụ được bảo vệ ra sao |
| Thiết bị cần chứng minh danh tính gắn với chính thiết bị đó | TPM | Khóa có được tạo và ràng buộc với thiết bị không; quy trình attestation và phục hồi có rõ ràng không |
| CA cần bảo vệ khóa phát hành chứng chỉ | HSM | Phân tách vai trò, phê duyệt nhiều bên, sao lưu an toàn và dự phòng thiết bị |
| Một tổ chức muốn tập trung quản trị khóa cho nhiều dịch vụ | Dịch vụ quản lý khóa kết hợp HSM hoặc cơ chế phần cứng phù hợp | Danh tính gọi dịch vụ, chính sách theo khóa, kiểm toán, phân vùng và tính sẵn sàng |
| Máy tính cá nhân cần bảo vệ khóa người dùng | Kho khóa hệ điều hành, có thể được TPM hỗ trợ | Khóa gắn người dùng hay thiết bị, quyền xuất, bảo vệ khi tài khoản bị chiếm và phục hồi khi mất thiết bị |

Các tình huống trên không thay thế việc đánh giá mô hình đe dọa. Một tổ chức có thể cần kết hợp nhiều cơ chế và phân loại khóa theo mức độ nhạy cảm thay vì chọn một giải pháp duy nhất cho mọi khóa.

## 14. Danh sách rà soát trước khi đưa khóa vào sử dụng

Trước khi triển khai, hãy xác nhận:

- Khóa được dùng cho mục đích nào và hậu quả nếu bị lộ là gì?
- Kho khóa hệ điều hành lưu khóa bằng phần mềm hay có phần cứng bảo vệ?
- HSM hoặc TPM có đáp ứng thuật toán, mục đích và mức bảo vệ cần thiết không?
- Khóa có thể xuất không? Nếu có, ai được phép xuất và cơ chế bảo vệ bản xuất là gì?
- Ứng dụng có thể yêu cầu những thao tác nào? Có giới hạn dữ liệu, tần suất và danh tính gọi không?
- Quyền quản trị, quyền phê duyệt và quyền sử dụng khóa có được phân tách không?
- Có quy trình sao lưu, phục hồi, dự phòng và kiểm thử phục hồi không?
- Khóa có được tạo trong ranh giới bảo vệ phù hợp và liên kết đúng với chứng chỉ không?
- Nhật ký có ghi nhận thao tác quan trọng mà không tiết lộ bí mật không?
- Có quy trình xoay vòng, thu hồi, xử lý sự cố và hủy khóa không?
- Nếu thiết bị hoặc phần cứng bảo vệ bị mất, hỏng hoặc thay thế, dịch vụ sẽ phục hồi hay cấp lại danh tính như thế nào?

Kho khóa hệ điều hành, HSM và TPM cung cấp những ranh giới bảo vệ khác nhau. Kho khóa hệ điều hành thuận tiện cho quản lý theo danh tính và quyền của hệ thống; HSM bảo vệ khóa và thực hiện thao tác mật mã trong phần cứng chuyên dụng; TPM gắn khóa với nền tảng và có thể hỗ trợ đo lường, sealing và attestation. Lựa chọn đúng cần dựa trên giá trị khóa, mô hình đe dọa, khả năng vận hành và yêu cầu phục hồi. Dù lưu ở đâu, khóa riêng vẫn cần đặc quyền tối thiểu, kiểm toán, xoay vòng và quy trình ứng phó khi bị xâm phạm.
