# Khám phá tài sản trong phạm vi cho phép

> Chương: Thực hành tổng hợp  
> Đề bài: Khám phá tài sản trong phạm vi cho phép

## Mục tiêu thực hành

Sau bài thực hành, người học có thể:

- Đọc và chuyển một văn bản ủy quyền thành phạm vi khám phá có thể kiểm tra được.
- Xác định tài sản được phép kiểm tra, tài sản bị loại trừ, giới hạn thời gian và giới hạn kỹ thuật.
- Thu thập dữ liệu tài sản từ nguồn nội bộ, nguồn công khai và các phép kiểm tra chủ động có kiểm soát.
- Phát hiện tên miền, địa chỉ IP, dịch vụ, endpoint, tài nguyên cloud, danh tính kỹ thuật và thành phần bên thứ ba có liên quan.
- Phân biệt tài sản đã xác minh, tài sản suy đoán, tài sản do bên thứ ba quản lý và tài sản ngoài phạm vi.
- Ghi lại bằng chứng, nguồn dữ liệu, thời điểm, người thực hiện và mức độ tin cậy.
- Dừng hoạt động khi gặp dấu hiệu vượt phạm vi, ảnh hưởng dịch vụ hoặc thiếu quyền cho phép.
- Bàn giao danh sách tài sản có thể truy vết cho bước lập attack surface register.

## 1. Bối cảnh và yêu cầu

Một nhóm bảo mật được giao khám phá tài sản của hệ thống quản lý đơn hàng trước khi đánh giá bề mặt tấn công. Hệ thống có website, API dành cho ứng dụng di động, một số dịch vụ nội bộ, tài nguyên cloud và nhà cung cấp gửi email.

Nhóm cần trả lời các câu hỏi:

1. Những tài sản nào thuộc hệ thống và ai chịu trách nhiệm?
2. Những điểm vào nào có thể truy cập từ Internet hoặc từ mạng nội bộ?
3. Những dịch vụ nào đang hoạt động và chúng phục vụ mục đích gì?
4. Tài sản nào được quản lý bởi nhà cung cấp hoặc đơn vị khác?
5. Bằng chứng nào xác nhận một tài sản thực sự tồn tại và thuộc phạm vi?
6. Có tài sản nào chưa rõ chủ sở hữu hoặc có dấu hiệu bị phơi lộ?
7. Những giới hạn nào phải tuân thủ trong quá trình khám phá?

Mục tiêu của bài thực hành là tạo một bản ghi khám phá có thể kiểm tra lại. Kết quả không phải là một danh sách tên miền hoặc IP rời rạc. Mỗi phát hiện phải gắn với phạm vi được phép, nguồn dữ liệu, bằng chứng và quyết định xử lý.

## 2. Xác định phạm vi trước khi khám phá

Khám phá tài sản có thể tạo lưu lượng mạng, truy vấn DNS, yêu cầu HTTP hoặc thay đổi trạng thái nếu thực hiện sai cách. Vì vậy, người thực hiện phải xác minh quyền và giới hạn trước khi chạy bất kỳ phép kiểm tra chủ động nào.

Một yêu cầu ủy quyền tối thiểu cần nêu:

| Thành phần | Nội dung cần xác nhận |
|---|---|
| Chủ thể phê duyệt | Người hoặc đơn vị có thẩm quyền cho phép hoạt động |
| Đơn vị thực hiện | Nhóm, nhà thầu hoặc cá nhân được giao nhiệm vụ |
| Mục tiêu | Lý do khám phá và câu hỏi cần trả lời |
| Tài sản trong phạm vi | Domain, IP, CIDR, tài khoản cloud, ứng dụng, API hoặc môi trường |
| Tài sản loại trừ | Hệ thống sản xuất nhạy cảm, tenant khách hàng, nhà cung cấp hoặc tài sản không được phép |
| Phương pháp | Nguồn thụ động, truy vấn DNS, kiểm tra HTTP, quét cổng hoặc API inventory |
| Thời gian | Ngày bắt đầu, ngày kết thúc và khung giờ cho phép |
| Giới hạn tải | Tốc độ, số kết nối đồng thời, timeout và retry |
| Hành động bị cấm | Khai thác lỗ hổng, brute force, thay đổi dữ liệu, từ chối dịch vụ hoặc truy cập dữ liệu người dùng |
| Liên hệ khẩn cấp | Người có thể yêu cầu dừng hoặc xử lý sự cố |
| Lưu trữ bằng chứng | Vị trí lưu, thời hạn lưu và nhóm được quyền truy cập |

Không coi việc một tài sản có liên kết với công ty là bằng chứng đủ để kiểm tra. Quyền sở hữu, quyền quản trị và quyền kiểm thử là ba khái niệm khác nhau. Một tên miền có thể do công ty sở hữu nhưng đang trỏ đến dịch vụ của bên thứ ba; một địa chỉ IP có thể dùng chung; một tài khoản cloud có thể chứa nhiều môi trường với chủ sở hữu khác nhau.

### 2.1. Mẫu phạm vi được phê duyệt

Ví dụ giả định dùng trong bài:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Engagement ID | AS-2026-017 |
| Hệ thống | OrderHub |
| Domain được phép | orderhub.example.com |
| Subdomain được phép | api.orderhub.example.com, admin.orderhub.example.com |
| Dải IP được phép | 192.0.2.16/28 |
| Môi trường | Staging |
| Cloud account | Tài khoản staging có ID được ghi trong hồ sơ nội bộ |
| Khung giờ | 09:00–17:00 ngày làm việc |
| Phương pháp chủ động | DNS, HTTP HEAD/GET giới hạn, kiểm tra cổng theo danh sách đã duyệt |
| Tốc độ tối đa | 2 yêu cầu mỗi giây cho mỗi host |
| Không được phép | Khai thác, đăng nhập thử bằng mật khẩu đoán, tải dữ liệu khách hàng, kiểm tra tenant khác |
| Liên hệ dừng | Chủ sở hữu dịch vụ trực ca |

Các tên miền và địa chỉ trong ví dụ được dùng để minh họa tài liệu. Khi thực hành thật, chỉ thay bằng mục tiêu đã được phê duyệt và kiểm tra lại chính tả, dải mạng, tài khoản, môi trường cùng thời hạn.

### 2.2. Chuyển phạm vi thành allowlist và denylist

Tạo hai danh sách độc lập:

- Allowlist: mục tiêu, phương pháp và khoảng thời gian được phê duyệt.
- Denylist: mục tiêu không được chạm tới, kể cả khi phát hiện trong quá trình khám phá.

Allowlist nên có định danh cụ thể. Ví dụ, ghi chính xác hostname, CIDR hoặc cloud account thay vì dùng cụm từ chung như “toàn bộ hệ thống công ty”.

Denylist phải được áp dụng xuyên suốt quy trình. Nếu kết quả DNS cho thấy hostname trỏ đến IP thuộc dải của nhà cung cấp hoặc một hệ thống ngoài phạm vi, không tự động mở rộng kiểm tra. Ghi nhận quan hệ và yêu cầu chủ sở hữu xác nhận.

### 2.3. Kiểm tra điều kiện dừng

Dừng hoạt động và liên hệ đầu mối khi xảy ra một trong các trường hợp:

- Không xác định được tài sản có thuộc phạm vi được duyệt hay không.
- Phát hiện địa chỉ IP, tenant hoặc hostname thuộc khách hàng hay nhà cung cấp.
- Dịch vụ phản hồi chậm bất thường, phát sinh lỗi hàng loạt hoặc cảnh báo quá tải.
- Hệ thống yêu cầu xác thực bằng tài khoản không được cấp.
- Phép kiểm tra có nguy cơ ghi, xóa hoặc làm thay đổi dữ liệu.
- Chủ sở hữu, đội vận hành hoặc người phê duyệt yêu cầu dừng.
- Thời hạn ủy quyền đã hết hoặc môi trường đã thay đổi.
- Phát hiện dữ liệu nhạy cảm ngoài dự kiến.

Ghi lại thời điểm dừng, mục tiêu, phương pháp đang chạy, dấu hiệu quan sát được và người đã nhận thông báo.

## 3. Lập kế hoạch khám phá

Chia hoạt động thành các giai đoạn để giảm rủi ro và tăng khả năng truy vết.

| Giai đoạn | Hoạt động | Đầu ra |
|---|---|---|
| 1. Xác minh ủy quyền | Đọc scope, allowlist, denylist, cửa sổ thời gian | Hồ sơ phạm vi |
| 2. Thu thập nội bộ | CMDB, DNS nội bộ, cloud inventory, CI/CD, API gateway | Danh sách tài sản ban đầu |
| 3. Khám phá thụ động | Certificate inventory, tài liệu công khai, dữ liệu DNS đã có | Candidate assets |
| 4. Xác minh nhẹ | DNS lookup, HTTP HEAD/GET giới hạn, metadata read-only | Bằng chứng xác minh |
| 5. Khám phá chủ động được duyệt | Kiểm tra cổng hoặc endpoint theo giới hạn | Dịch vụ và điểm vào |
| 6. Đối soát | So sánh nguồn, gộp bản ghi, xác minh owner | Danh sách đã phân loại |
| 7. Bàn giao | Ghi nguồn, độ tin cậy, trạng thái và câu hỏi mở | Attack surface register |

Không cần chạy mọi phương pháp trên mọi mục tiêu. Chọn phép kiểm tra phù hợp với câu hỏi, phạm vi và rủi ro. Nếu CMDB hoặc cloud inventory đã xác nhận tài sản, không cần tạo thêm lưu lượng chỉ để chứng minh lại một dữ kiện đã có.

## 4. Thu thập tài sản từ nguồn nội bộ

Nguồn nội bộ thường có ngữ cảnh tốt hơn dữ liệu công khai. Bắt đầu từ các nguồn có owner và lịch sử cập nhật.

### 4.1. CMDB và inventory hạ tầng

Tìm các trường:

- Tên tài sản và định danh duy nhất.
- Loại tài sản: ứng dụng, máy chủ, database, load balancer, container cluster, storage hoặc network.
- Môi trường: development, test, staging, production.
- Owner kỹ thuật và owner nghiệp vụ.
- Trạng thái vòng đời: active, planned, retired hoặc unknown.
- Địa chỉ mạng, hostname, region và cloud account.
- Quan hệ phụ thuộc và dịch vụ sử dụng tài sản.
- Ngày cập nhật gần nhất và nguồn dữ liệu.

Kiểm tra freshness. Một bản ghi cũ không chứng minh tài sản vẫn tồn tại. Ghi lại ngày đồng bộ và hỏi owner khi dữ liệu không nhất quán.

### 4.2. DNS nội bộ và quản lý domain

Nguồn có thể gồm:

- DNS zone do tổ chức quản lý.
- Domain registrar và hồ sơ gia hạn.
- DNS provider và cấu hình record.
- Reverse proxy, load balancer và ingress controller.
- Cấu hình CDN, WAF và API gateway.
- Danh sách certificate được cấp cho hệ thống.

Đối chiếu A, AAAA, CNAME, MX, TXT và NS khi phù hợp. Một record CNAME đến nền tảng SaaS có thể chỉ ra phụ thuộc bên thứ ba; record TXT có thể cho biết cơ chế xác minh dịch vụ. Không suy ra quyền kiểm thử từ sự tồn tại của record.

### 4.3. Cloud inventory

Dùng API hoặc giao diện quản trị ở chế độ chỉ đọc để thu thập:

- Account, subscription, project và region.
- Virtual machine, network interface và public IP.
- Load balancer, gateway, firewall và security group.
- Container cluster, ingress và service.
- Object storage, database và managed service.
- Serverless function, API management và queue.
- Identity, service account, role và trust relationship.
- Snapshot, image và artifact registry.

Mỗi tài nguyên cần có cloud resource ID, account/project, region, tag owner, environment và thời điểm truy vấn. Chú ý tài nguyên ephemeral có thể biến mất nhanh; giữ snapshot inventory có dấu thời gian.

Ví dụ lệnh liệt kê chỉ đọc trong tài khoản AWS đã được cấp quyền:

~~~bash
aws sts get-caller-identity
aws ec2 describe-instances --region ap-southeast-1
aws elbv2 describe-load-balancers --region ap-southeast-1
aws s3api list-buckets
~~~

Chỉ chạy trong account được nêu trong phạm vi. Xác minh identity và account trước khi truy vấn. Lệnh liệt kê không thay thế phê duyệt; quyền IAM đang có cũng không đồng nghĩa người thực hiện được phép đánh giá mọi tài nguyên.

### 4.4. Kubernetes và container platform

Thu thập inventory bằng quyền đọc phù hợp:

- Cluster, namespace và node.
- Deployment, StatefulSet, DaemonSet và Job.
- Service, Ingress, Gateway và NetworkPolicy.
- Image registry, image digest và owner.
- Service account và quyền RBAC.
- Secret reference và ConfigMap metadata; không xuất nội dung secret.
- Public load balancer hoặc endpoint được expose.

Ví dụ:

~~~bash
kubectl config current-context
kubectl get namespaces
kubectl get services,ingress -A
kubectl get deployments -A
~~~

Trước khi chạy, xác nhận context trỏ đúng cluster và môi trường staging được phê duyệt. Không dùng lệnh đọc secret để lấy giá trị credential. Nếu cần kiểm tra sự tồn tại của secret, chỉ ghi metadata và chuyển yêu cầu xác minh cho owner có thẩm quyền.

### 4.5. API và ứng dụng

Tìm inventory từ:

- API gateway và developer portal.
- OpenAPI/Swagger specification.
- GraphQL schema registry.
- Service mesh và ingress route.
- Mobile application configuration.
- Frontend bundle được phát hành.
- CI/CD deployment manifest.
- Danh sách webhook, callback và integration.

Ghi endpoint theo method và route template. Không lưu token, dữ liệu cá nhân hoặc request body thật vào register. Endpoint có thể yêu cầu xác thực; chỉ ghi mức xác thực theo tài liệu hoặc bằng chứng được phép quan sát.

## 5. Khám phá thụ động

Khám phá thụ động thu thập dữ liệu đã tồn tại mà không chủ động gửi yêu cầu kiểm tra trực tiếp tới mục tiêu. Phương pháp này hữu ích để tạo danh sách ứng viên với tác động thấp.

Nguồn có thể gồm:

- Certificate inventory và Certificate Transparency.
- Domain registry và DNS history được tổ chức sử dụng hợp pháp.
- Tài liệu kiến trúc, sơ đồ triển khai và hồ sơ thay đổi.
- Repository nội bộ, file cấu hình và pipeline artifact mà người thực hiện được quyền đọc.
- Cloud asset inventory và CMDB.
- Danh sách ứng dụng trên app store hoặc tài liệu sản phẩm công khai.
- Hồ sơ nhà cung cấp và tích hợp đã được phê duyệt.

### 5.1. Certificate inventory

Certificate có thể chứa SAN (Subject Alternative Name), giúp phát hiện hostname liên quan. Tuy nhiên:

- Certificate có thể chứa hostname cũ.
- Wildcard certificate không chứng minh mọi subdomain đang hoạt động.
- Certificate có thể được cấp cho hệ thống của bên thứ ba.
- Một hostname trong certificate không tự động thuộc scope kiểm thử.

Ghi lại certificate fingerprint, issuer, subject, SAN, validity period, nguồn và thời điểm quan sát. Sau đó đối chiếu với domain inventory và owner.

### 5.2. Dữ liệu DNS và hostname lịch sử

Hostname xuất hiện trong dữ liệu lịch sử có thể đã ngừng hoạt động hoặc được chuyển cho chủ thể khác. Không truy cập hoặc kiểm tra chủ động hostname đó trước khi xác minh quyền sở hữu và trạng thái hiện tại.

Phân loại:

- Current: được nguồn hiện hành xác nhận.
- Historical: chỉ xuất hiện trong dữ liệu cũ.
- Candidate: có dấu hiệu liên quan nhưng chưa xác minh.
- Out of scope: được xác nhận ngoài phạm vi.
- Unknown: chưa đủ bằng chứng để quyết định.

### 5.3. Repository và pipeline

Tìm tham chiếu tới hostname, endpoint, IP, cloud resource ID và service name trong repository mà nhóm được quyền đọc. Ưu tiên metadata, manifest và cấu hình mẫu.

Nếu phát hiện secret trong repository:

1. Không sao chép secret vào báo cáo.
2. Ghi file, vị trí logic và loại secret.
3. Giới hạn quyền truy cập bằng chứng.
4. Báo owner theo quy trình xử lý secret.
5. Không thử sử dụng credential.
6. Yêu cầu đánh giá thu hồi hoặc xoay vòng.

## 6. Xác minh DNS và quan hệ tên miền

Chỉ xác minh hostname nằm trong allowlist hoặc đã được owner xác nhận.

Ví dụ:

~~~bash
dig orderhub.example.com A
dig orderhub.example.com AAAA
dig api.orderhub.example.com CNAME
dig admin.orderhub.example.com A
~~~

Ghi lại:

- Query name và query type.
- Resolver được sử dụng.
- Answer, TTL và response code.
- Thời điểm truy vấn.
- Kết quả có nhất quán với nguồn nội bộ không.

DNS có thể thay đổi theo thời gian, vị trí địa lý hoặc resolver. Một câu trả lời DNS đơn lẻ không chứng minh endpoint luôn sẵn sàng. Nếu nhận NXDOMAIN hoặc timeout, kiểm tra cấu hình và thời điểm trước khi kết luận tài sản đã bị loại bỏ.

### 6.1. Theo dấu CNAME

CNAME có thể chỉ ra CDN, SaaS, cloud load balancer hoặc nền tảng hosting. Ghi quan hệ nguồn và đích:

| Hostname | Record | Target | Diễn giải | Quyết định |
|---|---|---|---|---|
| api.orderhub.example.com | CNAME | api-gw.vendor.example | Có dấu hiệu dùng API gateway bên thứ ba | Xác minh hợp đồng và quyền |
| admin.orderhub.example.com | A | 192.0.2.20 | IP nằm trong dải minh họa được duyệt | Có thể xác minh tiếp |
| old.orderhub.example.com | NXDOMAIN | — | Không phân giải tại thời điểm truy vấn | Ghi historical/unknown |

Không kiểm tra target của nhà cung cấp nếu target không nằm trong phạm vi. Có thể ghi nhận hostname do tổ chức quản lý và mối quan hệ DNS với nhà cung cấp.

## 7. Xác minh HTTP và điểm vào

Sau khi xác minh hostname và phương pháp được cho phép, dùng yêu cầu nhẹ để xác nhận dịch vụ.

Ví dụ:

~~~bash
curl --head --max-time 5 https://orderhub.example.com/
curl --head --max-time 5 https://api.orderhub.example.com/health
~~~

Các điểm cần ghi nhận:

- Scheme và hostname.
- Port và path đã kiểm tra.
- HTTP status code.
- Header liên quan đến định tuyến hoặc bảo mật.
- Redirect chain nếu có.
- Thời gian phản hồi và timeout.
- Chứng thư TLS và hostname được xác thực.
- Thời điểm và nguồn thực hiện.

Không gửi payload khai thác, không thử bypass xác thực và không gọi endpoint có tác dụng ghi dữ liệu. Endpoint /health chỉ được dùng nếu đã được xác nhận an toàn và nằm trong scope. Nếu endpoint trả về dữ liệu nhạy cảm, dừng truy cập sâu hơn và báo owner.

### 7.1. Redirect và hostname mới

Một redirect có thể chuyển trình duyệt tới hostname khác. Trước khi tiếp tục, kiểm tra hostname đích có nằm trong allowlist không. Nếu không:

- Dừng theo redirect.
- Ghi URL nguồn, hostname đích và status code.
- Đánh dấu target là candidate hoặc third-party.
- Xin xác nhận phạm vi trước khi kiểm tra target.

Không dùng tùy chọn tự động follow redirect khi chưa có allowlist toàn bộ đích.

### 7.2. TLS và certificate

Có thể xác minh TLS bằng trình duyệt hoặc công cụ được phê duyệt. Khi dùng OpenSSL, kết nối chỉ tới host/port được phép:

~~~bash
openssl s_client -connect orderhub.example.com:443 -servername orderhub.example.com
~~~

Ghi protocol, certificate subject, issuer, SAN, ngày hết hạn và lỗi xác minh. Không kết luận dịch vụ an toàn chỉ vì TLS handshake thành công.

## 8. Kiểm tra cổng và dịch vụ có kiểm soát

Quét cổng chủ động chỉ được thực hiện khi văn bản ủy quyền cho phép rõ ràng. Phạm vi phải xác định IP/CIDR, port range, tốc độ, thời gian và môi trường.

Ví dụ minh họa trong lab:

~~~bash
nmap -sT -sV -T2 --top-ports 20 --max-retries 1 --host-timeout 30s 192.0.2.20
~~~

Lệnh này là ví dụ cho host kiểm thử đã được phê duyệt. Không chạy trên IP thật chỉ vì nó xuất hiện trong DNS hoặc log.

Trước khi quét:

1. Kiểm tra IP thuộc allowlist.
2. Xác minh môi trường và owner.
3. Xác nhận thời gian quét.
4. Đặt tốc độ và giới hạn retry theo phê duyệt.
5. Thông báo cho đội vận hành nếu quy trình yêu cầu.
6. Chuẩn bị điều kiện dừng và đầu mối liên hệ.
7. Chạy thử với một mục tiêu nhỏ nếu được phép.

Khi ghi kết quả, phân biệt:

- Open: có dịch vụ phản hồi trên cổng.
- Closed: host phản hồi nhưng cổng không nhận kết nối.
- Filtered: không đủ dữ liệu để xác định do firewall hoặc lọc mạng.
- Unknown: công cụ không thu được kết quả đáng tin cậy.

Banner hoặc tên service có thể sai, bị giả mạo hoặc phản ánh proxy trung gian. Cần ghi công cụ, phiên bản, tham số, thời điểm và giới hạn kết quả.

### 8.1. Kiểm soát ảnh hưởng

Dừng quét nếu thấy:

- Tỷ lệ timeout hoặc lỗi dịch vụ tăng bất thường.
- Cảnh báo từ hệ thống giám sát hoặc đội vận hành.
- Mục tiêu chuyển sang IP ngoài phạm vi.
- Hệ thống bắt đầu yêu cầu xác thực ngoài dự kiến.
- Có dấu hiệu ảnh hưởng tới người dùng hoặc dữ liệu.
- Lệnh chạy vượt thời gian hay tốc độ đã được phê duyệt.

Không tăng tốc độ hoặc mở rộng port range để “thử thêm” khi kết quả chưa rõ. Yêu cầu owner đánh giá trước.

## 9. Khám phá tài sản cloud và bề mặt public

Tài nguyên cloud có thể tạo bề mặt tấn công qua public IP, load balancer, object storage, API gateway, serverless endpoint và identity trust.

### 9.1. Kiểm tra public exposure bằng inventory

Dùng dữ liệu cấu hình read-only để xác định:

- Public IP gắn với resource nào.
- Load balancer listener và hostname.
- Security group hoặc firewall rule cho phép ingress.
- Storage policy có khả năng public.
- Database endpoint và network exposure.
- API gateway route và authentication mode.
- Serverless function URL hoặc trigger.
- Kubernetes ingress và service type LoadBalancer.

Một rule cho phép 0.0.0.0/0 không tự động chứng minh tài nguyên bị khai thác. Ghi lại cấu hình, port, protocol, nguồn, owner và bối cảnh. Không thay đổi rule trong bài thực hành này.

### 9.2. Phân biệt public endpoint và public data

Public endpoint chỉ có nghĩa là có đường mạng có thể truy cập từ Internet. Nó không chứng minh dữ liệu bên trong công khai.

Public storage policy cũng cần được phân biệt với dữ liệu thực tế có thể đọc. Không thử tải dữ liệu nhạy cảm. Dùng policy metadata, access analyzer hoặc bằng chứng từ owner để đánh giá. Nếu phát hiện dữ liệu có vẻ công khai ngoài dự kiến, ghi nhận tối thiểu và báo ngay theo quy trình.

### 9.3. Tài nguyên ephemeral

Autoscaling, serverless, container và temporary environment có thể tạo/xóa tài nguyên liên tục. Ghi:

- Resource ID và thời điểm quan sát.
- Parent workload hoặc deployment.
- Tag owner/environment.
- Region/account/project.
- Quan hệ với hostname hoặc endpoint.
- Nguồn inventory và thời điểm đồng bộ.

Không coi tài nguyên biến mất trong lần truy vấn tiếp theo là bằng chứng phát hiện ban đầu sai. Có thể đó là vòng đời ephemeral; lưu lịch sử và đối chiếu deployment event.

## 10. Khám phá danh tính và tài khoản kỹ thuật

Danh tính cũng là tài sản trong attack surface. Thu thập metadata ở mức cần thiết:

- User, group, role và service account.
- Workload identity và managed identity.
- OAuth/OIDC client và application registration.
- SAML service provider và identity provider.
- API key inventory theo ID hoặc owner, không lấy secret value.
- Federation trust và external principal.
- Quyền quản trị và tài khoản break-glass theo hồ sơ được phép.

Không thử đăng nhập, đổi mật khẩu, tạo token hoặc kiểm tra credential bằng cách sử dụng chúng. Ghi rõ nguồn, owner, mục đích, môi trường và ngày review. Với tài khoản không có owner hoặc đã quá hạn, tạo finding để nhóm IAM xử lý.

## 11. Khám phá tích hợp và tài sản bên thứ ba

Hệ thống thường phụ thuộc vào:

- Payment gateway.
- Email/SMS provider.
- Identity provider.
- CDN/WAF.
- Analytics và crash reporting.
- Support platform.
- File storage hoặc document processing.
- Webhook và partner API.

Ghi tên nhà cung cấp, chức năng, dữ liệu trao đổi, hostname đích, owner nội bộ, hợp đồng hoặc hồ sơ phê duyệt và mức độ phụ thuộc.

Không quét hạ tầng của nhà cung cấp. Nếu hợp đồng cho phép kiểm thử một endpoint cụ thể, cần lưu bằng chứng phê duyệt riêng và giới hạn đúng endpoint đó. Quyền kiểm tra hệ thống của tổ chức không tự mở rộng sang mạng hoặc tài khoản của nhà cung cấp.

## 12. Chuẩn hóa và gộp phát hiện

Nhiều nguồn có thể mô tả cùng một tài sản bằng hostname, IP, cloud resource ID hoặc service name khác nhau.

Quy tắc gộp:

1. Ưu tiên định danh bất biến: cloud resource ID, asset ID hoặc certificate fingerprint.
2. Dùng hostname chuẩn hóa chữ thường và bỏ dấu chấm cuối DNS.
3. Giữ IP như một thuộc tính có thời điểm, vì IP có thể thay đổi hoặc dùng chung.
4. Ghi CNAME và quan hệ DNS thay vì gộp hai hostname thành một tài sản.
5. Ghi endpoint theo scheme, host, port, method và route template.
6. Không gộp tài sản production và staging chỉ vì dùng cùng image hoặc hostname pattern.
7. Giữ lại mọi nguồn bằng chứng; không xóa lịch sử khi cập nhật bản ghi.

Nếu chưa chắc hai phát hiện là cùng một tài sản, tạo hai bản ghi liên kết bằng quan hệ **possibly_same_as** và yêu cầu owner xác minh.

## 13. Phân loại độ tin cậy của phát hiện

Gán mức độ tin cậy dựa trên bằng chứng, không dựa trên cảm giác.

| Mức | Tiêu chí | Ví dụ |
|---|---|---|
| Confirmed | Nguồn quản trị hiện hành hoặc phép xác minh được phép xác nhận rõ | Cloud resource ID xuất hiện trong inventory đúng account |
| High confidence | Hai nguồn độc lập nhất quán, owner hoặc cấu hình xác nhận quan hệ | DNS hiện hành và CMDB cùng chỉ ra service |
| Medium confidence | Một nguồn đáng tin cậy nhưng thiếu xác nhận owner hoặc trạng thái | Certificate SAN có hostname liên quan |
| Low confidence | Dữ liệu lịch sử, tên suy đoán hoặc dấu hiệu chưa kiểm chứng | Hostname trong tài liệu cũ |
| Rejected | Có bằng chứng tài sản ngoài phạm vi hoặc dữ liệu sai | IP thuộc vendor account đã xác nhận |

Ghi rõ lý do cho từng mức. Không dùng **Confirmed** chỉ vì một công cụ trả về banner. Không dùng **Rejected** chỉ vì một lần truy vấn thất bại.

## 14. Mẫu nhật ký khám phá

Mỗi hoạt động nên có một bản ghi:

| Trường | Mô tả |
|---|---|
| Activity ID | Định danh duy nhất của hoạt động |
| Engagement ID | Mã nhiệm vụ hoặc ủy quyền |
| Operator | Người thực hiện |
| Start/end time | Thời điểm bắt đầu và kết thúc, có múi giờ |
| Source | Nguồn nội bộ hoặc công cụ |
| Target | Tài sản đã kiểm tra |
| Scope decision | In scope, out of scope hoặc pending |
| Method | Passive, DNS, HTTP, cloud API hoặc port check |
| Parameters | Tham số và giới hạn đã dùng |
| Result | Kết quả tóm tắt |
| Evidence reference | Đường dẫn hoặc ID bằng chứng |
| Impact observed | Ảnh hưởng nếu có |
| Stop condition | Có kích hoạt điều kiện dừng hay không |
| Reviewer | Người rà soát kết quả |

Không lưu access token, password, private key hoặc dữ liệu khách hàng trong nhật ký. Nếu bằng chứng chứa thông tin nhạy cảm, lưu ở kho hạn chế truy cập và chỉ ghi reference trong register.

## 15. Mẫu bản ghi tài sản đầu ra

Ví dụ một bản ghi tài sản đã xác minh:

~~~yaml
asset_id: ASSET-ORDERHUB-API-001
name: OrderHub Public API
asset_type: api
environment: staging
owner: team-order-platform
scope:
  engagement_id: AS-2026-017
  decision: in_scope
identifiers:
  hostname: api.orderhub.example.com
  port: 443
  protocol: HTTPS
exposure:
  network: internet
  authentication: documented
discovery:
  method:
    - internal_api_gateway_inventory
    - authorized_dns_lookup
  first_seen: "2026-11-20T09:15:00+07:00"
  last_verified: "2026-11-20T09:18:00+07:00"
confidence: confirmed
evidence:
  - EVD-AS-017-001
  - EVD-AS-017-002
status: active
notes: "Chỉ xác minh endpoint health được owner phê duyệt."
~~~

Đây là cấu trúc minh họa. Điều chỉnh field theo schema của tổ chức. Không đưa giá trị secret, dữ liệu người dùng hoặc thông tin định danh nhạy cảm vào bản ghi.

## 16. Tình huống thực hành xuyên suốt

### 16.1. Đề bài

Bạn được giao khám phá staging của OrderHub. Hồ sơ cho phép:

- Hostname orderhub.example.com.
- Hostname api.orderhub.example.com.
- Hostname admin.orderhub.example.com.
- Dải mạng 192.0.2.16/28.
- Cloud account staging đã được định danh trong ticket.
- DNS lookup, HTTP HEAD/GET giới hạn và kiểm tra cổng theo danh sách được duyệt.
- Tốc độ tối đa 2 request/giây/host.
- Không khai thác, không đăng nhập thử và không truy cập dữ liệu khách hàng.

Các phát hiện ban đầu:

| Phát hiện | Nguồn | Thông tin |
|---|---|---|
| F-01 | CMDB | orderhub.example.com, owner team-web |
| F-02 | DNS | api.orderhub.example.com CNAME tới API gateway của vendor |
| F-03 | Cloud inventory | Public IP 192.0.2.20 gắn với staging load balancer |
| F-04 | Certificate inventory | admin.orderhub.example.com có trong SAN |
| F-05 | Repository nội bộ | Có route /internal/reports trong manifest |
| F-06 | Log triển khai | Có service order-worker trong cluster staging |
| F-07 | Tài liệu cũ | old-admin.orderhub.example.com xuất hiện từ năm trước |

### 16.2. Phân tích từng phát hiện

**F-01 — Website chính**

CMDB xác nhận owner và môi trường. Kiểm tra hostname có nằm trong allowlist, sau đó xác minh DNS và HTTP HEAD theo giới hạn. Ghi status code, redirect và certificate. Nếu redirect sang hostname khác, kiểm tra allowlist trước khi tiếp tục.

**F-02 — API gateway vendor**

Ghi hostname tổ chức quản lý và target CNAME của vendor. Không quét IP vendor. Liên hệ owner để xác minh endpoint nào được phép kiểm tra. Trong register, đánh dấu quan hệ phụ thuộc bên thứ ba và trạng thái scope của target là pending hoặc out of scope.

**F-03 — Load balancer**

IP nằm trong dải được duyệt và inventory cloud xác nhận tài nguyên staging. Kiểm tra listener và security group ở chế độ đọc. Nếu phê duyệt cho phép port check, chỉ kiểm tra các port đã ghi trong kế hoạch. Không thử thay đổi rule.

**F-04 — Admin hostname**

Certificate SAN là bằng chứng hostname từng liên quan đến certificate. Xác minh DNS hiện tại và CMDB/owner trước khi kiểm tra HTTP. Nếu chưa có xác nhận, giữ trạng thái candidate.

**F-05 — Route nội bộ**

Manifest nội bộ cho thấy route có thể được cấu hình. Điều đó chưa chứng minh route đang được triển khai hoặc có thể truy cập. Đối chiếu API gateway, deployment và owner. Không gọi route nếu chưa được phép.

**F-06 — Worker service**

Log triển khai chỉ ra service trong cluster staging. Dùng inventory Kubernetes read-only để xác minh namespace, deployment, service và image digest. Không đọc secret value hoặc truy cập node ngoài phạm vi.

**F-07 — Hostname cũ**

Dữ liệu tài liệu cũ chỉ tạo candidate. Không truy cập hostname. Hỏi owner xem domain còn thuộc tổ chức, đã retire hay được chuyển giao. Nếu không có xác nhận, ghi historical và đóng hoạt động khám phá đối với hostname này.

### 16.3. Kết quả mong đợi

Bản bàn giao nên phân biệt rõ:

- Tài sản đã xác minh và được phép kiểm tra.
- Tài sản đã xác minh nhưng chỉ ghi nhận quan hệ.
- Tài sản cần owner xác nhận.
- Tài sản ngoài phạm vi.
- Tài sản lịch sử hoặc đã retire.
- Tài sản bên thứ ba.

Không chuyển tất cả phát hiện sang trạng thái active. Mỗi bản ghi cần có bằng chứng và quyết định scope.

## 17. Xử lý phát hiện ngoài dự kiến

Nếu phát hiện một dịch vụ hoặc tài sản không có trong allowlist:

1. Dừng mọi phép kiểm tra chủ động đối với tài sản đó.
2. Ghi nguồn phát hiện và mối quan hệ với mục tiêu đã duyệt.
3. Không thử đăng nhập, quét cổng hoặc truy cập nội dung.
4. Đánh dấu **scope_decision: pending**.
5. Liên hệ owner hoặc người phê duyệt.
6. Chỉ tiếp tục nếu có xác nhận phạm vi bằng văn bản.

Nếu phát hiện dữ liệu nhạy cảm hoặc endpoint có thể làm lộ dữ liệu, không tải thêm dữ liệu để chứng minh. Ghi bằng chứng tối thiểu, bảo vệ thông tin và báo theo quy trình incident.

## 18. Bảo vệ bằng chứng và dữ liệu

Bằng chứng khám phá có thể chứa hostname nội bộ, IP, topology, tên tài khoản và thông tin cấu hình. Bảo vệ bằng chứng như tài liệu bảo mật:

- Dùng kho lưu trữ được phê duyệt.
- Giới hạn quyền theo nhiệm vụ.
- Ghi hash hoặc định danh artifact khi cần bảo đảm toàn vẹn.
- Giữ timestamp và timezone.
- Không gửi file thô qua kênh không được phép.
- Che token, password, private key và dữ liệu cá nhân.
- Tuân thủ retention policy.
- Ghi lại người truy cập và thay đổi bằng chứng.

Ví dụ tạo SHA-256 cho một file kết quả đã được phép lưu:

~~~powershell
Get-FileHash -LiteralPath '.\evidence\dns-results.txt' -Algorithm SHA256
~~~

Hash giúp kiểm tra file có thay đổi hay không; hash không chứng minh nguồn dữ liệu đúng hoặc người thu thập có thẩm quyền. Cần giữ cả chain of custody và metadata.

## 19. Đánh giá chất lượng kết quả khám phá

Trước khi bàn giao, kiểm tra:

- Mỗi tài sản có định danh ổn định hoặc lý do chưa có.
- Mỗi phát hiện có nguồn và timestamp.
- Scope decision có căn cứ từ allowlist hoặc phê duyệt.
- Owner được xác định hoặc được đánh dấu unknown.
- Môi trường và exposure được ghi riêng.
- Tài sản bên thứ ba được liên kết nhưng không bị mở rộng phạm vi.
- Bằng chứng không chứa secret hoặc dữ liệu không cần thiết.
- Candidate và historical không bị ghi thành active.
- Quan hệ DNS, cloud và endpoint được thể hiện.
- Những giới hạn và khoảng trống dữ liệu được ghi rõ.

### 19.1. Chỉ số hữu ích

Có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ tài sản có owner | Đo khả năng quy trách nhiệm |
| Tỷ lệ tài sản có nguồn bằng chứng | Đo khả năng truy vết |
| Tỷ lệ asset đã xác minh | Đo mức độ hoàn thiện inventory |
| Số candidate chưa được xác minh | Cho biết phần cần follow-up |
| Số tài sản không rõ scope | Cho biết rủi ro quản trị |
| Tuổi trung bình của bản ghi | Đo freshness |
| Tỷ lệ tài sản bên thứ ba đã có owner nội bộ | Đo khả năng quản lý phụ thuộc |
| Số hoạt động dừng do điều kiện an toàn | Giúp cải thiện kế hoạch và phạm vi |

Không dùng số lượng hostname tìm được làm chỉ số thành công duy nhất. Khám phá có chất lượng cần chính xác, có phạm vi và có thể kiểm chứng.

## 20. Lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Bắt đầu quét trước khi đọc scope | Có thể chạm tài sản không được phép | Xác minh allowlist, denylist và thời hạn |
| Coi domain thuộc công ty là được phép kiểm thử | Có thể tác động nhà cung cấp hoặc tenant khác | Xác minh quyền kiểm tra riêng |
| Coi certificate SAN là hostname đang hoạt động | Inventory có candidate sai | Xác minh DNS và owner |
| Quét toàn bộ IP sau khi thấy một IP | Phạm vi bị mở rộng | Chỉ dùng CIDR được duyệt |
| Theo redirect sang domain ngoài scope | Kiểm tra tài sản bên thứ ba | Dừng redirect và xin xác nhận |
| Dùng tag cloud làm owner duy nhất | Tag có thể cũ hoặc sai | Đối chiếu CMDB và owner |
| Đọc secret để xác minh tài khoản | Tạo rủi ro lộ credential | Chỉ ghi metadata và báo owner |
| Lưu token trong report | Tạo thêm nơi lưu secret | Redact và bảo vệ evidence |
| Gộp staging với production | Mất ngữ cảnh và đánh giá sai exposure | Tách theo môi trường |
| Xem timeout là tài sản đã retire | Kết luận thiếu căn cứ | Kiểm tra nhiều nguồn và thời điểm |
| Không ghi tham số công cụ | Không thể tái lập | Lưu version, command và giới hạn |
| Không có điều kiện dừng | Tăng nguy cơ ảnh hưởng dịch vụ | Định nghĩa stop condition trước khi chạy |

## 21. Checklist thực hành

### Trước khi khám phá

- [ ] Có ủy quyền bằng văn bản và người phê duyệt.
- [ ] Xác nhận mục tiêu, môi trường và thời hạn.
- [ ] Có allowlist và denylist cụ thể.
- [ ] Xác nhận phương pháp được phép.
- [ ] Xác nhận giới hạn tốc độ, timeout và retry.
- [ ] Có đầu mối vận hành và điều kiện dừng.
- [ ] Xác nhận kho lưu trữ bằng chứng.

### Trong khi khám phá

- [ ] Bắt đầu từ nguồn nội bộ và nguồn thụ động.
- [ ] Xác minh DNS, HTTP và cloud metadata trong phạm vi.
- [ ] Chỉ quét cổng khi được phê duyệt rõ ràng.
- [ ] Không sử dụng credential hoặc truy cập dữ liệu khách hàng.
- [ ] Không kiểm tra target bên thứ ba ngoài scope.
- [ ] Ghi timestamp, nguồn, tham số và kết quả.
- [ ] Dừng khi có dấu hiệu ảnh hưởng hoặc vượt phạm vi.

### Khi bàn giao

- [ ] Gộp phát hiện trùng bằng định danh có căn cứ.
- [ ] Phân loại confirmed, candidate, historical, unknown và out of scope.
- [ ] Ghi owner, environment, exposure và confidence.
- [ ] Gắn evidence reference cho từng tài sản.
- [ ] Ghi rõ giới hạn và câu hỏi chưa giải quyết.
- [ ] Không để secret hoặc dữ liệu cá nhân trong register.
- [ ] Chuyển danh sách đã xác minh sang attack surface register.

## 22. Bài tập tự thực hiện

### Bài tập 1: Đọc và phân rã scope

Dùng tình huống OrderHub ở mục 16. Tạo allowlist và denylist. Nêu rõ mục tiêu, môi trường, thời gian, phương pháp và điều kiện dừng.

**Sản phẩm cần nộp:** Một bảng scope có người phê duyệt, hostname, CIDR, account, phương pháp và giới hạn.

### Bài tập 2: Lập candidate inventory

Từ F-01 đến F-07, tạo bản ghi ứng viên. Với mỗi bản ghi, xác định nguồn, loại tài sản, môi trường, owner, scope decision và confidence.

**Sản phẩm cần nộp:** Bảng inventory có ít nhất bảy dòng, phân biệt tài sản đã xác minh và candidate.

### Bài tập 3: Chọn phép xác minh

Chọn một hostname trong allowlist và đề xuất DNS lookup cùng HTTP HEAD. Chọn một IP trong CIDR đã duyệt và giải thích điều kiện để thực hiện port check. Nêu cách dừng khi redirect sang vendor domain.

**Sản phẩm cần nộp:** Kế hoạch kiểm tra có command, target, giới hạn và bằng chứng mong đợi. Không chạy lệnh trên hệ thống thật nếu chưa có ủy quyền thực tế.

### Bài tập 4: Đối soát cloud và Kubernetes

Tạo danh sách tài nguyên staging từ cloud inventory và Kubernetes inventory ở chế độ chỉ đọc. Xác định public endpoint, owner, namespace, resource ID và image digest.

**Sản phẩm cần nộp:** Bảng quan hệ giữa hostname, load balancer, service, workload và owner. Không xuất secret value.

### Bài tập 5: Bàn giao phát hiện ngoài scope

Giả sử api.orderhub.example.com trỏ tới vendor gateway. Viết một ghi chú bàn giao giải thích vì sao hostname được ghi nhận, vì sao target chưa được kiểm tra và cần xác nhận gì để tiếp tục.

**Sản phẩm cần nộp:** Một scope decision có trạng thái pending, bằng chứng và người cần xác nhận.

### Tiêu chí hoàn thành

Người học hoàn thành khi có thể chứng minh rằng mọi phép kiểm tra đều có căn cứ ủy quyền; phân biệt đúng tài sản trong và ngoài phạm vi; thu thập tài sản từ ít nhất ba nhóm nguồn; lưu bằng chứng có timestamp; phân loại confidence; xử lý đúng quan hệ bên thứ ba; và bàn giao một inventory có thể truy vết.

## 23. Câu hỏi tự kiểm tra

1. Vì sao quyền sở hữu domain không tự động đồng nghĩa với quyền kiểm tra mọi IP mà domain trỏ tới?
2. Certificate SAN cung cấp loại bằng chứng nào và có giới hạn gì?
3. Khi redirect dẫn tới hostname ngoài allowlist, cần làm gì?
4. Khi nào có thể thực hiện port scan?
5. Vì sao cần lưu account/project cùng cloud resource ID?
6. Làm thế nào phân biệt tài sản confirmed với candidate?
7. Vì sao không nên đọc secret value khi lập inventory?
8. Khi phát hiện endpoint có vẻ public ngoài dự kiến, bằng chứng tối thiểu cần lưu là gì?
9. Tại sao cần giữ timestamp cho DNS và IP?
10. Điều kiện nào yêu cầu dừng hoạt động khám phá?

## Thuật ngữ

- **Asset discovery:** Hoạt động tìm và xác minh tài sản thuộc hệ thống.
- **Allowlist:** Danh sách mục tiêu và phương pháp được phép.
- **Denylist:** Danh sách mục tiêu bị loại trừ.
- **Passive discovery:** Thu thập dữ liệu có sẵn mà không chủ động kiểm tra trực tiếp mục tiêu.
- **Active discovery:** Gửi truy vấn hoặc lưu lượng có kiểm soát để xác minh tài sản.
- **Certificate Transparency:** Cơ chế ghi nhận công khai các certificate TLS được cấp.
- **SAN:** Subject Alternative Name, trường chứa hostname hoặc định danh khác trong certificate.
- **CNAME:** DNS record tạo bí danh trỏ tới một hostname khác.
- **Cloud resource ID:** Định danh tài nguyên trong cloud provider.
- **Ephemeral asset:** Tài sản tồn tại ngắn hạn hoặc thay đổi thường xuyên.
- **Scope:** Ranh giới mục tiêu và hoạt động được ủy quyền.
- **Evidence:** Dữ liệu hỗ trợ xác nhận một phát hiện.
- **Confidence:** Mức độ tin cậy của kết luận dựa trên bằng chứng.
- **Third-party asset:** Tài sản do nhà cung cấp hoặc đơn vị khác quản lý.
- **Attack surface register:** Danh mục tài sản, điểm vào, exposure, owner và quan hệ phục vụ quản lý bề mặt tấn công.

Khám phá tài sản chỉ có giá trị khi mỗi phát hiện có thể truy về nguồn và phạm vi được phê duyệt. Ghi nhận rõ điều đã xác minh, điều còn nghi vấn và điều nằm ngoài phạm vi giúp nhóm bảo mật tạo inventory đáng tin cậy, bảo vệ hệ thống trong lúc thu thập dữ liệu và cung cấp đầu vào chính xác cho việc ưu tiên giảm bề mặt tấn công.

