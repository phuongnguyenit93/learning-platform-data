# Giới hạn của Subject DN và CN khi dùng làm khóa tài khoản

Khi một hệ thống xác thực người dùng, dịch vụ hoặc thiết bị bằng chứng chỉ số, nó cần chuyển danh tính được xác minh trong chứng chỉ thành một principal hoặc tài khoản nội bộ. Bước này thường được gọi là **ánh xạ danh tính** (identity mapping). Một sai lầm phổ biến là dùng nguyên chuỗi Subject Distinguished Name (Subject DN), hoặc chỉ thuộc tính Common Name (CN), làm khóa tài khoản.

Subject DN và CN có thể giúp mô tả chủ thể, nhưng chúng không mặc nhiên là định danh tài khoản ổn định, duy nhất và có thể dùng an toàn trong mọi miền tin cậy. Tên có thể trùng giữa các CA, thay đổi khi cấp lại chứng chỉ, được biểu diễn theo nhiều dạng văn bản hoặc mang ý nghĩa khác nhau tùy chính sách phát hành. Nếu dùng trực tiếp làm khóa tài khoản mà không có quy tắc chuẩn hóa, phạm vi CA và kiểm soát vòng đời, hệ thống có thể ánh xạ nhầm chứng chỉ sang tài khoản khác.

Bài học này giải thích cấu trúc và giới hạn của Subject DN/CN, phân biệt tên mô tả với định danh ổn định, so sánh các lựa chọn định danh khác và trình bày quy trình ánh xạ an toàn. Nội dung thuộc phạm vi bảo mật và xác thực chứng chỉ nói chung, độc lập với ngôn ngữ lập trình hay nền tảng triển khai.

## 1. Identity mapping diễn ra ở đâu trong quy trình xác thực?

Chứng chỉ X.509 liên kết khóa công khai với danh tính hoặc thuộc tính của chủ thể theo chính sách của CA. Khi một bên nhận chứng chỉ, bên đó cần xác minh chứng chỉ trước khi sử dụng thông tin danh tính trong chứng chỉ để tìm tài khoản.

Luồng khái quát:

```text
Đối tác trình chứng chỉ
        │
        ▼
Xác minh đường dẫn tới trust anchor
        │
        ▼
Kiểm tra thời hạn, thu hồi, mục đích và chính sách
        │
        ▼
Xác minh đối tác kiểm soát khóa riêng
        │
        ▼
Đọc định danh được chính sách cho phép
        │
        ▼
Ánh xạ định danh chứng chỉ sang principal/tài khoản
        │
        ▼
Áp dụng quyền truy cập riêng
```

Ánh xạ danh tính nên diễn ra sau khi chứng chỉ và bằng chứng sở hữu khóa đã được xác thực. Nếu hệ thống tìm tài khoản chỉ dựa trên một chuỗi CN trước khi xác minh CA, kẻ tấn công có thể tự tạo chứng chỉ chứa CN giống người dùng hợp lệ và khai thác lỗi ánh xạ.

Ba quyết định cần được tách biệt:

- **Xác thực chứng chỉ:** chứng chỉ có được phát hành bởi CA được chấp nhận, còn hiệu lực, đúng mục đích và gắn với khóa mà đối tác đang kiểm soát không?
- **Ánh xạ danh tính:** chứng chỉ đã xác thực đại diện cho principal hoặc tài khoản nào trong miền quản trị này?
- **Cấp quyền:** principal đó được phép thực hiện thao tác nào trên tài nguyên nào?

Chứng chỉ hợp lệ không tự xác định tài khoản nội bộ, và tài khoản được tìm thấy cũng không tự động có quyền truy cập mọi tài nguyên.

## 2. Subject Distinguished Name là gì?

Subject DN là tên phân biệt (Distinguished Name) mô tả chủ thể của chứng chỉ trong mô hình tên X.500/X.509. DN được cấu thành từ một chuỗi các Relative Distinguished Name (RDN); mỗi RDN chứa một hoặc nhiều thuộc tính và giá trị. Những thuộc tính thường gặp có thể gồm:

- `CN` — Common Name, OID `2.5.4.3`.
- `O` — Organization, OID `2.5.4.10`.
- `OU` — Organizational Unit, OID `2.5.4.11`.
- `C` — Country Name, OID `2.5.4.6`.
- `L` — Locality Name, OID `2.5.4.7`.
- `ST` — State or Province Name, OID `2.5.4.8`.
- `serialNumber` — thuộc tính số sê-ri theo loại thuộc tính trong tên phân biệt, không phải số sê-ri của chứng chỉ.

Một Subject DN ví dụ có thể được hiển thị như sau:

```text
CN=service-inventory, OU=Platform, O=Example Organization, C=VN
```

Chuỗi trên là cách biểu diễn dễ đọc của một cấu trúc tên. Nó không phải một khóa tài khoản toàn cục được bảo đảm duy nhất. Các CA khác nhau có thể phát hành chứng chỉ cho những chủ thể có Subject DN giống nhau; cùng một tổ chức cũng có thể có nhiều chứng chỉ mang cùng DN cho những khóa hoặc mục đích khác nhau.

### 2.1. DN mô tả tên trong một ngữ cảnh

DN được thiết kế để phân biệt tên trong một không gian đặt tên và theo quy tắc của các thuộc tính. Nó không tự mang theo một miền quản trị toàn cầu duy nhất. Ví dụ, hai tổ chức độc lập đều có thể có `O=Example Organization` và `CN=service-inventory`; nếu hệ thống chỉ dùng chuỗi DN, hai danh tính từ hai CA khác nhau có thể va chạm.

Ngay cả khi một CA cam kết Subject DN duy nhất trong phạm vi của mình, cam kết đó chỉ có ý nghĩa nếu bên xác thực biết CA nào đã phát hành chứng chỉ và tin cậy chính sách phát hành của CA đó. Vì vậy, phạm vi issuer là một phần quan trọng khi diễn giải DN.

### 2.2. Biểu diễn văn bản không phải định danh chuẩn tắc

DN có cấu trúc ASN.1. Khi hiển thị dưới dạng văn bản, các thuộc tính có thể được escape, mã hóa hoặc trình bày theo quy ước của công cụ. Những biểu diễn khác nhau có thể tương ứng với các giá trị tên tương đương theo quy tắc so khớp; ngược lại, hai chuỗi trông gần giống nhau có thể biểu diễn các giá trị khác nhau.

Các nguyên nhân gây khác biệt gồm:

- Cách escape dấu phẩy, dấu cộng, dấu bằng, dấu gạch chéo ngược hoặc khoảng trắng.
- Cách biểu diễn giá trị Unicode và dạng mã hóa chuỗi ASN.1.
- Quy tắc chuẩn hóa chữ hoa/chữ thường và khoảng trắng phụ thuộc loại thuộc tính.
- Cách hiển thị thứ tự RDN của công cụ hoặc thư viện.
- Một RDN có thể chứa nhiều thuộc tính, không chỉ một cặp tên-giá trị.

Do đó, không nên lấy chuỗi DN được in ra rồi so sánh bằng phép so sánh chuỗi đơn giản như thể nó là khóa định danh chuẩn tắc. Nếu chính sách buộc phải dùng DN, cần so sánh cấu trúc tên theo quy tắc matching phù hợp, không tự viết một quy trình chuẩn hóa bằng cách xóa dấu câu, chuyển toàn bộ thành chữ thường hoặc cắt chuỗi.

## 3. Common Name là một thuộc tính, không phải khóa tài khoản

Common Name là một thuộc tính trong DN, có OID `2.5.4.3`. Nó thường được dùng làm tên dễ đọc của một chủ thể, nhưng ý nghĩa cụ thể phụ thuộc hồ sơ cấp chứng chỉ. CN có thể là tên người, tên dịch vụ, tên thiết bị, tên tổ chức hoặc một nhãn mô tả khác.

Những giới hạn quan trọng của CN:

- **Không bảo đảm duy nhất:** nhiều chủ thể có thể cùng tên; nhiều CA có thể phát hành chứng chỉ với cùng CN.
- **Không có miền định danh rõ ràng:** chỉ nhìn CN không biết tên thuộc tổ chức, CA hay không gian tên nào.
- **Ý nghĩa không đồng nhất:** cùng thuộc tính có thể được dùng cho tên người, máy chủ, thiết bị hoặc dịch vụ.
- **Có thể thay đổi:** tên hiển thị, tổ chức, vai trò hoặc quy tắc cấp phát có thể thay đổi khi chứng chỉ được cấp lại.
- **Có thể xuất hiện nhiều lần:** một DN có thể có nhiều thuộc tính cùng loại trong cấu trúc tên; không nên giả định chỉ có đúng một CN.
- **Không nhất thiết là định danh máy chủ hiện đại:** với xác minh danh tính dịch vụ TLS hiện đại, quy tắc nhận diện dựa trên SAN thích hợp; không nên dùng CN làm phương án dự phòng khi SAN thiếu hoặc không khớp.

Ví dụ, hai chứng chỉ sau có cùng CN nhưng đại diện cho hai chủ thể khác nhau:

```text
Chứng chỉ A:
  Issuer = CA-Internal
  Subject = CN=payment-service, O=Example A

Chứng chỉ B:
  Issuer = CA-Partner
  Subject = CN=payment-service, O=Example B
```

Nếu hệ thống tìm tài khoản chỉ bằng `CN=payment-service`, hai chứng chỉ có thể bị ánh xạ vào cùng một tài khoản dù chúng đến từ hai miền tin cậy khác nhau. Đây là lỗi phân tách danh tính và có thể dẫn tới truy cập trái phép.

## 4. Vì sao Subject DN/CN không phù hợp làm khóa tài khoản trực tiếp?

Một khóa tài khoản tốt cần có tính duy nhất trong phạm vi hệ thống, ổn định trong vòng đời tài khoản, có quy tắc so sánh rõ ràng và không bị người không có thẩm quyền tự chọn. Subject DN và CN thường không đáp ứng đầy đủ các thuộc tính đó.

### 4.1. Va chạm giữa CA hoặc miền quản trị

Nếu hai CA được tin cậy phát hành cùng một Subject DN hoặc CN, việc tìm tài khoản theo tên có thể chọn nhầm principal. Việc thêm tên tổ chức vào DN không tự giải quyết triệt để nếu tổ chức có tên trùng, đổi tên hoặc CA không xác minh thuộc tính theo chính sách đủ chặt.

### 4.2. Thay đổi khi cấp lại chứng chỉ

Chứng chỉ có thể được cấp lại khi gia hạn, thay khóa, chuyển CA, thay đổi thông tin chủ thể hoặc cập nhật chính sách. Subject DN/CN có thể được giữ nguyên, thay đổi một phần hoặc thay đổi toàn bộ. Nếu hệ thống dùng DN làm khóa tài khoản, thay đổi tên có thể làm tài khoản cũ không được tìm thấy hoặc tạo ra một tài khoản mới ngoài ý muốn.

Ngược lại, nếu DN được giữ nguyên nhưng khóa riêng đã đổi, hệ thống có thể tiếp tục ánh xạ cùng principal. Điều đó có thể đúng nếu danh tính thực sự vẫn là một tài khoản và quy trình cấp phát đã xác minh lại danh tính; nhưng không nên tự động coi mọi chứng chỉ mới cùng DN là cùng chủ thể.

### 4.3. Chuẩn hóa không nhất quán

Hai hệ thống có thể hiển thị hoặc chuẩn hóa cùng DN theo cách khác nhau. Nếu một hệ thống bỏ khoảng trắng, hệ thống khác giữ khoảng trắng, hoặc một bên xử lý Unicode khác bên kia, việc tra cứu có thể cho kết quả không nhất quán. Kẻ tấn công cũng có thể khai thác khác biệt chuẩn hóa để tạo tên trông giống nhau với giá trị thực khác nhau.

### 4.4. CN có thể không phản ánh danh tính được xác minh

CA có thể ghi CN theo thông tin do bên yêu cầu cung cấp, theo quy ước nội bộ hoặc theo một thuộc tính hiển thị. Nếu quy trình đăng ký không xác minh rằng người yêu cầu có quyền sử dụng tên đó, CN chỉ là dữ liệu do bên phát hành ghi vào chứng chỉ, không phải bằng chứng đủ về quyền sở hữu tài khoản.

### 4.5. Tên không mang theo chính sách cấp quyền

Ngay cả khi CN hoặc DN là duy nhất, nó vẫn chỉ là dữ liệu nhận diện. Không nên suy ra vai trò quản trị, nhóm quyền hoặc quyền truy cập từ chuỗi tên nếu CA và hệ thống quản lý không có chính sách rõ ràng xác nhận các thuộc tính đó.

## 5. Ví dụ về lỗi ánh xạ tài khoản

Giả sử hệ thống mTLS có hai CA được chấp nhận: CA nội bộ phát hành chứng chỉ cho dịch vụ trong tổ chức và CA đối tác phát hành chứng chỉ cho các hệ thống tích hợp. Cả hai CA đều có thể phát hành chứng chỉ với `CN=reporting-service`.

Nếu máy chủ thực hiện logic:

```text
account = findAccountByCommonName(certificate.subject.CN)
```

thì chứng chỉ từ CA đối tác có thể bị ánh xạ vào tài khoản nội bộ `reporting-service`. Nếu tài khoản đó có quyền đọc dữ liệu nhạy cảm, đây là lỗi ánh xạ có thể trở thành lỗi phân quyền nghiêm trọng.

Một thiết kế an toàn hơn phải:

1. Xác minh chứng chỉ được phát hành từ CA được phép cho đúng nhóm danh tính.
2. Kiểm tra mục đích sử dụng và các thuộc tính định danh theo hồ sơ được phê duyệt.
3. Dùng định danh có namespace rõ ràng và duy nhất trong miền quản trị.
4. Tra cứu ánh xạ chính xác sang principal đã đăng ký.
5. Từ chối nếu không có ánh xạ hoặc có nhiều kết quả không phân biệt được.
6. Áp dụng quyền theo chính sách riêng sau khi principal được xác định.

Không được giải quyết trường hợp nhiều kết quả bằng cách chọn bản ghi đầu tiên, chọn tài khoản có quyền cao hơn hoặc bỏ qua issuer.

## 6. Những định danh có thể dùng thay cho DN/CN

Không có một định danh phù hợp cho mọi hệ thống. Cần chọn theo loại chủ thể, hồ sơ chứng chỉ, chính sách CA và yêu cầu vòng đời. Một số lựa chọn thường gặp:

| Định danh | Điều nó nhận diện | Ưu điểm | Giới hạn cần hiểu |
|---|---|---|---|
| SAN URI hoặc `otherName` theo hồ sơ được quản trị | Định danh dịch vụ, workload, thiết bị hoặc principal trong namespace cụ thể | Có thể mang định danh có cấu trúc và phạm vi rõ ràng | CA phải xác minh quyền yêu cầu; namespace và quy tắc duy nhất phải được quản trị |
| SAN email hoặc DNS | Địa chỉ email hoặc tên miền | Hữu ích khi danh tính gắn với hộp thư hoặc tên miền đã xác minh | Email/DNS có thể thay đổi hoặc được cấp lại cho chủ thể khác; cần quy tắc quyền sở hữu và vòng đời |
| Issuer + serial number | Một chứng chỉ cụ thể trong phạm vi CA phát hành | Số sê-ri được dùng để phân biệt chứng chỉ do cùng issuer cấp | Gia hạn hoặc cấp lại thường tạo serial mới; issuer DN đơn lẻ có thể không đủ phân biệt CA có tên giống nhau |
| Fingerprint của toàn chứng chỉ | Một phiên bản chứng chỉ cụ thể | Dễ nhận diện chính xác một chứng chỉ | Bất kỳ thay đổi nào trong chứng chỉ đều làm fingerprint thay đổi; không ổn định qua gia hạn |
| Fingerprint của SubjectPublicKeyInfo (SPKI) | Khóa công khai cụ thể | Có thể giữ nguyên khi chứng chỉ được cấp lại nhưng tái sử dụng cùng khóa | Thay khóa làm fingerprint thay đổi; cùng khóa có thể được gắn với nhiều chứng chỉ hoặc ngữ cảnh khác nhau |
| Định danh nội bộ bất biến | Principal hoặc tài khoản trong hệ thống quản trị | Phù hợp làm khóa chính tài khoản nếu được phát hành và quản lý đúng | Cần cơ chế tin cậy để CA đưa định danh vào chứng chỉ và ánh xạ chính xác |

Các lựa chọn này nhận diện những đối tượng khác nhau. Fingerprint chứng chỉ nhận diện một hiện vật chứng chỉ; SPKI fingerprint nhận diện khóa công khai; issuer+serial nhận diện một chứng chỉ trong phạm vi issuer; SAN URI hoặc định danh nội bộ có thể nhận diện một chủ thể logic. Không nên gọi tất cả là “ID tài khoản” mà không phân biệt mục tiêu.

## 7. SAN URI và otherName làm định danh có namespace

Subject Alternative Name (SAN) có thể chứa nhiều loại GeneralName, trong đó có `uniformResourceIdentifier` và `otherName`. Nếu hồ sơ cấp chứng chỉ quy định rõ cách biểu diễn principal, SAN có thể mang một định danh có namespace tốt hơn CN.

Ví dụ một SAN URI có thể biểu diễn danh tính dịch vụ theo miền quản trị:

```text
URI: spiffe://example.org/ns/payments/sa/ledger-writer
```

URI trên có các thành phần namespace và đường dẫn giúp phân biệt tổ chức, môi trường hoặc dịch vụ. Tuy nhiên, chuỗi URI chỉ đáng tin khi CA hoặc cơ quan đăng ký đã xác minh chủ thể có quyền nhận định danh đó và bên xác thực áp dụng đúng hồ sơ URI. Không được chấp nhận URI chỉ vì nó có cú pháp hợp lệ.

`otherName` cho phép mang định danh có kiểu được xác định bằng OID và cấu trúc dữ liệu tương ứng. Cách này phù hợp khi tổ chức có một namespace định danh riêng, nhưng cần tài liệu hóa:

- OID và kiểu dữ liệu được sử dụng.
- Cơ quan có quyền cấp định danh.
- Quy tắc duy nhất và cách chuẩn hóa.
- Quy trình xác minh quyền sở hữu principal.
- Cách xử lý thay đổi, thu hồi và cấp lại chứng chỉ.
- Hành vi khi bên xác thực không hỗ trợ hoặc không hiểu định danh đó.

SAN không tự động tốt hơn CN nếu giá trị SAN vẫn do người yêu cầu tùy ý chọn và không được xác minh. Giá trị của nó nằm ở khả năng biểu diễn định danh có kiểu và gắn với hồ sơ phát hành rõ ràng.

## 8. Issuer và serial number nhận diện chứng chỉ, không nhất thiết nhận diện tài khoản

Trong phạm vi một CA, số sê-ri chứng chỉ được dùng để phân biệt các chứng chỉ do CA đó phát hành. Vì vậy, kết hợp issuer với serial number có thể tạo ra khóa nhận diện một chứng chỉ cụ thể.

Ví dụ:

```text
Certificate identifier = (issuer namespace, serial number)
```

Khi triển khai, issuer namespace nên đủ mạnh để phân biệt các CA khác nhau có thể có cùng tên DN. Có thể sử dụng định danh khóa CA, fingerprint chứng chỉ CA hoặc một mã CA được quản trị độc lập, thay vì chỉ dùng chuỗi `Issuer DN`.

Giới hạn quan trọng là issuer+serial nhận diện chứng chỉ cụ thể. Khi chứng chỉ được gia hạn hoặc cấp lại, serial thường thay đổi. Nếu mục tiêu là duy trì liên kết tới cùng tài khoản qua nhiều chứng chỉ, cần một bảng ánh xạ quản lý vòng đời hoặc một định danh principal ổn định khác. Không nên coi serial mới là tài khoản mới nếu quy trình cấp lại đã xác minh cùng principal; cũng không nên tự động gộp hai serial chỉ vì Subject DN giống nhau.

## 9. Fingerprint chứng chỉ và SPKI fingerprint

Fingerprint của chứng chỉ thường là giá trị băm trên toàn bộ dữ liệu chứng chỉ DER. Nó nhận diện một phiên bản chứng chỉ cụ thể. Nếu CA cấp lại chứng chỉ với thời hạn hoặc serial mới, fingerprint sẽ thay đổi ngay cả khi Subject DN và khóa công khai giữ nguyên.

SPKI fingerprint là giá trị băm trên cấu trúc SubjectPublicKeyInfo, tức phần chứa thuật toán và khóa công khai. Nếu chứng chỉ mới tái sử dụng cùng khóa công khai, SPKI fingerprint có thể giữ nguyên. Nếu chủ thể xoay vòng khóa, giá trị này thay đổi.

| Thay đổi | Certificate fingerprint | SPKI fingerprint |
|---|---|---|
| Gia hạn chứng chỉ, giữ nguyên khóa | Thay đổi | Thường giữ nguyên |
| Cấp lại chứng chỉ với serial mới, giữ nguyên khóa | Thay đổi | Thường giữ nguyên |
| Thay cặp khóa | Thay đổi | Thay đổi |
| Cùng khóa được dùng trong hai chứng chỉ có nội dung khác nhau | Khác nhau | Có thể giống nhau |

Fingerprint hữu ích cho pinning hoặc nhận diện một đối tượng mật mã cụ thể, nhưng cần hiểu chi phí vòng đời. Nếu dùng certificate fingerprint làm khóa tài khoản, mỗi lần gia hạn có thể tạo ra một khóa tra cứu mới. Nếu dùng SPKI fingerprint, thay khóa sẽ làm mất liên kết cũ và một khóa được dùng trong nhiều ngữ cảnh có thể bị gộp nhầm.

## 10. Nếu vẫn phải dùng Subject DN thì cần điều kiện gì?

Trong một số hệ thống kế thừa, Subject DN có thể là thuộc tính được quy định trong hồ sơ chứng chỉ và được dùng làm một phần của khóa ánh xạ. Nếu không thể thay đổi ngay, cần bổ sung ràng buộc để tránh coi DN đơn lẻ là định danh toàn cục.

Các biện pháp tối thiểu:

1. Giới hạn issuer hoặc trust anchor được phép cung cấp danh tính.
2. So sánh DN theo cấu trúc và quy tắc matching phù hợp, không so sánh chuỗi hiển thị tùy ý.
3. Xác định rõ thuộc tính nào bắt buộc, có được phép lặp hay không và giá trị nào được coi là hợp lệ.
4. Không dùng CN đơn lẻ; nếu DN tham gia khóa ánh xạ, phải kết hợp namespace issuer và các thuộc tính đã được CA xác minh.
5. Từ chối DN thiếu thuộc tính bắt buộc, mơ hồ hoặc có nhiều kết quả ánh xạ.
6. Ghi nhận ánh xạ trong một bảng quản trị có phê duyệt thay vì tự tạo tài khoản từ bất kỳ DN mới nào.
7. Xử lý rõ việc đổi tên, đổi CA, cấp lại chứng chỉ và thay khóa.
8. Không suy ra quyền quản trị từ `O`, `OU`, `CN` hoặc chuỗi tên nếu không có chính sách thuộc tính và xác minh tương ứng.

Khi so sánh DN, nên dùng bộ xử lý tên X.500/X.509 tuân theo quy tắc matching của các thuộc tính. Việc tự chuyển tất cả giá trị sang chữ thường, loại bỏ dấu, xóa khoảng trắng hoặc sắp xếp lại chuỗi có thể làm hai DN khác nhau trở thành một, hoặc khiến hai biểu diễn tương đương bị xem là khác nhau.

## 11. Thiết kế bảng ánh xạ principal an toàn

Một mô hình quản lý có thể tách định danh chứng chỉ khỏi định danh tài khoản:

```text
Chứng chỉ đã xác thực
  ├─ Trust anchor / issuer namespace
  ├─ SAN URI hoặc định danh theo hồ sơ
  ├─ Certificate serial / fingerprint
  └─ SPKI fingerprint
          │
          ▼
Chính sách ánh xạ đã quản trị
          │
          ▼
Principal ID bất biến trong hệ thống
          │
          ▼
Chính sách cấp quyền
```

Ví dụ cấu trúc dữ liệu khái niệm:

| Trường | Mục đích |
|---|---|
| `principal_id` | Khóa nội bộ bất biến của tài khoản hoặc dịch vụ |
| `issuer_id` | Namespace của CA được quản trị và chấp nhận |
| `certificate_serial` | Nhận diện chứng chỉ cụ thể đang được đăng ký |
| `identity_type` | Loại định danh được dùng, ví dụ URI SAN hoặc định danh doanh nghiệp |
| `identity_value` | Giá trị định danh đã được xác minh theo hồ sơ |
| `spki_fingerprint` | Tham chiếu khóa công khai để kiểm soát việc thay khóa nếu cần |
| `status` | Trạng thái ánh xạ, ví dụ active, suspended hoặc revoked |
| `valid_from` / `valid_until` | Khoảng thời gian ánh xạ được phép sử dụng |

Đây là mô hình tham khảo. Một hệ thống có thể dùng cấu trúc khác, nhưng cần giữ được quan hệ giữa principal, issuer, chứng chỉ, khóa và trạng thái vòng đời. Khóa tài khoản nội bộ nên là một định danh do hệ thống quản trị cấp, không phải một chuỗi tên có thể thay đổi theo chứng chỉ.

## 12. Xử lý gia hạn, thay khóa và chuyển CA

Ánh xạ danh tính cần hoạt động đúng khi chứng chỉ thay đổi. Các trường hợp thường gặp:

### 12.1. Gia hạn, giữ nguyên khóa

Chứng chỉ mới có thể có serial và fingerprint mới nhưng giữ nguyên SPKI và định danh SAN. Nếu chính sách xác nhận đây là lần gia hạn hợp lệ của cùng principal, bảng ánh xạ có thể đăng ký chứng chỉ mới vào principal hiện tại. Chứng chỉ cũ cần được ngừng chấp nhận đúng thời điểm hoặc theo chính sách chuyển tiếp.

### 12.2. Thay cặp khóa

Khi thay khóa, SPKI fingerprint thay đổi. Hệ thống cần xác minh chứng chỉ mới được cấp cho cùng principal theo quy trình đã phê duyệt, sau đó cập nhật liên kết khóa. Không nên tự động chấp nhận khóa mới chỉ vì CN hoặc DN trùng với chứng chỉ cũ.

### 12.3. Chuyển CA

Khi chuyển từ CA này sang CA khác, issuer namespace thay đổi. Cần có quy trình chuyển đổi được kiểm soát, xác minh danh tính độc lập và cập nhật trust anchor. Không nên bỏ issuer khỏi khóa ánh xạ chỉ để chứng chỉ từ CA mới tự động khớp bản ghi cũ.

### 12.4. Đổi tên hoặc thay đổi thuộc tính chủ thể

Tên hiển thị, OU hoặc CN có thể thay đổi khi tổ chức tái cơ cấu hoặc chủ thể đổi tên. Nếu principal nội bộ vẫn là cùng một thực thể, cần cập nhật thuộc tính mô tả theo quy trình quản trị nhưng giữ nguyên principal ID. Nếu thay đổi phản ánh chủ thể khác, cần tạo ánh xạ mới và thu hồi ánh xạ cũ.

### 12.5. Thu hồi hoặc khóa tài khoản

Khi chứng chỉ bị thu hồi, khóa bị lộ hoặc tài khoản bị vô hiệu hóa, cần cập nhật cả trạng thái chứng chỉ và trạng thái ánh xạ. Không được để một chứng chỉ đã bị thu hồi tiếp tục được ánh xạ sang principal active chỉ vì DN/CN vẫn khớp.

## 13. Ngăn chặn nhầm lẫn và chiếm quyền tài khoản

Các lỗi ánh xạ có thể tạo ra rủi ro nghiêm trọng hơn lỗi hiển thị tên. Một số nguyên tắc phòng vệ:

- **Allowlist issuer:** chỉ chấp nhận CA được phê duyệt cho loại principal đang xác thực.
- **Ràng buộc định danh:** chỉ dùng SAN hoặc thuộc tính được quy định trong hồ sơ phát hành và đã được CA xác minh.
- **Không tự động tạo tài khoản từ CN:** tài khoản mới cần quy trình đăng ký, phê duyệt và gắn định danh rõ ràng.
- **Từ chối khi mơ hồ:** nếu một định danh khớp nhiều principal, không chọn ngẫu nhiên hoặc theo thứ tự kết quả.
- **Không fallback khi định danh chính không khớp:** không chuyển sang CN hoặc DN khác để “cứu” xác thực.
- **Tách xác thực và cấp quyền:** ánh xạ principal thành công không có nghĩa mọi quyền đều được cấp.
- **Bảo vệ thay đổi ánh xạ:** thêm, xóa hoặc chuyển chứng chỉ giữa các principal cần kiểm soát và kiểm toán.
- **Kiểm tra thu hồi và trạng thái:** cập nhật ánh xạ khi chứng chỉ, khóa hoặc tài khoản bị vô hiệu hóa.
- **Giới hạn phạm vi chứng chỉ:** tránh dùng một chứng chỉ chung cho nhiều người hoặc dịch vụ không liên quan.
- **Giám sát thay đổi bất thường:** phát hiện cùng định danh xuất hiện từ nhiều issuer, nhiều khóa hoặc nhiều môi trường không mong đợi.

Nếu một chứng chỉ đại diện cho một dịch vụ dùng chung bởi nhiều người, principal được xác thực nên phản ánh danh tính dịch vụ đó. Không được coi chứng chỉ dịch vụ là bằng chứng rằng một người cụ thể đã đăng nhập; danh tính người dùng cần được xác minh riêng ở tầng phù hợp.

## 14. Các tình huống kiểm thử

| Tình huống | Kết quả mong đợi |
|---|---|
| Hai CA khác nhau phát hành chứng chỉ có cùng CN | Không ánh xạ cùng principal chỉ dựa vào CN; issuer và namespace phải được xét |
| Hai chứng chỉ có cùng Subject DN nhưng khóa khác nhau | Áp dụng chính sách ánh xạ; không tự coi là cùng danh tính |
| DN có biểu diễn văn bản khác nhưng cấu trúc tương đương theo matching rules | So sánh theo quy tắc tên chuẩn, không theo chuỗi hiển thị thô |
| CN bị thay đổi khi cấp lại chứng chỉ nhưng principal ID không đổi | Cập nhật thuộc tính mô tả theo quy trình; không tạo tài khoản mới chỉ vì CN đổi |
| Chứng chỉ mới có serial và fingerprint mới nhưng giữ cùng định danh SAN đã xác minh | Có thể liên kết với principal hiện tại nếu quy trình gia hạn xác nhận đúng chủ thể |
| Chứng chỉ mới giữ CN nhưng đổi sang CA không được phép | Từ chối trước bước ánh xạ principal |
| SAN URI không thuộc namespace được phép | Từ chối hoặc không ánh xạ theo chính sách |
| Một định danh khớp nhiều tài khoản | Từ chối do mơ hồ và yêu cầu xử lý dữ liệu ánh xạ |
| Chứng chỉ bị thu hồi nhưng DN/CN vẫn khớp | Từ chối chứng chỉ; không tiếp tục dựa vào bản ghi tên |
| SPKI fingerprint giữ nguyên sau gia hạn | Nhận diện cùng khóa, nhưng vẫn xác minh chứng chỉ và chính sách mới |
| SPKI fingerprint thay đổi sau rekey | Chỉ cập nhật principal khi quy trình thay khóa đã được phê duyệt và xác minh |
| Chứng chỉ máy khách dùng chung cho nhiều người | Ánh xạ tới principal dịch vụ/thiết bị dùng chung nếu được phép; không gán tùy tiện cho một người |

## 15. Quy trình rà soát một chính sách identity mapping

Khi đánh giá hệ thống đang dùng Subject DN hoặc CN làm khóa tài khoản, hãy lần theo các câu hỏi sau:

1. Chứng chỉ được chấp nhận từ những trust anchor và CA nào?
2. CA xác minh những thuộc tính nào trước khi đưa chúng vào Subject DN hoặc SAN?
3. Hệ thống dùng toàn bộ DN, một thuộc tính CN hay một định danh khác để tìm principal?
4. Việc so sánh DN có dùng quy tắc matching phù hợp hay chỉ so sánh chuỗi hiển thị?
5. Có thể có nhiều chứng chỉ hoặc nhiều CA cùng phát hành một CN/DN không?
6. Khi gia hạn, thay khóa hoặc chuyển CA, ánh xạ principal được cập nhật ra sao?
7. Có định danh ổn định trong SAN URI, `otherName` hoặc namespace được quản trị không?
8. Nếu dùng issuer+serial hoặc fingerprint, hệ thống xử lý cấp lại chứng chỉ như thế nào?
9. Hệ thống có từ chối khi ánh xạ không tồn tại, trùng lặp hoặc mơ hồ không?
10. Chứng chỉ bị thu hồi hoặc tài khoản bị khóa có làm vô hiệu hóa ánh xạ và phiên liên quan không?
11. Quyền truy cập có được tính riêng từ principal đã xác thực không?
12. Các thay đổi ánh xạ có người chịu trách nhiệm, phê duyệt và dấu vết kiểm toán không?

## 16. Nguyên tắc thiết kế cần ghi nhớ

Subject DN là tên phân biệt có cấu trúc; CN là một thuộc tính trong tên đó. Cả hai có thể hữu ích để mô tả chủ thể hoặc hỗ trợ tra cứu, nhưng không mặc nhiên là khóa tài khoản duy nhất và ổn định. DN có thể va chạm giữa các CA, cách biểu diễn văn bản có thể khác nhau, còn CN có ý nghĩa không đồng nhất và dễ thay đổi.

Một thiết kế an toàn cần xác minh chứng chỉ trước, giới hạn issuer theo miền tin cậy, chọn định danh được CA xác minh và quản trị rõ ràng, rồi ánh xạ sang principal ID bất biến. SAN URI hoặc `otherName` theo hồ sơ phù hợp có thể cung cấp namespace rõ ràng; issuer+serial, certificate fingerprint và SPKI fingerprint có thể hữu ích cho các mục tiêu nhận diện khác nhau nhưng đều có giới hạn vòng đời riêng. Khi chứng chỉ được gia hạn, thay khóa, chuyển CA hoặc thu hồi, ánh xạ phải được cập nhật có kiểm soát. Cuối cùng, principal đã xác thực vẫn phải đi qua chính sách cấp quyền riêng.

## Tài liệu chuẩn tham khảo

- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
- RFC 4514 — Lightweight Directory Access Protocol (LDAP): String Representation of Distinguished Names.
- RFC 4517 — Lightweight Directory Access Protocol (LDAP): Syntaxes and Matching Rules.
- RFC 9525 — Service Identity in TLS.
