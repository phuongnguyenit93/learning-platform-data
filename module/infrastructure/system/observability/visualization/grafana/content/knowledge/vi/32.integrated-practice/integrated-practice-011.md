# Đóng gói dashboard bằng mã và triển khai sang môi trường khác

Một dashboard hoạt động tốt trong Grafana DEV chưa chắc có thể đưa nguyên trạng sang STAGE hoặc PROD. Dashboard có thể tham chiếu datasource UID chỉ tồn tại ở DEV, folder đích chưa được tạo, plugin visualization chưa cài, Library panel chưa được triển khai hoặc query đang lọc label chỉ có trong dữ liệu mẫu. Nếu chỉ export JSON rồi import mà không kiểm tra dependency, dashboard có thể mở được nhưng panels báo lỗi hoặc hiển thị dữ liệu sai môi trường.

Bài thực hành thuộc chương **Thực hành tổng hợp** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích**; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Bài này hướng dẫn đóng gói dashboard thành artifact có thể review và quản lý bằng Git, chuẩn bị datasource/folder/plugin dependencies, triển khai có kiểm soát qua nhiều môi trường và xác minh sau mỗi lần promotion.

> **Kết quả cuối:** Có một dashboard artifact được quản lý trong repository, có UID ổn định, tham chiếu datasource đúng, không chứa secrets, có cấu hình provisioning phù hợp và được triển khai lần lượt vào DEV → STAGE → PROD. Sau deploy, người học xác minh panel, variables, quyền và liên kết metrics/logs/traces; biết rollback về phiên bản trước nếu kiểm thử thất bại.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dashboard UI đang chỉnh sửa với dashboard artifact được lưu trong Git.
2. Export dashboard theo định dạng phù hợp với Grafana version và dashboard model.
3. Phân biệt numeric dashboard ID, dashboard UID, panel ID, query RefId, datasource UID và folder UID.
4. Nhận diện datasource references trong panels, targets, variables, annotations và links.
5. Hiểu vai trò của import inputs như __inputs và phân biệt chúng với runtime dashboard variables.
6. Tách dashboard configuration khỏi datasource configuration và secrets.
7. Provision Prometheus, Loki và Tempo datasources bằng UID ổn định.
8. Cấu hình dashboard file provider hoặc triển khai qua Grafana HTTP API phù hợp.
9. Quản lý folder, Library panels, plugins và alerting dependencies.
10. Tổ chức cấu hình riêng cho DEV, STAGE và PROD mà vẫn giữ dashboard logic nhất quán.
11. Dùng Git để review thay đổi, tag release và rollback.
12. Thiết kế CI validation, deployment order và smoke tests.
13. Phát hiện drift khi dashboard bị sửa trực tiếp trong UI.
14. Xử lý lỗi UID mismatch, plugin missing, folder permission, secret leakage và provisioning overwrite.
15. Hoàn thành một lab promotion từ DEV sang STAGE bằng artifact có thể tái lập.

## 2. Bức tranh tổng thể: dashboard as code

Dashboard as code xem dashboard như một tài nguyên cấu hình có thể export thành JSON hoặc resource format phù hợp, đưa vào Git để review lịch sử, kiểm tra cấu trúc trước khi deploy, tham chiếu datasource/folder bằng định danh rõ ràng, triển khai bằng file provisioning hoặc API, kiểm thử sau deploy và rollback bằng phiên bản artifact trước đó.

~~~mermaid
flowchart TD
    A["Grafana DEV<br/>Author dashboard"] --> B["Export dashboard artifact"]
    B --> C["Review JSON + dependencies"]
    C --> D["Git commit / pull request"]
    D --> E["CI validation"]
    E --> F["Provision datasources / folders / plugins"]
    F --> G["Deploy dashboard to STAGE"]
    G --> H["Smoke tests: query / panels / permissions"]
    H --> I{"All checks pass?"}
    I -->|No| R["Rollback previous artifact"]
    I -->|Yes| J["Approval / release"]
    J --> K["Deploy dashboard to PROD"]
    K --> L["Production verification"]
~~~

### 2.1. Artifact không phải dữ liệu telemetry

Dashboard JSON lưu cấu hình như title, UID, panels, layout, queries, datasource references, variables, annotations, links, time settings, field options, thresholds và visualization settings.

JSON **không đóng gói toàn bộ samples metrics, log lines hoặc trace spans**. Dữ liệu vẫn nằm trong Prometheus/Loki/Tempo hoặc backend tương thích.

### 2.2. Các dependency được quản lý riêng

| Thành phần | Nơi quản lý thường gặp |
|---|---|
| Dashboard | Dashboard JSON / dashboard resource |
| Datasource | Datasource provisioning / API |
| Secret | Secret manager / environment / secure store |
| Folder | Grafana folder resource / provider config |
| Library panel | Library panel resource |
| Plugin | Grafana image/package/plugin management |
| Alert rules | Alerting provisioning/API |
| Contact points/policies | Alerting provisioning/API |
| Backend telemetry | Prometheus/Loki/Tempo deployment và retention |

Không giả định một dashboard JSON chứa mọi dependency.

## 3. Quy ước lab và môi trường

Bài lab dùng ba môi trường minh họa:

| Môi trường | Mục đích | Grafana URL minh họa | Datasource UID |
|---|---|---|---|
| DEV | Tạo và thử dashboard | https://grafana-dev.example.invalid | prometheus-main, loki-main, tempo-main |
| STAGE | Kiểm thử gần production | https://grafana-stage.example.invalid | Giữ cùng UID nếu tổ chức chuẩn hóa |
| PROD | Phục vụ vận hành | https://grafana.example.invalid | Giữ cùng UID nếu tổ chức chuẩn hóa |

Các domain example.invalid chỉ là placeholder; thay bằng endpoint được cấp. Không truy cập hay ghi dữ liệu thật trong ví dụ này.

### 3.1. Vì sao nên giữ datasource UID giống nhau?

Nếu dashboard DEV tham chiếu datasource UID prometheus-main, giữ UID đó ở STAGE/PROD giúp cùng một artifact hoạt động ở mọi môi trường, trong khi URL và credential của datasource thay đổi theo môi trường.

### 3.2. Khi nào UID khác nhau?

Một số tổ chức có UID khác giữa các Grafana instances. Khi đó cần một bước build/release tạo artifact theo mapping đã kiểm soát hoặc dùng import workflow có mapping. Không dựa vào tên datasource để đoán UID trong lúc deploy.

### 3.3. Tách cấu hình và dữ liệu nhạy cảm

- URL backend có thể khác theo môi trường.
- Token/password/certificate không được commit trong Git.
- Dashboard không chứa datasource secret.
- CI dùng token deployment riêng, quyền tối thiểu và secret store.
- Không copy production credentials về DEV để “làm cho dashboard chạy”.

## 4. Phân biệt các định danh trước khi export

| Định danh | Phạm vi | Ý nghĩa |
|---|---|---|
| **Dashboard numeric ID** | Một Grafana instance | ID nội bộ do server quản lý; có thể khác giữa môi trường |
| **Dashboard UID** | Dashboard | Định danh ổn định dùng trong URL/API; nên giữ khi promotion |
| **Panel ID** | Một dashboard | Định danh panel trong dashboard |
| **Query RefId** | Targets trong panel | Tên tham chiếu query như A, B, C |
| **Datasource UID** | Datasource trong instance | Dashboard dùng UID để tham chiếu nguồn dữ liệu |
| **Folder UID** | Folder | Định danh folder; khác dashboard UID |
| **Library panel UID** | Library panel | Tham chiếu tài nguyên Library panel riêng |

### 4.1. Numeric ID không phải dashboard UID

Một dashboard có thể có numeric ID 42 ở DEV và numeric ID khác ở STAGE. UID như checkout-service nên giữ nguyên để dashboard cùng một tài nguyên xuyên môi trường.

### 4.2. Panel ID không phải RefId

Panel ID xác định panel. RefId xác định một query target trong panel đó. Mixed panel có thể có nhiều RefIds và nhiều datasource references.

### 4.3. Datasource UID không phải datasource name

Tên hiển thị có thể đổi hoặc trùng; UID là tham chiếu được lưu trong dashboard. Khi deploy, cần xác minh cả datasource type và UID.

## 5. Bước 1 — Chuẩn hóa dashboard trong DEV

Trước khi export, mở dashboard DEV và rà soát:

1. Title mô tả mục đích rõ ràng.
2. UID ổn định theo quy ước tổ chức.
3. Folder chứa dashboard đúng.
4. Panels có title và description.
5. Query không chứa endpoint/token hard-code.
6. Datasource references trỏ tới UID đã thống nhất.
7. Variables có default hợp lý.
8. Time range/refresh phù hợp mục đích.
9. Links không trỏ nhầm DEV endpoint khi đưa sang môi trường khác.
10. Thresholds và units có ý nghĩa.
11. Library panels đã xác định dependency.
12. Alert rules liên quan đã được liệt kê riêng.

### 5.1. Loại dữ liệu thử nghiệm

Nếu dashboard đang dùng TestData DB hoặc metric giả, ghi rõ đây là lab. Không export dashboard mẫu rồi đặt tên như dashboard production-ready mà không thay query/description.

### 5.2. Dùng biến cho environment khi phù hợp

Dashboard variable như $environment có thể lọc label môi trường trong telemetry:

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$environment"
  }[$__rate_interval])
)
~~~

Đây là runtime query variable. Nó **không tự đổi datasource URL, datasource UID hay secret**.

### 5.3. Kiểm tra panel-level và target-level datasource

Dashboard có thể đặt datasource ở panel hoặc ở từng target. Với Mixed datasource, từng RefId có thể tham chiếu nguồn khác nhau. Kiểm tra tất cả targets thay vì chỉ nhìn datasource selector trên panel.

## 6. Bước 2 — Export dashboard artifact

Grafana có thể cung cấp các lựa chọn export khác nhau tùy phiên bản và dashboard model. Thường gặp Export dashboard JSON, Download JSON/file, Export for sharing externally hoặc Export as code/resource representation ở phiên bản hỗ trợ.

### 6.1. Thao tác UI

1. Mở dashboard DEV cần đóng gói.
2. Xác nhận bạn có quyền xem/export.
3. Mở menu **Share** hoặc **Dashboard settings** tùy phiên bản.
4. Chọn **Export**.
5. Chọn định dạng phù hợp mục tiêu: artifact để quản lý bằng mã hoặc file chia sẻ/import.
6. Nếu có lựa chọn export cho sharing externally, đọc kỹ ý nghĩa inputs và datasource mapping.
7. Tải file xuống.
8. Đặt tên theo UID hoặc mục đích, ví dụ checkout-service.json.
9. Mở file và kiểm tra title/UID/panels trước khi commit.

Không phải mọi lựa chọn export đều tạo cùng JSON. Hãy lưu đúng model được hỗ trợ bởi Grafana instance đích.

### 6.2. Export for sharing và artifact provisioning

Một file export cho import wizard có thể chứa metadata giúp UI hỏi người dùng chọn datasource. Artifact provisioning cần datasource references có thể resolve tự động trong môi trường đích. **Import mapping và runtime provisioning là hai luồng khác nhau.**

### 6.3. Giữ nguồn gốc artifact

Ghi lại Grafana version đã export, dashboard UID/title, thời điểm export, datasource UIDs/type, plugin dependencies, người chịu trách nhiệm và commit/release liên quan.

## 7. Bước 3 — Đọc và chuẩn hóa dashboard JSON

Classic dashboard JSON thường có các trường như uid, title, schemaVersion, version, panels, time, timepicker và datasource references. Các dashboard resource model mới có thể dùng cấu trúc khác.

### 7.1. Fragment minh họa

Ví dụ sau chỉ minh họa một phần của Classic dashboard model:

~~~json
{
  "id": null,
  "uid": "checkout-service",
  "title": "Checkout Service",
  "schemaVersion": 39,
  "version": 1,
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "Request rate",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-main"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum by (service) (rate(http_requests_total{service=\"checkout\"}[5m]))"
        }
      ]
    }
  ]
}
~~~

### 7.2. Ý nghĩa trường thường gặp

- **id:** numeric ID của dashboard; trong artifact import/provisioning có thể để null hoặc loại theo workflow.
- **uid:** dashboard identity nên giữ ổn định.
- **title:** tên hiển thị.
- **schemaVersion:** phiên bản schema dashboard; không phải Grafana release version.
- **version:** version của dashboard trong Grafana; server có thể quản lý khi update.
- **panels:** cấu hình panel và query.
- **datasource:** datasource reference; có thể xuất hiện ở panel và target.
- **refId:** ID query target trong panel.

### 7.3. Không tự nâng schemaVersion

Không thay schemaVersion bằng số Grafana version hoặc tăng tùy ý. Grafana thực hiện migration theo model/version; chỉ sửa khi workflow và tài liệu phiên bản yêu cầu.

### 7.4. Không xóa trường chỉ vì không hiểu

Trước khi loại id, version, iteration, links hoặc metadata, xác định artifact format và import/provisioning path. Xóa nhầm field có thể làm mất cấu hình hoặc gây migration issue.

## 8. Bước 4 — Kiểm tra datasource references

Datasource references là một trong các nguyên nhân triển khai lỗi phổ biến nhất.

### 8.1. Tìm mọi nơi có thể tham chiếu datasource

Kiểm tra panel-level datasource, target-level datasource, Mixed panel targets, query variables, annotation queries, dashboard-level datasource settings nếu model có, Library panel dependencies và links/derived fields cấu hình trong datasource.

### 8.2. Bảng mapping

| Reference trong DEV | Reference mong muốn ở STAGE/PROD | Kiểm tra |
|---|---|---|
| Prometheus UID prometheus-main | Cùng UID | Type và URL đúng môi trường |
| Loki UID loki-main | Cùng UID | Tenant/endpoint đúng |
| Tempo UID tempo-main | Cùng UID | Trace endpoint và auth đúng |
| TestData UID | Không dùng production | Thay bằng datasource thật nếu dashboard cần telemetry thật |

### 8.3. Datasource name không thay thế UID

Hai môi trường có thể cùng tên “Prometheus” nhưng UID khác. Dashboard tham chiếu UID cũ sẽ không tự động resolve chỉ vì tên giống nhau.

### 8.4. Tạo mapping rõ ràng khi UID khác

Nếu tổ chức không thể giữ UID ổn định, tạo file mapping theo môi trường và build artifact bằng bước có review. Ví dụ:

~~~yaml
environments:
  dev:
    prometheus_uid: prom-dev
    loki_uid: loki-dev
    tempo_uid: tempo-dev
  stage:
    prometheus_uid: prom-stage
    loki_uid: loki-stage
    tempo_uid: tempo-stage
  prod:
    prometheus_uid: prom-prod
    loki_uid: loki-prod
    tempo_uid: tempo-prod
~~~

Đây là mapping cấu hình minh họa, không phải Grafana provisioning schema nguyên bản. CI/CD phải chuyển mapping thành dashboard references đúng model trước deploy.

## 9. Bước 5 — Phân biệt __inputs và dashboard variables

### 9.1. Import inputs

Một export dành cho import wizard có thể chứa __inputs để Grafana hỏi người nhập chọn datasource/giá trị tương ứng. Ví dụ khái niệm:

~~~json
{
  "__inputs": [
    {
      "name": "DS_PROMETHEUS",
      "type": "datasource",
      "pluginId": "prometheus",
      "label": "Prometheus"
    }
  ]
}
~~~

Metadata này phục vụ luồng import UI cụ thể. Không mặc định nó là datasource variable có thể thay đổi ở runtime sau khi dashboard được provision.

### 9.2. Dashboard variables

Dashboard variable như service, environment hoặc cluster được người xem chọn trong dashboard. Chúng thay đổi query parameters/filter values theo cấu hình variable.

### 9.3. So sánh

| Đặc điểm | __inputs | Dashboard variable |
|---|---|---|
| Mục đích | Mapping khi import/share | Lọc/điều khiển query lúc xem |
| Thời điểm | Import workflow | Runtime/dashboard interaction |
| Có thay datasource UID khi provision không? | Không tự động | Không tự động |
| Có thay thế secret manager không? | Không | Không |
| Ví dụ | Chọn datasource khi import | Chọn service=checkout |

### 9.4. Khi dùng file provisioning

Nếu dùng dashboard file provider, đừng dựa vào việc import wizard sẽ hiện câu hỏi mapping __inputs. Datasource reference phải resolve được trong instance. Chuẩn hóa UID hoặc generate artifact đúng mapping trước khi deploy.

## 10. Bước 6 — Tách datasource provisioning khỏi dashboard

Datasource là dependency riêng và cần sẵn sàng trước dashboard.

### 10.1. Datasource provisioning ví dụ

File minh họa provisioning/datasources/metrics.yaml:

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus
    uid: prometheus-main
    type: prometheus
    access: proxy
    url: $PROMETHEUS_URL
    isDefault: true
    editable: false
    jsonData:
      timeInterval: 15s
~~~

### 10.2. Ý nghĩa

- apiVersion: version của datasource provisioning file.
- name: tên hiển thị.
- uid: định danh được dashboard tham chiếu.
- type: plugin datasource.
- access: cách Grafana truy cập nguồn, ví dụ proxy.
- url: endpoint theo môi trường.
- isDefault: có là datasource mặc định không.
- editable: có cho phép sửa qua UI không.
- jsonData: các cài đặt không bí mật.

Cấu hình cụ thể phụ thuộc plugin và Grafana version. Không copy nguyên ví dụ nếu datasource thực tế có auth, TLS hoặc custom headers riêng.

### 10.3. Loki và Tempo

Có thể provision thêm:

~~~yaml
apiVersion: 1
datasources:
  - name: Loki
    uid: loki-main
    type: loki
    access: proxy
    url: $LOKI_URL
    editable: false
  - name: Tempo
    uid: tempo-main
    type: tempo
    access: proxy
    url: $TEMPO_URL
    editable: false
~~~

Mỗi plugin có jsonData/auth options riêng. Kiểm tra plugin docs và datasource health trước khi dashboard deploy.

### 10.4. Secrets

Credential cần lưu trong secret manager hoặc cơ chế secret/environment được tổ chức phê duyệt. Ví dụ khái niệm:

~~~yaml
secureJsonData:
  httpHeaderValue1: $PROMETHEUS_BEARER_TOKEN
~~~

Chỉ dùng nếu datasource plugin cấu hình custom header tương ứng trong jsonData, và xác minh cú pháp environment substitution theo Grafana version. Không commit giá trị token thật vào Git.

### 10.5. Secure fields không đọc lại như plaintext

Grafana thường không trả lại giá trị secret đã lưu trong datasource API response; metadata có thể cho biết secure field đang được thiết lập. Vì vậy cần quản lý secret lifecycle ngoài dashboard artifact.

## 11. Bước 7 — Cấu hình folder và quyền

Dashboard có thể được provision thành công nhưng nằm sai folder hoặc người xem không có quyền.

### 11.1. Folder dependency

- Tạo folder trước khi deploy nếu workflow yêu cầu.
- Dùng folder UID ổn định khi API hỗ trợ.
- Với file provider, folder có thể được chọn bằng provider config hoặc cấu trúc thư mục theo cấu hình.
- Xác minh organization/namespace đúng.

### 11.2. Dashboard provider ví dụ

File minh họa provisioning/dashboards/provider.yaml:

~~~yaml
apiVersion: 1
providers:
  - name: platform-dashboards
    orgId: 1
    folder: Services
    type: file
    disableDeletion: false
    editable: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards/platform
~~~

Đây là cấu hình minh họa cho file provisioning. Đường dẫn phải tồn tại và được Grafana process đọc được. Tên folder/organization cần khớp instance đích.

### 11.3. Quyền Viewer

Kiểm tra folder permissions, dashboard permissions, datasource permissions theo edition/config, backend tenant/query permissions và data links/Explore permissions. Một admin mở dashboard được không chứng minh Viewer mở được toàn bộ panels.

## 12. Bước 8 — Kiểm tra plugin và Library panel dependencies

### 12.1. Visualization plugin

Dashboard có thể phụ thuộc plugin panel ngoài built-in. Ghi lại plugin ID, version yêu cầu/đã kiểm thử, datasource plugin dependencies, compatibility với Grafana version đích và migration của plugin options.

### 12.2. Library panels

Library panel là tài nguyên độc lập. Dashboard JSON có thể chỉ tham chiếu Library panel UID. Khi triển khai:
1. Tạo/provision Library panel trước.
2. Giữ UID đúng.
3. Deploy dashboard tham chiếu nó.
4. Xác minh panel được resolve.

### 12.3. Các dependency khác

Alert rules, contact points, notification policies, recording rules và backend dashboards có thể cần deploy riêng. Ghi chúng trong release manifest thay vì giả định dashboard JSON tự chứa.

## 13. Bước 9 — Tổ chức repository

Một cấu trúc repository minh họa:

~~~text
observability/
  grafana/
    dashboards/
      services/
        checkout-service.json
        payment-service.json
    provisioning/
      datasources/
        metrics.yaml
        logs-traces.yaml
      dashboards/
        provider.yaml
    environments/
      dev.yaml
      stage.yaml
      prod.yaml
    manifests/
      dashboard-dependencies.yaml
    README.md
~~~

Cấu trúc thực tế tùy quy ước tổ chức. Đây là ví dụ cho repository triển khai, không phải yêu cầu tạo các file mới trong bài lab.

### 13.1. Tách artifact khỏi môi trường

- dashboards/: dashboard logic, query và visualization.
- provisioning/datasources/: datasource definitions.
- environments/: endpoint/UID mapping không chứa secrets.
- manifests/: dependency/version/owner.
- Secret values: lưu ngoài repository.

### 13.2. Manifest dependency ví dụ

~~~yaml
dashboard:
  uid: checkout-service
  file: dashboards/services/checkout-service.json
  folder: Services
  owner: observability-team
  datasources:
    - prometheus-main
    - loki-main
    - tempo-main
  plugins:
    - grafana-piechart-panel
  libraryPanels:
    - service-health-summary
~~~

Manifest này là tài liệu nội bộ cho pipeline, không phải Grafana native schema.

## 14. Bước 10 — Review artifact trước khi commit

Checklist review JSON:

1. UID có ổn định và đúng quy ước?
2. Title/description có rõ?
3. Dashboard có còn TestData references không?
4. Tất cả datasource UIDs/type có nằm trong dependency manifest?
5. Panel/target-level refs có đủ?
6. Variables/annotations có query đúng datasource?
7. Links có URL hard-code theo DEV không?
8. Có token, password, cookie hoặc header secret không?
9. Plugin/library panel dependencies đã liệt kê?
10. Folder và permission đã xác định?
11. Query có dùng label/schema tồn tại ở môi trường đích?
12. Có panel nào đang trống hoặc bị hide do transform?
13. Time range/refresh có phù hợp?
14. Dashboard model/version có tương thích Grafana đích?
15. JSON parse được và diff chỉ chứa thay đổi có chủ đích?

### 14.1. Tìm secrets

Có thể rà soát các key/value nhạy cảm trong artifact bằng scanner của tổ chức. Tên key như password, token, authorization, apiKey là gợi ý tìm kiếm, không phải bộ phát hiện hoàn chỉnh. Không in giá trị secret ra log CI.

### 14.2. JSON syntax validation

Ví dụ dùng jq:

~~~bash
jq empty dashboards/services/checkout-service.json
~~~

Lệnh này chỉ kiểm tra JSON parse được. Nó không chứng minh Grafana schema/plugin/query hợp lệ.

### 14.3. Diff review

Dùng Git diff để kiểm tra query thay đổi, datasource UID đổi, panel bị xóa, threshold/unit thay đổi, variable default thay đổi, dashboard UID/title đổi và metadata thay đổi do Grafana export. Không merge diff lớn do formatter tự động nếu không hiểu ý nghĩa.

## 15. Bước 11 — Commit và version control

Một commit nên mô tả thay đổi dashboard, ví dụ:

~~~text
feat(grafana): add checkout service dashboard
fix(grafana): correct Loki datasource reference
chore(grafana): align datasource UID across environments
~~~

### 15.1. Pull request review

PR nên nêu vấn đề dashboard giải quyết, dashboard UID/title/folder, datasource/plugin dependencies, panels/queries mới hoặc sửa, screenshot đã làm sạch nếu hữu ích, smoke tests đã chạy, risk/rollback và người owner.

### 15.2. Không commit secret

Không đưa Grafana API token, datasource token, client secret, private key hoặc cookie vào Git. Nếu secret lỡ commit, cần xử lý rotation/revocation theo quy trình; xóa file ở commit mới không làm secret cũ mất khỏi history.

### 15.3. Tag release

Khi STAGE test đạt, tạo release tag/commit reference để biết chính xác artifact đã promotion. PROD phải deploy đúng artifact đã test, không export lại từ DEV sau khi STAGE đã pass.

## 16. Bước 12 — Chọn phương thức deploy

| Phương thức | Phù hợp khi | Lưu ý |
|---|---|---|
| **File provisioning** | Dashboard được quản lý như file, deploy cùng Grafana config/container | Cần mount file/path, provider và thứ tự dependencies |
| **HTTP API** | Pipeline triển khai vào Grafana instance đang chạy | Cần token/service account quyền tối thiểu và API/model phù hợp |
| **UI import** | Lab/one-off migration hoặc mapping thủ công | Không lý tưởng cho promotion lặp lại tự động |

### 16.1. File provisioning

Grafana đọc dashboard files theo provider config. File provider có thể scan theo chu kỳ cấu hình. Dashboard provisioned thường được xem là managed artifact; chỉnh UI có thể bị hạn chế hoặc bị source file ghi đè tùy editable/provider behavior.

### 16.2. HTTP API

Có thể dùng API dashboard để lấy dashboard theo UID, tạo/cập nhật dashboard, chỉ định folder và kiểm soát overwrite/version conflict. Endpoint và payload khác nhau giữa Classic dashboard API và các dashboard resource APIs mới. Dùng API docs đúng với phiên bản/model của instance. Không gửi Classic JSON vào endpoint đòi resource model khác.

### 16.3. UI import

UI import có thể hỏi datasource mapping, folder và title. Đây là lựa chọn phù hợp khi người dùng cần chọn inputs thủ công. Với CI/CD, cần tạo artifact có references resolve được thay vì phụ thuộc người vận hành click mapping.

## 17. Bước 13 — Triển khai bằng file provisioning

### 17.1. Chuẩn bị

Trên STAGE:
1. Xác nhận Grafana version.
2. Xác nhận plugins đã cài.
3. Provision folders/permissions theo workflow.
4. Provision datasources với UID cần thiết.
5. Kiểm tra datasource health.
6. Mount dashboard artifact vào path provider đọc được.
7. Kiểm tra file ownership/permissions.

### 17.2. Thứ tự triển khai

~~~mermaid
flowchart TD
    P["Grafana instance ready"] --> V["Validate Grafana/plugin versions"]
    V --> F["Create folders and permissions"]
    F --> D["Provision datasources"]
    D --> H["Health-check datasources"]
    H --> L["Provision Library panels"]
    L --> A["Load dashboard files"]
    A --> T["Smoke-test panels and variables"]
~~~

Thứ tự cụ thể phụ thuộc cách deployment và provider. Điểm cốt yếu: dashboard references cần resolve được khi dashboard được nạp và người dùng mở panel.

### 17.3. Provider path

Đường dẫn options.path phải được mount vào container/host Grafana. Nếu Grafana chạy trong Kubernetes, kiểm tra ConfigMap/volume mount và read permissions. File tồn tại trên CI runner không chứng minh Grafana pod đọc được.

### 17.4. Cập nhật và xóa

Các provider settings như disableDeletion, allowUiUpdates và updateIntervalSeconds ảnh hưởng hành vi quản lý. Hiểu rõ semantics theo phiên bản trước khi bật xóa tự động hoặc cho phép UI updates. Không thử deletion policy trên folder production khi chưa có kế hoạch rollback.

## 18. Bước 14 — Triển khai qua HTTP API

Ví dụ khái niệm cho Classic dashboard API:

~~~bash
curl -sS \
  -H "Authorization: Bearer $GRAFANA_API_TOKEN" \
  "$GRAFANA_URL/api/dashboards/uid/checkout-service"
~~~

Lấy dashboard theo UID; response thường có dashboard object và metadata. API token chỉ dùng trong CI secret store, không commit.

### 18.1. Update dashboard

Với Classic API, luồng phổ biến là gửi dashboard object cùng metadata folder/overwrite qua endpoint dashboard database. Payload phải theo API version đang dùng. Pseudocode:

~~~json
{
  "dashboard": {
    "id": null,
    "uid": "checkout-service",
    "title": "Checkout Service",
    "panels": []
  },
  "folderUid": "services-folder",
  "overwrite": true,
  "message": "Deploy checkout-service release"
}
~~~

Đây là payload rút gọn để minh họa ý tưởng, **không phải dashboard đầy đủ**. Endpoint/payload chính xác cần lấy theo API docs của Grafana instance và model tương ứng.

### 18.2. Token và quyền

CI service account chỉ cần quyền tạo/cập nhật dashboard trong folder mục tiêu và các quyền liên quan được yêu cầu. Không dùng admin token toàn instance nếu token scoped hẹp đáp ứng công việc.

### 18.3. Conflict và retry

Nếu dashboard version thay đổi giữa lúc export và deploy, API có thể trả conflict hoặc yêu cầu overwrite. Pipeline nên lấy trạng thái hiện tại, so sánh version/UID, dừng khi có thay đổi ngoài dự kiến, yêu cầu review hoặc chạy deploy theo chính sách đã thống nhất. Không retry mù quáng với overwrite.

## 19. Bước 15 — Cấu hình datasource theo môi trường

Giữ dashboard artifact giống nhau nếu có thể; thay đổi endpoint/auth trong datasource provisioning.

| Thông số | DEV | STAGE | PROD |
|---|---|---|---|
| Prometheus URL | DEV endpoint | STAGE endpoint | PROD endpoint |
| Loki URL | DEV endpoint | STAGE endpoint | PROD endpoint |
| Tempo URL | DEV endpoint | STAGE endpoint | PROD endpoint |
| Datasource UID | prometheus-main | prometheus-main | prometheus-main |
| Credential | Secret DEV | Secret STAGE | Secret PROD |
| Tenant | DEV tenant | STAGE tenant | PROD tenant |

### 19.1. Cùng UID, endpoint khác

Cùng UID giúp dashboard không phải thay reference. Endpoint và credential thuộc datasource config của từng instance.

### 19.2. UID khác, artifact generate

Nếu UID không thể đồng nhất, pipeline phải thay references theo mapping được review. Không dùng sed thay chuỗi toàn cục một cách mù quáng; có thể vô tình thay title, text, query literal hoặc variable names.

### 19.3. Tenant không phải variable tự do

Tenant thường là ranh giới bảo mật. Chỉ cấu hình tenant mà service account/instance được cấp. Không cho dashboard variable tùy ý chọn tenant ngoài quyền.

## 20. Bước 16 — CI validation

Pipeline có thể chạy các bước sau:

1. JSON syntax validation.
2. Dashboard UID uniqueness check trong repository.
3. Datasource UID/type references check.
4. Plugin dependency check.
5. Secret scanning.
6. Dashboard model/schema validation phù hợp version.
7. Query lint/smoke test nếu có môi trường backend lab.
8. Import vào disposable Grafana instance cùng version.
9. API fetch/readback để xác minh dashboard được lưu.
10. Diff deployed artifact với source artifact.

### 20.1. JSON syntax không phải semantic validation

JSON parse pass chỉ cho biết cú pháp JSON hợp lệ. Nó không đảm bảo datasource tồn tại, query được backend hiểu, plugin đã cài, variables trả giá trị, folder/permission đúng hoặc data frame phù hợp visualization.

### 20.2. Disposable Grafana

Một Grafana container/instance tạm với cùng version/plugin set giúp kiểm tra dashboard model trước khi deploy STAGE. Cần datasource mock/lab tương ứng nếu muốn test query thực.

### 20.3. Không để CI ghi đè production ngoài ý muốn

Phân biệt pipeline validation và pipeline deploy. Pull request từ fork/branch không đáng tin không nên nhận production secrets hoặc quyền deploy.

## 21. Bước 17 — Smoke test sau deploy

| Kiểm tra | Cách xác minh | Kết quả mong muốn |
|---|---|---|
| Dashboard UID | Mở URL/GET API | Đúng UID |
| Title/folder | UI/API | Đúng nơi |
| Datasource references | Panel editor/JSON | UID/type tồn tại |
| Prometheus panel | Query inspector | Query không lỗi, có dữ liệu phù hợp |
| Loki panel | Explore/Logs panel | Labels/time range đúng |
| Tempo panel/link | TraceQL/trace ID | Mở trace mẫu |
| Variables | Dropdown/preview | Có options đúng |
| Transformations | Inspect Data | Field/rows không bị loại nhầm |
| Viewer access | Test account | Xem đúng panels theo policy |
| Refresh/time range | UI | Đúng cấu hình |
| Browser render | Dashboard UI | Không có plugin errors |

### 21.1. Test dữ liệu riêng và correlation sau

Đầu tiên xác minh từng datasource độc lập. Sau đó mới kiểm tra links metrics → logs → traces. Một panel Prometheus chạy không chứng minh Loki/Tempo links đúng.

### 21.2. Không dùng No data như smoke test duy nhất

No data có thể do lab không có event, time range sai hoặc tenant khác. Smoke test cần một metric/log/trace fixture biết trước và quyền truy vấn được xác nhận.

## 22. Bước 18 — Promotion DEV → STAGE → PROD

~~~mermaid
flowchart LR
    D["DEV<br/>Author + export"] --> G["Git<br/>Review + CI"]
    G --> S["STAGE<br/>Deploy exact artifact"]
    S --> Q{"Smoke tests pass?"}
    Q -->|No| B["Rollback STAGE"]
    Q -->|Yes| A["Release approval"]
    A --> P["PROD<br/>Deploy same artifact"]
    P --> V["Verify production"]
~~~

### 22.1. Promotion không export lại giữa môi trường

Artifact đã test ở STAGE phải là artifact được promote lên PROD. Nếu export lại từ DEV sau khi STAGE pass, bạn có thể vô tình deploy một version khác với version đã kiểm thử.

### 22.2. Config khác nhau, dashboard logic giữ nguyên

Datasource URL/secret/tenant có thể khác. Dashboard UID, query intent, panel layout và variable semantics nên nhất quán trừ khi có quyết định thay đổi rõ ràng.

### 22.3. Gate trước PROD

Yêu cầu CI validation pass, STAGE smoke tests pass, security/secret scan pass, owner review, release artifact checksum/commit tag xác định và rollback artifact có sẵn.

### 22.4. Kiểm soát thời điểm

Chọn thời điểm deploy phù hợp release window. Tránh thay dashboard trong lúc incident đang diễn ra nếu chưa xác định dashboard hiện tại có phải công cụ điều tra chính hay không.

## 23. Bước 19 — Rollback

Rollback dashboard thường là deploy lại artifact version trước. Nó không tự rollback datasource/backend changes nếu những thành phần đó đã deploy riêng.

### 23.1. Quy trình

1. Xác định dashboard UID bị lỗi.
2. Ghi commit/release hiện tại.
3. Chọn artifact đã biết hoạt động trước đó.
4. Kiểm tra datasource/plugin dependencies vẫn còn.
5. Deploy lại artifact cũ vào folder/UID đúng.
6. Mở dashboard và chạy smoke tests.
7. Kiểm tra Viewer permissions.
8. Ghi nguyên nhân rollback và release bị ảnh hưởng.

### 23.2. Không rollback mù

Nếu release mới thêm datasource UID hoặc library panel dependency, cần xem dashboard cũ có còn resolve được không. Không xóa datasource chỉ vì dashboard rollback.

### 23.3. Rollback datasource riêng

Nếu datasource config cũng lỗi, cần rollback provisioning/secret version tương ứng theo owner. Không đưa token cũ đã bị revoke trở lại hệ thống.

## 24. Bước 20 — Drift và source of truth

Drift xảy ra khi cấu hình Grafana đang chạy khác artifact trong Git.

### 24.1. Nguyên nhân

- Người dùng sửa dashboard trực tiếp trên UI.
- File provisioning bị cập nhật thủ công ngoài Git.
- Dashboard API được gọi bởi script không quản lý.
- Plugin migration thay đổi model.
- Datasource UID/URL được chỉnh trực tiếp.
- Một môi trường nhận hotfix không được commit.

### 24.2. Cách phát hiện

Export dashboard hiện tại và diff với Git artifact; GET API theo UID và so sánh model; theo dõi version/update timestamp; kiểm tra provider sync/provisioning logs; đối chiếu datasource UID/config qua API hoặc quản trị instance.

### 24.3. Chính sách UI edits

Với dashboard provisioned từ file, hành vi UI editing phụ thuộc provider settings và phiên bản. Nếu editable=false, người dùng có thể không sửa được. Nếu cho phép UI updates, cần hiểu thay đổi có được ghi ngược vào source file hay có thể bị provider ghi đè. **Git/repository nên là source of truth được tổ chức công bố rõ.**

### 24.4. Hotfix khẩn cấp

Nếu cần hotfix qua UI:
1. Ghi lại UID, diff và lý do.
2. Kiểm thử thay đổi.
3. Export artifact mới ngay sau hotfix.
4. Commit vào Git.
5. Đưa lại pipeline về trạng thái source of truth.
6. Xác minh các môi trường khác được đồng bộ.

## 25. Bước 21 — Xử lý dashboard model và phiên bản Grafana

Grafana có thể hỗ trợ nhiều dashboard model/resource versions. Artifact Classic JSON, V1 Resource và V2 Resource không mặc định có cùng root fields hoặc API endpoint.

### 25.1. Trước khi migrate

- Xác định model dashboard đã export.
- Kiểm tra Grafana version ở nguồn và đích.
- Đọc migration/compatibility notes.
- Kiểm tra plugin có hỗ trợ model mới không.
- Dùng exporter/API đúng model.
- Thử import vào disposable instance trước.

### 25.2. schemaVersion

Trong Classic dashboard JSON, schemaVersion là schema model của dashboard. Nó không phải phiên bản Grafana. Không tăng schemaVersion tùy ý để ép import.

### 25.3. API version

Classic dashboard API và dashboard resource APIs có thể khác route, payload, namespace và semantics. Không dùng ví dụ Classic endpoint cho resource model nếu tài liệu instance yêu cầu endpoint khác.

## 26. Bước 22 — Quản lý alerting và các tài nguyên liên quan

Dashboard thường được triển khai cùng hệ thống quan sát nhưng alerting resources có lifecycle riêng.

| Tài nguyên | Có tự nằm trong dashboard JSON không? | Quản lý |
|---|---|---|
| Dashboard panels/queries | Thường có trong dashboard model | Dashboard artifact |
| Datasource config | Không phải secret config hoàn chỉnh | Datasource provisioning/API |
| Alert rules | Không mặc định nằm trong dashboard model | Alerting provisioning/API |
| Contact points | Không | Alerting provisioning/API |
| Notification policies | Không | Alerting provisioning/API |
| Recording rules | Thường thuộc Prometheus/Mimir/backend | Rule config/backend deployment |
| Library panels | Tài nguyên riêng | Library panel provisioning/API |
| Plugins | Không | Grafana image/plugin management |

Nếu dashboard có panel link đến alert rule hoặc panel sử dụng recording rule, ghi rõ dependency và deploy đúng thứ tự.

## 27. Bước 23 — Bảo mật khi triển khai

### 27.1. Secrets

- Không commit token/password/private key.
- Không nhúng secrets trong dashboard JSON hoặc variable defaults.
- Dùng secret manager hoặc environment injection được phê duyệt.
- Rotate/revoke token khi nghi ngờ lộ.
- Không in secrets trong CI logs.

### 27.2. API service account

- Dùng service account dành riêng cho pipeline.
- Scope quyền vào folder/resource cần thiết.
- Tách token DEV/STAGE/PROD.
- Đặt expiry/rotation theo policy.
- Không chia sẻ token giữa pipeline và người dùng.

### 27.3. Least privilege

CI chỉ cần quyền deploy dashboard vào folder mục tiêu và các thao tác dependency được phê duyệt. Không cần quyền quản trị Grafana toàn instance nếu không thực hiện admin tasks.

### 27.4. Dữ liệu logs/traces

Dashboard JSON thường chứa query và labels, nhưng panel descriptions/links có thể vô tình lưu thông tin nội bộ. Không commit query sample chứa PII, tenant secrets hoặc URL nhạy cảm.

## 28. Bài thực hành A — Export và review dashboard

**Mục tiêu:** Tạo artifact từ dashboard DEV có thể review.

1. Mở dashboard lab đã tạo ở bài trước hoặc dashboard demo được cấp.
2. Xác nhận dashboard UID và title.
3. Xác nhận datasource references.
4. Mở Export và chọn định dạng phù hợp cho artifact.
5. Lưu file JSON vào working copy của repository lab.
6. Kiểm tra file parse được bằng JSON validator.
7. Tìm uid, title, panels, datasource, targets.
8. Kiểm tra không có token/password.
9. Ghi Grafana version và plugin dependencies.
10. Tạo diff và giải thích thay đổi.

**Tiêu chí đạt:** Có một dashboard artifact xác định được UID, datasource dependencies và không chứa secret.

## 29. Bài thực hành B — Chuẩn hóa datasource UID

**Mục tiêu:** Làm dashboard artifact có thể dùng lại ở nhiều môi trường.

1. Liệt kê datasource type/UID ở DEV.
2. Liệt kê datasource type/UID ở STAGE (dùng thông tin được cấp).
3. Xác định UID nào đã đồng nhất và UID nào khác.
4. Nếu có thể, đề xuất chuẩn hóa UID bằng datasource provisioning.
5. Nếu không thể, tạo mapping manifest.
6. Kiểm tra panel-level và target-level datasource refs.
7. Kiểm tra variables/annotations.
8. Tạo artifact đã mapping trong lab.
9. Mở trên STAGE và xác minh đúng nguồn.
10. Không đổi endpoint/secret production trong bài thực hành.

**Tiêu chí đạt:** Giải thích được cách resolve datasource reference khi chuyển môi trường.

## 30. Bài thực hành C — Provision dashboard vào STAGE

**Mục tiêu:** Triển khai bằng file provider hoặc API trong lab được cấp.

1. Xác nhận Grafana version/plugin dependencies ở STAGE.
2. Tạo folder Services hoặc folder được chỉ định.
3. Provision datasources Prometheus/Loki/Tempo theo config lab.
4. Kiểm tra datasource health.
5. Đặt dashboard JSON ở provider path hoặc dùng API được cấp.
6. Xác nhận dashboard UID.
7. Mở dashboard từ folder.
8. Kiểm tra từng panel.
9. Test bằng Viewer role.
10. Lưu kết quả smoke test.

**Tiêu chí đạt:** Dashboard được tạo ở STAGE và tất cả dependency được resolve theo đúng environment.

## 31. Bài thực hành D — CI validation và promotion

**Mục tiêu:** Thiết kế một pipeline có thể lặp lại.

1. Đặt dashboard artifact trong Git.
2. Tạo PR với title/description rõ.
3. Thêm JSON syntax validation.
4. Thêm secret scan.
5. Thêm datasource UID/reference validation.
6. Kiểm tra plugin dependencies.
7. Import vào disposable Grafana cùng version nếu có.
8. Deploy exact commit/artifact lên STAGE.
9. Chạy smoke tests.
10. Gắn tag release.
11. Chờ approval theo policy.
12. Promote đúng artifact đó lên PROD.
13. Không export lại từ DEV giữa promotion.
14. Ghi checksum/commit để audit.

**Tiêu chí đạt:** Mô tả được artifact nào đã test, artifact nào được deploy và bằng chứng kiểm tra sau deploy.

## 32. Bài thực hành E — Drift và rollback

**Mục tiêu:** Phát hiện chỉnh sửa UI ngoài source of truth.

1. Lấy artifact dashboard từ Git.
2. Lấy dashboard hiện tại theo UID từ Grafana lab.
3. So sánh JSON/diff.
4. Xác định thay đổi nào xuất phát từ UI.
5. Nếu thay đổi có chủ đích, export và commit.
6. Nếu thay đổi ngoài ý muốn, deploy lại artifact đã duyệt.
7. Kiểm tra panel/variables sau rollback.
8. Ghi release trước và sau.
9. Xác minh datasource dependencies không bị xóa nhầm.
10. Ghi quy tắc ngăn drift tái diễn.

**Tiêu chí đạt:** Khôi phục dashboard về artifact có version mà không làm hỏng datasource hoặc tài nguyên liên quan.

## 33. Troubleshooting khi đóng gói và triển khai

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| Dashboard import nhưng datasource missing | UID/type không tồn tại | Provision datasource trước hoặc mapping artifact |
| Datasource name giống nhưng query lỗi | UID khác | Kiểm tra UID trong panel/target |
| Dashboard mở nhưng panel No data | Endpoint/tenant/labels/time range khác | Test datasource và query trong Explore |
| Dashboard dùng sai môi trường | Datasource URL mapping sai | Kiểm tra environment provisioning |
| __inputs không xuất hiện khi provision | Import metadata không phải runtime config | Resolve datasource UID trước deploy |
| Library panel missing | Chưa deploy library resource | Provision Library panel trước dashboard |
| Visualization not found | Plugin chưa cài hoặc version khác | Cài/align plugin theo manifest |
| Dashboard ở sai folder | Provider/folder mapping sai | Kiểm tra folder name/UID/org |
| Viewer không xem được | Folder/dashboard/datasource permission | Test role và policy |
| Dashboard bị ghi đè sau UI edit | File provider/source of truth | Commit hotfix hoặc deploy artifact đúng |
| API trả conflict | Version thay đổi ngoài dự kiến | Fetch current, review và xử lý conflict |
| API trả 401/403 | Token hoặc permission CI sai | Kiểm tra service account scope |
| CI JSON parse pass nhưng deploy lỗi | Schema/query/dependency không hợp lệ | Import vào test Grafana và smoke test |
| DEV pass, STAGE fail | Plugin/version/data/schema khác | So sánh environment manifest |
| STAGE pass, PROD fail | Endpoint/tenant/permission/capacity khác | Kiểm tra prod-specific datasource config |
| Secret scanner báo lỗi | Secret vô tình vào artifact | Revoke/rotate và loại khỏi Git history theo policy |
| Dashboard UID đổi sau import | Export/import workflow tạo identity khác | Giữ UID đúng và xác minh URL |
| Numeric dashboard ID khác | Instance tự cấp ID khác | Không dùng numeric ID để mapping |
| Folder không được tạo | Provider/API order hoặc permission | Tạo folder trước và kiểm tra quyền |
| Panel Mixed chỉ một query lỗi | Một target UID/ref sai | Inspect từng RefId |
| Annotation không hiện | Annotation datasource/query mapping sai | Kiểm tra annotation config |
| Variable rỗng ở STAGE | Label/schema/permission khác | Query variable datasource và preview values |
| API update tạo duplicate | UID không giữ ổn định hoặc create semantics sai | GET theo UID và dùng update workflow phù hợp |
| Dashboard provisioning không cập nhật | Provider path/watch interval/permissions | Kiểm tra mount, file path và logs |
| File provider không đọc được file | Owner/mount/permission sai | Kiểm tra trong Grafana container |
| Rollback nhưng panel vẫn lỗi | Dependency mới đã đổi/xóa | Kiểm tra datasource/plugin/library compatibility |

### 33.1. Thứ tự xử lý khi dashboard deploy nhưng không chạy

1. Xác nhận dashboard UID/title/folder.
2. Xác nhận Grafana model/version.
3. Xác nhận plugin dependencies.
4. Xác nhận datasource UID/type.
5. Kiểm tra datasource health và environment endpoint.
6. Mở từng query trong Explore.
7. Kiểm tra variables/annotations.
8. Kiểm tra library panels/links.
9. Kiểm tra Viewer permissions.
10. Kiểm tra provisioning/API logs và drift.

## 34. Bài nộp và tiêu chí đánh giá

Người học nộp dashboard JSON/resource artifact đã export, dashboard UID/title, datasource dependency mapping DEV/STAGE, manifest plugin/folder/library dependencies, bằng chứng JSON/secret validation, mô tả phương thức deploy, kết quả smoke test, commit/tag hoặc release reference, kế hoạch rollback và một lỗi giả lập cùng cách xử lý.

| Tiêu chí | Điểm |
|---|---:|
| Export đúng artifact/model và giữ UID | 10 |
| Phân biệt dashboard UID/numeric ID/panel ID/datasource UID | 10 |
| Datasource refs được kiểm tra và mapping rõ | 15 |
| Secrets không nằm trong Git/dashboard JSON | 10 |
| Folder/plugin/library dependencies được quản lý | 10 |
| Deploy order và provisioning/API đúng | 15 |
| CI validation và smoke test | 10 |
| Promotion dùng đúng artifact đã test | 10 |
| Drift/rollback có thể giải thích | 5 |
| Tài liệu release/owner rõ | 5 |
| **Tổng** | **100** |

### 34.1. Mức đạt

- **90–100:** Artifact tái lập được, UID/dependencies rõ, STAGE smoke tests pass và rollback có thể thực hiện.
- **75–89:** Deploy được nhưng còn thiếu một số dependency/test/documentation.
- **60–74:** Export/import được nhưng chưa chứng minh promotion an toàn.
- **Dưới 60:** Dashboard chỉ chạy thủ công trong DEV hoặc không xác minh được datasource references.

## 35. Checklist release dashboard

- [ ] Dashboard UID ổn định.
- [ ] Title/description/folder rõ.
- [ ] Artifact đúng dashboard model/API.
- [ ] Numeric ID không được dùng làm cross-environment key.
- [ ] Datasource type/UID đã kiểm tra ở mọi panel/target.
- [ ] Variables và annotations có datasource đúng.
- [ ] __inputs không bị nhầm với runtime variables.
- [ ] Datasource provisioning tách khỏi dashboard.
- [ ] Endpoint khác nhau theo môi trường được quản lý.
- [ ] Secrets nằm trong secret manager/environment secure store.
- [ ] Không có token/password/cookie trong JSON/Git/CI logs.
- [ ] Folder UID/name/org đã xác minh.
- [ ] Plugin ID/version đã ghi.
- [ ] Library panels đã được provision.
- [ ] Alerting/recording rule dependencies đã được ghi riêng.
- [ ] JSON parse và model validation pass.
- [ ] Secret scan pass.
- [ ] Git diff được review.
- [ ] CI dùng token/service account quyền tối thiểu.
- [ ] Datasources được provision và health-check trước dashboard.
- [ ] Dashboard được deploy vào đúng folder/UID.
- [ ] Smoke test Prometheus, Loki và Tempo riêng.
- [ ] Variables, links và annotations được kiểm tra.
- [ ] Viewer role được kiểm thử.
- [ ] Artifact đã test ở STAGE chính là artifact promote PROD.
- [ ] Release tag/commit/checksum được ghi.
- [ ] Rollback artifact và dependency plan sẵn sàng.
- [ ] Source of truth và UI edit policy được công bố.
- [ ] Drift được kiểm tra sau hotfix.
- [ ] Không có dữ liệu mẫu bị hiểu nhầm là telemetry production.

## 36. Câu hỏi tự kiểm tra

**Câu 1.** Dashboard as code mang lại điều gì so với chỉ lưu dashboard trong UI?

**Câu 2.** Dashboard JSON có đóng gói metrics/logs/traces samples không?

**Câu 3.** Numeric dashboard ID khác UID thế nào?

**Câu 4.** Panel ID và query RefId dùng cho việc gì?

**Câu 5.** Vì sao datasource name không thay thế datasource UID?

**Câu 6.** __inputs khác dashboard variable thế nào?

**Câu 7.** Vì sao file provisioning không tự mở import wizard để map __inputs?

**Câu 8.** Tại sao nên provision datasource trước dashboard?

**Câu 9.** Vì sao giữ datasource UID giống nhau giữa môi trường giúp promotion đơn giản hơn?

**Câu 10.** Nếu datasource UID khác, cần xử lý ở đâu?

**Câu 11.** schemaVersion có phải Grafana version không?

**Câu 12.** Vì sao không nên xóa trường JSON chỉ vì chưa hiểu?

**Câu 13.** Datasource secret nên được lưu ở đâu?

**Câu 14.** Library panel có cần deploy riêng không?

**Câu 15.** Plugin version ảnh hưởng dashboard artifact ra sao?

**Câu 16.** File provisioning và HTTP API khác nhau ở đâu?

**Câu 17.** Vì sao CI JSON parse pass chưa đủ?

**Câu 18.** Smoke test cần kiểm tra gì sau deploy?

**Câu 19.** Vì sao phải promote exact artifact đã test ở STAGE lên PROD?

**Câu 20.** Dashboard provisioned bị UI edit gây drift thế nào?

**Câu 21.** Làm thế nào rollback dashboard mà không xóa nhầm datasource?

**Câu 22.** Alert rules/contact points có tự nằm trong dashboard JSON không?

**Câu 23.** Tại sao cần test bằng Viewer role?

**Câu 24.** Khi API trả conflict, vì sao không overwrite mù quáng?

**Câu 25.** Những bằng chứng nào chứng minh dashboard đã được đóng gói và triển khai đúng?

### Gợi ý đáp án

1. Version control, review, CI validation, promotion và rollback tái lập.
2. Không; chỉ lưu cấu hình và query references.
3. Numeric ID nội bộ có thể khác mỗi instance; UID là định danh dashboard ổn định.
4. Panel ID xác định panel; RefId xác định query target.
5. Dashboard lưu UID reference, không resolve chỉ bằng tên.
6. __inputs phục vụ mapping lúc import; variables điều khiển query khi xem.
7. File provider nạp artifact trực tiếp; không chạy UI import wizard.
8. Panel cần datasource references đã resolve.
9. Dashboard artifact không cần rewrite datasource UID giữa các môi trường.
10. Trong mapping/build artifact có kiểm soát và review.
11. Không; là schema model version.
12. Có thể làm mất metadata/cấu hình/migration cần thiết.
13. Secret manager hoặc secure environment injection được phê duyệt.
14. Có, vì library panel là tài nguyên riêng.
15. Plugin thiếu/khác version có thể làm panel/query options không tương thích.
16. File provider đọc artifact từ filesystem; API deploy vào instance đang chạy.
17. Parse JSON không xác minh schema, query, plugin, datasource, permission.
18. UID/folder, datasource, panels, variables, logs/traces, permissions và browser errors.
19. Đảm bảo PROD chạy đúng artifact đã kiểm thử.
20. UI thay đổi khác Git; provider có thể chặn hoặc ghi đè.
21. Deploy artifact cũ theo UID, kiểm tra dependency còn tồn tại.
22. Không mặc định; quản lý qua alerting provisioning/API riêng.
23. Admin có quyền rộng hơn Viewer; trải nghiệm thực có thể khác.
24. Vì có thể ghi đè thay đổi khác chưa được review.
25. Artifact/commit/tag, datasource mapping, CI results, smoke tests, Viewer check và rollback reference.

## 37. Tài liệu tham khảo chính thức

1. **Grafana — Export and import dashboards:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/export-dashboards/ — export/import dashboard theo workflow UI.
2. **Grafana — Dashboard JSON model:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/ — cấu trúc dashboard model.
3. **Grafana — Provision dashboards:** https://grafana.com/docs/grafana/latest/administration/provisioning/ — quản lý dashboard và datasource bằng file provisioning.
4. **Grafana — Provisioning data sources:** https://grafana.com/docs/grafana/latest/administration/provisioning/#data-sources — khai báo datasource và cấu hình.
5. **Grafana — Dashboard HTTP API:** https://grafana.com/docs/grafana/latest/developers/http_api/dashboard/ — thao tác dashboard qua API.
6. **Grafana — Data source HTTP API:** https://grafana.com/docs/grafana/latest/developers/http_api/data_source/ — quản lý datasource qua API.
7. **Grafana — Folders and permissions:** https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/ — quyền truy cập tài nguyên.
8. **Grafana — Library panels:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-library-panels/ — quản lý panel dùng lại.
9. **Grafana — Alerting provisioning:** https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/ — quản lý alerting resources riêng.
10. **Grafana — Prometheus datasource:** https://grafana.com/docs/grafana/latest/datasources/prometheus/ — query và cấu hình Prometheus.
11. **Grafana Loki — LogQL:** https://grafana.com/docs/loki/latest/query/ — truy vấn logs.
12. **Grafana Tempo — TraceQL:** https://grafana.com/docs/tempo/latest/traceql/ — truy vấn traces.

Tên menu, API route, dashboard model và provisioning behavior có thể thay đổi theo Grafana version/edition. Trước deploy, đối chiếu tài liệu với phiên bản thực tế ở DEV/STAGE/PROD.

## 38. Ghi nhớ

**Dashboard artifact chỉ là một phần của hệ thống triển khai.** JSON giữ cấu hình dashboard, panels và datasource references; datasource endpoints/secrets, folders, permissions, plugins, Library panels và alerting resources có lifecycle riêng. Một artifact có thể parse đúng nhưng vẫn không hoạt động nếu dependency không có hoặc UID không resolve.

**Giữ identity ổn định và tách môi trường khỏi dashboard logic.** Dashboard UID nên được giữ xuyên môi trường; datasource UID nên được chuẩn hóa nếu có thể. Endpoint và credential thay đổi theo môi trường ở datasource provisioning/secret store. Nếu UID khác nhau, dùng mapping có review và build artifact rõ ràng. __inputs phục vụ import UI, còn dashboard variables điều khiển query khi xem.

**Promotion phải dùng đúng artifact đã kiểm thử.** Export từ DEV, review và commit vào Git, chạy CI, provision dependency, deploy STAGE, smoke test từng tín hiệu và role, rồi promote cùng artifact lên PROD. Ghi release tag, checksum, owner và rollback plan. Khi có hotfix UI, đưa thay đổi về source of truth để tránh drift. Một dashboard được đóng gói tốt là dashboard **có thể tái lập, có dependency rõ ràng, không lộ secrets, triển khai đúng môi trường và có thể rollback khi cần**.
