# Quản lý cấu hình cảnh báo Grafana bằng mã

Khi số lượng dịch vụ, dashboard và đội trực tăng lên, chỉnh sửa cảnh báo trực tiếp trên giao diện Grafana dễ tạo ra cấu hình không đồng nhất giữa môi trường. Một rule có thể tồn tại ở production nhưng thiếu ở staging; contact point có thể trỏ tới kênh cũ; notification policy có thể bị thay đổi mà không ai biết ai đã sửa. Khi cần khôi phục hoặc dựng lại một stack, các thay đổi chỉ nằm trong giao diện cũng khó kiểm tra và tái tạo.

Quản lý cảnh báo bằng mã (alerting as code) đưa các tài nguyên cảnh báo vào file cấu hình hoặc mã hạ tầng, lưu trong version control và triển khai qua quy trình có kiểm soát. Cách làm này giúp review thay đổi, so sánh giữa môi trường, kiểm tra trước khi phát hành, tái tạo cấu hình và truy vết lịch sử. Tuy nhiên, chỉ lưu YAML vào Git chưa đủ: cần quản lý UID, datasource, folder, contact point, notification policy, secret, quyền truy cập và quy trình kiểm tra drift.

Bài học thuộc chương **Grafana và đám mây** của module **DEVOPS_ALERTING_STRATEGY**. Module hướng dẫn thiết kế cảnh báo vận hành có thể hành động từ tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng; đặt ngưỡng, giảm nhiễu bằng grouping và inhibition, định tuyến tới đội trực, xây runbook và kiểm thử đường truyền cảnh báo. Quản lý cấu hình Grafana bằng mã giúp những quy tắc đó có thể review, triển khai nhất quán và duy trì lâu dài.

## 1. Alerting as code là gì?

Alerting as code là cách định nghĩa và quản lý tài nguyên cảnh báo bằng các file có thể kiểm soát phiên bản hoặc bằng mã hạ tầng. Thay vì chỉnh sửa thủ công từng rule trên UI, đội vận hành khai báo trạng thái mong muốn, review thay đổi, rồi triển khai qua công cụ phù hợp.

Các tài nguyên thường cần quản lý gồm:

| Tài nguyên | Vai trò |
|---|---|
| Alert rules | Truy vấn metric/log, điều kiện, thời gian duy trì và nhãn cảnh báo |
| Rule groups | Gom các rule cần đánh giá theo cùng chu kỳ và phạm vi |
| Folders | Tổ chức rule và quyền truy cập theo service hoặc đội |
| Contact points | Định nghĩa nơi gửi notification như email, Slack, PagerDuty hoặc webhook |
| Notification policies | Định tuyến alert theo label, group và receiver |
| Notification templates | Chuẩn hóa nội dung thông báo |
| Mute timings / time intervals | Quy định thời gian tạm ngừng hoặc giới hạn gửi thông báo |
| Data sources | Xác định nguồn dữ liệu và UID mà rule truy vấn |
| Permissions / teams | Kiểm soát ai có thể xem hoặc sửa tài nguyên |

Grafana Unified Alerting cung cấp mô hình chung cho alert rules, contact points và notification policies. Có thể quản lý các tài nguyên này qua provisioning file, HTTP API hoặc Terraform provider cho Grafana. Chọn một cơ chế làm nguồn quản lý chính cho từng loại tài nguyên để tránh nhiều hệ thống cùng ghi đè cấu hình.

## 2. Chọn cơ chế quản lý phù hợp

### 2.1. File provisioning

Grafana hỗ trợ provisioning tài nguyên alerting bằng YAML trong thư mục provisioning của instance, thường là thư mục alerting bên dưới cấu hình provisioning, ví dụ:

~~~text
/etc/grafana/provisioning/alerting/
~~~

File provisioning phù hợp khi đội muốn đóng gói cấu hình cùng quá trình triển khai Grafana hoặc quản lý cấu hình theo môi trường bằng Git và hệ thống cấu hình máy chủ.

Ưu điểm:

- Dễ review diff và lưu lịch sử thay đổi.
- Có thể dựng lại tài nguyên khi tạo instance mới.
- Phù hợp với cấu hình tương đối ổn định, được triển khai cùng Grafana.
- Hỗ trợ khai báo nhiều tài nguyên trong các file tách theo mục đích.

Giới hạn:

- Cần hiểu schema provisioning của phiên bản Grafana đang chạy.
- Một số trường cấu hình phức tạp, đặc biệt phần query model, có thể khó đọc trong YAML.
- Cần quy định rõ cách xử lý thay đổi qua UI và cách cập nhật file.
- Một số tài nguyên hoặc tính năng có khác biệt giữa phiên bản, edition và Grafana Cloud.

### 2.2. HTTP API

Grafana Alerting HTTP API cho phép tạo, đọc, cập nhật và xóa các tài nguyên alerting. API phù hợp khi pipeline cần triển khai có điều kiện, đồng bộ nhiều workspace hoặc tích hợp với hệ thống tự động hóa hiện có.

Ưu điểm:

- Có thể xây pipeline triển khai theo từng bước.
- Dễ đọc lại trạng thái sau khi áp dụng.
- Có thể kiểm tra kết quả bằng API và thực hiện reconcile.
- Hữu ích khi cần đồng bộ tài nguyên giữa nhiều Grafana organization hoặc stack.

Giới hạn:

- Cần quản lý token, quyền và phiên bản API.
- Phải xử lý lỗi một phần, retry, rate limit và tính lặp an toàn.
- Cần kiểm tra schema của endpoint đúng với phiên bản Grafana.
- Nếu pipeline chỉ gửi lệnh ghi mà không đọc lại trạng thái, drift vẫn có thể tồn tại.

### 2.3. Terraform provider

Terraform provider cho Grafana cho phép mô tả tài nguyên bằng HCL và quản lý vòng đời qua state. Có thể dùng các resource tương ứng cho folder, rule group, contact point, notification policy, template và mute timing tùy phiên bản provider.

Ưu điểm:

- Có plan để review thay đổi trước apply.
- Quản lý phụ thuộc và thứ tự tài nguyên.
- Dễ tích hợp với quy trình IaC hiện có.
- Có thể quản lý nhiều stack hoặc organization bằng provider alias.

Giới hạn:

- State cần được lưu an toàn và khóa khi chạy đồng thời.
- Resource/schema phụ thuộc phiên bản provider.
- Một số trường nhạy cảm hoặc không được API trả lại có thể cần xử lý riêng.
- Import tài nguyên có sẵn và xử lý drift cần quy trình rõ.

### 2.4. Chọn một nguồn sự thật

| Tình huống | Cách phù hợp để cân nhắc |
|---|---|
| Grafana self-hosted, cấu hình triển khai cùng máy chủ | File provisioning |
| Hạ tầng đã dùng Terraform để quản lý dịch vụ | Terraform provider |
| Cần đồng bộ qua API hoặc triển khai theo workflow riêng | HTTP API |
| Có nhiều workspace và nhiều nhóm sở hữu | Terraform hoặc API pipeline có kiểm tra trạng thái |

Không nên để cùng một alert rule vừa được Terraform quản lý vừa được sửa thủ công trên UI hoặc đồng thời ghi bởi một job provisioning khác. Chọn nguồn sự thật, xác định chủ sở hữu và ghi rõ cách thay đổi được đưa trở lại repository.

## 3. Tổ chức repository cấu hình

Một cấu trúc dễ review có thể chia theo service và môi trường:

~~~text
observability/
  grafana/
    alerting/
      checkout/
        rules.yml
        contact-points.yml
        notification-policies.yml
        templates.yml
      platform/
        rules.yml
        notification-policies.yml
      shared/
        mute-timings.yml
    environments/
      staging/
        values.yml
      production/
        values.yml
    README.md
~~~

Đây là ví dụ tổ chức repository, không phải cấu trúc thư mục bắt buộc của Grafana. Pipeline có thể ghép hoặc render các file theo môi trường rồi đưa vào đúng cơ chế provisioning/API/Terraform.

Nguyên tắc tổ chức:

- Tách tài nguyên theo service hoặc domain sở hữu.
- Tách giá trị khác nhau giữa staging và production.
- Dùng chung template hoặc quy ước label khi có thể.
- Tránh sao chép toàn bộ cấu hình giữa môi trường rồi sửa thủ công.
- Đặt tên file và tài nguyên theo quy ước ổn định.
- Ghi rõ owner, mục đích và runbook của từng nhóm cảnh báo.
- Không lưu token, mật khẩu, webhook secret hoặc credential dạng rõ trong Git.

Ví dụ metadata cần thống nhất:

| Trường | Quy ước ví dụ | Mục đích |
|---|---|---|
| service | checkout | Định danh dịch vụ |
| team | payments-platform | Đội sở hữu |
| environment | production | Môi trường |
| severity | warning / critical | Mức độ xử lý |
| runbook_url | URL runbook thật | Hướng dẫn người trực |
| dashboard_uid | UID dashboard | Ngữ cảnh điều tra |

Dùng label có giá trị ổn định và giới hạn cardinality. Không gắn ID giao dịch, email người dùng hoặc dữ liệu thay đổi liên tục vào label của alert.

## 4. Định nghĩa alert rule bằng provisioning

Một alert rule thường cần query, điều kiện, thời gian duy trì, folder, rule group, datasource, nhãn và annotation. Các trường cụ thể có thể thay đổi theo phiên bản Grafana; cần đối chiếu schema chính thức của phiên bản đang triển khai.

Ví dụ cấu trúc rút gọn minh họa cho file provisioning alert rules:

~~~yaml
apiVersion: 1

groups:
  - orgId: 1
    name: checkout-slo
    folder: Checkout
    interval: 1m
    rules:
      - uid: checkout-high-error-rate
        title: Checkout error rate is high
        condition: C
        for: 5m
        noDataState: NoData
        execErrState: Error
        labels:
          service: checkout
          team: payments-platform
          environment: production
          severity: critical
        annotations:
          summary: Checkout error rate is above the SLO threshold
          description: Investigate failed requests and payment dependencies.
          runbook_url: https://runbooks.example.invalid/checkout/errors
        data:
          - refId: A
            datasourceUid: prometheus-main
            relativeTimeRange:
              from: 600
              to: 0
            model:
              datasource:
                type: prometheus
                uid: prometheus-main
              expr: |
                sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
                /
                sum(rate(http_requests_total{service="checkout"}[5m]))
              instant: true
              refId: A
          - refId: C
            datasourceUid: __expr__
            model:
              type: threshold
              expression: A
              conditions:
                - evaluator:
                    type: gt
                    params: [0.02]
                  operator:
                    type: and
                  query:
                    params: [A]
                  reducer:
                    type: last
                    params: []
                  type: query
              refId: C
~~~

Ví dụ này minh họa các thành phần chính; query model và biểu thức điều kiện cần được điều chỉnh theo phiên bản Grafana, datasource và cách rule được tạo. Không sao chép nguyên một model JSON từ môi trường khác mà chưa xác nhận datasource UID, query type và expression ref.

Một số quyết định quan trọng khi viết rule:

- **UID:** đặt UID ổn định để cập nhật cùng một rule qua các lần triển khai.
- **Folder và rule group:** tổ chức theo quyền sở hữu và chu kỳ đánh giá.
- **for:** yêu cầu điều kiện tồn tại đủ lâu trước khi alert chuyển sang firing.
- **noDataState:** quyết định cách xử lý khi không có dữ liệu; không mặc định coi NoData là OK.
- **execErrState:** xác định trạng thái khi query thực thi lỗi.
- **labels:** phục vụ routing, grouping và lọc.
- **annotations:** cung cấp tóm tắt, mô tả, dashboard và runbook.
- **Datasource UID:** cần ổn định và tồn tại trong môi trường đích.

Chú ý metric ví dụ phải có mẫu số khác 0. Trong production, bổ sung xử lý khi không có request hoặc khi series không tồn tại; nếu không, biểu thức có thể trả NoData hoặc giá trị không mong muốn.

## 5. Quản lý contact point bằng mã

Contact point xác định nơi gửi notification. Tên contact point được notification policy tham chiếu, do đó cần ổn định và có quy ước đặt tên.

Ví dụ cấu trúc provisioning rút gọn:

~~~yaml
apiVersion: 1

contactPoints:
  - orgId: 1
    name: payments-oncall
    receivers:
      - uid: payments-oncall-webhook
        type: webhook
        settings:
          url: https://notify.example.invalid/grafana
          httpMethod: POST
        disableResolveMessage: false
~~~

URL trên chỉ là địa chỉ minh họa. Khi triển khai thật, endpoint phải là webhook được phê duyệt và credential cần được quản lý bằng cơ chế secret phù hợp. Không commit webhook token, mật khẩu SMTP hoặc API key vào file.

Các nguyên tắc:

- Tách contact point theo đội hoặc mục đích nhận.
- Kiểm tra receiver type và các trường settings theo phiên bản Grafana.
- Dùng UID ổn định cho receiver nếu cơ chế quản lý yêu cầu.
- Kiểm tra cả thông báo firing và resolved.
- Xác minh người nhận có thể truy cập kênh và có lịch trực phù hợp.
- Có kiểm thử end-to-end để chứng minh notification thực sự tới đích.

Contact point tồn tại chưa chứng minh đường truyền hoạt động. Cần gửi một alert thử nghiệm có kiểm soát và xác nhận người nhận nhận được nội dung hữu ích.

## 6. Định tuyến bằng notification policies

Notification policy quyết định alert đi tới contact point nào dựa trên label và cấu trúc route. Nên tổ chức theo service, team, environment và severity.

Ví dụ cấu trúc policy minh họa:

~~~yaml
apiVersion: 1

policies:
  - orgId: 1
    receiver: platform-default
    group_by:
      - grafana_folder
      - alertname
      - service
    group_wait: 30s
    group_interval: 5m
    repeat_interval: 4h
    routes:
      - receiver: payments-oncall
        object_matchers:
          - ["team", "=", "payments-platform"]
          - ["severity", "=", "critical"]
        continue: false
~~~

Cấu trúc route và matcher cần được xác nhận theo schema Grafana đang sử dụng. Mỗi alert cần có label đủ để route; nếu thiếu label team hoặc severity, alert có thể rơi về receiver mặc định.

Khi thiết kế policy:

1. Xác định receiver mặc định để không làm thất lạc alert.
2. Tạo route cụ thể cho đội sở hữu và mức độ nghiêm trọng.
3. Chọn group_by để gom cảnh báo cùng sự cố mà vẫn giữ khác biệt về service/region.
4. Đặt group_wait và group_interval phù hợp với tốc độ sự cố.
5. Đặt repeat_interval để nhắc lại khi alert còn firing, tránh nhắc quá dày.
6. Xem xét thứ tự route và hành vi continue.
7. Kiểm thử trường hợp label thiếu, label sai và không khớp route.

Đừng group tất cả chỉ theo alertname nếu nhiều service cùng dùng một rule name. Cũng không group quá chi tiết theo instance nếu điều đó tạo một notification cho từng replica.

## 7. Template và mute timing

### 7.1. Template thông báo

Template giúp chuẩn hóa nội dung giữa các contact point. Nội dung nên trả lời nhanh:

- Dịch vụ và môi trường nào đang gặp vấn đề?
- Điều kiện nào đã kích hoạt?
- Mức độ và thời gian bắt đầu?
- Phạm vi ảnh hưởng hoặc tín hiệu liên quan?
- Người nhận cần làm gì trước tiên?
- Dashboard và runbook ở đâu?

Ví dụ nội dung template minh họa:

~~~text
{{ define "ops.alert.title" }}
[{{ .Status | toUpper }}] {{ .CommonLabels.alertname }}
{{ end }}

{{ define "ops.alert.message" }}
Service: {{ .CommonLabels.service }}
Environment: {{ .CommonLabels.environment }}
Severity: {{ .CommonLabels.severity }}

{{ range .Alerts }}
Summary: {{ .Annotations.summary }}
Description: {{ .Annotations.description }}
Runbook: {{ .Annotations.runbook_url }}
{{ end }}
{{ end }}
~~~

Template function và object có thể khác theo context của Grafana notification template. Kiểm tra bằng template preview hoặc gửi notification thử trước khi dùng trong production. Tránh giả định mọi alert đều có cùng label hoặc annotation; dùng giá trị mặc định khi trường có thể vắng mặt.

### 7.2. Mute timing và time interval

Mute timing dùng để xác định các khoảng thời gian notification bị mute theo cấu hình. Có thể dùng cho cửa sổ bảo trì đã được phê duyệt hoặc các giai đoạn vận hành có lịch rõ ràng.

Không dùng mute timing như cách tắt cảnh báo tùy tiện. Với mỗi lịch mute:

- Xác định timezone.
- Ghi mục đích, service và người sở hữu.
- Giới hạn phạm vi policy chịu ảnh hưởng.
- Có thời điểm bắt đầu/kết thúc rõ ràng.
- Giữ các cảnh báo quan trọng khác nếu chúng không thuộc phạm vi bảo trì.
- Kiểm tra sau khi kết thúc để bảo đảm notification hoạt động trở lại.

Nếu dùng silence cho một sự cố cụ thể, cần quản lý riêng thời hạn, matcher và lý do. Mute timing theo lịch và silence theo sự kiện là hai cơ chế khác nhau; chọn đúng cơ chế cho nhu cầu.

## 8. Quản lý secret và phân quyền

Cấu hình bằng mã không có nghĩa mọi giá trị đều được lưu trong repository. Contact point có thể chứa webhook URL, SMTP password, token hoặc credential của dịch vụ bên ngoài.

Quy tắc bảo vệ:

- Không commit secret dạng rõ vào Git, kể cả repository private.
- Dùng secret manager, CI/CD secret store hoặc cơ chế secure field được Grafana hỗ trợ.
- Phân biệt cấu hình không nhạy cảm với giá trị bí mật.
- Hạn chế token triển khai theo quyền tối thiểu cần thiết.
- Tách credential giữa staging và production.
- Luân chuyển token và thu hồi credential cũ khi thay đổi đội hoặc endpoint.
- Không in token hoặc nội dung secure field vào log pipeline.
- Kiểm soát ai được xem plan, state và artifact có thể chứa thông tin nhạy cảm.

Với Terraform, bảo vệ state backend và quyền đọc state vì state có thể chứa dữ liệu nhạy cảm. Với API, dùng service account hoặc token có quyền đúng phạm vi. Với file provisioning, đưa secret vào qua cơ chế an toàn được hỗ trợ bởi môi trường triển khai và kiểm tra kỹ hành vi biến môi trường của phiên bản Grafana.

Phân quyền cũng cần xét tới người có thể sửa rule và policy trên UI. Nếu người dùng có quyền chỉnh sửa trực tiếp, cần có quy trình đưa thay đổi đó trở lại Git hoặc hạn chế quyền để tránh drift ngoài kiểm soát.

## 9. Quy trình CI/CD cho alerting as code

Một pipeline nên kiểm tra cấu hình trước khi áp dụng vào môi trường thật.

### 9.1. Kiểm tra tĩnh

- Parse YAML/HCL để phát hiện lỗi cú pháp.
- Kiểm tra schema theo phiên bản Grafana hoặc provider.
- Kiểm tra UID bị trùng trong phạm vi organization.
- Kiểm tra folder, datasource UID và receiver được tham chiếu có tồn tại.
- Kiểm tra label bắt buộc như service, team, environment và severity.
- Kiểm tra annotation có summary, description và runbook.
- Quét secret để ngăn credential bị commit.
- Kiểm tra matcher và route có thể bao phủ alert dự kiến.

Parse YAML thành công chỉ chứng minh cú pháp, không chứng minh Grafana chấp nhận cấu hình hay rule hoạt động đúng.

### 9.2. Review và kiểm thử

Mỗi thay đổi nên có pull request với:

- Lý do thay đổi và dịch vụ chịu ảnh hưởng.
- Diff của rule, contact point và policy.
- Người sở hữu service và đội nhận cảnh báo.
- Tác động dự kiến đến notification volume.
- Kết quả kiểm thử rule hoặc query.
- Kế hoạch triển khai và rollback.

Kiểm thử query trong datasource phù hợp; kiểm tra trạng thái NoData/Error; kiểm tra rule transition từ Normal sang Pending và Firing; kiểm tra route với các bộ label đại diện; preview template và gửi test notification.

### 9.3. Triển khai theo môi trường

Có thể dùng chuỗi triển khai:

1. Validate cấu hình và secret reference.
2. Deploy vào staging hoặc workspace thử nghiệm.
3. Đọc lại tài nguyên qua API/UI và so sánh với trạng thái mong muốn.
4. Gửi alert thử tới contact point thử nghiệm.
5. Xác minh grouping, routing, template và resolve notification.
6. Phê duyệt thay đổi production.
7. Deploy production theo batch phù hợp.
8. Đọc lại trạng thái, kiểm tra lỗi provisioning và theo dõi notification đầu tiên.

Staging cần có datasource và label gần production để kiểm thử có ý nghĩa. Nếu dữ liệu staging không đại diện, một rule chạy tốt ở staging vẫn có thể lỗi ở production.

## 10. Quản lý drift và thay đổi qua UI

Drift xảy ra khi trạng thái thực tế trên Grafana khác với cấu hình trong repository. Nguyên nhân thường gặp:

- Người dùng sửa rule hoặc policy trực tiếp trên UI.
- Pipeline triển khai thất bại giữa chừng.
- Một tài nguyên được tạo thủ công ngoài nguồn quản lý.
- Provider hoặc schema thay đổi sau khi nâng cấp.
- Secret hoặc datasource UID khác giữa môi trường.
- Tài nguyên bị xóa hoặc đổi tên ngoài kế hoạch.

Cách kiểm soát:

- Định kỳ export hoặc đọc tài nguyên từ API để so sánh.
- Với Terraform, review plan và state trước apply.
- Với file provisioning, kiểm tra log provisioning và đọc lại tài nguyên sau reload/restart theo cơ chế của phiên bản.
- Ghi nhận tài nguyên ngoài repository và quyết định import, quản lý hoặc loại bỏ.
- Có owner cho mỗi nhóm tài nguyên.
- Thống nhất quy trình emergency change: có thể sửa nhanh khi cần ứng cứu, nhưng phải đưa thay đổi đã được chấp nhận trở lại repository ngay sau đó.

Không tự động xóa mọi tài nguyên không có trong Git khi chưa hiểu nguồn gốc và mức độ sử dụng. Reconcile cần có review, phạm vi và kế hoạch tránh xóa nhầm contact point hoặc policy đang phục vụ đội trực.

## 11. Kiểm thử đường truyền cảnh báo

Quản lý cấu hình tốt vẫn chưa đủ nếu alert không đến đúng người. Hãy kiểm thử toàn bộ chuỗi:

    Metric / Log
        |
        v
    Alert rule evaluation
        |
        v
    Pending -> Firing
        |
        v
    Notification policy
        |
        v
    Contact point
        |
        v
    On-call / Team channel
        |
        v
    Acknowledge and action

Với mỗi lần thay đổi, xác nhận:

- Rule được load và query chạy thành công.
- Điều kiện firing được kích hoạt trong môi trường thử nghiệm.
- Label dẫn tới đúng route.
- Contact point nhận được payload.
- Template hiển thị đủ thông tin và link hợp lệ.
- Resolve notification được gửi khi alert trở lại Normal.
- Grouping và repeat interval hoạt động như mong muốn.
- Alert không bị mute hoặc silence ngoài dự kiến.

Có thể dùng test alert hoặc rule thử nghiệm với label riêng, receiver thử nghiệm và thời hạn tự dọn. Không tạo cảnh báo giả trên contact point production có thể đánh thức đội trực nếu chưa có kế hoạch kiểm thử rõ ràng.

## 12. Ví dụ workflow thay đổi một alert rule

Giả sử đội Payments muốn đổi ngưỡng cảnh báo error rate của checkout từ 2% lên 3% sau khi đã xác nhận baseline mới và cập nhật SLO policy.

Quy trình đề xuất:

1. Sửa rule trong repository, ghi rõ lý do và phạm vi.
2. Kiểm tra query, mẫu số, label và thời gian duy trì.
3. Chạy validate và review diff.
4. Deploy staging, tạo tình huống kiểm thử vượt 3% và xác nhận alert chuyển Pending/Firing đúng thời điểm.
5. Kiểm tra notification tới receiver thử nghiệm, nội dung và runbook.
6. Đưa PR qua review của service owner và đội trực.
7. Deploy production.
8. Đọc lại rule qua Grafana API, xác nhận UID và cấu hình đúng.
9. Theo dõi error rate, alert volume và tác động tới phát hiện sự cố.
10. Nếu rule tạo false negative hoặc notification bất thường, rollback về commit trước và điều tra.

Không đổi ngưỡng chỉ để giảm số lần page. Xác nhận lại SLO, traffic, số request trong mẫu và tác động người dùng. Với tỷ lệ lỗi, một mẫu số nhỏ có thể làm tỷ lệ dao động lớn; cân nhắc điều kiện số request tối thiểu hoặc kết hợp burn rate theo cửa sổ phù hợp.

## 13. Checklist trước khi merge và deploy

- [ ] Xác định rõ nguồn sự thật: provisioning, API hay Terraform.
- [ ] UID của rule và receiver ổn định, không trùng.
- [ ] Folder, rule group và datasource UID tồn tại ở môi trường đích.
- [ ] Query và expression được kiểm thử với dữ liệu đại diện.
- [ ] noDataState và execErrState được chọn có chủ đích.
- [ ] Labels đủ để route, group và phân loại severity.
- [ ] Annotation có summary, mô tả, dashboard và runbook.
- [ ] Contact point không chứa secret dạng rõ trong repository.
- [ ] Notification policy có receiver mặc định và route cụ thể.
- [ ] Grouping, repeat interval, mute timing và silence được kiểm tra.
- [ ] Quyền service account/token và secret store ở mức tối thiểu.
- [ ] CI kiểm tra cú pháp, schema, secret và tham chiếu.
- [ ] Staging đã xác minh firing, routing, template và resolve.
- [ ] Production có kế hoạch rollout, đọc lại trạng thái và rollback.
- [ ] Có cách phát hiện và xử lý drift ngoài repository.

## 14. Những sai lầm thường gặp

**Chỉ lưu file YAML vào Git rồi coi như đã quản lý bằng mã.** Cần pipeline triển khai, kiểm tra trạng thái thực tế và quy trình xử lý drift.

**Không giữ UID ổn định.** Thay UID có thể khiến hệ thống coi tài nguyên là đối tượng mới, gây trùng lặp hoặc mất liên kết. Dùng UID có quy ước và kiểm tra khi import.

**Sao chép query model giữa các môi trường.** Datasource UID, query type hoặc expression có thể khác. Tham số hóa theo môi trường và xác minh query thực tế.

**Để secret trong file.** Credential có thể bị lộ qua lịch sử Git, artifact hoặc log. Dùng secret manager và quyền tối thiểu.

**Chỉ kiểm tra rule mà quên notification policy.** Rule firing nhưng route sai hoặc receiver không hoạt động vẫn làm cảnh báo thất bại. Kiểm thử end-to-end.

**Sửa UI mà không đưa thay đổi về repository.** Lần provisioning hoặc apply sau có thể ghi đè. Ghi nhận emergency change và reconcile sớm.

**Group quá rộng hoặc mute quá lâu.** Cảnh báo của service hoặc region khác có thể bị che. Giới hạn matcher và thời hạn, kiểm tra lại sau bảo trì.

**Không đọc lại sau triển khai.** Pipeline báo thành công chưa chứng minh mọi tài nguyên đã có trạng thái mong muốn. Đọc lại qua API hoặc công cụ quản lý và so sánh.

## 15. Nguyên tắc cần nhớ

Quản lý cấu hình cảnh báo Grafana bằng mã bắt đầu từ việc chọn một nguồn sự thật cho từng loại tài nguyên, định nghĩa UID và label ổn định, quản lý an toàn secret và quyền, rồi triển khai qua CI/CD có kiểm tra. Alert rule, contact point, notification policy, template và mute timing cần được review như mã hạ tầng.

Sau khi triển khai, phải đọc lại trạng thái, kiểm thử đường truyền từ rule tới người trực, kiểm tra resolve notification và phát hiện drift. Cấu hình chỉ được xem là đáng tin cậy khi vừa tái tạo được, vừa định tuyến đúng và cung cấp đủ ngữ cảnh để đội trực hành động.
