# Phân biệt kiểm tra dấu critical với việc thực thi phần mở rộng đó

Chứng chỉ X.509 có thể chứa các phần mở rộng (extensions) để mô tả mục đích sử dụng khóa, giới hạn CA, tên định danh, chính sách và nhiều thuộc tính khác. Mỗi phần mở rộng có một cờ `critical` cho biết bên xử lý chứng chỉ phải coi phần mở rộng đó là bắt buộc phải hiểu và xử lý theo định nghĩa của nó. Tuy nhiên, **đọc được cờ critical hoặc nhận ra mã OID của phần mở rộng không đồng nghĩa với việc đã thực thi ngữ nghĩa của phần mở rộng**.

Một hệ thống có thể phân tích được cấu trúc chứng chỉ và nhận diện một phần mở rộng, nhưng vẫn mắc lỗi bảo mật nếu không áp dụng các giới hạn mà phần mở rộng quy định. Ví dụ, nhận ra `Basic Constraints` nhưng không kiểm tra trường `cA` và `pathLenConstraint` có thể khiến một chứng chỉ không có quyền CA bị dùng để phát hành chứng chỉ khác. Tương tự, đọc được `Name Constraints` mà không áp dụng giới hạn tên cho các chứng chỉ cấp dưới sẽ làm mất tác dụng của ràng buộc.

Bài học này phân biệt ba việc: đọc cờ critical, nhận diện và giải mã phần mở rộng, và thực thi đầy đủ ngữ nghĩa của phần mở rộng trong quá trình xác thực chứng chỉ. Đây là các nguyên tắc bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Cấu trúc một phần mở rộng X.509

Trong chứng chỉ X.509 phiên bản 3, các phần mở rộng được chứa trong trường `extensions` của phần `TBSCertificate`. Mỗi phần mở rộng có cấu trúc khái quát gồm ba thành phần:

| Thành phần | Ý nghĩa |
|---|---|
| `extnID` | Mã định danh đối tượng (OID) cho biết loại phần mở rộng |
| `critical` | Cờ Boolean cho biết phần mở rộng có bắt buộc phải được hiểu và xử lý hay không; mặc định là `FALSE` nếu trường này không xuất hiện |
| `extnValue` | Dữ liệu của phần mở rộng, được đóng trong kiểu OCTET STRING; nội dung bên trong được mã hóa theo cấu trúc ASN.1 riêng của phần mở rộng |

Ví dụ về các OID thường gặp:

| Phần mở rộng | OID | Ngữ nghĩa chính |
|---|---|---|
| Basic Constraints | `2.5.29.19` | Cho biết chứng chỉ có đại diện cho CA hay không và giới hạn độ sâu CA |
| Key Usage | `2.5.29.15` | Giới hạn các thao tác mật mã mà khóa trong chứng chỉ được phép thực hiện |
| Extended Key Usage | `2.5.29.37` | Chỉ rõ các mục đích sử dụng mở rộng của chứng chỉ |
| Subject Alternative Name | `2.5.29.17` | Chứa các định danh thay thế như DNS, địa chỉ IP, email hoặc URI |
| Name Constraints | `2.5.29.30` | Giới hạn không gian tên mà CA được phép cấp cho các chứng chỉ phía dưới |
| Certificate Policies | `2.5.29.32` | Công bố các chính sách chứng chỉ áp dụng |
| Policy Constraints | `2.5.29.36` | Điều khiển cách xử lý và yêu cầu chính sách trong đường dẫn |

Với phần mở rộng X.509 chuẩn, `extnValue` chứa dữ liệu ASN.1 được mã hóa DER của kiểu dữ liệu được định nghĩa cho OID đó. Vì vậy, một hệ thống cần biết cả OID lẫn cấu trúc dữ liệu tương ứng để diễn giải đúng nội dung. Chỉ nhìn thấy OID hoặc giải mã được lớp OCTET STRING bên ngoài chưa đủ để xác nhận đã xử lý phần mở rộng.

## 2. Cờ critical có ý nghĩa gì?

Cờ `critical` là một chỉ thị về cách bên xử lý chứng chỉ phải phản ứng khi gặp phần mở rộng. Nó không phải điểm số rủi ro, không nói rằng phần mở rộng đó quan trọng hơn mọi phần mở rộng khác trong mọi ngữ cảnh, và cũng không thay thế việc đọc nội dung của phần mở rộng.

Quy tắc cốt lõi trong hồ sơ X.509 là:

- Nếu một chứng chỉ chứa phần mở rộng được đánh dấu critical mà bên xử lý không nhận diện hoặc không thể xử lý theo định nghĩa, chứng chỉ phải bị từ chối.
- Nếu phần mở rộng không được đánh dấu critical và bên xử lý không nhận diện nó, hồ sơ X.509 cho phép bỏ qua phần mở rộng đó trong những trường hợp phù hợp.
- Nếu bên xử lý nhận diện phần mở rộng, nó vẫn phải áp dụng ngữ nghĩa của phần mở rộng khi ngữ nghĩa đó liên quan đến việc xác thực hoặc mục đích sử dụng chứng chỉ.

Điều này tạo ra sự khác biệt giữa “không biết phần mở rộng” và “biết OID nhưng không thực thi giá trị”. Với phần mở rộng critical, cả hai đều không thể được coi là đã xử lý thành công. Nếu hệ thống biết `Name Constraints` là gì nhưng chỉ lưu giá trị vào bộ nhớ mà không áp dụng giới hạn tên, nó chưa hoàn thành nghĩa vụ xử lý.

## 3. Ba cấp độ xử lý cần phân biệt

Một quy trình xử lý chứng chỉ nên phân biệt ít nhất ba cấp độ:

1. **Nhận diện cờ critical:** đọc giá trị Boolean của trường `critical`, hoặc áp dụng giá trị mặc định `FALSE` khi trường vắng mặt.
2. **Nhận diện và phân tích phần mở rộng:** nhận biết OID, giải mã `extnValue` theo cấu trúc ASN.1 tương ứng và xác định kiểu cũng như giá trị của phần mở rộng.
3. **Thực thi ngữ nghĩa:** áp dụng các quy tắc mà phần mở rộng yêu cầu vào chứng chỉ hiện tại, các chứng chỉ khác trên đường dẫn hoặc quyết định xác thực của ứng dụng.

```text
Đọc chứng chỉ X.509
       │
       ▼
Đọc OID và cờ critical
       │
       ▼
Nhận diện và giải mã extnValue
       │
       ▼
Áp dụng ngữ nghĩa phần mở rộng
       │
       ├─ Xử lý thành công ──> Ghi nhận đã xử lý
       │
       └─ Không hiểu/không thể xử lý
                    │
                    ▼
         Nếu critical: từ chối chứng chỉ
```

Sơ đồ mô tả luồng khái quát. Trong thực tế, các phần mở rộng có thể được xử lý ở những giai đoạn khác nhau: một số ảnh hưởng đến xác thực đường dẫn CA, một số ảnh hưởng đến mục đích sử dụng hoặc danh tính dịch vụ. Điều quan trọng là hệ thống phải biết phần mở rộng nào đã được xử lý và không được đánh dấu thành công chỉ vì bộ phân tích đã đọc được OID.

## 4. Nhận diện OID không đồng nghĩa với thực thi

Một bộ phân tích có thể có bảng tra cứu OID và hiển thị tên phần mở rộng. Điều đó chỉ chứng minh hệ thống nhận diện được loại dữ liệu. Để xử lý đúng, hệ thống còn phải:

- Giải mã `extnValue` theo đúng kiểu ASN.1 được định nghĩa.
- Kiểm tra cấu trúc và giá trị nằm trong phạm vi hợp lệ.
- Xác định ngữ cảnh áp dụng, ví dụ chứng chỉ CA hay chứng chỉ cuối (end-entity), vị trí trong đường dẫn và mục đích xác thực.
- Áp dụng giới hạn hoặc điều kiện mà phần mở rộng mô tả.
- Truyền kết quả xử lý tới các bước xác thực tiếp theo.
- Từ chối khi không thể thực hiện ngữ nghĩa bắt buộc hoặc khi dữ liệu sai định dạng.

Ví dụ, hệ thống có thể nhận ra OID `2.5.29.19` là `Basic Constraints` và giải mã được `cA = FALSE`. Nếu chứng chỉ đó đang được dùng làm CA để xác minh chữ ký của chứng chỉ cấp dưới, chỉ nhận diện OID là không đủ. Hệ thống phải áp dụng giá trị `cA = FALSE` và từ chối vai trò CA đó.

Tương tự, một hệ thống có thể nhận ra `Key Usage` nhưng không kiểm tra bit `keyCertSign` khi chứng chỉ CA được dùng để xác minh chữ ký chứng chỉ khác. Trong trường hợp đó, phần mở rộng đã được phân tích nhưng chưa được thực thi đúng ngữ nghĩa.

## 5. Phần mở rộng critical không được hỗ trợ

Giả sử một chứng chỉ chứa một OID critical do một hồ sơ ứng dụng riêng định nghĩa. Nếu bên xác thực không biết OID đó hoặc không có bộ xử lý hiểu ngữ nghĩa của nó, bên xác thực không thể biết liệu phần mở rộng có đặt ra giới hạn quan trọng nào đối với việc sử dụng chứng chỉ hay không.

Theo quy tắc X.509, chứng chỉ phải bị từ chối khi có phần mở rộng critical không được nhận diện hoặc không thể xử lý. Không được bỏ qua nó rồi tiếp tục xác thực như thể phần mở rộng không tồn tại.

Ví dụ:

| Tình huống | Hành vi phù hợp |
|---|---|
| OID critical hoàn toàn không được hỗ trợ | Từ chối chứng chỉ |
| OID được nhận diện nhưng không giải mã được `extnValue` | Từ chối chứng chỉ |
| OID được giải mã nhưng giá trị không hợp lệ theo định nghĩa | Từ chối chứng chỉ |
| OID được giải mã nhưng hệ thống không áp dụng được ngữ nghĩa bắt buộc | Từ chối chứng chỉ |
| OID critical được hỗ trợ và ngữ nghĩa được áp dụng đầy đủ | Có thể tiếp tục các bước xác thực khác |

Không nên có cơ chế “bỏ qua cảnh báo critical” chỉ để làm cho kết nối thành công. Nếu hệ thống cần hỗ trợ phần mở rộng riêng, phải triển khai hoặc tích hợp bộ xử lý có thể kiểm tra đúng ngữ nghĩa, sau đó kiểm thử và quản trị phiên bản tương thích.

## 6. Phần mở rộng non-critical không có nghĩa là vô nghĩa

Một phần mở rộng có `critical = FALSE` có thể được bỏ qua nếu bên xử lý không nhận diện nó, theo quy tắc chung của X.509. Nhưng điều đó không có nghĩa phần mở rộng non-critical luôn không quan trọng hoặc ứng dụng được phép bỏ qua nội dung mà nó hiểu.

Ví dụ, `Extended Key Usage` có thể được đánh dấu critical hoặc non-critical. Nếu EKU có mặt, chứng chỉ được giới hạn cho các mục đích được liệt kê; bên tin cậy phải kiểm tra mục đích sử dụng thực tế có phù hợp hay không. Việc EKU không critical không cho phép một ứng dụng sử dụng chứng chỉ máy chủ cho mục đích không được liệt kê.

Tương tự, nếu một ứng dụng dựa vào SAN để xác minh tên dịch vụ, ứng dụng phải kiểm tra tên mong đợi với SAN phù hợp dù SAN có được đánh dấu critical hay không. Cờ critical điều khiển nghĩa vụ xử lý phần mở rộng đối với bên triển khai; nó không thay thế yêu cầu nghiệp vụ hoặc chính sách xác thực cụ thể.

## 7. Ví dụ thực thi ngữ nghĩa của các phần mở rộng phổ biến

### 7.1. Basic Constraints

`Basic Constraints` xác định chứng chỉ có thể được sử dụng như chứng chỉ CA hay không và có thể giới hạn số cấp CA phía dưới bằng `pathLenConstraint`.

Để thực thi đúng, bên xác thực cần:

- Kiểm tra `cA` có được đặt thành `TRUE` khi chứng chỉ được dùng làm CA hay không.
- Áp dụng `pathLenConstraint` để giới hạn số CA trung gian được phép nằm dưới CA đó trong đường dẫn.
- Xem xét `Basic Constraints` cùng `Key Usage` và các quy tắc CA khác.
- Không suy luận quyền phát hành chỉ từ việc chứng chỉ có tên hoặc thuộc tính giống CA.

Ví dụ, nếu `cA = FALSE`, chứng chỉ không được dùng để xác minh chữ ký của chứng chỉ cấp dưới với vai trò CA. Nếu `pathLenConstraint = 0`, CA đó không cho phép có thêm CA trung gian ở phía dưới theo quy tắc áp dụng.

### 7.2. Key Usage

`Key Usage` giới hạn các thao tác được phép với khóa công khai trong chứng chỉ. Các bit thường gặp gồm `digitalSignature`, `keyEncipherment`, `keyAgreement`, `keyCertSign` và `cRLSign`.

Thực thi ngữ nghĩa có nghĩa là đối chiếu vai trò thực tế với các bit được đặt. Ví dụ:

- Khi chứng chỉ CA được dùng để ký chứng chỉ khác, cần kiểm tra quyền `keyCertSign` theo quy tắc áp dụng.
- Khi chứng chỉ được dùng để xác minh chữ ký số của chủ thể, cần kiểm tra mục đích và bit sử dụng phù hợp.
- Không được bỏ qua giới hạn Key Usage chỉ vì chữ ký chứng chỉ hoặc chuỗi CA hợp lệ.

### 7.3. Name Constraints

`Name Constraints` giới hạn không gian tên mà CA trung gian được phép cấp cho các chứng chỉ phía dưới. Ràng buộc có thể áp dụng cho các loại định danh như DNS, địa chỉ email, URI, địa chỉ IP hoặc tên phân biệt.

Thực thi ngữ nghĩa cần kiểm tra các định danh của chứng chỉ phía dưới có nằm trong tập tên được phép (permitted subtrees) và không nằm trong tập bị cấm (excluded subtrees) hay không. Ràng buộc phải được tích lũy và áp dụng xuyên suốt đường dẫn theo quy tắc X.509. Chỉ đọc OID `Name Constraints` hoặc lưu danh sách miền được phép mà không so khớp các tên ở chứng chỉ cấp dưới là chưa đủ.

### 7.4. Extended Key Usage

`Extended Key Usage` (EKU) chỉ ra các mục đích sử dụng mở rộng, chẳng hạn xác thực máy chủ, xác thực máy khách hoặc ký mã. Bên xác thực phải đối chiếu mục đích của phiên với EKU khi phần mở rộng có mặt. Nếu mục đích yêu cầu không được cho phép, chứng chỉ không phù hợp với phiên đó.

EKU có thể được đánh dấu critical hoặc non-critical tùy hồ sơ. Dù cờ critical có giá trị nào, khi ứng dụng dựa vào chứng chỉ cho một mục đích cụ thể, ứng dụng vẫn phải áp dụng giới hạn EKU.

### 7.5. Subject Alternative Name

SAN chứa các định danh như `dNSName`, `iPAddress`, `rfc822Name` hoặc URI. Để thực thi, bên xác thực phải so sánh danh tính tham chiếu với loại định danh phù hợp và theo quy tắc so khớp của giao thức. Ví dụ, xác minh địa chỉ IP cần mục SAN kiểu `iPAddress`; một chuỗi trông giống IP trong `dNSName` không thay thế được nó.

Nếu Subject DN rỗng, hồ sơ X.509 yêu cầu SAN phải được đánh dấu critical. Khi đó, bên xử lý phải hiểu và sử dụng SAN để xác định chủ thể; không thể bỏ qua phần mở rộng rồi tiếp tục dựa vào CN không tồn tại.

### 7.6. Certificate Policies và Policy Constraints

`Certificate Policies` có thể nêu các chính sách mà chứng chỉ được phát hành theo. `Policy Constraints` và các phần mở rộng liên quan có thể ảnh hưởng đến cách chính sách được truyền và kiểm tra trong đường dẫn.

Thực thi các phần mở rộng này không chỉ là hiển thị OID hoặc policy identifier. Bộ xác thực cần áp dụng thuật toán chính sách chứng chỉ và chính sách ban đầu được yêu cầu bởi bên tin cậy. Nếu hệ thống không hỗ trợ chính sách bắt buộc, không được coi việc nhận diện OID là đã đáp ứng điều kiện.

## 8. Xử lý phần mở rộng ở các giai đoạn khác nhau

Không phải mọi phần mở rộng đều được áp dụng ở cùng một thời điểm. Một số phần mở rộng tác động đến việc xây dựng và xác thực đường dẫn CA; một số được kiểm tra khi xác định mục đích sử dụng hoặc danh tính của chứng chỉ đích.

| Phần mở rộng | Ngữ cảnh xử lý chính | Ví dụ ngữ nghĩa phải áp dụng |
|---|---|---|
| Basic Constraints | Xác thực đường dẫn CA | CA có được phép phát hành; giới hạn path length |
| Key Usage | Xác thực vai trò khóa và CA | Có quyền ký chứng chỉ, ký CRL hoặc thao tác phù hợp không |
| Name Constraints | Xác thực đường dẫn | Tên của các chứng chỉ phía dưới có nằm trong phạm vi được phép không |
| Certificate Policies | Xác thực chính sách đường dẫn | Chính sách yêu cầu có được thỏa mãn qua chuỗi không |
| Extended Key Usage | Kiểm tra mục đích sử dụng chứng chỉ | Chứng chỉ có phù hợp vai trò máy chủ, máy khách hoặc mục đích khác không |
| Subject Alternative Name | Xác minh danh tính chủ thể | Tên DNS, IP hoặc định danh khác có khớp đối tượng cần xác thực không |

Một thư viện có thể thực hiện một số kiểm tra trong quá trình path validation và để lại các kiểm tra khác cho ứng dụng gọi nó. Người tích hợp cần hiểu rõ ranh giới đó. Không được giả định rằng “đường dẫn đã hợp lệ” đồng nghĩa với “mọi yêu cầu về danh tính và mục đích của ứng dụng đã được kiểm tra”.

## 9. Theo dõi các phần mở rộng critical đã được xử lý

Một quy trình xác thực vững chắc cần duy trì trạng thái xử lý cho các phần mở rộng critical của từng chứng chỉ trong đường dẫn. Cách tổ chức khái quát:

1. Đọc danh sách phần mở rộng trong chứng chỉ.
2. Với mỗi phần mở rộng, xác định OID và cờ critical.
3. Chọn bộ xử lý đúng với OID và ngữ cảnh chứng chỉ.
4. Giải mã dữ liệu theo cấu trúc được định nghĩa.
5. Áp dụng các điều kiện, giới hạn và chính sách mà phần mở rộng quy định.
6. Chỉ ghi nhận đã xử lý khi toàn bộ bước bắt buộc hoàn tất thành công.
7. Sau khi xử lý chứng chỉ, kiểm tra còn phần mở rộng critical nào chưa được xử lý hay không.
8. Nếu còn phần mở rộng critical chưa xử lý, từ chối chứng chỉ hoặc đường dẫn theo quy tắc áp dụng.

Pseudocode minh họa:

```text
for each certificate in path:
    for each extension in certificate.extensions:
        handler = findHandler(extension.oid)

        if handler is absent:
            if extension.critical:
                reject certificate
            else:
                continue

        value = decode(extension.extnValue, handler.expectedType)
        if decoding failed:
            reject certificate

        if handler.apply(value, certificate, pathContext) failed:
            reject certificate

        mark extension as processed

    if any critical extension remains unprocessed:
        reject certificate
```

Đây là mô hình khái niệm. Một triển khai thực tế phải tuân theo thứ tự và quy tắc của các chuẩn liên quan, bao gồm xử lý phần mở rộng ở cấp đường dẫn và ở cấp ứng dụng. Pseudocode nhấn mạnh rằng trạng thái “đã xử lý” chỉ được ghi nhận sau khi ngữ nghĩa đã được áp dụng, không phải ngay khi OID được nhận diện.

## 10. Lỗi thường gặp khi chỉ kiểm tra dấu critical

| Lỗi | Vì sao nguy hiểm | Cách xử lý đúng |
|---|---|---|
| Chỉ đọc cờ critical rồi tiếp tục | Không biết phần mở rộng đặt ra điều kiện gì | Nhận diện OID, giải mã và áp dụng ngữ nghĩa |
| Nhận diện OID nhưng bỏ qua giá trị | Bỏ qua giới hạn hoặc quyền được định nghĩa trong phần mở rộng | Xác thực nội dung và áp dụng các điều kiện vào đúng ngữ cảnh |
| Coi phần mở rộng non-critical là không quan trọng | Có thể bỏ qua EKU, SAN hoặc chính sách mà ứng dụng cần kiểm tra | Áp dụng ngữ nghĩa khi phần mở rộng liên quan đến mục đích xác thực |
| Bỏ qua OID critical không hỗ trợ | Có thể chấp nhận chứng chỉ dù không biết một giới hạn bắt buộc | Từ chối chứng chỉ theo quy tắc X.509 |
| Đánh dấu đã xử lý ngay sau khi parse | Parser có thể hiểu cú pháp nhưng chưa thực thi quy tắc | Chỉ đánh dấu sau khi xử lý ngữ nghĩa thành công |
| Chỉ kiểm tra phần mở rộng trên chứng chỉ đích | Có thể bỏ qua ràng buộc critical ở CA trung gian | Xử lý các phần mở rộng trên từng chứng chỉ trong đường dẫn |
| Dùng một bộ xử lý chung cho mọi OID | Mỗi phần mở rộng có cấu trúc và ngữ nghĩa riêng | Dùng bộ xử lý theo OID và phiên bản chuẩn tương ứng |
| Tự động bỏ qua dữ liệu sai định dạng | Có thể tạo cách diễn giải khác nhau giữa các bên | Từ chối dữ liệu không thể phân tích hoặc xử lý an toàn |

Một lỗi tinh vi là bộ phân tích ghi nhận một OID nằm trong danh sách “được hỗ trợ”, nhưng đường đi xác thực thực tế không gọi bộ xử lý tương ứng. Danh sách hỗ trợ chỉ là khai báo năng lực; cần xác minh bằng kiểm thử rằng ngữ nghĩa được thực thi trên dữ liệu chứng chỉ thật.

## 11. Kiểm thử việc thực thi phần mở rộng

Kiểm thử không nên chỉ xác nhận hệ thống đọc được trường `critical`. Cần tạo các chứng chỉ có giá trị phần mở rộng khác nhau và quan sát quyết định xác thực.

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Phần mở rộng critical được hỗ trợ, cấu trúc và giá trị hợp lệ | Tiếp tục nếu các điều kiện khác cũng đạt |
| Phần mở rộng critical có OID không được hỗ trợ | Từ chối chứng chỉ |
| Phần mở rộng critical có OID được nhận diện nhưng `extnValue` sai định dạng | Từ chối chứng chỉ |
| Phần mở rộng critical hợp lệ về cú pháp nhưng giá trị vi phạm ngữ nghĩa | Từ chối chứng chỉ hoặc đường dẫn |
| Basic Constraints có `cA = FALSE` nhưng chứng chỉ được dùng làm CA | Từ chối vai trò CA |
| Key Usage không có `keyCertSign` trong tình huống cần quyền ký chứng chỉ | Từ chối việc sử dụng chứng chỉ đó làm CA theo quy tắc áp dụng |
| Name Constraints không cho phép tên trong chứng chỉ phía dưới | Từ chối đường dẫn |
| EKU không cho phép mục đích của phiên | Từ chối sử dụng chứng chỉ cho mục đích đó |
| SAN không khớp danh tính tham chiếu | Từ chối xác minh danh tính dịch vụ |
| Phần mở rộng non-critical không được hỗ trợ | Có thể bỏ qua theo quy tắc X.509, trừ khi chính sách ứng dụng yêu cầu xử lý hoặc từ chối |
| Phần mở rộng non-critical được hỗ trợ nhưng giới hạn không phù hợp mục đích | Từ chối mục đích sử dụng không phù hợp |
| Phần mở rộng critical nằm trên CA trung gian thay vì chứng chỉ đích | Vẫn phải xử lý theo ngữ nghĩa và ngữ cảnh của CA trung gian |

Nên kiểm thử cả chứng chỉ đúng và chứng chỉ sai, bao gồm các trường hợp dữ liệu biên, trường bị thiếu, giá trị không hợp lệ, OID không nhận diện và phần mở rộng lặp. Theo hồ sơ X.509, chứng chỉ không được chứa nhiều hơn một instance của cùng một extension; dữ liệu vi phạm quy tắc cấu trúc cần được xử lý theo chính sách từ chối phù hợp.

## 12. Thiết kế chính sách cho phần mở rộng riêng

Một tổ chức hoặc hồ sơ ứng dụng có thể định nghĩa phần mở rộng riêng để mang thuộc tính nghiệp vụ hoặc giới hạn bảo mật. Trước khi đánh dấu phần mở rộng đó là critical, cần bảo đảm toàn bộ bên xác thực dự kiến đều có khả năng hiểu và xử lý nó.

Các bước quản trị nên gồm:

1. Định nghĩa OID và cấu trúc ASN.1 chính xác.
2. Mô tả ngữ nghĩa, phạm vi áp dụng, giá trị hợp lệ và hành vi khi thiếu hoặc sai.
3. Xác định phần mở rộng nên critical hay non-critical theo hồ sơ và yêu cầu tương thích.
4. Triển khai bộ xử lý tại mọi bên tin cậy cần hỗ trợ.
5. Kiểm thử cả giá trị hợp lệ, không hợp lệ và phiên bản không hỗ trợ.
6. Lập kế hoạch nâng cấp đồng bộ trước khi CA bắt đầu phát hành chứng chỉ có phần mở rộng đó.
7. Có phương án xử lý chứng chỉ cũ và các bên xác thực chưa nâng cấp.

Nếu đánh dấu critical trước khi các bên xác thực hỗ trợ, chứng chỉ có thể bị từ chối trên diện rộng. Nếu đánh dấu non-critical nhưng ứng dụng lại phụ thuộc vào nội dung phần mở rộng, bên phát hành và bên xác thực phải có quy trình riêng để bảo đảm không bên nào bỏ qua điều kiện bắt buộc.

## 13. Phân biệt lỗi cú pháp, lỗi ngữ nghĩa và lỗi chính sách

Khi xử lý phần mở rộng thất bại, cần xác định đúng loại lỗi:

- **Lỗi cú pháp:** không giải mã được cấu trúc ASN.1 hoặc dữ liệu không đúng định dạng được định nghĩa.
- **Lỗi nhận diện:** OID không được hệ thống hỗ trợ; nếu critical thì phải từ chối.
- **Lỗi ngữ nghĩa:** cấu trúc giải mã được nhưng giá trị không hợp lệ hoặc không thể áp dụng theo định nghĩa.
- **Lỗi chính sách:** phần mở rộng được hiểu đúng nhưng điều kiện của nó không phù hợp chính sách hoặc mục đích sử dụng hiện tại.
- **Lỗi tích hợp:** thư viện có khả năng xử lý nhưng ứng dụng không gọi đúng bộ xử lý hoặc không kiểm tra kết quả.

Ví dụ, một `Name Constraints` được giải mã thành công nhưng tên DNS của chứng chỉ đích nằm ngoài miền được phép là lỗi ngữ nghĩa/chính sách của đường dẫn, không phải lỗi parse. Một EKU được đọc đúng nhưng không chứa mục đích xác thực máy chủ cần dùng là lý do từ chối mục đích sử dụng, không phải phần mở rộng không được hỗ trợ.

Việc phân loại lỗi giúp nhóm vận hành biết cần sửa dữ liệu chứng chỉ, bổ sung khả năng xử lý, thay đổi chính sách được phê duyệt hay sửa tích hợp. Không nên gộp mọi trường hợp thành một cảnh báo chung rồi cho phép bỏ qua.

## 14. Danh sách rà soát trước khi chấp nhận chứng chỉ

Trước khi chấp nhận chứng chỉ hoặc đường dẫn, hãy xác nhận:

- Mọi phần mở rộng đều được đọc đúng cấu trúc và OID.
- Cờ critical được diễn giải đúng; nếu trường vắng mặt thì áp dụng mặc định theo chuẩn.
- Mọi phần mở rộng critical đều được nhận diện, giải mã và thực thi đầy đủ.
- Không có phần mở rộng critical nào bị đánh dấu đã xử lý chỉ vì OID được nhận diện.
- Basic Constraints và Key Usage được áp dụng đúng cho vai trò CA.
- Path length và Name Constraints được áp dụng xuyên suốt đường dẫn.
- Certificate Policies và Policy Constraints được xử lý khi chính sách yêu cầu.
- EKU và SAN được kiểm tra theo mục đích và danh tính ứng dụng, kể cả khi chúng non-critical.
- Phần mở rộng critical không hỗ trợ hoặc không thể xử lý dẫn tới từ chối.
- Phần mở rộng sai định dạng, trùng lặp hoặc có giá trị không hợp lệ được xử lý an toàn.
- Kết quả xử lý của thư viện và ứng dụng được kiểm tra rõ ràng; không bỏ qua lỗi hoặc cảnh báo critical.
- Các OID riêng có tài liệu, bộ xử lý, kiểm thử và kế hoạch tương thích cho mọi bên liên quan.

Cờ `critical` cho biết phần mở rộng không được phép bị bỏ qua nếu bên xử lý không hiểu hoặc không thể thực hiện nó. Nhưng cờ này không tự áp dụng giới hạn mà phần mở rộng mô tả. Một hệ thống xác thực đúng phải nhận diện OID, giải mã dữ liệu, thực thi ngữ nghĩa trong đúng ngữ cảnh và từ chối khi không thể xử lý điều kiện bắt buộc. Phân biệt rõ nhận diện với thực thi là điều cần thiết để tránh chấp nhận chứng chỉ có vẻ hợp lệ về cú pháp nhưng vi phạm chính sách bảo mật.

## Tài liệu chuẩn tham khảo

- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile, đặc biệt phần 4.2 về phần mở rộng và phần 6 về xác thực đường dẫn.
- RFC 6818 — Updates to the Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
