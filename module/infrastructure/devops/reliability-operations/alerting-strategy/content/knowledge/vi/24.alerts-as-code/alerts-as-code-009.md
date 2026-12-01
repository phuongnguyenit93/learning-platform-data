# Quản lý bí mật kênh gửi bên ngoài tệp cấu hình

Cấu hình cảnh báo thường cần thông tin xác thực để gửi notification tới Slack, Microsoft Teams, PagerDuty, email, webhook hoặc SMS provider. Nếu lưu webhook URL, routing key, API token hay SMTP password trực tiếp trong YAML rồi commit vào Git, bất kỳ ai có quyền đọc repository, bản sao lưu hoặc build artifact có thể lấy được credential đó. Một webhook URL đôi khi đã chứa token trong chính URL; hãy xem nó như mật khẩu.

Trong **DEVOPS_ALERTING_STRATEGY**, quản lý bí mật kênh gửi là một phần của độ tin cậy và an toàn của notification pipeline. Cấu hình cần mô tả receiver, routing và đường dẫn tham chiếu tới secret; hệ thống runtime lấy giá trị thật từ secret manager hoặc workload identity theo quyền tối thiểu. Bài học này tập trung vào cách giữ credential ngoài tệp cấu hình được quản lý bằng mã, cấp quyền đúng phạm vi, xoay vòng mà không làm gián đoạn cảnh báo và xử lý khi secret bị lộ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện credential trong cấu hình notification, kể cả webhook URL có token nhúng.
2. Phân biệt secret value với secret reference và cấu hình không nhạy cảm.
3. Chọn secret manager, workload identity hoặc file mount phù hợp với nền tảng.
4. Cấu hình Alertmanager để đọc secret từ file khi phiên bản và receiver hỗ trợ.
5. Tránh rò rỉ secret qua Git, CI/CD, environment, log, container image và IaC state.
6. Thiết kế quyền truy cập tối thiểu, phân tách môi trường và audit.
7. Xoay vòng, thu hồi và khôi phục credential an toàn.
8. Kiểm thử notification path mà không để lộ giá trị bí mật.

## 1. Những gì được xem là bí mật của kênh gửi?

Secret là dữ liệu mà người sở hữu có thể dùng để xác thực, gửi thông báo, đọc dữ liệu hoặc thực hiện hành động thay mặt hệ thống. Với notification channel, các loại phổ biến gồm:

| Loại | Ví dụ | Vì sao phải bảo vệ |
|---|---|---|
| Webhook URL | Slack/Teams incoming webhook URL | Token thường nằm trong đường dẫn URL; người có URL có thể gửi thông điệp vào channel |
| Routing/integration key | PagerDuty Events API routing key | Có thể kích hoạt page hoặc tạo incident trong service |
| API token | Chat/SMS/voice provider token | Cho phép gọi API hoặc tiêu thụ quota trả phí |
| SMTP credential | Username/password hoặc app password | Có thể gửi email giả mạo hoặc spam |
| OAuth client secret | Client secret dùng lấy access token | Có thể đổi lấy token với quyền được cấp |
| Private key | Khóa ký hoặc khóa TLS client | Có thể mạo danh workload hoặc xác thực tùy hệ thống |
| Bot token | Telegram/chat bot token | Có thể điều khiển bot và truy cập phạm vi được cấp |
| URL có query token | Endpoint kèm `?token=...` | Token vẫn là credential dù nhìn giống URL cấu hình |

Không phải mọi thông tin trong receiver đều là secret. Channel name, receiver name, service label, timeout, severity, public certificate và tên secret reference thường không cần giữ bí mật. Tuy nhiên, hostname nội bộ hoặc cấu trúc hạ tầng có thể là thông tin nhạy cảm theo chính sách tổ chức; hãy phân loại theo threat model riêng.

Quy tắc thực tế: nếu ai đó có thể dùng giá trị đó để gửi notification, gọi API, tạo page, truy cập tài nguyên hoặc giả danh workload, hãy quản lý nó như secret.

## 2. Secret value, secret reference và cấu hình

Ba khái niệm cần tách biệt:

| Thành phần | Ví dụ | Nơi lưu phù hợp |
|---|---|---|
| **Secret value** | Giá trị webhook URL hoặc API key thật | Secret manager, vault hoặc secret store được kiểm soát |
| **Secret reference** | Tên `prod/alerting/slack-webhook` hoặc đường dẫn file mount | Repository cấu hình, manifest triển khai |
| **Non-secret configuration** | Tên receiver, channel, group interval, service routing | Repository cấu hình và Git review |

Ví dụ cấu hình có thể ghi đường dẫn file:

~~~yaml
receivers:
  - name: platform-chat
    slack_configs:
      - api_url_file: /var/run/secrets/alerting/slack-webhook-url
        channel: "#platform-alerts"
        send_resolved: true
~~~

Giá trị webhook thực tế nằm trong file được mount tại runtime. Repository chỉ chứa đường dẫn tới file. Trường `api_url_file` là ví dụ cho các phiên bản/schema Alertmanager có hỗ trợ trường này; hãy xác minh tài liệu của đúng phiên bản đang chạy trước khi áp dụng.

Với receiver hỗ trợ trường file tương ứng, một routing key có thể được tham chiếu như sau:

~~~yaml
receivers:
  - name: incident-pager
    pagerduty_configs:
      - routing_key_file: /var/run/secrets/alerting/pagerduty-routing-key
        send_resolved: true
~~~

Tên field `routing_key_file` và các biến thể `*_file` phụ thuộc phiên bản, receiver và schema. Không tự suy ra rằng mọi field có secret đều có phiên bản file. Kiểm tra cấu hình bằng đúng binary/version đang triển khai và xác nhận hành vi đọc file khi reload.

**Không giả định Alertmanager tự mở rộng biến môi trường trong mọi chuỗi YAML.** Cú pháp như `$ALERT_TOKEN` có thể được giữ nguyên như văn bản nếu phiên bản hoặc wrapper không hỗ trợ expansion. Chỉ dùng cơ chế interpolation khi tài liệu của runtime xác nhận; không tạo một bước thay thế bí mật thiếu kiểm soát.

## 3. Nguyên tắc thiết kế quản lý secret

Một hệ thống quản lý secret cho notification nên đáp ứng các nguyên tắc sau:

- **Không commit secret value:** không lưu token thật trong YAML, JSON, Helm values, Terraform variables hoặc file .env.
- **Least privilege:** credential chỉ có quyền gửi vào đúng channel/service cần thiết, không dùng token quản trị toàn tổ chức.
- **Tách môi trường:** development, staging và production dùng credential riêng.
- **Tách receiver:** Slack, PagerDuty, SMTP và webhook dùng secret riêng; không tái sử dụng cùng một token cho nhiều tích hợp.
- **Short-lived khi có thể:** ưu tiên workload identity/OIDC và token ngắn hạn thay cho API key tồn tại lâu.
- **Runtime injection:** chỉ workload cần gửi notification mới được truy cập secret.
- **Audit:** ghi nhận danh tính workload, secret version, thời điểm đọc và thao tác rotation; không ghi giá trị secret.
- **Rotation và revocation:** có quy trình thay khóa, xác nhận hoạt động rồi thu hồi khóa cũ.
- **Fail closed:** secret thiếu hoặc không hợp lệ phải làm integration báo lỗi rõ ràng; không gửi request với credential rỗng hoặc fallback sang token mặc định.
- **Không tiết lộ trong diagnostics:** log chỉ nêu secret reference, version hoặc loại lỗi, không in giá trị.

## 4. Chọn nơi lưu và phân phối secret

Tùy hạ tầng, có thể chọn một trong các mô hình sau:

| Mô hình | Cách hoạt động | Phù hợp khi |
|---|---|---|
| Secret manager tập trung | Workload xác thực bằng identity rồi đọc secret theo path/version | Có nhiều service, cần audit, rotation và policy tập trung |
| Vault hoặc hệ thống tương đương | Cấp secret tĩnh hoặc dynamic theo policy | Cần kiểm soát truy cập chi tiết, lease và audit |
| Cloud secret store | Workload dùng IAM/workload identity lấy secret từ dịch vụ quản lý | Chạy trên cloud và có identity native |
| Kubernetes Secret được đồng bộ | Controller lấy secret từ external store rồi tạo/mount vào pod | Workload chạy trên Kubernetes và cần tích hợp với volume |
| Secret file được provision khi deploy | Deployment system cấp file vào filesystem runtime có quyền hạn chế | Hạ tầng nhỏ hoặc có quy trình provisioning được kiểm soát |

Không chọn nơi lưu chỉ vì nó tiện cho pipeline. Hãy xem xét encryption at rest/in transit, RBAC, audit, backup, rotation, vùng hoạt động, khả năng phục hồi và cách thu hồi quyền khi workload bị xâm nhập.

Ưu tiên workload identity hoặc federation khi provider hỗ trợ. Ví dụ, workload trên cloud có thể dùng service account được liên kết với IAM role để đọc đúng secret path. Cách này tránh phải nhúng một access key dài hạn chỉ để tải một webhook token khác.

## 5. Phân phối secret vào Alertmanager runtime

Một luồng điển hình:

~~~mermaid
flowchart TD
    A[Secret manager] --> B[Workload identity xác thực]
    B --> C[Secret agent hoặc CSI/controller]
    C --> D[Read-only secret file trong runtime]
    E[Git repository: receiver và file reference] --> F[Alertmanager config]
    D --> F
    F --> G[Alertmanager gửi notification]
    G --> H[Slack / PagerDuty / webhook provider]
    I[Audit log không chứa secret value] --- A
~~~

Repository chứa receiver, routing và file path. Deployment platform cấp quyền cho workload đọc đúng secret. Secret được mount hoặc cung cấp trong runtime; Alertmanager đọc nó theo cơ chế mà phiên bản hiện tại hỗ trợ.

Một số điểm cần kiểm tra:

- Secret file có được mount read-only không?
- File có quyền đọc giới hạn cho đúng user/group chạy Alertmanager không?
- Container có chạy bằng non-root user phù hợp không?
- Secret agent có ghi file tạm hoặc log giá trị không?
- Khi secret version đổi, file được cập nhật theo cách nào?
- Alertmanager có cần reload/restart để đọc giá trị mới không?
- Nếu secret manager không truy cập được, notification hiện hành và quá trình rotation sẽ hành xử ra sao?

Không giả định mọi ứng dụng tự đọc lại file khi nội dung thay đổi. Hãy thử nghiệm hành vi reload/restart của đúng phiên bản và receiver.

## 6. Ví dụ Kubernetes với external secret reference

Với Kubernetes, có thể dùng một controller như External Secrets Operator hoặc CSI driver để đồng bộ secret từ secret manager. Manifest dưới đây chỉ minh họa tham chiếu; tên provider, quyền IAM và schema phải được điều chỉnh theo nền tảng.

~~~yaml
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: alerting-channel-credentials
  namespace: monitoring
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: production-secret-store
    kind: ClusterSecretStore
  target:
    name: alerting-channel-credentials
    creationPolicy: Owner
  data:
    - secretKey: slack-webhook-url
      remoteRef:
        key: prod/alerting/slack-webhook-url
    - secretKey: pagerduty-routing-key
      remoteRef:
        key: prod/alerting/pagerduty-routing-key
~~~

Pod có thể mount Kubernetes Secret vào một thư mục chỉ đọc:

~~~yaml
spec:
  template:
    spec:
      containers:
        - name: alertmanager
          image: prom/alertmanager:<PINNED_VERSION>
          volumeMounts:
            - name: alerting-credentials
              mountPath: /var/run/secrets/alerting
              readOnly: true
      volumes:
        - name: alerting-credentials
          secret:
            secretName: alerting-channel-credentials
            defaultMode: 0400
~~~

Đây là cấu trúc minh họa, không phải manifest hoàn chỉnh cho mọi chart hoặc operator. Cần bảo đảm UID/GID của container có thể đọc file với mode đã chọn. Nếu dùng Helm, chỉ đưa secret name hoặc external reference vào values; không đưa secret value vào values file được commit.

Kubernetes Secret mặc định được biểu diễn dưới dạng base64 trong API, và base64 không phải mã hóa. Bật encryption at rest cho etcd, giới hạn RBAC, kiểm soát quyền đọc Secret, bảo vệ backup và audit việc truy cập. Nếu dùng CSI mount trực tiếp từ external store, đánh giá quyền node/plugin và vòng đời file theo driver.

## 7. CI/CD và GitOps không được trở thành nơi rò rỉ secret

Pipeline có thể cần kiểm tra cấu hình và triển khai receiver, nhưng không nên ghi credential vào artifact hoặc log.

Thực hành phù hợp:

- Dùng secret store được bảo vệ của CI hoặc workload identity federation để cấp quyền lấy secret.
- Chỉ cấp secret cho protected branch, environment và deployment job đáng tin cậy.
- Không cấp production secret cho workflow chạy từ fork hoặc pull request không tin cậy.
- Không bật shell tracing (`set -x`) quanh bước xử lý credential.
- Không in toàn bộ environment hoặc dump object cấu hình có chứa secret.
- Không truyền token trên command line vì có thể xuất hiện trong process list, audit log hoặc shell history.
- Không đóng gói secret vào Docker build context, image layer, cache hoặc artifact.
- Dùng secret scanning và policy check trước khi merge.
- Tách quyền deploy khỏi quyền đọc secret; người review cấu hình không nhất thiết cần xem secret value.

Ví dụ bước kiểm tra cấu hình chỉ cần đường dẫn file:

~~~yaml
steps:
  - name: Validate alert configuration
    run: |
      amtool check-config ./alertmanager.yml
~~~

Bước deploy có thể nhận quyền đọc secret qua identity của runner hoặc workload, sau đó provision file vào runtime. Không cần echo secret ra console để “xác nhận” đã được cấp.

Secret masking trong CI chỉ là lớp giảm rủi ro. Masking có thể thất bại nếu giá trị được encode, cắt nhỏ, biến đổi hoặc ghi qua một công cụ khác. Không coi việc log được che bằng dấu sao là lý do an toàn để in secret.

## 8. Tránh các vị trí thường làm lộ credential

| Vị trí | Vì sao rủi ro | Cách thay thế |
|---|---|---|
| YAML/JSON commit vào Git | Mọi clone, fork và lịch sử có thể giữ secret | Secret reference hoặc file path |
| .env được commit | Dễ bị thêm nhầm vào repository | Secret store; .gitignore chỉ là biện pháp phụ |
| Helm values / Kustomize patch | Thường được lưu trong GitOps repo và rendered output | External secret reference |
| ConfigMap | Không được thiết kế để chứa credential | Secret store hoặc Kubernetes Secret được bảo vệ |
| Dockerfile / image layer | Secret có thể tồn tại trong layer và cache | BuildKit secret mount hoặc runtime injection |
| CI logs / debug dump | Log thường được lưu và chia sẻ rộng | Không in giá trị; chỉ log reference và status |
| Command line / shell history | Có thể bị ghi trong history và process metadata | File descriptor/secret mount hoặc secure API |
| Terraform state / plan | Giá trị nhạy cảm có thể xuất hiện trong state | Secret backend bảo vệ, hạn chế output và state access |
| Alert labels/annotations | Payload có thể đi tới nhiều người và hệ thống | Chỉ dùng identifier không nhạy cảm |
| URL trong log/proxy | Query/path token có thể bị ghi lại | Redact URL hoặc dùng reference |
| Ticket/chat paste | Nội dung có thể được lưu trữ và forward | Chỉ ghi secret ID/version và incident reference |

Thêm file vào .gitignore không xóa một secret đã commit. Xóa dòng trong commit mới cũng không thu hồi token đã lộ. Nếu credential từng xuất hiện trong Git, hãy coi nó đã bị lộ và thực hiện rotation/revocation.

## 9. Dùng environment variable khi nào?

Environment variable đôi khi là cách injection đơn giản, nhưng có thể bị lộ qua process inspection, crash dump, debug endpoint, child process hoặc log vô tình dump environment. Chúng cũng có thể tồn tại suốt vòng đời process và khó cập nhật mà không restart.

Ưu tiên theo thứ tự:

1. Workload identity lấy token ngắn hạn trực tiếp khi cần, nếu provider hỗ trợ.
2. Secret manager agent/CSI cấp file read-only trong runtime.
3. Environment variable chỉ khi ứng dụng hoặc integration yêu cầu và môi trường có kiểm soát phù hợp.

Nếu phải dùng environment variable:

- Chỉ inject vào process cần dùng.
- Không truyền tiếp cho subprocess không cần credential.
- Không log environment và không bật debug dump.
- Hạn chế quyền đọc process metadata trên host.
- Dùng token có scope hẹp và TTL ngắn.
- Xác định cách cập nhật biến khi rotation; thường cần restart/rollout có kiểm soát.
- Không dùng biến môi trường như label, annotation hoặc template output.

Đặc biệt, không giả định cấu hình Alertmanager sẽ tự thay thế placeholder môi trường. Nếu cần expansion, phải dùng cơ chế được tài liệu của runtime hỗ trợ và kiểm thử trước khi triển khai.

## 10. Quyền truy cập và phân tách credential

Mỗi integration nên có credential riêng, phạm vi quyền tối thiểu và owner rõ ràng.

Ví dụ ma trận quyền:

| Identity | Secret được đọc | Quyền cần có |
|---|---|---|
| Alertmanager production | prod/alerting/slack-webhook-url | Read đúng secret Slack production |
| Alertmanager production | prod/alerting/pagerduty-routing-key | Read đúng routing key của service |
| Alertmanager staging | Secret staging tương ứng | Chỉ gửi tới channel/service thử nghiệm |
| CI config validator | Không cần secret gửi thật | Chỉ đọc repository và validate schema |
| CI deploy identity | Secret runtime theo deployment scope | Provision đúng secret vào workload |
| Developer workstation | Không có production secret mặc định | Dùng credential sandbox hoặc quy trình break-glass được duyệt |

Không dùng một token dùng chung cho tất cả môi trường. Nếu staging vô tình bị xâm nhập, credential production không nên bị ảnh hưởng. Tách cả secret path, IAM role, namespace, service account và channel đích.

Secret manager policy nên giới hạn:

- Principal nào được đọc secret.
- Được đọc path/version nào.
- Được dùng ở environment hoặc region nào.
- Có được rotate, delete hoặc change policy hay không.
- Thời hạn và điều kiện truy cập.
- Quy trình break-glass và audit sau khi sử dụng.

Người có quyền đọc secret không mặc nhiên có quyền sửa routing hoặc deploy cấu hình; người có quyền merge YAML cũng không nhất thiết cần xem credential thật.

## 11. Rotation không làm mất đường gửi cảnh báo

Credential của webhook hoặc provider có thể cần thay định kỳ, khi nhân sự thay đổi, khi token hết hạn hoặc khi có nghi ngờ lộ secret. Rotation cần tránh khoảng thời gian Alertmanager không thể gửi page.

Một quy trình có overlap nếu provider hỗ trợ nhiều credential:

1. **Tạo credential mới:** tạo token/key mới với đúng scope và channel.
2. **Lưu version mới:** ghi vào secret manager dưới version mới; không ghi vào Git.
3. **Cấp cho runtime:** cập nhật secret mount hoặc secret reference theo cơ chế triển khai.
4. **Reload/restart có kiểm soát:** áp dụng giá trị mới theo hành vi đã xác minh của Alertmanager/agent.
5. **Kiểm thử gửi:** gửi notification thử tới channel thử nghiệm hoặc test receiver; xác nhận delivery và payload.
6. **Theo dõi:** quan sát lỗi authentication, delivery failure và notification success trong khoảng đủ dài.
7. **Thu hồi credential cũ:** chỉ revoke sau khi xác nhận toàn bộ sender đã dùng credential mới.
8. **Ghi audit:** lưu người thực hiện, thời điểm, secret version và kết quả; không lưu giá trị token.

Nếu provider chỉ cho phép một credential hoạt động tại một thời điểm, lên lịch rotation, chuẩn bị rollback và có kênh liên hệ dự phòng. Không revoke khóa cũ trước khi sender mới hoạt động, trừ khi đó là phản ứng khẩn cấp với credential đã bị lộ.

Rotation định kỳ không thay thế revocation khi có sự cố. Nếu token bị lộ, cần thu hồi ngay theo khả năng của provider, chấp nhận gián đoạn có kiểm soát và chuyển sang credential mới.

## 12. Xử lý khi secret bị lộ

Khi phát hiện credential trong Git, log, ticket, chat, artifact hoặc ảnh chụp màn hình, coi đó là một security incident.

Thứ tự xử lý:

1. **Xác định loại và phạm vi:** provider, integration, environment, quyền token và thời gian có thể bị lộ.
2. **Thu hồi hoặc disable:** vô hiệu hóa credential bị lộ càng sớm càng tốt; không chỉ xóa dòng trong repository.
3. **Cấp credential mới:** tạo token mới với quyền tối thiểu và lưu trong secret manager.
4. **Khôi phục notification path:** cập nhật runtime, reload/restart và kiểm thử gửi.
5. **Giới hạn truy cập:** rà soát audit log của provider và secret manager để tìm hoạt động bất thường.
6. **Loại bỏ bản sao:** xóa khỏi file hiện tại, logs/artifacts có thể kiểm soát và lịch sử Git theo quy trình; nhớ rằng bản sao clone/cache có thể vẫn tồn tại.
7. **Thông báo owner:** báo security/platform owner và service owner theo incident policy.
8. **Phân tích nguyên nhân:** xác định vì sao secret lọt vào code review, CI, log hoặc quy trình vận hành.
9. **Thêm phòng ngừa:** secret scanning, policy gate, quyền truy cập hẹp và hướng dẫn xử lý.

Không paste lại credential vào incident ticket để chứng minh nó bị lộ. Dùng secret identifier, fingerprint an toàn hoặc provider audit event. Việc rewrite Git history có thể giảm khả năng vô tình truy cập nhưng không thay thế revoke/rotate; không thể đảm bảo mọi clone đã biến mất.

## 13. Kiểm tra cấu hình và secret mà không in giá trị

Kiểm thử nên xác nhận cấu hình tham chiếu đúng secret và notification thực sự được gửi, nhưng không đọc hoặc in secret ra terminal.

Các kiểm tra phù hợp:

- Validate Alertmanager YAML bằng đúng phiên bản amtool/binary.
- Kiểm tra secret reference tồn tại và workload identity có quyền đọc.
- Kiểm tra file mount tồn tại, không rỗng và permission phù hợp; chỉ hiển thị metadata, không hiển thị nội dung.
- Gửi test notification tới receiver/channel thử nghiệm.
- Xác nhận provider trả kết quả thành công và receiver nhận payload.
- Kiểm tra logs không có URL/token/header nhạy cảm.
- Thử secret hết hạn hoặc bị revoke trong môi trường staging để xác nhận lỗi được phát hiện.
- Kiểm tra rotation khi Alertmanager đang chạy và sau reload/restart.
- Xác minh staging không thể đọc secret production.

Ví dụ kiểm tra cấu hình:

~~~bash
amtool check-config /etc/alertmanager/alertmanager.yml
~~~

Ví dụ kiểm tra metadata file mà không in nội dung:

~~~bash
test -s /var/run/secrets/alerting/slack-webhook-url
stat -c '%a %U %G %n' /var/run/secrets/alerting/slack-webhook-url
~~~

Lệnh stat khác nhau giữa Linux distribution và hệ điều hành; dùng lệnh tương ứng của môi trường. Không dùng cat, printenv, env, set, curl -v hoặc debug dump để xác minh secret. Nếu cần thử HTTP, dùng test receiver có cơ chế che header và URL nhạy cảm trong log.

## 14. Giám sát vòng đời secret và độ tin cậy notification

Secret được bảo vệ tốt vẫn có thể hết hạn, bị revoke hoặc mất quyền đọc. Cần theo dõi vòng đời và đường giao nhận:

- Secret version hiện đang được workload sử dụng.
- Thời điểm hết hạn hoặc lịch rotation kế tiếp nếu provider cung cấp.
- Lỗi permission khi workload đọc secret.
- Lỗi authentication/authorization từ notification provider.
- Tỷ lệ notification delivery failure theo receiver.
- Thời gian từ rotation đến khi sender xác nhận dùng version mới.
- Số credential sắp hết hạn hoặc chưa được owner xác nhận.
- Kết quả test notification định kỳ.

Không tạo metric label chứa secret value, webhook URL hoặc token. Dùng tên secret reference, receiver name, environment và error class đã chuẩn hóa. Tránh đưa raw provider response vào log nếu response có thể echo URL hoặc request header.

Alert khi secret sắp hết hạn nên có owner và deadline. Nếu provider không cung cấp expiry, dùng inventory/rotation policy để theo dõi lần thay gần nhất và kỳ hạn nội bộ.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Commit webhook URL trực tiếp | Bất kỳ người có quyền đọc Git có thể gửi vào channel | Revoke/rotate và dùng secret manager |
| Đưa token vào Helm values | Secret có thể xuất hiện trong GitOps và rendered manifest | Chỉ lưu secret reference |
| Dùng cùng token cho staging và production | Môi trường ít tin cậy có thể ảnh hưởng production | Tách credential và quyền |
| Tin rằng base64 là encryption | Kubernetes Secret có thể bị đọc nếu quyền/API/etcd không được bảo vệ | Encryption at rest, RBAC và audit |
| Giả định biến môi trường tự được thay thế | Alertmanager có thể nhận nguyên chuỗi placeholder hoặc config lỗi | Dùng field file được hỗ trợ hoặc injection có tài liệu |
| In environment để debug | Credential có thể vào CI log hoặc support bundle | Log metadata và error code đã redact |
| Chỉ xóa secret khỏi commit mới | Token cũ vẫn có thể dùng từ history/clone | Revoke trước, rotate, rồi xử lý history |
| Revoke token cũ quá sớm | Notification bị gián đoạn trước khi token mới hoạt động | Dùng overlap và kiểm thử; ngoại lệ khi incident leak |
| Receiver không có test path | Lỗi credential chỉ lộ ra khi incident thật | Test notification định kỳ |
| Không audit secret access | Khó điều tra ai đã đọc hoặc thay đổi secret | Bật audit và review bất thường |

## 16. Kịch bản kiểm thử end-to-end

Trước khi đưa receiver vào production, hãy kiểm thử:

| Kịch bản | Cách thử | Kết quả mong đợi |
|---|---|---|
| Secret reference hợp lệ | Mount secret thử nghiệm và gửi test alert | Receiver nhận đúng notification |
| Secret bị thiếu | Không cấp file trong staging | Integration báo lỗi rõ; không fallback sang credential khác |
| Permission sai | Cho workload không có quyền đọc | Access denied được ghi nhận mà không lộ giá trị |
| Token hết hạn/revoked | Dùng token thử nghiệm đã disable | Delivery failure được phát hiện và route tới owner |
| Rotation | Cấp version mới, reload/restart theo policy | Test notification thành công bằng version mới |
| Credential cũ bị revoke | Thu hồi sau khi chuyển đổi | Sender tiếp tục gửi thành công |
| CI từ fork/PR | Chạy workflow không tin cậy | Không có production secret được cấp |
| Secret scanning | Đưa chuỗi giả lập có dạng credential vào fixture test | Scanner chặn hoặc cảnh báo theo policy |
| Log redaction | Gây lỗi authentication trong môi trường thử | Log không chứa token, URL nhạy cảm hoặc header |
| Environment isolation | Workload staging thử đọc secret production | Access bị từ chối |
| Provider outage | Làm receiver/provider thử nghiệm timeout | Retry và fallback hoạt động theo policy, không tạo notification storm |

Dùng credential sandbox và channel thử nghiệm. Không dùng production page để kiểm thử rotation nếu chưa có kế hoạch và người nhận biết trước.

## 17. Checklist trước khi phát hành

- [ ] Không có secret value trong Git, YAML, Helm values, ConfigMap, image hoặc artifact.
- [ ] Webhook URL, routing key, bot token và SMTP credential được phân loại là secret.
- [ ] Repository chỉ chứa secret reference hoặc file path.
- [ ] Trường file tương ứng được xác nhận có hỗ trợ trong đúng phiên bản/receiver.
- [ ] Không giả định environment interpolation nếu runtime không hỗ trợ.
- [ ] Secret manager có encryption, RBAC, audit và backup phù hợp.
- [ ] Workload dùng identity riêng và chỉ đọc secret cần thiết.
- [ ] Staging và production dùng credential khác nhau.
- [ ] File mount read-only, permission phù hợp và không lộ qua log.
- [ ] CI/CD không cấp production secret cho workflow không tin cậy.
- [ ] Có rotation, overlap, verification và revocation procedure.
- [ ] Có quy trình khẩn cấp khi credential bị lộ.
- [ ] Có test notification và giám sát authentication/delivery failure.
- [ ] Secret scanning và kiểm tra cấu hình được đưa vào pipeline.

## Kết luận

Credential của Slack, PagerDuty, webhook, SMTP và các kênh gửi bên ngoài phải được quản lý như secret, kể cả khi nó xuất hiện dưới dạng một URL. Tệp cấu hình chỉ nên giữ receiver, routing và tham chiếu tới secret; runtime lấy giá trị từ secret manager, workload identity hoặc file mount được bảo vệ. Hãy kiểm tra hỗ trợ trường file theo đúng phiên bản, tránh giả định environment interpolation, giới hạn quyền đọc và tách credential theo môi trường. Rotation cần xác minh đường gửi trước khi thu hồi khóa cũ; khi secret bị lộ, revoke/rotate là hành động ưu tiên. Với audit, secret scanning và test notification định kỳ, cấu hình cảnh báo có thể được quản lý bằng mã mà không biến repository hay pipeline thành nơi lưu trữ credential.
