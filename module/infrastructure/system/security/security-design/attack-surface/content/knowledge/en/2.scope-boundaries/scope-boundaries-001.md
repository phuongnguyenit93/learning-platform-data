# System boundary

Khi đánh giá bảo mật một ứng dụng, câu hỏi đầu tiên không chỉ là ứng dụng có lỗ hổng nào. Cần xác định chính xác hệ thống nào đang được xem xét, thành phần nào thuộc hệ thống, dữ liệu đi qua đâu, ai có thể tương tác và trách nhiệm bảo vệ nằm ở đâu. Nếu phạm vi không rõ, nhóm bảo mật có thể bỏ sót API, tài khoản quản trị, dịch vụ cloud, nhà cung cấp hoặc luồng dữ liệu quan trọng.

**System boundary (ranh giới hệ thống)** là phạm vi xác định những thành phần, tài sản, chức năng, dữ liệu, danh tính và hoạt động được xem là một phần của hệ thống đang được thiết kế hoặc đánh giá. Ranh giới cũng xác định những thực thể bên ngoài có tương tác với hệ thống và các điểm mà dữ liệu, quyền hoặc trách nhiệm đi qua.

Trong security design và attack surface management, system boundary là nền tảng để lập inventory, vẽ luồng dữ liệu, xác định trust boundary, phân công owner, xác định phạm vi kiểm thử và đánh giá rủi ro. Ranh giới cần phản ánh kiến trúc và cách vận hành thực tế, không chỉ sơ đồ triển khai hoặc danh sách máy chủ.

## 1. Vì sao cần xác định system boundary?

Một hệ thống hiện đại thường gồm ứng dụng web, API, mobile client, database, object storage, cloud account, identity provider, CI/CD pipeline, monitoring, dịch vụ bên thứ ba và người vận hành. Các thành phần có thể nằm ở nhiều mạng, tài khoản cloud hoặc tổ chức khác nhau nhưng cùng tham gia vào một chức năng nghiệp vụ.

Nếu chỉ xem một máy chủ hoặc một repository là toàn bộ hệ thống, có thể bỏ sót:

- API gateway và endpoint phụ.
- Dịch vụ xác thực, federation và quản lý session.
- Tài khoản cloud, control plane và workload identity.
- Database, cache, queue, object storage và bản sao lưu.
- Công cụ quản trị, giám sát và hỗ trợ vận hành.
- Pipeline build, artifact registry và hệ thống phát hành.
- Nhà cung cấp SaaS hoặc đối tác nhận dữ liệu.
- Luồng dữ liệu giữa tenant hoặc giữa môi trường.

Xác định ranh giới giúp trả lời các câu hỏi thiết yếu:

1. Hệ thống nào đang được bảo vệ và mục tiêu nghiệp vụ là gì?
2. Tài sản, dữ liệu và thành phần nào nằm trong phạm vi?
3. Thành phần nào nằm ngoài phạm vi nhưng có thể ảnh hưởng đến an toàn?
4. Những ai và hệ thống nào có thể gửi dữ liệu hoặc lệnh vào?
5. Dữ liệu và quyền đi qua những ranh giới nào?
6. Ai sở hữu, vận hành và chịu trách nhiệm cho từng phần?
7. Thay đổi nào có thể mở rộng hoặc làm dịch chuyển ranh giới?

## 2. Các khái niệm cần phân biệt

System boundary có liên quan tới trust boundary, network boundary, deployment boundary và scope của một cuộc đánh giá. Chúng có thể trùng nhau một phần nhưng không đồng nghĩa.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| System boundary | Phạm vi toàn bộ hệ thống đang được xem xét | Nền tảng đặt hàng gồm web, API, database và dịch vụ giao hàng |
| Trust boundary | Điểm mà dữ liệu, danh tính hoặc quyền đi từ miền tin cậy này sang miền khác | API nhận token từ identity provider |
| Network boundary | Ranh giới phân đoạn mạng hoặc vùng kết nối | Public subnet, private subnet và mạng đối tác |
| Deployment boundary | Phạm vi triển khai và quản trị của một môi trường | Một cloud account hoặc Kubernetes cluster |
| Data boundary | Phạm vi lưu trữ, xử lý và chia sẻ một tập dữ liệu | Dữ liệu khách hàng trong một tenant |
| Administrative boundary | Ranh giới quyền quản trị và trách nhiệm vận hành | Nhóm platform quản lý cloud account; nhóm sản phẩm quản lý API |
| Assessment scope | Phần được phép kiểm thử hoặc đánh giá trong một hoạt động cụ thể | Một tập hostname và API đã được phê duyệt |

Một hệ thống có thể có nhiều trust boundary bên trong. Ví dụ, web frontend và API backend cùng thuộc một sản phẩm nhưng vẫn là hai miền có quyền và mức tin cậy khác nhau. Ngược lại, một dịch vụ bên ngoài có thể nằm ngoài system boundary nhưng lại là phụ thuộc có ảnh hưởng lớn tới an toàn của hệ thống.

### 2.1. System boundary không chỉ là chu vi mạng

Ranh giới hệ thống không dừng ở firewall hoặc VPC. Danh tính, quyền quản trị, dữ liệu, pipeline và nhà cung cấp có thể tạo ra đường truy cập vượt qua ranh giới mạng.

Ví dụ, một CI runner nằm ngoài production VPC nhưng có quyền triển khai workload vào cluster. Dù không nằm trong subnet production, runner vẫn thuộc chuỗi tin cậy có thể thay đổi hệ thống production và cần được đưa vào phân tích.

### 2.2. In-scope, out-of-scope và dependency

- **In-scope:** thành phần hoặc hoạt động được đưa trực tiếp vào phạm vi thiết kế, kiểm soát hoặc đánh giá.
- **Out-of-scope:** thành phần không được đánh giá trực tiếp trong hoạt động hiện tại.
- **Dependency:** thành phần bên ngoài mà hệ thống dựa vào hoặc trao đổi dữ liệu, danh tính, lệnh hay kết quả.

Out-of-scope không có nghĩa là không liên quan hoặc không có rủi ro. Một identity provider, DNS provider hoặc SaaS nằm ngoài phạm vi kiểm thử trực tiếp vẫn có thể là dependency quan trọng. Cần ghi rõ ảnh hưởng, owner, giả định và bằng chứng bảo đảm của dependency đó.

## 3. Xác định hệ thống đang được xem xét

Trước khi vẽ ranh giới, hãy mô tả system of interest bằng ngôn ngữ nghiệp vụ và kỹ thuật.

Một mô tả tốt nên bao gồm:

- Tên hệ thống và mục đích nghiệp vụ.
- Người dùng, tổ chức hoặc workload được phục vụ.
- Các chức năng chính và dữ liệu quan trọng.
- Môi trường triển khai: development, staging, production hoặc môi trường khác.
- Các nền tảng, tài khoản cloud và tổ chức vận hành.
- Các giao diện và tích hợp chính.
- Owner nghiệp vụ, owner kỹ thuật và người chịu trách nhiệm bảo mật.
- Những giả định hoặc giới hạn đã biết.

Không nên xác định phạm vi chỉ dựa vào tên dự án. Một tên sản phẩm có thể bao gồm nhiều ứng dụng, tenant, môi trường và nhóm vận hành khác nhau.

### 3.1. Chọn mức phân tích

Ranh giới có thể được xác định ở nhiều cấp:

| Cấp | Phạm vi | Khi sử dụng |
|---|---|---|
| Toàn sản phẩm | Client, API, dữ liệu, cloud, identity và vận hành | Threat modeling tổng thể hoặc quản lý attack surface |
| Một hệ thống con | Ví dụ dịch vụ thanh toán hoặc dịch vụ báo cáo | Thiết kế, thay đổi kiến trúc hoặc đánh giá chuyên sâu |
| Một workload | Một service, function, job hoặc cluster | Rà soát quyền, mạng, cấu hình và runtime |
| Một luồng dữ liệu | Dữ liệu từ nguồn đến nơi lưu hoặc bên nhận | Đánh giá quyền riêng tư, phân loại dữ liệu hoặc tích hợp |
| Một hoạt động kiểm thử | Host, endpoint, tenant và tài khoản đã được phê duyệt | Kiểm thử bảo mật có phạm vi cụ thể |

Mỗi cấp cần chỉ ra mối liên hệ với cấp lớn hơn để không bỏ sót phụ thuộc hoặc giả định về quyền.

## 4. Các thành phần cần xem xét trong system boundary

Một ranh giới đầy đủ cần xem xét nhiều loại tài sản, không chỉ compute.

### 4.1. Thành phần ứng dụng

- Web frontend và mobile application.
- Backend service, API và microservice.
- API gateway, reverse proxy và load balancer.
- Worker, scheduler, serverless function và batch job.
- Thư viện, plugin, module và runtime.
- Admin console, support tool và internal dashboard.

### 4.2. Hạ tầng và nền tảng

- Cloud account, subscription, project và organization.
- Virtual machine, container, Kubernetes cluster và serverless platform.
- VPC, subnet, firewall, security group, route và private endpoint.
- DNS, CDN, WAF, certificate và load balancer.
- Database, cache, message broker và object storage.
- Backup, disaster recovery và hệ thống lưu trữ dài hạn.

### 4.3. Danh tính và quyền

- Người dùng cuối và nhóm người dùng.
- Tài khoản quản trị và tài khoản hỗ trợ.
- Service account, workload identity và machine identity.
- Identity provider, federation và directory.
- API key, certificate, token và secret.
- Role, permission, policy, scope và tenant membership.

### 4.4. Dữ liệu

- Dữ liệu đầu vào và dữ liệu do hệ thống tạo.
- Dữ liệu cá nhân, tài chính, xác thực hoặc dữ liệu nhạy cảm.
- Database record, file, object, event và message.
- Log, telemetry, crash dump và audit trail.
- Backup, replica, cache, export và dữ liệu phân tích.
- Dữ liệu được gửi cho đối tác hoặc nhà cung cấp.

### 4.5. Chuỗi cung ứng và vận hành

- Source repository và branch protection.
- Build runner, CI/CD pipeline và deployment agent.
- Package registry, container registry và artifact store.
- Signing key, release credential và provenance.
- Monitoring, alerting, ticketing và incident response.
- Nhà cung cấp cloud, SaaS, managed service và đối tác tích hợp.
- Quy trình thay đổi, phê duyệt và hỗ trợ production.

Một tài sản nên được đưa vào inventory nếu nó lưu trữ dữ liệu, xử lý dữ liệu, có thể thay đổi hành vi hệ thống, cấp quyền hoặc ảnh hưởng tới tính sẵn sàng.

## 5. Xác định external entity và điểm tương tác

External entity là người, tổ chức, ứng dụng hoặc dịch vụ nằm ngoài ranh giới hệ thống nhưng có tương tác với nó.

Ví dụ:

- Khách hàng, nhân viên và quản trị viên.
- Đối tác hoặc nhà cung cấp.
- Identity provider bên ngoài.
- Payment gateway hoặc dịch vụ vận chuyển.
- Nhà cung cấp email, SMS hoặc push notification.
- Cloud control plane và managed service.
- Hệ thống phân tích, telemetry hoặc hỗ trợ khách hàng.

Với mỗi external entity, ghi nhận:

- Danh tính và owner.
- Mục đích kết nối.
- Giao thức, endpoint và hướng kết nối.
- Loại dữ liệu hoặc quyền được trao đổi.
- Cơ chế xác thực và phân quyền.
- Tần suất, điều kiện và thời gian kết nối.
- Giới hạn trách nhiệm giữa hai bên.
- Cách thu hồi trust hoặc ngừng tích hợp.

Không nên gắn nhãn “trusted partner” rồi bỏ qua kiểm soát. Một đối tác đáng tin về mặt hợp đồng vẫn có thể gửi dữ liệu sai định dạng, credential bị lộ hoặc hệ thống bị xâm phạm.

## 6. Trust boundary và luồng dữ liệu

Trust boundary xuất hiện khi dữ liệu hoặc quyền đi qua một miền có chính sách, owner hoặc mức tin cậy khác. Điểm này có thể là API call, token exchange, database connection, file transfer, message queue hoặc thao tác quản trị.

### 6.1. Ví dụ các trust boundary

- Internet client đi vào public API.
- Frontend gọi backend service.
- Backend truy cập database.
- Workload ở một cloud account nhận quyền từ account khác.
- Ứng dụng chấp nhận danh tính từ IdP.
- Pipeline triển khai artifact vào production.
- Hệ thống gửi dữ liệu cho SaaS hoặc đối tác.
- Người vận hành truy cập control plane.

Mỗi boundary cần xác định dữ liệu đi qua, bên gửi, bên nhận, cách xác thực, quyền được cấp và kiểm soát tại điểm chuyển tiếp.

### 6.2. Data flow diagram

Sơ đồ luồng dữ liệu giúp nhìn thấy các điểm vào, nơi xử lý, kho lưu trữ và bên nhận dữ liệu. Một sơ đồ cơ bản có thể gồm:

~~~mermaid
flowchart LR
  user["Người dùng / đối tác"] --> edge["DNS / CDN / WAF / API Gateway"]
  edge --> app["Web và API services"]
  app --> identity["Identity Provider"]
  app --> db["Database"]
  app --> storage["Object storage"]
  app --> queue["Message broker"]
  queue --> worker["Background workers"]
  worker --> storage
  app --> vendor["Dịch vụ bên thứ ba"]
  pipeline["CI/CD và artifact registry"] --> app
  operator["Quản trị viên"] --> control["Cloud control plane"]
  control --> app
~~~

Sơ đồ chỉ có giá trị khi thể hiện đúng luồng thực tế. Cần ghi rõ hướng truyền dữ liệu, giao thức, loại danh tính và trust boundary; không chỉ nối các hộp thành phần.

### 6.3. Thông tin cần ghi cho mỗi luồng

| Trường | Câu hỏi |
|---|---|
| Source | Ai hoặc hệ thống nào gửi dữ liệu? |
| Destination | Thành phần nào nhận và tiêu thụ dữ liệu? |
| Direction | Một chiều hay hai chiều? |
| Data | Loại dữ liệu và mức phân loại là gì? |
| Protocol | HTTPS, gRPC, SQL, message, file transfer hay giao thức khác? |
| Identity | Bên gửi được xác thực bằng cách nào? |
| Authorization | Quyền nào cho phép luồng này? |
| Validation | Dữ liệu được kiểm tra ở đâu? |
| Encryption | Dữ liệu được bảo vệ khi truyền và khi lưu thế nào? |
| Logging | Sự kiện được ghi ở đâu và có che dữ liệu nhạy cảm không? |
| Owner | Ai chịu trách nhiệm cho luồng và hai đầu kết nối? |

## 7. Ranh giới dữ liệu và tenant

System boundary cần thể hiện dữ liệu nào thuộc hệ thống, dữ liệu nào được chia sẻ và dữ liệu nào thuộc trách nhiệm của tổ chức khác.

### 7.1. Phân loại dữ liệu

Phân loại theo mức độ nhạy cảm và tác động nếu dữ liệu bị lộ, thay đổi hoặc mất. Ví dụ:

- Public: dữ liệu được phép công bố.
- Internal: dữ liệu phục vụ nội bộ.
- Confidential: dữ liệu kinh doanh hoặc khách hàng cần hạn chế truy cập.
- Restricted: dữ liệu đặc biệt nhạy cảm, credential hoặc khóa bảo mật.

Tên cấp phân loại có thể khác nhau giữa tổ chức. Cần gắn cấp phân loại với yêu cầu lưu trữ, truy cập, mã hóa, logging, chia sẻ và thời hạn lưu giữ.

### 7.2. Tenant boundary

Trong hệ thống đa tenant, các tenant có thể dùng chung ứng dụng, database, cluster hoặc storage. Ranh giới logic giữa tenant cần được thể hiện dù hạ tầng vật lý dùng chung.

Các điểm cần xác định:

- Tenant được định danh từ nguồn nào?
- Membership và quyền được kiểm tra ở đâu?
- Dữ liệu được phân tách bằng schema, row-level policy, partition, bucket hay cơ chế khác?
- Cache key, object key và message có mang tenant context không?
- Backup, export và support tool có giữ được phân tách không?
- Quản trị viên có thể truy cập dữ liệu tenant trong trường hợp nào?
- Có quy trình xóa hoặc xuất dữ liệu khi tenant chấm dứt không?

Không nên xem tenant ID do client gửi là bằng chứng quyền. Backend phải xác minh tenant context từ danh tính và membership đã được xác thực.

### 7.3. Bản sao và dữ liệu phát sinh

Dữ liệu có thể rời khỏi kho chính thông qua cache, log, replica, backup, export, analytics và support bundle. Các bản sao này vẫn nằm trong phạm vi trách nhiệm bảo vệ dữ liệu hoặc phải được ghi nhận như dependency.

Khi xác định ranh giới dữ liệu, cần theo dõi vòng đời từ lúc thu thập đến xử lý, chia sẻ, lưu trữ, backup và xóa.

## 8. Ranh giới danh tính và quyền quản trị

Danh tính thường vượt qua nhiều thành phần và tổ chức. Cần phân biệt người dùng, service identity, workload identity và quyền quản trị.

### 8.1. User identity

Ghi nhận nguồn xác thực, nhóm người dùng, phương thức MFA, quy trình provisioning/deprovisioning và quyền truy cập. Với federation, xác định issuer, audience, subject mapping, claims và trách nhiệm của IdP.

### 8.2. Workload identity

Một service có thể gọi service khác bằng service account, managed identity, certificate hoặc token ngắn hạn. Cần ghi:

- Workload nào được cấp danh tính.
- Ai có quyền tạo hoặc thay đổi danh tính đó.
- Issuer và audience được tin cậy.
- Scope, role và resource được phép truy cập.
- Cách cấp, rotation và thu hồi credential.

### 8.3. Administrative boundary

Quyền quản trị cloud, cluster, identity provider, source repository và CI/CD có thể thay đổi cấu hình hoặc cấp quyền cho toàn hệ thống. Các tài khoản và công cụ này cần nằm trong phân tích ngay cả khi không phục vụ người dùng cuối.

Một sơ đồ system boundary cần chỉ ra:

- Ai có thể thay đổi production.
- Ai có thể thay đổi policy hoặc secret.
- Ai có thể phát hành artifact.
- Ai có thể tạo hoặc cấp workload identity.
- Ai có thể truy cập dữ liệu trực tiếp.
- Ai phê duyệt và ai thực hiện thay đổi nhạy cảm.

## 9. Ranh giới triển khai và hạ tầng cloud

Một sản phẩm có thể chạy trên nhiều tài khoản, subscription, project, region hoặc cluster. Những ranh giới này thường gắn với quyền quản trị, network policy, encryption key và trách nhiệm vận hành.

### 9.1. Cloud account và organization

Ghi rõ account/project nào thuộc phạm vi, ai sở hữu, môi trường nào được triển khai và có quan hệ cross-account nào. Một role ở account quản trị có thể truy cập nhiều môi trường nên cần được phân tích như đường truy cập đặc quyền.

### 9.2. Network boundary

Ghi nhận:

- Public và private endpoint.
- VPC/VNet, subnet và route.
- Firewall, security group, network policy.
- VPN, peering, private link và kết nối đối tác.
- Egress, proxy, DNS và service discovery.
- Ingress controller, gateway và load balancer.

Network segmentation làm giảm khả năng di chuyển ngang, nhưng không thay thế xác thực và authorization ở cấp ứng dụng.

### 9.3. Control plane và data plane

Data plane xử lý request và dữ liệu nghiệp vụ. Control plane quản lý cấu hình, tài nguyên, policy, identity và triển khai. Một hệ thống có thể bảo vệ tốt data plane nhưng vẫn bị chiếm quyền nếu control plane hoặc pipeline bị xâm phạm.

Vì vậy, system boundary cần bao gồm các đường quản trị có thể thay đổi:

- Workload và network.
- Secret và encryption key.
- IAM policy và role assignment.
- Artifact, image và deployment.
- Backup và phục hồi.

## 10. Nhà cung cấp và shared responsibility

Một dependency bên ngoài có thể cung cấp compute, identity, database, messaging, payment, analytics hoặc support. System boundary cần mô tả phần tổ chức kiểm soát và phần nhà cung cấp chịu trách nhiệm.

### 10.1. Shared responsibility

Mô hình trách nhiệm phụ thuộc dịch vụ và hợp đồng. Ví dụ:

- Nhà cung cấp cloud có thể quản lý hạ tầng vật lý.
- Khách hàng thường chịu trách nhiệm cấu hình IAM, network, dữ liệu và workload.
- Với managed database, nhà cung cấp có thể vận hành engine nhưng khách hàng vẫn phải quản lý quyền, dữ liệu, backup policy và kết nối.
- Với SaaS, nhà cung cấp quản lý ứng dụng nhưng khách hàng vẫn chịu trách nhiệm tài khoản, cấu hình chia sẻ, phân quyền và dữ liệu đưa vào.

Không nên giả định nhà cung cấp chịu trách nhiệm cho mọi lớp chỉ vì dịch vụ được gọi là managed hoặc SaaS.

### 10.2. Đánh giá dependency

Với mỗi dependency, ghi nhận:

- Dịch vụ và nhà cung cấp.
- Dữ liệu hoặc quyền được chia sẻ.
- Phương thức xác thực và mã hóa.
- Vị trí xử lý/lưu trữ dữ liệu nếu có yêu cầu.
- SLA, availability và phương án gián đoạn.
- Quy trình thông báo sự cố.
- Quyền truy cập của support hoặc subprocessor.
- Cách thu hồi credential và chấm dứt tích hợp.
- Bằng chứng bảo đảm, đánh giá và owner nội bộ.

Nếu không thể đánh giá trực tiếp thành phần bên ngoài, cần ghi rõ giả định, bằng chứng thay thế và rủi ro còn lại.

## 11. Xác định in-scope và out-of-scope

Phạm vi cần đủ rõ để đội kỹ thuật, bảo mật, vận hành và bên kiểm thử cùng hiểu một cách.

### 11.1. Tiêu chí đưa vào phạm vi

Một thành phần thường cần nằm trong phạm vi trực tiếp nếu nó:

- Xử lý hoặc lưu dữ liệu thuộc hệ thống.
- Cung cấp chức năng hoặc endpoint cho người dùng.
- Xác thực danh tính hoặc cấp quyền.
- Có thể thay đổi cấu hình hoặc mã chạy production.
- Cấp credential hoặc quản lý khóa.
- Điều khiển network hoặc đường truyền dữ liệu.
- Có thể ảnh hưởng tới tính sẵn sàng hoặc tính toàn vẹn.
- Tạo, lưu hoặc phân phối artifact được triển khai.

### 11.2. Tiêu chí out-of-scope

Thành phần có thể được loại khỏi một hoạt động cụ thể nếu:

- Không thuộc hệ thống đang được xem xét.
- Không có đường tương tác hoặc ảnh hưởng đáng kể đã xác định.
- Được một chương trình đánh giá khác quản lý.
- Không có quyền hoặc phạm vi kiểm thử trong hoạt động hiện tại.
- Rủi ro được xử lý bằng bằng chứng bảo đảm độc lập.

Lý do loại trừ phải được ghi lại. Nếu thành phần ngoài phạm vi có thể ảnh hưởng tới hệ thống, nó vẫn cần xuất hiện trong sơ đồ dependency hoặc risk register.

### 11.3. Phạm vi kiểm thử phải được phê duyệt riêng

System boundary mô tả hệ thống và phụ thuộc. Assessment scope mô tả hoạt động nào được phép thực hiện. Không được suy ra rằng mọi tài sản trong system boundary đều được phép scan hoặc kiểm thử xâm nhập trong mọi thời điểm.

Một scope kiểm thử cần xác định rõ:

- Hostname, IP, API, ứng dụng và môi trường được phép.
- Tenant, tài khoản và dữ liệu thử nghiệm.
- Thời gian và phương thức kiểm thử.
- Hoạt động bị giới hạn hoặc cấm.
- Hệ thống bên thứ ba không được kiểm thử.
- Đầu mối liên hệ và quy trình dừng khi có tác động ngoài dự kiến.

## 12. Xây dựng system boundary diagram

Một sơ đồ hữu ích cần thể hiện:

1. System of interest và các subsystem.
2. External entity và dependency.
3. Trust boundary và network/deployment boundary.
4. Luồng dữ liệu và giao thức.
5. Identity provider và quyền quản trị.
6. Kho dữ liệu và nơi lưu bản sao.
7. CI/CD, artifact và control plane.
8. Owner hoặc nhóm vận hành chính.

### 12.1. Sơ đồ context mẫu

~~~mermaid
flowchart TB
  customer["Khách hàng"] -->|HTTPS| edge["Public edge"]
  partner["Đối tác"] -->|API integration| edge
  subgraph system["System boundary: Order platform"]
    edge --> web["Web / API"]
    web --> auth["Identity and session"]
    web --> order["Order service"]
    order --> db[("Order database")]
    order --> queue["Message broker"]
    queue --> worker["Background worker"]
    worker --> storage[("Object storage")]
    admin["Operations / admin"] --> control["Control plane"]
    pipeline["CI/CD"] --> control
    control --> web
  end
  idp["External identity provider"] -->|Federation| auth
  payment["Payment provider"] <-->|Payment API| order
  notify["Email/SMS provider"] <-->|Notification| worker
~~~

Sơ đồ mẫu cho thấy identity provider, payment provider và notification provider nằm ngoài system boundary nhưng là dependency có trust relationship và luồng dữ liệu. CI/CD và control plane nằm trong phạm vi phân tích vì có thể thay đổi workload.

### 12.2. Không làm sơ đồ quá chi tiết ngay từ đầu

Bắt đầu với các thành phần và luồng chính. Sau đó mở rộng từng vùng có dữ liệu nhạy cảm, quyền đặc biệt hoặc kết nối phức tạp. Có thể duy trì nhiều sơ đồ theo cấp:

- Context diagram: hệ thống và các external entity.
- Container/service diagram: ứng dụng và dịch vụ bên trong.
- Deployment diagram: cloud account, network, cluster và workload.
- Data flow diagram: nguồn, xử lý, kho và bên nhận dữ liệu.
- Identity/access diagram: issuer, subject, role và đường quản trị.

Mỗi sơ đồ nên có phiên bản, ngày cập nhật, owner và liên kết tới inventory tương ứng.

## 13. Quy trình xác định system boundary

### Bước 1: Thu thập mục tiêu và mô tả hệ thống

Trao đổi với owner nghiệp vụ và kỹ thuật để hiểu chức năng, dữ liệu, người dùng, môi trường và các tích hợp chính.

### Bước 2: Liệt kê tài sản và thành phần

Lập danh sách ứng dụng, API, workload, data store, identity, network, cloud account, pipeline và công cụ quản trị. Đối chiếu với cấu hình thực tế và telemetry khi có thể.

### Bước 3: Xác định external entity và dependency

Liệt kê người dùng, đối tác, IdP, nhà cung cấp SaaS, dịch vụ cloud và hệ thống nhận dữ liệu. Ghi owner và mục đích kết nối.

### Bước 4: Vẽ luồng dữ liệu và quyền

Xác định dữ liệu đi từ đâu đến đâu, giao thức, danh tính, quyền và các thao tác đọc/ghi. Đánh dấu mọi điểm vượt trust boundary.

### Bước 5: Phân loại in-scope, out-of-scope và dependency

Ghi rõ lý do, owner, giả định, bằng chứng và rủi ro còn lại cho từng thành phần.

### Bước 6: Xác định trust boundary

Đánh dấu nơi dữ liệu hoặc quyền đi qua miền tin cậy khác. Với mỗi boundary, xác định xác thực, authorization, validation, mã hóa và logging.

### Bước 7: Xác nhận với các owner

Nhờ owner ứng dụng, cloud, identity, network, data, CI/CD và vendor xác nhận ranh giới, luồng và trách nhiệm.

### Bước 8: Ghi baseline và lịch review

Lưu sơ đồ, inventory, giả định, quyết định phạm vi và ngày rà soát. Gắn trigger review với thay đổi kiến trúc, nhà cung cấp, dữ liệu hoặc quyền.

## 14. System boundary inventory

Inventory giúp chuyển sơ đồ thành danh sách có thể quản lý và giao trách nhiệm.

### 14.1. Các trường nên có

| Trường | Mục đích |
|---|---|
| Asset ID | Định danh duy nhất |
| Name / type | Tên và loại tài sản |
| System / subsystem | Hệ thống hoặc thành phần cha |
| Boundary status | In-scope, out-of-scope hoặc dependency |
| Environment | Development, staging, production hoặc khác |
| Location | Cloud account, region, network hoặc nhà cung cấp |
| Data classification | Mức nhạy cảm của dữ liệu |
| Exposure | Public, partner, internal hoặc restricted |
| Interfaces | API, port, queue, file transfer hoặc admin channel |
| Identity / access | Principal, role, issuer và quyền |
| Trust boundary | Ranh giới mà tài sản tương tác |
| Owner | Nhóm chịu trách nhiệm |
| Dependency | Thành phần mà tài sản phụ thuộc |
| Criticality | Tác động nếu mất bí mật, toàn vẹn hoặc sẵn sàng |
| Evidence | Cấu hình, sơ đồ, kiểm thử hoặc hợp đồng |
| Last reviewed | Ngày xác minh gần nhất |

### 14.2. Ví dụ inventory rút gọn

| Tài sản | Boundary | Dữ liệu/quyền | Owner | Ghi chú |
|---|---|---|---|---|
| Public API gateway | In-scope | Request khách hàng, route API | Platform team | Điểm vào Internet |
| Order service | In-scope | Đơn hàng và trạng thái thanh toán | Product team | Backend nghiệp vụ |
| Order database | In-scope | Dữ liệu đơn hàng | Data team | Private network |
| Corporate IdP | Dependency | Danh tính và claims | Identity team | Trust qua OIDC |
| Payment provider | Dependency | Thông tin giao dịch cần thiết | Finance integration | Không lưu thông tin thẻ nếu không cần |
| CI/CD runner | In-scope dependency | Artifact và quyền deploy | DevOps team | Có thể thay đổi production |
| Customer browser | External entity | Session và dữ liệu request | Customer | Không do tổ chức vận hành |

Tên owner và boundary status cần được xác nhận thực tế. Bảng mẫu không thay thế inventory của môi trường triển khai.

## 15. Đánh giá rủi ro tại ranh giới

Mỗi điểm vượt ranh giới có thể tạo ra rủi ro khác nhau. Đánh giá nên xét:

- **Confidentiality:** dữ liệu có thể bị đọc bởi bên không được phép không?
- **Integrity:** dữ liệu, cấu hình hoặc lệnh có thể bị thay đổi không?
- **Availability:** bên ngoài có thể làm cạn tài nguyên hoặc gián đoạn dịch vụ không?
- **Authenticity:** hệ thống có xác minh đúng danh tính bên gửi không?
- **Authorization:** quyền có được giới hạn theo hành động và tài nguyên không?
- **Accountability:** có thể truy vết ai thực hiện thao tác không?
- **Privacy:** dữ liệu cá nhân có được chia sẻ đúng mục đích và phạm vi không?

### 15.1. Ví dụ đánh giá một trust boundary

Giả sử API nhận webhook từ đối tác:

| Câu hỏi | Nội dung cần xác minh |
|---|---|
| Source | Endpoint hoặc hệ thống đối tác nào gửi? |
| Identity | Chữ ký, mTLS hoặc credential nào chứng minh nguồn? |
| Integrity | Payload có được ký hoặc xác minh tính toàn vẹn? |
| Replay | Có timestamp, nonce hoặc event ID để chống xử lý lặp? |
| Authorization | Đối tác được phép gửi loại event nào? |
| Validation | Schema, kích thước và miền giá trị được kiểm tra ra sao? |
| Data | Payload chứa dữ liệu nhạy cảm nào? |
| Monitoring | Có log nguồn, event ID và kết quả xử lý không? |
| Failure | Request lỗi hoặc dịch vụ đối tác bị xâm phạm được xử lý thế nào? |

Điểm quan trọng là kiểm soát phải đặt tại boundary và tại nơi tiêu thụ dữ liệu. Một gateway xác minh chữ ký không loại bỏ nhu cầu kiểm tra quyền nghiệp vụ ở service nhận event.

## 16. Thay đổi system boundary

Ranh giới hệ thống không cố định. Nó có thể thay đổi khi:

- Thêm API, hostname, ứng dụng hoặc môi trường.
- Chuyển workload sang cloud account hoặc region mới.
- Thêm nhà cung cấp SaaS hoặc đối tác.
- Thay identity provider hoặc mô hình federation.
- Mở kết nối mạng, private endpoint hoặc VPN.
- Chuyển database hoặc storage.
- Thêm pipeline, runner, artifact registry hoặc deployment role.
- Mở chức năng quản trị hoặc hỗ trợ mới.
- Thay đổi loại dữ liệu hoặc mục đích xử lý.
- Hợp nhất hoặc tách tenant.

### 16.1. Change impact review

Mỗi thay đổi đáng kể cần trả lời:

1. Có tài sản hoặc external entity mới không?
2. Có trust boundary hoặc luồng dữ liệu mới không?
3. Dữ liệu có thay đổi mức phân loại hoặc nơi lưu không?
4. Có identity, role hoặc credential mới không?
5. Có thêm đường quản trị hoặc quyền deploy không?
6. Owner và trách nhiệm có thay đổi không?
7. Inventory, sơ đồ và scope kiểm thử cần cập nhật gì?
8. Có cần threat modeling hoặc security review bổ sung không?

### 16.2. Drift giữa sơ đồ và thực tế

Sơ đồ có thể nhanh chóng lỗi thời khi đội ngũ triển khai thêm endpoint, cloud resource hoặc tích hợp. Cần đối chiếu định kỳ với:

- Cloud asset inventory và configuration management.
- API gateway, DNS, certificate và network configuration.
- Identity provider, IAM role và service account.
- CI/CD, artifact registry và deployment history.
- Data catalog, database, storage và backup.
- Log kết nối, telemetry và service discovery.

Không nên coi một sơ đồ đã được phê duyệt là bằng chứng rằng hệ thống hiện tại vẫn giống sơ đồ đó.

## 17. Kiểm thử và xác minh system boundary

Mục tiêu là xác nhận ranh giới được mô tả khớp với kiến trúc và hành vi thực tế.

### 17.1. Ma trận xác minh

| Hạng mục | Cách xác minh | Kết quả mong đợi |
|---|---|---|
| Asset completeness | Đối chiếu sơ đồ với cloud, DNS, API và workload inventory | Không bỏ sót tài sản quan trọng |
| Public exposure | Rà soát endpoint và network rule | Mọi điểm public đều có owner và lý do |
| External dependency | Kiểm tra cấu hình tích hợp và hợp đồng | Dependency có scope và trách nhiệm rõ |
| Data flow | Đối chiếu log, schema và luồng thực tế | Dữ liệu đi đúng đường đã mô tả |
| Trust boundary | Kiểm tra auth, authorization và validation | Mọi boundary có kiểm soát phù hợp |
| Identity | Rà soát issuer, role, service account và credential | Danh tính có owner và quyền tối thiểu |
| Admin path | Kiểm tra pipeline và control plane | Đường quản trị được bảo vệ và audit |
| Tenant boundary | Kiểm thử truy cập chéo tenant | Không lộ hoặc thay đổi dữ liệu tenant khác |
| Data copies | Rà soát cache, export, log và backup | Bản sao có owner và chính sách |
| Scope accuracy | Xác nhận với owner và người kiểm thử | Phạm vi in/out rõ và được phê duyệt |

### 17.2. Xác minh bằng chứng

Bằng chứng có thể gồm:

- Sơ đồ kiến trúc đã được owner xác nhận.
- Cloud resource inventory và cấu hình network.
- Danh sách API và endpoint.
- IAM role, federation và service account mapping.
- Data flow, data classification và retention policy.
- Danh sách vendor và dependency.
- CI/CD permissions và deployment approvals.
- Kết quả kiểm thử trust boundary và tenant isolation.

Bằng chứng cần có nguồn, thời điểm và owner. Ảnh chụp hoặc tài liệu cũ không đủ nếu hạ tầng đã thay đổi.

### 17.3. Phạm vi và giới hạn kiểm thử

Chỉ thực hiện kiểm thử trên tài sản, tài khoản và môi trường được phê duyệt. Khi dependency thuộc nhà cung cấp hoặc đối tác, cần xác nhận quyền kiểm thử và giới hạn hoạt động trước khi tương tác trực tiếp với hệ thống đó.

## 18. Những sai lầm thường gặp

- **Đồng nhất system boundary với VPC:** bỏ sót identity, CI/CD, control plane và nhà cung cấp.
- **Chỉ liệt kê máy chủ:** quên API, data store, token, secret và công cụ quản trị.
- **Không ghi dependency:** không nhận diện được nguồn rủi ro bên ngoài.
- **Gọi out-of-scope là không liên quan:** bỏ qua thành phần có ảnh hưởng lớn nhưng không được kiểm thử trực tiếp.
- **Không vẽ luồng dữ liệu:** không thấy nơi dữ liệu rời hệ thống hoặc vượt trust boundary.
- **Bỏ qua tenant boundary:** hạ tầng dùng chung nhưng không kiểm soát phân tách logic.
- **Quên control plane:** không bảo vệ pipeline, IAM, cloud admin và artifact.
- **Không xác định owner:** không ai chịu trách nhiệm cập nhật hoặc khắc phục.
- **Dùng sơ đồ cũ:** kiến trúc thực tế đã drift khỏi tài liệu.
- **Nhầm system scope với test scope:** kiểm thử vượt phạm vi được phép.
- **Không ghi giả định:** người đọc sau không biết phần nào đã được xác minh và phần nào chỉ là suy đoán.
- **Không review khi thay đổi:** tích hợp mới hoặc thay đổi quyền mở rộng attack surface mà inventory không cập nhật.

## 19. Checklist xác định system boundary

Khi bắt đầu thiết kế hoặc đánh giá bảo mật, hãy kiểm tra:

- [ ] System of interest, mục tiêu nghiệp vụ và owner được xác định.
- [ ] Phạm vi có mô tả ứng dụng, API, workload và môi trường.
- [ ] Hạ tầng cloud, network, DNS, storage và database được kiểm kê.
- [ ] User identity, workload identity và administrative path được đưa vào phân tích.
- [ ] CI/CD, artifact, signing và deployment được xem xét.
- [ ] External entity, vendor và dependency có owner và mục đích.
- [ ] In-scope, out-of-scope và dependency được phân biệt rõ.
- [ ] Mọi điểm vào và luồng dữ liệu chính được thể hiện.
- [ ] Trust boundary, network boundary, data boundary và admin boundary được đánh dấu.
- [ ] Dữ liệu có phân loại và nơi lưu bản sao.
- [ ] Tenant boundary và cross-tenant control được mô tả.
- [ ] Mỗi boundary có authentication, authorization, validation và logging phù hợp.
- [ ] Trách nhiệm shared responsibility được xác định.
- [ ] Sơ đồ có version, ngày cập nhật và owner.
- [ ] Thay đổi kiến trúc có quy trình cập nhật inventory.
- [ ] Assessment scope được phê duyệt riêng trước khi kiểm thử.

## 20. Ví dụ thực hành: xác định ranh giới cho nền tảng đặt hàng

Giả sử một nền tảng đặt hàng có web frontend, API backend, database, object storage, identity provider, payment provider và dịch vụ gửi thông báo.

### 20.1. Xác định system of interest

Mục tiêu là tiếp nhận đơn hàng, xử lý thanh toán, lưu hóa đơn và thông báo trạng thái cho khách hàng. Hệ thống phục vụ khách hàng, nhân viên hỗ trợ và quản trị viên.

### 20.2. Phân loại thành phần

| Thành phần | Phân loại | Lý do |
|---|---|---|
| Web frontend | In-scope | Điểm tương tác của khách hàng |
| Public API gateway | In-scope | Điểm vào Internet |
| Order service | In-scope | Xử lý nghiệp vụ và dữ liệu |
| Order database | In-scope | Lưu dữ liệu đơn hàng |
| Object storage | In-scope | Lưu hóa đơn và tệp |
| Identity provider | Dependency | Xác thực người dùng qua federation |
| Payment provider | Dependency | Xử lý giao dịch bên ngoài |
| Notification provider | Dependency | Gửi email hoặc SMS |
| CI/CD runner | In-scope dependency | Có quyền phát hành vào production |
| Customer browser | External entity | Nằm ngoài quyền quản trị hệ thống |

### 20.3. Xác định trust boundary

- Internet tới API gateway: xác thực request, WAF, rate limit và validation.
- Gateway tới order service: service identity, authorization và network policy.
- Order service tới database: credential riêng, quyền truy vấn tối thiểu và mã hóa kết nối.
- Order service tới payment provider: xác thực tích hợp, kiểm tra callback và chống replay.
- Identity provider tới ứng dụng: issuer, audience, chữ ký, claims và session policy.
- CI/CD tới production: quyền deploy giới hạn, phê duyệt và audit.
- Ứng dụng tới notification provider: giới hạn dữ liệu chia sẻ và credential riêng.

### 20.4. Xác định dữ liệu và owner

Đơn hàng và thông tin khách hàng được phân loại theo chính sách dữ liệu. Hóa đơn được lưu trong object storage; log chỉ giữ định danh tham chiếu. Payment provider chỉ nhận dữ liệu cần cho giao dịch. Mỗi service, data store và trust relationship có owner được ghi trong inventory.

### 20.5. Xác định scope kiểm thử

Một hoạt động kiểm thử có thể chỉ bao gồm public API và môi trường staging với tenant thử nghiệm. Payment provider và IdP bên ngoài được ghi nhận là dependency nhưng không được kiểm thử trực tiếp nếu chưa có quyền. CI/CD và control plane vẫn được rà soát cấu hình, quyền và audit theo kế hoạch riêng.

Ví dụ cho thấy system boundary rộng hơn một tập URL. Nó bao gồm tài sản, danh tính, dữ liệu, quyền quản trị và các phụ thuộc cần thiết để hệ thống hoạt động.

## 21. Tự kiểm tra

1. System boundary khác trust boundary và network boundary như thế nào?
2. Vì sao một CI/CD runner nằm ngoài production VPC vẫn có thể thuộc phạm vi phân tích?
3. Thành phần out-of-scope có thể vẫn là dependency quan trọng trong trường hợp nào?
4. Cần ghi những thông tin gì cho một luồng dữ liệu vượt trust boundary?
5. Vì sao tenant boundary vẫn quan trọng khi nhiều khách hàng dùng chung hạ tầng?
6. Shared responsibility thay đổi theo loại dịch vụ cloud hoặc SaaS như thế nào?
7. Những thay đổi nào cần kích hoạt việc rà soát lại system boundary?

System boundary là mô hình có chủ đích về những gì tổ chức cần bảo vệ, những thành phần có thể ảnh hưởng tới hệ thống và các điểm dữ liệu hoặc quyền đi qua. Khi ranh giới được xác định cùng inventory, data flow, trust relationship, owner và phạm vi kiểm thử, nhóm có thể ưu tiên kiểm soát đúng điểm vào, dependency và đường quản trị, đồng thời cập nhật attack surface khi kiến trúc thay đổi.
