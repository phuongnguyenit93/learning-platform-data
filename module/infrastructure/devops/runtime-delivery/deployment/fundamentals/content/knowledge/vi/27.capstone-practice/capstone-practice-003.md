# Thiết kế cấu hình môi trường và cấp bí mật không nằm trong gói

Một ứng dụng có thể được build đúng nhưng vẫn khởi động sai khi chạy ở development, staging hoặc production. Nguyên nhân thường nằm ở cấu hình môi trường, endpoint dependency, feature flag, chứng thư hoặc thông tin xác thực. Nếu nhóm đóng gói các giá trị này trực tiếp vào image hoặc artifact, cùng một bản build sẽ khó được promote an toàn qua nhiều môi trường; mỗi lần thay đổi secret lại có thể buộc phải build và phát hành lại.

Thiết kế tốt tách ba thành phần: **artifact bất biến**, **cấu hình theo môi trường** và **bí mật được cấp từ hệ thống quản lý secret**. Artifact chứa code và dependency cần thiết để chạy. Cấu hình mô tả cách ứng dụng hoạt động ở môi trường đích. Secret cung cấp thông tin xác thực hoặc vật liệu mật mã vào đúng workload, đúng thời điểm và trong phạm vi quyền cần thiết.

Bài thực hành tổng hợp này yêu cầu thiết kế một quy trình có thể đưa cùng một artifact qua nhiều môi trường, xác minh cấu hình trước khi nhận traffic và cấp secret mà không đưa giá trị bí mật vào source, image, package hoặc log. Thiết kế cần bao gồm cả cách xoay vòng, thu hồi và phục hồi khi cấu hình hoặc secret bị sai.

## 1. Mục tiêu và đầu ra của bài thực hành

Sau bài này, người học có thể:

- Phân biệt cấu hình thông thường, secret và tham chiếu đến secret.
- Thiết kế cấu hình riêng cho development, staging và production.
- Giữ artifact bất biến trong toàn bộ vòng đời phát hành.
- Chọn cách cấp secret qua secret manager hoặc workload identity.
- Giới hạn quyền đọc secret theo ứng dụng, môi trường và tài nguyên.
- Xác minh cấu hình và secret trước khi workload nhận traffic.
- Xoay vòng credential mà không gây gián đoạn ngoài kế hoạch.
- Điều tra và xử lý khi secret bị lộ hoặc cấu hình bị thay đổi sai.
- Ghi lại release, configuration revision và secret version để phục hồi có kiểm soát.

Đầu ra cần có là một thiết kế cấu hình, sơ đồ luồng cấp secret, policy truy cập, pipeline triển khai và checklist xác minh. Ví dụ trong bài dùng tên dịch vụ giả định; cú pháp của secret manager, cloud identity và orchestrator phải được điều chỉnh theo nền tảng thực tế.

## 2. Tách artifact, configuration và secret

Ba loại dữ liệu có vòng đời và yêu cầu bảo vệ khác nhau.

| Thành phần | Nội dung | Cách quản lý |
|---|---|---|
| Artifact | Binary, package, container image và dependency | Build một lần, ký/xác minh, định danh bằng digest |
| Configuration | Port, log level, endpoint, timeout, feature flag, resource profile | Version control hoặc configuration service có kiểm soát |
| Secret | Password, token, private key, signing key, certificate private material | Secret manager, workload identity và policy truy cập |

Ví dụ, database host và tên database thường là cấu hình; database password là secret. Đường dẫn đến secret trong secret manager là một tham chiếu, không phải giá trị secret. Tên tham chiếu có thể nằm trong cấu hình triển khai, trong khi giá trị bí mật chỉ được cấp cho workload có quyền.

Không phải mọi giá trị có vẻ kỹ thuật đều là cấu hình công khai. Một endpoint nội bộ có thể tiết lộ topology hoặc tên hệ thống nhạy cảm; certificate public không phải private key; connection string có thể chứa password. Cần phân loại theo tác động nếu giá trị bị lộ, thay đổi hoặc sử dụng sai.

## 3. Nguyên tắc build một lần, cấu hình khi triển khai

Cùng một artifact nên được promote qua development, staging và production. Mỗi môi trường cung cấp cấu hình và secret riêng.

Ví dụ:

- Image digest giống nhau ở staging và production.
- Database host khác nhau theo môi trường.
- Feature flag có thể bật ở staging và tắt ở production.
- Secret reference trỏ đến namespace hoặc path riêng.
- Workload identity có quyền chỉ đọc secret của môi trường đích.

Nếu build lại artifact cho từng môi trường, nhóm có thể vô tình phát hành nội dung khác với bản đã kiểm thử. Nếu nhúng secret vào image, image registry trở thành nơi lưu secret và mọi người có quyền pull image có thể có cơ hội truy cập bí mật.

Build một lần không có nghĩa mọi thứ đều cố định. Configuration revision và secret version vẫn thay đổi độc lập, nhưng phải được ghi nhận trong release record để biết chính xác workload đã chạy với tổ hợp nào.

## 4. Phân loại cấu hình theo mức độ nhạy cảm

Trước khi chọn nơi lưu trữ, lập inventory các giá trị ứng dụng cần:

**Cấu hình vận hành thông thường**

- Port, protocol và log level.
- Timeout, retry budget và concurrency.
- Resource request/limit.
- Feature flag không chứa thông tin nhạy cảm.
- Tên queue, topic hoặc bucket.
- Endpoint dependency đã được phê duyệt.

**Cấu hình có ảnh hưởng bảo mật**

- Allowed origins và callback URLs.
- TLS mode và certificate reference.
- Network destination và egress policy.
- Authentication mode.
- Tenant isolation mode.
- Feature flag mở chức năng quản trị hoặc thay đổi dữ liệu.

**Secret**

- Database password hoặc dynamic database credential.
- API token và OAuth client secret.
- Private key dùng ký hoặc mã hóa.
- Credential của registry hoặc cloud.
- Encryption key và recovery key.
- Session signing key.
- Certificate private key.

Các giá trị ở nhóm thứ hai có thể không phải secret nhưng vẫn cần review và kiểm soát thay đổi. Ví dụ, thay đổi callback URL có thể chuyển token đến endpoint không mong muốn.

## 5. Thiết kế cấu trúc cấu hình

Cấu hình nên có cấu trúc rõ, tên nhất quán và có schema. Ví dụ minh họa:

~~~yaml
service:
  name: order-api
  environment: production
  listen_address: 0.0.0.0
  port: 8080
  log_level: info

http:
  request_timeout: 5s
  shutdown_timeout: 30s
  max_in_flight: 400

database:
  host: orders-db.internal
  port: 5432
  name: orders
  tls_mode: verify-full
  credential_ref: secret://production/order-api/database

messaging:
  broker_endpoint: broker.production.internal
  consumer_group: order-api-v3

features:
  new_checkout: false
~~~

Ví dụ không chứa username, password, token hoặc private key. Ứng dụng nhận credential từ secret provider theo tham chiếu và identity đã được cấp.

Cấu hình nên tránh trộn giá trị ở nhiều định dạng khó hiểu. Dùng đơn vị rõ ràng cho thời gian, kích thước và giới hạn. Tên biến nên phản ánh ý nghĩa, không phụ thuộc vị trí triển khai. Không dùng giá trị mặc định production cho endpoint hoặc credential nếu thiếu cấu hình; mặc định an toàn thường là từ chối khởi động khi một giá trị bắt buộc chưa được cung cấp.

## 6. Quản lý cấu hình theo môi trường

Có thể tổ chức cấu hình theo base và override:

- Base chứa giá trị chung không nhạy cảm.
- Environment overlay chỉ chứa khác biệt cần thiết.
- Site/region overlay chứa endpoint hoặc capacity đặc thù.
- Runtime secret reference xác định secret cần cấp.
- Policy xác định identity nào được đọc từng secret.

Tránh sao chép toàn bộ cấu hình thành nhiều file gần giống nhau. Khi có nhiều bản sao, một sửa đổi bảo mật có thể chỉ được áp dụng ở một môi trường.

Một mô hình thứ tự ưu tiên có thể là:

1. Giá trị bắt buộc do platform cung cấp.
2. Configuration bundle đã được phê duyệt cho environment.
3. Site/region override đã được kiểm soát.
4. Default an toàn trong ứng dụng cho trường hợp thực sự có thể mặc định.

Thứ tự ưu tiên phải được tài liệu hóa. Không để biến môi trường tùy ý ghi đè policy bảo mật hoặc cấu hình đã được phê duyệt mà không có audit.

## 7. Schema validation và fail-fast

Ứng dụng nên xác minh cấu hình trước khi bắt đầu nhận traffic. Validation cần kiểm tra:

- Field bắt buộc có tồn tại.
- Kiểu dữ liệu và đơn vị đúng.
- Giá trị nằm trong phạm vi hợp lệ.
- URL dùng protocol và host được phép.
- Timeout và retry không tạo vòng lặp vô hạn.
- Resource limit không vượt quota.
- Environment và site identity khớp deployment target.
- Secret reference tồn tại và có định dạng đúng.
- Cấu hình không chứa trường bị cấm như raw credential.
- Các giá trị liên quan có tổ hợp tương thích.

Ví dụ, request timeout phải lớn hơn hoặc bằng timeout của một số thao tác nội bộ cần thiết; shutdown timeout phải đủ cho graceful shutdown; retry budget phải nằm trong giới hạn tổng thời gian request.

Fail-fast nghĩa là ứng dụng báo lỗi rõ ràng và không nhận traffic khi cấu hình bắt buộc sai. Không nên tự chuyển sang database production mặc định khi secret staging không đọc được. Không nên dùng chuỗi rỗng làm password fallback.

## 8. Nguồn cung cấp cấu hình

Một ứng dụng có thể nhận cấu hình từ:

- File được mount khi deploy.
- Environment variables.
- Configuration service.
- Orchestrator config object.
- Command-line arguments.
- Service discovery hoặc metadata có kiểm soát.

Mỗi phương thức có trade-off:

| Phương thức | Ưu điểm | Lưu ý |
|---|---|---|
| File mount | Có cấu trúc, dễ kiểm tra schema | Quyền file, cập nhật và reload cần được quản lý |
| Environment variable | Đơn giản, được nhiều runtime hỗ trợ | Có thể lộ qua dump, process metadata hoặc diagnostics |
| Config service | Có thể cập nhật tập trung và audit | Cần xử lý availability, cache và version |
| Orchestrator config | Gắn với workload và deployment | Cần quản lý quyền đọc và rollout khi config đổi |
| Command-line argument | Dễ truyền option | Không đưa secret vào argument; có thể bị quan sát |

Không có một phương thức tốt nhất cho mọi ứng dụng. Chọn cách cấp cấu hình sao cho có thể xác minh, phân quyền, version hóa và phục hồi.

## 9. Secret manager và kho bí mật tập trung

Secret manager lưu trữ, kiểm soát truy cập, audit và phân phối secret. Một hệ thống có thể cung cấp:

- Encryption at rest và quản lý key.
- TLS cho kết nối client.
- Policy theo identity, environment và secret path.
- Version history và rotation.
- Dynamic credential hoặc lease.
- Audit log cho lần đọc, ghi và thu hồi.
- Replication/availability phù hợp yêu cầu DR.

Không nên tạo một secret chung cho tất cả service. Tách secret theo ứng dụng, môi trường và mục đích. Ví dụ, order-api production chỉ cần đọc credential của database orders; nó không cần quyền đọc signing key của payment service.

Đường dẫn secret nên có quy ước đặt tên ổn định. Tên path không được chứa giá trị nhạy cảm hoặc thông tin cá nhân. Access policy phải thực thi ở secret manager, không chỉ dựa vào convention trong pipeline.

## 10. Cấp secret bằng workload identity

Workload identity cho phép ứng dụng chứng minh danh tính của workload với secret manager hoặc cloud provider mà không cần nhúng một credential dài hạn vào image.

Luồng khái quát:

1. Platform tạo danh tính cho workload.
2. Workload nhận token hoặc chứng thư định danh qua cơ chế được hỗ trợ.
3. Secret manager xác minh issuer, subject, audience và điều kiện môi trường.
4. Policy kiểm tra workload được phép đọc secret path nào.
5. Secret manager trả secret hoặc credential ngắn hạn.
6. Workload sử dụng credential và làm mới theo TTL/policy.
7. Audit ghi nhận identity và secret access.

Với CI/CD, OIDC federation có thể cấp credential ngắn hạn cho job deploy. Với ứng dụng runtime, workload identity của orchestrator hoặc cloud platform có thể cấp quyền trực tiếp. Không dùng identity của deploy pipeline làm identity runtime cho ứng dụng: deployer cần quyền cập nhật workload, còn ứng dụng chỉ cần quyền truy cập dependency nghiệp vụ.

## 11. Bootstrap: ứng dụng lấy credential đầu tiên bằng cách nào?

Một vấn đề thiết kế quan trọng là ứng dụng cần identity để lấy secret, nhưng cơ chế lấy identity cũng phải được bảo vệ.

Không giải quyết bằng cách nhúng một master password vào image. Hãy dùng cơ chế identity do platform cung cấp:

- Service account gắn với workload.
- Federated identity dựa trên token do orchestrator cấp.
- Instance/workload identity của cloud provider.
- Certificate được cấp qua một quy trình bootstrap có kiểm soát.
- Agent hoặc CSI provider được platform quản lý.

Token bootstrap cần scope tối thiểu và audience đúng. Không mount token có quyền quản trị cluster vào mọi container. Nếu workload không lấy được identity hoặc secret manager không sẵn sàng, ứng dụng nên xử lý theo chính sách fail-closed hoặc degraded mode đã được xác định, không tự dùng credential mặc định.

## 12. Các cách đưa secret vào process

Có một số pattern phổ biến:

**Environment variable**

Secret được inject vào environment của process. Dễ tích hợp nhưng có thể xuất hiện trong environment dump, crash diagnostics, process inspection hoặc log nếu ứng dụng in toàn bộ biến.

**Mounted file**

Secret được mount vào file với permission giới hạn. Ứng dụng đọc file khi khởi động hoặc theo cơ chế reload. Cần kiểm soát owner, mode, symlink và cách cập nhật file.

**CSI/secret volume**

Orchestrator hoặc plugin mount secret từ provider vào workload. Cần kiểm tra refresh behavior, file rotation, cache và quyền của node/agent.

**Sidecar hoặc local agent**

Agent lấy secret từ provider rồi cung cấp qua file/socket cục bộ. Cần bảo vệ IPC, lifecycle, resource usage và khả năng agent bị lỗi.

**Dynamic credential**

Ứng dụng yêu cầu credential theo nhu cầu, có TTL và scope giới hạn. Cần thiết kế refresh, lease renewal và xử lý khi credential hết hạn.

Chọn một pattern có thể vận hành và kiểm thử được. Không cấp cùng một secret qua nhiều kênh nếu không có lý do; càng nhiều bản sao, càng khó xoay vòng và thu hồi.

## 13. Vì sao secret không được nằm trong gói phát hành?

Không đưa secret vào:

- Source code hoặc file cấu hình được commit.
- Container image, image layer hoặc build context.
- Binary, package, archive hoặc static asset.
- Docker build argument hoặc build log.
- CI artifact và test report.
- Cache dùng chung.
- Manifest công khai hoặc template render vào repository.
- Debug output, exception message hoặc crash dump.
- Metric label, trace attribute hoặc URL.

Xóa secret khỏi file ở commit mới không loại bỏ giá trị đã xuất hiện trong Git history, image layer hoặc artifact cũ. Nếu secret đã được commit hoặc build vào image, cần coi là đã lộ: thu hồi/rotate secret, tìm nơi đã phân phối và kiểm tra log/audit. Xóa file chỉ là bước dọn dẹp bổ sung.

Build argument không phải secret store. Một số builder có thể lưu build metadata hoặc layer history. Truyền secret qua build step chỉ khi builder hỗ trợ secret mount an toàn và tác vụ thực sự cần secret ở build time; phần lớn runtime credential nên được cấp khi chạy.

## 14. Mã hóa khi lưu và khi truyền

Secret cần được bảo vệ cả ở storage và trên đường truyền:

- Encryption at rest do secret manager hoặc storage platform hỗ trợ.
- TLS xác thực server và phù hợp yêu cầu mutual TLS khi cần.
- Key encryption được quản lý theo policy, có rotation và audit.
- Giới hạn quyền backup/export secret.
- Không gửi secret qua URL query string hoặc kênh không mã hóa.
- Không ghi secret vào telemetry hoặc thông điệp lỗi.

Encryption at rest không thay thế authorization. Một người có quyền đọc secret qua API vẫn có thể lấy plaintext. TLS không bảo vệ secret sau khi nó đã nằm trong process hoặc log. Cần kết hợp mã hóa với identity, access policy, isolation và kiểm soát nơi secret được sử dụng.

## 15. Quyền truy cập theo ứng dụng và môi trường

Dùng least privilege cho mỗi workload:

| Identity | Môi trường | Quyền cần thiết |
|---|---|---|
| order-api-dev | Development | Đọc credential database development |
| order-api-staging | Staging | Đọc credential database staging |
| order-api-prod | Production | Đọc credential database production |
| release-deployer | Theo release | Cập nhật workload và tham chiếu secret, không đọc plaintext nếu không cần |
| migration-job-prod | Production | Đọc credential schema migration trong thời gian job |
| observability-agent | Theo môi trường | Đọc metadata/metrics được phép, không đọc database password |

Tách identity giúp thu hồi quyền production mà không ảnh hưởng development. Không dùng cùng service account cho mọi namespace hoặc mọi ứng dụng chỉ vì cấu hình dễ hơn.

Policy nên giới hạn theo secret path, action và environment. Nếu nền tảng hỗ trợ điều kiện theo workload identity, namespace, cluster, audience hoặc release, hãy ràng buộc chúng. Kiểm tra quyền gián tiếp: quyền sửa pod spec hoặc service account binding có thể cho phép một actor gán workload vào identity mạnh hơn.

## 16. Tổ chức CI/CD để không làm lộ secret

Pipeline nên phân chia quyền:

1. Pull request validation không có secret production.
2. Build artifact không nhận runtime credential.
3. Security scan đọc artifact và metadata.
4. Release job xác minh digest và provenance.
5. Environment approval hoàn tất trước khi cấp quyền deploy.
6. Deploy job dùng OIDC/workload federation để lấy credential ngắn hạn.
7. Runtime workload lấy secret riêng bằng identity của chính nó.
8. Post-deploy verification dùng quyền chỉ đọc hoặc credential test được giới hạn.

Không truyền plaintext secret qua job output, artifact hoặc cache. Nếu pipeline cần ghi secret vào secret manager, job đó cần quyền ghi đúng path và phải audit. Người review workflow phải kiểm tra cả trigger, token permission, runner và nơi secret được inject.

Một pipeline thành công không chứng minh secret được cấp an toàn. Cần xác minh policy và audit event ở secret manager hoặc cloud IAM.

## 17. Version hóa cấu hình và gắn với release record

Cấu hình nên có revision hoặc digest để biết phiên bản nào đã được áp dụng. Release record có thể ghi:

- Service và environment.
- Application artifact digest.
- Configuration revision/digest.
- Secret reference và secret version identifier nếu provider hỗ trợ.
- Deployment ID và thời gian.
- Workload identity hoặc role được dùng.
- Kết quả validation và health check.
- Người hoặc workflow phê duyệt.

Không ghi giá trị secret vào release record. Có thể ghi secret version ID hoặc metadata không nhạy cảm để xác định phiên bản credential mà workload đã nhận.

Nếu cấu hình thay đổi độc lập với artifact, cần có change history và khả năng rollback cấu hình. Không nên rollback secret về một version đã bị thu hồi hoặc nghi ngờ bị lộ chỉ vì nó trùng với release cũ.

## 18. Cập nhật cấu hình an toàn và tính nhất quán

Một cấu hình có nhiều field liên quan cần được cập nhật như một đơn vị nhất quán. Nếu ứng dụng đọc nửa cấu hình cũ và nửa cấu hình mới, có thể tạo trạng thái không hợp lệ.

Các cách kiểm soát:

- Version hóa toàn bộ config bundle.
- Validate trước khi publish.
- Dùng atomic swap hoặc revision pointer nếu provider hỗ trợ.
- Ứng dụng đọc snapshot và ghi nhận config revision.
- Có quy trình reload hoặc restart rõ ràng.
- Kiểm tra health sau khi áp dụng.
- Rollback config khi guardrail vi phạm.

Với secret rotation, config reference và secret version cần tương thích. Nếu database password thay đổi nhưng ứng dụng chưa reload, connection mới có thể thất bại. Nên dùng quy trình overlap credential hoặc cơ chế refresh phù hợp.

## 19. Xoay vòng secret không gây gián đoạn

Rotation là thay credential bằng giá trị mới và ngừng sử dụng giá trị cũ. Một quy trình an toàn thường gồm:

1. Tạo credential mới với quyền và scope phù hợp.
2. Cấu hình provider cho phép credential cũ và mới cùng hợp lệ trong thời gian chuyển tiếp nếu hệ thống hỗ trợ.
3. Cập nhật secret manager version hoặc dynamic credential policy.
4. Cho workload nhận credential mới.
5. Mở kết nối mới và kiểm tra giao dịch.
6. Theo dõi lỗi xác thực và consumer còn dùng credential cũ.
7. Thu hồi credential cũ sau khi xác minh không còn consumer.
8. Ghi rotation event và kết quả.

Không revoke credential cũ ngay khi vừa tạo credential mới nếu workload chưa nhận và xác minh được giá trị mới. Ngược lại, không kéo dài overlap vô thời hạn. Đặt thời gian chuyển tiếp, owner và điều kiện kết thúc.

Với signing key, cần hỗ trợ key ID hoặc trust overlap để verifier có thể chấp nhận chữ ký được tạo trước thời điểm rotation trong khoảng thời gian cần thiết. Với certificate, cần phân phối certificate mới và xác minh trust chain trước khi hết hạn certificate cũ.

## 20. Dynamic secrets và credential ngắn hạn

Dynamic secret được tạo theo yêu cầu thay vì lưu một mật khẩu cố định dùng lâu dài. Secret manager có thể tạo database user, token hoặc lease có TTL.

Ưu điểm:

- Giảm thời gian credential có thể bị lạm dụng.
- Có thể gắn quyền với workload identity.
- Có thể thu hồi hoặc hết hạn theo lease.
- Audit theo từng lần cấp.
- Giảm nhu cầu chia sẻ một mật khẩu giữa nhiều instance.

Cần thiết kế:

- TTL đủ dài cho tác vụ nhưng không quá dài.
- Refresh trước expiration.
- Xử lý khi secret manager tạm thời không sẵn sàng.
- Connection pool có thể thay credential.
- Lease cleanup khi workload kết thúc.
- Giới hạn số credential động để tránh quá tải database.
- Hành vi khi credential hết hạn trong transaction đang chạy.

Không phải ứng dụng nào cũng có thể thay password mà không restart. Kiểm thử rotation trong staging với workload đại diện và xác minh cả kết nối mới lẫn kết nối hiện hữu.

## 21. Secret rotation trong hệ thống nhiều site

Với nhiều region hoặc site, rotation cần xét replication và thời điểm nhận cấu hình:

- Secret manager có replication đến các region không?
- Site nào đã nhận version mới?
- Có site đang offline hoặc bị partition không?
- Credential cũ có thể bị thu hồi trước khi site đó reconnect không?
- Workload ở các site có refresh cùng lúc gây burst không?
- Có cần rollout theo ring như application deployment không?

Có thể phân phối version mới theo nhóm site, quan sát authentication error và connection health, rồi thu hồi credential cũ sau khi mọi site đã chuyển. Nếu credential bị lộ nghiêm trọng, quy trình khẩn cấp có thể cần revoke nhanh hơn và chấp nhận downtime theo incident policy.

Không giả định secret replication đồng bộ với config replication. Cần kiểm tra từng provider và ghi rõ trạng thái theo site.

## 22. Cấp secret trong Kubernetes

Trong Kubernetes, có thể kết hợp service account, workload identity, Secret Store CSI Driver hoặc external secret controller tùy nền tảng. Mô hình nên ưu tiên để pod lấy secret từ provider qua identity có scope thay vì lưu plaintext trong manifest.

Ví dụ manifest khái niệm chỉ thể hiện tham chiếu:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: production
  annotations:
    identity.example.invalid/role: order-api-production
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: production
spec:
  template:
    spec:
      serviceAccountName: order-api
      containers:
        - name: app
          image: registry.example.invalid/order-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          env:
            - name: APP_ENV
              value: production
            - name: DB_PASSWORD_FILE
              value: /var/run/secrets/database/password
          volumeMounts:
            - name: database-credential
              mountPath: /var/run/secrets/database
              readOnly: true
      volumes:
        - name: database-credential
          csi:
            driver: secrets-store.csi.k8s.io
            readOnly: true
            volumeAttributes:
              secretProviderClass: order-api-database
~~~

Đây là ví dụ kiến trúc, không phải manifest hoàn chỉnh cho mọi cluster. Annotation, identity binding và SecretProviderClass phụ thuộc cloud provider, driver và policy của tổ chức. Cần xác minh token audience, service account mapping, quyền node, rotation behavior và cách ứng dụng đọc file.

Kubernetes Secret object được mã hóa base64 khi biểu diễn trong manifest; base64 không phải encryption. Nếu dùng Kubernetes Secret, cần cấu hình encryption at rest trong control plane, RBAC tối thiểu, tránh lưu manifest plaintext trong Git và xem xét external secret provider. Không cấp quyền đọc tất cả Secret trong namespace nếu workload chỉ cần một credential.

## 23. Cấp cấu hình và secret trong container hoặc VM

Với container runtime, nên truyền cấu hình qua environment hoặc mounted file và lấy secret ở runtime. Không thêm secret vào Dockerfile, build argument hoặc image layer.

Với VM hoặc bare metal:

- Dùng instance/workload identity nếu platform hỗ trợ.
- Agent lấy secret từ secret manager bằng identity riêng.
- Lưu file tạm với owner và permission hạn chế nếu cần.
- Không ghi secret vào user-data hoặc cloud-init log.
- Dọn file và credential cache theo lifecycle.
- Giới hạn quyền của process và người dùng hệ điều hành.
- Audit truy cập và kiểm tra rotation.

Với máy không có workload identity, bootstrap certificate hoặc credential cần được cấp qua quy trình có kiểm soát, giới hạn thời hạn và có thể thu hồi. Không dùng một SSH private key hoặc cloud key chung cho cả fleet.

## 24. Reload, restart và hành vi khi secret provider lỗi

Khi cấu hình hoặc secret thay đổi, ứng dụng có thể:

- Reload tự động khi file thay đổi.
- Poll secret provider theo chu kỳ.
- Nhận event hoặc notification.
- Restart có kiểm soát.
- Giữ credential hiện tại đến khi hết hạn.

Cần xác định rõ hành vi khi provider không sẵn sàng:

- Ứng dụng mới khởi động có được phép nhận traffic nếu chưa lấy được secret?
- Ứng dụng đang chạy có thể tiếp tục dùng credential hiện tại đến expiration không?
- Có cache secret trong memory không và TTL cache bao lâu?
- Nếu rotation thất bại giữa chừng, rollback thế nào?
- Có cảnh báo khi secret quá cũ hoặc không refresh được không?

Không log giá trị secret để debug. Log metadata an toàn như secret reference, version ID, thời điểm refresh và kết quả thành công/thất bại. Nếu provider lỗi, không tự fallback sang một credential hard-coded hoặc secret cũ đã bị thu hồi.

## 25. Kiểm tra cấu hình trước khi nhận traffic

Validation nên diễn ra ở nhiều lớp:

**Trước deploy**

- Kiểm tra schema và kiểu dữ liệu.
- Kiểm tra cấu hình có đúng environment/site.
- Kiểm tra secret reference tồn tại.
- Kiểm tra identity có policy đọc secret cần thiết.
- Kiểm tra artifact digest và provenance.
- Kiểm tra không có giá trị secret trong source, manifest hoặc image.

**Khi startup**

- Lấy cấu hình và secret theo identity.
- Xác minh kết nối dependency.
- Kiểm tra certificate và TLS.
- Kiểm tra schema compatibility.
- Xác minh các giá trị bắt buộc.
- Không chuyển Ready nếu chức năng cốt lõi chưa an toàn.

**Sau deploy**

- Chạy smoke test.
- Xác minh workload dùng đúng config revision.
- Xác minh secret version/lease metadata nếu provider hỗ trợ.
- Theo dõi authentication error, connection pool và business transaction.
- Kiểm tra log và telemetry không chứa secret.

Một health endpoint nhẹ có thể trả thành công dù ứng dụng không thể truy cập database. Cần phân biệt liveness, readiness và business verification.

## 26. Quan sát cấu hình và secret mà không tiết lộ giá trị

Telemetry nên cho biết trạng thái mà không ghi plaintext:

- Configuration revision hoặc digest.
- Secret reference và version identifier nếu an toàn.
- Thời điểm credential được cấp hoặc refresh.
- Identity/role được dùng.
- Kết quả truy cập secret provider.
- Credential expiration còn bao lâu.
- Authentication failure count.
- Certificate expiration và trust status.
- Environment, site và application revision.

Không dùng secret value làm metric label, trace attribute hoặc log field. Tránh ghi toàn bộ environment khi ứng dụng khởi động. Không đưa token vào exception message. Hạn chế quyền xem log và audit record vì metadata cũng có thể tiết lộ topology hoặc tên tài nguyên.

## 27. Xử lý khi secret hoặc cấu hình bị lộ

Nếu nghi ngờ secret đã bị lộ:

1. Xác định secret reference, version, scope và workload sử dụng.
2. Đánh giá credential còn hiệu lực và có thể thu hồi hay không.
3. Dừng đường phát tán tiếp theo như pipeline hoặc artifact promotion.
4. Tạo credential mới hoặc revoke credential bị ảnh hưởng theo incident plan.
5. Cập nhật workload và xác minh kết nối bằng credential mới.
6. Kiểm tra audit log, access log, CI log, registry, cache và artifact.
7. Xác định tài nguyên hoặc dữ liệu đã bị truy cập.
8. Thu hồi role/token tạm và cô lập runner/host nếu cần.
9. Xóa bản sao không cần thiết theo retention và evidence policy.
10. Ghi timeline, phạm vi, nguyên nhân và corrective actions.

Nếu secret đã được commit hoặc đưa vào image, coi giá trị đó là compromised dù file đã bị xóa. Xóa khỏi Git history không thu hồi credential. Nếu secret bị lộ qua log, cần kiểm tra các bản sao, export và hệ thống lưu log.

Nếu cấu hình sai khiến ứng dụng gửi dữ liệu đến endpoint không tin cậy, cần khôi phục cấu hình đã xác minh, kiểm tra network/audit log và đánh giá dữ liệu có thể đã bị chuyển ra ngoài.

## 28. Bài thực hành tổng hợp: order-api qua ba môi trường

Giả sử nhóm vận hành dịch vụ order-api với ba môi trường development, staging và production. Dịch vụ cần database, message broker và một API thanh toán. Mục tiêu là dùng cùng một image digest ở cả ba môi trường, trong khi endpoint và credential được cấp riêng.

### Yêu cầu

- Một artifact bất biến được build và scan một lần.
- Cấu hình không nhạy cảm được version hóa theo môi trường.
- Secret không xuất hiện trong source, image, manifest hoặc CI artifact.
- Mỗi workload có identity riêng.
- order-api production chỉ đọc secret production của chính nó.
- Secret có thể xoay vòng mà không build lại image.
- Deployment chỉ nhận traffic sau khi config và dependency validation đạt.
- Có audit và runbook xử lý credential bị lộ.

### Thiết kế cấu hình

Tạo base configuration chứa port, timeout, log level và giới hạn concurrency. Tạo overlay cho từng environment chứa database endpoint, broker endpoint, payment API base URL và feature flags. Mỗi overlay tham chiếu đến secret path riêng.

Ví dụ tên tham chiếu:

~~~yaml
database:
  credential_ref: secret://development/order-api/database
payment:
  credential_ref: secret://development/order-api/payment-client
~~~

Staging và production dùng namespace khác. Không đặt password hoặc token thật vào file này. Các secret path được bảo vệ bởi policy ở provider.

### Thiết kế identity và policy

- order-api-development được phép đọc hai secret path development.
- order-api-staging được phép đọc hai secret path staging.
- order-api-production được phép đọc hai secret path production.
- release-deployer chỉ có quyền cập nhật workload và metadata deployment.
- migration-job có identity riêng và chỉ nhận database migration credential khi chạy.
- Không workload nào được đọc secret của môi trường khác.

### Pipeline triển khai

1. Validate source và workflow.
2. Build image và tạo digest.
3. Scan image và dependency.
4. Ký hoặc tạo provenance theo policy.
5. Promote cùng digest đến development.
6. Kiểm tra config schema và secret reference.
7. Deploy, lấy secret bằng workload identity và chạy smoke test.
8. Promote digest đến staging, chạy integration/load checks.
9. Yêu cầu approval production.
10. Deploy production với identity production.
11. Kiểm tra readiness, payment test flow có kiểm soát và order creation.
12. Ghi release record gồm image digest, config revision và secret version metadata.

### Kiểm thử rotation

1. Tạo credential database mới.
2. Cập nhật secret manager version.
3. Cho một nhóm instance nhận credential mới.
4. Kiểm tra kết nối mới và giao dịch đại diện.
5. Mở rộng đến toàn bộ instance.
6. Xác minh không còn kết nối hoặc consumer dùng credential cũ.
7. Thu hồi credential cũ.
8. Kiểm tra alert và audit event.

Không xoay vòng bằng cách thay password duy nhất rồi lập tức revoke giá trị cũ nếu connection pool hoặc instance chưa refresh.

## 29. Tiêu chí nghiệm thu capstone

Thiết kế được xem là đạt khi có bằng chứng cho các điều kiện sau:

| Hạng mục | Tiêu chí đạt |
|---|---|
| Artifact | Cùng digest được promote qua các môi trường |
| Configuration | Có schema, revision và overlay được kiểm soát |
| Secret externalization | Không có plaintext secret trong source, image, package, manifest hoặc artifact |
| Identity | Mỗi workload có identity riêng và không dùng credential quản trị chung |
| Authorization | Policy giới hạn secret theo ứng dụng và environment |
| Startup | Ứng dụng fail-fast khi cấu hình/secret bắt buộc sai hoặc thiếu |
| Rotation | Có quy trình overlap, refresh, xác minh và revoke |
| Observability | Có config revision, secret metadata và audit mà không lộ giá trị |
| Recovery | Có cách rollback config và xử lý secret compromise |
| Deployment | Readiness và business verification đạt trước khi mở traffic |

Bằng chứng nên gồm config schema, mẫu overlay không chứa secret, policy identity, pipeline flow, deployment record và kết quả test rotation. Không đưa secret thật vào tài liệu nghiệm thu.

## 30. Những lỗi thiết kế thường gặp

**Đóng gói secret trong image:** image registry trở thành kho credential và rotation buộc phải build lại.

**Dùng một secret cho mọi môi trường:** lộ credential ở staging có thể ảnh hưởng production.

**Cấp quyền đọc toàn bộ secret store:** một lỗ hổng ứng dụng có thể làm lộ nhiều dịch vụ.

**Dùng deployer identity cho runtime:** ứng dụng có thể kế thừa quyền thay đổi hạ tầng.

**Chỉ mã hóa secret nhưng không giới hạn truy cập:** actor có quyền đọc vẫn lấy được plaintext.

**Ghi toàn bộ environment vào log:** secret có thể xuất hiện trong diagnostics.

**Không version hóa config:** khó xác định thay đổi nào làm ứng dụng lỗi.

**Không kiểm tra cấu hình khi startup:** workload nhận traffic với endpoint hoặc credential sai.

**Revoke credential cũ quá sớm:** connection pool hoặc site chưa refresh có thể bị gián đoạn.

**Không revoke credential cũ:** rotation hoàn tất trên giấy nhưng credential cũ vẫn dùng được.

**Không phân biệt secret reference với secret value:** giá trị bí mật có thể bị ghi vào config repository.

## 31. Checklist trước khi phát hành

Artifact và cấu hình:

- [ ] Artifact được build một lần và định danh bằng digest.
- [ ] Config schema có kiểu, phạm vi và giá trị bắt buộc rõ ràng.
- [ ] Base config và environment overlay được quản lý.
- [ ] Cấu hình nhạy cảm được review và audit.
- [ ] Configuration revision được ghi trong release record.
- [ ] Không có secret trong source, image, package, build arg hoặc artifact.

Secret và identity:

- [ ] Secret nằm trong secret manager hoặc cơ chế tương đương.
- [ ] Mỗi ứng dụng/môi trường có identity riêng.
- [ ] Trust policy kiểm tra issuer, audience, subject và environment.
- [ ] Policy giới hạn đúng secret path và action.
- [ ] Secret được cấp runtime, không bake vào image.
- [ ] Credential có TTL/rotation/revocation phù hợp.
- [ ] Không log secret hoặc token.

Triển khai và vận hành:

- [ ] Pre-deploy validation kiểm tra config và secret reference.
- [ ] Startup fail-fast khi cấu hình bắt buộc không hợp lệ.
- [ ] Readiness phản ánh khả năng phục vụ an toàn.
- [ ] Rotation đã được thử nghiệm với connection pool và nhiều instance.
- [ ] Có audit cho secret access và config changes.
- [ ] Có cảnh báo khi refresh thất bại hoặc credential sắp hết hạn.
- [ ] Có runbook xử lý secret compromise và config rollback.
- [ ] Release record ghi artifact, config revision và secret metadata.

## Kết luận

Thiết kế cấu hình môi trường và cấp bí mật an toàn cần giữ artifact bất biến, version hóa cấu hình và lấy secret từ hệ thống quản lý chuyên dụng bằng identity có phạm vi quyền nhỏ. Cùng một image digest có thể được promote qua nhiều môi trường trong khi endpoint, feature flag, secret reference và workload identity được cấu hình riêng. Secret chỉ được cấp cho workload cần dùng, tại runtime và trong thời hạn phù hợp.

Capstone đạt yêu cầu khi nhóm chứng minh được cấu hình được validate trước khi nhận traffic, secret không xuất hiện trong gói phát hành hoặc telemetry, quyền truy cập được tách theo service/environment, rotation có thể thực hiện an toàn và có quy trình xử lý khi credential bị lộ. Release record cần liên kết artifact digest, configuration revision và secret metadata để việc điều tra, rollback và audit có thể thực hiện chính xác.

