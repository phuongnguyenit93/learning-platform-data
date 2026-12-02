# Vulnerable component

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích thành phần phần mềm dễ tổn thương và phân biệt lỗ hổng trong dependency với thành phần độc hại hoặc bị giả mạo.
- Kiểm kê dependency trực tiếp, gián tiếp, package hệ điều hành, runtime, plugin, thư viện native, base image và thành phần được vendored.
- Theo dõi phiên bản, nguồn gốc, owner, vị trí triển khai và consumer của từng thành phần.
- Đọc và diễn giải CVE, CVSS, EPSS, KEV cùng advisory của nhà cung cấp mà không chỉ dựa vào một điểm số.
- Đánh giá khả năng khai thác dựa trên exposure, reachability, cấu hình, quyền của tiến trình và đường tấn công thực tế.
- Sử dụng SCA, SBOM và VEX để phát hiện, phân tích và truyền đạt trạng thái lỗ hổng.
- Ưu tiên upgrade, patch, backport, remove hoặc mitigation theo rủi ro và khả năng tương thích.
- Kiểm soát dependency version, lockfile, package source và quy trình cập nhật.
- Quản lý exception có thời hạn, bằng chứng và biện pháp giảm thiểu.
- Giám sát, kiểm thử và ứng phó khi một component trong sản phẩm bị xác nhận có thể khai thác.

## 1. Vulnerable component là gì?

**Vulnerable component** là một thành phần phần mềm có lỗi bảo mật đã được xác định hoặc có bằng chứng đáng tin cậy về khả năng bị khai thác. Thành phần có thể là thư viện, package, framework, runtime, plugin, module native, hệ điều hành, base image, agent, firmware hoặc sản phẩm bên thứ ba được tích hợp vào hệ thống.

Một ứng dụng hiện đại thường được ghép từ nhiều lớp thành phần. Mã nguồn do đội phát triển viết chỉ là một phần nhỏ; phần còn lại đến từ package manager, framework, compiler, runtime, container base image, plugin và dịch vụ vendor. Một lỗ hổng trong một dependency gián tiếp vẫn có thể ảnh hưởng ứng dụng dù nhóm phát triển không gọi trực tiếp API của dependency đó.

Vulnerable component là một phần của **supply chain attack surface** vì nó có thể tạo đường khai thác vào ứng dụng, build pipeline hoặc runtime. Quản lý rủi ro cần biết thành phần nào đang tồn tại, ở đâu, được dùng như thế nào, có phiên bản nào và có đường nâng cấp hoặc giảm thiểu nào.

### 1.1. Vulnerable khác với malicious

- **Vulnerable component:** thành phần có lỗi bảo mật, có thể do coding flaw, cấu hình mặc định yếu hoặc thiết kế không an toàn.
- **Malicious component:** thành phần được tạo hoặc sửa với ý đồ gây hại, chẳng hạn đánh cắp dữ liệu hoặc cài backdoor.
- **Compromised component:** thành phần hoặc nguồn phân phối bị chiếm quyền, có thể phát hành artifact không còn đáng tin.
- **Unsupported component:** thành phần đã hết vòng đời hỗ trợ, không còn nhận bản vá bảo mật đáng tin cậy.

Một component có thể thuộc nhiều nhóm cùng lúc. Ví dụ package hợp pháp có CVE có thể bị chiếm quyền phát hành phiên bản mới chứa mã độc. Quy trình vulnerability management và quy trình phát hiện compromise cần liên kết nhưng không đồng nhất.

### 1.2. Vì sao dependency gián tiếp quan trọng?

Ứng dụng có thể khai báo một package trực tiếp, nhưng package đó kéo theo hàng chục dependency khác. Lỗ hổng trong một dependency sâu vẫn có thể được kích hoạt qua API của package cha hoặc qua code path khác. Không thể chỉ rà soát danh sách dependency mà developer nhớ đã thêm.

### 1.3. Lỗ hổng không đồng nghĩa với khả năng khai thác

Một advisory có thể áp dụng cho phiên bản đang dùng nhưng điều kiện khai thác không xuất hiện trong deployment cụ thể. Ngược lại, một lỗ hổng có điểm severity trung bình vẫn có thể có tác động cao nếu component public-facing, chạy với quyền lớn hoặc xử lý dữ liệu nhạy cảm. Cần đánh giá cả mức độ lỗi và bối cảnh sử dụng.

## 2. Component lifecycle và trust boundary

Một component đi qua nhiều bước trước khi xuất hiện trong production:

~~~text
Developer / Architect
        |
        v
Dependency selection
        |
        v
Package registry / Vendor
        |
        v
Lockfile + Build pipeline
        |
        v
Build artifact / Container image
        |
        v
Deploy / Runtime
        |
        v
Monitoring + Vulnerability response
        |
        v
Upgrade / Replace / Remove
~~~

### 2.1. Trust boundary cần xác định

- Developer và source repository.
- Package manager, lockfile và dependency resolver.
- Public/private package registry và upstream mirror.
- Vendor advisory, release artifact và signing key.
- Build runner, cache và artifact registry.
- Container image, OS package và runtime.
- Deployment pipeline và production environment.
- Runtime process, plugin loader và dynamic module.
- Scanner, SBOM repository và vulnerability database.
- Security team, service owner và exception approver.

### 2.2. Câu hỏi threat modeling

- Component đến từ nguồn nào và ai kiểm soát nguồn đó?
- Phiên bản nào được resolve thực tế trong build?
- Component được đóng gói trong artifact hoặc image nào?
- Component có được load hoặc gọi trong production không?
- Input không tin cậy có thể tới code dễ tổn thương không?
- Tiến trình chạy component có quyền gì?
- Service có public exposure hoặc kết nối tới dữ liệu quan trọng không?
- Có bản vá, phiên bản thay thế hoặc mitigation được vendor xác nhận không?
- Nếu không thể vá ngay, đường khai thác có thể bị hạn chế ở lớp nào?
- Ai sở hữu quyết định và thời hạn xử lý?

### 2.3. Tài sản cần bảo vệ

- Source code và dependency graph.
- Build/release artifact và container image.
- Runtime process, host và workload identity.
- Dữ liệu, credential và service kết nối.
- Package registry, mirror và signing infrastructure.
- SBOM, scan finding, VEX và exception record.
- Availability và integrity của production service.

## 3. Inventory component trong toàn bộ sản phẩm

Vulnerability management chỉ hiệu quả khi inventory phản ánh thành phần thực sự được build và triển khai.

### 3.1. Các nhóm component

| Nhóm | Ví dụ | Nơi thường xuất hiện |
|---|---|---|
| Application library | HTTP client, parser, crypto library | Dependency manifest, package tree |
| Framework | Web framework, ORM, UI framework | Application package |
| Runtime | JVM, Node.js, Python, .NET runtime | Host, container hoặc platform |
| OS package | OpenSSL, libc, curl, package hệ thống | Base image, VM, node |
| Native library | C/C++ library, codec, image parser | Binary hoặc shared library |
| Plugin/extension | IDE, CMS, database, browser plugin | Plugin directory hoặc service |
| Build tool | Compiler, bundler, test runner | CI runner và build image |
| Agent | Monitoring, endpoint, backup agent | Host và container |
| Firmware | Device firmware, appliance component | Thiết bị và embedded platform |
| Vendor software | Database, gateway, appliance | Managed service hoặc self-hosted |

### 3.2. Dependency trực tiếp và gián tiếp

Dependency trực tiếp được khai báo bởi dự án. Dependency gián tiếp được kéo vào bởi dependency khác. Một dependency có thể được dùng ở build time, test time hoặc runtime; phân loại này ảnh hưởng mức độ ưu tiên nhưng không tự động làm một nhóm an toàn.

Ghi lại dependency path để xác định package nào đưa component vào graph. Nếu nhiều phiên bản của cùng package cùng tồn tại, cần xác định phiên bản nào được resolve và load.

### 3.3. Thành phần không có trong manifest

Một số component không xuất hiện trong lockfile ứng dụng:

- OS package trong base image.
- Native library được binary link tĩnh.
- Dependency được vendored hoặc copy trực tiếp vào repository.
- Plugin được cài thủ công.
- Runtime hoặc agent do platform cung cấp.
- Component trong sidecar, init container hoặc build tool image.
- Firmware và appliance software do vendor quản lý.

Inventory cần kết hợp manifest, image scan, binary analysis, host inventory và thông tin vendor.

### 3.4. Component owner và consumer

Mỗi component quan trọng cần có owner chịu trách nhiệm theo dõi advisory, nâng cấp và exception. Ghi service, image, environment và consumer sử dụng component. Một package phổ biến có thể xuất hiện trong nhiều sản phẩm; remediation cần biết tất cả vị trí bị ảnh hưởng.

## 4. Dependency graph và đường ảnh hưởng

Dependency graph cho thấy quan hệ giữa ứng dụng và component. Nó giúp xác định một finding nằm ở đâu trong chuỗi phụ thuộc.

### 4.1. Ví dụ dependency graph

~~~text
Web application
    |
    +--> Framework A
    |       |
    |       +--> HTTP library
    |       +--> JSON parser
    |
    +--> Reporting module
    |       |
    |       +--> Archive library
    |       +--> XML parser
    |
    +--> Native image module
            |
            +--> Image codec
~~~

Nếu XML parser có lỗ hổng, các service dùng Framework A hoặc Reporting module có thể bị ảnh hưởng dù không khai báo XML parser trực tiếp.

### 4.2. Dependency path

Với mỗi finding, ghi:

- Component bị ảnh hưởng và phiên bản.
- Dependency trực tiếp kéo component vào.
- Service/repository và artifact chứa component.
- Runtime hoặc build stage sử dụng component.
- Consumer và data flow liên quan.
- Phiên bản đã vá hoặc giải pháp thay thế.

### 4.3. Multiple version

Một graph có thể chứa nhiều version của cùng package. Không được kết luận đã khắc phục chỉ vì một dependency manifest được nâng cấp. Kiểm tra lockfile, resolved tree, bundle, image và runtime artifact.

### 4.4. Reachability khác presence

SBOM hoặc scanner phát hiện component có trong artifact. Reachability analysis đánh giá code dễ tổn thương có thể được gọi qua đường thực thi hay không. Presence là bằng chứng component tồn tại; reachability là bằng chứng bổ sung về khả năng đi tới code path. Không có kết quả reachability không chứng minh component an toàn, vì phân tích có thể thiếu call path, reflection, dynamic loading hoặc runtime behavior.

## 5. Vulnerability identifier và advisory

Thông tin lỗ hổng thường đến từ nhiều nguồn và có thể thay đổi khi nghiên cứu mới xuất hiện.

### 5.1. CVE

CVE là định danh dùng để tham chiếu một lỗ hổng đã được công bố. CVE giúp liên kết advisory, scanner và báo cáo, nhưng bản thân mã CVE không mô tả đầy đủ mức độ ảnh hưởng trong hệ thống cụ thể.

### 5.2. CVSS

CVSS cung cấp cách đánh giá severity dựa trên các đặc tính của lỗ hổng. Cần xem vector và phiên bản CVSS, không chỉ nhìn con số. CVSS không trực tiếp đo toàn bộ exposure, business impact hoặc khả năng khai thác trong deployment của tổ chức.

### 5.3. EPSS

EPSS ước tính xác suất một CVE bị khai thác trong thực tế trong khoảng thời gian dự báo của mô hình. Đây là tín hiệu xác suất, không phải kết luận rằng hệ thống của tổ chức đã bị khai thác hoặc chắc chắn sẽ bị khai thác.

### 5.4. KEV

Known Exploited Vulnerabilities catalog của CISA liệt kê các lỗ hổng có bằng chứng bị khai thác ngoài thực tế. Finding có trong KEV thường cần được ưu tiên khẩn trương, đặc biệt khi component nằm trên đường truy cập có thể khai thác.

### 5.5. Vendor advisory

Advisory của vendor có thể xác định phiên bản bị ảnh hưởng, phiên bản đã vá, workaround, điều kiện cấu hình và giới hạn hỗ trợ. Với sản phẩm thương mại hoặc bản phân phối có backport, advisory của vendor thường cần được đối chiếu thay vì chỉ so sánh version upstream.

### 5.6. Xác minh nguồn

Dùng nhiều nguồn có thẩm quyền: vendor advisory, CVE record, package maintainer, distribution security tracker và nguồn threat intelligence đáng tin. Ghi thời điểm kiểm tra vì dữ liệu severity, affected version và exploit status có thể được cập nhật.

## 6. Đánh giá mức độ rủi ro thực tế

Không nên xử lý mọi finding theo thứ tự điểm CVSS giảm dần. Ưu tiên cần kết hợp severity, exploitability, exposure và impact.

### 6.1. Các yếu tố đánh giá

- **Severity:** mức độ nghiêm trọng kỹ thuật và điều kiện khai thác.
- **Exploit evidence:** đã có exploit công khai, exploit hoạt động hoặc KEV hay chưa.
- **Exposure:** component có nằm trên endpoint public, network path hoặc boundary nhạy cảm không.
- **Reachability:** input không tin cậy có thể tới code path bị lỗi không.
- **Privilege:** process chạy với quyền thấp hay quyền quản trị.
- **Data sensitivity:** component xử lý PII, credential, payment hoặc dữ liệu quan trọng không.
- **Business criticality:** service có vai trò trọng yếu hoặc yêu cầu availability cao không.
- **Mitigation:** có cấu hình hoặc control giảm khả năng khai thác đã được xác minh không.
- **Fix availability:** có bản vá tương thích và được hỗ trợ không.
- **Deployment footprint:** component xuất hiện trong bao nhiêu service, image và môi trường.

### 6.2. Ví dụ so sánh ưu tiên

| Finding | Bối cảnh | Hướng ưu tiên |
|---|---|---|
| CVE severity cao trong parser public-facing | Input từ Internet tới parser, exploit đã biết | Xử lý khẩn, hạn chế exposure và vá |
| CVE severity cao trong test-only tool | Không có mặt trong production artifact | Xử lý theo build/CI risk và xác minh scope |
| CVE severity trung bình trong auth gateway | Component reachable, quyền cao, xử lý token | Có thể ưu tiên cao theo impact |
| CVE chưa có exploit evidence trong package không reachable | Exposure thấp và có mitigation | Lập kế hoạch theo policy, tiếp tục theo dõi |

Đây là ví dụ định hướng. Quyết định cuối cùng cần theo risk appetite, SLA và yêu cầu pháp lý của tổ chức.

### 6.3. Không dùng reachability làm lý do bỏ qua

Static analysis có thể không nhận diện dynamic dispatch, reflection, plugin loading, native call hoặc đường thực thi hiếm. Nếu finding nghiêm trọng và evidence reachability chưa đầy đủ, giữ rủi ro mở và xác minh bổ sung thay vì tự động đóng.

## 7. Software Composition Analysis (SCA)

SCA là nhóm kỹ thuật và công cụ phân tích thành phần phần mềm, dependency và lỗ hổng đã biết.

### 7.1. Khả năng thường gặp

- Đọc manifest và lockfile.
- Xây dependency graph.
- Nhận diện package và version.
- Đối chiếu advisory/CVE database.
- Phát hiện license và component policy issue.
- Tạo hoặc tiêu thụ SBOM.
- Theo dõi component qua nhiều repository/image.
- Đánh giá dependency path và đôi khi hỗ trợ reachability.

### 7.2. Điểm mạnh

SCA có thể quét quy mô lớn, phát hiện dependency gián tiếp và hỗ trợ continuous monitoring. Nó tạo inventory lặp lại được thay cho việc kiểm tra thủ công.

### 7.3. Giới hạn

- Không phải mọi package đều được nhận diện chính xác.
- Version có thể bị vendor backport nhưng scanner không hiểu.
- Binary hoặc vendored component có thể thiếu metadata.
- Finding có thể false positive hoặc thiếu affected range.
- Reachability có thể chưa được hỗ trợ hoặc chưa đầy đủ.
- Scanner không chứng minh hệ thống đã bị khai thác.
- Kết quả phụ thuộc database và thời điểm scan.

### 7.4. Tích hợp vào pipeline

Chạy SCA trên pull request, default branch, release artifact và container image. Với production, cần continuous monitoring vì một CVE mới có thể được công bố sau khi image đã phát hành.

## 8. SBOM và component visibility

SBOM là inventory có cấu trúc về các component trong phần mềm hoặc artifact.

### 8.1. Thông tin cần có

- Component name và version.
- Supplier/publisher.
- Package URL hoặc định danh tương đương.
- Dependency relationship.
- License khi phù hợp.
- Hash/checksum hoặc artifact reference.
- SBOM format và version.
- Metadata về creator, timestamp và artifact scope.

### 8.2. CycloneDX và SPDX

CycloneDX và SPDX là các định dạng SBOM phổ biến. Chọn định dạng phù hợp với toolchain và consumer. Điều quan trọng là SBOM phải gắn với artifact cụ thể và được cập nhật khi artifact thay đổi.

### 8.3. SBOM không phải chứng nhận an toàn

SBOM cho biết thành phần được nhận diện trong phạm vi scan. Nó không tự chứng minh component không có lỗ hổng, không bị tamper hoặc không được load tại runtime. Cần kết hợp advisory matching, provenance, signature, runtime inventory và policy.

### 8.4. SBOM lifecycle

- Tạo SBOM trong build/release.
- Gắn với image digest hoặc artifact hash.
- Lưu ở nơi có version và access control.
- Cập nhật khi rebuild hoặc thay dependency.
- Dùng để tìm tất cả consumer khi có advisory mới.
- Bảo vệ SBOM khỏi sửa đổi và giữ nguồn gốc.

## 9. VEX và trạng thái ảnh hưởng

Vulnerability Exploitability eXchange (VEX) là cách truyền đạt trạng thái một vulnerability đối với sản phẩm cụ thể, chẳng hạn bị ảnh hưởng, không bị ảnh hưởng hoặc đang điều tra theo định dạng/hệ sinh thái hỗ trợ.

### 9.1. Vì sao cần VEX?

Một scanner có thể báo CVE trong dependency tree nhưng component không nằm trong artifact cuối hoặc code path liên quan không được dùng. VEX giúp nhà cung cấp hoặc đội sản phẩm ghi lại kết luận có căn cứ thay vì lặp đi lặp lại việc triage cùng finding.

### 9.2. Trạng thái cần phân biệt

Tùy chuẩn và tool, trạng thái có thể biểu thị:

- Affected: sản phẩm bị ảnh hưởng.
- Not affected: có bằng chứng sản phẩm không bị ảnh hưởng trong điều kiện xác định.
- Fixed: đã có phiên bản hoặc artifact đã sửa.
- Under investigation: chưa đủ thông tin để kết luận.

### 9.3. Bằng chứng cho kết luận không bị ảnh hưởng

Có thể gồm component không có trong artifact, code path không được gọi theo kiến trúc đã xác minh, cấu hình dễ tổn thương bị vô hiệu hóa hoặc vendor xác nhận affected range khác. Ghi rõ phạm vi, phiên bản, điều kiện và thời điểm. Không dùng VEX để che giấu finding hoặc thay thế remediation khi evidence yếu.

### 9.4. Revalidation

Khi component version, build option, feature flag hoặc deployment thay đổi, kết luận VEX có thể không còn đúng. Tái đánh giá trạng thái khi artifact hoặc điều kiện khai thác thay đổi.

## 10. Xác định component dễ tổn thương trong artifact

Manifest không phải lúc nào cũng phản ánh nội dung cuối cùng được triển khai.

### 10.1. Scan theo nhiều lớp

- Source dependency manifest và lockfile.
- Build dependency và plugin.
- Final binary và bundled asset.
- Container image và từng layer có liên quan.
- OS package trong image/host.
- Runtime và application server.
- Sidecar, init container và agent.
- Firmware/appliance inventory khi có hỗ trợ.

### 10.2. Artifact identity

Gắn finding với digest hoặc hash của artifact. Nếu cùng tag được dùng cho nhiều digest, không được gộp kết quả thành một trạng thái duy nhất. Ghi build ID, commit, registry và deployment consumer.

### 10.3. Runtime inventory

Đối chiếu artifact đã scan với image hoặc package thực tế đang chạy. Một image mới có thể đã được build nhưng workload vẫn chạy digest cũ. Ngược lại, node hoặc vendor platform có thể được cập nhật ngoài release pipeline của ứng dụng.

### 10.4. Dynamic loading

Plugin, module, script và package được tải lúc runtime có thể không xuất hiện trong SBOM build ban đầu. Kiểm kê nguồn dynamic loading, quyền cài đặt plugin và runtime package path.

## 11. Vulnerability trong container và OS package

Container image thường chứa nhiều package hơn application dependency.

### 11.1. Base image

Một base image có thể chứa shell, libc, TLS library, package manager, CA store và tiện ích hệ thống. Lỗ hổng ở các thành phần này vẫn ảnh hưởng image cuối dù ứng dụng không khai báo chúng.

### 11.2. Layer và package bị loại bỏ

Package được cài trong layer trước rồi xóa ở layer sau có thể vẫn tồn tại trong image history/layer. Scanner có thể phát hiện component không còn ở filesystem cuối tùy cách phân tích. Cần phân biệt component hiện diện trong final filesystem với artifact layer và cache còn được lưu.

### 11.3. Distribution backport

Một số Linux distribution backport bản vá vào package version có số upstream thấp hơn. So sánh version đơn giản có thể tạo false positive. Kiểm tra package release, vendor advisory và changelog của distribution.

### 11.4. Rebuild và redeploy

Sau khi base image được vá, cần rebuild application image, scan lại, ký artifact mới và redeploy. Việc node host đã được vá không tự động sửa package nằm trong container image.

## 12. Đánh giá exploitability và attack path

Một vulnerable component trở thành rủi ro thực tế khi attacker có đường đưa input tới phần code dễ tổn thương và tác động đạt được có ý nghĩa.

### 12.1. Các bước phân tích

1. Xác nhận component và affected version.
2. Xác định vulnerability class và điều kiện khai thác.
3. Xác định input source: HTTP, file upload, message, RPC, local user hoặc network.
4. Xác định code path sử dụng component.
5. Xác minh component có được load trong môi trường đang xét không.
6. Xác định privilege và resource mà process có thể truy cập.
7. Kiểm tra network exposure và segmentation.
8. Xác định mitigation hiện có.
9. Đánh giá tác động confidentiality, integrity và availability.

### 12.2. Ví dụ attack path

~~~text
Untrusted file upload
        |
        v
Public API endpoint
        |
        v
Application parser wrapper
        |
        v
Vulnerable archive/image library
        |
        v
File write / process crash / code execution
        |
        v
Application identity and accessible data
~~~

Đây là mô hình phân tích, không phải hướng dẫn khai thác. Nó giúp xác định nơi cần kiểm tra input validation, sandbox, privilege và patch.

### 12.3. Reachability evidence

Bằng chứng có thể gồm call graph, static analysis, dynamic trace, test coverage, configuration, feature usage và kiến trúc data flow. Không nên coi một lần chạy test không đi tới component là bằng chứng tuyệt đối rằng production không thể gọi component.

### 12.4. Blast radius

Đánh giá component chạy trong process nào, có quyền file/network/secret gì, có chia sẻ host hoặc identity không và có thể ảnh hưởng bao nhiêu tenant. Một lỗi remote code execution trong worker cô lập có thể có blast radius khác với lỗi tương tự trong control plane.

## 13. Ưu tiên remediation

Tổ chức cần quy tắc ưu tiên nhất quán để finding nghiêm trọng không bị chìm trong số lượng cảnh báo lớn.

### 13.1. Nhóm ưu tiên

| Ưu tiên | Tín hiệu điển hình | Hành động |
|---|---|---|
| Khẩn cấp | KEV/exploit đang hoạt động, component public-facing hoặc có quyền cao | Hạn chế exposure, vá hoặc thay thế ngay theo incident/change process |
| Cao | Severity cao, reachable, xử lý input không tin cậy hoặc dữ liệu nhạy cảm | Lập remediation ngắn hạn, owner và deadline rõ |
| Trung bình | Có lỗ hổng nhưng reachability/exposure hạn chế, có mitigation | Lên lịch cập nhật và xác minh mitigation |
| Theo dõi | Chưa có affected condition rõ hoặc component không còn trong artifact | Thu thập evidence, cập nhật inventory và recheck |

Các mức trên là mô hình tham khảo. SLA thực tế cần theo policy tổ chức và yêu cầu pháp lý.

### 13.2. Không chỉ xếp theo CVSS

Kết hợp CVSS với KEV, EPSS, exploit availability, exposure, reachability, privilege, data sensitivity và business criticality. Điểm số giúp so sánh nhưng không thay thế phân tích attack path.

### 13.3. Risk owner

Mỗi finding cần owner có quyền điều phối service hoặc dependency. Security team có thể tư vấn và theo dõi nhưng không thể tự nâng cấp mọi ứng dụng thay cho service owner.

### 13.4. Remediation deadline

Đặt deadline theo mức rủi ro và khả năng khai thác. Nếu không thể đáp ứng, yêu cầu exception trước khi quá hạn, có biện pháp giảm thiểu và ngày review tiếp theo.

## 14. Patch, upgrade, backport hoặc remove

Cách sửa phụ thuộc component, hệ sinh thái và mức độ tương thích.

### 14.1. Upgrade lên phiên bản đã vá

Ưu tiên phiên bản được vendor/maintainer xác nhận đã sửa. Kiểm tra release note, breaking change, minimum runtime và dependency compatibility. Không chỉ nâng package trực tiếp mà bỏ qua constraint của dependency cha.

### 14.2. Backport patch

Nếu không thể nâng phiên bản lớn, vendor có thể backport security fix vào nhánh được hỗ trợ. Xác minh advisory và package release cụ thể. Không tự suy luận một version cũ đã an toàn chỉ vì vendor nói đã backport chung chung.

### 14.3. Replace hoặc remove

Nếu component không còn được duy trì, không có bản vá hoặc không cần thiết, thay thế hoặc loại bỏ. Kiểm tra consumer và chức năng phụ thuộc trước khi xóa để tránh làm hỏng runtime.

### 14.4. Temporary mitigation

Khi chưa thể vá, có thể giảm exposure bằng cách tắt feature, giới hạn endpoint, vô hiệu hóa parser/plugin, lọc input, cô lập process hoặc chặn network path. Mitigation phải được kiểm thử và có owner; không coi WAF hoặc input filter là thay thế hoàn chỉnh cho bản vá nếu lỗi nằm sâu trong parser/runtime.

### 14.5. Rebuild và redeploy

Sửa manifest không đồng nghĩa production đã được sửa. Cần tạo artifact mới, scan lại, gắn SBOM/provenance, ký và deploy digest mới. Xác minh workload cũ đã được thay thế và không còn instance bị ảnh hưởng.

## 15. Quản lý version, lockfile và dependency update

Dependency management cần cân bằng reproducibility, security update và compatibility.

### 15.1. Lockfile

Lockfile ghi phiên bản đã resolve và thường chứa dependency graph. Commit lockfile khi hệ sinh thái yêu cầu để build nhất quán. Sau khi nâng cấp, review diff để nhận biết dependency gián tiếp thay đổi.

### 15.2. Version range

Version range rộng có thể tự resolve phiên bản mới với behavior khác. Pin chính xác giúp reproducibility nhưng nếu không có quy trình update sẽ giữ lỗ hổng lâu hơn. Cần automated update và review định kỳ.

### 15.3. Automated dependency update

Bot update có thể tạo pull request khi có release mới hoặc advisory. Cần kiểm tra source, changelog, lockfile diff, test và policy; không tự merge mọi update chỉ dựa vào version mới nhất.

### 15.4. Dependency override/resolution

Override hoặc force resolution có thể xử lý dependency gián tiếp nhưng có nguy cơ phá compatibility. Ghi rõ lý do, phạm vi package, test tương thích và ngày loại bỏ override khi dependency cha đã cập nhật.

### 15.5. Không dùng version giả để che scanner

Không sửa metadata hoặc package version chỉ để scanner ngừng báo finding. Dùng vendor advisory, VEX hoặc evidence backport đúng cách; giữ nguyên thông tin provenance để điều tra.

## 16. Vulnerability management trong CI/CD

Finding cần được phát hiện sớm và tiếp tục theo dõi sau release.

### 16.1. Điểm kiểm tra

- Pull request: dependency diff và SCA.
- Main branch: dependency graph và policy.
- Build: SBOM, image scan và provenance.
- Registry: scan lại artifact đã lưu.
- Deployment: xác minh digest và policy.
- Runtime: theo dõi component đang chạy và advisory mới.
- Scheduled review: tìm finding mới trong artifact cũ.

### 16.2. Policy gate

Có thể chặn build/release khi:

- Component có KEV hoặc exploit đang hoạt động theo policy.
- Vulnerability vượt ngưỡng và component reachable.
- Dependency không rõ nguồn hoặc không có version identity.
- Image thiếu SBOM/provenance cần thiết.
- Component đã EOL nhưng không có exception.
- Finding quá hạn remediation.

Policy nên phân biệt severity, exposure, artifact type và môi trường. Một gate quá rộng có thể tạo nhiều false positive và khiến đội phát triển tìm cách bypass.

### 16.3. Exception workflow

Exception cần:

- Finding/CVE và component/version cụ thể.
- Service, artifact và environment bị ảnh hưởng.
- Lý do chưa thể sửa.
- Risk owner và approver.
- Evidence về reachability/exposure.
- Compensating controls.
- Expiry và review date.
- Kế hoạch remediation.
- Trigger để đóng exception sớm khi có bản vá hoặc exploit mới.

### 16.4. Không để exception trở thành trạng thái vĩnh viễn

Tự động nhắc trước expiry, escalate khi quá hạn và đóng khi artifact đã được thay thế. Exception cho một digest không nên áp dụng tự động cho mọi version hoặc mọi service khác.

## 17. Monitoring và continuous exposure management

Vulnerability database thay đổi sau release. Component không đổi nhưng risk có thể tăng khi exploit được công bố hoặc service trở nên public.

### 17.1. Sự kiện cần theo dõi

- CVE/advisory mới ảnh hưởng component trong inventory.
- CVSS, EPSS hoặc KEV status thay đổi.
- Vendor phát hành bản vá hoặc tuyên bố EOL.
- Image/digest mới được deploy.
- Component mới xuất hiện trong runtime.
- Exception sắp hết hạn hoặc quá hạn.
- Service thay đổi exposure, privilege hoặc data classification.
- Package registry hoặc dependency source thay đổi.

### 17.2. Runtime visibility

Đối chiếu SBOM với image digest đang chạy, host package inventory và workload metadata. Với platform managed, xác định phần nào do vendor chịu trách nhiệm và phần nào tổ chức phải cập nhật.

### 17.3. Alert quality

Gộp finding theo component/version/artifact và owner để tránh tạo hàng nghìn alert trùng. Nhưng không gộp đến mức che mất service public-facing hoặc tenant quan trọng. Alert cần liên kết tới remediation task và bằng chứng.

### 17.4. Exposure drift

Một finding đã được phân loại thấp có thể trở thành ưu tiên cao khi endpoint được public, feature được bật hoặc process được cấp quyền mới. Tái đánh giá khi exposure, runtime configuration hoặc data flow thay đổi.

## 18. Incident response khi component bị khai thác

Khi có bằng chứng component bị khai thác hoặc exploit đang hoạt động trong môi trường tương ứng, chuyển từ routine patching sang incident handling theo policy.

### 18.1. Xác định phạm vi

- Component, affected version và vulnerability.
- Repository, artifact digest, image và deployment.
- Service, environment, region và tenant.
- Runtime process, input path và exposure.
- Thời gian component được triển khai.
- Log, alert và dấu hiệu khai thác.
- Secret, data store và downstream service mà process truy cập.

### 18.2. Các bước ứng phó

1. Xác minh advisory và điều kiện ảnh hưởng.
2. Xác định artifact và workload có component dễ tổn thương.
3. Hạn chế endpoint, feature hoặc network path nếu cần.
4. Bảo toàn log, image digest, SBOM, provenance và evidence.
5. Kiểm tra dấu hiệu exploitation, persistence và data access.
6. Thu hồi/rotate credential nếu process có thể đã bị kiểm soát.
7. Patch, upgrade, backport hoặc thay thế component.
8. Rebuild và ký artifact mới trong pipeline đáng tin.
9. Deploy, xác minh instance cũ đã được loại bỏ.
10. Kiểm tra lại downstream, secret, account và dữ liệu bị ảnh hưởng.
11. Cập nhật inventory, finding và exception.
12. Review nguyên nhân để cải thiện detection và patch process.

### 18.3. Không chỉ vá sau khai thác

Nếu có bằng chứng compromise, nâng cấp component không tự loại bỏ persistence, credential bị đánh cắp hoặc dữ liệu đã bị truy cập. Cần incident response đầy đủ, xác minh môi trường sạch và xử lý hậu quả.

## 19. Kiểm thử vulnerability management có phạm vi

Kiểm thử cần xác định repository, artifact, environment, component và quyền được phép. Dùng fixture hoặc image thử nghiệm có component dễ tổn thương đã biết; không khai thác production hoặc tải payload độc hại ngoài phạm vi.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Inventory | Dependency gián tiếp có advisory | Được phát hiện và liên kết dependency path |
| Container | OS package có CVE trong base image | Image scan nhận diện đúng package/version |
| Artifact | Tag trỏ tới digest khác | Finding gắn đúng digest |
| Advisory | Affected range hoặc vendor backport | Được đối chiếu với nguồn vendor |
| Prioritization | CVE có KEV và component public-facing | Được nâng ưu tiên theo policy |
| Reachability | Component có code path nhận input không tin cậy | Evidence được ghi, không suy luận chỉ từ presence |
| False positive | Component không có trong final artifact | Có bằng chứng để đóng/điều chỉnh finding |
| SBOM | Image rebuild với dependency mới | SBOM mới gắn đúng digest |
| VEX | Kết luận not affected | Có justification, scope và review date |
| Upgrade | Patch version được phát hành | Dependency update và test được thực hiện |
| Backport | Vendor package có security fix | Advisory/package release được xác minh |
| Exception | Finding không thể sửa ngay | Owner, approval, mitigation và expiry tồn tại |
| CI gate | Finding vượt policy | Build/release bị chặn hoặc exception được duyệt |
| Runtime | Workload còn chạy digest cũ | Inventory phát hiện deployment chưa cập nhật |
| Monitoring | CVE mới ảnh hưởng SBOM cũ | Alert tới đúng owner |
| EOL | Dependency hết hỗ trợ | Có replacement plan hoặc exception |
| Incident | Component bị xác nhận khai thác | Có scope, revoke, patch và verification |

### 19.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm hoặc xóa dependency.
- Thay package manager, lockfile hoặc registry.
- Thay base image, runtime hoặc OS distribution.
- Thay compiler, plugin hoặc build tool.
- Thay artifact digest hoặc deployment.
- Có CVE/advisory mới hoặc affected range được cập nhật.
- Component chuyển sang EOL.
- Thay feature, endpoint exposure hoặc runtime privilege.
- Thay SCA, SBOM, VEX hoặc policy gate.
- Exception hết hạn hoặc mitigation bị thay đổi.

Mỗi finding cần gắn component, version, CVE/advisory, dependency path, artifact digest, service owner, risk rationale, remediation và kết quả xác minh lại.

## 20. Ví dụ: lỗ hổng trong thư viện xử lý file

Một API cho phép khách hàng tải file báo cáo lên. Ứng dụng dùng một thư viện archive để đọc nội dung file và trích xuất dữ liệu. Scanner phát hiện thư viện có CVE liên quan tới xử lý header và kích thước dữ liệu.

### 20.1. Phân tích ảnh hưởng

- Xác định package và version trong lockfile.
- Kiểm tra package được kéo trực tiếp hay gián tiếp.
- Xác minh version đó có nằm trong affected range của vendor.
- Tìm image digest và service đang triển khai.
- Xác định upload endpoint có public exposure.
- Kiểm tra file upload có tới code path của thư viện không.
- Xác định process chạy với quyền file/network nào.
- Kiểm tra có giới hạn size, timeout và sandbox không.
- Tìm bản vá hoặc version thay thế được hỗ trợ.

### 20.2. Kế hoạch xử lý

- Hạn chế hoặc tạm tắt đường upload nếu exploit đang hoạt động và chưa thể vá.
- Nâng thư viện lên phiên bản đã vá, hoặc dùng vendor backport đã xác minh.
- Cập nhật lockfile và kiểm tra dependency graph.
- Chạy test cho file hợp lệ, file lớn và trường hợp biên trong môi trường kiểm soát.
- Rebuild image và tạo SBOM mới.
- Scan lại, ký digest và deploy.
- Xác minh workload cũ không còn chạy.
- Theo dõi lỗi xử lý file, request bất thường và dấu hiệu khai thác.

### 20.3. Luồng quyết định

~~~text
Finding from SCA / Advisory
          |
          v
Confirm component + affected version
          |
          v
Locate artifact + deployed service
          |
          v
Assess exposure + reachability + impact
          |
          +---- Exploitable/high risk ----> Mitigate now
          |                                  |
          |                                  v
          |                             Patch/replace
          |
          +---- Limited/uncertain --------> Gather evidence
                                             |
                                             v
                                       Owner + deadline
                                             |
                                             v
                                       Patch or exception
          |
          v
Rebuild + scan + SBOM + verify digest
          |
          v
Deploy + confirm + monitor
~~~

### 20.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Inventory | Dependency graph, version và artifact digest |
| Intelligence | Vendor advisory, CVE, CVSS, EPSS và KEV |
| Exposure | Public endpoint, input path và process privilege |
| Remediation | Upgrade, backport, replace hoặc mitigation |
| Build | Lockfile, SCA, SBOM và provenance |
| Release | Policy gate, signature và digest verification |
| Runtime | Deployment inventory, monitoring và incident response |

## 21. Sai lầm thường gặp

- **Chỉ kiểm tra dependency trực tiếp:** bỏ sót dependency gián tiếp và package trong base image.
- **Chỉ quét source:** không phát hiện đầy đủ OS package, native library hoặc component trong artifact.
- **Xem CVSS là risk score hoàn chỉnh:** bỏ qua exposure, reachability và business impact.
- **Coi EPSS là bằng chứng exploit đã xảy ra:** đây là ước tính xác suất, không phải incident evidence.
- **Bỏ qua KEV:** có thể đánh giá thấp lỗ hổng đã bị khai thác thực tế.
- **Giả định component có trong SBOM là reachable:** presence và reachability là hai câu hỏi khác nhau.
- **Đóng finding chỉ vì scanner không tái hiện:** có thể do coverage hoặc version detection hạn chế.
- **So sánh version upstream với package distribution:** bỏ qua backport và tạo false positive.
- **Sửa manifest nhưng không rebuild/redeploy:** production vẫn chạy artifact cũ.
- **Nâng package trực tiếp mà không xem dependency graph:** có thể còn phiên bản dễ tổn thương khác.
- **Dùng override không có owner:** che giấu incompatibility và làm khó update sau này.
- **Tắt scanner vì quá nhiều cảnh báo:** làm mất visibility thay vì cải thiện triage.
- **Exception không có expiry:** chấp nhận rủi ro trở thành vĩnh viễn.
- **Chỉ vá mà không điều tra compromise:** bỏ sót credential hoặc persistence đã bị đánh cắp.
- **Tin WAF thay thế patch:** mitigation ở biên có thể không bao phủ mọi đường khai thác.
- **Không gắn finding với artifact digest:** khó xác định image nào đã được sửa và image nào còn tồn tại.

## 22. Checklist rà soát Vulnerable component

- [ ] Inventory bao gồm dependency trực tiếp, gián tiếp, vendored, native, OS, runtime, plugin và firmware.
- [ ] Mỗi component có version, source, owner, consumer và artifact reference.
- [ ] Dependency graph và resolved version được lưu từ build thực tế.
- [ ] Container image và final artifact được scan, không chỉ source manifest.
- [ ] SBOM được tạo và gắn với artifact digest.
- [ ] Scanner/advisory database có nguồn và thời điểm cập nhật rõ.
- [ ] CVE, CVSS vector, EPSS, KEV và vendor advisory được đối chiếu.
- [ ] Affected range và backport được xác minh với vendor/distribution.
- [ ] Finding được đánh giá theo exposure, reachability, privilege và data sensitivity.
- [ ] Service owner và risk owner được xác định.
- [ ] Remediation có deadline theo policy và exploit evidence.
- [ ] Upgrade/patch/backport/replace/remove được kiểm thử tương thích.
- [ ] Lockfile và dependency override được review.
- [ ] Temporary mitigation có owner, test và expiry.
- [ ] CI/CD có SCA và policy gate phù hợp.
- [ ] Build/release tạo SBOM, provenance và artifact identity mới sau remediation.
- [ ] Deployment xác minh digest đã vá và loại bỏ instance cũ.
- [ ] VEX hoặc not-affected rationale có evidence, scope và revalidation.
- [ ] Exception có approver, compensating control, expiry và remediation plan.
- [ ] Runtime inventory theo dõi component đang chạy.
- [ ] Có alert khi advisory mới ảnh hưởng artifact đã triển khai.
- [ ] Incident response bao gồm scope, evidence, credential rotation và verification.
- [ ] Finding được đóng bằng bằng chứng artifact/runtime đã sửa, không chỉ bằng PR đã merge.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Vulnerable component là rủi ro xuyên suốt software supply chain: từ dependency trong source, package trong build, thư viện trong container tới runtime và nền tảng vendor. Quản lý hiệu quả cần inventory chính xác, dependency graph, SBOM, advisory intelligence và đánh giá exposure/reachability trong bối cảnh thực tế. CVSS, EPSS và KEV là các tín hiệu bổ sung cho quyết định ưu tiên; không tín hiệu đơn lẻ nào thay thế phân tích attack path. Remediation cần tạo artifact mới, xác minh digest, redeploy và kiểm tra instance cũ đã được thay thế. Với finding chưa thể sửa ngay, exception phải có owner, mitigation và expiry. Khi inventory, patching, monitoring và incident response được nối thành vòng đời liên tục, tổ chức có thể giảm thời gian phơi nhiễm và giới hạn tác động từ component dễ tổn thương.

