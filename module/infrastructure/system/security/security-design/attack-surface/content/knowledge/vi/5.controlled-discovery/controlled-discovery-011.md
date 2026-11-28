# Service banner review

Khi một dịch vụ lắng nghe kết nối, nó có thể gửi thông tin nhận diện trong quá trình thiết lập phiên hoặc phản hồi yêu cầu. Thông tin này thường được gọi là **service banner**. Banner có thể tiết lộ tên sản phẩm, giao thức, phiên bản, hệ điều hành, tên máy chủ hoặc thông tin cấu hình. Việc rà soát banner giúp nhóm bảo mật hiểu dịch vụ nào đang thực sự phơi bày, đối chiếu chúng với inventory và phát hiện những dấu hiệu cấu hình hoặc phiên bản không mong đợi.

**Service banner review** là hoạt động thu thập và đánh giá có kiểm soát những thông tin nhận diện mà dịch vụ công bố qua giao thức hoặc phản hồi ứng dụng. Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, đây là một kỹ thuật discovery có kiểm soát để kiểm chứng endpoint, xác định dịch vụ và ưu tiên rà soát bề mặt tấn công. Hoạt động phải nằm trong phạm vi được phép, sử dụng phương pháp ít tác động và lưu bằng chứng đủ để người khác kiểm tra lại.

Banner là một tín hiệu nhận diện, không phải bằng chứng chắc chắn về phiên bản hoặc lỗ hổng. Proxy, load balancer, gateway, cấu hình tùy biến và cơ chế che giấu thông tin có thể làm banner khác với phần mềm phía sau. Vì vậy, kết quả cần được đối chiếu với nguồn cấu hình và chủ sở hữu dịch vụ trước khi đưa ra kết luận.

## 1. Service banner là gì?

Service banner là chuỗi hoặc tập hợp trường thông tin mà một dịch vụ cung cấp khi client kết nối hoặc gửi một yêu cầu giao thức hợp lệ. Một số dịch vụ gửi banner ngay khi kết nối được thiết lập; một số chỉ trả thông tin sau khi nhận lệnh hoặc request phù hợp; một số không công bố thông tin nhận diện nào.

Các ví dụ thường gặp:

| Dịch vụ/giao thức | Thông tin có thể quan sát | Ý nghĩa đối với inventory |
|---|---|---|
| HTTP/HTTPS | Server header, response header, nội dung trang lỗi, cookie attributes, redirect | Nhận diện lớp web, proxy hoặc framework; kiểm tra thông tin bị công bố |
| SSH | Chuỗi nhận diện giao thức và phần mềm máy chủ SSH | Đối chiếu loại dịch vụ và cấu hình truy cập quản trị |
| SMTP | Greeting, tên máy chủ, khả năng extension được công bố | Xác định dịch vụ mail và thông tin định danh lộ ra |
| FTP | Greeting và thông tin sản phẩm nếu được bật | Phát hiện dịch vụ truyền tệp cũ hoặc cấu hình không mong đợi |
| TLS | Chứng thư, tên miền, thời hạn, issuer, subject alternative names và tham số handshake | Kiểm tra danh tính dịch vụ và cấu hình TLS |
| DNS | Phản hồi giao thức và một số metadata nếu máy chủ cho phép | Xác định dịch vụ DNS; thông tin phiên bản thường nên bị hạn chế |
| Database listener | Một số metadata giao thức hoặc thông tin handshake | Nhận diện loại dịch vụ và kiểm tra việc phơi bày ngoài dự kiến |

Không phải giao thức nào cũng có banner dạng văn bản dễ đọc. Với TLS, chứng thư và kết quả handshake thường hữu ích hơn một dòng banner. Với một số giao thức nhị phân, công cụ phân tích giao thức có thể diễn giải handshake thành thông tin nhận diện.

## 2. Vì sao cần rà soát banner?

Banner review hỗ trợ nhiều mục tiêu của quản lý attack surface:

- **Kiểm chứng dịch vụ:** xác nhận endpoint hoặc port đang trả lời và có thể nhận diện được loại dịch vụ.
- **Phát hiện tài sản ngoài dự kiến:** tìm dịch vụ cũ, dịch vụ thử nghiệm hoặc cổng quản trị không có trong inventory.
- **Đối chiếu phiên bản:** phát hiện thông tin phiên bản có vẻ cũ hoặc khác với baseline đã phê duyệt.
- **Rà soát thông tin công bố:** xác định banner có tiết lộ tên nội bộ, hostname, sản phẩm hoặc chi tiết không cần thiết.
- **Xác minh cấu hình biên:** kiểm tra phản hồi thực tế từ góc nhìn client, bao gồm gateway, reverse proxy và TLS termination.
- **Hỗ trợ ưu tiên kiểm thử:** nhận diện dịch vụ cần chủ sở hữu xác minh hoặc cần kiểm tra sâu hơn trong phạm vi được phép.

Banner review không thay thế kiểm kê tài sản, quét lỗ hổng, kiểm thử xâm nhập hoặc rà soát cấu hình. Nó cung cấp thêm bằng chứng quan sát từ phía dịch vụ và giúp xác định câu hỏi cần kiểm tra tiếp.

## 3. Xác định phạm vi trước khi thu thập

Trước khi kết nối tới một dịch vụ, cần xác định rõ:

1. Tài sản, hostname, địa chỉ IP, URL hoặc endpoint được phép rà soát.
2. Môi trường và vùng mạng nằm trong phạm vi, chẳng hạn production, staging hoặc mạng lab.
3. Giao thức và cổng được phép kiểm tra.
4. Nguồn thực hiện kiểm tra và tài khoản được cấp nếu giao thức yêu cầu xác thực.
5. Thời gian, tần suất, giới hạn tốc độ và giới hạn số lần kết nối.
6. Các hành động bị loại trừ, chẳng hạn brute force, khai thác, thay đổi dữ liệu hoặc kiểm tra gây gián đoạn.
7. Đầu mối liên hệ và cách dừng hoạt động nếu xuất hiện ảnh hưởng ngoài dự kiến.

Chỉ kiểm tra tài sản thuộc phạm vi được tổ chức cho phép. Việc một host phản hồi trên Internet không đồng nghĩa với việc người kiểm tra có quyền gửi yêu cầu tùy ý tới host đó. Với nhà cung cấp hoặc đối tác, cần xác nhận phạm vi và điều kiện kiểm tra do bên có thẩm quyền chấp thuận.

Một lượt banner review thông thường nên giới hạn ở việc thiết lập kết nối có kiểm soát, thực hiện handshake hoặc request đọc phù hợp và lưu phản hồi. Không cần thử mật khẩu, khai thác lỗ hổng, gửi payload phá hoại hay mở rộng sang dải địa chỉ chưa được phê duyệt.

## 4. Các nguồn thu thập banner

Ưu tiên nguồn dữ liệu hiện có trước khi tạo thêm lưu lượng tới dịch vụ. Cách này giúp giảm tác động và cho phép đối chiếu thông tin từ nhiều góc nhìn.

| Nguồn | Thông tin có thể lấy | Giới hạn |
|---|---|---|
| CMDB/service catalog | Dịch vụ dự kiến, owner, hostname, port và phiên bản chuẩn | Có thể không phản ánh cấu hình đang chạy |
| API gateway/reverse proxy | Response header, route, upstream và cấu hình biên | Banner có thể thuộc proxy thay vì ứng dụng phía sau |
| Load balancer/CDN | TLS certificate, listener, protocol và response | Có thể kết thúc TLS hoặc sửa header trước khi chuyển tiếp |
| Cloud inventory | Public endpoint, listener, security group và resource | Không nhất thiết cho biết phản hồi ứng dụng thực tế |
| Configuration management | Phiên bản package, daemon và cấu hình host | Có thể khác với tiến trình đang chạy sau cập nhật hoặc thay đổi thủ công |
| Vulnerability management | Dịch vụ và phiên bản được nhận diện trong lần quét trước | Phụ thuộc phạm vi, thời điểm và cách nhận diện của công cụ |
| Log và telemetry | Request, handshake, lỗi và client đã kết nối | Chỉ bao phủ lưu lượng được ghi nhận |
| Kiểm tra trực tiếp có kiểm soát | Banner hoặc handshake mà client thực sự nhận được | Chỉ phản ánh điểm quan sát, thời điểm và đường mạng đã dùng |

Một nguồn có thể đáng tin cậy cho một thuộc tính nhưng không phù hợp cho thuộc tính khác. Ví dụ, cloud control plane là nguồn tốt để xác nhận trạng thái instance; HTTP response là nguồn quan sát tốt để biết header client nhận được; service owner là người cần xác nhận sản phẩm và phiên bản triển khai dự kiến.

## 5. Quy trình service banner review

### Bước 1: Chuẩn bị danh sách mục tiêu

Tạo danh sách mục tiêu từ inventory hoặc scope đã được phê duyệt. Mỗi mục tiêu nên có:

- Asset ID hoặc Endpoint ID.
- Hostname/FQDN và địa chỉ đã xác minh.
- Port và protocol dự kiến.
- Môi trường, mức phơi bày và owner.
- Nguồn xác định mục tiêu và thời điểm cập nhật.
- Giới hạn kiểm tra và cửa sổ thời gian.

Không suy ra thêm mục tiêu từ kết quả quan sát nếu mục tiêu mới nằm ngoài phạm vi. Ghi nhận phát hiện mới để xin xác nhận phạm vi hoặc chuyển cho owner xử lý.

### Bước 2: Thu thập thụ động

Trước khi mở kết nối, kiểm tra tài liệu, cấu hình gateway, certificate inventory, cloud listener và kết quả rà soát trước. Ghi rõ thông tin nào là cấu hình dự kiến và thông tin nào là quan sát runtime.

Thu thập thụ động có thể phát hiện sự khác biệt mà không tạo request mới. Ví dụ, cấu hình khai báo một web server dùng chứng thư mới nhưng certificate inventory cho thấy chứng thư sắp hết hạn; hoặc CMDB ghi một dịch vụ SSH đã ngừng trong khi cloud inventory vẫn có listener tương ứng.

### Bước 3: Thực hiện kết nối ít tác động

Với mục tiêu đã được phê duyệt, sử dụng công cụ phù hợp để gửi một request hoặc thực hiện handshake cần thiết. Giới hạn số lần thử, timeout và tốc độ. Tránh gửi dữ liệu nhạy cảm trong request và không theo đuổi các redirect sang hostname ngoài phạm vi.

Ví dụ, với một web endpoint thuộc môi trường kiểm thử được cho phép, có thể chỉ đọc response header:

~~~~bash
curl --head --max-time 5 https://service.example.test/
~~~~

Lệnh trên gửi HTTP HEAD và hiển thị các response header mà endpoint trả về. Một số ứng dụng không xử lý HEAD giống GET hoặc từ chối phương thức này; kết quả đó cần được ghi nhận, không tự động kết luận dịch vụ bị lỗi.

Để quan sát chứng thư và handshake TLS của hostname đã được phê duyệt:

~~~~bash
openssl s_client -connect service.example.test:443 -servername service.example.test </dev/null
~~~~

Lệnh này mở kết nối TLS tới một đích cụ thể và hiển thị thông tin handshake/chứng thư. Nó không chứng minh toàn bộ cấu hình TLS an toàn; cần phân tích chứng thư, tên miền, thời hạn và tham số giao thức theo tiêu chuẩn của tổ chức.

Với SSH hoặc SMTP, chỉ thực hiện handshake/greeting đọc thông tin theo hướng dẫn vận hành đã được phê duyệt. Không gửi lệnh thay đổi, thử thông tin xác thực hoặc dò các phương thức đăng nhập trong một lượt banner review.

### Bước 4: Lưu phản hồi nguyên gốc

Lưu dữ liệu cần thiết để có thể tái kiểm tra:

- Thời điểm bắt đầu và kết thúc.
- Mục tiêu, port, protocol và nguồn thực hiện.
- Công cụ và phiên bản công cụ.
- Phản hồi nguyên gốc hoặc phần trích xuất có thể kiểm chứng.
- Trạng thái kết nối, timeout, lỗi TLS hoặc HTTP status.
- Giới hạn quan sát, chẳng hạn chỉ thấy banner của proxy.

Không đưa token, cookie, dữ liệu cá nhân hoặc bí mật vào báo cáo nếu không cần thiết. Nếu phản hồi chứa thông tin nhạy cảm, lưu trong nơi có kiểm soát truy cập và chỉ trích dẫn phần tối thiểu trong ticket hoặc báo cáo.

### Bước 5: Chuẩn hóa và nhận diện

Chuyển phản hồi thành các trường có cấu trúc:

| Trường | Ví dụ |
|---|---|
| Observed service | HTTP server, SSH server, SMTP service |
| Observed product | Tên sản phẩm nếu có đủ bằng chứng |
| Observed version | Chuỗi phiên bản được công bố |
| Protocol | HTTP/1.1, HTTP/2, TLS, SSH hoặc SMTP |
| Certificate | Subject, SAN, issuer, serial và thời hạn |
| Response metadata | Status code, header, greeting hoặc handshake result |
| Observation point | Public edge, internal listener, proxy hoặc upstream |
| Confidence | High, medium hoặc low kèm lý do |

Giữ nguyên chuỗi quan sát ban đầu. Chuẩn hóa không được làm mất thông tin hoặc biến một chuỗi không rõ nghĩa thành một phiên bản chắc chắn.

### Bước 6: Đối chiếu và xác minh

So sánh kết quả với CMDB, service catalog, package inventory, cấu hình triển khai và thông tin do owner xác nhận. Nếu banner cho thấy phiên bản khác dự kiến, kiểm tra:

- Có reverse proxy, CDN hoặc load balancer đang trả banner không?
- TLS được kết thúc ở gateway hay trên host ứng dụng?
- Banner có thể bị tùy chỉnh hoặc cố ý loại bỏ phiên bản không?
- Có nhiều node phía sau cùng hostname và phản hồi không đồng nhất không?
- Cấu hình mới đã triển khai nhưng tiến trình cũ chưa được khởi động lại không?
- Dữ liệu nguồn có đúng môi trường và đúng thời điểm không?

Chỉ cập nhật phiên bản chuẩn sau khi đã xác minh nguồn có thẩm quyền. Nếu chưa đủ bằng chứng, ghi nhận “phiên bản quan sát được” và yêu cầu owner xác nhận.

### Bước 7: Đánh giá và giao xử lý

Phân loại phát hiện theo tác động, khả năng tiếp cận và độ tin cậy. Một banner tiết lộ số phiên bản không tự động là lỗ hổng. Cần xác định phiên bản đó có thực sự cũ, còn được hỗ trợ, có cấu hình dễ bị ảnh hưởng và có đường truy cập phù hợp hay không.

## 6. Đọc banner theo từng lớp dịch vụ

### HTTP và HTTPS

Response header có thể cho biết server, framework, proxy, cache hoặc cơ chế bảo vệ. Các header như Server hoặc X-Powered-By đôi khi tiết lộ sản phẩm và phiên bản. Trang lỗi mặc định cũng có thể hiển thị đường dẫn nội bộ hoặc tên máy.

Khi rà soát:

- Ghi nhận header từ đúng hostname, path và môi trường.
- Phân biệt header của CDN/gateway với header của ứng dụng.
- Kiểm tra trang lỗi và redirect có lộ hostname nội bộ hoặc stack trace không.
- Kiểm tra các header bảo mật phù hợp với ứng dụng, chẳng hạn HSTS, Content-Security-Policy và cookie flags.
- Không suy ra rằng thiếu một header nhận diện đồng nghĩa với dịch vụ đã được bảo vệ.

### SSH

SSH thường công bố chuỗi nhận diện giao thức và phần mềm server trong quá trình thiết lập kết nối. Chuỗi này có thể giúp xác định họ sản phẩm và phiên bản, nhưng có thể bị thay đổi bởi cấu hình hoặc bản phân phối của nhà cung cấp.

Rà soát banner SSH nên đi kèm kiểm tra cấu hình quản trị được phép: nguồn truy cập, MFA hoặc cơ chế xác thực mạnh, tài khoản được phép, chính sách khóa và log. Không dùng banner để tự động kết luận rằng một host dễ bị xâm nhập.

### SMTP và FTP

SMTP có thể trả greeting với tên máy chủ và công bố extension qua lệnh giao thức. FTP có thể công bố tên sản phẩm trong greeting. Những thông tin này giúp nhận diện dịch vụ và tìm cấu hình không mong đợi.

Kiểm tra xem:

- Dịch vụ có thực sự cần public hoặc partner-facing không?
- Tên máy chủ và thông tin phản hồi có tiết lộ cấu trúc nội bộ không?
- Extension hoặc tính năng không cần thiết có đang được công bố không?
- Dịch vụ truyền thông tin xác thực hoặc dữ liệu có dùng cơ chế bảo vệ phù hợp không?

Đối với FTP không mã hóa, cần đánh giá nhu cầu thay thế bằng phương thức truyền tệp an toàn. Không thử gửi thông tin đăng nhập thật trong quá trình banner review.

### TLS và chứng thư

Chứng thư TLS không phải banner văn bản thông thường, nhưng là một phần quan trọng của thông tin nhận diện dịch vụ. Kiểm tra:

- Subject và Subject Alternative Names có khớp hostname đang sử dụng không?
- Chứng thư có còn hiệu lực và chuỗi tin cậy có hợp lệ không?
- Issuer và loại chứng thư có phù hợp với môi trường không?
- Chứng thư sắp hết hạn hoặc đã bị thay thế chưa?
- Endpoint có hỗ trợ các phiên bản giao thức và cipher suite theo baseline không?

Việc đọc chứng thư đơn lẻ không xác minh đầy đủ cấu hình TLS. Cần dùng công cụ và tiêu chí kiểm tra TLS đã được tổ chức phê duyệt nếu muốn đánh giá giao thức sâu hơn.

### Database và dịch vụ nội bộ

Một số database listener trả metadata trong handshake. Những endpoint này thường không nên phơi bày rộng. Banner review cần xác định listener có nằm trong vùng mạng và phạm vi truy cập dự kiến không, đồng thời đối chiếu phiên bản với inventory của nền tảng.

Không gửi câu lệnh truy vấn, dữ liệu thử hoặc thông tin xác thực chỉ để lấy banner nếu giao thức có thể trả metadata trong handshake. Nếu cần xác thực để kiểm tra, phải có tài khoản thử được cấp và phạm vi riêng.

## 7. Hạn chế và độ tin cậy của kết quả

Banner có thể gây hiểu nhầm vì nhiều lý do:

- **Banner giả hoặc tùy chỉnh:** quản trị viên có thể thay chuỗi nhận diện; sản phẩm cũng có thể cố tình dùng chuỗi tương thích.
- **Proxy và gateway:** banner quan sát được có thể thuộc lớp biên, không phải server ứng dụng.
- **Backport bản vá:** nhà cung cấp hệ điều hành có thể vá lỗi mà không thay số phiên bản upstream.
- **Phiên bản không đầy đủ:** banner chỉ hiển thị major version hoặc tên sản phẩm, không có build và patch level.
- **Nhiều node:** các backend phía sau một hostname có thể chạy phiên bản hoặc cấu hình khác nhau.
- **Khác biệt theo nguồn:** public edge và internal listener có thể trả phản hồi khác nhau.
- **Thông tin lỗi thời:** cache, load balancer hoặc tài liệu cũ có thể khiến kết quả không phản ánh trạng thái hiện tại.

Vì vậy, hãy gắn độ tin cậy:

| Mức | Khi nào sử dụng |
|---|---|
| High | Phản hồi trực tiếp, mục tiêu rõ, có thể đối chiếu với nguồn triển khai hoặc owner |
| Medium | Nhận diện có cơ sở nhưng có proxy, thiếu build detail hoặc chưa xác minh backend |
| Low | Chuỗi mơ hồ, nguồn không rõ, timeout hoặc chỉ dựa trên suy đoán |

Không dùng banner đơn lẻ làm căn cứ duy nhất để kết luận một lỗ hổng tồn tại, đánh dấu tài sản đã được vá hoặc yêu cầu thay đổi production. Khi có nghi vấn, tạo nhiệm vụ xác minh bằng nguồn cấu hình hoặc công cụ đánh giá phù hợp.

## 8. Giảm thông tin không cần thiết trong banner

Banner có thể giúp người vận hành và công cụ giám sát, nhưng thông tin nhận diện quá chi tiết có thể hỗ trợ kẻ tấn công thu hẹp lựa chọn mục tiêu. Mục tiêu là chỉ công bố thông tin cần thiết cho chức năng và vận hành.

Các biện pháp thường dùng:

- Tắt hoặc chuẩn hóa header tiết lộ phiên bản chi tiết khi không cần thiết.
- Dùng trang lỗi chung, tránh hiển thị stack trace, đường dẫn file, tên host nội bộ hoặc cấu hình.
- Cấu hình proxy và gateway để không chuyển tiếp header nội bộ ngoài nhu cầu.
- Hạn chế thông tin greeting của dịch vụ mail hoặc truyền tệp theo chính sách.
- Không công bố phiên bản và metadata của dịch vụ quản trị ra vùng công khai.
- Giới hạn truy cập endpoint health, metrics, debug và diagnostic theo nguồn hoặc danh tính.
- Duy trì bản vá và baseline ngay cả khi banner đã được giảm thông tin.

Ẩn banner không thay thế việc vá lỗi hoặc phân đoạn mạng. Nếu một dịch vụ dễ bị tổn thương vẫn chạy và có thể tiếp cận, việc bỏ chuỗi phiên bản chỉ làm giảm một tín hiệu nhận diện chứ không loại bỏ điểm yếu.

## 9. Ưu tiên và xử lý phát hiện

Đánh giá phát hiện theo nhiều yếu tố:

| Yếu tố | Câu hỏi |
|---|---|
| Khả năng tiếp cận | Dịch vụ có public, partner-facing hay chỉ nằm trong vùng nội bộ? |
| Độ quan trọng | Dịch vụ có xử lý dữ liệu nhạy cảm hoặc điều khiển hệ thống trọng yếu không? |
| Phiên bản | Có bằng chứng phiên bản hết hỗ trợ hoặc nằm ngoài baseline không? |
| Cấu hình | Có thông tin nội bộ, trang lỗi chi tiết hoặc giao thức yếu được công bố không? |
| Quyền và kết nối | Dịch vụ sử dụng danh tính nào và có thể truy cập tài nguyên gì? |
| Độ tin cậy | Banner có được xác minh với cấu hình thực tế không? |
| Khả năng khai thác | Có lỗ hổng đã được xác nhận áp dụng cho đúng sản phẩm, phiên bản và cấu hình không? |

Ví dụ về cách phân loại:

| Phát hiện | Nhận định | Hướng xử lý |
|---|---|---|
| Web server công khai tiết lộ phiên bản cũ | Cần xác minh phiên bản thực tế và trạng thái hỗ trợ | Đối chiếu package/patch inventory, kiểm tra bản vá và cập nhật nếu cần |
| SSH banner xuất hiện trên host không có trong inventory | Có thể là tài sản hoặc listener ngoài dự kiến | Xác minh owner, môi trường, nguồn truy cập và lý do tồn tại |
| Trang lỗi hiển thị đường dẫn nội bộ và stack trace | Thông tin triển khai bị công bố | Dùng lỗi chung, tắt debug và kiểm tra log phía server |
| TLS certificate không khớp hostname | Có thể gây lỗi xác thực hoặc chỉ ra cấu hình sai | Xác minh DNS, SNI, certificate chain và cấu hình listener |
| SMTP greeting tiết lộ hostname nội bộ | Có thể làm lộ cấu trúc định danh | Chuẩn hóa greeting theo chính sách và rà soát cấu hình mail |
| Banner không tiết lộ phiên bản | Không đủ dữ liệu để kết luận phiên bản an toàn | Xác minh bằng package inventory hoặc cấu hình triển khai |

Mỗi phát hiện nên có owner, bằng chứng, mức độ tin cậy, tác động, hành động đề xuất, thời hạn và tiêu chí đóng. Sau khi khắc phục, thực hiện lại đúng phép kiểm tra đã được phê duyệt để xác nhận kết quả.

## 10. Ghi nhận kết quả trong inventory

Một bản ghi banner review có thể bao gồm:

| Trường | Nội dung cần lưu |
|---|---|
| Asset/Endpoint ID | Liên kết với tài sản hoặc endpoint chuẩn |
| Target | Hostname/IP, port, protocol và môi trường |
| Observation point | Public edge, internal listener, gateway hoặc upstream |
| Observed banner | Chuỗi phản hồi hoặc tham chiếu tới bằng chứng nguyên gốc |
| Identified service | Sản phẩm/giao thức được nhận diện |
| Version confidence | Độ tin cậy và nguồn xác minh |
| TLS details | Hostname, issuer, thời hạn và kết quả kiểm tra liên quan |
| Collection method | Công cụ, phiên bản, request/handshake và giới hạn |
| Timestamp | Thời điểm kiểm tra và nguồn thực hiện |
| Owner | Nhóm chịu trách nhiệm xác minh |
| Finding | Sai lệch, thông tin công bố hoặc vấn đề cấu hình |
| Status | New, under review, accepted, remediated hoặc verified |

Không nên đưa toàn bộ phản hồi có thể chứa thông tin nhạy cảm vào một bảng inventory mở cho nhiều người. Lưu bằng chứng chi tiết trong hệ thống phù hợp và tham chiếu bằng ID hoặc liên kết nội bộ có kiểm soát.

## 11. Theo dõi thay đổi banner

Banner có thể thay đổi khi nâng cấp phần mềm, thay proxy, cập nhật chứng thư, chuyển hạ tầng hoặc điều chỉnh cấu hình. Một thay đổi không được phê duyệt có thể là dấu hiệu drift hoặc tài sản mới.

Nên so sánh kết quả mới với baseline đã xác minh:

- Dịch vụ mới xuất hiện hoặc dịch vụ cũ biến mất.
- Product/version string thay đổi.
- Hostname, certificate issuer, SAN hoặc thời hạn chứng thư thay đổi.
- HTTP header hoặc trang lỗi thay đổi.
- Giao thức hoặc listener mới được mở.
- Public edge và internal listener bắt đầu trả kết quả khác nhau.
- Kết quả kiểm tra không còn thu thập được do timeout hoặc nguồn bị gián đoạn.

Không tự động coi mọi thay đổi banner là sự cố. Có thể đó là bản phát hành hợp lệ hoặc thay đổi gateway. Hãy đối chiếu với change record, owner và nguồn cấu hình. Nếu không tìm thấy thay đổi được phê duyệt, tạo yêu cầu xác minh và đánh giá mức phơi bày.

## 12. Ví dụ áp dụng: rà soát dịch vụ web production

Một ứng dụng có hostname công khai được ghi trong inventory là HTTPS trên cổng 443, sử dụng reverse proxy trước hai backend. Nhóm bảo mật được giao rà soát banner của hostname này trong một cửa sổ kiểm tra đã phê duyệt.

Nhóm đọc response header và chứng thư TLS từ public edge. Kết quả cho thấy header Server nhận diện reverse proxy, chứng thư còn hiệu lực nhưng một header khác tiết lộ tên framework. Nhóm đối chiếu với cấu hình gateway và thấy header framework được chuyển tiếp từ backend. CMDB ghi phiên bản framework đã được nâng cấp, nhưng chưa có bằng chứng runtime.

Nhóm không kết luận ngay rằng backend đang chạy phiên bản cũ. Họ ghi nhận chuỗi banner, thời điểm, hostname, điểm quan sát và độ tin cậy trung bình; sau đó yêu cầu owner xác minh package và image đang triển khai. Owner xác nhận phiên bản đã cập nhật, nhưng header cũ vẫn được cấu hình trong ứng dụng. Nhóm đề xuất chuẩn hóa header, kiểm tra lại sau release và cập nhật baseline.

| Bước | Bằng chứng | Kết quả |
|---|---|---|
| Kiểm tra phạm vi | Hostname, port và thời gian được phê duyệt | Mục tiêu hợp lệ |
| Quan sát HTTP/TLS | Response header và certificate metadata | Xác nhận thông tin public edge |
| Đối chiếu gateway | Cấu hình header forwarding | Xác định header đến từ backend |
| Owner xác minh | Package/image đang chạy | Phiên bản thực tế được xác nhận |
| Khắc phục | Thay đổi cấu hình header | Giảm thông tin công bố |
| Kiểm tra lại | Response header sau release | Xác nhận thay đổi đã có hiệu lực |

Ví dụ cho thấy banner review có giá trị khi kết hợp quan sát trực tiếp với cấu hình và xác nhận của owner. Một chuỗi nhận diện chỉ là điểm khởi đầu cho việc xác minh.

## 13. Danh sách tự kiểm tra

Trước khi kết thúc một lượt service banner review, hãy kiểm tra:

1. Mục tiêu, giao thức, cổng, nguồn kiểm tra và thời gian có nằm trong phạm vi được phê duyệt không?
2. Phương pháp có giới hạn ở request/handshake ít tác động và không thực hiện hành động ngoài mục đích không?
3. Đã lưu phản hồi, thời điểm, công cụ, nguồn và điểm quan sát chưa?
4. Đã phân biệt banner của proxy/gateway với thông tin của backend chưa?
5. Phiên bản quan sát có được đối chiếu với package inventory hoặc owner không?
6. Độ tin cậy của nhận diện và giới hạn dữ liệu có được ghi rõ không?
7. Thông tin nhạy cảm trong phản hồi có được bảo vệ khi lưu và chia sẻ không?
8. Phát hiện có owner, hành động, thời hạn và tiêu chí đóng không?
9. Thay đổi banner đã được đối chiếu với change record và baseline chưa?
10. Kiểm tra lại sau khắc phục có xác nhận đúng thay đổi mong muốn không?

Nếu thiếu bằng chứng hoặc không thể nhận diện chắc chắn, hãy ghi rõ điều chưa biết và nguồn cần xác minh. Một lượt banner review tốt giúp inventory phản ánh dịch vụ đang phơi bày, chỉ ra thông tin cần xử lý và tạo bằng chứng có thể kiểm tra lại mà không vượt quá phạm vi được phép.
