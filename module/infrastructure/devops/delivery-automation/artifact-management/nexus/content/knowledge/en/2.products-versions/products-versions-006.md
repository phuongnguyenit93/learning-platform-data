# Phân biệt triển khai tự quản lý với dịch vụ Sonatype Cloud

> **Chương:** Sản phẩm và phiên bản  
> **Phạm vi:** Sonatype Nexus Repository trong chuỗi DevOps, quản lý artifact Maven, npm, Docker/OCI; tích hợp CI/CD, hosted/proxy/group repository, phân quyền, lưu giữ, sao lưu và xử lý sự cố.  
> **Thời điểm tham chiếu tài liệu sản phẩm:** tháng 11/2026. Những đặc điểm theo edition, gói thuê bao và phiên bản cần được xác nhận lại trước khi thiết kế hoặc triển khai thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt chính xác **self-hosted Nexus Repository** và **Sonatype Nexus Repository Cloud**, kể cả trường hợp tự cài Nexus trên AWS/Azure/GCP.
2. Xác định ai chịu trách nhiệm cho máy chủ, nâng cấp, tính sẵn sàng cao, bản sao lưu, định danh người dùng, quyền repository và dữ liệu artifact trong từng mô hình.
3. Nhận biết khác biệt có ảnh hưởng đến tích hợp **Maven, npm, Docker/OCI và CI/CD**: URL, token, kết nối mạng, cách truy cập server và API.
4. Đánh giá lựa chọn theo yêu cầu kiểm soát, bảo mật, mạng, chi phí tổng thể, vận hành và khả năng phục hồi.
5. Phác thảo kế hoạch chuyển từ self-hosted sang Cloud với bước kiểm thử và kiểm soát rủi ro.

## 1. Hai cách triển khai cùng một hệ thống quản lý artifact

**Sonatype Nexus Repository** là repository manager dùng để lưu trữ, phân phối và kiểm soát các package/artifact. Các định dạng thường gặp gồm Maven, npm và Docker/OCI. Khi chọn mô hình triển khai, câu hỏi chính là: **ai sở hữu và vận hành hạ tầng chạy Nexus?**

### 1.1. Tự quản lý (self-hosted)

Tổ chức **tự cài và quản trị** Nexus Repository trên hạ tầng do mình vận hành, chẳng hạn:

- Máy chủ vật lý hoặc VM trong datacenter nội bộ.
- VM, container hoặc Kubernetes trong tài khoản AWS, Azure hay Google Cloud của doanh nghiệp.
- Hệ thống hybrid kết nối mạng nội bộ với một hoặc nhiều đám mây.

Đội vận hành của tổ chức chịu trách nhiệm thiết kế máy chủ, hệ điều hành, Java/runtime phù hợp, cơ sở dữ liệu, blob store, kết nối mạng, TLS, giám sát, nâng cấp, backup và phục hồi. Doanh nghiệp có quyền kiểm soát sâu hơn đối với mạng, dữ liệu và lịch nâng cấp, đồng thời phải có năng lực duy trì những kiểm soát đó.

> **Điểm dễ nhầm:** Cài Nexus Repository lên một EC2 instance vẫn là **self-hosted**. Chỉ vì máy chạy trên một nền tảng cloud không làm hệ thống trở thành dịch vụ **Sonatype Nexus Repository Cloud**.

### 1.2. Sonatype Nexus Repository Cloud (SaaS)

**Nexus Repository Cloud** là dịch vụ Nexus Repository do **Sonatype cấp phát, vận hành và duy trì**. Sonatype quản lý hạ tầng, bảo trì, cập nhật và các thành phần nền tảng; khách hàng sử dụng tenant được cấp, cấu hình các repository và tích hợp pipeline/phân quyền trong phạm vi dịch vụ cho phép.

Người dùng vẫn làm việc với các khái niệm **hosted**, **proxy**, **group** và các client như Maven, npm, Docker. Tuy nhiên, các tùy chọn liên quan trực tiếp đến file hệ thống, cơ sở dữ liệu, blob store, realm hoặc tác vụ quản trị máy chủ có thể do Sonatype quản lý và không xuất hiện trong giao diện/API của khách hàng.

Theo tài liệu Sonatype, Nexus Repository có các edition và khả năng thương mại khác nhau. **Edition (Community, Pro, Pro+, Enterprise) và mô hình triển khai (self-hosted hay Cloud) là hai trục cần kiểm tra riêng**. Không mặc định gói Cloud nào cũng có mọi tính năng hoặc chỉ cần một thuê bao là dùng được mọi tính năng Repository Firewall, HA hay liên kết hệ thống khác. Xem chính sách entitlement hiện hành trong tài liệu sản phẩm và hợp đồng.

### 1.3. Sơ đồ ranh giới vận hành

~~~mermaid
flowchart TB
    subgraph SH["Self-hosted: doanh nghiệp vận hành"]
        SHC["CI/CD, Maven, npm, Docker"] --> SHR["Nexus Repository"]
        SHR --> SHD["Database + Blob store"]
        SHO["Nhóm vận hành"] --> SHI["Máy chủ / K8s / TLS / backup / upgrade / HA"]
        SHI --> SHR
    end

    subgraph SAAS["Nexus Repository Cloud: Sonatype vận hành nền tảng"]
        CC["CI/CD, Maven, npm, Docker"] --> CR["Nexus tenant"]
        SO["Sonatype"] --> CI["Nền tảng, database, blob store, backup, upgrade, HA"]
        CI --> CR
        CU["Khách hàng"] --> CFG["Repository, quyền, token, retention, tích hợp"]
        CFG --> CR
    end
~~~

Sơ đồ mô tả trách nhiệm chính; một số trách nhiệm là **chia sẻ**. Chẳng hạn Sonatype vận hành backup nền tảng Cloud, nhưng khách hàng vẫn phải quyết định giữ artifact nào, cấp quyền ai được xóa, và xác nhận quy trình khôi phục đáp ứng yêu cầu kinh doanh của mình.

## 2. Bảng so sánh tổng quan

| Tiêu chí | Nexus Repository self-hosted | Nexus Repository Cloud |
| --- | --- | --- |
| **Hạ tầng** | Khách hàng chọn và vận hành datacenter, VM, Kubernetes hoặc tài khoản cloud | Sonatype cấp phát và vận hành dịch vụ |
| **Trách nhiệm máy chủ** | Khách hàng quản lý OS/runtime, tài nguyên, mạng, bảo trì | Sonatype quản lý nền tảng; khách hàng quản lý cấu hình nghiệp vụ được cho phép |
| **Nâng cấp phiên bản** | Khách hàng lựa chọn phiên bản và lịch nâng cấp, chuẩn bị rollback | Sonatype cập nhật dịch vụ theo lịch phát hành Cloud |
| **High Availability** | Khách hàng thiết kế/triển khai; khả năng và điều kiện phụ thuộc kiến trúc, edition | HA, failover và đa vùng khả dụng do Sonatype quản lý theo dịch vụ |
| **Backup/DR** | Khách hàng bảo vệ database, blob store và cấu hình; tự kiểm thử restore | Sonatype thực hiện backup/phục hồi nền tảng; khách hàng cần xác nhận RPO/RTO và quy trình yêu cầu hỗ trợ |
| **Tùy chỉnh hệ thống** | Có quyền trực tiếp theo môi trường tự quản lý | Bị giới hạn ở tính năng/API cho phép; không có quyền tùy ý vào hệ điều hành/file hệ thống |
| **Người dùng và xác thực** | Có thể cấu hình local users, LDAP/AD, SSO, realms tùy phiên bản/edition | Xác thực tập trung qua Sonatype Cloud và IdP; không quản lý local users hoặc LDAP trực tiếp như self-hosted |
| **Truy cập ẩn danh** | Có thể cho phép nếu chính sách và cấu hình phù hợp | Không hỗ trợ anonymous access tới tenant |
| **Hosted/proxy/group** | Có; khách hàng quản lý | Có; khách hàng cấu hình trong phạm vi quyền và gói dịch vụ |
| **Maven/npm** | Client kết nối endpoint của tổ chức | Client kết nối endpoint của tenant Cloud |
| **Docker/OCI routing** | Có thể dùng path, port connector và một số dạng subdomain tùy edition/cấu hình | **Path-based routing** là cách được hỗ trợ; không dùng Docker connector port hay subdomain routing |
| **Quy mô lưu trữ** | Phụ thuộc hạ tầng/blob store tự cấp | Dịch vụ co giãn theo mức sử dụng; chịu điều kiện thuê bao và mô hình tính phí |
| **Chi phí** | Phần mềm/thuê bao, VM/K8s, database, storage, mạng, nhân sự và rủi ro vận hành | Phí dịch vụ/mức tiêu thụ và các chi phí mạng/tích hợp phù hợp hợp đồng |
| **Điều tra sự cố** | Có thể truy cập trực tiếp host, log, database và storage theo quyền nội bộ | Sử dụng giao diện/API/log được cung cấp; việc cần truy cập tầng server thường thông qua hỗ trợ Sonatype |
| **Phụ thuộc nhà cung cấp** | Tự kiểm soát môi trường nhưng vẫn phụ thuộc hỗ trợ và đặc điểm phần mềm Nexus | Phụ thuộc thêm vào lịch nâng cấp, điều kiện SaaS, kết nối mạng và quy trình hỗ trợ Sonatype |

**Lưu ý:** Bảng là mô tả thực hành, không phải ma trận bản quyền. Một tính năng hiện diện trong Nexus Repository chưa chắc được bật cho mọi edition hoặc tenant. Sonatype duy trì [bảng đối chiếu self-hosted và Cloud](https://help.sonatype.com/en/feature-parity-with-sonatype-cloud.html) và [tài liệu về edition](https://help.sonatype.com/en/sonatype-nexus-repository.html); nên tra cứu lại trước khi ra quyết định.

## 3. Trách nhiệm vận hành: ai làm việc gì?

### 3.1. Self-hosted: kiểm soát sâu đi kèm nhiều nhiệm vụ

Một triển khai self-hosted cần đội vận hành phụ trách ít nhất các nhóm công việc sau:

1. **Thiết kế tài nguyên:** CPU, RAM, dung lượng và IOPS; sizing dựa trên số repository, số artifact, tốc độ tải/publish và tăng trưởng.
2. **Database và blob store:** lựa chọn cấu hình được hỗ trợ, theo dõi tình trạng, sao lưu nhất quán và khôi phục.
3. **Hệ điều hành và runtime:** cập nhật bản vá bảo mật, Java tương thích, chứng chỉ TLS, reverse proxy và firewall mạng.
4. **Khả dụng:** giám sát health, xử lý restart, xây dựng HA hoặc DR nếu yêu cầu nghiệp vụ và edition cho phép.
5. **Nâng cấp:** đọc release notes, thử trên môi trường kiểm thử, chuẩn bị đường rollback và lịch bảo trì.
6. **Quản trị Nexus:** tạo hosted/proxy/group, phân quyền đọc/ghi, chính sách cleanup, kết nối upstream, token/secret.
7. **Sự cố:** thu thập log, theo dõi lỗi HTTP, thiếu dung lượng, upstream timeout, dữ liệu bất nhất, khôi phục dịch vụ.

Đổi lại, đội ngũ có thể áp dụng quy định nội bộ rất chặt về vùng mạng, proxy, vị trí dữ liệu và lịch thay đổi. Nhưng quyền truy cập root/administrator **không tự làm hệ thống an toàn hoặc sẵn sàng cao** nếu chưa có giám sát, thay đổi có kiểm soát và diễn tập restore.

### 3.2. Cloud: Sonatype vận hành nền tảng, khách hàng vận hành cách sử dụng

Trong Cloud, Sonatype xử lý việc cấp phát môi trường, cập nhật, bảo trì thành phần hệ thống, backup và các cơ chế HA mà dịch vụ cung cấp.

Khách hàng vẫn phải chủ động:

- Thiết kế **repository topology** theo format, môi trường và nhóm sản phẩm.
- Cấu hình **hosted/proxy/group**, upstream, quy tắc cleanup và thời gian giữ bản rollback.
- Kết nối **IdP/SSO**, mời người dùng, ánh xạ role và cấp quyền repository theo nguyên tắc ít quyền nhất.
- Cấp token cho CI/CD, bảo vệ secret, xoay vòng token và thu hồi khi không dùng.
- Cho phép kết nối mạng của build runner đến tenant và các endpoint cần thiết để tải artifact.
- Theo dõi lượng sử dụng, thay đổi chính sách và sự cố từ góc nhìn dịch vụ/ứng dụng.
- Làm việc với Sonatype Support về dữ liệu tầng dưới, yêu cầu restore, sự cố nền tảng và thông số vận hành nằm ngoài quyền tenant.

Một bảng phân công mẫu:

| Hoạt động | Self-hosted | Cloud |
| --- | --- | --- |
| Vá OS/Java và bảo trì host | Nhóm hạ tầng khách hàng | Sonatype |
| Chạy và kiểm chứng backup tầng nền tảng | Nhóm vận hành khách hàng | Sonatype vận hành; khách hàng xác nhận yêu cầu phục hồi |
| Xác định ai được publish release | Nhóm quản trị repository/DevOps | Nhóm quản trị repository/DevOps của khách hàng |
| Dọn snapshot không còn sử dụng | Khách hàng thiết kế và thực thi cleanup | Khách hàng cấu hình cleanup được cung cấp; Sonatype vận hành nền tảng |
| Thu hồi token CI bị lộ | Khách hàng | Khách hàng |
| Xử lý sự cố host/DB/blob store | Khách hàng trực tiếp | Sonatype, thông qua kênh hỗ trợ |
| Xác nhận phiên bản artifact đang chạy production | Đội sản phẩm/CD | Đội sản phẩm/CD |

Điều cần nhớ là **quản lý hạ tầng** và **quản lý vòng đời artifact** là hai trách nhiệm khác nhau.

## 4. Khác nhau về phiên bản, edition và nâng cấp

### 4.1. Phiên bản phần mềm và edition không giống nhau

- **Phiên bản (release/version):** bản phần mềm Nexus Repository có thay đổi, vá lỗi và tính năng theo thời gian. Self-hosted dùng các bản cài đặt Nexus Repository 3 có mã phiên bản cụ thể.
- **Edition/tier:** phạm vi tính năng theo giấy phép hoặc thuê bao; các tên sản phẩm có thể gồm Community, Pro, Pro+ và Enterprise tùy hình thức cung cấp.
- **Mô hình triển khai:** self-hosted hoặc Cloud; quyết định ai chạy nền tảng và các thao tác hệ thống được phép.

Ví dụ: một đội dùng phiên bản self-hosted 3.x trên Kubernetes và một đội dùng Cloud đều có thể cấu hình Maven hosted/proxy. Nhưng khả năng bổ sung, trải nghiệm giao diện, lịch có tính năng mới và quyền cấu hình máy chủ có thể khác nhau.

### 4.2. Vòng đời cập nhật

**Self-hosted:** đội vận hành lên lịch nâng cấp bản cụ thể, đánh giá thay đổi về database, plugin, format và runtime; backup rồi kiểm thử trước khi nâng cấp production. Điều này giúp kiểm soát thời điểm thay đổi nhưng cũng có nguy cơ chậm cài bản vá nếu đội ngũ thiếu nguồn lực.

**Cloud:** Sonatype cập nhật tenant qua các đợt phát hành dịch vụ. Đội khách hàng không trực tiếp lựa chọn từng bản chạy trên server hay điều chỉnh thời gian vá Java/OS; vì vậy cần theo dõi release notes Cloud và kiểm thử các workflow CI/CD quan trọng khi có thay đổi.

Hai kênh tài liệu cập nhật riêng:

- [Nexus Repository Cloud release notes](https://help.sonatype.com/en/2026-nexus-repository-cloud-release-notes.html)
- [Nexus Repository self-hosted 2026 release notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html)

**Quy tắc:** không dùng duy nhất số phiên bản self-hosted để suy ra mọi hành vi của Cloud và ngược lại. Kiểm tra tính năng được hỗ trợ trong đúng môi trường/edition đang dùng.

## 5. Khác biệt về xác thực, quyền và bảo mật

### 5.1. Self-hosted

Tổ chức có thể kết hợp các cơ chế xác thực được hỗ trợ như local users, LDAP/Active Directory, SSO và các realm do quản trị viên cấu hình. Quyền đọc, browse, thêm mới, chỉnh sửa hoặc xóa nội dung repository được quản lý riêng bằng role/privilege.

Có thể cho phép **anonymous read** trong một số repository nếu mô hình bảo mật cho phép. Đây là một lựa chọn rủi ro cần xem xét, không phải cấu hình bắt buộc. Việc dùng tài khoản chung hoặc quyền quản trị cho CI thường tạo phạm vi thiệt hại quá lớn khi token bị lộ.

### 5.2. Cloud

Cloud sử dụng cơ chế định danh tập trung và có thể tích hợp với **Identity Provider (IdP)** của tổ chức; khách hàng không tự quản lý local users, LDAP connector hay security realms theo cách có trên self-hosted. **Cloud không hỗ trợ anonymous access**: công cụ và người dùng cần xác thực.

Dù đăng nhập UI bằng SSO, Maven/npm/Docker thường cần **user token hoặc loại token dịch vụ phù hợp với entitlement và cấu hình hiện hành**. Token phải được cấp quyền repository tối thiểu, lưu trong CI secret manager và xoay vòng định kỳ.

Đừng nhầm hai lớp quyền:

- **Authentication:** xác minh danh tính của người dùng, tài khoản dịch vụ hoặc pipeline.
- **Authorization:** quyết định danh tính đó được đọc gói nào, publish ở đâu và có thể xóa hay quản lý repository nào.

Ví dụ, tài khoản CI chỉ publish thư viện Maven phải có quyền upload tới **maven-releases** nhưng không cần quyền quản lý user hoặc xóa toàn bộ repository.

### 5.3. Các câu hỏi bảo mật phải xác nhận

Trước khi triển khai, kiểm tra chính sách token, SSO/MFA, RBAC, egress mạng, vị trí dữ liệu, log kiểm toán, chính sách giữ log và quy trình yêu cầu hỗ trợ. Cloud loại bỏ nhiều công việc bảo trì host nhưng không tự động bảo đảm repository được phân quyền đúng hoặc artifact đã đạt yêu cầu chất lượng/bảo mật.

Các tính năng đánh giá package, ngăn phần mềm độc hại, kiểm tra giấy phép hoặc chính sách bảo mật có thể phụ thuộc các gói Repository Firewall/Pro+/sản phẩm tích hợp. **Không kết luận một artifact an toàn chỉ vì nó được lưu trên Nexus**, ở cả hai mô hình.

## 6. Kết nối mạng và endpoint: khác biệt có thể gây lỗi thực tế

### 6.1. Đường đi của yêu cầu tải artifact

Self-hosted thường truy cập domain do tổ chức kiểm soát. Cloud có hostname của tenant, ví dụ:

- Self-hosted minh họa: **https://nexus.internal.example/**
- Cloud minh họa: **https://tenant-a.repo.sonatype.app/**

Với các gói nhị phân trong Cloud, một yêu cầu có thể đi theo luồng:

~~~mermaid
sequenceDiagram
    participant CI as CI Runner / Maven
    participant N as Nexus Cloud Tenant
    participant S as Private S3 bucket (Sonatype managed)
    CI->>N: GET artifact (authenticated)
    N-->>CI: Redirect tới pre-signed S3 URL
    CI->>S: GET binary qua URL tạm thời
    S-->>CI: Nội dung artifact
~~~

Tài liệu Sonatype mô tả Cloud có thể trả đường dẫn tải nhị phân qua **pre-signed S3 URL** tạm thời. Điều đó có ảnh hưởng lớn khi build runner đi qua proxy doanh nghiệp: ngoài hostname tenant, kết nối tới bucket URL của tenant cũng cần được phép. Không nên đưa từng URL ký tạm thời vào allowlist vì chúng thay đổi.

Ví dụ tổng quát:

~~~text
https://<tenant>.repo.sonatype.app
https://<tenant-identifier>.s3.amazonaws.com
~~~

Đây là hai loại hostname phục vụ các bước khác nhau của cùng một lượt tải. Cần lấy hostname/bucket pattern chính xác từ thông tin tenant và tài liệu Sonatype; không suy đoán từ tên repository.

Cloud cũng có phương án **AWS PrivateLink** theo điều kiện dịch vụ và thiết kế mạng tương ứng. Không mặc định Cloud đồng nghĩa tất cả lưu lượng buộc phải đi qua Internet công cộng, nhưng cũng không giả định Cloud hoạt động trong môi trường air-gapped không có đường kết nối được hỗ trợ.

### 6.2. Docker/OCI: chú ý đặc biệt đến routing

Các CLI Docker/OCI sử dụng registry API với quy tắc hostname/đường dẫn riêng, khác Maven/npm.

**Self-hosted:** tùy cấu hình và edition, có thể công bố registry qua connector port, path-based routing hoặc subdomain được hỗ trợ.

**Nexus Repository Cloud:** tài liệu hiện hành cho biết **chỉ hỗ trợ path-based routing**; người dùng không tự tạo Docker port connector hay Docker subdomain routing cho tenant. Realms cần thiết được Sonatype quản lý.

Ví dụ *minh họa* đối với Docker hosted repository tên **docker-hosted**:

~~~bash
# Self-hosted: ví dụ registry dùng cổng connector 5000
docker login registry.internal.example:5000
docker tag inventory-api:1.4.0 registry.internal.example:5000/team/inventory-api:1.4.0
docker push registry.internal.example:5000/team/inventory-api:1.4.0

# Cloud: repository nằm trong đường dẫn sau hostname tenant
docker login tenant-a.repo.sonatype.app
docker tag inventory-api:1.4.0 tenant-a.repo.sonatype.app/docker-hosted/team/inventory-api:1.4.0
docker push tenant-a.repo.sonatype.app/docker-hosted/team/inventory-api:1.4.0
~~~

Ví dụ giả định Docker CLI, DNS, TLS, repository và quyền publish đã cấu hình hợp lệ. Địa chỉ và cách route phải kiểm tra với tenant/phiên bản thực tế. Trong CI, sử dụng token từ secret manager và **docker login --password-stdin** hoặc cơ chế đăng nhập được hỗ trợ để không làm lộ secret trong câu lệnh/log.

**Hệ quả khi di chuyển:** không chỉ thay tên miền registry nếu pipeline cũ dùng **host:port**. Cần cập nhật đầy đủ đường dẫn image, thiết lập đăng nhập, Kubernetes image references, imagePullSecrets, whitelist và các bước CD có lưu digest.

## 7. Hosted, proxy, group: giống nhau về khái niệm, khác về quản trị nền tảng

Cả self-hosted và Cloud đều phục vụ nhu cầu quản lý artifact theo các loại repository:

| Loại repository | Vai trò | Công việc do khách hàng quyết định ở cả hai mô hình |
| --- | --- | --- |
| **Hosted** | Lưu package/image do nội bộ publish | Tên, format, quyền ghi, quy ước phiên bản, chính sách giữ lại |
| **Proxy** | Lấy và cache dependency từ upstream | Upstream nào được phép, quyền đọc, chính sách cache/phân phối |
| **Group** | Kết hợp repository thành một endpoint tiêu thụ theo format | Member, thứ tự, nhóm được xem/đọc |

**Ví dụ tổ chức:** dùng **maven-releases** và **maven-snapshots** (hosted), **maven-central-proxy** (proxy), **maven-public** (group). Developer và CI dùng **maven-public** để resolve dependency; pipeline phát hành publish rõ ràng đến hosted đích.

Tương tự, npm có thể dùng **npm-hosted**, **npm-proxy**, **npm-group**. Docker/OCI dùng hệ thống repository và routing tương thích với registry API. Những tên này là quy ước ví dụ, không phải tên bắt buộc.

Trong self-hosted, quản trị viên còn có thể xử lý database, blob store và tác vụ vận hành host liên quan các repository. Trong Cloud, người quản trị tenant tập trung vào repository, quyền, token, cleanup và tích hợp; các thành phần hệ thống do Sonatype vận hành.

## 8. Tích hợp Maven và npm với CI/CD

### 8.1. Maven: thay endpoint, giữ logic publish/resolve

Một pipeline Maven điển hình xác định:

- **Repository đọc dependency**: thường là **maven-public**.
- **Repository publish release**: **maven-releases**.
- **Repository publish snapshot**: **maven-snapshots**.
- **Credentials**: được CI chèn qua settings.xml từ secret an toàn; server ID trong file settings phải khớp cấu hình deploy.

Ví dụ URL tương ứng:

| Chức năng | Self-hosted | Cloud |
| --- | --- | --- |
| Đọc dependency | https://nexus.internal.example/repository/maven-public/ | https://tenant-a.repo.sonatype.app/repository/maven-public/ |
| Publish release | https://nexus.internal.example/repository/maven-releases/ | https://tenant-a.repo.sonatype.app/repository/maven-releases/ |
| Publish snapshot | https://nexus.internal.example/repository/maven-snapshots/ | https://tenant-a.repo.sonatype.app/repository/maven-snapshots/ |

Trong file **pom.xml**, pipeline có thể cấu hình đích publish:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://tenant-a.repo.sonatype.app/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://tenant-a.repo.sonatype.app/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Ví dụ này minh họa Cloud; với self-hosted chỉ đổi endpoint tương ứng. **distributionManagement** chọn nơi publish, còn mirror/group dùng tải dependency thường được khai báo trong **settings.xml**. Mật khẩu/token không được nhúng vào source code.

Lệnh build minh họa:

~~~bash
mvn -B -s /path/to/ci-settings.xml deploy
~~~

Nếu chuyển sang Cloud mà tải binary lỗi sau redirect, cần kiểm tra cả kết nối của runner đến tenant và endpoint S3 pre-signed (mục 6).

### 8.2. npm: bảo đảm registry và token đi cùng nhau

Ví dụ đối với tenant Cloud:

~~~bash
npm ci --registry=https://tenant-a.repo.sonatype.app/repository/npm-group/
npm publish --registry=https://tenant-a.repo.sonatype.app/repository/npm-hosted/
~~~

Trong self-hosted, URL dùng hostname/đường dẫn do tổ chức cấu hình. **npm ci** tải theo lockfile và registry tương ứng; lockfile có thể ghi URL cụ thể, nên cần rà soát khi thay endpoint. Tài khoản dùng publish phải có quyền ghi vào hosted; token cần được cấu hình an toàn trong môi trường CI.

**Kết luận kỹ thuật:** Maven và npm phần lớn giữ nguyên logic build. Công việc chuyển mô hình là chuyển **URL, xác thực, quyền truy cập và cấu hình mạng**, rồi kiểm chứng rằng pipeline thực sự tải/publish đúng phiên bản.

## 9. Sao lưu, lưu giữ và phục hồi

### 9.1. Self-hosted: doanh nghiệp tự giữ khả năng restore

Quy trình backup cần bảo vệ tập dữ liệu liên quan, gồm **database/metadata**, **blob store chứa binary** và thông tin cấu hình/secret cần thiết theo kiến trúc. Việc chỉ copy riêng blob store không bảo đảm khôi phục được một Nexus Repository nhất quán.

Ví dụ một chu kỳ quản trị:

1. Xác định RPO (mức mất dữ liệu chấp nhận được) và RTO (thời gian phục hồi mục tiêu).
2. Chọn cơ chế backup/snapshot phù hợp phiên bản, database và nơi lưu blob; bảo đảm tính nhất quán.
3. Lưu backup ở vùng tách biệt, mã hóa và kiểm soát quyền.
4. Kiểm tra khả năng đọc artifact và publish/resolve trên môi trường **restore thử nghiệm**.
5. Ghi runbook khi database lỗi, blob store đầy, node hỏng hoặc cần dựng môi trường mới.

Nếu cần HA/DR, kiến trúc phải xét load balancer, cơ sở dữ liệu được hỗ trợ, shared storage, edition và giới hạn của cách triển khai. Không mặc định cứ thêm nhiều pod Nexus là có HA đúng.

### 9.2. Cloud: backup nền tảng do Sonatype quản lý, retention vẫn do khách hàng xác định

Nexus Repository Cloud có hoạt động backup và khôi phục nền tảng do Sonatype vận hành. Khách hàng thường **không có quyền trực tiếp đọc/copy file backup từ server**, và các thao tác can thiệp tầng database/blob store hoặc xuất dữ liệu qua filesystem cần tuân theo cơ chế hỗ trợ được cung cấp.

Tuy vậy, chính sách artifact vẫn ảnh hưởng trực tiếp đến khả năng rollback:

- Giữ phiên bản release đang chạy production và những bản rollback bắt buộc.
- Làm rõ thời hạn lưu snapshot, cache và artifact thử nghiệm.
- Không bật cleanup trên nhóm repository chưa được kiểm tra tác động.
- Ghi nhận artifact ID/digest liên kết với commit và build; kiểm thử việc pull bản đã phát hành.
- Trao đổi trước về RPO/RTO, phạm vi restore, quy trình mở yêu cầu và thời gian xử lý sự cố theo hợp đồng hỗ trợ.

Trong Cloud, **chi phí lưu trữ/egress** có thể tăng theo mức sử dụng; retention là quyết định về vận hành **và** chi phí. Trong self-hosted, cleanup giúp tránh thiếu disk/chi phí mở rộng hạ tầng, nhưng cũng cần bảo toàn artifact để rollback.

## 10. Chi phí tổng thể và ranh giới kiểm soát

Đừng so sánh chỉ bằng giá thuê VM và giá gói Cloud. Nên lập tổng chi phí sở hữu (**Total Cost of Ownership – TCO**) theo cùng kỳ, cùng mức tải và cùng mục tiêu dịch vụ.

**Self-hosted – các khoản cần tính:**

- License/edition (nếu dùng tính năng thương mại).
- VM/Kubernetes, database, disk/blob storage, backup/DR, mạng và lưu lượng.
- Nhân lực triển khai, vá lỗi, bảo trì, theo dõi, trực sự cố và diễn tập restore.
- Chi phí dự phòng dung lượng, HA/DR và rủi ro ngừng dịch vụ.

**Cloud – các khoản cần tính:**

- Phí thuê bao/điều kiện thương mại của tier dịch vụ.
- Mức tiêu thụ thực tế, đặc biệt **storage** và **egress** theo cách tính trong hợp đồng.
- Kết nối mạng, PrivateLink (nếu có), hệ thống IdP và vận hành quyền/token.
- Công việc di chuyển, kiểm thử, điều chỉnh CI/CD và quản trị repository.
- Quy trình hỗ trợ/SLA và phụ thuộc vào chính sách thay đổi của nhà cung cấp.

Một công thức đánh giá khái niệm:

~~~text
TCO self-hosted =
    phần mềm/thuê bao + hạ tầng + lưu trữ + backup/DR
  + vận hành/nhân lực + mạng + rủi ro và dự phòng

TCO Cloud =
    thuê bao + lưu trữ/egress theo hợp đồng
  + kết nối/tích hợp + quản trị tenant + di chuyển + hỗ trợ liên quan
~~~

**Không tự áp một mức giá cố định** vì giá và entitlement thay đổi theo hợp đồng, tier, mức tiêu thụ và thời điểm. Khi so sánh, dùng số đo thực tế: GB đang lưu, GB tải xuống mỗi tháng, số lượt build, kích thước image và thời hạn giữ release.

## 11. Những điểm phải kiểm tra trước khi chuyển từ self-hosted sang Cloud

Di chuyển một kho artifact không đơn thuần là copy JAR hoặc thay một URL.

### Bước 1: Kiểm kê

Lập danh sách repository theo **format, type, endpoint, số artifact, tổng dung lượng, tốc độ tải/publish, chính sách cache/cleanup và quyền đọc/ghi**. Xác định pipeline, máy developer và hệ thống CD đang tham chiếu từng repository.

Đặc biệt ghi nhận:

- Docker dùng **port connector**, subdomain hay path?
- Maven sử dụng URL trong **pom.xml**, **settings.xml** hay CI variables?
- npm **package-lock.json**, **.npmrc** hoặc metadata có ghi URL cũ không?
- Tài khoản nào dùng local/LDAP, realm tùy chỉnh, user token?
- Có script quản trị chạy trực tiếp trên server/filesystem, OSGi/scripting API hoặc tác vụ tùy chỉnh không?
- Có thành phần cần anonymous read hoặc yêu cầu mạng kín không?

### Bước 2: Đối chiếu tính năng và ràng buộc

Kiểm tra edition/tier Cloud cho format và tính năng đang dùng, SSO/IdP, role, API, giới hạn truy cập hệ thống, đường kết nối và mô hình backup/restore. Những cơ chế local users, realm hoặc script trực tiếp ở self-hosted **không thể giả định được giữ nguyên** trong Cloud.

### Bước 3: Xây dựng lộ trình dữ liệu

Dùng tài liệu và công cụ di chuyển được Sonatype hỗ trợ cho phiên bản và nguồn dữ liệu của bạn. Sonatype có tài liệu **Instance Migrator** và quy trình chuyển **self-hosted sang Nexus Repository Cloud**. Không coi thao tác copy blob store, import/export filesystem hoặc sao lưu trực tiếp database vào Cloud như một API di chuyển phổ thông.

Cần kiểm kê những dữ liệu bắt buộc giữ nguyên: tọa độ package, version, checksum/digest, metadata liên quan, người dùng/role, repository/group mapping và trạng thái build đang dùng.

### Bước 4: Thử nghiệm end-to-end trên tenant đích

Kiểm chứng tối thiểu:

1. User và CI service identities có quyền đúng.
2. Maven **resolve → build → publish → tải lại** thành công.
3. npm **ci → publish → install** thành công.
4. Docker **login → push → pull → deploy theo digest** thành công với path-based routing.
5. Runner qua firewall/proxy tải được binary sau khi nhận redirect tới S3.
6. Artifact release và bản rollback quan trọng vẫn truy cập được.
7. Cleanup, quota/usage và quy trình hỗ trợ đáp ứng yêu cầu.

### Bước 5: Cutover và rollback

Chọn thời điểm chuyển, thiết kế cách xử lý các lần publish mới khi đang đồng bộ, chỉnh URL và secret theo nhóm pipeline, theo dõi tỷ lệ lỗi và chuẩn bị phương án quay lại endpoint cũ trong giới hạn dữ liệu đã được đồng bộ. Tránh để hai nơi cùng nhận bản release của một tọa độ mà không có quy tắc nhất quán.

**Không hứa “zero downtime” chỉ vì đích là Cloud**. Thời gian chuyển và khả năng rollback phụ thuộc phương pháp di chuyển, khối lượng dữ liệu, trạng thái ghi và đặc tính từng client.

## 12. Ba tình huống lựa chọn

### Tình huống A: công ty nhỏ, ít nhân sự vận hành

Công ty có nhiều dự án Maven/npm và Docker, cần kho tập trung, SSO, uptime tốt, nhưng không có người trực hệ thống hoặc kinh nghiệm restore database/blob store.

**Hướng xem xét:** Cloud thường đáng ưu tiên vì Sonatype vận hành nền tảng. Công ty vẫn phải dành người quản lý quyền, token, tên repository, retention và chi phí egress. Cần kiểm tra vùng dữ liệu, kết nối từ CI runner và điều khoản dịch vụ.

### Tình huống B: hệ thống trong mạng cô lập nghiêm ngặt

Một tổ chức yêu cầu toàn bộ artifact nằm trong vùng nội bộ và không cho kết nối outbound đến dịch vụ bên ngoài. CI chỉ được truy cập endpoint private trong datacenter.

**Hướng xem xét:** self-hosted thường phù hợp hơn nếu tổ chức đủ năng lực vận hành. Cloud chỉ khả thi khi mô hình mạng và ràng buộc pháp lý được giải quyết bằng phương án kết nối chính thức được hỗ trợ; không nên giả định mọi dịch vụ SaaS hoạt động trong mạng cô lập.

### Tình huống C: doanh nghiệp có nhiều nhóm và quy định phục hồi nghiêm ngặt

Doanh nghiệp có hàng chục nhóm, cần DR, khả năng truy vết, phân quyền granular và chỉ tiêu RPO/RTO cụ thể.

**Hướng xem xét:** không có lựa chọn mặc định. So sánh kiến trúc HA/backup có thể vận hành nội bộ với cam kết và quy trình phục hồi Sonatype cung cấp; đánh giá TCO, tính năng trong edition, quy định dữ liệu, kết nối và phương án chuyển đổi. Lựa chọn có thể khác nhau theo khu vực hoặc mức độ nhạy cảm của sản phẩm.

## 13. Bảng hỗ trợ quyết định thực hành

Dùng bảng sau để ghi nhận nhu cầu và bằng chứng trước khi đưa ra quyết định; không xem các dấu hiệu là kết luận tuyệt đối.

| Câu hỏi | Có xu hướng nghiêng về self-hosted khi… | Có xu hướng nghiêng về Cloud khi… |
| --- | --- | --- |
| Ai sẽ vận hành? | Có đội hạ tầng và lịch bảo trì/backup rõ ràng | Muốn Sonatype phụ trách hạ tầng nền tảng |
| Có cần truy cập tầng server? | Cần thao tác host, file, database hoặc runtime trực tiếp | Chỉ cần repository config và API được hỗ trợ |
| Mạng cho phép gì? | Chỉ cho phép tài nguyên tự quản lý trong vùng riêng | CI/clients kết nối tenant và các đường tải được hỗ trợ |
| Chính sách định danh? | Cần local/LDAP hoặc realm cấu hình riêng | Sử dụng IdP/SSO và mô hình identity của Sonatype Cloud |
| Yêu cầu dữ liệu/kiểm toán? | Buộc đặt dữ liệu tại môi trường cụ thể do công ty kiểm soát | Điều kiện dữ liệu, vùng lưu trữ, SLA Cloud đáp ứng |
| Thời gian nâng cấp? | Cần tự chọn lịch và kiểm soát phiên bản chính xác | Chấp nhận cập nhật dịch vụ do Sonatype vận hành |
| Kiểm soát chi phí? | Hạ tầng và nguồn lực sẵn có đem lại TCO phù hợp | Mức sử dụng và phí Cloud phù hợp, giảm gánh nặng vận hành |

Quy trình ra quyết định nên gồm **bộ yêu cầu bắt buộc**, thử nghiệm kỹ thuật, bảng đối chiếu hợp đồng và ước lượng chi phí dựa trên dữ liệu thật. Tránh chọn theo khẩu hiệu như “Cloud luôn rẻ hơn” hoặc “tự quản lý luôn bảo mật hơn”.

## 14. Các lỗi và hiểu lầm thường gặp

| Hiện tượng hoặc phát biểu | Cách hiểu và kiểm tra |
| --- | --- |
| “Nexus trên AWS là Nexus Cloud” | Nếu doanh nghiệp tự cài và vận hành trên EC2/EKS thì vẫn là self-hosted |
| “Cloud không cần quản trị nữa” | Cloud giảm việc quản trị host; vẫn cần quản trị repository, quyền, token, cleanup và tích hợp |
| “Cloud tải Maven metadata được nhưng JAR thì timeout” | Kiểm tra kết nối tới địa chỉ S3 sau redirect, proxy/allowlist và token |
| “Docker ở Cloud bị lỗi vì không mở port 5000” | Cloud dùng path-based routing; cập nhật image reference/registry URL cho đúng |
| “SSO dùng được trong UI thì Maven không cần token” | Client CLI vẫn cần phương thức xác thực được hỗ trợ và quyền repository |
| “Cloud đã backup nên không cần giữ release cũ” | Backup không thay quy tắc retention, phiên bản rollback và quy trình phát hành |
| “Self-hosted có HA khi chạy nhiều container” | Cần kiến trúc HA/DB/storage và edition hỗ trợ; số pod không đủ để kết luận |
| “Một bản Cloud chắc chắn giống mọi bản 3.x self-hosted” | Đối chiếu edition, tính năng, lịch release và API thực tế |
| “Di chuyển sang Cloud chỉ đổi hostname” | Còn authentication, Docker path, redirects, permissions, scripts và dữ liệu cũ |
| “Dùng Cloud thì không cần giám sát download/publish” | Cần giám sát ở góc nhìn workflow và SLO của nhóm phát triển, ngay cả khi Sonatype giám sát tầng host |

## 15. Bài tập và tự đánh giá

**Bài tập thiết kế:** Một tổ chức có 20 dự án Java, 10 frontend npm và 8 dịch vụ Docker. Hiện Nexus self-hosted chạy trên VM nội bộ; CI runner nằm trong AWS. Hệ thống dùng tài khoản LDAP, Docker push qua cổng 5000, repository **maven-public**, **npm-group**, **docker-hosted**. Tổ chức đang xem xét Cloud để giảm việc backup, nâng cấp và xử lý lỗi server.

Hãy lập bảng tối thiểu gồm các cột: **Hạng mục / Hiện trạng / Đích Cloud / Thay đổi cần làm / Cách kiểm chứng / Người chịu trách nhiệm**. Bảng nên có ít nhất sáu hạng mục:

1. Định danh và quyền: ánh xạ LDAP sang IdP/SSO, cấp token cho CI.
2. Docker: chuyển từ endpoint host:port sang path-based endpoint.
3. Maven/npm: thay URL, rà soát settings.xml, .npmrc, lockfile.
4. Network: từ AWS runner đến tenant và S3 URL phát sinh khi tải binary.
5. Dữ liệu: chiến lược migration có hỗ trợ, kiểm tra checksum/digest và bản rollback.
6. Vận hành: chính sách cleanup, TCO storage/egress, SLA/RPO/RTO và kênh support.

**Câu hỏi ôn tập:**

- Vì sao Nexus do doanh nghiệp tự vận hành trên GCP vẫn là self-hosted?
- Trong Cloud, ai chịu trách nhiệm giữ lại các artifact production cần rollback?
- Vì sao cấu hình Docker host:port có thể ngừng hoạt động khi chuyển sang Cloud?
- CI tải metadata qua Cloud bình thường nhưng không tải được binary: cần xem điều gì trước?
- Vì sao so sánh hai mô hình chỉ bằng phí license là chưa đủ?

**Đáp án định hướng:** (1) Vì quyền vận hành hạ tầng thuộc doanh nghiệp; (2) khách hàng xây dựng retention, Sonatype quản lý backup nền tảng; (3) Cloud hỗ trợ path-based routing; (4) quyền/token cùng đường chuyển hướng và allowlist tới S3; (5) vì cần tính cả hạ tầng, nhân lực, storage, egress, backup/DR, kết nối và hỗ trợ.

## 16. Tài liệu tham khảo chính thức

Các trang của Sonatype dưới đây là điểm kiểm tra cập nhật khi làm việc với hệ thống thực tế. Nội dung bài học trình bày theo tài liệu công khai được đối chiếu đến **30/11/2026**; nếu tính năng hoặc gói dịch vụ thay đổi, hãy dùng tài liệu và hợp đồng mới nhất của tenant.

1. [Sonatype Nexus Repository – Tổng quan sản phẩm và edition](https://help.sonatype.com/en/sonatype-nexus-repository.html)
2. [Feature Parity with Sonatype Cloud – Đối chiếu self-hosted và Cloud](https://help.sonatype.com/en/feature-parity-with-sonatype-cloud.html)
3. [Getting Started with Nexus Repository Cloud – Vận hành tenant, SSO, mạng, tải qua S3](https://help.sonatype.com/en/nexus-repository-cloud.html)
4. [Configure OCI Repository – Routing và xác thực OCI/Docker](https://help.sonatype.com/en/configure-oci-repository.html)
5. [License Management – Giấy phép self-hosted và thuê bao Cloud](https://help.sonatype.com/en/license-management.html)
6. [Nexus Repository Cloud Release Notes](https://help.sonatype.com/en/2026-nexus-repository-cloud-release-notes.html)
7. [2026 Self-Hosted Nexus Repository Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html)

## Kết luận

**Nexus Repository self-hosted** cho doanh nghiệp quyền kiểm soát sâu với hạ tầng và lịch thay đổi, đồng thời đặt trách nhiệm vận hành, backup và khả năng phục hồi lên đội nội bộ. **Sonatype Nexus Repository Cloud** chuyển phần lớn trách nhiệm nền tảng cho Sonatype, trong khi khách hàng vẫn sở hữu thiết kế repository, quyền truy cập, bảo vệ token, chính sách lưu giữ và chất lượng quy trình CI/CD.

Chọn mô hình dựa trên **ranh giới trách nhiệm, ràng buộc mạng/dữ liệu, edition, yêu cầu vận hành và TCO**. Với hệ sinh thái Maven, npm và Docker, cần đặc biệt kiểm thử **xác thực Cloud, đường dẫn OCI dạng path, URL package và chuyển hướng tải artifact qua S3** trước khi đưa pipeline vào sử dụng chính thức.
