# Kiểm tra SAN, EKU và chính sách sử dụng trước khi ký CSR

Trước khi tổ chức cấp chứng chỉ (CA) ký và phát hành chứng chỉ, cần kiểm tra không chỉ chữ ký của yêu cầu ký chứng chỉ (CSR) mà còn cả danh tính được yêu cầu, mục đích sử dụng và các giới hạn của chứng chỉ. Ba nội dung đặc biệt quan trọng là **Subject Alternative Name (SAN)**, **Extended Key Usage (EKU)** và chính sách sử dụng chứng chỉ.

CSR là dữ liệu đầu vào do bên yêu cầu tạo. Chữ ký hợp lệ trên CSR có thể chứng minh bên gửi kiểm soát khóa riêng tương ứng với khóa công khai được đề nghị tại thời điểm tạo yêu cầu. Chữ ký đó không chứng minh rằng bên gửi có quyền đối với mọi tên trong SAN, cũng không buộc CA phải chấp nhận EKU, Key Usage hoặc các phần mở rộng do bên gửi đề nghị. CA phải xác minh độc lập và tạo chứng chỉ theo hồ sơ cấp phát đã được phê duyệt.

Bài học này trình bày cách rà soát SAN, EKU, Key Usage và các thuộc tính liên quan trước khi ký CSR. Phạm vi là an toàn thông tin nói chung, độc lập với ngôn ngữ lập trình, hệ điều hành và nền tảng triển khai.

Sau bài học, bạn có thể:

- Giải thích vai trò của SAN, EKU và Key Usage trong chứng chỉ.
- Xác minh từng định danh SAN theo loại chủ thể và bằng chứng quyền kiểm soát.
- Chọn EKU và Key Usage phù hợp với mục đích đã được phê duyệt.
- Phân biệt phần mở rộng được yêu cầu trong CSR với phần mở rộng CA thực sự cấp.
- Xác định điều kiện chấp nhận, từ chối hoặc yêu cầu sửa CSR trước khi ký.
- Lưu bằng chứng về việc kiểm tra chính sách và nội dung chứng chỉ được phát hành.

## 1. CSR là yêu cầu, không phải chính sách cấp phát

CSR thường chứa khóa công khai, thông tin chủ thể và có thể chứa các phần mở rộng được đề nghị. Người yêu cầu ký CSR bằng khóa riêng tương ứng. CA xác minh chữ ký CSR để kiểm tra tính toàn vẹn của yêu cầu và bằng chứng kiểm soát khóa tại thời điểm gửi.

Tuy nhiên, CSR không phải lệnh buộc CA phải phát hành đúng nội dung được yêu cầu. Những giá trị như tên DNS, địa chỉ IP, URI, EKU, Key Usage, thời hạn hoặc các phần mở rộng khác đều cần được đối chiếu với chính sách và bằng chứng độc lập.

Ví dụ, một CSR có thể đề nghị các định danh sau:

```text
Subject: CN=service.example.invalid
SAN:
  DNS: service.example.invalid
  DNS: admin.example.invalid
  URI: urn:example:service:billing
EKU requested:
  serverAuth
  clientAuth
```

Chữ ký CSR hợp lệ không chứng minh người yêu cầu có quyền đối với cả hai tên DNS, URI hoặc được phép dùng chứng chỉ cho cả xác thực máy chủ và máy khách. CA cần kiểm tra từng giá trị và quyết định nội dung chứng chỉ theo hồ sơ cấp phát.

Quy trình đúng cần tách ba câu hỏi:

1. **Khóa:** CSR có chữ ký hợp lệ và khóa công khai có đáp ứng yêu cầu mật mã không?
2. **Danh tính:** người yêu cầu có quyền đối với từng định danh được đề nghị trong SAN không?
3. **Mục đích:** loại chứng chỉ, EKU, Key Usage và thời hạn có phù hợp với chính sách đã phê duyệt không?

Chỉ khi cả ba nhóm kiểm tra đạt, CA mới có cơ sở phát hành chứng chỉ.

## 2. SAN xác định danh tính nào được chứng chỉ đại diện

Subject Alternative Name là phần mở rộng trong chứng chỉ dùng để biểu diễn một hoặc nhiều định danh của chủ thể. SAN có thể chứa nhiều loại tên, mỗi loại cần phương pháp xác minh phù hợp.

| Loại SAN | Ví dụ hình thức | Điều cần xác minh |
|---|---|---|
| `dNSName` | `api.example.invalid` | Quyền kiểm soát tên DNS hoặc quyền quản lý dịch vụ tương ứng |
| `iPAddress` | Địa chỉ IP cụ thể | Quyền quản lý hoặc phân bổ địa chỉ IP đó |
| `uniformResourceIdentifier` | URI định danh workload hoặc dịch vụ | Quyền sử dụng miền định danh và quy tắc đặt tên của tổ chức |
| `rfc822Name` | Địa chỉ email | Quyền kiểm soát địa chỉ hoặc tài khoản email theo chính sách |
| `otherName` | Định danh theo một namespace cụ thể | Quy tắc định danh và cơ chế xác minh tương ứng với namespace |

SAN có thể chứa nhiều định danh, nhưng mỗi định danh mở rộng phạm vi mà chứng chỉ có thể đại diện. Không được xem một SAN hợp lệ là bằng chứng rằng mọi SAN còn lại trong cùng CSR cũng hợp lệ.

### Xác minh DNS SAN

Với tên DNS, CA cần xác minh người yêu cầu có quyền kiểm soát tên đó hoặc được chủ sở hữu tên ủy quyền. Bằng chứng có thể đến từ một quy trình xác minh quyền kiểm soát tên miền, một hệ thống quản lý DNS được kiểm soát, hoặc một cơ chế ủy quyền đã được tổ chức chấp nhận.

Một số điểm cần kiểm tra:

- Tên được yêu cầu có đúng chính tả và thuộc phạm vi mà người yêu cầu quản lý không?
- Mỗi tên DNS có bằng chứng xác minh riêng hoặc được bao phủ rõ ràng bởi một bằng chứng hợp lệ không?
- Tên có vượt khỏi miền được phép, chẳng hạn yêu cầu tên của một tổ chức khác không?
- Nếu có wildcard, phạm vi wildcard có đúng chính sách và không rộng hơn nhu cầu không?
- Tên được yêu cầu có khớp với danh tính dịch vụ thực tế mà chứng chỉ sẽ đại diện không?

Wildcard thường chỉ đại diện cho một nhãn con theo quy tắc xác minh tên miền áp dụng; không được giả định một wildcard bao phủ mọi cấp tên hoặc mọi tên liên quan. Chính sách CA phải xác định rõ cách chấp nhận wildcard và các tên có rủi ro cao.

### Xác minh IP SAN

Địa chỉ IP trong SAN cần được xác minh dựa trên quyền quản lý hoặc phân bổ địa chỉ. Không nên chấp nhận một địa chỉ IP chỉ vì người yêu cầu có thể gửi CSR chứa địa chỉ đó. Với địa chỉ dùng chung, thay đổi hoặc được phân bổ động, cần xác định rõ chủ thể chịu trách nhiệm và phạm vi hiệu lực của bằng chứng.

### Xác minh URI SAN và định danh dịch vụ

URI SAN thường được dùng để đại diện cho một workload hoặc danh tính dịch vụ trong một miền quản trị. CA cần kiểm tra namespace, quy tắc đặt tên, quyền sở hữu và quan hệ giữa định danh với workload thực tế. Một URI có cấu trúc hợp lệ về cú pháp vẫn có thể không thuộc quyền của người yêu cầu.

### Xác minh email SAN và loại định danh khác

Với email SAN, cần xác minh quyền kiểm soát địa chỉ hoặc tài khoản theo chính sách. Với `otherName`, phải biết namespace và quy tắc xác minh tương ứng; không thể suy ra ý nghĩa hoặc quyền sở hữu chỉ từ chuỗi dữ liệu.

## 3. Subject và SAN phải nhất quán với mục đích

Subject có thể chứa tên phân biệt hoặc các thuộc tính nhận dạng khác. Trong nhiều trường hợp xác thực hiện đại, SAN là nơi chứa định danh được bên relying party kiểm tra, đặc biệt với tên máy chủ. CA cần xác định trường nào là nguồn định danh có thẩm quyền cho từng loại chứng chỉ.

Các nguyên tắc review:

- Không tự động sao chép mọi trường Subject từ CSR vào chứng chỉ.
- Không dùng Common Name (CN) thay cho việc xác minh SAN khi chính sách yêu cầu định danh trong SAN.
- Đảm bảo Subject/SAN phản ánh đúng chủ thể được phê duyệt.
- Không thêm tên phụ, alias hoặc định danh quản trị nếu chưa có căn cứ và thẩm quyền.
- Tránh phát hành một chứng chỉ có quá nhiều định danh không liên quan, vì điều đó làm tăng phạm vi ảnh hưởng nếu khóa bị lộ.

Nếu yêu cầu chứa nhiều tên thuộc các chủ sở hữu khác nhau, nên tách thành các yêu cầu hoặc chứng chỉ riêng trừ khi có quy trình ủy quyền rõ ràng cho tất cả định danh. Việc gom nhiều tên vào một chứng chỉ có thể làm phức tạp gia hạn, thu hồi và điều tra sự cố.

## 4. EKU giới hạn mục đích sử dụng chứng chỉ

Extended Key Usage xác định các mục đích mà chứng chỉ được dự kiến sử dụng. EKU thường được biểu diễn bằng một hoặc nhiều định danh đối tượng (OID). Bên relying party có thể từ chối chứng chỉ nếu mục đích của phiên không được EKU cho phép.

Một số mục đích EKU thường gặp:

| EKU | Ý nghĩa khái quát | Ví dụ ngữ cảnh |
|---|---|---|
| `serverAuth` | Xác thực máy chủ | Một đầu cuối chứng minh danh tính máy chủ trong giao thức phù hợp |
| `clientAuth` | Xác thực máy khách | Một người dùng, thiết bị hoặc dịch vụ xác thực với máy chủ |
| `codeSigning` | Ký mã hoặc phần mềm | Xác minh nguồn phát hành và tính toàn vẹn của phần mềm |
| `emailProtection` | Bảo vệ email | Ký hoặc mã hóa email theo cơ chế tương ứng |
| `timeStamping` | Dịch vụ đóng dấu thời gian | Ký phản hồi đóng dấu thời gian |
| `OCSPSigning` | Ký phản hồi OCSP | Xác thực phản hồi trạng thái chứng chỉ do responder phát hành |

Danh sách trên không phải danh sách đầy đủ. Tổ chức có thể có EKU riêng theo chính sách, nhưng cần định nghĩa rõ ý nghĩa và bên relying party phải biết cách xử lý.

### Chọn EKU theo công việc thực tế

CA không nên cấp mọi EKU chỉ để tránh lỗi tương thích. Cần xác định chứng chỉ được dùng trong vai trò nào và chỉ cấp mục đích cần thiết. Ví dụ:

- Một chứng chỉ chỉ đại diện cho máy chủ cung cấp dịch vụ thường chỉ cần mục đích xác thực máy chủ theo chính sách tương ứng.
- Một chứng chỉ dùng cho xác thực máy khách có thể cần `clientAuth`.
- Một workload dùng hai vai trò độc lập nên được xem xét tách chứng chỉ hoặc có hồ sơ cấp phát thể hiện rõ cả hai vai trò.
- Chứng chỉ ký mã, bảo vệ email hoặc ký phản hồi trạng thái không nên được cấp EKU TLS chỉ vì cùng dùng khóa công khai.

Nếu EKU không có mặt, cách diễn giải phụ thuộc quy tắc PKI và relying party. Trong X.509, việc không có EKU không đồng nghĩa với một danh sách mục đích rỗng; nó có thể được hiểu là không giới hạn mục đích ở cấp phần mở rộng. Vì vậy, nếu tổ chức muốn giới hạn mục đích, cần đặt EKU rõ ràng trong chứng chỉ và đảm bảo bên relying party thực thi chính sách đó.

## 5. Key Usage và EKU bổ sung cho nhau

Key Usage xác định các thao tác mật mã mà khóa trong chứng chỉ được phép thực hiện. EKU xác định mục đích hoặc ngữ cảnh sử dụng chứng chỉ. Hai phần mở rộng này có liên quan nhưng không thay thế nhau.

Một số giá trị Key Usage thường gặp:

| Key Usage | Ý nghĩa khái quát |
|---|---|
| `digitalSignature` | Khóa có thể được dùng để tạo chữ ký số |
| `contentCommitment` | Chữ ký nhằm hỗ trợ cam kết nội dung theo chính sách áp dụng |
| `keyEncipherment` | Khóa được dùng để mã hóa khóa khác trong các cơ chế phù hợp |
| `dataEncipherment` | Khóa được dùng để mã hóa dữ liệu trực tiếp; ít phổ biến trong nhiều thiết kế hiện đại |
| `keyAgreement` | Khóa được dùng trong thỏa thuận khóa |
| `keyCertSign` | Khóa được dùng để ký chứng chỉ CA |
| `cRLSign` | Khóa được dùng để ký danh sách thu hồi chứng chỉ |

Không phải mọi thuật toán hoặc giao thức đều sử dụng cùng một tập Key Usage. Ví dụ, một số phương thức bắt tay hiện đại dựa vào chữ ký số và cơ chế thỏa thuận khóa tạm thời; không nên áp dụng máy móc yêu cầu `keyEncipherment` từ một mô hình cũ cho mọi chứng chỉ máy chủ. Hồ sơ cấp phát cần dựa trên thuật toán, giao thức và chính sách đang áp dụng.

### Ví dụ về sự kết hợp

| Vai trò chứng chỉ | EKU thường xem xét | Key Usage cần đánh giá |
|---|---|---|
| Máy chủ xác thực trong phiên | `serverAuth` | Thường cần `digitalSignature` cho cơ chế ký bắt tay; các bit khác phụ thuộc giao thức và thuật toán |
| Máy khách xác thực trong phiên | `clientAuth` | Thường cần `digitalSignature` cho cơ chế chứng minh khóa |
| CA phát hành chứng chỉ | `keyCertSign` thuộc Key Usage; EKU CA được cân nhắc theo chính sách | `keyCertSign`, và `cRLSign` nếu CA ký CRL |
| Chứng chỉ ký mã | `codeSigning` | Thường cần `digitalSignature` |
| Chứng chỉ đóng dấu thời gian | `timeStamping` | Thường cần `digitalSignature` |

Đây là hướng dẫn khái quát, không phải mẫu cấu hình phổ quát. CA phải kiểm tra yêu cầu của giao thức, loại khóa và hồ sơ chứng chỉ cụ thể. Một chứng chỉ có EKU đúng nhưng Key Usage không cho phép thao tác cần thiết vẫn có thể không sử dụng được; ngược lại, Key Usage cho phép ký không có nghĩa chứng chỉ được phép dùng cho mọi mục đích.

## 6. Kiểm tra các phần mở rộng khác trước khi ký

Ngoài SAN, EKU và Key Usage, CA cần rà soát các phần mở rộng ảnh hưởng đến vai trò và giới hạn chứng chỉ.

| Phần mở rộng | Câu hỏi kiểm tra |
|---|---|
| Basic Constraints | Chứng chỉ có phải CA không? Nếu không, `CA=TRUE` có bị yêu cầu trái chính sách không? Nếu là CA, path length và phạm vi phát hành có hợp lệ không? |
| Name Constraints | CA trung gian có bị giới hạn miền tên được phép cấp không? Các SAN có nằm trong phạm vi đó không? |
| Certificate Policies | Chính sách/OID nào được gắn và có phù hợp loại chứng chỉ không? |
| Authority Information Access (AIA) | Thông tin issuer hoặc dịch vụ trạng thái có được thiết lập theo chính sách không? |
| CRL Distribution Points | Địa chỉ hoặc thông tin phân phối trạng thái có phù hợp không? |
| Subject Key Identifier / Authority Key Identifier | Các định danh khóa có nhất quán với chuỗi phát hành không? |
| Thời hạn hiệu lực | Thời hạn có vượt giới hạn hồ sơ hoặc chính sách CA không? |

Đặc biệt, CA không được cho phép CSR của chủ thể tự biến chứng chỉ đầu cuối thành CA bằng cách yêu cầu `Basic Constraints: CA=TRUE` hoặc `keyCertSign`. Chỉ hồ sơ CA được phê duyệt mới có quyền nhận các thuộc tính CA và chỉ CA operator có thẩm quyền mới được phát hành theo quy trình tương ứng.

## 7. Hồ sơ chứng chỉ và chính sách cấp phát

Một hồ sơ chứng chỉ (certificate profile) là tập hợp quy tắc xác định chứng chỉ được cấp cho một vai trò cụ thể. Hồ sơ giúp CA phát hành nhất quán và giúp bên relying party biết cách kiểm tra.

Một hồ sơ nên quy định tối thiểu:

- Loại chủ thể và mục đích chứng chỉ.
- Định dạng Subject và loại SAN được phép.
- Cách xác minh quyền đối với từng loại định danh.
- EKU và Key Usage được phép.
- Các phần mở rộng bắt buộc, tùy chọn và bị cấm.
- Thuật toán, kích thước khóa hoặc tham số mật mã tối thiểu.
- Thời hạn tối đa và quy tắc gia hạn.
- Yêu cầu phê duyệt và bằng chứng phải lưu.
- Cách xử lý lỗi, ngoại lệ và thu hồi.

Hồ sơ phải được quản lý phiên bản. Khi chính sách thay đổi, cần đánh giá ảnh hưởng đến chứng chỉ đang lưu hành, bên relying party và quy trình gia hạn. Không nên thay đổi âm thầm một hồ sơ đang dùng nếu thay đổi đó có thể làm chứng chỉ cũ không còn được chấp nhận.

## 8. Quy trình rà soát CSR trước khi ký

Quy trình dưới đây là chuỗi kiểm tra khái quát. Tổ chức có thể tự động hóa các bước, nhưng quyết định và bằng chứng phải truy vết được.

1. **Nhận diện yêu cầu:** ghi mã yêu cầu, người gửi, chủ thể, loại chứng chỉ và mục đích.
2. **Kiểm tra chữ ký CSR:** xác minh chữ ký CSR và xác nhận khóa công khai được gắn với yêu cầu.
3. **Đánh giá khóa:** kiểm tra thuật toán, tham số và mức an toàn theo chính sách hiện hành.
4. **Xác minh danh tính:** kiểm tra quyền đối với Subject và từng giá trị SAN; ghi nguồn bằng chứng và thời điểm.
5. **Chọn hồ sơ chứng chỉ:** xác định profile đúng với người dùng, thiết bị, máy chủ, dịch vụ hoặc vai trò khác.
6. **Đối chiếu EKU/Key Usage:** xác định các mục đích và thao tác mật mã được phép; loại bỏ yêu cầu vượt phạm vi.
7. **Rà soát phần mở rộng:** kiểm tra Basic Constraints, Name Constraints, Certificate Policies và các thuộc tính liên quan.
8. **Phê duyệt:** chuyển các thuộc tính đã xác minh và hồ sơ bằng chứng đến người có thẩm quyền; yêu cầu sửa hoặc từ chối nếu có sai lệch.
9. **Tạo nội dung chứng chỉ:** CA tạo chứng chỉ theo profile và quyết định đã duyệt, không sao chép mù quáng phần mở rộng từ CSR.
10. **Kiểm tra trước phát hành:** xác minh nội dung chứng chỉ dự kiến đúng với quyết định, sau đó mới ký bằng khóa CA.
11. **Lưu bằng chứng:** ghi dấu vân tay chứng chỉ, số sê-ri, profile, quyết định, kết quả kiểm tra và người thực hiện.

### Minh họa quyết định cho từng SAN

Giả sử một yêu cầu đề nghị ba SAN:

| SAN đề nghị | Kết quả xác minh | Quyết định |
|---|---|---|
| `api.example.invalid` | Người yêu cầu chứng minh được quyền quản lý tên | Có thể đưa vào chứng chỉ theo profile |
| `admin.other.invalid` | Không có bằng chứng quyền kiểm soát hoặc ủy quyền | Loại bỏ hoặc từ chối yêu cầu; không đưa vào chứng chỉ |
| `urn:org:service:billing` | Chủ sở hữu dịch vụ xác nhận định danh theo namespace nội bộ | Chỉ đưa vào nếu profile cho phép URI SAN và phê duyệt bao phủ định danh này |

Không nên tự động loại bỏ một SAN không hợp lệ rồi phát hành phần còn lại nếu chính sách yêu cầu toàn bộ yêu cầu phải được phê duyệt như một đơn vị. Quy trình phải xác định rõ trường hợp nào được sửa một phần và trường hợp nào cần người yêu cầu gửi lại hoặc phê duyệt lại.

## 9. Khi nào cần từ chối hoặc yêu cầu sửa CSR?

CA nên từ chối hoặc tạm dừng xử lý khi có một trong các tình huống sau:

- Chữ ký CSR không hợp lệ hoặc không chứng minh được quyền kiểm soát khóa.
- Khóa công khai hoặc thuật toán không đáp ứng chính sách mật mã.
- Người yêu cầu không chứng minh được quyền đối với một hoặc nhiều SAN.
- SAN không đúng cú pháp, không thuộc namespace được phép hoặc vượt phạm vi ủy quyền.
- EKU đề nghị không phù hợp với mục đích đã phê duyệt.
- Key Usage không tương thích với loại khóa, giao thức hoặc profile.
- CSR yêu cầu thuộc tính CA, Name Constraints hoặc quyền ký chứng chỉ không được phê duyệt.
- Thời hạn, Subject hoặc phần mở rộng khác vượt giới hạn chính sách.
- Bằng chứng danh tính mâu thuẫn, đã hết hạn hoặc không thể xác minh.
- Người phê duyệt không có thẩm quyền hoặc thiếu phê duyệt bắt buộc.

Khi từ chối, nên ghi rõ lý do và phần cần sửa mà không tiết lộ thông tin nhạy cảm. Nếu chỉ một thuộc tính sai, CA vẫn phải tuân thủ quy trình sửa đổi và phê duyệt; không được tự ý thay nội dung quan trọng rồi ký mà không có căn cứ.

## 10. Kiểm tra chứng chỉ sau khi tạo và trước khi phát hành

Sau khi tạo nội dung chứng chỉ nhưng trước khi ký, CA cần đối chiếu lại bản dự kiến với yêu cầu đã được duyệt. Đây là lớp kiểm soát giúp phát hiện lỗi biến đổi dữ liệu, cấu hình profile hoặc thao tác vận hành.

Checklist trước ký:

- [ ] Khóa công khai trong chứng chỉ đúng với khóa đã được kiểm tra trong CSR.
- [ ] Subject và mọi SAN đúng với danh tính đã xác minh và được phê duyệt.
- [ ] Không có SAN ngoài phạm vi hoặc định danh không có bằng chứng.
- [ ] EKU phản ánh đúng mục đích được duyệt.
- [ ] Key Usage tương thích với loại khóa và hoạt động dự kiến.
- [ ] Basic Constraints và các giới hạn CA đúng vai trò.
- [ ] Thời hạn không vượt profile hoặc chính sách.
- [ ] Certificate Policies và các phần mở rộng khác đúng cấu hình đã phê duyệt.
- [ ] Issuer và đường dẫn phát hành thuộc miền tin cậy dự kiến.
- [ ] Hồ sơ quyết định và bằng chứng kiểm tra đã được liên kết với yêu cầu.

Sau khi ký, cần kiểm tra lại chứng chỉ đã phát hành: chữ ký CA hợp lệ, nội dung không thay đổi so với bản đã duyệt, số sê-ri và dấu vân tay được lưu, và chứng chỉ có thể được xác minh theo chính sách dự kiến.

## 11. Lưu bằng chứng và quản lý thay đổi

Hồ sơ cấp phát nên lưu những thông tin đủ để tái dựng quyết định:

- Mã yêu cầu và danh tính người gửi.
- CSR hoặc tham chiếu an toàn đến CSR; không lưu khóa riêng.
- Khóa công khai hoặc dấu vân tay khóa công khai được sử dụng.
- Từng SAN, loại định danh, nguồn bằng chứng và kết quả xác minh.
- Certificate profile và phiên bản chính sách được áp dụng.
- EKU, Key Usage, thời hạn và các phần mở rộng đã duyệt.
- Người xác minh, người phê duyệt, người phát hành và thời điểm thực hiện.
- Chứng chỉ được phát hành, CA/issuer, số sê-ri, dấu vân tay và kết quả kiểm tra sau ký.
- Lý do từ chối, sửa đổi, ngoại lệ hoặc phát hành lại nếu có.

Hồ sơ phải được bảo vệ khỏi sửa đổi trái phép và giới hạn truy cập theo vai trò. Không ghi khóa riêng, mật khẩu hoặc bí mật phiên vào nhật ký. Khi thay đổi SAN, EKU hoặc Key Usage, cần đánh giá xem thay đổi có làm thay đổi danh tính hoặc mục đích sử dụng hay không; nếu có, thường phải thực hiện yêu cầu và phê duyệt lại.

## 12. Gia hạn và thu hồi liên quan đến SAN/EKU

Gia hạn không nên chỉ là kéo dài ngày hết hạn. Trước khi cấp chứng chỉ mới, cần xác minh danh tính và quyền đối với SAN còn hiệu lực, mục đích sử dụng còn phù hợp và profile hiện tại vẫn cho phép EKU/Key Usage đã đề nghị.

Các trường hợp cần đánh giá lại:

- Tên DNS đã chuyển chủ sở hữu hoặc không còn thuộc quyền quản lý của chủ thể.
- Địa chỉ IP đã được phân bổ cho tổ chức hoặc tài sản khác.
- Dịch vụ thay đổi vai trò, chẳng hạn từ chỉ cung cấp dịch vụ sang yêu cầu xác thực máy khách.
- Chứng chỉ cũ có EKU hoặc Key Usage rộng hơn chính sách mới.
- Khóa riêng bị nghi ngờ lộ hoặc chủ thể không còn được phép sử dụng chứng chỉ.

Khi chứng chỉ được cấp sai SAN hoặc có quyền sử dụng vượt quá chính sách, cần đánh giá thu hồi và phát hành lại. Chỉ sửa cấu hình ở phía dịch vụ mà không xử lý chứng chỉ sai có thể để lại rủi ro cho những bên relying party khác vẫn tin chứng chỉ đó.

## 13. Tình huống tự đánh giá

**Tình huống 1: CSR có chữ ký hợp lệ và đề nghị hai tên DNS, nhưng người yêu cầu chỉ chứng minh được quyền kiểm soát một tên.** Có thể cấp cả hai tên không?

Không. Chữ ký CSR chỉ chứng minh quyền sử dụng khóa tương ứng; mỗi SAN phải có bằng chứng quyền kiểm soát hoặc ủy quyền. Tên chưa được xác minh phải bị loại khỏi nội dung phát hành hoặc yêu cầu phải được gửi lại theo quy trình.

**Tình huống 2: Một chứng chỉ máy chủ chỉ cần xác thực máy chủ nhưng CSR đề nghị cả `serverAuth` và `clientAuth`.** CA có nên tự động cấp cả hai không?

Không. CA phải chọn EKU theo mục đích đã được phê duyệt. Chỉ cấp thêm `clientAuth` khi nhu cầu, danh tính và chính sách đã được xác minh và chấp thuận.

**Tình huống 3: CSR yêu cầu `Basic Constraints: CA=TRUE` và `keyCertSign` cho một dịch vụ đầu cuối.** Có nên giữ nguyên phần mở rộng đó không?

Không. Đây là quyền của CA, không phải quyền mà một chủ thể đầu cuối có thể tự yêu cầu. CA phải phát hành theo profile đầu cuối và từ chối thuộc tính CA không được phép.

**Tình huống 4: Một chứng chỉ có EKU `serverAuth` nhưng Key Usage không cho phép thao tác chữ ký cần thiết của giao thức.** Chứng chỉ có chắc chắn hoạt động đúng không?

Không. EKU và Key Usage phải tương thích với nhau, loại khóa và giao thức. Chứng chỉ cần được tạo theo profile đúng thay vì chỉ kiểm tra một trong hai phần mở rộng.

**Tình huống 5: Chứng chỉ sắp gia hạn nhưng một SAN không còn thuộc quyền của chủ thể.** Có thể gia hạn y nguyên không?

Không. Cần xác minh lại từng SAN và phát hành chứng chỉ mới chỉ với các định danh vẫn được phép. Nếu chứng chỉ cũ không còn an toàn, cần đánh giá thu hồi.

## 14. Kết luận

Trước khi ký CSR, CA phải xác minh danh tính và quyền đối với từng SAN, chọn EKU và Key Usage theo mục đích được phê duyệt, đồng thời kiểm tra các giới hạn và phần mở rộng khác của profile. Chữ ký CSR hợp lệ chỉ là bằng chứng kiểm soát khóa tại bước yêu cầu; nó không trao quyền đối với tên định danh và không quyết định chính sách sử dụng chứng chỉ.

Quy trình an toàn cần kiểm tra độc lập yêu cầu, tạo chứng chỉ từ hồ sơ đã duyệt thay vì sao chép mù quáng các phần mở rộng trong CSR, kiểm tra nội dung trước và sau khi ký, rồi lưu bằng chứng có thể kiểm toán. Làm rõ SAN xác nhận danh tính nào và EKU/Key Usage cho phép hoạt động nào giúp giới hạn chứng chỉ đúng mục đích và giảm nguy cơ cấp phát vượt quyền.
