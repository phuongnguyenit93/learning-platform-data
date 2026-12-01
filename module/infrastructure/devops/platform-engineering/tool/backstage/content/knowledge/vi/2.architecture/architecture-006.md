# Ranh giới dữ liệu giữa catalog và các nguồn thông tin gốc

## Mục tiêu học tập

Sau bài học thuộc chương **Kiến trúc**, bạn có thể:

1. Giải thích vai trò của **Software Catalog** trong Backstage và vì sao không nên xem cơ sở dữ liệu Catalog là nguồn chân lý cho mọi thông tin.
2. Xác định hệ thống chịu trách nhiệm cho từng loại dữ liệu: metadata phần mềm, người dùng/nhóm, tài liệu, mã nguồn và trạng thái vận hành.
3. Mô tả luồng **ingestion → processing → stitching → Catalog API**, bao gồm tính nhất quán cuối cùng (*eventual consistency*) và nguồn gốc của entity.
4. Thiết kế luồng đọc, luồng cập nhật, đồng bộ và xử lý xung đột sao cho dữ liệu có một chủ quản rõ ràng.
5. Phân biệt metadata sở hữu trong Catalog với quyền truy cập thực tế; lựa chọn thời điểm dùng Catalog hoặc truy vấn hệ thống gốc từ plugin.

Mô-đun **DEVOPS_BACKSTAGE** hướng tới xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates, TechDocs và các plugin DevOps thành trải nghiệm tự phục vụ. Ranh giới dữ liệu là quyết định kiến trúc xuyên suốt: nếu xác định sai nơi lưu và nơi sửa thông tin, một portal trông có vẻ thống nhất nhưng sẽ hiển thị dữ liệu mâu thuẫn, lỗi thời và khó kiểm soát.

## 1. Catalog là điểm tổng hợp, không phải chủ sở hữu tất cả dữ liệu

Giả sử trang `invoice-api` trong Backstage hiển thị tên service, owner, repository, trạng thái pipeline, namespace Kubernetes và tài liệu. Các thông tin đó có **nguồn có thẩm quyền khác nhau**:

- Tên component, mô tả, vòng đời, quan hệ hệ thống: thường được khai báo trong `catalog-info.yaml` cùng repository.
- Danh tính người dùng, tên nhóm, thành viên và cơ cấu tổ chức: thường đến từ IdP, LDAP, Microsoft Entra ID hoặc hệ thống nhân sự mà tổ chức chọn.
- Mã nguồn, nhánh mặc định và pull request: do dịch vụ quản lý Git giữ.
- Pipeline và lần chạy CI/CD: do hệ thống CI/CD giữ.
- Deployment, pod, trạng thái runtime: do Kubernetes hoặc nền tảng thực thi giữ.
- Metric, log, trace, cảnh báo: do các hệ thống quan sát tương ứng giữ.
- Nội dung tài liệu TechDocs: thường là Markdown trong Git; hệ thống xuất bản TechDocs phục vụ bản tài liệu đã build.

Catalog lưu **biểu diễn được chuẩn hóa** của những thực thể và quan hệ cần thiết để khám phá, tìm owner và liên kết công cụ. Nó cung cấp API thuận tiện cho giao diện, bộ tìm kiếm và plugin. Catalog **không tự biến thành hệ thống quản lý Git, kho metric, hệ thống nhân sự hay bộ điều khiển Kubernetes**.

Một nguyên tắc hữu ích là:

> Hệ thống gốc quyết định giá trị của dữ liệu mà nó quản lý; Catalog quyết định cách biểu diễn và liên kết phần metadata cần thiết trong trải nghiệm developer portal.

Ở đây, **nguồn chân lý** (*source of truth*) là nơi có trách nhiệm cập nhật và giải quyết tranh chấp về một giá trị. **Bản sao đọc** (*read model*) là dữ liệu được tổng hợp để truy vấn thuận tiện. Cơ sở dữ liệu của Catalog thường đóng vai trò bản sao đọc đối với metadata lấy từ các nguồn bên ngoài, dù nó cũng quản lý trạng thái nội bộ của quá trình ingest/processing và đăng ký location.

## 2. Ranh giới ở cấp trường dữ liệu

Không thể kết luận rằng “Git là nguồn chân lý cho mọi thứ” hoặc “IdP luôn là nguồn chân lý”. Phải xác định **nguồn có thẩm quyền theo từng loại entity và từng trường**, nhất là khi nhiều hệ thống cùng chứa thông tin gần giống nhau.

| Thông tin trên portal | Nguồn có thẩm quyền được đề xuất | Catalog giữ gì? | Cách thay đổi đúng |
| --- | --- | --- | --- |
| Tên, mô tả, `type`, `lifecycle` của `Component` | Metadata YAML trong repository | Entity `Component` đã xử lý | Pull request sửa `catalog-info.yaml` |
| Owner chính của service | Quy trình sở hữu service; thường khai báo `spec.owner` trong Git | Entity ref và quan hệ `ownedBy` | Chuyển giao trách nhiệm, sửa YAML, review |
| Tồn tại, tên và thành viên của `Group` / `User` | Hệ thống tổ chức đã được chỉ định, như IdP/LDAP/HR | Entity `Group`, `User` và quan hệ được đồng bộ | Sửa ở hệ thống tổ chức, đợi entity provider đồng bộ |
| Đường dẫn mã nguồn | Repository/metadata quản trị repository | URL, annotation hoặc entity ref để định vị | Sửa ở nguồn metadata có thẩm quyền; đổi repository cần cập nhật liên kết |
| Tình trạng pipeline, commit mới nhất | CI/CD và Git | Thường chỉ giữ thông tin định danh để plugin truy vấn | Xem hoặc thao tác tại CI/CD/Git qua API được cấp quyền |
| Pod và trạng thái deployment hiện tại | Kubernetes / nền tảng thực thi | Chỉ giữ metadata ổn định giúp ánh xạ service | Đọc trực tiếp qua plugin tích hợp, không cập nhật thủ công vào Catalog |
| Nội dung runbook/TechDocs | File tài liệu trong Git | Annotation trỏ đến nguồn tài liệu | Sửa tài liệu qua Git; pipeline build và xuất bản |
| Alert, SLO, log và metric | Monitoring/observability | Định danh dịch vụ hoặc URL tích hợp | Đọc hệ thống quan sát, dùng dữ liệu mới nhất phù hợp |
| Quyền triển khai, tạo repository | Chính sách của portal **và** quyền tại hệ thống đích | Thông tin hỗ trợ quyết định quyền, nếu được phép | Cập nhật policy, IdP và quyền Git/cloud qua quy trình quản trị |

Đây là **một cách phân công đề xuất**, không phải cấu hình bắt buộc cho mọi tổ chức. Nếu doanh nghiệp quản lý toàn bộ ownership tại một CMDB, CMDB có thể là nguồn dữ liệu sở hữu; khi đó cần thiết kế provider/processor và tránh duy trì song song một trường owner có hai nơi được quyền sửa.

### Câu hỏi để xác định nguồn có thẩm quyền

Với mỗi trường cần đưa lên portal, nhóm kiến trúc nên ghi rõ:

1. **Ai tạo và chịu trách nhiệm giá trị này?** Nhóm ứng dụng, quản trị tổ chức, nền tảng hay công cụ vận hành?
2. **Nơi nào cho phép sửa?** Git pull request, hệ thống nhân sự, API CI/CD hay dashboard?
3. **Bao lâu dữ liệu thay đổi?** Theo quý, mỗi pull request, mỗi lần triển khai hay từng giây?
4. **Độ trễ cho phép là bao nhiêu?** Phút có chấp nhận được không, hay phải phản ánh ngay?
5. **Ai được xem và ai được thao tác?** Dữ liệu có nhạy cảm hay kéo theo quyền quản trị?
6. **Khi hai nguồn mâu thuẫn thì tin nguồn nào?** Có quy tắc ưu tiên và kênh sửa sai không?

Nếu chưa trả lời được, việc thêm trường đó vào Catalog có thể tạo thêm một bản sao khó bảo trì.

## 3. Luồng dữ liệu: từ nguồn gốc đến trang Backstage

Backstage Catalog có các khâu chính: **entity provider** nạp dữ liệu gốc (*ingestion*), **policies/processors** kiểm tra và làm giàu (*processing*), sau đó **stitcher** kết hợp kết quả thành entity cuối cùng được phục vụ qua **Catalog API**.

```mermaid
flowchart LR
  subgraph ORIGINAL["Nguồn có thẩm quyền"]
    GIT["Git: catalog-info.yaml"]
    ORG["IdP / LDAP: User, Group"]
    CMDB["CMDB / registry khác"]
  end
  GIT --> INGEST["Entity providers / Locations"]
  ORG --> INGEST
  CMDB --> INGEST
  INGEST --> RAW[("Raw entities")]
  RAW --> PROCESS["Policies + Entity Processors"]
  PROCESS --> RES["Entity đã xử lý + relations + errors"]
  RES --> STITCH["Stitching"]
  STITCH --> FINAL[("Final catalog entities")]
  FINAL --> API["Catalog API"]
  API --> UI["Catalog UI / Search / Plugins"]

  GIT2["Git / CI"]
  K8S["Kubernetes"]
  OBS["Monitoring"]
  UI -. "Plugin truy vấn dữ liệu động" .-> GIT2
  UI -. "Qua backend/API được bảo vệ" .-> K8S
  UI -. "Qua backend/API được bảo vệ" .-> OBS
```

### 3.1 Ingestion: nạp entity có nguồn gốc rõ ràng

**Entity provider** lấy entity từ một nguồn đã cấu hình, chuẩn hóa thành dạng Backstage hiểu được và báo cho Catalog biết tập entity được thêm, cập nhật hoặc xóa. Provider có thể chạy theo lịch hoặc phản ứng với sự kiện, tùy cách triển khai.

Nguồn thường gặp gồm:

- **Location trong Git**: URL trỏ đến file descriptor, có thể được đăng ký qua portal hoặc cấu hình backend.
- **Provider cho hệ thống tổ chức**: đọc `Group`/`User` từ IdP hoặc LDAP theo cơ chế tích hợp.
- **Provider tùy chỉnh**: chuyển đổi dữ liệu từ registry, CMDB hoặc hệ thống nội bộ thành entity.

Provider chịu trách nhiệm về **nguồn entity đầu vào**: nó sở hữu tập entity mà chính nó đưa vào ingestion. Backstage theo dõi entity thuộc provider nào và **không cho hai provider phát cùng một entity ref**. Điều này khác với `spec.owner`, vốn biểu thị **nhóm chịu trách nhiệm nghiệp vụ đối với một component**.

### 3.2 Processing: kiểm tra, bổ sung và tạo quan hệ

Entity mới nạp được áp dụng validation cơ bản rồi chuyển sang chu trình xử lý. Policies và processors có thể:

- Kiểm tra định dạng và ràng buộc của entity.
- Diễn giải `spec.owner` hoặc `spec.system` để phát sinh quan hệ `ownedBy`, `partOf` tùy loại entity.
- Thêm annotation liên quan đến nguồn gốc hoặc tích hợp.
- Phát sinh entity phụ, quan hệ hoặc lỗi xử lý.

Processor hoạt động trong chu trình của Catalog và được gọi nhiều lần theo lịch xử lý. Vì thế không nên biến processor thành nơi liên tục gọi API bên ngoài có độ trễ lớn. Nguồn ngoài cần lịch đồng bộ riêng thường phù hợp với **entity provider** hơn; trạng thái runtime thay đổi liên tục thường phù hợp với **plugin truy vấn trực tiếp** hơn.

### 3.3 Stitching: tạo dữ liệu sẵn sàng cho người đọc

Stitcher kết hợp entity đã xử lý, quan hệ và thông tin lỗi thành biểu diễn cuối cùng. Catalog API phục vụ **final entities**, không trực tiếp trả về file YAML gốc chưa xử lý. Frontend và các plugin thường đọc từ API này để tra cứu entity, owner và quan hệ.

Hệ quả kiến trúc:

- Giá trị trả về có thể gồm **trường dẫn xuất** hoặc quan hệ mà file gốc không khai báo nguyên dạng.
- Thao tác ghi file tại nguồn không đồng nghĩa Catalog API phản ánh ngay tức thì.
- Nếu một lần xử lý lỗi, bản entity thành công trước đó có thể vẫn xuất hiện, kèm thông tin lỗi tùy trường hợp; người vận hành phải xem trạng thái xử lý thay vì suy đoán “có trang entity tức là dữ liệu còn mới”.

## 4. Một ví dụ có hai nguồn chân lý khác nhau

Giả sử repository Git khai báo service bằng file `catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  title: Invoice API
  description: Dịch vụ phát hành và tra cứu hóa đơn
  annotations:
    backstage.io/source-location: url:https://github.com/example-org/invoice-api/
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
  system: billing
```

Trong khi đó, danh sách nhóm và thành viên được đồng bộ từ IdP dưới dạng entity `Group`/`User`. Đây là hai phần dữ liệu độc lập:

- **Repository Git** có thẩm quyền đối với câu hỏi “service này khai báo owner là ai?” và các metadata của `Component`.
- **IdP** có thẩm quyền đối với câu hỏi “nhóm `team-billing` hiện có tồn tại và gồm những thành viên nào?”.
- **Catalog** kết nối chúng bằng ref và quan hệ để người dùng bấm từ service sang trang team.

Ví dụ, `spec.owner: group:default/team-billing` được processor diễn giải thành quan hệ `ownedBy`. Nó **không tự tạo ra nhóm có thật**. Nếu entity `group:default/team-billing` chưa được đồng bộ hoặc đã đổi tên, quan hệ có thể trỏ tới entity chưa tồn tại (*dangling relation*); người dùng có thể gặp liên kết không mở được.

### Ranh giới của ba loại “owner”

| Thuật ngữ | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Provider ownership** | Provider nào có quyền đưa/xóa raw entity này trong Catalog? | Git location provider phụ trách `component:default/invoice-api` |
| **Software ownership** | Nhóm nào chịu trách nhiệm duy trì service? | `spec.owner: group:default/team-billing` |
| **Authorization** | Người đang đăng nhập được phép xem hoặc thực hiện thao tác nào? | Được xem Catalog nhưng không được deploy production |

Ba khái niệm này không thay thế nhau. Đặc biệt, **`spec.owner` là metadata dùng để định hướng trách nhiệm, không phải quyền deploy, quyền đọc secret hay quyền sửa repository**.

### Nguồn gốc thực thể và đường dẫn chỉnh sửa

Khi entity được lấy từ location, Backstage có thể gắn những annotation do hệ thống quản lý:

- `backstage.io/managed-by-location`: location mà entity được lấy từ đó.
- `backstage.io/managed-by-origin-location`: location đăng ký ban đầu dẫn đến việc tạo entity; có thể khác location trực tiếp khi có sự chuyển tiếp.
- `backstage.io/view-url` và `backstage.io/edit-url`: hỗ trợ xem/chỉnh sửa nguồn metadata khi được cung cấp phù hợp.
- `backstage.io/source-location`: trỏ tới mã nguồn của entity; nơi chứa mã nguồn có thể khác nơi chứa descriptor.

Các annotation `managed-by-*` được Catalog bổ sung cho các luồng location tương ứng, **không phải trường mà tác giả nên tự điền tùy ý**. Cũng không nên cho rằng `managed-by-location` luôn là URL file Git: kiểu location và target phụ thuộc nguồn tích hợp.

## 5. Luồng đọc khác luồng ghi

Kiến trúc nên thể hiện **read path** và **write path** tách bạch:

```mermaid
sequenceDiagram
  actor Dev as Developer
  participant UI as Backstage UI
  participant Catalog as Catalog API
  participant Git as Git (metadata gốc)
  participant CI as Git workflow / CI
  Dev->>UI: Tìm invoice-api và owner
  UI->>Catalog: GET entity / relations
  Catalog-->>UI: Bản tổng hợp đã xử lý
  UI-->>Dev: Trang service
  Dev->>UI: Yêu cầu đổi owner
  UI->>Git: Tạo PR cập nhật catalog-info.yaml
  Git-->>Dev: Liên kết PR cần review
  Dev->>Git: Review và merge theo quyền
  Git-->>CI: Thay đổi metadata
  Note over Git,Catalog: Provider/processor đồng bộ không tức thì
  Catalog-->>UI: Entity đã cập nhật ở lần xử lý phù hợp
```

**Đọc:** giao diện đọc Catalog API để lấy mô hình entity thống nhất, tránh truy vấn đồng thời nhiều nguồn chỉ để dựng danh sách service.

**Ghi:** khi developer đổi owner hoặc mô tả của một service được quản lý bằng Git, thao tác phù hợp là **tạo pull request sửa file nguồn**, qua review rồi để cơ chế đồng bộ cập nhật Catalog. Software Template hoặc plugin có thể giúp tạo PR, nhưng kết quả cuối cùng cần đi qua nguồn có thẩm quyền.

Đối với dữ liệu nhóm từ IdP, thao tác đổi tên nhóm hoặc thành viên phải được thực hiện qua quy trình của IdP. Backstage có thể cung cấp nút điều hướng hoặc workflow được phân quyền, nhưng không nên tạo một bản Group thủ công để “ghi đè” provider tổ chức.

**Không thiết kế luồng ghi bằng cách chỉ sửa final entity trong cơ sở dữ liệu Catalog.** Dữ liệu được nạp/xử lý lại có thể thay đổi kết quả, và cách sửa đó bỏ qua quy trình kiểm soát của nguồn gốc.

## 6. Khi nào giữ metadata trong Catalog, khi nào đọc dữ liệu động?

Đặt câu hỏi: người dùng cần **hiểu service là gì và kết nối tới đâu**, hay cần **biết trạng thái chính xác ngay lúc này**?

| Dữ liệu | Cách triển khai phù hợp | Lý do |
| --- | --- | --- |
| Owner, lifecycle, loại component, domain, system | Entity và quan hệ trong Catalog | Tương đối ổn định, cần tìm kiếm và điều hướng |
| Liên kết repository, định danh project CI, định danh service monitoring | Annotation/metadata có kiểm soát hoặc quy ước ánh xạ | Giúp plugin biết truy vấn hệ thống nào |
| Commit mới nhất, PR đang mở | Plugin gọi Git API hoặc dữ liệu được cập nhật bởi plugin thích hợp | Thay đổi thường xuyên |
| Pipeline đang chạy | Plugin lấy từ CI/CD qua backend tích hợp | Cần trạng thái gần thời gian thực |
| Số replica, pod lỗi, rollout | Plugin Kubernetes hoặc API nền tảng | Trạng thái runtime, không phải cấu trúc tổ chức |
| Latency, error rate, log và trace | Plugin quan sát và hệ thống monitoring | Dữ liệu tần suất cao, có quyền và thời gian truy vấn riêng |
| Tiêu chuẩn chạy service, runbook, kiến trúc | TechDocs từ file tài liệu | Cần lịch sử chỉnh sửa, review, phát hành |

Ví dụ, khi một service có `spec.lifecycle: production`, điều này có nghĩa service được **phân loại** là đang ở giai đoạn production; nó **không có nghĩa** Kubernetes đang có pod khỏe, deployment đang thành công hay uptime đạt mục tiêu.

Nếu tổ chức muốn gắn thông tin deployment vào entity, nên lưu khóa định danh ổn định như namespace, service name hoặc project ID trong metadata được quản trị. Plugin dùng khóa đó để gọi nguồn gốc với quyền phù hợp. Không nên đồng bộ hàng nghìn bản ghi trạng thái pod từng giây vào metadata Catalog.

### Mẫu tích hợp plugin đọc đúng nguồn

```text
1. Đọc entity component:default/invoice-api từ Catalog API.
2. Trích annotation định danh dự án CI hoặc workload.
3. Xác thực/quyền người xem tại backend của plugin.
4. Gọi API CI/CD hoặc Kubernetes tương ứng.
5. Hiển thị trạng thái kèm nguồn dữ liệu, thời điểm lấy và cách mở chi tiết.
6. Nếu API ngoài lỗi: hiển thị "không lấy được trạng thái" thay vì suy ra "đang ổn".
```

Đây là **luồng khái niệm**. Annotation dùng để ánh xạ và API cụ thể phụ thuộc plugin/công cụ mà tổ chức lựa chọn. Backstage không tự đảm bảo mọi plugin đều có trạng thái realtime, cache, audit hoặc permission giống nhau.

## 7. Tính nhất quán cuối cùng và độ mới của dữ liệu

Catalog hoạt động bằng các bước ingest và xử lý bất đồng bộ. Vì vậy dữ liệu có **độ trễ đồng bộ** (*sync lag*) giữa nguồn và final entity. Độ trễ thực tế phụ thuộc provider, lịch cập nhật, tốc độ processing, lỗi nguồn ngoài, khối lượng entity và cấu hình triển khai.

Hãy phân biệt ba mốc:

- **T0 – Source changed:** pull request được merge, IdP cập nhật nhóm hoặc CMDB đổi bản ghi.
- **T1 – Ingested:** entity provider/location nhận biết thay đổi và phát dữ liệu mới.
- **T2 – Visible:** processing/stitching hoàn tất, Catalog API trả về bản phản ánh thay đổi.

```text
Nguồn gốc (T0) ---- ingest (T1) ---- process/stitch (T2) ---- UI
                   |                |
            độ trễ phát hiện    độ trễ xử lý
```

Những thao tác dựa vào Catalog cần chấp nhận khả năng thông tin chưa cập nhật. Không nên giả định rằng ngay sau khi merge PR, gọi Catalog API sẽ trả giá trị mới. Nếu một tác vụ có tính quyết định an toàn hoặc thực thi, **kiểm tra trạng thái và quyền tại hệ thống đích trước khi hành động**.

### Những trạng thái dễ nhầm

1. **Nguồn đã sửa nhưng trang chưa đổi:** provider chưa quét hoặc chu trình xử lý chưa hoàn tất.
2. **Trang còn hiện entity dù nguồn lỗi:** một lần xử lý bị lỗi có thể không thay thế bản thành công trước; cần xem lỗi xử lý.
3. **Thay đổi quan hệ nhưng chưa có entity đích:** owner ref tồn tại về mặt cú pháp nhưng entity Group tương ứng chưa đồng bộ hoặc tên không khớp.
4. **Entity bị đánh dấu orphan hoặc biến mất:** nguồn/đường dẫn đăng ký thay đổi, hoặc provider xóa entity. Cách xử lý orphan có thể phụ thuộc cấu hình và đường đi ingest.

Không có một giá trị “mới nhất” áp dụng chung cho mọi trường trên portal: metadata có thể chấp nhận trễ vài phút, nhưng thông tin deployment trước một thao tác rollback thường phải lấy lại trực tiếp.

## 8. Xử lý thiếu nguồn, xung đột và xóa dữ liệu

### 8.1 Hai nguồn cùng khai báo một entity

Giả sử một provider nội bộ tạo `group:default/team-billing`, trong khi provider IdP cũng tạo cùng ref. Đây là xung đột **quyền phát entity** giữa các provider. Không nên coi Catalog là công cụ tự hợp nhất hai bản ghi theo thứ tự bất kỳ.

Cách xử lý: chỉ định một provider có thẩm quyền đối với `Group`; các nguồn còn lại chỉ làm giàu thông tin qua cơ chế được thiết kế và có quy tắc rõ ràng, hoặc đổi namespace/ref khi mô hình thực sự khác. Việc ánh xạ ref cần ổn định và tránh trùng tên trong tổ chức.

### 8.2 Git và hệ thống tổ chức không khớp owner

Giả sử `catalog-info.yaml` khai báo `team-billing`, nhưng sau tái cơ cấu IdP chỉ còn `team-finance`.

- **Không tự sửa dữ liệu Group trong Catalog** để làm cho owner cũ trông vẫn hợp lệ.
- Xác nhận quy trình chuyển giao trách nhiệm và nhóm owner mới với bên có thẩm quyền.
- Tạo PR thay `spec.owner` trong Git; đồng bộ entity Group theo IdP.
- Sau khi hai nguồn cập nhật, kiểm tra `ownedBy` và liên kết owner trên trang service.
- Có thể phát hiện sớm bằng kiểm tra quan hệ owner bị treo và báo cho nhóm quản trị metadata.

### 8.3 Xóa nguồn khác với xóa quan hệ

Catalog có hai khái niệm cần phân biệt:

**Provider loại bỏ một raw entity khỏi tập mà provider quản lý.** Backstage có thể xóa entity đó và những entity phụ thuộc được phát sinh từ nó nếu không còn gốc nào giữ chúng.

**Một processor hoặc entity cha ngừng phát hiện entity con.** Entity con có thể bị đánh dấu `backstage.io/orphan: 'true'`. Tùy phiên bản/cấu hình, orphan có thể được tự dọn hoặc giữ lại để quản trị viên xử lý; không nên suy ra rằng việc xóa một dòng `targets` luôn tương đương xóa ngay một entity.

Cần kiểm tra lại hành vi cụ thể của phiên bản Backstage sử dụng và cấu hình `catalog.orphanStrategy`. Xóa file từ Git, xóa đăng ký location, xóa entity từ provider và bỏ một tham chiếu là **các thao tác khác nhau**.

### 8.4 Nguồn ngoài không truy cập được

Nếu Git/IdP/CMDB tạm thời lỗi, provider có thể thất bại trong đồng bộ. Chính sách đúng không phải luôn là xóa hàng loạt entity vì một lần API timeout. Tích hợp nên phân biệt:

- **Không lấy được dữ liệu:** lỗi kết nối, credential, quota hoặc timeout.
- **Nguồn xác nhận entity đã bị xóa:** thay đổi có chủ đích có thể dẫn đến xóa.
- **Dữ liệu không hợp lệ:** parse/validation lỗi, cần thông báo để chủ sở hữu sửa.

Với provider tự viết, định nghĩa hành vi retry, backoff, lưu trạng thái đồng bộ thành công gần nhất và xử lý xóa có kiểm soát. Tránh để một lỗi danh sách rỗng giả tạo bị hiểu là yêu cầu xóa tất cả entity.

## 9. Ranh giới bảo mật và danh tính

Catalog biểu diễn nhiều thông tin hữu ích nhưng không thay thế các hệ thống kiểm soát truy cập. Cần xác định rõ ba câu hỏi:

1. **Ai đang đăng nhập?** Backstage auth/identity cùng IdP xác định identity theo cấu hình sign-in.
2. **Ai được đọc hoặc thao tác với chức năng Backstage?** Permission framework và policy tương ứng quyết định các hành động mà plugin/backend hỗ trợ kiểm tra.
3. **Ai được truy cập tài nguyên ngoài Backstage?** Git, CI/CD, Kubernetes, cloud và hệ thống quan sát phải kiểm tra phạm vi credential/token và quyền tại nguồn đích.

Ví dụ, một người có thể thấy owner `group:default/team-billing` trên trang Catalog nhưng chưa chắc là thành viên nhóm đó; và thành viên nhóm đó cũng không mặc nhiên có quyền deploy production.

Không đưa access token, mật khẩu, private key hay secret vào `catalog-info.yaml`, annotations hoặc nội dung TechDocs. Catalog và các API/plugins có thể được nhiều người và hệ thống đọc, tùy chính sách. Với endpoint lấy dữ liệu nhạy cảm, áp dụng authorization ở backend và nguồn đích; việc ẩn nút trên giao diện không bảo vệ API.

Nếu plugin hiển thị tình trạng CI hoặc Kubernetes, cân nhắc:

- Định danh người dùng/tác vụ và quyền đọc dữ liệu của từng hệ thống.
- Token được cấp quyền tối thiểu, vòng đời/luân chuyển và khả năng thu hồi.
- Lọc dữ liệu nhạy cảm trong response, log và thông báo lỗi.
- Ghi nhận actor và mục đích đối với các thao tác gây thay đổi hạ tầng.

## 10. Thiết kế hợp đồng dữ liệu giữa các lớp

Một tích hợp bền vững cần có **hợp đồng dữ liệu**: nguồn, khóa định danh, cấu trúc, độ trễ, quyền và hành vi lỗi.

| Thuộc tính hợp đồng | Câu hỏi cần chốt | Ví dụ `invoice-api` |
| --- | --- | --- |
| **Entity identity** | Mỗi bản ghi được định danh thế nào? | `component:default/invoice-api` |
| **Authority** | Ai có quyền sửa mỗi trường? | `spec.owner` sửa qua PR; Group lấy từ IdP |
| **Provenance** | Dữ liệu bắt nguồn từ đâu? | Location và URL metadata của repository |
| **Ingestion** | Ai nạp, chạy theo lịch hay sự kiện? | Location trong Git; provider IdP theo lịch |
| **Transformation** | Điều gì được validate/làm giàu? | Sinh quan hệ `ownedBy` từ `spec.owner` |
| **Freshness** | Độ trễ mong đợi, đo thế nào? | Đo khoảng từ merge PR đến lúc API đổi owner |
| **Conflict** | Nếu trùng ref hoặc dữ liệu mâu thuẫn? | Một provider cho Group; chuyển owner qua workflow |
| **Delete** | Xóa như thế nào và ai phê duyệt? | Rà soát vị trí đăng ký trước khi loại entity |
| **Security** | Ai được đọc/sửa/tích hợp? | Permission portal + quyền Git/IdP |
| **Observability** | Theo dõi lỗi đồng bộ ở đâu? | Provider logs/events, entity processing status, metrics |

Với nguồn dữ liệu ngoài, dùng **entity provider** khi cần chủ động đồng bộ tập entity theo lịch, webhook hoặc phân trang; dùng **processor** khi cần validate, biến đổi hoặc phát quan hệ trong vòng xử lý; dùng **plugin/backend API trực tiếp** khi cần dữ liệu runtime có độ mới cao.

### Checklist cho một tích hợp mới

- [ ] Có một chủ quản dữ liệu cho mỗi entity/trường quan trọng.
- [ ] Có ánh xạ định danh ổn định giữa hệ thống gốc và `kind:namespace/name`.
- [ ] Xác định xử lý entity trùng, source bị lỗi và giá trị không hợp lệ.
- [ ] Có cơ chế đo độ trễ đồng bộ và quan sát processing errors.
- [ ] Quy trình cập nhật đi vào nguồn có thẩm quyền; có review/audit khi cần.
- [ ] Các plugin kiểm tra quyền thực thi tại backend và hệ thống ngoài.
- [ ] Có quy trình đổi tên, chuyển owner và loại bỏ entity khi service ngừng hoạt động.

## 11. Tình huống đầu cuối: đổi owner của một service

**Bối cảnh:** nhóm Billing bàn giao `invoice-api` cho nhóm Finance. Catalog đang hiển thị `team-billing`; IdP đã tạo nhóm `team-finance`. Yêu cầu là chuyển owner và giữ lịch sử truy vết.

| Bước | Tác nhân và nguồn dữ liệu | Kết quả kỳ vọng |
| --- | --- | --- |
| 1 | Quản trị tổ chức xác nhận `team-finance` trong IdP | Nhóm tồn tại và có thành viên hợp lệ |
| 2 | Provider tổ chức đồng bộ `Group` vào Catalog | Entity `group:default/team-finance` truy vấn được |
| 3 | Chủ service tạo PR ở Git, đổi `spec.owner` | Có lịch sử review và lý do chuyển giao |
| 4 | PR được merge; location/provider phát hiện file mới | Raw `Component` thay đổi |
| 5 | Processor diễn giải owner, stitcher cập nhật final entity | `ownedBy` hướng tới `team-finance` |
| 6 | Người dùng mở trang service trên Backstage | Owner, liên kết team và contact đúng |
| 7 | Nhóm nền tảng rà soát permission tại Git/CI/CD | Quyền thực thi tại công cụ đích phản ánh chuyển giao |

Điểm cần chú ý ở bước 7: **đổi `spec.owner` không tự di chuyển quyền Git hay quyền Kubernetes**. Nếu workflow của tổ chức muốn làm điều đó, phải có các bước được phân quyền riêng, có đánh giá tác động và audit.

### Khi bước 5 chưa cập nhật

Hãy tìm lỗi theo đúng ranh giới:

1. **Ở Git:** PR đã merge chưa? File đúng nhánh, đúng path và còn cú pháp YAML hợp lệ không?
2. **Ở location/provider:** URL và integration có đọc được nội dung mới không? Có lỗi credential, rate limit hoặc timeout không?
3. **Ở processing:** có cảnh báo validate, relation, entity ref hoặc lỗi xử lý không?
4. **Ở stitching/API:** Catalog API đã trả owner mới chưa? Nếu API mới mà UI cũ, kiểm tra cache hoặc trạng thái giao diện.
5. **Ở nguồn tổ chức:** entity `team-finance` đã được provider nạp chưa? Ref `kind:namespace/name` có khớp không?

Phân tích theo từng khâu sẽ chỉ ra nơi cần sửa. Không nên sửa tay cơ sở dữ liệu Catalog để tạm che lỗi đồng bộ.

## 12. Bài thực hành kiến trúc

**Đề bài:** một doanh nghiệp có GitHub lưu `catalog-info.yaml`, IdP lưu nhóm, Jenkins chạy CI/CD, Kubernetes chạy ứng dụng và Prometheus lưu metric. Thiết kế trang `invoice-api` trong Backstage hiển thị owner, tài liệu, CI status, deployment hiện tại và error rate.

**Yêu cầu:**

1. Lập bảng với mỗi trường: nguồn có thẩm quyền, vị trí hiển thị, cách đọc, cách sửa, độ mới cần thiết.
2. Vẽ sơ đồ cho hai luồng: **đồng bộ metadata vào Catalog** và **plugin đọc trạng thái vận hành**.
3. Viết mẫu `catalog-info.yaml` cho `invoice-api` chứa `spec.owner`, `spec.lifecycle`, `spec.system`, TechDocs reference và source location. Không đưa thông tin bí mật vào file.
4. Mô tả workflow chuyển owner sang nhóm mới khi IdP và Git cập nhật ở thời điểm khác nhau.
5. Đưa ra ít nhất ba tín hiệu giám sát đồng bộ: lỗi provider, thời gian chờ xử lý, entity/owner bị thiếu và thời gian cập nhật Catalog.

**Tiêu chí đánh giá:** mỗi trường có đúng một nguồn chịu trách nhiệm; dữ liệu thay đổi nhanh được lấy từ hệ thống thích hợp; đường ghi có kiểm soát; người dùng nhận được trạng thái rõ ràng khi nguồn ngoài lỗi; phần chuyển owner không mặc định cấp thêm quyền thực thi.

## 13. Câu hỏi tự kiểm tra

1. Vì sao Catalog API không nên được coi là nơi sửa trực tiếp metadata đã lấy từ Git?
2. `Entity provider` và `processor` khác nhau ở ranh giới trách nhiệm nào?
3. Khái niệm `provider ownership` khác gì với `spec.owner`?
4. Vì sao cần kiểm tra Group tồn tại khi `spec.owner` đã chứa một ref hợp lệ?
5. Khi pipeline đang chạy, plugin nên truy vấn Catalog hay CI/CD, và vì sao?
6. Điều gì có thể xảy ra nếu một provider hiểu lỗi API là danh sách entity rỗng?
7. Tại sao thay đổi owner trong Catalog không tự cấp quyền deploy?

**Gợi ý:** Catalog là lớp mô hình đọc; providers đưa raw entities từ nguồn có thẩm quyền; processors kiểm tra/làm giàu; owner của provider liên quan đến ingest còn owner của service là trách nhiệm; ref có thể trỏ tới entity chưa tồn tại; trạng thái động thuộc CI/CD; xóa nhầm có thể gây mất entity; authorization phải được thực thi ở backend và hệ thống đích.

## Tài liệu tham khảo

- [Backstage – Creating the Catalog Graph](https://backstage.io/docs/features/software-catalog/creating-the-catalog-graph/) — phạm vi mô hình Catalog và ranh giới với thế giới bên ngoài.
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/) — ingestion, processing, stitching, lỗi, orphan và xóa entity.
- [Backstage – External integrations](https://backstage.io/docs/features/software-catalog/external-integrations/) — lựa chọn entity provider, processor và incremental provider.
- [Backstage – Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/) — entity, metadata, `spec` và các trường sở hữu.
- [Backstage – Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/) — provenance, source location, TechDocs và orphan.
- [Backstage – Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/) — cách đọc final entities.
- [Backstage – Catalog FAQ](https://backstage.io/docs/features/software-catalog/faq/) — dữ liệu tổ chức, tính nhất quán cuối cùng và các lưu ý về processor.

Các ví dụ trong bài là kiến trúc minh họa. Hành vi thực tế của provider, việc xử lý orphan, xác thực/permission và plugin có thể khác theo phiên bản Backstage và cấu hình triển khai; cần đối chiếu tài liệu tương ứng trước khi vận hành.
