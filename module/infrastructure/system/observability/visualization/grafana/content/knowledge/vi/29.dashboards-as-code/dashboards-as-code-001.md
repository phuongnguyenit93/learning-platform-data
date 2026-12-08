# Dashboard as code giúp kiểm soát thay đổi và triển khai như thế nào

## Mục tiêu bài học

Một nhóm vận hành có dashboard Grafana theo dõi request rate, error ratio và p95 latency của `checkout-api`. Một thành viên sửa panel trực tiếp trên giao diện để đổi ngưỡng cảnh báo, người khác thêm variable `environment`, còn một nhóm khác sao chép dashboard sang staging rồi thay datasource UID. Sau vài tuần, không ai biết bản nào là chính thức, vì sao ngưỡng thay đổi, hay cách khôi phục dashboard trước đó. Khi máy chủ Grafana được dựng lại, dashboard có thể không còn đúng như môi trường production.

**Dashboard as code (DaC)** giải quyết lớp vấn đề này bằng cách quản lý **định nghĩa dashboard dưới dạng tệp và thay đổi có kiểm soát**: có nguồn sự thật, lịch sử phiên bản, review, kiểm thử, triển khai có thể lặp lại và phương án rollback. Nó không tự biến một dashboard không rõ semantics thành tốt; nó làm cho cấu hình và quy trình thay đổi **có thể đọc, so sánh và tái tạo**.

Bài thuộc chương **Dashboard bằng mã** của module `OBSERVABILITY_VISUALIZATION_GRAFANA`. Phạm vi module là thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài, bạn có thể:

1. Giải thích dashboard as code khác với chỉnh panel thủ công trên UI ở điểm nào.
2. Nhận diện những phần của dashboard được mô tả trong JSON: UID, title, panels, targets, datasource, variables, time range, transformations, thresholds và links.
3. Phân biệt `uid`, `id`, `version` và `schemaVersion`; hiểu vì sao định danh ổn định quan trọng đối với URL, alerts và cross-signal links.
4. Phân biệt các cách quản lý: file provisioning, Dashboard HTTP API, Terraform/provider và GitOps/controller.
5. Mô tả pipeline Git → review → kiểm tra tĩnh → staging → kiểm thử dữ liệu/quyền → production → giám sát/rollback.
6. Thiết kế quy trình chống drift, tránh ghi đè chỉnh sửa UI và tránh thay đổi trực tiếp production ngoài luồng.
7. Tách dashboard configuration khỏi datasource credentials, tenant authorization và các bí mật.
8. Thực hiện triển khai lặp lại và có thể rollback cho dashboard ứng dụng dùng Prometheus, Loki, Tempo.
9. Kiểm tra tác động khi đổi query, variables, panel IDs, datasource UIDs hoặc version Grafana.
10. Viết một kế hoạch thử nghiệm và báo cáo thay đổi dashboard có thể kiểm chứng.

> **Nguyên tắc:** Git giữ lịch sử, review giữ chất lượng, automation giữ tính lặp lại, còn kiểm thử với Grafana/datasource thật mới xác nhận kết quả. **Có file JSON trong repository chưa đủ để gọi là dashboard as code được quản trị tốt.**

---

## 1. Vì sao dashboard phải được quản lý như mã?

### 1.1. Vấn đề của cấu hình chỉ nằm trong giao diện

Chỉnh dashboard trực tiếp trên UI nhanh khi khám phá, nhưng nếu thay đổi không đi vào quy trình quản lý, dễ xảy ra:

- **Không biết người sửa và lý do:** một threshold được đổi từ 500 ms thành 1000 ms nhưng không gắn ticket.
- **Không tái tạo được:** Grafana ở staging khác production về panels, variables hoặc datasource.
- **Chỉnh sửa chồng nhau:** hai kỹ sư lưu các bản dashboard khác nhau.
- **Khó review:** query PromQL/LogQL thay đổi mà không có người kiểm tra semantics.
- **Không có rollback đáng tin:** lịch sử trên UI không đồng nghĩa bản triển khai có thể dựng lại sau disaster recovery.
- **Không nhất quán:** mỗi team sao chép template rồi chỉnh panel titles, màu, units và links khác nhau.
- **Drift:** repository mô tả một phiên bản nhưng Grafana production đang hiển thị phiên bản khác.
- **Khó audit:** không biết thay đổi nào làm người trực ca đọc nhầm trạng thái hoặc mất link tới Tempo.

### 1.2. Dashboard as code là gì?

Là cách lưu **định nghĩa dashboard** vào một dạng có thể quản lý trong hệ thống version control, thường là Grafana dashboard JSON hoặc kết quả render từ template/tool, rồi áp dụng bằng provisioning/API/IaC với một quy trình định trước.

~~~mermaid
flowchart LR
    A[Người đề xuất thay đổi] --> B[Dashboard definition trong Git]
    B --> C[Review + kiểm tra tĩnh]
    C --> D[Deploy staging]
    D --> E[Kiểm tra query, UI, quyền]
    E --> F[Phê duyệt]
    F --> G[Deploy production]
    G --> H[Giám sát và đối chiếu trạng thái]
    H --> I[Rollback bằng bản đã duyệt nếu lỗi]
~~~

Không nhất thiết phải dùng một ngôn ngữ lập trình: một tệp JSON đã được kiểm soát và một bộ provisioning YAML hợp lệ cũng là DaC. Ngược lại, một script tạo JSON nhưng không có review, nguồn sự thật hoặc lifecycle vẫn có thể khó quản trị.

### 1.3. Dashboard as code khác IaC thế nào?

| Khái niệm | Đối tượng chính | Ví dụ |
| --- | --- | --- |
| **Dashboard as code** | Định nghĩa panels, queries, variables, links, layout | `checkout-overview.json` |
| **Infrastructure as code** | Hạ tầng/dịch vụ/phân quyền và tài nguyên nền tảng | Terraform quản lý Grafana folder, datasource |
| **Configuration as code** | Cấu hình ứng dụng/runtime | File provisioning Grafana |
| **GitOps** | Quy trình đưa trạng thái khai báo trong Git về hệ thống đích | Controller/CI reconcile dashboards |
| **Observability as code** | Phạm vi rộng hơn gồm telemetry, alerts, dashboards, SLO | Dashboard, alert rule, datasource mapping và runbook |

Các khái niệm có thể giao nhau. Một repository có thể vừa chứa Grafana dashboards, folder definitions và Terraform IaC, nhưng không được giả định dashboard JSON tự bảo đảm datasource/alerting/RBAC.

### 1.4. Điều gì được kiểm soát?

DaC giúp kiểm soát ít nhất bốn chiều:

1. **Nội dung:** queries, transformations, thresholds, names, links, units.
2. **Danh tính:** UID/folder, panel IDs, datasource references.
3. **Quy trình:** ai review, kiểm tra nào đã chạy, ai có quyền triển khai.
4. **Vòng đời:** phiên bản ở staging/production, migration, rollback và xóa tài nguyên.

### 1.5. Không phải mọi thứ cần đóng băng

Trong giai đoạn khám phá, kỹ sư có thể tạo bản nháp bằng UI để thử PromQL hoặc Logs panel. Điểm quan trọng là xác định khi nào bản nháp trở thành dashboard vận hành:

- **Thử nghiệm:** UI/Explore, có thể thay đổi nhanh.
- **Ứng viên:** export/import vào repository, được review.
- **Chính thức:** triển khai bằng một cơ chế duy nhất đã chọn.
- **Khẩn cấp:** nếu phải sửa trực tiếp production, ghi incident/ticket và đồng bộ lại với nguồn sự thật sớm nhất theo quy trình.

Không biến mọi lần click thành một pull request, nhưng cũng không để dashboard production không có owner và lịch sử.

---

## 2. Mô hình nguồn sự thật và trạng thái đích

### 2.1. Desired state và actual state

- **Desired state:** dashboard JSON cùng folder/provisioning được lưu tại commit đã phê duyệt.
- **Actual state:** dashboard và cấu hình mà Grafana thực sự đang dùng.
- **Drift:** sự khác biệt giữa hai trạng thái.

Ví dụ:

~~~text
Git (desired):
  Dashboard UID: checkout-overview
  p95 threshold: 500 ms
  Datasource UID: prometheus-main

Grafana production (actual):
  Dashboard UID: checkout-overview
  p95 threshold: 900 ms
  Datasource UID: prometheus-main

Kết luận:
  Có drift ở threshold; cần xác định nguyên nhân và nguồn sửa.
~~~

### 2.2. Mô hình ownership

Một dashboard nên có:
- Service/team owner.
- Folder hoặc nhóm dashboard.
- Repository path.
- Dashboard UID ổn định.
- Datasource references theo environment.
- Reviewers cho thay đổi PromQL/LogQL/TraceQL.
- Quy trình triển khai và rollback.
- Mức độ quan trọng với vận hành.

Không dùng “ai sửa được thì người đó sở hữu”. Owner cần chịu trách nhiệm về semantics dashboard, không chỉ quyền Edit.

### 2.3. Chọn một cơ chế ghi chính

Nếu cùng dashboard UID được quản lý đồng thời bởi file provisioning, Terraform và một script gọi API thì dễ có tranh chấp:
- Terraform áp dụng JSON khác với file provisioning.
- Grafana cập nhật rồi bị provisioner ghi đè.
- UI save hiện thành công nhưng đổi lại ở lần sync kế tiếp.

**Khuyến nghị kỹ thuật:** Mỗi dashboard nên có **một chủ thể quản lý chính**; các hệ thống khác chỉ đọc, tạo bản nháp hoặc gọi deployment thông qua pipeline đó.

### 2.4. Hệ thống version control không thay kiểm thử

Git trả lời “ai đổi dòng nào, từ khi nào”; nó không biết:
- Metric có tồn tại trong Prometheus.
- LogQL query có sai selector ở Loki.
- Tempo datasource UID có đúng ở production.
- Text/threshold color có dễ đọc trên light/dark.
- Viewer có được phép xem data links hay không.

Các kiểm tra này cần được bổ sung trong pipeline và bước chấp nhận thực tế.

---

## 3. Định nghĩa dashboard trong Grafana JSON

### 3.1. Những thành phần thường thấy

Một dashboard được lưu dưới dạng JSON gồm các trường thuộc nhóm:

| Nhóm | Vai trò | Ví dụ |
| --- | --- | --- |
| `uid` | Định danh ổn định dùng trong URL và tham chiếu | `checkout-overview` |
| `title` | Tên hiển thị | `Checkout — Overview` |
| `tags` | Phân loại/tìm kiếm | `observability`, `checkout` |
| `panels` | Panels, bố cục và truy vấn | Time series, Stat, Logs |
| `targets` | PromQL/LogQL và các ref IDs | Query A/B |
| `datasource` | Datasource reference | `prometheus-main` |
| `templating` | Dashboard variables | `service`, `environment` |
| `time` / `refresh` | Time range/auto-refresh mặc định | `now-1h`, `30s` |
| `links` | Dashboard/external/data links | Runbook, detail dashboard |
| `annotations` | Event markers/sources | Deployment timeline |
| `schemaVersion` | Phiên bản schema của dashboard model | Phụ thuộc bản Grafana |
| `version` | Revision của dashboard tại Grafana | Số nguyên |

Các thuộc tính cụ thể thay đổi theo Grafana release, visualization plugin và export format. Vì vậy, ưu tiên **export dashboard từ chính Grafana version đang triển khai**, sau đó làm sạch trường môi trường/chạy cục bộ không cần thiết thay vì tự đoán toàn bộ schema.

### 3.2. Tệp JSON minh họa

~~~json
{
  "uid": "checkout-overview",
  "title": "Checkout | Service overview",
  "tags": ["observability", "checkout"],
  "timezone": "browser",
  "schemaVersion": 41,
  "version": 1,
  "refresh": "30s",
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "HTTP request rate",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-main"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum(rate(http_requests_total{service_name=\"checkout-api\"}[5m]))"
        }
      ],
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 0,
        "y": 0
      }
    }
  ]
}
~~~

**Quan trọng:** Đây là **mảnh JSON minh họa cấu trúc**, không phải cam kết một dashboard đầy đủ, tương thích mọi phiên bản Grafana. `schemaVersion`, panel field options, plugin options, datasource và query model cần lấy từ export/schema phù hợp. Metric `http_requests_total` và label `service_name` giả định đã được instrument/export; đổi theo dữ liệu thực.

### 3.3. Phân biệt id, uid, version và schemaVersion

- **`uid`:** định danh ổn định của dashboard; dùng trong các URL và liên kết, cần giữ khi di chuyển giữa môi trường nếu muốn giữ identity.
- **`id`:** ID số nội bộ do Grafana DB gán; không nên coi là định danh có thể mang nguyên từ staging sang production.
- **`version`:** số revision của dashboard trong Grafana; có ý nghĩa cho kiểm soát cập nhật/đụng độ trong một số API flow, không phải Git commit ID.
- **`schemaVersion`:** version của cấu trúc dashboard model, không phải phiên bản service hay CI pipeline.

Một commit Git có thể là release identifier của định nghĩa dashboard; đừng nhầm commit hash với `version` hoặc `schemaVersion` trong JSON.

### 3.4. UID ổn định có giá trị gì?

Nếu UID đổi tùy tiện:
- Bookmark và dashboard links có thể hỏng.
- Links từ runbook, alert notification hoặc incident ticket cần sửa.
- Dashboard có thể bị tạo thành bản mới thay vì cập nhật bản cũ.
- Người xem nhầm hai dashboard có cùng title.
- Folder/provisioning cần xem xét lại.

UID cần có quy ước đặt tên và ownership; không tạo random UID mỗi lần chạy CI. Ví dụ `checkout-overview` hoặc `commerce-checkout-sli`.

### 3.5. Panel IDs và links

Trong dashboard JSON, panel `id` thường được dùng để định danh panel trong phạm vi dashboard. Nếu đổi panel IDs khi tái sinh JSON, các link trực tiếp, bookmarks hoặc panel references có thể không còn mở đúng panel.

Tránh tái đánh số panels không có lý do. Khi refactor layout, kiểm tra các panel links đã được gửi trước đó và mọi data links liên quan.

### 3.6. Datasource UID là dependency, không phải bí mật

Trong panel target, `datasource.uid` có thể tham chiếu datasource Grafana. UID nên được quản lý theo convention hoặc mapping có kiểm soát giữa staging/production.

UID **không phải password** nhưng có thể chứa thông tin cấu trúc nội bộ. Credentials và tenant secrets phải được quản lý riêng bằng secret manager/environment provisioning, không nhúng trong dashboard JSON.

### 3.7. Mô hình dashboard hoàn chỉnh rộng hơn JSON mẫu

Dashboard vận hành thực thường còn:
- Standard options: Unit, decimals, display name.
- Field overrides, color/threshold/value mappings.
- Variables/templating queries.
- Transformations kết hợp nhiều frames.
- Annotations đánh dấu deploy/incident.
- Dashboard/panel links tới Explore, Loki và Tempo.
- Plugin-specific options.
- Folder và permissions được quản lý ở lớp khác.
- Trạng thái No data/Query error và cách render.

Khi export, review phải đọc **semantics** của thay đổi, không chỉ so hàng nghìn dòng JSON.

---

## 4. Các cách triển khai dashboard as code

### 4.1. File provisioning của Grafana

Grafana có cơ chế đọc cấu hình provisioning từ filesystem, trong đó dashboard provider tham chiếu thư mục chứa JSON. Đây là cách đơn giản và thường phù hợp với deployment có cấu hình server/container được quản lý tập trung.

**Ý nghĩa:** tệp JSON là desired state; Grafana nạp/cập nhật dashboard khi provisioning chạy theo cơ chế và chu kỳ của phiên bản đang dùng.

**Cần kiểm tra:** đường dẫn mount, quyền đọc file, provider config, folder mapping, update interval, xóa file và khả năng chỉnh UI.

### 4.2. Grafana HTTP API

CI hoặc hệ thống khác có thể dùng API được hỗ trợ để tạo/cập nhật dashboard. Phù hợp khi:
- Không có quyền ghi filesystem của Grafana.
- Cần deploy qua mạng với service account/token được quản lý.
- Có nhiều tổ chức/môi trường.
- Muốn gắn deployment vào một workflow tập trung.

Endpoint và payload API có thể thay đổi giữa phiên bản Grafana và các API thế hệ mới. Không cố định một endpoint legacy mà chưa xác minh với phiên bản đích. Cần xử lý authorization, optimistic locking/overwrite semantics, retries, errors và audit.

### 4.3. Terraform/provider

Terraform có thể quản lý dashboard, folder, datasource và một số permissions dưới dạng tài nguyên khai báo, tùy khả năng của Grafana provider và edition.

Ưu điểm:
- Có plan/review cho thay đổi.
- Có thể quản lý các dependencies liên quan.
- Hợp nhất vào IaC workflow của tổ chức.

Đánh đổi:
- State cần được bảo vệ.
- Không được quản lý đồng thời chính dashboard đó bằng file provisioner.
- Provider version/schema có thể đổi.
- Credential dùng chạy Terraform phải có quyền hạn phù hợp.

### 4.4. GitOps và operator/controller

Trong Kubernetes, nhóm có thể dùng controller/operator phù hợp để đọc dashboard definitions từ tài nguyên khai báo hoặc repository. Controller reconcile trạng thái mong muốn với Grafana.

Ưu điểm:
- Khớp workflow Kubernetes/GitOps.
- Có thể phân quyền theo namespace/resource.
- Hỗ trợ quản lý nhiều Grafana instances tùy controller.

Nhưng:
- Controller CRD/schema là phụ thuộc riêng.
- Phải quản lý version và phạm vi selector.
- Không coi GitOps đồng nghĩa kiểm thử query/UX tự động.
- Cần chống va chạm ownership với API/Terraform/file provisioning.

### 4.5. Bảng so sánh

| Cơ chế | Điểm mạnh | Rủi ro/điểm kiểm tra | Phù hợp khi |
| --- | --- | --- | --- |
| File provisioning | Đơn giản, khai báo, hợp server/container managed config | Mount/path, reload, UI drift, deletion | Grafana deploy có quản lý filesystem |
| HTTP API | Linh hoạt, CI gọi trực tiếp, quản lý từ xa | Token, API version, race/conflict, retry | Nhiều môi trường hoặc pipeline tập trung |
| Terraform | IaC plan/state, dependency với folder/datasource | State/permissions/provider drift | Đã có hạ tầng Terraform |
| Operator/GitOps | Reconcile tự động, Kubernetes-native | CRD/controller/ownership conflicts | Kubernetes và GitOps platform đã vận hành |
| UI thủ công | Nhanh cho thử nghiệm | Khó review, drift và rollback | Prototype, Explore, dashboard nháp |

**Không có một cơ chế tốt nhất cho mọi đội.** Chọn theo quyền vận hành, hạ tầng, mức độ tự động hóa, audit và khả năng rollback. Mỗi dashboard chính thức nên có một nguồn sở hữu deployment rõ ràng.


---

## 5. File provisioning: biến JSON thành dashboard được quản lý

### 5.1. Hai loại tệp không nên nhầm lẫn

Cơ chế file provisioning sử dụng **tệp provider YAML** để chỉ đến thư mục có **dashboard JSON**:

~~~text
/etc/grafana/
├── provisioning/
│   ├── dashboards/
│   │   └── applications.yaml     # Provider: lấy JSON ở đâu?
│   └── datasources/
│       └── datasources.yaml      # Cấu hình datasource, quản lý riêng
└── dashboards/
    └── applications/
        ├── checkout-overview.json
        └── payments-overview.json
~~~

Đây là cấu trúc minh họa. Đường dẫn thật phụ thuộc container image, package và cách triển khai.

### 5.2. Ví dụ dashboard provider

~~~yaml
apiVersion: 1

providers:
  - name: applications
    orgId: 1
    folder: "Service dashboards"
    type: file
    disableDeletion: false
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /etc/grafana/dashboards/applications
      foldersFromFilesStructure: false
~~~

Ý nghĩa các lựa chọn:

| Thuộc tính | Ý nghĩa vận hành |
| --- | --- |
| `apiVersion` | Phiên bản định dạng provisioning config |
| `providers[].name` | Tên provider |
| `orgId` | Organization mà provider áp dụng |
| `folder` | Folder dùng chứa các dashboard theo provider |
| `type: file` | Nguồn là các tệp trên filesystem |
| `disableDeletion` | Điều khiển hành vi xóa dashboard đã provision khi file không còn theo cơ chế provider |
| `allowUiUpdates` | Cho phép hay ngăn cập nhật dashboard provisioned từ UI |
| `updateIntervalSeconds` | Tần suất kiểm tra cập nhật file, chịu ảnh hưởng implementation/version |
| `options.path` | Thư mục chứa dashboard JSON |
| `foldersFromFilesStructure` | Điều khiển mapping folders dựa vào cấu trúc thư mục khi bật và dùng đúng cấu hình hỗ trợ |

Trong nhiều cấu hình, có thể dùng `folderUid` để giữ định danh folder ổn định. Cần kiểm tra ràng buộc khi dùng `folder`, `folderUid` và `foldersFromFilesStructure` trên bản Grafana đích; đừng tự đặt các lựa chọn mâu thuẫn.

### 5.3. Phân biệt cập nhật UI và nguồn file

Khi `allowUiUpdates: false`, ý đồ là không để người dùng lưu thay đổi của dashboard provisioned qua UI; nếu muốn đổi, hãy sửa tệp nguồn và triển khai.

Nếu `allowUiUpdates: true` trong phiên bản hỗ trợ:
- Người dùng có thể lưu thay đổi trong Grafana DB.
- Thay đổi đó **không tự động ghi ngược vào JSON trên filesystem**.
- Một lần provisioning/update nguồn sau có thể ghi đè thay đổi UI.
- Git và Grafana có nguy cơ drift.

Đó là lý do DaC nên thống nhất chính sách ownership thay vì bật cho sửa UI mà không có workflow đồng bộ.

### 5.4. Khi một tệp JSON bị xóa

Với provider cho phép deletion, việc xóa dashboard JSON khỏi nguồn có thể khiến Grafana xóa dashboard được quản lý tương ứng trong lần đồng bộ. Nếu bật `disableDeletion`, dashboard có thể được giữ lại dù file nguồn không còn.

**Rủi ro:** Một thay đổi tên thư mục, volume mount hoặc pipeline copy thiếu file có thể gây kết quả như xóa hàng loạt hoặc tạo dashboard mồ côi. Quy trình release phải:
- Xem rõ danh sách file thêm/sửa/xóa.
- Có bước review deletion.
- Kiểm tra volume mount và thư mục provider.
- Có bản sao nguồn Git và kế hoạch rollback.
- Đặt `disableDeletion` theo chủ đích, không chọn ngẫu nhiên.

### 5.5. Kiểm tra đường dẫn và file watching

Trong container:
- Tệp provider YAML và JSON cần xuất hiện đúng path **bên trong container**.
- Grafana process cần quyền đọc.
- Tên file và định dạng JSON/YAML phải hợp lệ.
- Nếu dùng Kubernetes ConfigMap/bind mount, cơ chế thông báo thay đổi filesystem có thể khác kỳ vọng; chu kỳ polling thích hợp giúp giảm phụ thuộc vào file watch event.
- Kiểm tra log Grafana để xác định provider đã nạp và gặp lỗi gì.

Một file đã merge vào repository **chưa được deploy** nếu volume, ConfigMap hoặc image của Grafana chưa nhận phiên bản mới.

### 5.6. Không hiểu nhầm `version` trong JSON

Đối với file provisioning, Grafana có hành vi cập nhật khác với việc gọi API bằng optimistic locking; trong các phiên bản được tài liệu hóa, provider có thể ghi đè dashboard theo file dù `version` trong JSON thấp hơn bản trong DB. Không dùng dashboard `version` làm cơ chế chống overwrite cho file provisioning.

Nguồn sự thật cần là commit/config được phê duyệt; kiểm soát đụng độ bằng Git review và deployment ownership.

### 5.7. Kiểm tra provisioning sau restart

Một bài test tái tạo:
1. Dựng Grafana staging với cùng version.
2. Mount provider YAML và dashboard JSON.
3. Khởi động Grafana.
4. Xác minh folder, dashboard UID và panels có mặt.
5. Xác minh datasource references trỏ đúng.
6. Khởi động lại hoặc triển khai instance mới.
7. Đảm bảo không tạo bản sao UID mới hoặc mất dashboard.
8. Kiểm tra links và permissions.

Kết quả kỳ vọng là **khai báo cùng version → dashboard tương đương**, không phụ thuộc thao tác tạo tay trong DB cũ.

---

## 6. API và Terraform: tự động hóa khi không quản lý trực tiếp filesystem

### 6.1. API deployment cần nghĩ về lifecycle

Một pipeline dùng Grafana HTTP API cần xử lý:
- Authentication bằng service account/token phù hợp.
- Quyền tạo/cập nhật dashboard/folder.
- API version và request schema.
- Folder UID/ownership.
- Dashboard UID ổn định.
- Trường hợp dashboard chưa tồn tại.
- Trường hợp đã tồn tại với thay đổi từ người khác.
- Error/timeout/rate limit và retry.
- Xác minh bằng readback qua API hoặc UI sau deploy.
- Xóa tài nguyên có kiểm soát, không xóa vì pipeline không tìm thấy.

Ví dụ cấu trúc payload cho legacy Dashboard HTTP API, **chỉ để hiểu mô hình**, không phải lời khuyên sử dụng endpoint bất kể phiên bản:

~~~json
{
  "dashboard": {
    "uid": "checkout-overview",
    "title": "Checkout | Service overview",
    "panels": []
  },
  "folderUid": "service-dashboards",
  "overwrite": false,
  "message": "Review checkout dashboard query and thresholds"
}
~~~

Endpoint, trường payload và cập nhật version phải đối chiếu Grafana phiên bản đích. API có thể có thế hệ mới và cơ chế resource API khác. Dùng `overwrite: false` trong minh họa để nêu rõ sự khác biệt giữa cập nhật có kiểm soát và ép ghi đè; không coi đây là một giải pháp đầy đủ cho mọi conflict. Một deploy thực cần payload dashboard hợp lệ.

### 6.2. Vì sao không nên sử dụng token người dùng trong CI?

Nếu dùng token cá nhân:
- Pipeline phụ thuộc vòng đời tài khoản của một người.
- Token có thể hết hạn, bị thu hồi hoặc có quyền rộng quá mức.
- Khó phân biệt hành động deploy của máy với thao tác người dùng.
- Việc chia sẻ/rotate token khó quản lý.

Ưu tiên service account hoặc danh tính automation theo cơ chế hỗ trợ, cấp quyền tối thiểu và lấy secret từ hệ thống quản lý bí mật. Không đưa token vào Git, dashboard JSON, output logs hoặc URL.

### 6.3. Terraform: ví dụ khái niệm

Một cấu hình Terraform có thể khai báo folder và dashboard:

~~~hcl
resource "grafana_folder" "services" {
  title = "Service dashboards"
  uid   = "service-dashboards"
}

resource "grafana_dashboard" "checkout" {
  folder      = grafana_folder.services.id
  config_json = file("dashboards/checkout-overview.json")
}
~~~

Đây là ví dụ **nguyên tắc**. Cách resolve đường dẫn, thuộc tính tài nguyên, provider version, việc import tài nguyên đã có và scope quyền phải được kiểm tra trước khi chạy; trong mã thực có thể dùng đường dẫn tương đối với module Terraform để tránh phụ thuộc working directory.

### 6.4. Terraform plan không thay kiểm thử Grafana

`terraform plan` có thể cho thấy sự thay đổi của resource/config JSON, nhưng không tự biết query PromQL hoạt động hay error ratio có đúng denominator. Pipeline vẫn cần:
- Validate JSON.
- Review diff query/threshold.
- Deploy staging.
- Kiểm tra panels/links/variables.
- Xác minh permissions và datasource UID.
- Kiểm tra production sau apply.

### 6.5. Terraform state cần bảo vệ

State có thể chứa thông tin hạ tầng, tham số cấu hình và một số dữ liệu nhạy cảm tùy resources/provider. Lưu state ở backend có quyền phù hợp, encryption và locking theo policy; không commit state files vào repository dashboard.

### 6.6. Không chuyển cơ chế quản lý mà thiếu migration

Ví dụ đang dùng file provisioning và muốn chuyển sang Terraform:
1. Xác định dashboard UID, folder và hiện trạng.
2. Chuẩn bị kế hoạch import/adopt tài nguyên theo provider.
3. Quyết định thời điểm ngừng file provider sở hữu dashboard.
4. Bảo đảm không tạo dashboard trùng UID hoặc xóa nhầm.
5. Kiểm tra link, folder, quyền.
6. Dùng staging để thử migration.
7. Giữ rollback plan nếu ownership chuyển đổi thất bại.

---

## 7. Tổ chức repository dashboard as code

### 7.1. Cấu trúc tham khảo

~~~text
observability-config/
├── README.md
├── dashboards/
│   ├── applications/
│   │   ├── checkout-overview.json
│   │   ├── payment-overview.json
│   │   └── inventory-overview.json
│   └── platform/
│       ├── collector-health.json
│       └── ingestion-overview.json
├── provisioning/
│   ├── dashboards/
│   │   └── applications.yaml
│   └── datasources/
│       └── datasources.yaml
├── ci/
│   └── dashboard-checks.yaml
└── docs/
    ├── dashboard-ownership.md
    └── release-runbook.md
~~~

Đây là **ví dụ cấu trúc dự kiến của repository triển khai**, không phải đường dẫn của bài học hiện tại. Người học chỉ tạo hoặc sửa các file khi có quyền trong project thật.

### 7.2. Đặt tên file và UID

Một convention hữu ích:
- File: `checkout-overview.json`.
- UID: `checkout-overview`.
- Title: `Checkout | Service overview`.
- Folder: `Service dashboards`.
- Owner: `commerce-observability`.
- Tags: `checkout`, `sli`, `production` khi phù hợp.

Chỉ dùng title cho hiển thị, không dùng title làm unique key; title có thể thay theo cách trình bày. Giữ UID ổn định dù đổi title.

### 7.3. Tách definition và deployment config

Trong Git:
- `dashboards/*.json` chứa panels/query/variables/layout.
- `provisioning/*.yaml` cho Grafana biết nơi nạp và cách tổ chức.
- Terraform/GitOps manifests quản lý deployment/permissions nếu dùng.
- CI files chỉ mô tả validation/deploy workflow.
- Secrets nằm ngoài repository hoặc được tham chiếu qua cơ chế bí mật.

Không nhét datasource password hay organization admin token vào dashboard JSON để tiện copy.

### 7.4. Không tạo một dashboard riêng cho mọi môi trường khi không cần

Nếu cùng logic áp dụng production/staging:
- Dùng variables `environment` và `service`.
- Cấu hình datasource theo environment một cách rõ ràng.
- Test các môi trường để tránh mismatch metric/label.
- Chỉ tách JSON khi có khác biệt nghiệp vụ/hạ tầng thực sự.
- Tránh để query hardcode `production` trong dashboard tưởng là dùng chung.

Tuy nhiên, chỉ dùng một variable để chuyển tenant không thay backend isolation; môi trường hoặc tenant nhạy cảm cần authorization thực ở datasource/backend.

### 7.5. Versioning dashboard templates

Nếu dùng template/code generator:
- Ghi version của generator và dependencies.
- Đặt generated output có thể tái tạo.
- Review JSON kết quả hoặc semantic diff.
- Không chỉnh generated JSON bằng tay nếu lần render tiếp theo sẽ xóa sửa đổi.
- Có test cho generated UIDs, IDs và datasource references.
- Chọn owner cho template và generated artifacts.

### 7.6. Metadata và tài liệu tối thiểu

Một dashboard quan trọng nên có tài liệu:
- Mục đích và người đọc chính.
- Nguồn metric/log/trace và chủ sở hữu.
- Định nghĩa SLI/SLO và thresholds.
- Variables và label names dự kiến.
- Data source UID mapping.
- Link tới runbook/incident response.
- Deploy/rollback procedure.
- Limitations: sampling, retention, No data, eventual consistency.

Metadata có thể nằm trong README, review template hoặc các trường dashboard thích hợp; không nhất thiết thêm custom fields không được Grafana schema hỗ trợ.

---

## 8. Quy trình Git review: kiểm soát thay đổi có ý nghĩa

### 8.1. Một pull request không chỉ chứa JSON diff

Một PR tốt nên trả lời:

1. Vì sao cần sửa dashboard?
2. Panel/query/threshold nào thay đổi?
3. Sự khác biệt nghiệp vụ là gì?
4. Datasource/labels nào bị ảnh hưởng?
5. Có đổi UID, panel ID hoặc folder không?
6. Đã test ở staging và light/dark chưa?
7. Có tác động tới alerts/links/permissions không?
8. Kế hoạch rollback và owner là ai?

### 8.2. Phân loại thay đổi

| Loại thay đổi | Rủi ro | Kiểm tra bắt buộc đề xuất |
| --- | --- | --- |
| Title/description | Thấp đến vừa | Đọc được, không đổi UID |
| Layout/gridPos | Vừa | Không che panels, zoom/viewport |
| Unit/decimals/threshold colors | Vừa | Không làm người xem hiểu sai |
| PromQL/LogQL/TraceQL | Cao | Review semantics và query test |
| Variable/label mapping | Cao | Test multi-value/All, datasource context |
| UID/panel ID/folder | Cao | Kiểm tra URL, bookmarks, permissions |
| Datasource UID/tenant | Rất cao | Scope, quyền, dữ liệu xuyên môi trường |
| Dashboard xóa/đổi chủ thể quản lý | Rất cao | Approval, deletion/rollback plan |

Mức rủi ro là **gợi ý thiết kế quy trình**, không phải chuẩn Grafana bắt buộc.

### 8.3. Review query bằng ý nghĩa, không chỉ cú pháp

Ví dụ:

~~~promql
sum(rate(http_requests_total{service_name="checkout-api",status=~"5.."}[5m]))
~~~

Nếu reviewer chỉ thấy query “parse được”, vẫn có thể bỏ sót:
- Metric name có đúng schema instrumentation không?
- `status` có là HTTP status code label không?
- Service/environment đã bị lọc đủ chưa?
- Mẫu số error ratio là gì?
- Rate window có đủ samples?
- Có bỏ mất instances do label rename?
- No data bị map thành zero ở panel không?

Thay đổi query có thể làm dashboard trông tốt hơn nhưng báo cáo sai tình trạng service; review cần hiểu metric semantics.

### 8.4. Review thresholds và màu

Một PR đổi `p95 threshold` từ 500 ms thành 1000 ms phải ghi lý do về SLO/operational policy. Không thể “chỉ đổi màu” nếu value mapping/threshold khiến một trạng thái ERROR trở thành HEALTHY.

Kiểm tra ở cả light/dark và với các giá trị dưới, bằng và trên threshold.

### 8.5. Review quyền và đường dẫn

Khi PR đổi folder, UID, data links hoặc datasource:
- Xem ai được phép truy cập sau deploy.
- Test với viewer identity.
- Xem links tới Explore/Loki/Tempo vẫn giữ đúng time/service/tenant.
- Kiểm tra snapshots/reports tĩnh nếu có.
- Cập nhật runbook/bookmarks liên quan khi identity thay đổi có chủ đích.

### 8.6. Giảm noise của JSON diff

Grafana export có thể chứa nhiều trường do UI sinh ra. Để review dễ hơn:
- Dùng JSON formatting nhất quán.
- Tránh reorder keys vô cớ nếu tooling có thể giữ nguyên.
- Hạn chế thay đổi default không liên quan.
- Dùng semantic diff hoặc tóm tắt panels/queries/thresholds trong PR.
- Cố định generator/plugin version nếu JSON được sinh.
- Tách thay đổi lớn thành PR có mục tiêu rõ.

Không xóa trường lạ một cách tùy tiện nếu chưa biết schema của Grafana version đang dùng.


---

## 9. CI: kiểm tra định nghĩa trước khi triển khai

### 9.1. Các tầng validation

Một pipeline DaC nên có nhiều lớp, từ rẻ đến tốn tài nguyên:

| Tầng | Ví dụ kiểm tra | Phát hiện được | Không chứng minh được |
| --- | --- | --- | --- |
| Syntax | JSON parse, YAML parse | Tệp sai định dạng | Query có trả dữ liệu không |
| Structure | UID/title/panels/targets/schema cơ bản | Thiếu field, trùng UID, ID | Ý nghĩa SLO đúng không |
| Convention | Tên file, tags, owners, datasource UID | Vi phạm chuẩn nhóm | Backend đang hoạt động không |
| Semantic review | PromQL/LogQL, threshold, units | Lỗi logic phổ biến | Mọi dữ liệu runtime đúng không |
| Integration | Provision/API vào staging | Grafana có đọc được JSON không | Production RBAC giống staging không |
| UI/render | Panel, variable, tooltip, links | Layout và trạng thái hiển thị | Hệ thống không bao giờ lỗi về sau |
| Access | Viewer/Editor và datasource tenant | Sai quyền, lộ dữ liệu | Mọi audit/lifecycle tự động đúng |

### 9.2. JSON syntax checks

Ví dụ câu lệnh để minh họa trong một CI job có các công cụ tương ứng:

~~~sh
# Kiểm tra một dashboard JSON hợp lệ về cú pháp
jq empty dashboards/applications/checkout-overview.json

# Kiểm tra diff có lỗi whitespace phổ biến
git diff --check
~~~

Các lệnh chỉ kiểm tra khía cạnh nhất định. `jq empty` **không** xác nhận Grafana chấp nhận mọi field hoặc query có kết quả.

### 9.3. Kiểm tra unique UIDs và panel IDs

Một linter nội bộ có thể:
1. Đọc danh sách dashboard JSON trong repository.
2. Xác nhận `uid` không rỗng và không trùng theo phạm vi quản lý.
3. Xác nhận title/owner/tags theo convention.
4. Kiểm tra panel IDs hợp lệ và không lặp trong cùng dashboard.
5. Kiểm tra targets có refId và datasource mapping theo policy.
6. Kiểm tra dashboard đã bị xóa khỏi repository có ticket review.
7. Cảnh báo nguồn dashboard đang được nhiều deploy mechanisms cùng quản lý.

Nếu dashboard generator sinh IDs bằng thứ tự vị trí, việc thêm một panel đầu có thể đổi IDs của toàn bộ panels sau. Linter cần phát hiện thay đổi identity ngoài dự kiến.

### 9.4. Kiểm tra query tham số hóa

Một dashboard dùng variables:

~~~promql
sum by (service_name) (
  rate(http_requests_total{
    service_name=~"$service",
    environment=~"$environment"
  }[$__rate_interval])
)
~~~

Cần kiểm tra:
- Variables có tồn tại trong `templating` không?
- Mỗi variable có nguồn giá trị hợp lệ ở datasource đích?
- Chọn nhiều giá trị/All có được interpolate an toàn?
- Label names có đúng schema exporter?
- Time range và `$__rate_interval` có phù hợp panel không?
- Query có tăng cardinality quá mức hoặc đánh giá sai traffic không?

Metric và labels trên là minh họa; một stack thực tế có thể dùng metric/label conventions khác.

### 9.5. Không dùng secret thật để test CI không tin cậy

Nếu pipeline chạy trên pull request từ nguồn ít tin cậy:
- Không đưa production Grafana token vào job đó.
- Tách static validation khỏi deployment jobs cần secrets.
- Giới hạn ai có quyền phê duyệt deploy.
- Không in token, datasource secure fields hay credentials ra CI logs.
- Dùng staging/sandbox với dữ liệu test cho integration tests.

Một JSON dashboard bình thường là cấu hình, nhưng query/links do PR thay đổi vẫn có thể yêu cầu review về bảo mật và truy cập dữ liệu.

### 9.6. Render và so sánh ảnh

Có thể dùng screenshot trong staging để so sánh layout sau thay đổi, nhưng:
- Time range/variables phải cố định.
- Dữ liệu test phải ổn định.
- Browser zoom/viewport/theme phải thống nhất.
- Chênh lệch anti-aliasing có thể gây noise.
- Ảnh đẹp không thay query semantics check.
- Không lưu screenshot chứa dữ liệu nhạy cảm trong artifacts công khai.

### 9.7. Tối thiểu cho pull request

Một kiểm tra tối thiểu hữu ích:
- JSON parse PASS.
- UID hợp lệ và không đổi ngoài ý muốn.
- Query/threshold diff được reviewer hiểu.
- Không có secrets.
- Datasource UID nằm trong danh sách được phê duyệt.
- Chạy staging smoke test hoặc có lý do miễn trừ.
- Có rollback commit/tag được xác định.

---

## 10. CD: triển khai staging rồi production

### 10.1. Luồng triển khai đề xuất

~~~mermaid
flowchart TD
    A[Merge thay đổi đã review] --> B[Build artifact từ commit]
    B --> C[Kiểm tra JSON và policy]
    C --> D[Triển khai Grafana staging]
    D --> E{Query/panel/permissions test đạt?}
    E -- Không --> F[Chặn release và sửa]
    E -- Có --> G[Phê duyệt production]
    G --> H[Triển khai cùng artifact]
    H --> I[Readback UID, panels và trạng thái]
    I --> J{Có lỗi?}
    J -- Có --> K[Rollback artifact/commit theo runbook]
    J -- Không --> L[Ghi nhận release và theo dõi drift]
~~~

### 10.2. Dùng cùng artifact qua các môi trường

Nếu staging deploy JSON A nhưng production deploy JSON B được tái tạo ngẫu nhiên, kiểm thử staging không còn giá trị đối chiếu. Ưu tiên:
- Build một artifact từ commit được phê duyệt.
- Chỉ thay những giá trị môi trường đã định nghĩa rõ.
- Có checksum/commit ID cho artifact.
- Log deployment version.
- Khi rollback, quay lại artifact đã biết tốt.

### 10.3. Staging phải giống production ở những điểm quan trọng

Các sai khác cần biết trước:
- Grafana version và panel plugin versions.
- Datasource types/UIDs.
- Metric/label schemas.
- SSO/roles/folder permissions.
- Có logs/traces thật hoặc test fixtures không.
- Retention, sampling và timezone.
- Renderer availability và feature flags nếu dashboard dùng.

Không nhất thiết copy dữ liệu production sang staging. Dùng dữ liệu test đại diện, đã loại bỏ thông tin nhạy cảm; kiểm thử thêm ở production bằng truy vấn read-only đúng quyền.

### 10.4. Smoke test sau deploy

Tối thiểu:
1. Dashboard UID xuất hiện đúng folder.
2. Không tạo duplicate.
3. Panel titles và IDs đúng.
4. Datasource UID references tồn tại.
5. PromQL panel có dữ liệu hoặc No data có giải thích đúng.
6. Loki/Tempo links mở đúng datasource/tenant khi viewer có quyền.
7. Variables lọc đúng service/environment.
8. Thresholds/units/value mappings không thay đổi sai.
9. Không có query errors bất ngờ.
10. Viewer có quyền phù hợp, Editor không được cấp rộng.
11. Light/dark đều dễ đọc nếu dashboard phục vụ nhiều người.
12. Có release commit và đường rollback.

### 10.5. Canaries khi dashboard rất quan trọng

Với dashboard dùng trong incident response:
- Triển khai trước tại staging hoặc một instance tổ chức test.
- Có thể dùng một folder/test UID khác ở môi trường canary để tránh va chạm với dashboard production.
- Cho on-call xem và thử luồng thực tế.
- Ghi chênh lệch và sửa trước khi thay bản canonical.
- Không chuyển mọi dashboards sang cơ chế mới trong cùng một lần nếu chưa có kiểm thử.

### 10.6. Mức độ tự động hóa nên theo rủi ro

Không bắt buộc cần approval thủ công cho mọi thay đổi một dòng mô tả. Nhưng thay UID, data source tenancy, query SLI hoặc provisioning deletion thường có tác động cao hơn thay title. Quy trình nên gắn kiểm soát theo rủi ro, giữ khả năng rollback và review.

---

## 11. Idempotency và tránh tạo bản sao ngoài ý muốn

### 11.1. Idempotency là gì?

Trong ngữ cảnh triển khai khai báo: áp dụng cùng desired state nhiều lần không nên tạo ra dashboard mới mỗi lần hoặc liên tục đổi config không cần thiết.

Ví dụ mong muốn:

~~~text
Deploy #1:
  Checkout dashboard UID "checkout-overview" được tạo.

Deploy #2 với cùng artifact:
  Dashboard cùng UID được giữ nguyên; không sinh bản duplicate.

Deploy #3 với thay đổi query đã phê duyệt:
  Dashboard cùng UID được cập nhật tại đúng folder.
~~~

### 11.2. Các nguyên nhân tạo duplicate

- Tự sinh UID ngẫu nhiên ở mỗi build.
- Dùng title thay UID để tìm dashboard.
- Copy JSON có `id` nội bộ của một môi trường rồi deploy sang môi trường khác mà không hiểu semantics.
- Hai provisioning providers/API pipelines cùng sở hữu một dashboard.
- Tạo bản copy trong UI và đặt tên gần giống bản chính thức.
- Thay folder hoặc org mà không migration plan.

### 11.3. Idempotency không có nghĩa không thay đổi dữ liệu

Dashboard definition có thể giống nhau nhưng:
- Prometheus có dữ liệu mới.
- Loki retention xóa log cũ.
- Tempo sampling thay đổi tập traces.
- Datasource config hoặc permissions được sửa.
- Grafana upgrade làm visualization render khác.

Kiểm tra idempotency tập trung vào **cấu hình dashboard và ownership**, không phải dữ liệu backend bất biến.

### 11.4. Cẩn thận với việc xóa

Trong một hệ thống khai báo, việc bỏ resource khỏi desired state có thể dẫn tới xóa resource actual. Vì vậy:
- Deletion phải được review.
- Báo cáo các UID sẽ bị xóa.
- Có backup/source artifact.
- Hiểu semantics của `disableDeletion` hoặc Terraform destroy plan.
- Kiểm tra dependency links trong runbooks/alerts.
- Cân nhắc một giai đoạn deprecate trước khi xóa dashboard quan trọng.

---

## 12. Drift và kiểm soát thay đổi ngoài luồng

### 12.1. Drift xảy ra như thế nào?

Ví dụ:
- On-call sửa threshold trực tiếp trên production.
- Admin đổi datasource UID.
- Một job CI cũ deploy JSON không còn là source-of-truth.
- Terraform apply ngược lại một thay đổi vừa provision.
- Grafana được restore từ DB backup cũ.
- Plugin upgrade thay panel options.
- Một người tạo bản copy rồi chia sẻ URL không chính thức.

### 12.2. Không có phép so sánh nào hoàn hảo theo từng byte

JSON actual từ API có thể khác JSON nguồn vì:
- Trường `id` hoặc `version` do DB/runtime gán.
- Defaults được Grafana tự bổ sung.
- Key order và format khác.
- Schema/plugin migration sau upgrade.
- Folder/context được API trả riêng.
- Runtime-specific metadata.

Vì vậy, drift detection nên **chuẩn hóa các trường runtime không mang ý nghĩa** trước khi so và vẫn kiểm tra các trường có ý nghĩa như query, threshold, datasource UID, variable, panel ID và links.

### 12.3. Quy trình xử lý drift

1. Phát hiện actual khác desired.
2. Xác định khác biệt là runtime metadata hay thay đổi có ý nghĩa.
3. Tìm owner và thời điểm.
4. Nếu hotfix hợp lệ: tạo PR đưa thay đổi vào Git.
5. Nếu ngoài quy trình/không hợp lệ: dùng artifact đã duyệt để khôi phục.
6. Deploy staging hoặc kiểm tra mức rủi ro.
7. Đồng bộ production theo một owner duy nhất.
8. Ghi incident/change record nếu ảnh hưởng vận hành.

### 12.4. Lưu ý khi bật UI edits

Có thể cho phép UI edits trong giai đoạn thử nghiệm nhưng phải có luật:
- Khi nào người dùng có thể sửa?
- Có phải export JSON lại vào Git không?
- Ai review?
- Lúc nào file provisioning được nạp lại?
- Nếu thay đổi bị ghi đè, có thể phục hồi từ đâu?

Nếu không có quy tắc, `allowUiUpdates: true` có thể là nguồn drift khó giải thích.

### 12.5. Readback sau deploy

Một pipeline nên xác minh tối thiểu:
- Đúng UID.
- Đúng folder.
- Đúng số lượng và identity panels.
- Đúng query/threshold quan trọng.
- Không có lỗi provisioning.
- Datasource UIDs đúng.
- Dashboard mở được với viewer phù hợp.

Chỉ kiểm tra exit code của job copy files không đủ chứng minh Grafana đã dùng cấu hình mới.

---

## 13. Rollback: quay lại trạng thái có thể xác minh

### 13.1. Rollback dashboard khác rollback metrics

Khi dashboard sai do JSON mới, rollback thường là đưa định nghĩa dashboard về bản đã biết tốt. Nó **không** khôi phục các time series/log entries/traces đã bị mất ở backend.

Nếu dashboard sai vì schema metric hoặc datasource biến mất, chỉ revert JSON có thể không đủ. Phải đánh giá nguyên nhân từ cả dashboard và telemetry pipeline.

### 13.2. Rollback theo loại cơ chế

| Cơ chế | Phương án rollback thường dùng | Điều phải kiểm tra |
| --- | --- | --- |
| File provisioning | Trả lại JSON/provider config cũ và triển khai | File path/UID, deletion, reload, readback |
| API | Gửi lại bản dashboard JSON đã duyệt bằng API phù hợp | Conflict/version, folder, token, readback |
| Terraform | Revert cấu hình, xem plan, apply theo quy trình | State, destroy/recreate, permissions |
| GitOps/operator | Revert desired state, cho controller reconcile | Ownership, CRD, lỗi controller và UID |

### 13.3. Quy trình rollback minh họa

~~~text
Incident: Dashboard checkout-overview sau release R2 báo p95 sai unit.

1. Xác minh data source vẫn có metrics và query gốc hoạt động.
2. Xác nhận diff giữa R1 và R2 ở Standard options/Unit.
3. Đánh giá tác động: dashboard có thể gây kết luận sai.
4. Phê duyệt rollback theo runbook.
5. Triển khai lại artifact R1 bằng cơ chế đang sở hữu dashboard.
6. Kiểm tra Grafana actual UID, panels, query, Unit, threshold.
7. Test bằng viewer ở production, light/dark.
8. Ghi mốc rollback, lý do và owner.
9. Tạo PR sửa triệt để cho release tiếp theo.
~~~

### 13.4. Git revert không tự deploy

Một commit revert trong Git chỉ cập nhật source. Muốn actual đổi:
- Pipeline/CD phải chạy thành công.
- Container/volume/ConfigMap phải nhận file mới nếu dùng provisioning.
- API/Terraform/controller phải apply đúng đích.
- Grafana cần load lại definition.
- Smoke test cần xác nhận dashboard đã trở về trạng thái mong muốn.

### 13.5. Rollback khó khi đổi schema/plugin

Nếu Grafana đã upgrade và tự migration JSON schema, một tệp quá cũ có thể không dùng tốt ở bản mới. Cần test artifact rollback trên Grafana version hiện hành, hoặc thực hiện migration có kế hoạch.

### 13.6. Rollback phải tính tới links và quyền

Nếu release thay đổi dashboard UID, folder hoặc datasource:
- Check bookmarks/data links.
- Check viewer/folder permissions.
- Check Tempo/Loki deep links.
- Check alert notification/runbook URLs.
- Check dashboards references trong các báo cáo/hậu kiểm.

Một rollback chỉ làm hình panel trông như cũ nhưng phá link quan trọng chưa được coi là thành công.


---

## 14. Nhiều môi trường: staging và production không được nhầm lẫn

### 14.1. Một dashboard definition, nhiều môi trường

Một dashboard ứng dụng có thể có cùng cấu trúc:
- Request rate.
- 5xx error ratio.
- p95/p99 latency.
- JVM/runtime health hoặc queue lag.
- Logs panel.
- Trace links.

Nhưng backend có thể khác:
- Staging dùng `prometheus-staging`, `loki-staging`, `tempo-staging`.
- Production dùng `prometheus-prod`, `loki-prod`, `tempo-prod`.
- Hoặc mỗi Grafana instance có cùng datasource UIDs nhưng khác URLs/credentials theo môi trường.

Cần chọn **một chiến lược tham chiếu ổn định** và mô tả rõ. Không tự động copy datasource UID của staging sang production mà chưa kiểm tra UID đó ở đích có nghĩa gì.

### 14.2. Hai chiến lược tham khảo

**Chiến lược A — UID datasource giống nhau theo vai trò trên từng Grafana instance:**

~~~text
Grafana staging:
  datasource UID prometheus-main -> Prometheus staging
  datasource UID loki-main       -> Loki staging
  datasource UID tempo-main      -> Tempo staging

Grafana production:
  datasource UID prometheus-main -> Prometheus production
  datasource UID loki-main       -> Loki production
  datasource UID tempo-main      -> Tempo production
~~~

Dashboard JSON giữ nguyên UIDs, nhưng **mỗi instance có datasource provisioning riêng**. Cách này phù hợp khi deployment Grafana tách biệt và scope/permission được quản lý đúng.

**Chiến lược B — UID khác nhau, render/mapping theo môi trường:**

~~~text
Dashboard template:
  datasources.prometheus = environment mapping
  datasources.loki       = environment mapping
  datasources.tempo      = environment mapping

Output staging:
  checkout-overview.json references *_staging

Output production:
  checkout-overview.json references *_prod
~~~

Khi sinh output, cần lưu hash/commit và test đúng từng kết quả. Không sửa JSON bằng string replace tùy tiện nếu không kiểm tra các field có cùng chuỗi.

### 14.3. Variables không phải hàng rào ngăn truy vấn production

Một dashboard có variable `$environment` có thể rất tiện để chọn `staging`/`production`. Tuy nhiên, người dùng có quyền query rộng tới datasource có thể tự đổi selector. Nếu môi trường có dữ liệu nhạy cảm, cần enforce quyền ở backend/datasource/tenant.

### 14.4. Cấu hình datasource tách khỏi dashboard JSON

Ví dụ một tệp **datasource provisioning** khái niệm:

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus
    uid: prometheus-main
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    editable: false
~~~

Ví dụ chỉ để thấy datasource có UID được dashboard tham chiếu. Endpoint, credential, TLS, auth và secret handling của production cần được khai báo theo policy và cơ chế provisioning được Grafana hỗ trợ. Đừng commit credentials thật vào YAML.

### 14.5. Dấu hiệu staging không đại diện production

Nếu staging có:
- Metric tên khác.
- Label `environment` khác convention.
- Trace sampling policy khác.
- Loki tenant không tương ứng.
- Grafana version thấp hơn.
- Ít plugins hơn.
- Folder permissions khác.

thì staging test có thể thành công nhưng production lỗi. Ghi rõ khác biệt được chấp nhận và thêm smoke tests ở production.

---

## 15. Bảo mật và quyền hạn trong dashboard as code

### 15.1. Repository không phải nơi chứa mật khẩu

Dashboard JSON có thể chứa query, title, links và annotations. Trong nhiều tổ chức, chúng vẫn là thông tin nội bộ cần bảo vệ. Tuyệt đối không đưa:
- Grafana API tokens/service account tokens.
- Datasource passwords.
- OAuth client secrets.
- Cloud credentials.
- Database connection strings có mật khẩu.
- Customer payload/PII không được phép.
- Auth headers hoặc session cookies.

Secrets phải được quản lý bằng cơ chế bí mật phù hợp. CI/CD nhận quyền theo môi trường và nguyên tắc least privilege.

### 15.2. Có quyền Git merge không đồng nghĩa có quyền production deploy

Một mô hình an toàn có thể là:
- Developers tạo PR.
- Code owners review.
- CI chạy static checks không cần production secrets.
- Deployment job chỉ chạy trên branch/tag được bảo vệ.
- Environment approval áp dụng cho các thay đổi rủi ro cao.
- Service account deploy chỉ có quyền cần thiết.
- Deploy logs/audit được giữ theo policy.

Không dùng một token admin toàn hệ thống cho mọi bước chỉ vì đơn giản.

### 15.3. Folder permissions và datasource RBAC

Dashboard as code quản lý panels/queries, nhưng:
- Folder/dashboard view/edit permissions là một lớp.
- Datasource query permissions là một lớp.
- Backend/tenant isolation có thể là một lớp khác.
- Explore/log/trace access có thể chịu quy tắc khác.

Một dashboard được provision tự động **không có nghĩa** nó được cấp đúng quyền cho mọi viewer. Cần quản lý quyền bằng cơ chế phù hợp (IaC/API/admin policy) và kiểm thử bằng viewer.

### 15.4. Một query được commit vẫn có thể lộ dữ liệu

Ví dụ một panel Table có LogQL query xuất toàn bộ log lines. Ngay cả khi dashboard JSON được review, một người có quyền xem và backend access có thể nhìn thông tin nhạy cảm trong logs/trace attributes.

Review cần xét **mục đích dữ liệu**, không chỉ xem query có parse được hay không:
- Có PII trong labels/log body không?
- Có tenant khác bị trộn vào query không?
- Có links ra ngoài tổ chức chứa identifiers không?
- Có HTML/Markdown text chứa thông tin cần hạn chế không?
- Có export/snapshot workflow làm mất bảo vệ truy cập không?

### 15.5. Dashboard variables không phải row-level authorization

`$service`, `$tenant` hoặc `$environment` là bộ lọc giao diện/truy vấn. Việc ẩn variable hoặc đặt default là `checkout-api` không đảm bảo người dùng không thể truy vấn service khác, nếu datasource/backend vẫn cho phép.

Đây là một giới hạn cần ghi trong threat model của dashboard dùng chung nhiều team hoặc tenants.

### 15.6. API token rotation và lỗi triển khai

Một pipeline có thể thất bại sau khi rotate token. Cần:
1. Phân biệt lỗi CI deploy với dashboard query error.
2. Kiểm tra service account scope và expiry.
3. Dùng secret manager để rotate theo policy.
4. Không in token ra logs khi debug.
5. Không thay bằng token cá nhân quyền cao.
6. Xác minh quyền sau khi sửa.

### 15.7. Bảo vệ Terraform state và CI artifacts

- State/backend có encryption, access control và locking.
- Test artifacts/screenshots không chứa PII/tokens.
- Logs hạn chế ghi request authorization headers.
- PR từ fork/untrusted source không chạy deployment có secrets.
- Các bản dashboard export có dữ liệu nhúng (nếu có) phải được đánh giá trước khi lưu.

---

## 16. Dashboard code cho metrics, logs và traces

### 16.1. Prometheus: queries là logic vận hành

Dashboard có thể hiển thị:

~~~promql
sum by (service_name) (
  rate(http_requests_total{
    service_name=~"$service",
    environment=~"$environment"
  }[$__rate_interval])
)
~~~

Khi query được commit:
- Reviewer phải biết tên metric/labels.
- Dashboard variable `service` và `environment` phải tồn tại.
- SLI denominator đúng khi tính error ratio.
- Alert threshold/Unit không bị sửa làm sai ý nghĩa.
- Query performance/cardinality hợp lý.
- No data khác zero.

Metric trong ví dụ phụ thuộc instrumentation; không mặc định hệ thống nào cũng có `http_requests_total`.

### 16.2. Loki: selector, log level và dữ liệu nhạy cảm

Ví dụ LogQL:

~~~logql
{service_name="checkout-api", environment="production"} |= "timeout"
~~~

Khi sửa:
- Kiểm tra label names/values thực tế.
- Bảo đảm query không mở rộng tenant hoặc service ngoài chủ đích.
- Xem logs có raw payload nhạy cảm không.
- Kiểm tra time range, stream cardinality, filter performance.
- Kiểm tra data links tới Tempo theo Trace ID.

Một PR chỉ thay `|= "timeout"` thành loại bỏ filter có thể khiến panel trả rất nhiều logs hoặc tiết lộ thông tin không cần thiết. Đó là thay đổi nghiệp vụ và bảo mật, không chỉ chỉnh kỹ thuật.

### 16.3. Tempo: TraceQL và links cần scope

Ví dụ minh họa TraceQL:

~~~traceql
{
  resource.service.name = "checkout-api"
  && resource.deployment.environment.name = "production"
}
~~~

Các attributes và query syntax cần đối chiếu bản Tempo/OTel đang dùng. Khi review:
- Có query đúng Resource/Span scope không?
- Có lọc environment/tenant chính xác không?
- Sampling/retention có ảnh hưởng kết luận không?
- Link từ logs mở trace theo đúng UID và Trace ID không?
- User có được quyền mở trace không?

### 16.4. Data links là một phần của hợp đồng triển khai

Nếu JSON của một panel chứa link sang dashboard chi tiết hoặc Explore, việc thay UID datasource/dashboard có thể làm liên kết hỏng dù biểu đồ metrics vẫn chạy.

Trong CI hoặc staging, test ít nhất một luồng:

~~~text
Application overview
  -> Error rate/p95 latency
  -> Loki log line
  -> Tempo Trace ID
  -> Span details hoặc logs cùng ngữ cảnh
~~~

Các bước test cần giữ service/environment và time range thích hợp, tôn trọng RBAC/tenant.

### 16.5. Variables cho shared dashboards

Khi đưa một dashboard vào template dùng cho nhiều service:
- Có conventions tên biến thống nhất.
- Query interpolation xử lý multi-value/All đúng.
- Variable defaults không vô tình query toàn bộ organization.
- Panel titles/legends phản ánh service đang chọn.
- Datasource references được kiểm tra ở mỗi môi trường.
- Không dùng biến giao diện làm biện pháp access control.

### 16.6. Transformations phải được review như query

Một panel Table có thể join kết quả Prometheus và SQL hoặc nhiều data frames. Khi JSON được sửa:
- Thay join key có thể làm mất hàng.
- Filter rows có thể giấu service lỗi.
- Replace null bằng zero có thể biến No data thành Healthy.
- Reduce method có thể làm sai max/last.
- Field unit có thể chuyển milliseconds thành seconds nhưng query vẫn trả số cũ.

Không đủ chỉ test query response; cần kiểm tra panel output **sau transformations**.

### 16.7. Cross-signal dashboard không làm telemetry tự xuất hiện

Provision dashboard chỉ tạo cấu hình query/hiển thị; nó không tự instrument ứng dụng, scrape Prometheus, ingest Loki logs hay export Tempo spans. Nếu panel rỗng:
- Xác nhận metric/log/trace pipeline.
- Kiểm tra datasource connectivity và credentials.
- Xem labels/Resource attributes.
- Xem sampling/retention.
- Phân biệt missing data với query error.

---

## 17. Alerting, annotations và SLO: những gì dashboard JSON không quản lý đủ

### 17.1. Dashboard không phải alert rule package hoàn chỉnh

Grafana-managed alerting có các tài nguyên và cách provisioning riêng, tùy phiên bản/edition. Không giả định một dashboard JSON hiện đại luôn chứa toàn bộ alert rules hay rằng import một dashboard tự động triển khai alert tương ứng.

Nếu mục tiêu là “observability as code”, cần quyết định thêm:
- Alert rules và contact points/notification policies.
- Datasources.
- Dashboard annotations.
- Folders và permissions.
- SLO definitions/rules.
- Recording rules trên Prometheus-compatible backend.

Các thành phần này có thể cần files/APIs/Terraform/controller riêng.

### 17.2. Giữ đồng nhất ý nghĩa threshold

Nếu dashboard p95 hiển thị critical khi vượt 1000 ms nhưng alert rule báo critical khi vượt 500 ms, người trực ca dễ nhầm. Nên dùng cùng nguồn định nghĩa SLO hoặc review chung các thay đổi.

Cùng ý nghĩa ngưỡng không có nghĩa mọi alert phải bằng threshold panel: alert có evaluation window, pending period và missing-data behavior riêng. Phải ghi rõ sự khác nhau có chủ đích.

### 17.3. Annotations

Annotations giúp đánh dấu deploy, config change, alert hoặc incident. Khi dashboard được triển khai như code:
- Định nghĩa datasource/query annotation cần được review.
- Event data không nhất thiết nằm trong dashboard JSON.
- Link tới deployment/incident record cần ổn định.
- Khi đổi time range hay dashboard UID, marker vẫn cần được truy vấn đúng.

### 17.4. No Data và Error là hai trạng thái riêng

Một dashboard có query rỗng không được mặc định tô Healthy. Alert rule cũng cần xử lý No Data và execution Error theo policy riêng. DaC cần có test cho:
- Có sample = 0 hợp lệ.
- Empty vector/no stream.
- Datasource timeout.
- Partial targets/series.
- Stale data.

### 17.5. Quản lý alerts và dashboard với lifecycle tương thích

Nếu dashboard bị xóa trong khi alert notification hoặc runbook vẫn trỏ tới UID cũ:
- Link có thể hỏng.
- Người trực ca không còn dashboard giải thích alert.
- Hậu kiểm mất đường truy vết.

Vì vậy, deletion hoặc rename dashboard phải review dependencies giữa alerting và dashboards.

---

## 18. Không chỉ triển khai: quan sát chính pipeline triển khai

### 18.1. Cần biết deployment có thành công không

Một job ghi file thành công nhưng dashboard không xuất hiện có thể do:
- JSON/YAML invalid.
- Mount sai path.
- Grafana instance đọc provider khác.
- Sai organization/folder.
- UID conflict.
- Không đủ quyền API/token.
- Controller error hoặc Terraform apply bị chặn.
- Plugin/dashboard schema không tương thích.

Hãy ghi:
- Commit/artifact version.
- Environment/Grafana instance.
- Thời gian deploy.
- Số dashboards dự kiến tạo/cập nhật/xóa.
- Kết quả validation.
- Readback actual UIDs.
- Lỗi và owner xử lý.

### 18.2. Các chỉ số của pipeline

Một đội có thể theo dõi:
- Số lần deploy thành công/thất bại.
- Thời gian từ merge đến production.
- Số dashboards có drift.
- Số lần rollback.
- Tỷ lệ dashboards thiếu owner.
- Tỷ lệ dashboard links/queries smoke test thất bại.
- Số lần thay đổi UID ngoài ý muốn.
- Tuổi của dashboards không được review.

Các chỉ số trên có thể lưu trong CI/release system, không nhất thiết phải tạo thêm telemetry của Grafana.

### 18.3. Phân biệt deploy error với query error

Một pipeline có thể PASS nhưng dashboard panel trả Error vì Prometheus backend đang lỗi. Ngược lại, query thành công trên một dashboard cũ không chứng minh JSON mới đã deploy.

Cần tách:
- **Delivery health:** artifact đã được áp dụng đúng chưa?
- **Datasource health:** query path có hoạt động không?
- **Dashboard quality:** panel có hiển thị/diễn giải chính xác không?
- **User access:** viewer có dùng được không?

### 18.4. Incident response cho lỗi dashboard code

Khi người trực ca phát hiện dashboard sai sau release:
1. Ghi release commit và thời điểm.
2. Đánh giá có ảnh hưởng quyết định vận hành không.
3. So actual vs desired.
4. Kiểm tra datasource và dữ liệu gốc để tránh chẩn đoán nhầm.
5. Chọn rollback hoặc hotfix qua quy trình được ủy quyền.
6. Xác minh panel/links/permissions sau sửa.
7. Ghi bài học và bổ sung regression test.

Không chờ sửa toàn bộ “trang trí” nếu panel critical đang hiển thị sai trạng thái service.

---

## 19. Những sai lầm phổ biến khi triển khai dashboard as code

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ export JSON rồi không có Git review | Vẫn thiếu ownership và audit | PR/code owners/release tags |
| Gọi nhiều deploy mechanisms lên cùng UID | Ghi đè lẫn nhau | Một owner/cơ chế chính mỗi dashboard |
| Đổi UID khi thay title | Link và bookmark hỏng | UID ổn định, title có thể đổi |
| Copy `id` nội bộ từ staging sang production | Nguy cơ conflict hoặc sai update semantics | Dùng UID và export/import theo cơ chế đúng |
| Cho phép UI edit nhưng không đồng bộ Git | Drift, thay đổi bị ghi đè | Quy định UI edit, export PR hoặc khóa edit |
| Dùng `disableDeletion` mà không biết hậu quả | Dashboard mồ côi hoặc xóa ngoài ý muốn | Review deletion và test provider behavior |
| Commit datasource credentials | Lộ bí mật | Secret manager và datasource provisioning riêng |
| Coi UI variable là permission | Vượt scope dữ liệu | Backend/tenant authorization |
| Chỉ test JSON syntax | Query hoặc panel vẫn sai | Staging integration và semantic review |
| Chỉ test trên Admin account | Viewer gặp 403/query denied | Test bằng viewer/tenant identity |
| Chỉ test theme tối | Series/threshold khó đọc ở theme sáng | Light/dark UI test |
| Coi staging PASS là production PASS | Schema/UID/tenant có thể khác | Smoke test production read-only |
| Git revert nhưng không redeploy | Actual state vẫn sai | Pipeline + Grafana readback |
| Trộn “No data” và “0 lỗi” | Kết luận service khỏe giả | Validate missing-data semantics |
| Xóa dashboard mà không xem dependencies | Broken links trong alerts/runbook | UID dependency review và deprecate |

### 19.1. Dashboard as code không tự giảm tải vận hành nếu quy trình quá rườm rà

Nếu mọi thay đổi nhỏ yêu cầu deploy chậm và khó làm, người dùng có thể quay lại sửa UI trực tiếp. Cần thiết kế workflow **vừa an toàn vừa tiện**:
- Có dashboard staging để thử nhanh.
- Có generator/template cho cấu trúc lặp lại.
- Có linter rõ lỗi ngay tại PR.
- Có owner và reviewer theo domain.
- Có đường emergency fix nhưng phải reconcile về Git.
- Có pipeline replay/rollback đáng tin cậy.

### 19.2. Định nghĩa “hoàn thành” là trạng thái được xác minh

Một thay đổi dashboard chỉ nên coi là hoàn tất khi:
- PR được merge.
- Artifact đã triển khai đúng môi trường.
- Dashboard UID/panels/queries được đọc lại từ actual state.
- Smoke tests phù hợp PASS.
- Viewer được phép đọc đúng dữ liệu.
- Release có owner và rollback path.

Không đồng nhất “merge thành công” với “người trực ca đã có dashboard đáng tin”.


---

## 20. Case study 1 — Đổi UID làm hỏng liên kết sự cố

### Bối cảnh

Team `commerce` dùng dashboard `checkout-overview` trong các runbook và alert notifications. Một kỹ sư tái tạo JSON bằng generator; generator gán UID mới mỗi lần build. Sau release, dashboard có title và panels giống bản cũ, nhưng các đường dẫn trong incident tickets mở dashboard cũ hoặc trả lỗi.

### Phát hiện

- So UID trong Git trước/sau.
- So URL và dashboard UID mà Grafana đang dùng.
- Kiểm tra Grafana có tạo dashboard thứ hai không.
- Kiểm tra folder và panel IDs.

### Nguyên nhân gốc

Identity bị tạo như dữ liệu tạm thời thay vì một định danh ổn định có lifecycle.

### Cách sửa

1. Chốt UID canonical `checkout-overview`.
2. Sửa generator dùng UID cố định theo dashboard identity.
3. Xác định và xử lý bản duplicate theo quy trình, không xóa tùy tiện.
4. Kiểm tra dashboard links, panel links, alert URLs và runbook references.
5. Thêm CI kiểm tra UID không đổi ngoài thay đổi được phê duyệt.
6. Deploy staging rồi production, readback UID.

**Bài học:** UID thuộc hợp đồng tương thích của dashboard, không phải chi tiết trang trí.

---

## 21. Case study 2 — Chỉnh UI xong bị provisioning ghi đè

### Bối cảnh

Một on-call sửa một panel `p95 latency` từ đơn vị seconds sang milliseconds ngay trên UI production; UI cho phép save. Vài phút sau khi CI nạp lại file provisioning, panel quay về cấu hình cũ.

### Phát hiện

- So dashboard JSON actual trước/sau sync.
- Kiểm tra provider `allowUiUpdates`.
- Xem CI deployment history và dashboard version history nếu có.
- Kiểm tra source file vẫn đang dùng unit cũ.

### Nguyên nhân gốc

Grafana DB đã nhận UI edit nhưng nguồn file không đổi; provisioning tiếp tục áp dụng desired state cũ.

### Cách sửa

1. Nếu có rủi ro kết luận sai, xử lý theo emergency change policy.
2. Export thay đổi UI vào working branch.
3. Review query/Unit/threshold và test.
4. Merge PR vào Git.
5. Deploy lại từ nguồn đã duyệt.
6. Xác minh unit sau provisioning sync.
7. Quy định UI edits của provisioned dashboard và owner.

**Bài học:** Có thể sửa UI không có nghĩa đã sửa nguồn sự thật.

---

## 22. Case study 3 — Staging PASS, production query nhầm datasource

### Bối cảnh

Dashboard dùng datasource UID `prometheus-main`. Ở staging, UID trỏ tới Prometheus staging. Ở production, UID đó trỏ tới một backend metrics dùng cho platform services, không phải application services. Dashboard vẫn mở nhưng panels rỗng hoặc hiển thị dữ liệu sai phạm vi.

### Phát hiện

- Kiểm tra datasource UID → name/type/URL trong cả hai Grafana instances.
- So organization và tenant.
- Xem query labels thực tế.
- Đối chiếu dashboard variable values.
- Kiểm tra SLI bằng một query mẫu đã biết.

### Nguyên nhân gốc

UID giống nhau không đồng nghĩa semantic datasource giống nhau; mapping giữa môi trường chưa được quản lý.

### Cách sửa

1. Định nghĩa UID contract theo chức năng.
2. Quản lý datasource provisioning riêng theo môi trường.
3. Thêm CI/staging validation cho type và UID.
4. Thêm production smoke test đọc kết quả query trong phạm vi cho phép.
5. Không đổi UID ngẫu nhiên nếu nó được nhiều dashboards dùng.
6. Đảm bảo permissions/tenant routing khớp data scope.

**Bài học:** Mỗi tham chiếu datasource là một dependency cần triển khai và kiểm thử.

---

## 23. Case study 4 — JSON hợp lệ nhưng error ratio sai

### Bối cảnh

Một PR sửa PromQL để hiển thị error ratio. Query parse hợp lệ, panel Stat hiện `0%` và màu xanh sau deploy. Nhưng mẫu số chỉ đếm một phần requests vì label `status_code` được đổi thành `status` trong instrumentation.

### Phát hiện

- So query với raw metrics và labels.
- Kiểm tra request count theo service/instance.
- Tìm absence/missing series.
- So numerator và denominator.
- Kiểm tra `or vector(0)` hoặc null mapping có che rỗng không.

### Nguyên nhân gốc

CI chỉ kiểm tra JSON syntax; không có semantic review hay query data test.

### Cách sửa

1. Bổ sung reviewer hiểu instrumentation.
2. Test với data fixture hoặc staging metrics.
3. Kiểm tra No data, rate window và coverage.
4. Không fallback về zero khi query rỗng mà chưa xác minh.
5. Chỉ deploy sau khi error ratio có đúng ý nghĩa.

**Bài học:** Dashboard as code giúp truy được ai đổi query, nhưng không làm query tự đúng.

---

## 24. Case study 5 — Terraform và file provider ghi đè lẫn nhau

### Bối cảnh

Platform team dùng file provisioning để quản lý `checkout-overview`. Team ứng dụng thêm cùng UID vào Terraform. Một lần apply đổi folder; một lần Grafana file sync lại đưa dashboard về folder cũ. Dashboard lúc đúng lúc sai tùy thứ tự đồng bộ.

### Phát hiện

- Tìm ownership từ release history của dashboard.
- Xem file provisioning provider path.
- Xem Terraform state/plan theo quyền đã cấp.
- So UID/folder và thời điểm sync.
- Xem logs hai deployment mechanisms.

### Nguyên nhân gốc

Không có một chủ thể quản lý chính cho dashboard.

### Cách sửa

1. Dừng thay đổi cạnh tranh.
2. Chọn một cơ chế ownership.
3. Lập migration plan có rollback.
4. Adopt/import hoặc gỡ ownership cũ đúng cách.
5. Kiểm tra dashboard UID/folder/permissions sau chuyển đổi.
6. Ghi owner và cơ chế deployment trong tài liệu.

**Bài học:** Hai nguồn desired state độc lập không làm hệ thống “tự an toàn hơn”; chúng tạo tranh chấp.

---

## 25. Case study 6 — Đổi mount path làm dashboard biến mất

### Bối cảnh

Sau khi thay cấu hình Kubernetes ConfigMap và đường dẫn mount, thư mục dashboard JSON mà provider theo dõi bị rỗng. Provider được cấu hình cho phép xóa dashboard khi file không còn. Một số dashboards biến mất khỏi folder.

### Phát hiện

- Kiểm tra path thực tế trong container.
- Kiểm tra provider YAML và `disableDeletion`.
- Đọc Grafana provisioning logs.
- So danh sách file trong artifact với file trên mount.
- So dashboard UIDs dự kiến và actual.

### Nguyên nhân gốc

Thay đổi môi trường triển khai làm Grafana hiểu file dashboard không còn; chưa có bước review deletion và smoke test về filesystem.

### Cách sửa

1. Khôi phục mount/path theo artifact tốt.
2. Kiểm tra provider behavior trước khi chạy production.
3. Có guard khi số dashboard dự kiến bị xóa tăng đột biến.
4. Review deletion và backup/rollback plan.
5. Không dùng `disableDeletion` như giải pháp duy nhất để che sai mount.
6. Retest restart/reconciliation sau sửa.

**Bài học:** Deletion semantics là một phần của cấu hình DaC, không phải một tùy chọn phụ có thể bỏ qua.

---

## 26. Case study 7 — Lộ token trong cấu hình chia sẻ dashboard

### Bối cảnh

Một script tạo link Explore kèm API token trong query string để đồng nghiệp “mở cho tiện”. Link được commit vào JSON và chia sẻ trong ticket; proxy logs lưu lại URL.

### Rủi ro

Token có thể bị sao chép, lưu trữ hoặc lạm dụng ngoài mục đích. Thu hồi dashboard permission không xóa token đã lộ trong các bản sao.

### Cách sửa

1. Xử lý như secret exposure theo quy trình bảo mật của tổ chức.
2. Thu hồi/rotate token được phép.
3. Loại token khỏi Git/URL và xem lịch sử/artifacts đã xuất.
4. Dùng cơ chế authentication của Grafana/SSO thay cho token trong link.
5. Quản lý CI/deploy secrets qua secret manager.
6. Bổ sung secret scanning trước merge và chính sách về URL.

**Bài học:** Version control làm thay đổi dễ truy vết nhưng cũng khiến secrets bị commit lan rộng và tồn tại lâu.

---

## 27. Case study 8 — Revert Git nhưng không có rollback thực tế

### Bối cảnh

Release R2 đổi một threshold sai. Team tạo PR revert về R1. PR được merge nên mọi người tưởng dashboard đã phục hồi. Tuy nhiên, một deployment job bị lỗi permission; Grafana vẫn hiển thị threshold R2.

### Phát hiện

- Git có revert commit.
- Deployment history báo thất bại.
- Readback actual dashboard JSON vẫn là R2.
- Viewer tiếp tục thấy ngưỡng cũ sai.

### Cách sửa

1. Phân biệt merge, deployment và actual state.
2. Sửa quyền automation theo policy, không dùng token cá nhân.
3. Chạy lại deployment được ủy quyền từ artifact R1.
4. Readback UID/threshold/variables/panels.
5. Test viewer và SLI trong staging/production.
6. Ghi rollback hoàn tất chỉ sau khi actual đã khớp.

**Bài học:** Trạng thái Git không tự động là trạng thái Grafana; rollback cần quan sát xác nhận.


---

## 28. Thực hành A — Đưa một dashboard UI vào Git và file provisioning

**Mục tiêu:** Biến một dashboard ứng dụng đang chỉnh bằng UI thành dashboard được triển khai có kiểm soát ở **staging**, không đụng production.

### Chuẩn bị

- Một Grafana staging mà bạn có quyền quản lý dashboard/provisioning theo policy.
- Một dashboard test có ít nhất request rate và error ratio.
- Datasource Prometheus test đã hoạt động.
- Một repository hoặc nhánh thực hành được phép sửa.
- Quyền xem Grafana logs/deployment outcome.

### Các bước

1. Trên Grafana staging, mở dashboard test và xác minh query hoạt động.
2. Chọn export/download dashboard JSON theo UI phiên bản đang dùng.
3. Ghi rõ title, UID, panel IDs, datasource UID, variables và folder.
4. Lưu JSON vào `dashboards/applications/checkout-overview.json` trong repository thực hành.
5. Xác định các trường môi trường hoặc runtime không cần mang theo, ví dụ DB `id`; chỉ chỉnh khi hiểu import/provisioning schema.
6. Giữ dashboard `uid` ổn định.
7. Tạo provider YAML trỏ tới thư mục chứa JSON, dùng `allowUiUpdates: false` cho bài test ownership.
8. Mount/copy JSON và provider config vào đúng path trong Grafana staging theo hướng dẫn deployment.
9. Kiểm tra Grafana logs xem provider đã load dashboard hay chưa.
10. Mở dashboard theo UID và kiểm tra title/folder/panels.
11. Xác minh request rate có data hoặc thông điệp No data đúng nếu môi trường test không có traffic.
12. Thay panel description trong Git rồi triển khai lại.
13. Xác nhận dashboard cùng UID được cập nhật, không sinh duplicate.
14. Khởi động lại staging theo quy trình và xác nhận dashboard vẫn tái tạo được.
15. Ghi artifact/commit, ảnh chụp không nhạy cảm và kết quả readback.

### Tiêu chí đạt

- Cùng JSON/provider tạo ra dashboard cùng UID qua nhiều lần deploy.
- Không có bản sao ngoài ý muốn.
- Không cần thao tác UI thủ công để khôi phục dashboard trên instance staging mới.
- Datasource không chứa credentials trong dashboard JSON.
- Có thể chỉ ra nguồn sự thật và version của artifact.

---

## 29. Thực hành B — Review một PR thay đổi SLI query

**Mục tiêu:** Thấy rõ DaC kiểm soát thay đổi bằng cách nào, và vì sao lint JSON không đủ.

### Bài toán

PR đề xuất thay đổi error ratio query từ lọc `status=~"5.."` sang một label mới. Cùng PR đổi threshold warning từ 1% lên 3%.

### Các bước

1. Đọc PR description và ticket/incident liên quan.
2. So diff ở dashboard JSON, đặc biệt `targets` và `thresholds`.
3. Xác minh metric/label thực tế trong Prometheus staging.
4. Kiểm tra error count numerator và request count denominator.
5. Kiểm tra interval/rate window và mẫu số không bằng zero.
6. Kiểm tra No data không bị ép thành 0% Healthy.
7. Yêu cầu lý do nghiệp vụ cho threshold 3% nếu không có trong PR.
8. Chạy JSON parse/static lint trong môi trường được phép.
9. Deploy staging từ PR artifact.
10. Xem Stat, Time series, units, variables và tooltip ở light/dark.
11. Kiểm tra ít nhất một giá trị dưới/vượt threshold.
12. Kiểm tra README/owner và rollback plan.
13. Nếu cần, yêu cầu sửa rồi review lại.
14. Ghi kết quả PR review theo checklist.

### Tiêu chí đạt

Reviewer nêu được **ít nhất một câu hỏi về semantics** ngoài việc JSON có cú pháp hợp lệ, và biết cách chứng minh query/threshold thực sự đúng.

---

## 30. Thực hành C — Kiểm tra datasource mapping và cross-signal links

**Mục tiêu:** Triển khai một dashboard ở staging/production test với datasource UIDs được mapping đúng mà không lộ dữ liệu sai phạm vi.

### Chuẩn bị

Hai môi trường test hoặc hai cấu hình mô phỏng:
- Prometheus.
- Loki.
- Tempo.
- Viewer identity có quyền theo từng trường hợp.
- Dataset test không có secrets/PII.

### Các bước

1. Ghi bảng datasource UID/type/tenant theo environment.
2. Xác định chiến lược cùng UID hay mapping riêng giữa môi trường.
3. Kiểm tra dashboard JSON tham chiếu các UID đúng contract.
4. Kiểm tra variable `service` và `environment` có cùng semantics ở các datasource.
5. Deploy staging và kiểm tra panel Prometheus.
6. Từ panel, mở một Loki log được phép.
7. Từ log có Trace ID test, mở Tempo trace.
8. Xác nhận không trỏ nhầm datasource hoặc tenant.
9. Đổi `environment` sang môi trường test khác, kiểm tra kết quả không bị trộn.
10. Test với viewer identity được cấp quyền overview nhưng không có raw trace access.
11. Xác minh dashboard vẫn mở, còn deep link bị chặn đúng policy khi thiếu quyền.
12. Kiểm tra URL không chứa token/secret.
13. Ghi danh sách panels/links đã test.
14. Sửa mapping tại nguồn phù hợp nếu có mismatch.
15. Retest sau fix.

### Tiêu chí đạt

Links truyền đúng time/service/environment, datasource query đúng tenant, và không lẫn ranh giới authorization với filter trong dashboard.

---

## 31. Thực hành D — Phát hiện drift và rollback từ Git

**Mục tiêu:** Diễn tập tình huống thay đổi ngoài luồng và chứng minh rollback thật sự diễn ra.

**Chỉ thực hiện trên staging/test.** Không cố tình làm sai dashboard sản xuất.

### Các bước

1. Deploy dashboard version R1 từ Git.
2. Xác minh UID, title, threshold, datasource và số panel.
3. Lưu commit ID và artifact R1.
4. Theo quy trình cho phép, tạo bản R2 đổi một field visual hoặc threshold test.
5. Deploy R2, xác nhận actual state tương ứng.
6. Tạo một khác biệt ở Grafana test hoặc provider config để mô phỏng drift.
7. Xác định khác biệt bằng readback, bỏ qua metadata runtime không có ý nghĩa.
8. Phân loại drift: UI change, provisioning source conflict hay API update.
9. Chọn quyết định: đưa thay đổi hợp lệ vào PR hoặc khôi phục desired state.
10. Revert commit hoặc triển khai artifact R1 bằng cơ chế đang sở hữu dashboard.
11. Đảm bảo pipeline thực sự chạy và báo deploy thành công.
12. Readback Grafana actual state và so với R1.
13. Mở dashboard bằng viewer test, xác nhận query/Unit/threshold.
14. Kiểm tra dashboard/panel links chưa hỏng.
15. Ghi thời điểm rollback, evidence và nguyên nhân.
16. Dọn tài nguyên test theo policy, không xóa dashboard do team khác sở hữu.

### Tiêu chí đạt

- Phân biệt được desired state và actual state.
- Có bằng chứng drift.
- Có rollback artifact/commit.
- Có **readback sau deploy** xác nhận thực tế, không chỉ PR revert đã merge.
- Không tạo bản duplicate hoặc thay đổi datasource/permissions ngoài phạm vi.

---

## 32. Bài tập tổng hợp — Thiết kế pipeline dashboard as code

### Đề bài

Tổ chức có 15 dashboards Grafana do nhiều teams quản lý. Các vấn đề hiện tại:
- Một số dashboard chỉ tồn tại trên production UI.
- Tên UID và panel IDs không ổn định.
- Staging và production dùng datasource UIDs khác nhau.
- Có Prometheus metrics, Loki logs và Tempo traces.
- Một số links từ alerts tới dashboards đã hỏng.
- Không ai rõ cách rollback khi PR làm query sai.
- SRE cần chỉnh thử nhanh nhưng production phải có approval.

**Yêu cầu học viên:**

1. Đề xuất repository layout.
2. Quy định owner và naming convention.
3. Chọn một cơ chế deploy chính cho mỗi dashboard.
4. Thiết kế PR template và CI checks.
5. Thiết kế pipeline staging/production.
6. Xác định cách quản lý datasource UID/secret/tenant.
7. Nêu cách xử lý dashboards đang tồn tại trên UI.
8. Mô tả cách phát hiện drift.
9. Vẽ runbook rollback.
10. Nêu kế hoạch test links từ metrics → logs → traces.
11. Giải thích cách bảo đảm Viewer không bị cấp Editor.
12. Mô tả migration khi cần xóa/đổi folder dashboard.

### Mẫu kiến trúc trả lời

~~~mermaid
flowchart TD
    UI[Dashboard prototype trên Grafana staging] --> EX[Export JSON vào branch]
    EX --> PR[Pull request và review]
    PR --> CI[Lint + semantic checks]
    CI --> ST[Deploy Grafana staging]
    ST --> SM[Smoke tests UI + query + quyền]
    SM --> AP[Approval theo rủi ro]
    AP --> PD[Deploy artifact vào production]
    PD --> RD[Readback UID/queries/folder]
    RD --> MO[Theo dõi drift và đường rollback]
    MO --> GH[Git history và owner runbook]
~~~

### Tiêu chí chấm

| Tiêu chí | Dấu hiệu đạt |
| --- | --- |
| Nguồn sự thật | Một cơ chế sở hữu chính, Git commit có thể truy vết |
| Tái tạo | Instance staging mới được provision từ code |
| Định danh | UID/panel IDs ổn định, không tạo duplicates |
| Chất lượng | Query/SLI review và smoke test thực tế |
| An toàn | Secrets không ở Git, tenant/RBAC tách khỏi variables |
| Triển khai | Staging → production từ artifact có kiểm soát |
| Quản lý sự cố | Có rollback và readback actual |
| Tương quan | Links Prometheus/Loki/Tempo đúng context |
| Vòng đời | Xóa/đổi folder có review và cập nhật dependencies |
| Vận hành | Có owner, release logs và drift monitoring |

Một giải pháp tốt không nhất thiết dùng Terraform hay operator. Nó phải phù hợp với hạ tầng được phép vận hành và chứng minh được hiệu quả **kiểm soát thay đổi + triển khai có thể lặp lại**.


---

## 33. Câu hỏi tự kiểm tra

### Câu 1 — Bản chất

Dashboard as code là gì, và nó kiểm soát những loại thay đổi nào?

### Câu 2 — Source of truth

Vì sao chỉ export JSON rồi lưu ở một thư mục không đủ để tạo quy trình dashboard as code đáng tin?

### Câu 3 — Git

Git history giúp trả lời những câu hỏi nào về dashboard?

### Câu 4 — UID

`uid` khác `title` ở điểm nào?

### Câu 5 — ID nội bộ

Vì sao không nên coi dashboard `id` là định danh ổn định giữa staging và production?

### Câu 6 — Version

`version` trong dashboard JSON khác `schemaVersion` ra sao?

### Câu 7 — Panel ID

Đổi panel `id` có thể làm hỏng điều gì?

### Câu 8 — JSON validity

Một tệp JSON hợp lệ về cú pháp đã chứng minh dashboard hiển thị đúng chưa?

### Câu 9 — File provisioning

File provider YAML và dashboard JSON có vai trò riêng như thế nào?

### Câu 10 — UI edits

Điều gì xảy ra khi cho phép sửa UI trên dashboard được file provisioning quản lý nhưng không cập nhật Git?

### Câu 11 — allowUiUpdates

`allowUiUpdates: false` thường được dùng để thể hiện chính sách gì?

### Câu 12 — Deletion

Vì sao cần review `disableDeletion` và danh sách dashboard JSON bị xóa?

### Câu 13 — API

Khi dùng Grafana HTTP API để deploy, cần kiểm tra những vấn đề gì ngoài HTTP status thành công?

### Câu 14 — Terraform

Terraform state nên được quản lý thế nào? Terraform plan có đủ chứng minh SLI query đúng không?

### Câu 15 — Ownership

Vì sao không nên dùng đồng thời Terraform và file provisioning làm chủ thể ghi cho cùng dashboard UID?

### Câu 16 — Drift

Desired state và actual state khác nhau là gì? Cho một ví dụ drift.

### Câu 17 — Idempotency

Một pipeline idempotent thể hiện ra sao sau hai lần deploy cùng dashboard?

### Câu 18 — Môi trường

Có thể dùng cùng datasource UID trên hai Grafana instances khác nhau không? Cần điều kiện gì?

### Câu 19 — Variable

`$environment` hoặc `$service` có thay thế quyền truy cập datasource/backend không?

### Câu 20 — Secrets

Vì sao không nên commit datasource password hoặc CI token trong dashboard JSON?

### Câu 21 — CI

`jq empty` kiểm tra được gì và không kiểm tra được gì?

### Câu 22 — Review query

Một PR đổi PromQL error ratio cần review những semantics gì?

### Câu 23 — Staging

Vì sao cần staging smoke test dù PR đã qua syntax lint?

### Câu 24 — Readback

Vì sao job copy JSON thành công chưa chứng minh production Grafana đã cập nhật?

### Câu 25 — Rollback

Git revert có đủ để xác nhận dashboard production đã rollback không?

### Câu 26 — Cross-signal

Tại sao đổi Grafana datasource UID có thể làm hỏng link từ Loki logs sang Tempo traces?

### Câu 27 — No data

Một panel trả empty vector sau deploy nên được coi là Healthy nếu value mapping hiển thị zero không?

### Câu 28 — Alerting

Dashboard JSON có bảo đảm triển khai đầy đủ Grafana-managed alert rules và notification policies không?

### Câu 29 — RBAC

Một dashboard được provision có tự cấp Viewer hoặc datasource permissions cho mọi thành viên không?

### Câu 30 — Definition of done

Khi nào có thể kết luận một thay đổi dashboard as code đã được triển khai thành công?

---

## 34. Đáp án tham khảo

1. Quản lý định nghĩa dashboard như cấu hình có phiên bản và deployment lifecycle; kiểm soát queries, panels, variables, thresholds, links, UID, ownership và history.
2. Vì không có review, validation, deployment mechanism, readback, rollback và owner thì file JSON có thể khác trạng thái thật trên Grafana.
3. Ai sửa, sửa gì, khi nào, diff giữa các phiên bản và commit nào tương ứng release; Git không tự chứng minh query đúng.
4. `uid` là định danh ổn định phục vụ references/URL; `title` là tên hiển thị có thể thay đổi.
5. `id` thường gắn với DB của instance; một dashboard ở môi trường khác có thể có ID số khác.
6. `version` là revision của dashboard trong Grafana; `schemaVersion` chỉ version của định dạng JSON/dashboard model.
7. Bookmarks, direct panel URLs, references và một số link theo panel ID có thể không còn đúng.
8. Chưa. Còn cần schema tương thích, datasource/query hợp lệ, permissions, variables, layout và kiểm thử UI.
9. Provider YAML chỉ nguồn/thư mục và policy sync; JSON mô tả dashboard/panels/queries.
10. Dễ xuất hiện drift; lần file sync hoặc deploy sau có thể ghi đè UI changes.
11. Mọi thay đổi chính thức phải đi qua nguồn file/review/deploy thay vì lưu trực tiếp trong UI.
12. Xóa file có thể dẫn tới Grafana xóa dashboard hoặc để dashboard mồ côi tùy policy; ảnh hưởng URL và incident runbooks.
13. API version/schema, authentication, folder/UID, conflict/overwrite semantics, readback actual, query smoke test, permissions và lỗi retry.
14. State cần backend bảo vệ, quyền, encryption/locking theo policy. Plan cho biết resource diff chứ không kiểm tra SLI semantics/runtime.
15. Hai controllers có desired state riêng có thể ghi đè lẫn nhau; cần một owner và migration plan nếu đổi cơ chế.
16. Desired là cấu hình được phê duyệt trong Git/artifact; actual là cái Grafana dùng. Ví dụ Git threshold 500 ms nhưng actual 900 ms.
17. Hai lần deploy cùng artifact giữ cùng dashboard UID/panels, không tạo duplicate và không thay đổi config không cần thiết.
18. Có, nếu từng instance provision UID đó trỏ đúng datasource role/tenant/environment của mình; kiểm tra backend mapping và quyền.
19. Không. Variables là filters UX/query; authorization phải ở Grafana/datasource/backend hoặc tenant isolation theo policy.
20. Vì Git và CI artifacts/logs có thể được đọc/sao chép lâu dài; secrets phải dùng secret manager/automation identity hạn quyền.
21. Kiểm tra JSON parse được. Không chứng minh Grafana schema, PromQL/LogQL/TraceQL, thresholds, UX, datasource access hoặc data correctness.
22. Metric/label schema, numerator/denominator, rate window, sample coverage, service/environment scope, No data behavior và performance.
23. Vì chỉ Grafana/datasource thực mới xác nhận việc nạp dashboard, plugin/options, variable interpolation, links và quyền truy cập.
24. Artifact có thể chưa tới container đúng path, provider không nạp, API/token lỗi hoặc Grafana vẫn dùng bản cũ; cần readback actual.
25. Không. Revert phải được deploy qua owner mechanism, readback xác nhận actual và smoke test.
26. Logs-to-traces/data links tham chiếu datasource UID, Trace ID và tenant; thay UID sai có thể mở nhầm nguồn hoặc trả Access denied/No data.
27. Không. Empty vector không phải zero sample; phải phân biệt No data/Unknown với giá trị bằng zero có thật.
28. Không. Alert rules/notification policies có lifecycle và provisioning riêng, tùy Grafana version/edition.
29. Không. Folder/dashboard RBAC và datasource/backend/tenant permissions cần quản lý và test riêng.
30. Khi PR được review/merge, artifact được triển khai vào đúng môi trường, Grafana actual state được readback, panels/links/SLI/permissions smoke tests đạt và có rollback path/owner.


---

## 35. Checklist trước khi áp dụng dashboard as code

### A. Nguồn sự thật và quyền sở hữu

- [ ] Dashboard có owner/team rõ ràng.
- [ ] Dashboard UID ổn định và tuân theo convention.
- [ ] File JSON có path rõ trong repository.
- [ ] Có một mechanism deploy chính (file, API, Terraform hoặc controller).
- [ ] Không có hai nguồn desired state cạnh tranh cùng UID.
- [ ] Có code owners/reviewers cho changes quan trọng.
- [ ] Có mô tả mục đích dashboard và các SLI.
- [ ] Có hướng dẫn emergency change và reconcile về Git.
- [ ] Không coi UI version history là nguồn sự thật duy nhất.

### B. Dashboard JSON và data semantics

- [ ] JSON parse hợp lệ và tương thích Grafana version đích.
- [ ] `uid` không đổi ngoài mục đích migration được duyệt.
- [ ] `id` runtime không được dùng làm định danh cross-environment.
- [ ] `version` và `schemaVersion` được hiểu đúng.
- [ ] Panel IDs/links không bị thay ngẫu nhiên.
- [ ] Panel titles, display names và units có nghĩa.
- [ ] PromQL/LogQL/TraceQL được review với dữ liệu và labels thực.
- [ ] Error ratio, latency quantiles và thresholds đúng semantics.
- [ ] Variables/multi-value/All interpolation được kiểm tra.
- [ ] Transformations không che lỗi hoặc thay null thành zero sai.
- [ ] No data/Query error/Partial/Stale có ý nghĩa rõ.
- [ ] Grafana dashboard/panel links giữ đúng context.
- [ ] Có kiểm tra light/dark và viewport khi dashboard quan trọng.

### C. File provisioning hoặc API/IaC

- [ ] Provider YAML đúng format và đúng path.
- [ ] Dashboard JSON xuất hiện ở path thực trong Grafana container/server.
- [ ] Process có quyền đọc file.
- [ ] `allowUiUpdates` được chọn theo chính sách ownership.
- [ ] `disableDeletion` và tác động xóa file đã được review.
- [ ] Reload/polling behavior được kiểm tra theo môi trường.
- [ ] API endpoint/payload tương thích phiên bản đích nếu dùng API.
- [ ] API service account có quyền tối thiểu.
- [ ] Terraform/provider state được bảo vệ nếu dùng Terraform.
- [ ] Controller/CRD có owner và không conflict nếu dùng GitOps.
- [ ] Deploy lại artifact không tạo dashboard duplicate.

### D. Datasource và bảo mật

- [ ] Datasource UID mapping đúng staging/production.
- [ ] Prometheus/Loki/Tempo datasource types đúng.
- [ ] Các environment/tenant không bị trộn dữ liệu.
- [ ] Không chứa passwords/tokens/PII trong Git dashboard JSON.
- [ ] CI secrets quản lý riêng, không xuất hiện trong PR logs.
- [ ] Quyền folder/dashboard tách khỏi datasource query access.
- [ ] Viewers được kiểm tra bằng tài khoản tương đương người thật.
- [ ] Dashboard variable không được coi là data authorization.
- [ ] Log/trace panels được rà soát về dữ liệu nhạy cảm.
- [ ] Links tới Explore/Tempo không truyền secrets qua URL.

### E. CI/CD và chấp nhận triển khai

- [ ] Có syntax/format/schema/convention validation.
- [ ] PR mô tả lý do, impact, test và rollback plan.
- [ ] Reviewer nắm query/threshold semantics.
- [ ] Artifact được build từ commit đã duyệt.
- [ ] Staging smoke tests đạt.
- [ ] Production deploy dùng đúng artifact và mapping đã xác định.
- [ ] Deployment logs ghi version/environment/time.
- [ ] Readback xác nhận UID/folder/panels/query quan trọng.
- [ ] Không phát hiện missing datasource/Query error bất thường.
- [ ] Links từ metrics → logs → traces đã được thử.
- [ ] Alert/runbook dependencies không bị phá.
- [ ] Có owner và cách báo lỗi dashboard sau deploy.

### F. Drift, deletion và rollback

- [ ] Actual state có thể đối chiếu với desired state.
- [ ] So sánh semantic JSON tránh noise do runtime metadata.
- [ ] UI hotfix có đường đưa ngược về Git.
- [ ] Dashboard deletion/UID rename có approval.
- [ ] Có artifact/version đã biết tốt để khôi phục.
- [ ] Đã tập diễn rollback trên staging.
- [ ] Git revert đi kèm deployment và readback, không chỉ merge.
- [ ] Có smoke tests sau rollback.
- [ ] Có bước xác minh viewer và dashboard links sau rollback.
- [ ] Mọi thay đổi có owner, ticket hoặc release record khi policy yêu cầu.

---

## 36. Tổng kết và tài liệu tham khảo

### 36.1. Dashboard as code tạo ra giá trị gì?

Trong Grafana, Dashboard as Code mang lại ba lợi ích cốt lõi:

**1. Kiểm soát thay đổi**
- Định nghĩa dashboard có version trong Git.
- Query/threshold/variable changes được review theo ý nghĩa nghiệp vụ.
- UID, panel IDs và dependencies có thể theo dõi.
- Changes trái luồng được phát hiện bằng drift management.

**2. Triển khai lặp lại**
- File provisioning, API, Terraform hoặc GitOps đưa desired state vào Grafana.
- CI kiểm tra tĩnh trước khi deploy.
- Staging smoke tests giảm rủi ro production.
- Readback actual state giúp biết dashboard nào đang chạy.
- Một artifact có thể dùng lại và rollback theo quy trình.

**3. Vận hành an toàn**
- Mỗi dashboard có owner và nguồn sự thật.
- Datasource, tenant, folder permissions và secrets được quản lý đúng tầng.
- Metrics, logs, traces và links vẫn hoạt động sau thay đổi.
- No data, query error và sự khác biệt schema/permissions được test.
- Khi dashboard sai, nhóm có thể biết release nào gây lỗi và khôi phục bản đã duyệt.

### 36.2. Công thức triển khai thực tế

~~~text
Prototype trong UI/Explore
  ↓
Export hoặc generate JSON hợp lệ
  ↓
Ổn định UID, panel IDs, datasource references
  ↓
Commit Git + PR + reviewers
  ↓
Static/semantic/security checks
  ↓
Deploy Grafana staging
  ↓
Smoke test queries, variables, permissions, links, UI
  ↓
Approval theo rủi ro
  ↓
Deploy production từ artifact đã duyệt
  ↓
Readback actual Grafana dashboard
  ↓
Monitoring + drift check + rollback/runbook
~~~

### 36.3. Những điều dashboard as code không tự làm

- Không tự thu thập metrics, logs hay traces.
- Không tự sửa PromQL/LogQL/TraceQL sai semantics.
- Không tự bảo đảm mọi viewer có quyền và mọi data source tenant đúng.
- Không tự xóa dữ liệu nhạy cảm trong exports/snapshots.
- Không tự biến Git revert thành rollback đã triển khai.
- Không thay thế quy trình alerting/datasource provisioning nếu các tài nguyên đó được quản lý riêng.
- Không đảm bảo cùng JSON sẽ render hệt nhau khi Grafana/plugin version khác nhau.

### 36.4. Tài liệu tham khảo

Các liên kết sau là điểm bắt đầu để đọc tài liệu chính thức. **Kiểm tra Grafana version, API generation, edition và provider version đang sử dụng**, vì chi tiết schema/menu và cách quản lý tài nguyên có thể thay đổi:

- [Grafana — Provision Grafana (dashboards and data sources)](https://grafana.com/docs/grafana/latest/administration/provisioning/)
- [Grafana — Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/#dashboards)
- [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/)
- [Grafana — Dashboard HTTP API](https://grafana.com/docs/grafana/latest/developers/http_api/dashboard/)
- [Grafana — Manage dashboards](https://grafana.com/docs/grafana/latest/dashboards/manage-dashboards/)
- [Grafana — Import dashboards](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/import-dashboards/)
- [Grafana — Dashboard permissions](https://grafana.com/docs/grafana/latest/dashboards/manage-dashboards/manage-dashboard-permissions/)
- [Grafana — Roles and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/)
- [Grafana — Standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Grafana — Alerting provisioning](https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/)
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/)
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/)
- [Grafana Terraform provider — Dashboard resource](https://registry.terraform.io/providers/grafana/grafana/latest/docs/resources/dashboard)
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)

### 36.5. Thông điệp kết thúc

Dashboard as code không có nghĩa “đưa càng nhiều JSON vào Git càng tốt”. Giá trị thực là một vòng phản hồi đáng tin:

**Ai đề xuất? → Thay đổi gì và vì sao? → Ai kiểm tra? → Đã thử ở đâu? → Bản nào thực sự được triển khai? → Người trực ca có dùng được không? → Nếu lỗi thì quay lại trạng thái nào?**

Trả lời được chuỗi câu hỏi đó là dấu hiệu một dashboard Grafana đã chuyển từ cấu hình thủ công sang tài sản vận hành có thể quản lý, tái tạo và kiểm soát thay đổi.


