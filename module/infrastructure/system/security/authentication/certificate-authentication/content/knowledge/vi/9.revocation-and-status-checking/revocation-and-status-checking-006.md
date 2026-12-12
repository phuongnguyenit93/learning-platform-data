# Chính sách chấp nhận hoặc từ chối khi không kiểm tra được trạng thái

Khi xác minh chứng chỉ số, bên nhận thường cần biết chứng chỉ có bị CA thu hồi hay chưa. Thông tin này có thể được lấy từ Certificate Revocation List (CRL), Online Certificate Status Protocol (OCSP), phản hồi OCSP được gửi kèm trong kết nối hoặc một nguồn trạng thái được tổ chức quản lý. Tuy nhiên, dịch vụ trạng thái có thể không truy cập được, dữ liệu có thể quá cũ, responder có thể trả về `unknown`, hoặc phản hồi không vượt qua kiểm tra chữ ký.

Trong những tình huống đó, hệ thống phải quyết định có tiếp tục chấp nhận chứng chỉ hay từ chối. Quyết định này thường được mô tả bằng hai chính sách: **hard-fail** (từ chối khi không thể xác minh trạng thái theo yêu cầu) và **soft-fail** (có thể tiếp tục trong một số trường hợp không xác định hoặc không truy cập được). Đây là quyết định quản trị rủi ro, không phải cách diễn giải tùy ý kết quả mật mã.

Điều quan trọng là phân biệt rõ chứng chỉ đã được xác nhận còn trạng thái chấp nhận, chứng chỉ đã bị thu hồi và trường hợp không đủ dữ liệu để kết luận. Không thể biến lỗi mạng, phản hồi cũ hoặc trạng thái `unknown` thành bằng chứng rằng chứng chỉ chưa bị thu hồi.

Bài học tập trung vào chính sách chấp nhận hoặc từ chối khi không kiểm tra được trạng thái chứng chỉ trong PKI nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Vì sao cần kiểm tra trạng thái chứng chỉ?

Chứng chỉ X.509 có thời hạn `notBefore` và `notAfter`, nhưng CA có thể cần vô hiệu hóa chứng chỉ trước ngày hết hạn. Ví dụ, khóa riêng bị lộ, thiết bị thất lạc, danh tính thay đổi, chứng chỉ được cấp sai hoặc CA phát hiện vấn đề trong quy trình phát hành.

Thu hồi chứng chỉ cập nhật trạng thái chấp nhận của credential. Bên xác minh cần có cách nhận biết trạng thái đó để tránh tiếp tục tin một chứng chỉ không còn được phép sử dụng.

Nếu không kiểm tra trạng thái, một chứng chỉ đã bị thu hồi vẫn có thể được chấp nhận cho đến khi hết hạn, tùy vào các kiểm tra khác. Rủi ro này đặc biệt đáng kể với chứng chỉ có quyền cao, chứng chỉ xác thực máy khách, chứng chỉ ký hoặc credential gắn với thiết bị có quyền truy cập tài nguyên nhạy cảm.

Tuy nhiên, kiểm tra trạng thái cũng có chi phí và phụ thuộc vận hành:

- CRL cần được phân phối và cập nhật.
- OCSP responder cần sẵn sàng và trả lời đúng hạn.
- Thiết bị ngoại tuyến có thể không truy cập được nguồn trạng thái.
- Phản hồi được cache có thể chưa phản ánh lần thu hồi mới nhất.
- Sự cố DNS, định tuyến, tường lửa hoặc dịch vụ PKI có thể làm gián đoạn truy vấn.
- Một quyết định hard-fail có thể ảnh hưởng đến tính sẵn sàng của dịch vụ nếu nguồn trạng thái ngừng hoạt động.

Chính sách phải cân bằng nguy cơ chấp nhận chứng chỉ đã bị thu hồi với nguy cơ từ chối nhầm chứng chỉ hợp lệ. Cân bằng đó cần được xác định trước theo mức độ quan trọng của tài nguyên và yêu cầu bảo mật.

## 2. Phân biệt các kết quả trạng thái

Trước khi quyết định hard-fail hay soft-fail, cần phân loại chính xác kết quả nhận được. Không phải mọi tình huống không có câu trả lời đều giống nhau.

| Kết quả | Ý nghĩa | Hướng xử lý cơ bản |
|---|---|---|
| `good` | Nguồn OCSP cho biết không có thông tin thu hồi đối với chứng chỉ được hỏi trong phạm vi phản hồi | Tiếp tục các kiểm tra chứng chỉ khác; không coi đây là kết luận toàn bộ chứng chỉ hợp lệ |
| `revoked` | Chứng chỉ đã bị thu hồi | Từ chối theo chính sách; không soft-fail để bỏ qua kết quả này |
| `unknown` | Responder không có thông tin đủ để trả lời về chứng chỉ | Trạng thái chưa xác định; áp dụng chính sách rõ ràng, thường cần từ chối khi xác minh trạng thái là bắt buộc |
| Không truy cập được | Không kết nối được tới responder hoặc nguồn CRL | Trạng thái chưa xác định do lỗi sẵn sàng hoặc mạng |
| Phản hồi quá cũ | Có phản hồi nhưng không còn đáp ứng yêu cầu độ mới | Không sử dụng như bằng chứng trạng thái hiện tại |
| Phản hồi không hợp lệ | Sai chữ ký, sai responder, sai định danh hoặc sai cấu trúc | Từ chối phản hồi; không coi là trạng thái `good` |
| Không có nguồn trạng thái | Không có CRL/OCSP hoặc nguồn được cấu hình cho chứng chỉ | Áp dụng chính sách cho trường hợp không thể kiểm tra |

### `good` không có nghĩa là mọi điều kiện đều đạt

Trong OCSP, `good` có nghĩa responder không ghi nhận chứng chỉ bị thu hồi theo thông tin và phạm vi mà nó cung cấp. Kết quả này không tự xác minh:

- Chữ ký trên chứng chỉ có hợp lệ không.
- Đường dẫn chứng thực có kết thúc tại trust anchor được chấp nhận không.
- Tên Subject Alternative Name có khớp danh tính tham chiếu không.
- Chứng chỉ có còn trong thời hạn không.
- Key Usage và Extended Key Usage có phù hợp không.
- Thuật toán và tham số có được chính sách chấp nhận không.

Do đó, trạng thái `good` chỉ hoàn thành một phần của quy trình xác minh.

### `unknown` không giống `good`

Nếu responder trả `unknown`, bên xác minh chưa có bằng chứng rằng chứng chỉ chưa bị thu hồi. Có thể chứng chỉ được phát hành bởi CA khác, responder không quản lý serial number đó hoặc dữ liệu chưa được đồng bộ.

Không được ánh xạ `unknown` thành `good` chỉ để kết nối tiếp tục. Nếu tổ chức cho phép tiếp tục trong một số trường hợp, quyết định đó phải được ghi nhận là ngoại lệ soft-fail với trạng thái chưa xác định.

## 3. CRL và OCSP cung cấp thông tin như thế nào?

CRL là danh sách được CA ký, thường chứa số sê-ri của các chứng chỉ bị thu hồi cùng thông tin liên quan. Bên xác minh tải CRL, kiểm tra chữ ký, Issuer, phạm vi áp dụng và thời gian cập nhật rồi tra cứu chứng chỉ cần kiểm tra.

OCSP cho phép truy vấn trạng thái một chứng chỉ tới responder. Phản hồi thường có một trong ba trạng thái `good`, `revoked` hoặc `unknown`. Phản hồi cũng cần được xác minh về chữ ký, responder được ủy quyền và độ mới.

| Đặc điểm | CRL | OCSP |
|---|---|---|
| Phương thức | Tải danh sách chứng chỉ bị thu hồi | Truy vấn trạng thái một chứng chỉ hoặc tập chứng chỉ theo yêu cầu |
| Dữ liệu nhận được | Danh sách đã ký, có thể là CRL đầy đủ hoặc Delta CRL | Phản hồi trạng thái đã ký |
| Cache | Cache danh sách theo thời hạn và chu kỳ cập nhật | Cache phản hồi theo chứng chỉ và cửa sổ thời gian |
| Phụ thuộc | Điểm phân phối CRL và khả năng tải danh sách | Responder, đường truyền và tính sẵn sàng của dịch vụ |
| Hạn chế | Danh sách có thể lớn và không cập nhật liên tục | Responder có thể không biết chứng chỉ hoặc không khả dụng |

OCSP stapling cho phép máy chủ gửi kèm phản hồi OCSP đã ký trong quá trình thiết lập kết nối. Cách này giảm nhu cầu để mỗi máy khách tự truy vấn responder, nhưng phản hồi staple vẫn phải được xác minh và phải còn đủ mới theo chính sách.

Một tổ chức có thể sử dụng nhiều nguồn trạng thái, chẳng hạn OCSP trước và CRL làm nguồn dự phòng. Khi đó, cần quy định thứ tự, điều kiện chuyển nguồn và cách xử lý khi các nguồn cho kết quả không nhất quán.

## 4. Độ mới và tính hợp lệ của phản hồi trạng thái

Một phản hồi có chữ ký hợp lệ vẫn có thể quá cũ. Chữ ký bảo vệ tính toàn vẹn và nguồn phát hành, nhưng không bảo đảm dữ liệu phản ánh trạng thái mới nhất.

Với OCSP, các trường thời gian quan trọng thường gồm:

- `thisUpdate`: thời điểm thông tin trạng thái được xác định hoặc có hiệu lực theo phản hồi.
- `nextUpdate`: thời điểm dự kiến có thông tin cập nhật tiếp theo, nếu được cung cấp.
- `producedAt`: thời điểm responder tạo phản hồi.

Với CRL, các trường `thisUpdate` và `nextUpdate` cho biết thời điểm phát hành và thời điểm cập nhật tiếp theo dự kiến. Bên xác minh cần kiểm tra chúng theo chính sách độ mới.

Các câu hỏi cần đánh giá:

1. Phản hồi có được ký bởi CA hoặc responder được ủy quyền không?
2. Chữ ký phản hồi có xác minh được bằng khóa phù hợp không?
3. Phản hồi có nhận diện đúng Issuer và serial number của chứng chỉ không?
4. Thời điểm `thisUpdate` có hợp lý so với thời điểm đánh giá không?
5. Nếu có `nextUpdate`, phản hồi còn nằm trong khoảng được chấp nhận không?
6. Nếu không có `nextUpdate`, chính sách có giới hạn tuổi tối đa của phản hồi không?
7. Phản hồi có bị dùng lại ngoài phạm vi hoặc ngữ cảnh được phép không?

Một phản hồi stale (quá cũ) phải được xem là không đủ bằng chứng về trạng thái hiện tại. Không nên tiếp tục dùng vô thời hạn chỉ vì chữ ký của phản hồi vẫn hợp lệ.

### Phản hồi OCSP không có nextUpdate

Một phản hồi không có `nextUpdate` không mặc nhiên vô hiệu trong mọi hồ sơ. Tuy nhiên, bên xác minh cần có quy tắc về thời gian tối đa được phép sử dụng phản hồi, dựa trên chính sách và hồ sơ giao thức. Nếu không có giới hạn tuổi hoặc nguồn cập nhật khác, hệ thống có thể giữ một trạng thái cũ quá lâu.

### Sai lệch đồng hồ

Đánh giá độ mới của CRL/OCSP phụ thuộc đồng hồ. Nếu đồng hồ chạy sai, phản hồi mới có thể bị coi là cũ hoặc phản hồi cũ bị coi là mới. Hệ thống cần nguồn thời gian đáng tin cậy và chính sách clock skew được xác định rõ.

## 5. Những nguyên nhân khiến không kiểm tra được trạng thái

Không kiểm tra được trạng thái có thể xuất phát từ nhiều lớp khác nhau. Phân loại đúng nguyên nhân giúp lựa chọn biện pháp phục hồi và quyết định chấp nhận phù hợp.

| Nhóm nguyên nhân | Ví dụ | Điều cần xác minh |
|---|---|---|
| Mạng | Mất kết nối, timeout, định tuyến lỗi | Có thể thử lại hoặc dùng nguồn dự phòng không? |
| DNS | Không phân giải được địa chỉ responder | Tên dịch vụ có đúng và DNS có sẵn sàng không? |
| Tường lửa/chính sách mạng | Cổng hoặc endpoint bị chặn | Quy tắc mạng có chủ đích hay cấu hình sai? |
| Dịch vụ trạng thái | OCSP responder ngừng hoạt động | Có responder dự phòng hoặc CRL thay thế không? |
| Phân phối dữ liệu | CRL chưa được cập nhật hoặc điểm phân phối lỗi | Có bản CRL khác còn mới và hợp lệ không? |
| Đồng bộ PKI | Responder chưa nhận dữ liệu mới từ CA | Trạng thái đang được đồng bộ tới đâu? |
| Cấu hình chứng chỉ | Thiếu AIA hoặc CRL Distribution Points cần thiết | Có nguồn trạng thái thay thế được phê duyệt không? |
| Định danh chứng chỉ | Responder không nhận diện Issuer/serial number | Đang truy vấn đúng CA và đúng chứng chỉ không? |
| Mật mã | Chữ ký phản hồi không hợp lệ hoặc responder không được ủy quyền | Có thể xác minh nguồn phản hồi không? |
| Thời gian | Phản hồi stale hoặc thời gian hệ thống sai | Đồng hồ và mốc cập nhật có đáng tin không? |

Cần phân biệt **không truy cập được** với **truy cập được nhưng nhận kết quả unknown**. Trường hợp đầu là lỗi lấy dữ liệu; trường hợp sau là responder đã trả lời nhưng không có thông tin đủ để xác định trạng thái. Hai trường hợp có thể có biện pháp khắc phục khác nhau và cần được ghi nhận riêng.

## 6. Hard-fail là gì?

Hard-fail là chính sách từ chối chứng chỉ hoặc giao dịch nếu hệ thống không thể xác minh trạng thái thu hồi theo yêu cầu. Nếu trạng thái không xác định, nguồn dữ liệu không khả dụng, phản hồi stale hoặc không hợp lệ, hệ thống không tiếp tục chỉ dựa vào giả định rằng chứng chỉ chưa bị thu hồi.

Hard-fail phù hợp khi rủi ro chấp nhận credential đã bị thu hồi cao hơn rủi ro gián đoạn dịch vụ. Ví dụ:

- Truy cập vào hệ thống quản trị hoặc tài nguyên đặc biệt nhạy cảm.
- Xác thực thiết bị có quyền điều khiển hạ tầng trọng yếu.
- Chứng chỉ dùng cho ký mã, ký bản phát hành hoặc xác thực giao dịch có giá trị cao.
- Có dấu hiệu khóa bị lộ hoặc đang diễn ra sự cố an ninh.
- Chính sách hoặc yêu cầu tuân thủ bắt buộc phải xác minh trạng thái trước khi chấp nhận.

### Ưu điểm

- Giảm nguy cơ chấp nhận chứng chỉ đã bị thu hồi nhưng chưa được nhận biết.
- Tạo hành vi nhất quán khi không có đủ bằng chứng trạng thái.
- Khuyến khích hạ tầng CRL/OCSP có dự phòng và giám sát tốt.
- Dễ kiểm toán vì nguyên tắc từ chối khi không xác minh được đã được xác định trước.

### Hạn chế

- Dịch vụ có thể gián đoạn khi responder hoặc mạng gặp sự cố.
- Thiết bị ngoại tuyến hoặc mạng phân đoạn có thể không hoàn tất xác minh.
- Lỗi vận hành ở hệ thống trạng thái có thể ảnh hưởng tới nhiều giao dịch hợp lệ.
- Nếu phụ thuộc một nguồn duy nhất, nguồn đó có thể trở thành điểm lỗi tập trung.

Hard-fail không có nghĩa là mọi lỗi đều phải kết thúc bằng một thông báo chung. Hệ thống nên phân loại lỗi, thử nguồn dự phòng theo giới hạn và ghi nhận lý do từ chối. Việc thử lại phải có thời gian chờ và số lần giới hạn để tránh kéo dài giao dịch vô hạn.

## 7. Soft-fail là gì?

Soft-fail là chính sách cho phép tiếp tục trong một số trường hợp hệ thống không thể xác minh trạng thái, dù chưa có bằng chứng đầy đủ rằng chứng chỉ chưa bị thu hồi. Đây là một ngoại lệ có chủ đích để duy trì tính sẵn sàng.

Soft-fail có thể được cân nhắc khi:

- Tài nguyên có mức rủi ro thấp và quyền được cấp rất hạn chế.
- Hệ thống cần duy trì hoạt động trong thời gian ngắn khi nguồn trạng thái gặp sự cố.
- Có biện pháp kiểm soát bù trừ như token ngắn hạn, giám sát chặt hoặc giới hạn thao tác.
- Thiết bị hoạt động trong môi trường ngoại tuyến đã có dữ liệu trạng thái được tải trước và vẫn nằm trong thời hạn cho phép.
- Chính sách tổ chức cho phép ngoại lệ cụ thể và có người chịu trách nhiệm.

### Ưu điểm

- Giảm nguy cơ gián đoạn diện rộng khi dịch vụ trạng thái tạm thời không khả dụng.
- Hỗ trợ môi trường có kết nối không ổn định hoặc hoạt động ngoại tuyến.
- Có thể duy trì một số chức năng thiết yếu trong khi đội vận hành khôi phục hạ tầng PKI.

### Rủi ro

- Chứng chỉ đã bị thu hồi có thể tiếp tục được chấp nhận trong khoảng thời gian không kiểm tra được.
- Kẻ tấn công có thể cố ý gây gián đoạn OCSP/CRL để kích hoạt hành vi fail-open.
- Các ngoại lệ có thể bị kéo dài hoặc trở thành cấu hình mặc định.
- Khó chứng minh trạng thái credential tại thời điểm giao dịch.
- Nếu không giới hạn quyền, soft-fail có thể mở rộng rủi ro từ một lỗi hạ tầng thành sự cố truy cập.

Soft-fail không nên áp dụng cho kết quả `revoked`, phản hồi có chữ ký sai hoặc phản hồi được xác định là không đáng tin cậy. Những trường hợp này có bằng chứng cho thấy credential không được chấp nhận hoặc nguồn phản hồi không hợp lệ. Tiếp tục bỏ qua chúng không phải xử lý sự cố sẵn sàng mà là bỏ qua tín hiệu bảo mật.

## 8. Hard-fail và soft-fail: so sánh chính sách

| Tiêu chí | Hard-fail | Soft-fail |
|---|---|---|
| Không truy cập được responder | Từ chối | Có thể tiếp tục nếu ngoại lệ được phép |
| OCSP trả unknown | Thường từ chối khi cần trạng thái xác định | Chỉ tiếp tục nếu chính sách nêu rõ trường hợp và giới hạn |
| Phản hồi stale | Từ chối hoặc lấy nguồn mới; không dùng dữ liệu quá cũ | Có thể dùng ngoại lệ rất hạn chế nếu có đánh giá rủi ro rõ ràng |
| Chữ ký phản hồi không hợp lệ | Từ chối | Từ chối |
| Trạng thái revoked | Từ chối | Từ chối |
| Mức bảo đảm | Cao hơn về việc không bỏ qua trạng thái chưa xác định | Thấp hơn trong thời gian không kiểm tra được |
| Tính sẵn sàng | Có thể giảm khi nguồn trạng thái lỗi | Có thể duy trì hoạt động khi nguồn trạng thái lỗi |
| Kiểm soát cần thiết | Hạ tầng trạng thái dự phòng và phục hồi | Phạm vi ngoại lệ, thời hạn, giám sát và biện pháp bù trừ |

Không có chính sách nào phù hợp cho mọi loại chứng chỉ và mọi dịch vụ. Một tổ chức có thể dùng hard-fail cho quyền quản trị và soft-fail có giới hạn cho một số dịch vụ ít rủi ro. Tuy nhiên, chính sách phải nhất quán trong cùng một ngữ cảnh xác thực và được công bố rõ cho người vận hành.

## 9. Không được soft-fail khi đã có bằng chứng bị thu hồi

Cần đặt ranh giới rõ giữa **không biết trạng thái** và **biết chứng chỉ đã bị thu hồi**.

- Nếu OCSP trả `revoked`, từ chối.
- Nếu CRL hợp lệ liệt kê serial number của chứng chỉ, từ chối.
- Nếu phản hồi có chữ ký không hợp lệ, không tin phản hồi và không coi đó là `good`.
- Nếu responder không được ủy quyền, không dùng phản hồi làm bằng chứng.
- Nếu phản hồi sai Issuer hoặc serial number, không áp dụng nó cho chứng chỉ đang xác minh.
- Nếu nguồn trạng thái trả `unknown`, đây là trạng thái chưa xác định; áp dụng chính sách unknown riêng.
- Nếu nguồn trạng thái không truy cập được, đây là trạng thái unavailable; áp dụng chính sách lỗi sẵn sàng riêng.

Soft-fail chỉ có thể được xem xét cho các trường hợp không có đủ dữ liệu do sự cố hoặc giới hạn đã được đánh giá. Nó không được dùng để bỏ qua một kết quả thu hồi xác định.

Một quy tắc vận hành hữu ích là: **không hạ mức độ tin cậy của một kết quả tiêu cực đã được xác minh chỉ vì hệ thống muốn duy trì kết nối**.

## 10. Xây dựng ma trận quyết định theo trạng thái

Trước khi triển khai, tổ chức nên xác định kết quả mong đợi cho từng tình huống thay vì để mỗi ứng dụng tự suy luận.

| Tình huống | Kết quả mặc định an toàn | Có thể có ngoại lệ? |
|---|---|---|
| OCSP trả revoked | Từ chối | Không bỏ qua trạng thái revoked |
| CRL hợp lệ liệt kê chứng chỉ | Từ chối | Không |
| OCSP trả good và phản hồi còn mới | Tiếp tục các bước xác minh khác | Không cần ngoại lệ |
| OCSP trả unknown | Từ chối nếu cần trạng thái xác định | Chỉ khi chính sách nêu rõ, giới hạn và đánh giá rủi ro |
| OCSP timeout hoặc responder không khả dụng | Hard-fail nếu trạng thái bắt buộc | Có thể soft-fail trong phạm vi đã phê duyệt |
| CRL không tải được | Không có bằng chứng trạng thái mới | Có thể dùng cache còn mới hoặc nguồn dự phòng |
| CRL/OCSP stale | Không sử dụng như trạng thái hiện tại | Chỉ có ngoại lệ rõ về tuổi tối đa và rủi ro |
| Phản hồi sai chữ ký hoặc sai responder | Từ chối phản hồi | Không soft-fail để chấp nhận phản hồi đó |
| Không có điểm phân phối trạng thái | Không thể kiểm tra theo nguồn này | Cần profile/chính sách xác định cách xử lý |
| Đồng hồ không đáng tin cậy | Không thể đánh giá độ mới chắc chắn | Khôi phục thời gian trước giao dịch nhạy cảm |

Ma trận này là khung khởi đầu. Tổ chức cần điều chỉnh theo chuẩn giao thức, yêu cầu tuân thủ, loại chứng chỉ và mô hình đe dọa. Nếu một tiêu chuẩn hoặc hồ sơ bắt buộc phải kiểm tra trạng thái, chính sách ứng dụng không được tùy tiện vô hiệu hóa yêu cầu đó.

## 11. Chính sách theo mức độ rủi ro

Chính sách trạng thái nên dựa trên hậu quả của việc chấp nhận một credential đã bị thu hồi. Có thể phân loại dịch vụ theo mức rủi ro và thiết lập yêu cầu tương ứng.

| Mức rủi ro | Ví dụ | Chính sách gợi ý |
|---|---|---|
| Rất cao | Quản trị hạ tầng, ký mã phát hành, truy cập dữ liệu đặc biệt nhạy cảm | Hard-fail; dùng nguồn trạng thái dự phòng; phản hồi phải mới và hợp lệ |
| Cao | mTLS giữa dịch vụ quan trọng, truy cập hệ thống nội bộ có quyền rộng | Ưu tiên hard-fail; ngoại lệ cần phê duyệt và thời hạn rất ngắn |
| Trung bình | Dịch vụ nghiệp vụ có kiểm soát bổ sung | Có thể có soft-fail giới hạn khi lỗi hạ tầng được xác nhận |
| Thấp | Tài nguyên ít nhạy cảm hoặc môi trường thử nghiệm cô lập | Có thể chấp nhận ngoại lệ theo chính sách, nhưng vẫn ghi nhận trạng thái chưa xác định |

Đây là ví dụ phân loại, không phải chuẩn bắt buộc. Một dịch vụ được xem là ít rủi ro trong tổ chức này có thể là quan trọng trong tổ chức khác. Cần xét quyền mà chứng chỉ cấp, dữ liệu được truy cập, khả năng phát hiện lạm dụng và hậu quả khi credential bị xâm phạm.

### Không chỉ phân loại theo loại chứng chỉ

Cùng một loại chứng chỉ máy khách có thể được dùng cho nhiều mục đích. Một chứng chỉ dùng để đọc dữ liệu công khai có thể có rủi ro thấp hơn chứng chỉ dùng để phê duyệt giao dịch. Chính sách nên xem xét cả danh tính, vai trò, tài nguyên và hành động được phép.

## 12. Giới hạn thời gian và phạm vi của soft-fail

Nếu cho phép soft-fail, cần quy định ngoại lệ có giới hạn. Một ngoại lệ không thời hạn dễ trở thành trạng thái hoạt động thường trực và làm mất ý nghĩa kiểm tra thu hồi.

Các giới hạn nên xác định:

- **Phạm vi:** áp dụng cho ứng dụng, nhóm chứng chỉ, loại chủ thể hoặc tài nguyên nào?
- **Nguyên nhân:** chỉ áp dụng khi lỗi mạng hoặc dịch vụ trạng thái được xác nhận, hay cả khi responder trả unknown?
- **Thời gian:** ngoại lệ kéo dài tối đa bao lâu?
- **Số lần:** có giới hạn số giao dịch hoặc số lần thử trong một cửa sổ không?
- **Quyền:** thao tác nào bị cấm trong thời gian soft-fail?
- **Giám sát:** ai nhận cảnh báo và theo dõi sự cố?
- **Phê duyệt:** ai có quyền bật ngoại lệ và gia hạn?
- **Khôi phục:** khi nguồn trạng thái hoạt động lại, hệ thống kiểm tra lại những credential hoặc phiên nào?

Có thể áp dụng thời hạn ngắn cho token hoặc phiên được tạo trong thời gian soft-fail. Hệ thống cũng có thể giới hạn quyền chỉ đọc, giới hạn giao dịch hoặc yêu cầu xác thực bổ sung. Đây là biện pháp giảm rủi ro, không thay thế việc xác minh trạng thái khi nguồn đã phục hồi.

Không nên để một ngoại lệ soft-fail được bật tự động mãi mãi sau lần lỗi đầu tiên. Cần cơ chế tự hết hạn, cảnh báo và kiểm tra lại.

## 13. Cache trạng thái và nguồn dự phòng

Cache có thể cải thiện khả năng sẵn sàng khi CRL hoặc OCSP tạm thời không truy cập được. Tuy nhiên, cache chỉ có ích nếu dữ liệu còn mới và được xác minh đúng.

### Quy tắc sử dụng cache

- Chỉ lưu CRL hoặc OCSP response đã xác minh chữ ký và nguồn phát hành.
- Gắn dữ liệu cache với Issuer, serial number, phạm vi và thời điểm cập nhật.
- Tuân thủ `nextUpdate` nếu có.
- Nếu không có `nextUpdate`, áp dụng giới hạn tuổi tối đa được phê duyệt.
- Không dùng cache cũ vô thời hạn chỉ vì nguồn mới không khả dụng.
- Khi nhận trạng thái revoked mới, cập nhật cache và lan truyền sự kiện chặn theo chính sách.
- Theo dõi tuổi dữ liệu cache và cảnh báo trước khi vượt giới hạn.

### Nguồn dự phòng

Một thiết kế có thể dùng OCSP làm nguồn chính và CRL làm nguồn dự phòng, hoặc ngược lại. Nguồn dự phòng phải được xác minh độc lập về chữ ký, Issuer, phạm vi và độ mới. Không nên chuyển sang một endpoint không được cấu hình tin cậy chỉ vì endpoint chính bị lỗi.

Nếu hai nguồn đưa ra kết quả mâu thuẫn, cần có quy tắc rõ. Ví dụ, một phản hồi OCSP revoked hợp lệ không nên bị bỏ qua chỉ vì CRL cache cũ chưa liệt kê chứng chỉ. Trạng thái tiêu cực đã được xác minh cần được ưu tiên xử lý; hệ thống nên điều tra nguyên nhân bất đồng.

## 14. OCSP stapling và phản hồi được cung cấp sẵn

OCSP stapling cho phép máy chủ gửi phản hồi OCSP trong quá trình bắt tay TLS. Máy khách có thể kiểm tra phản hồi được gửi kèm mà không cần truy vấn responder trực tiếp ở mỗi kết nối.

Cách này giảm tải responder và hạn chế việc máy khách phải tiết lộ cho bên thứ ba chứng chỉ mà nó đang kiểm tra. Nhưng stapling không loại bỏ yêu cầu xác minh:

- Phản hồi có được ký bởi responder hợp lệ không?
- Responder có được CA ủy quyền trả lời cho chứng chỉ này không?
- Phản hồi có đúng Issuer và serial number không?
- Thời gian phản hồi có còn mới không?
- Trạng thái có phải good, revoked hay unknown?
- Nếu không có staple, chính sách của máy khách quy định làm gì?

Một máy chủ không gửi staple có thể do cấu hình, khả năng tương thích hoặc lỗi lấy phản hồi. Việc thiếu staple không tự chứng minh chứng chỉ bị thu hồi, nhưng cũng không chứng minh chứng chỉ còn trạng thái tốt. Máy khách cần áp dụng chính sách hard-fail/soft-fail cho trường hợp thiếu phản hồi.

Không nên chấp nhận một staple stale hoặc sai chữ ký như một phản hồi hợp lệ. Nếu chính sách cho phép tiếp tục khi staple bị thiếu do lỗi sẵn sàng, phải ghi nhận đó là soft-fail và giới hạn ngoại lệ.

## 15. Môi trường ngoại tuyến và mạng phân đoạn

Một số thiết bị hoặc hệ thống hoạt động trong mạng không kết nối Internet hoặc chỉ kết nối theo đợt. Chúng có thể không truy vấn OCSP trực tiếp mỗi lần xác minh.

Các cách thiết kế có thể gồm:

- Phân phối CRL đã ký qua kênh quản trị có kiểm soát.
- Đồng bộ dữ liệu trạng thái theo chu kỳ với thời hạn tối đa.
- Lưu nhiều bản CRL để hỗ trợ cập nhật và phục hồi.
- Dùng một dịch vụ trạng thái nội bộ được đồng bộ từ CA.
- Giới hạn thời gian hoạt động offline trước khi bắt buộc cập nhật trạng thái.
- Giảm quyền của thiết bị khi dữ liệu trạng thái đã gần hết tuổi cho phép.

Cần xác định điều gì xảy ra khi thiết bị ở ngoài mạng lâu hơn thời hạn dữ liệu trạng thái. Nếu chính sách yêu cầu kiểm tra mới, thiết bị phải từ chối hoặc chuyển sang chế độ hạn chế khi không thể cập nhật. Nếu tổ chức cho phép hoạt động offline lâu hơn, cần chấp nhận rõ rủi ro rằng một lần thu hồi mới có thể chưa được biết tới.

Dữ liệu trạng thái đã tải trước cần được bảo vệ toàn vẹn và xác minh chữ ký. Không được phân phối CRL qua một kênh không xác thực rồi tin chỉ vì tệp có tên đúng.

## 16. Xử lý đồng thời nhiều nguồn trạng thái

Một chứng chỉ có thể có nhiều CRL Distribution Points hoặc thông tin truy cập OCSP. Các điểm phân phối có thể phục vụ phạm vi khác nhau, ví dụ CRL theo CA, theo lý do hoặc theo phân vùng.

Bên xác minh phải hiểu phạm vi của từng nguồn:

- CRL có áp dụng cho đúng Issuer và loại chứng chỉ không?
- Đây là CRL đầy đủ hay Delta CRL?
- Có yêu cầu kết hợp Delta CRL với CRL nền không?
- Điểm phân phối có giới hạn reason code không?
- OCSP responder có được ủy quyền cho CA và chứng chỉ đang xét không?
- Các nguồn có cùng thời điểm cập nhật và cùng cơ sở trạng thái không?

Không thể coi một CRL không liệt kê serial number là bằng chứng chắc chắn chứng chỉ chưa bị thu hồi nếu CRL đó không bao phủ phạm vi cần kiểm tra. Tương tự, một responder không quản lý chứng chỉ có thể trả unknown.

Nếu có nhiều nguồn, chính sách cần nêu rõ:
1. Nguồn nào là chính.
2. Khi nào được dùng nguồn dự phòng.
3. Cách đánh giá độ mới.
4. Cách giải quyết kết quả mâu thuẫn.
5. Điều kiện nào khiến trạng thái vẫn là không xác định.

## 17. Không kiểm tra trạng thái có thể chấp nhận được không?

Có những môi trường không thực hiện kiểm tra thu hồi trực tuyến. Điều này không nhất thiết luôn sai, nhưng phải là quyết định có chủ đích, dựa trên mô hình rủi ro và yêu cầu áp dụng.

Trước khi cho phép không kiểm tra trạng thái, cần trả lời:

- Credential có thời hạn ngắn đến mức rủi ro tồn tại được giới hạn không?
- Có cơ chế thu hồi khác, chẳng hạn denylist nội bộ hoặc chặn khóa tại gateway không?
- Tài nguyên có nhạy cảm hoặc quyền chứng chỉ có rộng không?
- Có thể phát hiện và phản ứng với credential bị lộ bằng giám sát khác không?
- Môi trường có thể nhận thông tin thu hồi khẩn cấp qua kênh quản trị không?
- Tiêu chuẩn, hợp đồng hoặc quy định có yêu cầu kiểm tra trạng thái không?

Nếu không có kiểm tra trạng thái và cũng không có biện pháp bù trừ, hệ thống có thể tiếp tục chấp nhận chứng chỉ bị thu hồi cho đến khi hết hạn. Rủi ro này cần được ghi nhận và phê duyệt bởi người có thẩm quyền.

Không nên dùng từ `good` để mô tả trường hợp không thực hiện kiểm tra. Trạng thái đúng phải là “not checked” hoặc “unknown by policy” trong nhật ký và báo cáo, để không gây hiểu nhầm rằng nguồn trạng thái đã xác nhận chứng chỉ.

## 18. Xử lý sự cố khi nguồn trạng thái không khả dụng

Khi OCSP responder hoặc điểm phân phối CRL gặp sự cố, đội vận hành cần khôi phục dịch vụ và giảm rủi ro trong thời gian gián đoạn.

Một quy trình xử lý có thể gồm:

1. Xác định nguồn trạng thái bị lỗi và phạm vi ứng dụng bị ảnh hưởng.
2. Phân biệt lỗi DNS, mạng, endpoint, chữ ký, responder, dữ liệu stale hay sai cấu hình.
3. Kiểm tra nguồn dự phòng đã được phê duyệt.
4. Đánh giá mức rủi ro của chứng chỉ và thao tác đang yêu cầu.
5. Áp dụng hard-fail hoặc ngoại lệ soft-fail đúng chính sách.
6. Nếu soft-fail được bật, đặt thời hạn tự hết hiệu lực và giới hạn quyền.
7. Cảnh báo đội PKI, an ninh và vận hành chịu trách nhiệm.
8. Khôi phục responder hoặc phân phối CRL mới.
9. Làm mới cache và xác minh trạng thái lại.
10. Xem xét các giao dịch đã được chấp nhận trong thời gian trạng thái không xác định.
11. Tắt ngoại lệ và xác nhận chính sách bình thường đã được khôi phục.

Cần phân biệt yêu cầu gửi đi với kết quả đã có hiệu lực. Ví dụ, “đã thử truy vấn OCSP” không có nghĩa đã xác minh được trạng thái; “đã tải CRL” không có nghĩa CRL còn mới và áp dụng cho chứng chỉ đó.

## 19. Ảnh hưởng tới phiên và kết nối đã được thiết lập

Kiểm tra trạng thái thường diễn ra trong quá trình xác minh chứng chỉ, nhưng việc thu hồi sau đó không tự động đóng mọi kết nối đang hoạt động. Một kết nối TLS, mTLS, VPN hoặc phiên ứng dụng có thể tiếp tục cho tới khi hệ thống chủ động tái xác thực hoặc chấm dứt.

Chính sách trạng thái cần xác định liệu hệ thống có:
- Chỉ kiểm tra trạng thái khi thiết lập kết nối mới.
- Kiểm tra lại theo chu kỳ.
- Kiểm tra lại trước thao tác nhạy cảm.
- Nhận sự kiện thu hồi để đóng phiên.
- Vô hiệu hóa token hoặc session được tạo từ chứng chỉ.
- Chặn session resumption hoặc ticket liên quan khi credential bị thu hồi.

Với dịch vụ có phiên dài hạn, cần liên kết phiên với danh tính và credential đã xác thực để có thể tìm đúng kết nối khi trạng thái thay đổi. Nếu chỉ kiểm tra chứng chỉ ở handshake đầu tiên, chính sách hard-fail khi thiết lập mới không giải quyết được phiên đã mở trước khi thu hồi.

## 20. Rủi ro khi cấu hình soft-fail không đúng

Soft-fail có thể trở thành đường vòng cho kẻ tấn công nếu được triển khai không giới hạn.

Một số tình huống nguy hiểm:

- Kẻ tấn công cố tình chặn OCSP hoặc CRL để khiến hệ thống bỏ qua kiểm tra.
- Ứng dụng tự chuyển sang soft-fail khi timeout mà không ghi log.
- Mọi lỗi xác minh, kể cả chữ ký sai, đều bị coi là lỗi mạng có thể bỏ qua.
- Phản hồi stale được cache vô thời hạn.
- Ngoại lệ soft-fail không có thời hạn hoặc không có người phê duyệt.
- Các ứng dụng khác nhau trong cùng tổ chức dùng chính sách trái ngược mà không được quản lý.
- Không có cảnh báo khi hệ thống liên tục soft-fail.
- Khi nguồn trạng thái phục hồi, hệ thống không kiểm tra lại các credential đã được chấp nhận trong thời gian lỗi.

Để giảm rủi ro:
- Chỉ cho phép soft-fail đối với nhóm lỗi được xác định rõ.
- Không soft-fail với trạng thái revoked hoặc phản hồi không hợp lệ.
- Giới hạn thời gian, số lần và phạm vi ngoại lệ.
- Ghi lại trạng thái unknown/unavailable riêng biệt.
- Giám sát tỷ lệ soft-fail và cảnh báo khi vượt ngưỡng.
- Có cơ chế tự tắt ngoại lệ.
- Kiểm tra lại sau khi nguồn trạng thái hoạt động.
- Thử nghiệm tình huống kẻ tấn công chủ động làm gián đoạn nguồn trạng thái.

## 21. Kiểm thử chính sách hard-fail và soft-fail

Kiểm thử cần xác nhận hệ thống phản ứng đúng với từng trạng thái và không nhầm lỗi không xác định với chứng chỉ hợp lệ.

| Tình huống kiểm thử | Kết quả mong đợi trong hard-fail | Kết quả có thể được phép trong soft-fail |
|---|---|---|
| OCSP trả good, phản hồi hợp lệ và còn mới | Tiếp tục các kiểm tra khác | Tương tự |
| OCSP trả revoked | Từ chối | Từ chối |
| OCSP trả unknown | Từ chối nếu cần trạng thái xác định | Chỉ ngoại lệ nếu chính sách nêu rõ |
| OCSP timeout | Từ chối sau thử lại có giới hạn | Có thể tiếp tục trong phạm vi và thời hạn được phê duyệt |
| OCSP phản hồi sai chữ ký | Từ chối | Từ chối |
| Responder không được ủy quyền | Từ chối phản hồi | Từ chối phản hồi |
| Phản hồi OCSP stale | Lấy phản hồi mới hoặc từ chối | Không dùng stale vô thời hạn; ngoại lệ phải có giới hạn tuổi |
| CRL không tải được | Dùng nguồn dự phòng hợp lệ hoặc từ chối | Có thể dùng cache còn mới theo chính sách |
| CRL hết hạn | Không dùng làm bằng chứng hiện tại | Chỉ ngoại lệ nếu chính sách rõ về tuổi tối đa |
| DNS responder lỗi | Từ chối sau thử lại/nguồn dự phòng | Có thể soft-fail trong phạm vi được duyệt |
| Đồng hồ sai | Không đưa ra quyết định dựa trên độ mới không đáng tin | Khôi phục đồng hồ; ngoại lệ chỉ theo chính sách |
| Không có điểm phân phối trạng thái | Từ chối nếu profile yêu cầu kiểm tra | Chỉ tiếp tục nếu đã có quyết định rủi ro được phê duyệt |

Ngoài các trường hợp trên, cần kiểm tra:
- Hành vi khi có nhiều nguồn trạng thái.
- Kết quả mâu thuẫn giữa CRL và OCSP.
- Cache trước và sau khi nhận trạng thái thu hồi mới.
- Stapled response bị thiếu hoặc quá cũ.
- Thiết bị hoạt động ngoại tuyến lâu hơn giới hạn.
- Ngoại lệ soft-fail tự hết hạn.
- Hệ thống quay về hard-fail sau khi dịch vụ phục hồi.
- Nhật ký ghi rõ lý do và trạng thái cuối cùng.

## 22. Ghi log và kiểm toán quyết định

Một quyết định soft-fail hoặc hard-fail có thể ảnh hưởng tới bảo mật và tính sẵn sàng. Vì vậy, hệ thống cần lưu lại đủ thông tin để tái dựng vì sao chứng chỉ được chấp nhận hoặc từ chối.

Các trường thông tin hữu ích:

- Danh tính hoặc định danh của chứng chỉ.
- Issuer và serial number.
- Nguồn trạng thái đã sử dụng: OCSP, CRL, staple, cache hay nguồn nội bộ.
- Thời điểm truy vấn và thời điểm phản hồi.
- Trạng thái nhận được: good, revoked, unknown, unavailable, stale hoặc invalid.
- Kết quả xác minh chữ ký và responder.
- Tuổi của dữ liệu trạng thái và thời hạn cache.
- Chính sách hard-fail/soft-fail đã áp dụng.
- Lý do ngoại lệ, phạm vi, người hoặc hệ thống phê duyệt.
- Thời gian bắt đầu và kết thúc ngoại lệ.
- Quyết định cuối cùng và thao tác bị cho phép hoặc từ chối.

Không ghi khóa riêng, token bí mật hoặc dữ liệu nhạy cảm không cần thiết vào log. Nhật ký cần có kiểm soát truy cập, đồng bộ thời gian và bảo vệ tính toàn vẹn. Nếu đồng hồ không đáng tin cậy, bản thân thứ tự sự kiện và thời điểm trong log cũng có thể không đáng tin.

Các chỉ số vận hành nên theo dõi:
- Tỷ lệ OCSP/CRL thành công.
- Tỷ lệ unknown, timeout, stale và invalid.
- Tuổi trung bình và lớn nhất của cache.
- Tỷ lệ giao dịch soft-fail.
- Thời gian phục hồi responder.
- Số ngoại lệ đang mở và thời gian còn lại.
- Số lần hệ thống chấp nhận credential khi trạng thái chưa xác định.

## 23. Checklist thiết kế chính sách

Trước khi đưa kiểm tra trạng thái vào vận hành, hãy trả lời:

- Những loại chứng chỉ nào bắt buộc phải kiểm tra thu hồi?
- Nguồn trạng thái chính và dự phòng là gì?
- Phạm vi CRL hoặc OCSP có bao phủ đúng Issuer và chứng chỉ không?
- Phản hồi có được xác minh chữ ký, responder và định danh không?
- Độ mới tối đa của CRL/OCSP được quy định thế nào?
- Trường hợp unknown được xử lý riêng ra sao?
- Trường hợp không truy cập được có hard-fail hay soft-fail?
- Phản hồi stale hoặc không hợp lệ có bị từ chối không?
- Có phân biệt lỗi mạng với bằng chứng revoked không?
- Chính sách có khác nhau theo mức độ rủi ro và quyền của chứng chỉ không?
- Soft-fail có phạm vi, thời hạn, phê duyệt và tự hết hạn không?
- Có cache an toàn và quy tắc làm mới không?
- Thiết bị ngoại tuyến được phép dùng dữ liệu trạng thái cũ trong bao lâu?
- Có xử lý kết nối và phiên đã mở khi credential bị thu hồi không?
- Có giám sát, cảnh báo, audit và kiểm thử sự cố nguồn trạng thái không?
- Khi nguồn phục hồi, hệ thống có kiểm tra lại và tắt ngoại lệ không?

## 24. Tình huống luyện tập

**Tình huống 1: OCSP timeout trong hệ thống quản trị**

Một quản trị viên kết nối tới hệ thống quản trị trọng yếu. Chứng chỉ có chữ ký hợp lệ và còn hạn, nhưng OCSP responder timeout. Chính sách của hệ thống yêu cầu trạng thái thu hồi phải được xác minh. Có nên tiếp tục không?

Không. Đây là trường hợp hard-fail theo chính sách đã đặt ra. Chữ ký và thời hạn hợp lệ không thay thế kiểm tra trạng thái bắt buộc. Hệ thống có thể thử nguồn dự phòng được phê duyệt, nhưng nếu vẫn không xác minh được thì phải từ chối.

**Tình huống 2: Dịch vụ ít rủi ro gặp lỗi mạng ngắn**

Một dịch vụ nội bộ ít nhạy cảm không truy cập được OCSP trong thời gian ngắn. Tổ chức đã phê duyệt soft-fail tối đa trong một khoảng thời gian ngắn, giới hạn quyền và ghi log. Có thể tiếp tục không?

Có thể, nếu lỗi thuộc đúng nhóm được phép, ngoại lệ chưa hết hạn, không có kết quả revoked hoặc phản hồi không hợp lệ, và các biện pháp bù trừ đang hoạt động. Hệ thống phải ghi trạng thái là unavailable/soft-fail, không ghi là good.

**Tình huống 3: OCSP trả unknown**

Responder phản hồi thành công nhưng trạng thái là unknown. Ứng dụng tự động coi unknown như good để tránh gián đoạn. Cách xử lý này có phù hợp không?

Không. Unknown có nghĩa responder không có thông tin đủ để kết luận. Ứng dụng cần áp dụng chính sách unknown riêng, thường từ chối khi kiểm tra trạng thái là yêu cầu bắt buộc. Nếu có ngoại lệ, phải được nêu rõ và giới hạn.

**Tình huống 4: CRL cache còn chữ ký hợp lệ nhưng đã quá hạn**

Một thiết bị ngoại tuyến có CRL được ký đúng nhưng `nextUpdate` đã qua. Thiết bị không thể tải CRL mới. Có thể tiếp tục dùng CRL cũ như thể nó còn mới không?

Không. Chữ ký hợp lệ chỉ bảo vệ dữ liệu, không làm dữ liệu trở nên mới. Thiết bị phải xử lý theo chính sách offline: từ chối, chuyển sang chế độ hạn chế hoặc áp dụng ngoại lệ có giới hạn đã được phê duyệt. Không được âm thầm kéo dài thời hạn cache.

**Tình huống 5: OCSP phản hồi revoked nhưng CRL cache chưa liệt kê**

OCSP responder trả revoked với chữ ký hợp lệ và serial number đúng. CRL cache của máy khách còn mới theo thời gian nhưng chưa có serial đó. Có nên chấp nhận vì CRL chưa liệt kê không?

Không. Phản hồi revoked hợp lệ là bằng chứng chứng chỉ đã bị thu hồi. Sự khác biệt giữa hai nguồn cần được điều tra, nhưng không nên bỏ qua trạng thái revoked đã xác minh để chấp nhận chứng chỉ.

**Tình huống 6: Phản hồi OCSP sai chữ ký trong lúc responder gặp sự cố**

Ứng dụng nhận phản hồi OCSP nhưng chữ ký không xác minh được. Đội vận hành nghi responder đang lỗi và muốn bật soft-fail. Có nên áp dụng soft-fail cho phản hồi này không?

Không nên coi phản hồi sai chữ ký là lỗi sẵn sàng thông thường. Phản hồi không đáng tin cậy phải bị loại bỏ. Nếu tổ chức có chính sách ngoại lệ cho việc không thể lấy được phản hồi hợp lệ, ngoại lệ đó phải được đánh giá và phê duyệt riêng, không được chấp nhận chính phản hồi sai chữ ký.

**Tình huống 7: Không có điểm phân phối CRL trong chứng chỉ**

Một chứng chỉ không có CRL Distribution Points và cũng không cung cấp AIA cho OCSP. Ứng dụng không biết lấy trạng thái từ đâu. Có thể ghi nhận chứng chỉ good không?

Không. Đây là trường hợp không có nguồn trạng thái được chỉ ra trong chứng chỉ. Tổ chức cần xác định có nguồn trạng thái nội bộ hoặc chính sách thay thế được phê duyệt hay không. Nếu không, trạng thái phải được ghi là không kiểm tra được, không phải good.

**Tình huống 8: Ngoại lệ soft-fail không tự tắt**

Một sự cố OCSP đã được khắc phục, nhưng cấu hình soft-fail vẫn được bật nhiều ngày sau đó. Điều gì cần làm?

Khôi phục chính sách bình thường, kiểm tra lại các credential và phiên được chấp nhận trong thời gian ngoại lệ, xác nhận nguồn trạng thái mới hoạt động và rà soát vì sao cơ chế tự hết hạn hoặc quy trình vận hành không đóng ngoại lệ.

## 25. Quy trình ra quyết định

Khi không kiểm tra được trạng thái chứng chỉ, hãy thực hiện theo trình tự:

1. **Nhận diện chứng chỉ:** xác định Issuer, serial number, loại credential và mục đích sử dụng.
2. **Lấy nguồn trạng thái:** kiểm tra CRL, OCSP, staple, cache hoặc nguồn nội bộ đã được phê duyệt.
3. **Xác minh nguồn:** kiểm tra chữ ký, responder được ủy quyền, phạm vi và định danh chứng chỉ.
4. **Đánh giá độ mới:** kiểm tra thisUpdate, nextUpdate, producedAt và giới hạn tuổi dữ liệu.
5. **Phân loại kết quả:** good, revoked, unknown, unavailable, stale, invalid hoặc không có nguồn.
6. **Áp dụng chính sách:** revoked và phản hồi không hợp lệ phải bị từ chối; trường hợp không xác định được xử lý theo hard-fail/soft-fail đã phê duyệt.
7. **Giới hạn ngoại lệ:** nếu soft-fail được phép, giới hạn thời gian, phạm vi, quyền và số lần; ghi nhận lý do.
8. **Áp dụng biện pháp bù trừ:** dùng token ngắn hạn, hạn chế thao tác, giám sát hoặc tái xác thực khi phù hợp.
9. **Phục hồi trạng thái:** thử lại nguồn dự phòng, làm mới cache và kiểm tra lại khi dịch vụ hoạt động.
10. **Kiểm toán:** lưu kết quả, chính sách đã áp dụng và các giao dịch xảy ra trong thời gian trạng thái không xác định.

Chính sách hard-fail và soft-fail là cách quản lý rủi ro khi không có đủ dữ liệu thu hồi. Hard-fail ưu tiên tránh chấp nhận credential chưa xác minh; soft-fail có thể duy trì hoạt động trong phạm vi ngoại lệ được kiểm soát. Trong cả hai trường hợp, hệ thống phải phân biệt rõ trạng thái revoked, good và unknown, xác minh độ mới và nguồn phản hồi, đồng thời không biến sự cố truy cập thành bằng chứng rằng chứng chỉ chưa bị thu hồi.
