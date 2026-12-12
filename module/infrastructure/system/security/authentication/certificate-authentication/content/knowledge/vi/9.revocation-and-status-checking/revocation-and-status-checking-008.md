# Xác minh nguồn, chữ ký và thời hạn hiệu lực của phản hồi OCSP

OCSP (Online Certificate Status Protocol) cho phép bên xác minh truy vấn trạng thái thu hồi của một chứng chỉ mà không cần tải toàn bộ Certificate Revocation List (CRL). Một phản hồi OCSP có thể cho biết chứng chỉ đang ở trạng thái `good`, `revoked` hoặc `unknown`. Tuy nhiên, bên nhận không thể tin kết quả chỉ vì nhận được một thông điệp có cấu trúc đúng hoặc có chữ ký mật mã hợp lệ.

Để sử dụng phản hồi an toàn, bên xác minh cần xác định phản hồi nói về đúng chứng chỉ đang kiểm tra, xác minh người ký được CA có thẩm quyền cho phép trả lời, kiểm tra chữ ký trên nội dung phản hồi và đánh giá các mốc thời gian để bảo đảm thông tin còn mới. Chữ ký hợp lệ chứng minh nguồn gốc và tính toàn vẹn theo khóa ký; nó không tự chứng minh phản hồi còn hiệu lực tại thời điểm hiện tại.

Bài học này trình bày các nguyên tắc xác minh OCSP ở mức giao thức và bảo mật tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Vai trò của OCSP trong kiểm tra trạng thái chứng chỉ

Khi một chứng chỉ được phát hành, nó có thể bị thu hồi trước ngày hết hạn. Ví dụ, khóa riêng bị lộ, chủ thể không còn quyền kiểm soát tên, thiết bị bị mất hoặc CA phát hiện thông tin cấp phát sai. Bên xác minh cần biết chứng chỉ có bị thu hồi hay không trước khi chấp nhận nó.

Với OCSP, bên xác minh gửi yêu cầu đến OCSP responder (bên trả lời OCSP). Yêu cầu xác định chứng chỉ cần kiểm tra. Responder trả về trạng thái cùng các thông tin hỗ trợ xác minh. Trong nhiều giao thức, địa chỉ responder được công bố trong chứng chỉ qua Authority Information Access (AIA), nhưng nguồn địa chỉ chỉ giúp tìm dịch vụ; nó không tự làm cho phản hồi từ dịch vụ đó đáng tin.

Một phản hồi OCSP cần được đánh giá theo ít nhất bốn câu hỏi:

1. Phản hồi có dành cho đúng chứng chỉ và đúng issuer không?
2. Người ký phản hồi có phải issuer hoặc responder được issuer ủy quyền không?
3. Chữ ký có hợp lệ trên chính nội dung phản hồi không?
4. Thông tin trạng thái có đủ mới và còn nằm trong khoảng thời gian được chấp nhận không?

Nếu một điều kiện quan trọng không đạt, bên xác minh không nên sử dụng trạng thái trong phản hồi như bằng chứng đáng tin cậy.

## 2. Cấu trúc phản hồi OCSP

Phản hồi OCSP có cấu trúc ASN.1. Ở mức khái quát, phản hồi ngoài cùng chứa trạng thái xử lý yêu cầu. Nếu trạng thái thành công, phần dữ liệu có thể chứa `BasicOCSPResponse`:

```text
OCSPResponse
|
|-- responseStatus
|
|-- responseBytes (khi responseStatus = successful)
    |
    |-- responseType: id-pkix-ocsp-basic
    |
    |-- BasicOCSPResponse
        |-- tbsResponseData
        |   |-- version
        |   |-- responderID
        |   |-- producedAt
        |   |-- responses [một hoặc nhiều SingleResponse]
        |   |   |-- certID
        |   |   |-- certStatus
        |   |   |-- thisUpdate
        |   |   |-- nextUpdate (tùy chọn)
        |   |   |-- singleExtensions
        |   |-- responseExtensions
        |
        |-- signatureAlgorithm
        |-- signature
        |-- certs (tùy chọn, có thể chứa chứng chỉ responder)
```

Chữ ký trong `BasicOCSPResponse` bảo vệ phần `ResponseData` (nội dung được ký). Trường `certs`, nếu có, chỉ cung cấp chứng chỉ hỗ trợ nhận diện người ký. Chứng chỉ được đính kèm vẫn là dữ liệu đầu vào cần xác minh; sự hiện diện của nó không tự tạo ra niềm tin.

### 2.1. Trạng thái xử lý phản hồi ngoài cùng

`responseStatus` cho biết responder có xử lý yêu cầu thành công hay không. Các giá trị có thể gồm `successful`, `malformedRequest`, `internalError`, `tryLater`, `sigRequired` và `unauthorized`.

Chỉ khi phản hồi thành công và có loại dữ liệu phản hồi được hỗ trợ, bên nhận mới tiếp tục phân tích `BasicOCSPResponse`. Một phản hồi `tryLater` hoặc `unauthorized` không phải là kết quả `good`; đó là lỗi hoặc trạng thái xử lý yêu cầu. Không được diễn giải một phản hồi lỗi như bằng chứng chứng chỉ chưa bị thu hồi.

### 2.2. ResponderID

`responderID` nhận diện bên ký phản hồi. Theo OCSP, định danh có thể dựa trên tên của responder (`byName`) hoặc hàm băm khóa của responder (`byKey`). Bên xác minh dùng trường này để xác định chứng chỉ ký phù hợp và kiểm tra chữ ký.

ResponderID chỉ là thông tin nhận diện người ký. Nó không chứng minh người đó được quyền trả lời cho chứng chỉ đang kiểm tra. Quyền này phải được xác minh riêng dựa trên quan hệ với CA phát hành và chính sách OCSP.

## 3. Xác định phản hồi dành cho đúng chứng chỉ: CertID

Mỗi `SingleResponse` chứa `CertID`, gồm các thành phần chính:

- `hashAlgorithm`: thuật toán băm được dùng để tạo các giá trị định danh issuer.
- `issuerNameHash`: giá trị băm của tên issuer được mã hóa theo quy tắc OCSP.
- `issuerKeyHash`: giá trị băm của khóa công khai issuer theo quy tắc OCSP.
- `serialNumber`: số sê-ri của chứng chỉ cần kiểm tra.

Bên xác minh cần tính hoặc lấy các giá trị tương ứng từ chứng chỉ đang kiểm tra và xác nhận `CertID` trong phản hồi khớp. Chỉ so sánh số sê-ri là chưa đủ, vì hai CA khác nhau có thể phát hành chứng chỉ trùng số sê-ri. Kết hợp thông tin tên issuer, khóa issuer và serial giúp gắn phản hồi với đúng chứng chỉ trong đúng ngữ cảnh CA.

Ví dụ khái niệm:

| Thành phần | Chứng chỉ đang kiểm tra | CertID trong phản hồi |
| --- | --- | --- |
| Issuer name hash | Giá trị tính từ issuer của chứng chỉ | Phải khớp |
| Issuer key hash | Giá trị tính từ khóa công khai issuer | Phải khớp |
| Serial number | Số sê-ri chứng chỉ | Phải khớp |
| Hash algorithm | Thuật toán dùng để tạo CertID | Phải được hỗ trợ và được chấp nhận |

Nếu phản hồi chứa nhiều `SingleResponse`, bên xác minh phải chọn mục có CertID khớp chính xác với chứng chỉ cần kiểm tra. Không được lấy trạng thái của mục đầu tiên hoặc của một chứng chỉ khác trong cùng phản hồi.

## 4. Xác định người ký có được phép trả lời OCSP

Một phản hồi có chữ ký hợp lệ vẫn có thể không đáng tin nếu chữ ký được tạo bởi một khóa không có thẩm quyền. OCSP cho phép hai mô hình phổ biến:

1. CA phát hành chứng chỉ trực tiếp ký phản hồi.
2. CA ủy quyền cho một OCSP responder riêng ký phản hồi.

### 4.1. CA phát hành trực tiếp ký phản hồi

Nếu phản hồi được ký bằng khóa của CA phát hành, bên xác minh cần xác định khóa ký thuộc đúng CA phát hành chứng chỉ đang kiểm tra và được chấp nhận cho mục đích này. Chuỗi tin cậy và chính sách của CA vẫn phải được áp dụng.

Không được chọn một chứng chỉ CA bất kỳ chỉ vì tên hiển thị giống issuer. Cần xác định đúng khóa phát hành và ngữ cảnh CA tương ứng với CertID.

### 4.2. Responder được ủy quyền

CA có thể cấp một chứng chỉ riêng cho OCSP responder. Theo mô hình ủy quyền của OCSP, chứng chỉ responder phải được cấp trực tiếp bởi CA đã phát hành chứng chỉ đang được kiểm tra và phải cho phép mục đích ký OCSP qua Extended Key Usage `id-kp-OCSPSigning` (`1.3.6.1.5.5.7.3.9`). Bên xác minh cũng cần kiểm tra thời hạn và các ràng buộc liên quan của chứng chỉ responder theo quy tắc áp dụng.

Một số điểm cần kiểm tra:

- Chứng chỉ responder được ký bởi đúng CA phát hành chứng chỉ mục tiêu.
- EKU có mục đích `OCSPSigning`.
- Nếu Key Usage hiện diện, nó cho phép thao tác chữ ký phù hợp.
- Chứng chỉ responder có hiệu lực tại thời điểm ký phản hồi theo chính sách xác minh.
- ResponderID trong phản hồi nhận diện đúng khóa hoặc tên của signer.
- Khóa ký và thuật toán chữ ký đáp ứng chính sách bảo mật hiện hành.

Chứng chỉ responder có thể được gửi kèm trong phản hồi, nhưng vẫn phải xác minh chữ ký chứng chỉ và quyền ủy quyền. Không được tin chứng chỉ responder chỉ vì nó nằm trong trường `certs` của chính phản hồi cần xác minh.

### 4.3. Phân biệt xác thực responder và xác thực chứng chỉ mục tiêu

Đây là hai đối tượng khác nhau:

- Chứng chỉ mục tiêu là chứng chỉ mà bên xác minh muốn biết trạng thái thu hồi.
- Chứng chỉ responder là chứng chỉ xác định khóa được dùng để ký phản hồi OCSP, nếu responder được ủy quyền.

Bên xác minh cần xác thực người ký phản hồi trước khi tin trạng thái được cung cấp. Nếu responder dùng chứng chỉ riêng, còn phải kiểm tra chuỗi và quyền ký OCSP của chứng chỉ responder. Không được nhầm trạng thái của responder với trạng thái của chứng chỉ mục tiêu.

## 5. Xác minh chữ ký trên BasicOCSPResponse

Sau khi xác định signer và kiểm tra quyền trả lời, bên xác minh kiểm tra chữ ký mật mã trên phần `ResponseData` theo `signatureAlgorithm` và khóa công khai của signer.

Quy trình khái quát:

1. Xác định chứng chỉ signer dựa trên ResponderID và nguồn chứng chỉ được chấp nhận.
2. Xác minh signer là issuer hoặc responder được issuer ủy quyền cho OCSP.
3. Kiểm tra chứng chỉ signer và thuật toán theo chính sách tin cậy.
4. Lấy đúng khóa công khai của signer.
5. Xác minh chữ ký trên phần ResponseData được mã hóa theo định dạng chuẩn.
6. Từ chối phản hồi nếu chữ ký sai, thuật toán không được hỗ trợ hoặc signer không đủ thẩm quyền.

Chữ ký hợp lệ cho biết nội dung được ký không bị sửa đổi sau khi ký và được tạo bởi bên kiểm soát khóa riêng tương ứng, theo giả định mật mã. Nó không chứng minh rằng phản hồi nói về đúng chứng chỉ, rằng responder được phép trả lời, hoặc rằng thông tin vẫn còn mới. Các bước CertID, ủy quyền và thời gian vẫn phải được kiểm tra riêng.

### 5.1. Thuật toán chữ ký và chính sách

Bên xác minh cần kiểm tra thuật toán chữ ký và tham số của nó. Không nên chấp nhận thuật toán yếu, đã bị loại bỏ hoặc có tham số không an toàn chỉ vì phép xác minh thư viện trả về thành công. Chính sách có thể giới hạn thuật toán, độ dài khóa, tham số và thời điểm chấp nhận.

Nếu chữ ký không hợp lệ, không được bỏ qua lỗi để tiếp tục sử dụng `good`, `revoked` hoặc `unknown` trong nội dung phản hồi. Toàn bộ phản hồi không có giá trị xác thực cho mục đích kiểm tra trạng thái.

## 6. Ý nghĩa các mốc thời gian trong phản hồi OCSP

OCSP có nhiều trường thời gian với ý nghĩa khác nhau. Cần phân biệt chúng để tránh chấp nhận một phản hồi đã cũ hoặc được tạo ở thời điểm không hợp lý.

| Trường | Ý nghĩa |
| --- | --- |
| `producedAt` | Thời điểm responder tạo phản hồi, tức thời điểm nội dung phản hồi được ký/phát hành. |
| `thisUpdate` | Thời điểm mà trạng thái trong `SingleResponse` được biết là chính xác hoặc được xác nhận. |
| `nextUpdate` | Thời điểm mà thông tin trạng thái mới hơn dự kiến sẽ có sẵn; trường này là tùy chọn. |
| `revocationTime` | Thời điểm thu hồi được ghi nhận khi trạng thái là `revoked`. |

`producedAt` không thay thế `thisUpdate`. Một phản hồi vừa được tạo (`producedAt` mới) vẫn có thể chứa thông tin trạng thái cũ (`thisUpdate` quá xa trong quá khứ). Ngược lại, thời điểm `thisUpdate` mới không tự chứng minh phản hồi được ký gần đây nếu `producedAt` không hợp lý. Cần đánh giá các mốc theo đúng vai trò.

### 6.1. Kiểm tra thisUpdate

`thisUpdate` cho biết thời điểm trạng thái trong mục phản hồi được xem là đúng. Bên xác minh cần kiểm tra:

- `thisUpdate` không nằm quá xa trong tương lai so với đồng hồ hiện tại, có xét dung sai đồng hồ được chính sách cho phép.
- Thông tin không quá cũ so với giới hạn độ mới (freshness) mà bên xác minh yêu cầu.
- Mốc thời gian phù hợp với thời điểm phát hành phản hồi và ngữ cảnh truy vấn.

Nếu `thisUpdate` quá cũ, chữ ký vẫn có thể hợp lệ nhưng thông tin không còn đủ mới để ra quyết định hiện tại.

### 6.2. Kiểm tra nextUpdate

Khi `nextUpdate` có mặt, nó cho biết thời điểm dự kiến có thông tin trạng thái mới hơn. Bên xác minh thường xem phản hồi là hết hạn khi thời gian hiện tại vượt quá `nextUpdate`, có thể áp dụng dung sai đồng hồ nhỏ theo chính sách.

Phải kiểm tra quan hệ giữa `thisUpdate` và `nextUpdate`; một khoảng thời gian đảo ngược hoặc không hợp lý cần bị từ chối. Không nên chấp nhận phản hồi đã quá `nextUpdate` chỉ vì chữ ký hợp lệ.

Nếu `nextUpdate` không có mặt, điều đó không có nghĩa phản hồi có hiệu lực vô thời hạn. Theo ý nghĩa OCSP, responder không đưa ra mốc rõ ràng khi thông tin mới hơn sẽ có sẵn. Bên xác minh cần áp dụng chính sách riêng về độ tuổi tối đa, cache lifetime hoặc truy vấn lại; không được mặc định giữ phản hồi mãi mãi.

### 6.3. Kiểm tra producedAt và đồng hồ

`producedAt` giúp bên nhận đánh giá thời điểm phản hồi được tạo. Một giá trị nằm quá xa trong tương lai có thể cho thấy đồng hồ responder sai hoặc dữ liệu không hợp lệ. Một giá trị quá cũ có thể cho thấy phản hồi đã bị phát lại hoặc bị cache quá lâu.

Đồng hồ của responder và bên xác minh cần được đồng bộ ở mức phù hợp. Dung sai thời gian (clock skew) phải được giới hạn và ghi nhận trong chính sách. Nếu dung sai quá rộng, phản hồi cũ có thể được chấp nhận lâu hơn dự kiến; nếu quá hẹp, sai lệch đồng hồ nhỏ có thể gây lỗi xác minh hợp lệ.

## 7. Độ mới, cache và chống phát lại

OCSP responder thường tạo phản hồi định kỳ hoặc phục vụ nhiều yêu cầu bằng một phản hồi đã được cache. Cache giúp giảm tải và độ trễ, nhưng tạo ra yêu cầu phải kiểm tra thời gian.

Một phản hồi được cache chỉ nên được dùng khi:

- Chữ ký và quyền của responder đã được xác minh.
- CertID khớp đúng chứng chỉ mục tiêu.
- `thisUpdate` đủ mới.
- Nếu có `nextUpdate`, thời điểm hiện tại chưa vượt quá giới hạn đó theo chính sách.
- Cache không giữ phản hồi lâu hơn thời hạn mà chính sách cho phép.

### 7.1. OCSP nonce

Yêu cầu OCSP có thể chứa nonce ngẫu nhiên. Nếu responder hỗ trợ, phản hồi sẽ mang nonce tương ứng trong extension để ràng buộc phản hồi với yêu cầu cụ thể. Bên xác minh có thể kiểm tra nonce để giảm nguy cơ một phản hồi cũ bị phát lại cho một yêu cầu mới.

Nonce không thay thế chữ ký hoặc kiểm tra thời gian. Nó cần được tạo đủ ngẫu nhiên, có độ dài phù hợp và so khớp chính xác với giá trị đã gửi. Một responder không hỗ trợ nonce có thể không trả lại extension này; bên xác minh cần có chính sách rõ ràng về việc có chấp nhận phản hồi không có nonce hay không, đặc biệt khi dùng cache hoặc OCSP stapling.

### 7.2. OCSP stapling

Trong OCSP stapling, máy chủ gửi kèm phản hồi OCSP trong quá trình bắt tay thay vì buộc mỗi máy khách truy vấn responder. Máy khách vẫn phải xác minh CertID, signer, chữ ký, trạng thái và độ mới. Việc phản hồi được máy chủ gửi kèm không làm cho nó đáng tin tự động.

Máy khách cần kiểm tra phản hồi gắn với đúng chứng chỉ máy chủ đang được xác minh. Nếu máy chủ thay chứng chỉ hoặc dùng nhiều chứng chỉ, phản hồi cũ của một chứng chỉ khác không thể được dùng thay thế. Các giới hạn thời gian và chính sách cache vẫn áp dụng.

## 8. Diễn giải good, revoked và unknown

Sau khi xác minh nguồn, chữ ký, CertID và thời gian, bên nhận mới có thể diễn giải `certStatus`:

| Trạng thái | Ý nghĩa | Cách xử lý tổng quát |
| --- | --- | --- |
| `good` | Responder không có thông tin cho thấy chứng chỉ đã bị thu hồi tại phạm vi và thời điểm phản hồi. | Có thể tiếp tục các bước xác minh chứng chỉ khác; `good` không tự chứng minh chứng chỉ đã được phát hành hợp lệ hoặc đáp ứng mọi điều kiện. |
| `revoked` | Chứng chỉ đã bị thu hồi; phản hồi có thể kèm thời điểm và lý do. | Từ chối chứng chỉ theo chính sách, kể cả khi ngày hết hạn chưa đến. |
| `unknown` | Responder không có đủ thông tin để xác định trạng thái chứng chỉ. | Không diễn giải thành `good`; xử lý theo chính sách, thường cần nguồn trạng thái khác hoặc từ chối. |

`good` không phải là một xác nhận toàn diện về chứng chỉ. Nó không thay thế việc kiểm tra chữ ký chứng chỉ, chuỗi tin cậy, thời hạn, tên, Key Usage, Extended Key Usage hoặc chính sách ứng dụng. Nó cũng không nhất thiết chứng minh responder có bản ghi phát hành đầy đủ cho chứng chỉ đó; ý nghĩa chính là responder không báo chứng chỉ bị thu hồi trong phạm vi trả lời.

Với `revoked`, cần xem `revocationTime` và reason code nếu có. Thời điểm thu hồi có thể ảnh hưởng cách đánh giá chứng chỉ trong một giao dịch lịch sử, nhưng với kết nối mới thông thường, trạng thái thu hồi hợp lệ là căn cứ để không chấp nhận chứng chỉ. Mọi ngoại lệ lịch sử cần chính sách riêng và bằng chứng kiểm toán.

## 9. Khi nào phải từ chối phản hồi OCSP?

Bên xác minh cần từ chối hoặc không sử dụng phản hồi làm bằng chứng trạng thái đáng tin cậy trong các trường hợp như:

- `responseStatus` không phải `successful` hoặc kiểu phản hồi không được hỗ trợ.
- Không tìm thấy `SingleResponse` có CertID khớp chính xác.
- ResponderID không khớp signer hoặc không xác định được chứng chỉ signer đáng tin cậy.
- Signer không phải issuer và không có chứng chỉ ủy quyền OCSP hợp lệ.
- Chứng chỉ responder thiếu EKU `OCSPSigning` hoặc không đáp ứng điều kiện ủy quyền.
- Chữ ký phản hồi không hợp lệ hoặc dùng thuật toán không được chấp nhận.
- `thisUpdate` nằm quá xa trong tương lai hoặc dữ liệu quá cũ.
- `nextUpdate` đã qua hoặc các mốc thời gian không nhất quán.
- `producedAt` không hợp lý theo đồng hồ và chính sách dung sai.
- Nonce bắt buộc không khớp hoặc phản hồi không gắn với yêu cầu hiện tại theo chính sách.
- Trạng thái là `unknown` và không có nguồn thông tin thay thế được chấp nhận.

Không nên chuyển một lỗi xác minh thành trạng thái `good`. Cần phân biệt chứng chỉ bị thu hồi với việc không thể lấy được thông tin trạng thái. Đây là hai tình huống khác nhau, nhưng cả hai đều không cho phép khẳng định rằng chứng chỉ đã được xác minh là chưa bị thu hồi.

## 10. Hard-fail và soft-fail khi dịch vụ OCSP không khả dụng

Khi không thể liên hệ responder hoặc không nhận được phản hồi có thể xác minh, hệ thống cần chính sách xác định cách xử lý:

- **Hard-fail:** từ chối kết nối hoặc giao dịch nếu không xác minh được trạng thái thu hồi. Cách này phù hợp với môi trường có yêu cầu bảo đảm cao, nhưng có thể làm giảm khả dụng khi responder hoặc mạng gặp sự cố.
- **Soft-fail:** cho phép tiếp tục trong một số điều kiện khi không thể lấy trạng thái, thường đi kèm giới hạn, giám sát và đánh giá rủi ro. Cách này tăng khả năng sẵn sàng nhưng có thể cho phép chứng chỉ đã bị thu hồi tiếp tục được sử dụng trong thời gian không kiểm tra được.

Soft-fail không nên được áp dụng ngầm cho mọi lỗi. Cần phân biệt:

1. Responder không truy cập được hoặc timeout.
2. Phản hồi sai chữ ký hoặc signer không được ủy quyền.
3. Phản hồi quá hạn hoặc CertID không khớp.
4. Responder trả trạng thái `revoked`.
5. Responder trả trạng thái `unknown`.

Đặc biệt, lỗi chữ ký, sai CertID hoặc signer không đáng tin là bằng chứng phản hồi không hợp lệ; không nên bỏ qua rồi tiếp tục như thể nhận được trạng thái `good`. Nếu tổ chức cho phép soft-fail khi không thể truy vấn, phạm vi, thời gian, loại chứng chỉ và điều kiện ngoại lệ phải được giới hạn và kiểm toán.

## 11. Ví dụ đánh giá một phản hồi

Giả sử bên xác minh cần kiểm tra chứng chỉ có serial `4201`, do `Example Issuing CA` phát hành. Nó nhận được một BasicOCSPResponse với trạng thái `good`.

Trước khi sử dụng kết quả, bên xác minh thực hiện:

1. Kiểm tra responseStatus là `successful` và responseType là Basic OCSP Response được hỗ trợ.
2. Tìm SingleResponse có issuerNameHash, issuerKeyHash và serial khớp chứng chỉ serial `4201`.
3. Xác định responder qua ResponderID.
4. Kiểm tra signer là đúng CA phát hành hoặc responder được CA đó ủy quyền; nếu là delegated responder, xác minh chứng chỉ trực tiếp do CA đó cấp và có EKU `OCSPSigning`.
5. Xác minh chữ ký trên ResponseData bằng khóa công khai signer và thuật toán được chấp nhận.
6. Kiểm tra `producedAt` hợp lý với thời gian hiện tại.
7. Kiểm tra `thisUpdate` đủ mới và không nằm quá xa trong tương lai.
8. Nếu có `nextUpdate`, xác nhận phản hồi chưa quá hạn; nếu không có, áp dụng giới hạn tuổi phản hồi theo chính sách.
9. Kiểm tra nonce nếu yêu cầu có sử dụng nonce và chính sách yêu cầu phản hồi phải khớp.
10. Chỉ sau các bước này mới diễn giải `good` là responder không báo chứng chỉ bị thu hồi trong phạm vi phản hồi.

Nếu chữ ký hợp lệ nhưng `nextUpdate` đã qua, phản hồi không còn đủ mới. Nếu `CertID` khớp nhưng signer không được issuer ủy quyền, phản hồi không đáng tin. Nếu signer hợp lệ và thời gian còn mới nhưng trạng thái là `revoked`, chứng chỉ phải được xử lý như đã thu hồi. Mỗi điều kiện có ý nghĩa riêng và không thể thay thế cho nhau.

## 12. Ghi nhận và giám sát quá trình xác minh

Để hỗ trợ kiểm toán và xử lý sự cố, hệ thống nên ghi lại metadata cần thiết của quá trình kiểm tra OCSP:

- Chứng chỉ mục tiêu hoặc dấu vân tay, issuer và serial number.
- Responder được sử dụng và danh tính signer đã xác minh.
- Kết quả xác minh chữ ký và thuật toán.
- `producedAt`, `thisUpdate`, `nextUpdate` nếu có và thời điểm kiểm tra cục bộ.
- Trạng thái `good`, `revoked`, `unknown` hoặc lỗi giao thức.
- Việc nonce có được dùng và có khớp hay không, nếu chính sách cho phép ghi nhận.
- Quyết định cuối cùng và lý do hard-fail/soft-fail nếu có.

Không ghi dữ liệu bí mật hoặc nội dung không cần thiết vào log. Nhật ký cần có bảo vệ toàn vẹn, kiểm soát quyền đọc và thời hạn lưu phù hợp. Theo dõi tỷ lệ timeout, phản hồi quá hạn, lỗi chữ ký, `unknown` và chứng chỉ bị thu hồi giúp phát hiện lỗi responder, cấu hình sai hoặc hoạt động bất thường.

## 13. Những lỗi thường gặp

| Lỗi | Rủi ro | Cách kiểm soát |
| --- | --- | --- |
| Tin phản hồi chỉ vì có chữ ký hợp lệ | Chữ ký có thể thuộc một responder không có thẩm quyền. | Xác minh signer là issuer hoặc delegated responder được issuer ủy quyền. |
| Chỉ so sánh serial number | Nhầm chứng chỉ từ CA khác nhau. | So khớp đầy đủ CertID, gồm issuer name hash, issuer key hash và serial. |
| Tin chứng chỉ responder đính kèm | Kẻ gửi có thể đính kèm chứng chỉ không đáng tin. | Xác minh chuỗi, issuer, EKU và quyền ký OCSP. |
| Nhầm producedAt với thời điểm trạng thái được xác nhận | Chấp nhận phản hồi mới tạo nhưng chứa dữ liệu trạng thái cũ. | Đánh giá producedAt cùng thisUpdate và nextUpdate. |
| Bỏ qua nextUpdate | Dùng phản hồi đã quá hạn. | Kiểm tra thời điểm hiện tại và giới hạn cache. |
| Coi thiếu nextUpdate là vô thời hạn | Giữ dữ liệu trạng thái cũ không giới hạn. | Áp dụng chính sách độ tuổi tối đa khi nextUpdate vắng mặt. |
| Xem chữ ký hợp lệ là bằng chứng phản hồi còn mới | Phản hồi cũ có thể bị phát lại. | Kiểm tra mốc thời gian, cache và nonce khi phù hợp. |
| Diễn giải unknown thành good | Chấp nhận chứng chỉ chưa xác định được trạng thái. | Dùng nguồn thay thế hoặc từ chối theo chính sách. |
| Soft-fail với mọi lỗi | Bỏ qua cả phản hồi sai chữ ký hoặc sai CertID. | Chỉ định rõ lỗi nào có thể được xử lý theo ngoại lệ. |
| Tin OCSP stapling mà không kiểm tra | Máy chủ có thể gửi phản hồi sai chứng chỉ hoặc đã cũ. | Xác minh signer, CertID, chữ ký và freshness như phản hồi truy vấn trực tiếp. |

## 14. Danh sách kiểm tra xác minh phản hồi OCSP

Trước khi sử dụng phản hồi OCSP để quyết định chấp nhận chứng chỉ, hãy xác nhận:

1. Phản hồi ngoài cùng có trạng thái `successful` và loại dữ liệu được hỗ trợ.
2. Có `SingleResponse` với CertID khớp đúng issuer và serial của chứng chỉ mục tiêu.
3. ResponderID nhận diện đúng người ký.
4. Người ký là CA phát hành hoặc responder được CA đó ủy quyền hợp lệ.
5. Chứng chỉ responder ủy quyền được cấp trực tiếp bởi CA liên quan và có EKU `OCSPSigning`.
6. Chữ ký trên ResponseData hợp lệ và thuật toán đáp ứng chính sách.
7. `producedAt` hợp lý so với đồng hồ bên xác minh.
8. `thisUpdate` đủ mới, không nằm quá xa trong tương lai.
9. `nextUpdate`, nếu có, chưa qua và nhất quán với `thisUpdate`.
10. Khi `nextUpdate` vắng mặt, có giới hạn tuổi phản hồi theo chính sách.
11. Nonce được kiểm tra khi giao thức và chính sách yêu cầu.
12. `good`, `revoked` và `unknown` được diễn giải đúng; không chuyển lỗi thành `good`.
13. Chính sách hard-fail/soft-fail phân biệt rõ lỗi mạng với phản hồi không hợp lệ.
14. Quyết định và metadata kiểm tra được ghi nhận an toàn để kiểm toán.

Xác minh phản hồi OCSP là sự kết hợp giữa kiểm tra định danh chứng chỉ, thẩm quyền responder, chữ ký và độ mới của dữ liệu. Người xác minh phải tin đúng khóa ký, xác nhận phản hồi nói về đúng chứng chỉ và bảo đảm các mốc thời gian còn phù hợp. Chỉ khi các điều kiện này đạt mới có thể dùng trạng thái OCSP như một phần của quyết định xác minh chứng chỉ; các bước kiểm tra chuỗi tin cậy, danh tính, thời hạn và mục đích sử dụng của chứng chỉ vẫn phải được thực hiện riêng.
