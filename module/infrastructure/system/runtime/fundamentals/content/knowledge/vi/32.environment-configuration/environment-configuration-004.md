# Cấu hình chỉ áp dụng lúc khởi động và cấu hình có thể thay đổi khi chạy

Một chương trình cần cấu hình để biết phải kết nối tới đâu, dùng bao nhiêu worker, bật tính năng nào, giới hạn tài nguyên ra sao và xử lý lỗi theo chính sách nào. Một số giá trị chỉ được đọc khi chương trình khởi động vì chúng quyết định cách tạo runtime hoặc tài nguyên nền tảng. Những giá trị khác có thể thay đổi khi chương trình đang chạy, chẳng hạn mức log, feature flag, ngưỡng rate limit hoặc danh sách endpoint.

Hai loại cấu hình này có vòng đời khác nhau. **Startup configuration** được đọc và kiểm tra trước khi khởi tạo các thành phần phụ thuộc; sau khi khởi động, các thành phần thường dùng một snapshot ổn định. **Dynamic configuration** có thể được cập nhật trong lúc runtime hoạt động, nhưng cần cơ chế xác thực, công bố phiên bản mới, đồng bộ giữa các thành phần và rollback nếu cấu hình mới gây lỗi.

Bài học thuộc chương **Cấu hình môi trường** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho service, process, worker, VM, ứng dụng desktop, job nền và hệ thống phân tán; cơ chế đọc file, biến môi trường, reload và publish cấu hình phụ thuộc nền tảng.

## 1. Cấu hình là đầu vào điều khiển hành vi runtime

Cấu hình mô tả những lựa chọn mà chương trình sử dụng trong một môi trường cụ thể:

- Địa chỉ và thông tin kết nối tới dependency.
- Số worker, thread hoặc giới hạn concurrency.
- Timeout, deadline, retry và backoff.
- CPU, memory, queue và connection pool limits.
- Đường dẫn file, thư mục dữ liệu và log.
- Feature flag và mức độ khả dụng của tính năng.
- Chính sách xác thực, quyền và bảo mật.
- Ngưỡng cảnh báo, sampling và telemetry.
- Chế độ hoạt động như development, test, staging hoặc production.

Code mô tả khả năng và logic của chương trình; cấu hình chọn cách những khả năng đó được sử dụng trong một môi trường cụ thể. Tách cấu hình khỏi code giúp cùng một bản build có thể chạy ở nhiều môi trường mà không phải sửa mã nguồn.

### 1.1. Cấu hình không phải trạng thái runtime

Cấu hình là ý định hoặc chính sách điều khiển hành vi. Trạng thái runtime là điều đang xảy ra:

| Cấu hình | Trạng thái runtime |
| --- | --- |
| Worker limit = 16 | Hiện có 12 worker đang chạy |
| Log level = INFO | Logger hiện đang xử lý record INFO |
| Database endpoint = db-a | Connection pool hiện có 8 kết nối tới db-a |
| Feature X enabled | Feature X đã được một request sử dụng |
| Request timeout = 2 giây | Request hiện tại đã dùng 1,3 giây |

Thay đổi cấu hình không nhất thiết thay đổi ngay mọi trạng thái đang tồn tại. Ví dụ, đổi database endpoint không tự chuyển các connection cũ; đổi worker limit không nhất thiết hủy worker đang xử lý; đổi timeout mặc định không tự sửa deadline của request đã bắt đầu.

## 2. Startup configuration và dynamic configuration

Hai loại cấu hình được phân biệt theo thời điểm và khả năng áp dụng:

| Thuộc tính | Startup configuration | Dynamic configuration |
| --- | --- | --- |
| Thời điểm đọc | Trước hoặc trong quá trình khởi tạo | Khi runtime đang hoạt động |
| Mục đích | Chọn topology và tạo tài nguyên nền | Điều chỉnh hành vi đang chạy |
| Cách áp dụng | Thường áp dụng trước khi service ready | Có quy trình publish/reload |
| Tính ổn định | Thường giữ nguyên trong một process lifetime | Có thể thay đổi theo phiên bản |
| Khi sai | Có thể làm startup fail | Có thể bị từ chối và giữ bản hiện tại |
| Ví dụ | Port listen, memory mode, worker topology | Log level, feature flag, rate limit |

Đây là phân loại theo vòng đời sử dụng, không phải theo nguồn lưu trữ. Một giá trị đọc từ file vẫn có thể được reload động; một biến môi trường thường chỉ được process đọc lúc khởi động.

### 2.1. Startup-only không có nghĩa giá trị không thể thay đổi ở mọi nơi

Một operator có thể sửa file cấu hình trên disk, nhưng process đang chạy thường không tự thay đổi snapshot đã đọc. Thay đổi chỉ có hiệu lực khi process restart hoặc khi thành phần hỗ trợ reload chủ động đọc lại file.

Ngược lại, dynamic config không nhất thiết phải đến từ remote config server. Một file watcher hoặc API quản trị nội bộ cũng có thể cung cấp thay đổi runtime.

## 3. Vì sao cần snapshot cấu hình lúc khởi động?

Khi process khởi động, nó thường thực hiện nhiều bước:

1. Đọc default và nguồn cấu hình được chọn.
2. Parse dữ liệu.
3. Validate kiểu, miền giá trị và quan hệ giữa các field.
4. Chuẩn hóa đường dẫn, endpoint và đơn vị.
5. Tạo object cấu hình bất biến hoặc snapshot.
6. Khởi tạo logger, pool, listener, worker và dependency theo snapshot.
7. Kiểm tra health/readiness.
8. Bắt đầu nhận request.

Snapshot giúp các thành phần khởi tạo từ cùng một bộ giá trị. Nếu cấu hình thay đổi giữa lúc tạo database pool và listener, một process có thể rơi vào trạng thái nửa cũ nửa mới.

### 3.1. Validate trước khi mở tài nguyên

Ví dụ cấu hình:

~~~
listen_port = 8080
worker_count = 16
request_timeout_ms = 2500
database_pool_size = 40
~~~

Trước khi bind port hoặc tạo worker, runtime cần kiểm tra:

- Port nằm trong miền hợp lệ và chưa bị sử dụng.
- Worker count lớn hơn 0 và không vượt capacity.
- Timeout dương và không quá lớn.
- Pool size không vượt database quota.
- Tổng số worker và pool không vượt resource budget.

Nếu cấu hình không hợp lệ, startup nên thất bại sớm với thông báo chỉ rõ field và nguyên nhân. Không nên khởi tạo một phần tài nguyên rồi để process chạy trong trạng thái khó đoán.

### 3.2. Cấu hình có quan hệ với nhau

Mỗi field có thể hợp lệ riêng nhưng kết hợp lại không hợp lệ:

- Queue capacity lớn hơn nhiều so với memory budget.
- Worker count cao hơn CPU quota.
- Connection pool tổng của mọi worker vượt quota database.
- Timeout downstream dài hơn deadline tổng của request.
- TLS bắt buộc nhưng certificate path trống.

Validation cần kiểm tra cả invariant giữa các field, không chỉ kiểu dữ liệu từng field.

## 4. Nguồn cấu hình

Cấu hình có thể đến từ nhiều nguồn:

- Giá trị mặc định được đóng gói trong chương trình.
- File cấu hình trên filesystem.
- Biến môi trường.
- Command-line arguments.
- Secret manager.
- Config service hoặc control plane.
- Metadata của container/VM.
- Tham số do operator hoặc người dùng cung cấp.

Một ứng dụng có thể kết hợp nhiều nguồn. Khi đó cần định nghĩa rõ nguồn nào ghi đè nguồn nào.

### 4.1. Precedence giữa các nguồn

Một quy tắc thường gặp là:

1. Built-in defaults.
2. File cấu hình chung.
3. File hoặc profile riêng của môi trường.
4. Environment variables.
5. Command-line arguments.
6. Tham số override được truyền trực tiếp khi khởi chạy.

Đây chỉ là ví dụ; không có thứ tự phổ quát cho mọi ứng dụng. Tài liệu cần công bố precedence, cách merge object/list và cách biểu diễn giá trị bị xóa hoặc không được đặt.

### 4.2. Merge không phải lúc nào cũng là ghi đè đơn giản

Với scalar, nguồn ưu tiên cao có thể thay toàn bộ giá trị. Với map/object, hệ thống có thể merge từng field. Với list, hệ thống có thể thay cả list, nối thêm phần tử hoặc merge theo key.

Nếu semantics không rõ, operator có thể nghĩ rằng chỉ thêm một endpoint nhưng thực tế đã thay toàn bộ danh sách. Hãy định nghĩa merge policy cho từng kiểu dữ liệu.

### 4.3. Phân biệt thiếu, rỗng và null

Các trạng thái sau có thể mang ý nghĩa khác nhau:

- Field không xuất hiện: dùng default hoặc kế thừa.
- Field xuất hiện với giá trị rỗng: yêu cầu không có giá trị.
- Field là null: xóa giá trị hoặc biểu thị không xác định theo schema.
- Field có giá trị: sử dụng giá trị được cung cấp.

Không nên gộp các trường hợp này nếu cấu hình cần hỗ trợ kế thừa hoặc xóa override.

## 5. Environment variables và command-line arguments

Environment variables và CLI thường hữu ích cho startup configuration vì chúng dễ truyền từ shell, service manager, container orchestrator hoặc script deploy.

### 5.1. Environment variables

Ưu điểm:

- Dễ inject vào process lúc khởi chạy.
- Không cần sửa file cấu hình trong image.
- Có thể thay đổi theo deployment hoặc môi trường.

Giới hạn:

- Thường là chuỗi, cần parse và validate.
- Process con có thể kế thừa environment ngoài dự kiến.
- Giá trị có thể bị lộ qua dump/process inspection/log nếu xử lý bất cẩn.
- Thay đổi environment của shell hoặc orchestrator không tự cập nhật environment đã kế thừa của process đang chạy.

Environment variables thường là input tại startup. Muốn dynamic reload cần một kênh cập nhật khác hoặc restart process.

### 5.2. Command-line arguments

CLI phù hợp cho tham số khởi động, chế độ chạy, đường dẫn config hoặc override có chủ đích. Cần tránh ghi secret trực tiếp trên command line vì một số hệ thống cho phép process khác hoặc công cụ quản trị quan sát argument list.

### 5.3. Parse và chuẩn hóa

Chuỗi cấu hình cần được parse thành kiểu rõ ràng:

- Integer có kiểm tra overflow.
- Duration có đơn vị rõ ràng.
- Boolean có tập giá trị được chấp nhận.
- URL/endpoint có scheme và host hợp lệ.
- Path được chuẩn hóa theo hệ điều hành.
- Danh sách có quy tắc phân tách/escape rõ.

Không nên để mỗi module tự parse cùng một biến theo cách khác nhau.

## 6. File cấu hình và profile môi trường

File cấu hình thường phù hợp với cấu trúc lồng nhau, danh sách và các nhóm field liên quan. Có thể có:

- File chung.
- File riêng cho development/test/staging/production.
- File override của instance.
- File chứa reference tới secret.

### 6.1. Profile không nên làm thay đổi semantics

Profile môi trường nên thay giá trị phù hợp với môi trường, không thay đổi ý nghĩa của field. Ví dụ, timeout vẫn là duration tính bằng millisecond ở mọi profile; chỉ giá trị thay đổi.

### 6.2. Không ghi cấu hình runtime ngược vào file nguồn một cách tùy tiện

Một số hệ thống có cả file desired config và runtime status. Nếu process ghi trạng thái hiện tại vào cùng file cấu hình nguồn, có thể làm mất thay đổi của operator hoặc tạo race giữa nhiều writer.

Desired state và observed state nên được lưu/tách biệt theo hợp đồng rõ ràng.

## 7. Cấu hình động (dynamic configuration)

Dynamic configuration cho phép điều chỉnh một số hành vi mà không restart toàn process.

Ví dụ thường phù hợp:

- Log level.
- Feature flag.
- Rate limit.
- Sampling rate.
- Timeout mặc định cho request mới.
- Kích thước queue hoặc concurrency limit nếu runtime hỗ trợ thay đổi an toàn.
- Danh sách endpoint hoặc routing policy.

Không phải mọi field đều có thể thay đổi an toàn khi chạy. Thay port listen, allocator mode, memory layout, số worker gắn cố định hoặc cấu trúc pool có thể cần restart hoặc quy trình chuyển đổi riêng.

### 7.1. Phân loại khả năng thay đổi

| Loại cấu hình | Cách áp dụng thường gặp | Ví dụ |
| --- | --- | --- |
| Immutable per process | Chỉ đọc lúc startup | Runtime mode, listener binding |
| Reloadable snapshot | Tạo snapshot mới rồi publish | Feature flags, log level |
| Live-adjustable resource | Điều chỉnh tài nguyên đang chạy theo API | Worker limit, rate limiter |
| Requires migration/restart | Cần drain/recreate hoặc restart | Storage backend, allocator strategy |
| Secret rotation | Cập nhật credential và tái tạo kết nối | Database password, TLS certificate |

Đây là phân loại theo cách áp dụng. Một hệ thống cụ thể phải công bố field nào thuộc nhóm nào.

## 8. Snapshot và publish cấu hình mới

Một cách triển khai dynamic config an toàn là không sửa trực tiếp từng field đang được nhiều thread đọc. Thay vào đó:

1. Nhận bản cấu hình mới.
2. Parse và validate đầy đủ.
3. Tạo một snapshot mới bất biến.
4. Kiểm tra quan hệ với trạng thái runtime hiện tại.
5. Công bố snapshot mới qua cơ chế đồng bộ phù hợp.
6. Các request mới đọc snapshot mới.
7. Request đang chạy có thể tiếp tục với snapshot cũ nếu hợp đồng yêu cầu tính nhất quán theo request.
8. Thu hồi snapshot cũ khi không còn reader sử dụng.

### 8.1. Tránh trạng thái nửa cũ nửa mới

Giả sử cấu hình gồm:

~~~
min_workers = 4
max_workers = 16
queue_capacity = 1000
~~~

Nếu cập nhật từng field riêng, một thread có thể nhìn thấy max_workers mới nhưng queue_capacity cũ. Nếu hai field có quan hệ invariant, trạng thái tạm thời đó có thể không hợp lệ.

Publish toàn bộ snapshot theo một bước logic giúp reader nhìn thấy một phiên bản nhất quán.

### 8.2. Atomic pointer swap và cơ chế tương đương

Một implementation có thể xây snapshot mới ngoài luồng đọc, sau đó thay reference hiện hành bằng atomic pointer swap hoặc cơ chế đồng bộ tương đương. Reader lấy snapshot một lần cho phạm vi cần nhất quán.

Chi tiết quản lý lifetime phụ thuộc runtime: reference counting, read-copy-update, epoch reclamation, lock hoặc immutable object graph. Không được giải phóng snapshot cũ khi reader vẫn còn sử dụng.

### 8.3. Request-level consistency

Một request có thể đọc nhiều field cấu hình. Nếu mỗi lần đọc lấy snapshot hiện hành, request có thể dùng version A cho timeout và version B cho retry policy. Khi các field liên quan cần nhất quán, request nên giữ một reference tới cùng snapshot trong suốt vòng đời hoặc phạm vi xử lý đã xác định.

## 9. Reload bằng signal, file watcher hoặc API

Có nhiều cách thông báo rằng cấu hình đã thay đổi:

- Signal hoặc control message yêu cầu reload.
- File watcher theo dõi thay đổi filesystem.
- Admin API nhận config mới.
- Config service gửi version/update event.
- Orchestrator thay mounted file hoặc metadata.

Notification chỉ báo rằng cần kiểm tra thay đổi. Nó không bảo đảm nội dung đã hoàn chỉnh hoặc hợp lệ.

### 9.1. File watcher cần xử lý ghi file không nguyên tử

Một writer có thể truncate file rồi ghi từng phần. Nếu watcher đọc đúng giữa lúc ghi, process có thể nhận file rỗng hoặc không hoàn chỉnh.

Một mẫu an toàn:

1. Writer tạo file tạm cùng filesystem.
2. Ghi toàn bộ nội dung.
3. Flush/sync theo yêu cầu durability.
4. Rename/replace atomically theo semantics filesystem.
5. Watcher nhận event và đọc file mới.
6. Runtime parse, validate và publish snapshot.

File watcher có thể gộp hoặc bỏ event; nên so sánh version/hash hoặc đọc lại trạng thái cuối thay vì giả định mỗi event tương ứng một bản cập nhật.

### 9.2. Reload không nên chạy trong signal handler

Signal handler thường có giới hạn thao tác an toàn. Handler chỉ nên ghi nhận yêu cầu hoặc phát wake-up; luồng bình thường mới đọc file, parse, cấp phát, validate và publish cấu hình.

## 10. Cấu hình động và tài nguyên đang tồn tại

Thay đổi cấu hình có thể cần điều chỉnh tài nguyên hiện hữu:

- Giảm worker count: không nên hủy worker đang xử lý nếu không có giao thức drain.
- Tăng connection pool: cần xét database quota và memory.
- Đổi endpoint: cần quyết định giữ connection cũ tới khi hoàn tất hay đóng ngay.
- Đổi TLS certificate: cần tạo context mới và xác định connection hiện hữu dùng context nào.
- Giảm queue capacity: queue hiện tại có thể đã lớn hơn giới hạn mới.
- Đổi rate limit: cần xác định token/bucket state được giữ hay reset.

### 10.1. Desired state và transition

Thay vì chỉ gán giá trị mới, một số thay đổi cần state transition:

1. Validate target state.
2. Chuẩn bị resource mới.
3. Kiểm tra resource mới sẵn sàng.
4. Chuyển traffic hoặc ownership.
5. Drain resource cũ.
6. Release resource cũ.
7. Công bố trạng thái hoàn tất.

Nếu bước chuẩn bị thất bại, hệ thống có thể giữ nguyên cấu hình cũ.

### 10.2. Giảm giới hạn cần xử lý trạng thái đang vượt ngưỡng

Nếu worker hiện có 20 nhưng cấu hình mới giảm max xuống 12, runtime cần quy tắc: dừng nhận worker mới và giảm dần khi worker idle, hoặc drain có deadline. Không nên kill ngẫu nhiên 8 worker đang chạy nếu điều đó làm mất công việc.

## 11. Cấu hình động trong hệ thống nhiều instance

Trong deployment có nhiều process/replica, một thay đổi config có thể được áp dụng không đồng thời:

- Instance A đã nhận version 12.
- Instance B vẫn chạy version 11.
- Instance C chưa nhận update do mất kết nối.

Đây là trạng thái mixed-version. Nó có thể chấp nhận được nếu thay đổi tương thích; nếu không, cần rollout có kiểm soát.

### 11.1. Version và acknowledgement

Mỗi bản cấu hình nên có version hoặc revision ổn định. Instance có thể báo:

- Version hiện đang áp dụng.
- Version mới nhất đã nhận.
- Kết quả validation.
- Thời điểm publish thành công.
- Lý do từ chối hoặc giữ bản cũ.

Control plane có thể dùng acknowledgement để biết rollout đã hoàn tất hay còn instance chưa cập nhật.

### 11.2. Eventual consistency và strong coordination

Một số config có thể hội tụ dần, ví dụ log level hoặc sampling rate. Một số config cần đồng bộ chặt, ví dụ khóa giao dịch, policy quyền hoặc schema migration.

Không nên yêu cầu mọi thay đổi đều cập nhật tức thời nếu không cần; nhưng phải xác định khoảng thời gian mixed-version được phép và tác động của nó.

### 11.3. Thay đổi phá vỡ tương thích

Nếu config mới yêu cầu schema hoặc behavior mà instance cũ không hiểu, rollout cần:

- Kiểm tra capability/version trước khi publish.
- Deploy code hỗ trợ config mới trước.
- Dùng field mới theo cách backward-compatible.
- Rollout theo giai đoạn.
- Chỉ xóa field cũ sau khi mọi instance đã nâng cấp.

## 12. Validation và schema của cấu hình

Một schema cấu hình nên xác định:

- Field bắt buộc và optional.
- Kiểu dữ liệu.
- Default.
- Miền giá trị.
- Đơn vị.
- Enum được chấp nhận.
- Quan hệ giữa field.
- Version/schema compatibility.
- Chính sách field lạ/không được hỗ trợ.

### 12.1. Fail fast khi cấu hình không hợp lệ

Với startup config, lỗi validation thường nên làm startup thất bại trước khi nhận traffic. Với dynamic config, bản mới không hợp lệ nên bị từ chối và bản hiện tại tiếp tục được dùng.

Không nên âm thầm thay giá trị sai bằng default nếu điều đó che giấu lỗi triển khai. Nếu có fallback, phải ghi rõ và quan sát được.

### 12.2. Unknown field

Khi schema có field không nhận diện:

- Strict mode có thể từ chối để phát hiện typo.
- Permissive mode có thể bỏ qua field để hỗ trợ rollout tương thích.

Chính sách cần phụ thuộc loại config. Với security policy hoặc giới hạn tài nguyên, bỏ qua field không hiểu có thể tạo hành vi nguy hiểm.

### 12.3. Đơn vị và chuẩn hóa

Một field timeout cần xác định millisecond, second hay duration string. Memory limit cần xác định byte hay đơn vị khác. Không để cùng một field có cách hiểu khác giữa các module.

Nên parse về kiểu nội bộ chuẩn và chỉ format lại ở ranh giới hiển thị.

## 13. Secret và thông tin nhạy cảm trong cấu hình

Không phải mọi cấu hình đều có mức nhạy cảm như nhau. Secret có thể gồm:

- Password.
- API token.
- Private key.
- Certificate material.
- Database credential.
- Signing key hoặc encryption key.

### 13.1. Không đưa secret vào log

Khi log config, nên dùng allowlist field an toàn hoặc redaction. Tránh dump toàn bộ config object vì có thể ghi credential vào log, trace, crash dump hoặc telemetry.

### 13.2. Secret reference

Thay vì lưu secret trực tiếp trong file, config có thể chứa reference tới secret manager hoặc mounted secret file. Runtime cần kiểm tra quyền đọc và xử lý lỗi khi secret không sẵn sàng.

### 13.3. Rotation

Secret rotation là một thay đổi dynamic có vòng đời:

1. Nhận credential/certificate mới.
2. Validate và chuẩn bị context/connection mới.
3. Chuyển request mới sang credential mới.
4. Cho connection cũ drain hoặc đóng theo policy.
5. Thu hồi credential cũ sau khi không còn sử dụng.

Không nên thu hồi secret cũ trước khi mọi instance và connection đã chuyển, trừ khi có quy trình khẩn cấp rõ ràng.

## 14. Rollback cấu hình

Một bản config mới có thể hợp lệ về schema nhưng gây lỗi vận hành: endpoint sai, rate limit quá thấp, worker count quá lớn hoặc feature flag làm tăng lỗi.

Rollback cần:

- Lưu version trước đó.
- Biết instance nào đang áp dụng version nào.
- Có thể publish lại bản đã biết là tốt.
- Xác định resource transition có thể đảo ngược hay không.
- Theo dõi metric sau rollback.
- Tránh rollback lặp qua lại do hai phiên bản dao động.

### 14.1. Validation không bảo đảm vận hành thành công

Schema validation chỉ kiểm tra cấu trúc và một số invariant. Một endpoint đúng định dạng vẫn có thể không truy cập được; certificate đúng format vẫn có thể hết hạn; worker limit hợp lệ vẫn có thể vượt capacity thực tế.

Có thể cần readiness probe, connectivity check hoặc canary rollout trước khi áp dụng toàn bộ.

### 14.2. Rollback không phải lúc nào cũng đảo ngược được

Thay đổi log level dễ đảo ngược. Thay đổi schema database, format file hoặc secret rotation có thể cần migration/compensation. Dynamic config không nên thay đổi trạng thái dữ liệu bền vững mà không có kế hoạch tương thích.

## 15. Cấu hình và bảo mật

Cấu hình có thể làm thay đổi ranh giới bảo mật:

- Bật/tắt xác thực.
- Thay đổi quyền truy cập.
- Mở network listener.
- Cho phép filesystem path mới.
- Thay certificate hoặc trust store.
- Bật debug endpoint.
- Thay rate limit hoặc policy theo tenant.

Các thay đổi này cần kiểm soát quyền ai được sửa, ai phê duyệt, cách audit và cách rollback.

### 15.1. Least privilege

Process chỉ nên có quyền đọc những file config/secret cần thiết. Config service nên xác thực caller và giới hạn ai có thể publish field nhạy cảm.

### 15.2. Audit trail

Ghi nhận:

- Ai hoặc hệ thống nào tạo thay đổi.
- Version cũ và mới.
- Thời điểm và lý do.
- Phạm vi instance/tenant bị ảnh hưởng.
- Kết quả validation và rollout.

Không ghi secret thô vào audit log.

## 16. Cấu hình có thể thay đổi và concurrency

Dynamic config được nhiều thread đọc trong khi một thread khác publish bản mới. Cần bảo đảm reader không thấy object đang được sửa dở hoặc object đã bị giải phóng.

Các chiến lược có thể gồm:

- Immutable snapshot và atomic publication.
- Read-write lock.
- Versioned state.
- Copy-on-write.
- Message passing qua owner thread.

### 16.1. Tránh sửa field riêng lẻ không đồng bộ

Nếu config gồm nhiều field có quan hệ, không cập nhật từng field bằng các write độc lập rồi kỳ vọng reader thấy một trạng thái nhất quán. Hãy publish một snapshot/version.

### 16.2. Reader giữ lifetime của snapshot

Khi reader lấy snapshot, cần bảo đảm snapshot sống đủ lâu cho toàn bộ lần sử dụng. Cơ chế có thể là reference count, lock, epoch hoặc ownership theo task.

Không giải phóng bản cũ ngay sau khi thay pointer nếu thread khác vẫn đang đọc nó.

## 17. Thay đổi cấu hình và hành vi request đang chạy

Khi config mới được publish, cần xác định phạm vi hiệu lực:

- Request mới dùng config mới.
- Request đang chạy tiếp tục dùng snapshot cũ.
- Một số policy áp dụng ngay cho cả request hiện tại.
- Một số thay đổi chỉ có hiệu lực sau khi connection/worker được tạo lại.

Ví dụ, đổi request timeout mặc định thường chỉ áp dụng cho request bắt đầu sau thời điểm publish. Request đang chạy đã có deadline riêng; thay config không nên âm thầm gia hạn hoặc rút ngắn deadline đó nếu hợp đồng không nói rõ.

### 17.1. Feature flag

Feature flag có thể được đọc mỗi lần request hoặc được snapshot ở đầu request. Nếu một workflow nhiều bước đọc flag nhiều lần và flag đổi giữa chừng, workflow có thể đi qua hai nhánh logic khác nhau.

Với workflow cần nhất quán, lấy flag set theo version ở đầu workflow và dùng tới khi hoàn tất.

### 17.2. Rate limit và token bucket

Đổi rate limit có thể giữ nguyên token hiện có, reset bucket hoặc điều chỉnh token theo tỷ lệ. Mỗi lựa chọn có tác động khác nhau tới burst. Phải xác định semantics thay vì chỉ thay một con số.

## 18. Ví dụ: cập nhật log level và worker limit khi service đang chạy

Một service đang chạy với:

~~~
log_level = INFO
worker_min = 4
worker_max = 12
queue_capacity = 500
~~~

Operator muốn đổi log level thành DEBUG và giảm worker_max xuống 8.

Quy trình:

1. Nhận config revision mới.
2. Parse và kiểm tra worker_min <= worker_max.
3. Kiểm tra queue và resource budget.
4. Tạo snapshot mới.
5. Publish snapshot version 42.
6. Logger áp dụng DEBUG cho record mới.
7. Worker manager ngừng tạo worker mới và drain dần worker vượt mức 8 khi chúng idle.
8. Request đang chạy giữ snapshot cũ nếu cần nhất quán; request mới đọc version 42.
9. Theo dõi queue depth, latency, CPU và log volume.
10. Nếu DEBUG làm tăng tải hoặc worker reduction làm latency vượt ngưỡng, rollback revision.

```mermaid
sequenceDiagram
    participant O as Operator / Config service
    participant V as Validator
    participant R as Runtime config manager
    participant L as Logger
    participant W as Worker manager
    O->>V: Submit revision 42
    V->>V: Parse, validate and check invariants
    V-->>O: Accept or reject
    V->>R: Publish immutable snapshot
    R->>L: Apply log level for new records
    R->>W: Reconcile worker target
    W->>W: Drain excess workers safely
    R-->>O: Report applied version
    O->>O: Observe metrics / rollback if needed
```

## 19. Đo lường và chẩn đoán

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Active config version | Phiên bản đang được process sử dụng |
| Desired config version | Phiên bản control plane muốn áp dụng |
| Config reload attempts | Số lần thử đọc/reload |
| Validation failures | Số bản cấu hình bị từ chối |
| Apply duration | Thời gian từ nhận tới publish |
| Apply failures | Số lần publish hoặc resource transition thất bại |
| Instance version skew | Chênh lệch version giữa các instance |
| Rollback count | Số lần quay về revision trước |
| Startup config errors | Lỗi parse/validate lúc khởi động |
| Secret rotation status | Trạng thái chuyển credential/certificate |
| Resource transition duration | Thời gian drain/recreate pool hoặc worker |
| Config source and precedence | Nguồn thắng trong quá trình hợp nhất |

### 19.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Sửa file nhưng process không đổi hành vi | Process chỉ đọc config lúc startup | Kiểm tra reload support và active version |
| Process startup fail | Parse, validation hoặc dependency initialization lỗi | Xem field, schema và startup stage |
| Một instance dùng giá trị khác instance khác | Config rollout chưa hội tụ hoặc precedence khác | So sánh version, source và effective config |
| Reload thành công nhưng hành vi sai | Validation chưa kiểm tra invariant vận hành | Kiểm tra resource transition và runtime state |
| Reader thấy cấu hình trộn field | Cập nhật từng field không atomic | Kiểm tra snapshot/version publication |
| Reload file đôi khi đọc file rỗng | Writer truncate/ghi tại chỗ, watcher đọc giữa chừng | Dùng temp file + atomic replace |
| Rollback không khôi phục hành vi | Thay đổi đã tạo side effect hoặc state không đảo ngược | Kiểm tra migration, connection và persistent state |
| Secret mới không được dùng | Connection/context cũ vẫn giữ credential cũ | Kiểm tra rotation và connection lifecycle |
| Log chứa credential | Dump toàn bộ config không redaction | Kiểm tra logging allowlist và secret references |
| Config update làm latency tăng | Worker/pool/rate limit transition hoặc resource pressure | Đo queue, CPU, pool wait và apply timing |

### 19.2. Quy trình điều tra

1. Xác định field là startup-only, reloadable hay cần restart/migration.
2. Xem effective config và source precedence tại instance bị ảnh hưởng.
3. So sánh desired version với active version.
4. Kiểm tra parse, schema validation và cross-field invariant.
5. Xác định snapshot được publish nguyên tử hay field bị cập nhật riêng lẻ.
6. Kiểm tra request đang chạy giữ config version nào.
7. Kiểm tra tài nguyên cần drain/recreate và operation còn in-flight.
8. Đối chiếu audit trail, rollout acknowledgement và metrics.
9. Nếu cần rollback, xác minh revision trước còn tương thích với state hiện tại.

## 20. Các nguyên tắc thiết kế an toàn

- **Phân loại vòng đời từng field:** startup-only, reloadable, live-adjustable hay requires restart.
- **Công bố precedence:** định nghĩa nguồn nào ghi đè và cách merge list/object.
- **Validate trước khi áp dụng:** kiểm tra kiểu, miền giá trị, đơn vị và invariant liên trường.
- **Dùng startup snapshot:** các thành phần khởi tạo từ cùng một bộ giá trị nhất quán.
- **Publish dynamic config theo version:** tránh sửa cấu trúc đang được reader sử dụng.
- **Giữ lifetime snapshot:** không thu hồi bản cũ khi reader còn tham chiếu.
- **Xác định hiệu lực theo request:** request mới và request đang chạy có thể dùng version khác nhau.
- **Xử lý resource transition:** drain, recreate hoặc chuyển traffic theo quy trình.
- **Bảo vệ secret:** dùng secret reference, least privilege, redaction và rotation có overlap.
- **Có rollback:** lưu revision tốt trước đó và hiểu thay đổi nào không thể đảo ngược.
- **Quan sát rollout:** theo dõi version skew, validation và apply result ở từng instance.
- **Không coi notification là nội dung hợp lệ:** file watcher/signal chỉ báo cần kiểm tra; vẫn phải parse và validate.
- **Audit thay đổi:** ghi người tạo, version, lý do và phạm vi ảnh hưởng.

## 21. Những nhầm lẫn thường gặp

**“Sửa environment variable sẽ cập nhật process đang chạy.”** Thường không đúng. Process thường nhận environment tại thời điểm được tạo; thay đổi ở shell hoặc orchestrator không tự sửa environment đã kế thừa.

**“Cấu hình trong file luôn là dynamic.”** Không đúng. Process có thể chỉ đọc file một lần lúc startup.

**“Dynamic config nghĩa là mọi field đều thay đổi được.”** Không đúng. Port binding, allocator mode hoặc cấu trúc tài nguyên có thể cần restart hoặc migration.

**“File watcher báo event là file đã hoàn chỉnh.”** Không đúng. Writer có thể đang ghi dở; cần atomic replace, đọc lại và validate.

**“Config hợp lệ về schema chắc chắn chạy được.”** Không đúng. Endpoint đúng format vẫn có thể unreachable; resource limit hợp lệ vẫn có thể vượt capacity thực tế.

**“Cập nhật từng field là đủ.”** Không nếu nhiều field có invariant chung. Reader có thể thấy trạng thái nửa cũ nửa mới.

**“Publish version mới nghĩa là mọi request đang chạy dùng ngay version đó.”** Không nhất thiết. Request có thể giữ snapshot cũ để bảo đảm consistency.

**“Rollback chỉ cần gửi lại file cũ.”** Không nếu thay đổi đã tạo side effect, migration hoặc resource transition không thể đảo ngược.

**“Có thể log toàn bộ effective config để debug.”** Không an toàn nếu chứa password, token, private key hoặc dữ liệu nhạy cảm.

## 22. Tự kiểm tra

**Câu 1.** Startup configuration khác dynamic configuration ở điểm nào?

**Trả lời:** Startup config được đọc/validate trước khi khởi tạo và thường giữ ổn định trong process lifetime; dynamic config có thể được publish khi runtime đang hoạt động theo quy trình reload riêng.

**Câu 2.** Vì sao cần startup snapshot?

**Trả lời:** Để các thành phần khởi tạo từ cùng một bộ giá trị nhất quán, tránh đọc cấu hình thay đổi giữa chừng.

**Câu 3.** Environment variable thay đổi ở shell có cập nhật process đang chạy không?

**Trả lời:** Không tự động. Process thường nhận bản sao environment lúc được tạo.

**Câu 4.** Vì sao dynamic config nên publish snapshot thay vì sửa từng field?

**Trả lời:** Reader cần thấy một version nhất quán; cập nhật từng field có thể tạo tổ hợp tạm thời không hợp lệ.

**Câu 5.** Khi reload file, vì sao writer nên ghi file tạm rồi atomic replace?

**Trả lời:** Để reader không quan sát file bị truncate hoặc ghi dở; runtime đọc được một phiên bản hoàn chỉnh rồi mới validate.

**Câu 6.** Config mới hợp lệ về schema có chắc áp dụng thành công không?

**Trả lời:** Không. Dependency có thể unreachable hoặc resource transition thất bại; cần kiểm tra vận hành và giữ bản cũ nếu apply fail.

**Câu 7.** Khi giảm worker limit, vì sao không nên kill ngay worker dư?

**Trả lời:** Worker có thể đang xử lý request/job. Cần ngừng nhận việc mới và drain theo policy để không làm mất công việc.

**Câu 8.** Vì sao secret rotation cần giai đoạn overlap?

**Trả lời:** Instance và connection có thể chưa chuyển đồng thời. Giữ credential cũ trong khoảng chuyển đổi tránh làm gián đoạn các thành phần chưa cập nhật.

**Câu 9.** Vì sao request đang chạy có thể tiếp tục dùng config cũ?

**Trả lời:** Giữ cùng snapshot trong một request giúp các field liên quan nhất quán, tránh nửa request dùng policy cũ và nửa sau dùng policy mới.

**Ghi nhớ:** Startup configuration được đọc, validate và chụp thành snapshot trước khi runtime nhận việc; dynamic configuration cần version, validation, publication nhất quán và quy trình chuyển tài nguyên. Precedence giữa file, environment, CLI và remote source phải rõ ràng. Không phải field nào cũng reload được; request đang chạy có thể giữ snapshot cũ trong khi request mới dùng bản mới. File watcher chỉ báo thay đổi, không bảo đảm file hoàn chỉnh; secret cần redaction và rotation có overlap. Theo dõi active version, apply result, instance skew và rollback để kiểm soát cấu hình trong runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
