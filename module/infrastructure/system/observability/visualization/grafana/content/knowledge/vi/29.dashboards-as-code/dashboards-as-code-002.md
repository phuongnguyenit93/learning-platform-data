# Đọc cấu hình JSON và các định danh nguồn dữ liệu được tham chiếu

Một dashboard Grafana có thể mở bình thường trên máy của người tạo nhưng hiển thị **Data source not found**, **No data** hoặc **Query error** ngay sau khi được import vào môi trường khác. Nhiều trường hợp không bắt nguồn từ PromQL, LogQL hay TraceQL sai, mà từ **định danh datasource (UID) được lưu trong dashboard JSON**: JSON vẫn tham chiếu `metrics-dev` trong khi production chỉ có `metrics-prod`. Một dashboard cũng có thể dùng Prometheus ở một panel, Loki ở panel khác, Tempo ở Explore link, và một biến datasource riêng. Chỉ kiểm tra nguồn trong một panel không đủ để biết mọi phụ thuộc.

Trong chương **Dashboard bằng mã** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học xây dựng dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích, đồng thời sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Bài này tập trung vào việc **đọc cấu hình JSON và các định danh nguồn dữ liệu được tham chiếu** trước khi sao chép, import, code review hoặc triển khai dashboard-as-code. Mục tiêu là hiểu **tham chiếu nào trỏ tới đâu**, **định danh nào phải ổn định** và **thay đổi nào có thể làm dashboard mất dữ liệu hoặc cập nhật nhầm đối tượng**.

> **Quy tắc đọc JSON:** Trước hết nhận diện **schema JSON**, sau đó tìm **dashboard identity**, cuối cùng lập danh sách **mọi datasource reference** ở panel, query, variable, annotation và các tài nguyên liên quan. Đừng suy ra datasource chỉ từ title, plugin type hoặc một trường `uid` bất kỳ: **dashboard UID, datasource UID và library-panel UID là các định danh khác nhau**.

## 1. Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Giải thích dashboard JSON là cấu hình khai báo, không phải dữ liệu metrics/logs/traces được nhúng sẵn.
2. Nhận diện ba dạng schema hiện được Grafana tài liệu hóa: **Classic**, **V1 Resource** và **V2 Resource**.
3. Đọc các trường quan trọng: `id`, `uid`, `title`, `tags`, `schemaVersion`, `version`, `time`, `templating` và `panels` trong Classic.
4. Phân biệt dashboard UID, numeric dashboard ID, panel ID, folder UID, datasource UID và library-panel UID.
5. Tìm datasource references ở **panel-level**, **query target-level**, **variables** và **annotations**, kể cả khi panel dùng **Mixed**.
6. Đọc cấu trúc `{"type":"prometheus","uid":"metrics-prod"}` và xác định vai trò của `type` so với `uid`.
7. Tìm vị trí tương đương trong V1 Resource (bên trong `spec`) và V2 Resource (trong `spec.elements`/`spec.layout`).
8. Phân biệt datasource reference trực tiếp, datasource variable, placeholder của export-for-sharing và datasource được provision từ file YAML.
9. Đọc ví dụ dashboard metrics Prometheus, logs Loki và traces Tempo mà không đồng nhất query schemas của các plugin.
10. Kiểm tra các UIDs đích trước khi import hoặc áp dụng provisioning.
11. Hiểu hệ quả khi giữ/sửa dashboard UID, đổi datasource UID và trùng định danh khi import.
12. Phân biệt provisioning dashboard, provisioning datasource, Dashboard API và dashboard JSON export.
13. Nhận diện các tham chiếu khác như dashboard links, annotation datasource và Library panel.
14. Kiểm tra rủi ro lộ nội dung query, endpoint/label và thông tin nhạy cảm trong JSON đưa vào Git.
15. Thực hiện lab đọc JSON, lập bảng mapping UID, xác minh import và phân tích lỗi No data.
16. Biết giới hạn của việc suy luận chỉ từ file JSON khi backend, RBAC hoặc tenant không tương thích.

## 2. Tại sao cần biết đọc JSON?

Trong UI Grafana, bạn chọn datasource bằng tên dễ nhớ như **Prometheus Production**. Nhưng dashboard-as-code thường ghi tham chiếu máy đọc được, chẳng hạn:

~~~json
{
  "datasource": {
    "type": "prometheus",
    "uid": "metrics-prod"
  }
}
~~~

Chỉ từ đoạn này, ta biết:
- `type` là loại plugin/backend query mà panel kỳ vọng.
- `uid` là định danh datasource mà Grafana sẽ tìm trong **môi trường/organization hiện tại**.
- `metrics-prod` không phải URL của Prometheus và không phải tên hiển thị của datasource.
- JSON không chứng minh datasource đó hiện có, endpoint hợp lệ, metric tồn tại hay người xem có quyền query.

### 2.1. Sơ đồ phụ thuộc

~~~mermaid
flowchart TD
    J["Dashboard JSON"] --> I["Dashboard identity<br/>UID, title, version"]
    J --> P["Panels / queries"]
    J --> V["Variables / annotations"]
    J --> L["Library panels / links"]
    P --> D["Datasource references"]
    V --> D
    D --> M["Prometheus datasource UID"]
    D --> O["Loki datasource UID"]
    D --> T["Tempo datasource UID"]
    M --> B["Backend + auth + tenant"]
    O --> B
    T --> B
~~~

Dashboard JSON chủ yếu định nghĩa **cách lấy và trình bày dữ liệu**. Datasources là cấu hình khác, có endpoint, credential và chính sách quyền riêng.

### 2.2. Vì sao lỗi chỉ xuất hiện sau khi di chuyển?

Một JSON có thể tham chiếu UID hợp lệ ở development nhưng không tồn tại trong production. Một tham chiếu khác cùng UID vẫn tồn tại nhưng trỏ sang backend khác, khiến dashboard **có dữ liệu nhưng sai môi trường**. Cả hai đều là lỗi cần được review trước khi deploy.

## 3. Nhận diện đúng schema trước khi đọc đường dẫn JSON

Tài liệu Grafana hiện hành mô tả ba mô hình:

| Mô hình | Dấu hiệu | Vị trí nội dung dashboard | Ý nghĩa |
|---|---|---|---|
| **Classic** | Root có `panels`, `templating`, `time`, `uid` | Trực tiếp ở root | Mô hình được dùng rộng rãi trong export/import trước đây |
| **V1 Resource** | `apiVersion` là `dashboard.grafana.app/v1`, `kind` là `Dashboard` | `spec` chứa cấu trúc kiểu Classic | Resource wrapper kiểu Kubernetes |
| **V2 Resource** | `apiVersion` là `dashboard.grafana.app/v2` | `spec.elements`, `spec.layout`, `spec.variables`, `spec.timeSettings` | Mô hình mới hỗ trợ layout phong phú và cấu trúc rõ ràng |

Theo tài liệu Grafana, **Classic** là mô hình lâu đời, **V1 Resource** bọc Classic dưới `spec`, còn **V2 Resource** có cấu trúc khác thật sự. Một tài liệu hướng dẫn chỉ tìm `panels[]` ở root sẽ bỏ sót dashboard V2.

### 3.1. Đừng nhầm version của dashboard với schema

- `schemaVersion` trong Classic phản ánh phiên bản **cấu trúc dashboard model**.
- `version` là số phiên bản chỉnh sửa **dashboard**.
- `apiVersion` ở Resource nói tới phiên bản **Dashboard API/schema resource**.
- `metadata.resourceVersion` là metadata phục vụ cơ chế cập nhật resource/API, không phải số phiên bản nghiệp vụ do bạn đặt.

Các trường này **không thể thay thế cho nhau**. Không sửa một số `schemaVersion` tùy ý để “nâng cấp” dashboard.

### 3.2. Cách quyết định đọc schema

~~~mermaid
flowchart TD
    S["Mở file JSON"] --> Q{"Có kind + apiVersion?"}
    Q -->|Không| C["Classic<br/>đọc root.panels/templating"]
    Q -->|Có| K{"apiVersion?"}
    K -->|dashboard.grafana.app/v1| V1["V1 Resource<br/>đọc spec.panels/templating"]
    K -->|dashboard.grafana.app/v2| V2["V2 Resource<br/>đọc spec.elements/layout"]
    K -->|Khác| X["Đối chiếu schema docs<br/>của phiên bản/endpoint"]
~~~

Đây là sơ đồ quyết định cho các dạng thường gặp; plugin và các API cũ có thể bổ sung hoặc biến đổi JSON.

## 4. Cách xem JSON trong Grafana mà không sửa dữ liệu

Một quy trình thường gặp trong UI Grafana mới:

1. Mở dashboard cần kiểm tra.
2. Chọn **Edit** nếu có quyền.
3. Mở **Dashboard options / View all settings**.
4. Tìm tab **JSON Model**.
5. Đọc `uid`, `panels` hoặc cấu trúc Resource được hiển thị.
6. Nếu cần review trong Git, dùng chức năng **Export/Copy JSON** phù hợp.
7. Không chọn Save changes nếu chỉ xem; thoát và xác nhận dashboard chưa bị sửa.

Tên menu thay đổi theo Grafana version/edition. Tại giao diện một số bản, JSON Model nằm trong Dashboard settings. Nếu không có quyền Edit, dùng API/export theo quyền đã được cấp; không tìm cách vượt RBAC.

### 4.1. JSON từ đâu?

Những nguồn thường gặp:
- Dashboard JSON Model trong UI.
- JSON được export để chia sẻ/import.
- File dashboard được provision từ repository.
- Payload API đọc dashboard.
- JSON sinh bởi Grafana Foundation SDK hoặc công cụ dashboard-as-code.
- JSON bọc trong Kubernetes-style Resource.

**Đừng mặc định tất cả nguồn này có cùng wrapper.** Ví dụ API có thể trả thêm `metadata`, `status` hoặc envelope `dashboard`/`meta`.

### 4.2. Thứ JSON không cho bạn biết chắc

Chỉ đọc JSON không chứng minh:
- Datasource UID tồn tại trong organization đích.
- Backend có metric, log labels hoặc trace schema tương thích.
- Token/credential hợp lệ.
- User được phép query datasource và tenant.
- Panel hiển thị được khi time range không có dữ liệu.
- Library panel referenced đã được cài đặt trên instance mới.

Phải kiểm tra môi trường đích riêng.

## 5. Cấu trúc Classic dashboard JSON

Ví dụ dưới đây là **định nghĩa minh họa hợp lệ về cú pháp JSON**, không phải cam kết import hoàn chỉnh cho mọi Grafana version/plugin.

~~~json
{
  "id": null,
  "uid": "checkout-observe",
  "title": "Checkout Observability",
  "tags": ["checkout", "observability"],
  "timezone": "browser",
  "schemaVersion": 42,
  "version": 1,
  "refresh": "30s",
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "templating": {
    "list": [
      {
        "name": "env",
        "type": "custom",
        "query": "prod,staging",
        "current": {
          "text": "prod",
          "value": "prod"
        }
      }
    ]
  },
  "annotations": {
    "list": []
  },
  "links": [],
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "Checkout request rate",
      "datasource": {
        "type": "prometheus",
        "uid": "metrics-prod"
      },
      "targets": [
        {
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "metrics-prod"
          },
          "expr": "sum(rate(http_requests_total{service=\"checkout\",env=\"$env\"}[5m]))"
        }
      ],
      "fieldConfig": {
        "defaults": {
          "unit": "reqps"
        },
        "overrides": []
      },
      "gridPos": {
        "x": 0,
        "y": 0,
        "w": 12,
        "h": 8
      }
    },
    {
      "id": 2,
      "type": "logs",
      "title": "Checkout recent errors",
      "datasource": {
        "type": "loki",
        "uid": "logs-prod"
      },
      "targets": [
        {
          "refId": "A",
          "datasource": {
            "type": "loki",
            "uid": "logs-prod"
          },
          "expr": "{service=\"checkout\",env=\"$env\"} |= \"error\""
        }
      ],
      "gridPos": {
        "x": 12,
        "y": 0,
        "w": 12,
        "h": 8
      }
    }
  ]
}
~~~

Đọc ví dụ theo thứ tự:
1. Root `uid` là **dashboard UID**: `checkout-observe`.
2. Root `id: null` nghĩa là chưa gắn numeric ID của database trong JSON minh họa.
3. `templating.list` khai báo dashboard variable `env`, dùng trong các query.
4. `panels[0]` là Time series dùng datasource Prometheus UID `metrics-prod`.
5. `panels[0].targets[0].expr` là PromQL; `refId` = `A` chỉ query trong panel.
6. `panels[1]` dùng Loki UID `logs-prod` để truy vấn LogQL.
7. `gridPos` mô tả vị trí/kích thước; không phải data source.
8. `fieldConfig.defaults.unit` là cách trình bày kết quả; không tạo UID khác.

### 5.1. JSON có thể hợp lệ cú pháp nhưng panel vẫn lỗi

JSON parser chấp nhận các dấu ngoặc/chuỗi hợp lệ không có nghĩa Grafana plugin/endpoint sẽ chấp nhận mọi thuộc tính trong ví dụ hoặc backend có dữ liệu. **Kiểm thử bằng Grafana instance phù hợp phiên bản** mới xác nhận khả năng chạy.

### 5.2. Không nhầm code block JSON với file provisioning YAML

Dashboard JSON mô tả dashboard. Provisioning provider là một YAML khác chỉ định thư mục/file Grafana cần đọc. Chúng có thể nằm cùng Git repository nhưng không phải một cấu trúc.

## 6. Dashboard identity: id, uid, title

### 6.1. Numeric `id`

Trong Classic model, `id` là số nội bộ do Grafana database cấp. Một dashboard mới thường có `id: null` trước khi lưu. Numeric ID không nên là khóa ổn định để di chuyển qua nhiều Grafana instances.

### 6.2. Dashboard `uid`

`uid` là định danh dùng để nhận diện dashboard trong API/URL và khi cập nhật bằng mã. Ví dụ:

~~~text
/d/checkout-observe/checkout-observability
~~~

Trong URL, đoạn `checkout-observe` đại diện dashboard UID; đoạn slug sau đó gắn với title và có thể thay đổi.

### 6.3. `title`

Tên hiển thị không phải identity duy nhất. Hai dashboards có thể trùng title trong bối cảnh khác nhau; không dựa vào title để quyết định import sẽ update hay tạo mới. Với provisioning, tránh trùng title trong cùng folder để giảm xung đột.

### 6.4. Giữ hay đổi UID khi copy?

- **Giữ UID** khi mục đích là cập nhật cùng dashboard đã quản lý trong instance đích.
- **Đổi UID** khi muốn tạo dashboard khác độc lập.
- **Không mặc định overwrite** nếu import báo trùng UID.
- **Kiểm tra folder/organization** vì URL, permission và quyền sở hữu có thể khác.

### 6.5. Dashboard UID không phải datasource UID

Cả hai đều có tên `uid` trong JSON, nhưng **vị trí quyết định ý nghĩa**:
- Root `uid`: dashboard.
- `panels[].datasource.uid`: datasource.
- `panels[].libraryPanel.uid`: Library panel.
- Một `uid` trong link/annotation/resource: tùy đối tượng.

Một thao tác tìm kiếm mọi chuỗi `uid` không đủ để sửa tham chiếu chính xác.

## 7. Panel ID và refId không phải datasource identity

### 7.1. Panel numeric ID

~~~json
{
  "id": 7,
  "type": "stat",
  "title": "Error ratio"
}
~~~

Trường `id: 7` dùng để nhận diện panel bên trong dashboard context; nó không trỏ tới data source và không tự cấp quyền truy vấn.

### 7.2. Query `refId`

~~~json
{
  "targets": [
    {
      "refId": "A",
      "expr": "up"
    },
    {
      "refId": "B",
      "expr": "sum(up)"
    }
  ]
}
~~~

`refId` giúp phân biệt các query/expression trong cùng panel để transformations hoặc expressions tham chiếu. Chữ `A` không phải datasource UID.

### 7.3. Layout `gridPos`

Classic panel có `gridPos.x`, `gridPos.y`, `gridPos.w`, `gridPos.h`. V2 Resource sử dụng cấu trúc layout riêng. Vị trí panel có thể được copy mà không cần datasource tồn tại, nhưng dữ liệu thì không.

## 8. Data source: type, UID, name, numeric ID và URL

Một datasource trong Grafana có nhiều cách nhận diện:

| Thuộc tính | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| **Name** | Tên hiển thị trong UI | Prometheus Production |
| **Plugin type** | Loại datasource plugin | `prometheus`, `loki`, `tempo` |
| **UID** | Định danh datasource dùng trong references | `metrics-prod` |
| **Numeric ID** | ID nội bộ trong database (nếu có) | 12 |
| **URL/endpoint** | Backend mà datasource kết nối | `http://prometheus-demo:9090` |
| **Org/tenant/auth** | Phạm vi truy cập và ngữ cảnh bảo mật | Theo cấu hình instance |

### 8.1. Hai datasource có thể cùng type

Ví dụ:
- `metrics-dev` và `metrics-prod` đều có `type: prometheus`.
- `logs-staging` và `logs-prod` đều có `type: loki`.

**Không thay UID bằng type**; type không phân biệt môi trường.

### 8.2. Hai datasource cùng UID ở hai instances có thể trỏ backend khác

UID chỉ là định danh trong phạm vi quản lý Grafana tương ứng. **Giữ cùng UID giữa dev/prod** giúp dashboard JSON có thể tái sử dụng, nhưng cần đảm bảo mỗi instance provision đúng datasource và backend. Đừng kết luận UID giống nhau nghĩa là dữ liệu giống nhau.

### 8.3. URL không nằm trong một dashboard reference thông thường

Đoạn `{"type":"prometheus","uid":"metrics-prod"}` không chứa endpoint. Endpoint và credentials được định nghĩa ở **datasource settings/provisioning**; khi di chuyển cần kiểm tra chúng độc lập.

### 8.4. Quy tắc định dạng UID

Các bản Grafana mới siết định dạng UID cho data sources. Với dashboard-as-code, ưu tiên UID đơn giản, ổn định gồm ký tự Latin, số và dấu gạch ngang, ví dụ `metrics-prod`, thay vì dựa vào UID cũ có ký tự đặc biệt. Khi đọc JSON cũ, cần kiểm tra yêu cầu của version đích.

## 9. Tìm datasource ở cấp panel

Một panel Classic thường có property:

~~~json
{
  "id": 1,
  "type": "timeseries",
  "datasource": {
    "type": "prometheus",
    "uid": "metrics-prod"
  },
  "targets": []
}
~~~

Vị trí thường gặp: `panels[i].datasource`.

### 9.1. Vì sao có panel-level datasource?

Panel editor cho phép chọn datasource mặc định cho các query trong panel. Khi đọc JSON, xem phần này để hiểu nguồn tổng quan, **nhưng chưa thể kết luận mọi query trong panel dùng đúng nguồn đó**.

### 9.2. Giá trị có thể thay đổi theo phiên bản

Trong JSON cũ, datasource có thể được lưu dưới dạng string name thay vì object `{"type","uid"}`. Các bản mới thường dùng object; việc đọc/import cần xử lý đúng phiên bản. Đừng thay mọi string thành UID mà không kiểm tra schema và mapping.

### 9.3. Panel type không xác định nguồn

`type: timeseries` là visualization. Nó có thể nhận dữ liệu từ Prometheus, Loki metric queries, SQL, plugin khác hoặc Mixed. **Visualization type không phải datasource type**.

## 10. Tìm datasource ở từng query target

Một panel có thể chứa nhiều queries, mỗi query có `refId` và datasource reference riêng:

~~~json
{
  "id": 8,
  "type": "timeseries",
  "title": "Request rate and log rate",
  "datasource": {
    "type": "datasource",
    "uid": "-- Mixed --"
  },
  "targets": [
    {
      "refId": "A",
      "datasource": {
        "type": "prometheus",
        "uid": "metrics-prod"
      },
      "expr": "sum(rate(http_requests_total[5m]))"
    },
    {
      "refId": "B",
      "datasource": {
        "type": "loki",
        "uid": "logs-prod"
      },
      "expr": "sum(rate({service=\"checkout\"}[5m]))"
    }
  ]
}
~~~

### 10.1. Bài học quan trọng

- `panels[...].datasource` có thể là **Mixed**.
- `targets[0].datasource.uid` = `metrics-prod`.
- `targets[1].datasource.uid` = `logs-prod`.
- Nếu bạn chỉ sửa panel-level datasource, bạn có thể **bỏ sót hai UID thật**.
- Grafana cần cả hai datasource tồn tại và có quyền query phù hợp.

### 10.2. Mixed không phải backend thật

`-- Mixed --` trong ví dụ là một pseudo datasource selector. Đừng cố tạo datasource thông thường tên Mixed rồi coi đó là Prometheus/Loki. Các UID đặc biệt khác dùng cho datasource nội bộ Grafana hoặc expression engine cũng cần phân biệt với backend bên ngoài.

### 10.3. Expressions và transformations

Một query `B` có thể là Grafana expression tham chiếu `A`, không phải trực tiếp truy vấn datasource khác. Khi đọc JSON phải nhìn cả plugin/query type, `refId`, expression và target datasource.

## 11. Một bảng giúp kiểm kê đúng mọi reference

Khi review một dashboard, lập bảng như sau:

| Vị trí JSON | Vai trò | Type | UID cần kiểm tra |
|---|---|---|---|
| `panels[0].datasource` | Panel default | prometheus | `metrics-prod` |
| `panels[0].targets[0].datasource` | Query A | prometheus | `metrics-prod` |
| `panels[1].datasource` | Panel default | loki | `logs-prod` |
| `panels[1].targets[0].datasource` | Query A | loki | `logs-prod` |
| `panels[2].targets[0].datasource` | Trace search | tempo | `traces-prod` |
| `templating.list[...].datasource` | Variable query source | prometheus | `metrics-prod` |
| `annotations.list[...].datasource` | Annotation query | datasource-specific | Kiểm tra riêng |
| `panels[...].libraryPanel.uid` | Shared library panel | Không phải datasource | `shared-rate-panel` |

Mục tiêu không phải đếm bao nhiêu lần xuất hiện UID, mà là phân loại **đúng loại định danh, đúng đường dẫn và đúng hệ quả nếu thiếu**.

## 12. Prometheus reference và PromQL trong JSON

Ví dụ Classic target:

~~~json
{
  "refId": "A",
  "datasource": {
    "type": "prometheus",
    "uid": "metrics-prod"
  },
  "expr": "sum by (service) (rate(http_requests_total{env=\"prod\"}[5m]))",
  "legendFormat": "{{service}}",
  "interval": "",
  "range": true
}
~~~

### 12.1. Phân biệt những trường

- `datasource.type` nói query dùng plugin Prometheus.
- `datasource.uid` nói instance datasource nào được dùng.
- `expr` chứa **PromQL** gửi tới backend.
- `legendFormat` chỉ định cách đặt tên series.
- `range` có thể thể hiện dạng range query của plugin trong cấu hình.

### 12.2. Không suy ra metric tồn tại chỉ từ JSON

Nếu target UID đúng nhưng `http_requests_total` chưa có ở production, panel vẫn No data. Cần mở Explore hoặc Query inspector với cùng datasource, time range và labels để xác minh telemetry.

### 12.3. Không sửa PromQL để chữa mọi lỗi “Datasource not found”

Khi UID trỏ sai, sửa query không giúp Grafana kết nối đúng backend. Khắc phục reference trước, sau đó kiểm tra metric schema.

## 13. Loki reference và LogQL trong JSON

~~~json
{
  "refId": "A",
  "datasource": {
    "type": "loki",
    "uid": "logs-prod"
  },
  "expr": "{env=\"prod\",service=\"checkout\"} |= \"error\"",
  "queryType": "range"
}
~~~

`queryType`, field names và các options khác có thể khác theo Grafana/Loki plugin version; đây là đoạn target minh họa.

### 13.1. Đúng UID nhưng sai labels

Một Loki datasource có thể query được, nhưng trong môi trường đích label là `app` chứ không phải `service`. Đây là lỗi metric/log schema, không phải UID. Kiểm tra Explore với Loki và log labels thực.

### 13.2. Log panel khác metric query

Loki có thể trả log streams hoặc kết quả số từ LogQL metric query như `rate()`. `type: logs` hay `type: timeseries` trong panel là lựa chọn visualization; UID `logs-prod` vẫn là datasource.

### 13.3. Không nhúng token/log secrets vào JSON

Dashboard JSON không nên chứa bearer token, API key hay raw log lines có dữ liệu nhạy cảm trong description/links. Backend credentials phải được quản lý ở datasource/hạ tầng.

## 14. Tempo reference và TraceQL trong JSON

Một target dùng Tempo có thể chứa:

~~~json
{
  "refId": "A",
  "datasource": {
    "type": "tempo",
    "uid": "traces-prod"
  },
  "queryType": "traceql",
  "query": "{ resource.service.name = \"checkout\" && duration > 500ms }"
}
~~~

Các field cụ thể như `query`, `queryType`, search options và trace-ID lookup phụ thuộc Tempo datasource plugin/version. Ví dụ trên chỉ dùng để **nhận diện datasource type/UID và query language**, không phải một payload đảm bảo import nguyên xi.

### 14.1. TraceQL không đổi thành PromQL

Nếu datasource UID được sửa từ `traces-prod` sang `metrics-prod` nhưng vẫn giữ TraceQL, target không hợp lệ. UID và plugin type phải thống nhất với cấu trúc target.

### 14.2. Cần phân biệt datasource và liên kết tới trace

Một panel có thể query Prometheus nhưng có data link mở trace ở Tempo thông qua exemplar/trace ID. **Tempo UID có thể nằm trong cấu hình data links hoặc datasource-level settings, không xuất hiện như target của panel metrics**. Không kết luận dashboard không dùng Tempo chỉ vì không tìm thấy target.type = tempo.

### 14.3. Tham chiếu cross-signal

Khi điều tra:
- Prometheus UID dùng cho error ratio/latency metrics.
- Loki UID dùng cho logs.
- Tempo UID dùng cho trace lookup.
- Links/derived fields/trace-to-logs có thể phụ thuộc cấu hình datasource **không nằm trong dashboard JSON**.

Bởi vậy kiểm kê JSON là bước đầu, không phải dependency scan toàn instance.

## 15. Dashboard variables và nguồn dữ liệu của biến

Biến dashboard thuộc cấu hình query UI và có thể tự có datasource reference. Ví dụ:

~~~json
{
  "templating": {
    "list": [
      {
        "name": "service",
        "type": "query",
        "datasource": {
          "type": "prometheus",
          "uid": "metrics-prod"
        },
        "query": "label_values(up, service)",
        "refresh": 2,
        "multi": true,
        "includeAll": true
      }
    ]
  }
}
~~~

Trong ví dụ này, mặc dù **panels** đều dùng Loki, dashboard vẫn cần Prometheus `metrics-prod` để tải danh sách services cho dropdown `$service`.

### 15.1. Variable type cũng là dữ liệu quan trọng

| Variable type | Có thể cần datasource reference? | Ví dụ |
|---|---|---|
| **Query** | Có | Danh sách service labels từ Prometheus |
| **Datasource** | Là lựa chọn một datasource theo plugin type | Chọn nguồn Prometheus giữa dev/prod |
| **Custom** | Thường không | Danh sách prod/staging tĩnh |
| **Constant** | Thường không | Giá trị cố định cho environment |
| **Text box** | Thường không | Người dùng nhập route |
| **Interval** | Không nhất thiết | Cửa sổ 1m/5m/15m |

### 15.2. Variable không phải datasource UID

`$service` và `$env` là **giá trị nội suy cho query**, không phải datasource UID. Một variable `$datasource` được khai báo kiểu datasource có ý nghĩa khác variable service.

### 15.3. Datasource variable

Nếu dashboard cho phép chọn Prometheus development hoặc production, có thể dùng một variable kiểu datasource. Panel/query tham chiếu giá trị biến đó theo cách tương thích plugin/version. **Giá trị được chọn phải đại diện một datasource thực sự và quyền được cấp**, không chỉ là tên hiển thị tùy ý.

### 15.4. Multi-value có thể khiến No data

Đọc `multi`, `includeAll`, `current` và query interpolation. Nếu target dùng matcher `service="$service"` cho multi-value, truy vấn có thể sai; trong trường hợp thích hợp nên dùng regex matcher và format tương thích. Đây là lỗi variable/query contract, tách biệt với UID.

## 16. Annotations cũng có datasource

Một annotation có thể sử dụng datasource nội bộ Grafana hoặc Prometheus/Loki khác.

Ví dụ phần Classic:

~~~json
{
  "annotations": {
    "list": [
      {
        "name": "Annotations & Alerts",
        "enable": true,
        "type": "dashboard",
        "datasource": {
          "type": "grafana",
          "uid": "-- Grafana --"
        }
      },
      {
        "name": "Deploy events",
        "enable": true,
        "datasource": {
          "type": "prometheus",
          "uid": "metrics-prod"
        }
      }
    ]
  }
}
~~~

### 16.1. Pseudo datasource

`-- Grafana --` là datasource nội bộ cho annotations/alerts theo ngữ cảnh. Không xử lý nó giống một Prometheus UID do admin provision.

### 16.2. Thiếu annotation datasource

Dashboard panels có thể chạy bình thường nhưng deployment annotations không hiển thị nếu annotation query datasource bị sai UID. Khi migrate, đừng bỏ qua `annotations.list[]`.

### 16.3. Annotation khác panel query

Các annotation queries giúp đánh dấu thời gian; chúng không nằm trong `panels[].targets`. Chỉ kiểm kê panel targets sẽ bỏ sót loại phụ thuộc này.

## 17. Dashboard links và data links: UID nhưng không phải UID datasource

Trong dashboard JSON có thể có:
- `links[]` tới dashboard khác hoặc URL ngoài.
- Panel links.
- Field data links trong `fieldConfig`.
- Library panel references.
- URLs mở Explore hoặc trace detail.

Ví dụ:

~~~json
{
  "links": [
    {
      "title": "Checkout drilldown",
      "type": "link",
      "url": "/d/checkout-drilldown/checkout-detail?var-service=checkout"
    }
  ]
}
~~~

### 17.1. Hai UID khác nhau trong cùng dashboard

Giả sử panel metrics dùng `metrics-prod`, link tới dashboard `checkout-drilldown`. Đó là:
- Datasource UID `metrics-prod`.
- Dashboard UID `checkout-drilldown`.

Nếu thực hiện find/replace mọi `uid` hoặc mọi giá trị gần chuỗi `checkout`, dễ phá liên kết không liên quan.

### 17.2. Links có thể tham chiếu nguồn ngoài JSON

Derived fields của Loki và trace-to-logs của Tempo thường được cấu hình tại datasource, không nhất thiết nằm trong dashboard JSON. Kiểm thử luồng metrics → logs → traces trên instance đích thay vì chỉ inspect JSON.

## 18. Library panel UID và phụ thuộc ngoài dashboard

Một panel được gắn từ Library panel có thể lưu reference riêng, ví dụ đoạn cấu trúc:

~~~json
{
  "id": 5,
  "title": "Shared request rate",
  "libraryPanel": {
    "name": "Shared request rate",
    "uid": "shared-rate-panel"
  }
}
~~~

### 18.1. Không nhầm `libraryPanel.uid`

`shared-rate-panel` là UID của **Library panel resource**. Nó không phải Grafana datasource. Một Library panel có query tham chiếu datasource khác, nhưng định nghĩa query có thể không được nhúng đầy đủ trong dashboard JSON bạn đang đọc.

### 18.2. Di chuyển sang instance khác

Bạn có thể cần:
1. Tạo/provision Library panel trong instance đích.
2. Kiểm tra library UID và quyền.
3. Gắn reference đúng.
4. Đảm bảo datasource UID của Library panel hợp lệ.
5. Kiểm tra dashboard sau import.

Một JSON có reference nhưng thiếu library resource có thể hiển thị panel lỗi.

### 18.3. Copy dashboard không bảo đảm deep-copy library resource

Save as dashboard có thể giữ tham chiếu Library panel cũ. Nếu bạn muốn bản độc lập, xác minh UI và thao tác unlink/detach theo phiên bản.

## 19. Ba định dạng JSON: đường dẫn tham chiếu khác nhau

### 19.1. Classic

~~~text
root
├─ uid                        -> dashboard UID
├─ panels[]
│  ├─ id                      -> panel numeric ID
│  ├─ datasource.uid          -> panel datasource UID
│  ├─ targets[].datasource.uid -> target datasource UID
│  └─ libraryPanel.uid        -> library panel UID (nếu có)
├─ templating.list[]
│  └─ datasource.uid          -> variable query datasource UID
└─ annotations.list[]
   └─ datasource.uid          -> annotation datasource UID
~~~

### 19.2. V1 Resource

~~~text
root
├─ apiVersion = dashboard.grafana.app/v1
├─ kind = Dashboard
├─ metadata.name              -> dashboard resource identifier
├─ metadata.annotations       -> folder / resource metadata
└─ spec                       -> phần lớn cấu trúc Classic
   ├─ uid                     -> dashboard UID trong Classic spec
   ├─ panels[]                -> panel/query references
   ├─ templating.list[]       -> variables
   └─ annotations.list[]      -> annotations
~~~

Không nhầm `metadata.uid` của resource với `metadata.name` hay `spec.uid`; đối chiếu API contract cho bản đang dùng. Theo Dashboard API mới, **`metadata.name` là identifier được dùng trên endpoint dashboard resource**, còn `metadata.uid` có thể là metadata do hệ thống cấp.

### 19.3. V2 Resource

~~~text
root
├─ apiVersion = dashboard.grafana.app/v2
├─ kind = Dashboard
├─ metadata.name               -> dashboard UID trong resource API
└─ spec
   ├─ title
   ├─ elements                 -> map các panel/library elements
   │  └─ panel-1
   │     └─ spec
   │        ├─ data            -> QueryGroup và query references
   │        └─ vizConfig       -> visualization config
   ├─ layout                   -> Grid/Rows/Tabs/AutoGrid...
   ├─ variables                -> dashboard variables
   ├─ annotations
   ├─ links
   └─ timeSettings
~~~

**Quan trọng:** V2 **không** đọc bằng công thức `spec.panels[].targets[]` của V1. Panel elements có thể được đặt trong layout bằng tên tham chiếu, còn mỗi query trong nhóm có datasource reference theo schema của V2.

## 20. Ví dụ wrapper V1 Resource

~~~json
{
  "apiVersion": "dashboard.grafana.app/v1",
  "kind": "Dashboard",
  "metadata": {
    "name": "checkout-observe",
    "annotations": {
      "grafana.app/folder": "services-folder"
    }
  },
  "spec": {
    "id": null,
    "uid": "checkout-observe",
    "title": "Checkout Observability",
    "panels": [
      {
        "id": 1,
        "type": "timeseries",
        "title": "Request rate",
        "datasource": {
          "type": "prometheus",
          "uid": "metrics-prod"
        },
        "targets": [
          {
            "refId": "A",
            "expr": "up",
            "datasource": {
              "type": "prometheus",
              "uid": "metrics-prod"
            }
          }
        ]
      }
    ],
    "templating": {
      "list": []
    },
    "annotations": {
      "list": []
    },
    "time": {
      "from": "now-1h",
      "to": "now"
    },
    "schemaVersion": 42,
    "version": 1
  }
}
~~~

Đây là **đoạn mô hình để học cách đọc**, không phải payload đảm bảo đầy đủ mọi trường bắt buộc của endpoint/phiên bản.

**Đường dẫn cần tìm:** `spec.panels[0].datasource.uid` hoặc `spec.panels[0].targets[0].datasource.uid`. Không chỉ tìm ở root.

## 21. Ví dụ wrapper V2 Resource

V2 phân biệt **định nghĩa element** với **vị trí element trong layout**. Dưới đây là khung minh họa phần nhận dạng, variables và layout; không dùng như một file triển khai production:

~~~json
{
  "apiVersion": "dashboard.grafana.app/v2",
  "kind": "Dashboard",
  "metadata": {
    "name": "checkout-observe"
  },
  "spec": {
    "title": "Checkout Observability",
    "variables": [],
    "annotations": [],
    "links": [],
    "timeSettings": {
      "from": "now-1h",
      "to": "now",
      "timezone": "browser"
    },
    "elements": {},
    "layout": {
      "kind": "GridLayout",
      "spec": {
        "items": []
      }
    }
  }
}
~~~

### 21.1. Chỗ chứa datasource reference trong V2

Các panel cụ thể được mô hình hóa dưới `spec.elements`. Trong Dashboard API v2:
- `spec.elements["panel-1"].spec.data` mô tả nhóm query.
- Mỗi query liên kết với datasource qua cấu trúc của query group, ví dụ thông tin **query group/plugin** và **datasource.name** là datasource UID.
- `spec.elements["panel-1"].spec.vizConfig` mô tả visualization.
- `spec.layout` quyết định panel xuất hiện ở vị trí nào.

Đường dẫn chi tiết tùy schema version/plugin. **Đối chiếu JSON thực vừa được export hoặc Swagger schema của Grafana instance**, không ép V2 theo shape `{"type":"prometheus","uid":"..."}` của Classic.

### 21.2. Vì sao không có `panels[]`?

V2 dùng `elements` và `layout`, hỗ trợ nhiều kiểu bố cục, tham chiếu elements và các khả năng mới. Nếu công cụ kiểm tra chỉ đọc `.panels[]` thì sẽ báo không có panels dù dashboard V2 có nhiều elements.

### 21.3. Đọc resource ngoài JSON

API có thể trả `status.conversion` khi chuyển model giữa V1 và V2 không thành công. Nếu báo conversion failed, không tiếp tục thay UID trên cấu trúc được chuyển đổi sai; đọc theo storedVersion và xử lý migration riêng.

## 22. Export cho chia sẻ ngoài và placeholder `__inputs`

Dashboard export/import theo các workflow cũ có thể có placeholder để người nhập chọn datasource khi import.

Ví dụ minh họa:

~~~json
{
  "__inputs": [
    {
      "name": "DS_PROMETHEUS",
      "label": "Prometheus",
      "type": "datasource",
      "pluginId": "prometheus",
      "pluginName": "Prometheus"
    }
  ],
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "${DS_PROMETHEUS}"
      },
      "targets": [
        {
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "${DS_PROMETHEUS}"
          },
          "expr": "up"
        }
      ]
    }
  ]
}
~~~

### 22.1. Placeholder không phải UID đã được resolve

`${DS_PROMETHEUS}` ở đây là **input placeholder**, không phải UID datasource thật. Import UI có thể yêu cầu người dùng map sang datasource đích. Một số Dashboard API mới **không tự resolve `__inputs`**; không gửi nguyên export-for-sharing tới API rồi kỳ vọng hệ thống tự thay UID.

### 22.2. `__requires` là metadata plugin dependency

Một export có thể có `__requires` mô tả plugin IDs/versions. Đây không phải danh sách datasource UID đang được panel tham chiếu. Đừng nhầm `__requires` là mapping backend đích.

### 22.3. Luôn kiểm tra JSON sau import

Ngay cả khi UI import hỏi chọn datasource và hoàn tất, cần mở JSON model bản được lưu, xem references đã resolve thành UID thật chưa, nhất là annotations, variables và panels Mixed.

## 23. Phân biệt dashboard variables với export placeholders

| Thứ | Ví dụ | Ai giải quyết? | Thời điểm |
|---|---|---|---|
| Dashboard variable | `$env`, `$service` | Grafana interpolation/query context | Khi query panel |
| Datasource variable | `$metrics_source` | Grafana chọn datasource theo dashboard | Khi panel/query chạy |
| Export input placeholder | `${DS_PROMETHEUS}` | Workflow import có mapping | Khi import |
| File provisioning UID | `uid: metrics-prod` | Grafana datasource provisioning | Khi tạo/cập nhật datasource |
| Dashboard UID | `uid: checkout-observe` | Grafana dashboard identity | Khi lưu/deploy |

Không đổi `$service` thành UID; không để placeholder `DS_PROMETHEUS` chưa được resolve trong dashboard production. Nếu có biến datasource, phải kiểm tra nó trả đúng loại plugin và có quyền truy cập.

## 24. Provision datasource bằng YAML với UID ổn định

Nếu muốn tái sử dụng cùng dashboard JSON ở nhiều môi trường, quản lý UIDs của datasources nhất quán có thể giúp giảm nhu cầu sửa JSON thủ công.

Ví dụ **minh họa**, không dùng endpoint này ngoài lab:

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus Production
    type: prometheus
    uid: metrics-prod
    access: proxy
    url: http://prometheus-demo:9090
    isDefault: false

  - name: Loki Production
    type: loki
    uid: logs-prod
    access: proxy
    url: http://loki-demo:3100

  - name: Tempo Production
    type: tempo
    uid: traces-prod
    access: proxy
    url: http://tempo-demo:3200
~~~

### 24.1. Vai trò của `uid`

UID ở datasource provisioning tạo một identity có thể được dashboard refs sử dụng. Nếu không định nghĩa UID, Grafana có thể sinh định danh riêng; khi deploy sang môi trường khác, chúng có thể không giống nhau.

### 24.2. Tách URL và UID

- UID dùng trong dashboard JSON để tham chiếu đối tượng datasource.
- URL trỏ tới backend thực trong môi trường.
- **Một UID thống nhất ở các instances có thể map tới các URL khác nhau** theo môi trường, nếu đó là thiết kế có chủ đích.
- Không để prod instance vô tình provision URL của dev hoặc ngược lại.

### 24.3. Không để secret ở dashboard

Datasource credentials được cấu hình trong hệ thống quản lý bí mật hoặc `secureJsonData` của provisioning theo chính sách. Không chép API token vào panel JSON, query literal hoặc URL data links.

### 24.4. Thay UID có thể phá nhiều dashboard

Một datasource bị đổi UID sau khi dashboard đã sử dụng sẽ khiến các refs cũ không tìm được nguồn. Trước khi rename/recreate datasource, cần lập danh sách consumers và kế hoạch migration.

## 25. Provision dashboard khác provision datasource

Grafana file provisioning dashboard dùng một provider YAML để nạp dashboard definitions từ một thư mục.

Ví dụ minh họa:

~~~yaml
apiVersion: 1
providers:
  - name: services-from-code
    orgId: 1
    folder: Services
    type: file
    disableDeletion: false
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards/services
~~~

### 25.1. Provider không sửa mọi UID giúp bạn

Provider nạp dashboard JSON theo file. Nếu JSON tham chiếu `metrics-prod` nhưng datasource không được tạo, dashboard vẫn lỗi. Cần provision datasource trước hoặc cùng pipeline có thứ tự rõ.

### 25.2. Dashboard UID quyết định đối tượng được cập nhật

Theo tài liệu Grafana provisioning, dashboard JSON có UID sẽ giúp Grafana tìm dashboard cùng UID và cập nhật khi file thay đổi. Nếu dùng nhầm UID của một dashboard khác, có rủi ro overwrite.

### 25.3. UI edits và source of truth

Khi `allowUiUpdates: false`, những thay đổi UI của provisioned dashboard bị hạn chế. Nếu cho phép sửa UI, một lần sync sau từ file vẫn có thể ghi đè thay đổi trong database. Quy định rõ Git/file hay Grafana UI là **nguồn chân lý**.

### 25.4. V2 Resource provisioning

Tài liệu Grafana hiện hành yêu cầu **Kubernetes resource format** để provision dashboards v2/dynamic dashboards. Không lấy Classic bare JSON rồi giả định nó luôn có thể provision dưới mọi chế độ V2. Đối chiếu format và tính năng phiên bản đích.

## 26. Mô hình migration dev → staging → production

~~~mermaid
flowchart LR
    G["Git dashboard source"] --> CI["Validate + review"]
    CI --> DEV["Dev Grafana"]
    CI --> STG["Staging Grafana"]
    CI --> PRD["Production Grafana"]
    DEV --> D1["Datasource UIDs<br/>dev mapping"]
    STG --> D2["Datasource UIDs<br/>staging mapping"]
    PRD --> D3["Datasource UIDs<br/>prod mapping"]
~~~

### 26.1. Hai chiến lược UID

**Chiến lược A — UIDs ổn định trên nhiều instances**

- Dashboard JSON dùng `metrics-primary`.
- Mỗi instance provision một Prometheus datasource UID `metrics-primary`.
- Backend URL/permissions khác theo môi trường.

Ưu điểm: ít rewrite JSON. Rủi ro: phải kiểm soát chặt mapping để không lẫn backend.

**Chiến lược B — UIDs khác theo môi trường**

- Dev: `metrics-dev`.
- Staging: `metrics-staging`.
- Prod: `metrics-prod`.
- Template/pipeline tạo JSON theo biến môi trường hoặc mapping rõ.

Ưu điểm: nhìn UID có thể biết môi trường, giảm nhầm trong một instance đa môi trường. Rủi ro: cần generator/validation chắc chắn.

### 26.2. Không có chiến lược thắng tuyệt đối

Lựa chọn phụ thuộc:
- Mỗi instance chỉ phục vụ một environment hay nhiều environments.
- Ai quản lý datasource provisioning.
- Quy trình cấp quyền và tenant isolation.
- Dashboard reuse/migration frequency.
- Khả năng review mapping trong CI.

### 26.3. Lập bảng mapping

| Logical role | Dev UID | Prod UID | Expected plugin |
|---|---|---|---|
| Metrics | `metrics-dev` | `metrics-prod` | prometheus |
| Logs | `logs-dev` | `logs-prod` | loki |
| Traces | `traces-dev` | `traces-prod` | tempo |

Đây là bảng **đầu vào review**, không phải chỉ thị replace chuỗi tự động trong mọi JSON.

## 27. Kiểm tra JSON không cần thay đổi dashboard

Có thể dùng một bản export **được phép** và công cụ đọc JSON trên máy lab. Các lệnh minh họa dưới đây chỉ để học cách kiểm tra, không thực thi trong phạm vi bài viết của worker.

### 27.1. Xác minh JSON hợp lệ

Nếu dùng `jq`:

~~~bash
jq -e . dashboard.json >/dev/null
~~~

Lệnh chỉ kiểm tra cú pháp. Nó **không** xác minh Grafana schema, plugin support hoặc quyền backend.

### 27.2. Đọc dashboard identity của Classic

~~~bash
jq '{id, uid, title, schemaVersion, version}' dashboard.json
~~~

Nếu JSON là V1 Resource:

~~~bash
jq '{apiVersion, kind, resourceName: .metadata.name, dashboardUid: .spec.uid, title: .spec.title}' dashboard-resource-v1.json
~~~

Nếu JSON là V2 Resource:

~~~bash
jq '{apiVersion, kind, resourceName: .metadata.name, title: .spec.title, elementNames: (.spec.elements | keys)}' dashboard-resource-v2.json
~~~

### 27.3. Tìm mọi object có property `datasource`

~~~bash
jq -r '
  .. | objects | .datasource?
  | select(type == "object")
  | [.type // "", .uid // "", .name // ""] | @tsv
' dashboard.json
~~~

Lệnh tìm theo cấu trúc tổng quát và in các object được đặt trong `datasource`. Nó **không** đảm bảo bao phủ V2 query references dùng schema khác, không báo đầy đủ đường dẫn nguồn và có thể thấy cả pseudo datasources. Cần review thủ công theo đúng model.

### 27.4. Liệt kê targets trong Classic

~~~bash
jq -r '
  .panels[]? as $panel
  | $panel.targets[]?
  | [
      ($panel.id | tostring),
      ($panel.title // ""),
      (.refId // ""),
      (.datasource.type // ""),
      (.datasource.uid // "")
    ]
  | @tsv
' dashboard.json
~~~

Nếu dashboard V1, thay đường dẫn nguồn từ `.panels` thành `.spec.panels`. Với V2, dùng `spec.elements` và query schema.

### 27.5. Không dùng replace toàn file theo chuỗi

Một lệnh như “thay mọi từ prod thành staging” có thể làm thay:
- Datasource UIDs.
- Metric label filters.
- Panel titles/descriptions.
- Dashboard links.
- Library panel UIDs.
- URLs và annotation text.

Phải sửa **đúng path thuộc đúng object**, có diff review và test. Ưu tiên sinh dashboard từ template hoặc cấu hình tham số hóa thay vì thay chuỗi mù.

## 28. Quy trình kiểm tra datasource references trước import

Dùng một checklist tuần tự:

1. Xác định JSON schema: Classic/V1/V2.
2. Xác định dashboard UID và folder dự kiến.
3. Ghi lại version/schemaVersion trong JSON.
4. Duyệt tất cả panel datasource refs.
5. Duyệt mọi query target.datasource refs.
6. Kiểm tra panel Mixed và expression datasource.
7. Kiểm tra variable query datasources.
8. Kiểm tra annotation datasources.
9. Kiểm tra Library panel references và dependency ngoài JSON.
10. Kiểm tra Explore/data links/trace links có UID hoặc URL khác.
11. Đối chiếu danh sách UID với datasources thực của instance đích.
12. Xác nhận plugin type của mỗi UID.
13. Xác nhận backend URL/tenant/environment là đích mong muốn.
14. Kiểm tra dashboard variables/label schema.
15. Kiểm tra người dùng sẽ có quyền query.
16. Chọn import strategy: tạo mới hay update đúng dashboard UID.
17. Import trong môi trường lab/staging trước.
18. Mở dashboard và kiểm tra cả giá trị lẫn datasource khi hover/query inspector.
19. Mở Explore Prometheus/Loki/Tempo để kiểm chứng từng luồng.
20. Ghi lại bản JSON/commit triển khai và cách rollback.

Không được bỏ qua bước 13 chỉ vì UID tồn tại — một UID đúng nhưng backend sai có thể gây nguy cơ hơn lỗi “không tìm thấy datasource”.

## 29. Phân biệt các thông báo lỗi khi JSON sai reference

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
|---|---|---|
| **Data source not found** | UID không tồn tại trong org/instance | So sánh `datasource.uid` với Settings/Data sources |
| **Plugin not found** | `type` không có plugin tương ứng | Kiểm tra plugin/version trên instance |
| **Permission denied** | User/backend không có quyền | Kiểm tra datasource permissions và tenant |
| **No data** | UID đúng nhưng query/labels/time range sai | Mở Query inspector/Explore |
| **Panel chỉ có A, thiếu B** | Target B dùng datasource UID khác | Duyệt `targets[]`, Mixed |
| **Dropdown service trống** | Variable query datasource UID hỏng | Xem `templating.list[].datasource` |
| **Mất deploy markers** | Annotation datasource không map | Xem `annotations.list[]` |
| **Trace link hỏng** | Tempo datasource/link UID sai hoặc trace không còn | Kiểm tra link/Tempo settings |
| **Library panel không render** | Missing library UID/resource | Kiểm tra Library panel dependency |
| **Import overwrite dashboard khác** | Trùng dashboard UID | Dừng và xác minh mục đích |
| **Import không hỏi chọn datasource** | JSON không có `__inputs` hay khác workflow | Kiểm tra UID thật đã phù hợp chưa |
| **API từ chối JSON có `__inputs`** | Placeholder chưa được resolve | Export dạng as-code, resolve trước API |
| **V2 parser nói không có panels** | Công cụ chỉ đọc `panels[]` | Dùng `spec.elements` |
| **Version conflict 409** | Dashboard/resource đã thay đổi | Đọc lại metadata, dùng cơ chế concurrency đúng |
| **Chart đổi đơn vị sau import** | FieldConfig/transformations khác | Inspect Data và overrides |
| **URL sau import khác mong đợi** | Dashboard UID/title/folder khác | Kiểm tra `uid`, folder, links |
| **Data xuất hiện từ environment sai** | UID trùng nhưng mapping endpoint sai | Kiểm tra datasource settings/backend |
| **Alert liên quan không xuất hiện** | Dashboard JSON không bao gồm toàn bộ alert rule resources | Kiểm tra Grafana Alerting resources riêng |

### 29.1. Cần ưu tiên lỗi nào?

- **403/permissions**: kiểm tra quyền, không đổi UID để vượt chính sách.
- **404/data source not found**: kiểm tra reference và tạo nguồn đúng quy trình.
- **No data**: xác minh dữ liệu, time range, variable query và label semantics.
- **Wrong environment**: dừng rollout, kiểm tra mapping ngay vì có thể hiển thị sai dữ liệu nhạy cảm.

## 30. Phân biệt JSON dashboard với quyền và cấu hình nguồn

Một lỗi phổ biến là tin rằng commit dashboard JSON vào Git cũng triển khai:
- Prometheus/Loki/Tempo server.
- Datasource credentials.
- User/team/folder permissions.
- Tenant isolation.
- Grafana alert rules mới.
- Derived fields của Loki và trace-to-logs của Tempo.
- Một số plugin resources hoặc Library panel definitions.

Những thành phần này có **resource/configuration riêng**. Dashboard JSON có thể trỏ tới chúng, nhưng không tự tạo mọi dependency.

### 30.1. Dependency graph cần có cả nội dung ngoài JSON

~~~mermaid
flowchart LR
    C["Dashboard JSON"] --> DS["Datasource UIDs"]
    C --> LIB["Library panel UIDs"]
    C --> LINK["Dashboard links"]
    DS --> CFG["Datasource settings"]
    CFG --> END["Backend endpoint + credentials"]
    END --> TEN["Tenant + RBAC"]
    LIB --> LQ["Library panel queries"]
    LINK --> DST["Destination dashboard UID"]
~~~

### 30.2. Runtime authorization khác config identity

Một datasource UID hợp lệ không phải bằng chứng người xem có quyền. Khi tài khoản chỉ có Viewer hoặc khi backend dùng tenant headers, cần test với account tương ứng. Không đưa secret vào JSON để “chữa” quyền thiếu.

## 31. Kiểm tra an toàn trước khi commit JSON vào Git

Dashboard JSON có thể chứa thông tin nhạy cảm dù không chứa datasource password:

- PromQL/LogQL/TraceQL nhắc tới service, tenant, customer labels.
- Dashboard titles, descriptions, annotations và alert links.
- Internal URLs trong panel/data links.
- Hostnames, paths và endpoint names.
- Text panel nội bộ.
- Variable defaults chứa IDs/ngữ cảnh nhạy cảm.
- JSON của plugin tùy biến với fields không mong muốn.

### 31.1. Secret handling

Không commit:
- API keys, bearer tokens.
- Cookies.
- Client secrets.
- Passwords, database credentials.
- Raw logs/traces có PII.
- Authorization headers.
- Snapshot URLs chứa nội dung cần hạn chế.

### 31.2. Least privilege

Dùng service account có quyền tối thiểu để triển khai. Datasource credentials cần được quản lý ngoài dashboard, ví dụ secret manager hoặc provisioning `secureJsonData` theo chính sách. Tránh hardcode endpoint/tenant nhạy cảm trong dashboard repository công khai.

### 31.3. Review diff theo nghĩa, không chỉ cú pháp

Một diff JSON có thể thay UID đúng 1 dòng nhưng ảnh hưởng mọi panels. Ghi trong pull request:
- Đổi logical datasource nào?
- UID cũ → UID mới?
- Backend environment đích?
- Danh sách panel/variable/annotation bị tác động?
- Kết quả kiểm thử?
- Rollback plan?

## 32. Thực hành A — Đọc một Classic dashboard

**Mục tiêu:** Từ JSON, tìm đúng dashboard UID và datasource UID.

### 32.1. Dữ liệu lab

Dùng ví dụ Classic ở mục 5; không cần kết nối backend thật.

### 32.2. Bước thực hiện

1. Xác định ba trường root `id`, `uid`, `title`.
2. Giải thích vì sao `id: null` không có nghĩa thiếu dashboard UID.
3. Tìm `panels[0].datasource.uid`.
4. Tìm `panels[0].targets[0].datasource.uid`.
5. Tìm `panels[1].datasource.uid`.
6. Ghi loại plugin của mỗi UID.
7. Tìm biến `env` trong `templating.list`.
8. Ghi sự khác biệt giữa `schemaVersion` và `version`.
9. Giải thích mục đích `gridPos`.
10. Lập bảng mapping UID và logical role.

**Kết quả mong đợi:**
- Dashboard UID = `checkout-observe`.
- Prometheus UID = `metrics-prod`.
- Loki UID = `logs-prod`.
- Không được coi `refId: A` hoặc `id: 1` là datasource UID.

## 33. Thực hành B — Tìm UID ẩn trong Mixed và variable

**Mục tiêu:** Không bỏ sót datasource khi panel query nhiều nguồn.

1. Đọc JSON Mixed ở mục 10.
2. Ghi panel-level datasource có phải backend vật lý không.
3. Ghi UID của target A, target B.
4. Nêu vì sao chỉ thay `-- Mixed --` không giải quyết lỗi target.
5. Thêm ví dụ variable query với `datasource.uid = metrics-prod` như mục 15.
6. Giả định chỉ `metrics-prod` bị thiếu ở instance đích.
7. Dự đoán những phần nào lỗi: Prometheus target, variable, có thể cả panel phụ thuộc variable.
8. Dự đoán Loki target có thể vẫn query được nếu không phụ thuộc biến từ Prometheus.
9. Lập danh sách kiểm tra trước import.
10. Giải thích vì sao không nên tìm/replace mọi từ `prod`.

**Tiêu chí đạt:** Học viên phân biệt panel-level, target-level và variable-level datasource refs và tìm được mọi UID quan trọng.

## 34. Thực hành C — So sánh Classic, V1 và V2

**Mục tiêu:** Biết đọc đúng vị trí theo từng model.

1. Mở ví dụ Classic ở mục 5.
2. Mở V1 Resource ở mục 20.
3. Mở V2 Resource ở mục 21.
4. Với Classic: chỉ vị trí root `panels`.
5. Với V1: chỉ vị trí `spec.panels`.
6. Với V2: chỉ vị trí `spec.elements` và `spec.layout`.
7. Xác định trong V2 vị trí tên element, nơi mô tả query/data và nơi mô tả visualization.
8. Giải thích vì sao script chỉ đọc `.panels[]` không áp dụng được cho V2.
9. Ghi nơi sẽ tham khảo Swagger/schema của Grafana khi field bên trong QueryGroup chưa rõ.
10. Nêu cách nhận biết dashboard UID trong resource API.

**Tiêu chí đạt:** Không trộn path Classic với V2; nhận biết `metadata.name` ở Resource API và UID datasource nằm ở query/data binding.

## 35. Thực hành D — Kiểm tra import vào production (mô phỏng)

**Mục tiêu:** Lập kế hoạch mapping và xác minh hậu import, không đụng production thật.

### 35.1. Bài toán

Dev có:
- `metrics-dev` (Prometheus).
- `logs-dev` (Loki).
- `traces-dev` (Tempo).

Prod có:
- `metrics-prod`.
- `logs-prod`.
- `traces-prod`.

### 35.2. Quy trình

1. Lập bảng mapping theo logical roles.
2. Xem dashboard UID: cập nhật dashboard cũ hay tạo bản mới?
3. Kiểm tra plugin type trước mỗi ánh xạ.
4. Kiểm tra panel-level và target-level references.
5. Kiểm tra variables và annotations.
6. Kiểm tra mixed-panel references.
7. Kiểm tra library-panel UIDs riêng.
8. Kiểm tra dashboard/data links sang Tempo và Loki.
9. Mô tả rủi ro khi UID trỏ backend staging trong production.
10. Chỉ import vào lab/staging nếu được cho phép.
11. Mở Query inspector để xác nhận nguồn query.
12. Ghi lại kết quả và rollback strategy.

**Tiêu chí đạt:** Học viên chứng minh import không chỉ là sửa tên datasource trên UI, mà là đảm bảo toàn bộ dependency graph nhất quán.

## 36. Thực hành E — Review provisioning JSON/YAML

**Mục tiêu:** Phân biệt cấu hình datasource với cấu hình dashboard.

1. Đọc datasource YAML ở mục 24.
2. Ghi ba UIDs và ba plugin types.
3. Giải thích `url` là endpoint, không phải UID.
4. Đọc dashboard provider YAML ở mục 25.
5. Xác định thư mục chứa dashboard definitions.
6. Nêu vì sao provider không tự tạo Prometheus/Loki/Tempo.
7. Mô tả thứ tự triển khai: datasource trước, dashboard sau.
8. Giải thích vì sao sửa UI có thể bị provisioning ghi đè.
9. Nêu tác dụng của stable dashboard UID.
10. Thiết kế bước validate JSON syntax và kiểm tra UID mapping trong CI.

**Tiêu chí đạt:** Học viên phân biệt được *dashboard definition*, *datasource configuration* và *provider configuration*; không commit secrets vào dashboard JSON.

## 37. Tình huống điều tra hoàn chỉnh: checkout không có logs sau import

### 37.1. Triệu chứng

Một dashboard `Checkout Observability` import thành công. Panel request rate hiện dữ liệu; panel logs báo Data source not found; panel Trace button mở không đúng Tempo.

### 37.2. Giả thuyết

- Panel Prometheus UID đúng.
- Panel Loki vẫn trỏ `logs-dev`.
- Tempo link hoặc datasource-level derived field/trace-to-logs chưa chuyển.
- Dashboard JSON hợp lệ nhưng các external references không đầy đủ.

### 37.3. Cách điều tra

1. Xác nhận JSON schema.
2. Đọc dashboard UID, folder và tên panel.
3. Kiểm tra request-rate target.datasource.uid.
4. Kiểm tra logs-panel target.datasource.uid.
5. Kiểm tra datasource `logs-dev` có tồn tại ở prod không.
6. Kiểm tra Loki datasource `logs-prod` có đúng tenant/labels không.
7. Xác minh data link mở trace được cấu hình ở đâu.
8. Kiểm tra Tempo datasource UID và TraceQL/trace ID lookup.
9. Xem derived fields của Loki và trace-to-logs của Tempo nếu được cấp quyền.
10. Kiểm tra với tài khoản Viewer thật, không chỉ admin.
11. Ghi nhận fix trong JSON mapping và cấu hình datasource riêng.
12. Reimport/redeploy theo pipeline, xác minh lại.

### 37.4. Kết luận

Lỗi có thể trải qua **nhiều lớp**: UID sai, datasource tồn tại nhưng backend sai, thiếu quyền, labels khác nhau hoặc links ngoài dashboard. Phải tách từng lớp để không “sửa” nhầm query vốn đúng.

## 38. Câu hỏi tự kiểm tra

**Câu 1.** Trong Classic JSON, root `uid` và `panels[0].datasource.uid` khác nhau như thế nào?

**Câu 2.** `id` của dashboard khác `uid` ra sao?

**Câu 3.** `schemaVersion` khác `version` thế nào?

**Câu 4.** Nếu `datasource.type` là `prometheus`, có chắc UID `metrics-prod` tồn tại không?

**Câu 5.** Vì sao panel `type: timeseries` không chứng minh nó truy vấn Prometheus?

**Câu 6.** Với Mixed panel, cần tìm datasource ở đâu?

**Câu 7.** Tại sao một dashboard có panels Loki nhưng vẫn cần Prometheus datasource cho variable?

**Câu 8.** Annotation query có thể có UID riêng không?

**Câu 9.** `libraryPanel.uid` là UID của tài nguyên nào?

**Câu 10.** V1 Resource chứa Classic dashboard ở đâu?

**Câu 11.** V2 Resource có `spec.panels[]` như Classic không?

**Câu 12.** Trong Resource Dashboard API mới, trường nào định danh resource dashboard trên endpoint?

**Câu 13.** Placeholder `${DS_PROMETHEUS}` có phải UID production thật không?

**Câu 14.** Tại sao `__inputs` có thể không được resolve khi gọi API trực tiếp?

**Câu 15.** Cùng UID giữa dev và prod có nghĩa trỏ cùng một backend không?

**Câu 16.** Nếu import báo trùng dashboard UID, có nên overwrite ngay không?

**Câu 17.** Vì sao sửa `url` trong dashboard JSON không phải cách đổi Prometheus endpoint?

**Câu 18.** Vì sao script tìm `.panels[].datasource.uid` không đủ kiểm tra V2 và Mixed?

**Câu 19.** Nếu panel No data nhưng không báo Data source not found, cần kiểm tra thêm gì?

**Câu 20.** Dashboard JSON có tự triển khai credentials, RBAC và tenant isolation không?

### Gợi ý đáp án

1. Root UID định danh dashboard; nested UID định danh datasource.
2. ID là số nội bộ; UID là định danh có thể được giữ ổn định cho URL/API.
3. schemaVersion mô tả model format; version là phiên bản chỉnh sửa dashboard.
4. Không, cần kiểm tra datasource trong instance/org đích.
5. Timeseries là visualization, không phải loại backend.
6. Ở panel-level và **từng** `targets[].datasource`, kể cả expressions.
7. Variable query có thể dùng nguồn riêng với panel data.
8. Có; annotations.list có thể tham chiếu datasource riêng.
9. Library panel resource, không phải datasource.
10. Bên trong `spec`.
11. Không theo cấu trúc chính; V2 dùng `spec.elements` và `spec.layout`.
12. `metadata.name` theo Dashboard Resource API.
13. Không; đó là import input placeholder cần được resolve.
14. Không phải endpoint/API nào cũng thực hiện UI import mapping.
15. Không, URL/backend config ở mỗi instance có thể khác.
16. Không; xác minh muốn tạo mới hay cập nhật dashboard có chủ đích.
17. Endpoint thuộc datasource settings/provisioning, dashboard chỉ tham chiếu UID.
18. V2 không có path đó, Mixed còn UIDs ở query level.
19. Query, labels, variables, time range, backend retention, permissions.
20. Không; chúng là các cấu hình và chính sách độc lập.

## 39. Checklist review JSON trước khi commit/import

- [ ] Xác định đúng schema: Classic, V1 Resource hay V2 Resource.
- [ ] Dashboard UID đúng mục tiêu create/update.
- [ ] Numeric dashboard ID được xử lý đúng khi copy/import.
- [ ] Không nhầm `schemaVersion` với `version`.
- [ ] Đã đọc metadata/folder/organization context.
- [ ] Mọi panel-level datasource đều có type/UID phù hợp.
- [ ] Mọi query target được kiểm tra riêng, không chỉ panel default.
- [ ] Mixed panel có đủ UID cho từng query.
- [ ] Annotation datasources đã được kiểm tra.
- [ ] Variable query datasources đã được kiểm tra.
- [ ] Datasource variables có plugin type/value đúng.
- [ ] Export `__inputs` đã được resolve khi cần.
- [ ] `__requires` không bị hiểu nhầm là datasource mapping.
- [ ] V2 đọc `elements/layout` thay vì Classic `panels`.
- [ ] Library panel UIDs được phân loại riêng và resources tồn tại.
- [ ] Dashboard/data links có destination UID và URL hợp lệ.
- [ ] UID đích tồn tại trong đúng Grafana organization/instance.
- [ ] Datasource UID trỏ đúng environment/backend, không chỉ cùng tên.
- [ ] Plugin type khớp query language và plugin được cài.
- [ ] Metric/log/trace schema tương thích.
- [ ] Backend permissions và tenant isolation được kiểm tra.
- [ ] Không có secrets/token/PII trong JSON.
- [ ] Dashboard provider và datasource provisioning được phân biệt.
- [ ] Provisioning source of truth được xác định.
- [ ] Không overwrite dashboard trùng UID ngoài ý định.
- [ ] JSON cú pháp hợp lệ và schema tương thích Grafana đích.
- [ ] Có test No data, datasource missing, permission denied.
- [ ] Có diff review, owner và rollback.
- [ ] Sau import đã kiểm tra Explore, Query inspector và data links.
- [ ] Đã lưu/reload, đối chiếu cùng dashboard UID và datasources thực.

## 40. Tài liệu tham khảo chính thức

- **Grafana Dashboard JSON model:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/ — phân biệt Classic, V1 Resource và V2 Resource, các trường dashboard và đường vào JSON Model.
- **Grafana Dashboard API:** https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/ — Dashboard Resource API v1/v2, `metadata.name`, `spec`, cấu trúc elements/layout và xử lý conversion.
- **Grafana provisioning:** https://grafana.com/docs/grafana/latest/administration/provisioning/ — provisioning data sources và dashboards, UID ổn định, provider files và cảnh báo overwrite.
- **Grafana Import dashboards:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/import-dashboards/ — import JSON và lựa chọn datasource/UID.
- **Grafana Observability as Code:** https://grafana.com/docs/grafana/latest/as-code/ — những phương thức quản lý dashboards và các tài nguyên Grafana bằng code.
- **Grafana Foundation SDK key concepts:** https://grafana.com/docs/grafana/latest/as-code/foundation-sdk/foundation-sdk-key-concepts/ — `DataSourceRef` có `type` và `uid`, builders cho dashboards/panels/queries.
- **Grafana data source UID format:** https://grafana.com/whats-new/2025-05-05-enforcing-stricter-data-source-uid-format/ — quy tắc UID nghiêm ngặt hơn ở các phiên bản mới.

Ví dụ JSON trong bài được đơn giản hóa có chủ đích để dễ nhận biết từng trường. Khi thực hiện import/provision, luôn xuất và kiểm thử bằng Grafana instance thực của tổ chức, vì các plugin và mô hình dashboard có thể thay đổi theo phiên bản.

## 41. Ghi nhớ

**Đọc dashboard JSON là đọc một bản đồ quan hệ, không chỉ tìm một UID.** Trước hết nhận dạng Classic, V1 Resource hoặc V2 Resource; tìm dashboard identity, panel/element, query target, variables, annotations, links và library references. Trong Classic, datasource thường xuất hiện dưới dạng object `{"type":"prometheus","uid":"metrics-prod"}` ở cả cấp panel và target. Với V1, phần này nằm trong `spec`; với V2, panel và query được mô hình hóa trong `spec.elements` còn vị trí hiển thị nằm trong `spec.layout`.

**Đừng đánh đồng các định danh.** Dashboard UID, datasource UID, Library panel UID, panel numeric ID và query refId có ý nghĩa khác nhau. Datasource UID trỏ tới một đối tượng được cấu hình riêng với backend URL, authentication và tenant. Nó không bảo đảm truy vấn thành công, không cấp quyền và không chứng minh môi trường đúng.

**Migrate an toàn nghĩa là kiểm kê và kiểm chứng đủ phụ thuộc.** Kiểm tra tất cả panel/target/variable/annotation references, placeholder import và mapping datasource provisioning; đối chiếu plugin type, backend, quyền, metric/log/trace schema. Khi update dashboard-as-code, dùng diff review, test staging và rollback; không replace UID mù hoặc overwrite khi chưa xác nhận đối tượng. Một dashboard được đọc đúng là dashboard mà bạn có thể trả lời rõ **nó là tài nguyên nào, panel nào truy vấn nguồn nào, nguồn đó được định danh ra sao, và việc chuyển môi trường sẽ ảnh hưởng tới những gì**.
