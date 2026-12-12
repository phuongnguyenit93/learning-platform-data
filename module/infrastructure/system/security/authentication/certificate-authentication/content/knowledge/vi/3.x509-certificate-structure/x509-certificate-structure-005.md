# Key Usage và Extended Key Usage

Trong chứng chỉ số X.509, một khóa công khai có thể tham gia nhiều hoạt động mật mã, nhưng không phải hoạt động nào cũng phù hợp với mọi chứng chỉ. Hai phần mở rộng **Key Usage (KU)** và **Extended Key Usage (EKU)** mô tả những mục đích mà khóa được chứng nhận dự kiến sử dụng. Chúng giúp bên kiểm tra giới hạn cách dùng chứng chỉ theo vai trò và chính sách tin cậy.

Hai phần mở rộng trả lời hai câu hỏi liên quan nhưng khác nhau:

- **Key Usage:** khóa được phép thực hiện loại thao tác mật mã nào, chẳng hạn xác minh chữ ký, mã hóa khóa, thỏa thuận khóa hoặc ký chứng chỉ.
- **Extended Key Usage:** chứng chỉ được dự kiến dùng cho mục đích hoặc vai trò nào, chẳng hạn xác thực máy chủ, xác thực máy khách, ký mã hoặc bảo vệ thư điện tử.

Đây là các thuộc tính của chứng chỉ và chính sách sử dụng khóa, độc lập với ngôn ngữ lập trình hay nền tảng triển khai. Một chứng chỉ có chuỗi tin cậy hợp lệ vẫn có thể bị từ chối nếu KU hoặc EKU không cho phép mục đích đang yêu cầu.

## 1. Key Usage: giới hạn loại thao tác của khóa

Key Usage là phần mở rộng X.509 v3 chứa một tập bit. Mỗi bit biểu thị một cách sử dụng khóa công khai được chứng nhận. Khi phần mở rộng này hiện diện, bên kiểm tra phải đối chiếu thao tác đang thực hiện với các bit được đặt.

| Bit / tên chuẩn | Ý nghĩa | Ví dụ về mục đích |
| --- | --- | --- |
| `digitalSignature` | Dùng khóa cho mục đích xác minh chữ ký số, ngoài các trường hợp chữ ký chứng chỉ hoặc CRL được chỉ định riêng | Xác thực chữ ký trong giao thức, ký nội dung hoặc thông điệp |
| `nonRepudiation` (`contentCommitment`) | Dùng khóa cho mục đích gắn với cam kết nội dung hoặc bằng chứng chữ ký | Chữ ký tài liệu trong quy trình cần lưu bằng chứng về việc ký |
| `keyEncipherment` | Dùng khóa để mã hóa hoặc chuyên chở một khóa mật mã khác | Cơ chế chuyên chở khóa phiên bằng RSA trong các cấu hình cũ |
| `dataEncipherment` | Dùng khóa để mã hóa trực tiếp dữ liệu người dùng, không phải chỉ mã hóa khóa | Trường hợp mã hóa dữ liệu trực tiếp bằng khóa công khai, ít gặp trong hồ sơ chứng chỉ hiện đại |
| `keyAgreement` | Dùng khóa trong cơ chế thỏa thuận khóa | Thỏa thuận khóa phiên bằng các cơ chế như Diffie–Hellman hoặc ECDH |
| `keyCertSign` | Dùng khóa để xác minh chữ ký trên chứng chỉ | Khóa của CA phát hành chứng chỉ cho chủ thể khác |
| `cRLSign` | Dùng khóa để xác minh chữ ký trên danh sách thu hồi chứng chỉ (CRL) | Khóa của bên phát hành CRL |
| `encipherOnly` | Khi dùng cơ chế thỏa thuận khóa, giới hạn khóa vào vai trò mã hóa | Chỉ có ý nghĩa cùng `keyAgreement` |
| `decipherOnly` | Khi dùng cơ chế thỏa thuận khóa, giới hạn khóa vào vai trò giải mã | Chỉ có ý nghĩa cùng `keyAgreement` |

`nonRepudiation` là tên cũ của bit được gọi là `contentCommitment` trong cách diễn đạt hiện nay. Việc đặt bit này không tự động tạo ra giá trị pháp lý hoặc chứng minh rằng người ký không thể phủ nhận hành động; ý nghĩa đó còn phụ thuộc quy trình nhận dạng, bảo vệ khóa, lưu bằng chứng, thời điểm và quy định áp dụng.

`encipherOnly` và `decipherOnly` chỉ được sử dụng khi `keyAgreement` cũng được đặt. Chúng không phải lựa chọn độc lập cho mọi loại khóa. Các bit được đặt phải phù hợp với khả năng toán học của khóa, thuật toán và giao thức đang dùng.

### Ví dụ đọc Key Usage

Giả sử một chứng chỉ có KU như sau:

```text
Key Usage (critical):
  Digital Signature
```

Điều này cho biết khóa được giới hạn cho mục đích chữ ký số theo phần mở rộng KU. Không thể suy ra rằng khóa cũng được phép chuyên chở khóa bằng `keyEncipherment`, thỏa thuận khóa bằng `keyAgreement`, hay ký chứng chỉ CA bằng `keyCertSign`.

Một chứng chỉ CA thường cần `keyCertSign` để khóa của CA được dùng xác minh chữ ký trên chứng chỉ cấp dưới. Nếu CA cũng ký CRL, KU của nó thường có `cRLSign`. Việc một chứng chỉ có tên tổ chức phát hành hoặc nằm ở vị trí gốc trong chuỗi không thay thế yêu cầu kiểm tra các ràng buộc phù hợp.

## 2. Extended Key Usage: giới hạn mục đích của chứng chỉ

Extended Key Usage là phần mở rộng X.509 v3 chứa một hoặc nhiều định danh đối tượng (Object Identifier, OID). Mỗi OID biểu thị một mục đích sử dụng ở cấp ứng dụng hoặc vai trò. EKU bổ sung cho KU: KU mô tả loại thao tác khóa, còn EKU mô tả ngữ cảnh mà chứng chỉ được dự kiến sử dụng.

Một số OID thường gặp:

| Mục đích | Tên thường dùng | OID |
| --- | --- | --- |
| Xác thực máy chủ TLS | `serverAuth` | `1.3.6.1.5.5.7.3.1` |
| Xác thực máy khách TLS | `clientAuth` | `1.3.6.1.5.5.7.3.2` |
| Ký mã hoặc phần mềm | `codeSigning` | `1.3.6.1.5.5.7.3.3` |
| Bảo vệ thư điện tử | `emailProtection` | `1.3.6.1.5.5.7.3.4` |
| Đóng dấu thời gian | `timeStamping` | `1.3.6.1.5.5.7.3.8` |
| Ký phản hồi OCSP | `OCSPSigning` | `1.3.6.1.5.5.7.3.9` |
| Mọi mục đích EKU | `anyExtendedKeyUsage` | `2.5.29.37.0` |

Ví dụ, EKU `serverAuth` cho biết chứng chỉ được dự kiến dùng để xác thực máy chủ trong ngữ cảnh TLS. EKU `clientAuth` dành cho vai trò xác thực máy khách. Hai OID này không đồng nghĩa với nhau: một chứng chỉ chỉ có `serverAuth` không tự động được chấp nhận làm chứng chỉ máy khách trong chính sách yêu cầu `clientAuth`.

`anyExtendedKeyUsage` biểu thị mục đích mở rộng tổng quát trong mô hình EKU. Tuy nhiên, sự hiện diện của OID này không buộc mọi ứng dụng phải chấp nhận chứng chỉ cho mọi tác vụ. Hồ sơ chứng chỉ, chính sách tin cậy hoặc quy tắc riêng của ứng dụng vẫn có thể giới hạn mục đích sử dụng.

### Ví dụ đọc Extended Key Usage

```text
Extended Key Usage:
  TLS Web Server Authentication
```

Khi một dịch vụ được yêu cầu xác thực máy chủ, EKU này phù hợp với vai trò đó nếu các kiểm tra còn lại đều đạt. Nó không tự chứng minh tên máy chủ khớp, chứng chỉ còn hạn, chuỗi tin cậy hợp lệ hay bên kết nối thực sự sở hữu khóa riêng.

## 3. Khi cả Key Usage và Extended Key Usage cùng xuất hiện

Nếu cả KU và EKU có mặt, bên kiểm tra phải áp dụng cả hai. Chứng chỉ chỉ phù hợp khi thao tác mật mã cần thiết được KU cho phép **và** mục đích ứng dụng được EKU cho phép, đồng thời mọi kiểm tra chứng chỉ và chính sách khác đều đạt.

Ví dụ:

| Tình huống | Key Usage | Extended Key Usage | Đánh giá |
| --- | --- | --- | --- |
| Xác thực máy chủ TLS bằng chữ ký trong quá trình bắt tay | `digitalSignature` | `serverAuth` | Phù hợp nếu các kiểm tra khác đạt |
| Xác thực máy khách TLS bằng chứng minh chữ ký | `digitalSignature` | `clientAuth` | Phù hợp nếu các kiểm tra khác đạt |
| Ký phần mềm | `digitalSignature` | `codeSigning` | Phù hợp nếu chính sách tin cậy mã cho phép |
| Dùng chứng chỉ chỉ có `serverAuth` cho vai trò máy khách | Có thể có `digitalSignature` | `serverAuth` | Không phù hợp với mục đích `clientAuth` được yêu cầu |
| Dùng chứng chỉ chỉ có `digitalSignature` để chuyên chở khóa | Không có `keyEncipherment` | EKU có thể không giới hạn mục đích | Không phù hợp với thao tác chuyên chở khóa yêu cầu `keyEncipherment` |

Trong một số cấu hình TLS, chứng chỉ máy chủ dùng `digitalSignature` vì khóa ký dữ liệu bắt tay; cơ chế chuyên chở khóa RSA kiểu cũ có thể yêu cầu `keyEncipherment`. Cơ chế trao đổi khóa hiện đại và bộ thuật toán được chọn quyết định thao tác nào cần thiết. Không nên sao chép một tổ hợp KU từ cấu hình cũ sang mọi cấu hình mới mà không xét giao thức thực tế.

KU và EKU không thay thế việc kiểm tra chuỗi chứng chỉ, thời hạn, danh tính, trạng thái thu hồi, chính sách thuật toán hoặc bằng chứng kiểm soát khóa riêng. Chúng là các ràng buộc bổ sung trong quá trình xác minh và chấp nhận chứng chỉ.

## 4. Phần mở rộng vắng mặt và tính critical

Một điểm quan trọng khi đọc chứng chỉ là phân biệt phần mở rộng không xuất hiện với phần mở rộng có xuất hiện nhưng không cho phép mục đích cần dùng.

- Nếu KU không có mặt, chứng chỉ không mang ràng buộc KU từ phần mở rộng đó. Hồ sơ chứng chỉ hoặc chính sách của ứng dụng vẫn có thể yêu cầu giới hạn cụ thể.
- Nếu EKU không có mặt, chứng chỉ không mang danh sách EKU giới hạn từ phần mở rộng đó. Điều này không có nghĩa mọi ứng dụng đều phải chấp nhận chứng chỉ cho mọi mục đích.
- Nếu phần mở rộng có mặt nhưng không chứa bit hoặc OID cần thiết, không được coi như phần mở rộng vắng mặt; mục đích tương ứng không được cho phép theo phần mở rộng đó.
- Nếu một phần mở rộng được đánh dấu critical, bên kiểm tra phải hiểu và xử lý nó; một bên không hỗ trợ phần mở rộng critical không được âm thầm bỏ qua rồi chấp nhận chứng chỉ.

Theo hồ sơ X.509 phổ biến của RFC 5280, Key Usage được khuyến nghị đánh dấu critical, còn Extended Key Usage được khuyến nghị đánh dấu non-critical. Tính critical không làm thay đổi ý nghĩa của các bit hoặc OID; nó ảnh hưởng cách bên kiểm tra xử lý một phần mở rộng mà mình không hiểu. Chính sách của hồ sơ chứng chỉ cụ thể vẫn cần được xem xét.

## 5. Ví dụ theo vai trò sử dụng chứng chỉ

### Chứng chỉ xác thực máy chủ

Một chứng chỉ máy chủ có thể mang EKU `serverAuth`. KU thường cho phép `digitalSignature` khi khóa được dùng ký dữ liệu bắt tay. Trong các cơ chế chuyên chở khóa RSA cũ, KU có thể cần `keyEncipherment`. Bên kết nối còn phải xác minh tên máy chủ dự kiến, chuỗi tin cậy, thời hạn và bằng chứng sở hữu khóa riêng.

### Chứng chỉ xác thực máy khách

Chứng chỉ máy khách trong xác thực hai chiều có thể mang EKU `clientAuth` và KU `digitalSignature` để chứng minh quyền kiểm soát khóa riêng. Sau khi xác thực, hệ thống vẫn cần ánh xạ danh tính chứng chỉ thành chủ thể và áp dụng chính sách phân quyền riêng.

### Chứng chỉ của CA

Chứng chỉ CA được dùng để xác minh chữ ký trên chứng chỉ cấp dưới cần có KU `keyCertSign` khi phần mở rộng KU được sử dụng. Nếu CA phát hành CRL, KU `cRLSign` cho phép dùng khóa đó xác minh chữ ký CRL. Các ràng buộc khác như Basic Constraints, giới hạn đường dẫn và chính sách chuỗi chứng chỉ cũng phải được kiểm tra.

### Chứng chỉ ký mã và đóng dấu thời gian

Chứng chỉ ký mã thường có EKU `codeSigning` và KU phù hợp với thao tác chữ ký. Dịch vụ đóng dấu thời gian sử dụng EKU `timeStamping` để giới hạn chứng chỉ cho vai trò ký phản hồi đóng dấu thời gian. Chứng chỉ ký phản hồi OCSP có thể mang EKU `OCSPSigning`. Mỗi mục đích cần được kiểm tra theo hồ sơ và chính sách riêng của dịch vụ.

## 6. Quy trình kiểm tra KU và EKU

Khi đánh giá một chứng chỉ, có thể đi theo trình tự sau:

1. Xác định vai trò thực tế của chứng chỉ: máy chủ, máy khách, CA, ký mã, bảo vệ thư điện tử hay dịch vụ thời gian.
2. Xác định thao tác mật mã cần thực hiện trong giao thức hoặc quy trình đó.
3. Đọc KU và xác nhận bit tương ứng với thao tác được cho phép, nếu phần mở rộng hiện diện.
4. Đọc EKU và xác nhận OID tương ứng với mục đích được cho phép, nếu phần mở rộng hiện diện.
5. Kiểm tra tính critical và bảo đảm bên xác minh hiểu mọi phần mở rộng critical.
6. Tiếp tục xác minh chuỗi tin cậy, thời hạn, danh tính, trạng thái thu hồi, thuật toán, Basic Constraints và các chính sách liên quan.
7. Chỉ chấp nhận chứng chỉ khi tất cả điều kiện cần thiết cho vai trò đang yêu cầu đều đạt.

Quy trình này giúp tránh hai lỗi đối lập: chấp nhận chứng chỉ chỉ vì chữ ký CA hợp lệ, hoặc từ chối chứng chỉ chỉ vì một tên mục đích được trình bày khác cách gọi quen thuộc mà không kiểm tra OID và hồ sơ áp dụng.

## 7. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| KU và EKU là hai tên của cùng một trường | KU mô tả loại thao tác khóa; EKU mô tả mục đích ứng dụng hoặc vai trò của chứng chỉ. |
| Có `digitalSignature` thì chứng chỉ dùng được cho mọi loại chữ ký | EKU, chính sách, danh tính và các điều kiện khác vẫn có thể giới hạn việc dùng. |
| Có EKU `serverAuth` thì khóa được phép mã hóa hoặc thỏa thuận khóa | EKU không thay thế KU; cần kiểm tra bit KU phù hợp với thao tác. |
| Có `keyEncipherment` thì chứng chỉ được phép làm máy chủ TLS | Cần kiểm tra EKU `serverAuth` và các điều kiện xác thực máy chủ khác. |
| Chứng chỉ không có EKU chắc chắn bị từ chối | Việc chấp nhận phụ thuộc hồ sơ chứng chỉ và chính sách; không có EKU không tự động có nghĩa là bị từ chối hoặc được phép mọi mục đích. |
| `anyExtendedKeyUsage` luôn vượt mọi chính sách | Ứng dụng và hồ sơ tin cậy vẫn có thể áp dụng giới hạn riêng. |
| Chứng chỉ CA chỉ cần có `keyCertSign` | Còn phải kiểm tra Basic Constraints, chuỗi tin cậy, giới hạn đường dẫn và chính sách liên quan. |

## 8. Trường hợp kiểm thử nên có

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| KU có `digitalSignature`, EKU có `serverAuth`, các điều kiện khác đạt | Có thể chấp nhận cho vai trò xác thực máy chủ dùng chữ ký |
| EKU chỉ có `serverAuth`, bên xác minh yêu cầu `clientAuth` | Từ chối mục đích máy khách |
| EKU đúng nhưng KU không cho phép thao tác mật mã cần thiết | Từ chối sử dụng cho thao tác đó |
| KU đúng nhưng EKU không cho phép vai trò yêu cầu | Từ chối mục đích ứng dụng đó |
| Chứng chỉ CA thiếu `keyCertSign` trong trường hợp KU được áp dụng | Không dùng khóa đó để xác minh chữ ký chứng chỉ cấp dưới |
| Chứng chỉ CRL thiếu `cRLSign` trong trường hợp KU được áp dụng | Không dùng khóa đó để xác minh chữ ký CRL |
| Phần mở rộng critical mà bên xác minh không hiểu | Không âm thầm bỏ qua; từ chối xử lý chứng chỉ |
| Phần mở rộng KU hoặc EKU vắng mặt | Đánh giá theo hồ sơ và chính sách áp dụng, không tự suy ra quyền không giới hạn |
| Chứng chỉ có `anyExtendedKeyUsage` nhưng chính sách ứng dụng giới hạn mục đích | Áp dụng giới hạn của chính sách ứng dụng |

Các bài kiểm thử nên thay đổi từng điều kiện một để xác định nguyên nhân chấp nhận hoặc từ chối. Ví dụ, giữ nguyên chuỗi tin cậy và thời hạn rồi thay đổi EKU để kiểm tra riêng mục đích; sau đó giữ EKU và thay đổi KU để kiểm tra loại thao tác khóa. Cách này giúp phân biệt lỗi cấu hình chứng chỉ với lỗi xác minh chuỗi hoặc lỗi chính sách ở tầng ứng dụng.

## Ghi nhớ

- **Key Usage** giới hạn loại thao tác mật mã mà khóa được phép thực hiện.
- **Extended Key Usage** giới hạn mục đích ứng dụng hoặc vai trò của chứng chỉ bằng OID.
- Khi cả hai phần mở rộng hiện diện, cả KU và EKU đều phải phù hợp với mục đích đang yêu cầu.
- `serverAuth`, `clientAuth`, `codeSigning`, `emailProtection`, `timeStamping` và `OCSPSigning` là các EKU thường gặp.
- Chứng chỉ CA có thể cần `keyCertSign` và `cRLSign` theo vai trò; Basic Constraints và chính sách chuỗi vẫn phải được kiểm tra.
- Phần mở rộng vắng mặt không đồng nghĩa tự động cho phép mọi mục đích; luôn áp dụng hồ sơ và chính sách tin cậy liên quan.
