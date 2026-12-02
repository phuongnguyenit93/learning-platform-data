# Virtual host discovery: khám phá máy chủ ảo có kiểm soát

**Virtual host discovery** là quá trình xác định những website, ứng dụng hoặc dịch vụ web được phục vụ từ cùng một địa chỉ IP hay cùng một cụm hạ tầng nhưng được phân biệt bằng tên máy chủ. Một web server, reverse proxy, load balancer, CDN hoặc ingress controller có thể nhận yêu cầu đến cùng địa chỉ mạng rồi định tuyến đến ứng dụng khác nhau dựa trên tên miền được gửi trong yêu cầu.

Trong quản lý bề mặt tấn công, chỉ kiểm kê IP và cổng thường chưa đủ. Một IP có thể phục vụ nhiều virtual host như www.example.com, api.example.com, admin.example.com và staging.example.com. Mỗi tên có thể dẫn đến một ứng dụng, môi trường, chính sách xác thực hoặc tập dữ liệu khác nhau. Nếu một host bị bỏ sót, nhóm bảo mật có thể đánh giá thiếu điểm vào hoặc bỏ qua một dịch vụ cũ vẫn còn được công bố.

Khám phá virtual host cần được thực hiện trong phạm vi được phép, với danh sách tên miền và địa chỉ mục tiêu rõ ràng, tốc độ yêu cầu phù hợp và phương pháp xác minh có thể lặp lại. Mục tiêu là lập danh mục chính xác và phát hiện cấu hình không mong muốn, đồng thời tránh gây gián đoạn dịch vụ hoặc mở rộng kiểm thử sang hạ tầng không thuộc phạm vi.

## Virtual host hoạt động như thế nào?

Một máy chủ có thể nhận nhiều yêu cầu web trên cùng địa chỉ IP và cổng. Máy chủ hoặc lớp proxy cần biết tên dịch vụ mà client muốn truy cập để chọn cấu hình phù hợp.

Với HTTP/1.1, client thường gửi tên host trong header Host. Với HTTP/2, thông tin tương ứng được biểu diễn qua pseudo-header :authority. Với HTTPS, TLS diễn ra trước khi máy chủ có thể đọc header HTTP; client thường gửi tên máy chủ trong phần mở rộng **Server Name Indication (SNI)** của quá trình bắt tay TLS. SNI giúp máy chủ chọn chứng thư và cấu hình TLS phù hợp trước khi xử lý yêu cầu HTTP.

Do đó, cần phân biệt hai thông tin:

- **SNI:** tên máy chủ được client khai báo trong quá trình bắt tay TLS; ảnh hưởng đến việc chọn chứng thư và cấu hình TLS.
- **Host / :authority:** tên host trong yêu cầu HTTP; thường được dùng để chọn virtual host hoặc route ứng dụng.

Trong nhiều hệ thống, hai giá trị này phải khớp nhau. Nếu SNI và Host khác nhau, proxy có thể từ chối yêu cầu, trả về virtual host mặc định hoặc xử lý theo chính sách riêng. Không nên kết luận một host không tồn tại chỉ từ một lần thử với cặp giá trị không phù hợp.

~~~mermaid
flowchart TD
    CLIENT[Trình duyệt hoặc client] --> IP[Địa chỉ IP và cổng 443]
    IP --> TLS[TLS handshake: SNI]
    TLS --> CERT[Chọn chứng thư và cấu hình TLS]
    CERT --> HTTP[Yêu cầu HTTP: Host / :authority]
    HTTP --> ROUTER[Web server / reverse proxy / ingress]
    ROUTER --> A[Virtual host: www.example.com]
    ROUTER --> B[Virtual host: api.example.com]
    ROUTER --> C[Virtual host: admin.example.com]
~~~

Ví dụ, ba tên miền có thể cùng phân giải về một địa chỉ IP nhưng được định tuyến đến ba backend khác nhau. Ngược lại, một tên miền có thể được phân giải qua CDN hoặc load balancer đến nhiều máy chủ phía sau. Vì vậy, quan hệ giữa tên miền, IP và ứng dụng không nhất thiết là một-một.

## Phân biệt DNS discovery và virtual host discovery

DNS discovery tìm các tên và bản ghi có thể phân giải. Virtual host discovery tìm hiểu máy chủ web phản hồi như thế nào khi nhận một tên host cụ thể. Hai hoạt động bổ sung cho nhau nhưng không tạo ra cùng một tập kết quả.

| Khía cạnh | DNS discovery | Virtual host discovery |
|---|---|---|
| Đối tượng quan sát | Tên miền, subdomain, bản ghi và nameserver | Hostname được web server hoặc proxy nhận và định tuyến |
| Nguồn dữ liệu | DNS zone, API DNS, hồ sơ tên miền, dữ liệu chứng thư | Cấu hình web/proxy/ingress, log, yêu cầu HTTP/TLS có kiểm soát |
| Kết quả | Tên có bản ghi hoặc dấu vết DNS | Host được phục vụ, route hoặc phản hồi trên IP/port cụ thể |
| Giới hạn | Host nội bộ hoặc không có bản ghi công khai có thể bị bỏ sót | Host có thể được cấu hình nhưng không thể truy cập từ vị trí kiểm tra |
| Sai lệch thường gặp | Wildcard DNS hoặc bản ghi cũ tạo cảm giác có nhiều host hoạt động | Default vhost, catch-all hoặc trang lỗi chung tạo false positive |

Một hostname không phân giải công khai vẫn có thể được cấu hình trong reverse proxy và truy cập qua mạng nội bộ. Một tên có bản ghi DNS cũng không chứng minh ứng dụng đích còn hoạt động. Cần đối chiếu DNS, cấu hình định tuyến và phản hồi thực tế.

## Vì sao cần khám phá virtual host?

Virtual host discovery hỗ trợ:

- Bổ sung các điểm vào web và API còn thiếu trong attack surface inventory.
- Nhận diện môi trường staging, test, demo hoặc cổng quản trị vô tình được công bố.
- Phát hiện host cũ, host không rõ chủ sở hữu hoặc host trỏ đến backend không còn được quản lý.
- Đối chiếu tên miền với ứng dụng, nhóm sở hữu, môi trường và dữ liệu được xử lý.
- Kiểm tra cấu hình default virtual host, catch-all route và hành vi khi Host không hợp lệ.
- Xác định sự khác nhau giữa cấu hình dự kiến và những host đang thực sự được phục vụ.
- Hỗ trợ đánh giá thay đổi khi thêm hostname, chuyển backend, thay CDN hoặc tái cấu trúc ingress.

Một host được phát hiện không tự động là lỗ hổng. Cần xác minh chủ sở hữu, mục đích, môi trường, mức độ tiếp cận, cơ chế xác thực và dữ liệu trước khi xếp hạng rủi ro.

## Nguồn dữ liệu để tìm virtual host

Nên bắt đầu bằng dữ liệu có thẩm quyền và các nguồn quan sát thụ động. Chúng thường cung cấp danh sách ứng viên tốt mà không cần tạo nhiều lưu lượng đến dịch vụ.

| Nguồn | Thông tin có thể thu thập | Điều cần xác minh |
|---|---|---|
| DNS zone và DNS provider | A/AAAA, CNAME, wildcard, alias và các tên đang được quản lý | Bản ghi còn hiệu lực và trỏ đến tài nguyên nào |
| Registrar và danh mục domain | Tên miền đăng ký, subdomain đã khai báo, chủ sở hữu | Quyền sở hữu và mục đích sử dụng hiện tại |
| Certificate inventory và Certificate Transparency | Tên trong Subject Alternative Name (SAN), wildcard certificate | Chứng thư có thuộc phạm vi tổ chức và host còn hoạt động không |
| Web server và reverse proxy | Server block, virtual host, route theo hostname và default host | Cấu hình đang được triển khai ở môi trường nào |
| Load balancer, CDN và WAF | Listener, host rule, origin và route | Host được công bố qua lớp nào, backend nào nhận yêu cầu |
| Kubernetes ingress và service mesh | Host rule, ingress, gateway và service đích | Namespace, workload và nhóm chịu trách nhiệm |
| IaC và repository cấu hình | Cấu hình dự kiến, lịch sử thay đổi và review | Trạng thái cấu hình trong repository có khớp môi trường đang chạy không |
| Log DNS, HTTP và TLS | Tên host được truy cập, SNI, mã phản hồi và thời điểm | Log có đủ phạm vi, thời hạn và ngữ cảnh để xác minh không |
| CMDB và service catalog | Tên dịch vụ, chủ sở hữu, môi trường và phụ thuộc | Tài sản khai báo có khớp cấu hình thực tế không |

Certificate Transparency có thể gợi ý hostname từng được đưa vào chứng thư công khai, nhưng không chứng minh host còn hoạt động, tổ chức còn sở hữu nó hoặc dịch vụ vẫn nằm trong phạm vi kiểm thử. Tương tự, một tên trong repository cấu hình có thể là cấu hình cũ chưa được triển khai. Ghi lại nguồn và mức độ tin cậy của từng phát hiện.

## Quy trình virtual host discovery có kiểm soát

### 1. Xác định phạm vi và quyền thực hiện

Trước khi gửi yêu cầu, xác nhận bằng văn bản:

- Tên miền, subdomain, IP, hostname và cổng được phép kiểm tra.
- Môi trường được phép: production, staging, test hay môi trường riêng.
- Địa chỉ nguồn hoặc máy kiểm thử được sử dụng.
- Khoảng thời gian, tốc độ yêu cầu và giới hạn tổng số yêu cầu.
- Loại phương thức được phép, chẳng hạn chỉ GET hoặc HEAD đến đường dẫn gốc.
- Người liên hệ vận hành và cách dừng kiểm tra nếu có dấu hiệu ảnh hưởng.
- Hệ thống của bên thứ ba hoặc CDN có nằm trong phạm vi hay cần phê duyệt riêng.

Không suy rộng phạm vi từ một IP dùng chung. Một địa chỉ IP của CDN, cloud hoặc nhà cung cấp hosting có thể phục vụ nhiều khách hàng. Chỉ kiểm tra hostname và tài nguyên đã được xác nhận thuộc phạm vi.

### 2. Thu thập danh sách hostname ứng viên

Tổng hợp tên từ DNS zone, danh mục domain, chứng thư, cấu hình proxy/ingress, repository, log và chủ sở hữu dịch vụ. Chuẩn hóa chữ thường, dấu chấm cuối tên DNS và quan hệ giữa subdomain với registered domain. Gắn nguồn phát hiện, thời điểm và trạng thái xác minh.

Ưu tiên danh sách được khai báo hoặc quan sát từ hệ thống của tổ chức. Nếu có hostname suy luận từ dữ liệu thụ động, đánh dấu là ứng viên để xác minh; không mặc định đó là tài sản được phép kiểm thử.

### 3. Lập baseline cho IP và dịch vụ

Với từng IP/port đã được cho phép, ghi nhận:

- Kết nối có thành công không và giao thức đang sử dụng.
- Phản hồi khi gửi yêu cầu với hostname hợp lệ đã biết.
- Phản hồi khi không gửi Host hoặc dùng tên mặc định theo quy trình được phê duyệt.
- Chứng thư TLS, SAN, issuer, thời hạn và tên được máy chủ chọn theo SNI.
- Header, mã trạng thái, redirect và đặc điểm nội dung phản hồi.

Baseline giúp nhận ra host mới khác với default site hoặc trang lỗi chung. Nếu IP nằm sau CDN hoặc load balancer, ghi rõ lớp trung gian và không suy ra backend chỉ từ IP quan sát được.

### 4. Xác minh từng hostname trong allowlist

Gửi yêu cầu giới hạn đến từng hostname đã được xác nhận thuộc phạm vi. Với HTTP, Host header cho phép kiểm tra route theo tên. Với HTTPS, cần giữ hostname trong URL và ánh xạ kết nối đến IP mục tiêu để client gửi đúng SNI và Host.

Ví dụ minh họa với IP tài liệu 192.0.2.10 và hostname thuộc môi trường thử nghiệm portal.example.com:

~~~bash
# HTTP: gửi Host header đến IP đã được cho phép
curl --head --max-time 5 -H "Host: portal.example.com" http://192.0.2.10/

# HTTPS: giữ hostname cho SNI và Host, nhưng kết nối đến IP chỉ định
curl --head --max-time 5 --resolve portal.example.com:443:192.0.2.10 https://portal.example.com/

# Kiểm tra TLS certificate được chọn theo SNI
openssl s_client -connect 192.0.2.10:443 -servername portal.example.com
~~~

Các lệnh trên chỉ là ví dụ kiểm tra kết nối và phản hồi cơ bản; thay hostname và IP bằng mục tiêu cụ thể đã được phê duyệt. Phương thức HEAD có thể không được ứng dụng hỗ trợ. Nếu nhận 405 hoặc phản hồi không đại diện, chỉ chuyển sang một GET đến đường dẫn gốc khi điều đó nằm trong phạm vi đã duyệt. Không gửi payload thử khai thác hoặc dò đường dẫn không được phê duyệt.

### 5. So sánh phản hồi và phân loại kết quả

Không kết luận chỉ từ mã trạng thái HTTP. Ghi nhận nhiều dấu hiệu:

- Mã trạng thái, header và chuỗi redirect.
- Chứng thư TLS được chọn, SAN và tên trên chứng thư.
- Tiêu đề trang, loại nội dung và kích thước phản hồi.
- Dấu hiệu nhận diện ứng dụng hoặc trang lỗi.
- Sự khác biệt so với hostname hợp lệ đã biết và default vhost.
- Khả năng lặp lại kết quả ở cùng điều kiện.

Nếu nhiều hostname trả về cùng một nội dung, có thể đó là default site, wildcard route, trang lỗi chung hoặc ứng dụng dùng chung. Nếu chỉ một số tên trả về nội dung khác biệt ổn định, đó là dấu hiệu cần đối chiếu với cấu hình và chủ sở hữu. Nội dung khác biệt vẫn chưa đủ để khẳng định host thuộc tổ chức hoặc có lỗ hổng.

### 6. Xác minh với cấu hình và chủ sở hữu

Đối chiếu hostname phát hiện được với server block, virtual host, listener rule, ingress, CDN host rule và cấu hình ứng dụng. Hỏi chủ sở hữu:

- Host này phục vụ ứng dụng hoặc môi trường nào?
- Có cần công khai hay chỉ dùng nội bộ?
- Backend và dữ liệu đích là gì?
- Ai phê duyệt việc tạo và thay đổi hostname?
- Có phụ thuộc DNS, chứng thư, CDN hoặc nhà cung cấp nào không?
- Khi ngừng dịch vụ, ai chịu trách nhiệm thu hồi host và tài nguyên?

### 7. Cập nhật inventory và xử lý phát hiện

Với mỗi hostname đã xác minh, ghi tên, IP/đích, cổng, giao thức, SNI, ứng dụng, môi trường, mức tiếp cận, chủ sở hữu, nguồn phát hiện và ngày xác minh. Nếu host không rõ mục đích, gắn trạng thái chờ xác minh cùng người xử lý và thời hạn. Chỉ thay đổi DNS hoặc cấu hình route theo quy trình change management và sau khi đánh giá phụ thuộc.

### 8. Lưu bằng chứng và đóng hoạt động

Lưu thời gian kiểm tra, nguồn thực hiện, mục tiêu, cấu hình yêu cầu, mã phản hồi, chứng thư và kết luận. Ghi rõ hostname đã xác minh, ứng viên chưa xác minh, false positive và phần không kiểm tra được. Thông báo kết quả cho chủ sở hữu và cập nhật inventory trước khi đóng hoạt động.

## Cách nhận diện default virtual host và false positive

Một IP có thể trả lời cho mọi Host header bằng cùng một trang mặc định. Điều này không chứng minh mọi hostname đều được cấu hình riêng. Các nguyên nhân thường gặp:

- **Default virtual host:** server trả về một website mặc định khi Host không khớp cấu hình.
- **Catch-all route:** proxy hoặc ứng dụng nhận mọi hostname và chuyển đến cùng một backend.
- **Wildcard DNS:** nhiều tên chưa được khai báo riêng vẫn phân giải về cùng một IP.
- **Trang lỗi dùng chung:** reverse proxy trả cùng một 404 hoặc trang từ chối cho nhiều hostname.
- **CDN hoặc shared hosting:** nhiều khách hàng dùng chung IP; hostname mới chỉ có thể được định tuyến nếu đã đăng ký trong cấu hình của nhà cung cấp.
- **Redirect chuẩn hóa:** nhiều host chuyển về một hostname chính, khiến phản hồi trông giống nhau.
- **WAF hoặc rate limiting:** phản hồi 403, 429 hoặc trang kiểm tra có thể che khuất ứng dụng thực tế.

Để giảm false positive:

1. So sánh với hostname hợp lệ đã biết trên cùng IP và cổng.
2. So sánh với phản hồi mặc định khi không có Host hoặc dùng host kiểm tra đã được phê duyệt.
3. Giữ SNI và Host đúng hostname khi kiểm tra HTTPS.
4. Ghi lại redirect và hostname cuối cùng sau redirect.
5. Lặp lại một số phép kiểm tra ở điều kiện ổn định, với số lượng yêu cầu thấp.
6. Đối chiếu với cấu hình định tuyến hoặc xác nhận của chủ sở hữu.

Không dùng một dấu hiệu đơn lẻ như status 200, chứng thư wildcard hoặc cùng IP để khẳng định hostname là một virtual host đang hoạt động.

## Phân tích kết quả và ưu tiên rủi ro

Sau khi xác minh, phân loại kết quả theo trạng thái và mức độ quan trọng:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Đã xác minh và được phê duyệt | Host thuộc phạm vi, có mục đích và chủ sở hữu | Bổ sung hoặc cập nhật inventory, duy trì giám sát |
| Đã xác minh nhưng không rõ nhu cầu | Host tồn tại nhưng chưa có mục đích hiện hành | Yêu cầu chủ sở hữu xác nhận và lập kế hoạch giữ hoặc ngừng |
| Host thử nghiệm công khai | Host thuộc môi trường test/staging nhưng có thể tiếp cận từ Internet | Đánh giá dữ liệu, xác thực, debug và giới hạn truy cập |
| Default/catch-all | Phản hồi không chứng minh có virtual host riêng | Ghi nhận hành vi mặc định, không tính thành host đã xác minh |
| Ứng viên chưa xác minh | Có dấu vết từ DNS, chứng thư hoặc log nhưng chưa xác nhận quyền sở hữu | Tìm nguồn có thẩm quyền và người chịu trách nhiệm |
| Ngoài phạm vi hoặc của bên thứ ba | Tên hoặc IP thuộc bên khác hoặc chưa có phê duyệt | Dừng kiểm tra chủ động, chuyển thông tin cho đầu mối phù hợp |

Mức ưu tiên nên xét khả năng tiếp cận, mức nhạy dữ liệu, quyền quản trị, mức quan trọng nghiệp vụ, tình trạng xác thực, trạng thái hỗ trợ và độ chắc chắn của bằng chứng. Một host quản trị công khai hoặc một môi trường thử nghiệm chứa dữ liệu thật thường cần được xem xét sớm hơn một host tài liệu công khai đã được thiết kế và kiểm soát đúng mục đích.

## Ví dụ: phát hiện hostname staging trên IP dùng chung

Một nhóm vận hành có IP của load balancer production và danh sách hai hostname đã được phê duyệt: www.example.com và api.example.com. Khi đối chiếu cấu hình ingress, nhóm thấy một hostname cũ staging.example.com trong một file cấu hình lịch sử. DNS hiện tại không còn bản ghi cho tên này.

Nhóm cần xác minh theo các bước:

1. Kiểm tra repository cấu hình hiện tại và lịch sử triển khai để xác định hostname còn được cấu hình không.
2. Hỏi nhóm ứng dụng xem staging đã chuyển môi trường hoặc ngừng hoạt động chưa.
3. Nếu được phê duyệt, gửi một yêu cầu HTTPS giới hạn đến IP load balancer với SNI và Host là staging.example.com.
4. So sánh chứng thư, redirect, status và nội dung với hai hostname đã biết cùng default response.
5. Nếu nhận phản hồi giống default vhost, ghi nhận đây là hành vi mặc định; chưa kết luận staging còn hoạt động.
6. Nếu có route riêng, đối chiếu backend, quyền truy cập và chủ sở hữu trước khi xác định rủi ro.
7. Nếu staging đã ngừng, lập change request để loại bỏ cấu hình còn sót, kiểm tra phụ thuộc rồi cập nhật inventory.

Ví dụ cho thấy một tên trong cấu hình cũ không đủ chứng minh host đang hoạt động; DNS không còn bản ghi cũng không chứng minh cấu hình route đã được gỡ. Cần phối hợp dữ liệu cấu hình, kiểm tra có kiểm soát và xác nhận của chủ sở hữu.

## An toàn vận hành khi discovery

Virtual host discovery có thể tạo tải hoặc kích hoạt cơ chế bảo vệ nếu thực hiện quá nhanh hay ngoài phạm vi. Cần duy trì các giới hạn:

- Dùng allowlist hostname, IP và cổng đã được duyệt; không tự mở rộng sang IP lân cận hoặc tenant dùng chung.
- Giới hạn tốc độ, số lần thử và thời gian kiểm tra; bắt đầu với một yêu cầu nhẹ cho mỗi hostname.
- Ưu tiên HEAD hoặc GET đến đường dẫn gốc; không gửi payload khai thác, tải lên tệp hoặc thực hiện hành động làm thay đổi dữ liệu.
- Tránh brute force hostname quy mô lớn, fuzzing hoặc quét cổng ngoài phạm vi đã duyệt.
- Không cố vượt WAF, CAPTCHA, cơ chế xác thực hoặc biện pháp giới hạn truy cập.
- Theo dõi 429, 5xx, độ trễ bất thường và cảnh báo vận hành; dừng kiểm tra nếu có dấu hiệu ảnh hưởng.
- Tôn trọng giới hạn và điều khoản của CDN, cloud, shared hosting và nhà cung cấp bên thứ ba.
- Lưu bằng chứng tối thiểu cần thiết, không thu thập nội dung người dùng hoặc dữ liệu nhạy cảm không liên quan.

Nếu phát hiện dấu hiệu lộ dữ liệu hoặc truy cập trái phép trong quá trình kiểm tra, dừng thao tác và chuyển sang quy trình báo cáo/ứng phó sự cố của tổ chức. Không tiếp tục khám phá để xác định mức độ khai thác nếu chưa có phê duyệt riêng.

## Duy trì virtual host inventory theo thay đổi

Virtual host có thể được thêm hoặc gỡ khi triển khai ứng dụng, đổi CDN, thay ingress, hợp nhất domain hoặc kết thúc chiến dịch. Nên kích hoạt cập nhật inventory khi:

- DNS record, chứng thư hoặc nameserver thay đổi.
- Có listener, host rule, ingress hoặc virtual host mới.
- Ứng dụng chuyển backend hoặc môi trường.
- Dịch vụ SaaS, CDN hoặc nhà cung cấp được thêm, thay hoặc ngừng.
- Có thay đổi về mức công khai, xác thực hoặc quyền quản trị.
- Phát hiện hostname không rõ chủ sở hữu hoặc phản hồi khác với baseline.

Mỗi bản ghi nên có ngày xác minh gần nhất và nguồn bằng chứng. Host quan trọng hoặc công khai nên được rà soát thường xuyên hơn host nội bộ ít thay đổi. Khi ngừng host, xác nhận cả DNS, route, chứng thư, backend, tài khoản tích hợp và phụ thuộc của ứng dụng.

Các chỉ số hữu ích gồm số hostname đã xác minh, số host chưa có chủ sở hữu, số host thử nghiệm đang công khai, số host chỉ xuất hiện trong nguồn lịch sử, tỷ lệ host có baseline và thời gian xử lý host mồ côi. Chỉ số cần tách hostname đã xác minh khỏi ứng viên hoặc phản hồi mặc định để không làm sai lệch quy mô bề mặt tấn công.

## Những nhầm lẫn thường gặp

- **Một IP chỉ có một website.** Reverse proxy, web server và CDN có thể phục vụ nhiều hostname trên cùng IP.
- **Tên có DNS record nghĩa là virtual host đang hoạt động.** DNS chỉ cho biết cách phân giải tên; cần xác minh route và phản hồi dịch vụ.
- **Tên xuất hiện trong chứng thư nghĩa là host còn hoạt động.** Chứng thư có thể cũ, được cấp cho nhiều tên hoặc do bên thứ ba quản lý.
- **HTTP Host và TLS SNI là một thông tin.** Chúng xuất hiện ở các lớp khác nhau và có thể được xử lý độc lập.
- **Status 200 chứng minh host hợp lệ.** Default site hoặc catch-all route cũng có thể trả 200 cho mọi hostname.
- **Không có DNS công khai nghĩa là không có virtual host.** Host nội bộ hoặc host được truy cập qua proxy có thể không có bản ghi công khai.
- **Có thể kiểm tra mọi hostname tìm thấy trên một IP.** IP dùng chung có thể phục vụ bên thứ ba; cần xác nhận phạm vi trước khi gửi yêu cầu.
- **Discovery cần gửi thật nhiều hostname để chắc chắn.** Danh sách ứng viên có nguồn và phép kiểm tra giới hạn thường tạo kết quả đáng tin cậy hơn lưu lượng lớn không có kiểm soát.

## Tự kiểm tra

1. Virtual host được phân biệt như thế nào khi nhiều hostname dùng chung một địa chỉ IP?
2. SNI khác Host header ở thời điểm và chức năng nào trong quá trình kết nối HTTPS?
3. Vì sao DNS discovery và virtual host discovery cần được đối chiếu với nhau?
4. Những dấu hiệu nào giúp phân biệt một virtual host riêng với default site hoặc catch-all route?
5. Vì sao cần giữ đúng hostname trong URL khi dùng curl --resolve để kiểm tra HTTPS?
6. Những giới hạn nào cần được xác nhận trước khi thực hiện discovery trên IP của CDN hoặc shared hosting?

## Kết luận

Virtual host discovery giúp phát hiện các website và dịch vụ web được định tuyến theo hostname trên cùng một IP hoặc cụm hạ tầng. Quy trình đáng tin cậy kết hợp nguồn DNS, chứng thư, cấu hình proxy/ingress và log với các phép kiểm tra HTTP/TLS giới hạn trong allowlist. Việc phân biệt SNI với Host, thiết lập baseline, nhận diện default/catch-all, xác minh chủ sở hữu và lưu bằng chứng giúp inventory phản ánh đúng những điểm vào đang hoạt động, đồng thời hạn chế false positive và rủi ro vận hành.
