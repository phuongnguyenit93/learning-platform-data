# Đối chiếu kiến trúc HA, giấy phép và phiên bản được hỗ trợ

Trong chuỗi build và phát hành, Nexus Repository là điểm lưu trữ và phân phối các artifact mà công cụ build, pipeline CI/CD và nhóm phát triển cùng sử dụng. Với phạm vi của module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`, vận hành tốt Nexus không chỉ là tạo hosted, proxy và group repository; người quản trị còn phải bảo đảm dịch vụ sẵn sàng, dữ liệu có thể phục hồi và phiên bản đang chạy nằm trong thời hạn được Sonatype hỗ trợ.

Ba quyết định thường bị nhầm lẫn cần được đánh giá riêng:

1. **Kiến trúc triển khai** quyết định hệ thống chịu lỗi node, lưu trữ, cơ sở dữ liệu hoặc vùng hạ tầng như thế nào.
2. **Edition và giấy phép** quyết định những tính năng vận hành nào được quyền sử dụng, trong đó có High Availability (HA).
3. **Trạng thái vòng đời phiên bản** quyết định phiên bản có còn được hỗ trợ đầy đủ, đang ở giai đoạn bảo trì mở rộng hay đã sunset.

Một cụm nhiều node không tự động có nghĩa là hệ thống đã có HA hoàn chỉnh. Tương tự, có giấy phép Pro không bảo đảm mọi phiên bản Nexus hoặc mọi thành phần hạ tầng đi kèm đều được hỗ trợ. Cần đối chiếu cả ba lớp trước khi chọn kiến trúc cho môi trường production.

## 1. Phân biệt HA, khả năng phục hồi và Disaster Recovery

**High Availability** giảm thời gian gián đoạn khi một node ứng dụng gặp sự cố. Trong kiến trúc HA của Nexus Repository, bộ cân bằng tải phân phối yêu cầu đến nhiều node Nexus đang hoạt động. Các node dùng chung cơ sở dữ liệu PostgreSQL bên ngoài và blob store mà tất cả node đều truy cập được.

```mermaid
flowchart LR
    C[Developer và CI/CD] --> LB[Load balancer]
    LB --> N1[Nexus node A]
    LB --> N2[Nexus node B]
    N1 --> DB[(External PostgreSQL)]
    N2 --> DB
    N1 --> BS[(Shared blob store)]
    N2 --> BS
    N1 -. cấu hình riêng của node .-> L1[(Local sonatype-work)]
    N2 -. cấu hình riêng của node .-> L2[(Local sonatype-work)]
```

Trong mô hình này:

- **Load balancer** cung cấp một endpoint ổn định cho client, phân phối lưu lượng và ngừng chuyển yêu cầu đến node không khỏe. Có thể dùng HAProxy, NGINX, Apache HTTP Server hoặc dịch vụ cân bằng tải của cloud.
- **Các node Nexus** chạy cùng phiên bản và có cùng cấu hình trong `nexus.properties`. Mỗi node phải đáp ứng độc lập yêu cầu CPU, bộ nhớ và file descriptor. Đặt các node trên những máy chủ riêng để một lỗi máy chủ không làm dừng toàn bộ cụm.
- **PostgreSQL bên ngoài** lưu metadata và trạng thái mà các node cùng cần truy cập. Kết nối giữa Nexus và database phải có độ trễ thấp. Nexus HA yêu cầu PostgreSQL bên ngoài; H2 nhúng không phải cấu hình database cho cụm HA.
- **Shared blob store** lưu nội dung artifact. Tất cả node đang hoạt động phải truy cập được cùng vùng dữ liệu này. Ví dụ nền tảng lưu trữ được tài liệu Sonatype liệt kê gồm AWS S3, Azure Blob Storage, Google Cloud Storage, AWS EFS và NFS v4.
- **Local storage của từng node** dành cho dữ liệu làm việc cục bộ như thư mục `sonatype-work`; nó không thay thế database hoặc blob store dùng chung.

Các node HA phải nằm trong **cùng một data center hoặc region**. Sonatype cảnh báo việc triển khai một cụm HA xuyên nhiều region có thể làm tăng độ trễ database và gây mất dữ liệu. Nếu cần phân phối nội dung sang khu vực địa lý khác, hãy đánh giá các mô hình federation hoặc Disaster Recovery (DR) được tài liệu Sonatype hỗ trợ thay vì kéo dài một cụm HA qua nhiều region.

HA cũng không tự bảo vệ mọi thành phần. Nếu load balancer, PostgreSQL hoặc blob store chỉ có một điểm lỗi, thành phần đó vẫn có thể làm dịch vụ ngừng hoạt động. Vì vậy cần thiết kế tính sẵn sàng cho cả đường truy cập, database và storage. Với PostgreSQL, tài liệu Nexus nêu rõ Nexus Repository không hỗ trợ PostgreSQL chạy theo mô hình active/active; cấu hình hai node database trong kiến trúc tham chiếu dùng một node ghi và một node đọc để hỗ trợ failover và backup.

**HA khác DR và backup:** HA xử lý lỗi vận hành trong phạm vi cụm đang phục vụ. DR chuẩn bị cho sự cố lớn như mất toàn bộ site hoặc region. Backup tạo bản có thể khôi phục khi dữ liệu bị xóa, hỏng hoặc thay đổi ngoài ý muốn. Một cụm HA vẫn có thể đồng bộ thao tác xóa nhầm đến mọi node, vì vậy không thể thay thế backup và diễn tập restore.

## 2. Đối chiếu edition và quyền sử dụng tính năng

Sonatype công bố các edition Community Edition (CE), Pro, Pro+ và Enterprise. Feature matrix là căn cứ để so sánh tính năng tại thời điểm triển khai; tên gói, giới hạn và quyền lợi có thể thay đổi theo hợp đồng hoặc cập nhật sản phẩm.

| Edition | Mô hình và mục đích | Khả năng liên quan đến tính sẵn sàng |
|---|---|---|
| **Community Edition (CE)** | Miễn phí, self-hosted; phù hợp học tập, thử nghiệm và nhóm nhỏ trong giới hạn vận hành được công bố. | Không có HA/clustering, SSO/SAML, cloud blob storage hoặc DR replication trong feature matrix. Bảng edition hiện công bố giới hạn 40.000 components và 100.000 requests mỗi ngày. |
| **Pro** | Gói thương mại cho pipeline quan trọng; có self-hosted và Nexus Repository Cloud. | Có HA/clustering, SSO (SAML 2.0/OIDC), cloud blob storage, DR replication, rollback khi xóa nhầm và hỗ trợ FIPS theo feature matrix. |
| **Pro+** | Mở rộng Pro với các kiểm soát bảo mật đầu vào và quản trị dependency. | Bao gồm các khả năng HA của Pro; bổ sung automated malware quarantine, policy gate theo tuổi/CVSS/risk, kiểm soát license và pháp lý, cùng kiểm soát dependency cho AI/MCP. |
| **Enterprise** | Hướng đến phân phối repository ở quy mô lớn và nhiều khu vực. | Feature matrix hiện đánh dấu HA/clustering và CDN là khả dụng. Bundled releases, federation, enterprise reporting và tiered storage được ghi là coming soon; cần kiểm tra trạng thái phát hành trước khi đưa vào thiết kế. |

HA là quyền lợi thương mại. Tài liệu yêu cầu HA chuyên biệt nêu Nexus Repository Pro license; feature matrix hiện hành cũng đánh dấu HA có ở Pro, Pro+ và Enterprise. Khi mua hoặc gia hạn, cần xác nhận entitlement HA theo đúng SKU và hợp đồng của tổ chức. Không nên suy luận quyền HA chỉ từ việc đã cài được phần mềm hoặc đang sử dụng một license cũ.

### Cách license được áp dụng

- Với triển khai **self-hosted**, file license Sonatype có đuôi `.lic` mở khóa các tính năng của tier đã mua. Instance self-hosted không có license thương mại hợp lệ sẽ hoạt động như Community Edition. Việc cài license hợp lệ kích hoạt tính năng của tier mà không cần cài lại binary.
- Với **Nexus Repository Cloud (SaaS)**, Sonatype cấp phát và quản lý edition theo subscription của tenant; khách hàng không tự tải file `.lic` lên instance.
- Trong **cụm nhiều node**, mọi instance phải có license hợp lệ. Tài liệu License Management mô tả cách cập nhật license trong cluster và yêu cầu cập nhật cấu hình để node mới khởi động bằng license hiện hành. Vì vậy, cần kiểm tra ngày hết hạn, quy trình gia hạn và cách cấp license cho node thay thế trước khi đưa cụm vào production.
- Từ Nexus Repository 3.97.0, Pro+ bao gồm entitlement Repository Firewall. Triển khai self-hosted muốn dùng các khả năng này cần license Pro+ trên Nexus Repository và IQ Server được kết nối, với IQ Server phiên bản 208 trở lên. Pro có thể dùng Repository Firewall khi có entitlement Firewall riêng.

Không nên chọn edition chỉ theo số lượng người dùng. Hãy xác định trước yêu cầu về HA, SSO, storage, DR, kiểm soát bảo mật dependency và phân phối nội dung. Nếu pipeline phát hành phải tiếp tục hoạt động khi một node Nexus hỏng, CE không đáp ứng yêu cầu HA dù cấu hình thêm reverse proxy hoặc load balancer ở phía trước.

## 3. Đọc trạng thái hỗ trợ của phiên bản Nexus Repository

Nexus Repository 3 có vòng đời hỗ trợ được Sonatype công bố theo từng version line:

- **General Availability (GA):** được hỗ trợ đầy đủ trong một năm kể từ ngày phát hành phiên bản ban đầu.
- **Extended Maintenance:** thêm sáu tháng bảo trì sau giai đoạn GA.
- **Sunset:** phiên bản đã hết giai đoạn hỗ trợ theo vòng đời được công bố; cần lập kế hoạch nâng cấp thay vì tiếp tục coi đây là phiên bản production được hỗ trợ.

Trạng thái được áp dụng theo version line gốc, không phải mỗi patch có một đồng hồ hỗ trợ độc lập. Ví dụ, bản vá mới của một nhánh cũ không làm nhánh đó quay lại giai đoạn GA. Bởi vậy, khi kiểm kê cần ghi cả version line, trạng thái PDLC và ngày sunset.

**Ảnh chụp trạng thái tại ngày 30-11-2026** theo trang Sonatype Nexus Repository 3 Versions Status:

| Version line | Trạng thái tại ngày đối chiếu | Mốc đáng chú ý |
|---|---|---|
| **3.98.0–3.98.3** | GA | 3.98.3 phát hành ngày 19-11-2026; extended maintenance dự kiến từ 03-11-2027 và sunset ngày 03-05-2028. |
| **3.97.0–3.97.5** | GA | Bản vá 3.97.5 phát hành ngày 19-11-2026; sunset ngày 14-04-2028. |
| **3.96.0–3.96.6** | GA | Bản vá 3.96.6 phát hành ngày 18-11-2026; sunset ngày 01-03-2028. |
| **3.87.0–3.87.4** | GA | Extended maintenance dự kiến bắt đầu ngày 02-12-2026; sunset ngày 02-06-2027. |
| **3.86.0–3.86.5** | Extended Maintenance | Sunset ngày 05-05-2027. |

Tại ngày đối chiếu, nhánh mới nhất được trang trạng thái liệt kê là **3.98.0–3.98.3**, trong đó 3.98.3 là patch mới nhất của nhánh. Bảng này chỉ là ảnh chụp theo ngày, không phải danh sách cố định cho các lần triển khai sau. Trước mỗi đợt nâng cấp, hãy mở trang version status và release notes để kiểm tra trạng thái mới nhất, bản vá mới, known issues và upgrade impacts.

### Kiểm tra các phụ thuộc nền tảng

Version status của Nexus chỉ là một phần của ma trận tương thích. Người vận hành còn phải đối chiếu runtime, hệ điều hành, database, storage và nền tảng triển khai:

| Thành phần | Cách kiểm tra |
|---|---|
| **Java** | Tài liệu System Requirements hiện yêu cầu OpenJDK 21. Từ release 3.78.0, bản phân phối Nexus đã bao gồm JVM được khuyến nghị; ưu tiên dùng JVM đi kèm và kiểm tra Java Compatibility Matrix nếu thay đổi runtime. |
| **Hệ điều hành** | Sonatype liệt kê Linux, Windows và macOS là các hệ điều hành được hỗ trợ; hệ điều hành khác chưa được Sonatype kiểm thử hoặc hỗ trợ chính thức. |
| **Database** | Nexus hỗ trợ H2 nhúng và PostgreSQL bên ngoài trong các cấu hình phù hợp. HA yêu cầu PostgreSQL bên ngoài; phiên bản PostgreSQL phải còn được chính dự án PostgreSQL hỗ trợ. |
| **Blob store** | Xác nhận loại storage và cách truy cập phù hợp với edition, topology và phiên bản Nexus. Trong HA, mọi node phải truy cập được blob store dùng chung. |
| **Kubernetes và cloud** | Đối chiếu phiên bản Kubernetes, Helm chart/operator, cloud provider và hướng dẫn HA tương ứng tại thời điểm triển khai. Không lấy phiên bản tối thiểu trong một tài liệu cũ làm bằng chứng rằng toàn bộ stack hiện tại vẫn được hỗ trợ. |
| **Tích hợp CI/CD** | Kiểm tra client và plugin đang dùng, giao thức registry, chứng thư TLS, xác thực và API có thay đổi trong release notes hay không. |

Một điểm dễ gây nhầm lẫn: tài liệu HA liệt kê Nexus Repository Pro 3.50.0+ như ngưỡng phiên bản của khả năng triển khai HA. Con số này không có nghĩa mọi bản 3.50.0 trở lên vẫn được Sonatype hỗ trợ tại hiện tại. Khả năng kỹ thuật của tính năng và trạng thái hỗ trợ theo PDLC là hai phép kiểm tra độc lập.

## 4. Quy trình đối chiếu trước khi chọn kiến trúc

Thực hiện theo trình tự sau để quyết định có cần HA và chọn phiên bản có thể vận hành lâu dài:

1. **Xác định mục tiêu dịch vụ.** Ghi lại giờ hoạt động, mức độ ảnh hưởng khi pipeline không tải hoặc publish được artifact, yêu cầu uptime, RTO (thời gian khôi phục mục tiêu) và RPO (mức mất dữ liệu chấp nhận được). Ước lượng request rate, số component, dung lượng lưu trữ và tốc độ tăng trưởng.
2. **Chọn topology theo failure domain.** Nếu gián đoạn một node có thể dừng build hoặc release diện rộng, đánh giá HA với nhiều node Nexus, load balancer, PostgreSQL bên ngoài và shared blob store. Nếu yêu cầu là phục hồi sau mất site/region, bổ sung phương án DR và backup riêng.
3. **Đối chiếu edition và hợp đồng.** Đánh dấu các tính năng bắt buộc như HA, SSO, cloud blob storage, DR replication, Firewall hoặc CDN. Xác nhận subscription thực tế có entitlement tương ứng và đủ license cho mọi node.
4. **Chọn version line còn được hỗ trợ.** Kiểm tra PDLC, patch mới nhất, ngày sunset và release notes. Không chỉ kiểm tra số version mà bỏ qua known issues, thay đổi cấu hình, yêu cầu database migration hoặc thay đổi hành vi sau nâng cấp.
5. **Kiểm tra tương thích toàn stack.** Đối chiếu Java, OS, PostgreSQL, storage, Kubernetes/Helm, load balancer và client CI/CD. Ghi lại phiên bản đã kiểm chứng trong hồ sơ triển khai để các node không bị lệch cấu hình.
6. **Thử lỗi và khôi phục trước production.** Dừng từng node để xác nhận load balancer chuyển lưu lượng; kiểm thử database failover, mất kết nối blob store, hết hạn license, khôi phục backup và khởi động node thay thế. Đo RTO/RPO thực tế và xác nhận dữ liệu artifact sau mỗi bài thử.

### Ví dụ lựa chọn

Một tổ chức có nhiều pipeline Maven, npm và Docker; các pipeline cần tải dependency và publish image trong suốt giờ làm việc. Nếu một node Nexus dừng sẽ chặn nhiều nhóm phát hành, nhóm vận hành nên đánh giá Pro hoặc tier cao hơn có entitlement HA, triển khai tối thiểu các node ứng dụng độc lập trong cùng region, đặt sau load balancer, dùng PostgreSQL bên ngoài và blob store dùng chung. Database, load balancer và storage cũng cần phương án dự phòng riêng. Nếu tổ chức còn cần kiểm soát malware và chính sách dependency ở cổng tiếp nhận, hãy so sánh Pro+; nếu cần CDN để phân phối nội dung ở quy mô toàn cầu, đánh giá Enterprise theo các tính năng đã phát hành.

Ngược lại, một nhóm nhỏ dùng Nexus cho thử nghiệm nội bộ, có thể chấp nhận thời gian gián đoạn và nằm trong giới hạn CE, có thể bắt đầu với Community Edition. Nhóm vẫn phải sao lưu định kỳ, thử restore và theo dõi giới hạn sử dụng. Khi Nexus trở thành dịch vụ dùng chung cho các pipeline production, cần đánh giá lại mục tiêu sẵn sàng và entitlement trước khi tải tăng.

## 5. Checklist vận hành

Trước khi phê duyệt một triển khai Nexus Repository, hãy xác nhận:

- [ ] RTO, RPO, uptime mục tiêu, lưu lượng và dung lượng đã được xác định.
- [ ] Topology đáp ứng failure domain; HA không bị nhầm với backup hoặc DR.
- [ ] Edition và hợp đồng có quyền sử dụng đúng tính năng; mọi node trong cluster có license hợp lệ.
- [ ] Các node HA dùng cùng version và cấu hình, chạy trên các máy chủ riêng và nằm trong cùng region/data center.
- [ ] Load balancer, PostgreSQL bên ngoài và shared blob store đã được cấu hình, giám sát và có phương án dự phòng.
- [ ] Version line đang ở trạng thái được hỗ trợ; patch, ngày sunset và release notes đã được kiểm tra.
- [ ] Java, OS, PostgreSQL, storage, Kubernetes/Helm và client CI/CD tương thích với phiên bản đã chọn.
- [ ] Đã thử node failover, database failover, backup/restore và quy trình thay node; kết quả đáp ứng RTO/RPO.
- [ ] Có lịch rà soát version status, gia hạn license, kiểm tra dung lượng và diễn tập DR.

Một quyết định triển khai tốt phải nối được mục tiêu dịch vụ với topology, entitlement và version line cụ thể. Ghi rõ các lựa chọn này trong tài liệu vận hành giúp nhóm CI/CD biết endpoint nào được hỗ trợ, còn nhóm hạ tầng biết phải bảo vệ những failure domain nào khi Nexus trở thành mắt xích quan trọng của chuỗi phát hành.

## Tài liệu tham khảo

- [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) — edition và feature matrix.
- [Requirements for High Availability](https://help.sonatype.com/en/system-requirements-for-high-availability-deployments.html) — yêu cầu topology và hạ tầng cho HA.
- [License Management](https://help.sonatype.com/en/license-management.html) — cài đặt, gia hạn và license trong cluster.
- [Sonatype Nexus Repository 3 Versions Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html) — vòng đời hỗ trợ và trạng thái version line.
- [Sonatype Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) — Java, OS, database và sizing.
- [2026 Self-Hosted Nexus Repository Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html) — các bản phát hành và thay đổi trong năm 2026.
