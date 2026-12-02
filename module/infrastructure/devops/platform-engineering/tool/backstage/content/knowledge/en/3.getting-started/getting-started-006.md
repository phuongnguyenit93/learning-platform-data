# Thử catalog, template và TechDocs mẫu

> **Chương: Khởi tạo** — Bài thực hành dành cho `DEVOPS_BACKSTAGE`, module xây dựng cổng thông tin lập trình viên bằng Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates, TechDocs, phát triển plugin, tích hợp DevOps và quản lý danh tính. Mục tiêu là trải nghiệm ba chức năng nền tảng trước khi mở rộng thành portal tự phục vụ trong môi trường an toàn.

## 1. Mục tiêu và đầu ra

Sau bài này, bạn có thể:

1. Tìm một Component trong **Software Catalog**; giải thích ý nghĩa tên, kind, type, lifecycle, tags và owner.
2. Đăng ký entity mẫu, phân giải quan hệ sở hữu đến Group và nhận biết lỗi khi nguồn catalog chưa được xử lý.
3. Chạy một **Software Template** đơn giản qua trang Create; theo dõi form, task, từng step và task log.
4. Xem **TechDocs** gắn với Component; biết vai trò của annotation `backstage.io/techdocs-ref`, `mkdocs.yml` và thư mục `docs/`.
5. Phân biệt việc nạp metadata vào Catalog, thực thi Scaffolder task và dựng/phát hành tài liệu TechDocs.
6. Chẩn đoán các lỗi đăng ký entity, template, authentication, generator và publisher mà không làm lộ thông tin nhạy cảm.

Có hai cách trải nghiệm: **đường nhanh** dùng dữ liệu mẫu đã có trong portal và **đường chủ động** tạo các file ví dụ ngay trong project Backstage dùng để học. Các URL và đường dẫn bên dưới là minh họa; cần đối chiếu với phiên bản và cách triển khai thực tế.

## 2. Nhận diện ba tính năng

| Tính năng | Đầu vào chính | Hành động ở portal | Đầu ra cần thấy |
|---|---|---|---|
| Software Catalog | Entity YAML, catalog locations hoặc entity providers | Mở Catalog, tìm Component, xem owner | Entity page, metadata, relations |
| Software Templates | Entity `kind: Template`, form schema, các actions của Scaffolder | Mở Create, điền form, chạy template | Task ID, log các step, trạng thái task |
| TechDocs | Annotation của entity, `mkdocs.yml`, `docs/*.md`, builder/publisher | Mở Docs hoặc tab Docs của entity | Trang tài liệu và mục lục |

```mermaid
flowchart TD
    U["Lập trình viên"] --> FE["Backstage frontend"]
    FE --> C["Catalog"]
    FE --> S["Create / Scaffolder"]
    FE --> D["TechDocs"]
    Y["Component, Group YAML"] --> C
    T["Template YAML"] --> C
    C -->|"Template entity"| S
    C -->|"Component có annotation"| D
    S --> TASK["Scaffolder task<br/>steps + logs"]
    MD["mkdocs.yml + docs/"] --> BUILD["Generator / Publisher"]
    BUILD --> D
```

Một số hiểu lầm cần tránh:

- Đăng ký `kind: Component` mô tả phần mềm với Catalog; bước này **không tự tạo repository hoặc deploy service**.
- Đăng ký `kind: Template` làm template xuất hiện trong Create; chỉ khi người dùng chạy nó thì Scaffolder mới tạo task.
- Thêm `backstage.io/techdocs-ref` giúp tìm nguồn tài liệu; trang Docs vẫn cần được xây dựng và xuất bản theo cấu hình.
- `spec.owner` là metadata về trách nhiệm. Nó không thay thế quy tắc cấp quyền cho người dùng khi tạo repository hay chạy deployment.

## 3. Chuẩn bị môi trường

### 3.1 Bắt đầu từ một portal đang chạy

Dùng một ứng dụng Backstage ở môi trường phát triển hoặc sandbox mà bạn được phép thao tác. Mở URL frontend và đăng nhập bằng cơ chế auth của môi trường. Nếu Backstage đã được cấp sẵn, bỏ qua bước tạo project.

Cách khởi tạo ứng dụng phổ biến khi cần project mới:

```bash
npx @backstage/create-app@latest
# Chọn tên ứng dụng theo lời nhắc.
cd <ten-ung-dung>
yarn dev
```

Bạn cần Node.js, Yarn và các thành phần phụ thuộc phù hợp với phiên bản Backstage đang cài. Một Backstage dev setup thường phục vụ frontend tại `http://localhost:3000` và backend tại `http://localhost:7007`, nhưng phải xác nhận địa chỉ thực tế trong cấu hình và log khi khởi động. TechDocs có thể cần Docker hoặc MkDocs được cài trên máy backend.

Kiểm tra giao diện có các mục **Catalog**, **Create** và **Docs**, hoặc route tương đương do nhóm tùy biến. Nếu thiếu một mục, cần kiểm tra plugin frontend/backend của tính năng tương ứng, không mặc định kết luận file YAML sai.

### 3.2 Phân biệt entity reference

Entity thường được tham chiếu theo dạng:

```text
<kind>:<namespace>/<name>
```

Ví dụ trong bài:

```text
component:default/demo-payment
group:default/platform-team
template:default/lab-hello-service
```

`default` là namespace thường dùng khi không ghi tường minh. Kind và namespace là một phần của danh tính entity. Tên `metadata.name` nên ổn định và không trùng với entity khác cùng kind/namespace.

### 3.3 Quan sát dữ liệu có sẵn trước

Nếu portal đã có dữ liệu demo:

1. Mở **Catalog**, lọc **Component**, chọn một service. Ghi lại Name, Type, Lifecycle, Owner và Tags.
2. Bấm owner và kiểm tra entity Group/User tương ứng có tồn tại.
3. Mở **Create**, chọn một template dành cho thử nghiệm; xem các trường trong form trước khi chạy. Không chạy template có thể tạo hạ tầng thật nếu chưa biết phạm vi tác động.
4. Khi chạy template demo, quan sát task ID, danh sách step, log và trạng thái thành công/thất bại. Gửi task thành công chưa đồng nghĩa các step đã chạy xong.
5. Mở **Docs**, chọn tài liệu mẫu. Nếu Component vừa xem có tab Docs, thử mở và đối chiếu nội dung với nguồn tài liệu.

Nếu một trong ba tính năng chưa có dữ liệu, làm bộ mẫu ở các mục tiếp theo.

## 4. Tạo một bộ dữ liệu mẫu có thể tái lập

Trong monorepo Backstage dùng để học, tạo thư mục `examples/backstage-lab/` ở gốc ứng dụng:

```text
backstage-app/
├── app-config.yaml
├── packages/
│   ├── app/
│   └── backend/
└── examples/
    └── backstage-lab/
        ├── group.yaml
        ├── catalog-info.yaml
        ├── mkdocs.yml
        ├── docs/
        │   ├── index.md
        │   └── runbook.md
        └── template/
            └── template.yaml
```

Các tên file dùng trong toàn bài là một bộ thống nhất. Entity Component và Group dùng chung owner; Component liên kết tới TechDocs; Template đơn giản chỉ ghi log tham số, đủ để quan sát quy trình Scaffolder mà không yêu cầu token GitHub hay CI.

### 4.1 Nhóm sở hữu: `group.yaml`

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-team
  description: Nhóm nền tảng phụ trách portal thử nghiệm
spec:
  type: team
  profile:
    displayName: Platform Team
  children: []
```

Entity này có tham chiếu `group:default/platform-team`. `spec.type` mô tả loại nhóm; `children: []` cho biết không khai báo nhóm con. Nó không tự đồng bộ membership với một nhà cung cấp danh tính. Trên portal thực tế, nếu Group đã được đồng bộ từ IdP, nên dùng entity hiện có và tránh trùng danh tính.

### 4.2 Service trong Catalog: `catalog-info.yaml`

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: demo-payment
  title: Demo Payment Service
  description: Service mô phỏng phục vụ bài thử Backstage
  tags:
    - demo
    - backstage
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: group:default/platform-team
```

Ý nghĩa:

| Field | Nội dung | Kiểm tra trên giao diện |
|---|---|---|
| `kind: Component` | Entity mô tả thành phần phần mềm | Bộ lọc Component |
| `metadata.name` | Định danh kỹ thuật `demo-payment` | Entity URL và metadata |
| `metadata.title` | Tiêu đề dễ đọc | Demo Payment Service |
| `metadata.tags` | Nhãn dùng tìm/lọc | `demo`, `backstage` |
| `spec.type` | Loại thành phần | `service` |
| `spec.lifecycle` | Vòng đời | `experimental` |
| `spec.owner` | Nhóm chịu trách nhiệm | `group:default/platform-team` |
| `backstage.io/techdocs-ref` | Thư mục nguồn tài liệu | Tab/link Docs khi TechDocs sẵn sàng |

Annotation `dir:.` chỉ thư mục chứa dữ liệu nguồn tài liệu, được diễn giải tương đối so với vị trí của entity descriptor. Vì vậy `mkdocs.yml` và thư mục `docs/` trong bài nằm cạnh `catalog-info.yaml`. Khi đăng ký nguồn theo cách khác, phải bảo đảm bộ xử lý TechDocs thực sự đọc được vị trí đó.

**Thử đọc owner:** trang Component có thể hiển thị chữ `platform-team` ngay cả khi Group chưa được nạp. Hãy bấm liên kết owner để kiểm tra có trang Group tương ứng; nếu không, cần đăng ký `group.yaml` hoặc sửa tham chiếu.

### 4.3 Template Scaffolder: `template/template.yaml`

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: lab-hello-service
  title: Lab - Thu tham so dich vu
  description: Template demo ghi log, khong tao tai nguyen ngoai
  tags:
    - demo
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Thông tin dịch vụ
      required:
        - name
      properties:
        name:
          title: Tên dịch vụ
          type: string
          description: Dùng chữ thường, số và dấu gạch ngang
          pattern: '^[a-z0-9][a-z0-9-]*$'
        description:
          title: Mô tả
          type: string
          default: Dịch vụ thử nghiệm Backstage
  steps:
    - id: summary
      name: Ghi log thông tin đã nhập
      action: debug:log
      input:
        message: 'Đã nhận yêu cầu tạo dịch vụ ${{ parameters.name }}'
```

Cách đọc template:

- `kind: Template` biến YAML thành một entity cho Catalog và một lựa chọn trong Create.
- `parameters` mô tả form; `required` và `pattern` hạn chế đầu vào không hợp lệ.
- `${{ parameters.name }}` thay bằng giá trị đã nhập khi action chạy.
- `steps` là chuỗi công việc. `debug:log` ghi thông tin vào task log, không tạo repository, CI job hay entity mới.
- Action phải có trên Scaffolder backend. Với backend đã tùy biến, kiểm tra danh sách action thực tế nếu gặp lỗi `Unknown action ID`.

Ví dụ không cần cấu hình provider Git vì không dùng `publish:github` hoặc action ghi ra hệ thống bên ngoài. Khi học xong, có thể thay action demo bằng chuỗi `fetch:template`, publish Git và `catalog:register` tùy quyền của môi trường.

### 4.4 Nguồn TechDocs: `mkdocs.yml` và Markdown

Tệp `examples/backstage-lab/mkdocs.yml`:

```yaml
site_name: Demo Payment Service
nav:
  - Tổng quan: index.md
  - Runbook: runbook.md
plugins:
  - techdocs-core
```

Tệp `examples/backstage-lab/docs/index.md`:

```markdown
# Demo Payment Service

Đây là tài liệu mẫu của module DEVOPS_BACKSTAGE.

## Mục tiêu

- Tìm service trong Software Catalog.
- Xác nhận owner là Platform Team.
- Truy cập runbook từ trang entity.

[Đọc runbook](runbook.md)
```

Tệp `examples/backstage-lab/docs/runbook.md`:

```markdown
# Runbook

## Kiểm tra nhanh

1. Mở Catalog và tìm Demo Payment Service.
2. Xác nhận owner là platform-team.
3. Mở tab Docs và đọc tài liệu này.

## Khi tài liệu không mở được

- Kiểm tra annotation backstage.io/techdocs-ref.
- Kiểm tra mkdocs.yml và thư mục docs/.
- Kiểm tra log generator và publisher.
```

`mkdocs.yml` xác định tên site, cấu trúc navigation và plugin dựng TechDocs. Markdown trong `docs/` là dữ liệu nguồn; nó cần được generator xử lý và publisher cung cấp để frontend đọc được.

## 5. Đăng ký Group, Component và Template vào Catalog

### 5.1 Cách trực tiếp: khai báo catalog locations

Trong cấu hình đang được **Backstage backend** nạp, thường là `app-config.yaml` hoặc file cấu hình dev đang sử dụng, bổ sung các mục sau vào danh sách `catalog.locations` hiện có:

```yaml
catalog:
  locations:
    - type: file
      target: ../../examples/backstage-lab/group.yaml
      rules:
        - allow: [Group]
    - type: file
      target: ../../examples/backstage-lab/catalog-info.yaml
      rules:
        - allow: [Component]
    - type: file
      target: ../../examples/backstage-lab/template/template.yaml
      rules:
        - allow: [Template]
```

Đây là ví dụ cho monorepo thông dụng với backend làm việc từ `packages/backend`, nên cần kiểm tra cách backend diễn giải đường dẫn `../../examples/...`. Nếu backend chạy trong container/pod không có các file tương ứng, `type: file` sẽ không hoạt động cho dù file tồn tại trên laptop.

**Cách áp dụng:** gộp các location mới vào cùng `catalog.locations` hiện có; không nhân đôi khóa `catalog`/`locations` hoặc xóa location của project. Backend có thể cần khởi động lại để nhận cấu hình mới. Sau khi nhận cấu hình, Catalog xử lý entity bất đồng bộ nên giao diện có thể cập nhật sau một khoảng ngắn.

`rules` giới hạn những kind được chấp nhận từ location. Phần Group được nạp riêng để liên kết `owner` của Component và Template có thể phân giải. Không đăng ký trùng location nếu cùng dữ liệu đã có từ một provider khác.

### 5.2 Cách qua Git URL: đăng ký từ giao diện

Nếu môi trường có Git integration và cho phép đăng ký qua giao diện, có thể commit bộ file vào repo sandbox rồi dùng **Catalog → Register Existing Component** (hoặc mục tương đương) để đăng ký URL của YAML nguồn.

1. Đảm bảo backend có quyền đọc repository và có thể nhận nội dung raw của `catalog-info.yaml`.
2. Đăng ký URL YAML, xem màn hình preview/validation trước khi xác nhận.
3. Đăng ký `group.yaml` và `template/template.yaml` theo quy trình quản trị tương ứng nếu policy cho phép.
4. Kiểm tra entity xuất hiện ở Catalog và template xuất hiện ở Create.
5. Giữ `mkdocs.yml` và `docs/` cùng cây nguồn tham chiếu bởi annotation để TechDocs có thể đọc được.

Một số portal giới hạn quyền register hoặc chỉ nhận entity từ provider/PR đã được duyệt. Trong trường hợp đó, dùng quy trình đăng ký đã được triển khai; không tự ý thêm quyền chỉ để thử.

### 5.3 Kiểm tra Catalog

Mở Catalog, lọc **Component**, tìm `demo-payment`. Một ứng dụng có thể dùng route tương tự:

```text
/catalog/default/component/demo-payment
```

Kết quả dự kiến: `Demo Payment Service`, Type `service`, Lifecycle `experimental`, hai tags và Owner `platform-team`. Bấm owner để xác nhận entity Group thực sự tồn tại. Kiểm tra annotation `backstage.io/techdocs-ref` bằng metadata hoặc Catalog API khi cần.

Một API route tham khảo của Catalog:

```http
GET /api/catalog/entities/by-name/component/default/demo-payment
```

Endpoint thực tế có thể nằm ở host backend riêng và yêu cầu credentials hợp lệ. Đừng hardcode host từ ví dụ dev vào ứng dụng production.

## 6. Chạy Software Template mẫu

1. Mở **Create** và tìm template `Lab - Thu tham so dich vu` hoặc `lab-hello-service`.
2. Kiểm tra form hiển thị `Tên dịch vụ` và `Mô tả`; tên là trường bắt buộc.
3. Nhập `Demo Payment` để thấy kiểm tra mẫu ký tự; sau đó sửa thành `demo-reporting`.
4. Bấm **Create** hoặc **Run** theo giao diện. Ghi lại Task ID khi Scaffolder nhận request.
5. Mở log, tìm step `summary`. Kết quả mong đợi là dòng tương đương `Đã nhận yêu cầu tạo dịch vụ demo-reporting`.
6. Xác nhận trạng thái cuối của task là thành công. Nếu thất bại, mở lỗi của step thay vì chỉ nhìn thông báo chung.

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Lập trình viên
    participant UI as Create UI
    participant S as Scaffolder backend
    participant W as Task worker
    Dev->>UI: Nhập name=demo-reporting
    UI->>S: Submit Template + parameters
    S-->>UI: taskId
    S->>W: Chạy task
    W->>W: debug:log
    W-->>S: Log + kết quả
    UI->>S: Theo dõi trạng thái
    S-->>UI: succeeded / failed
    UI-->>Dev: Trang task + log
```

**Điều cần rút ra:** việc nhìn thấy template trong Create chứng minh entity Template đã được Catalog nhận. Việc task chạy thành công chứng minh Scaffolder có thể tiếp nhận request và chạy action. Bộ mẫu này **không hề tạo repository hay Component mới**, vì `debug:log` chỉ ghi log.

Một template tự phục vụ thực tế có thể thêm chuỗi action:

```text
fetch:template (dựng skeleton có catalog-info.yaml + docs/)
    -> publish:github hoặc action nhà cung cấp Git tương ứng
    -> catalog:register
    -> output links tới repository / entity
```

Các bước publish phụ thuộc Git integration, permission và secret server side. Đừng thêm token vào template YAML hoặc tham số form hiển thị công khai.

## 7. Mở TechDocs gắn với Component

### 7.1 Xác nhận backend có thể dựng và phát hành tài liệu

TechDocs frontend và backend phải được cài/đăng ký, và hệ thống phải có generator/publisher phù hợp. Một cấu hình dev phổ biến, **chỉ dùng nếu môi trường hỗ trợ Docker**, là:

```yaml
techdocs:
  builder: local
  generator:
    runIn: docker
  publisher:
    type: local
```

- `builder: local`: cho phép backend dựng tài liệu trong môi trường thử nghiệm.
- `generator.runIn: docker`: cần Docker chạy được từ nơi backend đang chạy.
- `publisher.type: local`: dùng storage local, phù hợp dev một instance; môi trường production nhiều replica thường cần object storage và CI build.
- Nếu chọn `runIn: local` thay cho Docker, máy backend cần bộ MkDocs/`mkdocs-techdocs-core` tương thích.

Hãy gộp vào cấu hình `techdocs` hiện có, giữ mô hình build/publish của portal nếu nhóm đang dùng CI và storage dùng chung. Một đoạn YAML không tự cài plugin frontend/backend.

### 7.2 Đọc trang mẫu và runbook

1. Mở Catalog → `Demo Payment Service`.
2. Chọn tab **Docs**, nếu ứng dụng đã thêm content route. Hoặc mở danh sách **Docs** và tìm entity này.
3. Trang đầu nên có tiêu đề `Demo Payment Service`, nội dung và liên kết `Đọc runbook`.
4. Mở **Runbook**, kiểm tra các bước tương ứng với service vừa xem.
5. Nếu không thấy Docs, kiểm tra annotation và frontend TechDocs plugin; nếu thấy nhưng nội dung lỗi, kiểm tra nguồn, generator và publisher.

Một route TechDocs frontend thường gặp:

```text
/docs/default/component/demo-payment
```

Đây là route minh họa; portal có thể tùy biến. Việc Component hiện trong Catalog **không bảo đảm** tài liệu đã được dựng và publish.

### 7.3 Nguồn và output là hai lớp khác nhau

```mermaid
flowchart LR
  A["catalog-info.yaml<br/>techdocs-ref: dir:."] --> B["mkdocs.yml<br/>docs/*.md"]
  B --> C["MkDocs / TechDocs generator"]
  C --> D["Publisher / Storage"]
  D --> E["TechDocs backend"]
  E --> F["Trang Docs trên browser"]
```

Nếu sửa `docs/index.md` mà portal vẫn hiện nội dung cũ, hãy kiểm tra quá trình build/publish, thời điểm refresh, storage/cache và entity đang được mở. Catalog processing và TechDocs publishing là hai chu kỳ riêng.

## 8. Thực hành cập nhật và quan sát

Để chứng minh bạn hiểu nguồn dữ liệu của từng chức năng, làm hai thử nghiệm nhỏ:

**Thử nghiệm A — Catalog:** sửa `metadata.description` của `demo-payment` từ “Service mô phỏng...” thành “Service mô phỏng đã cập nhật”. Chờ Catalog ingest lại hoặc chạy cơ chế refresh được môi trường hỗ trợ; tải lại entity. Kiểm tra description mới. Đừng đổi `metadata.name` vì đó là danh tính entity.

**Thử nghiệm B — TechDocs:** thêm vào `docs/index.md` một đoạn “Đây là phiên bản cập nhật lần 2”. Nếu backend dùng local builder, xác minh generator đã dựng lại; nếu dùng CI publisher, cho pipeline publish chạy theo quy trình nhóm. Mở lại trang Docs và kiểm tra nội dung.

Khi catalog đã cập nhật nhưng Docs chưa đổi, đừng cho rằng một trong hai bị lỗi: chúng có thể dùng lịch làm mới và bộ lưu trữ khác nhau.

## 9. Lỗi thường gặp và trình tự khắc phục

| Triệu chứng | Kiểm tra trước tiên | Hướng xử lý |
|---|---|---|
| Không thấy `demo-payment` | Catalog location, đường dẫn nguồn, backend log | Sửa target từ nơi backend chạy và xem lỗi ingestion |
| Owner không mở được | Group chưa được nạp hoặc ref sai | Đăng ký `group.yaml`, đối chiếu `group:default/platform-team` |
| Entity xung đột | Hai nguồn cung cấp cùng kind/namespace/name | Chọn một nguồn có thẩm quyền, bỏ đăng ký trùng |
| Không thấy template ở Create | Template chưa nạp, rules chặn hoặc frontend Scaffolder thiếu | Kiểm tra Template trong Catalog, plugin và route |
| Form không cho submit | `required` hoặc `pattern` không đạt | Dùng `demo-reporting` |
| Task lỗi `Unknown action` | Backend chưa có `debug:log` | Kiểm tra action registry của Scaffolder |
| Task đã submit nhưng chưa xong | Worker còn chạy hoặc step lỗi | Mở task log/trạng thái, không suy luận từ Task ID |
| Không thấy tab Docs | Thiếu annotation hoặc frontend TechDocs content | Kiểm tra entity metadata và plugin frontend |
| Docs 404 | Nguồn sai, chưa build/publish hoặc storage thiếu | Kiểm tra `dir:.`, `mkdocs.yml`, log generator/publisher |
| Generator lỗi | Docker/MkDocs/techdocs-core chưa sẵn sàng | Kiểm tra môi trường generator và version |
| Docs chưa cập nhật | CI publish chưa chạy, output cũ hoặc cache | Kiểm tra pipeline và publisher |
| HTTP 401/403 | Không có credentials hoặc thiếu quyền | Kiểm tra auth và permission policy |
| HTTP 502 / timeout | Backend không truy cập được Git/storage/downstream | Kiểm tra mạng, DNS, TLS và log backend |

Trình tự debug khuyến nghị:

1. Trong **Browser DevTools → Network**, xác định request hỏng, URL, method, status và response không nhạy cảm.
2. Trên **backend**, kiểm tra plugin Catalog, Scaffolder hoặc TechDocs đang chạy và route được đăng ký.
3. Theo chức năng: Catalog → location/entity processing; Template → task/step/action; Docs → nguồn Markdown → generator → publisher/storage.
4. Với môi trường container, kiểm tra file và mạng từ **bên trong môi trường backend**. File có trên laptop chưa chắc tồn tại trong container.
5. Kiểm tra xác thực và phân quyền ở backend. Tránh đăng Authorization header, token, cookies hoặc secret lên log hỗ trợ.

## 10. Nối ba tính năng thành workflow tự phục vụ

Bộ mẫu đầu tiên cho phép đọc Component, chạy task demo và đọc TechDocs. Bước phát triển tiếp theo của **DEVOPS_BACKSTAGE** là tạo service có thật bằng Software Template:

```mermaid
flowchart TD
  U["Lập trình viên"] --> T["Chọn Software Template"]
  T --> P["Nhập tham số + owner"]
  P --> S["Scaffolder task"]
  S --> F["Sinh skeleton repository<br/>catalog-info.yaml + mkdocs.yml + docs/"]
  F --> G["Publish qua Git integration"]
  G --> R["Catalog register / ingest"]
  R --> C["Component + owner xuất hiện"]
  G --> CI["CI build và publish TechDocs"]
  CI --> D["Trang Docs trong entity"]
```

Những vấn đề cần thiết kế khi đưa vào production:

- **Danh tính và quyền:** người dùng nào được tạo service, chỉ định owner, chạy action Git và deploy?
- **Quyền tối thiểu:** token publishing Git được cấp ở backend hoặc secret store, không đặt vào frontend bundle hoặc log task.
- **Chống tạo trùng:** hai lần submit cùng tên cần quy tắc idempotency, kiểm tra tên repository và thông báo lỗi rõ.
- **Lỗi giữa chừng:** nếu repo đã tạo nhưng `catalog:register` thất bại, cần biết tài nguyên đã tồn tại và thiết kế cơ chế retry/cleanup.
- **Độ mới dữ liệu:** task tạo repo thành công không có nghĩa Catalog và TechDocs đã cập nhật; chúng có ingestion/publishing riêng.
- **Quan sát:** giữ task ID, mã lỗi, correlation ID, log từng action và trạng thái pipeline để tìm lỗi xuyên suốt.

## 11. Checklist hoàn thành

- [ ] Truy cập được portal và xác định vị trí Catalog, Create, Docs (hoặc route tương đương).
- [ ] `component:default/demo-payment` có đầy đủ tên, loại, lifecycle và tags.
- [ ] Owner `group:default/platform-team` có entity Group và được liên kết đúng.
- [ ] `template:default/lab-hello-service` xuất hiện trong Create.
- [ ] Form từ chối tên không hợp lệ, chấp nhận `demo-reporting`.
- [ ] Scaffolder tạo task, chạy step `summary` và có log mong đợi.
- [ ] TechDocs hiển thị `docs/index.md` và điều hướng tới `runbook.md`.
- [ ] Giải thích được vì sao Catalog đã nhận metadata nhưng Docs vẫn có thể chưa publish.
- [ ] Phân biệt demo ghi log với template thực sự sinh source, publish Git và register entity.
- [ ] Không xuất hiện secret/token trong YAML ví dụ, frontend hay log/ảnh chụp kiểm chứng.

**Tiêu chí đạt:** bạn có bằng chứng từ UI hoặc log cho cả ba chức năng và giải thích được dữ liệu nguồn, xử lý backend và đầu ra tương ứng. Nếu thiếu plugin hoặc môi trường dựng TechDocs, ghi lại chính xác điểm thiếu thay vì đánh dấu thành công.

## 12. Câu hỏi tự kiểm tra

1. `metadata.name` và `metadata.title` khác nhau thế nào trên trang Catalog?
2. Vì sao `spec.owner` hiển thị chữ platform-team chưa đủ chứng minh Group đã tồn tại?
3. Khi template xuất hiện ở Create nhưng task chạy lỗi, bạn kiểm tra phần nào trước?
4. `debug:log` có tạo repository `demo-reporting` không? Bước nào cần thêm để có repository?
5. Vì sao file `docs/index.md` đã tồn tại nhưng trang Docs vẫn có thể trả 404?
6. Thay đổi `catalog-info.yaml` và thay đổi `docs/index.md` đi qua những pipeline cập nhật nào?
7. Bạn sẽ giải quyết thế nào khi người dùng tạo service thành công nhưng đăng ký Catalog thất bại?

## 13. Tài liệu tham khảo

- [Backstage — Getting Started](https://backstage.io/docs/getting-started/)
- [Software Catalog — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Software Catalog — Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Software Templates — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Software Templates — Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [TechDocs — Getting Started](https://backstage.io/docs/features/techdocs/getting-started/)
- [TechDocs — CI/CD Setup](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)

> **Lưu ý phiên bản:** Backstage có nhiều phiên bản backend/frontend và cách tổ chức plugin khác nhau; hãy đối chiếu phiên bản đang chạy, đặc biệt ở bước đăng ký Catalog location, danh sách Scaffolder actions và cấu hình TechDocs. Ví dụ được thiết kế cho thực hành sandbox và chưa bao gồm quy trình publish lên production.
