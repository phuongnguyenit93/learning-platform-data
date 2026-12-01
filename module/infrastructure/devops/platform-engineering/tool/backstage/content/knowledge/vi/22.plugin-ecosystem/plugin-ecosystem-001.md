# Tìm plugin chính thức hoặc cộng đồng theo trường hợp sử dụng

> **Chương: Hệ sinh thái plugin.** Trong **DEVOPS_BACKSTAGE**, plugin giúp đưa các công cụ phát triển, CI/CD, quan sát hệ thống, bảo mật và quản trị vào một trải nghiệm portal thống nhất. Hệ sinh thái có plugin do dự án Backstage duy trì, plugin trong Community Plugins, package do nhà cung cấp hoặc cá nhân phát hành và plugin nội bộ của tổ chức. Mỗi nguồn có cách phát hành, mức độ hỗ trợ và trách nhiệm bảo trì khác nhau. Bài này hướng dẫn bắt đầu từ nhu cầu thực tế, tìm ứng viên, thẩm định mức độ phù hợp, cài đặt và quản lý vòng đời plugin.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt core plugin, community plugin, third-party plugin và internal plugin.
2. Tìm plugin trong Backstage Plugin Directory, Community Plugins repository và package registry.
3. Chuyển yêu cầu của developer thành tiêu chí lựa chọn plugin.
4. Đánh giá tính năng, mức độ duy trì, license, bảo mật và tương thích.
5. Kiểm tra plugin hỗ trợ old/new frontend system và old/new backend system.
6. Phân biệt frontend plugin, backend plugin, backend module và package dùng chung.
7. Cài plugin vào đúng workspace của Backstage monorepo.
8. Cấu hình plugin, provider credentials và entity integration an toàn.
9. Thử nghiệm plugin trong môi trường cô lập trước khi rollout.
10. Quản lý inventory, nâng cấp, thay thế và gỡ bỏ plugin có kiểm soát.

## 2. Bản đồ hệ sinh thái plugin Backstage

Plugin là đơn vị đóng gói chức năng để mở rộng Backstage. Một plugin có thể thêm trang, navigation item, entity card, API, backend route hoặc khả năng tích hợp với hệ thống bên ngoài. Một số chức năng cần cả frontend và backend; một số chỉ cần một phía.

### 2.1 Core plugin do dự án Backstage duy trì

Core plugins nằm trong repository chính `backstage/backstage` và thường được phát hành dưới scope `@backstage/plugin-*`.

Ví dụ:

| Nhu cầu | Plugin/core feature thường dùng |
|---|---|
| Quản lý software entities | `@backstage/plugin-catalog` |
| Tạo service từ template | `@backstage/plugin-scaffolder` |
| Tài liệu kỹ thuật | `@backstage/plugin-techdocs` |
| Tìm kiếm portal | `@backstage/plugin-search` |
| Hiển thị Kubernetes resources | `@backstage/plugin-kubernetes` |
| Quản lý API definitions | `@backstage/plugin-api-docs` |

Core plugin là điểm bắt đầu tự nhiên cho các năng lực nền tảng. Tuy vậy, vẫn cần kiểm tra phiên bản, cấu hình và feature set thực tế trước khi tích hợp.

### 2.2 Community Plugins

Community Plugins là repository riêng nơi thành viên cộng đồng cùng phát triển, duy trì và phát hành plugin. Plugin được nhóm theo workspace/chủ đề, ví dụ GitHub, Azure DevOps, Kubernetes, TechDocs và nhiều tích hợp khác.

Package thường có scope `@backstage-community/plugin-*`, nhưng cần xác minh repository và README của package để biết nguồn gốc thực. Community Plugins có quy trình đóng góp và phát hành dùng Changesets; các workspace có thể được phát hành độc lập.

Một plugin trong Community Plugins không tự động có cùng mức độ trưởng thành, mức hỗ trợ hoặc lịch phát hành với core plugin. Hãy xem compatibility matrix và README riêng của đúng plugin.

### 2.3 Third-party plugin

Third-party plugin được một công ty, nhà cung cấp công cụ hoặc cá nhân phát hành ngoài repository core và Community Plugins. Có thể tìm thấy chúng trong Plugin Directory hoặc package registry.

Nguồn này có thể cung cấp tích hợp chuyên biệt, nhưng trách nhiệm hỗ trợ thường thuộc về tác giả hoặc nhà cung cấp. Kiểm tra license, repository, release history, issue response, package ownership và cách xử lý security report trước khi sử dụng.

### 2.4 Internal plugin

Internal plugin do tổ chức tự phát triển, thường nằm trong workspace của Backstage app hoặc repository riêng của công ty.

Ví dụ:

- Trang hiển thị trạng thái compliance nội bộ.
- Entity card kết nối CMDB hoặc hệ thống ticket riêng.
- Backend plugin chuyển đổi identity của Backstage sang credential nội bộ.
- Scaffolder module cung cấp action theo chuẩn nền tảng của công ty.

Internal plugin phù hợp khi không có plugin bên ngoài đáp ứng yêu cầu hoặc khi logic gắn chặt với hệ thống độc quyền. Đổi lại, tổ chức phải sở hữu bảo trì, kiểm thử, bảo mật và nâng cấp.

### 2.5 Phân biệt nguồn phát hành và mức độ tin cậy

| Nguồn | Đặc điểm | Cách đánh giá |
|---|---|---|
| Core Backstage | Được duy trì trong dự án Backstage | Kiểm tra tài liệu chính thức, release notes và compatibility |
| Community Plugins | Cộng đồng cùng phát triển, có quy trình phát hành chung | Kiểm tra workspace README, maintainer, compatibility matrix và issue |
| Third-party | Nhà cung cấp/cá nhân tự phát hành | Thẩm định publisher, source, license, security và support contract |
| Internal | Do tổ chức sở hữu | Kiểm tra owner nội bộ, SLA bảo trì, test và release process |

Tên package hoặc vị trí trong directory chỉ là dấu hiệu ban đầu. Không coi scope npm, số lượt download hay việc được liệt kê trong directory là bằng chứng đủ về chất lượng hoặc an toàn.

## 3. Bắt đầu từ trường hợp sử dụng

Đừng bắt đầu bằng việc duyệt danh sách plugin dài rồi cố tìm nơi để cài chúng. Hãy viết rõ công việc developer cần hoàn thành, dữ liệu cần hiển thị và hành động portal cần hỗ trợ.

### 3.1 Chuyển nhu cầu thành yêu cầu cụ thể

Một yêu cầu tốt trả lời được:

- **Người dùng:** Developer, service owner, SRE, security engineer hay platform administrator?
- **Thời điểm:** Họ cần thông tin này khi tạo service, review code, deploy hay xử lý incident?
- **Đối tượng:** Component, API, Resource, System, Team hay toàn portal?
- **Nguồn dữ liệu:** Git provider, CI, Kubernetes, cloud, observability, security scanner hay hệ thống nội bộ?
- **Hành động:** Chỉ đọc, tạo mới, retry, approve, deploy hay thay đổi cấu hình?
- **Quyền:** Ai được xem và ai được thao tác?
- **Kết quả:** Giảm thao tác chuyển tab, tăng khả năng tự phục vụ hay cải thiện ownership?

Ví dụ, yêu cầu “cần plugin Kubernetes” còn quá rộng. Yêu cầu cụ thể hơn là: “Service owner cần xem Deployment, Pod, trạng thái rollout và log của workload gắn với Component trong Catalog; thao tác chỉ đọc; truy cập cluster phải qua backend có service account giới hạn namespace.”

### 3.2 Ma trận nhu cầu và nhóm plugin

| Trường hợp sử dụng | Nhóm plugin cần tìm | Câu hỏi cần xác minh |
|---|---|---|
| Khám phá service và owner | Catalog, catalog entity providers | Entity được import từ đâu? Metadata nào được đồng bộ? |
| Tạo service mới | Scaffolder, template actions | Có hỗ trợ SCM, secrets, approval và custom actions không? |
| Xem tài liệu | TechDocs, documentation integrations | Build/publish diễn ra ở đâu? Storage nào được hỗ trợ? |
| Theo dõi build | CI/CD | Có hiển thị run, logs, retry và nhiều pipeline không? |
| Theo dõi deployment | Kubernetes, GitOps, deployment | Có phân biệt desired state và runtime health không? |
| Quan sát hệ thống | Monitoring, tracing, logging | Có liên kết entity với dashboard/service identifier không? |
| Quản lý bảo mật | Vulnerability, code quality, policy | Dữ liệu nào được hiển thị? Có giới hạn quyền theo entity không? |
| Quản lý cloud | Cloud inventory, cost, infrastructure | Có hỗ trợ account/project nhiều môi trường không? |
| Tìm kiếm và khám phá | Search, discovery | Nguồn index, quyền lọc và ranking được cấu hình thế nào? |
| Quản trị tổ chức | Identity, RBAC, announcements | Có tương thích identity provider và policy hiện tại không? |

### 3.3 Xác định plugin hay tính năng cấu hình sẵn

Trước khi tìm package mới, kiểm tra khả năng có sẵn trong core Backstage hoặc plugin đã cài. Một yêu cầu đôi khi chỉ cần:

- Thêm annotation vào entity.
- Bật extension đã có.
- Cấu hình proxy hoặc integration.
- Thêm một Scaffolder action module.
- Điều chỉnh permission policy.
- Tạo link tới hệ thống nguồn thay vì nhúng toàn bộ UI.

Không phải mọi liên kết với công cụ ngoài đều cần một plugin mới. Nếu chỉ cần mở dashboard đã có, entity link có thể đủ. Nếu cần đọc dữ liệu, mapping entity, filter theo quyền hoặc thao tác, plugin có thể phù hợp hơn.

## 4. Tìm plugin từ nguồn đáng tin cậy

### 4.1 Backstage Plugin Directory

Mở [Backstage Plugin Directory](https://backstage.io/plugins/) và tìm theo category hoặc tên công cụ. Directory nhóm plugin theo lĩnh vực như Catalog, CI/CD, Infrastructure, Monitoring, Discovery, Security và API Management.

Directory phân loại plugin thành các nhóm như Core Features, Active Plugins và Inactive Plugins. Theo mô tả của directory, plugin Inactive là package không có cập nhật NPM trong hơn 365 ngày; chúng được giữ để tham khảo và có thể không hoạt động với phiên bản Backstage mới.

Directory cũng nhắc rằng plugin open source được đóng góp chưa được đội core Backstage kiểm định đầy đủ. Vì vậy, một kết quả xuất hiện trong danh mục chỉ là ứng viên để thẩm định, không phải khuyến nghị cài đặt tự động.

### 4.2 Community Plugins repository

Dùng [Backstage Community Plugins](https://github.com/backstage/community-plugins) để tìm plugin thuộc cộng đồng.

Quy trình:

1. Tìm workspace theo chủ đề hoặc provider.
2. Mở README của đúng plugin package.
3. Xác định frontend package, backend package và module đi kèm.
4. Đọc phần installation, configuration, permissions và limitations.
5. Mở compatibility documentation.
6. Kiểm tra issues, pull requests, releases và maintainer.
7. Ghi lại phiên bản và ngày kiểm tra trong quyết định lựa chọn.

README workspace có thể chứa nhiều package. Đừng cài package backend hoặc module chỉ dựa trên tên gần giống; kiểm tra chính xác chức năng của từng package.

### 4.3 Kiểm tra compatibility matrix

Community Plugins công bố các bảng hỗ trợ:

- Backstage version compatibility.
- New Frontend System support.
- New Backend System support.

Bảng New Frontend System cho biết package có hỗ trợ frontend mới hay không, phiên bản Backstage đã được kiểm thử và export có nằm dưới subpath `/alpha` hay không.

Bảng compatibility là snapshot tại thời điểm cập nhật. Nó không thay thế việc kiểm tra `peerDependencies`, README, changelog và thử build trong chính repository của tổ chức.

### 4.4 Kiểm tra package registry và repository

Khi tìm thấy package, đối chiếu:

- Tên package chính xác và npm scope.
- Repository URL trong package metadata.
- Phiên bản mới nhất và lịch sử phát hành.
- `peerDependencies` và `dependencies`.
- License được công bố.
- Maintainer và publisher.
- Release notes, deprecation và security advisories.
- README có chỉ dẫn cài đặt rõ ràng không.

Nếu package trỏ tới repository không tồn tại, source không công khai hoặc publisher không xác định được, cần làm rõ trước khi đưa vào portal có quyền truy cập hệ thống nội bộ.

## 5. Đánh giá chất lượng plugin trước khi chọn

Một plugin phù hợp phải đáp ứng use case, tương thích với kiến trúc Backstage và có thể được tổ chức duy trì lâu dài.

### 5.1 Tính năng và mức độ phù hợp

Đối chiếu requirement với tính năng thực tế:

- Plugin có cung cấp đúng entity card, page, API hoặc action cần dùng không?
- Có hỗ trợ entity kinds và annotations mà Catalog đang sử dụng không?
- Có hỗ trợ nhiều organization, project, cluster hoặc instance không?
- Có filter theo namespace, owner, environment hoặc branch không?
- Có thực hiện thao tác ghi/thay đổi trạng thái không?
- Có giới hạn hoặc thiếu tính năng quan trọng nào không?

Đọc README và xem demo/source. Không suy luận tính năng từ tên package hoặc ảnh chụp màn hình.

### 5.2 Hoạt động bảo trì

Kiểm tra các dấu hiệu:

| Dấu hiệu | Cần xem gì? |
|---|---|
| Release | Có release gần đây? Có changelog và migration notes? |
| Issues | Bug quan trọng được phản hồi và xử lý không? |
| Pull requests | PR có review, test và được merge đều không? |
| Maintainers | Có maintainer rõ ràng hoặc tổ chức chịu trách nhiệm không? |
| CI | Có build/test/lint workflow cho package không? |
| Deprecation | Có cảnh báo package hoặc API sắp bị loại bỏ không? |

Không dùng riêng ngày commit gần nhất để kết luận chất lượng. Một plugin ổn định có thể ít thay đổi; ngược lại, commit mới liên tục không đảm bảo release an toàn.

### 5.3 Tương thích kỹ thuật

Kiểm tra bốn nhóm tương thích:

1. Phiên bản Backstage app và framework APIs.
2. Frontend system: old, new hoặc cả hai.
3. Backend system: old, new hoặc cả hai.
4. Node.js, React, TypeScript, package manager và peer dependencies của repository.

Không nâng framework của toàn app chỉ để dùng một plugin nếu chưa đánh giá chi phí migration. Nếu plugin chỉ hỗ trợ frontend cũ, cân nhắc conversion utility cho third-party legacy plugin hoặc chọn package khác. Compatibility wrapper là giải pháp chuyển tiếp; cần kiểm tra behavior và test kỹ trước production.

### 5.4 License và nguồn cung ứng phần mềm

Xác minh license của package và dependency transitive theo chính sách tổ chức. Không mặc định mọi plugin trong cùng repository có cùng license nếu package metadata hoặc notice quy định khác.

Kiểm tra:

- License và nghĩa vụ phân phối/notice.
- Package có được phát hành từ repository đã xác minh không.
- Dependency tree và package có post-install scripts không.
- Quy trình pin version và lockfile.
- Vulnerability/advisory của dependency.
- Quy trình tiếp nhận security report.
- Quyền truy cập mà plugin yêu cầu ở provider ngoài.

Plugin chạy trong Backstage có thể đọc Catalog, log, token hoặc gọi API backend. Cần thẩm định quyền và data flow tương xứng với mức nhạy cảm của dữ liệu.

### 5.5 Bảo mật và quyền

Đặc biệt kiểm tra:

- Token nằm ở browser hay backend?
- Plugin dùng user OAuth delegation hay shared service account?
- Backend route có xác thực và authorization không?
- Entity annotation có thể thay đổi target host hoặc URL không?
- Có nguy cơ SSRF, injection, open redirect hoặc lộ secret không?
- Logs có ghi token, request body hoặc dữ liệu nhạy cảm không?
- Plugin có thao tác retry, deploy, delete hoặc approve không?
- Có permission framework hoặc policy hook để giới hạn thao tác không?

Nếu plugin chỉ ẩn nút thao tác ở frontend mà backend không kiểm tra quyền, không xem đó là cơ chế authorization đầy đủ.

### 5.6 Chi phí vận hành

Plugin có thể làm tăng:

- Thời gian build frontend và backend.
- Bundle size và thời gian tải trang.
- Số request tới API provider và rate limit.
- Số credential/service account phải quản lý.
- Database, cache và storage requirements.
- Độ phức tạp khi nâng cấp Backstage.
- Khối lượng on-call khi integration lỗi.

Ưu tiên plugin giải quyết một nhu cầu rõ ràng và có owner chịu trách nhiệm. Tránh cài nhiều plugin hiển thị cùng một nguồn dữ liệu nhưng không có người bảo trì.

## 6. Phiếu đánh giá và quyết định lựa chọn

Có thể dùng scorecard sau để so sánh hai hoặc nhiều ứng viên. Điểm số là phương pháp đánh giá nội bộ, không phải chứng nhận của Backstage.

| Tiêu chí | Trọng số gợi ý | Câu hỏi |
|---|---:|---|
| Functional fit | 25% | Có giải quyết đủ use case bắt buộc không? |
| Compatibility | 20% | Hợp Backstage/frontend/backend version hiện tại không? |
| Maintenance | 15% | Có owner, release và xử lý issue không? |
| Security | 15% | Credential, permission và data flow có an toàn không? |
| License/supply chain | 10% | License và dependency có chấp nhận được không? |
| Documentation/testing | 10% | README, setup, tests và troubleshooting có đủ không? |
| Operational cost | 5% | Có thể vận hành và nâng cấp trong nguồn lực hiện có không? |

Thang điểm đề xuất:

- 0: Không đáp ứng hoặc không có bằng chứng.
- 1: Đáp ứng rất ít; rủi ro cao.
- 2: Đáp ứng một phần; cần workaround đáng kể.
- 3: Đáp ứng use case chính; còn hạn chế có thể chấp nhận.
- 4: Đáp ứng tốt; tài liệu và bằng chứng tương đối đầy đủ.
- 5: Đáp ứng đầy đủ; đã kiểm thử trong môi trường tương tự production.

Các yêu cầu bắt buộc như license không chấp nhận, không tương thích framework hoặc có rủi ro bảo mật chưa xử lý là điều kiện loại trừ. Không dùng điểm tổng cao để bù cho một blocker nghiêm trọng.

### 6.1 Ví dụ so sánh ứng viên

Giả sử cần hiển thị deployment và trạng thái GitOps cho Component:

| Ứng viên | Phù hợp khi | Cần kiểm tra |
|---|---|---|
| Core Kubernetes plugin | Cần xem Kubernetes resources gắn với entity | Cluster access, entity annotations, RBAC và log exposure |
| Community Argo CD plugin | Cần xem Application, sync và health từ Argo CD | Instance mapping, auth, permission và frontend compatibility |
| Internal deployment plugin | Cần hợp nhất nhiều hệ thống deploy hoặc policy riêng | Chi phí tự xây, API contract, owner và test coverage |

Không kết luận plugin nào tốt nhất chỉ dựa trên tên. Chọn ứng viên sau khi đối chiếu hệ thống thực tế, dữ liệu, quyền và phiên bản Backstage.

## 7. Hiểu cấu trúc package trước khi cài

Một tích hợp có thể được phát hành thành nhiều package. Backstage architecture mô tả một plugin thường có thể gồm frontend plugin, frontend module, backend plugin, backend module và isomorphic package.

| Loại package | Vai trò | Nơi thường cài |
|---|---|---|
| Frontend plugin | Trang, tab, card, navigation và UI | `packages/app` |
| Frontend module | Mở rộng một frontend plugin khác | `packages/app` |
| Backend plugin | API route và xử lý server-side | `packages/backend` |
| Backend module | Thêm tính năng qua extension point của backend plugin | Cùng backend instance với plugin được mở rộng |
| Isomorphic/shared package | Type, schema hoặc logic dùng chung | Dependency của package cần dùng |

Backend module thường mở rộng một plugin đích thông qua extension point và phải được triển khai cùng plugin đó trong cùng backend instance. Nó không phải một backend service độc lập.

### 7.1 Plugin frontend không đồng nghĩa plugin backend

Một frontend plugin có thể gọi:

- Backstage backend API.
- Backstage proxy.
- API bên ngoài có CORS và authentication phù hợp.
- Custom backend plugin do tổ chức xây dựng.

Nếu plugin README yêu cầu backend package hoặc module, cài riêng frontend package là chưa đủ. Ngược lại, backend package không tự làm xuất hiện UI nếu frontend package chưa được cài và gắn vào app.

## 8. Cài plugin vào Backstage app

Backstage app thường là Yarn workspace monorepo với package entry point `packages/app` và `packages/backend`.

### 8.1 Cài frontend plugin

Ví dụ cài Tech Radar community plugin:

```bash
yarn --cwd packages/app add @backstage-community/plugin-tech-radar
```

Frontend plugin được thêm vào dependencies của app package, không phải root `package.json`. Kiểm tra README để biết có cần cấu hình thêm extension, route, API hoặc entity card không.

### 8.2 Feature discovery trong new frontend system

New frontend system hỗ trợ tự phát hiện frontend plugins từ dependencies của app package. Cấu hình phổ biến:

```yaml
app:
  packages: all
```

Với feature discovery, plugin được cài trong app package có thể tự được phát hiện và thêm vào app. Có thể dùng include/exclude filters để giới hạn package được phát hiện.

Feature discovery cần app được build bằng Backstage CLI, đây là cấu hình mặc định của app Backstage mới. Nếu plugin không xuất hiện, kiểm tra package có bị exclude và app có bật feature discovery hay không.

### 8.3 Cài thủ công trong new frontend system

Nếu muốn kiểm soát thứ tự hoặc app chưa bật feature discovery, import plugin export rồi truyền vào `createApp`:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import techRadarPlugin from
  '@backstage-community/plugin-tech-radar/alpha';

const app = createApp({
  features: [
    techRadarPlugin,
  ],
});

export default app.createRoot();
```

Một số plugin chỉ export hỗ trợ new frontend system dưới subpath `/alpha`. Chỉ dùng export mà README và compatibility matrix của phiên bản package công bố.

### 8.4 Cài trong old frontend system

Old frontend system thường cần import plugin hoặc extension và gắn vào route/entity page trong `App.tsx` hoặc `EntityPage.tsx`. Cách gắn phụ thuộc plugin:

- Plugin page có thể cần route và navigation item.
- Entity plugin có thể cần card/tab trong EntityPage.
- Plugin cung cấp API có thể cần register API vào app.
- Plugin có frontend module có thể cần thêm extension vào plugin mà nó mở rộng.

Không copy ví dụ new frontend vào old frontend app hoặc ngược lại. Đọc đúng phần hướng dẫn của hệ thống app đang dùng.

Plugin là một phần của bundle ứng dụng đã build. Backstage không tự tải và cài một plugin bất kỳ tại runtime chỉ bằng cách thêm một dòng cấu hình; muốn dùng plugin mới, cần thêm package vào app/backend, cấu hình, build và triển khai lại theo quy trình phát hành của tổ chức.

## 9. Cài backend plugin và module

Backend plugin được thêm vào package backend:

```bash
yarn --cwd packages/backend add @backstage/plugin-kubernetes-backend
```

Với new backend system, đăng ký plugin hoặc module trong backend entry point:

```ts
backend.add(
  import('@backstage/plugin-kubernetes-backend'),
);
```

Nếu plugin có module riêng, cài module theo README và đăng ký cùng backend instance. Module mở rộng plugin đích; bảo đảm plugin đích đã được cài và khởi tạo.

Ví dụ cấu trúc đăng ký:

```ts
backend.add(
  import('@backstage/plugin-catalog-backend'),
);
backend.add(
  import('@backstage/plugin-catalog-backend-module-github'),
);
```

Đây là minh họa mối quan hệ giữa plugin và module. Tên module, dependency và cách cấu hình thực tế cần lấy từ README của package tương ứng.

Với old backend system, plugin có thể được khởi tạo và mount qua router theo hướng dẫn cũ. Không trộn registration style của hai backend systems trong cùng một ví dụ.

## 10. Cấu hình và tích hợp plugin

Cài package chỉ là bước đầu. Một plugin thường cần cấu hình provider, annotation, credentials, route hoặc permission.

### 10.1 Đọc cấu hình của chính plugin

Kiểm tra README và source configuration schema để biết:

- Key nào nằm trong `app-config.yaml`.
- Key nào cần environment variable hoặc secret store.
- Có nhiều provider instances không.
- Cần annotation nào trên entity.
- Có backend URL hoặc proxy endpoint không.
- Có feature flags hoặc extension settings không.
- Có permission policy riêng không.

Không tự đặt tên config key dựa trên suy đoán. Dùng đúng schema của phiên bản package đã cài.

### 10.2 Gắn plugin với entity

Nhiều plugin dùng entity annotation để tìm repository, cluster, dashboard, project hoặc service identifier.

Ví dụ annotation chỉ ra Grafana dashboard hoặc CI repository phải được đọc từ README plugin. Annotation là metadata tham chiếu; nó không thay thế credential hoặc authorization của provider.

Nếu annotation có thể chứa URL/host do entity author kiểm soát, kiểm tra plugin có allowlist hoặc validation không. Backend không nên gửi credential tới host tùy ý lấy từ metadata.

### 10.3 Quản lý secrets và identity

- Lưu API token và OAuth Client Secret trong secret store hoặc environment variable.
- Không đưa secret vào Catalog descriptor, template output hoặc frontend config công khai.
- Dùng service account riêng cho từng integration.
- Cấp quyền tối thiểu theo repository/project/namespace.
- Ưu tiên short-lived token hoặc workload identity nếu provider hỗ trợ.
- Có quy trình rotate và revoke credential.
- Không log Authorization header, private key hoặc raw secret.

### 10.4 Phân quyền theo chức năng

Phân biệt quyền đọc và quyền ghi:

- Đọc dashboard hoặc build status có thể cần read-only credential.
- Retry build, deploy, approve hoặc delete cần permission riêng.
- Kiểm tra authorization ở backend/provider, không chỉ ẩn button trên UI.
- Xác định dữ liệu nào có thể xuất hiện trong logs và ai được đọc.
- Ghi audit cho các thao tác thay đổi trạng thái.

## 11. Thử nghiệm plugin trước khi rollout

Không cài trực tiếp vào production chỉ vì package cài được. Hãy thử trong môi trường phát triển hoặc staging có dữ liệu đại diện.

### 11.1 Kiểm tra build và runtime

1. Cài package với version tương thích.
2. Chạy package manager install và kiểm tra dependency resolution.
3. Build frontend/backend.
4. Chạy type checking và lint theo scripts của repository.
5. Khởi động app và backend.
6. Kiểm tra route, extension, entity card hoặc backend endpoint.
7. Kiểm tra log khởi động và request tới provider.
8. Kiểm tra plugin không làm hỏng các route hoặc extension hiện có.

### 11.2 Kiểm thử use case và quyền

Dùng một entity test có metadata giống production:

- Entity có annotation hợp lệ.
- Entity thiếu annotation.
- Provider không khả dụng.
- Credential hết hạn hoặc thiếu quyền.
- User có quyền đọc và user không có quyền đọc.
- Thao tác ghi bị từ chối.
- Provider API rate limited hoặc timeout.
- Dữ liệu lớn, nhiều entity hoặc nhiều provider instance.

Đảm bảo lỗi provider không làm toàn bộ Catalog hoặc entity page không thể sử dụng.

### 11.3 Rollout có kiểm soát

- Bật plugin cho nhóm thử nghiệm hoặc một tập entity trước.
- Theo dõi frontend errors, backend logs và provider API quota.
- Đánh giá thời gian tải trang và độ mới của dữ liệu.
- Xác nhận permission policy và audit.
- Chuẩn bị cách disable extension hoặc rollback package version.
- Chỉ mở rộng sau khi owner của plugin và team tích hợp xác nhận kết quả.

## 12. Quản lý vòng đời plugin

Mỗi plugin cần có owner và lý do tồn tại rõ ràng. Nên duy trì inventory:

| Trường inventory | Nội dung |
|---|---|
| Plugin/package | Tên và phiên bản đang dùng |
| Use case | Công việc plugin giải quyết |
| Source | Core, Community, third-party hoặc internal |
| Owner | Team chịu trách nhiệm |
| Frontend/backend support | Hệ thống và package được dùng |
| Provider/credentials | Hệ thống ngoài và credential reference |
| Permission/data | Quyền và loại dữ liệu plugin truy cập |
| License | License và ghi chú tuân thủ |
| Compatibility | Backstage version đã kiểm tra |
| Upgrade path | Phiên bản mục tiêu, migration và rollback |
| Status | Proposed, trial, active, deprecated hoặc removed |

### 12.1 Nâng cấp

Trước khi nâng cấp:

1. Đọc release notes của plugin và Backstage.
2. Kiểm tra peer dependencies và compatibility matrix.
3. Đọc breaking changes và migration guide.
4. Cập nhật package và lockfile trên branch riêng.
5. Build/test frontend/backend.
6. Kiểm tra cấu hình và permission.
7. Thử trong staging với provider thật hoặc sandbox.
8. Rollout và theo dõi logs.

Không nâng cấp hàng loạt plugin chỉ vì có version mới. Ưu tiên security fixes, compatibility và lỗi ảnh hưởng use case thực tế.

### 12.2 Thay thế hoặc gỡ plugin

Trước khi gỡ:

- Xác định page, extension, API và backend route đang được dùng.
- Tìm entity annotations và config chỉ dành cho plugin đó.
- Xác định template actions hoặc module phụ thuộc.
- Kiểm tra link từ plugin khác hoặc custom code.
- Lập kế hoạch thay thế dữ liệu/feature nếu cần.
- Gỡ frontend package, backend package/module và config tương ứng.
- Build/test lại app và kiểm tra route/permissions.
- Dọn credentials sau khi xác nhận không còn consumer.

Gỡ package mà bỏ config hoặc entity annotations có thể để lại metadata chết và gây nhầm lẫn cho người bảo trì.

## 13. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không tìm thấy plugin trong directory | Tên tìm kiếm khác category hoặc plugin chưa được liệt kê | Tìm Community Plugins và package registry, xác minh repository |
| Plugin trong directory nhưng không hoạt động | Package inactive hoặc không tương thích | Kiểm tra inactive status, release và compatibility |
| Cài package nhưng page không xuất hiện | Chưa enable feature discovery hoặc chưa mount extension/route | Kiểm tra `app.packages`, include/exclude và frontend wiring |
| Plugin chỉ có UI trống | Backend package/module chưa cài hoặc provider config thiếu | Kiểm tra README và backend logs |
| Build lỗi peer dependency | Backstage/plugin version không tương thích | Kiểm tra peerDependencies và compatibility matrix |
| New frontend không nhận plugin cũ | Chưa có export hỗ trợ new frontend system | Kiểm tra alpha export hoặc compatibility wrapper |
| Backend module không khởi động | Plugin đích chưa được cài hoặc module sai backend instance | Đăng ký plugin và module cùng backend |
| Provider trả 401/403 | Credential hết hạn hoặc thiếu scope/permission | Kiểm tra service account, token và provider policy |
| Plugin không tìm thấy entity | Annotation sai key hoặc entity chưa refresh | Đối chiếu README và Catalog metadata |
| Plugin làm entity page chậm | Nhiều request, payload lớn hoặc provider API chậm | Kiểm tra network, cache, pagination và lazy loading |
| Plugin lộ dữ liệu ngoài phạm vi | Backend không lọc theo caller hoặc credential quá rộng | Sửa authorization và thu hẹp credential |
| Nâng cấp gây lỗi runtime | Breaking change hoặc migration thiếu | Đọc changelog, rollback và nâng cấp theo bước |
| Package không rõ nguồn gốc | Repository/publisher metadata không khớp | Dừng cài, xác minh publisher và source |
| Plugin bị bỏ hoang | Không có maintainer hoặc release lâu không cập nhật | Fork có owner, thay thế hoặc gỡ khỏi inventory |

## 14. Bài thực hành: chọn plugin theo use case deployment

### Bối cảnh

Một team Platform muốn hiển thị trạng thái triển khai cho Component trong DEVOPS_BACKSTAGE. Họ đang dùng Kubernetes và Argo CD. Developer cần xem workload health, trạng thái sync và link tới hệ thống nguồn. Quyền thao tác deploy vẫn thuộc pipeline/Argo CD policy.

### Phần A — Viết yêu cầu

1. Xác định đối tượng là Component và Resource trong Catalog.
2. Ghi dữ liệu cần hiển thị: cluster, namespace, workload, sync status, health status và timestamp.
3. Xác định ai được xem logs hoặc resource details.
4. Xác định portal chỉ đọc hay cần thao tác.
5. Xác định provider API có thể truy cập từ Backstage backend hay không.

### Phần B — Tìm ứng viên

1. Kiểm tra core Kubernetes plugin.
2. Tìm Argo CD plugin trong Plugin Directory và Community Plugins.
3. Mở README của từng package.
4. Kiểm tra frontend/backend package và annotation.
5. Đọc compatibility matrix cho Backstage version hiện tại.
6. Kiểm tra release, issues, license và security model.

### Phần C — So sánh và quyết định

| Tiêu chí | Kubernetes plugin | Argo CD plugin |
|---|---|---|
| Nguồn dữ liệu | Kubernetes API | Argo CD API |
| Trạng thái chính | Workload/runtime resources | GitOps application sync/health |
| Mapping | Entity metadata và Kubernetes annotations/labels | Application identifier/annotation theo plugin |
| Quyền | Kubernetes RBAC/service account | Argo CD account/token và policy |
| Câu hỏi trả lời | Workload đang chạy thế nào? | Desired state đã sync và healthy chưa? |

Có thể cài cả hai nếu chúng bổ sung thông tin. Không coi chúng là hai nguồn thay thế hoàn toàn cho nhau.

### Phần D — Thử nghiệm

1. Cài plugin trong branch thử nghiệm.
2. Cấu hình credential read-only.
3. Liên kết một Component test với Kubernetes workload và Argo CD application.
4. Kiểm tra entity card và detail page.
5. Thử entity thiếu annotation.
6. Thử provider unavailable và credential hết hạn.
7. Xác minh user không có quyền không đọc được dữ liệu nhạy cảm.
8. Kiểm tra link mở đúng cluster/application trong hệ thống nguồn.

### Phần E — Quyết định rollout

Ghi lại plugin được chọn, lý do, giới hạn, owner, version, permission, credential reference và kế hoạch nâng cấp. Chỉ mở rộng khi dữ liệu hiển thị đúng và team Platform nhận trách nhiệm vận hành integration.

### Tiêu chí hoàn thành

- Chuyển use case thành yêu cầu cụ thể.
- Phân biệt core, community, third-party và internal plugin.
- Biết tìm plugin trong Plugin Directory và Community Plugins.
- Kiểm tra compatibility matrix và package dependencies.
- Đánh giá maintenance, license, security và permission.
- Chọn đúng frontend/backend packages.
- Cài plugin vào đúng workspace và frontend/backend system.
- Thử nghiệm trong môi trường riêng trước rollout.
- Có inventory, owner và upgrade path.
- Có quyết định rõ ràng khi plugin không còn được duy trì.

### Câu hỏi tự kiểm tra

1. Core plugin khác Community Plugin ở nguồn duy trì như thế nào?
2. Vì sao plugin xuất hiện trong Plugin Directory chưa đủ để quyết định cài?
3. Directory đánh dấu plugin Inactive dựa trên dấu hiệu nào?
4. Community Plugins compatibility matrix giúp kiểm tra điều gì?
5. Frontend plugin và backend plugin được cài vào workspace nào?
6. Backend module khác backend plugin ở đâu?
7. Khi nào feature discovery tự động phát hiện plugin?
8. Khi nào cần manual installation hoặc compatibility wrapper?
9. Vì sao peerDependencies và Backstage version quan trọng?
10. Tại sao license và dependency tree cần được thẩm định?
11. Vì sao ẩn nút trên frontend không đủ để bảo vệ thao tác ghi?
12. Cần ghi những gì vào plugin inventory trước khi rollout?

## 15. Tài liệu tham khảo

- [Backstage Plugin Directory](https://backstage.io/plugins/)
- [Backstage — Configuring App with Plugins](https://backstage.io/docs/getting-started/configure-app-with-plugins/)
- [Backstage — Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/)
- [Backstage — Frontend Plugin Architecture](https://backstage.io/docs/frontend-system/architecture/plugins/)
- [Backstage — Architecture Overview](https://backstage.io/docs/overview/architecture-overview/)
- [Backstage — New Backend System](https://backstage.io/docs/backend-system/)
- [Backstage — Technical FAQ: Plugin Installation Model](https://backstage.io/docs/faq/technical/)
- [Backstage — Converting Third-party Plugins from the Old System](https://backstage.io/docs/frontend-system/building-apps/plugin-conversion/)
- [Backstage Community Plugins Repository](https://github.com/backstage/community-plugins)
- [Community Plugins — Compatibility Documentation](https://github.com/backstage/community-plugins/tree/main/docs/compatibility)
- [Community Plugins — Contributing Guide](https://github.com/backstage/community-plugins/blob/main/CONTRIBUTING.md)

> **Lưu ý phiên bản:** Plugin Directory, Community Plugins compatibility matrix, package README và peer dependencies được cập nhật độc lập. Hãy kiểm tra lại chúng tại thời điểm cài đặt và pin phiên bản đã thử nghiệm trong lockfile. Các điểm số trong scorecard là gợi ý đánh giá nội bộ. Bài này tập trung vào tìm và lựa chọn plugin; chưa thực hiện vòng Content QA chuyên môn.


