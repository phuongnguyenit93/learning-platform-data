# Phân biệt tài nguyên được quản lý bằng mã với bản sửa trực tiếp trên UI

Trong một ca trực sự cố, kỹ sư nhìn thấy panel `Checkout 5xx error ratio` không còn đúng bộ lọc production. Họ mở **Edit**, sửa PromQL rồi nhấn Save. Dashboard hoạt động trở lại. Hôm sau, sau một lần triển khai, panel lại quay về truy vấn cũ. Người trực nghĩ Grafana “tự mất thay đổi”; đội nền tảng lại nghĩ dashboard đã được quản lý bằng Git nên không ai được chỉnh trực tiếp. Vấn đề ở đây không phải màu biểu đồ hay cú pháp PromQL, mà là **ai sở hữu trạng thái mong muốn của dashboard**.

Với **dashboard được quản lý bằng mã** (*dashboards as code*), trạng thái mong muốn thường nằm trong Git, file JSON, Terraform, tài nguyên Kubernetes hoặc một cơ chế đồng bộ được cấu hình. Grafana UI là nơi hiển thị và có thể cho phép thử/chỉnh, nhưng **không nhất thiết là nơi lưu thay đổi bền vững**. Với dashboard được quản lý trực tiếp trên UI, bản lưu trong Grafana có thể là nguồn chính. Hai cách làm đều hữu ích, nhưng cần hiểu chính xác đường đi của thay đổi để tránh mất công sức hoặc vô tình ghi đè cấu hình sản xuất.

Bài thuộc chương **Dashboard bằng mã** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích, cùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning trong điều tra sự cố. Trọng tâm ở đây là **phân biệt tài nguyên được quản lý bằng mã với bản sửa trực tiếp trên UI**, xác định nguồn chân lý (*source of truth*) và lựa chọn quy trình cập nhật phù hợp.

Sau bài này, người học có thể:

- Giải thích sự khác nhau giữa **trạng thái mong muốn** trong mã và **trạng thái đang chạy** trong Grafana.
- Nhận biết file provisioning, Terraform, Grafana Operator, Git-driven workflows và dashboard chỉnh trực tiếp bằng UI/API.
- Hiểu vai trò của `allowUiUpdates`, vòng đồng bộ, drift và cơ chế ghi đè thay đổi.
- Phân biệt **được phép Edit**, **được phép Save** và **thay đổi sẽ tồn tại sau lần reconcile/deploy tiếp theo**.
- Quyết định khi nào có thể sửa UI trực tiếp, khi nào phải cập nhật Git/source file và chạy review/deploy.
- Đưa một thay đổi UI hữu ích trở lại mã nguồn có kiểm soát, kiểm tra diff và bí mật dữ liệu.
- Bảo vệ UID, datasource mapping, variables, alerts, permissions và liên kết Prometheus–Loki–Tempo qua nhiều môi trường.
- Xử lý tình huống “dashboard tự quay lại bản cũ” bằng bằng chứng, không suy đoán.
- Thực hiện lab an toàn và biết cách bàn giao bằng chứng trạng thái, commit, UID và kết quả xác minh.

## 1. Hai nơi cần phân biệt: source of truth và runtime

### 1.1. Source of truth là gì?

**Source of truth** là nơi nhóm quy định phiên bản cấu hình được xem là có thẩm quyền. Ví dụ:

- Dashboard JSON trong repository Git.
- Terraform configuration định nghĩa `grafana_dashboard` và các tài nguyên liên quan.
- Một Kubernetes Custom Resource được Grafana Operator quản lý.
- File JSON trên host/container được Grafana file provisioning đọc.
- Chính Grafana database, nếu dashboard được tạo và duy trì chủ yếu qua UI.

Điều quan trọng: **Git không tự nhiên là source of truth** chỉ vì có một file JSON được backup. Phải có quy trình hoặc controller thực sự dùng file đó để cập nhật môi trường đích. Nếu repo chỉ chứa bản sao cũ và người dùng liên tục sửa UI, ownership vẫn chưa được thiết lập rõ.

### 1.2. Runtime state là gì?

**Runtime state** là cấu hình và dữ liệu Grafana đang sử dụng tại thời điểm người dùng mở dashboard. Nó có thể bao gồm:

- Dashboard JSON đã lưu trong Grafana.
- Version và UID của dashboard.
- Folder và permissions.
- Datasource references, variables và transformations.
- Thời gian, biến hoặc panel được chọn **tạm thời** ở browser.

Các trạng thái này không hoàn toàn giống nhau. Chẳng hạn việc chọn `service=checkout` và `Last 1 hour` trên toolbar **không tự thay đổi dashboard JSON được lưu**. Một panel edit rồi Save lại có thể đổi tài nguyên, nhưng hiệu lực lâu dài tùy cách dashboard được quản trị.

### 1.3. Trạng thái mong muốn và cơ chế đồng bộ

```mermaid
flowchart LR
  A["Git / JSON / Terraform / Kubernetes CR"] --> B["Review và deploy"]
  B --> C["Provisioner / Provider / Controller"]
  C --> D["Grafana dashboard đang chạy"]
  E["UI Edit / Save"] --> D
  D -. "Drift nếu thay đổi không được đưa lại mã nguồn" .-> A
  C -. "Apply/reconcile sau này có thể thay đổi runtime" .-> D
```

Đây là sơ đồ khái niệm, không phải mọi workflow đều có controller chạy liên tục. File provisioning, Terraform, Git sync và Grafana Operator **khác nhau** về thời điểm và cách áp dụng thay đổi, nhưng đều có thể đặt mã/cấu hình làm nguồn trạng thái mong muốn.

### 1.4. Một bảng phân biệt căn bản

| Câu hỏi | Dashboard quản lý chủ yếu trên UI | Dashboard quản lý bằng mã |
| --- | --- | --- |
| Nguồn chính | Bản lưu trong Grafana | Git/file/Terraform/CR hoặc nguồn đã định nghĩa |
| Cách sửa thông thường | Edit → Save với quyền phù hợp | Sửa source → review → apply/sync |
| Quản lý phiên bản | Dashboard history hoặc cơ chế backup | Commit, pull request, version/release |
| Khả năng tái tạo | Phụ thuộc export, backup và cấu hình ngoài | Có thể tái tạo nếu source và dependencies được quản trị đủ |
| Khi deploy lại | Thường giữ bản DB nếu không có công cụ ghi đè | Có thể áp lại cấu hình theo source |
| Vai trò UI | Nơi xem, chỉnh và lưu | Nơi xem, thử, có thể chỉnh nhưng không luôn có quyền lưu bền |
| Rủi ro phổ biến | Thay đổi khó review/khôi phục, cấu hình lệch giữa môi trường | UI edits bị chặn hoặc mất khi apply; drift nếu quy trình không rõ |

Không coi hai cột là hai chế độ cố định mà Grafana luôn tự phân loại chính xác. Nhiều tổ chức có **quy trình lai**: chỉnh thử UI trên môi trường dev, sau đó export/diff và commit vào source.

### 1.5. Ba câu hỏi trước khi thay đổi

Trước khi bấm Edit ở bất kỳ dashboard production nào:

1. **Ai sở hữu dashboard này?** Team và repo/provider nào?
2. **Nếu tôi nhấn Save, nó được lưu ở đâu?** Grafana DB, file trong Git hay một nhánh đang chờ review?
3. **Điều gì xảy ra sau deploy/reconcile tiếp theo?** Thay đổi được giữ, bị ghi đè, hay tạo một yêu cầu review?

Nếu chưa trả lời được, nên điều tra ownership trước thay vì coi Save trong UI là bản cập nhật cuối cùng.

## 2. Các mô hình quản lý dashboard phổ biến

### 2.1. Tạo và chỉnh trực tiếp trên UI

Workflow cơ bản:

```text
Grafana UI → Edit panel/dashboard → Save → Grafana persisted state
```

Ưu điểm là phản hồi nhanh, thuận tiện khi tạo panel, chỉnh visualization, thử PromQL/LogQL/TraceQL và xây prototyping. Hạn chế là nếu không có backup/export/version control, việc review, tái hiện cấu hình và thống nhất staging/production dễ phụ thuộc vào thao tác thủ công.

**Cần phân biệt:** dashboard được lưu qua UI vẫn có thể được export hoặc quản trị API; điều đó chưa đủ để kết luận nó được **chủ động quản lý bằng mã**.

### 2.2. File provisioning của Grafana

Workflow:

```text
Git → deployment copies dashboard JSON → provider file scans directory
    → Grafana loads/updates provisioned dashboard
```

Grafana đọc dashboard JSON từ một thư mục qua cấu hình provisioning. File là nơi mong muốn trong mô hình này. Các thiết lập như `allowUiUpdates` ảnh hưởng khả năng Save ở UI, nhưng **UI Save không tự ghi ngược về file JSON** của provider.

File provisioning phù hợp với dashboard chuẩn áp dụng nhiều môi trường, hoặc khi team muốn vận hành thông qua deployment manifests và Git.

### 2.3. Terraform provider cho Grafana

Workflow thường là:

```text
Terraform config → plan/review → apply → Grafana API/state
```

Terraform quản lý tài nguyên theo cấu hình và state của nó. Một dashboard có thể vẫn chỉnh được trong UI tùy Grafana permissions, nhưng một lần `terraform plan/apply` sau đó có thể phát hiện hoặc xử lý drift theo cấu hình và hành vi provider.

**Không khẳng định mọi sửa UI sẽ bị revert ngay lập tức.** Terraform không đồng nghĩa có một vòng kiểm tra liên tục; lịch CI, Terraform state, refresh, lifecycle settings và thao tác apply mới quyết định thời điểm cập nhật.

### 2.4. Grafana Operator và Kubernetes resources

Trong môi trường Kubernetes, Grafana Operator có thể quản lý dashboards/datasources qua custom resources và một vòng reconcile. Chỉnh UI có thể tạo **drift** so với tài nguyên Kubernetes; controller có thể điều chỉnh runtime về trạng thái khai báo tùy controller/version/policy.

Đây là mô hình controller-driven, khác với việc chạy Terraform thủ công và khác file provisioning trực tiếp trong Grafana.

### 2.5. Git-backed/Git Sync workflows

Một số phiên bản/cấu hình Grafana hỗ trợ tích hợp Git hoặc các workflow đồng bộ dashboard với repository. Cách tạo pull request, nhánh và quyền chỉnh UI có thể khác theo phiên bản, edition và tính năng được bật.

Không mặc định **mọi Grafana đều có Git Sync**, cũng không mặc định thay đổi trên UI luôn mất. Phải kiểm tra liệu UI có đang ghi vào Git, một branch, hoặc chỉ trạng thái runtime; đọc quy trình chính thức của deployment.

### 2.6. API hoặc scripts không nhất thiết là mã có quyền kiểm soát

Một script gọi Grafana API để tạo dashboard là **automation**, nhưng nếu source file không được review/giữ ổn định và không có quy trình tái triển khai, đó có thể chỉ là một thao tác chỉnh sửa tự động.

Định nghĩa quản lý bằng mã nên bao gồm:

- Cấu hình version-controlled.
- Ownership và quy trình review.
- Cách triển khai có thể lặp lại.
- Cơ chế biết runtime có lệch source hay không.
- Kế hoạch rollback và quản lý dependencies.

### 2.7. So sánh nhịp đồng bộ

| Mô hình | Khi nào runtime được cập nhật? | Rủi ro khi Save bằng UI |
| --- | --- | --- |
| UI-only | Khi người dùng có quyền lưu | Có thể khó tái hiện/review về sau |
| File provisioning | Khi provisioner phát hiện/đọc thay đổi file theo cấu hình | UI Save có thể bị cấm; nếu được phép, không ghi ngược file và có thể bị ghi đè |
| Terraform | Khi apply/automation chạy | Drift; apply tiếp theo có thể đưa runtime về cấu hình mong muốn |
| Operator | Theo vòng reconcile của controller | Drift bị reconcile, tùy policy/version |
| Git Sync/Git workflow | Theo hành vi đồng bộ và cách UI tích hợp Git | Có thể cần PR/commit; không suy đoán |
| API ad hoc | Khi script/API được gọi | Có thể ghi đè manual; không có bảo đảm source of truth |

Điểm cần nhớ: **"dashboard có thể chỉnh trong UI" không trả lời "dashboard có nên chỉnh trong UI không"**.

## 3. File provisioning: ví dụ trọng tâm và giới hạn của UI Save

### 3.1. Provider khai báo nguồn file

Giả sử đội SRE giữ dashboard checkout trong Git và deployment đưa JSON vào `/var/lib/grafana/dashboards/services`. Một provider file provisioning có thể trông như sau:

```yaml
apiVersion: 1

providers:
  - name: application-services
    orgId: 1
    folder: Application Services
    folderUid: application-services
    type: file
    disableDeletion: false
    updateIntervalSeconds: 30
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards/services
      foldersFromFilesStructure: false
```

Đây là ví dụ minh họa, cần đối chiếu Grafana version đang triển khai. File provider được đặt tại **đường dẫn provisioning phù hợp của Grafana instance**; `options.path` là thư mục mà **tiến trình Grafana nhìn thấy**, không nhất thiết là đường dẫn Git trên máy kỹ sư. Với container/Kubernetes, cần bảo đảm file được mount/copy đúng và có quyền đọc.

Ý nghĩa của các trường quan trọng:

| Trường | Ý nghĩa |
| --- | --- |
| `name` | Tên provider provisioning |
| `orgId` | Organization được áp dụng |
| `folder` / `folderUid` | Folder đích; dùng UID ổn định khi cấu hình hỗ trợ |
| `type: file` | Nguồn là tập JSON files |
| `updateIntervalSeconds` | Khoảng Grafana kiểm tra cập nhật theo cơ chế của phiên bản |
| `allowUiUpdates: false` | Không cho lưu sửa dashboard được provision theo UI trong mô hình thông thường |
| `disableDeletion: false` | Khi file được quản lý bị xóa khỏi nguồn, có thể xóa dashboard tương ứng trong Grafana theo logic provisioning |
| `options.path` | Đường dẫn đọc file JSON thực tế |
| `foldersFromFilesStructure` | Cách tổ chức folder từ cấu trúc file khi bật |

**Lưu ý:** `disableDeletion: false` có thể dẫn tới xóa dashboard khi file biến mất. Xóa/di chuyển file nguồn không phải cách “ẩn tạm” an toàn nếu không hiểu retention và deletion policy. Khi cleanup Git, cần review ảnh hưởng với dashboards đang chạy và links dùng UID cũ.

### 3.2. Dashboard JSON là nội dung được triển khai

Một fragment JSON minh họa dashboard:

```json
{
  "uid": "checkout-health",
  "title": "Checkout Service Health",
  "tags": ["observability", "checkout", "service-health"],
  "timezone": "browser",
  "refresh": "30s",
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "panels": []
}
```

Đoạn trên giúp minh họa `uid`, `title`, thời gian mặc định và cấu trúc panels; **không phải mẫu dashboard JSON hoàn chỉnh để deploy ngay**. Dashboard thực tế cần thêm panels, targets, field config, variables, dashboard schema và datasource references tương thích Grafana version. `panels: []` ở đây nghĩa là chưa có panel.

Khi team thêm một panel Prometheus vào UI, phần query và visualization options sẽ thay đổi trong JSON mà Grafana sử dụng. Nhưng nếu file nguồn trong Git vẫn chứa phiên bản cũ, một lần provisioning cập nhật từ file có thể bỏ thay đổi đó.

### 3.3. `allowUiUpdates: false` — UI không phải kênh ghi

Trong mô hình file provisioning với `allowUiUpdates: false` (giá trị mặc định thường là false), Grafana sẽ không cho lưu những sửa đổi UI của dashboard provisioned theo cách thông thường. Người dùng có thể thử chỉnh/quan sát trên UI tùy phiên bản và quyền, nhưng khi Save, Grafana báo dashboard được provisioned hoặc không cho ghi thay đổi.

Hướng xử lý:

1. Xác định file JSON đang sở hữu dashboard.
2. Sửa file nguồn trong repo phù hợp.
3. Review thay đổi.
4. Deploy file đến đường dẫn provider.
5. Xác minh Grafana đã đọc phiên bản mới và panels hoạt động.

**Không khắc phục bằng cách tắt provisioning hoặc nâng quyền Editor** chỉ để ép một sửa chữa UI qua production. Điều đó có thể phá hợp đồng quản lý cấu hình của team.

### 3.4. `allowUiUpdates: true` — lưu UI có thể được, nhưng không bền theo source

Nếu provider đặt:

```yaml
allowUiUpdates: true
```

người có đủ quyền có thể Save những sửa đổi trong Grafana UI đối với dashboard provisioned. Nhưng **Grafana không tự ghi các sửa đổi UI vào file nguồn provisioning**. Bởi vậy:

- Sau UI Save, dashboard runtime có thể khác file Git/JSON.
- Một cập nhật provisioning sau này có thể ghi đè thay đổi UI.
- Không thể lấy UI Save làm bằng chứng rằng pull request hoặc source file đã được cập nhật.
- Muốn giữ thay đổi lâu dài phải export/cập nhật source theo quy trình và deploy lại.

**Quan trọng:** không khẳng định thay đổi UI “bị xóa sau đúng 30 giây”. Thời điểm và điều kiện provisioner áp lại phụ thuộc thay đổi của file, scan/polling, version và cách deployment cập nhật. Rủi ro cốt lõi là **hai nguồn đang bất đồng**, trong đó file được quản lý vẫn là nguồn có thẩm quyền của workflow.

### 3.5. `disableDeletion` và `allowUiUpdates` không giải quyết cùng vấn đề

| Thuộc tính | Kiểm soát điều gì? | Không làm gì? |
| --- | --- | --- |
| `allowUiUpdates` | Cho/không cho lưu UI edits của dashboard provisioned | Không đồng bộ UI edits trở lại Git/file |
| `disableDeletion` | Cách xử lý khi file dashboard được quản lý bị xóa khỏi nguồn | Không tạo quyền Edit, không khóa quyền query datasource |
| `updateIntervalSeconds` | Nhịp kiểm tra nguồn file của provider | Không biến dashboard thành Git-integrated PR workflow |

Không đổi một flag chỉ vì tên nó nghe gần với mục tiêu. Chẳng hạn đặt `disableDeletion: true` không làm UI edits trở thành source of truth.

### 3.6. JSON `version` và bản source không tương đương lịch sử Git

Grafana dashboard JSON có thể có thuộc tính `version` và hệ thống cũng có dashboard version history. Giá trị này **không thay thế commit hash** hoặc thay đổi đã review. Với file provisioning, Grafana có thể cập nhật database dashboard từ file ngay cả khi field version trong JSON không lớn hơn version runtime, tùy cơ chế/version.

Do đó, không dựa duy nhất vào dashboard `version` để đoán source nào đang thắng. Hãy kiểm tra Git commit, file được mount, provider và trạng thái Grafana sau apply.

### 3.7. Provider được cấu hình nhưng file chưa đến đúng thư mục

Một tình huống rất thường gặp:

```text
Developer modified:
  repository/dashboards/checkout-health.json

Grafana reads:
  /var/lib/grafana/dashboards/services/checkout-health.json

Deployment step:
  chưa chạy hoặc mount sai path
```

Git có file mới chưa đủ chứng minh Grafana đã áp dụng. Cần xác minh:

- CI/CD đã deploy artifact đúng môi trường.
- File tới container/host và `options.path` phù hợp.
- Grafana có quyền đọc file.
- Provider nhận file với JSON hợp lệ.
- UID/folder và panel sau deploy đúng mong đợi.

Đừng chỉnh trực tiếp file nằm trong container production để “sửa nhanh” rồi quên Git: image/volume/redeploy có thể làm mất bản sửa đó.

## 4. Phân biệt các loại thay đổi trên UI

### 4.1. Thay đổi trạng thái xem không phải sửa dashboard

Một số thao tác người dùng thường thực hiện:

- Chọn `environment=production` và `service=checkout`.
- Đổi time picker từ Last 6 hours sang Last 15 minutes.
- Mở/đóng rows, hover vào một Time series, thay tooltip selection.
- Tạm ẩn một series trong legend.
- Mở Explore từ panel để điều tra.

Những thao tác này chủ yếu ảnh hưởng **trạng thái xem trong browser/session**. Chúng không mặc nhiên cập nhật file JSON trong Git hoặc persisted dashboard definition. Muốn người khác tái hiện context, có thể dùng link chứa `from`, `to` và `var-*`; không nhất thiết cần PR.

### 4.2. Những thao tác thay đổi định nghĩa dashboard

Ngược lại, các thao tác sau thường là thay đổi tài nguyên:

- Sửa PromQL query hoặc datasource UID của một panel.
- Thêm/xóa panel, đổi visualization, transformations hoặc field overrides.
- Tạo/đổi template variables mặc định hay query options.
- Đổi dashboard title, UID, tags hoặc default time range.
- Đổi panel data links, dashboard links, annotations.
- Thay đổi grid layout, repeat panels/rows hoặc mô tả panel.

Với dashboard được quản lý bằng mã, những thay đổi cần đi vào **source** đúng quy trình. Với dashboard UI-managed, Save có thể là thao tác chính nhưng nên có audit/versioning/backup.

### 4.3. Save trong UI có thể rơi vào ba trường hợp

| Trường hợp | Hiện tượng | Kết luận |
| --- | --- | --- |
| UI-managed, có quyền | Save thành công và runtime được cập nhật | Bản lưu Grafana là thay đổi thực tế; cần xem chính sách backup |
| File-provisioned, không cho UI save | Save bị chặn hoặc cảnh báo provisioned | Sửa source JSON/provider |
| Có cơ chế as-code nhưng UI save được | Save có thể thành công ở Grafana DB hoặc trong workflow Git cụ thể | Kiểm tra nguồn nào được cập nhật và lần sync/apply tiếp theo |

Không kết luận “Save thành công = thay đổi đã vào Git”. Cũng không kết luận “Edit bị khóa = không có quyền Editor”; có thể là do provisioning, folder permissions hoặc chế độ quản trị.

### 4.4. UI là công cụ thử nghiệm tốt nếu có vùng an toàn

Grafana UI cho phép lựa chọn visualization, kiểm tra panel, chỉnh legend, unit, thresholds, links và truy vấn bằng dữ liệu thật. Một quy trình cân bằng có thể là:

1. Tạo **bản sao sandbox** trong folder dev mà team cho phép chỉnh.
2. Sửa và kiểm tra panel trên UI.
3. Export JSON hoặc lấy cấu hình qua API được phép.
4. Đưa thay đổi cần thiết về file source được quản lý.
5. Review diff và triển khai lại qua pipeline.

Không edit trực tiếp production như một cách thử nhanh nếu sản phẩm/datasource nhạy cảm hoặc thay đổi có thể làm sai dashboard người trực đang dùng.

### 4.5. “View”, “Edit”, “Save” và “Own” là bốn việc khác nhau

- **View:** được xem dashboard.
- **Edit:** được mở chế độ chỉnh sửa theo quyền/feature.
- **Save:** được ghi cập nhật vào Grafana hoặc một workflow tương ứng.
- **Own:** chịu trách nhiệm source, review, deploy, vận hành và khôi phục thay đổi.

Một Editor có thể có ba quyền đầu nhưng **không** là owner của nguồn Terraform. Cần tôn trọng ownership đã thống nhất để tránh xung đột giữa UI và mã.

## 5. Cách nhận biết dashboard đang được quản lý bằng mã

### 5.1. Quan sát UI nhưng không kết luận vội

Grafana có thể hiển thị thông tin hoặc cảnh báo “provisioned dashboard” khi Edit/Save tùy version. Điều này là dấu hiệu mạnh cho file provisioning hoặc cơ chế quản lý tương ứng. Tuy nhiên:

- UI không nhất thiết hiện tên repository hoặc commit.
- Một dashboard do Terraform tạo qua API có thể không mang cùng dấu hiệu “provisioned” như file provisioning.
- Dashboard từ Operator có thể vẫn cho Edit/Save trong lúc controller quản lý trạng thái.
- Folder permissions cũng có thể khiến bạn không Save được dù dashboard không được quản lý bằng mã.

Vì vậy, **đừng lấy một nút Save màu xám làm bằng chứng duy nhất**.

### 5.2. Quy trình xác nhận ownership

1. Ghi dashboard UID, title, folder và Grafana instance/organization.
2. Xem mô tả dashboard, tags hoặc link runbook/repo nếu được cung cấp.
3. Kiểm tra trong công cụ quản lý được phân quyền: provider, Terraform module/state, Operator resource hoặc Git integration tương ứng.
4. Xác định **source cụ thể** và pipeline triển khai; tránh chỉ nói chung chung “dashboard nằm trong Git”.
5. Kiểm tra quy định của team: UI read-only, UI changes allowed for experimentation hay Git PR required.
6. Ghi owner và kênh review/change approval trước khi sửa.

Không cần và không nên tự quét toàn bộ repository hoặc Kubernetes cluster khi không được giao quyền. Trong bài thực hành, dùng **lab và cấu hình do giảng viên cung cấp**.

### 5.3. Đối chiếu cùng một UID

Dashboard UID là khóa ổn định để đối chiếu source và runtime. Title/slug có thể đổi và nhiều dashboard có tên gần giống nhau. Khi tìm một dashboard JSON trong Git, so:

- `uid` chính xác.
- Folder/org áp dụng.
- Datasource UIDs.
- Panel IDs và title.
- Variables và các link quan trọng.

Hai files có cùng title nhưng UID khác nhau có thể tạo hai dashboards khác nhau. Ngược lại, import hai định nghĩa có cùng UID vào cùng org/folder hoặc qua nhiều controllers có thể gây ghi đè/xung đột tùy workflow.

### 5.4. Dấu hiệu drift thực tế

Ví dụ source Git hiện:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

Nhưng panel runtime hiển thị:

```promql
sum(rate(http_requests_total{service="checkout",environment="production"}[5m]))
```

Có sự khác biệt về query, nhưng chưa thể kết luận drift là **bản UI sai**. Có thể:

- Người trực đã Save một hotfix chưa đồng bộ về source.
- Source mới đã merge nhưng chưa deploy đúng instance.
- Runtime đang ở một environment dùng nguồn khác.
- File source là bản export cũ không còn authoritative.
- Có nhiều automation cùng quản lý một UID.

Phải xác định nguồn có thẩm quyền và thời điểm áp dụng trước khi chọn giữ hay revert.

### 5.5. Không dùng quyền truy cập để “đoán” ownership

Người xem có quyền Admin cũng chưa chắc được phép bỏ qua quy trình Git review của tổ chức. Ngược lại, một người Viewer không thể Save không chứng minh dashboard là provisioned. **Governance** (quy trình) và **authorization** (quyền kỹ thuật) là hai khía cạnh riêng.

## 6. Drift và reconciliation: khi bản trên UI khác source

### 6.1. Drift là gì?

**Configuration drift** là chênh lệch giữa trạng thái mong muốn trong nguồn quản lý và trạng thái thực tế được triển khai. Ví dụ:

| Thuộc tính | Source Git | Runtime Grafana | Hậu quả |
| --- | --- | --- | --- |
| Query panel A | Chỉ `service="checkout"` | Có thêm `environment="production"` | Dữ liệu hiển thị khác |
| Datasource UID | `prometheus-prod` | `prometheus-staging` | Dashboard có thể đọc sai môi trường |
| Threshold error ratio | 2% | 5% | Màu cảnh báo sai policy |
| Default time | `now-1h` | `now-6h` | Load và xu hướng khác |
| Variable `service` | Single | Multi-value | Query interpolation có thể khác |
| Panel data link | Chuyển đầy đủ `from`/`to` | Không truyền time | Mất context điều tra |

Không phải mọi khác biệt đều là lỗi. Đôi khi runtime chứa bản sửa khẩn cấp hợp lệ cần được nhập ngược vào source. Mục tiêu của kiểm tra drift là **nhận biết, giải thích và quyết định hợp lệ**, không phải tự động xóa mọi khác biệt.

### 6.2. Reconciliation là hành động đưa runtime về trạng thái mong muốn

Một **reconciler** hoặc bước deploy có thể so/áp lại cấu hình, nhưng cơ chế khác nhau:

- **File provisioning:** Grafana đọc files theo cấu hình provider; khi nguồn được cập nhật, dashboard được provision lại.
- **Terraform:** `plan` xác định thay đổi dự kiến dựa trên configuration/state/remote; `apply` thực thi thay đổi đã lên kế hoạch.
- **Grafana Operator:** controller có thể theo dõi custom resources và điều chỉnh Grafana theo desired spec.
- **Git workflow:** pipeline, pull request merge hoặc cơ chế sync riêng quyết định khi nào áp bản mới.
- **UI-only:** không có đồng bộ mã riêng; sửa UI là thao tác chính, còn import/backup có thể thay đổi state nếu có người thực hiện.

Không dùng “sync” để che sự khác nhau giữa một job chạy mỗi đêm và một controller reconcile nhiều lần trong giờ.

### 6.3. Ba kịch bản UI hotfix

**Kịch bản A — UI Save bị chặn.** Dashboard file-provisioned có `allowUiUpdates: false`. Kỹ sư phải sửa source JSON và deploy. Đây là kịch bản ít tạo drift từ UI hơn nhưng có thể chậm nếu quy trình CI/CD không hỗ trợ hotfix.

**Kịch bản B — UI Save thành công nhưng chưa cập nhật source.** Provider `allowUiUpdates: true` hoặc một cơ chế quản lý qua API cho phép sửa. Runtime thay đổi; source vẫn cũ. Lần cập nhật/reconcile sau có thể ghi đè. Cần capture UI diff vào PR theo quy trình.

**Kịch bản C — UI có tích hợp Git workflow.** Trong deployment hỗ trợ tính năng này, Save hoặc thao tác tương ứng có thể tạo thay đổi ở một branch/PR. Cần xem commit/PR và trạng thái merge/sync; không mặc định mọi user đều có quyền merge hoặc source đã được cập nhật ngay.

### 6.4. Mẫu báo cáo drift có thể kiểm tra

```text
Dashboard UID: checkout-health
Grafana instance: grafana-staging
Observed panel: 5xx error ratio
Source reference: dashboards/checkout-health.json at commit abc123
Runtime query: status_code=~"5.." AND environment="production"
Source query: status_code=~"5.." (missing environment)
Difference found: 2026-12-08 10:00 UTC
Likely origin: UI hotfix (to be verified by audit/version history)
Decision: retain filtering and submit source PR
Next deployment: staging first, then production
Validation: check source and runtime match after apply
```

Mốc thời gian, commit và UID trong mẫu này chỉ là ví dụ, không phải sự kiện thực. Ghi bằng chứng thực tế thay vì suy đoán user đã thay đổi lúc nào.

### 6.5. Drift không chỉ xảy ra ở dashboard JSON

Một dashboard có thể khớp Git JSON nhưng vẫn hiển thị sai vì:

- Datasource UID trỏ sang backend khác.
- Plugin visualization thay đổi phiên bản.
- Metric name/label bị đổi sau cập nhật instrumentation.
- Folder permissions hoặc RBAC thay đổi.
- Datasource tenant/organization sai.
- Dashboard variables query lấy options mới.
- Backend retention, sampling, scrape và ingestion thay đổi.

Đó là **runtime dependencies drift** hoặc thay đổi dữ liệu. Không giải quyết mọi sự cố bằng cách revert dashboard JSON; phải xác định lớp đang gây ra sai lệch.

### 6.6. Chọn “source thắng” hay “UI thắng” có điều kiện

Nếu một PR đã review nhưng runtime có hotfix mới hơn:

1. Thu thập cả hai phiên bản trước khi apply tiếp.
2. Xác định vì sao UI hotfix được tạo.
3. Nếu hotfix đúng, đưa patch vào source và review nhanh theo chính sách.
4. Nếu hotfix sai, rollback runtime bằng deployment đã phê duyệt.
5. Nếu chưa đủ dữ liệu, hoãn thao tác ghi đè và báo owner/incident commander.

Không áp “source luôn thắng” một cách máy móc trong incident nếu điều đó lập tức làm lỗi người dùng tái xuất hiện; cũng không giữ UI hotfix vĩnh viễn mà bỏ qua Git.

## 7. Quy trình thay đổi chuẩn cho dashboard quản lý bằng mã

### 7.1. Từ yêu cầu đến commit

Một quy trình có thể lặp lại:

```mermaid
flowchart TD
    A["Yêu cầu sửa dashboard"] --> B["Xác minh UID, owner, source và môi trường"]
    B --> C["Thử query/visualization trong Explore hoặc sandbox"]
    C --> D["Cập nhật dashboard JSON / Terraform / CR tại nguồn"]
    D --> E["Review diff, query, datasource, variables, links và secrets"]
    E --> F["CI kiểm tra syntax/schema và policy"]
    F --> G["Triển khai staging"]
    G --> H{"Readback UI và dữ liệu đúng?"}
    H -->|Không| I["Sửa source rồi thử lại"]
    I --> D
    H -->|Có| J["Approve và deploy production"]
    J --> K["Xác minh runtime, ghi commit/release và link"]
```

Các bước CI cụ thể tùy team. Workflow trên là ví dụ tổ chức, không phải tính năng tự động Grafana nào cũng cung cấp.

### 7.2. PR phải nêu điều gì?

Một PR đổi panel checkout nên mô tả:

- **Mục tiêu:** sửa error ratio để chỉ đo requests của service trong đúng environment.
- **Ảnh hưởng:** dashboard UID, folder, panels và link liên quan.
- **Trước/sau:** truy vấn cũ, truy vấn mới, ảnh hoặc kết quả đối chiếu.
- **Dữ liệu:** metric name, label schema, unit, rate window, SLI semantics.
- **Nguồn:** Prometheus/Loki/Tempo datasource UIDs.
- **Kiểm thử:** staging result, No data/zero, variable All/multi-value, link drilldown.
- **Rollback:** commit/revision trước và thao tác apply an toàn.

Không chỉ ghi “Update dashboard” và một file JSON thay đổi hàng nghìn dòng không được giải thích.

### 7.3. Review theo phạm vi thay đổi

| Thay đổi | Cần kiểm tra |
| --- | --- |
| PromQL `rate()` | Counter metric, reset behavior, range interval, label aggregation |
| Histogram `histogram_quantile()` | Aggregation buckets theo `le`, units, route/service labels |
| LogQL | Stream labels, parser, tenant, retention, cardinality |
| TraceQL | Resource vs span attributes, time range, Tempo backend |
| Variables | Name, Include All, multi-value formatting, dependencies |
| Datasource UID | Có tồn tại ở staging/production, cùng quyền và target backend? |
| Panel links | UID đích, `from`/`to`, `var-*` và URL encoding |
| Visualization | Unit, thresholds, No data, legend, contrast và responsiveness |
| Folder/permissions | Role, team, ownership, không vô tình công khai dữ liệu |

Review phải tập trung vào **ý nghĩa dữ liệu** và ranh giới truy cập, không chỉ việc JSON parse thành công.

### 7.4. Triển khai theo môi trường

Một source có thể dùng nhiều môi trường thông qua:

- Datasource UID ổn định hoặc được tham số hóa có kiểm soát.
- Folder/provider/organization riêng.
- Variables và environment-specific defaults được xác định rõ.
- Pipeline deployment target staging trước production.

Nếu UID `prometheus-prod` bị hard-code trong một dashboard staging, đội phải quyết định đó là lỗi hay chủ đích. Không dùng staging dashboard để truy vấn production mà không có quyền và đánh giá bảo mật.

### 7.5. Kiểm tra sau triển khai

Sau khi deploy:

1. Mở dashboard UID trên đúng Grafana instance/org.
2. Xác nhận title, folder, panels và query đúng.
3. So source revision với artifacts đã triển khai (theo công cụ của tổ chức).
4. Thử một lựa chọn environment/service không mặc định.
5. Kiểm tra time range, PromQL result, thresholds và No data behavior.
6. Bấm data links sang Loki/Tempo hoặc dashboard đích.
7. Kiểm tra quyền Viewer/Editor theo policy.
8. Ghi kết quả vào PR/release record và thông báo owner.

Không tuyên bố deploy PASS chỉ vì CI đã copy file. Phải xác nhận **Grafana thực sự sử dụng cấu hình mới**.

### 7.6. Rollback

Rollback dashboard as code thường là **chọn lại revision nguồn đã biết tốt** và triển khai lại. Cần chú ý:

- Không rollback dashboard JSON về query tham chiếu metric đã bị xóa.
- Datasource/plugin version có thể đã thay đổi, khiến JSON cũ không còn tương thích hoàn toàn.
- UID không nên thay vô tình, vì liên kết từ runbook và tickets phụ thuộc nó.
- Kiểm tra sau rollback tương tự sau deploy.
- Nếu rollback làm mất hotfix UI hợp lệ, ghi nhận và xử lý trong source trước.

Không xem rollback là “mở history UI và click Restore” trong mọi mô hình; lịch sử Grafana và Git history có thể không đồng bộ.

## 8. Đưa một bản sửa UI vào source một cách an toàn

### 8.1. Khi nào cần công việc này?

Kỹ sư có thể đã thử một panel trên dashboard sandbox hoặc, trong tình huống được cấp phép, hotfix một dashboard có `allowUiUpdates: true`. Muốn thay đổi tồn tại sau deploy, cần **chuyển bản sửa thành thay đổi nguồn được kiểm soát**.

Quy trình không có nghĩa “copy toàn bộ JSON mới rồi ghi đè mọi thứ” — làm vậy dễ mất các sửa đổi song song trong source.

### 8.2. Thu thập hai bản

Cần xác định:

- **Bản source:** JSON/Terraform/CR đang được quản lý, ở commit nào.
- **Bản UI/runtime:** dashboard hiện tại sau khi đã sửa, lấy qua export/API được phép.
- **Bản nền** (nếu có): revision trước khi UI sửa, dùng để tách thay đổi thực sự với cập nhật schema tự động.

Nếu nhiều người đã sửa cùng lúc, không thể chỉ so source và runtime rồi giả định mọi khác biệt đều thuộc một hotfix.

### 8.3. Export từ Grafana: chọn đúng dạng dữ liệu

Grafana có nhiều cách xuất/chia sẻ dashboard JSON, cùng những API cũ/mới theo phiên bản. Một số luồng xuất dành cho import có thể có placeholder/template inputs hoặc wrapper metadata; file provisioning/ Terraform `config_json` có thể đòi dạng dashboard JSON khác.

Khi lấy cấu hình:

1. Ghi Grafana version và cách export.
2. Xác nhận output là **dashboard model** hay envelope/API response.
3. Không copy cả đối tượng response như `{"dashboard": {...}, "meta": {...}}` vào file provider nếu định dạng đó không được chấp nhận.
4. Kiểm tra datasource refs, UID, folder và variables sau khi export.
5. Không lưu cookie, API tokens, secrets hoặc thông tin môi trường nhạy cảm vào repo.

### 8.4. Chỉ lấy những khác biệt có chủ đích

Ví dụ:

```diff
- sum(rate(http_requests_total{service="checkout"}[5m]))
+ sum(rate(http_requests_total{service="checkout",environment="production"}[5m]))
```

Ý nghĩa thay đổi: service metric được scope vào production. Cần kiểm tra toàn bộ dashboard có dùng variable `environment` hay không. Nếu source đang được thiết kế đa môi trường, một thay đổi tốt hơn có thể là:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment=~"${environment:regex}"
  }[$__rate_interval])
)
```

Query thứ hai là ví dụ dùng variable Grafana; phải xác minh variable tồn tại và format đúng. Không đưa một hotfix hard-coded production lên dashboard dùng chung nếu nó làm hỏng staging.

### 8.5. Tránh những thay đổi JSON không liên quan

UI export có thể thay đổi nhiều field do Grafana version, panel plugin hoặc cách sắp xếp JSON. Khi review:

- Tách thay đổi functional với noise do schema/migration.
- Giữ UID, panel IDs và datasource mappings trừ khi có lý do rõ ràng.
- Kiểm tra thứ tự transformations; thay thứ tự có thể đổi dữ liệu.
- Không vô tình xóa annotations, permissions config hoặc dashboard links.
- Chỉ chấp nhận những thay đổi đã kiểm thử.

Nếu diff quá lớn để review, cân nhắc dựng lại thay đổi có chủ đích trên source hiện tại thay vì thay toàn bộ file bằng bản export.

### 8.6. Chỉnh source → review → deploy → so khớp

Một cách kiểm chứng:

1. Ghi UID và source commit cũ.
2. Tạo patch đúng file source trong repo được sở hữu.
3. Chạy kiểm tra JSON/schema và query theo CI.
4. Review và merge theo quy trình.
5. Deploy vào staging rồi production.
6. Đọc lại runtime sau apply, so với source đã deploy.
7. Xác nhận không còn drift trong fields quan trọng.
8. Chỉ khi đó mới tuyên bố hotfix đã được đưa vào as-code.

### 8.7. Nếu UI hotfix không được phép giữ

Có những trường hợp một bản UI edit cần được **loại bỏ**:

- Query làm lộ tenant khác.
- Datasource chuyển sang production từ staging mà không được phê duyệt.
- Alert threshold bị giảm sai.
- Panel bị xóa gây mất khả năng phát hiện sự cố.

Không tự động chép mọi UI change về Git. Hãy review ý nghĩa và tuân thủ quy trình quản trị dữ liệu trước.

## 9. Danh tính, folder, datasource và vòng đời tài nguyên

### 9.1. Giữ dashboard UID ổn định

`uid` xác định dashboard trong Grafana; nhiều dashboard links dùng dạng `/d/<uid>/<slug>`. Khi đổi UID:

- Link trong runbook, incident ticket và dashboard khác có thể gãy.
- Người dùng có thể thấy dashboard “mới” thay vì bản cập nhật.
- Provisioning hoặc API import có thể tạo/tác động tài nguyên khác.

Vì vậy, thay title hoặc bố cục **không đồng nghĩa cần đổi UID**. Ghi rõ UID trong source và kiểm tra nó sau mỗi deployment.

### 9.2. Folder và organization cũng là phạm vi

Hai Grafana organizations có thể có cùng UID mà không đại diện cùng dữ liệu/permissions. Tương tự, dashboard ở folder mới có thể chịu permissions khác. Khi chuyển dashboard giữa môi trường hoặc folder:

- Kiểm tra org ID/cấu hình provider.
- Kiểm tra folder UID, vai trò team và kế hoạch cấp quyền.
- Kiểm tra datasource UIDs có cùng ý nghĩa.
- Kiểm tra links và bookmarks đến dashboard.

Một commit đổi folder có thể tác động tới **quyền xem dữ liệu** chứ không chỉ đường dẫn.

### 9.3. Datasource UID không phải URL endpoint

Một panel có thể tham chiếu Prometheus theo:

```json
{
  "datasource": {
    "type": "prometheus",
    "uid": "prometheus-prod"
  }
}
```

Đây là **fragment** minh họa field datasource của panel, không phải dashboard JSON đầy đủ. UID `prometheus-prod` phải tồn tại trong Grafana instance và trỏ đúng backend. Tên hiển thị “Prometheus” có thể giống nhau ở staging và production nhưng UIDs hoặc endpoints khác nhau.

Loki và Tempo cũng cần UID/tenant và quyền phù hợp. Một dashboard JSON đúng cú pháp vẫn có thể No data nếu source metrics/logs/traces sai backend.

### 9.4. Versions của Grafana và plugin

Dashboard JSON có thể chứa:

- `schemaVersion` và cấu hình từ plugin visualization cụ thể.
- Panel type/transformations và field options.
- Query model do datasource plugin tạo ra.

Khi chạy JSON trên Grafana version khác, có thể có migration hoặc thiếu tính năng. Vì vậy:

1. Ghi version/source version đã dùng khi export.
2. Test import/provision trên staging có version tương đồng production.
3. Review thay đổi JSON sau khi Grafana tự chuyển schema nếu có.
4. Tránh phụ thuộc plugin chưa được cài tại môi trường đích.

Không coi “JSON parse được” là đảm bảo dashboard sẽ render và query được.

### 9.5. Mô hình một source cho nhiều môi trường

Có hai cách thường gặp:

- **Các source files riêng có kiểm soát:** một dashboard production và một staging với settings khác nhau.
- **Một template/source dùng tham số:** triển khai với datasource/folder UIDs theo môi trường.

Trong cả hai, cần bảo vệ:

- Dashboard UID strategy.
- Datasource references.
- Environment/tenant scope.
- Secrets không đi vào dashboard JSON.
- Sự khác nhau về metric labels và retention.

Không copy dashboard production trực tiếp sang staging rồi quên sửa datasource UID; dashboard staging có thể truy vấn production một cách ngoài ý muốn.

## 10. Phân biệt dashboard as code với các tài nguyên liên quan

### 10.1. Dashboard JSON không quản lý toàn bộ hệ thống

Một dashboard Grafana có thể hiển thị đúng tiêu đề và panels nhưng vẫn không hoạt động vì những tài nguyên phụ thuộc không được triển khai. Phân biệt:

| Tài nguyên | Nơi có thể được quản lý | Quan hệ với dashboard |
| --- | --- | --- |
| Dashboard và panels | JSON file, Terraform, Operator, UI/API | Định nghĩa visualization, queries, variables |
| Datasources | Provisioning YAML, Terraform, Operator, UI/API | Chỉ ra Prometheus/Loki/Tempo/backend |
| Folder và quyền truy cập | Grafana RBAC, Terraform/API hoặc quy trình quản trị | Ai được xem/sửa dashboard |
| Grafana Alerting rules | Alert rule provisioning, API, Terraform hoặc UI | Đánh giá điều kiện và gửi cảnh báo, không tự tạo từ panel threshold |
| Contact points/policies | Alerting provisioning/Terraform/UI theo môi trường | Ai nhận thông báo và quy tắc routing |
| Library panels | Tài nguyên Grafana riêng, UI/API hoặc công cụ phù hợp | Cho phép tái sử dụng panels theo quyền và nguồn |
| Plugin | Cài đặt/quản lý Grafana deployment | Panel và datasource type được hỗ trợ |
| Prometheus recording rules | Cấu hình Prometheus/ruler tương ứng | Tạo metrics đã được tính trước |
| Loki/Tempo tenant và retention | Backend/gateway/collector | Quyết định có logs/traces để query hay không |

Không đánh dấu “dashboard as code hoàn chỉnh” nếu chỉ có file JSON nhưng datasources, plugin và folder permission vẫn được tạo thủ công không có tài liệu hoặc quy trình quản lý phù hợp.

### 10.2. Alert rule không được tạo chỉ vì có threshold màu

Trong một panel Grafana, threshold màu có thể được cấu hình thành đỏ khi error ratio vượt 2%, nhưng điều này **không tự động tạo Grafana Alerting rule**. Nếu team muốn cảnh báo chính thức, cần một tài nguyên rule riêng với:

- Query và condition.
- Evaluation interval và pending period.
- NoData/Error handling.
- Rule group, labels và annotations.
- Contact point và notification routing.
- Mức quyền và vòng đời provisioning phù hợp.

Nếu alert rule cũng được quản lý bằng mã, các sửa đổi trong UI của rule có thể bị giới hạn hoặc ghi đè theo cơ chế provisioning riêng. **Không mặc định cờ `allowUiUpdates` của dashboard file provider áp dụng cho alert rules.**

### 10.3. Secrets và credentials không nằm trong dashboard JSON

Grafana có thể cần credentials để truy vấn Prometheus/Loki/Tempo. Không commit:

- API tokens, bearer tokens, basic auth passwords.
- Cloud provider credentials.
- Session cookies.
- URL chứa secret trong query string.
- Dữ liệu người dùng thật hoặc trace/log payload nhạy cảm.

Với datasource provisioning, các field nhạy cảm phải được quản lý bằng cơ chế hỗ trợ secrets của deployment, ví dụ secret store, environment injection hoặc Kubernetes Secrets theo chính sách. Git có thể lưu **tham chiếu** đến secret, không lưu giá trị secret thô.

### 10.4. Dashboard permissions khác datasource permissions

Một user có quyền xem dashboard nhưng có thể không có quyền truy vấn một datasource. Ngược lại, folder permission không phải hàng rào bảo mật tuyệt đối cho dữ liệu backend nếu user có quyền truy vấn datasource ở nơi khác.

Quy trình as-code phải review:

1. Folder/dashboard access theo team/role.
2. Datasource permissions nếu deployment hỗ trợ.
3. Tenant isolation tại backend/gateway.
4. Sharing/public access/snapshot policy.
5. Data links từ Prometheus sang Loki/Tempo.

Không dùng biến `tenant` hoặc `environment` trên UI như cơ chế authorization; user có thể thay URL `var-*`. Quyền thật phải được enforce ở hệ thống.

### 10.5. Các liên kết liên tín hiệu có thể gãy sau migration

Ví dụ dashboard JSON chứa:

```text
Dashboard UID: checkout-health
Prometheus UID: prometheus-prod
Loki UID: loki-prod
Tempo UID: tempo-prod
Data link target dashboard UID: route-detail
Variables: environment, service, route
```

Nếu đổi UID datasource trong Grafana mới mà không cập nhật references, metrics có thể No data; Trace to logs có thể mở sai Loki; dashboard link có thể 404. Khi deploy, kiểm tra UID và tên biến ở **cả nguồn lẫn đích**.

### 10.6. Thay đổi dashboard không làm thay đổi instrumentation

Nếu nguồn Prometheus không có metric `http_request_duration_seconds_bucket`, việc commit một panel latency mới không tạo metric đó. Nếu Loki logs không có trace ID, data link từ log tới Tempo không thể tạo correlation hợp lệ. Dashboard là **lớp truy vấn và trực quan hóa**, không thay thế instrumentation/export pipelines.

Trước khi chấp nhận PR, chạy query trên dữ liệu thực hoặc test fixture để phát hiện sự phụ thuộc vào metric/label không tồn tại.

## 11. Tình huống: hotfix UI thành công rồi bị deploy ghi đè

### 11.1. Bối cảnh minh họa

Đội Checkout vận hành dashboard `checkout-health`. Dashboard được file-provisioned từ repo Git và cho phép UI Save trong một môi trường lab có `allowUiUpdates: true`. Trong một lần trực:

1. Kỹ sư thấy panel error ratio lấy cả staging và production nên tỷ lệ lỗi production bị pha loãng.
2. Họ thêm bộ lọc `environment="production"` trong PromQL qua UI rồi Save.
3. Panel hiển thị đúng và được dùng để điều tra lỗi.
4. Một deployment sau đó cập nhật file JSON từ Git, trong đó query cũ chưa có filter.
5. Grafana áp lại source file; filter UI biến mất.

Đây là kịch bản minh họa có chủ đích. Thời điểm mất thay đổi phụ thuộc deployment và provisioning behavior, không được suy ra “mỗi 30 giây chắc chắn revert”.

### 11.2. Nhận diện phiên bản bất đồng

| Thành phần | Trạng thái sau hotfix UI | Trạng thái trong Git |
| --- | --- | --- |
| Dashboard UID | `checkout-health` | `checkout-health` |
| Query panel error ratio | Có `environment="production"` | Chưa có filter |
| Đường link từ runbook | Không đổi | Không đổi |
| Source revision | Chưa cập nhật | Commit cũ |
| Quyền save UI | Cho phép | Không liên quan |
| Sau file provisioning cập nhật | Có thể bị thay bằng query trong Git | Được áp dụng |

Người trực không nên kết luận Grafana gặp lỗi lưu dữ liệu nếu chưa đối chiếu source file và hành vi provisioning.

### 11.3. Xử lý theo đúng ownership

1. Ghi dashboard UID, Grafana instance, time range và panel query từ runtime.
2. Kiểm tra provider và owner repo được chỉ định.
3. So source JSON tại commit đã deploy với runtime query.
4. Xác định hotfix đúng hay sai về metric semantics.
5. Nếu đúng, đưa thay đổi vào **source JSON**, ưu tiên query theo biến `environment` thay vì hard-code cho dashboard đa môi trường.
6. Mở PR kèm mô tả lỗi, query diff và kết quả thử.
7. Deploy staging, thử production/staging variables, No data và high-error case.
8. Deploy production theo quy trình.
9. Xác nhận runtime và source cùng filter; ghi release/commit.

Nếu sự cố đang khẩn cấp, team có thể có quy trình emergency change riêng. Điều quan trọng là **UI hotfix được ghi lại và reconciled về source**, không biến thành một phiên bản ẩn chỉ tồn tại ở runtime.

### 11.4. Query minh họa theo biến

Thay vì hard-code:

```promql
sum(rate(http_requests_total{
  service="checkout",
  environment="production",
  status_code=~"5.."
}[5m]))
```

có thể dùng query cho dashboard đa môi trường:

```promql
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}",
    status_code=~"5.."
  }[$__rate_interval])
)
```

Đây là **tử số lỗi**, chưa phải error ratio đầy đủ; cần mẫu số cùng population nếu panel muốn hiển thị tỷ lệ. Biến `service` và `environment` phải được định nghĩa; mã hóa multi-value/All phải tương thích với matcher. Không đưa query lên production nếu chưa đối chiếu labels và units của metric thật.

### 11.5. Tại sao rollback bừa bãi có thể nguy hiểm?

Nếu người trực đã sửa UI vì lỗi đang ảnh hưởng khách hàng, một automated apply của source cũ có thể làm màn hình giám sát trở lại sai đúng lúc incident chưa kết thúc. Người điều phối cần biết đang có hotfix chưa đồng bộ và quyết định có nên hoãn hoặc điều chỉnh deploy.

Tương tự, nếu hotfix vô tình dùng sai tenant, không nên chép nó vào Git chỉ vì “nó đang chạy”. Mọi bản sửa đều phải được đánh giá về ý nghĩa dữ liệu và quyền truy cập.

### 11.6. Bản ghi bàn giao

```text
Incident: Checkout 5xx error ratio mixed environments
Dashboard UID: checkout-health
Owner: Observability team
Runtime hotfix: add environment filter to panel query
Source of truth: dashboard JSON in reviewed repository
Impact if overwritten: production error ratio may be misleading
Source PR: required / linked in incident record
Deployment: staging verified, production pending approval
Rollback plan: return to last known-good source commit
Validation: compare query, service/environment variables and 5xx result
```

Bảng bàn giao trên minh họa một record cần điền bằng bằng chứng; nó không chứng minh PR hoặc deploy thật đã diễn ra.

## 12. Chẩn đoán lỗi tài nguyên managed và UI edits

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm chứng hoặc xử lý |
| --- | --- | --- |
| Save UI bị chặn kèm thông báo provisioned | File provider không cho UI updates | Xác minh `allowUiUpdates` và quyền; sửa nguồn |
| Save UI thành công rồi thay đổi mất | Source được re-apply, Terraform/Operator reconcile hoặc dashboard bị import lại | So Git/file/CR/plan với runtime, xem deploy event |
| Commit đã merge nhưng dashboard chưa đổi | Pipeline chưa chạy, file chưa mount hoặc provider chưa đọc | Kiểm tra deployment artifact và trạng thái file provider |
| Dashboard hiện tại khác source JSON | UI hotfix, source chưa deploy, drift hoặc multiple controllers | Ghi UID, commit, runtime và nguồn có thẩm quyền |
| Terraform plan muốn thay dashboard sau UI edit | Remote drift so với Terraform config | Review plan cẩn thận, quyết định retain hay revert |
| Operator liên tục đổi dashboard | CR reconcile theo spec hoặc hai owners xung đột | Xác nhận CR/controller và tránh quản lý trùng UID |
| Import JSON tạo dashboard mới | UID bị đổi/thiếu hoặc đích khác org | So UID và import semantics trước khi apply |
| Link dashboard gãy sau deploy | UID/folder/host đã thay hoặc target bị xóa | Kiểm tra UID ổn định và dashboard links |
| Panel No data sau khi provision | Datasource UID sai, metric/label thiếu, tenant/permissions | Mở Explore, kiểm tra datasource UID và query |
| Panel hiện lỗi plugin unknown | Plugin type chưa cài hoặc version không tương thích | Kiểm tra plugin compatibility/deployment |
| Dashboard trong Git nhưng không được deploy | Repo chỉ lưu backup, không có pipeline hoặc path sai | Xác nhận ownership và cơ chế sync thật |
| Config provider hợp lệ nhưng dashboard không hiện | JSON lỗi, mount path sai, thiếu quyền đọc hoặc org/folder khác | Kiểm tra logs, provider path, JSON và org |
| Dashboard bị xóa khi xóa file | `disableDeletion` và lifecycle file provisioning | Kiểm tra deletion policy, phục hồi source theo quy trình |
| UI save được nhưng team nói “managed” | Terraform/API/Operator workflow vẫn cho UI edit | Xác minh controller/config, không suy đoán từ nút Save |
| UI báo thiếu quyền dù không provisioned | Folder/dashboard permissions hoặc RBAC | Kiểm tra role và owner, không tắt governance |
| Query đổi đúng nhưng alert vẫn theo ngưỡng cũ | Alert rule được quản lý riêng | Review alert rules và recording rules, không đồng nhất panel threshold |
| Production dùng datasource staging | Mapping UID sai khi promote | Review datasource UIDs và backend URLs theo environment |
| JSON diff rất lớn sau export | Schema migration, metadata thay đổi hoặc thứ tự fields | Tách functional diff, tránh thay thế nguyên file mù quáng |
| Thay UI panel trên sandbox không có trong production | Chưa cập nhật source/PR hoặc chưa deploy | Đưa diff vào source rồi xác minh pipeline |
| Thay URL variable mà source JSON không đổi | Chỉ là browser selection, chưa Save định nghĩa | Phân biệt session state và dashboard configuration |
| Folder permission rộng hơn mong đợi | Chuyển folder, org hoặc ACL khác sau deploy | Kiểm tra RBAC/datasource policies |
| Hết retention khiến panel trống | Dữ liệu backend, không phải JSON drift | Kiểm tra time range, retention và ingestion |

### 12.1. Thứ tự chẩn đoán 10 bước

1. **Đúng đối tượng:** Grafana instance, org, dashboard UID/folder?
2. **Đúng trạng thái:** chỉ đổi biến/time picker hay đã Save panel/dashboard?
3. **Đúng owner:** Git file, Terraform, Operator, Git workflow, API automation hay UI?
4. **Đúng nguồn:** source path/revision và pipeline/deployment target?
5. **Đúng quyền:** UI Save bị chặn bởi provisioning hay RBAC?
6. **Đúng bản runtime:** query, JSON, datasource refs và variables đang hiển thị?
7. **Đúng thời điểm:** có sync/apply/deploy nào xảy ra sau hotfix?
8. **Đúng dữ liệu:** Prometheus/Loki/Tempo labels, tenants và retention?
9. **Đúng hành động:** retain hotfix vào source hay rollback theo policy?
10. **Đúng xác minh:** readback runtime sau triển khai và cập nhật ticket/PR?

Tránh sửa nhiều nguồn cùng lúc: ví dụ vừa sửa UI, vừa sửa JSON trong container, vừa đổi Terraform. Điều đó làm mất khả năng xác định bản nào thực sự có tác dụng.

### 12.2. Bốn loại “thất bại” cần báo cáo riêng

- **Write failure:** bạn không được phép ghi UI hoặc provider không cho lưu.
- **Deploy failure:** Git/source đã thay đổi nhưng artifact chưa đến Grafana.
- **Reconciliation conflict:** nhiều nguồn khác nhau cố quản lý cùng tài nguyên.
- **Data failure:** dashboard đúng source nhưng datasource/query không trả dữ liệu.

Mỗi loại cần người chịu trách nhiệm và cách xử lý khác nhau. Không báo “Grafana hỏng” khi chưa biết lỗi nằm ở đâu.

### 12.3. Ưu tiên kiểm tra những thay đổi có tác động người dùng

Nếu một diff chỉ đổi vị trí panel, rủi ro thường thấp hơn việc đổi:

- Error ratio definition.
- SLO/alert threshold.
- Datasource/tenant.
- Time range của recording rule/PromQL.
- Folder permissions hoặc external sharing.
- Links từ metrics sang logs/traces.

Hãy ưu tiên review những trường này ngay cả khi file JSON có hàng nghìn dòng thay đổi về layout/style.

## 13. Ma trận kiểm thử và tiêu chí nghiệm thu

### 13.1. Không kiểm thử chỉ bằng cách mở được dashboard

Một dashboard có thể:

- Được tạo thành công nhưng không có metrics.
- Có query chạy được nhưng truy vấn nhầm environment.
- Có error ratio đúng nhưng thiếu cảnh báo hoặc No data behavior.
- Có variables khôi phục đúng nhưng link tới Tempo sai tenant.
- Được cập nhật ở staging nhưng production vẫn giữ bản trước.
- Có UI Save thành công nhưng file source chưa thay đổi.

Vì vậy, phải kiểm tra ở **hai mặt**: cấu hình/runtime **và** nguồn mong muốn.

### 13.2. Ma trận các trạng thái nên thử

| Trường hợp | Hành động | Kỳ vọng |
| --- | --- | --- |
| File-provisioned `allowUiUpdates=false` | Thử UI Save trong lab | Không có UI update bền ngoài quy trình provisioning |
| File-provisioned `allowUiUpdates=true` | Save trên UI rồi so source | UI/runtime có thể đổi; file source không tự cập nhật |
| File nguồn đổi | Deploy/mount JSON đã review | Grafana hiển thị đúng dashboard revision mới |
| File nguồn bị xóa | Kiểm tra policy `disableDeletion` | Hành vi xóa/giữ đúng theo cấu hình |
| Terraform-managed | Thay UI ở sandbox rồi chạy `plan` được phép | Nhận biết drift và review planned change |
| Operator-managed | So CR spec và runtime | Xác định controller/source đang có thẩm quyền |
| UID ổn định | Update title/layout | Runbook/data links vẫn mở dashboard đúng |
| Datasource mapping | Promote staging → production | UID/backend được map đúng, không truy vấn nhầm tenant |
| Variable thay đổi | Chọn service/environment/All | Panel query và links vẫn giữ scope |
| Metrics/Logs/Traces | Mở Explore | Datasources/query trả đúng dữ liệu có quyền truy cập |
| Query trả No data | Ngắt metric giả lập hoặc chọn khoảng không có data | Không bị hiển thị nhầm Healthy/0 |
| UI hotfix chưa vào source | Trigger reconciliation có kiểm soát trong lab | Nhận biết nguy cơ ghi đè và capture diff |
| Rollback | Triển khai lại source revision trước | Runtime quay về bản dự định, UID và quyền còn đúng |
| User thiếu quyền | Thử với tài khoản test được phép kiểm tra | Bị từ chối truy cập phù hợp; không lộ dữ liệu |

Không tự sửa production hoặc kích hoạt reconcile chỉ để “thử” nếu chưa có change approval. Dùng sandbox được cấp quyền hoặc mô phỏng các bước.

### 13.3. Bốn bằng chứng để coi một thay đổi as code đã hoàn tất

1. **Source:** commit/PR hoặc revision có thay đổi và đã được review.
2. **Deployment:** job/reconcile/apply báo thành công ở đúng môi trường.
3. **Runtime:** UI/API readback cho thấy dashboard UID/panels/query đã cập nhật.
4. **Data behavior:** queries, variables, links, datasource và permissions hoạt động đúng.

Thiếu một trong bốn, không nên báo “dashboard thay đổi đã lên production và an toàn” như một kết luận đầy đủ.

### 13.4. Cần xác minh cả “không thay đổi”

Khi cập nhật panel query A, cũng cần kiểm tra:

- Panel B không bị xóa.
- Dashboard UID không đổi.
- Default variables của users không bị reset vô ý.
- Các link từ runbook vẫn hoạt động.
- Folder/team permissions không bị mở rộng.
- Các alerts hoặc recording rules khác không bị hiểu nhầm là đã cập nhật cùng dashboard.

Kiểm tra âm tính giúp bắt những thay đổi ngoài mục tiêu của một export JSON rộng.

### 13.5. Tiêu chí chất lượng vận hành

Một dashboard quản lý bằng mã có chất lượng khi:

- Owner và source of truth được biết rõ.
- Mọi thay đổi production có kênh review và rollback.
- Source/version có thể đối chiếu runtime sau deploy.
- Không có hai controller không phối hợp cùng quản lý một UID.
- Dependencies như datasource UID/permissions được quản trị rõ.
- Không có secrets trong JSON/repo.
- Người trực biết nên **sửa UI**, **tạo sandbox copy** hay **gửi PR** ở từng loại dashboard.
- Incident hotfix nếu được cho phép sẽ được capture vào source hoặc rollback có ghi chép.

## 14. Bài thực hành: phân biệt managed resource và bản UI edit

### 14.1. Điều kiện, phạm vi và kết quả mong đợi

Lab chỉ thực hiện trên **Grafana sandbox/dev** được phép chỉnh sửa. Dùng hai dashboards hoặc hai môi trường do người hướng dẫn chuẩn bị:

- **Dashboard A:** UI-managed, tên `Checkout UI Lab`.
- **Dashboard B:** file-provisioned hoặc Terraform/Operator-managed, tên `Checkout Managed Lab`.

Yêu cầu có folder lab, một Prometheus datasource hoặc test data source, quyền xem dashboard và quyền edit ở A. Với B, người học cần được cấp đường dẫn đến file source hoặc artifact **do lab cung cấp**; không tự đọc repo ngoài phạm vi. Nếu không có provider/controller thật, dùng JSON/YAML ví dụ trong bài và đánh dấu các thao tác runtime chưa thử là **SIMULATED/NOT_VERIFIED**.

Kết quả mong đợi:

- Biết dashboard nào có source of truth là Grafana UI/database, dashboard nào do mã sở hữu.
- Phân biệt quyền Edit/Save với khả năng tồn tại sau deploy.
- Thực hành một thay đổi UI trên A và một thay đổi qua source ở B.
- Hiểu tác dụng `allowUiUpdates` và nguy cơ drift ở B.
- Ghi rõ UID, datasource, revision và kết quả kiểm tra.
- Không đụng production hoặc secrets.

### Phần A — Kiểm tra bối cảnh

1. Ghi Grafana version và organization của sandbox.
2. Ghi hai dashboard titles và UIDs.
3. Ghi folder và owner của A/B.
4. Xác định source of truth của A theo cấu hình lab.
5. Xác định source of truth của B: file provisioning/Terraform/Operator hay workflow khác.
6. Xác định nơi source của B được version-controlled và ai có quyền review.
7. Ghi datasource UID được panels của A/B sử dụng.
8. Kiểm tra chỉ sử dụng test metrics/labels, không dùng credentials hoặc dữ liệu khách hàng thật.

### Phần B — Thay đổi trực tiếp trên UI-managed dashboard A

9. Mở A và ghi panel title, metric/query hiện tại.
10. Chọn Edit ở một panel có quyền sửa.
11. Thay display name hoặc panel description theo yêu cầu lab.
12. Nếu được phép, cập nhật query filter test environment và giải thích ý nghĩa.
13. Xác nhận unit và No data behavior.
14. Nhấn Save theo UI đang sử dụng.
15. Mở lại dashboard hoặc refresh trang, xác minh thay đổi còn tồn tại.
16. Ghi nhận phiên bản/backup/history phù hợp và kết luận A lưu chủ yếu qua UI.

### Phần C — Quan sát managed dashboard B

17. Mở B và ghi UID, title, folder, datasource UID.
18. Kiểm tra dấu hiệu managed/provisioned trong UI hoặc metadata của lab.
19. Xác định provider/controller hoặc công cụ triển khai B.
20. Với file provisioning, ghi `allowUiUpdates` và `disableDeletion` theo cấu hình được cung cấp.
21. Chỉ trong lab được phép, thử vào chế độ Edit để quan sát khả năng Save; **không thực hiện thay đổi production**.
22. Nếu UI Save bị chặn, ghi thông báo và giải thích vì sao phải sửa source.
23. Nếu UI Save cho phép, ghi rõ điều này **không chứng minh file JSON/Git đã cập nhật**.
24. Đối chiếu runtime panel/query với source được cấp; ghi những khác biệt có thể là drift.

### Phần D — Cập nhật một thay đổi qua source

25. Trong source B thuộc lab, chọn một thay đổi có phạm vi nhỏ: panel title, mô tả hoặc query filter test.
26. Ghi diff trước/sau và lý do thay đổi.
27. Xác nhận file JSON/YAML/HCL hoặc CR tương thích công cụ của B.
28. Kiểm tra UID không thay và không có secrets trong source.
29. Kiểm tra datasource references và variables còn hợp lệ.
30. Gửi review/PR lab hoặc ghi một revision có kiểm soát theo hướng dẫn.
31. Chạy deployment/reconcile trong sandbox theo quyền và quy trình được cung cấp; nếu không có runtime thì đánh dấu NOT_VERIFIED.
32. Mở lại B, xác minh runtime phản ánh đúng source revision mới.

### Phần E — Thử drift an toàn

33. Dùng dữ liệu mô phỏng hoặc UI Save được cấp phép trên B sandbox để tạo một khác biệt nhỏ so với source.
34. Ghi rõ nguồn và runtime khác nhau ở field nào.
35. Nếu provider cho phép, **chỉ trong sandbox**, chạy vòng deploy/reconcile có kiểm soát và quan sát thay đổi sau apply.
36. Nếu không được phép chạy reconcile, giải thích kết quả **dự kiến theo mô hình** và ghi NOT_VERIFIED thay vì PASS.
37. Phân tích nên giữ UI change hay khôi phục source, dựa trên câu hỏi nghiệp vụ.
38. Thực hành đưa một UI change hợp lệ vào source bằng diff/PR lab.

### Phần F — Kiểm tra data behavior và bàn giao

39. Đổi variable service/environment và kiểm tra panel queries vẫn chính xác.
40. Mở Prometheus Explore hoặc test datasource, đối chiếu metric/query.
41. Nếu có Loki/Tempo lab, thử data links và kiểm tra datasource UIDs/tenant; nếu không có thì ghi NOT_VERIFIED.
42. Thử No data/null/zero hoặc time range khác, không để query sai bị che bởi màu bình thường.
43. Ghi kế hoạch rollback về source revision đã biết tốt và kiểm tra UID/permissions sau rollback (không bắt buộc thực thi ngoài sandbox).
44. Hoàn thành phiếu kết quả, ghi blockers và bàn giao cho owner/lab reviewer.

### 14.2. Phiếu kết quả

| Hạng mục | Ghi nhận |
| --- | --- |
| Grafana version / organization | … |
| Dashboard A UID / owner | … |
| Dashboard B UID / owner | … |
| A source of truth | UI / DB / khác |
| B source of truth | File / Terraform / Operator / Git / khác |
| B provider/controller | … |
| Source revision/commit | … |
| B `allowUiUpdates` nếu file-provisioned | true / false / N/A |
| B `disableDeletion` nếu file-provisioned | true / false / N/A |
| UI Save A | PASS / FAIL |
| UI Save B behavior documented | PASS / FAIL / NOT_VERIFIED |
| Source patch B | PASS / FAIL |
| Review / deployment | PASS / FAIL / NOT_VERIFIED |
| Runtime readback B | PASS / FAIL / NOT_VERIFIED |
| Drift case explained | PASS / FAIL |
| UI hotfix capture into source | PASS / FAIL / NOT_APPLICABLE |
| UID/datasource/variables verified | PASS / FAIL |
| Query/data behavior verified | PASS / FAIL / NOT_VERIFIED |
| Rollback plan | PASS / FAIL |
| Secrets and permissions review | PASS / FAIL |
| Kết quả cuối | PASS / FAIL / NOT_VERIFIED |

**Tiêu chí đạt:** người học chỉ ra đúng owner và source of truth cho cả hai dashboards; giải thích được trường hợp UI Save bị cấm và trường hợp UI Save được nhưng không cập nhật source; thực hiện một thay đổi có review/source rồi xác minh runtime; phân biệt drift với lỗi datasource; và đưa ra kế hoạch rollback. Nếu không có môi trường hoặc quyền chạy deploy thật, ghi **NOT_VERIFIED** cho bước đó, không giả vờ đã thực thi.

## 15. Câu hỏi tự kiểm tra

**1. Source of truth khác runtime state thế nào?**  
Source of truth là nơi nhóm quy định cấu hình mong muốn và quy trình thay đổi chính thức. Runtime state là cấu hình Grafana thực sự đang sử dụng. Hai trạng thái có thể khác nhau khi có drift hoặc deploy chưa xong.

**2. Một dashboard có file JSON trong Git đã chắc chắn được quản lý bằng mã chưa?**  
Chưa. Có thể đó chỉ là bản backup/export cũ. Phải có ownership và cơ chế review/deploy/sync dùng file đó làm nguồn mong muốn.

**3. Thay đổi time picker từ Last 6 hours sang Last 15 minutes có mặc nhiên là một thay đổi dashboard JSON không?**  
Không. Đó thường là trạng thái xem trong browser, có thể truyền qua link mà không cần sửa dashboard definition.

**4. Sửa PromQL và Save panel khác với chọn một variable ra sao?**  
Sửa query là thay đổi định nghĩa dashboard/panel; chọn variable thường chỉ đổi input filter của phiên xem hiện tại. Với dashboard as code, sửa query cần được cập nhật vào nguồn quản lý.

**5. `allowUiUpdates: false` trong file provisioning có ý nghĩa gì?**  
Grafana không cho lưu UI edits đối với dashboard provisioned theo mô hình thông thường; thay đổi bền vững phải đi qua file nguồn/provisioning.

**6. `allowUiUpdates: true` có tự ghi những sửa UI vào JSON file không?**  
Không. Nó có thể cho Save vào Grafana nhưng không tự đồng bộ ngược về file. Một lần provisioning cập nhật sau có thể ghi đè bản UI.

**7. `disableDeletion: true` có làm UI edits bền vững không?**  
Không. Nó chủ yếu liên quan hành vi xóa dashboard khi file nguồn biến mất, không phải cơ chế ghi UI vào Git.

**8. Vì sao không khẳng định mọi UI edit sẽ revert sau 30 giây?**  
Vì nhịp và điều kiện apply khác nhau giữa file provisioning, Terraform, Operator và Git workflows. Cần quan sát deployment/reconcile thực tế.

**9. Terraform có phải lúc nào cũng tự phát hiện và revert drift ngay không?**  
Không. Phát hiện và áp thay đổi phụ thuộc `plan/apply`, automation, state, provider behavior và lifecycle settings.

**10. Grafana Operator khác Terraform ở điểm nào trong quản lý runtime?**  
Operator là controller có thể chạy vòng reconcile đối với custom resources; Terraform thường áp cấu hình khi chạy plan/apply theo workflow đã thiết kế.

**11. Nếu UI Save bị chặn, có thể kết luận ngay do provisioning không?**  
Không. Có thể do folder/dashboard permissions hoặc RBAC. Phải kiểm tra cảnh báo, owner, provider và quyền.

**12. Nếu UI Save thành công, có thể kết luận Git đã cập nhật không?**  
Không. Chỉ khi workflow tích hợp Git thực sự tạo/merge/đồng bộ thay đổi hoặc source đã được cập nhật và xác minh.

**13. Drift là gì và nên xử lý thế nào?**  
Drift là chênh lệch source và runtime. Thu thập hai phiên bản, kiểm tra nguyên nhân rồi quyết định đưa hotfix đúng vào source hay rollback runtime, không ghi đè mù quáng.

**14. Vì sao dashboard UID quan trọng khi cập nhật bằng mã?**  
Nó là định danh ổn định cho dashboard và links. Đổi UID vô ý có thể tạo dashboard khác hoặc làm gãy runbook/ticket links.

**15. Vì sao datasource UID cần được review khi promote staging → production?**  
Nếu UID mapping sai, dashboard production có thể query staging backend hoặc ngược lại, dù JSON parse và panel render thành công.

**16. Vì sao threshold màu trên panel không tương đương alert rule được quản lý bằng mã?**  
Panel threshold là cách hiển thị. Alert rule là tài nguyên đánh giá/notification riêng, có lifecycle và provisioning khác.

**17. Khi export một UI hotfix, vì sao không nên thay toàn bộ JSON source ngay?**  
UI export có thể chứa schema migrations, metadata và thay đổi song song. Cần review diff, giữ UID/datasource/link và chỉ đưa thay đổi có chủ đích vào nguồn.

**18. “CI xanh” có đủ chứng minh dashboard đã cập nhật production không?**  
Không. Cần xác nhận file/artifact đã deploy, Grafana runtime đã đọc, query/datasource hoạt động và quyền/links đúng.

**19. Một dashboard khớp source nhưng No data; nên làm gì?**  
Kiểm tra datasource UID/backend, tenant, metric/label schema, scrape, retention, time range và permissions. Không coi mọi No data là JSON drift.

**20. Khi incident cần sửa nhanh một dashboard managed, hành động nào phù hợp nhất?**  
Xác minh owner/source và emergency-change policy; nếu được phép, thử/áp hotfix trong phạm vi an toàn, ghi rõ runtime diff rồi đưa vào source/review/deploy hoặc rollback. Không coi UI Save là điểm kết thúc.

### 15.1. Bài tập ra quyết định ngắn

Đọc từng tình huống và nêu nơi nên chỉnh:

| Tình huống | Hướng xử lý |
| --- | --- |
| Chỉ muốn xem checkout trong 15 phút vừa qua | Chọn time picker/variable hoặc chia sẻ link; không cần sửa source |
| Dashboard UI-managed của phòng lab cần đổi legend | Edit → Save, ghi lại review/backup theo policy |
| Dashboard production file-provisioned cần sửa label matcher | Sửa JSON source, review và deploy |
| Dashboard Terraform-managed bị một user chỉnh UI | Kiểm tra drift/plan, quyết định đưa thay đổi vào config hay revert |
| Operator-managed dashboard bị controller liên tục thay lại | Xem custom resource và controller ownership |
| Grafana mới không có Tempo datasource | Provision/configure Tempo đúng quyền, không chỉ đổi màu panel |
| UI hotfix đáng giữ nhưng Git còn bản cũ | Export/diff, PR source, apply và readback |
| Dashboard nhận đúng dữ liệu nhưng link từ Loki sang Tempo 404 | Kiểm tra target UID/Trace ID/retention/tenant và data link config |

Nếu câu trả lời cho mọi tình huống đều là “chỉnh UI nhanh nhất”, người học chưa phân biệt được ownership và vòng đời cấu hình.

## 16. Tài liệu tham khảo và giới hạn phiên bản

Các nguồn chính thức để đối chiếu cấu hình và hành vi trong môi trường đang sử dụng:

1. [Grafana — Provision dashboards and data sources](https://grafana.com/docs/grafana/latest/administration/provisioning/): file provisioning, provider fields như `allowUiUpdates`, `disableDeletion` và update intervals.
2. [Grafana — Dashboards](https://grafana.com/docs/grafana/latest/dashboards/): tạo, quản lý và chỉnh sửa dashboard, import/export và các quyền liên quan.
3. [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/): cấu trúc dữ liệu, UID, panels và fields của dashboard JSON.
4. [Grafana — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/): folder/dashboard roles và quyền xem/sửa.
5. [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/): giữ time/variables khi drill down, và các rủi ro khi đổi UID hoặc name.
6. [Grafana — Provision alerting resources](https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/): vòng đời alert rules/contact points/policies khác dashboard.
7. [Terraform Registry — Grafana dashboard resource](https://registry.terraform.io/providers/grafana/grafana/latest/docs/resources/dashboard): `grafana_dashboard`, dashboard config_json và cách quản lý bằng Terraform.
8. [Grafana Operator documentation](https://grafana.github.io/grafana-operator/): dashboards dưới dạng Kubernetes resources và cơ chế reconcile.
9. [Grafana — Observability as Code](https://grafana.com/docs/grafana/latest/as-code/observability-as-code/): hướng dẫn các workflow quản trị observability bằng mã và tính năng theo edition/version.
10. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): metric/label scope để review dashboard queries đúng nghĩa.
11. [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/): kiểm tra queries/log stream labels sau khi triển khai dashboard.
12. [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): kiểm tra span/resource attribute filters và liên kết traces.

**Giới hạn áp dụng:** các URL tài liệu dùng `/latest/` có thể phản ánh Grafana mới hơn phiên bản tại doanh nghiệp. UI button, API payload, Git Sync, Terraform provider, Operator CRD và file provisioning behavior khác theo version, edition, quyền và cấu hình triển khai. Hãy dùng tài liệu đúng phiên bản và chạy thử trong staging/sandbox trước khi áp dụng production. Các file YAML/JSON, query, UID, commit và đường dẫn trong bài chỉ là **ví dụ**; không phải kết quả kiểm chứng từ môi trường thật của người học.

## Ghi nhớ

**Mã nguồn và UI không phải lúc nào cũng có quyền quyết định ngang nhau.** Dashboard quản lý trực tiếp trên UI thường lưu thay đổi vào Grafana; dashboard quản lý bằng mã có source of truth ở JSON/Git, Terraform, Kubernetes CR hoặc workflow tương ứng. Với file provisioning, `allowUiUpdates: false` chặn UI Save theo thông lệ; `allowUiUpdates: true` có thể cho Save nhưng **không ghi ngược file nguồn**, vì vậy cập nhật provisioning có thể ghi đè. Terraform và Operator cũng có cơ chế phát hiện/điều chỉnh drift riêng, không nhất thiết chạy cùng nhịp. Khi sửa một panel, hãy xác định **owner, source, quyền, cơ chế deploy và rollback** trước; dùng UI để thử khi được phép, đưa thay đổi hợp lệ trở lại nguồn, review, deploy và **đọc lại runtime**. Giữ UID, datasource, variable, link và quyền truy cập đúng — và đừng coi một nút Save thành công là bằng chứng rằng cấu hình đã được quản lý bền vững.
