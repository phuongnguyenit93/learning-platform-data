# Kiểm thử chính sách ngăn quy tắc thiếu chủ sở hữu

Trong chương **Cảnh báo bằng mã** của `DEVOPS_ALERTING_STRATEGY`, bài học này hướng dẫn kiểm thử một chính sách quan trọng: không cho phép alert rule được đưa vào production nếu không xác định được đội chịu trách nhiệm vận hành. Một rule có biểu thức PromQL đúng và ngưỡng hợp lý vẫn có thể gây rủi ro nếu khi firing không ai nhận thông báo, team label trỏ tới một nhóm không tồn tại, hoặc người nhận không có quyền xử lý dịch vụ liên quan.

Chính sách ownership cần được thực thi tự động trong CI và được kiểm tra lại khi cấu hình đang chạy. Bài kiểm thử phải chứng minh cả hai phía: rule hợp lệ được chấp nhận, còn rule thiếu owner, owner sai, owner đã ngừng hoạt động hoặc tuyến trực không còn hiệu lực đều bị phát hiện. Các ngoại lệ phải có người phê duyệt, phạm vi và ngày hết hạn để không trở thành lối đi vòng vĩnh viễn.

## Mục tiêu học tập

Sau bài học, người vận hành có thể:

- Định nghĩa một ownership contract rõ ràng cho alert rule và service.
- Phân biệt code owner, service owner và alert/on-call owner.
- Thiết kế validator đối chiếu rule với service catalog, team registry và routing.
- Viết positive test, negative test, edge case và integration test cho policy.
- Chặn rule production thiếu owner bằng CI fail-closed và branch protection.
- Quản lý rule shared, generated rule và ngoại lệ có thời hạn.
- Kiểm tra drift sau triển khai và phát hiện rule đang chạy bị mất owner.
- Kiểm thử fallback, break-glass và quy trình khắc phục mà không làm mất cảnh báo quan trọng.

## 1. Vì sao phải kiểm tra ownership

Alert là một yêu cầu hành động. Khi cảnh báo firing, một đội phải biết mình cần điều tra, giảm thiểu hoặc chuyển tiếp sự cố. Nếu không có owner, một số tình huống thường xảy ra:

- Alert được gửi tới receiver mặc định không có người theo dõi.
- Alert bị bỏ qua vì thiếu label `team` hoặc không khớp route nào.
- Alert đến nhầm đội, đội nhận không có quyền truy cập dashboard hoặc không biết runbook.
- Người trực cho rằng một đội khác đang xử lý, dẫn tới chậm phản hồi.
- Một rule shared thay đổi làm nhiều service bị ảnh hưởng nhưng không có đội sở hữu thành phần dùng chung.
- Sau khi service đổi đội, metadata cũ vẫn tồn tại và tiếp tục route sai.

Vì vậy, kiểm tra owner là một phần của chất lượng rule và an toàn triển khai, tương tự kiểm tra cú pháp, expression, severity và runbook. Một alert chỉ đủ điều kiện phát hành khi danh tính dịch vụ, đội chịu trách nhiệm và tuyến nhận cảnh báo đều có thể xác minh.

## 2. Định nghĩa ownership contract

### Phân biệt ba loại owner

| Loại owner | Trách nhiệm | Nơi xác minh |
|---|---|---|
| Code owner | Review và phê duyệt thay đổi trong repository | `CODEOWNERS`, branch protection hoặc reviewer policy |
| Service owner | Chịu trách nhiệm về sức khỏe, hành vi và SLO của service | Service catalog/registry |
| Alert owner / on-call owner | Nhận và xử lý alert khi rule firing | Team registry, on-call schedule và routing config |

Ba loại owner có thể cùng một đội, nhưng không được mặc định là một. Đội SRE có thể review mọi thay đổi trong thư mục hạ tầng giám sát, trong khi alert của `payments-api` vẫn phải tới đội payments. CODEOWNERS không tự động cấu hình Alertmanager route.

### Trường bắt buộc của một rule

Một contract cơ bản cho rule production có thể yêu cầu:

| Trường | Điều kiện hợp lệ | Lý do |
|---|---|---|
| `alert` | Có tên duy nhất, theo quy ước | Nhận diện rule và tránh ghi đè |
| `service` | Service ID tồn tại và đang active | Biết dịch vụ nào chịu tác động |
| `team` | Team ID tồn tại và là owner được phép | Biết đội chịu trách nhiệm |
| `severity` | Thuộc tập giá trị chuẩn | Xác định mức xử lý |
| `environment` | Có giá trị hợp lệ; production được kiểm soát riêng | Xác định phạm vi triển khai |
| `runbook_url` | Có với alert cần người trực hành động | Cung cấp hướng dẫn điều tra |
| `dashboard_url` | Có khi policy yêu cầu | Cho phép kiểm tra tín hiệu liên quan |

Không coi một chuỗi bất kỳ là owner hợp lệ. `team: unknown`, `team: TBD` hoặc `team: platform` khi team đó không có trong registry đều phải bị từ chối. Validator cần kiểm tra cả sự tồn tại lẫn trạng thái hoạt động và khả năng nhận cảnh báo.

### Một owner chính và các đội phối hợp

Mỗi rule cần một primary owner có trách nhiệm cuối cùng. Có thể khai báo thêm `notify_teams` hoặc các đội phối hợp, nhưng danh sách phối hợp không thay thế primary owner. Khi nhiều đội cùng chịu trách nhiệm, alert phải chỉ rõ đội nào nhận page đầu tiên và đội nào chỉ được thông báo.

## 3. Nguồn dữ liệu chuẩn để xác minh owner

Validator cần đối chiếu với một registry được quản lý. Ví dụ:

```yaml
services:
  payments-api:
    status: active
    primary_team: payments
    code_owner_group: org/payments
    on_call_route: payments-primary
    fallback_team: sre-platform
    runbook_base: https://runbooks.example.invalid/payments

teams:
  payments:
    status: active
    on_call_schedule: payments-primary
    notification_receiver: payments-on-call
  sre-platform:
    status: active
    on_call_schedule: sre-platform-primary
    notification_receiver: sre-platform-on-call
```

Các URL và tên group ở đây chỉ là ví dụ. Trong hệ thống thật, registry nên tham chiếu service catalog và nguồn quản lý lịch trực, không lưu webhook token hoặc credential.

Các kiểm tra cần thực hiện:

1. `service` có tồn tại trong registry hay không.
2. Service có trạng thái `active` hay đã `deprecated`/`retired`.
3. `team` có tồn tại, đang hoạt động và được phép sở hữu service không.
4. Team có on-call schedule hoặc receiver hợp lệ không.
5. Team trong rule có khớp `primary_team` hay có exception hợp lệ không.
6. Receiver có được khai báo trong routing config và có fallback không.
7. Code owner group có tồn tại trong hệ thống quản lý mã nguồn không.

Không sao chép cùng một danh sách team vào từng rule. Việc sao chép tạo ra nhiều nguồn dữ liệu có thể lệch nhau. Rule nên chứa định danh service/team; validator tra cứu trạng thái và quan hệ ownership từ registry.

## 4. Phân loại rule trước khi kiểm tra

Không phải mọi rule đều thuộc một service cụ thể. Policy nên xác định loại rule để áp dụng đúng contract.

| Loại rule | Owner cần có | Quy tắc |
|---|---|---|
| Service rule | Primary team của service | Bắt buộc `service` và `team` hợp lệ |
| Shared platform rule | Owner của thành phần dùng chung | Bắt buộc `component` hoặc `service` shared và `team` platform |
| Synthetic/global rule | Đội sở hữu chương trình synthetic hoặc observability | Có owner và route riêng, không để trống vì phạm vi rộng |
| Generated rule | Owner của nguồn sinh rule và owner runtime tương ứng | Kiểm tra metadata sau khi render |
| Temporary migration rule | Team tạm thời được phê duyệt | Có exception, môi trường và hạn hết hiệu lực |
| Development/test rule | Owner của môi trường hoặc nhóm thử nghiệm | Có thể dùng route sandbox; không tự động cho phép production |

Rule shared không được miễn ownership chỉ vì nó áp dụng cho nhiều dịch vụ. Rule sinh tự động cũng không được bỏ qua kiểm tra: validator phải kiểm tra cả đầu vào template và artifact sau render để chắc chắn metadata owner không bị mất.

## 5. Xây dựng policy validator

### Quy trình kiểm tra

Một validator có thể chạy theo thứ tự:

1. Đọc toàn bộ rule trong phạm vi thay đổi và xác định loại rule.
2. Parse YAML, từ chối file lỗi cú pháp hoặc key trùng.
3. Kiểm tra schema và các trường bắt buộc.
4. Tra cứu service, team và component trong registry.
5. So sánh team của rule với owner chính thức; xác minh exception nếu khác.
6. Kiểm tra team còn active và có on-call route/receiver.
7. Kiểm tra CODEOWNERS bao phủ đúng đường dẫn và group còn tồn tại.
8. Kiểm tra runbook, dashboard và routing fallback theo severity.
9. Xuất lỗi có đường dẫn file, tên alert, field sai và hướng khắc phục.
10. Trả exit code khác 0 nếu có vi phạm production policy.

### Pseudocode minh họa

```python
def validate_rule(rule, registry, routing, codeowners, environment):
    errors = []

    if not rule.name:
        errors.append("missing alert name")

    service_id = rule.labels.get("service")
    team_id = rule.labels.get("team")

    if not service_id:
        errors.append("missing service label")
    elif service_id not in registry.services:
        errors.append(f"unknown service: {service_id}")

    if not team_id:
        errors.append("missing team label")
    elif team_id not in registry.teams:
        errors.append(f"unknown team: {team_id}")

    if service_id in registry.services and team_id in registry.teams:
        service = registry.services[service_id]
        team = registry.teams[team_id]

        if service.status != "active":
            errors.append("service is not active")
        if team.status != "active":
            errors.append("team is not active")
        if team_id != service.primary_team:
            if not valid_exception(rule, environment, registry):
                errors.append("team does not own this service")
        if not team.on_call_schedule:
            errors.append("team has no on-call schedule")
        if not routing.has_receiver(team.notification_receiver):
            errors.append("team receiver is not configured")

    if not codeowners.covers(rule.file_path):
        errors.append("rule path has no CODEOWNERS coverage")

    if rule.requires_runbook and not valid_url(rule.annotations.get("runbook_url")):
        errors.append("missing or invalid runbook_url")

    if environment == "production" and not routing.has_fallback():
        errors.append("production routing has no fallback receiver")

    return errors
```

Đây là pseudocode giải thích logic, không phải chương trình chạy trực tiếp. Validator thực tế cần xử lý YAML anchors, file include, generated rules, đường dẫn tương đối, kế thừa label và định dạng registry. Quan trọng là mọi nhánh lỗi phải trả kết quả fail rõ ràng, không biến lỗi tra cứu registry thành trạng thái pass.

### Kiểm tra inheritance và default

Một số hệ thống gắn `team` ở cấp group hoặc template rồi để rule kế thừa. Điều này có thể hợp lệ nếu hệ thống render cuối cùng giữ được label và validator hiểu chính xác quy tắc kế thừa. Cần kiểm tra cấu hình sau khi merge/default expansion, không chỉ đọc từng file nguồn riêng lẻ.

Nếu `team` được kế thừa từ thư mục hoặc catalog, validator phải xác minh giá trị hiệu lực. Không chấp nhận một rule chỉ vì file cha có owner nếu loader không thực sự áp dụng metadata đó khi triển khai.

## 6. Kiểm thử âm tính và ma trận policy

### Positive và negative tests

Test policy cần có fixture tốt và fixture sai. Ví dụ ma trận tối thiểu:

| Fixture | Điều kiện | Kết quả mong đợi |
|---|---|---|
| Rule hợp lệ | Service active, team là primary owner, có on-call và route | PASS |
| Thiếu `team` | Không có label owner | FAIL |
| Team rỗng | Label tồn tại nhưng giá trị rỗng | FAIL |
| Team giả | `team: unknown-team` | FAIL |
| Service giả | Service ID không có trong registry | FAIL |
| Team sai service | Team khác primary owner, không có exception | FAIL |
| Team inactive | Team đã retired hoặc disabled | FAIL |
| Không có lịch trực | Team tồn tại nhưng không có on-call schedule | FAIL |
| Không có receiver | Lịch trực có nhưng receiver không được cấu hình | FAIL |
| Không có CODEOWNERS | File không được owner nhóm review bao phủ | FAIL |
| Không có runbook | Rule page thiếu runbook | FAIL |
| Exception hợp lệ | Team tạm thời được duyệt, đúng môi trường và còn hạn | PASS |
| Exception hết hạn | `expires_at` đã qua | FAIL |
| Rule shared không owner | Không có component/team owner | FAIL |
| Rule generated mất label | Template có team nhưng output không có | FAIL |
| Registry không truy cập được | Không thể xác minh owner | FAIL closed với production |

Test phải kiểm tra cả exit code và nội dung lỗi. Một validator trả exit code 1 nhưng chỉ in `invalid config` vẫn khó vận hành; người sửa cần biết file, alert, field và registry entry liên quan.

### Kiểm thử boundary và edge cases

Ngoài các trường hợp cơ bản, hãy kiểm tra:

- Team đổi tên nhưng alias cũ vẫn còn trong một thời gian chuyển tiếp.
- Service đổi owner trong cùng pull request với rule.
- Service ở trạng thái `deprecated` nhưng vẫn có alert cần duy trì trong migration.
- Một alert group chứa nhiều rule thuộc các service khác nhau.
- Rule có nhiều file include hoặc label được sinh bởi template.
- Exception hết hạn đúng ngày triển khai và timezone khác nhau.
- Team có lịch trực nhưng lịch chưa có người nhận ca hiện tại.
- Receiver bị xóa hoặc route bị thay đổi nhưng registry chưa cập nhật.
- CODEOWNERS có pattern rộng bị rule cụ thể phía sau ghi đè.
- Registry trả dữ liệu stale hoặc API tra cứu tạm thời lỗi.

Với ngày hết hạn, dùng ngày ISO-8601 và quy ước UTC hoặc ngày lịch rõ ràng. Không để CI phụ thuộc timezone của máy chạy. Nếu registry không truy cập được, CI production nên fail với lỗi `ownership verification unavailable` thay vì giả định mọi team hợp lệ.

## 7. Kiểm tra CODEOWNERS và branch protection

Kiểm tra owner metadata trong alert không thay thế kiểm tra quyền review. CI hoặc một bước kiểm tra repository cần xác nhận:

1. File alert nằm trong pattern CODEOWNERS dự kiến.
2. Group được tham chiếu tồn tại và có quyền review repository.
3. Branch protection yêu cầu approval của CODEOWNER đối với đường dẫn nhạy cảm.
4. Người tạo PR không thể tự phê duyệt thay cho owner nếu policy không cho phép.
5. Thay đổi service registry, team mapping hoặc shared schema được review bởi nhóm quản trị tương ứng.

Ví dụ `CODEOWNERS`:

```text
/observability/alerts/services/payments-api/ @org/payments
/observability/alerts/services/orders-api/ @org/commerce
/observability/alerts/shared/ @org/sre-platform
/observability/alerts/catalog/ @org/service-owners @org/sre-platform
```

Tên group chỉ là ví dụ. CODEOWNERS là cơ chế review theo đường dẫn; nó không chứng minh team có on-call hoặc receiver hoạt động. Cần kiểm tra branch protection trên nền tảng quản lý mã nguồn và test routing ở lớp riêng.

## 8. Kiểm thử routing và fallback

Một rule có owner hợp lệ nhưng route sai vẫn có thể tạo alert mồ côi. Cần test từ label tới receiver:

- `team=payments` phải đi tới `payments-on-call`.
- `team=commerce` phải đi tới `commerce-on-call`.
- Thiếu hoặc không biết `team` phải đi tới receiver fallback và tạo governance alert.
- Receiver bị disable phải làm CI fail hoặc kích hoạt fallback đã định nghĩa.
- Alert có severity `page` phải đi tới tuyến paging; `ticket` không được nâng thành page ngoài policy.
- Route con và route cha phải có hành vi match/continue đúng với phiên bản Alertmanager đang dùng.

Ví dụ bảng kiểm thử:

| Labels đầu vào | Receiver mong đợi | Kết quả |
|---|---|---|
| `team=payments`, `severity=page` | `payments-on-call` | PASS |
| `team=commerce`, `severity=ticket` | `commerce-ticket-queue` | PASS |
| Không có `team` | `sre-platform-fallback` + governance alert | PASS |
| `team=unknown` | Fallback + validation failure | PASS |
| `team=payments`, receiver không tồn tại | CI FAIL | PASS |

Fallback là cơ chế an toàn khi dữ liệu sai, không phải lý do để chấp nhận rule thiếu owner. Một rule không hợp lệ vẫn phải bị chặn trước production; fallback giúp bảo vệ các alert đang chạy hoặc lỗi runtime ngoài dự kiến.

## 9. Tích hợp vào CI/CD

### Pipeline gợi ý

```mermaid
flowchart TD
    A[Pull request thay đổi alert] --> B[Parse YAML và kiểm tra schema]
    B --> C[Load registry và phân loại rule]
    C --> D[Validate service/team ownership]
    D --> E[Validate CODEOWNERS và branch policy]
    E --> F[Validate routing và fallback]
    F --> G[Prometheus rule tests]
    G --> H[Negative policy tests]
    H --> I[Render cấu hình cuối]
    I --> J[Review và merge]
    J --> K[Deploy staging/canary]
    K --> L[Verify alert route và runtime ownership]
    L --> M[Production rollout]
```

Nếu một bước kiểm tra thất bại, pipeline production phải dừng. Các job độc lập như parse, schema và unit test có thể chạy song song, nhưng deploy phải phụ thuộc vào kết quả của toàn bộ gate bắt buộc.

### Ví dụ GitHub Actions tối giản

```yaml
name: validate-alerts
on:
  pull_request:
    paths:
      - "observability/alerts/**"

jobs:
  ownership-policy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Validate ownership
        run: python observability/alerts/scripts/validate_ownership.py
      - name: Validate Prometheus rules
        run: promtool check rules observability/alerts/**/*.yml
      - name: Test ownership policy
        run: python -m pytest observability/alerts/tests/test_ownership_policy.py
```

Đây là cấu hình minh họa. Cần pin action/tool version theo policy repository, cài `promtool` đúng phiên bản, và bảo đảm glob được shell/runner xử lý như mong đợi. Không coi ví dụ pipeline này là bằng chứng CODEOWNER đã approve; branch protection phải bật riêng.

### Khi nào cho phép warning thay vì fail

Có thể dùng warning cho rule development hoặc sandbox không gửi page production. Với production, thiếu owner, team không tồn tại, không có receiver hoặc không xác minh được registry phải fail closed. Nếu tổ chức cần giai đoạn chuyển đổi, đặt deadline và scope migration cụ thể; không duy trì warning vô thời hạn.

## 10. Ngoại lệ và quy trình break-glass

### Exception có kiểm soát

Một số rule tạm thời có thể chưa có service owner, ví dụ discovery alert trong giai đoạn onboarding. Exception cần chứa tối thiểu:

- `reason`: lý do cụ thể.
- `temporary_team`: đội chịu trách nhiệm trong thời gian chờ.
- `environment`: phạm vi được phép.
- `approved_by`: nhóm hoặc vai trò phê duyệt.
- `expires_at`: thời điểm hết hiệu lực.
- `ticket` hoặc tham chiếu công việc để hoàn tất ownership chính thức.

Validator phải kiểm tra tất cả trường, xác minh người duyệt hợp lệ và từ chối exception đã hết hạn. Không cho phép wildcard như `team: any` hoặc exception áp dụng cho mọi service production.

### Break-glass khi sự cố khẩn cấp

Nếu cần thêm rule khẩn cấp trước khi hoàn tất quy trình thông thường, dùng quy trình break-glass được phê duyệt. Ghi lại người thực hiện, lý do, phạm vi, owner tạm thời, thời hạn và reviewer hậu kiểm. Alert phải có receiver tạm thời hoạt động ngay từ đầu. Sau sự cố, chuyển thay đổi vào repository, chạy validator đầy đủ và đóng exception.

Break-glass không phải cách tắt validator hoặc bỏ branch protection. Nếu có bypass, nó phải là quyền hạn riêng, có audit log, giới hạn thời gian và được rà soát sau sử dụng.

## 11. Kiểm tra sau triển khai và phát hiện drift

CI kiểm tra pull request nhưng chưa đủ để bảo đảm runtime luôn đúng. Một thay đổi ngoài repository, receiver bị xóa hoặc team ngừng hoạt động có thể khiến rule đang chạy mất owner sau nhiều tuần.

Nên chạy một audit định kỳ để:

1. Lấy tập alert rule thực tế đang được nạp từ Prometheus/Alertmanager hoặc hệ thống tương ứng.
2. So sánh `service` và `team` hiệu lực với registry hiện hành.
3. Kiểm tra team active, lịch trực và receiver còn tồn tại.
4. Phát hiện rule thiếu label, route không match hoặc receiver không hoạt động.
5. Tạo báo cáo drift và governance alert có owner fallback.
6. Theo dõi thời gian khắc phục và cảnh báo nếu vi phạm production kéo dài.

Metric governance có thể gồm:

```text
alert_rules_total{environment,ownership_state}
alert_rules_missing_owner_total{environment}
alert_rules_unknown_team_total{environment}
alert_routes_without_receiver_total{environment}
alert_ownership_exceptions_expiring_total{environment}
alert_ownership_drift_last_success_timestamp_seconds
```

Không đưa rule ID hoặc tên file không giới hạn vào label nếu làm tăng cardinality quá mức. Có thể giữ chi tiết từng rule trong report/log và dùng metric tổng hợp theo environment, ownership state hoặc team.

Nếu phát hiện rule production đang chạy thiếu owner, không tắt rule hàng loạt. Giữ tín hiệu, route qua fallback, tạo governance incident và gán đội khắc phục. Sau khi xác định service/team chính thức, cập nhật registry, labels, CODEOWNERS và route theo một thay đổi có review.

## 12. Ví dụ kiểm thử hoàn chỉnh

Giả sử rule sau được thêm vào `payments-api`:

```yaml
groups:
  - name: payments-api.rules
    rules:
      - alert: PaymentsApiHighErrorRate
        expr: sum(rate(http_requests_total{service="payments-api",status=~"5.."}[5m])) > 1
        for: 10m
        labels:
          service: payments-api
          team: payments
          severity: page
          environment: production
        annotations:
          summary: "Tỷ lệ lỗi payments-api tăng"
          runbook_url: "https://runbooks.example.invalid/payments/errors"
```

CI chạy các bước:

1. Parse YAML và xác nhận alert có tên, expression và duration hợp lệ.
2. Tra cứu `payments-api`, xác nhận service active và primary team là `payments`.
3. Tra cứu `payments`, xác nhận team active và có lịch trực.
4. Kiểm tra receiver `payments-on-call` tồn tại trong routing config.
5. Xác nhận file thuộc CODEOWNERS của `org/payments` và PR có approval cần thiết.
6. Xác nhận runbook URL hợp lệ theo quy tắc nội bộ.
7. Chạy `promtool check rules` và rule tests.
8. Chạy negative fixtures để bảo đảm bỏ `team`, đổi thành `unknown` hoặc đổi thành `commerce` không có exception đều làm job fail.
9. Render cấu hình cuối và xác nhận label `team=payments` vẫn có mặt sau mọi bước include/template.
10. Deploy staging, phát test alert có kiểm soát và xác nhận receiver thực tế là `payments-on-call`.

Nếu người sửa bỏ `team`, validator phải báo ví dụ: `alerts-as-code/services/payments-api/rules/availability.yml: PaymentsApiHighErrorRate: missing required label 'team'`. PR không được merge vào nhánh production cho tới khi owner được xác định hoặc exception hợp lệ được duyệt.

## 13. Lỗi thiết kế thường gặp

- **Chỉ kiểm tra label không rỗng:** `team: unknown` vẫn qua được. Tra cứu team trong registry và kiểm tra trạng thái.
- **Lấy CODEOWNERS làm alert owner:** reviewer có thể khác đội trực. Kiểm tra cả code ownership và runtime routing.
- **Tự gán owner từ tác giả commit:** người tạo file không nhất thiết chịu trách nhiệm vận hành. Dùng service catalog.
- **Cho phép registry lỗi mà vẫn pass:** mất khả năng xác minh nhưng pipeline vẫn phát hành. Production cần fail closed khi không thể xác minh.
- **Bỏ qua rule shared/generated:** rule được sinh ra có thể mất metadata. Kiểm tra cả nguồn và artifact render.
- **Exception không có ngày hết hạn:** ngoại lệ tạm thời tồn tại mãi. Bắt buộc expiry và test ngày hết hạn.
- **Chỉ test positive case:** validator chưa được chứng minh có thể chặn rule mồ côi. Viết negative fixtures cho mọi điều kiện fail.
- **Fallback thay thế owner:** mọi alert vào một inbox chung nhưng không ai chịu trách nhiệm cuối cùng. Fallback chỉ là lưới an toàn.
- **Không audit runtime:** cấu hình có thể drift sau merge. So sánh rule đang chạy với registry định kỳ.
- **Tắt alert khi thiếu owner:** làm mất tín hiệu sức khỏe. Giữ alert, route fallback và sửa ownership.

## 14. Checklist trước khi bật policy

- [ ] Ownership contract phân biệt code owner, service owner và alert/on-call owner.
- [ ] Service catalog/registry có service ID, primary team và trạng thái.
- [ ] Team registry xác minh team active, on-call schedule và receiver.
- [ ] Rule production có `service`, `team`, `severity` và environment hợp lệ.
- [ ] Rule shared, synthetic và generated có loại ownership riêng được định nghĩa.
- [ ] Validator kiểm tra owner thực tế sau khi áp dụng include/default/template.
- [ ] CODEOWNERS bao phủ file và branch protection yêu cầu approval phù hợp.
- [ ] Routing test xác nhận receiver chính, fallback và hành vi khi thiếu team.
- [ ] Negative tests chứng minh thiếu owner, owner sai, team inactive và route thiếu đều bị chặn.
- [ ] Exception có lý do, phạm vi, người duyệt, ticket và ngày hết hạn.
- [ ] CI production fail closed khi registry không thể xác minh.
- [ ] Staging test xác nhận alert tới đúng đội trực.
- [ ] Runtime audit phát hiện drift và có governance alert.
- [ ] Có quy trình break-glass, hậu kiểm và rollback được ghi nhận.

Một policy ownership chỉ đáng tin khi có thể chứng minh bằng test rằng rule hợp lệ được chấp nhận và rule mồ côi bị chặn. Kết hợp registry, CODEOWNERS, routing validation, negative tests và runtime audit giúp mỗi cảnh báo có đội chịu trách nhiệm xuyên suốt từ lúc viết rule đến khi xử lý sự cố.
