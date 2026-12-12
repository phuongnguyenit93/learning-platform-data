# mTLS giữa dịch vụ và quản lý danh tính khối lượng công việc

Trong một hệ thống phân tán, các dịch vụ thường gọi lẫn nhau qua mạng nội bộ, mạng đám mây hoặc kết nối giữa nhiều tổ chức. Chỉ dựa vào địa chỉ IP, tên máy hoặc vị trí mạng để nhận diện bên gọi là chưa đủ: địa chỉ có thể thay đổi, workload có thể được di chuyển, và nhiều thành phần có thể cùng nằm trong một mạng được xem là nội bộ. Mutual TLS (mTLS) giúp hai đầu kết nối xác thực lẫn nhau bằng chứng chỉ số, đồng thời thiết lập kênh truyền được bảo vệ.

Để mTLS hoạt động an toàn ở quy mô lớn, mỗi dịch vụ cần một danh tính workload được quản lý xuyên suốt vòng đời. Danh tính này phải được cấp cho đúng workload, gắn với khóa riêng được bảo vệ, có thời hạn phù hợp, được xoay vòng và thu hồi khi cần. Bên nhận cần xác minh chứng chỉ, ánh xạ danh tính đã xác thực sang principal nội bộ, rồi áp dụng chính sách phân quyền cho hành động cụ thể.

Bài học này trình bày cách thiết kế mTLS giữa dịch vụ, quản lý danh tính workload, phân phối chứng chỉ và trust bundle, kiểm soát truy cập, liên kết miền tin cậy và vận hành trong môi trường phân tán. Nội dung tập trung vào nguyên tắc bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Vì sao dịch vụ cần danh tính riêng?

Một workload là một thành phần phần mềm đang thực hiện công việc, chẳng hạn dịch vụ thanh toán, bộ xử lý báo cáo, tác nhân quản lý thiết bị hoặc một tiến trình nền. Workload có thể được tạo, dừng, nhân bản, di chuyển hoặc thay thế thường xuyên. Địa chỉ mạng và máy chủ chạy nó không nhất thiết là định danh ổn định.

Nếu hệ thống chỉ tin một dải địa chỉ nội bộ, bất kỳ thành phần nào có thể xuất hiện trong dải đó đều có thể được xem là đáng tin. Khi một máy chủ hoặc workload bị xâm phạm, kẻ tấn công có thể lợi dụng vị trí mạng để giả mạo dịch vụ khác hoặc di chuyển ngang giữa các thành phần.

Danh tính workload cho phép hệ thống trả lời rõ hơn:

- Workload nào đang kết nối?
- Danh tính đó được cấp bởi miền tin cậy nào?
- Nó có được phép gọi dịch vụ đích không?
- Nó được phép thực hiện hành động nào trên dịch vụ đích?
- Chứng chỉ và khóa của workload còn hợp lệ không?
- Có thể thu hồi hoặc giới hạn danh tính đó mà không ảnh hưởng toàn bộ hệ thống không?

Danh tính workload nên đại diện cho vai trò hoặc chủ thể phần mềm đã được đăng ký, không phụ thuộc vào địa chỉ IP tạm thời, tên máy vật lý hoặc vị trí triển khai hiện tại.

### Danh tính mạng và danh tính workload

| Thuộc tính | Địa chỉ mạng | Danh tính workload |
|---|---|---|
| Mục đích | Định tuyến gói tin đến điểm cuối | Nhận diện chủ thể phần mềm |
| Tính ổn định | Có thể đổi khi triển khai hoặc mở rộng | Có thể giữ ổn định qua nhiều lần thay thế instance nếu cùng chủ thể được quản lý |
| Bằng chứng | Thông tin định tuyến và cấu hình mạng | Chứng chỉ, khóa riêng và chuỗi tin cậy |
| Phạm vi sử dụng | Kết nối mạng | Xác thực và làm đầu vào cho phân quyền |
| Giới hạn | Không tự chứng minh dịch vụ nào đang chạy tại địa chỉ | Không tự chứng minh mọi hành động của workload đều được phép |

Địa chỉ mạng vẫn cần thiết cho kết nối và kiểm soát lớp mạng. Tuy nhiên, nó không nên là bằng chứng duy nhất để quyết định danh tính hoặc quyền truy cập của một dịch vụ.

## 2. mTLS giữa dịch vụ hoạt động như thế nào?

TLS thông thường thường xác thực máy chủ với máy khách. Trong mTLS, hai phía đều trình bày chứng chỉ theo yêu cầu và chứng minh quyền kiểm soát khóa riêng tương ứng. Sau khi xác thực thành công, hai bên có thể dùng các khóa phiên được thiết lập trong bắt tay để bảo vệ dữ liệu.

~~~text
Dịch vụ A                                      Dịch vụ B
   |                                               |
   |------------- ClientHello -------------------->|
   |                                               |
   |<------------ ServerHello ---------------------|
   |<------------ Certificate (B) -----------------|
   |<------------ CertificateVerify (B) -----------|
   |<------------ CertificateRequest --------------|
   |<------------ Finished ------------------------|
   |                                               |
   | Kiểm tra danh tính và chứng chỉ B             |
   |                                               |
   |------------- Certificate (A) ---------------->|
   |------------- CertificateVerify (A) ---------->|
   |------------- Finished ------------------------>|
   |                                               |
   | B kiểm tra danh tính và chứng chỉ A           |
   |                                               |
   |========== Kênh mTLS được thiết lập ===========|
   |                                               |
   |======= Trao đổi dữ liệu ứng dụng =============|
~~~

Sơ đồ mô tả luồng khái quát của một phiên TLS có xác thực hai phía; thứ tự thông điệp cụ thể phụ thuộc phiên bản TLS và cách yêu cầu chứng chỉ. Các điểm cốt lõi:

1. Hai bên thương lượng tham số TLS và thiết lập bí mật phiên.
2. Bên được xác thực trình chuỗi chứng chỉ.
3. Bên xác thực xây dựng đường dẫn, kiểm tra danh tính, thời hạn, trạng thái và chính sách.
4. Bên được xác thực chứng minh quyền kiểm soát khóa riêng bằng thông điệp xác thực bắt tay.
5. Mỗi phía chỉ tiếp tục khi mọi kiểm tra bắt buộc đều thành công.
6. Dữ liệu ứng dụng được truyền qua kênh TLS đã thiết lập.

mTLS bảo vệ tính bí mật và toàn vẹn của dữ liệu trên kênh, đồng thời xác thực danh tính hai đầu theo chính sách. Nó không tự quyết định dịch vụ A được phép đọc hoặc sửa tài nguyên nào của dịch vụ B. Phân quyền ứng dụng vẫn là một bước riêng.

## 3. Danh tính workload cần có cấu trúc và phạm vi

Một định danh workload nên duy nhất trong miền tin cậy của nó, có ý nghĩa ổn định và được quản lý bởi một tổ chức hoặc hệ thống cấp danh tính.

Ví dụ một URI danh tính theo hồ sơ workload:

~~~text
spiffe://trust.example/ns/payments/sa/processor
~~~

Ví dụ này có thể được phân tích thành:

- Scheme: spiffe.
- Trust domain: trust.example.
- Namespace: payments.
- Service account hoặc vai trò: processor.

Một danh tính khác có thể đại diện cho workload báo cáo:

~~~text
spiffe://trust.example/ns/analytics/sa/report-reader
~~~

Hai workload có thể chạy trên cùng máy chủ hoặc cùng cụm mạng nhưng vẫn có danh tính khác nhau. Điều đó giúp bên nhận áp dụng quyền riêng cho từng workload thay vì tin toàn bộ máy chủ hoặc mạng.

### Các thuộc tính của một danh tính tốt

- **Duy nhất:** không trùng với danh tính khác trong cùng namespace.
- **Có chủ sở hữu:** biết đơn vị hoặc quy trình nào chịu trách nhiệm cấp và thu hồi.
- **Có mục đích:** thể hiện vai trò workload đủ rõ để ánh xạ sang chính sách.
- **Ổn định có kiểm soát:** có thể giữ qua thay thế instance, nhưng có quy trình đổi danh tính khi vai trò hoặc chủ sở hữu thay đổi.
- **Có thể xác minh:** được chứng minh bằng chứng chỉ và khóa thuộc miền tin cậy được chấp nhận.
- **Có vòng đời:** được cấp, gia hạn, xoay vòng, thu hồi và loại bỏ theo quy trình.

Không nên nhúng bí mật, mật khẩu hoặc thông tin xác thực dài hạn vào chuỗi định danh. Định danh là tên của chủ thể; khóa riêng là vật liệu mật mã chứng minh quyền kiểm soát danh tính đó.

## 4. Cấp danh tính workload và phát hành chứng chỉ

Một hệ thống quản lý danh tính workload cần xác định workload nào được phép nhận danh tính nào. Không nên cho workload tự khai báo một URI tùy ý rồi tự nhận chứng chỉ cho URI đó.

Quy trình cấp danh tính khái quát:

1. **Đăng ký workload:** xác định workload, chủ sở hữu, môi trường, vai trò và phạm vi hoạt động.
2. **Xác minh nguồn chạy:** xác nhận workload đang chạy trong môi trường được quản lý, dựa trên bằng chứng máy chủ, thiết bị, tài khoản hoặc cơ chế attestation phù hợp.
3. **Xác định danh tính:** chọn principal và namespace theo hồ sơ được phê duyệt.
4. **Tạo khóa:** tạo cặp khóa trong vùng bảo vệ phù hợp; khóa riêng không rời khỏi nơi kiểm soát nếu chính sách yêu cầu.
5. **Tạo yêu cầu chứng chỉ:** gửi khóa công khai và định danh dự kiến đến dịch vụ cấp phát.
6. **Xác minh và phê duyệt:** kiểm tra workload có quyền nhận danh tính và hồ sơ chứng chỉ đó không.
7. **Phát hành:** CA ký chứng chỉ với SAN và thuộc tính theo hồ sơ.
8. **Phân phối:** cung cấp chứng chỉ, intermediate và trust bundle cần thiết cho workload.
9. **Theo dõi:** ghi nhận chủ sở hữu, thời hạn, trạng thái, lần cấp và thông tin xoay vòng.

### Attestation và enrollment

Attestation là quá trình thu thập và đánh giá bằng chứng về môi trường hoặc workload trước khi cấp danh tính. Tùy mô hình, bằng chứng có thể liên quan đến thiết bị, máy chủ, tài khoản quản lý, thuộc tính phần cứng hoặc trạng thái workload.

Attestation trả lời câu hỏi “workload này có đang chạy trong môi trường được phép và có đáp ứng điều kiện đăng ký không?”. Enrollment là quá trình gửi yêu cầu và nhận chứng chỉ sau khi các điều kiện xác minh được đáp ứng.

Không nên coi việc workload có thể kết nối đến dịch vụ cấp phát là bằng chứng đủ để cấp mọi danh tính. Dịch vụ cấp phát phải xác minh quyền yêu cầu và giới hạn SAN, trust domain, thời hạn cùng mục đích chứng chỉ.

## 5. SPIFFE, SVID và trust bundle

SPIFFE (Secure Production Identity Framework for Everyone) là một đặc tả mở cho danh tính workload. Nó định nghĩa cách biểu diễn danh tính và cách phân phối thông tin xác thực cho workload trong môi trường phân tán.

Các khái niệm chính:

- **SPIFFE ID:** định danh duy nhất của workload trong một trust domain, thường được biểu diễn bằng URI.
- **X.509-SVID:** chứng chỉ X.509 mang SPIFFE ID trong SAN URI, được dùng để xác thực workload qua TLS.
- **Trust bundle:** tập thông tin tin cậy, thường gồm CA certificate cần thiết để xác minh X.509-SVID trong một trust domain.
- **Trust domain:** phạm vi quản trị danh tính và niềm tin, có định danh riêng.

Một triển khai SPIFFE thường có thành phần quản lý danh tính, thành phần xác minh môi trường/workload và thành phần phân phối SVID cùng trust bundle đến workload. SPIRE là một triển khai phổ biến của đặc tả SPIFFE, cung cấp dịch vụ quản lý danh tính và attestation.

Các khái niệm này có thể được áp dụng để thiết kế mô hình danh tính workload ngay cả khi tổ chức dùng một hệ thống PKI hoặc cơ chế cấp phát khác. Điều quan trọng là định danh có cấu trúc, nguồn cấp được xác minh, trust bundle được quản lý và vòng đời được tự động hóa.

### Trust bundle không phải danh sách mọi chứng chỉ leaf

Trust bundle thường chứa CA hoặc thông tin trust anchor cần thiết để xác minh danh tính thuộc trust domain. Chứng chỉ leaf của từng workload được phân phối cho workload đó hoặc được trình bày trong phiên TLS.

Không nên đưa mọi chứng chỉ leaf vào trust bundle để biến chúng thành trust anchor. Cần giữ rõ ranh giới giữa CA được tin cậy và danh tính workload được CA cấp.

## 6. Xác minh danh tính peer sau khi bắt tay

Khi một dịch vụ nhận chứng chỉ của peer, xác minh đường dẫn chứng chỉ là điều kiện cần nhưng chưa đủ. Dịch vụ cần xác định principal mà chứng chỉ đại diện.

Quy trình xác minh:

1. Phân tích chứng chỉ X.509 và các intermediate được trình bày.
2. Xây dựng đường dẫn đến trust anchor thuộc trust domain được chấp nhận.
3. Xác minh chữ ký, Basic Constraints, Name Constraints và các ràng buộc CA.
4. Kiểm tra thời hạn, trạng thái thu hồi, thuật toán và tham số khóa.
5. Kiểm tra EKU và Key Usage cho vai trò xác thực workload.
6. Đọc SAN URI hoặc loại định danh được hồ sơ quy định.
7. Chuẩn hóa và ánh xạ định danh sang principal nội bộ.
8. Xác minh bằng chứng sở hữu khóa riêng trong phiên TLS.
9. Áp dụng chính sách phân quyền cho principal và hành động yêu cầu.

### Ánh xạ danh tính không nên dựa trên địa chỉ IP

Một workload có thể được tạo lại ở máy chủ khác, nhận địa chỉ IP khác hoặc đi qua proxy. Nếu quyền truy cập được gắn với IP, việc di chuyển có thể làm workload mất quyền hoặc một workload khác nhận nhầm quyền.

Ánh xạ nên dựa trên định danh đã xác minh trong chứng chỉ và namespace được quản lý. Địa chỉ IP vẫn có thể được dùng như một tín hiệu bổ sung để phát hiện bất thường, nhưng không thay thế principal.

### Xác thực không đồng nghĩa phân quyền

Ví dụ, chứng chỉ có thể xác nhận peer là:

spiffe://trust.example/ns/payments/sa/processor

Dịch vụ đích có thể cho phép principal đó gửi yêu cầu xử lý thanh toán, nhưng chỉ với một tập hành động, loại giao dịch hoặc hạn mức đã định nghĩa. Nó không nên mặc nhiên cho phép principal đọc dữ liệu nhân sự hoặc thay đổi cấu hình bảo mật.

## 7. Thiết kế chính sách truy cập giữa các dịch vụ

Chính sách mTLS nên xác định rõ ai được gọi ai và được làm gì. Tránh chính sách kiểu “mọi chứng chỉ hợp lệ đều được truy cập mọi API”.

Một quy tắc truy cập có thể xem xét:

- **Principal nguồn:** danh tính workload đã xác minh.
- **Dịch vụ đích:** workload hoặc tài nguyên đang nhận yêu cầu.
- **Hành động:** đọc, ghi, gửi lệnh, phê duyệt hoặc thao tác quản trị.
- **Tài nguyên:** dữ liệu, đối tượng hoặc endpoint cụ thể.
- **Ngữ cảnh:** môi trường, tenant, thời điểm hoặc mức rủi ro.
- **Điều kiện bổ sung:** trạng thái chứng chỉ, thuộc tính workload hoặc yêu cầu phê duyệt.

Ví dụ chính sách:

| Principal nguồn | Dịch vụ đích | Hành động | Quyết định |
|---|---|---|---|
| payments/processor | Payment Ledger | Ghi giao dịch đã xác minh | Cho phép |
| payments/processor | Employee Records | Đọc hồ sơ nhân sự | Từ chối |
| analytics/report-reader | Reporting Store | Đọc dữ liệu báo cáo | Cho phép |
| analytics/report-reader | Payment Ledger | Sửa giao dịch | Từ chối |

Danh tính chỉ là đầu vào của chính sách. Quyết định cần tính đến hành động và tài nguyên cụ thể.

### Nguyên tắc quyền tối thiểu

- Cấp danh tính riêng cho từng workload hoặc nhóm có cùng ranh giới tin cậy.
- Tránh chia sẻ cùng khóa và chứng chỉ giữa các dịch vụ độc lập.
- Chỉ cấp quyền gọi những dịch vụ cần thiết.
- Giới hạn quyền theo hành động và tài nguyên.
- Tách quyền vận hành, cấp chứng chỉ và phê duyệt chính sách.
- Rà soát quyền khi workload đổi chủ sở hữu, vai trò hoặc môi trường.

## 8. Các mô hình triển khai mTLS

Có nhiều cách đưa mTLS vào giao tiếp giữa dịch vụ. Việc lựa chọn phụ thuộc kiến trúc, khả năng kiểm soát khóa, yêu cầu hiệu năng và cách tổ chức vận hành.

### mTLS trực tiếp giữa hai dịch vụ

Mỗi dịch vụ tự quản lý chứng chỉ, khóa riêng, trust bundle và xác minh peer. Mô hình này tạo ranh giới rõ nhưng yêu cầu từng dịch vụ tích hợp đúng quy trình TLS, cập nhật chứng chỉ và xử lý lỗi.

Phù hợp khi số lượng dịch vụ vừa phải, có khả năng quản lý mật mã nhất quán hoặc cần kiểm soát xác thực ở sát ứng dụng.

### Proxy hoặc sidecar đại diện cho workload

Một thành phần proxy gần workload có thể đảm nhiệm bắt tay mTLS, lấy chứng chỉ, xác minh peer và chuyển tiếp danh tính đã xác thực tới dịch vụ. Điều này giúp chuẩn hóa chính sách trên nhiều workload.

Ranh giới tin cậy cần được thiết kế cẩn thận:

- Proxy phải được gắn với đúng workload.
- Kênh giữa proxy và ứng dụng cục bộ phải được bảo vệ.
- Ứng dụng không được tin một header danh tính do nguồn không xác thực tự gửi.
- Proxy phải truyền principal và kết quả xác thực theo một hợp đồng đáng tin.
- Quyền quản trị proxy và quyền cấp danh tính phải được kiểm soát.

### Gateway hoặc điểm kết nối tập trung

Gateway có thể kết thúc mTLS ở ranh giới một vùng mạng hoặc một nhóm dịch vụ. Mô hình này thuận tiện cho kết nối đối tác hoặc hệ thống cũ, nhưng có thể làm mất xác thực đầu cuối nếu phần bên trong không có cơ chế bảo vệ tương ứng.

Nếu gateway kết thúc TLS, dịch vụ phía sau cần biết danh tính peer đã được gateway xác minh bằng cách nào và phải có kênh tin cậy giữa gateway với dịch vụ. Không được chấp nhận metadata danh tính từ một kết nối mà bất kỳ thành phần nào cũng có thể giả mạo.

### So sánh các mô hình

| Mô hình | Ưu điểm | Điểm cần kiểm soát |
|---|---|---|
| TLS trực tiếp tại dịch vụ | Xác thực sát điểm sử dụng, ít lớp trung gian | Mỗi dịch vụ phải quản lý chứng chỉ và chính sách nhất quán |
| Proxy/sidecar | Tập trung hóa cấp chứng chỉ, xoay vòng và chính sách truyền tải | Bảo vệ proxy, kênh cục bộ và metadata danh tính |
| Gateway | Thuận tiện tại ranh giới và tích hợp đối tác | Rủi ro mất xác thực đầu cuối và phụ thuộc điểm tập trung |

Không có mô hình nào tự động an toàn hơn trong mọi trường hợp. Cần xác định nơi kết thúc TLS, nơi thực hiện phân quyền và cách danh tính được chuyển qua từng ranh giới.

## 9. Xoay vòng chứng chỉ và khóa workload

Workload có thể tồn tại ngắn hoặc dài hạn. Chứng chỉ workload nên có thời hạn phù hợp với rủi ro và khả năng tự động gia hạn. Chứng chỉ ngắn hạn giúp giảm thời gian một thông tin xác thực bị lộ có thể được sử dụng, nhưng đòi hỏi hệ thống cấp phát và phân phối có độ sẵn sàng tốt.

Quy trình xoay vòng:

1. Theo dõi thời hạn chứng chỉ đang sử dụng.
2. Bắt đầu cấp lại trước khi chứng chỉ cũ hết hạn.
3. Tạo cặp khóa mới theo chính sách.
4. Xác minh workload vẫn có quyền nhận cùng danh tính.
5. Nhận chứng chỉ mới và kiểm tra SAN, EKU, thời hạn cùng đường dẫn.
6. Cập nhật chứng chỉ đang dùng theo cách có thể khôi phục.
7. Xác minh các kết nối mới hoạt động bằng chứng chỉ mới.
8. Thu hồi hoặc loại bỏ chứng chỉ cũ theo chính sách.
9. Ghi nhận kết quả và cảnh báo nếu xoay vòng thất bại.

Không nên chờ tới sát thời điểm hết hạn mới bắt đầu. Cần có thời gian dự phòng cho lỗi CA, lỗi phân phối, sai cấu hình trust bundle hoặc sự cố mạng.

### Chứng chỉ ngắn hạn không thay thế thu hồi

Thời hạn ngắn làm giảm cửa sổ rủi ro nhưng không giải quyết mọi sự cố. Nếu khóa bị lộ, danh tính cần bị thu hồi hoặc vô hiệu hóa theo quy trình; không nên chờ chứng chỉ tự hết hạn khi mức độ ảnh hưởng cao.

Ngược lại, nếu hệ thống cấp phát hoặc phân phối bị lỗi, chứng chỉ ngắn hạn có thể hết hạn hàng loạt. Cần giám sát thời gian còn lại, tỷ lệ gia hạn thành công và độ sẵn sàng của dịch vụ cấp phát.

## 10. Phân phối và cập nhật trust bundle

Trust bundle là một phần quan trọng của hệ thống mTLS. Nếu máy khách hoặc máy chủ không có CA phù hợp, đường dẫn chứng chỉ sẽ thất bại. Nếu trust bundle chứa CA không cần thiết hoặc đã bị xâm phạm, phạm vi danh tính được chấp nhận có thể rộng hơn dự kiến.

Quy trình phân phối cần:

- Xác minh nguồn và tính toàn vẹn của trust bundle.
- Gắn bundle với trust domain và mục đích sử dụng rõ ràng.
- Có phiên bản hoặc mã định danh để xác định bản đang được dùng.
- Phân phối qua kênh quản trị được bảo vệ.
- Hỗ trợ cập nhật và loại bỏ CA theo kế hoạch.
- Theo dõi workload nào đã nhận phiên bản mới.
- Có cảnh báo khi bundle hết hạn, thiếu CA hoặc không cập nhật được.

### Xoay vòng CA

Khi thay CA hoặc khóa CA, có thể cần giai đoạn chuyển tiếp để các peer nhận CA mới trước khi chứng chỉ mới được sử dụng. Nếu chính sách cho phép tin đồng thời CA cũ và mới, khoảng thời gian này cần được giới hạn và theo dõi. Sau khi mọi workload đã chuyển đổi, CA cũ phải được loại bỏ khỏi trust bundle.

Nếu CA bị xâm phạm, quy trình khẩn cấp có thể cần loại bỏ trust anchor ngay và cấp lại danh tính qua một miền tin cậy mới. Điều này có thể gây gián đoạn, vì vậy cần chuẩn bị trước phương án thu hồi, cập nhật và khôi phục.

## 11. Liên kết giữa các trust domain

Trong môi trường nhiều tổ chức hoặc nhiều vùng quản trị, một workload có thể cần giao tiếp với workload thuộc trust domain khác. Không nên mặc định mọi trust domain đều tin nhau.

Federation là cơ chế thiết lập niềm tin có giới hạn giữa các miền. Một miền có thể công bố trust bundle và quy tắc để miền khác xác minh danh tính được cấp trong miền đó.

Trước khi thiết lập federation, cần xác định:

- Hai miền có mục đích hợp tác và chủ sở hữu rõ ràng không?
- Những CA hoặc trust anchor nào được chấp nhận?
- Những namespace hoặc loại workload nào được phép liên lạc?
- Danh tính từ miền bên ngoài được ánh xạ sang principal nào ở miền nhận?
- Có cần giới hạn theo hành động, tài nguyên hoặc tenant không?
- Cách thu hồi trust khi quan hệ hợp tác kết thúc hoặc một miền bị xâm phạm?

Không nên chỉ thêm toàn bộ trust bundle của miền đối tác vào kho tin cậy chung. Có thể cần trust bundle riêng cho dịch vụ hoặc quan hệ liên kết cụ thể, cùng chính sách ánh xạ danh tính rõ ràng.

### Ví dụ federation

~~~text
Trust Domain A                     Trust Domain B
     |                                  |
     | workload A                       | workload B
     | X.509-SVID                       | X.509-SVID
     |                                  |
     v                                  v
Bundle A --------------------------> Bundle B
     |                                  |
     +---------- Trust policy ----------+
                  |
                  v
        Dịch vụ B xác minh danh tính A
        và chỉ cho phép API được phê duyệt
~~~

Federation giúp hai miền xác minh danh tính của nhau theo chính sách đã thỏa thuận. Nó không có nghĩa mọi workload ở miền A được quyền truy cập mọi dịch vụ ở miền B.

## 12. Bảo vệ khóa và chống giả mạo danh tính workload

Khóa riêng workload là bằng chứng mật mã quan trọng. Nếu nhiều workload chia sẻ cùng một khóa, việc xác định chủ thể thực sự sử dụng khóa sẽ khó khăn và một sự cố có thể ảnh hưởng nhiều dịch vụ.

Các biện pháp:

- Tạo khóa riêng theo workload hoặc ranh giới chia sẻ đã được phê duyệt.
- Ưu tiên tạo và lưu khóa trong vùng bảo vệ phù hợp.
- Giới hạn danh tính được phép yêu cầu thao tác với khóa.
- Không đóng gói khóa riêng dài hạn vào ảnh triển khai, tệp cấu hình chung hoặc kho mã.
- Hạn chế quyền đọc và sao chép vật liệu khóa.
- Xoay vòng khóa khi thay đổi chủ sở hữu, môi trường hoặc khi có dấu hiệu lộ.
- Có quy trình thu hồi nhanh chứng chỉ và vô hiệu hóa danh tính.
- Ghi log việc cấp phát, gia hạn, sử dụng, thu hồi và thay đổi trust.

Một chứng chỉ hợp lệ có thể bị lạm dụng nếu workload bị chiếm quyền và kẻ tấn công có thể yêu cầu sử dụng khóa. Do đó, cần bảo vệ cả khóa lẫn quyền truy cập tới thao tác khóa, đồng thời giám sát hành vi của workload.

## 13. Phân tách môi trường và tenant

Không nên dùng chung danh tính hoặc CA tin cậy giữa production, test và development nếu các môi trường có mức rủi ro hoặc quyền khác nhau.

Ví dụ, một chứng chỉ cấp trong môi trường test không nên được chấp nhận để gọi dịch vụ production. Có thể tách:

- Trust domain theo môi trường.
- CA hoặc trust bundle riêng.
- Namespace và quy tắc định danh riêng.
- Danh tính dịch vụ và khóa riêng riêng biệt.
- Chính sách truy cập và quyền quản trị riêng.

Tenant cũng cần được thể hiện trong namespace hoặc principal để tránh workload cùng tên ở hai tổ chức bị gộp. Khi xác minh, cần kiểm tra cả trust domain lẫn định danh workload, không chỉ so sánh phần tên cuối.

## 14. Quan sát và xử lý lỗi mTLS

mTLS có nhiều điểm có thể thất bại: cấp chứng chỉ, phân phối bundle, xây dựng đường dẫn, xác minh SAN, chứng minh khóa riêng, thương lượng thuật toán hoặc phân quyền ứng dụng.

Thông tin cần theo dõi:

| Nhóm | Dữ liệu vận hành |
|---|---|
| Danh tính | Principal nguồn, dịch vụ đích, trust domain |
| Chứng chỉ | Serial, fingerprint, issuer, thời hạn, EKU |
| Trust | Phiên bản trust bundle, CA được chọn, kết quả xây dựng đường dẫn |
| TLS | Phiên bản, bộ mật mã, kết quả xác thực hai phía |
| Phân quyền | Hành động, tài nguyên, chính sách và quyết định |
| Vòng đời | Cấp mới, gia hạn, xoay vòng, thu hồi và lỗi phân phối |
| Sức khỏe | Tỷ lệ bắt tay thành công, độ trễ, lỗi xác minh và lỗi cấp phát |

Không ghi khóa riêng, bí mật phiên hoặc thông tin xác thực nhạy cảm vào log. Metadata danh tính cũng cần được bảo vệ theo chính sách riêng tư.

### Phân loại lỗi

- **Không có chứng chỉ:** workload chưa được cấp danh tính hoặc không gửi chứng chỉ theo yêu cầu.
- **Không xây dựng được đường dẫn:** thiếu intermediate, trust bundle sai hoặc CA không được chấp nhận.
- **Sai danh tính:** SAN không khớp principal hoặc namespace dự kiến.
- **Chứng chỉ hết hạn/thu hồi:** thông tin xác thực không còn được chấp nhận.
- **Lỗi chứng minh khóa:** chữ ký bắt tay không hợp lệ hoặc workload không kiểm soát khóa riêng tương ứng.
- **Lỗi chính sách:** danh tính hợp lệ nhưng không được phép gọi hành động.
- **Lỗi phân phối:** chứng chỉ hoặc trust bundle không được cập nhật kịp thời.

Tách các nhóm lỗi giúp tránh việc nới lỏng xác minh chứng chỉ để sửa một lỗi phân quyền hoặc lỗi phân phối.

## 15. Tính sẵn sàng và hành vi khi hệ thống cấp danh tính gặp sự cố

Nếu dịch vụ cấp danh tính hoặc CA tạm thời không sẵn sàng, các workload đã có chứng chỉ còn hiệu lực vẫn có thể tiếp tục xác thực theo chính sách. Tuy nhiên, workload mới có thể không nhận được chứng chỉ và workload cũ có thể không gia hạn được.

Thiết kế cần xem xét:

- Duy trì trust bundle hợp lệ và được kiểm tra trước đó trong thời gian phù hợp.
- Gia hạn trước thời hạn với khoảng dự phòng.
- Phân tán thời điểm gia hạn để tránh tải đột biến.
- Có nhiều điểm phục vụ cấp phát nếu yêu cầu sẵn sàng cao.
- Cảnh báo khi thời gian còn lại của chứng chỉ xuống dưới ngưỡng vận hành.
- Có quy trình cấp lại khẩn cấp khi CA hoặc thành phần quản lý danh tính gặp sự cố.
- Không tự động chấp nhận danh tính không xác minh được chỉ để duy trì kết nối.

Chính sách khi không lấy được trạng thái thu hồi hoặc trust bundle mới cần được xác định theo mức rủi ro. Mọi ngoại lệ phải có thời hạn, giới hạn phạm vi, ghi log và người chịu trách nhiệm.

## 16. Các anti-pattern khi triển khai mTLS giữa dịch vụ

| Anti-pattern | Rủi ro | Cách khắc phục |
|---|---|---|
| Tin mọi địa chỉ IP nội bộ | Workload bị xâm phạm có thể giả mạo dịch vụ khác | Xác thực danh tính bằng chứng chỉ |
| Dùng chung một chứng chỉ cho nhiều dịch vụ | Không phân biệt được principal và khó thu hồi riêng | Cấp danh tính và khóa riêng theo workload |
| Chỉ xác minh máy chủ, không xác minh máy khách | Dịch vụ không biết workload nào đang gọi | Bật mTLS khi cần xác thực hai chiều |
| Tin mọi chứng chỉ do một CA ký | Mọi danh tính trong phạm vi CA có thể được chấp nhận | Giới hạn profile, SAN, EKU và principal |
| Coi mTLS là phân quyền | Peer hợp lệ có thể truy cập quá mức | Áp dụng authorization theo hành động và tài nguyên |
| Nhúng khóa riêng dài hạn vào gói triển khai | Khóa dễ bị sao chép và tồn tại lâu | Tạo, phân phối và bảo vệ khóa qua cơ chế quản lý danh tính |
| Không xoay vòng chứng chỉ | Tăng thời gian sử dụng thông tin xác thực bị lộ | Gia hạn và xoay vòng tự động |
| Dùng một trust bundle cho mọi tenant | Mở rộng phạm vi tin cậy ngoài dự kiến | Tách trust domain và trust bundle theo phạm vi |
| Kết thúc TLS ở gateway nhưng tin header tùy ý | Danh tính có thể bị giả mạo ở phía sau | Bảo vệ kênh gateway-backend và xác thực metadata |
| Không theo dõi thời hạn chứng chỉ | Kết nối gián đoạn khi chứng chỉ hết hạn | Giám sát và cảnh báo sớm |
| Cho phép workload tự chọn SAN | Có thể chiếm danh tính workload khác | Xác minh quyền enrollment và áp dụng profile |
| Bỏ qua lỗi xác minh khi CA không sẵn sàng | Chấp nhận peer không xác định | Có chính sách fail-closed hoặc ngoại lệ có giới hạn |
| Không kiểm kê danh tính cũ | Trust và quyền không cần thiết tiếp tục tồn tại | Thu hồi và loại bỏ danh tính khi workload ngừng hoạt động |

## 17. Tình huống minh họa: dịch vụ xử lý thanh toán gọi sổ cái

Một hệ thống có hai workload: dịch vụ xử lý thanh toán và dịch vụ sổ cái. Cả hai được cấp danh tính riêng trong trust domain nội bộ.

~~~text
Payment Processor
  Identity: trust.example/ns/payments/processor
       |
       | mTLS: certificate + proof of private-key possession
       v
Payment Ledger
  Identity: trust.example/ns/payments/ledger
       |
       v
Authorization Policy
  allow: processor -> append verified transaction
  deny:  processor -> delete ledger history
~~~

Quy trình:

1. Hệ thống quản lý workload xác minh processor đang chạy trong môi trường được phê duyệt.
2. Processor nhận danh tính và chứng chỉ ngắn hạn, khóa riêng được giữ trong vùng kiểm soát.
3. Ledger được cấu hình trust bundle chấp nhận CA cấp danh tính workload.
4. Processor kết nối tới Ledger bằng mTLS và trình chứng chỉ.
5. Ledger xác minh đường dẫn, SAN URI, thời hạn, trạng thái và bằng chứng sở hữu khóa.
6. Ledger ánh xạ danh tính sang principal processor đã đăng ký.
7. Chính sách cho phép gửi giao dịch đã xác minh nhưng từ chối thao tác xóa lịch sử.
8. Hệ thống ghi log danh tính hai phía, kết quả TLS và quyết định phân quyền.
9. Khi processor được thay thế, hệ thống cấp chứng chỉ mới theo cùng principal hoặc principal mới theo quy trình phê duyệt; chứng chỉ cũ được thu hồi hoặc hết hiệu lực theo chính sách.

Ví dụ cho thấy mTLS xác thực peer, còn chính sách ứng dụng giới hạn hành động. Nếu khóa processor bị lộ, tổ chức có thể thu hồi danh tính đó và cấp lại sau khi xử lý sự cố.

## 18. Checklist thiết kế mTLS và danh tính workload

**Danh tính và cấp phát**

- [ ] Mỗi workload có principal rõ ràng trong trust domain/namespace.
- [ ] Có chủ sở hữu và quy trình đăng ký, xác minh workload.
- [ ] Workload không thể tự yêu cầu danh tính ngoài phạm vi được cấp.
- [ ] Khóa riêng được tạo và bảo vệ theo mức rủi ro.
- [ ] Chứng chỉ có SAN, EKU, thời hạn và thuật toán phù hợp.
- [ ] Có cơ chế gia hạn, xoay vòng và thu hồi.

**mTLS và xác minh**

- [ ] Hai phía xác thực đúng vai trò theo yêu cầu.
- [ ] Chuỗi chứng chỉ và trust bundle được quản lý độc lập.
- [ ] Có xác minh đường dẫn, danh tính, thời hạn và trạng thái.
- [ ] Có bằng chứng sở hữu khóa riêng trong phiên.
- [ ] Không dùng IP hoặc vị trí mạng làm bằng chứng danh tính duy nhất.
- [ ] Trust domain và namespace được kiểm tra khi ánh xạ principal.

**Phân quyền và triển khai**

- [ ] Chính sách xác định principal nguồn, dịch vụ đích, hành động và tài nguyên.
- [ ] Xác thực và phân quyền là hai bước riêng.
- [ ] Có ranh giới tin cậy rõ khi dùng proxy, sidecar hoặc gateway.
- [ ] Không tin header danh tính từ nguồn không xác thực.
- [ ] Trust bundle được phân phối, phiên bản hóa và xoay vòng có kiểm soát.
- [ ] Tenant và môi trường được phân tách khi cần.

**Vận hành**

- [ ] Theo dõi thời hạn, tỷ lệ gia hạn và lỗi bắt tay.
- [ ] Ghi log đủ để kiểm toán nhưng không ghi bí mật.
- [ ] Có quy trình khi CA, trust bundle hoặc dịch vụ cấp danh tính gặp sự cố.
- [ ] Có quy trình xử lý workload bị xâm phạm và thu hồi danh tính.
- [ ] Kiểm kê, loại bỏ danh tính và quyền của workload đã ngừng hoạt động.

## 19. Nguyên tắc cần nhớ

mTLS giữa dịch vụ tạo kênh được bảo vệ và xác thực hai đầu bằng chứng chỉ. Danh tính workload giúp hệ thống nhận diện chủ thể phần mềm ổn định qua thay đổi địa chỉ và môi trường chạy. Chứng chỉ, khóa riêng, trust bundle và quy trình attestation/enrollment phải được quản lý theo một vòng đời thống nhất.

Sau khi xác thực, dịch vụ vẫn cần ánh xạ danh tính sang principal và áp dụng quyền tối thiểu cho từng hành động. Khi thiết kế đúng ranh giới trust domain, kiểm soát khóa, xoay vòng và giám sát, mTLS giúp giảm giả mạo dịch vụ và hạn chế di chuyển ngang trong hệ thống phân tán mà vẫn hỗ trợ vận hành linh hoạt.
