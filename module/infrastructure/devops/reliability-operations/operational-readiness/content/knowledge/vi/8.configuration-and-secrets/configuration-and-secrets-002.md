# Xác định nguồn cấu hình chuẩn cùng thứ tự ưu tiên giá trị

Một dịch vụ production thường nhận cấu hình từ nhiều nơi: giá trị mặc định trong ứng dụng, file cấu hình, biến môi trường, tham số khởi chạy, hệ thống quản lý cấu hình tập trung, nền tảng triển khai và secret manager. Nếu không xác định nguồn nào là chuẩn cho từng giá trị và quy tắc nào quyết định giá trị cuối cùng, hai instance có thể chạy với cấu hình khác nhau, thay đổi production khó truy vết và sự cố có thể kéo dài vì nhóm không biết giá trị nào thực sự đang có hiệu lực.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, việc xác định nguồn cấu hình chuẩn là một phần của đánh giá mức sẵn sàng vận hành trước khi đưa dịch vụ vào production. Module tập trung vào quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy cấu hình cần có owner, nguồn có thẩm quyền, thứ tự ưu tiên minh bạch, kiểm soát thay đổi và bằng chứng cho thấy runtime đang dùng đúng giá trị được phê duyệt. Operational Readiness Review (ORR) cần xác nhận cả cấu hình thông thường lẫn cách cấp phát, xoay vòng và bảo vệ bí mật.

“Nguồn cấu hình chuẩn” không nhất thiết là một file hoặc một công cụ duy nhất cho toàn bộ hệ thống. Nguồn chuẩn được xác định theo từng nhóm giá trị và từng môi trường. Ví dụ, cấu hình mong muốn của workload có thể được quản lý trong repository/IaC; giá trị theo môi trường được đưa vào deployment system; credential được quản lý trong secret manager; còn trạng thái runtime được quan sát từ ứng dụng hoặc nền tảng. Điều quan trọng là mỗi key có một chủ sở hữu và một đường đi được kiểm soát từ giá trị được phê duyệt đến giá trị đang có hiệu lực.

## 1. Phân biệt cấu hình, bí mật và trạng thái runtime

### 1.1. Cấu hình là gì?

Cấu hình là dữ liệu điều khiển cách ứng dụng hoặc hạ tầng hoạt động mà có thể thay đổi theo môi trường, workload hoặc nhu cầu vận hành mà không cần thay đổi logic chương trình. Ví dụ:

- Hostname và endpoint của database, broker, API provider.
- Port listener, context path, timeout, retry và connection pool.
- Feature flag, giới hạn tải, concurrency và batch size.
- Log level, sampling rate, telemetry endpoint và health check path.
- Tên queue/topic, retention, lịch chạy và giới hạn kích thước request.
- Tham số triển khai như replica count, resource request/limit và autoscaling threshold.

Một giá trị có thể là cấu hình ở một hệ thống và là dữ liệu nghiệp vụ ở hệ thống khác. Cần xác định ranh giới theo mục đích sử dụng và quyền thay đổi.

### 1.2. Bí mật (secret) là gì?

Secret là dữ liệu cần bảo vệ vì người có được nó có thể xác thực, ký, giải mã hoặc truy cập tài nguyên. Ví dụ: password, API token, private key, client secret, database credential, signing key và certificate private key.

Secret có thể được tham chiếu bởi cấu hình, nhưng cần vòng đời và quyền truy cập riêng. Tên secret, đường dẫn tham chiếu, phiên bản và metadata có thể xuất hiện trong cấu hình; giá trị secret không nên được nhúng vào source code, image, file cấu hình thường, log hoặc tài liệu ORR.

### 1.3. Trạng thái runtime không phải nguồn chuẩn

Giá trị đang chạy trong process là trạng thái đã được nạp hoặc tính toán từ các nguồn trước đó. Nó hữu ích để xác minh ứng dụng đang dùng gì, nhưng không tự động là nguồn có thẩm quyền để thay đổi cấu hình lâu dài. Nếu operator sửa trực tiếp một instance mà không cập nhật nguồn khai báo, instance có thể quay lại giá trị cũ sau restart hoặc rollout; các replica khác cũng có thể không nhận được thay đổi.

Phân biệt ba lớp:

| Lớp | Ý nghĩa | Ví dụ |
|---|---|---|
| Desired configuration | Giá trị được phê duyệt và quản lý như trạng thái mong muốn | Git/IaC, deployment manifest, configuration repository |
| Delivered configuration | Giá trị được nền tảng cấp cho workload | ConfigMap, environment variable, mounted file, secret reference |
| Effective runtime configuration | Giá trị ứng dụng thực sự sử dụng sau khi parse, merge và validate | Effective timeout, endpoint, feature flag trong process |

ORR cần có cách nối ba lớp này để reviewer có thể truy vết một giá trị từ nguồn đến runtime.

## 2. Xác định nguồn chuẩn theo từng nhóm cấu hình

Không nên chỉ ghi “cấu hình nằm trong environment variables” hoặc “cấu hình nằm trong Kubernetes”. Các cơ chế này thường là nơi phân phối giá trị, không nhất thiết là nơi quyết định giá trị được phê duyệt.

### 2.1. Các nguồn thường gặp

| Nguồn | Vai trò phổ biến | Điểm cần kiểm soát |
|---|---|---|
| Default trong ứng dụng | Giá trị fallback hoặc mặc định an toàn | Có thể bị lỗi thời; cần tài liệu và version |
| File cấu hình trong repository | Giá trị chung, cấu trúc và ví dụ | Review thay đổi, không chứa secret, tránh phụ thuộc máy cá nhân |
| Environment-specific config | Giá trị riêng cho dev/test/staging/prod | Phân quyền, review và phân biệt môi trường |
| Environment variables | Cách inject giá trị vào process | Nguồn tạo biến, precedence, exposure và restart behavior |
| Command-line arguments | Override khi khởi chạy | Audit command, process list và thứ tự ưu tiên |
| Deployment manifest/Helm values | Desired state của workload | GitOps/IaC, review, drift detection và rollout |
| Central configuration service | Cấu hình tập trung hoặc dynamic config | Availability, version, access control, cache và rollback |
| Secret manager | Cấp secret theo identity và version | IAM, rotation, audit, lease và secret delivery |
| Platform/operator defaults | Giá trị do nền tảng hoặc operator cung cấp | Version, scope, default behavior và thay đổi nền tảng |
| Runtime admin interface | Thay đổi có hiệu lực trong lúc chạy | RBAC, audit, expiry, persistence và đồng bộ giữa replicas |

Một nguồn có thể là authoritative source cho một nhóm key nhưng chỉ là delivery mechanism cho nhóm khác. Ví dụ, Git có thể là nguồn chuẩn của Helm values; Helm render thành manifest; cluster lưu manifest đã áp dụng; process nhận giá trị qua environment variables. Giá trị runtime phải có thể truy ngược về commit và release tương ứng.

### 2.2. Lập ma trận ownership và source of truth

Với mỗi nhóm cấu hình, ghi rõ nguồn chuẩn, người sở hữu, cách phân phối và nơi xác minh runtime.

| Nhóm key | Nguồn chuẩn tham khảo | Owner | Nơi phân phối/kiểm tra |
|---|---|---|---|
| HTTP port và listener | Application config/deployment values | Service Engineering | Process args, pod spec, listener health |
| Database endpoint | Environment deployment configuration | Service Owner + Platform | Secret/config reference, connection telemetry |
| Database password | Secret manager | Database/Security Owner | Secret version metadata, auth test; không đọc lộ giá trị |
| Request timeout | Versioned service configuration | Service Engineering | Effective config metadata, trace/metrics |
| Replica count và resource limits | IaC/GitOps manifest | Platform/Operations | Applied workload spec, cluster state |
| Feature flag | Feature management system hoặc release config | Product/Service Owner | Flag audit log, effective state by environment |
| TLS certificate | Certificate manager/PKI | Security/Platform | Certificate inventory, expiry telemetry |
| Log level tạm thời | Runtime config control có audit | Operations Owner | Admin audit, config version và expiry |

Ma trận cần nêu cả nguồn có quyền ghi và nguồn chỉ đọc. Nếu một key có thể được sửa từ Git, portal, CLI và runtime admin, hãy chọn một luồng thay đổi chính thức hoặc quy định rõ cơ chế đồng bộ. Nhiều giao diện chỉnh sửa không đồng nghĩa có nhiều nguồn chuẩn.

## 3. Xác định thứ tự ưu tiên giá trị

Khi cùng một key xuất hiện ở nhiều nguồn, ứng dụng hoặc nền tảng cần quy tắc để quyết định giá trị hiệu lực. Quy tắc này thường được gọi là precedence hoặc override order. Không có một thứ tự chung áp dụng cho mọi framework và nền tảng; thứ tự phụ thuộc implementation, loader, profile, startup arguments và cách cấu hình được inject.

Vì vậy, nhóm phải ghi rõ thứ tự đang dùng và kiểm tra bằng hành vi runtime. Một ví dụ về thứ tự ưu tiên có thể là:

1. Runtime override được phê duyệt, có audit và thời hạn.
2. Command-line argument của lần khởi chạy.
3. Environment variable của workload.
4. Cấu hình được inject từ deployment/central configuration.
5. File cấu hình theo môi trường.
6. File cấu hình chung.
7. Default trong ứng dụng.

Đây chỉ là thứ tự minh họa để thiết kế chính sách. Một hệ thống thực tế có thể có thứ tự khác, hoặc deployment manifest chỉ là nguồn tạo ra environment variable chứ không phải một lớp precedence độc lập trong ứng dụng. Cần mô tả đúng cơ chế thực tế, không sao chép danh sách này như một quy tắc mặc định.

### 3.1. Precedence phải được xác định theo key

Không phải mọi key đều nên có thể override từ mọi nguồn. Ví dụ:

- `server.port` có thể được override theo môi trường hoặc startup argument.
- `database.url` có thể được cấp qua environment-specific config.
- `database.password` chỉ nên lấy từ secret manager hoặc cơ chế secret injection được phê duyệt.
- `security.tls.enabled` có thể bị khóa theo policy production và không được runtime operator tắt tùy ý.
- `feature.checkout_v2` có thể được quản lý trong feature flag service với audit và rollout policy riêng.

Một key quan trọng có thể có allowlist các nguồn được phép đặt giá trị. Nếu giá trị đến từ nguồn không được phép, ứng dụng nên từ chối khởi động hoặc bỏ qua theo policy đã định nghĩa, kèm cảnh báo có thể phát hiện. Không nên âm thầm chấp nhận override nhạy cảm từ nguồn có độ tin cậy thấp.

### 3.2. Phân biệt override, merge và fallback

Ba hành vi này cần được ghi riêng:

- **Override:** giá trị từ nguồn có ưu tiên cao thay thế hoàn toàn giá trị thấp hơn.
- **Merge:** cấu trúc được kết hợp theo quy tắc, ví dụ map được hợp nhất theo key hoặc list được nối/thay thế.
- **Fallback:** nếu nguồn ưu tiên không có giá trị hoặc không khả dụng, hệ thống dùng giá trị dự phòng.

Với cấu hình dạng object hoặc list, kết quả merge có thể khác nhau theo thư viện. Một nguồn có thể thay cả danh sách, trong khi nguồn khác merge theo index hoặc nối phần tử. Cần ghi rõ cách xử lý khi key vắng mặt, có giá trị rỗng, `null`, sai kiểu hoặc bị xóa khỏi nguồn ưu tiên.

Đặc biệt, `null`, chuỗi rỗng và không khai báo key có thể mang ba ý nghĩa khác nhau. Ví dụ, không khai báo có thể cho phép fallback; chuỗi rỗng có thể là giá trị hợp lệ; `null` có thể xóa một override hoặc gây lỗi validation. Không tự suy đoán, hãy kiểm tra behavior của loader.

### 3.3. Ví dụ resolve cấu hình

Giả sử timeout có các giá trị sau:

| Nguồn | Giá trị |
|---|---:|
| Application default | 2.000 ms |
| File cấu hình chung | 2.500 ms |
| File production | 3.000 ms |
| Environment variable | 3.500 ms |
| Startup argument | 4.000 ms |

Nếu hệ thống thực tế ưu tiên startup argument cao hơn environment variable, giá trị hiệu lực là 4.000 ms. Nếu thứ tự được thiết kế ngược lại, kết quả sẽ là 3.500 ms. Chỉ nhìn file hoặc manifest riêng lẻ không đủ để biết process đang dùng giá trị nào.

Khi báo cáo, nên ghi cả giá trị hiệu lực và nguồn thắng precedence, ví dụ: `request.timeout=4000ms`, `source=command-line`, `config_version=release-2026.12.01`. Không ghi giá trị secret vào báo cáo debug.

## 4. Tách cấu hình theo môi trường và phạm vi

Mỗi môi trường có thể cần endpoint, quota, logging, replica count và feature flag khác nhau. Cần phân biệt cấu hình chung với cấu hình riêng theo môi trường, region, tenant hoặc workload.

### 4.1. Cấu hình chung và cấu hình riêng

Giữ các giá trị ổn định, không nhạy cảm và dùng chung ở lớp common config. Các giá trị phụ thuộc môi trường nên được inject qua deployment configuration hoặc central configuration có phân quyền. Tránh tạo nhiều bản sao toàn bộ file cấu hình cho từng môi trường vì chúng dễ lệch nhau và khó nhận biết thay đổi nào là chủ ý.

Ví dụ:

```yaml
service:
  name: order-service
  request-timeout: 2500ms
  retry:
    max-attempts: 3
    backoff: 200ms

database:
  pool:
    max-size: 20

observability:
  tracing:
    enabled: true
```

Giá trị theo môi trường có thể được cấp riêng:

```yaml
# production values (illustrative)
service:
  request-timeout: 3000ms

database:
  host: order-db.prod.internal
  pool:
    max-size: 40

observability:
  tracing:
    sample-rate: 0.05
```

Ví dụ chỉ minh họa cách phân lớp; tên key và cơ chế merge phải phù hợp ứng dụng thực tế. Không đặt password trong các file này. Nếu file production chứa giá trị không bí mật, vẫn cần hạn chế quyền sửa và review vì thay đổi có thể ảnh hưởng năng lực, bảo mật hoặc chi phí.

### 4.2. Không dùng môi trường như cơ chế bảo mật duy nhất

Một profile tên `prod` hoặc biến `ENV=production` không tự bảo đảm ứng dụng được bảo vệ. Các kiểm soát quan trọng như TLS bắt buộc, quyền truy cập secret, network policy và audit cần được enforce ở lớp phù hợp. Tránh để một biến môi trường đơn giản có thể vô hiệu hóa kiểm soát bảo mật quan trọng mà không qua review.

### 4.3. Cấu hình theo region, tenant và workload

Nếu có nhiều region hoặc tenant, xác định thứ tự scope, ví dụ global → environment → region → tenant → workload. Cần quy định key nào được override ở scope thấp hơn và key nào bị khóa ở scope cao hơn. Không để tenant có thể override các tham số bảo mật hoặc giới hạn tài nguyên vượt policy.

Với số lượng tenant lớn, tránh tạo file cấu hình thủ công cho từng tenant. Dùng schema, policy và hệ thống quản lý cấu hình có audit; theo dõi tỷ lệ lỗi phân phối và khả năng quay lại phiên bản trước.

## 5. Quản lý secret như một luồng riêng

Secret cần nguồn chuẩn, quyền truy cập và vòng đời riêng. Việc có secret trong một environment variable không chứng minh nó được quản lý an toàn; cần biết secret được tạo, lưu, cấp phát, xoay vòng, thu hồi và audit như thế nào.

### 5.1. Nguồn chuẩn của secret

Thông thường, secret manager hoặc hệ thống PKI là nơi có thẩm quyền lưu và quản lý secret. Deployment manifest chỉ nên chứa tham chiếu hoặc cơ chế liên kết danh tính để workload lấy secret. Nếu nền tảng sử dụng Kubernetes Secret, cần xác định secret được tạo từ đâu, encryption at rest ra sao, ai có quyền đọc và cách rotation; object Secret không tự động thay thế một secret management process đầy đủ.

Các nguyên tắc:

- Không commit secret vào Git, image, chart values công khai hoặc file `.env` được chia sẻ.
- Không truyền secret qua command-line argument nếu nó có thể xuất hiện trong process list, shell history hoặc audit log.
- Ưu tiên workload identity và short-lived credential khi nền tảng hỗ trợ.
- Chỉ cấp quyền đọc đúng secret/path/version cho workload cần thiết.
- Không log secret, không trả secret trong health endpoint hoặc diagnostic endpoint.
- Dùng secret reference và version metadata để truy vết mà không phải hiển thị giá trị.

### 5.2. Secret injection và precedence

Secret có thể được đưa vào process qua mounted file, environment variable, sidecar/agent hoặc API call đến secret manager. Chọn cách phù hợp với nền tảng và khả năng reload. Nếu cùng một key secret có thể được đặt trong file, environment và remote secret store, cần quy định một nguồn được phép và cách xử lý khi nguồn không khả dụng.

Với secret, fallback thường nguy hiểm hơn cấu hình thông thường. Nếu secret manager không truy cập được, dùng một password cũ trong file có thể khiến dịch vụ hoạt động nhưng vi phạm chính sách hoặc che giấu lỗi cấp phát. Xác định rõ khi nào ứng dụng fail closed, khi nào dùng cache đã được cấp hợp lệ và thời hạn cache tối đa.

### 5.3. Rotation và thu hồi

Một quy trình rotation cần xác định:

- Ai hoặc hệ thống nào khởi tạo rotation.
- Cách tạo credential mới và thời điểm nó có hiệu lực.
- Ứng dụng lấy phiên bản mới bằng reload, restart hoặc refresh lease.
- Có khoảng thời gian overlap giữa credential cũ và mới không.
- Cách xác nhận mọi replica đã dùng phiên bản mới.
- Khi nào credential cũ bị thu hồi.
- Cách rollback nếu credential mới không hoạt động.
- Alert khi secret sắp hết hạn, lease hết hạn hoặc rotation thất bại.

Với certificate, theo dõi cả ngày hết hạn, chain, hostname và quá trình reload. Rotation thành công ở secret manager nhưng process vẫn dùng certificate cũ chưa được xem là hoàn tất.

## 6. Cấu hình tĩnh, cấu hình động và thời điểm áp dụng

Không phải mọi thay đổi cấu hình đều có thể áp dụng ngay trong lúc process chạy. Mỗi key cần khai báo cách áp dụng và rủi ro khi thay đổi.

| Loại | Cách áp dụng thường gặp | Ví dụ |
|---|---|---|
| Startup-only | Chỉ đọc khi khởi động; cần restart/rollout | Listener port, datasource pool, JVM/runtime option |
| Reloadable | Có thể nạp lại file hoặc signal theo cơ chế ứng dụng | Log level, certificate, một số routing rule |
| Dynamic/remote | Cập nhật qua control plane hoặc config service | Feature flag, một số quota hoặc policy |
| Immutable per release | Gắn với artifact/release, không thay đổi tại runtime | Schema compatibility, build-time feature, protocol contract |

Ghi rõ key nào thuộc loại nào. Nếu thay đổi startup-only qua portal mà không restart, control plane có thể báo đã cập nhật trong khi process vẫn dùng giá trị cũ. Ngược lại, dynamic config có thể cập nhật một số replica trước các replica khác; cần xác định cách phát hiện trạng thái không đồng nhất.

### 6.1. Phân phối thay đổi an toàn

Một thay đổi cấu hình production nên có:

1. Yêu cầu và mục đích thay đổi.
2. Owner và reviewer phù hợp.
3. Giá trị cũ, giá trị mới hoặc diff an toàn không tiết lộ secret.
4. Phạm vi môi trường/workload/tenant bị ảnh hưởng.
5. Kiểm tra schema và policy trước khi áp dụng.
6. Kế hoạch rollout, quan sát và rollback.
7. Thời điểm hiệu lực và bằng chứng runtime đã nhận cấu hình.

Với thay đổi có ảnh hưởng lớn, triển khai theo canary hoặc từng nhóm replica, theo dõi SLI và lỗi trước khi mở rộng. Với feature flag, xác định owner, audience, rollout percentage, điều kiện tắt và ngày hết hạn để tránh flag tạm thời tồn tại vô thời hạn.

### 6.2. Cấu hình động cần consistency model

Khi config service phân phối thay đổi, các instance có thể nhận giá trị ở thời điểm khác nhau. Ghi rõ hệ thống yêu cầu eventual convergence hay cần áp dụng đồng thời theo một version. Với tham số bảo mật hoặc schema có thể gây lỗi khi không đồng nhất, cần cơ chế staged rollout, compatibility window hoặc barrier trước khi chuyển bước.

Ứng dụng nên có config version hoặc revision để log/metric cho biết instance đang dùng phiên bản nào. Không đưa toàn bộ cấu hình hoặc secret vào metric label; chỉ ghi revision/identifier an toàn.

## 7. Validate cấu hình trước khi sử dụng

Một giá trị có đúng nguồn nhưng sai kiểu, sai phạm vi hoặc không tương thích vẫn có thể làm dịch vụ lỗi. Validation cần được thực hiện ở thời điểm phù hợp, thường là khi load cấu hình hoặc trước khi rollout.

### 7.1. Các lớp validation

- **Syntax:** file hoặc payload parse được.
- **Schema/type:** key tồn tại đúng kiểu, cấu trúc và phiên bản schema.
- **Required fields:** key bắt buộc không bị thiếu.
- **Range:** timeout, port, pool size, retry count nằm trong giới hạn hợp lý.
- **Cross-field constraints:** các giá trị liên quan nhất quán, ví dụ min pool không lớn hơn max pool.
- **Environment policy:** production không cho phép debug mode hoặc endpoint thử nghiệm.
- **Reference validation:** hostname, secret reference, certificate và dependency tồn tại.
- **Compatibility:** giá trị tương thích với phiên bản ứng dụng và nền tảng triển khai.
- **Authorization:** người thay đổi có quyền sửa key đó trong scope được phép.

### 7.2. Fail fast và thông báo lỗi an toàn

Nếu cấu hình bắt buộc sai, ứng dụng nên dừng khởi động hoặc từ chối áp dụng bản cập nhật theo policy thay vì chạy với giá trị không xác định. Thông báo lỗi cần nêu key, nguồn, loại lỗi và revision; không in giá trị secret hoặc toàn bộ nội dung cấu hình nhạy cảm.

Ví dụ kiểm tra một số thuộc tính:

```yaml
validation:
  request-timeout:
    required: true
    type: duration
    min: 100ms
    max: 30s
  database.pool.max-size:
    required: true
    type: integer
    min: 1
    max: 100
  security.tls.enabled:
    required: true
    allowed-in-production: [true]
```

Đây là biểu diễn minh họa cho policy, không phải schema của một framework cụ thể. Quy tắc thực tế cần được thực thi bằng thư viện validation, admission policy, CI check hoặc cơ chế phù hợp.

## 8. Phát hiện configuration drift

Configuration drift xảy ra khi cấu hình thực tế khác với trạng thái mong muốn đã được phê duyệt. Drift có thể xuất hiện do chỉnh sửa thủ công, hotfix, deployment ngoài pipeline, operator tự động cập nhật, khác biệt secret version hoặc một instance không nhận được cấu hình mới.

### 8.1. Các dạng drift

- **Source drift:** repository hoặc IaC không phản ánh thay đổi thực tế.
- **Environment drift:** staging và production khác nhau ngoài những khác biệt đã khai báo.
- **Replica drift:** các instance cùng service chạy cấu hình khác revision.
- **Runtime drift:** process giữ giá trị cũ sau khi config source đã đổi.
- **Secret drift:** các workload dùng secret version khác nhau hoặc secret đã bị thu hồi.
- **Policy drift:** rule mạng, quyền IAM hoặc security setting khác policy chuẩn.

### 8.2. Cách phát hiện và xử lý

Đối chiếu desired state với applied state và effective runtime metadata. Sử dụng plan/diff từ IaC, GitOps reconciliation, deployment inventory, config revision, audit log và telemetry. Với secret, so sánh version/rotation status hoặc fingerprint an toàn; không đọc và ghi giá trị secret ra công cụ drift.

Khi phát hiện drift:

1. Xác định phạm vi, thời điểm và nguồn tạo ra thay đổi.
2. Đánh giá tác động đến bảo mật, SLI/SLO, năng lực và hành vi nghiệp vụ.
3. Xác nhận thay đổi có phải emergency change được phê duyệt không.
4. Quyết định đưa nguồn chuẩn về trạng thái thực tế hoặc khôi phục runtime về trạng thái đã phê duyệt.
5. Thực hiện qua quy trình change/release có audit.
6. Xác minh tất cả instance hội tụ về revision mong muốn.
7. Ghi nguyên nhân và hành động ngăn tái diễn.

Không tự động ghi đè mọi drift mà không đánh giá. Một thay đổi khẩn cấp có thể đang giảm tác động sự cố; cần ghi nhận và hợp thức hóa theo quy trình sau sự cố trước khi rollback.

## 9. Quyền truy cập và kiểm soát thay đổi cấu hình

Không phải mọi người có quyền deploy đều nên có quyền sửa mọi cấu hình hoặc đọc mọi secret. Áp dụng phân quyền theo vai trò và phạm vi:

- Developer có thể đề xuất thay đổi cấu hình trong repository và môi trường phát triển.
- Service Owner phê duyệt các key ảnh hưởng hành vi nghiệp vụ hoặc SLO.
- Platform/Operations quản lý deployment, resource và cấu hình nền tảng theo phạm vi.
- Security/Secret Owner quản lý quyền secret, certificate và policy nhạy cảm.
- On-call có thể có quyền emergency override giới hạn, có audit và hết hạn.

Tổ chức có thể kết hợp separation of duties, pull request review, approval policy, RBAC/ABAC và audit log. Với key nhạy cảm, cần xác định ai có thể thay đổi, ai có thể đọc và ai có thể phê duyệt ngoại lệ.

Mọi thay đổi nên lưu actor, thời điểm, lý do, nguồn, revision, scope, kết quả và ticket/change ID. Audit log không được ghi plaintext secret. Runtime override cần thời hạn, owner và tự động hết hiệu lực hoặc được nhắc rà soát.

## 10. Ví dụ xác định precedence trong một dịch vụ

Giả sử một API có các nguồn cấu hình sau:

| Key | Default | Production file | Environment | Startup argument | Nguồn được phép |
|---|---|---|---|---|---|
| `server.port` | 8080 | 8080 | 8081 | 8082 | File, environment, startup |
| `request.timeout` | 2s | 3s | 3500ms | 4s | File, environment, startup |
| `database.url` | Không có | Internal endpoint | Endpoint từ deployment | Không cho phép | Environment/deployment only |
| `database.password` | Không có | Không có | Secret reference/injection | Không cho phép | Secret manager only |
| `security.tls.enabled` | true | true | Không cho phép override | Không cho phép override | Policy khóa ở production |
| `feature.new-checkout` | false | false | Không dùng | Không dùng | Feature flag service |

Giả sử ứng dụng áp dụng startup argument cao hơn environment, environment cao hơn file production và file production cao hơn default. `request.timeout` hiệu lực là 4 giây. `database.url` chỉ được nhận từ deployment environment; nếu thiếu thì ứng dụng fail fast. `database.password` lấy từ secret manager theo identity của workload. `security.tls.enabled` bị policy production khóa ở `true`, do đó một biến môi trường không được phép không thể tắt TLS.

Ví dụ cho thấy precedence không nên là một thang chung cho tất cả key. Một số key cho phép override có kiểm soát; một số key bị khóa theo policy; một số key chỉ có một nguồn hợp lệ. Cần ghi các quy tắc này trong schema hoặc policy có thể kiểm tra tự động.

## 11. Hồ sơ cấu hình chuẩn và metadata nguồn

Với mỗi key quan trọng, nên lưu:

| Trường | Ý nghĩa |
|---|---|
| `key` | Tên cấu hình ổn định |
| Mô tả | Tác động và mục đích của giá trị |
| Type/schema | Kiểu, đơn vị, phạm vi và validation |
| Scope | Global, environment, region, tenant hoặc workload |
| Authoritative source | Nguồn chuẩn được phép thay đổi |
| Allowed overrides | Nguồn override được phép và thứ tự ưu tiên |
| Merge behavior | Replace, merge, append hoặc fallback |
| Required/optional | Có bắt buộc hay có default |
| Sensitivity | Public, internal, sensitive hoặc secret reference |
| Apply mode | Startup-only, reloadable, dynamic hoặc immutable |
| Owner | Người chịu trách nhiệm về key và policy |
| Runtime verification | Nơi xác minh giá trị hiệu lực/revision |
| Rollback | Cách quay về giá trị/revision trước |
| Evidence | Commit, deployment, audit và test liên quan |

### 11.1. Ví dụ manifest metadata

```yaml
configuration:
  - key: request.timeout
    description: "Maximum time for synchronous request processing"
    type: duration
    unit: milliseconds
    scope: environment
    authoritative_source: service-config-repository
    allowed_overrides:
      - environment-deployment
      - startup-argument
    precedence: "startup-argument > environment > production-file > default"
    merge: replace
    required: true
    sensitivity: internal
    apply_mode: startup_only
    owner: service-engineering
    validation:
      min: 100ms
      max: 30s
    runtime_verification: effective-config-metadata
    rollback: previous-approved-config-revision

  - key: database.password
    description: "Database credential"
    type: secret-reference
    scope: workload
    authoritative_source: secret-manager
    allowed_overrides: []
    precedence: "secret-manager-only"
    merge: replace
    required: true
    sensitivity: secret
    apply_mode: restart_or_supported_refresh
    owner: database-security-owner
    runtime_verification: secret-version-metadata
    rollback: previous-valid-secret-version
```

Đây là metadata mẫu, không phải file cấu hình ứng dụng. Các giá trị `precedence` cần khớp loader và policy thực tế. Không lưu secret value trong metadata.

## 12. Kiểm thử thứ tự ưu tiên và nguồn chuẩn

Precedence phải được kiểm tra như một phần của ứng dụng và pipeline triển khai. Chỉ đọc tài liệu không chứng minh loader thực hiện đúng thứ tự.

Các kiểm tra nên có:

1. **Default test:** khi không có override, ứng dụng dùng default dự kiến.
2. **Single-source test:** mỗi nguồn riêng lẻ được nạp đúng key và kiểu.
3. **Conflict test:** cùng một key có nhiều giá trị; nguồn có ưu tiên cao thắng đúng quy tắc.
4. **Disallowed-source test:** nguồn không được phép không thể override key bị khóa.
5. **Merge test:** map/list/null/empty được xử lý theo semantics đã công bố.
6. **Missing-required test:** thiếu key bắt buộc khiến startup hoặc reload thất bại an toàn.
7. **Invalid-value test:** sai kiểu hoặc ngoài range bị từ chối với thông báo không lộ secret.
8. **Environment-isolation test:** giá trị production không bị nạp nhầm vào dev/test và ngược lại.
9. **Secret-access test:** workload đúng identity đọc được secret cần thiết; identity khác bị từ chối.
10. **Rotation test:** ứng dụng nhận phiên bản secret/certificate mới theo quy trình.
11. **Runtime-convergence test:** mọi replica nhận cùng revision trong thời hạn đã định.
12. **Rollback test:** có thể quay lại revision cấu hình trước và xác minh hiệu lực.

### 12.1. Ví dụ kiểm tra precedence bằng cấu hình giả lập

Một test đơn giản có thể đặt các giá trị khác nhau ở từng nguồn để chứng minh nguồn thắng. Ví dụ giả định:

```text
default:             request.timeout = 2000ms
production file:     request.timeout = 3000ms
environment:         REQUEST_TIMEOUT = 3500ms
startup argument:    --request.timeout=4000ms
expected effective:  request.timeout = 4000ms
expected source:     startup argument
```

Test nên kiểm tra cả giá trị cuối và nguồn gốc của nó nếu framework cho phép. Sau đó kiểm tra một key bị khóa, ví dụ `security.tls.enabled`, để bảo đảm environment variable không thể thay đổi policy production. Không in toàn bộ environment hoặc process arguments vào CI log nếu có nguy cơ chứa credential.

## 13. Liên kết cấu hình với observability và runbook

Khi sự cố xảy ra, người trực cần biết instance đang chạy revision nào và nguồn nào đã cung cấp giá trị hiệu lực. Ứng dụng có thể expose metadata an toàn như:

- Config revision hoặc deployment release ID.
- Tên profile/environment và config schema version.
- Thời điểm nạp cấu hình gần nhất.
- Trạng thái đồng bộ giữa replicas.
- Secret version identifier hoặc certificate serial/fingerprint an toàn.
- Các key quan trọng và nguồn thắng precedence, nếu được phép công khai nội bộ.

Không expose secret value, token, private key hoặc toàn bộ cấu hình qua public health endpoint. Endpoint nội bộ để chẩn đoán cũng cần authentication/authorization và lọc trường nhạy cảm.

Dashboard có thể theo dõi số instance theo config revision, thời gian từ khi phát hành đến khi hội tụ, lỗi load/reload, config fetch latency, secret refresh failure, certificate expiry và drift. Alert cần gắn owner và runbook cụ thể.

Runbook nên hướng dẫn:

1. Xác định release và config revision của instance bị ảnh hưởng.
2. Kiểm tra nguồn chuẩn, commit/change record và precedence của key.
3. So sánh desired, delivered và effective runtime state.
4. Kiểm tra validation error, config service availability và secret version metadata.
5. Xác định phạm vi replica/region/tenant chưa hội tụ.
6. Rollback hoặc phát hành cấu hình đã sửa theo quy trình được phê duyệt.
7. Xác minh SLI/SLO và trạng thái runtime sau thay đổi.
8. Thu hồi emergency override và cập nhật nguồn chuẩn nếu cần.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Không xác định nguồn chuẩn | Các nhóm sửa nhiều nơi và không biết giá trị nào được phê duyệt | Lập ma trận key/source/owner |
| Giả định mọi framework có cùng precedence | Giá trị runtime khác với dự kiến | Ghi thứ tự thực tế và kiểm thử conflict |
| Dùng environment variable cho mọi loại dữ liệu | Secret có thể lộ qua diagnostic/process context và khó rotation | Dùng secret manager và cơ chế injection được kiểm soát |
| Nhiều nguồn cùng ghi một key | Drift và khó truy vết | Một nguồn có thẩm quyền, các nguồn khác chỉ phân phối hoặc override theo policy |
| Không phân biệt merge và replace | List/map bị kết hợp ngoài ý muốn | Định nghĩa merge semantics theo kiểu dữ liệu |
| Coi runtime override là trạng thái lâu dài | Restart làm mất thay đổi hoặc replica lệch nhau | Ghi về nguồn chuẩn và đặt expiry cho override |
| Không validate config | Service chạy với giá trị sai hoặc không an toàn | Schema, range, cross-field và policy validation |
| Không kiểm tra config revision trên replica | Một phần traffic chạy giá trị cũ | Theo dõi convergence và alert khi lệch revision |
| Fallback sang secret cũ khi secret manager lỗi | Dùng credential đã thu hồi hoặc không còn an toàn | Quy định fail-closed/cache lease có giới hạn |
| Rotation không xác minh process đã reload | Secret mới được tạo nhưng workload vẫn dùng secret cũ | Theo dõi version/fingerprint và xác nhận toàn bộ replica |
| Không có rollback | Thay đổi cấu hình gây sự cố kéo dài | Lưu revision trước và diễn tập rollback |
| Ghi cấu hình/secret vào log | Lộ dữ liệu và credential | Redaction, allowlist metadata và kiểm thử log |

## 15. Đưa nguồn cấu hình và precedence vào ORR

Reviewer cần xác nhận cấu hình có thể truy vết, thay đổi có kiểm soát và runtime có thể xác minh.

| Câu hỏi ORR | Bằng chứng nên có |
|---|---|
| Mỗi nhóm key có nguồn chuẩn và owner? | Configuration inventory, ownership matrix, service catalog |
| Thứ tự ưu tiên có được ghi và kiểm thử? | Loader documentation, conflict tests, schema/policy |
| Có key bị khóa hoặc giới hạn override? | Policy, admission checks, production configuration test |
| Cấu hình theo môi trường có kiểm soát? | Git/IaC, environment diff, deployment approval |
| Secret được quản lý riêng và không nằm trong artifact? | Secret manager policy, scan result, workload identity và access audit |
| Rotation và thu hồi có hoạt động? | Rotation exercise, version metadata, expiry alert và runbook |
| Runtime có thể truy vết nguồn và revision? | Effective config metadata, release ID, config convergence dashboard |
| Dynamic config có consistency và rollback? | Config service design, rollout test, revision/rollback evidence |
| Drift được phát hiện và xử lý? | IaC/GitOps diff, audit logs, drift alert và incident record |
| Người trực có thể điều tra cấu hình? | Runbook, quyền truy cập, dashboard và diễn tập |

Các vấn đề có thể chặn phát hành gồm: không biết nguồn nào có quyền thay đổi credential production, secret bị lưu trong artifact, key bảo mật có thể bị override tùy ý, các replica chạy cấu hình không tương thích hoặc không có cách rollback. Ngoại lệ cần có người chấp nhận rủi ro đúng thẩm quyền, phạm vi, biện pháp giảm thiểu và thời hạn.

## 16. Tiêu chí hoàn thành

Hồ sơ cấu hình có thể đưa ra ORR khi đáp ứng các điều kiện sau:

1. Các nhóm cấu hình và secret được phân loại rõ.
2. Mỗi key quan trọng có authoritative source, owner và scope.
3. Allowed override, precedence, merge, fallback và cách xử lý giá trị rỗng/null được xác định.
4. Cấu hình chung và cấu hình theo môi trường/region/tenant được tách hợp lý.
5. Secret có nguồn chuẩn, quyền tối thiểu, injection, rotation, expiry và revocation process.
6. Mỗi key có apply mode: startup-only, reloadable, dynamic hoặc immutable.
7. Schema, type, range, required field và cross-field constraints được validate.
8. Có test chứng minh precedence, disallowed override, secret access và rollback.
9. Desired, delivered và effective runtime configuration có thể đối chiếu.
10. Drift, config revision, secret rotation và replica convergence có dashboard/alert phù hợp.
11. Thay đổi có owner, approval, audit trail và runbook.
12. Có bằng chứng ORR cho thấy cấu hình production khớp trạng thái được phê duyệt.

Khi nguồn chuẩn và thứ tự ưu tiên được xác định theo từng key, nhóm có thể giải thích vì sao một giá trị đang có hiệu lực, ai có quyền thay đổi và cách khôi phục nếu cấu hình sai. Điều đó giảm drift giữa các môi trường, bảo vệ secret và giúp vận hành production dựa trên trạng thái có thể kiểm chứng.
