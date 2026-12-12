# Chi phí xác minh chuỗi, bộ nhớ đệm và tác động của nối lại phiên

Xác minh chứng chỉ số là một quy trình gồm nhiều bước: phân tích chứng chỉ, xây dựng đường dẫn đến trust anchor, kiểm tra chữ ký và ràng buộc CA, xác minh danh tính, đánh giá mục đích sử dụng và kiểm tra trạng thái thu hồi theo chính sách. Chi phí của quy trình phụ thuộc vào độ dài và cấu trúc chuỗi, số đường dẫn ứng viên, thuật toán mật mã, dữ liệu trạng thái cần lấy từ mạng và năng lực của bên xác minh.

Bộ nhớ đệm (cache) và nối lại phiên TLS (session resumption) có thể giảm độ trễ, CPU và số lần tải dữ liệu chứng chỉ. Tuy nhiên, chúng cũng có thể kéo dài thời gian một quyết định xác thực cũ tiếp tục được sử dụng sau khi chứng chỉ, trạng thái thu hồi, trust store hoặc chính sách đã thay đổi. Vì vậy, tối ưu hiệu năng cần giữ rõ ngữ cảnh của từng kết quả, giới hạn thời gian sử dụng và có cơ chế vô hiệu hóa khi niềm tin thay đổi.

Bài học này trình bày các nguyên tắc vận hành xác thực chứng chỉ tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Các bước tạo nên chi phí xác minh chuỗi

Khi nhận chứng chỉ, bên xác minh cần làm nhiều việc trước khi có thể chấp nhận danh tính. Các bước có thể gồm:

1. Phân tích cấu trúc chứng chỉ và các extension.
2. Tìm chứng chỉ issuer phù hợp cho leaf và từng CA trung gian.
3. Xây dựng một hoặc nhiều certification path có thể dẫn đến trust anchor.
4. Xác minh chữ ký của từng mắt xích và các ràng buộc CA.
5. Kiểm tra thời hạn, Key Usage, Extended Key Usage, Name Constraints và Certificate Policies.
6. So khớp danh tính tham chiếu, chẳng hạn hostname hoặc định danh máy khách, với trường phù hợp trong chứng chỉ.
7. Kiểm tra trạng thái thu hồi bằng CRL, OCSP hoặc nguồn được chính sách chấp nhận.
8. Ánh xạ định danh đã xác minh sang principal và đánh giá chính sách truy cập.

Không phải mọi kết nối đều cần truy vấn mạng hoặc thử nhiều đường dẫn. Một chuỗi đã có đủ intermediate trong bộ nhớ và có một đường dẫn rõ ràng có thể được xác minh nhanh hơn một chuỗi cần tải dữ liệu, thử alternate chain hoặc chờ responder trạng thái.

### 1.1. Các yếu tố làm tăng chi phí

| Yếu tố | Tác động có thể xảy ra |
| --- | --- |
| Chuỗi có nhiều tầng CA | Tăng số chứng chỉ cần phân tích, chữ ký cần xác minh và ràng buộc cần đánh giá. |
| Nhiều intermediate ứng viên | Tăng số lựa chọn issuer và số đường dẫn cần thử. |
| Cross-signing hoặc alternate chain | Có thể tạo nhiều đường dẫn khác nhau đến các trust anchor khác nhau. |
| Chứng chỉ hoặc extension lớn | Tăng chi phí truyền, cấp phát bộ nhớ và phân tích. |
| Tải intermediate qua AIA | Thêm truy vấn DNS/HTTP, độ trễ mạng và phụ thuộc bên ngoài. |
| Kiểm tra CRL/OCSP trực tuyến | Thêm truy vấn mạng, xác minh chữ ký phản hồi và kiểm tra độ mới. |
| Nhiều thuật toán hoặc cấu hình tương thích | Có thể tăng số nhánh lựa chọn và kiểm tra cần thực hiện. |
| Trust store lớn hoặc không được phân vùng | Tăng chi phí tìm kiếm, xây dựng đường dẫn và độ phức tạp chính sách. |
| Cache lạnh hoặc cache hết hạn | Buộc hệ thống tải và xác minh lại dữ liệu. |
| Registry và policy engine ở xa | Tăng độ trễ sau khi xác minh mật mã hoàn tất. |

### 1.2. CPU, bộ nhớ, mạng và độ trễ

Chi phí xác minh không chỉ là thời gian CPU. Một thao tác chữ ký có thể tốn CPU; một truy vấn OCSP có thể chủ yếu tốn thời gian chờ mạng; một chuỗi dài có thể làm tăng bộ nhớ; còn nhiều kết nối đồng thời có thể làm cạn socket hoặc hàng đợi.

Nên đo riêng:

- Thời gian phân tích và xây dựng đường dẫn.
- Thời gian xác minh chữ ký và ràng buộc.
- Thời gian kiểm tra trạng thái thu hồi.
- Thời gian tra cứu principal và chính sách.
- Số byte và số chứng chỉ được xử lý.
- Số đường dẫn ứng viên được thử.
- Mức dùng CPU, bộ nhớ và số yêu cầu đồng thời.

Phân tách chỉ số giúp xác định nút thắt. Nếu thời gian path building thấp nhưng OCSP chiếm phần lớn độ trễ, tăng CPU cho dịch vụ xác minh chuỗi sẽ không giải quyết đúng nguyên nhân.

## 2. Phân biệt xây dựng đường dẫn và xác minh đường dẫn

Hai hoạt động thường được gọi chung là xác minh chain nhưng có bản chất khác nhau:

- **Path building:** tìm tập chứng chỉ và thứ tự liên kết có thể nối chứng chỉ mục tiêu đến một trust anchor.
- **Path validation:** kiểm tra đường dẫn được chọn có đáp ứng quy tắc chữ ký, thời hạn, ràng buộc CA, mục đích, chính sách và các điều kiện khác hay không.

Một hệ thống có thể tìm được đường dẫn nhưng đường dẫn đó không hợp lệ. Ví dụ, issuer khớp về tên nhưng chữ ký không đúng, intermediate thiếu `CA:TRUE`, `pathLenConstraint` bị vi phạm hoặc trust anchor không được chấp nhận.

Chi phí path building có thể tăng khi có nhiều intermediate cùng tên, nhiều chứng chỉ cross-signed hoặc nguồn chứng chỉ chưa được nạp. Chi phí path validation phụ thuộc số mắt xích và các kiểm tra áp dụng trên từng chứng chỉ. Khi đo hiệu năng, cần phân biệt thời gian tìm đường dẫn với thời gian kiểm tra đường dẫn.

### 2.1. Vì sao chuỗi ngắn và rõ thường có lợi?

Một đường dẫn được thiết kế tốt thường có số intermediate cần thiết vừa đủ, không chứa chứng chỉ trùng lặp hoặc CA không liên quan. Điều này giảm số lựa chọn và tránh tải dữ liệu thừa.

Không nên rút ngắn chuỗi bằng cách bỏ một intermediate bắt buộc hoặc chấp nhận leaf không có đường dẫn đến trust anchor. Tối ưu đúng là loại bỏ chứng chỉ không cần thiết, phân phối intermediate chính xác và quản lý trust store có cấu trúc.

### 2.2. Trust store ảnh hưởng đến đường dẫn

Trust store quyết định các điểm neo mà bên xác minh có thể chấp nhận. Một trust store quá rộng có thể làm tăng số đường dẫn ứng viên và mở rộng miền tin cậy ngoài nhu cầu. Một trust store thiếu CA cần thiết có thể khiến đường dẫn hợp lệ không được chấp nhận.

Nên phân vùng trust store theo ứng dụng, loại danh tính, tenant hoặc môi trường khi cần. Mọi thay đổi trust anchor cần được quản trị và kiểm thử vì nó có thể làm thay đổi cả kết quả xác minh lẫn cache path.

## 3. Các loại cache trong xác thực chứng chỉ

Không có một cache duy nhất cho toàn bộ quá trình. Mỗi loại dữ liệu có vòng đời, khóa nhận diện và yêu cầu tin cậy riêng.

| Loại cache | Nội dung được lưu | Lợi ích | Điều kiện quan trọng |
| --- | --- | --- | --- |
| Certificate cache | Chứng chỉ công khai đã nhận hoặc tải. | Tránh tải lại cùng chứng chỉ trung gian. | Nhận diện bằng fingerprint; chứng chỉ vẫn phải được xác minh theo ngữ cảnh. |
| Path cache | Đường dẫn đã xây dựng hoặc kết quả xác minh. | Giảm việc tìm và kiểm tra lặp lại. | Phải gắn với trust store, chính sách, mục đích và thời điểm phù hợp. |
| CRL cache | CRL đã tải và xác minh. | Tránh tải CRL cho mọi kết nối. | Kiểm tra chữ ký, issuer, thời hạn và số hiệu CRL theo chính sách. |
| OCSP cache | Phản hồi trạng thái đã xác minh. | Giảm số truy vấn trực tuyến. | Gắn với đúng CertID, responder và khoảng thời gian hiệu lực. |
| AIA/intermediate cache | Chứng chỉ CA trung gian lấy từ nguồn được quản lý. | Giảm truy vấn tải intermediate. | Nguồn tải không tạo ra niềm tin; phải xác minh chứng chỉ trước khi dùng. |
| Session cache/ticket | Trạng thái hoặc bí mật nối lại phiên TLS. | Giảm chi phí bắt tay đầy đủ. | Phải bảo vệ ticket/session state và giới hạn thời gian, phạm vi sử dụng. |
| Identity/policy cache | Kết quả ánh xạ principal hoặc quyết định chính sách. | Giảm truy vấn registry và policy engine. | Cần phiên bản, phạm vi tenant và cơ chế vô hiệu hóa khi quyền thay đổi. |

Cache chỉ là cơ chế lưu trữ tạm thời để tăng hiệu năng. Việc một chứng chỉ đã có trong cache không có nghĩa nó là trust anchor; việc một kết quả cũ từng hợp lệ cũng không chứng minh nó vẫn hợp lệ ở thời điểm hiện tại.

## 4. Cache chứng chỉ trung gian an toàn

Certificate cache có thể lưu chứng chỉ công khai đã nhận từ peer, tải qua AIA hoặc phân phối qua kênh quản trị. Cache giúp tránh tải lại cùng một intermediate khi nhiều kết nối sử dụng chung PKI.

### 4.1. Khóa nhận diện cache

Nên nhận diện chứng chỉ bằng fingerprint mật mã của toàn bộ chứng chỉ hoặc một định danh duy nhất tương đương. Không nên chỉ dùng Subject hoặc tên CA vì nhiều chứng chỉ có thể cùng Subject nhưng khác khóa, serial, thời hạn hoặc issuer.

Authority Key Identifier (AKI) và Subject Key Identifier (SKI) có thể hỗ trợ tìm ứng viên issuer, nhưng không thay thế việc xác minh chữ ký. Một chứng chỉ được tìm thấy trong cache vẫn phải được kiểm tra theo đường dẫn và chính sách hiện hành.

### 4.2. Cache không đồng nghĩa với trust

Phân biệt ba trạng thái:

1. Chứng chỉ đã được tải hoặc nhận.
2. Chứng chỉ đã được xác minh về cấu trúc và chữ ký trong một đường dẫn cụ thể.
3. CA hoặc trust anchor được tổ chức chấp nhận trong một miền tin cậy.

Không được nâng một chứng chỉ trung gian từ trạng thái “đã tải” thành “được tin cậy” chỉ vì nó nằm trong cache. Trust anchor phải được quản lý qua quy trình riêng.

### 4.3. Giới hạn dung lượng và thời gian

Certificate cache cần có giới hạn dung lượng, TTL, chính sách loại bỏ và chống tạo quá nhiều khóa cache duy nhất. Có thể đặt thời hạn không vượt quá thời hạn chứng chỉ hoặc thời gian chính sách cho phép. Khi chứng chỉ bị thay thế hoặc CA bị thu hồi khỏi trust domain, các mục liên quan cần được loại bỏ hoặc đánh giá lại.

Không nên giữ cache vô thời hạn. Dữ liệu đã hết hạn, không còn cần thiết hoặc đến từ nguồn không còn được chấp nhận phải được loại bỏ theo chính sách.

## 5. Cache đường dẫn và kết quả xác minh

Cache path có thể lưu đường dẫn đã xây dựng để tránh tìm lại các intermediate. Cache kết quả xác minh còn mạnh hơn: nó có thể lưu rằng một chứng chỉ đã đạt các kiểm tra trong một ngữ cảnh nhất định.

Kết quả xác minh không phải thuộc tính bất biến của chứng chỉ. Nó phụ thuộc vào:

- Thời điểm xác minh.
- Trust anchor và phiên bản trust store.
- Chính sách CA và thuật toán được chấp nhận.
- Mục đích sử dụng, chẳng hạn `serverAuth` hoặc `clientAuth`.
- Danh tính tham chiếu cần so khớp, như hostname hoặc định danh client.
- Trạng thái thu hồi và thời điểm dữ liệu trạng thái được cập nhật.
- Các ràng buộc tổ chức, tenant, môi trường và namespace.

### 5.1. Khóa cache phải giữ đủ ngữ cảnh

Nếu chỉ dùng fingerprint leaf làm khóa cho kết quả “valid”, hệ thống có thể tái sử dụng kết quả sai ngữ cảnh. Ví dụ, cùng một chứng chỉ có thể hợp lệ cho mục đích client authentication nhưng không hợp lệ cho server authentication; một chứng chỉ có thể được tin trong môi trường thử nghiệm nhưng không được tin trong production.

Khóa hoặc metadata của cache cần gắn với leaf fingerprint và các yếu tố ngữ cảnh liên quan: trust domain, trust store version, validation policy, intended purpose, reference identity và trạng thái thu hồi. Không phải mọi hệ thống cần đưa tất cả trường vào một chuỗi khóa, nhưng phải bảo đảm không tái sử dụng kết quả giữa các ngữ cảnh không tương thích.

### 5.2. Thời hạn cache kết quả

TTL cần bị giới hạn bởi điều kiện sớm nhất có thể làm kết quả mất hiệu lực, chẳng hạn:

- Chứng chỉ leaf hoặc intermediate hết hạn.
- CRL hoặc OCSP response hết thời hạn sử dụng.
- Chính sách yêu cầu kiểm tra lại trạng thái sau một khoảng thời gian ngắn hơn.
- Trust store hoặc policy version thay đổi.
- Principal bị vô hiệu hóa hoặc quan hệ ánh xạ bị thu hồi.

Nếu không có cơ chế phát hiện thay đổi chính sách, TTL ngắn hơn có thể giảm cửa sổ rủi ro nhưng không thay thế cơ chế invalidation cho sự kiện khẩn cấp.

## 6. Cache CRL và OCSP

Trạng thái thu hồi là dữ liệu có tính thời gian. Cache giúp giảm tải CA và responder, nhưng chỉ an toàn khi dữ liệu đã được xác minh và còn mới.

### 6.1. CRL cache

CRL cần được kiểm tra chữ ký, issuer, thời hạn và các thuộc tính liên quan trước khi sử dụng. Hệ thống cần theo dõi `thisUpdate`, `nextUpdate` và số hiệu CRL theo chính sách. Nếu dùng delta CRL, phải ghép với base CRL phù hợp và xác minh đúng ngữ cảnh.

Không nên tiếp tục dùng CRL đã quá `nextUpdate` như thể nó còn mới. Nếu không thể tải CRL mới, hệ thống phải áp dụng chính sách khi nguồn trạng thái không khả dụng, thay vì âm thầm coi chứng chỉ là chưa bị thu hồi.

### 6.2. OCSP cache

OCSP response phải được xác minh trước khi cache:

- `CertID` khớp đúng issuer và serial của chứng chỉ mục tiêu.
- Responder là issuer hoặc responder được issuer ủy quyền hợp lệ.
- Chữ ký phản hồi hợp lệ.
- `thisUpdate`, `nextUpdate` nếu có và `producedAt` phù hợp chính sách freshness.
- Nonce được kiểm tra khi yêu cầu và chính sách yêu cầu ràng buộc phản hồi với request.

Cache key cần phân biệt đúng chứng chỉ, ít nhất dựa trên thông tin CertID đầy đủ và ngữ cảnh issuer/hash algorithm. Không dùng serial đơn lẻ vì các CA khác nhau có thể phát hành cùng số sê-ri.

### 6.3. Cache trạng thái revoked, good và unknown

Các trạng thái không có cùng ý nghĩa:

| Trạng thái | Cách cache và diễn giải |
| --- | --- |
| `good` | Chỉ dùng trong phạm vi và khoảng thời gian mà phản hồi đã xác minh hỗ trợ; không biến thành trạng thái tốt vô thời hạn. |
| `revoked` | Ghi nhận rõ trạng thái và nguồn; áp dụng chính sách từ chối. Cập nhật theo dữ liệu trạng thái mới và quy tắc của CA. |
| `unknown` | Không diễn giải thành `good`; xử lý theo chính sách, thường cần nguồn thay thế hoặc từ chối. |
| Timeout/lỗi responder | Đây là lỗi lấy dữ liệu, không phải trạng thái chứng chỉ. Áp dụng hard-fail/soft-fail đã được phê duyệt. |

Cache lỗi hoặc `unknown` có thể giúp tránh gọi responder liên tục trong thời gian ngắn, nhưng TTL phải được giới hạn và không được làm mất cơ hội thử lại khi dịch vụ phục hồi. Cache `good` cần bị ràng buộc chặt với freshness; cache `revoked` cần được xử lý nhất quán để không vô tình chấp nhận lại chứng chỉ trong thời gian dữ liệu khác nhau giữa các node.

## 7. Cache DNS, AIA và dữ liệu phụ thuộc

Việc xây dựng đường dẫn có thể phụ thuộc vào DNS hoặc tải chứng chỉ qua AIA. Cache DNS và cache intermediate giúp giảm số truy vấn nhưng có rủi ro khi dữ liệu thay đổi hoặc nguồn bị kiểm soát sai.

Các nguyên tắc:

- Tôn trọng TTL và chính sách cache của nguồn dữ liệu.
- Giới hạn nguồn AIA được phép truy cập.
- Đặt timeout, giới hạn kích thước và số lần chuyển hướng khi tải dữ liệu.
- Xác minh chứng chỉ nhận được trước khi dùng làm intermediate.
- Không cho dữ liệu từ một tenant hoặc miền tin cậy làm nguồn cho tenant khác nếu chưa có chính sách chia sẻ.
- Xóa hoặc làm mới cache khi CA, endpoint hoặc cấu hình tin cậy thay đổi.

Không nên để một chứng chỉ chưa tin cậy tự do điều khiển việc truy cập các địa chỉ nội bộ tùy ý. Ngoài nguy cơ làm cạn tài nguyên, điều này có thể tạo đường truy cập mạng ngoài ý muốn từ thành phần xác minh.

## 8. Session resumption là gì?

Session resumption cho phép hai bên tái sử dụng ngữ cảnh bí mật đã thiết lập trước đó để giảm chi phí bắt tay mới. Thay vì thực hiện lại toàn bộ trao đổi và gửi đầy đủ chuỗi chứng chỉ trong mọi kết nối, các bên có thể chứng minh quyền sử dụng trạng thái phiên hoặc PSK đã được tạo từ phiên trước.

Lợi ích có thể gồm:

- Giảm số thông điệp và độ trễ bắt tay.
- Giảm phép toán mật mã và xử lý chứng chỉ.
- Giảm băng thông truyền chuỗi chứng chỉ.
- Giảm tải cho CA, CRL/OCSP và các thành phần phụ thuộc nếu không cần kiểm tra lại trong lần nối lại.
- Tăng hiệu năng khi client tạo nhiều kết nối đến cùng dịch vụ.

Lợi ích này đi kèm một đánh đổi: danh tính và trạng thái xác thực của phiên trước có thể tiếp tục được dùng trong phiên nối lại. Nếu chứng chỉ bị thu hồi, principal bị khóa hoặc trust policy thay đổi sau phiên ban đầu, session resumption có thể kéo dài cửa sổ mà trạng thái cũ còn được chấp nhận nếu hệ thống không có cơ chế giới hạn hoặc vô hiệu hóa phù hợp.

## 9. Nối lại phiên trong TLS 1.2

TLS 1.2 hỗ trợ nối lại phiên bằng session ID hoặc session ticket, tùy cấu hình và triển khai.

### 9.1. Session ID

Trong mô hình session ID, client gửi định danh phiên đã được thiết lập trước đó. Server tìm trạng thái phiên tương ứng trong cache phía server. Nếu trạng thái còn hợp lệ và chính sách cho phép, hai bên thực hiện abbreviated handshake để dẫn xuất khóa mới từ trạng thái phiên đã lưu.

Nếu server không tìm thấy hoặc không chấp nhận trạng thái, hai bên có thể thực hiện full handshake. Session ID không phải chứng chỉ và không tự tạo ra trust anchor; nó tham chiếu đến ngữ cảnh phiên đã xác thực trước đó.

### 9.2. Session ticket

Với session ticket, server đóng gói trạng thái phiên trong ticket được bảo vệ bằng khóa ticket của server. Client lưu ticket và gửi lại khi muốn nối lại. Server giải mã hoặc xác minh ticket theo cơ chế của triển khai để khôi phục trạng thái.

Ticket giúp giảm nhu cầu lưu session state tập trung, nhưng khóa bảo vệ ticket trở thành tài sản nhạy cảm. Nếu khóa bị lộ, đối thủ có thể có khả năng giả mạo hoặc khôi phục trạng thái phiên tùy thiết kế. Khóa ticket cần được bảo vệ, xoay vòng và giới hạn phạm vi sử dụng.

### 9.3. Tác động đến xác minh chứng chỉ

Trong abbreviated handshake, server thường không gửi lại toàn bộ chuỗi chứng chỉ. Client dựa trên trạng thái xác thực của phiên ban đầu. Nếu phiên ban đầu xác minh chứng chỉ máy chủ thành công, lần nối lại kế thừa ngữ cảnh đó theo quy tắc TLS 1.2.

Nếu phiên ban đầu có xác thực client bằng chứng chỉ, server cũng có thể dựa trên trạng thái xác thực client đã lưu. Do đó, một lần nối lại không nhất thiết thực hiện lại đầy đủ xác minh chứng chỉ client. Chính sách phải xác định thời gian tối đa được phép dựa trên lần xác thực ban đầu và khi nào cần full handshake hoặc kiểm tra lại quyền.

## 10. Nối lại phiên trong TLS 1.3

TLS 1.3 sử dụng PSK resumption. Sau một phiên đầy đủ, server có thể phát hành NewSessionTicket. Ticket cung cấp định danh PSK và thông tin cần thiết để client chứng minh khả năng nối lại phiên.

Trong lần kết nối tiếp theo, client có thể gửi PSK identity và binder trong ClientHello. Nếu server chấp nhận PSK, hai bên thực hiện bắt tay nối lại dựa trên bí mật đó. Phiên vẫn có các bước bắt tay và Finished để xác nhận transcript cùng bí mật mới, nhưng server thường không cần gửi lại chứng chỉ trong một PSK handshake thông thường.

### 10.1. Danh tính được kế thừa từ phiên gốc

PSK resumption được liên kết với phiên đã cấp ticket. Nếu phiên gốc xác thực server bằng chứng chỉ, client thường dựa trên danh tính server đã xác minh trong ngữ cảnh ticket. Nếu phiên gốc có xác thực client, server có thể gắn ngữ cảnh principal đã xác minh với ticket theo chính sách và triển khai.

Không nên xem PSK ticket là chứng chỉ mới hoặc bằng chứng rằng chứng chỉ gốc vẫn còn hiệu lực. Ticket là cơ chế nối lại dựa trên trạng thái/bí mật phiên; thời điểm xác thực chứng chỉ gốc có thể đã cách xa thời điểm kết nối hiện tại.

### 10.2. Xác thực client trong lần nối lại

Việc một phiên TLS 1.3 được nối lại không tự động bảo đảm rằng client vừa trình chứng chỉ mới trong lần kết nối đó. Nếu ứng dụng yêu cầu xác thực client mới, cần cấu hình quy trình bắt tay để yêu cầu và xác minh chứng chỉ trong phiên nối lại khi giao thức và triển khai hỗ trợ, hoặc buộc thực hiện full handshake theo chính sách.

Không nên gắn principal chỉ từ một PSK identity không có liên kết tin cậy với phiên gốc. Server cần bảo đảm ticket được cấp cho đúng ngữ cảnh xác thực, còn hiệu lực và chưa bị vô hiệu hóa.

## 11. Đánh đổi bảo mật khi dùng session resumption

Session resumption giảm chi phí nhưng có thể kéo dài hiệu lực của một quyết định xác thực cũ. Các tình huống cần xem xét:

- Chứng chỉ bị thu hồi sau khi full handshake hoàn tất.
- Chứng chỉ hết hạn trong khi ticket vẫn còn hiệu lực.
- Principal bị khóa hoặc bị xóa khỏi registry.
- Người dùng rời tổ chức hoặc thiết bị bị báo mất.
- CA hoặc trust anchor bị loại khỏi miền tin cậy.
- Chính sách thuật toán hoặc mục đích sử dụng thay đổi.
- Quyền truy cập của tenant hoặc workload bị thu hẹp.
- Khóa riêng của client hoặc server bị nghi ngờ đã lộ.

Nếu ticket vẫn được chấp nhận mà không kiểm tra lại các thay đổi liên quan, kết nối mới có thể tiếp tục được xác thực dựa trên trạng thái cũ. Vì vậy, thời hạn ticket cần được chọn theo mức rủi ro và tốc độ thay đổi danh tính/chính sách.

### 11.1. Thời gian sống của ticket và tuổi xác thực

Nên phân biệt:

- Thời gian sống của ticket hoặc session state.
- Thời điểm chứng chỉ được xác minh đầy đủ gần nhất.
- Tuổi của trạng thái thu hồi được dùng trong lần xác minh đó.
- Thời điểm principal và quyền được kiểm tra gần nhất.

Một ticket còn thời hạn không có nghĩa mọi thông tin xác thực liên quan đều còn mới. Có thể đặt giới hạn tuổi xác thực tối đa, buộc full handshake hoặc kiểm tra lại danh tính/quyền sau một khoảng thời gian, đặc biệt với thao tác nhạy cảm.

### 11.2. Vô hiệu hóa session state và ticket

Khi có sự cố, hệ thống cần khả năng chấm dứt hoặc làm mất hiệu lực các phiên nối lại liên quan. Cách thực hiện tùy kiến trúc:

- Xóa trạng thái trong server-side session cache.
- Thu hồi hoặc đánh dấu ticket/PSK identity không còn được chấp nhận.
- Xoay khóa mã hóa/xác thực ticket để vô hiệu hóa một nhóm ticket khi cần.
- Giới hạn ticket lifetime và không phát ticket mới cho principal bị khóa.
- Gắn ticket với generation/version của chính sách hoặc trust domain để có thể từ chối ticket cũ sau thay đổi.
- Đóng các kết nối đang hoạt động nếu chính sách ứng phó yêu cầu.

Xoay khóa ticket có thể làm mất hiệu lực nhiều phiên hợp lệ cùng lúc, gây tăng full handshake và tải đột biến. Cần có kế hoạch xoay vòng, phân vùng khóa và khả năng mở rộng để tránh tự tạo sự cố quá tải khi ứng phó.

## 12. Bảo vệ khóa ticket và phân vùng phiên

Khóa ticket có thể cho phép server khôi phục trạng thái phiên được bảo vệ. Khóa này cần được quản lý như vật liệu mật mã nhạy cảm:

- Lưu trong vùng bảo vệ có kiểm soát truy cập.
- Chỉ các thành phần server cần thiết mới được phép sử dụng.
- Xoay khóa định kỳ và khi có nghi ngờ bị lộ.
- Hạn chế chia sẻ khóa giữa môi trường hoặc tenant không liên quan.
- Có giai đoạn chuyển tiếp khóa cũ/mới được giới hạn để tránh gián đoạn.
- Không ghi khóa ticket hoặc session secret vào log.

Trong cụm nhiều máy chủ, ticket có thể được chấp nhận bởi nhiều node. Nếu chia sẻ khóa, cần giới hạn phạm vi theo dịch vụ, môi trường và miền tin cậy. Nếu không chia sẻ khóa, một ticket có thể chỉ nối lại được trên node đã phát hành; hệ thống cần chấp nhận full handshake khi client đến node khác.

Ticket và session state nên được liên kết với các thuộc tính như dịch vụ, SNI, ALPN, tenant, chính sách xác thực và trạng thái client authentication. Không tái sử dụng một ticket ở ngữ cảnh khác chỉ vì hai dịch vụ cùng dùng một cụm hạ tầng.

## 13. TLS 1.3 0-RTT và rủi ro phát lại

TLS 1.3 có thể cho phép client gửi early data trong lần nối lại PSK trước khi bắt tay hoàn tất. Điều này giảm độ trễ cho dữ liệu ứng dụng, nhưng tạo rủi ro replay: một đối thủ có thể phát lại early data trong một số điều kiện nếu hệ thống không có cơ chế chống replay phù hợp.

Early data không nên được xem là bằng chứng rằng một lần xác thực chứng chỉ mới đã hoàn tất. Dữ liệu gửi trước khi handshake hoàn tất không thể dựa vào kết quả xác minh client certificate mới của chính phiên đó. Nếu ứng dụng cần danh tính client hiện tại, quyền mới hoặc trạng thái chứng chỉ mới, cần chờ bắt tay hoàn tất và thực hiện các kiểm tra tương ứng.

Các nguyên tắc:

- Chỉ cho phép 0-RTT với thao tác an toàn khi bị phát lại hoặc có cơ chế chống replay phù hợp.
- Không dùng early data cho thao tác không idempotent hoặc gây thay đổi trạng thái nhạy cảm nếu chưa có bảo vệ thích hợp.
- Không dùng early data làm bằng chứng cho xác thực client certificate mới.
- Giới hạn phạm vi, tuổi ticket và điều kiện chấp nhận early data.
- Theo dõi việc chấp nhận/từ chối early data và các dấu hiệu replay.

Session resumption và 0-RTT là hai khái niệm liên quan nhưng không đồng nhất. Có thể nối lại phiên mà không chấp nhận early data; chính sách 0-RTT cần được đánh giá riêng.

## 14. Cache invalidation khi niềm tin thay đổi

Cache hữu ích khi dữ liệu ổn định. Nhưng PKI có những sự kiện cần làm kết quả cũ mất hiệu lực nhanh chóng:

- Chứng chỉ hoặc khóa bị thu hồi.
- CA trung gian hoặc root bị loại khỏi trust store.
- Phát hiện CA hoặc khóa ký bị xâm phạm.
- Chính sách thuật toán thay đổi.
- Principal hoặc thiết bị bị vô hiệu hóa.
- Quan hệ ánh xạ tenant, environment hoặc namespace thay đổi.
- Thay đổi yêu cầu EKU, SAN hoặc policy OID.
- Responder OCSP/CRL phát hành dữ liệu mới.

### 14.1. Cơ chế vô hiệu hóa

Có thể dùng kết hợp:

1. TTL ngắn theo rủi ro.
2. Phiên bản trust store hoặc policy generation trong cache metadata.
3. Sự kiện invalidation phát đến các node khi có thay đổi CA, principal hoặc trạng thái.
4. Danh sách từ chối khẩn cấp cho chứng chỉ, principal hoặc ticket bị ảnh hưởng.
5. Xoay khóa ticket khi cần vô hiệu hóa diện rộng.
6. Buộc full handshake hoặc xác minh lại khi phiên bản ngữ cảnh không còn phù hợp.

Sự kiện invalidation có thể bị mất hoặc đến trễ trong hệ thống phân tán. TTL và kiểm tra phiên bản vẫn cần làm lớp bảo vệ bổ sung. Với thay đổi nghiêm trọng như khóa CA bị lộ, không nên chỉ chờ cache hết hạn tự nhiên.

### 14.2. Phạm vi invalidation

Không phải thay đổi nào cũng cần xóa toàn bộ cache. Nếu một chứng chỉ leaf bị thu hồi, có thể vô hiệu hóa các mục gắn với leaf đó và session state liên quan. Nếu trust anchor bị loại bỏ, mọi path cache dựa trên trust anchor đó cần được đánh giá hoặc xóa. Nếu chỉ một tenant thay đổi quyền, không nhất thiết phải xóa cache của mọi tenant.

Thiết kế invalidation theo phạm vi giúp giảm tải full handshake đột biến và tránh ảnh hưởng các kết nối không liên quan.

## 15. Chính sách hard-fail, soft-fail và cache cũ

Khi không thể cập nhật dữ liệu trạng thái hoặc không thể liên hệ dịch vụ phụ thuộc, hệ thống phải áp dụng chính sách rõ ràng.

- **Hard-fail:** từ chối xác thực nếu không thể có bằng chứng trạng thái cần thiết.
- **Soft-fail:** cho phép tiếp tục trong điều kiện giới hạn khi nguồn trạng thái không khả dụng, theo đánh giá rủi ro đã phê duyệt.

Soft-fail không có nghĩa là bỏ qua mọi lỗi. Cần phân biệt:

| Tình huống | Xử lý cần thiết |
| --- | --- |
| OCSP timeout hoặc responder không truy cập được | Áp dụng hard-fail/soft-fail theo chính sách và loại chứng chỉ. |
| OCSP response sai chữ ký | Từ chối phản hồi; không coi là `good`. |
| CertID không khớp | Từ chối phản hồi vì không chứng minh trạng thái của chứng chỉ mục tiêu. |
| Response quá hạn | Không sử dụng như bằng chứng trạng thái còn mới. |
| Cache `good` đã hết TTL | Làm mới hoặc áp dụng chính sách khi không thể làm mới. |
| Chứng chỉ bị thu hồi đã xác minh | Từ chối theo chính sách, không dùng cache phiên cũ để vượt qua. |
| Session ticket đã hết hạn hoặc bị vô hiệu hóa | Từ chối nối lại và yêu cầu full handshake nếu phù hợp. |

Một session ticket không được dùng để biến lỗi trạng thái hiện tại thành kết quả `good`. Nếu chính sách yêu cầu kiểm tra lại thu hồi ở mỗi lần kết nối hoặc trước một hành động nhạy cảm, resumption phải phối hợp với chính sách đó.

## 16. Thiết kế một ngân sách hiệu năng an toàn

Tối ưu hiệu năng nên bắt đầu từ số liệu đo, không phải bằng cách tắt một kiểm tra bảo mật. Một ngân sách có thể xác định giới hạn cho từng giai đoạn:

| Giai đoạn | Ngân sách cần quản lý | Cách tối ưu an toàn |
| --- | --- | --- |
| Nhận và phân tích chứng chỉ | Kích thước dữ liệu, số chứng chỉ, bộ nhớ. | Giới hạn kích thước và số lượng; dùng parser được duy trì. |
| Path building | Số ứng viên, độ sâu, thời gian và số nhánh. | Cung cấp intermediate đúng; loại bỏ chứng chỉ dư thừa; giới hạn đường dẫn. |
| Path validation | Số phép xác minh, policy và extension. | Dùng thư viện chuẩn; cache có ngữ cảnh; profile nhất quán. |
| Revocation | Số truy vấn, độ trễ và freshness. | Cache CRL/OCSP đã xác minh; quota và timeout. |
| Identity mapping | Truy vấn registry và tenant. | Cache có version và namespace; invalidation khi dữ liệu thay đổi. |
| Session resumption | Tỷ lệ nối lại, tuổi xác thực và ticket state. | Giới hạn lifetime; bảo vệ ticket; yêu cầu xác minh mới khi cần. |

Không nên đặt một timeout tổng quá lớn rồi để từng phụ thuộc chờ hết thời gian của riêng nó. Tổng ngân sách phải bảo đảm một yêu cầu không giữ tài nguyên vô hạn qua nhiều bước nối tiếp.

## 17. Đo lường và kiểm thử hiệu năng

Các chỉ số nên được thu thập theo loại kết nối, phiên bản TLS, loại chứng chỉ và môi trường:

- Thời gian path building và path validation ở p50, p95, p99.
- Tỷ lệ cache hit/miss cho intermediate, path, CRL, OCSP và session resumption.
- Số chứng chỉ, độ sâu và số đường dẫn ứng viên trung bình/tối đa.
- Tỷ lệ truy vấn AIA/OCSP/CRL, timeout và độ trễ responder.
- Tỷ lệ full handshake so với resumed handshake.
- Tuổi trung bình của chứng chỉ/trạng thái tại thời điểm sử dụng.
- Tỷ lệ ticket hết hạn, bị từ chối hoặc bị vô hiệu hóa.
- CPU, bộ nhớ, số kết nối và độ dài hàng đợi khi tải cao.

### 17.1. Kiểm thử cache lạnh và cache ấm

Kiểm thử cache lạnh đo chi phí khi chưa có intermediate, path hoặc trạng thái trong cache. Kiểm thử cache ấm đo hiệu năng sau khi dữ liệu cần thiết đã được tải và xác minh. Cả hai đều cần thiết: chỉ đo cache ấm có thể che giấu sự cố khi khởi động đồng loạt hoặc sau khi xóa cache.

Nên kiểm thử thêm khi:

- Intermediate thay đổi hoặc CA được cross-sign.
- OCSP responder chậm hoặc không khả dụng.
- CRL mới được phát hành.
- Trust store và policy version thay đổi.
- Ticket key được xoay.
- Chứng chỉ hoặc principal bị thu hồi trong lúc có phiên đang hoạt động.
- Client kết nối đến node khác trong cụm.

### 17.2. Kiểm thử bảo mật song song với hiệu năng

Một tối ưu chỉ được chấp nhận nếu vẫn từ chối đúng các trường hợp không hợp lệ. Cần kiểm thử chứng chỉ sai tên, sai EKU, thiếu intermediate, CA không được tin, trạng thái thu hồi, ticket cũ và principal đã bị khóa. Tỷ lệ handshake thành công tăng không phải là cải thiện nếu hệ thống bắt đầu chấp nhận peer không hợp lệ.

## 18. Ví dụ: giảm độ trễ mà vẫn giữ xác minh

Một dịch vụ nhận nhiều kết nối mTLS. Ban đầu, mỗi kết nối đều tải intermediate qua AIA và truy vấn OCSP. Path building và truy vấn trạng thái tạo phần lớn độ trễ. Dịch vụ muốn giảm chi phí mà không bỏ xác minh.

Thiết kế điều chỉnh:

1. Phân phối trước intermediate đúng qua kênh quản trị và xác minh trước khi đưa vào cache.
2. Giới hạn chuỗi gửi ở leaf và các intermediate cần thiết.
3. Cache chứng chỉ theo fingerprint và cache path theo trust store/policy context.
4. Cache OCSP response đã xác minh theo CertID đầy đủ, với TTL không vượt freshness.
5. Gộp truy vấn trạng thái đồng thời cho cùng chứng chỉ khi phù hợp.
6. Dùng session resumption với ticket lifetime ngắn phù hợp mức rủi ro.
7. Gắn session context với principal, tenant, trust generation và chính sách client authentication.
8. Khi chứng chỉ bị thu hồi hoặc principal bị khóa, vô hiệu hóa session/ticket liên quan và buộc xác minh mới.
9. Theo dõi tỷ lệ full/resumed handshake, cache hit, trạng thái cũ và thời gian xác minh.

Kết quả kỳ vọng là giảm truy vấn lặp và chi phí bắt tay cho kết nối bình thường, trong khi vẫn có đường xử lý nhanh để thu hồi niềm tin khi có sự cố.

## 19. Những lỗi tối ưu thường gặp

| Lỗi | Rủi ro | Cách kiểm soát |
| --- | --- | --- |
| Cache kết quả `valid` chỉ theo leaf fingerprint | Tái sử dụng kết quả sai hostname, EKU, tenant hoặc trust store. | Gắn cache với đầy đủ ngữ cảnh xác minh. |
| Coi intermediate trong cache là CA đáng tin | Chứng chỉ tải được có thể chưa được phép làm trust anchor. | Tách certificate cache khỏi trust store. |
| Cache OCSP theo serial đơn lẻ | Nhầm chứng chỉ từ issuer khác. | Dùng CertID và issuer context đầy đủ. |
| Dùng `good` sau khi response hết hạn | Chấp nhận trạng thái cũ. | Tôn trọng freshness và TTL của phản hồi. |
| Cache timeout thành `good` | Biến lỗi mạng thành bằng chứng không thu hồi. | Phân biệt timeout, unknown và good. |
| Session ticket tồn tại quá lâu | Duy trì xác thực cũ sau khi chứng chỉ hoặc principal thay đổi. | Giới hạn tuổi ticket và hỗ trợ invalidation. |
| Dùng chung ticket key quá rộng | Mở rộng khả năng nối lại qua tenant/môi trường không liên quan. | Phân vùng khóa và phạm vi ticket. |
| Không xoay ticket key khi bị lộ | Ticket cũ có thể tiếp tục được chấp nhận. | Có quy trình xoay và vô hiệu hóa khẩn cấp. |
| Coi 0-RTT là xác thực client mới | Xử lý dữ liệu trước khi xác thực mới hoàn tất. | Chờ handshake và xác minh danh tính cần thiết. |
| Chỉ đo hiệu năng cache ấm | Bỏ qua chi phí khởi động và cache miss. | Đo cả cold cache, warm cache và tình huống lỗi. |
| Tắt kiểm tra thu hồi để giảm độ trễ | Chấp nhận chứng chỉ đã bị thu hồi. | Tối ưu cache, gộp truy vấn và hạ tầng responder. |

## 20. Danh sách kiểm tra vận hành

Trước khi tối ưu xác minh chứng chỉ và session resumption, hãy xác nhận:

1. Đã đo riêng chi phí path building, path validation, revocation, identity mapping và policy evaluation.
2. Có giới hạn cho độ sâu, kích thước và số đường dẫn ứng viên.
3. Certificate cache nhận diện chứng chỉ bằng fingerprint hoặc định danh tương đương, không chỉ bằng Subject.
4. Certificate cache được tách khỏi trust anchor và kết quả tin cậy.
5. Path cache gắn với trust store, policy, mục đích và reference identity phù hợp.
6. OCSP/CRL cache xác minh chữ ký, issuer, CertID, thời hạn và freshness.
7. Cache `good`, `revoked`, `unknown` và lỗi truy vấn có cách xử lý riêng.
8. Cache có TTL, giới hạn dung lượng, chống poisoning và cơ chế invalidation.
9. Thay đổi CA, trust store, principal hoặc chính sách có thể vô hiệu hóa cache liên quan.
10. Session ID, session ticket và PSK được bảo vệ, giới hạn lifetime và phạm vi.
11. Có giới hạn tuổi xác thực; ticket không kéo dài quyền cũ vô thời hạn.
12. Có thể từ chối ticket hoặc buộc full handshake khi chứng chỉ, principal hay policy thay đổi.
13. Khóa ticket được phân vùng, bảo vệ và xoay vòng; có quy trình ứng phó khi lộ khóa.
14. 0-RTT được đánh giá riêng về replay và không được coi là bằng chứng client certificate mới.
15. Đã kiểm thử cold cache, warm cache, cache miss, responder lỗi, ticket hết hạn và invalidation.
16. Nhật ký không chứa private key, PSK, ticket key hoặc TLS traffic secret.

Chi phí xác minh chuỗi có thể giảm đáng kể nhờ cung cấp intermediate chính xác, cache dữ liệu đã xác minh và nối lại phiên TLS. Nhưng cache và ticket chỉ an toàn khi kết quả gắn với đúng issuer, trust domain, mục đích, danh tính và thời điểm. Session resumption kế thừa một phần ngữ cảnh xác thực của phiên trước, vì vậy cần giới hạn tuổi xác thực và có cơ chế vô hiệu hóa khi chứng chỉ, principal hoặc chính sách thay đổi. Tối ưu tốt là giảm công việc lặp lại mà vẫn giữ khả năng xác minh mới, từ chối đúng và thu hồi niềm tin kịp thời.
