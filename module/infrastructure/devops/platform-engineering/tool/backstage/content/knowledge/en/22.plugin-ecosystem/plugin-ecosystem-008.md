# Gỡ plugin cùng đánh giá dữ liệu, cấu hình và tích hợp còn lại

## Mục tiêu học tập

Sau bài học thuộc chương **Hệ sinh thái plugin** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Phân biệt tạm tắt extension, gỡ frontend plugin, gỡ backend plugin/module và dọn dữ liệu sau khi ngừng sử dụng.
2. Lập inventory package, extension, route, API factory, backend registration, permission và integration mà plugin đang dùng.
3. Xác định package phụ thuộc và consumer còn cần plugin trước khi xóa dependency.
4. Gỡ plugin đúng cách trong frontend system mới và ứng dụng legacy.
5. Tháo backend plugin hoặc module khỏi backend system và loại bỏ cấu hình riêng.
6. Đánh giá Catalog annotations, Scaffolder actions, Search index, database, object storage và tài nguyên bên ngoài còn tồn tại.
7. Kiểm tra shared integration để tránh xóa credential hoặc cấu hình vẫn được plugin khác sử dụng.
8. Build, kiểm thử, triển khai và xác nhận Backstage hoạt động sau khi gỡ.
9. Lập kế hoạch rollback, lưu trữ và xóa dữ liệu theo owner, retention policy và quy trình thay đổi của tổ chức.

## 1. Vì sao cần một quy trình gỡ plugin?

Hệ sinh thái plugin giúp DEVOPS_BACKSTAGE mở rộng theo nhu cầu. Một plugin có thể cung cấp trang độc lập, entity tab, card, API client, backend endpoint, scheduled task, permission, database table hoặc connector tới hệ thống bên ngoài.

Sau một thời gian, nhu cầu có thể thay đổi:

- Công cụ đã được thay bằng một nền tảng khác.
- Plugin không còn được duy trì hoặc không tương thích với phiên bản Backstage mới.
- Hai plugin cung cấp dữ liệu trùng nhau.
- Một tính năng được hợp nhất vào plugin khác.
- Nhóm không còn sử dụng dashboard hoặc integration cũ.
- Một plugin thử nghiệm không được đưa vào production.

Nếu chỉ xóa một package mà không kiểm tra các điểm đăng ký và dữ liệu còn lại, Backstage có thể không build được, backend không khởi động, route bị lỗi, entity page thiếu component hoặc dữ liệu nhạy cảm vẫn nằm trong database và object storage.

Ví dụ, khi gỡ plugin SonarQube khỏi portal:

- Frontend card và route có thể cần tháo.
- Backend module và API token có thể không còn cần.
- Annotation project key trong Catalog có thể trở thành metadata thừa.
- SonarQube project và kết quả phân tích trong hệ thống nguồn vẫn tồn tại.
- Một API factory hoặc proxy config có thể vẫn được plugin khác dùng.

Vì vậy, gỡ plugin cần xem cả mã nguồn, cấu hình, dependency, dữ liệu và integration liên quan.

## 2. Phân biệt disable, uninstall và data cleanup

Ba thao tác này có mục tiêu khác nhau:

| Thao tác | Điều gì thay đổi? | Ví dụ | Dữ liệu có bị xóa không? |
| --- | --- | --- | --- |
| Disable extension | Tắt một page/card/tab ở frontend | Ẩn page trên frontend system mới | Không |
| Uninstall plugin | Gỡ package và các điểm đăng ký khỏi app/backend | Xóa frontend package, backend module và code wiring | Thông thường không |
| Data cleanup | Xóa hoặc lưu trữ dữ liệu do plugin tạo ra | Dọn bảng riêng, index hoặc cache | Có thể, cần kế hoạch riêng |

Disable thường là bước thử nghiệm có thể đảo ngược. Uninstall loại bỏ khả năng chạy plugin trong ứng dụng. Data cleanup xử lý các tài nguyên tồn lưu sau khi plugin đã dừng.

Không dùng việc ẩn page để thay thế authorization. Nếu frontend extension bị tắt nhưng backend endpoint vẫn tồn tại, endpoint có thể vẫn được gọi trực tiếp. Ngược lại, gỡ frontend package không tự dừng backend plugin.

### 2.1. Tạm disable extension trước khi uninstall

Với frontend system mới, có thể tắt một extension bằng app-config.yaml:

~~~yaml
app:
  extensions:
    - page:example: false
~~~

Ví dụ trên tắt extension page có ID tương ứng. Extension ID phải lấy từ plugin thực tế; không tự đoán theo package name.

Disable hữu ích để xác nhận:

- Người dùng có còn cần page/card/tab đó không?
- Có component khác phụ thuộc vào extension không?
- Navigation có còn link tới route không?
- Có phản hồi từ owner hoặc nhóm sử dụng không?

Tài liệu Backstage mô tả việc bật/tắt extension bằng cấu hình. Extension vẫn nằm trong package và có thể được app tải. Khi quyết định uninstall, cần gỡ package hoặc manual registration cùng các wiring liên quan.

### 2.2. Không nhầm package exclude với uninstall

Feature discovery hỗ trợ include/exclude package trong app-config.yaml. Exclude có thể ngăn package được tự động phát hiện nhưng dependency vẫn còn trong packages/app/package.json.

Dùng exclude nếu cần điều khiển feature discovery trong một trường hợp cụ thể. Nếu mục tiêu là gỡ plugin khỏi ứng dụng, hãy xóa dependency khỏi workspace sở hữu nó và loại bỏ manual registration còn lại.

## 3. Lập inventory trước khi gỡ

Không bắt đầu bằng việc xóa package. Trước hết cần xác định plugin đang được dùng ở đâu.

### 3.1. Xác định các package thuộc plugin

Một plugin có thể gồm nhiều package:

| Loại package | Ví dụ tên | Vai trò |
| --- | --- | --- |
| Frontend plugin | @backstage/plugin-example | Page, card, tab hoặc frontend extension |
| Frontend React helpers | @backstage/plugin-example-react | Hook, predicate, component hoặc API cho frontend |
| Backend plugin | @backstage/plugin-example-backend | Backend service và HTTP endpoints |
| Backend module | @backstage/plugin-example-backend-module-foo | Mở rộng một backend plugin khác |
| Common library | @backstage/plugin-example-common | Type, API contract hoặc utility dùng chung |
| Backend node library | @backstage/plugin-example-node | Helper chạy trong backend |
| Frontend module | @internal/plugin-example | Extension hoặc customization cho frontend system |

Tên package là quy ước tham khảo. Plugin cộng đồng có thể dùng namespace riêng, gom frontend/backend vào một package hoặc cung cấp nhiều module. Hãy đọc package.json của workspace để biết chính xác package nào được cài.

### 3.2. Tìm điểm đăng ký frontend

Kiểm tra:

- packages/app/package.json.
- App.tsx hoặc createApp features.
- EntityPage, EntityLayout.Route, EntitySwitch.
- FlatRoutes và route definitions.
- API factory registration.
- Sidebar/navigation.
- app.extensions trong các app-config file.
- app.packages include/exclude.
- Route references và external route bindings.
- Custom frontend modules trong packages/app hoặc plugins/.

Nếu plugin chỉ được phát hiện qua feature discovery, dependency trong packages/app có thể là điểm đăng ký duy nhất. Nếu app dùng manual features hoặc legacy wiring, còn có các import và route cần tháo.

### 3.3. Tìm điểm đăng ký backend

Kiểm tra:

- packages/backend/package.json.
- packages/backend/src/index.ts.
- backend.add(import(...)) của backend system mới.
- Plugin registration trong backend system legacy.
- Backend module registration.
- Backend router, service hoặc extension point tùy chỉnh.
- Scheduled task và event handler.
- Proxy routes.
- app-config.yaml và app-config.<environment>.yaml.
- Permission policy và permission definitions.

Backend plugin và backend module có thể là hai package riêng. Nếu chỉ muốn gỡ một module mở rộng, không xóa plugin nền mà module đó đang mở rộng.

### 3.4. Tìm consumer của API và type

Một package có thể được import bởi package khác dù page của nó không còn hiển thị. Hãy tìm:

- API references và API factories.
- Type/interface được import từ common package.
- Entity predicates hoặc helper.
- Route references.
- Scaffolder actions và template steps.
- Search collators/result renderers.
- Catalog processors/providers.
- Permission names và policy rules.
- Tests, mocks và fixtures.

Chỉ gỡ một library khi không còn package nào cần nó. Ví dụ, một common package có thể được frontend plugin và backend plugin khác dùng chung.

### 3.5. Tìm cấu hình và metadata

Rà soát các file:

~~~text
app-config.yaml
app-config.local.yaml
app-config.production.yaml
packages/app/package.json
packages/backend/package.json
packages/app/src/App.tsx
packages/backend/src/index.ts
catalog-info.yaml
~~~

Ngoài ra, kiểm tra Catalog descriptors của các Component, API, System và Resource có thể chứa annotation của plugin. Không xóa annotation chỉ vì package đã gỡ; xác minh không còn integration khác sử dụng key đó.

Có thể dùng ripgrep trong repository:

~~~bash
rg -n "plugin-example|examplePlugin|exampleApiRef|example.org/" packages plugins app-config*.yaml
~~~

Thay các chuỗi ví dụ bằng package name, plugin ID, API ref, annotation prefix và config key thực tế. Đọc từng kết quả để phân biệt code đang dùng với tài liệu cũ hoặc test fixture không còn liên quan.

## 4. Gỡ frontend plugin

Cách gỡ phụ thuộc frontend system của ứng dụng.

### 4.1. Frontend system mới với feature discovery

Với app dùng:

~~~yaml
app:
  packages: all
~~~

Backstage tự động phát hiện frontend plugin từ dependency của app package. Để gỡ một plugin, xóa dependency khỏi packages/app:

~~~bash
yarn --cwd packages/app remove @backstage/plugin-example
~~~

Nếu plugin có frontend helper package chỉ được dùng bởi plugin đó, gỡ thêm dependency tương ứng sau khi xác nhận không có consumer khác:

~~~bash
yarn --cwd packages/app remove @backstage/plugin-example-react
~~~

Sau đó kiểm tra:

- Không còn package bị import thủ công.
- Không còn extension config của plugin.
- Không còn route binding chỉ phục vụ plugin.
- Không còn API factory chỉ phục vụ plugin.
- Không còn page hoặc navigation item được tạo bởi code riêng.
- Không còn entity tab/card tùy chỉnh được import từ plugin.

Nếu app dùng include filter thay vì packages: all, kiểm tra danh sách package được phép phát hiện. Không cần thêm exclude cho package đã bị gỡ khỏi dependency.

### 4.2. Frontend system mới với manual features

Nếu app cài plugin bằng features trong createApp:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import catalogPlugin from '@backstage/plugin-catalog/alpha';
import examplePlugin from '@backstage/plugin-example/alpha';

const app = createApp({
  features: [catalogPlugin, examplePlugin],
});

export default app.createRoot();
~~~

Sau khi gỡ, xóa import và phần tử examplePlugin khỏi features:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import catalogPlugin from '@backstage/plugin-catalog/alpha';

const app = createApp({
  features: [catalogPlugin],
});

export default app.createRoot();
~~~

Nếu package vẫn được auto-discover từ dependency, xóa manual import một mình có thể chưa gỡ plugin. Cần kiểm tra cả dependency và feature discovery.

### 4.3. Ứng dụng legacy

Ứng dụng legacy thường đăng ký plugin qua App.tsx, EntityPage, EntityLayout hoặc FlatRoutes.

Ví dụ trước khi gỡ:

~~~tsx
import { ExamplePage } from '@backstage/plugin-example';
import { EntityExampleContent } from '@backstage/plugin-example';

const routes = (
  <FlatRoutes>
    <Route path="/example" element={<ExamplePage />} />
  </FlatRoutes>
);

const entityPage = (
  <EntityLayout.Route path="/example" title="Example">
    <EntityExampleContent />
  </EntityLayout.Route>
);
~~~

Khi gỡ plugin:

1. Xóa import ExamplePage và EntityExampleContent.
2. Xóa route /example nếu chỉ plugin đó sử dụng.
3. Xóa EntityLayout.Route tương ứng.
4. Xóa các card, switch predicate và helper import liên quan.
5. Xóa API factory chỉ được plugin sử dụng.
6. Kiểm tra navigation và external route binding.
7. Xóa package dependency khỏi packages/app.

Không xóa route chỉ vì tên trùng với plugin. Có thể app đang dùng route đó cho trang tùy chỉnh. Kiểm tra component thực tế được render trước khi gỡ.

### 4.4. Kiểm tra route và external route binding

Plugin có thể khai báo route để plugin khác liên kết tới. Nếu gỡ plugin, kiểm tra các plugin consumer có còn dùng route reference đó không.

Nếu một route cũ cần chuyển hướng sang trang thay thế, giữ redirect có chủ đích trong app/routes hoặc router configuration. Đừng để người dùng gặp broken link sau khi page bị gỡ.

Nếu plugin đã được chuyển từ legacy route sang native extension của frontend system mới, tài liệu migration yêu cầu xác minh extension mới hoạt động rồi mới xóa legacy route, page import và wiring. Quy tắc này cũng hữu ích khi gỡ: xác định chính xác registration nào đang cung cấp route hiện hành trước khi xóa.

## 5. Gỡ backend plugin hoặc module

Frontend và backend được cài độc lập. Gỡ frontend không tự dừng backend endpoint, scheduled task hoặc integration đang chạy.

### 5.1. Backend system mới

Ví dụ backend registration:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-example-backend'));
backend.add(import('@backstage/plugin-catalog-backend'));

backend.start();
~~~

Để gỡ plugin, xóa registration tương ứng:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));

backend.start();
~~~

Sau đó xóa package khỏi workspace backend:

~~~bash
yarn --cwd packages/backend remove @backstage/plugin-example-backend
~~~

Nếu plugin có module riêng, gỡ module registration và dependency module tương ứng. Giữ backend plugin nền nếu module khác hoặc chức năng cốt lõi vẫn sử dụng.

### 5.2. Backend system legacy

Với backend legacy, plugin thường được tạo trong packages/backend/src/plugins hoặc file plugin riêng rồi gắn vào backend. Cần xóa:

- Import plugin trong backend entry point.
- createRouter hoặc plugin initialization chỉ phục vụ plugin.
- Mount path và middleware riêng.
- Package dependency trong packages/backend.
- Config riêng của plugin.
- Permission policy và scheduled task riêng nếu không còn consumer.

Không xóa file router nếu nó còn được import bởi plugin khác hoặc chứa logic đã được tái sử dụng.

### 5.3. Gỡ backend module mở rộng plugin khác

Một số package là module, không phải plugin độc lập. Ví dụ một module bổ sung entity provider hoặc processor cho Catalog.

Registration:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(
  import('@backstage/plugin-catalog-backend-module-example'),
);
~~~

Nếu chỉ gỡ module mở rộng:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend'));
~~~

Giữ plugin Catalog nền. Kiểm tra xem module có cung cấp processor, provider, action, route hoặc extension point mà workflow khác cần không.

### 5.4. Scheduled task và worker

Backend plugin có thể đăng ký scheduled task. Khi module/plugin không còn được khởi tạo, task runner tương ứng thường không được đăng ký ở lần khởi động mới. Tuy nhiên, cần kiểm tra:

- Task record còn trong database hay không.
- Có worker/service khác tiếp tục xử lý task không.
- Có job external được lên lịch trong hệ thống khác không.
- Có webhook hoặc queue subscription còn được cấu hình không.

Không xóa task table dùng chung của Scheduler chỉ để dọn một plugin. Dùng hướng dẫn của plugin hoặc Scheduler để xử lý record riêng nếu thật sự cần.

## 6. Gỡ cấu hình mà không làm hỏng integration dùng chung

Một plugin thường cần các key trong app-config.yaml, nhưng một số cấu hình lại dùng chung cho nhiều plugin.

### 6.1. Xóa config riêng của plugin

Ví dụ cấu hình riêng:

~~~yaml
example:
  baseUrl: https://example.internal
  apiToken: ${PLUGIN_TOKEN}
  projectKey: payments-api
~~~

Khi gỡ plugin, kiểm tra và xóa key chỉ phục vụ plugin đó khỏi:

- app-config.yaml.
- app-config.local.yaml.
- app-config.production.yaml.
- Secret manager references.
- Kubernetes ConfigMap/Secret.
- Helm values hoặc deployment manifest.
- CI/CD variables.
- Environment variables của backend.

Không để token không còn dùng tiếp tục được cấp hoặc rotate vô ích. Nhưng trước khi xóa secret, xác minh không có service hoặc plugin khác đang dùng cùng credential.

### 6.2. Không xóa shared integrations một cách máy móc

Ví dụ một GitHub integration có thể được dùng bởi:

- Catalog URL Reader.
- Scaffolder publish actions.
- GitHub authentication.
- Search collator.
- Plugin hiển thị repository metadata.

Gỡ một plugin GitHub-related không đồng nghĩa phải xóa toàn bộ integrations.github hoặc auth.providers.github.

Hãy xác định consumer còn lại. Chỉ xóa host entry, token hoặc OAuth app khi không còn chức năng nào sử dụng chúng và owner của credential đã xác nhận.

### 6.3. Proxy và backend base URL

Một số plugin gọi hệ thống ngoài qua proxy configuration:

~~~yaml
proxy:
  endpoints:
    /example-api:
      target: https://example.internal/api
      changeOrigin: true
~~~

Cấu hình proxy có thể được dùng bởi frontend app hoặc plugin khác. Trước khi xóa:

- Tìm nơi gọi proxy path.
- Kiểm tra API factory và environment config.
- Xác minh không còn app hoặc automation sử dụng path.
- Xóa route riêng của plugin sau khi consumer cuối cùng được gỡ.

### 6.4. Kiểm tra config schema

Backstage config có thể được cung cấp bởi package đã cài. Sau khi thay dependency, dùng lệnh sau để tạo tài liệu config của ứng dụng hiện tại:

~~~bash
yarn backstage-cli config:docs
~~~

So sánh output trước/sau để xác định key nào còn hợp lệ và key nào không còn được package nào khai báo. Không dựa vào việc backend vẫn khởi động để kết luận toàn bộ cấu hình đã sạch; một key thừa có thể không gây lỗi ngay.

## 7. Đánh giá Catalog metadata và annotation

Plugin có thể yêu cầu annotation trên Catalog entity để liên kết dữ liệu bên ngoài với Component, API hoặc Resource.

Ví dụ:

~~~yaml
metadata:
  annotations:
    example.org/project-key: payments-api
    github.com/project-slug: acme/payments-api
~~~

Khi gỡ plugin:

1. Tìm annotation key trong tất cả Catalog descriptors.
2. Xác định plugin nào đọc từng key.
3. Kiểm tra template hoặc automation có tạo annotation đó không.
4. Kiểm tra plugin khác có dùng cùng key không.
5. Xóa annotation chỉ khi không còn consumer và owner entity đồng ý.
6. Giữ lại metadata nghiệp vụ còn giá trị độc lập với plugin.

Một annotation có thể được sử dụng bởi plugin khác hoặc bởi quy trình CI bên ngoài. Không xóa chỉ vì prefix trông giống tên sản phẩm.

### 7.1. Catalog entity và dữ liệu nguồn

Gỡ plugin hiển thị dữ liệu SonarQube không có nghĩa phải xóa Component trong Catalog hoặc project SonarQube. Entity vẫn mô tả phần mềm và ownership. Project bên ngoài vẫn có thể được scanner hoặc pipeline sử dụng.

Nếu một plugin từng tạo Catalog entity, processor hoặc provider, cần xác định entity đó do plugin sở hữu hay do nguồn khác quản lý. Không xóa entity chỉ vì plugin frontend đã ngừng hiển thị nó.

### 7.2. Software Templates và Scaffolder actions

Plugin có thể đăng ký custom Scaffolder actions. Template YAML có thể gọi action bằng ID, ví dụ:

~~~yaml
steps:
  - id: createResource
    name: Tạo resource
    action: example:resource:create
~~~

Nếu gỡ package cung cấp action:

- Tìm tất cả template đang gọi action ID.
- Thay bằng action tương đương hoặc loại step.
- Cập nhật template documentation.
- Kiểm tra Software Template form và dry-run.
- Kiểm tra action có được gọi trong automation hoặc template repository khác không.

Nếu không xử lý, template vẫn có thể xuất hiện trong Catalog nhưng task thất bại khi action không còn được đăng ký.

## 8. Đánh giá dữ liệu còn lại sau khi gỡ

Gỡ package chỉ thay đổi phần mềm đang chạy. Dữ liệu có thể còn ở nhiều nơi.

| Nơi lưu dữ liệu | Ví dụ | Điều cần xác minh |
| --- | --- | --- |
| Backstage database | Plugin tables, migration metadata, cached records | Plugin có schema riêng không, retention yêu cầu gì? |
| Search engine | Documents do collator tạo, index theo document type | Có index hoặc document cũ cần rebuild/cleanup không? |
| Object storage | TechDocs site, report, attachment hoặc artifact | Bucket/prefix có còn consumer không? |
| Catalog | Annotation, entity, location, provider data | Entity do ai sở hữu và nguồn nào còn quản lý? |
| External tool | SonarQube project, GitHub App, webhook, OAuth app | Plugin có tạo tài nguyên hay chỉ đọc? |
| Cache | Redis, in-memory cache, CDN | TTL và invalidation ra sao? |
| Queue/event system | Subscription, topic, webhook delivery | Có consumer hoặc producer khác không? |
| Secret store | API token, client secret, service account | Credential có được dùng chung không? |

### 8.1. Database không tự xóa khi gỡ package

Backstage Database Service cung cấp database connection riêng theo plugin ID để tránh xung đột table giữa các plugin. Tuy nhiên, framework không tự quản lý toàn bộ schema migration và không tự suy ra rằng phải xóa dữ liệu khi package bị gỡ.

Do đó:

- Xác định plugin có gọi Database Service hay dùng database riêng không.
- Kiểm tra migration scripts và table prefix.
- Xác định dữ liệu có cần lưu để audit hoặc khôi phục không.
- Backup trước mọi thao tác xóa.
- Dùng migration/cleanup procedure được plugin hỗ trợ nếu có.
- Không drop shared database hoặc bảng chung chỉ vì một plugin đã bị gỡ.

Nếu cần xóa dữ liệu, tạo change riêng có review, backup và xác nhận owner. Không gộp thao tác xóa database vào một lệnh gỡ dependency không có khả năng rollback.

### 8.2. Search index và collator

Nếu plugin cung cấp Search collator, gỡ backend module sẽ dừng việc đăng ký collator ở các lần khởi động sau. Tuy nhiên, không nên giả định mọi Search engine tự xóa index cũ ngay khi collator biến mất.

Kiểm tra:

- Document type và index name mà collator đã tạo.
- Search engine đang dùng.
- Có collator khác dùng chung document type không.
- Kết quả cũ có còn xuất hiện không.
- Cách xóa/rebuild index theo engine và plugin version.
- Frontend result renderer có còn được đăng ký không.

Nếu Search index chỉ chứa dữ liệu do collator đã gỡ, lập kế hoạch cleanup hoặc rebuild theo hướng dẫn của engine. Không xóa index dùng chung của Catalog/TechDocs hoặc collator khác.

### 8.3. Object storage và TechDocs

Nếu plugin đã publish file hoặc report lên S3/GCS/Azure Blob, gỡ package không tự xóa bucket hay object. Xác minh prefix, retention, public/private access và consumer còn dùng.

Đối với TechDocs, một site được lưu trong storage có thể vẫn cần bởi Catalog entity dù một frontend extension cụ thể đã bị gỡ. Không xóa TechDocs bucket khi chỉ muốn ngừng một plugin hiển thị nội dung.

### 8.4. Tài nguyên ở hệ thống bên ngoài

Plugin có thể chỉ đọc dữ liệu hoặc có thể tạo tài nguyên. Phân biệt:

- **Read-only integration:** gỡ connector không làm thay đổi source system.
- **Managed integration:** plugin có thể tạo webhook, OAuth app, service account, subscription hoặc resource.
- **Provisioning workflow:** plugin có thể tạo cloud resource hoặc repository thông qua Scaffolder.

Chỉ dọn tài nguyên bên ngoài khi xác định được owner, tác động và retention. Gỡ Backstage plugin không tự thu hồi GitHub App, webhook, SonarQube project hoặc cloud resource.

## 9. Kiểm tra dependency còn lại

Sau khi tháo registration, hãy kiểm tra workspace graph.

### 9.1. Gỡ đúng workspace

Ví dụ package frontend nằm trong packages/app và backend nằm trong packages/backend:

~~~bash
yarn --cwd packages/app remove @backstage/plugin-example
yarn --cwd packages/backend remove @backstage/plugin-example-backend
~~~

Nếu package được khai báo trong workspace khác, dùng đúng workspace đó. Không xóa dependency ở root package.json nếu package thực tế được quản lý trong packages/app hoặc packages/backend.

### 9.2. Giữ shared library còn được sử dụng

Giả sử plugin A và plugin B cùng import package common. Khi gỡ plugin A, package common vẫn cần cho plugin B.

Trước khi remove:

- Tìm import trong toàn bộ workspace.
- Kiểm tra package.json của từng workspace.
- Kiểm tra peerDependencies và transitive dependencies.
- Kiểm tra custom plugin nội bộ.
- Kiểm tra test, build scripts và generated code.

Không xóa package chỉ vì nó có tên giống plugin đã gỡ.

### 9.3. Local workspace package

Nếu plugin là package nội bộ trong plugins/example:

- Gỡ import/registration và dependency trước.
- Xác nhận không còn package nào phụ thuộc.
- Kiểm tra workspace glob trong root package.json.
- Chỉ xóa thư mục package nếu tổ chức quyết định retire source code.
- Giữ repository history hoặc tag nếu cần audit và rollback.

Không xóa package source chỉ vì production không còn cài package. Có thể nhóm muốn giữ code để tái sử dụng hoặc tham khảo.

## 10. Quy trình gỡ plugin có kiểm soát

Một quy trình thực tế cho DEVOPS_BACKSTAGE:

### Bước 1 — Ghi nhận lý do và owner

Ghi plugin cần gỡ, lý do, người sử dụng, owner kỹ thuật và ngày dự kiến. Xác định thay thế nếu plugin đang cung cấp chức năng quan trọng.

### Bước 2 — Lập dependency inventory

Liệt kê frontend/backend package, module, API factory, route, extension, config, permission, annotation, template action, scheduled task và external resource.

### Bước 3 — Thử disable

Tắt page/card/tab bằng extension config hoặc bỏ hiển thị khỏi entity page trong môi trường staging. Theo dõi phản hồi và kiểm tra consumer.

### Bước 4 — Gỡ frontend wiring

Xóa dependency và registration tương ứng. Kiểm tra route, navigation, API factory, entity content, extension config và external route bindings.

### Bước 5 — Gỡ backend wiring

Xóa backend module/plugin registration, package dependency, endpoint, scheduled task, config và permission không còn dùng.

### Bước 6 — Làm sạch metadata và template

Rà soát annotation, Catalog descriptor, Scaffolder template, Search result renderer, permission policy và tài liệu hướng dẫn.

### Bước 7 — Đánh giá dữ liệu

Inventory database, Search index, object storage, cache, queue, secret và tài nguyên ngoài. Quyết định giữ, archive hay xóa theo retention policy.

### Bước 8 — Cài dependency và build

Chạy Yarn install để cập nhật lockfile. Sau đó build frontend/backend và chạy test phù hợp.

### Bước 9 — Kiểm thử staging

Xác minh app khởi động, Catalog entity page, Search, Scaffolder, auth, API và các plugin consumer vẫn hoạt động.

### Bước 10 — Triển khai và theo dõi

Deploy theo quy trình release. Theo dõi backend startup, route errors, API 404, log permission, task failures và feedback của owner.

### Bước 11 — Cleanup sau khi ổn định

Chỉ dọn database/index/object storage/secret sau khi đã xác nhận không còn consumer và retention cho phép. Thực hiện qua change riêng có backup và rollback plan.

## 11. Ví dụ gỡ một plugin SonarQube khỏi DEVOPS_BACKSTAGE

Giả sử tổ chức thay SonarQube bằng một nền tảng code quality khác và muốn gỡ plugin SonarQube cũ.

### 11.1. Inventory

Tìm:

- Frontend package SonarQube.
- Backend package SonarQube.
- EntitySonarQubeCard và predicate.
- Annotation sonarqube.org/project-key.
- Config baseUrl, apiKey và authType.
- Secret SONARQUBE_API_KEY.
- SonarQube API proxy hoặc custom API factory.
- Tests, documentation và dashboard link.

### 11.2. Gỡ frontend

Xóa card khỏi EntityPage hoặc gỡ frontend plugin dependency theo frontend system đang dùng. Nếu dùng feature discovery, xóa dependency khỏi packages/app. Nếu dùng legacy App.tsx, xóa import, EntitySwitch và card JSX.

### 11.3. Gỡ backend

Xóa backend module registration và package dependency. Nếu có backend plugin custom do tổ chức tự viết để gọi SonarQube, kiểm tra endpoint và các consumer khác trước khi xóa.

### 11.4. Dọn config và metadata

Xóa cấu hình SonarQube khỏi các môi trường Backstage sau khi xác nhận không còn consumer. Xóa token khỏi secret store nếu token chỉ dành cho integration đã nghỉ.

Tìm annotation project key trong Catalog descriptors. Nếu nền tảng code quality mới không dùng annotation đó, xóa sau khi owner xác nhận. Nếu dữ liệu vẫn cần cho báo cáo khác, giữ metadata theo quy ước phù hợp.

### 11.5. Giữ source data và audit

Không xóa SonarQube project hoặc lịch sử analysis chỉ vì Backstage không còn hiển thị. Source system có thể còn được CI, audit hoặc nhóm chất lượng dùng. Việc retire project thuộc quy trình riêng của owner SonarQube.

## 12. Kiểm thử sau khi gỡ

### 12.1. Build và static checks

Tùy scripts của monorepo, chạy:

~~~bash
yarn install
yarn tsc
yarn build:app
yarn build:backend
~~~

Một số repository có thể dùng script build khác hoặc chạy package-level. Hãy kiểm tra scripts thực tế trong root package.json và workspace trước khi chạy.

Build pass chỉ chứng minh code compile theo dependency graph hiện tại. Cần thêm runtime checks để xác minh registration và behavior.

### 12.2. Kiểm tra frontend

- Page của plugin không còn trong navigation.
- Route cũ trả về trang not found hoặc redirect có chủ đích.
- Entity page không còn tab/card plugin.
- Không có React runtime error hoặc extension resolution error.
- Không còn API factory bị thiếu dependency.
- Các plugin khác vẫn hiển thị đúng.

### 12.3. Kiểm tra backend

- Backend khởi động thành công.
- Endpoint của plugin đã gỡ không còn được mount.
- Scheduled task của plugin không còn được đăng ký.
- Plugin khác không bị thiếu extension point/module.
- Không còn lỗi config schema do key thừa hoặc sai.
- Database plugin khác vẫn hoạt động.

### 12.4. Kiểm tra chức năng liên quan

Đối với DEVOPS_BACKSTAGE, cần kiểm tra tối thiểu:

- Catalog index và entity detail.
- TechDocs reader.
- Search results.
- Scaffolder templates và actions.
- Authentication và permission.
- GitHub/SCM integration.
- Plugin khác dùng chung API hoặc config.
- CI/CD workflow có gọi endpoint/plugin đã gỡ không.

### 12.5. Kiểm tra dữ liệu tồn lưu

Dùng báo cáo hoặc query read-only để xác nhận:

- Plugin-specific tables còn hay không.
- Search index còn document type cũ không.
- Object storage còn prefix cũ không.
- Secret đã được thu hồi đúng chưa.
- External webhook/OAuth app còn hoạt động không.
- Catalog annotation còn tồn tại ở entity nào.

Không chạy câu lệnh DELETE/DROP chỉ để xác nhận dữ liệu. Dùng inventory/read-only inspection trước.

## 13. Rollback khi gỡ plugin gây lỗi

Một thay đổi gỡ plugin vẫn cần rollback plan, đặc biệt khi plugin có consumer chưa được phát hiện.

Các tình huống thường gặp:

| Lỗi sau deploy | Nguyên nhân | Hướng rollback |
| --- | --- | --- |
| Backend không khởi động | Gỡ module nhưng plugin khác còn phụ thuộc extension point | Khôi phục dependency và registration |
| Frontend build fail | Còn import API/component của package đã xóa | Khôi phục package tạm thời hoặc gỡ đúng consumer |
| Entity page bị lỗi | Component hoặc predicate còn tham chiếu plugin | Khôi phục package và wiring, sau đó xử lý consumer |
| Search kết quả sai | Custom result item/collator bị gỡ không đồng bộ | Khôi phục module hoặc hoàn tất cleanup index theo kế hoạch |
| Scaffolder task thất bại | Template còn gọi action đã gỡ | Khôi phục action hoặc cập nhật template tương thích |
| API 404 | Một integration khác còn gọi endpoint cũ | Khôi phục backend route hoặc migrate consumer |
| Data không đọc được | Đã xóa database/object trước khi xác minh | Khôi phục backup theo quy trình dữ liệu |

Nên giữ một commit hoặc release có thể khôi phục dependency, registration và config. Nếu dữ liệu đã bị xóa, rollback code không đủ; cần backup và quy trình restore tương ứng.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Plugin vẫn xuất hiện sau khi xóa import | Feature discovery vẫn thấy package trong dependencies | Kiểm tra packages/app/package.json và app.packages |
| Page biến mất nhưng backend vẫn chạy | Chỉ gỡ frontend | Gỡ backend registration/package nếu không còn consumer |
| Build báo module not found | Còn import hoặc package dependency bị gỡ quá sớm | Tìm toàn workspace và khôi phục dependency cần thiết |
| Route cũ vẫn truy cập được | Route được khai báo ở file khác hoặc redirect | Tìm FlatRoutes, route refs và app/routes |
| Extension config không còn tác dụng | Plugin package đã gỡ hoặc extension ID sai | Xóa config cũ và kiểm tra app config |
| Backend không khởi động | Module khác còn cần extension point đã gỡ | Khôi phục module hoặc gỡ/migrate consumer |
| Plugin config key vẫn tồn tại | Chưa dọn app-config theo môi trường | Rà soát app-config.* và config docs |
| Catalog entity còn annotation cũ | Plugin không tự sửa descriptor | Kiểm tra consumer rồi cập nhật Catalog source |
| Scaffolder template thất bại | Action ID thuộc plugin đã gỡ | Tìm action ID trong template repositories |
| Search vẫn trả kết quả cũ | Index không tự cleanup theo package removal | Kiểm tra document type và rebuild/cleanup có kiểm soát |
| Database vẫn có table | Gỡ package không chạy cleanup migration | Kiểm tra plugin migration và retention policy |
| External webhook vẫn gửi event | Plugin chỉ là consumer; webhook được quản lý ngoài Backstage | Xác định owner và thu hồi theo quy trình source system |
| Token vẫn còn trong secret store | Secret có thể được dùng bởi integration khác | Kiểm tra consumer trước khi revoke |
| Plugin khác bị lỗi | Shared API/common package/config bị gỡ | Kiểm tra dependency graph và khôi phục shared dependency |

### 14.1. Plugin vẫn xuất hiện dù đã xóa registration

Với frontend system mới, kiểm tra feature discovery. Nếu packages/app vẫn phụ thuộc package, app có thể tự phát hiện và cài plugin.

Với manual installation, kiểm tra features array. Với legacy app, kiểm tra App.tsx, routes và EntityPage.

### 14.2. Backend lỗi sau khi gỡ module

Module có thể cung cấp extension point hoặc service mà plugin khác sử dụng. Đọc dependency declaration của module consumer và kiểm tra backend startup log. Nếu một plugin vẫn yêu cầu module đó, phải giữ module hoặc thay thế extension tương ứng trước khi gỡ.

### 14.3. Dữ liệu cũ còn trong Search

Xác định engine, document type và collator đã tạo dữ liệu. Việc gỡ frontend result item chỉ đổi cách hiển thị; nó không xóa documents khỏi index. Dùng hướng dẫn cleanup/reindex riêng của engine sau khi xác nhận index không còn được consumer khác sử dụng.

## 15. Checklist production

- [ ] Có lý do gỡ plugin và owner xác nhận.
- [ ] Xác định plugin package, module và shared libraries.
- [ ] Lập danh sách frontend/backend registration.
- [ ] Tìm route, entity tab/card, API factory và route references.
- [ ] Kiểm tra feature discovery và manual feature list.
- [ ] Kiểm tra backend.add registration hoặc legacy plugin setup.
- [ ] Kiểm tra Scaffolder actions, templates, Catalog processors/providers và Search collators.
- [ ] Kiểm tra permission definitions và policy rules.
- [ ] Rà soát app-config ở mọi môi trường.
- [ ] Xác minh integration/credential có được plugin khác dùng không.
- [ ] Kiểm tra annotation và Catalog metadata.
- [ ] Inventory database, Search index, object storage, cache, queue và external resources.
- [ ] Backup trước cleanup dữ liệu.
- [ ] Gỡ package khỏi đúng Yarn workspace.
- [ ] Chạy install, typecheck, app/backend build và test phù hợp.
- [ ] Kiểm thử Catalog, TechDocs, Search, Scaffolder, auth và plugin consumer.
- [ ] Xác nhận backend endpoint/route cũ không còn được gọi.
- [ ] Có release/commit rollback được.
- [ ] Data cleanup được review riêng theo retention policy.
- [ ] Thu hồi secret và external integration sau khi xác minh không còn consumer.

## 16. Bài tập thực hành cho DEVOPS_BACKSTAGE

Platform team quyết định ngừng plugin quản lý quality cũ và thay bằng một giải pháp khác. Plugin cũ gồm frontend card, backend API, annotation trên Component và một token service account.

Hãy lập kế hoạch gỡ trong môi trường staging:

1. Xác định package frontend, backend và shared library.
2. Tìm mọi import, registration, route, API factory và extension config.
3. Xác định plugin có backend module, scheduled task hoặc permission riêng không.
4. Tìm annotation trong các Component và kiểm tra template có tự sinh annotation không.
5. Kiểm tra GitHub/SCM integration hoặc proxy có được plugin khác dùng không.
6. Disable card trong staging và lấy phản hồi từ owner.
7. Gỡ frontend dependency và wiring.
8. Gỡ backend registration/package và config riêng.
9. Kiểm tra plugin có database table, Search index hoặc object storage data không.
10. Xác định quality platform cũ có còn được CI hoặc audit sử dụng không.
11. Build và test Backstage.
12. Kiểm thử Catalog, TechDocs, Search, Scaffolder và các plugin consumer.
13. Tạo rollback plan.
14. Chỉ sau khi staging ổn định mới lập change riêng để archive hoặc xóa dữ liệu tồn lưu theo retention policy.

**Gợi ý đối chiếu:**

- Với feature discovery, dependency trong packages/app có thể tự động đăng ký frontend plugin.
- Extension false chỉ disable extension; package vẫn còn.
- Backend plugin và backend module cần được tháo riêng.
- Không xóa shared integration hoặc common package nếu còn consumer.
- Gỡ package không tự xóa database schema, Search index hay external resource.
- Annotation chỉ được xóa khi không còn plugin/automation sử dụng.
- Kiểm tra API factory, Scaffolder action và permission policy để tránh lỗi runtime.
- Giữ backup và rollback path trước khi cleanup dữ liệu.

## 17. Ghi nhớ

- Disable extension, uninstall package và data cleanup là ba thao tác khác nhau.
- Frontend system mới có thể tự phát hiện plugin từ dependencies khi bật feature discovery.
- App legacy cần tháo import, route, entity tab/card và API factory.
- Backend plugin/module có registration và dependency riêng.
- Config, permission, proxy, annotation và Scaffolder action đều có thể còn tham chiếu plugin đã gỡ.
- Shared integration và shared library chỉ được gỡ khi không còn consumer.
- Backstage Database Service không tự xóa schema/dữ liệu khi package bị gỡ.
- Search index và object storage có thể còn dữ liệu sau khi plugin ngừng chạy.
- Tài nguyên ở GitHub, SonarQube, cloud hoặc hệ thống billing không tự bị xóa.
- Kiểm thử build, runtime và consumer sau khi gỡ.
- Data cleanup phải có owner, backup, retention policy và rollback riêng.
- Gỡ plugin thành công nghĩa là ứng dụng không còn phụ thuộc vào plugin đó và các chức năng còn lại vẫn hoạt động đúng.

## Tài liệu tham khảo

1. [Backstage — Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/) — dependency, feature discovery, include/exclude và manual installation.
2. [Backstage — Configuring Extensions](https://backstage.io/docs/frontend-system/building-apps/configuring-extensions/) — cấu hình extension trong app-config.
3. [Backstage — Migrating Apps](https://backstage.io/docs/frontend-system/building-apps/migrating/) — gỡ legacy routes, page imports, route wiring và kiểm tra consumer trước khi xóa.
4. [Backstage — Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/) — backend plugin, module và registration.
5. [Backstage — Backend Plugin Database](https://backstage.io/docs/backend-system/core-services/database/) — database service, database scope theo plugin và migration.
6. [Backstage — Writing Configuration Files](https://backstage.io/docs/conf/writing/) — app-config, config theo package và lệnh config:docs.
7. [Backstage — App Built-in Extensions](https://backstage.io/docs/frontend-system/building-apps/built-in-extensions/) — disable extension và các phụ thuộc liên quan.
8. [Backstage — Backend Plugin System](https://backstage.io/docs/backend-system/) — backend packages, plugins, modules và services.
9. [Yarn — Workspaces](https://yarnpkg.com/features/workspaces) — dependency được quản lý theo workspace trong monorepo.
10. [Yarn — CLI remove](https://yarnpkg.com/cli/remove) — xóa dependency khỏi project/workspace.
