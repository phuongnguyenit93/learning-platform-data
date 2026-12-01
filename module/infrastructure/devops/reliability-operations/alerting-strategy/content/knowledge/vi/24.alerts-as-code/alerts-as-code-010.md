# Quay lui phiên bản và lưu bằng chứng thay đổi

Cấu hình cảnh báo là một phần của hệ thống vận hành production. Một thay đổi nhỏ trong Prometheus rule có thể làm alert firing sớm hơn, bỏ sót sự cố hoặc tạo hàng loạt page. Một thay đổi trong Alertmanager có thể chuyển notification tới sai đội, làm silence không còn khớp hoặc thay đổi cách gom nhóm. Khi rollout gây ra hành vi ngoài dự kiến, đội vận hành cần khôi phục nhanh một phiên bản đã biết là tốt và có đủ bằng chứng để giải thích điều gì đã thay đổi.

Trong module DEVOPS_ALERTING_STRATEGY, quản lý phiên bản và rollback phải được xem như một phần của vòng đời alerts-as-code. Mỗi lần thay đổi cần truy được ai thực hiện, thay đổi gì, đã kiểm tra bằng cách nào, triển khai ở đâu, kết quả ra sao và có thể quay lại phiên bản trước bằng quy trình nào. Bài học này hướng dẫn cách đóng gói cấu hình, xác định điểm rollback, triển khai theo giai đoạn, lưu bằng chứng và xác minh hệ thống sau khi quay lui.

## 1. Vì sao cấu hình cảnh báo cần quản lý phiên bản?

Alert rules và routing policy ảnh hưởng trực tiếp tới khả năng phát hiện và phản ứng sự cố. Nếu cấu hình chỉ được sửa thủ công trên máy đang chạy, đội vận hành có thể không biết phiên bản hiện tại khác gì so với cấu hình đã review. Khi xảy ra lỗi, việc khôi phục trở thành quá trình tìm lại file cũ hoặc đoán xem thay đổi nào gây ra vấn đề.

Quản lý phiên bản giúp:

- Biết chính xác cấu hình nào đang chạy ở từng môi trường.
- So sánh thay đổi trước và sau bằng diff có thể review.
- Liên kết thay đổi với ticket, pull request, người phê duyệt và lần triển khai.
- Khôi phục một bản cấu hình đã kiểm tra mà không phải tái tạo thủ công.
- Điều tra vì sao alert bắt đầu firing, biến mất hoặc đổi receiver sau rollout.
- Chứng minh các bước validation và kiểm thử đã được thực hiện.

Cấu hình cần được lưu trong nguồn kiểm soát phiên bản có lịch sử, thường là Git. Bản đang chạy phải truy ngược được về commit hoặc artifact cụ thể. Một nhãn như `latest` hoặc một file được sao chép thủ công không đủ để nhận diện chính xác phiên bản.

## 2. Xác định những gì thuộc một release alerts-as-code

Một release cảnh báo có thể bao gồm nhiều loại tài sản:

| Thành phần | Ví dụ | Điều cần version |
|---|---|---|
| Prometheus configuration | scrape jobs, external labels, rule file references | Cấu hình và phiên bản binary |
| Alert rules | alert expression, for, labels, annotations | Nội dung rule và test đi kèm |
| Recording rules | SLI, error ratio, burn rate | Biểu thức, label schema, thứ tự phụ thuộc |
| Alertmanager configuration | route tree, receiver, group_by, inhibition | Matcher, receiver, timing và template |
| Notification templates | Slack/email/webhook body | Template và contract với receiver |
| Supporting files | runbook links, test fixtures, policy docs | Tài liệu và dữ liệu kiểm thử |
| Deployment manifest | ConfigMap, Secret reference, Helm values, operator resource | Cách phát hành và tham chiếu artifact |

Không phải mọi thành phần đều nằm trong cùng repository. Nếu chúng được quản lý ở nhiều repository, release record cần tham chiếu đúng commit hoặc artifact của từng nguồn. Một commit Prometheus rule mới nhưng Alertmanager config cũ có thể tạo ra một tổ hợp không tương thích.

Không đưa secret, webhook token hoặc credential vào Git chỉ để làm release dễ tái lập. Quản lý tham chiếu secret và quyền truy cập qua secret manager hoặc cơ chế bảo mật của nền tảng. Bằng chứng release có thể ghi tên secret reference hoặc version ID được phép công khai, không lưu giá trị bí mật.

## 3. Dùng Git làm nguồn lịch sử có thể kiểm tra

Một thay đổi nên đi qua nhánh, pull request và commit có nội dung rõ ràng. Pull request giúp reviewer hiểu mục tiêu, phạm vi, rủi ro và kết quả kiểm thử trước khi cấu hình được triển khai.

Ví dụ cấu trúc repository:

~~~text
alerts/
  prometheus/
    rules/
      checkout-slo.yml
      platform-health.yml
    tests/
      checkout-slo.test.yml
  alertmanager/
    alertmanager.yml
    templates/
      oncall.tmpl
  docs/
    release-checklist.md
    rollback-runbook.md
  manifests/
    production/
    staging/
~~~

Đây là một cách tổ chức tham khảo. Có thể chọn cấu trúc theo service hoặc theo loại thành phần, miễn là ownership và đường dẫn file rõ ràng. Một dịch vụ nên có owner chịu trách nhiệm review rule và runbook; đội nền tảng có thể sở hữu schema chung, Alertmanager core và quy trình phát hành.

Commit message nên mô tả thay đổi và mục đích, ví dụ:

~~~text
alerts(checkout): tighten fast-burn window for payment SLO
alerts(platform): route missing-owner alerts to fallback
alertmanager: add region to payments notification grouping
~~~

Không dùng commit message chung chung như `update config`. Mô tả tốt giúp tìm lại thay đổi khi điều tra incident hoặc so sánh các release.

## 4. Gắn release với commit và artifact bất biến

Commit SHA xác định nội dung trong Git, nhưng hệ thống triển khai có thể dùng package, container image, ConfigMap hoặc bundle được tạo từ commit đó. Release record cần liên kết các lớp này.

Một manifest release có thể ghi:

~~~yaml
release:
  id: alerts-prod-2026-12-01.3
  source:
    repository: platform-alerting
    commit: 8f31a7c2
  artifacts:
    prometheus_rules: sha256:REPLACE_WITH_REAL_DIGEST
    alertmanager_config: sha256:REPLACE_WITH_REAL_DIGEST
    templates: sha256:REPLACE_WITH_REAL_DIGEST
  target:
    environment: production
    cluster: monitoring-prod-01
  change:
    ticket: CHG-1234
    pull_request: PR-567
  owner:
    team: observability
~~~

Mọi giá trị ID, commit, digest và ticket ở đây đều là ví dụ. Khi triển khai thật, phải ghi giá trị thực do pipeline tạo ra. Không sao chép placeholder vào manifest production.

Dùng artifact bất biến hoặc digest thay vì chỉ tham chiếu tag có thể bị ghi đè. Nếu cùng một tag được build lại với nội dung khác, việc rollback theo tag không bảo đảm khôi phục đúng cấu hình trước. Với ConfigMap hoặc package sinh tự động, lưu hash nội dung đã triển khai và liên kết nó với commit nguồn.

## 5. Định nghĩa phiên bản tốt gần nhất và điểm rollback

Trước khi rollout, phải biết bản nào được coi là phiên bản tốt gần nhất (last known good). Không nên đợi đến khi production lỗi mới tìm commit trước đó.

Release record nên xác định:

- Commit/artifact đang chạy trước thay đổi.
- Commit/artifact mới dự kiến triển khai.
- Phiên bản có thể rollback tới.
- Các môi trường đã nhận phiên bản nào.
- Điều kiện khiến rollout phải dừng hoặc quay lui.
- Người có quyền quyết định rollback.
- Các bước xác minh sau rollback.

Một bản được gọi là last known good khi nó đã chạy trong điều kiện tương đương, các rule và route hoạt động đúng, receiver nhận notification và không có lỗi nghiêm trọng chưa được giải quyết. “Commit trước đó” không tự động là “bản tốt”; có thể commit trước cũng chứa lỗi hoặc không tương thích với phiên bản binary hiện tại.

Nếu không có release record hoặc hash của cấu hình đang chạy, trước tiên cần xác định trạng thái thực tế. Không triển khai rollback dựa trên giả định rằng file trong repository giống file production.

## 6. Xác định điều kiện rollback trước khi deploy

Rollback trigger cần cụ thể và đo được. Ví dụ:

- Page không tới receiver đúng hoặc route fallback tăng bất thường.
- Một alert quan trọng không còn firing trong tình huống kiểm thử đã biết.
- Tỷ lệ false positive hoặc số page tăng đột biến sau rollout.
- Rule evaluation errors xuất hiện hoặc tăng đáng kể.
- Prometheus không tải được rule group hoặc Alertmanager không nạp được cấu hình.
- Notification delivery failures vượt ngưỡng vận hành.
- Label change làm fingerprint thay đổi và tạo notification/incident trùng ngoài dự kiến.
- Alert bị inhibition hoặc silence sai phạm vi, che mất cảnh báo cần thiết.

Điều kiện cần gắn với baseline, thời gian quan sát và mức tác động. Ví dụ “notification failures tăng” cần nêu tăng bao nhiêu, kéo dài bao lâu và receiver nào bị ảnh hưởng. Với page nghiêm trọng hoặc route sai đội, có thể dừng rollout ngay khi một test xác nhận lỗi.

Không rollback chỉ vì dashboard có thay đổi màu hoặc số alert thay đổi nếu đó là kết quả dự kiến và đã được giải thích trong change. Ngược lại, không trì hoãn rollback khi đường truyền page bị hỏng chỉ để thu thập thêm dữ liệu không cần thiết.

## 7. Validation trước khi phát hành

Kiểm tra cấu hình tĩnh và kiểm thử logic cần chạy trước khi merge hoặc deploy. Các công cụ phổ biến gồm:

~~~bash
# Kiểm tra Prometheus configuration
promtool check config prometheus.yml

# Kiểm tra các rule files
promtool check rules alerts/prometheus/rules/*.yml

# Chạy unit tests cho rule
promtool test rules alerts/prometheus/tests/*.test.yml

# Kiểm tra Alertmanager configuration
amtool check-config alerts/alertmanager/alertmanager.yml
~~~

Các lệnh trên là ví dụ cho môi trường có Prometheus và Alertmanager tương thích. Kiểm tra cú pháp shell, phiên bản tool và cách truyền nhiều file theo nền tảng CI đang dùng. Nếu pipeline chạy trên Windows hoặc shell không hỗ trợ glob như mong đợi, truyền danh sách file tường minh hoặc dùng script pipeline đã được kiểm thử.

Ngoài parse, cần kiểm tra:

- Rule expression có trả về đúng label set không.
- Counter được rate/increase trước khi tổng hợp.
- Tử số và mẫu số dùng cùng chiều label.
- Histogram giữ label le trước khi tính quantile.
- Alert rule có owner, severity và runbook cần thiết.
- Route matcher chọn đúng receiver với các bộ labels đại diện.
- Grouping, inhibition và silence không che cảnh báo độc lập.
- Template xử lý cả firing, resolved và nhóm nhiều alert.
- Không có secret hoặc dữ liệu cá nhân trong diff.

Một cấu hình parse thành công chưa chứng minh hành vi vận hành đúng. Cần test logic và giao nhận ở môi trường phù hợp.

## 8. Kiểm thử rule và routing trước rollout

Prometheus rule tests giúp xác minh alert firing/resolved theo dữ liệu đầu vào đã định nghĩa. Alertmanager route tests giúp xác nhận receiver được chọn cho bộ labels cụ thể.

Ví dụ test rule:

~~~yaml
rule_files:
  - ../rules/checkout-slo.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'http_requests_total{service="checkout",region="ap-southeast-1",outcome="good"}'
        values: '0+100x10'
      - series: 'http_requests_total{service="checkout",region="ap-southeast-1",outcome="bad"}'
        values: '0+10x10'
    alert_rule_test:
      - eval_time: 10m
        alertname: CheckoutHighErrorRatio
        exp_alerts:
          - exp_labels:
              service: checkout
              region: ap-southeast-1
              severity: page
~~~

Đây là cấu trúc minh họa; dữ liệu, tên rule, nhãn và eval_time cần khớp rule thực tế. Cần xác minh cú pháp test theo phiên bản promtool và kiểm tra cả trường hợp không firing, thiếu telemetry, traffic thấp và phục hồi.

Ví dụ route test:

~~~bash
amtool config routes test --config.file=alerts/alertmanager/alertmanager.yml alertname=CheckoutHighErrorRatio service=checkout team=payments environment=production severity=page region=ap-southeast-1
~~~

Kết quả cần được so sánh với receiver mong đợi. Bổ sung test cho staging, warning, service mới, thiếu team, thiếu environment và các route có continue. Route test không gửi notification thật; cần có một bước integration test với receiver sandbox.

## 9. Triển khai theo giai đoạn và giới hạn blast radius

Không nên phát hành đồng thời một thay đổi lớn cho mọi service và mọi môi trường nếu có thể triển khai theo giai đoạn. Một trình tự thường dùng:

1. Local validation và unit tests.
2. Pull request review bởi service owner và đội nền tảng liên quan.
3. Deploy vào môi trường development hoặc staging.
4. Gửi test alert tới receiver thử nghiệm.
5. Canary một service, cluster hoặc một tập rule có phạm vi nhỏ.
6. Quan sát rule evaluation, active alerts, routing và notification delivery.
7. Mở rộng sang các service/region còn lại.
8. Xác nhận release và lưu bằng chứng.

Canary cần chọn phạm vi thực sự cô lập được. Nếu rule chung được nạp trên mọi Prometheus, chỉ đổi một file dùng chung có thể ảnh hưởng toàn bộ cụm dù ý định là thử một service. Hãy xác định cách phân phối rule, label selector hoặc deployment boundary trước khi gọi một rollout là canary.

Với thay đổi Alertmanager route, có thể dùng staging Alertmanager hoặc receiver test để xác minh trước. Không nên thử bằng cách thay receiver production rồi gửi alert page thật tới lịch trực mà không có kế hoạch kiểm soát.

## 10. Ghi nhận trạng thái trước và sau triển khai

Trước khi deploy, chụp lại trạng thái đủ để so sánh:

- Release ID, commit SHA và digest cấu hình đang chạy.
- Prometheus và Alertmanager version.
- Danh sách rule groups và số rule được load.
- Rule evaluation errors và duration baseline.
- Số alert Pending/Firing theo severity/service.
- Route tree, receiver mapping và các silence đang active.
- Notification failure/retry baseline.
- Các test alert và kết quả gần nhất.
- Thời điểm bắt đầu, môi trường, cluster và người thực hiện.

Sau deploy, thu thập cùng các dữ liệu trong một khoảng quan sát được định nghĩa. Không so sánh số liệu trước/sau ở cửa sổ thời gian khác nhau mà không giải thích. Nếu traffic thay đổi mạnh hoặc có release ứng dụng cùng lúc, ghi nhận đó là yếu tố ảnh hưởng.

Bằng chứng nên có timestamp UTC hoặc timestamp có offset rõ ràng, commit và artifact digest, nguồn thu thập và người chịu trách nhiệm. Ảnh chụp màn hình có thể bổ sung ngữ cảnh nhưng không thay thế log, output kiểm thử và hash có thể xác minh.

## 11. Các loại bằng chứng cần lưu cho mỗi thay đổi

Một change record có thể chứa các nhóm thông tin:

| Nhóm bằng chứng | Nội dung |
|---|---|
| Identity | Change ID, PR, commit SHA, release ID |
| Scope | File thay đổi, service, environment, cluster/region |
| Ownership | Author, reviewer, approver, triển khai viên, owner dịch vụ |
| Rationale | Vấn đề cần giải quyết, impact dự kiến, lý do chọn cách làm |
| Validation | promtool/amtool version, lệnh, exit code, output, test results |
| Artifact | Digest/hash của config và template đã triển khai |
| Deployment | Thời điểm, target, pipeline run, reload/reconcile result |
| Observation | Rule health, active alerts, receiver delivery, acknowledgement |
| Rollback | Trigger, phiên bản đích, người quyết định, kết quả nếu đã rollback |
| Follow-up | Incident/ticket, action items, owner và deadline |

Không chỉ lưu dòng “tests passed”. Hãy giữ tên test, phiên bản tool, kết quả và liên kết tới pipeline run. Nếu test thất bại nhưng được miễn trừ, ghi rõ lý do, người chấp thuận và biện pháp bù.

Bằng chứng phải đủ để một người khác có thể tái dựng trạng thái: commit nào đã triển khai, file nào thuộc artifact, môi trường nào nhận bản đó và kết quả kiểm tra sau deploy ra sao.

## 12. Rollback bằng cách khôi phục một commit đã biết

Trong repository Git, cách thường dùng để đảo một thay đổi đã merge là tạo commit revert, thay vì viết lại lịch sử bằng reset/force push. Revert giữ lại lịch sử rằng thay đổi đã được đưa vào rồi được đảo lại.

Ví dụ:

~~~bash
# Xác định commit cần đảo
git log --oneline -- alerts/

# Xem nội dung thay đổi
git show --stat <commit-sha>
git show <commit-sha>

# Tạo commit đảo thay đổi
git revert <commit-sha>

# Kiểm tra diff và trạng thái
git diff --check
git status --short
git diff --cached
~~~

Các placeholder như `<commit-sha>` phải được thay bằng commit thực. Với merge commit, cần xác định mainline parent đúng trước khi dùng `git revert -m`; không chạy lệnh đó theo phỏng đoán. Nếu có thay đổi khác được merge sau commit lỗi, revert có thể phát sinh conflict hoặc đảo cả phần phụ thuộc; cần review diff cuối cùng.

Trong môi trường GitOps, commit revert tạo desired state mới để controller reconcile. Không sửa trực tiếp tài nguyên đang chạy nếu GitOps là nguồn sự thật, vì controller có thể ghi đè thay đổi thủ công. Với pipeline phát hành artifact, chọn lại digest của last known good theo quy trình được quản lý và ghi lại release rollback mới.

## 13. Quy trình rollback cấu hình Prometheus

Khi rollback Prometheus configuration hoặc rule files:

1. Xác định commit/artifact tốt gần nhất và phạm vi thay đổi gây lỗi.
2. Tạo revert hoặc chọn lại artifact đã biết, giữ lịch sử thay đổi.
3. Chạy `promtool check config` và `promtool check rules` trên bản sẽ khôi phục.
4. Chạy `promtool test rules` cho các rule quan trọng.
5. Triển khai vào đúng target theo cơ chế quản lý cấu hình.
6. Reload Prometheus theo cách được bật trong môi trường, hoặc để controller thực hiện rollout.
7. Xác nhận reload thành công và rule groups đã được nạp.
8. Kiểm tra targets, query, rule evaluation errors và active alerts.
9. Xác minh alert quan trọng firing/resolved đúng với SLI thực tế.
10. Ghi nhận release rollback, thời điểm và bằng chứng sau khôi phục.

Prometheus có thể reload cấu hình qua SIGHUP hoặc HTTP POST `/-/reload` khi lifecycle endpoint được bật bằng tùy chọn phù hợp. Không giả định endpoint reload luôn mở. Trong môi trường Kubernetes/operator, cách phát hành có thể là cập nhật custom resource hoặc ConfigMap để controller reconcile; làm theo cơ chế đã định nghĩa của nền tảng.

Nếu cấu hình mới không hợp lệ, Prometheus thường ghi lỗi reload và tiếp tục dùng cấu hình đã nạp trước đó. Dù vậy, không nên dựa vào hành vi này như rollback plan. Hãy kiểm tra log, trạng thái config reload và rule health để biết chính xác cấu hình nào đang hoạt động.

## 14. Quy trình rollback Alertmanager

Khi thay đổi route, receiver, grouping, inhibition hoặc template gây lỗi:

1. Xác định alert labels và route tree thực tế đang được áp dụng.
2. Xác định receiver sai, matcher lỗi hoặc template gây lỗi.
3. Chọn bản Alertmanager config/template tốt gần nhất.
4. Chạy `amtool check-config` với cấu hình sẽ khôi phục.
5. Chạy route tests với các bộ labels đã lưu.
6. Khôi phục artifact và triển khai theo cơ chế quản lý.
7. Reload Alertmanager bằng cơ chế được bật hoặc chờ controller reconcile.
8. Xác nhận cluster/replica healthy và cấu hình mới đã được nạp.
9. Gửi test notification tới receiver sandbox hoặc kênh kiểm thử được phê duyệt.
10. Kiểm tra alert production đang firing có tới đúng receiver và không bị silence/inhibition ngoài ý muốn.

Một thay đổi labels có thể tạo fingerprint mới; một thay đổi group_by có thể chia hoặc gộp notification groups. Khi rollback, notification group có thể thay đổi lần nữa và một số alert có thể được gửi lại. Đừng giả định quay lại file cũ sẽ tự khôi phục mọi trạng thái notification như trước.

Nếu rollback ảnh hưởng tới silence, route matcher hoặc inhibition, rà soát các silence đang active và các alert bị suppression. Không tạo silence rộng để che lỗi do rollback; cần sửa cấu hình hoặc dùng biện pháp tạm thời có phạm vi, owner và thời hạn rõ.

## 15. Các trạng thái cần xác minh sau rollback

Rollback chỉ hoàn tất khi cấu hình được khôi phục và hành vi vận hành trở lại đúng. Kiểm tra các lớp:

| Lớp | Câu hỏi xác minh |
|---|---|
| Source of truth | Commit/artifact rollback đã được ghi nhận? |
| Deployment | Đúng môi trường/cluster đã nhận bản mong muốn? |
| Config reload | Prometheus/Alertmanager đã nạp cấu hình hay controller đã reconcile? |
| Rule engine | Rule groups khỏe, evaluation không lỗi, alert state hợp lý? |
| Routing | Labels đại diện chọn đúng receiver? |
| Grouping | Group labels và notification timing đúng? |
| Inhibition/silence | Không có cảnh báo độc lập bị suppression sai? |
| Receiver | Notification test được nhận và acknowledgement hoạt động? |
| SLI/SLO | Dịch vụ thực tế được đo đúng, không chỉ dashboard alerting xanh? |
| Evidence | Log, output, digest, timestamp và người thực hiện đã được lưu? |

Không kết luận thành công chỉ vì process Prometheus hoặc Alertmanager đang running. Process có thể khỏe trong khi rule files không được load, receiver lỗi hoặc alert đang bị silence. Cần kết hợp trạng thái kỹ thuật và một test end-to-end phù hợp.

## 16. Tình huống cần cân nhắc trước khi rollback

Không phải mọi lỗi sau deploy đều được giải quyết bằng rollback toàn bộ release. Hãy phân loại:

- **Lỗi chỉ ở một rule:** có thể revert rule đó hoặc tắt/điều chỉnh phạm vi theo change có kiểm soát.
- **Sai routing:** khôi phục route hoặc receiver mapping, sau đó test labels đại diện.
- **Template lỗi:** khôi phục template hoặc dùng nội dung fallback an toàn.
- **Metric schema đã đổi:** rollback rule cũ có thể không còn tương thích với metric mới; cần khôi phục cả instrumentation hoặc phát hành rule tương thích.
- **Label schema đã đổi:** quay lại rule cũ có thể đổi fingerprint và tạo alert mới; cần theo dõi notification transition.
- **Binary version đã nâng cấp:** cấu hình cũ có thể không tương thích với binary mới; cần kiểm tra ma trận tương thích trước khi khôi phục riêng config.
- **Receiver outage:** rollback route không sửa được endpoint nhận đang lỗi; xử lý receiver hoặc escalation channel.
- **False positive do sự cố thật:** không rollback rule chỉ để giảm page nếu SLI đang phản ánh impact thật.

Một rollback nhiều thành phần cần có thứ tự. Ví dụ, nếu rule mới phụ thuộc recording rule mới, không được rollback recording rule trước khi rule alert đã được khôi phục. Nếu Alertmanager route mới phụ thuộc label mới, cần phối hợp thay đổi producer và consumer để tránh khoảng thời gian alert không khớp route.

## 17. Giữ bằng chứng rollback đầy đủ

Rollback cũng là một thay đổi production và phải có record riêng, liên kết với release gây lỗi.

Một record rollback tối thiểu:

~~~yaml
rollback:
  id: RLB-2026-12-01-01
  triggered_by: CHG-1234
  reason: "Page alerts were routed to the fallback receiver"
  detected_at: "2026-12-01T03:12:00Z"
  approved_by: "incident-commander"
  executed_by: "observability-oncall"
  from_release: "alerts-prod-2026-12-01.3"
  to_release: "alerts-prod-2026-11-28.2"
  target:
    environment: production
    cluster: monitoring-prod-01
  validation:
    config_check: PASS
    route_tests: PASS
    receiver_test: PASS
    rule_health: PASS
  completed_at: "2026-12-01T03:21:00Z"
  evidence:
    change_record: "CHG-1234"
    pipeline_run: "PIPELINE-9876"
    incident: "INC-4567"
~~~

Mọi ID, người, release, thời điểm và kết quả là dữ liệu giả định. Record thực tế phải lấy từ hệ thống thay đổi, pipeline và incident. Không đánh dấu PASS nếu bước đó chưa được thực hiện. Nếu một bước không thể kiểm tra, ghi NOT_RUN hoặc BLOCKED cùng lý do.

Lưu thêm diff của release gây lỗi và diff của commit revert, output validation, config digest trước/sau, log reload, test notification và timeline quyết định. Dùng kho lưu trữ có quyền truy cập và retention phù hợp; không đính kèm secret hoặc dữ liệu người dùng không cần thiết.

## 18. Ví dụ timeline một lần phát hành và rollback

Giả sử đội Observability triển khai thay đổi route để tách page theo region:

| Thời điểm UTC | Sự kiện | Bằng chứng |
|---|---|---|
| 02:00 | PR được approve | PR, reviewer và diff |
| 02:10 | CI validation pass | promtool/amtool output |
| 02:20 | Deploy staging | release ID và artifact digest |
| 02:25 | Route test và receiver test pass | test matrix và acknowledgement |
| 02:40 | Canary production | target cluster và commit SHA |
| 02:44 | Page rơi vào fallback | notification log và labels |
| 02:47 | Quyết định rollback | incident timeline và approver |
| 02:52 | Revert release được triển khai | revert commit và pipeline run |
| 02:58 | Route test/receiver test pass | output kiểm tra |
| 03:05 | Xác nhận alert tới đúng on-call | notification ID và acknowledgement |
| 03:15 | Change rollback hoàn tất | release record và post-check |

Các mốc thời gian chỉ minh họa. Timeline thực tế cần dùng timestamp từ hệ thống nguồn và cùng chuẩn UTC. Nó giúp tái dựng khi nào thay đổi được phê duyệt, lúc lỗi bắt đầu, ai quyết định rollback và bằng chứng nào xác nhận khôi phục.

Sau rollback, vẫn cần tạo follow-up để hiểu vì sao test staging không phát hiện lỗi hoặc vì sao labels production khác dữ liệu kiểm thử. Rollback khôi phục trạng thái; nó không tự giải quyết nguyên nhân quy trình.

## 19. Phòng ngừa rollback không đầy đủ

Một số lỗi khiến rollback không thực sự đưa hệ thống về trạng thái tốt:

- Chỉ khôi phục alert rule nhưng quên recording rule phụ thuộc.
- Khôi phục Alertmanager config nhưng template vẫn ở phiên bản mới.
- Khôi phục file nhưng deployment controller tiếp tục áp dụng artifact mới.
- Dùng tag image có thể bị ghi đè thay vì digest bất biến.
- Rollback route nhưng không kiểm tra external labels hoặc label schema.
- Không kiểm tra silence còn khớp sau khi labels thay đổi.
- Không xác minh receiver và acknowledgement sau reload.
- Không lưu bằng chứng nên lần sau không biết release nào đã được khôi phục.
- Rollback một thành phần trong khi binary hoặc metric schema đã thay đổi.

Trước khi rollback, lập danh sách phụ thuộc và xác định thứ tự. Sau rollback, so sánh cả cấu hình mong muốn lẫn cấu hình thực tế đang chạy. Nếu có controller reconcile, kiểm tra trạng thái desired/current để bảo đảm thay đổi không bị ghi đè ngay sau đó.

## 20. Quy trình chuẩn từ thay đổi đến rollback

Một vòng đời alerts-as-code có thể tổ chức như sau:

1. Mở change/PR với mục tiêu, phạm vi, impact và owner.
2. Tạo diff nhỏ, có commit rõ và không chứa secret.
3. Chạy static validation, rule tests, route tests và template tests.
4. Review bởi service owner và đội nền tảng liên quan.
5. Tạo release manifest liên kết commit với artifact digest.
6. Triển khai staging, kiểm thử receiver và quan sát.
7. Canary production trong phạm vi có thể kiểm soát.
8. Theo dõi trigger đã định nghĩa và lưu bằng chứng sau deploy.
9. Nếu đạt tiêu chí, mở rộng rollout và đánh dấu release.
10. Nếu không đạt, dừng rollout, tạo rollback record và khôi phục last known good.
11. Chạy lại validation và end-to-end checks sau rollback.
12. Lưu toàn bộ evidence, cập nhật incident/change và tạo action items.

Quy trình cần có ngoại lệ cho emergency change, nhưng vẫn phải ghi người quyết định, lý do, phạm vi, thao tác và bằng chứng tối thiểu. Có thể hoàn thiện review sau sự cố theo chính sách, nhưng không bỏ qua việc ghi nhận change ID và trạng thái thực tế.

## 21. Checklist review release và rollback

**Trước release**

- Mỗi file có owner và nằm trong nguồn kiểm soát phiên bản?
- Diff có mô tả mục tiêu và phạm vi?
- Commit SHA và artifact digest được ghi?
- Có last known good và rollback target rõ?
- promtool/amtool validation và test đã chạy?
- Route, grouping, inhibition, silence và template đã được kiểm tra?
- Receiver test có xác nhận giao nhận?
- Có trigger, thời gian quan sát và người quyết định rollback?
- Secret được quản lý ngoài source?

**Trong rollout**

- Môi trường và cluster nhận đúng release?
- Config reload hoặc controller reconcile thành công?
- Rule evaluation và notification delivery khỏe?
- Canary có giới hạn blast radius?
- Có theo dõi fallback, page, repeat và acknowledgement?
- Evidence có timestamp và liên kết pipeline?

**Sau release hoặc rollback**

- Commit/artifact đang chạy đã được xác minh?
- Rule, route, template và receiver hoạt động đúng?
- Alert firing/resolved phù hợp với SLI thực tế?
- Không có silence/inhibition sai phạm vi?
- Diff, hash, log và test output đã được lưu?
- Incident/change record có owner và follow-up?

Quản lý phiên bản, rollback và bằng chứng thay đổi giúp cấu hình cảnh báo có thể kiểm soát như phần mềm production. Khi mỗi release truy được về commit và artifact cụ thể, điều kiện rollback được định nghĩa trước, quy trình khôi phục được kiểm thử và bằng chứng được lưu đầy đủ, đội vận hành có thể phản ứng nhanh trước thay đổi gây lỗi mà vẫn giữ được lịch sử rõ ràng để cải thiện hệ thống.
