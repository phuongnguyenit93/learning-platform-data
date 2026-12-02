# Lựa chọn phạm vi tùy biến ứng dụng thay vì sửa lõi Backstage

## Mục tiêu học tập

Sau bài học thuộc chương **Kiến trúc** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Phân biệt phần **Backstage core**, **ứng dụng Backstage của tổ chức**, **plugin**, **backend module** và **extension point** để xác định nơi sở hữu thay đổi.
2. Chọn cơ chế tùy biến có phạm vi nhỏ nhất đáp ứng yêu cầu: cấu hình, nội dung Catalog/TechDocs/Template, ghép plugin tại app, frontend extension, backend module hoặc plugin riêng.
3. Phân tích vì sao sửa trực tiếp mã lõi hay fork Backstage làm tăng chi phí nâng cấp, kiểm thử và bảo trì.
4. Áp dụng một quy trình ra quyết định cho các yêu cầu như đổi giao diện, bổ sung nguồn Catalog, tạo Scaffolder action, tích hợp DevOps, quản lý danh tính và phân quyền.
5. Thiết lập tiêu chí đánh giá và kiểm thử để tùy biến vẫn an toàn, dễ nâng cấp và có người chịu trách nhiệm.

## 1. Vì sao phải chọn đúng nơi tùy biến?

Một tổ chức xây dựng cổng thông tin lập trình viên bằng **Backstage**. Portal sử dụng **Software Catalog** để tra cứu phần mềm và metadata sở hữu, **Software Templates** để tạo dịch vụ theo mẫu, **TechDocs** để phổ biến tài liệu, cùng các plugin tích hợp CI/CD, quan sát hệ thống và quản lý danh tính. Sớm hay muộn, tổ chức sẽ muốn thay đổi những gì Backstage cung cấp sẵn.

Ví dụ, nhóm platform nhận được những yêu cầu sau:

- Đổi tên hiển thị portal thành “Engineering Hub”, thêm màu sắc thương hiệu.
- Hiển thị một thẻ “Build gần nhất” trên trang Component.
- Đồng bộ người dùng và nhóm từ một nguồn nhân sự nội bộ.
- Thêm bước kiểm tra chuẩn đặt tên vào Software Template.
- Thêm trang phê duyệt cấp môi trường staging.
- Ẩn chức năng nguy hiểm theo quyền thực tế của người dùng.

Một cách tiếp cận dễ gây nợ kỹ thuật là mở mã nguồn package trong `node_modules`, sửa file của plugin chuẩn, hoặc duy trì một fork của toàn bộ Backstage. Ban đầu cách này có thể cho kết quả nhanh, nhưng khi nâng cấp phiên bản sẽ phải giải quyết lại thay đổi nội bộ, xung đột dependency và các giả định khác của framework.

Kiến trúc Backstage đã có nhiều **điểm mở rộng có chủ đích**. Bài học này tập trung chọn đúng điểm mở rộng, tức là giải quyết yêu cầu ở **lớp mà đội ứng dụng có quyền sở hữu**, và chỉ cân nhắc thay đổi upstream khi đã xác minh API được hỗ trợ không đáp ứng.

**Nguyên tắc vận hành:** ưu tiên giải pháp giải quyết đúng yêu cầu với phạm vi chỉnh sửa nhỏ, có hợp đồng rõ, kiểm thử được và không phụ thuộc vào chi tiết triển khai nội bộ của Backstage.

## 2. Xác định ranh giới: core, app, plugin và hệ thống bên ngoài

Theo kiến trúc Backstage, có ba lớp khái niệm quan trọng:

| Lớp | Ai thường phát triển/sở hữu? | Trách nhiệm | Có nên sửa trực tiếp để cá nhân hóa portal? |
| --- | --- | --- | --- |
| **Core** | Dự án Backstage upstream | Nền tảng frontend/backend, API chung, các thư viện và cơ chế mở rộng | Thường không; sử dụng API/extension được công bố |
| **App** | Đội platform của tổ chức | Ghép các plugin, cấu hình triển khai, thương hiệu, route, quyền, theme và những integration | Có; đây là nơi tùy biến portal cho tổ chức |
| **Plugins, modules** | Backstage, cộng đồng hoặc đội nội bộ | Cung cấp tính năng và điểm nối cụ thể: Catalog, Scaffolder, TechDocs, CI, CD... | Có; cài, cấu hình, mở rộng hoặc viết package nội bộ |
| **Hệ thống DevOps bên ngoài** | Nhóm sở hữu Git/CI/CD/IAM/Cloud/Kubernetes | Nguồn dữ liệu và thao tác thực tế | Tích hợp qua API có kiểm soát; thay đổi hệ thống nguồn theo trách nhiệm của nó |

“Không sửa core” **không đồng nghĩa không được viết mã**. Thực tế, một portal hữu ích có thể cần nhiều mã riêng: frontend plugin, backend module, policy, template action, API client hoặc một backend plugin hoàn toàn mới. Điểm khác biệt là mã riêng sống trong package do tổ chức sở hữu và kết nối với Backstage qua giao diện mở rộng được hỗ trợ.

### 2.1. Mô hình kiến trúc đề xuất

~~~mermaid
flowchart TB
  A["Yêu cầu riêng của tổ chức"] --> B["Backstage App<br/>config / composition / UI branding"]
  B --> C["Plugin & extensions<br/>Catalog, Templates, TechDocs, custom plugin"]
  C --> D["Backstage Core APIs<br/>Frontend, Backend, Services"]
  C --> E["Backend modules<br/>Extension points"]
  E --> D
  C --> F["Git / CI / CD / IAM / Cloud / Kubernetes"]
  E --> F

  style D fill:#e8edf3,stroke:#687a8d,color:#202a35
~~~

Sơ đồ thể hiện **quan hệ phụ thuộc**. App lựa chọn và ghép plugin; plugin, extension và module sử dụng API nền tảng; các integration gọi hệ thống DevOps. Vì các điểm mở rộng là hợp đồng công khai, mã của tổ chức không cần nhúng vào implementation của core. Tùy phiên bản Backstage, frontend mới và frontend legacy có cách ghép plugin khác nhau; luôn xem mã khởi tạo app và tài liệu khớp với phiên bản đang dùng trước khi áp dụng cú pháp.

### 2.2. Đặt câu hỏi “ai sở hữu sự thay đổi?”

Với yêu cầu “trang Component phải hiển thị phiên bản đang chạy”, hãy tách:

- **Catalog metadata:** định danh Component và chủ sở hữu; không phải nguồn sự thật về phiên bản runtime.
- **Portal UI:** quyết định vị trí và cách trình bày thông tin.
- **Backend integration/API client:** lấy dữ liệu từ nguồn tin cậy, kiểm tra quyền.
- **CD/runtime:** giữ trạng thái thực tế của phiên bản triển khai.

Nếu cố nhét trạng thái runtime vào lõi Catalog bằng cách sửa processor mặc định, bạn vừa tăng phạm vi thay đổi vừa tạo nguy cơ dữ liệu stale. Thường hợp lý hơn là dùng plugin/card lấy thông tin từ CD/Kubernetes và gắn vào trang Component theo entity hiện tại.

## 3. Thang lựa chọn: từ tùy biến nhẹ đến sở hữu mã lớn

Không phải mọi mức dưới đây đều tuyến tính: mức cần chọn phụ thuộc **loại thay đổi** (nội dung, giao diện, workflow, backend hay hạ tầng). Tuy nhiên, đây là thứ tự hữu ích để tìm phương án trước khi nghĩ đến fork:

| Cấp | Cơ chế | Dùng khi nào? | Mức sở hữu/bảo trì |
| --- | --- | --- | --- |
| 1 | **Cấu hình công khai** của app/plugin | URL, tích hợp, provider, tên portal, bật/tắt tính năng được hỗ trợ | Thấp |
| 2 | **Dữ liệu và nội dung** | `catalog-info.yaml`, annotations, owner, Software Templates, TechDocs | Thấp; cần quản trị dữ liệu |
| 3 | **Ghép các plugin/feature sẵn có** | Thêm trang, card, integration, route hoặc module chính thức | Thấp đến trung bình |
| 4 | **Frontend extension/override** | Thay theme, điều chỉnh layout, card hoặc hành vi UI qua API hỗ trợ | Trung bình |
| 5 | **Backend module qua extension point** | Catalog Entity Provider/Processor, Scaffolder action, search collator, integration tùy chỉnh được plugin hỗ trợ | Trung bình |
| 6 | **Plugin hoặc service riêng** | Một năng lực nghiệp vụ mới có UI/API/dữ liệu/vòng đời riêng | Trung bình đến cao |
| 7 | **Thay core service hoặc extension rộng** | Cần thay cơ chế chung đã có API override được hỗ trợ | Cao; ảnh hưởng nhiều plugin |
| 8 | **Fork/patch upstream core** | Không có điểm mở rộng phù hợp; bug/thiếu năng lực thật sự ở framework | Rất cao; phương án cuối cùng |

Một chức năng có thể kết hợp nhiều cấp. Ví dụ, “tự tạo repository nội bộ” có thể dùng Software Template (cấp 2), custom action trong backend module (cấp 5), API provisioning nội bộ (cấp 6, ngoài Backstage) và card hiển thị kết quả (cấp 4). Điều quan trọng là từng phần được đặt ở điểm sở hữu đúng và có thể nâng cấp độc lập.

### Dấu hiệu phương án đang quá lớn

- Một yêu cầu đổi nhãn giao diện kéo theo sửa mã nguồn Catalog backend.
- Một plugin có nhu cầu cá nhân hóa cục bộ lại yêu cầu thay toàn bộ auth service.
- Một trang muốn hiển thị số build phải sửa schema lõi hoặc ghi thêm trường runtime trong mỗi entity.
- Một lần bổ sung action Template phải duy trì bản fork của Scaffolder.
- Tổ chức phải sao chép file từ `node_modules/@backstage/...` vào source rồi sửa trực tiếp.

Những dấu hiệu ấy là lý do để quay lại kiểm tra API cấu hình, extension points hoặc mô hình plugin.

## 4. Quy trình quyết định có thể áp dụng lại

~~~mermaid
flowchart TD
  Q["Yêu cầu tùy biến"] --> C{"Có tùy chọn cấu hình<br/>hoặc nội dung sẵn có?"}
  C -- "Có" --> A["Sửa config / metadata / template / docs"]
  C -- "Không" --> P{"Đã có plugin/module<br/>hỗ trợ?"}
  P -- "Có" --> I["Cài và cấu hình plugin/module"]
  P -- "Không" --> U{"Chỉ thay giao diện<br/>hoặc composition?"}
  U -- "Có" --> F["Frontend extension / override"]
  U -- "Không" --> X{"Plugin hiện có công bố<br/>extension point phù hợp?"}
  X -- "Có" --> M["Backend module"]
  X -- "Không" --> N{"Là tính năng độc lập<br/>có thể bọc bằng API/plugin?"}
  N -- "Có" --> G["Custom plugin / adapter / service"]
  N -- "Không" --> R["Đề xuất upstream API/issue<br/>đánh giá fork có kiểm soát"]
~~~

Cần đọc sơ đồ theo trách nhiệm:

1. **Xác định kết quả mong đợi và nguồn dữ liệu:** đổi cách hiển thị hay đổi hành vi xử lý? Ai trả lời đúng khi dữ liệu bất nhất?
2. **Kiểm tra khả năng sẵn có:** plugin hiện tại có config, extension input, hook, backend module hoặc integration không?
3. **Chọn nơi thay đổi nhỏ nhất:** một template sửa trong repo tài liệu hay một action backend mới? Một card frontend hay một API mới?
4. **Kiểm tra ranh giới bảo mật:** token ở đâu, ai xác thực và ai phê duyệt tác vụ?
5. **Đo giá bảo trì:** mã do ta sở hữu, số package liên quan, độ ổn định API, tác động khi nâng cấp.
6. **Ghi lại quyết định và cách chứng minh:** tình huống thành công, thất bại, rollback và cách kiểm thử.

**Không nên mặc định tạo custom plugin cho mọi yêu cầu.** Nếu plugin hiện có đã có extension input hoặc extension point, dùng nó giúp giảm số phần cần tự phát triển.

## 5. Tùy biến cấu hình và nội dung trước

### 5.1. App configuration

Backstage sử dụng các file cấu hình như `app-config.yaml` và các cấu hình môi trường. Ví dụ đơn giản cho portal:

~~~yaml
app:
  title: Engineering Hub
  baseUrl: https://developer.example.com

organization:
  name: Example Engineering

backend:
  baseUrl: https://developer.example.com
~~~

Đây là **ví dụ về phạm vi cấu hình**, không phải cấu hình triển khai production hoàn chỉnh. URL frontend/backend phải phù hợp với cách tổ chức reverse proxy và triển khai thực tế. Các plugin có khóa cấu hình riêng; chỉ dùng khóa theo schema của phiên bản đã cài.

Nếu yêu cầu chỉ là “đổi tên hiển thị”, việc chỉnh `app.title` thích hợp hơn việc sửa UI core. Tuy nhiên, thay logo hoặc theme đặc thù có thể cần frontend extension/theme override; không nên suy luận rằng mọi chi tiết giao diện đều có khóa YAML.

**Lưu ý bảo mật:** Backstage phân biệt cấu hình chỉ dành cho backend và cấu hình có thể xuất hiện ở frontend. Không coi file YAML là nơi an toàn để hard-code access token. Dùng cơ chế secret/biến môi trường phù hợp, giới hạn quyền và kiểm tra cấu hình nào có thể lộ tới trình duyệt.

### 5.2. Metadata của Software Catalog

Với yêu cầu “mỗi dịch vụ phải hiện owner và link pipeline”, trước tiên xem liệu mô hình entity và annotation đã đủ biểu diễn thông tin chưa.

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: API xử lý thanh toán
  annotations:
    example.com/ci-project: "payments/payment-api"
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: commerce
~~~

Ví dụ này chỉ minh họa khóa annotation do tổ chức kiểm soát; phải có integration/plugin biết đọc `example.com/ci-project` thì link pipeline mới xuất hiện. Không nên dùng tiền tố `backstage.io/` cho annotation tự đặt vì thuộc namespace của Backstage. `spec.owner` là **metadata sở hữu**, không phải quyết định ủy quyền deploy.

Nếu muốn bổ sung nguồn entity từ Git provider, hệ thống CMDB hay đồng bộ nhóm, hãy cân nhắc **Catalog Entity Provider** hoặc **Processor** được đăng ký qua backend module trước khi nghĩ đến thay schema hoặc xử lý lõi. Các thay đổi quy tắc validation cơ bản của core entity có rủi ro ảnh hưởng nhiều plugin; tài liệu Backstage khuyến nghị thận trọng khi nới hoặc thay quy tắc này.

### 5.3. Templates và TechDocs

Với yêu cầu “mọi dịch vụ Spring Boot phải có Dockerfile và pipeline CI chuẩn”, bạn có thể chỉnh skeleton và các bước trong Software Template thay vì sửa Scaffolder engine. Với yêu cầu “bổ sung runbook khi có sự cố”, đưa tài liệu vào repo và cấu hình TechDocs xuất bản.

Các thay đổi này có lợi thế: dễ review bằng pull request, có thể version cùng repo, rollback rõ ràng và không làm thay đổi cơ chế chung của Backstage.

Chỉ khi action dựng sẵn không làm được thao tác cần thiết (ví dụ API cấp namespace nội bộ có hợp đồng riêng), mới cần phát triển **custom Scaffolder action** và đăng ký nó qua backend module.

## 6. Tùy biến frontend: trang, route, theme và extension

Backstage có kiến trúc frontend mới xây trên **extensions**, **extension blueprints**, **utility APIs**, **route bindings** và **extension overrides**. Ứng dụng của tổ chức ghép các extension để tạo thành cây giao diện. Đây là phạm vi phù hợp khi thay đổi cách hiển thị hoặc luồng tương tác.

| Yêu cầu | Phương án thường hợp lý |
| --- | --- |
| Thêm trang giới thiệu nền tảng | Trang/extension trong app hoặc frontend plugin |
| Hiển thị card trạng thái CI trên trang Component | Sử dụng plugin CI hỗ trợ sẵn; cấu hình extension/input hoặc card theo entity |
| Thay theme, menu hoặc cấu trúc trang | App customization, frontend extension hoặc override |
| Thay client API dùng chung | Override implementation của Utility API qua điểm mở rộng được hỗ trợ |
| Một tính năng hoàn toàn mới có màn hình riêng | Tạo frontend plugin; có backend plugin nếu cần xử lý phía máy chủ |

Trong frontend mới, tài liệu Backstage hướng đến cách cài plugin/feature và tùy chỉnh extension thông qua cấu hình hoặc override. App sẽ ghép chúng thay vì phải chèn tất cả thay đổi vào một file `App.tsx` lớn.

Ví dụ cấu trúc minh họa cài một plugin địa phương vào frontend theo mẫu `createApp`:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import { teamDashboardPlugin } from './plugins/teamDashboard';

// Tính năng cục bộ có thể được đăng ký rõ ràng với app.
// Các plugin khác có thể được phát hiện tự động theo cấu hình.
const app = createApp({
  features: [teamDashboardPlugin],
});

export default app.createRoot();
~~~

Trong ví dụ, `teamDashboardPlugin` là plugin giả định do tổ chức tự tạo, không phải package sẵn có của Backstage. Cách tạo và export plugin này phải theo **frontend system** của phiên bản thực tế. Với ứng dụng frontend legacy, phương án có thể là ghép route, API và component trong `App.tsx` hoặc các file app tương ứng; không sao chép mù quáng ví dụ của kiến trúc mới sang ứng dụng cũ.

### Khi nào dùng extension override?

Sử dụng override khi extension có sẵn chưa cung cấp đủ cấu hình hoặc input cho thay đổi cần thiết, và API override có thể giải quyết trong phạm vi nhỏ. Override có thể điều chỉnh factory, input hoặc đầu ra của extension thay vì sao chép cả implementation plugin.

Trước khi override:

- Xác minh ID, input, output và khả năng thay thế của extension trên **phiên bản đang chạy**.
- Giữ nguyên hành vi gốc nếu chỉ cần bổ sung một card hoặc wrapper.
- Kiểm thử routing, accessibility, phân quyền, khả năng tương tác với plugin khác.
- Ghi rõ lý do override để lần nâng cấp sau có thể bỏ nó khi upstream đã hỗ trợ nhu cầu.

Override là API công khai hữu ích nhưng vẫn tạo trách nhiệm tương thích; vì thế nếu thay đổi đơn giản đã được hỗ trợ bằng cấu hình, cấu hình thường tốt hơn.

## 7. Tùy biến backend: module và extension point

Backend mới của Backstage tổ chức chức năng theo **backend plugins**, **modules** và **core services**.

- **Plugin** cung cấp tính năng backend độc lập, chẳng hạn Catalog hay Scaffolder.
- **Module** mở rộng **một plugin mục tiêu** (hoặc module cùng phạm vi được hỗ trợ) thông qua **extension points**. Nó được cài cùng backend instance với plugin cần mở rộng.
- **Extension point** là giao diện mà plugin công bố để nhận thêm provider, processor, action hoặc tùy chỉnh khác.
- **Core services** cung cấp logging, config, database, HTTP router, authentication và năng lực dùng chung; override service có phạm vi ảnh hưởng rộng hơn module tính năng.

Các module được khởi tạo trước plugin đích để đăng ký điểm mở rộng ở giai đoạn startup. Không nên thiết kế extension point như API cập nhật động tùy ý sau khi plugin đã khởi động, trừ khi hợp đồng cụ thể cho phép điều đó.

### 7.1. Ví dụ: bổ sung Scaffolder action mà không sửa Scaffolder

Giả sử team platform muốn có action `company:name:check` để kiểm tra mẫu tên dịch vụ. Thay vì sửa mã plugin Scaffolder, tổ chức tạo một backend module và đăng ký action qua `scaffolderActionsExtensionPoint`.

Ví dụ TypeScript tối giản theo backend system hiện đại:

~~~ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import {
  createTemplateAction,
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node';

const companyNameRulesModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'company-name-rules',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ scaffolder }) {
        scaffolder.addActions(
          createTemplateAction({
            id: 'company:name:check',
            description: 'Validate internal service names',
            schema: {
              input: {
                name: z => z.string().min(3).max(63),
              },
            },
            async handler(ctx) {
              if (!/^[a-z][a-z0-9-]*$/.test(ctx.input.name)) {
                throw new Error(
                  'Name must use lowercase letters, digits and hyphens',
                );
              }
              ctx.logger.info('Service name passed validation');
            },
          }),
        );
      },
    });
  },
});

export default companyNameRulesModule;
~~~

Nếu đóng gói thành module nội bộ tên `@internal/plugin-scaffolder-backend-module-name-rules`, backend của tổ chức có thể cài đặt bằng cách đăng ký feature:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@internal/plugin-scaffolder-backend-module-name-rules'),
);

// Các plugin và service khác của ứng dụng...
backend.start();
~~~

Các tên package `@internal/...` chỉ là ví dụ; module cần thực sự tồn tại và được khai báo dependency. Tránh đăng ký lặp plugin nếu backend khởi tạo đã thêm feature đó. Trong template, bước gọi action có thể khai báo như sau:

~~~yaml
steps:
  - id: validate-name
    name: Check service name
    action: company:name:check
    input:
      name: ${{ parameters.name }}
~~~

Đoạn YAML này là **một bước nằm trong Software Template**, không phải template đầy đủ; template cần có tham số `name` và các trường bắt buộc khác. Action ví dụ chỉ kiểm tra tên, chưa thực hiện cấp quyền hay tạo tài nguyên. Nếu action gọi API nhạy cảm, phải có xác thực/ủy quyền ở backend và hệ thống đích, quản lý secrets, timeout và xử lý retry đúng cách.

**Lưu ý tương thích:** các bản phát hành Backstage đã chuyển export `scaffolderActionsExtensionPoint` từ đường dẫn `@backstage/plugin-scaffolder-node/alpha` sang export chính `@backstage/plugin-scaffolder-node`. Luôn đối chiếu phiên bản dependency; đừng sao chép import cũ nếu package hiện tại đã đổi API.

### 7.2. Catalog provider hoặc processor riêng

Nếu muốn bổ sung entity từ một API CMDB nội bộ, sử dụng backend module gắn vào Catalog qua extension point phù hợp. Catalog provider có thể lấy entity và phát sự kiện cập nhật; processor thích hợp khi cần xử lý, kiểm tra, bổ sung quan hệ hoặc enrichment trong pipeline Catalog.

Không cần thay core chỉ để:

- Đăng ký thêm nguồn entity từ hệ thống nội bộ.
- Thêm quan hệ được xử lý bởi processor.
- Bổ sung annotation riêng của tổ chức.
- Thêm logic xuất metadata ở điểm mở rộng được công bố.

Ngược lại, thay đổi ý nghĩa của các trường nền tảng như `metadata.name` hay `spec.owner` có thể phá các giả định của plugin cộng đồng; nếu cần thay luật validation hay mô hình entity cốt lõi, phải đánh giá rủi ro tương thích trước.

## 8. Khi nào nên phát triển plugin hoặc service riêng?

Một **custom plugin** là lựa chọn đúng nếu yêu cầu cung cấp một năng lực riêng, có UI/API và vòng đời độc lập, hoặc plugin hiện có không có extension point đáp ứng. Ví dụ:

- Trang nội bộ quản lý yêu cầu cấp môi trường, có trạng thái phê duyệt và audit.
- Chức năng hiển thị chất lượng dịch vụ tổng hợp từ hệ thống chất lượng nội bộ.
- API tổ chức riêng để lấy dữ liệu công cụ DevOps có phân quyền theo team.
- Workflow tạo sandbox có idempotency, hạn mức, dọn tài nguyên theo TTL.

Cách chia package thường gặp:

| Thành phần | Vai trò |
| --- | --- |
| Frontend plugin | Trang, thẻ, UX, liên kết với Catalog entity |
| Backend plugin | HTTP endpoint, xử lý nghiệp vụ, kết nối cơ sở dữ liệu hoặc API bên ngoài |
| Node/common library (khi cần) | Kiểu dữ liệu, API contract, client hoặc mã có thể chia sẻ |
| Backend module (nếu mở rộng plugin khác) | Gắn năng lực vào extension point của plugin đích |
| Nguồn DevOps | Thực sự chạy CI, provision, deploy hoặc giữ trạng thái |

Không nên biến backend plugin thành “cửa sau” gọi cloud với một tài khoản toàn quyền. Cần tách các hợp đồng: ai gọi được endpoint, ai được phép thao tác tài nguyên, tác vụ nào cần phê duyệt, nguồn trạng thái nào được tin cậy, và kết quả được trả về thế nào khi có lỗi một phần.

Nếu plugin cộng đồng đã hỗ trợ phần lớn chức năng, cân nhắc tạo **adapter** hoặc **extension** nhỏ bọc API chuẩn thay vì copy toàn bộ plugin. Việc copy source plugin lên repo riêng sẽ biến tất cả bug fix, security patch và upgrade thành trách nhiệm của nhóm platform.

## 9. Những tình huống cụ thể và cách chọn phạm vi

### Tình huống A — Đổi giao diện, logo và màu thương hiệu

**Điểm vào:** App configuration, theme, frontend extension/override.

**Không cần:** fork thư viện thiết kế hoặc chỉnh component lõi chỉ để thay thương hiệu.

**Kiểm chứng:** giao diện trên thiết bị, dark/light mode (nếu dùng), accessibility, route và menu còn hoạt động; branding không làm hỏng các trang plugin.

### Tình huống B — Hiển thị CI/CD status của từng Component

**Điểm vào:** cài plugin CI/CD phù hợp, dùng annotation để liên kết với hệ thống nguồn, ghép card trên trang entity hoặc viết frontend extension nếu chưa có.

**Không cần:** đưa giá trị build động vào mô hình entity nền tảng hoặc thay Catalog processing engine.

**Kiểm chứng:** có quyền mới xem được dữ liệu, hỗ trợ không có pipeline, API lỗi/timeout và dữ liệu stale; link ngược tới CI/CD chính xác.

### Tình huống C — Tạo dịch vụ chuẩn với namespace và pipeline

**Điểm vào:** chỉnh Software Template, skeleton, action có sẵn; nếu cần một lệnh provisioning riêng thì thêm Scaffolder backend module và gọi platform API.

**Không cần:** sửa task engine Scaffolder.

**Kiểm chứng:** tham số hợp lệ, validation, API ủy quyền, task logs, retry an toàn, rollback/cleanup khi tạo repository thành công nhưng cấp namespace thất bại.

### Tình huống D — Đồng bộ Group/Owner từ hệ thống HR/IAM

**Điểm vào:** auth integration phù hợp, identity resolver, Catalog provider/processor hoặc module hỗ trợ; ghi rõ mapping người dùng–nhóm và nguồn dữ liệu.

**Không cần:** patch model Group hoặc bypass permission framework.

**Kiểm chứng:** đăng nhập, thay đổi nhóm, mất quyền, tài khoản bị vô hiệu hóa, mapping owner, tính nhất quán và độ trễ đồng bộ. Metadata `spec.owner` không tự cấp quyền.

### Tình huống E — Áp chính sách phê duyệt triển khai production

**Điểm vào:** tích hợp permission framework và policy của tổ chức; backend plugin hoặc service phê duyệt riêng; ràng buộc authorization tại API CD thực thi.

**Không cần:** sửa nút Deploy trong core rồi coi ẩn nút là kiểm soát bảo mật.

**Kiểm chứng:** cả API trực tiếp và UI đều áp đúng quyền; user không được phép bị từ chối ở backend và hệ thống đích; audit truy vết được người duyệt và phiên bản đã deploy.

### Tình huống F — Tìm kiếm tài liệu kỹ thuật nội bộ

**Điểm vào:** cấu hình Search, bổ sung collator/indexer theo API được hỗ trợ; sử dụng TechDocs, provider hoặc plugin hiển thị kết quả.

**Không cần:** fork Search plugin chỉ để đổi nguồn tìm kiếm hoặc cách hiển thị kết quả nếu có extension sẵn.

**Kiểm chứng:** kết quả đúng quyền truy cập, cập nhật theo nguồn, không lộ tài liệu riêng tư, tìm kiếm được khi hệ thống index chậm hoặc tạm lỗi.

## 10. Khi không có extension point phù hợp

Một nhu cầu có thể thực sự chưa có cơ chế mở rộng công khai. Khi đó vẫn có vài hướng cần đánh giá theo thứ tự:

1. **Làm rõ điều gì chưa hỗ trợ:** tìm API, hook, config hoặc plugin/module tương đương ở phiên bản hiện tại. Một hạn chế của phiên bản cũ có thể đã được bổ sung ở phiên bản mới.
2. **Bọc hành vi bằng plugin hoặc adapter:** tự triển khai tính năng riêng, giao tiếp với API ổn định thay vì import đường dẫn nội bộ như `@backstage/.../src/internal/...`.
3. **Đề xuất hoặc đóng góp extension point lên upstream:** mô tả nhu cầu tổng quát, hợp đồng API, quyền sở hữu và backward compatibility để cộng đồng cùng hưởng lợi.
4. **Dùng patch/fork có thời hạn khi thật sự cần:** ghi rõ phạm vi, commit upstream gốc, lý do, người chịu trách nhiệm, test hồi quy, kế hoạch đồng bộ security fix và điều kiện thoát khỏi fork.

Có trường hợp cần sửa core để sửa lỗi nền tảng hoặc phát triển tính năng đóng góp ngược. Đó là công việc bảo trì framework có chủ đích, khác với việc âm thầm sửa dependency chỉ để cá nhân hóa portal. Tránh coi fork là giải pháp mặc định cho nhu cầu của một đội.

### Chi phí ẩn của fork

Giả sử tổ chức copy plugin Catalog để thêm một card riêng. Mỗi lần Backstage nâng cấp, đội platform phải đánh giá lại dependency, security patch, thay đổi API, tương thích frontend/backend và tính năng cộng đồng đã bổ sung. Nếu card có thể được cung cấp qua extension ở app, đội platform chỉ cần bảo trì card đó. Chênh lệch là ở **diện tích mã phải chịu trách nhiệm**.

Cần tránh cả hình thức “fork vô hình”: dùng patch-package, script chỉnh `node_modules` sau cài đặt, ghi đè private exports hoặc runtime monkey patch. Những cách này vẫn gắn sản phẩm vào implementation không có hợp đồng ổn định.

## 11. Kiểm soát chất lượng và vòng đời nâng cấp

Chọn đúng cơ chế là bước đầu; một tùy biến tốt phải được vận hành qua nhiều phiên bản Backstage.

### 11.1. Tiêu chí chấp nhận

| Nhóm kiểm tra | Câu hỏi cụ thể |
| --- | --- |
| Phạm vi | Có chạm core, private API hoặc sửa package bên thứ ba không? |
| Tính đúng | Có đáp ứng trường hợp thông thường, dữ liệu rỗng và lỗi API không? |
| Quyền | Kiểm tra quyền tại backend/API đích hay chỉ ẩn UI? |
| Dữ liệu | Có định nghĩa source of truth và cách xử lý dữ liệu stale không? |
| Tương thích | Có dùng API được công bố và đúng phiên bản frontend/backend hiện tại không? |
| Thử nghiệm | Unit test logic riêng, integration test điểm nối, smoke test portal và workflow đã phù hợp chưa? |
| Vận hành | Có log, request/task ID, metrics, timeout, retry và hướng dẫn xử lý lỗi không? |
| Nâng cấp | Có owner package, changelog và kịch bản rollback không? |

### 11.2. Quy trình nâng cấp có kiểm soát

Khi nâng phiên bản Backstage, nên:

1. Kiểm tra release notes và thay đổi API của các package đang dùng, đặc biệt là frontend system, backend modules, service factories và Scaffolder.
2. Nâng các package liên quan theo hướng dẫn chính thức; hạn chế pin lệch phiên bản giữa packages vì có thể gây lỗi type hoặc runtime.
3. Build/typecheck, chạy kiểm thử phần tùy biến, khởi động app với cấu hình đại diện, kiểm tra route/plugin load và API backend.
4. Chạy smoke tests cho các hành trình quan trọng: đăng nhập, tra Catalog, đọc TechDocs, chạy template, xem CI/CD, kiểm tra permission.
5. So sánh log và các cảnh báo deprecated; thay cơ chế cũ khi API hỗ trợ mới đã ổn định.
6. Theo dõi sau triển khai và chuẩn bị rollback nếu plugin hoặc action nghiệp vụ bị ảnh hưởng.

Với frontend legacy, một bước nâng cấp có thể kèm kế hoạch chuyển sang frontend system mới. Việc chuyển đổi **phải được quản lý như một thay đổi kiến trúc**, không pha trộn hai bộ ví dụ cấu hình mà không xét khả năng tương thích.

## 12. Ghi quyết định kiến trúc (ADR) cho một tùy biến

Một bản ghi nhỏ giúp reviewer hiểu lựa chọn. Ví dụ:

~~~md
# ADR: Hiển thị trạng thái CI trên trang Component

## Bối cảnh
Các đội cần thấy build mới nhất và link log theo Component.

## Quyết định
Tái sử dụng plugin CI có sẵn và annotation để ánh xạ repository.
Ghép card vào trang Component bằng extension tương thích với app.

## Lý do
CI là nguồn sự thật; Catalog chỉ giữ metadata liên kết.
Giải pháp không cần thay schema Catalog hoặc mã core.

## Rủi ro
Token CI, phân quyền hiển thị, API rate limit, dữ liệu cache trễ.

## Kiểm chứng
Không có annotation -> trạng thái rõ ràng.
API trả 403/timeout -> không để lộ token, có đường xử lý lỗi.
Upgrade Backstage -> kiểm tra card và route liên quan.

## Điều kiện xem xét lại
Plugin hiện tại không còn tương thích hoặc upstream có extension chuẩn tốt hơn.
~~~

ADR không cần dài, nhưng nên đủ để đội khác hiểu **nơi sửa, lý do chọn và cách biết giải pháp còn đúng**.

## 13. Bài tập thực hành: thiết kế phạm vi tùy biến

Một đội muốn thực hiện sáu yêu cầu cho portal Backstage:

1. Đổi tên portal thành “Developer Hub”.
2. Thêm đường dẫn runbook cho từng dịch vụ.
3. Hiển thị “Last deployment” cạnh thông tin Component.
4. Tạo bước Scaffolder gọi API nội bộ để cấp database.
5. Tự động nhận Team/Group từ hệ thống nhân sự.
6. Áp luật tên entity cho phép một nhóm ký tự mới, trái với các giả định của mô hình Catalog hiện tại.

Hãy phân loại từng yêu cầu theo **phạm vi tối thiểu**, chỉ ra nơi thực thi và rủi ro. Gợi ý đối chiếu:

| Yêu cầu | Lựa chọn đầu tiên | Điểm cần lưu ý |
| --- | --- | --- |
| 1 | `app-config.yaml` với khóa cấu hình được hỗ trợ | Kiểm tra title thực tế trên frontend |
| 2 | TechDocs, metadata link hoặc annotation đã có | Quy ước tài liệu và người sở hữu runbook |
| 3 | Plugin CD/CI, card hoặc frontend extension | Nguồn trạng thái là hệ thống CD, cần quyền và xử lý stale |
| 4 | Software Template + backend module thêm custom action | Hạn chế quyền cấp DB, idempotency, audit và cleanup |
| 5 | Identity/Catalog provider hoặc module tích hợp | Mapping danh tính, owner, độ trễ, quyền truy cập |
| 6 | Đánh giá lại yêu cầu, tránh đổi core model; tìm cách chuẩn hóa tên đầu vào | Rủi ro tương thích rộng; chỉ đánh giá mở rộng core model sau khi hiểu hệ quả |

Ở yêu cầu 6, cần tranh luận: có nhất thiết để ký tự đặc biệt trong `metadata.name`, hay có thể giữ tên định danh hợp lệ và đưa tên hiển thị vào `metadata.title`? Giải pháp dùng metadata phù hợp thường giảm rủi ro so với thay validator nền tảng.

## 14. Những sai lầm cần nhận diện

**“Sửa ở App.tsx là luôn đúng.”** Với frontend mới, extension và cấu hình thường là cơ chế chuẩn; với legacy, `App.tsx` có thể là nơi ghép route. Phải kiểm tra kiến trúc đang chạy và phạm vi mỗi thay đổi.

**“Viết custom plugin là lúc nào cũng an toàn hơn.”** Plugin tự viết vẫn có trách nhiệm dependency, auth, API và vận hành. Dùng plugin hoặc module chuẩn đáp ứng được yêu cầu thường tiết kiệm bảo trì hơn.

**“Nếu backend module làm được, có thể gọi API bất kỳ mà không cần kiểm tra quyền.”** Backend module chỉ là điểm mở rộng kỹ thuật. Quyền nghiệp vụ cần được thực thi đúng ở backend/API đích và có audit.

**“Ghi thêm field trong Catalog là cách tốt nhất lưu mọi trạng thái.”** Metadata danh mục và trạng thái runtime có tốc độ thay đổi, nguồn sự thật và vòng đời khác nhau. Chỉ lưu thông tin thích hợp, dùng plugin để truy vấn runtime.

**“Patch trong node_modules không phải fork.”** Về mặt trách nhiệm nâng cấp, đó vẫn là sửa mã dependency ngoài hợp đồng.

**“Mọi API của ví dụ trên mạng đều dùng được.”** Backstage thay đổi qua các phiên bản. Một số ví dụ dùng backend legacy hoặc import từ đường dẫn `/alpha` đã chuyển sang export ổn định; luôn dùng tài liệu đúng phiên bản và đọc release notes.

## 15. Tổng kết kiến trúc

Backstage được thiết kế để **tùy biến bằng cách ghép và mở rộng ứng dụng**. Phần lớn yêu cầu của cổng thông tin lập trình viên có thể giải quyết trong cấu hình, Catalog metadata, Software Templates, TechDocs, frontend extensions, backend modules hoặc plugin của tổ chức. Các lớp này đáp ứng mục tiêu của DEVOPS_BACKSTAGE: cung cấp trải nghiệm self-service, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn.

Khi chọn phạm vi, hãy hỏi: **thay đổi dữ liệu, giao diện, workflow, backend behavior hay framework?** Trả lời đúng câu này giúp đặt mã vào nơi sở hữu rõ ràng, xây quyền tại biên phù hợp, quan sát kết quả thực từ hệ thống nguồn và giảm công sức mỗi lần Backstage nâng cấp.

## Tài liệu tham khảo

1. [Backstage — Architecture overview](https://backstage.io/docs/overview/architecture-overview/) — phân biệt Core, App, Plugins và các khối frontend/backend.
2. [Backstage — Building Frontend Apps](https://backstage.io/docs/frontend-system/building-apps/) — ghép feature, route, cấu hình và frontend extensions.
3. [Backstage — Frontend Extension Overrides](https://backstage.io/docs/frontend-system/architecture/extension-overrides/) — cơ chế override qua API công khai.
4. [Backstage — Backend System](https://backstage.io/docs/backend-system/) — backend plugins, modules và core services.
5. [Backstage — Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/) — thiết kế và sử dụng extension point.
6. [Backstage — Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/) — giới hạn module và thứ tự khởi tạo.
7. [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/) — viết action cho Scaffolder.
8. [Backstage — Extending the Catalog Model](https://backstage.io/docs/features/software-catalog/extending-the-model/) — khi nào cần mở rộng Catalog và những rủi ro.
9. [Backstage — Static Configuration](https://backstage.io/docs/conf/) — cấu hình ứng dụng và phân tách môi trường.
10. [Backstage — Release v1.44.0](https://backstage.io/docs/releases/v1.44.0/) — ví dụ thực tế về thay đổi export Scaffolder extension point.
