# Discovery trong phạm vi cho phép

Discovery là quá trình tìm và xác minh các tài sản, giao diện, dịch vụ, danh tính và quan hệ kết nối đang tạo nên bề mặt tấn công của một hệ thống. Trong hoạt động bảo mật, discovery giúp tổ chức biết những gì đang tồn tại, tài sản nào có thể tiếp cận, điểm vào nào đang hoạt động và thành phần nào chưa được ghi nhận trong inventory.

Discovery cần được thực hiện trong phạm vi đã được ủy quyền. Một tên miền thuộc tổ chức, một địa chỉ IP xuất hiện trong log hoặc một dịch vụ có thể truy cập từ Internet không tự động trở thành mục tiêu được phép quét. Phạm vi phải xác định rõ tài sản, môi trường, nguồn thực hiện, phương pháp, thời gian, giới hạn lưu lượng và hành động được phép. Khi phát hiện tài sản mới hoặc đích đến ngoài dự kiến, nhóm thực hiện cần xác minh quyền trước khi mở rộng hoạt động.

Bài học này hướng dẫn cách lập kế hoạch và thực hiện discovery có kiểm soát để xây dựng inventory chính xác, giảm nguy cơ ảnh hưởng dịch vụ và tạo bằng chứng có thể truy vết. Nội dung bao gồm discovery thụ động và chủ động, nguồn dữ liệu, lựa chọn phương pháp, kiểm soát phạm vi, xác minh kết quả, xử lý phát hiện ngoài dự kiến và duy trì dữ liệu sau mỗi vòng rà soát.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích discovery có kiểm soát và phân biệt discovery thụ động với discovery chủ động.
- Chuyển văn bản ủy quyền thành danh sách mục tiêu, nguồn thực hiện, phương pháp và giới hạn cụ thể.
- Chọn nguồn discovery phù hợp cho domain, mạng, cloud, API, danh tính, endpoint và chuỗi cung ứng.
- Thiết lập allowlist, giới hạn tốc độ, cửa sổ thực hiện và điều kiện dừng.
- Thu thập và xác minh kết quả mà không nhầm tài sản dùng chung, dữ liệu cũ hoặc false positive.
- Ghi nhận bằng chứng, độ tin cậy, chủ sở hữu và trạng thái tài sản trong inventory.
- Tích hợp discovery vào quy trình thay đổi và rà soát định kỳ.

## 1. Discovery có kiểm soát là gì?

**Discovery có kiểm soát (controlled discovery)** là hoạt động tìm kiếm và xác minh tài sản theo mục tiêu, phạm vi, phương pháp và giới hạn đã được phê duyệt. Kết quả giúp tổ chức xây dựng bức tranh về bề mặt tấn công mà vẫn kiểm soát được tác động tới hệ thống và bên liên quan.

Một hoạt động discovery cần trả lời trước các câu hỏi:

- Mục tiêu cần tìm là gì: hostname, địa chỉ IP, dịch vụ, API, tài nguyên cloud, danh tính hay thành phần phần mềm?
- Tài sản nào được phép khảo sát và tài sản nào bị loại trừ?
- Nguồn nào được phép dùng để thực hiện discovery?
- Có được gửi truy vấn trực tiếp tới tài sản hay chỉ dùng dữ liệu có sẵn?
- Giao thức, cổng, endpoint và loại yêu cầu nào được phép?
- Tần suất, số kết nối đồng thời và thời gian thực hiện được giới hạn ra sao?
- Ai giám sát, nhận thông báo và quyết định dừng?
- Bằng chứng nào được lưu và dữ liệu nào không được thu thập?

Discovery có thể bao gồm hoạt động thụ động như đọc cloud inventory, DNS, CMDB và log; hoặc hoạt động chủ động như truy vấn DNS trong zone được duyệt, kiểm tra kết nối tới các IP được phê duyệt hay gửi yêu cầu HTTP giới hạn tới endpoint thuộc phạm vi. Việc chọn phương pháp phụ thuộc vào mục tiêu và mức tương tác được ủy quyền.

Discovery không đồng nghĩa với khai thác lỗ hổng. Mục tiêu của nó là nhận diện và mô tả tài sản, dịch vụ cùng đường truy cập. Các hoạt động có thể thay đổi dữ liệu, vượt quyền, gây tải cao hoặc làm gián đoạn dịch vụ cần được xem là hoạt động riêng và phải có phê duyệt tương ứng.

## 2. Phân biệt discovery thụ động và chủ động

Hai nhóm phương pháp có đặc điểm và mức tác động khác nhau. Nhiều chương trình quản lý bề mặt tấn công kết hợp cả hai để tăng độ bao phủ.

| Tiêu chí | Discovery thụ động | Discovery chủ động |
|---|---|---|
| Cách thu thập | Phân tích dữ liệu đã tồn tại hoặc nguồn được cấp quyền truy cập | Gửi truy vấn hoặc yêu cầu tới mục tiêu trong phạm vi |
| Ví dụ | Cloud inventory, DNS records, CMDB, flow logs, certificate inventory | DNS query, TCP connect check, HTTP request, API inventory call |
| Tác động tới mục tiêu | Thường thấp vì không tạo lưu lượng kiểm tra mới tới tài sản | Có thể tạo log, kết nối và tải xử lý |
| Ưu điểm | Ít ảnh hưởng, dễ chạy thường xuyên, có thể bao phủ lịch sử | Xác minh trạng thái hiện tại và khả năng tiếp cận |
| Giới hạn | Dữ liệu có thể cũ, thiếu hoặc phụ thuộc phạm vi nguồn | Có thể bỏ sót tài sản không phản hồi và có nguy cơ ảnh hưởng dịch vụ |
| Kiểm soát chính | Quyền truy cập dữ liệu, nguồn, thời điểm và chất lượng | Allowlist, rate limit, cửa sổ, loại yêu cầu, giám sát và điều kiện dừng |

### 2.1. Discovery thụ động

Discovery thụ động sử dụng thông tin đã được thu thập bởi hệ thống quản trị hoặc vận hành. Ví dụ:

- Danh sách tài nguyên từ cloud provider API có quyền đọc.
- Bản ghi DNS nội bộ, IPAM và certificate inventory.
- CMDB, service catalog và repository ownership.
- Log từ firewall, load balancer, API gateway, EDR, SIEM và APM.
- Manifest triển khai, cấu hình Infrastructure as Code và danh sách package.
- Danh sách ứng dụng SaaS, hợp đồng và hồ sơ mua sắm.

Phương pháp này phù hợp để tạo danh sách ban đầu và phát hiện thay đổi theo thời gian. Tuy nhiên, mỗi nguồn chỉ phản ánh một phần hệ thống. Cloud inventory có thể không biết các hostname bên ngoài; DNS có thể giữ record cũ; log chỉ ghi nhận hoạt động trong cửa sổ lưu trữ. Vì vậy, hãy ghi rõ phạm vi và thời điểm của từng nguồn.

### 2.2. Discovery chủ động

Discovery chủ động gửi yêu cầu có giới hạn tới tài sản đã được xác định trong scope. Ví dụ:

- Truy vấn DNS cho tên miền được phép.
- Kiểm tra kết nối TCP tới danh sách IP và cổng được duyệt.
- Thu thập banner hoặc metadata dịch vụ bằng phương pháp ít tác động.
- Gửi HTTP HEAD hoặc GET tới endpoint kiểm tra đã xác định.
- Gọi API quản trị cloud ở chế độ chỉ đọc để xác minh resource.
- Lấy metadata từ endpoint health check hoặc service discovery được phê duyệt.

Discovery chủ động cần cấu hình mục tiêu chính xác. Không dùng wildcard rộng hoặc dải IP chưa được xác nhận nếu văn bản ủy quyền chỉ nêu một số tài sản cụ thể. Không tự động theo redirect tới hostname ngoài phạm vi. Không tăng tốc độ hoặc mở rộng danh sách cổng chỉ vì kết quả ban đầu ít.

## 3. Chuyển scope thành kế hoạch discovery

Trước khi chạy công cụ, chuyển tài liệu phạm vi được ủy quyền thành một kế hoạch vận hành có thể kiểm tra.

### 3.1. Xác định mục tiêu và câu hỏi cần trả lời

Mỗi vòng discovery nên có mục tiêu cụ thể. Ví dụ:

- Xác định hostname đang hoạt động trong các domain đã phê duyệt.
- Đối chiếu các IP trong subnet staging với inventory hiện tại.
- Tìm tài nguyên cloud thiếu Owner tag trong các account được phép đọc.
- Xác định API route đang được gateway công bố trong môi trường thử nghiệm.
- Phát hiện service account không có ứng dụng bảo trợ trong một project.
- Đối chiếu repository và pipeline với workload đang chạy.

Mục tiêu cụ thể giúp chọn nguồn dữ liệu, loại yêu cầu và tiêu chí hoàn tất. Tránh đặt mục tiêu chung như “quét toàn bộ hệ thống” nếu chưa có danh sách tài sản, phương pháp và giới hạn rõ ràng.

### 3.2. Xác định tập mục tiêu

Mỗi mục tiêu nên được biểu diễn bằng định danh cụ thể và ngữ cảnh:

- Domain hoặc hostname đầy đủ.
- CIDR hoặc địa chỉ IP đã xác nhận.
- Cloud account, subscription, project và region.
- Resource ID hoặc loại tài nguyên.
- API hostname, phiên bản, endpoint và phương thức.
- Tenant, principal ID hoặc nhóm danh tính.
- Repository, registry, pipeline hoặc artifact.
- Môi trường và chủ sở hữu.

Ghi riêng mục tiêu được phép, mục tiêu bị loại trừ và mục tiêu chưa xác minh. Tài sản chưa xác minh không được tự động đưa vào tập mục tiêu chủ động.

### 3.3. Xác định nguồn thực hiện

Nguồn thực hiện là máy, tài khoản hoặc hệ thống phát ra truy vấn. Ghi rõ:

- Địa chỉ IP nguồn hoặc VPN.
- Tài khoản cloud và role chỉ đọc.
- Tài khoản thử nghiệm hoặc principal được cấp.
- Công cụ, phiên bản và cấu hình sử dụng.
- Người thực hiện và đầu mối giám sát.
- Vị trí lưu log và kết quả.

Thông tin này giúp đội vận hành phân biệt lưu lượng discovery đã duyệt với hoạt động bất thường, đồng thời hỗ trợ tái hiện kết quả khi cần.

### 3.4. Xác định hành động và giới hạn

Kế hoạch nên ghi loại yêu cầu, giao thức, cổng, đường dẫn, tần suất, số kết nối đồng thời, thời gian và kích thước phản hồi tối đa nếu phù hợp.

Ví dụ, kế hoạch kiểm tra API có thể chỉ cho phép yêu cầu GET tới endpoint health và metadata đã được duyệt, với một kết nối đồng thời và tốc độ thấp. Kế hoạch kiểm tra mạng có thể chỉ cho phép TCP connect tới một danh sách cổng đã thống nhất, không thực hiện kiểm tra khai thác hay kiểm thử tải.

### 3.5. Xác định tiêu chí hoàn tất

Một vòng discovery có thể kết thúc khi:

- Các nguồn được phê duyệt đã được thu thập trong cửa sổ thời gian xác định.
- Mọi mục tiêu trong allowlist đã có kết quả hoặc trạng thái không phản hồi.
- Phát hiện mới đã được chuẩn hóa và đối chiếu trùng lặp.
- Tài sản chưa rõ có người nhận xác minh và thời hạn.
- Kết quả, bằng chứng, giới hạn và ngoại lệ đã được lưu.
- Không có hoạt động còn chạy ngoài cửa sổ được phép.

## 4. Kiểm soát phạm vi bằng allowlist và denylist

Allowlist xác định chính xác những mục tiêu mà công cụ được phép tiếp cận. Denylist ghi rõ các mục tiêu hoặc dải cần loại trừ để tránh tác động nhầm. Hai danh sách cần được quản lý cùng phiên bản scope và thời hạn hiệu lực.

| Danh sách | Nội dung | Ví dụ |
|---|---|---|
| Allowlist | Mục tiêu được phép thực hiện discovery | Hai hostname staging và một subnet thử nghiệm cụ thể |
| Denylist | Mục tiêu phải tránh | Production, IP của nhà cung cấp, subnet dùng chung |
| Conditional list | Mục tiêu chỉ được khảo sát khi điều kiện được đáp ứng | API đối tác sau khi có xác nhận riêng |
| Pending verification | Mục tiêu đang chờ xác minh quyền sở hữu hoặc định danh | Hostname mới được phát hiện từ log |

Các quy tắc quan trọng:

- Khớp chính xác hostname, IP, account, resource ID hoặc endpoint khi có thể.
- Không suy rộng quyền từ một hostname sang toàn bộ wildcard domain.
- Không suy rộng từ một IP sang toàn bộ dải mạng.
- Xử lý redirect, DNS alias, CNAME và dịch vụ CDN theo ranh giới đã duyệt.
- Không tự động theo đuổi các liên kết tới hostname chưa nằm trong scope.
- Kiểm tra lại allowlist trước mỗi lần chạy và khi scope thay đổi.
- Đặt ngày hết hạn cho danh sách mục tiêu và xóa mục tiêu không còn được duyệt khỏi cấu hình.

Nếu công cụ không hỗ trợ denylist hoặc giới hạn chính xác, cần dùng cơ chế kiểm soát khác để bảo đảm nó không gửi yêu cầu tới mục tiêu bị loại trừ. Không nên dựa vào giả định rằng công cụ sẽ tự hiểu ranh giới nghiệp vụ.

## 5. Discovery theo từng lớp tài sản

Mỗi lớp tài sản cần nguồn, phương pháp và trường dữ liệu riêng. Kết hợp các kết quả bằng định danh ổn định để tránh tạo nhiều bản ghi cho cùng một thành phần.

### 5.1. Domain, DNS và chứng thư

Mục tiêu là xác định hostname thuộc phạm vi, trạng thái phân giải và dịch vụ đích.

Nguồn thụ động có thể gồm:

- DNS zone và bản ghi từ hệ thống quản lý tên miền.
- Certificate inventory và hệ thống quản lý chứng thư.
- CMDB, service catalog và hồ sơ domain.
- Log DNS, reverse proxy và load balancer.

Hoạt động chủ động được phép có thể gồm truy vấn DNS tới resolver đã xác định cho hostname trong allowlist và kiểm tra metadata TLS ở endpoint đã được phê duyệt.

Ghi lại FQDN, record type, giá trị đích, TTL, thời điểm truy vấn, chứng thư, issuer, thời hạn và nguồn xác minh. Một hostname phân giải tới CDN hoặc dịch vụ SaaS cần được ghi nhận quan hệ với nhà cung cấp; không coi địa chỉ đích dùng chung là tài sản máy chủ riêng của tổ chức.

### 5.2. Mạng, IP và dịch vụ

Mục tiêu là xác định thiết bị, địa chỉ, cổng và dịch vụ đang hiện diện trong các subnet được duyệt.

Nguồn thụ động gồm IPAM, DHCP, cloud network inventory, firewall rules, flow logs, EDR và CMDB. Nguồn này có thể cho biết địa chỉ được cấp cho ai, lưu lượng đi đâu và thiết bị nào đã được quản lý.

Hoạt động chủ động có thể gồm kiểm tra kết nối TCP tới các IP và cổng đã được duyệt, hoặc truy vấn metadata dịch vụ ở mức giới hạn. Trước khi thực hiện, xác minh subnet, dải loại trừ, nguồn quét và cửa sổ bảo trì.

Ghi lại IP, hostname nếu có, giao thức, cổng, trạng thái kết nối, banner đã thu thập, thời điểm và nguồn. Kết quả port open chỉ cho biết có dịch vụ nhận kết nối tại thời điểm kiểm tra; nó không tự chứng minh dịch vụ dễ bị khai thác hoặc thuộc quyền sở hữu của tổ chức.

### 5.3. Cloud và tài nguyên hạ tầng

Ưu tiên API inventory ở chế độ chỉ đọc trong các account, project và region được duyệt. Thu thập:

- Resource ID, loại tài nguyên và trạng thái.
- Account, subscription, project và region.
- Tag Owner, environment, application và cost center.
- Public endpoint, network interface và security policy.
- Role, principal và quan hệ truy cập.
- Thời điểm tạo, sửa đổi và nguồn cấu hình nếu có.

Đối chiếu kết quả với Infrastructure as Code và service catalog. Tài nguyên không có tag Owner cần được ghi nhận để xác minh; thiếu tag không đủ để kết luận tài sản trái phép.

### 5.4. Ứng dụng và API

Nguồn discovery có thể gồm API gateway, service mesh, ingress controller, OpenAPI document, repository, frontend route, log và APM.

Ghi lại service name, hostname, API version, method, path, authentication mode, caller identity, dữ liệu được xử lý, environment và owner. Khi được phép gửi request, chỉ dùng phương thức và endpoint đã duyệt. Không tự thử thao tác ghi, xóa hoặc thay đổi trạng thái để xem API phản hồi ra sao nếu những hành động đó không được ghi trong scope.

### 5.5. Danh tính và quyền

Sử dụng dữ liệu từ IAM, identity provider, cloud role inventory, secret manager metadata và audit log. Có thể xác định:

- User, group, service account và workload identity.
- Principal ID, role và quyền được gán.
- Resource hoặc scope mà danh tính có thể truy cập.
- Người bảo trợ, ứng dụng liên quan và thời điểm sử dụng.
- Ngày tạo, thời hạn và trạng thái credential.

Chỉ đọc metadata được cấp quyền. Không đưa giá trị token, mật khẩu, private key hoặc secret vào báo cáo. Nếu phát hiện credential không có Owner hoặc quyền quá rộng, ghi nhận định danh và chuyển tới nhóm IAM hoặc Asset Owner theo quy trình.

### 5.6. Endpoint, thiết bị và workload

Kết hợp EDR, MDM, hệ thống quản lý máy chủ, Kubernetes inventory, hypervisor và cloud inventory. Đối chiếu hostname, device ID, agent status, OS, workload, namespace, image, owner và môi trường.

Một thiết bị không xuất hiện trong EDR có thể đang tắt, mất kết nối hoặc chưa được cài agent. Không kết luận thiết bị không tồn tại chỉ từ một nguồn. Ghi nhận phạm vi bao phủ của từng công cụ.

### 5.7. Repository và chuỗi cung ứng

Kết hợp source control, package registry, artifact registry, CI/CD và manifest triển khai để xác định:

- Repository và nhóm duy trì.
- Branch, pipeline và runner đang hoạt động.
- Artifact hoặc image đang được triển khai.
- Dependency và nguồn tải.
- Danh tính có quyền build, publish hoặc deploy.
- Quan hệ tới dịch vụ production và staging.

Một repository cũ vẫn có thể cung cấp artifact cho hệ thống đang chạy. Cần truy vết từ workload về image, image về pipeline và pipeline về repository trước khi đánh dấu tài sản là không còn sử dụng.

### 5.8. SaaS và nhà cung cấp

Nguồn thụ động có thể gồm procurement, hợp đồng, SSO app catalog, OAuth consent inventory, log đăng nhập và danh sách vendor. Ghi lại nhà cung cấp, dịch vụ, đơn vị sử dụng, tài khoản quản trị, loại dữ liệu được chia sẻ, tích hợp và đầu mối nội bộ.

Discovery đối với hạ tầng do nhà cung cấp vận hành phải tuân theo điều khoản và phê duyệt của bên sở hữu. Có thể rà soát cấu hình tích hợp phía tổ chức kiểm soát mà không thực hiện kiểm tra chủ động trên hạ tầng nhà cung cấp khi chưa có quyền riêng.

## 6. Chọn công cụ và cấu hình discovery

Công cụ nên được chọn theo câu hỏi cần trả lời, dữ liệu được phép truy cập và mức tác động chấp nhận được.

| Nhu cầu | Nhóm công cụ hoặc nguồn phù hợp | Kiểm soát cần chú ý |
|---|---|---|
| Tài sản cloud | Cloud asset inventory, API quản trị chỉ đọc, CSPM | Account/region được duyệt, quyền chỉ đọc, giới hạn dữ liệu |
| Domain và DNS | DNS inventory, certificate management, DNS query tools | Zone/hostname được duyệt, resolver, thời điểm |
| IP và dịch vụ | IPAM, flow logs, network scanner được cấu hình giới hạn | Allowlist IP, cổng, rate, concurrency, cửa sổ |
| API | API gateway inventory, service mesh, OpenAPI catalog | Hostname, version, method, endpoint và tài khoản |
| Danh tính | IAM inventory, IdP reports, access review | Chỉ đọc metadata, không xuất secret |
| Endpoint và workload | EDR, MDM, Kubernetes API, asset management | Phạm vi tenant/cluster, quyền đọc và dữ liệu cá nhân |
| Repository và pipeline | Source control API, CI/CD inventory, registry | Repository và tổ chức được duyệt, không lộ secret |
| SaaS | SSO, procurement, OAuth app inventory | Quyền truy cập dữ liệu và ranh giới nhà cung cấp |

Trước khi chạy công cụ, kiểm tra:

- Tài khoản và quyền được cấp có đúng mục tiêu không.
- Danh sách mục tiêu có được tải từ nguồn có phiên bản không.
- Có giới hạn thời gian, tốc độ và số kết nối đồng thời không.
- Công cụ có tự theo redirect hoặc khám phá mục tiêu liên quan không.
- Có cơ chế dừng ngay và lưu log khi phát hiện ngoài phạm vi không.
- Kết quả có chứa dữ liệu nhạy cảm hoặc secret cần được lọc không.
- Phiên bản công cụ và cấu hình có được ghi lại để tái lập không.

Không bật các tính năng khai thác, kiểm tra mật khẩu, brute force, fuzzing tải cao hoặc kiểm thử từ chối dịch vụ trong một hoạt động discovery cơ bản. Nếu một phương pháp có thể làm thay đổi trạng thái hệ thống hoặc tạo tải đáng kể, cần đánh giá và phê duyệt riêng.

## 7. Kiểm soát lưu lượng và tác động

Discovery chủ động có thể tạo log, cảnh báo, kết nối và tải. Cần giới hạn hoạt động để tránh làm ảnh hưởng dịch vụ hoặc gây nhầm lẫn với sự cố thật.

### 7.1. Rate limit và concurrency

Xác định tốc độ yêu cầu và số kết nối đồng thời theo khả năng hệ thống và yêu cầu của chủ sở hữu. Bắt đầu với mức thấp trong môi trường thử nghiệm hoặc cửa sổ đã duyệt. Không tự tăng tốc khi công cụ chạy chậm.

Các giới hạn cần ghi rõ:

- Yêu cầu mỗi giây hoặc mỗi phút.
- Số kết nối đồng thời tối đa.
- Timeout và số lần retry.
- Tổng thời gian cho mỗi mục tiêu.
- Giới hạn số lượng endpoint, cổng hoặc bản ghi.
- Kích thước phản hồi và dung lượng lưu kết quả.

Retry tự động có thể làm tăng tải khi dịch vụ đang lỗi. Cấu hình retry có giới hạn và dừng khi xuất hiện lỗi hoặc độ trễ vượt ngưỡng đã thống nhất.

### 7.2. Cửa sổ thực hiện và phối hợp vận hành

Ghi ngày, giờ, múi giờ, nguồn thực hiện và người giám sát. Thông báo cho đội vận hành khi quy trình yêu cầu để họ nhận diện lưu lượng discovery và theo dõi sức khỏe dịch vụ.

Nếu kiểm tra nhiều môi trường, tách từng cửa sổ và danh sách mục tiêu. Không dùng cấu hình staging cho production nếu chưa có phê duyệt riêng.

### 7.3. Theo dõi sức khỏe dịch vụ

Trong thời gian thực hiện, theo dõi:

- Tỷ lệ lỗi HTTP hoặc lỗi kết nối.
- Độ trễ và thời gian phản hồi.
- CPU, memory và network utilization nếu có quyền truy cập.
- Số lượng kết nối và hàng đợi.
- Cảnh báo từ SOC, WAF, IDS/IPS và hệ thống giám sát.
- Phản hồi từ đầu mối vận hành.

Nếu xuất hiện suy giảm dịch vụ, tăng đột biến lỗi hoặc cảnh báo ngoài dự kiến, dừng hoạt động liên quan và thông báo theo RoE.

### 7.4. Điều kiện dừng

Các điều kiện dừng cần được xác định trước, ví dụ:

- Phát hiện request đi tới hostname, IP hoặc tài khoản ngoài allowlist.
- DNS alias hoặc redirect dẫn tới tài sản chưa được phê duyệt.
- Tốc độ lỗi, độ trễ hoặc tải vượt ngưỡng đã thống nhất.
- Công cụ phát sinh hành động ghi hoặc thay đổi trạng thái ngoài kế hoạch.
- Kết quả trả về chứa dữ liệu thật hoặc secret ngoài nhu cầu.
- Hết cửa sổ discovery hoặc mất liên lạc với người giám sát.
- Chủ sở hữu hoặc đội vận hành yêu cầu dừng.

Khi dừng, ngừng các tác vụ liên quan, lưu trạng thái và log tối thiểu, thông báo cho đầu mối và chỉ tiếp tục sau khi điều kiện được xử lý và quyền thực hiện được xác nhận lại.

## 8. Xác minh và chuẩn hóa kết quả

Kết quả từ discovery thường có nhiễu. Một hostname có thể xuất hiện ở nhiều nguồn; một IP có thể được dùng chung; một dịch vụ có thể thay đổi địa chỉ; một tài nguyên cloud có thể có nhiều tên hiển thị.

### 8.1. Chuẩn hóa định danh

Ưu tiên định danh ổn định:

- Cloud resource: provider, account, region và resource ID.
- Hostname: FQDN chuẩn hóa, DNS zone và thời điểm phân giải.
- IP: địa chỉ, nguồn cấp phát và thời gian quan sát.
- API: hostname, version, method, path và environment.
- Identity: immutable principal ID, issuer và tenant.
- Repository: tổ chức, repository ID và URL chuẩn.
- Workload: cluster, namespace, workload ID và image digest.

Giữ lại giá trị gốc cùng giá trị chuẩn hóa để có thể truy ngược nguồn. Không gộp hai tài sản chỉ vì tên giống nhau.

### 8.2. Đối chiếu nguồn

Kết hợp ít nhất hai nguồn phù hợp khi xác minh tài sản quan trọng. Ví dụ, đối chiếu cloud inventory với IaC; DNS với service catalog; API gateway với repository; IAM với workload manifest.

Ghi rõ nguồn xác nhận, nguồn mâu thuẫn, thời điểm và phạm vi bao phủ. Nếu CMDB ghi một máy chủ đã retired nhưng EDR và cloud inventory cho thấy nó vẫn hoạt động, giữ trạng thái cần xác minh và chuyển cho Owner.

### 8.3. Xác định chủ sở hữu và trạng thái

Mỗi tài sản cần có Owner hoặc nhóm chịu trách nhiệm điều tra. Trạng thái có thể gồm:

- Confirmed: đã xác minh danh tính và quyền sở hữu.
- Candidate: có chủ sở hữu dự kiến nhưng chưa xác nhận.
- Unknown: chưa xác định được.
- Orphaned: từng có Owner nhưng hiện không có đầu mối.
- Third-party: do nhà cung cấp vận hành, có Owner nội bộ quản lý quan hệ.
- Out of scope: đã xác định không thuộc phạm vi discovery này.
- False positive: dấu hiệu không phải tài sản độc lập theo tiêu chí đã xác minh.

Trạng thái scope và trạng thái inventory nên được ghi riêng. Một tài sản có thể hợp lệ trong inventory nhưng nằm ngoài scope của hoạt động discovery hiện tại.

### 8.4. Ghi nhận độ tin cậy

Đánh giá độ tin cậy dựa trên nguồn có thẩm quyền, tính mới, định danh cụ thể và sự nhất quán. Không xem nhiều dashboard dùng cùng một API là nhiều nguồn độc lập.

Nếu bằng chứng mâu thuẫn, lưu cả hai kết quả và giao người điều tra tiếp. Tránh tự chọn kết quả thuận tiện để đóng phát hiện.

## 9. Ghi nhận phát hiện và bằng chứng

Một bản ghi discovery cần đủ thông tin để tái hiện kết quả và giao việc cho đúng nhóm. Nên bao gồm:

| Trường | Nội dung |
|---|---|
| Discovery run ID | Mã duy nhất của lần chạy |
| Scope version | Phiên bản phạm vi và thời hạn hiệu lực |
| Target identifier | Hostname, IP, resource ID, API hoặc principal |
| Asset type | Loại tài sản |
| Source | Nguồn thụ động hoặc công cụ chủ động |
| Method | Loại truy vấn hoặc phương pháp thu thập |
| Timestamp | Thời điểm, múi giờ và thời gian hoàn tất |
| Source identity | Máy, IP, tài khoản hoặc role thực hiện |
| Environment | Production, staging, development hoặc sandbox |
| Result | Dữ liệu quan sát được và trạng thái |
| Evidence reference | Vị trí log hoặc artifact được kiểm soát |
| Confidence | Độ tin cậy và lý do |
| Owner | Asset Owner hoặc nhóm đang xác minh |
| Scope status | In scope, out of scope, conditional hoặc unknown |
| Next action | Register, verify, monitor, restrict hoặc escalate |

Bằng chứng nên tối thiểu và có thể truy vết. Lưu thời điểm, mục tiêu, loại yêu cầu, mã phản hồi và tham chiếu log khi đủ để chứng minh. Che hoặc loại bỏ token, cookie, password, private key, dữ liệu cá nhân và nội dung dữ liệu nghiệp vụ không cần thiết.

Không đưa toàn bộ response hoặc bản dump dữ liệu vào inventory nếu metadata là đủ. Quy định nơi lưu, quyền truy cập và thời hạn lưu bằng chứng theo chính sách của tổ chức.

## 10. Ví dụ: discovery có kiểm soát cho môi trường staging

Một nhóm bảo mật cần cập nhật inventory của một ứng dụng staging gồm hai hostname, một API gateway và một subnet thử nghiệm. Chủ sở hữu đã phê duyệt discovery trong một cửa sổ cụ thể, chỉ cho phép truy vấn DNS, kiểm tra TCP connect trên danh sách cổng đã thống nhất và gửi HTTP GET tới endpoint health.

Kế hoạch có thể được ghi như sau:

| Thành phần | Giới hạn đã duyệt |
|---|---|
| Mục tiêu | Cập nhật hostname, dịch vụ và API health trong staging |
| Domain | Hai hostname đầy đủ được ghi trong allowlist |
| Mạng | Một subnet staging cụ thể, có danh sách IP loại trừ |
| API | Một endpoint GET health đã xác minh |
| Nguồn | VPN và IP máy discovery đã đăng ký |
| Tài khoản | Role đọc metadata, không có quyền ghi |
| Phương pháp | DNS query, TCP connect giới hạn và HTTP GET |
| Tốc độ | Thấp, một kết nối đồng thời |
| Thời gian | Cửa sổ đã ghi trong phê duyệt, theo múi giờ địa phương |
| Ngoài phạm vi | Production, hạ tầng đối tác, kiểm thử tải và khai thác |
| Điều kiện dừng | Redirect ngoài scope, lỗi dịch vụ tăng hoặc phát hiện dữ liệu thật |

Quy trình thực hiện:

1. Tải phiên bản allowlist và denylist đã được phê duyệt.
2. Kiểm tra nguồn thực hiện, tài khoản, thời gian và cấu hình giới hạn.
3. Thu thập DNS và cloud metadata thụ động trước để có danh sách đối chiếu.
4. Chạy truy vấn chủ động theo từng nhóm mục tiêu đã duyệt.
5. Theo dõi lỗi và sức khỏe dịch vụ trong suốt cửa sổ.
6. Chuẩn hóa kết quả, loại trùng và đối chiếu service catalog.
7. Gán các hostname hoặc dịch vụ mới cho Owner xác minh.
8. Lưu run ID, cấu hình, log và ngoại lệ.
9. Dừng công cụ, xác nhận không còn tác vụ chạy và cập nhật inventory.

Nếu hostname trả về redirect tới một miền do nhà cung cấp vận hành, nhóm không tiếp tục kiểm tra miền đó. Ghi nhận quan hệ redirect, lưu bằng chứng và hỏi chủ sở hữu liệu có cần phê duyệt riêng. Nếu endpoint health trả về nội dung chứa dữ liệu nhạy cảm ngoài dự kiến, dừng yêu cầu liên quan và báo đầu mối theo RoE.

## 11. Mẫu kế hoạch discovery

Mẫu dưới đây giúp chuẩn hóa thông tin trước khi chạy. Các giá trị chỉ minh họa; kế hoạch thực tế phải khớp văn bản ủy quyền đang có hiệu lực.

### 11.1. Bản mô tả

| Trường | Nội dung cần điền |
|---|---|
| Run ID | Mã hoạt động |
| Mục tiêu | Câu hỏi discovery cần trả lời |
| Scope reference | Mã và phiên bản phê duyệt |
| Owner phê duyệt | Người có thẩm quyền và đầu mối vận hành |
| In-scope targets | Danh sách hostname, IP, account, resource hoặc endpoint |
| Exclusions | Mục tiêu bị loại trừ |
| Sources | Cloud, DNS, CMDB, IAM, log hoặc công cụ |
| Methods | Passive, DNS query, TCP connect, HTTP metadata... |
| Source identity | IP, VPN, tài khoản và role |
| Limits | Rate, concurrency, timeout, retry và kích thước dữ liệu |
| Schedule | Ngày, giờ, múi giờ và thời hạn |
| Stop conditions | Ngưỡng lỗi, redirect, ngoài scope và yêu cầu dừng |
| Evidence | Log, metadata, tham chiếu và thời hạn lưu |
| Owner assignment | Nhóm tiếp nhận tài sản mới |
| Approval status | Người phê duyệt, thời điểm và trạng thái |

### 11.2. Bản ghi YAML minh họa

~~~yaml
discovery_run:
  id: DISC-STAGING-2026-008
  objective: update_staging_asset_inventory
  scope:
    reference: SEC-SCOPE-2026-021
    version: 2
    approved: true
    valid_until: "2026-11-30T17:00:00+07:00"
  environment: staging
  targets:
    allowlist:
      - api-staging.example.internal
      - web-staging.example.internal
      - 10.20.30.0/28
    denylist:
      - production_environment
      - third_party_infrastructure
  source:
    network: approved_test_vpn
    identity: discovery_readonly_role
  methods:
    passive:
      - cloud_inventory_read
      - dns_inventory_read
      - service_catalog_read
    active:
      - dns_query
      - tcp_connect_check
      - http_get_health
  limits:
    request_rate: low
    concurrency: 1
    timeout_seconds: 5
    retries: 1
  schedule:
    timezone: Asia/Ho_Chi_Minh
    start: "2026-11-29T09:00:00+07:00"
    end: "2026-11-29T11:00:00+07:00"
  stop_conditions:
    - out_of_scope_redirect
    - service_degradation
    - unexpected_sensitive_data
    - authorization_window_expired
  evidence:
    store_run_log: true
    redact_secrets: true
    capture_response_body: false
  assignment:
    owner_team: platform_security
    unresolved_asset_queue: attack_surface_inventory
  result:
    status: planned
    discovered_assets: 0
    unresolved_findings: 0
~~~

Ví dụ này không thay thế văn bản ủy quyền. Dải mạng, hostname, tài khoản, phương pháp và thời gian phải được thay bằng giá trị đã xác minh. Đặc biệt, không suy ra rằng một dải CIDR được phép chỉ vì một phần của nó xuất hiện trong tài liệu kiến trúc.

## 12. Duy trì inventory qua các vòng discovery

Một lần discovery chỉ phản ánh trạng thái tại thời điểm thu thập. Cần duy trì lịch chạy phù hợp với mức thay đổi và mức quan trọng của từng tài sản.

Có thể tổ chức theo nhịp:

- Khi tạo mới: cập nhật inventory từ pipeline, cloud API hoặc service catalog.
- Khi thay đổi: chạy đối chiếu sau thay đổi domain, endpoint, role, network hoặc workload.
- Theo lịch: rà soát định kỳ các lớp tài sản có tốc độ thay đổi cao.
- Sau sự cố: kiểm tra lại phạm vi liên quan theo phê duyệt của hoạt động ứng phó.
- Trước khi ngừng dịch vụ: discovery và đối chiếu phụ thuộc để tránh bỏ sót endpoint, danh tính hoặc bản sao dữ liệu.

Nên lưu snapshot hoặc phiên bản inventory theo thời điểm. So sánh hai lần chạy để tìm:

- Tài sản mới xuất hiện.
- Tài sản biến mất hoặc không còn phản hồi.
- Endpoint hoặc cổng mới.
- Thay đổi Owner, tag, role hoặc policy.
- Thay đổi DNS, chứng thư và đích kết nối.
- Repository, image hoặc pipeline mới được triển khai.
- Tài sản chưa xác minh tồn tại quá thời hạn.

Tài sản biến mất khỏi một nguồn không có nghĩa đã được decommission. Có thể công cụ ngừng thu thập, agent bị mất kết nối hoặc tài nguyên chuyển sang tài khoản khác. Chỉ cập nhật trạng thái retired khi có bằng chứng và xác nhận phù hợp.

## 13. Chỉ số đánh giá chất lượng discovery

Các chỉ số cần phản ánh độ bao phủ, chất lượng dữ liệu và mức tuân thủ phạm vi, không chỉ số lượng tài sản phát hiện.

| Chỉ số | Ý nghĩa |
|---|---|
| Asset source coverage | Tỷ lệ nguồn tài sản quan trọng đã được kết nối và đồng bộ |
| Scope compliance | Tỷ lệ request hoặc mục tiêu discovery khớp phạm vi đã duyệt |
| Inventory reconciliation rate | Tỷ lệ kết quả đã được đối chiếu với inventory |
| Owner assignment rate | Tỷ lệ tài sản mới có Owner hoặc nhóm tiếp nhận |
| Unknown asset age | Thời gian tài sản chưa xác minh còn tồn tại |
| Duplicate rate | Tỷ lệ bản ghi trùng lặp sau chuẩn hóa |
| False-positive rate | Tỷ lệ dấu hiệu được xác minh là false positive |
| Discovery freshness | Thời gian từ lần thu thập gần nhất tới hiện tại |
| Service impact events | Số sự kiện ảnh hưởng dịch vụ trong discovery |
| Evidence completeness | Tỷ lệ bản ghi có nguồn, thời điểm, phương pháp và bằng chứng |

Cần định nghĩa cách tính, mẫu số và cửa sổ thời gian. Ví dụ, Scope compliance có thể đo số request chủ động nằm trong allowlist chia cho tổng request chủ động; với discovery thụ động, đo phạm vi account, zone hoặc nguồn được truy cập so với danh sách đã duyệt.

Nếu một vòng discovery không phát hiện tài sản mới, điều đó không tự chứng minh inventory đầy đủ. Hãy kiểm tra phạm vi nguồn, trạng thái collector, lỗi xác thực, độ mới dữ liệu và tỷ lệ tài sản được đối chiếu.

## 14. Sai lầm thường gặp

**Chạy công cụ trước khi chuẩn hóa scope.** Một danh sách hostname hoặc CIDR không rõ chủ sở hữu có thể khiến truy vấn đi tới tài sản ngoài phạm vi. Chuyển phê duyệt thành allowlist cụ thể trước khi chạy.

**Dùng discovery chủ động cho mọi mục tiêu.** Nhiều câu hỏi có thể được trả lời bằng cloud inventory, DNS, CMDB hoặc log. Chọn phương pháp ít tác động đáp ứng được mục tiêu.

**Quét quá rộng hoặc quá nhanh.** Tốc độ cao, nhiều kết nối đồng thời và retry không giới hạn có thể tạo tải hoặc cảnh báo. Thiết lập giới hạn và theo dõi sức khỏe dịch vụ.

**Tự động theo redirect và alias.** Một hostname trong scope có thể dẫn tới CDN hoặc nhà cung cấp. Ghi nhận quan hệ và xác minh quyền trước khi mở rộng.

**Nhầm kết quả kỹ thuật với quyền sở hữu.** IP phản hồi hoặc cổng mở không chứng minh tài sản thuộc tổ chức. Đối chiếu account, DNS, IPAM và chủ sở hữu.

**Lưu toàn bộ dữ liệu phản hồi.** Response có thể chứa token, cookie hoặc dữ liệu cá nhân. Chỉ lưu metadata và bằng chứng tối thiểu, che dữ liệu nhạy cảm.

**Coi tài sản không phản hồi là đã ngừng.** Firewall, routing, thời điểm và giới hạn công cụ có thể làm kết quả không đầy đủ. Ghi trạng thái không xác định và xác minh bằng nguồn khác.

**Không lưu cấu hình và phiên bản công cụ.** Nếu không có run ID, scope version và cấu hình, nhóm khó tái hiện hoặc giải thích kết quả. Ghi lại thông tin thực thi cần thiết.

**Không cập nhật inventory sau discovery.** Kết quả nằm trong báo cáo riêng sẽ nhanh chóng lỗi thời. Đưa tài sản, Owner, quan hệ và trạng thái vào nguồn inventory chính thức.

## 15. Quy trình vận hành có thể áp dụng

Một vòng discovery có kiểm soát có thể thực hiện theo trình tự:

1. Xác định mục tiêu và câu hỏi cần trả lời.
2. Đọc văn bản ủy quyền và xác nhận phạm vi, thời hạn, hành động được phép.
3. Lập allowlist, denylist và danh sách mục tiêu cần xác minh.
4. Chọn nguồn thụ động trước; chỉ bổ sung phương pháp chủ động khi cần và đã được duyệt.
5. Xác định nguồn thực hiện, tài khoản, công cụ, phiên bản và cấu hình.
6. Đặt rate limit, concurrency, timeout, retry, cửa sổ và điều kiện dừng.
7. Thông báo và phối hợp với chủ sở hữu cùng đội vận hành theo RoE.
8. Chạy discovery theo từng nhóm mục tiêu, theo dõi sức khỏe và lưu log.
9. Chuẩn hóa, đối chiếu, loại trùng và đánh giá độ tin cậy.
10. Gán Owner, trạng thái, mức ưu tiên và người xử lý cho tài sản mới.
11. Xác minh ngoại lệ, dừng tác vụ và lưu bằng chứng kết thúc.
12. Cập nhật inventory, báo cáo mức bao phủ và lên lịch rà soát tiếp theo.

Kết quả tối thiểu nên gồm kế hoạch discovery đã duyệt, phiên bản scope, danh sách mục tiêu, cấu hình công cụ, log thực thi, danh sách tài sản mới và thay đổi, các phát hiện chưa xác minh, Owner tiếp nhận và bằng chứng xác nhận. Các đầu ra này giúp tổ chức tái lập hoạt động, đánh giá mức bao phủ và theo dõi thay đổi của bề mặt tấn công.

## Kết luận

Discovery trong phạm vi cho phép giúp tổ chức nhận diện tài sản và điểm truy cập bằng một quy trình có mục tiêu, giới hạn và bằng chứng rõ ràng. Hãy bắt đầu từ văn bản ủy quyền, xác định chính xác mục tiêu và nguồn thực hiện, ưu tiên dữ liệu thụ động, giới hạn mọi truy vấn chủ động, theo dõi tác động và dừng khi vượt ranh giới. Sau khi thu thập, cần chuẩn hóa định danh, đối chiếu nhiều nguồn, gán Owner và cập nhật inventory. Khi discovery được gắn với quy trình thay đổi và rà soát định kỳ, tổ chức có thể phát hiện tài sản mới sớm hơn, giảm khoảng trống inventory và kiểm soát bề mặt tấn công một cách nhất quán.
