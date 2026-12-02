# Inventory tài sản

Inventory tài sản là danh mục có cấu trúc về những thành phần mà tổ chức sở hữu, vận hành, sử dụng hoặc chịu trách nhiệm bảo vệ. Trong quản lý attack surface, inventory cho biết môi trường có những gì, tài sản nằm ở đâu, ai chịu trách nhiệm, đang phơi lộ như thế nào, xử lý dữ liệu gì và phụ thuộc vào thành phần nào. Đây là cơ sở để xác định phạm vi bảo mật, tìm điểm vào, phân tích đường tấn công và giao đúng người xử lý phát hiện.

Một danh sách chỉ có tên máy chủ và địa chỉ IP chưa phải là inventory đầy đủ. Môi trường hiện đại còn có API, tên miền, tài khoản và vai trò, workload identity, dịch vụ cloud, container, kho dữ liệu, repository, package, pipeline, SaaS và kết nối nhà cung cấp. Nhiều tài sản tồn tại trong thời gian ngắn hoặc được tạo tự động; một số tài sản không do nhóm hạ tầng trực tiếp quản lý nhưng vẫn có thể mở đường đến dữ liệu hoặc hệ thống của tổ chức.

Inventory có giá trị khi dữ liệu đủ chính xác để trả lời các câu hỏi vận hành: tài sản nào đang hoạt động, ai chịu trách nhiệm, tài sản có quan trọng đến đâu, ai hoặc hệ thống nào có thể truy cập, nó kết nối với những gì và cần làm gì khi phát hiện rủi ro. Mục tiêu không phải thu thập càng nhiều trường càng tốt, mà là duy trì một bức tranh có thể kiểm chứng và dùng được để ra quyết định.

## 1. Inventory tài sản phục vụ quản lý attack surface

Inventory tài sản có bốn mục đích bảo mật chính:

1. **Xác định phạm vi:** biết hệ thống, môi trường, account, tenant, domain, ứng dụng và nhà cung cấp nào thuộc phạm vi cần bảo vệ hoặc kiểm thử.
2. **Hiểu khả năng tiếp cận:** biết tài sản có thể được truy cập từ Internet, mạng nội bộ, VPN, workload, danh tính hay quy trình tự động nào.
3. **Đánh giá hậu quả:** hiểu tài sản xử lý dữ liệu gì, hỗ trợ quy trình kinh doanh nào và có quyền gì đối với thành phần khác.
4. **Giao trách nhiệm:** xác định người chịu trách nhiệm kinh doanh, nhóm vận hành và đầu mối xử lý khi cần gia cố, điều tra hoặc ngừng tài sản.

Inventory là một đầu vào của quản lý rủi ro, không phải kết luận rằng tài sản an toàn. Một máy chủ có đầy đủ thông tin vẫn có thể cấu hình sai; một API không xuất hiện trong danh mục vẫn có thể đang công khai. Cần kết hợp inventory với kiểm tra cấu hình, giám sát, rà soát quyền và kiểm thử có phạm vi.

### Phân biệt tài sản, thành phần và bản ghi

- **Tài sản (asset):** đối tượng có giá trị hoặc có thể tạo ra rủi ro cho tổ chức, chẳng hạn một ứng dụng, cơ sở dữ liệu, tài khoản cloud, domain hay repository.
- **Thành phần (component):** phần cấu thành hoặc thực thi một tài sản, chẳng hạn container, pod, API route, thư viện hoặc worker.
- **Bản ghi inventory:** thông tin mô tả tài sản tại một thời điểm, kèm nguồn dữ liệu và bằng chứng quan sát.

Một ứng dụng có thể gồm nhiều dịch vụ, API, workload và kho dữ liệu. Tùy mục tiêu quản lý, inventory có thể lưu ứng dụng như một tài sản cấp cao rồi liên kết đến các thành phần kỹ thuật. Tránh tạo nhiều bản ghi trùng nhau cho cùng một đối tượng chỉ vì các công cụ gọi nó bằng tên khác nhau.

## 2. Xác định phạm vi kiểm kê

Trước khi thu thập dữ liệu, hãy xác định ranh giới tổ chức và kỹ thuật của inventory. Nếu phạm vi mơ hồ, nhóm có thể bỏ sót tài sản do đơn vị khác tạo ra hoặc đưa nhầm hệ thống của bên thứ ba vào danh mục.

Phạm vi thường cần làm rõ:

- **Tổ chức:** công ty, đơn vị, nhóm sản phẩm, nhóm vận hành, công ty con hoặc đơn vị được ủy quyền.
- **Môi trường:** production, staging, development, sandbox, disaster recovery và môi trường thử nghiệm tạm thời.
- **Nền tảng:** cloud account, subscription, project, region, cluster, data center, mạng và nền tảng SaaS.
- **Tên miền và ứng dụng:** domain, subdomain, website, mobile backend, API, webhook và endpoint quản trị.
- **Danh tính:** người dùng, nhóm, tài khoản đặc quyền, service account, workload identity, ứng dụng SSO và credential liên quan.
- **Dữ liệu:** cơ sở dữ liệu, object storage, backup, hàng đợi, kho phân tích, dữ liệu log và nơi chia sẻ dữ liệu.
- **Phát triển và chuỗi cung ứng:** repository, package registry, dependency, build runner, artifact, pipeline và hệ thống phát hành.
- **Bên thứ ba:** nhà cung cấp, SaaS, dịch vụ hỗ trợ, kết nối đối tác và thành phần được thuê ngoài.

Hãy ghi rõ những gì nằm trong phạm vi, những gì được theo dõi như phụ thuộc bên ngoài và những gì bị loại trừ. Với tài sản bên thứ ba, vẫn cần ghi nhận mối quan hệ, dữ liệu được chia sẻ, quyền truy cập và đầu mối liên hệ, dù tổ chức không trực tiếp quản trị hạ tầng của họ.

## 3. Những nhóm tài sản cần có trong inventory

| Nhóm | Ví dụ | Thông tin bảo mật cần biết |
|---|---|---|
| Ứng dụng và dịch vụ | Web app, mobile backend, microservice, worker | Chủ sở hữu, môi trường, chức năng, giao diện, dữ liệu và phụ thuộc |
| API và endpoint | API gateway, REST/GraphQL, webhook, route quản trị | Host, route, phương thức, xác thực, phân quyền, caller và trạng thái công khai |
| Cloud và hạ tầng | Account, VM, container, Kubernetes, serverless, load balancer | Vị trí, cấu hình mạng, exposure, IAM, image và trạng thái vận hành |
| Mạng và tên miền | IP, subnet, DNS zone, domain, VPN, firewall, certificate | Vùng mạng, luồng được phép, chủ sở hữu, thời hạn và điểm kết nối |
| Danh tính và quyền | User, group, role, service principal, workload identity | Chủ thể, quyền hiệu lực, phạm vi, credential, MFA và quan hệ tin cậy |
| Dữ liệu và lưu trữ | Database, bucket, file share, backup, queue, data lake | Chủ dữ liệu, phân loại, vị trí, quyền truy cập, mã hóa và lưu giữ |
| Mã nguồn và chuỗi cung ứng | Repository, dependency, package, image, artifact | Maintainer, nguồn gốc, quy trình review, phiên bản và quyền phát hành |
| Công cụ vận hành | CI/CD, monitoring, ticketing, remote support, secrets manager | Người dùng, quyền tích hợp, secret được cấp và khả năng tác động production |
| SaaS và nhà cung cấp | CRM, support portal, analytics, payment gateway | Dữ liệu chia sẻ, danh tính liên kết, quyền nhà cung cấp, hợp đồng và đầu mối |
| Thiết bị và điểm cuối | Laptop quản trị, máy chủ vật lý, thiết bị mạng | Người hoặc nhóm quản lý, trạng thái bảo vệ, vị trí và quyền truy cập |

Không phải tổ chức nào cũng cần quản lý tất cả nhóm trong cùng một hệ thống. Điều quan trọng là có thể tìm thấy nguồn inventory có thẩm quyền cho từng nhóm và liên kết chúng đủ tốt để hiểu các quan hệ ảnh hưởng đến bảo mật.

### Tài sản tĩnh và tài sản biến động nhanh

Máy chủ vật lý, domain và một số hệ thống lõi có vòng đời dài. Ngược lại, container, pod, function, build runner, môi trường preview và tài nguyên autoscaling có thể xuất hiện rồi biến mất trong vài phút. Nếu chỉ kiểm kê thủ công hàng quý, nhóm sẽ không nhìn thấy các tài sản ngắn hạn.

Với tài sản biến động nhanh, nên thu thập sự kiện tạo, cập nhật và xóa từ control plane, orchestrator hoặc pipeline. Có thể lưu bản ghi cấp workload và liên kết nó với dịch vụ hoặc deployment cấp cao để tránh phải quản lý thủ công từng instance. Dù tài sản đã bị xóa, vẫn có thể cần giữ lại lịch sử tối thiểu để điều tra thay đổi hoặc truy vết sự cố theo chính sách lưu trữ.

## 4. Thiết kế bản ghi inventory hữu ích

Mỗi tài sản nên có một định danh ổn định và những trường đủ để trả lời câu hỏi quản trị. Một mô hình thực tế có thể chia thành các nhóm sau:

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Asset ID, tên chuẩn, loại tài sản, ID nền tảng | Phân biệt tài sản và đối chiếu giữa các nguồn |
| Phân cấp | Ứng dụng cha, dịch vụ, sản phẩm, đơn vị | Hiểu tài sản thuộc hệ thống nào |
| Trách nhiệm | Business owner, technical owner, nhóm vận hành, đầu mối hỗ trợ | Giao quyết định và xử lý |
| Vị trí | Account/project, tenant, region, môi trường, mạng | Xác định phạm vi và ngữ cảnh triển khai |
| Trạng thái | Được đề xuất, đang hoạt động, tạm dừng, ngừng sử dụng, đã xóa | Theo dõi vòng đời |
| Exposure | Public, private, restricted, internal hoặc chưa xác định; điểm vào | Hiểu khả năng tiếp cận |
| Danh tính và quyền | Cơ chế xác thực, role, quyền hiệu lực, trust relationship | Đánh giá khả năng lạm dụng quyền |
| Dữ liệu | Phân loại dữ liệu, chủ dữ liệu, vị trí lưu và truyền | Đánh giá tác động nếu bị truy cập trái phép |
| Phụ thuộc | Caller, callee, database, storage, nhà cung cấp, pipeline | Dựng bản đồ quan hệ và đường tấn công |
| Nguồn dữ liệu | Hệ thống phát hiện, ID bản ghi nguồn, thời điểm quan sát | Đánh giá độ tin cậy và độ mới |
| Quản trị | Ngày rà soát, ngoại lệ, thời hạn, trạng thái khắc phục | Theo dõi trách nhiệm và thay đổi |

Không phải trường nào cũng áp dụng cho mọi loại tài sản. Ví dụ, `route` phù hợp với API nhưng không cần cho một tài khoản người dùng; `data_classification` quan trọng với database hoặc bucket nhưng có thể được kế thừa từ ứng dụng cha nếu tài sản không trực tiếp xử lý dữ liệu. Hãy dùng mô hình chung có các trường cốt lõi và phần mở rộng theo loại tài sản.

Ví dụ bản ghi cho một API production:

```yaml
asset_id: api-orders-prod
name: Orders API
asset_type: api_service
parent_service: commerce-platform
environment: production
location:
  cloud_account: commerce-prod
  region: ap-southeast-1
ownership:
  business_owner: commerce-product
  technical_owner: commerce-platform
  operations_team: platform-oncall
lifecycle_status: active
exposure:
  scope: internet
  entry_points:
    - https://api.example.com/v1/orders
identity:
  authentication: oauth2
  authorization: per-customer-resource
data:
  classification: confidential
dependencies:
  - orders-database-prod
  - orders-worker-prod
discovery:
  source: api-gateway-inventory
  observed_at: 2026-11-28T09:00:00Z
review:
  next_review: 2027-02-28
```

Đây là ví dụ minh họa. Trong hệ thống thực tế, cần chuẩn hóa tên trường, múi giờ, giá trị trạng thái, định danh nguồn và cách tham chiếu đến chủ sở hữu. Không lưu mật khẩu, private key, access token hoặc secret trong inventory; chỉ lưu tham chiếu đến hệ thống quản lý bí mật nếu cần.

## 5. Xác định chủ sở hữu và trách nhiệm

Một tài sản không có chủ sở hữu rõ ràng thường khó được rà soát, vá lỗi hoặc ngừng đúng cách. Tuy nhiên, khái niệm “owner” có thể mang nhiều nghĩa. Nên phân biệt trách nhiệm kinh doanh với trách nhiệm kỹ thuật và vận hành.

- **Business owner:** chịu trách nhiệm về mục đích, giá trị, mức độ quan trọng và quyết định nghiệp vụ liên quan đến tài sản.
- **Technical owner:** hiểu kiến trúc và chịu trách nhiệm kỹ thuật về cấu hình, tích hợp, thay đổi và khắc phục.
- **Operations owner:** theo dõi vận hành, cảnh báo, backup, khôi phục và hỗ trợ sự cố.
- **Data owner hoặc data steward:** xác định mục đích sử dụng, phân loại, quyền truy cập và yêu cầu lưu giữ dữ liệu.
- **Security contact:** đầu mối phối hợp khi có phát hiện bảo mật hoặc cần đánh giá rủi ro.

Một người có thể đảm nhiệm nhiều vai trò ở nhóm nhỏ, nhưng vai trò cần được ghi rõ. Đối với tài sản dùng chung, có thể gán owner cấp dịch vụ và nhóm chịu trách nhiệm cho từng thành phần. Không nên dùng một hộp thư hoặc tên nhóm chung mà không có quy trình tiếp nhận và phân công cụ thể.

### Gắn trách nhiệm với vòng đời

Chủ sở hữu cần được xác định ngay khi yêu cầu tạo tài sản được phê duyệt. Khi chuyển giao nhóm, thay đổi mục đích hoặc thay thế dịch vụ, inventory phải cập nhật owner mới. Trước khi ngừng tài sản, owner xác nhận phụ thuộc đã được xử lý, dữ liệu được lưu giữ hoặc xóa đúng quy định, quyền và credential đã thu hồi.

Với tài sản không xác định được owner, ghi trạng thái `owner_unknown`, nguồn phát hiện và ngày cần xác minh. Có thể dùng nhóm nền tảng hoặc quản trị tài sản làm đầu mối tạm thời để điều phối, nhưng cần có thời hạn và quy trình chuyển giao trách nhiệm. Đừng gán owner dựa trên tên máy hoặc người tạo tài nguyên nếu chưa xác minh người đó còn chịu trách nhiệm.

## 6. Thu thập dữ liệu từ nhiều nguồn

Không nên dựa vào một công cụ duy nhất. Mỗi nguồn nhìn thấy một phần môi trường và có mức độ chính xác khác nhau. Hãy chọn nguồn theo loại tài sản, mục đích và độ tin cậy.

| Nguồn | Có thể phát hiện | Điểm cần lưu ý |
|---|---|---|
| Cloud control plane và API inventory | VM, network, storage, database, IAM, serverless, load balancer | Có thể bỏ sót SaaS hoặc tài sản ngoài account đã kết nối |
| Kubernetes và container registry | Cluster, namespace, workload, image, service và ingress | Tài sản ngắn hạn; cần liên kết với deployment và owner cấp dịch vụ |
| DNS, registrar và certificate inventory | Domain, subdomain, record, certificate, hostname | Bản ghi cũ không chứng minh dịch vụ còn hoạt động; cần xác minh trạng thái |
| API gateway, ingress, WAF và load balancer | API, route, listener, hostname và exposure | Có thể bỏ sót endpoint không đi qua gateway chuẩn |
| IAM, SSO và directory | User, group, application, role, service principal | Cần phân biệt danh tính đang hoạt động với quyền còn hiệu lực |
| CMDB và hệ thống quản lý cấu hình | Dịch vụ, máy chủ, owner, quan hệ và trạng thái | Có thể chậm hơn trạng thái thực tế nếu cập nhật thủ công |
| EDR, MDM và vulnerability management | Thiết bị, host, agent, phần mềm và phát hiện | Chỉ thấy tài sản có agent hoặc nằm trong phạm vi quản lý |
| Repository, CI/CD và SBOM | Source repo, pipeline, dependency, package, artifact | Cần liên kết mã nguồn và artifact với dịch vụ đang chạy |
| SaaS admin console và procurement | Ứng dụng thuê ngoài, tài khoản, hợp đồng, tích hợp | Một số SaaS do đơn vị nghiệp vụ tự đăng ký, ngoài quy trình IT |
| Log, ticket và hệ thống hỗ trợ | Tài sản xuất hiện trong hoạt động, thay đổi và sự cố | Dữ liệu có thể thiếu chuẩn hóa hoặc chứa bản ghi trùng |

### Đánh giá mức tin cậy của nguồn

Hãy xác định nguồn nào có thẩm quyền cho từng trường. Ví dụ, cloud control plane có thể là nguồn tốt cho trạng thái tài nguyên hiện tại; IAM provider là nguồn tốt cho role binding; CMDB có thể là nguồn được tổ chức dùng để quản lý business owner; hệ thống phân loại dữ liệu có thể là nguồn chuẩn cho data classification.

Một nguồn được coi là có thẩm quyền cho trường cụ thể không có nghĩa mọi dữ liệu trong nguồn đều hoàn hảo. Ghi lại thời điểm đồng bộ, lỗi truy cập, account chưa kết nối và giới hạn thu thập. Nếu hai nguồn mâu thuẫn, không âm thầm chọn giá trị thuận tiện; đánh dấu xung đột và xác minh theo quy tắc ưu tiên đã thống nhất.

## 7. Chuẩn hóa và hợp nhất bản ghi

Khi thu thập từ nhiều hệ thống, cùng một tài sản có thể xuất hiện dưới nhiều tên. Ví dụ, cloud gọi tài nguyên theo ID, CMDB dùng tên dịch vụ, scanner dùng hostname và nhóm vận hành dùng tên viết tắt. Nếu không hợp nhất, báo cáo sẽ đếm trùng và khó xác định owner.

Các bước chuẩn hóa thường gồm:

1. Chuẩn hóa loại tài sản, môi trường, region, trạng thái và tên tổ chức theo từ điển chung.
2. Ưu tiên ID ổn định của nền tảng hoặc định danh được tổ chức cấp; không dùng địa chỉ IP làm ID duy nhất vì IP có thể thay đổi hoặc được tái sử dụng.
3. Lưu các định danh thay thế như cloud resource ID, hostname, domain, repository URL và CMDB ID để đối chiếu.
4. Áp dụng quy tắc hợp nhất có thể giải thích; dùng nhiều thuộc tính khi cần, chẳng hạn account + region + resource ID.
5. Giữ lại nguồn và thời điểm của từng giá trị để truy ngược khi phát hiện sai lệch.
6. Đưa các trường hợp không chắc chắn vào hàng đợi xác minh thay vì tự động hợp nhất.

Không nên hợp nhất chỉ vì hai tài sản cùng tên hoặc cùng IP. Một địa chỉ IP có thể phục vụ nhiều virtual host; một tên máy có thể được tái sử dụng sau khi tài sản cũ bị xóa. Hãy dùng định danh nền tảng, phạm vi và lịch sử quan sát để giảm nhầm lẫn.

## 8. Gắn inventory với exposure, dữ liệu và quan hệ phụ thuộc

Inventory phục vụ attack surface cần mô tả nhiều hơn sự tồn tại của tài sản. Ba nhóm quan hệ đặc biệt hữu ích là khả năng tiếp cận, dữ liệu và phụ thuộc.

### Exposure và điểm vào

Ghi nhận tài sản được tiếp cận từ đâu và qua cơ chế nào: Internet, mạng nội bộ, VPN, private link, workload khác, danh tính người dùng, webhook, pipeline hoặc nhà cung cấp. Nếu có nhiều điểm vào, lưu từng điểm vào riêng hoặc liên kết đến danh mục endpoint. Phân biệt cấu hình mong muốn với trạng thái thực tế được quan sát.

Không suy ra exposure chỉ từ tên subnet hoặc nhãn `internal`. Hãy đối chiếu route, firewall/security group, load balancer, DNS, listener, policy và nguồn có thể truy cập thực tế. Trạng thái “chưa xác định” là hợp lệ khi chưa đủ bằng chứng; đừng tự mặc định là private.

### Dữ liệu và mức độ quan trọng

Ghi nhận loại dữ liệu tài sản xử lý, lưu trữ hoặc truyền đi; mức phân loại; chủ dữ liệu; vị trí; yêu cầu lưu giữ và các nhóm được phép truy cập. Một tài sản có thể không lưu dữ liệu lâu dài nhưng vẫn xử lý dữ liệu nhạy cảm trong bộ nhớ hoặc truyền qua hàng đợi.

Mức độ quan trọng của tài sản nên phản ánh tác động đến hoạt động, khách hàng, nghĩa vụ pháp lý và khả năng phục hồi. Có thể dùng mức critical/high/medium/low nếu định nghĩa rõ tiêu chí và người phê duyệt. Không nên chỉ dựa vào kích thước tài nguyên, chi phí cloud hoặc nhãn do nhóm kỹ thuật tự đặt.

### Phụ thuộc và quan hệ tin cậy

Ghi lại quan hệ gọi dịch vụ, đọc/ghi dữ liệu, phát hành artifact, giả lập danh tính, chia sẻ mạng và truy cập của nhà cung cấp. Các quan hệ này giúp trả lời: nếu tài sản A bị xâm nhập, nó có thể tác động đến B bằng quyền nào?

Ví dụ, API có thể phụ thuộc vào database, queue, workload identity và dịch vụ thanh toán. Pipeline có thể truy cập repository, package registry, secret manager và môi trường deploy. Một SaaS có thể được cấp quyền OAuth đọc dữ liệu người dùng hoặc nhận webhook từ hệ thống nội bộ. Những quan hệ này nên được mô hình hóa như liên kết có loại và phạm vi quyền, thay vì chỉ ghi chú tự do.

## 9. Quản lý vòng đời tài sản

Inventory cần theo sát vòng đời từ khi đề xuất đến khi ngừng sử dụng. Mỗi giai đoạn nên có sự kiện hoặc người chịu trách nhiệm cập nhật.

| Giai đoạn | Việc cần thực hiện | Kết quả inventory |
|---|---|---|
| Đề xuất và phê duyệt | Xác định mục đích, owner, môi trường, dữ liệu, phụ thuộc và yêu cầu bảo mật | Bản ghi dự kiến, phạm vi và owner ban đầu |
| Tạo và triển khai | Thu thập ID nền tảng, cấu hình, exposure, danh tính và vị trí | Bản ghi đang hoạt động, liên kết đến thành phần |
| Vận hành | Đồng bộ thay đổi, quyền, dữ liệu, owner, trạng thái và phát hiện | Bản ghi cập nhật cùng lịch sử quan sát |
| Thay đổi hoặc chuyển giao | Rà soát tác động, cập nhật owner, môi trường, phụ thuộc và quyền | Lịch sử thay đổi và owner mới |
| Tạm dừng | Xác minh tài sản còn được truy cập hay có dữ liệu/credential tồn tại | Trạng thái tạm dừng và ngày xem xét |
| Ngừng sử dụng | Xác nhận phụ thuộc, backup, dữ liệu, DNS, quyền, khóa và route đã xử lý | Trạng thái ngừng hoặc đã xóa, bằng chứng hoàn tất |

Không nên chuyển tài sản sang `retired` chỉ vì không thấy lưu lượng trong một khoảng ngắn. Cần xác minh với owner, kiểm tra phụ thuộc, backup, job định kỳ, tích hợp và yêu cầu khôi phục. Ngược lại, tài sản đã bị xóa khỏi cloud nhưng bản ghi DNS, credential hoặc quyền liên kết còn tồn tại vẫn có thể tạo ra rủi ro cần xử lý.

## 10. Duy trì độ mới và chất lượng dữ liệu

Inventory thường suy giảm chất lượng theo thời gian nếu không có quy trình cập nhật. Owner thay đổi, tài sản được tạo ngoài luồng, domain hết hạn, quyền được cấp tạm thời nhưng không thu hồi và tài nguyên bị xóa mà danh mục không được cập nhật.

Nên kết hợp ba cách cập nhật:

- **Theo sự kiện:** nhận thông báo khi tài sản được tạo, thay đổi cấu hình, cấp quyền, đổi owner hoặc bị xóa. Cách này phù hợp với cloud, IAM, Kubernetes và CI/CD.
- **Đồng bộ định kỳ:** quét hoặc lấy inventory từ các nguồn có thẩm quyền theo lịch để phát hiện sự kiện bị bỏ lỡ và sai lệch.
- **Xác nhận của owner:** yêu cầu owner rà soát định kỳ mục đích, dữ liệu, phụ thuộc, exposure và tính cần thiết của tài sản.

Chu kỳ rà soát nên dựa trên tốc độ thay đổi và mức độ quan trọng. Tài sản Internet-facing, đặc quyền hoặc xử lý dữ liệu nhạy cảm cần được theo dõi thường xuyên hơn tài sản ít quan trọng và ít thay đổi. Một quy trình có thể dùng sự kiện gần thời gian thực cho thay đổi exposure/IAM, đồng bộ hàng ngày cho cloud inventory và xác nhận owner theo quý; tần suất cụ thể cần phù hợp với quy mô và khả năng vận hành.

### Các tiêu chí chất lượng

| Tiêu chí | Câu hỏi kiểm tra | Dấu hiệu dữ liệu kém |
|---|---|---|
| Đầy đủ | Có những account, domain, môi trường hoặc nhóm tài sản nào chưa được thu thập? | Nguồn quan trọng chưa kết nối, nhiều tài sản không có bản ghi |
| Chính xác | Giá trị có khớp với trạng thái thực tế và nguồn có thẩm quyền không? | Sai owner, exposure hoặc trạng thái |
| Duy nhất | Một tài sản có bị tạo nhiều bản ghi không? | Bản ghi trùng, ID không ổn định |
| Kịp thời | Dữ liệu được quan sát lần cuối khi nào? | Tài sản production có dữ liệu quá cũ |
| Có trách nhiệm | Ai xác nhận và xử lý bản ghi? | Owner trống, nhóm không còn hoạt động |
| Có thể truy vết | Giá trị đến từ nguồn và thời điểm nào? | Không biết vì sao dữ liệu được ghi hoặc thay đổi |
| Có liên kết | Tài sản kết nối với dịch vụ, dữ liệu và danh tính nào? | Bản ghi cô lập, không thể dựng quan hệ |

Một bản ghi thiếu một trường tùy chọn không nhất thiết là lỗi. Chất lượng cần được đánh giá theo loại tài sản và mục đích sử dụng. Ví dụ, không có trường certificate expiry là bình thường với một repository; không có owner hoặc trạng thái cho một API production thì cần xử lý.

## 11. Tự động hóa discovery và đối soát

Tự động hóa giúp giảm khoảng trống giữa trạng thái thực tế và danh mục. Có thể xây dựng luồng xử lý tổng quát như sau:

```mermaid
flowchart TD
    S[Cloud, DNS, IAM, CMDB, CI/CD, SaaS] --> C[Thu thập theo lịch và sự kiện]
    C --> N[Chuẩn hóa định danh và trường dữ liệu]
    N --> M[Đối chiếu và hợp nhất bản ghi]
    M --> Q{Đủ tin cậy?}
    Q -->|Có| I[Inventory tài sản cập nhật]
    Q -->|Không| R[Hàng đợi xác minh]
    I --> G[Liên kết owner, exposure, dữ liệu, phụ thuộc]
    G --> P[Đánh giá rủi ro và giao xử lý]
    R --> O[Owner hoặc nhóm quản trị xác nhận]
    O --> I
```

Một pipeline discovery nên thực hiện các bước:

1. Kết nối nguồn bằng quyền chỉ đọc tối thiểu cần thiết; ghi lại phạm vi account, project, tenant và thời điểm đồng bộ.
2. Lấy dữ liệu theo API hoặc sự kiện chính thức, xử lý phân trang, giới hạn tốc độ và lỗi truy cập.
3. Chuẩn hóa trường, định danh, thời gian và trạng thái.
4. Đối chiếu với bản ghi hiện có; phân biệt tài sản mới, tài sản thay đổi, tài sản mất dấu và tài sản đã xóa.
5. Áp dụng quy tắc chất lượng; chuyển trường hợp xung đột hoặc độ tin cậy thấp sang hàng đợi xác minh.
6. Cập nhật inventory và lưu lịch sử thay đổi có thể truy vết.
7. Phát cảnh báo khi có thay đổi quan trọng như endpoint mới công khai, quyền đặc quyền mới hoặc tài sản quan trọng mất owner.

Tự động hóa không nên âm thầm xóa bản ghi chỉ vì một lần đồng bộ thất bại hoặc API nguồn tạm thời không truy cập được. Hãy phân biệt “không tìm thấy trong lần quét này” với “đã xác nhận bị xóa”. Có thể cần nhiều lần xác nhận, sự kiện xóa có thẩm quyền hoặc xác minh owner trước khi đổi trạng thái.

## 12. Ưu tiên xử lý khoảng trống trong inventory

Khi inventory phát hiện hàng nghìn tài sản, không thể xử lý mọi thiếu sót cùng lúc. Ưu tiên theo khả năng tạo rủi ro và tầm quan trọng của tài sản.

Những trường hợp nên được xem xét sớm gồm:

- Tài sản công khai nhưng chưa có owner hoặc chưa được phê duyệt.
- Tài sản production xử lý dữ liệu nhạy cảm nhưng thiếu phân loại hoặc thông tin truy cập.
- Danh tính đặc quyền, credential hoặc workload identity không có owner rõ ràng.
- Tài sản có quyền truy cập rộng đến nhiều account, tenant, bucket hoặc hệ thống.
- Repository, runner, package hoặc artifact có khả năng triển khai vào production nhưng chưa rõ người chịu trách nhiệm.
- Tài sản bên thứ ba nhận dữ liệu hoặc có quyền truy cập nhưng chưa có đầu mối quản lý.
- Tài sản không được quan sát trong thời gian dài nhưng vẫn còn DNS, route, quyền hoặc credential liên quan.

Một ma trận ưu tiên đơn giản có thể kết hợp mức phơi lộ, độ nhạy dữ liệu, quyền hiệu lực, mức quan trọng và độ tin cậy của thông tin. Ví dụ, một API public có owner rõ ràng vẫn cần được kiểm tra bảo mật; một storage public chứa dữ liệu nhạy cảm và không có owner cần được xử lý khẩn cấp hơn. Đừng để điểm completeness tổng thể che khuất một tài sản đơn lẻ có hậu quả lớn.

## 13. Chỉ số theo dõi hiệu quả inventory

Chỉ số nên giúp đội ngũ biết inventory có đáng tin và có hỗ trợ xử lý rủi ro hay không.

| Chỉ số | Cách hiểu |
|---|---|
| Tỷ lệ account/project/tenant trong phạm vi đã kết nối | Đo độ bao phủ của nguồn discovery |
| Tỷ lệ tài sản quan trọng có owner hợp lệ | Đo mức độ rõ ràng của trách nhiệm |
| Tỷ lệ tài sản có exposure và trạng thái được xác minh | Đo khả năng hiểu điểm tiếp cận |
| Tỷ lệ tài sản có nguồn và thời điểm quan sát mới | Đo độ mới của dữ liệu |
| Tỷ lệ bản ghi trùng hoặc xung đột | Đo chất lượng chuẩn hóa và hợp nhất |
| Số tài sản chưa rõ owner hoặc mục đích | Cho biết lượng tài sản cần xác minh |
| Thời gian từ khi phát hiện đến khi có owner | Đo tốc độ gán trách nhiệm |
| Thời gian cập nhật inventory sau thay đổi quan trọng | Đo độ trễ đồng bộ |
| Số tài sản ngừng sử dụng còn quyền hoặc endpoint | Phát hiện rủi ro tồn dư sau khi decommission |

Mỗi chỉ số cần có mẫu số, phạm vi và định nghĩa rõ. Ví dụ, tỷ lệ owner không nên tính các bản ghi đã xác nhận bị xóa; “owner hợp lệ” cần xác định là cá nhân, nhóm hay hệ thống tiếp nhận có trách nhiệm. Theo dõi xu hướng theo thời gian hữu ích hơn một con số tại một thời điểm.

## 14. Ví dụ thực hành: tìm tài sản cloud không có owner

Một nhóm bảo mật nhận cảnh báo rằng có một storage bucket trong production cho phép truy cập từ một mạng rộng hơn dự kiến. Tên bucket không xuất hiện trong CMDB. Nhóm dùng inventory cloud để lấy resource ID, account, region, policy, thời điểm tạo và các danh tính có quyền. Sau đó đối chiếu với tag, IaC repository, log triển khai và danh sách dịch vụ để tìm owner.

Kết quả cho thấy bucket được tạo bởi một pipeline cũ, phục vụ một báo cáo nội bộ đã ngừng phát triển. Bucket vẫn chứa bản sao dữ liệu và một service account cũ còn quyền đọc. Nhóm xác minh với đơn vị nghiệp vụ rằng báo cáo không còn cần thiết, kiểm tra yêu cầu lưu giữ dữ liệu, rồi phối hợp với owner dữ liệu và vận hành để xử lý.

| Phát hiện | Cách inventory hỗ trợ | Kết quả cần ghi nhận |
|---|---|---|
| Bucket không có trong CMDB | Đối chiếu cloud resource ID với các nguồn khác và ghi nhận nguồn phát hiện | Bản ghi mới cùng trạng thái chưa rõ owner |
| Tag và IaC chỉ ra pipeline cũ | Liên kết bucket với repository, pipeline và lịch sử triển khai | Phụ thuộc và nguồn tạo tài sản |
| Dữ liệu còn tồn tại | Gắn data owner, phân loại và yêu cầu lưu giữ | Quyết định lưu trữ, di chuyển hoặc xóa |
| Service account còn quyền đọc | Liên kết danh tính với bucket và xác minh quyền hiệu lực | Quyền cần thu hồi hoặc giới hạn |
| Dịch vụ đã ngừng | Xác nhận với business owner và kiểm tra phụ thuộc | Trạng thái vòng đời và bằng chứng decommission |

Sau khi xử lý, inventory cần cập nhật trạng thái bucket, service account, pipeline và các quan hệ liên quan. Cảnh báo khi tạo bucket mới hoặc cấp quyền public nên được kết nối với quy trình phê duyệt để phát hiện trường hợp tương tự sớm hơn.

## 15. Sai lầm thường gặp

- **Chỉ kiểm kê máy chủ:** bỏ qua API, danh tính, dữ liệu, SaaS, pipeline và dependency.
- **Xem CMDB là nguồn duy nhất:** dữ liệu thủ công có thể chậm hơn cloud hoặc hệ thống đang chạy.
- **Dùng IP hoặc hostname làm định danh duy nhất:** địa chỉ có thể thay đổi, tái sử dụng hoặc đại diện cho nhiều dịch vụ.
- **Không lưu nguồn và thời điểm quan sát:** không thể đánh giá dữ liệu cũ hay giải thích vì sao bản ghi thay đổi.
- **Gán owner theo người tạo tài nguyên:** người tạo có thể đã chuyển nhóm hoặc không còn chịu trách nhiệm.
- **Coi tài sản không hoạt động là đã ngừng:** job định kỳ, backup, DNS, credential hoặc phụ thuộc vẫn có thể tồn tại.
- **Đồng bộ thất bại rồi xóa bản ghi:** lỗi API hoặc thiếu quyền truy cập không phải bằng chứng tài sản đã biến mất.
- **Thu thập secret trong inventory:** làm tăng rủi ro rò rỉ; chỉ lưu tham chiếu đến secret manager khi cần.
- **Đo completeness mà không xem rủi ro:** một số ít tài sản quan trọng bị bỏ sót có thể nghiêm trọng hơn nhiều bản ghi ít giá trị còn thiếu.

## 16. Checklist triển khai inventory tài sản

- [ ] Xác định tổ chức, account, project, tenant, region và môi trường nằm trong phạm vi.
- [ ] Liệt kê nhóm tài sản cần quản lý: ứng dụng, API, cloud, mạng, danh tính, dữ liệu, CI/CD, SaaS và bên thứ ba.
- [ ] Chọn nguồn dữ liệu phù hợp và xác định nguồn có thẩm quyền cho từng trường.
- [ ] Chuẩn hóa asset ID, loại tài sản, trạng thái, môi trường, thời gian và tên owner.
- [ ] Phân biệt business owner, technical owner, operations owner và data owner khi cần.
- [ ] Ghi exposure, điểm vào, dữ liệu, mức quan trọng và quyền hiệu lực cho tài sản phù hợp.
- [ ] Liên kết tài sản với dịch vụ, danh tính, dữ liệu, pipeline và nhà cung cấp phụ thuộc.
- [ ] Có quy trình tạo, thay đổi, chuyển giao, tạm dừng và ngừng tài sản.
- [ ] Đối soát dữ liệu theo sự kiện và định kỳ; không coi lỗi đồng bộ là bằng chứng xóa.
- [ ] Có hàng đợi xác minh cho tài sản trùng, xung đột, thiếu owner hoặc không rõ mục đích.
- [ ] Theo dõi độ bao phủ, độ mới, độ chính xác, owner và thời gian xử lý.
- [ ] Dùng inventory để ưu tiên rà soát exposure, quyền và đường tấn công.

Inventory tài sản là nền móng vận hành cho quản lý attack surface. Khi tài sản có định danh ổn định, nguồn dữ liệu rõ ràng, owner chịu trách nhiệm, trạng thái vòng đời và quan hệ phụ thuộc được cập nhật, nhóm bảo mật có thể xác định phạm vi thực tế, phát hiện tài sản bị bỏ quên và tập trung gia cố vào những nơi có khả năng gây tác động lớn.
