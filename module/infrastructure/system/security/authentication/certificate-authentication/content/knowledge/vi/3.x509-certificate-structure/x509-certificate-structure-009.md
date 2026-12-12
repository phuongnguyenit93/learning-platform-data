# Phạm vi duy nhất của số sê-ri chứng chỉ trong cùng một CA phát hành

Số sê-ri (serial number) là một trường trong chứng chỉ X.509 do CA phát hành gán cho chứng chỉ đó. Theo hồ sơ X.509 phổ biến được định nghĩa trong RFC 5280, số sê-ri phải là số nguyên dương và phải duy nhất đối với từng chứng chỉ do cùng một CA phát hành. Quy tắc này có phạm vi theo CA phát hành; nó không yêu cầu mọi CA trên thế giới dùng một dãy số sê-ri chung không trùng nhau.

Vì vậy, không nên xem số sê-ri riêng lẻ là định danh toàn cục của chứng chỉ. Khi xác định một chứng chỉ, cần đặt số sê-ri trong ngữ cảnh của CA phát hành. Ngữ cảnh đó giúp phân biệt hai chứng chỉ có thể mang cùng giá trị số sê-ri nhưng được phát hành bởi hai CA khác nhau.

Bài học này trình bày cấu trúc và quy tắc vận hành ở mức bảo mật tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Số sê-ri nằm ở đâu trong chứng chỉ X.509?

Chứng chỉ X.509 chứa phần thông tin được CA ký, thường gọi là `TBSCertificate` (To Be Signed Certificate). Trong phần này có trường `serialNumber`, cùng với thông tin về chủ thể, bên phát hành, khóa công khai, thời hạn hiệu lực và các phần mở rộng.

Ở mức khái quát, cấu trúc có thể hình dung như sau:

```text
Certificate
|
|-- TBSCertificate
|   |-- version
|   |-- serialNumber       <-- Số sê-ri do CA phát hành gán
|   |-- signature
|   |-- issuer             <-- Danh tính CA phát hành
|   |-- validity
|   |-- subject
|   |-- subjectPublicKeyInfo
|   |-- extensions
|
|-- signatureAlgorithm
|-- signatureValue        <-- Chữ ký của CA trên TBSCertificate
```

Trong ASN.1, trường số sê-ri có kiểu `CertificateSerialNumber`, được định nghĩa là một `INTEGER`. Khi chứng chỉ được mã hóa theo DER, trường này tuân theo quy tắc mã hóa số nguyên của ASN.1. Vì đây là trường nằm trong phần được ký, thay đổi số sê-ri sau khi phát hành sẽ làm chữ ký chứng chỉ không còn hợp lệ.

CA phát hành số sê-ri khi tạo chứng chỉ. Số này thuộc về chứng chỉ cụ thể, không phải mã định danh cố định của người, máy chủ, thiết bị hay khóa công khai. Cùng một chủ thể có thể nhận nhiều chứng chỉ khác nhau ở những thời điểm khác nhau, và mỗi chứng chỉ đó cần số sê-ri riêng trong phạm vi CA phát hành.

## 2. Quy tắc duy nhất áp dụng trong phạm vi một CA

RFC 5280 yêu cầu số sê-ri phải là số nguyên dương và duy nhất cho mỗi chứng chỉ do một CA nhất định phát hành. Có thể diễn đạt quy tắc như sau:

Nếu cùng một CA phát hành hai chứng chỉ khác nhau, hai chứng chỉ đó không được dùng cùng một giá trị số sê-ri.

Ví dụ, CA `CA-A` phát hành các chứng chỉ:

| CA phát hành | Số sê-ri | Kết quả |
| --- | --- | --- |
| CA-A | 1001 | Hợp lệ nếu chưa được CA-A dùng trước đó. |
| CA-A | 1002 | Hợp lệ nếu chưa được CA-A dùng trước đó. |
| CA-A | 1001 | Không hợp lệ: trùng số sê-ri trong cùng CA-A. |

Quy tắc này giúp CA phân biệt từng chứng chỉ mà mình phát hành. Nếu CA-A phát hành một chứng chỉ có số sê-ri `1001`, rồi sau đó thu hồi chứng chỉ đó, CA-A vẫn không được tái sử dụng `1001` cho một chứng chỉ mới. Việc thu hồi không giải phóng số sê-ri đã cấp.

Số sê-ri phải là số nguyên dương. Số 0 và các giá trị âm không đáp ứng yêu cầu này. RFC 5280 cũng quy định CA tuân thủ hồ sơ này không được sử dụng giá trị `serialNumber` dài hơn 20 octet. Hệ thống cấp chứng chỉ cần kiểm soát cả miền giá trị lẫn cách biểu diễn theo ASN.1/DER, tránh tạo số vượt giới hạn.

## 3. Số sê-ri không cần duy nhất trên toàn thế giới

Mỗi CA quản lý không gian số sê-ri cho những chứng chỉ do chính CA đó phát hành. Hai CA khác nhau có thể sử dụng cùng một giá trị số sê-ri mà không vi phạm quy tắc duy nhất trong phạm vi từng CA.

Ví dụ:

| CA phát hành | Số sê-ri | Có xung đột không? |
| --- | --- | --- |
| CA-A | 1001 | Không. |
| CA-B | 1001 | Không, vì CA-B là bên phát hành khác. |
| CA-A | 1002 | Không. |
| CA-B | 1002 | Không. |

Trong ví dụ này, `1001` được dùng một lần bởi CA-A và một lần bởi CA-B. Hai chứng chỉ vẫn phân biệt được khi xét cùng thông tin CA phát hành. Nếu chỉ lưu hoặc truyền số `1001` mà bỏ qua CA phát hành, hệ thống không thể xác định chắc chắn đang nói đến chứng chỉ nào.

Vì vậy, cách diễn đạt chính xác là **số sê-ri duy nhất trong phạm vi CA phát hành**, không phải **số sê-ri duy nhất toàn cầu**. Đây là ranh giới quan trọng khi thiết kế kho chứng chỉ, cơ sở dữ liệu kiểm kê, hệ thống thu hồi và công cụ điều tra sự cố.

## 4. Định danh chứng chỉ cần kết hợp số sê-ri với bên phát hành

Số sê-ri chỉ có ý nghĩa duy nhất khi được diễn giải cùng danh tính CA phát hành. Có thể biểu diễn định danh theo cách khái niệm:

```text
Định danh chứng chỉ = Ngữ cảnh CA phát hành + Số sê-ri
```

Ví dụ:

```text
(CA-A, 1001) != (CA-B, 1001)
```

Trong nhiều cấu trúc và giao thức, cặp issuer và serial number được dùng để tham chiếu chứng chỉ. Tuy nhiên, khi cần phân biệt các CA có tên phát hành giống nhau nhưng dùng khóa CA khác nhau hoặc trải qua quá trình gia hạn/thay khóa, hệ thống xác minh còn phải xét ngữ cảnh khóa phát hành và chuỗi tin cậy. Không nên dựa vào một chuỗi tên hiển thị đơn giản để gộp các CA khác nhau thành một.

Một số cơ chế sử dụng thêm dấu vân tay của chứng chỉ hoặc thông tin khóa của CA để xác định chính xác đối tượng. Chẳng hạn, định danh chứng chỉ trong OCSP (`CertID`) bao gồm giá trị băm của tên issuer, giá trị băm của khóa issuer và số sê-ri. Những thành phần này giúp đặt số sê-ri vào đúng ngữ cảnh CA.

### 4.1. Ví dụ về lỗi tra cứu chỉ bằng số sê-ri

Giả sử kho chứng chỉ nhận được yêu cầu tra cứu số sê-ri `1001`. Trong kho có hai chứng chỉ:

| Bên phát hành | Số sê-ri | Chủ thể |
| --- | --- | --- |
| CA-A | 1001 | `service-a.example` |
| CA-B | 1001 | `device-b.example` |

Nếu hệ thống chỉ tìm theo cột `serialNumber`, kết quả có thể mơ hồ hoặc trả nhầm chứng chỉ. Khóa tra cứu cần bao gồm định danh CA phát hành và số sê-ri, hoặc một định danh chứng chỉ đầy đủ khác đã được chuẩn hóa.

Đây cũng là lý do không nên xây dựng báo cáo thu hồi hoặc điều tra chỉ dựa trên một số sê-ri tách rời. Mọi bản ghi phải giữ được thông tin CA phát hành tương ứng.

## 5. Cách CA quản lý không gian số sê-ri

CA cần bảo đảm không phát hành trùng số sê-ri trong toàn bộ phạm vi chứng chỉ mà mình quản lý. Cách tạo số có thể khác nhau, nhưng kết quả phải tuân thủ yêu cầu duy nhất và giới hạn của tiêu chuẩn.

### 5.1. Bộ đếm tăng dần

Một CA có thể dùng bộ đếm tăng dần để cấp số mới cho mỗi chứng chỉ. Cách này dễ hiểu và dễ kiểm tra thứ tự cấp phát. Tuy nhiên, hệ thống phải bảo đảm việc lấy số và ghi nhận chứng chỉ là một thao tác được kiểm soát. Nếu nhiều tiến trình cùng cấp phát, việc cập nhật bộ đếm phải tránh tranh chấp. Sau khôi phục dữ liệu hoặc chuyển đổi trung tâm phát hành, bộ đếm không được quay lùi đến một giá trị đã dùng.

Số tăng dần cũng có thể làm lộ tương quan về thứ tự hoặc khối lượng cấp phát. Đây có thể là thông tin vận hành mà tổ chức không muốn công khai, dù bản thân số sê-ri không phải bí mật.

### 5.2. Giá trị được tạo ngẫu nhiên

CA cũng có thể tạo số sê-ri ngẫu nhiên bằng nguồn ngẫu nhiên mật mã phù hợp. Cách này làm cho giá trị khó đoán hơn và giảm khả năng lộ thứ tự cấp phát. Tuy nhiên, ngẫu nhiên không đồng nghĩa với chắc chắn không trùng. CA vẫn phải kiểm tra số vừa tạo chưa được sử dụng trong phạm vi của mình và tạo lại nếu phát hiện xung đột.

Đối với một không gian có `N` giá trị có thể chọn và đã cấp `k` số, xác suất một lần chọn ngẫu nhiên bị trùng tăng theo số lượng giá trị đã sử dụng. Vì vậy, CA cần chọn độ rộng số phù hợp, theo dõi va chạm và tuân thủ giới hạn 20 octet của hồ sơ áp dụng. Không được bỏ qua kiểm tra duy nhất chỉ vì dùng bộ sinh ngẫu nhiên tốt.

### 5.3. Môi trường có nhiều nút phát hành

Nếu một CA được vận hành trên nhiều nút hoặc nhiều địa điểm, mọi nút vẫn phải chia sẻ cùng một phạm vi duy nhất của CA đó. Có thể dùng bộ cấp phát trung tâm, phân vùng số đã được quản lý hoặc giá trị ngẫu nhiên kèm kiểm tra xung đột. Lựa chọn cụ thể phụ thuộc kiến trúc và yêu cầu sẵn sàng.

Điều quan trọng là không để hai nút độc lập cùng cấp một số đã được sử dụng. Quy trình sao lưu, khôi phục, chuyển đổi dự phòng và đồng bộ dữ liệu phải giữ được lịch sử số sê-ri đã cấp, bao gồm chứng chỉ đã hết hạn hoặc đã thu hồi.

## 6. Số sê-ri và vòng đời chứng chỉ

Số sê-ri gắn với một lần phát hành chứng chỉ. Khi chứng chỉ được gia hạn hoặc phát hành lại, CA tạo chứng chỉ mới và cấp số sê-ri mới, kể cả khi chủ thể và khóa công khai không thay đổi.

Ví dụ:

| Sự kiện | Chủ thể | Khóa công khai | CA phát hành | Số sê-ri |
| --- | --- | --- | --- | --- |
| Cấp chứng chỉ lần đầu | `service-a.example` | K-A | CA-A | 501 |
| Gia hạn chứng chỉ | `service-a.example` | K-A | CA-A | 742 |
| Cấp lại sau sự cố | `service-a.example` | K-B | CA-A | 913 |

Ba chứng chỉ trên là ba đối tượng riêng biệt. Chúng có thể cùng đại diện cho một chủ thể logic nhưng có thời hạn, trạng thái và khóa khác nhau. Số sê-ri giúp phân biệt từng chứng chỉ để kiểm tra, gia hạn, thu hồi và điều tra.

Nếu một chứng chỉ bị thu hồi, bản ghi thu hồi tham chiếu số sê-ri trong ngữ cảnh CA phát hành. Chứng chỉ mới được cấp thay thế phải có số sê-ri mới. Không được xóa lịch sử số đã dùng rồi tái sử dụng số đó cho chứng chỉ khác.

## 7. Số sê-ri trong CRL và OCSP

### 7.1. Certificate Revocation List (CRL)

CRL là danh sách do CA phát hành để công bố các chứng chỉ bị thu hồi. Mỗi mục thu hồi thường chứa số sê-ri của chứng chỉ và thông tin liên quan như thời điểm thu hồi, lý do thu hồi nếu được cung cấp.

Số sê-ri trong CRL phải được hiểu trong ngữ cảnh của CA phát hành CRL. Một số `1001` trong CRL của CA-A không chỉ đến chứng chỉ `1001` của CA-B. Nếu hệ thống hợp nhất nhiều CRL, cần giữ nguồn phát hành của từng danh sách và không gộp các mục chỉ bằng số sê-ri.

### 7.2. Online Certificate Status Protocol (OCSP)

OCSP cho phép bên xác minh hỏi trạng thái của một chứng chỉ. Yêu cầu OCSP xác định chứng chỉ bằng một cấu trúc `CertID`, trong đó có thông tin băm liên quan đến issuer và số sê-ri. Việc kết hợp các trường giúp responder xác định đúng chứng chỉ trong phạm vi CA phát hành.

Kết quả trạng thái như `good`, `revoked` hoặc `unknown` cần được diễn giải theo giao thức, thời điểm phản hồi, chữ ký của responder và chính sách xác minh. Không nên hiểu `good` là một bảo đảm tuyệt đối rằng mọi khía cạnh của chứng chỉ đều hợp lệ; bên xác minh vẫn cần kiểm tra chuỗi tin cậy, thời hạn, tên và mục đích sử dụng.

## 8. Số sê-ri không biểu thị điều gì?

Số sê-ri là mã định danh chứng chỉ trong phạm vi CA phát hành. Không nên suy ra các thuộc tính khác từ giá trị của nó:

| Không nên suy ra | Lý do |
| --- | --- |
| Danh tính chủ thể | Danh tính được thể hiện ở các trường subject và extension phù hợp; số sê-ri không mã hóa tên chủ thể. |
| Khóa công khai | Khóa nằm trong Subject Public Key Info. Một chủ thể có thể có nhiều khóa và nhiều chứng chỉ. |
| Thời điểm cấp chính xác | Số tăng dần có thể gợi ý thứ tự nhưng không thay thế trường thời hạn hoặc nhật ký phát hành. Số ngẫu nhiên không thể hiện thời gian. |
| Mức độ tin cậy của CA | Số sê-ri không chứng minh CA đáng tin cậy; phải kiểm tra chuỗi và chính sách tin cậy. |
| Trạng thái còn hiệu lực | Cần kiểm tra validity và thông tin thu hồi. Số sê-ri không thay đổi khi chứng chỉ hết hạn hoặc bị thu hồi. |
| Quyền truy cập | Chứng chỉ hỗ trợ xác thực theo chính sách; phân quyền được quyết định ở lớp kiểm soát truy cập. |

Số sê-ri cũng không phải bí mật. Người nhận chứng chỉ có thể đọc nó. Việc làm số khó đoán có thể giảm một số rủi ro về suy đoán hoặc liệt kê, nhưng không thay thế kiểm soát truy cập, bảo vệ khóa riêng hoặc xác minh chứng chỉ.

## 9. Những lỗi thiết kế và vận hành thường gặp

| Lỗi | Hậu quả | Cách kiểm soát |
| --- | --- | --- |
| Yêu cầu số sê-ri duy nhất toàn cầu | Tạo ràng buộc không cần thiết giữa các CA độc lập. | Quản lý duy nhất trong phạm vi từng CA phát hành. |
| Dùng số sê-ri làm khóa tra cứu duy nhất | Có thể trả nhầm hoặc nhập nhằng chứng chỉ từ các CA khác nhau. | Kết hợp định danh issuer/CA với số sê-ri. |
| Tái sử dụng số sau khi chứng chỉ bị thu hồi hoặc hết hạn | Một tham chiếu lịch sử có thể trỏ sang chứng chỉ khác. | Lưu lịch sử số đã cấp và không tái sử dụng. |
| Dùng bộ đếm nhưng không đồng bộ giữa các nút | Có thể cấp trùng khi phát hành đồng thời hoặc sau khôi phục. | Kiểm soát cấp phát nguyên tử và đồng bộ trạng thái. |
| Cho rằng số ngẫu nhiên không thể trùng | Có thể phát hành trùng do va chạm xác suất. | Kiểm tra duy nhất trước khi hoàn tất phát hành. |
| Chỉ lưu số sê-ri trong hệ thống thu hồi | Không xác định được CA phát hành khi hợp nhất nhiều nguồn. | Lưu thông tin issuer và nguồn CRL/OCSP. |
| Cho rằng số sê-ri phản ánh độ tin cậy | Đưa ra quyết định xác thực sai dựa trên một trường không mang ý nghĩa đó. | Thực hiện đầy đủ xác minh chứng chỉ và chính sách. |

## 10. Ví dụ rà soát một kho chứng chỉ

Một tổ chức nhận chứng chỉ từ hai CA: CA-A và CA-B. Cả hai CA đều có thể phát hành chứng chỉ mang số sê-ri `2500`. Kho chứng chỉ cần lưu dữ liệu theo cấu trúc có thể phân biệt issuer, serial number, chủ thể, thời hạn và trạng thái.

Ví dụ dữ liệu khái niệm:

| CA phát hành | Số sê-ri | Chủ thể | Trạng thái |
| --- | --- | --- | --- |
| CA-A | 2500 | `gateway.internal` | Còn hiệu lực |
| CA-B | 2500 | `sensor-17.internal` | Đã thu hồi |
| CA-A | 2501 | `gateway.internal` | Đã hết hạn |

Khi tra cứu số `2500`, hệ thống phải yêu cầu hoặc xác định thêm CA phát hành. Khi xử lý CRL của CA-B, mục `2500` chỉ tác động đến chứng chỉ của CA-B. Nó không làm thay đổi trạng thái chứng chỉ số `2500` do CA-A phát hành.

Trong quá trình rà soát, có thể đặt các câu hỏi:

1. Mỗi CA có một phạm vi số sê-ri riêng được quản lý và lưu lịch sử không?
2. Có cơ chế ngăn hai nút của cùng CA cấp trùng số không?
3. Số đã cấp có được giữ lại sau khi chứng chỉ hết hạn hoặc bị thu hồi không?
4. Kho chứng chỉ có phân biệt CA phát hành khi tra cứu số sê-ri không?
5. Dữ liệu CRL và OCSP có giữ đúng ngữ cảnh issuer không?
6. Hệ thống có từ chối số không dương hoặc vượt giới hạn độ dài theo hồ sơ áp dụng không?

## 11. Danh sách kiểm tra khi phát hành và xác minh

Khi thiết kế hoặc đánh giá quy trình quản lý chứng chỉ, hãy xác nhận:

1. Số sê-ri là số nguyên dương và tuân thủ giới hạn độ dài của tiêu chuẩn áp dụng.
2. Mỗi chứng chỉ do cùng một CA phát hành có giá trị số sê-ri khác nhau.
3. Số đã cấp không được tái sử dụng, kể cả khi chứng chỉ cũ hết hạn hoặc bị thu hồi.
4. Nhiều CA có thể dùng cùng giá trị số sê-ri mà không bị nhầm lẫn trong hệ thống quản lý.
5. Tra cứu chứng chỉ sử dụng ngữ cảnh CA phát hành cùng số sê-ri hoặc định danh đầy đủ tương đương.
6. Môi trường nhiều nút phát hành có cơ chế đồng bộ và khôi phục không làm lặp số.
7. CRL, OCSP và nhật ký kiểm toán giữ được thông tin issuer tương ứng.
8. Không dùng số sê-ri để suy ra danh tính, khóa, thời gian cấp, độ tin cậy hoặc quyền truy cập.

Số sê-ri giúp CA phân biệt các chứng chỉ do mình phát hành. Tính duy nhất được bảo đảm trong phạm vi CA phát hành, còn giá trị số có thể trùng giữa các CA khác nhau. Khi lưu trữ, tra cứu và xử lý thu hồi, luôn đặt số sê-ri trong ngữ cảnh issuer phù hợp. Điều đó giữ cho việc nhận diện chứng chỉ chính xác qua toàn bộ vòng đời, kể cả khi hệ thống có nhiều CA, nhiều nút phát hành và nhiều thế hệ chứng chỉ.
