# Đối chiếu Community Edition, Pro và Pro+ theo nhu cầu

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích giá trị chung của Sonatype Nexus Repository trong chuỗi build/phát hành và phân biệt **Community Edition (CE)**, **Pro** và **Pro+**.
- Đọc bảng tính năng theo đúng nhu cầu: sức chứa, tính sẵn sàng, xác thực, lưu trữ, sao lưu/khôi phục, chính sách tiếp nhận dependency và chi phí vận hành.
- Dùng dữ liệu thực tế về component, request, yêu cầu SLA/RPO/RTO và rủi ro chuỗi cung ứng để đề xuất phiên bản phù hợp.
- Lập kế hoạch thử nghiệm, nâng cấp và nghiệm thu khi đưa Nexus Repository vào CI/CD.

> **Mốc tham chiếu: 30/11/2026.** Sonatype giới thiệu **Pro+** từ dòng Nexus Repository **3.97.0** (10/2026). Hãng cũng đã có **Enterprise** từ dòng 3.98.0; bài này tập trung ba phiên bản CE, Pro, Pro+ theo đề bài. Tên gói, quyền sử dụng và tính năng có thể thay đổi theo phiên bản/phương thức triển khai; hãy đối chiếu tài liệu chính thức và hợp đồng trước khi mua hoặc nâng cấp.

## 1. Tại sao cần phân biệt các phiên bản?

Nexus Repository là điểm quản lý tập trung các gói và bản build mà nhóm phát triển dùng hằng ngày: thư viện Maven, npm, PyPI, NuGet, container image Docker/OCI, Helm chart và nhiều định dạng khác. Trong chuỗi delivery automation, nó giúp CI/CD lấy dependency qua một địa chỉ được kiểm soát, lưu artifact nội bộ và tái sử dụng các bản đã phát hành.

Ba khái niệm repository cần nắm trước khi so sánh phiên bản:

| Kiểu repository | Vai trò | Ví dụ sử dụng |
|---|---|---|
| **Hosted** | Lưu nội dung do tổ chức publish | JAR phiên bản nội bộ, npm package riêng, image ứng dụng |
| **Proxy** | Làm điểm truy cập/cache tới kho bên ngoài | Maven Central, npm registry, Docker Hub |
| **Group** | Cung cấp một URL đọc chung, kết hợp nhiều hosted/proxy phù hợp định dạng | Maven group cho developer và CI, npm group cho toàn bộ dự án |

**CE, Pro và Pro+ đều giải quyết bài toán artifact repository cốt lõi.** Bản quyền cao hơn thường được lựa chọn vì yêu cầu *vận hành ổn định, quản trị doanh nghiệp hoặc kiểm soát dependency ngay lúc đi vào tổ chức*, chứ không phải chỉ vì muốn dùng Maven/npm/Docker.

Chẳng hạn, một nhóm năm người có thể triển khai CE, tạo Maven hosted/proxy/group, cấu hình Jenkins và phân quyền upload. Một tổ chức nhiều nhóm với yêu cầu downtime rất thấp, đăng nhập qua IdP doanh nghiệp và khôi phục sau sự cố sẽ xem xét Pro. Nếu quy trình còn buộc tự động chặn gói độc hại, gói có giấy phép không được phép hoặc dependency rủi ro trước khi build tiêu thụ, Pro+ là lựa chọn cần đánh giá.

## 2. Bảng so sánh để ra quyết định

Các mức dưới đây tổng hợp từ [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html), [Nexus Repository Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html) và [Community Edition Onboarding](https://help.sonatype.com/en/ce-onboarding.html) của Sonatype.

| Tiêu chí | Community Edition | Pro | Pro+ |
|---|---|---|---|
| **Đối tượng phù hợp** | Cá nhân, nhóm nhỏ, repository chưa phải dịch vụ tối quan trọng | Nhiều nhóm, CI/CD production, cần khả năng phục hồi và hỗ trợ chính thức | Tổ chức cần cả năng lực Pro **và** kiểm soát rủi ro dependency khi tiếp nhận |
| **Giấy phép/chi phí** | Miễn phí; tổ chức tự vận hành | Có phí, theo gói/hợp đồng và mức sử dụng | Có phí; bổ sung quyền Repository Firewall |
| **Cách triển khai** | Self-hosted | Self-hosted; có dịch vụ cloud do Sonatype quản lý | Self-hosted; có dịch vụ cloud do Sonatype quản lý |
| **Giới hạn CE công bố** | Tối đa **40.000 components** và **100.000 requests/ngày** | Không áp ngưỡng miễn phí CE; xem định mức thương mại trong hợp đồng | Tương tự Pro; xem định mức thương mại trong hợp đồng |
| **Maven/npm/Docker và các định dạng phổ biến** | Có, tùy yêu cầu kỹ thuật của từng format | Có | Có |
| **Hosted/proxy/group, REST API, quyền truy cập cơ bản** | Có | Có | Có |
| **PostgreSQL ngoài, LDAP, backup/restore cơ bản** | Có | Có | Có |
| **High Availability/cluster và lựa chọn triển khai resilient** | Không có theo danh mục tính năng CE | Có | Có |
| **SSO doanh nghiệp qua SAML/OIDC** | Không có theo bảng edition | Có | Có |
| **Replication phục vụ DR, khôi phục component bị xóa nhầm** | Không có tính năng nâng cao này | Có | Có |
| **Component tagging, staging/build promotion** | Không có theo feature matrix | Có | Có |
| **Tự động chặn/cách ly malware khi tải dependency** | Không có Repository Firewall tích hợp | Có thể kết hợp khi mua quyền Firewall riêng | **Bao gồm quyền Repository Firewall** |
| **Policy gate theo CVSS, risk, tuổi gói; kiểm soát giấy phép** | Không tích hợp | Cần quyền Firewall bổ sung | Có qua Firewall, cần cấu hình chính sách |
| **Kiểm soát dependency do AI agent/MCP sử dụng** | Không tích hợp | Cần giải pháp/quyền phù hợp | Có trong phạm vi Firewall và định dạng được hỗ trợ |
| **Kênh hỗ trợ thương mại của hãng** | Chủ yếu tài liệu/cộng đồng | Có theo gói hợp đồng | Có theo gói hợp đồng |

**Hai lưu ý dễ nhầm:**

1. **Có format không đồng nghĩa có bảo vệ supply chain.** Ví dụ cả ba phiên bản có thể phục vụ npm; khả năng chặn một bản npm chứa malware trước khi tải về là một yêu cầu khác, cần Repository Firewall và cấu hình đúng.
2. **Lưu trữ cloud cần kiểm tra riêng.** Bảng feature chi tiết của Sonatype đánh dấu **AWS S3 Blob Stores** có trong CE, nhưng trang so sánh edition gộp cloud blob storage (S3/Azure/GCS) vào nhóm Pro trở lên. Hai trang không hoàn toàn đồng nhất ở điểm này. Với yêu cầu bắt buộc dùng S3 trên CE, cần xác nhận theo phiên bản đang dùng và thử nghiệm thực tế trước khi coi đây là tiêu chí mua; Azure Blob và Google Blob được bảng feature chi tiết đặt ở Pro/Pro+.

### Hiểu đúng ngưỡng 40.000/100.000 của CE

Sonatype công bố CE hỗ trợ **40.000 components tổng cộng** và **100.000 requests mỗi ngày**. Khi vượt giới hạn, cơ chế bảo vệ có thể **tạm dừng việc thêm component mới** đến khi mức sử dụng trở lại dưới cả hai ngưỡng. Vì vậy đừng coi giới hạn này là con số chỉ để tham khảo rồi tiếp tục mở rộng production.

- **Component** là đơn vị được quản lý trong kho. Số lượng phải đo ở Nexus, gồm cả tác động từ hoạt động proxy/cache và hosted; không chỉ đếm số dự án hay phiên bản ứng dụng tự phát hành.
- **Request/ngày** là lưu lượng vào dịch vụ Nexus. Một lần chạy pipeline có thể gửi nhiều request; số job CI không trực tiếp bằng số request. Hãy dùng số đo trong **Usage Center**/màn hình quản trị thay vì lấy phép nhân làm kết quả cuối cùng.
- Ngưỡng miễn phí CE là giới hạn sử dụng. Với Pro/Pro+, **định mức, tính tiền và điều kiện hỗ trợ vẫn có thể tồn tại theo hợp đồng**, dù không áp chính ngưỡng CE.

Ví dụ sơ bộ: 80 pipeline/ngày × trung bình 150 request/pipeline = **12.000 request/ngày** từ CI; chưa tính người dùng và tác vụ khác. Nếu đo thực tế thấy 35.000 components và 85.000 requests/ngày với xu hướng tăng nhanh, CE đã gần vùng cần lập kế hoạch nâng cấp. Nếu có ngày cao điểm 130.000 requests, cần đánh giá Pro hoặc giảm tải có đo lường, chứ không chỉ nhìn số trung bình tháng.

## 3. Đi sâu vào từng phiên bản

### 3.1. Community Edition: nền tảng phù hợp để bắt đầu

**Chọn CE khi** khối lượng nhỏ, nhóm chấp nhận tự vận hành, không cần cluster HA, SSO SAML/OIDC hay chặn malware tự động tại cổng proxy.

Những việc một nhóm DevOps vẫn thực hiện được trên CE:

- Tạo các repository Maven/npm/Docker theo nhu cầu; gom URL đọc qua group.
- Dùng repository credential, role và privilege theo nguyên tắc quyền tối thiểu; cấu hình LDAP nếu cần.
- Sử dụng API, cleanup policy, giám sát dung lượng và bảo trì định kỳ theo tính năng/phương thức triển khai cụ thể.
- Dùng cơ sở dữ liệu PostgreSQL ngoài, thực hiện backup/restore và diễn tập khôi phục như một phần vận hành cơ bản.
- Kết nối Jenkins, GitLab CI/CD, GitHub Actions hoặc các công cụ build bằng endpoint repository tương ứng.

**Điểm hạn chế chính:** CE không mang các cơ chế HA/cluster, SSO doanh nghiệp và điều phối DR nâng cao của Pro; không tích hợp chính sách Repository Firewall như Pro+. Dù triển khai CE trên Kubernetes hay sử dụng PostgreSQL ngoài, điều đó **không tự biến CE thành một deployment HA được Sonatype hỗ trợ**.

**Tình huống thích hợp:** nhóm làm sản phẩm thử nghiệm có 12.000 components, 20.000 requests/ngày, backup hằng ngày và chấp nhận một khoảng bảo trì định kỳ. CE có thể đáp ứng nếu test restore thành công và team có người chịu trách nhiệm vận hành.

### 3.2. Pro: ưu tiên độ tin cậy, quản trị và vận hành production

**Chọn Pro khi** repository là hạ tầng dùng chung, sự cố Nexus làm tắc build/deploy của nhiều đội, hoặc có yêu cầu vận hành cấp doanh nghiệp.

Năng lực đáng cân nhắc so với CE:

- **HA/resiliency:** lựa chọn kiến trúc phục vụ tải, duy trì dịch vụ khi một thành phần gặp sự cố theo mô hình triển khai được hỗ trợ; vẫn cần thiết kế DB, storage, load balancer và quy trình upgrade phù hợp.
- **Quản trị danh tính:** SAML/OIDC SSO giúp tích hợp IdP và vòng đời tài khoản doanh nghiệp, đồng thời tiếp tục kiểm soát quyền repository theo vai trò.
- **Phục hồi:** tùy kiến trúc có replication/DR và khôi phục component bị xóa nhầm; không thay thế việc backup có kiểm chứng và tài liệu runbook.
- **Quy trình phát hành:** component tagging, staging/build promotion và một số thao tác quản lý artifact nâng cao.
- **Hỗ trợ:** làm việc với Sonatype theo thỏa thuận thương mại khi incident hoặc upgrade phức tạp.

**Pro không mặc nhiên chặn gói nguy hiểm tại điểm nhập.** Nếu nhu cầu duy nhất phát sinh thêm là Firewall, Pro có thể dùng với **quyền Repository Firewall mua riêng**; so sánh phương án này với Pro+ theo phạm vi tính năng, chi phí và cách vận hành thực tế.

**Tình huống thích hợp:** 30 nhóm ứng dụng dùng chung 120.000 components và 280.000 requests/ngày, yêu cầu SSO và RTO ngắn, pipeline triển khai nhiều lần/ngày. Pro phù hợp hơn CE ngay cả khi tổ chức chưa áp chính sách intake malware.

### 3.3. Pro+: thêm cổng kiểm soát dependency vào năng lực Pro

**Chọn Pro+ khi** tổ chức cần phân tích và ra quyết định **trước khi dependency bên ngoài được cung cấp cho developer, agent hoặc CI**. Pro+ kế thừa Pro và **bao gồm entitlement Repository Firewall**, cho phép cấu hình các chính sách như:

- Phát hiện và chặn/cách ly gói độc hại, kể cả một số mối đe dọa mới theo năng lực intelligence của Sonatype.
- Chặn hoặc yêu cầu đánh giá với gói có lỗ hổng nghiêm trọng, mức rủi ro quá ngưỡng, tuổi phát hành quá mới, hoặc vi phạm quy tắc kiến trúc.
- Kiểm soát nghĩa vụ giấy phép phần mềm trước khi dependency được đưa vào sử dụng.
- Bảo vệ luồng lấy package, container và một số loại dependency AI/MCP **trong phạm vi định dạng và phiên bản Firewall được hỗ trợ**; theo dõi danh sách hỗ trợ thực tế.
- Cấp ngoại lệ (waiver) có phê duyệt, ghi lý do và thời hạn để xử lý false positive hoặc yêu cầu nghiệp vụ chính đáng.

**Chi tiết triển khai dễ bỏ sót ở self-hosted:** Từ Nexus Repository **3.97.0**, thuê bao Pro+ bao gồm quyền Nexus Repository và Firewall; tuy nhiên **Repository Firewall chạy trong IQ Server**. Do đó phải **triển khai IQ Server phiên bản 208 trở lên riêng**, kết nối IQ Server với Nexus và cấu hình những repository cần bảo vệ. Nếu dùng license Pro+ trên Nexus self-hosted **cũ hơn 3.97.0**, hệ thống vẫn hoạt động như **Pro**, chưa có chức năng Pro+ như mong đợi. Với Nexus Cloud, Sonatype quản lý phần dịch vụ theo edition của tenant, nên kiểm tra các khác biệt vận hành cloud/self-hosted trước khi chốt kiến trúc.

**Pro+ không đồng nghĩa mọi gói đều an toàn hoặc mọi policy tự hoạt động sau khi nhập license.** Hiệu quả phụ thuộc vào kết nối, phạm vi repo được bảo vệ, chính sách, cập nhật intelligence, cách xử lý waiver và kiểm thử luồng blocked/quarantine. Kiểm thử ứng dụng, quản trị secret và quy trình cập nhật dependency vẫn cần duy trì.

**Tình huống thích hợp:** tổ chức tài chính có số request chỉ ở mức trung bình nhưng quy định bắt buộc ngăn package độc hại và thư viện vi phạm giấy phép ngay khi nhập kho. Lúc này nhu cầu kiểm soát rủi ro có thể quan trọng hơn số lượng component, nên Pro+ đáng thử nghiệm dù tải chưa vượt ngưỡng CE.

## 4. Luồng CI/CD và khác biệt thực tế

Các phiên bản dùng chung mô hình repository. Ví dụ kiến trúc đơn giản:

~~~mermaid
flowchart LR
    Dev["Developer / CI runner"] --> Group["Nexus: Maven/npm group"]
    Group --> Hosted["Hosted: artifact nội bộ"]
    Group --> Proxy["Proxy: dependency bên ngoài"]
    Proxy --> Gate{"Policy intake<br/>(khi cấu hình Firewall)"}
    Gate -->|Cho phép| Upstream["Registry upstream"]
    Gate -->|Chặn hoặc cách ly| Review["Quarantine / người phụ trách xem xét"]
~~~

*Sơ đồ khái niệm:* Với CE và Pro chưa có Firewall, proxy trao đổi trực tiếp với upstream (bỏ bước Gate). Với Pro+ có Firewall, việc đánh giá/chặn chỉ áp dụng tại các repository và loại nội dung được cấu hình bảo vệ. Vị trí đánh giá trong sơ đồ nhằm giải thích quyết định truy cập, không biểu diễn chi tiết thứ tự HTTP của sản phẩm.

### Ví dụ sử dụng từ Maven và npm

Giả sử nhóm tạo group Maven tên **maven-public** và group npm tên **npm-all**. Cấu hình client về Nexus chủ yếu giống nhau giữa các edition.

~~~xml
<!-- Ví dụ trong ~/.m2/settings.xml: mirror cho quá trình resolve -->
<settings>
  <mirrors>
    <mirror>
      <id>company-nexus</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

~~~bash
# npm: đọc package qua group
npm config set registry https://nexus.example.org/repository/npm-all/
npm ci
~~~

Để **publish**, CI phải trỏ tới **hosted repository** thích hợp (hoặc một cách publish được hỗ trợ riêng), dùng account/token có quyền ghi đúng repository. Đừng dùng URL group để publish theo thói quen: việc deploy qua group là tính năng có điều kiện theo edition, và hướng dẫn chuẩn cho nhiều nhóm là tách rõ endpoint đọc/ghi. Với Docker/OCI, dùng registry endpoint/TLS connector được cấu hình tương ứng; không mặc định rằng URL Maven hay npm áp dụng cho Docker.

**Tác động đến build:** Nếu Firewall chặn một dependency, job Maven/npm có thể nhận lỗi tải gói và thất bại. Đây là kết quả mong đợi của policy; cần hướng dẫn đội phát triển tra cứu nguyên nhân, đề xuất phiên bản thay thế hoặc xin waiver đúng thẩm quyền. Không chuyển job sang gọi registry public trực tiếp để "né" bước kiểm soát.

### Quy trình Pro+ cần thiết kế thêm

1. Chỉ rõ proxy repository nào là đường tiếp nhận dependency bên ngoài và phạm vi nào buộc kiểm tra.
2. Định nghĩa policy theo mức độ rủi ro, giấy phép, độ tuổi, nhóm dự án; có cơ chế thử nghiệm trước khi áp block.
3. Kết nối IQ Server/Firewall và kiểm tra một dependency được cho phép, một dependency phải quarantine hoặc block.
4. Cấu hình quy trình review, waiver, expiry và audit; chỉ đúng role mới được phê duyệt ngoại lệ.
5. Đo tỷ lệ block hợp lệ, false positive, thời gian xử lý ngoại lệ và tác động lên build, điều chỉnh policy có ghi nhận.

## 5. Chọn phiên bản từ nhu cầu thật

Không nên bắt đầu bằng câu hỏi "bao nhiêu developer thì phải mua Pro?". Hãy đo **bốn nhóm nhu cầu** rồi mới chọn edition.

| Câu hỏi khảo sát | Dữ liệu/tiêu chí cần lấy | Ảnh hưởng tới lựa chọn |
|---|---|---|
| **Sức chứa và tăng trưởng?** | Component hiện tại, request đỉnh/ngày, dự báo 6–12 tháng, tần suất cache mới | Gần/vượt 40.000 hoặc 100.000 của CE: khảo sát Pro/Pro+ |
| **Mức độ quan trọng của dịch vụ?** | Số pipeline phụ thuộc Nexus, SLO, RPO/RTO, lịch bảo trì, yêu cầu HA/DR | Cần HA/replication/khôi phục nâng cao: tối thiểu cân nhắc Pro |
| **Quản trị và vận hành?** | IdP SAML/OIDC, mô hình phân quyền, audit, yêu cầu hỗ trợ hãng | Cần SSO hoặc năng lực doanh nghiệp: Pro trở lên |
| **Rủi ro dependency?** | Quy định malware, CVSS, license, supply chain, block trước khi build, exception workflow | Cần Firewall ngay đầu vào: cân nhắc Pro+ hoặc Pro + Firewall riêng |

### Cây quyết định nhanh

~~~text
Có bắt buộc ngăn malware/rủi ro/license ngay khi dependency đi vào?
  Có  -> Đánh giá Pro+ (hoặc Pro + Firewall mua riêng) và thử policy.
  Không
    Có yêu cầu HA, SSO doanh nghiệp, DR nâng cao hoặc vượt giới hạn CE?
      Có  -> Đánh giá Pro.
      Không -> Bắt đầu với CE; theo dõi usage, backup, restore và tăng trưởng.
~~~

Đây là **điểm khởi đầu**, chưa phải quyết định mua cuối cùng. Nếu phải triển khai nhiều vùng địa lý, dùng CDN hoặc điều phối phân phối trên quy mô toàn cầu, nên bổ sung đánh giá **Enterprise**, một edition đã được Sonatype giới thiệu ngoài phạm vi ba bản của bài này.

### Ba tình huống ra quyết định

**Tình huống A — nhóm nhỏ vận hành tiết kiệm.** Một nhóm có khoảng 8.000 components, 15.000 request/ngày, chấp nhận bảo trì 1–2 giờ và xác thực nội bộ. **CE** là lựa chọn hợp lý. Điều kiện đi kèm: thiết lập role, HTTPS, job backup và kiểm thử khôi phục; đặt cảnh báo tăng trưởng để không bị chạm giới hạn đột ngột.

**Tình huống B — nền tảng CI/CD dùng chung.** Nhiều phòng ban có 85.000 components, khoảng 150.000 requests/ngày, cần IdP doanh nghiệp, lịch deploy liên tục và khôi phục trong thời gian ngắn. **Pro** là điểm xuất phát phù hợp: thiết kế HA/DB/storage theo tài liệu hỗ trợ, đo RPO/RTO thật bằng diễn tập, làm rõ gói support và mức tiêu thụ được ký kết.

**Tình huống C — cổng kiểm soát chuỗi cung ứng.** Một doanh nghiệp có 25.000 components, 50.000 requests/ngày nhưng bắt buộc chặn package độc hại, áp chính sách license/CVSS, phê duyệt ngoại lệ có audit. **Pro+** nên được đưa vào PoC ngay cả khi CE vẫn đáp ứng số lượng. Bài thử nghiệm phải chứng minh dependency bị chặn tại proxy, hiển thị lý do, có người chịu trách nhiệm xử lý và không tồn tại đường truy cập upstream vòng qua kiểm soát.

## 6. Chi phí sở hữu và tiêu chí nghiệm thu

**Giá license chỉ là một phần của TCO (total cost of ownership).** Cần tính chi phí lưu trữ (gồm dữ liệu, backup và lưu lượng truy cập), database, mạng, TLS/IdP, máy chạy Nexus, nguồn lực on-call, hỗ trợ hãng, môi trường DR, và với Pro+ self-hosted là cả thành phần IQ Server/Firewall. Với Nexus Cloud, cách tính có thể dựa trên mức sử dụng/consumption; với self-hosted còn phụ thuộc gói thương mại. Giá niêm yết và định mức có thể đổi, vì vậy dùng báo giá/hợp đồng mới nhất thay cho một con số cố định trong thiết kế.

Một mẫu yêu cầu nghiệm thu thực tế:

| Hạng mục | Ví dụ tiêu chí có thể kiểm tra |
|---|---|
| Truy cập | Chỉ service account CI được upload vào hosted releases; developer chỉ có read |
| Tính liên tục | Diễn tập một lỗi node/khôi phục và đo thời gian phục hồi so với RTO đã thống nhất |
| Khôi phục dữ liệu | Restore thử từ backup trong môi trường tách biệt, kiểm tra tính toàn vẹn metadata và blob |
| Lưu lượng | Test với mức request đỉnh dự báo, kiểm tra error rate/latency và dung lượng cache |
| Bảo mật Pro+ | Dependency thử nghiệm bị policy chặn; sự kiện/waiver có người duyệt và nhật ký |
| Chi phí | So sánh dự toán 12 tháng của CE tự vận hành, Pro và Pro+ theo nhu cầu thật |

Đặc biệt, **HA không thay thế backup**: nếu admin xóa nhầm hoặc dữ liệu sai được nhân bản, các node có thể cùng chịu ảnh hưởng. Cần kết hợp phân quyền, backup nhất quán database/blob, bài diễn tập restore và tài liệu xử lý sự cố.

## 7. Lộ trình triển khai hoặc nâng cấp

1. **Đo baseline:** lấy số liệu từ Usage Center và giám sát thực tế; thống kê repository hosted/proxy/group, format, token/role, storage, job cleanup, traffic theo giờ/ngày và upstream quan trọng.
2. **Chốt yêu cầu:** viết rõ SLO, RPO, RTO, mức tải đỉnh, nhu cầu SSO/HA/DR, yêu cầu pháp lý về dependency, dự báo growth và giới hạn ngân sách.
3. **Làm PoC trên edition được đề xuất:** kiểm tra các endpoint Maven/npm/Docker, build và publish, restore, hiệu năng; với Pro+ phải thử block/quarantine/waiver bằng các mẫu an toàn và chính sách kiểm soát đã thỏa thuận.
4. **Kiểm tra phiên bản và license:** xem đường nâng cấp được Sonatype hỗ trợ; riêng Pro+ self-hosted yêu cầu Nexus 3.97.0+ và IQ Server 208+ cho Firewall. Xác nhận tính tương thích plugin, database, runtime, blob store và nhu cầu downtime.
5. **Chuyển đổi có kế hoạch:** tạo và xác minh backup trước khi nâng cấp, có rollback/runbook, đổi cấu hình CI theo từng nhóm, kiểm tra quyền và đường truy cập upstream.
6. **Nghiệm thu rồi quan sát:** so sánh metrics trước/sau, kiểm tra một lần publish và một lần resolve cho từng format quan trọng, diễn tập sự cố, kiểm tra cảnh báo và đào tạo đội hỗ trợ.

### Những sai lầm thường gặp

- **Cho rằng CE không thể dùng nhiều định dạng hoặc không có phân quyền.** CE vẫn có hosted/proxy/group, nhiều định dạng, RBAC và API; cần phân biệt tính năng repository cơ bản với tính năng doanh nghiệp.
- **Xem Pro là một hệ thống quét malware tích hợp sẵn.** Chức năng intake Firewall đòi hỏi quyền bổ sung hoặc Pro+, đồng thời phải cấu hình chính sách.
- **Xem Pro+ là một cờ license duy nhất.** Với self-hosted còn cần đúng phiên bản Nexus, IQ Server và cấu hình tích hợp; policy không tự bảo vệ những repo nằm ngoài phạm vi.
- **Chọn bằng request trung bình mà bỏ đỉnh tải và số component.** CE có **hai** giới hạn cần theo dõi; cache proxy cũng phải đưa vào bài toán tăng trưởng.
- **Chỉ thử build thành công mà không thử khi lỗi.** Phải kiểm chứng restore, sự cố upstream, hết dung lượng, quyền sai, policy block và cách liên hệ hỗ trợ.

## 8. Tự kiểm tra sau bài học

1. Một nhóm có 10.000 components, 30.000 requests/ngày, không yêu cầu HA hay SSO. Bản nào đáng thử trước và cần giám sát những gì?
2. Hai đội dùng chung Nexus nhưng công ty yêu cầu đăng nhập SAML và phục hồi nhanh khi mất một node. Vì sao CE không còn phù hợp dù số request vẫn thấp?
3. Một doanh nghiệp dùng Pro muốn chặn package malware trước khi CI tải dependency. Có những phương án entitlement nào và PoC phải xác minh điều gì?
4. Sau khi nhập license Pro+ vào Nexus self-hosted 3.96, admin không thấy Firewall hoạt động. Cần kiểm tra điều kiện phiên bản, IQ Server và cấu hình nào?
5. Vì sao một chính sách quarantine đúng vẫn có thể không hiệu quả nếu developer còn truy cập trực tiếp registry công cộng?

**Định hướng trả lời:** (1) CE, theo dõi cả hai ngưỡng và backup/restore; (2) yêu cầu HA/SSO dẫn tới Pro trở lên; (3) Pro + Firewall riêng hoặc Pro+, test block/waiver; (4) nâng lên phiên bản hỗ trợ 3.97.0+, triển khai IQ 208+ và tích hợp; (5) phải đóng đường vòng và thống nhất endpoint/policy trong toàn bộ luồng build.

## Tài liệu tham khảo chính thức

- [Sonatype — Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html): so sánh edition, giới hạn và điều kiện Pro+ self-hosted.
- [Sonatype — Nexus Repository Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html): tra cứu format và tính năng chi tiết theo edition.
- [Sonatype — Community Edition Onboarding](https://help.sonatype.com/en/ce-onboarding.html): giới hạn 40.000 components/100.000 requests mỗi ngày, Usage Center và điều kiện onboarding.
- [Sonatype — 2026 Self-Hosted Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html): phiên bản phát hành và các thay đổi của dòng 3.97/3.98.
- [Sonatype — Nexus Repository Pricing](https://www.sonatype.com/products/pricing): tham khảo loại gói, cách tính và yêu cầu báo giá; giá thay đổi theo thời điểm, thị trường và hợp đồng.
