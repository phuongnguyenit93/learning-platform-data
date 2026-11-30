# Quản lý chứng chỉ và tự động hóa gia hạn trên Alibaba Cloud

## 1. Vì sao chứng chỉ là một phần của vận hành bảo mật?

Ứng dụng sử dụng HTTPS cần chứng chỉ TLS còn hiệu lực, khớp với hostname và được cấp bởi chuỗi chứng thực mà client tin cậy. Nếu chứng chỉ hết hạn, sai tên miền hoặc bị triển khai thiếu chuỗi CA trung gian, trình duyệt và các thư viện HTTP có thể từ chối kết nối. Nếu khóa riêng bị lộ, kẻ tấn công có thể giả mạo điểm cuối trong một số điều kiện, và nhóm vận hành phải thực hiện thu hồi, thay khóa và triển khai lại.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ quản lý tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu tới ACK, serverless và tích hợp sự kiện. Bài này thuộc chương **Bảo vệ dữ liệu và bí mật**, tập trung vào quản lý vòng đời chứng chỉ cho các điểm kết thúc TLS trên **ECS, ALB/SLB, CDN, WAF, API Gateway và ACK**, với sự hỗ trợ của **Certificate Management Service** khi khả dụng.

Chứng chỉ HTTPS có thể thay đổi mà không cần thay đổi mã nguồn ứng dụng, nhưng việc cấp mới, xác minh sở hữu tên miền, cập nhật chứng chỉ trên từng điểm kết thúc và xác nhận khách hàng đang nhận đúng chứng chỉ phải được vận hành như một quy trình thống nhất.

**Kết quả học tập:**

1. Phân biệt chứng chỉ, khóa riêng, CSR, CA, chuỗi chứng thực, SAN và nơi TLS thực sự kết thúc.
2. Thiết kế inventory và giám sát hạn dùng cho nhiều tên miền và nhiều dịch vụ Alibaba Cloud.
3. Phân biệt **gia hạn thuê bao**, **xin cấp lại chứng chỉ** và **tự động triển khai** trong Certificate Management Service.
4. Chọn giải pháp phù hợp cho ALB/CDN/WAF/ECS và ACK; nhận diện các điểm dễ đứt chuỗi tự động hóa.
5. Xây dựng runbook kiểm thử, rollover, rollback, thu hồi khóa và cảnh báo trước khi chứng chỉ hết hạn.

## 2. Nền tảng TLS và thành phần của chứng chỉ

### 2.1. Chứng chỉ, khóa riêng, CA và CSR

| Thành phần | Vai trò | Cách bảo vệ |
| --- | --- | --- |
| **Private key** | Chứng minh danh tính máy chủ trong quá trình TLS theo cơ chế xác thực của giao thức | Không đưa vào Git, log, ảnh chụp hoặc máy cá nhân không kiểm soát; hạn chế quyền đọc |
| **Public key** | Khóa công khai tương ứng với khóa riêng | Có thể được đưa vào chứng chỉ |
| **Certificate (X.509)** | Ràng buộc public key với tên miền/chủ thể, thời hạn và đơn vị cấp | Theo dõi issuer, serial, fingerprint, SAN và ngày hết hạn |
| **CSR** | Yêu cầu cấp chứng chỉ chứa public key và thông tin chủ thể; được ký bằng private key tương ứng | Không chứa private key, nhưng quy trình tạo CSR phải bảo vệ private key |
| **CA** | Đơn vị cấp và ký chứng chỉ dựa trên quy trình xác minh | Chỉ tin cậy các CA phù hợp với loại môi trường |
| **Intermediate certificate** | Mắt xích giữa server certificate và root CA | Triển khai đủ intermediate chain theo yêu cầu |
| **Root CA** | Gốc tin cậy thường có trong trust store của client | Quản lý trust store và vòng đời riêng |

Ví dụ một luồng xác thực phổ biến:

~~~mermaid
flowchart LR
    K["Tạo key pair"] --> C["Tạo CSR"]
    C --> V["CA xác minh domain / tổ chức"]
    V --> I["CA cấp certificate"]
    I --> D["Triển khai certificate + private key\nvà intermediate chain"]
    D --> T["Client thực hiện TLS handshake"]
    T --> S["Kiểm tra SAN, trust chain,\nthời gian và chính sách TLS"]
~~~

Trong TLS hiện đại, chứng chỉ máy chủ dùng để **xác thực danh tính**, còn các khóa phiên bảo mật được thiết lập trong handshake. Không nên hiểu rằng toàn bộ dữ liệu HTTPS luôn được mã hóa trực tiếp bằng khóa riêng trong chứng chỉ.

### 2.2. Những trường quan trọng cần kiểm tra

- **Subject Alternative Name (SAN):** các hostname được chứng chỉ bảo vệ; client hiện đại dựa vào SAN khi xác minh tên máy chủ.
- **Not Before / Not After:** khoảng hiệu lực của chứng chỉ; kiểm tra thời gian hệ thống và sai lệch đồng hồ.
- **Issuer và chain:** CA cấp và chuỗi chứng thực liên quan; certificate tự ký không tự động được client công khai tin cậy.
- **Extended Key Usage / Key Usage:** vai trò cho phép của chứng chỉ, chẳng hạn xác thực máy chủ TLS.
- **Serial number và fingerprint:** hỗ trợ kiểm kê, xác nhận chứng chỉ đang phục vụ và điều tra.
- **Thuật toán khóa/chữ ký:** phải phù hợp với các client và chính sách bảo mật đang dùng.

Lệnh kiểm tra file chứng chỉ PEM **chỉ đọc** trên máy có OpenSSL:

~~~bash
openssl x509 -in server.crt -noout \
  -subject -issuer -dates -serial -fingerprint -sha256 \
  -ext subjectAltName
~~~

Ví dụ này không đọc private key. Khi dùng certificate dạng PEM, cần chắc chắn file thực sự chứa certificate và có định dạng mà OpenSSL hỗ trợ.

### 2.3. Chứng chỉ công khai, nội bộ và wildcard

| Loại | Phù hợp | Lưu ý |
| --- | --- | --- |
| Chứng chỉ TLS công khai | Domain phục vụ browser/mobile/đối tác qua Internet | Phải xác minh sở hữu domain, tuân thủ yêu cầu CA và thời hạn chứng chỉ |
| Chứng chỉ private CA | mTLS, dịch vụ nội bộ hoặc thiết bị đã quản lý trust store | Client phải được cấp và tin cậy root/intermediate CA nội bộ |
| Wildcard (ví dụ *.example.com) | Nhiều subdomain cùng cấp | Không tự bao phủ domain gốc example.com hoặc subdomain nhiều cấp |
| SAN đa tên miền | Một điểm kết thúc phục vụ nhiều hostname được liệt kê | Tăng phạm vi ảnh hưởng nếu private key bị lộ; theo dõi từng SAN |

Với wildcard, **DNS-01** là phương thức xác minh phổ biến trong ACME; HTTP-01 không hỗ trợ wildcard trong quy trình ACME chuẩn. Chọn loại chứng chỉ dựa trên tên miền cần phục vụ và mô hình triển khai, không dùng wildcard cho mọi dịch vụ chỉ để giảm số lượng certificate nếu không có nhu cầu thực.

## 3. TLS kết thúc ở đâu trong kiến trúc Alibaba Cloud?

Một ứng dụng có thể có nhiều điểm kết thúc TLS, mỗi điểm cần có chứng chỉ phù hợp.

~~~mermaid
flowchart LR
    U["Browser / API client"] -->|HTTPS 1| CDN["CDN hoặc WAF"]
    CDN -->|HTTPS 2| ALB["ALB / HTTPS listener"]
    ALB -->|HTTPS 3 nếu cấu hình| APP["Ứng dụng ECS / ACK"]
    APP --> DB["Dịch vụ nội bộ"]
    CMS["Certificate Management Service"] -. "Cấp và quản lý chứng chỉ" .-> CDN
    CMS -. "Cấp và quản lý chứng chỉ" .-> ALB
    CMS -. "Cấp / phân phối tùy cơ chế" .-> APP
~~~

Trong thực tế, không phải mọi hệ thống đều có đủ CDN, WAF và ALB; sơ đồ minh họa một đường đi nhiều tầng. Nếu mỗi chặng dùng HTTPS thì **mỗi chặng có điểm kết thúc TLS riêng**, phải kiểm tra chứng chỉ/CA và cấu hình client tương ứng. Việc cập nhật chứng chỉ phía browser gặp CDN không tự động cập nhật chứng chỉ giữa CDN và origin.

| Điểm kết thúc TLS | Nơi quản lý chứng chỉ | Điều cần xác nhận |
| --- | --- | --- |
| CDN / WAF | Chứng chỉ được gắn vào domain hoặc listener HTTPS tương ứng | Domain, cấu hình origin, chứng chỉ edge, SNI và chế độ HTTPS tới origin |
| ALB / SLB | Listener HTTPS và tài nguyên certificate được tham chiếu | Listener đang dùng certificate nào, default và SNI certificates |
| API Gateway | Domain custom và cấu hình HTTPS theo sản phẩm | Chứng chỉ của domain API và hạn mức/tính năng hỗ trợ |
| ECS tự quản | Nginx/Apache/Tomcat hoặc reverse proxy cài trên máy | Đường dẫn file, quyền private key, cấu hình reload, TLS chain |
| ACK | Ingress controller, ALB Ingress, gateway hoặc Pod | TLS kết thúc tại ALB hay bên trong Pod; controller/Secret nào sở hữu cấu hình |
| OSS custom domain / service khác | Tùy tính năng HTTPS của dịch vụ | Certificate được triển khai ở đúng nơi xử lý HTTPS public |

Alibaba Cloud cung cấp phương thức triển khai certificate tới một số sản phẩm cloud (bao gồm CDN, WAF, ALB, API Gateway và các kịch bản ACK được hỗ trợ). **Không thể giả định một thao tác áp dụng cho mọi vùng, phiên bản và sản phẩm**; kiểm tra danh sách hỗ trợ, loại tác vụ và hạn chế trước khi cấu hình. Một số cơ chế deployment chỉ cập nhật certificate đang tồn tại, không thực hiện cấp mới hoặc cấu hình HTTPS lần đầu.

## 4. Ba vòng đời khác nhau: thuê bao, chứng chỉ, triển khai

Đây là phân biệt quan trọng nhất khi tự động hóa trên Alibaba Cloud.

| Vòng đời | Sự kiện cần quản lý | Kết quả đúng | Rủi ro nếu nhầm |
| --- | --- | --- | --- |
| **Thuê bao / quyền sử dụng dịch vụ** | Mua, gia hạn kỳ dịch vụ, thanh toán | Quyền tiếp tục yêu cầu cấp chứng chỉ theo gói | Thuê bao còn hiệu lực nhưng certificate đang phục vụ đã hết hạn |
| **Chứng chỉ được CA cấp** | Xác minh domain, cấp mới, xoay khóa, thay certificate trước Not After | Có certificate mới còn hạn và khớp domain | Đã gia hạn thuê bao nhưng chưa có certificate mới |
| **Triển khai ra endpoint** | Gắn certificate mới vào CDN/WAF/ALB/ECS/ACK, reload/đồng bộ | Client kết nối tới endpoint và nhận certificate mới | Console báo đã cấp mới nhưng website vẫn gửi chứng chỉ cũ |

Theo tài liệu **Alibaba Cloud SSL Certificate Management V2.0** cập nhật năm 2026:

- **Auto-renewal của thuê bao** là cơ chế tự động thanh toán/gia hạn **thời hạn dịch vụ** khi đáp ứng điều kiện; nó **không tự động kéo dài Not After của chứng chỉ đã cấp**.
- **Automatic hosting / auto-managed certificate** có thể tự động nộp hồ sơ xin chứng chỉ kế tiếp trước khi chứng chỉ hiện tại hết hạn, và tự động triển khai tới một số dịch vụ Alibaba Cloud liên kết **nếu thỏa điều kiện**.
- Chứng chỉ DV có thể được xác minh tự động khi domain/DNS được quản lý phù hợp hoặc đã có ủy quyền xác minh; với OV/EV, bước xác minh tổ chức qua CA có thể cần thao tác của con người.
- Chứng chỉ **được upload từ nguồn bên ngoài** có thể có giới hạn về hosting; phải quản lý vòng đời tại nơi cấp ban đầu hoặc thay bằng phương thức được dịch vụ hỗ trợ.
- Các tính năng của quản lý chứng chỉ phiên bản cũ và V2.0 khác nhau. Phải kiểm tra trạng thái hosting, certificate còn hạn, thuê bao và deployment bằng các trường riêng.

**Không có nghĩa là bật “Auto-Renewal” một lần rồi có thể quên chứng chỉ.** Ngay cả khi hosting và deployment tự động, cần giám sát việc cấp mới, thay đổi DNS, yêu cầu xác minh của CA, lỗi triển khai và certificate thực tế mà người dùng nhận.

### 4.1. Thời hạn chứng chỉ không nhất thiết bằng thời hạn thuê bao

Một thuê bao có thể kéo dài nhiều tháng/năm nhưng từng chứng chỉ CA cấp chỉ có thời hạn ngắn hơn theo chính sách ngành và loại sản phẩm. Tại thời điểm biên soạn, chính sách và các mốc hiệu lực đang thay đổi; không cố định mặc định mọi certificate luôn có thời hạn 365 hoặc 90 ngày.

Ví dụ giả định:

~~~text
Thuê bao dịch vụ: 01/01/2027 ---------- 01/01/2028
Certificate A:     01/01/2027 -- 01/07/2027
Certificate B:                  20/06/2027 -- 20/12/2027
Certificate C:                                10/12/2027 -- ...
~~~

Thời điểm cấp, chồng lấp và hạn cụ thể chỉ minh họa. Phải có **thời gian chồng lấp** để triển khai certificate mới và quay lui nếu có lỗi trước khi certificate cũ hết hiệu lực.

## 5. Cấp chứng chỉ và xác minh quyền sở hữu domain

### 5.1. Chọn chứng chỉ và tên miền

Tạo inventory theo hostname hoặc SAN, sau đó chọn:

- **DV** cho trường hợp chỉ cần chứng minh quyền kiểm soát domain.
- **OV/EV** khi yêu cầu kiểm tra tổ chức và chính sách doanh nghiệp phù hợp, lưu ý thời gian xử lý và xác minh.
- **Single-domain, wildcard hoặc SAN certificate** tùy phạm vi dùng và cách cô lập sự cố.
- **Khóa và thuật toán** phù hợp client (ví dụ RSA/ECDSA theo yêu cầu của dịch vụ và thiết bị), có kế hoạch xoay key pair.
- **Nhà cấp CA / Certificate Management Service** phù hợp ngân sách, SLA và khả năng tự động hóa.

Kiểm tra hostname được client truy cập thực tế, kể cả redirect từ HTTP sang HTTPS, subdomain có hoặc không có www, custom domain của OSS/API và tên miền qua CDN/WAF.

### 5.2. Domain validation: DNS-01 và HTTP-01

Hai phương thức phổ biến trong các luồng ACME:

| Phương thức | Nguyên lý | Phù hợp | Hạn chế |
| --- | --- | --- | --- |
| DNS-01 | Chứng minh quyền điều khiển domain bằng bản ghi TXT theo challenge | Wildcard, dịch vụ chưa mở Internet, quy trình tự động qua API DNS | Cần quyền cập nhật DNS; DNS propagation và delegation có thể gây lỗi |
| HTTP-01 | CA truy cập challenge HTTP theo đường dẫn được chỉ định tại hostname | Web/API công khai, có định tuyến HTTP phù hợp | Không dùng cho wildcard ACME; proxy/WAF/redirect có thể cản truy cập |

Quy trình xác minh trong **Certificate Management Service** có thể có tên và cách hiển thị khác với ACME, chẳng hạn nhập bản ghi TXT theo hướng dẫn của CA hoặc dùng xác minh tự động qua Alibaba Cloud DNS. Không giả định mọi chứng chỉ thương mại đều hỗ trợ cùng giao thức ACME hoặc cùng phương thức.

Ví dụ kiểm tra bản ghi TXT cho ACME DNS-01:

~~~bash
dig TXT _acme-challenge.api.example.com +short
~~~

Giá trị TXT chỉ là token thách thức của CA, không phải private key. Domain ví dụ phải thay bằng domain thật; tùy dịch vụ, người dùng có thể phải dùng bản ghi CNAME/giá trị được chỉ dẫn trong console thay cho TXT trực tiếp.

### 5.3. Phân quyền DNS để tự động hóa

Quyền sửa DNS là quyền nhạy cảm: người có thể thêm bản ghi xác minh có thể yêu cầu cấp chứng chỉ cho một số hostname nếu các điều kiện khác được đáp ứng. Áp dụng:

1. RAM role hoặc cơ chế cấp quyền riêng cho quy trình certificate theo nguyên tắc tối thiểu.
2. Chỉ quyền cần thiết trên vùng DNS / bản ghi tương ứng nếu dịch vụ hỗ trợ phạm vi hẹp.
3. Không hard-code AccessKey vào manifest, script hoặc repository; ưu tiên short-lived credentials và cơ chế danh tính workload được hỗ trợ.
4. Có audit log về sửa DNS, yêu cầu cấp certificate và thay đổi quyền.
5. Không xóa tùy tiện bản ghi challenge/delegation đang phục vụ cho quy trình gia hạn tự động.

Với domain dùng DNS bên thứ ba, cần kiểm tra cách sản phẩm cấp certificate tự động: khả năng tự tạo record có thể không tồn tại, hoặc cần ủy quyền/phối hợp khác. Không chuyển DNS của domain sản xuất chỉ vì muốn thử một kịch bản lab.

## 6. Tổ chức vòng đời bằng Certificate Management Service

### 6.1. Kiểm kê tập trung

Tại console Certificate Management Service, xác định chứng chỉ nằm ở phiên bản/quản lý nào. Đối với từng certificate, ghi tối thiểu:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Domain/SAN | api.example.com | Phạm vi danh tính |
| Certificate fingerprint/serial | Giá trị kiểm tra thực tế | Phân biệt các lần cấp |
| Loại/issuer | DV / một CA | Quy trình xác minh, trust |
| Not Before, Not After | Giá trị thời gian UTC | Theo dõi hạn chứng chỉ hiện tại |
| Subscription expiry | Ngày kết thúc thuê bao | Theo dõi quyền cấp/gia hạn dịch vụ |
| Auto-hosting status | Enabled / Disabled | Có tự xin cấp certificate mới không |
| Auto-renewal status | Enabled / Disabled | Có gia hạn/thanh toán dịch vụ tự động không |
| Deployment targets | WAF domain, ALB listener, ECS host | Nơi cần cập nhật certificate |
| Owner / on-call | Team chịu trách nhiệm | Ai xử lý lỗi cấp hoặc triển khai |
| Last verified at | Thời gian xác thực từ bên ngoài | Bằng chứng certificate thực sự đang phục vụ |

Đừng chỉ dựa trên inventory trong console nếu có certificate được tạo ở CA bên ngoài hoặc cert-manager Kubernetes. Một domain có thể được phục vụ bằng certificate không còn trùng với certificate được hiển thị ở nơi quản lý.

### 6.2. Các bước quy trình cho chứng chỉ thương mại

Theo hướng dẫn của Certificate Management Service V2.0, vòng đời thông thường gồm:

1. **Purchase/create subscription** theo loại certificate và kỳ dịch vụ.
2. **Apply** bằng thông tin domain/SAN và CSR/key strategy phù hợp.
3. **Domain validation** và kiểm tra tổ chức khi áp dụng.
4. **Issued:** có certificate hợp lệ do CA cấp.
5. **Deploy:** gắn certificate tới đúng điểm TLS termination.
6. **Verify:** truy cập thực tế bằng HTTPS/SNI từ phía client, xác nhận fingerprint/expiry/chain.
7. **Monitor and rotate:** trước hạn, xin cấp certificate mới, triển khai, xác thực rồi gỡ certificate cũ sau giai đoạn chuyển tiếp.

Việc mua thành công **chưa có nghĩa certificate đã cấp**, và trạng thái **Issued chưa có nghĩa dịch vụ public đang dùng certificate mới**.

### 6.3. Hosting và triển khai tự động: điều kiện cần

Để tự động hóa hoàn chỉnh, phải đồng thời trả lời:

- **Ai phát hiện hạn?** Certificate Management Service, cert-manager hay lịch job riêng?
- **Ai xin cấp mới?** Managed hosting, ACME client hoặc quy trình CA doanh nghiệp?
- **Ai xác minh domain?** DNS API, HTTP challenge, hoặc thao tác người vận hành?
- **Ai giữ private key?** Dịch vụ cloud, phần mềm trong ECS, secret trên ACK hoặc hệ thống HSM/KMS phù hợp?
- **Ai triển khai tới điểm TLS?** Cloud product deployment, controller, agent hoặc quy trình CI/CD?
- **Ai xác nhận cutover?** Health check và TLS handshake đo từ client vào hostname thật.
- **Ai xử lý khi tự động hóa thất bại?** Người trực, cảnh báo và runbook.

Trong V2.0, bật auto-hosting cho chứng chỉ đủ điều kiện là **một bước cần kiểm tra**. Trong một số kịch bản, việc triển khai tự động tới dịch vụ cloud được liên kết diễn ra khi certificate mới được cấp; còn server tự quản trên ECS có thể cần một deployment task/agent hoặc thao tác riêng. Không coi “đã bật hosting” là bằng chứng ECS/Nginx đã dùng certificate mới.

### 6.4. Chọn phương thức triển khai theo đích

| Đích | Phương thức phù hợp | Bước xác minh |
| --- | --- | --- |
| CDN/WAF/ALB/CLB và dịch vụ được hỗ trợ | Triển khai certificate qua Certificate Management Service hoặc cấu hình trên console sản phẩm | Kiểm tra HTTPS domain thực tế và listener/SNI |
| ECS chạy Nginx/Apache | Cơ chế server deployment được hỗ trợ, agent hoặc script bảo mật nội bộ | Kiểm tra file, reload và TLS handshake từ client |
| ACK sử dụng ALB Ingress | Có thể dùng cert-manager kết hợp ALB Ingress controller ở phiên bản/kịch bản được hỗ trợ | Certificate/Secret/Ingress/ALB listener có cùng certificate mới |
| ACK kết thúc TLS trong Pod | cert-manager hoặc pipeline cấp/đẩy Secret với kiểm soát quyền | Pod đang mount/đọc certificate mới và reload thành công |
| Ứng dụng với CA nội bộ | Private CA + cơ chế phát hành/đẩy trust chain riêng | Client và server tin cậy đúng CA, certificate còn hiệu lực |

Tài liệu Alibaba Cloud có các phương thức triển khai tới cloud products và server, nhưng một số tác vụ **chỉ hỗ trợ cập nhật certificate đã có**, hoặc có giới hạn hệ điều hành, phiên bản web server và loại instance. Luôn xem điều kiện tương thích trước khi tự động hóa hoặc thay file trên production.

## 7. Kiểm chứng chứng chỉ đang phục vụ

### 7.1. Kiểm tra certificate trên endpoint từ bên ngoài

Đây là phép đo quan trọng nhất sau triển khai: trình duyệt hoặc client thực sự nhận certificate nào?

~~~bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -showcerts </dev/null
~~~

Tham số **-servername** gửi SNI để chọn đúng certificate trên server đa domain. Quan sát certificate chain và phần xác minh trong output. Với môi trường nhiều origin/region, kiểm thử qua các entrypoint tương ứng và từ nhiều vị trí truy cập hợp lệ.

Có thể lấy nhanh ngày hết hạn của certificate đầu tiên được server gửi:

~~~bash
openssl s_client -connect api.example.com:443 \
  -servername api.example.com </dev/null 2>/dev/null \
  | openssl x509 -noout -dates -subject -issuer -fingerprint -sha256
~~~

Lệnh trên **đọc và mô tả leaf certificate**, không thay cho phép xác minh đầy đủ hostname, trust chain và chính sách TLS của client. Nếu việc bắt tay TLS thất bại, pipeline có thể không có certificate để phân tích; kiểm tra exit code và output thay vì giả định thành công.

### 7.2. Cần so khớp những gì?

| Điểm kiểm tra | Kết quả mong đợi | Lỗi thường gặp |
| --- | --- | --- |
| DNS | Domain trỏ đến entrypoint đúng | Resolver còn cache bản ghi cũ |
| SNI / SAN | Certificate bao phủ hostname được truy cập | Gắn certificate của domain khác/default listener |
| Trust chain | Chain hợp lệ theo trust store của client | Thiếu intermediate, CA không được tin cậy |
| Not Before / Not After | Certificate nằm trong khoảng hiệu lực | Dịch vụ vẫn dùng cert cũ hoặc đồng hồ sai |
| Serial/fingerprint | Khớp bản mới theo rollout plan | Một edge/region/replica chưa cập nhật |
| Protocol/TLS | TLS policy tương thích client được hỗ trợ | Chỉ hỗ trợ cipher/protocol mà client cũ không dùng |
| Chuyển hướng | HTTP→HTTPS trỏ đúng domain | Redirect vòng lặp hoặc chuyển sang hostname không có SAN |

**Không chỉ thử một lần trong trình duyệt:** CDN edge có thể phân tán, ALB có nhiều listener, ACK có nhiều ingress hoặc một số Pod chưa reload. Nếu khách hàng ở các khu vực khác nhau nhận certificate khác nhau, cần kiểm tra trạng thái triển khai từng điểm.

## 8. Tự động hóa cho ECS và Nginx

### 8.1. Nguyên tắc triển khai không gián đoạn

Với server tự quản, một quy trình triển khai certificate an toàn gồm:

1. Nhận certificate mới từ CA/hệ thống được ủy quyền.
2. Xác nhận private key tương ứng certificate, SAN, chain và thời gian hiệu lực trước khi đưa vào web server.
3. Ghi vào vị trí mới với quyền file tối thiểu; không ghi trực tiếp lên file đang được Nginx dùng nếu có thể tránh.
4. Kiểm thử cấu hình Nginx trên bộ file mới.
5. Chuyển tham chiếu tới certificate mới hoặc thay symlink theo cách atomic được hỗ trợ, rồi **graceful reload**.
6. Kiểm tra HTTPS thực tế trên hostname/port qua SNI.
7. Nếu fail, trả về tham chiếu certificate cũ **khi certificate cũ còn hiệu lực**, reload, thông báo và điều tra.

Ví dụ cấu hình Nginx khái niệm:

~~~nginx
server {
    listen 443 ssl;
    server_name api.example.com;

    ssl_certificate     /etc/nginx/tls/live/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/live/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

Sau khi file mới được triển khai và kiểm soát quyền:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Nếu lệnh kiểm tra cấu hình thất bại, **không reload**; hai lệnh ở trên là các bước tuần tự có kiểm soát. Script production cần kiểm tra exit code, lấy lại log lỗi và chỉ reload khi validation thành công. Không chạy trực tiếp ví dụ nếu đường dẫn/file chưa tồn tại.

### 8.2. Quản lý private key

Private key là bí mật quan trọng. Các nguyên tắc:

- Tạo private key tại điểm quản lý tin cậy, ưu tiên không xuất nếu dịch vụ/HSM hỗ trợ.
- Không gửi private key qua chat, email, log, ticket hoặc commit Git; không encode Base64 rồi coi là đã mã hóa.
- Giới hạn quyền file và tài khoản tiến trình thực sự cần đọc.
- Lưu backup được mã hóa nếu chính sách yêu cầu; ghi rõ cơ chế khôi phục.
- Xoay key pair khi cấp chứng chỉ mới theo chính sách, đặc biệt sau nghi ngờ lộ khóa.
- Nếu dùng agent hoặc hệ thống triển khai, cấp quyền vừa đủ, giám sát audit log và tránh dùng AccessKey dài hạn.

Việc tạo certificate mới bằng cùng private key có thể hợp lệ trong một số quy trình nhưng làm kéo dài phạm vi ảnh hưởng nếu khóa đã bị lộ. Với certificate mới nên cân nhắc tạo key mới và kế hoạch cutover an toàn.

## 9. Tự động hóa trong Kubernetes ACK với cert-manager

### 9.1. Vai trò của cert-manager

**cert-manager** là controller Kubernetes quản lý tài nguyên certificate. Khi tích hợp với **ACME issuer** phù hợp, nó có thể phát hành mới và gia hạn certificate trước hạn. Controller cập nhật Kubernetes **Secret loại kubernetes.io/tls** gồm cặp dữ liệu tls.crt/tls.key. Ingress hoặc ứng dụng tham chiếu Secret đó.

Alibaba Cloud có hướng dẫn sử dụng **cert-manager với ALB Ingress**: cert-manager xử lý xác minh ACME bằng DNS-01/HTTP-01; ALB Ingress controller có thể lấy certificate từ Secret, đồng bộ certificate tới Certificate Management Service và cập nhật HTTPS listener theo cơ chế được hỗ trợ. Phải kiểm tra phiên bản ACK, ALB Ingress controller và đường đi chính xác của TLS termination trước khi áp dụng.

~~~mermaid
flowchart TD
    CERT["Certificate CRD"] --> CM["cert-manager controller"]
    ISS["Issuer / ClusterIssuer"] --> CM
    CM --> ACME["ACME challenge + CA"]
    ACME --> CM
    CM --> SECRET["Kubernetes TLS Secret"]
    SECRET --> INGRESS["Ingress / Gateway / ALB controller"]
    INGRESS --> CLIENT["TLS endpoint cho client"]
    CLIENT -. "Kiểm thử leaf cert và chain" .-> VERIFY["Monitoring / alert"]
~~~

### 9.2. Mẫu tài nguyên Certificate

Giả sử cluster đã có cert-manager, **ClusterIssuer** tên **public-acme-production** được cấu hình đúng với ACME CA và DNS/HTTP solver:

~~~yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: api-example-com
  namespace: demo
spec:
  secretName: api-example-com-tls
  dnsNames:
    - api.example.com
  issuerRef:
    name: public-acme-production
    kind: ClusterIssuer
~~~

Manifest này **chưa tự hoạt động** nếu ClusterIssuer, solver, quyền cập nhật DNS/Ingress hoặc tên miền chưa được cấu hình. Đây là cấu hình mẫu, không tạo sẵn CA tài khoản sản xuất. Trong triển khai thực tế cần cấu hình issuer/solver riêng và kiểm tra mọi bước từ challenge tới Secret.

Lệnh kiểm tra mà không cần in private key:

~~~bash
kubectl -n demo get certificate
kubectl -n demo describe certificate api-example-com
kubectl -n demo get certificaterequests
kubectl -n demo get orders
kubectl -n demo get challenges
kubectl -n demo get secret api-example-com-tls \
  -o jsonpath='{.type}'
~~~

Tùy trạng thái và phiên bản CRD, một số loại tài nguyên tạm thời như Order/Challenge có thể không còn khi quá trình cấp đã hoàn tất. Tránh xuất YAML/JSON đầy đủ của TLS Secret ra log vì dữ liệu **tls.key** được mã hóa Base64 trong manifest nhưng vẫn là private key có thể giải mã.

### 9.3. Tránh xung đột nhiều cơ chế quản lý

Nếu cert-manager sở hữu TLS Secret, hãy để controller cập nhật Secret. Nếu dùng **tác vụ deployment từ Certificate Management Service** cho ACK, cần theo đúng cơ chế tạo/cập nhật tài nguyên được sản phẩm hỗ trợ. **Không để hai controller/agent cùng ghi một Secret hoặc listener** mà không có cơ chế phối hợp; việc reconcile có thể khiến certificate quay về bản cũ.

Ví dụ:

- **Mô hình A:** cert-manager sở hữu Certificate/Secret; ALB Ingress controller đồng bộ nội dung tới ALB listener.
- **Mô hình B:** Certificate Management Service sở hữu certificate và tác vụ deployment cập nhật tài nguyên được hỗ trợ; không dùng cert-manager để đồng thời ghi đè.
- **Mô hình C:** TLS termination trong Pod; container/reverse proxy phải có cơ chế đọc file/Secret mới và reload. Secret thay đổi không bảo đảm tiến trình ứng dụng tự reload.

Khi sử dụng HTTP-01, ingress/WAF/CDN không được phá luồng xác minh challenge; khi sử dụng DNS-01, cần quyền DNS tin cậy và kiểm tra propagation. Với wildcard, ưu tiên DNS-01 theo điều kiện CA hỗ trợ.

## 10. Theo dõi hạn và kiểm tra tự động

### 10.1. Đo khoảng thời gian còn lại

Từ certificate có thời điểm hết hạn **Not After**, số ngày còn lại ở thời điểm kiểm tra là:

~~~text
days_until_expiry = (not_after_utc - now_utc) / 86400
~~~

Phải xử lý múi giờ và đồng hồ nhất quán, tránh chuyển đổi theo ngày lịch địa phương rồi bỏ qua phần giờ. Không nhầm **subscription end date** với **certificate Not After**.

Một số công cụ có thể xuất metric như **ssl_cert_not_after** hoặc **probe_ssl_earliest_cert_expiry** nhưng tên metric tùy exporter. Nếu dùng Prometheus/Blackbox Exporter, kiểm tra tên/label thực tế trước khi áp dụng PromQL. Với giá trị là Unix timestamp tính bằng giây, ý tưởng cảnh báo có thể là:

~~~promql
(probe_ssl_earliest_cert_expiry - time()) / 86400 < 14
~~~

Biểu thức chỉ hợp lệ nếu exporter phát metric tương ứng và target được cấu hình đầy đủ. Nên có cảnh báo riêng khi target **không được đo**, chứ không hiểu metric vắng mặt là certificate vẫn còn hạn.

### 10.2. Thiết kế ngưỡng cảnh báo theo chính sách

Ví dụ một chính sách nội bộ minh họa:

| Còn lại đến Not After | Mức | Hành động |
| --- | --- | --- |
| 30 ngày | Thông báo sớm | Kiểm tra CA, quyền DNS, trạng thái hosting và deployment target |
| 14 ngày | Cần xử lý | Rà hồ sơ xin cấp, xác minh domain/OV/EV và thử triển khai |
| 7 ngày | Khẩn | Escalate cho on-call và owner, kiểm tra phương án cấp lại thủ công |
| 3 ngày | Sự cố nghiêm trọng | Ưu tiên thay certificate, theo dõi từng endpoint, sẵn sàng xử lý gián đoạn |
| Đã hết hạn | Incident | Khôi phục HTTPS hợp lệ, xác minh đầy đủ và postmortem |

Ngưỡng không phải mặc định bắt buộc của Alibaba Cloud. Với certificate thời hạn ngắn hoặc CA cần xác minh tổ chức kéo dài, mốc cảnh báo phải được đặt phù hợp hơn. Đừng chỉ bắt đầu xin cấp chứng chỉ khi còn 1–2 ngày.

### 10.3. Hai nguồn quan sát bổ sung

**Control-plane:** trạng thái Certificate Management Service hoặc cert-manager, Order/Challenge, deployment task, thông báo thanh toán/xác minh.

**Data-plane:** certificate mà client nhận qua DNS/SNI từ domain thật, validity/chain, độ trễ TLS, lỗi handshake, response của ứng dụng sau chuyển đổi.

Chỉ có control-plane không phát hiện được trường hợp certificate mới đã được cấp nhưng một ALB listener hoặc CDN edge vẫn dùng certificate cũ. Chỉ có data-plane thì không biết vì sao quá trình cấp kế tiếp đang bị kẹt.

## 11. Thiết kế quy trình gia hạn tự động chịu lỗi

### 11.1. State machine đề xuất

~~~mermaid
stateDiagram-v2
    [*] --> Discovered
    Discovered --> Healthy: Certificate còn hạn
    Healthy --> RenewalDue: Đến ngưỡng renew
    RenewalDue --> Validating: Xin cấp + domain validation
    Validating --> Issued: CA cấp mới
    Validating --> Failed: DNS/CA/authorization lỗi
    Issued --> Deploying: Bắt đầu cập nhật đích
    Deploying --> Verifying: Deploy thành công
    Deploying --> Failed: Task/agent/controller lỗi
    Verifying --> Healthy: TLS endpoint thực tế đúng
    Verifying --> Failed: Sai SAN/chain/fingerprint
    Failed --> RenewalDue: Sửa nguyên nhân và retry có giới hạn
~~~

Trong vận hành thực tế, cần lưu trạng thái, thời điểm retry, request ID, deployment version và certificate fingerprint để phân biệt tác vụ mới với tác vụ chạy lại.

### 11.2. Điều kiện để một lần xoay chứng chỉ được coi là thành công

Một workflow chỉ báo **SUCCESS** khi:

1. CA đã cấp certificate mới còn hạn và có SAN đúng.
2. Private key tương ứng certificate, quyền quản lý an toàn.
3. Certificate/chain được triển khai đến toàn bộ endpoint bắt buộc.
4. Client kiểm tra HTTPS/SNI từ đường công khai hoặc đường nội bộ thích hợp đều thấy certificate đúng.
5. Ứng dụng trả phản hồi kỳ vọng, không tăng lỗi handshake/5xx đáng kể.
6. Alert và monitoring xác nhận không còn endpoint gửi certificate cũ sắp hết hạn.

Sau đó mới xóa/thu hồi tài nguyên cũ theo chính sách và thời gian chồng lấp. **Không xóa khóa/chứng chỉ cũ quá sớm** khiến rollback không thể thực hiện trong lúc certificate mới có vấn đề; nhưng cũng không giữ private key cũ mãi mà không có lý do.

### 11.3. Retry và rollback

- Retry các lỗi tạm thời (DNS propagation, timeout CA, API throttling) với exponential backoff và giới hạn số lần.
- Không retry vô hạn khi domain validation sai hoặc thiếu quyền IAM/RAM; phải tạo sự kiện cần xử lý.
- Giữ rõ danh sách deployment target bắt buộc: tránh thành công một phần bị báo SUCCESS.
- Mỗi lần thay đổi certificate cần có fingerprint/serial để phân biệt bản đang chạy.
- Rollback chỉ an toàn nếu certificate trước đó **vẫn còn hạn, chưa bị thu hồi và không bị nghi ngờ lộ private key**.
- Nếu private key bị lộ, không quay về certificate cũ cùng khóa; cần tạo khóa mới, cấp lại và xử lý thu hồi theo hướng dẫn CA.

### 11.4. Sơ đồ phân công trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Chủ sở hữu domain | DNS, quyền quản lý tên miền, xác minh sở hữu |
| Nhóm bảo mật/PKI | CA, key policy, thuật toán, thu hồi, ngoại lệ |
| Nhóm nền tảng/cloud | Certificate Management Service, RAM, ALB/CDN/WAF, automation |
| Nhóm ứng dụng | Endpoint HTTPS, readiness, reload và kiểm thử chức năng |
| Nhóm vận hành/on-call | Alert, incident, rollback, tổng hợp tình trạng các endpoint |

Nếu một chứng chỉ dùng cho nhiều dịch vụ, phải có **một owner phối hợp** để tránh nhóm A cập nhật CDN trong khi nhóm B quên API Gateway hoặc origin.

## 12. Runbook cho sự cố chứng chỉ

### 12.1. Chứng chỉ đã cấp nhưng trình duyệt báo hết hạn

Kiểm tra theo thứ tự:

1. Domain và DNS hiện trỏ đến CDN/WAF/ALB hay IP ECS nào?
2. TLS kết thúc tại điểm nào, có nhiều listener, vùng hoặc edge không?
3. Dùng OpenSSL với SNI để đọc **Not After**, SAN, fingerprint thực tế.
4. So với certificate mới trong Certificate Management Service hoặc cert-manager.
5. Tìm deployment task thất bại, listener chưa update, Nginx chưa reload hoặc Pod chưa nhận Secret.
6. Triển khai lại đến target còn thiếu; xác minh từng đường đi, rồi xử lý cache/đường truyền nếu cần.

**Đừng kết luận chỉ bằng việc console hiển thị certificate “Issued”.** Chỉ client handshake mới xác nhận certificate đang thực sự phục vụ.

### 12.2. Cấp lại thất bại do domain validation

Kiểm tra:

- TXT/CNAME/HTTP challenge có tồn tại và đúng giá trị từ CA hay không.
- DNS NS delegation, propagation, split-horizon DNS, bản ghi proxy/CDN hoặc redirect có ảnh hưởng challenge hay không.
- Certificate authority có được phép cấp theo chính sách CAA của domain hay không.
- Tài khoản/role có quyền cập nhật record hoặc xác nhận thủ công không.
- Tên miền có còn hoạt động, domain ownership và xác minh tổ chức có hợp lệ không.
- CA đang trả lỗi gì; có giới hạn tần suất xin cấp lại hay không.

Không tăng số lần xin cấp liên tục bằng cách tạo nhiều request mới khi chưa sửa nguyên nhân; có thể chạm rate limit của CA.

### 12.3. Sai hostname hoặc thiếu intermediate chain

So sánh hostname truy cập với SAN thực tế, kiểm tra SNI và certificate default listener. Với chain bị thiếu, triển khai fullchain do CA cung cấp cho nơi kết thúc TLS phù hợp; đừng cố gắng sửa bằng cách tắt xác minh TLS của client. Với private CA, cần phân phối root/intermediate tin cậy đến các client được phép.

### 12.4. Chứng chỉ/khóa riêng bị nghi ngờ lộ

Đây là tình huống bảo mật, không chỉ là lỗi hạn:

1. Xác định phạm vi bí mật, môi trường và các endpoint đang dùng cùng key.
2. Tạo key pair mới trong môi trường tin cậy.
3. Xin cấp certificate mới, triển khai trên các điểm TLS cần thiết.
4. Yêu cầu thu hồi certificate bị ảnh hưởng theo quy trình CA; xác nhận chính sách kiểm tra thu hồi của client.
5. Vô hiệu thông tin xác thực và quyền đã bị lộ liên quan (nếu có), kiểm tra audit log.
6. Kiểm chứng tất cả endpoint sau xoay, điều tra nguyên nhân rò rỉ và cải tiến bảo vệ key.

Không công bố nội dung private key trong báo cáo sự cố; dùng fingerprint/certificate serial để tham chiếu.

### 12.5. Một số lỗi ít được chú ý

| Hiện tượng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Chỉ một nhóm client báo lỗi | Trust store/cipher policy khác nhau | Client OS, chain, thuật toán, TLS version |
| Chỉ một region/edge báo certificate cũ | Deployment chưa đồng bộ hết | Fingerprint theo từng entrypoint/vị trí |
| ACK Secret có cert mới nhưng ALB vẫn cũ | Controller chưa reconcile hoặc xung đột ownership | Trạng thái Ingress/ALB controller và certificate binding |
| Nginx dùng file cũ sau deploy | Chưa reload hoặc trỏ symlink/file path sai | Nginx config và certificate trong handshake |
| Tự động gia hạn dừng đột ngột | Hết thuê bao, thất bại thanh toán, thiếu quyền DNS hoặc CA đổi yêu cầu | Trạng thái subscription, hosting, validation |
| Certificate chưa hết hạn nhưng HTTPS lỗi | Sai SAN, chain, SNI, key pair hoặc TLS policy | Kiểm tra toàn bộ TLS handshake |

## 13. Chi phí, quyền truy cập và quản trị

### 13.1. Các khoản chi phí cần theo dõi

Chi phí có thể gồm: thuê bao certificate thương mại, hosting/managed service tùy gói, deployment feature/định mức tác vụ, Private CA, giám sát domain/expiry, KMS/HSM, log và chi phí hạ tầng (ALB/CDN/WAF/SLB). Việc dùng cert-manager với CA hỗ trợ ACME có thể giảm phí chứng chỉ nhưng vẫn phát sinh chi phí vận hành controller, DNS API, ingress và giám sát.

Không dùng giá giả định làm bảng giá Alibaba Cloud. Giá, điều kiện miễn phí, hạn mức, loại chứng chỉ được hỗ trợ và phí deployment có thể khác theo sản phẩm/vùng/thời điểm; đối chiếu console và tài liệu billing hiện hành trước khi chốt dự toán.

### 13.2. Quyền tối thiểu và audit

- Phân tách quyền **đề nghị cấp**, **quản lý DNS**, **truy cập private key**, **triển khai** và **xem log**.
- Ưu tiên RAM roles hoặc workload identity theo khả năng môi trường, hạn chế AccessKey dài hạn.
- Không để private key xuất hiện trong CI logs, biến môi trường ghi ra màn hình hoặc file artifact công khai.
- Ghi nhận mọi thay đổi domain validation, certificate, deployment task, listener và Secret theo quyền cho phép.
- Giới hạn truy cập tài khoản vận hành và có quy trình khôi phục khi người phụ trách nghỉ/đổi quyền.
- Đặt chính sách backup/retention bí mật, rà soát ai đang dùng lại một private key cho nhiều dịch vụ.

Không cần trao quyền quản trị toàn tài khoản Alibaba Cloud cho một job chỉ muốn cập nhật bản ghi DNS challenge hoặc một listener TLS cụ thể.

## 14. Bài thực hành: luân chuyển chứng chỉ cho web/API

### 14.1. Môi trường

Giả sử bạn có môi trường lab được phép trên Alibaba Cloud với:

- Domain thử nghiệm **api.example.com** (thay bằng domain thật do bạn kiểm soát).
- Một endpoint HTTPS qua **ALB hoặc Nginx trên ECS**; có thể dùng **ACK ALB Ingress** nếu muốn tập trung vào Kubernetes.
- Quyền quản lý DNS và Certificate Management Service hoặc cert-manager tương ứng.
- Quyền kiểm tra HTTPS từ máy khách bằng OpenSSL/curl.
- Không đưa private key thật vào Git, bài tập nộp hay ảnh chụp.

### 14.2. Các bước

**Bước 1 — Inventory:** Ghi hostname/SAN, điểm TLS termination, owner, issuer, fingerprint, Not After, subscription expiry và cơ chế deployment hiện tại.

**Bước 2 — Đo baseline:** Từ client, lấy certificate của hostname thật, ghi Not After, issuer, SAN, fingerprint, tình trạng chain và kết quả request HTTPS. Kiểm tra điểm khác nhau nếu có CDN/WAF/ALB nhiều tầng.

**Bước 3 — Thiết kế cấp/gia hạn:** Chọn DV/OV/EV, phương thức xác minh domain và CA. Nếu dùng Certificate Management Service V2.0, kiểm tra hosting và auto-renewal riêng; nếu dùng cert-manager, xác nhận Issuer và solver hoạt động.

**Bước 4 — Cấp certificate mới trong lab:** Hoàn thành xác minh domain; xác nhận certificate mới được cấp, key pair và chain hợp lệ. Không sửa dữ liệu production chỉ để tạo tình huống sắp hết hạn.

**Bước 5 — Triển khai:** Dùng deployment phù hợp với ALB/CDN/WAF/ECS hoặc controller ACK, với phạm vi thay đổi đã xác định. Giữ certificate cũ còn hạn để rollback nếu chính sách cho phép.

**Bước 6 — Xác minh:** Dùng SNI kiểm tra fingerprint mới qua hostname thật, kết nối HTTPS không lỗi, ứng dụng trả dữ liệu đúng và hệ thống log/monitoring không tăng TLS failure.

**Bước 7 — Mô phỏng lỗi an toàn:** Trong môi trường lab, thử một cấu hình thiếu quyền cập nhật DNS hoặc một target deployment không tồn tại, quan sát workflow báo lỗi và phát cảnh báo. Khôi phục cấu hình đúng và kiểm tra lại.

**Bước 8 — Hoàn thiện runbook:** Chốt ngưỡng cảnh báo, người trực, cách sửa validation, cách retry, cách kiểm tra fingerprint và điều kiện rollback.

### 14.3. Bảng nghiệm thu

| Tiêu chí | Bằng chứng yêu cầu |
| --- | --- |
| Kiểm kê | Danh sách đầy đủ hostname, endpoint, owner và ngày Not After |
| Sở hữu domain | Domain validation thành công, không lộ credential DNS |
| Cấp chứng chỉ | Certificate mới có SAN/issuer/chain phù hợp |
| Tự động hóa | Có mô tả trạng thái thuê bao, hosting, issuance và deployment riêng |
| Triển khai | Certificate mới đã gắn đúng listener/ingress/web server |
| Data-plane | OpenSSL/curl từ client trả certificate mới còn hạn |
| Giám sát | Cảnh báo expiry và lỗi renewal/deployment được kiểm thử |
| Bảo mật | Không lưu private key vào repo/log; quyền thực thi được giới hạn |
| Phục hồi | Quy trình rollback hoặc khẩn cấp được mô tả và thử trong lab |

### 14.4. Câu hỏi tự kiểm tra

1. Vì sao thuê bao certificate còn hạn nhưng browser vẫn báo certificate expired?
2. Certificate mới trạng thái Issued, nhưng website vẫn trả certificate cũ: cần kiểm tra tầng nào?
3. Trong hệ thống CDN → WAF → ALB → ECS, có bao nhiêu điểm TLS termination tùy cấu hình và phải giám sát chúng thế nào?
4. Khi dùng cert-manager trên ACK, vì sao không nên có controller khác đồng thời sửa TLS Secret?
5. Vì sao wildcard thường cần DNS-01 trong ACME và vì sao quyền DNS phải hạn chế?
6. Khi private key nghi ngờ bị lộ, có nên rollback về certificate cũ cùng khóa không?

## 15. Checklist đưa vào vận hành

- [ ] Inventory có hostname/SAN, owner, Not After, subscription expiry, issuer, endpoint và fingerprint.
- [ ] Đã kiểm tra điểm TLS termination thực tế trên CDN/WAF/ALB/ECS/ACK/API Gateway.
- [ ] Certificate, private key và full chain hợp lệ; quyền truy cập private key được giới hạn.
- [ ] Đã phân biệt auto-renewal của thuê bao với auto-hosting/cấp mới và deployment tự động.
- [ ] DNS validation hoạt động; tài khoản/role dùng để cập nhật DNS có quyền tối thiểu.
- [ ] Với ACK, có một controller/nguồn sở hữu Secret/listener rõ ràng, tránh reconcile xung đột.
- [ ] Với ECS, có quy trình kiểm tra cấu hình trước reload và rollback chỉ khi cert cũ còn an toàn/hợp lệ.
- [ ] Sau triển khai, đã kiểm tra hostname/SNI, SAN, chain và fingerprint từ client.
- [ ] Có cảnh báo trước hạn, lỗi cấp lại, lỗi deployment và endpoint không được đo.
- [ ] Có lịch rà soát CA policy, giới hạn chứng chỉ, subscription, billing và những thay đổi về sản phẩm.
- [ ] Đã thử quy trình phục hồi khi DNS challenge thất bại hoặc certificate mới chưa được triển khai đồng bộ.
- [ ] Không để private key và token DNS/Alibaba Cloud xuất hiện trong Git, log, ticket hoặc bản nộp bài.

Việc quản lý chứng chỉ đáng tin cậy là quản lý **một chuỗi trạng thái từ domain → CA → certificate → điểm kết thúc TLS → client**. Khi kết hợp Certificate Management Service, quyền RAM, DNS, các sản phẩm edge/load balancer, ECS và ACK với giám sát hạn dùng, nhóm vận hành có thể giảm nguy cơ gián đoạn HTTPS và hạn chế rủi ro từ khóa riêng.

## Tài liệu tham khảo chính thức

- Alibaba Cloud, [SSL Certificate renewal and expiration](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-official-certificate-renewal): phân biệt gia hạn thuê bao và cấp/triển khai chứng chỉ.
- Alibaba Cloud, [Enable certificate hosting](https://www.alibabacloud.com/help/en/ssl-certificate/enable-certificate-hosting): hosting tự động và auto-renewal.
- Alibaba Cloud, [SSL Certificates Service V2.0](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-certificate-management-v2-operation-guide): mua, cấp, xác minh domain và triển khai.
- Alibaba Cloud, [Overview of SSL certificate deployment methods](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-certificate-deployment-scheme-selection): chọn điểm triển khai certificate.
- Alibaba Cloud, [Deploy SSL certificates to cloud services](https://www.alibabacloud.com/help/en/ssl-certificate/deploy-ssl-certificates-to-alibaba-cloud-services): phạm vi các sản phẩm hỗ trợ và tác vụ deployment.
- Alibaba Cloud ACK, [Use cert-manager with ALB Ingress to automate TLS certificates](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-cert-manager-with-alb-ingress-to-automate-tls-certificates): luồng ACME, Secret và ALB Ingress.

> **Lưu ý cập nhật:** Các tài liệu dịch vụ và chính sách CA có thể thay đổi theo phiên bản, vùng và thời gian. Trước khi áp dụng vào tài nguyên thật, kiểm tra ngày cập nhật tài liệu và tính năng trên console của tài khoản đang sử dụng.
