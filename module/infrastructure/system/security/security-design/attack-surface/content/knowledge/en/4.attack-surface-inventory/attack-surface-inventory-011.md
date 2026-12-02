# Shadow asset

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích shadow asset là gì và phân biệt nó với tài sản chưa được ghi nhận hoặc tài sản ngoài phạm vi.
- Nhận diện nguyên nhân khiến ứng dụng, API, cloud resource, danh tính, thiết bị mạng và thành phần chuỗi cung ứng xuất hiện ngoài quy trình quản lý.
- Khám phá dấu hiệu shadow asset từ nguồn dữ liệu nội bộ và quan sát bên ngoài.
- Xác minh quyền sở hữu, mục đích, trạng thái, mức độ phơi lộ và dữ liệu liên quan.
- Đánh giá rủi ro dựa trên criticality, exposure, quyền truy cập, lỗ hổng và quan hệ phụ thuộc.
- Xử lý shadow asset theo quy trình an toàn, có chủ sở hữu và bằng chứng.
- Thiết lập kiểm soát giúp ngăn tài sản mới phát sinh ngoài danh mục.

## 1. Shadow asset là gì?

**Shadow asset (tài sản ngoài danh mục quản lý)** là tài sản công nghệ đang được tạo, sử dụng hoặc duy trì trong môi trường của tổ chức nhưng chưa được ghi nhận, phê duyệt hoặc quản lý đầy đủ theo quy trình kiểm kê và quản trị tài sản.

Tài sản có thể được một nhóm tạo ra để giải quyết nhu cầu công việc cấp bách, do nhà cung cấp triển khai, được tự động tạo bởi nền tảng cloud hoặc còn sót lại sau khi dự án kết thúc. Nó vẫn có thể hoạt động, lưu dữ liệu, có danh tính và kết nối với hệ thống quan trọng dù không xuất hiện trong CMDB hoặc danh mục attack surface chính thức.

Ví dụ:

- Một máy chủ thử nghiệm được dựng nhanh trên cloud bằng tài khoản cá nhân.
- Một tên miền phụ được tạo cho chiến dịch marketing nhưng không được bàn giao.
- Một API mới được triển khai để tích hợp đối tác nhưng chưa có hồ sơ owner.
- Một bucket lưu trữ công khai được tạo để chia sẻ tệp và bị quên sau dự án.
- Một tài khoản dịch vụ hoặc OAuth application có quyền truy cập dữ liệu nhưng không được đăng ký.
- Một VPN gateway, dashboard quản trị hoặc thiết bị mạng được nhà thầu lắp đặt ngoài quy trình.
- Một package, container image hoặc pipeline CI/CD được nhóm phát triển sử dụng mà đội bảo mật chưa biết.
- Một workspace SaaS lưu dữ liệu doanh nghiệp được tạo bằng tài khoản không thuộc quản lý tập trung.

Shadow asset không nhất thiết được tạo với ý định xấu. Phần lớn có thể bắt nguồn từ nhu cầu hợp lệ và áp lực giao hàng. Rủi ro xuất hiện khi tổ chức không biết tài sản tồn tại, không xác định được người chịu trách nhiệm hoặc không áp dụng kiểm soát phù hợp.

## 2. Phân biệt shadow asset với các trạng thái tài sản khác

Không phải mọi tài sản chưa xuất hiện trong CMDB đều là shadow asset. Cần xác định trạng thái bằng cách đối chiếu mục đích, quyền sở hữu và mức độ quản lý.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Managed asset | Tài sản đã được ghi nhận, có owner và được quản lý theo quy trình | API production có hồ sơ, phân loại dữ liệu và giám sát |
| Shadow asset | Tài sản đang được sử dụng hoặc vận hành nhưng thiếu ghi nhận hoặc kiểm soát chính thức | Máy ảo cloud do nhóm dự án tự tạo |
| Orphaned asset | Tài sản còn tồn tại nhưng không có owner hoặc mục đích vận hành rõ ràng | Tên miền phụ còn hoạt động sau khi nhóm phụ trách giải thể |
| Unauthorized asset | Tài sản được tạo hoặc sử dụng trái với quyền, chính sách hoặc quy trình đã quy định | Dịch vụ lưu trữ cá nhân dùng để đưa dữ liệu công ty ra ngoài |
| Out-of-scope asset | Tài sản không được phép kiểm thử trong một hoạt động đánh giá cụ thể | Hạ tầng nhà cung cấp không có ủy quyền kiểm thử |
| Unknown asset | Tài sản vừa được phát hiện và chưa đủ bằng chứng để phân loại | Một public IP chưa xác định được owner |

Các trạng thái có thể giao nhau. Một shadow asset có thể đồng thời là orphaned asset nếu không còn người chịu trách nhiệm. Một tài sản ngoài danh mục có thể hợp lệ về quyền sử dụng nhưng chưa được đưa vào quy trình kiểm kê. Tài sản chưa xác minh phải giữ trạng thái unknown cho tới khi có bằng chứng.

Điều quan trọng là không kết luận quyền sở hữu hoặc quyền kiểm thử chỉ từ việc tài sản có tên miền, địa chỉ IP hay logo giống tổ chức.

## 3. Vì sao shadow asset xuất hiện?

### 3.1. Nhu cầu triển khai nhanh

Nhóm phát triển hoặc vận hành có thể tạo môi trường mới để thử nghiệm, demo hoặc xử lý sự cố. Nền tảng cloud cho phép tạo tài nguyên trong vài phút, trong khi quy trình phê duyệt và cập nhật CMDB có thể mất nhiều thời gian hơn.

Nếu quy trình chính thức không đáp ứng được nhu cầu thực tế, nhóm có thể chọn con đường nhanh hơn và quên bàn giao tài sản sau đó.

### 3.2. Phân tán trách nhiệm quản lý

Tổ chức có thể có nhiều nhóm sở hữu ứng dụng, cloud account, tenant SaaS, tên miền và thiết bị mạng. Nếu không có quy định rõ ai đăng ký tài sản và ai cập nhật danh mục, mỗi nhóm có thể nghĩ rằng nhóm khác đang quản lý.

Các tài sản tích hợp giữa nhiều nhóm thường dễ bị bỏ sót nhất vì không có một owner duy nhất chịu trách nhiệm đầu cuối.

### 3.3. Quy trình mua sắm và sử dụng SaaS không đồng bộ

Nhân viên có thể đăng ký công cụ cộng tác, lưu trữ, phân tích hoặc quản lý dự án bằng thẻ cá nhân để phục vụ công việc. Dữ liệu doanh nghiệp sau đó được tải lên dịch vụ mà bộ phận IT và bảo mật chưa đánh giá.

Việc một dịch vụ có thương hiệu uy tín không tự động bảo đảm tenant, quyền chia sẻ, vị trí dữ liệu hoặc cơ chế tích hợp phù hợp với yêu cầu của tổ chức.

### 3.4. Tự động hóa tạo tài nguyên

Pipeline CI/CD, Infrastructure as Code, autoscaling, Kubernetes operator và serverless deployment có thể tạo ra nhiều tài nguyên mới. Nếu hệ thống tự động không gắn metadata, owner và môi trường, tài sản có thể xuất hiện mà không được liên kết với danh mục.

Tài nguyên tạm thời cũng có thể tồn tại lâu hơn dự kiến nếu job dọn dẹp thất bại hoặc tài khoản triển khai bị mất quyền.

### 3.5. Mua lại, hợp nhất và thay đổi tổ chức

Khi tổ chức mua lại công ty, mở văn phòng hoặc hợp nhất hệ thống, danh mục tài sản có thể chưa theo kịp môi trường mới. Tên miền, cloud tenant, tài khoản đặc quyền và tích hợp cũ tiếp tục hoạt động trong khi trách nhiệm quản lý đang được chuyển giao.

### 3.6. Kết thúc dự án không hoàn tất

Dự án có thể đóng nhưng các tài sản phụ trợ vẫn còn: staging, database thử nghiệm, bucket, khóa API, tài khoản nhà thầu, DNS record, VPN user hoặc pipeline build. Nếu checklist kết thúc dự án chỉ tập trung vào mã nguồn và nhân sự, những thành phần này dễ bị quên.

## 4. Shadow asset có thể xuất hiện ở đâu?

### 4.1. Ứng dụng web và API

Các dấu hiệu thường gặp:

- Subdomain mới không có trong danh mục ứng dụng.
- Trang demo, staging, debug hoặc dashboard quản trị.
- API endpoint do nhóm sản phẩm tạo nhưng chưa đăng ký.
- Webhook và callback kết nối tới hệ thống bên ngoài.
- Phiên bản API cũ vẫn phản hồi sau khi ứng dụng mới phát hành.
- Ứng dụng nội bộ được đưa ra Internet để hỗ trợ làm việc từ xa.

Cần xác định ứng dụng thuộc môi trường nào, ai sở hữu, dữ liệu gì được xử lý và endpoint có yêu cầu xác thực phù hợp hay không.

### 4.2. Cloud và container

Shadow asset có thể là:

- Virtual machine, public IP, load balancer hoặc storage bucket.
- Database, cache, message broker hoặc dashboard có endpoint công khai.
- Kubernetes namespace, ingress, service account và container registry.
- Serverless function, API gateway hoặc cloud function.
- Snapshot, backup, image và tài nguyên thử nghiệm không có lịch thu hồi.

Một cloud resource có thể được tạo bởi tài khoản tự động hoặc tài khoản cá nhân. Vì vậy, cần đối chiếu cloud inventory với tài khoản, project, subscription, billing và Infrastructure as Code.

### 4.3. Danh tính và quyền truy cập

Các tài sản danh tính thường bị bỏ sót gồm:

- Tài khoản nhân viên, nhà thầu hoặc tài khoản khẩn cấp.
- Service principal, service account và workload identity.
- OAuth application, API token, access key và chứng thư.
- Nhóm đặc quyền hoặc role được tạo trực tiếp trên tenant.
- Tài khoản cũ chưa bị thu hồi sau khi dự án kết thúc.
- Tích hợp SSO hoặc ứng dụng bên thứ ba được cấp quyền truy cập dữ liệu.

Danh tính là tài sản có thể tạo đường vào nhiều hệ thống. Cần ghi nhận owner, mục đích, quyền, thời hạn và cách thu hồi.

### 4.4. Mạng và truy cập từ xa

Các ví dụ gồm:

- VPN gateway hoặc remote access service do nhà thầu triển khai.
- Firewall rule mở tạm thời nhưng không được đóng.
- Thiết bị mạng, access point hoặc router không có trong sơ đồ.
- Cổng quản trị và giao thức quản lý được mở ra ngoài.
- Tunnel kết nối giữa cloud và văn phòng không có owner rõ ràng.
- DNS resolver, proxy hoặc hệ thống chuyển tiếp được dựng riêng.

Tài sản mạng có thể ảnh hưởng tới ranh giới tin cậy và đường đi tới nhiều hệ thống. Cần kiểm tra cả cấu hình và luồng kết nối, không chỉ địa chỉ IP.

### 4.5. SaaS và dịch vụ bên thứ ba

Shadow SaaS có thể chứa dữ liệu khách hàng, tài liệu nội bộ, thông tin xác thực hoặc bản sao dữ liệu vận hành. Ví dụ gồm dịch vụ chia sẻ tệp, khảo sát, CRM, chatbot, phân tích, quản lý mã nguồn và nền tảng AI bên ngoài.

Kiểm kê cần nhận diện tenant, chủ tài khoản, phương thức thanh toán, dữ liệu được chia sẻ, quyền tích hợp và điều kiện hợp đồng.

### 4.6. Chuỗi cung ứng phần mềm

Các tài sản dễ bị bỏ quên gồm:

- Repository cá nhân chứa mã nguồn tổ chức.
- Package registry hoặc container registry không thuộc tổ chức.
- Pipeline CI/CD sử dụng runner bên ngoài.
- Công cụ ký artifact và khóa phát hành.
- Dependency hoặc package mirror được nhóm tự vận hành.
- Tài khoản bot và token có quyền publish package.

Một tài sản trong chuỗi cung ứng có thể ảnh hưởng tới nhiều ứng dụng. Cần hiểu đường đi từ mã nguồn tới build, ký, phát hành và triển khai.

## 5. Tác động bảo mật của shadow asset

### 5.1. Điểm vào không được bảo vệ đầy đủ

Tài sản chưa được quản lý có thể không được cập nhật bản vá, không có MFA, không có WAF, không giới hạn mạng hoặc sử dụng cấu hình mặc định. Kẻ tấn công có thể tìm thấy điểm vào mà đội bảo mật không theo dõi.

### 5.2. Không có owner để xử lý

Khi phát hiện lỗ hổng, đội bảo mật có thể không biết ai chịu trách nhiệm. Phát hiện bị treo, bản vá không được triển khai và dịch vụ vẫn tiếp tục phơi lộ.

### 5.3. Dữ liệu đi qua kênh không được kiểm soát

Shadow SaaS hoặc bucket có thể lưu dữ liệu nhạy cảm mà không có phân loại, mã hóa, kiểm soát chia sẻ, thời hạn lưu giữ hoặc cơ chế xóa.

### 5.4. Danh tính và bí mật không được thu hồi

Token, access key hoặc service account có thể tiếp tục hoạt động sau khi người tạo đã rời dự án. Nếu quyền rộng và không có log, một sự cố có thể khó phát hiện và khó khoanh vùng.

### 5.5. Đường tấn công mở rộng

Một máy chủ thử nghiệm có thể dùng chung thông tin xác thực với production, kết nối tới mạng quản trị hoặc lưu khóa truy cập. Dù máy chủ có criticality thấp, nó vẫn có thể trở thành điểm bắt đầu để tiếp cận tài sản quan trọng hơn.

### 5.6. Điểm mù trong giám sát và ứng phó

Tài sản không gửi log về hệ thống tập trung có thể không xuất hiện trong cảnh báo. Khi xảy ra sự cố, đội ứng phó thiếu dữ liệu để xác định phạm vi ảnh hưởng, thời điểm xâm nhập và các tài sản liên quan.

## 6. Khám phá shadow asset từ nhiều nguồn

Không có một công cụ hoặc nguồn dữ liệu duy nhất có thể tìm thấy mọi shadow asset. Nên kết hợp nguồn nội bộ, dữ liệu cloud, danh tính, DNS, mạng, mua sắm và quan sát bên ngoài.

| Nguồn | Dấu hiệu có thể phát hiện | Giới hạn |
|---|---|---|
| CMDB và danh mục ứng dụng | Tài sản đã đăng ký, owner, môi trường | Có thể thiếu tài sản mới hoặc tự tạo |
| Cloud inventory/API | Resource, public IP, bucket, role, endpoint | Chỉ thấy tài khoản và tenant có quyền truy cập |
| DNS và quản lý tên miền | Subdomain, CNAME, record cũ | Không chứng minh dịch vụ còn hoạt động hoặc owner |
| Certificate Transparency | Tên miền xuất hiện trong chứng thư | Có thể chứa tên miền cũ hoặc không còn sử dụng |
| Network inventory và firewall | Thiết bị, luồng mạng, rule mới | Có thể không nhận diện được ứng dụng logic |
| Identity provider và IAM | Tài khoản, ứng dụng OAuth, service principal | Có thể thiếu danh tính ở tenant khác |
| SaaS administration | Tenant, ứng dụng và hoạt động chia sẻ | Dịch vụ chưa được tích hợp có thể không hiển thị |
| Procurement và expense | Thanh toán, hợp đồng, nhà cung cấp | Không phản ánh đầy đủ tài sản kỹ thuật |
| EDR và endpoint management | Máy chủ, thiết bị, phần mềm cài đặt | Thiết bị không được quản lý có thể bị bỏ sót |
| Repository và CI/CD | Repo, runner, package, artifact | Có thể thiếu kho mã nguồn cá nhân hoặc bên ngoài |
| Quan sát Internet có kiểm soát | Domain, IP, cổng và dịch vụ phản hồi | Phải xác minh quyền sở hữu và phạm vi |

### 6.1. Đối chiếu danh mục với môi trường thực tế

Một phương pháp hữu ích là so sánh những gì các hệ thống quản lý ghi nhận với những gì các nguồn khám phá quan sát được.

Ví dụ:

1. Xuất danh sách ứng dụng và hostname từ CMDB.
2. Thu thập hostname từ DNS, chứng thư và cloud inventory.
3. Chuẩn hóa tên miền, địa chỉ IP, định danh cloud và môi trường.
4. Đối chiếu để tìm tài sản có trong nguồn khám phá nhưng chưa có trong danh mục.
5. Gắn nguồn, thời điểm và độ tin cậy cho từng phát hiện.
6. Chuyển tài sản mới sang hàng đợi xác minh owner.

Không nên kết luận một tài sản là shadow chỉ vì hai nguồn có số lượng khác nhau. Có thể có sai lệch do thời gian đồng bộ, tài nguyên tạm thời, dữ liệu trùng hoặc tài sản thuộc bên thứ ba.

### 6.2. Khám phá thụ động và xác minh chủ động

**Khám phá thụ động** sử dụng dữ liệu sẵn có như CMDB, DNS, cloud inventory, log, chứng thư công khai và hồ sơ mua sắm. Phương pháp này phù hợp để tạo danh sách ứng viên và hạn chế tác động tới hệ thống.

**Xác minh chủ động** tương tác với tài sản để kiểm tra trạng thái hoặc dịch vụ. Ví dụ: xác nhận HTTP response, chứng thư TLS hoặc cấu hình endpoint trên tài sản đã được phép kiểm tra.

Chỉ thực hiện xác minh chủ động khi tài sản và phương pháp nằm trong phạm vi được ủy quyền. Nếu phát hiện một mục tiêu chưa rõ quyền sở hữu, giữ trạng thái unknown và chuyển cho người điều phối xác minh.

## 7. Quy trình xác minh một shadow asset

### Bước 1: Ghi nhận phát hiện

Tạo một bản ghi ban đầu với các trường:

- Tên, loại và định danh quan sát được.
- Nguồn phát hiện và thời điểm.
- Môi trường hoặc vị trí có khả năng liên quan.
- Địa chỉ, hostname, tenant hoặc endpoint.
- Bằng chứng quan sát tối thiểu.
- Trạng thái ban đầu là unknown.

Không đưa mật khẩu, token hoặc dữ liệu cá nhân vào ghi chú phát hiện.

### Bước 2: Xác minh quyền sở hữu

Đối chiếu với:

- Chủ sở hữu tên miền và hồ sơ đăng ký.
- Cloud account, project, subscription và billing owner.
- Repository, pipeline và nhóm phát triển.
- Danh sách nhà cung cấp, hợp đồng và bộ phận mua sắm.
- Chủ sở hữu nghiệp vụ, kỹ thuật và người yêu cầu triển khai.

Một hostname trỏ tới cloud provider không chứng minh tài sản thuộc tổ chức. Cần tìm bằng chứng về tenant, tài khoản hoặc người chịu trách nhiệm.

### Bước 3: Xác minh mục đích và trạng thái

Hỏi tài sản được tạo để làm gì, ai đang sử dụng, môi trường nào, còn cần thiết hay không và thời điểm dự kiến kết thúc.

Các trạng thái có thể gồm:

- Active: đang phục vụ nhu cầu đã xác nhận.
- Temporary: tài sản tạm thời có thời hạn.
- Retired: đã ngừng sử dụng và chờ thu hồi hoàn tất.
- Orphaned: không còn owner hoặc mục đích rõ ràng.
- Unknown: chưa đủ bằng chứng.

### Bước 4: Xác minh phơi lộ và quyền truy cập

Từ nguồn dữ liệu được phép, xác định:

- Có thể truy cập từ Internet, mạng nội bộ hay VPN?
- Có endpoint công khai hoặc cổng quản trị không?
- Cơ chế xác thực và phân quyền là gì?
- Danh tính nào sở hữu hoặc vận hành tài sản?
- Tài sản có kết nối tới database, API, cloud control plane hoặc mạng quản trị không?
- Log và cảnh báo có được gửi về hệ thống tập trung không?

Không thực hiện thử đăng nhập, quét cổng hoặc kiểm thử lỗ hổng trên tài sản chưa được phép.

### Bước 5: Xác định dữ liệu và criticality

Xem xét loại dữ liệu, số lượng người dùng, vai trò nghiệp vụ, tác động nếu gián đoạn và các hệ thống phụ thuộc.

Một tài nguyên thử nghiệm có thể trở thành tài sản quan trọng nếu đang lưu bản sao dữ liệu production hoặc chứa khóa truy cập có quyền cao.

### Bước 6: Phân loại và giao owner

Sau khi có đủ bằng chứng, xác định tài sản là:

- Tài sản hợp lệ cần đăng ký.
- Tài sản cần chuyển vào quy trình phê duyệt.
- Tài sản không được phép sử dụng.
- Tài sản mồ côi cần xử lý.
- Tài sản thuộc bên thứ ba hoặc ngoài phạm vi.

Ghi owner nghiệp vụ, owner kỹ thuật, người phê duyệt và hạn xử lý. Nếu chưa xác minh được, tiếp tục giữ trạng thái unknown và đặt thời hạn điều tra.

## 8. Đánh giá và ưu tiên rủi ro

Không phải mọi shadow asset đều có cùng mức độ rủi ro. Nên xem xét nhiều yếu tố:

| Yếu tố | Câu hỏi |
|---|---|
| Exposure | Tài sản có thể truy cập từ Internet hoặc nguồn không tin cậy không? |
| Criticality | Hậu quả nếu tài sản bị xâm phạm hoặc ngừng hoạt động lớn đến đâu? |
| Data | Có dữ liệu cá nhân, tài chính, bí mật hoặc dữ liệu production không? |
| Identity | Có tài khoản đặc quyền, token hoặc quyền truy cập liên hệ thống không? |
| Vulnerability | Có lỗ hổng, cấu hình yếu hoặc thành phần lỗi thời không? |
| Dependency | Tài sản có đường kết nối tới hệ thống quan trọng không? |
| Monitoring | Có log, cảnh báo và khả năng ứng phó không? |
| Ownership | Có owner xác nhận và quy trình vận hành không? |
| Confidence | Phát hiện đã được xác minh bằng bằng chứng đáng tin cậy chưa? |

Một số tình huống cần ưu tiên xử lý:

- Dịch vụ quản trị công khai không có MFA.
- Bucket công khai chứa dữ liệu nhạy cảm.
- Tài khoản dịch vụ không rõ owner có quyền quản trị cloud.
- Repository công khai chứa bí mật còn hiệu lực.
- VPN hoặc thiết bị mạng không rõ chủ sở hữu kết nối tới mạng trọng yếu.
- Pipeline phát hành không được quản lý có quyền ký hoặc publish artifact.
- Tài sản mồ côi có dấu hiệu bị truy cập trái phép.

### Ma trận ưu tiên tham khảo

| Criticality | Exposure | Gợi ý ưu tiên |
|---|---|---|
| Cao | Internet công khai | Khẩn cấp hoặc cao, xác minh ngay và giảm phơi lộ theo quy trình |
| Cao | Mạng giới hạn | Cao nếu quyền rộng hoặc có đường tới hệ thống trọng yếu |
| Thấp | Internet công khai | Đánh giá cấu hình, dữ liệu và khả năng bị lạm dụng |
| Chưa rõ | Chưa rõ | Giữ unknown, hạn chế tương tác và xác minh owner |

Đây là hướng dẫn phân loại ban đầu. Mức xử lý cuối cùng cần xét khả năng khai thác, dấu hiệu đe dọa, hiệu lực kiểm soát và bằng chứng thực tế.

## 9. Xử lý shadow asset sau khi xác minh

### 9.1. Đăng ký và đưa vào quản lý

Nếu tài sản hợp lệ và còn cần thiết:

- Tạo bản ghi trong CMDB hoặc hệ thống inventory chính thức.
- Gắn owner nghiệp vụ và kỹ thuật.
- Phân loại dữ liệu và criticality.
- Ghi endpoint, môi trường, tài khoản cloud và quan hệ phụ thuộc.
- Áp dụng xác thực, phân quyền, mã hóa và giám sát.
- Đưa tài sản vào quy trình vá lỗi, backup và rà soát định kỳ.
- Đặt ngày rà soát hoặc ngày hết hạn nếu tài sản tạm thời.

Đăng ký vào CMDB không tự động làm tài sản an toàn. Cần hoàn tất các kiểm soát cần thiết trước khi tiếp tục sử dụng trong môi trường phù hợp.

### 9.2. Gia cố và giới hạn phơi lộ

Nếu tài sản cần duy trì nhưng đang có rủi ro:

- Hạn chế truy cập theo nguồn hoặc chuyển sang mạng riêng.
- Bật MFA và thu hẹp quyền.
- Xoay vòng token hoặc khóa có nguy cơ lộ.
- Cập nhật hệ điều hành, thư viện và image.
- Tắt endpoint, cổng và chức năng không cần thiết.
- Bổ sung log, cảnh báo và giám sát.
- Xem lại kết nối tới hệ thống quan trọng.
- Xác minh lại cấu hình sau khi thay đổi.

### 9.3. Thu hồi tài sản không còn cần thiết

Trước khi thu hồi, xác định phụ thuộc, dữ liệu cần lưu giữ và chủ sở hữu có thẩm quyền. Quy trình có thể gồm:

1. Xác nhận tài sản không còn phục vụ nghiệp vụ.
2. Kiểm tra DNS, redirect, API consumer và kết nối mạng phụ thuộc.
3. Sao lưu hoặc xử lý dữ liệu theo chính sách lưu giữ.
4. Thu hồi tài khoản, token, chứng thư và quyền truy cập.
5. Gỡ endpoint, IP, DNS record, firewall rule và tích hợp.
6. Dừng hoặc xóa tài nguyên cloud theo quy trình thay đổi.
7. Xác minh từ góc nhìn phù hợp rằng tài sản không còn phơi lộ.
8. Cập nhật trạng thái retired và lưu bằng chứng hoàn tất.

Không tự ý xóa tài sản chỉ vì chưa tìm được owner. Trước hết cần xác minh tác động và có người chịu trách nhiệm phê duyệt việc thu hồi.

### 9.4. Xử lý tài sản có dấu hiệu bị xâm phạm

Nếu phát hiện dấu hiệu truy cập trái phép, bí mật bị lộ hoặc dữ liệu bị chia sẻ sai:

- Thông báo theo quy trình ứng phó sự cố.
- Bảo toàn bằng chứng và log cần thiết.
- Hạn chế truy cập hoặc cô lập theo chỉ đạo của người có thẩm quyền.
- Thu hồi hoặc xoay vòng thông tin xác thực liên quan.
- Xác định dữ liệu và hệ thống có thể bị ảnh hưởng.
- Kiểm tra các tài sản phụ thuộc và đường tấn công liên quan.
- Chỉ đưa tài sản trở lại hoạt động sau khi đáp ứng điều kiện khôi phục.

Việc phát hiện shadow asset không tự động chứng minh đã xảy ra sự cố. Cần phân biệt thiếu kiểm soát với bằng chứng xâm phạm.

## 10. Ngăn shadow asset phát sinh

### 10.1. Làm cho quy trình đăng ký dễ sử dụng

Cung cấp quy trình yêu cầu tài nguyên có thời gian phản hồi phù hợp, mẫu thông tin rõ ràng và hướng dẫn chọn dịch vụ đã được phê duyệt. Nếu quy trình quá phức tạp, người dùng có xu hướng tìm cách khác.

### 10.2. Áp dụng guardrail trên cloud

- Dùng account, project và subscription tập trung.
- Yêu cầu tag owner, môi trường, cost center và ngày hết hạn.
- Áp dụng policy chặn cấu hình công khai không được phép.
- Giới hạn quyền tạo resource và cấp IAM.
- Dùng template và module Infrastructure as Code đã được kiểm tra.
- Phát hiện tài nguyên không có tag hoặc không có owner.
- Tự động thông báo khi có public IP, bucket hoặc security rule mới.

Guardrail nên có cơ chế ngoại lệ có thời hạn để hỗ trợ nhu cầu hợp lệ mà vẫn giữ khả năng truy vết.

### 10.3. Quản lý SaaS và ứng dụng bên thứ ba

- Duy trì danh mục SaaS được phép và người phê duyệt.
- Kết nối dữ liệu đăng ký, thanh toán và tenant administration khi phù hợp.
- Theo dõi OAuth application và quyền truy cập dữ liệu.
- Hạn chế chia sẻ dữ liệu qua tài khoản cá nhân.
- Rà soát nhà cung cấp, điều khoản dữ liệu và khả năng xuất/xóa dữ liệu.
- Thu hồi tenant và tích hợp khi kết thúc nhu cầu.

### 10.4. Quản lý vòng đời danh tính

- Cấp service account và workload identity theo quy trình.
- Gắn owner và mục đích cho mỗi danh tính máy.
- Giới hạn quyền và thời hạn token.
- Rà soát ứng dụng OAuth, API key và khóa truy cập.
- Thu hồi danh tính khi nhân sự hoặc nhà thầu kết thúc nhiệm vụ.
- Gửi log tạo, sửa và xóa quyền về hệ thống giám sát.

### 10.5. Tích hợp inventory vào CI/CD

Mỗi lần triển khai nên tạo hoặc cập nhật bản ghi tài sản với metadata như owner, môi trường, repository, pipeline, cloud resource ID và ngày triển khai.

Có thể kiểm tra policy trước khi deploy để phát hiện thiếu owner, cấu hình public không hợp lệ hoặc secret được nhúng vào artifact. Khi tài nguyên bị xóa, pipeline cần cập nhật trạng thái inventory và kiểm tra các phụ thuộc còn sót.

### 10.6. Kiểm soát khi kết thúc dự án

Checklist kết thúc dự án cần bao gồm:

- Tài nguyên cloud và môi trường thử nghiệm.
- DNS, chứng thư, public IP và endpoint.
- Tài khoản, nhóm, service principal và OAuth app.
- Token, API key, SSH key và secret.
- VPN, firewall rule và kết nối đối tác.
- Repository, runner, registry và artifact.
- SaaS tenant, workspace và quyền chia sẻ.
- Dữ liệu, backup và bản sao thử nghiệm.
- Owner tiếp nhận hoặc bằng chứng thu hồi.

## 11. Theo dõi liên tục và đo lường

Danh mục attack surface cần được cập nhật theo sự kiện và rà soát định kỳ. Nguồn phát hiện nên được đồng bộ để đội bảo mật biết tài sản nào mới, thay đổi hoặc biến mất.

Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Shadow asset mới phát hiện | Số tài sản mới chưa có trong danh mục chính thức |
| Tỷ lệ shadow asset đã xác minh | Số tài sản đã có kết luận owner/trạng thái trên tổng số phát hiện |
| Tỷ lệ tài sản có owner | Mức độ rõ ràng về trách nhiệm quản lý |
| Thời gian xác minh owner | Thời gian từ phát hiện tới khi xác định người chịu trách nhiệm |
| Thời gian xử lý shadow asset | Thời gian từ xác nhận tới đăng ký, gia cố hoặc thu hồi |
| Tài sản public không có tag | Tài nguyên công khai thiếu metadata bắt buộc |
| Tài sản mồ côi quá hạn | Tài sản không có owner hoặc mục đích sau thời hạn xác minh |
| Tỷ lệ tái xuất hiện | Tài sản đã xử lý nhưng lại phát sinh ngoài quy trình |

Cần định nghĩa nguồn dữ liệu, cách tính và chu kỳ báo cáo. Số shadow asset tăng có thể do khả năng khám phá được cải thiện, không nhất thiết có nghĩa môi trường vừa xấu đi. Hãy xem thêm thời gian xác minh, mức độ rủi ro và tỷ lệ xử lý đúng hạn.

### 11.1. Quy trình xử lý phát hiện theo hàng đợi

Có thể tổ chức hàng đợi theo trạng thái:

~~~text
Detected
   |
   v
Unknown / Pending verification
   |
   +--> Confirmed managed asset --> Register / Harden
   |
   +--> Unauthorized asset ------> Restrict / Incident process
   |
   +--> Orphaned asset ----------> Owner search / Retire
   |
   +--> Third-party asset -------> Notify owner / Verify scope
   |
   +--> False positive ----------> Record evidence / Close
~~~

Mỗi chuyển trạng thái cần có người thực hiện, thời điểm, bằng chứng và lý do. Không đóng một phát hiện chỉ vì không tìm thấy tài sản trong lần kiểm tra tiếp theo; cần xác minh nó đã được thu hồi hoặc không còn liên quan.

## 12. Ví dụ thực tế: máy chủ cloud thử nghiệm không có owner

Một nhóm dự án tạo máy ảo trên cloud để kiểm thử tích hợp API. Máy ảo được cấp public IP và có service account truy cập một bucket dùng chung. Dự án kết thúc nhưng máy ảo vẫn hoạt động, không có tag owner và không xuất hiện trong CMDB.

Quy trình xử lý:

1. **Phát hiện:** cloud inventory ghi nhận một máy ảo có public IP nhưng thiếu owner và cost center.
2. **Xác minh:** đối chiếu project, billing, repository và nhóm phát triển để xác định người tạo và mục đích.
3. **Đánh giá:** xác nhận môi trường thử nghiệm, kiểm tra dữ liệu trong bucket, quyền của service account và các kết nối mạng theo nguồn được phép.
4. **Ưu tiên:** đánh giá mức phơi lộ, criticality của dữ liệu và quyền truy cập. Nếu service account có quyền rộng, xử lý quyền đó trước.
5. **Quyết định:** chủ sở hữu xác nhận dự án đã kết thúc và máy ảo không còn cần thiết.
6. **Thu hồi:** sao lưu hoặc xử lý dữ liệu theo chính sách, thu hồi service account, xóa máy ảo và public IP, rà soát DNS và firewall rule.
7. **Xác minh:** kiểm tra lại inventory và cấu hình cloud để xác nhận tài nguyên đã được thu hồi.
8. **Ngăn tái diễn:** bắt buộc tag owner, ngày hết hạn và ticket phê duyệt khi tạo máy ảo; cảnh báo khi resource thiếu metadata.

Ví dụ này cho thấy tài sản có thể phát sinh từ nhu cầu hợp lệ nhưng trở thành rủi ro khi không có quy trình bàn giao và thu hồi.

## 13. Mẫu bản ghi shadow asset

Một bản ghi phát hiện ban đầu nên hỗ trợ điều tra mà không giả định tài sản đã được xác minh.

~~~yaml
finding_id: SHADOW-2026-0042
observed_asset:
  type: cloud_virtual_machine
  identifier: vm-unknown-042
  public_endpoint: unknown
discovery:
  source: cloud_inventory
  observed_at: "2026-11-20T09:30:00Z"
  confidence: medium
classification:
  state: unknown
  suspected_environment: test
  owner_status: unverified
risk_context:
  exposure: public_ip_observed
  criticality: unknown
  sensitive_data: unverified
workflow:
  assignee: cloud-security-queue
  next_action: verify_owner
  due_date: "2026-11-22"
evidence:
  - inventory_record_id
  - cloud_account_reference
~~~

Đây là ví dụ minh họa. Không đưa thông tin xác thực hoặc dữ liệu nhạy cảm vào bản ghi. Khi có kết quả xác minh, cập nhật trạng thái, owner, criticality, exposure và quyết định xử lý cùng bằng chứng tương ứng.

## 14. Checklist quản lý shadow asset

Dùng checklist này khi vận hành chương trình attack surface inventory:

- [ ] Có nguồn dữ liệu từ CMDB, cloud, DNS, IAM, SaaS, mạng và CI/CD.
- [ ] Danh sách được chuẩn hóa và đối chiếu để phát hiện tài sản mới.
- [ ] Mỗi phát hiện có nguồn, thời điểm và độ tin cậy.
- [ ] Tài sản chưa xác minh được giữ trạng thái unknown.
- [ ] Quyền sở hữu được xác minh bằng bằng chứng phù hợp.
- [ ] Tài sản có owner nghiệp vụ và owner kỹ thuật.
- [ ] Mục đích, môi trường và thời hạn sử dụng được ghi nhận.
- [ ] Exposure, dữ liệu, criticality và phụ thuộc được đánh giá.
- [ ] Tài sản ngoài phạm vi được xử lý theo đúng quyền kiểm thử.
- [ ] Tài sản hợp lệ được đăng ký và áp dụng kiểm soát.
- [ ] Tài sản không cần thiết được thu hồi theo quy trình có phê duyệt.
- [ ] Danh tính, token, khóa và tích hợp liên quan được rà soát.
- [ ] Có log, cảnh báo và người tiếp nhận phát hiện.
- [ ] Có quy trình kết thúc dự án và thu hồi tài nguyên.
- [ ] Có chỉ số theo dõi thời gian xác minh và xử lý.
- [ ] Danh mục được rà soát theo lịch và theo sự kiện.

## 15. Những sai lầm thường gặp

**Coi mọi tài sản chưa có trong CMDB là tài sản độc hại:** một số tài sản có thể hợp lệ nhưng chưa đồng bộ dữ liệu. Cần xác minh trước khi kết luận.

**Chỉ tìm máy chủ và địa chỉ IP:** cách này bỏ sót SaaS, OAuth app, service account, API, bucket, repository và pipeline.

**Chỉ dựa vào một nguồn khám phá:** DNS, cloud inventory hoặc EDR đều có điểm mù riêng. Nên đối chiếu nhiều nguồn.

**Không gắn owner cho phát hiện:** phát hiện không có người chịu trách nhiệm sẽ dễ bị tồn đọng.

**Tự ý tắt tài sản chưa rõ chủ sở hữu:** việc thu hồi có thể làm gián đoạn nghiệp vụ hoặc gây mất dữ liệu. Cần xác minh và phê duyệt.

**Không xử lý danh tính liên quan:** xóa máy ảo nhưng để lại token, service account hoặc firewall rule có thể giữ nguyên đường tấn công.

**Đóng phát hiện khi tài sản tạm thời biến mất:** cần kiểm tra trạng thái thực tế và phụ thuộc trước khi đóng.

**Đếm số lượng mà bỏ qua mức rủi ro:** một tài khoản đặc quyền hoặc khóa ký bị bỏ quên có thể quan trọng hơn hàng trăm tài sản demo ít tác động.

**Không đưa quy trình vào vòng đời phát triển:** nếu chỉ quét sau khi tài sản đã tồn tại, shadow asset sẽ tiếp tục phát sinh.

## 16. Kết luận

Shadow asset tạo ra điểm mù trong attack surface vì tài sản có thể hoạt động, xử lý dữ liệu và kết nối tới hệ thống quan trọng mà không có owner hoặc kiểm soát tương xứng. Quản lý hiệu quả cần kết hợp khám phá nhiều nguồn, xác minh quyền sở hữu, đánh giá exposure và criticality, sau đó đăng ký, gia cố hoặc thu hồi theo quy trình có trách nhiệm.

Việc ngăn tài sản ngoài danh mục phát sinh cần gắn với cloud guardrail, quản lý SaaS, vòng đời danh tính, CI/CD và checklist kết thúc dự án. Danh mục phải được cập nhật liên tục để mọi điểm vào, luồng dữ liệu và quan hệ phụ thuộc quan trọng đều có người chịu trách nhiệm.

## Thuật ngữ cần nhớ

- **Shadow asset:** tài sản công nghệ đang được sử dụng hoặc vận hành nhưng chưa được ghi nhận hoặc quản lý đầy đủ.
- **Shadow IT:** việc sử dụng hệ thống hoặc dịch vụ công nghệ ngoài quy trình quản lý chính thức.
- **Orphaned asset:** tài sản không còn owner hoặc mục đích vận hành rõ ràng.
- **Unknown asset:** tài sản mới phát hiện chưa đủ bằng chứng để phân loại.
- **Asset inventory:** danh mục tài sản có định danh, owner, trạng thái và thông tin rủi ro.
- **Cloud guardrail:** chính sách và cơ chế kỹ thuật giới hạn cách tạo, cấu hình và sử dụng tài nguyên cloud.
- **Service identity:** danh tính máy hoặc dịch vụ dùng để truy cập tài nguyên.
- **Attack path:** chuỗi điểm vào, quyền và quan hệ có thể dẫn tới tác động bảo mật.
- **False positive:** phát hiện không phản ánh một tài sản hoặc rủi ro thực tế sau khi xác minh.

