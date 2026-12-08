# Kiểm tra tính hợp lệ, import và khả năng quay lui trước khi phát hành

## 1. Vì sao dashboard bằng mã cần một cổng kiểm định trước release?

Một nhóm SRE lưu dashboard Grafana dưới dạng JSON trong Git và triển khai tự động. Một pull request sửa panel “Tỷ lệ HTTP 5xx của checkout” chỉ đổi vài dòng, CI xác nhận JSON hợp lệ, pipeline báo triển khai thành công. Tuy nhiên:

- Biểu thức PromQL đã đổi từ **tỷ lệ** sang **số lỗi/giây** nhưng unit vẫn là phần trăm.
- Datasource UID trong JSON là UID staging, khác production.
- Biến `environment` chọn `All` dẫn tới dữ liệu nhiều môi trường.
- Link từ log Loki sang trace Tempo tham chiếu UID cũ.
- Bản mới ghi đè cùng dashboard UID nhưng không có bản cấu hình trước đó để khôi phục nhanh.
- Người trực có quyền Viewer thấy lỗi `Access denied`, còn tài khoản dùng trong pipeline vẫn xem bình thường.

Ở đây, **JSON hợp lệ chưa bảo đảm dashboard dùng được** và **import thành công chưa bảo đảm dashboard an toàn để phát hành**. Một quy trình dashboard-as-code đúng phải kiểm tra cả cấu trúc, ngữ nghĩa truy vấn, nguồn dữ liệu, quyền, khả năng sử dụng và đường quay lui.

Bài này thuộc chương **Dashboard bằng mã** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Trọng tâm ở đây là **kiểm tra tính hợp lệ, import và khả năng quay lui trước khi phát hành** một dashboard được quản lý bằng mã.

> **Quy tắc:** Chỉ coi một bản dashboard đủ điều kiện phát hành khi **cấu hình kiểm tra được**, **chạy được trong môi trường đích**, **đúng dữ liệu và quyền của người dùng**, và **có thể quay lại bản tốt đã biết bằng quy trình được diễn tập**.

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **JSON parse**, **kiểm tra schema**, **kiểm tra ngữ nghĩa** và **kiểm thử thực thi trên Grafana**.
2. Nhận diện các thành phần quan trọng của dashboard model: `uid`, `title`, `schemaVersion`, `panels`, `targets`, `datasource`, `templating`, `fieldConfig`, `transformations` và `links`.
3. Phân biệt **dashboard JSON** với **file provisioning provider YAML** và tài nguyên alerting/datasource provisioning riêng.
4. Tổ chức quy trình kiểm tra trước import: syntax → cấu trúc → tham chiếu → truy vấn → quyền → hiển thị.
5. Lựa chọn phương thức import: UI, API hoặc file provisioning, hiểu tác động của UID, version, folder và nguồn chân lý.
6. Thử import và smoke test trong staging tương đồng production, kể cả Prometheus, Loki, Tempo và các liên kết điều tra.
7. Xác định **điều kiện Go/No-Go**, kiểm tra sau triển khai và khả năng dừng/khôi phục.
8. Xây dựng rollback plan cho dashboard file/API/provisioning, không nhầm rollback JSON với rollback dữ liệu telemetry.
9. Kiểm tra quyền Viewer/Editor, credentials trong pipeline, biến dashboard, hạn chế tenant, chia sẻ và export.
10. Lập bằng chứng CI/release và thực hành mô phỏng sự cố import sai datasource UID.

## 2. Tư duy “dashboard là một artifact triển khai được”

Một dashboard-as-code nên được quản lý giống một thành phần vận hành có phiên bản:

| Thành phần | Câu hỏi cần kiểm chứng | Ví dụ |
|---|---|---|
| **Mã nguồn** | Bản nào là source of truth? | JSON hoặc khai báo từ công cụ IaC trong Git |
| **Artifact** | File được import có đúng bản đã review? | Commit hash, checksum, build artifact |
| **Ranh giới môi trường** | Staging và production khác UID/endpoint nào? | Datasource UID, folder, tenant |
| **Ngữ nghĩa** | Panel có trả đúng câu hỏi? | 5xx ratio, p95, requests/s |
| **Runtime** | Grafana có tải và truy vấn thực? | Panels không lỗi, links hoạt động |
| **Bảo mật** | Người nhận xem đúng phạm vi? | Viewer, backend tenant |
| **Khả năng phục hồi** | Nếu hỏng, quay lại bản nào? | Last known good và rollback procedure |
| **Quan sát sau phát hành** | Ai phát hiện và xử lý lỗi? | Owner, release log, alerts, runbook |

Không có một công cụ CI nào tự thực hiện đầy đủ mọi lớp. Lint JSON có thể chạy tự động; kiểm tra service SLO hay trải nghiệm NOC có thể cần người có thẩm quyền kiểm chứng.

### 2.1. Các mức kiểm định

| Mức | Kiểm tra | Có thể phát hiện | Chưa chứng minh |
|---|---|---|---|
| **L0 – Cú pháp** | JSON parse / YAML parse | Thiếu dấu phẩy, sai chuỗi | Grafana hỗ trợ schema |
| **L1 – Cấu trúc** | UID, panels, targets, fields | Trường thiếu, ID trùng | Query chạy và đúng |
| **L2 – Tham chiếu** | Datasource UID, library panels, plugins, links | ID không tồn tại/không map | Có quyền và dữ liệu |
| **L3 – Ngữ nghĩa** | PromQL/LogQL/TraceQL, unit, transformations | Rate khác ratio, seconds khác ms | Backend trả kết quả |
| **L4 – Runtime** | Import staging, render, query, Explore | Panel lỗi, No data, plugin mismatch | Quyền mọi persona phù hợp |
| **L5 – Vận hành & an toàn** | Viewer, negative scope, rollback, monitoring | Quyền rộng, lỗi linkage, khó khôi phục | Hết mọi rủi ro trong tương lai |

Các lớp nên chạy theo thứ tự chi phí tăng dần. Khi JSON syntax đã sai, chưa cần import để xem UI. Ngược lại, một pipeline chỉ có L0/L1 **không đủ** để phát hành dashboard critical.

### 2.2. Luồng thay đổi chuẩn

```mermaid
flowchart TD
    A[Thay đổi JSON / IaC qua pull request]
    B[Kiểm tra syntax và schema phù hợp]
    C[Kiểm tra UID, datasource, variables, links]
    D[Review query semantics và security]
    E[Import / provision ở staging]
    F[Smoke test panels, links, roles]
    G{Release gate đạt?}
    H[Chặn merge/deploy; sửa PR]
    I[Backup bản đang chạy; chốt rollback]
    J[Deploy production có kiểm soát]
    K[Kiểm tra sau deploy]
    L{Bất thường nghiêm trọng?}
    M[Rollback và xác minh hồi phục]
    N[Ghi release evidence, bàn giao]
    A --> B --> C --> D --> E --> F --> G
    G -->|Không| H --> A
    G -->|Có| I --> J --> K --> L
    L -->|Có| M
    L -->|Không| N
```

## 3. Hiểu đúng các loại cấu hình Grafana

### 3.1. Dashboard JSON

Dashboard JSON mô tả dashboard và panels: title, UID, queries, visualization, field options, variables, links, layout và metadata. **JSON được export từ Grafana ở phiên bản thực tế** là điểm xuất phát tốt khi muốn chỉnh và đưa vào Git.

Những bản Grafana khác nhau có thể hỗ trợ **dashboard model hoặc schema khác nhau**, bao gồm cấu trúc layout/scene mới và cách export khác. Không đưa JSON từ một phiên bản vào phiên bản khác rồi khẳng định mọi field sẽ giữ nguyên.

### 3.2. Dashboard file provisioning provider YAML

Trong cơ chế **file provisioning** truyền thống, một file YAML mô tả provider/folder/path để Grafana tải các dashboard JSON. File YAML đó **không chứa toàn bộ định nghĩa panels**. Datasource provisioning và alerting provisioning thường được quản lý qua những cấu hình/tài nguyên khác.

### 3.3. API payload không hoàn toàn giống raw JSON

Một số endpoint legacy nhận request body chứa **dashboard object lồng trong wrapper**, cộng metadata folder và cờ ghi đè. Những API/resource mới trong các phiên bản Grafana khác có shape và đường dẫn riêng. Vì vậy:

- Không gửi raw dashboard file tùy tiện vào mọi endpoint;
- Kiểm tra **API version, request schema, auth và quyền** tương ứng;
- Dùng công cụ/provider được triển khai trong tổ chức thay vì trộn các contract;
- Kiểm tra response và bản được lưu sau import;
- Không giả định endpoint legacy và resource API mới tương đương mọi tính năng.

### 3.4. Một artifact không chứa toàn bộ hệ thống

Dashboard JSON **không tự tạo** Prometheus/Loki/Tempo datasources, backend credentials, tenant isolation, recording rules, Grafana Alerting rules, plugins hoặc SSO roles. Một dashboard import thành công vẫn có thể không chạy vì các phụ thuộc đó chưa tồn tại.

| Cấu hình | Vai trò | Khi khôi phục cần nhớ |
|---|---|---|
| Dashboard definition | Panels/queries/layout/links | Import lại bản đúng |
| Datasource provisioning | URL/auth/UID/source settings | Phải khôi phục nếu UID/credential sai |
| Alerting provisioning | Alert rules/contact points/policies | Không suy từ dashboard JSON |
| Recording rules / metric pipeline | Định nghĩa series/aggregation | Dashboard cũ có thể thiếu series |
| IAM/RBAC/SSO/gateway | Ai đọc/sửa được data | Import JSON không cấp quyền đúng |
| Data retention | Dữ liệu Prometheus/Loki/Tempo còn bao lâu | Rollback dashboard không hồi sinh dữ liệu cũ |

## 4. Giải phẫu một dashboard JSON mang tính minh họa

Ví dụ sau chỉ nhằm **nhận diện các trường và quan hệ**, không phải dashboard hoàn chỉnh để import trực tiếp. Các trường tối thiểu, layout schema, metadata và datasource plugin contract cần export từ phiên bản Grafana thực tế.

```json
{
  "uid": "checkout-sli-prod",
  "title": "Checkout - SLI - Production",
  "description": "Metrics chính, links sang logs và traces",
  "schemaVersion": 0,
  "version": 1,
  "tags": ["checkout", "sre", "production"],
  "timezone": "browser",
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "refresh": "1m",
  "templating": {
    "list": [
      {
        "name": "environment",
        "type": "custom",
        "query": "production,staging",
        "current": {
          "text": "production",
          "value": "production"
        }
      }
    ]
  },
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "Tỷ lệ HTTP 5xx của checkout là bao nhiêu?",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-prod"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum(rate(http_requests_total{service=\"checkout\",status_code=~\"5..\"}[5m]))"
        }
      ],
      "fieldConfig": {
        "defaults": {
          "unit": "percent"
        }
      },
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 0,
        "y": 0
      }
    }
  ]
}
```

**Cố tình có lỗi ngữ nghĩa:** `expr` ở trên chỉ trả **số request HTTP 5xx/giây**, nhưng title và unit đang nói **tỷ lệ %**. Đây là ví dụ cho thấy JSON parse/syntax có thể đúng trong khi panel sai ý nghĩa. Ngoài ra, `schemaVersion: 0` và các fields minh họa không xác nhận đây là JSON phù hợp cho phiên bản nào; không import trực tiếp đoạn mẫu.

### 4.1. Các khóa cần rà soát

| Thành phần | Điều cần kiểm tra |
|---|---|
| `uid` | Ổn định, không trùng ngoài ý muốn, đúng mục đích |
| `title` | Dễ tìm, không hứa quá query, không lộ data nhạy cảm |
| `schemaVersion` | Do Grafana target hiểu; không gán bừa phiên bản |
| `version` | Cơ chế version/concurrency theo API/provider; không dùng như Git commit |
| `panels[].id` | Nhận diện panel, không xung đột hoặc lặp ngoài mong đợi |
| `type` | Visualization/plugin sẵn có ở target |
| `datasource` | UID/type thật, đúng môi trường/tenant |
| `targets` | Query expression, refId, format, time semantics |
| `fieldConfig` | Units, thresholds, value mappings |
| `transformations` | Thay đổi data frame/field sau query |
| `templating` | Variables, defaults, All/multi-value, interpolation |
| `links` / `dataLinks` | Dashboard/Explore URLs, variables, datasource UIDs |
| `gridPos` hoặc layout khác | Bố cục/version-compatible, không chồng/cắt |
| `time` / `refresh` | Relative/absolute range và tải backend |
| `annotations` | Mốc deploy/alert và datasource liên quan |

### 4.2. Kiểm tra các giả định thiết kế

Dashboard JSON chỉ là *cách biểu diễn*. Những quy tắc sau phải được xác minh độc lập:

- `0.04` là ratio 0–1 hay 4% sau nhân 100?
- `0.5` latency là seconds hay milliseconds?
- `rate(...[5m])` là requests/s hay tổng requests 5 phút?
- `sum by(service)` còn giữ label để làm legend không?
- Variable `environment` có được nội suy trong query và link không?
- Một data link tới Tempo có giữ trace ID đầy đủ không?
- Một viewer trong target organization có thể truy vấn datasource đó không?

## 5. Cổng L0: kiểm tra cú pháp trước import

### 5.1. JSON cần parse thành công

Những lỗi đơn giản vẫn có thể làm pipeline dừng:

- Thiếu/dư dấu phẩy hoặc dấu ngoặc;
- String không escape dấu `"` hay backslash;
- Dùng comment trong JSON chuẩn;
- File UTF-8 bị hỏng hoặc chứa dữ liệu không mong muốn;
- Trailing comma, ký tự không hợp lệ;
- File là response API wrapper nhưng được xử lý như raw dashboard, hoặc ngược lại.

Với máy có công cụ `jq`:

```bash
jq empty checkout-dashboard.json
```

Lệnh chỉ kiểm tra JSON có parse được; mã thoát không bằng 0 nghĩa là lỗi parse/IO. Nó **không validate Grafana schema** và **không chứng minh câu lệnh PromQL đúng**.

### 5.2. YAML cung cấp provider cũng phải parse

YAML có các lỗi khác JSON: thụt lề sai, duplicate keys tùy parser, chuỗi có ký tự đặc biệt, giá trị boolean bị diễn giải ngoài ý định. Vì vậy phải dùng **validator phù hợp với loại file** và kiểm tra schema provider sau parse.

### 5.3. Phân biệt các dấu PASS

```text
JSON parse: PASS
Grafana schema check: NOT RUN
Datasource references: NOT RUN
Query semantics: NOT RUN
Staging import: NOT RUN
Viewer and links: NOT RUN

Overall release readiness: NOT READY
```

Không đánh dấu toàn bộ release PASS chỉ nhờ một dòng linter xanh.

## 6. Cổng L1: kiểm tra cấu trúc và version tương thích

### 6.1. Khớp với schema của phiên bản đích

Khi Grafana nâng cấp, dashboard model/visualization có thể thay đổi. Một số fields được giữ vì tương thích ngược; một số fields được migrate hoặc không còn được plugin hiểu. Quy trình:

1. Xác nhận Grafana target version và edition;
2. Chọn phương thức dashboard JSON/export/schema đúng version;
3. Export một dashboard mẫu từ target để đối chiếu;
4. Dùng schema/linter hoặc provider validation phù hợp nếu tổ chức có;
5. So các trường bắt buộc, đúng kiểu và định dạng IDs;
6. Import thử vào staging đúng version;
7. Export/readback bản đã được Grafana chuẩn hóa rồi so thay đổi.

**Không gán một `schemaVersion` tùy ý để “qua kiểm tra”.** Trường này phải theo model được Grafana quản lý và chấp nhận ở target; khi có migration cần test thực, không suy từ con số.

### 6.2. Kiểm tra uniqueness và tham chiếu

| Kiểm tra | Tác hại nếu bỏ qua |
|---|---|
| Dashboard UID trùng giữa hai mục đích | Một import có thể ghi đè dashboard khác |
| Panel IDs trùng bất thường | Dashboard links/alert associations có thể nhầm |
| Datasource UID không có | Panel lỗi ngay khi runtime query |
| Library panel UID thiếu | Panel dùng chung không render/không đúng |
| Plugin visualization không cài/hỗ trợ | Panel unknown, data không được hiển thị |
| Dashboard links tới UID cũ | Người trực điều tra bị đưa tới bản sai/404 |
| Variable name chưa khai báo | Query nội suy sai/No data |
| Dashboard tags/folder metadata sai | Khó tìm hoặc quyền thực khác |
| Annotation query dùng datasource cũ | Mất mốc deploy/sự kiện |
| Timezone/time range không thống nhất | Diễn giải sai thời điểm xảy ra sự cố |

### 6.3. Kiểm tra cấu trúc khác kiểm tra logic

Ví dụ hai targets có `refId="A"` trong cùng một panel có thể gây trùng tham chiếu hoặc lỗi expression chain tùy schema/plugin. Một linter cấu trúc có thể phát hiện sự không nhất quán đó. Nhưng trường `expr` chứa một PromQL cú pháp đúng nhưng tính sai ratio vẫn cần review riêng.

### 6.4. Tách config khỏi bí mật

Không commit datasource password, bearer token, API key, client secret, cookie hoặc thông tin khách hàng vào dashboard JSON/provider YAML. Dùng cơ chế secret management, secure fields, môi trường triển khai và identity được phê duyệt. Một file JSON parse đúng nhưng chứa secret vẫn **không được phép phát hành**.

### 6.5. Kiểm tra mã có thể review được

- JSON được format nhất quán;
- Tránh diff noise từ metadata ngẫu nhiên hoặc thời gian export;
- Chỉ sửa fields có chủ đích;
- Ghi mục đích thay đổi và rủi ro trong PR;
- Không tự loại trường chưa hiểu khỏi bản export;
- Review đặc biệt với `uid`, datasource, permissions/deploy config, thresholds và links;
- Không trộn migration schema + sửa SLI + đổi UID trong một PR nếu có thể tách.

## 7. Cổng L2: ánh xạ datasource và phụ thuộc đúng môi trường

### 7.1. Datasource UID là một hợp đồng môi trường

Trong dashboard:

```json
{
  "datasource": {
    "type": "prometheus",
    "uid": "prometheus-prod"
  }
}
```

UID trên chỉ có ý nghĩa nếu instance Grafana target có nguồn đó và người dùng được phép query. Một dashboard clone từ staging có thể trỏ `prometheus-staging` nhưng title lại ghi Production. Cần kiểm tra:

- Datasource tồn tại, đúng type/plugin và đúng UID;
- URL/backend/tenant từ provisioning thực sự là môi trường đích;
- Recording rules/metrics/labels cần dùng đã có;
- Grafana user/service account và viewer có quyền;
- Source không dùng credential rộng ngoài scope;
- Truy vấn và time range trả dữ liệu thuộc đúng population.

### 7.2. Đừng hardcode nguồn trong nhiều nơi mà không kiểm tra

Datasource UID có thể nằm trong:

- Dashboard-level datasource/target panels;
- Mixed datasource targets;
- Template datasource variables;
- Annotation queries;
- Panel links/data links và Explore URL;
- Library panels hoặc plugin configuration.

Thay duy nhất một chuỗi `datasource.uid` ở đầu file chưa chắc sửa hết tham chiếu. Kiểm tra tất cả references trong model được target version sử dụng.

### 7.3. Mẫu ma trận tham chiếu

| Thành phần | Stage UID | Prod UID | Điều cần kiểm thử |
|---|---|---|---|
| Prometheus | `prometheus-stage` | `prometheus-prod` | Service labels, counter/histogram |
| Loki | `loki-stage` | `loki-prod` | Stream labels, tenant, derived fields |
| Tempo | `tempo-stage` | `tempo-prod` | Trace IDs, tenant, TraceQL |
| Dashboard UID | `checkout-sli-test` | `checkout-sli-prod` | Không ghi đè tài nguyên không liên quan |
| Folder | `SRE Test` | `SRE Production` | Quyền Viewer/Editor thực |

Các giá trị chỉ minh họa. Có tổ chức cố giữ datasource UID nhất quán giữa environments để giảm mapping. Dù dùng chiến lược nào, **phải xác minh UID→nguồn thực**, không chỉ “chuỗi đã đúng format”.

### 7.4. Ranh giới tenant không nằm ở variable

Variable `environment=production` và label selector `service="checkout"` không phải ranh giới bảo mật. Nếu datasource credential đọc được tenant khác, Viewer có thể có khả năng query dữ liệu ngoài phạm vi qua Explore hoặc dashboards khác. Import gate phải gồm kiểm thử backend authorization với test tenant theo chính sách.

### 7.5. Alerting và nguồn telemetry độc lập

Dashboard có thể hiển thị trạng thái Alerting/annotations và links alert. Nhưng **import dashboard không tự tạo đầy đủ Grafana alert rules, notification policies hoặc recording rules**. Nếu PR thay dashboard và alerting cùng lúc, phải xác định thứ tự phát hành, backup và rollback cho từng thành phần.

## 8. Cổng L3: kiểm tra truy vấn Metrics trong Prometheus

### 8.1. Một biểu thức PromQL đúng cú pháp vẫn có thể tính sai

Giả sử dashboard checkout cần ba câu hỏi:

1. Bao nhiêu request/giây?
2. Bao nhiêu phần trăm request trả HTTP 5xx?
3. p95 thời gian phản hồi là bao nhiêu?

Đây là ba phép tính **khác nhau**. Một query `sum(rate(http_requests_total{status_code=~"5.."}[5m]))` có thể trả số hợp lệ nhưng không phải error ratio. Kiểm tra **tên panel – query – unit – mẫu số – thời gian** là bắt buộc trước import.

### 8.2. Tốc độ yêu cầu/giây từ counter

Ví dụ labels/metric giả định:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="production"
  }[5m])
)
```

Kết quả là **requests/second** trung bình theo cửa sổ 5 phút trượt tại mỗi điểm đánh giá. Không đặt title “Số request trong 5 phút” và không đặt Unit là tổng số request. Nếu query dùng `increase(...[5m])` thì câu hỏi đổi thành **ước lượng mức tăng số request trong 5 phút**.

### 8.3. Tỷ lệ HTTP 5xx có tử và mẫu

```promql
100 *
sum(
  rate(http_requests_total{
    service="checkout",
    environment="production",
    status_code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout",
    environment="production"
  }[5m])
)
```

Ý nghĩa:

- Tử số: tốc độ HTTP 5xx/giây;
- Mẫu số: tốc độ tất cả HTTP requests/giây thuộc **cùng service/environment**;
- Nhân 100: kết quả ở miền phần trăm 0–100;
- Field unit phải đúng kiểu **Percent (0–100)**;
- Khi không có traffic hoặc mẫu số bằng 0, không ép thành 0% “khỏe” một cách mù quáng.

Nếu một service có 100 lỗi/10.000 requests (1%) và service khác 10 lỗi/100 requests (10%), tỷ lệ gộp đúng là **110/10.100 ≈ 1,09%**, không phải trung bình cộng 5,5%. Khi variable Multi-value hoặc All, phải kiểm tra query aggregation đang gộp hay tách services và đặt title tương ứng.

### 8.4. p95 latency từ classic histogram

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",
      environment="production"
    }[5m])
  )
)
```

Metric ví dụ là **classic histogram** với label `le`. Kết quả từ `_seconds_bucket` có đơn vị **seconds**. Nếu SLO cho phép 500 ms thì ngưỡng raw tương đương **0,5 s**; không đặt threshold 500 rồi gắn unit seconds. Có thể nhân 1000 để dùng milliseconds nhưng cần giữ cả query và field unit đồng nhất.

Khi datasource/ứng dụng chuyển sang **native histograms**, query classic histogram ở trên không tự động trở thành công thức đúng. Hãy xem định dạng metric hiện có, dùng query phù hợp với phiên bản Prometheus và kiểm chứng trực tiếp trên backend.

### 8.5. Kiểm tra query ở nhiều trạng thái

| Trạng thái dữ liệu | Điều cần kiểm tra |
|---|---|
| Traffic bình thường | Rate/tỷ lệ/p95 nằm trong miền hợp lý |
| Không có traffic | Không trả “0 lỗi = healthy” khi denominator không có |
| Counter reset | Dùng hàm counter phù hợp, không trừ snapshot thô |
| Label mới hoặc bị xóa | Query còn chọn đủ series đúng scope |
| Chọn nhiều services | Gộp tỷ lệ theo volume hay so từng service? |
| Histogram ít mẫu | p95 có độ tin cậy/độ phân giải ra sao? |
| Scrape/ingest chậm | Có No data/stale hoặc sample cũ không? |
| Range rất dài | Rate interval/step có làm mất spike quan trọng? |

### 8.6. Không nhầm test data source với test quyền

Một service account triển khai có thể query dữ liệu bằng credential rộng. Nhưng người trực chỉ có Viewer. Gate cần hai kiểm tra:

1. Query semantic đúng với **test data đã được xác nhận**;
2. Người dùng đại diện **thực sự được phép** và có thể query cùng phạm vi, không truy cập tenant khác.

Nếu chỉ pass bước đầu, chưa thể kết luận dashboard sẵn sàng bàn giao.

## 9. Cổng L3: kiểm tra Logs trong Loki

### 9.1. Log line không mặc nhiên là request hoặc incident

Ví dụ tìm log checkout chứa từ `timeout`:

```logql
{service_name="checkout", environment="production"}
  |= "timeout"
```

Kết quả là **danh sách dòng log phù hợp** trong khoảng thời gian đã chọn. Nó không chứng minh mỗi dòng tương đương một request timeout, cũng không đảm bảo logs được thu đầy đủ nếu ứng dụng sampling, drop hoặc giới hạn ingestion.

Đếm số dòng log trong cửa sổ:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="production"}
      |= "timeout" [5m]
  )
)
```

Title đúng: **“Có bao nhiêu dòng log chứa timeout trong 5 phút?”**. Không đặt title **“Tỷ lệ request timeout (%)”** nếu không có population/mẫu số request.

### 9.2. Khi import từ staging sang production

Kiểm tra:

- Labels có còn là `service_name` / `environment` không?
- Parser JSON/logfmt và fields trong pipeline có thay đổi?
- Datasource UID và Loki tenant đúng?
- LogQL lọc đúng stream, tránh scan quá rộng?
- Time range và retention đủ để có dữ liệu?
- Có log samples đã được kiểm chứng để thực hiện smoke test?
- Data link từ log field `trace_id` sang Tempo còn hoạt động?
- Logs panel có vô tình hiển thị tokens/PII trên wallboard không?

### 9.3. No data của Loki khác lỗi quyền

Không có log entries trong một khoảng không đồng nghĩa datasource permission lỗi. Ngược lại, lỗi 401/403 từ gateway cũng không phải “service không ghi log”. Gate phải lưu **thông điệp lỗi, query context, test timestamp và tài khoản thực**; tránh “fix” bằng cách mở rộng quyền vô tội vạ.

## 10. Cổng L3: kiểm tra Traces trong Tempo

### 10.1. TraceQL và ý nghĩa dữ liệu

Ví dụ TraceQL:

```traceql
{ resource.service.name = "checkout" }
```

Đây là truy vấn tìm traces có spans thuộc service, **không tự lọc traces lỗi hay có duration lớn**. Một trace waterfall của một request cho biết các spans trong lần thực thi đó, không tự nói lên p95 latency toàn service.

### 10.2. Những kiểm tra quan trọng

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Datasource | UID/type/endpoint/tenant Tempo target đúng không? |
| Data | Có test trace ID hợp lệ trong retention và scope? |
| Query | TraceQL/attributes còn tương thích instrumentation? |
| Correlation | Log `trace_id` / exemplars có mở đúng trace không? |
| Time | Timestamp/timezone/clock skew/ingest delay có ảnh hưởng? |
| Sampling | Traces không có là do permission hay sampling/ingest? |
| Quyền | Viewer/on-call được phép xem các attributes cần thiết? |
| Bảo mật | Traces có chứa secrets/PII trong span attributes không? |

### 10.3. Data links nên được test như một luồng

```mermaid
flowchart LR
    A[Panel Prometheus<br/>5xx/p95]
    B[Explore Loki<br/>Log đúng service + time]
    C[Explore Tempo<br/>Trace ID đầy đủ]
    D[Runbook<br/>Bước xác minh]
    A -->|Metrics to logs| B
    B -->|Derived field / link| C
    C --> D
```

Không chỉ kiểm tra URL được tạo ra, mà phải **mở link bằng tài khoản Viewer/on-call**, kiểm tra datasource và time/tenant context ở đích. Query Inspector/Explore có thể là quyền khác dashboard view.

### 10.4. Source UID nằm trong đường đi

Khi clone dashboard, link tới Explore có thể chứa datasource UID trong trạng thái URL. Thay panel từ Tempo staging sang production nhưng không sửa data link có thể làm người trực vẫn mở staging. Hãy tạo link theo cơ chế được phiên bản Grafana hỗ trợ, **thử URL đã được encode**, và không giả định mọi version dùng chung query parameters.

## 11. Cổng L3: Variables, transformations và hiển thị

### 11.1. Đừng để mặc định variable che một lỗi

Ví dụ dashboard có variables `service` và `environment`. Người thiết kế chỉ thử `checkout` + `production`, còn người dùng chọn All hoặc staging và query trả data khác ngoài ý muốn.

```promql
sum by (service) (
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}"
  }[$__rate_interval])
)
```

Với multi-value variables, interpolation kiểu regex được dùng trong PromQL label matcher `=~` nếu phù hợp. Kiểm tra:

1. Cả Single, Multi-value và All;
2. All value: chọn tất cả giá trị hợp lệ hay regex rộng?
3. Query giữ label `service` cho legend hay `sum` đã bỏ label?
4. Dashboard title/panel title có nói đúng phạm vi khi chọn nhiều?
5. Các values có ký tự đặc biệt được escape đúng theo datasource?
6. Variants staging/production có biến tương ứng?
7. Backend thực thi tenant isolation; variable không phải ACL.

### 11.2. Transformations có thể đổi kết quả sau query

Một panel có query đúng nhưng transformation sai vẫn có thể hiển thị nhầm:

- `Reduce Last` bị đặt title “Max trong 24 giờ”;
- Join by field ghép sai các services có tên không duy nhất;
- Filter fields làm mất numerator hoặc denominator;
- Merge/group che series bị No data;
- Value mappings biến No data thành `0 OK`;
- Percent unit áp dụng hai lần nhân 100;
- Sort/Limit làm biến mất service bị ảnh hưởng lớn nhất.

Khi review JSON diff, **đọc cả transformations và fieldConfig** thay vì chỉ tìm `targets[].expr`.

### 11.3. Thử giao diện trên môi trường đích

| Giao diện | Thử điều gì? |
|---|---|
| Stat/Gauge | Unit, threshold, No data, mapping, newest value |
| Time series | Trục thời gian, legend, step, series count, threshold |
| Table | Columns, sorting, pagination/limit, data links, PII |
| Logs | Dòng dài, labels, timestamp, loading, redaction |
| Trace view | Span tree/waterfall, link, permissions |
| Library panel | Source UID, shared panel version và ảnh hưởng dashboard khác |
| Mobile/NOC | Title, units, trạng thái, refresh và kích thước đọc |

Một lần import “200 OK” từ API không thay thế render/smoke test.

## 12. Lint và kiểm tra tĩnh có thể tự động hóa

### 12.1. Chọn kiểm tra theo mức chắc chắn

Một pipeline có thể kiểm tra tĩnh:

- JSON syntax và format;
- File được thay đổi đúng phạm vi;
- Dashboard `uid`/`title` không rỗng;
- Schema theo version đích nếu có validator đáng tin;
- Plugin types nằm trong danh sách cho phép;
- Danh sách datasource UIDs hợp lệ theo environment mapping;
- Không chứa secrets/URLs có token;
- Panel IDs/`refId` không trùng bất thường trong cùng scope;
- Không chứa link hardcode tới staging trong artifact production;
- Threshold/unit/query diff có owner chuyên môn review.

Không thể chỉ dùng regex để kết luận một query PromQL/TraceQL đúng ngữ nghĩa. Với các vấn đề phức tạp, dùng test trên datasource thật hoặc tài nguyên test được phê duyệt.

### 12.2. Một kiểm tra cấu trúc tối giản với jq

Lệnh minh họa chỉ phù hợp với **raw JSON dạng dashboard model có các keys tương ứng**:

```bash
jq -e '
  ((.uid | type) == "string") and
  ((.uid | length) > 0) and
  ((.title | type) == "string") and
  ((.title | length) > 0) and
  (.panels | type == "array")
' checkout-dashboard.json
```

Lệnh này chỉ kiểm tra một phần cấu trúc. Nếu dùng API wrapper, schema khác, nested rows hoặc layout mới, cần validator theo dạng dữ liệu tương ứng; nó không đủ kiểm tra toàn bộ nested panels.

### 12.3. Kiểm tra UID, source và thư mục theo danh sách cho phép

Không nên chỉ dựa vào tên file `checkout-dashboard.json`. Kiểm tra UID **bên trong** file và target folder khi import. Nếu có nhiều environments, tạo manifest (ngoài dashboard model) chứa expected UID/folder/datasource mapping và so với artifact.

Ví dụ *manifest quản trị minh họa, không phải schema Grafana*:

```yaml
artifact: checkout-dashboard.json
environment: production
dashboard_uid: checkout-sli-prod
folder_uid: sre-prod
grafana_target_version: "điền bản triển khai thật"
allowed_datasource_uids:
  - prometheus-prod
  - loki-prod
  - tempo-prod
review_required_for:
  - query_semantics
  - thresholds
  - tenant_scope
  - dashboard_uid_changes
rollback_source: "last-known-good release artifact"
```

Không đưa secrets hay tenant credential vào manifest. Nếu cần environment variables, dùng cơ chế template/generator đã được phê duyệt và lưu **artifact kết quả** để so với bản đã test.

### 12.4. Quét secrets và xem xét URL

Một ví dụ pattern thô chỉ tìm ra nghi vấn, không đủ loại bỏ mọi secret:

```text
Hạng mục cần review khi thấy trong diff:
  - Authorization / bearer token
  - apiKey / password / secret
  - datasource URL chứa user:password@
  - links có session IDs, customer tokens
  - raw SQL/LogQL chứa thông tin khách hàng
```

Hãy dùng secret scanning theo pipeline của tổ chức và review thủ công. Cách tốt nhất là **không đưa secret vào repo từ đầu**, kể cả rồi xóa ở commit sau vì lịch sử Git còn lưu.

### 12.5. “Linter PASS” không phải “release PASS”

Một pipeline có thể tạo báo cáo:

| Kiểm tra | PASS có nghĩa |
|---|---|
| JSON parse | File đúng cú pháp |
| Schema | Khớp validator đã chọn |
| Datasource refs | UIDs nằm trong manifest/được kiểm tra |
| Security scan | Không phát hiện mẫu secret trong phạm vi scan |
| Semantic review | Owner đã duyệt đúng query/units |
| Staging import | Grafana target chấp nhận định nghĩa |
| Viewer smoke | Các chức năng cần thiết thực sự hoạt động |
| Rollback rehearsal | Đường khôi phục bản cũ đã được xác nhận |

Một dấu PASS ở cột đầu không tự suy ra các cột còn lại.

## 13. Nhập dashboard: hiểu mục tiêu, UID và hành vi cập nhật

### 13.1. Import tạo mới khác update hiện có

Trước mỗi import, phải trả lời:

1. Đây là dashboard **mới** hay sửa cùng dashboard hiện tại?
2. Dashboard UID đã tồn tại ở target chưa?
3. Muốn giữ URL/bookmarks và các link alert/runbook hiện tại không?
4. Folder đích có đúng và người xem có quyền không?
5. Có bản dashboard khác đang dùng UID này ngoài dự kiến?
6. Ai/nguồn nào có quyền ghi: UI, API, provisioner hay IaC?
7. Nếu ghi đè, đã lưu bản tốt trước đó và phương án rollback chưa?

**UID không chỉ là tên kỹ thuật**: đổi UID tùy tiện có thể làm gãy dashboard links, annotations, alerts associations và bookmarks. Nhưng giữ UID khi thực chất thay dashboard Checkout bằng Payment có thể gây nhầm người dùng cũ. Quyết định theo tính liên tục của mục đích.

### 13.2. Không nhầm Grafana version với Git commit

Trường `version` trong dashboard model/API có thể tham gia cơ chế revision/concurrency của Grafana theo phương thức import. Git commit hash là định danh của source artifact. **Hai khái niệm khác nhau**.

Nếu API yêu cầu kiểm soát version hoặc trả conflict, không tự tăng số và ghi đè để “xong pipeline”; cần xác nhận có thay đổi ngoài luồng hoặc người dùng đang sửa UI. Ưu tiên xác định source of truth và đồng bộ artifact.

### 13.3. Trạng thái sau import cần đọc lại

Một API/CLI/provider báo success chỉ chứng minh bước đó đã được xử lý ở mức tương ứng. Sau đó phải:

- Mở lại dashboard UID ở target;
- Xác nhận folder và title;
- Kiểm tra đúng artifact/diff được lưu;
- Render panels và inspect errors;
- Kiểm tra dashboard version hoặc response metadata theo API dùng;
- Thử Variables, links và viewer role;
- Xác nhận provisioning không ghi đè vào lần sync tiếp theo.

### 13.4. Chuẩn bị staging

Staging lý tưởng có:

- Grafana version/plugin versions tương đồng production;
- Schema/data source types tương đương, nhưng credentials và tenants test;
- Một bộ metrics/logs/traces test đã biết để kiểm chứng;
- Folder/dashboard UID mapping rõ để không đụng production;
- RBAC/SSO roles đủ đại diện;
- Quy trình xoá/rollback artifact thử nghiệm.

Không luôn cần bản sao dữ liệu production vì có thể chứa thông tin nhạy cảm. Dùng test fixtures hoặc synthetic telemetry để kiểm thử mà vẫn an toàn.

### 13.5. Import UI dùng cho khám phá, không thay pipeline

Trong UI, có thể import/paste/upload dashboard JSON tùy phiên bản và quyền. Phù hợp để kiểm chứng nhanh, nhưng với dashboard được quản lý bằng mã:

- Xác nhận đúng environment trước khi thao tác;
- Không overwrite UID ngoài dự kiến;
- Ghi rõ datasource mapping người dùng chọn khi import;
- Export/readback để so với artifact nguồn nếu cần;
- Không để bản UI thay đổi ngoài Git trở thành bản source of truth ngầm.

UI có thể sửa/chuẩn hóa một số fields khi import. Hãy so bản được lưu, không chỉ file nguồn.

### 13.6. API import có thể thay đổi contract theo phiên bản

Đối với cơ chế legacy, request thường có wrapper như:

```json
{
  "dashboard": {
    "uid": "checkout-sli-prod",
    "title": "Checkout - SLI - Production"
  },
  "folderUid": "sre-prod",
  "overwrite": false
}
```

Đây là **mẫu để nhận biết wrapper**, không phải payload dashboard đầy đủ và không được dùng để import production. Với các API mới, URL/namespaces/resource metadata/schema có thể khác. Khi dùng automation thực, lấy contract của endpoint/provider ở đúng version và kiểm tra:

- Token/service account chỉ có quyền cần thiết;
- TLS/certificate phù hợp;
- Method/URL/payload/content type;
- Error status (authorization/conflict/validation);
- Response UID/URL/version;
- Idempotency và hành vi create/update;
- Artifact đã được lưu giống bản đã review.

Không viết lệnh `curl` có token thật hoặc `-k` bỏ xác thực TLS vào hướng dẫn phát hành.

## 14. File provisioning: điều gì xảy ra sau khi Grafana đọc YAML?

### 14.1. Cấu hình provider tối giản minh họa

Một file cấu hình provisioning truyền thống có thể có dạng:

```yaml
apiVersion: 1

providers:
  - name: sre-dashboards
    orgId: 1
    folder: SRE
    type: file
    disableDeletion: true
    updateIntervalSeconds: 30
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards
```

Đây là ví dụ về **provider cấu hình cho Grafana file provisioning**, không phải YAML metadata của bài học và không thay thế các dashboard JSON bên trong đường dẫn `path`. Tên folder, đường dẫn, tổ chức, sự hỗ trợ của options và hành vi kiểm tra file phải được đối chiếu đúng phiên bản Grafana của môi trường đích.

### 14.2. Phân biệt các trường tác động tới release

| Trường | Ý nghĩa ở mức quy trình | Rủi ro cần kiểm tra |
|---|---|---|
| `apiVersion` | Version của cấu hình provisioning provider | Không phải `schemaVersion` của dashboard JSON |
| `providers[].name` | Tên provider | Trùng/đổi tên provider và tài nguyên đang quản lý |
| `orgId` | Organization nhận dashboard | Không trỏ nhầm tổ chức |
| `folder` hoặc folder UID theo cấu hình | Nhóm dashboard | Quyền folder, tên/UID ổn định |
| `type: file` | Nguồn dashboard từ tệp | Không nhầm với API import thủ công |
| `options.path` | Thư mục JSON được theo dõi | Đường dẫn/mount trong container thực |
| `updateIntervalSeconds` | Chu kỳ cơ chế cập nhật tùy phiên bản | Thời gian hội tụ và file-watch/polling |
| `allowUiUpdates` | Cho phép sửa/saving UI với provisioned dashboards theo cơ chế | UI change không nhất thiết được ghi ngược vào source |
| `disableDeletion` | Quyết định xử lý dashboard nếu file provision biến mất | Xóa nhầm hoặc để lại dashboard orphan |

**Cần đặc biệt kiểm tra `disableDeletion`:** trong file provisioning truyền thống, việc xóa một dashboard JSON khỏi nguồn có thể khiến Grafana xóa dashboard tương ứng khi provider cho phép deletion; nếu cấm deletion, dashboard có thể được giữ. Vì thế **xóa file không phải một thao tác refactor vô hại** và **revert file không nhất thiết khôi phục đầy đủ mọi thứ nếu tài nguyên đã bị xóa**.

### 14.3. Tác động của `allowUiUpdates`

Trong môi trường dashboard file-provisioned, kể cả khi cho phép người dùng sửa/save trong UI, thay đổi có thể chỉ được lưu vào database Grafana **chứ không ghi ngược vào file nguồn**, và lần provider cập nhật có thể ghi đè. Không dùng UI hotfix làm bản triển khai chính thức mà không đưa sửa đổi vào source of truth.

Quy trình nên ghi:

1. Owner liên hệ khi phát hiện dashboard sai;
2. PR sửa JSON/provisioning nguồn;
3. Review và test staging;
4. Đồng bộ provider tới target;
5. Kiểm tra bản được load;
6. Đối chiếu sau thời gian cập nhật để chắc UI không bị sync ngược ý muốn.

### 14.4. Môi trường container và paths

Một path hợp lệ trên máy người phát triển có thể **không tồn tại trong container Grafana**. Kiểm tra:

- Volume mounts và read permissions;
- Encoding và tên file;
- Folder hierarchy/version options;
- Source path mà Grafana thực sự thấy;
- Log/status khi provisioning đọc file;
- Thời điểm cập nhật file trong image/bind mount;
- Việc thay file có được nhận ra qua cơ chế watch/poll không.

Không dùng kết quả “file tồn tại trong Git” thay cho “provider đã tải file ở runtime”.

### 14.5. Tự động deploy không có nghĩa đã nhận cấu hình mới

Một job CI có thể chạy xong vì đã copy file, nhưng Grafana chưa đọc hoặc từ chối file do schema/UID conflict. Release gate phải kiểm tra **dashboard thực đã hiển thị đúng UID, title, panel queries và nội dung** sau khoảng hội tụ được thiết kế.

## 15. Các phương thức triển khai và điểm khác nhau khi quay lui

| Phương thức | Nguồn chân lý điển hình | Cách triển khai | Rủi ro khi rollback |
|---|---|---|---|
| **UI import/save** | Dashboard trong Grafana DB nếu không bị provision ghi đè | Import qua giao diện | Không có artifact/version history đáng tin nếu không lưu |
| **Dashboard API** | Git artifact + pipeline theo chính sách | API create/update | Version conflict, ghi đè ngoài ý muốn, folder/UID lệch |
| **File provisioning** | Git JSON/YAML + mounted files | Đồng bộ files, Grafana đọc provider | Delay, delete settings, UI drift, plugin/schema |
| **Terraform/IaC** | Khai báo trong Git + state của công cụ | Plan/apply theo provider | Drift, khác state/remote, quyền thay đổi |
| **Git Sync hoặc workflow quản trị riêng** | Repository/branch được cấu hình | Đồng bộ theo tính năng phiên bản | Conflict, trạng thái sync, feature availability |

Đây là mô hình tổng quát. **Không giả định mọi phiên bản Grafana đều hỗ trợ mọi phương thức** hoặc API contract giống nhau. Chọn một nguồn chân lý và quy trình phát hành đã được tổ chức phê duyệt, hạn chế hai bộ điều khiển cùng ghi đè một dashboard.

### 15.1. Khi dùng Terraform

- Review plan để biết dashboard sẽ tạo/update/delete;
- Kiểm tra provider version và Grafana target compatibility;
- Không coi Terraform state là nơi chứa backup đầy đủ dữ liệu;
- Khi rollback, revert khai báo và thực hiện plan/apply lại theo chính sách;
- Nếu có drift do sửa UI, kiểm tra thật kỹ trước khi áp dụng;
- Không chạy apply phá hoại trên production chỉ vì một dashboard có unit sai.

### 15.2. Khi dùng API

- Chọn hành vi create/update có chủ đích;
- Kiểm tra version/concurrency nếu endpoint hỗ trợ;
- Đối chiếu UID/folder target;
- Dùng credential scope nhỏ nhất;
- Ghi response và readback bản đã lưu;
- Không đặt `overwrite=true` một cách vô điều kiện cho mọi artifact;
- Trong rollback, nạp lại **artifact đã được xác nhận** với cơ chế phù hợp version hiện tại, không sửa tay một field ngẫu nhiên.

### 15.3. Khi dùng file provider

- Source là JSON/YAML trong repo và đường mounted path;
- Xác nhận update interval/convergence;
- Không phụ thuộc UI edits không được commit;
- Kiểm tra `disableDeletion` trước khi gỡ một file;
- Khi rollback, đưa lại last-known-good files và xác nhận Grafana đã sync;
- Nếu file cũ không tương thích với Grafana đã nâng cấp, cần kế hoạch migration tương ứng.

## 16. Kiểm thử import staging theo kịch bản thực tế

### 16.1. Chuẩn bị trước khi import

Một bản staging nên có:

1. Instance/organization thử nghiệm được phép thao tác;
2. Grafana + plugin versions đủ gần production;
3. Datasource test UIDs được ánh xạ rõ;
4. Synthetic metrics/logs/traces có giá trị đã biết;
5. Tài khoản Editor cho test import và Viewer cho smoke tests;
6. Folder test tách khỏi dashboards quan trọng;
7. Đường backup/rollback staging;
8. Mục tiêu kiểm thử query/render/permission được ghi sẵn.

### 16.2. Ngữ nghĩa import thử

Để kiểm tra **update dashboard**, có thể bắt đầu bằng một dashboard test có cùng UID trong **staging** rồi import bản mới. Để kiểm tra **create**, dùng UID mới và xác minh không ghi đè. Không thử behavior overwrite bằng cách dùng UID của dashboard production đang trực.

### 16.3. Checklist sau import

| Kiểm tra | Kỳ vọng |
|---|---|
| API/provider/UI result | Thành công theo phương thức được dùng |
| Dashboard UID/title | Đúng artifact, không trùng ngoài ý muốn |
| Folder/organization | Đúng phạm vi, quyền Viewer phù hợp |
| Datasources | UIDs có thật, đúng test backend/tenant |
| PromQL | Counter/rate/ratio/p95 đúng |
| Loki | Log labels và stream test hợp lệ |
| Tempo | Trace test có ID và span details |
| Variables | Single/Multi/All và defaults đúng |
| Transformations | Data frame/field/aggregation đúng |
| Units/thresholds | Seconds–ms, percent 0–1/0–100 |
| Layout | Desktop/mobile/NOC không cắt thông tin |
| Data links | Dẫn đúng Explore/URL/time range |
| Security | Viewer/negative scope test đạt |
| Provisioning | Không bị đồng bộ ghi đè trong chu kỳ tiếp |

### 16.4. Ví dụ một lỗi import bị bỏ sót

Một file JSON staging chứa `datasource.uid="loki-stage"`. Khi import production, Prometheus panels chạy, nhưng Logs panel không truy cập được. Pipeline vẫn báo “success” vì dashboard model được chấp nhận.

**Chẩn đoán đúng:** Query Grafana datasource references và role/scope của nguồn Loki ở môi trường đích. Không chỉnh Grafana Viewer thành Admin, không thay data link thành URL công khai, không khẳng định logs không có chỉ vì panel No data.

### 16.5. Kiểm chứng trong thời gian đồng bộ

Với file provisioning hoặc Git sync, sau khi import cần đợi **chu kỳ áp dụng thật của hệ thống** và xác minh runtime. Không hứa một khoảng giây cố định áp dụng cho mọi provider; lấy số liệu môi trường và ghi thời gian hội tụ thực tế vào runbook.

## 17. Smoke tests theo hành trình của người dùng

### 17.1. Cần hai danh tính kiểm thử

**Importer/service account** có quyền ghi dashboard không đại diện cho **Viewer/on-call** dùng hằng ngày. Sau khi staging import thành công:

1. Dùng identity có quyền triển khai để xác nhận artifact được lưu;
2. Chuyển sang test Viewer tương đương người nhận;
3. Mở dashboard trực tiếp qua URL;
4. Thử panels chính, variables và data links;
5. Thử negative action: Viewer không sửa nguồn/dashboards ngoài quyền;
6. Nếu có Editor persona, test save trong folder được cấp trên môi trường test;
7. Ghi kết quả riêng cho từng identity.

### 17.2. Một luồng điều tra đầy đủ

```mermaid
flowchart LR
    A[Viewer mở dashboard Checkout]
    B[Prometheus: 5xx và p95 đúng]
    C[Chọn environment/service]
    D[Loki Explore: logs đúng scope]
    E[Tempo: trace theo trace ID]
    F[Quay lại dashboard / runbook]
    A --> B --> C --> D --> E --> F
```

Một luồng có nhiều bước, cần PASS **từng bước**. Nếu Loki không có dữ liệu test nhưng vẫn là chức năng bắt buộc, ghi NOT TESTED/BLOCKED, không đánh dấu toàn bộ dashboard PASS.

### 17.3. Negative tests cần làm an toàn

Chỉ dùng các đối tượng test đã được phê duyệt:

- Viewer không lưu dashboard hiện tại;
- Viewer không sửa datasource credentials;
- Không truy cập folder restricted test;
- Không query data thuộc tenant test khác;
- Không xem raw logs/PII nếu persona chỉ được cấp báo cáo tổng hợp;
- Không dùng URL variable/Explore để vượt backend data scope.

Nếu không có test tenant được cấp phép, ghi rõ gap và yêu cầu owner/security cung cấp. Không tự truy vấn dữ liệu không thuộc quyền để “chứng minh” một negative test.

### 17.4. Các trạng thái cần ghi riêng

| Kết quả | Ý nghĩa |
|---|---|
| **PASS** | Đã thực thi, kỳ vọng và quan sát khớp |
| **FAIL** | Đã thực thi, kỳ vọng và quan sát khác |
| **BLOCKED** | Điều kiện trước không đạt, chưa thể thử |
| **NOT TESTED** | Chưa thử, không có bằng chứng |
| **N/A** | Không áp dụng, có lý do được ghi |

Không có “không thấy lỗi” là một trạng thái kiểm thử đủ thay thế PASS.

## 18. Lập kế hoạch rollback từ trước khi bấm Deploy

### 18.1. Định nghĩa rollback

**Rollback dashboard** là khôi phục trạng thái cấu hình/hiển thị đã biết là đúng, tại cùng mục đích và phạm vi, khi bản mới gây lỗi. Nó có thể bao gồm:

- Khôi phục JSON bản trước cho UID/folder đúng;
- Khôi phục datasource mapping/permissions nếu thay đổi cùng đợt;
- Khôi phục data links, variables, visualizations và thresholds;
- Xác minh dashboard hoạt động với data nguồn hiện tại;
- Kiểm tra các consumers như NOC playlists, runbooks, alerts links.

Rollback dashboard **không đồng nghĩa** rollback deployment ứng dụng, datasource migration hoặc phục hồi dữ liệu Prometheus/Loki/Tempo đã hết retention.

### 18.2. Những câu hỏi cần trả lời trước release

1. Bản **last known good** là commit/release artifact nào?
2. Có checksum/tag và thời điểm nó được xác minh không?
3. Artifact đó tương thích Grafana/plugins/data source schemas hiện tại không?
4. Dashboard UID và folder có được giữ không?
5. Đang deploy bằng API, file provisioning hay IaC?
6. Ai có quyền chạy rollback và ai phê duyệt?
7. Thời gian nhận biết lỗi và ngưỡng kích hoạt rollback là gì?
8. Nếu source metric đã đổi, bản cũ có còn query được không?
9. Các dependencies (datasource, alert rules, library panels) cần rollback riêng không?
10. Đã thử đường khôi phục ở staging trước khi production chưa?

### 18.3. Ma trận hành động rollback theo phương thức

| Triển khai | Hành động khi rollback | Xác minh |
|---|---|---|
| API | Import/update last-known-good qua đúng endpoint/contract, xử lý version conflict có chủ đích | UID, folder, query/render/readback |
| File provisioning | Revert Git/artifact, đồng bộ mounted JSON/YAML và đợi Grafana đọc | Runtime hiển thị bản cũ, deletion behavior rõ |
| Terraform/IaC | Revert desired config, review plan rồi apply có kiểm soát | State/remote dashboard phù hợp, không delete ngoài dự kiến |
| UI-managed | Restore version/history nếu được hỗ trợ **hoặc** import backup đã lưu | Không bị provisioner ghi đè, links/permissions vẫn đúng |
| Git Sync/other | Revert tại nguồn chân lý, chờ đồng bộ theo cơ chế hiện có | Commit/UID/revision và dashboard runtime |

Không sử dụng một “undo” chung cho mọi phương thức. **Đường rollback phải khớp cách deploy đã chọn**, nếu không có thể khôi phục tạm thời rồi bị controller khác ghi đè.

### 18.4. Đừng chỉ giữ file JSON cũ

Ngoài JSON, kế hoạch phục hồi cần ghi:

- Grafana target version/plugin versions;
- Datasource UIDs và mapping;
- Folder/organization/permissions;
- Các biến input/tùy chọn provisioning;
- Nếu có schema migration, tương thích data source;
- Alert associations/links/library panels;
- Người phụ trách, runbook và credentials được quản lý bí mật;
- Bằng chứng bản cũ đã chạy đúng.

Nếu Prometheus đổi từ classic histogram sang native histogram trong cùng release, rollback JSON cũ truy vấn `_bucket` có thể vẫn No data. Cần **rollback tương thích theo thành phần** hoặc giữ recording rules/chỉ số chuyển tiếp trong thời gian chuyển đổi.

### 18.5. Mốc nhận biết lỗi và điều kiện kích hoạt

Ví dụ tiêu chí nội bộ có thể dùng:

- Dashboard critical mở 404/500 hoặc thiếu panel SLI thiết yếu;
- HTTP 5xx ratio/p95 đổi sai semantics sau phát hành;
- Datasource hoặc quyền Viewer bị mất;
- Data link Loki/Tempo không hoạt động trong luồng trực bắt buộc;
- Bản mới làm No data được tô thành “healthy”;
- Import ghi đè UID dashboard khác;
- Backend query cost đột ngột tăng vượt mức đã phê duyệt;
- Phát hiện dữ liệu ngoài scope/PII có thể hiển thị.

Với nguy cơ lộ dữ liệu nhạy cảm, ưu tiên **ngăn truy cập/phát tán theo quy trình an toàn**; rollback cấu hình có thể là một phần xử lý, không thay cho đánh giá security incident.

### 18.6. Đồ thị quyết định rollback

```mermaid
flowchart TD
    A[Release dashboard mới]
    B[Smoke test + quan sát]
    C{Sai SLI, thiếu quyền hoặc dữ liệu lộ?}
    D[Tiếp tục vận hành; ghi evidence]
    E[Chặn/giới hạn nếu có rủi ro bảo mật]
    F{Last known good còn tương thích?}
    G[Khôi phục artifact và các phụ thuộc cần thiết]
    H[Tạo phương án sửa nhanh có phê duyệt]
    I[Viewer kiểm tra lại panels/links/permissions]
    J[Đóng sự cố phát hành và ghi nguyên nhân]
    A --> B --> C
    C -->|Không| D
    C -->|Có| E --> F
    F -->|Có| G --> I
    F -->|Không| H --> I
    I --> J
```

### 18.7. Diễn tập rollback staging

1. Import một dashboard test ở phiên bản A (last known good).
2. Lưu checksum/UID/queries/reference snapshots phù hợp.
3. Import bản B có **lỗi kiểm soát** ở staging, chẳng hạn datasource UID thử nghiệm không tồn tại.
4. Xác nhận smoke test phát hiện lỗi.
5. Thực hiện đúng rollback theo phương thức deploy.
6. Mở lại dashboard và xác nhận A được khôi phục sau chu kỳ áp dụng.
7. Kiểm tra Viewer, variables, links và source UID.
8. Ghi thời gian khôi phục và những bước không tự động.
9. Không chuyển bài diễn tập sang production hoặc chủ động phá dữ liệu thực.

Việc test rollback trên một file JSON độc lập mà không import lại target **chưa chứng minh runbook thực hiện được**.

## 19. Lịch trình phát hành có kiểm soát và preflight checklist

### 19.1. Trước ngày release

| Đầu việc | Bằng chứng | Ai thường xác nhận |
|---|---|---|
| PR được review | Commit/diff, owner approval | Dashboard maintainer + SLI owner |
| Syntax/schema PASS | Lint và version check report | CI / platform |
| Query semantics PASS | Sample query results, unit/SLO review | Service/SLI owner |
| Datasource refs PASS | UID mapping và tenant check | Telemetry owner |
| Security PASS | Viewer/negative scope tests | Data/security owner |
| Staging import PASS | Dashboard UID và runtime readback | Maintainer |
| Drilldown PASS | Prometheus→Loki→Tempo test | On-call representative |
| Performance PASS | Query latency, panels/refresh | Platform |
| Rollback ready | Last-known-good + rehearsal evidence | Release owner |
| Change window | Thông báo và người trực | On-call/incident process |

Nếu một kiểm tra critical chưa chạy, kết quả là **chưa sẵn sàng** chứ không phải “tạm PASS vì CI đã xanh”.

### 19.2. Trong release

- Xác nhận target instance/organization/môi trường;
- Ghi commit/artifact đang được deploy;
- Lấy backup/revision theo runbook;
- Xác nhận quyền triển khai tạm thời đã được cấp;
- Thực hiện import/provision theo một pipeline source of truth;
- Kiểm tra response/log và runtime readback;
- Theo dõi thời gian provider hội tụ nếu không áp dụng ngay;
- Không sửa UI bằng tay ngoài luồng nếu chưa ghi vào incident/ticket.

### 19.3. Sau release

1. Mở dashboard bằng link đã được người trực sử dụng;
2. Xác nhận UID/folder/title không thay ngoài ý muốn;
3. Đối chiếu một số kết quả SLI đã biết;
4. Thử logs/traces links và Viewer role;
5. Xem tình trạng No data, refresh và datasource errors;
6. Kiểm tra NOC playlists/runbook/alert links liên quan;
7. Quan sát backend query load và browser render nếu dashboard dùng thường xuyên;
8. Kết luận PASS/ROLLBACK với approver và ticket.

### 19.4. Hậu kiểm sau lần rollback

Nếu rollback xảy ra, ghi:

- Lỗi nào lọt qua gate;
- Phát hiện từ CI, Viewer, Alerting hay operator;
- Bản nào bị deploy, bản nào được khôi phục;
- Tác động tới người dùng và thời gian;
- Có phụ thuộc nào cần rollback thêm không;
- Test nào cần bổ sung để không lặp lại;
- Ai xác nhận đã trở lại trạng thái tin cậy.

## 20. Quản lý rủi ro khi dashboards liên quan cảnh báo và vận hành

### 20.1. Panel threshold không giống alert rule

Một Time series có threshold đỏ tại 500 ms **không tự tạo Grafana alert rule**. Dashboard-as-code import JSON có thể chứa links/annotations hoặc thông tin liên quan alerting, nhưng alert rule provisioning thường có vòng đời riêng.

Khi thay UID/panel IDs, hãy kiểm tra:

- Alert rules có metadata `dashboardUid`, `panelId` hoặc links tương ứng không;
- Links trong notifications/runbooks còn mở đúng dashboard/panel không;
- Annotation query/alert state có hiển thị phù hợp không;
- Nếu dashboard bị xóa, alert rule có tiếp tục chạy không;
- Hệ thống Alertmanager/Grafana Alerting có thay đổi ngoài pipeline này không.

**Không suy rằng xóa dashboard sẽ xóa toàn bộ alerts** hoặc sẽ giữ tất cả associations. Phải kiểm tra thực tế từng loại tài nguyên trên phiên bản đang dùng.

### 20.2. Library panels và dashboards khác

Một library panel có thể được nhiều dashboards tham chiếu. Import/sửa/xóa library element có thể tác động nhiều nơi, không chỉ file dashboard đang review. Trước release, lập dependency list; khi rollback, kiểm tra versions của library panel và các consumers.

### 20.3. Playlists/NOC và public/external links

Dashboard được phát hành lên TV NOC có thể tự refresh liên tục; một panel No data xanh giả có rủi ro vận hành ngay. Nếu dashboard được public/external share theo policy, thay đổi query có thể làm lộ data ngoài dự kiến. Cần review:

- Dashboard có nằm trong playlist/kiosk không;
- Độ tươi, No data, labels/units có rõ từ xa không;
- Có external/public share, snapshots hoặc exports cần đánh giá không;
- Người nhận có đúng quyền query data sources không;
- Không dùng screenshot đẹp thay cho positive/negative permission tests.

### 20.4. Không biến rollback thành quyền vượt rào

Trong lúc cấp cứu, đừng dùng Admin token trong URL, tắt TLS verification, bật anonymous access hoặc bỏ tenant isolation để “đưa dashboard lên nhanh”. Nếu cần break-glass, thực hiện theo chính sách có phê duyệt, audit, thời hạn và thu hồi.

## 21. Tình huống xuyên suốt: phát hành Dashboard Checkout SLI v2

### 21.1. Bối cảnh giả định

Đội Checkout muốn nâng dashboard phục vụ ca trực:

- Bản **v1** đang chạy ổn tại UID `checkout-sli-prod`, trong folder `SRE Production`;
- Datasource production có UIDs `prometheus-prod`, `loki-prod` và `tempo-prod`;
- Dashboard có variables `service`, `environment` và links sang Explore;
- Bản **v2** bổ sung p95 latency và top routes theo lỗi;
- Pipeline dùng **Git + file provisioning** (giả định cho case study);
- Người trực ca đêm chỉ có quyền Viewer.

PR v2 có ba lỗi cố tình được đưa vào **bộ bài tập staging**:

1. Panel 5xx dùng `rate(5xx)` nhưng title ghi “tỷ lệ lỗi (%)”.
2. Data link Logs dùng `loki-staging` thay vì `loki-prod`.
3. Panel p95 dùng seconds nhưng ngưỡng so với số `500` không quy đổi.

Mọi metric, UID và folder trong case study đều là **dữ liệu minh họa**, không được xem là endpoint hoặc cấu hình thực của tổ chức.

### 21.2. Kết quả mỗi lớp kiểm định

| Gate | Nếu chỉ chạy gate đó | Vấn đề có thể còn |
|---|---|---|
| L0 JSON parse | PASS | Cả ba lỗi vẫn tồn tại |
| L1 schema | Có thể PASS | Cấu trúc đúng nhưng query/threshold sai |
| L2 reference | FAIL nếu danh sách UIDs phát hiện `loki-staging` | Hai lỗi ngữ nghĩa vẫn tồn tại |
| L3 semantics | FAIL ở 5xx rate và p95 threshold | Cần chủ SLI review |
| L4 staging import | Panel Prometheus có thể render; link staging sai | Render không đồng nghĩa đúng scope |
| L5 Viewer/security | Viewer có thể thiếu quyền Loki hoặc đọc nguồn sai | Cần positive + negative tests |

**Kết luận:** Release phải bị chặn ở giai đoạn review. Không dùng `overwrite` hoặc thao tác import lại nhiều lần để che các lỗi này.

### 21.3. Cách sửa v2 đúng

1. Giữ UID `checkout-sli-prod` nếu v2 vẫn phục vụ cùng dashboard và link cũ cần tiếp tục hoạt động.
2. Sửa tỷ lệ 5xx thành `100 × rate(5xx)/rate(all)` với cùng service/environment.
3. Chọn Unit percent miền 0–100 tương ứng kết quả.
4. Sửa p95 threshold thành **0,5 seconds** hoặc đổi giá trị query sang ms và threshold 500.
5. Sửa datasource/link Loki theo mapping production, không copy URL staging.
6. Kiểm tra variables, labels, All/multi-value.
7. Thử mọi panels trên staging với dữ liệu có kết quả kỳ vọng.
8. Kiểm tra người dùng Viewer mở được Logs/Traces đúng tenant và bị chặn khỏi nguồn ngoài phạm vi.
9. Xác nhận artifact v1 đã lưu/được diễn tập khôi phục.
10. Chỉ deploy khi gate và approvers PASS.

### 21.4. Mô phỏng sự cố sau release

Giả sử v2 qua kiểm thử nhưng production phát sinh lỗi do một label `route` khác staging. Panel “Top routes theo 5xx” không hiển thị:

- Nếu đây là **panel phụ**, owner có thể cân nhắc sửa nóng qua pipeline với phê duyệt, vẫn bảo đảm dashboard SLI critical đáng tin.
- Nếu lỗi làm **panel 5xx chính** sai hoặc No data giả healthy, phải ngừng tin kết quả mới, xem xét rollback có kiểm soát.
- Nếu v1 cũng không còn tương thích với metric mới, việc import v1 không phải giải pháp; cần phục hồi chuỗi dữ liệu tương thích hoặc sửa query đúng và test trước khi đưa lại vào ca trực.

**Bài học:** “Rollback” chỉ có nghĩa khi có một trạng thái **đã biết là tốt và còn tương thích**, không phải đơn thuần chép file cũ.

## 22. Bảng lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cần kiểm tra |
|---|---|---|
| JSON parse fail | Syntax/encoding hỏng | Linter, escape và file format |
| JSON parse PASS nhưng import fail | Schema/version/plugin không tương thích | Grafana version, đúng model/API wrapper |
| Import cập nhật nhầm dashboard | UID trùng/mục tiêu sai | UID, folder và hành vi overwrite |
| Dashboard xuất hiện trong folder lạ | Import folder UID/provider setting sai | Folder/organization mapping |
| Panel “Datasource not found” | UID nguồn sai | Datasource UID/type, provisioning |
| Prometheus No data | Metrics/labels/range/tenant sai | Query Inspector, target data |
| Loki log trống | Selector/retention/ingestion/tenant | Test log marker, time range |
| Tempo trace 404 | Trace ID/tenant/retention/sampling | Test trace hợp lệ trong scope |
| HTTP 401/403 | Auth/RBAC/datasource/gateway | Identity, grants, source phản hồi |
| 5xx panel quá thấp | Nhầm numerator/denominator hoặc traffic | So SLI và request volume |
| p95 threshold sai | Raw seconds nhưng threshold ms | Đơn vị query và unit/threshold |
| Variable All làm query rộng | Regex/multi-value không đúng ý | Interpolation, backend scope |
| Panel không hiện sau import | Plugin/visualization/schema/row layout | Plugin version, render errors |
| Data link mở staging | Link/source UID hardcode | Explore URL và datasource mapping |
| JSON trong Git khác UI | UI drift hoặc Grafana migration | Source of truth và readback diff |
| UI hotfix biến mất | Provider sync ghi đè | `allowUiUpdates` và source file |
| File xóa nhưng dashboard còn | Delete setting/provider behavior | `disableDeletion` và deployment state |
| File xóa làm dashboard mất | Provider cho phép deletion | Last known good, restore UID |
| API version conflict | Dashboard đã được sửa ngoài luồng | Revision/concurrency và nguồn chân lý |
| Rollback không giải quyết No data | Metric/datasource đã đổi cùng release | Dependencies/compatibility |
| Alert link bị gãy | UID/panelId mới | Alert associations và runbook links |
| Viewer không mở được logs | Datasource/tenant thiếu quyền | Positive tests dưới Viewer |
| Browser NOC giật | Nhiều panels, refresh/cardinality | Query load/series/step |
| “Green” khi không có dữ liệu | Value mapping/calculate sai | No data, stale và traffic |

### 22.1. Tách lỗi artifact, môi trường và quyền

Để tránh khắc phục sai lớp, đặt ba câu hỏi:

1. **Artifact:** Dashboard JSON/queries/links đúng chưa?
2. **Môi trường:** Datasources, plugin, tenant và dữ liệu có đúng chưa?
3. **Danh tính:** Người sẽ dùng dashboard có quyền xem/truy vấn cần thiết chưa?

Nếu người Admin thấy dữ liệu nhưng Viewer không, đó là một **dấu hiệu** cần kiểm tra quyền và context, không phải kết luận chắc chắn. Nếu cả hai đều No data, có thể lỗi query hoặc telemetry. Mọi trường hợp cần đối chiếu cùng time range, variable và data source UID.

## 23. Mẫu quy trình CI/CD có cổng phê duyệt

### 23.1. Pseudocode pipeline có thể chuyển thành công cụ của tổ chức

```text
INPUT:
  dashboard source artifact + commit
  target Grafana version + environment manifest
  approved test identities + test datasets
  last-known-good artifact + rollback plan

STAGE 1 - STATIC:
  Parse JSON/YAML
  Validate matching dashboard schema
  Check UID, datasource references, plugins, links
  Scan for secrets and unsafe sharing
  Require review for query/threshold/permissions changes
  FAIL -> stop

STAGE 2 - STAGING:
  Import/provision to controlled test target
  Read back dashboard UID, title, panels, data source refs
  Execute semantic query checks with known data
  Verify Variables / transformations / No data
  Run Viewer positive and security negative tests
  Verify Metrics -> Logs -> Traces navigation
  FAIL or NOT TESTED critical -> stop

STAGE 3 - RELEASE READINESS:
  Record owner approval and deployment window
  Verify last-known-good artifact is available
  Rehearse rollback in staging if material change
  Confirm compatible datasource/metric versions
  FAIL -> stop

STAGE 4 - PRODUCTION:
  Deploy through one source of truth
  Confirm runtime synchronization and API response
  Check dashboard readback and key SLI panels
  Check Viewer, links, RBAC, load and freshness
  FAIL critical -> contain/rollback according to runbook
  PASS -> record release evidence
```

Đoạn trên là **pseudocode**, không phải pipeline chạy được nguyên dạng trên GitHub Actions/GitLab CI/Jenkins. Mỗi tổ chức phải triển khai các bước bằng công cụ phù hợp, kiểm soát credentials và giới hạn quyền.

### 23.2. Go/No-Go matrix

| Hạng mục | Go khi | No-Go khi |
|---|---|---|
| Syntax/schema | Valid theo target version | Parse/schema chưa đạt |
| UID/folder | Update mục tiêu đúng, không đè nhầm | UID conflict chưa xử lý |
| Datasources | UIDs/tenants được xác nhận | Trỏ staging ngoài ý muốn hoặc missing |
| SLI semantics | Owner xác nhận ratio/p95/units | Rate được gọi %, threshold sai |
| Loki/Tempo links | Chạy bằng viewer trong đúng scope | Link sai hoặc bắt buộc chưa test |
| Variables | Single/Multi/All đúng population | All vượt scope/diễn giải sai |
| Security | Critical Allow/Deny PASS | Lộ data ngoài scope, dùng public bypass |
| Rollback | Có last-known-good và đường phục hồi test | Không có artifact/owner/compatibility |
| Performance | Tải/refresh trong giới hạn đã đặt | Query timeouts/ảnh hưởng backend nghiêm trọng |
| Approval | Owner/SLI/security/release theo policy | Thiếu phê duyệt bắt buộc |

Không thay “No-Go” bằng một con số tổng điểm đẹp. Nếu một negative test critical chứng minh dữ liệu ngoài scope bị đọc được, release **không được tiếp tục** dù các panel còn lại hoạt động.

### 23.3. Những thông tin nên gắn vào release artifact

Một record minh họa, đặt **bên ngoài dashboard JSON** nếu dashboard schema không định nghĩa các fields này:

```yaml
release_id: "dashboard-checkout-2026-12-08-01"
dashboard_uid: "checkout-sli-prod"
source_commit: "<commit-đã-review>"
artifact_sha256: "<checksum-thực-tế>"
target_environment: "production"
target_grafana_version: "<version-thực-tế>"
dashboard_owner: "checkout-reliability"
approved_by: "<role-hoặc-người-duyệt>"
validation:
  syntax: passed
  schema: passed
  semantic_review: passed
  staging_import: passed
  viewer_smoke: passed
  security_negative: passed
  rollback_rehearsal: passed
rollback_artifact: "<last-known-good-id>"
```

Ví dụ này **không phản ánh một release có thật**. Không điền giả các trường đã PASS khi chưa chạy, không lưu tokens/credentials trong release record.

## 24. Bài thực hành: phát hiện lỗi, import và rollback có kiểm soát

### 24.1. Bối cảnh lab

Một nhóm đang quản lý dashboard `checkout-sli-test` trên Grafana **staging/test** với Prometheus/Loki/Tempo synthetic data. Bản A hiển thị đúng 5xx ratio và p95. Bản B được tạo bằng cách copy A và chứa **các lỗi đã chuẩn bị trước trong môi trường test**:

- `datasource.uid` Loki bị đổi sang UID giả không tồn tại;
- Panel 5xx chỉ còn query error rate nhưng vẫn là Percent;
- Panel p95 lấy seconds nhưng threshold bị đặt 500;
- Link logs→traces giữ datasource Tempo của môi trường khác;
- Variable All làm query gộp các services không được hiển thị đúng ở title;
- Bản B import bằng cách update cùng UID trong staging.

Không tạo các lỗi này trên production và không dùng dữ liệu/tenant ngoài quyền.

### Phần A – Mô tả các hợp đồng

1. Ghi dashboard title, UID, folder, Grafana target version và source commit;
2. Xác định người dùng chính: on-call Viewer và dashboard maintainer;
3. Liệt kê các panel quan trọng, câu hỏi, source, query, unit;
4. Lập mapping datasources Stage/Prod theo UID thật của môi trường lab;
5. Ghi các alert/runbook/playlist/library dependencies;
6. Xác định source of truth của dashboard.

### Phần B – Kiểm tra tĩnh

7. Chạy parser JSON/YAML bằng công cụ được phép trong lab;
8. Kiểm tra cấu trúc theo phiên bản Grafana được dùng;
9. Rà dashboard UID, panel IDs, types, refs và plugin availability;
10. Tìm UID staging/unknown và links hardcode;
11. Quét secrets và dữ liệu nhạy cảm;
12. So `targets.expr`, `fieldConfig` và `transformations` trong diff;
13. Phân loại lỗi L0/L1/L2/L3;
14. Ghi mỗi lỗi có evidence và mức ảnh hưởng.

### Phần C – Sửa ngữ nghĩa

15. Sửa 5xx ratio có cả numerator/denominator và percent 0–100;
16. Sửa threshold p95 thành 0,5 s hoặc chuyển query/threshold sang ms;
17. Xác minh histogram classic/native đang thực sự được dùng;
18. Chỉnh query/title cho Multi-value và All;
19. Kiểm tra No data/zero traffic/stale không bị map thành healthy;
20. Chọn nguồn Loki/Tempo test đúng tenant và cập nhật links;
21. Nhờ owner kiểm tra các SLI và label semantics.

### Phần D – Import staging

22. Lưu version A làm last-known-good;
23. Dùng UID test, import B qua UI/API/provider đang được chọn;
24. Ghi response/UID/title/folder và readback runtime;
25. Thử Prometheus query với synthetic metrics đã biết;
26. Tìm log marker từ Loki và mở trace ID test trong Tempo;
27. Test time range, variable Single/Multi/All;
28. Test layout và error state trên desktop/mobile nếu use case cần;
29. Test Viewer positive và deny trên test tenant ngoài scope;
30. Ghi PASS/FAIL/BLOCKED/NOT TESTED cho từng bước.

### Phần E – Diễn tập rollback

31. Dùng bản B **có lỗi được kiểm soát** trên staging;
32. Xác nhận smoke test phát hiện lỗi và chặn release;
33. Thực hiện rollback đúng theo API/file provisioning/IaC đã chọn;
34. Xác minh Grafana đã đọc lại bản A, không chỉ file nguồn thay đổi;
35. Kiểm tra query, unit, links, Viewer và folder;
36. Ghi thời gian khôi phục, những dependencies còn thiếu;
37. Mô tả trường hợp bản A không còn tương thích metric schema mới;
38. Rút kinh nghiệm và bổ sung gate để tránh lỗi lặp lại.

### Phần F – Release plan và evidence

39. Viết Go/No-Go checklist cho production mà **không thực sự deploy**;
40. Xác định owner phê duyệt, lịch release và người trực;
41. Ghi rollback artifact ID/checksum và quyền người thực hiện;
42. Mô tả kiểm tra sau release và trigger phải rollback;
43. Lập biên bản kết quả với các case chưa thử trung thực;
44. Đề xuất giảm chi phí nếu dashboard query quá nặng;
45. Bàn giao sơ đồ dữ liệu và runbook phục hồi.

### 24.2. Sản phẩm bàn giao

Người học tạo **trên môi trường lab**, không ghi đè dữ liệu thật:

- Bảng **release manifest** gồm UID/source commit/target version/datasources/owner;
- **Diff review** xác định những lỗi syntax/schema/reference/semantic;
- Bảng **query–unit–title** của SLI 5xx, p95, request rate, logs và traces;
- **Staging import report** có trạng thái runtime, links và quyền;
- **Rollback runbook** kèm bản last-known-good;
- **Go/No-Go decision** và evidence cho các bước đã thử.

### 24.3. Rubric đánh giá

| Năng lực | Điểm tối đa | Điều kiện |
|---|---:|---|
| Cấu trúc JSON/schema và version | 15 | Phân biệt parse vs schema, không dùng wrapper sai |
| Datasource UID/folder/dependency mapping | 15 | Không import nhầm staging/production |
| Query semantics và units | 20 | 5xx ratio, p95/threshold, No data đúng |
| Staging import và readback | 15 | Kiểm tra artifact được load thực |
| Viewer/Explore/Log/Trace/security | 10 | Allow và critical Deny được kiểm thử |
| Rollback staging diễn tập được | 15 | Bản A khôi phục, tương thích, có evidence |
| Release gate và hậu kiểm | 10 | Go/No-Go, owner, monitoring, runbook |
| **Tổng** | **100** | Gợi ý đạt từ 80 điểm và không có lỗi critical SLI/security |

Một dashboard đạt 95/100 nhưng vẫn hiển thị **No data là 0% khỏe**, hoặc vẫn mở được tenant ngoài scope, **không được nghiệm thu**.

## 25. Câu hỏi tự kiểm tra

1. Vì sao JSON parse PASS không đủ để phát hành Grafana dashboard?
2. Dashboard JSON và file provisioning provider YAML khác nhau thế nào?
3. Raw dashboard JSON khác API wrapper ở điểm gì?
4. `uid` và `title` có cùng chức năng không?
5. Vì sao một import cùng UID có thể nguy hiểm?
6. Vì sao không tự gán `schemaVersion` chỉ để vượt linter?
7. Việc đổi Grafana version có thể ảnh hưởng plugin/layout model ra sao?
8. Data source UID staging xuất hiện trong bản production gây rủi ro gì?
9. Một dashboard chứa panel Prometheus, Loki, Tempo cần kiểm tra những source refs nào?
10. Query `rate(http_requests_total[5m])` trả đại lượng nào?
11. Vì sao `rate(5xx)` không phải error ratio phần trăm?
12. Tỷ lệ lỗi gộp các services phải tính thế nào để đúng volume?
13. Histogram `_seconds_bucket` trả p95 theo đơn vị nào?
14. Vì sao ngưỡng 500 có thể sai khi raw latency là seconds?
15. Classic histogram và native histogram có thể dùng cùng query trong mọi trường hợp không?
16. Vì sao đếm Loki logs không tự bằng số HTTP requests?
17. Một trace waterfall có trả p95 toàn service không?
18. Khi chọn variable All, đâu là nguy cơ cả về diễn giải và bảo mật?
19. Transformation `Reduce Last` có thể được đặt title “Max trong ngày” không?
20. Điều gì phân biệt thành công của API import và việc dashboard runtime hoạt động?
21. Vì sao cần kiểm tra bản import sau thời gian provider sync?
22. `allowUiUpdates` có nghĩa UI thay đổi luôn được ghi ngược vào file JSON không?
23. `disableDeletion` tác động ra sao đến việc xóa file từ provisioning source?
24. Khi rollback API-managed dashboard, cần xem version/conflict như thế nào?
25. Vì sao rollback JSON không hồi sinh dữ liệu Prometheus đã hết retention?
26. Khi metric schema đổi, vì sao bản last-known-good có thể không còn đủ tốt?
27. Vì sao Git commit hash không đồng nghĩa `dashboard.version`?
28. File provisioning, Terraform và API có đường rollback giống nhau không?
29. Nếu Admin mở được Logs nhưng Viewer không, cần kiểm tra những lớp nào?
30. Vì sao chỉ thử positive permissions mà bỏ qua negative tenant test là thiếu?
31. Xóa dashboard có tự xóa hoặc giữ nguyên tất cả alert rules không?
32. Library panels/playlist tạo rủi ro gì khi đổi dashboard UID?
33. Khi nào release gate phải đánh No-Go dù tất cả query render?
34. Những thông tin nào phải có trong rollback runbook?
35. Làm sao chứng minh một rollback thật sự thành công?

**Gợi ý đáp án:** (1) cấu trúc có thể đúng nhưng query/permissions sai; (2) nội dung dashboard vs cấu hình nguồn file; (3) endpoint có contract/wrapper riêng; (4) UID định danh, title tên hiển thị; (5) có thể ghi đè và gãy tham chiếu; (6) phải đúng schema version; (7) có thể đổi field/plugin behavior; (8) truy vấn nguồn sai hoặc lộ data; (9) panel, variables, annotations, links, backend; (10) requests/s; (11) thiếu mẫu số; (12) cộng tử/mẫu trước chia; (13) seconds; (14) 500 ms = 0,5 s; (15) không; (16) không có ánh xạ 1:1; (17) không; (18) gộp population và có thể vượt scope nếu backend không cô lập; (19) không; (20) phải thử runtime; (21) tránh source overwrite/độ trễ; (22) không; (23) quyết định xóa hay giữ provisioned dashboard khi file biến mất; (24) dùng đúng contract và xử lý revision ngoài luồng; (25) dashboard không lưu dữ liệu nguồn; (26) query cũ không còn data; (27) version DB khác artifact source; (28) không; (29) datasource, gateway, tenant, role, source UID; (30) có thể lộ dữ liệu ngoài quyền; (31) không, cần kiểm tra từng dependency; (32) links/consumers có thể hỏng; (33) sai SLI, security, nguồn hoặc rollback critical; (34) bản tốt, UID, source, môi trường, cách deploy, rights, tests, owner; (35) runtime readback và Viewer/query/link tests PASS.

## 26. Ghi nhớ

**Kiểm tra tính hợp lệ, import và khả năng quay lui trước khi phát hành** một dashboard Grafana là quy trình nhiều lớp, không phải thao tác import một tệp JSON. Cần kiểm tra **cú pháp → schema phù hợp phiên bản → tham chiếu UID/datasource → ngữ nghĩa PromQL/LogQL/TraceQL → staging import → quyền/links → rollback readiness**. Một biểu đồ chạy được nhưng gọi request rate là tỷ lệ lỗi, dùng seconds như milliseconds hoặc chuyển người trực sang Loki staging vẫn là bản phát hành sai.

Đối với dashboard-as-code, hãy chọn **một source of truth**, kiểm tra behavior của API/provisioning/IaC đúng phiên bản, giữ UID có chủ đích, phân biệt dashboard model và các tài nguyên datasource/alerting/SSO độc lập. Trước release, lưu **last-known-good** và diễn tập đường rollback tương ứng; sau release, xác minh runtime dashboard, dữ liệu, variables, links Prometheus → Loki → Tempo và quyền Viewer thật. **Rollback một JSON không tự khôi phục metrics/logs/traces hoặc sửa telemetry schema**, vì thế luôn kiểm tra tính tương thích của các phụ thuộc.

Chỉ giao dashboard cho ca trực khi người xem có thể trả lời câu hỏi bằng dữ liệu đúng phạm vi, các hành động không được cấp bị chặn, trạng thái No data/stale không bị che giấu và release owner biết phải làm gì nếu phải quay lui. Đó là ý nghĩa thực tế của một dashboard **được kiểm chứng, nhập đúng và khôi phục được**.
