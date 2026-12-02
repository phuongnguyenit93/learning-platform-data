# Đánh giá chất lượng bảo trì, phụ thuộc và phạm vi quyền

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định các package frontend, backend, common và module tạo nên một plugin Backstage.
2. Đánh giá maintenance qua maintainer, release, changelog, issue, pull request, CI và tài liệu.
3. Kiểm tra tương thích với Backstage release, frontend/backend system và runtime.
4. Phân tích dependency trực tiếp, dependency bắc cầu, vulnerability và supply chain.
5. Lập ma trận quyền cho dữ liệu, API, credential và thao tác của plugin.
6. Phân biệt Backstage permission với OAuth scope và quyền của service account tại hệ thống đích.
7. Đánh giá trust boundary, chi phí vận hành, khả năng nâng cấp và rollback.
8. Dùng scorecard có bằng chứng để quyết định thử nghiệm, triển khai hoặc từ chối plugin.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Developer portal kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời tích hợp công cụ DevOps, quản lý danh tính và triển khai an toàn. Plugin giúp portal kết nối CI/CD, cloud, Kubernetes, bảo mật và hệ thống nội bộ. Mỗi plugin cũng mở rộng dependency graph, bề mặt tấn công và trách nhiệm vận hành. Nhóm Platform Engineering cần đánh giá các yếu tố này trước khi cài đặt.

## 1. Hiểu đúng loại plugin đang đánh giá

Một tính năng trong Backstage có thể gồm nhiều package. Trước khi đánh giá, hãy xác định chính xác thành phần nào sẽ được cài.

| Loại package | Vai trò | Câu hỏi cần đặt ra |
| --- | --- | --- |
| Frontend plugin | Trang, tab, card, entity content hoặc UI extension | Có tương thích frontend system và UI dependencies của app không? |
| Backend plugin | API, xử lý dữ liệu, scheduler và tích hợp hệ thống | Plugin chạy với quyền gì, cần database hay credential nào? |
| Common package | Kiểu dữ liệu, API contract hoặc tiện ích dùng chung | Public API có ổn định và tương thích frontend/backend không? |
| Node library | Client hoặc logic dùng trong backend | Có phụ thuộc runtime, network hoặc credential không? |
| Backend module | Mở rộng một backend plugin thông qua extension point | Module có đúng phiên bản plugin đích không? |
| Permission module | Đăng ký permission policy hoặc tích hợp authorization | Permission có được thực thi ở backend không? |

Một plugin tích hợp CI/CD có thể gồm frontend để hiển thị pipeline, backend để gọi CI provider và common package để chia sẻ kiểu dữ liệu. Nếu chỉ kiểm tra frontend, bạn có thể bỏ sót quyền truy cập repository hoặc token mà backend sử dụng.

Với backend system mới, plugin cung cấp chức năng; module mở rộng plugin thông qua extension point; core services cung cấp logging, configuration, database và HTTP. Plugin có thể được triển khai thành các backend deployment riêng. Xem [Backend System](https://backstage.io/docs/backend-system/) và [Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/).

## 2. Plugin Directory là nơi khám phá

Backstage Plugin Directory giúp tìm plugin theo category và chức năng. Directory phân biệt core features với plugin do cộng đồng hoặc nhà cung cấp phát triển. Trang directory cũng nhắc rằng plugin được liệt kê chưa được đội ngũ Backstage core kiểm duyệt đầy đủ; tổ chức cần tự thẩm định trước khi cài.

Không quyết định chỉ dựa vào:

- Plugin có xuất hiện trong directory hay không.
- Số lượng GitHub stars hoặc lượt tải package.
- Tên nhà phát triển hoặc namespace package.
- Một ảnh chụp giao diện đẹp.
- Một bản demo chạy thành công trên phiên bản Backstage khác.

Các tín hiệu này hữu ích để tìm hiểu mức độ phổ biến, nhưng không chứng minh plugin an toàn, còn được bảo trì hoặc tương thích với Backstage instance.

Khi mở một plugin trong directory, hãy xác định:

1. Tên plugin và package chính xác.
2. Nhà phát triển hoặc tổ chức phát hành.
3. Repository nguồn và giấy phép.
4. Plugin gồm frontend, backend hay cả hai.
5. Hệ thống bên ngoài mà plugin kết nối.
6. Phiên bản Backstage và runtime được hỗ trợ.
7. Tài liệu cài đặt, cấu hình, permission và nâng cấp.

Nếu directory không cung cấp đủ thông tin, hãy mở repository và package metadata của đúng package. Không suy ra package name chỉ từ tên hiển thị. [Plugin Directory](https://backstage.io/plugins/).

## 3. Đánh giá chất lượng bảo trì

Chất lượng bảo trì thể hiện khả năng plugin được sửa lỗi, cập nhật dependency và thích ứng với thay đổi của Backstage trong suốt thời gian sử dụng.

### 3.1. Maintainer và ownership

Kiểm tra:

- Có maintainer hoặc tổ chức chịu trách nhiệm rõ ràng không?
- Repository có README, cách báo lỗi và kênh hỗ trợ không?
- Có nhiều hơn một người có thể review và phát hành không?
- Maintainer có phản hồi issue hoặc pull request không?
- Có quy trình tiếp nhận lỗ hổng bảo mật không?
- Có cam kết hỗ trợ thương mại hoặc SLA nếu plugin quan trọng không?

Một repository chỉ có một maintainer không tự động là không tốt, nhưng tạo rủi ro bus factor. Nếu người đó ngừng duy trì, tổ chức có thể phải fork và tự chịu trách nhiệm.

### 3.2. Hoạt động phát triển

Không chỉ nhìn ngày commit gần nhất. Hãy xem cả chuỗi phát triển:

| Tín hiệu | Điều cần quan sát |
| --- | --- |
| Releases | Có phát hành theo nhịp tương đối rõ ràng không? |
| Changelog | Có ghi bug fix, breaking change và upgrade path không? |
| Issues | Issue quan trọng có được xác nhận và xử lý không? |
| Pull requests | Có review, CI và phản hồi cho contributor không? |
| CI | Build, lint và test có chạy tự động không? |
| Tests | Có kiểm thử logic, API và permission quan trọng không? |
| Documentation | Cài đặt, cấu hình, giới hạn và migration có được ghi lại không? |
| Security | Có SECURITY.md, quy trình báo lỗi và xử lý advisory không? |

Commit cũ có thể là dấu hiệu đáng xem xét, nhưng không đủ để kết luận plugin đã chết. Một plugin ổn định có thể ít cần thay đổi. Hãy kết hợp lịch release, issue tồn đọng, tình trạng CI, độ tương thích và phản hồi maintainer.

Ngược lại, commit mới liên tục cũng không chứng minh chất lượng: thay đổi có thể không được test, không có changelog hoặc phá API mà không có hướng dẫn nâng cấp.

### 3.3. Hỗ trợ dài hạn

Đặt các câu hỏi:

- Plugin có ghi rõ Backstage release hoặc package version được hỗ trợ không?
- Có theo dõi thay đổi của frontend system và backend system không?
- Khi Backstage phát hành phiên bản mới, maintainer có cập nhật tương thích không?
- Có quy trình deprecation và migration không?
- Plugin có phụ thuộc API nội bộ hoặc export alpha không?
- Nếu maintainer ngừng hoạt động, tổ chức có đủ khả năng fork và tiếp tục bảo trì không?

Với plugin quan trọng cho portal, nên xác định trước owner nội bộ, người review bản nâng cấp và cách xử lý khi upstream không còn đáp ứng.

## 4. Kiểm tra tương thích với Backstage instance

Tương thích không chỉ là cài package thành công. Plugin phải hoạt động với đúng release, frontend/backend architecture, Node.js, TypeScript và package mà ứng dụng đang dùng.

### 4.1. Backstage release và package version

Backstage có release line chính và release line preview. Release chính được phát hành theo lịch hàng tháng; release preview phát hành thường xuyên hơn và có ít bảo đảm hơn về breaking changes.

Backstage release là tập hợp package đã được xác minh hoạt động cùng nhau. Version của Backstage release không tuân theo SemVer theo cách thông thường; version của từng package lại có chính sách riêng.

Khi đánh giá plugin, hãy kiểm tra:

- Plugin công bố hỗ trợ Backstage release nào?
- Package frontend/backend có cùng release tương thích không?
- peerDependencies có chấp nhận version của app không?
- Có yêu cầu Node.js, React, TypeScript hoặc Yarn cụ thể không?
- Có phụ thuộc package core ở release mới hơn app hiện tại không?
- Plugin có dùng export alpha hoặc beta không?

### 4.2. Version skew giữa frontend và backend

Nếu plugin có cả frontend và backend package, cần kiểm tra phiên bản của chúng theo release policy. Backstage yêu cầu frontend plugin và backend plugin tương ứng thuộc cùng release; backend cần được deploy trước hoặc cùng lúc với frontend.

Các nguyên tắc chính:

- Nhóm App Core cần cùng Backstage release.
- App Core phải ở cùng hoặc mới hơn Plugin Core và dependency bắc cầu của plugin.
- Các package Plugin Core và Library của cùng một plugin cần theo cùng release.
- Frontend/backend package tương ứng cần được nâng cấp phối hợp.

Đây là lý do không nên chọn riêng package mới nhất từ npm mà không kiểm tra release tương ứng.

### 4.3. Release stage của API

Backstage phân loại export thành các stage:

| Stage | Ý nghĩa | Rủi ro tương thích |
| --- | --- | --- |
| `@public` | API ổn định, có mặt ở entry point chính | Phù hợp hơn cho tích hợp dài hạn |
| `@beta` | API đang hoàn thiện, import từ entry point riêng | Có thể thay đổi giữa các release |
| `@alpha` | API thử nghiệm, chưa cam kết ổn định | Cần chấp nhận khả năng thay đổi lớn |

Nếu plugin phụ thuộc export alpha, hãy ghi nhận rõ trong decision record. TypeScript compile thành công không chứng minh API đã ổn định.

### 4.4. Frontend system và backend system

Plugin cũ có thể dùng frontend API legacy như createPlugin hoặc createRoutableExtension. Plugin mới có thể được xây dựng theo New Frontend System. Backend plugin cũng có thể dùng backend system legacy hoặc createBackendPlugin của hệ thống mới.

Trước khi chọn plugin, xác định:

- Plugin dùng frontend system nào?
- Plugin backend dùng backend system nào?
- Có cần migration adapter hay không?
- Có tài liệu hướng dẫn cho kiến trúc đang dùng không?
- Có module mới để mở rộng plugin hiện hữu không?

Nếu tổ chức đang dùng hệ thống mới, ưu tiên package được duy trì cho hệ thống đó. Nếu phải dùng plugin legacy, hãy ghi rõ chi phí chuyển đổi và giới hạn hỗ trợ.

## 5. Phân tích dependency và supply chain

Plugin có thể kéo theo nhiều package ngoài dependency trực tiếp. Một package nhỏ có thể đưa vào thư viện HTTP, SDK cloud, parser hoặc một chuỗi dependency lớn hơn.

### 5.1. Kiểm tra dependency graph

Kiểm tra package.json của từng package:

- dependencies: package cần ở runtime.
- peerDependencies: package mà app phải cung cấp và cần tương thích version.
- devDependencies: công cụ build/test của package.
- optionalDependencies: dependency tùy chọn có thể ảnh hưởng theo môi trường.
- engines: yêu cầu runtime như Node.js.
- scripts: lệnh chạy khi install, build hoặc publish.

Với Backstage monorepo dùng Yarn, có thể truy vết dependency:

```bash
yarn why @vendor/plugin-deployments
yarn why @vendor/deployments-client
```

Thay package minh họa bằng package thực tế. Kiểm tra dependency trực tiếp và bắc cầu; ghi lại package có quyền truy cập filesystem, network, cloud SDK hoặc credential.

### 5.2. Kiểm tra lỗ hổng và bản vá

Cần kiểm tra:

- Vulnerability trong package trực tiếp.
- Vulnerability trong dependency bắc cầu.
- Phiên bản đã có bản vá hay chưa.
- Bản vá có nằm trong version range mà plugin yêu cầu không.
- Có dependency bị bỏ bảo trì hoặc không còn phát hành không.
- Có thể cập nhật package mà không fork plugin không?

Dùng công cụ audit phù hợp với package manager và chính sách bảo mật của tổ chức. Đọc kết quả theo mức độ ảnh hưởng và khả năng khai thác trong đường chạy thực tế; số lượng cảnh báo đơn thuần chưa thể hiện toàn bộ rủi ro.

Backstage nhấn mạnh trách nhiệm của operator trong việc duy trì dependency đã resolve trong lockfile và cập nhật bản vá bảo mật. Dependabot, Snyk hoặc Renovate có thể hỗ trợ phát hiện và đề xuất cập nhật.

### 5.3. Kiểm tra nguồn gốc package

Trước khi cài package, hãy xác minh:

- Package được publish từ repository nào?
- Tên publisher và tổ chức có khớp với nguồn chính thức không?
- Version được phát hành có tag/release tương ứng không?
- Artifact có provenance hoặc quy trình release có thể kiểm tra không?
- Có package giả mạo tên gần giống package chính thức không?
- Có script install bất thường hoặc tải binary từ nguồn không rõ không?
- License có cho phép tổ chức sử dụng và phân phối không?

Không giả định package có prefix `@backstage` hoặc xuất hiện trong Plugin Directory thì tự động an toàn. Hãy kiểm tra publisher và repository thực tế.

### 5.4. Lockfile và khả năng tái tạo

Sau khi cài plugin:

- Review thay đổi trong package.json và yarn.lock.
- Xác nhận version đã resolve đúng.
- Chạy install theo chế độ immutable trong CI.
- Kiểm tra package bị trùng version nếu chúng gây xung đột hoặc tăng bundle size.
- Lưu lại version plugin, Backstage release và runtime trong decision record.

Lệnh kiểm tra Backstage package versions có thể dùng khi nâng cấp nền tảng:

```bash
yarn backstage-cli versions:bump
```

Lệnh này hỗ trợ cập nhật package Backstage theo release line. Với plugin bên thứ ba, vẫn cần đọc release notes và tương thích của chính plugin đó; không xem lệnh bump là công cụ xác nhận mọi plugin đã tương thích.

## 6. Đánh giá phạm vi quyền của plugin

Quyền là một trong những tiêu chí quan trọng nhất. Hãy bắt đầu bằng câu hỏi: plugin cần làm gì, trên tài nguyên nào, thay mặt ai và bằng credential nào?

### 6.1. Phân biệt các lớp quyền

| Lớp quyền | Phạm vi | Ví dụ |
| --- | --- | --- |
| Backstage permission | User được phép thực hiện hành động nào trong plugin | Đọc deployment, trigger pipeline |
| Resource permission | Quyền phụ thuộc vào resource cụ thể | Chỉ xem deployment của service mình sở hữu |
| OAuth/API scope | Token được phép gọi API nào ở hệ thống đích | Đọc repository, trigger workflow |
| Service account/IAM | Backend được phép làm gì trong cloud hoặc CI | Đọc trạng thái cluster, tạo deployment |
| Database permission | Plugin được đọc/ghi dữ liệu nào | Bảng riêng của plugin, schema dùng chung |
| Network permission | Plugin có thể gọi endpoint nào | Git provider, cloud API, internal gateway |

Các lớp này không thay thế nhau. Backstage permission có thể cho phép user mở một trang, nhưng token mà backend dùng để gọi cloud API vẫn có thể có quyền rộng hơn thao tác mà user được phép thực hiện.

### 6.2. Permission framework có được tích hợp không?

Plugin hỗ trợ permission framework thường khai báo các permission mà nó cung cấp và yêu cầu backend kiểm tra quyết định trước khi thực hiện hành động.

Kiểm tra:

- Plugin có khai báo permission cho thao tác đọc/ghi quan trọng không?
- Có phân biệt Basic permission và Resource permission không?
- Resource type có đủ thông tin để policy đánh giá không?
- Backend có thực thi permission trước khi trả dữ liệu hoặc thực hiện side effect không?
- Frontend có dùng permission để ẩn/hiện action tương ứng không?
- Có test cho ALLOW, DENY và CONDITIONAL decision không?

Frontend gating giúp giao diện phản ánh quyền, nhưng backend mới là nơi phải thực thi authorization. Gọi trực tiếp endpoint không được phép vẫn phải bị từ chối.

### 6.3. Ma trận quyền cần thiết

Ví dụ đánh giá plugin triển khai:

| Hành động | Quyền cần thiết | Phạm vi tối thiểu |
| --- | --- | --- |
| Xem trạng thái deployment | `deployment.read` | Chỉ project/namespace được quản lý |
| Xem log | `deployment.logs.read` | Chỉ service thuộc phạm vi user |
| Trigger deployment | `deployment.run` | Chỉ môi trường được cấp quyền |
| Thay đổi cấu hình | `deployment.config.update` | Chỉ cấu hình được ủy quyền |
| Đọc secret | `deployment.secret.read` | Chỉ khi use case bắt buộc; tránh hiển thị secret thô |

Các tên permission trong bảng là ví dụ để lập ma trận, không phải permission built-in của Backstage.

Một plugin chỉ cần hiển thị trạng thái pipeline không nên yêu cầu quyền quản trị repository hoặc quyền ghi vào cloud. Nếu plugin đòi quyền rộng hơn use case, hãy yêu cầu maintainer giải thích hoặc thiết kế credential/service account riêng có scope hẹp hơn.

### 6.4. Credential và delegated access

Xác minh:

- Token được lưu ở đâu và ai có thể đọc?
- Token thuộc user hay service account?
- Plugin có hỗ trợ delegated access không?
- Credential có được log hoặc đưa vào URL không?
- Token có thời hạn, rotation và revocation không?
- Có thể dùng credential riêng cho từng environment hoặc tenant không?
- Plugin có gửi token đến endpoint khác ngoài provider dự kiến không?

Không truyền secret qua frontend config hoặc bundle. Không cấp một token admin dùng chung cho mọi thao tác nếu plugin chỉ cần đọc dữ liệu.

### 6.5. Khi plugin không hỗ trợ permission framework

Nếu plugin không tích hợp permission framework, hãy xác định rõ điều đó trong đánh giá. Có thể vẫn triển khai với reverse proxy, backend wrapper hoặc một lớp kiểm soát bên ngoài, nhưng phải xác minh mọi route và mọi hành động thực tế.

Không coi việc ẩn tab, button hoặc route ở frontend là permission. Nếu backend endpoint không kiểm tra danh tính/quyền, user có thể gọi trực tiếp endpoint.

## 7. Đánh giá trust boundary và bề mặt tấn công

Backstage Threat Model xem plugin từ bên ngoài như một package bên ngoài cần thẩm định. Plugin chạy trên host có thể tiếp cận cấu hình và secret mà backend được cấp. Backstage không tự sandbox plugin để ngăn plugin độc hại.

### 7.1. Cấu hình và secret

Kiểm tra plugin:

- Đọc những key nào trong app-config.yaml?
- Có cần token của Git provider, CI, cloud hoặc monitoring không?
- Có log request header hoặc response chứa secret không?
- Có ghi credential vào database, cache hoặc file không?
- Có hỗ trợ secret rotation không?
- Có giới hạn host mà backend được phép gọi không?

Cấu hình sai hoặc cho phép URL reader truy cập endpoint nhạy cảm có thể tạo rủi ro SSRF hoặc làm lộ metadata service. Chỉ cho phép backend đọc các host cần thiết và đánh giá mọi URL mà plugin có thể nhận từ người dùng.

### 7.2. Backend isolation

Backend system mô hình hóa plugin như các đơn vị độc lập và cho phép giao tiếp qua network. Tuy nhiên, triển khai các plugin cùng một host hoặc chia sẻ database/cache không tự tạo ra ranh giới bảo mật mạnh.

Nếu plugin xử lý dữ liệu nhạy cảm hoặc cần quyền cloud rộng:

- Cân nhắc triển khai plugin ở backend riêng.
- Dùng database và credential riêng nếu cần ranh giới tin cậy thực sự.
- Hạn chế network egress và endpoint được phép gọi.
- Chỉ cấp quyền truy cập tài nguyên cần thiết.
- Theo dõi log, metric và hành động có side effect.

### 7.3. Frontend bundle

Không đặt secret trong frontend plugin. Mã frontend được gửi xuống trình duyệt và có thể được người dùng tải về, phân tích hoặc xem trong bundle đã minify.

Ẩn một component hoặc route không làm mã frontend trở thành bí mật. Mọi dữ liệu nhạy cảm và hành động cần quyền phải được bảo vệ ở backend hoặc hệ thống đích.

### 7.4. Quyền truy cập dữ liệu và hệ thống đích

Một plugin có thể đọc Catalog, gọi Git, query Kubernetes hoặc gửi lệnh tới CI/CD. Hãy lập danh sách:

- API endpoint được gọi.
- HTTP method và loại dữ liệu được gửi.
- Service account hoặc user token được sử dụng.
- Namespace, project, repository và environment được phép truy cập.
- Thao tác chỉ đọc và thao tác thay đổi trạng thái.
- Cách audit và revoke quyền.

Đối với thao tác có side effect như deploy, delete, rotate secret hoặc tạo resource, cần có permission rõ ràng, xác nhận phạm vi và audit log.

## 8. Đánh giá khả năng vận hành

Plugin tốt phải có thể được triển khai, quan sát, nâng cấp và khôi phục trong môi trường thật.

| Hạng mục | Câu hỏi kiểm tra |
| --- | --- |
| Configuration | Có schema, default và validation rõ ràng không? |
| Database | Có migration, backup và hướng dẫn rollback không? |
| Scheduler | Có interval, retry và giới hạn concurrent task không? |
| Scalability | Có giữ state trong memory khiến nhiều replica sai lệch không? |
| Network | Có timeout, retry/backoff và rate limit không? |
| Observability | Có log, metric, health check và correlation ID không? |
| Failure handling | Provider mất kết nối thì plugin phản hồi ra sao? |
| Data retention | Dữ liệu cache/log/history được giữ trong bao lâu? |
| Recovery | Có thể khôi phục sau deploy lỗi hoặc migration lỗi không? |
| Support | Ai nhận cảnh báo và xử lý sự cố? |

Backstage khuyến nghị backend plugin có khả năng scale ngang. Plugin không nên dựa vào state chỉ tồn tại trong memory; nếu cần state, hãy lưu trong dịch vụ ngoài hoặc bảo đảm các replica phối hợp đúng.

### 8.1. Chi phí vận hành ẩn

Đánh giá tổng chi phí gồm:

- Thời gian cấu hình và tích hợp.
- Công sức nâng cấp khi Backstage thay đổi.
- Công sức theo dõi dependency và security advisory.
- Chi phí cloud/API call hoặc license.
- Công sức xử lý lỗi từ hệ thống bên ngoài.
- Nhu cầu database, storage và backup.
- Đào tạo developer và đội vận hành.
- Rủi ro phụ thuộc vào một maintainer hoặc một vendor.

Một plugin miễn phí vẫn có thể tạo chi phí vận hành cao nếu cần fork thường xuyên hoặc phải tự duy trì một dependency graph lớn.

## 9. Scorecard đánh giá plugin

Dùng thang điểm 0–5 cho từng tiêu chí:

- 0: Không có bằng chứng hoặc không đáp ứng.
- 1: Rủi ro nghiêm trọng, cần thay đổi lớn.
- 2: Đáp ứng một phần, có nhiều khoảng trống.
- 3: Đáp ứng mức chấp nhận được, còn biện pháp giảm thiểu.
- 4: Tốt, có bằng chứng rõ.
- 5: Rất tốt, được kiểm thử và có quy trình duy trì đáng tin cậy.

Bảng trọng số:

| Nhóm tiêu chí | Trọng số | Nội dung đánh giá |
| --- | ---: | --- |
| Functional fit | 10 | Đáp ứng use case, không tạo chức năng dư thừa |
| Maintenance | 20 | Maintainer, releases, issue, CI, changelog, security response |
| Compatibility | 15 | Backstage release, frontend/backend, Node, TypeScript, API stage |
| Dependencies & supply chain | 15 | Dependency graph, CVE, provenance, license, lockfile |
| Permission & security | 25 | Permission integration, least privilege, secret, trust boundary |
| Operations | 15 | Scalability, observability, migration, recovery, support |
| **Tổng** | **100** | |

Tính điểm tổng:

```text
Điểm tổng = Σ (điểm nhóm / 5 × trọng số nhóm)
```

Ví dụ, nếu plugin đạt 4/5 ở Maintenance với trọng số 20, điểm đóng góp là 4 / 5 × 20 = 16.

Ngưỡng tham khảo:

| Điểm | Đề xuất |
| ---: | --- |
| 80–100 | Có thể đưa vào pilot sau khi xử lý các rủi ro còn lại |
| 65–79 | Chỉ triển khai có điều kiện, kèm owner và mitigation plan |
| Dưới 65 | Chưa nên đưa vào portal production |

Điểm số không thay thế hard gate. Dù điểm tổng cao, plugin vẫn phải bị chặn nếu có lỗ hổng nghiêm trọng chưa được xử lý, không xác định được nguồn package, cần quyền vượt xa use case hoặc không thể bảo vệ dữ liệu nhạy cảm.

Nếu không có bằng chứng cho một tiêu chí, ghi Unknown và yêu cầu kiểm tra bổ sung. Không tự chấm điểm cao chỉ vì chưa tìm thấy vấn đề.

## 10. Quy trình thẩm định trước khi cài đặt

### Bước 1: Xác định use case

Ghi rõ vấn đề mà plugin giải quyết, nhóm người dùng, dữ liệu cần hiển thị và hành động được phép thực hiện. So sánh với plugin core hoặc chức năng hiện có để tránh cài thêm một giải pháp trùng lặp.

### Bước 2: Xác định package và maintainer

Từ Plugin Directory, tìm repository, package name, publisher, license và loại plugin. Kiểm tra cả frontend/backend package nếu có.

### Bước 3: Kiểm tra maintenance và tương thích

Đọc releases, changelog, issues, pull requests, CI và tài liệu tương thích. Đối chiếu với Backstage release hiện tại, runtime và frontend/backend system của portal.

### Bước 4: Phân tích dependency

Đọc package metadata, peer dependencies, install scripts, runtime requirements và dependency bắc cầu. Chạy công cụ dependency/security audit của tổ chức, review lockfile và ghi nhận CVE chưa xử lý.

### Bước 5: Lập ma trận quyền

Liệt kê API, resource, action, OAuth scope, service account, secret và network endpoint. Kiểm tra plugin có tích hợp Permission Framework hay không và backend thực thi ở đâu.

### Bước 6: Thử nghiệm trong môi trường cô lập

Cài plugin vào Backstage test instance có cùng release và runtime với production. Dùng credential thử nghiệm có scope tối thiểu. Kiểm tra route, API, log, network call, database migration và permission.

### Bước 7: Review và phê duyệt

Tổng hợp scorecard, hard gate, rủi ro còn lại, người chịu trách nhiệm và cách rollback. Plugin có quyền cloud, deployment, secret hoặc dữ liệu nhạy cảm cần review của nhóm bảo mật và owner hệ thống đích.

### Bước 8: Triển khai có kiểm soát

Bắt đầu với staging hoặc một nhóm nhỏ. Theo dõi lỗi, latency, rate limit, permission denial và API usage. Chỉ mở rộng sau khi có bằng chứng plugin hoạt động đúng.

### Bước 9: Đánh giá định kỳ

Theo dõi release mới, security advisory, dependency alert, thay đổi API của provider và tình trạng maintainer. Đặt chu kỳ review dựa trên mức độ rủi ro và quyền plugin đang nắm giữ.

## 11. Ví dụ quyết định: plugin hiển thị deployment

Giả sử nhóm Platform Engineering muốn cài một plugin tên minh họa `@vendor/plugin-deployments` để developer xem trạng thái và trigger deployment.

Đánh giá ban đầu:

| Tiêu chí | Bằng chứng cần có | Câu hỏi quyết định |
| --- | --- | --- |
| Functional fit | Demo với deployment service của tổ chức | Có hiển thị đúng entity và environment không? |
| Maintenance | Releases, changelog, CI, maintainer | Có người chịu trách nhiệm khi Backstage nâng cấp không? |
| Compatibility | Frontend/backend versions, peer dependencies | Có tương thích với release hiện tại không? |
| Dependencies | SDK cloud/CI, package audit, license | Có dependency rủi ro hoặc quyền cài đặt bất thường không? |
| Permission | Read/run/update permissions, resource scope | Có phân biệt xem trạng thái với trigger deploy không? |
| Credentials | OAuth scope hoặc service account | Token có bị cấp quyền admin toàn hệ thống không? |
| Operations | Retry, timeout, rate limit, logs | Provider lỗi có làm ảnh hưởng toàn bộ portal không? |
| Recovery | Rollback, config migration | Có thể tắt plugin mà không mất dữ liệu quan trọng không? |

Ma trận quyền đề xuất:

- Developer xem trạng thái deployment của service họ được phép truy cập.
- Developer trigger deployment vào môi trường development nếu policy cho phép.
- Production deployment yêu cầu quyền riêng và có thể cần approval workflow.
- Plugin không hiển thị secret thô.
- Backend dùng credential có scope giới hạn theo project/namespace.

Nếu plugin chỉ có một token admin dùng chung và không có cơ chế giới hạn thao tác production, cần yêu cầu nhà cung cấp bổ sung cơ chế kiểm soát hoặc triển khai một lớp backend tích hợp riêng trước khi pilot.

## 12. Red flags và cách xử lý

| Red flag | Rủi ro | Hành động |
| --- | --- | --- |
| Không xác định được repository/publisher | Package giả mạo hoặc không rõ nguồn | Dừng cài và xác minh nguồn phát hành |
| Không có release/changelog hoặc maintainer phản hồi | Không có lộ trình xử lý lỗi | Yêu cầu cam kết hỗ trợ hoặc chuẩn bị fork |
| Peer dependency không hỗ trợ Backstage release | Lỗi runtime hoặc build | Không ép cài; tìm version tương thích |
| Dùng nhiều API alpha mà không có migration | Chi phí nâng cấp cao | Thử nghiệm riêng và đặt giới hạn thời gian sử dụng |
| Dependency có CVE nghiêm trọng chưa vá | Nguy cơ compromise | Chặn triển khai tới khi có mitigation được duyệt |
| Yêu cầu token admin cho chức năng chỉ đọc | Quyền vượt nhu cầu | Giảm scope hoặc từ chối |
| UI ẩn action nhưng backend không kiểm tra quyền | Có thể gọi trực tiếp API | Yêu cầu backend authorization |
| Log chứa token hoặc secret | Rò rỉ credential | Không triển khai cho tới khi khắc phục |
| Plugin ghi state trong memory nhưng chạy nhiều replica | Dữ liệu lệch hoặc mất trạng thái | Yêu cầu state external hoặc giới hạn deployment có kiểm soát |
| Không có migration/rollback cho database | Khó khôi phục khi nâng cấp | Kiểm tra migration trong staging và yêu cầu kế hoạch rollback |
| Không có timeout hoặc retry phù hợp | Request treo, gây tải dây chuyền | Đặt timeout, backoff và circuit breaker ở integration layer |
| Không thể tắt plugin độc lập | Phạm vi sự cố rộng | Tách deployment hoặc thiết kế rollback rõ ràng |

## 13. Bài thực hành: thẩm định một plugin DevOps

**Bối cảnh:** DEVOPS_BACKSTAGE muốn tích hợp một plugin hiển thị pipeline và deployment của các Component. Plugin có frontend page, backend API và kết nối tới hệ thống CI/CD bằng service account.

**Nhiệm vụ:**

1. Chọn một plugin từ Backstage Plugin Directory hoặc một plugin nội bộ.
2. Ghi lại package name, publisher, repository, license và loại package.
3. Xác định Backstage release, Node.js, TypeScript và frontend/backend architecture được hỗ trợ.
4. Đọc releases, changelog, issues, pull requests, CI và security policy.
5. Liệt kê dependency trực tiếp và bắc cầu; kiểm tra vulnerability và install scripts.
6. Xác định permission mà plugin khai báo và các endpoint backend được bảo vệ.
7. Lập ma trận quyền cho read pipeline, read logs, trigger deployment và update configuration.
8. Kiểm tra OAuth scope/service account và quyền thực tế ở CI/CD.
9. Thử cài trong staging với credential có scope tối thiểu.
10. Kiểm tra API trực tiếp bằng user không có quyền và xác nhận backend từ chối.
11. Kiểm tra log, timeout, retry, rate limit, health, database migration và rollback.
12. Chấm điểm theo scorecard, ghi rõ bằng chứng cho từng điểm.
13. Đưa ra quyết định: pilot, triển khai có điều kiện hoặc từ chối.
14. Chỉ định owner và lịch review định kỳ cho plugin nếu được chấp nhận.

Mẫu ghi chép:

```markdown
# Backstage Plugin Evaluation

## Identity
- Plugin:
- Packages:
- Publisher:
- Repository:
- License:
- Maintainer:
- Backstage release tested:

## Maintenance
- Latest release:
- Changelog:
- Issue/PR response:
- CI and tests:
- Security policy:
- Support commitment:

## Compatibility and dependencies
- Frontend/backend system:
- Peer dependencies:
- Node/TypeScript requirements:
- Direct dependencies:
- Transitive dependencies:
- Vulnerabilities:
- Lockfile changes:

## Permissions and security
- Backstage permissions:
- Resource types:
- Backend enforcement:
- OAuth/API scopes:
- Service account:
- Secrets/configuration:
- Network destinations:
- Data classification:

## Operations
- Database migrations:
- Scheduler/retry:
- Rate limits/timeouts:
- Logs/metrics:
- Scaling:
- Rollback:

## Scorecard
- Functional fit: /5
- Maintenance: /5
- Compatibility: /5
- Dependencies and supply chain: /5
- Permission and security: /5
- Operations: /5
- Weighted score: /100

## Decision
- Decision:
- Hard gates:
- Accepted risks:
- Mitigations:
- Internal owner:
- Review date:
```

### Tiêu chí tự đánh giá

- Xác định đúng toàn bộ package của plugin.
- Có bằng chứng về maintainer và tình trạng bảo trì.
- Đã kiểm tra compatibility và release skew.
- Đã kiểm tra dependency trực tiếp và bắc cầu.
- Có ma trận quyền theo action/resource.
- Đã xác minh backend enforcement và credential scope.
- Đã đánh giá trust boundary, secret và network access.
- Có kế hoạch staging, monitoring, rollback và ownership.
- Scorecard có bằng chứng và hard gate rõ ràng.

## 14. Kết nối với các năng lực DEVOPS_BACKSTAGE

Quy trình thẩm định plugin giúp hệ sinh thái DEVOPS_BACKSTAGE phát triển mà vẫn kiểm soát được rủi ro:

- **Software Catalog:** chỉ đưa plugin vào danh mục công cụ được tổ chức chấp nhận và gắn owner vận hành.
- **Software Templates:** chuẩn hóa cấu hình tích hợp, secret reference và permission policy khi scaffold service.
- **TechDocs:** lưu hướng dẫn cài đặt, vận hành, xử lý sự cố và quyết định chấp nhận plugin.
- **Search:** giúp developer tìm plugin, tài liệu và hướng dẫn đã được phê duyệt.
- **Identity và Permission:** phân tách quyền đọc dữ liệu, thực hiện thao tác và truy cập hệ thống đích.
- **CI/CD và cloud integration:** giới hạn service account, network scope và quyền triển khai.
- **Platform governance:** theo dõi maintainer, dependency, security advisory, compatibility và vòng đời plugin.

Một plugin chỉ nên được xem là thành phần của developer portal khi tổ chức hiểu rõ nguồn gốc, chức năng, dependency, quyền và cách vận hành của nó. Scorecard giúp so sánh lựa chọn; bằng chứng kỹ thuật và owner nội bộ giúp duy trì quyết định đó sau khi plugin được cài.

## Tài liệu tham khảo

Tài liệu chính thức của Backstage:

- [Plugin Directory](https://backstage.io/plugins/): khám phá plugin, category, core features và lưu ý về việc tự thẩm định plugin bên thứ ba.
- [Backend System](https://backstage.io/docs/backend-system/): kiến trúc plugin, module, service và cách cài đặt.
- [Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/): nguyên tắc plugin độc lập, giao tiếp qua network, cấu hình và khả năng scale.
- [Backstage Threat Model](https://backstage.io/docs/overview/threat-model/): trust model, trách nhiệm operator, plugin access, secrets, database và URL reader.
- [Release & Versioning Policy](https://backstage.io/docs/overview/versioning-policy/): Backstage release, skew policy, package version và release stage.
- [Keeping Backstage Updated](https://backstage.io/docs/getting-started/keeping-backstage-updated/): nâng cấp package, dependency và lockfile.
- [Permission Concepts](https://backstage.io/docs/permissions/concepts/): permission, policy, enforcement, resource và conditional decision.
- [Permission Framework Overview](https://backstage.io/docs/permissions/overview/): cách plugin khai báo permission và backend thực thi authorization.
- [Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/): identity resolver, policy module và cấu hình permission framework.
- [Integrating with the Permission Framework](https://backstage.io/docs/next/golden-path/plugins/integrations/permissions/): hướng dẫn tích hợp permission trong plugin.
