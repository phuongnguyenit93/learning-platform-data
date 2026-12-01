# Đánh giá nhu cầu action riêng và nội dung có sẵn

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** để tạo trải nghiệm tự phục vụ cho lập trình viên. Scaffolder cung cấp nhiều action có sẵn để tải skeleton, render file, tạo repository, publish source code và đăng ký entity vào Catalog. Các action cộng đồng và backend module của hệ sinh thái cũng có thể mở rộng khả năng này.

Khi một quy trình cần thêm bước, câu hỏi đầu tiên không nên là “viết custom action thế nào?” mà là **“khả năng này đã tồn tại ở đâu, và có thực sự cần một action riêng không?”**. Viết action trùng lặp làm tăng chi phí bảo trì, mở rộng bề mặt bảo mật và tạo thêm một API nội bộ mà các template phải phụ thuộc.

Bài học giúp người học:

- Tìm và đánh giá action đã được cài, action built-in và action cộng đồng.
- Phân biệt action, template composition, templating filter, custom field extension và backend service/provider.
- Xác định khi nào một nghiệp vụ đủ đặc thù để cần custom action.
- Thiết kế contract input/output và trách nhiệm của action.
- Đăng ký custom action trong Scaffolder backend module.
- Kiểm thử, bảo mật, vận hành và quản lý vòng đời action.

## 2. Bắt đầu từ nhu cầu nghiệp vụ

Một yêu cầu thường được mô tả theo cách gần với người dùng:

- “Khi tạo service, hãy tạo repository và đăng ký Component.”
- “Sau khi publish source, đăng ký service vào CMDB.”
- “Tạo namespace và gán quota theo chuẩn Platform.”
- “Gửi thông tin service mới sang hệ thống quản lý chi phí.”
- “Kiểm tra tên service trước khi tạo repository.”

Trước khi chọn công nghệ, hãy làm rõ:

1. **Kết quả cần có:** tạo file, tạo repository, cập nhật hệ thống hay chỉ tính toán dữ liệu?
2. **Điểm bắt đầu:** người dùng chạy template, sự kiện từ SCM, lịch định kỳ hay request từ plugin?
3. **Tác động:** có ghi dữ liệu hoặc tạo tài nguyên bên ngoài không?
4. **Tính lặp lại:** có nhiều template cần dùng cùng nghiệp vụ không?
5. **Quyền:** action cần credential nào và được phép tác động tới tài nguyên nào?
6. **Lỗi và retry:** nếu bước trước đã thành công nhưng bước sau thất bại thì xử lý ra sao?

Không nên biến mọi bước trong quy trình thành custom action. Template có thể kết hợp nhiều action có sẵn; custom action chỉ nên đóng gói phần nghiệp vụ thực sự còn thiếu.

## 3. Kiểm tra những gì đã có trước khi viết mới

### 3.1. Xem danh sách action đang được cài

Backstage cung cấp danh sách action đang đăng ký tại:

~~~text
/create/actions
~~~

Trong môi trường local thường có thể mở:

~~~text
http://localhost:3000/create/actions
~~~

Danh sách này phản ánh action được backend hiện tại đăng ký. Nó không nhất thiết bao gồm mọi action có thể cài từ hệ sinh thái, vì vậy cần kiểm tra thêm tài liệu và package của module liên quan.

Thông tin nên xem cho từng action:

- ID action và mô tả.
- Input schema, field bắt buộc và kiểu dữ liệu.
- Output schema và các giá trị có thể truyền cho step tiếp theo.
- Tài liệu/examples trong trang action.
- Credential và permission mà action cần.
- Package/module cung cấp action và phiên bản tương thích.

### 3.2. Xem built-in actions và action modules

Scaffolder có sẵn các action phục vụ những bước phổ biến:

| Nhu cầu | Action hoặc nhóm action có thể xem xét |
| --- | --- |
| Tải và render skeleton | `fetch:template`, `fetch:plain` |
| Tạo hoặc publish repository | `publish:github`, `publish:gitlab`, các action publish SCM tương ứng |
| Tạo branch/pull request | Action của SCM module tương ứng |
| Đăng ký entity | `catalog:register` |
| Gỡ đăng ký entity | `catalog:unregister` nếu được cung cấp trong phiên bản/module đang dùng |
| Ghi log hoặc debug | `debug:log` |
| Tạo nội dung từ generator | Action của module phù hợp như Cookiecutter/Yeoman |

Ngoài các action mặc định, Backstage có các action module để tích hợp Azure DevOps, Bitbucket Cloud/Server, Gerrit, Gitea, GitHub, GitLab, Rails, Sentry và Cookiecutter. Danh sách module thay đổi theo phiên bản; kiểm tra trang Builtin Actions để chọn package hiện hành.

Action module thường cần được thêm vào backend bằng package dependency và đăng ký trong backend entry point. Ví dụ cài GitHub action module:

~~~sh
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-github
~~~

Với backend system:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@backstage/plugin-scaffolder-backend-module-github'),
);

backend.start();
~~~

Đây là ví dụ rút gọn; ứng dụng thực tế cần giữ các plugin/module khác đang dùng. Không cài một module chỉ vì tên package có vẻ liên quan: kiểm tra action ID và input schema của nó trước.

### 3.3. Tìm action cộng đồng

Nếu built-in actions chưa đáp ứng, kiểm tra:

- Backstage Plugin Directory và lọc theo Scaffolder.
- Community Plugins repository.
- Package nội bộ đã được tổ chức phát triển.
- Các module open source do nhà cung cấp SCM hoặc nền tảng DevOps duy trì.

Đánh giá action cộng đồng theo chất lượng bảo trì, mức độ tương thích với phiên bản Backstage, license, nguồn phát hành, test, quyền yêu cầu và hoạt động gần đây. Không cài package chỉ vì action có đúng tên; backend action chạy với quyền của server nên cần review source và dependency.

## 4. Cây quyết định: dùng sẵn, kết hợp hay viết action?

~~~mermaid
flowchart TD
  Need["Có yêu cầu tự động hóa mới"]
  Existing{"Action/module phù hợp đã có?"}
  Compose{"Có thể kết hợp các action hiện có?"}
  Transform{"Chỉ cần biến đổi dữ liệu hoặc tạo giá trị?"}
  Trigger{"Tác vụ có chạy ngoài Scaffolder<br/>theo lịch/sự kiện?"}
  Custom["Viết custom Scaffolder action"]
  Provider["Backend service / provider / event handler"]
  Filter["Custom templating filter/global"]
  ComposeSteps["Kết hợp built-in actions trong template"]
  Reuse["Cài và cấu hình action có sẵn"]
  Need --> Existing
  Existing -->|Có| Reuse
  Existing -->|Không| Compose
  Compose -->|Có| ComposeSteps
  Compose -->|Không| Transform
  Transform -->|Có| Filter
  Transform -->|Không| Trigger
  Trigger -->|Có| Provider
  Trigger -->|Không| Custom
~~~

Hướng lựa chọn:

- **Action có sẵn:** hành vi đã được module hỗ trợ và đáp ứng yêu cầu.
- **Kết hợp nhiều action:** mỗi bước đã có, chỉ cần nối dữ liệu và điều kiện.
- **Custom filter/global:** chỉ cần chuyển đổi dữ liệu hoặc cung cấp giá trị dùng trong biểu thức template.
- **Custom action:** cần một thao tác nghiệp vụ có tác động, tích hợp nội bộ hoặc logic đặc thù được gọi trong Scaffolder task.
- **Backend service/provider/event handler:** công việc cần chạy định kỳ, liên tục đồng bộ hoặc phản ứng với sự kiện mà không phụ thuộc người dùng chạy template.

Nếu yêu cầu chỉ là thay tên, ghép chuỗi, phân tích entity reference hoặc chuẩn hóa slug, custom action thường là quá nặng. Nếu yêu cầu là đồng bộ liên tục toàn bộ repository vào Catalog, Scaffolder action cũng không phải nơi phù hợp.

## 5. Ma trận đánh giá nhu cầu action riêng

Chấm từng tiêu chí theo mức độ phù hợp để quyết định:

| Tiêu chí | Nghiêng về dùng sẵn/kết hợp | Nghiêng về custom action |
| --- | --- | --- |
| Nghiệp vụ | Hành vi chuẩn, nhiều tổ chức cùng dùng | Quy trình đặc thù của tổ chức hoặc nền tảng nội bộ |
| Input/output | Schema hiện có đáp ứng | Cần contract nghiệp vụ riêng |
| Tích hợp | SCM, Catalog, generator đã có module | Hệ thống nội bộ chưa có integration |
| Side effect | Các action hiện tại đã thực hiện đủ | Cần gọi API hoặc tạo tài nguyên chưa được hỗ trợ |
| Tái sử dụng | Có thể compose action theo template | Cùng một thao tác cần dùng ở nhiều template |
| Bảo trì | Module đang được duy trì và tương thích | Có đội ngũ sở hữu, test và cam kết nâng cấp |
| Bảo mật | Quyền của action hiện tại phù hợp | Cần credential, allowlist hoặc permission riêng |
| Vận hành | Retry/log/output hiện tại đủ | Cần idempotency, checkpoint hoặc xử lý lỗi riêng |

### Một số ví dụ

| Yêu cầu | Lựa chọn hợp lý | Lý do |
| --- | --- | --- |
| Tạo repository GitHub và đăng ký Component | Kết hợp `publish:github` + `catalog:register` | Các thao tác chuẩn đã có |
| Tạo file cấu hình từ skeleton | `fetch:template` | Đã có cơ chế render biến và file |
| Chuẩn hóa tên thành slug | Built-in/custom filter | Chỉ là phép biến đổi dữ liệu |
| Tạo record service trong CMDB nội bộ | Custom action nếu được gọi từ template | Có nghiệp vụ và API nội bộ riêng |
| Đồng bộ Group/User từ HRIS mỗi đêm | Entity provider hoặc integration service | Là đồng bộ định kỳ, không phải task do người dùng khởi chạy |
| Kiểm tra form có trường owner hợp lệ | Form schema/field validation hoặc policy | Không cần side effect |
| Cấp namespace và quota theo yêu cầu template | Action hiện có nếu module hỗ trợ; nếu không thì custom action hẹp | Là thao tác tạo tài nguyên có kiểm soát |
| Cập nhật dashboard mỗi 5 phút | Backend scheduler/service | Không nên phụ thuộc Scaffolder task |

## 6. Khi nào một custom action là lựa chọn đúng?

Một custom action đáng được cân nhắc khi phần lớn điều kiện sau đúng:

1. **Có một thao tác nghiệp vụ rõ:** ví dụ đăng ký service với CMDB, tạo project trong hệ thống nội bộ hoặc cấp namespace theo policy.
2. **Được gọi trong quy trình Scaffolder:** thao tác xảy ra khi developer chạy template hoặc task automation.
3. **Không có action sẵn phù hợp:** built-in, module nhà cung cấp và action cộng đồng đều không đáp ứng contract cần thiết.
4. **Có khả năng tái sử dụng:** nhiều template hoặc nhiều nhóm cần cùng một hành vi.
5. **Có ranh giới trách nhiệm:** action làm một việc có tên rõ, không trở thành một action “gọi API bất kỳ”.
6. **Có thể bảo vệ:** credential, input, đích gọi và quyền có thể giới hạn.
7. **Có thể kiểm thử và vận hành:** có success/error path, log, timeout, retry và idempotency.

Không nên viết action chỉ để bọc một dòng lệnh hoặc một lời gọi API đơn giản nếu action built-in, module chính thức hoặc backend service hiện có đã xử lý tốt. Cũng không nên viết một action tổng quát cho phép template truyền URL, method và header tùy ý; kiểu action đó dễ trở thành cổng gọi API vượt quyền.

## 7. Phân biệt custom action với các extension khác

| Cơ chế | Dùng khi | Ví dụ |
| --- | --- | --- |
| Custom Scaffolder action | Thực hiện thao tác backend có input/output và có thể tạo side effect | Đăng ký service vào CMDB |
| Custom templating filter | Chuyển đổi một giá trị trong biểu thức | Chuẩn hóa service slug |
| Global function/value | Cung cấp giá trị dùng chung cho biểu thức | Timestamp hoặc organization slug không nhạy cảm |
| Custom field extension | Tạo UI nhập liệu đặc biệt trong form | Chọn cluster từ danh sách có lọc |
| Backend service | Cung cấp logic dùng bởi nhiều plugin/API | Client CMDB có xác thực và retry |
| Entity provider | Đồng bộ entity từ nguồn bên ngoài vào Catalog | Phát hiện service từ CMDB |
| Scheduler/event handler | Chạy công việc theo lịch hoặc sự kiện | Đồng bộ trạng thái deploy mỗi giờ |

Một action có thể dùng backend service làm dependency. Điều này tốt hơn việc nhúng toàn bộ client, credential và logic giao tiếp vào handler. Backend service cũng có thể được dùng lại bởi API plugin hoặc provider khác.

## 8. Thiết kế contract trước khi viết code

Trước khi tạo action, định nghĩa contract:

### Action ID và trách nhiệm

Nên dùng namespace theo dạng:

~~~text
provider:entity:verb
~~~

Ví dụ:

- `acme:service:register`
- `acme:platform:namespace:create`
- `acme:security:repository:scan`

Tên nên chỉ rõ hệ thống/đối tượng/hành động và tránh trùng ID với built-in action có thể được bổ sung trong tương lai. Ưu tiên camelCase cho ID của step trong template; action ID nên theo convention có namespace và động từ ở cuối.

### Input schema

Input cần:

- Tên field rõ ràng.
- Kiểu dữ liệu và giới hạn.
- Field bắt buộc/tùy chọn.
- Validation cú pháp và validation nghiệp vụ.
- Mô tả để người viết template hiểu cách dùng.
- Không nhận credential hoặc URL tùy ý nếu không cần.

### Output schema

Output chỉ nên trả dữ liệu cần thiết cho step sau, ví dụ:

- ID record hoặc resource đã tạo.
- URL trang chi tiết.
- Entity reference.
- Trạng thái hoặc mã kết quả.

Không trả access token, private key, password hoặc toàn bộ response có thể chứa dữ liệu nhạy cảm.

### Lỗi và tính lặp lại

Xác định trước:

- Lỗi input: từ chối ngay, không gọi hệ thống ngoài.
- Lỗi xác thực/phân quyền: báo rõ quyền nào thiếu mà không lộ secret.
- Lỗi mạng/timeout: có retry giới hạn nếu thao tác an toàn.
- Lỗi trùng tài nguyên: tìm và trả tài nguyên hiện có hoặc báo conflict theo hợp đồng.
- Task chạy lại: có idempotency key hoặc checkpoint để tránh tạo trùng.

## 9. Ví dụ: khi cần action đăng ký service vào CMDB nội bộ

Giả sử tổ chức đã có built-in action để tạo repository và đăng ký Component vào Catalog, nhưng CMDB nội bộ không có action phù hợp. Template cần đăng ký metadata service sau khi publish source.

### 9.1. Contract đề xuất

| Thành phần | Thiết kế |
| --- | --- |
| Action ID | `acme:service:register` |
| Mục tiêu | Tạo hoặc cập nhật record service trong CMDB |
| Input | `serviceName`, `ownerRef`, `repositoryUrl` |
| Output | `serviceId`, `serviceUrl` |
| Credential | Service identity do backend quản lý |
| Validation | Service name theo pattern; repository host thuộc allowlist |
| Idempotency | CMDB hỗ trợ upsert hoặc action dùng idempotency key |
| Audit | Ghi task ID, actor, service ID và kết quả; không ghi token |

### 9.2. Tạo action với Zod schema

Ví dụ theo API `createTemplateAction` hiện hành:

~~~ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

type CmdbClient = {
  registerService(input: {
    serviceName: string;
    ownerRef: string;
    repositoryUrl: string;
  }): Promise<{
    id: string;
    url: string;
  }>;
};

export const createRegisterCmdbServiceAction = (options: {
  cmdbClient: CmdbClient;
}) =>
  createTemplateAction({
    id: 'acme:service:register',
    description: 'Register service metadata in the company CMDB',
    schema: {
      input: {
        serviceName: (z) =>
          z.string().regex(/^[a-z][a-z0-9-]{0,49}$/),
        ownerRef: (z) => z.string().min(1),
        repositoryUrl: (z) => z.string().url(),
      },
      output: {
        serviceId: (z) => z.string(),
        serviceUrl: (z) => z.string().url(),
      },
    },
    async handler(ctx) {
      const repository = new URL(ctx.input.repositoryUrl);
      if (
        repository.protocol !== 'https:' ||
        repository.hostname !== 'github.com'
      ) {
        throw new Error('Repository host is not allowed');
      }

      const result = await options.cmdbClient.registerService({
        serviceName: ctx.input.serviceName,
        ownerRef: ctx.input.ownerRef,
        repositoryUrl: ctx.input.repositoryUrl,
      });

      ctx.output('serviceId', result.id);
      ctx.output('serviceUrl', result.url);
      ctx.logger.info('Registered service in CMDB');
    },
  });
~~~

Regex giới hạn tên service từ 1 đến 50 ký tự, bắt đầu bằng chữ thường và chỉ chứa chữ thường, số hoặc dấu gạch nối. Ví dụ kiểm tra hostname minh họa allowlist tối thiểu; hệ thống thật nên cấu hình danh sách host từ backend config. `CmdbClient` được inject từ backend module và tự quản lý xác thực, timeout, retry cùng cách xử lý lỗi. Action không nhận token từ form và không cho template chỉ định host tùy ý.

### 9.3. Đăng ký action trong Scaffolder backend module

Backstage CLI có thể tạo bộ khung module:

~~~sh
yarn backstage-cli new
~~~

Chọn loại `scaffolder-backend-module`, sau đó đặt tên module. Trong module, dùng extension point của Scaffolder để đăng ký action:

~~~ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from '@backstage/plugin-scaffolder-node/alpha';
import { createCmdbClient } from './services/cmdbClient';

export const scaffolderCmdbModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'cmdb',
  register(reg) {
    reg.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
        config: coreServices.rootConfig,
      },
      async init({ scaffolder, config }) {
        const cmdbClient = createCmdbClient({
          baseUrl: config.getString('cmdb.baseUrl'),
          token: config.getString('cmdb.token'),
        });
        scaffolder.addActions(
          createRegisterCmdbServiceAction({ cmdbClient }),
        );
      },
    });
  },
});
~~~

`createCmdbClient` là client riêng của tổ chức, đọc base URL từ cấu hình và nhận token do runtime cấp qua secret manager (ví dụ biến môi trường). Không ghi token trực tiếp vào file cấu hình được commit. API extension point thuộc package Scaffolder Node; kiểm tra phiên bản Backstage của workspace trước khi dùng import alpha.

Đăng ký module trong backend entry point:

~~~ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@internal/plugin-scaffolder-backend-module-cmdb'),
);
~~~

Không đăng ký cùng một action ID hai lần. Sau khi backend khởi động, kiểm tra action xuất hiện trong `/create/actions`.

### 9.4. Kết hợp action riêng với action có sẵn

Template có thể kết hợp các action theo trình tự:

~~~yaml
steps:
  - id: fetchBase
    name: Render service skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        owner: ${{ parameters.owner }}

  - id: publishRepository
    name: Publish source repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: registerCatalog
    name: Register in Software Catalog
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publishRepository.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml

  - id: registerCmdb
    name: Register service in CMDB
      action: acme:service:register
    input:
      serviceName: ${{ parameters.name }}
      ownerRef: ${{ parameters.owner }}
      repositoryUrl: ${{ steps.publishRepository.output.remoteUrl }}
~~~

Template dùng action có sẵn cho render, publish và Catalog; custom action chỉ xử lý phần CMDB chưa có module phù hợp. Cấu trúc output của publish action cần được kiểm tra theo provider/version đang cài.

## 10. Tách nghiệp vụ khỏi Scaffolder action

Không nên để action chứa toàn bộ logic kết nối hệ thống. Một thiết kế dễ bảo trì thường gồm:

~~~mermaid
flowchart TD
  Template["Software Template"]
  Action["Scaffolder action<br/>input validation / output"]
  Service["Backend service<br/>business rules"]
  Client["CMDB API client<br/>auth / timeout / retry"]
  CMDB["Internal CMDB"]
  Template --> Action --> Service --> Client --> CMDB
~~~

Phân công trách nhiệm:

- **Action:** định nghĩa input/output, điều phối một thao tác và báo kết quả cho task.
- **Backend service:** thực thi quy tắc nghiệp vụ có thể được nhiều plugin sử dụng.
- **API client:** xử lý HTTP, authentication, timeout, retry, response parsing và error mapping.
- **CMDB:** nguồn dữ liệu có thẩm quyền cho record service.

Nếu cùng logic cần dùng từ API plugin, event handler và Scaffolder, hãy đưa logic vào service thay vì sao chép trong từng action.

## 11. Bảo mật custom action

Custom action chạy ở backend và có thể truy cập filesystem, network, credential hoặc service nội bộ theo quyền của process. Vì vậy, mọi input từ template cần được xem là dữ liệu không tin cậy.

### Input và endpoint

- Validate schema và giá trị nghiệp vụ ở backend.
- Dùng allowlist cho SCM host, CMDB endpoint, namespace và loại tài nguyên.
- Không cho template truyền URL tùy ý để backend fetch; tránh SSRF.
- Không ghép input vào shell command hoặc SQL không tham số hóa.
- Với file path, dùng cơ chế resolve path an toàn như `resolveSafeChildPath` để ngăn path traversal.

### Credential

- Dùng service identity/credential do backend quản lý.
- Không nhận token quản trị qua form nếu không thật sự cần.
- Không ghi secret vào logger, task output, file render hoặc repository.
- Giới hạn credential theo API/operation và tài nguyên đích.
- Tách quyền read/write nếu action có các use case khác nhau.

### Side effect và quyền

- Kiểm tra người dùng có quyền chạy template/action theo Permission Framework.
- Xác minh owner, repository và namespace ở backend; không tin input picker là hàng rào bảo mật.
- Thiết kế thao tác có thể retry mà không tạo tài nguyên trùng.
- Có timeout, giới hạn concurrency và rate limit cho hệ thống ngoài.
- Ghi audit event với actor/task/resource/result, không ghi credential.

Không viết một action tổng quát kiểu `http:request` cho phép template chỉ định method, URL và header bất kỳ trừ khi có một mô hình kiểm soát rất chặt. Action theo nghiệp vụ hẹp dễ review và giới hạn quyền hơn.

## 12. Idempotency, checkpoint và xử lý lỗi

Một task có thể chạy lại sau khi backend restart hoặc người dùng retry. Nếu action đã tạo record ở CMDB nhưng task chưa kịp ghi output, lần chạy sau có thể tạo record trùng.

Các cách xử lý:

1. **Idempotent API:** dùng upsert hoặc idempotency key do hệ thống đích hỗ trợ.
2. **Lookup trước khi create:** tìm record theo service key ổn định và chỉ tạo khi chưa tồn tại.
3. **Checkpoint:** dùng `ctx.checkpoint` để lưu kết quả của thao tác đã thành công trong Scaffolder task recovery.
4. **Compensation:** nếu workflow có nhiều side effect, định nghĩa thao tác bù hoặc trạng thái cần xử lý thủ công.

Ví dụ checkpoint:

~~~ts
const result = await ctx.checkpoint?.({
  key: 'cmdb.register-service.v1',
  fn: async () =>
    options.cmdbClient.registerService({
      serviceName: ctx.input.serviceName,
      ownerRef: ctx.input.ownerRef,
      repositoryUrl: ctx.input.repositoryUrl,
    }),
});
~~~

Checkpoint key phải duy nhất trong phạm vi task và ổn định qua lần retry. Nếu thay đổi cấu trúc kết quả được lưu, hãy version key, ví dụ `cmdb.register-service.v2`, để tránh dùng lại kết quả cache không tương thích. Nếu action có thể xuất hiện nhiều lần trong một task, key phải phân biệt từng lần gọi.

Phân loại lỗi:

| Loại lỗi | Hành vi đề xuất |
| --- | --- |
| Input không hợp lệ | Dừng trước khi gọi API |
| 401/403 | Báo credential/permission lỗi; không retry vô hạn |
| 404 tài nguyên tham chiếu | Báo rõ ID/reference không tồn tại |
| 409 conflict | Kiểm tra record hiện có hoặc trả lỗi nghiệp vụ |
| 429 rate limit | Retry có giới hạn theo Retry-After/backoff |
| Timeout/5xx | Retry có giới hạn nếu thao tác idempotent |
| Lỗi không xác định | Log correlation ID và trả thông báo có thể hành động |

Không retry tự động thao tác tạo tài nguyên nếu không có idempotency hoặc cơ chế kiểm tra trùng.

## 13. Kiểm thử action trước khi phát hành

Một custom action cần kiểm thử contract và handler:

| Nhóm kiểm thử | Nội dung |
| --- | --- |
| Schema | Field bắt buộc, kiểu dữ liệu, giới hạn và URL không hợp lệ |
| Happy path | API client được gọi đúng input và output được phát ra |
| Error path | 401, 403, 404, conflict, timeout, 429 và 5xx |
| Security | URL ngoài allowlist, path traversal, input injection, secret không bị log |
| Idempotency | Retry không tạo record/resource trùng |
| Checkpoint | Task recovery trả kết quả đã lưu và key được version đúng |
| Integration | Action hoạt động trong Scaffolder backend và template thực tế |
| Compatibility | Package/API tương thích với phiên bản Backstage đang dùng |

Backstage có tài liệu riêng về viết test cho Template Actions. Nên kiểm thử handler với mock client và context, sau đó có integration test với backend module. Với API bên ngoài, dùng sandbox hoặc mock server; không tạo tài nguyên production trong unit test.

Ví dụ unit test rút gọn:

~~~ts
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import { createRegisterCmdbServiceAction } from './registerCmdbService';

it('registers a service and exposes the CMDB reference', async () => {
  const cmdbClient = {
    registerService: jest.fn().mockResolvedValue({
      id: 'svc-123',
      url: 'https://cmdb.example.com/services/svc-123',
    }),
  };
  const action = createRegisterCmdbServiceAction({ cmdbClient });
  const ctx = createMockActionContext({
    input: {
      serviceName: 'payments-api',
      ownerRef: 'group:default/payments-team',
      repositoryUrl: 'https://github.com/acme/payments-api',
    },
  });

  await action.handler(ctx);

  expect(cmdbClient.registerService).toHaveBeenCalledWith({
    serviceName: 'payments-api',
    ownerRef: 'group:default/payments-team',
    repositoryUrl: 'https://github.com/acme/payments-api',
  });
  expect(ctx.output).toHaveBeenCalledWith('serviceId', 'svc-123');
});
~~~

Đây là ví dụ Jest rút gọn; trong test thực tế, bổ sung kiểm tra `serviceUrl`, hostname ngoài allowlist, lỗi từ CMDB và hành vi retry/checkpoint.

### TemplateExample

Custom action có thể khai báo examples để tài liệu hóa cách dùng. Example được hiển thị ở trang `/create/actions`, giúp template author hiểu input/output mà không cần đọc source code.

Khi tạo action, gắn danh sách `TemplateExample` vào thuộc tính `examples` của `createTemplateAction`. Mỗi example nên mô tả một cách dùng hợp lệ và dùng input giả lập.

Một example tối thiểu:

~~~yaml
steps:
  - id: registerCmdb
    name: Register service in CMDB
    action: acme:service:register
    input:
      serviceName: payments-api
      ownerRef: group:default/payments-team
      repositoryUrl: https://github.com/acme/payments-api
~~~

Example phải dùng dữ liệu giả lập, không dùng token hoặc URL nội bộ nhạy cảm. Giữ example đồng bộ với schema để người dùng có thể sao chép và điều chỉnh.

## 14. Vận hành và quản lý vòng đời action

Khi action được nhiều template sử dụng, nó trở thành một API nội bộ cần quản trị:

- **Owner:** nhóm chịu trách nhiệm sửa lỗi, cập nhật dependency và trả lời câu hỏi.
- **Version:** thay đổi input/output có thể ảnh hưởng template đang dùng; cần migration hoặc versioning.
- **Documentation:** mô tả, schema, TemplateExamples và hướng dẫn lỗi.
- **Observability:** log task ID, action ID, operation và correlation ID; không log secret.
- **Metrics:** số lần chạy, tỷ lệ thành công, latency, lỗi theo loại và số lần retry.
- **Credential:** theo dõi expiry, rotation và quyền tối thiểu.
- **Deprecation:** thông báo trước khi bỏ action; cung cấp action thay thế và kế hoạch chuyển template.
- **Compatibility:** kiểm tra API alpha, package Scaffolder và Backstage release trước khi nâng cấp.

Đặt tên theo dạng `provider:entity:verb`, namespace bằng tên tổ chức khi cần và ưu tiên camelCase cho action/step ID. Tránh đổi ID tùy tiện vì các template đang tham chiếu trực tiếp tới ID đó.

## 15. Bài tập thực hành

**Tình huống:** Platform Engineering có template tạo service. Các bước render skeleton, tạo GitHub repository và đăng ký Component vào Catalog đã được hỗ trợ bởi action hiện có. Tổ chức muốn thêm bước đăng ký service vào CMDB nội bộ, nhưng chưa có action tương ứng.

**Yêu cầu:**

1. Kiểm tra `/create/actions` và tài liệu built-in actions để xác nhận phần nào đã có.
2. Tìm action module hoặc action cộng đồng có thể tích hợp CMDB trước khi viết mới.
3. Giải thích vì sao thao tác CMDB là custom action, còn render/publish/register Catalog nên tiếp tục dùng action có sẵn.
4. Định nghĩa action ID, input schema, output schema và quyền cần thiết.
5. Tạo action `acme:service:register` dùng backend client được inject.
6. Đăng ký action trong Scaffolder backend module.
7. Kết hợp action riêng vào template sau bước publish repository.
8. Thiết kế idempotency/checkpoint và xử lý conflict khi record đã tồn tại.
9. Viết unit test cho happy path, input lỗi, API lỗi và retry.
10. Bổ sung TemplateExample, owner, log và tài liệu vận hành.

**Tiêu chí hoàn thành:** Không tạo action trùng chức năng có sẵn; action riêng chỉ phụ trách CMDB; input/output được kiểm tra; credential do backend quản lý; retry không tạo record trùng; template có thể đọc output của action để tạo link tới CMDB.

## 16. Checklist quyết định và review

- [ ] Đã xác định kết quả nghiệp vụ và trigger.
- [ ] Đã kiểm tra danh sách action đang cài tại `/create/actions`.
- [ ] Đã xem built-in action modules và action cộng đồng.
- [ ] Đã cân nhắc compose nhiều action hiện có.
- [ ] Đã xác định đây có phải phép biến đổi dữ liệu phù hợp với filter hay không.
- [ ] Đã xác định đây có phải tác vụ định kỳ/sự kiện phù hợp với provider/service hay không.
- [ ] Custom action chỉ làm một thao tác nghiệp vụ rõ ràng.
- [ ] Action ID có namespace và không trùng action khác.
- [ ] Input/output schema có mô tả, validation và kiểu dữ liệu ổn định.
- [ ] Credential và quyền được inject từ backend, không nhận tùy tiện từ form.
- [ ] Có timeout, error mapping, retry và idempotency phù hợp.
- [ ] Có test unit/integration và kiểm tra bảo mật.
- [ ] Có TemplateExamples và tài liệu.
- [ ] Có owner, versioning, metrics và kế hoạch deprecation.

## 17. Ghi nhớ

Trước khi viết custom action, hãy kiểm tra **action đang cài, built-in action modules và action cộng đồng**. Nếu có sẵn, cài và cấu hình; nếu nhiều bước đã có, kết hợp chúng trong template. Dùng custom filter cho phép biến đổi dữ liệu, provider/service cho đồng bộ nền, và custom action khi có một thao tác nghiệp vụ đặc thù được gọi trong Scaffolder. Một action tốt có contract nhỏ, schema rõ, quyền tối thiểu, output ổn định, xử lý retry/idempotency và test đầy đủ. Với DEVOPS_BACKSTAGE, cách lựa chọn này giữ Software Templates dễ bảo trì trong khi vẫn mở rộng được tích hợp nội bộ cần thiết.

## Tài liệu tham khảo

- [Backstage — Builtin Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage — Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/)
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage — Scaffolder Configuration](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage — Plugin Directory](https://backstage.io/plugins/)
- [Backstage — Community Plugins](https://github.com/backstage/community-plugins)
