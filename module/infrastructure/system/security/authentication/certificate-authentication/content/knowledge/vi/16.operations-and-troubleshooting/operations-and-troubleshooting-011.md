# Thu thập bằng chứng đối chiếu từ máy khách, proxy và máy chủ

Khi xác thực bằng chứng chỉ số gặp lỗi, mỗi thành phần trong đường truyền chỉ quan sát được một phần sự kiện. Máy khách biết chứng chỉ nào được trình và lỗi nào xuất hiện trong quá trình bắt tay. Proxy hoặc bộ cân bằng tải có thể kết thúc một phiên TLS, mở một phiên TLS khác hoặc chỉ chuyển tiếp dữ liệu. Máy chủ biết yêu cầu nào đến được ứng dụng, danh tính nào được ánh xạ và quyết định truy cập nào được đưa ra. Nếu chỉ xem log của một phía, người vận hành dễ nhầm lỗi chứng chỉ với lỗi mạng, lỗi proxy hoặc lỗi phân quyền.

Điều tra hiệu quả cần thu thập bằng chứng từ các điểm liên quan, chuẩn hóa mốc thời gian và ghép chúng theo cùng một kết nối hoặc yêu cầu. Bài học này trình bày cách thu thập, bảo toàn và đối chiếu bằng chứng từ máy khách, proxy và máy chủ để xử lý sự cố xác thực bằng chứng chỉ số. Nội dung thuộc phạm vi an toàn thông tin chung, độc lập với ngôn ngữ lập trình, hệ điều hành và nền tảng triển khai.

Sau bài học, bạn có thể:

- Xác định vai trò và giới hạn quan sát của máy khách, proxy và máy chủ.
- Lập danh sách bằng chứng cần thu thập tại từng điểm.
- Đồng bộ thời gian và dùng mã định danh để liên kết sự kiện.
- Phân biệt proxy chuyển tiếp TLS với proxy kết thúc và thiết lập lại TLS.
- Bảo toàn log, cấu hình và dữ liệu mạng mà không làm lộ khóa riêng hoặc bí mật phiên.
- Xây dựng trình tự điều tra để tìm nguyên nhân và xác nhận biện pháp khắc phục.

## 1. Vì sao cần đối chiếu nhiều điểm quan sát?

Một kết nối xác thực bằng chứng chỉ có thể đi qua nhiều thành phần. Mỗi thành phần có thể kiểm tra hoặc thay đổi một phần của quá trình:

- Máy khách xác minh chứng chỉ máy chủ, chọn chứng chỉ máy khách nếu được yêu cầu và tạo bằng chứng kiểm soát khóa riêng.
- Proxy có thể chuyển tiếp kết nối, kết thúc TLS thay mặt máy chủ, kiểm tra chứng chỉ máy khách hoặc tạo một kết nối TLS mới đến máy chủ phía sau.
- Máy chủ có thể xác minh chứng chỉ do máy khách trình trực tiếp hoặc nhận danh tính đã được proxy xác minh qua một cơ chế tin cậy.
- Ứng dụng có thể ánh xạ danh tính đã xác thực sang principal, rồi áp dụng phân quyền riêng.

Một thông báo lỗi trên máy khách như “handshake failed” không cho biết chắc chắn thành phần nào từ chối kết nối. Tương tự, log ứng dụng ghi “unauthorized” có thể xuất hiện sau khi TLS đã thành công và danh tính đã được ánh xạ, nhưng quyền truy cập tài nguyên không đủ.

### Ba câu hỏi trong mọi cuộc điều tra

1. **Kết nối đã đến đâu?** Máy khách có thiết lập được kết nối mạng, proxy có nhận yêu cầu, và máy chủ phía sau có nhận được phiên tương ứng không?
2. **TLS đã được xác thực ở đâu?** Máy khách xác minh chứng chỉ máy chủ ở đầu nào; chứng chỉ máy khách được proxy hay máy chủ kiểm tra; có bao nhiêu phiên TLS độc lập?
3. **Quyết định nào thất bại?** Bắt tay, xác minh chuỗi, kiểm tra trạng thái, ánh xạ danh tính hay phân quyền ứng dụng?

Trả lời được ba câu hỏi này giúp giới hạn phạm vi tìm kiếm và tránh thay đổi cấu hình sai thành phần.

## 2. Vẽ đường đi của kết nối trước khi thu thập log

Trước tiên, cần xác định kiến trúc thực tế. Một proxy có thể hoạt động theo nhiều chế độ và cùng một hệ thống có thể dùng các chế độ khác nhau cho từng tuyến dịch vụ.

### Trường hợp A: Proxy chuyển tiếp TLS

Proxy chuyển tiếp luồng TLS mà không giải mã nội dung. Máy khách và máy chủ thiết lập một phiên TLS đầu cuối. Proxy có thể quan sát địa chỉ, cổng, thời lượng, kích thước và một số metadata bắt tay tùy điều kiện, nhưng thường không thấy chứng chỉ ứng dụng đã được gửi bên trong phiên mã hóa.

```text
Máy khách  ======= phiên TLS đầu cuối =======  Máy chủ
                  [Proxy chuyển tiếp]
```

Trong trường hợp này, log proxy hữu ích để xác định kết nối có đi qua hay bị chặn, nhưng bằng chứng về quyết định xác minh chứng chỉ thường nằm ở máy khách và máy chủ.

### Trường hợp B: Proxy kết thúc TLS và mở phiên mới

Proxy nhận phiên TLS từ máy khách, thực hiện một lần xác minh ở phía trước, sau đó mở một phiên TLS riêng đến máy chủ phía sau. Có hai phiên và có thể có hai cặp chứng chỉ khác nhau:

```text
Máy khách === TLS phiên 1 === Proxy === TLS phiên 2 === Máy chủ
              xác minh phía trước       xác minh phía sau
```

Máy chủ phía sau thường thấy proxy là peer mạng. Nếu proxy chuyển tiếp danh tính máy khách qua header hoặc metadata, máy chủ chỉ được tin thông tin đó khi kênh proxy–server và cơ chế chuyển danh tính đã được xác thực, giới hạn và bảo vệ khỏi giả mạo.

### Trường hợp C: Proxy yêu cầu chứng chỉ máy khách

Proxy có thể yêu cầu chứng chỉ máy khách và tự xác minh chuỗi, EKU, trạng thái thu hồi và định danh. Sau đó proxy truyền một định danh đã xác minh đến máy chủ phía sau. Trong kiến trúc này, cần xác định rõ:

- Proxy có phải điểm thực hiện xác thực chứng chỉ duy nhất không?
- Máy chủ phía sau có xác minh lại chứng chỉ hay tin kết quả do proxy chuyển tiếp?
- Header nhận dạng có bị xóa khỏi yêu cầu đến từ bên ngoài trước khi proxy ghi header nội bộ không?
- Máy chủ có chỉ chấp nhận header nhận dạng từ proxy đáng tin qua kênh được kiểm soát không?
- Nếu proxy không xác minh được chứng chỉ, nó có dừng yêu cầu thay vì gửi một danh tính mặc định không?

Không nên giả định rằng mọi proxy đều xử lý TLS giống nhau. Sơ đồ luồng kết nối và cấu hình thực tế là bằng chứng nền tảng cho các bước tiếp theo.

## 3. Xác định phạm vi và lập mốc sự cố

Trước khi thu thập dữ liệu, hãy xác định một sự kiện cụ thể để điều tra. Tránh yêu cầu log chung chung trong một khoảng thời gian dài nếu chưa biết dịch vụ, tuyến hoặc người dùng bị ảnh hưởng.

Thông tin ban đầu nên có:

- Thời điểm lỗi được quan sát và múi giờ của thiết bị ghi nhận.
- Tên dịch vụ, hostname/SAN dự kiến và môi trường xảy ra lỗi.
- Địa chỉ nguồn/đích và cổng nếu có thể thu thập hợp pháp.
- Người dùng, thiết bị hoặc workload bị ảnh hưởng, dùng mã định danh nội bộ thay vì dữ liệu cá nhân không cần thiết.
- Loại thao tác: kết nối mới, tái sử dụng phiên, yêu cầu API hay tác vụ nền.
- Lỗi hiển thị nguyên văn, mã lỗi và bước cuối cùng được xác nhận thành công.
- Thời điểm thay đổi gần nhất: chứng chỉ, CA, trust store, proxy, DNS, CRL/OCSP hoặc chính sách xác thực.

Nên ghi một khoảng thời gian điều tra có giới hạn, bao gồm một khoảng ngắn trước và sau thời điểm lỗi để thấy sự kiện khởi tạo, lần thử lại và kết quả. Nếu có sự cố đang diễn ra, bảo toàn bằng chứng trước khi thay đổi cấu hình có thể làm mất trạng thái ban đầu.

## 4. Đồng bộ thời gian và chuẩn hóa timestamp

Đối chiếu log từ nhiều hệ thống chỉ đáng tin khi hiểu được đồng hồ của chúng. Máy khách, proxy và máy chủ có thể dùng múi giờ, định dạng hoặc độ chính xác khác nhau. Đồng hồ lệch vài phút có thể làm sai thứ tự sự kiện, đặc biệt khi phân tích `notBefore`, `notAfter`, `thisUpdate`, `nextUpdate` hoặc thời điểm thu hồi.

### Thông tin thời gian cần ghi

- Timestamp gốc đúng như log đã ghi.
- Múi giờ hoặc offset của nguồn.
- Timestamp đã chuẩn hóa về UTC để so sánh.
- Độ chính xác: giây, mili giây hay mức khác.
- Nguồn đồng bộ thời gian và độ lệch đã biết nếu có.
- Thời điểm thu thập log, khác với thời điểm sự kiện xảy ra.

Không nên xóa timestamp gốc sau khi chuẩn hóa. Giữ cả giá trị gốc và giá trị UTC giúp người điều tra kiểm tra lại phép chuyển đổi.

### Kiểm tra sai lệch đồng hồ

Nếu máy khách ghi lỗi lúc 10:00:05, proxy ghi kết nối lúc 09:59:58 và máy chủ ghi yêu cầu lúc 10:00:12, không thể kết luận ngay proxy xử lý trước máy khách. Cần xác định đồng hồ nào lệch và sai lệch bao nhiêu.

Các bước thực tế:

1. Kiểm tra cấu hình múi giờ và trạng thái đồng bộ của từng thiết bị.
2. So sánh với một nguồn thời gian được tổ chức quản lý.
3. Ước lượng độ lệch nếu không có dữ liệu đồng bộ chính xác.
4. Ghi rõ sai số vào dòng thời gian điều tra.
5. Dùng thêm mã kết nối, request ID hoặc thứ tự sự kiện nội bộ để xác nhận quan hệ trước/sau.

## 5. Mã định danh để liên kết sự kiện

Timestamp và địa chỉ IP thường không đủ để ghép log. Một máy khách có thể mở nhiều kết nối đồng thời; proxy có thể dùng connection pooling; NAT có thể khiến nhiều máy khách chia sẻ một địa chỉ; một yêu cầu ứng dụng có thể đi qua nhiều phiên TLS.

Nên thu thập các mã định danh sẵn có:

| Mã định danh | Cách sử dụng |
|---|---|
| Connection ID hoặc mã phiên TLS | Liên kết sự kiện trong cùng một kết nối ở một thành phần |
| Request ID / Correlation ID | Theo dõi một yêu cầu ứng dụng qua proxy và dịch vụ phía sau |
| Trace ID và span ID | Liên kết các bước xử lý phân tán nếu hệ thống hỗ trợ tracing |
| Client session ID | Hỗ trợ phân biệt kết nối mới và tái sử dụng phiên; không thay thế xác minh danh tính |
| Issuer + serial number | Nhận diện chính xác chứng chỉ được kiểm tra |
| Certificate fingerprint | Đối chiếu đúng phiên bản chứng chỉ đã trình |
| Principal ID | Liên kết quyết định xác thực và phân quyền với tài khoản hoặc workload nội bộ |

Mã định danh cần được tạo hoặc truyền theo quy tắc nhất quán. Proxy nên ghi cả mã yêu cầu đến và mã yêu cầu gửi phía sau nếu chúng khác nhau, đồng thời ghi quan hệ ánh xạ. Không dùng một header do khách hàng tự cung cấp làm bằng chứng duy nhất nếu proxy không xóa và tạo lại header đó theo chính sách.

## 6. Bằng chứng cần thu thập từ máy khách

Máy khách thường là nơi quan sát rõ nhất quyết định chọn chứng chỉ và xác minh chứng chỉ máy chủ. Thu thập thông tin đủ để xác định bước bắt tay nào thất bại.

### Thông tin kết nối và bắt tay

- Thời điểm bắt đầu, thời lượng và kết quả kết nối.
- Hostname đích, địa chỉ IP, cổng và SNI nếu được ghi nhận.
- Phiên bản TLS, bộ mật mã hoặc nhóm tham số đã thương lượng nếu log cho phép.
- Kết quả thương lượng ALPN nếu có liên quan đến giao thức ứng dụng.
- Máy chủ có gửi yêu cầu chứng chỉ máy khách hay không.
- Máy khách có trình chứng chỉ không; chứng chỉ nào được chọn.
- Bằng chứng kiểm soát khóa riêng có thành công không.
- Mã lỗi, cảnh báo TLS và bước cuối cùng hoàn tất.

### Thông tin chứng chỉ

- Subject và SAN cần thiết để xác định chứng chỉ.
- Issuer, serial number, fingerprint và khoảng hiệu lực.
- EKU, Key Usage và thuật toán/chất lượng khóa ở mức cần thiết.
- Đường dẫn chứng chỉ mà máy khách xây dựng và trust anchor được chọn.
- Kết quả xác minh hostname và trạng thái thu hồi.
- Trạng thái kho khóa: chứng chỉ có sẵn, khóa riêng có thể sử dụng hay bị khóa/không truy cập được.

Không thu thập hoặc gửi khóa riêng. Không xuất bí mật mở khóa, mật khẩu kho khóa, token hay dữ liệu phiên nhạy cảm vào log. Nếu cần xác định đúng chứng chỉ, dùng fingerprint hoặc issuer/serial thay vì chia sẻ tệp khóa.

### Phân biệt lỗi phía máy khách

| Dấu hiệu | Hướng điều tra |
|---|---|
| Không tin issuer của chứng chỉ máy chủ | Trust store, chuỗi trung gian, CA và đường dẫn |
| Hostname/SAN không khớp | Tên đích, SNI, SAN và cấu hình định tuyến |
| Chứng chỉ máy khách không được chọn | CertificateRequest, issuer gợi ý, EKU/KU, kho khóa và quy tắc lựa chọn |
| Không sử dụng được khóa riêng | Quyền truy cập khóa, trạng thái thiết bị hoặc yêu cầu xác nhận |
| Chữ ký bắt tay thất bại | Khóa không tương ứng, thuật toán không tương thích hoặc bằng chứng không gắn đúng phiên |
| Chứng chỉ hết hạn/bị thu hồi | Thời gian hệ thống, CRL/OCSP và vòng đời chứng chỉ |

## 7. Bằng chứng cần thu thập từ proxy hoặc load balancer

Proxy là điểm quan sát quan trọng vì nó có thể thay đổi đường đi, kết thúc TLS hoặc áp dụng chính sách xác thực riêng. Cần ghi rõ chế độ hoạt động cho tuyến dịch vụ bị ảnh hưởng.

### Thông tin đường truyền

- Listener hoặc frontend nhận kết nối.
- Backend hoặc upstream được chọn.
- Địa chỉ nguồn/đích và cổng ở hai phía, trong giới hạn chính sách lưu log.
- Connection ID, request ID và quan hệ giữa kết nối frontend/backend.
- Thời điểm nhận, thời điểm gửi upstream, thời gian chờ và kết quả.
- Có chuyển hướng, retry, failover hoặc connection pooling không.
- Proxy hoạt động ở chế độ TLS passthrough, TLS termination hay re-encryption.

### Thông tin TLS và chứng chỉ

Nếu proxy kết thúc TLS, cần thu thập:

- Phiên bản TLS và kết quả bắt tay phía máy khách.
- Có yêu cầu chứng chỉ máy khách hay không.
- Subject/SAN, issuer, serial number hoặc fingerprint của chứng chỉ máy khách.
- Trust store, trust policy và CA chain được dùng để xác minh.
- Kết quả EKU, Key Usage, trạng thái thu hồi và ánh xạ principal.
- Lý do từ chối và mã lỗi nội bộ.

Nếu proxy mở phiên TLS riêng đến backend, cần thu thập thêm:

- Chứng chỉ máy chủ backend mà proxy nhận được.
- Trust store và hostname/SAN mà proxy dùng để xác minh backend.
- Chứng chỉ máy khách mà proxy trình lên backend nếu có mTLS hai chặng.
- Kết quả bắt tay backend và lý do thất bại.

### Thông tin chuyển tiếp danh tính

Nếu proxy chuyển danh tính đã xác minh qua header hoặc metadata, cần xác nhận:

- Header nhận dạng bên ngoài đã được xóa hoặc ghi đè trước khi thiết lập giá trị tin cậy.
- Proxy chỉ tạo giá trị sau khi xác minh chứng chỉ và ánh xạ thành công.
- Kênh proxy–backend được xác thực và giới hạn nguồn gửi.
- Backend không thể nhận cùng header tin cậy trực tiếp từ mạng không được phép.
- Có mã tham chiếu để liên kết quyết định của proxy với log backend.

Header chứa Subject hoặc fingerprint chỉ là dữ liệu chuyển tiếp. Nếu không có ranh giới tin cậy và xác thực nguồn, kẻ gửi yêu cầu có thể tự đặt header để giả mạo danh tính.

## 8. Bằng chứng cần thu thập từ máy chủ

Máy chủ có thể là điểm xác minh chứng chỉ cuối cùng hoặc chỉ nhận danh tính đã được proxy xác minh. Cần xác định vai trò này trước khi diễn giải log.

### Nếu máy chủ trực tiếp xác minh chứng chỉ

Thu thập:

- Thời điểm, listener, địa chỉ peer và mã kết nối.
- Chứng chỉ máy khách và chuỗi đã nhận, nhận diện bằng fingerprint hoặc issuer/serial.
- Trust anchor, đường dẫn và kết quả xác minh từng điều kiện quan trọng.
- Kết quả EKU, Key Usage, thời hạn, thuật toán và trạng thái thu hồi.
- Kết quả xác minh bằng chứng kiểm soát khóa riêng.
- Principal được ánh xạ hoặc lý do không ánh xạ được.
- Quyết định cuối cùng ở lớp TLS và lớp ứng dụng.

### Nếu máy chủ tin danh tính do proxy chuyển tiếp

Thu thập:

- Địa chỉ peer có thực sự là proxy được phép không.
- Kênh proxy–server có được xác thực và bảo vệ không.
- Header/metadata danh tính nào được nhận và từ thành phần nào.
- Mã request/correlation có khớp log proxy không.
- Backend có kiểm tra lại trạng thái principal và phân quyền không.
- Có đường truy cập nào cho phép bỏ qua proxy và gửi header giả trực tiếp không.

Không nên ghi “client certificate verified” trong log backend nếu backend chỉ nhận một header từ proxy. Hãy phân biệt rõ “proxy verified certificate” với “backend verified certificate” để tránh khẳng định sai về điểm thực hiện xác thực.

### Kết quả ứng dụng sau TLS

Nếu TLS thành công nhưng yêu cầu vẫn thất bại, thu thập:

- Principal ID và tenant/namespace sau ánh xạ.
- Trạng thái tài khoản, thiết bị hoặc workload tại thời điểm yêu cầu.
- Chính sách authorization được đánh giá.
- Tài nguyên, hành động và kết quả cho phép/từ chối.
- Mã lý do từ chối và correlation ID.

Điều này giúp phân biệt lỗi chứng chỉ với lỗi principal bị khóa, thiếu quyền, sai tenant hoặc chính sách ứng dụng.

## 9. Ma trận bằng chứng theo thành phần

| Bằng chứng | Máy khách | Proxy | Máy chủ/backend |
|---|---|---|---|
| Thời điểm và múi giờ | Bắt buộc | Bắt buộc | Bắt buộc |
| Connection ID | Kết nối phía khách | Frontend và upstream | Kết nối nhận được |
| Request/trace ID | Nếu có | Ghi cả ID vào và ID ra | Ghi ID nhận được |
| TLS termination mode | Không áp dụng | Bắt buộc | Xác định TLS peer thực tế |
| Chứng chỉ máy chủ | Chứng chỉ máy khách đã nhận | Chứng chỉ backend nếu kết thúc TLS | Chứng chỉ server đã trình nếu có liên quan |
| Chứng chỉ máy khách | Chứng chỉ đã chọn/trình | Chứng chỉ đã nhận nếu proxy xác minh | Chứng chỉ đã nhận hoặc danh tính proxy chuyển tiếp |
| Trust anchor/path | Trust store máy khách | Trust store frontend/backend | Trust store máy chủ nếu trực tiếp xác minh |
| CRL/OCSP | Kết quả phía khách | Kết quả ở điểm proxy xác minh | Kết quả ở điểm server xác minh |
| Principal mapping | Thường không quyết định cuối | Nếu proxy ánh xạ | Principal thực tế backend sử dụng |
| Authorization | Không thường có quyết định cuối | Có thể có policy gateway | Quyết định tài nguyên cuối cùng |

Không phải mọi trường đều có ở mọi kiến trúc. Ghi rõ “không áp dụng”, “không được ghi nhận” hoặc “không quan sát được” thay vì suy đoán.

## 10. Thu thập log, cấu hình và packet capture an toàn

### Log có cấu trúc

Ưu tiên log có trường riêng thay vì chỉ có một dòng văn bản tự do. Các trường hữu ích gồm:

- Timestamp gốc, timezone, timestamp UTC.
- Component, môi trường, listener và backend.
- Connection ID, request ID, trace ID.
- TLS version, handshake result và mã lỗi.
- Certificate fingerprint, issuer, serial number và principal ID.
- Trust policy/version, trạng thái CRL/OCSP và lý do từ chối.
- Thời lượng, số lần thử, retry và kết quả cuối.

Log nên đủ để tái dựng quyết định nhưng tránh lưu toàn bộ chứng chỉ hoặc thuộc tính cá nhân nếu fingerprint và một số trường nhận diện đã đủ.

### Cấu hình có phiên bản

Thu thập bản cấu hình có hiệu lực tại thời điểm xảy ra sự cố, gồm:

- Chế độ TLS của listener và upstream.
- Trust store và dấu vân tay trust anchor.
- Chính sách hostname, EKU, Key Usage và thuật toán.
- Cấu hình CRL/OCSP, cache và hành vi khi không truy xuất được trạng thái.
- Quy tắc chọn chứng chỉ máy khách.
- Quy tắc ánh xạ principal và header chuyển tiếp danh tính.
- Chính sách authorization liên quan.

Không chỉ thu thập cấu hình hiện tại nếu sự cố xảy ra trước một lần triển khai. Cần xác định phiên bản cấu hình tại thời điểm lỗi và lịch sử thay đổi có liên quan.

### Packet capture

Packet capture có thể giúp xác định kết nối TCP, thời điểm, địa chỉ, retransmission, reset và một số metadata bắt tay. Với TLS mã hóa, nội dung ứng dụng và nhiều chi tiết chứng chỉ có thể không đọc được nếu không có dữ liệu giải mã phù hợp. Không nên kết luận rằng không thấy chứng chỉ trong capture nghĩa là chứng chỉ không được gửi.

Khi thu thập packet capture:

- Giới hạn thời gian, giao diện mạng, địa chỉ và cổng theo phạm vi điều tra.
- Bảo vệ tệp capture vì nó có thể chứa metadata nhạy cảm hoặc dữ liệu không mã hóa của giao thức khác.
- Ghi nhận điểm thu thập và đồng hồ của thiết bị.
- Tạo hash cho tệp bằng chứng và ghi nhận người thu thập.
- Không chia sẻ khóa riêng hoặc bí mật phiên để giải mã nếu không có quy trình được phê duyệt.
- Chỉ giải mã khi có thẩm quyền, nhu cầu rõ ràng và kiểm soát bảo vệ dữ liệu tương ứng.

## 11. Bảo toàn tính toàn vẹn và quyền riêng tư của bằng chứng

Bằng chứng điều tra có thể chứa định danh người dùng, địa chỉ mạng, tên dịch vụ, Subject/SAN, header nội bộ hoặc dữ liệu vận hành nhạy cảm. Cần bảo vệ bằng chứng như dữ liệu có kiểm soát.

Các nguyên tắc:

- Thu thập đúng phạm vi và thời gian cần thiết.
- Giữ bản gốc chỉ đọc; tạo bản làm việc riêng để phân tích.
- Ghi nguồn, người thu thập, thời điểm và phương pháp thu thập.
- Tính hash của tệp gốc và kiểm tra lại khi bàn giao.
- Lưu trong kho có kiểm soát quyền truy cập và thời hạn lưu giữ.
- Không sửa trực tiếp log gốc hoặc bỏ các dòng bất lợi cho giả thuyết.
- Che hoặc giảm thiểu dữ liệu cá nhân khi chia sẻ ngoài nhóm điều tra.
- Không thu thập khóa riêng, mật khẩu, token hay bí mật phiên nếu không cần thiết.

Nếu cần chứng minh cấu hình đã thay đổi, lưu cả bản trước và sau, mã phiên bản và phê duyệt. Nếu cần chứng minh một chứng chỉ cụ thể đã được dùng, ưu tiên fingerprint, issuer và serial number.

## 12. Trình tự điều tra từ đầu đến cuối

Một quy trình điều tra lặp lại được có thể triển khai theo các bước:

1. **Xác định sự kiện:** ghi lỗi, dịch vụ, người dùng/workload, thời điểm và phạm vi ảnh hưởng.
2. **Vẽ luồng kết nối:** xác định passthrough, TLS termination, re-encryption và điểm ánh xạ danh tính.
3. **Đồng bộ thời gian:** giữ timestamp gốc, chuẩn hóa UTC và ghi sai lệch đã biết.
4. **Chọn mã tương quan:** lấy connection ID, request ID, trace ID, fingerprint chứng chỉ và principal ID.
5. **Thu thập máy khách:** kết quả bắt tay, chứng chỉ đã chọn, trust path và lỗi cục bộ.
6. **Thu thập proxy:** frontend/backend, chế độ TLS, chứng chỉ được xác minh, danh tính chuyển tiếp và lỗi upstream.
7. **Thu thập máy chủ:** chứng chỉ hoặc metadata nhận được, kết quả ánh xạ principal và quyết định authorization.
8. **Đối chiếu dòng thời gian:** ghép các sự kiện theo mã tương quan, địa chỉ và timestamp đã hiệu chỉnh.
9. **Xác định lớp lỗi:** mạng, bắt tay TLS, đường dẫn, mục đích, trạng thái, ánh xạ hay phân quyền.
10. **Kiểm chứng giả thuyết:** dùng một thay đổi có kiểm soát hoặc một lần thử có phạm vi nhỏ; giữ nguyên bằng chứng ban đầu.
11. **Khắc phục:** sửa đúng cấu hình hoặc vòng đời chứng chỉ, rồi kiểm thử cả trường hợp thành công và thất bại.
12. **Đóng sự cố:** ghi nguyên nhân gốc, tác động, biện pháp, người chịu trách nhiệm và bằng chứng xác nhận.

### Ví dụ dòng thời gian đối chiếu

| Thời điểm UTC | Thành phần | Sự kiện | Bằng chứng |
|---|---|---|---|
| 08:15:10.100 | Máy khách | Bắt đầu kết nối tới dịch vụ | Client connection ID, hostname |
| 08:15:10.140 | Proxy | Nhận frontend TLS | Frontend connection ID |
| 08:15:10.190 | Proxy | Xác minh chứng chỉ máy khách thành công | Fingerprint, trust policy version |
| 08:15:10.220 | Proxy | Mở kết nối TLS đến backend | Upstream connection ID |
| 08:15:10.260 | Máy chủ | Nhận yêu cầu với correlation ID | Request ID, peer proxy |
| 08:15:10.275 | Máy chủ | Từ chối do principal không có quyền | Principal ID, policy decision |

Trong ví dụ này, TLS và chứng chỉ đã được xác minh thành công ở proxy. Lỗi xảy ra ở authorization phía máy chủ. Thay trust store hoặc cấp lại chứng chỉ sẽ không sửa được nguyên nhân; cần xem lại ánh xạ principal hoặc quyền được cấp.

## 13. Phân biệt các nhóm lỗi bằng bằng chứng

| Nhóm lỗi | Bằng chứng thường thấy | Điểm cần kiểm tra tiếp |
|---|---|---|
| Mạng/DNS | Không thiết lập được TCP, phân giải sai, timeout trước bắt tay | DNS, định tuyến, firewall, proxy listener và upstream |
| TLS protocol | Không thống nhất phiên bản hoặc bộ mật mã | Chính sách giao thức hai phía, cấu hình proxy và tương thích |
| Xác minh chứng chỉ máy chủ | Máy khách từ chối issuer, SAN, thời hạn hoặc trạng thái | Chứng chỉ server, chain, trust store và hostname dự kiến |
| Chứng chỉ máy khách | Không có chứng chỉ phù hợp, sai EKU/KU hoặc khóa không sử dụng được | CertificateRequest, profile và kho khóa máy khách |
| Proxy termination | Frontend thành công nhưng backend TLS thất bại | Chứng chỉ backend, hostname upstream và trust store proxy |
| Chuyển danh tính | Proxy xác minh thành công nhưng backend không nhận hoặc nhận sai principal | Header bị xóa/ghi đè, kênh proxy–server và quy tắc ánh xạ |
| Identity mapping | Chứng chỉ hợp lệ nhưng không tìm thấy hoặc tìm thấy nhiều principal | SAN/Subject, issuer, namespace và trạng thái tài khoản |
| Authorization | TLS và mapping thành công nhưng yêu cầu bị từ chối | Vai trò, tenant, tài nguyên, hành động và policy version |
| Trạng thái thu hồi | CRL/OCSP lỗi, cũ hoặc không hợp lệ | Thời gian, responder, cache, mạng egress và fail policy |

Không nên phân loại lỗi chỉ dựa vào một chuỗi thông báo. Cần xác định thành phần phát sinh lỗi, bước đã thành công trước đó và bằng chứng độc lập hỗ trợ kết luận.

## 14. Các lỗi điều tra thường gặp

- **Chỉ lấy log ứng dụng:** có thể bỏ lỡ việc TLS đã bị proxy từ chối trước khi yêu cầu đến backend.
- **Không biết proxy kết thúc TLS:** dẫn đến tìm chứng chỉ ở sai phía hoặc kết luận sai máy chủ đã xác minh client certificate.
- **Ghép log chỉ bằng địa chỉ IP:** NAT, connection pooling và kết nối đồng thời có thể tạo nhầm tương quan.
- **Bỏ qua lệch đồng hồ:** khiến thứ tự sự kiện sai và quy lỗi cho sai thành phần.
- **Chỉ xem cấu hình hiện tại:** không phản ánh cấu hình thực tế khi lỗi xảy ra.
- **Thu thập packet capture nhưng không ghi điểm capture:** khó diễn giải gói tin có bị biến đổi hoặc đi qua proxy hay không.
- **Chia sẻ tệp khóa hoặc bí mật phiên qua kênh thông thường:** tạo thêm rủi ro lộ bí mật và không cần thiết cho phần lớn điều tra.
- **Sửa cấu hình trước khi bảo toàn bằng chứng:** làm mất trạng thái ban đầu và khó xác định nguyên nhân gốc.
- **Coi mọi lỗi 401/403 là lỗi chứng chỉ:** có thể là lỗi authorization sau xác thực thành công.
- **Tin header danh tính mà không kiểm tra nguồn:** có thể chấp nhận danh tính do máy khách tự khai.

## 15. Checklist thu thập bằng chứng

### Phạm vi và thời gian

- [ ] Ghi thời điểm lỗi, múi giờ và khoảng điều tra.
- [ ] Xác định dịch vụ, môi trường, hostname, tuyến và chủ thể bị ảnh hưởng.
- [ ] Kiểm tra sai lệch đồng hồ và giữ timestamp gốc.
- [ ] Ghi phiên bản cấu hình có hiệu lực tại thời điểm sự cố.

### Máy khách

- [ ] Thu thập lỗi bắt tay, phiên bản TLS và bước cuối cùng thành công.
- [ ] Xác định chứng chỉ server đã nhận và kết quả xác minh SAN/chain.
- [ ] Xác định chứng chỉ client đã chọn/trình, fingerprint và kết quả Proof of Possession.
- [ ] Thu thập kết quả CRL/OCSP và mã lỗi liên quan.

### Proxy

- [ ] Xác định passthrough, termination hay re-encryption.
- [ ] Liên kết frontend và upstream bằng connection/request ID.
- [ ] Thu thập chứng chỉ và trust policy ở từng phía TLS mà proxy kết thúc.
- [ ] Kiểm tra việc xác minh và chuyển tiếp danh tính.
- [ ] Xác nhận header danh tính không thể bị giả mạo từ bên ngoài.

### Máy chủ và ứng dụng

- [ ] Xác định máy chủ trực tiếp xác minh chứng chỉ hay tin proxy.
- [ ] Thu thập principal ID, trạng thái principal và kết quả mapping.
- [ ] Thu thập quyết định authorization, policy version và lý do từ chối.
- [ ] Đối chiếu correlation ID với log proxy.

### Bảo toàn bằng chứng

- [ ] Giữ bản gốc chỉ đọc và tính hash.
- [ ] Ghi nguồn, người thu thập, thời điểm và phương pháp.
- [ ] Hạn chế quyền truy cập và thời hạn lưu giữ.
- [ ] Không thu thập khóa riêng, mật khẩu hoặc bí mật phiên không cần thiết.
- [ ] Che dữ liệu cá nhân khi chia sẻ ngoài nhóm có thẩm quyền.

## 16. Tình huống tự đánh giá

**Tình huống 1: Máy khách báo bắt tay TLS thất bại, nhưng backend không có log kết nối.** Nên kiểm tra đâu trước?

Xác định luồng kết nối và kiểm tra proxy/load balancer. Nếu proxy kết thúc TLS, lỗi có thể xảy ra ở frontend trước khi yêu cầu được chuyển đến backend. Đối chiếu log máy khách với listener, connection ID và lỗi frontend của proxy.

**Tình huống 2: Proxy ghi chứng chỉ máy khách đã xác minh thành công, nhưng backend trả 403.** Có nên cấp lại chứng chỉ không?

Chưa có căn cứ để cấp lại. Cần kiểm tra principal mà proxy chuyển tiếp, tính tin cậy của kênh và header, ánh xạ danh tính ở backend cùng chính sách authorization. TLS có thể đã thành công; lỗi có thể nằm ở quyền truy cập.

**Tình huống 3: Máy khách và máy chủ ghi cùng sự kiện lệch nhau hơn hai phút.** Có thể sắp xếp log theo timestamp hiển thị ngay không?

Không. Cần kiểm tra múi giờ, đồng bộ thời gian và độ lệch từng đồng hồ. Giữ timestamp gốc, chuẩn hóa UTC và ghi sai số trước khi dựng dòng thời gian.

**Tình huống 4: Proxy chấm dứt TLS từ máy khách rồi mở TLS mới đến backend.** Chứng chỉ nào backend nhìn thấy?

Thông thường backend thấy chứng chỉ máy khách mà proxy trình trong phiên upstream nếu có mTLS ở chặng đó, hoặc không thấy chứng chỉ máy khách gốc nếu proxy chỉ chuyển danh tính qua metadata. Cần xác minh cấu hình và log thực tế; không suy luận từ chứng chỉ frontend.

**Tình huống 5: Backend nhận header chứa Subject DN và tin đó là danh tính đã xác thực.** Cần bằng chứng nào?

Cần chứng minh header do proxy đáng tin tạo sau khi xác minh chứng chỉ, header bên ngoài đã bị xóa/ghi đè, kênh proxy–backend được xác thực và backend chỉ chấp nhận header từ proxy được phép. Subject DN tự nó không chứng minh nguồn gửi.

**Tình huống 6: Nhóm điều tra đề nghị xuất khóa riêng để tái tạo lỗi.** Có nên đưa khóa vào gói log chung không?

Không. Không thu thập khóa riêng trong gói bằng chứng thông thường. Nên tái tạo bằng chứng chỉ và khóa thử nghiệm riêng trong môi trường kiểm soát, hoặc dùng log về fingerprint, issuer, serial và kết quả thao tác khóa.

## 17. Kết luận

Điều tra sự cố xác thực bằng chứng chỉ cần đối chiếu bằng chứng từ máy khách, proxy và máy chủ trong cùng một dòng thời gian. Trước hết phải hiểu proxy chuyển tiếp TLS hay kết thúc và tạo phiên mới, sau đó liên kết sự kiện bằng timestamp đã chuẩn hóa, connection ID, request ID, fingerprint chứng chỉ và principal ID.

Máy khách cung cấp góc nhìn về lựa chọn chứng chỉ và xác minh server; proxy cho biết đường đi, điểm kết thúc TLS và cách chuyển danh tính; máy chủ cho biết kết quả xác minh cuối, ánh xạ principal và quyết định phân quyền. Bảo toàn cấu hình và log đúng thời điểm, kiểm soát quyền riêng tư và không thu thập bí mật khóa giúp bằng chứng có thể kiểm tra lại. Khi phân loại rõ lỗi mạng, TLS, chứng chỉ, ánh xạ và authorization, nhóm vận hành có thể sửa đúng thành phần, xác nhận kết quả và tránh làm suy yếu chính sách tin cậy trong quá trình khắc phục.
