# Điều chỉnh lịch đồng bộ và giới hạn phạm vi phát hiện

## 1. Vì sao cần điều chỉnh lịch và phạm vi discovery?

Trong module **DEVOPS_BACKSTAGE**, Software Catalog là nguồn tra cứu tập trung về dịch vụ, thư viện, API, nhóm sở hữu và các quan hệ trong hệ thống. Metadata thường nằm trong `catalog-info.yaml` cạnh mã nguồn, còn repository và thông tin tổ chức có thể được lưu ở GitHub, GitHub Enterprise, GitLab hoặc một hệ thống nội bộ khác.

Khi tổ chức chỉ có vài repository, đăng ký thủ công từng location có thể đủ dùng. Khi số lượng tăng lên hàng trăm hoặc hàng nghìn repository, đội platform cần tự động phát hiện entity, đồng bộ thay đổi và kiểm soát repository nào được đưa vào Catalog.

Nếu discovery chạy quá thường xuyên, Backstage có thể gửi quá nhiều request tới Git provider, gặp rate limit và tạo tải cho backend. Nếu chạy quá thưa, Catalog sẽ hiển thị metadata cũ lâu hơn. Nếu phạm vi phát hiện quá rộng, portal có thể ingest cả repository thử nghiệm, fork, archive hoặc dự án không thuộc phạm vi quản lý. Nếu phạm vi quá hẹp, dịch vụ quan trọng có thể không xuất hiện.

Bài học này tập trung vào:

- Chọn loại nguồn và provider phù hợp để đồng bộ Catalog.
- Điều chỉnh `frequency`, `timeout`, `initialDelay` và `scope` của lịch provider.
- Giới hạn discovery bằng organization, branch, repository, catalog path, topic, visibility và trạng thái archive.
- Phân biệt lịch discovery với vòng xử lý entity của Catalog.
- Quản lý entity bị orphan hoặc bị loại khỏi nguồn đồng bộ.
- Theo dõi rate limit, lỗi xử lý và độ trễ cập nhật.

## 2. Luồng nạp dữ liệu của Software Catalog

Catalog không đơn thuần đọc YAML rồi hiển thị ngay. Dữ liệu đi qua các giai đoạn:

~~~mermaid
flowchart LR
    SRC["Nguồn dữ liệu<br/>Git / GitHub / LDAP / hệ thống nội bộ"]
    PROV["Entity provider<br/>Discovery và đồng bộ"]
    RAW["Entity đầu vào<br/>Unprocessed"]
    PROC["Processing loop<br/>Policies và processors"]
    STITCH["Stitching<br/>Hợp nhất entity và relations"]
    DB["Catalog database"]
    API["Catalog API"]
    UI["Backstage portal"]
    SRC --> PROV --> RAW --> PROC --> STITCH --> DB --> API --> UI
~~~

### 2.1. Entity provider: lấy dữ liệu từ nguồn

**Entity provider** chịu trách nhiệm tìm và đưa entity thô từ nguồn có thẩm quyền vào Catalog. Provider quyết định lấy dữ liệu bằng cách nào và vào thời điểm nào: theo lịch, theo webhook/event, hoặc kết hợp cả hai. Provider cũng thông báo các entity được thêm, cập nhật hay loại bỏ khỏi tập dữ liệu mà nó quản lý.

Ví dụ:

- GitHub discovery provider quét organization hoặc GitHub App để tìm repository có file descriptor.
- Một provider nội bộ có thể đồng bộ User/Group từ hệ thống nhân sự.
- Provider LDAP có thể đọc directory service theo chu kỳ.
- Provider tự xây dựng có thể lấy dữ liệu từ API quản lý dịch vụ nội bộ.

Mỗi provider có định danh ổn định để Catalog biết entity nào đến từ nguồn nào. Các provider quản lý những tập entity riêng; một entity không nên được nhiều provider cùng phát ra như thể cùng sở hữu một bản ghi.

### 2.2. Processor: xử lý entity đã được nạp

Sau khi ingestion, entity được đưa vào hàng đợi để **processing loop** chạy policies và processors. Processor có thể đọc, kiểm tra, bổ sung annotation, chuyển đổi dữ liệu, tạo relations hoặc phát sinh entity con. Processor thường chạy lặp lại trên các entity đã nạp; nó không phải cơ chế chính để định kỳ quét toàn bộ hệ thống bên ngoài.

### 2.3. Stitching: tạo entity cuối cùng

Stitching hợp nhất dữ liệu entity đã xử lý, lỗi và relations thành kết quả cuối cùng mà Catalog API trả về. Entity chưa hoàn tất processing/stitching có thể chưa xuất hiện đầy đủ trong API/UI.

Điểm cần nhớ: **lịch của provider, processing interval và stitching strategy là ba cơ chế khác nhau**. Điều chỉnh một loại lịch không tự động thay đổi hai loại còn lại.

## 3. Các loại nguồn và cách chọn cách ingest

Backstage hỗ trợ một số cách đưa dữ liệu vào Catalog:

| Cách ingest | Dùng khi | Đặc điểm |
| --- | --- | --- |
| Static locations trong `catalog.locations` | Số lượng location nhỏ, cố định hoặc bootstrap | Khai báo URL descriptor trong app-config; thay đổi bằng cách sửa cấu hình |
| User registered locations | Người dùng đăng ký repository/descriptor đã tồn tại | Phù hợp quy trình import có kiểm soát |
| Entity provider | Cần đồng bộ một nguồn dữ liệu từ xa theo lịch hoặc event | Provider quản lý tập entity của chính nó và có thể thêm/cập nhật/xóa |
| Custom processor | Cần đọc location tùy chỉnh, bổ sung metadata hoặc kiểm tra entity trong pipeline | Chạy trong processing loop; không thay thế provider cho việc đồng bộ nguồn ngoài |
| Incremental entity provider | Nguồn dữ liệu rất lớn, có pagination và cần kiểm soát backoff | Đọc theo từng đợt, commit delta, tránh giữ toàn bộ dữ liệu trong bộ nhớ |

Nếu tổ chức đã có hệ thống quản lý phần mềm hoặc nhân sự làm nguồn dữ liệu chuẩn, entity provider thường phù hợp hơn việc sao chép dữ liệu sang nhiều YAML thủ công. Nếu chỉ cần khai báo vài repository đặc biệt, static location có thể đơn giản hơn.

## 4. Cấu hình lịch đồng bộ của provider

Các discovery provider thường nhận trường `schedule` theo cấu trúc `SchedulerServiceTaskScheduleDefinition`. Những thuộc tính quan trọng:

| Thuộc tính | Ý nghĩa | Cách chọn |
| --- | --- | --- |
| `frequency` | Khoảng thời gian hoặc biểu thức cron giữa các lần chạy | Chọn theo tốc độ thay đổi dữ liệu và giới hạn API nguồn |
| `timeout` | Thời gian tối đa cho một lần chạy trước khi scheduler coi lần chạy đó hết hạn và cho phép lần chạy mới được tiếp quản | Đặt đủ dài cho lượt quét bình thường, có giới hạn |
| `initialDelay` | Thời gian chờ trước lần chạy đầu tiên của worker | Dùng để tránh nhiều tác vụ nặng cùng khởi động sau deploy |
| `scope` | Phạm vi điều phối/khóa giữa các worker | `global` để chỉ một worker chạy tại một thời điểm; `local` để mỗi host tự chạy |

### 4.1. Frequency

`frequency` hỗ trợ duration, cron hoặc kiểu trigger thủ công theo Scheduler Service. Ví dụ:

~~~yaml
schedule:
  frequency: { minutes: 30 }
  timeout: { minutes: 5 }
~~~

Lịch này yêu cầu provider chạy khoảng mỗi 30 phút. Đây là nhịp chạy theo cơ chế best-effort; scheduler cố gắng tránh các lần chạy chồng lấn. Nếu lần trước vẫn đang chạy, lần tiếp theo có thể bị trì hoãn. Không nên coi `frequency` là cam kết rằng mọi lượt quét sẽ bắt đầu đúng từng giây.

Nếu muốn dùng cron, có thể cấu hình:

~~~yaml
schedule:
  frequency:
    cron: '0 */2 * * *'
  timeout: { minutes: 10 }
~~~

Ví dụ này yêu cầu chạy vào phút 0 mỗi hai giờ. Hãy kiểm tra cú pháp cron theo Scheduler Service của phiên bản Backstage đang dùng.

### 4.2. Timeout

`timeout` giới hạn thời gian một invocation được xem là đang giữ quyền chạy. Khi hết timeout, scheduler giải phóng task để invocation mới có thể được tiếp quản, có thể bởi worker khác. Timeout không nên bị hiểu là chắc chắn hủy mọi request đang chạy ở nguồn ngoài; provider cần xử lý cancellation signal, retry và lỗi mạng phù hợp.

Timeout quá ngắn có thể khiến một lượt quét lớn liên tục bị xem là hết hạn. Timeout quá dài có thể làm chậm lần thử tiếp theo khi task bị treo. Chọn giá trị dựa trên thời gian chạy quan sát được, số repository và tốc độ API.

### 4.3. Initial delay

`initialDelay` cho worker thời gian ổn định sau khi khởi động, trước khi bắt đầu tác vụ nặng. Đây là độ trễ theo từng worker. Với `scope: global`, worker khác đã hoạt động vẫn có thể thực hiện task; do đó `initialDelay` không phải cách tạm dừng toàn bộ discovery trên cả cluster.

### 4.4. Global và local scope

- `global` là mặc định. Scheduler cố gắng bảo đảm chỉ một worker host thực hiện task tại một thời điểm trên toàn cụm, phân phối lượt chạy giữa các host.
- `local` không điều phối khóa giữa các host. Mỗi host chạy theo lịch của mình, nhưng scheduler vẫn tránh các lần chạy chồng lấn trên cùng host.

Đối với discovery đọc cùng một GitHub organization hoặc nguồn dùng chung, `global` thường phù hợp để tránh nhiều backend replica cùng quét một nguồn. Chỉ chọn `local` khi tác vụ thật sự cần chạy trên từng host hoặc đã có cơ chế phối hợp riêng.

Ví dụ cấu hình `local`:

~~~yaml
schedule:
  frequency: { minutes: 15 }
  timeout: { minutes: 5 }
  scope: local
~~~

Nếu có ba backend host, lịch local có thể tạo ba lượt discovery độc lập trong mỗi chu kỳ. Hãy tính tổng tải lên nguồn ngoài trước khi chọn cách này.

## 5. Giới hạn phạm vi GitHub Discovery

GitHub discovery provider quét organization hoặc GitHub App và đăng ký các entity được tìm thấy theo đường dẫn descriptor đã cấu hình. Đây là lựa chọn phổ biến để tự động phát hiện repository thay vì thêm từng location thủ công.

Provider GitHub cần được cài trong backend:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github
~~~

Và nạp cùng Catalog backend:

~~~ts
// packages/backend/src/index.ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github'));
~~~

### 5.1. Ví dụ cấu hình theo organization và bộ lọc

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

catalog:
  providers:
    github:
      platformEngineering:
        organization: acme
        catalogPath: '/catalog-info.yaml'
        filters:
          branch: main
          repository: '^(platform|payments|commerce)-.*$'
          topic:
            include:
              - backstage-catalog
            exclude:
              - archived
              - experiments
          visibility:
            - private
            - internal
          allowArchived: false
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }
          initialDelay: { seconds: 30 }
          scope: global
        pageSizes:
          repositories: 15
~~~

Ví dụ này chỉ mang tính minh họa; token phải được inject từ secret manager hoặc biến môi trường an toàn, không commit giá trị thật vào Git. GitHub integration cần token Personal Access Token có quyền đọc repository (tối thiểu scope `repo` theo hướng dẫn hiện hành) hoặc GitHub App có quyền `Contents: Read-only`.

### 5.2. Ý nghĩa từng bộ lọc

| Thuộc tính | Phạm vi giới hạn |
| --- | --- |
| `organization` | Organization/account được quét; mỗi organization có thể có provider ID riêng |
| `app` | GitHub App được dùng để discovery; dùng thay cho organization trong cấu hình provider tương ứng |
| `host` | GitHub Enterprise host đã khai báo trong `integrations.github` |
| `catalogPath` | Đường dẫn file descriptor cần tìm; mặc định là `/catalog-info.yaml` |
| `filters.branch` | Chỉ đọc branch được chỉ định; branch name không được chứa dấu `/` |
| `filters.repository` | Regular expression lọc theo tên repository |
| `filters.topic.include` | Chỉ nhận repository có ít nhất một topic trong danh sách include |
| `filters.topic.exclude` | Loại repository có ít nhất một topic trong danh sách exclude; exclude có ưu tiên cao hơn include |
| `filters.visibility` | Chỉ nhận repository có visibility `private`, `internal` hoặc `public` nằm trong danh sách |
| `filters.allowArchived` | Cho phép repository archived; mặc định là `false` |
| `validateLocationsExist` | Kiểm tra location có tồn tại trước khi phát ra; không dùng được cùng wildcard trong catalogPath |

Provider ID như `platformEngineering` là khóa định danh cấu hình provider instance, cho phép có nhiều cấu hình GitHub provider trong cùng một backend. Nên đặt ID mô tả rõ nguồn hoặc tổ chức; không bỏ cấp provider ID nếu không cần thiết vì Backstage sẽ dùng ID `default`.

### 5.3. Giới hạn catalogPath bằng glob

Nếu các repository lưu descriptor ở thư mục khác nhau, `catalogPath` có thể dùng wildcard:

~~~yaml
catalog:
  providers:
    github:
      platformEngineering:
        organization: acme
        catalogPath: '/services/**/catalog-info.yaml'
        filters:
          branch: main
          repository: '^platform-.*$'
        schedule:
          frequency: { hours: 1 }
          timeout: { minutes: 10 }
~~~

Một số mẫu:

| Pattern | Phạm vi tìm |
| --- | --- |
| `/catalog-info.yaml` | Descriptor ở root repository |
| `/services/*/catalog-info.yaml` | Một cấp thư mục con trong services |
| `/services/**/catalog-info.yaml` | Nhiều cấp thư mục con |
| `/**/*.yaml` | Các file YAML ở nhiều cấp, có nguy cơ mở rộng phạm vi lớn |

Wildcard giúp phù hợp cấu trúc monorepo, nhưng pattern quá rộng có thể khiến provider phát hiện nhiều file không phải descriptor. Nếu bật `validateLocationsExist: true`, wildcard không được hỗ trợ do giới hạn của GitHub API khi truy vấn repository objects.

### 5.4. Phân trang và giới hạn API

`pageSizes.repositories` điều chỉnh số repository lấy trong mỗi trang truy vấn GitHub GraphQL. Giá trị mặc định là 25; giảm giá trị khi gặp lỗi `RESOURCE_LIMITS_EXCEEDED` hoặc cần giảm kích thước truy vấn.

GitHub có rate limit API; tài liệu discovery hiện nêu mức 5.000 request mỗi giờ cho nhiều loại xác thực, có thể cao hơn với Enterprise hoặc GitHub App theo quyền và loại token. Mỗi lượt discovery có thể tạo request theo số lượng repository/location. Khi tăng quy mô, cần cân bằng:

- Tần suất quét.
- Số repository trong organization.
- Số file descriptor mỗi repository.
- Kích thước trang GraphQL.
- Loại credential và rate limit thực tế.
- Số provider instance và số organization được cấu hình.

Không nên chỉ tăng timeout để giải quyết rate limit; timeout không làm tăng quota của GitHub. Hãy giảm phạm vi, giảm tần suất, điều chỉnh page size hoặc dùng GitHub App phù hợp.

## 6. Đồng bộ theo sự kiện và lịch định kỳ

GitHub provider hỗ trợ nhận sự kiện như `github.push` và `github.repository` khi được cấu hình cùng Events backend và GitHub Events module. Webhook có thể giúp Backstage phản ứng nhanh hơn với thay đổi ở repository, thay vì chờ đến chu kỳ discovery tiếp theo.

Luồng sự kiện minh họa:

~~~mermaid
flowchart LR
    GH["GitHub repository"] -- "push / repository webhook" --> WH["Events endpoint"]
    WH --> EVT["Events backend<br/>GitHub module"]
    EVT --> GP["GitHub discovery provider"]
    GP --> CAT["Catalog ingestion"]
    CAT --> UI["Portal cập nhật"]
    SCH["Scheduled discovery"] --> GP
~~~

Để dùng sự kiện, cần:

1. Cấu hình webhook GitHub với các event `push` và `repository`.
2. Cài `@backstage/plugin-events-backend` và `@backstage/plugin-events-backend-module-github`.
3. Cấu hình endpoint/event topic phù hợp, thường là `/api/events/http/github`.
4. Thiết lập webhook secret và xác minh chữ ký request.
5. Kiểm tra Recent Deliveries của GitHub và log của Events backend.

Event-driven update giảm độ trễ khi có thay đổi, còn lịch định kỳ giúp discovery tiếp tục đối soát nguồn. Cần xác định rõ cơ chế của provider trong phiên bản đang chạy; không giả định webhook thay thế toàn bộ lịch hoặc bảo đảm không bao giờ bỏ lỡ sự kiện.

## 7. Phân biệt lịch provider với processingInterval

Đây là nhầm lẫn thường gặp khi điều chỉnh tốc độ cập nhật Catalog:

| Cấu hình | Tác động lên | Khi nào cần chỉnh |
| --- | --- | --- |
| `catalog.providers.<provider>.<id>.schedule` | Lịch provider quét nguồn ngoài và phát entity | Khi muốn điều chỉnh discovery/sync cadence |
| `catalog.processingInterval` | Nhịp processing loop chạy processors trên entity đã ingest | Khi cần điều chỉnh tần suất xử lý lại entity |
| `catalog.stitchingStrategy.pollingInterval` | Nhịp worker polling entity cần stitching | Khi điều chỉnh pipeline hoàn tất entity |
| `catalog.stitchingStrategy.stitchTimeout` | Lease của công việc stitching | Khi cần thay đổi thời gian cho phép worker giữ việc stitch |

Ví dụ:

~~~yaml
catalog:
  providers:
    github:
      platformEngineering:
        organization: acme
        catalogPath: '/catalog-info.yaml'
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }

  processingInterval: { minutes: 20 }

  stitchingStrategy:
    pollingInterval: { seconds: 1 }
    stitchTimeout: { minutes: 1 }
~~~

Ở đây, provider yêu cầu quét GitHub khoảng 30 phút một lần; processing loop có nhịp gợi ý 20 phút; stitching worker poll mỗi giây. Đây là ba giai đoạn khác nhau, không có nghĩa entity sẽ hiển thị đúng sau 1 giây hoặc đúng 20 phút sau khi GitHub thay đổi.

`processingInterval` là thời gian tối thiểu được gợi ý; Catalog có thể nhân với hệ số nhỏ và chọn thời gian ngẫu nhiên để dàn tải. Nếu hệ thống quá tải, thời gian thực tế còn dài hơn. Đặt quá thấp có thể tiêu thụ rate limit của các hệ thống ngoài mà processor truy vấn.

## 8. Giới hạn phạm vi bằng Catalog rules và provider options

### 8.1. Catalog rules kiểm soát kind được phép ingest

`catalog.rules` giới hạn loại entity được phép đi vào Catalog. Mặc định Catalog cho phép `Component`, `API` và `Location`. Nếu khai báo `catalog.rules`, danh sách mới thay thế mặc định; vì vậy phải đưa lại các kind vẫn cần được phép.

~~~yaml
catalog:
  rules:
    - allow: [Component, API, System, Domain, Resource, Location, Template]
~~~

Rules có thể áp dụng theo location. Ví dụ, chỉ cho phép Group từ file org-data:

~~~yaml
catalog:
  rules:
    - allow: [Component, API, System, Domain, Resource, Location, Template]
  locations:
    - type: url
      target: https://github.com/acme/org-data/blob/main/org-data.yaml
      rules:
        - allow: [Group, User]
~~~

Rules kiểm soát kind, không thay thế bộ lọc repository/branch/topic của discovery provider. Hai lớp này bổ sung cho nhau: provider giới hạn nguồn/file được quét, còn rules giới hạn loại entity được chấp nhận.

### 8.2. Tắt provider bằng providerOptions

Có thể vô hiệu hóa entity provider theo cấu hình:

~~~yaml
catalog:
  providerOptions:
    github:
      disabled: true
~~~

Tên provider phải khớp với provider đã đăng ký trong backend. Hãy kiểm tra cấu hình và schema của phiên bản provider đang dùng; một số provider có nhiều instance với provider ID khác nhau.

### 8.3. Tắt hoặc sắp xếp processor

`catalog.processorOptions` điều khiển processor, không phải entity provider:

~~~yaml
catalog:
  processorOptions:
    myCompanyMetadataProcessor:
      disabled: false
      priority: 10
~~~

Priority thấp hơn chạy trước; mặc định là 20. Chỉ chỉnh khi hiểu processor đang làm gì và có phụ thuộc thứ tự. Không dùng processor priority để giới hạn số repository discovery.

## 9. Orphan, xóa entity và nguồn dữ liệu không còn hoạt động

Giới hạn discovery có thể làm một repository hoặc entity không còn được provider phát hiện. Cần hiểu cách Catalog xử lý dữ liệu biến mất để tránh xóa nhầm hoặc giữ lại metadata cũ.

### 9.1. Orphan do processing graph

Entity có thể trở thành orphan khi parent không còn phát ra entity con đó, ví dụ:

- File `catalog-info.yaml` được chuyển vị trí nhưng location đăng ký chưa được cập nhật.
- Một Location parent bỏ target trỏ tới entity con.
- Processor quét hệ thống bên ngoài không còn tìm thấy một User/Group trước đây.

Khi không còn parent nào giữ entity, Catalog gắn annotation `backstage.io/orphan: 'true'`. Mặc định, Catalog tự động xóa entity orphan; có thể giữ lại bằng:

~~~yaml
catalog:
  orphanStrategy: keep
~~~

Lỗi đọc một file riêng lẻ hoặc YAML hỏng không tự động đồng nghĩa entity bị orphan. Catalog có thể đánh dấu lỗi xử lý trên entity hiện có để người sở hữu điều tra.

### 9.2. Entity do provider quản lý

Entity provider quản lý một bucket riêng. Khi provider thông báo entity bị loại khỏi bucket, Catalog thực hiện eager deletion đối với entity và dữ liệu phụ thuộc được tạo ra từ nó nếu không còn parent khác giữ lại. Cơ chế này khác orphaning do processor không còn phát ra entity con.

Nếu provider bị gỡ khỏi cấu hình, mặc định các entity do provider đó cung cấp sẽ bị loại khỏi Catalog. Muốn giữ lại các entity này, có thể cấu hình:

~~~yaml
catalog:
  orphanProviderStrategy: keep
~~~

Nếu trước đây đã có provider nạp dữ liệu mà giờ muốn tạm ngừng chạy nhưng vẫn giữ entity, tài liệu Backstage khuyến nghị thêm provider trở lại và đặt lịch với khoảng thời gian rất lớn thay vì xóa cấu hình provider ngay.

### 9.3. Readonly mode

Nếu Backstage được dùng như bản mirror của một nguồn dữ liệu authoritative và không muốn người dùng tự đăng ký/gỡ location qua Catalog API, có thể bật:

~~~yaml
catalog:
  readonly: true
~~~

Readonly mode vô hiệu hóa thao tác đăng ký và xóa location qua Catalog API. Những plugin dựa vào API để tạo, cập nhật hoặc xóa location có thể không hoạt động như trước. Chế độ này không phải bộ lọc discovery; provider và static locations vẫn cần được cấu hình đúng.

## 10. Thiết kế lịch và phạm vi theo quy mô

Không có một tần suất tối ưu cho mọi tổ chức. Hãy bắt đầu từ mức độ thay đổi dữ liệu và chi phí gọi API:

| Loại nguồn | Lịch khởi đầu tham khảo | Phạm vi |
| --- | --- | --- |
| Organization GitHub vài chục repo | 30–60 phút | Chọn branch chính, repository có topic catalog |
| GitHub Enterprise nhiều trăm repo | 1–2 giờ, có webhook nếu cần cập nhật nhanh | Regex repo, visibility, archived, catalogPath |
| Hệ thống nhân sự thay đổi theo ngày | Theo lịch vài giờ hoặc theo event | Chỉ nhóm/user đang hoạt động và các trường cần dùng |
| Nguồn dữ liệu hàng chục nghìn entity | Dùng incremental provider, nhiều burst | Pagination, backoff và delta updates |
| Static location cố định | Nạp từ cấu hình khi backend khởi động | Chỉ khai báo location cần thiết |

Các khoảng thời gian trên là điểm khởi đầu để thử nghiệm, không phải giá trị mặc định bắt buộc của Backstage. Đo thời gian chạy, API request, số entity và độ trễ thực tế rồi điều chỉnh.

### Quy trình tinh chỉnh

1. **Đo hiện trạng:** ghi nhận số repository, số descriptor, số entity, thời gian mỗi lượt quét và số request tới nguồn.
2. **Thu hẹp phạm vi trước:** bỏ fork, archived repo, branch không cần thiết và các repository không có metadata chuẩn.
3. **Đặt lịch phù hợp:** chọn frequency theo tốc độ thay đổi; timeout dựa trên thời gian chạy quan sát được; initialDelay để dàn tải startup.
4. **Chọn scope:** ưu tiên global cho task đọc cùng nguồn dùng chung; local khi có lý do rõ ràng.
5. **Theo dõi rate limit:** quan sát response/API quota và điều chỉnh page size, credential hoặc frequency.
6. **Kiểm tra kết quả Catalog:** xác nhận entity mới xuất hiện, entity thay đổi được cập nhật và entity không còn nguồn được xử lý theo chiến lược orphan đã chọn.
7. **Mở rộng từng bước:** thêm organization/provider ID mới sau khi provider hiện tại ổn định.

## 11. Theo dõi và xử lý sự cố

Các tín hiệu nên theo dõi:

| Tín hiệu | Điều nó cho biết |
| --- | --- |
| Thời điểm chạy gần nhất và lần chạy tiếp theo | Provider có chạy theo cadence dự kiến không |
| Thời lượng mỗi invocation | Timeout có đủ dài và workload có tăng không |
| Số repository/location/entity phát hiện | Scope có rộng hoặc hẹp bất thường không |
| HTTP 403/429 hoặc rate-limit response | Credential thiếu quyền hoặc đã chạm giới hạn API |
| Số entity unprocessed/processed/stitched | Pipeline có đang xử lý kịp dữ liệu được nạp không |
| Số entity có processing error/orphan | Metadata, nguồn hoặc quan hệ có vấn đề không |
| Log/event của provider | Repository nào bị bỏ qua, file nào không đọc được, lỗi nào lặp lại |

Một số cách xử lý:

- **Discovery không tìm thấy repository:** kiểm tra organization/App, provider ID, branch, regex, topic, visibility và catalogPath.
- **Không đọc được `catalog-info.yaml`:** kiểm tra quyền GitHub App/PAT, integration host, branch, đường dẫn và quyền đọc Contents.
- **Bị rate limit:** giảm frequency, thu hẹp repository, giảm page size, cân nhắc GitHub App hoặc chia organization thành provider có phạm vi rõ ràng.
- **Task timeout:** đo số repo và thời gian truy vấn, tăng timeout hợp lý, chia nhỏ phạm vi hoặc dùng incremental provider.
- **Entity biến mất sau thay đổi filter:** kiểm tra provider bucket và orphanProviderStrategy trước khi kết luận đó là lỗi xử lý.
- **Entity hiện lỗi hoặc chưa cập nhật:** kiểm tra processing errors, processor logs, event logs và stitching queue.
- **Entity xuất hiện lại sau khi xóa:** xác định nguồn/parent còn đang quản lý entity; gỡ location hoặc thay đổi nguồn authoritative thay vì chỉ xóa entity đầu ra.

Backstage có thể phát event khi Catalog gặp lỗi. Có thể subscribe Events backend để tập trung log/alert, đồng thời dùng Unprocessed Entities và trạng thái entity để hỗ trợ điều tra. Không nên chỉ dựa vào số entity trên trang Catalog để kết luận provider đã đồng bộ thành công.

## 12. Ví dụ triển khai cho DEVOPS_BACKSTAGE

Giả sử tổ chức `acme` có ba nhóm repository:

- `platform-*`: công cụ và thư viện nền tảng.
- `payments-*`: dịch vụ thanh toán.
- `commerce-*`: dịch vụ thương mại.

Nhóm platform chỉ muốn ingest repository trên branch `main`, có file `catalog-info.yaml` ở root, có topic `backstage-catalog`, visibility nội bộ/private và không lấy repository archived.

Một cấu hình phù hợp:

~~~yaml
catalog:
  providers:
    github:
      acmePlatform:
        organization: acme
        catalogPath: '/catalog-info.yaml'
        filters:
          branch: main
          repository: '^(platform|payments|commerce)-.*$'
          topic:
            include:
              - backstage-catalog
            exclude:
              - experiments
          visibility:
            - private
            - internal
          allowArchived: false
        schedule:
          frequency: { minutes: 45 }
          timeout: { minutes: 8 }
          initialDelay: { seconds: 60 }
          scope: global
        pageSizes:
          repositories: 20
~~~

Nếu cần discovery nhiều organization, tạo provider ID riêng cho mỗi organization hoặc dùng cấu hình GitHub App theo khả năng của provider. Không gộp tất cả nguồn vào một regex quá rộng khi các nhóm có quy tắc sở hữu và vòng đời khác nhau.

Đối với hệ thống nhân sự, nên dùng provider riêng và một lịch riêng phù hợp với tốc độ thay đổi nhân sự. Đừng dùng lịch GitHub để điều khiển provider LDAP hoặc processor metadata; mỗi nguồn có thể có cadence và cách đồng bộ khác nhau.

## 13. Bài thực hành định hướng

Hãy cấu hình discovery cho một Backstage portal có GitHub organization `acme`:

1. Cài GitHub catalog backend module và thiết lập GitHub integration bằng credential có quyền đọc repository tối thiểu.
2. Tạo provider ID `platformEngineering` và chỉ quét branch `main`.
3. Dùng regex chỉ nhận repository bắt đầu bằng `platform-` hoặc `payments-`.
4. Chỉ ingest repository có topic `backstage-catalog`, loại trừ topic `experiments`, bỏ repository archived.
5. Chỉ tìm `catalog-info.yaml` ở root; sau đó thử glob `/services/**/catalog-info.yaml` và quan sát sự khác biệt.
6. Đặt schedule 30 phút, timeout 5 phút, initialDelay 30 giây, scope global.
7. Giảm `pageSizes.repositories` xuống 10 nếu thử nghiệm gặp resource limit.
8. So sánh lịch provider với `catalog.processingInterval` và `catalog.stitchingStrategy.pollingInterval`.
9. Thử bỏ một repository khỏi phạm vi filter và quan sát entity được provider xử lý ra sao.
10. Thử `orphanProviderStrategy: keep` trong môi trường kiểm thử để hiểu tác động khi provider không còn được cấu hình.

**Kết quả mong đợi:** người học có thể chọn đúng loại ingestion, thiết lập lịch đồng bộ phù hợp, giới hạn repository và descriptor được phát hiện, giải thích tác động của provider scope và xử lý an toàn khi dữ liệu biến mất khỏi nguồn.

## Tài liệu tham khảo

- [Backstage – Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage – GitHub Discovery](https://backstage.io/docs/integrations/github/discovery/)
- [Backstage – External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/)
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Backstage – Incremental Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/incremental-entity-providers/)
- [Backstage – SchedulerServiceTaskScheduleDefinition](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskScheduleDefinition.html)
- [Backstage – GitHub Integration](https://backstage.io/docs/integrations/github/locations/)
