# Chọn phiên bản còn được hỗ trợ và lập danh sách khả năng cần dùng

> **Chương:** Sản phẩm và phiên bản. **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` — vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact qua Maven, npm, Docker registry và chuỗi CI/CD.

## 1. Kết quả cần đạt và bài toán mở đầu

Một nhóm DevOps được giao triển khai Nexus Repository để các pipeline xuất bản thư viện nội bộ và tải phụ thuộc từ Internet theo một chính sách chung. Nhóm có thể cài ngay một bản Nexus Repository 3 đang tìm thấy trên mạng, nhưng như vậy chưa trả lời được các câu hỏi quyết định:

- **Phiên bản đó còn nằm trong vòng đời hỗ trợ không?** Có nhận bản vá bảo mật và có đường nâng cấp được Sonatype hướng dẫn không?
- **Edition nào phù hợp?** Những tính năng bắt buộc nằm trong Community, Pro, Pro+, Enterprise hay cần thêm giấy phép/dịch vụ riêng?
- **Môi trường có đáp ứng không?** Database, hệ điều hành, Java runtime, lưu trữ, khả năng phục hồi và các công cụ Maven/npm/Docker có tương thích không?
- **Đo thế nào để biết lựa chọn đạt yêu cầu?** Không thể kết luận chỉ dựa trên việc giao diện quản trị mở được.

Sau bài này, người học cần tạo được **hai đầu ra có thể đem đi phê duyệt**: (1) hồ sơ phiên bản/edition/deployment được đề xuất cùng bằng chứng hỗ trợ; (2) danh sách yêu cầu có độ ưu tiên, người chịu trách nhiệm và cách nghiệm thu. Các con số và phiên bản trong ví dụ được đối chiếu tại **ngày 30/11/2026**; khi triển khai thực tế phải kiểm tra lại trang chính thức vì vòng đời và ma trận tính năng thay đổi theo thời gian.

## 2. Phân biệt phiên bản, edition và mô hình triển khai

Ba trục quyết định độc lập nhưng có quan hệ ràng buộc:

| Trục | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Release/version** | Chạy bản phần mềm nào, tình trạng hỗ trợ ra sao? | Nexus Repository `3.98.3` thuộc dòng `3.98.x` |
| **Edition/entitlement** | Giấy phép cho phép dùng những chức năng nào? | Community, Pro, Pro+, Enterprise; Repository Firewall entitlement |
| **Deployment** | Ai vận hành hệ thống và đặt dữ liệu ở đâu? | Self-hosted trên VM; self-hosted trên Kubernetes; dịch vụ Nexus Repository Cloud |

Đừng nhầm **phiên bản mới** với **đủ tính năng**. Một phiên bản Community mới có thể không đáp ứng yêu cầu HA hoặc SSO; một phiên bản Pro cũ có HA nhưng đã vượt giai đoạn hỗ trợ đầy đủ. Tương tự, tính năng có trong ma trận Pro không có nghĩa là sẽ hoạt động nếu chưa cấu hình, chưa có giấy phép phù hợp hoặc thiếu thành phần tích hợp.

Các khái niệm khác cũng cần phân biệt:

- **Nexus Repository** quản lý hosted/proxy/group repository và phân phối artifact.
- **Repository Firewall** bổ sung cơ chế kiểm soát đầu vào, cách ly thành phần độc hại và chính sách nguồn phụ thuộc tùy entitlement. Có trường hợp phải triển khai thêm **IQ Server** và cấu hình tích hợp; một giấy phép Pro+ không tự biến repository thành công cụ quét hoàn chỉnh khi chưa thiết lập.
- **Artifact format** là loại nội dung như Maven, npm, Docker/OCI; **repository type** là cách kho hoạt động như hosted, proxy, group. Một instance có thể phục vụ nhiều format, nhưng quyền và chức năng cụ thể vẫn tùy edition/version.

## 3. Kiểm tra trạng thái hỗ trợ của phiên bản

### 3.1. Hiểu vòng đời phiên bản Sonatype Nexus Repository 3

Theo bảng **Nexus Repository 3 Versions Status** của Sonatype, một dòng phát hành được hỗ trợ đầy đủ trong **1 năm từ ngày ra bản đầu tiên của dòng**, sau đó có **6 tháng extended maintenance** trước khi **sunset**. Mốc thời gian tính theo phiên bản đầu tiên của dòng, ví dụ `3.98.0`, **không được đặt lại** khi phát hành `3.98.1`, `3.98.2` hoặc `3.98.3`.

| Trạng thái | Ý nghĩa khi quyết định | Hành động phù hợp |
| --- | --- | --- |
| **General Availability (GA)** | Dòng phát hành đang trong giai đoạn được hỗ trợ đầy đủ theo vòng đời công bố | Ưu tiên đánh giá cho triển khai mới, đồng thời kiểm tra advisory và known issues |
| **Extended Maintenance** | Giai đoạn bảo trì mở rộng sau thời kỳ GA; thời gian còn lại trước sunset ngắn hơn | Lập kế hoạch nâng cấp; chỉ giữ lại có lý do và thời hạn rõ ràng |
| **Sunsetted** | Dòng đã hết vòng đời hỗ trợ công bố | Không chọn cho hệ thống mới; nếu đang dùng cần kế hoạch chuyển lên dòng được hỗ trợ |

**Ví dụ đối chiếu tại 30/11/2026:**

| Dòng phát hành | Trạng thái công bố | Mốc quan trọng | Quyết định sơ bộ |
| --- | --- | --- | --- |
| `3.98.x`, bản vá `3.98.3` phát hành **19/11/2026** | GA | Kết thúc giai đoạn GA **03/11/2027**; sunset **03/05/2028** | Có thể đưa vào danh sách ứng viên sau khi đọc release notes |
| `3.86.x` | Extended Maintenance | Sunset **05/05/2027** | Không ưu tiên cho triển khai mới; lập kế hoạch chuyển phiên bản |
| `3.80.x` | Sunsetted | Sunset từ **06/11/2026** | Loại khỏi danh sách chọn cho hệ thống mới |

Nguồn kiểm tra trực tiếp: [Nexus Repository 3 Versions Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html) và [2026 Self-Hosted Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html). Nếu người vận hành đang dùng **Nexus Repository Cloud**, cần tra release notes và phạm vi vận hành riêng của dịch vụ Cloud thay vì áp dụng máy móc quy trình nâng cấp self-hosted.

### 3.2. “Đang hỗ trợ” là điều kiện cần, chưa phải điều kiện đủ

Với mỗi ứng viên, phải đánh giá thêm:

1. **Bản vá bảo mật:** xem advisory có ảnh hưởng edition, cấu hình và endpoint thực tế không; chọn bản đã khắc phục vấn đề liên quan.
2. **Known issues và điều kiện nâng cấp:** đọc phần lưu ý cho *đúng patch release*; đặc biệt chú ý lỗi có thể ảnh hưởng tính toàn vẹn artifact và database.
3. **Khả năng tương thích:** đối chiếu bản Java đi kèm, loại database, PostgreSQL, hệ điều hành, kiến trúc máy, blob store, client và plugin.
4. **Tính năng cần dùng:** tra feature matrix theo cả version và edition, thử chức năng với giấy phép thực tế.
5. **Thời gian còn được hỗ trợ:** so ngày sunset với vòng đời dự kiến của dự án và ngân sách nâng cấp, không chỉ xem trạng thái hôm nay.

Ví dụ có thể kiểm chứng về **bảo mật**: advisory Sonatype ngày 04/11/2026 mô tả lỗ hổng liên quan trạng thái tài khoản SSO trong Nexus Repository **Pro 3.86.0–3.97.x**, được khắc phục trong **3.98.0**. Đối với hệ thống dùng SAML/OIDC, thông tin này là một tiêu chí chọn bản cần kiểm tra, dù các dòng cũ hơn vẫn có thể nằm trong giai đoạn GA hoặc extended maintenance ở thời điểm xem xét. Xem [CVE-2026-113373](https://support.sonatype.com/hc/en-us/articles/56614238092947-CVE-2026-113373-Nexus-Repository-3-Disabled-or-Locked-Single-Sign-On-Users-Can-Sign-In-Again-2026-11-04).

**Quy tắc thực hành:** chọn từ một dòng **GA** và patch phù hợp đã công bố; chỉ chốt sau khi có bằng chứng từ bảng trạng thái, release notes, advisory, ma trận tính năng và phép thử trên môi trường tương tự production. Đừng coi số phiên bản `3.x` là bằng chứng hỗ trợ đủ mạnh.

## 4. Chọn edition theo quy mô và khả năng cần dùng

Tại 30/11/2026, Sonatype mô tả các edition Community, Pro, Pro+ và Enterprise với trọng tâm khác nhau. Bảng dưới đây là **định hướng sàng lọc**, không thay thế hợp đồng và feature matrix ở phiên bản triển khai.

| Edition | Tình huống nên đánh giá | Giới hạn hoặc năng lực khác biệt cần xác minh |
| --- | --- | --- |
| **Community Edition** | Phòng lab, nhóm nhỏ, triển khai tự quản | Miễn phí, self-hosted; giới hạn **40.000 components** hoặc **100.000 requests/ngày**; không có HA/SSO cấp Pro trong ma trận edition |
| **Pro** | Kho artifact trọng yếu, cần HA, SSO, khả năng vận hành và mở rộng ở cấp tổ chức | Có lựa chọn HA và SAML/OIDC; cần license, sizing và cấu hình tương ứng |
| **Pro+** | Cần kiểm soát đầu vào như malware quarantine, chính sách an ninh hoặc license cho dependency | Bao gồm Repository Firewall entitlement; self-hosted cần đáp ứng điều kiện cài đặt/tích hợp IQ Server theo tài liệu |
| **Enterprise** | Cần cơ chế phân phối ở quy mô doanh nghiệp nhiều nơi, chẳng hạn CDN | Kiểm tra khả năng **đã GA** so với các tính năng được công bố là **coming soon** |

**Hai giới hạn cần tách riêng:** (a) Community Edition có giới hạn sử dụng **40.000 components / 100.000 requests/ngày** theo chính sách edition; (b) cơ sở dữ liệu nhúng **H2** có giới hạn kiến trúc riêng và không phù hợp cho mọi kiểu triển khai. Không được viện dẫn giới hạn của H2 để bỏ qua giới hạn Community, hoặc cho rằng chuyển Community sang PostgreSQL sẽ tự xóa ràng buộc license.

Các câu hỏi nên ghi nhận trước khi chọn edition:

- Tải thực tế và dự báo: tổng components, requests/ngày ở đỉnh, người dùng và số runner đồng thời, dung lượng hiện tại/tăng trưởng, số region.
- Yêu cầu vận hành: thời gian gián đoạn chấp nhận được, HA, khôi phục sau sự cố, backup, logs, giám sát, khả năng mở rộng.
- Yêu cầu bảo mật và quản trị: LDAP hay SSO SAML/OIDC, quyền theo repository, separation of duties, kiểm soát gói đến từ Internet, audit.
- Yêu cầu ứng dụng: Maven/npm/Docker hay format bổ sung; cần hosted/proxy/group, upload, promotion, replication, token, API hay chức năng chuyên biệt nào.
- Yêu cầu tổ chức: tự vận hành hay Cloud, chính sách dữ liệu, chi phí license, SLA hỗ trợ, nhân lực và lịch bảo trì.

Đọc [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html), [Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html) và [Usage Center](https://help.sonatype.com/en/usage-center.html). **Không suy luận rằng mọi tính năng Pro cũng có ở Community chỉ vì cùng dùng Nexus Repository 3.** Ví dụ, feature matrix liệt kê chức năng triển khai vào group ở một số edition thương mại; quy trình CI/CD chuẩn vẫn nên publish vào hosted và consume qua group, trừ khi đã chủ động kiểm chứng chức năng đặc thù đó.

## 5. Lập danh sách khả năng: từ mong muốn thành yêu cầu kiểm thử được

Một bản danh sách “cần Docker, bảo mật tốt, chạy ổn” chưa đủ để đánh giá sản phẩm. Mỗi yêu cầu nên ghi **mã định danh, mức ưu tiên, nguồn yêu cầu, tiêu chí chấp nhận và người chịu trách nhiệm**. Có thể dùng quy ước **MUST** (bắt buộc), **SHOULD** (nên có), **COULD** (có thể thêm), **OUT** (ngoài phạm vi hiện tại).

### 5.1. Ví dụ bảng yêu cầu cho kho artifact nội bộ

Giả sử tổ chức có ứng dụng Java, web và container. Các yêu cầu và ngưỡng dưới đây là **ví dụ thiết kế**, không phải mặc định của Sonatype:

| ID | Khả năng cần dùng | Ưu tiên | Tiêu chí chấp nhận có thể kiểm tra |
| --- | --- | --- | --- |
| `F-01` | **Maven**: hosted releases/snapshots, proxy Maven Central, group đọc | MUST | CI publish bản release và snapshot vào đúng hosted; consumer tải được bằng `settings.xml` trỏ group |
| `F-02` | **npm**: hosted nội bộ, proxy npmjs, group cho ứng dụng | MUST | Publish gói scoped nội bộ; `npm ci` phân giải đúng dependency và lockfile qua endpoint cho phép |
| `F-03` | **Docker**: registry push/pull, proxy nguồn ngoài, TLS | MUST | Pipeline push lên hosted; runner khác pull được image; kiểm tra image digest trùng với bản đã publish |
| `F-04` | **Phiên bản bất biến cho release** | MUST | Một bản release Maven đã phát hành không thể bị thay nội dung bởi tài khoản thông thường; pipeline lưu checksum/digest |
| `F-05` | **Phân tách quyền** đọc, publish, quản trị theo repository | MUST | Consumer không được push; publisher chỉ push kho được cấp; role quản trị cấp riêng |
| `F-06` | **Xác thực an toàn** với HTTPS và secret CI | MUST | Không có token thật trong Git/log; endpoint dùng chứng chỉ hợp lệ; credential có thể thay/thu hồi |
| `F-07` | **Proxy cache phụ thuộc bên ngoài** | MUST | Package đã cache có thể tải trong kịch bản upstream tạm ngừng theo chính sách cache; biết rõ trường hợp chưa cache |
| `F-08` | **Retention và cleanup** | MUST | Chính sách theo tuổi/độ sử dụng và trường hợp ngoại lệ cho release đang chạy; có báo cáo dung lượng trước/sau cleanup |
| `F-09` | **Sao lưu và khôi phục** metadata/database + blob store | MUST | Khôi phục môi trường thử từ bản backup có kiểm chứng; artifact, quyền, repository và chỉ mục sử dụng được |
| `F-10` | **API và tích hợp CI/CD** | MUST | Pipeline tạo/tìm/publish/tải artifact theo quyền; có cách đối chiếu kết quả trong log và REST API |
| `F-11` | **Giám sát và log vận hành** | MUST | Theo dõi request lỗi, tình trạng upstream, dung lượng, tải hệ thống, backup và cảnh báo ở ngưỡng thỏa thuận |
| `F-12` | **High Availability** | SHOULD | Thử tắt một node trong lab HA mà yêu cầu đọc/phát hành thiết yếu vẫn đạt SLO đã đặt |
| `F-13` | **SSO/SAML/OIDC** | SHOULD | Đăng nhập với nhà cung cấp danh tính, xác nhận ánh xạ quyền và thu hồi truy cập khi tài khoản bị vô hiệu hóa |
| `F-14` | **Quét/cách ly gói rủi ro và kiểm soát license** | SHOULD | Gói mẫu vi phạm chính sách bị chặn/cách ly; thao tác phê duyệt ngoại lệ được ghi nhận; kiểm tra entitlement |
| `F-15` | **Replication hoặc phân phối đa vùng** | COULD | Client tại vùng phụ có thể lấy đúng artifact với độ trễ và thời gian đồng bộ trong giới hạn thiết kế |

Đội triển khai cần bổ sung **cột owner và bằng chứng thử nghiệm** vào bảng khi áp dụng thực tế. Số lượng yêu cầu có thể tăng, nhưng mỗi dòng phải là một chức năng hoặc tính chất **có thể xác minh**. Những từ như “nhanh”, “an toàn”, “dễ dùng” phải được chuyển thành phép đo: độ trễ đọc p95, quy tắc phân quyền, thời gian phục hồi hoặc kịch bản người vận hành hoàn thành được.

### 5.2. Từ nhu cầu nghiệp vụ sang tiêu chí đo

| Nhu cầu ban đầu | Chưa đủ vì | Viết thành yêu cầu tốt hơn |
| --- | --- | --- |
| “Nexus phải luôn chạy” | Không nói được dừng bao lâu | “Đáp ứng SLO 99,9% theo kỳ đo tháng, có phương án HA/DR và kiểm thử failover” |
| “Backup thường xuyên” | Không biết lúc khôi phục mất dữ liệu bao nhiêu | “RPO tối đa 30 phút; RTO tối đa 2 giờ, chứng minh bằng một lần restore đầy đủ” |
| “Bảo mật tốt” | Không thể nghiệm thu | “Tách role đọc/publish/admin, TLS mọi endpoint, secret được cấp động và có audit cho thao tác nhạy cảm” |
| “Hỗ trợ Docker” | Chưa biết chiều dữ liệu và mạng | “Có endpoint TLS push vào hosted, pull qua group/proxy; kiểm tra tag và digest bằng Docker CLI” |

Các SLO/RPO/RTO trong bảng là **giá trị giả định do tổ chức đặt ra**; không phải Sonatype cam kết cho mọi edition. Nên ghi người phê duyệt và điều kiện vận hành kèm theo vì SLO 99,9% có thể đòi hỏi kiến trúc, nhân lực và chi phí lớn hơn một instance dùng cho lab.

## 6. Bộ lọc kỹ thuật trước khi chốt phiên bản

### 6.1. Database và đường nâng cấp

Sonatype hiện khuyến nghị **PostgreSQL bên ngoài** cho triển khai Nexus Repository; hệ thống cũng có lựa chọn H2 nhúng nhưng cần lưu ý giới hạn theo tải và mô hình triển khai. Tài liệu yêu cầu hệ thống công bố hỗ trợ Linux, Windows và macOS theo điều kiện cụ thể, đồng thời nhấn mạnh lưu trữ và tài nguyên phải được thiết kế theo workload.

Với hệ thống đang dùng phiên bản cũ, đặc biệt cần kiểm tra các **ngưỡng thay đổi kiến trúc**:

- **Từ 3.71.0 trở lên:** không còn hỗ trợ OrientDB nhúng; triển khai cũ phải có kế hoạch di chuyển sang H2 hoặc PostgreSQL trước khi nâng cấp. Các đường chuyển H2 cũ có yêu cầu phiên bản trung gian.
- **Từ 3.87.0 trở lên:** bản phân phối cung cấp Java 21 runtime đi kèm. Nếu có cấu hình JVM ngoài hoặc chứng chỉ đã cài trong Java truststore cũ, phải đánh giá chuyển cấu hình/chứng chỉ; không giả định truststore cũ được mang theo tự động.
- **Các mốc khác trong upgrade-path matrix:** có thể yêu cầu chạy tác vụ xây lại search index hoặc sửa cấu hình. Phải đọc hướng dẫn của **từng ngưỡng** mà đường nâng cấp đi qua.
- **Downgrade không phải chiến lược rollback được hỗ trợ:** cần backup nhất quán để phục hồi phiên bản/dữ liệu trước nâng cấp nếu thất bại.

Xem [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html), [Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html), [Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html).

### 6.2. Mẫu kiểm tra tương thích hệ thống

| Hạng mục | Thông tin phải thu thập | Cách xác minh |
| --- | --- | --- |
| **Nền tảng** | OS/kiến trúc, VM/container/Kubernetes, giới hạn file descriptor, tài khoản chạy | Tra system requirements + thực hiện cài đặt lab |
| **Database** | H2 hay PostgreSQL, phiên bản, kết nối, dự phòng, backup/PITR | Đối chiếu phiên bản PostgreSQL được hỗ trợ; thử sao lưu và khôi phục |
| **Java và chứng chỉ** | Runtime bundled/external, truststore, CA nội bộ, proxy upstream, LDAP/SSO | Kiểm tra release notes và thử TLS outbound/inbound sau cài/nâng cấp |
| **Blob store** | Loại lưu trữ, dung lượng, throughput, encryption, snapshot, nhân bản | Xác minh edition, tài liệu blob store và thử đọc/ghi/restore |
| **Giao thức và mạng** | Maven/npm URL, Docker registry host/cổng/TLS, firewall/allowlist, DNS | Thử từ runner CI thật hoặc mạng tương đương |
| **Quy mô** | Components, requests/ngày, concurrent builds, tăng trưởng, vùng triển khai | Thu metrics hiện có, dự báo 6–12 tháng và đối chiếu giới hạn license/kiến trúc |
| **Tính năng đặc thù** | SSO, HA, Firewall, replication, cleanup, REST API | Tra feature matrix đúng edition và chạy PoC có license dự kiến |

**Điểm dễ nhầm:** một phiên bản sản phẩm có thể hỗ trợ một định dạng artifact nhưng **không hỗ trợ mọi tính năng của định dạng đó trong mọi edition**; hoặc tài liệu phiên bản mới giới thiệu hỗ trợ format nhưng môi trường đang chạy bản cũ chưa có. Đối với tính năng quan trọng, ghi lại phiên bản tối thiểu, edition và tài liệu bằng chứng, thay vì chỉ đánh dấu “Có”.

## 7. Quy trình quyết định: từ ứng viên đến phê duyệt

```mermaid
flowchart TD
    A["Thu thập nhu cầu, số liệu tải, ràng buộc"] --> B["Xác định MUST / SHOULD / COULD"]
    B --> C["Lọc edition theo entitlement và giới hạn"]
    C --> D["Lọc release theo GA, advisory và known issues"]
    D --> E["Đối chiếu OS, DB, runtime, blob store, upgrade path"]
    E --> F["PoC Maven, npm, Docker, auth, backup/restore"]
    F --> G{"MUST và tiêu chí nghiệm thu đạt?"}
    G -- "Không" --> H["Đổi edition/version/kiến trúc hoặc sửa yêu cầu"]
    H --> C
    G -- "Có" --> I["Ghi quyết định, lịch vá và phương án vận hành"]
```

Trình tự thao tác đề xuất:

1. **Chốt thời điểm đánh giá:** ghi ngày, quy mô hiện tại và thời gian dự kiến đưa vào production.
2. **Ưu tiên yêu cầu:** lọc những yêu cầu MUST có thể loại ngay ứng viên (ví dụ vượt quota Community hoặc bắt buộc HA).
3. **Chọn edition sơ bộ:** tra matrix; đánh dấu năng lực cần license/add-on/dịch vụ bổ sung.
4. **Tạo shortlist release:** chỉ giữ các dòng còn hỗ trợ phù hợp và kiểm tra advisory. Ưu tiên patch có sửa lỗi liên quan và thời gian hỗ trợ đủ dài.
5. **Đánh giá tương thích:** đi qua toàn bộ thay đổi bắt buộc về database, Java, storage, topology; lập phương án backup/restore và nâng cấp.
6. **Chạy PoC:** dùng đường publish và consume từ CI thực, thử lỗi quyền, mất upstream và phục hồi.
7. **Phê duyệt và ghi quyết định:** ghi rõ phiên bản, edition, mô hình triển khai, chứng cứ, ngoại lệ, người chịu trách nhiệm và hạn xem xét lại.

### Ví dụ lựa chọn có dữ liệu đầu vào

Giả sử một doanh nghiệp dự báo trong 12 tháng có **65.000 components**, **140.000 requests/ngày**, ba nhóm Java/npm/Docker; bắt buộc HA, đăng nhập SSO và quy trình khôi phục. Ban bảo mật *chưa* yêu cầu tự động cách ly gói độc hại trong giai đoạn một.

| Quyết định | Lý do từ yêu cầu | Kết luận của ví dụ |
| --- | --- | --- |
| Community hay Pro? | Dự báo vượt giới hạn Community và cần HA/SSO | **Loại Community**, khảo sát **Pro** trở lên |
| Pro hay Pro+? | Chưa đặt MUST cho malware quarantine/policy gate | **Pro** là ứng viên; chỉ nâng lên Pro+ khi có yêu cầu Firewall tương ứng |
| Phiên bản? | Cần dòng GA, vá vấn đề liên quan và có thời gian hỗ trợ | **Đánh giá `3.98.3`** tại 30/11/2026, sau khi đọc đầy đủ release notes và known issues |
| Database? | Tải nhiều, cần quy trình khôi phục khả thi | **Đánh giá PostgreSQL** với backup/PITR và kết nối độ trễ thấp |
| Deployment? | Tổ chức tự quản lý dữ liệu và có đội vận hành | **Đánh giá self-hosted HA** theo kiến trúc Sonatype hỗ trợ |

Đây là **đề xuất đầu vào cho PoC**, chưa phải tuyên bố mọi môi trường đáp ứng chỉ vì dùng `3.98.3 Pro`. Nếu chuyển yêu cầu “tự động chặn malware và kiểm soát license ngay khi proxy nhận package” thành MUST, phải đánh giá **Pro+/Firewall** (và thành phần tích hợp tương ứng) trước khi chốt. Nếu chuyển sang Cloud, nhóm phải đánh giá lại trách nhiệm sao lưu, mạng, bản phát hành và SLA theo hợp đồng Cloud.

## 8. Bộ kiểm tra nghiệm thu tối thiểu

Đánh giá phiên bản/edition chỉ hoàn tất khi các yêu cầu MUST có chứng cứ. Ví dụ một đợt PoC có thể dùng các thử nghiệm sau:

| Kiểm tra | Thao tác mẫu | Bằng chứng cần lưu |
| --- | --- | --- |
| **Phiên bản** | Đọc thông tin version instance, đối chiếu versions status và release notes | Version chính xác, URL tài liệu, ngày tra cứu |
| **Maven publish/consume** | Pipeline publish một release mẫu vào hosted; consumer chạy `mvn -B dependency:resolve` qua group | Log `deploy`, `resolve`, artifact/checksum, repository đích |
| **npm publish/consume** | Publish một package nội bộ; consumer chạy `npm ci` với registry đã cấu hình | Kết quả build, lockfile/URL `resolved`, log proxy/hosted |
| **Docker registry** | Push image mẫu, pull qua endpoint dành cho consumer | Image manifest/digest, TLS, quyền pull/push |
| **RBAC** | Dùng account consumer cố publish và account publisher truy cập kho ngoài phạm vi | Lỗi `401/403` phù hợp và audit/log có thể tra cứu |
| **Proxy/cache** | Tải package qua proxy, sau đó mô phỏng upstream tạm dừng trong lab | Kết quả truy xuất gói đã cache và chưa cache; chính sách TTL |
| **Retention** | Đánh dấu một release phải giữ, chạy thử/chạy mô phỏng chính sách cleanup | Danh sách bị xóa/được giữ và ảnh hưởng dung lượng |
| **Backup/restore** | Sao lưu nhất quán database, blob store, cấu hình; khôi phục sang lab | Checklist restore, kiểm thử download, thời gian RTO/RPO đo được |
| **HA/SSO (nếu bắt buộc)** | Test failover node; đăng nhập/thu hồi tài khoản ở IdP | Nhật ký failover, thời gian gián đoạn, kết quả kiểm tra quyền |
| **Quan sát** | Tạo lỗi auth, lỗi upstream hoặc đầy ngưỡng cảnh báo trong lab | Metric/log và cảnh báo đến đúng người vận hành |

Lưu ý: kịch bản cache chỉ mô phỏng mất upstream trong **môi trường thử nghiệm có kiểm soát**; proxy cache không phải bản sao đầy đủ của registry công cộng. Với dữ liệu thực, restore phải được làm ở môi trường tách biệt để không làm thay đổi repository production. Đối với release Maven, nên cấu hình chống redeploy tùy chính sách; với Docker, đối chiếu digest vì tag có thể được gán lại.

## 9. Mẫu hồ sơ quyết định phiên bản và checklist theo dõi

Một bản ghi quyết định ngắn giúp người vận hành sau này hiểu *vì sao* đã chọn phiên bản/edition, thay vì chỉ biết số version đang chạy. Có thể dùng cấu trúc sau trong tài liệu thiết kế hoặc change request:

```yaml
decision_id: ADR-NEXUS-001
evaluated_at: '2026-11-30'                 # ví dụ
owner: 'platform-team'                   # thay bằng nhóm thực tế
product: 'Sonatype Nexus Repository'
edition_candidate: 'Pro'                 # kết luận mẫu, chưa mua license
version_candidate: '3.98.3'
release_line: '3.98.x'
release_status_at_evaluation: 'GA'
support_status_source: 'https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html'
release_notes_source: 'https://help.sonatype.com/en/nexus-repository-2026-release-notes.html'
deployment_candidate: 'self-hosted HA'
database_candidate: 'external PostgreSQL'
required_formats: [maven, npm, docker]
must_have:
  - hosted_proxy_group
  - scoped_publish_read_permissions
  - tls_and_secret_management
  - backup_restore_test
  - ha_and_sso
capacity_estimate:
  components: 65000
  requests_per_day: 140000
acceptance_status: 'PENDING_POC'
known_gaps:
  - 'Validate entitlement and HA sizing'
  - 'Test CI clients and disaster recovery'
review_before: '2027-05-01'             # mốc ví dụ do nhóm chọn
```

Tối thiểu, hãy bổ sung **owner**, nguồn dữ liệu năng lực, kết quả PoC, quyết định phê duyệt, lịch patch, phương án rollback bằng restore và chi phí/entitlement vào bản ghi thực tế. Trường `review_before` là ngày nội bộ tự đặt để xét lại, không phải hạn chính thức của Sonatype.

### Duy trì quyết định sau khi đưa vào vận hành

- **Hàng tháng hoặc mỗi khi có advisory quan trọng:** rà release notes, bản vá và tác động bảo mật; cập nhật hồ sơ phiên bản.
- **Trước khi chạm extended maintenance hoặc sunset:** dành đủ thời gian để PoC, backup, migration và change window; tránh nâng cấp sát hạn mới phát hiện bước chuyển database bắt buộc.
- **Khi tăng tải hoặc thêm format:** kiểm tra lại quota edition, khả năng database, throughput blob store, nhân lực vận hành và tính năng mới.
- **Khi thay chính sách bảo mật:** nếu bắt buộc SSO, HA, malware quarantine hoặc kiểm soát license, rà lại edition và entitlement chứ không chỉ tăng patch version.
- **Sau mỗi đợt nâng cấp:** kiểm thử lại publish/consume Maven/npm/Docker, TLS/identity, tác vụ định kỳ, giám sát, backup và restore.

## 10. Những sai lầm cần tránh

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Chọn “Nexus 3” mà không chốt patch/version | Không chứng minh được tình trạng hỗ trợ và bản vá | Ghi version đầy đủ, release line, trạng thái và ngày kiểm tra |
| Cho rằng patch mới kéo dài thời hạn hỗ trợ của dòng | Dễ tính sai ngày sunset | Theo mốc của bản đầu tiên trong release line theo Sonatype |
| Chỉ xem một bảng tính năng tổng quát | Có thể bỏ sót edition, license, version tối thiểu hoặc điều kiện tích hợp | Đối chiếu feature matrix và thử bằng entitlement thật |
| Đánh giá Community theo dung lượng GB đơn thuần | Bỏ qua quota components/requests/ngày | Thu metrics sử dụng và tăng trưởng, so với giới hạn edition |
| Nâng cấp nhảy qua nhiều ngưỡng mà không đọc upgrade path | Có thể lỗi database, Java/truststore hoặc index | Lập đường nâng cấp và thử restore đầy đủ trước khi đổi production |
| Coi HA là thay thế cho backup | Lỗi logic, xóa nhầm hoặc hỏng dữ liệu vẫn có thể lan toàn cụm | Thiết kế và thử DR/restore độc lập với HA |
| Đánh dấu “Pass” khi giao diện mở được | Không chứng minh pipeline hoặc phân quyền hoạt động | Chạy kiểm thử end-to-end bằng Maven/npm/Docker và CI thật |

## 11. Tài liệu Sonatype cần tra trước khi chốt quyết định

Tất cả liên kết sau là **nguồn chính thức nên đọc lại tại thời điểm triển khai**:

1. [Nexus Repository 3 Versions Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html) — GA, extended maintenance, sunset của từng dòng phát hành.
2. [2026 Self-Hosted Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html) và [3.98.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-98-0-release-notes.html) — bản vá, thay đổi, known issues theo release.
3. [Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) cùng [Nexus Repository Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html) — khả năng theo edition và entitlement.
4. [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) — nền tảng, database, giới hạn kiến trúc.
5. [Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html) và [Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html) — điều kiện chuyển phiên bản và các bước đặc biệt.
6. [Usage Center](https://help.sonatype.com/en/usage-center.html) — đo components/requests và lưu ý về giới hạn Community Edition.

**Tự kiểm tra kiến thức:** Nếu nhóm mới chỉ có 5.000 components và 10.000 requests/ngày, nhưng yêu cầu HA và SSO là MUST, Community có đủ không? Nếu đang ở `3.86.x` mà vừa cài patch mới nhất trong tháng 11/2026, ngày sunset có được kéo dài thêm một năm không? Nếu một release đã GA, có thể bỏ qua security advisory liên quan SSO không? Trả lời đúng cả ba câu này và hoàn thành checklist PoC là cơ sở để đưa đề xuất phiên bản Nexus Repository vào quy trình phê duyệt kỹ thuật.
