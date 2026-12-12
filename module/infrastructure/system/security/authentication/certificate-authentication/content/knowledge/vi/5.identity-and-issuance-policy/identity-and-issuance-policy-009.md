# Ràng buộc hồ sơ chứng chỉ với SAN, Key Usage và Extended Key Usage

Chứng chỉ số không chỉ gắn một khóa công khai với danh tính. Nó còn mô tả khóa và danh tính đó được phép dùng trong những ngữ cảnh nào. Trong chứng chỉ X.509, Subject Alternative Name (SAN), Key Usage (KU) và Extended Key Usage (EKU) là những trường quan trọng để xác định danh tính và giới hạn mục đích sử dụng. Một hồ sơ cấp chứng chỉ (certificate profile) kết hợp các trường này với chính sách xác minh danh tính, loại chủ thể, thời hạn và các ràng buộc khác.

Nếu cấp chứng chỉ với SAN sai, bên nhận có thể xác thực nhầm tên dịch vụ. Nếu Key Usage hoặc Extended Key Usage quá rộng, một khóa có thể được chấp nhận cho mục đích ngoài dự kiến. Nếu các trường không phù hợp với nhau, chứng chỉ có thể bị từ chối hoặc tạo ra cách diễn giải không nhất quán giữa các bên xác minh.

Bài học này trình bày các nguyên tắc hồ sơ chứng chỉ ở mức bảo mật tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Hồ sơ chứng chỉ là gì?

Hồ sơ chứng chỉ xác định một tập quy tắc cho loại chứng chỉ cụ thể. Hồ sơ thường quy định:

- Loại chủ thể được cấp chứng chỉ: máy chủ, người dùng, thiết bị, dịch vụ, CA hoặc một mục đích chuyên biệt.
- Những thông tin danh tính phải được xác minh và cách thể hiện chúng trong Subject hoặc SAN.
- Thuật toán, loại khóa và mức độ mạnh tối thiểu được chấp nhận.
- Các extension bắt buộc, tùy chọn hoặc bị cấm, bao gồm Basic Constraints, Key Usage và Extended Key Usage.
- Thời hạn, chính sách cấp mới, thu hồi và các yêu cầu quản lý khóa.
- Bằng chứng cần thu thập trước khi phát hành và cách bên nhận xác minh chứng chỉ.

Hồ sơ giúp CA cấp chứng chỉ nhất quán và giúp bên sử dụng hiểu rõ chứng chỉ đại diện cho danh tính nào, trong phạm vi nào. Chứng chỉ hợp lệ về chữ ký vẫn có thể không phù hợp với mục đích của một kết nối nếu profile, SAN, KU hoặc EKU không khớp.

Ví dụ, chứng chỉ máy chủ cho `payments.example.org` cần thể hiện đúng tên dịch vụ trong SAN và được phép dùng cho xác thực máy chủ. Một chứng chỉ CA cần có ràng buộc CA trong Basic Constraints và quyền ký chứng chỉ trong Key Usage. Hai loại chứng chỉ này không nên dùng chung một profile chỉ vì cả hai đều chứa khóa công khai.

## 2. Subject và Subject Alternative Name

Trong X.509, trường Subject mô tả chủ thể của chứng chỉ bằng một tên phân biệt (Distinguished Name - DN). SAN là extension cho phép ghi một hoặc nhiều tên thay thế hoặc định danh khác gắn với chủ thể. Với nhiều loại chứng chỉ hiện đại, SAN là nơi quan trọng để biểu diễn tên mà bên xác minh thực sự cần đối chiếu.

SAN có thể chứa nhiều loại giá trị trong cấu trúc `GeneralName`, ví dụ:

| Loại SAN | Dữ liệu được biểu diễn | Ví dụ khái niệm |
| --- | --- | --- |
| `dNSName` | Tên DNS | `api.example.org` |
| `iPAddress` | Địa chỉ IP | `192.0.2.15` hoặc địa chỉ IPv6 |
| `uniformResourceIdentifier` | URI | `spiffe://example.org/service/payments` |
| `rfc822Name` | Địa chỉ thư điện tử | `operator@example.org` |
| `directoryName` | Tên phân biệt X.500 | Danh tính tổ chức hoặc chủ thể theo cấu trúc DN |
| `otherName` | Định danh theo kiểu mở rộng | Một định danh workload theo quy ước được thống nhất |

Các loại SAN không thể tùy ý thay thế nhau. Nếu cần xác minh một tên DNS, bên xác minh phải đối chiếu với `dNSName`; một chuỗi trông giống tên miền trong `commonName` hoặc URI không tự động thay thế cho DNS SAN. Nếu kết nối bằng địa chỉ IP, chứng chỉ cần có giá trị `iPAddress` phù hợp theo chính sách xác minh.

### 2.1. SAN cho chứng chỉ máy chủ

Giả sử một dịch vụ được truy cập bằng các tên:

- `api.example.org`
- `payments.example.org`

Nếu cùng một chứng chỉ được phép đại diện cho cả hai tên, profile có thể yêu cầu cả hai giá trị `dNSName` trong SAN. Khi bên xác minh kết nối đến `payments.example.org`, nó phải kiểm tra tên đích khớp với một tên DNS được chứng nhận theo quy tắc so khớp áp dụng.

Ví dụ minh họa nội dung SAN:

```text
Subject:
  CN = Example Service

Subject Alternative Name:
  DNS:api.example.org
  DNS:payments.example.org
```

Subject trong ví dụ chỉ cung cấp tên mô tả. Việc xác minh tên máy chủ dựa trên SAN và quy tắc của giao thức/ứng dụng. Không nên dựa vào CN như phương án dự phòng mặc định khi SAN thiếu hoặc không khớp.

### 2.2. Tên wildcard và phạm vi tên

Một SAN có thể dùng wildcard theo các quy tắc của loại ứng dụng và chính sách xác minh. Ví dụ `*.example.org` thường được dùng để đại diện cho một nhãn con trực tiếp, nhưng không nên giả định nó đại diện cho mọi cấp tên hoặc mọi tên có hậu tố giống nhau. Cách so khớp phải tuân theo quy tắc xác minh tên được áp dụng; profile cấp phát cần giới hạn wildcard để tránh cấp quyền đại diện quá rộng.

Không nên cấp wildcard chỉ vì việc vận hành thuận tiện. Cần xác định ai có quyền kiểm soát toàn bộ phạm vi tên được wildcard bao phủ, liệu các dịch vụ có cùng mức độ tin cậy hay không, và hậu quả nếu khóa riêng bị lộ. Một chứng chỉ wildcard có thể làm tăng phạm vi mạo danh nếu nhiều hệ thống dùng chung khóa.

### 2.3. SAN cho người dùng, thiết bị và workload

SAN không chỉ dành cho DNS. Một tổ chức có thể dùng `rfc822Name`, URI, `directoryName` hoặc `otherName` để biểu diễn định danh người dùng, thiết bị hoặc workload. Điều kiện quan trọng là bên cấp và bên xác minh phải thống nhất kiểu định danh, quy tắc chuẩn hóa và nguồn dữ liệu được tin cậy.

Ví dụ, một URI định danh workload cần có namespace và quy tắc cấp phát được kiểm soát. Nếu bất kỳ chủ thể nào cũng có thể yêu cầu một URI thuộc namespace của hệ thống nhạy cảm, SAN không còn phản ánh danh tính đáng tin cậy. CA phải xác minh quyền sở hữu hoặc quyền được gán định danh trước khi cấp.

## 3. Key Usage: giới hạn thao tác mật mã

Key Usage là extension X.509 biểu thị những thao tác mật mã mà khóa công khai trong chứng chỉ được phép phục vụ. Bên xác minh cần kiểm tra KU khi quyết định có chấp nhận chứng chỉ cho một thao tác cụ thể hay không.

Các bit Key Usage phổ biến gồm:

| Bit | Ý nghĩa tổng quát |
| --- | --- |
| `digitalSignature` | Dùng khóa để xác minh chữ ký số trong các mục đích phù hợp. |
| `contentCommitment` (trước đây thường gọi `nonRepudiation`) | Chỉ ra mục đích cam kết nội dung theo chính sách và ngữ cảnh áp dụng. |
| `keyEncipherment` | Dùng khóa để bảo vệ hoặc mã hóa khóa khác trong những cơ chế hỗ trợ. |
| `dataEncipherment` | Dùng khóa trực tiếp cho mã hóa dữ liệu; hiếm khi là lựa chọn phù hợp trong nhiều kiến trúc hiện đại. |
| `keyAgreement` | Tham gia thỏa thuận khóa. |
| `keyCertSign` | Dùng để xác minh chữ ký trên chứng chỉ do CA phát hành. |
| `cRLSign` | Dùng để xác minh chữ ký trên CRL. |
| `encipherOnly` | Giới hạn một chiều cho một số cơ chế thỏa thuận khóa; chỉ có ý nghĩa khi `keyAgreement` được đặt. |
| `decipherOnly` | Giới hạn một chiều tương ứng; chỉ có ý nghĩa khi `keyAgreement` được đặt. |

KU là tập quyền của khóa theo chứng chỉ, không phải danh sách quyền truy cập tài nguyên nghiệp vụ. Ví dụ, `digitalSignature` không có nghĩa chủ thể được phép ký mọi tài liệu trong tổ chức; nó chỉ nói khóa có thể được dùng cho thao tác chữ ký theo profile và chính sách phù hợp.

### 3.1. Ví dụ Key Usage theo loại chứng chỉ

| Loại chứng chỉ | Key Usage thường gặp | Lý do |
| --- | --- | --- |
| Máy chủ TLS hiện đại dùng chữ ký trong bắt tay | `digitalSignature` | Khóa riêng chứng minh kiểm soát khóa trong quá trình xác thực. |
| CA phát hành chứng chỉ | `keyCertSign`, thường cả `cRLSign` nếu CA ký CRL | Khóa CA xác minh chữ ký chứng chỉ và/hoặc CRL. |
| Người dùng ký tài liệu | `digitalSignature`, có thể `contentCommitment` theo chính sách | Mục đích ký được giới hạn rõ trong profile. |
| Cơ chế cũ dùng RSA key transport | Có thể cần `keyEncipherment` | Chỉ áp dụng khi giao thức và thuật toán thực sự dùng thao tác đó. |
| Thiết lập khóa bằng cơ chế thỏa thuận | `keyAgreement` | Khóa tham gia thỏa thuận bí mật chung. |

Các giá trị trong bảng là ví dụ định hướng, không phải cấu hình bắt buộc cho mọi hệ thống. Cần đối chiếu giao thức, thuật toán và tiêu chuẩn áp dụng. Không nên đánh dấu tất cả bit chỉ để tránh lỗi tương thích; KU quá rộng làm giảm hiệu quả của việc giới hạn mục đích sử dụng.

## 4. Extended Key Usage: giới hạn mục đích sử dụng

Extended Key Usage (EKU) bổ sung mức phân loại mục đích sử dụng cao hơn. Trong khi KU mô tả thao tác mật mã, EKU thường xác định chứng chỉ được dùng cho vai trò hoặc dịch vụ nào.

Một số mục đích EKU thường gặp:

| Tên mục đích | OID | Vai trò thường gặp |
| --- | --- | --- |
| `serverAuth` | `1.3.6.1.5.5.7.3.1` | Xác thực máy chủ TLS. |
| `clientAuth` | `1.3.6.1.5.5.7.3.2` | Xác thực máy khách TLS. |
| `codeSigning` | `1.3.6.1.5.5.7.3.3` | Xác minh chữ ký mã hoặc phần mềm. |
| `emailProtection` | `1.3.6.1.5.5.7.3.4` | Bảo vệ thư điện tử theo cơ chế phù hợp. |
| `timeStamping` | `1.3.6.1.5.5.7.3.8` | Ký token dấu thời gian. |
| `OCSPSigning` | `1.3.6.1.5.5.7.3.9` | Ký phản hồi OCSP theo điều kiện của giao thức. |

EKU có thể chứa một hoặc nhiều mục đích. Nếu extension này có mặt, chứng chỉ chỉ nên được chấp nhận cho những mục đích được chỉ ra và được chính sách bên xác minh cho phép. Nếu không có EKU, việc không giới hạn bởi EKU không có nghĩa chứng chỉ được phép dùng cho mọi mục đích; các giới hạn khác và chính sách vẫn áp dụng.

OID `anyExtendedKeyUsage` không nên được hiểu là quyền vượt qua mọi chính sách. Một bên xác minh có thể yêu cầu EKU cụ thể hoặc từ chối chứng chỉ chỉ có EKU tổng quát. Profile nên chỉ định các mục đích cụ thể cần thiết thay vì cấp phạm vi rộng không cần thiết.

## 5. Kết hợp SAN, Key Usage và Extended Key Usage

Ba thành phần này trả lời các câu hỏi khác nhau:

| Thành phần | Câu hỏi chính |
| --- | --- |
| SAN | Chứng chỉ đại diện cho tên hoặc định danh nào? |
| Key Usage | Khóa trong chứng chỉ được phép thực hiện những loại thao tác mật mã nào? |
| Extended Key Usage | Chứng chỉ được chỉ định cho mục đích hoặc vai trò nào? |

Bên xác minh phải kết hợp các điều kiện này. Chứng chỉ máy chủ cần có SAN khớp tên dịch vụ, KU cho phép thao tác chữ ký hoặc cơ chế khóa mà giao thức yêu cầu, và EKU cho phép `serverAuth` nếu profile yêu cầu EKU đó. Nếu SAN đúng nhưng EKU chỉ cho `clientAuth`, chứng chỉ không phù hợp để xác thực máy chủ theo profile tương ứng.

Tương tự, một chứng chỉ CA cần được kiểm tra Basic Constraints để xác định `CA=TRUE`, đồng thời KU cần có `keyCertSign` khi CA được dùng để ký chứng chỉ. Chỉ có `keyCertSign` mà thiếu các ràng buộc CA phù hợp không đủ để biến chứng chỉ đầu cuối thành CA.

### 5.1. Ví dụ profile cho một máy chủ

Một profile minh họa cho máy chủ API có thể quy định:

```text
Loại chứng chỉ: TLS server
Subject: tên tổ chức hoặc định danh mô tả theo chính sách
SAN:
  DNS: api.example.org
  DNS: payments.example.org
Basic Constraints:
  CA: FALSE
Key Usage:
  digitalSignature
Extended Key Usage:
  serverAuth
```

Nếu giao thức hoặc loại khóa yêu cầu thao tác khác, profile phải điều chỉnh KU theo tiêu chuẩn tương ứng. Không sao chép nguyên profile này cho mọi chứng chỉ máy chủ, vì yêu cầu có thể khác theo thuật toán, giao thức và chính sách xác minh.

### 5.2. Ví dụ profile cho CA trung gian

Một CA trung gian có thể có profile như sau:

```text
Loại chứng chỉ: CA trung gian
Basic Constraints:
  CA: TRUE
  pathLenConstraint: theo chính sách phân cấp
Key Usage:
  keyCertSign
  cRLSign (nếu CA ký CRL)
Extended Key Usage:
  theo chính sách CA và ràng buộc của hệ thống
```

`pathLenConstraint` giới hạn số CA trung gian có thể xuất hiện bên dưới CA đó trong đường dẫn. Nếu CA được giới hạn cho một miền hoặc loại chứng chỉ nhất định, profile và các name/policy constraints liên quan cũng cần được xem xét. EKU trên CA có thể hạn chế mục đích của các chứng chỉ trong đường dẫn theo quy tắc xác minh; cần thiết kế và kiểm thử cẩn thận để tránh vô tình mở rộng hoặc chặn mục đích.

## 6. Tính nhất quán giữa Key Usage và Extended Key Usage

KU và EKU cần được thiết kế để không mâu thuẫn. Ví dụ, một chứng chỉ có EKU `serverAuth` nhưng KU không cho phép thao tác mật mã mà giao thức yêu cầu sẽ không thể sử dụng thành công cho mục đích đó. Ngược lại, KU có `digitalSignature` nhưng EKU chỉ có `codeSigning` không nên được chấp nhận làm chứng chỉ máy chủ TLS nếu bên xác minh tuân thủ giới hạn EKU.

Một số quy tắc cần ghi nhớ:

- Khi cả KU và EKU đều hiện diện, cả hai phải cho phép mục đích đang thực hiện.
- Nếu KU hiện diện, bên xác minh phải kiểm tra các bit liên quan; không suy ra quyền từ thuật toán khóa đơn thuần.
- Nếu EKU hiện diện, bên xác minh phải đối chiếu mục đích cần dùng với OID được liệt kê và chính sách của mình.
- Không đặt bit KU không cần thiết chỉ để chứng chỉ hoạt động trong nhiều ngữ cảnh.
- Không thêm nhiều EKU không liên quan nhằm biến một chứng chỉ thành chứng chỉ dùng chung cho mọi vai trò.
- Với các extension được đánh dấu critical, bên xác minh không hiểu hoặc không hỗ trợ extension đó phải xử lý theo quy tắc X.509 và chính sách; không được âm thầm bỏ qua ràng buộc quan trọng.

RFC 5280 khuyến nghị Key Usage được đánh dấu critical khi có mặt và khuyến nghị EKU thường không critical. Tuy nhiên, bên phát hành cần tuân theo profile và yêu cầu giao thức cụ thể. Criticality không thay thế việc kiểm tra nội dung extension.

## 7. Quy trình xác minh danh tính trước khi đưa vào SAN

SAN chỉ có giá trị khi CA đã xác minh quyền của người yêu cầu đối với định danh đó. Quy trình cấp phát cần gắn mỗi loại SAN với một nguồn xác minh thích hợp.

Ví dụ:

| Loại định danh | Bằng chứng hoặc kiểm tra có thể cần |
| --- | --- |
| Tên DNS công khai | Kiểm soát DNS, phản hồi thử thách hoặc quy trình xác minh tên theo chính sách CA. |
| Tên DNS nội bộ | Hồ sơ quản lý tên nội bộ, chủ sở hữu dịch vụ và phê duyệt của đơn vị quản trị. |
| Địa chỉ IP | Bằng chứng quyền quản lý hoặc phân bổ địa chỉ trong phạm vi được chứng nhận. |
| Địa chỉ thư điện tử | Kiểm soát hộp thư hoặc quy trình xác minh danh tính người dùng. |
| Định danh thiết bị | Hồ sơ tài sản, quyền sở hữu thiết bị và quy trình đăng ký được phê duyệt. |
| URI workload | Quyền cấp định danh trong namespace và bằng chứng workload thuộc phạm vi quản trị. |

CA không nên chỉ tin chuỗi SAN do người yêu cầu tự khai báo. Cần xác minh bằng nguồn độc lập, giới hạn quyền yêu cầu theo vai trò và ghi nhận ai phê duyệt. Nếu một dịch vụ được đổi chủ hoặc tên DNS được chuyển sang tổ chức khác, chứng chỉ cũ cần được đánh giá và có thể phải thu hồi.

## 8. Hồ sơ cấp chứng chỉ theo vai trò

Một tổ chức thường có nhiều loại chủ thể. Dùng profile riêng giúp tránh cấp chứng chỉ có phạm vi quá rộng:

| Vai trò | SAN hoặc danh tính | KU / EKU định hướng |
| --- | --- | --- |
| Máy chủ dịch vụ | DNS SAN hoặc định danh dịch vụ | KU theo giao thức; EKU `serverAuth`. |
| Máy khách hoặc workload | URI, DNS hoặc định danh thiết bị theo chính sách | KU theo giao thức; EKU `clientAuth` nếu xác thực máy khách TLS. |
| Người ký tài liệu | Danh tính cá nhân/tổ chức đã xác minh | KU `digitalSignature`, EKU theo mục đích ký được chấp nhận. |
| CA trung gian | Danh tính CA | Basic Constraints `CA=TRUE`; KU `keyCertSign`, có thể `cRLSign`. |
| Responder OCSP | Danh tính responder | EKU `OCSPSigning` cùng các điều kiện ủy quyền phù hợp. |

Không phải mọi chứng chỉ người dùng đều cần cùng EKU, và không phải mọi dịch vụ đều nên dùng cùng chứng chỉ cho cả xác thực máy chủ lẫn máy khách. Nếu một khóa được dùng cho nhiều vai trò, việc thu hồi, phân quyền, điều tra và giới hạn tác động khi khóa bị lộ trở nên khó khăn hơn.

## 9. Hậu quả khi profile quá rộng hoặc không nhất quán

Một profile cấp quá nhiều SAN, KU hoặc EKU có thể mở rộng phạm vi mạo danh hoặc sử dụng sai khóa:

- SAN chứa tên mà chủ thể không kiểm soát có thể cho phép chứng chỉ đại diện sai dịch vụ.
- Wildcard quá rộng có thể bao phủ những dịch vụ có chủ sở hữu và mức độ nhạy cảm khác nhau.
- KU có nhiều bit không cần thiết làm khóa có thể được dùng cho các thao tác ngoài mục đích dự kiến.
- EKU liệt kê cả `serverAuth`, `clientAuth` và `codeSigning` mà không có nhu cầu rõ ràng làm một chứng chỉ được chấp nhận trong nhiều vai trò.
- Thiếu Basic Constraints hoặc cấu hình CA không phù hợp có thể làm sai cách xử lý chứng chỉ trong đường dẫn.
- Không đồng bộ profile giữa CA và bên xác minh có thể khiến một bên phát hành chứng chỉ mà bên kia hiểu khác hoặc từ chối.

Nguyên tắc thiết kế là cấp đúng danh tính, đúng mục đích và đúng phạm vi tối thiểu. Một chứng chỉ chuyên biệt thường dễ quản lý và thu hồi hơn một chứng chỉ đa năng có nhiều quyền không cần thiết.

## 10. Vòng đời và thay đổi profile

Profile không phải cấu hình cố định mãi mãi. Khi tên dịch vụ, chủ sở hữu, thuật toán hoặc yêu cầu nghiệp vụ thay đổi, CA và bên xác minh cần đánh giá lại profile.

Quy trình quản lý thay đổi nên gồm:

1. Xác định lý do thay đổi và phạm vi chứng chỉ bị ảnh hưởng.
2. Kiểm tra nguồn xác minh SAN và quyền yêu cầu định danh.
3. Đánh giá lại KU, EKU, Basic Constraints và các extension liên quan.
4. Xác nhận giao thức và các bên xác minh hiểu profile mới theo cùng cách.
5. Cấp mới chứng chỉ theo profile được phê duyệt; thu hồi chứng chỉ cũ nếu không còn phù hợp hoặc có rủi ro.
6. Theo dõi lỗi xác minh và các trường hợp chứng chỉ cũ còn được sử dụng.
7. Lưu hồ sơ phiên bản profile, người phê duyệt và thời điểm có hiệu lực.

Nếu một chứng chỉ được cấp trước đây với EKU quá rộng, chỉ cập nhật profile cho các lần phát hành mới không làm thay đổi chứng chỉ đã tồn tại. Cần xác định có phải thu hồi và cấp lại các chứng chỉ cũ hay không.

## 11. Danh sách kiểm tra khi phát hành và xác minh

Trước khi phát hành hoặc chấp nhận chứng chỉ, hãy kiểm tra:

1. Profile có xác định rõ loại chủ thể và mục đích chứng chỉ không?
2. Mọi giá trị SAN có được xác minh bằng nguồn phù hợp và có nằm trong phạm vi chủ thể kiểm soát không?
3. Tên DNS, địa chỉ IP, URI hoặc định danh khác được đặt đúng loại GeneralName không?
4. Bên xác minh có đối chiếu danh tính đích với SAN theo quy tắc phù hợp không?
5. Key Usage chỉ chứa các thao tác mật mã cần thiết cho vai trò không?
6. Extended Key Usage có chỉ định đúng mục đích và không mở rộng không cần thiết không?
7. Nếu cả KU và EKU có mặt, chúng có nhất quán với nhau và với giao thức không?
8. Basic Constraints và các giới hạn CA có phù hợp với vai trò không?
9. Chính sách về extension critical, thuật toán, thời hạn và thu hồi có được tuân thủ không?
10. Thay đổi profile có quy trình phiên bản, phê duyệt, cấp lại và thu hồi chứng chỉ cũ không?

SAN xác định tên hoặc định danh mà chứng chỉ đại diện; Key Usage giới hạn thao tác của khóa; Extended Key Usage giới hạn mục đích sử dụng chứng chỉ. Hồ sơ cấp chứng chỉ kết hợp ba thành phần này với quy trình xác minh danh tính và chính sách tin cậy. Khi CA cấp đúng phạm vi và bên xác minh kiểm tra đầy đủ, chứng chỉ sẽ thể hiện rõ ai hoặc dịch vụ nào đang được xác thực, khóa được dùng vào việc gì và những mục đích nào phải bị từ chối.
