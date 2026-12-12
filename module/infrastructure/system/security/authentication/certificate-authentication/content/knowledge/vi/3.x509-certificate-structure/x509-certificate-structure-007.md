# Subject Key Identifier và Authority Key Identifier

Khi một bên nhận được chứng chỉ số, nó cần tìm đúng chứng chỉ của tổ chức phát hành để kiểm tra chữ ký và xây dựng đường dẫn tin cậy. Việc chỉ so sánh tên issuer với tên subject của một chứng chỉ khác đôi khi chưa đủ: một tổ chức có thể thay khóa, phát hành nhiều chứng chỉ cho cùng một khóa hoặc có các chứng chỉ được ký chéo. Hai extension **Subject Key Identifier (SKI)** và **Authority Key Identifier (AKI)** giúp liên kết chứng chỉ với khóa và chứng chỉ của bên phát hành phù hợp.

SKI nhận diện khóa công khai nằm trong chính chứng chỉ. AKI nhận diện khóa công khai của cơ quan đã dùng khóa riêng tương ứng để ký chứng chỉ đó. Trong trường hợp phổ biến, giá trị key identifier của AKI trong chứng chỉ con khớp với SKI trong chứng chỉ của CA phát hành. Các định danh này hỗ trợ tìm đường dẫn chứng chỉ; chúng không thay thế việc xác minh chữ ký, kiểm tra danh tính hoặc quyết định tin cậy.

## 1. Vì sao cần SKI và AKI?

Một chứng chỉ X.509 chứa tên subject, tên issuer, khóa công khai, thời hạn, chữ ký và nhiều extension. Khi xây dựng đường dẫn chứng chỉ, bên xác thực phải tìm chứng chỉ cấp trên có khóa công khai phù hợp để xác minh chữ ký của chứng chỉ hiện tại.

Chỉ dựa vào tên có thể gây mơ hồ:

- Một CA có thể phát hành chứng chỉ mới sau khi thay khóa nhưng vẫn giữ nguyên tên subject.
- Một khóa có thể được sử dụng trong nhiều chứng chỉ, ví dụ chứng chỉ tự ký và chứng chỉ được ký chéo.
- Một CA có thể có nhiều chứng chỉ khác nhau do nhiều issuer ký.
- Một kho chứng chỉ có thể chứa nhiều ứng viên cùng có tên subject phù hợp với issuer trong chứng chỉ con.

SKI và AKI bổ sung định danh khóa để quá trình tìm ứng viên chính xác hơn. Có thể hình dung:

~~~text
Chứng chỉ con
    |
    +-- Issuer: tên CA phát hành
    +-- Authority Key Identifier: định danh khóa của CA
                |
                | tìm ứng viên
                v
Chứng chỉ CA
    |
    +-- Subject: tên CA
    +-- Subject Key Identifier: định danh khóa trong chứng chỉ
    +-- Public key: khóa dùng xác minh chữ ký chứng chỉ con
~~~

Tên issuer và subject giúp xác định quan hệ tên gọi. AKI và SKI giúp xác định khóa hoặc chứng chỉ phát hành phù hợp. Sau khi tìm được ứng viên, bên xác thực vẫn phải kiểm tra chữ ký và toàn bộ chính sách đường dẫn.

## 2. Subject Key Identifier (SKI) là gì?

Subject Key Identifier là extension X.509 dùng để nhận diện khóa công khai của chủ thể trong chứng chỉ chứa extension đó. Giá trị của nó là một định danh dạng chuỗi octet, thường được tạo từ dữ liệu khóa công khai theo một phương pháp được quy định.

Tên extension là `subjectKeyIdentifier`. Cấu trúc giá trị của nó về mặt khái niệm:

~~~text
SubjectKeyIdentifier
    |
    +-- keyIdentifier
           Một chuỗi octet nhận diện khóa công khai
           của chủ thể trong chứng chỉ này
~~~

SKI thuộc về **khóa công khai của subject**, không phải khóa của issuer. Ví dụ, nếu chứng chỉ máy chủ có SPKI chứa khóa K1 thì SKI trong chứng chỉ đó nhận diện K1. Nếu CA phát hành chứng chỉ này, khóa của CA được thể hiện trong chứng chỉ CA riêng và có SKI riêng của CA.

### SKI được tạo như thế nào?

Giá trị SKI thường được tạo từ phần bit của khóa công khai trong Subject Public Key Info. Một phương pháp thường gặp là lấy giá trị băm SHA-1 của giá trị BIT STRING biểu diễn khóa công khai, bỏ phần tag, độ dài và octet cho biết số bit không sử dụng. Chuẩn X.509 cũng mô tả phương pháp tạo định danh rút gọn từ phần cuối của giá trị băm và đặt bit theo quy ước.

Điều cần hiểu:

- SKI là định danh phục vụ liên kết chứng chỉ, không phải bí mật.
- SKI thường được tạo từ khóa công khai, không phải từ toàn bộ chứng chỉ.
- Hai chứng chỉ chứa cùng khóa công khai thường có cùng SKI nếu cùng phương pháp tạo định danh được sử dụng.
- Không nên giả định mọi CA đều dùng cùng một phương pháp tạo SKI hoặc tự suy ra thuật toán chỉ từ độ dài của giá trị.

SKI không phải là chữ ký, không chứng minh quyền sở hữu khóa riêng và không tự tạo ra niềm tin. Nó chỉ giúp tham chiếu đến khóa công khai.

### Khi nào SKI được sử dụng?

SKI đặc biệt hữu ích trong việc xây dựng đường dẫn chứng chỉ. Một chứng chỉ CA có SKI để chứng chỉ con tham chiếu khóa của CA đó thông qua AKI. SKI cũng hữu ích khi một kho chứng chỉ chứa nhiều chứng chỉ cùng tên subject nhưng có khóa công khai khác nhau.

Theo hồ sơ chứng chỉ X.509 phổ biến dựa trên RFC 5280, chứng chỉ CA cần có SKI. Với chứng chỉ cuối (end-entity), SKI được khuyến nghị để hỗ trợ nhận diện khóa và xây dựng đường dẫn.

## 3. Authority Key Identifier (AKI) là gì?

Authority Key Identifier là extension X.509 dùng để nhận diện khóa công khai tương ứng với khóa riêng đã được dùng để ký chứng chỉ đang xét. Trong trường hợp thông thường, AKI trong chứng chỉ con chứa key identifier khớp với SKI trong chứng chỉ của CA phát hành.

Tên extension là `authorityKeyIdentifier`. AKI có thể chứa ba thành phần:

| Thành phần | Ý nghĩa |
|---|---|
| `keyIdentifier` | Định danh khóa của authority, thường khớp với SKI trong chứng chỉ issuer |
| `authorityCertIssuer` | Tên issuer của chứng chỉ authority được tham chiếu |
| `authorityCertSerialNumber` | Số serial của chứng chỉ authority được tham chiếu |

Về cấu trúc, AKI có thể biểu diễn như sau:

~~~text
AuthorityKeyIdentifier
    |
    +-- keyIdentifier (tùy chọn)
    |
    +-- authorityCertIssuer (tùy chọn)
    |
    +-- authorityCertSerialNumber (tùy chọn)
~~~

Các trường `authorityCertIssuer` và `authorityCertSerialNumber` phải xuất hiện cùng nhau hoặc cùng vắng mặt. Chúng giúp xác định cụ thể chứng chỉ CA phát hành, đặc biệt khi một khóa công khai được chứa trong nhiều chứng chỉ khác nhau.

AKI có thể chỉ chứa keyIdentifier, hoặc có thể chứa thêm cặp issuer và serial. Trong các hồ sơ chứng chỉ phổ biến, CA thường đưa keyIdentifier vào AKI để bên nhận dễ tìm chứng chỉ cấp trên.

Theo các yêu cầu của RFC 5280, CA phù hợp chuẩn phải đưa keyIdentifier vào AKI của các chứng chỉ do mình phát hành để hỗ trợ xây dựng đường dẫn. Ngoại lệ là chứng chỉ tự ký mà CA dùng để phân phối khóa công khai của chính mình; AKI có thể được bỏ qua trong trường hợp đó. RFC 5280 cũng yêu cầu chứng chỉ CA có SKI và khuyến nghị chứng chỉ cuối có SKI. Vì vậy, dù cú pháp ASN.1 thể hiện một số trường là tùy chọn, chính sách phát hành chứng chỉ vẫn có thể đặt ra yêu cầu bắt buộc cụ thể.

### Vì sao AKI thuộc về authority?

Tên gọi có thể gây nhầm: AKI nằm trong chứng chỉ con nhưng mô tả khóa của authority đã ký chứng chỉ đó. Nó không nhận diện khóa công khai của chủ thể trong chứng chỉ con.

Ví dụ:

- Chứng chỉ của dịch vụ có SKI = `SKI-SERVICE`.
- CA phát hành có chứng chỉ với SKI = `SKI-CA`.
- Chứng chỉ dịch vụ chứa AKI keyIdentifier = `SKI-CA`.

Khi đó, bên xác thực có thể dùng AKI của chứng chỉ dịch vụ để tìm chứng chỉ CA có SKI phù hợp.

## 4. Mối quan hệ giữa SKI và AKI

Trong trường hợp phổ biến, AKI của chứng chỉ con trỏ đến SKI của chứng chỉ CA đã ký nó:

~~~text
Chứng chỉ của dịch vụ
    |
    +-- Subject: service.example
    +-- SPKI: khóa công khai của dịch vụ
    +-- SKI: SKI-SERVICE
    +-- Issuer: Example Issuing CA
    +-- AKI: SKI-CA
             |
             | khớp định danh khóa
             v
Chứng chỉ của CA
    |
    +-- Subject: Example Issuing CA
    +-- SPKI: khóa công khai của CA
    +-- SKI: SKI-CA
    +-- Issuer: Example Root CA
    +-- AKI: SKI-ROOT
~~~

Mỗi chứng chỉ có thể có cả SKI và AKI:

- SKI nhận diện khóa công khai của chính chủ thể trong chứng chỉ.
- AKI nhận diện khóa của authority đã ký chứng chỉ.

Vì vậy, trong chứng chỉ CA trung gian, SKI dùng để chứng chỉ cấp dưới tham chiếu đến CA trung gian; AKI dùng để chứng chỉ trung gian tham chiếu đến CA cấp trên.

| Chứng chỉ | SKI nhận diện | AKI nhận diện |
|---|---|---|
| Chứng chỉ người dùng hoặc dịch vụ | Khóa công khai của người dùng/dịch vụ | Khóa của CA đã ký chứng chỉ |
| Chứng chỉ CA trung gian | Khóa công khai của CA trung gian | Khóa của CA cấp trên đã ký chứng chỉ trung gian |
| Chứng chỉ root tự ký | Khóa công khai của root CA | Có thể vắng mặt hoặc nhận diện khóa của chính root tùy cách phát hành |

Đối với chứng chỉ root tự ký, AKI có thể được bỏ qua theo quy tắc của hồ sơ chứng chỉ. Root CA thường là trust anchor được cấu hình sẵn, vì vậy việc xây dựng đường dẫn không nhất thiết cần một AKI để tìm issuer phía trên.

## 5. Cách sử dụng AKI và SKI khi xây dựng đường dẫn

Giả sử bên xác thực nhận được chứng chỉ C và cần tìm chứng chỉ issuer để kiểm tra chữ ký. Quá trình ở mức khái quát:

1. Đọc trường Issuer của C để tìm các chứng chỉ ứng viên có Subject phù hợp.
2. Đọc AKI của C nếu có.
3. So sánh AKI keyIdentifier với SKI của các chứng chỉ ứng viên.
4. Nếu AKI có authorityCertIssuer và authorityCertSerialNumber, sử dụng cả hai để phân biệt chứng chỉ authority được tham chiếu.
5. Kiểm tra chữ ký của C bằng khóa công khai trong chứng chỉ issuer ứng viên.
6. Kiểm tra chứng chỉ issuer có đủ điều kiện làm CA phát hành, có hiệu lực và nằm trong đường dẫn tin cậy hợp lệ hay không.
7. Lặp lại với chứng chỉ issuer cho đến khi đường dẫn kết thúc ở trust anchor được chấp nhận.

Sơ đồ tìm ứng viên:

~~~text
Nhận chứng chỉ C
       |
       v
Đọc Issuer và AKI của C
       |
       v
Tìm chứng chỉ có Subject phù hợp
       |
       v
So sánh AKI với SKI
và thông tin issuer/serial nếu có
       |
       v
Chọn ứng viên phù hợp
       |
       v
Xác minh chữ ký của C
       |
       v
Kiểm tra CA constraints và chính sách
       |
       v
Tiếp tục xây dựng đường dẫn
~~~

Việc so khớp AKI/SKI là một tín hiệu để tìm ứng viên, không phải kết luận cuối cùng. Một ứng viên có định danh khớp vẫn có thể không hợp lệ vì chữ ký sai, chứng chỉ hết hạn, CA bị giới hạn phạm vi hoặc đường dẫn không kết thúc ở trust anchor được tin cậy.

## 6. Tình huống 1: CA thay khóa nhưng giữ nguyên tên

Một CA có thể thay cặp khóa theo lịch xoay vòng hoặc khi khóa cũ cần được loại bỏ. Tên subject của CA có thể giữ nguyên, nhưng khóa công khai mới khác khóa cũ.

Giả sử:

| Chứng chỉ CA | Subject | Khóa công khai | SKI |
|---|---|---|---|
| CA cũ | Example Issuing CA | K1 | ID-1 |
| CA mới | Example Issuing CA | K2 | ID-2 |

Một chứng chỉ được ký bằng khóa riêng tương ứng với K1 sẽ có AKI trỏ đến ID-1. Một chứng chỉ mới được ký bằng khóa riêng tương ứng với K2 sẽ có AKI trỏ đến ID-2.

Nếu chỉ so sánh tên issuer và subject, cả hai chứng chỉ CA đều có thể là ứng viên. AKI/SKI giúp phân biệt khóa đã ký chứng chỉ. Bên xác thực vẫn cần xác minh chữ ký bằng khóa công khai đúng và xây dựng đường dẫn tới trust anchor.

## 7. Tình huống 2: Cùng một khóa xuất hiện trong nhiều chứng chỉ

Một CA có thể có nhiều chứng chỉ chứa cùng khóa công khai. Ví dụ, một khóa được đưa vào chứng chỉ tự ký và một chứng chỉ được CA khác ký chéo để hỗ trợ các môi trường tin cậy khác nhau.

Khi cùng khóa được sử dụng, các chứng chỉ có thể có cùng SKI. Chỉ so khớp keyIdentifier có thể chưa xác định được chính xác chứng chỉ authority cần chọn. Trong trường hợp này, cặp `authorityCertIssuer` và `authorityCertSerialNumber` của AKI có thể giúp xác định chứng chỉ authority cụ thể.

Ví dụ:

| Chứng chỉ authority | Subject | Khóa công khai | Issuer | Serial |
|---|---|---|---|---|
| Chứng chỉ A | Example CA | K-CA | Root A | 1001 |
| Chứng chỉ B | Example CA | K-CA | Root B | 2048 |

Hai chứng chỉ có cùng subject và khóa công khai, do đó có thể có cùng SKI. Nhưng chúng được ký bởi các root khác nhau và có số serial khác nhau. AKI có thêm thông tin issuer và serial giúp đường dẫn chọn đúng chứng chỉ authority.

## 8. Tình huống 3: CA được ký chéo (cross-signing)

Cross-signing xảy ra khi cùng một CA hoặc khóa CA được một CA khác ký chứng chỉ để tạo đường dẫn tin cậy bổ sung. Điều này có thể giúp một hệ thống mới được kết nối với một hệ thống tin cậy đã tồn tại.

Ví dụ, CA trung gian có khóa công khai K-INT và cùng danh tính subject, nhưng có hai chứng chỉ:

- Chứng chỉ thứ nhất được Root A ký.
- Chứng chỉ thứ hai được Root B ký.

Hai chứng chỉ có thể chứa cùng khóa K-INT và cùng SKI, nhưng issuer và chữ ký khác nhau. Chứng chỉ con do khóa K-INT ký có AKI nhận diện khóa đó; khi có nhiều chứng chỉ authority dùng cùng khóa, các trường authorityCertIssuer và authorityCertSerialNumber có thể giúp phân biệt chứng chỉ cụ thể. Bên xác thực còn phải đánh giá đường dẫn nào kết thúc ở trust anchor mà nó tin cậy.

Cross-signing cho thấy tìm một chứng chỉ có SKI khớp chưa đủ để kết luận đã tìm đúng đường dẫn. Cùng một khóa có thể có nhiều chứng chỉ hợp lệ về mặt chữ ký nhưng dẫn đến các trust anchor và chính sách khác nhau.

## 9. SKI và AKI không phải bằng chứng tin cậy

Hai extension này là định danh công khai. Chúng không phải chữ ký số và không cung cấp bằng chứng mật mã rằng chủ thể sở hữu khóa riêng.

| Nhận định | Đúng hay sai? | Giải thích |
|---|---|---|
| SKI nhận diện khóa công khai của subject | Đúng | Nó nằm trong chứng chỉ và tham chiếu khóa của subject |
| AKI nhận diện khóa của authority đã ký chứng chỉ | Đúng | Nó hỗ trợ tìm chứng chỉ issuer phù hợp |
| AKI keyIdentifier thường khớp SKI của issuer | Đúng trong trường hợp phổ biến | Cần xét các trường AKI khác và cấu trúc chuỗi cụ thể |
| SKI là chữ ký của CA | Sai | Chữ ký issuer là trường chữ ký riêng của chứng chỉ |
| AKI/SKI khớp nghĩa là chứng chỉ đáng tin | Sai | Vẫn phải xác minh chữ ký và đường dẫn tới trust anchor |
| SKI chứng minh chủ thể giữ khóa riêng | Sai | Cần một giao thức chứng minh quyền kiểm soát khóa |
| Hai chứng chỉ cùng SKI chắc chắn là cùng một chứng chỉ | Sai | Cùng khóa có thể xuất hiện trong nhiều chứng chỉ |

Không dùng giá trị SKI hoặc AKI như bí mật, mật khẩu hoặc token xác thực. Việc biết định danh khóa không cho phép thực hiện thao tác cần khóa riêng.

## 10. Các lỗi thường gặp khi xử lý SKI và AKI

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Nhầm SKI của chứng chỉ con với AKI của nó | Tìm sai chứng chỉ issuer | Xác định SKI thuộc subject, AKI thuộc authority |
| Chỉ so sánh Issuer và Subject | Có thể chọn nhầm chứng chỉ khi tên bị trùng hoặc khóa đã thay | Dùng AKI/SKI để hỗ trợ lựa chọn ứng viên |
| Coi SKI là fingerprint của toàn bộ chứng chỉ | Hiểu sai khi cùng khóa xuất hiện trong chứng chỉ khác nhau | Nhớ rằng SKI nhận diện khóa, không nhận diện toàn bộ chứng chỉ |
| Cho rằng AKI luôn chỉ có keyIdentifier | Bỏ qua thông tin phân biệt chứng chỉ authority | Kiểm tra cả authorityCertIssuer và authorityCertSerialNumber |
| Dùng AKI/SKI thay cho xác minh chữ ký | Chấp nhận chứng chỉ giả mạo hoặc đường dẫn sai | Luôn xác minh chữ ký bằng khóa issuer phù hợp |
| Coi AKI/SKI là trust anchor | Tin một CA không được cấu hình tin cậy | Kết thúc đường dẫn tại trust anchor được chấp nhận |
| Giả định cùng SKI nghĩa là cùng chứng chỉ CA | Bỏ qua cross-signing hoặc chứng chỉ CA khác nhau | Xét issuer, serial, chữ ký và đường dẫn |
| Không cập nhật kho chứng chỉ sau khi CA xoay khóa | Không tìm được issuer mới hoặc vẫn chọn khóa cũ | Quản lý phân phối, gia hạn và thu hồi chứng chỉ theo vòng đời |

## 11. Checklist đọc hai extension

Khi kiểm tra một chứng chỉ X.509, hãy lần lượt trả lời:

- [ ] Chứng chỉ có Subject Key Identifier không?
- [ ] SKI đang nhận diện khóa công khai nào trong SPKI?
- [ ] Chứng chỉ có Authority Key Identifier không?
- [ ] AKI keyIdentifier có khớp SKI của chứng chỉ issuer ứng viên không?
- [ ] Nếu AKI có authorityCertIssuer và authorityCertSerialNumber, cả hai có cùng xuất hiện và xác định đúng chứng chỉ authority không?
- [ ] Có nhiều chứng chỉ cùng subject hoặc cùng SKI trong kho chứng chỉ không?
- [ ] CA có vừa thay khóa, phát hành nhiều chứng chỉ hoặc được ký chéo không?
- [ ] Chữ ký của chứng chỉ con có xác minh bằng khóa công khai của issuer ứng viên không?
- [ ] Chứng chỉ issuer có đủ điều kiện CA và đường dẫn có kết thúc ở trust anchor được tin cậy không?
- [ ] Các kiểm tra thời hạn, thu hồi, danh tính và mục đích sử dụng có đạt chính sách không?

## 12. Kết luận

SKI nhận diện khóa công khai của chủ thể trong một chứng chỉ; AKI nhận diện khóa của authority đã ký chứng chỉ đó. Trong chuỗi chứng chỉ thông thường, keyIdentifier của AKI trong chứng chỉ con thường khớp với SKI của chứng chỉ CA phát hành. Khi có nhiều chứng chỉ dùng cùng tên hoặc cùng khóa, các trường authorityCertIssuer và authorityCertSerialNumber có thể giúp xác định chính xác chứng chỉ authority.

Hai extension giúp quá trình xây dựng đường dẫn chứng chỉ chính xác và hiệu quả hơn. Chúng chỉ là thông tin định danh hỗ trợ tìm kiếm. Bên xác thực vẫn phải kiểm tra chữ ký, ràng buộc CA, danh tính, thời hạn, trạng thái thu hồi và đường dẫn tới trust anchor trước khi chấp nhận chứng chỉ.
