# Tách cấu hình theo môi trường khỏi nội dung gói triển khai

Một ứng dụng thường chạy ở nhiều môi trường như development, testing, staging và production. Mã nguồn và artifact đã được kiểm thử nên có thể giống nhau giữa các môi trường, nhưng địa chỉ cơ sở dữ liệu, endpoint dịch vụ, mức log, giới hạn tài nguyên và thông tin xác thực thường khác nhau. Nếu đóng các giá trị này trực tiếp vào gói triển khai, nhóm phải build nhiều biến thể cho cùng một phiên bản phần mềm và khó chứng minh rằng production đang chạy đúng artifact đã kiểm thử.

**Cấu hình theo môi trường** là các giá trị điều khiển cách ứng dụng hoạt động trong một môi trường cụ thể. **Bí mật (secret)** là dữ liệu nhạy cảm cần được bảo vệ, chẳng hạn mật khẩu, API token, private key hoặc thông tin kết nối có quyền truy cập. Hai loại dữ liệu này được cung cấp cho ứng dụng tại thời điểm triển khai hoặc lúc chạy, tách khỏi nội dung artifact.

Nguyên tắc quan trọng là build artifact một lần, kiểm thử artifact đó, rồi promote cùng artifact qua các môi trường. Mỗi môi trường nhận cấu hình và quyền truy cập riêng. Cách làm này giảm khác biệt giữa các bản build, giúp truy vết và hỗ trợ rollback có kiểm soát.

## 1. Phân biệt artifact, cấu hình và bí mật

Artifact chứa chương trình và những tài nguyên cần thiết để thực thi: binary, package, container image hoặc static bundle. Artifact được định danh bằng phiên bản, build ID, checksum hoặc digest. Khi phát hành, nội dung artifact nên bất biến.

Cấu hình mô tả cách chạy artifact trong một môi trường. Ví dụ:

- `APP_ENV` xác định môi trường đang chạy.
- `LOG_LEVEL` quy định mức log.
- `DATABASE_HOST` chỉ định địa chỉ máy chủ cơ sở dữ liệu.
- `PAYMENT_API_URL` xác định endpoint tích hợp thanh toán.
- `REQUEST_TIMEOUT_SECONDS` đặt thời gian chờ cho một lời gọi.
- `FEATURE_REPORT_EXPORT` bật hoặc tắt một khả năng ứng dụng nếu thiết kế hỗ trợ.

Bí mật là một nhóm dữ liệu cấu hình có yêu cầu bảo vệ cao hơn. Ví dụ gồm `DATABASE_PASSWORD`, API token của đối tác, private key ký dữ liệu và credential dùng để pull artifact từ registry. Bí mật không nên được ghi trực tiếp vào source code, Dockerfile, image layer, file static công khai hoặc log.

| Thành phần | Ví dụ | Cách quản lý phù hợp |
|---|---|---|
| Artifact | `orders-api:2.4.1`, image digest | Build, kiểm thử, lưu registry và promote bất biến |
| Cấu hình thường | `LOG_LEVEL=INFO`, endpoint dịch vụ | File cấu hình, biến môi trường hoặc config service |
| Bí mật | Database password, API token | Secret manager hoặc kho bí mật được bảo vệ, cấp quyền theo workload |
| Dữ liệu runtime | Nội dung database, file người dùng tải lên | Database hoặc storage bền vững; không đóng vào artifact |

Không phải mọi giá trị thay đổi giữa các môi trường đều là secret. Endpoint staging và production có thể khác nhau nhưng thường không cần giữ bí mật. Ngược lại, một token có thể giống về mục đích giữa các môi trường nhưng phải có giá trị và quyền hạn riêng cho từng môi trường.

## 2. Vì sao phải tách cấu hình khỏi artifact?

Giả sử pipeline tạo image `orders-api` từ commit `4d2a91c`. Image này được kiểm thử ở staging rồi đưa lên production. Nếu database URL đã được ghi vào image khi build, nhóm phải build image khác cho production. Khi đó, artifact staging và production không còn giống nhau, và kết quả kiểm thử staging không xác nhận trực tiếp nội dung đã được phát hành.

Khi cấu hình được cung cấp lúc chạy, cùng một digest image có thể được triển khai ở hai môi trường:

```text
Staging:
  image: registry.example.com/orders-api@sha256:<same-digest>
  APP_ENV: staging
  DATABASE_HOST: db.staging.internal

Production:
  image: registry.example.com/orders-api@sha256:<same-digest>
  APP_ENV: production
  DATABASE_HOST: db.production.internal
```

Artifact giống nhau, còn cấu hình được cấp theo môi trường. Điều này giúp:

- **Tái lập phát hành:** cùng một artifact có thể được triển khai lại mà không cần build từ đầu.
- **Truy vết:** phân biệt thay đổi mã nguồn với thay đổi cấu hình.
- **Kiểm thử có ý nghĩa:** kết quả kiểm thử artifact không bị thay đổi bởi thao tác build riêng cho production.
- **Rollback rõ ràng:** có thể chọn lại artifact cũ và xác định cấu hình nào cần khôi phục.
- **Giảm rò rỉ dữ liệu:** bí mật không cần xuất hiện trong repository hoặc registry artifact.

Tách cấu hình không có nghĩa mọi giá trị phải được thay đổi tự do. Một số giá trị ảnh hưởng trực tiếp đến schema, giao thức hoặc hành vi tương thích cần được quản lý cùng phiên bản và kiểm tra trước khi áp dụng.

## 3. Các cách cung cấp cấu hình cho ứng dụng

Ứng dụng có thể nhận cấu hình qua nhiều cơ chế. Nên chọn cách phù hợp với nền tảng, kích thước dữ liệu, yêu cầu reload và cách vận hành.

### Biến môi trường

Biến môi trường (environment variables) là cách phổ biến để truyền các giá trị cấu hình đơn giản vào tiến trình. Ví dụ:

```bash
APP_ENV=production
LOG_LEVEL=INFO
DATABASE_HOST=db.production.internal
REQUEST_TIMEOUT_SECONDS=5
```

Ưu điểm là dễ tích hợp với container, service manager và nhiều framework. Tuy nhiên, biến môi trường thường là chuỗi, không tự xác thực kiểu dữ liệu hoặc cấu trúc. Ứng dụng cần parse và kiểm tra giá trị. Biến môi trường cũng có thể bị lộ qua cấu hình process, dump chẩn đoán hoặc log nếu hệ thống vận hành không kiểm soát tốt; không nên xem chúng là một kho secret an toàn tự thân.

### File cấu hình

Ứng dụng có thể đọc file YAML, JSON, TOML, properties hoặc định dạng riêng từ một đường dẫn được chỉ định. File phù hợp khi có nhiều nhóm giá trị lồng nhau, danh sách hoặc cấu hình cần review dưới dạng cấu trúc.

Ví dụ file cấu hình không chứa bí mật:

```yaml
application:
  environment: production
  logLevel: INFO
http:
  port: 8080
  requestTimeoutSeconds: 5
features:
  reportExport: true
```

File cấu hình có thể được mount vào container hoặc đặt ở vị trí do service manager quản lý. Cần kiểm soát quyền đọc/ghi, owner, đường dẫn và quy trình cập nhật. Nếu file chứa secret, nó phải được bảo vệ như secret; định dạng YAML hay JSON không tự cung cấp mã hóa.

### Config service hoặc nền tảng điều phối

Một config service tập trung hoặc nền tảng điều phối có thể cung cấp cấu hình cho nhiều instance. Ví dụ, Kubernetes ConfigMap có thể cung cấp cấu hình không nhạy cảm qua environment variable hoặc volume; một số nền tảng cloud có dịch vụ quản lý tham số tập trung.

Cách tập trung giúp quản lý phiên bản, phân phối và audit dễ hơn khi có nhiều workload. Tuy nhiên, cần xác định hành vi khi config service không truy cập được, cách cache giá trị, thời điểm cập nhật có hiệu lực và cách tránh một thay đổi cấu hình lỗi ảnh hưởng đồng loạt nhiều dịch vụ.

## 4. Quản lý secret an toàn

Secret thường cấp quyền truy cập vào dữ liệu hoặc hệ thống khác, vì vậy cần kiểm soát vòng đời từ tạo, lưu trữ, phân phối, sử dụng đến thu hồi.

Các nguyên tắc cần áp dụng:

- **Lưu trong secret manager:** dùng kho bí mật chuyên dụng hoặc cơ chế secret của nền tảng có kiểm soát truy cập, audit và khả năng mã hóa phù hợp.
- **Least privilege:** mỗi workload chỉ nhận secret cần thiết cho nhiệm vụ của nó; tránh dùng chung một tài khoản quản trị cho nhiều ứng dụng.
- **Phân tách môi trường:** credential development, staging và production phải có phạm vi quyền riêng. Không dùng token production để chạy kiểm thử thông thường.
- **Cấp lúc chạy:** inject secret qua cơ chế được bảo vệ hoặc cho workload lấy secret bằng danh tính workload. Tránh ghi secret vào source, image, build argument, artifact metadata hoặc file static.
- **Không ghi log:** che hoặc loại bỏ giá trị nhạy cảm khỏi log, exception, tracing attribute, command output và báo cáo CI.
- **Rotation và thu hồi:** có quy trình thay credential, cập nhật workload, xác minh kết nối và thu hồi credential cũ.
- **Audit:** ghi nhận ai hoặc workload nào đã truy cập secret, vào thời điểm nào và qua quyền nào; không ghi giá trị secret vào audit log.

Ví dụ với Kubernetes, Secret là đối tượng dùng để cung cấp dữ liệu nhạy cảm cho Pod. Dữ liệu trong manifest thường được biểu diễn bằng Base64, nhưng Base64 chỉ là mã hóa biểu diễn, không phải mã hóa bảo mật. Cần cấu hình encryption at rest cho datastore của cluster, giới hạn RBAC, bảo vệ quyền truy cập API và cân nhắc tích hợp external secret manager. Không nên commit manifest chứa secret thật vào repository chỉ vì giá trị đã được Base64.

## 5. Xác thực cấu hình khi khởi động

Một ứng dụng nên kiểm tra cấu hình ngay khi khởi động, trước khi nhận lưu lượng hoặc bắt đầu xử lý công việc. Nếu thiếu `DATABASE_HOST`, timeout có giá trị âm hoặc endpoint sai định dạng, ứng dụng cần báo lỗi rõ ràng và không đi vào trạng thái sẵn sàng.

Quy trình kiểm tra thường gồm:

1. Đọc cấu hình từ các nguồn được hỗ trợ.
2. Áp dụng quy tắc ưu tiên giữa giá trị mặc định và giá trị được cung cấp.
3. Kiểm tra trường bắt buộc, kiểu dữ liệu, miền giá trị và định dạng.
4. Kiểm tra quan hệ giữa các trường, ví dụ TLS bắt buộc khi dùng endpoint production.
5. Kiểm tra khả năng kết nối đến dependency nếu điều đó phù hợp với readiness/startup logic.
6. Ghi log kết quả xác thực nhưng che các giá trị nhạy cảm.

Ví dụ pseudocode:

```text
config = loadConfiguration()

validateRequired(config.database.host)
validatePort(config.http.port)
validateRange(config.http.timeoutSeconds, min=1, max=60)
validateUrl(config.payment.apiUrl)

if validationFailed:
    logSafeConfigurationErrors()
    exitWithFailure()

startApplication(config)
```

Giá trị mặc định nên được dùng cho những thiết lập an toàn và có ý nghĩa rõ ràng, chẳng hạn mức log mặc định hoặc timeout giới hạn. Không nên đặt default giả cho thông tin bắt buộc như database host, signing key hoặc endpoint thanh toán production vì ứng dụng có thể khởi động với cấu hình sai mà không dễ nhận biết.

## 6. Quy tắc ưu tiên và quản lý thay đổi cấu hình

Một ứng dụng có thể nhận giá trị từ default trong code, file cấu hình, biến môi trường, config service hoặc tham số khởi chạy. Nếu không có quy tắc ưu tiên rõ ràng, hai nguồn có thể ghi đè lẫn nhau và tạo hành vi khó giải thích.

Một thứ tự ưu tiên thường gặp là:

1. Giá trị mặc định an toàn của ứng dụng.
2. File cấu hình nền hoặc cấu hình đóng gói không nhạy cảm.
3. Cấu hình được cấp theo môi trường.
4. Environment variable hoặc tham số triển khai có độ ưu tiên cao hơn theo quy ước đã công bố.
5. Secret được cấp từ secret manager vào đúng trường cần thiết.

Đây chỉ là ví dụ. Thứ tự thực tế phải được tài liệu hóa và nhất quán giữa các môi trường. Không nên để một nguồn cấu hình bí mật bị ghi đè vô tình bởi default hoặc giá trị debug.

Mỗi thay đổi cấu hình cần có chủ sở hữu, lý do, người/phê duyệt phù hợp và lịch sử thay đổi. Với thay đổi quan trọng, nên tạo config revision hoặc version ID, kiểm tra trước khi áp dụng và có cách quay lại revision trước. Điều này giúp phân biệt sự cố do artifact với sự cố do cấu hình.

## 7. Cập nhật cấu hình: reload hay khởi động lại?

Không phải mọi ứng dụng đều tự nhận cấu hình mới khi file hoặc biến môi trường thay đổi. Environment variable thường được đọc từ môi trường của tiến trình tại thời điểm tạo process; sửa giá trị ở nguồn bên ngoài không tự cập nhật tiến trình đang chạy. File mount hoặc config service có thể thay đổi nội dung, nhưng ứng dụng chỉ dùng giá trị mới nếu có cơ chế theo dõi và reload.

Có hai cách phổ biến:

- **Restart/redeploy:** tạo instance mới với cấu hình mới, xác minh instance mới sẵn sàng rồi thay thế instance cũ. Cách này dễ kiểm soát và tạo ranh giới revision rõ, nhưng cần xử lý graceful shutdown và thời gian rollout.
- **Dynamic reload:** ứng dụng đọc lại cấu hình khi nhận tín hiệu hoặc sự kiện cập nhật. Cách này giảm restart, nhưng cần xác thực toàn bộ cấu hình mới trước khi áp dụng và bảo đảm việc chuyển đổi trạng thái là nguyên tử. Nếu cấu hình mới không hợp lệ, nên tiếp tục dùng cấu hình cũ và phát cảnh báo.

Các giá trị có ảnh hưởng đến kết nối hoặc tài nguyên, như database pool, TLS certificate, thread pool hoặc route, có thể cần quy trình thay đổi riêng. Không nên áp dụng từng trường rời rạc nếu các trường cần nhất quán với nhau.

## 8. Cấu hình và rollout giữa các môi trường

Khi promote artifact từ staging sang production, pipeline cần lấy đúng bộ cấu hình được phê duyệt cho môi trường đích. Một manifest triển khai có thể tham chiếu image digest, config revision và secret reference thay vì nhúng giá trị bí mật.

```mermaid
flowchart TD
    A[Build mot artifact] --> B[Test artifact]
    B --> C[Promote cung digest]
    C --> D[Staging config + secrets]
    C --> E[Production config + secrets]
    D --> F[Validate va rollout staging]
    E --> G[Validate va rollout production]
    F --> H[Verify staging]
    G --> I[Verify production]
```

Ví dụ một workload production tham chiếu cấu hình:

```yaml
image: registry.example.com/orders-api@sha256:<digest>
environment: production
configRef: orders-api-production-r18
secretRefs:
  - orders-api/database-credentials
  - orders-api/payment-token
```

Đây là cấu trúc minh họa, không phải schema bắt buộc của một nền tảng cụ thể. `configRef` và `secretRefs` chỉ ra nguồn dữ liệu cần cấp; giá trị secret thực tế được hệ thống bảo mật phân phối cho workload khi chạy.

Trước khi rollout, cần xác minh cấu hình phù hợp với artifact version, dependency và môi trường. Ví dụ, một bản phát hành yêu cầu biến `PAYMENT_API_VERSION` mới phải có cấu hình tương ứng ở staging và production. Nếu thiếu cấu hình, nên chặn rollout trước khi instance mới nhận traffic.

## 9. Drift và tính nhất quán giữa các môi trường

Configuration drift xảy ra khi cấu hình thực tế của môi trường khác với cấu hình được quản lý hoặc phê duyệt. Drift có thể phát sinh do chỉnh sửa thủ công, pipeline lỗi, cập nhật không đồng bộ hoặc một công cụ khác ghi đè giá trị.

Ví dụ, production được chỉnh `LOG_LEVEL=DEBUG` trực tiếp để điều tra sự cố nhưng không ghi nhận thay đổi. Sau đó, pipeline triển khai revision cũ có thể ghi đè giá trị này; hoặc môi trường tiếp tục chạy khác với cấu hình đã review. Cả hai trường hợp đều làm giảm khả năng tái lập và gây khó khăn khi điều tra.

Để kiểm soát drift:

- Lưu cấu hình chuẩn trong hệ thống quản lý có version control hoặc audit trail.
- Hạn chế chỉnh sửa trực tiếp production; nếu cần xử lý khẩn cấp, ghi nhận thay đổi và đưa về quy trình quản lý sau đó.
- So sánh cấu hình thực tế với revision mong muốn theo chu kỳ hoặc trước rollout.
- Dùng infrastructure/configuration as code khi phù hợp để tạo thay đổi có thể review và tái lập.
- Cảnh báo khi phát hiện giá trị khác chuẩn, đồng thời xác định nguồn nào được phép là nguồn sự thật.
- Không in giá trị secret trong báo cáo drift; chỉ báo tên tham chiếu hoặc trạng thái khớp/không khớp.

Mục tiêu là giữ các môi trường khác nhau ở những giá trị được chủ đích cấu hình, đồng thời tránh khác biệt vô tình. Staging và production không cần có cùng endpoint hay secret, nhưng nên dùng cùng cấu trúc cấu hình và quy tắc quản lý.

## 10. Những sai lầm thường gặp

- **Build riêng cho từng môi trường:** dễ tạo ra artifact khác nhau và làm mất ý nghĩa của việc promote artifact đã kiểm thử.
- **Đóng secret vào image hoặc source:** secret có thể tồn tại trong layer, lịch sử Git, cache build hoặc registry ngay cả khi đã xóa ở bước sau.
- **Coi Base64 là mã hóa:** Base64 chỉ chuyển đổi biểu diễn; cần cơ chế mã hóa và kiểm soát truy cập thực sự.
- **Dùng chung credential giữa các môi trường:** làm tăng phạm vi ảnh hưởng khi credential bị lộ và khó thu hồi riêng.
- **Không validate cấu hình:** lỗi chỉ xuất hiện khi request thực tế chạy, khiến rollback và chẩn đoán khó hơn.
- **Giả định sửa environment variable sẽ cập nhật process đang chạy:** tiến trình thường cần được tạo lại để nhận environment mới.
- **Không version hóa cấu hình:** khó xác định giá trị nào đã tạo ra trạng thái runtime hiện tại.
- **Để nhiều nguồn ghi đè không có quy tắc:** kết quả phụ thuộc thứ tự nạp cấu hình và khó tái lập.
- **Log toàn bộ cấu hình để debug:** có thể vô tình lộ password, token hoặc private key.

Khi chuẩn bị triển khai, hãy xác định artifact digest, config revision, các secret reference, nguồn cung cấp, quy tắc ưu tiên, cách validate và cách cập nhật. Sau rollout, ghi nhận revision thực tế và xác minh ứng dụng dùng đúng cấu hình của môi trường. Khi có sự cố, những thông tin này giúp nhóm biết thay đổi đến từ mã nguồn, artifact, cấu hình hay bí mật được cấp cho workload.
