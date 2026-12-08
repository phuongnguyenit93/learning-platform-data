# Chọn Terraform, Grafana Operator hoặc Foundation SDK theo cách triển khai

Cùng một dashboard Grafana phục vụ điều tra sự cố có thể được triển khai theo nhiều cách: khai báo tài nguyên bằng **Terraform**, điều khiển bằng **Grafana Operator** trong Kubernetes, hoặc sinh cấu hình dashboard từ mã lập trình bằng **Grafana Foundation SDK**. Điểm dễ nhầm là ba công cụ không nằm hoàn toàn cùng một tầng kỹ thuật: Terraform và Operator có cơ chế **quản lý trạng thái tài nguyên**, còn Foundation SDK chủ yếu giúp **tạo định nghĩa dashboard có kiểu dữ liệu rõ ràng**. Vì thế một kiến trúc đúng có thể chọn *một* trong ba, hoặc kết hợp SDK với *một* công cụ triển khai.

Bài học thuộc chương **Dashboard bằng mã** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Phạm vi module là thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; dùng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để điều tra sự cố. Bài này tập trung cách ra quyết định giữa ba công cụ theo hạ tầng, mô hình GitOps, kỹ năng đội ngũ, vòng đời triển khai, kiểm soát thay đổi và mức hỗ trợ của Grafana.

> **Nguyên tắc quyết định:** Hãy chọn **ai chịu trách nhiệm duy trì tài nguyên trong Grafana** trước, sau đó mới chọn **cách tạo nội dung JSON**. Một dashboard phải có **một chủ sở hữu triển khai duy nhất** để tránh Terraform, Operator, file provisioning và chỉnh sửa UI liên tục ghi đè nhau.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **định nghĩa dashboard**, **sinh JSON**, **triển khai** và **đồng bộ trạng thái thực tế**.
2. Nêu thế mạnh, điều kiện tiên quyết và giới hạn của Terraform, Grafana Operator và Foundation SDK.
3. Chọn công cụ dựa trên nơi Grafana chạy, loại tài nguyên cần quản lý và CI/CD hiện có.
4. Phân biệt Terraform `plan/apply/state` với Kubernetes CRD/reconciliation và SDK builder/generator.
5. Viết cấu hình Terraform tối giản cho folder và dashboard bằng `grafana_folder`/`grafana_dashboard`.
6. Đọc manifest `GrafanaDashboard` của Grafana Operator với `instanceSelector`, `folderRef` và `json`.
7. Hiểu cách Operator chọn Grafana instance và đồng bộ lại dashboard sau khi bị sửa trong UI.
8. Dùng Foundation SDK để tạo một dashboard definition bằng mã Go/TypeScript hoặc ngôn ngữ được hỗ trợ.
9. Giải thích tại sao Foundation SDK **không tự bảo đảm việc đẩy và duy trì dashboard** trong Grafana.
10. Kết hợp SDK → JSON → Terraform, hoặc SDK → JSON → Grafana Operator một cách có kiểm soát.
11. Nhận diện khác biệt giữa dashboard **Classic/V1** và **V2 Resource**, đặc biệt giới hạn của CRD Operator.
12. Chuẩn hóa dashboard UID, folder, datasource UID và variables giữa dev/staging/prod.
13. Quản lý tokens, service accounts, Kubernetes Secrets, Terraform state và least privilege.
14. Lập quy trình validation, review, plan/diff, apply, verify và rollback.
15. Chẩn đoán drift, conflict giữa hai controllers, sai datasource, lỗi CRD và schema mismatch.
16. Thiết kế lab và ma trận lựa chọn với các tình huống triển khai thực tế.

## 2. Trước khi chọn công cụ: nhận diện bốn lớp

Dashboard-as-code là một **quy trình**, không chỉ là việc lưu một tệp JSON.

| Lớp | Câu hỏi | Ví dụ thành phần |
|---|---|---|
| **Định nghĩa** | Dashboard gồm panels, queries, variables, links nào? | Classic dashboard JSON, V2 Resource, SDK builders |
| **Sinh cấu hình** | Ai chuyển mã có cấu trúc thành JSON/YAML hợp lệ? | Foundation SDK, export từ Grafana UI, template có kiểm soát |
| **Triển khai** | Ai gửi cấu hình tới Grafana đích? | Terraform provider, Operator reconcile, API/CLI/Git Sync |
| **Duy trì trạng thái** | Ai phát hiện và sửa thay đổi không đúng với Git? | Terraform lần chạy plan/apply tiếp theo; Operator reconcile định kỳ; Git Sync theo cơ chế riêng |

Sự phân biệt này ngăn hai ngộ nhận thường gặp:
- “Dùng SDK là đã có GitOps tự động”: **Sai** nếu không có bước build, deploy và xác minh nguồn đích.
- “Dùng Terraform không thể định nghĩa panel bằng code”: **Sai**; Terraform có thể tiêu thụ JSON do SDK tạo hoặc JSON export có sẵn.

### 2.1. Ví dụ một dashboard RED

Dashboard `checkout-red` có:
- Panel **RPS** dùng PromQL `sum(rate(http_server_requests_total[5m]))`.
- Panel **HTTP 5xx ratio** dùng cùng service/environment filter.
- Panel **p95 latency** từ Prometheus histogram.
- Logs liên kết tới Loki và traces liên kết tới Tempo.
- Variables `service`, `environment`, `region`.

Ba công cụ có thể cùng đưa dashboard này lên Grafana, nhưng khác nhau ở cách mô tả và duy trì:
- Terraform đọc JSON và tạo/cập nhật tài nguyên Grafana qua provider.
- Operator đọc manifest Kubernetes, chọn Grafana instance và đồng bộ dashboard qua controller.
- SDK tạo JSON từ các builder; sau đó cần một công cụ triển khai.

### 2.2. Luồng tổng quan

```mermaid
flowchart TD
  A["Yêu cầu dashboard: RPS / Error / p95"] --> B{"Cần tạo definition bằng code có type?"}
  B -->|Có| C["Grafana Foundation SDK"]
  B -->|Không| D["Export JSON đã review hoặc schema JSON/YAML"]
  C --> E["Artifact: dashboard JSON"]
  D --> E
  E --> F{"Ai sở hữu việc triển khai?"}
  F -->|Terraform / IaC đa nền tảng| G["Terraform: plan / apply / state"]
  F -->|Kubernetes CRD / GitOps| H["Grafana Operator: CR + reconcile"]
  F -->|Workflow khác| I["Grafana CLI/API/Git Sync/File provisioning"]
  G --> J["Grafana + Prometheus / Loki / Tempo"]
  H --> J
  I --> J
  J --> K["Verify: UI + query + permissions + links"]
```

**Không** chạy cả Terraform `grafana_dashboard` và Operator `GrafanaDashboard` cùng quản lý một dashboard UID trên cùng Grafana instance. Nếu cùng sở hữu, controller này có thể ghi đè lần apply của controller kia; diff/drift trở nên khó lý giải.

## 3. So sánh ba lựa chọn

| Tiêu chí | Terraform | Grafana Operator | Foundation SDK |
|---|---|---|---|
| Bản chất | Declarative IaC provider quản lý tài nguyên | Kubernetes Operator quản lý Custom Resources | Thư viện code builder tạo definitions |
| Định dạng chính | HCL + dashboard JSON | YAML CRDs + JSON/nguồn dashboard | Go, TypeScript, Python, Java, PHP và JSON sinh ra |
| Nơi chạy | CI runner/máy quản trị có mạng tới Grafana API | Controller chạy trên Kubernetes | Build job/máy dev/CI có runtime ngôn ngữ |
| Nơi Grafana chạy | Cloud, Enterprise, OSS tùy resource | Thường Kubernetes/OpenShift; có mô hình quản lý external Grafana theo operator | Bất kỳ Grafana tương thích mà artifact được deploy tới |
| Quản lý dashboard/folder | Có | Có | Tạo định nghĩa; không tự reconcile |
| Quản lý tài nguyên rộng | Nhiều resource: stack, datasource, alert, teams, RBAC tùy edition | Chủ yếu resources nằm trong phạm vi CRDs Operator | Tập trung strongly typed resource generation |
| Cơ chế thay đổi | `terraform plan` → review → `apply` | `kubectl apply`/GitOps → controller reconcile | Build code → JSON → công cụ publish |
| Phát hiện drift | Refresh/plan trong workflow tiếp theo | Reconciliation theo chu kỳ và sự kiện | Không có vòng reconcile riêng |
| Nguồn trạng thái | Terraform state + HCL/JSON | Kubernetes API objects + desired spec | Source code + generated artifact |
| Điểm mạnh | Quản lý Grafana cùng hạ tầng/Cloud, plan/diff | Native Kubernetes GitOps, auto reconcile | Tái sử dụng code, strong typing, composition, test |
| Hạn chế chính | Cần quản lý state, credentials, kế hoạch apply | Cần cluster/CRDs/Operator và quyền namespace | Cần chọn công cụ deploy, xử lý SDK/schema versions |
| Đối tượng phù hợp | Platform/IaC/SRE đã dùng Terraform | Platform/K8s teams dùng Argo CD/Flux | Developer/team có nhiều dashboard lặp mẫu |
| Đơn vị rollback | Git revision + plan/apply/state phù hợp | Git rollback manifest + reconcile | Rebuild artifact từ commit cũ rồi redeploy |
| Chi phí vận hành | Runner, state backend, review controls | Controller, CRDs, upgrades, cluster RBAC | Toolchain lập trình, dependencies, build pipeline |

**Lưu ý hỗ trợ:** Grafana Operator là dự án cộng đồng, không được Grafana Labs hỗ trợ thương mại như một phần bảo hành sản phẩm. Đội vận hành cần có năng lực tự theo dõi Operator/CRDs, xử lý version và bảo trì controller. Terraform provider và Foundation SDK cũng cần kiểm tra versions/độ phủ API theo resource; không giả định mọi Grafana edition có cùng quyền/tính năng.

## 4. Cây quyết định: chọn theo cách triển khai

```mermaid
flowchart TD
  A["Bạn cần quản lý dashboard Grafana như code"] --> B{"Grafana và GitOps vận hành chủ yếu trên Kubernetes?"}
  B -->|Có| C{"Chấp nhận quản lý CRDs và Operator cộng đồng?"}
  C -->|Có| D["Ưu tiên Grafana Operator"]
  C -->|Không| E["Xem Terraform / Git Sync / file provisioning"]
  B -->|Không| F{"Đội đã quản lý hạ tầng bằng Terraform?"}
  F -->|Có| G["Ưu tiên Terraform"]
  F -->|Không| H["Chọn cơ chế deploy sẵn có: API/CLI/Git Sync"]
  D --> I{"Nhiều panel lặp mẫu / cần typed composition?"}
  G --> I
  H --> I
  I -->|Có| J["Thêm Foundation SDK ở bước build"]
  I -->|Không| K["Dùng JSON export/schema có kiểm soát"]
  J --> L["Một resource = một deployment owner"]
  K --> L
```

### 4.1. Nếu đã dùng Terraform toàn hệ thống

Ưu tiên Terraform khi:
- Grafana Cloud/OSS/Enterprise được quản lý cùng folders, datasources, alerts, access policies hoặc stack resources.
- Team có workflow `terraform plan`/review/apply, state backend và secrets management.
- Cần phối hợp cấu hình Grafana với hạ tầng cloud, network, IAM và CI.
- Không muốn vận hành thêm Kubernetes Operator chỉ để đưa vài dashboard lên Grafana.

Có thể **kết hợp Foundation SDK** nếu muốn sinh nhiều dashboard JSON từ templates/code mà vẫn để Terraform quản lý việc tạo/cập nhật.

### 4.2. Nếu Kubernetes là hệ quản trị trung tâm

Ưu tiên Grafana Operator khi:
- Có Kubernetes cluster, quyền quản lý CRDs và GitOps controller (Argo CD/Flux).
- Mong muốn khai báo `Grafana`, `GrafanaFolder`, `GrafanaDatasource`, `GrafanaDashboard` bằng YAML.
- Chấp nhận controller liên tục reconcile cấu hình Grafana.
- Có người chịu trách nhiệm CRD schema, controller upgrades, namespace scope và security.

Không phải chỉ vì Grafana nằm trong Kubernetes thì **bắt buộc** phải dùng Grafana Operator. Một hệ thống K8s vẫn có thể dùng Terraform, Helm sidecar, Git Sync hoặc file provisioning nếu chúng là công cụ đã được quản trị tốt.

### 4.3. Nếu vấn đề lớn nhất là lặp cấu hình dashboard

Ưu tiên **Foundation SDK như công cụ sinh dashboard** khi:
- Cùng một mẫu RED dashboard cần tạo cho hàng chục/hàng trăm services.
- Cần chia sẻ hàm dựng panel, variable, threshold và data links.
- Cần IDE autocomplete/type checking, unit tests, code review.
- Team quen Go/TypeScript/Python/Java/PHP hơn chỉnh JSON thủ công.

Nhưng sau SDK, vẫn phải có **lựa chọn triển khai**. Thực tế phổ biến:
- Foundation SDK → JSON → Terraform.
- Foundation SDK → JSON → Grafana Operator (CRD hoặc ConfigMap/OCI tùy hỗ trợ).
- Foundation SDK → JSON → Grafana CLI/API/Git Sync, nếu đó là workflow đã có.

### 4.4. Khi nào không chọn cả ba?

Nếu chỉ có một dashboard nhỏ, một instance, không có GitOps/IaC và team chủ yếu chỉnh trực tiếp trong Grafana, có thể dùng:
- Export/import JSON theo quy trình review.
- File provisioning có kiểm soát.
- Git Sync theo phiên bản/tính năng hỗ trợ.
- Grafana API/CLI nếu cần tự động hóa nhẹ.

Không thêm Terraform/Operator/SDK chỉ để “có tool”, vì chi phí bảo trì có thể vượt giá trị.

## 5. Terraform: quản lý tài nguyên Grafana cùng IaC

Grafana Terraform provider kết nối tới Grafana API bằng credentials có quyền phù hợp. Các resources HCL khai báo trạng thái mong muốn: folders, dashboards, datasources, alerting và những loại tài nguyên khác tùy sản phẩm/edition/provider. Terraform lưu ánh xạ tài nguyên vào **state**; mỗi lần plan/apply có thể đối chiếu trạng thái và thay đổi cần thực hiện.

### 5.1. Trường hợp phù hợp

Nên chọn Terraform khi:
- Đội đã quản lý infrastructure/cloud bằng Terraform và có state backend, review, CI runners.
- Muốn quản lý folders, datasources, alerts, permissions cùng dashboards.
- Grafana Cloud hoặc tự quản lý không nhất thiết chạy trong Kubernetes.
- Muốn hiển thị thay đổi dự kiến qua `terraform plan` trước khi phê duyệt.
- Muốn giữ một nguồn phiên bản Git cho topology hạ tầng và cấu hình quan sát.

Terraform cũng có hạn chế:
- Cần quản lý state, locking, identity credentials và provider upgrades.
- Không liên tục reconcile theo cách một Kubernetes controller chạy nền; drift thường được phát hiện ở lần refresh/plan/apply tiếp theo.
- Cần hiểu ownership khi tài nguyên có thể bị chỉnh ngoài Terraform.
- Một thay đổi HCL thiếu review có thể xóa/đổi quyền hoặc di chuyển nhiều dashboards cùng lúc.

### 5.2. Terraform tối giản: provider, folder và dashboard

Ví dụ HCL minh họa một dashboard file JSON đã được xuất từ Grafana hoặc tạo từ SDK:

```hcl
terraform {
  required_providers {
    grafana = {
      source = "grafana/grafana"
      # Ghim provider version đã kiểm thử trong dự án thực.
    }
  }
}

variable "grafana_url" {
  type        = string
  description = "URL của Grafana instance đích"
}

variable "grafana_token" {
  type        = string
  sensitive   = true
  description = "Service account token qua secret manager/CI"
}

provider "grafana" {
  url  = var.grafana_url
  auth = var.grafana_token
}

resource "grafana_folder" "observability" {
  title = "Application Observability"
}

resource "grafana_dashboard" "checkout_red" {
  folder      = grafana_folder.observability.uid
  config_json = file("${path.module}/generated/checkout-red.json")
}
```

Cần hiểu chính xác:
- `grafana_folder.observability` quản lý folder.
- `grafana_dashboard.checkout_red` quản lý dashboard; `config_json` là nội dung **mô hình dashboard**, không phải raw metrics.
- `file(...)` đọc JSON đã tồn tại **lúc Terraform tính plan**. Nếu dùng SDK, CI phải generate file trước khi chạy `terraform plan`.
- Cách tham chiếu folder UID, import và thuộc tính provider thay đổi theo provider version; so với provider schema đang pin.
- Ví dụ không kèm token thật, dữ liệu Prometheus/Loki/Tempo, dashboard JSON hoàn chỉnh hoặc quyền instance.

Trong dự án thật cần **pin provider version** và commit lockfile. Không sử dụng phiên bản provider mới nhất vô điều kiện trong CI production.

### 5.3. Lệnh triển khai và điểm chặn phê duyệt

Quy trình khái niệm:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan -out=tfplan
# Review plan trước khi thực hiện thay đổi.
terraform apply tfplan
```

Đây là lệnh cho **môi trường lab/CI được cấp phép**, không phải yêu cầu thực thi trên module học liệu hiện tại.

Phân biệt:
- `init` chuẩn bị provider/backend.
- `fmt -check` và `validate` kiểm tra hình thức/cấu trúc Terraform.
- `plan` cho biết actions dự kiến (create/update/delete/replace).
- `apply` thực sự tạo/cập nhật/xóa tài nguyên qua Grafana API.
- Save plan để người duyệt kiểm tra chính thay đổi sẽ apply, nhưng plan file có thể chứa thông tin nhạy cảm; bảo vệ artifact.
- Sau apply, cần xác minh dashboard, source metrics và quyền bằng Grafana UI/Explore.

**Terraform plan không kiểm chứng PromQL là query đúng về số liệu.** Nếu JSON có tên metric sai, Terraform vẫn có thể tạo dashboard nhưng Grafana panel No data.

### 5.4. Terraform state không phải file bí mật vô hại

State có thể lưu cấu hình và các giá trị nhạy cảm từ resources. `sensitive = true` chủ yếu giúp che nội dung trong một số output, không thay thế mã hóa state, phân quyền backend và rotation.

Quy tắc:
- Dùng remote backend được bảo vệ (mã hóa, phân quyền, locking, backup).
- Token dùng service account với **least privilege**, nhận từ CI secret manager hoặc biến môi trường, không commit vào Git.
- Không để `terraform.tfvars` chứa mật khẩu/tokens thật trong repository.
- Xem xét log CI và plan artifacts có thể tiết lộ metadata hay secrets.
- Phân tách state theo môi trường, team hoặc lifecycle khi tránh blast radius.
- Kiểm tra quyền API cần cho từng resource; token có quyền dashboard không nhất thiết có quyền data source/alerting/RBAC.

### 5.5. Drift và import tài nguyên đang tồn tại

Giả sử một Editor thay ngưỡng p95 trong UI, nhưng file JSON của Terraform vẫn giữ ngưỡng cũ. Lần `plan` tiếp theo có thể cho thấy drift, và `apply` có thể đưa dashboard về định nghĩa Git.

Các lựa chọn có kiểm soát:
1. Nếu UI thay đổi chỉ là thử nghiệm: ghi thay đổi mong muốn vào Git, review.
2. Nếu UI là sửa nóng được phê duyệt: export/review và cập nhật source of truth trước lần apply tiếp.
3. Nếu dashboard do người khác sở hữu: không thêm cùng UID vào Terraform khi chưa chuyển ownership.
4. Nếu đang đưa dashboard tồn tại vào Terraform: dùng workflow import được provider hỗ trợ và kiểm tra state/UID trước khi cho phép áp dụng.

Không xóa state hoặc ép overwrite dashboard chỉ để plan trở nên “sạch” mà chưa hiểu resource ownership.

### 5.6. Tạo hàng loạt dashboards

Nếu nhiều JSON đã được generate:

```hcl
resource "grafana_dashboard" "applications" {
  for_each = fileset("${path.module}/generated", "*.json")

  folder      = grafana_folder.observability.uid
  config_json = file("${path.module}/generated/${each.key}")
}
```

Đây là cách triển khai hàng loạt, không phải phép tạo JSON. Nếu một file bị xóa khỏi generated folder, resource tương ứng có thể bị Terraform đề xuất destroy. Vì vậy:
- Preview plan diff ở PR.
- Không chấp nhận xóa hàng loạt dashboards mà không có approval.
- Kiểm tra UID ổn định và collision giữa các file.
- Có quy trình tạo mới, deprecate và xóa dashboard.
- Tách bundle theo chủ sở hữu/impact khi số lượng rất lớn.

## 6. Grafana Operator: quản lý dashboard bằng Kubernetes Custom Resources

Grafana Operator là controller chạy trên Kubernetes/OpenShift và quan sát tài nguyên khai báo bằng CRDs. Một manifest `GrafanaDashboard` diễn đạt dashboard cần xuất hiện trên Grafana instance nào; controller xử lý việc đồng bộ. Nó phù hợp khi GitOps của tổ chức đã có Argo CD/Flux và Kubernetes API là nơi khai báo cấu hình.

> **Giới hạn hỗ trợ:** Grafana Operator là dự án cộng đồng và không được Grafana Labs cung cấp hỗ trợ thương mại. Kiểm tra release notes, Operator version, CRD schema và khả năng tương thích Grafana trước khi quyết định production.

### 6.1. Hệ thống cần có những gì?

- Kubernetes/OpenShift cluster được phép cài Operator và CRDs.
- Quyền RBAC theo namespace, ServiceAccount và Secrets cho Operator.
- Một hoặc nhiều Grafana instances được quản lý hoặc khai báo là external theo tính năng Operator/version.
- Git repository chứa manifests và GitOps sync/controller hoặc quy trình `kubectl apply` có kiểm soát.
- Dashboard JSON được embed/ref qua ConfigMap/URL/OCI theo tài liệu Operator.
- Quy tắc ownership tài nguyên rõ: tài nguyên có cùng UID không bị Terraform hay cơ chế khác đồng thời quản lý.

### 6.2. Đối tượng Custom Resources

| Custom Resource | Công dụng | Ghi chú |
|---|---|---|
| `Grafana` | Khai báo instance được Operator quản lý/đại diện | Có labels để các resources khác chọn |
| `GrafanaFolder` | Khai báo folder | Có thể cho dashboards tham chiếu bằng `folderRef` |
| `GrafanaDatasource` | Khai báo cấu hình datasource | Cần bảo vệ credentials; xác minh mapping |
| `GrafanaDashboard` | Dashboard ở schema Classic/V1 | JSON, URL, ConfigMap, OCI và nguồn khác tùy version |
| `GrafanaManifest` | Cơ chế khai báo resource API mới | Có thể dùng dashboard V2 theo tài liệu Operator tương ứng |
| Các CRDs alerting khác | AlertRuleGroup, ContactPoint, v.v. | Độ phủ/phiên bản tùy Operator release |

Không mặc định mỗi Grafana plugin/resource mới đều đã có CRD chuyên biệt. Nếu cần loại tài nguyên Operator chưa hỗ trợ, có thể chọn Terraform/API hoặc resource manifest hỗ trợ, nhưng **mỗi tài nguyên vẫn phải có một owner**.

### 6.3. Ví dụ manifest Grafana instance, folder và dashboard

Ví dụ dưới đây chỉ minh họa những trường quan trọng. Để triển khai thật, cần Grafana instance/Operator được cài đặt và một JSON dashboard đầy đủ đã validation.

```yaml
apiVersion: grafana.integreatly.org/v1beta1
kind: GrafanaFolder
metadata:
  name: application-observability
  namespace: observability
spec:
  instanceSelector:
    matchLabels:
      dashboards: "production"
  title: "Application Observability"
---
apiVersion: grafana.integreatly.org/v1beta1
kind: GrafanaDashboard
metadata:
  name: checkout-red
  namespace: observability
spec:
  instanceSelector:
    matchLabels:
      dashboards: "production"
  folderRef: application-observability
  resyncPeriod: 10m
  json: |
    {
      "id": null,
      "uid": "checkout-red",
      "title": "Checkout RED",
      "schemaVersion": 40,
      "panels": [],
      "templating": {"list": []}
    }
```

Để manifest này chọn được Grafana:
- Một `Grafana` CR (hoặc Grafana external được Operator nhận diện) phải có `metadata.labels.dashboards: "production"`.
- `instanceSelector.matchLabels` phải khớp với instance mong muốn; nếu không, dashboard không được gán.
- `GrafanaFolder` và `GrafanaDashboard` trong ví dụ cùng namespace; cross-namespace import có quy tắc/bảo vệ riêng theo Operator.
- `folderRef` trỏ **tên GrafanaFolder CR**, không phải dashboard folder display title.
- `json` hiện là skeleton trống, không có panel truy vấn; **phải thay bằng JSON dashboard Classic hợp lệ đã xuất/generate** trước khi có giá trị quan sát.
- `schemaVersion: 40` trong ví dụ chỉ minh họa metadata Classic; không nên đoán version này cho một Grafana khác.

### 6.4. `instanceSelector` là điều kiện phân phối, không phải dashboard filter

`instanceSelector` chọn **Grafana instance nhận resource** bằng labels của Kubernetes object. Nó khác hoàn toàn với:
- Dashboard variable `$service`.
- PromQL matcher `service=~"..."`.
- Kubernetes Deployment selector của ứng dụng.

Sai nhãn instanceSelector làm resource không được reconcile tới nơi dự kiến dù YAML hợp lệ.

### 6.5. Reconciliation và resync

Operator theo dõi desired state trong Kubernetes và thường đồng bộ lại qua Grafana API. Tài liệu Operator cho phép đặt `spec.resyncPeriod` (mặc định ở một số version là 10 phút) và `spec.suspend` để tạm dừng.

Hệ quả vận hành:
- Một chỉnh sửa dashboard trong UI có thể bị Operator **ghi đè** ở lần reconcile tiếp theo.
- Nếu cần chỉnh panel để thử, sao chép dashboard ra bản nháp; khi chốt đưa thay đổi trở về manifest/JSON trong Git.
- `resyncPeriod: 0m` có thể tắt đồng bộ định kỳ, nhưng theo tài liệu Operator resource vẫn có thể được sync khi CR thay đổi hoặc controller restart. Không dùng nó làm cơ chế bảo vệ những sửa đổi UI không được quản lý.
- Khi controller tắt hoặc bị lỗi, trạng thái thực tế có thể drift cho đến khi reconcile phục hồi.
- Theo dõi Operator logs, conditions/status và Grafana API errors khi dashboard không xuất hiện.

### 6.6. ConfigMap, OCI, URL hay embed JSON?

| Cách cung cấp | Lợi ích | Rủi ro/caveat |
|---|---|---|
| `spec.json` inline | Dễ hiểu, ít thành phần | Manifest rất lớn/khó review |
| `configMapRef` | Tách JSON và resource selector | Phải cập nhật/đồng bộ ConfigMap đúng |
| `spec.url` | Lấy dashboard từ URL đã quản lý | Tính sẵn có, checksum/version, TTL cache |
| OCI artifact | Đóng gói và version hóa JSON | Registry access, artifact signing/retention |
| `gzipJson` | Giảm kích thước khi JSON lớn | Khó review trực tiếp, cần bước build |
| `jsonnet` | Cách tạo động cũ trong CR | Một số tính năng Jsonnet đã deprecated; ưu tiên SDK theo khuyến nghị mới |

Chọn theo năng lực đội ngũ và chính sách bảo mật. Khi dùng URL/OCI, pin version/digest và xác minh nguồn; không phụ thuộc nhánh luôn thay đổi trong production.

### 6.7. An toàn Kubernetes và cross-namespace

- Dùng Namespace và ServiceAccount chuyên trách.
- Phân quyền tạo/sửa các Grafana CRDs theo least privilege.
- Không đặt password/API tokens trong manifest/dashboard JSON công khai; dùng Kubernetes Secrets và cơ chế tham chiếu do Operator hỗ trợ.
- Xác nhận `instanceSelector` và cross-namespace import không vô tình đẩy dashboard nhạy cảm tới nhiều Grafana instances.
- Với `GrafanaFolder` và `GrafanaDashboard`, xóa CR có thể dẫn tới xóa tài nguyên được quản lý tại Grafana; phải xem policy và backup trước.
- Giám sát sự kiện/conditions trên CR, không chỉ nhìn GitOps app báo Synced.

### 6.8. Chỗ Operator không tối ưu

Cân nhắc Terraform hoặc phương án khác khi:
- Grafana chủ yếu dùng Cloud và team không vận hành K8s/CRDs.
- Cần quản lý một phạm vi resource Grafana Cloud lớn hơn coverage của Operator.
- Đội không muốn chịu chi phí controller, CRD upgrades và trách nhiệm hỗ trợ cộng đồng.
- Đã có Terraform làm source of truth cho cùng Grafana resources.
- Version/schema dashboard mới chưa được CRD cụ thể hỗ trợ (đặc biệt dashboard V2).

Không dùng Grafana Operator chỉ vì tên công cụ nghe có vẻ “cloud-native” nếu hạ tầng không cần nó.

## 7. Foundation SDK: sinh dashboard từ mã có cấu trúc

Grafana Foundation SDK là bộ thư viện và types/builder cho phép định nghĩa panels, queries, variables, transformations, thresholds, links và các resource khác bằng ngôn ngữ lập trình. SDK hỗ trợ **Go, TypeScript, Python, Java và PHP** theo tài liệu Grafana; mức trưởng thành của từng language package, API và version có thể khác nhau.

### 7.1. Vì sao dùng SDK thay vì chỉnh JSON bằng tay?

JSON thủ công có thể chứa hàng trăm fields lặp lại. Khi tạo dashboard cho nhiều service, các lỗi như sai tên field, override, query refID hoặc thiếu section rất dễ xảy ra. SDK giúp:

- Có builder methods và IDE completion.
- Kiểm tra type/schema trước khi export, phát hiện một số sai sót sớm.
- Tái sử dụng hàm dựng panel theo template.
- Sinh dashboards cho nhiều workloads/regions từ cấu hình.
- Test logic sinh queries, IDs, thresholds và links.
- Ghi source code vào Git thay vì chỉnh một blob JSON lớn.

Tuy nhiên, **strong typing không tự chứng minh PromQL/LogQL/TraceQL trả số liệu đúng**. SDK có thể build thành JSON hợp lệ trong khi dashboard target trỏ nhầm datasource hoặc service metric chưa được instrument.

### 7.2. SDK không phải “Terraform thứ ba”

Các trách nhiệm:
- **SDK:** tạo `dashboard JSON` (hoặc resource format được hỗ trợ).
- **Terraform/Operator/API/CLI/Git Sync:** đưa cấu hình lên Grafana.
- **Prometheus/Loki/Tempo:** chứa dữ liệu sẽ được query khi panel chạy.
- **Grafana RBAC:** quyết định ai xem/sửa và ai query data source.

Nếu chạy một script SDK để in JSON ra stdout rồi dừng, trên Grafana instance **chưa có dashboard mới**. Cần bước publish và kiểm thử riêng.

### 7.3. Cài SDK trong môi trường phù hợp

Tài liệu chính thức đưa ví dụ:

```bash
# TypeScript / Node.js:
npm install @grafana/grafana-foundation-sdk

# Go:
go get github.com/grafana/grafana-foundation-sdk/go@latest
```

Trong CI production, không dùng `@latest`/dynamic dependency khi cần build tái lập. Ghim package version bằng lockfile/Go module và kiểm tra Grafana target version. Grafana Foundation SDK có thể làm việc với Grafana >= 10, nhưng các phiên bản API/schema mới được tối ưu tốt hơn cho Grafana mới; kiểm tra khả năng tương thích thay vì cho rằng mọi builder option đều hoạt động trên mọi release.

### 7.4. Ví dụ TypeScript sinh một Time series panel Prometheus

Đoạn dưới minh họa builder pattern được công bố trong Foundation SDK, đồng thời sử dụng metric/label giả định của bài học. Kết quả phải được build thành một JSON file và được công cụ triển khai tiếp nhận.

```typescript
import { DashboardBuilder } from '@grafana/grafana-foundation-sdk/dashboard';
import { PanelBuilder } from '@grafana/grafana-foundation-sdk/timeseries';
import { DataqueryBuilder } from '@grafana/grafana-foundation-sdk/prometheus';

const builder = new DashboardBuilder('Checkout RED')
  .uid('checkout-red')
  .tags(['application', 'red', 'as-code'])
  .refresh('1m')
  .time({ from: 'now-1h', to: 'now' })
  .withPanel(
    new PanelBuilder()
      .title('HTTP request rate')
      .withTarget(
        new DataqueryBuilder()
          .expr(
            'sum(rate(http_server_requests_total{service="checkout"}[$__rate_interval]))'
          )
          .legendFormat('requests/s')
      )
  );

const dashboard = builder.build();
console.log(JSON.stringify(dashboard, null, 2));
```

Cần bổ sung trong ứng dụng thực:
- Chọn datasource UID/type phù hợp, thay vì phụ thuộc datasource mặc định vô thức.
- Chọn unit “requests/sec”, proper legend, title/description và thresholds.
- Thêm environment/service variables nếu tái sử dụng giữa nhiều môi trường.
- Giữ dashboard UID ổn định theo chính sách.
- Kiểm tra PromQL metric name, label `service` và sample rate trên backend thật.

Các methods/type signature có thể đổi khi nâng SDK; pin version và chạy build/typecheck trong CI. Đoạn code là **mẫu học tập**, không phải một deployment hoàn chỉnh hoặc bằng chứng metric tồn tại.

### 7.5. Tái sử dụng builder theo service

Ví dụ cấu trúc logic:

```text
ServiceConfig
  ├─ serviceName
  ├─ environment
  ├─ dashboardUid
  ├─ prometheusDatasourceUid
  ├─ lokiDatasourceUid
  ├─ tempoDatasourceUid
  ├─ rpsTarget
  ├─ errorTarget
  └─ latencyTarget

buildRedDashboard(ServiceConfig)
  ├─ buildTrafficPanel()
  ├─ buildErrorsPanel()
  ├─ buildLatencyPanel()
  ├─ addServiceVariables()
  ├─ addLogsAndTracesLinks()
  └─ build() -> JSON
```

Một function tạo dashboard từ cấu hình có thể sinh 50 dashboards, nhưng phải tránh:
- Dùng cùng UID cho tất cả service.
- Hard-code production datasource UID trong staging.
- Gán cùng ngưỡng SLO cho workloads có contract khác nhau.
- Tạo panels có PromQL sai label contract.
- Tăng không kiểm soát cardinality/regex queries khi nhân bản.

### 7.6. Từ code tới artifact

Luồng build khuyến nghị:

```mermaid
flowchart LR
  A["SDK source code + service config"] --> B["Typecheck / unit tests"]
  B --> C["Generate dashboard JSON"]
  C --> D["JSON/schema checks"]
  D --> E["Artifact lưu trong CI/repo"]
  E --> F["Terraform / Operator / Grafana CLI"]
  F --> G["Grafana đích"]
  G --> H["Smoke test queries + permissions"]
```

Lưu ý:
- CI phải **kiểm tra generated artifact** trước khi deploy, không chỉ kiểm tra source code compile.
- Nếu JSON được commit, xem diff generated files trong PR để phát hiện thay đổi bất ngờ.
- Nếu JSON không commit, bảo đảm build deterministic từ source, dependency versions và config tương ứng.
- Không cho generator tự push tới production khi pipeline khác cũng quản lý dashboard đó.
- Sử dụng SDK để chuẩn hóa panel code, không dùng SDK output làm đường tắt bỏ qua review bảo mật.

### 7.7. Khi nào không nên dùng SDK?

Có thể không cần SDK nếu:
- Dashboard chỉ có vài panels đơn giản, ít thay đổi, export JSON dễ review.
- Đội chưa có runtime/toolchain Go/TypeScript/Python phù hợp.
- Lợi ích tái sử dụng nhỏ hơn chi phí duy trì generator.
- Dashboard phụ thuộc plugin đặc thù chưa được SDK builders hỗ trợ đầy đủ.
- Grafana target version khác biệt lớn so với schema SDK đang xuất.

Không buộc toàn đội chuyển sang SDK nếu phần lớn dashboards được quản lý tốt bằng JSON Git Sync hoặc Terraform file provisioning hiện có.

## 8. Kết hợp công cụ: ai tạo, ai triển khai?

Đây là phần quan trọng nhất khi chọn công cụ: **Terraform/Operator và Foundation SDK bổ sung nhau**, nhưng **Terraform và Operator không nên cùng sở hữu một tài nguyên**.

### 8.1. Kết hợp A: Foundation SDK + Terraform

Phù hợp cho hệ thống Cloud/IaC nhiều resource:
1. Developer viết `buildRedDashboard()` bằng SDK.
2. CI chạy typecheck/tests và sinh `checkout-red.json`.
3. Terraform `grafana_dashboard.config_json = file(...)` đọc JSON đó.
4. CI chạy `terraform plan`, review, approval.
5. `apply` tới Grafana instance và chạy smoke tests.
6. Sửa dashboard từ source SDK rồi rebuild, không chỉnh trực tiếp trong UI production.

Mô hình ownership:
- **SDK** là chủ sở hữu *định nghĩa nội dung panel*.
- **Terraform** là chủ sở hữu *resource dashboard trong Grafana*.
- **Grafana backend** là nơi thực hiện queries, không phải chủ sở hữu source code.

### 8.2. Kết hợp B: Foundation SDK + Grafana Operator

Phù hợp Kubernetes GitOps:
1. SDK build JSON từ code/biến môi trường.
2. CI đóng JSON vào ConfigMap hoặc `spec.json` của `GrafanaDashboard` (hoặc OCI artifact được hỗ trợ).
3. Commit manifest/asset vào Git.
4. Argo CD/Flux apply Custom Resource tới cluster.
5. Grafana Operator reconcile CR tới đúng Grafana instance.
6. Kiểm tra CR status/conditions và Grafana UI + datasource queries.

Cảnh báo:
- Dữ liệu chèn vào ConfigMap/CR manifest phải phù hợp giới hạn kích thước K8s/etcd.
- Không đưa secrets vào generated JSON.
- Phải đồng bộ đúng revision JSON và manifest (đặc biệt khi tham chiếu ConfigMap/OCI).
- Nếu dùng dashboard V2, chọn resource/manifest tương ứng Operator version; đừng ép V2 vào CRD Classic.

### 8.3. Kết hợp C: SDK + API/CLI/Git Sync

Nếu tổ chức có workflow build/publish riêng:
- SDK tạo JSON.
- Grafana CLI `gcx`, HTTP API hoặc Git Sync đưa artifact tới Grafana theo hỗ trợ phiên bản.
- CI xác minh resource tồn tại và query hoạt động.

Tuy nhiên, cần định nghĩa rõ ai là **single writer**. Không đồng thời bật một Git Sync ghi đè dashboard mà Terraform cũng quản lý qua state.

### 8.4. Trường hợp nên tách ownership theo loại tài nguyên

Có thể phân chia:
- Terraform quản lý **Grafana Cloud stack và access policy**.
- Operator quản lý **dashboard và datasources của một Grafana nằm trong cluster**, nếu không đụng cùng tài nguyên Terraform.
- SDK tạo definition để Operator triển khai.

Hoặc:
- Terraform quản lý **folders, datasources, dashboards**.
- SDK chỉ tạo dashboard JSON.
- Không cài Operator cho cùng Grafana resources.

Điều cấm kỵ không phải “hai tools tồn tại trong cùng tổ chức”, mà là **hai controllers cùng ghi trạng thái mong muốn cho cùng tài nguyên**.

### 8.5. Bảng phân công quản trị

| Loại đối tượng | Công cụ chịu trách nhiệm | Người duyệt | Kiểm tra |
|---|---|---|---|
| Dashboard panels/queries | SDK source hoặc dashboard JSON | SRE + service owner | Build + query tests |
| Dashboard resource UID/folder | Terraform hoặc Operator — chỉ một | Platform owner | Plan/CR status + UI |
| Datasource endpoint/credentials | Một hệ IaC/provisioning rõ ràng | Security + observability | Connection health + RBAC |
| Grafana folder permissions | Tool sở hữu folder/role | Security/team owner | Viewer smoke test |
| CI deployment credentials | Secret manager + workload identity | Security | Least privilege/rotation |
| Incident runbook links | Source dashboard hoặc docs-as-code | On-call owner | Link opens with Viewer |

### 8.6. Thí dụ xung đột hai controllers

Giả sử Grafana instance có dashboard UID `checkout-red`:

- Terraform định nghĩa threshold p95 = 1.0 s.
- Operator `GrafanaDashboard` định nghĩa threshold p95 = 0.8 s.
- Terraform chạy `apply` lúc 10:00: Grafana thể hiện 1.0 s.
- Operator reconcile lúc 10:05: dashboard trở thành 0.8 s.
- Terraform `plan` lúc 10:10: thấy drift và đề xuất đưa về 1.0 s.

Đây là **configuration conflict**, không phải dashboard không ổn định do Grafana. Cách giải quyết: chọn một owner theo UID/instance, gỡ resource trùng từ controller khác bằng quy trình transfer ownership, review lịch sử/source và chạy verify.

**Không** giải quyết bằng việc giảm resync tạm thời, thêm `ignore_changes` trên diện rộng hoặc tắt logging để không thấy drift.

## 9. Chọn đúng dashboard schema: Classic/V1 và V2 Resource

Không nên bàn công cụ triển khai mà bỏ qua **định dạng dashboard**. Grafana có các biến thể model/API tùy phiên bản:
- **Classic dashboard JSON**: mô hình truyền thống có `title`, `panels`, `templating`, `schemaVersion`, `uid`.
- **V1 Resource**: dạng API resource bọc mô hình dashboard kiểu cũ theo convention khác.
- **V2 Resource**: cấu trúc resource mới với components/layout/element references, phù hợp các tính năng mới khi phiên bản hỗ trợ.

### 9.1. Hệ quả với Terraform

Resource `grafana_dashboard` thường tiêu thụ JSON dashboard theo cách provider hỗ trợ; khả năng triển khai V2 có thể cần resource/API khác. Trước khi tự kết luận “Terraform triển khai được mọi JSON”, kiểm tra:
1. Phiên bản Grafana đích.
2. Phiên bản Grafana Terraform provider.
3. Resource/schema mà provider hỗ trợ.
4. Dashboard model của artifact xuất.
5. Cách UID/folder/namespace được biểu diễn.

Không biến file V2 thành Classic bằng cách đổi tên một vài keys thủ công; hai models khác cấu trúc.

### 9.2. Hệ quả với Grafana Operator

Theo tài liệu Operator hiện hành:
- `GrafanaDashboard` CRD hỗ trợ **Classic/V1 dashboard model**.
- Dashboard theo **V2 schema** không được xử lý trực tiếp bởi `GrafanaDashboard` trong cùng hình thức.
- Đối với V2, có thể dùng **`GrafanaManifest`** với `spec.template` mô tả resource loại `Dashboard` v2 theo ví dụ chính thức.

Dễ sai:

```yaml
# Anti-pattern minh họa: không nhúng dashboard V2 trực tiếp
# vào spec.json của GrafanaDashboard rồi kỳ vọng Operator
# tự chuyển đổi schema V2 thành Classic.
kind: GrafanaDashboard
spec:
  json: '{"apiVersion":"dashboard.grafana.app/v2beta1", ...}'
```

Ví dụ trên **cố ý không hợp lệ/không đầy đủ** để minh họa anti-pattern; không chạy nó. Khi dùng V2, tham khảo `GrafanaManifest` và đúng `apiVersion` theo Grafana/Operator versions đã pin.

### 9.3. Hệ quả với Foundation SDK

Foundation SDK tạo strongly typed models theo package và schema versions. Sau khi build:
- Ghi rõ model mà generator xuất.
- Kiểm tra cấu trúc JSON bằng schema/validator tương ứng.
- So với target Grafana version và deployment tool.
- Dùng API/resource thích hợp, không giả định JSON chỉ cần có `title` và `panels` là đủ với mọi target.
- Chạy round-trip test: generate → import/deploy → readback → kiểm tra panel.

### 9.4. Ma trận tương thích tối thiểu

| Câu hỏi | Terraform | Operator | SDK |
|---|---|---|---|
| Dữ liệu đầu vào thuộc model nào? | JSON/resource provider chấp nhận | CRD `GrafanaDashboard` hay `GrafanaManifest` | Builder/schema sinh ra |
| Ai định danh dashboard? | `uid` trong JSON hoặc resource metadata theo provider | CR name/`spec.uid` và model UID | Mã tạo UID |
| Ai gán folder? | `grafana_dashboard.folder` | `folderRef`/`folderUID` hoặc manifest resource | Thường được quyết định ở bước deploy |
| Ai xác minh schema? | Provider/API + CI | K8s CRD validation + Grafana API | SDK build/typecheck + schema tests |
| Ai chịu trách nhiệm dữ liệu hiển thị? | Grafana datasource/backend | Grafana datasource/backend | Grafana datasource/backend |

**Kết luận:** Schema compatibility là một tiêu chí chọn **cả generator và deployer**, không chỉ chọn một framework thích hợp ngôn ngữ.

## 10. Giữ datasource identity ổn định giữa các môi trường

Một dashboard Grafana có thể “deploy thành công” nhưng không có dữ liệu vì **datasource UID/tenant/metric contract** không khớp.

### 10.1. Ví dụ ba nguồn

| Tín hiệu | Nguồn | Panel / query minh họa |
|---|---|---|
| Metrics | Prometheus/Mimir | RPS, 5xx ratio, p95 latency qua PromQL |
| Logs | Loki | Logs ERROR của service/namespace qua LogQL |
| Traces | Tempo | TraceQL theo `resource.service.name` và trace links |

Đặt datasource UID minh họa theo môi trường:
- Staging: `prom-stg`, `loki-stg`, `tempo-stg`.
- Production: `prom-prod`, `loki-prod`, `tempo-prod`.

Không hard-code staging UID rồi deploy cùng JSON vào production, trừ khi team cố ý chuẩn hóa UIDs giống nhau ở các instance độc lập và đã xác minh không có cross-environment leakage.

### 10.2. Cách giảm khác biệt cấu hình

Có thể chọn một trong các chiến lược:
1. **Datasource UID giống nhau trên các Grafana instances độc lập**, mỗi instance trỏ backend tương ứng; an toàn nếu không chia sẻ cùng một instance với cả staging và production theo cách gây nhầm lẫn.
2. **Datasource variables**: dashboard có biến chọn datasource Prometheus/Loki/Tempo, cấu hình value mặc định theo environment.
3. **Generator config**: Foundation SDK nhận datasource UIDs từ service/environment configuration.
4. **Terraform/Operator mapping**: dùng cơ chế reference/mapping tương thích khi deploy.

Mọi chiến lược phải kiểm tra **backend tenant, permissions, environment và links**; “không No data” chưa chứng minh query đang xem production thật.

### 10.3. Query examples cho checkout

Prometheus RPS:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

Prometheus 5xx percentage (0–100):

```promql
100 *
sum(rate(http_server_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}",
  status_code=~"5.."
}[$__rate_interval]))
/
sum(rate(http_server_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}"
}[$__rate_interval]))
```

Loki log filter:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
| json
| level="ERROR"
```

Tempo TraceQL:

```traceql
{ resource.service.name = "checkout" }
```

**Caveat:** Tên metrics, labels, fields và TraceQL attributes là **hợp đồng dữ liệu minh họa**. Prometheus `service`, Loki `service_name` và Tempo `resource.service.name` có thể khác nhau. SDK/Terraform/Operator có thể deploy cùng query nhưng **không tự bổ sung instrumentation**, scrape targets hoặc trace context.

### 10.4. No data không chỉ là lỗi code

Khi dashboard mới deploy không có dữ liệu:
1. Xác nhận datasource UID và type.
2. Xác nhận URL/tenant quyền của backend.
3. Mở Explore, chạy selector đơn giản.
4. Xác nhận metric name, labels/attributes và time range.
5. Xem transform/field type nếu query có dữ liệu nhưng panel trống.
6. Kiểm tra variables mặc định; staging có thể không có service prod.
7. Xem links sang Loki/Tempo, retention và sampling.
8. Ghi lỗi dựa trên bằng chứng, không tự mở regex match mọi environment.

### 10.5. SLO và semantics phải theo service

Một dashboard RED dùng lại cho 50 services không có nghĩa mọi service có cùng:
- Error definition (HTTP 5xx, 429, business errors).
- Latency SLO và buckets.
- Traffic profile (API online vs batch).
- Units (seconds vs milliseconds).
- Route normalization.
- Ownership và alert severity.

Generator nên nhận các policies/metric contracts từ configuration được review, không tạo dashboards “giống nhau về giao diện nhưng sai nghĩa” cho nhiều dịch vụ.

## 11. Identity, ownership và phân quyền

### 11.1. Dashboard UID là định danh bền vững

Grafana dashboard UID xuất hiện trong URLs, API calls, links và các resource models. Khi triển khai as-code:
- Giữ UID ổn định cho dashboard production muốn cập nhật.
- Dùng UID mới khi tạo bản sao thử nghiệm, tránh vô tình overwrite.
- Không cho generator tạo UID ngẫu nhiên mỗi lần build cho cùng dashboard.
- Xác minh UIDs unique trong phạm vi instance.
- Lập bảng mapping UID với folder/team/owner.

### 11.2. Folder không phải chỉ là cách sắp xếp

Folder permissions ảnh hưởng ai được View/Edit dashboard. Khi Terraform/Operator tạo folder, cần:
- Chủ sở hữu folders và nhóm được cấp quyền.
- View/Edit/Admin theo mô hình thực tế.
- Kế thừa quyền từ parent folder khi có.
- Quy tắc không cấp quyền rộng chỉ để CI deploy thành công.
- Kiểm thử bằng Viewer trên Grafana đích.

JSON dashboard có thể import vào folder khác và làm phạm vi truy cập thay đổi. Vì vậy folder mapping là một phần của deployment design, không phải metadata trang trí.

### 11.3. Credentials của deployer

| Công cụ | Identity điển hình | Phạm vi quyền cần xét |
|---|---|---|
| Terraform | Grafana service account token/Cloud access policy | CRUD resources do HCL quản lý |
| Grafana Operator | Kubernetes ServiceAccount + Grafana API credential/secret | Đọc CRDs/Secrets và đồng bộ Grafana resources |
| Foundation SDK | Không cần Grafana credential để generate JSON thuần | Chỉ cần credential nếu script/CI tự publish |
| CI/API/CLI | Token/identity được lưu trong secret manager | Tạo/cập nhật đúng folder/dashboard, không admin toàn instance |

Không để tokens trong source code, dashboard JSON, ConfigMap public, Git history hoặc Terraform variable default. Kiểm tra provider logs, TF state, K8s events và CI artifacts để tránh lộ secrets.

### 11.4. Namespace và tenant không đồng nghĩa

Kubernetes namespace `observability` là ranh giới quản lý các CR resources; nó **không tự tương đương** với Grafana organization hoặc Mimir/Loki/Tempo tenant. Cần kiểm soát:
- Kubernetes RBAC cho CRDs.
- Grafana folder/dashboard/data source permissions.
- Backend query/tenant identity.
- Network policies và secrets.
- Cross-namespace import của Operator nếu có.

Một Developer có quyền sửa `GrafanaDashboard` manifest không nên vì thế tự động có quyền truy vấn logs của mọi tenant.

### 11.5. Single writer cho mỗi đối tượng

Ghi rõ source of truth ở cấp tài nguyên, ví dụ:

| Resource | Owner duy nhất | Không được song song sở hữu |
|---|---|---|
| `checkout-red` dashboard | Operator | Terraform dashboard resource cùng UID |
| `payments-red` dashboard | Terraform | Operator GrafanaDashboard cùng UID |
| Datasource `prom-prod` | Terraform | Operator GrafanaDatasource cùng UID |
| SDK source `buildCheckoutRed()` | App Observability team | UI edits chưa đưa về Git |
| Folder `production-observability` | Platform Terraform | Operator GrafanaFolder cùng UID nếu chưa chuyển giao |

Nếu muốn chuyển ownership, phải thiết kế **handoff**: backup/export, xác định UID và folder, pause/remove controller cũ theo trình tự an toàn, import/adopt vào controller mới, kiểm tra không xóa tài nguyên thật ngoài ý muốn.

## 12. Thiết kế GitOps / CI-CD theo từng nhánh

Không coi “đã commit YAML/JSON” là đã triển khai dashboard. Mỗi nhánh cần **source → validation → deploy → verify → rollback**.

### 12.1. Terraform pipeline

```text
Pull Request HCL + JSON/SDK source
    → formatter / lint / typecheck
    → generate dashboard JSON
    → validate JSON and UID/datasource references
    → terraform init / validate / plan
    → review plan: create / update / delete
    → approval for protected environment
    → terraform apply
    → Grafana UI/API readback
    → smoke test queries/links/Viewer
```

Nguyên tắc:
- Generated JSON phải tồn tại trước plan.
- Protect state backend và saved plan artifacts.
- Plan/apply cùng artifact revision.
- Tách staging và production state/credentials/approval.
- Có kiểm soát hủy/xóa dashboards.

### 12.2. Operator + Argo CD/Flux pipeline

```text
Pull Request CR YAML + dashboard JSON/OCI
    → YAML/CRD schema checks
    → verify instanceSelector, namespace, folderRef, UIDs
    → review manifests / security
    → GitOps sync → Kubernetes CRs
    → Grafana Operator reconcile
    → inspect CR status/conditions and Grafana API
    → query/Viewer smoke tests
```

Nguyên tắc:
- **GitOps Synced** chỉ chứng tỏ manifests tới Kubernetes desired state; chưa đủ chứng minh Operator đã đồng bộ thành công với Grafana và query có dữ liệu.
- Nếu `instanceSelector` không match, CR có thể tồn tại nhưng dashboard không đến Grafana.
- Khi reconcile thất bại, xem CR conditions/operator logs và Grafana API status.
- Duy trì backup cho resource deletion và folder changes.
- Pin Operator image/chart/CRD version, kiểm tra nâng cấp trên staging.

### 12.3. SDK + deployer pipeline

```text
Pull Request SDK code / service config
    → unit tests + typecheck
    → generate JSON
    → JSON diff / schema validation
    → store artifact (versioned)
    → select deployer (Terraform / Operator / CLI)
    → deploy
    → readback and functional tests
```

Khi SDK thay đổi version, generated JSON diff có thể rất lớn dù UI trông gần giống. Cần review semantic diff (query, UID, thresholds, variables, links), không duyệt bằng kích thước file.

### 12.4. Chặn tự động những thay đổi nguy hiểm

Ví dụ quy tắc policy:
- Không tự động xóa dashboard production nếu file biến mất khỏi thư mục.
- Không cho đổi UID của dashboard critical mà thiếu phê duyệt.
- Không cho query production datasource bằng môi trường staging.
- Không cho domain URL/link trỏ tới nơi không được kiểm soát.
- Không ghi credentials vào generated JSON.
- Không deploy khi UI/API readback không đúng sau apply.
- Không để Terraform và Operator có cùng ownership labels/UID.

### 12.5. Verify khác compile và apply

| Bước | Kiểm tra được | Chưa kiểm tra được |
|---|---|---|
| SDK typecheck | API builder/types | PromQL có series thật không |
| JSON parse/schema | Cấu trúc artifact | Target Grafana có plugin/metric không |
| `terraform validate` | HCL provider resource schema | UI query latency và SLO đúng không |
| `terraform plan` | Proposed resource changes | Dữ liệu từ Loki/Tempo có đúng tenant không |
| `kubectl apply` | Kubernetes API nhận CR | Operator reconcile thành công không |
| CR condition ready/synced | Operator đã làm phần của nó | Ngữ nghĩa metrics có chính xác không |
| Grafana UI smoke test | Panels/render/links | Kịch bản incident dài hạn và drift |
| Explore/query test | Backend trả series/logs/traces | Dữ liệu có phù hợp business SLI không |

Bộ xác nhận tốt kết hợp **syntax/schema**, **deployment status** và **functional semantics**, không chỉ một dòng “pipeline green”.

## 13. Drift, cập nhật và rollback theo từng công cụ

### 13.1. Drift có thể phát sinh từ đâu?

Drift là khác biệt giữa **desired state** và **actual state**:
- Editor đổi title/threshold trong Grafana UI nhưng chưa cập nhật Git.
- CI deploy nhầm artifact revision.
- Operator và Terraform tranh nhau ghi cùng dashboard.
- Dashboard JSON trỏ datasource UID đã thay.
- Plugin/datasource mới đổi schema, generated artifact cũ không tương thích.
- Tài nguyên bị xóa ngoài luồng quản trị.
- GitOps manifest tồn tại nhưng controller không reconcile được do permissions.

Khi gặp drift, xác định **nguồn nào thực sự sở hữu** trước khi áp dụng lại.

### 13.2. Terraform rollback

Quy trình gợi ý:
1. Lưu nguồn HCL/JSON và kế hoạch trước khi deploy.
2. Xác định commit/phiên bản cấu hình hoạt động tốt trước đó.
3. Tạo PR revert được review.
4. Generate đúng dashboard JSON của revision cũ.
5. Chạy `terraform plan` để xem resource nào sẽ đổi/xóa.
6. Nếu plan có destroy không mong muốn, dừng để điều tra.
7. Phê duyệt rồi `apply`.
8. Xác minh Grafana UI, query results, Viewer và data links.

Không chỉ chạy `terraform state rm` hay sửa tay state để rollback. Terraform state là cơ chế ánh xạ tài nguyên, không phải hệ thống version control thay Git.

### 13.3. Grafana Operator rollback

1. Xác định CR/manifest revision gây vấn đề.
2. Revert Git commit hoặc cập nhật CR tới desired state đã duyệt.
3. Đợi GitOps đồng bộ CR và Operator reconcile.
4. Xem status/conditions và logs khi fail.
5. Đảm bảo selector vẫn match đúng Grafana instance.
6. Kiểm tra resource UID/folder không bị xóa/đổi ngoài ý muốn.
7. Kiểm tra dashboard query/render/permissions.
8. Ghi lại nguyên nhân để tránh lặp lại trong template.

Nếu một `GrafanaFolder` CR bị xóa, các tài nguyên được quản lý trong folder có thể bị tác động. Đọc tác động deletion trước khi revert hàng loạt manifests.

### 13.4. Foundation SDK rollback

SDK chỉ sinh artifact, vì vậy rollback thường là:
1. Checkout commit code/config tương ứng bản tốt.
2. Build bằng **dependency versions đã pin**.
3. So generated JSON với bản artifact tốt.
4. Chuyển JSON tới deployer đang sở hữu dashboard.
5. Triển khai/đồng bộ theo workflow của Terraform/Operator/API.
6. Readback dashboard và kiểm tra dữ liệu.

Nếu generator version không pin, build lại cùng commit có thể tạo schema JSON khác. Vì vậy lockfile và generated artifact provenance là một phần của reproducibility.

### 13.5. UI hotfix có quy trình hay không?

Trong incident, Editor có thể muốn sửa nhanh một query. Không nên phản đối mọi UI hotfix một cách máy móc, nhưng cần protocol:
- Ai có quyền và ai phê duyệt hotfix?
- Có cần clone dashboard sandbox trước không?
- Có ghi diff/query mới vào ticket không?
- Khi nào đưa patch trở về Git/source of truth?
- Làm sao ngăn controller ghi đè trước khi hotfix được chấp nhận?
- Sau rollback/deploy có kiểm tra tiếp không?

Với operator reconcile liên tục, một UI hotfix trên managed dashboard có thể biến mất trong vài phút. Cách an toàn hơn thường là chỉnh **mã nguồn hoặc bản clone để kiểm tra**, sau đó merge và deploy theo luồng đã định.

## 14. Ma trận lỗi thường gặp và cách điều tra

| Hiện tượng | Khả năng nguyên nhân | Cách xác minh đầu tiên |
|---|---|---|
| `terraform plan` báo destroy nhiều dashboards | File JSON bị xóa khỏi `fileset`/state ownership thay đổi | Xem planned changes và PR diff, không apply vội |
| Terraform 401/403 | Service account token không đủ quyền hoặc sai instance | Kiểm tra token scope, URL và roles |
| Terraform resource created nhưng Grafana panel No data | Query/datasource UID/labels sai | Explore và datasource mapping |
| Terraform cứ báo update sau apply | Drift, normalized JSON/provider behavior hoặc UI edits | So state, API readback và source JSON |
| `terraform apply` bị khóa state | Có job khác giữ lock hoặc backend gặp lỗi | Kiểm tra lock owner, không force unlock tùy tiện |
| Operator CR đã được apply nhưng dashboard không xuất hiện | `instanceSelector` không match Grafana labels | Xem CR status NoMatchingInstances/conditions |
| Operator báo reconcile error | Grafana API không kết nối/quyền hoặc JSON không hợp lệ | Xem Operator logs, events và CR conditions |
| Operator liên tục xóa UI edits | Reconciliation đúng với desired manifest | Cập nhật JSON/manifest source, không chỉ chỉnh UI |
| Operator tạo dashboard sai folder | `folderRef`/`folderUID` sai hoặc folder chưa sẵn | Kiểm tra GrafanaFolder CR và UID |
| Operator không chấp nhận dashboard V2 | Dùng CRD Classic cho model V2 | Kiểm tra `GrafanaManifest` và schema |
| K8s CRD không nhận field | Operator/CRD version khác tài liệu | Xem deployed CRD schema và pin docs |
| SDK TypeScript compile lỗi | Method/schema/package version không khớp | Check lockfile và API reference |
| SDK build ra JSON nhưng Grafana chưa có dashboard | Chưa có bước deploy/publish | Kiểm tra pipeline và deployer owner |
| SDK thay version làm JSON diff lớn | Generated model/fields thay đổi | Review semantic diff, chạy tests |
| Dashboard UID bị đổi sau mỗi build | Generator sinh UID không ổn định | Pin UID từ service config |
| Dashboard ghi đè bản khác | UID collision hoặc hai deployment owners | Inventory UIDs và ownership |
| Staging dashboard truy vấn production | Datasource mapping/tenant sai | Verify UID→URL/tenant và permission |
| Loki panel trống sau migration | `service_name`/LogQL/tenant khác | Run LogQL selector trong Explore |
| Tempo links lỗi 404 | Datasource UID hoặc trace retention khác | Kiểm tra trace ID, datasource config |
| Data link trỏ Grafana cũ | Hard-coded URL/UID trong JSON | Review links và variables |
| Alerts không được tạo dù dashboard có panels | Tool quản lý dashboard không đồng nghĩa provision alert rules | Kiểm tra alerting resources riêng |
| GitOps báo Synced nhưng UI chưa đổi | Operator reconcile pending/error | CR conditions và Grafana API readback |
| Viewer không thấy dashboard sau deploy | Folder/RBAC chưa được provision | Test user Viewer trên instance đích |
| Dashboard xuất hiện nhưng p95 sai | Histogram/labels/query semantics sai | Kiểm tra raw PromQL và bucket aggregation |

### 14.1. Chẩn đoán Terraform theo thứ tự

1. Kiểm tra CI identity, provider version và Grafana URL.
2. Kiểm tra state/backend/lock.
3. Xem `terraform plan` với đúng workspace/env.
4. So JSON artifact thực với source commit.
5. Kiểm tra UID, folder và datasource UID.
6. Nếu apply thành công nhưng panel lỗi, chuyển sang Explore và Query inspector.
7. Kiểm tra Viewer/permission, không cấp Admin để chữa triệu chứng.
8. Ghi rõ lỗi schema/IaC và lỗi dữ liệu/query là hai loại riêng.

### 14.2. Chẩn đoán Operator theo thứ tự

1. Xác nhận Operator và CRDs đã cài đúng version.
2. Xem `kubectl get grafanadashboards -n observability` (trong lab được cấp quyền).
3. Kiểm tra `instanceSelector` khớp `Grafana.metadata.labels`.
4. Kiểm tra `folderRef` và namespace.
5. Đọc CR status/conditions/events.
6. Xem controller logs khi reconcile error.
7. Kiểm tra Grafana API/dashboard UID và JSON model.
8. Mở Explore để xác minh metric/log/trace data.

Không chỉ `kubectl get` thấy resource mà kết luận dashboard đã sẵn sàng phục vụ người dùng.

### 14.3. Chẩn đoán SDK theo thứ tự

1. Đọc package version/lockfile.
2. Chạy typecheck/build được phép trong dự án SDK.
3. Kiểm tra artifact JSON có panels/targets/UID.
4. Validate JSON/schema và version compatibility.
5. Kiểm tra artifact đã được deployer nhận đúng revision.
6. So Grafana readback với artifact.
7. Chạy query tests/Viewer.
8. Khi plugin builder thiếu tính năng, xem khả năng dùng model raw/extension được hỗ trợ; không hack vào production JSON không review.

## 15. Ba tình huống chọn công cụ điển hình

### 15.1. Công ty có Grafana Cloud và Terraform chuẩn

**Bối cảnh giả lập:** Platform quản lý cloud resources, Grafana stacks, folders, datasources và alerting bằng Terraform. Các teams muốn dashboard cho 30 services.

Quyết định:
- **Terraform** làm deployer/owner cho Grafana resources.
- **Foundation SDK** có thể tạo dashboard RED variants để tránh trùng lặp JSON.
- Không cần Grafana Operator nếu không có hệ quản trị Kubernetes CRDs và không cần controller.
- Team thống nhất dashboard UID, datasource mapping, state separation, approval và Viewer smoke tests.

Điều cần kiểm chứng: Terraform provider coverage theo Grafana Cloud edition, service account token scopes, datasource permissions, metric conventions và zero/no-data semantics.

### 15.2. Nền tảng Kubernetes dùng Argo CD và Grafana Operator

**Bối cảnh giả lập:** Grafana chạy trong K8s, app teams đã triển khai mọi cấu hình qua GitOps manifests. Team sẵn sàng vận hành Operator cộng đồng.

Quyết định:
- **Grafana Operator** sở hữu `GrafanaDashboard`/`GrafanaFolder`/datasources mà CRDs hỗ trợ.
- **Foundation SDK** chỉ cần thiết nếu dashboard templates phức tạp hoặc nhiều service variants.
- Argo CD/Flux apply CR, Operator reconcile tới Grafana.
- Pin Operator version, kiểm tra selector, cross-namespace và secret policies.
- Với V2 dashboards, xem `GrafanaManifest` thay vì nhét V2 vào `GrafanaDashboard`.

Điều cần kiểm chứng: đồng bộ folder, datasource UID, reconcile status, nguồn logs/traces, RBAC và khi UI changes bị ghi đè.

### 15.3. Nhóm phát triển sản phẩm có hàng trăm dashboard templates

**Bối cảnh giả lập:** App teams cần 100 dashboard giống nhau về layout, chỉ khác service, SLO và datasource. Họ viết TypeScript và có CI build.

Quyết định:
- Chọn **Foundation SDK** để sinh JSON từ typed service config.
- Chọn **một deployer** đã có: Terraform nếu platform IaC, Operator nếu K8s GitOps, API/CLI nếu quy trình riêng.
- Unit test generator: UID duy nhất, tất cả panels có query refs, thresholds theo service contract.
- Tạo artifact versions để rollback deterministic.
- Không chạy script SDK tự push song song với Terraform/Operator.

Điều cần kiểm chứng: template không áp dụng nhầm error/latency semantics và không hard-code production datasource.

### 15.4. Một dashboard nhỏ được chỉnh thường xuyên bằng UI

**Bối cảnh giả lập:** Chỉ một dashboard nội bộ, ít người dùng, không có IaC pipeline.

Quyết định:
- Có thể chọn **Grafana UI + Git Sync/Export JSON/File provisioning** tùy môi trường và khả năng support.
- Không cần Terraform/Operator/SDK nếu chi phí triển khai và bảo trì vượt giá trị.
- Vẫn cần source/backup, quyền và review khi dashboard quan trọng.
- Khi quy mô tăng, tái đánh giá công cụ theo số tài nguyên, số team và yêu cầu audit.

### 15.5. Kết luận so sánh

Không có công cụ “mạnh nhất” trong mọi bối cảnh:
- **Terraform** tối ưu khi **Grafana resources là một phần của IaC đa nền tảng**.
- **Grafana Operator** tối ưu khi **Kubernetes CRD/GitOps là control plane được vận hành tốt**.
- **Foundation SDK** tối ưu khi **thử thách nằm ở độ phức tạp/tái sử dụng của việc sinh dashboard**.

Một lựa chọn thành công phải vừa triển khai đúng resource vừa tạo dữ liệu dễ hiểu cho người trực.

## 16. Bài thực hành: chọn và chứng minh đường triển khai

Mục tiêu lab **không phải** cài đặt cả ba công cụ lên production. Người học chọn một nhánh phù hợp, dựng dashboard sandbox, ghi bằng chứng và so sánh hai nhánh còn lại. Chỉ làm việc trong môi trường được cấp phép.

### 16.1. Điều kiện chung

Cần:
- Grafana sandbox/test có datasource Prometheus hoặc TestData; Loki/Tempo là tùy chọn cho correlation.
- Một dashboard `checkout-red` demo hoặc JSON mẫu hợp lệ.
- Git repository thử nghiệm nếu thực hiện as-code.
- Một trong các toolchains: Terraform, Kubernetes + Grafana Operator, hoặc Foundation SDK.
- Quyền API/CI/K8s phù hợp; **không mượn quyền Admin production**.
- Một tài khoản Viewer hoặc cơ chế thử quyền tương đương.

Nếu không có cluster/Operator, không tạo Kubernetes resources ở hệ thống không được phép. Nếu không có Terraform credentials hoặc package SDK, ghi phần tương ứng **NOT TESTED**.

### 16.2. Phần A — Khảo sát môi trường trước khi chọn

Điền bảng:

| Câu hỏi | Dữ liệu cần điền |
|---|---|
| Grafana đang chạy ở đâu? | Cloud / VM / Kubernetes / managed service |
| Đội quản lý tài nguyên qua gì? | Terraform / Argo CD / Flux / file / API |
| Ai là chủ sở hữu dashboard UID? | Team, repo, CI, controller |
| Có được vận hành CRDs/Operator không? | Có/không và phạm vi namespace |
| Có bao nhiêu dashboards/templates? | Số lượng, độ lặp |
| Có cần quản lý Cloud stacks/alerting/RBAC không? | Các resource types |
| Grafana version/schema? | Classic/V1/V2 và plugin requirements |
| Datasource identity? | Prometheus/Loki/Tempo UID + tenant |
| Security workflow? | Tokens, secrets, approval, Viewer test |

Từ bảng này chọn **một deployer chính** và quyết định có cần SDK làm generator hay không. Ghi lại ít nhất hai lý do chọn và hai lý do không chọn công cụ còn lại.

### 16.3. Phần B — Thiết kế dashboard mẫu

Tạo ba panels:
1. **RPS:** request rate theo service.
2. **HTTP 5xx ratio:** failed/total requests.
3. **p95 latency:** histogram percentile theo service.

Thêm:
- Dashboard UID ổn định, ví dụ `checkout-red-lab`.
- Variables `service` và `environment`.
- Folder sandbox riêng.
- Mô tả metric contract và units.
- Nếu có Loki/Tempo: link sang logs/traces cùng service/time range.

Nếu không có metric application thực, dùng TestData có ghi chú rõ dữ liệu giả và không kết luận SLO thật.

### 16.4. Nhánh Terraform

Chỉ trong sandbox được phép:
1. Chuẩn bị HCL resource cho folder và dashboard JSON.
2. Nhận Grafana token qua môi trường/secret manager.
3. Pin provider version và init.
4. Chạy `terraform fmt -check`, `validate` và `plan`.
5. Review plan, xác nhận không destroy resources ngoài lab.
6. Apply sau khi được phép.
7. Mở Grafana, kiểm tra UID/folder/variables/panels.
8. Thử bằng Viewer.
9. Chỉnh title trong file JSON, chạy plan để thấy update.
10. Thử drift giả lập trên bản lab và quan sát plan; không sửa dashboard production.
11. Ghi trình tự rollback và state backend protection.

**Bằng chứng:** HCL đã review, plan summary, Grafana readback, datasource query result, Viewer test và ghi chú state.

### 16.5. Nhánh Grafana Operator

Chỉ trong cluster lab:
1. Xác nhận Operator/CRDs version và namespace.
2. Xác nhận Grafana CR có labels cho `instanceSelector`.
3. Chuẩn bị `GrafanaFolder` và `GrafanaDashboard` Classic manifest.
4. Gắn `folderRef`, UID, resyncPeriod và JSON đúng schema.
5. Validate YAML/CRD, review quyền.
6. Apply CR qua GitOps hoặc Kubernetes API theo quy trình lab.
7. Xem status/conditions/NoMatchingInstances.
8. Xác nhận dashboard xuất hiện ở đúng Grafana instance.
9. Kiểm tra Prometheus query và Viewer.
10. Thử sửa UI trên bản lab để quan sát cơ chế reconcile.
11. Ghi cách rollback bằng Git revert/CR update.
12. Nếu dashboard V2, giải thích lựa chọn `GrafanaManifest`; không thử nhồi V2 vào Classic CRD.

**Bằng chứng:** Manifests, selector labels, CR conditions, Grafana UI readback và quyền.

### 16.6. Nhánh Foundation SDK

1. Chọn Go, TypeScript hoặc ngôn ngữ đã có trong team.
2. Pin package SDK version và dependencies.
3. Viết builder tạo ít nhất một Time series panel.
4. Sinh JSON và lưu artifact versioned.
5. Mở JSON: kiểm tra `uid`, `title`, `panels` và `targets`.
6. Kiểm tra không chứa credentials/secrets.
7. Test build với một cấu hình service khác để chứng minh tái sử dụng.
8. Dùng **một** deployer sandbox được phép để publish.
9. Kiểm tra query và Viewer.
10. Ghi rõ “SDK build” khác “Grafana deployed”.
11. Nếu SDK thiếu builder cho plugin đặc thù, nêu cách xử lý theo API/reference và review kỹ thuật.
12. Thử rollback từ commit/tag đã pin.

**Bằng chứng:** Source code, package lock, generated JSON, build log, deployer record và UI query verification.

### 16.7. Phần C — Kiểm thử tình huống biên

| Test | Kỳ vọng |
|---|---|
| Thay JSON nhưng không chạy Terraform apply | Grafana chưa chắc đổi |
| Terraform plan thấy resource deletion | Pipeline dừng chờ review |
| Operator selector không match | CR tồn tại nhưng không sync tới Grafana dự kiến |
| UI đổi dashboard do Operator quản lý | Reconcile có thể đưa về manifest |
| SDK build JSON rồi dừng | Grafana chưa nhận resource |
| Dashboard UID trùng | Có nguy cơ replace/ownership conflict |
| Deploy nhầm datasource UID | No data hoặc xem nhầm environment |
| Metric name ở đích không tồn tại | Deploy vẫn có thể thành công nhưng chart No data |
| Loki/Tempo links trỏ instance cũ | Drill-down không hoạt động |
| Viewer thiếu folder rights | Dashboard có thể 403 |
| Grafana V2 dùng GrafanaDashboard Classic | Model mismatch; cần resource API hỗ trợ |
| Terraform và Operator cùng sở hữu UID | Liên tục drift/overwrite |
| Token hết hạn | 401/403 ở bước deploy/reconcile |
| Xóa file dashboard khỏi IaC | Có thể đề xuất destroy; cần review |
| Pin SDK version bị bỏ | Build cùng source có nguy cơ khác artifact |
| CRD/version không hỗ trợ field | Validation/reconcile lỗi, phải pin đúng version |

### 16.8. Phiếu kết luận công cụ

Kết thúc lab, viết một quyết định có thể kiểm chứng:

> **Deploy owner:** Terraform (hoặc Operator), vì hệ thống đã có pipeline tương ứng và đội ngũ duy trì được quyền/trạng thái.  
> **Definition generator:** Foundation SDK (hoặc JSON được export có kiểm soát), vì dashboards có độ lặp phù hợp.  
> **Schema/version:** Classic hoặc V2 theo Grafana đích và resource/API hỗ trợ.  
> **Ownership:** Một dashboard UID có một deployer duy nhất.  
> **Bảo mật:** Token/Secrets được quản lý riêng, Viewer permissions đã kiểm tra.  
> **Validation:** Schema, plan/CR conditions, Grafana readback và Prometheus/Loki/Tempo queries đạt.  
> **Rollback:** Git revision tốt + deployer workflow.  
> **Chưa kiểm thử:** Liệt kê rõ NOT TESTED, không suy ra PASS.

## 17. Tiêu chí nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Phân biệt bốn lớp definition, generation, deployment và reconciliation |
| **AC-02** | Giải thích Terraform plan/apply/state đúng trách nhiệm |
| **AC-03** | Giải thích Kubernetes Operator/CRD/reconcile đúng trách nhiệm |
| **AC-04** | Giải thích Foundation SDK chủ yếu sinh dashboard JSON có types |
| **AC-05** | Biết SDK không tự deploy/reconcile dashboard |
| **AC-06** | Có bảng so sánh ba công cụ theo hạ tầng và kỹ năng team |
| **AC-07** | Chọn Terraform cho workflow IaC không cần Operator |
| **AC-08** | Chọn Grafana Operator khi có K8s CRD/GitOps và owner vận hành |
| **AC-09** | Chọn SDK khi dashboard template phức tạp/cần reuse |
| **AC-10** | Thiết lập nguyên tắc single writer/owner cho từng resource |
| **AC-11** | Terraform ví dụ quản lý folder và dashboard JSON đúng khái niệm |
| **AC-12** | Generated JSON được tạo trước Terraform plan |
| **AC-13** | Terraform state, secret backend và token được bảo vệ |
| **AC-14** | `GrafanaDashboard.instanceSelector` match Grafana instance labels |
| **AC-15** | `folderRef` được hiểu là reference tới GrafanaFolder CR |
| **AC-16** | Operator reconcile và tác động lên UI edits được giải thích |
| **AC-17** | Operator community support/CRD version caveats được nêu |
| **AC-18** | Biết GrafanaDashboard Classic khác V2/GrafanaManifest |
| **AC-19** | Foundation SDK có ví dụ builder và artifact build |
| **AC-20** | Chỉ rõ cách SDK kết hợp Terraform hoặc Operator |
| **AC-21** | UID ổn định và không có collision ngoài dự kiến |
| **AC-22** | Datasource UID/tenant/variables được map đúng giữa environments |
| **AC-23** | Prometheus/Loki/Tempo queries được smoke test ở Grafana đích |
| **AC-24** | RBAC, folder và Viewer permissions được kiểm tra |
| **AC-25** | Có pipeline validate, review, deploy, readback và rollback |
| **AC-26** | Giải thích drift khác với query No data |
| **AC-27** | Không chạy Terraform và Operator đồng thời quản lý cùng UID |
| **AC-28** | Lab ghi bằng chứng và đánh dấu NOT TESTED đúng chỗ |

## 18. Checklist trước khi đưa dashboards-as-code vào production

### 18.1. Lựa chọn kiến trúc

- [ ] Team đã phân biệt generator, deployer và reconciler.
- [ ] Có lý do rõ ràng để chọn Terraform, Grafana Operator hoặc pipeline khác.
- [ ] Foundation SDK chỉ được chọn thêm khi lợi ích reuse/typing có ý nghĩa.
- [ ] Grafana version, provider/Operator/SDK versions đã được xác minh.
- [ ] Dashboard model Classic/V1 hoặc V2 được chọn theo deployer hỗ trợ.
- [ ] Mỗi dashboard UID có **một deployer owner** rõ ràng.
- [ ] Không để Terraform và Operator cùng quản lý một Grafana resource.
- [ ] Có bảng mapping resources, folder và ownership theo team.

### 18.2. Build và source of truth

- [ ] Source code/JSON/manifests nằm trong Git repository phù hợp.
- [ ] SDK dependency và Terraform provider/Operator version được pin.
- [ ] Generated JSON có provenance theo commit/version.
- [ ] Dashboard UID ổn định, không sinh ngẫu nhiên theo build.
- [ ] JSON/schema/CRD được validate với phiên bản đích.
- [ ] Queries và variables được review về nghĩa vận hành.
- [ ] Không đưa secrets, tokens, PII hoặc customer IDs vào JSON/CR.
- [ ] Code review có approval của dashboard owner và platform owner.

### 18.3. Triển khai và bảo mật

- [ ] Terraform state backend có encryption, access control và locking.
- [ ] Hoặc Kubernetes CRDs/Operator có namespace/RBAC/Secrets phù hợp.
- [ ] CI/API credentials theo least privilege và có rotation plan.
- [ ] Không có `terraform apply` hoặc `kubectl apply` tự phát vào production không review.
- [ ] Plan/diff được review trước khi deploy.
- [ ] Dashboard UID/folder/datasource type/tenant maps được xác minh.
- [ ] Không có destructive changes ngoài dự kiến.
- [ ] Operator `instanceSelector` match đúng Grafana instance.
- [ ] Có owner giám sát reconcile failures và alerting tương ứng.

### 18.4. Hậu kiểm và vận hành

- [ ] Grafana UI/API readback xác nhận dashboard được tạo/cập nhật.
- [ ] Prometheus queries trả metric đúng service/environment.
- [ ] Loki labels và Tempo resource attributes được map đúng.
- [ ] Data links, annotations và transformations hoạt động ở đích.
- [ ] No data và zero được diễn giải đúng; không che missing telemetry.
- [ ] Viewer mở được dashboard trong đúng folder.
- [ ] SLO/error thresholds được kiểm tra với service owner.
- [ ] Có rollback bằng Git/redeploy đã mô tả và được tập dượt.
- [ ] Có cách điều tra drift và controller ownership conflicts.
- [ ] Những bước chưa kiểm thử được ghi **NOT TESTED**, không gán PASS.

## 19. Câu hỏi tự kiểm tra

1. Vì sao Foundation SDK, Terraform và Grafana Operator không hoàn toàn thay thế nhau?
2. Bốn tầng trong dashboard-as-code là gì?
3. Ai tạo JSON, ai gửi JSON tới Grafana, ai duy trì trạng thái?
4. Terraform `state` dùng để làm gì?
5. `terraform plan` khác `terraform apply` như thế nào?
6. Terraform có liên tục reconcile như Kubernetes Operator không?
7. Vì sao cần bảo vệ remote Terraform state?
8. Tại sao `sensitive = true` không đủ để bảo vệ mọi secrets trong state?
9. Terraform phù hợp với một tổ chức đã có Cloud IaC ở những điểm nào?
10. `grafana_dashboard.config_json` mong đợi dữ liệu thuộc loại nào?
11. Vì sao file JSON do SDK tạo phải tồn tại trước Terraform plan?
12. Nếu xóa file khỏi `fileset`, Terraform có thể đề xuất điều gì?
13. `GrafanaDashboard` là loại tài nguyên nào trong Kubernetes?
14. `instanceSelector` chọn Grafana instance hay chọn dashboard service variable?
15. Lỗi nào xảy ra nếu `instanceSelector` không match?
16. `folderRef` khác folder display title như thế nào?
17. Reconciliation của Grafana Operator có thể tác động thế nào tới UI edits?
18. `resyncPeriod: 0m` có bảo đảm không còn sync CR khi restart/change không?
19. Vì sao cần giám sát CR status/conditions thay vì chỉ nhìn GitOps Synced?
20. Grafana Operator có được Grafana Labs hỗ trợ thương mại không?
21. Vì sao CRD `GrafanaDashboard` Classic không nên nhận trực tiếp model V2?
22. `GrafanaManifest` được dùng cho dashboard V2 trong trường hợp nào?
23. Foundation SDK cung cấp lợi ích gì cho dashboard builder?
24. Strong typing có bảo đảm PromQL tính đúng RPS/error ratio/p95 không?
25. Hãy nêu hai pipeline kết hợp Foundation SDK với deployer khác.
26. Vì sao không nên để SDK script tự push song song với Terraform?
27. Dashboard UID quan trọng thế nào đối với links và updates?
28. Điều gì có thể xảy ra nếu nhiều JSON sinh cùng UID?
29. Datasource UID và backend tenant có giống nhau không?
30. Vì sao panel có thể No data dù Terraform/Operator deploy thành công?
31. Khi chuyển từ staging sang production, cần map những thông tin nào?
32. Prometheus label `service` có mặc định giống Loki `service_name` không?
33. Vì sao trace sampling có thể khiến dashboard links sang Tempo thiếu kết quả?
34. Khi Grafana Operator và Terraform cùng quản lý dashboard UID, drift biểu hiện thế nào?
35. Thế nào là một quy trình chuyển ownership an toàn giữa hai controllers?
36. Khi revert SDK source, tại sao cần pin dependency versions?
37. Terraform rollback khác Operator rollback ở thao tác nào?
38. Vì sao UI/API readback phải đi sau `apply`/reconcile?
39. Một Viewer có thể thấy lỗi gì dù dashboard resource đã được tạo thành công?
40. Khi nào chọn một giải pháp đơn giản như JSON import/Git Sync thay vì thêm Terraform/Operator/SDK?
41. Vì sao không nên tự động cho apply một plan có nhiều resource destroy?
42. Hãy chọn công cụ cho Grafana Cloud/IaC team và giải thích.
43. Hãy chọn công cụ cho K8s GitOps team và giải thích.
44. Hãy chọn cách sinh dashboard cho 100 services có layout chung.
45. Nêu năm bằng chứng chứng minh dashboard-as-code đã triển khai **đúng chức năng**, không chỉ “file hợp lệ”.

## 20. Ghi nhớ

**Terraform** phù hợp khi Grafana resources được quản lý cùng hạ tầng và Cloud/IaC qua HCL, `plan/apply/state`. **Grafana Operator** phù hợp khi Kubernetes CRDs/GitOps là control plane và team chấp nhận vận hành controller/reconciliation cộng đồng. **Foundation SDK** phù hợp khi dashboard definitions cần typed builders, tái sử dụng và generator có kiểm thử. SDK **không tự thay thế một công cụ deploy/reconcile**.

Có thể kết hợp **SDK → JSON → Terraform** hoặc **SDK → JSON → Operator**; nhưng phải quy định **một owner triển khai cho từng Grafana resource**. Chọn chính xác dashboard schema Classic/V1 hoặc V2 theo toolchain. Đặc biệt, CRD `GrafanaDashboard` của Operator hiện dùng Classic/V1, còn V2 có lối `GrafanaManifest` khi phiên bản hỗ trợ.

Một pipeline tốt gồm source of truth, pin versions, secrets được bảo vệ, validation, review, deploy, Grafana readback, datasource query tests, Viewer permissions và rollback. **Deploy được dashboard không đồng nghĩa query có dữ liệu chính xác**; Prometheus/Loki/Tempo metric contract, datasource UID/tenant và service variables phải được xác minh riêng.

## Tài liệu tham khảo

Các liên kết dưới đây là nguồn chính thức cho kiến trúc và ví dụ. Tên UI/API, phiên bản CRD hoặc package có thể thay đổi; khi thực hành cần mở tài liệu tương ứng với phiên bản đã triển khai.

1. [Grafana Docs — As code overview and Choose a tool](https://grafana.com/docs/grafana/latest/as-code/): so sánh Terraform, Grafana Operator, Foundation SDK, Git Sync, CLI và nguyên tắc một owner.
2. [Grafana Docs — Provision Grafana with Terraform](https://grafana.com/docs/grafana/latest/as-code/terraform/): phạm vi provider, Terraform workflow và quyền.
3. [Grafana Learning Path — Add the dashboard resource](https://grafana.com/docs/learning-paths/deploy-dashboard-terraform/add-dashboard-resource/): `grafana_folder`, `grafana_dashboard`, JSON và Terraform plan/apply.
4. [Grafana Docs — Manage self-managed Grafana with Terraform](https://grafana.com/docs/grafana-cloud/learn-and-build/as-code/terraform/terraform-self-managed/): provider setup, folders/dashboards và xác minh.
5. [Grafana Docs — Grafana Operator](https://grafana.com/docs/grafana/latest/as-code/grafana-operator/): phạm vi, tính chất dự án cộng đồng và các nguồn tài liệu.
6. [Grafana Operator — Quick Start](https://grafana.github.io/grafana-operator/docs/quick-start/): instances, datasources, dashboards và instance selectors.
7. [Grafana Operator — Dashboards](https://grafana.github.io/grafana-operator/docs/examples/dashboard/): `GrafanaDashboard`, JSON, ConfigMap, OCI, URL và V1 schema.
8. [Grafana Operator — Common options](https://grafana.github.io/grafana-operator/docs/examples/common_options/): `resyncPeriod`, `instanceSelector` và reconciliation.
9. [Grafana Operator — Dashboards V2](https://grafana.github.io/grafana-operator/docs/examples/manifests/dashboards-v2/): cách dùng `GrafanaManifest` khi triển khai resource V2.
10. [Grafana Operator — API Reference](https://grafana.github.io/grafana-operator/docs/api/): CRD fields, folderRef, datasource mapping và status/conditions.
11. [Grafana Docs — Foundation SDK](https://grafana.com/docs/grafana/latest/as-code/foundation-sdk/): builder patterns, languages, cài đặt và sinh dashboard JSON.
12. [Grafana Foundation SDK — API reference](https://grafana.github.io/grafana-foundation-sdk/): examples bằng Go/TypeScript/Python/Java/PHP và builder APIs.
13. [Grafana Docs — Automate dashboards with Foundation SDK](https://grafana.com/docs/grafana/latest/as-code/foundation-sdk/dashboard-automation/): build JSON và triển khai qua CI/CD.
14. [Grafana Docs — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/): cấu hình qua files, source of truth và UI update caveats.
15. [Grafana Docs — Dashboard JSON model](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/): so sánh Classic/V1/V2 resource model.
