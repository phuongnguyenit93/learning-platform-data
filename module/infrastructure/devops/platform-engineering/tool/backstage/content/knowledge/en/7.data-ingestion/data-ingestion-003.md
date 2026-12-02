# Tự động phát hiện catalog descriptor từ hệ thống quản lý mã nguồn

## Mục tiêu học tập

Sau bài học thuộc chương **Nạp dữ liệu** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Giải thích cách Backstage phát hiện tệp catalog descriptor trong các repository Git và đưa chúng vào Software Catalog.
2. Phân biệt đăng ký location tĩnh, đăng ký thủ công và entity provider discovery.
3. Cài đặt, cấu hình và giới hạn phạm vi discovery cho GitHub, GitLab hoặc Azure DevOps.
4. Kết hợp lịch quét định kỳ với webhook/event để cập nhật Catalog kịp thời.
5. Quản lý quyền đọc repository, provider identity, vòng đời entity và nguy cơ xóa dữ liệu ngoài ý muốn.
6. Điều tra repository không được phát hiện, location không đọc được, entity không xuất hiện hoặc dữ liệu bị trùng.

## 1. Bài toán phát hiện catalog descriptor

Software Catalog chỉ có thể hiển thị phần mềm khi biết nơi lấy metadata mô tả phần mềm đó. Backstage sử dụng entity descriptor, thường là file catalog-info.yaml, đặt trong source control cùng mã nguồn hoặc trong repository catalog tập trung.

Nếu tổ chức chỉ có vài repository, quản trị viên có thể đăng ký từng file YAML. Nhưng với hàng trăm hoặc hàng nghìn repository, cách làm thủ công khó duy trì: repository mới dễ bị bỏ sót, file metadata đổi vị trí phải cập nhật thủ công và nhóm platform phải theo dõi nhiều location riêng lẻ.

**Discovery provider** giải quyết vấn đề này bằng cách kết nối tới hệ thống quản lý mã nguồn, tìm repository phù hợp với phạm vi cấu hình, phát hiện đường dẫn descriptor và đăng ký các location tương ứng vào Catalog. Catalog tiếp tục đọc descriptor, kiểm tra và xử lý entity.

Ví dụ, một tổ chức có GitHub organization acme với 300 repository. Mỗi repository dịch vụ có thể chứa:

~~~text
payment-api/
  catalog-info.yaml
  catalog/
    api.yaml
  docs/
    mkdocs.yml
    index.md

order-api/
  catalog-info.yaml

identity-service/
  catalog-info.yaml
~~~

Thay vì đăng ký từng file bằng tay, Backstage có thể quét organization acme để tìm catalog-info.yaml theo đường dẫn và filter đã cấu hình. Khi team tạo repository mới có descriptor, provider sẽ phát hiện nó trong lần quét tiếp theo hoặc sau khi nhận event được hỗ trợ.

**Điều kiện quan trọng:** discovery tìm đường dẫn descriptor trong repository. Nó không tự suy ra owner, system, dependency hay lifecycle nếu các thông tin đó không có trong descriptor hoặc không được bổ sung qua integration/processor khác.

## 2. Luồng từ SCM đến entity trong Catalog

Một discovery provider không phải là giao diện Catalog và cũng không trực tiếp biến mọi repository thành Component hoàn chỉnh. Luồng thường diễn ra như sau:

~~~mermaid
flowchart TD
    SCM["GitHub / GitLab / Azure DevOps"] --> Q["Discovery Provider"]
    Q --> F["Tìm repository theo scope/filter"]
    F --> P["Tìm catalog-info.yaml theo path/branch"]
    P --> L["Phát Location cho Catalog"]
    L --> R["Location reader tải descriptor"]
    R --> V["Catalog policies + processors"]
    V --> S["Stitching"]
    S --> E["Entity trong Catalog API"]
    E --> UI["Catalog UI / Plugins"]
    SCM -. "Webhook / event" .-> Q
    Q -. "Scheduled reconciliation" .-> F
~~~

Các trách nhiệm được tách như sau:

| Thành phần | Trách nhiệm |
| --- | --- |
| SCM integration | Cung cấp kết nối và xác thực để đọc repository |
| Discovery provider | Tìm repository và đường dẫn descriptor theo filter |
| Location | Ghi nhận nơi Catalog cần đọc dữ liệu |
| UrlReader/processor | Tải nội dung từ URL và trích xuất entity |
| Catalog policy | Quyết định loại entity nào được phép ingest |
| Catalog processors | Validate, enrich, tạo relations hoặc phát sinh entity liên quan |
| Stitching | Ghép dữ liệu đã xử lý thành entity cuối |
| Catalog API/UI | Cung cấp entity để tìm kiếm và hiển thị |

Discovery provider thường phát Location entity hoặc location reference; Catalog mới đọc nội dung descriptor và xử lý entity. Vì vậy, **phát hiện được file** và **ingest thành công entity** là hai bước khác nhau.

Nếu repository được tìm thấy nhưng YAML sai cú pháp, thiếu kind/name hoặc không được phép theo Catalog rules, location có thể tồn tại nhưng entity vẫn không xuất hiện trong Catalog UI.

## 3. Ba cách đưa repository vào Catalog

| Cách | Cơ chế | Khi phù hợp | Hạn chế |
| --- | --- | --- | --- |
| Đăng ký thủ công | Người dùng nhập URL file descriptor qua Catalog Import | Thử nghiệm hoặc repository ngoại lệ | Tốn công khi số lượng lớn; cần người duy trì |
| Static location | Khai báo location trong app-config.yaml | Danh sách nhỏ, ổn định, nguồn trung tâm | Phải sửa cấu hình khi thêm/bớt; không tự quét repository |
| SCM discovery provider | Provider quét organization/project/repository theo filter | Nhiều repository, cần tự động cập nhật | Cần quyền API, lịch quét, giới hạn phạm vi và quản lý provider |

### 3.1. Static location

Ví dụ đăng ký một descriptor từ GitHub:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payment-api/blob/main/catalog-info.yaml
~~~

Catalog dùng URL reader và GitHub integration để đọc file. Cách này đơn giản, nhưng location được khai báo tĩnh trong cấu hình không thể xóa qua Catalog locations API; muốn gỡ phải chỉnh app-config.yaml.

Static location hữu ích cho repository catalog trung tâm hoặc một vài entity đặc biệt. Nó không phải cơ chế crawl toàn bộ organization.

### 3.2. SCM discovery provider

Provider quét nguồn theo cấu hình. Ví dụ, một provider có thể tìm file /catalog-info.yaml ở nhánh main trong tất cả repository của organization acme, chỉ lấy repository có topic backstage-catalog.

Ưu điểm:

- Repository mới có thể tự xuất hiện sau khi thỏa điều kiện.
- Có thể áp dụng một quy ước descriptor chung.
- Giảm thao tác đăng ký lặp lại.
- Có thể chạy nhiều provider với phạm vi khác nhau.
- Hỗ trợ đồng bộ theo lịch hoặc event tùy tích hợp.

### 3.3. Discovery không thay thế quy trình sở hữu metadata

Discovery chỉ giúp Catalog tìm ra descriptor. Team sở hữu dịch vụ vẫn chịu trách nhiệm duy trì metadata qua Git workflow bình thường: pull request, review, merge và lịch sử commit.

Không nên để một bot hoặc discovery provider tự ghi đè owner/lifecycle của team nếu tổ chức chưa định nghĩa rõ nguồn dữ liệu có thẩm quyền. Nếu owner được đồng bộ từ IAM hoặc HR, cần xác định integration nào được phép ghi trường đó và xử lý xung đột thế nào.

## 4. Cấu hình GitHub Discovery

GitHub discovery provider là cách được tài liệu Backstage khuyến nghị để ingest entity từ GitHub organization hoặc GitHub App thay cho việc khai báo từng static location.

### 4.1. Cài backend module

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github
~~~

Đăng ký module trong backend initialization hiện đại:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github'));

backend.start();
~~~

Ví dụ trên chỉ minh họa phần đăng ký Catalog và GitHub discovery module; ứng dụng thực tế còn đăng ký các plugin/module khác mà portal cần.

### 4.2. Cấu hình GitHub integration

Discovery cần xác thực để liệt kê repository và đọc descriptor. Có thể dùng Personal Access Token hoặc GitHub App.

Ví dụ cấu hình integration:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Biến GITHUB_TOKEN phải được cấp qua môi trường chạy hoặc secret manager. Không commit token thật vào repository cấu hình.

Quyền đọc tối thiểu theo tài liệu provider:

- Personal Access Token: cần scope repo để đọc component từ repository tương ứng.
- GitHub App: cần quyền Contents: Read-only cho nội dung repository.

GitHub App thường phù hợp hơn cho tổ chức muốn quản lý cài đặt theo organization, repository selection và quyền ứng dụng. Chọn đúng loại credential theo chính sách doanh nghiệp và chỉ cấp quyền đọc cần thiết.

### 4.3. Khai báo provider

Ví dụ quét organization acme:

~~~yaml
catalog:
  providers:
    github:
      acmeServices:
        organization: acme
        catalogPath: /catalog-info.yaml
        filters:
          branch: main
          repository: '.*'
          visibility:
            - private
            - internal
          topic:
            include:
              - backstage-catalog
            exclude:
              - archived-experiments
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 3 }
~~~

Giải thích:

| Khóa | Ý nghĩa |
| --- | --- |
| github | Loại provider |
| acmeServices | Provider ID duy nhất, dạng camelCase |
| organization | GitHub organization cần quét |
| catalogPath | Đường dẫn descriptor trong repository |
| filters.branch | Nhánh dùng để tìm descriptor |
| filters.repository | Regex lọc tên repository |
| filters.visibility | Chỉ lấy repository có visibility được liệt kê |
| filters.topic.include | Chỉ nhận repository có ít nhất một topic được chỉ định |
| filters.topic.exclude | Loại repository có topic nằm trong danh sách loại trừ |
| schedule.frequency | Chu kỳ chạy discovery |
| schedule.timeout | Thời gian tối đa cho một lần chạy |

Provider ID nên ổn định qua các lần chỉnh cấu hình vì nó xác định dataset mà provider sở hữu. Có thể khai báo nhiều provider ID để quét nhiều organization hoặc nhiều phạm vi khác nhau.

### 4.4. Đường dẫn descriptor và glob

Mặc định provider tìm /catalog-info.yaml ở root repository. Có thể tìm file trong thư mục con hoặc nhiều file bằng glob:

~~~yaml
catalog:
  providers:
    github:
      acmeCatalog:
        organization: acme
        catalogPath: '/services/**/catalog-info.yaml'
        filters:
          branch: main
          repository: '.*'
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 3 }
~~~

Một số pattern:

| catalogPath | Ý nghĩa |
| --- | --- |
| /catalog-info.yaml | File ở root repository |
| /services/catalog-info.yaml | File trong thư mục services |
| /services/*/catalog-info.yaml | Một cấp thư mục dưới services |
| /**/catalog-info.yaml | Tìm file tên catalog-info.yaml ở các cấp |
| /catalog/**/*.yaml | Tìm các YAML file dưới thư mục catalog |

Provider hỗ trợ wildcard theo quy tắc glob/minimatch. Nếu dùng validateLocationsExist để xác minh file tồn tại trước khi phát location, tài liệu GitHub lưu ý không thể kết hợp tùy chọn đó với wildcard trong catalogPath do giới hạn truy vấn repository object của GitHub API.

### 4.5. Filter theo topic, visibility và archived repository

Đừng quét toàn bộ organization nếu chỉ một phần repository được quản lý bởi Backstage. Dùng topic như backstage-catalog hoặc platform-service để xác định phạm vi tham gia.

Ví dụ tổ chức có thể thống nhất:

- Repository có topic backstage-catalog sẽ được discovery.
- Repository có topic archived-experiments sẽ bị loại.
- Chỉ branch main là nguồn metadata chính thức.
- Chỉ repository private/internal được đưa vào Catalog nội bộ.
- Repository archived không được ingest nếu không có nhu cầu quản lý lịch sử.

GitHub provider có tùy chọn allowArchived ở cấp cấu hình provider; mặc định là false. Khi thay đổi visibility hoặc topic, cần hiểu rằng repository có thể được thêm hoặc loại khỏi tập entity mà provider quản lý.

### 4.6. GitHub Enterprise và nhiều organization

Với GitHub Enterprise Server, khai báo host tương ứng trong integrations.github và dùng cùng host trong provider:

~~~yaml
integrations:
  github:
    - host: github.example.internal
      token: ${GITHUB_ENTERPRISE_TOKEN}

catalog:
  providers:
    github:
      enterpriseServices:
        host: github.example.internal
        organization: engineering
        catalogPath: /catalog-info.yaml
        filters:
          branch: main
          repository: '.*'
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 3 }
~~~

Host trong provider phải khớp host đã cấu hình ở GitHub integration. Với GitHub App, provider cũng có thể tham chiếu app ID thay cho organization theo khả năng của phiên bản tích hợp.

### 4.7. Webhook GitHub

GitHub discovery module hỗ trợ event cho các topic github.push và github.repository. Để nhận event qua HTTP, cài thêm Events backend và GitHub event module:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-events-backend @backstage/plugin-events-backend-module-github
~~~

Đăng ký các module:

~~~ts
backend.add(import('@backstage/plugin-events-backend'));
backend.add(import('@backstage/plugin-events-backend-module-github'));
~~~

Cho phép topic github qua HTTP transport và cấu hình webhook secret:

~~~yaml
events:
  http:
    topics:
      - github
  modules:
    github:
      webhookSecret: ${GITHUB_WEBHOOK_SECRET}
~~~

Sau khi thay placeholder bằng secret được cấp từ secret manager/biến môi trường, cấu hình GitHub webhook với event push và repository. Payload URL có dạng:

~~~text
https://backstage.example.com/api/events/http/github
~~~

GitHub Events module định tuyến topic github tổng quát thành topic chuyên biệt mà discovery provider đăng ký. Nếu dùng SQS, Pub/Sub hoặc Kafka thay cho HTTP, cần cài event transport module tương ứng và cấu hình subscription/topic. Webhook giúp cập nhật nhanh, còn schedule vẫn là cơ chế đối soát định kỳ.

## 5. Cấu hình GitLab Discovery

GitLab có entity provider riêng để quét instance hoặc group, tìm các repository/project chứa descriptor phù hợp.

### 5.1. Cài đặt và backend module

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-gitlab
~~~

Đăng ký module:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend-module-gitlab'));
~~~

Cần cấu hình GitLab integration với host và token đọc được project. Provider ID nên ổn định và mỗi cấu hình có thể quét một group/subgroup riêng.

### 5.2. Cấu hình provider

~~~yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_TOKEN}

catalog:
  providers:
    gitlab:
      acmeEngineering:
        host: gitlab.com
        group: acme/engineering
        branch: main
        entityFilename: catalog-info.yaml
        skipForkedRepos: true
        includeArchivedRepos: false
        groupPattern:
          - '^acme/engineering(/.*)?$'
        projectPattern: '.*'
        excludeRepos:
          - acme/engineering/experiments
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 3 }
~~~

Các trường đáng chú ý:

- host: host của GitLab integration đã cấu hình.
- group: group/subgroup cần quét; nếu không có, provider có thể quét toàn instance.
- branch: branch cụ thể nếu muốn cố định nguồn metadata.
- entityFilename: tên file descriptor; mặc định là catalog-info.yaml.
- groupPattern/projectPattern: regex lọc group và project.
- excludeRepos: danh sách project path cần loại trừ.
- skipForkedRepos: bỏ qua project là fork.
- includeArchivedRepos: quyết định có nhận project archived hay không.
- schedule: lịch chạy discovery; tài liệu GitLab yêu cầu cấu hình schedule cho provider.

Nếu dùng useSearch để tìm file bằng GitLab group search API, cần lưu ý tính năng này yêu cầu GitLab Premium hoặc Ultimate. Đừng bật useSearch khi license hoặc khả năng API của instance không đáp ứng.

### 5.3. Webhook GitLab

GitLab discovery có thể nhận push event để cập nhật nhanh hơn lịch quét. Theo tài liệu hiện tại, event discovery được hỗ trợ là push.

Để sử dụng event:

1. Cài plugin catalog backend module GitLab.
2. Cài và cấu hình plugin-events-backend cùng plugin-events-backend-module-gitlab.
3. Thêm webhook ở cấp group hoặc project với push event.
4. Cấu hình webhook secret trong backend.
5. Cho phép HTTP event topic gitlab nếu dùng HTTP transport.

Cài package event module:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-events-backend @backstage/plugin-events-backend-module-gitlab
~~~

Đăng ký vào backend:

~~~ts
backend.add(import('@backstage/plugin-events-backend'));
backend.add(import('@backstage/plugin-events-backend-module-gitlab'));
~~~

Module GitLab nhận topic gitlab tổng quát và định tuyến theo event type, ví dụ gitlab.push, để Catalog discovery provider xử lý.

Ví dụ cấu hình:

~~~yaml
events:
  http:
    topics:
      - gitlab
  modules:
    gitlab:
      webhookSecret: ${GITLAB_WEBHOOK_SECRET}
~~~

Endpoint webhook có dạng:

~~~text
https://backstage.example.com/api/events/http/gitlab
~~~

Webhook secret phải trùng với secret thiết lập ở GitLab và được lưu trong secret manager/biến môi trường. Chỉ mở endpoint cần thiết, dùng HTTPS và kiểm tra cơ chế xác thực webhook theo module đang triển khai.

## 6. Cấu hình Azure DevOps Discovery

Azure DevOps có entity provider riêng để quét organization/project/repository theo đường dẫn. Provider dựa vào tính năng Code Search của Azure DevOps; tính năng này có thể chưa được bật mặc định.

### 6.1. Điều kiện trước khi cấu hình

- Bật hoặc cài Azure DevOps Code Search extension.
- Cấu hình Azure integration với host và token.
- Xác định organization, project, repository, branch và path chứa catalog-info.yaml.
- Nếu dùng branch cụ thể, branch đó phải nằm trong danh sách Searchable branches của repository; Azure cần thời gian index để có thể tìm kiếm.

### 6.2. Cài module

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-azure
~~~

Đăng ký trong backend:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend-module-azure'));
~~~

### 6.3. Cấu hình provider

~~~yaml
integrations:
  azure:
    - host: dev.azure.com
      token: ${AZURE_TOKEN}

catalog:
  providers:
    azureDevOps:
      acmeServices:
        organization: acme
        project: payments
        repository: service-*
        path: /catalog-info.yaml
        branch: main
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 3 }
~~~

Các tham số:

| Khóa | Ý nghĩa |
| --- | --- |
| organization | Organization slug hoặc collection |
| project | Project cần tìm; hỗ trợ wildcard |
| repository | Repository cần tìm; hỗ trợ wildcard |
| path | Vị trí descriptor; mặc định /catalog-info.yaml |
| branch | Branch được tìm kiếm |
| host | Mặc định dev.azure.com; cần khai báo cho on-premise hoặc domain legacy |
| schedule | Chu kỳ và timeout của discovery |

Có thể khai báo nhiều provider ID cho nhiều project hoặc repository group. Dùng phạm vi hẹp giúp giảm truy vấn và tránh đưa repository thử nghiệm vào Catalog.

## 7. So sánh các SCM discovery provider

| Khả năng | GitHub | GitLab | Azure DevOps |
| --- | --- | --- | --- |
| Backend module | catalog-backend-module-github | catalog-backend-module-gitlab | catalog-backend-module-azure |
| Phạm vi quét | Organization hoặc GitHub App | Group/subgroup hoặc instance | Organization, project, repository |
| Đường dẫn descriptor | catalogPath, hỗ trợ glob | entityFilename | path, hỗ trợ wildcard |
| Lọc repository | Regex, branch, topic, visibility | Group/project regex, excludeRepos, fork/archive | Project/repository wildcard, branch |
| Lịch chạy | schedule | schedule; cần khai báo | schedule |
| Event discovery | push và repository events | push event | Hướng dẫn provider hiện tại tập trung schedule |
| Phụ thuộc đặc biệt | GitHub integration và quyền API | GitLab integration token; useSearch cần Premium/Ultimate | Azure Code Search và Azure integration |

Tên khóa cấu hình khác nhau giữa các provider. Không sao chép nguyên block github sang gitlab hoặc azureDevOps rồi chỉ đổi tên host. Hãy dùng schema và tài liệu của module tương ứng với phiên bản Backstage đang cài.

## 8. Lịch quét và webhook: kết hợp hai cơ chế

### 8.1. Scheduled discovery

Lịch quét định kỳ là cơ chế đối soát toàn bộ phạm vi được cấu hình. Ví dụ provider chạy mỗi 30 phút:

~~~yaml
schedule:
  frequency: { minutes: 30 }
  timeout: { minutes: 3 }
~~~

- frequency: khoảng thời gian giữa các lần chạy.
- timeout: thời gian tối đa một lần chạy.
- initialDelay: trì hoãn lần chạy đầu tiên nếu được hỗ trợ.
- scope: phạm vi điều phối concurrency, tùy SchedulerServiceTaskScheduleDefinition.

Lịch quá ngắn có thể tạo nhiều request tới SCM, tăng chi phí API và dễ chạm rate limit. Lịch quá dài làm repository mới hoặc metadata thay đổi xuất hiện chậm hơn.

### 8.2. Webhook/event

Webhook gửi thông báo khi có thay đổi. Provider hỗ trợ event có thể xử lý repository push hoặc repository lifecycle event mà không cần chờ chu kỳ quét tiếp theo.

Luồng cơ bản:

~~~mermaid
sequenceDiagram
    participant G as Git Provider
    participant H as Backstage Events HTTP
    participant E as Event Router
    participant P as Catalog Discovery Provider
    participant C as Catalog

    G->>H: Webhook push/repository
    H->>H: Kiểm tra secret/signature
    H->>E: Publish event topic
    E->>P: Phát event chuyên biệt
    P->>G: Đọc lại repository/descriptor
    P->>C: Cập nhật tập location
    C->>C: Process + stitch
~~~

Webhook không nhất thiết mang toàn bộ entity descriptor. Thường event chỉ báo rằng nguồn đã thay đổi; provider truy vấn SCM để lấy trạng thái mới.

### 8.3. Vì sao vẫn cần scheduled reconciliation?

Webhook có thể bị mất do endpoint gián đoạn, secret sai, queue bị lỗi hoặc delivery retry hết hạn. Vì vậy, nếu provider hỗ trợ cả event và schedule, nên dùng event để cập nhật nhanh và schedule để đối soát định kỳ.

Đây là hai cơ chế bổ trợ:

- Webhook giảm độ trễ sau một thay đổi cụ thể.
- Schedule phát hiện những thay đổi mà event không chuyển đến được.
- Provider identity và Catalog ownership giữ cho tập entity được đồng bộ có kiểm soát.

## 9. Quyền sở hữu dữ liệu và hành vi xóa

Entity provider có danh tính riêng và quản lý tập entity mà nó phát ra. Catalog lưu lại provider nào sở hữu từng unprocessed entity. Hai provider không nên phát cùng một entity identity.

Điều này quan trọng khi:

- Một repository được phát hiện bởi hai provider có filter chồng lấn.
- Một provider ID bị đổi tên.
- Provider bị gỡ khỏi app-config hoặc backend module.
- Repository chuyển organization/group.
- Repository bị xóa hoặc không còn thỏa filter.

Theo hành vi mặc định, khi provider đã cung cấp entity không còn được cấu hình, Catalog có thể tự động xóa các entity do provider đó sở hữu. Có thể cấu hình catalog.orphanProviderStrategy: keep để giữ lại dữ liệu khi provider bị gỡ, nhưng cần có kế hoạch quản trị và dọn dẹp sau đó.

~~~yaml
catalog:
  orphanProviderStrategy: keep
~~~

Đây là chiến lược giữ entity của provider không còn được cấu hình. Nó khác với catalog.orphanStrategy: keep, vốn liên quan đến entity orphan do location không còn giữ sống.

**Không đổi provider ID tùy tiện.** Trước khi đổi hoặc xóa provider, hãy xác định tập entity mà provider sở hữu, kiểm tra có provider khác thay thế chưa và quyết định có muốn giữ dữ liệu hay xóa theo vòng đời nguồn.

## 10. Catalog rules và loại entity được phép ingest

Mặc định Catalog chỉ cho phép một số kind cơ bản như Component, API và Location. Nếu descriptor trong repository còn chứa Group, User, System, Domain, Resource hoặc Template, cần cho phép các kind đó bằng Catalog rules.

Ví dụ:

~~~yaml
catalog:
  rules:
    - allow:
        - Component
        - API
        - Location
        - Group
        - User
        - System
        - Domain
        - Resource
        - Template
~~~

**Lưu ý:** khi khai báo catalog.rules, danh sách này thay thế danh sách mặc định. Vì vậy phải thêm lại Component, API và Location nếu tổ chức vẫn muốn ingest các kind đó. Có thể đặt rules riêng cho một static location khi cần giới hạn kind theo nguồn.

Discovery provider tìm thấy file không có nghĩa mọi entity trong file đều được chấp nhận. Nếu loại entity bị rules từ chối, cần điều tra log/pipeline Catalog thay vì sửa filter SCM.

## 11. Bảo mật và giới hạn phạm vi discovery

Discovery có quyền đọc nhiều repository, vì vậy credential và phạm vi tìm kiếm cần được quản trị như một integration backend.

### 11.1. Credential tối thiểu

- Dùng GitHub App với Contents: Read-only khi phù hợp; nếu dùng PAT, cấp scope cần thiết cho repository cần đọc.
- GitLab token chỉ có quyền đọc group/project cần đồng bộ.
- Azure token chỉ cấp quyền đọc code/repository theo phạm vi tổ chức.
- Lưu credential ở secret manager hoặc biến môi trường backend.
- Không đưa token vào Catalog annotation, descriptor, frontend config hoặc log.

### 11.2. Giới hạn repository được quét

- Chọn organization/group/project rõ ràng.
- Lọc repository theo naming convention hoặc topic.
- Chỉ quét branch được xem là nguồn metadata chính thức.
- Loại repository fork, archived hoặc thử nghiệm nếu không cần.
- Dùng catalogPath cụ thể thay vì wildcard rộng khi có thể.
- Chia nhiều provider ID theo team hoặc domain nếu quyền và ownership khác nhau.

### 11.3. Webhook an toàn

- Chỉ đăng ký event cần thiết.
- Bật HTTPS cho endpoint nhận event.
- Dùng webhook secret và xác minh request theo module.
- Giới hạn endpoint qua ingress/WAF nếu phù hợp.
- Không tin payload webhook là dữ liệu entity đã xác thực; provider cần truy vấn lại nguồn SCM.
- Theo dõi delivery failure và event queue backlog.

### 11.4. API rate limit và quy mô

GitHub có giới hạn API theo credential; tài liệu discovery nêu mức phổ biến 5.000 request/giờ cho một số loại credential, có thể cao hơn với Enterprise. Discovery có thể tạo nhiều request theo số repository/location, vì vậy lịch quét quá dày dễ gây throttling.

Khi tăng quy mô:

- Theo dõi số repository được quét, thời gian chạy và lỗi rate limit.
- Điều chỉnh frequency, timeout và page size theo nhu cầu.
- Dùng GitHub App nếu phù hợp với mô hình xác thực và giới hạn API.
- Tránh quét lặp cùng repository từ nhiều provider.
- Cân nhắc incremental provider nếu nguồn quá lớn và hỗ trợ phân trang/backoff phù hợp.

## 12. Kiểm chứng discovery sau khi cấu hình

Thực hiện theo trình tự để xác định lỗi ở đúng lớp.

### Bước 1 — Kiểm tra module đã được nạp

Xác nhận package provider nằm trong dependencies của backend và module được thêm vào backend initialization. Kiểm tra log lúc khởi động để phát hiện lỗi import hoặc cấu hình provider.

### Bước 2 — Kiểm tra integration và credential

- Host trong provider có khớp host trong integrations không?
- Token còn hạn và có quyền đọc repository không?
- Với GitHub App, App đã được cài vào organization/repository cần quét chưa?
- Với Azure DevOps, Code Search đã hoạt động và branch đã được index chưa?
- Với GitLab, token có quyền đọc group/project và schedule đã được cấu hình chưa?

### Bước 3 — Kiểm tra filter và path

Lấy một repository đã biết có descriptor và so sánh:

- Organization/group/project có nằm trong phạm vi provider không?
- Repository name có khớp regex/wildcard không?
- Branch được tìm có tồn tại và có chứa file không?
- catalogPath/entityFilename/path có đúng chữ hoa/thường và đường dẫn không?
- Repository có topic/visibility/archive state khiến filter loại bỏ không?

Bắt đầu với một repository thử nghiệm và path rõ ràng, sau đó mở rộng phạm vi.

### Bước 4 — Kiểm tra location đã được phát hiện

Sau lần chạy provider, tìm location hoặc entity qua Catalog UI/API. Có thể kiểm tra entity:

~~~bash
curl -sS \
  "http://localhost:7007/api/catalog/entities/by-query?filter=kind=component&limit=20"
~~~

Nếu đã biết entity reference:

~~~bash
curl -sS \
  "http://localhost:7007/api/catalog/entities/by-name/component/default/payment-api"
~~~

Location và entity API phản ánh trạng thái Catalog sau các giai đoạn xử lý. Việc provider log đã tìm thấy file chưa chứng minh entity đã hoàn tất processing/stitching.

### Bước 5 — Điều tra descriptor không hợp lệ

Nếu location đã xuất hiện nhưng entity không có trong Catalog:

- Kiểm tra YAML có parse được không.
- Kiểm tra apiVersion, kind, metadata.name.
- Kiểm tra Catalog rules có cho phép kind không.
- Kiểm tra entity reference trùng với entity đã được provider khác phát ra không.
- Xem backend logs và Unprocessed Entities để phân biệt pending với failed.
- Kiểm tra quyền đọc các file được tham chiếu tương đối từ descriptor.

### Bước 6 — Kiểm tra event và lịch chạy

Với webhook:

- Xác nhận URL callback có thể truy cập từ SCM.
- Xác nhận secret đúng.
- Kiểm tra Recent Deliveries ở SCM.
- Kiểm tra HTTP response của endpoint và event topic được publish.
- Kiểm tra provider có nhận event và thực hiện refresh không.

Với schedule:

- Xác nhận provider có schedule hợp lệ.
- Kiểm tra lần chạy gần nhất, thời lượng và timeout.
- Xem API rate limit/throttling.
- Đợi provider hoàn tất và Catalog processing/stitching chạy xong.

## 13. Các lỗi phổ biến

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Không repository nào được phát hiện | Provider module chưa cài, token sai hoặc sai host | Kiểm tra backend module, integration host và credential |
| Một số repository bị bỏ sót | Regex/filter không khớp, visibility/topic không đạt | So sánh repository cụ thể với filter |
| Repository có file nhưng không có location | Sai branch hoặc catalogPath; file không được provider tìm thấy | Xác minh path trên đúng branch và cấu hình provider |
| Location có nhưng entity không xuất hiện | YAML lỗi, kind không được allow hoặc processing pending/failed | Kiểm tra Catalog rules, log và Unprocessed Entities |
| Entity biến mất sau thay đổi config | Provider ID bị đổi/gỡ hoặc repository không còn thỏa filter | Kiểm tra provider ownership và orphanProviderStrategy |
| Discovery chậm | Schedule quá dài, API throttling hoặc provider quét quá rộng | Điều chỉnh filter, page size, frequency và credentials |
| GitHub webhook không kích hoạt cập nhật | Thiếu events module, sai topic hoặc webhook không gửi push/repository event | Kiểm tra endpoint, secret, module và Recent Deliveries |
| GitLab webhook không có tác dụng | Thiếu event router/module hoặc webhook secret sai | Kiểm tra events backend module và gitlab.push |
| Azure không tìm thấy file ở branch | Code Search chưa bật hoặc branch chưa được index | Bật Code Search và chờ index |
| Entity bị duplicate/conflict | Hai provider hoặc location phát cùng entity ref | Xác định một nguồn có thẩm quyền và loại overlap |

## 14. Thiết kế quy ước discovery cho tổ chức

Một tổ chức nên công bố quy ước rõ ràng để các nhóm biết cách tham gia Catalog.

Ví dụ:

| Quy ước | Giá trị đề xuất |
| --- | --- |
| Tên descriptor | catalog-info.yaml |
| Vị trí mặc định | Root repository |
| Branch chính | main |
| Topic đăng ký | backstage-catalog |
| Owner bắt buộc | Group hoặc User tồn tại trong Catalog |
| Component name | Tên dịch vụ ổn định, chữ thường và dấu gạch nối |
| Thay đổi metadata | Pull request và code review |
| Repository archived | Không tự động ingest hoặc được gắn lifecycle deprecated theo chính sách |
| Nguồn sự thật | Repository Git hoặc hệ thống registry có thẩm quyền |

Có thể cung cấp một Software Template để tạo sẵn catalog-info.yaml khi tạo repository mới. Như vậy discovery provider sẽ phát hiện entity ngay khi file được merge vào branch đã cấu hình.

Đối với repository cũ, có thể chạy discovery ở chế độ thử nghiệm với filter hẹp, kiểm tra chất lượng owner/metadata trước khi mở rộng. Không nên bật quét toàn bộ organization ngay từ đầu nếu chưa có quy ước descriptor và cách xử lý repository không đạt chuẩn.

## 15. Bài tập thực hành

Một công ty có GitHub organization acme với 500 repository. Team platform muốn tự động đưa vào Catalog những repository dịch vụ có file catalog-info.yaml ở root branch main. Repository thử nghiệm và fork không được đưa vào. Khi team push thay đổi descriptor, Catalog nên cập nhật sớm; mỗi 30 phút vẫn phải đối soát toàn bộ phạm vi.

Hãy thiết kế:

1. Backend module và GitHub integration cần cài.
2. Provider ID, organization, catalogPath và filter phù hợp.
3. Lịch chạy frequency/timeout.
4. Event modules, webhook topics và endpoint cần cấu hình.
5. Quyền GitHub App hoặc PAT tối thiểu.
6. Catalog rules nếu descriptor có Component, Group, System và Resource.
7. Kịch bản kiểm chứng repository được phát hiện, descriptor bị lỗi và repository bị archive.
8. Cách xử lý nếu provider bị gỡ khỏi app-config.

**Gợi ý đối chiếu:** dùng GitHub entity provider với ID ổn định, path /catalog-info.yaml, branch main và filter theo topic/repository. Cài catalog-backend-module-github; nếu dùng event thì cài Events backend và GitHub events module, nhận push/repository event với webhook secret. Giữ schedule 30 phút làm reconciliation. GitHub App chỉ cần quyền Contents: Read-only cho repository được chọn. Thêm các kind cần thiết vào Catalog rules, đồng thời giữ Component, API và Location. Trước khi gỡ provider, xác định tập entity provider sở hữu và quyết định hành vi giữ/xóa dữ liệu.

## 16. Ghi nhớ

- Discovery provider quét SCM để tìm descriptor theo organization/group/project, repository, branch và path.
- Provider phát location; Catalog đọc descriptor rồi tiếp tục validate, process và stitch thành entity.
- Static location phù hợp với danh sách nhỏ, còn provider phù hợp với discovery ở quy mô nhiều repository.
- GitHub, GitLab và Azure DevOps có module, field cấu hình, filter và event support khác nhau.
- Schedule là cơ chế reconciliation; webhook giảm độ trễ nhưng cần secret, event module và endpoint đúng.
- Credential cần quyền đọc tối thiểu, phạm vi quét cần được giới hạn và API rate limit cần được theo dõi.
- Provider ID là định danh dataset sở hữu entity; thay đổi hoặc gỡ provider có thể dẫn đến xóa entity do provider quản lý.
- Descriptor vẫn là nguồn metadata cần được team sở hữu duy trì qua Git workflow.

## Tài liệu tham khảo

1. [Backstage — GitHub Discovery](https://backstage.io/docs/integrations/github/discovery/) — GitHub Entity Provider, cài đặt, catalogPath, filters, schedule, webhook events và rate limits.
2. [Backstage — GitLab Discovery](https://backstage.io/docs/integrations/gitlab/discovery/) — GitLab Entity Provider, group/project filters, schedule và push events.
3. [Backstage — Azure DevOps Discovery](https://backstage.io/docs/integrations/azure/discovery/) — Azure provider, Code Search, project/repository/path và branch indexing.
4. [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/) — static locations, catalog rules, provider options, readonly và orphan provider strategy.
5. [Backstage — External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/) — lựa chọn entity provider, processor và incremental provider.
6. [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/) — ingestion, processing, stitching và quyền sở hữu dữ liệu theo provider.
7. [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/) — tổng quan các cách đưa component vào Catalog và trách nhiệm duy trì metadata.
