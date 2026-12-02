# Rà soát thư viện, plugin và image trong chuỗi cung ứng phần mềm

## Mục tiêu học tập

Sau bài học thuộc chương **Bảo mật** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Mô tả các điểm rủi ro trong chuỗi cung ứng từ source code, package dependency, Backstage plugin, build pipeline đến container image và deployment.
2. Kiểm kê thư viện trực tiếp, thư viện bắc cầu, lockfile và package được cài trong các workspace của Backstage.
3. Đánh giá dependency theo lỗ hổng đã biết, khả năng khai thác, phạm vi sử dụng, license, nguồn phát hành và tình trạng bảo trì.
4. Thẩm định Backstage plugin trước khi cài đặt, bao gồm mã nguồn, maintainer, quyền truy cập, dependency và khả năng xử lý dữ liệu nhạy cảm.
5. Quét container image, Dockerfile, package hệ điều hành, application dependency, secret và cấu hình không an toàn.
6. Tạo Software Bill of Materials (SBOM), xác minh chữ ký image và kiểm tra build provenance.
7. Đưa kết quả rà soát vào CI/CD để ngăn dependency hoặc image không đạt chính sách được phát hành.
8. Dùng Software Catalog, Scaffolder và TechDocs để liên kết bằng chứng bảo mật với owner và quy trình remediation.
9. Xây dựng chính sách ngoại lệ có thời hạn, theo dõi rủi ro còn tồn tại và kiểm tra lại sau khi nâng cấp.
10. Thiết kế quy trình vận hành có thể kiểm toán cho DEVOPS_BACKSTAGE và các service được quản lý qua portal.

## 1. Vì sao phải rà soát chuỗi cung ứng phần mềm?

Một ứng dụng không chỉ gồm mã nguồn do team viết. Nó còn phụ thuộc vào thư viện bên ngoài, plugin, công cụ build, GitHub Actions, image nền, package hệ điều hành, container registry và hệ thống triển khai.

Một thành phần bị xâm phạm hoặc chứa lỗ hổng có thể đi vào production qua một thay đổi tưởng như bình thường:

- Một package mới có tên gần giống thư viện phổ biến được thêm vào package.json.
- Một dependency bắc cầu có CVE nhưng team chỉ rà soát dependency trực tiếp.
- Một Backstage plugin cộng đồng có mã độc hoặc xử lý credential không an toàn.
- Một GitHub Action được tham chiếu bằng tag có thể bị thay nội dung.
- Một base image chứa package hệ điều hành đã lỗi thời.
- Một image được đẩy lên registry mà không xác minh digest, chữ ký hoặc nguồn build.
- Một SBOM được tạo nhưng không được liên kết với image thực sự được deploy.

Rà soát chuỗi cung ứng cần trả lời bốn câu hỏi:

1. **Thành phần nào đang được sử dụng?** Có inventory chính xác và đủ dependency bắc cầu không?
2. **Thành phần đến từ đâu?** Nguồn phát hành, maintainer và build process có đáng tin cậy không?
3. **Thành phần có rủi ro gì?** Có CVE, license conflict, secret, cấu hình yếu hoặc hành vi không phù hợp không?
4. **Bằng chứng có gắn với artifact được chạy không?** SBOM, scan report, digest, signature và provenance có cùng trỏ tới một image cụ thể không?

### 1.1. Phạm vi của ba nhóm thành phần

| Nhóm | Ví dụ | Rủi ro cần rà soát |
| --- | --- | --- |
| Thư viện | npm package, package hệ điều hành, thư viện bắc cầu | CVE, package giả mạo, dependency confusion, license, maintainer và install scripts |
| Backstage plugin | Frontend plugin, backend plugin, backend module, custom plugin | Mã thực thi, quyền truy cập, API endpoint, secret, dependency và tình trạng bảo trì |
| Container image | Base image, runtime image, image ứng dụng | CVE OS/application, cấu hình container, secret, nguồn build, digest và chữ ký |

Các nhóm có quan hệ với nhau. Một plugin có thể thêm thư viện vào dependency graph; các thư viện đó được đóng gói vào backend image; image được ký và phát hành qua registry. Chỉ quét một lớp sẽ để lại điểm mù ở những lớp còn lại.

## 2. Bản đồ chuỗi cung ứng và các điểm kiểm soát

~~~mermaid
flowchart TD
    SRC["Source code<br/>Repository / Catalog metadata"] --> DEP["Dependency graph<br/>Manifest + lockfile"]
    DEP --> PLUG["Backstage plugins<br/>Frontend / Backend / Modules"]
    PLUG --> BUILD["Build pipeline<br/>Actions / runners / tools"]
    BUILD --> SBOM["SBOM + provenance"]
    BUILD --> IMG["Container image"]
    IMG --> SCAN["Image scan + signature verify"]
    SBOM --> SCAN
    SCAN --> REG["Container registry"]
    REG --> DEPLOY["Deployment / admission policy"]
    DEPLOY --> RUN["Runtime workload"]
    CATALOG["Backstage Software Catalog<br/>Owner + evidence links"] -.-> DEP
    CATALOG -.-> PLUG
    CATALOG -.-> IMG
    CATALOG -.-> RUN
~~~

Có thể đặt các kiểm soát ở bốn thời điểm:

| Thời điểm | Kiểm soát | Kết quả mong muốn |
| --- | --- | --- |
| Khi thêm hoặc cập nhật dependency/plugin | Review nguồn, lockfile, vulnerability, license và quyền | Không đưa thành phần không được duyệt vào repository |
| Khi mở Pull Request | Dependency review, SCA, secret scan, IaC/Dockerfile scan | Phát hiện rủi ro trước khi merge |
| Khi build và phát hành | Image scan, SBOM, signature và provenance | Artifact có danh tính, thành phần và nguồn build có thể xác minh |
| Khi deploy và vận hành | Kiểm tra digest, chữ ký, policy, runtime findings và owner | Chỉ chạy artifact đạt chính sách và có thể xử lý khi phát hiện rủi ro |

## 3. Vai trò của Backstage trong chuỗi cung ứng

Backstage cung cấp developer portal, Software Catalog, Software Templates, TechDocs và khả năng tích hợp công cụ. Backstage có thể giúp team tìm thấy:

- Component nào đang dùng thư viện hoặc plugin có rủi ro.
- Ai là owner chịu trách nhiệm xử lý.
- Image digest nào đang được phát hành cho service.
- Báo cáo SBOM, vulnerability scan và provenance nằm ở đâu.
- Quy trình remediation hoặc hướng dẫn nâng cấp nào cần thực hiện.

Backstage không tự thay thế SCA scanner, image scanner, registry, signing system hoặc deployment admission controller. CI/CD và nền tảng triển khai phải thực thi policy. Catalog cung cấp ngữ cảnh và ownership để các kết quả không bị bỏ quên.

### 3.1. Hiểu trust model của Backstage

Đây là điểm quan trọng khi thẩm định plugin: Backstage Threat Model xem builder và plugin là thành phần có mức tin cậy cao. Plugin cài trên cùng host không được Backstage sandbox để giới hạn quyền như một ứng dụng không tin cậy. Plugin có thể truy cập cấu hình, secret và tài nguyên dùng chung mà backend được cấp quyền truy cập.

Vì vậy:

- Coi plugin bên thứ ba như một package mã nguồn cần thẩm định trước khi cài.
- Review mã nguồn, dependency và hành vi runtime trước khi cho phép plugin chạy.
- Đặc biệt thận trọng với backend plugin có quyền gọi API nội bộ, đọc database hoặc sử dụng credential.
- Kiểm tra plugin có ghi log dữ liệu nhạy cảm, gửi dữ liệu tới host ngoài hoặc cho phép truy cập endpoint không cần thiết không.
- Nếu cần ranh giới tin cậy mạnh, cân nhắc tách workload/plugin sang deployment hoặc service riêng với credential và database riêng.

Không xem một plugin là an toàn chỉ vì nó xuất hiện trong Plugin Directory hoặc có nhiều lượt sử dụng.

### 3.2. Phân biệt plugin active với plugin đã được thẩm định

Backstage Plugin Directory có nhắc rõ rằng các plugin cộng đồng chưa được core Backstage team thẩm định đầy đủ. Trạng thái active/inactive là tín hiệu về hoạt động cập nhật package theo quy trình audit của Directory; ví dụ, plugin không có bản cập nhật npm trong thời gian dài có thể bị chuyển sang inactive.

Trạng thái đó không chứng minh:

- Mã nguồn đã được audit bảo mật.
- Plugin không có CVE.
- Maintainer có quy trình release an toàn.
- Backend plugin không truy cập quá mức.
- License phù hợp với tổ chức.
- Plugin tương thích với phiên bản Backstage hiện tại.

Hãy dùng Directory để khám phá lựa chọn, sau đó tự thực hiện quy trình review nội bộ.

## 4. Kiểm kê thư viện và dependency

### 4.1. Đọc đúng dependency graph

Trong Backstage monorepo, dependency có thể được khai báo ở nhiều workspace:

- Root workspace.
- packages/app.
- packages/backend.
- plugins/*.
- Package common hoặc package nội bộ.
- Build/test tooling.

Cần phân biệt:

- **Direct dependency:** package được khai báo trực tiếp trong manifest.
- **Transitive dependency:** package được một dependency khác kéo vào.
- **Development dependency:** package phục vụ build, test, lint hoặc tooling.
- **Production dependency:** package được đóng gói hoặc cần khi ứng dụng chạy.
- **Optional/peer dependency:** package được dùng theo điều kiện hoặc do consumer cung cấp.

Không chỉ rà package.json. Lockfile mới mô tả phiên bản thực tế được phân giải, bao gồm nhiều dependency bắc cầu.

### 4.2. Giữ lockfile và cài đặt tái lập

Với Yarn hiện đại, dùng lockfile được review và cài đặt immutable trong CI:

~~~bash
yarn install --immutable
~~~

Lệnh này giúp CI thất bại nếu quá trình install cần thay đổi lockfile. Không xóa lockfile để giải quyết xung đột dependency mà không review lại toàn bộ graph.

Quy tắc nên áp dụng:

- Commit yarn.lock cùng thay đổi dependency.
- Không cập nhật package bằng cách sửa lockfile thủ công.
- Review thay đổi phiên bản trực tiếp và bắc cầu trong Pull Request.
- Dùng registry nội bộ hoặc registry được tổ chức cho phép nếu có.
- Kiểm soát package manager và phiên bản Node/Yarn.
- Kiểm tra script cài đặt của package trước khi thêm dependency mới.
- Không dùng wildcard hoặc range quá rộng cho package nhạy cảm nếu chính sách yêu cầu phiên bản được kiểm soát.

### 4.3. Audit dependency bằng Yarn

Yarn Modern có lệnh audit:

~~~bash
yarn npm audit --all --recursive
~~~

Có thể đặt ngưỡng hiển thị từ mức high trở lên:

~~~bash
yarn npm audit --all --recursive --severity high
~~~

Ý nghĩa:

- --all kiểm tra tất cả workspace.
- --recursive mở rộng sang dependency bắc cầu.
- --severity high giới hạn báo cáo theo mức độ severity đã chọn.

Yarn audit truy vấn advisory từ registry. Kết quả có thể gồm package có lỗ hổng nhưng không phải mọi advisory đều có thể khai thác trong ứng dụng thực tế. Cần đọc đường dẫn dependency, phiên bản bị ảnh hưởng, phiên bản đã sửa và ngữ cảnh sử dụng.

Nếu dự án đang dùng Yarn Classic 1.x, cú pháp audit khác. Xác định phiên bản package manager bằng yarn --version và dùng tài liệu đúng phiên bản trước khi đưa lệnh vào CI.

### 4.4. Truy vết dependency bắc cầu

Khi scanner báo package bị ảnh hưởng, tìm package cha kéo nó vào:

~~~bash
yarn why PACKAGE_NAME
~~~

Ví dụ cần trả lời:

- Package nào khai báo dependency trực tiếp?
- Có nhiều đường dẫn kéo cùng package vào không?
- Package có nằm trong runtime bundle hay chỉ trong test tooling?
- Có phiên bản an toàn tương thích với dependency cha không?
- Nâng cấp package cha có làm thay đổi nhiều package khác không?

Nếu package chỉ là transitive dependency, ưu tiên nâng cấp package cha hoặc dùng bản upstream đã sửa. Chỉ dùng resolutions/overrides khi hiểu rõ compatibility và có test xác nhận.

### 4.5. Kiểm tra package có hành vi cài đặt

Package JavaScript có thể thực thi script trong quá trình cài đặt hoặc build. Khi review package mới:

- Kiểm tra scripts trong package manifest.
- Kiểm tra package có tải binary hoặc mã thực thi từ host ngoài không.
- Kiểm tra script có đọc environment variable hoặc secret không.
- Kiểm tra dependency được kéo vào có thực sự cần thiết không.
- Xác minh repository và publisher khớp với package mong đợi.
- Kiểm tra package có bị đổi tên, chuyển quyền sở hữu hoặc bị bỏ maintainer không.

Yarn có cơ chế kiểm soát postinstall scripts. Không bật script toàn cục chỉ để một dependency hoạt động mà chưa đánh giá tác động.

## 5. Đánh giá lỗ hổng thư viện

### 5.1. Đọc kết quả vulnerability scanner

Một finding thường có:

| Trường | Câu hỏi |
| --- | --- |
| Package và phiên bản | Chính xác package nào bị ảnh hưởng? |
| CVE/advisory | Lỗ hổng được mô tả ở đâu và có điều kiện khai thác gì? |
| Severity/CVSS | Mức độ kỹ thuật của lỗ hổng là bao nhiêu? |
| Fixed version | Phiên bản nào đã có bản sửa? |
| Dependency path | Package được kéo vào từ dependency nào? |
| Direct/transitive | Team có khai báo trực tiếp package này không? |
| Reachability | Code dễ bị ảnh hưởng có thể được gọi trong ứng dụng không? |
| Runtime exposure | Package có nằm trong production image hoặc runtime process không? |
| Exploit status | Có bằng chứng khai thác thực tế hoặc exploit công khai không? |

Không xếp ưu tiên chỉ bằng CVSS. Một CVE high ở package không được đưa vào production có thể có mức ưu tiên khác một CVE medium trong endpoint công khai xử lý dữ liệu nhạy cảm.

### 5.2. Ma trận ưu tiên xử lý

| Tình huống | Hành động |
| --- | --- |
| Critical/High, có exploit thực tế, service public hoặc dữ liệu nhạy cảm | Ưu tiên xử lý ngay; xem xét chặn release hoặc giảm exposure |
| High, có fixed version và package nằm trong runtime | Lập PR nâng cấp khẩn, kiểm thử regression và phát hành bản vá |
| Medium, package runtime nhưng chưa có exploit hoặc khả năng khai thác thấp | Đưa vào backlog có deadline và theo dõi |
| Finding chỉ ở dev tooling | Xem xét ảnh hưởng tới build pipeline, runner và developer workstation; không tự động bỏ qua |
| Không có fixed version | Tìm workaround, thay package, giảm exposure và lập exception có thời hạn |
| False positive có bằng chứng | Ghi nhận lý do, phiên bản, đường dẫn và người phê duyệt; đặt lịch xem lại |

Một package trong devDependencies vẫn có thể chạy trong CI với quyền truy cập repository và secret. Không coi dev dependency là vô hại.

### 5.3. Dùng reachability và ngữ cảnh khai thác

Khi có dữ liệu, kết hợp:

- CVSS để hiểu mức độ kỹ thuật.
- EPSS hoặc thông tin exploit để ước lượng khả năng bị khai thác.
- Reachability để xác định code bị ảnh hưởng có thể được gọi không.
- Dependency scope để biết package có chạy ở production không.
- Exposure của service và mức nhạy cảm của dữ liệu.
- Fixed version và mức độ thay đổi khi nâng cấp.

Reachability không chứng minh package an toàn nếu scanner không tìm thấy đường gọi. Kết quả âm tính có thể do giới hạn ngôn ngữ, framework, dynamic loading hoặc thiếu thông tin build.

### 5.4. Quy trình nâng cấp dependency

1. Xác định package cha và toàn bộ đường dẫn dependency.
2. Chọn phiên bản upstream đã sửa hoặc phương án thay thế.
3. Tạo branch và cập nhật manifest bằng package manager.
4. Cập nhật lockfile qua Yarn.
5. Chạy typecheck, unit test, integration test và build.
6. Chạy lại SCA để xác nhận finding đã được xử lý.
7. Kiểm tra package mới có phát sinh finding/license conflict khác không.
8. Review diff lockfile và merge theo quy trình bảo vệ branch.
9. Build lại image và scan artifact mới.
10. Theo dõi production sau deploy.

Không chạy lệnh auto-fix trên toàn repository rồi merge mà không đọc diff. Một lần nâng cấp có thể đổi API, behavior, license hoặc dependency graph lớn.

## 6. Đánh giá license và nguồn phát hành

Bảo mật chuỗi cung ứng không chỉ là CVE. Package có thể không phù hợp với chính sách license hoặc nguồn phát hành.

### 6.1. License review

Kiểm tra:

- License của package trực tiếp và bắc cầu.
- Notice/attribution có cần đưa vào distribution không.
- Điều kiện phân phối lại hoặc cung cấp source code.
- Package không có license rõ ràng.
- License có tương thích với chính sách của tổ chức không.
- License của plugin có khác license của Backstage core không.

Không suy ra license từ tên repository hoặc README. Kiểm tra file LICENSE, package metadata và thông tin của phiên bản thực tế được phân phối.

### 6.2. Nguồn phát hành và package identity

Đối với package mới, xác minh:

- Tên package chính xác, tránh typosquatting.
- Publisher/organization đúng với dự án.
- Repository link dẫn tới source code thực.
- Release được phát hành từ repository đáng tin.
- Package version và release tag có khớp không.
- Package có provenance hoặc registry signature khi ecosystem hỗ trợ không.
- Maintainer và quyền publish có hợp lý không.

Nếu registry hỗ trợ signature/provenance, dùng chức năng xác minh của registry hoặc package manager. Không xem provenance là thay thế cho code review hoặc vulnerability scan.

## 7. Thẩm định Backstage plugin trước khi cài

### 7.1. Lập hồ sơ plugin

Trước khi thêm package vào packages/app hoặc packages/backend, lập hồ sơ:

| Nội dung | Cần ghi nhận |
| --- | --- |
| Tên và package | Frontend, backend, common, module |
| Phiên bản | Phiên bản cài và phiên bản mới nhất được hỗ trợ |
| Source repository | URL repository và commit/release tương ứng |
| Maintainer | Tổ chức/cá nhân chịu trách nhiệm |
| Release history | Tần suất release, changelog và tương thích Backstage |
| Dependency | Direct/transitive packages và CVE |
| License | SPDX identifier hoặc trạng thái chưa xác định |
| Backend permissions | Endpoint, authentication policy, permission checks |
| Secrets | Credential plugin đọc và nơi lưu |
| Data access | Catalog, database, external APIs, filesystem hoặc cache |
| Network | Host/endpoint plugin gọi ra ngoài |
| Data handling | Dữ liệu gửi ra ngoài, log và retention |
| Owner nội bộ | Nhóm phê duyệt và chịu trách nhiệm nâng cấp |

### 7.2. Kiểm tra Plugin Directory

Dùng Backstage Plugin Directory để khám phá plugin theo nhóm Security, Catalog, CI/CD, Infrastructure hoặc các lĩnh vực khác.

Sau khi tìm thấy plugin:

1. Mở repository source code.
2. Kiểm tra package.json và dependency graph.
3. Đọc README, security policy và changelog.
4. Kiểm tra release gần nhất và compatibility range.
5. Tìm issue bảo mật, issue chưa xử lý và PR tồn đọng.
6. Xác minh license.
7. Kiểm tra package được publish từ repository nào.
8. Chạy scanner trên dependency của plugin.
9. Đọc code backend và API integration.
10. Ghi quyết định approve/reject cùng lý do.

Plugin Directory phân biệt active và inactive dựa trên hoạt động cập nhật package theo quy trình audit của họ. Active không có nghĩa đã qua security review; inactive không tự động chứng minh plugin có lỗ hổng. Hãy coi đây là một tín hiệu maintenance để điều tra thêm.

### 7.3. Review frontend plugin

Frontend plugin chạy trong browser context của người dùng. Review:

- Plugin có đưa secret vào frontend bundle hoặc local storage không?
- API request có gửi dữ liệu tới host ngoài không?
- Có xử lý URL, HTML, markdown hoặc dữ liệu do user cung cấp không?
- Có render nội dung không được sanitize không?
- Có dùng package dễ bị XSS hoặc prototype pollution không?
- Có yêu cầu quyền truy cập API mà user không cần không?
- Có lưu token hoặc dữ liệu nhạy cảm lâu hơn cần thiết không?

Frontend bundle được tải về browser; không đặt backend API key, private token hoặc dữ liệu bí mật vào code frontend.

### 7.4. Review backend plugin

Backend plugin cần được thẩm định kỹ vì có thể truy cập:

- Backend configuration và secrets.
- Database service.
- Network nội bộ và external APIs.
- Filesystem, cache và các service khác.
- Credential dùng để truy cập SCM, cloud hoặc registry.

Kiểm tra:

- Route có authentication policy phù hợp không?
- Endpoint nào thực sự cần unauthenticated?
- Có dùng permission framework để giới hạn hành động không?
- Request có validate input và giới hạn kích thước không?
- Có SSRF risk khi nhận URL từ Catalog entity hoặc user không?
- Có giới hạn host outbound và timeout không?
- Log có che token và dữ liệu nhạy cảm không?
- Database query có được phân quyền và validate không?

Backstage đã chuyển sang mô hình secure by default cho backend plugin từ các phiên bản mới, nhưng plugin vẫn cần khai báo policy phù hợp. Không giả định mọi route trong plugin đều an toàn chỉ vì framework có authentication mặc định.

### 7.5. Review quyền và dữ liệu

Plugin có thể hiển thị dữ liệu từ GitHub, cloud, CI/CD, vulnerability scanner hoặc secret manager. Hãy xác định:

- Dữ liệu được đọc bằng service token hay user token?
- Service token có quyền rộng hơn người dùng không?
- Backend có lọc kết quả theo identity/ownership không?
- Permission policy được kiểm tra ở API hay chỉ ẩn nút trên frontend?
- Có cache dữ liệu theo user hoặc team không?
- Có nguy cơ trả dữ liệu của team này cho team khác không?

Ẩn một tab hoặc navigation item không phải là authorization. Quyền phải được kiểm tra ở backend/API và hệ thống nguồn khi phù hợp.

### 7.6. Quyết định cài, fork hay từ chối

| Kết quả review | Hướng xử lý |
| --- | --- |
| Mã nguồn rõ, maintainer đáng tin, dependency sạch, quyền tối thiểu | Có thể approve theo quy trình nội bộ |
| Plugin hữu ích nhưng thiếu tính năng permission hoặc có lỗi nhỏ | Fork/patch nội bộ, review và theo dõi upstream |
| Plugin không tương thích Backstage hoặc không còn maintainer | Tìm plugin thay thế hoặc tự xây integration có scope rõ |
| Plugin yêu cầu credential quá rộng hoặc gửi dữ liệu tới host không rõ | Từ chối hoặc yêu cầu sửa thiết kế |
| Không xác định được source, license hoặc publisher | Không đưa vào production cho tới khi làm rõ |

Nếu fork plugin, cần có owner nội bộ, quy trình merge upstream security fixes và lịch cập nhật dependency. Fork không loại bỏ trách nhiệm bảo trì.

## 8. Rà soát container image

Container image là artifact chứa ứng dụng, runtime, package hệ điều hành và cấu hình. Image có thể mang theo lỗ hổng ngay cả khi source code đã sạch.

### 8.1. Chọn base image đáng tin cậy

Ưu tiên:

- Official image hoặc image từ publisher đã xác minh.
- Base image nhỏ, có vòng đời hỗ trợ rõ ràng.
- Image có lịch cập nhật security patch.
- Runtime image chỉ chứa thành phần cần thiết.
- Image phù hợp kiến trúc CPU và môi trường triển khai.

Tránh dùng image không rõ publisher hoặc image đã hết hỗ trợ. Image nhỏ có thể giảm attack surface nhưng không tự động an toàn; vẫn phải scan và cập nhật.

### 8.2. Pin image bằng digest

Tag image có thể thay đổi nội dung. Khi cần tái lập build và audit, pin digest:

~~~dockerfile
# Fragment minh họa cách pin hai base image riêng cho build và runtime.
FROM node:22-bookworm-slim@sha256:APPROVED_BUILD_DIGEST AS build
# Cài dependency, kiểm thử và build ứng dụng tại stage này.

FROM node:22-bookworm-slim@sha256:APPROVED_RUNTIME_DIGEST AS runtime
# Chỉ copy artifact và production dependencies theo cách đóng gói của ứng dụng.
USER node
~~~

Đây là fragment minh họa, không phải Dockerfile hoàn chỉnh. Với Backstage, cần copy đúng backend bundle, production dependencies và các file runtime theo quy trình đóng gói của phiên bản ứng dụng.

Các chuỗi digest trong ví dụ là placeholder, cần thay bằng digest đã xác minh từ registry. Không copy nguyên placeholder vào Dockerfile production.

Pin digest tăng tính tái lập nhưng cũng có thể giữ lại image cũ đã có security patch mới. Kết hợp digest pin với Dependabot hoặc quy trình cập nhật base image có review và scan lại.

### 8.3. Dùng multi-stage build

Tách build stage và runtime stage:

- Build stage chứa compiler, package manager, test tools và dependency cần cho build.
- Runtime stage chỉ chứa artifact và runtime dependency.
- Không copy node_modules dev hoặc toolchain không cần thiết vào production.
- Không để file .npmrc, token hoặc credential trong image layer.
- Dùng .dockerignore để loại .git, cache, local secrets, test output và file không cần thiết.
- Chạy process bằng user không phải root nếu ứng dụng hỗ trợ.
- Giới hạn package cài thêm trong image.
- Dùng exec form cho ENTRYPOINT/CMD khi phù hợp.

### 8.4. Không đưa secret vào Dockerfile hoặc image layer

Không dùng ARG/ENV để truyền credential build nếu giá trị có thể bị lưu vào image metadata hoặc layer.

Dùng secret mount của BuildKit hoặc cơ chế secret injection của build platform. Sau build, kiểm tra image config và layers để chắc chắn không còn token, private key, .npmrc hoặc file cấu hình nhạy cảm.

### 8.5. Rebuild image thường xuyên

Image là snapshot của base image và dependency tại thời điểm build. Khi có security patch, image cũ không tự thay đổi.

Cần:

- Theo dõi base image update.
- Tạo PR cập nhật digest.
- Rebuild image sau khi cập nhật OS package.
- Scan image mới.
- Lưu digest mới trong release metadata.
- Deploy lại theo rollout policy.

Không chỉ scan image lúc tạo lần đầu. Image đang chạy cần được rà soát lại khi vulnerability database hoặc advisory thay đổi.

## 9. Quét thư viện và image bằng Trivy

Trivy hỗ trợ quét filesystem, container image, dependency, misconfiguration, secret, license và tạo SBOM.

### 9.1. Quét repository

~~~bash
trivy fs \
  --scanners vuln,misconfig,secret,license \
  --include-dev-deps \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  .
~~~

Lệnh minh họa quét dependency và các file cấu hình trong repository. --include-dev-deps giúp đưa development dependencies vào kết quả ở các ecosystem được hỗ trợ. Nếu dự án có cấu hình ignore, hãy review file ignore để tránh che finding thật.

### 9.2. Quét container image

~~~bash
trivy image \
  --scanners vuln,secret \
  --image-config-scanners misconfig,secret \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  IMAGE_REF
~~~

Thay IMAGE_REF bằng image name kèm tag hoặc digest. Trong release pipeline, ưu tiên quét image theo digest đã build và push.

### 9.3. Tạo SBOM CycloneDX

~~~bash
trivy image \
  --format cyclonedx \
  --output image.sbom.cdx.json \
  IMAGE_REF
~~~

Trivy có thể tạo SBOM cho container image và hỗ trợ SPDX hoặc CycloneDX tùy định dạng. SBOM là inventory thành phần tại thời điểm build/scan; nó không phải chứng nhận rằng artifact không có lỗ hổng.

Lưu SBOM cùng release metadata hoặc đính kèm vào registry/artifact store theo chính sách tổ chức. Gắn SBOM với digest của image để tránh nhầm giữa hai bản build cùng tag.

### 9.4. Cấu hình ngưỡng fail

Trivy mặc định có thể trả exit code 0 ngay cả khi phát hiện vấn đề. Đặt --exit-code phù hợp để CI thực sự fail khi policy bị vi phạm.

Không nên chặn mọi finding ở mọi mức ngay từ ngày đầu nếu chưa có quy trình xử lý. Có thể bắt đầu bằng HIGH/CRITICAL, sau đó mở rộng policy theo độ trưởng thành của team.

### 9.5. Quản lý ignore có kiểm soát

Nếu cần bỏ qua finding:

- Ghi rõ CVE/advisory và package/image digest bị ảnh hưởng.
- Ghi lý do false positive hoặc lý do chấp nhận rủi ro.
- Ghi owner phê duyệt.
- Ghi biện pháp giảm thiểu.
- Đặt ngày hết hạn.
- Review lại khi scanner database hoặc package version thay đổi.

Không thêm CVE vào ignore file chỉ để CI xanh. Ignore rule quá rộng có thể che lỗ hổng mới.

## 10. SBOM, chữ ký và build provenance

Ba bằng chứng này giải quyết các câu hỏi khác nhau.

| Bằng chứng | Trả lời câu hỏi | Không chứng minh điều gì? |
| --- | --- | --- |
| SBOM | Artifact chứa những package/thành phần nào? | Không chứng minh artifact sạch hoặc an toàn |
| Signature | Artifact có đúng digest và được ký bởi identity được tin cậy không? | Không chứng minh mã không có lỗ hổng |
| Provenance | Artifact được tạo từ source, input và build process nào? | Không tự chứng minh mọi dependency đều an toàn |

### 10.1. Xác minh chữ ký bằng Cosign

Với image ký keyless qua OIDC, xác minh signature bằng identity và issuer mong đợi:

~~~bash
cosign verify \
  IMAGE_REF \
  --certificate-identity EXPECTED_CERTIFICATE_IDENTITY \
  --certificate-oidc-issuer EXPECTED_OIDC_ISSUER
~~~

EXPECTED_CERTIFICATE_IDENTITY và EXPECTED_OIDC_ISSUER phải là giá trị được tổ chức tin cậy, chẳng hạn identity của workflow release đã được kiểm soát. Không dùng wildcard identity chỉ để làm cho lệnh verify thành công.

Cosign kiểm tra chữ ký và digest claim của image. Nếu digest image thay đổi, signature cũ không còn chứng minh image mới là artifact đã được ký.

### 10.2. Xác minh provenance

Build provenance mô tả artifact được tạo từ source, build type, input và builder nào. SLSA v1.2 tổ chức các yêu cầu theo Build Track và Source Track.

Ở mức khái quát:

- Build L1 yêu cầu provenance tồn tại.
- Build L2 yêu cầu hosted build platform tạo và ký provenance, consumer có thể xác minh tính xác thực.
- Build L3 bổ sung các biện pháp hardening để build run không ảnh hưởng lẫn nhau và secret ký provenance được bảo vệ khỏi build step do người dùng kiểm soát.

Chọn mục tiêu SLSA theo khả năng của build platform. Không tuyên bố đạt một level chỉ vì pipeline có file provenance; phải đáp ứng các yêu cầu của level tương ứng.

### 10.3. Kiểm tra artifact theo digest

Không deploy image bằng tag mutable như latest khi cần audit. Release record nên giữ:

- Image repository.
- Immutable digest.
- SBOM reference và digest của SBOM.
- Scan report và thời điểm scan.
- Signature identity/issuer.
- Provenance reference.
- Source commit.
- Build run ID.
- Người hoặc workflow phát hành.

Deployment nên dùng cùng digest đã scan, ký và phê duyệt. Nếu tag được resolve thành digest khác sau kiểm tra, phải chạy lại policy.

## 11. Kiểm soát GitHub Actions và build pipeline

Workflow là một phần của chuỗi cung ứng. Một action bên thứ ba có thể đọc repository và secret được cấp cho job.

### 11.1. Pin GitHub Actions

Ưu tiên workflow dependency lockfile nếu tổ chức áp dụng. Nếu chưa có, pin action vào full-length commit SHA đã xác minh từ repository chính thức.

~~~yaml
steps:
  - name: Checkout source
    uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA

  - name: Set up Node
    uses: actions/setup-node@VERIFIED_FULL_COMMIT_SHA
    with:
      node-version: 22
~~~

VERIFIED_FULL_COMMIT_SHA là placeholder. Hãy thay bằng SHA đầy đủ đã kiểm tra trong repository gốc. Không dùng tag ngắn hoặc nhánh main làm bằng chứng về tính bất biến.

### 11.2. Giới hạn permissions

Chỉ cấp GitHub Actions permissions cần thiết cho từng job. Ví dụ:

~~~yaml
permissions:
  contents: read
~~~

Job phát hành có thể cần thêm quyền ghi package hoặc tạo attestation. Hãy cấp quyền đó riêng cho job cần thiết thay vì dùng quyền write rộng cho toàn workflow.

### 11.3. Tách job test, scan và publish

Một pipeline nên có các giai đoạn:

1. Checkout source và cài dependency theo lockfile.
2. Chạy test, lint và build.
3. Audit dependency và license.
4. Quét secret, Dockerfile và IaC.
5. Build image.
6. Scan image theo digest.
7. Tạo SBOM và provenance.
8. Ký image.
9. Publish artifact.
10. Deploy sau khi policy xác minh thành công.

Job release không nên chạy với pull request từ fork nếu cần secret ký hoặc quyền ghi registry. Tách quyền theo event và environment.

### 11.4. Ví dụ job kiểm tra dependency

~~~yaml
name: supply-chain-review

on:
  pull_request:

permissions:
  contents: read

jobs:
  dependency-review:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA

      - name: Install dependencies
        run: yarn install --immutable

      - name: Audit all workspaces and transitive dependencies
        run: yarn npm audit --all --recursive --severity high

      - name: Scan repository
        run: |
          trivy fs \
            --scanners vuln,misconfig,secret,license \
            --include-dev-deps \
            --severity HIGH,CRITICAL \
            --exit-code 1 \
            .
~~~

Đây là skeleton để minh họa thứ tự kiểm tra. Hãy pin tất cả action theo SHA đã xác minh, cài Trivy từ nguồn tin cậy, cấu hình database/update policy và dùng version của Yarn tương thích với repository.

Có thể bổ sung GitHub Dependency Review Action để kiểm tra dependency được thêm hoặc cập nhật trong Pull Request. Dependency Review cung cấp thông tin về thay đổi dependency, vulnerability và license. Bật branch protection để bắt buộc check này pass trước khi merge.

## 12. Đưa bằng chứng bảo mật vào Software Catalog

Software Catalog là nơi liên kết kết quả bảo mật với service owner. Nó không thay scanner hoặc policy engine.

### 12.1. Gắn owner chính xác

Một Component cần có owner:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  title: Payments API
  annotations:
    github.com/project-slug: acme/payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

Owner giúp xác định team xử lý vulnerability, nâng cấp dependency hoặc thay base image. Không dùng một group chung cho mọi service nếu tổ chức có ownership thực tế theo team.

### 12.2. Liên kết report và artifact

Có thể dùng metadata.links hoặc annotation theo quy ước nội bộ để liên kết:

- Dependency graph.
- SBOM.
- Vulnerability report.
- Container registry.
- Signature verification report.
- Provenance.
- Security exception record.

Ví dụ custom annotations:

~~~yaml
metadata:
  annotations:
    acme.example.com/security-report: https://security.example.internal/reports/payments-api
    acme.example.com/sbom: https://artifacts.example.internal/payments-api/sbom.cdx.json
    acme.example.com/image-digest: sha256:RELEASE_IMAGE_DIGEST
    acme.example.com/provenance: https://artifacts.example.internal/payments-api/provenance.json
~~~

Các annotation acme.example.com là quy ước riêng của tổ chức, không phải annotation chuẩn của Backstage. Hãy định nghĩa schema, owner, format và cách cập nhật trong provider hoặc pipeline. Không đưa token, password hoặc thông tin xác thực vào annotation.

### 12.3. Hiển thị trạng thái có thời điểm

Nếu tích hợp scanner vào entity page, cần thể hiện:

- Severity và số finding theo mức.
- Image digest hoặc commit được scan.
- Thời điểm scan.
- Scanner/database version nếu cần audit.
- Trạng thái pass/fail theo policy.
- Link tới finding chi tiết.
- Owner và trạng thái remediation.

Không hiển thị một số liệu scan cũ như trạng thái hiện tại. Nếu report quá hạn hoặc không còn khớp với digest đang deploy, hãy đánh dấu stale.

### 12.4. Không để Catalog thành nơi lưu dữ liệu bí mật

Catalog entity có thể được nhiều developer truy cập. Chỉ lưu identifier và link đã được kiểm soát. Báo cáo chi tiết có thể nằm ở security platform có authorization riêng.

Nếu backend plugin đọc report từ hệ thống bên ngoài bằng service token, hãy kiểm tra permission ở backend và không vô tình trả dữ liệu rộng hơn quyền của người dùng.

## 13. Dùng Scaffolder để tạo service theo chuẩn an toàn

Software Templates có thể đưa quy tắc chuỗi cung ứng vào ngay từ lúc tạo repository.

Một template chuẩn cho DEVOPS_BACKSTAGE nên tạo:

- catalog-info.yaml có owner, lifecycle và metadata.
- package manifest và lockfile.
- Dockerfile dùng base image đã được phê duyệt.
- CI workflow có dependency audit và secret scan.
- Dependency Review và branch protection guidance.
- Trivy filesystem/image scan.
- SBOM generation và lưu artifact.
- Image digest và provenance metadata.
- CODEOWNERS hoặc review ownership.
- TechDocs hướng dẫn xử lý finding.

### 13.1. Kiểm soát input template

Không cho user tùy ý nhập:

- Image registry không được duyệt.
- Base image từ nguồn không rõ.
- Package registry không được phép.
- URL build script tùy ý.
- Secret trực tiếp trong form.
- Scaffolder action có quyền ghi rộng không cần thiết.

Dùng lựa chọn allowlist và validation trong template hoặc backend action. Scaffolder action là code thực thi trong backend nên cũng cần review như plugin.

### 13.2. Template không thay thế CI enforcement

Một repository được tạo từ template có thể bị sửa Dockerfile hoặc xóa workflow sau đó. Do đó:

- Dùng branch protection và required checks.
- Dùng organization ruleset để bắt buộc workflow bảo mật.
- Kiểm tra image ở registry/admission stage.
- Theo dõi drift giữa template baseline và repository thực tế.
- Cập nhật template và tạo PR nâng cấp cho repository cũ khi policy thay đổi.

## 14. Chính sách chặn release và xử lý ngoại lệ

Một policy cần nói rõ finding nào chặn merge, finding nào chặn image publish và finding nào chặn production deployment.

### 14.1. Ví dụ policy theo giai đoạn

| Kiểm soát | Pull Request | Release image | Production deploy |
| --- | --- | --- | --- |
| Dependency vulnerability | Chặn High/Critical mới được thêm | Audit toàn dependency graph | Không deploy artifact có finding vượt ngưỡng policy |
| License | Chặn license bị denylist | Tạo license report | Giữ evidence và kiểm tra lại khi dependency đổi |
| Plugin | Chỉ cài package trong allowlist | Scan dependency của plugin | Xác minh permission và backend auth |
| Image vulnerability | Scan image ứng viên | Chặn High/Critical theo policy | Re-scan theo digest và advisory mới |
| SBOM | Có thể tạo sớm | Bắt buộc có SBOM gắn digest | Kiểm tra SBOM đúng artifact |
| Signature | Không nhất thiết ở PR | Ký artifact release | Verify signature identity/issuer |
| Provenance | Có thể tạo từ build | Lưu provenance | Verify source/builder theo policy |

### 14.2. Exception phải có giới hạn

Một ngoại lệ nên chứa:

- Finding ID/CVE.
- Package hoặc image digest.
- Service và owner.
- Lý do chưa thể sửa.
- Mức độ rủi ro và điều kiện khai thác.
- Biện pháp giảm thiểu.
- Người phê duyệt.
- Ngày hết hạn.
- Điều kiện đóng ngoại lệ.

Không dùng một ignore rule vô thời hạn cho toàn package hoặc toàn repository. Khi package được nâng cấp hoặc image digest đổi, đánh giá lại exception.

### 14.3. Không nhầm scan pass với an toàn tuyệt đối

Scanner chỉ phát hiện những vấn đề có trong database/rule set và những thành phần nó phân tích được. Một kết quả không có finding không chứng minh:

- Không có zero-day.
- Không có mã độc chưa được nhận diện.
- Không có logic flaw trong ứng dụng.
- Không có lỗ hổng cấu hình runtime.
- Build platform không bị xâm phạm.
- Artifact thực sự được deploy là artifact đã scan.

Cần kết hợp review, test, threat modeling, signature/provenance và runtime controls.

## 15. Vận hành và phản ứng khi phát hiện rủi ro

### 15.1. Theo dõi chỉ số

| Nhóm | Chỉ số |
| --- | --- |
| Dependency | Số finding theo severity, tuổi finding, tỷ lệ package có lockfile |
| Plugin | Plugin được approve, plugin inactive, số dependency có CVE, thời điểm review gần nhất |
| Image | Image digest đang chạy, finding theo severity, base image age |
| SBOM | Tỷ lệ release có SBOM, SBOM có gắn đúng digest |
| Signature | Tỷ lệ image có signature hợp lệ |
| Provenance | Tỷ lệ release có provenance và mức xác minh |
| Remediation | Mean time to remediate, finding quá SLA, exception sắp hết hạn |
| Ownership | Component thiếu owner hoặc thiếu security evidence |

### 15.2. Khi phát hiện CVE mới trong production

1. Xác định package/image digest đang bị ảnh hưởng.
2. Tìm Component và owner trong Catalog.
3. Kiểm tra advisory, exploit status và fixed version.
4. Xác định service có đang chạy code bị ảnh hưởng không.
5. Đánh giá exposure và dữ liệu có thể bị tác động.
6. Chọn upgrade, rebuild, disable feature hoặc mitigation tạm thời.
7. Build image mới và chạy lại scanner.
8. Tạo SBOM/provenance mới và ký artifact.
9. Deploy digest đã được xác minh.
10. Đóng finding và cập nhật evidence trong Catalog.

### 15.3. Khi phát hiện plugin có hành vi bất thường

- Ngừng rollout plugin mới hoặc phiên bản mới.
- Xác định host/backend và credential plugin có thể truy cập.
- Kiểm tra outbound network, log, database và secret access.
- Thu hồi hoặc rotate credential có nguy cơ bị lộ.
- Gỡ hoặc cô lập plugin theo quy trình change.
- Xác định dữ liệu đã được đọc hoặc gửi ra ngoài.
- Review các plugin khác cùng host hoặc dùng chung database.
- Ghi lại phiên bản, package integrity và thời gian sự cố.

Vì plugin có thể chạy với quyền cao trong Backstage host, incident response cần xem xét cả secrets và shared resources mà host có quyền truy cập.

## 16. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| yarn npm audit không thấy dependency bắc cầu | Thiếu flag recursive hoặc chỉ audit workspace hiện tại | Dùng --all --recursive và kiểm tra lockfile |
| CVE xuất hiện ở package không khai báo trực tiếp | Dependency bắc cầu | Dùng yarn why để tìm package cha |
| Audit fail nhưng không có fixed version | Upstream chưa phát hành bản sửa | Mitigate, thay package hoặc exception có hạn |
| Dependency review không hiển thị một package | Dependency graph chưa có snapshot hoặc ecosystem chưa được hỗ trợ | Kiểm tra manifest/lockfile và dependency submission |
| Plugin Directory đánh dấu active nhưng review không đạt | Active chỉ là tín hiệu cập nhật, không phải security approval | Review source, permission, dependency và license |
| Plugin backend cần token admin | Integration thiết kế quyền quá rộng | Tạo service account read-only hoặc thay integration |
| Backend plugin truy cập được dữ liệu team khác | Thiếu permission/authorization ở backend | Thêm permission check và lọc theo identity |
| Trivy không tìm thấy package trong image | Package manager hoặc file format không được phân tích, image multi-stage khác | Kiểm tra SBOM, filesystem và final image |
| Trivy báo nhiều OS CVE | Base image cũ hoặc package OS chưa cập nhật | Cập nhật digest, rebuild và scan lại |
| Image scan pass nhưng runtime vẫn có finding | Image được deploy khác digest hoặc scanner database khác thời điểm | So sánh digest và scan đúng artifact đang chạy |
| SBOM không khớp image | SBOM tạo từ build khác hoặc tag mutable | Gắn SBOM với image digest và rebuild evidence |
| Cosign verify thất bại | Identity/issuer sai, signature thiếu hoặc digest khác | Xác minh signer identity, OIDC issuer và registry artifact |
| Provenance không thể xác minh | Build platform không tạo provenance hoặc policy không tin builder | Kiểm tra builder identity, predicate và verification policy |
| Docker digest pin khiến image không nhận patch | Digest không được cập nhật | Dùng Dependabot hoặc lịch cập nhật base image |
| Workflow dùng action tag mutable | Action reference không bất biến | Pin full-length commit SHA hoặc dùng workflow dependency lockfile |
| CI vẫn xanh dù Trivy có finding | Chưa đặt exit-code khác 0 hoặc scanner bị ignore | Kiểm tra CLI flags, config và ignore policy |
| Finding bị bỏ qua quá lâu | Exception không có expiry hoặc owner | Bắt buộc owner, deadline và review định kỳ |

## 17. Bài tập thực hành cho DEVOPS_BACKSTAGE

Platform team muốn chuẩn hóa chuỗi cung ứng cho Component payments-api. Repository dùng Yarn workspaces, có một Backstage integration plugin nội bộ và build thành container image.

Hãy thực hiện trong môi trường staging:

1. Kiểm kê manifest và lockfile ở root, packages/app, packages/backend và plugin nội bộ.
2. Chạy yarn npm audit --all --recursive và phân loại direct/transitive dependency.
3. Dùng yarn why để truy vết ít nhất một finding.
4. Review license, maintainer, source repository và install scripts của một package mới.
5. Lập hồ sơ plugin nội bộ: permission, endpoint, secret, network và data access.
6. Kiểm tra plugin backend có authentication và authorization phù hợp.
7. Review Dockerfile, base image, multi-stage build, user và secret handling.
8. Pin base image theo digest đã xác minh và tạo quy trình cập nhật digest.
9. Quét repository bằng Trivy filesystem scanner.
10. Build image, scan image theo digest và tạo SBOM CycloneDX.
11. Ký image bằng Cosign và xác minh identity/issuer.
12. Tạo hoặc thu thập build provenance và xác minh builder/source.
13. Cập nhật Catalog entity với owner và link tới SBOM, scan report, image digest và provenance.
14. Tạo Scaffolder template mới có dependency audit, Dockerfile baseline và security workflow.
15. Thiết lập required checks để ngăn merge/release khi policy thất bại.
16. Tạo một exception có expiry cho finding chưa thể sửa và xác định người phê duyệt.
17. Thử thay image tag nhưng giữ metadata cũ; xác minh policy phát hiện digest không khớp.
18. Ghi nhận thời gian remediation và trạng thái evidence trong Catalog.

**Gợi ý đối chiếu:**

- Lockfile là nguồn quan trọng để xác định phiên bản dependency thực tế.
- Audit cần bao gồm workspace và dependency bắc cầu.
- Plugin Backstage cần được review như package mã nguồn có quyền cao.
- Plugin Directory active không có nghĩa đã qua security audit.
- Image nên dùng base image đáng tin cậy, nhỏ và được rebuild định kỳ.
- Digest pin tăng khả năng tái lập nhưng phải có quy trình cập nhật security patch.
- SBOM là inventory, không phải chứng nhận an toàn.
- Signature xác minh artifact/digest và signer identity; provenance mô tả nguồn và build process.
- Backstage Catalog giúp gắn finding với owner; CI/CD và deployment platform phải thực thi policy.

## 18. Checklist production

### Dependency và thư viện

- [ ] Tất cả workspace có manifest và lockfile được quản lý.
- [ ] CI dùng immutable install.
- [ ] Audit bao gồm direct và transitive dependencies.
- [ ] Dependency được truy vết tới package cha khi có finding.
- [ ] Có quy trình cập nhật và kiểm thử package.
- [ ] License được review theo chính sách tổ chức.
- [ ] Package mới có source, publisher và maintainer xác minh được.
- [ ] Install scripts và registry được kiểm soát.
- [ ] GitHub Actions được pin theo SHA đầy đủ hoặc workflow lockfile.
- [ ] Exception có owner, lý do và expiry.

### Backstage plugin

- [ ] Plugin có repository source và release history rõ.
- [ ] Maintainer và tình trạng bảo trì đã được review.
- [ ] Dependency graph đã được scan.
- [ ] License đã được xác minh.
- [ ] Frontend/backend package và module được kiểm kê.
- [ ] Backend endpoint có authentication policy phù hợp.
- [ ] Permission được kiểm tra ở backend/API.
- [ ] Secret được lưu ngoài frontend bundle và log.
- [ ] Outbound network và data access có phạm vi rõ.
- [ ] Plugin có owner nội bộ và kế hoạch nâng cấp.
- [ ] Plugin có rủi ro cao được cô lập khi cần.

### Container image và artifact

- [ ] Base image từ publisher tin cậy và còn được hỗ trợ.
- [ ] Base image được pin bằng digest.
- [ ] Có quy trình tự động hoặc định kỳ cập nhật digest.
- [ ] Dockerfile dùng multi-stage khi phù hợp.
- [ ] Runtime image không chứa toolchain không cần thiết.
- [ ] Container chạy non-root nếu ứng dụng hỗ trợ.
- [ ] Không có secret trong Dockerfile, layer hoặc image config.
- [ ] Image được scan vulnerability, misconfiguration và secret.
- [ ] SBOM được tạo và gắn với image digest.
- [ ] Image được ký và signature được xác minh.
- [ ] Provenance được lưu và xác minh theo policy.
- [ ] Deployment dùng đúng digest đã scan và phê duyệt.

### Backstage governance và vận hành

- [ ] Catalog entity có owner chính xác.
- [ ] Security evidence có link và timestamp.
- [ ] Finding có owner, SLA và trạng thái remediation.
- [ ] Scaffolder template tạo baseline bảo mật.
- [ ] Required checks được bảo vệ bằng branch rules.
- [ ] Exception có thời hạn và review.
- [ ] Có alert cho finding mới và image stale.
- [ ] Có quy trình incident response khi package/plugin bị xâm phạm.
- [ ] Có audit trail cho quyết định approve/reject plugin và dependency.

## 19. Ghi nhớ

- Chuỗi cung ứng phần mềm gồm source, dependency, plugin, build tools, image, registry và deployment.
- Lockfile giúp biết chính xác dependency được phân giải; audit cần bao gồm dependency bắc cầu.
- CVSS không phải tín hiệu ưu tiên duy nhất; cần xem exploitability, reachability và exposure.
- Backstage plugin chạy trong môi trường có quyền cao và không được sandbox như mã không tin cậy.
- Plugin Directory giúp khám phá plugin; trạng thái active không phải security certification.
- Base image cần đáng tin cậy, tối thiểu và được cập nhật.
- Pin digest giúp xác định artifact chính xác nhưng phải có lịch cập nhật patch.
- Trivy có thể quét dependency, image, misconfiguration, secret và license.
- SBOM mô tả thành phần; signature xác minh digest/signer; provenance mô tả nguồn và cách build.
- Catalog gắn finding với owner và bằng chứng; CI/CD và deployment policy thực thi quyết định.
- Scaffolder giúp tạo baseline an toàn, nhưng branch protection và runtime policy mới duy trì chuẩn.
- Mọi exception cần owner, biện pháp giảm thiểu và ngày hết hạn.

## Tài liệu tham khảo

1. [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/) — trust model, trách nhiệm operator, plugin không được sandbox và quản lý dependency.
2. [Backstage — Plugin Directory](https://backstage.io/plugins/) — khám phá plugin và lưu ý các plugin cộng đồng chưa được core team vetting đầy đủ.
3. [Backstage — Plugin Directory Audit](https://backstage.io/docs/next/plugins/plugin-directory-audit/) — quy trình active/inactive theo hoạt động cập nhật package.
4. [Backstage — Permissions Overview](https://backstage.io/docs/permissions/overview/) — tích hợp permission và authorization cho plugin.
5. [Backstage — Backend Plugins](https://backstage.io/docs/plugins/backend-plugin/) — secure-by-default, auth policy và dependency injection trong backend plugin.
6. [Yarn — npm audit](https://yarnpkg.com/cli/npm/audit) — audit workspace, dependency bắc cầu, severity và báo cáo JSON.
7. [Yarn — Security](https://yarnpkg.com/features/security) — audit, postinstall scripts và cơ chế bảo mật của Yarn.
8. [GitHub — Dependency Review](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependency-review) — xem thay đổi dependency, vulnerability và license trong Pull Request.
9. [GitHub — Dependabot Alerts](https://docs.github.com/en/code-security/concepts/supply-chain-security/about-dependabot-alerts) — phát hiện dependency vulnerable và giới hạn của cảnh báo.
10. [GitHub — Secure Use Reference](https://docs.github.com/en/actions/reference/security/secure-use) — pin GitHub Actions theo full-length commit SHA và bảo vệ workflow.
11. [Docker — Building Best Practices](https://docs.docker.com/build/building/best-practices/) — base image tin cậy, multi-stage, rebuild, digest pin và Dockerfile hygiene.
12. [Trivy — Filesystem Scanning](https://trivy.dev/docs/latest/guide/target/filesystem/) — quét dependency, misconfiguration, secret và license.
13. [Trivy — Container Image Scanning](https://trivy.dev/docs/latest/guide/target/container_image/) — quét image và SBOM.
14. [Trivy — SBOM](https://trivy.dev/docs/latest/guide/supply-chain/sbom/) — tạo và sử dụng SBOM SPDX/CycloneDX.
15. [Sigstore — Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/) — xác minh chữ ký image và identity/issuer.
16. [Sigstore — Signing Containers](https://docs.sigstore.dev/cosign/signing/signing_with_containers/) — ký image và tạo attestation.
17. [SLSA v1.2 — Build Track Basics](https://slsa.dev/spec/v1.2/build-track-basics) — các mức đảm bảo của build provenance.
18. [SLSA v1.2 — Build Provenance](https://slsa.dev/spec/v1.2/build-provenance) — cấu trúc provenance và thông tin về input, builder, output artifact.

