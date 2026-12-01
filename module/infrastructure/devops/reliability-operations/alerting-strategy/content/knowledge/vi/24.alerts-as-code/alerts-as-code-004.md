# Chuẩn hóa nhãn bắt buộc và hướng dẫn xử lý

Trong module **DEVOPS_ALERTING_STRATEGY**, chuẩn hóa nhãn và hướng dẫn xử lý giúp cảnh báo được nhận diện, nhóm, định tuyến và xử lý nhất quán giữa các dịch vụ. Một alert có thể kích hoạt đúng nhưng vẫn không hữu ích nếu thiếu `service`, `environment` hoặc `severity`, dùng tên đội không thống nhất, hay không chỉ ra runbook cần mở. Khi số lượng rule tăng, mỗi đội tự đặt nhãn theo cách riêng sẽ làm routing khó kiểm soát, dashboard phân mảnh và người trực mất thời gian tìm ngữ cảnh.

Bài học này trình bày cách xây hợp đồng metadata cho alert, phân biệt labels với annotations, quy định tên và giá trị, viết nội dung hướng dẫn hành động, kiểm tra tự động trong CI và triển khai thay đổi mà không làm gián đoạn đường cảnh báo.

## 1. Vì sao cần một hợp đồng nhãn chung

Nhãn là metadata có cấu trúc gắn với alert. Alert router có thể dùng chúng để chọn receiver, grouping có thể dùng chúng để gom sự cố và người trực có thể dùng chúng để xác định phạm vi. Nếu mỗi đội dùng tên khác nhau cho cùng một khái niệm, ví dụ `env`, `environment` và `stage`, một policy có thể chỉ khớp một phần alert.

Hợp đồng nhãn chung cần trả lời:

- Alert thuộc dịch vụ và môi trường nào?
- Mức độ nghiêm trọng là gì và ai sở hữu việc xử lý?
- Phạm vi nào đang bị ảnh hưởng: region, cluster, namespace, route hoặc dataset?
- Alert thuộc loại tín hiệu nào và cần được nhóm với những alert nào?
- Người trực cần mở runbook, dashboard hoặc hướng dẫn nào?
- Giá trị nào được phép, giá trị nào bắt buộc và ai chịu trách nhiệm duy trì schema?

Chuẩn hóa không có nghĩa là mọi alert phải mang mọi nhãn. Hãy xác định một tập bắt buộc nhỏ, có ý nghĩa cho định tuyến và điều tra; các chiều đặc thù chỉ thêm khi chúng có giá trị vận hành và có tập giá trị được kiểm soát.

## 2. Phân biệt labels và annotations

Trong Prometheus alerting rule, labels và annotations có vai trò khác nhau:

- **Labels** xác định danh tính và phân loại alert. Chúng thường tham gia grouping, routing, inhibition, deduplication và truy vấn. Thay đổi label có thể làm thay đổi fingerprint của alert hoặc cách hệ thống xử lý nó.
- **Annotations** cung cấp ngữ cảnh mô tả cho người đọc: tóm tắt, mô tả ảnh hưởng, giá trị hiện tại, liên kết runbook và dashboard. Chúng không nên được dùng làm khóa định tuyến.

Ví dụ, `service`, `environment`, `severity` và `team` là labels phù hợp. `summary`, `description`, `runbook_url` và `dashboard_url` thường là annotations. Không đưa URL runbook vào label chỉ để hiển thị; đường dẫn là nội dung hướng dẫn, không phải chiều phân loại alert.

Alertmanager cũng nhận các labels do rule tạo ra và có thể thêm metadata như `alertname`. Hãy kiểm tra label cuối cùng sau khi template được render, không chỉ xem YAML nguồn.

## 3. Định nghĩa bộ nhãn bắt buộc

Một schema khởi đầu có thể gồm:

| Nhãn | Bắt buộc | Quy ước giá trị | Mục đích |
|---|---|---|---|
| `service` | Có | Slug ổn định, chữ thường và dấu gạch ngang | Xác định dịch vụ chịu ảnh hưởng |
| `environment` | Có | `prod`, `staging`, `dev` hoặc enum được tổ chức phê duyệt | Phân biệt môi trường và chính sách page |
| `severity` | Có | `critical`, `warning`, `info` | Quyết định mức ưu tiên và escalation |
| `team` | Có | Mã đội sở hữu đã đăng ký | Định tuyến tới owner |
| `alertname` | Có về mặt kết quả | Tên rule ổn định, duy nhất trong phạm vi phù hợp | Nhận diện loại điều kiện |
| `region` | Khi có ý nghĩa | Mã region chuẩn của nền tảng | Khoanh vùng sự cố |
| `component` | Khi có ý nghĩa | Tên thành phần có tập giá trị hữu hạn | Xác định phần hệ thống liên quan |
| `signal_type` | Theo quy ước module | `availability`, `latency`, `errors`, `saturation`, `freshness`... | Phân loại tín hiệu |

`alertname` thường được Prometheus tự thêm vào alert đang firing. Tuy nhiên, vẫn nên quy định tên rule và kiểm tra kết quả để tránh hai rule khác nhau tạo ra tên không rõ nghĩa. Nếu dùng label `team`, hãy chọn một tên thống nhất; không đồng thời cho phép `owner`, `owner_team` và `team` biểu diễn cùng khái niệm.

Không yêu cầu `region` hoặc `component` với mọi alert. Alert tổng hợp toàn dịch vụ có thể không có region; một alert về pipeline dữ liệu có thể cần `dataset` và `consumer` thay vì `component`. Hợp đồng nên cho phép các profile theo loại dịch vụ nhưng phải ghi rõ trường nào bắt buộc trong từng profile.

### Quy ước tên và giá trị

- Dùng `snake_case` cho tên label theo một chuẩn duy nhất, ví dụ `environment`, `signal_type`.
- Dùng slug chữ thường, không dấu, không khoảng trắng cho giá trị như `checkout-api`, `payments-platform`.
- Dùng enum có danh sách cho `environment` và `severity`; không cho phép các biến thể như `prod`, `production`, `live` cùng tồn tại nếu chúng có cùng ý nghĩa.
- Giá trị `team` phải ánh xạ được tới đội và lịch trực đang hoạt động; tránh dùng tên cá nhân làm owner.
- Không để giá trị rỗng, `unknown`, `null` hoặc `none` thay cho metadata bắt buộc. Nếu chưa biết owner, hãy fail validation hoặc đưa vào một hàng đợi xử lý metadata có chủ sở hữu.
- Không dùng chuỗi tự do từ log, payload hoặc exception làm giá trị label.

## 4. Kiểm soát cardinality và dữ liệu nhạy cảm

Mỗi tổ hợp giá trị label có thể tạo ra một alert series hoặc fingerprint riêng. Nếu đưa ID request, user ID, email, order ID, URL đầy đủ, trace ID hoặc timestamp vào labels, số tổ hợp có thể tăng gần theo số sự kiện. Hệ quả là lưu trữ và truy vấn tốn kém, grouping không hiệu quả và alert có thể bị phân mảnh thành hàng nghìn instance.

Chỉ dùng labels có tập giá trị hữu hạn và có ý nghĩa vận hành. Với các giá trị biến thiên cao, giữ chúng trong log, trace hoặc phần annotation có kiểm soát. Không đưa dữ liệu cá nhân, token, secret hoặc nội dung payload vào labels hay annotations.

Ví dụ:

| Không nên | Nên dùng | Lý do |
|---|---|---|
| `path=/orders/847291` | `route=/orders/{order_id}` | Chuẩn hóa route template |
| `user_id=928374` | `customer_tier=enterprise` | Phân nhóm có tập giá trị giới hạn |
| `trace_id=...` | Liên kết dashboard/trace trong hệ thống quan sát | Tra cứu chi tiết ngoài label |
| `exception=NullPointerException at line 418` | `error_class=dependency_failure` nếu enum được quản lý | Không đưa stack trace vào label |
| `timestamp=2026-...` | Không tạo label timestamp | Thời gian đã có trong sample/event |

Không nên thêm label chỉ vì có thể lấy được dữ liệu đó. Hãy hỏi: người trực có cần nhóm hoặc định tuyến riêng theo chiều này không? Nếu không, đừng biến nó thành label.

## 5. Chuẩn hóa annotations để cảnh báo có thể hành động

Labels cho máy định tuyến; annotations giúp con người hiểu và xử lý. Một alert hữu ích nên có tối thiểu:

- **`summary`:** một câu ngắn nêu điều gì đang sai và ở đâu.
- **`description`:** ngữ cảnh, giá trị hiện tại, ngưỡng, thời gian kéo dài và ảnh hưởng dự kiến.
- **`runbook_url`:** liên kết tới hướng dẫn thao tác dành cho alert này hoặc nhóm alert tương ứng.
- **`dashboard_url`:** dashboard đã lọc theo service, environment và chiều liên quan.

Có thể bổ sung `impact`, `query_url`, `ticket_hint` hoặc `owner_contact` khi có quy ước và giá trị đáng tin cậy. Không làm annotation dài đến mức che mất thông tin chính; chi tiết điều tra nên nằm trong runbook.

Một summary tốt dùng cấu trúc nhất quán, ví dụ: `Checkout API error rate is high in prod`. Description nên trả lời: điều kiện nào kích hoạt, hiện tại đo được bao nhiêu, mục tiêu là bao nhiêu, phạm vi bị ảnh hưởng và bước đầu tiên cần kiểm tra. Tránh summary chung chung như `Alert firing` hoặc `Something is wrong`.

### Ví dụ rule Prometheus

Ví dụ sau minh họa nhãn và annotation theo hợp đồng. Tên metric và nhãn cần được thay bằng instrumentation thực tế của dịch vụ:

```yaml
groups:
  - name: checkout-api.rules
    rules:
      - alert: CheckoutHighErrorRate
        expr: |
          (
            sum by (region) (
              rate(http_requests_total{
                service="checkout-api",
                environment="prod",
                status=~"5.."
              }[5m])
            )
            /
            sum by (region) (
              rate(http_requests_total{
                service="checkout-api",
                environment="prod"
              }[5m])
            )
          ) > 0.05
        for: 10m
        labels:
          service: checkout-api
          environment: prod
          severity: critical
          team: payments-platform
          signal_type: errors
        annotations:
          summary: "Checkout API error rate is high in {{ $labels.region }}"
          description: >-
            5xx ratio is {{ $value | humanizePercentage }}.
            The alert has remained above 5% for 10 minutes.
            Check the regional dependency and recent deployments.
          runbook_url: "https://runbooks.example.invalid/checkout/high-error-rate"
          dashboard_url: "https://grafana.example.invalid/d/checkout?var-region={{ $labels.region }}"
```

Ví dụ giả định có đủ lưu lượng để tỷ lệ có ý nghĩa; trong rule production cần thêm điều kiện mẫu tối thiểu hoặc xử lý mẫu số bằng 0. URL `.invalid` chỉ là placeholder minh họa và phải được thay bằng địa chỉ nội bộ đã xác thực trước khi triển khai. Không sao chép placeholder thành runbook đang dùng.

## 6. Viết runbook gắn với nhãn

Runbook cần giúp người trực từ alert đi đến bước xác minh và giảm tác động. Một cấu trúc dễ dùng gồm:

1. **Mục đích và phạm vi:** alert nào dùng runbook này, service/component nào liên quan.
2. **Triệu chứng:** điều kiện firing, metric, cửa sổ thời gian và ngưỡng.
3. **Ảnh hưởng:** người dùng hoặc luồng nghiệp vụ nào có thể bị tác động.
4. **Kiểm tra ban đầu:** dashboard, log, trace, dependency và thay đổi gần đây cần xem.
5. **Biện pháp giảm tác động:** rollback, failover, giảm tải hoặc tắt feature flag; nêu điều kiện và người có quyền thực hiện.
6. **Xác minh phục hồi:** chỉ số nào phải trở lại ngưỡng, trong bao lâu và kiểm tra nghiệp vụ nào cần chạy.
7. **Escalation:** đội phụ thuộc, người điều phối và điều kiện chuyển cấp.
8. **Liên kết liên quan:** dashboard, service catalog, deployment history và quy trình incident.

Runbook phải khớp với nhãn định tuyến. Nếu `team=payments-platform`, hướng dẫn phải nói rõ đội đó sở hữu bước nào và khi nào cần chuyển sang database hoặc network team. Không để alert trỏ tới trang chung chung yêu cầu người trực tự tìm service.

Đường dẫn runbook cần ổn định, có quyền truy cập phù hợp và được kiểm tra tự động. Nếu runbook được di chuyển, phải cập nhật alert rule cùng thay đổi hoặc giữ redirect. Không nhúng credential, token hoặc thông tin nhạy cảm trong URL.

## 7. Dùng labels cho grouping, routing và inhibition

Alertmanager có thể dựa trên labels để nhóm và định tuyến. Chọn grouping key thể hiện đơn vị xử lý chung, chẳng hạn `alertname`, `service`, `environment`, `team` và `region`. Nếu chỉ nhóm theo `service`, nhiều region hoặc loại lỗi cần hành động độc lập có thể bị nhập chung. Nếu nhóm theo mọi label, người trực có thể nhận quá nhiều thông báo.

Ví dụ cấu hình routing rút gọn:

```yaml
route:
  receiver: default-team
  group_by: [alertname, service, environment, team, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="critical"
        - environment="prod"
      receiver: production-pager
    - matchers:
        - severity="warning"
      receiver: team-chat

receivers:
  - name: default-team
  - name: production-pager
  - name: team-chat
```

Đây là cấu hình minh họa; receiver phải được khai báo đầy đủ trong cấu hình thật. Cần có route mặc định an toàn để alert thiếu hoặc sai metadata không biến mất âm thầm. CI nên kiểm tra mọi `team` được phép đều có route hoặc receiver dự phòng.

Inhibition chỉ nên dùng khi alert nguồn giải thích đúng nguyên nhân và bao phủ alert đích. Ví dụ, cảnh báo `RegionUnavailable` có thể ức chế cảnh báo endpoint trong cùng `service`, `environment` và `region`. Không để một alert có severity cao ức chế mọi alert khác chỉ vì cùng service; lỗi độc lập vẫn có thể cần xử lý.

Labels dùng cho routing phải ổn định. Đừng định tuyến dựa trên `summary`, `description` hoặc URL annotation vì nội dung tự do dễ thay đổi và khó kiểm tra.

## 8. Kiểm tra schema tự động trong CI

Không nên dựa vào việc reviewer nhớ từng nhãn. Hãy biến hợp đồng thành kiểm tra có thể chạy mỗi lần thay đổi rule.

Các lớp kiểm tra nên gồm:

- **Syntax:** YAML parse thành công; cấu trúc rule và Alertmanager config hợp lệ.
- **Required fields:** mọi alert rule có đủ labels và annotations bắt buộc theo profile.
- **Allowed values:** `severity`, `environment`, `signal_type` và `team` nằm trong enum hoặc registry được duy trì.
- **Naming:** label key và value tuân theo quy ước; không tồn tại alias trái phép như `env` khi schema yêu cầu `environment`.
- **Cardinality/privacy:** phát hiện label bị cấm như `user_id`, `request_id`, `email`, `trace_id` hoặc tên trường động.
- **Routing coverage:** mỗi tổ hợp environment/severity/team cần định tuyến đều khớp route hoặc default receiver.
- **Runbook links:** URL đúng định dạng, thuộc domain được phê duyệt và có thể truy cập từ môi trường kiểm tra.
- **Template rendering:** annotation không lỗi khi label có mặt, vắng mặt hoặc chứa ký tự đặc biệt.
- **Behavior tests:** rule firing, resolve, grouping, inhibition và routing hoạt động đúng trong tình huống đại diện.

Có thể dùng `promtool check rules` để kiểm tra rule Prometheus và `promtool test rules` để kiểm thử điều kiện alert. Với Alertmanager, dùng `amtool check-config` cho cấu hình. Các lệnh này kiểm tra cú pháp và một phần ngữ nghĩa; chúng không tự đảm bảo mọi label bắt buộc hoặc mọi team có receiver. Cần thêm script, policy-as-code hoặc schema validator cho hợp đồng metadata của tổ chức.

### Ví dụ kiểm tra thủ công

Đoạn Python dưới đây minh họa logic kiểm tra một tập rule đã được parse thành dictionary. Trong CI thực tế, dùng YAML parser an toàn, đọc đúng cấu trúc file và kiểm tra tất cả rule trong mọi group:

```python
REQUIRED_LABELS = {
    "service",
    "environment",
    "severity",
    "team",
}

ALLOWED_ENVIRONMENTS = {"prod", "staging", "dev"}
ALLOWED_SEVERITIES = {"critical", "warning", "info"}
FORBIDDEN_LABELS = {
    "user_id", "request_id", "trace_id", "email",
}

def validate_alert(rule):
    errors = []
    labels = rule.get("labels", {})
    annotations = rule.get("annotations", {})

    missing = REQUIRED_LABELS - labels.keys()
    if missing:
        errors.append(f"missing labels: {sorted(missing)}")

    if labels.get("environment") not in ALLOWED_ENVIRONMENTS:
        errors.append("invalid environment")
    if labels.get("severity") not in ALLOWED_SEVERITIES:
        errors.append("invalid severity")
    if FORBIDDEN_LABELS.intersection(labels):
        errors.append("forbidden high-cardinality or personal label")

    for key in ("summary", "description", "runbook_url"):
        if not annotations.get(key):
            errors.append(f"missing annotation: {key}")

    return errors
```

Đoạn mã chỉ minh họa nguyên tắc. Một validator thực tế cần kiểm tra cả rule template, label được tạo động, profile theo loại alert, URL, registry đội và kết quả render. Không coi kiểm tra sự tồn tại của key là đủ nếu giá trị có thể rỗng hoặc template có thể tạo ra giá trị không hợp lệ.

## 9. Kiểm thử hành vi và chất lượng hướng dẫn

Schema hợp lệ chưa đảm bảo cảnh báo hữu ích. Hãy kiểm tra cả nội dung được hiển thị và hành vi của routing:

1. Tạo alert test có đầy đủ metadata và xác nhận receiver đúng theo `team`, `environment` và `severity`.
2. Bỏ từng nhãn bắt buộc để CI phải thất bại với thông báo chỉ rõ rule và field thiếu.
3. Dùng severity hoặc environment ngoài enum để xác nhận validator từ chối.
4. Đưa label có cardinality cao hoặc dữ liệu cá nhân vào rule thử nghiệm để kiểm tra policy.
5. Render annotations với label có mặt, thiếu và có ký tự đặc biệt; bảo đảm không tạo URL hỏng hoặc nội dung khó đọc.
6. Mở runbook từ alert test bằng tài khoản người trực; xác nhận quyền truy cập, bước đầu tiên và escalation còn chính xác.
7. Kiểm tra alert thiếu route chuyên biệt vẫn tới default receiver hoặc dead-letter workflow đã quy định.
8. Tạo alert cha và alert con để xác minh inhibition không che một sự cố độc lập.
9. Xác nhận resolve notification, repeat interval và grouping không tạo spam.

Đánh giá runbook bằng một người trực chưa tham gia viết nó. Nếu họ không thể xác định tác động, bước kiểm tra đầu tiên và cách escalation mà không cần hỏi tác giả, hướng dẫn cần được cải thiện.

## 10. Quản lý thay đổi schema và tương thích ngược

Schema nhãn là một hợp đồng giữa đội viết alert rule, đội vận hành, Alertmanager, dashboard và hệ thống incident. Thay đổi tên label có thể làm route không khớp, dashboard mất dữ liệu hoặc alert fingerprint thay đổi.

Quy trình thay đổi nên theo các bước:

1. Đề xuất thay đổi và nêu lý do, phạm vi rule bị ảnh hưởng cùng consumer của label.
2. Cập nhật schema, enum, registry team và tài liệu hướng dẫn.
3. Cập nhật validator để chấp nhận giai đoạn chuyển tiếp nếu cần.
4. Thêm label mới song song với label cũ trong khoảng thời gian ngắn nếu hệ thống phụ thuộc chưa thể cập nhật đồng thời; tránh duy trì hai tên lâu dài.
5. Cập nhật routing, grouping, inhibition, dashboard và runbook cùng một thay đổi có kiểm thử.
6. Theo dõi alert thực tế để xác nhận metadata mới được render và định tuyến đúng.
7. Xóa alias cũ sau khi mọi rule và consumer đã chuyển đổi; ghi lại phiên bản schema và thời điểm ngừng hỗ trợ.

Không đổi label identity hàng loạt mà không đánh giá tác động deduplication và notification. Một thay đổi `team` hoặc `severity` có thể làm alert được xem như một fingerprint mới và gửi page mới. Khi di chuyển owner, phối hợp cập nhật lịch trực và receiver để không có khoảng thời gian alert không ai nhận.

## 11. Các lỗi thiết kế thường gặp

- **Dùng labels và annotations lẫn lộn:** đặt `runbook_url` hoặc `summary` làm label khiến routing và grouping không ổn định.
- **Thiếu owner:** alert firing nhưng không có đội chịu trách nhiệm.
- **Enum không thống nhất:** `prod`, `production` và `live` tạo nhiều nhánh policy cho cùng môi trường.
- **Nhét dữ liệu động vào label:** cardinality tăng và alert bị phân mảnh.
- **Chỉ kiểm tra YAML parse:** file hợp lệ cú pháp nhưng thiếu nhãn hoặc không có receiver.
- **Runbook chung chung hoặc lỗi thời:** người trực phải tự tìm hướng dẫn và có thể thực hiện sai thao tác.
- **Không có default route:** alert có metadata mới hoặc thiếu có thể không tới người nhận.
- **Đổi label không theo kế hoạch:** dashboard, grouping và dedupe bị gián đoạn.
- **Không kiểm tra quyền truy cập runbook:** liên kết tồn tại nhưng người trực không thể mở trong lúc incident.

## 12. Checklist trước khi merge rule cảnh báo

- [ ] Rule có `service`, `environment`, `severity` và `team` theo schema áp dụng.
- [ ] Các label dùng enum và slug đã đăng ký; không có giá trị rỗng hoặc alias tùy tiện.
- [ ] Label chỉ chứa chiều phân loại có cardinality được kiểm soát; không có PII hoặc ID động.
- [ ] `summary`, `description` và `runbook_url` được khai báo trong annotations.
- [ ] Summary nói rõ triệu chứng và phạm vi; description nêu giá trị, ngưỡng và ảnh hưởng.
- [ ] Runbook truy cập được, có bước xác minh, giảm tác động và escalation.
- [ ] Grouping key giữ riêng các sự cố cần hành động độc lập.
- [ ] Inhibition không che alert độc lập hoặc lỗi notification path.
- [ ] Team và severity khớp route; có default receiver cho metadata chưa được phân loại.
- [ ] `promtool`, `amtool` và validator schema đều chạy thành công.
- [ ] Có behavior test cho firing, resolve, routing, grouping và inhibition.
- [ ] Thay đổi schema có kế hoạch tương thích, migration và owner.

## Kết luận

Chuẩn hóa nhãn biến metadata của alert thành hợp đồng có thể kiểm tra. Hãy giữ labels ngắn, ổn định và có cardinality thấp để định danh, grouping và routing; dùng annotations để cung cấp summary, description, runbook và dashboard cho người trực. Khi schema, enum, owner và hướng dẫn xử lý được kiểm tra trong CI, cảnh báo sẽ nhất quán hơn, dễ điều tra hơn và ít phụ thuộc vào kiến thức riêng của từng đội.
