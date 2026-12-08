# Quản lý nguồn dữ liệu và dashboard qua provisioning

## 1. Vì sao cần quản lý Grafana bằng mã?

Trong chương **Dashboard bằng mã** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard để truy vấn và trực quan hóa metrics, logs và traces từ **Prometheus**, **Loki**, **Tempo** hoặc datasource tương thích. Khi hệ thống có nhiều môi trường, nhiều nhóm vận hành và nhiều bản Grafana, thao tác tạo datasource/panel bằng tay rất dễ tạo ra khác biệt cấu hình: một dashboard trỏ sai Prometheus, một panel dùng datasource đã đổi tên hoặc dashboard production bị chỉnh mà không có review.

**Provisioning** cho phép Grafana đọc cấu hình từ tệp do tổ chức quản lý, thay vì coi thao tác trên giao diện là nguồn chân lý duy nhất. Phạm vi quan trọng của bài này gồm hai lớp:

- **Datasource provisioning:** khai báo kết nối như Prometheus, Loki, Tempo cùng UID, URL, tổ chức, tùy chọn xác thực và thuộc tính cho phép sửa.
- **Dashboard provisioning:** khai báo provider đọc các tệp JSON dashboard từ đường dẫn xác định, đặt chúng vào thư mục Grafana và đồng bộ khi tệp thay đổi theo cơ chế/chu kỳ phù hợp.

Cùng với Git, quy trình này giúp review, tái tạo staging, kiểm soát rollout, rollback và giải thích thay đổi. Tuy nhiên, provisioning chỉ định **cấu hình Grafana**, không tự tạo Prometheus/Loki/Tempo, không bảo đảm dữ liệu đang được ingest và không tự kiểm thử tính đúng đắn của PromQL/LogQL/TraceQL.

**Sau bài học, người học có thể:**

1. Phân biệt provisioning bằng tệp với dashboard chỉnh qua UI, HTTP API, Terraform và Git Sync/Operator.
2. Chuẩn bị cấu trúc thư mục cho datasource YAML, dashboard provider YAML và dashboard JSON.
3. Viết cấu hình mẫu với UID ổn định, URL, folder, update interval và các cờ bảo vệ.
4. Tham chiếu datasource bằng UID trong JSON để tránh phụ thuộc tên hiển thị.
5. Quản lý credentials qua biến môi trường/secret store thay vì commit vào Git.
6. Hiểu việc Grafana đồng bộ, cập nhật, xóa và ghi đè thay đổi UI.
7. Triển khai, xác minh, phát hiện drift, rollback và điều tra lỗi provisioning.
8. Thiết kế checklist kiểm thử cho dashboards đa nguồn Prometheus/Loki/Tempo.

> **Nguyên tắc:** Git chứa cấu hình được phê duyệt; Grafana đọc cấu hình đó; kết quả trên dashboard phải được kiểm tra bằng query thực và quyền truy cập thực. “Có trong Git” không đồng nghĩa “đã được Grafana nạp thành công”.

## 2. Các phương pháp quản lý dashboard: chọn đúng công cụ

### 2.1. Provisioning bằng tệp

Grafana có cơ chế **file provisioning**: đặt các tệp YAML vào thư mục provisioning và dashboard JSON vào thư mục được provider chỉ định. Grafana xử lý cấu hình khi khởi động; với dashboard providers loại file, Grafana còn có cơ chế kiểm tra thay đổi của dashboard JSON theo `updateIntervalSeconds`.

Sơ đồ minh họa:

~~~mermaid
flowchart LR
  A[Git repository] --> B[Code review và CI]
  B --> C[Deploy cấu hình/volumes]
  C --> D[Grafana provisioning: datasources YAML]
  C --> E[Grafana provisioning: dashboards providers YAML]
  E --> F[Dashboard JSON directory]
  D --> G[Grafana instance]
  F --> G
  G --> H[Prometheus/Loki/Tempo data sources]
  G --> I[Dashboards người dùng thấy]
~~~

Tệp YAML provider **không phải** dashboard. Nó cho Grafana biết ở đâu tìm dashboard JSON và đồng bộ vào folder nào. Datasource YAML **không phải** tệp cấu hình server Prometheus; nó khai báo một đối tượng datasource trong Grafana.

### 2.2. So với các cách khác

| Cách quản lý | Nguồn cấu hình | Điểm mạnh | Lưu ý |
| --- | --- | --- | --- |
| ClickOps/UI | Thay đổi trực tiếp trong Grafana | Thử nghiệm nhanh | Dễ drift, khó review hoặc tái tạo |
| File provisioning | YAML + dashboard JSON được mount | Dễ version control, phù hợp một hoặc nhiều Grafana instances | Cần deploy file/mount; một số thay đổi cần reload/restart |
| Grafana HTTP API | Client gọi API | Tự động hóa thao tác động | Cần token, permissions và logic cập nhật/xung đột |
| Terraform Grafana provider | HCL + Terraform state | Tích hợp IaC và dependency graph | Cần quản lý state và provider/version |
| Grafana Operator/Kubernetes | Kubernetes custom resources | Phù hợp GitOps/Kubernetes | Phụ thuộc operator, CRD và reconciliation |
| Git Sync / tính năng liên quan | Nguồn Git qua chức năng Grafana tương ứng | Tích hợp Git sâu hơn khi phiên bản hỗ trợ | Không đồng nghĩa với file provisioning; kiểm tra tính sẵn có/version |

**Không trộn hai bộ điều khiển cho cùng đối tượng khi chưa có quy ước sở hữu.** Ví dụ một dashboard vừa được file provisioning quản lý vừa có Terraform resource cùng UID có thể gây tranh chấp và drift.

### 2.3. Phạm vi provisioning trong bài

Bài tập trung vào:

- `provisioning/datasources/*.yml`.
- `provisioning/dashboards/*.yml`.
- Các tệp dashboard JSON đặt ở đường dẫn do provider khai báo.

Alerting provisioning, plugin provisioning, contact points và các cấu hình khác có lifecycle/API riêng; không tự cho rằng YAML dashboard có thể thay thế provisioning của Alerting.

## 3. Từ Git đến Grafana: cấu trúc và vòng đời

### 3.1. Một repository gợi ý

~~~text
observability-config/
├── compose.yaml
├── prometheus.yml                  # Chỉ để minh họa lab
└── grafana/
    ├── provisioning/
    │   ├── datasources/
    │   │   └── observability.yml
    │   └── dashboards/
    │       └── applications.yml
    └── dashboards/
        └── applications/
            ├── checkout-overview.json
            └── inventory-overview.json
~~~

Khi chạy Grafana trong container, đường dẫn bên trong container cần khớp với các thư mục mount. Ví dụ convention thông dụng:

- `/etc/grafana/provisioning/datasources` cho datasource YAML.
- `/etc/grafana/provisioning/dashboards` cho dashboard provider YAML.
- `/var/lib/grafana/dashboards/applications` cho dashboard JSON (đường dẫn tự chọn và khai báo trong provider).

Không đọc từ thư mục JSON nào nếu provider không chỉ tới đó. Một dashboard JSON tồn tại trong repository nhưng không được mount hoặc không được provider tham chiếu sẽ không tự xuất hiện trong Grafana.

### 3.2. Ba lớp cần khớp đường dẫn

| Lớp | Nguồn | Điều cần xác minh |
| --- | --- | --- |
| Git/working copy | `grafana/provisioning/...` và `grafana/dashboards/...` | Tệp được commit, đúng chữ hoa/thường |
| Container/host | Bind mount, ConfigMap, volume hoặc artifact | Các tệp nhìn thấy từ nơi Grafana chạy |
| Grafana provider | `options.path` tới thư mục dashboard JSON | Đường dẫn này tồn tại và đọc được |

Ở Linux/container, `Applications` và `applications` là hai đường dẫn khác nhau. Khi deploy Kubernetes ConfigMap hoặc mount qua cơ chế cập nhật atomically, file-watch events có thể khác mount local; chu kỳ polling nên được thiết lập có chủ đích.

### 3.3. Cái gì được đồng bộ lúc nào?

- **Datasource provisioning:** Grafana đọc cấu hình khi khởi động; muốn áp dụng thay đổi sau đó cần cơ chế reload provisioning được phiên bản/cấu hình cho phép hoặc restart có kiểm soát. Không mặc định datasource YAML được hot-reload chỉ vì volume vừa đổi.
- **Dashboard provider configuration:** Grafana đọc provider YAML khi provisioning được load/reload; thay đổi provider path/folder/các cờ có thể cần reload/restart.
- **Dashboard JSON từ file provider:** Grafana kiểm tra thay đổi theo `updateIntervalSeconds` và đồng bộ dashboards tương ứng. Điều này không có nghĩa mọi file mount đều phát hiện đồng thời hoặc tức thì.
- **Dữ liệu metrics/logs/traces:** vòng đời ingest/retention riêng; provisioning không bảo đảm datasource đang trả dữ liệu.

Phân biệt hai câu hỏi: **config đã được nạp chưa?** và **query của dashboard có trả dữ liệu đúng không?**. Cần kiểm tra riêng.

## 4. Khai báo datasource provisioning bằng YAML

### 4.1. Tệp mẫu cho Prometheus, Loki và Tempo

Ví dụ tệp `grafana/provisioning/datasources/observability.yml`:

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus / Main
    uid: prom-main
    type: prometheus
    access: proxy
    orgId: 1
    url: http://prometheus:9090
    isDefault: true
    editable: false
    version: 1
    jsonData:
      httpMethod: POST
      timeInterval: 15s

  - name: Loki / Main
    uid: loki-main
    type: loki
    access: proxy
    orgId: 1
    url: http://loki:3100
    isDefault: false
    editable: false
    version: 1

  - name: Tempo / Main
    uid: tempo-main
    type: tempo
    access: proxy
    orgId: 1
    url: http://tempo:3200
    isDefault: false
    editable: false
    version: 1
~~~

Các URL là **tên service nội bộ giả định** của mạng Docker/Kubernetes; không phải endpoint tự tồn tại. Để thử được, Prometheus, Loki và Tempo phải chạy ở những địa chỉ tương ứng hoặc URL cần được đổi thành địa chỉ thật mà Grafana server có thể truy cập.

### 4.2. Ý nghĩa các trường quan trọng

| Trường | Ý nghĩa | Lỗi thường gặp |
| --- | --- | --- |
| `apiVersion: 1` | Phiên bản định dạng provisioning | Nhầm với version của Grafana/image |
| `name` | Tên datasource hiển thị | Dùng tên làm định danh duy nhất trong dashboard |
| `uid` | Định danh datasource ổn định | UID thay đổi giữa môi trường hoặc sau recreate |
| `type` | Plugin/datasource type | Chọn sai `prometheus`, `loki`, `tempo` |
| `access: proxy` | Grafana server thực hiện request tới backend | Dùng URL `localhost` trỏ nhầm về container Grafana |
| `orgId` | Tổ chức nhận datasource | Nhầm tổ chức trong môi trường nhiều orgs |
| `url` | Endpoint backend từ nơi Grafana chạy | URL chỉ truy cập được từ máy người dùng |
| `isDefault` | Datasource mặc định của organization | Nhiều datasource cùng đặt default |
| `editable` | Cho phép sửa cấu hình qua UI hay không | Cho sửa và dẫn tới drift ngoài Git |
| `version` | Thứ tự cập nhật nhằm giảm rủi ro config cũ ghi đè config mới giữa instances | Không tăng version khi triển khai nhiều Grafana instances |
| `jsonData` | Thuộc tính thường không bí mật của plugin | Đặt password vào dữ liệu thường |
| `secureJsonData` | Thuộc tính nhạy cảm do Grafana lưu bảo vệ | Commit secret nguyên văn trong Git |

Không bắt buộc mọi datasource dùng cùng một số version. Nếu nhóm deploy nhiều Grafana instances, thiết kế phiên bản cấu hình nhất quán và cập nhật có thứ tự; trường `version` giúp Grafana tránh một số tình huống cấu hình cũ ghi đè mới, nhưng không thay thế orchestration/locking của quy trình deploy.

### 4.3. Định danh bằng UID, không dựa vào tên

Hai tên `Prometheus / Main` và `Metrics Production` có thể cùng trỏ một datasource theo mục đích sau một đợt đổi tên. Dashboard JSON dùng UID `prom-main` sẽ ổn định nếu quản trị giữ nguyên UID. Ngược lại, thay UID sẽ làm các panel/variables/links tham chiếu UID cũ bị lỗi hoặc không còn dữ liệu.

Thiết kế UID có nguyên tắc: ngắn, duy nhất trong Grafana organization, nhất quán giữa file provisioning và dashboard JSON. Khi một Grafana chứa nhiều môi trường/tenant, cân nhắc UID theo environment để không trộn dữ liệu; khi mỗi môi trường có Grafana instance riêng, có thể giữ cùng một UID logic và đổi URL tại deploy.

### 4.4. Default datasource và phạm vi

Chỉ đặt **một datasource mặc định có ý nghĩa** trong mỗi Grafana organization. Với dashboards có nhiều signal, panel nên tham chiếu datasource UID một cách tường minh để không vô tình dùng Prometheus cho query Loki/Tempo. Không dùng default datasource để che lỗi missing datasource UID trong JSON.

## 5. Secrets, xác thực và biến môi trường

### 5.1. Không commit credentials

Nếu Prometheus yêu cầu HTTP Basic Authentication, dùng biến môi trường được cấp qua secret store của deployment:

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus / Protected
    uid: prom-protected
    type: prometheus
    access: proxy
    url: https://metrics.example.invalid
    basicAuth: true
    basicAuthUser: $PROM_DS_USER
    secureJsonData:
      basicAuthPassword: $PROM_DS_PASSWORD
    editable: false
~~~

`example.invalid` là domain dành cho minh họa, không phải server thật. `$PROM_DS_USER` và `$PROM_DS_PASSWORD` phải được set trong **môi trường process Grafana khi provisioning chạy**, không phải chỉ có trong terminal của người deploy.

- Dùng Kubernetes Secret, secret manager hoặc cơ chế CI/CD secret injection.
- Không ghi token, password, HTTP headers bí mật vào YAML plaintext của Git.
- Giới hạn quyền đọc của mount và quyền trên Grafana organization/datasource.
- Không in secrets trong pipeline log, debug output, ticket hoặc screenshot.
- Xác minh datasource test connection sau khi deploy, không suy luận đã kết nối chỉ vì YAML hợp lệ.

### 5.2. Biến môi trường được thay vào lúc provisioning

Grafana hỗ trợ environment variable expansion trong file provisioning; cú pháp thường thấy là `$VARIABLE` hoặc `${VARIABLE}`. Khi value chứa ký tự `$` hoặc cần nội suy nhiều tầng, phải đối chiếu hướng dẫn expansion/escaping của đúng Grafana version, bởi một password có `$` có thể bị xử lý ngoài dự kiến. Tránh tự viết thủ tục replace secrets vào file rồi commit kết quả.

Không nhầm cú pháp Grafana provisioning variables với dashboard template variables như `$service` và Prometheus macros như `$__rate_interval`. Chúng thuộc **những giai đoạn xử lý khác nhau**.

### 5.3. SecureJsonData và quyền thực tế

`secureJsonData` bảo vệ cách lưu một số thuộc tính bí mật bên trong Grafana; nó **không làm cho tệp YAML chứa secret literal trở nên an toàn**. Khi file provision được mount, mọi người có quyền đọc file vẫn có thể xem giá trị literal hoặc placeholder. Dùng biến môi trường/secret mount với phân quyền thích hợp.

Datasource kết nối thành công không tự đảm bảo người dùng có quyền sử dụng datasource đó. Với Grafana RBAC/Enterprise/organization và hệ thống backend multi-tenancy, cần kiểm tra cả quyền datasource trong Grafana, credentials tới backend và ranh giới tenant.

## 6. Dashboard provider: ánh xạ tệp JSON vào Grafana

### 6.1. YAML cho dashboard file provisioning

Ví dụ `grafana/provisioning/dashboards/applications.yml`:

~~~yaml
apiVersion: 1

providers:
  - name: applications-from-git
    orgId: 1
    type: file
    folder: Applications
    disableDeletion: false
    updateIntervalSeconds: 30
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards/applications
      foldersFromFilesStructure: false
~~~

Ý nghĩa:

- `name`: tên provider, giúp xác định nguồn đồng bộ; cần duy nhất trong phạm vi phù hợp.
- `orgId`: organization đích.
- `type: file`: đọc dashboard JSON từ thư mục.
- `folder`: đặt dashboards vào một folder trong Grafana, tạo nếu chưa có theo hành vi provisioning.
- `disableDeletion: false`: khi dashboard JSON bị bỏ khỏi thư mục provisioned và Grafana đồng bộ, dashboard liên quan có thể bị xóa khỏi DB. Đây là thao tác **cần chủ đích**.
- `updateIntervalSeconds: 30`: yêu cầu Grafana kiểm tra thay đổi theo chu kỳ 30 giây; độ trễ thực tế phụ thuộc hệ thống.
- `allowUiUpdates: false`: người dùng không nên chỉnh dashboard được Git sở hữu qua UI rồi mong lưu vĩnh viễn.
- `options.path`: đường dẫn **bên trong môi trường chạy Grafana**, không phải đường dẫn tuyệt đối trên máy phát triển.
- `foldersFromFilesStructure: false`: tổ chức folder theo `folder` của provider, thay vì tự lấy cấu trúc folder từ filesystem.

### 6.2. Vì sao dùng polling 30 giây?

Tùy Grafana version, giá trị `updateIntervalSeconds` ngắn có thể sử dụng filesystem watch events, trong khi giá trị dài hơn dùng polling. Trong container, Kubernetes ConfigMap/symlink hoặc một số loại bind mount không phải lúc nào cũng phát sinh file-watch events như mong đợi. Chọn 30 giây là **giá trị lab dễ quan sát**, không phải chuẩn production; xác minh behavior của phiên bản và storage mount được triển khai.

### 6.3. folder, folderUid và cấu trúc thư mục

Provider thường hỗ trợ `folder` (tên hiển thị) hoặc `folderUid` (UID folder) theo phiên bản/cấu hình. Đừng dùng cả hai theo giả định chúng luôn tương thích; chọn phương án phù hợp tài liệu đúng phiên bản. Nếu dùng `foldersFromFilesStructure: true`, cần xem các ràng buộc về `folder`/`folderUid` vì folder sẽ được suy từ filesystem.

Dashboard có UID riêng, **folder cũng có thể có UID riêng**, và datasource có UID riêng: ba loại UID này không được thay thế cho nhau. Đặt dashboard vào folder không biến folder thành một datasource.

### 6.4. Chỉnh sửa qua UI có bền không?

Khi dashboard JSON được file provisioning quản lý, **tệp provisioning vẫn là nguồn chân lý**. Với `allowUiUpdates: true`, Grafana có thể cho phép lưu sửa đổi vào database, nhưng **không ghi ngược vào tệp JSON**; khi tệp được provision lại, nội dung từ file có thể ghi đè thay đổi UI, dù trường `version` trong JSON cao/thấp hơn. Với `allowUiUpdates: false`, giữ kỷ luật thay đổi qua Git và CI/CD.

Quy trình an toàn: nếu phát hiện lỗi trong UI, sửa dashboard JSON trong repository, tạo pull request, review, deploy và xác minh — không coi việc bấm Save trong UI là cách phát hành lâu dài.

## 7. Dashboard JSON: tham chiếu datasource theo UID

### 7.1. Dashboard JSON và provider YAML là hai tệp khác nhau

Dashboard JSON lưu title, UID, panels, queries, field options, variables và layout. Provider YAML chỉ xác định cách Grafana đọc JSON đó. Một dashboard không “tự động biết” Prometheus là gì nếu query/panel/datasource reference không khớp với cấu hình.

Ví dụ tệp `grafana/dashboards/applications/checkout-overview.json`:

~~~json
{
  "uid": "checkout-overview",
  "title": "Checkout / Overview",
  "tags": ["git-managed", "checkout"],
  "timezone": "browser",
  "schemaVersion": 40,
  "version": 1,
  "refresh": "30s",
  "time": {
    "from": "now-6h",
    "to": "now"
  },
  "templating": {
    "list": []
  },
  "panels": [
    {
      "id": 1,
      "title": "Prometheus scrape health (lab)",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prom-main"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "up{job=\"prometheus\"}",
          "datasource": {
            "type": "prometheus",
            "uid": "prom-main"
          }
        }
      ],
      "gridPos": {
        "h": 8,
        "w": 24,
        "x": 0,
        "y": 0
      },
      "fieldConfig": {
        "defaults": {
          "unit": "none"
        },
        "overrides": []
      },
      "options": {
        "legend": {
          "displayMode": "list",
          "placement": "bottom"
        },
        "tooltip": {
          "mode": "single"
        }
      }
    }
  ]
}
~~~

Đây là **JSON tối giản dùng cho lab**, không phải định dạng bắt buộc ổn định cho mọi Grafana version. `schemaVersion`, panel `options` và datasource reference có thể thay đổi. Cách đáng tin cậy cho production là **tạo/export một dashboard từ đúng Grafana version đích**, đưa vào Git, chuẩn hóa UID/datasource references rồi kiểm tra lại sau import/provisioning.

### 7.2. Điểm cần đối chiếu

| Chỗ trong JSON | Giá trị | Đối chiếu với |
| --- | --- | --- |
| `uid` của dashboard | `checkout-overview` | Phải duy nhất trong tổ chức, ổn định giữa các lần đồng bộ |
| `title` | Checkout / Overview | Tên hiển thị, không phải khóa API duy nhất |
| `panels[].datasource.uid` | `prom-main` | `datasources[].uid` trong datasource YAML |
| `targets[].datasource.uid` | `prom-main` | Datasource của query target, tránh kế thừa sai |
| `targets[].expr` | `up{job="prometheus"}` | Metric thực sự có trong Prometheus |
| `time` | Last 6 hours | Chỉ default khi mở; người xem có thể đổi time picker |
| `schemaVersion` | 40 trong ví dụ | Export hợp lệ theo Grafana version triển khai |

Nếu UID datasource trong YAML là `prom-main` nhưng JSON trỏ `prom-prod`, panel có thể báo “Data source not found” hoặc không thực hiện query. **Đổi name mà giữ UID** thường ít gây gián đoạn hơn đổi UID đang có nhiều references.

### 7.3. Thêm panel cho Loki hoặc Tempo

Khi phát triển dashboard, có thể thêm panel Logs dùng datasource `loki-main` hoặc data links tới Tempo `tempo-main` nếu backend đã cấu hình. Không copy nguyên query PromQL vào datasource Loki; mỗi datasource có editor và query model khác nhau.

Ví dụ ý tưởng:

- Metrics panel: datasource UID `prom-main`, PromQL `sum(rate(http_requests_total{service="checkout"}[5m]))`.
- Logs panel: datasource UID `loki-main`, LogQL `{service_name="checkout"} |= "ERROR"`.
- Trace lookup: Tempo datasource UID `tempo-main` được dùng khi click trace ID/link; TraceQL là ngôn ngữ truy vấn cho trace search.

Để publish dashboard đa tín hiệu, kiểm tra **từng panel, target, variable query, annotation query và data link**, vì chúng có thể chứa datasource references ngoài trường datasource cấp panel.

### 7.4. Không để các trường database-only quyết định định danh

Trong JSON dashboard import/export, `id` có thể là database ID phụ thuộc instance. Đừng lấy database ID làm khóa ổn định xuyên môi trường. **Dashboard UID** là định danh thích hợp hơn cho URLs, links và provisioning. Với việc export từ UI/API, xem và làm sạch các trường đặc thù instance theo quy ước, không xóa bừa các trường mà schema của phiên bản vẫn cần.

## 8. Lab tối thiểu: Grafana + Prometheus tự scrape

### 8.1. Mục đích và điều kiện

Lab này cho phép kiểm tra đường **Git/files → provisioning → datasource Prometheus → dashboard panel** mà không cần ứng dụng checkout thật. Panel ở phần 7 query `up{job="prometheus"}` để xác minh datasource hoạt động. Các datasource Loki/Tempo trong ví dụ phần 4 sẽ **không kết nối được** nếu bạn không triển khai riêng hai dịch vụ này; không đánh dấu chúng PASS chỉ vì được provision.

Các mẫu lệnh là hướng dẫn thực hành, **không phải kết quả đã chạy trong bài viết**. Thay image tags bằng phiên bản được tổ chức kiểm thử; không tự dùng `latest` trong production.

### 8.2. Tệp Compose minh họa

Tại `observability-config/compose.yaml`:

~~~yaml
services:
  prometheus:
    image: prom/prometheus:v3.5.0
    command:
      - --config.file=/etc/prometheus/prometheus.yml
    ports:
      - "9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro

  grafana:
    image: grafana/grafana:12.0.0
    depends_on:
      - prometheus
    ports:
      - "3000:3000"
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_ADMIN_PASSWORD:?set-GRAFANA_ADMIN_PASSWORD}
    volumes:
      - ./grafana/provisioning:/etc/grafana/provisioning:ro
      - ./grafana/dashboards:/var/lib/grafana/dashboards:ro
~~~

Các tag hình ảnh ở đây là ví dụ phiên bản cố định, không phải cam kết tương thích mọi máy hoặc đã được kéo/kiểm thử. Không đưa mật khẩu admin vào Git; `GRAFANA_ADMIN_PASSWORD` phải được thiết lập qua môi trường local/secret manager. Tránh công khai cổng này trên Internet khi chưa có reverse proxy/auth và policy phù hợp.

### 8.3. Tệp Prometheus chỉ dùng cho lab

Tại `observability-config/prometheus.yml`:

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets:
          - prometheus:9090
~~~

Prometheus tự scrape exporter/metrics endpoint của chính nó; trong query, label `job` dự kiến là `prometheus`. Đây là nguồn metric đơn giản để chứng minh datasource kết nối thành công; không dùng nó làm bằng chứng service checkout có telemetry.

### 8.4. Những file Grafana cần đặt đúng vị trí

- `grafana/provisioning/datasources/observability.yml`: dùng phần 4, hoặc với lab tối giản giữ riêng datasource Prometheus.
- `grafana/provisioning/dashboards/applications.yml`: dùng phần 6.
- `grafana/dashboards/applications/checkout-overview.json`: dùng phần 7.

**Điều kiện quan trọng:** khi giữ cả ba datasource Prometheus/Loki/Tempo trong lab nhưng chỉ có Prometheus service, Grafana vẫn có thể tạo đối tượng Loki/Tempo, nhưng kết nối sẽ thất bại. Chỉ yêu cầu **Prometheus = PASS** trong lab tối giản. Muốn kiểm tra cả ba, cần triển khai backend tương ứng và phát dữ liệu hợp lệ.

### 8.5. Khởi động và xác minh

Sau khi có đủ các tệp theo mô tả và secret local, có thể dùng:

~~~powershell
docker compose -f compose.yaml up -d
docker compose -f compose.yaml logs --tail 80 grafana
docker compose -f compose.yaml ps
~~~

Không chạy câu lệnh này trong production nếu chưa review Compose/ports/volumes và ảnh hưởng tài nguyên. Nếu cần xác nhận Compose interpolation, dùng cơ chế validate của Docker Compose nhưng tránh đăng output chứa secrets lên issue/chat.

Sau khi các container sẵn sàng:

1. Mở Grafana ở `http://localhost:3000` từ máy host chạy Compose.
2. Đăng nhập bằng account lab được cấu hình.
3. Mở Data sources, xác minh `Prometheus / Main` có UID `prom-main`.
4. Kiểm tra connection tới URL `http://prometheus:9090` từ container Grafana (không dùng localhost:9090 làm server URL trong container).
5. Mở dashboard trong folder **Applications** có UID `checkout-overview`.
6. Xem panel “Prometheus scrape health (lab)” trả `up{job="prometheus"} = 1` sau khi có scrape thành công.
7. Kiểm tra legend, time range, datasource reference và query bằng Query Inspector.
8. Nếu `up` rỗng hoặc bằng 0, kiểm tra Prometheus target status, scrape interval, network, query labels trước khi sửa dashboard JSON.

**PASS của lab** là datasource UID đúng, JSON nạp đúng và Prometheus query thật có dữ liệu. Đây **chưa phải PASS của Loki/Tempo hoặc dashboard checkout business metrics**.

### 8.6. Thử đồng bộ thay đổi

Để kiểm tra provisioning thực sự đồng bộ từ file:

1. Tạo commit hoặc sửa tạm trong working copy của lab: đổi JSON `title` từ “Checkout / Overview” thành “Checkout / Overview — Lab”.
2. Để `uid` không đổi, giữ dashboard trong cùng folder/provider.
3. Chờ chu kỳ sync dự kiến của `updateIntervalSeconds: 30` và reload giao diện nếu cần.
4. Xác minh title thay đổi, query/datasource UID vẫn giữ.
5. Khôi phục title bằng tệp JSON trong Git và xem dashboard quay lại sau đồng bộ.

Nếu title không cập nhật, kiểm tra mount có reflect file change không, provider path, Grafana logs, permission và cơ chế polling. **Không sửa dashboard trên UI rồi lấy đó làm bằng chứng file provisioning đã hoạt động.**

## 9. Quy trình GitOps/CI cho dashboard provisioning

### 9.1. Quy trình đề xuất

~~~mermaid
flowchart TD
  A[Đề xuất sửa datasource/dashboard] --> B[Pull request]
  B --> C[Kiểm tra YAML/JSON, UID và secrets]
  C --> D{Validation PASS?}
  D -- Không --> E[Trả PR để sửa]
  D -- Có --> F[Code review + approval]
  F --> G[Deploy staging configs]
  G --> H[Đọc logs provisioning và test panels]
  H --> I{Staging PASS?}
  I -- Không --> J[Fix/revert commit, kiểm tra lại]
  I -- Có --> K[Promote commit tới production]
  K --> L[Verify datasource health, dashboards và permissions]
~~~

### 9.2. Bước kiểm tra tĩnh trong CI

Trước khi provision, CI có thể kiểm tra:

- YAML parse hợp lệ và có đúng `apiVersion`/keys cần thiết.
- Dashboard JSON parse được; không có tệp trống/trùng UID.
- Datasource UIDs không bị trùng trong cùng organization.
- Dashboard references đến datasource UID đã được provision hoặc có chính sách quản lý bên ngoài.
- Dashboards không chứa localhost của máy phát triển, credential, token hoặc endpoint staging ngoài ý muốn.
- Không có dashboard JSON thiếu title/uid hoặc trùng panel `id` trong cùng dashboard.
- Những thay đổi `disableDeletion`, `prune`, `deleteDatasources` phải được review kỹ.
- Version/image tags và plugin types tương thích phiên bản staging.

Ví dụ các công cụ kiểm tra JSON/YAML:

~~~bash
jq -e . grafana/dashboards/applications/checkout-overview.json
yq e '.' grafana/provisioning/datasources/observability.yml
yq e '.' grafana/provisioning/dashboards/applications.yml
~~~

`jq` và `yq` là công cụ ngoài tùy chọn, không phải yêu cầu Grafana. Các lệnh trên chỉ kiểm tra cú pháp cơ bản; **không chứng minh** Grafana chấp nhận schema hoặc query trả dữ liệu. CI thực tế nên bổ sung test theo phiên bản Grafana đang deploy.

### 9.3. Staging trước production

Bài kiểm thử tối thiểu trên staging:

1. Start/reload Grafana với provisioning files mới.
2. Kiểm tra startup/provisioning logs không có error.
3. Datasource list có đúng UID/type/URL/org, credential được inject.
4. Dashboard title/UID/folder/panels xuất hiện.
5. Query Prometheus trả time series; nếu tích hợp Loki/Tempo, kiểm tra query/trace lookup thật.
6. Dashboard variables chọn đúng service, environment và cluster.
7. Data links/exemplars/trace-to-logs trỏ đúng datasource UID và tenant.
8. Permissions cho Viewer/Editor/Admin đúng dự kiến; Viewer không có quyền sửa cấu hình.
9. Nếu môi trường staging có metrics giả lập, đối chiếu kết quả với fixture đã biết.

**Không promote chỉ vì CI lint xanh.** Cần xác minh hành vi Grafana sau provisioning và, với dashboard nghiệp vụ, tính đúng của query.

## 10. Tham chiếu datasource trong panels, variables, links và annotations

### 10.1. UID có thể xuất hiện ở nhiều nơi

Dashboard JSON không nhất thiết chỉ có một datasource reference. Các vị trí thường cần kiểm tra:

| Thành phần | Mục đích | Rủi ro nếu sai UID |
| --- | --- | --- |
| Panel `datasource` | Nguồn mặc định của panel | Panel không query được |
| Query target `datasource` | Nguồn của một query cụ thể | Mixed panel gửi query sai backend |
| Query variable | Lấy options từ datasource | Variable rỗng hoặc chọn sai service |
| Annotation query | Nạp event vào trục thời gian | Release marker không xuất hiện |
| Data link / derived field | Chuyển logs → traces/metrics | Mở sai Tempo/Loki hoặc sai tenant |
| Exemplar trace link | Metric point → trace | Không mở được trace ID |
| Transformation query references | Dùng kết quả từ targets/fields | Tham chiếu sai refId hoặc thiếu field |

Khi đổi UID datasource, hãy tìm mọi references thuộc dashboard do tổ chức sở hữu và cập nhật đồng bộ. Đừng chỉ sửa `panels[0].datasource.uid` rồi kết luận đã di chuyển xong dashboard.

### 10.2. Với variables và environments

Một dashboard checkout có thể dùng các variables `service`, `environment`, `cluster`. Query thực tế phụ thuộc datasource và các labels có trong metrics. Provisioning không tự đổi `service_name` thành `service` hay gán tenant Loki cho Prometheus.

Ví dụ PromQL dùng template variable trong panel:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
~~~

Đây là ví dụ chỉ khi datasource thật có metric/labels tương ứng. Với multi-value, chọn syntax phù hợp Grafana variable formatting và Prometheus regex selectors; không dùng y nguyên macro đó cho Loki/Tempo/SQL mà chưa kiểm chứng.

### 10.3. Không phụ thuộc default source ở dashboard đa tín hiệu

Nếu dashboard hiển thị Prometheus metrics và Loki logs, hãy gán UID cụ thể cho từng target hoặc component. `isDefault: true` chỉ giúp chọn nguồn mặc định; không làm một PromQL trở thành LogQL, không tự chuyển datasource theo visualization type.

## 11. Cập nhật, rollback và idempotency

### 11.1. Định danh ổn định là tiền đề

Khi Git có thay đổi query/title nhưng dashboard UID giữ nguyên, provisioning có thể cập nhật dashboard hiện có thay vì tạo dashboard trùng. Nếu UID bị đổi, Grafana có thể coi đó là một dashboard khác và lifecycle của dashboard cũ phụ thuộc tệp/provider/deletion settings.

Thực hành:

- Dashboard UID ổn định theo đối tượng logic, không lấy title làm UID.
- Datasource UID ổn định theo logical target.
- Folder/provider ownership nhất quán.
- Không khai báo hai JSON dashboards với cùng UID trong phạm vi Grafana organization.
- Không cho hai hệ thống IaC đồng thời sở hữu cùng một UID khi chưa có kế hoạch reconciliation.

### 11.2. Rollback qua Git

Một rollback cấu hình nên hoàn nguyên **các tệp được Git quản lý** về commit/version ổn định rồi deploy lại. Đối với datasource YAML, có thể cần reload/restart; dashboard JSON file provider có thể đồng bộ sau chu kỳ scan.

**Rollback dashboard query không rollback hệ thống dữ liệu nguồn.** Nếu Prometheus metric đã bị đổi tên, quay về dashboard JSON cũ chưa chắc khiến query cũ hoạt động. Lưu lại compatibility window giữa dashboards và telemetry schema.

### 11.3. Thứ tự thay đổi ít rủi ro

Nếu cần thay UID datasource:

1. Thêm datasource mới với UID mới, giữ datasource cũ trong giai đoạn chuyển tiếp.
2. Update dashboard JSON, variables, annotations và data links tham chiếu UID mới.
3. Deploy staging, kiểm tra query và quyền.
4. Promote production có kiểm soát; quan sát logs/health.
5. Chỉ xóa datasource cũ sau khi xác nhận không còn references và đã có phương án rollback.

Đừng xóa UID cũ trước rồi mới cập nhật dashboards; việc đó tạo gián đoạn không cần thiết.

## 12. Xóa tài nguyên, prune và nguy cơ mất dashboard

### 12.1. disableDeletion không phải “không bao giờ xóa”

Với `disableDeletion: false` trong dashboard provider, nếu file JSON bị xóa khỏi thư mục quản lý và Grafana đồng bộ, dashboard tương ứng có thể bị xóa khỏi database. Với `disableDeletion: true`, hành vi xóa theo việc mất source file được hạn chế theo ý nghĩa cờ, nhưng dashboard có thể trở thành đối tượng không còn được đồng bộ như mong muốn.

Đối với các tài nguyên quan trọng, review các PR xóa file như một **migration**:

- Dashboard có được người dùng/bookmark/alert link tham chiếu không?
- Có cần export/backup trước khi xóa không?
- UID còn được dùng trong runbook, incident template hoặc data links không?
- Có policy archive/deprecation trước khi delete không?

### 12.2. Data source deletion và prune

Datasource provisioning có những cơ chế như `deleteDatasources` hoặc `prune` tùy phiên bản để khai báo xóa hoặc dọn tài nguyên không còn được provision. Đây là thao tác có hậu quả: panel và alert có thể mất datasource reference.

Ví dụ đoạn YAML **chỉ minh họa**, **không chạy trên Grafana đang dùng dữ liệu thật nếu chưa review**:

~~~yaml
apiVersion: 1
deleteDatasources:
  - name: Old Prometheus
    orgId: 1
~~~

`prune: true` có thể làm Grafana xóa các datasource không còn trong file provisioning có liên quan theo semantics/version. Không bật prune một cách mù quáng trong môi trường có nhiều hệ thống cùng quản lý datasources. Kiểm tra behavior khi file provisioning bị xóa, bị lỗi mount hoặc đổi tên; hoạch định rollback và backup.

### 12.3. Phát hiện drift

Drift là sự khác biệt giữa trạng thái Grafana đang vận hành với cấu hình mong muốn trong Git. Nguồn drift có thể gồm:

- Ai đó chỉnh dashboard trên UI/HTTP API.
- Datasource URL/credentials bị đổi thủ công.
- ConfigMap/volume mount không phản ánh commit mới.
- Multiple Grafana instances chạy cấu hình/version khác nhau.
- Provisioning file không được nạp do lỗi parse hoặc permissions.
- Một Terraform/Operator khác ghi đè cùng resource.

Đối chiếu Git commit, file đang mount, Grafana logs, datasource list và dashboard JSON/UID trên server. Không xem Git là bằng chứng duy nhất về trạng thái thực tế.

## 13. Nhiều môi trường và nhiều Grafana instances

### 13.1. Hai mô hình thường gặp

**Mô hình A: Mỗi môi trường một Grafana riêng.** Giữ dashboard UID ổn định, dùng datasource UID logic giống nhau như `prom-main`, nhưng URL/credentials được cấu hình riêng ở staging và production. Ưu điểm: dễ promote JSON dashboard mà không sửa references.

**Mô hình B: Một Grafana cho nhiều môi trường.** Dùng datasource UIDs khác nhau như `prom-staging`/`prom-production` hoặc một datasource có data source-level multi-tenancy/labels rõ. Dashboard variables phải ràng buộc environment và tenant đúng cách; tránh truy vấn chéo production/staging ngoài ý muốn.

Không có mô hình nào tự động an toàn: phải kiểm tra quyền Grafana, credentials backend, datasource tenant và dashboard query selectors.

### 13.2. Nhiều Grafana instances dùng chung database

Các instances cùng một Grafana database có thể chạy với cấu hình provisioning không giống nhau trong rolling upgrade. Với datasource provisioning, `version` giúp giảm một số trường hợp phiên bản cấu hình cũ ghi đè mới. Tuy nhiên, deploy cần nhất quán; không để nhiều instances tạo/cập nhật cùng UID dưới hai bộ cấu hình trái ngược lâu dài.

### 13.3. Đảm bảo URL được nhìn từ server

Đối với server-side proxy datasource, `localhost` trong Grafana container có nghĩa là **chính container Grafana**, không phải máy host hoặc container Prometheus. Với Compose, dùng service DNS như `http://prometheus:9090`; với Kubernetes, dùng DNS Service phù hợp namespace/cluster. Kiểm tra DNS/network policy/TLS/credentials theo kiến trúc thực tế.

### 13.4. Tài nguyên và permission khi mount

- Mount các tệp provisioning read-only khi không cần Grafana ghi.
- Đảm bảo user chạy Grafana có quyền đọc directories, JSON và YAML.
- Kiểm tra volume mount vào đúng path, không bị mount rỗng che mất file gốc.
- Không ghi API tokens/password dạng plaintext vào dashboard JSON.
- Giữ cấu hình có thể tái tạo trên nhiều nodes; tránh chỉ copy thủ công lên một instance.
- Khi thay file atomically/symlink, kiểm tra watcher/polling và log sau cập nhật.

## 14. Khi provisioning không hoạt động: khoanh vùng theo tầng

### 14.1. Bảng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Kiểm tra trước khi sửa |
| --- | --- | --- |
| Grafana khởi động nhưng không có datasource | YAML không được mount/không nằm dưới `provisioning/datasources`, parse lỗi, org không đúng | Xem path bên trong container, Grafana startup logs, YAML syntax |
| Data source tồn tại nhưng không truy vấn được | Backend URL sai, DNS/TLS/credentials lỗi, tenant mismatch | Kiểm tra server-side network, connection test, backend health |
| Data source có UID khác dự kiến | File provisioning dùng UID khác hoặc đối tượng được tạo thủ công | Đối chiếu Grafana datasource UID với YAML và JSON |
| Data source đặt URL `localhost` trong container | Localhost trỏ về Grafana container | Đổi sang DNS service/endpoint reachable từ Grafana |
| API/status 401 hoặc 403 | Credentials và quyền trên Grafana/backend không đủ | Kiểm tra RBAC, token scope, backend auth; không xuất secrets |
| Datasource dùng secret nhưng vẫn báo auth fail | Env var chưa có lúc process khởi động, expansion/escaping sai | Kiểm tra secret injection và logs an toàn, restart/reload theo phiên bản |
| Có datasource nhưng không có dashboard | Provider YAML sai path, thư mục JSON không được mount | Kiểm tra `options.path` và permissions |
| Dashboard được import vào sai folder | `folder`/`folderUid` hoặc `foldersFromFilesStructure` khác mong đợi | Kiểm tra provider settings đã load và folder UID |
| Dashboard hiện nhưng panel “Data source not found” | UID datasource trong JSON khác `datasources[].uid` | So từng panel, target và variable query |
| PromQL trống dù datasource health PASS | Metric/labels/time range không có dữ liệu, scrape lỗi | Mở Explore, query `up` và metric thật, kiểm tra Query Inspector |
| Logs panel không trả dữ liệu | Loki không ingest, selector label sai, tenant/token sai | Explore Loki, chọn stream labels, xem pipeline/retention |
| Tempo trace link lỗi | Datasource UID, trace ID hoặc mapping không đúng | Tra trace ID trực tiếp với đúng tenant và Tempo datasource |
| Sửa JSON nhưng Grafana không đổi | Mount chưa reflect, provider chưa reload, file watch/polling chưa chạy | Kiểm tra file bên trong container, `updateIntervalSeconds` và logs |
| Sửa provider YAML nhưng dashboard vẫn theo path cũ | Provider config chưa reload/restart | Áp dụng reload/restart có kiểm soát, xác minh sau thay đổi |
| Sửa UI rồi tự trở về giá trị cũ | File provisioning là nguồn chân lý | Sửa JSON trong Git và redeploy |
| Dashboard biến mất sau deploy | File bị xóa/đổi UID hoặc `disableDeletion: false` | Kiểm tra diff, provider path, backups và deletion policy |
| Datasource biến mất bất ngờ | Có `deleteDatasources`/`prune` hoặc config khác cùng ownership | Review PR, nguồn provisioning khác, audit và rollback plan |
| Dashboard có hai bản gần giống | UID thay đổi hoặc có import thủ công khác | So UID/title, tìm owner, chọn nguồn chân lý |
| Một Grafana node đúng, node khác sai | Rolling upgrade hoặc file mount/config khác giữa replicas | So commit/config hash, Grafana version và provisioning logs theo node |
| Dashboard JSON parse được nhưng panel không hiện đúng | JSON schema/plugin version không tương thích | Export lại từ phiên bản đích, xem Grafana logs và panel configuration |
| Template variable hiển thị service khác | Variable datasource/label selector hoặc All filter sai | Query Inspector; kiểm tra datasource UID và scope |
| Environment production hiển thị staging data | Datasource URL/tenant/variables sai | Xem URL, backend identity và labels; coi đây là lỗi phân quyền/scope nghiêm trọng |

### 14.2. Quy trình chẩn đoán ít sửa đổi nhất

~~~mermaid
flowchart TD
  A[Dashboard hoặc datasource lỗi] --> B{File có ở đúng đường dẫn bên trong Grafana?}
  B -- Không --> C[Kiểm tra mount, path, permission và deployment artifact]
  B -- Có --> D{Grafana logs có báo provisioning lỗi?}
  D -- Có --> E[Sửa YAML/JSON/schema/plugin và reload an toàn]
  D -- Không --> F{Datasource UID, type, URL và org đúng?}
  F -- Không --> G[Sửa datasource provisioning; kiểm tra references]
  F -- Có --> H{Backend trả dữ liệu thật trong Explore?}
  H -- Không --> I[Kiểm tra DNS, auth, tenant, scrape/ingest và query]
  H -- Có --> J[Kiểm tra dashboard JSON panels, targets, variables, links]
  J --> K[So với Git commit, xác minh lại trong staging]
  C --> K
  E --> K
  G --> K
  I --> K
~~~

### 14.3. Log và trạng thái cần lưu

Đối với lỗi provisioning, báo cáo nên chứa:

- Commit SHA/release của cấu hình Grafana.
- Grafana version, deployment instance và namespace/organization.
- Đường dẫn file YAML/JSON **bên trong nơi Grafana chạy**.
- Tên provider, dashboard UID, datasource UID và folder.
- Error messages có liên quan từ provisioning logs, đã lược bỏ secrets.
- Thời điểm deploy, restart/reload và thời điểm dashboard được kiểm tra.
- Query kiểm thử + kết quả từ Explore/Query Inspector.
- So sánh với trạng thái staging/commit trước đó.

Tránh đăng toàn bộ output môi trường, container env hoặc file có `secureJsonData`/credentials lên issue công khai.

## 15. Ma trận nghiệm thu cấu hình as-code

### 15.1. Các phép kiểm tra nên có

| ID | Kiểm tra | Expected | Phân loại |
| --- | --- | --- | --- |
| DAC-01 | YAML datasources parse hợp lệ | Grafana không báo provisioning error | Bắt buộc |
| DAC-02 | YAML dashboards provider parse hợp lệ | Provider đọc đúng thư mục JSON | Bắt buộc |
| DAC-03 | Dashboard JSON parse và schema phù hợp | Dashboard xuất hiện không lỗi | Bắt buộc |
| DAC-04 | UID datasource | `prom-main`/`loki-main`/`tempo-main` theo thiết kế | Bắt buộc khi nguồn được cấu hình |
| DAC-05 | UID dashboard | `checkout-overview` không thay qua update | Bắt buộc |
| DAC-06 | Folder | Applications đúng organization | Bắt buộc |
| DAC-07 | Prometheus query thực | `up{job="prometheus"}` trả expected ở lab | Bắt buộc cho lab |
| DAC-08 | Loki logs | Query trả dữ liệu khi Loki được triển khai | Theo phạm vi |
| DAC-09 | Tempo traces | Lookup ID được khi Tempo được triển khai | Theo phạm vi |
| DAC-10 | File JSON update | Thay title/query theo Git được sync | Bắt buộc |
| DAC-11 | UI drift | UI không làm mất source-of-truth invariant | Bắt buộc |
| DAC-12 | Missing datasource UID | Test phát hiện thay UID không đồng bộ | Bắt buộc |
| DAC-13 | Wrong environment | Query không rò staging ↔ production | Bắt buộc |
| DAC-14 | Secret injection | Không có literal secrets trong Git/logs | Bắt buộc |
| DAC-15 | Read-only viewer | Không có quyền sửa provisioning | Bắt buộc |
| DAC-16 | Rollback commit | Dashboard quay lại phiên bản được duyệt | Bắt buộc |
| DAC-17 | Delete/prune review | Xóa tài nguyên được duyệt và có backup | Khi có delete |
| DAC-18 | Multi-instance consistency | Các nodes dùng cùng cấu hình dự kiến | Khi có replicas |

Không đánh dấu `DAC-08`/`DAC-09` là PASS khi Loki/Tempo chưa triển khai; ghi **NOT TESTED (out of lab scope)**. Không coi `up=1` của Prometheus là xác nhận alerting/dashboard nghiệp vụ checkout đúng.

### 15.2. Phân biệt static validation, runtime provisioning và data validation

Ba loại kiểm tra không thay thế nhau:

1. **Static validation:** YAML/JSON parse, UID references, path, no-secret scans và CI rules.
2. **Runtime provisioning validation:** Grafana thực sự nạp datasource/dashboard đúng org/folder/UID và xử lý update.
3. **Data validation:** Prometheus/Loki/Tempo trả dữ liệu đúng labels, time range, tenant và ngữ nghĩa query.

Một pipeline CI chỉ chạy `jq`/`yq` mới chứng minh cấu trúc tài liệu hợp lệ, chưa chứng minh cấu hình đã chạy trên Grafana. Ngược lại, dashboard hiện trong UI không chứng minh nguồn Git là đúng nếu dashboard được tạo thủ công.

### 15.3. Tiêu chí đạt cuối cùng

Bài lab PASS khi: datasource Prometheus được provision đúng UID; dashboard JSON xuất hiện đúng folder/UID; `up` trả dữ liệu thật; sửa file JSON và rollback tạo thay đổi dự đoán được; không có provisioning error hoặc credentials lộ; người học nêu rõ Loki/Tempo là **chưa kiểm thử** khi không triển khai.

Đối với production, bổ sung: quyền truy cập, backup, tenant isolation, high availability, audit/change approval, compatibility và test dữ liệu nghiệp vụ.

## 16. Bài thực hành A — tìm lỗi trong ba đoạn cấu hình

### 16.1. Đề bài

Một nhóm có datasource file như sau:

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus / Staging
    uid: prom-staging
    type: prometheus
    access: proxy
    url: http://localhost:9090
    isDefault: true
    editable: true

  - name: Prometheus / Old
    uid: prom-old
    type: prometheus
    access: proxy
    url: http://prometheus-old:9090
    isDefault: true
~~~

Dashboard provider:

~~~yaml
apiVersion: 1
providers:
  - name: app-dashboard-files
    orgId: 1
    type: file
    folder: Applications
    disableDeletion: false
    updateIntervalSeconds: 30
    allowUiUpdates: true
    options:
      path: /var/lib/grafana/dashboards/wrong-directory
~~~

Panel target trích từ dashboard JSON:

~~~json
{
  "title": "Prometheus health",
  "type": "timeseries",
  "datasource": {
    "type": "prometheus",
    "uid": "prom-main"
  },
  "targets": [
    {
      "refId": "A",
      "expr": "up{job=\"prometheus\"}",
      "datasource": {
        "type": "prometheus",
        "uid": "prom-main"
      }
    }
  ]
}
~~~

Giả định Grafana chạy trong container cùng mạng với Prometheus ở hostname `prometheus`, provider thực tế mount dashboard JSON tại `/var/lib/grafana/dashboards/applications`.

**Yêu cầu:** xác định ít nhất sáu vấn đề/rủi ro; phân biệt lỗi chắc chắn với rủi ro phụ thuộc môi trường. Đề xuất thứ tự sửa không làm mất dashboard.

### 16.2. Phân tích đáp án

1. **Sai UID:** datasource cung cấp `prom-staging` nhưng JSON dùng `prom-main`. Phải chuẩn hóa UID theo thiết kế.
2. **Sai URL trong container:** `http://localhost:9090` trỏ về chính Grafana container, không phải Prometheus service; sửa thành hostname dịch vụ reachable.
3. **Hai datasource cùng đặt default:** tổ chức phải chỉ có một default hợp lý, tránh xung đột cấu hình.
4. **Sai provider path:** `wrong-directory` không phải folder được mount; Grafana không thấy JSON cần provision.
5. **`allowUiUpdates: true`** có thể tạo hiểu lầm thay đổi UI là lâu dài dù file vẫn là source of truth; với Git-owned dashboard thường dùng false.
6. **`editable: true`** cho datasource có thể làm tăng nguy cơ drift; không phải lỗi cú pháp nhưng cần policy và review.
7. **`disableDeletion: false`** có thể xóa dashboard khi source JSON biến mất; đây là lựa chọn hợp lệ nhưng phải có backup/deletion policy.
8. **Datasource `prom-old`** vẫn được khai báo dù có thể không dùng; cần kiểm tra references trước khi xóa.
9. **Thiếu kiểm tra environment:** name “Staging” không đảm bảo endpoint/metrics thực sự thuộc staging; kiểm tra target backend.
10. **JSON chỉ là đoạn panel, không phải dashboard đầy đủ:** cần đặt nó trong dashboard JSON hợp lệ với UID/title/panels/target scope.

**Thứ tự sửa:** kiểm tra mount/paths và backend URL → xác nhận datasource UIDs → cập nhật dashboard references → thử ở staging → rà quyền và source-of-truth flags → chỉ sau đó xử lý tài nguyên cũ. Không xóa datasource trước khi kiểm tra dependencies.

### 16.3. Câu hỏi phản biện

- Nếu JSON hiện nhưng báo “Data source not found”, nên xem datasource UID trước hay tăng query timeout?
- Nếu UI cho phép Save và lần sau biến mất, lỗi nằm ở database hay ở quy trình ownership?
- Nếu tệp JSON bị xóa do deploy nhầm, cờ nào ảnh hưởng việc dashboard còn tồn tại?
- Khi Docker container không cùng network, `http://prometheus:9090` có còn truy cập được không?

**Tiêu chí đạt:** phân biệt lỗi định danh/đường dẫn/mạng với lỗi query; không sửa credentials để chữa sai UID; nêu được nguy cơ xóa tài nguyên khi source biến mất.

## 17. Bài thực hành B — quy trình thay đổi an toàn và rollback

### 17.1. Tình huống

Nhóm ứng dụng checkout muốn đổi dashboard từ tên `Checkout / Overview` sang `Checkout / Service Health` và bổ sung panel tỷ lệ lỗi 5xx. Dashboard đang dùng UID `checkout-overview` và datasource Prometheus UID `prom-main`. Tổ chức có staging và production chạy trên hai Grafana instances khác nhau; nguồn Git là chuẩn.

### 17.2. Bước thực hành

1. Tạo branch và sửa đúng tệp dashboard JSON; giữ `uid: checkout-overview`.
2. Thêm một panel Time series có `id` riêng và target PromQL phù hợp metric thực.
3. Giữ datasource UID `prom-main` trong panel/query target; không đổi tên datasource để giải quyết riêng một panel.
4. Kiểm tra unit Error ratio: raw 0–1 dùng Percent (0.0–1.0).
5. Chạy validation JSON/YAML, UID uniqueness, no-secret scans.
6. Tạo pull request để review query/labels/time window và ảnh hưởng tới on-call.
7. Deploy staging, kiểm tra panel mới bằng dữ liệu hoặc fixture đã biết.
8. Promote cùng commit được duyệt lên production, xác minh dashboard UID không đổi, người dùng/bookmarks không bị mất.
9. Giả sử panel mới có query sai, revert commit và redeploy dashboard JSON; kiểm tra panel quay lại baseline.
10. Ghi lại commit, thời gian deploy, Grafana version, datasource UID và kết quả runtime.

### 17.3. Query tham khảo

Giả sử metric `http_requests_total{service,code}` là counter requests và `code` có 3 chữ số:

~~~promql
sum(
  rate(
    http_requests_total{service="checkout", code=~"5.."}[5m]
  )
)
/
sum(
  rate(
    http_requests_total{service="checkout"}[5m]
  )
)
~~~

Query chỉ mang tính minh họa. Nếu dashboard có nhiều môi trường/cluster trong cùng Prometheus datasource, phải lọc environment/cluster và giữ population tử–mẫu nhất quán. Nếu không có traffic, kết quả có thể No Data/NaN; không tự đổi thành 0% lỗi.

### 17.4. Đáp án mong đợi

- UID dashboard và datasource **không đổi** khi chỉ đổi title/query.
- PR có review, CI static checks, staging runtime verification và production post-deploy verification.
- Sửa sai bằng commit mới/revert thay vì chỉnh UI không lưu vào Git.
- Có bằng chứng từ Query Inspector về query cuối và đúng datasource.
- Rollback dashboard file không phụ thuộc dashboard database `version` theo cách của UI.
- Không khẳng định panel mới đo đúng SLO khi chưa xác nhận schema metrics và cửa sổ query.

**Tiêu chí đạt:** thay đổi có thể tái hiện trên một Grafana instance khác và có phương án rollback mà không phá UID/bookmarks hoặc để lộ secrets.

## 18. Chuyển dashboard thủ công sang as-code

### 18.1. Kế hoạch migration

Khi một tổ chức đã có dashboard tạo bằng UI, không cần xóa ngay để tạo lại:

1. Liệt kê dashboard UID, folder, datasource references và người/nhóm sở hữu.
2. Chọn một nguồn chân lý: Git file provisioning hoặc Terraform/API/Operator, tránh sở hữu trùng.
3. Export dashboard JSON từ đúng Grafana version (chọn dạng phù hợp với import/provisioning), đưa vào repository.
4. Kiểm tra `id`/`uid`, dashboard title, panel IDs, variables, annotations, links và plugins cần có.
5. Chuẩn hóa datasource UIDs để khớp các datasource YAML.
6. Đặt JSON vào folder được dashboard provider chỉ định.
7. Test trên staging với data source tương thích; kiểm tra mọi panel/variable/link.
8. Chuyển quyền sở hữu từ UI sang Git theo change window; tránh hai người chỉnh hai nơi.
9. Deploy production, xác minh UID và bookmarks còn hoạt động.
10. Theo dõi logs và drift trong vài lần release; lưu commit/backup để rollback.

### 18.2. Ba trường hợp migration rủi ro

- **UID đổi do export/import:** dashboard có URL hoặc link cũ có thể mất; giữ UID nếu muốn cập nhật cùng đối tượng.
- **Datasource được chọn bằng tên cũ:** JSON import có thể dùng datasource reference không khớp UID mới; kiểm tra trước.
- **Folder/plugin/permissions khác staging:** dashboard hiện nhưng visualization hoặc data links hoạt động khác; cần test runtime và phân quyền riêng.

Một dashboard được provision có thể vẫn phụ thuộc plugin panel/external datasource; as-code không có nghĩa mọi dependency đều được package trong một tệp JSON.

## 19. Checklist trước khi phát hành provisioning

- [ ] Metadata bài toán rõ: Grafana environment, organization, service, owner và Git commit.
- [ ] Đã chọn một cơ chế sở hữu cho mỗi dashboard/datasource, không để Git file provision và Terraform cùng ghi UID.
- [ ] Datasource YAML hợp lệ, `apiVersion`, `uid`, `type`, `url`, `orgId` chính xác.
- [ ] Prometheus, Loki, Tempo endpoints reachable từ **Grafana server**, không chỉ từ browser.
- [ ] Auth/tenant headers và `secureJsonData` không lộ secrets trong Git/logs.
- [ ] Datasource UID ổn định và chỉ có một default hợp lý trong organization.
- [ ] Dashboard provider YAML đúng path, folder/folderUid, organization và quyền đọc tệp.
- [ ] `updateIntervalSeconds` phù hợp loại mount và cơ chế đồng bộ.
- [ ] `allowUiUpdates` và `editable` theo chính sách Git ownership.
- [ ] `disableDeletion`, `deleteDatasources` và `prune` được review như các quyết định lifecycle.
- [ ] Dashboard JSON có UID không trùng, title/panels/targets hợp lệ với Grafana version.
- [ ] Datasource UIDs trong panels, query targets, variables, annotations và links trùng với provisioned UIDs.
- [ ] Query được kiểm tra trong Explore/Query Inspector với metric/label thật.
- [ ] Không trộn dữ liệu staging và production ngoài ý muốn; tenant/RBAC đúng.
- [ ] CI chạy static checks, PR có review và approval.
- [ ] Staging runtime provisioning và data validation PASS trước production.
- [ ] Sau production deploy, đã kiểm tra Grafana logs, UID/folder và health từng datasource.
- [ ] Có rollback commit đã biết và kế hoạch kiểm tra sau rollback.
- [ ] Multi-instance consistency và config mounts được kiểm chứng nếu có nhiều Grafana replicas.
- [ ] Tuyên bố PASS/NOT TESTED phản ánh backend thực; không đánh đồng `up=1` với toàn bộ observability stack đã thành công.
- [ ] Không chạy công cụ/chỉnh sửa nhầm Grafana production chỉ vì ví dụ lab có lệnh Docker Compose.

**Kết luận:** Quản lý datasource và dashboard qua file provisioning giúp Grafana trở thành hệ thống có thể tái tạo, review và rollback từ Git, nhưng chỉ đáng tin khi các đường dẫn, UIDs, secrets, vòng đời xóa và dữ liệu nguồn được kiểm soát. Hãy đặt **datasource YAML**, **dashboard provider YAML** và **dashboard JSON** vào đúng vai trò, giữ UID ổn định, kiểm tra runtime sau deploy và xem UI/HTTP API như những lối thao tác cần quy định ownership. **Provisioning đồng bộ cấu hình, không thay thế giám sát dữ liệu thực hoặc kiểm thử nội dung dashboard.**

## 20. Tài liệu tham khảo chính thức

- Grafana — Provisioning: https://grafana.com/docs/grafana/latest/administration/provisioning/
- Grafana — Provisioning data sources: https://grafana.com/docs/grafana/latest/administration/provisioning/#data-sources
- Grafana — Provisioning dashboards: https://grafana.com/docs/grafana/latest/administration/provisioning/#dashboards
- Grafana — Dashboard JSON model: https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/
- Grafana — Data sources: https://grafana.com/docs/grafana/latest/datasources/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Grafana — HTTP API: https://grafana.com/docs/grafana/latest/developers/http_api/
- Grafana — Manage dashboard permissions: https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/
- Grafana — Provision alerting resources (khác dashboard provisioning): https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/
- Prometheus — Querying basics: https://prometheus.io/docs/prometheus/latest/querying/basics/
- Docker — Compose documentation: https://docs.docker.com/compose/

Tên menu, YAML fields, polling behavior, Grafana dashboard JSON model, provisioning reload và phân quyền có thể thay đổi theo Grafana/plugin version. Các URL tài liệu `latest` là hướng tham khảo; khi triển khai cần đối chiếu **đúng phiên bản đang chạy**. Mọi ví dụ trong bài là cấu hình minh họa, chưa phải kết quả của một môi trường Grafana/Prometheus/Loki/Tempo đã được thử nghiệm.


