# Tham số khởi chạy, biến môi trường, tệp cấu hình và giá trị mặc định

Khi một chương trình bắt đầu chạy, nó cần biết sẽ làm việc gì, kết nối tới đâu, dùng giới hạn nào và bật những tính năng nào. Những giá trị này có thể đến từ tham số dòng lệnh, biến môi trường, tệp cấu hình, metadata triển khai hoặc giá trị mặc định được định nghĩa trong phần mềm.

Các nguồn cấu hình có thể cùng tồn tại và thậm chí chỉ định những giá trị khác nhau cho cùng một thuộc tính. Nếu chương trình không có quy tắc rõ ràng, kết quả có thể phụ thuộc vào cách khởi chạy, thư mục làm việc, service manager, container, user hoặc môi trường triển khai. Một service có thể chạy đúng khi mở terminal nhưng hoạt động khác khi được khởi chạy bởi scheduler hoặc hệ thống quản lý process.

Để hiểu cấu hình thực tế, cần trả lời bốn câu hỏi:

- **Giá trị đến từ đâu?** Tham số khởi chạy, environment variable, file, secret store hay default?
- **Nguồn nào được ưu tiên?** Khi nhiều nguồn cùng đặt một key, quy tắc ghi đè và merge là gì?
- **Giá trị có hợp lệ không?** Kiểu dữ liệu, range, format và quan hệ giữa các trường được kiểm tra ra sao?
- **Giá trị có hiệu lực khi nào?** Lúc startup, khi reload, sau restart hay trong từng operation?

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các nguyên tắc áp dụng cho executable, service, worker, container, ứng dụng desktop và hệ thống phân tán; cách đọc tham số, biến môi trường và file phụ thuộc OS, runtime và nền tảng triển khai.

## 1. Cấu hình môi trường là gì?

Cấu hình môi trường là tập giá trị điều khiển hành vi của chương trình trong một lần chạy hoặc trong suốt vòng đời process. Ví dụ:

- Địa chỉ và port mà service lắng nghe.
- Endpoint của database, cache hoặc API.
- Timeout, retry limit và concurrency limit.
- Thư mục dữ liệu, log và file tạm.
- Feature flag và chế độ vận hành.
- Ngôn ngữ, timezone và locale.
- Mức log, sampling rate và telemetry endpoint.
- Credential, certificate và đường dẫn secret.
- Giới hạn memory, worker hoặc connection pool.

Cấu hình giúp dùng cùng một artifact trong nhiều môi trường. Binary có thể giữ nguyên trong khi endpoint, logging level hoặc resource limit thay đổi theo development, test, staging và production.

Cấu hình cũng là một phần của runtime contract: nó xác định chương trình sẽ khởi động và tương tác với môi trường xung quanh như thế nào.

## 2. Các nguồn cấu hình phổ biến

Một chương trình có thể đọc cấu hình từ nhiều nguồn:

| Nguồn | Ví dụ | Đặc điểm |
| --- | --- | --- |
| Giá trị mặc định | Timeout mặc định trong chương trình | Luôn có nếu không bị nguồn khác thay thế |
| Tham số khởi chạy | --port 8080 | Gắn với một lần khởi chạy cụ thể |
| Biến môi trường | APP_PORT=8080 | Được process kế thừa từ môi trường cha hoặc thiết lập lúc launch |
| Tệp cấu hình | app.yaml, settings.json | Có thể chứa cấu trúc và nhiều nhóm giá trị |
| Secret/config store | Secret manager, deployment config | Có thể được cấp động theo identity hoặc môi trường |
| Metadata nền tảng | Container/VM/service metadata | Phụ thuộc môi trường chạy |
| Remote configuration | Config service hoặc control plane | Có thể thay đổi trong khi process đang chạy |

Không phải ứng dụng nào cũng hỗ trợ mọi nguồn. Một số giá trị có thể chỉ được đọc từ file, số khác chỉ từ command line hoặc API quản trị. Phải xem contract của chính chương trình.

## 3. Tham số khởi chạy (command-line arguments)

Tham số khởi chạy là các giá trị được truyền cho process tại thời điểm tạo process. Chúng thường dùng để chỉ định mode, input, file cấu hình, port hoặc một số override cho lần chạy cụ thể.

Ví dụ khái niệm:

~~~text
service --config /etc/service/app.yaml --port 8080 --log-level info
~~~

Các dạng tham số thường gặp:

- **Flag:** bật/tắt một hành vi, ví dụ --verbose.
- **Option có giá trị:** một key theo sau bởi value, ví dụ --port 8080.
- **Option dạng key=value:** ví dụ --port=8080.
- **Positional argument:** giá trị theo vị trí, ví dụ tên file hoặc subcommand.
- **Subcommand:** chọn một nhóm hành vi, ví dụ serve, migrate hoặc inspect.
- **Repeated option:** một option xuất hiện nhiều lần để tạo danh sách, nếu parser hỗ trợ.

Command line hữu ích khi cần override rõ ràng cho một lần chạy, nhưng phải quản lý quoting, escaping, validation và cách hiển thị trong process list.

## 4. Parsing và quoting của command line

OS không nhất thiết truyền command line cho process theo cùng một mô hình. Trên nhiều hệ Unix-like, process nhận một mảng argument đã được shell tách trước khi gọi executable. Trên Windows, process thường nhận command-line string và runtime/CRT áp dụng quy tắc parsing để tạo argument list.

Do đó, cùng một câu lệnh hiển thị trong terminal có thể được phân tích khác nhau tùy shell và OS. Khoảng trắng, dấu nháy, backslash, ký tự đặc biệt và Unicode đều có thể ảnh hưởng.

Ví dụ khái niệm:

~~~text
--label "primary worker"
--path "C:\Program Files\Service"
--message "hello world"
~~~

Khi truyền tham số qua script, scheduler hoặc process launcher, cần dùng API argument-list an toàn thay vì nối chuỗi tùy tiện. Tránh ghép dữ liệu không tin cậy vào command string vì có thể tạo command injection hoặc làm thay đổi ranh giới argument.

## 5. Biến môi trường (environment variables)

Environment variable là cặp tên/giá trị được gắn với môi trường của process. Chúng thường được dùng để cấu hình process mà không cần sửa command line hoặc file trong image.

Ví dụ:

~~~text
APP_MODE=production
APP_PORT=8080
APP_LOG_LEVEL=info
DATABASE_URL=...
~~~

Đặc điểm quan trọng:

- Giá trị thường được biểu diễn dưới dạng chuỗi.
- Process thường nhận bản môi trường tại thời điểm khởi chạy.
- Process con thường kế thừa môi trường từ process cha, trừ khi launcher thay đổi.
- Thay đổi environment của một process không mặc nhiên thay đổi environment đã được copy vào process con đang chạy.
- Tên biến có thể phân biệt hoa/thường tùy OS và API.
- Kích thước môi trường và tên/value có thể chịu giới hạn hệ thống.

Environment variable tiện cho cấu hình triển khai và container, nhưng không phải một kho dữ liệu bí mật an toàn tuyệt đối. Giá trị có thể bị lộ qua diagnostics, dump, process inspection hoặc log nếu không kiểm soát.

## 6. Environment inheritance và process tree

Khi một process tạo process con, nó có thể truyền toàn bộ môi trường, một phần môi trường hoặc một môi trường mới do launcher tạo.

~~~mermaid
flowchart TD
    S["Service manager / shell"]
    A["Process A"]
    B["Child process B"]
    C["Child process C"]
    S -->|"environment"| A
    A -->|"inherit hoặc override"| B
    A -->|"filtered environment"| C
~~~

Điều này tạo ra các tình huống:

- Child process nhận endpoint hoặc credential từ parent.
- Parent đã đổi environment sau khi khởi chạy nhưng child mới vẫn nhận giá trị mới, còn child cũ giữ snapshot cũ.
- Launcher lọc bỏ biến môi trường cần thiết.
- Một process có PATH khác nên tìm thấy executable khác.
- Service manager cấp biến khác với terminal tương tác.

Khi debug, hãy kiểm tra environment của đúng process gây lỗi. Environment của shell hiện tại không chứng minh process service đang chạy có cùng giá trị.

## 7. Tệp cấu hình và cấu trúc dữ liệu

Tệp cấu hình phù hợp khi có nhiều thuộc tính, cấu trúc lồng nhau hoặc danh sách. Các định dạng phổ biến gồm:

- INI hoặc dạng key-value.
- JSON.
- YAML.
- TOML.
- XML.
- File cấu hình riêng của ứng dụng.

Ví dụ cấu hình dạng cây:

~~~yaml
server:
  host: 0.0.0.0
  port: 8080
  read_timeout: 5s

logging:
  level: info
  format: json

worker:
  count: 8
  queue_limit: 500
~~~

Định dạng chỉ quy định cách biểu diễn dữ liệu. Ý nghĩa của key, kiểu dữ liệu, default, merge và validation vẫn do ứng dụng hoặc schema quy định.

Một file parse thành công chưa chắc cấu hình hợp lệ. Ví dụ port có thể là số nguyên nhưng vượt range; worker count có thể âm; timeout có thể bằng 0 nhưng API không chấp nhận.

## 8. Đường dẫn file cấu hình và working directory

Đường dẫn tương đối thường được diễn giải theo working directory của process hoặc theo quy tắc riêng của ứng dụng. Working directory có thể khác giữa:

- Chạy từ terminal.
- Khởi chạy bởi service manager.
- Chạy trong container.
- Chạy từ IDE.
- Chạy qua scheduler hoặc test runner.

Ví dụ, cùng đường dẫn settings/app.yaml có thể trỏ tới file khác nếu current working directory khác.

Cần xác định rõ base path:

- Relative to current working directory.
- Relative to executable directory.
- Relative to config file location.
- Absolute path.
- Path được resolve qua environment variable hoặc platform-specific directory.

Với cấu hình quan trọng, nên log đường dẫn canonical đã được resolve. Tránh âm thầm fallback sang một file cùng tên trong thư mục khác nếu điều đó có thể khiến process dùng nhầm cấu hình production.

## 9. Giá trị mặc định (defaults)

Default là giá trị được dùng khi không có nguồn cấu hình nào cung cấp giá trị cho một thuộc tính.

Default có thể nằm ở:

- Constant hoặc code trong chương trình.
- Schema/default annotation.
- Config file mặc định được đóng gói cùng ứng dụng.
- Runtime/framework.
- Deployment chart hoặc template.
- Service manager hoặc container entrypoint.

Default cần được xem như một phần của contract. Nếu default thay đổi giữa hai phiên bản, hành vi có thể thay đổi dù không có ai sửa file cấu hình.

Nên ghi rõ default cho các thuộc tính quan trọng, đặc biệt là timeout, retry, concurrency, network binding, logging và security mode. Default an toàn nên ưu tiên fail closed cho quyền truy cập nhạy cảm và có giới hạn tài nguyên hợp lý.

## 10. Thứ tự ưu tiên giữa các nguồn cấu hình

Khi nhiều nguồn cùng đặt một key, ứng dụng cần quy định nguồn nào có ưu tiên cao hơn.

Một thứ tự ví dụ:

~~~text
Built-in defaults
    < Config file
    < Environment variables
    < Command-line arguments
~~~

Đây chỉ là một convention thường gặp, không phải quy tắc bắt buộc. Một ứng dụng khác có thể đặt remote configuration hoặc command-line ở vị trí khác.

Điều quan trọng là:

- Thứ tự phải được tài liệu hóa.
- Mỗi key phải có semantics override rõ.
- Không nên để thứ tự phụ thuộc tình cờ vào thứ tự load file.
- Diagnostics cần cho biết nguồn nào đã thắng.
- Secret có thể có policy riêng, không nên áp dụng merge tùy tiện.

Một giá trị hiệu lực cần có provenance: value cuối cùng và nguồn đã cung cấp nó.

## 11. Merge, override và replace

Khi hai nguồn cung cấp cấu trúc cấu hình, ứng dụng cần xác định cách kết hợp.

Có ba semantics thường gặp:

- **Override:** giá trị từ nguồn ưu tiên thay thế giá trị cũ.
- **Merge:** kết hợp các field; field không xuất hiện ở nguồn mới giữ giá trị cũ.
- **Replace:** toàn bộ object/list được thay bằng object/list mới.

Ví dụ:

~~~yaml
# Base configuration
worker:
  count: 4
  queue_limit: 100
  mode: balanced

# Environment override
worker:
  count: 8
~~~

Nếu merge theo field, kết quả có thể là count 8, queue_limit 100 và mode balanced. Nếu replace cả object, hai field sau có thể biến mất hoặc nhận default.

List cũng có thể được merge bằng append, replace hoặc merge theo key. Không có semantics chung cho mọi parser. Cần kiểm tra implementation và viết test cho các trường hợp cấu hình nhiều tầng.

## 12. Giá trị vắng mặt, rỗng, null và giá trị mặc định

Một lỗi cấu hình phổ biến là coi các trạng thái sau như nhau:

- Key không xuất hiện.
- Key xuất hiện nhưng chuỗi rỗng.
- Key có giá trị null.
- Key có giá trị 0.
- Key có giá trị false.
- Key có một giá trị mặc định tường minh.

Chúng có thể mang ý nghĩa khác nhau. Ví dụ, timeout không được khai báo có thể dùng default 30 giây; timeout bằng 0 có thể nghĩa là không chờ; chuỗi rỗng có thể là cấu hình sai hoặc yêu cầu vô hiệu hóa endpoint.

Khi parse, nên giữ khả năng phân biệt “không được cung cấp” với “được cung cấp nhưng có giá trị rỗng/false/zero” nếu nghiệp vụ cần. Không nên dùng phép kiểm tra truthy đơn giản để quyết định có override hay không.

## 13. Kiểu dữ liệu và chuyển đổi cấu hình

Environment variable và command-line argument thường là chuỗi, trong khi chương trình cần boolean, integer, duration, list hoặc enum.

Ví dụ chuyển đổi:

~~~text
"8080"       -> integer port
"true"       -> boolean
"5s"         -> duration
"read,write" -> list of permissions
"production" -> environment enum
~~~

Parser cần xác định rõ:

- Boolean chấp nhận true/false, 1/0 hay yes/no?
- Integer có cho dấu cộng, dấu âm hoặc khoảng trắng không?
- Duration dùng đơn vị nào?
- List phân tách bằng dấu phẩy có hỗ trợ escape không?
- Enum có phân biệt hoa/thường không?
- Unicode normalization có được áp dụng không?
- Giá trị không hợp lệ bị reject hay fallback?

Tránh conversion ngầm quá rộng. Ví dụ, chuỗi "false" không nên bị hiểu là true chỉ vì nó không rỗng.

## 14. Validation: cú pháp đúng chưa đủ

Validation cần thực hiện sau parse và trước khi cấu hình được dùng.

Các lớp validation:

1. **Syntax:** file hoặc argument có parse được không?
2. **Type:** field có đúng kiểu không?
3. **Range:** port, timeout, worker count có nằm trong giới hạn không?
4. **Required:** field bắt buộc đã có chưa?
5. **Cross-field:** hai hoặc nhiều field có tương thích không?
6. **Environment:** path, permission, endpoint và certificate có tồn tại/được truy cập không?
7. **Capability:** runtime hoặc OS có hỗ trợ lựa chọn đó không?
8. **Security policy:** giá trị có vi phạm policy không?

Ví dụ: TLS enabled nhưng certificate path rỗng; worker count lớn hơn resource budget; port nằm ngoài range hợp lệ; log directory không writable. Những trường hợp này nên được phát hiện trước khi service nhận traffic.

## 15. Fail-fast và fallback

Khi cấu hình không hợp lệ, chương trình cần quyết định dừng khởi động hay dùng fallback.

**Fail-fast** phù hợp khi thiếu giá trị bắt buộc hoặc cấu hình sai có thể gây lỗi bảo mật, mất dữ liệu hoặc hành vi không xác định.

**Fallback** phù hợp khi có lựa chọn thay thế an toàn và được tài liệu hóa, ví dụ một cache không bắt buộc có thể bị tắt nếu backend không sẵn sàng.

Không nên âm thầm fallback với các giá trị nhạy cảm như authentication mode, TLS verification, access policy hoặc database endpoint. Fallback khiến service “vẫn chạy” nhưng có thể chạy sai môi trường.

Thông báo lỗi nên chỉ rõ key, nguồn, lỗi validation và cách sửa, nhưng không in secret hoặc toàn bộ config có thông tin nhạy cảm.

## 16. Environment-specific configuration

Một ứng dụng có thể có cấu hình riêng cho development, test, staging và production. Những cấu hình này thường khác nhau ở endpoint, logging, resource limit, feature flag và credential.

Cần tránh tạo quá nhiều bản config gần giống nhau vì chúng dễ drift. Một mô hình thường dùng:

- Base config chứa giá trị chung.
- Environment overlay chỉ chứa khác biệt cần thiết.
- Secret được cấp qua kênh riêng.
- Schema và validation dùng chung.
- Mỗi deployment ghi lại config version hoặc fingerprint.

Không nên đặt tên environment rồi suy ra security policy tự động mà không kiểm tra. Ví dụ, biến APP_ENV=production không tự bảo đảm TLS verification đang bật hoặc debug endpoint đã tắt.

## 17. Configuration provenance: biết giá trị đến từ đâu

Khi điều tra hành vi, chỉ biết giá trị cuối có thể chưa đủ. Cần biết nguồn đã cung cấp nó.

Một báo cáo cấu hình hiệu lực có thể có dạng:

~~~text
server.port:
  effective_value: 8080
  source: command_line
  overridden_sources:
    - environment: APP_PORT
    - file: server.port
  default: 8000
~~~

Provenance giúp giải thích vì sao một giá trị khác với mong đợi. Nó cũng hỗ trợ phát hiện override ngoài ý muốn, ví dụ biến môi trường còn sót từ service manager ghi đè file mới.

Với secret, không hiển thị value; chỉ hiển thị tên nguồn, trạng thái có mặt và metadata không nhạy cảm nếu policy cho phép. Fingerprint cấu hình cần loại bỏ hoặc hash secret một cách phù hợp.

## 18. Tham số khởi chạy và biến môi trường có thể bị lộ

Command line và environment không phải secret store.

Chúng có thể xuất hiện trong:

- Process inspection hoặc process list.
- Crash dump và diagnostic bundle.
- Log của launcher hoặc service manager.
- CI job output.
- Shell history.
- Monitoring agent hoặc process supervisor.
- Child process kế thừa environment.
- Support bundle hoặc telemetry không được lọc.

Tránh truyền password, private key hoặc token nhạy cảm qua command-line argument. Environment variable cũng có rủi ro và có thể bị kế thừa ngoài dự kiến. Ưu tiên secret manager, file/handle có permission hạn chế hoặc cơ chế credential của nền tảng, tùy mô hình triển khai.

Không log toàn bộ command line hoặc environment trong production nếu chưa redact dữ liệu nhạy cảm.

## 19. Secret và cấu hình thông thường nên được quản lý khác nhau

Cấu hình thông thường có thể lưu trong file version control hoặc deployment manifest. Secret cần cơ chế quản lý vòng đời, quyền truy cập và rotation riêng.

Các nguyên tắc:

- Chỉ cấp secret cho process cần dùng.
- Dùng identity/role để lấy secret khi phù hợp.
- Giới hạn permission của secret file hoặc mount.
- Không đưa secret vào image bất biến hoặc source repository.
- Không log secret khi parse/validation.
- Có quy trình rotation và xử lý credential hết hạn.
- Xác định secret được đọc lúc startup hay refresh định kỳ.
- Tránh để child process kế thừa secret không cần thiết.

Nếu secret được cập nhật ở secret store, process đang chạy không tự động nhận giá trị mới trừ khi có cơ chế refresh, file mount update hoặc restart.

## 20. Cấu hình lúc startup và cấu hình runtime

Không phải mọi cấu hình đều có thể thay đổi khi process đang chạy.

- **Startup-only:** chỉ được đọc khi khởi tạo, ví dụ listen port hoặc runtime mode.
- **Reloadable:** có thể cập nhật qua reload signal, API hoặc file watcher.
- **Per-operation:** được truyền theo từng request/task.
- **Dynamic remote config:** được cập nhật từ control plane hoặc config service.

Nếu thay đổi startup-only field, cần restart hoặc tạo instance mới. Nếu reloadable, phải có quy tắc áp dụng, rollback và đồng bộ giữa các worker.

Không nên giả định sửa file cấu hình trên disk sẽ làm process đang chạy đổi hành vi. Phần mềm phải chủ động theo dõi và áp dụng thay đổi theo contract.

## 21. Reload cấu hình an toàn

Reload có thể tạo race nếu một số thread đọc cấu hình cũ trong khi thread khác cập nhật từng field.

Một chiến lược an toàn là:

1. Đọc toàn bộ cấu hình mới vào object tạm.
2. Parse và validate đầy đủ.
3. Kiểm tra resource cần thiết có thể được tạo/cấp phát.
4. Tạo một immutable configuration snapshot.
5. Atomically publish snapshot mới cho reader.
6. Cho operation đang chạy hoàn tất với snapshot cũ nếu semantics yêu cầu.
7. Release snapshot cũ khi không còn reader tham chiếu.

~~~mermaid
flowchart TD
    F["Config file / remote source thay đổi"]
    F --> P["Parse vào snapshot tạm"]
    P --> V{"Validation pass?"}
    V -->|"Không"| E["Giữ config cũ, báo lỗi"]
    V -->|"Có"| A["Publish snapshot mới"]
    A --> R["Reader dùng snapshot mới"]
~~~

Không nên cập nhật từng biến toàn cục một cách rời rạc nếu các field có quan hệ phụ thuộc. Ví dụ endpoint và credential cần được thay đồng bộ để tránh request dùng endpoint mới với credential cũ.

## 22. File watcher và reload trigger

Một số chương trình dùng file watcher hoặc signal để biết cấu hình đã thay đổi. Notification có thể bị gộp hoặc mất, và file writer có thể ghi nội dung theo nhiều bước.

Để tránh đọc file ở trạng thái dở dang:

- Ghi file mới vào temporary path.
- Flush dữ liệu theo yêu cầu durability.
- Rename/replace atomically nếu filesystem hỗ trợ.
- Watcher nhận notification thì đọc lại toàn bộ file.
- Parse/validate trước khi publish.
- Có periodic reconciliation nếu notification có thể bị mất.

Không nên coi mỗi watcher event là một bản cấu hình hoàn chỉnh. Notification chỉ báo rằng có thể cần đọc lại nguồn.

## 23. Restart, rolling update và config drift

Một số thay đổi chỉ có hiệu lực sau restart. Restart đồng thời nhiều instance có thể gây connection storm hoặc downtime; rolling update thay từng nhóm để giữ capacity.

Khi restart, cần xác định:

- Instance mới dùng config version nào.
- Secret có được refresh không.
- Resource pool được warm-up ra sao.
- Instance cũ drain request như thế nào.
- Có rollback nếu startup validation thất bại không.
- Config mới có tương thích với schema/database/API hiện tại không.

Config drift xảy ra khi các instance cùng service chạy với giá trị khác nhau ngoài dự kiến. Cần quan sát config version/fingerprint và effective settings theo instance, nhưng không lộ secret.

## 24. Cấu hình và bảo mật

Cấu hình có thể mở hoặc đóng bề mặt tấn công. Những giá trị cần đặc biệt chú ý:

- Bind address: lắng nghe localhost hay mọi interface.
- TLS verification và certificate validation.
- Authentication/authorization mode.
- Debug/admin endpoint.
- CORS, allowed origin và trusted proxy.
- File path và permission.
- Plugin/module search path.
- Command hoặc script được phép thực thi.
- Maximum body size, request limit và timeout.
- Secret source và credential rotation.

Default an toàn nên hạn chế quyền và exposure. Nếu thiếu cấu hình bảo mật bắt buộc, fail startup thường tốt hơn tự chuyển sang chế độ ít an toàn.

Cần xem config như input không tin cậy: validate path, URL, enum, size và reference; không cho phép cấu hình tùy ý tạo shell command hoặc nạp module từ nguồn không tin cậy.

## 25. Observability cho cấu hình hiệu lực

Để biết process đang dùng cấu hình nào, nên cung cấp một cách quan sát an toàn:

- Config schema/version.
- Config source/provenance.
- Config fingerprint đã loại secret.
- Runtime mode và feature flags.
- Effective non-secret values.
- Thời điểm reload thành công gần nhất.
- Reload failure count và validation error.
- Instance ID và deployment/image version.

Không nên expose endpoint cấu hình cho mọi người dùng. Cần authentication, authorization và redaction. Fingerprint chỉ có ý nghĩa nếu cách canonicalize và loại secret được xác định ổn định.

## 26. Chẩn đoán lỗi cấu hình theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cần kiểm tra |
| --- | --- | --- |
| Chạy từ terminal được, chạy như service lỗi | Environment, working directory hoặc identity khác | Process args, env allowlist, current directory |
| Dùng sai port/endpoint | Precedence hoặc biến môi trường override file | Effective value và provenance |
| Không tìm thấy config file | Relative path hoặc launcher directory khác | Canonical path, working directory |
| Parse thành công nhưng startup fail | Type/range/cross-field validation | Schema, validation detail |
| Config sửa nhưng process không đổi | Field startup-only hoặc reload chưa chạy | Reload contract, applied version |
| Một số instance dùng giá trị khác | Config drift hoặc rollout không đồng đều | Config fingerprint theo instance |
| Feature bật ngoài ý muốn | Default/override/flag source khác | Feature flag provenance |
| Credential cũ sau rotation | Secret chỉ đọc lúc startup | Refresh mechanism, restart |
| Child process kết nối sai service | Environment inheritance hoặc PATH khác | Child args/env, executable path |
| Service mở endpoint ngoài dự kiến | Bind address default hoặc override | Effective bind address, security policy |

Khi điều tra, thu thập command line đã được redact, environment allowlist, config path, file hash/version, provenance và validation result. Không cần dump toàn bộ secret để tìm nguyên nhân.

## 27. Quy trình thiết kế cấu hình

1. Liệt kê các thuộc tính có thể thay đổi theo môi trường.
2. Phân loại startup-only, reloadable và per-operation.
3. Chọn nguồn phù hợp cho từng loại: argument, environment, file, secret store hoặc remote config.
4. Định nghĩa default và thứ tự precedence.
5. Định nghĩa merge/replace cho object và list.
6. Phân biệt absent, empty, null, false và zero.
7. Xác định type conversion, unit và validation.
8. Chọn fail-fast hoặc fallback có tài liệu.
9. Xác định path base và cách resolve working directory.
10. Tách secret khỏi config thông thường.
11. Thiết kế provenance và redacted diagnostics.
12. Nếu hỗ trợ reload, dùng snapshot và atomic publish.
13. Xác định restart/rolling update và rollback.
14. Kiểm thử shell quoting, process inheritance và nhiều OS.
15. Kiểm tra drift giữa instance và lưu config version/fingerprint.

## 28. Những nhầm lẫn cần tránh

**“Biến môi trường là global cho mọi process.”** Không. Process thường nhận environment riêng khi khởi chạy và child có thể nhận bản kế thừa/đã lọc.

**“Sửa environment của shell làm service đang chạy đổi config.”** Không. Process đang chạy không tự động nhận environment mới.

**“Command line luôn có cùng cách parsing trên mọi OS.”** Không. Shell, launcher và OS có quy tắc argument khác nhau.

**“File parse được nghĩa cấu hình hợp lệ.”** Không. Cần type, range, required, cross-field, environment và security validation.

**“Giá trị 0, false và absent giống nhau.”** Không. Chúng có thể có semantics khác nhau.

**“Default chỉ là chi tiết implementation.”** Không. Default thay đổi có thể làm hành vi production đổi dù không sửa deployment config.

**“Nguồn ưu tiên cao nhất luôn là environment variable.”** Không. Precedence là contract của ứng dụng, không phải quy tắc phổ quát.

**“Merge object và list luôn giống nhau.”** Không. List có thể append, replace hoặc merge theo key; phải xác định rõ.

**“Sửa file là process tự reload.”** Không. Cần cơ chế reload được hỗ trợ và áp dụng an toàn.

**“Command line và environment là nơi an toàn để lưu password.”** Không. Chúng có thể xuất hiện trong diagnostics, process inspection hoặc child process.

**“Tất cả instance cùng dùng một config file thì chắc chắn cùng cấu hình.”** Không. Mount, version, timing, environment và cache có thể khác.

## 29. Ghi nhớ

Tham số khởi chạy, biến môi trường, tệp cấu hình và giá trị mặc định là các nguồn đầu vào quyết định hành vi của process. Khi có nhiều nguồn, ứng dụng phải xác định precedence, merge semantics, validation và thời điểm áp dụng.

Hãy nhớ:

1. **Biết các nguồn:** command line, environment, file, secret store, remote config và defaults.
2. **Quy định precedence:** xác định nguồn nào thắng và ghi lại provenance.
3. **Phân biệt trạng thái giá trị:** absent, empty, null, zero và false không mặc nhiên giống nhau.
4. **Parse rồi validate:** kiểm tra type, range, quan hệ field, path, capability và security.
5. **Tách secret:** không đưa credential vào command line, log hoặc image bất biến.
6. **Hiểu process inheritance:** child process có thể nhận environment khác parent hoặc shell hiện tại.
7. **Phân loại thời điểm hiệu lực:** startup-only, reloadable và per-operation.
8. **Reload theo snapshot:** parse/validate toàn bộ rồi publish nhất quán; giữ config cũ nếu bản mới không hợp lệ.
9. **Quan sát cấu hình hiệu lực:** version, source và fingerprint đã redact giúp giải thích khác biệt giữa instance.
10. **Kiểm soát drift:** lưu cấu hình triển khai và kiểm tra sự nhất quán trong rollout.

Một hệ thống cấu hình đáng tin cậy giúp giải thích chính xác vì sao process dùng một giá trị cụ thể, giá trị đó đến từ đâu và khi nào nó có hiệu lực. Khi command line, environment, file, default và secret được quản lý theo contract rõ ràng, cùng một phần mềm có thể chạy nhất quán trong nhiều môi trường mà vẫn giữ được khả năng tùy chỉnh, bảo mật và vận hành, độc lập với ngôn ngữ lập trình.
