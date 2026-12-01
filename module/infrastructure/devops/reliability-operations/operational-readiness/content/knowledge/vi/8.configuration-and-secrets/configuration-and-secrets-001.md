# Phân loại cấu hình ứng dụng, tham số vận hành và bí mật

Một dịch vụ có thể chạy tốt ở staging nhưng thất bại khi đưa vào production vì một giá trị cấu hình sai, một giới hạn vận hành không phù hợp hoặc một credential đã hết hạn. Các giá trị này thường nằm ở nhiều nơi: trong mã nguồn, biến môi trường, tệp cấu hình, hệ thống quản lý cấu hình, secret manager, pipeline triển khai hoặc giao diện quản trị. Nếu không phân loại và xác định nguồn có thẩm quyền, nhóm khó biết giá trị nào được phép commit, giá trị nào cần thay đổi theo môi trường, ai được quyền chỉnh sửa và dữ liệu nào phải được bảo vệ.

Trong module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, quản lý cấu hình và bí mật là một phần của khả năng vận hành an toàn. Cấu hình quyết định ứng dụng kết nối đến đâu và hoạt động theo chế độ nào; tham số vận hành điều khiển giới hạn, timeout, retry, concurrency và hành vi khi quá tải; bí mật cung cấp thông tin xác thực hoặc khóa bảo vệ. Phân loại đúng giúp nhóm triển khai nhất quán, thay đổi có kiểm soát, xử lý sự cố nhanh và chứng minh readiness bằng bằng chứng.

## 1. Vì sao cần phân loại trước khi lưu và sử dụng

Không phải mọi giá trị cấu hình đều có cùng mục đích hoặc mức độ nhạy cảm. Một URL endpoint, số worker, timeout, feature flag và password database có thể cùng được đọc lúc ứng dụng khởi động, nhưng cách lưu trữ, quyền truy cập, vòng đời và quy trình thay đổi của chúng khác nhau.

Nếu gom tất cả vào một tệp hoặc một nhóm biến môi trường mà không có quy ước, tổ chức dễ gặp các vấn đề:

- Credential bị commit vào Git, in ra log hoặc xuất hiện trong artifact triển khai.
- Tham số production bị sao chép nhầm sang staging hoặc môi trường phát triển.
- Timeout, retry hoặc pool size không phù hợp khiến lỗi ở một phụ thuộc khuếch đại thành sự cố toàn hệ thống.
- Nhiều nguồn cấu hình ghi đè lẫn nhau khiến người vận hành không xác định được giá trị có hiệu lực.
- Thay đổi một feature flag hoặc endpoint không có owner, lịch sử hay khả năng quay lại.
- Secret hết hạn hoặc bị thu hồi nhưng không có quy trình xoay vòng và xác minh workload.
- Đội trực không biết cấu hình nào được phép chỉnh trong sự cố và ai có thẩm quyền phê duyệt.

Phân loại là bước đầu để quyết định cách quản lý. Mỗi giá trị nên có mục đích, phạm vi, mức nhạy cảm, nguồn cung cấp, owner, cách thay đổi và thời hạn hoặc điều kiện rà soát.

## 2. Ba nhóm chính cần phân biệt

### 2.1. Cấu hình ứng dụng (application configuration)

Cấu hình ứng dụng mô tả các lựa chọn mà ứng dụng cần để hoạt động trong một môi trường hoặc với một tích hợp cụ thể. Ví dụ:

- Endpoint của dịch vụ nội bộ hoặc nhà cung cấp.
- Tên database, schema, topic, queue hoặc bucket mà ứng dụng sử dụng.
- Chế độ chạy, locale, timezone hoặc định dạng dữ liệu.
- Feature flag và lựa chọn bật/tắt một chức năng.
- Tên profile, nhóm tenant, route nghiệp vụ hoặc chính sách xử lý.
- Cấu hình logging, tracing và mức độ quan sát.

Nhóm này thường thay đổi theo môi trường hoặc theo kiến trúc tích hợp. Một số giá trị có thể được công khai trong repository nếu không chứa thông tin nhạy cảm; một số giá trị khác như endpoint nội bộ, tên tài nguyên hoặc cấu trúc mạng có thể cần giới hạn quyền đọc dù không phải credential.

Điểm cần phân biệt: cấu hình ứng dụng mô tả ứng dụng cần kết nối hoặc hành xử như thế nào. Nó không nhất thiết là tham số điều khiển năng lực hay thông tin xác thực.

### 2.2. Tham số vận hành (operational parameters)

Tham số vận hành điều khiển giới hạn, tài nguyên và hành vi runtime của ứng dụng. Chúng có ảnh hưởng trực tiếp đến hiệu năng, độ ổn định, khả năng mở rộng và cách dịch vụ suy giảm khi có sự cố.

Ví dụ thường gặp:

- Connection pool size, worker count, thread pool và concurrency limit.
- Request timeout, connect timeout, read timeout và deadline.
- Retry count, backoff, jitter, circuit breaker threshold và rate limit.
- Queue batch size, maximum in-flight messages và consumer parallelism.
- Cache TTL, cache size, eviction policy và giới hạn bộ nhớ.
- CPU/memory request và limit, autoscaling threshold, replica count.
- Log level, sampling rate và giới hạn kích thước payload.
- Graceful shutdown timeout, health check interval và readiness delay.

Các giá trị này cần có owner kỹ thuật, giới hạn an toàn, giá trị mặc định hợp lý và bằng chứng kiểm thử. Không nên tăng retry, pool size hoặc concurrency chỉ để xử lý một triệu chứng tức thời mà không xem xét năng lực của phụ thuộc. Ví dụ, tăng số worker có thể làm backlog giảm nhưng đồng thời đẩy database vào trạng thái bão hòa.

### 2.3. Bí mật (secrets)

Bí mật là dữ liệu được dùng để xác thực, cấp quyền, mã hóa hoặc chứng minh danh tính. Nếu bị lộ, người khác có thể truy cập hệ thống, giả mạo workload, đọc dữ liệu hoặc giải mã thông tin.

Ví dụ:

- Password database, API key, access token và refresh token.
- Private key, client secret, certificate key pair và signing key.
- Credential của tài khoản dịch vụ, CI/CD hoặc nhà cung cấp.
- Encryption key, data key và key dùng để ký webhook hoặc JWT.
- Recovery code hoặc thông tin xác thực khẩn cấp.

Secret phải được lưu trong hệ thống quản lý bí mật hoặc cơ chế bảo vệ tương đương, với quyền đọc tối thiểu, mã hóa, audit và vòng đời xác định. Không commit giá trị secret vào source code, tệp `.env` được chia sẻ, manifest công khai, log hoặc ticket.

### Bảng so sánh

| Tiêu chí | Cấu hình ứng dụng | Tham số vận hành | Bí mật |
|---|---|---|---|
| Mục đích | Chọn endpoint, chế độ và hành vi ứng dụng | Điều khiển giới hạn và hành vi runtime | Xác thực, cấp quyền, ký hoặc mã hóa |
| Ví dụ | API base URL, feature flag, schema name | Timeout, pool size, retry, worker count | Password, token, private key |
| Mức nhạy cảm | Từ công khai đến nội bộ | Thường nội bộ; một số giá trị tiết lộ kiến trúc | Cao, cần bảo vệ đặc biệt |
| Nơi lưu phổ biến | Tệp cấu hình, config service, environment-specific values | Config service, deployment values, runtime config | Secret manager, vault hoặc cơ chế secret chuyên dụng |
| Quyền thay đổi | Owner ứng dụng hoặc cấu hình | Owner ứng dụng/vận hành theo phạm vi | Secret owner và hệ thống quản lý danh tính |
| Kiểm soát chính | Versioning, schema validation, review | Giới hạn an toàn, kiểm thử tải, audit thay đổi | Least privilege, encryption, rotation, audit |

Một giá trị có thể thuộc nhiều góc phân loại. Ví dụ, URL database là cấu hình ứng dụng; username có thể là thông tin nhạy cảm; password là secret. Một endpoint nội bộ không phải secret theo nghĩa xác thực nhưng vẫn có thể là thông tin nội bộ cần giới hạn quyền đọc. Hãy phân loại theo cả mục đích lẫn mức độ nhạy cảm, không chỉ theo tên trường.

## 3. Phân loại theo độ nhạy và tác động

Ngoài ba nhóm theo chức năng, nên gán nhãn mức độ nhạy cảm để chọn quyền truy cập và cách lưu phù hợp.

| Mức phân loại tham khảo | Ví dụ | Cách xử lý |
|---|---|---|
| Public | Tên sản phẩm, URL tài liệu công khai, feature flag không nhạy cảm | Có thể lưu trong repository công khai nếu không làm lộ cấu trúc nội bộ |
| Internal | Endpoint nội bộ, tên queue, topology, thông tin triển khai | Chỉ chia sẻ trong phạm vi công việc cần thiết; kiểm soát quyền repository và tài liệu |
| Confidential | Tenant identifier nhạy cảm, cấu hình có thể tiết lộ dữ liệu hoặc bề mặt tấn công, thông tin khách hàng | Giới hạn người truy cập, mã hóa khi lưu/truyền, audit và chính sách retention |
| Secret / Restricted | Password, token, private key, signing key, encryption key | Secret manager hoặc HSM/KMS phù hợp, quyền tối thiểu, rotation, audit và quy trình ứng phó khi lộ |

Tên mức phân loại có thể khác nhau giữa các tổ chức. Cần dùng chính sách dữ liệu hiện hành để ánh xạ và xác định người có thẩm quyền. Một trường không phải secret vẫn có thể là confidential; một secret có thể yêu cầu kiểm soát nghiêm ngặt hơn cả dữ liệu confidential thông thường.

Đánh giá tác động khi giá trị bị thay đổi hoặc bị lộ:

- Có thể làm ứng dụng kết nối đến hệ thống sai hoặc gửi dữ liệu sai nơi không?
- Có thể làm tăng tải, giảm độ sẵn sàng hoặc gây mất dữ liệu không?
- Có thể mở rộng quyền, bỏ qua xác thực hoặc cho phép truy cập trái phép không?
- Có thể ảnh hưởng đến nhiều dịch vụ vì được dùng chung không?
- Có thể khôi phục về giá trị trước mà không gây mất tương thích không?

Kết quả phân loại nên được ghi vào schema, catalog hoặc tài liệu cấu hình để pipeline và người review có thể áp dụng kiểm soát tương ứng.

## 4. Chọn nguồn có thẩm quyền cho từng loại giá trị

Một giá trị cấu hình có thể được cung cấp từ nhiều nơi: default trong ứng dụng, file cấu hình, biến môi trường, config service, tham số của container, secret manager hoặc tham số truyền khi chạy. Nếu không có quy tắc ưu tiên rõ, cùng một ứng dụng có thể hoạt động khác nhau tùy cách triển khai.

### 4.1. Xác định source of truth

Mỗi giá trị cần có một nguồn có thẩm quyền (source of truth) và cơ chế cập nhật được thống nhất. Ví dụ:

| Loại giá trị | Nguồn có thể phù hợp | Bằng chứng quản lý |
|---|---|---|
| Default không nhạy cảm | Mã nguồn ứng dụng | Commit, review và version phát hành |
| Endpoint hoặc feature flag theo môi trường | Config repository hoặc config service | Change record, owner, audit và lịch sử giá trị |
| Timeout, pool size, retry limit | Config repository hoặc runtime config có kiểm soát | Review, kiểm thử, giới hạn và kết quả quan sát |
| Password, API key, private key | Secret manager hoặc HSM/KMS | Secret version, access audit, rotation record |
| Giá trị do nền tảng cấp | Metadata/service discovery hoặc workload identity | Owner nền tảng, policy và log cấp phát |

Không nên duy trì cùng một giá trị trong nhiều nơi mà không biết nơi nào thắng. Nếu có fallback, cần định nghĩa rõ khi nguồn chính không khả dụng, giá trị fallback có an toàn không và người vận hành có nhận biết được việc fallback đang diễn ra không.

### 4.2. Quy tắc ưu tiên cấu hình

Một ứng dụng có thể dùng quy tắc ưu tiên như sau:

1. Default an toàn được khai báo trong ứng dụng.
2. Tệp cấu hình chung được đóng gói cùng phiên bản.
3. Cấu hình riêng cho môi trường.
4. Giá trị runtime được cấp bởi config service hoặc deployment platform.
5. Override khẩn cấp được phê duyệt, có audit và thời hạn.

Đây chỉ là ví dụ. Secret cần được resolve qua nguồn secret riêng và không nên đưa vào cùng một file cấu hình thông thường. Thứ tự thực tế phải được tài liệu hóa và kiểm thử, bao gồm hành vi khi hai nguồn cùng khai báo một khóa, khi giá trị rỗng, khi nguồn không truy cập được và khi một override hết hạn.

Không để override khẩn cấp tồn tại vĩnh viễn. Mỗi override nên có người yêu cầu, người phê duyệt, lý do, thời điểm bắt đầu, thời hạn và ticket theo dõi để đưa cấu hình về nguồn chuẩn.

### 4.3. Phân biệt build-time và runtime configuration

Build-time configuration được cố định khi tạo artifact, chẳng hạn bật một module biên dịch hoặc chọn dependency. Runtime configuration được cung cấp khi ứng dụng chạy, chẳng hạn endpoint, feature flag, pool size hoặc timeout.

Với cùng một artifact được promote qua staging và production, các giá trị môi trường nên được cung cấp lúc triển khai hoặc lúc chạy nếu có thể. Nhờ đó, nhóm không phải build lại một phiên bản khác chỉ vì endpoint production thay đổi. Tuy nhiên, một số giá trị thực sự ảnh hưởng đến nội dung artifact vẫn cần được cố định ở build-time; cần ghi rõ và không đóng gói secret vào artifact.

## 5. Quản lý cấu hình ứng dụng an toàn

### 5.1. Dùng schema và validation

Một cấu hình cần có tên, kiểu dữ liệu, ý nghĩa, giá trị mặc định, phạm vi hợp lệ và owner. Ví dụ, `request_timeout_ms` phải là số dương trong khoảng cho phép; `environment` phải thuộc tập giá trị đã định; endpoint phải đúng scheme và host được phép.

Validation nên diễn ra trước khi ứng dụng nhận traffic. Nếu cấu hình bắt buộc thiếu hoặc sai, ứng dụng nên fail fast với thông báo không chứa giá trị nhạy cảm. Không nên âm thầm thay một giá trị quan trọng bằng default không an toàn.

Ví dụ cấu hình không nhạy cảm:

```yaml
application:
  name: checkout
  environment: production
  order_service:
    base_url: https://orders.internal.example
    connect_timeout_ms: 500
    request_timeout_ms: 1800
  features:
    saved_payment_method: false
```

Các endpoint và giá trị ở trên chỉ minh họa. Cấu hình thật cần lấy từ hệ thống nội bộ được phê duyệt và giới hạn theo môi trường. Schema nên ngăn việc dùng endpoint development trong production hoặc bật một tính năng chưa được phép.

### 5.2. Tránh cấu hình mơ hồ và default nguy hiểm

Tên biến cần mô tả đơn vị và ý nghĩa. `TIMEOUT=30` không cho biết 30 mili giây, giây hay phút; `MAX_CONNECTIONS` không cho biết giới hạn cho mỗi instance hay toàn cụm. Nên dùng tên như `REQUEST_TIMEOUT_MS` và ghi rõ phạm vi.

Default nên an toàn và phù hợp với mục đích chạy. Một cấu hình production không nên tự chuyển sang chế độ debug, mở CORS rộng hoặc bỏ xác thực khi thiếu biến. Với giá trị bắt buộc, nên yêu cầu cung cấp rõ ràng thay vì tự đoán.

### 5.3. Kiểm soát thay đổi runtime

Một số cấu hình có thể được thay đổi mà không cần khởi động lại ứng dụng. Trước khi hỗ trợ hot reload, cần xác định:

- Giá trị nào có thể cập nhật động và giá trị nào chỉ đọc khi khởi động.
- Cách xác thực schema và áp dụng thay đổi nguyên tử.
- Cách xử lý nếu chỉ một phần instance nhận cấu hình mới.
- Thời gian lan truyền, cache và khả năng quay lại phiên bản trước.
- Cách ghi audit và xác định instance đang dùng version nào.
- Thay đổi nào cần approval hoặc rollout theo từng nhóm.

Không nên để cấu hình quan trọng thay đổi mà không có dấu vết. Dashboard hoặc endpoint chẩn đoán có thể hiển thị version/hash cấu hình đang áp dụng, nhưng không được hiển thị secret hoặc giá trị confidential vượt quyền người xem.

## 6. Quản lý tham số vận hành có giới hạn an toàn

Tham số vận hành thường có mối quan hệ với nhau. Tăng timeout có thể giữ connection lâu hơn; tăng retry có thể nhân số request; tăng concurrency có thể vượt năng lực database; giảm cache TTL có thể làm tăng tải backend.

### 6.1. Ghi ý nghĩa và giới hạn

Mỗi tham số quan trọng nên có:

- Mục đích và thành phần chịu ảnh hưởng.
- Đơn vị, phạm vi áp dụng và giá trị hiện tại.
- Giá trị mặc định, min/max và lý do của giới hạn.
- Quan hệ với timeout, retry, pool, queue, quota và capacity khác.
- Owner được phép đề xuất hoặc phê duyệt thay đổi.
- Cách kiểm thử và chỉ số xác nhận sau khi áp dụng.
- Cách quay lại giá trị trước và điều kiện dừng.

Không nên chọn giới hạn chỉ dựa trên một instance. Ví dụ, pool size 50 trên mỗi pod với 20 pod có thể tạo tối đa 1.000 kết nối, vượt giới hạn database dù mỗi pod riêng lẻ có vẻ hợp lý. Cần tính tổng theo quy mô rollout và autoscaling.

### 6.2. Quan hệ giữa timeout, retry và deadline

Timeout cần phù hợp với thời gian người dùng hoặc caller có thể chờ. Retry chỉ nên áp dụng cho lỗi tạm thời và thao tác an toàn để thử lại; cần backoff, jitter, giới hạn số lần và tổng deadline. Nếu mỗi lớp đều retry độc lập, một request có thể tạo ra nhiều lần gọi đến phụ thuộc và khuếch đại sự cố.

Ví dụ, một request đi qua API gateway, service checkout và payment provider. Nếu mỗi lớp có ba lần retry, số lần gọi downstream có thể tăng theo cấp số nhân trong một số thiết kế. Cần xác định retry owner, ngân sách retry tổng thể và cách xử lý idempotency cho thao tác ghi.

### 6.3. Thay đổi theo từng bước và theo dõi

Với tham số ảnh hưởng lớn, nên triển khai theo canary hoặc một nhóm instance trước. Theo dõi latency, error rate, saturation, queue age, connection count và SLI/SLO. Dừng thay đổi khi vượt ngưỡng đã định. Không tăng đồng thời nhiều tham số liên quan nếu chưa có cách xác định nguyên nhân khi kết quả xấu đi.

Tham số có thể được điều chỉnh trong sự cố, nhưng cần ghi lại giá trị trước/sau, người thực hiện, lý do và thời hạn. Sau khi sự cố kết thúc, owner cần đánh giá liệu thay đổi tạm thời có nên trở thành cấu hình chuẩn hay phải hoàn nguyên.

## 7. Lưu trữ và cấp phát bí mật

### 7.1. Secret manager là nguồn quản lý chính

Secret manager hoặc dịch vụ quản lý khóa chuyên dụng giúp lưu bí mật có mã hóa, phân quyền, versioning, audit và rotation. Workload nên lấy secret bằng danh tính riêng của nó thay vì dùng một credential dùng chung được nhúng trong image hoặc repository.

Một luồng cấp phát điển hình:

1. Tạo danh tính workload cho ứng dụng hoặc pipeline.
2. Cấp quyền chỉ đọc đúng secret cần thiết trong đúng môi trường.
3. Workload xác thực bằng cơ chế danh tính được hỗ trợ, ưu tiên credential ngắn hạn khi phù hợp.
4. Secret manager trả secret hoặc tham chiếu theo cơ chế bảo vệ.
5. Ứng dụng sử dụng secret trong bộ nhớ hoặc file mount được bảo vệ.
6. Truy cập được ghi audit và có thể đối chiếu với workload identity.

Không nên cấp quyền đọc toàn bộ secret trong tài khoản chỉ vì một ứng dụng cần một password. Phạm vi quyền nên giới hạn theo secret, môi trường, workload và hành động cần thiết.

### 7.2. Không nhầm mã hóa với quản lý bí mật

Base64 chỉ là mã hóa biểu diễn (encoding), không bảo vệ bí mật. Việc đặt một password trong YAML rồi base64-encode không biến nó thành an toàn. Cần mã hóa khi lưu và truyền, kiểm soát ai có thể giải mã, audit việc truy cập và quản lý vòng đời key.

Tệp Kubernetes Secret cũng cần được bảo vệ bằng cấu hình mã hóa dữ liệu trong etcd, RBAC phù hợp và chính sách truy cập cluster. Không nên coi việc object có tên `Secret` là bằng chứng rằng dữ liệu đã được bảo vệ đầy đủ.

### 7.3. Tránh để secret rò rỉ qua các kênh phụ

Secret có thể bị lộ qua:

- Source code, Git history, file `.env`, image layer hoặc package.
- Biến môi trường bị in ra trong debug dump, process inspection hoặc crash report.
- Command line argument, shell history hoặc log pipeline.
- Output của lệnh plan, deploy, test hoặc công cụ quản trị.
- Ticket, chat, email, tài liệu hướng dẫn hoặc ảnh chụp màn hình.
- Backup, state file, artifact build và cache không được bảo vệ.
- Telemetry, exception message hoặc endpoint chẩn đoán.

Không ghi secret vào log, kể cả khi log chỉ được xem bởi đội nội bộ. Nếu cần xác minh ứng dụng đã lấy đúng secret version, có thể ghi version ID hoặc trạng thái thành công mà không ghi giá trị bí mật.

### 7.4. Cấp phát secret qua môi trường chạy

Có thể cấp secret qua environment variable hoặc file mount tùy nền tảng. Cần hiểu giới hạn của từng cách:

- Environment variable dễ tích hợp nhưng có thể xuất hiện trong process dump, diagnostic output hoặc công cụ quản trị.
- File mount có thể hỗ trợ quyền file và cập nhật nội dung, nhưng cần bảo vệ volume, đường dẫn và quyền đọc.
- Sidecar hoặc agent có thể lấy secret và refresh, nhưng bổ sung một phụ thuộc cần được giám sát.
- Workload identity giảm nhu cầu lưu credential dài hạn, nhưng cần cấu hình đúng trust relationship và quyền.

Không có một phương thức duy nhất phù hợp mọi hệ thống. Hãy chọn cách cấp phát có kiểm soát, hạn chế secret tồn tại lâu trong bộ nhớ hoặc đĩa, và bảo đảm đội trực biết cách kiểm tra trạng thái mà không cần xem giá trị.

## 8. Vòng đời, rotation và thu hồi secret

Secret có vòng đời: tạo, cấp phát, sử dụng, xoay vòng, thu hồi và xác minh. Nếu chỉ tập trung vào lưu trữ an toàn mà không có rotation, một credential bị lộ có thể tiếp tục được dùng trong thời gian dài.

### 8.1. Lập lịch rotation

Rotation có thể được kích hoạt theo chu kỳ, khi nhân sự hoặc workload thay đổi, khi nhà cung cấp yêu cầu, khi credential sắp hết hạn hoặc khi có dấu hiệu bị lộ. Tần suất cần dựa trên chính sách bảo mật, khả năng của hệ thống và mức độ rủi ro.

Mỗi secret nên có metadata:

- Owner và workload được phép sử dụng.
- Mục đích, môi trường và phạm vi quyền.
- Secret version hoặc key identifier.
- Ngày tạo, ngày hết hạn và thời điểm rotation tiếp theo.
- Hệ thống phụ thuộc và cách cập nhật consumer.
- Runbook rotation, rollback và thu hồi khẩn cấp.
- Kênh audit và người nhận cảnh báo khi truy cập bất thường.

### 8.2. Rotation không gây gián đoạn

Với credential hỗ trợ hai phiên bản đồng thời, có thể dùng quy trình overlap:

1. Tạo credential mới với quyền tối thiểu tương đương.
2. Cấp secret version mới cho workload hoặc secret reference.
3. Triển khai dần và xác nhận các instance mới xác thực thành công.
4. Theo dõi lỗi xác thực và xác nhận không còn consumer dùng credential cũ.
5. Thu hồi credential cũ.
6. Xác minh credential cũ không còn hiệu lực và đóng rotation record.

Nếu hệ thống chỉ cho phép một credential hoạt động, cần có cửa sổ thay đổi và phương án phục hồi rõ. Với signing key hoặc encryption key, rotation có thể cần giai đoạn chấp nhận cả key cũ và mới để xác minh chữ ký hoặc giải mã dữ liệu đã tạo trước đó. Không thu hồi key cũ trước khi hiểu ảnh hưởng đến dữ liệu và token đang tồn tại.

### 8.3. Thu hồi khẩn cấp khi secret bị lộ

Khi nghi ngờ secret bị lộ, cần kích hoạt quy trình ứng phó phù hợp:

- Xác định secret, owner, phạm vi quyền, workload và hệ thống phụ thuộc.
- Thu hồi hoặc vô hiệu hóa credential theo mức độ khẩn cấp.
- Tạo credential mới và cập nhật consumer theo kế hoạch an toàn.
- Kiểm tra audit log để xác định truy cập bất thường và phạm vi ảnh hưởng.
- Xoay các secret khác có thể bị ảnh hưởng nếu có nguy cơ dùng chung hoặc bị truy cập cùng lúc.
- Xử lý bản sao trong Git history, artifact, log và backup theo quy trình bảo mật.
- Ghi lại quyết định, thời điểm, người thực hiện và xác minh sau xử lý.

Xóa dòng secret khỏi commit mới không làm giá trị cũ biến mất khỏi Git history hoặc các bản sao đã tải xuống. Credential cần được thu hồi trước; việc xử lý bản sao lịch sử là bước bổ sung theo quy trình của tổ chức.

## 9. Phân quyền và sở hữu trách nhiệm

Mỗi loại cấu hình cần owner cụ thể. Người có quyền sửa cấu hình ứng dụng không mặc nhiên cần quyền đọc secret; người trực có thể cần quyền kích hoạt quy trình rotation nhưng không nhất thiết được xem private key.

| Hoạt động | Owner thường phù hợp | Kiểm soát cần có |
|---|---|---|
| Định nghĩa cấu hình ứng dụng | Application Owner | Schema, review, versioning và môi trường |
| Đặt tham số runtime | Application Owner cùng Operations/SRE | Giới hạn an toàn, kiểm thử, rollout và audit |
| Quản lý endpoint và tích hợp | Service Owner hoặc Integration Owner | Phê duyệt thay đổi, kiểm tra connectivity và phân tách môi trường |
| Lưu và cấp phát secret | Secret Owner/Security hoặc Platform theo mô hình | Secret manager, least privilege, audit và rotation |
| Cấp danh tính workload | Identity/Platform Owner | Workload identity, quyền tối thiểu và thời hạn credential |
| Theo dõi cấu hình production | Operations/SRE | Dashboard trạng thái, version, cảnh báo và runbook |
| Chấp nhận ngoại lệ | Người có thẩm quyền theo chính sách | Lý do, phạm vi, biện pháp giảm thiểu và thời hạn |

Đội phát triển thường sở hữu ý nghĩa và hành vi cấu hình ứng dụng. Đội nền tảng sở hữu cơ chế cung cấp cấu hình và secret dùng chung. Security xác định tiêu chuẩn và tư vấn rủi ro. Operations theo dõi thay đổi production và điều phối xử lý. Service Owner bảo đảm trách nhiệm giữa các đội được xác định, bao gồm người thay thế và đường chuyển cấp.

## 10. Ví dụ cấu hình và tham chiếu secret cho dịch vụ checkout

Giả sử checkout gọi Order Service và Payment Provider, dùng database riêng và có một số tham số vận hành cần điều chỉnh theo tải. Có thể tách dữ liệu thành các phần:

**Cấu hình ứng dụng:** endpoint Order Service, tên queue, feature flag và chế độ hoạt động. Các giá trị này nằm trong config repository hoặc config service theo môi trường, có schema và owner.

**Tham số vận hành:** timeout, retry budget, connection pool và worker concurrency. Những giá trị này được kiểm thử tải, có min/max và được theo dõi sau thay đổi. Thay đổi production cần review và rollout có kiểm soát.

**Bí mật:** password database, credential Payment Provider và signing key. Các giá trị này nằm trong secret manager, được cấp qua workload identity và có lịch rotation.

Ví dụ manifest cấu hình tham chiếu, không chứa secret thật:

```yaml
service: checkout
environment: production
application_config:
  order_service_url: "https://orders.internal.example"
  payment_provider: "primary"
  enable_saved_payment: false
operational_parameters:
  request_timeout_ms: 1800
  connect_timeout_ms: 500
  max_retry_attempts: 2
  database_pool_max: 24
  worker_concurrency: 12
secret_references:
  database_password:
    provider: approved-secret-manager
    path: "production/checkout/database-password"
    version: "current"
  payment_api_key:
    provider: approved-secret-manager
    path: "production/checkout/payment-api-key"
    version: "current"
ownership:
  application_config: checkout-development
  operational_parameters: checkout-service-owner
  secret_access_policy: platform-security
```

Các đường dẫn secret và giá trị chỉ mang tính minh họa. Manifest thật cần dùng cơ chế tham chiếu mà nền tảng hỗ trợ; không được đưa secret value vào file này. Quyền đọc từng secret phải giới hạn cho đúng workload và môi trường.

Khi Payment Provider yêu cầu đổi API key, Secret Owner tạo version mới và cập nhật secret reference. Đội phát triển xác nhận ứng dụng đọc được version mới; Operations theo dõi lỗi xác thực và tỷ lệ giao dịch; Platform kiểm tra quyền workload identity. Sau khi các instance đã chuyển sang version mới và không còn request dùng key cũ, owner thu hồi key cũ và lưu bằng chứng rotation.

## 11. Đưa cấu hình và bí mật vào Operational Readiness Review

ORR cần xác minh cấu hình production có thể được hiểu, bảo vệ, thay đổi và phục hồi. Bằng chứng cần cho thấy giá trị có hiệu lực và owner thực tế, không chỉ là một tệp cấu hình đã được commit.

| Hạng mục | Bằng chứng cần xem | Câu hỏi readiness |
|---|---|---|
| Phân loại cấu hình | Catalog/schema, nhãn độ nhạy, owner và source of truth | Có biết giá trị nào là app config, runtime parameter và secret không? |
| Cấu hình theo môi trường | Config repository, deployment values và lịch sử thay đổi | Có tránh nhầm giá trị giữa staging và production không? |
| Validation | Schema validation, startup check và policy result | Cấu hình thiếu hoặc sai có được phát hiện trước khi nhận traffic không? |
| Tham số vận hành | Baseline, giới hạn, kết quả load test và change record | Timeout, retry, pool và concurrency có phù hợp năng lực không? |
| Secret storage | Secret manager, encryption, RBAC và workload identity | Secret có được bảo vệ và cấp đúng workload không? |
| Secret rotation | Rotation record, version, expiry và kết quả xác minh | Có thể xoay và thu hồi mà không gây gián đoạn không? |
| Audit và logging | Access audit, log redaction và kiểm tra artifact | Secret có bị lộ qua log, pipeline hoặc file không? |
| Runtime state | Config version/hash, rollout status và dashboard | Có biết instance nào đang dùng cấu hình nào không? |
| Runbook | Hướng dẫn thay config, rotation, revoke và khôi phục | Đội trực có thể xử lý khi cấu hình sai hoặc secret hết hạn không? |

### Checklist trước khi tiếp nhận production

- [ ] Mỗi giá trị quan trọng có loại, mục đích, owner và nguồn có thẩm quyền.
- [ ] Cấu hình ứng dụng được tách khỏi tham số vận hành và secret.
- [ ] Giá trị theo môi trường được quản lý riêng, có validation và lịch sử.
- [ ] Tham số quan trọng có đơn vị, min/max, default và bằng chứng kiểm thử.
- [ ] Secret không nằm trong source code, image, log, ticket hoặc artifact không được bảo vệ.
- [ ] Workload dùng danh tính riêng và quyền đọc secret tối thiểu.
- [ ] Secret manager có encryption, access audit và chính sách rotation.
- [ ] Có cách xác minh version cấu hình đang áp dụng mà không hiển thị secret.
- [ ] Thay đổi runtime có review, audit, rollout và điều kiện rollback.
- [ ] Runbook mô tả xử lý cấu hình sai, secret hết hạn, rotation và revoke khẩn cấp.
- [ ] Các ngoại lệ có người phê duyệt, biện pháp giảm thiểu và ngày hết hạn.

Nếu một tiêu chí chưa đạt, cần ghi rõ mức độ rủi ro, owner và hành động khắc phục. Việc ứng dụng khởi động thành công không chứng minh secret được bảo vệ đúng hoặc tham số vận hành phù hợp với tải production.

## 12. Những sai lầm thường gặp

- **Gọi mọi giá trị là config:** không nhận diện secret và thông tin confidential dẫn đến lưu trữ hoặc chia sẻ sai cách. Phân loại theo mục đích và độ nhạy.
- **Đưa secret vào biến môi trường rồi cho rằng đã an toàn:** môi trường chạy có thể bị dump hoặc hiển thị qua công cụ chẩn đoán. Chọn phương thức cấp phát và kiểm soát quyền phù hợp.
- **Dùng Base64 để “mã hóa” password:** Base64 không bảo mật dữ liệu. Dùng secret manager và mã hóa thực sự.
- **Lưu secret trong Git rồi xóa ở commit sau:** lịch sử vẫn có thể chứa giá trị cũ. Thu hồi credential và xử lý bản sao theo quy trình.
- **Không có source of truth:** nhiều nguồn ghi đè khiến giá trị hiệu lực khó xác định. Chọn nguồn có thẩm quyền và quy tắc precedence.
- **Dùng default nguy hiểm:** ứng dụng có thể chạy với debug, quyền rộng hoặc endpoint sai khi thiếu cấu hình. Validation và fail fast với giá trị bắt buộc.
- **Tăng retry hoặc concurrency không tính tải tổng:** có thể làm phụ thuộc quá tải. Kiểm tra quan hệ giữa các tham số và giới hạn toàn hệ thống.
- **Rotation chỉ thay secret trong vault:** workload có thể vẫn giữ giá trị cũ trong cache hoặc process. Xác minh mọi consumer đã chuyển trước khi revoke.
- **Không ghi owner:** khi secret hết hạn hoặc config gây sự cố, không ai chịu trách nhiệm điều phối. Gán owner và người thay thế.
- **Không biết instance dùng config version nào:** khó điều tra rollout không đồng nhất. Ghi version/hash an toàn và theo dõi trạng thái triển khai.

Phân loại cấu hình ứng dụng, tham số vận hành và bí mật giúp mỗi giá trị có cách quản lý phù hợp với mục đích và rủi ro. Khi nguồn có thẩm quyền, owner, quyền truy cập, validation, lịch sử thay đổi và vòng đời được xác định rõ, đội phát triển và vận hành có thể thay đổi production có kiểm soát, xử lý sự cố nhanh và cung cấp bằng chứng đáng tin cậy cho Operational Readiness Review.
