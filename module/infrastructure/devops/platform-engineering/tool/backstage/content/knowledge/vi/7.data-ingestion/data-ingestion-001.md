# Phân biệt đăng ký Location, discovery và entity provider trong Backstage

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích dữ liệu đi vào Software Catalog từ nguồn bên ngoài qua những bước nào.
- Phân biệt **đăng ký Location**, **discovery** và **entity provider** theo mục tiêu, cách vận hành và quyền sở hữu dữ liệu.
- Cấu hình Location tĩnh trong `app-config.yaml` và hiểu quy trình đăng ký một repository hoặc tệp `catalog-info.yaml` từ giao diện Catalog Import.
- Cấu hình GitHub Discovery để tự tìm các descriptor trong tổ chức SCM.
- Mô tả cách entity provider đồng bộ dữ liệu từ hệ thống khác bằng full/delta mutation.
- Phân biệt provider với processor, hiểu Catalog Rules, readonly mode và cách xử lý entity bị orphan.
- Chọn cơ chế nạp dữ liệu phù hợp cho portal **DEVOPS_BACKSTAGE**.

## 1. Vì sao cần nhiều cách nạp dữ liệu?

Software Catalog của Backstage cần dữ liệu về Component, API, Resource, System, Domain, User, Group và các entity khác. Những dữ liệu này có thể nằm trong repository Git, hệ thống quản lý nhân sự, CMDB, nền tảng cloud hoặc một hệ thống nội bộ đã theo dõi phần mềm từ trước.

Backstage không yêu cầu mọi tổ chức phải nhập tay từng entity vào một cơ sở dữ liệu riêng. Thay vào đó, Catalog cung cấp nhiều cách để xác định nguồn dữ liệu và đưa entity vào pipeline xử lý. Ba cơ chế thường gặp là:

1. **Đăng ký Location:** chỉ cho Catalog biết nơi chứa một hoặc nhiều tệp entity descriptor. Đây là cách phù hợp khi một nhóm muốn đăng ký một repository hoặc tệp cụ thể.
2. **Discovery:** tự động tìm các descriptor ở phạm vi nguồn đã cấu hình, ví dụ quét các repository trong một GitHub organization theo path và filter. Cách này phù hợp khi số lượng repository lớn hoặc thay đổi thường xuyên.
3. **Entity provider:** lấy dữ liệu từ một hệ thống nguồn, chuyển đổi thành entity của Backstage và đồng bộ tập entity đó vào Catalog. Cách này phù hợp khi nguồn dữ liệu không được biểu diễn trực tiếp bằng `catalog-info.yaml` hoặc cần ánh xạ dữ liệu theo nghiệp vụ.

Ba cách này khác nhau ở **cách tìm nguồn**, **ai chịu trách nhiệm tạo entity** và **cách cập nhật/xóa dữ liệu**. Chúng có thể cùng tồn tại trong một Backstage app, miễn là ownership và quy tắc xung đột được thiết kế rõ ràng.

## 2. Nhìn toàn bộ pipeline nạp dữ liệu

Để hiểu đúng ba cơ chế, cần tách việc **lấy dữ liệu từ nguồn** khỏi việc **xử lý entity**. Một cách khái quát, pipeline của Catalog gồm các bước:

```mermaid
flowchart TD
    A[Git / SCM / HR / CMDB / hệ thống nội bộ] --> B{Cách đưa dữ liệu vào}
    B --> C[Location: đăng ký URL hoặc tệp]
    B --> D[Discovery provider: tìm descriptor tự động]
    B --> E[Entity provider: đọc và chuyển đổi dữ liệu nguồn]
    C --> F[Entity descriptor hoặc entity chưa xử lý]
    D --> F
    E --> F
    F --> G[Catalog processors]
    G --> H[Parse, validate, normalize, resolve references]
    H --> I[Catalog database]
    I --> J[Stitching và tính relations]
    J --> K[Software Catalog API và giao diện]
```

Các cơ chế đầu vào đưa dữ liệu tới Catalog; processor thực hiện các bước xử lý chung; stitching hoàn thiện entity và quan hệ trước khi giao diện sử dụng. Một entity provider có thể trực tiếp phát ra entity đã chuyển đổi từ hệ thống nguồn, nhưng entity đó vẫn đi qua pipeline processor trước khi trở thành entity hoàn chỉnh trong Catalog.

### 2.1. Provider và processor không phải một khái niệm

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Location/provider đầu vào** | Xác định tập nguồn hoặc tập entity gốc cần đồng bộ. | Static locations, dynamic location store, GitHub Discovery, HR entity provider. |
| **Processor** | Đọc, phân tích, biến đổi, xác thực hoặc bổ sung dữ liệu cho entity trong pipeline. | `UrlReaderProcessor`, processor phân tích descriptor, processor xử lý placeholder hoặc custom processor. |
| **Stitching** | Hoàn thiện entity sau xử lý và tính các quan hệ được suy ra từ metadata. | Tạo `ownedBy`, `partOf`, `providesApi`, `dependsOn` từ các trường trong `spec`. |

Discovery thường là một **entity provider** được tích hợp với hệ thống SCM. Processor không tự quyết định quét toàn bộ tổ chức GitHub; nó xử lý các entity/location đã được đưa vào pipeline. Đây là nhầm lẫn phổ biến khi mới tìm hiểu Catalog.

## 3. Đăng ký Location — khai báo rõ nơi chứa descriptor

### 3.1. Location là gì?

Một **Location** cho Catalog biết cách truy cập một nguồn chứa entity descriptor. Nguồn thường là một URL trỏ tới `catalog-info.yaml`, một tệp YAML khác hoặc một repository có thể được phân tích để tìm các descriptor.

Ví dụ, repository của `orders-api` chứa:

```text
orders-api/
├── catalog-info.yaml
├── README.md
├── mkdocs.yml
└── src/
```

Tệp `catalog-info.yaml` mô tả Component `orders-api`, owner, System, API được cung cấp và Resource phụ thuộc. Đăng ký Location đưa URL của tệp hoặc repository vào Catalog để Catalog đọc descriptor và xử lý các entity được khai báo.

**Đăng ký Location không đồng nghĩa với việc người dùng nhập toàn bộ entity vào một biểu mẫu.** Người đăng ký chủ yếu cung cấp địa chỉ nguồn; Catalog phân tích nội dung nguồn, kiểm tra policy và đưa entity vào xử lý.

### 3.2. Đăng ký một component từ giao diện

Trong Backstage app có Catalog Import được cấu hình, quy trình thông dụng như sau:

1. Mở mục **Create**.
2. Chọn **Register Existing Component**.
3. Nhập URL tới tệp `catalog-info.yaml` hoặc repository chứa descriptor.
4. Chọn **Analyze** để Catalog phân tích nguồn và hiển thị entity dự kiến được đăng ký.
5. Kiểm tra owner, kind, metadata, các tham chiếu và cảnh báo.
6. Chọn **Import** nếu kết quả phù hợp và người dùng có quyền thực hiện.
7. Mở Software Catalog, tìm entity vừa đăng ký và kiểm tra trang chi tiết.

```mermaid
flowchart TD
    A[Create] --> B[Register Existing Component]
    B --> C[Nhập URL file hoặc repository]
    C --> D[Analyze]
    D --> E{Kết quả hợp lệ và được phép?}
    E -->|Có| F[Import / đăng ký Location]
    E -->|Không| G[Sửa descriptor hoặc nguồn]
    G --> D
    F --> H[Catalog xử lý entity]
    H --> I[Entity xuất hiện trong Software Catalog]
```

Nếu repository chưa có descriptor, một số quy trình import có thể đề xuất tạo pull request chứa tệp mẫu. Nhóm ứng dụng cần review và merge thay đổi theo quy trình quản lý mã nguồn của tổ chức; việc tạo pull request không có nghĩa entity đã được đưa vào Catalog ngay lập tức.

### 3.3. Đăng ký Location qua cấu hình tĩnh

Nhóm nền tảng có thể khai báo các nguồn cố định trong `app-config.yaml`:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/orders-api/blob/main/catalog-info.yaml
```

`type: url` sử dụng URL reader processor tích hợp của Catalog. Để đọc nội dung từ GitHub, Backstage cần GitHub integration được cấu hình tương ứng để biết cách truy cập nguồn. Tương tự, với GitLab, Bitbucket hoặc SCM khác, cần cấu hình integration phù hợp.

Location tĩnh phù hợp cho các entity nền tảng hoặc nguồn nhỏ, ổn định, ví dụ:

- Các Group/User được quản lý trong repository tổ chức.
- Một số System hoặc Domain quan trọng do nhóm nền tảng duy trì.
- Các entity mẫu phục vụ local development.
- Những nguồn cấu hình mà tổ chức muốn kiểm soát trực tiếp trong repository triển khai Backstage.

Các Location khai báo trong `catalog.locations` là nguồn cấu hình tĩnh. Chúng **không thể bị xóa bằng Catalog Locations API**; muốn bỏ chúng phải sửa cấu hình và triển khai lại ứng dụng.

### 3.4. Location dạng file chỉ dành cho local/test

Catalog hỗ trợ `type: file` để đọc tệp trên filesystem của backend:

```yaml
catalog:
  locations:
    - type: file
      target: ../../examples/all.yaml
```

Đường dẫn được phân giải tương đối với working directory của backend; trong bộ khung Backstage thông dụng, đó thường là `packages/backend/`. Khi chạy container, cần bảo đảm tệp thực sự được copy vào container và đường dẫn đúng với working directory trong container.

`type: file` phù hợp cho phát triển local, test và dữ liệu ví dụ. Không nên dùng đường dẫn filesystem của một máy cá nhân làm nguồn production vì backend khác hoặc container khác có thể không có tệp đó. Tài liệu Catalog cũng lưu ý loại file này không hỗ trợ các placeholder như `$text`, `$json`, `$yaml` theo cách URL reader hỗ trợ.

### 3.5. Location động qua Catalog API

Catalog cung cấp Locations API để tạo, đọc, cập nhật và xóa Location động. Ví dụ API tạo Location là `POST /locations`. UI Catalog Import thường sử dụng các endpoint phân tích và đăng ký nguồn này.

Location động hữu ích khi:

- Người phát triển tự đăng ký repository của mình.
- Catalog Import cần ghi nhận một nguồn mới mà không sửa cấu hình backend.
- Một workflow nội bộ cần thêm Location theo quyền được cấp.

Khác với Location tĩnh, Location động được quản lý qua API. Tuy nhiên, API vẫn chịu các quy tắc quyền truy cập và policy của Catalog; không nên mở quyền đăng ký nguồn URL tùy ý cho mọi người dùng nếu backend có thể đọc những địa chỉ nội bộ nhạy cảm.

## 4. Discovery — tự tìm entity descriptor trong phạm vi nguồn

### 4.1. Discovery giải quyết vấn đề gì?

Đăng ký thủ công từng repository có thể phù hợp khi tổ chức có vài chục service, nhưng trở nên khó duy trì khi có hàng trăm hoặc hàng nghìn repository. Repository mới có thể bị quên đăng ký; tệp descriptor bị di chuyển hoặc xóa nhưng Location cũ vẫn còn; nhóm nền tảng phải xử lý nhiều yêu cầu lặp lại.

**Discovery** tự động tìm các vị trí chứa descriptor trong một phạm vi đã cấu hình. Ví dụ GitHub Discovery quét các repository của một organization hoặc GitHub App, tìm file theo `catalogPath`, áp dụng filter rồi đưa các Location tìm được vào Catalog.

Discovery thường được cung cấp bởi integration-specific entity provider. Nó không tự suy luận mọi thông tin nghiệp vụ từ source code; nguồn vẫn cần có descriptor theo định dạng Catalog hoặc quy tắc mapping do provider hỗ trợ.

### 4.2. GitHub Discovery

GitHub Discovery là ví dụ điển hình. Để sử dụng, backend cần cài module:

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github
```

Sau đó đăng ký module trong `packages/backend/src/index.ts`:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github'));
```

Thêm cấu hình provider trong `app-config.yaml`:

```yaml
catalog:
  providers:
    github:
      acmeProduction:
        organization: acme
        catalogPath: /catalog-info.yaml
        filters:
          branch: main
          repository: '.*'
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 3 }
```

Trong ví dụ:

- `github` là provider family do GitHub integration cung cấp.
- `acmeProduction` là provider ID của instance cấu hình; có thể đặt tên theo quy ước `camelCase`.
- `organization` xác định tổ chức GitHub cần quét.
- `catalogPath` chỉ vị trí tệp descriptor trong repository. Mặc định thường là `/catalog-info.yaml`; có thể dùng glob pattern như `/groups/**/*.yaml` khi cần tìm nhiều tệp.
- `filters.branch` giới hạn branch cần đọc; `filters.repository` là regular expression áp dụng cho tên repository.
- `schedule.frequency` đặt tần suất discovery; `schedule.timeout` giới hạn thời gian một lần chạy.

Có thể khai báo nhiều provider ID cho nhiều tổ chức, branch hoặc phạm vi khác nhau. Mỗi provider ID nên ổn định theo thời gian để Catalog quản lý tập entity thuộc provider đó nhất quán.

### 4.3. Cấu hình xác thực cho GitHub

Discovery cần quyền đọc repository và nội dung descriptor. Có thể dùng Personal Access Token hoặc GitHub App, tùy mô hình tổ chức. Với token cá nhân, tài liệu GitHub Discovery nêu scope `repo` là mức tối thiểu thường cần để đọc component trong repository private. Với GitHub App, cần cấp tối thiểu quyền đọc nội dung repository (`Contents: Read-only`) phù hợp với phạm vi cần quét.

Ví dụ cấu hình integration dùng token qua biến môi trường:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Không commit token vào repository. Trong môi trường production, nên ưu tiên credential quản lý tập trung như GitHub App khi phù hợp, giới hạn quyền và organization, theo dõi rate limit và có quy trình rotate/revoke.

### 4.4. Lọc phạm vi discovery

Discovery có thể được giới hạn để tránh ingest mọi repository:

```yaml
catalog:
  providers:
    github:
      acmeServices:
        organization: acme
        catalogPath: /platform/catalog-info.yaml
        filters:
          branch: main
          repository: '^(orders|payments|catalog)-.*$'
```

Một số lựa chọn filter khác tùy provider/version có thể gồm topic, visibility, archived repository hoặc xác thực Location có tồn tại. Hãy kiểm tra tài liệu integration đang sử dụng trước khi áp dụng vì tên trường và khả năng hỗ trợ phụ thuộc provider.

Nếu tổ chức có hàng nghìn repository, không nên quét quá dày. Mỗi lần discovery có thể gọi API SCM để liệt kê repository và đọc descriptor; tần suất quá cao có thể tiêu thụ rate limit, làm tăng tải backend và ảnh hưởng các tích hợp khác. Bắt đầu với lịch phù hợp, theo dõi log/metrics và điều chỉnh theo quy mô.

### 4.5. Discovery theo sự kiện

Một số integration hỗ trợ cập nhật dựa trên webhook hoặc event, ví dụ GitHub provider có thể nhận sự kiện `push` và `repository` khi Events backend cùng module tương ứng được cài và cấu hình. Cơ chế sự kiện giúp phản hồi nhanh hơn so với chỉ chờ lịch quét định kỳ.

Để dùng webhook, cần:

- Cấu hình webhook ở SCM trỏ về endpoint Events của Backstage.
- Cài Events backend và module chuyển sự kiện của integration.
- Xác minh chữ ký/secret webhook và giới hạn nguồn gửi.
- Vẫn duy trì chiến lược đồng bộ/đối soát phù hợp để xử lý event bị mất hoặc lỗi tạm thời.

Không phải mọi provider đều hỗ trợ event. Nếu integration chỉ có scheduled discovery, hãy sử dụng lịch chạy và quan sát rate limit phù hợp.

## 5. Entity provider — đồng bộ entity từ hệ thống nguồn

### 5.1. Khi nào cần entity provider?

Discovery phù hợp khi nguồn đã có các tệp `catalog-info.yaml` có thể tìm thấy. Nhưng nhiều hệ thống quản trị không lưu dữ liệu dưới định dạng Catalog. Ví dụ:

- HR system lưu nhân viên, email, phòng ban và quản lý trực tiếp.
- CMDB lưu application, database, cloud resource và quan hệ phụ thuộc.
- Hệ thống quản lý dịch vụ nội bộ lưu service owner, tier, SLA và trạng thái.
- Nền tảng cloud lưu account, cluster hoặc resource inventory.

Nếu muốn phản ánh các dữ liệu này trong Backstage, có thể viết **entity provider** để gọi API nguồn, chuyển đổi dữ liệu sang entity descriptor và gửi chúng vào Catalog. Entity provider là lớp tích hợp chịu trách nhiệm cho tập entity mà nó quản lý.

Ví dụ, HR system trả về:

```json
{
  "employeeId": "E-1024",
  "displayName": "Nguyen An",
  "email": "an@example.com",
  "department": "Platform Engineering"
}
```

Provider có thể chuyển thành User entity:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: nguyen-an
  title: Nguyen An
spec:
  profile:
    displayName: Nguyen An
    email: an@example.com
  memberOf:
    - platform-engineering
```

Đây chỉ là ví dụ rút gọn về mapping. Một provider thực tế cần xử lý định danh ổn định, dữ liệu thiếu, thay đổi tên/email, nhóm thành viên, annotation nguồn gốc và quy tắc bảo vệ dữ liệu cá nhân. Không tự tạo User/Group nếu tổ chức đã có một nguồn identity provider khác làm nguồn chuẩn.

### 5.2. Entity provider thực hiện công việc gì?

Một provider thường có các trách nhiệm:

1. Đọc cấu hình nguồn như URL, organization, credential, schedule hoặc ID instance.
2. Kết nối với hệ thống bên ngoài và lấy dữ liệu theo API, database hoặc event.
3. Chuyển dữ liệu nguồn thành `DeferredEntity` hoặc entity phù hợp với Catalog.
4. Gắn thông tin quản lý nguồn và origin location cần thiết.
5. Gửi mutation tới Catalog thông qua `EntityProviderConnection`.
6. Quản lý lỗi, retry, lịch chạy, log và metrics.

Provider có thể được khởi chạy định kỳ hoặc được kích hoạt bởi webhook/event. Thời điểm chạy của provider tách biệt với vòng lặp xử lý entity của Catalog.

### 5.3. Cấu trúc provider trong backend

Backstage CLI có thể tạo bộ khung provider module:

```bash
yarn new --select catalog-provider-module
```

CLI hỏi module ID rồi sinh package backend module chứa provider class, cấu hình, scheduling và phần kiểm thử. Cấu trúc điển hình:

```text
plugins/catalog-backend-module-inventory-provider/
├── config.d.ts
├── package.json
└── src/
    ├── index.ts
    ├── module.ts
    └── provider/
        ├── InventoryProvider.ts
        ├── InventoryProvider.test.ts
        └── readProviderConfigs.ts
```

Provider class triển khai interface `EntityProvider` từ `@backstage/plugin-catalog-node`. Module đăng ký provider vào Catalog thông qua `catalogProcessingExtensionPoint`.

Ví dụ phần đăng ký module:

```ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { catalogProcessingExtensionPoint } from '@backstage/plugin-catalog-node';
import { InventoryProvider } from './provider/InventoryProvider';

export const catalogModuleInventory = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'inventory-provider',
  register(env) {
    env.registerInit({
      deps: {
        config: coreServices.rootConfig,
        logger: coreServices.logger,
        scheduler: coreServices.scheduler,
        processing: catalogProcessingExtensionPoint,
      },
      async init({ config, logger, scheduler, processing }) {
        const providers = InventoryProvider.fromConfig(config, {
          logger,
          scheduler,
        });
        processing.addEntityProvider(providers);
      },
    });
  },
});
```

Đây là cấu trúc minh họa theo backend module system hiện đại. Phần `InventoryProvider.fromConfig` và class provider cần được cài đặt trong package; đoạn đăng ký không tự tạo kết nối tới hệ thống Inventory.

### 5.4. Provider name và bucket dữ liệu

Mỗi provider phải trả về tên ổn định qua `getProviderName()`. Catalog dùng tên này để nhận diện tập entity do provider quản lý. Không nên thay tên tùy tiện giữa các lần triển khai vì nó có thể làm Catalog coi provider cũ và provider mới là hai nguồn khác nhau.

Provider thường quản lý một hoặc nhiều instance. Ví dụ một provider có thể đồng bộ HR production và HR sandbox thành hai instance có ID khác nhau. Mỗi instance cần có provider name duy nhất và ổn định.

## 6. Full mutation và delta mutation

Entity provider cập nhật tập entity của mình bằng `connection.applyMutation()`. Có hai dạng mutation chính.

### 6.1. Full mutation — thay thế toàn bộ tập entity

Full mutation gửi toàn bộ snapshot mà provider hiện quản lý:

```ts
await connection.applyMutation({
  type: 'full',
  entities: entities.map(entity => ({
    entity,
    locationKey: 'inventory-provider:' + providerId,
  })),
});
```

Catalog tính toán khác biệt giữa snapshot mới và dữ liệu đã có trong bucket của provider. Entity còn trong snapshot được thêm/cập nhật; entity không còn xuất hiện trong snapshot sẽ bị loại khỏi bucket đó. Đây là lựa chọn phù hợp khi provider có thể lấy toàn bộ dữ liệu nguồn mỗi lần đồng bộ.

### 6.2. Delta mutation — chỉ gửi phần thay đổi

Delta mutation chỉ gửi entity mới/cập nhật và entity cần xóa:

```ts
await connection.applyMutation({
  type: 'delta',
  added: newEntities.map(entity => ({
    entity,
    locationKey: 'inventory-provider:' + providerId,
  })),
  removed: removedEntities.map(entity => ({
    entity,
    locationKey: 'inventory-provider:' + providerId,
  })),
});
```

Delta phù hợp với nguồn phát sự kiện thay đổi từng bản ghi, ví dụ webhook khi một application được tạo hoặc xóa. Provider cần bảo đảm event được xử lý idempotent, theo dõi thứ tự/cursor và có chiến lược đối soát để không bỏ sót thay đổi.

### 6.3. So sánh full và delta

| Tiêu chí | Full mutation | Delta mutation |
| --- | --- | --- |
| Dữ liệu gửi | Toàn bộ snapshot của provider | Chỉ entity được thêm/cập nhật/xóa |
| Cách phát hiện xóa | Entity không còn trong snapshot bị loại khỏi bucket | Provider phải gửi rõ danh sách `removed` |
| Phù hợp | API nguồn hỗ trợ truy vấn toàn bộ hoặc số lượng entity vừa phải | Event stream, webhook hoặc nguồn có change log đáng tin cậy |
| Độ phức tạp provider | Thường đơn giản hơn, dễ đối soát | Cao hơn; phải quản lý event, cursor và tính lặp an toàn |
| Rủi ro | Snapshot không đầy đủ có thể làm mất entity của bucket | Mất event có thể khiến Catalog không phản ánh trạng thái mới |

Trong cả hai trường hợp, provider chỉ sửa bucket của chính mình. Nó không được phép xóa tùy tiện entity thuộc Location hoặc provider khác.

## 7. Location key, source annotations và xử lý xung đột

### 7.1. Location key xác định nguồn sở hữu entity

Mỗi entity được provider gửi vào Catalog nên đi kèm `locationKey`. Đây là chuỗi opaque dùng để phân biệt nguồn tạo ra entity và giải quyết xung đột khi nhiều nguồn cùng phát ra một entity reference (kind, namespace, name).

Ví dụ:

```ts
const locationKey = 'inventory-provider:' + providerId;

await connection.applyMutation({
  type: 'full',
  entities: entities.map(entity => ({
    entity,
    locationKey,
  })),
});
```

Quy tắc khái quát:

- Nếu entity hiện tại không có location key, entity mới có thể thay thế theo cơ chế conflict resolution của Catalog.
- Nếu entity hiện tại đã có location key, nguồn mới chỉ có thể ghi đè khi location key khớp.
- Nếu entity chưa tồn tại, Catalog lưu entity cùng location key của nguồn gửi.

Vì vậy, location key cần **duy nhất theo nguồn và ổn định theo thời gian**. Không dùng một giá trị ngẫu nhiên mới mỗi lần chạy; cũng không dùng chung một key cho các provider instance độc lập.

### 7.2. Managed-by-location và origin-location

Entity do provider phát ra cần có annotation:

- `backstage.io/managed-by-location`: vị trí/nguồn mà provider dùng để quản lý entity.
- `backstage.io/managed-by-origin-location`: vị trí nguồn gốc nơi dữ liệu được khai báo hoặc lấy ra.

Thiếu các annotation này có thể khiến entity không được chấp nhận hoặc phát sinh cảnh báo trong log. Với provider đồng bộ từ HR, CMDB hoặc API nội bộ, hãy chọn giá trị có thể truy vết được, ví dụ `hr-system:employees` hoặc URL của endpoint/nguồn dữ liệu theo quy ước nội bộ.

Ví dụ rút gọn:

```ts
import {
  ANNOTATION_LOCATION,
  ANNOTATION_ORIGIN_LOCATION,
} from '@backstage/catalog-model';

const entity = {
  apiVersion: 'backstage.io/v1alpha1',
  kind: 'User',
  metadata: {
    name: 'nguyen-an',
    annotations: {
      [ANNOTATION_LOCATION]: 'hr-system:employees',
      [ANNOTATION_ORIGIN_LOCATION]: 'hr-system:employees',
    },
  },
  spec: {
    profile: {
      displayName: 'Nguyen An',
      email: 'an@example.com',
    },
    memberOf: ['platform-engineering'],
  },
};
```

Đây là entity minh họa. Provider thực tế cần ánh xạ `memberOf` tới Group entity hợp lệ và bảo đảm nguồn danh tính được tổ chức cho phép sử dụng.

## 8. Catalog Rules và quyền đăng ký entity

Catalog có cơ chế **rules** để giới hạn kind được phép ingest từ một nguồn. Mặc định, Catalog thường cho phép các kind `Component`, `API` và `Location`. Nếu muốn ingest các kind khác như `User`, `Group`, `System`, `Domain`, `Resource`, `Template` hoặc kind mở rộng, cần khai báo rule phù hợp.

Ví dụ cho phép các kind phổ biến trên toàn Catalog:

```yaml
catalog:
  rules:
    - allow: [Component, API, Location, User, Group, System, Domain, Resource]
```

Khi khai báo `catalog.rules`, giá trị mới **thay thế** danh sách mặc định; vì vậy phải giữ lại các kind mặc định mà tổ chức vẫn muốn ingest. Nếu vô tình khai báo chỉ `Group`, các entity Component/API có thể bị từ chối.

Có thể giới hạn rule ở từng Location:

```yaml
catalog:
  rules:
    - allow: [Component, API, Location]
  locations:
    - type: url
      target: https://github.com/acme/org-data/blob/main/org.yaml
      rules:
        - allow: [User, Group]
```

Trong ví dụ, nguồn `org.yaml` được phép cung cấp User và Group; các Location khác vẫn theo rule toàn cục. Điều này hữu ích khi tổ chức muốn tách nguồn nhân sự/tổ chức khỏi nguồn component.

Rules là policy về **kind được phép ingest từ nguồn**, không thay thế authentication/authorization. Người dùng vẫn cần quyền gọi API đăng ký Location; backend vẫn cần giới hạn nguồn URL có thể đọc và credential dùng để truy cập nguồn.

## 9. Readonly mode và vòng đời nguồn dữ liệu

### 9.1. Catalog readonly

Nếu tổ chức muốn Catalog chỉ phản ánh các nguồn do nhóm nền tảng cấu hình hoặc provider quản lý, có thể bật:

```yaml
catalog:
  readonly: true
```

Readonly mode vô hiệu hóa việc đăng ký và xóa Location qua Catalog Locations API. Điều này phù hợp với mô hình Backstage làm bản mirror từ nguồn dữ liệu bên ngoài. Tuy nhiên, plugin dựa vào Catalog API để tạo/cập nhật/xóa Location, chẳng hạn quy trình Catalog Import, sẽ không hoạt động như trước.

Readonly không có nghĩa Catalog ngừng ingest dữ liệu. Static Location và discovery/entity provider vẫn có thể đưa entity vào qua pipeline của chúng. Cần kiểm tra cách từng plugin tích hợp hoạt động trước khi bật chế độ này.

### 9.2. Entity orphaned

Entity có thể trở thành **orphaned** khi nguồn gốc không còn được Catalog quản lý hoặc khi descriptor bị di chuyển/xóa mà Location cũ chưa được cập nhật. Theo mặc định, Catalog tự động loại bỏ entity orphaned. Nếu tổ chức muốn giữ lại các entity này để điều tra hoặc phục vụ chuyển đổi nguồn, có thể cân nhắc `catalog.orphanStrategy: keep`.

Ví dụ:

```yaml
catalog:
  orphanStrategy: keep
```

Không nên bật `keep` chỉ để che lỗi đăng ký Location. Cần có quy trình phát hiện, gán owner và dọn dẹp entity không còn nguồn đáng tin cậy; nếu không, Catalog sẽ chứa thông tin lỗi thời.

### 9.3. Provider bị gỡ khỏi cấu hình

Khi một entity provider từng cung cấp dữ liệu bị loại khỏi cấu hình, Catalog mặc định có thể xóa các entity do provider đó quản lý. Có thể thay đổi hành vi này bằng:

```yaml
catalog:
  orphanProviderStrategy: keep
```

Nếu muốn giữ entity nhưng tạm dừng provider, tài liệu Catalog khuyến nghị cân nhắc giữ provider trong cấu hình và đặt lịch chạy rất dài thay vì xóa provider hoàn toàn. Trước khi thay provider, hãy xác định tập entity của provider cũ, provider mới, location key và kế hoạch chuyển giao để tránh mất dữ liệu hoặc tạo entity trùng.

## 10. So sánh ba cơ chế và cách lựa chọn

| Tiêu chí | Đăng ký Location | Discovery | Entity provider |
| --- | --- | --- | --- |
| Đầu vào | URL tới file/repository hoặc đường dẫn file local | Phạm vi nguồn và quy tắc tìm kiếm | API, database, event hoặc hệ thống nguồn |
| Ai xác định entity? | Nhóm ứng dụng/nhóm nền tảng viết descriptor | Nhóm ứng dụng viết descriptor; discovery tìm tự động | Provider ánh xạ dữ liệu nguồn thành entity |
| Cách tìm nguồn | Người dùng hoặc cấu hình chỉ rõ | Provider quét theo filter/path | Provider gọi nguồn dữ liệu và đọc bản ghi |
| Cập nhật | Catalog đọc lại Location theo pipeline | Discovery chạy theo lịch hoặc event, cập nhật các Location tìm thấy | Full/delta mutation theo lịch hoặc event |
| Mức tùy biến | Thấp đến vừa | Vừa, phụ thuộc integration | Cao, cần code mapping và vận hành |
| Trường hợp phù hợp | Repository/descriptor ít, nguồn cụ thể | Nhiều repository trong SCM, có quy ước descriptor | HR, CMDB, inventory, hệ thống không lưu Catalog YAML |
| Trách nhiệm chính | Chủ sở hữu descriptor và người đăng ký nguồn | Chủ sở hữu repository và nhóm nền tảng cấu hình provider | Nhóm tích hợp/provider và chủ sở hữu dữ liệu nguồn |

Một quyết định thực tế cho DEVOPS_BACKSTAGE:

- Dùng **Location** cho một số entity cấu hình chung do nhóm nền tảng kiểm soát, hoặc cho phép nhóm ứng dụng đăng ký repository qua Catalog Import.
- Dùng **GitHub/GitLab discovery** khi tổ chức có nhiều repository cùng tuân theo quy ước `catalog-info.yaml`.
- Dùng **entity provider** để đồng bộ User/Group từ HR hoặc thông tin tài sản từ CMDB/cloud nếu dữ liệu nguồn không được quản lý trong repository descriptor.
- Dùng **custom processor** khi cần biến đổi hoặc bổ sung dữ liệu của entity trong pipeline, nhưng không cần tự quản lý một tập snapshot/bucket nguồn độc lập.

## 11. Cấu hình và vận hành Catalog ở quy mô tổ chức

### 11.1. Tách nguồn dữ liệu theo ownership

Mỗi nguồn cần một chủ sở hữu rõ ràng:

| Dữ liệu | Nguồn sự thật thường gặp | Chủ sở hữu nội dung | Cơ chế phù hợp |
| --- | --- | --- | --- |
| Component, API, Resource | Repository của ứng dụng | Nhóm ứng dụng | Location hoặc discovery |
| User, Group, membership | HR/Identity provider | IAM/IT hoặc HR | Identity provider hoặc entity provider theo kiến trúc |
| System, Domain | Repository quản trị nền tảng hoặc hệ thống kiến trúc | Nhóm nền tảng và chủ sở hữu nghiệp vụ | Static Location hoặc provider |
| Cloud resource | Cloud inventory/CMDB | Nhóm cloud/platform | Entity provider hoặc integration chuyên biệt |

Không nên để hai nguồn cùng ghi cùng một entity reference nếu không có quy tắc ưu tiên và chuyển giao rõ ràng. Khi trùng `kind`, namespace và name, Catalog phải giải quyết xung đột theo nguồn quản lý; điều này có thể khiến entity từ nguồn khác bị bỏ qua.

### 11.2. Điều chỉnh processing interval

Catalog có vòng lặp xử lý entity theo chu kỳ. Có thể cấu hình khoảng thời gian gợi ý:

```yaml
catalog:
  processingInterval: { minutes: 45 }
```

Đây là thời gian tối thiểu gợi ý giữa các lần xử lý một entity; Catalog có thể kéo giãn khoảng chạy để phân tán tải. Đặt quá thấp có thể làm cạn rate limit của SCM hoặc hệ thống nguồn được processor truy cập. Discovery provider có schedule riêng, vì vậy cần điều chỉnh cả lịch discovery lẫn processing interval theo lưu lượng thực tế.

### 11.3. Theo dõi lỗi ingest

Khi entity không xuất hiện, kiểm tra lần lượt:

1. Nguồn URL/file có truy cập được bằng credential của backend không?
2. Descriptor có cú pháp YAML hợp lệ và đúng cấu trúc entity không?
3. Catalog Rules có cho phép kind đó không?
4. Provider có chạy và có phát ra Location/entity không?
5. Processor có log lỗi parsing, validation, placeholder hoặc policy không?
6. Entity reference có trùng với entity từ nguồn khác không?
7. Entity có bị orphan cleanup hoặc provider bucket thay đổi không?

Catalog có thể ghi lỗi processing vào log và phát sự kiện Catalog error qua Events plugin nếu hệ thống đã cấu hình. Nhóm nền tảng nên theo dõi các lỗi này để nhóm ứng dụng biết entity nào chưa được ingest và vì sao.

## 12. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Import thành công nhưng không thấy Component | Descriptor không chứa entity hợp lệ, bị policy từ chối hoặc lỗi parsing. | Kiểm tra kết quả Analyze, log backend, YAML và Catalog Rules. |
| Backend không đọc được URL GitHub | Chưa cấu hình integration hoặc credential không có quyền đọc repository. | Cấu hình GitHub integration, kiểm tra PAT/GitHub App permissions và URL. |
| Static Location không xóa được qua UI/API | Location được khai báo trong `catalog.locations`. | Xóa hoặc sửa cấu hình tĩnh rồi triển khai lại app. |
| Repository mới không xuất hiện | Discovery chưa được cài, sai organization/path/filter/branch hoặc chưa tới lịch chạy. | Kiểm tra module backend, provider config, credential và log scheduler. |
| Discovery không thấy descriptor ở thư mục con | `catalogPath` chỉ tìm ở root hoặc glob không khớp. | Cấu hình path/glob phù hợp với vị trí thực tế của tệp. |
| Discovery bị rate limit | Lịch quét quá dày hoặc số repository lớn. | Giãn schedule, giảm phạm vi filter, dùng GitHub App hoặc event support nếu phù hợp. |
| Entity từ HR không xuất hiện | Provider không được đăng ký, lỗi kết nối, entity thiếu annotation hoặc mutation sai. | Kiểm tra module registration, log provider, annotation nguồn và mutation. |
| Entity cũ biến mất sau khi thay provider | Provider mới có ID/location key khác hoặc provider cũ bị gỡ và orphan policy xóa dữ liệu. | Lập kế hoạch chuyển giao provider bucket, xem lại `orphanProviderStrategy`. |
| Entity trùng tên bị bỏ qua hoặc không thể ghi đè | Nhiều nguồn phát cùng entity reference nhưng location key khác nhau. | Chỉ định một nguồn sự thật hoặc thực hiện chuyển quyền sở hữu nguồn theo quy trình. |
| Group/User bị từ chối | Catalog Rules không cho phép kind hoặc source không được phép cung cấp. | Bổ sung rule phù hợp và kiểm tra policy của Location/provider. |
| `readonly: true` làm Catalog Import lỗi | Readonly chặn thao tác đăng ký/xóa Location qua API. | Chọn quy trình static/discovery/provider hoặc tắt readonly theo chính sách nếu cần import động. |

## 13. Bài thực hành: chọn cơ chế nạp dữ liệu cho DEVOPS_BACKSTAGE

### Đề bài

Portal nội bộ cần nạp ba nhóm dữ liệu:

1. Repository ứng dụng trong GitHub organization `acme` đều có `catalog-info.yaml` ở root.
2. Một repository quản trị chứa entity Domain và System do nhóm nền tảng review.
3. HR API cung cấp danh sách nhân viên và phòng ban; dữ liệu này cần trở thành User/Group trong Catalog.

Hãy đề xuất cơ chế cho từng nguồn, giải thích vì sao, và phác thảo cấu hình/luồng ingest. Không cần kết nối credential thật.

### Bước 1. GitHub repositories — Discovery

Chọn GitHub Discovery vì có nhiều repository cùng tuân theo descriptor convention. Cài `@backstage/plugin-catalog-backend-module-github`, đăng ký module và cấu hình organization, branch, path, filter và schedule. Kiểm tra quyền đọc nội dung repository bằng GitHub App hoặc token được cấp scope phù hợp.

### Bước 2. Repository quản trị — Location

Chọn static URL Location nếu nguồn Domain/System ít thay đổi và nhóm nền tảng kiểm soát trực tiếp trong cấu hình. Nếu muốn nhóm ứng dụng hoặc quản trị viên đăng ký nguồn qua UI, dùng Location động và cấp quyền phù hợp. Đảm bảo rule cho phép các kind Domain/System ở nguồn này.

### Bước 3. HR API — Entity provider

Chọn custom entity provider vì HR API không phát hành `catalog-info.yaml`. Provider đọc nhân viên/phòng ban, ánh xạ sang User/Group, gắn source annotations và gửi full mutation theo snapshot hoặc delta mutation theo event/change log. Xác định HR là nguồn sự thật cho User/Group và không để một nguồn thủ công khác ghi trùng entity.

### Bước 4. Vẽ pipeline

```mermaid
flowchart TD
    GH[GitHub organization acme] --> DISC[GitHub Discovery]
    REPO[Repository quản trị] --> LOC[Static Location]
    HR[HR API] --> EP[HR Entity Provider]
    DISC --> CAT[Catalog processing]
    LOC --> CAT
    EP --> CAT
    CAT --> RULE[Validation và Catalog Rules]
    RULE --> DB[(Catalog database)]
    DB --> UI[Software Catalog]
```

### Bước 5. Tiêu chí hoàn thành

- [ ] Phân biệt được Location, discovery provider và entity provider.
- [ ] Chọn đúng cơ chế cho ba nguồn dữ liệu và giải thích được lý do.
- [ ] Nêu được nơi cấu hình `catalog.locations`, `catalog.providers` và Catalog Rules.
- [ ] Mô tả được vai trò processor sau khi entity được ingest.
- [ ] Giải thích được full/delta mutation và location key của provider.
- [ ] Xác định được cách bảo vệ credential, giới hạn nguồn và theo dõi lỗi.

### Câu hỏi tự kiểm tra

**1. Đăng ký một URL tới `catalog-info.yaml` có phải là discovery không?**

Không. Đây là đăng ký một Location cụ thể. Discovery quét một phạm vi nguồn theo quy tắc để tự tìm nhiều descriptor.

**2. GitHub Discovery có tự tạo metadata owner nếu repository không có descriptor không?**

Không nên giả định như vậy. Discovery tìm vị trí descriptor theo path và filter. Entity cần có nội dung hợp lệ; một số luồng import có thể đề xuất pull request tạo descriptor mẫu, nhưng đó là quy trình khác cần được review.

**3. Entity provider có thay thế processor không?**

Không. Provider lấy và phát entity gốc từ hệ thống nguồn. Processor xử lý các entity/location sau khi chúng được đưa vào Catalog pipeline.

**4. Khi nào dùng full mutation thay vì delta mutation?**

Full phù hợp khi provider lấy được snapshot đầy đủ mỗi lần chạy. Delta phù hợp khi nguồn phát thay đổi từng bản ghi và provider có thể theo dõi chính xác các entity thêm/cập nhật/xóa.

**5. `catalog.readonly: true` có dừng GitHub Discovery không?**

Không. Readonly chặn đăng ký và xóa Location qua Catalog API. Các nguồn tĩnh và provider vẫn có thể ingest entity theo cơ chế tương ứng.

## Tài liệu tham khảo

- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/): static locations, processors, provider options, rules, readonly và orphan strategy.
- [Backstage — Registering a Component](https://backstage.io/docs/getting-started/register-a-component/): quy trình Analyze và Import một entity hoặc repository.
- [Backstage — GitHub Discovery](https://backstage.io/docs/integrations/github/discovery/): cài đặt, cấu hình provider, filters, schedule, webhook và rate limits.
- [Backstage — Custom Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/entity-providers/): EntityProvider interface, module registration, full/delta mutation và location keys.
- [Backstage — Catalog Locations API](https://backstage.io/docs/features/software-catalog/api/locations/): tạo, đọc, cập nhật và xóa Location qua API.
- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/): tổng quan cách Catalog nhận, xử lý và phục vụ entity.

## Kết luận

Đăng ký Location, discovery và entity provider là ba cách xác định nguồn dữ liệu cho Software Catalog. **Location** phù hợp khi đã biết rõ URL hoặc repository cần đăng ký; **discovery** phù hợp khi cần tự tìm descriptor trong một phạm vi SCM; **entity provider** phù hợp khi phải đồng bộ và chuyển đổi dữ liệu từ hệ thống bên ngoài. Sau khi được đưa vào Catalog, dữ liệu tiếp tục qua processor, policy, database và stitching trước khi xuất hiện trên giao diện. Chọn đúng cơ chế, xác định một nguồn sự thật cho mỗi entity và theo dõi vòng đời nguồn sẽ giúp Catalog của DEVOPS_BACKSTAGE chính xác, có thể mở rộng và dễ vận hành.
