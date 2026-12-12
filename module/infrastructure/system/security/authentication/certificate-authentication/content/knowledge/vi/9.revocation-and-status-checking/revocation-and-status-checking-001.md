# Phân biệt hết hạn, thu hồi và thời điểm trạng thái có hiệu lực

Khi xác minh chứng chỉ số, cần phân biệt ba khái niệm thường bị nhầm lẫn: **hết hạn**, **thu hồi** và **thời điểm trạng thái có hiệu lực**. Hết hạn là kết quả của khoảng thời gian được ghi trong chứng chỉ. Thu hồi là hành động của tổ chức có thẩm quyền thông báo rằng chứng chỉ không còn được chấp nhận trước khi hoặc trong thời hạn sử dụng dự kiến. Thời điểm trạng thái có hiệu lực giúp bên xác minh hiểu trạng thái đó áp dụng từ khi nào, trong khi thông tin thu hồi được công bố và cập nhật có thể đến sau thời điểm sự kiện thực tế.

Sự phân biệt này quan trọng khi đánh giá chứng chỉ hiện tại, điều tra sự cố khóa bị lộ, kiểm tra chữ ký đã tạo trong quá khứ hoặc xử lý dữ liệu trạng thái cũ. Bài học trình bày các nguyên tắc áp dụng chung cho người dùng, thiết bị, máy chủ và dịch vụ, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, bạn có thể:

- Phân biệt thời hạn `notBefore`/`notAfter` với trạng thái thu hồi.
- Giải thích vì sao chứng chỉ còn hạn vẫn có thể bị thu hồi và chứng chỉ hết hạn không tự động trở thành chứng chỉ bị thu hồi.
- Phân biệt thời điểm xảy ra sự cố, thời điểm thu hồi được ghi nhận và thời điểm trạng thái được công bố.
- Đọc các mốc thời gian quan trọng trong CRL và OCSP.
- Đánh giá độ mới của dữ liệu trạng thái và chính sách khi không thể kiểm tra trạng thái.
- Xử lý hợp lý việc xác minh hiện tại và xác minh chữ ký trong quá khứ.

## 1. Ba khái niệm cần tách biệt

| Khái niệm | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Hết hạn (expiration) | Thời điểm hiện tại nằm ngoài khoảng hiệu lực ghi trong chứng chỉ | Chứng chỉ có còn trong thời hạn được cấp không? |
| Thu hồi (revocation) | CA hoặc chủ thể có thẩm quyền công bố chứng chỉ không còn được chấp nhận | Chứng chỉ có bị vô hiệu hóa trước khi hết hạn hoặc theo một quyết định thu hồi không? |
| Thời điểm trạng thái có hiệu lực | Mốc thời gian liên quan đến sự kiện thu hồi hoặc thời điểm dữ liệu trạng thái phản ánh | Trạng thái áp dụng từ khi nào và dữ liệu xác minh phản ánh trạng thái tại thời điểm nào? |

Hết hạn và thu hồi là hai cơ chế độc lập. Một chứng chỉ có thể:

- Còn hạn và chưa bị thu hồi.
- Còn hạn nhưng đã bị thu hồi.
- Đã hết hạn và trước đó chưa từng bị thu hồi.
- Đã hết hạn và cũng từng bị thu hồi trong thời hạn sử dụng.

Không nên dùng từ “hết hạn” để mô tả mọi chứng chỉ không còn được chấp nhận. Việc phân biệt giúp xác định nguyên nhân, trách nhiệm, thời điểm và hành động khắc phục phù hợp.

## 2. Hết hạn: khoảng thời gian hiệu lực trong chứng chỉ

Chứng chỉ X.509 có trường `Validity` với hai mốc:

- `notBefore`: thời điểm bắt đầu hiệu lực.
- `notAfter`: thời điểm kết thúc hiệu lực.

Khi xác minh cho một thời điểm cụ thể, bên relying party cần kiểm tra thời điểm đó nằm trong khoảng hiệu lực theo quy tắc thời gian của chuẩn và chính sách áp dụng. Nếu thời điểm xác minh nằm trước `notBefore` hoặc sau `notAfter`, chứng chỉ không hợp lệ về thời gian.

### Ví dụ

Một chứng chỉ có thời hạn từ ngày 1 tháng 3 đến hết ngày 31 tháng 8:

| Thời điểm kiểm tra | Kết quả theo thời hạn |
|---|---|
| Ngày 15 tháng 2 | Chưa đến `notBefore`, chưa có hiệu lực |
| Ngày 15 tháng 5 | Nằm trong khoảng hiệu lực |
| Ngày 1 tháng 9 | Đã qua `notAfter`, hết hạn |

Hết hạn xảy ra theo thời gian được ghi trong chứng chỉ; CA không cần phát hành thông báo thu hồi để chứng chỉ hết hiệu lực theo thời hạn. Việc hết hạn cũng không có nghĩa khóa riêng đã bị lộ hoặc chủ thể đã có hành vi sai trái.

### Hết hạn không phải thu hồi

Khi chứng chỉ hết hạn, bên relying party từ chối sử dụng nó cho những mục đích yêu cầu chứng chỉ còn hiệu lực tại thời điểm đó. Tuy nhiên, một số ứng dụng có thể cần xác minh chữ ký hoặc giao dịch được tạo trước ngày hết hạn. Trong trường hợp này, ứng dụng có thể đánh giá trạng thái chứng chỉ tại thời điểm ký, nếu có dấu thời gian đáng tin cậy và chính sách cho phép xác minh lịch sử.

Không được tự động coi chữ ký cũ là hợp lệ chỉ vì nó được cho là tạo trước ngày hết hạn. Cần có bằng chứng đáng tin cậy về thời điểm ký, đường dẫn chứng chỉ và trạng thái chứng chỉ tại thời điểm liên quan.

## 3. Thu hồi: chứng chỉ không còn được chấp nhận trước khi hết hạn

Thu hồi là hành động của CA hoặc chủ thể được trao thẩm quyền nhằm thông báo rằng một chứng chỉ không còn được tin cậy. Chứng chỉ bị thu hồi có thể vẫn nằm trong khoảng `notBefore` đến `notAfter`, nhưng bên relying party cần từ chối nó theo chính sách xác minh.

Các nguyên nhân thu hồi thường gặp:

- Khóa riêng bị lộ, bị sao chép hoặc nghi ngờ bị sử dụng trái phép.
- Người dùng rời tổ chức, tài khoản bị khóa hoặc quyền đại diện kết thúc.
- Thiết bị bị mất, bị đánh cắp, bị xâm nhập hoặc ngừng quản lý.
- Máy chủ hoặc dịch vụ không còn thuộc quyền kiểm soát của chủ thể được cấp chứng chỉ.
- Chứng chỉ được phát hành sai danh tính, SAN, EKU hoặc mục đích.
- CA hoặc khóa CA bị xâm nhập, hoặc có sai sót nghiêm trọng trong quy trình cấp phát.
- Chính sách hoặc thỏa thuận yêu cầu chấm dứt chứng chỉ trước thời hạn.

Thu hồi không xóa chứng chỉ khỏi mọi nơi và không tự xóa các bản sao khóa riêng. Nó công bố trạng thái để các bên relying party có thể kiểm tra và từ chối chứng chỉ. Nếu khóa riêng đã bị sao chép, kẻ tấn công vẫn có thể tạo chữ ký toán học hợp lệ; relying party cần kiểm tra trạng thái chứng chỉ và các biện pháp ứng cứu bổ sung.

### Thu hồi khác với xóa hoặc hủy khóa

Thu hồi chứng chỉ và hủy khóa riêng là hai hoạt động riêng:

- Thu hồi thay đổi trạng thái tin cậy của chứng chỉ trong hệ thống PKI.
- Hủy khóa làm cho khóa không còn khả năng được sử dụng theo quy trình quản lý khóa.

Nếu khóa đã bị sao chép, việc hủy bản khóa trên thiết bị gốc không xóa được bản sao của kẻ tấn công. Khi có nghi ngờ lộ khóa, cần thu hồi chứng chỉ, thay khóa, xử lý các bản sao và đánh giá những chữ ký hoặc phiên có thể bị ảnh hưởng.

## 4. Thời điểm xảy ra sự cố và thời điểm thu hồi

Một sự cố có thể xảy ra trước khi CA nhận được yêu cầu thu hồi. Ví dụ, khóa riêng bị lộ vào buổi sáng nhưng tổ chức chỉ phát hiện và gửi yêu cầu vào buổi chiều. CA có thể xử lý và công bố thông tin thu hồi sau đó.

Vì vậy, cần phân biệt:

1. **Thời điểm sự cố hoặc thời điểm khóa bị nghi ngờ mất an toàn:** khi sự kiện thực tế xảy ra hoặc được cho là đã xảy ra.
2. **Thời điểm CA xử lý thu hồi:** khi CA ghi nhận và thực hiện quyết định thu hồi theo quy trình.
3. **Thời điểm dữ liệu trạng thái được tạo:** khi CRL hoặc phản hồi OCSP được tạo.
4. **Thời điểm dữ liệu trạng thái được công bố/nhận:** khi bên relying party có thể truy xuất dữ liệu đó.
5. **Thời điểm bên relying party kiểm tra:** khi ứng dụng đánh giá chứng chỉ cho một phiên hoặc một đối tượng cụ thể.

Các mốc có thể khác nhau. Nếu bên xác minh chỉ nhìn thấy dữ liệu trạng thái được công bố sau sự cố, nó có thể chưa biết chính xác thời điểm khóa bắt đầu bị xâm phạm. Một số định dạng và quy trình cho phép ghi thêm thời điểm nghi ngờ mất hiệu lực để hỗ trợ đánh giá lịch sử.

## 5. Các mốc thời gian trong CRL

Certificate Revocation List (CRL) là danh sách được CA hoặc đơn vị có thẩm quyền ký, liệt kê các chứng chỉ đã bị thu hồi trong phạm vi của danh sách. Bên relying party tải CRL, xác minh chữ ký và kiểm tra số sê-ri của chứng chỉ cần xác minh.

Các trường thời gian quan trọng:

- `thisUpdate`: thời điểm CRL hiện tại được phát hành hoặc bắt đầu được xem là có hiệu lực theo dữ liệu CRL.
- `nextUpdate`: thời điểm dự kiến phải có CRL mới; sau mốc này, CRL có thể bị xem là cũ theo chính sách.
- `revocationDate` trong một mục CRL: thời điểm thu hồi được ghi cho chứng chỉ đó.
- `invalidityDate` nếu có: phần mở rộng có thể ghi thời điểm được biết hoặc nghi ngờ chứng chỉ đã mất hiệu lực, chẳng hạn thời điểm khóa riêng bị xâm phạm.

`revocationDate` và `invalidityDate` không nhất thiết giống nhau. CA có thể xử lý yêu cầu thu hồi sau khi sự cố đã xảy ra. `invalidityDate` giúp ghi nhận thời điểm sự cố được cho là bắt đầu, nhưng relying party cần hiểu chính sách và độ tin cậy của thông tin đó.

### CRL cũ hoặc không còn mới

Nếu thời điểm hiện tại đã vượt `nextUpdate`, bên relying party cần xem CRL là không còn mới theo chính sách. CRL cũ không chứng minh rằng chứng chỉ vẫn chưa bị thu hồi; nó chỉ phản ánh dữ liệu tại thời điểm trước đó. Ứng dụng cần có chính sách rõ ràng: lấy dữ liệu mới, từ chối xác thực, hoặc áp dụng ngoại lệ có giới hạn trong một số tình huống ít rủi ro.

CRL có thể chứa nhiều chứng chỉ và được cập nhật theo chu kỳ. Delta CRL có thể cung cấp thay đổi kể từ một CRL cơ sở, nhưng relying party phải kết hợp đúng CRL cơ sở và delta theo quy tắc tương ứng. Không nên coi một delta CRL độc lập là toàn bộ trạng thái thu hồi.

## 6. Các mốc thời gian trong OCSP

Online Certificate Status Protocol (OCSP) cho phép bên relying party hỏi trạng thái của một chứng chỉ cụ thể từ một responder. Phản hồi thường chứa một trong các trạng thái:

- `good`: responder không báo chứng chỉ đã bị thu hồi trong phạm vi dữ liệu và chính sách phản hồi.
- `revoked`: chứng chỉ đã bị thu hồi; phản hồi có thể kèm thời điểm thu hồi và lý do.
- `unknown`: responder không có đủ thông tin để xác định trạng thái chứng chỉ.

Không nên hiểu `good` là bảo đảm toàn diện rằng chứng chỉ hoàn toàn an toàn hoặc đã vượt qua mọi kiểm tra. Bên relying party vẫn phải kiểm tra chuỗi tin cậy, thời hạn, định danh, mục đích và bằng chứng khóa riêng. `good` chỉ là thông tin trạng thái thu hồi theo phạm vi phản hồi.

Các mốc thời gian OCSP thường gặp:

| Trường | Ý nghĩa |
|---|---|
| `thisUpdate` | Thời điểm trạng thái được biết là đúng theo phản hồi |
| `nextUpdate` | Thời điểm dự kiến có thông tin trạng thái mới; giúp đánh giá độ mới |
| `producedAt` | Thời điểm responder tạo phản hồi |
| `revocationTime` | Thời điểm thu hồi được ghi trong phản hồi đối với trạng thái `revoked` |

`producedAt` có thể muộn hơn `thisUpdate` vì responder tạo phản hồi sau thời điểm trạng thái được cập nhật. Bên relying party cần kiểm tra chữ ký phản hồi, danh tính responder, phạm vi ủy quyền, thời hạn và độ mới của dữ liệu.

### Phản hồi OCSP cũ hoặc không xác định

Một phản hồi `good` có `thisUpdate` quá cũ hoặc đã qua `nextUpdate` không nên được xem như trạng thái hiện tại nếu chính sách yêu cầu dữ liệu mới. Trạng thái `unknown` cũng không tương đương `good`; hệ thống cần xử lý theo chính sách đã công bố thay vì tự chuyển thành chấp nhận.

## 7. Thời điểm trạng thái có hiệu lực và độ trễ công bố

Trạng thái thu hồi có thể được ghi nhận sau khi sự cố xảy ra và được phân phối đến relying party sau đó nữa. Vì vậy, có một khoảng thời gian giữa sự cố, quyết định thu hồi, việc công bố và lúc các bên thực sự cập nhật dữ liệu.

Ví dụ:

| Mốc | Sự kiện minh họa |
|---|---|
| 09:00 | Khóa riêng có dấu hiệu bị sao chép |
| 10:15 | Tổ chức phát hiện và gửi yêu cầu thu hồi |
| 10:30 | CA xử lý và ghi nhận thu hồi |
| 10:40 | CRL mới được phát hành hoặc trạng thái OCSP được cập nhật |
| 10:55 | Một relying party làm mới dữ liệu trạng thái |

Trong khoảng từ lúc sự cố xảy ra đến khi relying party cập nhật dữ liệu, một bên có thể vẫn đang dùng CRL hoặc phản hồi OCSP cũ. Đây là độ trễ trạng thái. Thời hạn CRL/OCSP ngắn hơn có thể giảm khoảng thời gian sử dụng dữ liệu cũ, nhưng làm tăng yêu cầu sẵn sàng và tải cho hệ thống trạng thái.

Tổ chức cần cân bằng:

- Mức rủi ro nếu một chứng chỉ bị lộ nhưng vẫn được chấp nhận trong một khoảng thời gian.
- Tần suất phát hành CRL hoặc cập nhật OCSP.
- Khả năng truy cập responder và điểm phân phối CRL.
- Cơ chế cache và thời gian lưu dữ liệu trạng thái ở relying party.
- Mức sẵn sàng cần thiết khi dịch vụ trạng thái tạm thời không truy cập được.

Không nên tuyên bố rằng thu hồi có hiệu lực tức thì ở mọi nơi. Hiệu quả thực tế phụ thuộc thời điểm xử lý, công bố, cache, chính sách và thời điểm mỗi bên kiểm tra.

## 8. Kiểm tra trạng thái trong quá trình xác minh

Một quy trình xác minh chứng chỉ nên thực hiện các bước phù hợp sau:

1. Kiểm tra thời hạn `notBefore` và `notAfter` tại thời điểm xác minh hoặc thời điểm lịch sử cần đánh giá.
2. Xây dựng đường dẫn chứng chỉ và xác minh chữ ký CA.
3. Kiểm tra định danh, KU, EKU, Basic Constraints và chính sách thuật toán.
4. Xác định cơ chế trạng thái được dùng: CRL, OCSP hoặc cơ chế khác được chấp nhận.
5. Xác minh chữ ký của dữ liệu trạng thái và thẩm quyền của issuer/responder.
6. Kiểm tra `thisUpdate`, `nextUpdate` và các mốc liên quan để đánh giá độ mới.
7. Xử lý trạng thái `revoked`, `unknown`, dữ liệu cũ hoặc lỗi truy cập theo chính sách.
8. Xác minh bằng chứng kiểm soát khóa riêng trong phiên khi giao thức yêu cầu.
9. Ghi nhận kết quả, thời điểm và dữ liệu trạng thái được sử dụng ở mức đủ để kiểm toán.

Trạng thái thu hồi chỉ là một phần của xác minh chứng chỉ. Chứng chỉ có thể không bị thu hồi nhưng vẫn phải bị từ chối do hết hạn, sai tên, sai mục đích hoặc thuật toán không còn được chấp nhận.

## 9. Chính sách khi không kiểm tra được trạng thái

Một tình huống phổ biến là CRL hoặc OCSP không truy cập được do mất kết nối, responder gián đoạn hoặc lỗi cấu hình. Hệ thống cần xác định trước cách xử lý, thay vì để mỗi ứng dụng tự quyết định.

Hai cách tiếp cận thường được thảo luận:

- **Fail closed / hard fail:** nếu không thể xác minh trạng thái theo yêu cầu, từ chối kết nối hoặc giao dịch. Cách này giảm nguy cơ chấp nhận chứng chỉ đã bị thu hồi nhưng có thể ảnh hưởng tính sẵn sàng.
- **Soft fail:** trong một số tình huống, cho phép tiếp tục khi không thể truy vấn trạng thái, dựa trên đánh giá rủi ro và các kiểm soát bù đắp. Cách này tăng tính sẵn sàng nhưng tạo cửa sổ rủi ro nếu chứng chỉ thực sự đã bị thu hồi.

Không có lựa chọn duy nhất phù hợp cho mọi hệ thống. Chính sách nên xem xét mức nhạy cảm của tài nguyên, loại chủ thể, thời gian dữ liệu trạng thái còn mới, khả năng phát hiện sự cố và hậu quả nếu chấp nhận một chứng chỉ bị thu hồi.

Nếu áp dụng soft fail, cần giới hạn phạm vi, thời gian, loại chứng chỉ và ghi nhận lý do. Không nên dùng soft fail để bỏ qua lỗi xác minh chữ ký CRL/OCSP, phản hồi không hợp lệ hoặc dữ liệu rõ ràng đã quá hạn.

## 10. Xác minh trạng thái hiện tại và xác minh lịch sử

Một chứng chỉ hết hạn hoặc bị thu hồi ở hiện tại vẫn có thể cần được đánh giá trong một sự kiện quá khứ. Ví dụ, một tài liệu được ký vài tháng trước có thể cần xác minh xem chứng chỉ có hợp lệ tại thời điểm ký hay không.

Để đánh giá lịch sử, cần phân biệt:

- Thời điểm chữ ký hoặc giao dịch được tạo.
- Thời điểm đáng tin cậy được chứng minh bởi dấu thời gian hoặc hồ sơ độc lập.
- Khoảng hiệu lực của chứng chỉ.
- Thời điểm thu hồi được ghi nhận.
- Thời điểm khóa bị nghi ngờ hoặc được xác định đã mất an toàn, nếu có thông tin.
- Chính sách xác minh lịch sử của ứng dụng hoặc tổ chức.

Một dấu thời gian đáng tin cậy có thể giúp chứng minh chữ ký tồn tại tại một thời điểm nhất định, nhưng không tự giải quyết mọi vấn đề về khóa bị lộ hoặc chứng chỉ cấp sai. Nếu `invalidityDate` cho thấy khóa có thể đã bị xâm phạm trước thời điểm ký, ứng dụng phải đánh giá tác động theo chính sách và bằng chứng bổ sung.

Đối với chữ ký dài hạn, cần lưu đủ chứng chỉ, chuỗi CA, dữ liệu trạng thái và bằng chứng thời gian cần thiết để xác minh lại sau này. Không nên chỉ lưu chứng chỉ rồi kỳ vọng trạng thái hiện tại luôn đủ để đánh giá một chữ ký lịch sử.

## 11. Lý do thu hồi và mức độ ảnh hưởng

CRL có thể ghi lý do thu hồi, chẳng hạn khóa bị xâm phạm, chứng chỉ bị thay thế, chủ thể ngừng hoạt động hoặc quyền sử dụng kết thúc. Lý do giúp hệ thống và người điều tra hiểu bối cảnh, nhưng không thay thế quyết định chính sách.

Một số nhóm lý do thường gặp trong PKI:

- `keyCompromise`: khóa riêng bị xâm phạm.
- `cACompromise`: khóa của CA bị xâm phạm.
- `affiliationChanged`: quan hệ hoặc tổ chức liên kết của chủ thể thay đổi.
- `superseded`: chứng chỉ được thay thế bằng chứng chỉ khác.
- `cessationOfOperation`: hoạt động mà chứng chỉ đại diện đã chấm dứt.
- `privilegeWithdrawn`: quyền hoặc thẩm quyền gắn với chứng chỉ đã bị rút.
- `certificateHold`: trạng thái tạm giữ theo chính sách và quy tắc áp dụng.

Lý do thu hồi cần được chọn chính xác. Ví dụ, khóa CA bị xâm phạm có thể ảnh hưởng rộng hơn một khóa người dùng đơn lẻ. Chứng chỉ bị tạm giữ có thể có quy trình gỡ giữ hoặc chuyển sang thu hồi vĩnh viễn tùy chuẩn và chính sách; không nên mặc định mọi trạng thái tạm giữ đều có thể khôi phục.

## 12. Kiểm thử các trường hợp thời gian và trạng thái

Khi xây dựng hoặc đánh giá quy trình xác minh, cần kiểm tra ít nhất:

- Chứng chỉ chưa đến `notBefore`.
- Chứng chỉ đang trong thời hạn và chưa bị thu hồi.
- Chứng chỉ đã qua `notAfter`.
- Chứng chỉ còn hạn nhưng đã bị thu hồi.
- Chứng chỉ có `revocationDate` trước thời điểm xác minh.
- Chứng chỉ có `invalidityDate` sớm hơn thời điểm CA xử lý thu hồi.
- CRL còn mới, CRL đã quá `nextUpdate`, CRL sai chữ ký hoặc sai issuer.
- OCSP trả `good`, `revoked`, `unknown`, phản hồi hết hạn hoặc chữ ký responder không hợp lệ.
- Dữ liệu trạng thái mới chưa được cache cập nhật ở relying party.
- Không truy cập được điểm phân phối CRL hoặc responder OCSP.
- Chữ ký lịch sử có dấu thời gian trước hoặc sau mốc thu hồi.
- Đồng hồ hệ thống bị lệch hoặc không đồng bộ.

Kiểm thử cần xác nhận cả kết quả chấp nhận/từ chối lẫn lý do và dữ liệu thời gian được sử dụng. Không chỉ kiểm tra một phản hồi “revoked”; cần kiểm tra trường hợp dữ liệu cũ hoặc không xác định để đảm bảo hệ thống không diễn giải sai.

## 13. Checklist vận hành thu hồi và kiểm tra trạng thái

### Thời hạn và trạng thái

- [ ] Kiểm tra `notBefore` và `notAfter` theo thời điểm xác minh phù hợp.
- [ ] Không nhầm hết hạn với thu hồi.
- [ ] Có quy trình thu hồi khi khóa bị lộ hoặc chủ thể không còn được phép sử dụng.
- [ ] Lý do thu hồi và mốc thời gian được ghi nhận chính xác.

### CRL và OCSP

- [ ] Chữ ký CRL/OCSP và thẩm quyền của issuer/responder được xác minh.
- [ ] Kiểm tra `thisUpdate`, `nextUpdate`, `producedAt` và `revocationTime` khi áp dụng.
- [ ] Không coi dữ liệu trạng thái cũ là trạng thái hiện tại.
- [ ] Phân biệt `good`, `revoked` và `unknown`.
- [ ] Có chính sách khi CRL/OCSP không khả dụng hoặc dữ liệu không mới.

### Lịch sử và ứng cứu

- [ ] Có cơ chế đánh giá chữ ký lịch sử khi ứng dụng yêu cầu.
- [ ] Xem xét `invalidityDate` và bằng chứng về thời điểm sự cố.
- [ ] Có quy trình thay khóa, thu hồi, thông báo và xử lý bản sao khi lộ khóa.
- [ ] Nhật ký ghi thời điểm, lý do, người thực hiện và dữ liệu trạng thái đã dùng.
- [ ] Đồng hồ hệ thống được đồng bộ và có kiểm soát sai lệch thời gian.

## 14. Tình huống tự đánh giá

**Tình huống 1: Chứng chỉ còn hạn đến tháng sau nhưng khóa riêng bị lộ hôm nay.** Chứng chỉ có còn được chấp nhận không?

Không nên tiếp tục chấp nhận sau khi chứng chỉ đã bị thu hồi theo chính sách. Cần yêu cầu thu hồi, cập nhật dữ liệu trạng thái, thay khóa và đánh giá các phiên hoặc chữ ký có thể bị ảnh hưởng.

**Tình huống 2: Chứng chỉ hết hạn hôm nay nhưng không có bản ghi thu hồi.** Có thể kết luận chứng chỉ chưa từng bị thu hồi không?

Không. Hết hạn chỉ cho biết khoảng hiệu lực đã kết thúc. Muốn kết luận lịch sử thu hồi cần kiểm tra dữ liệu trạng thái và hồ sơ tương ứng trong khoảng thời gian cần đánh giá.

**Tình huống 3: CRL có `nextUpdate` đã qua nhưng chứng chỉ không xuất hiện trong danh sách.** Có thể kết luận chứng chỉ đang tốt không?

Không. CRL đã cũ không đủ để khẳng định trạng thái hiện tại. Cần lấy dữ liệu mới hoặc áp dụng chính sách khi không thể kiểm tra.

**Tình huống 4: OCSP trả `good`.** Điều đó có chứng minh chứng chỉ đúng tên máy chủ và dùng đúng EKU không?

Không. `good` chỉ là trạng thái thu hồi theo phản hồi. Bên xác minh vẫn phải kiểm tra danh tính, mục đích, đường dẫn, thời hạn và bằng chứng khóa.

**Tình huống 5: Khóa bị lộ lúc 09:00, CA xử lý thu hồi lúc 10:30.** Hai thời điểm có ý nghĩa giống nhau không?

Không. 09:00 là thời điểm sự cố được xác định trong ví dụ; 10:30 là thời điểm CA ghi nhận xử lý thu hồi. Dữ liệu trạng thái được công bố và được relying party cập nhật có thể còn muộn hơn.

## 15. Kết luận

Hết hạn là giới hạn thời gian được ghi trong chứng chỉ; thu hồi là quyết định trạng thái khiến chứng chỉ không còn được chấp nhận; thời điểm trạng thái có hiệu lực và thời điểm dữ liệu được công bố giúp xác định trạng thái phản ánh sự kiện nào và còn mới hay không. Ba khái niệm cần được đánh giá riêng nhưng kết hợp trong quy trình xác minh.

Bên relying party cần kiểm tra thời hạn, dữ liệu CRL/OCSP, chữ ký và thẩm quyền của nguồn trạng thái, độ mới của dữ liệu và chính sách khi không thể truy vấn. Khi xác minh lịch sử, cần xem xét thời điểm ký, thời điểm thu hồi, thời điểm sự cố và bằng chứng thời gian đáng tin cậy. Phân biệt đúng các mốc này giúp hệ thống tránh chấp nhận chứng chỉ đã bị thu hồi, tránh từ chối sai các bằng chứng lịch sử và hỗ trợ điều tra sự cố chính xác hơn.
