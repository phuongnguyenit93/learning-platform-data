# Bảo toàn cấu hình và kiểm thử khôi phục hệ thống cảnh báo

Hệ thống cảnh báo chỉ đáng tin cậy khi có thể khôi phục sau lỗi cấu hình, mất dữ liệu, hỏng nền tảng hoặc sự cố ở chính hệ thống giám sát. Một cụm Prometheus có thể vẫn thu thập metric nhưng mất alert rules; Alertmanager có thể chạy nhưng không còn receiver, route hoặc template; Grafana Cloud có thể còn dashboard nhưng contact point và notification policy bị thay đổi; lịch trực có thể tồn tại ở một nền tảng khác mà không còn liên kết đúng với service owner. Nếu chỉ sao lưu một file cấu hình hoặc chỉ kiểm tra backup đã tạo, tổ chức chưa chứng minh được khả năng phục hồi.

Trong DEVOPS_ALERTING_STRATEGY, cấu hình cảnh báo là một tài sản vận hành quan trọng. Nó bao gồm rule, routing, grouping, inhibition, contact point, template, dashboard, datasource, lịch trực, escalation policy và các bí mật cần để gửi notification. Bài học này hướng dẫn cách kiểm kê, version hóa, sao lưu, bảo vệ và khôi phục các thành phần đó; đồng thời xây dựng bài kiểm thử restore có thể xác nhận hệ thống phát hiện, định tuyến và giao cảnh báo đúng sau phục hồi.

Mục tiêu không chỉ là đưa dịch vụ giám sát chạy lại. Sau khi khôi phục, đội vận hành phải chứng minh rằng alert quan trọng vẫn được đánh giá, notification tới đúng receiver, người trực có thể acknowledge, escalation hoạt động, runbook truy cập được và không có page trùng hoặc cảnh báo bị bỏ sót.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Kiểm kê cấu hình khai báo, trạng thái vận hành và dữ liệu cần thiết của hệ thống cảnh báo.
- Xác định source of truth và version hóa cấu hình theo môi trường.
- Thiết kế lịch backup, retention, mã hóa, quyền truy cập và kiểm tra tính toàn vẹn.
- Bảo vệ secret, token, webhook URL và credential bằng secret manager.
- Phân biệt khôi phục cấu hình với khôi phục lịch sử metric, log và trace.
- Xác định RPO, RTO và thứ tự khôi phục các thành phần phụ thuộc.
- Khôi phục Prometheus rules, Alertmanager, Grafana và các tích hợp on-call theo quy trình.
- Kiểm tra cấu hình trước khi triển khai và xác minh end-to-end sau restore.
- Diễn tập mất cấu hình, hỏng storage, mất secret, lỗi receiver và sai lệch cấu hình.
- Ghi nhận kết quả, giới hạn và hành động cải thiện sau mỗi lần kiểm thử.

## 1. Vì sao phải bảo toàn cấu hình cảnh báo?

### Cấu hình cảnh báo quyết định khả năng phát hiện và phản ứng

Một hệ thống giám sát có thể có metric đầy đủ nhưng vẫn không bảo vệ được dịch vụ nếu:

- Alert rules bị xóa hoặc quay về phiên bản cũ.
- Recording rules không được khôi phục khiến biểu thức SLO không còn dữ liệu.
- Alertmanager mất route hoặc gửi mọi alert tới receiver mặc định.
- Inhibition hoặc grouping thay đổi làm page quan trọng bị che hoặc bị gửi lặp.
- Contact point, webhook token hoặc credential hết hạn.
- Grafana notification policy không còn khớp labels của alert.
- Lịch trực, escalation policy hoặc team membership bị sai.
- Runbook và dashboard link trong notification không còn truy cập được.
- Template lỗi khiến notification không hiển thị nội dung cần thiết.

Những lỗi này có thể âm thầm tồn tại. Health check của Prometheus hoặc Grafana trả trạng thái healthy không chứng minh alert pipeline hoạt động đầy đủ.

### Khôi phục phải bao gồm toàn bộ đường truyền

Đường truyền cảnh báo thường có các chặng:

~~~text
Metric / event source
    -> Collector / scrape / ingestion
    -> Recording rules and alert evaluator
    -> Alertmanager / notification policy
    -> Contact point / integration
    -> On-call schedule / incident platform
    -> Responder acknowledgement and escalation
~~~

Mỗi chặng có cấu hình, dữ liệu và phụ thuộc riêng. Backup chỉ có Prometheus rule files sẽ không khôi phục được webhook credentials hoặc lịch trực. Backup chỉ có Grafana dashboard cũng không khôi phục được evaluator và receiver.

### Phân biệt ba mục tiêu khôi phục

| Mục tiêu | Câu hỏi | Ví dụ |
|---|---|---|
| Khôi phục khả năng phát hiện | Rule và dữ liệu cần thiết có hoạt động lại không? | Prometheus scrape targets, recording rules và alert rules |
| Khôi phục khả năng thông báo | Alert có được group, route và gửi tới receiver đúng không? | Alertmanager config, Grafana contact points, webhook integration |
| Khôi phục khả năng phản ứng | Người trực có nhận, acknowledge và chuyển cấp được không? | Lịch trực, escalation policy, team ownership và runbook |

Một lần restore chỉ được coi là hoàn chỉnh khi các mục tiêu cần thiết đều được xác minh theo mức độ quan trọng của dịch vụ.

## 2. Kiểm kê những gì cần bảo toàn

Trước khi chọn công cụ backup, lập inventory cho từng thành phần. Không giả định một nền tảng có thể export mọi cấu hình hoặc mọi trạng thái.

### Prometheus và rule evaluation

Các mục cần bảo toàn:

- Prometheus configuration: scrape jobs, service discovery, relabeling, external labels và remote write/read nếu sử dụng.
- Alerting rules và recording rules.
- File rule fragments được include từ các thư mục khác.
- Cấu hình alertmanager endpoint.
- Tham số runtime quan trọng, phiên bản binary/container image và deployment manifest.
- Cấu hình storage, retention và persistent volume nếu cần phục hồi lịch sử metric.
- Quy trình triển khai rule, validation và rollback.

Rule files thường phù hợp để quản lý bằng Git. Dữ liệu TSDB là một loại tài sản khác: nó có thể cần snapshot hoặc backup volume nhất quán nếu tổ chức yêu cầu khôi phục lịch sử metric. Không nhầm việc khôi phục rule với việc khôi phục toàn bộ TSDB.

### Alertmanager

Các mục cần bảo toàn:

- Route tree và receiver mặc định.
- Child routes, matchers và continue behavior.
- Grouping labels, group wait, group interval và repeat interval.
- Inhibition rules.
- Mute time intervals và active time intervals.
- Templates và template files.
- Cluster/peer settings, endpoint và deployment topology.
- Persistent storage nếu cần giữ silences và notification state.
- Version và cách triển khai Alertmanager.

Alertmanager configuration và runtime state không giống nhau. File cấu hình có thể được version hóa; silence state hoặc notification log có thể được lưu trong storage riêng. Xác định rõ tổ chức cần phục hồi trạng thái nào, và không sao chép runtime data đang hoạt động theo cách có thể làm hỏng consistency.

### Grafana và Grafana Cloud

Tùy mô hình sử dụng, kiểm kê:

- Dashboards, folders và dashboard permissions.
- Datasources, query settings và connection configuration.
- Grafana-managed alert rules và rule groups.
- Notification policies, contact points và notification templates.
- Mute timings và policy-specific settings.
- Teams, folders, service accounts và role mappings.
- Provisioning files hoặc cấu hình được quản lý bằng API.
- Plugin list và phiên bản nếu dashboard phụ thuộc plugin.
- Grafana server database hoặc persistent storage nếu tự vận hành và cần giữ state.
- Stack, organization, tenant và các cấu hình account-level liên quan nếu nền tảng hỗ trợ export.

Với Grafana Cloud, một số cấu hình có thể được quản lý qua UI, provisioning, API hoặc dịch vụ hỗ trợ riêng. Xác nhận khả năng export/import theo phiên bản và quyền của stack đang dùng. Không giả định một bản export dashboard bao gồm alert rules, contact points, policies và mọi thiết lập tổ chức.

### On-call và incident integrations

Kiểm kê các thành phần ngoài hệ thống metrics:

- On-call schedules và rotation rules.
- Escalation policies và response targets.
- Team membership, backup responders và timezone.
- Incident services, routing rules và dedup keys.
- Webhook integrations, API clients và service accounts.
- Contact methods và các kênh voice, push, chat, email.
- Runbook, dashboard và incident links.
- Quy trình handoff và ownership khi khôi phục.

Lịch trực và escalation policy có thể nằm trong một nền tảng SaaS khác. Cần xác định owner và cách export hoặc tái tạo; không để chúng nằm ngoài kế hoạch khôi phục chỉ vì không ở cùng repository.

### Bí mật và credential

Các secret có thể bao gồm:

- API token và service account key.
- Webhook URL có token.
- SMTP credential.
- OAuth client secret.
- Cloud integration credential.
- Pager/on-call integration key.
- TLS private key và certificate nếu cần.

Không lưu plaintext secret trong Git, dashboard export hoặc file backup không mã hóa. Backup cấu hình nên chứa tham chiếu tới secret manager hoặc secret identifier. Secret material được backup theo chính sách riêng, mã hóa và giới hạn quyền.

## 3. Phân biệt cấu hình khai báo và trạng thái runtime

### Cấu hình khai báo

Cấu hình khai báo mô tả hệ thống cần ở trạng thái nào:

- Rule definitions.
- Routes và receivers.
- Templates.
- Datasources và dashboard definitions.
- Notification policies.
- Deployment manifests và service configuration.
- Role/permission mappings được quản lý bằng code.

Đây là phần phù hợp nhất để version hóa và review qua pull request hoặc quy trình change management.

### Trạng thái runtime

Trạng thái runtime phản ánh điều đang diễn ra:

- Active silences và thời gian hết hạn.
- Alert instances và trạng thái firing/resolved.
- Notification log hoặc delivery queue.
- Prometheus TSDB data.
- Grafana database state khi self-hosted.
- Incident records, acknowledgement và execution history.
- On-call handoff đang mở.

Một số runtime state cần được bảo toàn; một số khác nên được tái tạo từ cấu hình và nguồn sự thật. Ví dụ, alert instances đang firing thường được đánh giá lại từ metric sau khi evaluator hoạt động. Không nên khôi phục một trạng thái alert cũ theo cách khiến nó che mất tình trạng hiện tại.

### Ma trận quyết định

| Thành phần | Cách bảo toàn thường dùng | Khi restore |
|---|---|---|
| Prometheus rules | Git/version control, artifact release | Deploy và validate rules |
| Prometheus configuration | Git hoặc encrypted configuration backup | Khôi phục scrape, labels, endpoints |
| TSDB | Snapshot/volume backup nếu cần lịch sử | Restore theo hướng dẫn storage và version |
| Alertmanager config | Git/version control | Validate rồi reload/deploy |
| Alertmanager silences | Persistent state backup nếu cần | Khôi phục có kiểm soát; kiểm tra expiry |
| Grafana dashboards | Provisioning/Git/API export | Import hoặc provision |
| Grafana alert rules/policies | Provisioning/API export hoặc supported backup | Restore và test evaluator/routing |
| Contact point credentials | Secret manager | Re-link hoặc rotate secret |
| On-call schedules | Export/API hoặc tài liệu cấu hình có version | Restore owner, timezone và escalation |
| Incident history | Nền tảng incident retention/export | Restore hoặc giữ theo chính sách SaaS |

## 4. Chọn source of truth và quản lý phiên bản

### Một nơi có thẩm quyền cho mỗi loại cấu hình

Nếu cùng một route được sửa trong Git và UI mà không có quy tắc ưu tiên, lần deploy sau có thể ghi đè thay đổi thủ công hoặc tạo drift. Hãy chọn source of truth:

- Git repository cho Prometheus rules, Alertmanager config và provisioning files.
- Terraform hoặc công cụ IaC phù hợp cho tài nguyên được provider hỗ trợ.
- API export/versioning cho cấu hình SaaS không thể khai báo đầy đủ bằng file.
- Secret manager cho secret material.
- Incident/on-call platform làm nguồn sự thật cho schedule và escalation nếu đó là hệ thống quản lý chính.

Không bắt buộc mọi cấu hình phải ở cùng một công cụ. Nhưng từng loại tài sản cần có một nơi chuẩn và một owner chịu trách nhiệm.

### Tách môi trường và tham số

Tổ chức cấu hình theo môi trường để tránh restore staging vào production hoặc gửi test page tới lịch trực thật.

Ví dụ cấu trúc repository:

~~~text
observability-config/
  prometheus/
    base/
      prometheus.yml
      rules/
    production/
      values.yml
    staging/
      values.yml
  alertmanager/
    base/
      alertmanager.yml
      templates/
    production/
    staging/
  grafana/
    dashboards/
    alert-rules/
    notification-policies/
    datasources/
  oncall/
    schedules/
    escalation-policies/
  manifests/
    backup-manifest.yml
~~~

Đây là ví dụ tổ chức file, không phải cấu trúc bắt buộc. Tên folder, pipeline và công cụ phải theo repository thực tế.

### Mỗi release cấu hình cần có dấu vết

Lưu:

- Commit hoặc version ID.
- Thời điểm triển khai.
- Người review và người phê duyệt.
- Môi trường và stack/cluster đích.
- Thay đổi rule, route, receiver hoặc permission.
- Kết quả validation.
- Kết quả smoke test.
- Cách rollback.

Với cấu hình SaaS, lưu export có version và checksum nếu có thể. Ghi lại phiên bản schema/API hoặc nền tảng tại thời điểm export để biết có cần chuyển đổi khi restore.

## 5. Thiết kế chính sách backup

### Xác định RPO và RTO

Hai mục tiêu quan trọng:

- **RPO (Recovery Point Objective):** mức mất dữ liệu hoặc thay đổi cấu hình tối đa có thể chấp nhận, tính theo thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ tới mức hoạt động được yêu cầu.

Ví dụ minh họa:

| Tài sản | RPO mục tiêu | RTO mục tiêu | Lý do |
|---|---|---|---|
| Alert rules và routing config | Mỗi thay đổi đã merge/deploy phải có version | 30 phút | Mất rule có thể làm bỏ lỡ incident |
| Contact point references | Sau mỗi thay đổi | 1 giờ | Không gửi được page nếu receiver sai |
| Secret integration | Theo chính sách secret manager | 1 giờ | Cần credential hợp lệ để gửi notification |
| On-call schedule | Sau mỗi lần đổi rotation | 1 giờ | Page cần tới đúng người |
| Dashboard/runbook links | Sau mỗi thay đổi | 4 giờ | Hỗ trợ điều tra và phản ứng |
| Historical metrics | Theo yêu cầu phân tích và compliance | Theo chính sách telemetry | Có thể không cần để khôi phục khả năng page |

Các mục tiêu trên chỉ là ví dụ. Hãy xác định theo severity, kiến trúc, yêu cầu pháp lý và khả năng nền tảng. Một service SEV1 có thể cần RTO ngắn hơn đáng kể.

### Chọn tần suất backup

Kết hợp:

- Backup định kỳ theo ngày/tuần cho cấu hình và state cần thiết.
- Snapshot hoặc export ngay sau thay đổi quan trọng.
- Version control mỗi lần sửa cấu hình.
- Backup trước migration, upgrade hoặc thay đổi lớn.
- Backup trước khi thay credential, datasource hoặc notification integration.

Git commit giúp khôi phục phiên bản cấu hình, nhưng không thay thế backup của state ngoài Git hoặc secret manager.

### Retention và nhiều bản sao

Giữ nhiều điểm khôi phục:

- Bản mới nhất để phục hồi nhanh.
- Bản theo ngày/tuần để quay lại trước khi lỗi cấu hình được phát hiện.
- Bản trước các migration hoặc upgrade lớn.
- Bản immutable hoặc tách quyền để chống xóa nhầm và ransomware.

Áp dụng quy tắc backup theo chính sách tổ chức, ví dụ bản sao ở vùng lưu trữ độc lập và bản sao có quyền xóa tách biệt. Không để mọi bản backup cùng nằm trong một tài khoản hoặc storage mà sự cố production có thể xóa luôn.

### Kiểm tra tính nhất quán

Khi nhiều file hoặc tài nguyên phụ thuộc nhau, tạo backup theo một release/version nhất quán. Ví dụ:

- Prometheus rules tham chiếu recording rules cùng release.
- Alertmanager routes tham chiếu receiver có tồn tại.
- Grafana policies tham chiếu contact points đúng UID.
- Dashboard datasource UID khớp datasource được provision.
- On-call integration key khớp service/receiver đích.

Một loạt export lấy ở những thời điểm khác nhau có thể tạo thành bộ backup không tương thích. Ghi timestamp và version cho từng artifact; nếu không thể snapshot đồng thời, ghi rõ thứ tự và dependency.

## 6. Bảo vệ backup và secrets

### Mã hóa và kiểm soát truy cập

Backup có thể chứa topology, tên service, URL nội bộ, rule và thông tin vận hành nhạy cảm. Vì vậy:

- Mã hóa khi truyền và khi lưu.
- Giới hạn quyền đọc, ghi, xóa và restore theo vai trò.
- Dùng tài khoản backup riêng với quyền tối thiểu.
- Bật audit log cho thao tác export, download và restore.
- Tách quyền quản trị production khỏi quyền xóa backup.
- Kiểm tra quyền truy cập định kỳ và thu hồi quyền không còn cần.

### Không nhúng secret vào cấu hình xuất

Ưu tiên lưu secret reference thay vì giá trị:

~~~yaml
receivers:
  - name: commerce-oncall
    webhook_url_ref: "secret://production/alerting/commerce-webhook"
    credential_version: "v12"
~~~

Đây là biểu diễn tham khảo; Alertmanager hoặc Grafana không nhất thiết hỗ trợ cú pháp secret reference này trực tiếp. Pipeline triển khai phải resolve reference từ secret manager ở runtime hoặc lúc deploy, không ghi giá trị bí mật vào artifact.

Nếu công cụ export chứa secret, cần lọc hoặc mã hóa file trước khi lưu. Kiểm tra kỹ nội dung export vì một số API có thể trả masked value, một số chỉ trả reference, và một số không export secret.

### Khôi phục secret và rotation

Trong một sự cố, secret có thể đã bị revoke hoặc rotate. Restore bản secret cũ không đảm bảo integration hoạt động. Quy trình cần:

1. Khôi phục secret reference hoặc credential từ nguồn được phê duyệt.
2. Kiểm tra secret còn hiệu lực và đúng scope.
3. Nếu nghi ngờ lộ secret, tạo credential mới thay vì restore credential cũ.
4. Cập nhật receiver/contact point.
5. Gửi test notification tới test endpoint.
6. Thu hồi credential cũ sau khi cutover hoàn tất.

Không in token hoặc webhook URL có credential vào log của restore job.

## 7. Kiểm tra backup trước khi cần dùng

### Backup thành công không có nghĩa backup dùng được

Một job có thể trả exit code 0 nhưng:

- File export rỗng hoặc thiếu một số resource.
- Snapshot không nhất quán.
- API chỉ export dashboard mà bỏ qua alert rules.
- Secret bị che hoặc thiếu.
- File bị hỏng hoặc không giải mã được.
- Artifact dùng schema không tương thích với phiên bản hiện tại.
- Backup không thể truy cập vì credential hoặc encryption key bị mất.

### Kiểm tra tự động sau mỗi backup

Thực hiện:

- Xác nhận artifact tồn tại và kích thước không bất thường.
- Tạo manifest liệt kê file, version, timestamp và owner.
- Tính checksum để phát hiện thay đổi ngoài ý muốn.
- Kiểm tra cấu trúc JSON/YAML hoặc schema export.
- Chạy validator phù hợp nếu artifact là cấu hình.
- Xác nhận encryption và khả năng đọc metadata.
- Ghi trạng thái backup và lỗi vào hệ thống monitoring độc lập.

Ví dụ manifest:

~~~yaml
backup:
  id: alerting-config-2026-12-01T0200Z
  created_at: "2026-12-01T02:00:00Z"
  environment: production
  source_version: "release-2026.12.01"
  artifacts:
    - name: prometheus-rules
      path: prometheus/rules.tar.gz
      sha256: "replace-with-real-checksum"
      owner: observability
    - name: alertmanager-config
      path: alertmanager/config.tar.gz
      sha256: "replace-with-real-checksum"
      owner: observability
    - name: grafana-provisioning
      path: grafana/provisioning.tar.gz
      sha256: "replace-with-real-checksum"
      owner: observability
    - name: oncall-config-export
      path: oncall/config-export.json
      sha256: "replace-with-real-checksum"
      owner: oncall-platform
  secrets:
    stored_in: "approved-secret-manager"
    reference_manifest: "secrets/references.yml"
~~~

Checksum trong ví dụ chỉ là placeholder. Pipeline phải tính giá trị thật và xác minh lại trước restore.

### Theo dõi backup bằng hệ thống độc lập

Không chỉ dùng alert trong chính nền tảng đang được backup. Nếu Grafana Cloud bị lỗi hoặc Alertmanager mất config, cảnh báo backup thất bại ở đó có thể cũng không gửi được.

Có thể gửi backup job status tới một hệ thống độc lập, lưu audit log ngoài cluster hoặc dùng kiểm tra định kỳ từ control plane khác. Đặt cảnh báo cho:

- Backup quá hạn.
- Artifact thiếu hoặc kích thước bất thường.
- Checksum mismatch.
- Encryption key không truy cập được.
- Restore test thất bại.
- Retention hoặc storage quota sắp cạn.

## 8. Chuẩn bị môi trường khôi phục

### Có môi trường restore độc lập

Ưu tiên một sandbox hoặc staging có thể dựng lại các thành phần cần thiết mà không gửi page tới người trực production. Môi trường này nên có:

- Phiên bản Prometheus, Alertmanager và Grafana tương thích.
- Test receiver hoặc mock webhook.
- Test on-call service/schedule.
- Secret test riêng.
- Datasource và metric mẫu hoặc synthetic data.
- Network path tới các endpoint giả lập.
- Quyền hạn tương đương cần thiết nhưng không dùng credential production.

Không thử restore cấu hình production trực tiếp lên hệ thống đang phục vụ incident. Một route sai có thể gửi page hàng loạt hoặc silence nhầm alert quan trọng.

### Ghi nhận phụ thuộc và thứ tự khởi động

Một thứ tự khôi phục thường gặp:

1. Storage, network, DNS, identity và secret manager.
2. Collector/exporter hoặc remote write/ingest path.
3. Prometheus hoặc rule evaluator và recording rules.
4. Alert rules.
5. Alertmanager hoặc Grafana notification policies.
6. Contact points và integration credentials.
7. On-call schedule, escalation và incident routing.
8. Dashboards, runbooks và liên kết điều tra.
9. Synthetic test và end-to-end notification test.

Thứ tự thực tế phụ thuộc kiến trúc. Ví dụ, nếu Grafana Cloud là evaluator và notification authority, không cần dựng Alertmanager như một dependency bắt buộc. Điều quan trọng là phục hồi các thành phần nền tảng trước thành phần phụ thuộc chúng.

### Có recovery mode

Trong lúc restore:

- Dùng test receiver hoặc tạm route page sang nhóm kiểm thử.
- Không bật lại tất cả rule cùng lúc nếu chưa kiểm tra grouping và inhibition.
- Tránh tạo silence rộng chỉ để ngăn notification khi restore.
- Đánh dấu rõ trạng thái recovery và người điều phối.
- Giữ alert quan trọng có một đường kiểm tra độc lập.
- Chuyển sang receiver production sau khi xác nhận routing và ownership.

Recovery mode phải có thời hạn và điều kiện thoát rõ ràng. Không để test receiver hoặc suppression tạm thời tồn tại sau khi restore hoàn tất.

## 9. Quy trình khôi phục hệ thống cảnh báo

### Bước 1 — Xác định sự cố và phạm vi mất mát

Ghi:

- Thành phần nào không hoạt động hoặc cấu hình nào bị mất?
- Dữ liệu metric còn được thu thập không?
- Rule evaluator có chạy không?
- Notification có gửi được không?
- On-call receiver có nhận event không?
- Thay đổi gần nhất hoặc backup nào có thể liên quan?
- Có nghi ngờ credential bị lộ hoặc bị revoke không?

Không restore toàn bộ stack nếu chỉ một receiver bị sai. Chọn phạm vi nhỏ nhất đủ để phục hồi.

### Bước 2 — Chọn điểm khôi phục

Chọn artifact dựa trên:

- Thời điểm cuối cùng cấu hình được xác nhận tốt.
- Version tương thích với phần mềm hiện tại.
- Thay đổi hợp lệ đã triển khai sau thời điểm backup.
- RPO và RTO.
- Tình trạng secret và integration.
- Khả năng khôi phục các phụ thuộc.

Nếu lỗi do một thay đổi cấu hình mới, có thể rollback về commit trước đó. Nếu storage hoặc account bị mất, cần restore từ backup độc lập.

### Bước 3 — Xác minh artifact và quyền

Trước khi import:

1. Xác minh checksum.
2. Kiểm tra artifact không rỗng và đúng manifest.
3. Giải mã bằng key được phê duyệt.
4. Xác nhận version/schema tương thích.
5. Kiểm tra owner và môi trường đích.
6. Resolve secret references và xác minh credential.
7. Review diff để biết cấu hình nào sẽ bị thêm, sửa hoặc xóa.

Không ghi đè cấu hình production bằng một bộ backup không rõ nguồn gốc hoặc chưa kiểm tra.

### Bước 4 — Khôi phục theo từng lớp

Triển khai cấu hình nền tảng trước, sau đó rule, routing và receiver. Với mỗi lớp:

- Apply cấu hình.
- Chạy validator.
- Kiểm tra service health và logs.
- Kiểm tra resource đã xuất hiện đúng.
- Xác nhận owner và quyền.
- Ghi lại version được restore.

Tránh restore mọi thứ bằng một thao tác lớn nếu không thể biết thành phần nào thất bại. Khôi phục theo lớp giúp khoanh vùng và rollback dễ hơn.

### Bước 5 — Kiểm tra trạng thái hiện tại

Sau khi evaluator chạy:

- Xác nhận targets và data source đang cập nhật.
- Xác nhận recording rules có sample.
- Xác nhận alert rules được load và không có evaluation error.
- Xác nhận alert hiện tại phản ánh metric hiện tại.
- Xác nhận route, receiver và grouping.
- Kiểm tra silence, mute timing và inhibition không chặn nhầm.
- Kiểm tra không có route mặc định gửi page sai team.

Nếu có alert đang firing trước restore, xác định cách hệ thống đánh giá lại. Không dựa vào trạng thái notification cũ để kết luận alert đã resolve.

### Bước 6 — Kiểm thử notification end-to-end

Tạo một alert test có label và annotation đại diện, rồi xác minh:

1. Rule evaluator tạo alert.
2. Alert tới đúng router.
3. Grouping/dedup hoạt động như dự kiến.
4. Receiver nhận notification.
5. Nội dung summary, severity, service, region và runbook link đúng.
6. Người trực test có thể acknowledge.
7. Escalation được kích hoạt khi không acknowledge trong môi trường thử nghiệm.
8. Resolve event được gửi và trạng thái incident cập nhật.

Dùng test receiver và test schedule. Không gửi page thử tới số điện thoại hoặc lịch trực production nếu chưa có cửa sổ diễn tập được phê duyệt.

### Bước 7 — Chuyển lại production và theo dõi

Sau khi test pass:

- Chuyển receiver về production theo change plan.
- Bật rule theo nhóm ưu tiên.
- Xác nhận không có notification trùng.
- Kiểm tra page delivery và acknowledgement.
- Theo dõi alert evaluation errors, webhook failures và receiver health.
- Xác nhận dashboard/runbook có thể truy cập.
- Gỡ recovery mode và test-only routes.
- Ghi thời gian hoàn tất, RPO/RTO thực tế và vấn đề còn lại.

## 10. Kiểm tra cấu hình trước khi deploy hoặc restore

### Prometheus rules và configuration

Ví dụ kiểm tra:

~~~bash
promtool check rules prometheus/rules/
promtool check config prometheus/prometheus.yml
~~~

Các lệnh cần chạy bằng phiên bản promtool tương thích với Prometheus đang dùng. Chúng kiểm tra cú pháp và một số cấu trúc, nhưng không chứng minh route tới receiver hoặc SLO logic là chính xác. Cần có test expression và end-to-end test riêng.

### Alertmanager configuration

Ví dụ:

~~~bash
amtool check-config alertmanager/alertmanager.yml
~~~

Sau khi validate, kiểm tra template files, receiver references, route tree, inhibition và time intervals. Cấu hình parse thành công không đảm bảo webhook credential còn hiệu lực hoặc người trực có thể nhận page.

### Grafana và SaaS configuration

Tùy phương thức quản lý:

- Validate provisioning files và JSON/YAML.
- Kiểm tra dashboard JSON có datasource UID hợp lệ.
- Kiểm tra alert rule query, labels và evaluation behavior.
- Kiểm tra contact point và notification policy references.
- So sánh export hiện tại với version được quản lý.
- Gửi test notification tới endpoint thử nghiệm.

Với API, kiểm tra response code, pagination, quyền và resource UID. Export một phần thành công không có nghĩa mọi resource đã được backup.

### Infrastructure as Code

Nếu dùng Terraform hoặc công cụ IaC:

- Pin provider/module version.
- Lưu state theo chính sách bảo vệ riêng.
- Kiểm tra plan trước apply.
- Không lưu secret plaintext trong state hoặc artifact.
- Xác minh import/adoption của tài nguyên đã tồn tại.
- Kiểm tra drift và tài nguyên bị xóa ngoài ý muốn.

Không apply một plan restore nếu nó định xóa contact point, rule hoặc policy chưa được xác định rõ.

## 11. Thiết kế bài kiểm thử khôi phục

Một bài restore test cần có mục tiêu, phạm vi, điều kiện thành công và bằng chứng.

### Các cấp độ kiểm thử

| Cấp | Mục tiêu | Ví dụ |
|---|---|---|
| Artifact check | Backup đọc được và toàn vẹn | Checksum, schema, decrypt |
| Component restore | Một thành phần có thể khôi phục độc lập | Restore Alertmanager config trong sandbox |
| Integration test | Các thành phần giao tiếp đúng | Prometheus alert tới Alertmanager rồi test receiver |
| End-to-end recovery | Người trực nhận và acknowledge được | Synthetic alert, on-call test schedule và escalation |
| Disaster recovery exercise | Khôi phục từ mất nền tảng hoặc account/region | Dựng lại alert stack từ backup độc lập |

Chỉ chạy artifact check là chưa đủ. Cần định kỳ thực hiện ít nhất một bài component restore và một bài end-to-end.

### Ma trận kịch bản

| Kịch bản | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Mất alert rules | Restore rule bundle từ Git/backup | Rules load, evaluation không lỗi |
| Alertmanager config hỏng | Restore routes, receivers, templates | Test alert đi đúng receiver |
| Contact point mất credential | Resolve hoặc rotate secret | Test notification thành công |
| Grafana policy bị xóa | Import/provision policies và contact points | Rule match đúng policy |
| Dashboard mất datasource UID | Restore datasource và dashboard | Query hoạt động và panel có dữ liệu |
| On-call schedule sai | Restore rotation và timezone | Test page tới responder đúng |
| Silence state không nhất quán | Review/restore state theo policy | Không che alert mới hoặc critical |
| Storage hỏng | Restore snapshot hoặc dựng mới evaluator | Service chạy và rule/data cần thiết có sẵn |
| Backup checksum sai | Thử verify artifact | Pipeline từ chối artifact và cảnh báo |
| Secret bị revoke | Rotate và cập nhật receiver | Test endpoint pass, secret cũ không dùng |
| Sai lệch cấu hình UI/Git | So sánh drift | Source of truth được áp dụng có review |
| Khôi phục toàn pipeline | Synthetic alert end-to-end | Delivery, acknowledgement, escalation và resolve pass |

### Tiêu chí pass/fail

Đặt tiêu chí đo được trước khi diễn tập:

- Tất cả artifact bắt buộc có mặt và checksum hợp lệ.
- Cấu hình được restore trong RTO.
- Mất cấu hình không vượt RPO.
- Không có rule critical bị thiếu.
- Test alert tới đúng receiver và đúng owner.
- Acknowledge và escalation đúng response target.
- Notification resolved được xử lý đúng.
- Không có duplicate page ngoài dự kiến.
- Không có silence/mute time vô tình chặn alert quan trọng.
- Runbook và dashboard links truy cập được.

Nếu một tiêu chí không đạt, ghi rõ phần nào chưa khôi phục và điều kiện nào phải khắc phục trước khi tuyên bố recovery hoàn tất.

## 12. Đo RPO, RTO và độ tin cậy của quy trình backup

Theo dõi:

- Thời gian từ thay đổi cấu hình tới backup/version được lưu.
- Tuổi của backup gần nhất.
- Tỷ lệ backup job thành công.
- Tỷ lệ artifact vượt checksum/schema validation.
- Tỷ lệ restore test thành công.
- Thời gian thực tế để restore từng thành phần.
- Thời gian từ alert firing tới notification delivery sau restore.
- Thời gian tới acknowledgement và escalation.
- Số rule hoặc receiver bị thiếu sau restore.
- Số lần drift giữa source of truth và nền tảng đang chạy.

Một backup có tuổi 24 giờ có thể đủ cho dashboard ít thay đổi nhưng không đủ cho on-call schedule hoặc contact point vừa đổi. Đánh giá RPO theo từng loại tài sản thay vì đặt một lịch chung cho toàn hệ thống.

## 13. Ví dụ recovery record

YAML dưới đây là mẫu ghi nhận diễn tập, không phải schema bắt buộc của một sản phẩm:

~~~yaml
alerting_recovery_test:
  id: "DR-ALERT-2026-12-01"
  environment: production-like-sandbox
  started_at: "2026-12-01T02:00:00Z"
  completed_at: "2026-12-01T02:24:00Z"

  objectives:
    rpo_minutes: 15
    rto_minutes: 30

  restore_point:
    config_release: "alerting-config-v42"
    backup_id: "alerting-config-2026-12-01T0200Z"
    checksum_verified: true

  components:
    prometheus_rules: restored
    alertmanager_config: restored
    grafana_policies: restored
    contact_points: restored
    oncall_schedule: restored
    dashboards: restored

  tests:
    rule_evaluation: pass
    route_match: pass
    test_notification_delivery: pass
    acknowledgement: pass
    escalation: pass
    resolved_notification: pass
    duplicate_page_check: pass
    runbook_links: pass

  result:
    status: pass
    actual_rto_minutes: 24
    actual_rpo_minutes: 8
    gaps:
      - "One dashboard panel required datasource UID correction"
    owner: observability-oncall
    follow_up_ticket: OBS-1842
~~~

Số liệu và ID trong ví dụ là giả định. Một recovery record thực tế cần liên kết tới backup manifest, change record, log của test receiver và bằng chứng acknowledgement.

## 14. Các lỗi khôi phục thường gặp

- **Chỉ backup file rules:** quên route, receiver, template và secret.
- **Chỉ export dashboard:** thiếu alert rules, notification policies hoặc datasource configuration.
- **Lưu secret plaintext:** làm backup trở thành nguồn rò rỉ credential.
- **Không backup lịch trực:** alert được gửi nhưng không có responder đúng.
- **Restore phiên bản không tương thích:** schema hoặc API resource không được chấp nhận.
- **Không kiểm tra dependency:** rule load nhưng recording rule hoặc datasource không có dữ liệu.
- **Khôi phục silence cũ không review:** alert mới bị suppress ngoài dự kiến.
- **Dùng receiver production khi test:** diễn tập tạo page thật hoặc đánh thức sai người.
- **Chỉ kiểm tra health endpoint:** không phát hiện notification delivery hoặc escalation hỏng.
- **Không kiểm tra resolved event:** incident có thể bị giữ mở hoặc đóng sai.
- **Không đo RPO/RTO:** không biết backup có đáp ứng mục tiêu.
- **Không diễn tập:** tới khi sự cố xảy ra mới phát hiện key giải mã hoặc quyền restore không còn.

## 15. Quy trình vận hành định kỳ

### Hằng ngày hoặc theo lịch backup

1. Kiểm tra job backup và artifact manifest.
2. Kiểm tra checksum, kích thước và thời điểm.
3. Kiểm tra storage capacity và retention.
4. Xác nhận backup được sao chép sang vị trí độc lập.
5. Gửi trạng thái tới hệ thống giám sát độc lập.

### Sau mỗi thay đổi cấu hình quan trọng

1. Review và merge thay đổi theo quy trình.
2. Chạy validator.
3. Deploy có kiểm soát.
4. Kiểm tra rule, route và notification.
5. Gắn version hoặc commit với release.
6. Tạo snapshot/export nếu loại tài sản không được quản lý đầy đủ bằng Git.

### Hằng tháng hoặc theo chu kỳ DR

1. Restore một bộ artifact vào sandbox.
2. Kiểm tra các thành phần và dependency.
3. Gửi synthetic alert qua toàn bộ pipeline.
4. Kiểm tra acknowledgement, escalation và resolve.
5. Đo RTO/RPO thực tế.
6. Ghi gap và giao owner/deadline.

### Sau upgrade hoặc migration nền tảng

Kiểm tra export/import compatibility, UID/resource mapping, API permissions, secret references, notification template và các thay đổi semantics. Cập nhật restore runbook nếu quy trình đã thay đổi.

## 16. Checklist bảo toàn và khôi phục

- [ ] Có inventory các thành phần Prometheus, Alertmanager, Grafana, on-call và integrations.
- [ ] Đã phân biệt declarative config với runtime state và telemetry history.
- [ ] Mỗi loại cấu hình có source of truth, owner và version.
- [ ] Backup bao gồm rule, routing, templates, contact points, policies, dashboards và schedule cần thiết.
- [ ] Secret được tham chiếu từ secret manager và backup theo chính sách mã hóa riêng.
- [ ] Có RPO/RTO cho từng tài sản quan trọng.
- [ ] Backup có retention, bản sao độc lập và quyền xóa tách biệt.
- [ ] Có manifest, checksum và validation sau backup.
- [ ] Backup status được giám sát ngoài nền tảng đang được backup.
- [ ] Có sandbox và test receiver cho restore exercise.
- [ ] Có thứ tự khôi phục và dependency map.
- [ ] Có bước review diff trước khi ghi đè cấu hình.
- [ ] Có validator cho Prometheus, Alertmanager, Grafana/IaC.
- [ ] End-to-end test bao gồm delivery, acknowledgement, escalation và resolve.
- [ ] Kiểm tra silence, inhibition, grouping và duplicate page sau restore.
- [ ] Có recovery record, số đo RPO/RTO, gap và follow-up owner.

## 17. Bài tập thực hành

Giả sử một lần thay đổi sai đã làm Alertmanager không còn route tới Commerce on-call. Prometheus vẫn scrape metric và rules vẫn firing; Grafana dashboard vẫn hiển thị dữ liệu. Một alert checkout quan trọng không tạo được page. Bạn cần khôi phục cấu hình từ backup gần nhất.

Hãy lập kế hoạch:

1. Xác định thành phần nào bị lỗi và những phần nào vẫn hoạt động.
2. Tìm source of truth và backup gần nhất; xác minh version, timestamp và checksum.
3. Xác định RPO/RTO và chọn restore point phù hợp.
4. Kiểm tra route tree, receiver, secret reference, team ownership và escalation policy.
5. Restore trong sandbox hoặc dùng test receiver trước.
6. Chạy validator cho Alertmanager config và kiểm tra template.
7. Tạo synthetic alert có labels tương ứng với route Commerce.
8. Xác minh notification delivery, acknowledgement, escalation và resolved event.
9. Lập cutover/rollback plan để chuyển route production mà không gửi page trùng.
10. Ghi actual RTO/RPO, gap và follow-up.

Thử thêm tình huống secret webhook đã bị revoke và tình huống silence cũ vẫn còn hiệu lực. Giải thích cách khôi phục notification mà không đưa credential cũ vào backup hoặc vô tình suppress alert mới.

## Kết luận

Bảo toàn cấu hình cảnh báo đòi hỏi quản lý cả định nghĩa rule, routing, receiver, template, dashboard, lịch trực và secret; đồng thời phân biệt các cấu hình khai báo với runtime state và lịch sử telemetry. Backup cần được version hóa, mã hóa, kiểm tra tính toàn vẹn và lưu độc lập. Restore phải theo thứ tự dependency, có validation và được thử qua toàn bộ đường truyền tới người trực.

Một hệ thống chỉ có thể được xem là có khả năng khôi phục khi đội vận hành đã diễn tập và chứng minh được: alert được đánh giá đúng, route tới đúng người, notification được giao, acknowledgement và escalation hoạt động, và trạng thái resolved được xử lý chính xác. Kiểm thử restore định kỳ biến backup từ một file được lưu thành năng lực phục hồi có thể đo lường.
