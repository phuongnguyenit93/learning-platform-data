# Các trường phiên bản, số sê-ri, chủ thể, tổ chức phát hành và thời hạn

Chứng chỉ số X.509 là một cấu trúc dữ liệu chuẩn dùng để liên kết một khóa công khai với chủ thể và các thuộc tính được mô tả trong chứng chỉ. Chứng chỉ thường được tổ chức chứng thực (Certificate Authority, CA) ký để bên nhận có thể kiểm tra rằng nội dung chứng chỉ không bị thay đổi kể từ khi phát hành và được ký bằng khóa tương ứng với khóa công khai của bên phát hành.

Để đọc và đánh giá một chứng chỉ, cần hiểu các trường mô tả phiên bản, số sê-ri, chữ ký, chủ thể (Subject), tổ chức phát hành (Issuer), thời hạn hiệu lực (Validity) và khóa công khai. Các trường này có cấu trúc và ý nghĩa riêng. Chúng không tự động chứng minh một danh tính đáng tin cậy; người xác minh còn phải kiểm tra chữ ký, chuỗi chứng thực, mục đích sử dụng, thời hạn, trạng thái thu hồi và chính sách tin cậy.

Nội dung dưới đây giải thích X.509 ở mức chuẩn và khái niệm, độc lập với ngôn ngữ lập trình, hệ điều hành hay nền tảng triển khai.

## 1. Chứng chỉ X.509 dùng để làm gì?

Trong mật mã khóa công khai, mỗi chủ thể có thể sở hữu một cặp khóa liên quan về mặt toán học:

- **Khóa riêng (private key):** được chủ sở hữu bảo vệ và sử dụng cho những thao tác được phép, chẳng hạn ký số hoặc thực hiện một giao thức mật mã.
- **Khóa công khai (public key):** có thể được phân phối cho bên khác để xác minh chữ ký hoặc tham gia cơ chế mật mã phù hợp.

Khi nhận một khóa công khai, bên nhận cần biết khóa đó thuộc về chủ thể nào, được phát hành bởi ai và được phép dùng cho mục đích nào. Chứng chỉ X.509 cung cấp một cấu trúc chuẩn để mô tả mối liên kết đó.

Trong mô hình PKI (Public Key Infrastructure), CA xác minh thông tin theo chính sách cấp phát rồi dùng khóa riêng của mình ký chứng chỉ. Bên xác minh sử dụng khóa công khai của CA, thông qua chuỗi chứng thực đến một gốc tin cậy đã được cấu hình, để kiểm tra chứng chỉ.

Một chứng chỉ X.509:

- Chứa khóa công khai và thông tin mô tả chủ thể.
- Chứa thông tin về tổ chức phát hành, thời hạn và các thuộc tính sử dụng.
- Có chữ ký số của bên phát hành.
- Có thể được trao đổi công khai; nó không chứa khóa riêng tương ứng.
- Không tự mã hóa dữ liệu và không tự bảo đảm rằng chủ thể luôn đáng tin cậy trong mọi ngữ cảnh.

Chứng chỉ thường được dùng trong xác thực máy chủ, xác thực thiết bị, xác thực người dùng, ký tài liệu, ký phần mềm và nhiều hệ thống PKI khác. Cách sử dụng cụ thể phụ thuộc vào mục đích và chính sách của hệ thống.

## 2. Cấu trúc tổng thể của chứng chỉ X.509

Một chứng chỉ X.509 phiên bản 3 (X.509 v3) có cấu trúc ASN.1 khái quát như sau:

```
Certificate ::= SEQUENCE {
    tbsCertificate       TBSCertificate,
    signatureAlgorithm   AlgorithmIdentifier,
    signatureValue       BIT STRING
}

TBSCertificate ::= SEQUENCE {
    version              [0] EXPLICIT Version DEFAULT v1,
    serialNumber         CertificateSerialNumber,
    signature            AlgorithmIdentifier,
    issuer               Name,
    validity             Validity,
    subject              Name,
    subjectPublicKeyInfo SubjectPublicKeyInfo,
    issuerUniqueID       [1] IMPLICIT UniqueIdentifier OPTIONAL,
    subjectUniqueID      [2] IMPLICIT UniqueIdentifier OPTIONAL,
    extensions           [3] EXPLICIT Extensions OPTIONAL
}
```

Đây là cách biểu diễn cấu trúc ASN.1 đã được giản lược để đọc. Các thẻ, kiểu dữ liệu và quy tắc mã hóa chính xác được quy định trong tiêu chuẩn X.509 và hồ sơ chứng chỉ Internet tương ứng.

Có thể chia cấu trúc thành ba phần lớn:

1. **TBSCertificate:** nội dung chứng chỉ cần được ký (to be signed certificate). Phần này chứa hầu hết thông tin về chủ thể, tổ chức phát hành, thời hạn, khóa công khai và phần mở rộng.
2. **signatureAlgorithm:** thuật toán và tham số được dùng để tạo chữ ký trên TBSCertificate.
3. **signatureValue:** giá trị chữ ký số do bên phát hành tạo ra.

Sơ đồ khái niệm:

`Certificate`
`├── TBSCertificate`
`│   ├── Version`
`│   ├── Serial Number`
`│   ├── Signature Algorithm (trong nội dung được ký)`
`│   ├── Issuer`
`│   ├── Validity`
`│   ├── Subject`
`│   ├── Subject Public Key Info`
`│   └── Extensions (nếu có)`
`├── Signature Algorithm (bên ngoài)`
`└── Signature Value`

Chữ ký được tạo trên biểu diễn DER của TBSCertificate. DER là một quy tắc mã hóa ASN.1 có tính xác định, giúp các bên ký và xác minh cùng một chuỗi byte. Nếu một trường trong TBSCertificate bị thay đổi, chữ ký thường sẽ không còn xác minh được.

## 3. Trường Version: phiên bản cấu trúc chứng chỉ

Trường `version` cho biết chứng chỉ tuân theo phiên bản nào của cấu trúc X.509. Đây là phiên bản của định dạng chứng chỉ, không phải phiên bản phần mềm, phiên bản khóa hay phiên bản chính sách của tổ chức.

X.509 định nghĩa ba phiên bản chính:

| Phiên bản | Giá trị ASN.1 được mã hóa | Đặc điểm |
|---|---:|---|
| v1 | 0 | Các trường cơ bản như số sê-ri, Issuer, Validity, Subject và khóa công khai |
| v2 | 1 | Bổ sung khả năng dùng các định danh duy nhất của Issuer và Subject |
| v3 | 2 | Bổ sung cơ chế extensions, cho phép mô tả mục đích và ràng buộc chứng chỉ linh hoạt |

Trong ASN.1, trường Version có giá trị mặc định là v1. Vì vậy, khi chứng chỉ là v1, trường này có thể không xuất hiện tường minh trong phần mã hóa. Khi đọc một bản dump hoặc công cụ phân tích, cần hiểu cách hiển thị của công cụ: một số công cụ vẫn ghi rõ `Version: 1 (0x0)` dù trường mặc định không được mã hóa thành một phần tử riêng.

### Vì sao v3 phổ biến?

Các chứng chỉ hiện đại thường cần mô tả nhiều thông tin hơn tên chủ thể và khóa công khai. Chẳng hạn:

- Chứng chỉ có phải CA được phép ký chứng chỉ khác hay không.
- Khóa được dùng để ký số, mã hóa khóa hay xác thực máy chủ.
- Tên DNS, địa chỉ IP hoặc định danh bổ sung của chủ thể.
- Cách tìm thông tin thu hồi và thông tin CA phát hành.
- Các ràng buộc về tên, chính sách hoặc đường dẫn chứng thực.

Những thông tin này được biểu diễn qua extensions của v3. Một chứng chỉ v1 hoặc v2 không có trường extensions theo cấu trúc v3. Không nên kết luận rằng v3 tự động an toàn hơn trong mọi trường hợp; giá trị của phiên bản nằm ở khả năng biểu diễn thuộc tính và việc các bên có kiểm tra, thực thi đúng chính sách hay không.

## 4. Trường Serial Number: số sê-ri của chứng chỉ

`serialNumber` là số định danh do CA phát hành gán cho chứng chỉ. Theo hồ sơ chứng chỉ, số sê-ri phải duy nhất trong phạm vi các chứng chỉ do cùng một CA phát hành. Nó không phải số thứ tự toàn cầu duy nhất cho mọi chứng chỉ trên thế giới.

Số sê-ri giúp CA và bên sử dụng tham chiếu đến một chứng chỉ cụ thể, đặc biệt trong các hoạt động:

- Tra cứu thông tin chứng chỉ.
- Công bố danh sách chứng chỉ bị thu hồi (CRL).
- Kiểm tra trạng thái chứng chỉ qua OCSP.
- Ghi nhận và điều tra sự cố.
- Quản lý phát hành, thay thế và thu hồi chứng chỉ.

Số sê-ri được biểu diễn dưới dạng số nguyên dương trong chứng chỉ. Khi hiển thị, công cụ có thể trình bày ở hệ thập phân hoặc hệ thập lục phân. Hai cách biểu diễn khác nhau không có nghĩa là hai số sê-ri khác nhau; cần chuyển đổi đúng giá trị trước khi đối chiếu.

Ví dụ minh họa:

```
Serial Number: 04:7A:21:9C:10:EF
```

Đây chỉ là giá trị minh họa, không đại diện cho một chứng chỉ thật. Khi ghi nhận số sê-ri trong hệ thống, cần lưu cả ngữ cảnh CA phát hành. Cùng một giá trị số sê-ri ở hai CA khác nhau không nhất thiết chỉ đến cùng một chứng chỉ.

Số sê-ri không phải bí mật và không phải bằng chứng độc lập rằng chứng chỉ đáng tin cậy. Biết số sê-ri chỉ giúp xác định chứng chỉ cần tra cứu; vẫn phải xác minh chữ ký và chuỗi chứng thực.

## 5. Trường Signature Algorithm: thuật toán chữ ký

Cấu trúc chứng chỉ có hai vị trí mang thông tin thuật toán chữ ký:

- `signature` bên trong TBSCertificate: mô tả thuật toán CA dự định dùng để ký nội dung chứng chỉ.
- `signatureAlgorithm` ở lớp Certificate bên ngoài: mô tả thuật toán được dùng cho chữ ký thực tế.

Hai trường này phải nhất quán theo quy tắc của hồ sơ chứng chỉ. Nếu thuật toán hoặc tham số không khớp, việc xử lý chứng chỉ có thể bị từ chối.

Một AlgorithmIdentifier thường bao gồm:

- **OID (Object Identifier):** định danh thuật toán hoặc cơ chế mật mã.
- **Parameters:** tham số đi kèm nếu thuật toán yêu cầu; cách mã hóa tham số phụ thuộc OID và tiêu chuẩn.

Ví dụ, một chứng chỉ có thể sử dụng cơ chế chữ ký dựa trên RSA hoặc ECDSA. Việc xác minh cần hiểu đúng OID, tham số và định dạng chữ ký theo tiêu chuẩn tương ứng. Không nên suy ra thuật toán chỉ từ kích thước khóa hoặc tên tệp.

Trường thuật toán chữ ký mô tả cách kiểm tra chữ ký của chứng chỉ. Nó không nhất thiết là thuật toán dùng cho khóa công khai của chủ thể. Ví dụ, CA có thể ký chứng chỉ bằng một thuật toán, trong khi khóa công khai được chứng nhận thuộc một thuật toán khác.

## 6. Trường Issuer: tổ chức phát hành chứng chỉ

`issuer` mô tả tên định danh của CA hoặc thực thể phát hành chứng chỉ. Trường này thường được biểu diễn bằng cấu trúc Distinguished Name (DN), gồm các thuộc tính tên.

Một DN có thể chứa những thành phần như:

| Thuộc tính | Tên thường gặp | Ý nghĩa |
|---|---|---|
| Country | C | Quốc gia hoặc mã quốc gia |
| Organization | O | Tên tổ chức |
| Organizational Unit | OU | Đơn vị hoặc bộ phận |
| Common Name | CN | Tên thường dùng trong DN |
| State or Province | ST | Bang hoặc tỉnh |
| Locality | L | Địa phương hoặc thành phố |

Ví dụ minh họa:

```
Issuer:
  C  = VN
  O  = Example Trust Services
  OU = Issuing CA
  CN = Example Issuing CA 01
```

Tên trên chỉ là dữ liệu giả định để minh họa cách đọc DN. Các thuộc tính có thể xuất hiện theo thứ tự và cách biểu diễn khác nhau tùy định dạng hiển thị; không nên dựa vào chuỗi văn bản đơn thuần để kết luận hai DN chắc chắn giống nhau hoặc khác nhau.

### Issuer có ý nghĩa gì khi xác minh?

Issuer cho biết chứng chỉ khai báo ai là bên phát hành. Người xác minh cần tìm chứng chỉ CA tương ứng và kiểm tra chữ ký trên chứng chỉ đang xét bằng khóa công khai của CA đó. Sau đó, cần tiếp tục xây dựng và xác minh đường dẫn chứng thực đến trust anchor được chấp nhận.

Chỉ đọc thấy tên CA trong trường Issuer không chứng minh CA đó đáng tin cậy. Kẻ tấn công có thể tạo một chứng chỉ tự ký với tên Issuer trông giống CA hợp pháp. Niềm tin phải được thiết lập bằng chữ ký, chuỗi chứng thực và cấu hình trust anchor, không chỉ bằng tên hiển thị.

Trong nhiều trường hợp, trường Issuer của chứng chỉ con phải tương ứng với Subject của chứng chỉ CA ký nó. Tuy nhiên, việc so sánh tên chỉ là một phần của quá trình xây dựng đường dẫn; còn phải kiểm tra chữ ký, ràng buộc CA, thời hạn và các chính sách liên quan.

## 7. Trường Validity: thời hạn hiệu lực

`validity` xác định khoảng thời gian mà chứng chỉ được xem xét là có hiệu lực về mặt thời gian. Trường này gồm hai mốc:

- **notBefore:** thời điểm bắt đầu hiệu lực.
- **notAfter:** thời điểm kết thúc hiệu lực.

Ví dụ minh họa:

```
Validity:
  Not Before: 2026-01-01 00:00:00 UTC
  Not After : 2027-01-01 00:00:00 UTC
```

Đây là khoảng thời gian giả định. Khi kiểm tra chứng chỉ tại một thời điểm, bên xác minh cần đối chiếu thời điểm đánh giá với cả hai mốc. Nếu thời điểm đánh giá nằm ngoài khoảng hiệu lực, chứng chỉ không đáp ứng điều kiện thời hạn theo chính sách thông thường.

Thời gian trong chứng chỉ X.509 được mã hóa theo kiểu ASN.1 phù hợp, phổ biến là UTCTime hoặc GeneralizedTime. Các quy tắc lựa chọn kiểu thời gian và cách biểu diễn được tiêu chuẩn quy định. Công cụ hiển thị thường chuyển thành ngày giờ dễ đọc, nhưng dữ liệu gốc vẫn cần được phân tích theo quy tắc mã hóa chuẩn.

### Những điều cần chú ý về thời hạn

- **Đồng bộ thời gian:** hệ thống xác minh cần có đồng hồ đáng tin cậy. Sai lệch thời gian có thể khiến chứng chỉ hợp lệ bị xem là chưa có hiệu lực hoặc đã hết hạn.
- **Múi giờ:** dữ liệu thời gian của chứng chỉ thường được biểu diễn theo UTC. Không được tự diễn giải thành giờ địa phương mà bỏ qua múi giờ.
- **Hết hạn:** chứng chỉ hết hạn không còn đáp ứng kiểm tra thời hạn thông thường, dù chữ ký mật mã trên chứng chỉ vẫn có thể xác minh được.
- **Thay chứng chỉ:** tổ chức cần lên kế hoạch cấp mới trước khi hết hạn để tránh gián đoạn.
- **Thời điểm ký trong quá khứ:** khi xác minh chữ ký tài liệu lâu dài, việc đánh giá chứng chỉ tại thời điểm ký có thể cần dấu thời gian tin cậy và chính sách lưu bằng chứng riêng. Không được mặc định rằng chỉ vì tài liệu có ngày ký ghi bên trong nên chứng chỉ được coi là hợp lệ tại ngày đó.

Thời hạn là một điều kiện cần trong quá trình xác minh, không phải điều kiện duy nhất. Chứng chỉ còn hạn vẫn có thể đã bị thu hồi, có tên không khớp hoặc không được phép dùng cho mục đích đang xét.

## 8. Trường Subject: chủ thể được chứng chỉ mô tả

`subject` mô tả danh tính hoặc chủ thể mà chứng chỉ đại diện. Tùy loại chứng chỉ, chủ thể có thể là cá nhân, tổ chức, máy chủ, thiết bị, dịch vụ hoặc một thực thể khác.

Subject thường được biểu diễn bằng Distinguished Name. Ví dụ minh họa:

```
Subject:
  C  = VN
  O  = Example Services
  OU = Infrastructure
  CN = service.example.invalid
```

Trong ví dụ này, Subject chứa tên tổ chức, đơn vị và Common Name. Tuy nhiên, không nên mặc định CN luôn là tên máy chủ cần xác minh. Với chứng chỉ máy chủ hiện đại, tên DNS hoặc địa chỉ IP thường được đặt trong Subject Alternative Name (SAN), một extension của X.509 v3. Việc xác minh tên cần tuân theo quy tắc của giao thức và loại định danh, đặc biệt là SAN.

Subject cho biết chứng chỉ được cấp cho ai hoặc thực thể nào theo nội dung đã khai báo và quy trình cấp phát. Nó không tự chứng minh chủ thể đang kiểm soát khóa riêng, cũng không tự xác nhận danh tính ngoài đời thực. Bằng chứng về mối liên kết đó phụ thuộc quy trình xác minh của CA, việc bảo vệ khóa và kiểm tra chứng chỉ của bên nhận.

### Subject rỗng và Subject Alternative Name

Một số chứng chỉ có Subject DN rỗng và đặt danh tính trong SAN. Trong hồ sơ chứng chỉ Internet, trường hợp này có yêu cầu về SAN phải hiện diện và được đánh dấu critical theo quy tắc áp dụng. Vì vậy, khi đọc chứng chỉ, không được kết luận rằng chứng chỉ thiếu danh tính chỉ vì Subject DN trống; cần xem extensions và chính sách xác minh tương ứng.

## 9. Phân biệt Subject và Issuer

Subject và Issuer thường là hai trường dễ bị nhầm lẫn khi mới đọc chứng chỉ.

| Trường | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Subject | Chứng chỉ này mô tả khóa và danh tính của ai? | Máy chủ, thiết bị, người dùng hoặc CA |
| Issuer | Ai phát hành và ký chứng chỉ này? | CA hoặc thực thể cấp chứng chỉ |

Với chứng chỉ đầu cuối của một máy chủ:

- Subject mô tả máy chủ hoặc danh tính dịch vụ.
- Issuer mô tả CA đã ký chứng chỉ đó.

Với chứng chỉ CA trung gian:

- Subject mô tả chính CA trung gian.
- Issuer mô tả CA cấp trên đã ký chứng chỉ trung gian.

Với chứng chỉ CA gốc tự ký:

- Subject và Issuer thường giống nhau.
- Chữ ký có thể được kiểm tra bằng khóa công khai trong chính chứng chỉ.
- Tuy nhiên, chứng chỉ chỉ trở thành trust anchor khi được bên xác minh tin cậy và cấu hình qua một kênh quản trị phù hợp.

Tên Subject và Issuer giống nhau không tự động chứng minh chứng chỉ là gốc tin cậy. Cũng không thể kết luận một chứng chỉ là CA chỉ bằng cách nhìn tên; cần kiểm tra Basic Constraints và các thuộc tính liên quan.

## 10. SubjectPublicKeyInfo: khóa công khai được chứng nhận

`subjectPublicKeyInfo` chứa thuật toán khóa công khai và dữ liệu khóa công khai của Subject. Đây là phần quan trọng kết nối chứng chỉ với cặp khóa mà chủ thể sở hữu.

Cấu trúc khái quát gồm:

- **algorithm:** AlgorithmIdentifier mô tả loại khóa và các tham số liên quan.
- **subjectPublicKey:** dữ liệu khóa công khai được mã hóa theo định dạng của thuật toán.

Ví dụ, khóa công khai có thể thuộc hệ RSA hoặc một hệ đường cong elliptic. Chứng chỉ không chứa khóa riêng. Khóa riêng phải được lưu giữ và bảo vệ riêng bởi chủ thể hoặc hệ thống quản lý khóa.

Cần phân biệt hai loại thuật toán thường xuất hiện:

- Thuật toán trong SubjectPublicKeyInfo cho biết loại khóa công khai của chủ thể.
- Thuật toán chữ ký của Certificate cho biết cơ chế CA dùng để ký chứng chỉ.

Hai thuật toán này có thể khác nhau. Khi xác minh chữ ký của chủ thể, giao thức sẽ sử dụng khóa và thuật toán phù hợp với mục đích; khi xác minh chứng chỉ, bên nhận dùng khóa công khai của Issuer.

## 11. Extensions của X.509 v3

Extensions cho phép chứng chỉ mô tả các thuộc tính và ràng buộc bổ sung. Mỗi extension có định danh OID, cờ critical và giá trị dữ liệu được mã hóa.

Một extension có cấu trúc khái quát:

```
Extension ::= SEQUENCE {
    extnID      OBJECT IDENTIFIER,
    critical    BOOLEAN DEFAULT FALSE,
    extnValue   OCTET STRING
}
```

Cờ `critical` có ý nghĩa quan trọng. Nếu một bên xác minh gặp extension được đánh dấu critical mà không hiểu hoặc không thể xử lý theo tiêu chuẩn, bên đó phải từ chối chứng chỉ. Với extension không critical mà bên xác minh không hiểu, việc xử lý có thể được bỏ qua theo quy tắc áp dụng. Điều này tránh việc hệ thống âm thầm chấp nhận một ràng buộc bảo mật quan trọng mà nó không biết cách thực thi.

Một số extension thường gặp:

| Extension | Vai trò |
|---|---|
| Basic Constraints | Xác định chứng chỉ có đại diện CA hay không; có thể giới hạn độ sâu CA con |
| Key Usage | Giới hạn các mục đích sử dụng khóa như digital signature, key encipherment hoặc key cert sign |
| Extended Key Usage (EKU) | Nêu các mục đích mở rộng như server authentication hoặc client authentication |
| Subject Alternative Name (SAN) | Chứa các định danh bổ sung như DNS name, IP address, email hoặc URI |
| Subject Key Identifier (SKI) | Định danh khóa công khai trong chứng chỉ |
| Authority Key Identifier (AKI) | Hỗ trợ nhận diện khóa của CA phát hành |
| CRL Distribution Points | Cung cấp thông tin vị trí hoặc cơ chế tìm CRL |
| Authority Information Access (AIA) | Có thể chỉ ra nơi lấy chứng chỉ CA phát hành hoặc dịch vụ OCSP |
| Name Constraints | Giới hạn không gian tên mà CA trung gian được phép cấp |
| Certificate Policies | Mô tả chính sách chứng chỉ hoặc OID chính sách áp dụng |

Extensions không thay thế các trường cơ bản. Ví dụ, SAN bổ sung định danh cho Subject; Key Usage và EKU giới hạn mục đích khóa; Basic Constraints giúp xác định vai trò CA. Bên xác minh cần đánh giá các trường và extension cùng nhau.

## 12. Đọc một bản tóm tắt chứng chỉ

Một công cụ phân tích chứng chỉ có thể trình bày các trường dưới dạng văn bản. Ví dụ dưới đây là bản tóm tắt giả định để luyện đọc, không phải chứng chỉ thật:

```
Certificate:
  Version: 3
  Serial Number: 12:34:56:78:9A:BC
  Signature Algorithm: sha256WithRSAEncryption

  Issuer:
    C  = VN
    O  = Example Trust
    CN = Example Issuing CA

  Validity:
    Not Before: 2026-01-01 00:00:00 UTC
    Not After : 2027-01-01 00:00:00 UTC

  Subject:
    O   = Example Service
    CN  = api.example.invalid

  Subject Public Key Info:
    Public Key Algorithm: RSA
    Public-Key Size: 2048 bits

  X509v3 extensions:
    Basic Constraints: critical, CA:FALSE
    Key Usage: Digital Signature
    Extended Key Usage: TLS Web Server Authentication
    Subject Alternative Name:
      DNS: api.example.invalid
```

Có thể đọc bản tóm tắt theo thứ tự:

1. **Version 3:** chứng chỉ có thể sử dụng extensions.
2. **Serial Number:** định danh chứng chỉ trong phạm vi CA phát hành.
3. **Signature Algorithm:** thuật toán CA sử dụng để ký chứng chỉ.
4. **Issuer:** CA được khai báo là bên phát hành.
5. **Validity:** khoảng thời gian chứng chỉ được phép có hiệu lực.
6. **Subject:** danh tính được mô tả trong chứng chỉ.
7. **Subject Public Key Info:** thuật toán và khóa công khai của chủ thể.
8. **Extensions:** các ràng buộc và mục đích sử dụng, bao gồm chứng chỉ không phải CA và định danh DNS.

Dù bản tóm tắt có vẻ hợp lý, vẫn chưa thể kết luận chứng chỉ được chấp nhận. Cần xác minh chữ ký, chuỗi CA, tên mong đợi, thời điểm, thu hồi, thuật toán và chính sách của bên nhận.

## 13. PEM, DER và nội dung chứng chỉ

X.509 xác định cấu trúc dữ liệu; DER và PEM là hai cách thường gặp để lưu hoặc trao đổi chứng chỉ.

- **DER (Distinguished Encoding Rules):** biểu diễn nhị phân ASN.1 có tính xác định. Đây là dạng byte được dùng trong quá trình ký và xác minh cấu trúc chứng chỉ.
- **PEM:** dạng văn bản bao quanh dữ liệu DER được mã hóa Base64, thường có nhãn như `BEGIN CERTIFICATE` và `END CERTIFICATE`.

Một chứng chỉ PEM thường có hình thức:

```
-----BEGIN CERTIFICATE-----
(base64-encoded DER certificate data)
-----END CERTIFICATE-----
```

Phần Base64 chỉ là cách biểu diễn dữ liệu nhị phân để thuận tiện lưu trữ và truyền qua hệ thống văn bản. Nó không mã hóa bí mật và không tạo chữ ký. Bất kỳ ai có tệp PEM đều có thể giải mã Base64 để lấy chứng chỉ công khai.

Một tệp có phần mở rộng `.pem` không nhất thiết chỉ chứa một chứng chỉ; nó có thể chứa nhiều khối PEM hoặc dữ liệu khác. Cần kiểm tra nhãn và nội dung thực tế thay vì dựa vào phần mở rộng tệp. Chứng chỉ DER và PEM có thể biểu diễn cùng một chứng chỉ, nhưng byte của hai tệp khác nhau do cách mã hóa.

## 14. Quy trình kiểm tra các trường trước khi tin cậy chứng chỉ

Khi tiếp nhận chứng chỉ, hãy kiểm tra theo một trình tự có hệ thống:

1. **Phân tích định dạng:** xác nhận dữ liệu có thể được giải mã thành cấu trúc chứng chỉ X.509 hợp lệ.
2. **Đọc Version và Extensions:** xác định phiên bản, các extension hiện diện và khả năng xử lý các extension critical.
3. **Ghi nhận Serial Number:** xác định số sê-ri cùng Issuer để có thể tra cứu, kiểm toán hoặc kiểm tra thu hồi.
4. **Kiểm tra Issuer và đường dẫn:** tìm CA phát hành, xác minh chữ ký chứng chỉ và xây dựng đường dẫn đến trust anchor.
5. **Kiểm tra Validity:** đối chiếu notBefore/notAfter với thời điểm đánh giá và đồng hồ tin cậy.
6. **Kiểm tra Subject và SAN:** đối chiếu định danh với thực thể mà ứng dụng mong đợi.
7. **Kiểm tra khóa công khai:** xác định thuật toán, tham số và kích thước khóa có đáp ứng chính sách hay không.
8. **Kiểm tra Key Usage, EKU và Basic Constraints:** xác nhận chứng chỉ được phép dùng cho mục đích đang thực hiện và vai trò CA phù hợp.
9. **Kiểm tra trạng thái thu hồi:** sử dụng CRL, OCSP hoặc chính sách được tổ chức quy định.
10. **Đánh giá chính sách:** xem xét thuật toán, mục đích, nguồn tin cậy, thời hạn, phiên bản và yêu cầu nghiệp vụ.

Không có một trường đơn lẻ nào đủ để quyết định chấp nhận chứng chỉ. Ví dụ, chứng chỉ có thời hạn hợp lệ nhưng sai tên máy chủ vẫn phải bị từ chối trong xác thực máy chủ. Chứng chỉ có Subject và Issuer đúng tên nhưng chữ ký không hợp lệ cũng không đáng tin cậy. Chứng chỉ có chữ ký hợp lệ nhưng extension critical không được hiểu cũng không được âm thầm chấp nhận.

## 15. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Version 3 là phiên bản thứ ba của phần mềm | Đây là phiên bản cấu trúc chứng chỉ X.509 |
| Serial Number là số duy nhất trên toàn cầu | Nó cần duy nhất trong phạm vi CA phát hành |
| Issuer là người sở hữu khóa công khai | Issuer là bên phát hành/ký chứng chỉ; Subject là chủ thể được mô tả |
| Subject luôn là tên máy chủ trong CN | Tên máy chủ hiện đại thường được xác minh qua SAN theo quy tắc áp dụng |
| Chứng chỉ còn hạn chắc chắn đáng tin | Còn phải kiểm tra chữ ký, chuỗi, tên, mục đích và thu hồi |
| Chữ ký chứng chỉ hợp lệ nghĩa là CA được tin cậy | Cần đường dẫn đến trust anchor đã được chấp nhận |
| Chứng chỉ chứa cả khóa công khai và khóa riêng | Chứng chỉ chỉ chứa khóa công khai; khóa riêng được bảo vệ riêng |
| PEM là một dạng mã hóa bí mật | PEM thường chỉ là Base64 của dữ liệu DER có nhãn |
| Subject và Issuer giống nhau luôn là gốc tin cậy | Chỉ có thể là chứng chỉ tự ký; việc tin cậy phụ thuộc cấu hình trust anchor |
| Extensions chỉ là thông tin phụ có thể bỏ qua | Extension critical không xử lý được có thể khiến chứng chỉ phải bị từ chối |

## 16. Tình huống luyện tập

**Tình huống 1: Số sê-ri giống nhau**

Hai chứng chỉ từ hai CA khác nhau có cùng giá trị Serial Number. Có thể kết luận đây là cùng một chứng chỉ không?

Không. Số sê-ri được quản lý trong phạm vi CA phát hành. Cần xem Issuer và xác minh nội dung chứng chỉ để xác định đúng đối tượng.

**Tình huống 2: Chứng chỉ còn thời hạn nhưng sai tên**

Một chứng chỉ máy chủ chưa hết hạn và chữ ký CA hợp lệ, nhưng SAN không chứa tên máy chủ mà người dùng đang truy cập. Có nên chấp nhận không?

Không, nếu mục đích là xác thực đúng máy chủ đó. Thời hạn và chữ ký hợp lệ không thay thế kiểm tra định danh.

**Tình huống 3: Subject rỗng**

Một chứng chỉ có Subject DN rỗng nhưng SAN chứa định danh cần thiết. Có thể kết luận chứng chỉ không có chủ thể không?

Không thể kết luận chỉ từ Subject DN. Cần kiểm tra SAN và quy tắc áp dụng cho trường hợp Subject rỗng, bao gồm yêu cầu critical trong hồ sơ chứng chỉ liên quan.

**Tình huống 4: Issuer có tên giống CA tin cậy**

Một chứng chỉ ghi Issuer là tên của một CA phổ biến, nhưng chữ ký không xác minh được bằng khóa công khai của CA đó. Có thể tin chứng chỉ không?

Không. Tên Issuer chỉ là thông tin khai báo. Chữ ký và đường dẫn chứng thực phải được xác minh.

**Tình huống 5: Chứng chỉ v3 có extension critical lạ**

Bên xác minh gặp một extension critical mà nó không hỗ trợ. Có thể bỏ qua và tiếp tục không?

Không. Theo quy tắc xử lý extension, nếu không thể nhận biết và thực thi extension critical, chứng chỉ phải bị từ chối.

## 17. Quy trình ghi nhớ khi đọc chứng chỉ

Khi đọc một chứng chỉ X.509, có thể dùng năm câu hỏi để định hướng:

1. **Đây là cấu trúc nào?** Xác định Version, định dạng ASN.1 và cách biểu diễn DER/PEM.
2. **Chứng chỉ nhận diện điều gì?** Đọc Subject, SAN và SubjectPublicKeyInfo để biết chủ thể và khóa công khai.
3. **Ai đã phát hành?** Đọc Issuer, Serial Number và thuật toán chữ ký; sau đó xác minh đường dẫn CA.
4. **Khi nào và dùng vào việc gì?** Đọc Validity, Key Usage, EKU, Basic Constraints và các extensions khác.
5. **Có đủ điều kiện tin cậy không?** Kiểm tra chữ ký, trust anchor, danh tính, thời hạn, thu hồi, thuật toán và chính sách.

Các trường Version, Serial Number, Subject, Issuer và Validity tạo nên nền tảng để nhận diện và diễn giải chứng chỉ. Tuy nhiên, chứng chỉ chỉ có ý nghĩa bảo mật khi các bên hiểu đúng cấu trúc, xác minh chữ ký và áp dụng đầy đủ chính sách tin cậy. Đọc được nội dung chứng chỉ là bước đầu; quyết định chấp nhận phải dựa trên toàn bộ đường dẫn và ngữ cảnh xác thực.
