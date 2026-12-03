# Phụ thuộc vào dữ liệu đi kèm, tệp cấu hình và dịch vụ bên ngoài

Một chương trình có thể được biên dịch và đóng gói thành công nhưng vẫn không chạy đúng khi triển khai. Nó có thể thiếu tệp dữ liệu cần thiết, đọc nhầm tệp cấu hình, không tìm thấy chứng chỉ, hoặc không kết nối được tới cơ sở dữ liệu và dịch vụ bên ngoài. Những tài nguyên này không nhất thiết là mã nguồn hay thư viện được linker liên kết, nhưng chúng vẫn là **phụ thuộc runtime**: chương trình cần chúng trong lúc khởi động hoặc thực thi.

Bài thuộc chương **Thư viện và phụ thuộc** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Bài tập trung vào ba nhóm phụ thuộc thường gặp: dữ liệu/tài nguyên đi kèm ứng dụng, cấu hình điều khiển hành vi và dịch vụ bên ngoài. Ta sẽ xem cách runtime tìm và nạp chúng, quản lý phiên bản và vòng đời, xử lý khi thiếu hoặc không khả dụng, đồng thời kiểm thử để bảo đảm gói triển khai thực sự đủ điều kiện vận hành.

Sau bài học, bạn có thể:

- Phân biệt dependency lúc build, lúc link và lúc runtime.
- Nhận diện dữ liệu, resource, cấu hình và dịch vụ là các phụ thuộc vận hành.
- Giải thích cách chương trình tìm tệp theo working directory, application directory, resource bundle hoặc mount.
- Thiết kế cấu hình có schema, giá trị mặc định, precedence và validation rõ ràng.
- Quản lý secret, certificate, locale, timezone và dữ liệu tham chiếu.
- Mô tả dependency graph và thứ tự khởi tạo/shutdown.
- Xử lý timeout, retry, circuit breaker, cache và graceful degradation.
- Phân biệt process đã khởi động với dependency đã sẵn sàng phục vụ.
- Kiểm thử gói triển khai trong môi trường sạch và quan sát phụ thuộc khi chạy.

## 1. Phụ thuộc runtime là gì?

Một **phụ thuộc runtime** là tài nguyên hoặc dịch vụ mà chương trình cần truy cập trong khi khởi động hoặc thực thi để cung cấp hành vi đã thiết kế. Nó có thể nằm trong gói cài đặt, trên máy chạy chương trình, trong volume được mount hoặc ở một hệ thống khác qua mạng.

Ví dụ:

- Tệp mẫu, schema, từ điển, model, ảnh, font hoặc dữ liệu tra cứu.
- Tệp cấu hình, biến môi trường, certificate và secret.
- Cơ sở dữ liệu, message broker, object storage, DNS hoặc identity provider.
- Dịch vụ cấp phép, dịch vụ định tuyến, API của đối tác.
- Thư mục tạm, thư mục ghi log, socket hoặc thiết bị mà ứng dụng cần quyền truy cập.

Một dependency có thể là bắt buộc hoặc tùy chọn, cục bộ hoặc từ xa, tĩnh hoặc thay đổi trong quá trình chạy. Điều quan trọng là xác định rõ điều kiện cần thiết của từng dependency thay vì chỉ liệt kê tên.

### 1.1. Phân biệt dependency ở các giai đoạn

| Giai đoạn | Phụ thuộc điển hình | Câu hỏi |
|---|---|---|
| Build time | Compiler, SDK, build tool, package source, code generator | Có thể tạo artifact không? |
| Link/load time | Shared library, runtime library, symbol, loader | Binary có thể được nạp và liên kết không? |
| Runtime | Data file, config, secret, database, network service, writable directory | Chương trình có thể thực hiện công việc không? |

Các giai đoạn có liên quan nhưng không thay thế nhau. Một binary có thể load thành công dù database chưa sẵn sàng. Một ứng dụng có thể kết nối database nhưng vẫn thất bại vì thiếu file schema đi kèm.

### 1.2. Dependency là một hợp đồng vận hành

Mỗi dependency cần được mô tả bằng những thuộc tính như:

- Tên và mục đích.
- Bắt buộc hay tùy chọn.
- Cách tìm hoặc địa chỉ truy cập.
- Phiên bản/giao thức/schema tương thích.
- Quyền truy cập cần có.
- Thời điểm cần thiết: startup hay trong một operation cụ thể.
- Timeout và giới hạn tài nguyên.
- Cách xử lý khi dependency lỗi.
- Cách kiểm tra và quan sát trạng thái.

Không có các thông tin này, việc triển khai thường phụ thuộc vào giả định ngầm của máy phát triển.

## 2. Ba nhóm phụ thuộc trong bài

| Nhóm | Ví dụ | Cách chương trình sử dụng |
|---|---|---|
| **Dữ liệu và resource đi kèm** | Template, schema, static assets, model, migration, dictionary | Đọc, parse, tra cứu hoặc nạp vào bộ nhớ |
| **Tệp cấu hình và thông tin môi trường** | YAML/JSON/TOML, environment variables, certificate, secret | Chọn hành vi, endpoint, giới hạn và quyền |
| **Dịch vụ bên ngoài** | Database, cache, broker, HTTP API, identity provider | Gửi request, nhận dữ liệu, xác thực hoặc phối hợp công việc |

Một dependency có thể thuộc nhiều nhóm. Ví dụ, certificate là một tệp resource nhưng cũng là cấu hình bảo mật; schema có thể được đóng gói cùng ứng dụng hoặc tải từ registry từ xa.

~~~mermaid
flowchart TD
    A["Chương trình / Runtime"] --> B["Dữ liệu và resource"]
    A --> C["Cấu hình và secret"]
    A --> D["Dịch vụ bên ngoài"]
    B --> E["Đọc / parse / cache"]
    C --> F["Load / validate / resolve"]
    D --> G["Connect / authenticate / request"]
    E --> H["Operation của ứng dụng"]
    F --> H
    G --> H
~~~

## 3. Dữ liệu và resource đi kèm ứng dụng

Ứng dụng thường cần dữ liệu không phải mã thực thi. Những tệp này có thể là:

- Template email, báo cáo hoặc tài liệu.
- Schema validation, migration script và metadata.
- File ngôn ngữ, từ điển, locale data.
- Font, icon, ảnh, âm thanh và giao diện tĩnh.
- Model, bảng tra cứu, rule set hoặc dữ liệu tham chiếu.
- Certificate authority bundle hoặc trust store được phân phối cùng ứng dụng.

### 3.1. Resource có thể được dùng theo nhiều cách

- Đọc trực tiếp từ filesystem mỗi lần cần.
- Nạp một lần khi startup rồi giữ trong memory.
- Nạp lười ở lần đầu sử dụng.
- Đọc theo block/stream vì kích thước lớn.
- Giải nén hoặc chuyển đổi sang representation nội bộ.
- Nạp theo phiên bản để có thể thay đổi dữ liệu mà không thay mã.

Chiến lược phù hợp phụ thuộc kích thước, tần suất truy cập, khả năng thay đổi và yêu cầu nhất quán.

### 3.2. Code và data có vòng đời khác nhau

Mã chương trình thường được phát hành theo phiên bản build. Dữ liệu đi kèm có thể:

- Được cập nhật độc lập.
- Có phiên bản schema riêng.
- Được thay thế mà không rebuild binary.
- Được tải từ nguồn bên ngoài.
- Có vòng đời dài hơn hoặc ngắn hơn phiên bản ứng dụng.

Vì vậy, ứng dụng cần kiểm tra khả năng tương thích giữa code và data, thay vì giả định tệp dữ liệu luôn khớp chỉ vì nó tồn tại.

## 4. Cách tìm resource và đường dẫn

Một lỗi triển khai phổ biến là ứng dụng tìm resource theo working directory hiện tại. Working directory có thể khác khi chạy từ terminal, service manager, scheduler, container hoặc shortcut.

### 4.1. Các nguồn xác định vị trí

Chương trình có thể tìm resource dựa trên:

- Đường dẫn tuyệt đối được cấu hình.
- Thư mục cài đặt/application directory.
- Resource bundle hoặc package nội bộ.
- Thư mục được mount trong container.
- Một thư mục dữ liệu theo user hoặc theo hệ thống.
- Một URI hoặc endpoint resource từ xa.

Không nên dựa vào current working directory trừ khi đó là một phần rõ ràng của hợp đồng chạy ứng dụng.

### 4.2. Đường dẫn tương đối có thể gây bất ngờ

~~~text
open("config/settings.yaml")
~~~

Đường dẫn trên thường được phân giải tương đối với working directory của process theo quy tắc nền tảng/API. Nó không tự động có nghĩa là nằm cạnh executable hoặc cạnh source file.

Một cách thiết kế rõ hơn là xác định base directory trước, rồi resolve resource path từ base đó:

~~~text
application_dir = locate_application_directory()
config_path = join(application_dir, "config", "settings.yaml")
settings = load_config(config_path)
~~~

Tên hàm là mã giả; cách tìm application directory phụ thuộc OS, runtime và cách đóng gói.

### 4.3. Path traversal và symlink

Nếu đường dẫn đến từ input hoặc cấu hình bên ngoài, cần kiểm tra:

- Đường dẫn có thoát khỏi thư mục cho phép không?
- Có thành phần .. hoặc ký tự đặc biệt không?
- Symlink có trỏ ra ngoài vùng dự kiến không?
- Có race giữa lúc kiểm tra và lúc mở file không?
- Process có quyền đọc/ghi đúng phạm vi không?

Chỉ nối chuỗi đường dẫn rồi kiểm tra prefix có thể không đủ an toàn trong mọi filesystem. Nên dùng API mở file và kiểm soát quyền theo khả năng của hệ điều hành.

## 5. Đóng gói và phân phối resource

Một resource có thể được phân phối theo nhiều hình thức:

| Cách đóng gói | Ưu điểm | Đánh đổi |
|---|---|---|
| File riêng cạnh ứng dụng | Dễ thay thế và kiểm tra | Cần giữ đúng cấu trúc thư mục |
| Thư mục data riêng | Tách code khỏi dữ liệu có thể ghi | Cần cấu hình đường dẫn và quyền |
| Embedded resource trong binary | Đơn giản khi triển khai một artifact | Khó cập nhật độc lập, binary có thể lớn |
| Archive/package | Giảm số file và có thể hỗ trợ nén | Cần loader và quy tắc cập nhật |
| Volume/mount ngoài | Dữ liệu tách khỏi image ứng dụng | Phụ thuộc mount, quyền và lifecycle |
| Resource service từ xa | Cập nhật tập trung | Thêm network dependency, cache và failure mode |

### 5.1. Phân biệt immutable resource và writable data

Không nên ghi trạng thái runtime vào thư mục cài đặt nếu thư mục đó được xem là immutable hoặc process không có quyền ghi. Nên tách:

- Resource chỉ đọc được phân phối cùng ứng dụng.
- Cấu hình do quản trị viên hoặc deployment quản lý.
- Dữ liệu người dùng hoặc dữ liệu nghiệp vụ.
- Cache có thể tái tạo.
- Tệp tạm và log.

Việc tách này giúp nâng cấp ứng dụng mà không vô tình ghi đè dữ liệu người dùng hoặc làm mất trạng thái.

### 5.2. Kiểm tra tính toàn vẹn

Với resource quan trọng, có thể kiểm tra:

- Tệp có tồn tại và đọc được không?
- Kích thước có trong giới hạn không?
- Checksum/hash có khớp manifest không?
- Chữ ký hoặc nguồn phân phối có đáng tin không?
- Phiên bản/schema có tương thích không?

Checksum giúp phát hiện nội dung khác dự kiến; chữ ký số hoặc cơ chế xác thực nguồn giúp xác minh nguồn gốc. Chúng giải quyết các vấn đề khác nhau.

## 6. Tệp cấu hình điều khiển hành vi runtime

Cấu hình cho phép cùng một artifact chạy trong nhiều môi trường hoặc với nhiều chính sách khác nhau mà không cần thay mã nguồn.

Ví dụ cấu hình:

- Endpoint của database hoặc dịch vụ.
- Timeout, retry limit và concurrency limit.
- Đường dẫn resource và thư mục dữ liệu.
- Log level và telemetry exporter.
- Feature flag.
- Locale, timezone và định dạng hiển thị.
- TLS mode, certificate reference và authentication mode.
- Cache size, retention và quota.

### 6.1. Cấu hình khác dữ liệu nghiệp vụ

Cấu hình thường mô tả chương trình nên hoạt động như thế nào trong một môi trường. Dữ liệu nghiệp vụ là nội dung chương trình xử lý. Một file có thể chứa cả hai, nhưng trộn lẫn thường làm khó kiểm soát quyền, cập nhật và validation.

### 6.2. Default và explicit configuration

Giá trị mặc định giúp chương trình chạy trong trường hợp cấu hình tùy chọn không được cung cấp. Tuy nhiên, default không nên che giấu việc thiếu một cấu hình bắt buộc như endpoint database production hoặc secret xác thực.

Nên phân loại:

- Required: thiếu thì startup hoặc operation phải thất bại rõ ràng.
- Optional with default: có giá trị mặc định an toàn.
- Optional disabled: tính năng không hoạt động nếu không cấu hình.
- Derived: được tính từ cấu hình khác hoặc môi trường.

### 6.3. Ví dụ cấu hình có cấu trúc

~~~yaml
service:
  name: report-api
  environment: production

resources:
  template_directory: /opt/report-api/templates
  schema_version: 3

dependencies:
  database:
    endpoint: db.internal.example
    connect_timeout_ms: 2000
    operation_timeout_ms: 5000

  object_store:
    endpoint: https://objects.internal.example
    required: true

limits:
  max_in_flight: 120
  cache_entries: 2000
~~~

Đây là cấu hình minh họa. Endpoint, path, timeout và limit thực tế phải được xác định theo môi trường và hợp đồng của dependency.

## 7. Nguồn cấu hình và thứ tự ưu tiên

Cấu hình có thể đến từ nhiều nguồn:

- Giá trị mặc định trong ứng dụng.
- File cấu hình đi kèm package.
- File cấu hình môi trường.
- Environment variables.
- Command-line arguments.
- Secret/configuration manager.
- Control plane hoặc remote configuration service.

Nếu nhiều nguồn cùng đặt một giá trị, hệ thống cần quy định precedence rõ ràng.

### 7.1. Một ví dụ về precedence

~~~text
built-in defaults
    < packaged config
    < environment-specific config
    < environment variables
    < command-line override
~~~

Đây chỉ là một chính sách ví dụ. Thứ tự thật phải được tài liệu hóa và nhất quán giữa các môi trường.

### 7.2. Tránh cấu hình bị ghi đè âm thầm

Khi nhiều nguồn cung cấp cùng một key, ứng dụng nên có khả năng:

- Hiển thị nguồn đã thắng mà không lộ secret.
- Phát hiện key không được nhận diện.
- Báo lỗi nếu hai nguồn mâu thuẫn trong trường hợp không cho phép override.
- Ghi lại version/hash cấu hình đã nạp.
- Phân biệt giá trị mặc định với giá trị được đặt rõ.

### 7.3. Environment variable không phải secret manager

Environment variable hữu ích để truyền cấu hình lúc khởi chạy, nhưng có thể bị lộ qua process inspection, dump, log hoặc công cụ vận hành tùy nền tảng. Secret có yêu cầu bảo vệ cao nên được lấy qua cơ chế quản lý secret phù hợp, giới hạn quyền và vòng đời.

## 8. Parse, validate và áp dụng cấu hình

Đọc được file không có nghĩa cấu hình hợp lệ. Quá trình nạp cấu hình thường có các bước:

1. Tìm nguồn cấu hình.
2. Đọc byte và giải mã encoding.
3. Parse cú pháp.
4. Ánh xạ vào cấu trúc có schema.
5. Kiểm tra kiểu, trường bắt buộc và giá trị.
6. Kiểm tra quan hệ giữa các trường.
7. Resolve secret/reference.
8. Xây dựng cấu hình runtime bất biến hoặc snapshot.
9. Khởi tạo thành phần sử dụng cấu hình.

### 8.1. Validation cú pháp và validation ngữ nghĩa

Ví dụ:

- Cú pháp: file YAML parse được.
- Kiểu: timeout là số nguyên.
- Miền giá trị: timeout lớn hơn 0 và không vượt giới hạn.
- Quan hệ: min pool size không lớn hơn max pool size.
- Ngữ nghĩa môi trường: production không được dùng endpoint localhost ngoài trường hợp cho phép.
- Khả năng truy cập: certificate file tồn tại và process đọc được.

### 8.2. Fail fast khi cấu hình bắt buộc sai

Nếu ứng dụng khởi động với endpoint rỗng hoặc schema version không được hỗ trợ, nó có thể chạy một lúc rồi thất bại ở request đầu tiên. Với cấu hình thiết yếu, phát hiện sớm và báo lỗi cụ thể thường giúp vận hành dễ hơn.

Ngược lại, một dependency tùy chọn có thể được đánh dấu unavailable và chỉ ảnh hưởng tính năng phụ thuộc nó. Chính sách cần dựa trên mức độ bắt buộc.

### 8.3. Unknown keys và schema evolution

Ứng dụng có thể từ chối key không biết để phát hiện lỗi chính tả, hoặc bỏ qua key mở rộng để hỗ trợ nhiều phiên bản. Dù chọn cách nào, cần quy định rõ và tránh bỏ qua âm thầm các key quan trọng.

## 9. Secret, certificate và danh tính dịch vụ

Secret là dữ liệu cấu hình nhạy cảm như password, API key, token, private key hoặc credential. Chúng có vòng đời và yêu cầu bảo mật khác với cấu hình thông thường.

### 9.1. Nguyên tắc quản lý

- Không hard-code secret trong source hoặc image nếu có thể tránh.
- Không commit secret vào repository.
- Giới hạn quyền đọc theo service identity.
- Không ghi secret vào log hoặc error message.
- Có cơ chế rotation và thu hồi.
- Xác định thời điểm secret được nạp và cập nhật.
- Hạn chế thời gian secret tồn tại trong memory nếu phù hợp.

### 9.2. Certificate và trust

Khi kết nối TLS, chương trình có thể phụ thuộc vào:

- Certificate của chính service.
- Private key tương ứng.
- CA/trust bundle.
- Hostname/SAN phù hợp.
- Thời hạn hiệu lực và chain validation.
- Đồng hồ hệ thống đủ chính xác để kiểm tra validity period.

Một file certificate tồn tại không bảo đảm kết nối TLS thành công; chain, hostname, expiry và trust policy vẫn phải hợp lệ.

### 9.3. Rotation trong lúc chương trình đang chạy

Nếu secret/certificate được rotate, cần xác định:

- Process đọc phiên bản mới tự động hay phải reload?
- Kết nối đang mở có dùng credential cũ đến khi đóng không?
- Có thời gian overlap để cả credential cũ và mới cùng hợp lệ không?
- Reload thất bại thì giữ snapshot cũ hay dừng service?
- Ai xác nhận rotation đã được áp dụng?

Không nên giả định thay file trên disk sẽ tự cập nhật mọi connection hoặc object đã nạp vào memory.

## 10. Dịch vụ bên ngoài là runtime dependency

Một dịch vụ bên ngoài là thành phần mà ứng dụng gọi qua mạng hoặc IPC. Ví dụ:

- Database và search engine.
- Cache.
- Message broker hoặc event streaming platform.
- Object/file storage.
- Identity provider.
- API của đối tác.
- DNS, time service hoặc license server.

### 10.1. Dependency graph

Một ứng dụng có thể phụ thuộc trực tiếp và gián tiếp vào nhiều dịch vụ:

~~~mermaid
flowchart TD
    A["Report API"] --> B["Configuration service"]
    A --> C["Database"]
    A --> D["Object storage"]
    C --> E["DNS"]
    D --> E
    A --> F["Identity provider"]
    F --> G["Certificate / trust configuration"]
~~~

Dependency graph giúp xác định failure domain. Nếu DNS lỗi, nhiều dịch vụ có vẻ cùng hỏng dù bản thân database và object storage vẫn khỏe.

### 10.2. Dependency bắc cầu

Ứng dụng có thể không gọi DNS, identity provider hoặc storage trực tiếp trong code nghiệp vụ, nhưng thư viện client hoặc dịch vụ trung gian lại cần chúng. Đây là dependency bắc cầu ở runtime.

Khi điều tra, cần lần theo cả đường phụ thuộc gián tiếp. Danh sách package trong build manifest không thể hiện đầy đủ mọi dịch vụ runtime mà ứng dụng cần.

### 10.3. Hard dependency và soft dependency

- **Hard dependency:** thiếu hoặc không khả dụng thì một capability cốt lõi không thể hoạt động.
- **Soft dependency:** chỉ ảnh hưởng tính năng tùy chọn hoặc có thể thay thế bằng fallback.

Ví dụ, database giao dịch có thể là hard dependency của API ghi đơn hàng; dịch vụ gợi ý có thể là soft dependency nếu ứng dụng vẫn hiển thị nội dung chính khi gợi ý không sẵn sàng.

## 11. Startup, readiness và lifecycle dependency

Khởi động process không đồng nghĩa mọi dependency đã sẵn sàng. Một server có thể mở port trước khi database pool được tạo hoặc trước khi resource index được nạp.

### 11.1. Thứ tự khởi tạo

Một trình tự khái quát:

1. Đọc cấu hình và resolve secret.
2. Kiểm tra resource bắt buộc.
3. Khởi tạo logging/telemetry.
4. Kết nối dependency cốt lõi.
5. Tạo pool, cache hoặc worker.
6. Nạp dữ liệu/schema cần thiết.
7. Đánh dấu service ready.
8. Bắt đầu nhận traffic.

Thứ tự thực tế phụ thuộc dependency graph. Một số thành phần có thể khởi tạo song song nếu không phụ thuộc nhau.

### 11.2. Startup check và readiness check

- **Startup check:** xác nhận tiến trình đã hoàn thành các bước khởi tạo cần thiết.
- **Readiness check:** xác nhận instance hiện có thể nhận loại traffic được định nghĩa.
- **Liveness check:** xác nhận process còn sống và không bị kẹt theo điều kiện kiểm tra.

Một service có thể live nhưng chưa ready vì database chưa kết nối. Không nên dùng liveness check để restart liên tục một service chỉ vì dependency tạm thời mất mạng, nếu restart không giải quyết được vấn đề.

### 11.3. Dependency readiness không nhất thiết là một trạng thái vĩnh viễn

Một database có thể sẵn sàng lúc startup rồi mất kết nối sau đó. Readiness cần phản ánh khả năng phục vụ hiện tại theo chính sách, còn operation vẫn phải xử lý lỗi dependency trong suốt vòng đời.

### 11.4. Shutdown theo thứ tự ngược

Khi dừng ứng dụng:

1. Ngừng nhận request mới.
2. Chờ hoặc hủy operation đang chạy theo deadline.
3. Dừng consumer và worker.
4. Flush dữ liệu cần thiết.
5. Đóng connection pool và client.
6. Giải phóng resource/cache.
7. Kết thúc process.

Dependency thường được đóng theo thứ tự ngược với khởi tạo để consumer không còn sử dụng một thành phần đã bị đóng.

## 12. Timeout, retry và circuit breaker

Dependency từ xa có thể chậm, mất kết nối hoặc trả lỗi. Ứng dụng cần giới hạn thời gian và cách phản ứng.

### 12.1. Timeout

Nên phân biệt:

- DNS lookup timeout.
- Connect timeout.
- TLS handshake timeout.
- Request/operation timeout.
- Read/write timeout.
- Tổng deadline của request nghiệp vụ.

Nếu mỗi tầng tự đặt timeout độc lập mà không truyền deadline, tổng thời gian có thể vượt xa giới hạn người dùng mong đợi.

### 12.2. Retry có kiểm soát

Retry chỉ phù hợp khi lỗi có khả năng tạm thời và thao tác an toàn để thử lại. Cần:

- Giới hạn số attempt.
- Exponential backoff.
- Jitter để tránh nhiều client retry cùng lúc.
- Retry budget hoặc deadline tổng.
- Phân loại transient/permanent error.
- Idempotency key hoặc cơ chế chống side effect lặp.

Không retry validation error hoặc permission error như thể chúng sẽ tự biến mất.

### 12.3. Circuit breaker

Circuit breaker theo dõi lỗi của dependency và tạm ngừng gửi request khi dependency liên tục thất bại. Sau thời gian chờ, một số request thử nghiệm có thể được cho qua để xác định dependency đã phục hồi chưa.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Lỗi vượt ngưỡng
    Open --> HalfOpen: Hết thời gian chờ
    HalfOpen --> Closed: Request thử thành công
    HalfOpen --> Open: Request thử tiếp tục thất bại
~~~

Circuit breaker giúp tránh tiếp tục gây tải lên dependency đang lỗi và bảo vệ tài nguyên của caller. Nó không sửa dependency và cần ngưỡng, cửa sổ đo cùng chính sách half-open phù hợp.

## 13. Cache và dữ liệu stale

Cache có thể giảm phụ thuộc vào dịch vụ bên ngoài trong lúc hoạt động bình thường hoặc khi dependency tạm thời không khả dụng. Nhưng cache đưa vào bài toán tính mới và consistency.

### 13.1. Cache-aside

Ứng dụng có thể đọc cache trước, nếu miss thì lấy từ dependency rồi lưu vào cache. Khi dependency lỗi và cache có dữ liệu cũ, ứng dụng có thể:

- Trả dữ liệu stale trong giới hạn được cho phép.
- Từ chối request nếu tính mới là bắt buộc.
- Trả một kết quả degraded có gắn trạng thái.

### 13.2. Stale data cần chính sách

Không phải dữ liệu nào cũng được phép cũ. Giá tỷ giá, quyền truy cập, tồn kho và nội dung gợi ý có yêu cầu freshness khác nhau. Cần xác định:

- TTL.
- Version/ETag.
- Invalidation.
- Maximum stale age.
- Hành vi khi cache không có dữ liệu.
- Hành vi khi cache chứa dữ liệu không còn tương thích schema.

### 13.3. Cache không phải backup

Cache thường có thể bị xóa hoặc tái tạo. Không nên dùng cache làm nơi duy nhất lưu dữ liệu quan trọng nếu không có durability contract.

## 14. Graceful degradation và fallback

Khi dependency tùy chọn lỗi, ứng dụng có thể tiếp tục cung cấp phần chức năng còn lại. Đây là **graceful degradation**.

Ví dụ:

- Dịch vụ gợi ý lỗi: vẫn hiển thị sản phẩm, bỏ phần gợi ý.
- Avatar service lỗi: dùng ảnh mặc định.
- Cache lỗi: đọc nguồn chính với concurrency được giới hạn.
- Analytics broker lỗi: lưu event vào durable local queue nếu kiến trúc cho phép, hoặc tạm bỏ event theo chính sách.

### 14.1. Fallback phải giữ đúng semantics

Fallback không nên âm thầm trả dữ liệu sai hoặc tạo cảm giác thao tác thành công khi side effect chưa xảy ra. Cần phân biệt:

- Thành công đầy đủ.
- Thành công một phần.
- Dữ liệu cũ/degraded.
- Chức năng bị vô hiệu hóa.
- Thất bại hoàn toàn.

### 14.2. Tránh retry storm và fallback storm

Nếu nhiều instance cùng phát hiện dependency lỗi rồi retry hoặc chuyển sang nguồn dự phòng, nguồn dự phòng có thể bị quá tải. Cần giới hạn concurrency, jitter, admission control và theo dõi tải ở cả dependency chính lẫn fallback.

### 14.3. Fallback cũng là dependency

Nguồn dữ liệu dự phòng, cache hoặc local snapshot cần được kiểm tra về version, freshness, quyền truy cập và dung lượng. Không nên xem fallback là miễn phí hoặc luôn sẵn sàng.

## 15. Quan sát và quản lý dependency

Một dependency cần được quan sát từ góc nhìn caller và provider.

### 15.1. Metrics hữu ích

| Chỉ số | Ý nghĩa |
|---|---|
| Availability/success rate | Tỷ lệ operation thành công |
| Latency percentiles | Thời gian phản hồi p50/p95/p99 |
| Timeout rate | Tỷ lệ operation vượt deadline |
| Retry count | Số lần thử lại trên mỗi operation |
| Circuit state | Trạng thái closed/open/half-open |
| Connection pool usage | Số connection active, idle và đang chờ |
| Queue depth | Số request đang chờ xử lý |
| Cache hit/stale rate | Mức sử dụng cache và dữ liệu stale |
| Dependency version | Phiên bản protocol/schema/server đang sử dụng |
| Startup/readiness duration | Thời gian để instance sẵn sàng |

### 15.2. Structured logs và trace

Log/trace nên có:

- Dependency name và operation.
- Request/trace ID.
- Endpoint alias hoặc resource category.
- Attempt number và timeout/deadline.
- Error category và status code.
- Duration và outcome.
- Client/config/schema version khi cần.

Không ghi credential, token hoặc payload nhạy cảm. Với lỗi mạng, tránh log URL có userinfo hoặc query string chứa secret.

### 15.3. Dependency inventory

Một inventory hữu ích có thể ghi:

- Dependency trực tiếp và bắc cầu.
- Owner/team chịu trách nhiệm.
- Mức criticality.
- Endpoint/namespace theo môi trường.
- Authentication và certificate requirements.
- Protocol/schema version.
- Timeout, retry và fallback policy.
- Dashboard/alert/runbook.

Inventory cần được cập nhật cùng thay đổi kiến trúc và deployment.

## 16. Kiểm thử dependency và gói triển khai

Kiểm thử chỉ trên máy phát triển thường bỏ sót lỗi vì máy đó có file, biến môi trường, credential và service đang chạy sẵn.

### 16.1. Kiểm thử package trong môi trường sạch

Một kiểm thử quan trọng là cài artifact vào môi trường sạch:

- Không có source tree.
- Không dựa vào working directory của repository.
- Chỉ có những resource được đóng gói hoặc mount theo hợp đồng.
- Cấu hình được cung cấp theo cách production sử dụng.
- Quyền file và network được giới hạn như môi trường chạy thật.

Điều này giúp phát hiện resource bị bỏ khỏi package hoặc path lookup phụ thuộc máy phát triển.

### 16.2. Kiểm thử cấu hình

- File thiếu hoặc sai cú pháp.
- Thiếu required key.
- Giá trị ngoài miền cho phép.
- Key không được nhận diện.
- Secret hết hạn hoặc không đọc được.
- Precedence giữa file và environment variable.
- Reload cấu hình khi có thay đổi.

### 16.3. Kiểm thử dependency

- Dependency unavailable lúc startup.
- Mất kết nối sau khi service đã ready.
- Latency cao và timeout.
- Credential sai hoặc hết hạn.
- Schema/protocol version không tương thích.
- Response malformed hoặc dữ liệu thiếu.
- Recovery sau khi dependency hoạt động trở lại.
- Retry và circuit breaker không tạo tải quá mức.

### 16.4. Contract test và test double

Mock/fake hữu ích để kiểm tra logic caller nhưng không chứng minh tương thích với dịch vụ thật. Nên kết hợp:

- Unit test với fake cho nhánh logic.
- Contract test cho request/response schema và error semantics.
- Integration test với dependency thật hoặc môi trường tương thích.
- Failure injection để kiểm tra timeout, disconnect và partial failure.

## 17. Ví dụ tổng hợp: triển khai một dịch vụ báo cáo

Một dịch vụ báo cáo cần template, cấu hình, database và object storage.

### 17.1. Dependency inventory

| Dependency | Loại | Bắt buộc? | Điều kiện |
|---|---|---|---|
| Report templates | Resource đi kèm | Có | Đúng version, đọc được |
| Database | Dịch vụ ngoài | Có | Credential hợp lệ, schema tương thích |
| Object storage | Dịch vụ ngoài | Có với chức năng xuất file | Endpoint và quyền ghi |
| Logo mặc định | Resource đi kèm | Không | Có thể dùng placeholder |
| Recommendation API | Dịch vụ ngoài | Không | Có thể bỏ phần gợi ý |
| Runtime config | Cấu hình | Có | Parse và validate thành công |

### 17.2. Startup flow

~~~mermaid
flowchart TD
    A["Process starts"] --> B["Load and validate config"]
    B --> C["Resolve secrets and certificates"]
    C --> D["Verify required templates"]
    D --> E["Connect database"]
    E --> F["Check schema compatibility"]
    F --> G["Initialize object storage client"]
    G --> H["Mark service ready"]
    H --> I["Accept requests"]
    I --> J["Recommendation API optional"]
~~~

Nếu recommendation API lỗi, service vẫn có thể ready nếu chức năng chính không phụ thuộc nó. Nếu database hoặc template bắt buộc lỗi, service không nên nhận request cần những tài nguyên đó.

### 17.3. Runtime failure

Nếu object storage mất kết nối sau startup:

1. Client áp dụng timeout cho thao tác ghi.
2. Retry chỉ thực hiện trong deadline và theo idempotency policy.
3. Circuit breaker mở nếu lỗi vượt ngưỡng.
4. API trả lỗi hoặc trạng thái degraded phù hợp.
5. Metrics/trace ghi dependency và operation liên quan.
6. Khi storage phục hồi, half-open probe xác nhận trước khi đóng circuit.

Không nên báo “đã xuất báo cáo” nếu file chưa được lưu bền vững hoặc chưa có xác nhận theo contract của storage.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Binary chạy được nghĩa là đủ dependency.” | Load thành công không chứng minh resource, config hoặc dịch vụ ngoài đã sẵn sàng. |
| “Tệp tương đối luôn nằm cạnh executable.” | Thường được phân giải theo working directory hoặc quy tắc API cụ thể. |
| “Mọi resource nên đặt cạnh binary.” | Resource immutable, writable data, config và cache có vòng đời/quyền khác nhau. |
| “File cấu hình parse được là hợp lệ.” | Cần kiểm tra schema, miền giá trị, quan hệ và khả năng truy cập. |
| “Environment variable là nơi lưu secret an toàn tuyệt đối.” | Có thể bị lộ qua process inspection, dump hoặc log tùy môi trường. |
| “Process đã mở port thì service đã ready.” | Dependency cốt lõi và dữ liệu cần thiết có thể chưa sẵn sàng. |
| “Health check chỉ cần ping database.” | Readiness cần phản ánh capability phục vụ; liveness không nên gây restart loop vì dependency tạm thời. |
| “Retry càng nhiều càng tăng khả năng thành công.” | Retry không giới hạn có thể khuếch đại tải và làm dependency suy sụp hơn. |
| “Circuit breaker phục hồi dependency.” | Nó chỉ điều tiết request và cho phép thử lại có kiểm soát. |
| “Cache luôn có thể thay thế nguồn chính.” | Cache có thể stale, mất dữ liệu hoặc không có durability. |
| “Fallback luôn tốt hơn trả lỗi.” | Fallback sai semantics có thể trả dữ liệu cũ hoặc báo thành công giả. |
| “Mock test chứng minh tích hợp production.” | Cần contract/integration test và môi trường triển khai tương thích. |
| “Thay file config sẽ tự cập nhật process.” | Runtime có thể đã nạp snapshot; reload cần semantics và lifecycle rõ. |

## 19. Ghi nhớ và áp dụng

Khi chuẩn bị chạy một chương trình ở môi trường mới, hãy kiểm tra:

1. **Resource:** Dữ liệu/tệp nào phải đi kèm? Chúng được đóng gói, mount hoặc tải từ đâu?
2. **Path:** Base directory và working directory được xác định thế nào? Quyền đọc/ghi có đúng không?
3. **Configuration:** Nguồn nào có precedence? Required key, default và validation đã rõ chưa?
4. **Secret:** Credential/certificate được cấp, rotate và bảo vệ ra sao?
5. **External services:** Dependency trực tiếp/bắc cầu nào là bắt buộc? Protocol/schema version nào được hỗ trợ?
6. **Lifecycle:** Startup, readiness, reload và shutdown có theo dependency graph không?
7. **Failure policy:** Timeout, retry, circuit breaker, cache và fallback có giới hạn rõ không?
8. **Observability:** Log, metric và trace có cho biết dependency nào lỗi, trong operation nào và ở attempt nào không?
9. **Verification:** Artifact đã chạy trong môi trường sạch với cấu hình, quyền và dependency gần production chưa?

**Dữ liệu đi kèm** cung cấp nội dung và resource mà chương trình cần xử lý. **Tệp cấu hình** quyết định cách chương trình được thiết lập trong một môi trường. **Dịch vụ bên ngoài** cung cấp năng lực hoặc dữ liệu qua ranh giới process/mạng. Cả ba đều có thể làm chương trình thất bại sau khi binary đã khởi động, nên cần được mô tả như dependency có version, quyền, lifecycle, timeout và chính sách phục hồi.

Trong **RUNTIME_FUNDAMENTALS**, runtime không chỉ thực thi mã đã nạp. Nó còn phải tìm đúng resource, nạp cấu hình hợp lệ, thiết lập kết nối và quản lý sự cố của các dependency trong suốt vòng đời process. Thiết kế rõ các hợp đồng này giúp chương trình triển khai lặp lại được, khởi động đúng điều kiện và tiếp tục phục vụ an toàn khi một phần hệ thống bên ngoài gặp vấn đề — độc lập với ngôn ngữ lập trình.
