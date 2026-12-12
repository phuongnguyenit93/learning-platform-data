# Điểm quyết định từ chối khi chứng chỉ sai EKU hoặc Key Usage

Một chứng chỉ có thể có chữ ký CA hợp lệ, còn thời hạn và xây dựng được chuỗi tin cậy nhưng vẫn không được phép dùng cho thao tác đang yêu cầu. Hai phần mở rộng thường quyết định trường hợp này là **Key Usage (KU)** và **Extended Key Usage (EKU)**. KU giới hạn loại thao tác mật mã mà khóa được phép thực hiện; EKU giới hạn mục đích hoặc vai trò mà chứng chỉ được phát hành để sử dụng.

Nếu chứng chỉ không đáp ứng mục đích sử dụng, bên xác minh phải từ chối chứng chỉ cho mục đích đó. Không được bỏ qua sai lệch KU/EKU chỉ vì chữ ký chứng chỉ hợp lệ hoặc kết nối có thể thiết lập về mặt kỹ thuật. Nội dung này trình bày cách đánh giá ở mức PKI và bảo mật chung, độc lập với ngôn ngữ lập trình hay nền tảng triển khai.

## 1. Xác định đúng điểm kiểm tra trong quy trình xác minh

Xác minh chứng chỉ không phải một phép kiểm tra chữ ký duy nhất. Một quyết định chấp nhận thường cần kết hợp nhiều điều kiện:

1. Phân tích chứng chỉ và kiểm tra cấu trúc, phần mở rộng.
2. Xây dựng đường dẫn chứng chỉ tới trust anchor được cấu hình.
3. Xác minh chữ ký, thời hạn, điều kiện CA, ràng buộc đường dẫn và trạng thái thu hồi theo chính sách.
4. Xác minh danh tính chủ thể, chẳng hạn tên máy chủ hoặc danh tính thiết bị được mong đợi.
5. Kiểm tra chứng chỉ có phù hợp với mục đích đang yêu cầu hay không, bao gồm KU và EKU khi các phần mở rộng này hiện diện hoặc được chính sách yêu cầu.
6. Chỉ chấp nhận chứng chỉ nếu tất cả điều kiện bắt buộc đều đạt.

Việc kiểm tra KU/EKU có thể nằm trong thư viện xác minh đường dẫn, hồ sơ chứng chỉ hoặc bước kiểm tra mục đích của ứng dụng. Thứ tự thực thi cụ thể có thể khác nhau. Điều quan trọng là quyết định cuối cùng phải bao gồm việc kiểm tra đúng mục đích sử dụng, trước khi hệ thống dựa vào chứng chỉ để xác thực hoặc cấp quyền.

**Đường dẫn tin cậy hợp lệ không đồng nghĩa với mục đích sử dụng hợp lệ.** Ví dụ, chứng chỉ do CA đáng tin cậy phát hành nhưng chỉ dành cho xác thực máy khách không thể mặc nhiên được dùng để xác thực máy chủ.

## 2. Key Usage kiểm tra loại thao tác của khóa

Key Usage là phần mở rộng X.509 chứa các bit mô tả loại thao tác mật mã mà khóa công khai trong chứng chỉ được phép phục vụ. Khi KU hiện diện, bên xác minh phải đối chiếu thao tác cần thực hiện với các bit được đặt.

| Bit KU | Ý nghĩa chính | Ví dụ về thao tác |
| --- | --- | --- |
| `digitalSignature` | Xác minh chữ ký số trong các trường hợp chữ ký thông thường | Xác thực bằng chữ ký trong quá trình bắt tay hoặc ký thông điệp |
| `contentCommitment` (`nonRepudiation`) | Mục đích gắn với cam kết nội dung | Ký tài liệu theo quy trình cần lưu bằng chứng |
| `keyEncipherment` | Mã hóa hoặc chuyên chở một khóa mật mã khác | Cơ chế chuyên chở khóa RSA trong một số cấu hình cũ |
| `dataEncipherment` | Mã hóa trực tiếp dữ liệu bằng khóa | Trường hợp sử dụng khóa công khai để mã hóa dữ liệu trực tiếp |
| `keyAgreement` | Thỏa thuận khóa | Cơ chế thỏa thuận khóa phiên |
| `keyCertSign` | Xác minh chữ ký trên chứng chỉ cấp dưới | Khóa của CA phát hành chứng chỉ |
| `cRLSign` | Xác minh chữ ký trên CRL | Khóa của bên phát hành danh sách thu hồi |
| `encipherOnly`, `decipherOnly` | Giới hạn hướng sử dụng trong cơ chế thỏa thuận khóa | Chỉ có ý nghĩa khi `keyAgreement` cũng được đặt |

KU không mô tả danh tính của chủ thể hoặc vai trò ứng dụng. Ví dụ, `digitalSignature` cho biết khóa được phép dùng cho thao tác chữ ký theo phạm vi của bit này, nhưng không tự cho biết chứng chỉ được phát hành để xác thực máy chủ, xác thực máy khách hay ký mã. Mục đích đó cần được xem xét qua EKU và chính sách tương ứng.

### Khi nào KU khiến chứng chỉ bị từ chối?

Chứng chỉ không phù hợp nếu thao tác mật mã bắt buộc không được KU cho phép. Ví dụ:

- Một giao thức cần dùng khóa để ký dữ liệu bắt tay, nhưng KU hiện diện và chỉ có `keyEncipherment`, không có `digitalSignature`.
- Một cấu hình cần cơ chế thỏa thuận khóa, nhưng KU hiện diện mà không có `keyAgreement`.
- Một chứng chỉ CA được dùng để xác minh chữ ký chứng chỉ cấp dưới, nhưng KU hiện diện và không có `keyCertSign`.
- Một bên phát hành CRL bằng khóa của CA, nhưng KU hiện diện và không có `cRLSign` cho thao tác đó.

Không được chọn bit KU theo tên thuật toán một cách máy móc. Cần xác định thao tác thực tế của giao thức hoặc quy trình. Chẳng hạn, `keyEncipherment` không phải yêu cầu chung cho mọi chứng chỉ RSA; nó chỉ phù hợp khi cơ chế đang dùng thực sự chuyên chở khóa theo cách tương ứng.

## 3. Extended Key Usage kiểm tra mục đích của chứng chỉ

Extended Key Usage là phần mở rộng chứa một hoặc nhiều Object Identifier (OID), biểu thị các mục đích sử dụng của chứng chỉ. Khi EKU hiện diện, chứng chỉ được giới hạn theo các mục đích được liệt kê, cùng với chính sách của hồ sơ và ứng dụng.

| Mục đích | Tên thường dùng | OID |
| --- | --- | --- |
| Xác thực máy chủ TLS | `serverAuth` | `1.3.6.1.5.5.7.3.1` |
| Xác thực máy khách TLS | `clientAuth` | `1.3.6.1.5.5.7.3.2` |
| Ký mã | `codeSigning` | `1.3.6.1.5.5.7.3.3` |
| Bảo vệ thư điện tử | `emailProtection` | `1.3.6.1.5.5.7.3.4` |
| Đóng dấu thời gian | `timeStamping` | `1.3.6.1.5.5.7.3.8` |
| Ký phản hồi OCSP | `OCSPSigning` | `1.3.6.1.5.5.7.3.9` |
| Mọi mục đích EKU | `anyExtendedKeyUsage` | `2.5.29.37.0` |

Ví dụ, nếu ứng dụng cần xác thực máy chủ và chứng chỉ có EKU nhưng chỉ liệt kê `clientAuth`, chứng chỉ không phù hợp với vai trò máy chủ đó. Tương tự, chứng chỉ chỉ có `serverAuth` không tự động phù hợp cho vai trò máy khách khi chính sách yêu cầu `clientAuth`.

`anyExtendedKeyUsage` không nên được hiểu là lệnh buộc mọi ứng dụng phải chấp nhận chứng chỉ cho mọi mục đích. Hồ sơ chứng chỉ, chính sách của bên dựa vào chứng chỉ hoặc quy tắc ứng dụng vẫn có thể giới hạn việc sử dụng.

## 4. Khi cả KU và EKU cùng hiện diện

Nếu cả hai phần mở rộng đều hiện diện, chúng phải cùng cho phép mục đích đang yêu cầu. Có thể hiểu quyết định theo hai lớp:

- EKU trả lời: chứng chỉ có được phát hành cho vai trò hoặc mục đích này không?
- KU trả lời: khóa có được phép thực hiện thao tác mật mã mà vai trò này cần không?

Một chứng chỉ chỉ phù hợp khi cả hai câu trả lời đều đáp ứng yêu cầu và các điều kiện xác minh khác cũng đạt.

| Mục đích yêu cầu | EKU | KU | Kết quả đánh giá |
| --- | --- | --- | --- |
| Xác thực máy chủ bằng chữ ký | Có `serverAuth` | Có `digitalSignature` | Phù hợp về KU/EKU nếu các điều kiện khác đạt |
| Xác thực máy chủ | Chỉ có `clientAuth` | Có `digitalSignature` | Từ chối: EKU sai vai trò |
| Xác thực máy khách bằng chữ ký | Có `clientAuth` | Chỉ có `keyEncipherment` | Từ chối: KU không cho phép thao tác chữ ký cần thiết |
| Ký mã | Có `codeSigning` | Không có bit KU cần cho thao tác chữ ký | Từ chối: KU không phù hợp |
| Chuyên chở khóa theo cơ chế yêu cầu | Có EKU phù hợp với vai trò | Không có `keyEncipherment` | Từ chối: KU không cho phép chuyên chở khóa |
| Xác thực máy chủ | Có `serverAuth` | Không có `digitalSignature`, nhưng giao thức thực tế không yêu cầu chữ ký bằng khóa chứng chỉ | Cần đánh giá theo thao tác và hồ sơ cụ thể; không tự động suy ra chỉ từ ví dụ |

Hàng cuối nhấn mạnh rằng KU phải được đối chiếu với thao tác thực tế, không phải một danh sách bit cố định cho mọi giao thức. Hồ sơ chứng chỉ có thể quy định chặt hơn và yêu cầu một tổ hợp cụ thể.

## 5. Phần mở rộng vắng mặt khác với phần mở rộng sai

Một điểm quyết định quan trọng là phân biệt phần mở rộng không có trong chứng chỉ với phần mở rộng có mặt nhưng không cho phép mục đích cần dùng.

### KU hoặc EKU không xuất hiện

Nếu một phần mở rộng vắng mặt, chứng chỉ không mang giới hạn từ chính phần mở rộng đó. Điều này không tự động có nghĩa chứng chỉ được phép dùng cho mọi mục đích. Hồ sơ chứng chỉ hoặc chính sách của ứng dụng có thể yêu cầu KU/EKU phải hiện diện; nếu thiếu thì chứng chỉ bị từ chối theo chính sách.

Ví dụ, một hồ sơ nội bộ có thể yêu cầu mọi chứng chỉ máy chủ phải có EKU `serverAuth`. Nếu EKU vắng mặt, hệ thống từ chối vì chứng chỉ không đáp ứng hồ sơ, dù không có OID EKU sai nào được liệt kê.

### Phần mở rộng có mặt nhưng thiếu bit hoặc OID cần thiết

Nếu KU hiện diện nhưng không có bit cần thiết, hoặc EKU hiện diện nhưng không liệt kê mục đích cần dùng, chứng chỉ không phù hợp cho mục đích đó. Không được coi trường hợp này giống như phần mở rộng vắng mặt.

### Phần mở rộng critical

Nếu phần mở rộng được đánh dấu critical, bên xác minh phải hiểu và xử lý nó. Nếu không hỗ trợ hoặc không thể xử lý phần mở rộng critical, chứng chỉ phải bị từ chối. Tính critical không làm thay đổi ý nghĩa của bit KU hoặc OID EKU; nó quy định cách bên xác minh xử lý phần mở rộng.

Theo hồ sơ X.509 phổ biến của RFC 5280, Key Usage thường được đánh dấu critical và Extended Key Usage thường được đánh dấu non-critical. Tuy vậy, bên xác minh vẫn cần kiểm tra EKU nếu mục đích ứng dụng phụ thuộc vào nó; việc EKU non-critical không có nghĩa được phép bỏ qua một EKU không phù hợp.

## 6. Phân biệt kiểm tra chứng chỉ đầu cuối và chứng chỉ CA

KU/EKU có thể xuất hiện ở các cấp khác nhau trong đường dẫn chứng chỉ. Cần đánh giá đúng vai trò của từng chứng chỉ.

**Với chứng chỉ đầu cuối (end-entity):** bên xác minh kiểm tra KU/EKU theo thao tác và mục đích ứng dụng. Chứng chỉ máy chủ, máy khách, ký mã hoặc đóng dấu thời gian có thể cần các mục đích khác nhau.

**Với chứng chỉ CA:** bên xác minh kiểm tra các điều kiện CA như `Basic Constraints` (`CA:TRUE`) và KU `keyCertSign` khi KU được áp dụng. Nếu CA dùng khóa để ký CRL, cần kiểm tra `cRLSign` theo chính sách. EKU trong chứng chỉ CA, nếu có, cũng có thể giới hạn mục đích sử dụng của các chứng chỉ trong đường dẫn theo quy tắc xử lý và hồ sơ áp dụng.

Một chứng chỉ đầu cuối có KU/EKU đúng không thể khắc phục một CA trung gian không đủ điều kiện phát hành. Ngược lại, một đường dẫn CA hợp lệ cũng không làm cho chứng chỉ đầu cuối sai EKU trở nên phù hợp.

## 7. Các ví dụ quyết định từ chối

### Ví dụ A: chứng chỉ máy chủ chỉ cho phép xác thực máy khách

Một dịch vụ nhận chứng chỉ máy chủ. Chuỗi chứng chỉ kết thúc ở CA tin cậy, chứng chỉ còn hạn và tên máy chủ khớp. Tuy nhiên, EKU của chứng chỉ chỉ chứa `clientAuth`.

Quyết định: từ chối chứng chỉ cho vai trò máy chủ vì EKU không cho phép `serverAuth`. Những kiểm tra khác đạt không thay thế được điều kiện mục đích sử dụng.

### Ví dụ B: chứng chỉ máy khách không cho phép thao tác chữ ký

Một hệ thống dùng xác thực máy khách bằng chữ ký. Chứng chỉ có EKU `clientAuth`, nhưng KU hiện diện chỉ có `keyEncipherment`.

Quyết định: từ chối nếu giao thức cần khóa chứng chỉ ký dữ liệu xác thực, vì KU không cho phép `digitalSignature`. Nếu một giao thức khác thực hiện thao tác khác, cần đánh giá lại theo thao tác thực tế và hồ sơ tương ứng.

### Ví dụ C: chứng chỉ CA thiếu quyền ký chứng chỉ

Một chứng chỉ CA trung gian có `Basic Constraints` là `CA:TRUE`, nhưng KU hiện diện không có `keyCertSign`. Đường dẫn cần dùng CA này để xác minh chữ ký trên chứng chỉ đầu cuối.

Quyết định: không sử dụng khóa của CA đó để xác minh chữ ký chứng chỉ cấp dưới. Chứng chỉ CA không đáp ứng ràng buộc Key Usage cho vai trò phát hành.

### Ví dụ D: EKU vắng mặt trong hồ sơ bắt buộc

Một chính sách cấp phát nội bộ quy định chứng chỉ máy chủ phải có EKU `serverAuth`. Chứng chỉ có KU phù hợp nhưng không có phần mở rộng EKU.

Quyết định: từ chối theo hồ sơ nội bộ vì thiếu thuộc tính bắt buộc. Đây là quyết định chính sách, không phải kết luận rằng mọi chứng chỉ X.509 không có EKU đều không hợp lệ.

### Ví dụ E: EKU đúng nhưng KU không tương thích với phương thức đang chọn

Chứng chỉ có EKU `serverAuth`, nhưng phương thức xác thực được thương lượng cần khóa thực hiện chữ ký trong quá trình bắt tay. KU hiện diện không có `digitalSignature`.

Quyết định: từ chối cho phương thức đó. Hệ thống không nên bỏ qua KU hoặc tự động chuyển sang một thao tác khác nếu phương thức thay thế không được cấu hình và chính sách cho phép.

## 8. Quy trình đánh giá và ra quyết định

Khi kiểm tra một chứng chỉ, có thể sử dụng quy trình sau:

1. **Xác định mục đích:** máy chủ, máy khách, ký mã, thư điện tử, CA, CRL hay mục đích khác.
2. **Xác định thao tác mật mã:** khóa cần ký, chuyên chở khóa, thỏa thuận khóa, ký chứng chỉ hay ký CRL?
3. **Đọc KU:** nếu hiện diện, xác nhận các bit cần thiết được đặt; kiểm tra các ràng buộc liên quan như `encipherOnly`/`decipherOnly`.
4. **Đọc EKU:** nếu hiện diện, xác nhận OID phù hợp với mục đích; áp dụng quy tắc cho `anyExtendedKeyUsage` theo chính sách, không coi đó là quyền vượt mọi giới hạn.
5. **Kiểm tra yêu cầu hiện diện:** nếu hồ sơ yêu cầu KU hoặc EKU mà chứng chỉ không có, từ chối theo chính sách.
6. **Kiểm tra tính critical:** không bỏ qua phần mở rộng critical mà bên xác minh không hiểu hoặc không xử lý được.
7. **Đánh giá đúng vai trò trong đường dẫn:** kiểm tra `keyCertSign` và điều kiện CA cho chứng chỉ CA; kiểm tra mục đích ứng dụng cho chứng chỉ đầu cuối.
8. **Kết hợp các kết quả:** chỉ chấp nhận khi KU, EKU, danh tính, chuỗi tin cậy, thời hạn, trạng thái thu hồi và các chính sách liên quan đều đạt.
9. **Ghi nhận lý do:** lưu loại kiểm tra thất bại và chứng chỉ liên quan để có thể kiểm toán, xử lý cấu hình hoặc cấp lại chứng chỉ.

Một kết quả từ chối hữu ích nên phân biệt rõ: sai EKU, thiếu bit KU, thiếu phần mở rộng bắt buộc, phần mở rộng critical không được hỗ trợ, hay vi phạm điều kiện CA. Thông báo chung chung như “chứng chỉ không hợp lệ” làm khó việc xác định nguyên nhân và có thể dẫn đến sửa sai thuộc tính.

## 9. Thiết kế chính sách để tránh chấp nhận nhầm

Tổ chức nên định nghĩa hồ sơ chứng chỉ theo từng vai trò, thay vì dựa vào một chứng chỉ dùng cho mọi mục đích. Hồ sơ cần quy định:

- EKU bắt buộc cho từng vai trò.
- KU cần thiết theo các thao tác mật mã được phép.
- Phần mở rộng nào bắt buộc phải hiện diện và tính critical tương ứng.
- Các thuật toán, độ dài khóa và tham số được chấp nhận.
- Cách xử lý `anyExtendedKeyUsage` và chứng chỉ không có EKU.
- Yêu cầu riêng cho CA, chứng chỉ đầu cuối, CRL và dịch vụ trạng thái chứng chỉ.
- Cách xử lý khi chứng chỉ sai mục đích: từ chối, cảnh báo, cấp lại hay chuyển sang chứng chỉ đúng hồ sơ.

Không nên sửa cấu hình xác minh bằng cách bỏ qua KU/EKU để làm một kết nối lỗi hoạt động trở lại. Cần xác định chứng chỉ được cấp sai, hồ sơ không đúng, hoặc ứng dụng yêu cầu sai mục đích. Nếu chứng chỉ cần một vai trò khác, hãy cấp hoặc cấu hình chứng chỉ đúng theo quy trình tin cậy.

## 10. Trường hợp kiểm thử nên có

| Trường hợp | Kết quả cần xác nhận |
| --- | --- |
| EKU có đúng OID cho mục đích yêu cầu | Có thể tiếp tục kiểm tra các điều kiện khác |
| EKU hiện diện nhưng chỉ chứa mục đích khác | Từ chối cho mục đích đang yêu cầu |
| EKU vắng mặt và chính sách yêu cầu EKU cụ thể | Từ chối theo hồ sơ |
| EKU vắng mặt và chính sách không yêu cầu EKU | Đánh giá tiếp theo hồ sơ, KU và các điều kiện khác; không tự suy ra quyền không giới hạn |
| EKU có `anyExtendedKeyUsage` | Áp dụng đúng chính sách ứng dụng; không mặc định chấp nhận mọi mục đích |
| KU hiện diện và có bit cần cho thao tác | Có thể tiếp tục kiểm tra các điều kiện khác |
| KU hiện diện nhưng thiếu bit cần thiết | Từ chối thao tác đó |
| KU vắng mặt nhưng hồ sơ bắt buộc KU | Từ chối theo hồ sơ |
| KU có `encipherOnly` hoặc `decipherOnly` nhưng không có `keyAgreement` | Từ chối chứng chỉ không tuân thủ quy tắc phần mở rộng |
| Chứng chỉ CA thiếu `keyCertSign` khi cần xác minh chứng chỉ cấp dưới | Từ chối sử dụng CA cho vai trò đó |
| Phần mở rộng critical không được bên xác minh hỗ trợ | Từ chối chứng chỉ |
| EKU đúng nhưng danh tính hoặc chuỗi tin cậy sai | Vẫn từ chối; KU/EKU không thay thế các kiểm tra khác |
| KU và EKU đều đúng nhưng chứng chỉ đã bị thu hồi | Từ chối theo chính sách thu hồi |

Nên kiểm thử riêng từng điều kiện để xác định đúng điểm từ chối. Ví dụ, giữ nguyên chuỗi tin cậy và thời hạn rồi thay đổi EKU; sau đó giữ EKU và thay đổi KU. Các trường hợp thiếu phần mở rộng cũng cần được kiểm tra riêng với chính sách yêu cầu hiện diện, vì thiếu trường và trường có giá trị không phù hợp là hai tình huống khác nhau.

## Ghi nhớ

- **Key Usage** giới hạn loại thao tác mật mã mà khóa được phép thực hiện.
- **Extended Key Usage** giới hạn mục đích hoặc vai trò của chứng chỉ bằng OID.
- Khi cả KU và EKU hiện diện, cả hai phải phù hợp với thao tác và mục đích đang yêu cầu.
- Chữ ký CA hợp lệ và chuỗi tin cậy đúng không bù được KU/EKU sai.
- Phần mở rộng vắng mặt phải được đánh giá theo hồ sơ và chính sách; không tự động có nghĩa là cho phép mọi mục đích.
- Chứng chỉ CA và chứng chỉ đầu cuối có các kiểm tra mục đích khác nhau; cần đánh giá đúng vai trò trong đường dẫn.
- Khi từ chối, hãy ghi nhận chính xác lỗi KU, EKU, phần mở rộng bắt buộc hoặc điều kiện CA để xử lý đúng nguyên nhân.
