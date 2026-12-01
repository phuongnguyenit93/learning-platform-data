# Kết nối nguồn dữ liệu ngoài bằng provider thích hợp

> **Chương: Nạp dữ liệu.** Trong **DEVOPS_BACKSTAGE**, Software Catalog cần phản ánh thông tin phần mềm và ownership đang được quản lý ở Git, hệ thống danh tính, CMDB hoặc các nền tảng nội bộ. Backstage cung cấp nhiều cách nạp dữ liệu: location, integration, entity provider và processor. Chọn đúng cơ chế giúp dữ liệu đồng bộ có kiểm soát, tránh tạo bản sao và giữ được nguồn có thẩm quyền.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt integration, catalog location, entity provider và catalog processor.
2. Chọn provider phù hợp với nguồn dữ liệu và loại entity cần đồng bộ.
3. Cấu hình GitHub Discovery để phát hiện descriptor trong các repository.
4. Cấu hình GitHub Org provider để đồng bộ User và Group, đồng thời phân biệt đồng bộ danh tính với đăng nhập.
5. Thiết kế luồng đồng bộ định kỳ hoặc theo sự kiện từ một hệ thống ngoài.
6. Hiểu full mutation, delta mutation, quyền sở hữu entity và hành vi xóa dữ liệu.
7. Xử lý pagination, rate limit, lỗi nguồn, dữ liệu trùng, thay đổi schema và quan hệ không phân giải.
8. Xây dựng tiêu chí bảo mật và vận hành cho các tích hợp của portal.

## 2. Bài toán: dữ liệu phần mềm đang nằm ở nhiều hệ thống

Một tổ chức thường đã có các nguồn quản lý dữ liệu trước khi triển khai Backstage:

- **GitHub/GitLab/Bitbucket/Azure DevOps:** repository, descriptor, source code và thông tin dự án.
- **GitHub Organization, LDAP hoặc Microsoft Entra ID:** người dùng, nhóm và cấu trúc tổ chức.
- **CMDB hoặc service registry nội bộ:** hệ thống, ứng dụng, tài nguyên, owner và thông tin vận hành.
- **Cloud/Kubernetes:** cluster, workload, namespace và trạng thái runtime.
- **CI/CD và monitoring:** pipeline, release, deployment, metric và health.

Nếu nhập thủ công tất cả dữ liệu vào nhiều file YAML riêng lẻ, thông tin sẽ nhanh chóng lệch khỏi nguồn gốc. Ví dụ, một nhân viên chuyển team trong hệ thống danh tính nhưng owner của hàng chục Component vẫn giữ Group cũ; repository bị archive nhưng entity vẫn tồn tại; hoặc CMDB cập nhật service ID nhưng Catalog chưa biết.

Mục tiêu của data ingestion là **đưa dữ liệu từ nguồn có thẩm quyền vào mô hình entity của Backstage**, sau đó để Catalog chuẩn hóa, kiểm tra, liên kết và cung cấp cho các plugin.

```mermaid
flowchart LR
  GH["Git repositories"] --> P1["GitHub Discovery"]
  ID["Identity directory"] --> P2["Org / Directory Provider"]
  CMDB["CMDB / Service Registry"] --> P3["Custom Entity Provider"]
  P1 --> CAT["Backstage Catalog"]
  P2 --> CAT
  P3 --> CAT
  K8S["Kubernetes / Cloud"] --> OBS["Runtime integration"]
  CI["CI/CD / Monitoring"] --> OBS
  CAT --> UI["Developer Portal"]
  OBS --> UI
```

Catalog metadata và runtime data có thể cùng xuất hiện trên một trang entity nhưng không nhất thiết được nạp theo cùng cơ chế. Ví dụ, owner có thể đến từ directory provider, Component đến từ Git repository, còn trạng thái Pod đến từ Kubernetes plugin.

## 3. Bốn khái niệm cần phân biệt

### 3.1 Integration: kết nối và truy cập nguồn

Integration cung cấp cách Backstage giao tiếp với một hệ thống ngoài. Tùy integration, nó có thể cung cấp URL reader, API client hoặc cơ chế credentials cho plugin.

Ví dụ GitHub integration trong `app-config.yaml`:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Token là biến môi trường do backend nhận từ secret store hoặc môi trường triển khai. Không commit token thật vào Git. Integration này cho phép các phần của Backstage truy cập GitHub theo cấu hình; bản thân nó không tự quyết định repository nào sẽ được đưa vào Catalog.

### 3.2 Location: chỉ ra một descriptor cụ thể

Location là tham chiếu tới nguồn có thể chứa entity descriptor, thường là một URL tới `catalog-info.yaml`:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payments-service/blob/main/catalog-info.yaml
```

Cách này phù hợp khi số lượng location nhỏ, danh sách được quản lý tĩnh hoặc bạn muốn đăng ký một descriptor cụ thể. Catalog dùng URL reader và integration tương ứng để đọc file.

### 3.3 Entity Provider: đồng bộ một tập entity từ nguồn ngoài

Entity provider là thành phần đứng ở ranh giới nguồn dữ liệu và Catalog. Provider quyết định khi nào lấy dữ liệu, cách phân trang, chuyển đổi thành entity và gửi các thay đổi vào Catalog.

Dùng provider khi muốn đồng bộ từ một hệ thống nguồn theo lịch hoặc sự kiện, ví dụ:

- Quét tổ chức GitHub để tìm repository có `catalog-info.yaml`.
- Lấy danh sách User/Group từ GitHub Organization hoặc directory.
- Chuyển các bản ghi service trong CMDB thành Component/Resource.
- Đồng bộ tài nguyên từ một service registry nội bộ.

Provider quản lý tập entity do chính provider đó cung cấp. Vì vậy định danh provider phải ổn định và mỗi entity nên có một nguồn sở hữu rõ ràng.

### 3.4 Processor: xử lý entity trong Catalog pipeline

Processor tham gia vào vòng xử lý entity của Catalog. Processor có thể parse, validate, làm giàu metadata, tạo quan hệ hoặc phát hiện entity con theo logic được thiết kế.

Dùng processor khi cần:

- Chuẩn hóa hoặc bổ sung field dựa trên entity đã được nạp.
- Kiểm tra quy tắc của một kind hoặc metadata.
- Xử lý một loại location tùy chỉnh.

Nếu mục tiêu là gọi một API ngoài theo lịch để đồng bộ hàng nghìn bản ghi, Entity Provider thường phù hợp hơn. Processor chạy trong processing loop chung; một lời gọi API chậm ở processor có thể làm chậm xử lý của các entity khác.

### 3.5 So sánh nhanh

| Cơ chế | Trách nhiệm chính | Chọn khi |
|---|---|---|
| Integration | Cung cấp kết nối, URL reader và credentials | Plugin cần truy cập Git/Cloud/Directory |
| Location | Đăng ký nguồn descriptor cụ thể | Danh sách nguồn nhỏ và quản lý tĩnh |
| Entity Provider | Khám phá và đồng bộ tập entity từ nguồn có thẩm quyền | Đồng bộ định kỳ hoặc theo event |
| Processor | Validate, transform, enrich entity trong Catalog pipeline | Xử lý entity đã được nạp hoặc location tùy chỉnh |

```mermaid
flowchart TD
  SRC["Nguồn dữ liệu ngoài"] --> CONN["Integration / API client"]
  CONN --> DISC["Entity Provider<br/>lấy và chuyển đổi dữ liệu"]
  DISC --> RAW["Entity đầu vào"]
  LOC["Catalog Location"] --> READ["URL reader / location processor"]
  READ --> RAW
  RAW --> PROC["Catalog processing pipeline"]
  PROC --> VAL["Validate + enrich + relations"]
  VAL --> DB["Catalog database"]
  DB --> API["Catalog API"]
  API --> UI["Portal UI"]
```

## 4. Chọn provider theo loại nguồn dữ liệu

Không có một provider chung phù hợp cho mọi hệ thống. Hãy bắt đầu bằng câu hỏi: nguồn ngoài đang quản lý loại dữ liệu nào và Backstage cần tạo entity kind nào?

| Nguồn dữ liệu | Dữ liệu cần đưa vào Catalog | Cách tích hợp phù hợp | Lưu ý |
|---|---|---|---|
| GitHub repositories | Component/API/descriptor trong repo | GitHub Discovery provider | Quét repository có catalog file theo path/filter |
| GitHub Organization | User và Group | GitHub Org provider | Đồng bộ tổ chức, không cung cấp đăng nhập |
| LDAP / Microsoft Entra ID | User, Group và quan hệ tổ chức | Directory provider tương ứng | Ánh xạ thuộc tính và namespace |
| GitLab/Bitbucket/Azure DevOps | Descriptor hoặc metadata repository | Integration/provider của SCM hoặc location | Chọn module đúng SCM và phiên bản |
| CMDB / service registry | Component, Resource, System | Custom Entity Provider | Cần mapping và quản lý vòng đời entity |
| Kubernetes | Runtime resources và trạng thái workload | Kubernetes plugin/integration | Phân biệt runtime view với catalog ownership |
| CI/CD / Monitoring | Pipeline, deployment, metric, health | Plugin/API integration chuyên biệt | Thường hiển thị trạng thái vận hành thay vì tạo Component mới |

Một nguồn có thể cung cấp nhiều loại dữ liệu. Ví dụ GitHub vừa có thể cung cấp descriptor cho Component, vừa cung cấp User/Group qua provider khác. Hai luồng này cần cấu hình và quyền truy cập riêng.

## 5. Ví dụ 1: GitHub Discovery cho repository

GitHub Discovery tìm repository trong một organization hoặc GitHub App và phát hiện file descriptor theo đường dẫn được cấu hình. Đây là lựa chọn phù hợp khi nhiều repository tuân theo một quy ước chung như `catalog-info.yaml` ở thư mục gốc.

### 5.1 Cài backend module

GitHub entity provider không mặc định có sẵn trong mọi backend. Cài module:

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github
```

Đăng ký module trong `packages/backend/src/index.ts` của backend system mới:

```ts
const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github'));

// Các plugin backend khác...
backend.start();
```

Nếu backend đã có `createBackend()` và đăng ký Catalog plugin, chỉ bổ sung module phù hợp vào cấu trúc hiện có. Không tạo một backend instance thứ hai.

### 5.2 Cấu hình GitHub integration

Trong `app-config.yaml`:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Đặt `GITHUB_TOKEN` trong môi trường backend hoặc secret manager. Với repository private, token cần quyền đọc nội dung repository; tài liệu GitHub integration nêu scope `repo` cho Personal Access Token. Với GitHub App, cấp quyền tối thiểu phù hợp, trong đó quyền `Contents: Read-only` đủ cho việc đọc component descriptor theo hướng dẫn GitHub Discovery.

Với tổ chức lớn, GitHub App thường cho mô hình quyền và giới hạn API rõ ràng hơn. Kiểm tra lại quyền trên đúng organization và installation; có credentials trong config chưa chứng minh App đã được cài vào tổ chức.

### 5.3 Cấu hình discovery provider

Ví dụ:

```yaml
catalog:
  providers:
    github:
      acmeRepositories:
        organization: acme
        catalogPath: /catalog-info.yaml
        filters:
          branch: main
          repository: '.*'
          topic:
            include:
              - backstage-catalog
            exclude:
              - archived-experiments
        schedule:
          frequency:
            minutes: 30
          timeout:
            minutes: 3
```

Giải thích:

- `github` là nhóm cấu hình provider của GitHub Discovery.
- `acmeRepositories` là provider ID do bạn đặt; cần giữ ổn định qua các lần triển khai.
- `organization` xác định organization cần quét.
- `catalogPath` xác định đường dẫn descriptor trong repository; mặc định phổ biến là `/catalog-info.yaml`.
- `filters.branch` chọn branch. Ví dụ `main`; giá trị branch filter không dùng dấu slash.
- `filters.repository` là regular expression lọc tên repository.
- `filters.topic` lọc GitHub repository topics; ví dụ chỉ nhận repo có topic `backstage-catalog` và loại repo có topic `archived-experiments`.
- `schedule.frequency` đặt chu kỳ chạy; `schedule.timeout` giới hạn thời gian một lần chạy.

Các filter là ví dụ minh họa. Hãy chọn pattern và topic theo quy ước thực tế, tránh quét toàn bộ tổ chức khi chỉ cần một tập repository.

### 5.4 Kiểm tra kết quả discovery

1. Xác nhận GitHub module đã được cài và backend khởi động không lỗi.
2. Kiểm tra integration trỏ đúng GitHub host và credentials có quyền đọc.
3. Đảm bảo repository có descriptor ở branch và path khớp cấu hình.
4. Kiểm tra repository có thỏa các filter không.
5. Chờ lần chạy provider đầu tiên hoặc kiểm tra scheduler/provider logs.
6. Mở Catalog, tìm entity theo `metadata.name`.
7. Xác nhận source location và owner/reference được xử lý đúng.

Discovery provider phát hiện location/entity descriptor. Nó không tự sửa YAML thiếu owner hoặc biến mọi repository thành Component hợp lệ. Repository không có file ở `catalogPath` hoặc không thỏa filter sẽ không được phát hiện.

## 6. Ví dụ 2: GitHub Org provider cho User và Group

GitHub Org provider lấy dữ liệu tổ chức như teams và members để tạo entity `Group` và `User` trong Catalog. Đây là luồng bổ sung cho GitHub Discovery:

- GitHub Discovery: repository → descriptor → Component/API/Resource...
- GitHub Org: organization/team/member → Group/User.

**GitHub Org provider không phải authentication provider.** Nó tạo dữ liệu tổ chức trong Catalog; người dùng đăng nhập Backstage qua auth provider được cấu hình riêng.

### 6.1 Cài module

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github-org
```

Đăng ký trong backend:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github-org'));
```

Nếu đang dùng cả GitHub Discovery, giữ cả hai module trong cùng backend. Chúng phục vụ hai nguồn entity khác nhau.

### 6.2 Cấu hình tổ chức

Ví dụ:

```yaml
catalog:
  providers:
    githubOrg:
      - id: acme-production
        githubUrl: https://github.com
        orgs:
          - acme
        schedule:
          initialDelay:
            seconds: 30
          frequency:
            hours: 1
          timeout:
            minutes: 50
```

Một số điểm cần lưu ý:

- `id` là định danh provider ổn định; không đổi tùy tiện vì entity được liên kết với provider ID.
- `githubUrl` là GitHub.com hoặc GitHub Enterprise tương ứng.
- `orgs` là danh sách organization cần đồng bộ.
- `schedule` xác định thời gian chạy lần đầu, chu kỳ và timeout.
- Provider có thể cấu hình page size và các transformer để phù hợp dữ liệu tổ chức lớn.

Khi chỉ đồng bộ một organization, Group thường dùng namespace `default`. Khi đồng bộ nhiều organization, namespace Group có thể dựa trên tên organization để tránh trùng tên. Hãy xác minh entity refs sau lần đồng bộ đầu tiên.

### 6.3 Quyền và kiểm chứng

GitHub Org provider cần quyền đọc dữ liệu tổ chức, team và thành viên. Với PAT, kiểm tra scope cần thiết theo tài liệu GitHub integration; với GitHub App, kiểm tra quyền App và installation trên organization.

Sau khi chạy:

1. Mở Catalog, lọc kind `Group` và `User`.
2. Tìm Group tương ứng team trong GitHub.
3. Mở Group để kiểm tra danh sách thành viên và nhóm con.
4. Kiểm tra User entity và các thuộc tính profile đã được ánh xạ.
5. So sánh owner reference của một Component với Group entity vừa được nạp.

Nếu entity User/Group không xuất hiện, xem provider logs, quyền organization và cấu hình namespace. Không tạo Group trùng thủ công để che lỗi đồng bộ.

## 7. Ví dụ 3: Directory provider và nguồn danh tính

Nhiều doanh nghiệp quản lý người dùng và nhóm trong LDAP, Active Directory hoặc Microsoft Entra ID. Trong trường hợp này, nên dùng provider/module tích hợp tương ứng để chuyển đổi directory record thành User/Group.

Luồng khái quát:

```mermaid
sequenceDiagram
  participant DIR as LDAP / Entra ID
  participant INT as Directory integration
  participant PROV as Directory Entity Provider
  participant CAT as Backstage Catalog
  participant UI as Portal
  DIR->>INT: Users, groups, membership
  INT->>PROV: API/LDAP results
  PROV->>PROV: Map identity fields
  PROV->>CAT: Entity mutations
  CAT->>CAT: Validate + process relations
  UI->>CAT: Query Group/User
  CAT-->>UI: Entity data
```

Các bước thiết kế:

- Xác định thuộc tính nguồn cho User: ID ổn định, tên hiển thị, email, profile.
- Xác định thuộc tính nguồn cho Group: ID, display name, parent group và membership.
- Quy định cách chuyển ID nguồn thành `metadata.name` và namespace.
- Xử lý trường hợp đổi tên, chuyển team, tài khoản bị disable và nhóm bị xóa.
- Chọn nguồn có thẩm quyền nếu cùng một User/Group xuất hiện ở nhiều hệ thống.
- Chỉ đưa thuộc tính cần thiết vào Catalog; tránh đồng bộ dữ liệu cá nhân không phục vụ mục đích portal.

Backstage có các integration/provider cho LDAP và Microsoft Entra ID tùy phiên bản/module. Cài đúng backend module và làm theo cấu hình của provider tương ứng. Không sao chép cấu hình GitHub Org sang LDAP/Entra vì schema, authentication và mapping khác nhau.

**Phân biệt hai luồng:**

| Đồng bộ User/Group | Đăng nhập |
|---|---|
| Tạo entity User/Group trong Catalog | Xác thực người dùng vào Backstage |
| Phục vụ ownership, membership và khám phá | Tạo session/credentials cho ứng dụng |
| Dùng directory/org entity provider | Dùng auth provider |
| Không tự cấp quyền cho plugin | Cũng không tự cấp mọi quyền nghiệp vụ |

## 8. Nguồn CMDB hoặc service registry nội bộ: custom Entity Provider

Nếu hệ thống nội bộ là nguồn có thẩm quyền về service/resource nhưng không có provider sẵn, có thể viết custom Entity Provider để chuyển dữ liệu thành entity Backstage.

### 8.1 Thiết kế mapping trước khi viết code

Ví dụ CMDB trả về:

```json
{
  "serviceId": "svc-1042",
  "serviceName": "payments-api",
  "teamId": "team-payments",
  "serviceClass": "backend",
  "stage": "live",
  "repository": "https://github.com/acme/payments-api"
}
```

Mapping sang Component:

| Trường CMDB | Trường Catalog | Quy tắc |
|---|---|---|
| `serviceId` | Annotation nội bộ | Giữ ID nguồn ổn định để truy vết |
| `serviceName` | `metadata.name` | Chuẩn hóa thành tên entity ổn định, kiểm tra trùng |
| `teamId` | `spec.owner` | Ánh xạ tới Group ref đã tồn tại |
| `serviceClass` | `spec.type` | Mapping từ bảng giá trị đã thống nhất |
| `stage` | `spec.lifecycle` | Chuyển `live` thành `production` theo quy tắc rõ |
| `repository` | `metadata.links` hoặc annotation | Chỉ nhận URL từ host được phép |

Không copy dữ liệu nguồn vào Catalog một cách máy móc. Xác định trường nào là authoritative, cách xử lý giá trị null, trạng thái đã xóa và xung đột với descriptor do team quản lý trong Git.

### 8.2 Luồng của custom provider

```mermaid
flowchart TD
  A["CMDB / Service Registry API"] --> B["Entity Provider"]
  B --> C["Authenticate + fetch"]
  C --> D["Validate source records"]
  D --> E["Map to Backstage entities"]
  E --> F["Full / Delta mutation"]
  F --> G["Catalog processing"]
  G --> H["Catalog database"]
```

Provider cần có:

1. **Identity ổn định:** tên provider duy nhất để Catalog theo dõi entity do provider sở hữu.
2. **Kết nối nguồn:** client gọi API, xác thực, timeout và xử lý pagination.
3. **Mapping:** chuyển source record thành entity đúng schema.
4. **Mutation:** gửi full snapshot hoặc delta thay đổi.
5. **Schedule/event:** chọn chu kỳ đồng bộ hoặc tiếp nhận webhook.
6. **Xử lý lỗi:** log, retry/backoff, kiểm tra dữ liệu và bảo vệ trước khi xóa entity.

### 8.3 Ví dụ mutation của Entity Provider

Đoạn TypeScript sau minh họa cách gửi snapshot đã được chuyển đổi sang Catalog. Đây là phần cốt lõi của provider; phần khởi tạo module, API client và scheduler cần được triển khai theo backend system/version đang dùng.

```ts
import type { Entity } from '@backstage/catalog-model';
import type { EntityProviderConnection } from '@backstage/plugin-catalog-node';

async function publishSnapshot(
  connection: EntityProviderConnection,
  providerName: string,
  entities: Entity[],
): Promise<void> {
  await connection.applyMutation({
    type: 'full',
    entities: entities.map(entity => ({
      entity,
      locationKey: providerName,
    })),
  });
}
```

`type: 'full'` có nghĩa provider công bố lại toàn bộ tập entity mà nó sở hữu. Entity cũ của provider không còn trong snapshot mới có thể bị loại bỏ. Vì vậy không gọi full mutation với mảng rỗng khi API nguồn đang lỗi hoặc trả kết quả không đầy đủ.

Với cập nhật nhỏ, provider có thể gửi delta:

```ts
await connection.applyMutation({
  type: 'delta',
  added: [
    {
      entity: newEntity,
      locationKey: providerName,
    },
  ],
  removed: [
    {
      entityRef: 'component:default/retired-service',
      locationKey: providerName,
    },
  ],
});
```

Delta mutation chỉ thêm/xóa những entity được chỉ định. Đây là lựa chọn hữu ích khi nguồn có webhook/event hoặc có thể phát hiện chính xác bản ghi thay đổi. Hình thức mutation và vòng đời provider cần đối chiếu API của Backstage version đang cài.

### 8.4 Full, delta hay incremental?

| Kiểu | Đặc điểm | Dùng khi |
|---|---|---|
| Full | Gửi lại snapshot đầy đủ; Catalog so sánh tập mới với tập do provider quản lý | Dataset vừa/nhỏ, nguồn có thể trả snapshot đầy đủ |
| Delta | Chỉ gửi entity thêm/cập nhật và entity xóa | Nguồn có event hoặc biết rõ thay đổi |
| Incremental provider | Đọc từng trang theo nhiều burst, có mark/sweep và backoff | Dataset lớn, pagination dài hoặc không thể giữ toàn bộ dữ liệu trong bộ nhớ |

Với nguồn lớn, full snapshot có thể tiêu thụ nhiều bộ nhớ và làm tăng tải processing queue. Delta tiết kiệm hơn nhưng nếu bỏ lỡ event xóa khi Backstage ngừng hoạt động, trạng thái Catalog có thể không còn khớp nguồn. Incremental ingestion giải quyết bài toán dataset phân trang lớn bằng các đợt ingest nhỏ và cơ chế mark/sweep.

## 9. Chọn chiến lược đồng bộ: schedule và event

### 9.1 Đồng bộ định kỳ

Schedule phù hợp với nguồn không có webhook hoặc khi cần đối soát toàn bộ theo chu kỳ.

Ví dụ GitHub Discovery chạy mỗi 30 phút:

```yaml
schedule:
  frequency:
    minutes: 30
  timeout:
    minutes: 3
  initialDelay:
    seconds: 30
```

Không đặt chu kỳ quá ngắn nếu nguồn có rate limit hoặc số repository lớn. Hãy đo thời gian chạy, số API calls, độ trễ chấp nhận được và giới hạn của upstream.

### 9.2 Đồng bộ theo sự kiện

Với nguồn hỗ trợ webhook, provider có thể nhận sự kiện tạo/sửa/xóa và gửi delta mutation tương ứng.

Ví dụ GitHub Discovery hỗ trợ event khi được cấu hình cùng Events backend module phù hợp. Webhook có thể phát sự kiện push/repository; provider xử lý event và cập nhật Catalog. Cần bảo vệ webhook bằng secret, kiểm tra chữ ký và chỉ nhận các event type cần thiết.

```mermaid
sequenceDiagram
  participant GH as GitHub
  participant WH as Webhook endpoint
  participant EV as Backstage Events
  participant EP as Entity Provider
  participant CAT as Catalog
  GH->>WH: push / repository event
  WH->>EV: Verify + publish event
  EV->>EP: Deliver topic
  EP->>EP: Fetch current source state
  EP->>CAT: Delta mutation
  CAT->>CAT: Process changed entities
```

Không nên chỉ dựa vào webhook. Một lịch đồng bộ đối soát định kỳ có thể phát hiện event bị mất, endpoint tạm thời không khả dụng hoặc provider bị gián đoạn.

### 9.3 Hybrid: event nhanh, schedule đối soát

Một chiến lược thường phù hợp cho portal:

- Event xử lý thay đổi thường gặp để giảm độ trễ.
- Scheduled full/incremental sync đối soát để khôi phục trạng thái nếu event bị bỏ lỡ.
- Webhook chỉ là tín hiệu thay đổi; provider có thể truy vấn lại nguồn để lấy trạng thái hiện tại thay vì tin toàn bộ payload.
- Dùng idempotent mapping để cùng một event được xử lý lặp không tạo entity trùng.

## 10. Quản lý vòng đời entity và nguồn có thẩm quyền

### 10.1 Mỗi entity cần một nguồn sở hữu rõ ràng

Catalog theo dõi entity do từng provider phát ra. Tránh để hai provider cùng phát ra một entity reference, ví dụ cả GitHub Discovery và CMDB provider đều tạo `component:default/payments-api`.

Chọn nguồn theo loại dữ liệu:

- Git repository sở hữu metadata kỹ thuật do team duy trì như description, tags, links và spec.
- Directory provider sở hữu User/Group và membership.
- CMDB sở hữu tài nguyên hoặc thông tin inventory nếu đó là nguồn chính thức.
- Monitoring/CI integration cung cấp trạng thái runtime và pipeline qua plugin phù hợp.

Nếu cần kết hợp nhiều nguồn, xác định field nào do nguồn nào quản lý. Một provider có thể tạo entity cơ sở, processor hoặc integration khác bổ sung dữ liệu theo quy tắc không ghi đè thông tin do team quản lý.

### 10.2 Xóa entity khi nguồn không còn bản ghi

Full mutation coi snapshot mới là toàn bộ tập entity hiện tại của provider. Nếu một bản ghi biến mất khỏi snapshot, Catalog có thể loại bỏ entity do provider đó sở hữu. Delta mutation xóa entity cụ thể qua danh sách `removed`.

Vì vậy, cần bảo vệ các tình huống:

- API nguồn trả về rỗng do lỗi nhưng provider nhầm đó là snapshot hợp lệ.
- Pagination bị dừng giữa chừng nhưng provider vẫn gửi full mutation.
- Token hết quyền khiến provider chỉ đọc được một phần organization.
- Repository chuyển organization hoặc bị archive.
- Provider ID bị đổi làm Catalog xem như một nguồn khác.

Trước khi phát mutation có nhiều removals, kiểm tra snapshot hoàn chỉnh, số lượng bản ghi, tỷ lệ giảm bất thường và trạng thái nguồn. Có thể đặt ngưỡng từ chối snapshot hoặc yêu cầu xác nhận cho thao tác xóa lớn.

### 10.3 Provider ID và orphan strategy

Provider ID là định danh ổn định. Không đổi tên provider chỉ để làm cấu hình đẹp hơn nếu chưa có kế hoạch migration.

Theo hành vi mặc định, entity do provider tạo có thể bị Catalog xóa khi provider không còn được cấu hình. Cấu hình `catalog.orphanProviderStrategy` có thể thay đổi cách xử lý entity mồ côi, nhưng cần chọn có chủ đích. Ví dụ:

```yaml
catalog:
  orphanProviderStrategy: keep
```

`keep` giữ entity do provider cũ tạo khi provider bị gỡ cấu hình; điều này có thể để lại dữ liệu cũ nếu không có quy trình cleanup. Không dùng cấu hình này để che một provider bị lỗi hoặc mất nguồn có thẩm quyền.

## 11. Kiểm soát Catalog rules và loại entity được nạp

Mặc định, Catalog chỉ cho phép một số kind cơ bản như Component, API và Location. Khi provider cần đưa Group, User, Resource, System hoặc Template vào Catalog, hãy kiểm tra `catalog.rules` và rules của location/provider.

Ví dụ cho phép thêm các kind cần thiết:

```yaml
catalog:
  rules:
    - allow:
        - Component
        - API
        - Location
        - Template
        - Group
        - User
        - Resource
        - System
        - Domain
```

Khi khai báo `catalog.rules`, danh sách mới thay thế danh sách mặc định. Vì vậy hãy giữ lại các kind cơ bản mà ứng dụng vẫn cần. Với location riêng, có thể áp dụng rules hẹp hơn để chỉ chấp nhận kind cần thiết.

Quy tắc cho phép kind không thay thế xác thực nguồn. Vẫn cần kiểm tra ai được phép đăng ký location, provider nào có thể truy cập hệ thống ngoài và entity nào được phép đi vào Catalog.

## 12. Vận hành và xử lý lỗi

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Không thấy entity từ GitHub | Module chưa đăng ký, provider config sai hoặc filter loại repo | Backend startup log, provider ID, branch, path, topic |
| GitHub API trả 401/403 | Token/App thiếu quyền hoặc installation sai | Integration credentials, repo/org permissions |
| GitHub API rate limit | Quét quá nhiều repo hoặc lịch quá dày | API quota, schedule, page size, GitHub App |
| Không thấy User/Group | GitHub Org provider chưa cài hoặc không có quyền org | Module, org list, provider logs và token scopes |
| User/Group đồng bộ nhưng không đăng nhập được | Nhầm entity provider với auth provider | Cấu hình authentication riêng |
| CMDB entity trùng Git entity | Hai provider cùng sở hữu entity ref | Source-of-truth map, provider ownership |
| Entity bị xóa hàng loạt | Snapshot rỗng/thiếu, provider ID hoặc scope thay đổi | Kiểm tra lần fetch, pagination, mutation và logs |
| Entity cũ còn sau khi xóa nguồn | Provider không gửi deletion hoặc orphan strategy giữ lại | Kiểm tra provider status và ownership |
| Owner không phân giải | Group/User chưa được nạp hoặc namespace sai | Directory sync và entity references |
| Catalog processing chậm | Processor gọi upstream chậm hoặc queue quá tải | Processing latency, external calls trong processor |
| Event không cập nhật entity | Webhook chưa gửi, signature sai hoặc event module thiếu | Webhook delivery, event topics, provider event logs |
| Data source timeout | Mạng, DNS, TLS hoặc API upstream | Kết nối từ backend runtime, timeout và retry |

### 12.1 Quy trình debug theo từng lớp

1. **Backend module:** xác nhận provider package đã được cài và đăng ký trong backend.
2. **Integration:** kiểm tra host, credentials, quyền và khả năng truy cập từ mạng backend.
3. **Provider configuration:** kiểm tra provider ID, organization/project, filters, path và schedule.
4. **Nguồn dữ liệu:** xác minh API trả đủ bản ghi, pagination hoàn tất và schema không đổi.
5. **Mapping:** kiểm tra entity ref, kind, namespace, owner, type và field bắt buộc.
6. **Mutation:** kiểm tra full/delta, added/removed và các cảnh báo xóa dữ liệu.
7. **Catalog pipeline:** kiểm tra processing errors, relation warnings và thời gian xử lý.
8. **Frontend:** mở Catalog API/Network để xác minh entity đã được lưu và truy vấn được.

Đặt request ID/provider ID trong log để nối sự kiện từ lần fetch tới mutation và processing. Không log token, webhook secret, private key hoặc toàn bộ payload có dữ liệu cá nhân.

## 13. Bài thực hành: chọn provider cho ba nguồn dữ liệu

### Nhiệm vụ

Một tổ chức muốn đưa ba nhóm dữ liệu vào DEVOPS_BACKSTAGE:

- Repository trong GitHub Organization `acme` có `catalog-info.yaml`.
- Team và thành viên trong cùng organization.
- Danh sách service nội bộ từ CMDB có API phân trang.

Hãy thiết kế ba luồng ingestion riêng.

### Phần A — GitHub repositories

1. Cài `@backstage/plugin-catalog-backend-module-github`.
2. Cấu hình GitHub integration với credentials chỉ đọc cần thiết.
3. Thêm GitHub Discovery provider, lọc organization `acme`, branch `main` và path `/catalog-info.yaml`.
4. Chọn schedule phù hợp với số repository và quota.
5. Xác minh Component được tìm thấy trong Catalog.

### Phần B — Organization data

1. Cài `@backstage/plugin-catalog-backend-module-github-org`.
2. Cấu hình organization `acme` và provider ID ổn định.
3. Cấp quyền đọc teams và members.
4. Chờ đồng bộ; kiểm tra Group, User và membership.
5. Xác nhận owner reference của Component phân giải đúng.

### Phần C — CMDB

1. Xác định schema bản ghi service, ID ổn định và quy tắc mapping.
2. Thiết kế custom Entity Provider có pagination và timeout.
3. Chọn full mutation cho snapshot nhỏ, hoặc incremental provider nếu dataset lớn.
4. Xử lý bản ghi xóa, nguồn trả rỗng bất thường và lỗi giữa các trang.
5. Đề xuất log, metrics, retry/backoff và ngưỡng bảo vệ deletion.

### Kết quả cần nộp

| Nguồn | Provider | Entity kind | Nguồn có thẩm quyền | Cách cập nhật |
|---|---|---|---|---|
| GitHub repos | GitHub Discovery | Component/API/... | Git repository | Schedule + optional events |
| GitHub org | GitHub Org | User/Group | GitHub organization | Schedule + optional events |
| CMDB | Custom Entity Provider | Component/Resource/System | CMDB | Paginated sync |

### Tiêu chí hoàn thành

- Giải thích được vì sao chọn từng provider.
- Không nhầm GitHub Org provider với đăng nhập GitHub.
- Có provider ID ổn định và nguồn sở hữu entity rõ ràng.
- Mapping field và entity references nhất quán.
- Có chiến lược schedule/event và xử lý rate limit.
- Có bảo vệ trước snapshot thiếu hoặc xóa hàng loạt.
- Không để secret trong source control hoặc log.

### Câu hỏi tự kiểm tra

1. Integration khác Entity Provider ở trách nhiệm nào?
2. Khi nào dùng location tĩnh thay vì GitHub Discovery?
3. GitHub Discovery và GitHub Org provider tạo ra loại dữ liệu khác nhau thế nào?
4. Vì sao Entity Provider thường phù hợp hơn Processor khi cần đồng bộ CMDB theo lịch?
5. Full mutation có thể xóa entity cũ trong trường hợp nào?
6. Delta mutation có rủi ro gì nếu event xóa bị mất?
7. Khi nào nên dùng incremental entity provider?
8. Vì sao User/Group trong Catalog không đồng nghĩa người dùng đã có thể đăng nhập?
9. Nếu hai provider cùng phát ra một entity ref, vấn đề quản trị nào xuất hiện?

## 14. Tài liệu tham khảo

- [Backstage — External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/)
- [Backstage — GitHub Discovery](https://backstage.io/docs/integrations/github/discovery/)
- [Backstage — GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/)
- [Backstage — GitHub Locations and Integration](https://backstage.io/docs/integrations/github/locations/)
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage — Custom Processors](https://backstage.io/docs/features/software-catalog/external-integrations/processors/)
- [Backstage — Incremental Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/incremental-entity-providers/)
- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)

> **Lưu ý phiên bản:** backend module, provider configuration, event support và API có thể thay đổi giữa các phiên bản Backstage. Các ví dụ GitHub Discovery và GitHub Org dựa trên tài liệu chính thức hiện hành; với LDAP, Entra ID, GitLab hoặc hệ thống nội bộ, cần dùng module và schema đúng với phiên bản triển khai. Bài tập này tập trung vào lựa chọn kiến trúc và luồng ingestion; chưa thực hiện vòng Content QA chuyên môn.

