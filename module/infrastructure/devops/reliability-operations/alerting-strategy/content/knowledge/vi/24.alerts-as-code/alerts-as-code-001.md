# Quản lý quy tắc, định tuyến và mẫu thông báo trong kiểm soát phiên bản

Khi alert rules, routing và notification templates được chỉnh trực tiếp trên máy chủ monitoring, cấu hình thực tế dễ khác với cấu hình mà đội nghĩ đang chạy. Một thay đổi ngưỡng có thể không được review, một route có thể bị đặt sai thứ tự, hoặc template mới có thể làm notification lỗi khi sự cố thật xảy ra. Nếu không biết ai đã thay đổi gì và khi nào, việc điều tra và rollback cũng trở nên khó khăn.

Quản lý cảnh báo bằng mã đưa các thành phần cấu hình vào repository có lịch sử, review, kiểm thử và quy trình triển khai rõ ràng. Với DEVOPS_ALERTING_STRATEGY, cách làm này giúp mọi alert có thể truy vết từ mục đích vận hành tới rule, receiver, người nhận và nội dung thông báo. Cấu hình trở thành một phần có thể kiểm soát của dịch vụ, thay vì tập hợp các thay đổi thủ công trên từng máy chủ.

Bài học thuộc chương **Cảnh báo bằng mã**. Sau bài học này, bạn có thể:

- Phân biệt Prometheus alert rules, Alertmanager routing, receivers và notification templates.
- Tổ chức repository để quản lý cấu hình cảnh báo theo service và môi trường.
- Viết rule có labels, annotations, owner, runbook và dashboard context.
- Quản lý thứ tự route, grouping, inhibition và receiver bằng cấu hình có kiểm soát.
- Thiết kế template dễ đọc, xử lý được cả firing và resolved alerts.
- Dùng pull request, review và CODEOWNERS để kiểm soát thay đổi.
- Tự động kiểm tra cấu hình bằng promtool, amtool và kiểm thử tình huống.
- Triển khai theo từng bước, phát hiện configuration drift và rollback an toàn.
- Bảo vệ secret và thông tin nhạy cảm khỏi repository và notification.

## 1. Vì sao cần quản lý cảnh báo bằng mã?

Một hệ thống cảnh báo thường gồm nhiều thành phần có liên quan:

- Prometheus rules xác định điều kiện nào cần tạo alert.
- Alert labels mô tả service, environment, severity, team và phạm vi.
- Alertmanager routes chọn receiver theo labels.
- Grouping và inhibition giảm notification trùng hoặc dư thừa.
- Receivers tích hợp với chat, email, webhook hoặc nền tảng on-call.
- Notification templates định dạng nội dung mà người trực nhận.
- Deployment pipeline đưa cấu hình đã kiểm tra tới môi trường chạy.

Nếu từng phần được chỉnh sửa thủ công, thay đổi ở một nơi có thể không được phản ánh ở nơi khác. Ví dụ một đội đổi label từ team=payments sang team=checkout nhưng không cập nhật route. Alert vẫn firing trong Prometheus, nhưng Alertmanager có thể gửi nó tới receiver mặc định hoặc không tới đúng đội.

Quản lý bằng mã tạo ra một nguồn sự thật có thể review. Mỗi thay đổi có thể trả lời:

- Ai đề xuất và ai phê duyệt?
- Alert nào được thêm, sửa hoặc xóa?
- Vì sao threshold hoặc severity thay đổi?
- Receiver nào sẽ nhận notification?
- Nội dung thông báo có thay đổi không?
- Những test nào đã chạy?
- Phiên bản nào đang được triển khai?
- Có thể quay lại phiên bản trước bằng cách nào?

Lợi ích không chỉ là lưu file YAML trong Git. Cần có quy trình từ thay đổi tới kiểm tra, triển khai, quan sát và rollback. Một repository không có CI hoặc không phản ánh cấu hình thực tế vẫn có thể bị drift.

## 2. Phân biệt các lớp cấu hình

Không nên gom mọi thứ thành một file khổng lồ. Hãy tách theo trách nhiệm để người đọc hiểu tác động của từng thay đổi.

| Thành phần | Trách nhiệm | Ví dụ nội dung |
|---|---|---|
| Prometheus alert rules | Xác định điều kiện firing và thời gian xác nhận | Expr, for, labels, annotations |
| Recording rules | Tính trước biểu thức tổng hợp được dùng lại | SLI ratio, request rate, saturation |
| Alertmanager routes | Chọn receiver theo labels | Team, severity, environment |
| Grouping | Gom các alert liên quan thành notification | group_by, group_wait, group_interval |
| Inhibition rules | Ngăn notification thứ cấp khi source alert phù hợp đang firing | source_matchers, target_matchers, equal |
| Receivers | Kết nối tới kênh hoặc dịch vụ nhận notification | Chat, webhook, email, on-call integration |
| Notification templates | Định dạng tiêu đề và nội dung | Summary, impact, labels, runbook, trạng thái |
| Deployment configuration | Xác định phiên bản, môi trường và cách nạp cấu hình | Image, config path, reload process |

Prometheus tạo alert instance dựa trên biểu thức và label set. Alertmanager nhận alert, áp dụng route, grouping, inhibition và gửi notification tới receiver. Template chỉ định cách trình bày nội dung. Ba lớp rule, routing và template liên kết với nhau nhưng cần được review theo đúng phạm vi.

Một thay đổi ở alert rule có thể làm thay đổi fingerprint nếu labels thay đổi. Một thay đổi route có thể chuyển người nhận mà không thay đổi điều kiện firing. Một thay đổi template có thể ảnh hưởng mọi notification dùng template đó. Pull request cần nêu rõ lớp nào bị ảnh hưởng.

## 3. Tổ chức repository

Repository nên giúp người đọc tìm được cấu hình theo service, môi trường và trách nhiệm. Ví dụ một cấu trúc có thể là:

    observability-config/
      prometheus/
        rules/
          platform/
            availability.yml
            capacity.yml
          checkout/
            sli.yml
            dependencies.yml
        tests/
          checkout-alerts.test.yml
      alertmanager/
        alertmanager.yml
        templates/
          notifications.tmpl
        tests/
          notification-cases/
      environments/
        staging/
          values.yml
        production/
          values.yml
      docs/
        alert-catalog.md
        routing-ownership.md
      CODEOWNERS
      README.md

Đây là cấu trúc tham khảo. Một tổ chức có thể dùng repository riêng cho từng service, repository tập trung, Helm chart, Kustomize hoặc hệ thống GitOps. Điều quan trọng là:

- Có một nguồn sự thật được công bố rõ.
- Có owner cho từng nhóm rule và route.
- Không sao chép cùng một rule vào nhiều nơi nếu có thể dùng cấu hình dùng chung.
- Phân biệt cấu hình chung và phần khác biệt theo môi trường.
- Có test đi cùng rule hoặc nhóm cấu hình.
- Có tài liệu về label schema, owner, severity và quy ước đặt tên.
- Có cách xác định phiên bản cấu hình đang chạy.

Không đặt file bí mật hoặc token trong thư mục cấu hình chỉ vì nó tiện cho pipeline. Repository phải có chính sách rõ về secret, quyền truy cập và lịch sử commit.

### Một rule cần có owner và ngữ cảnh

Tên file không đủ để xác định người chịu trách nhiệm. Mỗi alert nên có team hoặc owner ổn định trong labels và thông tin giải thích trong annotations. Tài liệu catalog có thể liên kết alertname với service, SLO, runbook, dashboard và escalation policy.

Không đưa email hoặc số điện thoại cá nhân vào alert labels. Định tuyến tới team hoặc schedule, sau đó nền tảng on-call xác định người đang trực.

## 4. Viết Prometheus alert rules có thể review

Một alert rule thường có:

- alert: tên duy nhất và dễ nhận diện.
- expr: biểu thức PromQL xác định điều kiện.
- for: khoảng thời gian điều kiện phải tồn tại trước khi firing.
- labels: metadata phục vụ phân loại và routing.
- annotations: summary, description và liên kết runbook hoặc dashboard.

Ví dụ:

    groups:
      - name: checkout-sli
        rules:
          - alert: CheckoutHighErrorRatio
            expr: |
              (
                sum by (service, region) (
                  rate(http_requests_total{
                    service="checkout",
                    environment="production",
                    code=~"5.."
                  }[5m])
                )
                /
                sum by (service, region) (
                  rate(http_requests_total{
                    service="checkout",
                    environment="production"
                  }[5m])
                )
              ) > 0.03
            for: 5m
            labels:
              service: checkout
              team: checkout-oncall
              environment: production
              severity: page
            annotations:
              summary: Checkout error ratio is above the service threshold
              description: |
                Error ratio is {{ $value | humanizePercentage }}.
                Verify request volume, affected region and dependencies.
              runbook_url: https://runbooks.example.invalid/checkout/high-error-ratio
              dashboard_url: https://monitoring.example.invalid/d/checkout-sli

Các URL example.invalid là placeholder, cần thay bằng địa chỉ nội bộ. Biểu thức giả định metric có các labels tương ứng. Trong thực tế phải kiểm tra mẫu số, traffic bằng không, missing series và cách phân loại status code. Không copy rule mà chưa xác nhận schema metric.

### Labels và annotations có mục đích khác nhau

Labels định danh alert instance và thường được dùng để routing, grouping, inhibition hoặc deduplication. Thay đổi label có thể tạo fingerprint mới.

Annotations mô tả nội dung dành cho người xử lý: summary, description, runbook và dashboard. Thay đổi annotation thường không tạo identity mới cho alert instance.

Các nguyên tắc:

- Chỉ đặt label có giá trị ổn định và miền giá trị được kiểm soát.
- Không thêm request_id, trace_id hoặc user_id vào labels.
- Dùng route template thay URL chứa ID động.
- Dùng severity theo taxonomy và quy ước routing của tổ chức.
- Giữ summary ngắn, mô tả hiện tượng cụ thể.
- Description nêu giá trị, ngưỡng, cửa sổ và bước xác minh.
- Runbook và dashboard phải có quyền truy cập phù hợp.
- Không để annotation chứa dữ liệu bí mật hoặc payload người dùng.

### Chọn tên alert có ý nghĩa vận hành

Tên alert nên nói rõ điều kiện hoặc tác động, chẳng hạn CheckoutHighErrorRatio, DatabaseReplicationLagHigh hoặc QueueOldestMessageTooOld. Tránh tên chung như Alert1 hoặc ServiceIssue.

Tên alert cần ổn định vì có thể xuất hiện trong dashboard, silence, routing matcher, tài liệu và lịch sử incident. Nếu đổi tên, hãy rà soát các phụ thuộc và mô tả migration trong pull request.

## 5. Quản lý recording rules và alert dependencies

Recording rules lưu kết quả biểu thức PromQL dưới dạng time series mới để dashboard hoặc alert khác dùng lại. Chúng hữu ích khi biểu thức SLI phức tạp được dùng ở nhiều nơi.

Ví dụ:

    groups:
      - name: checkout-recording
        interval: 30s
        rules:
          - record: service_region:http_requests:rate5m
            expr: |
              sum by (service, region) (
                rate(http_requests_total{
                  service="checkout",
                  environment="production"
                }[5m])
              )
          - record: service_region:http_errors:ratio5m
            expr: |
              sum by (service, region) (
                rate(http_requests_total{
                  service="checkout",
                  environment="production",
                  code=~"5.."
                }[5m])
              )
              /
              service_region:http_requests:rate5m

Tên recording rule phải tuân theo naming convention và giữ nguyên semantics. Khi đổi tên hoặc label set, hãy tìm alert và dashboard đang phụ thuộc trước khi xóa series cũ.

Không để alert rule phụ thuộc vào recording rule chưa được triển khai. Pipeline nên kiểm tra toàn bộ rule files theo thứ tự và triển khai cùng một phiên bản tương thích.

## 6. Quản lý Alertmanager routes có thứ tự

Alertmanager route tree quyết định receiver nào nhận alert. Route con được xét theo thứ tự cấu hình; các thuộc tính như continue ảnh hưởng việc xét tiếp route phù hợp. Một route mặc định nên luôn tồn tại để alert chưa được phân loại không biến mất.

Ví dụ:

    route:
      receiver: default-notifications
      group_by:
        - alertname
        - service
        - environment
      group_wait: 30s
      group_interval: 5m
      repeat_interval: 4h
      routes:
        - matchers:
            - 'team="checkout-oncall"'
            - 'severity="page"'
          receiver: checkout-pager
        - matchers:
            - 'team="checkout-oncall"'
          receiver: checkout-chat
        - matchers:
            - 'severity="ticket"'
          receiver: operations-ticket

    receivers:
      - name: default-notifications
      - name: checkout-pager
      - name: checkout-chat
      - name: operations-ticket

Đây là skeleton minh họa; receiver thực tế cần cấu hình integration tương ứng. Route cụ thể nên đứng trước route rộng. Nếu cần một alert đồng thời đi qua nhiều nhánh phù hợp, phải chủ động dùng continue và kiểm tra hành vi. Không giả định mọi route matching đều được xét tiếp.

### Quy tắc review routing

Khi thay đổi route, hãy trả lời:

1. Alert nào khớp matcher mới?
2. Có alert nào trước đây đi vào receiver mặc định nay chuyển sang receiver khác không?
3. Route rộng có bắt mất alert trước route cụ thể không?
4. Có cần continue để gửi tới nhiều receiver không?
5. Default receiver có còn nhận alert chưa phân loại không?
6. Labels mà matcher sử dụng có được tạo bởi alert rules không?
7. Team hoặc service owner có lịch trực và escalation policy hoạt động không?

Không thêm route chỉ vì một label xuất hiện trong ví dụ. Hãy kiểm tra label thực tế và quyền sở hữu trước khi triển khai.

## 7. Quản lý grouping, inhibition và repeat behavior

Routing quyết định nơi gửi; grouping quyết định cách gom alert thành notification; inhibition quyết định khi nào notification target bị chặn bởi source alert.

Các tham số grouping thường gặp:

- group_by: các label xác định nhóm.
- group_wait: thời gian đợi trước notification đầu tiên để gom các alert đến gần nhau.
- group_interval: thời gian giữa các notification cập nhật của group.
- repeat_interval: khoảng thời gian trước khi gửi lại notification cho group vẫn còn firing.

Ví dụ:

    route:
      receiver: platform-oncall
      group_by:
        - alertname
        - service
        - cluster
      group_wait: 30s
      group_interval: 5m
      repeat_interval: 4h

Các khoảng thời gian chỉ là ví dụ. Cần cân bằng độ trễ thông báo, số lượng alert và khả năng xử lý của đội. repeat_interval không phải escalation policy; nó chỉ điều khiển việc nhắc lại notification theo trạng thái group.

Inhibition rule cũng nên được quản lý trong repository:

    inhibit_rules:
      - source_matchers:
          - 'alertname="ClusterUnavailable"'
          - 'severity="critical"'
          - 'cluster=~".+"'
        target_matchers:
          - 'alertname=~"^(NodeNotReady|PodPending)$"'
          - 'severity="warning"'
          - 'cluster=~".+"'
        equal:
          - cluster
          - environment

Cần kiểm tra label tồn tại ở cả source và target, giới hạn target allowlist và viết negative cases. Một rule inhibition quá rộng có thể che giấu cảnh báo độc lập. Thay đổi equal hoặc matcher phải được review như thay đổi logic vận hành.

## 8. Notification templates cần rõ ràng và có thể kiểm thử

Template quyết định người trực thấy gì khi notification đến. Nội dung cần phân biệt firing và resolved, cung cấp service, severity, tác động, owner và bước tiếp theo.

Ví dụ template Go template:

    {{ define "notification.title" -}}
    [{{ .Status | toUpper }}] {{ .CommonLabels.alertname }}
    {{- end }}

    {{ define "notification.body" -}}
    Service: {{ .CommonLabels.service }}
    Environment: {{ .CommonLabels.environment }}

    Firing alerts:
    {{ range .Alerts.Firing }}
    - {{ .Labels.region }}: {{ .Annotations.summary }}
      Started: {{ .StartsAt }}
      Runbook: {{ .Annotations.runbook_url }}
    {{ end }}

    Resolved alerts:
    {{ range .Alerts.Resolved }}
    - {{ .Labels.region }}: {{ .Annotations.summary }}
      Ended: {{ .EndsAt }}
    {{ end }}
    {{- end }}

Đây là ví dụ cấu trúc; template function và dữ liệu có sẵn phụ thuộc Alertmanager cùng receiver. CommonLabels chỉ chứa các labels chung của group. Nếu các alert có service hoặc severity khác nhau, trường đó có thể không xuất hiện trong CommonLabels. Template cần đọc labels trên từng alert khi cần.

### Thiết kế template để không làm mất ngữ cảnh

- Phân biệt trạng thái firing và resolved.
- Hiển thị từng alert trong group, không chỉ CommonLabels.
- Bao gồm severity, service, environment và phạm vi phù hợp.
- Nêu giá trị quan sát, ngưỡng và thời gian nếu có.
- Cung cấp runbook và dashboard link.
- Không giả định mọi alert đều có region, owner hoặc annotation.
- Xử lý trường rỗng để notification không hiện chuỗi thiếu nghĩa.
- Không in token, password, dữ liệu cá nhân hoặc payload nhạy cảm.
- Giữ tiêu đề đủ ngắn cho push/SMS; phần chi tiết có thể nằm trong chat hoặc incident platform.

Nếu receiver có giới hạn độ dài hoặc cú pháp Markdown riêng, hãy kiểm tra output thực tế. Template render thành công không có nghĩa nội dung dễ đọc trên mọi kênh.

## 9. Tách cấu hình chung và cấu hình theo môi trường

Staging và production có thể khác receiver, ngưỡng hoặc lịch bảo trì. Tuy nhiên, nếu sao chép toàn bộ cấu hình thành hai bản độc lập, chúng dễ drift theo thời gian.

Một cách tiếp cận là giữ rule logic và template dùng chung, rồi truyền khác biệt môi trường qua values hoặc overlays được kiểm soát. Chỉ override phần thật sự cần khác.

Ví dụ bảng chính sách:

| Thuộc tính | Staging | Production |
|---|---|---|
| Receiver mặc định | Team chat | Operations receiver |
| Severity page | Có thể giới hạn | Theo taxonomy production |
| Threshold | Theo traffic thử nghiệm | Theo SLO và baseline production |
| Runbook | Runbook test | Runbook vận hành |
| Silence/maintenance | Lịch test | Change window được phê duyệt |

Không hạ severity production chỉ để giống staging. Mỗi môi trường có traffic, SLO và tác động khác nhau. Hãy ghi rõ vì sao khác biệt tồn tại và ai phê duyệt.

Nếu dùng Helm, Kustomize hoặc công cụ render khác, CI nên kiểm tra cả cấu hình đầu vào lẫn kết quả render cuối cùng. Một chart hợp lệ vẫn có thể tạo ra cấu hình sai do values hoặc overlay.

## 10. Quy trình thay đổi qua Git

Một thay đổi alert nên đi qua quy trình giống thay đổi phần mềm:

1. Tạo branch từ phiên bản chính.
2. Sửa rule, route hoặc template trong đúng file.
3. Cập nhật test và tài liệu owner/runbook nếu hành vi thay đổi.
4. Chạy kiểm tra cục bộ bằng phiên bản công cụ tương thích.
5. Mở pull request với mục đích, tác động và bằng chứng test.
6. Gửi review tới service owner và observability/on-call owner liên quan.
7. Xử lý góp ý, chạy lại CI.
8. Merge theo chính sách bảo vệ branch.
9. Triển khai artifact đã được kiểm tra.
10. Quan sát trạng thái reload và notification sau triển khai.
11. Ghi lại phiên bản đang chạy và phương án rollback.

Pull request nên mô tả thay đổi theo hành vi:

- Alert nào sẽ firing trong điều kiện nào?
- Người nhận có thay đổi không?
- Grouping hoặc inhibition có thay đổi không?
- Nội dung notification có thay đổi không?
- Có nguy cơ tăng page volume hoặc bỏ lỡ alert không?
- Những tình huống nào đã được kiểm thử?
- Cách rollback nếu notification đi sai hoặc rule không hoạt động?

Không merge một thay đổi routing chỉ vì YAML hợp lệ. Cần xác nhận người nhận, escalation policy và receiver tồn tại trong môi trường đích.

## 11. CODEOWNERS và phân quyền review

Các file cảnh báo ảnh hưởng trực tiếp tới người trực và độ tin cậy của dịch vụ. Nên dùng CODEOWNERS hoặc cơ chế tương đương để yêu cầu review từ người hiểu service và người quản lý nền tảng cảnh báo.

Ví dụ:

    /prometheus/rules/checkout/   @checkout-service-owners
    /alertmanager/                @observability-owners
    /alertmanager/templates/      @oncall-experience-owners

Tên nhóm trên là ví dụ. Repository thật cần dùng team hoặc account hợp lệ của tổ chức.

Có thể yêu cầu:

- Service owner review threshold, SLI và runbook.
- Observability owner review PromQL, labels, routing và inhibition.
- On-call owner review receiver, escalation và nội dung thông báo.
- Security owner review thay đổi liên quan đến secret hoặc dữ liệu nhạy cảm.

Không phải mọi thay đổi nhỏ cần nhiều nhóm phê duyệt. Hãy định nghĩa ownership theo file và rủi ro để review nhanh nhưng vẫn có người chịu trách nhiệm.

## 12. Tự động kiểm tra trong CI

CI nên kiểm tra cả cú pháp và hành vi dự kiến. Một pipeline tối thiểu có thể gồm:

1. Kiểm tra format và YAML parse.
2. Kiểm tra Prometheus rules bằng promtool.
3. Chạy unit tests cho alert rules.
4. Kiểm tra Alertmanager config bằng amtool.
5. Render template với fixture firing/resolved.
6. Kiểm tra route và receiver mapping theo test cases.
7. Kiểm tra secret scanning và policy.
8. Tạo artifact hoặc bundle có version để triển khai.

Các lệnh thường dùng:

    promtool check rules prometheus/rules/checkout/sli.yml
    promtool test rules prometheus/tests/checkout-alerts.test.yml
    amtool check-config alertmanager/alertmanager.yml

Dùng promtool và amtool tương thích với phiên bản Prometheus/Alertmanager đang chạy. Cú pháp và tính năng có thể khác giữa các phiên bản.

### Kiểm tra cú pháp chưa đủ

promtool check rules xác nhận cấu trúc và biểu thức có thể được phân tích, nhưng không chứng minh threshold đúng với SLO hoặc metric thực tế. amtool check-config kiểm tra cấu hình Alertmanager, nhưng không chứng minh route gửi tới đúng đội hoặc template tạo ra thông báo hữu ích.

Cần thêm kiểm thử hành vi:

- Input metric nào làm alert firing?
- Alert có firing đúng sau for không?
- Khi metric trở lại bình thường, alert có resolved không?
- Labels đầu ra có đúng service, team và severity không?
- Alert đi tới receiver nào?
- Route mặc định có nhận alert chưa phân loại không?
- Grouping có gom đúng phạm vi không?
- Inhibition có chặn đúng target và giữ lại alert độc lập không?
- Template có hiển thị firing và resolved riêng không?
- Trường tùy chọn bị thiếu có làm render lỗi không?

## 13. Unit test cho Prometheus alert rules

Prometheus hỗ trợ rule unit test thông qua file test và promtool test rules. Test có thể mô tả input series, thời điểm đánh giá và alert mong đợi.

Ví dụ cấu trúc test rút gọn:

    rule_files:
      - ../rules/checkout/sli.yml

    evaluation_interval: 1m

    tests:
      - name: checkout error ratio fires
        interval: 1m
        input_series:
          - series: 'http_requests_total{service="checkout",environment="production",code="200"}'
            values: '0+100x10'
          - series: 'http_requests_total{service="checkout",environment="production",code="500"}'
            values: '0+10x10'
        alert_rule_test:
          - eval_time: 10m
            alertname: CheckoutHighErrorRatio
            exp_alerts:
              - exp_labels:
                  service: checkout
                  team: checkout-oncall
                  environment: production
                  severity: page

Đây là ví dụ minh họa cần điều chỉnh theo biểu thức, metric schema và thời gian for thực tế. Dữ liệu test phải đủ để biểu thức có mẫu số hợp lệ và tạo đúng trạng thái tại eval_time.

Nên có cả positive và negative cases:

- Error ratio vượt threshold đủ lâu.
- Error ratio tăng ngắn hơn for.
- Traffic bằng không hoặc thiếu series.
- Chỉ một region bị ảnh hưởng.
- Label service hoặc environment không khớp.
- Metric hồi phục và alert resolved.
- Metric bị stale hoặc thiếu dữ liệu theo chính sách.

Unit test giúp phát hiện regression khi sửa biểu thức hoặc label, nhưng không thay thế integration test trên hệ thống monitoring.

## 14. Kiểm thử routing và notification templates

Routing cần test với một bộ alert fixture có labels đại diện. Ví dụ:

| Alert fixture | Labels chính | Receiver mong đợi |
|---|---|---|
| Checkout page | team=checkout-oncall, severity=page | checkout-pager |
| Checkout ticket | team=checkout-oncall, severity=ticket | checkout-chat hoặc ticket |
| Platform critical | team=platform-oncall, severity=page | platform-pager |
| Unknown team | team không có route riêng | default receiver |
| Production warning | environment=production, severity=warning | Receiver theo chính sách production |

Test phải kiểm tra cả route cụ thể và fallback. Nếu có continue, cần kiểm tra alert có đi tới nhiều receiver đúng ý định hay không.

Template test cần fixture cho:

- Một alert firing.
- Nhiều alert cùng group.
- Group có cả firing và resolved.
- Alert thiếu annotation tùy chọn.
- Alert có labels không giống nhau.
- Severity hoặc service không nằm trong CommonLabels.
- Chuỗi có ký tự đặc biệt hoặc nội dung dài.
- Nội dung phải được rút gọn trên push/SMS.

Có thể render template bằng test harness hoặc công cụ phù hợp với stack. Quan trọng là kiểm tra output đã render, không chỉ kiểm tra file template có cú pháp hợp lệ.

## 15. Kiểm tra secret và bảo mật repository

Alertmanager integrations có thể cần webhook URL, routing key, API token hoặc credential. Không commit giá trị bí mật trực tiếp vào Git, kể cả repository private.

Các nguyên tắc:

- Dùng secret manager hoặc secret injection của nền tảng triển khai.
- Cấu hình tham chiếu tới file secret hoặc biến môi trường theo cơ chế được hỗ trợ.
- Không ghi secret vào CI log hoặc output debug.
- Không đưa token vào annotation, labels hoặc notification templates.
- Quét secret trong pull request và lịch sử commit.
- Luân chuyển credential nếu bị lộ; xóa khỏi file mới không làm bí mật trong lịch sử biến mất.
- Hạn chế quyền đọc và sửa repository, pipeline và production secret.
- Dùng tài khoản integration có quyền tối thiểu cần thiết.

Notification cũng có thể chứa dữ liệu nội bộ. Template nên chỉ hiển thị thông tin cần để hành động và liên kết tới hệ thống có xác thực. Không đưa user data, payload giao dịch hoặc thông tin nhạy cảm vào chat room rộng.

## 16. Triển khai an toàn và kiểm tra reload

Một cấu hình đã merge vẫn chưa chắc đang chạy. Pipeline cần triển khai đúng artifact đã qua CI và xác nhận hệ thống đã nạp phiên bản đó.

Quy trình triển khai tham khảo:

1. Build bundle cấu hình từ commit đã được duyệt.
2. Gắn commit SHA hoặc version vào artifact.
3. Kiểm tra artifact cuối cùng, gồm cả overlay theo môi trường.
4. Triển khai vào staging hoặc môi trường canary.
5. Xác nhận Prometheus và Alertmanager nạp cấu hình thành công.
6. Kiểm tra trạng thái rule, route và receiver.
7. Gửi synthetic alert hoặc chạy test integration.
8. Mở rộng triển khai production theo kế hoạch.
9. Theo dõi lỗi reload, alert delivery và page volume.
10. Ghi lại version đang chạy.

Không thay trực tiếp file cấu hình production bằng bản chưa kiểm tra. Nên dùng cơ chế rollout có thể xác định phiên bản, có kiểm tra health và có đường quay lại.

### Reload và trạng thái hệ thống

Prometheus và Alertmanager có cơ chế reload cấu hình, nhưng cách kích hoạt phụ thuộc deployment và phiên bản. Pipeline phải xác nhận reload thành công qua log, endpoint hoặc trạng thái phù hợp của nền tảng. Không coi lệnh gửi reload thành công là bằng chứng cấu hình mới đã hoạt động đúng.

Nếu reload thất bại, giữ cấu hình đang chạy theo hành vi an toàn của hệ thống, phát cảnh báo về config deployment và dừng rollout tiếp theo. Không tiếp tục triển khai các thành phần phụ thuộc vào một cấu hình chưa được nạp.

## 17. Configuration drift và GitOps

Configuration drift xảy ra khi cấu hình đang chạy khác với cấu hình trong repository. Điều này có thể do sửa tay trên máy chủ, pipeline triển khai một artifact cũ hoặc môi trường không được đồng bộ.

Các cách giảm drift:

- Chỉ cho pipeline hoặc controller được quyền cập nhật cấu hình production.
- Hạn chế quyền chỉnh sửa trực tiếp trên máy chủ.
- Gắn version/commit SHA vào artifact hoặc metadata triển khai.
- Định kỳ so sánh cấu hình mong muốn với cấu hình thực tế.
- Ghi audit log cho reload và thay đổi.
- Cảnh báo khi cấu hình thực tế không khớp repository.
- Có quy trình emergency change và backport thay đổi khẩn cấp về Git.

GitOps có thể giúp controller liên tục đối chiếu trạng thái mong muốn và trạng thái thực tế. Tuy nhiên, cần kiểm soát nguồn dữ liệu, quyền ghi và cách xử lý thay đổi thủ công. Nếu một người sửa trực tiếp trong cluster, controller có thể ghi đè thay đổi hoặc tự đồng bộ lại; đội vận hành phải hiểu hành vi này trước khi sử dụng.

## 18. Rollback khi rule hoặc route gây sự cố

Một thay đổi cảnh báo có thể gây page storm, bỏ lỡ alert hoặc gửi notification tới sai đội. Rollback cần nhanh và có thể truy vết.

Quy trình:

1. Xác định phiên bản cấu hình ngay trước thay đổi gây lỗi.
2. Kiểm tra rollback không làm mất các sửa lỗi khẩn cấp khác đã merge sau đó.
3. Revert commit hoặc triển khai artifact version trước theo quy trình.
4. Xác nhận Prometheus và Alertmanager đã nạp cấu hình cũ.
5. Kiểm tra alert firing, receiver, template và delivery.
6. Thông báo cho owner và incident commander nếu sự cố notification đã ảnh hưởng phản ứng.
7. Tạo follow-up để sửa nguyên nhân trong branch mới và bổ sung test còn thiếu.

Không sửa trực tiếp production để chữa page storm rồi bỏ quên repository. Nếu emergency change bắt buộc, ghi lại thay đổi, người thực hiện, lý do và thời hạn; sau đó đồng bộ về Git để tránh drift.

## 19. Pull request checklist

Một pull request cho alert-as-code nên trả lời được các câu hỏi sau:

- [ ] Mục tiêu vận hành và alert/service bị ảnh hưởng được mô tả rõ.
- [ ] Threshold, range window và for có căn cứ từ SLI/SLO hoặc baseline.
- [ ] Labels có schema ổn định và đúng owner.
- [ ] Annotations có summary, description, runbook và dashboard phù hợp.
- [ ] Route cụ thể và default receiver đã được kiểm tra.
- [ ] Grouping và inhibition có positive/negative cases.
- [ ] Template đã render với firing, resolved và group nhiều alert.
- [ ] Không commit secret hoặc dữ liệu nhạy cảm.
- [ ] promtool check rules đã chạy.
- [ ] promtool test rules đã chạy nếu có alert rule thay đổi.
- [ ] amtool check-config đã chạy khi Alertmanager config thay đổi.
- [ ] CI kiểm tra artifact cuối cùng theo môi trường.
- [ ] Service owner và observability/on-call owner đã review.
- [ ] Kế hoạch triển khai, xác nhận và rollback được nêu rõ.

Checklist là trợ giúp review, không thay thế hiểu biết về service. Nếu một mục không áp dụng, hãy ghi rõ lý do thay vì đánh dấu qua loa.

## 20. Đo chất lượng quy trình alerts-as-code

Có thể theo dõi các chỉ số để biết quy trình có thực sự cải thiện độ tin cậy:

- Tỷ lệ alert rules có owner, runbook và dashboard hợp lệ.
- Tỷ lệ thay đổi cấu hình có test và review.
- Số lỗi cấu hình bị CI phát hiện trước production.
- Số lần reload hoặc rollout thất bại.
- Số route gửi sai receiver.
- Số notification template render lỗi hoặc thiếu ngữ cảnh.
- Số page không hành động được sau thay đổi.
- Thời gian từ pull request tới production.
- Số lần drift giữa Git và cấu hình đang chạy.
- Thời gian rollback khi thay đổi gây sự cố.

Không tối ưu chỉ theo số lượng pull request hoặc thời gian merge. Mục tiêu là cấu hình dễ hiểu, có thể kiểm tra, được triển khai nhất quán và giúp người trực phản ứng đúng.

## 21. Những sai lầm thường gặp

- **Chỉ lưu YAML vào Git mà không có CI.** Lỗi cú pháp và regression chỉ xuất hiện khi reload production.
- **Sửa cấu hình trực tiếp trên server.** Repository không còn phản ánh trạng thái thực tế.
- **Gộp rules, routes và templates vào một file lớn.** Review khó xác định phạm vi tác động.
- **Không kiểm tra thứ tự route.** Route rộng có thể nhận alert trước route cụ thể.
- **Không có default receiver.** Alert chưa phân loại có thể không tới nơi cần thiết.
- **Đổi label mà không cập nhật routing.** Alert vẫn firing nhưng bị gửi sai đội.
- **Chỉ test PromQL syntax.** Threshold, labels và người nhận vẫn có thể sai.
- **Không test resolved notification.** Template chỉ hoạt động khi firing.
- **Dùng CommonLabels như thể mọi alert trong group giống nhau.** Thông tin riêng của từng alert có thể bị mất.
- **Commit webhook token hoặc routing key.** Bí mật tồn tại trong lịch sử Git và log CI.
- **Triển khai artifact khác với artifact đã test.** Kết quả CI không đại diện cấu hình thực tế.
- **Không có rollback versioned.** Khi page storm xảy ra, đội không biết quay về bản nào.
- **Không đồng bộ emergency change về Git.** Drift tiếp tục tồn tại sau khi xử lý khẩn cấp.

## 22. Tự kiểm tra

1. Prometheus alert rules và Alertmanager routes khác nhau ở trách nhiệm nào?
2. Vì sao labels có thể ảnh hưởng fingerprint và routing?
3. Annotations nên chứa những thông tin nào để người trực hành động?
4. Route cụ thể nên được đặt ở đâu so với route rộng, và continue dùng khi nào?
5. group_interval và repeat_interval khác nhau như thế nào?
6. Vì sao template phải xử lý riêng firing và resolved alerts?
7. promtool check rules, promtool test rules và amtool check-config kiểm tra những gì?
8. Vì sao kiểm tra cú pháp chưa đủ để chứng minh route gửi đúng người?
9. Làm thế nào bảo vệ routing key và webhook credential?
10. Configuration drift là gì và có thể phát hiện bằng cách nào?
11. Cần xác nhận những gì sau khi triển khai cấu hình?
12. Quy trình rollback cần bảo đảm điều gì?

**Gợi ý trả lời:** Prometheus rules phát hiện điều kiện; Alertmanager route chọn receiver và quản lý grouping, inhibition, notification. Labels định danh alert và tham gia routing nên thay đổi có thể tạo fingerprint mới hoặc chuyển người nhận. Annotations nên có summary, impact, giá trị/ngưỡng, owner, runbook và dashboard. Route cụ thể thường đặt trước route rộng; continue cho phép xét tiếp các route phù hợp theo thiết kế. group_interval điều khiển notification cập nhật của group, repeat_interval nhắc lại group còn firing. Template phải phân biệt alert đang firing và resolved, đồng thời hiển thị từng alert khi group có nhiều trạng thái. promtool check rules kiểm tra rule; promtool test rules chạy test hành vi; amtool check-config kiểm tra Alertmanager config. Route đúng cần test với labels và receiver thực tế. Secret phải được inject từ secret manager hoặc cơ chế bảo vệ, không commit vào Git. Drift là khác biệt giữa cấu hình mong muốn và cấu hình đang chạy; có thể phát hiện bằng version metadata, audit và so sánh định kỳ. Sau triển khai cần xác nhận reload, rules, route, receiver và notification delivery. Rollback cần quay lại artifact đã biết, xác nhận hệ thống đã nạp và kiểm tra delivery sau rollback.

Quản lý quy tắc, định tuyến và mẫu thông báo trong kiểm soát phiên bản tạo ra một chuỗi thay đổi có thể review và tái hiện. Khi rule có owner, route có fallback, template được kiểm thử, secret được bảo vệ và artifact triển khai được gắn version, đội vận hành có thể thay đổi hệ thống cảnh báo một cách có kiểm soát và khôi phục nhanh khi hành vi không như mong đợi.
