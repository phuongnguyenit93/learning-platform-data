# Key recovery: Thiết kế khả năng khôi phục khóa mật mã an toàn

## 1. Vì sao khôi phục khóa là bài toán resilience và security design?

Khóa mật mã có thể quyết định liệu một hệ thống còn đọc được dữ liệu, xác minh được chữ ký hoặc tiếp tục cung cấp dịch vụ sau sự cố hay không. Dữ liệu vẫn có thể nằm nguyên trong cơ sở dữ liệu và bản sao lưu, nhưng nếu khóa cần để giải mã đã mất vĩnh viễn thì các bản sao đó có thể trở nên vô dụng. Ở chiều ngược lại, một quy trình khôi phục khóa quá dễ dàng có thể tạo thành đường vòng để kẻ tấn công lấy khóa và vượt qua các biện pháp bảo vệ thông thường.

**Key recovery (khôi phục khóa)** là tập hợp cơ chế kỹ thuật, quy trình vận hành và kiểm soát quyền hạn giúp tổ chức lấy lại **khả năng sử dụng khóa hoặc khả năng truy cập tài sản được khóa bảo vệ** sau sự cố, trong phạm vi chính sách mật mã cho phép. Mục tiêu không nhất thiết là xuất được bản sao khóa thô. Trong nhiều kiến trúc, mục tiêu an toàn hơn là phục hồi dịch vụ giải mã hoặc ký bên trong KMS/HSM, tái tạo quan hệ bao khóa, hoặc khôi phục dữ liệu thông qua một cơ chế được chuẩn bị trước.

Bài học này đặt key recovery trong bối cảnh **thiết kế an toàn (secure design)**: quyền tối thiểu, mặc định từ chối, phân tách trách nhiệm, phòng vệ chiều sâu, xác định ranh giới tin cậy, giảm bề mặt tấn công và khôi phục có kiểm chứng. Đây cũng là một phần của **resilience và disaster recovery**: tính sẵn sàng chỉ thực sự có ý nghĩa khi hệ thống có thể dùng lại đúng khóa, đúng dữ liệu và đúng danh tính sau sự cố.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt mất quyền truy cập khóa, mất vật liệu khóa và khóa bị lộ; chọn hướng xử lý tương ứng.
2. Giải thích vai trò của DEK, KEK, khóa gốc, KMS/HSM, bản sao lưu khóa và metadata mã hóa.
3. Thiết kế đường khôi phục có kiểm soát, không tạo một «cửa hậu» giải mã thường trực.
4. Xây dựng runbook, tiêu chí phục hồi, kiểm toán và thử nghiệm khôi phục khóa.
5. Đánh giá các giới hạn: khóa không thể xuất, khóa không được phép phục hồi, khóa đã hủy có chủ đích và dữ liệu mất vĩnh viễn.

## 2. Xác định rõ thứ gì cần khôi phục

Thuật ngữ «mất khóa» thường che giấu nhiều kiểu sự cố khác nhau. Cần phân loại trước khi chọn giải pháp:

| Tình huống | Điều thực sự hỏng | Hướng xử lý thường phù hợp |
| --- | --- | --- |
| KMS/HSM mất kết nối hoặc ngừng dịch vụ | Đường truy cập khóa tạm thời không khả dụng | Failover theo khả năng hỗ trợ của nhà cung cấp, khôi phục mạng/IAM/dịch vụ, dùng bản sao khóa được quản lý hợp lệ |
| Người vận hành mất thông tin xác thực | Không còn quyền thực hiện thao tác mật mã | Khôi phục danh tính và quyền qua quy trình IAM, không sao chép khóa vì lý do này |
| Khóa bị vô hiệu hóa hoặc lịch sử phiên bản không được nạp | Khóa còn tồn tại nhưng bị chặn dùng | Xác minh nguyên nhân, xin phê duyệt, bật lại/khôi phục phiên bản nếu chính sách cho phép |
| Xóa nhầm khóa hoặc kho khóa | Có nguy cơ mất vật liệu khóa và metadata | Kiểm tra cửa sổ khôi phục, bản sao được hỗ trợ, backup HSM/KMS và khả năng khôi phục được diễn tập |
| Key-encryption key (KEK) bị mất, DEK vẫn được bao khóa | Không mở được DEK nên không giải mã được dữ liệu | Phục hồi chính KEK hoặc phiên bản tương thích; bản sao của ciphertext DEK không đủ |
| Khóa bị nghi lộ hoặc bị sử dụng trái phép | Tính bí mật/toàn vẹn của khóa không còn đáng tin | Cô lập, thu hồi, thay khóa, đánh giá dữ liệu/chữ ký bị ảnh hưởng; chỉ phục hồi sau khi loại bỏ nguyên nhân |
| Khóa bị hủy có chủ đích để xóa dữ liệu mật mã | Chính sách yêu cầu khóa không còn tồn tại | Không khôi phục; cơ chế recovery phải tôn trọng chính sách xóa và thời hạn lưu giữ |

**Khôi phục tính sẵn sàng khác với khôi phục tính tin cậy.** Một khóa vừa phục hồi có thể giải mã đúng dữ liệu cũ nhưng vẫn không được phép dùng tiếp nếu từng bị lộ. Ngược lại, đổi sang khóa mới không tự động giải mã được dữ liệu vốn chỉ được bảo vệ bởi khóa cũ.

### Các loại khóa quan trọng

- **DEK (Data Encryption Key)**: khóa đối xứng mã hóa dữ liệu. Mỗi đối tượng, tập tin, tenant hoặc lô có thể dùng DEK khác nhau. DEK thường được lưu ở dạng đã bao khóa.
- **KEK (Key Encryption Key)**: khóa dùng để mã hóa/bao các DEK. Mất KEK hoặc phiên bản KEK cần thiết có thể làm mất khả năng dùng nhiều DEK cùng lúc.
- **Khóa gốc / khóa chủ (root/master key)**: nút tin cậy cấp cao nhất của một miền khóa; có thể nằm trong HSM hoặc KMS. Quyền trên khóa này có phạm vi ảnh hưởng lớn.
- **Khóa ký bất đối xứng**: khóa riêng tạo chữ ký và khóa công khai xác minh chữ ký. Khả năng phục hồi khóa riêng thường chịu chính sách nghiêm ngặt hơn khóa giải mã; khóa ký mới có thể thay thế cho chữ ký tương lai nhưng không thay đổi lịch sử chữ ký cũ.
- **Khóa phiên, khóa tạm thời và khóa dẫn xuất**: một số loại được thiết kế để hết hạn hoặc không cần lưu lâu dài. Không nên tự động bổ sung khả năng phục hồi cho khóa vốn được tạo để không thể khôi phục.

Phải ghi rõ loại khóa, mục đích, chủ sở hữu, phạm vi dữ liệu bị ảnh hưởng, thời hạn sử dụng và **chính sách recovery** cho từng nhóm, thay vì áp dụng một cơ chế duy nhất cho mọi khóa.

## 3. Ranh giới giữa recovery, backup, rotation và re-encryption

Các thao tác sau liên quan nhau nhưng giải quyết những mục tiêu khác nhau:

| Thao tác | Mục tiêu | Điểm cần nhớ |
| --- | --- | --- |
| **Backup** | Giữ bản sao đủ thông tin để phục hồi khi mất nguồn chính | Backup chỉ có giá trị khi có thể giải mã/nhập vào môi trường khôi phục hợp lệ |
| **Restore / recovery** | Phục hồi khả năng dùng khóa hoặc tài sản | Cần chứng minh khóa phục hồi là đúng và chỉ dùng trong phạm vi được duyệt |
| **Rotation** | Đưa khóa hoặc phiên bản khóa mới vào sử dụng | Dữ liệu cũ có thể vẫn cần phiên bản cũ; đổi alias không đồng nghĩa đổi mọi ciphertext |
| **Rewrap** | Bao lại DEK bằng KEK khác mà không nhất thiết giải mã lại toàn bộ dữ liệu | Cần một đường được ủy quyền để mở DEK hiện tại |
| **Re-encryption** | Giải mã dữ liệu bằng khóa cũ rồi mã hóa bằng khóa mới | Tốn tài nguyên và chỉ khả thi nếu còn khả năng giải mã dữ liệu cũ |
| **Revocation / destruction** | Chặn sử dụng hoặc hủy khóa | Có thể là biện pháp ứng phó sự cố hay xóa dữ liệu có chủ đích |

Không có phép toán chung nào suy ra được một khóa ngẫu nhiên, đủ entropy, chỉ từ ciphertext và khóa công khai. Nếu không tồn tại bản sao khóa, phương án dẫn xuất được thiết kế trước hoặc đường truy cập hợp lệ khác, dữ liệu được mã hóa mạnh **có thể không khôi phục được**. Điều này là thuộc tính bảo mật mong muốn trong nhiều hệ thống, đồng thời là rủi ro vận hành phải được quyết định trước.

## 4. Mô hình đe dọa cho đường khôi phục

Trước khi triển khai, đội thiết kế cần trả lời:

- **Tài sản cần bảo vệ:** vật liệu khóa thô, khả năng gọi thao tác giải mã/ký, DEK đã bao, backup, khóa escrow, credential quản trị, chính sách IAM, nhật ký và bằng chứng phê duyệt.
- **Đối thủ:** tài khoản quản trị bị chiếm, nhân viên nội bộ lạm quyền, kẻ lấy được bản sao backup, ransomware, lỗi automation, hoặc tác nhân tấn công nhiều lớp cùng lúc.
- **Ranh giới tin cậy:** giữa ứng dụng với KMS/HSM, production với vùng DR, backup storage với miền quản lý khóa, người yêu cầu với người phê duyệt, và môi trường kiểm thử với dữ liệu thật.
- **Hành động nguy hiểm:** xuất khóa plaintext, xóa phiên bản duy nhất, tắt audit, thay policy, chuyển khóa giữa tenant, khôi phục sang HSM không tin cậy, giải mã dữ liệu không thuộc incident.
- **Sự cố chung nguồn (common-mode failure):** cùng một danh tính quản trị có thể xóa production, backup và log; cùng một vùng cloud hoặc cùng credential có thể làm cả primary và DR thất bại.

Một quy trình recovery tốt phải chống cả **mất khóa vô ý** lẫn **lạm dụng đường recovery có chủ ý**. Cơ chế nhiều bản sao nhưng cùng một quyền xóa chưa tạo ra khả năng khôi phục độc lập.

### Các nguyên tắc bất biến

1. **Least privilege:** chỉ cho phép nhóm chịu trách nhiệm thực hiện thao tác cần thiết, trong thời gian cần thiết, trên đúng tập khóa cần khôi phục.
2. **Fail secure:** khi thiếu phê duyệt, thiếu bằng chứng toàn vẹn hoặc sai ngữ cảnh, quá trình recovery dừng lại theo hướng an toàn.
3. **Separation of duties:** cá nhân yêu cầu không đồng thời là người phê duyệt cuối, người giữ toàn bộ thành phần khóa và người tự xác nhận kết quả.
4. **Defense in depth:** bảo vệ bằng quyền, thiết bị xác thực mạnh, phê duyệt nhiều bên, mã hóa backup, kiểm toán bất biến và kiểm tra runtime.
5. **Minimize exposure:** ưu tiên phục hồi khả năng dùng khóa trong KMS/HSM; nếu kiến trúc hỗ trợ non-exportable keys thì tránh đưa plaintext key ra ngoài ranh giới đó.
6. **Auditability:** mỗi lần khôi phục phải gắn với ticket sự cố, lý do, người duyệt, tài sản, thao tác, thời gian và kết quả.

## 5. Kiến trúc envelope encryption và điểm phụ thuộc

Nhiều hệ thống dùng **envelope encryption**: dữ liệu được mã hóa bằng DEK, sau đó DEK được bao bằng KEK. KEK được bảo vệ trong KMS/HSM; bản ghi dữ liệu giữ ciphertext và DEK đã bao.

~~~mermaid
flowchart TB
    App["Ứng dụng: principal có quyền"] -->|"Encrypt / Decrypt DEK"| KMS["KMS/HSM: KEK và phiên bản"]
    App -->|"Ghi / đọc"| Store["Kho dữ liệu"]
    Store --> CT["Ciphertext dữ liệu + metadata"]
    Store --> W["DEK đã bao khóa + key version"]
    KMS -->|"Trả DEK theo chính sách"| App
    Backup["Backup dữ liệu + metadata"] -.->|Khôi phục| Store
    Recovery["Quy trình recovery được phê duyệt"] -->|"Restore/activate có kiểm soát"| KMS
~~~

Ví dụ: một doanh nghiệp lưu một triệu tài liệu. Mỗi tài liệu có một DEK riêng; các DEK được bao bởi những phiên bản KEK được quản lý tập trung. Sau thảm họa, khôi phục đủ ciphertext nhưng thiếu phiên bản KEK số 17 sẽ khiến mọi tài liệu chỉ có DEK được bao bởi phiên bản đó không đọc được, dù các tài liệu khác vẫn truy cập bình thường.

Vì vậy, sơ đồ phụ thuộc phải bao gồm:

**Ciphertext dữ liệu → DEK đã bao → KEK chính xác/phiên bản → KMS/HSM còn hoạt động → quyền gọi giải mã → metadata đúng.**

Một mắt xích thiếu có thể làm toàn bộ chuỗi thất bại. Khôi phục cơ sở dữ liệu mà không khôi phục metadata khóa, mapping phiên bản hoặc policy là một phương án DR chưa hoàn chỉnh.

### Những metadata phải duy trì

Với mỗi đối tượng mã hóa hoặc nhóm đối tượng, cần lưu tối thiểu những thông tin cần để chọn đúng đường giải mã:

- Định danh khóa/phiên bản khóa thực tế, **không chỉ alias có thể thay đổi**.
- Thuật toán, tham số bắt buộc như nonce/IV, tag xác thực, định dạng ciphertext và phiên bản schema.
- DEK đã bao và cách xác định thuật toán/KEK cần dùng để mở DEK.
- Encryption context/AAD nếu thuật toán hoặc KMS yêu cầu; phải khớp với ngữ cảnh lúc mã hóa.
- Định danh tenant/đối tượng và chính sách phân quyền liên quan.
- Kiểm soát tính toàn vẹn, quan hệ giữa bản ghi và metadata, phiên bản backup.

Ví dụ một biểu diễn **minh họa**, không phải định dạng chuẩn áp dụng trực tiếp cho mọi KMS:

~~~json
{
  "object_id": "document-1842",
  "tenant_id": "tenant-a",
  "ciphertext": "<authenticated-encrypted-payload>",
  "wrapped_dek": "<encrypted-data-key>",
  "kek_id": "kms-key-id-73",
  "kek_version": "v17",
  "algorithm": "AES-256-GCM",
  "nonce": "<unique-nonce>",
  "tag": "<authentication-tag>",
  "aad": {
    "tenant_id": "tenant-a",
    "object_id": "document-1842"
  },
  "format_version": 3
}
~~~

Các giá trị trong ví dụ là giả định. Trong một số thư viện AEAD, tag được gộp vào ciphertext; trong một số KMS, bản mã DEK đã mang thông tin key version. Cần kiểm tra hợp đồng của API thực tế. Metadata không nhất thiết phải bí mật, nhưng **không được phép bị thay đổi trái phép** để chuyển ciphertext sang tenant khác, tráo key ID hoặc phá tính toàn vẹn.

## 6. Lựa chọn chiến lược key recovery

Không có một lựa chọn duy nhất tối ưu cho mọi hệ thống. Quyết định phụ thuộc độ nhạy của khóa, độ nghiêm trọng khi mất, khả năng hỗ trợ của nền tảng và yêu cầu về khôi phục.

### 6.1. Phục hồi dịch vụ KMS/HSM

Khi vật liệu khóa vẫn còn, lựa chọn đầu tiên thường là khôi phục đường truy cập, policy, danh tính, cấu hình, mạng hoặc endpoint. Nếu sản phẩm có sao chép khóa đa vùng hay cơ chế phục hồi HSM được hỗ trợ, phải chuẩn bị và thử nghiệm **trước sự cố**.

Lưu ý rằng đa vùng, high availability và disaster recovery là các thuộc tính khác nhau. Một bản sao phục vụ request không mặc nhiên là backup độc lập trước thao tác xóa nhầm hoặc credential bị chiếm. Cần xem xét phạm vi lan truyền của delete, disable, policy update và sự cố nhà cung cấp.

### 6.2. Backup vật liệu khóa theo cơ chế được hỗ trợ

Một số HSM có cơ chế backup/restore vật liệu khóa được bao bởi cơ chế chuyên dụng, chỉ cho khôi phục lên thiết bị hoặc cụm được cấp phép. Một số cloud KMS quản lý khóa không cho xuất vật liệu khóa do dịch vụ tạo, và khả năng restore phụ thuộc loại khóa, sản phẩm, phiên bản, cửa sổ xóa hoặc cơ chế replica.

**Tuyệt đối không giả định mọi KMS đều có chức năng export và import cùng một khóa.** Phải xác nhận chính xác các giới hạn sản phẩm, residency, BYOK/HYOK, domain xuất nhập và quy trình DR ngay từ lúc chọn nền tảng.

### 6.3. Key escrow và chia quyền khôi phục

**Key escrow** lưu một phiên bản hoặc thông tin khôi phục của khóa trong một miền có kiểm soát. Nó tăng cơ hội khôi phục nhưng cũng tạo thêm một nơi cần bảo vệ. Escrow nên có chính sách riêng, phân tách người nắm giữ, bằng chứng phê duyệt và công cụ kiểm tra tích hợp.

Với **threshold secret sharing**, một bí mật được chia thành nhiều phần và chỉ đủ số phần theo ngưỡng mới tái dựng được. Ví dụ cấu hình 3-trong-5 cho phép khôi phục khi có 3 người giữ phần hợp lệ trong số 5 người. Tuy nhiên:

- Ngưỡng 3-trong-5 chỉ hữu ích nếu những người/phương tiện giữ phần đủ độc lập về quyền và vị trí.
- Thao tác tái dựng có thể khiến bí mật plaintext xuất hiện trong bộ nhớ của môi trường phục hồi; môi trường này phải được kiểm soát chặt.
- Kiểm tra tính toàn vẹn và nguồn gốc từng share là cần thiết; threshold không tự bảo đảm share đúng hoặc recovery không bị ép buộc.
- Không tự viết thuật toán chia sẻ bí mật; dùng công cụ/thư viện đã được kiểm định và phù hợp chính sách.

### 6.4. Khôi phục bằng đường dữ liệu khác

Nếu khóa gốc không thể phục hồi, vẫn có thể có **đường phục hồi dữ liệu độc lập** được thiết kế từ trước, chẳng hạn bản sao đã được mã hóa dưới khóa DR riêng, snapshot có chain khóa riêng, hoặc bản xuất theo chính sách cho ứng dụng dự phòng. Đây vẫn là một miền chứa dữ liệu nhạy cảm, cần phân quyền và retention tương đương hoặc nghiêm ngặt hơn hệ thống chính.

Nếu chỉ còn ciphertext phụ thuộc khóa đã mất và không có đường khác, không thể gọi kế hoạch tạo KEK mới là «khôi phục» dữ liệu cũ.

### Bảng quyết định rút gọn

| Phương án | Ưu điểm | Điểm yếu / điều kiện |
| --- | --- | --- |
| KMS/HSM HA và replica | Giảm ngừng dịch vụ, thường không cần xuất khóa | Có thể cùng lỗi logic/xóa/credential; cần kiểm tra tính độc lập |
| Restore backup HSM/KMS | Có thể phục hồi chính khóa và lịch sử phiên bản | Giới hạn sản phẩm, thiết bị đích, khóa bao backup và thao tác vận hành |
| Escrow có nhiều bên giữ quyền | Khôi phục khi mất quyền truy cập nguồn chính | Tăng bề mặt tấn công; đòi hỏi quy trình chặt chẽ |
| Bản dữ liệu dự phòng mã hóa độc lập | Giảm phụ thuộc một miền khóa | Chi phí lưu trữ, đồng bộ, rủi ro lộ dữ liệu/khóa DR |
| Không hỗ trợ recovery | Hạn chế đường truy cập ngoài ý muốn, phù hợp bí mật không thể lưu lại | Mất khóa có thể đồng nghĩa mất dữ liệu; cần chấp nhận và truyền thông rõ |

## 7. Thiết kế backup khóa an toàn

Một backup khóa không chỉ là một tập tin có tên «keys.bak». Khả năng phục hồi phụ thuộc sự hiện diện và tính toàn vẹn của cả chuỗi khóa, metadata, policy, cơ chế mở backup và môi trường import.

### 7.1. Đảm bảo khả năng khôi phục

Thiết kế phải trả lời rõ:

1. Backup nào chứa những key ID và version nào? Phạm vi dữ liệu phụ thuộc vào chúng?
2. Ai và hệ thống nào có khả năng tạo backup, đọc backup, xóa backup, mở backup và import?
3. Khóa nào bảo vệ backup; làm sao khôi phục khóa bảo vệ backup khi chính hệ thống quản lý khóa gặp sự cố?
4. Backup và phương tiện phục hồi có độc lập với tài khoản/vùng/hạ tầng production bị ảnh hưởng không?
5. Khôi phục sang HSM/KMS nào được phép, với điều kiện attestation hoặc xác nhận thiết bị nào?
6. Có thể xác minh bản sao bằng bài kiểm tra giải mã hoặc ký có kiểm soát mà không truy xuất dữ liệu hàng loạt không?

Tránh **vòng phụ thuộc khép kín**: backup KEK được mã hóa bằng một khóa chỉ tồn tại trong chính KMS đang cần khôi phục, trong khi KMS đó không thể phục hồi khi mất KEK. Phải vẽ sơ đồ «ai mở khóa cho ai» đến được một gốc tin cậy độc lập và được vận hành an toàn.

### 7.2. Kiểm soát nơi lưu backup

- Mã hóa backup theo cơ chế được hỗ trợ, bảo vệ khóa mở backup tách biệt; không lưu khóa plaintext cùng vị trí backup.
- Giới hạn quyền tạo/đọc/xóa/khôi phục; tách quyền quản lý backup khỏi quyền quản trị production và quyền quản lý log.
- Cân nhắc lưu trữ bất biến, versioning, bảo vệ khỏi xóa, bản sao offline hoặc vùng quản trị độc lập theo rủi ro thực tế.
- Áp dụng kiểm tra toàn vẹn, danh mục bản sao, kiểm soát thay đổi và phát hiện thao tác bất thường; xác thực nguồn bản sao trước restore.
- Định nghĩa retention theo vòng đời dữ liệu, nghĩa vụ pháp lý, khả năng đọc dữ liệu lịch sử và chính sách hủy khóa. Không giữ khóa vô hạn chỉ vì backup không có thời hạn.
- Định kỳ kiểm tra có thể **khôi phục và sử dụng hợp lệ**; thành công ở bước ghi backup không chứng minh khả năng recovery.

Quy tắc nhiều bản sao hoặc «3-2-1» có thể hữu ích cho độ bền lưu trữ, nhưng không thay thế mô hình quyền và tính độc lập của khóa. Ba bản sao cùng bị một principal xóa vẫn là một điểm lỗi logic.

## 8. Recovery phải có kiểm soát truy cập đặc biệt

Quyền recovery có thể mạnh ngang quyền giải mã toàn bộ dữ liệu. Do đó, không nên cấp thường trực cho tài khoản dịch vụ thông thường hoặc một quản trị viên duy nhất.

### 8.1. Luồng yêu cầu, phê duyệt và thực thi

~~~mermaid
flowchart TD
    A["Phát hiện sự cố / ticket"] --> B{"Phân loại: mất quyền, mất khóa hay lộ khóa?"}
    B -->|"Mất quyền / dịch vụ"| C["Khôi phục IAM, mạng, KMS theo runbook"]
    B -->|"Mất vật liệu khóa"| D["Xác định phạm vi, RTO/RPO, backup hợp lệ"]
    B -->|"Nghi lộ"| E["Cô lập, thu hồi, điều tra và xác định đường thay khóa"]
    D --> F{"Đủ phê duyệt nhiều bên và xác thực mạnh?"}
    F -->|"Không"| X["Dừng, ghi log, chuyển escalation"]
    F -->|"Có"| G["Môi trường recovery cô lập / được attest"]
    G --> H["Xác minh backup, metadata, policy"]
    H --> I{"Kiểm tra toàn vẹn và đúng đối tượng?"}
    I -->|"Không"| X
    I -->|"Có"| J["Restore/activate theo quyền hạn hẹp"]
    J --> K["Canary test, đối soát dữ liệu, tái lập dịch vụ"]
    K --> L["Thu hồi quyền tạm, kiểm toán, hậu kiểm"]
    E --> L
    C --> L
~~~

Một yêu cầu hợp lệ thường cần các thành phần:

- **Yêu cầu có định danh:** incident ID, người yêu cầu, nhóm khóa, tác động, lý do recovery và khoảng thời gian thực hiện.
- **Bằng chứng và đối soát:** sự cố đã được xác nhận, backup được chọn, version và checksum, bản đồ phụ thuộc dữ liệu.
- **Phê duyệt độc lập:** ít nhất một người chịu trách nhiệm bảo mật hoặc chủ sở hữu dữ liệu tham gia theo mức độ rủi ro; áp dụng mô hình M-of-N khi cần.
- **Xác thực mạnh:** tài khoản cá nhân, MFA chống phishing khi khả thi, tài khoản đặc quyền theo phiên, không sử dụng mật khẩu chia sẻ.
- **Quyền tạm thời:** just-in-time, hết hạn tự động, ràng buộc theo key ID, thao tác và môi trường.
- **Thực thi kín:** dùng API restore của KMS/HSM hoặc môi trường cô lập; không in khóa ra console, ticket, chat, file tạm hay CI log.
- **Audit độc lập:** ghi lại request, approvals, thay đổi policy, thời gian, kết quả kiểm tra, quyền tạm bị thu hồi và các ngoại lệ.

Trong tình huống khẩn cấp, cơ chế **break-glass** cần được thiết kế sẵn, diễn tập và kiểm toán sau đó. «Khẩn cấp» không phải lý do để bỏ mọi ranh giới tin cậy; nên có những giới hạn tối thiểu tự động như xác thực nhiều yếu tố, thời hạn ngắn, phạm vi khóa xác định và cảnh báo tức thời.

### 8.2. Không tạo tuyến bypass xác thực người dùng

Phục hồi khóa hệ thống không đồng nghĩa có quyền truy cập mọi dữ liệu người dùng. Ví dụ, nếu một ứng dụng dùng khóa riêng do người dùng tự quản và chính sách là **zero-knowledge**, phía dịch vụ có thể chủ đích không có khả năng khôi phục khóa đó. Thêm escrow máy chủ sẽ thay đổi cam kết an ninh và quyền riêng tư của sản phẩm.

Mọi quyết định về escrow phải được thể hiện trong yêu cầu nghiệp vụ và mô hình đe dọa, minh bạch với chủ sở hữu dữ liệu, thay vì xuất hiện ngầm như tiện ích vận hành.

## 9. Kế hoạch khôi phục: RTO, RPO và các phụ thuộc

**RTO (Recovery Time Objective)** là thời gian gián đoạn tối đa hệ thống hướng tới trước khi phục hồi khả năng phục vụ. **RPO (Recovery Point Objective)** là mức mất dữ liệu/thay đổi có thể chấp nhận theo mốc thời gian. Cả hai mục tiêu cần tính đến chuỗi khóa.

Ví dụ minh họa: dịch vụ lưu hồ sơ có RTO mục tiêu 4 giờ và RPO mục tiêu 15 phút. Nếu snapshot dữ liệu được lưu mỗi 5 phút nhưng backup mapping DEK/KEK chỉ cập nhật mỗi ngày, bộ dữ liệu tại mốc 15 phút trước có thể chứa bản ghi không mở được. RPO thực tế khi đó có thể kém xa con số công bố của hệ thống lưu trữ.

Khi lập kế hoạch cần xem xét:

| Thành phần | Câu hỏi kiểm tra |
| --- | --- |
| Dữ liệu mã hóa | Có snapshot/copy nhất quán với DEK, metadata và schema không? |
| DEK/KEK | Mọi phiên bản còn cần cho dữ liệu retention có được bảo toàn không? |
| KMS/HSM | Có đường khôi phục hoạt động trong giới hạn RTO? Có phụ thuộc thiết bị, cloud region, network hoặc quorum? |
| IAM và approvals | Người có quyền DR có thể xác thực khi hệ thống SSO/IdP chính bị sự cố không? |
| Audit và evidence | Có lưu được bằng chứng không thể dễ dàng sửa bởi chính người thực hiện recovery? |
| DNS, PKI, certificate | Các kết nối đến hệ thống khôi phục có chứng thực hợp lệ? |
| Runbook, nhân sự | Có đủ người giữ phần khóa, quyền phê duyệt và kênh liên lạc trong thời gian mục tiêu? |

Độ sẵn sàng của khóa là **điều kiện tiên quyết** để đo thành công phục hồi dữ liệu mã hóa. Thử nghiệm DR phải đọc/giải mã một tập mẫu có kiểm soát, không chỉ kiểm tra ứng dụng đã lên và HTTP trả 200.

## 10. Quy trình khôi phục chuẩn (runbook)

Một runbook thực hành có thể dùng các bước sau. Mỗi bước cần người chịu trách nhiệm và tiêu chí tiếp tục rõ ràng.

### Bước 1 — Phát hiện, xác thực và phân loại

Xác minh key ID, phiên bản, timestamp, thông báo lỗi, lịch sử IAM, lệnh disable/delete, tác động đến dữ liệu. Phân biệt lỗi mạng hoặc permission với mất vật liệu khóa. Nếu có dấu hiệu lộ khóa, xử lý theo nhánh incident response; tránh khôi phục sử dụng một khóa đã mất tin cậy.

**Đầu ra:** incident ID, mức nghiêm trọng, phạm vi key/data, chủ sở hữu và giả thuyết nguyên nhân.

### Bước 2 — Ngăn mở rộng tác động

Đóng băng các thao tác phá hủy có liên quan: xóa khóa, tự động dọn phiên bản, backup overwrite, rotation nguy hiểm, replication cấu hình lỗi. Giới hạn quyền của tài khoản nghi bị chiếm, nhưng phải cân nhắc cơ chế này có khiến hệ thống ngừng hoàn toàn hay không. Bảo toàn log và bằng chứng.

**Đầu ra:** hệ thống ở trạng thái đủ an toàn để thực hiện recovery.

### Bước 3 — Chọn checkpoint phục hồi

Đối chiếu manifest backup, key IDs, versions, phạm vi dữ liệu, retention và thời điểm gần nhất nhất quán. Kiểm tra key version đúng với ciphertext tại checkpoint. Nếu metadata không tương thích hoặc thiếu bản sao KEK thì đánh dấu **unrecoverable/partial** cho phần dữ liệu đó, không thay key ID tùy tiện.

**Đầu ra:** tập backup/checkpoint được chấp thuận, danh mục dữ liệu dự kiến khôi phục.

### Bước 4 — Phê duyệt và dựng môi trường sạch

Yêu cầu phê duyệt nhiều bên, cấp quyền tạm thời theo phạm vi, kiểm tra tình trạng KMS/HSM đích, network, attestation nếu có, cấu hình audit và khóa mở backup. Đảm bảo nơi phục hồi được bảo vệ ở mức tương xứng và không do nguồn sự cố đang kiểm soát.

**Đầu ra:** phiên recovery có thời hạn, người thực hiện được ghi nhận, đích khôi phục được xác thực.

### Bước 5 — Khôi phục, xác thực toàn vẹn và canary

Sử dụng chức năng restore/import được nhà cung cấp hỗ trợ hoặc kích hoạt replica sẵn có. Đối chiếu key fingerprint hoặc các thuộc tính định danh thích hợp **mà không xuất bí mật**. Dùng dữ liệu canary, chữ ký test hoặc những đối tượng được chỉ định để xác minh: đúng dữ liệu, đúng tenant, đúng AAD, không thay đổi nội dung, đúng quyền.

**Đầu ra:** bằng chứng kiểm tra thành công cho từng lớp khóa và tập dữ liệu; dừng nếu sai lệch.

### Bước 6 — Khôi phục dịch vụ theo đợt

Mở truy cập theo nhóm nhỏ, giám sát lỗi decrypt, latency KMS, tần suất dùng key version cũ, số lần AccessDenied, cảnh báo thao tác bất thường. Giới hạn tốc độ nếu việc khôi phục khiến KMS/HSM quá tải. Nếu thử nghiệm thất bại, thực thi phương án rollback an toàn đã thiết kế trước.

**Đầu ra:** dịch vụ phục hồi trong phạm vi chấp nhận, dữ liệu được đối soát.

### Bước 7 — Đóng phiên recovery và hậu kiểm

Thu hồi quyền tạm, vô hiệu token/credential phát sinh, xử lý bản tạm chứa thông tin nhạy cảm đúng chính sách, khóa lại escrow/quorum, lưu log và biên bản. Nếu sự cố liên quan compromise, thực hiện kế hoạch rotate/rewrap/re-encrypt, thu hồi chứng chỉ hoặc credential liên quan và đánh giá tác động lịch sử.

**Đầu ra:** incident được đóng có điều kiện rõ ràng, evidence và action item phòng ngừa tái diễn.

### Mẫu quyết định phục hồi

~~~text
Incident: INC-2048 (minh họa)
Tài sản: KEK-version-17 / tenant-a / tập hồ sơ lịch sử
Nguyên nhân xác minh: chính sách deny nhầm; vật liệu khóa vẫn còn
Phạm vi: chỉ thao tác restore policy, không export key material
Backup/checkpoint: không cần restore key; dùng policy version trước sự cố
Phê duyệt: data owner và security on-call
Thời hạn quyền: phiên khẩn cấp đã định nghĩa, hết hạn tự động
Kiểm tra: canary decrypt thành công, AAD đúng, audit event đầy đủ
Đóng phiên: thu hồi quyền, đối soát sự kiện, cập nhật guardrail policy
~~~

Đây là trường hợp minh họa khôi phục **quyền dùng khóa**, không phải tạo lại khóa đã mất. Lựa chọn ít xâm lấn như vậy thường giảm nguy cơ làm lộ vật liệu khóa.

## 11. Khóa bị xâm phạm: phục hồi dịch vụ chưa đủ

Nếu khóa bị nghi lộ, cần phân biệt **khóa dùng giải mã** và **khóa dùng ký/xác thực**.

Với khóa giải mã, đối thủ có thể đã giải mã dữ liệu từng được mã hóa bằng khóa đó nếu có ciphertext tương ứng. Việc rotate từ bây giờ **không xóa khả năng đối thủ đã lưu dữ liệu hoặc khóa cũ**. Tùy phạm vi ảnh hưởng, cần đánh giá lại bản sao dữ liệu, quyền truy cập, yêu cầu thông báo và phương án mã hóa lại dữ liệu chưa bị lộ.

Với khóa ký, cần ngăn chữ ký mới từ khóa bị lộ, thu hồi hoặc thay thế certificate/khóa tin cậy nếu áp dụng, phân biệt tài liệu ký trước sự cố với chữ ký sau thời điểm nghi xâm phạm, và duy trì bằng chứng thời gian khi cần. Sinh cặp khóa mới không làm các chữ ký giả mạo bằng khóa cũ tự biến mất.

Một kế hoạch ứng phó thường gồm:

1. Cô lập chủ thể hoặc endpoint nghi bị lộ; bảo toàn bằng chứng và xác định thời gian ảnh hưởng.
2. Đưa khóa bị lộ ra khỏi đường thao tác mới; thu hồi quyền/certificate theo loại khóa.
3. Tạo khóa mới trong miền tin cậy, đổi luồng sử dụng sang khóa mới và thực hiện rewrap/re-encrypt theo kế hoạch.
4. Giữ khả năng đọc dữ liệu lịch sử trong môi trường hạn chế nếu yêu cầu retention buộc phải như vậy; hạn chế dùng tiếp khóa cũ cho thao tác mới.
5. Đối soát log, thông báo đối tượng liên quan nếu bắt buộc và xử lý nguyên nhân gốc.

**Không khôi phục khóa đã bị compromise rồi coi sự cố đã kết thúc** chỉ vì ứng dụng lại decrypt thành công.

## 12. Vòng đời khóa và những trạng thái nhạy cảm

~~~mermaid
stateDiagram-v2
    [*] --> Generated: Tạo trong môi trường tin cậy
    Generated --> Active: Cấp policy và kiểm tra
    Active --> Retired: Ngừng dùng cho dữ liệu mới
    Retired --> Archived: Giữ theo retention
    Active --> Suspended: Sự cố / nghi lộ
    Suspended --> Active: Chỉ khi được xác minh an toàn
    Suspended --> Retired: Thu hồi / thay thế
    Archived --> Destroyed: Hết nghĩa vụ giữ
    Retired --> Destroyed: Hủy được phép
    Destroyed --> [*]
~~~

Trong thực tế, các hệ thống đặt tên trạng thái khác nhau và có thể giữ nhiều phiên bản. Sơ đồ diễn tả chính sách logic; **Destroyed** được hiểu là không thể phục hồi theo thiết kế. Nếu hệ thống vẫn còn backup phục hồi được khóa đã được tuyên bố hủy, tuyên bố xóa mật mã (crypto-shredding) không còn đúng.

Lập danh mục cho từng khóa với tối thiểu:

| Thuộc tính | Ví dụ/ý nghĩa |
| --- | --- |
| Ownership | Chủ sở hữu dữ liệu và nhóm chịu trách nhiệm kỹ thuật |
| Purpose | Mã hóa dữ liệu, bao DEK, ký, TLS, xác thực... |
| Scope | Ứng dụng, tenant, vùng, phân loại dữ liệu |
| Key provenance | KMS/HSM tạo, import, BYOK; chính sách có được xuất không |
| Version dependency | Những ciphertext/bản ghi còn phụ thuộc từng key version |
| Recovery policy | Restore qua KMS/HSM, escrow, DR copy hoặc cố ý không hỗ trợ |
| Retention/destruction | Giữ đến khi nào và khi nào phải hủy mọi đường recovery |
| RTO/RPO and owner | Mục tiêu, người ký duyệt, thời điểm thử nghiệm gần nhất |

Quy tắc lưu giữ: chỉ xóa phiên bản khóa cũ khi xác minh **không còn dữ liệu hợp lệ cần nó** hoặc khi chính sách hủy dữ liệu yêu cầu. Việc dùng alias trỏ tới phiên bản mới có thể không thay đổi nhu cầu duy trì phiên bản cũ để giải mã.

## 13. Các tình huống thực tế để thiết kế và kiểm chứng

### Tình huống A — Hỏng một vùng KMS, khóa vẫn tin cậy

Một ứng dụng đa vùng gặp sự cố KMS ở vùng chính. Dữ liệu đã sao sang vùng DR nhưng dịch vụ không thể decrypt. Nếu đã cấu hình cơ chế replica/DR cho đúng **loại khóa và nhà cung cấp**, ứng dụng chuyển endpoint theo runbook, kiểm tra policy, encryption context và canary trước khi nhận toàn bộ lưu lượng.

**Bẫy:** có dữ liệu dự phòng không đồng nghĩa có khóa dự phòng; cũng không thể suy rằng một key ID ở vùng DR chính là bản tương đương đã được cấp quyền.

### Tình huống B — Ransomware chiếm tài khoản quản trị backup

Tác nhân tấn công xóa metadata và backup cùng trong một tài khoản cloud. Do không có vùng quyền độc lập, cả production lẫn DR đều bị ảnh hưởng.

**Bài học:** tách miền quản trị; bản sao bất biến hoặc offline cần có quy trình khôi phục và khóa mở bản sao độc lập. Khả năng restore phải được chứng minh bằng thử nghiệm mô phỏng mất tài khoản production.

### Tình huống C — Rotation làm mất khả năng đọc dữ liệu cũ

Một pipeline đổi KEK mới và xóa sớm phiên bản cũ. Các bản ghi lịch sử vẫn chứa wrapped DEK với phiên bản cũ nên lỗi decrypt xuất hiện muộn khi người dùng tra cứu hồ sơ quá khứ.

**Bài học:** rotation phải đi kèm inventory phiên bản, khả năng đọc bản ghi lịch sử, đánh giá retention và/hoặc kế hoạch rewrap có đối soát. Không xóa phiên bản cũ chỉ vì lưu lượng ghi mới đã chuyển.

### Tình huống D — Nghi lộ khóa ký dịch vụ

Khóa ký có dấu hiệu bị dùng từ principal trái phép. Nhóm vận hành có thể khôi phục dịch vụ bằng cách sinh khóa ký mới, công bố khóa công khai/chứng chỉ phù hợp và thu hồi đường tin cậy cũ theo giao thức. Quá trình ứng phó phải xử lý token hoặc chữ ký đã phát hành và khoảng thời gian bị ảnh hưởng.

**Bài học:** đối với xác thực/chữ ký, recovery có thể là **thiết lập lại trust** bằng khóa mới và phương án xác minh lịch sử; sao chép khóa riêng nghi lộ không giải quyết được bài toán.

### Tình huống E — Sản phẩm cam kết khóa người dùng không được escrow

Khách hàng mất khóa riêng dùng để giải mã. Hệ thống không có bản sao do mô hình zero-knowledge đã được công bố. Dù support mong muốn giúp, họ không thể tạo lại khóa từ ciphertext.

**Bài học:** cần thiết kế trước quy trình khôi phục dựa trên quyền sở hữu của người dùng (nếu chính sách cho phép), giải thích rõ hậu quả của mất khóa và không đưa ra tuyên bố «chắc chắn khôi phục được» không có cơ sở.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Biện pháp |
| --- | --- | --- |
| Backup dữ liệu nhưng bỏ qua khóa/metadata | Dữ liệu còn nhưng không giải mã được | Kiểm tra toàn chuỗi DEK → KEK → KMS/HSM → IAM khi diễn tập DR |
| Lưu key escrow plaintext trong cùng tài khoản production | Chiếm tài khoản có thể đồng thời đánh cắp khóa và backup | Dùng miền bảo vệ độc lập, mã hóa backup và kiểm soát nhiều bên |
| Một admin đủ quyền export và xóa audit | Tạo đường vượt qua kiểm soát và khó điều tra | Tách quyền, phê duyệt độc lập, audit ngoài miền quyền người thực thi |
| Chỉ sao alias, bỏ qua phiên bản khóa thực | Restore nhầm khóa, decrypt thất bại | Ghi nhận key ID/version và đối chiếu với encrypted DEK |
| Tin rằng KMS luôn cho export key | Không thể thực hiện runbook khi có sự cố | Kiểm tra giới hạn nền tảng và diễn tập restore thực tế |
| Chuyển backup sang HSM hoặc vùng không được phép | Vi phạm ranh giới bảo mật/compliance, nguy cơ lộ khóa | Xác thực đích, cấu hình và chính sách xuất nhập khóa |
| Tái dùng nonce/IV với AEAD theo cách không an toàn | Có thể làm mất bí mật hoặc tính toàn vẹn | Dùng thư viện được kiểm định, đảm bảo nonce đúng yêu cầu thuật toán |
| Recovery hoàn tất nhưng bỏ quyền khẩn cấp | Đường truy cập nhạy cảm còn mở dài hạn | Hết hạn tự động, thu hồi và hậu kiểm bắt buộc |
| Coi khóa đã bị lộ là an toàn sau restore | Khóa vẫn có thể bị đối thủ sử dụng | Incident response, rotation/re-encryption và đánh giá lịch sử |
| Xóa khóa «để bảo mật» khi dữ liệu còn retention | Mất dữ liệu không thể khắc phục | Gắn lịch xóa khóa với lịch dữ liệu và quy trình phê duyệt |
| Đặt recovery key trong log/ticket/hướng dẫn vận hành | Bí mật bị lộ qua công cụ cộng tác | Chỉ ghi định danh, bằng chứng và quy trình, tuyệt đối không ghi material |

## 15. Thử nghiệm phục hồi và bằng chứng vận hành

Không nên đợi thảm họa đầu tiên mới thử import backup hoặc tập hợp quorum. Tần suất kiểm tra nên dựa trên mức độ rủi ro, tốc độ thay đổi hệ thống và mục tiêu dịch vụ, đồng thời thực hiện khi thay đổi nhà cung cấp, khóa gốc, phiên bản ứng dụng hoặc IAM.

### Bộ kịch bản tối thiểu

1. **Mất đường truy cập KMS:** mô phỏng mất endpoint hoặc policy; đo thời gian failover/khôi phục quyền.
2. **Mất một key version cần cho dữ liệu lịch sử:** phục hồi theo phương thức được hỗ trợ; kiểm tra đọc dữ liệu cũ và mới.
3. **Mất metadata/backup catalog:** phục hồi mapping từ backup, đối soát phiên bản và kiểm tra tính toàn vẹn.
4. **Principal production bị chiếm:** giả lập credential không tin cậy; kiểm tra liệu backup, quorum và audit có thực sự độc lập.
5. **Sai backup hoặc sai encryption context:** bảo đảm quy trình dừng an toàn, không tự động thử nghiệm bằng cách nới quyền tùy tiện.
6. **Nghi compromise khóa:** diễn tập thay khóa và phục hồi trust mà không cho khóa cũ tiếp tục phục vụ nghiệp vụ mới.
7. **Thiếu một người giữ recovery share:** đánh giá quorum còn đủ và đường escalation vẫn đáp ứng RTO.

### Những gì cần đo

- **Recovery success rate:** tỷ lệ bài diễn tập phục hồi được đúng tài sản theo phạm vi.
- **Observed RTO/RPO:** thời gian và mức dữ liệu khôi phục thực tế, tính cả kiểm tra quyền/khóa/metadata.
- **Coverage:** tỷ lệ khóa/dữ liệu quan trọng đã có phương án recovery được thử nghiệm gần đây.
- **Key dependency gap:** số key version còn cần đọc nhưng không có đường restore đã kiểm chứng.
- **Security controls:** tỷ lệ phiên recovery có phê duyệt, MFA, quyền hết hạn và audit đầy đủ.
- **Integrity failures:** số lần canary, manifest, AAD hoặc tag xác thực không khớp.

Trong buổi diễn tập, ưu tiên dữ liệu giả lập/canary hoặc mẫu được phê duyệt và môi trường tách biệt. **Không đưa khóa thật vào script kiểm thử, log, ticket hoặc báo cáo**. Một bài diễn tập «thành công» cần chứng minh cả phục hồi được dữ liệu lẫn không vượt quyền, không sai tenant, không mở đường truy cập ngoài dự kiến.

## 16. Mẫu kiểm tra thiết kế trước khi triển khai

Dùng checklist sau trong buổi đánh giá kiến trúc:

- [ ] Mỗi loại khóa có mục đích, chủ sở hữu, dữ liệu phụ thuộc và chính sách recovery rõ ràng.
- [ ] Đã xác định ranh giới tin cậy, nguồn sự cố chung và quyền có thể xóa cả primary lẫn backup.
- [ ] Có câu trả lời cụ thể cho từng trạng thái: unavailable, disabled, deleted, compromised, intentionally destroyed.
- [ ] Đã kiểm chứng khả năng backup/restore thực của KMS/HSM hoặc nền tảng sử dụng.
- [ ] DEK, wrapped DEK, key version, encryption context và metadata có thể khôi phục nhất quán.
- [ ] Backup và khóa bảo vệ backup không có vòng phụ thuộc khiến hệ thống không thể khởi động lại.
- [ ] Quyền recovery yêu cầu phê duyệt phù hợp, MFA, phạm vi hẹp, hạn sử dụng và audit độc lập.
- [ ] Môi trường đích và đường di chuyển vật liệu khóa đáp ứng chính sách và hạn chế xuất nhập.
- [ ] Recovery không phá vỡ chính sách xóa, cam kết zero-knowledge hoặc yêu cầu retention.
- [ ] Runbook có owner, bước kiểm tra canary, tiêu chí dừng và phương án rollback an toàn.
- [ ] RTO/RPO của dữ liệu mã hóa đã tính đến thời gian khôi phục khóa và các phụ thuộc IAM.
- [ ] Đã diễn tập recovery với kết quả và evidence lưu lại; tồn tại lịch diễn tập tiếp theo.

## 17. Bài tập thiết kế

**Bối cảnh:** Một dịch vụ đa tenant lưu dữ liệu tài chính. Mỗi bản ghi có DEK riêng, DEK được bao bởi KEK quản lý trong KMS. Bản sao dữ liệu đa vùng cập nhật mỗi 10 phút, trong khi cấu hình KMS chỉ tồn tại ở vùng chính. Security yêu cầu quyền recovery phải có hai người phê duyệt. Đội vận hành đặt RTO mục tiêu 2 giờ và RPO mục tiêu 30 phút.

**Yêu cầu:** Xác định ít nhất bốn điểm lỗi có thể khiến hệ thống không đạt RTO/RPO; đề xuất thiết kế phục hồi và kiểm tra cách bảo vệ quyền recovery.

**Gợi ý lời giải:**

1. **Điểm lỗi khóa:** dữ liệu có bản sao nhưng KEK/phiên bản khóa chỉ ở vùng chính; cần cơ chế đa vùng hoặc backup/DR mà KMS thực tế hỗ trợ, kèm thử nghiệm.
2. **Điểm lỗi metadata:** sao dữ liệu mà thiếu wrapped DEK hoặc key version; cần checkpoint nhất quán cho dữ liệu và metadata để đạt RPO.
3. **Điểm lỗi danh tính:** nếu IdP chính mất, hai approver không đăng nhập được; cần cơ chế xác thực khẩn cấp có kiểm soát và được diễn tập.
4. **Điểm lỗi chung nguồn:** người có quyền production cũng có thể xóa mọi bản sao; cần miền quản trị và quyền backup độc lập.
5. **Kiểm soát recovery:** yêu cầu hai phê duyệt độc lập, tài khoản theo người, MFA, cấp quyền tạm, restore trong môi trường đáng tin, audit bất biến và kiểm tra canary theo tenant.
6. **Chứng minh mục tiêu:** mô phỏng mất vùng chính; đo từ lúc phát hiện đến lúc đọc được bản ghi mã hóa ở vùng DR và đối chiếu mốc dữ liệu khôi phục. Một ứng dụng trả HTTP 200 chưa đạt yêu cầu nếu decrypt thất bại.

**Câu hỏi mở rộng:** Nếu security cấm mọi hình thức xuất/escrow KEK, những lựa chọn DR nào còn khả thi cho đúng nền tảng KMS đang sử dụng? Nếu không có cơ chế sao chép/khôi phục đáp ứng mục tiêu, đội thiết kế phải thay đổi nền tảng, kiến trúc hoặc chấp nhận RTO/RPO khác; không thể «thêm restore» bằng một script tự chế.

## 18. Kết luận

Thiết kế key recovery là thiết kế **đường khôi phục một ranh giới tin cậy**, không chỉ lưu thêm bản sao của một secret. Một giải pháp đúng cần trả lời đồng thời: khóa nào còn cần, ai được phép phục hồi, dữ liệu/metadata nào phụ thuộc khóa, khả năng restore thực tế của KMS/HSM, mức gián đoạn chấp nhận được và cách ngăn kẻ tấn công lạm dụng quyền khôi phục.

Hai tiêu chí không thể tách rời là **recoverability** (có thể khôi phục đúng dữ liệu/dịch vụ trong tình huống đã giả định) và **security** (không tạo đường giải mã hoặc ký trái phép, kể cả trong sự cố). Chỉ khi cả hai được diễn tập và kiểm chứng bằng bằng chứng vận hành, hệ thống mới có khả năng resilience đáng tin cậy đối với tài sản được mã hóa.
