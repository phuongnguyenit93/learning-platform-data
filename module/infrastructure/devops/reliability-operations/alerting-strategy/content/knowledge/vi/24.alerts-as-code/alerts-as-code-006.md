# Kiểm tra cú pháp và hợp đồng nhãn trong CI

Một rule cảnh báo có thể hợp lệ về YAML nhưng vẫn không hoạt động đúng trong vận hành. Ví dụ, Prometheus chấp nhận rule nhưng label team bị thiếu khiến Alertmanager không tìm được route; giá trị severity viết sai làm alert rơi vào receiver mặc định; hoặc label service thay đổi theo từng pod khiến một sự cố tạo ra hàng trăm fingerprint. Những lỗi này thường chỉ lộ ra khi alert thật firing.

Trong **DEVOPS_ALERTING_STRATEGY**, kiểm tra cấu hình cảnh báo trong CI cần xác minh cả cú pháp lẫn hợp đồng mà các thành phần downstream dựa vào. CI phải kiểm tra rule files, Alertmanager config, template, labels bắt buộc, tập giá trị được phép, quan hệ giữa labels và route, cũng như hành vi firing/resolved bằng test fixtures. Mục tiêu là phát hiện lỗi trước khi merge và bảo đảm một alert có thể được định danh, định tuyến, hiển thị và xử lý đúng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt YAML syntax, Prometheus rule validity, Alertmanager config validity và label contract.
2. Chọn phiên bản công cụ kiểm tra khớp với phiên bản runtime.
3. Xác định labels bắt buộc và tập giá trị được phép cho từng loại alert.
4. Kiểm tra labels phục vụ routing, ownership, severity và grouping.
5. Phát hiện label cardinality cao, label động và các giá trị không chuẩn.
6. Dùng promtool, amtool và policy-as-code trong pipeline CI.
7. Viết rule unit tests cho firing, resolved, threshold và label output.
8. Thiết kế CI fail-fast, báo lỗi có ngữ cảnh và không để secret lọt vào log.
9. Ngăn cấu hình hợp lệ về cú pháp nhưng sai hợp đồng được triển khai.

## 1. Bốn lớp kiểm tra cần có

Một pipeline kiểm tra alerts-as-code nên tách ít nhất bốn lớp:

| Lớp | Câu hỏi | Công cụ hoặc cách kiểm tra |
|---|---|---|
| YAML syntax | File có parse được và đúng cấu trúc YAML không? | YAML parser, yamllint hoặc công cụ tương đương |
| Product syntax/semantics | Prometheus rule và Alertmanager config có hợp lệ theo phiên bản không? | promtool, amtool |
| Label contract | Alert có đủ labels, đúng kiểu giá trị và đúng quy ước routing không? | Policy-as-code, schema validation, custom linter |
| Behavior | Rule có firing/resolved đúng với input và output mong đợi không? | promtool test rules, integration tests |

Chỉ chạy YAML parser là chưa đủ. Một file YAML parse thành công vẫn có thể chứa field không được Alertmanager hỗ trợ, PromQL sai, route không match, label không hợp lệ hoặc notification đi sai đội.

Cũng không nên xem việc promtool hoặc amtool trả exit code 0 là bằng chứng đầy đủ cho routing contract. Các công cụ này kiểm tra cấu trúc và ngữ nghĩa theo sản phẩm; chúng không biết quy ước nội bộ như team nào sở hữu service, severity nào được phép page hoặc nhãn nào bắt buộc phải có.

## 2. Xác định nguồn sự thật của label contract

Label contract phải được định nghĩa và review như một giao diện giữa rule author, Prometheus, Alertmanager, notification receiver, dashboard và quy trình incident.

Một contract điển hình có thể gồm:

| Label | Bắt buộc | Tập giá trị / quy tắc | Mục đích |
|---|---|---|---|
| alertname | Có, do rule khai báo | Tên ổn định, mô tả triệu chứng | Định danh loại alert |
| service | Có với alert cấp service | Service slug từ catalog đã duyệt | Ownership và routing |
| team | Có với alert cần xử lý | Team slug trong danh sách cho phép | Chọn đội chịu trách nhiệm |
| severity | Có | page, ticket, warning hoặc enum nội bộ | Ưu tiên và receiver |
| environment | Có | production, staging, development | Tách môi trường |
| region | Theo service topology | Region slug hợp lệ | Khoanh vùng tác động |
| cluster | Khi alert phụ thuộc cluster | Cluster ID ổn định | Grouping và triage |
| component | Khi cần phân biệt tầng | api, worker, database theo enum | Hành động cụ thể |
| runbook_url | Thường là annotation | URL tài liệu hợp lệ, không phải secret | Hướng dẫn xử lý |

Danh sách trên chỉ là ví dụ. Mỗi tổ chức cần quyết định contract phù hợp với routing tree và service catalog thực tế. Không yêu cầu mọi alert phải có region nếu service không chạy đa vùng; thay vào đó, quy định rõ trường hợp nào bắt buộc và trường hợp nào được bỏ qua.

Nguồn sự thật nên được version control và dùng bởi cả CI lẫn công cụ tạo cấu hình. Nếu contract được chép tay vào nhiều workflow, các phiên bản sẽ lệch nhau. Hãy quản lý schema hoặc policy ở một nơi có owner, review và lịch sử thay đổi.

## 3. Phân biệt labels với annotations

Labels ảnh hưởng đến identity của alert, fingerprint, grouping, inhibition và routing. Thay đổi một label có thể khiến Alertmanager xem alert như một instance khác.

Annotations cung cấp thông tin hiển thị như summary, description, giá trị quan sát và liên kết runbook. Chúng không nên dùng làm khóa định tuyến.

Ví dụ:

~~~yaml
groups:
  - name: api-slo
    rules:
      - alert: ApiHighErrorRatio
        expr: |
          service:error_ratio:rate5m > 0.02
        for: 5m
        labels:
          service: checkout
          team: commerce-platform
          severity: page
          environment: production
        annotations:
          summary: "Tỷ lệ lỗi API checkout tăng cao"
          description: "Error ratio hiện tại là {{ $value }}."
          runbook_url: "https://runbooks.example.invalid/checkout/errors"
~~~

Labels ở ví dụ là giá trị ổn định, có cardinality thấp và phục vụ định tuyến. Giá trị đo được đặt trong annotation. Không tạo label như current_value, request_id, user_id, timestamp hoặc chuỗi chứa mỗi lần deploy khác nhau. Những giá trị này làm tăng số fingerprint, gây flapping về identity hoặc tạo alert storm.

Một contract tốt kiểm tra cả sự hiện diện lẫn tính ổn định của labels. Có đủ labels nhưng dùng giá trị động vẫn là lỗi hợp đồng.

## 4. Hợp đồng nhãn cần phản ánh Alertmanager routing

Giả sử routing tree có các nhánh dựa trên severity và team. CI cần bảo đảm alert có giá trị khớp với route mà hệ thống kỳ vọng.

Ví dụ route:

~~~yaml
route:
  receiver: default-notifications
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: oncall-pager
    - matchers:
        - severity="ticket"
      receiver: service-ticket-queue
    - matchers:
        - team="commerce-platform"
      receiver: commerce-chat
~~~

Nếu một alert có severity bằng critical nhưng route chỉ match page, nó có thể rơi xuống receiver mặc định. YAML vẫn hợp lệ, nhưng hành vi routing sai. CI cần kiểm tra enum severity và mapping giữa enum với receiver.

Nếu route con cần cả team và severity, contract phải kiểm tra cả cặp. Ví dụ, page cho service production cần team hợp lệ; alert staging không được route tới pager production nếu policy không cho phép.

Không nhất thiết mỗi route phải có một test riêng bằng cách parse YAML. Có thể tạo test matrix từ các label fixtures và kiểm tra kết quả receiver mong đợi bằng công cụ hoặc integration harness. Điều quan trọng là kiểm tra route semantics, bao gồm route order, continue, fallback và receiver mặc định.

## 5. Những lỗi label phổ biến cần chặn

| Lỗi | Ví dụ | Hậu quả |
|---|---|---|
| Thiếu owner | Không có team | Alert không có người chịu trách nhiệm rõ |
| Sai enum | severity=critical trong khi contract chỉ cho page/ticket/warning | Alert rơi vào route không mong muốn |
| Sai service slug | checkout-api thay vì checkout | Catalog lookup hoặc ownership mapping thất bại |
| Sai environment | prod thay vì production | Policy tách môi trường không match |
| Thiếu region có điều kiện | Alert regional không có region | Grouping và triage mất phạm vi |
| Label động | pod UID, request ID, timestamp | Fingerprint/cardinality tăng mạnh |
| Viết hoa không nhất quán | CommercePlatform thay vì commerce-platform | Matcher có thể không match |
| Dùng annotation thay label | team chỉ nằm trong description | Alertmanager không route theo team |
| Dùng label làm dữ liệu | latency_ms=823 | Tạo fingerprint mới khi giá trị thay đổi |
| Label mâu thuẫn | service=checkout, team=identity | Page đến sai đội |

CI nên báo chính xác file, rule name, label bị thiếu/sai, giá trị nhận được và contract kỳ vọng. Không chỉ trả về “validation failed” mà không chỉ ra cách sửa.

## 6. Chọn bộ công cụ kiểm tra

Một bộ công cụ thường dùng:

- promtool check rules: kiểm tra rule files theo Prometheus parser và validator.
- promtool test rules: chạy rule unit tests từ test fixture.
- amtool check-config: kiểm tra Alertmanager configuration.
- YAML linter/parser: phát hiện YAML sai cấu trúc, indentation và duplicate keys nếu công cụ hỗ trợ.
- Policy-as-code: kiểm tra labels bắt buộc, enum, naming, routing metadata và annotation contract.
- Integration test: kiểm tra route thực tế, receiver mapping và payload cuối cùng.

Pin phiên bản công cụ trong CI theo phiên bản Prometheus/Alertmanager đang chạy hoặc theo ma trận tương thích đã được phê duyệt. Nếu CI dùng promtool mới hơn runtime, rule có thể pass trong pipeline nhưng không được phiên bản production hỗ trợ. Ngược lại, công cụ cũ có thể từ chối cấu hình mới dù runtime mục tiêu đã hỗ trợ.

Ghi phiên bản tool trong log CI. Nâng cấp tool cần đi cùng thay đổi runtime hoặc compatibility review.

## 7. Kiểm tra Prometheus rule files bằng promtool

Một job CI cơ bản:

~~~bash
promtool check rules rules/*.yml
~~~

Lệnh này kiểm tra các rule files được chỉ định. Trong repository thực tế, tránh dùng glob quá rộng nếu thư mục chứa file không phải rule; hãy chỉ định đúng đường dẫn và include file theo manifest của module.

Nếu có nhiều file hoặc rule group, kiểm tra tất cả file được build vào cùng một cấu hình runtime. Một file riêng lẻ có thể hợp lệ nhưng tổng thể có thể chứa tên recording rule trùng, label conflict hoặc rule group không được nạp như dự kiến.

CI nên thất bại ngay khi promtool trả exit code khác 0. Không dùng cơ chế bỏ qua lỗi parser để pipeline vẫn xanh.

## 8. Kiểm tra Alertmanager config bằng amtool

Alertmanager config cũng cần kiểm tra bằng công cụ cùng phiên bản:

~~~bash
amtool check-config alertmanager.yml
~~~

Ngoài syntax, cần kiểm tra các phần có ảnh hưởng tới hành vi:

- Route root có receiver mặc định hợp lệ.
- Receiver được route tham chiếu có tồn tại.
- Matcher dùng đúng tên và giá trị labels.
- group_by, group_wait, group_interval, repeat_interval phù hợp.
- Inhibition source/target matcher và equal không quá rộng.
- Template file được tham chiếu có tồn tại và parse được.
- Secret reference/file path tồn tại trong môi trường triển khai; CI không cần in giá trị secret.
- Receiver test/staging không vô tình trỏ tới production channel.

Amtool kiểm tra cấu hình theo khả năng của phiên bản. Một số lỗi chỉ xuất hiện khi template được render với dữ liệu thực hoặc khi endpoint provider được gọi; do đó vẫn cần template tests và integration tests riêng.

## 9. Xây label contract policy

Policy nên kiểm tra tối thiểu:

1. Mỗi alert rule có alertname.
2. Alert cần người xử lý có team, service, severity và environment.
3. severity thuộc enum được duyệt.
4. team và service thuộc danh sách catalog hợp lệ.
5. Labels regional có mặt khi rule có phạm vi region.
6. Không có label cấm như token, email cá nhân, request ID hoặc giá trị high-cardinality.
7. Các label có kiểu scalar/string theo schema và không chứa giá trị rỗng.
8. Annotation có summary, description và runbook_url theo policy.
9. runbook_url là URL hợp lệ và không chứa credential.
10. Team/service mapping nhất quán với routing contract.

Không phải alert nào cũng cần page hoặc team owner. Ví dụ, alert telemetry nội bộ có thể route tới platform observability team. Hãy phân loại các nhóm alert và quy định required fields theo class thay vì áp một schema cứng cho tất cả.

### Ví dụ contract dạng YAML

~~~yaml
version: 1
alert_contract:
  required_labels:
    - alertname
    - service
    - team
    - severity
    - environment
  allowed_values:
    severity:
      - page
      - ticket
      - warning
    environment:
      - production
      - staging
      - development
  naming:
    service: "^[a-z][a-z0-9-]{1,62}$"
    team: "^[a-z][a-z0-9-]{1,62}$"
  required_annotations:
    - summary
    - description
    - runbook_url
  forbidden_label_patterns:
    - ".*token.*"
    - ".*password.*"
    - ".*request_id.*"
    - ".*user_id.*"
~~~

Đây là contract minh họa. Regex, enum và required fields cần khớp với service catalog và route tree. Tránh cấm quá rộng một label hữu ích; hãy review các pattern cùng người sở hữu policy.

## 10. Policy-as-code trong CI

Có thể triển khai contract bằng Conftest/OPA, JSON Schema sau khi chuyển YAML sang JSON, hoặc một linter nội bộ. Cách chọn phụ thuộc mức phức tạp:

| Cách | Phù hợp | Điểm cần lưu ý |
|---|---|---|
| JSON Schema | Cấu trúc và kiểu dữ liệu tương đối tĩnh | Khó kiểm tra quan hệ giữa nhiều rule và routing tree |
| Conftest/OPA | Enum, required labels, điều kiện theo loại alert và policy | Cần version policy và test policy |
| yq/jq script | Kiểm tra đơn giản trong pipeline | Cần pin phiên bản và xử lý lỗi parse rõ |
| Custom linter | Quy tắc nội bộ phức tạp, catalog integration | Phải duy trì test và compatibility |

Ví dụ một policy OPA minh họa:

~~~rego
package alert.contract

deny contains msg if {
  some group in input.groups
  some rule in group.rules
  rule.alert
  not rule.labels.team
  msg := sprintf("%s thiếu label team", [rule.alert])
}

deny contains msg if {
  some group in input.groups
  some rule in group.rules
  rule.alert
  rule.labels.severity
  not rule.labels.severity in {"page", "ticket", "warning"}
  msg := sprintf("%s có severity không hợp lệ", [rule.alert])
}
~~~

Ví dụ này cần được điều chỉnh theo phiên bản Rego/OPA và cách Conftest nạp YAML. Trong policy thực tế, phải xử lý trường hợp labels không tồn tại, alert class được miễn một số field và rule không có alert (recording rule). Hãy viết unit tests cho policy với input hợp lệ và không hợp lệ; đừng xem snippet minh họa là policy production hoàn chỉnh.

## 11. Kiểm tra label contract với routing matrix

Một contract chỉ kiểm tra enum vẫn chưa đủ. Hãy kiểm tra cặp hoặc nhóm labels có dẫn tới receiver mong muốn.

Ví dụ matrix:

| Alert class | Labels đầu vào | Receiver kỳ vọng |
|---|---|---|
| Production page | environment=production, severity=page, team=commerce-platform | oncall-pager |
| Production ticket | environment=production, severity=ticket, team=commerce-platform | service-ticket-queue |
| Staging warning | environment=staging, severity=warning, team=commerce-platform | staging-chat |
| Platform telemetry page | environment=production, severity=page, team=platform-observability | platform-oncall |
| Unknown team | team không nằm trong catalog | CI fail |
| Unknown severity | severity=critical | CI fail |
| Missing service | Không có service | CI fail với alert cấp service |

Có thể viết integration test khởi động Alertmanager test instance với cấu hình candidate, gửi alert fixture qua API, rồi xác nhận notification được nhận tại receiver giả lập mong đợi. Đây là cách kiểm tra routing semantics thật, bao gồm route order và continue.

Không dùng endpoint Slack/PagerDuty production trong CI. Dùng webhook mock hoặc receiver sandbox và credential ngắn hạn, giới hạn quyền.

## 12. Kiểm thử hành vi rule bằng promtool test rules

Một rule có thể parse thành công nhưng biểu thức không tạo alert đúng lúc. Rule unit test giúp xác minh input series và output labels/annotations.

Ví dụ file rule:

~~~yaml
groups:
  - name: api-slo
    rules:
      - alert: ApiHighErrorRatio
        expr: service:error_ratio:rate5m > 0.02
        for: 5m
        labels:
          service: checkout
          team: commerce-platform
          severity: page
          environment: production
        annotations:
          summary: "Tỷ lệ lỗi API checkout tăng cao"
          description: "Error ratio vượt ngưỡng."
~~~

Ví dụ test fixture rút gọn:

~~~yaml
rule_files:
  - api-slo.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'service:error_ratio:rate5m'
        values: '0 0.01 0.03 0.03 0.03 0.03 0.03'
    alert_rule_test:
      - eval_time: 6m
        alertname: ApiHighErrorRatio
        exp_alerts:
          - exp_labels:
              service: checkout
              team: commerce-platform
              severity: page
              environment: production
            exp_annotations:
              summary: "Tỷ lệ lỗi API checkout tăng cao"
              description: "Error ratio vượt ngưỡng."
~~~

Chạy:

~~~bash
promtool test rules tests/api-slo.test.yml
~~~

Fixture trên chỉ minh họa cấu trúc; số điểm dữ liệu và thời điểm đánh giá cần được hiệu chỉnh theo semantics của for, evaluation interval và phiên bản promtool. Trong test thực tế, cần có trường hợp alert không firing, bắt đầu pending, chuyển firing sau thời gian for, resolved khi metric giảm và labels/annotations chính xác.

Rule tests không kiểm tra việc Alertmanager gửi notification tới provider. Chúng xác minh kết quả rule evaluation. Routing và delivery cần test ở lớp tương ứng.

## 13. Kiểm tra tính ổn định và cardinality của labels

Label contract cần chặn những nhãn có giá trị thay đổi theo mỗi event hoặc instance ngắn hạn.

Các kiểm tra hữu ích:

- Chỉ cho phép tên labels đã đăng ký hoặc nằm trong allowlist theo alert class.
- Chặn key có tên chứa token, password, email, request ID, trace ID hoặc user ID.
- Chặn giá trị URL có query credential.
- Chặn timestamp, UUID hoặc chuỗi ngẫu nhiên trong label values nếu không có ngoại lệ rõ.
- Kiểm tra labels dùng trong group_by có cardinality và semantics phù hợp.
- Kiểm tra nhãn team/service/environment có giá trị canonical.
- Kiểm tra không ghi metric value vào label; giá trị phải nằm trong annotation.

Không phải mọi UUID đều sai: một số hệ thống có cluster ID hoặc resource ID ổn định, cần cho việc khoanh vùng. Điều quan trọng là phân biệt định danh ổn định với ID duy nhất theo request hoặc lần chạy.

Có thể kiểm tra số lượng label combinations trong staging bằng dữ liệu mẫu, nhưng không nên cố định một giới hạn cardinality tùy tiện cho mọi alert. Chọn ngưỡng theo service scale, số instance dự kiến và cách Alertmanager group.

## 14. Kiểm tra template và annotation contract

Annotation thường được render khi notification tạo ra. Template sai có thể làm mất summary hoặc gây lỗi khi truy cập label không tồn tại.

Kiểm tra:

- summary ngắn, mô tả triệu chứng và service.
- description nêu điều kiện, giá trị, cửa sổ và tác động.
- runbook_url tồn tại và trỏ đúng tài liệu.
- Template không giả định label tùy chọn luôn tồn tại.
- Không render secret hoặc dữ liệu cá nhân.
- URL không nhúng token.
- Nội dung không tạo link sai do thiếu environment/region.
- Annotation có đủ ngữ cảnh cho người trực nhưng không nhồi toàn bộ log.

Ví dụ:

~~~yaml
annotations:
  summary: "API lỗi cao: {{ $labels.service }}"
  description: >-
    Error ratio vượt ngưỡng. Environment={{ $labels.environment }}.
    Kiểm tra dashboard và runbook trước khi mitigation.
~~~

Nếu label là bắt buộc theo contract, CI nên fail khi thiếu thay vì chỉ thêm template fallback. Template fallback hữu ích cho field thật sự tùy chọn; nó không thay thế validation của metadata bắt buộc.

## 15. Kiểm tra quan hệ giữa rule labels và external labels

Prometheus có thể cấu hình external labels để gắn metadata cho alert khi giao tiếp với hệ thống bên ngoài, ví dụ cluster hoặc replica. Chúng không nên được dùng để che việc rule thiếu metadata cần thiết cho contract.

Phân biệt:

- **Rule labels:** metadata của alert cụ thể, như service, team, severity, environment.
- **External labels:** metadata của Prometheus instance hoặc monitoring domain, như cluster, region, replica.
- **Alertmanager routing labels:** labels thực tế mà Alertmanager nhận được sau quá trình gửi và relabeling.

CI cần kiểm tra các nhãn bắt buộc được tạo ở đúng tầng. Nếu route phụ thuộc team, không nên chỉ giả định một external label toàn cục sẽ cung cấp team cho mọi service. Nếu cluster được thêm bởi external labels, kiểm tra cấu hình deployment và test end-to-end để chắc chắn Alertmanager nhận nó.

Đặc biệt, Prometheus HA có thể dùng replica label để phân biệt sender. Quy trình dedup cần xử lý label replica đúng cách; xóa nhầm cluster hoặc region có thể gộp các alert độc lập và làm mất ngữ cảnh.

## 16. Thiết kế pipeline CI theo thứ tự fail-fast

Một pipeline có thể chia thành các job:

~~~mermaid
flowchart TD
    A[Pull request] --> B[YAML parse và lint]
    B --> C[promtool check rules]
    C --> D[amtool check config]
    D --> E[Label contract policy]
    E --> F[promtool test rules]
    F --> G[Template và route integration tests]
    G --> H[Review diff và approval]
    H --> I[Build artifact và deploy]
~~~

Thứ tự có thể thay đổi theo repository, nhưng nên chạy kiểm tra cú pháp nhanh trước, sau đó mới đến policy và test tốn thời gian. Bất kỳ bước bắt buộc nào thất bại phải làm job fail.

Ví dụ workflow tổng quát:

~~~yaml
name: Validate alerts
on:
  pull_request:
    paths:
      - "alerts/**"
      - "alertmanager/**"
      - "contracts/**"

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Check Prometheus rules
        run: promtool check rules alerts/*.yml

      - name: Check Alertmanager config
        run: amtool check-config alertmanager/alertmanager.yml

      - name: Check label contract
        run: conftest test --policy policy/ alerts/

      - name: Test Prometheus rules
        run: promtool test rules tests/*.yml
~~~

Đây là workflow minh họa. Trong production, pin action theo commit SHA hoặc policy nội bộ; pin phiên bản promtool/amtool/Conftest; chọn đường dẫn đúng; tránh glob bao gồm file không phải rule; và không cấp production secret cho pull request. Nếu có nhiều file Alertmanager hoặc template, validate toàn bộ artifact sau khi render cấu hình.

## 17. Ví dụ phản hồi CI có ích cho người viết rule

Thông báo lỗi nên chỉ ra cách sửa:

~~~text
FAILED: alerts/checkout.yml
Rule: CheckoutErrorRatioHigh

- Missing required label: team
  Required by: production page routing contract

- Invalid severity: critical
  Allowed values: page, ticket, warning

- Unknown service slug: checkout-api
  Known service: checkout

- Forbidden dynamic label: request_id
  Move request_id to an annotation only if operationally necessary.

- Missing required annotation: runbook_url
  Add a link to the approved service runbook.
~~~

Một lỗi tốt nên có:

- File và rule name.
- Field/label bị lỗi.
- Giá trị nhận được nếu không nhạy cảm.
- Contract hoặc policy vi phạm.
- Hướng dẫn sửa.
- Link tới tài liệu contract.

Không in toàn bộ config đã render nếu có secret reference nhạy cảm hoặc credential bị inject trong CI. Chỉ hiển thị phần cấu hình cần thiết và đã redact.

## 18. Negative tests cho contract và policy

Policy cũng có thể sai. Cần có test cho cả input hợp lệ và không hợp lệ:

| Fixture | Lỗi được tạo | Kết quả mong đợi |
|---|---|---|
| Valid service page | Đủ service/team/severity/environment | Pass |
| Missing team | Bỏ label team | Fail |
| Unknown severity | severity=critical | Fail |
| Unknown service | service không có trong catalog | Fail |
| Dynamic label | Thêm request_id | Fail |
| Empty value | team rỗng | Fail |
| Wrong environment | environment=prod | Fail |
| Regional alert without region | Thiếu region với class regional | Fail |
| Optional region alert | Alert global không có region | Pass |
| Recording rule | Không có field alert | Bỏ qua alert contract |
| Optional runbook class | Loại alert được policy cho phép không có runbook | Pass có điều kiện |
| Wrong team-service mapping | service checkout gán team identity | Fail |

Những test ngoại lệ cần có owner và lý do. Tránh thêm allowlist vĩnh viễn để vượt CI mà không có thời hạn review.

## 19. Quản lý thay đổi contract mà không phá routing

Label contract là giao diện dùng chung. Thay đổi tên hoặc giá trị label có thể ảnh hưởng rule, Alertmanager route, inhibition, dashboard, notification template và automation.

Khi thay đổi:

1. Xác định mọi consumer của label.
2. Thêm giá trị mới vào contract và routing trước nếu cần tương thích ngược.
3. Cập nhật rule hoặc producer.
4. Chạy CI và integration test với cả dữ liệu cũ/mới trong giai đoạn chuyển tiếp.
5. Quan sát route thực tế và receiver.
6. Loại bỏ giá trị cũ sau khi không còn producer/consumer dùng.
7. Ghi version hoặc changelog của contract.

Không đổi team hoặc severity chỉ để thống nhất cách viết mà không kiểm tra route. Trong thời gian chuyển tiếp, có thể hỗ trợ alias có thời hạn, nhưng cần metric để biết alias còn được dùng không.

## 20. Bảo vệ CI và cấu hình khỏi secret leakage

CI cần kiểm tra nội dung cấu hình nhưng không cần hiển thị secret value. Những nguyên tắc quan trọng:

- Chỉ lưu secret reference trong YAML.
- Không inject production credential vào job validate của pull request.
- Dùng mock receiver cho integration tests.
- Không bật shell tracing hoặc dump toàn bộ environment.
- Redact webhook URL, authorization header và token trong logs.
- Secret scanning phải chạy trước merge.
- Policy chặn label/annotation chứa tên hoặc dạng dữ liệu secret.
- Không lưu secret trong test fixture, snapshot hoặc artifact.

Nếu CI cần kiểm tra secret reference có tồn tại, dùng identity giới hạn và chỉ trả về trạng thái tồn tại/quyền truy cập; không đọc và in giá trị secret. Việc kiểm tra provider acceptance nên dùng sandbox credential.

## 21. Đo chất lượng kiểm tra trong CI

Theo dõi hiệu quả của validation pipeline:

| Chỉ số | Ý nghĩa |
|---|---|
| Validation failure rate | Tỷ lệ pull request bị chặn bởi lỗi cấu hình |
| Escaped defect rate | Số lỗi syntax/contract lọt tới staging hoặc production |
| Mean validation time | Thời gian từ commit tới kết quả CI |
| False rejection rate | Tỷ lệ fail do policy sai hoặc tool/runtime lệch phiên bản |
| Rule test coverage | Tỷ lệ alert rules có test firing/resolved |
| Contract coverage | Tỷ lệ alert classes được kiểm tra đủ metadata |
| Routing test coverage | Tỷ lệ route/receiver có fixture xác minh |
| Post-deploy routing defects | Số alert đến sai receiver hoặc không có owner |

Không tối ưu CI chỉ để giảm thời gian nếu phải bỏ kiểm tra quan trọng. Nếu false rejection cao, sửa policy hoặc đồng bộ phiên bản tool; không tắt gate hàng loạt.

## 22. Checklist trước khi merge alert changes

- [ ] YAML parser/linter pass và không có duplicate key.
- [ ] promtool version khớp runtime compatibility; mọi rule file đều được check.
- [ ] amtool check-config pass với Alertmanager version mục tiêu.
- [ ] Contract định nghĩa labels bắt buộc theo alert class.
- [ ] severity, team, service và environment thuộc enum/catalog hợp lệ.
- [ ] Không có label động, high-cardinality hoặc secret.
- [ ] Rule labels và external labels được phân biệt đúng.
- [ ] Grouping, inhibition và route matcher dùng đúng canonical labels.
- [ ] Annotation có summary, description và runbook theo policy.
- [ ] Template được kiểm tra với labels tùy chọn và bắt buộc.
- [ ] promtool test rules xác minh firing, pending, resolved và output labels.
- [ ] Routing matrix có test cho receiver mong đợi.
- [ ] Negative tests chứng minh contract thực sự chặn lỗi.
- [ ] CI không cấp production secret và log không in credential.
- [ ] Có owner/reviewer cho thay đổi contract hoặc route.

## Kết luận

Kiểm tra alerts-as-code trong CI cần đi xa hơn việc parse YAML. Hãy kiểm tra rule và Alertmanager config bằng đúng phiên bản công cụ, xác minh label contract theo alert class, thử routing semantics và chạy unit tests cho trạng thái firing/resolved. Labels là giao diện định danh và định tuyến; giá trị thiếu, sai enum hoặc động có thể làm alert mất owner, đi sai receiver hoặc tạo storm. Một pipeline fail-fast với policy-as-code, fixture hợp lệ/không hợp lệ và lỗi CI có ngữ cảnh sẽ ngăn cấu hình sai đi tới production, đồng thời giữ thay đổi alert có thể review và lặp lại được.
