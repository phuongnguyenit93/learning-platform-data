# Thiết kế cấu trúc tệp và quyền sở hữu theo dịch vụ

Trong chương **Cảnh báo bằng mã** của `DEVOPS_ALERTING_STRATEGY`, bài học này hướng dẫn tổ chức các quy tắc cảnh báo thành những tệp có cấu trúc rõ ràng và gắn trách nhiệm vận hành với từng dịch vụ. Khi alert rule, routing, template và kiểm thử nằm rải rác trong một cấu hình lớn, người thay đổi khó biết phạm vi ảnh hưởng, reviewer khó xác định ai cần phê duyệt, còn cảnh báo có thể đến một đội không có quyền xử lý nguyên nhân.

Thiết kế alerts-as-code tốt phải trả lời được ba câu hỏi: quy tắc của dịch vụ nằm ở đâu, ai chịu trách nhiệm thay đổi và duy trì quy tắc đó, và hệ thống kiểm tra bằng cách nào để không đưa vào production một rule thiếu chủ sở hữu. Cấu trúc tệp là cách biểu đạt ranh giới trách nhiệm; metadata, registry, CODEOWNERS, CI và routing giúp ranh giới đó có hiệu lực trong quy trình phát triển lẫn lúc trực sự cố.

## Mục tiêu học tập

Sau bài học, người vận hành có thể:

- Chọn cấu trúc thư mục theo dịch vụ để tìm rule, route, test và tài liệu vận hành nhanh chóng.
- Phân biệt quyền sở hữu mã nguồn (ai review/approve) với quyền sở hữu vận hành (ai nhận và xử lý alert).
- Thiết kế metadata bắt buộc để mỗi rule xác định được service, team, severity và runbook.
- Dùng service catalog hoặc registry làm nguồn dữ liệu chuẩn cho owner và tuyến nhận cảnh báo.
- Viết kiểm tra tự động để chặn rule thiếu owner, team không hợp lệ hoặc route không có người nhận.
- Quản lý rule dùng chung, ngoại lệ, thay đổi owner, deprecation và chuyển giao dịch vụ.
- Đưa kiểm thử cấu hình, kiểm thử chính sách ownership và phê duyệt của đúng đội vào CI.

## 1. Nguyên tắc tổ chức alerts-as-code

### Cấu trúc phản ánh ranh giới dịch vụ

Một dịch vụ nên có một vị trí dễ dự đoán chứa những gì đội sở hữu cần duy trì: alert rules, route hoặc routing metadata, test, tài liệu runbook và thông tin owner. Khi tìm một rule, người vận hành có thể bắt đầu từ tên service thay vì phải tìm trong một file tổng hợp hàng nghìn dòng.

Ví dụ cấu trúc tham khảo:

```text
observability/
  alerts/
    services/
      payments-api/
        rules/
          availability.yml
          latency.yml
          saturation.yml
        routing.yml
        tests/
          availability.test.yml
          latency.test.yml
        README.md
      orders-api/
        rules/
        routing.yml
        tests/
        README.md
    shared/
      rules/
        infrastructure.yml
      templates/
        annotations.tmpl
      tests/
    catalog/
      services.yml
    schemas/
      alert-rule.schema.json
    scripts/
      validate-ownership.py
  CODEOWNERS
```

Đây là ví dụ để minh họa ranh giới; hãy điều chỉnh tên thư mục và định dạng theo hệ thống triển khai hiện có. Không tạo thêm nhiều lớp thư mục chỉ để phản ánh mọi nhãn kỹ thuật. Một người trực cần xác định được nơi sửa rule trong vài bước và biết ai chịu trách nhiệm.

### Một nguồn chuẩn cho mỗi thông tin

Tránh khai báo cùng một owner ở nhiều nơi rồi để các giá trị dần lệch nhau. Có thể chọn service catalog làm nguồn chuẩn về `service`, `team`, kênh trực, dashboard và runbook. Tệp alert tham chiếu service bằng định danh ổn định; validator đối chiếu định danh đó với catalog để kiểm tra owner còn hoạt động.

Nếu hệ thống chưa có service catalog, có thể bắt đầu bằng một registry nhỏ được quản lý trong repository. Khi có catalog chính thức, chuyển sang đồng bộ hoặc sinh metadata từ nguồn đó. Dù chọn cách nào, phải xác định rõ nơi có thẩm quyền cập nhật owner để tránh việc một người sửa CODEOWNERS, người khác sửa routing và người khác nữa sửa file README.

### Tách phần riêng của dịch vụ và phần dùng chung

Rule có ngữ nghĩa riêng của dịch vụ nên nằm trong thư mục dịch vụ. Rule hạ tầng dùng chung, chẳng hạn node exporter hoặc tình trạng cụm giám sát, nên nằm trong khu vực `shared` với owner là đội platform/SRE tương ứng. Template, schema và hàm kiểm tra cũng nên có owner rõ ràng vì thay đổi chúng có thể ảnh hưởng nhiều dịch vụ.

Không đưa rule riêng của một service vào thư mục shared chỉ vì nhiều người có thể đọc nó. Một rule chỉ nên dùng chung khi điều kiện, nhãn, mức độ ưu tiên và hành động vận hành thực sự giống nhau. Nếu mỗi dịch vụ cần một ngưỡng hoặc runbook khác nhau, hãy dùng module/template chung có tham số và giữ cấu hình cụ thể tại service.

## 2. Phân biệt quyền sở hữu mã nguồn và quyền sở hữu vận hành

Hai khái niệm này liên quan nhưng không thay thế nhau.

| Loại ownership | Câu hỏi cần trả lời | Cơ chế thể hiện | Kết quả mong đợi |
|---|---|---|---|
| Code ownership | Ai phải review và approve thay đổi file? | CODEOWNERS, branch protection, reviewer policy | Thay đổi được người có trách nhiệm xem xét |
| Service ownership | Đội nào chịu trách nhiệm về sức khỏe và hành vi dịch vụ? | Service catalog/registry | Có một owner chính thức và thông tin liên hệ |
| Alert ownership | Đội nào phải điều tra khi rule firing? | Label/annotation `team`, Alertmanager route hoặc notification policy | Alert đến đúng đội trực |
| Shared component ownership | Ai duy trì template, schema, rule nền và validator? | CODEOWNERS khu vực shared và registry | Thay đổi dùng chung có reviewer và owner vận hành |

Một file có thể được đội SRE review vì nó nằm trong vùng cấu hình nhạy cảm, nhưng alert trong file vẫn phải route tới đội payments nếu payments sở hữu dịch vụ gây ra tín hiệu. Ngược lại, CODEOWNERS của thư mục payments không tự động khiến Alertmanager gửi page đến đội payments. Cần kiểm tra riêng cả hai đường đi.

### Owner phải là một định danh có thể xác minh

Nên dùng tên team hoặc service ID ổn định như `team: payments` và `service: payments-api`, không dùng tên cá nhân làm owner lâu dài. Nhân sự thay đổi, ca trực luân phiên và tổ chức có thể tái cơ cấu; team ID có thể được ánh xạ sang nhóm trực hoặc kênh hiện hành trong catalog.

Mỗi service cần có tối thiểu:

- Một đội owner chính chịu trách nhiệm cuối cùng.
- Một tuyến nhận cảnh báo đang hoạt động, có người trực hoặc cơ chế escalation.
- Một dashboard vận hành và runbook có thể truy cập.
- Một owner dự phòng hoặc tuyến fallback khi đội chính chưa được khai báo hoặc không phản hồi.
- Người chịu trách nhiệm duyệt thay đổi ownership trong catalog.

Nếu nhiều đội cùng tham gia, hãy ghi primary owner và các đội phối hợp riêng. Không dùng danh sách team dài làm giá trị `owner` duy nhất vì hệ thống routing khó chọn người chịu trách nhiệm chính.

## 3. Quy ước đặt tên và metadata của rule

### Định danh ổn định

Tên file và tên alert nên mô tả service hoặc thành phần cùng điều kiện cần phát hiện. Ví dụ:

- File: `rules/availability.yml`, `rules/latency.yml`, `rules/queue.yml`.
- Alert: `PaymentsApiHighErrorRate`, `PaymentsApiLatencySloBurn`, `PaymentsQueueBacklog`.
- Service ID: `payments-api`.
- Team ID: `payments`.

Tránh tên quá chung như `HighError`, `CriticalAlert` hoặc `Rule1`; chúng không cho biết tín hiệu thuộc hệ thống nào. Cũng không gắn môi trường vào tên alert nếu môi trường đã được biểu diễn bằng label chuẩn và không cần một định danh riêng.

### Labels và annotations

Labels dùng để định danh, lọc, group và routing; chúng nên ổn định và có tập giá trị giới hạn. Annotations cung cấp nội dung cho con người như mô tả, hành động và liên kết runbook.

Ví dụ một Prometheus alert rule:

```yaml
groups:
  - name: payments-api.availability
    rules:
      - alert: PaymentsApiHighErrorRate
        expr: |
          sum(rate(http_requests_total{
            service="payments-api",status=~"5.."
          }[5m]))
          /
          clamp_min(sum(rate(http_requests_total{
            service="payments-api"
          }[5m])), 1e-9) > 0.02
        for: 10m
        labels:
          service: payments-api
          team: payments
          severity: page
          environment: production
        annotations:
          summary: "Tỷ lệ lỗi 5xx của payments-api tăng"
          description: "Kiểm tra error rate, latency và dependency của payments-api."
          runbook_url: "https://runbooks.example.invalid/payments/high-error-rate"
          dashboard_url: "https://monitoring.example.invalid/d/payments-api"
```

URL trong ví dụ là địa chỉ minh họa; khi triển khai phải thay bằng liên kết thực có quyền truy cập phù hợp. Expression cũng chỉ là ví dụ schema, cần điều chỉnh metric, label và ngưỡng theo SLI/SLO thực tế.

Các trường tối thiểu nên được kiểm tra:

| Trường | Mục đích | Kiểm tra |
|---|---|---|
| `alert` | Tên rule duy nhất trong phạm vi quản lý | Không rỗng, không trùng |
| `service` | Định danh dịch vụ | Tồn tại trong registry |
| `team` | Đội vận hành chịu trách nhiệm | Team hợp lệ và có tuyến trực |
| `severity` | Mức độ xử lý | Thuộc tập giá trị được cho phép |
| `environment` | Phạm vi môi trường | Giá trị chuẩn, không tùy tiện |
| `summary` | Tóm tắt tín hiệu | Có nội dung dễ hiểu |
| `description` | Điều kiện và bối cảnh | Nêu tín hiệu, phạm vi hoặc bước điều tra đầu tiên |
| `runbook_url` | Hướng dẫn xử lý | URL hợp lệ và có thể truy cập |

Không đặt `runbook_url`, `dashboard_url` hoặc nội dung giải thích dài vào labels. Annotation không tham gia fingerprint như label, nên có thể thay đổi câu chữ mà không tạo ra một danh tính alert mới.

## 4. Service registry và hợp đồng ownership

Một registry tối thiểu có thể được biểu diễn như sau:

```yaml
services:
  payments-api:
    team: payments
    on_call: payments-primary
    fallback_team: sre-platform
    runbook: https://runbooks.example.invalid/payments
    dashboard: https://monitoring.example.invalid/d/payments-api
    status: active
  orders-api:
    team: commerce
    on_call: commerce-primary
    fallback_team: sre-platform
    runbook: https://runbooks.example.invalid/orders
    dashboard: https://monitoring.example.invalid/d/orders-api
    status: active
```

Registry nên lưu định danh và tham chiếu tới nguồn quản lý team/on-call, tránh lưu token hoặc webhook secret. `fallback_team` là nơi nhận cảnh báo khi mapping chính bị thiếu hoặc không còn hiệu lực; fallback không thay thế việc sửa ownership gốc.

### Hợp đồng ownership cho một service

Một service được coi là đủ điều kiện đưa alert vào production khi:

1. Có service ID duy nhất và trạng thái `active` trong registry.
2. Có đúng một primary team được chỉ định cho trách nhiệm cuối cùng.
3. Primary team ánh xạ tới một tuyến on-call còn hoạt động.
4. Có fallback team để xử lý trường hợp routing không tìm được owner.
5. Có runbook và dashboard được kiểm tra định kỳ.
6. Có CODEOWNERS hoặc chính sách review tương đương cho thư mục của service.
7. Có quy trình cập nhật ownership khi service chuyển đội, đổi tên hoặc ngừng hoạt động.

Nếu một service chưa có đủ thông tin, có thể cho phép chạy ở môi trường development với nhãn `severity: ticket` và route sandbox, nhưng production phải bị chặn theo policy. Không âm thầm gửi alert production tới một hộp thư chung mà không có người chịu trách nhiệm.

## 5. Ánh xạ ownership trong CODEOWNERS và routing

### CODEOWNERS cho review

Ví dụ:

```text
# Rule và kiểm thử riêng của dịch vụ
/observability/alerts/services/payments-api/ @org/payments
/observability/alerts/services/orders-api/ @org/commerce

# Hạ tầng giám sát và thư viện dùng chung
/observability/alerts/shared/ @org/sre-platform
/observability/alerts/schemas/ @org/sre-platform
/observability/alerts/scripts/ @org/sre-platform

# Registry ảnh hưởng đến quyền sở hữu và định tuyến
/observability/alerts/catalog/ @org/sre-platform @org/service-owners
```

Tên nhóm trong ví dụ cần được thay bằng team hoặc group thực tế của hệ thống quản lý mã nguồn. CODEOWNERS chỉ yêu cầu review theo đường dẫn; cần bật branch protection hoặc quy tắc bắt buộc review thì yêu cầu đó mới ngăn merge khi chưa được phê duyệt.

### Routing cho alert đang firing

Alertmanager hoặc notification system có thể route theo label `team`, `service`, `severity` và `environment`. Ví dụ cấu hình khái niệm:

```yaml
route:
  receiver: sre-platform-fallback
  group_by: [alertname, service, environment, region]
  routes:
    - matchers:
        - team="payments"
      receiver: payments-on-call
    - matchers:
        - team="commerce"
      receiver: commerce-on-call
```

Đây là ví dụ rút gọn để minh họa mapping; cú pháp matcher, thứ tự route và cơ chế tiếp tục đánh giá route phụ thuộc phiên bản Alertmanager cùng cấu hình triển khai. Hãy kiểm tra cấu hình thực tế bằng công cụ tương ứng trước khi rollout.

Route mặc định nên là một fallback có người theo dõi. Nếu label `team` bị thiếu, cảnh báo phải được giữ lại và gửi tới fallback hoặc tạo tín hiệu cấu hình lỗi; không được drop im lặng. Nếu route có thể match nhiều team, cần quy định rõ primary receiver và cách gửi thông báo phối hợp để tránh nhiều đội cùng nghĩ đội khác đang xử lý.

## 6. Chính sách chặn rule thiếu chủ sở hữu

### Fail closed đối với production

Một rule production không có `service` hoặc `team` là một rủi ro vận hành: khi firing, không có đội chịu trách nhiệm rõ ràng. CI cần kiểm tra ownership trước khi rule được merge hoặc phát hành.

Các điều kiện cần fail:

- Thiếu label `service` hoặc giá trị không có trong service registry.
- Thiếu label `team`, team không tồn tại hoặc team không ánh xạ được tới on-call.
- Team trong rule khác với primary team trong registry mà không có ngoại lệ được phê duyệt.
- Thiếu severity hoặc dùng severity ngoài tập chuẩn.
- Thiếu runbook cho alert yêu cầu hành động của người trực.
- Thư mục service không có CODEOWNERS hợp lệ hoặc group không còn tồn tại.
- Route production không có receiver hợp lệ và fallback.
- Rule shared không khai báo owner của shared component.

Không tự động gán owner theo người tạo commit, người mở pull request hoặc người gần đây sửa file. Những thông tin đó không phản ánh trách nhiệm vận hành và thay đổi theo từng lần commit.

### Ngoại lệ phải có phạm vi và thời hạn

Một số rule có thể chưa thuộc service cụ thể, ví dụ rule khám phá tài nguyên mới hoặc rule tạm thời trong quá trình migration. Ngoại lệ cần được khai báo rõ:

- Lý do chưa có owner theo service.
- Đội tạm thời chịu trách nhiệm và tuyến nhận alert.
- Môi trường được phép áp dụng.
- Người phê duyệt ngoại lệ.
- Ngày hết hạn hoặc điều kiện đóng ngoại lệ.

Ví dụ:

```yaml
ownership_exception:
  reason: "Phát hiện workload mới trong giai đoạn onboarding"
  temporary_team: sre-platform
  environment: staging
  approved_by: observability-maintainers
  expires_at: "2026-12-31"
```

Đây là cấu trúc minh họa cho policy nội bộ. Validator phải kiểm tra schema, team tạm thời, môi trường, người phê duyệt và ngày hết hạn. Ngoại lệ staging không được tự động mở rộng sang production; ngoại lệ hết hạn phải làm CI fail cho lần thay đổi tiếp theo và tạo thông báo để xử lý.

### Rule chưa có owner trong quá trình phát hiện

Khi hệ thống phát hiện một rule production đang chạy mà thiếu owner, hãy coi đó là lỗi cấu hình cần khắc phục. Giữ alert và gửi tới fallback team, đồng thời tạo cảnh báo governance như `AlertRuleMissingOwner`. Không tắt rule chỉ để tránh cảnh báo sai tuyến, vì việc tắt có thể làm mất tín hiệu quan trọng. Sau đó xác định service và primary team, cập nhật registry, CODEOWNERS, labels và routing trong cùng một thay đổi được review.

## 7. Xây dựng kiểm tra tự động trong CI

### Các lớp kiểm tra

CI nên chạy theo thứ tự từ kiểm tra cấu trúc đơn giản tới kiểm thử cấu hình:

1. **Kiểm tra cú pháp:** YAML parse được, file có cấu trúc đúng và không có key trùng.
2. **Kiểm tra schema:** rule có trường bắt buộc, kiểu dữ liệu đúng và label/annotation theo chuẩn.
3. **Kiểm tra registry:** `service` và `team` tồn tại; team khớp owner chính hoặc có exception hợp lệ.
4. **Kiểm tra quyền review:** đường dẫn có CODEOWNERS hợp lệ; thay đổi được reviewer đúng đội phê duyệt.
5. **Kiểm tra routing:** mỗi team có receiver, route mặc định có fallback, không có nhánh production không thể đến người nhận.
6. **Kiểm tra rule:** Prometheus rules hợp lệ, expression có thể nạp và các test rule đạt.
7. **Kiểm tra hành vi:** grouping, inhibition, severity, labels và annotations cho các trường hợp đại diện.
8. **Kiểm tra triển khai:** đóng gói đúng file, kiểm tra cấu hình render cuối cùng và xác nhận khác biệt trước khi publish.

Ví dụ các lệnh kiểm tra cấu hình thường dùng (tùy phiên bản và định dạng dự án):

```bash
promtool check rules observability/alerts/services/payments-api/rules/*.yml
promtool test rules observability/alerts/services/payments-api/tests/availability.test.yml
amtool check-config observability/alerts/alertmanager.yml
```

Các lệnh trên kiểm tra rule hoặc cấu hình Alertmanager; chúng không tự xác nhận team tồn tại, CODEOWNERS đúng hay owner có trực. Phần ownership cần validator riêng đối chiếu rule với registry và chính sách review.

### Ví dụ logic validator

Pseudocode:

```python
for rule in all_alert_rules:
    service_id = rule.labels.get("service")
    team_id = rule.labels.get("team")

    require(service_id, "missing service label")
    require(team_id, "missing team label")
    require(service_id in service_registry, "unknown service")

    service = service_registry[service_id]
    if team_id != service.primary_team:
        require(valid_exception(rule, service), "team does not own service")

    require(team_has_on_call(team_id), "team has no active on-call route")
    require(valid_runbook(rule.annotations.get("runbook_url")), "missing runbook")
    require(codeowner_rule_exists(rule.file_path), "missing CODEOWNERS mapping")
```

Đây là pseudocode mô tả policy, không phải script có thể chạy trực tiếp. Validator thực tế cần xử lý file glob, YAML anchors nếu được dùng, generated rules, shared rules, ngoại lệ, đường dẫn CODEOWNERS và cách phân giải group theo hệ thống quản lý mã nguồn.

### Kiểm thử âm tính là bắt buộc

Một validator chỉ được chứng minh là có tác dụng khi các trường hợp sai thực sự bị chặn. Test matrix tối thiểu:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Rule có service và team hợp lệ | PASS |
| Thiếu `team` | FAIL với thông báo chỉ rõ file và rule |
| Service không tồn tại trong registry | FAIL |
| Team không tồn tại hoặc không có on-call | FAIL |
| Team không phải owner chính, không có exception | FAIL |
| Team khác owner nhưng exception còn hiệu lực và được duyệt | PASS theo phạm vi exception |
| Exception hết hạn | FAIL |
| Rule shared thiếu owner shared component | FAIL |
| CODEOWNERS trỏ tới group không tồn tại | FAIL |
| Route không có receiver/fallback | FAIL |
| Rule thiếu runbook bắt buộc | FAIL |

Thông báo lỗi nên nêu đường dẫn, tên alert, field thiếu và cách khắc phục. Tránh một thông báo chung chung như `validation failed`, vì nó làm tăng thời gian sửa và khiến đội phát triển tìm cách bỏ qua kiểm tra.

## 8. Quản lý rule dùng chung và thay đổi ownership

### Shared rule phải có owner riêng

Rule shared thường có phạm vi ảnh hưởng lớn hơn một dịch vụ. Đội SRE/platform có thể sở hữu logic và schema dùng chung; từng service owner chịu trách nhiệm cung cấp tham số và xử lý tác động của service mình. Tài liệu phải phân biệt ai sở hữu template và ai sở hữu instance được sinh ra.

Nếu một template sinh alert cho nhiều service, metadata của alert sau khi render vẫn phải chứa service/team cụ thể. Không route mọi alert của template về đội SRE chỉ vì template nằm trong thư mục SRE.

### Chuyển giao service

Khi service đổi đội sở hữu:

1. Cập nhật service registry với primary team và tuyến on-call mới.
2. Cập nhật CODEOWNERS để reviewer tương ứng được yêu cầu.
3. Xác minh routing label/receiver và fallback.
4. Kiểm tra runbook, dashboard, quyền truy cập và escalation.
5. Chạy CI ownership và route tests.
6. Thực hiện thay đổi trong một pull request có phê duyệt của owner cũ và owner mới hoặc người quản trị service catalog.
7. Sau rollout, phát một alert thử nghiệm có kiểm soát hoặc kiểm tra route test để xác nhận thông báo tới đúng đội.
8. Gỡ mapping cũ sau khi xác nhận chuyển giao thành công.

Không chỉ đổi label `team` trong file alert. Nếu CODEOWNERS, registry và route chưa được cập nhật đồng bộ, một thay đổi có thể được approve bởi đội cũ nhưng page lại gửi tới đội mới hoặc ngược lại.

### Ngừng dịch vụ và deprecate rule

Khi service ngừng hoạt động, đổi trạng thái trong registry sang `deprecated` hoặc `retired` theo quy ước. Trước khi xóa rule, xác minh không còn traffic, workload, dashboard hoặc alert consumer phụ thuộc. Rule cũ cần có người chịu trách nhiệm trong thời gian migration; không xóa owner cùng lúc với việc tắt service nếu vẫn còn dữ liệu lịch sử hoặc tài nguyên chưa được dọn.

## 9. Quy trình thay đổi và triển khai an toàn

Một pull request cho alert rule nên cho reviewer thấy:

- Service và team chịu trách nhiệm.
- Lý do nghiệp vụ hoặc SLO khiến rule cần được thêm/sửa/xóa.
- Expression, threshold, `for`, severity và các label thay đổi.
- Runbook, dashboard và receiver sẽ được dùng.
- Test mới hoặc kết quả test hiện có.
- Tác động tới grouping, inhibition và các route hiện hành.
- Kế hoạch rollout, theo dõi và rollback.

Quy trình tham khảo:

1. Tạo nhánh và thay đổi file trong thư mục service sở hữu.
2. Chạy formatter, schema check, ownership validator và rule tests ở local.
3. Mở pull request; hệ thống tự yêu cầu CODEOWNER review.
4. CI kiểm tra cú pháp, registry, route, test rule và exception.
5. Reviewer xác nhận rule có hành động rõ ràng, ngưỡng phù hợp SLO và runbook dùng được.
6. Merge theo branch protection; phát hành tới staging hoặc một tập dịch vụ nhỏ.
7. Kiểm tra rule được nạp, alert labels đúng, route đúng team và không tạo cảnh báo trùng.
8. Mở rộng rollout; theo dõi alert volume, firing/resolved và lỗi notification.
9. Nếu routing hoặc rule gây tác động ngoài dự kiến, rollback phiên bản cấu hình đã phát hành và giữ lại bằng chứng để sửa.

Không chỉnh trực tiếp cấu hình production để vượt qua CI. Nếu cần xử lý khẩn cấp, dùng quy trình break-glass đã được phê duyệt, ghi lại người thực hiện, lý do, phạm vi và thời hạn; sau đó đồng bộ thay đổi trở lại repository để không tạo drift.

## 10. Ví dụ một service hoàn chỉnh

Giả sử `payments-api` do team `payments` sở hữu. Cấu trúc:

```text
observability/alerts/services/payments-api/
  rules/
    availability.yml
    latency.yml
  routing.yml
  tests/
    availability.test.yml
  README.md
```

README của service nên có các mục:

```markdown
# payments-api alerts

Service: payments-api
Primary owner: payments
On-call route: payments-primary
Fallback: sre-platform
Dashboard: <link nội bộ>
Runbooks: <link nội bộ>

## Alert inventory
- PaymentsApiHighErrorRate — page — availability runbook
- PaymentsApiLatencySloBurn — page — latency runbook

## Change ownership
CODEOWNERS: @org/payments
Shared policy owner: @org/sre-platform
```

Khi thêm `PaymentsApiHighErrorRate`, PR phải cập nhật rule, test nếu có thay đổi hành vi, và metadata nếu owner hoặc route thay đổi. CI xác nhận `payments-api` tồn tại, `payments` là primary team, team có on-call, runbook hợp lệ, CODEOWNERS tồn tại và rule parse được. Nếu ai đó bỏ label `team`, CI phải fail trước khi merge.

Khi payments chuyển sang team `commerce-payments`, cần cập nhật registry, CODEOWNERS và routing mapping trong cùng quy trình chuyển giao. Alert đang firing sau rollout phải đến đúng on-call mới; fallback vẫn có tác dụng nếu mapping mới chưa được triển khai đầy đủ.

## 11. Lỗi thiết kế thường gặp

- **Một file tổng hợp cho mọi dịch vụ:** khó review, dễ xung đột và khó xác định owner. Tách theo service, giữ shared rules ở khu vực riêng.
- **Dùng CODEOWNERS làm routing:** CODEOWNERS chỉ kiểm soát review; alert cần label và receiver riêng.
- **Dùng người tạo file làm owner:** người tạo có thể rời đội hoặc không trực. Dùng service/team ID từ registry.
- **Chỉ kiểm tra field không rỗng:** `team: unknown` vẫn có giá trị nhưng không route được. Validator phải xác minh team và on-call tồn tại.
- **Cho phép owner tùy ý khác registry:** metadata bị lệch và alert đến nhầm đội. Chỉ cho phép khác owner qua exception có duyệt và hết hạn.
- **Thiếu fallback:** rule thiếu team có thể bị drop hoặc không route. Có receiver mặc định và alert governance cho mapping lỗi.
- **Shared rule không có owner:** thay đổi template có thể làm hỏng nhiều service. Gắn shared component owner và yêu cầu review tương ứng.
- **Ngoại lệ không hết hạn:** rule tạm thời trở thành cấu hình vĩnh viễn. Bắt buộc `expires_at` và test ngày hết hạn.
- **Chỉ test cấu hình dương tính:** rule đúng chạy được nhưng policy không chặn rule thiếu owner. Bổ sung negative tests.
- **Chuyển owner không đồng bộ:** registry, CODEOWNERS và routing trỏ tới các đội khác nhau. Chuyển giao bằng một thay đổi có kiểm tra toàn bộ mapping.
- **Lưu secret trong repository:** webhook token hoặc credential bị lộ khi review. Chỉ lưu tên receiver hoặc secret reference; secret thực nằm trong secret manager.

## 12. Checklist trước khi merge và phát hành

- [ ] Mỗi rule nằm trong thư mục service hoặc shared component đúng owner.
- [ ] Tên file, alert và service ID tuân theo quy ước ổn định.
- [ ] Labels có `service`, `team`, `severity` và `environment` theo policy.
- [ ] Annotations có summary, description và runbook phù hợp.
- [ ] Service/team tồn tại trong registry; primary owner và on-call route còn hiệu lực.
- [ ] CODEOWNERS yêu cầu đúng nhóm review và branch protection được bật.
- [ ] Rule shared có shared component owner.
- [ ] CI kiểm tra cú pháp, schema, registry, ownership, route và rule tests.
- [ ] Negative tests chứng minh rule thiếu owner hoặc team sai bị chặn.
- [ ] Exception có lý do, phạm vi, người duyệt và ngày hết hạn.
- [ ] Receiver mặc định/fallback có người theo dõi; alert không bị drop khi thiếu mapping.
- [ ] Không có secret trong labels, annotations hoặc repository.
- [ ] Rollout, kiểm tra sau phát hành và rollback đã được xác định.

Khi cấu trúc tệp phản ánh đúng ranh giới service và ownership được kiểm tra tự động, mỗi alert rule sẽ có nơi duy trì, người review và đội trực chịu trách nhiệm. CI trở thành cổng ngăn cấu hình mồ côi trước production; registry, CODEOWNERS và routing cùng giữ cho trách nhiệm kỹ thuật và vận hành nhất quán trong suốt vòng đời dịch vụ.
