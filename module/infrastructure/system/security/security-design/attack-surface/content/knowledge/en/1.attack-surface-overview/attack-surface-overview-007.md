# Attack surface bên ngoài

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích attack surface bên ngoài là gì và vì sao nó thay đổi liên tục.
- Nhận diện các tài sản, điểm vào và danh tính có thể tiếp cận từ Internet.
- Thu thập, xác minh và ghi nhận tài sản theo phạm vi được phép.
- Liên kết tài sản với luồng dữ liệu, ranh giới tin cậy và đường tấn công.
- Ưu tiên giảm phơi lộ dựa trên khả năng bị khai thác và tác động kinh doanh.
- Thiết lập quy trình theo dõi thay đổi để phát hiện tài sản mới, tài sản mồ côi và cấu hình rủi ro.

## 1. Attack surface bên ngoài là gì?

**Attack surface bên ngoài (external attack surface)** là tập hợp tài sản, giao diện, dịch vụ, danh tính và mối quan hệ tin cậy của tổ chức có thể bị tiếp cận từ Internet hoặc từ một mạng bên ngoài không được tin cậy. Đây là những nơi một đối tượng bên ngoài có thể bắt đầu tương tác với hệ thống, gửi dữ liệu, thử xác thực, gọi API hoặc tiếp cận thông tin.

Attack surface không chỉ là danh sách cổng mạng đang mở. Một ứng dụng web, API công khai, trang đăng nhập SaaS, cổng VPN, bản ghi DNS cũ, kho lưu trữ mã nguồn công khai hay tài khoản nhà cung cấp có quyền truy cập đều có thể tạo ra một điểm bắt đầu cho đường tấn công.

Có thể hình dung attack surface là giao của ba yếu tố:

1. **Tài sản và giao diện:** hệ thống, dịch vụ, endpoint, tên miền, địa chỉ IP, tài khoản và dữ liệu.
2. **Khả năng tiếp cận:** vị trí mạng hoặc danh tính nào có thể tương tác với tài sản đó.
3. **Quyền và tác động:** hành động mà một người dùng hoặc dịch vụ có thể thực hiện sau khi tiếp cận.

Một tài sản chỉ có địa chỉ Internet chưa chắc đã tạo ra rủi ro nghiêm trọng. Rủi ro tăng lên khi tài sản có lỗ hổng, cấu hình yếu, xác thực không phù hợp, quyền quá rộng hoặc kết nối tới dữ liệu và hệ thống quan trọng.

### Phân biệt một số khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Attack surface | Toàn bộ điểm và con đường có thể bị tác động từ bên ngoài | Website, API, VPN, danh tính, dịch vụ cloud |
| Exposure (phơi lộ) | Mức độ tài sản hoặc chức năng được đưa ra bên ngoài | Bảng quản trị cho phép truy cập Internet |
| Vulnerability (lỗ hổng) | Điểm yếu có thể bị khai thác | Phiên bản thư viện có lỗi bảo mật |
| Attack path (đường tấn công) | Chuỗi bước và quan hệ có thể dẫn tới quyền truy cập hoặc tác động | API công khai → token dịch vụ → kho dữ liệu |
| EASM | Quy trình và năng lực quản lý attack surface bên ngoài liên tục | Phát hiện tên miền mới, xác minh dịch vụ, theo dõi thay đổi |

EASM (External Attack Surface Management) giúp tổ chức duy trì góc nhìn từ bên ngoài về những gì đang được phơi lộ. Công cụ EASM có thể hỗ trợ khám phá và theo dõi, nhưng kết quả vẫn cần được xác minh, gắn chủ sở hữu và đặt trong bối cảnh nghiệp vụ.

## 2. Những thành phần thường tạo nên attack surface bên ngoài

### 2.1. Tên miền, DNS và chứng thư số

Tên miền và bản ghi DNS thường là đầu mối để tìm ra các dịch vụ công khai:

- Tên miền chính, tên miền phụ và tên miền dành cho môi trường thử nghiệm.
- Bản ghi A, AAAA, CNAME, MX, TXT và các bản ghi xác thực tên miền.
- Tên miền cũ, tên miền chiến dịch, tên miền do đội dự án tự đăng ký.
- Chứng thư TLS đã cấp cho các tên miền hoặc máy chủ.
- Bản ghi CNAME trỏ tới dịch vụ cloud hoặc SaaS không còn được sử dụng.

Tên miền phụ bị bỏ quên có thể trỏ tới hạ tầng đã ngừng hoạt động. Nếu dịch vụ đích cho phép một bên khác đăng ký lại tài nguyên, cấu hình DNS cũ có thể dẫn tới nguy cơ chiếm quyền tên miền phụ. Vì vậy, xóa máy chủ chưa đủ; cần kiểm tra cả DNS, chứng thư, redirect, CDN và các tham chiếu còn tồn tại.

### 2.2. Địa chỉ IP, cổng và dịch vụ mạng

Các địa chỉ IPv4/IPv6 công khai có thể cung cấp dịch vụ như:

- HTTP/HTTPS cho website và API.
- SSH, RDP hoặc VPN cho truy cập quản trị từ xa.
- SMTP và các dịch vụ email.
- Cổng quản trị, giao diện giám sát hoặc giao thức quản lý.
- Cơ sở dữ liệu, cache, message broker hoặc dịch vụ nội bộ bị cấu hình công khai ngoài dự kiến.

Một cổng mở không tự động đồng nghĩa với lỗ hổng. Cần xác định dịch vụ thực tế, mục đích nghiệp vụ, đối tượng được phép truy cập, cơ chế xác thực và dữ liệu mà dịch vụ có thể tiếp cận. Dịch vụ quản trị hoặc cơ sở dữ liệu thường cần giới hạn theo mạng riêng, VPN hoặc danh sách nguồn được phép.

### 2.3. Ứng dụng web và API

Các ứng dụng và API công khai thường có nhiều điểm vào hơn trang chủ:

- Trang đăng nhập, khôi phục mật khẩu và đăng ký tài khoản.
- Endpoint API phiên bản cũ hoặc endpoint dành cho kiểm thử.
- GraphQL, webhook, callback và endpoint tích hợp.
- Chức năng tải lên, tải xuống, xuất báo cáo hoặc xử lý tệp.
- Giao diện quản trị và chức năng hỗ trợ khách hàng.
- Tài liệu API, trang debug, trang trạng thái và endpoint health check.

Cần xem xét cả quyền truy cập ở cấp chức năng và cấp đối tượng. API có thể yêu cầu đăng nhập nhưng vẫn cho phép một người dùng đọc hoặc sửa dữ liệu của người khác nếu kiểm tra quyền không đầy đủ. Token hoặc khóa API bị lộ cũng có thể biến một endpoint tưởng như được bảo vệ thành điểm vào có rủi ro cao.

### 2.4. Cloud, container và lưu trữ

Tài nguyên cloud có thể được tạo nhanh bởi nhiều nhóm, vì vậy phạm vi công khai thường thay đổi theo thời gian:

- Virtual machine, public IP, load balancer và Kubernetes ingress.
- Object storage hoặc file storage cho phép truy cập công khai.
- Cơ sở dữ liệu và dashboard quản trị có endpoint Internet.
- API gateway, serverless function và container registry.
- Trang quản trị cloud hoặc endpoint metadata bị truy cập sai cách.
- Tài nguyên thử nghiệm còn hoạt động sau khi dự án kết thúc.

Khi kiểm tra một tài nguyên cloud, hãy ghi nhận cả cấu hình mạng, chính sách truy cập, danh tính dịch vụ, khóa và dữ liệu liên quan. Một bucket không chứa dữ liệu nhạy cảm hôm nay vẫn có thể nhận dữ liệu nhạy cảm vào ngày mai; cấu hình phơi lộ cần được xử lý theo thiết kế và phân loại dữ liệu.

### 2.5. Danh tính, xác thực và truy cập từ xa

Danh tính là một phần của attack surface vì nhiều cuộc tấn công bắt đầu bằng việc chiếm hoặc lạm dụng tài khoản:

- Cổng đăng nhập của nhân viên, khách hàng và đối tác.
- VPN, zero-trust access gateway và hệ thống remote access.
- Tài khoản quản trị, tài khoản dịch vụ và tài khoản khẩn cấp.
- OAuth application, SSO integration, API token và khóa truy cập.
- Tài khoản nhà cung cấp hoặc nhân viên cũ chưa bị thu hồi.
- Quy trình đặt lại mật khẩu, khôi phục tài khoản và cấp lại MFA.

Cần đánh giá chính sách MFA, giới hạn thử đăng nhập, phát hiện đăng nhập bất thường, vòng đời tài khoản, quyền của token và khả năng thu hồi phiên. Một tài khoản có quyền cao nhưng không được theo dõi có thể mở đường từ một điểm đăng nhập công khai tới nhiều hệ thống khác.

### 2.6. Email, SaaS và bên thứ ba

Attack surface còn bao gồm các dịch vụ mà tổ chức sử dụng nhưng không trực tiếp vận hành:

- Email gateway, cổng cộng tác và chia sẻ tệp.
- CRM, hệ thống hỗ trợ khách hàng, công cụ phân tích và nền tảng CI/CD.
- Trang đăng nhập của nhà cung cấp hoặc đối tác.
- Webhook, ứng dụng OAuth và kết nối dữ liệu giữa các SaaS.
- Hệ thống của nhà thầu có quyền truy cập vào môi trường tổ chức.

Cần ghi rõ ai sở hữu tài khoản, ai quản trị cấu hình, dữ liệu nào được chia sẻ và quyền nào được cấp. Hợp đồng với nhà cung cấp không thay thế việc kiểm tra quyền truy cập kỹ thuật và trạng thái tích hợp.

### 2.7. Mã nguồn, bí mật và dữ liệu công khai

Các kho mã nguồn, gói phần mềm và tệp được công bố có thể làm lộ:

- Khóa API, token, mật khẩu hoặc chứng thư riêng.
- URL dịch vụ nội bộ, tên máy chủ và thông tin kiến trúc.
- Tệp cấu hình, bản sao cơ sở dữ liệu hoặc dữ liệu kiểm thử.
- Bản build, image container và gói cài đặt có thành phần lỗi thời.

Việc phát hiện một bí mật trong kho mã nguồn phải dẫn tới quy trình thu hồi hoặc xoay vòng bí mật. Chỉ xóa chuỗi bí mật khỏi commit mới không làm mất bản sao trong lịch sử hoặc bảo đảm token cũ đã mất hiệu lực.

## 3. Xây dựng bản đồ tài sản từ góc nhìn bên ngoài

Mục tiêu của kiểm kê là trả lời được: tổ chức đang phơi lộ những gì, tài sản thuộc về ai, được truy cập bằng cách nào và có thể ảnh hưởng tới dữ liệu hoặc hệ thống nào.

### 3.1. Xác định phạm vi và quyền kiểm tra

Trước khi khám phá, cần xác định rõ:

- Tên miền, dải IP, tài khoản cloud, tổ chức mã nguồn và SaaS thuộc phạm vi.
- Tài sản do tổ chức sở hữu, thuê, vận hành hoặc được bên thứ ba quản lý.
- Nguồn nào được phép sử dụng và kỹ thuật kiểm tra nào được phép thực hiện.
- Thời gian kiểm tra, giới hạn tốc độ, đầu mối liên hệ và điều kiện dừng.
- Các hệ thống nhạy cảm hoặc dịch vụ có thể bị ảnh hưởng bởi kiểm tra chủ động.

Không được mặc định một tài sản thuộc phạm vi chỉ vì tên miền hoặc thương hiệu trông có vẻ liên quan. Tài sản của khách hàng, nhà cung cấp hoặc tổ chức khác cần có xác nhận quyền kiểm tra riêng.

### 3.2. Thu thập từ nhiều nguồn

Nên kết hợp dữ liệu nội bộ với quan sát bên ngoài để giảm điểm mù.

| Nguồn | Có thể cung cấp | Cần lưu ý |
|---|---|---|
| CMDB và danh mục tài sản | Chủ sở hữu, môi trường, mức độ quan trọng | Có thể thiếu tài sản do nhóm tự tạo |
| DNS và hệ thống quản lý tên miền | Tên miền, bản ghi và thay đổi | Bản ghi có thể cũ hoặc trỏ tới bên thứ ba |
| Cloud inventory/API | Tài nguyên, public endpoint, policy | Cần quyền đọc phù hợp và đúng tài khoản |
| Certificate Transparency | Tên miền từng xuất hiện trong chứng thư | Không chứng minh dịch vụ còn hoạt động |
| Passive DNS và nguồn dữ liệu công khai | Quan hệ tên miền, IP và thời điểm quan sát | Dữ liệu có thể trễ hoặc không đầy đủ |
| Kho mã nguồn và CI/CD | Endpoint, cấu hình, image, bí mật có nguy cơ lộ | Phải xử lý quyền truy cập và bí mật đúng quy trình |
| Quét bên ngoài có kiểm soát | Cổng, giao thức và dịch vụ đang phản hồi | Phải giới hạn mục tiêu, tốc độ và kỹ thuật |
| Chủ sở hữu dịch vụ | Mục đích, dữ liệu, người chịu trách nhiệm | Cần xác minh bằng nguồn kỹ thuật |

Không có một nguồn đơn lẻ nào tạo ra danh mục đầy đủ. Đối chiếu nhiều nguồn giúp phát hiện tài sản không có trong CMDB, tài nguyên đã ngừng hoạt động nhưng còn DNS, hoặc dịch vụ cloud được tạo ngoài quy trình.

### 3.3. Khám phá thụ động và xác minh chủ động

**Khám phá thụ động** thu thập thông tin từ các nguồn sẵn có mà không chủ động gửi nhiều yêu cầu tới mục tiêu. Ví dụ: tra cứu danh mục DNS được phép, chứng thư công khai, dữ liệu cloud inventory và hồ sơ cấu hình.

**Xác minh chủ động** gửi yêu cầu tới tài sản trong phạm vi để xác nhận trạng thái, dịch vụ hoặc cấu hình. Ví dụ: kiểm tra phản hồi HTTP, chứng thư TLS hoặc quét cổng theo danh sách mục tiêu đã phê duyệt.

Có thể dùng các lệnh đọc thông tin cơ bản sau trên tên miền thuộc phạm vi:

~~~bash
# Tra cứu bản ghi DNS
dig +short A app.example.com
dig +short AAAA app.example.com
dig +short CNAME app.example.com

# Xem header HTTP mà máy chủ trả về
curl -sS -D - -o /dev/null https://app.example.com/

# Kiểm tra thông tin chứng thư TLS
openssl s_client -connect app.example.com:443 \
  -servername app.example.com </dev/null
~~~

Các lệnh trên giúp xác minh một số đặc điểm quan sát được; chúng không chứng minh hệ thống an toàn. Chỉ chạy kiểm tra chủ động trên mục tiêu đã được cho phép. Với kiểm tra có khả năng tạo tải hoặc thay đổi trạng thái, cần có kế hoạch riêng, giới hạn tốc độ và đầu mối xử lý sự cố.

### 3.4. Chuẩn hóa bản ghi tài sản

Một bản ghi hữu ích nên có tối thiểu:

| Trường | Nội dung cần ghi |
|---|---|
| Asset ID | Mã định danh ổn định trong danh mục |
| Tên và loại | Domain, IP, web app, API, SaaS, identity hoặc cloud resource |
| Endpoint | FQDN, URL, IP, cổng hoặc định danh tài nguyên |
| Chủ sở hữu | Nhóm hoặc người chịu trách nhiệm nghiệp vụ và kỹ thuật |
| Môi trường | Production, staging, development hoặc sandbox |
| Mức độ quan trọng | Tác động nếu tài sản bị gián đoạn hoặc xâm phạm |
| Phơi lộ | Internet công khai, giới hạn theo nguồn, qua VPN hoặc qua nhà cung cấp |
| Xác thực và quyền | Cơ chế xác thực, vai trò và quyền truy cập chính |
| Dữ liệu | Loại dữ liệu tài sản lưu trữ hoặc xử lý |
| Quan hệ | DNS, CDN, API, identity provider, workload, database, vendor |
| Bằng chứng | Nguồn phát hiện, thời điểm, kết quả xác minh và độ tin cậy |
| Trạng thái | Active, retired, unknown hoặc cần xác minh lại |

Ví dụ bản ghi rút gọn:

~~~yaml
asset_id: WEB-024
name: customer-portal
type: web_application
endpoint: https://portal.example.com
owner: customer-platform
environment: production
exposure: public-internet
authentication: sso-and-mfa
data_classification: confidential
criticality: high
relationships:
  - identity-provider
  - customer-api
  - customer-database
evidence:
  source: approved-external-validation
  observed_at: "2026-11-20"
  confidence: high
status: active
~~~

Thông tin trong ví dụ là dữ liệu minh họa. Trong hệ thống thực tế, không ghi token, mật khẩu hoặc khóa bí mật trực tiếp vào danh mục tài sản. Hãy lưu tham chiếu tới kho bí mật được kiểm soát nếu cần.

### 3.5. Xử lý tài sản chưa rõ chủ sở hữu

Tài sản không xác định được chủ sở hữu là một phát hiện cần được xử lý, không phải lý do để bỏ qua. Hãy giữ lại bằng chứng, đánh dấu độ tin cậy, đối chiếu DNS/cloud/billing và hỏi nhóm có liên quan. Trong thời gian xác minh, áp dụng biện pháp giảm rủi ro phù hợp với mức độ phơi lộ và tác động tiềm tàng.

Không tự ý tắt một dịch vụ chỉ vì chưa tìm được chủ sở hữu. Việc ngừng hoạt động có thể ảnh hưởng tới khách hàng hoặc quy trình kinh doanh. Quyết định thu hồi cần có chủ sở hữu chịu trách nhiệm và kế hoạch thay đổi được phê duyệt.

## 4. Từ danh sách tài sản tới đường tấn công

Danh mục tài sản cho biết những gì đang tồn tại. Bản đồ attack path cho biết một điểm vào có thể dẫn tới đâu.

Một đường tấn công thường kết hợp nhiều yếu tố:

- Điểm vào có thể tiếp cận từ Internet.
- Lỗ hổng, cấu hình yếu hoặc quy trình xác thực không chặt chẽ.
- Danh tính, token hoặc tài khoản có quyền.
- Quan hệ tin cậy giữa ứng dụng, dịch vụ và môi trường.
- Dữ liệu hoặc chức năng có giá trị đối với tổ chức.

Ví dụ sơ đồ khái niệm:

~~~mermaid
flowchart TD
    A[Internet] --> B[Public DNS / CDN]
    B --> C[Customer Portal]
    C --> D[Identity Provider]
    C --> E[Customer API]
    E --> F[Service Identity]
    F --> G[Customer Database]
    H[Vendor SaaS] --> E
    I[Remote Admin Gateway] --> J[Cloud Management Plane]
    J --> F
~~~

Sơ đồ minh họa các quan hệ cần kiểm tra, không khẳng định mọi kết nối đều tồn tại trong một hệ thống cụ thể.

Khi phân tích một đường tấn công, hãy đặt câu hỏi:

1. Điểm bắt đầu có thể được truy cập từ Internet hoặc từ danh tính bên ngoài nào?
2. Hệ thống có yêu cầu xác thực và kiểm tra quyền ở từng bước không?
3. Nếu một tài khoản hoặc dịch vụ bị chiếm, quyền của nó cho phép làm gì?
4. Dữ liệu nào có thể bị đọc, sửa, xóa hoặc làm gián đoạn?
5. Có ranh giới mạng, danh tính hoặc phê duyệt nào ngăn đường đi tiếp không?
6. Có log và cảnh báo đủ để phát hiện hành vi bất thường không?

Đừng dừng ở việc ghi nhận “cổng 443 đang mở” hoặc “API yêu cầu đăng nhập”. Cần hiểu endpoint đó phục vụ nghiệp vụ gì, gọi dịch vụ nào, sử dụng danh tính nào và có thể chạm tới dữ liệu gì.

## 5. Đánh giá và ưu tiên rủi ro

Không nên ưu tiên chỉ theo số lượng tài sản hoặc số cổng mở. Một dịch vụ công khai được thiết kế đúng, có xác thực mạnh và xử lý dữ liệu ít nhạy cảm có thể có rủi ro thấp hơn một endpoint quản trị bị phơi lộ có quyền cao.

Hãy đánh giá theo các chiều sau:

| Chiều đánh giá | Câu hỏi |
|---|---|
| Mức độ tiếp cận | Bất kỳ ai trên Internet có thể truy cập hay cần điều kiện cụ thể? |
| Khả năng khai thác | Có lỗ hổng đã biết, cấu hình yếu hoặc xác thực thiếu sót không? |
| Quyền và phạm vi | Tài khoản hoặc dịch vụ có quyền đọc, sửa hay quản trị những gì? |
| Mức độ quan trọng | Tài sản có hỗ trợ quy trình hoặc dịch vụ trọng yếu không? |
| Dữ liệu | Có xử lý dữ liệu cá nhân, tài chính, bí mật hoặc dữ liệu nhạy cảm không? |
| Đường đi tiếp | Có kết nối tới hệ thống, danh tính hoặc vùng mạng quan trọng không? |
| Khả năng phát hiện | Log, cảnh báo và khả năng phản ứng có đủ không? |
| Độ chắc chắn | Phát hiện có bằng chứng mới, chính xác và được xác minh không? |

Một cách phân loại thực tế:

- **Khẩn cấp:** giao diện quản trị hoặc dữ liệu nhạy cảm đang công khai ngoài dự kiến; có dấu hiệu bị khai thác; hoặc điểm vào có thể dẫn tới quyền kiểm soát hệ thống trọng yếu.
- **Cao:** dịch vụ công khai có lỗ hổng nghiêm trọng, xác thực yếu hoặc quyền quá rộng, với đường tác động rõ ràng.
- **Trung bình:** cấu hình chưa tối ưu hoặc tài sản chưa được quản lý đầy đủ nhưng chưa có đường tác động nghiêm trọng được xác minh.
- **Thấp/theo dõi:** thông tin còn thiếu hoặc rủi ro hạn chế; cần bổ sung bằng chứng và đặt thời hạn rà soát.

Phân loại phải dựa trên bằng chứng và bối cảnh. Điểm CVSS, nếu có, là một tín hiệu kỹ thuật; nó không thay thế đánh giá khả năng tiếp cận, mức độ quan trọng của tài sản, mức độ khai thác thực tế và biện pháp kiểm soát đang áp dụng.

Mỗi phát hiện nên có:

- Mô tả tài sản và điều kiện phơi lộ.
- Bằng chứng có thể tái kiểm tra và thời điểm quan sát.
- Tác động có thể xảy ra tới tính bí mật, toàn vẹn hoặc sẵn sàng.
- Đường tấn công liên quan và các ranh giới tin cậy.
- Chủ sở hữu, mức ưu tiên, biện pháp xử lý và hạn hoàn thành.
- Cách xác minh sau khi khắc phục.

## 6. Giảm attack surface bên ngoài

Giảm attack surface là đưa mỗi điểm vào về trạng thái cần thiết cho nghiệp vụ, giới hạn quyền và làm rõ trách nhiệm quản lý.

### 6.1. Loại bỏ phơi lộ không cần thiết

- Gỡ tài nguyên, endpoint, DNS record và tài khoản đã hết nhu cầu.
- Đóng cổng quản trị công khai; chuyển sang mạng riêng, VPN hoặc cổng truy cập có kiểm soát.
- Hủy hoặc thay thế tên miền phụ trỏ tới dịch vụ đã ngừng hoạt động.
- Xóa dữ liệu và bản sao lưu khỏi vùng công khai theo quy trình lưu giữ dữ liệu.
- Thu hồi ứng dụng SaaS, OAuth integration và token không còn sử dụng.

Trước khi xóa, cần xác minh phụ thuộc và chủ sở hữu để tránh gây gián đoạn. Sau khi thu hồi, kiểm tra lại từ góc nhìn bên ngoài để xác nhận endpoint không còn phản hồi ngoài dự kiến.

### 6.2. Gia cố điểm vào còn cần thiết

- Bắt buộc HTTPS và cấu hình TLS phù hợp; quản lý gia hạn chứng thư.
- Áp dụng MFA cho tài khoản quản trị và truy cập từ xa.
- Kiểm tra quyền ở cả cấp chức năng và cấp đối tượng trong API.
- Giới hạn tốc độ và chống lạm dụng cho endpoint nhạy cảm.
- Đặt WAF hoặc API gateway phù hợp với kiến trúc và nhu cầu vận hành.
- Cập nhật hệ điều hành, framework, thư viện và image container.
- Tắt trang debug, thông tin lỗi chi tiết và cấu hình mặc định không cần thiết.
- Quản lý bí mật trong secret manager; xoay vòng khi có nguy cơ lộ.
- Tách môi trường production khỏi development và staging.
- Giới hạn quyền của tài khoản dịch vụ và ứng dụng OAuth theo nguyên tắc tối thiểu.

Các biện pháp như WAF hoặc CDN có thể giảm một số kiểu truy cập và tấn công, nhưng không sửa được lỗi phân quyền trong ứng dụng hoặc quyền quá rộng của danh tính phía sau.

### 6.3. Bảo vệ ranh giới tin cậy

- Chỉ cho phép luồng mạng cần thiết giữa Internet, vùng ứng dụng, vùng dữ liệu và vùng quản trị.
- Dùng danh tính riêng cho workload và giới hạn quyền theo nhiệm vụ.
- Xác minh danh tính và quyền ở mỗi API hoặc dịch vụ, kể cả khi yêu cầu đến từ mạng nội bộ.
- Giới hạn quyền truy cập của nhà cung cấp theo hệ thống, dữ liệu và thời gian cần thiết.
- Theo dõi thay đổi của DNS, cloud policy, security group, firewall và quyền IAM.
- Đảm bảo log có thể liên kết sự kiện giữa cổng vào, identity provider, ứng dụng và dịch vụ phía sau.

### 6.4. Chuẩn hóa quy trình đưa tài sản ra Internet

Mỗi tài sản mới nên có:

1. Chủ sở hữu nghiệp vụ và kỹ thuật.
2. Lý do cần truy cập từ Internet.
3. Phân loại dữ liệu và mức độ quan trọng.
4. Thiết kế xác thực, phân quyền và giới hạn mạng.
5. Yêu cầu log, cảnh báo, sao lưu và khôi phục.
6. Ngày rà soát hoặc điều kiện thu hồi.
7. Bằng chứng kiểm tra trước khi đưa vào vận hành.

Quy trình này giúp giảm shadow IT và tránh để tài sản thử nghiệm tồn tại lâu hơn nhu cầu.

## 7. Ví dụ thực tế: tên miền phụ thử nghiệm bị bỏ quên

Một nhóm phát triển tạo **staging.example.com** để kiểm thử phiên bản mới. Sau khi dự án kết thúc, máy chủ cũ bị xóa nhưng bản ghi DNS vẫn trỏ tới một dịch vụ lưu trữ bên ngoài. Dịch vụ đích không còn được nhóm quản lý. Một số tệp thử nghiệm từng được tải lên có thông tin gần giống dữ liệu production.

Quy trình xử lý:

1. **Phát hiện:** nguồn kiểm kê DNS ghi nhận tên miền phụ vẫn tồn tại; xác minh thấy bản ghi CNAME trỏ tới dịch vụ bên ngoài.
2. **Xác minh quyền sở hữu:** đối chiếu hồ sơ tên miền, cấu hình cloud và nhóm phát triển để xác nhận đây là tài sản của tổ chức.
3. **Đánh giá:** kiểm tra trạng thái dịch vụ, khả năng truy cập, loại dữ liệu và nguy cơ một bên khác có thể nhận quyền kiểm soát tài nguyên đích.
4. **Giảm rủi ro:** giới hạn truy cập hoặc vô hiệu hóa tài nguyên đích theo quy trình thay đổi; gỡ bản ghi DNS sau khi xác nhận không còn phụ thuộc.
5. **Xử lý dữ liệu và bí mật:** xác định dữ liệu từng được lưu, thực hiện quy trình xử lý sự cố nếu có dấu hiệu lộ dữ liệu, thu hồi bí mật liên quan.
6. **Xác minh khắc phục:** kiểm tra lại DNS và endpoint từ bên ngoài, xác nhận tài nguyên không còn được phơi lộ.
7. **Ngăn tái diễn:** thêm kiểm tra tên miền phụ và tài nguyên cloud vào quy trình kết thúc dự án.

Bài học chính là một dịch vụ có thể đã bị xóa khỏi hệ thống triển khai nhưng vẫn còn dấu vết ở DNS, nhà cung cấp hoặc danh tính. Kiểm kê cần theo dõi cả vòng đời và quan hệ của tài sản.

## 8. Theo dõi liên tục và quản lý thay đổi

Attack surface thay đổi khi tổ chức phát hành ứng dụng, mở API, tạo tài khoản, chuyển cloud, mua dịch vụ SaaS hoặc thay đổi nhà cung cấp. Một lần quét định kỳ không thể phản ánh đầy đủ các thay đổi xảy ra giữa hai lần kiểm tra.

Nên kết hợp:

- **Theo sự kiện:** phát hiện DNS mới, public IP mới, thay đổi cloud policy, chứng thư mới, endpoint mới hoặc OAuth integration mới.
- **Theo lịch:** rà soát danh mục, xác minh tài sản chưa rõ chủ sở hữu và kiểm tra lại các phát hiện cũ.
- **Theo thay đổi nghiệp vụ:** rà soát khi ra mắt sản phẩm, kết thúc dự án, thay nhà cung cấp hoặc di chuyển môi trường.
- **Theo rủi ro:** kiểm tra lại ngay khi xuất hiện lỗ hổng nghiêm trọng hoặc dấu hiệu khai thác liên quan tới công nghệ đang sử dụng.

Một số chỉ số có thể theo dõi:

| Chỉ số | Cách hiểu |
|---|---|
| Tỷ lệ tài sản có chủ sở hữu | Tài sản đã gắn owner / tổng tài sản đã xác minh |
| Tài sản công khai chưa biết | Số tài sản mới chưa được đối chiếu với danh mục nội bộ |
| Tài sản quan trọng phơi lộ ngoài dự kiến | Số điểm phơi lộ có mức tác động cao cần xử lý |
| Thời gian xử lý phát hiện | Thời gian từ lúc xác nhận tới lúc khắc phục |
| Tài sản mồ côi | Tài sản không còn owner hoặc không có mục đích rõ ràng |
| Tỷ lệ phát hiện tái xuất hiện | Phát hiện đã đóng nhưng xuất hiện lại trong kỳ tiếp theo |

Cần định nghĩa rõ cách tính, nguồn dữ liệu và chu kỳ báo cáo. Không nên tối ưu chỉ số bằng cách xóa tài sản khỏi danh mục hoặc đóng phát hiện khi chưa có bằng chứng xác minh.

## 9. Kiểm thử attack surface có phạm vi

Một đợt đánh giá bên ngoài cần có kế hoạch và giới hạn rõ ràng. Tài liệu phạm vi nên ghi:

- Tổ chức và tài sản được phép kiểm tra, bao gồm tên miền, IP, API và môi trường.
- Tài sản bị loại trừ hoặc do bên thứ ba sở hữu.
- Kỹ thuật được phép, mức độ kiểm tra và giới hạn tốc độ.
- Khoảng thời gian, múi giờ, đầu mối kỹ thuật và kênh báo sự cố.
- Điều kiện dừng, ví dụ hệ thống có dấu hiệu quá tải hoặc ảnh hưởng tới người dùng.
- Cách lưu bằng chứng, bảo vệ dữ liệu thu được và thời hạn lưu giữ.
- Cách thông báo phát hiện nghiêm trọng và xác nhận khắc phục.

Bắt đầu bằng kiểm tra cấu hình và xác minh ít xâm lấn. Các thử nghiệm có thể làm thay đổi dữ liệu, gây tải, tạo tài khoản hoặc ảnh hưởng tới dịch vụ cần được phê duyệt cụ thể. Không thử nghiệm trên hệ thống của nhà cung cấp hoặc khách hàng nếu chưa có quyền rõ ràng.

## 10. Checklist rà soát

Dùng checklist sau khi đánh giá một tài sản hoặc một nhóm tài sản công khai:

- [ ] Tài sản nằm trong phạm vi được phép và có bằng chứng xác định quyền sở hữu.
- [ ] Có owner nghiệp vụ và owner kỹ thuật.
- [ ] Tên miền, DNS, IP, cổng và endpoint đã được xác minh.
- [ ] Môi trường production, staging và development được phân biệt.
- [ ] Lý do cần truy cập từ Internet đã được ghi nhận.
- [ ] Cơ chế xác thực, MFA và phân quyền phù hợp với mức độ quan trọng.
- [ ] API kiểm tra quyền ở cấp chức năng và cấp đối tượng.
- [ ] Dữ liệu công khai, dữ liệu nhạy cảm và bản sao lưu được phân loại đúng.
- [ ] Tài khoản dịch vụ, token và tích hợp bên thứ ba có owner và quyền tối thiểu.
- [ ] Luồng mạng và quan hệ tin cậy tới hệ thống phía sau đã được lập bản đồ.
- [ ] Log, cảnh báo và đầu mối phản ứng sự cố đã được xác định.
- [ ] Phát hiện có bằng chứng, mức ưu tiên, người xử lý và hạn hoàn thành.
- [ ] Sau khắc phục đã kiểm tra lại từ góc nhìn bên ngoài.
- [ ] Có lịch hoặc sự kiện kích hoạt để rà soát lại tài sản.

## 11. Những sai lầm thường gặp

**Chỉ kiểm tra địa chỉ IP:** cách này bỏ sót tên miền phụ, SaaS, API gateway, tài khoản đăng nhập, endpoint cloud và tài sản không nằm trong dải IP quen thuộc.

**Tin hoàn toàn vào CMDB:** danh mục nội bộ có thể chậm hơn thực tế. Cần đối chiếu với dữ liệu DNS, cloud và quan sát bên ngoài.

**Coi mọi cổng mở là lỗ hổng:** cần hiểu dịch vụ, mục đích, xác thực, quyền và dữ liệu trước khi kết luận.

**Chỉ quét một lần:** tài sản mới có thể xuất hiện ngay sau đợt kiểm tra. Cần theo dõi thay đổi và xác minh định kỳ.

**Không gắn chủ sở hữu:** phát hiện không có người chịu trách nhiệm thường không được xử lý tới cùng.

**Đóng phát hiện sau khi thay đổi cấu hình:** cần xác minh lại từ bên ngoài và kiểm tra phụ thuộc để bảo đảm phơi lộ đã được xử lý.

**Bỏ qua danh tính và nhà cung cấp:** tài khoản, token và tích hợp SaaS có thể tạo đường vào quan trọng dù không có máy chủ công khai do tổ chức trực tiếp vận hành.

## 12. Kết luận

Attack surface bên ngoài là tập hợp những gì tổ chức đang để thế giới bên ngoài tiếp cận được, bao gồm tài sản kỹ thuật, giao diện ứng dụng, danh tính, dữ liệu và quan hệ với nhà cung cấp. Muốn quản lý hiệu quả, cần kết hợp kiểm kê nhiều nguồn, xác minh trong phạm vi được phép, gắn tài sản với chủ sở hữu, lập bản đồ luồng dữ liệu và đường tấn công, rồi ưu tiên xử lý theo tác động thực tế.

Công việc không kết thúc khi một endpoint được đóng. Tổ chức cần xác minh kết quả, theo dõi thay đổi và đưa yêu cầu quản lý phơi lộ vào vòng đời phát triển, vận hành và kết thúc dịch vụ.

## Thuật ngữ cần nhớ

- **External attack surface:** các điểm vào và quan hệ có thể tiếp cận từ mạng bên ngoài.
- **EASM:** quản lý attack surface bên ngoài thông qua khám phá, xác minh, đánh giá và theo dõi liên tục.
- **Asset inventory:** danh mục tài sản có owner, trạng thái, mức độ quan trọng và bằng chứng.
- **Exposure:** trạng thái một tài sản hoặc chức năng được mở cho một nhóm đối tượng hoặc mạng nhất định.
- **Attack path:** chuỗi điểm vào, quyền và quan hệ có thể dẫn tới tác động bảo mật.
- **Trust boundary:** ranh giới tại đó hệ thống phải xác minh lại danh tính, quyền hoặc dữ liệu đi qua.
- **Orphaned asset:** tài sản còn tồn tại nhưng không có owner hoặc mục đích vận hành rõ ràng.
- **Shadow IT:** hệ thống hoặc dịch vụ được sử dụng ngoài quy trình quản lý chính thức.

