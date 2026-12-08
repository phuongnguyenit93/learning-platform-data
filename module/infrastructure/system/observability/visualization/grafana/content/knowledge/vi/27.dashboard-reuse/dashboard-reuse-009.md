# Theo dõi lịch sử thay đổi và khôi phục phiên bản khi cần

## 1. Mục tiêu: dashboard là công cụ vận hành cần có đường quay lại

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống. Trong chương **Tái sử dụng dashboard**, bài này tập trung vào cách **theo dõi lịch sử thay đổi của dashboard, hiểu tác động của mỗi lần sửa và khôi phục phiên bản phù hợp khi cần**.

Một dashboard có thể đang được dùng trong ca trực để theo dõi checkout. Sau khi ai đó chỉnh PromQL, đổi biến `environment`, sửa đơn vị p95 hoặc thêm transformation, biểu đồ bỗng hiển thị No data hoặc cảnh báo tình trạng sai. Nếu không biết **ai đã lưu phiên bản nào, thay đổi gì và nguồn cấu hình thực sự nằm ở đâu**, việc khôi phục có thể còn gây thêm sự cố.

Khôi phục không đơn giản là bấm nút Restore. Người trực cần:
- Xác định lỗi do **thay đổi dashboard** hay do **datasource/telemetry**.
- Xác định dashboard có được chỉnh trực tiếp trong UI hay được **provision từ file/Git**.
- Tìm **phiên bản tốt gần nhất**, xem diff và ghi lại lý do rollback.
- Bảo vệ những thay đổi hợp lệ xuất hiện sau đó.
- Khôi phục đúng đối tượng, đúng quyền và đúng môi trường.
- Kiểm tra panel queries, variables, data links, permissions và liên kết Loki/Tempo sau khôi phục.
- Ghi nhận bằng chứng và đường quay lại nếu bản khôi phục cũng có vấn đề.

Sau bài này, bạn có thể:
1. Phân biệt **dashboard version history**, backup/export JSON, Git history và audit log.
2. Đọc thông tin revision, so sánh thay đổi có ý nghĩa vận hành và lựa chọn điểm khôi phục.
3. Khôi phục dashboard qua Grafana UI khi lịch sử được hỗ trợ và có quyền.
4. Xử lý dashboard dùng **file provisioning hoặc GitOps** mà UI không phải nguồn sự thật.
5. Giữ ổn định **dashboard UID, datasource UIDs, variables, links và panel identities** khi tái sử dụng hoặc rollback.
6. Đánh giá tác động và kiểm tra hồi quy sau khôi phục.
7. Thực hiện một quy trình rollback có kiểm soát trong tình huống sự cố, không làm mất vết thay đổi.

> **Phạm vi:** Tên nút/đường dẫn của các thao tác Versions, History, Compare, Restore, Save, Provisioning có thể khác theo phiên bản Grafana, quyền người dùng và cách quản trị dashboards. Hãy xác minh trong phiên bản triển khai thực tế. Ví dụ không giả định Grafana có thể tự rollback cả nguồn Prometheus/Loki/Tempo, alert rules hoặc lịch sử dữ liệu.

## 2. Bốn loại “lịch sử” dễ nhầm lẫn

| Cơ chế | Ghi nhận gì? | Mục đích chính | Không bảo đảm điều gì? |
| --- | --- | --- | --- |
| **Dashboard version history trong Grafana** | Các revision của nội dung dashboard đã lưu theo cơ chế Grafana | So sánh, xem lại và khôi phục một revision dashboard | Không backup toàn bộ datasource hoặc hệ thống |
| **Export dashboard JSON** | Một bản mô tả dashboard tại thời điểm export | Di chuyển, lưu dự phòng hoặc review cấu hình | Không tự chứa mọi datasource, plugin, secrets và quyền |
| **Git history của dashboard-as-code** | Các commits, diffs, reviews, tags của JSON/provisioning files | Nguồn sự thật, audit thay đổi, CI/CD rollback | Không chứng minh phiên bản runtime đang chạy đã được reconcile |
| **Audit/activity logs** | Hoạt động người dùng/hệ thống khi tính năng/edition hỗ trợ | Điều tra ai thao tác gì, lúc nào | Không nhất thiết chứa đủ JSON để restore |

Một snapshot ảnh chụp dashboard, một link chia sẻ trạng thái hoặc một log “user edited dashboard” **không tương đương** một bản cấu hình có thể phục hồi hoàn chỉnh.

**Quy tắc:** Nếu dashboard do Grafana DB quản lý, version history trong UI thường là điểm bắt đầu; nếu dashboard được provision từ Git/file, **repository và cơ chế triển khai** thường là nguồn cần sửa/rollback. Trong cả hai trường hợp, kiểm tra backup và phạm vi dữ liệu trước khi thao tác.

## 3. Một dashboard có những định danh và thành phần nào?

Trước khi restore, cần phân biệt:

| Thuộc tính/thành phần | Vai trò | Vì sao quan trọng khi khôi phục |
| --- | --- | --- |
| **Dashboard UID** | Định danh ổn định để mở dashboard qua URL/API trong tổ chức | Phải giữ nếu muốn các liên kết hiện có tiếp tục hoạt động |
| **Dashboard ID** | Định danh nội bộ dạng số trong một Grafana instance, có thể khác giữa môi trường | Không dùng làm khóa portable giữa dev/prod |
| **Version/revision** | Số revision của dashboard đã lưu theo cơ chế Grafana | Dùng để so sánh các lần chỉnh |
| **Title** | Tên hiển thị | Có thể đổi mà UID vẫn giữ |
| **Folder** | Vị trí quản lý và ảnh hưởng quyền truy cập | Phải kiểm tra riêng, không giả định restore nội dung sẽ đổi lại mọi quyền |
| **Panel ID** | Định danh của một panel bên trong dashboard | Liên quan panel links và references |
| **Datasource UID** | Tham chiếu datasource Prometheus/Loki/Tempo | Đổi môi trường có thể khiến panel không tìm đúng datasource |
| **Variables** | Scope service/environment/region/instance | Sai default hoặc query variable dễ tạo No data |
| **Transformations/overrides** | Cách kết hợp, đổi tên, tính toán và trình bày fields | Có thể khiến số liệu nhìn sai dù query đúng |
| **Data links/annotations** | Điều hướng và dấu sự kiện | Khôi phục bản cũ có thể làm link, annotation config thay đổi |

Ví dụ cấu trúc JSON rút gọn, **chỉ để giải thích metadata**, không phải file dashboard hoàn chỉnh:

```json
{
  "uid": "checkout-observability",
  "title": "Checkout · Service Overview",
  "version": 18,
  "schemaVersion": 41,
  "tags": ["checkout", "observability"],
  "panels": [
    {
      "id": 1,
      "title": "HTTP 5xx ratio",
      "type": "timeseries",
      "datasource": {"type": "prometheus", "uid": "prom-prod"},
      "targets": []
    }
  ]
}
```

`version` là metadata revision, còn `schemaVersion` thường thể hiện phiên bản schema của dashboard JSON, **không phải** “bản dashboard tốt thứ 41”. Các giá trị trong JSON trên là ví dụ; version/schemaVersion thực tế do Grafana và cấu hình quyết định.

### 3.1. Dashboard content khác nhau với dashboard instance

Cùng một JSON được import vào hai Grafana instances có thể có:
- Dashboard ID khác nhau.
- Folder hoặc permission khác nhau.
- Datasource UIDs khác nhau.
- Plugin versions và features khác nhau.
- Biến hoặc queries trả kết quả khác do data schemas khác.

Bởi vậy, rollback JSON thành công về mặt cú pháp **không đồng nghĩa** dashboard hoạt động giống môi trường gốc.

## 4. Khi nào dashboard tạo revision?

Trong quy trình chỉnh trực tiếp bằng UI, các thay đổi thường chỉ trở thành một revision có thể tham chiếu khi được **Save** theo cơ chế của Grafana:
1. Mở dashboard ở chế độ view.
2. Chuyển sang edit và đổi một panel, query, variable, link hoặc layout.
3. Xem preview kết quả.
4. Nhấn Save dashboard / lưu thay đổi nếu được phép.
5. Grafana lưu dashboard và có thể ghi thêm một version vào lịch sử theo cơ chế hỗ trợ.

Thao tác mở dashboard, đổi time picker, chọn một variable để điều tra, zoom một biểu đồ hoặc thay thời gian xem thường **không phải** lúc nào cũng tạo revision mới. Trạng thái tạm thời của người dùng trong phiên xem khác với nội dung dashboard đã được lưu. Nếu người dùng **lưu default biến hoặc time range** vào dashboard, đó mới có thể là thay đổi nội dung có revision.

Không suy từ việc “tôi thấy panel đã đổi” ra rằng server đã lưu vĩnh viễn. Hãy reload trong phiên kiểm thử và kiểm tra History/version hoặc saved state.

## 5. Quy trình quản lý thay đổi: từ đề xuất đến rollback

```mermaid
flowchart TD
    A["Đề xuất chỉnh dashboard"] --> B["Ghi baseline: UID, version, mục tiêu"]
    B --> C["Chỉnh trên bản sao/dev nếu có thể"]
    C --> D["Kiểm tra query, variables, links, units"]
    D --> E{"Nguồn sự thật ở đâu?"}
    E -->|Grafana-managed| F["Save có mô tả thay đổi"]
    E -->|Git/file provisioned| G["Commit, review, deploy nguồn Git/file"]
    F --> H["Theo dõi panels và phản hồi"]
    G --> H
    H --> I{"Có regression?"}
    I -->|Không| J["Giữ bản mới, ghi nhận kết quả"]
    I -->|Có| K["So sánh revision và đánh giá tác động"]
    K --> L["Khôi phục đúng nguồn"]
    L --> M["Reload, kiểm chứng và ghi log sự cố"]
```

Dashboard dùng để vận hành sự cố cần quản lý thay đổi như một công cụ hỗ trợ quyết định: **ai đổi, đổi gì, vì sao, đã kiểm tra gì và quay lại bằng cách nào**. Cấu trúc càng được tái sử dụng nhiều teams, nguy cơ một thay đổi nhỏ gây ảnh hưởng rộng càng lớn.

## 6. Xác định Grafana-managed hay provisioned trước khi restore

Đây là bước bắt buộc trong thực hành.

### 6.1. Grafana-managed dashboard

Dashboard được tạo/chỉnh và lưu trong Grafana, thông qua UI/API theo quyền được cấp. Với dashboard có lịch sử phiên bản được hỗ trợ, thao tác **Dashboard history / Versions** có thể cho phép xem revision và khôi phục một bản cũ.

### 6.2. File-provisioned dashboard

Dashboard được Grafana tải từ files theo cấu hình provisioning. Nội dung hiệu lực có thể được đồng bộ lại khi Grafana phát hiện file thay đổi hoặc reload/restart, tùy cách cấu hình.

Nếu provisioning đặt `allowUiUpdates: false`, UI có thể không cho lưu chỉnh sửa đối với dashboard đó. Nếu `allowUiUpdates: true`, UI có thể cho phép lưu tạm vào database, **nhưng thay đổi đó không được ghi trở lại file nguồn** và có thể bị thay thế ở lần provisioning update tiếp theo.

Do đó, “tôi đã Restore trong UI và thấy panel bình thường” không đủ nếu file/Git vẫn giữ cấu hình lỗi. Phải sửa **nguồn provisioning** rồi xác minh dashboard runtime sau reconcile.

### 6.3. Dashboard do GitOps/automation quản lý

Một repository, CI/CD, Terraform hoặc operator có thể quản lý dashboard. Khi đó:
- Repository/configuration state có thể là nguồn chính.
- Sửa tay UI có nguy cơ bị pipeline ghi đè.
- Rollback cần revert commit/tag hoặc rollback release, sau đó triển khai lại đúng môi trường.
- Phải kiểm tra **deployed version** thực sự, không chỉ Git HEAD.

Không mặc định mọi dashboard trong Grafana đều cùng một cơ chế. Nếu không biết dashboard nào quản lý nội dung, hỏi người sở hữu hoặc đọc thông tin quản trị được phân quyền; đừng thử restore trên production để tự khám phá.

## 7. Tìm lịch sử phiên bản trong Grafana UI

Với dashboard cho phép xem lịch sử:
1. Mở đúng dashboard từ URL/UID hoặc thư mục đã xác minh.
2. Ghi lại title, UID, folder, environment và version hiện hành nếu UI cung cấp.
3. Mở Dashboard Settings / menu dashboard / khu vực **Versions, Version history hoặc History** tương ứng với phiên bản triển khai.
4. Kiểm tra danh sách các revisions: timestamp, người chỉnh, mô tả thay đổi nếu có.
5. Chọn revision muốn xem; đọc metadata và các thay đổi được UI cho phép hiển thị.
6. Dùng tính năng compare/diff nếu có, hoặc export những revision khả dụng và so bằng công cụ đã được phê duyệt.
7. **Chưa bấm Restore** cho tới khi xác nhận nguồn sự thật, phạm vi và phương án quay lại.

Không khẳng định bất kỳ nhãn nút hay vị trí menu nào áp dụng cho mọi phiên bản. Quyền, edition và plugin có thể khiến phần History không hiện hoặc bị giới hạn.

### 7.1. Nếu không có giao diện History

Các khả năng:
- Không đủ quyền xem dashboard/version history.
- Dashboard provisioned hoặc được quản lý ngoài UI.
- Triển khai/phiên bản không có lịch sử được giữ cho dashboard đó.
- Revision quá cũ không còn trong dữ liệu hiện có.
- Bạn đang mở bản copy khác UID, không phải dashboard gốc.
- Kết nối Grafana backend hoặc quyền tổ chức bị giới hạn.

Không mặc định “không có History” là “không có cách rollback”. Kiểm tra backups, exports và Git history theo quy trình của tổ chức; cũng không tự cho rằng Git history có đủ nếu trước đây dashboard chỉ chỉnh UI.

## 8. Đọc metadata của revision: thời gian, tác giả, mô tả

Một danh sách revision thường có ý nghĩa vận hành khi biết:

| Metadata | Câu hỏi cần trả lời |
| --- | --- |
| **Revision/version number** | Đây là bản trước hay sau lần lỗi xuất hiện? |
| **Timestamp** | Có trùng thời điểm dashboard bắt đầu sai không? Timezone nào? |
| **Author/editor** | Ai thực hiện thao tác? Có thể trao đổi mục tiêu? |
| **Save message** | Thay đổi dự định để làm gì, có liên quan incident không? |
| **Diff/content** | Query/variables/units/panel links thực sự khác ở đâu? |
| **Deployment reference** | Commit/release nào đã đưa thay đổi vào runtime? |
| **Current runtime** | Version đang được người trực xem có đúng revision đó không? |

Timestamps và mô tả chỉ là **bằng chứng tương quan**. Dashboard lỗi ngay sau 14:10 không đủ chứng minh revision lúc 14:08 là nguyên nhân; datasource cũng có thể ngừng ingest cùng lúc. Phải so query, result và thay đổi cụ thể.

Ví dụ nhật ký thay đổi tốt:

```text
2026-12-08 14:08 +07:00
Dashboard UID: checkout-observability
Thay đổi: HTTP 5xx ratio - từ ratio tổng sang ratio theo service
Lý do: tách nguồn lỗi giữa checkout và payment
Kiểm tra: request numerator/denominator; 15m và 6h; prod/staging
Kế hoạch rollback: revision 17 nếu panel báo số liệu bất thường
Người phê duyệt: dashboard owner / on-call lead
```

Đây là mẫu ghi chép, không phải cam kết UI tự lưu mọi trường trên. Nếu Grafana chỉ có Save message ngắn, có thể lưu chứng cứ chi tiết trong ticket/PR theo quy trình đội.

## 9. Compare revisions: ưu tiên diff có tác động tới cách hiểu số liệu

Không phải thay đổi nào cũng quan trọng ngang nhau. Đổi kích thước panel có thể ít rủi ro hơn đổi PromQL error ratio, nhưng cũng có trường hợp bố cục che mất thông báo critical.

| Thành phần thay đổi | Rủi ro vận hành | Kiểm tra cần làm |
| --- | --- | --- |
| **Query/PromQL/LogQL/TraceQL** | Đổi numerator, denominator, scope hoặc unit | Chạy old/new trong Explore cùng time window |
| **Datasource UID** | Trỏ nhầm prod/staging hoặc datasource không tồn tại | Xác minh datasource/tenant/permissions |
| **Dashboard variables** | Default/filter khác làm No data hoặc mở scope quá rộng | Thử single, multi, All, regex interpolation |
| **Transformations** | Join/group/Reduce có thể đổi grain, cộng trùng | Inspect Data trước/sau |
| **Field units/thresholds** | Đổi seconds thành milliseconds hoặc percent 0–1/0–100 | Xem raw values và overrides |
| **Legend/alias** | Các series bị đặt trùng tên, che nhãn service | Kiểm tra output labels, legend collisions |
| **Panel visibility/layout** | Mất panel critical trong ca trực | Thử view trên màn hình thường dùng |
| **Data links** | Mở nhầm Loki/Tempo dashboard, bỏ context thời gian | Click kiểm tra trên datasource thật |
| **Time range/refresh** | Spike bị che hoặc query quá nặng | So các cửa sổ và freshness nguồn |
| **Folder/permissions** | Viewer không còn thấy dashboard | Kiểm tra quyền riêng với content rollback |

Khi compare JSON, đừng chỉ nhìn số dòng khác biệt. Một thay đổi trong matcher từ `environment="prod"` sang `environment=~".*"` có thể khiến query trả cả non-prod. Ngược lại, thay đổi thứ tự fields, format JSON hoặc schemaVersion có thể tạo diff dài mà không đổi ý nghĩa của panel.

## 10. Lựa chọn phiên bản khôi phục: “gần nhất” chưa chắc “đúng nhất”

Giả sử lịch sử dashboard:

| Revision | Tình trạng giả định | Thay đổi |
| --- | --- | --- |
| 21 | Đang chạy, có lỗi | Thay label `http_status` bằng `status_code` sai schema |
| 20 | Có cải thiện hợp lệ | Bổ sung panel DB pool và sửa data link |
| 19 | Stable | Sửa threshold p95 đúng unit |
| 18 | Cũ hơn | Chưa có panel DB pool |
| 17 | Cũ nhất trong ví dụ | Trước khi chuẩn hóa dashboard variables |

Nếu lỗi ở revision 21 chỉ là một query matcher, **khôi phục toàn dashboard về revision 18** sẽ làm mất các cải thiện ở 19 và 20. Lựa chọn:
- Sửa riêng panel query rồi lưu một revision mới.
- Restore revision 20 nếu xác minh nó là bản tốt và các thay đổi sau đó không cần giữ.
- Nếu phải restore xa hơn, ghi nhận các thay đổi hợp lệ cần áp dụng lại theo quy trình.

**Version rollback không thay thế phân tích diff.** Mục tiêu là loại bỏ lỗi với ít thay đổi phụ nhất, không nhất thiết quay về bản cũ nhất.

### 10.1. Cân nhắc khi đang incident

Trong P1, tốc độ khôi phục quan trọng. Tuy nhiên:
- Ghi lại revision hiện tại và lý do rollback.
- Xác nhận bản mục tiêu không chứa lỗi khác đã biết.
- Phối hợp với người đang chỉnh dashboard để tránh thay đổi chồng nhau.
- Nếu nhiều on-call đang mở dashboard, thông báo tác động và thời điểm restore.
- Có phương án roll-forward nếu bản cũ không phù hợp datasource hiện tại.

## 11. Trước restore: ghi baseline và bảo toàn chứng cứ

Một rollback an toàn bắt đầu bằng một “checkpoint”:

1. Xác nhận dashboard UID, title, folder và môi trường.
2. Ghi revision hiện tại và revision dự kiến.
3. Mở diff và tóm tắt các panel/variables sẽ thay đổi.
4. Nếu được phép, **export current dashboard JSON** hoặc lưu bản cấu hình vào backup được quản lý.
5. Ghi link ticket/incident và lý do thay đổi.
6. Kiểm tra người khác có đang làm việc trên dashboard đó không.
7. Xác nhận loại nguồn: UI-managed, file provisioning, GitOps, Terraform/operator.
8. Kiểm tra quyền Viewer/Editor/Admin và quyền folder tương ứng.
9. Định nghĩa kiểm thử sau khôi phục: 5xx ratio, p95, RPS, variable prod, Loki/Tempo links.
10. Chuẩn bị rollback của chính rollback nếu kết quả không đúng.

Export JSON trước khi restore không phải lúc nào cũng bắt buộc trong mọi quy trình nhưng là biện pháp hữu ích để bảo toàn trạng thái hiện tại nếu lịch sử bị giới hạn hoặc cần so nội dung sâu. Bảo vệ file export vì nó có thể chứa queries, internal URLs hoặc thông tin topology; không chia sẻ ra ngoài nơi được phép.

## 12. Khôi phục qua Grafana UI: quy trình có kiểm soát

Dùng khi dashboard được quản lý phù hợp bởi Grafana và UI có chức năng restore.

### Bước 1 — Xác minh đúng dashboard

Mở dashboard từ UID/link đã xác minh. Kiểm tra folder, title, datasource và environment. Đừng restore bản dashboard “gần giống” trong folder khác chỉ vì tên trùng.

### Bước 2 — Tìm revision tốt

Mở History/Versions, xác định revision trước lỗi, đọc diff và kiểm tra thay đổi ở các versions kế tiếp. Đặc biệt xem queries, variables, datasource UID, units và links.

### Bước 3 — Chụp baseline

Ghi lại current revision, thời điểm, người xử lý, triệu chứng. Export JSON/bản sao nếu quyền cho phép. Thông báo các bên liên quan theo mức độ ảnh hưởng.

### Bước 4 — Thực hiện restore theo UI

Chọn revision mục tiêu và dùng thao tác Restore/Revert tương ứng. Đọc kỹ xác nhận về phạm vi thay đổi. Nếu UI yêu cầu save/confirm thêm, hoàn tất theo quy trình. Không chỉnh sửa cùng lúc trong tab khác vì có thể gặp xung đột phiên bản.

### Bước 5 — Reload và xác minh

Reload dashboard và mở History (nếu có) để xác nhận bản runtime đã thay đổi. **Không giả định lịch sử cũ bị xóa**; nhiều cơ chế khôi phục lưu một revision mới có nội dung của bản trước. Kiểm tra UID và query output.

### Bước 6 — Kiểm thử với Viewer

Mở bằng tài khoản/role tương ứng người trực ca. Chọn các variables và time range hay dùng. Kiểm tra quyền đọc datasource, data links, annotations và layout. Editor thấy dữ liệu không chứng minh Viewer cũng thấy.

### Bước 7 — Ghi nhận kết quả

Ghi revision mục tiêu, revision/runtime mới (nếu có), diff, người xử lý, thời điểm, kết quả kiểm thử và điều kiện để roll-forward. Đóng ticket khi dashboard phục hồi chức năng.

**Lưu ý:** Nếu UI thiếu Restore hoặc thao tác bị từ chối do quyền/provisioning, không tìm cách vượt quyền. Chuyển sang đường Git/file/backup phù hợp.

## 13. Kiểm tra sau restore: dashboard “mở được” chưa phải “đúng”

Một dashboard có thể load bình thường nhưng vẫn sai logic. Nên kiểm tra theo nhiều lớp:

| Lớp | Kiểm chứng |
| --- | --- |
| **Identity** | Đúng UID, title, folder và URL chia sẻ |
| **Access** | Viewer/Editor có quyền phù hợp trên folder và datasources |
| **Datasource** | Prometheus, Loki, Tempo đúng environment/tenant |
| **Metric semantics** | RPS = rate(counter), error ratio có mẫu số, p95 có histogram phù hợp |
| **Units** | seconds/ms, percent 0–1/0–100, bytes, req/s đúng |
| **Variables** | Default, single/multi/All, interpolation đúng |
| **Time controls** | Last 15m/6h, absolute incident window, refresh và timezone |
| **Transformations** | Join/grain/reduce không đếm trùng, không làm rơi series |
| **Links** | Dashboard links, panel links, logs-to-trace và trace ID đúng |
| **Layout** | Panel critical còn thấy, responsive đủ dùng |
| **History** | Trạng thái mới đã được lưu và có phương án quay lại |

Với panel quan trọng, mở **Inspect → Query/Data** hoặc Explore theo UI hỗ trợ để xem kết quả raw. Không đánh giá chỉ bằng màu sắc hoặc một con số Stat có thể đang hiển thị cache/No data mapping.

## 14. Restore dashboard không khôi phục toàn bộ hệ thống quan sát

Phạm vi khôi phục phải được hiểu rõ:

- Dashboard version history khôi phục **nội dung dashboard** (tùy cơ chế).
- Nó **không** tự khôi phục metric đã mất ở Prometheus.
- Nó **không** tự làm Loki ghi lại log entries đã hết retention.
- Nó **không** tạo lại Tempo spans bị drop do sampling/export.
- Nó **không** tự sửa labels, schema hoặc metric names sau deploy mới.
- Nó **không** đảm bảo khôi phục datasource credentials, RBAC/folder permissions, plugins hoặc secrets.
- Nó **không** nhất thiết rollback alert rules, contact points, notification policies hay provisioning resources được quản lý riêng.
- Nó **không** tự chỉnh Git/provisioning source nếu dashboard đang do hệ thống khác quản lý.

Nếu dashboard bản cũ query `http_requests_total` nhưng ứng dụng mới chỉ còn `http_server_requests_seconds_count`, restore có thể làm panel No data. Trong trường hợp đó, **sửa query/restore phù hợp schema mới** có thể tốt hơn khôi phục nguyên xi một JSON cổ.

### 14.1. Tách “dashboard regression” khỏi “telemetry regression”

Một dấu hiệu để phân biệt:
- Panel lỗi, nhưng cùng query cũ vẫn trả dữ liệu trong Explore → có thể là UI settings/transform/variables.
- Panel và Explore cùng No data, scrape target DOWN → vấn đề dữ liệu/datasource.
- Prometheus đúng, Grafana datasource trỏ nhầm staging → cấu hình datasource/variable.
- Logs có trace ID nhưng Tempo không tìm thấy → sampling/retention/tenant/export, không tự sửa bằng dashboard history.
- Panel p95 đổi đột ngột sau threshold/unit edit → có thể chỉ là format, nhưng vẫn phải kiểm tra raw values.

**Không dùng restore như thay thế cho việc xác định vấn đề ở lớp nào.**

## 15. Dashboard provisioning từ file: vì sao UI restore có thể bị ghi đè?

Ví dụ cấu hình provider minh họa trong Grafana provisioning:

```yaml
apiVersion: 1

providers:
  - name: application-dashboards
    orgId: 1
    folder: "Application Observability"
    type: file
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /etc/grafana/provisioning/dashboards/application
```

Ví dụ trên biểu diễn ý tưởng: Grafana đọc dashboard definitions từ đường dẫn có sẵn trong môi trường Grafana. Nó **không** phải quy định mọi cluster có đúng path, folder hay policy đó. File cấu hình và JSON dashboard nằm trong nguồn triển khai được quản lý, không phải nội dung bạn chỉnh tùy tiện trên server production.

### 15.1. `allowUiUpdates: false`

Khi không cho UI updates, Grafana thường chặn việc lưu dashboard được provision bằng UI. Lúc đó hành động phù hợp:
1. Xác định file/commit đang quản lý dashboard.
2. So diff và xác minh điểm rollback.
3. Tạo PR/review theo quy trình.
4. Deploy/reconcile lại từ nguồn đó.
5. Kiểm tra dashboard runtime và datasource references.

Không cố tìm một đường API khác để vượt qua giới hạn UI. Giới hạn tồn tại để giữ **một nguồn sự thật**.

### 15.2. `allowUiUpdates: true` không có nghĩa “file tự cập nhật”

Với file provisioning, cho UI update có thể cho phép chỉnh và lưu dashboard vào Grafana database. Nhưng thay đổi **không được viết trở lại file provisioning**, và một lần Grafana nạp lại cấu hình file cập nhật có thể ghi đè chỉnh sửa UI. Bởi vậy:
- Đừng dựa vào một lần save UI để coi rollback đã bền vững.
- Sửa source file/Git nếu source đó vẫn quản lý dashboard.
- Kiểm tra trạng thái sau khi reconcile/restart có kiểm soát.
- Báo rõ “UI hotfix tạm thời” nếu tổ chức cho phép, và có kế hoạch đồng bộ source.

Nếu một dashboard cứ “tự đổi lại” sau khi restore, rất có thể có provisioner/controller hoặc CI/CD đang tái áp dụng desired state. Điều tra nguồn điều phối trước khi tiếp tục thao tác tay.

## 16. Git history: xem thay đổi trước khi rollback nguồn

Với dashboard được quản lý dưới dạng JSON trong Git, câu hỏi chính là:
- Commit nào làm thay đổi dashboard?
- Sự khác biệt có liên quan query, variables, datasources hay layout?
- Commit đó có thực sự được deploy sang môi trường đang gặp lỗi?
- Có thay đổi hợp lệ nào sau commit cần giữ lại?

Các lệnh ví dụ dưới đây **chỉ minh họa cách đọc Git history**, thực hiện trong bản sao repository được phép, không phải trong tệp lesson hay production:

```bash
git log --oneline -- dashboards/checkout.json
git show --stat <commit-id> -- dashboards/checkout.json
git diff <good-commit> <current-commit> -- dashboards/checkout.json
```

`<commit-id>`, `<good-commit>` và `<current-commit>` là placeholder; thay bằng commit IDs đã xác minh.

### 16.1. Rollback bằng PR/revert, tránh xóa lịch sử

Trong repository dùng branch bảo vệ, hướng thường an toàn:
1. Tạo nhánh sửa lỗi từ trạng thái phù hợp.
2. Revert commit gây lỗi hoặc chỉnh lại phần JSON cần thiết.
3. Review diff với dashboard owner/on-call.
4. Chạy validation/lint/preview nếu pipeline có hỗ trợ.
5. Merge và deploy qua kênh được phê duyệt.
6. Xác minh Grafana runtime hiển thị phiên bản mong muốn.

Một ví dụ thao tác Git để tạo **commit đảo ngược** sau khi đã xác định commit gây lỗi:

```bash
git revert <bad-commit>
```

Đây chỉ là cú pháp minh họa; đừng chạy lệnh nếu chưa xem diff, dependencies và chính sách branch. `git revert` tạo commit mới đảo tác động của commit cũ; khác với `git reset --hard` có thể làm mất thay đổi trong working tree và gây vấn đề nếu dùng trên branch dùng chung.

Nếu một commit đụng nhiều dashboards hoặc provisioning resources, phải review phạm vi rollback. Không revert toàn bộ release chỉ để sửa một panel nếu đã có cách sửa hẹp hơn, trừ khi rủi ro và thời gian buộc phải chọn rollback lớn.

### 16.2. Lịch sử Git không khẳng định runtime đã đổi

CI/CD có thể thất bại, controller chưa sync hoặc chọn sai branch/tag. Vì vậy, sau deploy:
- Xác minh dashboard UID và nội dung query trong Grafana.
- Xác minh timestamp/source revision của deploy nếu platform cung cấp.
- Thử reload và kiểm tra query output.
- Đối chiếu revision Git với bản runtime, không chỉ dựa vào trạng thái PR “Merged”.

## 17. Export/import JSON: bản sao và điểm phục hồi bên ngoài History

Nếu UI/Git history không đủ, việc export JSON có thể giúp giữ cấu hình trước khi thay đổi hoặc đưa dashboard sang môi trường khác.

### 17.1. Khi export

1. Chọn đúng dashboard và xác nhận UID.
2. Export dashboard JSON theo UI/chức năng chính thức được hỗ trợ.
3. Ghi ngày giờ, môi trường, nguồn và revision hiện tại.
4. Lưu tại nơi có kiểm soát truy cập và thời hạn giữ phù hợp.
5. Kiểm tra file có chứa cấu hình cần thiết, không giả định toàn bộ tài nguyên liên quan cũng nằm trong đó.
6. Không đưa token, password, internal secrets hoặc dữ liệu nhạy cảm vào bản export.

### 17.2. Khi import/restore JSON

Cẩn thận:
- Trùng **UID** có thể dẫn đến update/overwrite dashboard hiện có nếu thao tác và quyền cho phép.
- Thay UID có thể tạo dashboard mới nhưng làm đứt links cũ hoặc tạo bản trùng.
- `id` nội bộ không portable giữa instances; quy trình import có thể yêu cầu bỏ/đặt `null` tùy format/API.
- `version` và `schemaVersion` có vai trò khác nhau; không tự tăng/giảm để “ép rollback” khi chưa hiểu contract.
- Datasource UID trong JSON có thể không tồn tại ở môi trường đích.
- Panel plugins, transformations, variables và permissions có thể không tương thích.
- Folder và quyền quản trị có thể được thiết lập ngoài dashboard JSON.

Đừng dùng import JSON đè production chỉ vì phiên bản lịch sử không mở được. Có thể **import vào bản sao/sandbox trước**, kiểm tra queries và links, rồi áp dụng theo quy trình.

### 17.3. Backup đủ cho khôi phục thật sự phải có khả năng kiểm chứng

Một file JSON cũ nhưng chưa từng thử import không chắc là backup hữu ích. Nên kiểm tra định kỳ:
- Có mở được trên phiên bản Grafana mục tiêu?
- Datasources đúng UID/type?
- Variables và templating còn trả kết quả?
- Panels dùng plugins đã có?
- Dashboard UID và folder mapping nhất quán?
- Người Viewer thấy các dữ liệu dự kiến?

## 18. Dashboard APIs và tự động hóa version restore

Grafana có các HTTP APIs để thao tác với dashboard/versions tùy phiên bản. Với tổ chức có automation, có thể dùng API để:
- Đọc nội dung dashboard đang chạy và version metadata.
- So sánh JSON của hai mốc.
- Lưu backup.
- Áp dụng bản được duyệt.
- Kiểm chứng dashboard và ghi audit.

**Không hard-code endpoint REST hoặc request body từ một ví dụ đời cũ** nếu chưa tra đúng tài liệu của phiên bản đang dùng. Các API dashboard, version history, RBAC và các cơ chế Git Sync/provisioning có thể khác giữa các phiên bản/edition.

Một kịch bản an toàn ở mức quy trình:

```text
1. GET current dashboard content/metadata theo UID được xác minh
2. Ghi current version + backup JSON trong kho an toàn
3. Lấy approved target revision/source commit
4. So diff và kiểm tra dashboard ownership
5. Áp dụng thay đổi bằng API chính thức hoặc GitOps deploy
6. Đọc lại dashboard runtime theo UID
7. Kiểm tra version, panels, variables, datasource refs
8. Ghi audit: who, when, why, result
```

Đối với API có concurrency control/version precondition, phải tôn trọng cơ chế đó. Nếu save trả lỗi vì phiên bản đã thay đổi, **đừng dùng overwrite để cưỡng ép**; đọc lại bản mới, so diff và phối hợp với người đang chỉnh. Giữ credentials trong secret manager và không in tokens vào CI logs.

## 19. Tránh ghi đè thay đổi đồng thời

Ví dụ:
- 14:00: Alice mở dashboard revision 20.
- 14:05: Bob sửa data link, Save revision 21.
- 14:10: Alice sửa error ratio dựa trên tab cũ và Save.
- Nếu không so phiên bản, Alice có thể vô tình ghi mất thay đổi data link của Bob, tùy cơ chế phát hiện xung đột của Grafana.

Đây là vấn đề **concurrent editing**, không chỉ vấn đề chọn revision cũ.

Biện pháp:
1. Thông báo khu vực dashboard sắp thay đổi cho người liên quan.
2. Ghi baseline version trước khi chỉnh.
3. Nếu có conflict warning, không bỏ qua; reload hoặc so diff.
4. Trong incident, chỉ định một người chịu trách nhiệm Save/restore, người khác review.
5. Với GitOps, dùng PR review và branch protection.
6. Sau Save, đọc lại content thực tế để bảo đảm không làm mất thay đổi đồng thời.
7. Khi rollback toàn dashboard, rà lại mọi thay đổi hợp lệ giữa target và current.

**Khôi phục revision 18 có thể hợp lệ với query, nhưng vẫn xóa data link được thêm ở revision 20.** Nếu chỉ cần sửa một panel, cân nhắc roll-forward bằng một sửa chữa hẹp hơn.

## 20. Quyền truy cập, folder và trách nhiệm thay đổi

Một người đọc được dashboard chưa chắc có quyền sửa hoặc restore. Quyền phụ thuộc vai trò, folder/dashboard permissions và datasource/organization settings.

| Vai trò/tình huống | Quyết định nên làm |
| --- | --- |
| Viewer thấy No data | Ghi triệu chứng, UID, thời gian; báo owner, không sửa |
| Editor có quyền sửa một dashboard | Có thể đề xuất/chỉnh theo quy trình; xác minh vẫn có quyền restore/version |
| Dashboard thuộc team khác | Liên hệ owner và kiểm tra quyền trước rollback |
| Dashboard provisioned | Sửa nguồn Git/file theo owner thay vì cố sửa UI |
| Dashboard production có nhiều consumers | Thông báo impact và thay đổi được duyệt |
| Multi-tenant datasources | Kiểm tra RBAC/tenant; không dùng restore để vượt giới hạn |

Trong một số triển khai, khả năng quản lý dashboard và khả năng xem/edit versions có thể có quyền khác nhau. Không tự suy “Editor” là có mọi quyền; kiểm tra quyền thực tế.

Nên có ownership tối thiểu:
- Dashboard owner/team.
- Nơi lưu source of truth.
- Quy trình review/deploy/rollback.
- Cách báo sự cố khi dashboard sai.
- Cách phục hồi Viewer access.
- Người chịu trách nhiệm xác nhận số liệu sau restore.

## 21. Reuse dashboard giữa môi trường: history không đi theo như một gói hoàn chỉnh

Chương **Tái sử dụng dashboard** không chỉ nói về rollback tại một Grafana instance, mà còn về tái sử dụng mẫu dashboard ở dev, staging, production hoặc nhiều teams.

Khi copy một dashboard:
- **UID** có thể cần cố định để giữ links, hoặc đổi có chủ đích để tránh trùng.
- **Datasource UID** phải được mapping theo từng môi trường; `prom-prod` trong prod chưa chắc tồn tại ở staging.
- **Folder/permissions** cần được cấp theo môi trường, không mặc định nhân bản từ JSON.
- **Variables** có thể cần default riêng: `environment="staging"` thay vì `prod`.
- **Queries** có thể dùng labels/metric names khác phiên bản ứng dụng.
- **Panel plugins** phải sẵn có và tương thích.
- **History** của dashboard gốc không tự đồng nghĩa lịch sử sẽ được sao chép đầy đủ vào dashboard mới.

Ví dụ config query minh họa:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

Query này chỉ có ý nghĩa nếu label `environment` và `service` có thật trong datasource. Khi dùng dashboard template ở staging, không đơn thuần thay title “Prod” thành “Staging” mà vẫn giữ matcher production; kiểm tra data source và biến môi trường.

### 21.1. Đừng dùng UID như cơ chế phân quyền

Dashboard UID là định danh cho link/API, không phải secret hoặc policy. Người có quyền phù hợp mới được đọc dashboard và datasource. Cố tình làm UID khó đoán không thay thế RBAC.

## 22. Phân biệt rollback dashboard với rollback alerting và dữ liệu

Một incident có thể trùng các thay đổi:
- Chỉnh PromQL panel và threshold trong dashboard.
- Chỉnh Grafana alert rule.
- Đổi notification routing policy.
- Deploy phiên bản mới của application, làm thay metric/label schema.
- Đổi Loki/Tempo datasource mapping hoặc retention.

Khôi phục dashboard thường **không rollback toàn bộ** các thay đổi này. Trong quá trình điều tra:
1. Xác định dashboard version thực sự thay đổi gì.
2. Kiểm tra alert rules và notification policies có được quản lý riêng không.
3. Nếu alert được tạo/linked từ panel, xác minh cách tham chiếu và quyền ở phiên bản đang dùng.
4. Kiểm tra Prometheus metric names/labels trong Explore.
5. Kiểm tra Loki log selectors và trace-ID links sang Tempo.
6. Không suy dashboards “đã tốt lại” nghĩa là pipeline observability hoặc on-call alerts đã phục hồi.

Cần có checklist riêng cho alerting rollback nếu quy trình vận hành yêu cầu; đừng gộp hai đối tượng dưới cùng một nút Restore.

## 23. Case study: khôi phục checkout dashboard sau khi p95 và 5xx bị sai

Giả sử dashboard **Checkout · Service Overview** được dùng trong production, UID `checkout-observability`.

| Thời điểm | Revision | Thay đổi | Triệu chứng |
| --- | ---: | --- | --- |
| 09:00 | 41 | Bản tốt: p95 seconds, 5xx ratio theo service | Panels bình thường |
| 09:20 | 42 | Thêm data link từ error panel tới Loki/Tempo | Hợp lệ |
| 09:35 | 43 | Thay matcher `status=~"5.."` bằng `status="error"` | Numerator 5xx trống |
| 09:38 | 44 | Đổi p95 Display unit từ seconds sang percent | P95 hiển thị sai đơn vị |
| 09:45 | — | On-call phát hiện dashboard không đáng tin | Các teams mất tín hiệu |

Đây là tình huống giả định, không phải một sự kiện có thật.

### 23.1. Điều tra nguyên nhân

1. Xác nhận Prometheus target còn UP; metric request counter và histogram vẫn có samples.
2. Chạy query 5xx ratio cũ và mới trong Explore cùng time window.
3. Kiểm tra label thật có `status="500"`/`"503"` thay vì `status="error"`.
4. Xem raw p95 metric: query trả seconds, nhưng panel mới format percent.
5. Mở Dashboard History, so revision 42 với 43 và 44.
6. Xác minh dashboard UI-managed hay provisioned.
7. Kiểm tra revision 42 còn data link mới đã được duyệt.

### 23.2. Quyết định khôi phục

Nếu UI-managed và có quyền, **revision 42** là ứng viên rollback hợp lý hơn 41: nó giữ data link đã bổ sung hợp lệ và loại hai thay đổi sai ở 43–44.

Tuy nhiên, trước khi Restore:
- Export current revision 44 vào backup được quản lý nếu phù hợp.
- Thông báo người đang chỉnh dashboard.
- Xác minh diff không có thay đổi khác giữa 42 và 44 cần giữ.
- Đọc version metadata và xác nhận UID đích.

Nếu dashboard provisioned từ Git, sửa/revert đúng commit hoặc JSON nguồn để runtime trở về logic tương đương 42. Không chỉ restore UI rồi để controller ghi đè.

### 23.3. Kiểm tra sau khôi phục

**Panel HTTP 5xx ratio:**

```promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

**Panel p95 (classic histogram khi có buckets):**

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
```

Kiểm tra:
- 5xx numerator và denominator thực sự có dữ liệu; xử lý No data vs zero đúng.
- p95 panel đặt unit seconds hoặc conversion hợp lệ sang milliseconds.
- Variable `environment` đang chọn prod và `service` được interpolate đúng.
- Data link tới Loki/Tempo từ revision 42 còn hoạt động và không trỏ nhầm tenant.
- Viewer reload dashboard vẫn đọc được.
- Version mới/rollback event được ghi nhận, kèm bằng chứng trong incident ticket.

### 23.4. Bài học từ tình huống

Lỗi không phải do Prometheus ngừng scrape, nên rollback datasource/collector sẽ sai lớp. Restore revision 41 sẽ vô tình làm mất data link hợp lệ. **Chọn revision dựa trên diff nội dung và phạm vi tác động**, không chỉ chọn một số version nhỏ hơn.

## 24. Runbook xử lý khi dashboard bị thay đổi sai

Dưới đây là runbook ngắn có thể dùng làm mẫu trong đội vận hành.

```mermaid
flowchart TD
    A["Panel sai / No data / nghi thay đổi"] --> B["Ghi UID, time range, symptoms"]
    B --> C{"Dữ liệu gốc trong Explore còn đúng?"}
    C -->|Không| D["Kiểm tra datasource, scrape, labels, ingest"]
    C -->|Có| E["Kiểm tra panel query, variables, transforms, units"]
    E --> F{"Nguồn sự thật là UI hay Git/file?"}
    F -->|Grafana UI| G["History / compare revisions"]
    F -->|Git/file| H["Git diff / review / deploy source"]
    G --> I["Chọn bản tốt và backup current"]
    H --> I
    I --> J["Khôi phục theo quyền và quy trình"]
    J --> K["Reload; test Viewer + Prometheus/Loki/Tempo"]
    K --> L{"Regression đã hết?"}
    L -->|Có| M["Ghi version, evidence, incident note"]
    L -->|Không| N["Xem diff, data schema, roll forward"]
```

Tóm tắt quyết định:
- **Dữ liệu gốc sai/mất:** ưu tiên xử lý telemetry; dashboard restore chưa chắc giúp.
- **Dashboard UI-managed bị sửa sai:** xem history/diff, restore hoặc sửa hẹp theo quyền.
- **Provisioned/GitOps:** rollback trong source, deploy, verify runtime.
- **Thay đổi chồng nhau:** chọn đường ít mất cải tiến hợp lệ nhất.
- **Thiếu quyền/không có version:** escalations đúng owner, tìm backup/JSON/Git; không vượt quyền.
- **Khôi phục xong:** vẫn phải kiểm chứng raw values và links.

## 25. Bài thực hành: kiểm thử lịch sử và phục hồi dashboard trong sandbox

Thực hiện trên **Grafana sandbox hoặc dashboard bản sao** được phép chỉnh. Không cố tình phá panel/restore một dashboard production đang được on-call dùng.

### Bước 1 — Chuẩn bị dashboard

Chọn dashboard thực hành có ít nhất:
- Một panel Prometheus RPS.
- Một panel 5xx ratio hoặc p95 (nếu metric có).
- Một variable `service` hoặc `environment`.
- Một data link sang dashboard chi tiết/Explore nếu có.

Ghi UID, folder, owner, datasource UIDs và current version nếu được cung cấp. Xác định dashboard thuộc UI-managed hay provisioned.

### Bước 2 — Lưu baseline

Export JSON bằng UI/chức năng phù hợp và đặt nhãn trong kho an toàn, ví dụ `baseline-before-practice`. Ghi thời gian, title và UID. Không chép JSON vào kênh công khai nếu nó chứa internal URLs/queries.

### Bước 3 — Tạo một thay đổi dễ thấy nhưng an toàn

Trong bản sao:
- Đổi title panel từ “HTTP RPS” thành “HTTP RPS · Practice”.
- Đổi màu/legend display hoặc thêm một Text panel ghi `Practice change`.
- Không thay query production, datasource credential hoặc alerting rules.

Save dashboard với mô tả rõ nếu UI có hỗ trợ. Reload và xác minh thay đổi đã được lưu.

### Bước 4 — Tạo revision thứ hai

Sửa một biến hoặc panel title/description khác trong dashboard sandbox. Save và ghi revision mới. Mục tiêu là tạo hai lần thay đổi có thể phân biệt, không phá tính chính xác của phép đo.

### Bước 5 — Mở History và compare

Nếu Grafana hỗ trợ:
1. Mở danh sách Versions/History.
2. Ghi timestamps, authors và revision numbers.
3. So bản baseline với hai bản sau.
4. Xác định fields nào thay đổi.
5. Nêu thay đổi có ảnh hưởng tới query/semantics hay chỉ presentation.

Nếu dashboard không hỗ trợ UI history, dùng bản JSON export hoặc Git history theo quyền và quy trình; ghi rõ giới hạn thay vì giả định có revision.

### Bước 6 — Khôi phục revision mục tiêu

Chọn bản trước thay đổi `Practice change`, kiểm tra diff và thực hiện Restore theo UI nếu được phép. Với dashboard provisioned, thực hành trên nguồn Git/file trong môi trường thử nghiệm theo quy trình, không ép restore từ UI.

### Bước 7 — Kiểm tra kết quả

Reload và ghi:
- UID giữ nguyên hay thay đổi?
- Panel title và description đã trở về bản mong muốn?
- Variables, queries và datasource refs còn đúng?
- Viewer có thấy dữ liệu?
- History có thêm revision mới hay hiển thị sự kiện restore theo phiên bản đang dùng?

### Bước 8 — So sánh dữ liệu chứ không chỉ giao diện

Mở một panel quan trọng trong Explore. Đối chiếu raw query và hiển thị với phiên bản cần phục hồi. Nếu dùng p95, xác nhận histogram buckets và đơn vị seconds/ms. Nếu dùng error ratio, xác nhận numerator, denominator cùng scope.

### Bước 9 — Kiểm tra linked signals

Mở Logs panel hoặc data link sang Loki, kiểm tra selector service/environment/time. Nếu có log trace ID và quyền Tempo, mở trace tương ứng. Không mặc định restore một dashboard sẽ tạo lại logs/traces đã mất.

### Bước 10 — Thử trường hợp không có quyền

Trong sandbox hoặc bằng mô phỏng được phép, thử dùng Viewer để xem History/Restore. Ghi những gì role đó thấy và không thấy. Không nâng quyền hoặc gọi API để vượt restriction.

### Bước 11 — Đánh giá provisioning

Nếu có dashboard do file/Git quản lý trong môi trường thực hành, kiểm tra trạng thái `allowUiUpdates` và source of truth. Giải thích điều gì sẽ xảy ra nếu UI hotfix không được cập nhật vào file nguồn rồi Grafana provisioning reload.

### Bước 12 — Viết bản báo cáo ngắn

Báo cáo cần có:
- Dashboard UID, source of truth, before/after versions.
- Lý do restore và diff liên quan.
- Phạm vi nội dung đổi/mất.
- Dữ liệu đã đối chiếu từ Prometheus, Loki, Tempo.
- Test Viewer và các links.
- Kết quả readback/reload.
- Đường rollback tiếp theo nếu vấn đề tái phát.

## 26. Bảng chẩn đoán những lỗi thường gặp khi xem History/Restore

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Không thấy History/Versions | Quyền hoặc phiên bản/triển khai không hỗ trợ, dashboard được quản lý ngoài UI | Xác định owner và source, tìm Git/backup |
| Nút Restore bị vô hiệu hóa | Thiếu quyền hoặc dashboard provisioned/read-only | Kiểm tra RBAC/provisioning policy |
| Restore xong rồi dashboard tự đổi lại | Provisioning/controller/CI ghi đè | Sửa Git/file nguồn và reconcile |
| Revision số cũ nhưng chứa query mới hơn | Nhầm dashboard UID/môi trường hoặc lịch sử khác instance | Xác minh UID, folder, instance |
| Export JSON không giống runtime | Export nhầm dashboard, stale state hoặc chưa Save | Reload, kiểm tra current revision |
| Import tạo dashboard trùng | Trùng/đổi UID không có chủ đích | Kiểm tra UID và lựa chọn import trước xác nhận |
| Sau import, Prometheus panels No data | Datasource UID không tồn tại hoặc labels khác | Map datasource, kiểm tra raw query |
| Sau restore, Loki/Tempo links lỗi | Data link/datasource UID/tenant khác | Kiểm tra target và quyền, trace ID |
| p95 nhìn sai sau restore | Query vs unit/override không nhất quán | Inspect raw seconds, chỉnh đúng format |
| Error ratio thành 0 hoặc trống | Numerator biến mất, denominator sai scope, No data mapping | Đối chiếu query và samples |
| Restore làm mất panel mới hợp lệ | Chọn revision quá cũ | So diff và phục hồi lại thay đổi cần giữ |
| Save báo version conflict | Có người khác sửa cùng dashboard | Reload, diff, phối hợp, không ép overwrite |
| History có revision nhưng không xác định nguyên nhân | Save message thiếu hoặc diff chỉ có schema noise | So semantics query/variables, trao đổi owner |
| Không đủ lịch sử để rollback | Retention/cleanup/chính sách giữ revision | Dùng backup/Git và kiểm tra tính đầy đủ |
| Restore xong Viewer không xem được | Folder/datasource RBAC ngoài nội dung dashboard | Kiểm tra quyền ở lớp phù hợp |
| Alert vẫn lỗi dù panel đúng | Alert rules/policies được quản lý riêng | Kiểm tra Alerting config độc lập |
| Số liệu sai sau rollback | Metric schema/labels đã đổi từ khi bản cũ được tạo | Sửa query theo nguồn dữ liệu hiện hành |
| Dashboard load nhưng transform sai | Data shape/labels thay đổi hoặc restore join cũ | Inspect Data trước/sau transformation |
| Git đã revert nhưng UI chưa đổi | Pipeline deploy/reconcile lỗi hoặc branch/tag khác | Xác minh deployed desired state và runtime |
| Copy giữa staging/prod nhầm dữ liệu | Hard-code environment/datasource UID | Dùng mapping, variables và kiểm tra scope |
| Không thể export vì policy | Thiếu quyền hoặc hạn chế tổ chức | Escalate đúng owner; không vượt giới hạn |
| Restore một dashboard nhưng link liên dashboard bị hỏng | UID/panel ID của đích đã đổi | Kiểm tra toàn bộ links và references |

## 27. Checklist trước, trong và sau khi khôi phục

### 27.1. Trước restore

- [ ] Tôi xác minh đúng dashboard **UID**, folder và environment.
- [ ] Tôi biết dashboard là **Grafana-managed** hay **Git/file-provisioned**.
- [ ] Tôi có quyền thao tác phù hợp; không vượt RBAC/provisioning rules.
- [ ] Tôi đã ghi **current revision** và **target revision/source commit**.
- [ ] Tôi đã đọc diff, đặc biệt queries, variables, units, transforms, data links.
- [ ] Tôi đã xem có thay đổi hợp lệ nào sau target revision cần giữ.
- [ ] Tôi đã lưu checkpoint/export hoặc backup theo quy trình.
- [ ] Tôi đã xác nhận lỗi thuộc dashboard, không chỉ do datasource/telemetry.
- [ ] Tôi đã thông báo owner/on-call và điều phối concurrent edits.
- [ ] Tôi đã có kế hoạch kiểm tra và phương án roll-forward.

### 27.2. Trong restore

- [ ] Tôi dùng cơ chế khôi phục phù hợp nguồn sự thật.
- [ ] Tôi không thao tác đồng thời ở các tab/nhánh chưa phối hợp.
- [ ] Tôi không chỉnh Grafana UI để chống lại controller/GitOps đang quản lý dashboard.
- [ ] Tôi không xóa lịch sử Git, reset hard branch chung hoặc ép overwrite xung đột.
- [ ] Tôi ghi rõ thời điểm và người thực hiện.
- [ ] Tôi không coi việc “đã bấm Restore” là chứng nhận thành công.

### 27.3. Sau restore

- [ ] Dashboard reload được và UID/share links đúng.
- [ ] Query/labels/units/transformations đã đối chiếu với dữ liệu raw.
- [ ] Variables default, single, multi, All hoạt động đúng.
- [ ] Prometheus/Loki/Tempo datasources/tenant mapping đúng.
- [ ] Các links, annotations và drilldown hoạt động.
- [ ] Viewer permissions được kiểm tra riêng.
- [ ] History/runtime version và Git desired state đã đối chiếu.
- [ ] Không làm mất cải tiến hợp lệ ngoài phạm vi rollback.
- [ ] Logs/traces/alerting được kiểm tra **nếu chúng thuộc phạm vi sự cố**, không giả định dashboard restore tự phục hồi chúng.
- [ ] Có audit/ticket ghi kết quả, giới hạn và bước tiếp theo.

## 28. Câu hỏi tự đánh giá và đáp án định hướng

**Câu hỏi 1 — phân biệt:** Grafana dashboard version history khác Git history, export JSON và audit log như thế nào?

**Câu hỏi 2 — identity:** Vì sao khi copy/rollback dashboard cần quan tâm UID hơn numeric ID? `version` khác `schemaVersion` ở điểm nào?

**Câu hỏi 3 — nguồn sự thật:** Một dashboard có `allowUiUpdates: true` đã được sửa trực tiếp trong UI. Sau provisioning reload, thay đổi mất. Vì sao?

**Câu hỏi 4 — chọn revision:** Revision 41 ổn định, 42 thêm data link hợp lệ, 43 làm 5xx ratio sai. Nên cân nhắc restore revision nào và phải kiểm tra điều gì?

**Câu hỏi 5 — scope:** Restore dashboard có tự đưa lại logs Loki đã hết retention hoặc Prometheus metric bị đổi tên không?

**Câu hỏi 6 — concurrent edits:** Hai editors cùng mở một dashboard từ revision cũ. Làm gì để tránh ghi đè thay đổi của nhau?

**Câu hỏi 7 — GitOps:** Git commit đã revert nhưng Grafana UI vẫn là bản lỗi. Bạn kiểm tra những điều gì?

**Câu hỏi 8 — import:** Vì sao dashboard JSON từ staging có thể hiển thị No data ở prod dù import thành công?

**Câu hỏi 9 — nghiệm thu:** Sau restore dashboard “xanh” nhưng p95 unit bị đổi thành percent. Có được coi là khôi phục thành công không?

**Câu hỏi 10 — alerting:** Nếu một panel đã đúng nhưng Grafana alert rule vẫn báo sai, có nên tiếp tục restore dashboard về các bản cũ hơn?

### 28.1. Đáp án định hướng

1. History trong Grafana theo dõi revision dashboard đã lưu; Git theo dõi commits nguồn; export JSON là snapshot cấu hình; audit log ghi hoạt động và có thể không có toàn bộ dữ liệu để restore.
2. UID là định danh dùng cho links và portability có kiểm soát; numeric ID thường gắn với một instance. `version` là revision nội dung dashboard; `schemaVersion` là phiên bản schema JSON.
3. UI save không ghi ngược vào file nguồn provisioning; khi file được áp dụng lại, desired state từ file có thể ghi đè chỉnh sửa DB.
4. Revision 42 là ứng viên tốt vì giữ data link hợp lệ và bỏ lỗi revision 43, nhưng phải so toàn bộ diff và kiểm tra có thay đổi hợp lệ khác sau đó không.
5. Không. Dashboard restore là nội dung hiển thị/query; không khôi phục retention data, metric schemas hoặc instrumentation đã đổi.
6. Ghi baseline, theo dõi version conflicts, phối hợp owner, reload/diff trước Save; dùng PR review nếu source Git.
7. Kiểm tra pipeline/deploy branch/tag, controller reconcile, đúng instance/UID, runtime content và datasource references.
8. UID của datasource, folder permissions, labels, common tags, environment variables, plugins hoặc query scopes có thể khác; cần mapping và kiểm tra dữ liệu thật.
9. Không. Màu xanh không thay thế kiểm tra raw values, unit, filters, data links và quyền Viewer.
10. Không mặc định. Alert rules/notification policies có thể được quản lý riêng; điều tra lớp Alerting/config trước khi đụng dashboard không liên quan.

## 29. Tổng kết: khôi phục phải có bằng chứng và đúng nguồn sự thật

Một lịch sử thay đổi hữu ích không chỉ có danh sách revisions; nó trả lời được **ai đổi gì, tại sao, phiên bản nào đang được dùng và cách quay lại không làm mất những thay đổi tốt**. Trong Grafana:
- Với dashboard **Grafana-managed**, dùng History/Versions và compare/restore theo quyền, đọc lại runtime sau thao tác.
- Với dashboard **provisioned/GitOps**, thay đổi tại source và xác minh deploy/reconcile; không coi UI hotfix là trạng thái bền vững.
- Với dashboard **được tái sử dụng** giữa môi trường, giữ đúng UID, datasource mapping, variables, links và quyền.
- Với **sự cố số liệu**, phân biệt lỗi dashboard/query với lỗi metric/log/trace pipeline; restore dashboard không thay được việc sửa datasource.
- Với **rollback**, bảo toàn current revision, chọn target sau khi đọc diff, kiểm thử raw values và Viewer access, ghi lại kết quả.

**Ghi nhớ:** **lịch sử phiên bản cho phép quay lại một cấu hình, nhưng chỉ quy trình kiểm chứng mới cho biết cấu hình đó có thực sự đúng hay không**. Hãy xem khôi phục dashboard như một thay đổi production có kiểm soát: xác định nguồn, lưu bằng chứng, giảm phạm vi, xác minh kết quả và giữ khả năng roll-forward khi cần.


