# Đánh giá yêu cầu hệ thống và ma trận phiên bản hỗ trợ

> **Mô-đun:** COLLABORATION_BITBUCKET — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; vận dụng merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Data Center.  
> **Phạm vi:** **Bitbucket Data Center tự quản lý (self-managed)**, gồm một node hoặc cluster, Bitbucket Mesh, database, shared home, OpenSearch, Git clients và tích hợp CI/CD. Các yêu cầu Bitbucket Cloud không thay thế bảng hỗ trợ của Data Center.  
> **Ngày chụp ma trận:** **15/12/2026**. Phiên bản, ngày hết hỗ trợ và nền tảng được hỗ trợ có thể thay đổi. Luôn mở tài liệu đúng **version đích** trước khi mua hạ tầng, cài đặt hoặc nâng cấp. Các ví dụ số lượng người dùng, node, repo và cấu hình sizing trong bài là **giả định đào tạo**, không phải cấu hình được Atlassian bảo đảm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt Bitbucket Cloud, Bitbucket Data Center và Bitbucket Server cũ; chọn đúng tài liệu cài đặt, license và support lifecycle.
2. Đọc **Supported platforms**, **Upgrade matrix**, **Release notes** và **End of support policy** theo version cụ thể.
3. Đánh giá một bộ phiên bản Bitbucket, Java, hệ điều hành, database, Git server/client, Git LFS, OpenSearch, browser và plugin.
4. Giải thích khác nhau giữa **platform minimum** và **production sizing**; không lấy mức 3 GB RAM tối thiểu làm sizing cho hệ thống doanh nghiệp.
5. Ước tính tài nguyên theo số người dùng, repo size, concurrency của Git clone/fetch, CI parallelism, database, cache và Mesh.
6. Thiết kế kiến trúc một node hoặc cluster gồm load balancer, application nodes, external database, shared home và remote search server.
7. Hiểu điều kiện sử dụng NFS/shared home và các lựa chọn storage khi **toàn bộ Git repositories đã migrate sang Bitbucket Mesh**.
8. Xác định các thay đổi breaking của Bitbucket 10.x và 11.0, đặc biệt Java 25, app packaging, runtime plugin transformation và OpenSearch.
9. Lập ma trận tương thích cho Marketplace apps, custom plugins, Jenkins/Bamboo, reverse proxy, backup/restore và CI clients.
10. Xây dựng preflight checklist, staging test, maintenance plan, rollback và tiêu chí nghiệm thu trước khi đưa phiên bản mới vào production.
11. Đánh giá end-of-support và kế hoạch thương mại của Bitbucket Data Center trong bối cảnh Atlassian Data Center lifecycle.
12. Thực hành một bài đánh giá hệ thống với trạng thái **SUPPORTED / LIMITED / DEPRECATED / UNSUPPORTED / CONFLICT / UNKNOWN** và bằng chứng rõ ràng.

## 1. Chọn đúng sản phẩm và loại triển khai

Tên gọi “Bitbucket” có thể chỉ những sản phẩm và mô hình vận hành khác nhau. Yêu cầu hệ thống không thể suy ra chỉ từ tên sản phẩm.

| Sản phẩm | Mô hình | Ai quản lý hạ tầng? | Tài liệu cần dùng |
| --- | --- | --- | --- |
| **Bitbucket Cloud** | SaaS do Atlassian vận hành | Atlassian vận hành service; khách hàng quản lý workspace, access, pipelines và tích hợp | Bitbucket Cloud docs, Cloud REST API, Cloud plan/features |
| **Bitbucket Data Center** | Self-managed, có thể một node hoặc cluster | Tổ chức vận hành app nodes, DB, shared storage, search, network, backup, upgrades | Supported platforms theo version, Data Center requirements, release notes |
| **Bitbucket Server** | Tên sản phẩm triển khai đơn node trước đây | Khách hàng tự quản lý | Tài liệu lịch sử và thông báo ngừng hỗ trợ; không dùng làm target mới |
| **Bitbucket Data Center trên Kubernetes** | Self-managed thông qua Helm chart/containers | Tổ chức quản lý cluster Kubernetes và hạ tầng; Atlassian hỗ trợ product-specific boundary | DC 11.0 supported platforms, official Helm chart, Kubernetes support disclaimer |
| **Bitbucket Data Center trên AWS/Azure** | Self-managed cloud infrastructure | Tổ chức/cloud provider quản lý hạ tầng theo shared responsibility | Data Center docs và reference deployment tương ứng |

**Không trộn ma trận Cloud và Data Center.** Một tính năng Cloud có thể không tồn tại ở Data Center hoặc có cách cấu hình khác; phiên bản Git/Java/database cho Bitbucket Data Center phải lấy từ trang **Supported platforms của chính version Data Center**.

Bitbucket Data Center có thể chạy trên **một node** nếu tổ chức chưa cần high availability/disaster recovery. Chọn license Data Center không có nghĩa bắt buộc phải tạo cluster ngay. Cluster là quyết định kiến trúc để đáp ứng uptime, khả năng scale và resilience.

## 2. Phiên bản hiện hành và ma trận support tại 15/12/2026

### 2.1. Release mới nhất và LTS

Theo Atlassian release notes:

- **Bitbucket Data Center 11.0** phát hành **08/12/2026**, là platform release chạy trên **Atlassian Data Center Platform 9**.
- **Bitbucket Data Center 10.2** phát hành **03/03/2026**, được đánh dấu là **Long Term Support (LTS)**.
- Bitbucket 10.5 phát hành 29/09/2026; 10.4 phát hành 21/07/2026; 10.3 phát hành 12/05/2026.
- Release 11.0 có thay đổi breaking cho Marketplace/in-house apps và runtime; không nên coi đây là bug-fix upgrade thông thường.

| Phiên bản | Ngày phát hành | Phân loại | End of Support (EoS) | Trạng thái tại 15/12/2026 |
| --- | --- | --- | --- | --- |
| **11.0** | 08/12/2026 | Platform release | **08/12/2028** | Đang được hỗ trợ |
| **10.5** | 29/09/2026 | Feature release | **29/09/2028** | Đang được hỗ trợ |
| **10.4** | 21/07/2026 | Feature release | **21/07/2028** | Đang được hỗ trợ |
| **10.3** | 12/05/2026 | Feature release | **12/05/2028** | Đang được hỗ trợ |
| **10.2** | 03/03/2026 | **LTS** | **03/03/2028** | Đang được hỗ trợ; LTS |
| **10.1** | 20/11/2025 | Feature release | **20/11/2027** | Đang được hỗ trợ |
| **10.0** | 08/09/2025 | Major release | **08/09/2027** | Đang được hỗ trợ |
| **9.6** | 18/03/2025 | Feature release | **18/01/2027** | Đang được hỗ trợ; gần EoS |
| **9.5** | 07/01/2025 | Feature release | **07/01/2027** | Đang được hỗ trợ; gần EoS |
| **9.4** | 03/12/2024 | LTS | **03/12/2026** | **Đã hết hỗ trợ** |

Atlassian Support policy nhìn chung hỗ trợ feature/LTS release trong hai năm kể từ bản đầu tiên. Khi một phiên bản đến EoS, Atlassian không còn cung cấp support cho phiên bản đó. Bản LTS phù hợp với tổ chức có quy trình upgrade chậm và phức tạp, nhưng **LTS không có nghĩa là phiên bản mới nhất hoặc được hỗ trợ vô thời hạn**.

**Ví dụ đánh giá ngày 15/12/2026:**

- Hệ thống chạy 9.4 đã qua EoS ngày 03/12/2026: cần lập kế hoạch nâng cấp và xử lý rủi ro support.
- Hệ thống chạy 9.5 hoặc 9.6 vẫn còn support tại ngày đánh giá, nhưng chỉ còn vài tuần.
- Hệ thống chạy 10.2 có support đến 03/03/2028 và là LTS hiện được Atlassian liệt kê.
- Hệ thống chạy 11.0 có support đến 08/12/2028, nhưng cần vượt qua kiểm tra breaking changes và compatibility trước khi chọn.

### 2.2. LTS, feature release và EoS khác nhau ra sao?

| Khái niệm | Ý nghĩa | Tác động lên kế hoạch |
| --- | --- | --- |
| **Feature release** | Bản phát hành bổ sung tính năng, cải tiến và sửa lỗi | Có thể cần cập nhật plugin/integration và kiểm thử tính năng mới |
| **Platform release** | Bản có thể thay đổi nền tảng/runtime, framework, dependency hoặc compatibility | Phải xem release notes, API changelog, Marketplace app compatibility và test sâu |
| **LTS** | Phiên bản hỗ trợ dài hạn theo chính sách Atlassian | Hợp với upgrade cadence thấp; vẫn phải áp dụng security fixes và lên kế hoạch EoS |
| **Bug-fix release** | Bản vá trong nhánh phiên bản | Vẫn cần đọc release notes; không mặc định mọi bug-fix đều zero downtime |
| **End of Support** | Mốc Atlassian ngừng support cho release | Không còn support chính thức; cần nâng cấp hoặc xử lý rủi ro theo policy |

**Không chọn LTS chỉ dựa vào chữ “LTS”.** Phải kiểm tra các ứng dụng Marketplace, database, Java, Git, search server, plugin nội bộ, backup/restore và nhu cầu tính năng. Một LTS có thể an toàn hơn về chu kỳ hỗ trợ nhưng vẫn không tương thích với một dependency cũ hoặc một tính năng đang dùng.

### 2.3. Product EOL và ngoại lệ Bitbucket Data Center

Atlassian công bố kế hoạch **Data Center End of Life** cho các sản phẩm Data Center bị ảnh hưởng với mốc chung **28/03/2029, 23:59 PST**. Theo thông báo, từ **30/03/2026**, khách hàng mới không còn mua subscription Data Center hoặc app Data Center Marketplace mới; khách hàng hiện hữu có thể mua subscription/app mới và mở rộng subscription đến **30/03/2028, 23:59 PST**. Các sản phẩm bị ảnh hưởng sẽ chuyển read-only khi hết vòng đời theo thông báo.

**Bitbucket và Bamboo Data Center là ngoại lệ được Atlassian nêu rõ:** hai sản phẩm này **không kết thúc vòng đời vào mốc EOL chung năm 2029**. Khách hàng Bitbucket/Bamboo Data Center hiện hữu sẽ được tiếp cận **Bitbucket Hybrid License**, cho phép tiếp tục sử dụng Data Center đồng thời có quyền dùng Bitbucket Cloud. Vì vậy:

- Không lấy ngày 28/03/2029 áp thẳng thành ngày Bitbucket Data Center chuyển read-only.
- Không suy ra mọi phiên bản Bitbucket vẫn được support vô thời hạn: **EoS theo từng version trong bảng 2.1 vẫn áp dụng**.
- Tách quyết định kỹ thuật (version đang được support, platform compatibility) khỏi quyết định thương mại (điều kiện license/renewal/Hybrid License).
- Xác nhận eligibility và điều khoản license với Atlassian/đối tác trước khi lập ngân sách hoặc kế hoạch dài hạn; chính sách có thể thay đổi.

Nguồn chính thức: [Atlassian Data Center End of Life](https://www.atlassian.com/licensing/data-center-end-of-life) và [Atlassian End of Support Policy](https://confluence.atlassian.com/support/atlassian-support-end-of-life-policy-201851003.html).

## 3. Platform matrix: những thành phần nào phải tương thích?

Đối với một version Bitbucket Data Center cụ thể, tối thiểu phải kiểm tra:

1. Bitbucket version và release-specific upgrade notes.
2. Operating system, kernel, libc, CPU architecture.
3. Java runtime mà **Bitbucket thực sự sử dụng**.
4. Database engine và exact major/minor version.
5. Git server version, Git client version, Git LFS client.
6. Search engine (OpenSearch/compatibility).
7. Browser/client requirements.
8. Load balancer, reverse proxy, NFS/shared home, cloud storage.
9. Marketplace apps, custom plugins và in-house integrations.
10. Jenkins/Bamboo/CI, REST API consumers và automation.
11. License/support lifecycle và security advisories.

### 3.1. Cách đọc ký hiệu hỗ trợ

Atlassian Supported platforms phân biệt:

| Trạng thái | Cách hiểu | Hành động |
| --- | --- | --- |
| **SUPPORTED** | Được hỗ trợ cho version cụ thể | Có thể đưa vào đánh giá thiết kế; vẫn phải test cấu hình thực |
| **LIMITED** | Có thể dùng để evaluation nhưng không được dùng cho production | Không chọn cho production |
| **DEPRECATED** | Còn có thể được hỗ trợ tạm thời nhưng dự kiến bỏ ở release sau | Lập kế hoạch thay thế trước khi nâng version |
| **UNSUPPORTED / ERROR** | Không được hỗ trợ hoặc có vấn đề tương thích đã biết | Không đưa vào thiết kế target |
| **CONFLICT** | Các tài liệu Atlassian công khai không thống nhất | Không tự suy đoán; xác nhận với Atlassian Support trước khi mua/nâng cấp |
| **UNKNOWN** | Không có bằng chứng chính thức cho tổ hợp này | Chưa phê duyệt triển khai |

Một nền tảng có thể được hỗ trợ ở **Bitbucket 10.5** nhưng không còn hỗ trợ ở **11.0**. Luôn gắn status với cả version, không ghi chung “PostgreSQL supported” hoặc “Java supported”.

## 4. Ma trận nền tảng Bitbucket Data Center 11.0

Bảng dưới đây là snapshot của trang **Supported platforms – Bitbucket Data Center 11.0** và release notes được Atlassian công bố tại thời điểm soạn bài. Đây là ma trận để bắt đầu đánh giá; không thay thế việc đọc trang hỗ trợ chính thức khi triển khai.

### 4.1. CPU, RAM và operating system

| Thành phần | Thông tin 11.0 | Cách đánh giá |
| --- | --- | --- |
| CPU architecture | x86-64 | Không suy ra ARM64 được hỗ trợ chỉ vì container runtime chạy được |
| CPU tối thiểu | 2+ cores | Đây là mức nền tảng, không phải sizing cho production |
| RAM tối thiểu được liệt kê | 3 GB available memory | Atlassian phân bổ tham khảo 1 GB cho Bitbucket và thêm 2 GB cho Git operations; không dùng làm production target |
| Linux | Kernel 2.6.17+ và glibc 2.7+ theo trang hỗ trợ | Ví dụ RHEL 8/9, Ubuntu LTS, AWS Linux; kiểm tra distribution/kernel thực tế |
| macOS | Evaluation only | Không sử dụng cho production |
| Windows Server | Không còn là môi trường production được hỗ trợ từ Bitbucket 8.0 | Dùng Linux theo supported platforms |
| Dedicated service user | Cần chạy production bằng tài khoản riêng | Không chạy ứng dụng hằng ngày dưới root |

### 4.1.1. Container và Kubernetes

Atlassian cung cấp Docker images/templates và **official Helm charts** cho Bitbucket Data Center. Phạm vi support cần phân biệt:

- Atlassian hỗ trợ các vấn đề thuộc **Bitbucket product** khi dùng Docker templates/official Helm chart.
- Atlassian không nhận support cho bản thân Docker engine hoặc mọi vấn đề của Kubernetes environment.
- Khi tự tùy biến Kubernetes deployment, đối chiếu Helm chart chính thức, support disclaimer, persistent storage, networking, ingress/load balancer, secrets và backup/restore.
- Không suy ra một Kubernetes distribution, CSI driver hoặc storage class được hỗ trợ chỉ vì pod khởi động được.

**3 GB không phải cấu hình production khuyến nghị.** Nó là mức tối thiểu được liệt kê trong supported platforms; production sizing phải dựa trên concurrent clones, repository size, CI workload, database, search và Mesh.

### 4.2. Java runtime và thay đổi của Bitbucket 11.0

| Phiên bản Bitbucket | Java được hỗ trợ/điểm cần chú ý |
| --- | --- |
| 10.x | Theo supported platforms của từng bản 10.x; không lấy Java 25 của 11.0 áp ngược cho 10.x |
| **11.0** | **Yêu cầu Java 25**; Java 21 bị loại khỏi support |

Bitbucket installer có thể cài một JRE OpenJDK được hỗ trợ dành riêng cho Bitbucket. Nếu tổ chức **quản lý Java riêng**, phải cài và cấu hình Java 25 trên **từng Bitbucket node** trước khi khởi động 11.0.

Kiểm tra bằng:

```bash
java -version
```

Lệnh trên chỉ hiển thị Java trên PATH của shell. Bitbucket có thể dùng JRE được cài trong installation directory hoặc cấu hình riêng; phải xác minh **runtime thực tế của tiến trình Bitbucket** bằng startup logs/system information và cấu hình node, không kết luận chỉ từ Java trên terminal.

### 4.3. Database được hỗ trợ

| Database | Supported platforms 11.0 | Ghi chú quan trọng |
| --- | --- | --- |
| PostgreSQL | **16–18** | Kiểm tra driver, collation, encoding, connection limit và upgrade path |
| Oracle | **19c, 23ai** | Đối chiếu bản Oracle edition/patch theo supported platform |
| Amazon Aurora PostgreSQL | **16–17** | Cấu hình PostgreSQL-compatible; một writer, có thể replicate tới readers |
| Azure PostgreSQL Flexible Server | **Một primary node** theo trang supported platforms | Không suy rộng thành mọi cấu hình Azure PostgreSQL |
| Microsoft SQL Server | Supported platforms page liệt kê **2019 và 2022** | Xem cảnh báo xung đột tài liệu bên dưới |
| H2 bundled | Evaluation only cho Data Center | Không dùng H2 thay external DB trong production cluster |
| HSQLDB | Không hỗ trợ cho Data Center; deprecated từ lâu | Không dùng |
| MySQL | Atlassian ghi không hỗ trợ/không khuyến nghị cho Bitbucket Data Center do deadlocks ở tải cao | Không chọn cho thiết kế mới |

Data Center cluster cần database ngoài, dùng chung và có đủ connection capacity cho tất cả application nodes. Tài liệu cài đặt nêu Bitbucket có thể dùng tối đa khoảng **80 database connections cho mỗi cluster node** theo cấu hình mặc định; DB connection limit mặc định có thể quá thấp. DBA phải tính tổng connections, pool, other consumers và headroom. Không suy rộng thành “mọi loại clustered database đều được hỗ trợ”: Atlassian có tài liệu cho một số mô hình HA cụ thể như **Amazon RDS Multi-AZ** và **Aurora PostgreSQL một writer, một hoặc nhiều readers**; xác nhận exact engine/topology trong Supported platforms và deployment guide.

**Xung đột tài liệu SQL Server 2025:** Release notes 11.0 ghi rõ **Microsoft SQL Server 2025 được thêm hỗ trợ**; tuy nhiên bảng Supported platforms 11.0 hiện vẫn liệt kê **SQL Server 2019 và 2022**. Hai trang chính thức chưa thống nhất. Vì vậy:

1. Không tự gắn trạng thái Supported cho SQL Server 2025 chỉ dựa vào một trang.
2. Ghi **CONFLICT** trong ma trận nội bộ.
3. Gửi Atlassian Support yêu cầu xác nhận support chính thức cho Bitbucket 11.0, SQL Server 2025, driver và deployment topology.
4. Lưu ticket/response làm bằng chứng trước khi chốt kiến trúc.

### 4.4. Search server và thay đổi từ Bitbucket 10.0

| Thành phần | Hỗ trợ 11.0 | Ghi chú |
| --- | --- | --- |
| OpenSearch | **2.x, 3.x** | Search server remote |
| Amazon OpenSearch Service | OpenSearch 2.x | Kiểm tra service compatibility |
| Elasticsearch 7 | Không còn được hỗ trợ từ Bitbucket 9.0 | Không tái sử dụng cụm Elasticsearch cũ nếu không có compatibility |
| OpenSearch bundled | Không còn bundled từ **Bitbucket 10.0** | Cần triển khai và kết nối search server remote |

Cluster Data Center cần một remote search server được kết nối tới cluster. Search server có thể là standalone hoặc cluster phía sau load balancer; Bitbucket cluster sử dụng **một remote connection tới search server dùng chung**. Không nhầm “search server có thể cluster” với việc mỗi Bitbucket app node tự cấu hình một search server riêng.

### 4.5. Git server, Git client và Git LFS

| Thành phần | Ma trận 11.0 | Trạng thái/lưu ý |
| --- | --- | --- |
| Git server 2.54.x | Hỗ trợ từ Bitbucket 10.3.1+ | Phù hợp cho 11.0 theo bảng hiện hành |
| Git server 2.50.x | Supported | Kiểm tra bản build cụ thể |
| Git server 2.49.x | Supported | Kiểm tra bản build cụ thể |
| Git server 2.46.x–2.47.x | Supported | Kiểm tra bản build cụ thể |
| Git server 2.42.x | Supported | Phiên bản cũ; cân nhắc nâng theo chính sách security |
| Git server 2.48.x | **Unsupported** | Atlassian ghi nhận regression |
| Git server 2.51.x–2.53.x | **Unsupported / Error** trong ma trận hiện hành | Không dùng chỉ vì đây là phiên bản cao hơn 2.50 |
| Git server 2.43.x–2.45.x | Deprecated / không khuyến nghị | Có performance regression với một số clone/fetch |
| Git client | 1.8.4.3+ trong bảng | Khuyến nghị dùng Git mới nhất tương thích với server |
| Git LFS client | 3.0.0+, 2.0.0+, 1.1.0+ được liệt kê | Kiểm tra tương thích LFS với bản server |

Trang Supported platforms cũng liệt kê các công cụ phụ trợ như **Perl 5.8.8+** và **OpenSSH 7.2+**. Đây là thành phần cần kiểm tra trong môi trường Git/SSH thực tế; không thay thế kiểm tra Git server/client compatibility.

**Phiên bản lớn hơn không luôn đồng nghĩa được hỗ trợ.** Ví dụ Git server 2.51–2.53 có thể không được supported dù số version cao hơn Git 2.50.x.

Các lưu ý bổ sung:

- Atlassian không khuyến nghị Git 2.42.2, 2.43.4, 2.44.1 và 2.45.1 vì hành vi clone protection có thể gây lỗi hoặc cản trở fork.
- Git 2.43–2.45 có regression ảnh hưởng một số loại clone/fetch.
- Git for Windows **2.50.windows** có lỗi khiến git clone đôi lúc treo ở giai đoạn Receiving objects; Atlassian hướng dẫn dùng 2.50.windows.2 đã sửa lỗi.
- Client và Git server phải tương thích. Đừng chỉ kiểm tra Git version trên app node mà bỏ qua Git clients của developer, Jenkins/Bamboo và runner.

### 4.6. Browser, CI/CD và secret managers

| Thành phần | Thông tin 11.0 | Cách đánh giá |
| --- | --- | --- |
| Browser desktop | Latest stable Chrome, Firefox, Edge, Safari | Không dùng legacy Microsoft Edge |
| Minimum browser resolution | 1100 px | Kiểm tra môi trường người dùng nếu dùng kiosk/VDI |
| Jenkins | 2.162+ được liệt kê | Cần Bitbucket Integration plugin; Application Link để dùng đầy đủ Integrated CI/CD |
| Bamboo | 5.6–6.10 hỗ trợ tích hợp hạn chế; **7.0+** cho Integrated CI/CD | Kiểm tra phiên bản và AppLink |
| AWS Secrets Manager | Có tùy chọn plaintext/structured secret theo trang supported platforms | Thiết kế credential và IAM theo hướng dẫn |
| HashiCorp Vault | **KV v2** | KV engine V2 là phiên bản được liệt kê |

Các con số Jenkins/Bamboo ở trên là mức được tài liệu Bitbucket liệt kê cho integration. Không nên coi đây là khuyến nghị chạy một CI server cũ trong production; cần kiểm tra support lifecycle của Jenkins/Bamboo và plugin tương ứng trước khi kết nối.

## 5. Kiến trúc hệ thống: một node và cluster Data Center

### 5.1. Triển khai một node

Phù hợp khi:

- Hệ thống nhỏ hoặc đang ở giai đoạn đánh giá.
- Tổ chức chưa cần active/active high availability.
- Có thể chấp nhận maintenance window/downtime theo thiết kế.
- Có backup/restore được thử nghiệm và có kế hoạch disaster recovery.

Một node **không tự tạo high availability**. Data Center license không làm mất single point of failure ở máy chủ, database hoặc storage.

### 5.2. Cluster nhiều node

Một kiến trúc điển hình:

```mermaid
flowchart TB
    USERS["Developers / Git clients / CI"] --> LB["Load balancer\nHTTP(S) + SSH TCP\nSticky sessions"]
    LB --> APP1["Bitbucket app node 1"]
    LB --> APP2["Bitbucket app node 2"]
    LB --> APP3["Bitbucket app node 3"]
    APP1 <--> APP2
    APP2 <--> APP3
    APP1 <--> APP3
    APP1 --> DB["Shared external database"]
    APP2 --> DB
    APP3 --> DB
    APP1 --> SHARED["Shared home / NFS"]
    APP2 --> SHARED
    APP3 --> SHARED
    APP1 --> SEARCH["Remote OpenSearch"]
    APP2 --> SEARCH
    APP3 --> SEARCH
    APP1 --> MESH["Bitbucket Mesh nodes (if deployed)"]
    APP2 --> MESH
    APP3 --> MESH
```

Các thành phần:

| Thành phần | Vai trò | Yêu cầu chính |
| --- | --- | --- |
| Load balancer | Entry point cho HTTP(S) và SSH | HTTP mode + TCP mode, sticky sessions |
| Application nodes | Chạy Bitbucket web/application và Git request orchestration | Dedicated machines, cùng version, clock/timezone đồng bộ |
| External database | Lưu metadata ứng dụng | Dùng DB được hỗ trợ; shared, dedicated và network latency thấp |
| Shared home | Lưu repository/configuration/attachments/avatars/plugins theo mô hình truyền thống | High-performance storage, một mount point dùng chung |
| OpenSearch | Search server dùng chung | Remote search; phiên bản được hỗ trợ |
| Bitbucket Mesh | Phân phối/lưu trữ Git repositories khi kiến trúc dùng Mesh | Node riêng, storage và network nhanh |
| Local home/cache | Cache, log, temporary files từng app node | Không share nhầm toàn bộ local home giữa các node |

### 5.3. Load balancer và network

Load balancer phải:

- Hỗ trợ **HTTP mode** cho web traffic và **TCP mode** cho SSH traffic.
- Hỗ trợ **session affinity/sticky sessions**.
- Có kết nối LAN băng thông cao và độ trễ thấp tới app nodes.
- Có health check để ngừng gửi request tới node không healthy.
- Thường kết thúc TLS/HTTPS ở load balancer theo thiết kế bảo mật/performance của tổ chức.

Chỉ URL của load balancer cần công khai cho user. App nodes, database, shared filesystem và search server không cần công khai Internet. Dùng firewall/network segmentation để chỉ node được phép mới truy cập cluster/Hazelcast port **5701**; không mở port cluster nội bộ ra mạng user.

### 5.4. Shared home, local home và Bitbucket Mesh

Trong cluster:

- Chỉ thư mục **$BITBUCKET_HOME/shared** được mount dùng chung theo cùng path.
- Các thư mục còn lại, gồm local home, cache, log và temporary files, cần node-local.
- Shared home chứa repository data, configuration, attachments, avatars và plugins trong mô hình truyền thống.
- Local node giữ cache, logs và temporary files.

Nếu **chưa migrate toàn bộ Git repositories sang Bitbucket Mesh**, shared filesystem cần high-performance storage, dedicated server, cùng data center, high-speed LAN, NFS single mount point và NFS lock service.

Nếu **đã migrate toàn bộ Git repositories sang Mesh**, Atlassian liệt kê thêm các lựa chọn shared-home filesystem như NFSv4, Amazon EFS, Amazon FSx for NetApp ONTAP NFS, FSx for OpenZFS và FSx for Lustre. Điều kiện “đã migrate toàn bộ repositories” rất quan trọng; không áp dụng danh sách storage này khi vẫn còn repository trên shared home truyền thống.

### 5.5. Bitbucket Mesh: yêu cầu riêng

Theo Bitbucket Data Center requirements:

- Nên có ít nhất **4 CPUs/vCPUs** cho mỗi Mesh node.
- Nên có tối thiểu **8 GB RAM**, thường cần nhiều hơn tùy repository page cache.
- Filesystem cần xử lý tốt nhiều file nhỏ; xem xét XFS và số inode, không chỉ dung lượng GB.
- Dùng storage có random read/write performance cao.
- Network giữa app nodes và Mesh nodes, cũng như giữa Mesh nodes, nên là **10 GbE hoặc tốt hơn**.
- Ít Mesh node được cấp tài nguyên tốt có thể nhanh hơn nhiều node cấu hình nhỏ.

Không cộng tài nguyên Mesh vào RAM application node một cách máy móc; đây là các node/role riêng và cần sizing riêng.

## 6. Production sizing: từ workload đến CPU, RAM, disk, network

### 6.1. Vì sao 3 GB RAM không phải sizing production?

Trang Supported platforms nêu x86-64, 2+ cores và 3+ GB RAM available. Đây là mức nền tảng tối thiểu. Production còn cần tài nguyên cho:

- JVM của Bitbucket.
- Git server processes chạy **ngoài JVM**.
- Concurrent clones/fetches và initial pushes.
- Third-party apps, indexing và search.
- OS, filesystem cache, logs, monitoring agents.
- Database, OpenSearch và Mesh (nếu các role này đặt riêng thì tính riêng node).

Tăng JVM heap quá mức có thể lấy mất RAM mà Git processes cần. Atlassian nêu heap **1–2 GB thường đủ** cho Bitbucket JVM ở cấu hình thông thường; cần đo app/plugins trước khi thay đổi. Git processes không bị giới hạn bởi JVM **-Xmx**.

### 6.2. Ước tính theo concurrent clones

Atlassian đưa ra các **rough guidelines**:

- Ước tính số concurrent clone operations diễn ra thường xuyên (đặc biệt do CI).
- Cộng khoảng **1 CPU cho mỗi 2 concurrent clone operations**.
- Ước tính memory cho Git clone operations theo công thức gần đúng:

\[
M_{\text{Git}} \approx 1.5 \times C \times \min(R,700\text{ MB})
\]

Trong đó:

- \(C\): số clone operations đồng thời.
- \(R\): repository size trung bình (MB).
- Kết quả là **ước tính memory cho Git clone work**, không phải tổng RAM của toàn cluster hoặc tổng RAM của app JVM.

**Ví dụ đào tạo:** repo trung bình 500 MB, có 4 clone đồng thời:

\[
M_{\text{Git}} \approx 1.5 \times 4 \times 500 = 3000\text{ MB}
\]

Nếu repo trung bình 1 GB, công thức cap ở 700 MB:

\[
M_{\text{Git}} \approx 1.5 \times 4 \times 700 = 4200\text{ MB}
\]

Các phép tính chỉ là điểm khởi đầu. Thực tế phải đo CPU, RSS, GC, clone duration, repository size distribution và peak CI concurrency trong staging/production load tests.

### 6.3. CPU và CI concurrency

Clone là thao tác tốn CPU vì server tạo packfile và nén objects. CI chạy nhiều stage song song có thể kích hoạt nhiều clone cùng lúc.

Cần đo:

- Peak concurrent clones/fetches.
- Số repo lớn và repo có binary history.
- Tần suất pipeline triggers.
- Số stage/job đồng thời trên Jenkins/Bamboo.
- Tỷ lệ HTTPS/SSH, TLS termination và auth latency.
- CPU utilization/steal time và thời gian Git pack generation.

Nếu tăng số app nodes nhưng shared DB hoặc storage vẫn nghẽn, performance có thể không tăng tương ứng. Xác định bottleneck trước khi scale ngang.

### 6.4. Disk và I/O

- Git repository data được lưu trên filesystem; low latency và high IOPS giúp repository operations nhanh hơn.
- Storage throughput cao nhưng latency lớn vẫn có thể không phù hợp cho Git operations.
- SCM cache trên mỗi app node có thể lưu packs đã tạo để phục vụ clone sau, giảm CPU/RAM.
- Atlassian khuyến nghị khi có thể, disk capacity của **$BITBUCKET_HOME/caches** nên tương đương dung lượng **$BITBUCKET_HOME/shared/data/repositories**.
- Theo dõi disk usage, inode exhaustion, IOPS, latency và NFS server process capacity.
- Không để log, temp files, backup hoặc build artifacts lấp đầy partition chứa Git repository.

### 6.5. Network và database

**Network:**

- Không có một bandwidth threshold cố định cho mọi deployment.
- Clone toàn history, CI concurrency và repo size ảnh hưởng lớn đến băng thông.
- Cluster NFS shared-home rất nhạy với network latency.
- Nếu có thể, tách NIC/network cho client-facing traffic và NFS/shared-storage traffic.

**Database:**

- DB lưu metadata; repository data chủ yếu lưu trên filesystem.
- DB size phụ thuộc số repositories và số commits, không tăng tỷ lệ trực tiếp với dung lượng Git objects.
- Atlassian đưa ra rough guideline:

\[
DB_{\text{size}} \approx 100 + \frac{\text{total commits}}{2500}\text{ MB}
\]

Đây là ước lượng thô về storage, không thay capacity planning cho connections, IOPS, backup, transaction rate hoặc retention. Database nên tách máy/VM nếu cần tránh cạnh tranh CPU, RAM và disk I/O với Bitbucket app.

## 7. Đánh giá compatibility cho một hệ thống cụ thể

### 7.1. Thu thập inventory trước khi đọc matrix

| Nhóm | Dữ liệu cần thu thập | Nguồn |
| --- | --- | --- |
| Bitbucket | Version, build number, license, node count | Administration/System information |
| Java | Runtime thật của tiến trình Bitbucket, vendor, version | Startup logs/process/system info |
| OS | Distribution, version, kernel, glibc, architecture | OS inventory |
| Git | Server Git, Git client trên CI/developer nodes | Bitbucket diagnostics, git --version |
| Git LFS | Client version, endpoint, usage | CI/developer environment |
| Database | Engine, exact version, edition, driver, topology | DBA inventory |
| Search | OpenSearch version, topology, authentication | Search cluster inventory |
| Plugins | App key, vendor, version, criticality | Manage apps / Marketplace |
| CI/CD | Jenkins/Bamboo version, plugins, AppLinks, runner/agents | CI administration |
| Storage | Shared home, local home, NFS version, Mesh migration status, IOPS | Storage/network inventory |
| Network | LB, ports, TLS, DNS, firewall, latency | Network diagrams/configuration |
| Browser | Supported browser and version used by teams | Endpoint management |
| Lifecycle | EoS date, LTS, maintenance, renewal plan | Atlassian End of Support Policy |

### 7.2. Template ma trận compatibility

Mỗi dòng cần có **actual version**, **target version**, **official evidence**, **status** và **owner**.

| Component | Actual | Target requirement | Status | Evidence / owner |
| --- | --- | --- | --- | --- |
| Bitbucket | 9.6.x | 11.0 | REVIEW | Upgrade matrix / platform owner |
| Java | 21 | Java 25 | UNSUPPORTED for 11.0 | Release notes / app owner |
| OS | RHEL 8 x86-64 | Supported Linux, kernel/glibc compliant | VERIFY | OS team |
| PostgreSQL | 15 | 16–18 | UNSUPPORTED from 10.0+ | Supported platforms / DBA |
| SQL Server | 2022 | 11.0 matrix conflict for 2025 | CONFLICT / VERIFY | Atlassian Support / DBA |
| Git server | 2.52.x | 2.54.x or another supported version | UNSUPPORTED | Supported platforms / Git admin |
| OpenSearch | 1.x | 2.x or 3.x | UNSUPPORTED from 9.0+ | Search owner |
| Marketplace app | 4.2 | 11.0 compatible build | UNKNOWN until vendor check | App owner |
| Jenkins plugin | Legacy | Current compatible plugin | VERIFY | CI owner |
| Shared storage | Windows NFS | Supported NFS configuration | UNSUPPORTED | Storage owner |

Actual values trên là **ví dụ giả định**. Không dùng bảng mẫu như inventory của một hệ thống thật.

### 7.3. Tính toán trạng thái toàn hệ thống

- Nếu một thành phần **bắt buộc** không được hỗ trợ, hệ thống chưa đạt readiness dù tất cả thành phần khác đều supported.
- Nếu một nguồn chính thức mâu thuẫn, giữ trạng thái **CONFLICT**, không chọn nguồn có vẻ thuận lợi hơn.
- Nếu không có bằng chứng tương thích plugin, trạng thái là **UNKNOWN**, không phải PASS.
- Nếu một nền tảng deprecated nhưng vẫn được support ở version đích, ghi rõ deadline thay thế và risk acceptance.
- Ghi version, timestamp và link bằng chứng để lần review sau có thể tái hiện.

## 8. Ma trận nâng cấp: cách đánh giá version nguồn → version đích

### 8.1. Không chỉ so số version

Một nâng cấp có thể thay đổi đồng thời:

- Java runtime.
- Git server compatibility.
- Database version support.
- Search engine và external OpenSearch requirement.
- Plugin packaging/runtime transformation.
- REST API, web framework và UI.
- Mesh properties và metrics.
- Backup/restore, cluster rolling-upgrade và maintenance procedure.

Vì vậy cần mở **Upgrade matrix**, **Release notes** và **Upgrade guide** cho version đích; không dùng một bảng “N → N+1” chung cho tất cả tổ hợp.

### 8.2. Bitbucket 11.0 có các thay đổi cần chú ý

| Thay đổi 11.0 | Tác động |
| --- | --- |
| Chạy trên Atlassian Data Center Platform 9 | Có breaking changes với Marketplace và in-house apps |
| Yêu cầu Java 25 | Java 21 không còn supported |
| Runtime plugin transformation bị loại bỏ | App còn phụ thuộc cơ chế này bị disable khi upgrade |
| Một số thư viện không còn export cho app | App cần bundle dependency của mình |
| App phải build với JDK 25 | Developer app cần nâng toolchain và test API |
| Mesh repository import/export | Có thể chuyển repo giữa Mesh clusters/sidecars theo API mới |
| SQL Server 2025 được ghi thêm trong release notes | Cần xử lý conflict với Supported platforms page hiện liệt kê 2019/2022 |

**Không nâng production lên 11.0 trước khi kiểm tra mọi app quan trọng.** Một app có thể vẫn hiển thị trong Marketplace nhưng phiên bản hiện cài chưa chắc tương thích với Platform 9.

### 8.3. Upgrade path và downtime

Atlassian upgrade guide cho biết có thể cập nhật từ version Bitbucket Data Center trước đó lên version mới mà không có một upgrade path bắt buộc. Điều này **không có nghĩa** mọi version đều có thể nâng trực tiếp mà không cần chuẩn bị.

- Đọc version-specific upgrade notes và release notes của version đích.
- Đối với major/platform release, tạo staging copy và test upgrade.
- Cluster bug-fix upgrade có thể hỗ trợ no downtime trong một số trường hợp được Atlassian mô tả; không khái quát điều này thành cam kết no downtime cho mọi major/minor release.
- Xác minh app compatibility, database, Java, Git, OpenSearch và integration trước maintenance window.
- Backup đầy đủ và thử restore trước khi nâng production.

## 9. Preflight checklist trước khi triển khai hoặc nâng cấp

### 9.1. Hạ tầng và dữ liệu

- [ ] Version đích nằm trong support lifecycle và license/maintenance còn hợp lệ.
- [ ] OS, kernel, glibc, CPU architecture đáp ứng supported platforms.
- [ ] Java runtime thật của từng node đúng version.
- [ ] Git server/client và Git LFS tương thích.
- [ ] Database engine/version/driver/topology được support; connection pool đủ.
- [ ] OpenSearch version và authentication được support.
- [ ] Shared home/NFS/Bitbucket Mesh đáp ứng topology và performance.
- [ ] Load balancer HTTP/TCP, sticky session, health checks và TLS đúng.
- [ ] Cluster node clocks/timezone đồng bộ; Hazelcast firewall chỉ cho node được phép.
- [ ] CPU/RAM/disk/IOPS/inodes/network có capacity dựa trên workload thực.
- [ ] Backup DB, shared home, configuration và LFS/attachments liên quan được thực hiện.
- [ ] Restore rehearsal thành công trong môi trường không production.

### 9.2. Ứng dụng và tích hợp

- [ ] Tất cả Marketplace apps có version tương thích với version đích.
- [ ] In-house apps đã được build/test theo JDK và API/framework mới.
- [ ] App không phụ thuộc runtime plugin transformation khi nâng lên 11.0.
- [ ] Jenkins/Bamboo plugins, Application Links và webhook consumers đã kiểm tra.
- [ ] REST API clients, custom hooks, Git integrations và automation đã test.
- [ ] Search indexing/reindexing plan và expected duration được ghi.
- [ ] Monitoring, alerting, backup jobs và log forwarding đã xác minh.

### 9.3. Change window và rollback

- [ ] Có owner, approver, downtime window và communication plan.
- [ ] Staging upgrade đã chạy trên bản copy tương tự production.
- [ ] Smoke tests cho clone/fetch/push, PR, permissions, search, CI, webhooks đạt.
- [ ] Đã ghi version/build number, DB schema state, app versions và config trước upgrade.
- [ ] Rollback procedure có người chịu trách nhiệm và dữ liệu backup đã restore test.
- [ ] Không giả định downgrade binary đơn giản sau khi DB schema đã migrate.
- [ ] Có điều kiện **abort** cụ thể nếu health checks, data integrity hoặc app compatibility fail.
- [ ] Sau upgrade, xác minh tất cả nodes cùng version và cluster health ổn định.

## 10. Đánh giá yêu cầu qua ví dụ: tổ chức Commerce

### 10.1. Nhu cầu giả định

- 1.200 developer/engineer accounts.
- 4.000 repositories.
- 12.000 pull requests/tháng.
- 20 concurrent CI clones trong giờ cao điểm.
- Repo trung bình 500 MB, có một số repo lớn nhiều GB.
- Jenkins cho build, OpenSearch cho code search.
- Yêu cầu HA và maintenance windows ngắn.

Đây là workload minh họa. Không suy ra số node chính xác chỉ từ số người dùng; phải dùng **concurrent operations, repo size, CI behavior và load profiles**.

### 10.2. Những câu hỏi thiết kế

1. 20 concurrent clones có xuất hiện đồng thời hay chỉ peak ngắn?
2. CI có parallel stages tạo thêm clone không?
3. Repository data có nằm trên shared home hay đã migrate hết sang Mesh?
4. DB là PostgreSQL/Oracle/SQL Server nào, version/driver có được support?
5. OpenSearch cluster có đủ RAM/disk và chỉ một remote connection từ Bitbucket cluster?
6. App nodes có thể truy cập DB, shared home, search, Mesh qua low-latency network?
7. Plugin nào có business-critical function, đã xác nhận 11.0 compatibility chưa?
8. Có yêu cầu disaster recovery ở vùng/region khác không?
9. Backup và restore có đáp ứng RPO/RTO?
10. Team có thể duy trì LTS 10.2 hay cần feature/Platform release 11.0?

### 10.3. Tính rough sizing cho Git clones

Với 20 clone đồng thời, repo trung bình 500 MB:

- Rough CPU guideline: 1 CPU/2 concurrent clones → khoảng **10 CPU cho clone concurrency** theo rule of thumb.
- Rough Git memory: \(1.5 \times 20 \times 500 = 15.000\) MB (~15 GB) cho phần Git clone workload.

**15 GB không phải tổng RAM của app nodes.** Còn phải tính JVM, OS, caches, plugin overhead, peak variance và các Git operations khác. Có thể phân bổ workload bằng cluster nodes và Mesh, sau đó chạy load test để kiểm tra CPU, memory, clone latency, storage IOPS và NFS latency.

### 10.4. Đề xuất kiến trúc để thử nghiệm

- Load balancer riêng, HTTP(S) + SSH TCP, sticky sessions.
- Application nodes cùng version và cấu hình tương đương, NTP đồng bộ.
- External PostgreSQL/Oracle/SQL Server được xác nhận support; không dùng MySQL.
- Remote OpenSearch 2.x/3.x.
- Shared home dùng NFS high-performance nếu còn repositories; nếu toàn bộ repo đã migrate sang Mesh thì đánh giá storage alternatives.
- Mesh nodes có ít nhất 4 vCPU, 8 GB RAM và 10 GbE; sizing thực tế theo repo/throughput.
- SCM cache và SSD/local cache phù hợp clone workload.
- Jenkins plugin/AppLink tương thích; giới hạn CI concurrency theo kết quả load test.
- Monitoring cho app JVM, Git processes, DB pool, OpenSearch, Mesh, NFS latency, disk/inodes, clone duration và 5xx/errors.

Đây là **target architecture để test**, không phải cấu hình đã được phê duyệt hoặc benchmark.

## 11. Kiểm tra nhanh bằng lệnh và trang quản trị

Các lệnh dưới đây hỗ trợ inventory; không thay việc kiểm tra version mà Bitbucket process thực sự dùng.

### 11.1. Kiểm tra trên node Linux

```bash
# Operating system and architecture
uname -a
uname -m
getconf GNU_LIBC_VERSION

# Java and Git available in current shell
java -version
git --version

# Filesystem and mount information
df -h
df -i
findmnt

# NFS mount details (when NFS is used)
nfsstat -m

# OpenSearch endpoint reachability (use approved endpoint)
curl -sS -o /dev/null -w "%{http_code}\n" \
  https://opensearch.example.invalid/
```

`example.invalid` là hostname giả định. Không chạy lệnh trên production nếu chưa được ủy quyền; thay endpoint bằng địa chỉ test được tổ chức cho phép. Lệnh `java -version` và `git --version` chỉ cho biết binary trên PATH của shell.

### 11.2. Kiểm tra database

Với PostgreSQL client:

```bash
psql --version
```

`psql --version` cho biết client version, không chứng minh database server version. DBA phải xác minh server version, JDBC driver, connection capacity, topology và supported platforms của Bitbucket.

### 11.3. Trang quản trị Bitbucket

- **Administration / System information:** xác nhận Bitbucket version/build, environment và thông tin hệ thống.
- **Manage apps / Bitbucket update check:** kiểm tra compatibility app theo version đích.
- **Support Tools / Log analyzer:** rà vấn đề trước upgrade.
- **Cluster administration:** kiểm tra node membership và health.
- **Repository/Project settings:** kiểm tra integrations và repo operations trong smoke tests.
- **Marketplace app version history:** xác minh vendor release tương thích, không chỉ tên app.

## 12. Troubleshooting khi hệ thống không đạt compatibility

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Bitbucket 11.0 không khởi động | Java 21 hoặc runtime khác Java 25 | Kiểm tra runtime thật trên từng node, startup logs |
| App bị disable sau upgrade | App phụ thuộc runtime plugin transformation hoặc chưa tương thích Platform 9 | Cập nhật app/build transformerless, kiểm tra bundled dependencies |
| Database connection fail | Engine/version/driver không hỗ trợ, connection pool thiếu | Đối chiếu Supported platforms và DB logs |
| SQL Server 2025 bị từ chối | Supported platforms page và release notes có thông tin khác nhau | Mở Atlassian Support case; giữ trạng thái CONFLICT |
| Startup lỗi sau OS upgrade | Kernel/glibc/filesystem/NFS compatibility | Kiểm tra OS supported platform và storage mount |
| Search không hoạt động sau Bitbucket 10 | Nghĩ OpenSearch còn bundled | Triển khai remote OpenSearch supported và cấu hình connection |
| Cluster node không join | Hazelcast/network/firewall/clock/timezone | Kiểm tra port 5701, NTP, timezone, multicast/TCP discovery |
| Người dùng bị logout liên tục | Sticky sessions không hoạt động | Kiểm tra LB session affinity và proxy headers |
| Clone chậm hoặc timeout | CPU/memory/IOPS/NFS/network hoặc clone concurrency cao | Đo Git processes, clone load, storage latency |
| Push/fetch bị lỗi ở Git version cụ thể | Git server/client version không supported hoặc regression | Dùng Git version supported theo matrix |
| Git clone treo ở Windows client | Git for Windows 2.50.windows bug | Nâng lên 2.50.windows.2 hoặc bản supported |
| DB pool hết connection | Concurrent operations, node count, DB max connections | Đo connection usage và cấu hình pool/DB |
| Mesh GC lỗi/no space | Disk/inodes/IOPS không đủ | Kiểm tra filesystem, inode và Mesh node resources |
| NFS latency cao | Storage đặt xa, network chậm hoặc server quá tải | Đo RTT/IOPS, tách network, đánh giá Mesh migration |
| LFS clone không tải được file | Git LFS client, auth, network hoặc object store | Đối chiếu Git LFS client support và endpoint |
| CI integration thiếu PR/build status | Jenkins plugin/Bamboo version/AppLink không tương thích | Kiểm tra plugin và Application Link |
| Upgrade hoàn tất nhưng search trống | Index chưa rebuild hoặc search service chưa ready | Theo runbook reindex, theo dõi remote search health |
| Backup tồn tại nhưng restore fail | Chỉ backup DB mà thiếu shared home/config hoặc thiếu version mapping | Thử restore đầy đủ theo disaster recovery guide |
| EoS đã qua | Hệ thống vẫn chạy version hết support | Lập upgrade plan, risk acceptance và owner |
| Browser không hiển thị UI đúng | Browser cũ hoặc resolution thấp | Dùng latest stable supported browser và viewport phù hợp |

## 13. Bài thực hành: lập ma trận tương thích cho Bitbucket Data Center 11.0

### 13.1. Mục tiêu

Người học nhận một cấu hình giả định, phân loại từng thành phần theo Supported platforms và xây dựng danh sách remediation trước khi nâng cấp.

### 13.2. Inventory giả định

```text
Current Bitbucket: 9.6.2
Target Bitbucket: 11.0.0
OS: RHEL 8 x86-64
Java runtime: OpenJDK 21
Git server: 2.52.0
Git client: 2.50.windows
Database: PostgreSQL 15
Search: Elasticsearch 7
Topology: 3 app nodes, shared NFS, no Mesh
CI: Jenkins + Bitbucket Integration plugin (old build)
Marketplace apps: 14 installed, 3 business-critical
Load: 12 concurrent clones at peak
Repository average: 600 MB
```

### 13.3. Nhiệm vụ

1. Tạo ma trận với các cột: component, actual version, target requirement, evidence URL, status, risk, owner, remediation.
2. Đánh giá Java 21, Git server 2.52, PostgreSQL 15 và Elasticsearch 7 cho target 11.0.
3. Kiểm tra Git for Windows 2.50.windows có issue nào cần lưu ý.
4. Đọc 11.0 release notes để xác định app packaging/runtime transformation changes.
5. Liệt kê thông tin phải lấy từ vendor cho 3 Marketplace apps business-critical.
6. Kiểm tra NFS shared-home, network latency, load balancer, Hazelcast và external DB.
7. Ước lượng rough CPU/Git memory theo 12 concurrent clones và 600 MB repo size.
8. Thiết kế staging upgrade test, backup/restore rehearsal và smoke tests.
9. Ghi rõ các mục **CONFLICT/UNKNOWN** cần Atlassian Support hoặc vendor xác nhận.
10. Chỉ đánh dấu Ready khi mọi required component có bằng chứng.

### 13.4. Mẫu ma trận nộp bài

```text
Evaluation date:
Source Bitbucket version/build:
Target Bitbucket version/build:
Target release type (feature/platform/LTS):
Target EoS:
License / maintenance:
OS / kernel / glibc:
CPU architecture:
CPU / RAM per app node:
Java runtime actually used:
Git server:
Git clients:
Git LFS:
Database engine/version/driver/topology:
OpenSearch:
Shared home filesystem:
Bitbucket Mesh:
Load balancer / reverse proxy:
CI server / plugin / AppLinks:
Marketplace app inventory:
Concurrent clones / repository size:
Network latency / bandwidth:
Disk IOPS / inode capacity:
Backup and restore evidence:
Security advisories reviewed:
Upgrade test results:
Status by component:
Unresolved conflicts:
Approver:
Go / No-Go decision:
```

### 13.5. Tiêu chí đạt

| Tiêu chí | Bằng chứng |
| --- | --- |
| Phân biệt Cloud và Data Center | Chọn đúng docs/license/version |
| Version lifecycle | Ghi đúng LTS/EoS và ngày đánh giá |
| Platform matrix | Không dùng nền tảng không supported |
| Java/Git/DB/Search | Version và vendor support được xác minh |
| Topology | App nodes, DB, shared home, LB, search đúng vai trò |
| Sizing | Có concurrent clone, repo size, CPU/RAM/IOPS reasoning |
| Plugins | Vendor/in-house app compatibility được xác nhận |
| Upgrade safety | Staging, backup/restore, rollback, maintenance plan |
| Evidence | Mọi PASS có link/ticket/timestamp |
| Risk handling | CONFLICT/UNKNOWN có owner và deadline |
| Go/No-Go | Không bỏ qua blocker chỉ để hoàn thành lịch |

## 14. Câu hỏi tự kiểm tra

1. Bitbucket Cloud và Bitbucket Data Center khác nhau ở ai vận hành hạ tầng?
2. Vì sao một bảng supported platform của Bitbucket 10.5 không đủ để phê duyệt Bitbucket 11.0?
3. Phiên bản Bitbucket Data Center mới nhất tại ngày 15/12/2026 là phiên bản nào?
4. Version 10.2 có ý nghĩa LTS gì?
5. End of Support khác End of Life ở điểm nào trong tài liệu Atlassian?
6. Bitbucket 9.4 còn support tại ngày 15/12/2026 không?
7. Vì sao 3 GB RAM không phải production sizing?
8. Bitbucket 11.0 yêu cầu Java nào và loại Java nào?
9. Điều gì xảy ra với app phụ thuộc runtime plugin transformation khi nâng lên 11.0?
10. Tại sao in-house app phải test trên staging?
11. Database nào được liệt kê cho Bitbucket 11.0?
12. Vì sao không dùng H2 làm database production cho Data Center cluster?
13. SQL Server 2025 đang có xung đột tài liệu nào?
14. OpenSearch từ version nào không còn bundled với Bitbucket?
15. Git server 2.48.x có được supported không?
16. Vì sao Git 2.51.x–2.53.x không thể được mặc định là tương thích chỉ vì version cao?
17. Git server và Git client có cần cùng version không?
18. Git LFS client cần kiểm tra trong trường hợp nào?
19. Vai trò của load balancer trong cluster là gì?
20. Vì sao load balancer cần HTTP và TCP mode?
21. Sticky sessions giải quyết vấn đề gì?
22. Port Hazelcast 5701 nên được mở cho những host nào?
23. Cluster nodes có yêu cầu đồng bộ clock/timezone không?
24. Vì sao Data Center cluster cần external database?
25. Shared home khác local home ở nội dung lưu trữ nào?
26. Khi nào có thể dùng các lựa chọn storage bổ sung sau khi migrate sang Mesh?
27. Bitbucket Mesh cần quan tâm RAM, CPU, storage, inode và network như thế nào?
28. Tại sao concurrent clone operations ảnh hưởng CPU và memory?
29. Công thức rough sizing Git memory có những biến nào?
30. Vì sao tăng JVM heap có thể làm Git clone chậm hơn?
31. Disk IOPS và latency ảnh hưởng repository operations ra sao?
32. Shallow clone ở CI có làm giảm remote repository size không?
33. Vì sao database size không tỷ lệ trực tiếp với Git repository size?
34. Tại sao backup phải bao gồm database và shared home/configuration?
35. Một plugin chưa có compatibility statement nên đánh dấu PASS hay UNKNOWN?
36. Vì sao “upgrade path không bắt buộc” không có nghĩa có thể bỏ staging test?
37. Bitbucket 11.0 có những thay đổi nào trong Atlassian Data Center Platform 9?
38. Tại sao cần kiểm tra support lifecycle của Jenkins/Bamboo plugin ngoài Bitbucket?
39. Bitbucket và Bamboo Data Center có cùng EOL như các Data Center products khác không?
40. Một ma trận có trạng thái CONFLICT nên được phê duyệt production khi nào?

## 15. Tài liệu tham khảo chính thức

### Bitbucket Data Center: version, release và compatibility

- [Supported platforms — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html): Java, OS, database, Git, LFS, OpenSearch, browser và CI/CD integrations.
- [Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html): ngày phát hành, Platform 9, Java 25, SQL Server 2025 và app breaking changes.
- [Upgrade matrix](https://confluence.atlassian.com/bitbucketserver/upgrade-matrix-966065971.html): so sánh version, feature, supported platform changes và LTS.
- [Bitbucket Data Center upgrade guide](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html): preflight, app compatibility, staging và upgrade.
- [End of support announcements](https://confluence.atlassian.com/bitbucketserver/end-of-support-announcements-776640855.html): platform deprecation theo release.
- [Atlassian End of Support Policy](https://confluence.atlassian.com/support/atlassian-support-end-of-life-policy-201851003.html): chu kỳ support và EoS dates theo sản phẩm/version.
- [Atlassian Data Center End of Life](https://www.atlassian.com/licensing/data-center-end-of-life): lifecycle Data Center và ngoại lệ Bitbucket/Bamboo.

### Hạ tầng, cluster, sizing và Mesh

- [Install Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html): single-node/cluster, database, NFS, OpenSearch, load balancer và node setup.
- [Bitbucket Data Center requirements 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-requirements-913477100.html): component requirements, external DB, shared home, Mesh và remote search.
- [Scaling Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/scaling-bitbucket-data-center-776640073.html): concurrent clones, CPU/RAM, disk, network, database sizing.
- [Clustering with Bitbucket](https://confluence.atlassian.com/bitbucketserver/clustering-with-bitbucket-776640164.html): cluster topology và high availability.
- [Bitbucket Mesh](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-1128304351.html): repository storage và Mesh architecture.
- [Deploy Bitbucket Data Center in AWS](https://confluence.atlassian.com/bitbucketserver/deploy-bitbucket-data-center-in-aws-776640083.html): AWS reference architecture.

### Git, database, search và integrations

- [Connect Bitbucket to PostgreSQL](https://confluence.atlassian.com/bitbucketserver/connect-bitbucket-to-postgresql-776640056.html): database setup và driver.
- [Connect Bitbucket to SQL Server](https://confluence.atlassian.com/bitbucketserver/connect-bitbucket-to-sql-server-776640055.html): SQL Server connection.
- [Connect Bitbucket to Oracle](https://confluence.atlassian.com/bitbucketserver/connect-bitbucket-to-oracle-776640057.html): Oracle configuration.
- [Install and configure a remote OpenSearch server](https://confluence.atlassian.com/bitbucketserver/install-and-configure-a-remote-opensearch-server-1095774016.html): remote search setup.
- [Installing and upgrading Git](https://confluence.atlassian.com/bitbucketserver/installing-and-upgrading-git-776640049.html): Git server compatibility.
- [Git LFS](https://confluence.atlassian.com/bitbucketserver/git-large-file-storage-lfs-776640052.html): Git LFS client and storage.
- [Integrated CI/CD](https://confluence.atlassian.com/bitbucketserver/integrated-ci-cd-776640040.html): Jenkins/Bamboo integration and Application Links.
- [Checking app compatibility with application updates](https://confluence.atlassian.com/bitbucketserver/checking-app-compatibility-with-application-updates-776640063.html): Marketplace app compatibility checks.

> **Ghi nhớ:** Một hệ thống Bitbucket Data Center chỉ được xem là sẵn sàng khi **version đích, Java, OS, Git, database, OpenSearch, storage, topology, Marketplace apps và CI integrations đều có bằng chứng tương thích**. Hãy phân biệt **minimum platform requirement** với production sizing; đo concurrent clones, repository size, RAM, CPU, disk IOPS, NFS latency và Mesh workload. Với 11.0, phải đặc biệt kiểm tra **Java 25, Platform 9 và app packaging changes**. Nếu tài liệu chính thức mâu thuẫn — như SQL Server 2025 được nêu trong release notes nhưng chưa xuất hiện trong bảng supported platforms — giữ trạng thái **CONFLICT** và xác nhận với Atlassian trước khi chốt kiến trúc. Không dùng một version number hoặc một bảng cũ để thay cho ma trận compatibility của release đích.
