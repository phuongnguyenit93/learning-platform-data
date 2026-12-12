# Phần mở rộng và ý nghĩa của thuộc tính critical

Chứng chỉ X.509 phiên bản 3 có thể mang các phần mở rộng (extensions) để mô tả mục đích sử dụng khóa, tên định danh, giới hạn của tổ chức phát hành, chính sách chứng chỉ và nhiều thông tin phục vụ xác thực. Mỗi phần mở rộng được nhận diện bằng một mã định danh đối tượng (Object Identifier – OID), có giá trị dữ liệu riêng và một thuộc tính boolean tên là `critical`.

Thuộc tính `critical` quyết định cách bên xác thực phải xử lý phần mở rộng mà nó không nhận biết hoặc không thể áp dụng. Nếu một phần mở rộng được đánh dấu critical mà bên xác thực không hiểu hoặc không thể xử lý đúng, chứng chỉ phải bị từ chối trong quá trình xác thực đường dẫn. Nếu phần mở rộng không critical, một triển khai có thể bỏ qua phần mở rộng không nhận biết đó, tùy theo chính sách. Quy tắc này giúp bổ sung khả năng mở rộng cho X.509 mà vẫn bảo vệ các ràng buộc bảo mật quan trọng.

Bài học thuộc module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION` và chương `Cấu trúc chứng chỉ X.509`. Nội dung trình bày các nguyên tắc X.509 và PKI ở mức bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, người học có thể:

- Giải thích cấu trúc của một phần mở rộng X.509 và vai trò của OID, `critical`, `extnValue`.
- Phân biệt phần mở rộng critical với non-critical.
- Giải thích cách xử lý phần mở rộng không được nhận biết trong quá trình xác thực chứng chỉ.
- Nhận diện các phần mở rộng phổ biến và ảnh hưởng của chúng tới danh tính, mục đích sử dụng khóa, giới hạn CA và chính sách.
- Đánh giá lỗi cấu hình criticality và xây dựng các trường hợp kiểm thử phù hợp.

## 1. Vì sao chứng chỉ cần phần mở rộng?

Các trường cơ bản của chứng chỉ X.509 cung cấp thông tin như chủ thể, tổ chức phát hành, khóa công khai, thời hạn hiệu lực và chữ ký. Tuy nhiên, các hệ thống xác thực cần nhiều thông tin hơn để quyết định một chứng chỉ có phù hợp với vai trò đang xét hay không.

Ví dụ:

- Chứng chỉ có đại diện cho một CA được phép phát hành chứng chỉ khác không?
- Khóa công khai được phép dùng để ký, mã hóa hoặc thực hiện mục đích nào?
- Chứng chỉ đại diện cho tên miền, dịch vụ hoặc định danh nào?
- Một CA được phép cấp chứng chỉ cho những miền tên nào?
- Chứng chỉ tuân theo chính sách phát hành nào?
- Bên kiểm tra có thể tìm thông tin thu hồi hoặc thông tin của CA phát hành ở đâu?

Phần mở rộng cho phép bổ sung các thông tin này mà không cần thay đổi cấu trúc trường cơ bản cho mọi nhu cầu mới. Mỗi extension có một OID xác định loại dữ liệu và quy tắc diễn giải. Bên kiểm tra dùng OID để biết cách giải mã và áp dụng nội dung của phần mở rộng.

Các phần mở rộng không phải ghi chú tùy ý. Một số extension ảnh hưởng trực tiếp đến việc xây dựng và xác thực đường dẫn chứng chỉ. Ví dụ, Basic Constraints xác định chứng chỉ có đại diện cho CA hay không; Name Constraints giới hạn tên mà CA cấp dưới được phép chứng nhận; Key Usage giới hạn mục đích sử dụng khóa.

Nếu một hệ thống đọc chứng chỉ nhưng bỏ qua các ràng buộc cần thiết, nó có thể chấp nhận một chứng chỉ trong tình huống mà chính sách PKI dự định từ chối. Vì vậy, việc hiểu extension và criticality là một phần của xác thực chứng chỉ, không chỉ là công việc phân tích định dạng.

## 2. Cấu trúc của một phần mở rộng

Trong chứng chỉ X.509 v3, trường extensions nằm trong phần dữ liệu được CA ký của chứng chỉ. Theo mô hình ASN.1 của X.509/PKIX, mỗi extension có cấu trúc khái quát:

```text
Extension ::= SEQUENCE {
    extnID      OBJECT IDENTIFIER,
    critical    BOOLEAN DEFAULT FALSE,
    extnValue   OCTET STRING
}
```

Ba thành phần có ý nghĩa như sau:

| Thành phần | Vai trò |
|---|---|
| `extnID` | OID xác định loại extension và quy tắc diễn giải dữ liệu. |
| `critical` | Cờ boolean cho biết extension có tính critical hay không. Giá trị mặc định là `FALSE`; trong mã hóa DER, giá trị mặc định có thể được lược bỏ. |
| `extnValue` | OCTET STRING chứa dữ liệu của extension, thường là cấu trúc ASN.1 được mã hóa DER theo định nghĩa riêng của extension đó. |

`extnValue` là một OCTET STRING bao ngoài dữ liệu. Người đọc không nên diễn giải trực tiếp các byte bên trong như văn bản hoặc một cấu trúc chung. Trước tiên phải xác định OID, sau đó giải mã OCTET STRING theo cú pháp được định nghĩa cho extension tương ứng. Mỗi extension có thể có kiểu dữ liệu và quy tắc kiểm tra khác nhau.

Ví dụ về ý nghĩa của một số OID phổ biến:

- Basic Constraints: mô tả chứng chỉ có phải CA và giới hạn độ sâu đường dẫn CA hay không.
- Key Usage: mô tả những thao tác mật mã được phép cho khóa.
- Extended Key Usage: mô tả mục đích ứng dụng dự kiến của chứng chỉ.
- Subject Alternative Name: cung cấp các tên định danh thay thế cho chủ thể.
- Name Constraints: giới hạn namespace mà CA có thể cấp chứng chỉ.
- Certificate Policies: tham chiếu các chính sách phát hành và sử dụng chứng chỉ.

Trường extensions thuộc phần `TBSCertificate` (To Be Signed Certificate), tức phần dữ liệu được CA ký. Do đó OID, giá trị critical và nội dung extension đều được bảo vệ bởi chữ ký chứng chỉ. Nếu một bên sửa cờ critical hoặc thay đổi nội dung extension mà không có chữ ký phát hành hợp lệ, việc xác minh chữ ký chứng chỉ sẽ thất bại.

Một chứng chỉ X.509 v3 không được chứa nhiều bản sao của cùng một extension OID. Các extension phải tuân theo cú pháp và quy tắc của chuẩn tương ứng; extension có cấu trúc sai hoặc dữ liệu không giải mã được không được tự động coi là hợp lệ chỉ vì chứng chỉ có chữ ký.

## 3. Ý nghĩa của critical và non-critical

`critical` trả lời câu hỏi: nếu bên xác thực không nhận biết hoặc không thể xử lý extension này, nó có được tiếp tục chấp nhận chứng chỉ hay không?

<text color="default" weight="semibold">Extension critical</text>

Khi `critical = TRUE`, extension được coi là thiết yếu đối với việc diễn giải hoặc xác thực chứng chỉ. Bên xác thực phải nhận biết và xử lý extension theo đúng định nghĩa. Nếu không hiểu OID hoặc không thể áp dụng đầy đủ các quy tắc của extension, bên xác thực phải từ chối chứng chỉ trong quá trình xác thực đường dẫn.

Một extension critical có thể chứa ràng buộc mà nếu bỏ qua sẽ làm thay đổi kết quả bảo mật. Ví dụ, Name Constraints có thể giới hạn CA được cấp chứng chỉ cho những tên nào. Một trình xác thực không hiểu extension này không thể biết chứng chỉ cấp dưới có vi phạm giới hạn hay không. Tiếp tục chấp nhận sẽ bỏ qua một ràng buộc quan trọng, nên phải từ chối.

<text color="default" weight="semibold">Extension non-critical</text>

Khi `critical = FALSE` hoặc trường boolean được lược bỏ theo giá trị mặc định, extension là non-critical. Nếu bên xác thực không nhận biết extension đó, triển khai phù hợp có thể bỏ qua nó mà vẫn tiếp tục xác thực chứng chỉ. Điều này cho phép tổ chức phát hành thêm thông tin mà không làm mọi hệ thống cũ phải hiểu ngay loại extension mới.

Tuy nhiên, non-critical không có nghĩa là “không quan trọng”, “không cần kiểm tra” hoặc “được phép bỏ qua trong mọi trường hợp”. Nếu extension là loại đã biết và có liên quan đến quyết định xác thực, bên xác thực vẫn phải áp dụng quy tắc của nó. Ví dụ, một ứng dụng yêu cầu chứng chỉ có EKU phù hợp cho vai trò máy chủ phải kiểm tra EKU theo chính sách, dù extension đó được đánh dấu non-critical.

Có thể tóm tắt:

| Tình huống | Cách xử lý |
|---|---|
| Extension được nhận biết và critical | Phải xử lý đúng theo định nghĩa; nếu không thể xử lý, từ chối. |
| Extension được nhận biết và non-critical | Áp dụng quy tắc của extension khi nó liên quan đến xác thực hoặc chính sách ứng dụng. |
| Extension không được nhận biết và critical | Từ chối chứng chỉ trong quá trình xác thực đường dẫn. |
| Extension không được nhận biết và non-critical | Có thể bỏ qua theo quy tắc PKIX; chính sách cục bộ vẫn có thể yêu cầu từ chối. |
| Extension được nhận biết nhưng dữ liệu không hợp lệ | Xử lý theo quy tắc của extension; không được xem dữ liệu sai định dạng là hợp lệ. |

Điểm quan trọng là criticality điều khiển cách xử lý extension không nhận biết. Nó không thay thế việc kiểm tra nội dung của extension đã biết.

## 4. Vì sao cần quy tắc từ chối extension critical không nhận biết?

Hãy xét một CA phát hành chứng chỉ CA cấp dưới và thêm một extension critical để giới hạn phạm vi tên mà CA cấp dưới được phép chứng nhận. Một bên xác thực hiểu extension sẽ áp dụng giới hạn này khi kiểm tra các chứng chỉ tiếp theo.

Nếu một hệ thống khác không hiểu extension nhưng vẫn chấp nhận chứng chỉ, hệ thống đó có thể chấp nhận một chứng chỉ cấp dưới vượt ra ngoài phạm vi mà CA cấp trên cho phép. Khi đó, cùng một chuỗi chứng chỉ có thể được đánh giá khác nhau giữa các bên xác thực, tạo ra rủi ro về danh tính và quyền tin cậy.

Quy tắc từ chối extension critical không nhận biết tạo ra một nguyên tắc an toàn: bên xác thực không được giả định rằng một ràng buộc mà nó không hiểu là không cần thiết. Nó phải dừng xác thực khi không thể bảo đảm rằng mọi ràng buộc critical đã được thực thi.

Ngược lại, nếu mọi extension mới đều bắt buộc critical, khả năng tương thích sẽ giảm. Một extension chỉ mang thông tin bổ sung, không làm thay đổi quyết định xác thực của hệ thống cũ, có thể được phát hành dưới dạng non-critical để các bên chưa hỗ trợ vẫn hoạt động. Việc chọn cờ phải dựa trên tác động của extension khi bị bỏ qua.

Cần lưu ý rằng việc từ chối thường xảy ra ở bước xác thực đường dẫn chứng chỉ, chứ không nhất thiết ở bước đọc hoặc phân tích cú pháp ban đầu. Một trình phân tích có thể đọc được cấu trúc tổng thể, nhưng bộ xác thực vẫn phải từ chối vì không xử lý được một extension critical.

## 5. Các extension phổ biến và tác động của chúng

Không phải mọi extension đều có cùng mức độ quan trọng hoặc cùng quy tắc criticality. Việc đánh dấu phụ thuộc vào định nghĩa extension, profile chứng chỉ và vai trò của chứng chỉ.

| Extension | Thông tin chính | Tác động khi xác thực |
|---|---|---|
| Basic Constraints | Chứng chỉ có phải CA hay không; có thể có path length constraint. | Xác định quyền CA và giới hạn đường dẫn. Trong chứng chỉ CA, RFC 5280 yêu cầu extension này phải critical. |
| Key Usage | Các mục đích mật mã được phép như digital signature, key encipherment hoặc keyCertSign. | Giới hạn thao tác được phép của khóa; RFC 5280 khuyến nghị đánh dấu critical khi extension hiện diện. |
| Extended Key Usage (EKU) | Mục đích ứng dụng như xác thực máy chủ hoặc máy khách. | Giới hạn vai trò sử dụng chứng chỉ; ứng dụng phải kiểm tra khi vai trò yêu cầu. |
| Subject Alternative Name (SAN) | Tên DNS, địa chỉ IP, URI, email hoặc định danh khác. | Là nguồn tên quan trọng để xác minh danh tính; nếu subject DN rỗng thì SAN phải critical theo RFC 5280. |
| Name Constraints | Tên được phép hoặc bị loại trừ trong chứng chỉ cấp dưới. | Ràng buộc namespace của CA; phải critical theo RFC 5280. |
| Certificate Policies | OID chính sách và thông tin liên quan. | Hỗ trợ đánh giá chứng chỉ theo chính sách PKI. |
| Policy Constraints | Hạn chế cách xử lý chính sách trong đường dẫn. | Ảnh hưởng tới xác thực chính sách; phải critical theo RFC 5280. |
| Inhibit Any Policy | Giới hạn việc chấp nhận chính sách anyPolicy trong đường dẫn. | Điều khiển xử lý chính sách; phải critical theo RFC 5280. |
| CRL Distribution Points | Thông tin vị trí lấy danh sách thu hồi. | Hỗ trợ kiểm tra trạng thái thu hồi; thường được phát hành non-critical. |
| Authority Information Access (AIA) | Thông tin truy cập CA phát hành hoặc dịch vụ trạng thái chứng chỉ. | Hỗ trợ tìm chứng chỉ CA hoặc dịch vụ OCSP; thường non-critical. |

Các ghi chú trong bảng là ví dụ về profile PKIX phổ biến, không phải quy tắc tự suy ra cho mọi loại chứng chỉ hoặc mọi chính sách cục bộ. Khi triển khai, phải đối chiếu định nghĩa extension và chuẩn/profile áp dụng.

### Basic Constraints

Basic Constraints có trường `cA` để cho biết chủ thể có được xem là CA hay không, và có thể có `pathLenConstraint` để giới hạn số CA cấp dưới trong đường dẫn. Bên xác thực cần sử dụng thông tin này khi kiểm tra vai trò CA và đường dẫn chứng chỉ.

Trong chứng chỉ CA theo RFC 5280, Basic Constraints phải hiện diện và được đánh dấu critical. Nếu hệ thống không hiểu extension này, nó không thể xác định đúng quyền CA và giới hạn đường dẫn; chứng chỉ phải bị từ chối.

### Key Usage và Extended Key Usage

Key Usage giới hạn các thao tác khóa được phép thực hiện. Ví dụ, `keyCertSign` liên quan đến việc ký chứng chỉ CA; `cRLSign` liên quan đến ký CRL; `digitalSignature` cho phép dùng khóa trong các mục đích ký số phù hợp.

Extended Key Usage mô tả mục đích ở mức ứng dụng, chẳng hạn xác thực máy chủ hoặc máy khách. Key Usage và EKU có thể cùng xuất hiện. Khi cả hai có mặt, việc sử dụng chứng chỉ phải phù hợp với các ràng buộc của cả hai extension. Một chứng chỉ có thể có chữ ký hợp lệ nhưng vẫn không phù hợp với vai trò mà bên xác thực yêu cầu.

### Subject Alternative Name

SAN chứa các định danh bổ sung cho subject, thường được dùng để kiểm tra tên máy chủ hoặc định danh dịch vụ. Nếu trường subject của chứng chỉ rỗng, RFC 5280 yêu cầu SAN phải được đánh dấu critical. Nếu subject có tên phân biệt (Distinguished Name), SAN thường được đánh dấu non-critical theo profile này.

Bên xác thực phải kiểm tra đúng loại tên và quy tắc so khớp. Chẳng hạn, tên DNS phải được so sánh theo quy tắc tên miền; không được lấy một trường định danh không liên quan để thay thế việc kiểm tra SAN.

### Name Constraints

Name Constraints được dùng trong chứng chỉ CA để giới hạn các namespace mà CA cấp dưới được phép chứng nhận. Extension có thể định nghĩa các tên được phép (permitted subtrees) và tên bị loại trừ (excluded subtrees). Vì bỏ qua giới hạn này có thể làm mở rộng miền tin cậy, extension phải được đánh dấu critical theo RFC 5280.

## 6. Quy trình xử lý extension trong xác thực chứng chỉ

Một quy trình xác thực cần kết hợp phân tích cú pháp, nhận diện OID, xử lý extension và xác minh đường dẫn. Có thể hình dung các bước khái quát như sau:

```text
Nhận chứng chỉ
     |
     v
Phân tích cấu trúc X.509 và các extension
     |
     v
Kiểm tra chữ ký và xây dựng đường dẫn tin cậy
     |
     v
Với từng extension:
     |
     +--> Nhận biết OID và giải mã đúng định dạng?
     |          |
     |          +--> Có: áp dụng quy tắc của extension
     |          |
     |          +--> Không:
     |                 |
     |                 +--> critical = TRUE: từ chối đường dẫn
     |                 |
     |                 +--> critical = FALSE: có thể bỏ qua
     |
     v
Kiểm tra thời hạn, danh tính, mục đích và chính sách
     |
     v
Chấp nhận hoặc từ chối chứng chỉ
```

Sơ đồ chỉ mô tả logic khái quát. Thứ tự thực tế của các bước có thể khác nhau theo giao thức và bộ xác thực; các kiểm tra phải được phối hợp để kết quả cuối cùng tuân thủ chuẩn.

Một số nguyên tắc khi xử lý:

1. **Nhận diện bằng OID.** Không suy đoán loại extension chỉ từ độ dài hoặc hình thức dữ liệu.
2. **Giải mã đúng cú pháp.** Dữ liệu trong `extnValue` phải được giải mã theo định nghĩa ASN.1 của extension. Không coi dữ liệu lỗi định dạng là giá trị rỗng hoặc mặc định hợp lệ.
3. **Thực thi criticality.** Extension critical không nhận biết hoặc không thể xử lý đúng phải dẫn tới từ chối đường dẫn.
4. **Áp dụng extension đã biết.** Extension non-critical đã biết vẫn có thể chứa thông tin bắt buộc cho quyết định xác thực hoặc chính sách ứng dụng.
5. **Kiểm tra tính nhất quán.** Đánh giá extension trong ngữ cảnh toàn bộ đường dẫn, vai trò chứng chỉ và chính sách tin cậy.
6. **Ghi nhận lỗi phù hợp.** Có thể ghi nhận OID và loại lỗi để hỗ trợ vận hành, nhưng không ghi dữ liệu nhạy cảm không cần thiết.

Một hệ thống có thể có parser hiểu cú pháp nhưng chưa có bộ xử lý ngữ nghĩa cho một extension. Trong trường hợp đó, nó chưa thực sự “hỗ trợ” extension. Với extension critical, việc chỉ đọc được OID hoặc giữ nguyên byte dữ liệu là chưa đủ; hệ thống phải hiểu và thực thi các ràng buộc của extension.

## 7. Lỗi thường gặp khi xử lý criticality

### Bỏ qua mọi extension không quen thuộc

Đây là lỗi nghiêm trọng nếu extension được đánh dấu critical. Hệ thống có thể vô tình bỏ qua ràng buộc về quyền CA, namespace hoặc chính sách. Cách xử lý đúng là từ chối chứng chỉ khi không thể xử lý extension critical.

### Coi non-critical là không liên quan tới bảo mật

Một extension non-critical vẫn có thể ảnh hưởng tới quyết định của ứng dụng. Ví dụ, ứng dụng xác thực máy chủ phải kiểm tra EKU hoặc SAN khi profile và vai trò yêu cầu. Cờ non-critical chỉ cho phép triển khai bỏ qua extension không nhận biết theo quy tắc, không miễn trừ các kiểm tra mà ứng dụng cần thực hiện.

### Chỉ nhận biết OID mà không áp dụng nội dung

Một parser có thể nhận ra tên extension nhưng không kiểm tra đầy đủ giá trị hoặc giới hạn bên trong. Điều đó không đủ để xem extension đã được xử lý. Nếu không thực thi được ngữ nghĩa, hệ thống không thể coi mình hỗ trợ extension đó.

### Đánh dấu critical tùy tiện

Đánh dấu một extension là critical khi các hệ thống nhận chứng chỉ chưa thể xử lý sẽ gây lỗi tương thích và làm chứng chỉ bị từ chối. Ngược lại, đánh dấu non-critical cho một ràng buộc cần được mọi bên xác thực áp dụng có thể khiến triển khai cũ bỏ qua ràng buộc. Việc chọn cờ cần tuân theo chuẩn và profile chứng chỉ.

### Xử lý sai giá trị mặc định

Trong ASN.1, `critical` có giá trị mặc định là `FALSE`. Trường bị lược bỏ trong biểu diễn DER có nghĩa là non-critical, không phải “không xác định”. Parser cần áp dụng đúng quy tắc mặc định, đồng thời từ chối cấu trúc không hợp lệ theo chuẩn.

### Bỏ qua extension trùng hoặc sai cấu trúc

Một chứng chỉ có nhiều bản sao cùng OID hoặc có dữ liệu extension không giải mã đúng không nên được chấp nhận theo cách tùy tiện. Việc chọn một bản, bỏ qua bản còn lại hoặc thay giá trị sai bằng mặc định có thể làm các bộ xác thực đưa ra quyết định khác nhau.

## 8. Kiểm thử xử lý phần mở rộng

Kiểm thử nên bao gồm cả trường hợp extension đã biết, không biết, critical, non-critical và dữ liệu sai định dạng. Mục tiêu là xác minh bộ xác thực thực thi đúng ngữ nghĩa và không có đường đi chấp nhận ngoài dự kiến.

| Trường hợp | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Extension đã biết, non-critical | OID được hỗ trợ, dữ liệu hợp lệ, cờ false | Xác thực theo ngữ nghĩa extension và chính sách ứng dụng |
| Extension đã biết, critical | OID được hỗ trợ, dữ liệu hợp lệ, cờ true | Xác thực thành công nếu nội dung và mọi điều kiện khác hợp lệ |
| Extension không biết, non-critical | OID lạ, cờ false, cấu trúc tổng thể hợp lệ | Có thể bỏ qua theo PKIX và chính sách cục bộ |
| Extension không biết, critical | OID lạ, cờ true | Từ chối đường dẫn chứng chỉ |
| Extension đã biết nhưng giá trị sai | OID được hỗ trợ nhưng dữ liệu không hợp lệ | Từ chối theo quy tắc extension |
| Extension critical không thể áp dụng | Parser nhận ra OID nhưng bộ xác thực không thực thi được ngữ nghĩa | Từ chối |
| Trường critical bị lược bỏ | Extension mã hóa theo DER với giá trị mặc định | Diễn giải là non-critical |
| Extension OID bị lặp | Cùng OID xuất hiện nhiều lần | Từ chối chứng chỉ không phù hợp chuẩn |
| Basic Constraints CA thiếu hoặc sai | Chứng chỉ được dùng làm CA nhưng ràng buộc không hợp lệ | Từ chối đường dẫn |
| Name Constraints bị vi phạm | Chứng chỉ cấp dưới có tên nằm ngoài phạm vi cho phép | Từ chối đường dẫn |
| SAN và danh tính không khớp | Tên đích không nằm trong SAN theo quy tắc so khớp | Từ chối xác thực danh tính |
| Key Usage/EKU không phù hợp | Chứng chỉ không cho phép vai trò đang yêu cầu | Từ chối sử dụng chứng chỉ cho vai trò đó |

Nên kiểm thử trên nhiều vị trí trong đường dẫn: chứng chỉ đầu cuối, CA trung gian và chứng chỉ CA gốc hoặc trust anchor theo cách bộ xác thực xử lý chúng. Một extension có thể chỉ có ý nghĩa đối với CA hoặc chỉ áp dụng trong một vai trò cụ thể.

Cần phân biệt việc kiểm thử parser với kiểm thử xác thực. Parser test xác minh hệ thống đọc đúng cấu trúc và giá trị mặc định. Path validation test xác minh hệ thống đưa ra quyết định đúng khi áp dụng criticality, giới hạn CA, mục đích và chính sách. Cả hai đều cần thiết.

Với hệ thống có chính sách extension riêng, cần có kiểm thử cho OID tùy chỉnh: bên nhận hiểu extension phải áp dụng đúng ngữ nghĩa; bên nhận không hiểu phải xử lý theo cờ critical và chính sách đã công bố. Không dùng dữ liệu chứng chỉ sản xuất hoặc khóa riêng thật để tạo các ca thử nghiệm không hợp lệ.

## 9. Hướng dẫn lựa chọn và quản lý criticality

Tổ chức phát hành chứng chỉ cần quyết định criticality dựa trên tác động bảo mật khi một bên xác thực bỏ qua extension:

- Nếu extension chứa ràng buộc mà việc bỏ qua có thể làm thay đổi tính hợp lệ của đường dẫn hoặc mở rộng quyền tin cậy, phải tuân theo yêu cầu criticality của chuẩn áp dụng.
- Nếu extension là thông tin bổ sung và triển khai không nhận biết vẫn có thể xác thực an toàn theo profile, non-critical có thể phù hợp.
- Nếu ứng dụng bắt buộc một extension để quyết định danh tính hoặc mục đích, ứng dụng phải kiểm tra extension đó theo chính sách dù cờ là non-critical.
- Với extension riêng của tổ chức, cần quản lý OID, định nghĩa dữ liệu, phiên bản, quy tắc criticality và cách triển khai tương thích.
- Trước khi thay đổi profile chứng chỉ, cần kiểm thử với các bên xác thực thực tế để phát hiện extension critical chưa được hỗ trợ.

Không nên dùng criticality như cách thay thế quản trị phiên bản hoặc thông báo thay đổi. Một extension mới được đánh dấu critical có thể khiến các hệ thống cũ từ chối chứng chỉ, đây là hành vi bảo mật dự kiến. Tổ chức cần triển khai hỗ trợ trước khi phát hành chứng chỉ phụ thuộc vào extension đó.

Các bên xác thực cũng nên có chính sách rõ ràng về extension không nhận biết. Có thể ghi nhận OID chưa hỗ trợ và lý do từ chối để quản trị viên xử lý. Tuy nhiên, không nên thêm cơ chế “bỏ qua critical khi có lỗi” để tăng khả năng tương thích, vì điều đó làm mất ý nghĩa của cờ.

## Kết luận

Phần mở rộng giúp chứng chỉ X.509 mô tả các ràng buộc và thông tin cần thiết cho xác thực, từ mục đích sử dụng khóa đến quyền CA, danh tính và chính sách. OID xác định loại extension; `extnValue` chứa dữ liệu theo cú pháp riêng; `critical` quy định cách xử lý khi bên xác thực không nhận biết hoặc không thể áp dụng extension.

Extension critical phải được hiểu và thực thi đúng; nếu không, đường dẫn chứng chỉ phải bị từ chối. Extension non-critical không nhận biết có thể được bỏ qua theo quy tắc và chính sách, nhưng extension đã biết vẫn cần được áp dụng khi nó liên quan đến quyết định xác thực. Lựa chọn criticality chính xác, kiểm tra dữ liệu và kiểm thử cả parser lẫn path validation giúp các hệ thống PKI mở rộng được mà vẫn duy trì ranh giới tin cậy.
