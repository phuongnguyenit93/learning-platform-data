# Đưa cấu hình vào Git với biến môi trường và ánh xạ UID phù hợp

## 1. Tình huống: từ dashboard dev đến production

Đội SRE tạo dashboard **Checkout Service Overview** trong Grafana dev. Dashboard có request rate, tỷ lệ HTTP 5xx và p95 latency từ Prometheus, logs từ Loki, đường dẫn trace sang Tempo. Nhóm export JSON, commit vào Git rồi deploy staging/prod. Một số panel báo **Data source not found**, một số khác vẫn truy vấn Prometheus dev. Khi dashboard được import lần nữa với UID mới, link `/d/checkout-health` trong runbook mất tác dụng.

Vấn đề không chỉ là lưu JSON vào Git. Cần quản lý hợp đồng giữa **dashboard definition, datasource identity, môi trường runtime, quyền truy cập và phương thức triển khai**. Một artifact portable phải trả lời: biến nào khác theo môi trường, UID nào giữ cố định, resource nào được tạo trước, ai có thể cập nhật nó và làm sao kiểm chứng kết quả thực tế.

Bài thuộc chương **Dashboard bằng mã** trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt dashboard JSON, provisioning YAML, OS environment variables, CI variables và Grafana dashboard variables.
2. Xác định nội dung nên commit vào Git và nội dung không được commit.
3. Chọn file provisioning, Git Sync, Terraform/API hoặc Foundation SDK phù hợp.
4. Hiểu các loại UID/ID của dashboard, data source, folder, panel và library panel.
5. Chọn UID logic cố định hoặc manifest ánh xạ UID riêng theo môi trường.
6. Provision Prometheus, Loki, Tempo có cùng UID logic nhưng URL/credentials khác nhau.
7. Tránh nhầm rằng Grafana tự nội suy OS environment variables trong dashboard definition JSON.
8. Xây CI kiểm tra schema, refs, secrets, links và môi trường đích.
9. Kiểm chứng cross-signal Loki ↔ Tempo và Tempo → Prometheus sau triển khai.
10. Phát hiện drift, quản lý thay đổi/rollback mà vẫn giữ URL dashboard ổn định.

> **Nguyên tắc:** Git là source of truth cho định nghĩa đã được quản trị, nhưng một lần deploy chỉ hoàn thành khi **Grafana đích đã đọc đúng UID, truy vấn đúng data source, hiển thị đúng dữ liệu và thực thi đúng quyền**.

## 2. Ba lớp biến rất dễ bị nhầm

| Loại | Ví dụ | Ai nội suy? | Phạm vi |
| --- | --- | --- | --- |
| OS environment variable | `$PROMETHEUS_URL` | Grafana provisioning engine | Giá trị trong provisioning YAML |
| Dashboard variable | `${service:regex}` | Grafana query templating | Query, panels, data links |
| Built-in Grafana variable | `$__rate_interval` | Grafana/Prometheus plugin | PromQL rate window |
| Build-time placeholder | `@@DS_PROM_UID@@` | CI renderer do team tự viết | Template nguồn |
| Secret reference | `$PROM_PASSWORD` | Grafana provisioning/runtime | `secureJsonData` |
| Data source variable | `${datasource}` | Grafana dashboard runtime | Chọn nguồn query theo dashboard |

Ví dụ PromQL cần giữ nguyên trong dashboard JSON:

```promql
sum(
  rate(http_requests_total{
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

**Không dùng một bước thay thế tất cả chuỗi có ký hiệu `$`** trên dashboard JSON. Nếu pipeline thay `${service:regex}` hay `$__rate_interval`, người học sẽ làm hỏng query dù JSON vẫn parse được.

### 2.1. Quy tắc quan trọng của Grafana provisioning

Theo tài liệu Grafana hiện hành, **environment variables được tra cứu trong giá trị của provisioning configuration files** (chẳng hạn `url: $PROMETHEUS_URL`). **Chúng không tự được thay trong dashboard definition files**. Đây là điểm trọng tâm của bài.

### 2.2. Build-time khác runtime

`@@DS_PROM_UID@@` là placeholder tùy chọn do team tự thiết kế để CI build ra JSON đích. `${service}` là biến người dùng chọn khi mở dashboard và được Grafana nội suy lúc query. Hai tầng này không nên dùng cùng cú pháp nếu muốn tránh nhầm lẫn.

## 3. Tư duy Dashboard as Code

Đưa dashboard vào Git là một quy trình đầy đủ:

1. Xây dashboard từ truy vấn đã kiểm chứng trong Explore.
2. Export đúng schema của Grafana đang dùng.
3. Chuẩn hóa UID, bỏ các trường DB-local không nên mang qua môi trường.
4. Xác định datasource contract và env mapping.
5. Commit, mở pull request và review thay đổi ngữ nghĩa.
6. Chạy static validation: JSON/schema, refs, variables, secrets.
7. Deploy staging và smoke test bằng Viewer.
8. Promote artifact đã duyệt vào production.
9. Readback định nghĩa trong Grafana prod, kiểm tra query và data links.
10. Theo dõi drift và có khả năng rollback.

```mermaid
flowchart LR
  A["Explore / Dashboard UI / SDK"] --> B["Export JSON / Resource"]
  B --> C["Git PR + Review"]
  C --> D["Validate + Map UIDs"]
  D --> E{"Chọn manager"}
  E --> F["File provisioning"]
  E --> G["Git Sync"]
  E --> H["Terraform / API"]
  F --> I["Grafana môi trường đích"]
  G --> I
  H --> I
  I --> J["Readback + Smoke test + Rollback"]
```

**Một dashboard UID nên có một manager chính.** Nếu file provider, Git Sync và một Terraform job đồng thời quản lý cùng UID, sẽ có nguy cơ ghi đè và trạng thái bất nhất.

## 4. Chọn hình thức triển khai

| Hình thức | Hoạt động | Khi phù hợp | Giới hạn cần kiểm tra |
| --- | --- | --- | --- |
| **Classic file provisioning** | YAML provider trỏ thư mục JSON/resources | Self-managed, container/VM, Git + deploy | Mount, polling, overwrite/deletion |
| **Git Sync** | Repo Git đồng bộ hai chiều với Grafana UI | PR/preview workflow, quản lý dashboard tập trung | Release/feature, phạm vi resources |
| **Terraform provider** | Declarative infrastructure/resources qua IaC state | Đồng bộ dashboard, datasource, folders/permissions | Provider version, secret/state |
| **HTTP API** | Pipeline create/update dashboards | Quy trình tự động tùy chỉnh | API schema, auth, conflicts |
| **Foundation SDK** | Typed builders sinh dashboard definitions | Reusable code, test ở compile/build time | Vẫn cần deploy manager |
| **UI Import** | Upload JSON bằng tay | Lab/migration nhỏ | Dễ drift hoặc đổi UID không chủ ý |

### 4.1. Giới hạn Git Sync hiện hành

Theo docs Grafana hiện hành, **Git Sync quản lý dashboards và folders**. **Data sources, alerts và library panels chưa nằm trong phạm vi Git Sync**. Nếu đặt `datasources.yml` bên cạnh dashboard JSON trong repo Git Sync, Grafana không tự coi đó là một data source provisioned.

### 4.2. Phân quyền manager theo loại tài nguyên

Một kiến trúc hợp lý có thể là Git Sync cho dashboards/folders, Terraform hoặc file provisioning cho Prometheus/Loki/Tempo data sources, và cơ chế riêng cho alerting/library panels. Ghi rõ UID, owner và manager trong repository.

### 4.3. Version và edition

Một số cơ chế mới khác nhau giữa Grafana OSS, Enterprise, Cloud và từng release. Không mặc định một instance cũ có Dashboard schema V2, Git Sync hoặc tất cả quyền quản lý datasource.

## 5. Nội dung trong Git và nội dung cần giữ ngoài Git

**Nên commit sau review:** dashboard JSON, YAML provisioning không chứa secrets, UID manifests, CI validation, dữ liệu giả cho tests, tài liệu owner/SLI/SLO, schema contracts và rollback notes.

**Không commit:** bearer tokens, passwords, JWT, API keys, client secrets, private keys, raw customer logs/trace payload, file `.env` thật, database state có credentials hoặc rendered artifact chứa secrets.

### 5.1. Một URL không có password vẫn có thể nhạy cảm

Backend hostname hoặc tenant identifiers có thể tiết lộ topology. Có thể để dưới dạng biến môi trường nếu policy không cho hiển thị. Không hardcode thông tin xác thực vào dashboard links.

### 5.2. Git history không tự quên secrets

Khi vô tình commit token, phải thu hồi/rotate token và đánh giá lịch sử/repository clones/CI logs, không chỉ sửa một dòng trong commit tiếp theo.

### 5.3. Diff có ý nghĩa quan trọng hơn diff ngắn

Review kỹ thay đổi query numerator/denominator, rate window, data source UID, thresholds, data links và quyền. Loại fields dư thừa từ export chỉ khi hiểu schema; đừng xóa trường quan trọng để JSON trông đẹp.

## 6. Phân biệt các loại UID và ID

| Loại | Vai trò | Cách quản lý |
| --- | --- | --- |
| Dashboard `uid` | URL `/d/<uid>`, cập nhật đúng dashboard | Giữ ổn định cho cùng dashboard logic |
| Dashboard numeric `id` | Database-local identifier | Không mang cứng dev → prod |
| Panel numeric `id` | Phân biệt panels trong classic dashboard | Giữ khi links dùng panelId/viewPanel |
| Data source `uid` | Được panels/targets/annotations/correlations tham chiếu | Giữ logic hoặc map rõ |
| Folder `uid` | Phạm vi folder, links và permissions | Quản lý khi migrate |
| Library panel UID | Identity của shared panel | Vòng đời/migration riêng |
| Alert rule UID | Identity alerting resource | Không nhầm dashboard UID |
| Organization `orgId` | Scope nội bộ instance | Đối chiếu giữa các môi trường |

### 6.1. UID khác tên hiển thị

Một data source tên **Prometheus Main** có UID `prom-main`. Panel JSON có thể trỏ bằng UID, không chỉ title. Đổi title không nhất thiết đổi UID và ngược lại.

### 6.2. UID khác backend URL

`uid: prom-main` là reference của Grafana; `url: https://prom-prod.example.invalid` là endpoint kết nối. URLs có thể khác trên dev/staging/prod mà UID được giữ nguyên, nếu mỗi instance có scope riêng.

### 6.3. UID collision

Hai dashboards cùng UID trong một Grafana scope có thể gây conflict hoặc overwrite tùy phương thức. Không tái sử dụng `checkout-health` cho hai tài nguyên logic khác nhau trong cùng instance.

## 7. Chiến lược A: giữ UID logic giống nhau giữa các instances

Khi dev, staging, production chạy **Grafana instances độc lập**, có thể dùng các UID logic nhất quán:

| Tài nguyên | Dev UID | Staging UID | Prod UID |
| --- | --- | --- | --- |
| Prometheus | `prom-main` | `prom-main` | `prom-main` |
| Loki | `loki-main` | `loki-main` | `loki-main` |
| Tempo | `tempo-main` | `tempo-main` | `tempo-main` |
| Dashboard Checkout | `checkout-health` | `checkout-health` | `checkout-health` |

Các data source endpoints khác nhau:

| Môi trường | Endpoint Prometheus minh họa |
| --- | --- |
| Dev | `http://prom-dev.internal:9090` |
| Staging | `http://prom-staging.internal:9090` |
| Prod | `https://prom-prod.internal` |

Dashboard JSON chỉ cần tham chiếu `prom-main`; provisioning ở mỗi instance quyết định UID ấy trỏ tới môi trường nào.

### 7.1. Điều kiện an toàn

- Mỗi scope có đúng một data source `prom-main` với type `prometheus`.
- Cùng metric/log schema hoặc queries đã được kiểm thử tương thích.
- Authorization, tenant headers và credentials đúng môi trường.
- Dashboard UID không conflict.
- Datasource provisioning được xác minh trước khi smoke test.

### 7.2. Khi chiến lược A không phù hợp

Nếu **một Grafana org** có đồng thời Prometheus dev và prod, không thể tạo hai data sources cùng UID `prom-main` trong scope đó. Chọn UIDs khác nhau hoặc datasource variable với permissions phù hợp.

## 8. Chiến lược B: ánh xạ UID riêng theo môi trường

Khi một hệ thống đã có các UID khác nhau, dùng mapping explicit và version-controlled.

```yaml
# Manifest nội bộ của pipeline; KHÔNG phải Grafana provisioning schema
environments:
  dev:
    prometheus: prom-dev-01
    loki: loki-dev-01
    tempo: tempo-dev-01
    folder: obs-dev
  staging:
    prometheus: prom-stg-01
    loki: loki-stg-01
    tempo: tempo-stg-01
    folder: obs-staging
  prod:
    prometheus: prom-prod-01
    loki: loki-prod-01
    tempo: tempo-prod-01
    folder: obs-prod
dashboardUid: checkout-health
```

**Nếu các dashboards dev/prod cùng tồn tại trong một Grafana org**, dashboard UIDs cũng cần khác nhau (ví dụ `checkout-dev`/`checkout-prod`). Trong các instances tách biệt, có thể giữ cùng `checkout-health`.

### 8.1. Những nơi có reference

- Panel datasource.
- Query target datasource (kể cả Mixed).
- Annotation datasource.
- Variable loại datasource.
- Data links/dashboard links.
- Library panel references.
- Loki Derived fields trỏ Tempo UID.
- Tempo Trace to logs/traces to metrics trỏ Loki/Prometheus UIDs.

### 8.2. Vì sao không replace mù?

Thay mọi chuỗi `prom-dev-01` trong JSON có thể chạm tới description, query hoặc URL không phải datasource reference. Dùng transformer **schema-aware**, kiểm tra `type` và UID; không thay mọi field tên `uid`.

### 8.3. So sánh nhanh

UID chung dễ duy trì và thường có ít artifact variants hơn. UID mapping có ích khi nhiều môi trường chung scope hoặc nguồn cũ không đổi UID được, nhưng bắt buộc có test map và validation sau render.

## 9. Cấu trúc repository tham khảo

```text
grafana-as-code/
  README.md
  dashboards/
    checkout-health.json
    payment-health.json
  provisioning/
    datasources/
      datasources.yml
    dashboards/
      dashboards.yml
  environments/
    dev.example.env
    staging.example.env
    prod.example.env
  ci/
    uid-contract.yml
    validation-guide.md
  docs/
    owners.md
    rollback.md
```

Đây là ví dụ cấu trúc, **không phải các file phải tạo trong nhiệm vụ hiện tại**. File `*.example.env` chỉ chứa tên biến và giá trị giả, không chứa password/API key.

### 9.1. Một repo hay nhiều repo?

Một repo dễ review xuyên dashboard/datasource; nhiều repos phù hợp khi ownership/ACL tách biệt. Quyết định theo team, không chia nhỏ máy móc.

### 9.2. Repo Git Sync khác classic file provider

Git Sync chọn repo, branch, path và định dạng resource tương ứng. Nó không tự đọc mọi YAML provisioning của datasource chỉ vì file nằm trong cùng repository.

## 10. Data source provisioning: UID cố định, URL từ environment

Với Grafana self-managed, YAML trong `provisioning/datasources` có thể dùng environment lookup:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus Main
    uid: prom-main
    type: prometheus
    access: proxy
    url: $PROMETHEUS_URL
    orgId: 1
    version: 1
    editable: false

  - name: Loki Main
    uid: loki-main
    type: loki
    access: proxy
    url: $LOKI_URL
    orgId: 1
    version: 1
    editable: false

  - name: Tempo Main
    uid: tempo-main
    type: tempo
    access: proxy
    url: $TEMPO_URL
    orgId: 1
    version: 1
    editable: false
```

Mẫu trên minh họa **UID và URL**, chưa bao gồm TLS, tenant headers hoặc credentials cần thiết ở production. Các biến `$PROMETHEUS_URL`, `$LOKI_URL`, `$TEMPO_URL` phải có trong **Grafana process/container environment** khi provisioning chạy.

### 10.1. Vì sao khai báo UID là hữu ích?

Nếu không khai báo, Grafana có thể tạo UID tự động; dashboard JSON từ môi trường khác dễ báo `Data source not found`. UID logic rõ ràng giúp references ổn định.

### 10.2. Data source version

Grafana docs khuyên tăng field `version` khi thay datasource provisioning ở môi trường có nhiều Grafana instances, nhằm tránh instance cũ ghi đè cấu hình mới. Nó khác `version` trong dashboard JSON.

### 10.3. Deployment order

Datasource phải tồn tại/hoạt động trước khi smoke test dashboard. Nếu datasource xuất hiện muộn, dashboard có thể tải nhưng query báo lỗi tạm thời; kiểm tra readiness thay vì đánh đồng với dashboard JSON sai.

## 11. Inject secrets và cạm bẫy dấu `$`

Ví dụ *chỉ minh họa khóa*, không chứa mật khẩu:

```yaml
apiVersion: 1
datasources:
  - name: Restricted Prometheus
    uid: prom-restricted
    type: prometheus
    url: $PROMETHEUS_URL
    basicAuth: true
    basicAuthUser: $PROM_USER
    secureJsonData:
      basicAuthPassword: $PROM_PASSWORD
```

Secret manager/runtime cung cấp `PROM_PASSWORD`; không commit YAML đã render thành plaintext. Grafana lưu `secureJsonData` theo cơ chế được mã hóa trong database, nhưng CI logs và git vẫn phải tránh in secrets.

### 11.1. Double expansion với password chứa `$`

Theo docs, provisioning thay `${ENV_VAR}` trước, tiếp tục thay `$ENV_VAR`. Nếu secret có ký tự dollar, dạng có ngoặc có thể bị thay lần hai:

```text
PASSWORD=Pa$sw0rd

password: $PASSWORD      -> Pa$sw0rd
password: ${PASSWORD}    -> có thể thành Pa
password: 'Pa$$sw0rd'    -> Pa$sw0rd
```

Dùng `$PASSWORD` theo khuyến nghị docs khi env password có literal `$`, hoặc escape `$$` nếu viết giá trị literal. Không thử bằng secret thật trong output CI.

### 11.2. CI environment không đồng nghĩa process environment

Biến nằm trong job build không tự có ở Grafana container khi server khởi chạy. Phải cấu hình injection ở Kubernetes, Docker, systemd hoặc công cụ triển khai tương ứng.

### 11.3. Tenant authorization

Data source UID và biến `$tenant` trong dashboard không thay được quyền multi-tenant ở Prometheus/Loki/Tempo. Không cấp data source rộng chỉ vì query hiện đang lọc bằng variable.

## 12. File dashboard provider và chính sách ghi đè

```yaml
apiVersion: 1

providers:
  - name: observability-checkout
    orgId: 1
    type: file
    folder: Observability
    folderUid: obs-shared
    disableDeletion: false
    updateIntervalSeconds: 30
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards
```

Mẫu dành cho self-managed Grafana có dashboard definitions thật ở path được mount. `folderUid` ví dụ phải không conflict với folder khác; `orgId: 1` chỉ phù hợp khi đích thực sự có organization đó.

### 12.1. allowUiUpdates

Khi `allowUiUpdates: false`, người dùng không thể save thay đổi của dashboard file-provisioned trong UI. Nếu `true`, UI changes có thể lưu database, **nhưng khi source file đổi, Grafana ghi đè dữ liệu trong database**, không quan tâm `version` trong JSON thấp hơn. UI Save không phải Git commit.

### 12.2. disableDeletion

Khi `disableDeletion: false`, xóa file nguồn có thể khiến dashboard bị xóa khỏi database. Khi `true`, dashboard có thể tiếp tục tồn tại dù source file biến mất, gây orphan/drift nếu không có quản trị. Chọn chính sách theo mục tiêu backup/rollback.

### 12.3. updateIntervalSeconds

Docs hiện hành nêu giá trị trên 10 giây dùng polling; 10 giây hoặc thấp hơn có thể dùng filesystem watch. Với Kubernetes ConfigMaps/file mounts cần kiểm tra cơ chế nhận thay đổi.

## 13. Folder UID và foldersFromFilesStructure

Classic file provider có thể đặt một folder cố định bằng `folder`/`folderUid`, hoặc dùng folder names từ cấu trúc thư mục:

```yaml
apiVersion: 1
providers:
  - name: by-directory
    type: file
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards
      foldersFromFilesStructure: true
```

**Quan trọng:** Theo docs, khi bật `foldersFromFilesStructure`, phải **bỏ** các tùy chọn `folder` và `folderUid` khỏi provider này. Folder structure có giới hạn nesting depth tùy release.

### 13.1. Folder là đối tượng security

Đổi folder có thể đổi effective ACL. Một dashboard đang ở folder chỉ SRE đọc được chuyển sang folder shared có thể làm lộ thông tin dù query không đổi. Test Viewer sau migrate.

### 13.2. Folder trong Git Sync

Git Sync có metadata folder riêng, ví dụ `_folder.json` với `metadata.name` là stable UID; tài liệu yêu cầu coi UID ấy là bất biến. Không đổi folder UID chỉ để sửa title.

## 14. Dashboard JSON classic và tham chiếu datasource

Ví dụ **trích đoạn minh họa**, không phải full export có thể import trong mọi version:

```json
{
  "id": null,
  "uid": "checkout-health",
  "title": "Checkout Service Overview",
  "tags": ["checkout", "observability"],
  "schemaVersion": 41,
  "version": 1,
  "refresh": "30s",
  "time": {"from": "now-1h", "to": "now"},
  "panels": [
    {
      "id": 1,
      "title": "Checkout · request rate (5m)",
      "type": "timeseries",
      "datasource": {"type": "prometheus", "uid": "prom-main"},
      "gridPos": {"x": 0, "y": 0, "w": 12, "h": 8},
      "targets": [
        {
          "refId": "A",
          "expr": "sum(rate(http_requests_total{service=\"checkout\"}[5m]))"
        }
      ]
    }
  ]
}
```

Dùng chính JSON export từ Grafana phiên bản đích, có đầy đủ `fieldConfig`, `options`, `templating`, annotations/links... nếu cần. Không coi đoạn trên là dashboard production-ready.

### 14.1. Numeric id và stable uid

Numeric `id` do database gán; khi chuyển môi trường thường bỏ hoặc đặt null theo export schema. Dashboard `uid` nên giữ nguyên cho **cùng dashboard logic**, giúp URLs và bookmarks ổn định.

### 14.2. Panel ID có thể ảnh hưởng links

Nếu data links dùng `panelId=7` hoặc `viewPanel=7`, đừng đánh lại IDs tùy tiện sau mỗi build.

### 14.3. Không nhầm version với Git revision

`schemaVersion` là metadata schema Grafana; `version` là dashboard metadata revision. File provisioning có thể overwrite DB bất chấp JSON version. Release tag/commit hash phải được theo dõi riêng.

## 15. Classic v1 và Dashboard schema V2

Grafana có classic dashboard schema và V2/dynamic dashboards:

| Thành phần | Classic/v1 | V2 |
| --- | --- | --- |
| Panels | `panels` | `elements` |
| Layout | `gridPos` trong panels | `layout` |
| Variables | `templating` | `variables` |
| Time | `time` | `timeSettings` |
| API group | `dashboard.grafana.app/v1` | `dashboard.grafana.app/v2` |

Trong API resource mới, UID dùng để truy cập dashboard qua endpoint là `metadata.name`, **không nhầm** với `metadata.uid`. Theo docs, dynamic dashboards được file provision bằng **Kubernetes resource format**.

### 15.1. Export đúng schema

Các Grafana versions mới cho chọn Classic hoặc V2 Resource. Tài liệu nêu dùng Classic cho Grafana 12.4 hoặc cũ hơn. Không copy payload legacy API hoặc JSON classic sang V2 endpoint mà không chuyển cấu trúc.

### 15.2. Transformer hiểu schema

Một tool chỉ đi qua `panels[].datasource.uid` không bao quát `spec.elements` V2. CI mapping phải nhận biết schema hoặc dùng Foundation SDK/generator có kiểm thử tương ứng.

## 16. Không đặt ENV placeholder vào dashboard JSON rồi chờ Grafana thay

Ví dụ sai nếu đưa thẳng vào dashboard definition file:

```json
{
  "datasource": {
    "type": "prometheus",
    "uid": "${PROMETHEUS_UID}"
  }
}
```

Grafana file provisioning sẽ **không tự đổi** `${PROMETHEUS_UID}` thành `prom-prod-01`. Nếu không có bước build riêng, đó là UID literal chưa tồn tại.

Giải pháp:

1. **Ưu tiên khi có thể:** dùng UID datasource cố định `prom-main` trong dashboard, endpoint thay theo environment qua datasource provisioning YAML.
2. **Khi UIDs khác nhau:** render source template thành JSON hoàn chỉnh với UID thực **trước** khi Grafana đọc file.

### 16.1. Giữ lại Grafana runtime variables

Các query có `${service:regex}` và `$__rate_interval` phải giữ nguyên. Đừng dùng generic `envsubst` trên mọi dashboard JSON vì có thể thay nhầm ký hiệu `$` của Grafana.

### 16.2. Build placeholder riêng

Có thể dùng `@@DS_PROM_UID@@` cho CI và xác minh không còn chuỗi `@@...@@` trong artifact đã render.

## 17. Template và manifest: ví dụ build-time mapping

Source template của **pipeline nội bộ**:

```json
{
  "uid": "@@DASHBOARD_UID@@",
  "panels": [
    {
      "id": 1,
      "datasource": {
        "type": "prometheus",
        "uid": "@@DS_PROM_UID@@"
      }
    }
  ]
}
```

Mapping production:

```yaml
# Không phải Grafana provisioning schema
environment: prod
replacements:
  DASHBOARD_UID: checkout-health
  DS_PROM_UID: prom-prod-01
  DS_LOKI_UID: loki-prod-01
  DS_TEMPO_UID: tempo-prod-01
```

Đây chỉ là trích đoạn để mô tả nguyên tắc, không phải dashboard hoàn chỉnh. Pipeline phải parse/render đúng schema và kiểm tra các references của data source.

### 17.1. Những assertions bắt buộc

- Mọi placeholder bắt buộc đã có mapping.
- Không còn placeholders trong artifact.
- Không còn UIDs dev ngoài ý định trong bản prod.
- Cặp `type`/`uid` tương ứng resource đích.
- Dashboard/folder UID không collision.
- Không có secret hoặc URL chứa credentials.
- JSON/schema validate thành công.

### 17.2. Cẩn trọng khi build

Không replace toàn bộ key `uid` vì chúng có thể chỉ dashboard, folder, data source hoặc library resource. Phải thao tác đúng cấu trúc và loại tài nguyên.

## 18. Datasource UID references xuất hiện nhiều nơi

Đừng chỉ kiểm tra datasource ở cấp panel. Các vị trí cần kiểm chứng gồm:

- Datasource của panel.
- Query targets, Mixed source queries và expressions.
- Annotation queries.
- Variables kiểu datasource.
- Transformations phụ thuộc field/refId/schema.
- Library panel reference.
- Loki Derived fields trỏ tới Tempo datasource UID.
- Tempo Trace to logs trỏ Loki UID.
- Tempo Trace to metrics trỏ Prometheus UID.
- Dashboard data links có dashboard UID khác và panel ID.

Pseudocode:

```text
parse source theo schema (classic hoặc v2)
load uid mapping cho target environment
for từng datasource reference đã định nghĩa trong schema:
    xác minh type
    tìm UID đích theo mapping
    assert UID đích tồn tại
    cập nhật field tương ứng
map dashboard/folder/link UIDs bằng bảng riêng
assert không còn placeholder hoặc reference dev không hợp lệ
schema validate -> deploy -> readback -> smoke test
```

Thay text global dễ sửa nhầm descriptions, URLs hoặc queries; ưu tiên JSON traversal có schema và tests.

## 19. Datasource variable là lựa chọn khác, không phải ACL

Có thể tạo variable kiểu **Data source** trong Grafana để một dashboard chọn giữa các Prometheus sources đã được cấp quyền. Điều này hữu ích khi nhiều clusters có cùng schema và người vận hành chủ động chọn.

Nhưng datasource variable có hạn chế:

- Có thể chọn nhầm môi trường.
- Không tự chuyển labels/metric names khác nhau.
- Mở rộng query cost nếu chọn nhiều nguồn.
- Không tự tạo permission/tenant isolation.
- Không thích hợp khi dashboard production bắt buộc cố định nguồn.

Khi cần kiểm toán dễ và ngăn sai môi trường, datasource UID cố định hoặc manifest được CI duyệt thường an toàn hơn.

## 20. Dashboard URLs, folder UIDs và links

Ví dụ link:

```text
https://grafana-prod.example.invalid/d/checkout-health/checkout-service
```

`checkout-health` là dashboard UID. Nếu dev/prod ở instances riêng, dùng UID cùng logic cho URL ổn định với base hostname tương ứng. Nếu ở cùng scope, cần UIDs riêng để không collision.

### 20.1. Links hardcode hostname dev

Một data link trỏ `grafana-dev` có thể dẫn người trực prod sang dashboard dev. Ưu tiên internal links được Grafana hỗ trợ; khi dùng absolute URLs, map base URL theo environment và test.

### 20.2. Folder làm thay đổi quyền

Folder UID/title/permissions không chỉ là cách sắp xếp menu. Chuyển dashboard sang folder shared có thể mở thêm quyền xem; test hiệu lực quyền Viewer và datasource/backend.

### 20.3. UID không phải authentication token

Người biết `/d/checkout-health` không tự có quyền nếu Grafana RBAC, folder permissions và backend authorization đã được enforce đúng.

## 21. Liên kết tín hiệu cũng cần UID contract

Sơ đồ cross-signal:

```mermaid
flowchart LR
    A["Prometheus metrics"] --> B["Dashboard"]
    C["Loki logs"] --> B
    D["Tempo traces"] --> B
    C -->|"Derived fields: tempo UID"| D
    D -->|"Trace to logs: loki UID"| C
    D -->|"Trace to metrics: prom UID"| A
```

Một dashboard metrics hiện bình thường **không chứng minh** các link metrics→logs→traces đúng. Cần kiểm tra:

- Prometheus UID ở panel/target queries.
- Loki UID ở Logs panel và Tempo Trace to logs.
- Tempo UID ở Loki Derived fields và trace links.
- Cùng tenant/environment cho các nguồn.
- Trace ID có trong logs và time window đủ.
- Quyền Viewer đọc được dữ liệu đích sau khi click.
- Đường dẫn Explore/data links giữ service/time range/trace ID đúng.

Không sửa các refs nằm trong datasource provisioning chỉ bằng việc map dashboard JSON.

## 22. Git Sync: liên kết repository và kiểm soát UID

Grafana Git Sync hiện cho phép kết nối repo/branch/path, đồng bộ dashboards/folders giữa Git và Grafana UI, có workflow commit/PR và preview tùy provider.

Luồng tổng quan:

1. Quản trị viên cấu hình Git Sync trong **Administration → General → Provisioning** nếu instance hỗ trợ.
2. Chọn repository, branch, path và nơi sync resources.
3. Tạo dashboard trong provisioned folder hoặc thêm qua Git.
4. Edit trong Grafana → save lên branch/PR theo workflow.
5. Review và merge PR.
6. Grafana đồng bộ source về dashboard UI.
7. Readback và smoke test.

### 22.1. Copy và migrate khác nhau

Theo docs, **copy** một non-provisioned dashboard vào Git Sync có thể tạo dashboard mới với UID khác. **Migrate/adopt** resource có thể giữ UID nhưng cần quy trình release ownership riêng. Chọn đúng để không hỏng runbook URLs.

### 22.2. Giới hạn quản lý resources

Git Sync hiện chỉ quản lý dashboards/folders; datasource/alert/library resource cần phương thức khác. Không cho file provisioning/Terraform job khác đồng thời ghi cùng dashboard UID.

### 22.3. Folder metadata

Git Sync có thể dùng `_folder.json` chứa `metadata.name` là folder UID ổn định. Đổi trực tiếp UID này trong Git có thể phá mapping giữa folder Grafana và folder repo; muốn đổi tên thì theo workflow supported.

## 23. Nhiều managers và drift

**Drift** là chênh lệch giữa desired state trong Git và Grafana đang chạy.

Tình huống gây drift:

- Người dùng sửa dashboard qua UI mà không commit nguồn.
- Admin đổi datasource endpoint trực tiếp trong Grafana.
- Git Sync và file provider/Terraform cùng sửa một UID.
- Dashboard được import thủ công sinh UID mới.
- Folder được tạo lại với UID khác.
- Prod dùng plugin/schema khác staging.
- CI deploy chỉ JSON, bỏ qua correlation datasource config.

Cách phòng tránh: inventory owner/manager; branch protection; kiểm tra UID conflicts trước apply; readback sau deploy; báo cáo resources không có owner; không xóa tự động trước khi review.

### 23.1. File provisioning có thể overwrite UI changes

Với `allowUiUpdates: true`, thay đổi dashboard qua UI có thể lưu database, nhưng lần source file update sau có thể ghi đè dữ liệu này. Export thay đổi và tạo PR nếu cần giữ lâu dài.

### 23.2. Git Sync hai chiều vẫn cần review

Đồng bộ từ UI về Git không thay cho PR approvals, branch protection, thử staging hoặc quản lý credentials.

## 24. CI/CD: kiểm thử trước staging, xác minh sau production

```mermaid
flowchart LR
    A["PR"] --> B["JSON/schema validation"]
    B --> C["UID mapping + env"]
    C --> D["Secret/reference checks"]
    D --> E["Staging deploy"]
    E --> F["Explore + Viewer smoke test"]
    F --> G["Review/promotion"]
    G --> H["Prod deploy"]
    H --> I["Readback + release marker"]
```

### 24.1. Static checks

- JSON/YAML parse được và đúng Classic/V2 schema.
- Dashboard UID unique, references có mapping.
- Data source UIDs tồn tại, types khớp.
- Không còn build placeholders và dev UIDs trong prod.
- Grafana variables được định nghĩa.
- Panel IDs và dashboard links còn hợp lệ.
- Không có secret/PII nhạy cảm.
- Metrics/units/thresholds/rate windows có hợp đồng review.

### 24.2. Runtime checks

- Mở dashboard thật trên staging.
- Kiểm tra Panel Inspect/Explore cho PromQL/LogQL.
- Thử logs→trace và trace→logs nếu cấu hình.
- Thử service/environment variables, time range và No data.
- Kiểm tra đúng datasource endpoint/tenant bằng quyền hợp lệ.
- Test Viewer/role bị hạn chế và backend permissions.
- Đo refresh latency/query budget nếu dashboard có nhiều panels.

### 24.3. Readback là bằng chứng quan trọng

HTTP apply success/CI xanh không đủ. Sau deploy, đọc lại dashboard resource và data sources từ Grafana đích; xác minh UIDs, links và queries, kể cả trạng thái permission errors 401/403.

## 25. Security và principle of least privilege

- Không đưa secrets vào Git/CI logs.
- Dùng secret manager và protected runtime variables.
- CI deploy identity chỉ có quyền cần thiết.
- Không dùng shared Admin token cho automation.
- Kiểm tra TLS validation, không tắt xác minh để “có số liệu”.
- Không coi dashboard variables/query labels là tenant ACL.
- Phân quyền folder/dashboard và datasource/backend.
- Review cross-environment data links và raw logs/traces.
- Nếu lộ credential, rotate/revoke ngay và đánh giá history.
- Không public dashboard chỉ vì artifact đã nằm trong Git.

**UID là định danh tham chiếu, không phải hàng rào bảo mật.** `prom-main` ở production vẫn có thể bị cấp quyền quá rộng nếu backend credentials/permissions sai.

## 26. Thay đổi schema/query là thay đổi hành vi

Ví dụ error rate theo metric cũ:

```promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
clamp_min(sum(rate(http_requests_total{service="checkout"}[5m])), 1e-9)
```

Metric mới:

```promql
sum(rate(http_server_requests_total{job="checkout",status_code=~"5.."}[5m]))
/
clamp_min(sum(rate(http_server_requests_total{job="checkout"}[5m])), 1e-9)
```

Đổi datasource UID đúng không bảo đảm hai phép tính tương đương. Phải đánh giá numerator/denominator, label matching, rate window, unit, counter semantics, zero traffic và SLO thresholds. Nếu prod dùng schema metric khác dev, có thể cần recording rules hoặc dashboard variants rõ ràng.

## 27. Rollback: không chỉ hoàn tác một commit

| Lớp | Ví dụ sự cố | Cách khôi phục |
| --- | --- | --- |
| Dashboard JSON | Đổi 5m rate thành 30m sai | Restore query/threshold, giữ UID |
| Datasource | `prom-main` trỏ sai URL | Restore URL/credentials đúng |
| Folder | Folder UID/ACL khác | Restore location và permissions |
| Correlation | Tempo trỏ sai Loki UID | Restore datasource settings |
| Git Sync ownership | Hai managers cùng một UID | Release/migrate owner đúng |
| Plugin/schema | Không tương thích V2/classic | Chọn format/version hỗ trợ |

### 27.1. Giữ dashboard UID khi rollback nội dung

Nếu chỉ sai query, rollback content vào **cùng UID** để không phá URLs/links. Đổi UID chỉ khi tạo resource logic mới hoặc xử lý collision được phê duyệt.

### 27.2. Chính sách xóa file có thể ảnh hưởng rollback

Với `disableDeletion: false`, xóa source file có thể làm dashboard biến mất. Một revert Git liên quan file removal/rename cần tính trước tác động.

### 27.3. Backup và tag

Ghi Git commit/release tag, backup resource export theo policy, kiểm tra restore staging, readback sau khôi phục. Nếu datasource secret bị rotate thì rollback cũ không nhất thiết còn dùng được.

## 28. Bài thực hành A — Inventory UIDs và dependencies

**Mục tiêu:** phân biệt các loại định danh và references.

1. Trên Grafana lab, tạo dashboard `Checkout Lab Overview`.
2. Thêm metrics panel từ Prometheus và Logs panel từ Loki.
3. Thêm một trace link tới Tempo nếu lab có trace data.
4. Export/inspect dashboard JSON đúng version.
5. Ghi dashboard `uid`, numeric `id`, panel IDs, datasource UIDs, folder UID.
6. Liệt kê variables, annotations, dashboard links và correlation settings.
7. Ghi bảng: Resource | UID | Type | Owner | Environment.
8. Đánh dấu secrets/URLs không nên commit.

**Tiêu chí đạt:** không nhầm dashboard UID với datasource UID, panel ID và folder UID.

## 29. Bài thực hành B — UID chung, URL khác giữa hai instances

**Mục tiêu:** thử chiến lược A.

1. Chuẩn bị hai Grafana self-managed lab instances độc lập.
2. Provision `prom-main`, `loki-main`, `tempo-main` cùng UIDs ở mỗi instance.
3. Inject `$PROMETHEUS_URL`, `$LOKI_URL`, `$TEMPO_URL` khác nhau theo môi trường.
4. Provision cùng dashboard JSON chứa datasource UID `prom-main`.
5. Xác minh dashboard UID `checkout-health` trong cả hai.
6. Dùng quyền quản trị xem backend URL của từng datasource.
7. Chạy query trong Explore; kết quả khác nhau đúng theo dữ liệu môi trường.
8. Thử thiếu env variable trên lab và chứng minh preflight/runtime test phát hiện lỗi.

**Tiêu chí đạt:** một JSON nguồn nhưng không truy vấn nhầm backend giữa environments.

## 30. Bài thực hành C — Phân biệt ENV với dashboard variables

**Mục tiêu:** chứng minh giới hạn nội suy biến.

1. Trong JSON lab, đặt datasource UID là `${PROMETHEUS_UID}`.
2. Provision trực tiếp không qua renderer, xem UID chưa được thay.
3. Chuyển thành UID cố định `prom-main` hoặc placeholder `@@DS_PROM_UID@@` có build step.
4. Trong PromQL dùng `${service:regex}` và `$__rate_interval`.
5. Thử CI renderer với allowlist placeholder, không thay Grafana variables.
6. Kiểm tra JSON artifact không còn `@@DS_PROM_UID@@`.
7. Chạy query bằng hai giá trị variable `service` khác nhau.
8. Ghi vì sao generic `envsubst` toàn JSON nguy hiểm.

**Tiêu chí đạt:** nêu chính xác phạm vi environment lookup trong YAML provisioning và dashboard runtime interpolation.

## 31. Bài thực hành D — Ánh xạ UID giữa dev và prod

**Mục tiêu:** thử chiến lược B.

1. Tạo manifest cho dev/prod với UIDs Prometheus/Loki/Tempo khác nhau.
2. Dùng template có `@@DS_PROM_UID@@`, `@@DS_LOKI_UID@@`, `@@DS_TEMPO_UID@@`.
3. Render hai artifacts.
4. Parse JSON và kiểm tra mọi required UID được map.
5. Cố tình đặt Tempo UID vào Prometheus target để validator phát hiện type mismatch.
6. Kiểm tra annotations, mixed targets, links và variables.
7. Xác minh datasource UIDs tồn tại trong instance đích.
8. Deploy staging rồi xem Explore/query thực.

**Tiêu chí đạt:** mapping sai phải fail trước production.

## 32. Bài thực hành E — File provisioning và UI overwrites

**Mục tiêu:** nhận biết source of truth.

1. Cấu hình provider với `allowUiUpdates: false` ở lab.
2. Provision dashboard từ thư mục JSON.
3. Thử sửa/save UI và ghi hành vi.
4. Ở môi trường test riêng, đặt `allowUiUpdates: true`.
5. Sửa một panel qua UI và save.
6. Cập nhật file source trong Git và sync lại.
7. Quan sát file source ghi đè database dashboard.
8. Thử `disableDeletion` với một dashboard giả, ghi policy phù hợp.

**Tiêu chí đạt:** không coi UI Save là Git commit và hiểu rủi ro xóa file.

## 33. Bài thực hành F — Git Sync và pull request

**Mục tiêu:** phân biệt Git-managed dashboard với datasource provisioning.

1. Xác minh lab có Git Sync và quyền phù hợp.
2. Kết nối repo/branch/path dành cho bài tập.
3. Tạo dashboard trong provisioned folder.
4. Save lên branch và tạo PR hoặc commit theo UI.
5. Review UID, query, unit, threshold và links.
6. Merge PR, kiểm tra Grafana sync đúng source.
7. Xác minh data sources không tự được tạo chỉ vì dashboard tham chiếu.
8. So hành vi **copy** và **migrate** non-provisioned dashboard nếu lab hỗ trợ.

**Tiêu chí đạt:** hiểu Git Sync hiện quản lý dashboards/folders chứ không thay toàn bộ provisioning.

## 34. Bài thực hành G — Verify metrics, logs và traces

**Mục tiêu:** kiểm chứng UIDs trong cross-signal workflow.

1. Provision `prom-main`, `loki-main`, `tempo-main`.
2. Tạo Prometheus Time series và Loki Logs panels.
3. Cấu hình Loki Derived fields tới Tempo UID.
4. Cấu hình Tempo Trace to logs tới Loki UID.
5. Mở log có trace ID, đi sang Tempo và quay lại Loki.
6. Thử sai UID trên lab, ghi triệu chứng.
7. Khôi phục config, thử với Viewer và đúng tenant.
8. Thêm các correlation references vào release checklist.

**Tiêu chí đạt:** dashboard metrics hiển thị đúng và đường điều tra logs/traces cũng hoạt động.

## 35. Bài thực hành H — CI release và rollback

**Mục tiêu:** có chuỗi triển khai an toàn.

1. Tạo PR thay query 5m thành 30m trong lab.
2. Đánh giá ý nghĩa SLI/SLO và ảnh hưởng tới người trực.
3. Chạy schema/UID/secret checks.
4. Deploy staging, smoke test bằng Viewer.
5. Ghi release tag và promote sang prod giả lập.
6. Readback dashboard JSON/UID, datasource refs và links.
7. Mô phỏng lỗi mapping, rollback về release trước.
8. Kiểm tra URL `/d/checkout-health` vẫn ổn định.
9. Ghi runbook khôi phục và owner review.

**Tiêu chí đạt:** rollback khôi phục query/source references mà không tạo UID mới.

## 36. Troubleshooting: commit xong nhưng Grafana vẫn sai

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Data source not found | UID không có ở target | So datasource UID/type inventory |
| Prod query vào dev | Datasource UID/URL/tenant sai | Kiểm tra backend endpoint |
| JSON vẫn chứa `${PROMETHEUS_UID}` | Mong Grafana tự env-substitute dashboard | Render CI hoặc UID cố định |
| YAML `$PROMETHEUS_URL` không hoạt động | Env không có trong Grafana process | Kiểm tra container/service env |
| Password chứa `$` bị thay sai | Double expansion | Dùng `$ENV_VAR` hoặc escape |
| Dashboard UID đổi sau import | Copy/import tạo UID mới | Giữ UID đúng cách |
| Một dashboard bị overwrite | UID collision | Inventory và sửa ownership |
| Viewer không xem được | Folder UID/orgId/ACL khác | Test effective permission |
| Git Sync và file provider xung đột | Hai managers một UID | Chỉ định manager duy nhất |
| UI changes biến mất | File source ghi đè DB | Commit thay đổi về source |
| Xóa file làm mất dashboard | `disableDeletion: false` | Review deletion/rollback |
| Folder structure sai | Dùng `foldersFromFilesStructure` cùng `folderUid` | Bỏ config xung đột |
| V2 panels không render | Nhầm Classic/V2 schema | Export đúng resource schema |
| PromQL variable bị xóa | Generic envsubst | Chỉ render allowlisted placeholders |
| CI thành công nhưng No data | Thiếu smoke test | Test Explore/Panel Inspect |
| Prometheus error rate khác dự kiến | Metric/label semantics đổi | Review query math |
| Loki logs không có | Label/tenant/time window sai | Chạy LogQL nguồn đích |
| Tempo link sai | Correlation UID không map | Kiểm tra derived fields/trace-to-logs |
| Library panel mất | Library resource chưa migrate | Quản lý riêng |
| Alert không xuất hiện qua Git Sync | Ngoài phạm vi Git Sync | Provision qua cơ chế alerting riêng |
| Links trỏ dev | Hardcoded hostname/UID | Internal links hoặc env mapping |
| 403 bị hiểu nhầm No data | Backend permission | Phân biệt auth vs query errors |
| Rollback xóa nhầm resources | Deletion/manager policy thiếu review | Backup, restore theo scope |

## 37. Checklist trước khi merge và deploy

1. Dashboard có owner, mục tiêu và manager duy nhất?
2. Dashboard UID ổn định, không collision?
3. Numeric DB id không được mang cứng?
4. Panel IDs giữ ổn định khi links phụ thuộc?
5. Đúng Classic/V2 schema cho target version?
6. Prometheus/Loki/Tempo datasource UIDs được liệt kê?
7. Datasource type/UID mapping đầy đủ?
8. Mọi target/annotation datasource reference được kiểm tra?
9. Correlation Tempo/Loki UIDs đúng?
10. Dashboard links không trỏ nhầm dev?
11. Variables/All/Multi-value đã thử?
12. Không có unresolved `@@...@@` placeholders?
13. Không có OS env placeholders chưa render trong dashboard JSON?
14. Không làm mất `${service}` và `$__rate_interval`?
15. Datasource provisioning env vars được inject vào Grafana process?
16. Password có `$` được xử lý đúng?
17. Secrets không ở Git/CI logs/artifacts?
18. Datasource version phù hợp nhiều instances?
19. Folder UID/orgId/permissions đúng?
20. Không trộn `folderUid` với `foldersFromFilesStructure`?
21. `allowUiUpdates` và `disableDeletion` có lý do?
22. Git Sync không được kỳ vọng quản lý datasources/alerts/library?
23. Không có hai managers cùng sửa một dashboard UID?
24. Query math/units/thresholds đúng định nghĩa SLI?
25. Không có cross-tenant data leaks?
26. JSON/YAML schema validations đã pass?
27. Staging deploy + query smoke tests pass?
28. Viewer và restricted-user tests pass?
29. Production readback khớp release?
30. Có monitoring sync/query errors và rollback marker?
31. Có runbook restore và backup đúng policy?
32. Đã thông báo người trực khi query/window thay đổi?

## 38. Câu hỏi tự kiểm tra

**1. Vì sao đưa JSON vào Git chưa đủ để portable?** Vì còn data source UID, backend URLs, plugins, variables, folder/permissions và schema.

**2. Dashboard UID khác datasource UID thế nào?** Dashboard UID định danh dashboard/URL; datasource UID định danh nguồn query.

**3. Có nên giữ numeric DB ID khi chuyển môi trường?** Không cố định ID local; giữ dashboard UID theo schema export.

**4. Grafana có tự thay `${PROMETHEUS_UID}` trong dashboard JSON không?** Không. Provisioning env lookup chỉ áp dụng cho provisioning configuration values.

**5. Chiến lược đơn giản cho các Grafana instances độc lập?** Datasource UIDs logic chung, URL/credentials theo môi trường.

**6. Khi nào cần UID mapping?** Khi UIDs đã khác nhau hoặc nhiều environments chung một UID scope.

**7. Vì sao không dùng generic envsubst?** Có thể thay nhầm `${service}`, `$__rate_interval` và chuỗi `$` của Grafana.

**8. `allowUiUpdates: true` có tự commit Git không?** Không. UI changes lưu DB và có thể bị source file ghi đè.

**9. Git Sync quản lý Prometheus/Loki/Tempo datasources không?** Không theo phạm vi docs hiện hành; chỉ dashboards/folders.

**10. Lợi ích giữ dashboard UID ổn định?** Giữ URLs, runbooks, bookmarks và cập nhật đúng resource.

**11. Folder UID ảnh hưởng gì?** Vị trí, folder references và effective permissions.

**12. Classic và V2 khác nhau?** Classic có `panels/templating/time`; V2 có `elements/layout/variables/timeSettings`.

**13. API mới lấy resource UID từ đâu?** `metadata.name` trong API resource, không phải `metadata.uid`.

**14. Vì sao metric panel chạy nhưng trace link lỗi?** Correlation UIDs, trace ID, tenant, quyền hoặc time range khác nhau.

**15. Xóa dashboard file có thể gây gì?** Khi `disableDeletion: false`, provisioned dashboard có thể bị xóa.

**16. UID có phải authorization token không?** Không. Backend và Grafana phải enforce RBAC/tenant boundaries.

**17. Vì sao cần readback sau deploy?** Apply success không chứng minh query/refs/permissions của Grafana đích đúng.

**18. Rollback query sai có cần đổi UID?** Thường không; giữ UID và rollback content.

## 39. Tài liệu tham khảo chính thức và lưu ý phiên bản

Đối chiếu release/edition Grafana thực tế:

- [Grafana — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/): datasource/dashboard YAML, biến môi trường, UID và chính sách overwrite/deletion.
- [Grafana — Introduction to Git Sync](https://grafana.com/docs/grafana/latest/as-code/git-sync/): scope, repository và quản lý đồng bộ.
- [Grafana — Git Sync provisioned dashboards](https://grafana.com/docs/grafana/latest/as-code/git-sync/provisioned-dashboards/): PR/preview/save workflow.
- [Grafana — Add non-provisioned resources](https://grafana.com/docs/grafana/latest/as-code/git-sync/add-resources/): copy/migrate UID và các loại tài nguyên Git Sync hỗ trợ.
- [Grafana — Git Sync repositories](https://grafana.com/docs/grafana/latest/as-code/git-sync/use-git-sync/): folder metadata và ổn định UID.
- [Grafana — Set up Git Sync](https://grafana.com/docs/grafana/latest/as-code/git-sync/git-sync-setup/): provider, branch, path, quyền.
- [Grafana — Dashboard HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/): v1/v2 và metadata.name.
- [Grafana — HTTP API overview](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/): migration API cũ/mới.
- [Grafana — Foundation SDK](https://grafana.com/docs/grafana/latest/as-code/foundation-sdk/): typed dashboard code.
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/): data source UIDs và quyền.

Các ví dụ về UIDs, hostnames, YAML/JSON và queries trong bài chỉ là dữ liệu lab. Phải export và validate theo Grafana release/edition đích; không copy nguyên config ví dụ vào production.

## 40. Tổng kết

Để **đưa cấu hình dashboard Grafana vào Git với biến môi trường và ánh xạ UID phù hợp**, cần phân biệt **dashboard definitions**, **YAML provisioning**, **OS environment variables**, **Grafana dashboard variables** và **secret management**. Với các Grafana instances độc lập, giữ dashboard và datasource UIDs logic nhất quán, đồng thời inject URLs/credentials qua YAML provisioning là giải pháp đơn giản. Khi UIDs thật khác nhau, dùng manifest và schema-aware mapping trong CI, tuyệt đối không giả định Grafana tự thay `${ENV_VAR}` trong dashboard JSON hoặc replace mù làm hỏng `${service}` và `$__rate_interval`.

UID contract còn liên quan đến **folder permissions, dashboard links, Loki Derived fields, Tempo Trace to logs/metrics, library references** và hành trình điều tra **metrics → logs → traces**. Chọn một manager chính cho mỗi dashboard và nhớ Git Sync hiện chỉ quản lý dashboards/folders. Deployment chỉ được coi hoàn tất khi **readback đúng UIDs, queries, permissions và links**, có thể nhận biết drift và phục hồi release trước khi gặp sự cố.
