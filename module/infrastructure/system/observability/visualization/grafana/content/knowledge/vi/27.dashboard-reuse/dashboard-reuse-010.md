# Xác định chủ sở hữu, lịch rà soát và điều kiện ngừng sử dụng

## 1. Dashboard được tái sử dụng cần người chịu trách nhiệm

Một dashboard Grafana có thể được tạo trong một đợt xử lý sự cố, sao chép sang nhiều môi trường rồi dùng trong ca trực suốt nhiều năm. Càng được tái sử dụng, nó càng dễ trở thành “tài sản vô chủ”: người tạo đã chuyển nhóm, truy vấn vẫn chạy nhưng nhãn metric đã đổi, SLO threshold không còn đúng, data link dẫn tới dashboard bị xóa và quyền xem không còn phù hợp.

Ví dụ dashboard có tên **Checkout – Production Health**:

- Người trực SRE dùng nó để đánh giá tỷ lệ HTTP 5xx và p95.
- Nhóm ứng dụng thay instrument `http_requests_total` bằng metric mới.
- Nhóm nền tảng chuyển data source Prometheus sang một UID khác.
- Nhóm bảo mật tách tenant logs Loki và áp dụng chính sách truy cập mới.
- Dashboard chưa có người chịu trách nhiệm xác nhận các thay đổi đó.

Kết quả có thể là panel **No data** bị hiểu nhầm thành “không có lỗi”, tỷ lệ lỗi tính trên tập request khác trước hoặc link từ metric sang trace không còn hoạt động. **Dashboard còn tồn tại không có nghĩa nó còn đáng tin.**

Bài học thuộc chương **Tái sử dụng dashboard** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Mô-đun hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trong bối cảnh đó, chủ sở hữu, lịch rà soát và điều kiện ngừng sử dụng chính là **cơ chế quản trị vòng đời** để nội dung được tái sử dụng mà không làm sai lệch quyết định vận hành.

> **Nguyên tắc:** Mỗi dashboard đang được sử dụng phải có **một đầu mối chịu trách nhiệm rõ ràng**, lịch kiểm tra có thể thực hiện được, điều kiện đánh giá lại khi có thay đổi, và lối ra an toàn khi không còn cần thiết.

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích vì sao việc “ai tạo dashboard” không đồng nghĩa “ai chịu trách nhiệm vận hành lâu dài”.
2. Phân biệt **dashboard owner**, technical maintainer, service owner, data source owner, on-call và người phê duyệt thay đổi.
3. Lập **hồ sơ quản trị (ownership record)** với ID, phạm vi, người liên hệ, mức độ quan trọng, nguồn dữ liệu, links và thời điểm rà soát.
4. Chọn lịch rà soát theo rủi ro của dashboard và điều chỉnh khi xảy ra thay đổi hệ thống.
5. Kiểm tra query semantics, đơn vị, label/variable, data links, alerts liên quan, quyền, freshness và khả năng truy cập thực tế.
6. Nhận diện dashboard **cũ, trùng, sai, không có người nhận trách nhiệm hoặc không còn mục đích sử dụng** mà không kết luận vội từ số lượt xem.
7. Xác định các bước **đánh dấu ngừng dùng → thông báo → thay thế → lưu trữ → gỡ bỏ** có thể kiểm chứng.
8. Phân biệt đổi tên, chuyển folder, sửa dashboard, archive và xóa vĩnh viễn; nhận biết rủi ro UID, library panels, alert rules và provisioning.
9. Áp dụng quy trình review/retirement cho dashboard metrics, logs và traces; ghi lại bằng chứng và đường rollback.
10. Thiết kế một hoạt động bàn giao dashboard khi đổi nhóm, chủ hệ thống hoặc kiến trúc telemetry.

## 2. Dashboard là một sản phẩm vận hành có vòng đời

### 2.1. Các trạng thái khuyến nghị

Một tổ chức có thể dùng quy ước quản trị:

| Trạng thái | Ý nghĩa | Quyết định tiếp theo |
|---|---|---|
| **Draft** | Đang xây, chưa được xác nhận | Kiểm thử query, quyền và người dùng |
| **Active** | Có mục đích và owner, được cho phép dùng | Rà soát định kỳ và theo sự kiện |
| **Review required** | Đến kỳ rà soát hoặc phát hiện lệch nghĩa/rủi ro | Kiểm chứng, sửa hoặc đề xuất ngừng |
| **Deprecated** | Có bản thay thế hoặc sắp hết giá trị sử dụng | Thông báo, giữ link tới bản mới, đo mức phụ thuộc |
| **Archived** | Không còn là dashboard vận hành nhưng giữ lịch sử | Bảo quản định nghĩa, ghi vị trí lưu |
| **Retired/Deleted** | Được phê duyệt gỡ khỏi luồng sử dụng | Kiểm tra không còn links/phụ thuộc thiết yếu |

**Lưu ý:** Đây là **quy ước quy trình do tổ chức đề xuất**, không phải mặc định Grafana có sẵn các trạng thái `Review required`, `Deprecated` hay `Archived` trong mọi phiên bản. Có thể quản lý qua catalog, issue tracker, repository, dashboard description/tags hoặc công cụ quản trị được chọn.

### 2.2. Sơ đồ vòng đời

```mermaid
flowchart TD
    A[Draft<br/>Thiết kế và kiểm chứng]
    B[Active<br/>Có owner và lịch review]
    C[Review required<br/>Đến kỳ hoặc có thay đổi]
    D{Còn mục đích và đáng tin?}
    E[Sửa, cập nhật bằng chứng]
    F[Deprecated<br/>Báo người dùng và chỉ bản thay thế]
    G[Archived<br/>Lưu hồ sơ/định nghĩa]
    H[Retired<br/>Gỡ sử dụng an toàn]
    A --> B --> C --> D
    D -->|Có nhưng cần sửa| E --> B
    D -->|Có, vẫn đúng| B
    D -->|Không hoặc bị thay thế| F
    F --> G --> H
```

Không phải dashboard nào cũng phải qua đủ mọi trạng thái. Với dashboard mới nhưng được chứng minh có chứa thông tin nhạy cảm hoặc đang gây quyết định sai, có thể cần **ngừng quyền truy cập ngay** theo quy trình an toàn, rồi thực hiện lưu chứng cứ và gỡ bỏ. Với dashboard dùng để tái hiện một sự cố đã kết thúc, có thể lưu trữ thay vì xóa hoàn toàn.

### 2.3. Tái sử dụng có nhiều dạng

| Dạng tái sử dụng | Ví dụ | Rủi ro vòng đời |
|---|---|---|
| **Copy/clone dashboard** | Sao chép dashboard checkout sang payment | Hai bản bắt đầu có query và threshold khác nhau |
| **Template variables** | Một dashboard chọn nhiều service/cluster | Scope thay đổi nhưng title hoặc alert context không còn đúng |
| **Library panels** | Một panel SLI dùng trong nhiều dashboards | Sửa một panel có thể ảnh hưởng nhiều nơi |
| **Dashboard provisioning/as-code** | Dashboard JSON quản lý bằng Git | Sửa UI không được giữ nếu cấu hình tiếp theo ghi đè |
| **Dashboard từ cộng đồng/vendor** | Import mẫu có query theo metric schema khác | Mẫu đẹp nhưng dữ liệu/đơn vị/rủi ro khác |
| **Dashboard link/playlist/wallboard** | Hiển thị cùng dashboard trên TV và trong ca trực | Xóa hoặc đổi UID làm hỏng hiển thị/điều hướng |
| **Snapshot/export** | Chụp dashboard để review sự cố | Nội dung cũ bị hiểu là dữ liệu live |

Mức độ chia sẻ/độ phụ thuộc càng lớn thì việc thay đổi hoặc retire càng cần thận trọng.

## 3. Xác định “chủ sở hữu” theo trách nhiệm, không theo người tạo

### 3.1. Các vai trò cần phân biệt

| Vai trò | Chịu trách nhiệm chính | Không nên mặc định |
|---|---|---|
| **Dashboard owner (DRI)** | Định nghĩa mục tiêu, chấp nhận rủi ro, lịch review, quyết định giữ/sửa/ngừng | Là người tạo dashboard ban đầu |
| **Technical maintainer** | Sửa JSON/queries/variables/panels, kiểm thử, triển khai | Được phép tự thay SLO hoặc nội dung nghiệp vụ |
| **Service owner** | Giải thích service, SLI/SLO, nhãn và phạm vi user impact | Luôn là người cấu hình dashboard |
| **Data source / telemetry owner** | Nguồn Prometheus/Loki/Tempo, retention, auth, schema, labels | Chịu trách nhiệm về mọi câu hỏi hiển thị |
| **On-call / dashboard consumer** | Sử dụng, báo lỗi, xác nhận dashboard phục vụ incident | Có quyền chỉnh sửa cấu hình |
| **Reviewer / approver** | Review thay đổi có rủi ro, phê duyệt retire | Có thể thay owner thực thi kiểm thử |
| **Platform administrator** | Folder/datasource permissions, provisioning và backup | Tự biết ngữ nghĩa từng SLI |

**DRI (Directly Responsible Individual)** là một đầu mối rõ ràng có thể hành động hoặc ủy quyền; tổ chức nên gắn DRI với **đội sở hữu bền vững** để tránh lệ thuộc một cá nhân. Nên có cả người nhận bàn giao khi DRI nghỉ phép/chuyển nhóm.

### 3.2. Ai nên là owner?

Quy tắc chọn owner:

1. Chọn **nhóm chịu trách nhiệm kết quả vận hành** được dashboard hỗ trợ;
2. Xác định **một đầu mối liên hệ hiện hành** trong nhóm;
3. Xác nhận họ có quyền yêu cầu sửa query, phối hợp nguồn dữ liệu và quyết định retirement;
4. Chỉ định backup/escalation path;
5. Ghi rõ người duyệt những thay đổi ảnh hưởng SLI/SLO, phân quyền hoặc cảnh báo;
6. Kiểm tra việc sở hữu lại khi chuyển service/team.

Ví dụ:

- Dashboard **Checkout – SLI**: owner có thể là nhóm Checkout/SRE phụ trách độ tin cậy checkout;
- Dashboard **Kubernetes – Capacity**: owner có thể là nhóm Platform;
- Dashboard **Incident 2026-12 – Timeline**: owner là nhóm Incident Management trong thời gian review, sau đó chuyển sang kho lưu trữ có quản trị.

Không có một đáp án áp dụng cho mọi doanh nghiệp. Quan trọng là **người nhận trách nhiệm được xác nhận**, có quyền hành động, và thông tin không bị thất lạc khi tổ chức thay đổi.

### 3.3. Ba câu hỏi để xác minh owner thật sự

Owner được ghi tên chưa đủ. Cần hỏi:

1. Khi metric `http_requests_total` đổi nhãn, **ai sẽ nhận thông tin và sửa panel**?
2. Khi SLO threshold thay đổi, **ai phê duyệt ý nghĩa mới**?
3. Khi dashboard cần được ngừng sử dụng, **ai báo người phụ thuộc, xác nhận thay thế và chấp thuận gỡ bỏ**?

Nếu cả ba câu đều không có người trả lời, dashboard đang có **ownership gap** dù description có chữ “maintained by SRE”.

### 3.4. Owner khác editor và permission

Grafana có các cơ chế roles, folder/dashboard permissions, data source permissions và backend authorization tùy phiên bản/edition/cấu hình. **Quyền Editor không tự định nghĩa ownership**, và title/tag “owned-by-team-x” không tự cấp quyền. Một người có thể có quyền sửa dashboard nhưng không được phép thay đổi công thức tính SLO hoặc gỡ bỏ một dashboard dùng trong incident.

Chính sách nên kết hợp hai lớp:

- **Quản trị:** ai quyết định, kiểm tra, phê duyệt, nhận thông báo;
- **Kỹ thuật:** ai có quyền xem/sửa/provision hoặc query dữ liệu.

## 4. RACI: phân công để không bỏ sót việc

RACI thường dùng bốn vai trò: **R** – thực hiện (Responsible), **A** – chịu trách nhiệm/phê duyệt cuối (Accountable), **C** – được tham vấn (Consulted), **I** – được thông báo (Informed).

Bảng dưới là **mẫu phân công**, cần điều chỉnh theo tổ chức. Cột Dashboard owner chỉ định một đầu mối A cho hầu hết quyết định dashboard; thay đổi chính sách bảo mật phải tuân thủ thẩm quyền bảo mật.

| Hoạt động | Dashboard owner | Maintainer | Service/SLI owner | Telemetry owner | Người dùng/on-call |
|---|---|---|---|---|---|
| Xác nhận câu hỏi và phạm vi dashboard | A | R | C | C | C |
| Tạo/sửa panel, variable, data link | A | R | C | C | I |
| Xác nhận công thức/đơn vị SLI | C | R | A | C | I |
| Rà soát theo lịch | A | R | C | C | C |
| Xử lý No data do datasource | I | C | I | A/R | I |
| Sửa quyền truy cập dữ liệu | A/C | R | C | C | I |
| Thông báo deprecation | A | R | C | I | I |
| Phê duyệt retirement dashboard | A | R | C | C | C |
| Xác nhận alert rules không phụ thuộc | A | R | C | C | I |

Một ô RACI không thay thế kiểm soát phân quyền, quy trình change management hoặc người chịu trách nhiệm theo luật/chính sách của tổ chức. Nếu mô hình yêu cầu nhiều approvers, ghi rõ họ trong hồ sơ thay đổi.

### 4.1. Thiết kế kênh tiếp nhận

Hồ sơ owner nên có **địa chỉ nhóm/kênh vận hành, tracker, đường escalation, lịch review**. Tránh chỉ ghi tài khoản cá nhân đã rời tổ chức. Nếu dashboard không có owner hiện hành, đánh dấu **Review required**, không gán tên ngẫu nhiên để hoàn thành biểu mẫu.

### 4.2. Bàn giao khi chủ sở hữu thay đổi

Khi service chuyển đội:

1. Owner cũ liệt kê dashboards theo UID, folders và mục đích;
2. Đối chiếu query/variables và datasource dependencies;
3. Owner mới xác nhận quyền xem/sửa và thực hiện một lần drilldown;
4. Kiểm tra alerting/runbook/incident links;
5. Chỉ định lịch review tiếp theo;
6. Cập nhật catalog/description/tags và repository ownership;
7. Ghi ngày chuyển giao và người xác nhận.

Nếu owner mới chưa chấp nhận, dashboard không nên được coi là “đã bàn giao thành công”.

## 5. Hồ sơ quản trị tối thiểu cho một dashboard

### 5.1. Những trường thông tin cần có

| Trường | Ví dụ | Lý do |
|---|---|---|
| **Dashboard UID** | `checkout-sli-prod` | Khóa nhận diện ổn định, không dựa vào slug URL |
| **Title** | Checkout – SLI – Production | Người dùng tìm được đúng nơi |
| **Folder/URL** | Folder SRE / link theo UID | Điều hướng và phạm vi quản lý |
| **Mục đích/audience** | Ca trực checkout, điều tra lỗi | Xác định giá trị sử dụng |
| **Team owner / DRI** | Checkout Reliability / trực nhóm | Có người chịu trách nhiệm |
| **Maintainer / backup** | Platform Observability / backup DRI | Có người có thể sửa và tiếp nhận |
| **Criticality** | Critical / Standard / Reference | Chọn tần suất và mức kiểm soát |
| **Nguồn dữ liệu** | Prometheus UID, Loki UID, Tempo UID | Phát hiện dependency và đổi nguồn |
| **Định nghĩa chính** | HTTP 5xx ratio, p95, traffic | Tránh thay nghĩa khi query đổi |
| **Tham số/variables** | environment, service, cluster | Kiểm tra Multi-value/All và scope |
| **SLI/SLO/runbook liên quan** | Link nội bộ theo chính sách | Giải thích ngưỡng/hành động |
| **Dashboard references** | Links từ NOC, incident, docs | Biết người phụ thuộc khi retire |
| **Last reviewed** | 2026-12-08 | Tính kỳ kiểm tra |
| **Next review due** | 2027-01-08 | Có deadline rõ |
| **Status/retirement decision** | Active / undecided | Ghi vòng đời |
| **Evidence/issue** | Review log/PR/test record | Có thể kiểm chứng lịch sử |

Không nhất thiết lưu mọi trường trong dashboard JSON: nhiều trường nên quản lý ở **catalog, Git, issue tracker** hoặc nền tảng quản trị hiện có. Tùy phiên bản Grafana, có thể dùng description và tags cho thông tin nhỏ, nhưng đừng giả định Grafana tích hợp sẵn một cơ chế ownership/cadence có audit đầy đủ.

### 5.2. Ví dụ hồ sơ YAML cho catalog *bên ngoài*

Đây là **ví dụ dữ liệu quản trị đặt trong một repository/catalog riêng**, **không phải** cấu hình Grafana dashboard provisioning và không phải schema YAML của bài học:

```yaml
dashboard_uid: checkout-sli-prod
title: "Checkout - SLI - Production"
purpose: "Truc su co checkout, theo doi 5xx, p95, traffic"
lifecycle_status: active
criticality: critical
owner_team: checkout-reliability
owner_contact: "Kenh truc on-call cua nhom"
maintainer_team: platform-observability
backup_team: sre-shared
datasource_uids:
  - prometheus-prod
  - loki-prod
  - tempo-prod
review:
  cadence: monthly
  last_reviewed: "2026-12-08"
  next_review_due: "2027-01-08"
  triggers:
    - metric_schema_change
    - slo_change
    - datasource_migration
    - team_handover
retirement:
  replacement_uid: null
  approved_by: null
  announced_at: null
```

Trường `lifecycle_status`, `owner_team` hay `review.cadence` ở đây là **quy ước của catalog**, không phải API fields để copy vào `dashboard.json`. Tên nhóm và UID trong ví dụ đều giả định. Ngày tháng dùng dạng ISO để dễ kiểm tra.

### 5.3. Metadata trong Grafana

Các trường Grafana quen thuộc bao gồm dashboard **title, UID, description, tags** và vị trí folder. Có thể áp dụng quy ước như:

- Title: `Checkout – SLI – Production`;
- Description: “Dùng trong ca trực; owner: Checkout Reliability; review: hàng tháng; xem catalog để biết DRI và ngày review”;
- Tags: `checkout`, `sre`, `production`, `critical-dashboard`;
- Link từ description hoặc dashboard text panel sang hồ sơ catalog nếu chính sách cho phép.

Không dùng tag như `owner:alice` làm nguồn chân lý duy nhất nếu nhân sự có thể đổi. Quan hệ dashboard–owner cần được quản lý và cập nhật theo quy trình.

### 5.4. Đổi tên không được làm mất UID

`uid` là định danh quan trọng khi links và provisioning dựa vào UID. Đổi title hoặc chuyển folder không nên tự tạo UID mới nếu đây vẫn là cùng dashboard. Nếu tạo dashboard thay thế thật sự khác mục đích, nên chọn UID mới có chủ đích rồi cập nhật references. Tránh phụ thuộc chỉ vào slug dễ đọc trong URL.

## 6. Chọn lịch rà soát dựa trên rủi ro

### 6.1. Không có một lịch đúng cho mọi dashboard

Một NOC wallboard dùng để ra quyết định trong sự cố có rủi ro cao hơn dashboard tham khảo được mở vài lần mỗi quý. **Cadence là quyết định quản trị**, không phải thuộc tính mặc định của Grafana.

| Phân loại gợi ý | Ví dụ | Lịch đề xuất | Vì sao |
|---|---|---|---|
| **Critical / vận hành trực tiếp** | Checkout SLI, NOC dashboard, incident response | Hàng tháng; kiểm tra nhanh khi có thay đổi quan trọng | Quyết định có thể ảnh hưởng ứng cứu |
| **Operational / dùng thường xuyên** | Service troubleshooting, Kubernetes capacity | Hàng quý; thêm review sau migration | Phụ thuộc schema/labels và links |
| **Reference / chuyên đề** | Dashboard benchmark, báo cáo quy hoạch | 6 tháng hoặc theo đợt sử dụng | Ít dùng thường xuyên nhưng cần biết giới hạn |
| **Temporary / một sự cố** | Dashboard phục vụ incident riêng | Ngay sau postmortem và tại hạn lưu đã xác định | Dễ bị bỏ quên và trùng lặp |
| **Experimental / thử nghiệm** | Mẫu nhập từ community | Trước khi cho dùng trong ca trực; review khi có người nhận | Chưa đạt chuẩn vận hành |

Những khoảng trên chỉ là **mốc tham khảo cho bài học**, phải điều chỉnh theo chính sách doanh nghiệp, SLO, tần suất thay đổi và mức rủi ro. “Critical – monthly” không có nghĩa chờ một tháng mới sửa dashboard đang hỏng.

### 6.2. Review định kỳ và review theo sự kiện

**Định kỳ** giúp tìm lỗi bị bỏ sót. **Theo sự kiện (event-driven)** xử lý thay đổi có thể làm dashboard sai ngay hôm nay:

- Thay metrics/label schemas hoặc instrument lại ứng dụng;
- Chuyển Prometheus/Loki/Tempo datasource/tenant;
- Chuyển từ classic histogram sang native histogram;
- Sửa SLI/SLO, units, thresholds hoặc quy tắc tính p95;
- Thay đổi service owners/đội trực hoặc phân quyền;
- Thay Grafana version, panel plugin hay dashboard schema;
- Đổi alert rules, runbook, dashboard links hoặc quy trình trực;
- Tái cấu trúc service, đổi tên workloads hoặc cluster;
- Phát hiện No data, stale telemetry, lỗi data link;
- Incident/postmortem cho thấy dashboard gây hiểu nhầm;
- Trước khi dự kiến archive/deprecate/delete.

Nếu có thay đổi quan trọng, mở review **ngay khi triển khai hoặc trước cutover**, không trì hoãn đến lịch quý.

### 6.3. SLA phản hồi cho dashboard hỏng

Cần phân biệt **thời hạn rà soát** với **thời hạn phản ứng khi dashboard hỏng**. Ví dụ nội quy minh họa:

- Dashboard critical mất dữ liệu hoặc hiển thị sai SLI: xử lý trong luồng incident/operational urgency;
- Panel phụ bị hỏng nhưng không ảnh hưởng quyết định: tạo ticket có hạn;
- Dashboard reference sắp đến lịch: review theo kế hoạch;
- Sai quyền hoặc lộ PII: kích hoạt quy trình bảo mật, không chờ lịch.

Không đặt SLA chính thức trong bài học thay tổ chức; chủ sở hữu phải thống nhất mức ưu tiên và escalation với người trực.

### 6.4. Cách tính hạn rà soát

Ngày đến hạn dựa trên lần review đã hoàn thành, không dựa trên lần dashboard được mở. Ví dụ:

| Dashboard | Last reviewed | Cadence | Next review | Cần làm |
|---|---|---|---|---|
| Checkout SLI | 08/12/2026 | Hàng tháng | 08/01/2027 | Lên lịch owner và maintainer |
| Kubernetes Capacity | 08/12/2026 | Hàng quý | 08/03/2027 | Kiểm tra metrics/cluster changes |
| Incident 2026-11 | 08/12/2026 | Sau postmortem | Theo quyết định review | Lưu hoặc ngừng sau khi bàn giao |

Thời hạn nên được quản lý trong calendar/ticket/automation của tổ chức; chỉ viết “review monthly” trong description mà không có người theo dõi thường không đủ.

## 7. Quy trình rà soát dashboard theo bảy lớp

### 7.1. Lớp 1 – Người dùng và mục đích

Hỏi:

- Người dùng có còn cần dashboard này để trả lời một quyết định cụ thể không?
- Mục tiêu ghi trong title/description có còn đúng?
- Dashboard có trùng một dashboard chuẩn khác không?
- Có còn owner/on-call biết cách sử dụng và hành động tiếp không?

Đầu ra: **giữ mục đích, điều chỉnh audience, hợp nhất, hay đề xuất retire**. Không kết luận “ít views = vô dụng” khi dashboard dành cho sự cố hiếm nhưng rất quan trọng.

### 7.2. Lớp 2 – Nguồn dữ liệu và độ tươi

Với Prometheus, Loki, Tempo:

1. Datasource còn tồn tại và truy cập được?
2. UID và tenant/environment có đúng không?
3. Có dữ liệu trong time range và retention kỳ vọng?
4. Scrape/ingestion có bị chậm hoặc thiếu?
5. Grafana queries có trả error, No data hoặc timeouts?
6. Theo từng nguồn, dữ liệu có giới hạn sampling/log dropping/tracing sampling không?

**Không có dữ liệu chưa phải bằng chứng dashboard không còn được dùng.** Nó có thể là telemetry pipeline đang hỏng, một sự cố cần ưu tiên xử lý.

### 7.3. Lớp 3 – Tính đúng đắn của chỉ số

Kiểm tra:

- Counter có dùng `rate` hoặc `increase` đúng ngữ cảnh?
- Error **ratio** có cả tử số và mẫu số cùng scope?
- p95 có tính từ đúng histogram profile (classic/native) và nhóm `le` phù hợp?
- Time range dashboard và rolling query window có được giải thích?
- Có đổi tên metric hoặc status label khiến query bỏ sót series không?
- Unit `%` là 0–1 hay 0–100; latency seconds hay ms?
- CPU là cores hay % quota; memory là RSS, working set hay heap?

Query chạy và vẽ hình **không đồng nghĩa với chính xác về ngữ nghĩa**. Đây là lớp quan trọng nhất khi tái sử dụng dashboard từ service này sang service khác.

### 7.4. Lớp 4 – Variables, transformations và hiển thị

Thử cả các lựa chọn:

- `service=checkout`, `service=payment`;
- `environment=production`, `staging`;
- Multi-value và All;
- Time range ngắn, dài và absolute;
- Variable không có kết quả;
- Trường hợp data series có label missing/new value.

Kiểm tra transformations (join/reduce/group/filter), overrides, units và value mappings. Ví dụ:

- `Reduce Last` không thể được đặt tên “Max trong ngày”;
- Một `sum` gộp mọi service không thể cho legend từng service;
- Điểm No data không được thay thành 0 “OK” chỉ để làm wallboard đẹp;
- “Tỷ lệ 5xx của checkout” sai khi variable chọn tất cả services.

### 7.5. Lớp 5 – Điều hướng và liên kết tín hiệu

Kiểm tra đường đi:

```mermaid
flowchart LR
    A[Prometheus<br/>SLI 5xx / p95]
    B[Loki<br/>Logs đúng service và thời gian]
    C[Tempo<br/>Trace theo trace_id]
    D[Runbook / hướng ứng cứu]
    A -->|data link| B
    B -->|trace link| C
    C --> D
```

Mỗi link phải:

- Mở đúng dashboard/datasource/tenant;
- Giữ time range, service, environment khi hợp lý;
- Dùng trace ID đầy đủ khi mở một trace;
- Không phụ thuộc slug/dashboard UID đã bị xóa;
- Hoạt động với quyền của vai trò viewer/on-call thực tế.

Không gọi link “Xem nguyên nhân chắc chắn” nếu nó chỉ mở thêm raw logs hoặc traces; liên kết chỉ đưa người xem tới bằng chứng cần kiểm tra.

### 7.6. Lớp 6 – Quyền, bảo mật và chia sẻ

Kiểm tra folder/datasource permissions, tài khoản trên wallboard, viewer role, secrets, log attributes nhạy cảm và link ra ngoài. Việc ẩn field qua transformation không thực thi backend permission; title/tag owner không phải ACL.

Khi có môi trường production, dữ liệu khách hàng hoặc nhiều tenants, quyền phải được kiểm tra **từ cả Grafana và nguồn dữ liệu**. Dashboard “read only” không có nghĩa datasource query không thể lộ dữ liệu khác nếu người xem có quyền rộng.

### 7.7. Lớp 7 – Dependencies, phiên bản và khả năng phục hồi

Kiểm tra:

- Dashboard ID/UID, folder, provisioning source;
- Library panels và các dashboard khác tái sử dụng chúng;
- Alert rule references/UID/folders và notification workflows;
- Playlists/kiosk/NOC screens, runbooks, incident playbooks;
- Dashboard links từ tài liệu, chat, tickets;
- Khả năng export/backup và rollback;
- Grafana/plugin version, query editor schema, compatibility;
- Browser/mobile/NOC render và query load.

Ghi lại những phụ thuộc quan trọng trước khi đổi UID, xóa panel hoặc retire dashboard.

## 8. Ví dụ rà soát metrics: query đúng với câu hỏi thật không?

Các tên metrics/labels trong mục này **chỉ là ví dụ giả định**. Khi thực hành, xác minh metric names, histogram type, labels, units và quyền truy vấn trong môi trường Grafana/Prometheus thực tế. Truy vấn cũ có thể hợp lệ ở thời điểm tạo nhưng sai sau khi instrument thay đổi.

### 8.1. Trường hợp 1 – Tỷ lệ HTTP 5xx

Một panel được đặt tên “Tỷ lệ 5xx checkout (%)”, nhưng query hiện tại là:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    status_code=~"5.."
  }[5m])
)
```

Query này trả **tốc độ request HTTP 5xx/giây**, không phải phần trăm. Đây là **lỗi ngữ nghĩa**, dù panel vẫn có dữ liệu.

Để tính tỷ lệ phần trăm của checkout trên cùng môi trường và cửa sổ:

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

Lưu ý:

- Kết quả đã nhân `100`, chọn Grafana Unit **Percent (0–100)**;
- `status_code` có thể được instrument thành `code` hoặc `http_response_status_code` trong hệ thống khác;
- Phải xác minh hai biểu thức đo cùng population;
- Khi mẫu số bằng 0, không ngụy tạo 0% “healthy”;
- Khi Multi-value/All gộp services, kết quả là tỷ lệ có trọng số theo request volume, không phải trung bình cộng phần trăm từng service.

**Kết luận review:** Nếu muốn giữ query cũ, đổi title thành “HTTP 5xx requests/giây”; nếu muốn giữ title tỷ lệ, thay query và xác minh dashboard consumers đồng ý. Owner phải xác nhận thay đổi định nghĩa trước khi đưa vào ca trực.

### 8.2. Trường hợp 2 – p95 sau thay đổi histogram

Panel dùng classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout"
    }[$__rate_interval])
  )
)
```

Nếu ứng dụng chuyển sang **native histogram** và không còn xuất `_bucket` theo schema cũ, query có thể trả No data hoặc lỗi. Tổ chức phải cập nhật query tương ứng với dạng histogram mới; không chỉ đổi datasource UID hoặc đổi tên title.

Điểm rà soát:

1. Có còn classic `_bucket` không, hay đã chuyển native?
2. Query đang tính p95 theo service, route hay gộp tất cả?
3. `_seconds` trả đơn vị seconds; panel đang hiển thị ms/threshold có đúng không?
4. Histogram buckets/sampling có đủ độ phân giải để diễn giải tail latency?
5. Time range/step/`$__rate_interval` có đủ samples và phù hợp scrape interval không?

**Kết luận review:** Ghi rõ loại histogram, nguồn và đơn vị được xác nhận. Không chấp nhận “hình vẫn giống hôm qua” làm bằng chứng.

### 8.3. Trường hợp 3 – CPU usage và quota

Giả sử truy vấn:

```promql
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="checkout"
  }[5m])
)
```

Nó đo gần đúng **CPU cores được sử dụng theo pod** từ các series được chọn (cần lọc container/labels chính xác tùy cAdvisor/instrumentation). Nếu dashboard title “CPU quota utilization (%)”, query còn thiếu mẫu số quota/limit, chưa xử lý pod không có limit, có thể gồm container đặc biệt hoặc series trùng.

**Kết luận review:** Xác nhận panel đang hỏi **cores** hay **% limit**. Không sửa trường Unit thành Percent nếu biểu thức chưa tính tỷ lệ.

### 8.4. Trường hợp 4 – Freshness và No data

Một wallboard có Stat giá trị `up` nhưng không có kiểm tra độ tươi. Với Prometheus, có thể tham khảo tuổi sample:

```promql
time() - timestamp(up{job="checkout"})
```

Ví dụ này trả tuổi sample ở thời điểm query evaluation cho những series còn hiện diện. **Nếu target mất hẳn và series trở thành stale**, kết quả có thể biến mất; không mặc định query sẽ tiếp tục trả tuổi tăng mãi. Cần logic/alert riêng cho missing series, exporter lỗi, `up=0` và datasource query error.

Dashboard critical nên phân biệt:

| Trường hợp | Diễn giải hợp lệ |
|---|---|
| HTTP 5xx đúng bằng 0 với traffic dương | Không ghi nhận request 5xx theo tập đo |
| Requests bằng 0 | Không có traffic trong tập đo, chưa đủ nói service khỏe |
| Không có series | No data/missing telemetry, cần kiểm tra |
| Query lỗi/timeout | Không xác minh được trạng thái |
| Sample cũ | Telemetry không đủ mới để quyết định |

## 9. Ví dụ rà soát logs và traces khi tái sử dụng

### 9.1. Loki: nhãn và cấu trúc log đổi

Một dashboard clone từ service checkout sang payment chứa LogQL:

```logql
{service_name="checkout", environment="production"}
  |= "timeout"
```

Nếu chỉ đổi dashboard title thành “Payment Errors” mà không đổi selector, dashboard vẫn đang hiển thị logs của checkout. Nếu application chuyển sang structured logging, `level` có thể nằm trong JSON field thay vì raw text hoặc label.

Kiểm tra:

1. Stream labels có tên/values đúng với service mới?
2. Query đang tìm raw line, parsed JSON field hay rate/count?
3. “Số log errors” được định nghĩa là log entries hay số HTTP requests?
4. Có ingestion sampling/dropping làm mất một phần logs không?
5. Có trace ID trong logs để liên kết Tempo hay không?
6. Log panel có chứa dữ liệu nhạy cảm hoặc trường mới chưa được review không?

Query đếm dòng:

```logql
sum(
  count_over_time(
    {service_name="payment", environment="production"}
      |= "timeout" [5m]
  )
)
```

Nó trả số **log entries** chứa timeout trong cửa sổ 5 phút; đừng đổi tên thành “Số request timeout” nếu không có ánh xạ một-một được chứng minh.

### 9.2. Tempo: trace search và link đã đổi?

Ví dụ một điều kiện TraceQL:

```traceql
{ resource.service.name = "checkout" }
```

Điều kiện này tìm traces có span/resource phù hợp, **không tự động chứng minh trace bị lỗi hoặc chậm**. Khi service được đổi tên, resource attributes có thể đổi, dashboard/links cần cập nhật.

Kiểm tra:

- Trace datasource UID/tenant/retention còn đúng?
- Resource/service name, span attributes và TraceQL semantics còn hợp lệ?
- Log `trace_id` có link sang đúng Tempo datasource không?
- Time range link từ metrics sang traces có đủ rộng do ingest delay/skew không?
- Người xem có quyền mở trace và các span details liên quan không?
- Nếu Service Graph/Node Graph dùng metrics-generator/graph processor, phụ thuộc này còn hoạt động không?

### 9.3. Liên kết ba tín hiệu phải được thử như người sử dụng thật

Một lần review có thể chọn một tình huống có dữ liệu:

1. Mở Time series HTTP 5xx từ Prometheus;
2. Chọn đúng service/environment và time range;
3. Dùng data link mở Loki;
4. Chọn log có trace ID hợp lệ (nếu ứng dụng ghi);
5. Mở Tempo trace theo ID và xem span;
6. Quay lại dashboard bằng URL/bookmark;
7. Ghi kết quả PASS/FAIL cho từng bước.

Không chỉ thử bằng tài khoản admin; hãy thử bằng **role viewer/on-call**. Các đường dẫn có thể chạy với admin nhưng hỏng với người trực vì thiếu quyền datasource.

## 10. Bằng chứng một lần rà soát đạt yêu cầu

### 10.1. Checklist trên bản chạy thật

| Nhóm kiểm tra | Bằng chứng cần lưu | Điều kiện đạt |
|---|---|---|
| Mục đích | Link tới user journey, incident/runbook | Còn phục vụ câu hỏi xác định |
| Ownership | Team/DRI/backup được xác nhận | Có người nhận trách nhiệm |
| Truy vấn | Query và sample result/Inspector | Đúng metric, labels, đơn vị |
| Scope | Test service/env/cluster Multi-value/All | Không lẫn tenant, thiếu population |
| Freshness | Timestamp, ingestion/scrape check | Số liệu đủ mới hoặc cảnh báo rõ |
| No data/error | Test missing stream/source | Không ngụy trang thành healthy |
| Hiển thị | Screenshot, viewport, field config | Title, axis, legend, thresholds đúng |
| Links | Thử metrics → logs → traces | Đúng datasource/tenant/time/context |
| Quyền | Role được phép dùng | Không lộ PII hoặc cho quyền rộng |
| Dependencies | Danh sách UID/alerts/library/playlist | Không bỏ sót nơi đang dùng |
| Hiệu năng | Query duration, response size | Chấp nhận theo tiêu chí nội bộ |
| Quản trị | Ngày, người review, quyết định, ticket | Truy vết được |

### 10.2. Mẫu biên bản review

```text
Dashboard UID: checkout-sli-prod
Version / commit: <điền bản đang triển khai>
Review date: 2026-12-08
Reviewer: <người thực hiện>
Owner decision: Active / Fix required / Deprecate candidate
Scope tested: production, checkout, Last 1h, Last 24h
Query semantics: PASS / FAIL + bằng chứng
Datasource and freshness: PASS / FAIL + bằng chứng
Variables and transformations: PASS / FAIL
Links metrics -> logs -> traces: PASS / FAIL
Viewer permissions: PASS / FAIL
Usage / dependencies: ghi rõ nguồn kiểm tra và giới hạn
Risks and issues: <ticket hoặc mô tả>
Approved by: <người có quyền phê duyệt>
Next review due: <ngày>
```

Không để các trường giả định như `<người thực hiện>` trong biên bản thực. Bài học chỉ đưa **mẫu cách ghi**, không chứng minh một lần review đã diễn ra.

### 10.3. PASS khác việc “không nhìn thấy lỗi”

Một dashboard review đạt khi người thực hiện **thực sự kiểm tra** nhiều phạm vi và ghi evidence. Không có report lỗi từ người dùng chưa chắc panel đúng; query có thể âm thầm bỏ service mới, hoặc traffic biến mất khiến 5xx ratio trông rất thấp.

## 11. Sử dụng dữ liệu truy cập để ưu tiên, không kết luận máy móc

### 11.1. Các tín hiệu sử dụng hữu ích

Tùy phiên bản/edition/cấu hình và quyền quản trị, tổ chức **có thể** thu thập:

- Lần truy cập dashboard gần nhất, số lượt xem theo khoảng;
- Những dashboard nằm trong favorites/bookmarks;
- Dashboard links và references trong runbook/tickets;
- Dashboard được đưa vào playlist/kiosk/NOC;
- Phản hồi trực tiếp của on-call và các nhóm phụ thuộc;
- Lịch sử sửa, issue, pull request và incident annotations;
- Alert links hoặc tài liệu dẫn tới dashboard.

Không khẳng định Grafana mặc định luôn cung cấp báo cáo usage analytics đầy đủ cho mọi edition/version. Nếu không có thống kê trong UI, dùng logging/cơ chế telemetry được phê duyệt hoặc khảo sát owners; tránh thu thập PII trái chính sách để đếm người xem.

### 11.2. Ít lượt xem không có nghĩa không quan trọng

Dashboard dùng để giải quyết **thảm họa hiếm** có thể không được mở suốt sáu tháng nhưng vẫn là công cụ quan trọng. Trái lại, một wallboard bị để mở trên TV cả ngày có thể tạo nhiều requests/views mà không phản ánh có ai **thực sự** dùng để ra quyết định.

Đánh giá sử dụng phải kết hợp:

1. Mục đích/criticality;
2. Người dùng thật đã xác nhận;
3. References trong alert/runbook/incident process;
4. Dữ liệu truy cập (nếu tin cậy);
5. Tình trạng query và bảo mật;
6. Có bản thay thế tốt hơn không.

### 11.3. Ma trận mức độ sử dụng và độ quan trọng

| | Criticality cao | Criticality thấp |
|---|---|---|
| **Sử dụng nhiều** | Ưu tiên review, vận hành và bảo vệ dependencies | Cân nhắc tối ưu/gộp nếu trùng |
| **Sử dụng ít** | Giữ nếu có kịch bản thiết yếu; xác nhận với on-call | Ứng viên review/deprecate nếu có thay thế |

Không dùng ma trận này như thuật toán tự động xóa. Nó là công cụ **ưu tiên câu hỏi cho owner**.

## 12. Khi nào phải đánh dấu dashboard cần rà soát lại ngay?

Ngoài lịch định kỳ, dashboard cần vào trạng thái **Review required** khi xuất hiện bất kỳ tín hiệu quan trọng nào sau đây:

| Tín hiệu | Ví dụ | Hành động |
|---|---|---|
| Owner không còn | Nhóm đổi tên hoặc DRI rời tổ chức | Tìm owner mới và xác nhận bàn giao |
| Query No data | Metric bị đổi tên | Kiểm tra telemetry, không mặc định retire |
| SLI sai nghĩa | Error rate đang được gọi error ratio | Đánh dấu rủi ro, sửa trước khi dùng tiếp |
| Datasource chuyển | Prometheus production đổi UID/tenant | Review query and links + permissions |
| Thay đổi SLO | 5xx objective thay từ 1% sang ngưỡng khác | Review thresholds, labels, runbooks |
| Phân quyền đổi | Chuyển logs sang tenant khác | Kiểm tra viewer access |
| Link hỏng | Tempo trace panel dùng datasource cũ | Sửa UID và context |
| Có dashboard chuẩn mới | Bản “Checkout v2” đã xác nhận | Lập kế hoạch deprecate bản cũ |
| Dashboard trùng lặp | 4 bản tính cùng p95 khác cách | Chọn canonical source, đồng bộ hoặc gộp |
| Thay Grafana version | Plugin/visualization không tương thích | Test phiên bản và import/provisioning |
| Incident cho thấy hiểu nhầm | Stat No data thành 0 | Sửa semantics/threshold/No data ngay |
| Dữ liệu nhạy cảm phát sinh | Log có token/customer ID | Hạn chế truy cập, xử lý bảo mật |

### 12.1. Lỗi nghiêm trọng cần “ngừng tin” trước khi ngừng dashboard

Nếu panel đang tính sai SLI critical, cần **cảnh báo người sử dụng rằng dashboard không đáng tin** cho đến khi sửa. Nhưng điều đó không đồng nghĩa lập tức xóa dashboard: xóa có thể làm mất chứng cứ và cắt đứt quy trình trực. Chọn biện pháp phù hợp:

- Gắn cảnh báo rõ trong description/banner/text panel theo khả năng;
- Tạm ngừng đưa vào wallboard/playlist nếu số sai gây rủi ro;
- Dẫn sang dashboard/alert nguồn chính xác;
- Mở incident hoặc ticket ưu tiên;
- Sửa và kiểm thử, rồi mới chuyển về Active.

Nếu đang lộ thông tin nhạy cảm, dùng biện pháp kiểm soát quyền và xử lý dữ liệu khẩn theo chính sách.

## 13. Xác định điều kiện ngừng sử dụng

### 13.1. Những lý do phù hợp để đề xuất retirement

Một dashboard có thể trở thành ứng viên ngừng dùng khi:

1. **Không còn mục đích:** service đã decommission, luồng nghiệp vụ không còn tồn tại;
2. **Có bản thay thế đã được xác nhận:** cùng câu hỏi, query và links chính xác hơn;
3. **Trùng lặp gây rủi ro:** nhiều bản cùng chức năng nhưng định nghĩa SLI khác nhau;
4. **Không còn nguồn có ý nghĩa:** telemetry/data source đã ngừng theo lộ trình, không có lý do lưu dashboard vận hành;
5. **Không có người nhận sở hữu sau quá trình bàn giao chính thức:** cần quyết định giữ dưới owner mới hay archive;
6. **Phạm vi đã đổi:** dashboard incident tạm thời đã hoàn tất hậu kiểm và được lưu lại như evidence;
7. **Chi phí duy trì vượt giá trị:** sau khi owner và consumers đánh giá, đã có giải pháp tương đương;
8. **Rủi ro bảo mật hoặc sai số không thể khắc phục hợp lý:** theo đánh giá và quyết định có thẩm quyền.

**Điều kiện “có một lý do” chưa đủ để xóa.** Cần xác minh dependencies, consumers, yêu cầu lưu trữ và đường thay thế.

### 13.2. Không nên retire chỉ vì những dấu hiệu sau

| Dấu hiệu | Vì sao chưa đủ? | Nên làm gì trước? |
|---|---|---|
| Không ai mở 90 ngày | Dashboard ứng cứu hiếm có thể rất quan trọng | Hỏi owner/on-call và rà runbook/alerts |
| No data một tuần | Có thể ingestion hoặc service không có traffic | Kiểm tra data source, labels, retention |
| Grafana UI cũ | Có thể sửa layout hoặc nâng phiên bản | Thử sửa/di chuyển hơn là xóa |
| Tên dashboard sai | Không có nghĩa query vô ích | Đổi title/description, giữ UID |
| Có dashboard giống nhau | Chưa chắc cùng SLI/tenant/time range | So query và audience |
| Owner nghỉ việc | Cần bàn giao, không tự động bỏ nghiệp vụ | Chỉ định owner mới |
| Plugin cảnh báo deprecated | Có thể migrate visualization | Lập kế hoạch cập nhật, kiểm chứng tương thích |
| Panel chạy chậm | Có thể tối ưu query | Đo và giảm cardinality, tránh làm mất kênh trực |

### 13.3. Bộ điều kiện quyết định retire

Đề xuất retire nên có **đủ điều kiện xác nhận**:

- [ ] Owner/nhóm có thẩm quyền đã xác nhận mục đích không còn hoặc có bản thay thế;
- [ ] Người dùng/on-call bị ảnh hưởng đã được xác định và tham vấn;
- [ ] Query/SLI cần giữ đã có nơi thay thế hoặc không còn cần;
- [ ] Không còn alert rule, library-panel dependency, playlist, runbook, links trọng yếu chưa được chuyển;
- [ ] Quyền truy cập và lưu trữ lịch sử/snapshot được đánh giá;
- [ ] Dashboard UID, link cũ, folder và repo/provisioning đã có kế hoạch;
- [ ] Có thời điểm ngừng sử dụng, thông báo, khả năng rollback;
- [ ] Có người xác nhận việc gỡ bỏ sau thời gian thông báo.

Nếu một điều kiện quan trọng chưa đạt, **chưa xóa**. Có thể để Deprecated cùng link thay thế và ticket theo dõi.

### 13.4. Bảng quyết định Keep / Fix / Merge / Retire

| Kết quả đánh giá | Quyết định | Ví dụ |
|---|---|---|
| Đúng, có người dùng, có owner | **Keep / Active** | Dashboard Checkout SLI dùng trong ca trực |
| Có giá trị nhưng query/permission sai | **Fix / Review required** | p95 dùng metric cũ, cần migration |
| Hai dashboard cùng câu hỏi/định nghĩa | **Merge / Consolidate** | Bản payment 2 và payment overview trùng |
| Có bản chuẩn thay thế và dependencies được chuyển | **Deprecate → Archive/Retire** | Checkout v1 thay bằng Checkout v2 |
| Service đã ngừng nhưng cần dữ liệu hậu kiểm | **Archive** | Dashboard sự cố/di chuyển hệ thống |
| Dữ liệu nhạy cảm rò rỉ | **Restrict immediately + investigate** | Raw log chứa token trên wallboard |

Không đặt `Retire` như một trạng thái thay thế cho việc xử lý lộ thông tin: security remediation có thể cần thực hiện ngay cả khi vẫn giữ dashboard cho điều tra.

## 14. Quy trình ngừng sử dụng an toàn theo từng giai đoạn

### 14.1. Giai đoạn 1 – Khởi tạo quyết định

Owner lập phiếu:

- UID/title/folder của dashboard;
- Lý do ngừng/đưa về archive;
- Người dùng và các quy trình trực liên quan;
- Dashboard thay thế (nếu có) với UID/URL cụ thể;
- Tình trạng queries/SLIs cần giữ;
- Danh sách alerts/library panels/playlist/links;
- Rủi ro khi xóa và quy định retention;
- Người phê duyệt và thời điểm dự kiến.

Không được chỉ ghi “dashboard cũ nên xóa” mà không có bằng chứng.

### 14.2. Giai đoạn 2 – Kiểm tra dependencies

Các nơi thường bị bỏ sót:

1. Các `dashboardUid` / `panelId` trong alert links/annotations/runbooks;
2. Library panels đang chia sẻ với dashboard khác;
3. Playlists chạy trên NOC/wallboard;
4. Data links từ dashboards khác, table cells, logs derived fields;
5. Bookmarks và URL trong ticket/chat/incident playbook;
6. External links từ portal/tài liệu;
7. Snapshot/export dùng làm báo cáo;
8. Provisioning repository và các bản triển khai đa môi trường.

**Quan trọng:** Không đồng nhất **Grafana alert rule** với **panel**. Trong Grafana Alerting, việc xóa dashboard/panel không nhất thiết xóa alert rule; alert rule có thể tồn tại độc lập hoặc có metadata liên kết. Ngược lại, một số link/annotation của alert tới dashboard/panel có thể hỏng. Phải kiểm tra từng rule và liên kết thực, không đoán “xóa dashboard sẽ xóa/còn giữ tất cả alert”.

### 14.3. Giai đoạn 3 – Chuẩn bị bản thay thế

Nếu có dashboard mới:

1. Xác nhận nó trả **cùng câu hỏi vận hành** hoặc phạm vi đã được chấp thuận;
2. So query 5xx/p95/traffic với bản cũ trong cùng time range;
3. Thử variables, No data, permissions, deep links và source UIDs;
4. Cập nhật các alert/runbook/playlist liên quan;
5. Trình bày rõ phần tính năng chưa tương đương;
6. Có người dùng on-call xác nhận bản mới đủ dùng trong incident.

Không chỉ so screenshot. Hai đồ thị giống nhau có thể tính từ **hai tập traffic khác nhau** hoặc khác rolling window.

### 14.4. Giai đoạn 4 – Gắn nhãn ngừng dùng, thông báo

Nên có thông điệp hiện diện trong dashboard cũ:

> **Dashboard này sắp ngừng sử dụng.** Hãy chuyển sang “Checkout – SLI v2” theo link trong mô tả. Các link runbook/NOC sẽ được cập nhật trước ngày ngừng. Nếu đây là công cụ thiết yếu trong ca trực của nhóm bạn, báo owner qua kênh liên hệ đã công bố.

Tùy Grafana version và quy ước, có thể dùng Text panel, description, dashboard tag `deprecated`, thư mục riêng hoặc thông báo trong catalog. Tag chỉ là nhãn quy trình; nó không tự chuyển hướng hoặc thực thi delete.

Thời gian thông báo có thể 7/14/30 ngày tùy criticality, chính sách và yêu cầu người dùng; đây là **ví dụ**, không phải SLA chung.

### 14.5. Giai đoạn 5 – Archive và backup

Trước khi xóa:

- Export dashboard JSON từ phiên bản phù hợp hoặc giữ định nghĩa trong Git;
- Ghi UID, revision/commit, datasource UID dependencies, owner và thời điểm;
- Lưu bằng chứng review, screenshot/incident context nếu được phép;
- Lưu theo retention/security policy, không giữ secrets hoặc PII ngoài quyền;
- Xác định cách khôi phục và test trong môi trường thích hợp;
- Ghi rõ đây là **bản lưu trữ không còn được bảo đảm theo dữ liệu live**.

Backup JSON của dashboard **không tự lưu** Prometheus metrics, Loki logs hay Tempo traces; các nguồn có retention riêng. Đừng hứa phục hồi dữ liệu sự cố chỉ bằng export dashboard.

### 14.6. Giai đoạn 6 – Gỡ khỏi luồng vận hành

Theo phương thức triển khai:

- **Dashboard quản lý UI:** gỡ/ẩn/xóa theo quyền và cơ chế Grafana đang dùng;
- **Dashboard provisioned:** cập nhật nguồn provisioning và kiểm tra cách hệ thống xử lý delete/orphan theo provider settings/version;
- **Dashboard trong playlist:** loại dashboard cũ và thử trình chiếu thật;
- **Library panel:** không xóa component dùng chung nếu dashboard khác còn tham chiếu;
- **Links/runbooks:** cập nhật UID/link đích và kiểm thử;
- **Permissions:** gỡ quyền/nhóm dữ liệu không còn cần thiết theo chính sách.

Không chỉ xóa JSON khỏi Git rồi mặc định dashboard sẽ biến mất khỏi Grafana: behavior tùy provisioning provider và delete settings. Không chỉ xóa trong UI khi file provisioning sẽ tạo lại hoặc ghi đè vào lần deploy sau.

### 14.7. Giai đoạn 7 – Xác minh sau retire

Kiểm tra:

- Không còn dashboard cũ trên đường trực/NOC nếu đã có kế hoạch gỡ;
- Link từ alert/runbook/playlist đưa tới bản mới hợp lệ;
- Viewer/on-call thực sự có quyền truy cập dashboard thay thế;
- Không có library panel dùng chung bị xóa nhầm;
- Bản archive có thể truy xuất theo chính sách;
- Owner, ticket, lý do và ngày hoàn tất được ghi;
- Có thủ tục rollback khi phát hiện consumer thiết yếu chưa được chuyển.

### 14.8. Sơ đồ quyết định retirement

```mermaid
flowchart TD
    A[Đề xuất ngừng dashboard]
    B{Có owner và lý do được xác nhận?}
    C[Chuyển sang Review required / tìm owner]
    D{Có users, alerts, links còn phụ thuộc?}
    E[Chuyển dependencies và kiểm thử]
    F{Có bản thay thế hoặc mục đích đã hết?}
    G[Tiếp tục giữ / sửa / thiết kế bản mới]
    H[Thông báo Deprecated]
    I[Export/Archive + kiểm tra retention]
    J[Retire theo quy trình deploy]
    K[Kiểm tra links, permissions và rollback]
    A --> B
    B -->|Chưa| C
    B -->|Có| D
    D -->|Có| E --> F
    D -->|Không| F
    F -->|Chưa| G
    F -->|Có| H --> I --> J --> K
```

## 15. Phân biệt sửa, đổi tên, hợp nhất, lưu trữ và xóa

| Nhu cầu thực tế | Hành động ít gây gián đoạn | Điều cần xác minh |
|---|---|---|
| Title chưa rõ, dữ liệu còn đúng | **Rename/Update** | Giữ UID khi vẫn cùng mục đích |
| Metric hoặc label thay đổi | **Repair/Migrate** | SLI và data links sau sửa còn đúng |
| Hai bản có cùng mục đích | **Consolidate** | Audience, queries, variables, links |
| Dashboard phục vụ sự cố hiếm | **Keep + scheduled review** | Criticality không đồng nghĩa view count |
| Có bản thay thế đạt yêu cầu | **Deprecate rồi archive/retire** | Owner, consumers, phụ thuộc đã chuyển |
| Báo cáo hậu kiểm cần truy nguyên | **Archive** | Retention, quyền, provenance |
| Service đã ngừng và không phụ thuộc | **Retire/Delete được phê duyệt** | Backup, links, rollback |
| Phát hiện lộ thông tin nhạy cảm | **Restrict/remediate khẩn cấp** | Tuân thủ chính sách bảo mật |

### 15.1. Archive không đồng nghĩa lưu được dữ liệu historical

Một dashboard JSON export có thể lưu định nghĩa queries, variables và visualization, nhưng **không tự lưu toàn bộ dữ liệu Prometheus, Loki, Tempo**. Nếu retention backend hết, dashboard archive có thể không tái hiện được sự cố dù file JSON còn nguyên.

Với hậu kiểm, lưu evidence theo chính sách: snapshot/screenshot có ngày giờ, timezone, phạm vi, nguồn; số liệu tổng hợp có provenance và phê duyệt lưu trữ. Không xuất raw logs/traces nhạy cảm ngoài phạm vi cho phép chỉ để phòng thiếu dữ liệu.

### 15.2. Khi nào nên giữ UID?

Nếu chỉ đổi title, sửa query để phục hồi cùng SLI, đổi bố cục hoặc chuyển folder, nên xem xét **giữ UID** để không làm hỏng bookmarks và runbook links. Nếu biến “Checkout SLI” thành một dashboard “Payment Capacity” với mục đích/audience hoàn toàn khác, nên cân nhắc **UID mới**, còn UID cũ trải qua deprecation.

UID là định danh được dùng trong URLs và tham chiếu; slug tên dễ đọc không nên là chìa khóa duy nhất. Khi chuyển sang UID khác, kiểm tra và cập nhật links trong alerts, runbooks, playlists và tài liệu ngoài Grafana.

### 15.3. Hợp nhất cần giữ đúng semantic

Trước khi merge hai dashboards, so service/environment/tenant, định nghĩa 5xx, histogram p95, units, threshold, time range, variables, links, quyền và người dùng. Hai dashboards dùng những **người đọc với quyết định khác nhau** có thể nên tồn tại song song nhưng dùng cùng recording rules/SLI definitions.

## 16. Dashboard-as-code và thay đổi do provisioning

### 16.1. Source of truth ở đâu?

Với dashboard được quản lý bằng Git/provisioning, owner phải biết:

1. Repository hoặc hệ thống chứa dashboard definitions;
2. Người review pull request;
3. Cơ chế export/import JSON theo Grafana version;
4. Datasource UID mapping theo môi trường;
5. Quy trình release, rollback và backup;
6. Library panels, alert rules và playlists liên quan;
7. Quan hệ giữa nội dung sửa trong UI và bản provisioned.

Không mặc định thay đổi trực tiếp trong Grafana UI luôn bền vững. Khi provisioning chạy lại, dashboard có thể bị cập nhật/ghi đè theo nguồn cấu hình, tùy provider/version/settings.

### 16.2. Checklist review trong pull request

| Trường/thành phần | Câu hỏi cần trả lời |
|---|---|
| `uid` | Có làm gãy URLs và references hiện có? |
| `title`, `description`, `tags` | Mục đích và owner còn rõ ràng? |
| `datasource.uid` | Có trỏ đúng nguồn/tenant của môi trường? |
| `targets` | PromQL/LogQL/TraceQL có đúng semantics? |
| `templating` | All/Multi-value có làm thay đổi scope ngoài ý muốn? |
| `fieldConfig` | Units/thresholds/value mappings đúng với query raw? |
| `transformations` | Join/group/reduce có bỏ nhãn/đổi giá trị? |
| `links` / data links | Explore/Loki/Tempo/Runbook còn hoạt động? |
| `panels` / library references | Có ảnh hưởng dashboards tái sử dụng khác? |
| Alert associations | Có làm hỏng dashboard/panel links của alert? |

Đừng chỉ phê duyệt bằng screenshot. Hai biểu đồ cùng hình có thể được tính từ datasets, time windows hoặc denominators khác nhau.

### 16.3. Quản lý thay đổi theo môi trường

Dashboard import từ staging có thể trỏ tới datasource UID của staging trong production nếu không map cẩn thận. Phải test datasource UID, tenant, labels, quyền và trạng thái query ở môi trường đích.

Nếu copy dashboard từ service A sang service B, kiểm tra mọi `service` selector, title, thresholds và links; không chỉ sửa một variable. Đưa thay đổi telemetry schema vào danh sách reviewer liên quan.

## 17. Biến lịch rà soát thành công việc có thể theo dõi

### 17.1. Một kỳ review cần có đầu vào và đầu ra

**Đầu vào:** UID, owner, mục đích, nguồn dữ liệu, review date, triggers/issue, bản đang deploy. **Thực hiện:** test bảy lớp từ mục 7. **Đầu ra:** PASS/FIX/DEPRECATE, evidence, người duyệt, ticket và next review.

Lịch có thể do calendar, issue tracker hoặc workflow tổ chức nhắc đến hạn. Không coi việc ghi “review monthly” trong description là bằng chứng tự động thực hiện review.

### 17.2. Các chỉ số quản trị tham khảo

| Chỉ số | Cách xác định | Sai lầm cần tránh |
|---|---|---|
| Dashboard có owner xác nhận | Số dashboards có DRI/team thật / tổng phạm vi active | Ghi tên người đã rời nhóm cũng tính |
| Review đúng hạn | Hoàn tất trước due date / số đến hạn | Dời due date để chỉ số đẹp |
| Dashboard quá hạn | Active dashboards chưa được review khi đến hạn | Lẫn archived với active |
| Review phát hiện lỗi ngữ nghĩa | Số lỗi được ghi nhận và xử lý | Không báo lỗi không có nghĩa 0 |
| Deprecated chưa kết thúc | Số dashboards còn trong transition quá hạn | Thiếu inventory dependencies |
| Drilldown PASS | Links được test bằng viewer role | Chỉ thử bằng admin |
| Coverage runbook/SLI | Workflow trọng yếu có dashboard hợp lệ | Nhiều dashboards chưa chắc đủ coverage |

Ghi rõ denominator và cách đo. Tránh biến KPI quá hạn thành động lực **xóa dashboard critical** thay vì giải quyết rủi ro thật.

### 17.3. Automation chỉ hỗ trợ, không thay phê duyệt

Có thể tự động phát hiện missing owner metadata trong catalog, UID trùng, ngày review quá hạn, datasource UID không còn phù hợp, PR thay threshold thiếu reviewer hoặc broken-link patterns. Tuy nhiên máy khó quyết định “dashboard này còn phục vụ một incident hiếm?” hoặc “có thể ngừng an toàn?”. Cần owner và consumers kiểm tra.

### 17.4. Event-driven review trong pipeline

```text
Application metric schema change
    -> Liệt kê dashboards bị ảnh hưởng
    -> Thông báo owner và maintainer
    -> Tạo PR cập nhật query/units/labels
    -> Đối chiếu SLI ở staging
    -> Viewer/on-call xác nhận điều hướng
    -> Deploy và quan sát
    -> Lưu review evidence, cập nhật next review
```

Nếu thay đổi đã làm hỏng panel đang dùng trực tiếp, xử lý theo mức độ sự cố, không chờ lịch hàng tháng.

## 18. Case study: ba dashboard Checkout trùng nhau

### 18.1. Bối cảnh giả định

| Dashboard | UID minh họa | Owner | Thực trạng |
|---|---|---|---|
| Checkout Legacy | `checkout-legacy` | Người thuộc team cũ đã chuyển việc | p95 histogram cũ, label 5xx sai |
| Checkout SLI v2 | `checkout-sli-v2` | Checkout Reliability | SLI và links đã kiểm chứng |
| Checkout NOC | `checkout-noc` | Platform SRE | Dùng panel copy v1, No data bị thay 0 |

Legacy rất ít được mở nhưng vẫn nằm trong runbook. NOC được mở liên tục trên TV nhưng query sai nghĩa. SLI v2 có query đúng, chưa có bố cục TV.

### 18.2. Phân công trách nhiệm

- Checkout Reliability xác nhận công thức 5xx, p95, thresholds và mục tiêu người dùng;
- Platform SRE chịu trách nhiệm layout, kiosk/playlist và đo độ tươi NOC;
- Technical maintainer sửa queries/JSON và kiểm thử;
- Service/Data source owners xác nhận telemetry, datasource, auth;
- Incident/on-call consumers thử dashboard mới bằng đúng vai trò.

### 18.3. Quyết định theo thứ tự an toàn

1. Thông báo ngay rằng các panel Legacy/NOC đang tính sai hoặc No data bị hiểu thành 0;
2. Đối chiếu v2 với source of truth SLI;
3. Dùng lại định nghĩa SLI v2 để tạo/sửa NOC view;
4. Cập nhật links từ runbook/alerts/playlist;
5. Xác nhận viewer rights và metric freshness;
6. Đánh dấu Legacy Deprecated có link tới v2;
7. Lưu bản cũ theo chính sách và retire khi đủ điều kiện;
8. Ghi owner và lịch review cho v2/NOC.

### 18.4. Kết luận vòng đời

| Dashboard | Quyết định | Khi nào đạt? |
|---|---|---|
| Legacy | Deprecated → Archived/Retired | Đã chuyển references, báo consumers, lưu evidence |
| SLI v2 | Active | Owner nhận, query/links PASS, lịch review rõ |
| NOC | Fix → Active | Cùng SLI, No data/freshness đúng, kiosk được thử |

**Bài học:** Dashboard nhiều lượt xem vẫn có thể không đáng tin; dashboard ít view vẫn có thể là tài sản quan trọng. Quyết định dựa vào **công dụng, correctness, ownership và dependencies**.

## 19. Biểu mẫu có thể áp dụng

### 19.1. Dashboard ownership card

```text
Dashboard title:
Dashboard UID:
Folder / URL:
Purpose / Audience:
Criticality:
Owner team / DRI:
Backup contact / escalation:
Technical maintainer:
Service / SLI authority:
Data source owner(s):
Datasource UIDs / tenants:
Related alerts / runbooks / library panels / playlists:
Provisioning source / commit:
Last review date:
Next review date:
Review evidence:
Lifecycle status:
Replacement UID / URL (if deprecated):
Retention / archive rule:
```

### 19.2. Review ticket

```text
Subject: Review dashboard <UID> - <date>
Reason: Scheduled / Incident / Schema change / Handover
Owner and reviewer:
Dashboard deployed revision:
Scope and time range:
Checks:
  [ ] Query semantics and units
  [ ] Data source and freshness
  [ ] Variables, All/Multi-value, transformations
  [ ] Prometheus -> Loki -> Tempo drilldown
  [ ] Viewer-only permissions
  [ ] Alerts/library/playlist/runbook references
  [ ] Performance, provisioning and rollback
Outcome: PASS / FIX REQUIRED / DEPRECATE CANDIDATE
Evidence and issues:
Approver:
Next review due:
```

### 19.3. Retirement decision

```text
Dashboard UID / current owner:
Retirement reason and evidence:
Replacement UID / URL (if any):
Affected users / criticality:
Dependencies inventory: DONE / NOT DONE
Alert, runbook, playlist and library checks:
Viewer test of replacement: PASS / FAIL
Announcement and transition date:
Approved archive/backup location:
Retention/privacy review:
Approver:
Removal procedure:
Rollback procedure and owner:
Post-removal verification / date:
```

Các mẫu trên là **mẫu tài liệu quản trị**, không phải schema Grafana API hoặc cam kết một review đã xảy ra. Hồ sơ thực phải điền bằng dữ liệu kiểm chứng được, không giữ các placeholders.

## 20. Những sai lầm quản trị thường gặp

| Sai lầm | Tác hại | Cách phòng tránh |
|---|---|---|
| “Người tạo = owner mãi mãi” | Không ai nhận khi người tạo chuyển nhóm | Owner team, DRI và backup xác nhận |
| Chỉ ghi team mà không có contact | Không biết gọi ai khi panel hỏng | Kênh liên hệ và escalation rõ |
| Mọi dashboard review hàng tuần | Tốn công nhưng chưa ưu tiên rủi ro | Cadence theo criticality và triggers |
| Đợi tới lịch quý khi metric đổi | Dashboard sai trong ca trực | Event-driven review ngay khi schema đổi |
| Ít views nên xóa | Mất dashboard dùng cho sự cố hiếm | Xét criticality và references |
| No data nên retire | Telemetry có thể chỉ đang hỏng | Chẩn đoán datasource, labels, retention |
| Sửa title mà không sửa query | Sai SLI không được phát hiện | Kiểm tra title–query–unit |
| Đổi unit thành % để “đẹp” | Có thể biến CPU cores thành số phần trăm giả | Xác nhận công thức và mẫu số |
| Chỉ kiểm tra bằng admin | On-call không mở được Loki/Tempo | Test viewer role và tenant |
| Xóa JSON trong repo rồi mặc định đã xóa Grafana | Provisioning có thể giữ lại/cấp lại dashboard | Xác minh provider settings và deployment |
| Xóa trong UI khi Git là source of truth | Dashboard xuất hiện lại | Thay đổi qua pipeline chính thức |
| Đổi UID mỗi lần rename | Bookmarks và alerts links bị gãy | Giữ UID khi mục đích không đổi |
| Xóa library panel dùng chung | Các dashboards khác hỏng | Kiểm tra dependency references |
| Xóa dashboard rồi nghĩ alert sẽ được dọn sạch | Alert rules/links có thể độc lập | Kiểm tra rule, dashboard/panel associations |
| Giữ archive nhưng quên retention dữ liệu | Không tái hiện được incident | Lưu evidence đúng chính sách |
| Chỉ ghi trạng thái `reviewed` trên catalog | Thiếu bằng chứng test | Review log, query evidence và approver |
| Dựa vào tags để cấp/giới hạn quyền | Dữ liệu bị truy cập ngoài phạm vi | Backend/Grafana permissions thực tế |
| Giấu No data bằng value mapping 0 | Hiểu nhầm dịch vụ khỏe | Nhãn Unknown/Stale/No data |
| Không thông báo bản thay thế | Người dùng tiếp tục dựa vào bản sai | Deprecated notice và link rõ |
| Retire để giảm KPI “quá hạn review” | Mất tài sản cần thiết | KPI có denominator và phản biện rủi ro |

## 21. Checklist nghiệm thu cho dashboard được tái sử dụng

### 21.1. Ownership và bối cảnh

- [ ] Dashboard có UID/title/folder rõ ràng.
- [ ] Mục đích, người dùng, môi trường được mô tả đúng.
- [ ] Owner team, DRI và backup đã xác nhận.
- [ ] Technical maintainer và các chủ datasource có liên hệ.
- [ ] Criticality được xác định có lý do.
- [ ] Next review date và trigger theo sự kiện được ghi.

### 21.2. Tính chính xác và điều tra

- [ ] Query metrics đúng counter/rate/ratio/p95 và đơn vị.
- [ ] Source labels và population chính xác.
- [ ] Variable Single/Multi-value/All hoạt động như mong muốn.
- [ ] Transformations, overrides, thresholds không đổi sai nghĩa.
- [ ] No data/zero traffic/stale/error được phân biệt.
- [ ] Các data links mở đúng Prometheus/Loki/Tempo context.
- [ ] Nếu có trace/log sampling, giới hạn đã được giải thích.
- [ ] Time range và query freshness đáp ứng mục tiêu.

### 21.3. Vận hành, bảo mật và vòng đời

- [ ] Viewer/on-call có quyền xem các datasource cần thiết.
- [ ] Không lộ credentials/PII trong queries, titles, exports, links.
- [ ] Alert rules và associations đã được kiểm tra.
- [ ] Library panels, playlists, NOC screens, runbooks đã được ghi.
- [ ] Provisioning source và rollback path rõ.
- [ ] Dashboard replacement (nếu có) đã được test.
- [ ] Review evidence và người phê duyệt đã lưu.
- [ ] Ngày rà soát kế tiếp và quyết định Keep/Fix/Deprecate/Retire được ghi.

## 22. Bài thực hành: lập ownership, lịch review và quyết định retirement

### 22.1. Tình huống

Một tổ chức có sáu dashboards Grafana. Dữ liệu sau **chỉ là bài tập giả định**:

| Dashboard | Owner hiện tại | Kỳ review gần nhất | Dấu hiệu |
|---|---|---|---|
| Checkout SLI | Checkout Reliability | 5 tuần trước | Dùng trực production, sau deploy metric status đổi |
| Payment Errors | Nhóm cũ đã giải thể | Không rõ | No data, không có review ticket |
| NOC Overview | Platform SRE | 2 tháng trước | 24/7 TV; No data hiển thị xanh |
| Kubernetes Capacity | Platform SRE | 4 tháng trước | Đã đổi cluster labels |
| Incident 2025-07 | Incident Management | Hơn 1 năm | Postmortem hoàn tất, có runbook link |
| Checkout v1 | Người tạo đã nghỉ | Hơn 1 năm | Có Checkout v2 thay thế nhưng playlist còn dùng v1 |

Mục tiêu: không quyết định xóa dựa vào trực giác; phải kiểm tra **người chịu trách nhiệm, dữ liệu, dependencies và điều kiện chuyển đổi**.

### Phần A – Kiểm kê và phân công

1. Tạo danh sách UID/title/folder/URL của sáu dashboards từ dữ liệu giả định (đặt UID minh họa nếu bài không cho).
2. Điền mục đích, audience, criticality và owners vào ownership cards.
3. Phân biệt owner, technical maintainer, SLI owner và datasource owner.
4. Với Payment Errors và Checkout v1, mô tả quy trình tìm/nhận owner mới.
5. Chỉ định backup/escalation cho các dashboards critical.
6. Lập RACI cho thay query SLI và retire dashboard Checkout.

### Phần B – Đặt lịch

7. Phân loại Critical, Operational, Reference/Temporary có lý do.
8. Đề xuất cadence theo từng loại (ví dụ tháng/quý/sau postmortem).
9. Ghi next review dựa trên lần review thực sự được xác nhận.
10. Nhận diện dashboards cần **event-driven review ngay** thay vì chờ lịch.
11. Tạo mẫu review ticket có owner, due date, checklist và evidence.

### Phần C – Kiểm tra truy vấn và điều hướng

12. Với Checkout SLI, xác định label status đã đổi thành gì trong giả định; mô tả cách tìm và sửa query sau kiểm chứng.
13. Với NOC, mô tả test để phân biệt `No data` và giá trị lỗi bằng 0.
14. Với Kubernetes Capacity, chọn cách xác minh label cluster mới và Multi-value/All.
15. Kiểm tra datasource UIDs/tenants và Grafana viewer permissions.
16. Thử luồng Prometheus metric → Loki logs → Tempo trace theo một service và time range.
17. Ghi PASS/FAIL và ảnh/chỉ số/query evidence thích hợp.
18. Đề xuất sửa title/unit/description nếu query còn chạy nhưng semantics sai.

### Phần D – Quyết định Keep/Fix/Merge/Archive/Retire

19. Với Checkout SLI: xác định kế hoạch khắc phục metric label, thời hạn và owner.
20. Với Payment Errors: vì sao No data **chưa đủ** để retire?
21. Với NOC: điều gì khiến nó cần ưu tiên sửa dù có nhiều lượt xem?
22. Với Incident 2025-07: đánh giá việc archive theo yêu cầu evidence và runbook.
23. Với Checkout v1: liệt kê references cần chuyển sang v2.
24. Lập đề xuất Deprecated → Archive/Retire cho Checkout v1 có người duyệt.
25. Xác định các điều kiện khiến chưa được xóa v1, ví dụ playlist hoặc alert link chưa di chuyển.

### Phần E – Mô phỏng bàn giao và ngừng sử dụng

26. Viết thông báo deprecated có UID bản cũ và URL bản mới.
27. Viết checklist thử bản thay thế với đúng viewer role.
28. Ghi cách export/backup dashboard definition và lưu theo chính sách.
29. Mô tả thay đổi ở provisioning repository, không xóa file tùy tiện.
30. Lập phương án rollback nếu dashboard v2 xảy ra lỗi trong ca trực.
31. Kiểm tra links từ runbook/playlist/NOC screen sau khi chuyển.
32. Điền “final verification date, owner, evidence” vào retirement record.

### Phần F – Báo cáo

33. Trình bày bảng quyết định cuối cùng cho sáu dashboards.
34. Phân biệt lỗi do thiếu owner với lỗi do thiếu dữ liệu hoặc sai metric.
35. Đề xuất một KPI quản trị có denominator rõ.
36. Chỉ ra một nguy cơ khi chỉ tối ưu số dashboard “ít được xem”.
37. Nêu lý do không tự động xóa dashboard dựa trên ngày tạo hoặc last-view.
38. Ghi lại các câu hỏi chưa có bằng chứng và hành động cần làm tiếp.

### 22.2. Đáp án định hướng

| Dashboard | Hướng xử lý có thể đúng | Điều kiện quan trọng |
|---|---|---|
| Checkout SLI | **Fix then Active** | Cập nhật status label và kiểm tra lại tỷ lệ 5xx/p95 |
| Payment Errors | **Review required / assign owner** | Tìm nguyên nhân No data và xác minh giá trị sử dụng |
| NOC Overview | **Fix urgently** | Không hiển thị No data như healthy, thêm freshness |
| Kubernetes Capacity | **Review and repair** | Nhãn cluster mới, links, variables |
| Incident 2025-07 | **Archive candidate** | Đảm bảo runbook/evidence và retention |
| Checkout v1 | **Deprecated → Retire candidate** | Playlist, alerts, links và viewers đã chuyển sang v2 |

Đây là **đáp án có điều kiện**, không phải lệnh xóa. Nếu bài tập bổ sung thông tin khác, quyết định có thể thay đổi.

## 23. Rubric đánh giá bài thực hành

| Năng lực | Điểm | Tiêu chí |
|---|---:|---|
| Xác định ownership/DRI/backup và RACI | 15 | Không nhầm owner với người tạo hoặc Editor |
| Hồ sơ inventory và dependencies | 15 | UID, scope, datasource, alerts, links, runbooks |
| Lịch review và triggers | 15 | Có criticality, due date và event-driven review |
| Độ tin cậy query/SLI/No data | 20 | Phân biệt metric sai, zero, stale, missing |
| Đánh giá sử dụng/retirement | 15 | Không xóa vì ít views, có lý do Keep/Fix/Retire |
| Kế hoạch deprecated/backup/migration/rollback | 15 | Thử viewers và dependencies đầy đủ |
| Bảo mật và bằng chứng | 5 | Quyền, privacy, record có người duyệt |
| **Tổng** | **100** | Gợi ý đạt 80 và không được bỏ qua dependencies critical |

## 24. Câu hỏi tự kiểm tra

1. Vì sao người tạo dashboard không mặc định là owner lâu dài?
2. Dashboard owner, technical maintainer và data source owner khác nhau ở điểm nào?
3. DRI và backup contact giúp xử lý trường hợp nào?
4. Tại sao owner metadata nên liên kết team và có đầu mối cụ thể?
5. RACI chữ A và R khác nhau thế nào?
6. Vì sao có quyền Editor chưa đủ để phê duyệt thay đổi SLO?
7. Những trường tối thiểu nào nên có trong dashboard ownership card?
8. Dashboard UID và dashboard title có vai trò khác nhau ra sao?
9. Vì sao dashboard critical nên có lịch rà soát và trigger theo sự kiện?
10. Kể ba thay đổi buộc dashboard review trước hạn.
11. Vì sao một query trả dữ liệu vẫn có thể sai ngữ nghĩa?
12. `rate(http_requests_total[5m])` khác error ratio phần trăm thế nào?
13. Vì sao histogram p95 dùng raw seconds nhưng threshold đặt 500 có thể sai?
14. Một panel log errors có đại diện số HTTP requests lỗi không?
15. Khi Service A được clone sang Service B, những labels/links nào phải xem lại?
16. Vì sao testing bằng admin không đủ để xác nhận data link?
17. Tại sao No data chưa đủ để xác định dashboard không còn được dùng?
18. Một dashboard mở liên tục trên TV có chắc được nhiều người sử dụng không?
19. Vì sao dashboards cho thảm họa hiếm vẫn có thể quan trọng khi ít views?
20. Điều kiện nào chứng minh dashboard cũ có bản thay thế đủ dùng?
21. Tại sao trước khi retire phải kiểm tra alert rules và panel links?
22. Library panel dùng chung tạo rủi ro gì khi xóa?
23. Xóa JSON khỏi Git có bảo đảm dashboard biến mất ở Grafana không?
24. Export dashboard JSON có lưu được dữ liệu Prometheus/Loki/Tempo lịch sử không?
25. Có nên giữ UID cũ khi chỉ đổi title không? Khi đổi hẳn mục đích thì sao?
26. Archive và delete khác nhau thế nào?
27. Vì sao không nên đánh dấu `reviewed` nếu không có evidence?
28. Khi không có owner, có nên tự chỉ định một cá nhân bất kỳ để retire không?
29. Trường hợp lộ PII qua panel cần làm gì trước kỳ review tiếp theo?
30. Sau retire, cần xác minh những bước nào để bảo đảm ca trực không bị gián đoạn?

**Gợi ý đáp án:** (1) vai trò nhân sự thay đổi; (2) quyết định/sửa kỹ thuật/nguồn; (3) nghỉ phép/chuyển nhóm; (4) tính bền vững và liên hệ; (5) A chịu trách nhiệm/phê duyệt, R thực hiện; (6) quyền kỹ thuật khác governance; (7) UID, mục đích, owner, nguồn, criticality, review, links; (8) định danh bền vs tên hiển thị; (9) độ rủi ro cao, thay đổi bất thường; (10) schema, SLO, datasource, owner, quyền; (11) đơn vị/aggregation/population có thể sai; (12) tốc độ vs phần trăm có mẫu số; (13) 500 ms = 0,5 s; (14) không; (15) service/environment/tenant/route/trace link; (16) viewer có thể thiếu quyền; (17) có thể do telemetry; (18) không, có thể kiosk tự chạy; (19) dùng khi sự cố hiếm; (20) cùng mục đích/SLI/links và đã test; (21) tránh link đứt và giả định sai về alert lifecycle; (22) ảnh hưởng nhiều dashboards; (23) phụ thuộc provisioning settings; (24) không; (25) thường có, khi đổi mục đích cân nhắc UID mới; (26) giữ evidence vs gỡ sử dụng/xóa; (27) không có căn cứ; (28) không; (29) kiểm soát quyền và xử lý bảo mật ngay; (30) viewer, links, playlist, alerts, rollback và record.

## 25. Ghi nhớ

**Xác định chủ sở hữu, lịch rà soát và điều kiện ngừng sử dụng** là nền tảng của việc tái sử dụng dashboard Grafana một cách tin cậy. Mỗi dashboard đang được vận hành cần có **owner team/DRI, technical maintainer, backup, mục đích sử dụng, criticality và dependencies**. Cadence review phải phản ánh rủi ro; khi metric schema, datasource, SLO, quyền hoặc tổ chức thay đổi, cần review theo sự kiện chứ không chờ lịch.

Review phải xác minh **ngữ nghĩa query, đơn vị, scope, variables, No data/staleness, data links, quyền và provisioning**. Ít lượt xem không tự chứng minh dashboard vô dụng; No data không tự chứng minh service đã ngừng; tồn tại alert/dashboard link có thể khiến việc xóa gây sự cố vận hành. Khi retire, thực hiện theo chuỗi **xác nhận lý do → rà phụ thuộc → kiểm thử bản thay thế → thông báo deprecated → archive/backup → gỡ triển khai → kiểm chứng và rollback**. Dashboard là tài sản vận hành có hợp đồng với người sử dụng; kết thúc vòng đời chỉ an toàn khi **không còn ai phụ thuộc mà chưa được chuyển giao**.
