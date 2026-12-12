# OCSP và ý nghĩa các trạng thái good, revoked, unknown

OCSP (Online Certificate Status Protocol) là giao thức cho phép bên kiểm tra hỏi trạng thái thu hồi của một chứng chỉ cụ thể từ một responder. Thay vì tải toàn bộ danh sách thu hồi như CRL, bên kiểm tra gửi thông tin nhận diện chứng chỉ và nhận một phản hồi có chữ ký. Phản hồi thường cho biết chứng chỉ được báo là `good`, `revoked` hay `unknown`.

Ba trạng thái này chỉ mô tả kết quả tra cứu trạng thái thu hồi của chứng chỉ được yêu cầu. Chúng không thay thế việc xác minh chữ ký chứng chỉ, đường dẫn tới trust anchor, thời hạn, danh tính, mục đích sử dụng hoặc chính sách thuật toán. Đặc biệt, `good` không có nghĩa là chứng chỉ chắc chắn hợp lệ cho mọi mục đích; `unknown` không có nghĩa là chứng chỉ chưa bị thu hồi; và một phản hồi OCSP có trạng thái `revoked` phải được xử lý như thông tin thu hồi theo chính sách.

Bài học thuộc module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chương `Thu hồi và trạng thái chứng chỉ`. Nội dung trình bày OCSP và quản lý trạng thái chứng chỉ ở mức PKI chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, người học có thể:

- Mô tả vai trò của OCSP và các thành phần chính của một yêu cầu/phản hồi.
- Phân biệt trạng thái chứng chỉ `good`, `revoked`, `unknown` với trạng thái xử lý phản hồi OCSP bên ngoài.
- Xác minh phản hồi, danh tính responder, phạm vi chứng chỉ và độ mới của dữ liệu.
- Xử lý phản hồi cũ, sai chữ ký, không được ủy quyền hoặc không xác định trạng thái.
- Giải thích OCSP stapling, cache, nonce và các cân nhắc về riêng tư.
- Xây dựng chính sách và kiểm thử an toàn khi dịch vụ OCSP không khả dụng.

## 1. OCSP giải quyết vấn đề gì?

Chứng chỉ X.509 có thời hạn hiệu lực được ghi trong `notBefore` và `notAfter`. Tuy nhiên, có thể phát sinh tình huống chứng chỉ cần bị thu hồi trước ngày hết hạn: khóa riêng bị lộ, chủ thể rời tổ chức, thiết bị bị mất, chứng chỉ được cấp sai hoặc CA phát hiện một sự cố phát hành.

Bên xác thực cần biết chứng chỉ có bị thu hồi hay không tại thời điểm kiểm tra. CRL (Certificate Revocation List) cung cấp danh sách các chứng chỉ bị thu hồi. OCSP cho phép truy vấn trạng thái của một chứng chỉ cụ thể, thường dựa trên issuer và serial number.

Luồng OCSP cơ bản:

```text
Bên kiểm tra                         OCSP Responder
     |                                      |
     |---- Yêu cầu trạng thái CertID ------>|
     |                                      |
     |                  Xác định issuer và serial
     |                  tra cứu trạng thái chứng chỉ
     |                                      |
     |<--- Phản hồi OCSP có chữ ký ---------|
     |                                      |
     | Xác minh responder, chữ ký,          |
     | CertID và thời gian phản hồi         |
     |                                      |
     | Đánh giá good / revoked / unknown    |
     | theo chính sách xác thực             |
```

OCSP có thể giúp giảm lượng dữ liệu phải tải so với CRL và cung cấp thông tin cho một chứng chỉ riêng lẻ. Tuy nhiên, nó tạo sự phụ thuộc vào responder, nguồn dữ liệu trạng thái, tính mới của phản hồi và chính sách xử lý khi không thể truy vấn.

OCSP không tự xác minh toàn bộ chứng chỉ. Một bên có thể nhận được phản hồi `good` nhưng chứng chỉ vẫn phải bị từ chối vì CA không được tin cậy, chữ ký chứng chỉ không hợp lệ, tên đích không khớp, chứng chỉ hết hạn hoặc EKU không phù hợp.

## 2. Nhận diện chứng chỉ bằng CertID

Yêu cầu OCSP cần xác định chính xác chứng chỉ mà bên kiểm tra muốn tra cứu. Trong OCSP, cấu trúc `CertID` thường bao gồm:

- `hashAlgorithm`: thuật toán băm dùng để tạo các giá trị nhận diện.
- `issuerNameHash`: giá trị băm của tên issuer theo cách mã hóa được chuẩn quy định.
- `issuerKeyHash`: giá trị băm của phần khóa công khai của issuer theo quy tắc OCSP.
- `serialNumber`: số sê-ri của chứng chỉ cần tra cứu.

Kết hợp thông tin issuer với serial number giúp phân biệt chứng chỉ trong phạm vi CA phát hành. Số sê-ri riêng lẻ không đủ để nhận diện duy nhất trên toàn bộ PKI vì các CA khác nhau có thể phát hành chứng chỉ có cùng số sê-ri.

Bên kiểm tra cần bảo đảm CertID được tạo từ đúng chứng chỉ issuer. Nếu dùng nhầm issuer, responder có thể trả `unknown` hoặc phản hồi không khớp. Không được diễn giải phản hồi cho một CertID khác thành trạng thái của chứng chỉ đang xác thực.

Ví dụ khái quát:

- Chứng chỉ đầu cuối có issuer là CA trung gian A và serial number là 1234.
- Bên kiểm tra tạo CertID từ tên và khóa công khai của CA trung gian A cùng serial number 1234.
- OCSP responder tra cứu trạng thái cho đúng định danh này.
- Bên kiểm tra xác minh phản hồi chứa CertID tương ứng với yêu cầu.

Đây là lý do cần kiểm tra CertID trong phản hồi, không chỉ đọc chuỗi `good` hoặc `revoked` mà responder trả về.

## 3. Phân biệt trạng thái phản hồi và trạng thái chứng chỉ

Một thông điệp OCSP có hai lớp kết quả khác nhau:

1. **Response status:** cho biết responder có xử lý được yêu cầu ở mức giao thức hay không.
2. **Certificate status:** cho biết trạng thái của chứng chỉ được nhận diện bởi CertID trong một phản hồi thành công.

Các trạng thái ngoài của phản hồi có thể gồm:

| Response status | Ý nghĩa khái quát | Cách xử lý |
|---|---|---|
| `successful` | Responder đã tạo phản hồi theo yêu cầu | Tiếp tục kiểm tra chữ ký, CertID, thời gian và certificate status |
| `malformedRequest` | Yêu cầu không đúng định dạng hoặc không hợp lệ | Sửa yêu cầu; không suy ra trạng thái chứng chỉ |
| `internalError` | Responder gặp lỗi nội bộ | Xử lý như lỗi dịch vụ; áp dụng chính sách dự phòng |
| `tryLater` | Responder yêu cầu thử lại sau | Có thể thử lại theo giới hạn; không xem là good |
| `sigRequired` | Yêu cầu cần có chữ ký theo chính sách responder | Tạo yêu cầu phù hợp nếu được phép |
| `unauthorized` | Responder không chấp nhận hoặc không được phép xử lý yêu cầu | Không sử dụng phản hồi để kết luận trạng thái |

Chỉ khi response status là `successful` và có dữ liệu phản hồi hợp lệ, bên kiểm tra mới đánh giá trạng thái chứng chỉ. Một phản hồi `tryLater` không chứa kết luận rằng chứng chỉ `unknown`; đó là lỗi hoặc trạng thái xử lý ở lớp giao thức.

Ba certificate status chính:

| Certificate status | Ý nghĩa |
|---|---|
| `good` | Responder không ghi nhận chứng chỉ bị thu hồi theo dữ liệu và phạm vi mà nó quản lý tại thời điểm phản hồi. |
| `revoked` | Responder cho biết chứng chỉ đã bị thu hồi; phản hồi có thể kèm thời điểm và lý do thu hồi. |
| `unknown` | Responder không có đủ thông tin để xác định trạng thái của chứng chỉ được yêu cầu. |

Phải giữ riêng hai lớp này trong thiết kế, nhật ký và kiểm thử. Không biến lỗi giao thức thành trạng thái chứng chỉ, và không coi mọi phản hồi không thành công là `unknown`.

## 4. Trạng thái good

`good` thường là kết quả mong muốn khi kiểm tra trạng thái thu hồi, nhưng ý nghĩa của nó có giới hạn. Nó cho biết responder không có thông tin cho thấy chứng chỉ được nhận diện bởi CertID đã bị thu hồi trong phạm vi dữ liệu mà responder cung cấp.

`good` không khẳng định tất cả những điều sau:

- Chứng chỉ chắc chắn đã được phát hành hợp lệ.
- Chữ ký CA trên chứng chỉ chắc chắn hợp lệ.
- Đường dẫn chứng chỉ kết thúc ở trust anchor được bên kiểm tra chấp nhận.
- Chứng chỉ còn trong thời hạn hiệu lực tại thời điểm sử dụng.
- Danh tính trong chứng chỉ khớp với máy chủ, người dùng hoặc workload đang được xác thực.
- Key Usage và EKU phù hợp với mục đích hiện tại.
- Thuật toán và kích thước khóa đáp ứng chính sách.
- Khóa riêng chưa từng bị sao chép hoặc sử dụng trái phép.
- Mọi nguồn trạng thái trên toàn hệ thống đều đã đồng bộ.

Đặc biệt, theo ý nghĩa của OCSP, `good` không nhất thiết là lời xác nhận rằng chứng chỉ đã được phát hành. Nó là kết quả trạng thái thu hồi đối với định danh được hỏi. Bên xác thực vẫn phải xây dựng và kiểm tra đường dẫn chứng chỉ theo chính sách.

Ví dụ: một responder trả `good` cho chứng chỉ có serial number được hỏi. Tuy nhiên, chứng chỉ đó do CA thử nghiệm ký và CA thử nghiệm không nằm trong trust store của dịch vụ sản xuất. Dịch vụ sản xuất vẫn phải từ chối vì đường dẫn không được tin cậy.

Một ví dụ khác: responder trả `good`, nhưng SAN của chứng chỉ không khớp tên dịch vụ mà máy khách muốn kết nối. Xác thực danh tính vẫn thất bại.

Vì vậy, không nên ghi log hoặc hiển thị `good` như “chứng chỉ hợp lệ toàn diện”. Nên mô tả chính xác đây là trạng thái thu hồi được responder báo cáo, sau đó ghi nhận kết quả xác minh chứng chỉ tổng thể riêng.

## 5. Trạng thái revoked

`revoked` có nghĩa responder báo rằng chứng chỉ đã bị thu hồi. Phản hồi có thể bao gồm:

- `revocationTime`: thời điểm thu hồi được ghi nhận.
- `revocationReason`: lý do thu hồi nếu được cung cấp.
- Các thông tin bổ sung theo cấu trúc phản hồi và profile áp dụng.

Một số lý do thu hồi thường gặp gồm:

| Lý do | Ý nghĩa |
|---|---|
| `keyCompromise` | Khóa riêng tương ứng bị xâm phạm |
| `CACompromise` | Khóa riêng của CA bị xâm phạm |
| `affiliationChanged` | Quan hệ hoặc đơn vị của chủ thể thay đổi |
| `superseded` | Chứng chỉ đã được thay thế |
| `cessationOfOperation` | Chủ thể hoặc hoạt động liên quan đã ngừng |
| `privilegeWithdrawn` | Quyền hoặc tư cách liên quan đã bị rút |
| `certificateHold` | Chứng chỉ đang bị tạm đình chỉ theo chính sách |

Nếu phản hồi hợp lệ và trạng thái là `revoked`, bên xác thực phải từ chối chứng chỉ theo chính sách áp dụng. Không nên tiếp tục phiên chỉ vì chứng chỉ còn hạn hoặc chữ ký CA vẫn xác minh được.

Thời điểm thu hồi có ý nghĩa trong đánh giá lịch sử. Ví dụ, chữ ký được tạo trước thời điểm khóa bị xâm phạm có thể cần được đánh giá dựa trên dấu thời gian đáng tin cậy, bằng chứng trạng thái tại thời điểm ký và chính sách chữ ký dài hạn. Trạng thái hiện tại `revoked` không tự động trả lời mọi câu hỏi về hiệu lực của chữ ký trong quá khứ.

Lý do `certificateHold` có tính chất tạm đình chỉ theo cơ chế và chính sách áp dụng. Việc gỡ trạng thái hold hoặc thay đổi trạng thái cần tuân theo quy trình được định nghĩa; không tự suy ra rằng mọi trạng thái revoked đều có thể được khôi phục về good.

## 6. Trạng thái unknown

`unknown` cho biết responder không có đủ thông tin để xác định trạng thái của chứng chỉ được hỏi. Điều này có thể xảy ra khi:

- Responder không quản lý CA phát hành hoặc không có dữ liệu về issuer đó.
- Chứng chỉ hoặc số sê-ri không nằm trong cơ sở dữ liệu trạng thái mà responder tra cứu.
- CertID được tạo từ issuer không đúng.
- Responder không thể ánh xạ yêu cầu tới dữ liệu chứng chỉ mà nó quản lý.
- Hạ tầng dữ liệu trạng thái chưa đồng bộ hoặc không có thông tin cần thiết.

`unknown` không đồng nghĩa với `good`. Responder không xác nhận rằng chứng chỉ chưa bị thu hồi; nó nói rằng không thể kết luận. Nếu hệ thống chấp nhận `unknown` như `good`, kẻ tấn công có thể lợi dụng một responder không biết chứng chỉ để vượt qua kiểm tra trạng thái.

Khi nhận `unknown`, bên xác thực cần:

1. Kiểm tra CertID có được tạo từ đúng issuer và serial number không.
2. Xác minh responder có phải nguồn trạng thái được chấp nhận cho CA đó không.
3. Kiểm tra xem có responder hoặc nguồn trạng thái khác được chính sách cho phép không.
4. Có thể dùng CRL hợp lệ nếu đây là phương án dự phòng được thiết kế trước.
5. Nếu vẫn không thể xác định trạng thái, áp dụng chính sách dành cho trạng thái không xác định.

Không được tự động đổi `unknown` thành `good`, cũng không được thay issuer hoặc serial number để thử cho tới khi nhận được một kết quả thuận lợi.

## 7. Xác minh tính xác thực của phản hồi OCSP

Phản hồi OCSP có chữ ký số. Bên kiểm tra phải xác minh chữ ký và quyền của responder trước khi tin trạng thái.

Responder có thể là CA phát hành chứng chỉ hoặc một responder được ủy quyền. Nếu dùng responder được ủy quyền, bên kiểm tra cần xác minh chứng chỉ responder theo quy tắc OCSP và chính sách liên quan. Chứng chỉ responder cần có mục đích OCSP Signing phù hợp và được phát hành bởi CA có thẩm quyền cho việc trả lời trạng thái đó.

Các bước xác minh quan trọng:

- **Response status:** xác nhận lớp trạng thái giao thức là successful trước khi xử lý certificate status.
- **Chữ ký phản hồi:** xác minh chữ ký bằng khóa công khai của responder phù hợp.
- **Danh tính responder:** xác minh responder là CA hoặc responder được ủy quyền, không chỉ là một chứng chỉ bất kỳ có khóa dùng được.
- **Chứng chỉ responder:** kiểm tra chuỗi, thời hạn, mục đích và các điều kiện liên quan theo quy tắc OCSP.
- **CertID:** bảo đảm phản hồi tương ứng với đúng issuer và serial number được yêu cầu.
- **Độ mới:** kiểm tra thời điểm phản hồi và giới hạn cache.
- **Phạm vi:** bảo đảm responder có thẩm quyền cung cấp trạng thái cho issuer/chứng chỉ đó.
- **Nonce nếu sử dụng:** kiểm tra nonce trong phản hồi khớp với yêu cầu tương ứng.

Một chữ ký OCSP hợp lệ không tự làm cho trạng thái có ý nghĩa nếu responder không có thẩm quyền. Tương tự, responder đúng nhưng phản hồi đã quá cũ không đủ để chứng minh trạng thái hiện tại.

Không được chấp nhận phản hồi chỉ dựa trên kết nối TLS tới responder. Bảo vệ kênh truyền không thay thế xác minh chữ ký của dữ liệu OCSP; phản hồi có thể được cache, chuyển tiếp hoặc nhận từ nguồn trung gian nên cần kiểm tra tính xác thực ở cấp thông điệp.

## 8. Độ mới của phản hồi: producedAt, thisUpdate và nextUpdate

OCSP phản hồi có các mốc thời gian giúp bên kiểm tra đánh giá dữ liệu trạng thái có còn phù hợp hay không.

| Trường thời gian | Ý nghĩa |
|---|---|
| `producedAt` | Thời điểm responder tạo phản hồi OCSP |
| `thisUpdate` | Thời điểm mà thông tin trạng thái trong phản hồi được biết là đúng hoặc được cập nhật |
| `nextUpdate` | Thời điểm dự kiến có thông tin trạng thái mới hơn; trường này có thể không xuất hiện |

Bên kiểm tra cần áp dụng giới hạn thời gian phù hợp với chính sách và profile. Một phản hồi có chữ ký đúng nhưng quá cũ có thể không phản ánh việc thu hồi vừa xảy ra. Nếu `nextUpdate` có mặt, cần kiểm tra phản hồi còn trong khoảng được chấp nhận. Nếu không có `nextUpdate`, chính sách cần xác định thời gian tối đa mà phản hồi được phép sử dụng.

Cần xem xét sai lệch đồng hồ giữa bên kiểm tra và responder. Thời gian hệ thống sai có thể khiến phản hồi mới bị coi là cũ hoặc phản hồi cũ bị chấp nhận. Đồng hồ của các thành phần quan trọng cần được đồng bộ và giám sát.

### Cache phản hồi

Cache giúp giảm tải responder và giảm độ trễ. Tuy nhiên, cache kéo dài thời gian một trạng thái cũ có thể được sử dụng sau khi CA đã thu hồi chứng chỉ.

Chính sách cache cần xác định:

- Thời gian tối đa sử dụng phản hồi.
- Cách áp dụng `nextUpdate` và giới hạn nội bộ.
- Cách xử lý phản hồi thiếu `nextUpdate`.
- Cách làm mới khi có sự kiện thu hồi khẩn cấp.
- Phạm vi cache theo CertID, issuer và responder.
- Cách loại bỏ phản hồi không còn hợp lệ.

Không nên dùng cache chỉ vì responder đang lỗi nếu phản hồi đã vượt thời hạn chấp nhận. Nếu có cơ chế stale response cho một số trường hợp, cần xác định rõ giới hạn, loại chứng chỉ, thời gian tối đa và người phê duyệt chính sách.

## 9. Nonce và nguy cơ phát lại

OCSP có thể dùng extension nonce để liên kết phản hồi với yêu cầu cụ thể. Bên gửi tạo nonce trong yêu cầu; responder đưa giá trị tương ứng vào phản hồi. Bên kiểm tra so sánh nonce để xác nhận phản hồi được tạo cho yêu cầu đó, giúp giảm nguy cơ sử dụng lại phản hồi cũ trong một số mô hình trao đổi trực tiếp.

Nonce không phải lúc nào cũng bắt buộc. Việc dùng nonce có thể ảnh hưởng khả năng cache và tương thích với responder. Một hệ thống cần quyết định dựa trên mô hình đe dọa, profile và khả năng hỗ trợ của các bên.

Nếu dùng nonce:

- Giá trị cần đủ khó đoán và mới cho từng yêu cầu theo chính sách.
- Bên kiểm tra phải xác minh nonce phản hồi khớp nonce đã gửi.
- Không chấp nhận phản hồi thiếu hoặc sai nonce khi chính sách yêu cầu.
- Không tái sử dụng nonce theo cách làm mất khả năng phát hiện phản hồi cũ.

Nếu không dùng nonce, bên kiểm tra phải dựa nhiều hơn vào chữ ký phản hồi, thời gian, giới hạn cache và chính sách độ mới. Không nên nghĩ rằng nonce thay thế được mọi kiểm tra thời gian hoặc xác thực responder.

## 10. OCSP stapling và quyền riêng tư

Trong truy vấn OCSP trực tiếp, bên kiểm tra gửi yêu cầu tới responder. Điều này có thể làm lộ cho responder thông tin về chứng chỉ mà bên kiểm tra đang xác minh, từ đó có thể tiết lộ một phần lịch sử kết nối hoặc mối quan hệ dịch vụ.

OCSP stapling cho phép máy chủ lấy phản hồi OCSP đã ký từ responder rồi gửi kèm trong quá trình thiết lập kết nối bảo mật. Máy khách kiểm tra chữ ký, danh tính responder, CertID và độ mới của phản hồi được đính kèm.

Lợi ích thường gặp:

- Giảm số truy vấn trực tiếp từ máy khách tới responder.
- Giảm độ trễ và sự phụ thuộc kết nối của máy khách trong thời điểm bắt tay.
- Hạn chế việc responder quan sát từng máy khách đang kiểm tra chứng chỉ máy chủ.
- Giúp máy chủ chủ động phân phối phản hồi trạng thái còn mới.

Stapling không có nghĩa máy khách được tin phản hồi vô điều kiện. Máy khách vẫn phải xác minh chữ ký, responder, phạm vi và thời gian. Nếu phản hồi thiếu, sai hoặc quá cũ, hành vi phải theo chính sách xác thực. Máy chủ gửi kèm một phản hồi OCSP không hợp lệ không thể làm chứng chỉ trở nên đáng tin.

OCSP stapling cũng phụ thuộc vào việc máy chủ cập nhật phản hồi trước khi phản hồi cũ hết hạn. Nếu máy chủ không lấy được phản hồi mới, cần có chính sách rõ ràng về việc tiếp tục gửi phản hồi cache còn hợp lệ hay từ chối/giới hạn kết nối.

## 11. Khi OCSP không khả dụng

Responder có thể tạm thời không truy cập được do lỗi mạng, bảo trì, quá tải hoặc sự cố vận hành. Khi đó, bên xác thực không nhận được trạng thái mới. Đây là tình huống khác với `revoked` và `unknown`.

Các lựa chọn chính sách thường gồm:

**Fail-closed:** nếu không có trạng thái đủ tin cậy, từ chối hoặc tạm dừng xác thực. Cách này giảm nguy cơ chấp nhận chứng chỉ đã bị thu hồi nhưng có thể ảnh hưởng tính sẵn sàng.

**Fail-open có giới hạn:** cho phép tiếp tục trong một số điều kiện được phê duyệt, ví dụ dùng phản hồi cache còn trong thời hạn. Cách này tăng khả năng sẵn sàng nhưng phải giới hạn thời gian, loại tài nguyên và phạm vi rủi ro.

**Nguồn dự phòng:** dùng CRL hoặc một responder dự phòng được quản trị nếu chính sách cho phép. Nguồn dự phòng vẫn phải được xác minh chữ ký, issuer, phạm vi và độ mới.

Không có một chính sách phù hợp cho mọi môi trường. Hệ thống đặc quyền, giao dịch giá trị cao hoặc xác thực CA có thể cần cách xử lý chặt hơn các dịch vụ ít rủi ro. Dù chọn cách nào, không được âm thầm chuyển lỗi kết nối thành `good`.

Phải phân biệt:

| Tình huống | Ý nghĩa | Hành vi |
|---|---|---|
| Responder trả `revoked` | Có thông tin chứng chỉ bị thu hồi | Từ chối theo chính sách |
| Responder trả `unknown` | Không xác định được trạng thái | Không coi là good; áp dụng chính sách unknown |
| Responder trả lỗi giao thức | Không hoàn tất được yêu cầu | Xử lý lỗi dịch vụ; không suy ra certificate status |
| Không kết nối được responder | Không có phản hồi mới | Dùng cache/nguồn dự phòng còn hợp lệ hoặc áp dụng fail-closed/fail-open đã phê duyệt |
| Phản hồi sai chữ ký hoặc sai CertID | Không xác thực được dữ liệu trạng thái | Từ chối phản hồi; không dùng trạng thái bên trong |

## 12. Ví dụ tình huống

### Tình huống A: phản hồi good nhưng chứng chỉ sai tên

Một máy khách nhận chứng chỉ máy chủ có chuỗi tin cậy hợp lệ và OCSP trả `good`. Tuy nhiên, tên máy chủ được yêu cầu không xuất hiện trong SAN theo quy tắc so khớp.

Kết quả: từ chối xác thực tên máy chủ. Trạng thái `good` chỉ cho biết responder không báo chứng chỉ bị thu hồi; nó không xác minh tên đích.

### Tình huống B: phản hồi revoked do khóa bị lộ

Một CA ghi nhận khóa riêng của chủ thể bị xâm phạm và thu hồi chứng chỉ. OCSP trả `revoked`, kèm thời điểm thu hồi và lý do phù hợp.

Kết quả: bên xác thực từ chối chứng chỉ, cập nhật trạng thái theo chính sách và chuyển chủ thể sang quy trình cấp khóa/chứng chỉ thay thế. Không tiếp tục dùng chứng chỉ cũ chỉ vì nó còn thời hạn.

### Tình huống C: responder trả unknown

Một yêu cầu OCSP dùng CertID được tạo từ issuer không đúng. Responder không tìm thấy trạng thái tương ứng và trả `unknown`.

Kết quả: kiểm tra lại issuer, CertID và phạm vi responder. Không chuyển kết quả thành `good`; nếu không thể xác định đúng trạng thái qua nguồn được phép, áp dụng chính sách unknown.

### Tình huống D: phản hồi có chữ ký đúng nhưng quá cũ

Bên kiểm tra nhận phản hồi có chữ ký hợp lệ nhưng `nextUpdate` đã qua hoặc phản hồi vượt giới hạn cache nội bộ.

Kết quả: không sử dụng phản hồi như trạng thái hiện tại. Truy vấn lại hoặc dùng nguồn trạng thái dự phòng còn hợp lệ; nếu không có, áp dụng chính sách khi trạng thái không thể kiểm tra.

### Tình huống E: response status là tryLater

Responder trả response status `tryLater`, không có certificate status đáng tin cậy.

Kết quả: có thể thử lại theo giới hạn và chính sách vận hành. Không ghi nhận chứng chỉ là `unknown` hoặc `good` chỉ từ mã lỗi giao thức.

### Tình huống F: OCSP stapling không hợp lệ

Máy chủ gửi phản hồi OCSP stapled nhưng chữ ký không xác minh được hoặc CertID không khớp chứng chỉ máy chủ.

Kết quả: từ chối phản hồi stapled. Máy khách chỉ có thể dùng nguồn trạng thái khác nếu chính sách cho phép và mọi kiểm tra vẫn được thực hiện đầy đủ.

## 13. Kiểm thử OCSP

Kiểm thử cần bao gồm ba trạng thái chứng chỉ, trạng thái giao thức, tính xác thực của responder và thời gian phản hồi.

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Good hợp lệ | Response successful, CertID đúng, chữ ký và thời gian hợp lệ, status good | Chấp nhận bước kiểm tra thu hồi; tiếp tục các kiểm tra chứng chỉ khác |
| Revoked | Phản hồi hợp lệ báo revoked | Từ chối chứng chỉ theo chính sách |
| Unknown | Responder không xác định được CertID | Không coi là good; áp dụng chính sách unknown |
| Sai CertID | Phản hồi thuộc issuer hoặc serial khác | Từ chối phản hồi |
| Sai chữ ký | Thay đổi nội dung phản hồi hoặc dùng khóa không đúng | Từ chối phản hồi |
| Responder không được ủy quyền | Chứng chỉ ký phản hồi không có thẩm quyền OCSP phù hợp | Từ chối phản hồi |
| Responder cert hết hạn | Chứng chỉ responder không còn hiệu lực | Từ chối phản hồi theo quy tắc xác minh |
| Response status lỗi | malformedRequest, internalError, tryLater hoặc unauthorized | Xử lý lỗi giao thức; không suy ra good/revoked/unknown |
| Phản hồi quá cũ | thisUpdate/nextUpdate vượt chính sách thời gian | Không sử dụng như trạng thái hiện tại |
| Đồng hồ sai lệch | Thời gian bên kiểm tra không chính xác | Phát hiện hoặc giám sát sai lệch; không nới lỏng tùy tiện |
| Nonce đúng | Phản hồi echo đúng nonce yêu cầu | Chấp nhận nonce nếu các kiểm tra khác đạt |
| Nonce sai hoặc thiếu | Chính sách yêu cầu nonce nhưng phản hồi không khớp | Từ chối phản hồi |
| Không có nextUpdate | Phản hồi không chỉ rõ thời điểm cập nhật kế tiếp | Áp dụng giới hạn tuổi tối đa theo chính sách |
| Responder không khả dụng | Lỗi kết nối hoặc timeout | Dùng nguồn dự phòng/cache hợp lệ hoặc chính sách fail-closed/fail-open đã định |
| Stapling hợp lệ | Máy chủ gửi phản hồi còn mới và đúng chứng chỉ | Máy khách xác minh và dùng kết quả |
| Stapling sai | Chữ ký, CertID hoặc thời gian không hợp lệ | Không chấp nhận phản hồi |
| Trạng thái đã thay đổi | Cache good cũ trong khi chứng chỉ vừa bị thu hồi | Làm mới theo giới hạn; không dùng cache quá tuổi |
| Nhiều issuer | Hai CA có thể phát hành cùng serial number | Phân biệt bằng CertID có thông tin issuer |

Ngoài kiểm thử chức năng, cần kiểm tra vận hành:

- Log phân biệt response status với certificate status.
- Không ghi nhận `unknown` hoặc lỗi responder thành `good`.
- Cache có giới hạn tuổi và được làm mới đúng cách.
- Responder được giám sát về độ sẵn sàng, độ trễ và thời gian cập nhật.
- Phản hồi stapled được xác minh như phản hồi OCSP thông thường.
- Thông tin truy vấn không làm lộ dữ liệu nhạy cảm ngoài nhu cầu vận hành.
- Khi có sự cố, các điểm xác thực áp dụng cùng chính sách và không tự tạo fallback riêng.

## 14. Checklist thiết kế và vận hành

Trước khi đưa OCSP vào sử dụng, hãy kiểm tra:

1. CertID có được tạo từ đúng issuer và serial number không?
2. Responder có thẩm quyền cung cấp trạng thái cho CA đó không?
3. Chữ ký phản hồi có được xác minh bằng khóa responder hợp lệ không?
4. Chứng chỉ responder có mục đích OCSP Signing và chuỗi phù hợp không?
5. Response status và certificate status có được xử lý tách biệt không?
6. `good` có được hiểu đúng là kết quả trạng thái thu hồi, không phải kết luận hợp lệ toàn diện không?
7. `revoked` có dẫn tới từ chối và quy trình xử lý phù hợp không?
8. `unknown` có được giữ là trạng thái không xác định, không tự đổi thành good không?
9. thisUpdate, nextUpdate và producedAt có được kiểm tra theo chính sách không?
10. Cache có giới hạn tuổi và cơ chế làm mới khi thu hồi khẩn cấp không?
11. Nonce có được dùng và kiểm tra đúng khi profile yêu cầu không?
12. OCSP stapling có được xác minh đầy đủ và xử lý khi thiếu/sai không?
13. Chính sách khi responder không khả dụng đã được phê duyệt và kiểm thử chưa?
14. CRL hoặc nguồn dự phòng có được quản trị và xác minh đúng không?
15. Nhật ký có đủ thông tin chẩn đoán nhưng không tiết lộ dữ liệu nhạy cảm không?

## Kết luận

OCSP cung cấp trạng thái thu hồi cho một chứng chỉ được nhận diện bằng CertID. Trong phản hồi thành công, `good` cho biết responder không ghi nhận chứng chỉ bị thu hồi theo dữ liệu mà nó quản lý; `revoked` cho biết chứng chỉ đã bị thu hồi; `unknown` cho biết responder không xác định được trạng thái. Các trạng thái này khác với response status ở lớp giao thức và không thay thế xác minh đường dẫn, danh tính, thời hạn hay mục đích sử dụng.

Bên xác thực phải xác minh chữ ký và thẩm quyền responder, CertID, độ mới, phạm vi và nonce nếu được dùng. Phản hồi quá cũ, sai chữ ký, sai CertID hoặc không được ủy quyền không thể được dùng làm bằng chứng trạng thái. Khi responder không khả dụng, hệ thống cần áp dụng chính sách cache, nguồn dự phòng hoặc fail-closed/fail-open đã phê duyệt; không âm thầm coi lỗi là good. Hiểu đúng giới hạn của từng trạng thái giúp duy trì quyết định xác thực nhất quán và an toàn.
