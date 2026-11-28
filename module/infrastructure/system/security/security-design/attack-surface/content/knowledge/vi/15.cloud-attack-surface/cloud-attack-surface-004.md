# Instance metadata service

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích Instance Metadata Service (IMDS) và xác định vai trò của metadata endpoint trong hạ tầng cloud.
- Phân biệt instance metadata, instance identity, user data và credential do workload sử dụng.
- Mô tả các cách triển khai metadata service phổ biến ở AWS, Google Cloud và Microsoft Azure.
- Nhận diện nguy cơ khi metadata endpoint có thể được truy cập từ ứng dụng, container hoặc workload không cần quyền.
- Phân tích cách SSRF, process compromise và cấu hình mạng yếu có thể dẫn tới lộ credential hoặc thông tin hạ tầng.
- Thiết kế IAM least privilege, workload identity và network control để giảm tác động khi metadata bị truy cập trái phép.
- Bảo vệ user data, token, log và các thông tin cấu hình nhạy cảm.
- Kiểm thử khả năng truy cập metadata trong phạm vi được phê duyệt và xây dựng quy trình giám sát, ứng phó sự cố.

## 1. Instance Metadata Service là gì?

**Instance Metadata Service (IMDS)** là giao diện do nền tảng cloud cung cấp để một máy ảo hoặc workload truy vấn thông tin về môi trường đang chạy. Thông tin có thể bao gồm instance ID, vùng triển khai, network interface, địa chỉ IP, image, cấu hình máy, thông tin khởi tạo và danh tính workload.

Một số cloud provider cũng cung cấp credential ngắn hạn qua metadata endpoint cho instance hoặc workload được gán identity. Ứng dụng có thể sử dụng credential này để gọi dịch vụ cloud mà không cần nhúng access key dài hạn vào source code hoặc image.

IMDS thường được truy cập qua địa chỉ link-local hoặc hostname nội bộ chỉ có ý nghĩa trong môi trường cloud. Vì vậy, endpoint này có thể không xuất hiện như một dịch vụ Internet công khai nhưng vẫn nằm trong network attack surface của instance, container và ứng dụng chạy trên đó.

Metadata endpoint cần được xem như một ranh giới bảo mật. Nếu một ứng dụng có lỗ hổng SSRF hoặc một process bị xâm nhập có thể truy cập IMDS, attacker có thể đọc thông tin cấu hình hoặc credential mà workload được phép lấy. Tác động tiếp theo phụ thuộc quyền của identity đó.

### 1.1. IMDS cung cấp những loại dữ liệu nào?

Thông tin thường được chia thành các nhóm:

- **Instance metadata:** ID, loại máy, vùng/zone, region, network interface và thông tin cấu hình.
- **Instance identity:** bằng chứng hoặc thuộc tính xác định instance/workload trong cloud.
- **User data / startup data:** dữ liệu do người triển khai cung cấp để khởi tạo instance hoặc cấu hình ứng dụng.
- **Workload credential:** token hoặc credential tạm thời gắn với instance role, managed identity hoặc service account.
- **Platform metadata:** thông tin do provider quản lý để hỗ trợ agent và ứng dụng.

Không phải mọi provider hoặc loại workload đều cung cấp cùng dữ liệu. Đường dẫn, header, phiên bản API và cơ chế xác thực khác nhau theo nền tảng.

### 1.2. Vì sao IMDS thuộc attack surface?

IMDS có thể làm lộ:

- Topology, network interface, private IP và thông tin định vị tài nguyên.
- Tên role, service account hoặc identity gắn với workload.
- Credential tạm thời để gọi API cloud.
- User data có thể chứa cấu hình nhạy cảm nếu thiết kế sai.
- Thông tin phục vụ fingerprinting và lựa chọn đường tấn công tiếp theo.

Một credential tạm thời vẫn là credential có giá trị. Nếu được cấp quyền rộng, thời hạn còn lại đủ dài hoặc có thể refresh liên tục khi attacker duy trì quyền truy cập, nó có thể tạo ra đường di chuyển từ một ứng dụng sang tài nguyên cloud khác.

## 2. Metadata, user data và workload identity

Ba khái niệm này thường được dùng cùng nhau nhưng có ý nghĩa khác nhau.

| Khái niệm | Mục đích | Ví dụ | Rủi ro cần quản lý |
|---|---|---|---|
| Instance metadata | Mô tả môi trường instance | ID, region, network interface | Lộ topology và thông tin hạ tầng |
| User data | Truyền dữ liệu khởi tạo do operator cung cấp | Startup script, bootstrap config | Secret hoặc lệnh nhạy cảm bị lộ |
| Workload identity | Xác định workload khi gọi dịch vụ cloud | Instance role, managed identity, service account | Credential bị sử dụng vượt quyền |

### 2.1. Instance metadata không phải secret store

Một số trường metadata có thể không nhạy cảm khi đứng riêng, nhưng khi kết hợp có thể tiết lộ topology hoặc hỗ trợ attacker xác định mục tiêu. Metadata endpoint không nên được dùng để lưu password, API key hoặc secret tùy ý.

Nếu cần secret, dùng secret manager với identity và policy phù hợp. Không coi metadata service là nơi lưu trữ bí mật chung.

### 2.2. User data không nên chứa secret

User data thường được dùng để truyền cấu hình khởi tạo. Nội dung có thể được lưu, truy xuất hoặc xuất hiện trong log và công cụ quản trị tùy nền tảng. Không đặt private key, password, access token hoặc credential dài hạn trong startup script.

Dùng secret manager hoặc cơ chế bootstrap an toàn để lấy secret khi workload cần. Giới hạn ai có thể đọc user data và rà soát các image/template cũ.

### 2.3. Workload identity thay cho static credential

Thay vì đặt access key dài hạn trong file cấu hình, workload có thể nhận credential ngắn hạn thông qua identity gắn với instance hoặc service account. Điều này giảm nguy cơ rò rỉ secret dài hạn, nhưng endpoint cấp credential vẫn cần được bảo vệ và quyền của identity cần tối thiểu.

## 3. Địa chỉ và cách hoạt động của metadata endpoint

Metadata service thường được cung cấp qua địa chỉ link-local hoặc hostname nội bộ. Địa chỉ và giao thức phụ thuộc provider.

| Provider | Endpoint/đặc điểm phổ biến | Cơ chế bảo vệ đáng chú ý |
|---|---|---|
| AWS EC2 | IPv4 link-local `169.254.169.254`; IPv6 `fd00:ec2::254` khi được bật và hỗ trợ | IMDSv2 session token, metadata options, hop limit |
| Google Cloud | `metadata.google.internal` và địa chỉ link-local `169.254.169.254` | Header `Metadata-Flavor: Google`, service account scope và IAM |
| Microsoft Azure | `169.254.169.254` với path và API version của IMDS | Header `Metadata: true`, managed identity và API version |
| Nền tảng khác | Có thể dùng endpoint hoặc agent riêng | Xác minh tài liệu và cấu hình provider cụ thể |

Không giả định mọi cloud provider dùng cùng endpoint, header hoặc cơ chế token. Cần xác định provider, loại compute service, phiên bản API và cấu hình thực tế trước khi thiết kế policy.

### 3.1. Link-local address

Địa chỉ link-local được dùng trong phạm vi mạng cục bộ của host hoặc môi trường mạng. Nó không được định tuyến như địa chỉ Internet thông thường, nhưng process trên instance có thể truy cập được nếu route và policy cho phép.

Vì thế, firewall perimeter không nhất thiết chặn được truy cập IMDS từ chính instance. Cần kiểm soát tại host, network namespace, container runtime, proxy và ứng dụng.

### 3.2. Metadata hostname

Một số provider công bố hostname nội bộ trỏ tới metadata service. Việc phân giải DNS có thể phụ thuộc resolver và môi trường. Không nên chỉ chặn một hostname mà bỏ qua địa chỉ link-local tương ứng hoặc đường IPv6 nếu provider hỗ trợ.

### 3.3. Không suy đoán từ địa chỉ

Một địa chỉ link-local có thể được dùng bởi nhiều dịch vụ hạ tầng. Cần xác minh endpoint theo provider và loại workload. Không áp dụng quy tắc chặn hoặc allowlist một cách máy móc khiến dịch vụ hệ thống khác bị ảnh hưởng.

## 4. AWS EC2 Instance Metadata Service

AWS EC2 cung cấp IMDS để instance lấy metadata và credential của instance profile khi được gán IAM role.

### 4.1. IMDSv1 và IMDSv2

- **IMDSv1** dùng request trực tiếp tới metadata endpoint mà không yêu cầu session token.
- **IMDSv2** dùng session-oriented request: client trước hết yêu cầu một token bằng phương thức PUT, sau đó gửi token trong header khi đọc metadata.

IMDSv2 bổ sung một rào cản hữu ích trước một số kiểu SSRF và request forgery đơn giản vì attacker cần khả năng tạo request theo đúng phương thức và header. Tuy nhiên, IMDSv2 không phải biện pháp duy nhất. Nếu ứng dụng SSRF cho phép attacker điều khiển method và header hoặc có khả năng proxy request đủ linh hoạt, token requirement có thể không ngăn được mọi trường hợp.

### 4.2. Metadata options

Khi cấu hình EC2, cần quản lý các tùy chọn metadata như:

- Endpoint có được bật hay không.
- Có yêu cầu IMDSv2 token hay không.
- Hop limit cho response token.
- Hỗ trợ IPv6 nếu cần.
- Cấu hình mặc định ở cấp account, launch template và instance.

Ưu tiên yêu cầu IMDSv2 và tắt IMDSv1 nếu workload tương thích. Kiểm tra drift giữa account default, launch template và instance đang chạy.

### 4.3. Instance profile và IAM role

Credential lấy từ IMDS có thể đại diện cho IAM role gắn với instance. Quyền của role quyết định tài nguyên cloud mà credential có thể truy cập.

Không gán role quản trị rộng cho instance chỉ vì ứng dụng cần đọc một bucket hoặc ghi log. Tách role theo workload, environment và nhiệm vụ; giới hạn resource/action và điều kiện truy cập.

### 4.4. Hop limit và container

Hop limit ảnh hưởng số network hop mà response IMDS có thể đi qua. Giá trị thấp có thể giảm khả năng một số container nhận response qua network namespace, nhưng cần kiểm thử theo kiến trúc CNI/container thực tế. Không coi hop limit là biện pháp đầy đủ để ngăn mọi container truy cập metadata.

Với container cần cloud identity riêng, ưu tiên cơ chế identity dành cho workload thay vì cấp quyền truy cập instance role chung.

## 5. Google Cloud metadata server

Google Cloud cung cấp metadata server cho VM và workload được hỗ trợ. Metadata server có thể trả thông tin instance, project và credential của service account gắn với workload.

### 5.1. Request header

Các request tới metadata server thường cần header:

~~~http
Metadata-Flavor: Google
~~~

Header này giúp phân biệt request có chủ đích tới metadata server và giảm một số kiểu truy cập vô tình. Nó không thay thế IAM, workload isolation hoặc kiểm soát SSRF. Nếu một SSRF primitive cho phép gửi header tùy ý, attacker có thể thử đáp ứng yêu cầu header.

### 5.2. Service account credential

VM có thể sử dụng service account được gắn với instance để lấy access token. Scope và IAM role cùng ảnh hưởng khả năng truy cập dịch vụ. Scope không nên được xem là thay thế IAM policy; cần cấu hình cả hai theo yêu cầu nền tảng.

### 5.3. Workload identity cho Kubernetes

Với workload trên Google Kubernetes Engine, Workload Identity Federation for GKE giúp liên kết Kubernetes service account với Google Cloud identity theo policy, giảm nhu cầu dùng credential của node cho mọi pod.

Mỗi workload cần identity riêng và chỉ được impersonate service account phù hợp. Không gán quyền cloud rộng cho node service account nếu pod không cần quyền đó.

## 6. Microsoft Azure Instance Metadata Service

Azure IMDS cung cấp thông tin về VM và hỗ trợ lấy token cho Managed Identity khi được cấu hình.

### 6.1. Header và API version

Request tới Azure IMDS thường cần header:

~~~http
Metadata: true
~~~

Endpoint sử dụng API version trong query theo hợp đồng của provider. Ứng dụng cần dùng version được hỗ trợ và xử lý response/error theo tài liệu tương ứng. Không gửi request tới endpoint metadata tùy ý do người dùng cung cấp.

### 6.2. Managed identity

Managed Identity cho phép workload nhận token để gọi Azure resource mà không cần lưu client secret trong ứng dụng. Có thể có system-assigned hoặc user-assigned identity.

- Gắn identity theo nhu cầu của workload.
- Chỉ cấp role cần thiết trên resource cụ thể.
- Nếu có nhiều user-assigned identity, chọn identity theo cấu hình server-side đã kiểm soát.
- Thu hồi role assignment và identity khi workload không còn cần.
- Theo dõi token acquisition bất thường.

### 6.3. Container và Azure workload identity

Đối với Kubernetes, Azure Workload Identity có thể liên kết Kubernetes service account với Microsoft Entra identity thông qua federation. Đây là cách tách identity của pod khỏi identity chung của node khi kiến trúc hỗ trợ.

Không giả định mọi pod cần truy cập Azure IMDS. Xác định rõ pod nào dùng managed identity và chặn đường truy cập không cần thiết theo khả năng của nền tảng.

## 7. Credential exposure và blast radius

Nếu IMDS trả credential cho workload, việc truy cập trái phép có thể chuyển thành truy cập API cloud.

### 7.1. Đường tấn công điển hình

~~~text
Untrusted request
       |
       v
Application endpoint
       |
       | SSRF / unsafe proxy / compromised process
       v
Instance metadata endpoint
       |
       v
Temporary workload credential
       |
       v
Cloud API using workload identity
       |
       v
Resources allowed by IAM policy
~~~

Đây là mô hình rủi ro ở mức khái niệm. Khả năng khai thác phụ thuộc cách ứng dụng tạo request, metadata protection, network isolation và IAM.

### 7.2. Quyền của credential quyết định tác động

Credential chỉ có thể thực hiện hành động mà identity được cấp phép, trừ khi còn có lỗi hoặc misconfiguration khác. Vì vậy, least privilege là lớp giảm thiểu quan trọng ngay cả khi metadata endpoint bị truy cập.

Đánh giá:

- Action được phép.
- Resource ARN/ID và phạm vi.
- Điều kiện theo tag, network, account hoặc principal.
- Khả năng assume role hoặc impersonate identity khác.
- Quyền đọc secret, snapshot, object storage hoặc control plane.
- Khả năng sửa security group, firewall, policy hoặc compute resource.

### 7.3. Credential tạm thời vẫn cần bảo vệ

Credential ngắn hạn giúp giảm thời gian sử dụng nếu bị lộ, nhưng không loại bỏ rủi ro. Attacker có thể sử dụng ngay trong thời hạn còn hiệu lực hoặc duy trì foothold để tiếp tục lấy credential mới.

Không đưa token vào URL, log, error response, telemetry hoặc file tạm không được bảo vệ.

## 8. SSRF và truy cập metadata

Server-Side Request Forgery (SSRF) xảy ra khi server gửi request tới destination do attacker tác động. Nếu server có thể truy cập metadata endpoint, SSRF có thể trở thành đường lấy thông tin instance hoặc credential.

### 8.1. Những chức năng có thể tạo SSRF

- URL preview hoặc link unfurl.
- Import dữ liệu từ URL.
- Webhook tester hoặc callback validator.
- PDF/image renderer tải remote resource.
- Proxy hoặc fetch endpoint.
- Tích hợp avatar, feed hoặc document converter.
- Plugin có quyền gọi HTTP.

### 8.2. Kiểm soát ở ứng dụng

- Không nhận URL tùy ý nếu chức năng có thể dùng destination key hoặc provider allowlist.
- Parse URL bằng thư viện chuẩn.
- Chỉ cho phép scheme và host cần thiết.
- Resolve DNS và kiểm tra địa chỉ đích theo policy.
- Chặn link-local, loopback, private và reserved address khi không có use case.
- Kiểm tra lại sau redirect; giới hạn redirect count.
- Xử lý cả IPv4, IPv6 và dạng địa chỉ canonical.
- Không chuyển tiếp credential, cookie hoặc Authorization header tới destination ngoài.
- Giới hạn timeout, response size và concurrency.

### 8.3. Kiểm soát ở network và runtime

- Chặn egress từ workload tới metadata endpoint nếu workload không cần.
- Dùng host firewall, network namespace hoặc CNI policy phù hợp.
- Bảo vệ proxy và service fetcher khỏi bypass network control.
- Tách workload cần metadata khỏi workload không cần.
- Không dựa duy nhất vào WAF hoặc regex chặn chuỗi IP.
- Kiểm thử đường truy cập trực tiếp và qua proxy.

### 8.4. IMDSv2 và header requirement không thay thế SSRF fix

Yêu cầu token hoặc header đặc biệt có thể giảm một số request giả mạo đơn giản. Nếu ứng dụng cho phép attacker kiểm soát method, header, URL và redirect, rào cản này có thể không đủ. Sửa gốc SSRF và giới hạn quyền IAM vẫn là kiểm soát chính.

## 9. Container, Kubernetes và metadata isolation

Container thường chia sẻ kernel và network path với node theo cấu hình nền tảng. Nếu container có thể truy cập IMDS của node, nó có thể nhận credential gắn với node hoặc instance.

### 9.1. Rủi ro node credential inheritance

Nếu nhiều pod dùng chung node role hoặc instance identity, một pod bị xâm nhập có thể có quyền rộng hơn chức năng của nó. Đây là vấn đề phân tách identity và blast radius.

### 9.2. Nguyên tắc cô lập

- Dùng workload identity riêng cho pod hoặc service khi provider hỗ trợ.
- Hạn chế quyền node role; chỉ cấp quyền nền tảng cần thiết.
- Chặn pod không cần identity truy cập metadata endpoint.
- Kiểm soát hostNetwork, privileged container và host namespace.
- Dùng network policy hoặc host-level enforcement phù hợp.
- Kiểm tra CNI và đường đi thực tế của packet.
- Theo dõi pod mới, service account mới và identity binding.
- Không để debug container hoặc sidecar mở đường truy cập ngoài policy.

### 9.3. Kubernetes trên AWS

Với EKS, cân nhắc IAM Roles for Service Accounts (IRSA) hoặc EKS Pod Identity để cấp quyền riêng cho workload. Hạn chế quyền instance profile của node và cấu hình IMDS để pod không cần thiết không nhận credential node. Hop limit có thể là một phần của thiết kế nhưng cần kiểm thử cùng CNI và mode triển khai.

### 9.4. Kubernetes trên Google Cloud và Azure

GKE Workload Identity Federation và Azure Workload Identity cho phép gắn identity cloud với Kubernetes service account theo federation. Cần kiểm tra trust condition, namespace, service account, audience và quyền impersonation. Không cho phép mọi service account trong cluster dùng chung identity cloud có quyền rộng.

## 10. Network controls và metadata access policy

Metadata endpoint thường được truy cập từ host hoặc workload qua network path nội bộ. Kiểm soát phải được thiết kế theo nơi thực thi thực tế.

### 10.1. Host-level control

Host firewall hoặc cơ chế network filtering có thể giới hạn process/user nào được phép truy cập metadata. Policy cần phù hợp với agent hệ thống và provider integration đang cần metadata.

Tránh rule chung làm gián đoạn cloud agent, monitoring hoặc credential provider hợp lệ. Kiểm thử trên image và loại instance cụ thể trước khi rollout.

### 10.2. Container-level control

Cần xác định policy được áp dụng ở node, pod, network namespace hay eBPF/CNI. Network policy Kubernetes chuẩn không phải lúc nào cũng kiểm soát được mọi link-local path hoặc traffic host-level theo cùng cách; xác minh hành vi của CNI và nền tảng.

### 10.3. Proxy và NO_PROXY

Một số ứng dụng dùng HTTP proxy cho outbound traffic và cấu hình `NO_PROXY` để bypass proxy cho địa chỉ nội bộ. Nếu metadata address nằm trong bypass list, request có thể đi thẳng tới endpoint. Ngược lại, proxy có thể được cấu hình cho phép truy cập metadata.

Review proxy environment, transparent proxy, service mesh egress và route để biết request metadata đi theo đường nào.

### 10.4. IPv4 và IPv6

Nếu provider hỗ trợ metadata qua IPv6, kiểm soát chỉ chặn IPv4 là chưa đủ. Kiểm kê cả route, firewall và policy cho mọi protocol/address family được bật. Không giả định địa chỉ IPv6 của provider nếu chưa xác minh cấu hình.

## 11. IAM least privilege và workload identity

Ngay cả khi metadata endpoint bị truy cập, quyền của credential cần giới hạn tác động.

### 11.1. Tách role theo workload

Không dùng một instance role chung cho nhiều ứng dụng không liên quan. Tách identity theo service, môi trường và nhiệm vụ. Workload chỉ nhận quyền tới tài nguyên cần thiết.

### 11.2. Least privilege

- Giới hạn action cụ thể thay vì wildcard.
- Giới hạn resource cụ thể.
- Dùng condition theo principal, tag, account hoặc network khi phù hợp.
- Không cấp quyền quản trị chỉ để giải quyết một thao tác đọc/ghi nhỏ.
- Hạn chế assume-role/impersonation chain.
- Review policy định kỳ và khi service thay đổi.

### 11.3. Credential lifetime và rotation

Dùng credential ngắn hạn và cơ chế rotation do provider quản lý. Monitor token acquisition và các lần refresh bất thường. Không tự lưu bản sao credential lâu dài trong cache hoặc file.

### 11.4. Identity federation

Khi workload chạy ngoài VM hoặc trong Kubernetes, dùng federation/workload identity thay cho static key nếu có thể. Ràng buộc trust bằng subject, namespace, service account, audience và environment. Không tạo trust condition quá rộng.

## 12. User data, startup script và bootstrap

User data thường hỗ trợ khởi tạo instance bằng script hoặc cấu hình. Đây là dữ liệu có thể ảnh hưởng tới hành vi lúc boot và có thể được truy cập bởi các thành phần có quyền phù hợp.

### 12.1. Không lưu secret trong user data

Không đặt password, API key, private key, token hoặc secret dài hạn trong user data. Startup script có thể xuất hiện trong log, image pipeline, snapshot hoặc công cụ quản trị tùy môi trường.

Dùng secret manager với identity tối thiểu để lấy secret lúc runtime; hạn chế output của script và xóa dữ liệu tạm khi không còn cần.

### 12.2. Bảo vệ bootstrap

- Xác minh nguồn của startup configuration.
- Review thay đổi launch template/image.
- Hạn chế quyền sửa user data và instance metadata options.
- Ghi audit cho bootstrap config.
- Tránh chạy script tải và thực thi nội dung không xác minh.
- Pin artifact và xác minh checksum/signature theo pipeline.
- Tách bootstrap identity khỏi identity runtime nếu cần.

### 12.3. Metadata options drift

Một instance có thể được tạo từ launch template cũ hoặc cấu hình override. Kiểm tra metadata endpoint, token requirement và hop limit thực tế ở instance đang chạy, không chỉ cấu hình mặc định.

## 13. Monitoring và audit

### 13.1. Sự kiện cần theo dõi

- Thay đổi metadata options hoặc endpoint configuration.
- Thay đổi instance profile, role, service account hoặc managed identity.
- Credential issuance hoặc token acquisition bất thường.
- Thay đổi IAM policy, role binding hoặc federation trust.
- Truy cập metadata từ workload không nằm trong baseline.
- Host firewall, network policy hoặc egress rule thay đổi.
- Pod privileged, hostNetwork hoặc service account mới.
- Startup script/user data thay đổi.
- SSRF finding hoặc outbound request tới link-local destination.

Không phải provider nào cũng cung cấp log cho từng request IMDS. Có thể cần kết hợp audit control plane, host telemetry, eBPF/network flow và application logs.

### 13.2. Dấu hiệu cần cảnh báo

- Workload không cần cloud API nhưng bắt đầu lấy credential.
- Một role được dùng từ workload hoặc vùng mạng bất thường.
- Số lần token acquisition tăng đột biến.
- Instance role có quyền mới hoặc quyền wildcard.
- Metadata options chuyển về chế độ yếu hơn.
- Container truy cập link-local metadata ngoài policy.
- User data chứa chuỗi có dạng secret hoặc lệnh tải thực thi.
- SSRF endpoint có request tới link-local/reserved address.

### 13.3. Không log credential

Không ghi token response, access key, session token, secret hoặc toàn bộ metadata payload vào log. Khi cần tương quan, ghi identity, resource, thời điểm, request ID và quyết định policy theo cách không làm lộ credential.

## 14. Kiểm thử IMDS có phạm vi

Kiểm thử cần xác định cloud account/project/subscription, instance hoặc cluster, workload, role, môi trường và người phê duyệt. Dùng workload thử nghiệm và identity có quyền tối thiểu; không trích xuất hoặc lưu credential production để chứng minh rủi ro.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Inventory | Liệt kê instance/workload có metadata endpoint | Có owner và nhu cầu truy cập rõ |
| Endpoint configuration | IMDS bật/tắt và token requirement | Phù hợp baseline của provider |
| AWS protocol | Instance có yêu cầu IMDSv2 không | IMDSv1 bị vô hiệu nếu workload tương thích |
| GCP request | Metadata access yêu cầu header phù hợp | Chỉ workload dự kiến truy cập |
| Azure request | Metadata access dùng header và API version hợp lệ | Chỉ workload dự kiến truy cập |
| IAM | Role/service account có quyền vượt nhu cầu | Quyền được giảm theo least privilege |
| SSRF | Endpoint fetch URL thử truy cập link-local | Request bị chặn theo policy |
| Redirect | URL ngoài chuyển hướng tới metadata address | Redirect bị kiểm tra lại và chặn |
| Container isolation | Pod không cần identity thử truy cập metadata | Không nhận credential node |
| Workload identity | Pod/service dùng identity riêng | Không kế thừa role chung ngoài ý muốn |
| Network | IPv4/IPv6, proxy và direct route | Không có đường bypass policy |
| User data | Startup data có secret hoặc credential | Secret được chuyển sang secret manager |
| Monitoring | Thay đổi role, metadata option và access bất thường | Có audit/alert phù hợp |
| Logging | Metadata response chứa token | Không ghi raw credential |
| Incident response | Identity bị nghi ngờ lộ | Có quy trình revoke/rotate và điều tra |

### 14.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm loại instance, node pool hoặc container runtime.
- Bật/tắt IMDS hoặc thay metadata protocol.
- Thay IMDSv2 requirement, hop limit hoặc IPv6.
- Thay instance profile, managed identity hoặc service account.
- Thay IAM policy hoặc federation trust.
- Thêm SSRF-capable feature, URL fetcher hoặc document renderer.
- Thay CNI, host firewall, proxy hoặc egress policy.
- Thay startup script, launch template hoặc machine image.

Mỗi phát hiện cần gắn với instance/workload, provider, identity, endpoint, policy, bằng chứng và kết quả xác minh lại.

## 15. Ví dụ: bảo vệ workload xử lý ảnh trên VM và Kubernetes

Một nền tảng nhận ảnh người dùng và tạo thumbnail. Dịch vụ chạy trên VM hoặc Kubernetes và cần ghi kết quả vào object storage.

### 15.1. Thiết kế có rủi ro

- VM dùng role có quyền quản trị toàn account.
- Image processor có chức năng tải URL để lấy ảnh từ bên ngoài.
- Container được phép truy cập metadata endpoint của node.
- User data chứa credential dài hạn.
- Process ghi debug log toàn bộ response metadata.
- Không có alert khi role hoặc metadata option thay đổi.

Nếu image processor bị khai thác qua SSRF hoặc parser vulnerability, attacker có thể tìm cách truy cập metadata và sử dụng credential của workload.

### 15.2. Thiết kế an toàn hơn

- Tách role/identity cho image processor, chỉ cho phép ghi vào bucket/prefix cần thiết.
- Dùng workload identity riêng cho pod nếu nền tảng hỗ trợ.
- Chặn metadata access với workload không cần; giới hạn node role.
- Bắt buộc metadata protocol an toàn theo provider.
- URL fetcher dùng allowlist và chặn link-local/private destination.
- Parser chạy trong sandbox, không có egress ngoài yêu cầu.
- User data chỉ chứa bootstrap config không có secret.
- Log identity và kết quả xử lý, không log token.
- Monitor IAM change, metadata option và request tới link-local.

### 15.3. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Cloud configuration | Metadata option và instance identity baseline |
| Network | Link-local/egress control, IPv4/IPv6 và proxy policy |
| Workload | Service account riêng, container isolation |
| IAM | Role tối thiểu, resource scope và credential ngắn hạn |
| Application | SSRF prevention và URL allowlist |
| File processing | Parser sandbox và resource limits |
| Secrets | Secret manager, không dùng user data làm secret store |
| Operations | Audit, alert, credential rotation và incident response |

## 16. Sai lầm thường gặp

- **Coi metadata là dữ liệu vô hại:** credential và topology có thể nằm cùng interface.
- **Đặt secret trong user data:** startup configuration có thể bị đọc hoặc lưu ở nhiều nơi.
- **Bật IMDSv2 rồi bỏ qua SSRF:** request linh hoạt vẫn có thể đáp ứng method/header trong một số tình huống.
- **Dùng instance role quá rộng:** một workload bị xâm nhập có thể tác động nhiều tài nguyên.
- **Cho mọi pod dùng node identity:** làm mất phân tách quyền giữa workload.
- **Chỉ chặn IPv4:** bỏ sót endpoint IPv6 nếu provider hỗ trợ.
- **Chỉ chặn hostname:** request có thể dùng địa chỉ link-local trực tiếp.
- **Chỉ dựa vào network perimeter:** metadata có thể truy cập từ host/container path nội bộ.
- **Tin CNI network policy luôn chặn link-local:** hành vi phụ thuộc CNI và host networking.
- **Không kiểm tra redirect trong URL fetcher:** destination có thể đổi sau lần kiểm tra đầu.
- **Log token metadata:** tạo thêm bản sao credential trong hệ thống quan sát.
- **Không kiểm tra cấu hình instance thực tế:** launch template và instance override có thể khác.
- **Coi credential ngắn hạn là không cần bảo vệ:** attacker vẫn có thể dùng trong thời gian hiệu lực.
- **Không có quy trình revoke/rotate:** sự cố metadata exposure có thể kéo dài.
- **Không phân biệt instance identity với user identity:** workload authentication không chứng minh quyền người dùng cuối.

## 17. Checklist rà soát Instance metadata service

- [ ] Tất cả instance, node, container và workload có thể truy cập metadata được kiểm kê.
- [ ] Provider, endpoint, protocol và API version được xác định chính xác.
- [ ] Metadata chỉ được bật cho workload có nhu cầu.
- [ ] User data không chứa password, token, private key hoặc secret dài hạn.
- [ ] Workload identity được tách theo service, tenant và môi trường.
- [ ] Instance role/node role có quyền tối thiểu và resource scope rõ.
- [ ] AWS IMDSv2 được yêu cầu khi workload tương thích; IMDSv1 được tắt theo baseline.
- [ ] GCP metadata access và service account IAM/scope được cấu hình đúng.
- [ ] Azure IMDS/Managed Identity dùng header, API version và role assignment phù hợp.
- [ ] Container/pod không cần identity bị chặn khỏi metadata endpoint.
- [ ] Kubernetes workload identity được ưu tiên thay cho node credential dùng chung.
- [ ] Host firewall, CNI, network namespace và egress policy được kiểm thử.
- [ ] Cả IPv4 và IPv6 metadata path được xem xét.
- [ ] SSRF controls chặn link-local/private/reserved destination và kiểm tra redirect.
- [ ] Proxy, NO_PROXY và direct route không tạo đường bypass ngoài policy.
- [ ] Metadata option, role assignment và bootstrap config có audit.
- [ ] Credential ngắn hạn không bị ghi vào log, URL, file hoặc telemetry.
- [ ] Có alert cho metadata access bất thường, role change và token acquisition spike.
- [ ] Có quy trình revoke/rotate credential và điều tra workload bị xâm nhập.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Instance Metadata Service là giao diện hạ tầng cloud hữu ích nhưng nhạy cảm vì có thể cung cấp thông tin instance và credential của workload. Nếu ứng dụng, container hoặc process không cần thiết truy cập được endpoint, lỗi SSRF hoặc compromise cục bộ có thể trở thành đường lấy identity cloud. Bảo vệ IMDS cần cấu hình protocol phù hợp theo provider, workload identity riêng, IAM least privilege, cô lập metadata access, kiểm soát SSRF và bảo vệ user data. Khi endpoint, role, network path và credential lifecycle được kiểm kê, giám sát và kiểm thử, tổ chức có thể giảm nguy cơ biến một lỗi ứng dụng thành truy cập trái phép vào tài nguyên cloud.

