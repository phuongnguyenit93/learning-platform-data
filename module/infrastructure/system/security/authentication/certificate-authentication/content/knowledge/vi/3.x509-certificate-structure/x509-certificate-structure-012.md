# Đối chiếu thuật toán khóa công khai và thuật toán CA dùng để ký chứng chỉ

Một chứng chỉ X.509 chứa ít nhất hai thông tin thuật toán có vai trò khác nhau: thuật toán gắn với khóa công khai của chủ thể và thuật toán mà tổ chức phát hành chứng chỉ (CA) dùng để ký chứng chỉ. Hai thông tin này thường bị nhầm lẫn vì đều xuất hiện dưới dạng `AlgorithmIdentifier`, nhưng chúng trả lời hai câu hỏi khác nhau.

Thuật toán trong `SubjectPublicKeyInfo` mô tả loại khóa công khai mà chủ thể sở hữu và cách diễn giải khóa đó. Thuật toán trong trường `signatureAlgorithm` của chứng chỉ mô tả cách CA tạo chữ ký bảo vệ nội dung chứng chỉ. Khi xác thực chữ ký, bên kiểm tra dùng khóa công khai của bên phát hành trong chứng chỉ CA tương ứng, chứ không dùng khóa công khai của chủ thể đang được chứng nhận.

Bài học thuộc module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chương `Cấu trúc chứng chỉ X.509`. Nội dung trình bày nguyên tắc mật mã và PKI chung, độc lập với ngôn ngữ lập trình hoặc nền tảng triển khai.

Sau bài học, người học có thể:

- Phân biệt thuật toán khóa công khai của chủ thể với thuật toán CA dùng để ký chứng chỉ.
- Xác định vị trí của hai thông tin thuật toán trong cấu trúc chứng chỉ X.509.
- Giải thích cách chọn khóa công khai phù hợp để xác minh chữ ký chứng chỉ trong một chuỗi tin cậy.
- Nhận biết các nhóm thuật toán phổ biến và những tham số cần được kiểm tra.
- Đánh giá chính sách thuật toán và xây dựng ca kiểm thử cho chứng chỉ, chữ ký và đường dẫn tin cậy.

## 1. Hai câu hỏi khác nhau trong một chứng chỉ

Hãy xét một chứng chỉ được CA cấp cho một dịch vụ. Chứng chỉ có thể chứa khóa công khai ECDSA của dịch vụ, trong khi CA sử dụng khóa RSA để ký chứng chỉ. Đây là cấu hình hợp lệ nếu các thuật toán, tham số và chính sách áp dụng đều được chấp nhận.

Hai vai trò cần được tách biệt:

| Thông tin | Câu hỏi được trả lời | Được dùng vào việc gì? |
|---|---|---|
| Thuật toán khóa công khai của chủ thể | Khóa công khai trong chứng chỉ thuộc loại nào và phải được diễn giải ra sao? | Xác định cách sử dụng khóa của chủ thể trong giao thức hoặc mục đích được cấp. |
| Thuật toán ký chứng chỉ | CA đã dùng thuật toán nào để tạo chữ ký bảo vệ chứng chỉ? | Xác định cách xác minh chữ ký chứng chỉ bằng khóa công khai của CA phát hành. |

Ví dụ:

- Chủ thể có cặp khóa EC và công bố khóa công khai trong chứng chỉ.
- CA có cặp khóa RSA và dùng khóa riêng RSA để ký chứng chỉ của chủ thể.
- Bên kiểm tra lấy khóa công khai RSA từ chứng chỉ CA để xác minh chữ ký.
- Khi chủ thể cần chứng minh quyền sử dụng khóa của mình trong một giao thức, bên kia dùng khóa công khai EC của chủ thể theo giao thức đó.

Việc CA dùng RSA không làm khóa của chủ thể trở thành RSA. Tương tự, việc chủ thể dùng EC không yêu cầu CA phải dùng EC để ký chứng chỉ. Hai cặp khóa thuộc về hai chủ thể khác nhau và phục vụ hai mục đích khác nhau.

## 2. Vị trí trong cấu trúc X.509

Cấu trúc chứng chỉ X.509 có dạng khái quát:

```text
Certificate ::= SEQUENCE {
    tbsCertificate       TBSCertificate,
    signatureAlgorithm   AlgorithmIdentifier,
    signatureValue       BIT STRING
}

TBSCertificate ::= SEQUENCE {
    ...
    subjectPublicKeyInfo SubjectPublicKeyInfo,
    ...
    signature            AlgorithmIdentifier,
    ...
}

SubjectPublicKeyInfo ::= SEQUENCE {
    algorithm            AlgorithmIdentifier,
    subjectPublicKey     BIT STRING
}
```

Có ba vị trí cần chú ý:

1. `TBSCertificate.subjectPublicKeyInfo.algorithm` xác định thuật toán và các tham số liên quan tới khóa công khai của chủ thể.
2. `TBSCertificate.signature` mô tả thuật toán chữ ký được dự kiến dùng để ký phần `TBSCertificate`.
3. `Certificate.signatureAlgorithm` mô tả thuật toán chữ ký thực tế được dùng để tạo `signatureValue` bên ngoài.

Theo quy tắc X.509/PKIX, hai trường mô tả thuật toán chữ ký — `TBSCertificate.signature` và `Certificate.signatureAlgorithm` — phải chứa cùng một AlgorithmIdentifier. Chúng không phải hai thuật toán độc lập. Bên xác thực cần kiểm tra sự nhất quán này theo quy tắc chuẩn, bao gồm cách so sánh các tham số.

`signatureValue` là BIT STRING chứa chữ ký trên phần `TBSCertificate` đã được mã hóa theo quy tắc của chứng chỉ. Khi xác minh, bên kiểm tra lấy đúng thuật toán chữ ký và khóa công khai của CA phát hành để kiểm tra chữ ký đó.

## 3. AlgorithmIdentifier và tham số thuật toán

`AlgorithmIdentifier` là cấu trúc ASN.1 dùng để định danh một thuật toán bằng OID và có thể mang các tham số đi kèm:

```text
AlgorithmIdentifier ::= SEQUENCE {
    algorithm   OBJECT IDENTIFIER,
    parameters  ANY DEFINED BY algorithm OPTIONAL
}
```

- `algorithm`: OID xác định thuật toán hoặc bộ thuật toán.
- `parameters`: dữ liệu tham số được định nghĩa bởi thuật toán đó. Trường này có thể bắt buộc, tùy chọn hoặc phải vắng mặt theo quy tắc của OID.

Không thể chỉ đọc tên thuật toán rồi bỏ qua tham số. Hai AlgorithmIdentifier có cùng OID nhưng tham số không hợp lệ hoặc khác nhau có thể mang ý nghĩa khác nhau. Bộ xác thực phải áp dụng đúng quy tắc mã hóa và so sánh được định nghĩa cho từng thuật toán.

Ví dụ về khác biệt tham số:

| Thuật toán | Thông tin thường gặp trong AlgorithmIdentifier |
|---|---|
| RSA với khóa công khai kiểu `rsaEncryption` | OID nhận diện RSA; profile X.509/PKIX quy định cách biểu diễn tham số, thường là NULL trong SPKI theo RFC 3279. |
| ECDSA với một hàm băm cụ thể | OID xác định bộ chữ ký ECDSA và hàm băm; tham số thường phải vắng mặt theo định nghĩa liên quan. |
| RSASSA-PSS | Tham số có thể chỉ rõ hàm băm, MGF, hàm băm của MGF, độ dài salt và trailer field. |
| Ed25519 | OID xác định thuật toán; tham số AlgorithmIdentifier phải vắng mặt theo định nghĩa chuẩn. |

Ví dụ trên cho thấy cùng một họ khóa không có nghĩa mọi cách ký đều giống nhau. RSA có thể được dùng với các scheme chữ ký khác nhau, chẳng hạn PKCS #1 v1.5 hoặc RSASSA-PSS. Với PSS, các tham số là một phần quan trọng của cách xác minh. Nếu bên ký và bên xác minh diễn giải tham số khác nhau, chữ ký có thể không xác minh được hoặc thuật toán không đáp ứng chính sách.

Cần phân biệt tên thuật toán hiển thị với cấu trúc định danh thật trong chứng chỉ. Một công cụ có thể hiển thị chuỗi như `sha256WithRSAEncryption`, nhưng dữ liệu được mã hóa bên dưới là OID và tham số ASN.1. Khi điều tra chứng chỉ, cần xem cả OID lẫn cách tham số được mã hóa.

## 4. Thuật toán khóa công khai của chủ thể

Khóa công khai của chủ thể nằm trong `SubjectPublicKeyInfo`. Cấu trúc này cho biết cách diễn giải BIT STRING chứa khóa và các tham số liên quan. Các nhóm khóa phổ biến gồm:

| Nhóm khóa | Đặc điểm khái quát | Điều cần xem xét |
|---|---|---|
| RSA | Khóa dựa trên bài toán phân tích thừa số; khóa công khai chứa modulus và public exponent. | Độ dài modulus, exponent, profile thuật toán và mục đích sử dụng. |
| Elliptic Curve (EC) | Khóa gắn với một đường cong elliptic và một điểm công khai trên đường cong. | Đường cong, tham số miền, kích thước và hỗ trợ của hệ thống. |
| EdDSA, ví dụ Ed25519 | Chữ ký dựa trên đường cong Edwards với định dạng và quy tắc thuật toán riêng. | Hỗ trợ chuẩn, quy tắc tham số và chính sách sử dụng. |

Thuật toán khóa công khai không tự quyết định mọi quyền sử dụng khóa. Các extension như Key Usage và Extended Key Usage có thể giới hạn vai trò mà chứng chỉ cho phép. Ví dụ, một khóa có khả năng tạo chữ ký vẫn cần được kiểm tra xem chứng chỉ có cho phép mục đích ký hoặc xác thực đang yêu cầu hay không.

Cũng cần phân biệt khóa công khai với chữ ký số. Khóa công khai là dữ liệu được chứng chỉ công bố; chữ ký số là kết quả của một phép toán dùng khóa riêng. Khóa công khai của chủ thể thường được dùng để xác minh bằng chứng do chủ thể tạo ra, trong khi chữ ký CA trong chứng chỉ được xác minh bằng khóa công khai của CA phát hành.

## 5. Thuật toán CA dùng để ký chứng chỉ

Thuật toán chữ ký chứng chỉ được xác định bởi trường `signatureAlgorithm` bên ngoài và trường tương ứng trong `TBSCertificate`. Nó mô tả cách CA đã tạo chữ ký trên nội dung chứng chỉ.

Ví dụ về các nhóm thuật toán ký thường gặp:

- RSA kết hợp hàm băm, như SHA-256 với RSA theo scheme được chuẩn quy định.
- RSASSA-PSS với các tham số được xác định rõ.
- ECDSA kết hợp hàm băm.
- Ed25519 theo định nghĩa thuật toán tương ứng.

Khi xác minh chữ ký, bên kiểm tra cần:

1. Xác định chứng chỉ đang được kiểm tra và chứng chỉ của tổ chức phát hành theo đường dẫn tin cậy.
2. Đọc AlgorithmIdentifier của chữ ký chứng chỉ cần xác minh.
3. Lấy khóa công khai của CA phát hành từ chứng chỉ CA tương ứng.
4. Kiểm tra thuật toán và tham số có được chính sách chấp nhận hay không.
5. Xác minh chữ ký trên đúng phần dữ liệu `TBSCertificate`.
6. Tiếp tục kiểm tra các điều kiện đường dẫn như thời hạn, Basic Constraints, Key Usage, Name Constraints và chính sách chứng chỉ.

Khóa công khai dùng để xác minh phải tương thích với thuật toán chữ ký. Ví dụ, chữ ký ECDSA phải được xác minh bằng khóa EC phù hợp; chữ ký RSA phải được xác minh bằng khóa RSA phù hợp và đúng scheme/tham số. Không được lấy khóa công khai của chủ thể trong chứng chỉ đang kiểm tra để xác minh chữ ký của CA trên chính chứng chỉ đó, trừ trường hợp đặc biệt là chứng chỉ tự ký và mục tiêu xác minh đúng là chữ ký tự ký. Ngay cả khi chữ ký tự ký hợp lệ, điều đó không tự làm chứng chỉ trở thành trust anchor.

## 6. Đối chiếu thuật toán trên từng liên kết của chuỗi chứng chỉ

Một chuỗi chứng chỉ thường có chứng chỉ chủ thể cuối (end-entity), một hoặc nhiều CA trung gian và một trust anchor. Mỗi chứng chỉ trong đường dẫn có thể được ký bởi khóa của tổ chức phát hành đứng ngay phía trên nó.

Ví dụ:

```text
Trust Anchor (CA gốc)
  Khóa công khai: RSA
        |
        | ký chứng chỉ CA trung gian bằng RSA-PSS
        v
CA trung gian
  Khóa công khai: EC
        |
        | ký chứng chỉ dịch vụ bằng ECDSA
        v
Chứng chỉ dịch vụ
  Khóa công khai: Ed25519
```

Trong ví dụ:

- Chứng chỉ CA trung gian chứa khóa công khai EC của CA trung gian, nhưng chữ ký của chứng chỉ đó được CA gốc tạo bằng RSA-PSS.
- Chứng chỉ dịch vụ chứa khóa công khai Ed25519 của dịch vụ, nhưng chữ ký chứng chỉ do CA trung gian tạo bằng ECDSA.
- Khi kiểm tra chứng chỉ dịch vụ, dùng khóa công khai EC của CA trung gian để xác minh chữ ký ECDSA.
- Khi kiểm tra chứng chỉ CA trung gian, dùng khóa công khai RSA của CA gốc để xác minh chữ ký RSA-PSS.
- Khóa Ed25519 của dịch vụ sẽ được dùng trong cơ chế xác thực hoặc chữ ký của chính dịch vụ theo mục đích được cấp.

Vì vậy, không nên đánh giá một chứng chỉ đơn lẻ rồi kết luận toàn bộ đường dẫn an toàn. Mỗi liên kết phải được kiểm tra bằng khóa của issuer tương ứng, thuật toán chữ ký của liên kết đó và chính sách áp dụng cho toàn đường dẫn.

Với trust anchor, hệ thống thường dựa trên cấu hình tin cậy cục bộ. Chữ ký tự ký của chứng chỉ gốc có thể được kiểm tra để xác minh tính nhất quán của dữ liệu, nhưng quyết định tin cậy gốc đến từ việc trust anchor đã được cấu hình và chấp nhận theo chính sách. Không được suy ra độ tin cậy chỉ từ việc chứng chỉ tự ký xác minh thành công.

## 7. Chính sách lựa chọn và chấp nhận thuật toán

Việc một thuật toán có thể giải mã hoặc xác minh được không có nghĩa nó phù hợp với chính sách an toàn hiện tại. Bên xác thực cần đánh giá cả khóa của chủ thể, thuật toán CA dùng ký chứng chỉ và mọi tham số liên quan.

Các yếu tố thường cần xem xét:

**Loại thuật toán.** Chỉ chấp nhận các thuật toán và scheme nằm trong profile bảo mật đã được phê duyệt. Không cho phép thuật toán đã bị loại bỏ hoặc không còn phù hợp với yêu cầu bảo mật.

**Độ mạnh của khóa.** Độ dài khóa RSA, đường cong EC và các tham số khác cần đáp ứng mức bảo mật của tổ chức và chuẩn áp dụng. Không dùng một con số chung cho mọi họ khóa; cần đối chiếu hướng dẫn hiện hành.

**Hàm băm.** Với thuật toán chữ ký kết hợp hàm băm, hàm băm phải nằm trong danh sách được chấp nhận. Việc dùng khóa đủ mạnh với hàm băm yếu vẫn có thể làm chữ ký không an toàn.

**Tham số chữ ký.** Với RSASSA-PSS, cần kiểm tra hash, MGF, salt length và các tham số khác theo profile. Với EC, cần kiểm tra đường cong và cách biểu diễn khóa/chữ ký. Với EdDSA, cần tuân thủ quy tắc tham số của thuật toán.

**Mục đích sử dụng.** Key Usage, EKU và chính sách chứng chỉ cần phù hợp với vai trò. Thuật toán khóa có khả năng ký không tự động cho phép chứng chỉ được dùng trong mọi loại xác thực.

**Tính tương thích và vòng đời.** Hệ thống cần hỗ trợ giai đoạn chuyển đổi thuật toán, gia hạn và thay chứng chỉ. Khi loại bỏ thuật toán cũ, cần xác định rõ cách xử lý chứng chỉ đang còn hiệu lực, chuỗi CA phụ thuộc và các bên chưa được nâng cấp.

Chính sách nên được áp dụng nhất quán ở tất cả nơi xác thực chứng chỉ. Nếu một thành phần chấp nhận thuật toán yếu trong khi thành phần khác từ chối, hệ thống có thể tạo ra kết quả xác thực không nhất quán.

## 8. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Thuật toán trong SubjectPublicKeyInfo chính là thuật toán CA dùng ký chứng chỉ. | Đây là hai AlgorithmIdentifier khác nhau, mô tả hai vai trò khác nhau. |
| Khóa công khai của chủ thể được dùng để xác minh chữ ký CA. | Dùng khóa công khai của issuer tương ứng; chỉ trường hợp tự ký mới có thể dùng khóa của chính chứng chỉ. |
| CA dùng RSA thì chủ thể cũng phải dùng RSA. | Khóa chủ thể và khóa CA có thể thuộc các họ thuật toán khác nhau. |
| Chỉ cần so sánh tên thuật toán. | Phải kiểm tra OID, tham số, cách mã hóa và chính sách. |
| Chữ ký xác minh thành công nghĩa là chứng chỉ đáng tin. | Còn phải xác minh đường dẫn, trust anchor, thời hạn, danh tính, mục đích, trạng thái thu hồi và chính sách. |
| Chứng chỉ gốc tự ký hợp lệ tự động được tin cậy. | Trust anchor phải được chấp nhận qua cấu hình và chính sách tin cậy. |
| Key Usage và EKU chọn thuật toán mật mã. | Chúng giới hạn mục đích sử dụng khóa/chứng chỉ; việc chấp nhận thuật toán do chính sách và profile quyết định. |

Một lỗi triển khai nguy hiểm là dùng khóa công khai của chứng chỉ đang được kiểm tra để xác minh chữ ký CA, vì thao tác này có thể nhầm lẫn giữa khóa của chủ thể và khóa của issuer. Một lỗi khác là chỉ kiểm tra trường `signatureAlgorithm` bên ngoài mà không xác minh tính nhất quán với trường `TBSCertificate.signature`.

## 9. Kiểm thử đối chiếu thuật toán

Kiểm thử cần xác minh rằng hệ thống phân biệt đúng hai loại thuật toán và dùng đúng khóa ở mỗi bước.

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Khóa chủ thể và chữ ký CA khác họ | Chủ thể dùng EC, CA ký bằng RSA | Chấp nhận nếu cả hai thuật toán và chính sách hợp lệ |
| Khóa chủ thể và chữ ký CA cùng họ | Chủ thể dùng RSA, CA ký bằng RSA | Chấp nhận nếu khóa, scheme và tham số hợp lệ |
| Xác minh bằng khóa issuer đúng | Dùng khóa công khai của CA phát hành | Chữ ký xác minh thành công nếu nội dung không bị sửa |
| Xác minh bằng khóa chủ thể | Thử dùng khóa trong SubjectPublicKeyInfo của chứng chỉ đầu cuối | Không xác minh được chữ ký CA trong trường hợp thông thường |
| Sai khóa issuer | Thay bằng khóa công khai của CA khác | Từ chối chữ ký |
| Thuật toán chữ ký không được phép | Chứng chỉ dùng thuật toán bị chính sách cấm | Từ chối đường dẫn |
| Tham số PSS không khớp | Hash, MGF hoặc salt length không đúng | Xác minh thất bại hoặc từ chối theo profile |
| Tham số EC không hợp lệ | Đường cong hoặc tham số khóa không được chấp nhận | Từ chối |
| OID không hỗ trợ | Thuật toán không được triển khai hoặc không được chính sách chấp nhận | Từ chối theo chính sách xác thực |
| AlgorithmIdentifier không nhất quán | Trường signature trong TBSCertificate không khớp trường ngoài | Từ chối chứng chỉ không phù hợp chuẩn |
| Chữ ký bị sửa | Thay đổi signatureValue hoặc dữ liệu được ký | Xác minh thất bại |
| Thuật toán yếu ở CA trung gian | Một liên kết trong đường dẫn dùng thuật toán không được phép | Từ chối toàn đường dẫn |
| Trust anchor không được cấu hình | Chữ ký gốc tự xác minh nhưng gốc không nằm trong miền tin cậy | Không chấp nhận đường dẫn |

Nên kiểm thử các tổ hợp khóa và chữ ký khác nhau trên toàn đường dẫn, không chỉ trên chứng chỉ cuối. Đặc biệt, cần có ca kiểm thử trong đó khóa của chủ thể và thuật toán ký của issuer khác họ để phát hiện triển khai giả định sai rằng hai loại thuật toán phải giống nhau.

Ngoài kết quả chấp nhận/từ chối, cần kiểm tra khả năng quan sát và vận hành:

- Nhật ký phân biệt được lỗi thuật toán khóa chủ thể, lỗi thuật toán chữ ký và lỗi xác minh đường dẫn.
- Không ghi khóa riêng hoặc dữ liệu bí mật vào nhật ký.
- Thông báo lỗi không làm lộ thông tin nhạy cảm cho bên không được phép.
- Chính sách thuật toán được áp dụng nhất quán giữa các dịch vụ xác thực.
- Việc thay đổi chính sách hoặc loại bỏ thuật toán cũ được kiểm thử với các chuỗi chứng chỉ thực tế.

## 10. Quy trình đánh giá một chứng chỉ

Khi nhận một chứng chỉ, có thể áp dụng trình tự đánh giá sau:

1. Phân tích cấu trúc X.509 và xác định `SubjectPublicKeyInfo`, `TBSCertificate.signature`, `Certificate.signatureAlgorithm` và `signatureValue`.
2. Giải mã OID và tham số của thuật toán khóa công khai chủ thể.
3. Giải mã OID và tham số của thuật toán chữ ký chứng chỉ; xác minh hai trường mô tả chữ ký bên trong và bên ngoài nhất quán.
4. Xây dựng đường dẫn tin cậy để xác định issuer phù hợp.
5. Lấy khóa công khai từ chứng chỉ issuer và xác minh chữ ký của chứng chỉ đang xét.
6. Áp dụng chính sách thuật toán cho khóa, hàm băm, scheme và tham số.
7. Kiểm tra các điều kiện còn lại như thời hạn, danh tính, Key Usage, EKU, Basic Constraints, Name Constraints và trạng thái thu hồi.
8. Chỉ chấp nhận khi toàn bộ đường dẫn và chính sách ứng dụng đều đạt yêu cầu.

Quy trình thực tế có thể thực hiện một số bước theo thứ tự khác, nhưng không được bỏ qua việc phân biệt khóa chủ thể với khóa issuer. Mỗi chứng chỉ trong đường dẫn cần được xác minh trong đúng ngữ cảnh của nó.

## Kết luận

Chứng chỉ X.509 mô tả thuật toán khóa công khai của chủ thể trong `SubjectPublicKeyInfo`, đồng thời mô tả thuật toán CA dùng ký chứng chỉ trong các trường `signature` và `signatureAlgorithm`. Hai loại thuật toán phục vụ các mục đích khác nhau và không bắt buộc phải cùng họ. Chữ ký chứng chỉ được xác minh bằng khóa công khai của issuer tương ứng, còn khóa của chủ thể được dùng theo mục đích mà chứng chỉ và giao thức cho phép.

Đánh giá đúng chứng chỉ đòi hỏi kiểm tra OID, tham số, tính nhất quán của AlgorithmIdentifier, độ mạnh thuật toán và toàn bộ đường dẫn tin cậy. Chữ ký hợp lệ chỉ là một phần của quyết định; hệ thống còn phải xác minh danh tính, mục đích, thời hạn, trạng thái thu hồi và chính sách.
