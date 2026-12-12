# Từ chối máy khách thiếu chứng chỉ, sai mục đích hoặc không tương thích

Trong xác thực TLS hai chiều (mutual TLS, mTLS), máy chủ yêu cầu máy khách trình bày chứng chỉ số và chứng minh đang kiểm soát khóa riêng tương ứng. Máy chủ chỉ nên chấp nhận kết nối khi chứng chỉ đáp ứng chính sách tin cậy, đúng mục đích xác thực máy khách và tương thích với cơ chế mật mã được thương lượng. Nếu máy khách không gửi chứng chỉ, gửi chứng chỉ sai mục đích hoặc dùng chứng chỉ không tương thích, hệ thống cần từ chối theo chính sách đã định.

Việc từ chối phải diễn ra ở đúng lớp. Thiếu chứng chỉ trong một endpoint bắt buộc mTLS là lỗi xác thực ở quá trình bắt tay TLS. Chứng chỉ hợp lệ nhưng danh tính không có quyền gọi một chức năng là quyết định phân quyền ở tầng ứng dụng. Hai trường hợp có thể đều dẫn đến từ chối truy cập, nhưng nguyên nhân, cách xử lý và bằng chứng kiểm toán khác nhau.

Nội dung này trình bày các nguyên tắc xác thực chứng chỉ và triển khai mTLS ở mức bảo mật chung, độc lập với ngôn ngữ lập trình hoặc nền tảng triển khai.

## 1. mTLS yêu cầu điều gì ở máy khách?

Trong TLS có xác thực máy chủ thông thường, máy khách xác minh chứng chỉ máy chủ. Với mTLS, máy chủ cũng yêu cầu máy khách cung cấp chứng chỉ để xác minh danh tính phía gọi.

Ở mức khái quát, quá trình xác thực máy khách gồm các bước:

1. Máy chủ gửi yêu cầu chứng chỉ (CertificateRequest) trong quá trình bắt tay.
2. Máy khách chọn chứng chỉ phù hợp với yêu cầu, chính sách và các thuật toán được hỗ trợ.
3. Máy khách gửi chuỗi chứng chỉ cần thiết. Nếu không có chứng chỉ phù hợp, giao thức cho phép gửi thông điệp Certificate rỗng trong một số phiên bản và ngữ cảnh.
4. Máy khách chứng minh quyền kiểm soát khóa riêng tương ứng, thường bằng thông điệp CertificateVerify.
5. Máy chủ xác minh chuỗi tin cậy, thời hạn, trạng thái thu hồi, danh tính, mục đích sử dụng và bằng chứng khóa.
6. Nếu mọi điều kiện bắt buộc đạt, máy chủ gắn chứng chỉ với một danh tính (principal) để các bước tiếp theo áp dụng chính sách.

Chứng chỉ được gửi lên chỉ chứa khóa công khai và thông tin nhận diện. Nó không chứng minh người gửi đang kiểm soát khóa riêng. Bằng chứng chữ ký trong quá trình bắt tay mới xác nhận khả năng sử dụng khóa riêng tương ứng.

## 2. Phải phân biệt mTLS bắt buộc và mTLS tùy chọn

Trước khi xử lý trường hợp máy khách không gửi chứng chỉ, hệ thống cần xác định chính sách của endpoint hoặc dịch vụ.

### mTLS bắt buộc

Nếu endpoint chỉ dành cho máy khách đã xác thực bằng chứng chỉ, máy chủ phải từ chối kết nối khi máy khách không cung cấp chứng chỉ phù hợp. Không được âm thầm chuyển kết nối sang danh tính ẩn danh hoặc bỏ qua bước xác thực để duy trì kết nối.

Trong TLS 1.3, nếu máy chủ yêu cầu xác thực máy khách và nhận được Certificate rỗng, máy chủ có thể kết thúc bắt tay bằng cảnh báo `certificate_required`. Cách thể hiện lỗi cụ thể có thể khác theo phiên bản TLS và điểm phát hiện lỗi.

### mTLS tùy chọn

Một số dịch vụ cho phép cả máy khách có chứng chỉ và máy khách không có chứng chỉ. Trong trường hợp này, máy chủ có thể hoàn tất bắt tay khi máy khách không gửi chứng chỉ, nhưng kết nối đó phải được coi là chưa xác thực bằng chứng chỉ. Ứng dụng chỉ được cấp quyền cho các chức năng công khai hoặc ít nhạy cảm theo chính sách.

Không nên để một endpoint được mô tả là bắt buộc mTLS nhưng lại chấp nhận kết nối không có chứng chỉ do cấu hình xác thực tùy chọn. Nếu một dịch vụ có cả chế độ xác thực và ẩn danh, cần phân tách rõ endpoint, listener hoặc chính sách truy cập để tránh nhầm lẫn.

### Chứng chỉ được gửi nhưng không hợp lệ

Nếu máy khách đã gửi chứng chỉ nhưng chứng chỉ sai chuỗi, sai mục đích, hết hạn, bị thu hồi hoặc không tương thích, hệ thống không nên tự động coi máy khách như một kết nối ẩn danh. Việc bỏ qua chứng chỉ lỗi có thể che giấu cấu hình sai hoặc tạo đường vòng xác thực. Mặc định an toàn là từ chối; ngoại lệ phải được thiết kế rõ ràng và chỉ áp dụng cho endpoint thực sự cho phép chế độ ẩn danh.

## 3. Từ chối khi máy khách không gửi chứng chỉ

Máy khách có thể không gửi chứng chỉ vì nhiều nguyên nhân:

- Không có chứng chỉ được cấp cho danh tính hoặc thiết bị đó.
- Chứng chỉ có sẵn nhưng không phù hợp với CA, mục đích hoặc thuật toán mà máy chủ yêu cầu.
- Chứng chỉ chưa được cài đặt hoặc chưa được cung cấp cho thành phần thực hiện kết nối.
- Máy khách không có quyền truy cập khóa riêng hoặc không thể mở khóa để tạo bằng chứng.
- Cấu hình phía máy khách không bật lựa chọn chứng chỉ phù hợp.
- Máy chủ không yêu cầu chứng chỉ tại đúng endpoint hoặc trong đúng giai đoạn bắt tay.

Máy chủ cần phân biệt “không có chứng chỉ” với “có chứng chỉ nhưng không xác minh được”. Nếu bắt buộc mTLS, cả hai đều không được cấp quyền truy cập. Tuy nhiên, log và thông tin chẩn đoán nên ghi đúng nguyên nhân để nhóm vận hành xử lý: cấp chứng chỉ, cài đặt chuỗi, sửa cấu hình lựa chọn chứng chỉ hay khắc phục quyền truy cập khóa.

Trong TLS 1.3, khi máy khách không có chứng chỉ phù hợp với CertificateRequest, máy khách có thể gửi Certificate rỗng. Nếu chứng chỉ là bắt buộc, máy chủ kết thúc bắt tay với `certificate_required`. Ở các phiên bản hoặc cấu hình khác, máy khách có thể gửi thông điệp rỗng và máy chủ quyết định kết thúc bằng cảnh báo phù hợp. Không nên phụ thuộc vào một mã lỗi duy nhất cho mọi phiên bản.

## 4. Từ chối khi chứng chỉ sai mục đích EKU hoặc Key Usage

Chứng chỉ có thể được CA tin cậy ký và còn hạn nhưng vẫn không phù hợp để xác thực máy khách. Hai phần mở rộng cần kiểm tra là Extended Key Usage (EKU) và Key Usage (KU).

### Extended Key Usage

EKU xác định mục đích hoặc vai trò được phép của chứng chỉ. OID thường dùng cho xác thực máy khách TLS là:

`clientAuth` — `1.3.6.1.5.5.7.3.2`

Nếu EKU hiện diện nhưng chỉ liệt kê mục đích khác, chẳng hạn `serverAuth` (`1.3.6.1.5.5.7.3.1`), chứng chỉ không phù hợp với vai trò máy khách theo chính sách yêu cầu `clientAuth` và phải bị từ chối.

Nếu EKU không xuất hiện, không thể tự động kết luận rằng chứng chỉ luôn sai hoặc luôn được phép. Bên xác minh phải áp dụng hồ sơ chứng chỉ và chính sách của mình. Một hồ sơ mTLS nội bộ có thể yêu cầu EKU `clientAuth` phải hiện diện; khi đó chứng chỉ thiếu EKU bị từ chối theo hồ sơ.

### Key Usage

KU giới hạn loại thao tác mật mã mà khóa được phép thực hiện. Trong xác thực máy khách TLS dựa trên chữ ký, máy khách thường cần dùng khóa riêng để ký dữ liệu xác thực trong CertificateVerify. Nếu KU hiện diện nhưng không có `digitalSignature`, chứng chỉ không cho phép thao tác chữ ký cần thiết và phải bị từ chối.

Không nên suy ra yêu cầu KU chỉ từ loại khóa. Hãy xác định cơ chế xác thực và thao tác mật mã thực tế của phiên TLS. Nếu hồ sơ yêu cầu KU cụ thể mà chứng chỉ không có KU, xử lý theo chính sách của hồ sơ; nếu KU hiện diện nhưng thiếu bit bắt buộc, chứng chỉ không phù hợp với thao tác đó.

### Cả KU và EKU đều phải phù hợp

Khi cả hai phần mở rộng hiện diện, chúng phải cùng cho phép mục đích đang yêu cầu. EKU đúng không bù được KU sai; KU đúng cũng không bù được EKU sai.

| Tình huống | Đánh giá | Hành động |
| --- | --- | --- |
| EKU có `clientAuth`, KU có `digitalSignature`, các kiểm tra khác đạt | Phù hợp về mục đích và thao tác chữ ký | Tiếp tục xác minh |
| EKU chỉ có `serverAuth` | Sai vai trò máy khách | Từ chối chứng chỉ |
| KU hiện diện nhưng thiếu `digitalSignature` trong cơ chế cần CertificateVerify bằng chữ ký | Khóa không được phép thực hiện thao tác cần thiết | Từ chối chứng chỉ cho cơ chế đó |
| EKU vắng mặt nhưng hồ sơ bắt buộc `clientAuth` | Thiếu phần mở rộng bắt buộc | Từ chối theo chính sách |
| EKU đúng nhưng KU không phù hợp | Chỉ đạt điều kiện mục đích, không đạt điều kiện thao tác | Từ chối |

## 5. Từ chối khi chứng chỉ không tương thích

“Không tương thích” có thể chỉ nhiều vấn đề khác nhau. Máy chủ cần kiểm tra cả cấu trúc chứng chỉ, đường dẫn tin cậy và khả năng mật mã của phiên.

### Không tương thích về chuỗi tin cậy

- CA phát hành không nằm trong trust store được cấu hình.
- Máy khách không gửi đủ chứng chỉ trung gian và máy chủ không có nguồn bổ sung phù hợp.
- Chữ ký của chứng chỉ trung gian không hợp lệ.
- Chứng chỉ CA không đáp ứng Basic Constraints hoặc thiếu `keyCertSign` khi KU được áp dụng.
- Đường dẫn vi phạm giới hạn path length, Name Constraints hoặc chính sách chứng chỉ.

Các trường hợp này thường dẫn đến lỗi như `unknown_ca`, `bad_certificate` hoặc một cảnh báo xác minh chứng chỉ khác, tùy phiên bản và điểm phát hiện.

### Không tương thích về thời hạn hoặc trạng thái

- Chứng chỉ chưa đến `Not Before` hoặc đã qua `Not After`.
- Chứng chỉ đã bị thu hồi theo CRL, OCSP hoặc chính sách trạng thái nội bộ.
- CRL hoặc OCSP response không hợp lệ, không đúng phạm vi hoặc quá cũ theo chính sách.
- Đồng hồ hệ thống sai lệch làm kết quả đánh giá thời gian không đáng tin.

Chứng chỉ hết hạn hoặc bị thu hồi không thể được chấp nhận chỉ vì máy khách chứng minh được quyền kiểm soát khóa riêng.

### Không tương thích về danh tính

Chứng chỉ cần đại diện cho đúng máy khách hoặc dịch vụ được mong đợi. Tổ chức có thể dùng SAN, định danh URI, tên DNS, mã thiết bị hoặc thuộc tính khác theo hồ sơ. Nếu chứng chỉ thuộc một chủ thể khác, hoặc ánh xạ sang principal không được phép, kết nối phải bị từ chối theo chính sách.

Không nên chỉ dựa vào tên hiển thị hoặc một trường Subject chung chung để xác định danh tính. Cần dùng thuộc tính đã được xác minh và quy tắc ánh xạ rõ ràng, tránh hai chứng chỉ khác chủ thể bị ánh xạ nhầm vào cùng một danh tính.

### Không tương thích về thuật toán và kiểu chứng chỉ

Máy chủ và máy khách cần có khả năng sử dụng một cơ chế chữ ký tương thích. Chứng chỉ có thể không phù hợp nếu:

- Kiểu khóa công khai hoặc đường cong không được phiên TLS hay chính sách chấp nhận.
- Thuật toán chữ ký chứng chỉ hoặc thuật toán dùng trong CertificateVerify không được hỗ trợ.
- Tham số hoặc độ dài khóa không đáp ứng mức an toàn tối thiểu.
- Máy chủ yêu cầu một tập thuật toán chữ ký mà khóa trong chứng chỉ không thể sử dụng.
- Cấu trúc hoặc định dạng chứng chỉ không được triển khai hỗ trợ.

Trong một số trường hợp, máy khách không chọn chứng chỉ vì không tìm thấy chứng chỉ phù hợp với danh sách CA hoặc thuật toán máy chủ yêu cầu. Kết quả có thể là Certificate rỗng thay vì một chứng chỉ không hợp lệ được gửi lên.

## 6. Bằng chứng kiểm soát khóa riêng là điều kiện riêng

Ngay cả khi chứng chỉ có chuỗi tin cậy hợp lệ, đúng EKU/KU và tương thích với phiên, máy chủ vẫn cần xác minh máy khách kiểm soát khóa riêng tương ứng. Trong TLS, bằng chứng này thường được gửi trong CertificateVerify và được kiểm tra bằng khóa công khai trong chứng chỉ.

Các trường hợp phải từ chối gồm:

- Chữ ký CertificateVerify không hợp lệ.
- Máy khách không thể tạo chữ ký bằng khóa riêng tương ứng.
- Thuật toán chữ ký trong bằng chứng không phù hợp với tập thuật toán đã thương lượng.
- Bằng chứng không gắn với đúng transcript của quá trình bắt tay.

Không được chấp nhận chứng chỉ chỉ vì nó được gửi trong thông điệp Certificate. Nếu bỏ qua bước chứng minh khóa riêng, một bên có thể sao chép chứng chỉ công khai của chủ thể khác và cố mạo danh chủ thể đó.

## 7. Phân biệt lỗi xác thực và lỗi phân quyền

Kết quả xác minh chứng chỉ trả lời máy khách có được xác thực theo danh tính và chính sách tin cậy hay không. Sau đó, ứng dụng hoặc hệ thống kiểm soát truy cập mới quyết định principal được phép thực hiện hành động nào.

| Tình huống | Lớp quyết định | Hành động phù hợp |
| --- | --- | --- |
| Không gửi chứng chỉ trong endpoint bắt buộc mTLS | Xác thực TLS | Từ chối bắt tay |
| Chứng chỉ không có chuỗi tin cậy, hết hạn hoặc sai EKU/KU | Xác thực TLS | Từ chối chứng chỉ và kết nối theo chính sách |
| Chứng chỉ hợp lệ nhưng CertificateVerify sai | Chứng minh kiểm soát khóa trong TLS | Từ chối bắt tay |
| Chứng chỉ hợp lệ, danh tính được xác thực nhưng principal không có quyền gọi chức năng | Phân quyền ứng dụng | Từ chối thao tác, thường bằng phản hồi từ chối ở tầng ứng dụng |
| Endpoint cho phép ẩn danh và máy khách không gửi chứng chỉ | Chính sách xác thực tùy chọn | Chỉ cấp quyền công khai hoặc quyền đã quy định cho danh tính ẩn danh |

Ví dụ, một dịch vụ có thể xác thực thành công `inventory-reporting-service` bằng chứng chỉ máy khách hợp lệ. Tuy nhiên, principal này chỉ được phép đọc tồn kho, không được phép xóa mặt hàng. Yêu cầu xóa phải bị từ chối ở tầng phân quyền, dù bắt tay mTLS thành công.

Không nên dùng lỗi phân quyền để che giấu lỗi xác thực. Nếu endpoint yêu cầu mTLS, máy khách thiếu hoặc có chứng chỉ không hợp lệ phải bị từ chối ngay ở quá trình xác thực.

## 8. Các cảnh báo TLS thường gặp

TLS định nghĩa nhiều cảnh báo liên quan tới chứng chỉ. Tên và cách phát sinh cảnh báo phụ thuộc phiên bản giao thức, ngữ cảnh và điểm phát hiện lỗi. Một số cảnh báo thường gặp gồm:

| Alert | Ý nghĩa khái quát | Tình huống có thể gặp |
| --- | --- | --- |
| `certificate_required` | Không cung cấp chứng chỉ bắt buộc | TLS 1.3 server yêu cầu chứng chỉ máy khách nhưng nhận Certificate rỗng |
| `bad_certificate` | Chứng chỉ không hợp lệ hoặc không thể chấp nhận | Cấu trúc, chữ ký hoặc nội dung chứng chỉ có vấn đề |
| `unsupported_certificate` | Kiểu chứng chỉ không được hỗ trợ | Kiểu chứng chỉ hoặc cấu trúc không được bên nhận hỗ trợ |
| `certificate_expired` | Chứng chỉ hết hạn hoặc không nằm trong khoảng hiệu lực | Thời điểm xác minh nằm ngoài thời hạn chứng chỉ |
| `certificate_revoked` | Chứng chỉ đã bị thu hồi | Trạng thái thu hồi xác nhận chứng chỉ bị thu hồi |
| `unknown_ca` | Không tìm được CA tin cậy phù hợp | Chuỗi không kết thúc ở trust anchor được chấp nhận |
| `certificate_unknown` | Có vấn đề không xác định khác liên quan tới chứng chỉ | Chính sách hoặc thuộc tính chứng chỉ không được chấp nhận |
| `access_denied` | Chính sách không cho phép tiếp tục | Bên xác minh từ chối vì lý do chính sách |
| `handshake_failure` | Không thể hoàn tất bắt tay vì điều kiện bảo mật không đáp ứng | Không có cấu hình hoặc cơ chế tương thích |

Không phải mọi lỗi đều phải ánh xạ vào một alert riêng. Một số kiểm tra được thực hiện ở tầng ứng dụng sau khi bắt tay, và phản hồi từ chối có thể là phản hồi ứng dụng thay vì TLS alert. Log nên lưu nguyên nhân nội bộ chi tiết, còn thông tin gửi cho peer cần tránh tiết lộ quá mức cấu hình hoặc chính sách nhạy cảm.

## 9. Chính sách từ chối an toàn

Một chính sách mTLS rõ ràng nên xác định:

- Endpoint hoặc nhóm dịch vụ nào bắt buộc chứng chỉ máy khách.
- CA hoặc trust anchor nào được chấp nhận.
- Có yêu cầu EKU `clientAuth` phải hiện diện hay không.
- KU nào cần thiết cho cơ chế xác thực được sử dụng.
- Thuật toán, loại khóa, đường cong và độ dài khóa nào được chấp nhận.
- Thuộc tính danh tính nào được dùng để ánh xạ chứng chỉ thành principal.
- Cách kiểm tra thời hạn và trạng thái thu hồi.
- Hành vi khi thiếu chứng chỉ, chứng chỉ không hợp lệ hoặc nguồn trạng thái không khả dụng.
- Cách phân biệt principal đã xác thực nhưng không có quyền với máy khách chưa được xác thực.

Đối với endpoint bắt buộc mTLS, mặc định phải từ chối nếu không thể hoàn tất một trong các kiểm tra bắt buộc. Không được tự hạ cấp sang xác thực ẩn danh, bỏ qua xác minh CA, bỏ qua EKU/KU hoặc chấp nhận mọi chứng chỉ để khắc phục lỗi kết nối.

Nếu cần chế độ tùy chọn, hãy tách chính sách rõ ràng và giới hạn quyền của danh tính ẩn danh. Không nên suy ra chế độ tùy chọn từ việc máy khách gửi chứng chỉ lỗi.

## 10. Vận hành khi chứng chỉ máy khách bị từ chối

Từ chối đúng là cần thiết, nhưng hệ thống cũng phải cung cấp thông tin đủ để vận hành khắc phục. Nên phân loại nguyên nhân nội bộ:

- `NO_CLIENT_CERTIFICATE`: không nhận được chứng chỉ trong endpoint bắt buộc.
- `UNTRUSTED_CHAIN`: chuỗi không kết thúc tại trust anchor được chấp nhận.
- `INVALID_PURPOSE`: EKU không phù hợp hoặc thiếu mục đích bắt buộc.
- `INVALID_KEY_USAGE`: KU không cho phép thao tác mật mã cần thiết.
- `CERTIFICATE_EXPIRED` hoặc `CERTIFICATE_REVOKED`: chứng chỉ không còn được chấp nhận.
- `IDENTITY_MISMATCH`: danh tính chứng chỉ không khớp với chủ thể mong đợi.
- `UNSUPPORTED_ALGORITHM`: thuật toán hoặc kiểu khóa không tương thích.
- `PROOF_OF_POSSESSION_FAILED`: bằng chứng kiểm soát khóa riêng không hợp lệ.
- `AUTHORIZATION_DENIED`: danh tính đã xác thực nhưng không có quyền cho hành động.

Các mã trên là ví dụ phân loại log nội bộ, không phải mã lỗi giao thức bắt buộc. Nhật ký nên ghi thời điểm, endpoint, issuer, serial hoặc fingerprint phù hợp, loại kiểm tra thất bại và mã tương quan. Không ghi khóa riêng, bí mật phiên, mật khẩu mở khóa hoặc toàn bộ dữ liệu nhạy cảm trong quá trình bắt tay.

Khi chứng chỉ bị từ chối, quy trình khắc phục có thể là cấp chứng chỉ đúng mục đích, cài chuỗi trung gian còn thiếu, thay khóa hoặc thuật toán không tương thích, cập nhật trust store, kiểm tra trạng thái thu hồi hoặc sửa ánh xạ danh tính. Không sửa bằng cách tắt xác minh chứng chỉ.

## 11. Các lỗi cấu hình thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Endpoint được yêu cầu bắt buộc mTLS nhưng cấu hình cho phép không có chứng chỉ | Máy khách ẩn danh có thể thiết lập kết nối | Bật chính sách yêu cầu chứng chỉ tại đúng điểm kết thúc TLS và kiểm thử trường hợp Certificate rỗng |
| Chấp nhận chứng chỉ sai EKU | Chứng chỉ dành cho vai trò khác được dùng để xác thực máy khách | Kiểm tra `clientAuth` theo hồ sơ và chính sách |
| Bỏ qua KU khi cơ chế cần chữ ký | Khóa không được phép thực hiện thao tác vẫn được chấp nhận | Kiểm tra `digitalSignature` khi cần CertificateVerify bằng chữ ký |
| Chỉ kiểm tra chứng chỉ mà không xác minh CertificateVerify | Có thể chấp nhận bên không kiểm soát khóa riêng | Bắt buộc xác minh bằng chứng sở hữu khóa trong TLS |
| Chấp nhận mọi CA để khắc phục lỗi `unknown_ca` | Mở rộng miền tin cậy ngoài dự kiến | Cấu hình đúng trust anchor và chuỗi phát hành |
| Dùng thuật toán yếu hoặc không tương thích | Giảm mức an toàn hoặc không thể hoàn tất bắt tay | Chuẩn hóa tập thuật toán và tham số khóa được phép |
| Xem lỗi phân quyền là lỗi chứng chỉ | Cấp lại chứng chỉ không giải quyết quyền thiếu | Kiểm tra principal và chính sách tài nguyên ở tầng ứng dụng |
| Chuyển kết nối mTLS thành ẩn danh khi chứng chỉ lỗi | Tạo đường vòng xác thực | Từ chối chứng chỉ lỗi; chỉ cho phép ẩn danh ở endpoint có chính sách riêng |
| Tin vào thông tin chứng chỉ do client tự gửi ở tầng ứng dụng | Client có thể giả mạo danh tính nếu proxy không xác minh | Chỉ tin danh tính do điểm kết thúc TLS xác minh và truyền qua kênh nội bộ được bảo vệ |

## 12. Trường hợp kiểm thử nên có

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Máy khách không gửi chứng chỉ tới endpoint bắt buộc mTLS | Bắt tay bị từ chối |
| Máy khách không gửi chứng chỉ tới endpoint mTLS tùy chọn | Chỉ được xử lý như danh tính chưa xác thực và nhận quyền giới hạn |
| Máy khách gửi chứng chỉ do CA không tin cậy phát hành | Từ chối xác thực |
| Máy khách gửi chứng chỉ hết hạn hoặc chưa có hiệu lực | Từ chối |
| Chứng chỉ máy khách đã bị thu hồi | Từ chối theo chính sách trạng thái |
| EKU chỉ có `serverAuth` trong hồ sơ yêu cầu `clientAuth` | Từ chối do sai mục đích |
| EKU vắng mặt trong khi hồ sơ bắt buộc EKU | Từ chối theo chính sách |
| KU hiện diện nhưng thiếu `digitalSignature` trong cơ chế cần chữ ký | Từ chối do thao tác khóa không được phép |
| Chứng chỉ có KU/EKU phù hợp nhưng tên hoặc định danh subject không khớp | Từ chối do sai danh tính |
| Thuật toán chữ ký hoặc kiểu khóa không được hỗ trợ | Từ chối hoặc không chọn chứng chỉ phù hợp; không hạ cấp ngoài chính sách |
| CertificateVerify sai hoặc không chứng minh được khóa riêng | Từ chối bắt tay |
| Chuỗi thiếu CA trung gian cần thiết | Không chấp nhận đường dẫn nếu không thể xây dựng chuỗi hợp lệ |
| Chứng chỉ hợp lệ nhưng principal không có quyền gọi API | Bắt tay có thể thành công; thao tác bị từ chối ở tầng phân quyền |
| Proxy kết thúc TLS chuyển danh tính tới dịch vụ phía sau | Dịch vụ chỉ tin thông tin được proxy xác minh và truyền qua kênh bảo vệ |
| Máy khách gửi chứng chỉ lỗi trên endpoint tùy chọn | Không tự động coi là ẩn danh nếu chính sách yêu cầu từ chối chứng chỉ không hợp lệ |

Kiểm thử cần bao gồm cả kết quả bắt tay và quyền truy cập sau bắt tay. Với mỗi trường hợp, ghi nhận lớp từ chối, nguyên nhân nội bộ và trạng thái kết nối. Không chỉ xác nhận client nhận một lỗi chung; cần chứng minh endpoint bắt buộc không cấp phiên cho máy khách thiếu hoặc có chứng chỉ không hợp lệ.

## 13. Danh sách kiểm tra trước khi triển khai

- [ ] Đã phân loại endpoint bắt buộc mTLS và endpoint cho phép ẩn danh hoặc xác thực tùy chọn.
- [ ] Máy chủ gửi yêu cầu chứng chỉ tại đúng điểm kết thúc TLS.
- [ ] Máy khách thiếu chứng chỉ bị từ chối ở endpoint bắt buộc.
- [ ] Chứng chỉ máy khách được xác minh tới trust anchor được cấu hình.
- [ ] Thời hạn, trạng thái thu hồi, danh tính và ràng buộc CA được kiểm tra.
- [ ] EKU đáp ứng mục đích `clientAuth` theo hồ sơ áp dụng.
- [ ] KU cho phép thao tác mật mã thực tế, bao gồm `digitalSignature` khi cần chữ ký xác thực.
- [ ] Thuật toán, loại khóa và tham số đáp ứng chính sách tương thích.
- [ ] CertificateVerify được xác minh để chứng minh kiểm soát khóa riêng.
- [ ] Danh tính chứng chỉ được ánh xạ thành principal theo quy tắc rõ ràng.
- [ ] Phân quyền ứng dụng được kiểm tra riêng sau xác thực.
- [ ] Lỗi được ghi nhận đủ chi tiết nhưng không làm lộ bí mật hoặc cấu hình nhạy cảm.
- [ ] Không có đường hạ cấp ngoài ý muốn từ mTLS bắt buộc sang kết nối ẩn danh.
- [ ] Đã kiểm thử các trường hợp thiếu chứng chỉ, sai mục đích, không tương thích và lỗi quyền.

## Ghi nhớ

- mTLS bắt buộc phải từ chối máy khách không gửi chứng chỉ phù hợp; không tự động hạ cấp sang ẩn danh.
- Chứng chỉ được gửi lên chưa chứng minh quyền kiểm soát khóa riêng; TLS cần xác minh CertificateVerify.
- EKU phải phù hợp vai trò xác thực máy khách (`clientAuth`) theo hồ sơ; KU phải cho phép thao tác mật mã thực tế.
- Chuỗi tin cậy, thời hạn, thu hồi, danh tính và tương thích thuật toán đều là điều kiện riêng cần kiểm tra.
- Chứng chỉ hợp lệ nhưng principal thiếu quyền là lỗi phân quyền ứng dụng, khác với lỗi xác thực TLS.
- Cảnh báo TLS cụ thể phụ thuộc phiên bản và điểm phát hiện; log nội bộ cần lưu nguyên nhân chính xác.
- Từ chối đúng chính sách và cung cấp chẩn đoán rõ ràng giúp hệ thống vừa an toàn vừa vận hành được.
