# Dữ liệu nhạy cảm trong môi trường, bộ nhớ, log và bản dump

Một chương trình có thể bảo vệ dữ liệu tốt ở database nhưng vẫn làm lộ bí mật qua biến môi trường, process memory, log hoặc file chẩn đoán khi xảy ra sự cố. Những nơi này thường được xem là chi tiết triển khai, trong khi chúng có thể chứa password, access token, private key, dữ liệu cá nhân, nội dung request hoặc trạng thái nghiệp vụ. Vì vậy, bảo vệ dữ liệu nhạy cảm phải theo suốt vòng đời của dữ liệu: từ lúc được cấp cho process, được sử dụng trong bộ nhớ, đi qua các thành phần quan sát, cho tới khi được ghi vào dump hoặc xóa bỏ.

Bài thuộc chương **Bảo mật và cô lập** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Bài tập trung vào bốn vùng thường phát sinh rò rỉ: môi trường process, bộ nhớ khi thực thi, log/telemetry và các bản dump phục vụ chẩn đoán. Ta sẽ xem dữ liệu nào cần bảo vệ, ai có thể đọc nó, cách giảm thời gian và phạm vi xuất hiện, cách kiểm soát việc ghi/thu thập và cách xác minh rằng secret không bị phát tán ngoài ý muốn.

Sau bài học, bạn có thể:

- Nhận diện dữ liệu nhạy cảm và phân loại theo mức độ ảnh hưởng.
- Mô tả đường đi của secret từ nguồn cấp phát tới nơi sử dụng và nơi có thể bị lộ.
- Hiểu rủi ro khi truyền secret qua environment variables và process arguments.
- Giảm phạm vi, thời gian tồn tại và số bản sao của dữ liệu nhạy cảm trong memory.
- Phân biệt log, trace, metric, core dump, heap dump và crash report.
- Thiết kế logging theo allowlist, redaction và data minimization.
- Kiểm soát quyền truy cập, lưu giữ, mã hóa và chia sẻ dump.
- Áp dụng least privilege và process/container isolation.
- Xây dựng quy trình xử lý khi secret bị ghi vào log hoặc dump.
- Kiểm thử để phát hiện rò rỉ dữ liệu trong các đường chẩn đoán.

## 1. Dữ liệu nhạy cảm trong runtime

**Dữ liệu nhạy cảm** là dữ liệu mà việc đọc, sửa, tiết lộ hoặc sử dụng sai mục đích có thể gây hại cho cá nhân, tổ chức hoặc hệ thống. Mức nhạy cảm phụ thuộc ngữ cảnh, quyền truy cập và hậu quả nếu dữ liệu bị lộ.

Ví dụ thường gặp:

- **Credentials:** password, API key, access token, refresh token, session cookie.
- **Cryptographic material:** private key, signing key, encryption key, seed và recovery code.
- **Personal data:** tên, địa chỉ, email, số điện thoại, định danh cá nhân, vị trí.
- **Financial data:** thông tin thanh toán, số tài khoản, giao dịch hoặc dữ liệu hóa đơn.
- **Business data:** nội dung hợp đồng, dữ liệu khách hàng, chiến lược, cấu hình nội bộ.
- **Operational data:** endpoint nội bộ, topology, tên tài nguyên, thông tin hệ thống có thể hỗ trợ tấn công.
- **Authentication context:** authorization header, session identifier, identity claims và thông tin phân quyền.

Không phải mọi dữ liệu nội bộ đều có cùng mức bảo vệ. Một endpoint công khai và một private key không nên được xử lý như nhau. Phân loại giúp xác định dữ liệu nào được phép log, ai được xem dump và thời gian lưu giữ phù hợp.

### 1.1. Secret khác dữ liệu cá nhân

Secret thường cho phép thực hiện hành động khi được sử dụng, chẳng hạn đăng nhập hoặc ký request. Dữ liệu cá nhân có thể không cấp quyền truy cập trực tiếp nhưng vẫn cần bảo vệ vì quyền riêng tư, nghĩa vụ pháp lý hoặc rủi ro lạm dụng. Một payload có thể chứa cả hai loại.

### 1.2. Dữ liệu nhạy cảm không chỉ nằm trong database

Khi một request được xử lý, dữ liệu có thể xuất hiện trong:

- Environment variables và process configuration.
- Stack, heap, register, thread-local storage và buffer.
- Cache, queue và object pool.
- Log, trace, metric label và error report.
- Core dump, heap dump, crash dump và snapshot máy ảo.
- File tạm, swap hoặc thiết bị lưu trữ chẩn đoán.

Một bản sao phát sinh để debug có thể tồn tại lâu hơn dữ liệu gốc. Do đó, cần xem toàn bộ data flow thay vì chỉ kiểm soát nơi lưu trữ chính.

## 2. Vòng đời và bề mặt lộ dữ liệu

Một secret thường đi qua các bước:

1. Được tạo hoặc lấy từ secret manager.
2. Được cấp cho process bằng một cơ chế triển khai.
3. Được parse hoặc chuyển thành object/byte buffer.
4. Được sử dụng để xác thực, ký, giải mã hoặc truy cập dịch vụ.
5. Có thể bị sao chép vào request, cache, exception hoặc telemetry.
6. Được giải phóng, hết hạn hoặc bị thay thế khi rotation.

~~~mermaid
flowchart TD
    A["Secret manager / secure source"] --> B["Deployment / process startup"]
    B --> C["Environment / file / handle"]
    C --> D["Process memory"]
    D --> E["Operation / request"]
    E --> F["Log / trace / error"]
    D --> G["Core / heap dump"]
    F --> H["Log storage / observability platform"]
    G --> I["Diagnostic storage / support bundle"]
    H --> J["Retention / access / deletion"]
    I --> J
~~~

Sơ đồ thể hiện các đường có thể xảy ra, không có nghĩa mọi ứng dụng đều dùng tất cả các kênh. Mỗi mũi tên là một ranh giới cần xác định quyền, mục đích, thời gian lưu và cơ chế bảo vệ.

### 2.1. Data-flow inventory

Với mỗi loại dữ liệu nhạy cảm, nên ghi:

- Nguồn tạo/cấp phát.
- Process, service hoặc người dùng được phép đọc.
- Nơi dữ liệu được chuyển tiếp.
- Có bị serialize, cache hoặc copy không.
- Có thể xuất hiện trong log/dump không.
- Thời gian tồn tại dự kiến.
- Cách rotation, revoke và xóa.

Inventory này giúp tìm nơi rò rỉ gián tiếp, ví dụ một token không được log trực tiếp nhưng nằm trong URL được ghi vào access log.

## 3. Phân loại và giảm thiểu dữ liệu

Không phải dữ liệu nào cũng cần được giữ nguyên ở mọi tầng. Nguyên tắc hữu ích là chỉ thu thập, truyền và lưu phần dữ liệu cần cho mục đích cụ thể.

### 3.1. Phân loại theo hậu quả

Một cách phân loại minh họa:

| Mức | Ví dụ | Cách xử lý |
|---|---|---|
| Công khai | Tên sản phẩm đã công bố | Có thể log theo nhu cầu |
| Nội bộ | Tên service, trạng thái vận hành | Giới hạn theo chính sách nội bộ |
| Nhạy cảm | Email, định danh khách hàng, nội dung nghiệp vụ riêng tư | Giảm thiểu, che/mã hóa, hạn chế truy cập |
| Bí mật có khả năng cấp quyền | Password, token, private key | Không log; cấp phát qua kênh bảo vệ; rotation/revoke |

Tên mức và quy tắc cụ thể tùy tổ chức. Điều quan trọng là mỗi mức phải gắn với hành động thực tế.

### 3.2. Data minimization

- Chỉ truyền field cần thiết cho operation.
- Dùng identifier tham chiếu thay vì copy toàn bộ record.
- Không đưa secret vào message nếu service có thể lấy credential bằng identity riêng.
- Không lưu raw request khi chỉ cần status, size hoặc một correlation ID.
- Tránh đưa dữ liệu cá nhân vào metric label.
- Giới hạn số bản sao và thời gian giữ buffer.

### 3.3. Tokenization và pseudonymization

Thay dữ liệu thật bằng token hoặc identifier có thể giảm phạm vi lộ. Tuy nhiên:

- Token có thể vẫn nhạy cảm nếu dùng để truy cập dữ liệu.
- Bảng ánh xạ token sang dữ liệu thật cần bảo vệ riêng.
- Hash không tự động làm dữ liệu vô danh; giá trị ít entropy có thể bị dò.
- Pseudonymized data vẫn có thể được xem là dữ liệu cá nhân theo ngữ cảnh và quy định áp dụng.

## 4. Environment variables và process environment

Environment variables là một cách phổ biến để truyền cấu hình khi khởi động process. Chúng tiện cho container và deployment automation, nhưng không nên mặc định là kho lưu secret an toàn.

### 4.1. Rủi ro của secret trong environment

Tùy OS, quyền và công cụ chẩn đoán, environment của process có thể bị đọc bởi:

- Chính process và các thư viện trong process.
- Process con nếu environment được kế thừa.
- Người dùng có quyền đủ cao hoặc cùng identity trong một số cấu hình.
- Công cụ debug, process inspection, crash collector hoặc agent giám sát.
- Script khởi động, shell wrapper hoặc hệ thống triển khai có ghi lại cấu hình.

Trên Linux, nội dung environment của process có thể được cung cấp qua giao diện như `/proc/<pid>/environ`, với khả năng đọc chịu ảnh hưởng bởi quyền và chính sách hệ thống. Không phải mọi OS hoặc công cụ process list đều hiển thị environment theo cùng cách; rủi ro nằm ở khả năng truy cập qua các giao diện process/diagnostic.

### 4.2. Environment có thể được kế thừa

Process con thường nhận một phần hoặc toàn bộ environment từ process cha nếu lúc tạo process không lọc lại. Một secret chỉ cần cho process chính có thể vô tình được truyền tới:

- Helper process.
- Shell command.
- Plugin hoặc script.
- Tool xử lý ảnh/tài liệu.
- Crash reporter hoặc subprocess do thư viện tạo.

Khi tạo process con, nên truyền allowlist environment tối thiểu thay vì sao chép toàn bộ environment một cách mặc định.

### 4.3. Process arguments cũng có rủi ro

Không nên truyền password hoặc token qua command-line arguments nếu nền tảng có thể hiển thị command line cho process inspection, monitoring hoặc audit. Dùng secret manager, file descriptor, protected file hoặc API phù hợp hơn tùy môi trường.

### 4.4. Khi nào environment variables vẫn phù hợp?

Environment variables có thể phù hợp cho cấu hình ít nhạy cảm, feature flags hoặc tham chiếu tới secret. Nếu buộc phải truyền secret qua environment:

- Giới hạn quyền đọc process.
- Không bật debug/config dump có chứa environment.
- Không truyền toàn bộ environment cho process con.
- Không ghi environment vào log hoặc support bundle.
- Hạn chế thời gian sống và rotate credential.
- Kiểm tra cơ chế crash reporting của nền tảng.

## 5. Các cách cấp secret cho process

Không có một cơ chế duy nhất phù hợp mọi hệ thống. Hãy chọn dựa trên threat model, OS, cách triển khai và vòng đời credential.

| Cách cấp | Ưu điểm | Rủi ro/điểm cần kiểm soát |
|---|---|---|
| Environment variable | Đơn giản, tích hợp tốt với nhiều deployment | Có thể bị kế thừa, process inspection hoặc diagnostic tooling đọc |
| Protected file/volume | Có thể giới hạn bằng filesystem permission và mount | Cần bảo vệ file, backup, snapshot, symlink và quyền mount |
| File descriptor/pipe | Có thể truyền trực tiếp mà không đặt giá trị vào argv | Cần kiểm soát process nhận, inheritance và lifecycle của descriptor |
| Secret manager API | Có audit, policy, rotation và identity-based access | Thêm dependency, authentication và availability requirement |
| Hardware-backed key store | Có thể giữ private key không xuất ra dưới dạng plaintext | Phụ thuộc thiết bị, provider và API; thao tác vẫn có thể bị lạm dụng |

### 5.1. Ưu tiên identity thay cho secret dùng chung

Nếu nền tảng hỗ trợ workload identity, service account hoặc machine identity, process có thể xin credential ngắn hạn theo danh tính của nó. Cách này giảm nhu cầu phân phối một password tĩnh cho nhiều instance.

### 5.2. Secret ngắn hạn và rotation

Credential ngắn hạn giúp giảm thời gian hữu dụng nếu bị lộ. Cần xác định:

- Thời hạn token.
- Cách refresh.
- Thời gian overlap giữa credential cũ và mới.
- Cách revoke khi nghi ngờ compromise.
- Hành vi khi secret manager tạm thời unavailable.

### 5.3. Secret manager cũng cần được bảo vệ

Secret manager không loại bỏ rủi ro. Quyền truy cập, audit log, master key, backup và control plane của nó đều là tài sản nhạy cảm. Một workload chỉ nên đọc đúng secret cần thiết, trong đúng namespace và thời gian cần dùng.

## 6. Dữ liệu nhạy cảm trong process memory

Trong lúc thực thi, dữ liệu có thể nằm ở nhiều vùng:

- Stack của thread.
- Heap và object được runtime quản lý.
- Register CPU và spill area.
- Thread-local storage.
- Buffer đọc/ghi, network buffer và serialization buffer.
- Cache, object pool và memory-mapped region.
- Native library hoặc runtime internal structure.

Không phải mọi dữ liệu đều nằm ở heap. Chỉ kiểm tra một vùng memory không đủ để kết luận secret không còn tồn tại.

### 6.1. Bản sao ngoài dự kiến

Một secret có thể bị copy khi:

- Chuyển từ byte buffer sang string.
- Nối chuỗi hoặc format thông điệp.
- Serialize request.
- Tạo exception chứa input.
- Ghi log hoặc trace attribute.
- Chuyển dữ liệu qua FFI hoặc IPC.
- Runtime di chuyển object trong quá trình garbage collection.

Thiết kế nên giảm số lần chuyển representation và tránh tạo bản sao không cần thiết.

### 6.2. Lifetime

Secret nên chỉ tồn tại trong memory lâu đủ để hoàn thành operation. Ví dụ, sau khi ký request, không cần giữ private key bytes trong object sống lâu nếu có thể dùng key handle hoặc provider.

Tuy vậy, thời điểm object không còn được tham chiếu không đồng nghĩa byte đã bị xóa khỏi memory. Runtime có thể tái sử dụng vùng nhớ sau đó.

### 6.3. Managed runtime và garbage collection

Trong runtime có garbage collection:

- Object có thể được di chuyển hoặc sao chép trong quá trình GC.
- String có thể immutable và không hỗ trợ xóa nội dung tại chỗ.
- Nhiều bản sao có thể tồn tại do concatenation, slicing hoặc encoding conversion.
- Thời điểm thu hồi object không được bảo đảm chính xác.

Do đó, việc gán biến về null hoặc để object ra khỏi scope không chứng minh secret đã bị xóa khỏi mọi bản sao memory.

### 6.4. Native memory và FFI

Khi dữ liệu đi qua FFI, cần xác định:

- Bên nào cấp phát và giải phóng buffer.
- Buffer có bị copy sang runtime khác không.
- Lifetime của pointer.
- Có log hoặc crash dump ở cả hai process/module không.
- Cơ chế xóa an toàn có áp dụng cho vùng memory đó không.

Một wrapper an toàn ở tầng API vẫn có thể tạo bản sao nhạy cảm trong native buffer.

## 7. Giảm thời gian tồn tại và xóa dữ liệu trong memory

Mục tiêu là giảm số bản sao, giới hạn phạm vi truy cập và xóa dữ liệu khi không còn cần thiết.

### 7.1. Các biện pháp thiết kế

- Dùng secret handle hoặc cryptographic provider thay vì đọc private key bytes nếu có thể.
- Dùng buffer có lifetime ngắn và phạm vi nhỏ.
- Tránh đưa secret vào object global, singleton hoặc cache dùng chung.
- Tránh log/format secret để debug.
- Tách quyền truy cập secret khỏi phần code không cần nó.
- Giải phóng buffer ngay sau operation khi semantics cho phép.

### 7.2. Secure zeroization

Một số thư viện/OS cung cấp API xóa bộ nhớ được thiết kế để tránh compiler tối ưu bỏ thao tác xóa. Ghi đè bằng một phép gán hoặc hàm memory clear thông thường có thể bị tối ưu hóa hoặc không xóa các bản sao khác.

Khi cần zeroization:

- Dùng API được nền tảng/thư viện mật mã khuyến nghị.
- Kiểm tra semantics và giới hạn của API.
- Hạn chế copy trước khi xóa.
- Không giả định xóa một buffer sẽ xóa mọi representation.

Zeroization là biện pháp giảm rủi ro, không phải chứng minh tuyệt đối rằng không còn dấu vết ở mọi cache, register, swap hoặc dump.

### 7.3. Page locking không phải giải pháp toàn diện

Một số OS cho phép khóa page trong RAM để giảm khả năng bị swap. Cơ chế này có yêu cầu quyền và giới hạn tài nguyên; nó không tự ngăn core dump, process inspection, memory disclosure hoặc copy sang buffer khác. Chỉ dùng khi threat model và nền tảng yêu cầu, đồng thời đánh giá tác động hệ thống.

## 8. Swap, page file, snapshot và bản sao ngoài RAM

Memory của process có thể được ghi ra thiết bị lưu trữ do paging, hibernation, VM snapshot hoặc cơ chế chẩn đoán. Điều này tạo thêm nơi dữ liệu nhạy cảm có thể tồn tại.

### 8.1. Swap/page file

OS có thể đưa một số page memory ra swap/page file. Nếu secret từng nằm trong page đó, dữ liệu có thể còn tồn tại trên thiết bị lưu trữ sau khi process kết thúc, tùy cơ chế và nền tảng.

Các biện pháp có thể gồm:

- Mã hóa thiết bị hoặc vùng swap theo policy.
- Giới hạn quyền truy cập và bảo vệ key mã hóa.
- Tắt hoặc hạn chế swap khi threat model yêu cầu và capacity cho phép.
- Kiểm soát hibernation và snapshot.

Tắt swap có thể ảnh hưởng khả năng vận hành và không thay thế các biện pháp memory hygiene.

### 8.2. VM/container snapshot

Snapshot có thể chứa memory state, disk state và cấu hình runtime. Nếu snapshot được tạo khi process đang giữ credential, snapshot cần được bảo vệ như một bản sao của secret.

### 8.3. Disk encryption không thay thế access control

Mã hóa ổ đĩa bảo vệ dữ liệu khi thiết bị hoặc volume không được mở khóa. Khi hệ thống đang chạy và volume đã mount, process có quyền vẫn có thể đọc dữ liệu. Cần kết hợp encryption với permission, identity, audit và retention.

## 9. Log là một kênh rò rỉ dữ liệu

Log được tạo để vận hành và điều tra. Nhưng log thường được tập trung, nhân bản, tìm kiếm và lưu lâu hơn vòng đời request. Vì vậy, log có thể trở thành nơi tập trung dữ liệu nhạy cảm.

Các trường dễ làm lộ dữ liệu:

- Request/response body.
- Authorization header, cookie và query string.
- Password hoặc token trong exception.
- SQL query chứa literal nhạy cảm.
- File path có username hoặc tenant identifier.
- Email, phone, address và dữ liệu cá nhân.
- Environment/config dump.
- Debug log của HTTP client, database driver hoặc SDK.

### 9.1. Không log raw request theo mặc định

Một request có thể chứa nhiều field không cần thiết cho chẩn đoán. Thay vì log toàn bộ payload, nên log metadata cần thiết như operation, status, payload size, correlation ID và error category.

### 9.2. Log lỗi cũng có thể chứa secret

Exception message có thể chứa URL, header, SQL, input hoặc cấu hình. Log stack trace có thể hữu ích nhưng không bảo đảm an toàn nếu message hoặc attached context chứa dữ liệu nhạy cảm.

### 9.3. Debug mode cần được kiểm soát

Debug logging thường ghi nhiều chi tiết hơn. Không nên bật lâu dài ở production mà không đánh giá dữ liệu phát sinh, quyền truy cập và thời gian lưu. Khi cần bật tạm thời, hãy giới hạn service, thời gian, phạm vi và field được ghi.

## 10. Logging theo allowlist và redaction

Một thiết kế logging an toàn nên ưu tiên **allowlist**: chỉ ghi những field đã được xác định là cần thiết và được phép. Redaction là lớp bổ sung để che hoặc loại bỏ dữ liệu nhạy cảm nếu nó xuất hiện.

### 10.1. Allowlist tốt hơn chỉ dựa vào blacklist

Blacklist thường tìm một số key như `password` hoặc `token`. Nó có thể bỏ sót:

- Tên field tùy biến.
- Token nằm trong URL.
- Secret nằm trong nested object.
- Credential được mã hóa hoặc đặt tên khác.
- Dữ liệu nhạy cảm trong exception text.

Allowlist giúp giới hạn dữ liệu từ đầu. Blacklist/redaction vẫn hữu ích như lớp phòng vệ bổ sung.

### 10.2. Ví dụ log an toàn hơn

~~~json
{
  "timestamp": "2026-12-03T10:15:00Z",
  "service": "billing-api",
  "operation": "authorize_payment",
  "request_id": "req-7f31",
  "tenant_ref": "tenant-42",
  "outcome": "rejected",
  "error_code": "UPSTREAM_TIMEOUT",
  "duration_ms": 1200
}
~~~

Ví dụ chỉ chứa metadata giả định, không chứa payment payload, token hoặc thông tin thẻ. Identifier vẫn có thể nhạy cảm trong một số bối cảnh; cần áp dụng chính sách phù hợp.

### 10.3. Redaction phải xảy ra trước khi dữ liệu rời process

Nếu log agent nhận raw payload rồi mới redact ở hệ thống tập trung, dữ liệu đã có thể đi qua buffer, queue hoặc file trung gian. Nên lọc ngay tại điểm tạo log và tiếp tục kiểm soát ở collector/storage.

### 10.4. Redaction cần kiểm thử

Redaction có thể lỗi khi schema thay đổi hoặc secret xuất hiện ở nested field. Nên dùng synthetic secret canary trong test để xác minh nó không xuất hiện ở output log, trace, error report hoặc support bundle.

## 11. Trace, metric và error report

Không chỉ log mới có thể làm lộ dữ liệu.

### 11.1. Distributed trace

Span attribute có thể vô tình chứa:

- URL đầy đủ với query secret.
- HTTP header.
- User input.
- Database statement.
- Exception message.
- Tên người dùng hoặc email.

Chỉ thêm attribute cần thiết, tránh raw payload và kiểm soát exporter cũng như backend lưu trace.

### 11.2. Metric label

Metric label thường được lưu lâu và nhân bản rộng. Không nên đưa token, email, user ID hoặc dữ liệu có cardinality cao vào label. Điều này vừa tạo rủi ro riêng tư vừa làm tăng chi phí/time-series cardinality.

### 11.3. Error reporting và crash telemetry

SDK báo lỗi có thể thu thập stack trace, request metadata, breadcrumb, environment và một phần memory/context. Cần xem chính xác loại dữ liệu nào được gửi, ai nhận, vùng lưu ở đâu và có cơ chế lọc trước upload không.

### 11.4. URL và header

Token trong query string có thể xuất hiện trong proxy log, browser history, access log và trace. Nếu có thể, dùng header hoặc cơ chế credential phù hợp, đồng thời cấu hình log để loại bỏ authorization/cookie và query parameter nhạy cảm.

## 12. Core dump và process dump

**Core dump** là bản ghi trạng thái process tại một thời điểm, thường được tạo khi process gặp lỗi nghiêm trọng hoặc theo yêu cầu chẩn đoán. Nội dung phụ thuộc OS, cấu hình và loại dump, nhưng có thể gồm:

- Memory mapping hoặc một phần memory của process.
- Stack của các thread.
- Register và trạng thái thread.
- Thông tin signal/exception.
- Metadata về process và module đã nạp.

Nếu process đang giữ token, password, private key hoặc dữ liệu cá nhân, các giá trị đó có thể xuất hiện trong dump.

### 12.1. Core dump hữu ích nhưng nhạy cảm

Dump giúp phân tích crash, deadlock hoặc memory corruption. Tuy nhiên, người có dump có thể đọc nhiều dữ liệu hơn những gì log bình thường hiển thị. Hãy xem dump như một artifact nhạy cảm, có thể tương đương bản sao memory của process.

### 12.2. Kiểm soát tạo dump

Cần xác định:

- Process nào được phép tạo dump?
- Dump được ghi vào đâu?
- File permission và owner là gì?
- Có được upload tự động không?
- Có loại trừ vùng memory nhạy cảm được không?
- Ai có quyền tải và phân tích?
- Dump được giữ bao lâu và xóa thế nào?

### 12.3. Dump filtering

Một số OS hoặc runtime hỗ trợ loại trừ mapping/vùng memory hoặc tạo dump có chọn lọc. Đây là biện pháp giảm phạm vi, nhưng cần kiểm thử vì loại trừ quá rộng có thể làm mất dữ liệu cần chẩn đoán; loại trừ quá hẹp có thể vẫn để lọt secret.

### 12.4. Dump không phải log

Log thường là bản ghi sự kiện được chọn lọc. Core dump là snapshot trạng thái process với mức chi tiết lớn hơn nhiều. Không nên cấp cùng quyền truy cập hoặc thời gian lưu giữ cho hai loại artifact.

## 13. Heap dump, runtime dump và snapshot

Một số runtime có công cụ tạo heap dump, object snapshot, thread dump hoặc diagnostic snapshot.

- **Heap dump:** biểu diễn object và quan hệ tham chiếu trong heap theo khả năng của runtime.
- **Thread dump:** stack/state của thread hoặc task tại thời điểm thu thập.
- **Runtime snapshot:** trạng thái nội bộ do runtime/tooling ghi lại.
- **VM snapshot:** trạng thái máy ảo có thể bao gồm disk và memory.

### 13.1. Heap dump có thể chứa nội dung object

Nếu object chứa token, password hoặc dữ liệu cá nhân còn reachable, heap dump có thể chứa giá trị đó. Một số công cụ có thể lọc hoặc ẩn field, nhưng không nên giả định điều đó được bật mặc định.

### 13.2. Thread dump vẫn có thể nhạy cảm

Thread dump thường tập trung vào stack và trạng thái thread, nhưng stack frame hoặc diagnostic context có thể chứa argument, local value hoặc chuỗi liên quan tùy runtime/công cụ.

### 13.3. Snapshot và support bundle

Support bundle có thể gom log, config, environment, process metadata, heap dump và file tạm. Trước khi gửi cho nhà cung cấp hoặc bên thứ ba, cần kiểm tra nội dung, loại bỏ secret, xác định người nhận và dùng kênh truyền được bảo vệ.

## 14. Symbol, debug information và dữ liệu chẩn đoán

Debug symbol thường giúp ánh xạ địa chỉ máy sang function/source line. Nó không nhất thiết chứa secret runtime, nhưng có thể tiết lộ cấu trúc nội bộ, tên module, đường dẫn build hoặc thông tin source.

### 14.1. Phân biệt symbol với memory dump

- Debug symbol giúp giải mã stack và vị trí code.
- Core/heap dump chứa trạng thái process hoặc object.
- Crash report có thể kết hợp stack, metadata và một phần dữ liệu runtime.

Không nên đánh đồng ba artifact này; mỗi loại có rủi ro và quyền truy cập khác nhau.

### 14.2. Bảo vệ artifact build

Giữ symbol/debug artifact trong kho có quyền kiểm soát và liên kết chính xác với binary release. Tránh đưa source path nội bộ hoặc symbol không cần thiết vào nơi công khai nếu có yêu cầu bảo mật sản phẩm.

### 14.3. Debug data không nên mang credential

Không nhúng secret vào build metadata, compiler define, source map, crash annotation hoặc custom debug string. Nếu một tool yêu cầu cấu hình để tái hiện lỗi, dùng dữ liệu giả hoặc credential có scope thấp và thời hạn ngắn.

## 15. Process isolation và quyền truy cập

Giảm khả năng đọc dữ liệu nhạy cảm bằng cách giới hạn process nào có thể quan sát process khác.

### 15.1. Least privilege

- Chạy service bằng identity riêng.
- Chỉ cấp quyền filesystem/network cần thiết.
- Không chạy mọi process bằng administrator/root nếu không cần.
- Giới hạn quyền đọc process metadata và dump.
- Tách quyền vận hành, quyền deploy và quyền đọc dữ liệu chẩn đoán.

### 15.2. Isolation giữa workload

OS/container/VM có thể cung cấp các ranh giới cô lập khác nhau. Cần hiểu:

- Process chạy cùng user có thể đọc gì?
- Container chia sẻ kernel và namespace nào?
- Host administrator có thể thu thập memory/dump không?
- Agent giám sát có quyền đọc environment hoặc process memory không?
- Plugin hoặc subprocess có được thừa hưởng secret không?

Container không tự bảo đảm bí mật với host administrator hoặc agent có quyền cao.

### 15.3. Debugger và ptrace-like access

Quyền attach debugger hoặc đọc memory process có thể cho phép truy cập dữ liệu nhạy cảm. Trong production, cần giới hạn ai được attach, ghi nhận hành động và dùng quy trình break-glass có audit.

### 15.4. Dump directory riêng

Dump nên được ghi vào vùng riêng với:

- Quyền truy cập hẹp.
- Owner/group rõ ràng.
- Không phục vụ trực tiếp qua web server.
- Không đồng bộ vào thư mục chia sẻ rộng.
- Encryption at rest nếu policy yêu cầu.
- Retention và deletion có kiểm soát.

## 16. Lưu giữ, mã hóa và chia sẻ log/dump

Một artifact nhạy cảm cần được quản lý từ lúc tạo tới khi xóa.

### 16.1. Access control

Áp dụng quyền tối thiểu theo vai trò:

- Developer có thể xem log đã lọc.
- SRE có thể xem metric/trace vận hành.
- Nhóm chẩn đoán được cấp quyền tạm thời với dump đã phê duyệt.
- Security/privacy team kiểm tra khi có sự cố.

Không nên cấp quyền đọc dump cho mọi người có quyền xem dashboard.

### 16.2. Encryption

Mã hóa khi truyền và khi lưu có thể giảm rủi ro khi kênh hoặc storage bị truy cập trái phép. Cần bảo vệ key mã hóa và giới hạn quyền giải mã. Encryption không ngăn người đã được cấp quyền đọc nội dung sau khi giải mã.

### 16.3. Retention

Quy định thời gian lưu theo mục đích:

- Log vận hành có retention theo nhu cầu điều tra.
- Trace có thể cần thời gian lưu ngắn hơn hoặc sampling.
- Core/heap dump thường cần retention rất ngắn và quyền hạn hẹp.
- Support bundle cần xóa sau khi hoàn tất hỗ trợ nếu không có lý do lưu tiếp.

### 16.4. Secure deletion và bản sao

Xóa file gốc không đồng nghĩa mọi bản sao đã biến mất. Cần xem backup, replica, object versioning, cache, snapshot và retention của nền tảng lưu trữ. Với storage mã hóa, hủy key theo quy trình có thể là một phần chiến lược xóa dữ liệu.

### 16.5. Chia sẻ cho bên thứ ba

Trước khi gửi dump/log:

1. Xác định mục đích và người nhận.
2. Kiểm tra loại dữ liệu có thể chứa.
3. Redact hoặc tạo bản đã lọc nếu đủ cho chẩn đoán.
4. Dùng kênh upload được phê duyệt.
5. Đặt thời hạn truy cập và retention.
6. Ghi nhận ai đã gửi, ai đã tải và khi nào xóa.

## 17. Secret rotation và xử lý khi nghi ngờ lộ

Nếu secret xuất hiện trong log hoặc dump, cần giả định nó có thể đã được đọc bởi mọi thành phần có quyền truy cập artifact đó.

### 17.1. Các bước phản ứng

1. Xác định loại secret, scope quyền và thời điểm có thể bị lộ.
2. Revoke hoặc rotate credential theo mức độ khẩn cấp.
3. Chặn hoặc thu hồi quyền truy cập artifact.
4. Dừng việc upload/replicate thêm nếu đang diễn ra.
5. Xác định các bản sao: log store, trace backend, dump directory, backup, support bundle.
6. Xóa hoặc hạn chế bản sao theo chính sách và nghĩa vụ lưu giữ.
7. Kiểm tra audit/access log để xác định ai có thể đã truy cập.
8. Sửa nguồn rò rỉ và kiểm thử lại.
9. Ghi nhận incident, quyết định và phạm vi ảnh hưởng.

### 17.2. Rotate trước hay xóa trước?

Nếu credential còn hiệu lực và có khả năng bị lộ, revoke/rotate thường cần được ưu tiên để giảm khả năng bị lạm dụng. Việc xóa artifact vẫn quan trọng nhưng không thể đảm bảo người khác chưa sao chép nó.

### 17.3. Không xóa bằng chứng tùy tiện

Trong một incident, cần phối hợp yêu cầu bảo toàn bằng chứng với yêu cầu giảm lộ dữ liệu. Artifact có thể được chuyển vào kho forensic hạn chế quyền, mã hóa và audit trước khi xóa các bản sao vận hành không cần thiết.

## 18. Thiết kế logging và dump an toàn theo mặc định

Một hệ thống tốt không phụ thuộc vào việc mọi developer luôn nhớ tránh log secret. Nên đưa bảo vệ vào cơ chế mặc định.

### 18.1. Logging policy

- Chỉ log field được allowlist.
- Có schema cho event và phân loại field.
- Tự động loại bỏ authorization, cookie, password và key material.
- Không log raw body trừ khi có mục đích và phê duyệt cụ thể.
- Redact URL query và exception context.
- Không đặt PII/secret vào metric labels.
- Có test cho logger, SDK và collector.

### 18.2. Dump policy

- Xác định process nào được phép tạo dump.
- Mặc định giới hạn hoặc vô hiệu hóa dump chứa memory nhạy cảm khi phù hợp.
- Nếu cần dump, ghi vào vùng bảo vệ và có retention ngắn.
- Có quy trình phê duyệt tải/chia sẻ.
- Kiểm tra filtering và encryption.
- Không tự động upload toàn bộ dump tới dịch vụ ngoài khi chưa đánh giá dữ liệu.

### 18.3. Diagnostic mode có thời hạn

Nếu cần bật chế độ chẩn đoán chi tiết:

- Giới hạn service/instance.
- Giới hạn khoảng thời gian.
- Chọn đúng loại dữ liệu.
- Có người chịu trách nhiệm tắt.
- Theo dõi dung lượng và quyền truy cập.
- Tự động hết hiệu lực khi hết thời hạn nếu nền tảng hỗ trợ.

## 19. Kiểm thử và xác minh không rò rỉ

Kiểm thử bảo mật cần xác nhận dữ liệu nhạy cảm không xuất hiện trong những kênh không được phép.

### 19.1. Synthetic secret canary

Tạo một chuỗi giả lập có định dạng dễ nhận diện, không dùng credential thật. Đưa nó qua các đường xử lý cần kiểm tra, rồi tìm trong:

- Application log.
- Access log và proxy log.
- Trace/span attribute.
- Error report.
- Process environment snapshot.
- Core/heap dump trong môi trường kiểm thử.
- Support bundle.

Nếu canary xuất hiện ở nơi không được phép, kiểm tra thành phần tạo, truyền hoặc thu thập dữ liệu.

### 19.2. Test process environment

Kiểm tra:

- Process con chỉ nhận environment cần thiết.
- Diagnostic output không dump toàn bộ environment.
- Script khởi động không echo secret.
- Crash collector không tự động thu thập environment ngoài policy.

### 19.3. Test memory và dump

Trong môi trường test được kiểm soát, xác minh:

- Secret không bị giữ trong object global lâu hơn cần thiết.
- Buffer được giải phóng/xóa theo cơ chế đã chọn.
- Dump filtering có hiệu lực.
- Quyền đọc dump bị giới hạn.
- Artifact bị xóa theo retention.

Không nên tạo hoặc phân tích dump chứa credential production để kiểm thử.

### 19.4. Test redaction ở nhiều lớp

Kiểm tra cả logger, HTTP client, database driver, tracing SDK, reverse proxy và collector. Redaction ở một lớp không bảo đảm dữ liệu sẽ được lọc ở tất cả các đường khác.

## 20. Ví dụ tổng hợp: API dùng token để gọi dịch vụ thanh toán

Một service nhận request thanh toán, lấy access token từ secret provider, gọi API đối tác và ghi log kết quả.

### 20.1. Đường đi của dữ liệu

~~~mermaid
flowchart TD
    A["Workload identity"] --> B["Secret provider"]
    B --> C["Short-lived access token"]
    C --> D["Request authorization header"]
    D --> E["Payment provider"]
    E --> F["Response status"]
    F --> G["Allowlisted structured log"]
    C --> H["Process memory"]
    H --> I["Potential diagnostic dump"]
~~~

### 20.2. Thiết kế bảo vệ

- Process xác thực bằng workload identity và chỉ xin scope cần thiết.
- Token có thời hạn ngắn, không truyền qua command-line arguments.
- Token không được ghi vào application log, proxy log hoặc trace.
- HTTP client chỉ ghi method, endpoint alias, status và duration.
- Header authorization bị loại khỏi access log.
- Process con không nhận token nếu không cần.
- Core/heap dump được hạn chế và lưu trong vùng chẩn đoán có quyền hẹp.
- Secret provider có audit và quy trình revoke/rotation.

### 20.3. Khi request thất bại

Log có thể ghi:

~~~json
{
  "service": "payment-api",
  "operation": "authorize",
  "request_id": "req-demo-81",
  "provider": "payment-provider-a",
  "outcome": "failed",
  "error_code": "UPSTREAM_TIMEOUT",
  "duration_ms": 1800
}
~~~

Log không cần ghi token, authorization header, số thẻ hoặc raw request body để giải thích timeout. Nếu cần điều tra sâu, có thể dùng request ID để liên kết với trace đã lọc.

### 20.4. Khi token bị lộ vào dump

Nếu dump được tạo khi token còn trong memory:

1. Revoke/rotate token hoặc credential gốc.
2. Hạn chế quyền truy cập dump.
3. Xác định dump đã được copy/upload tới đâu.
4. Xóa hoặc chuyển các bản sao theo incident policy.
5. Kiểm tra ai đã truy cập artifact.
6. Sửa cơ chế dump/logging và chạy lại canary test.

## 21. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Secret chỉ cần bảo vệ trong database.” | Secret có thể xuất hiện trong environment, memory, log, trace và dump. |
| “Environment variable luôn an toàn hơn file.” | Mức an toàn phụ thuộc quyền process, inheritance, diagnostics và cách triển khai. |
| “Process arguments và environment giống nhau.” | Cả hai có rủi ro khác nhau; command line có thể bị hiển thị qua process inspection, environment có thể bị đọc qua giao diện process phù hợp. |
| “Process con không nhận secret của process cha.” | Environment thường được kế thừa nếu không lọc khi tạo process. |
| “Gán biến về null xóa secret khỏi memory.” | Nó chỉ thay đổi tham chiếu; bản sao byte có thể còn ở vùng khác. |
| “Garbage collector xóa object ngay khi hết dùng.” | Thời điểm thu hồi không xác định và không bảo đảm zeroization. |
| “Zeroization một buffer xóa mọi bản sao.” | Copy, register, cache, swap và dump có thể còn dấu vết. |
| “Page locking ngăn mọi cách đọc memory.” | Nó không ngăn debugger, dump hoặc copy sang vùng khác. |
| “Log chỉ chứa thông tin vận hành.” | Exception, URL, header và payload có thể chứa secret/PII. |
| “Redact ở backend là đủ.” | Dữ liệu đã có thể đi qua file, queue hoặc collector trước khi tới backend. |
| “Metric label không nhạy cảm.” | Label có thể chứa PII/identifier và được lưu, nhân bản rộng. |
| “Core dump chỉ chứa stack trace.” | Dump có thể chứa memory và trạng thái process rộng hơn nhiều. |
| “Heap dump an toàn vì chỉ dành cho developer.” | Object trong heap có thể chứa credential và dữ liệu cá nhân. |
| “Mã hóa ổ đĩa bảo vệ mọi dữ liệu đang chạy.” | Khi volume đã mở khóa, process có quyền vẫn có thể đọc dữ liệu. |
| “Xóa file dump là xóa mọi bản sao.” | Backup, replica, snapshot và support bundle có thể còn tồn tại. |
| “Token bị lộ thì chỉ cần xóa log.” | Cần revoke/rotate credential và điều tra mọi bản sao có thể đã bị truy cập. |

## 22. Ghi nhớ và áp dụng

Khi thiết kế hoặc vận hành một chương trình có dữ liệu nhạy cảm, hãy kiểm tra:

1. **Classification:** Dữ liệu nào là public, internal, sensitive hoặc secret? Hậu quả nếu lộ là gì?
2. **Source:** Secret đến từ đâu? Có dùng workload identity hoặc credential ngắn hạn được không?
3. **Environment:** Có đưa secret vào environment/argv không? Process con và diagnostic tool nhận được gì?
4. **Memory:** Secret nằm ở buffer/object nào, có bao nhiêu bản sao và lifetime bao lâu?
5. **Zeroization:** Có API xóa an toàn phù hợp không? Những bản sao ngoài buffer chính được xử lý thế nào?
6. **Logging:** Event nào được allowlist? Header, URL, exception và payload đã được lọc trước khi rời process chưa?
7. **Telemetry:** Trace, metric label, crash report và SDK có thu thập dữ liệu nhạy cảm không?
8. **Dump:** Process nào có thể tạo dump, dump được lưu ở đâu, ai đọc và giữ bao lâu?
9. **Isolation:** Identity, permission, debugger access, container boundary và process inheritance có được giới hạn?
10. **Retention:** Log/dump/backup được mã hóa, audit và xóa theo thời hạn nào?
11. **Incident:** Khi secret bị lộ, ai revoke, truy tìm bản sao và xử lý bằng chứng?
12. **Verification:** Synthetic canary đã được kiểm tra qua log, trace, environment và dump chưa?

**Environment** có thể làm lộ secret qua process configuration và inheritance. **Memory** cần được bảo vệ bằng cách giảm bản sao, giới hạn lifetime và kiểm soát quyền truy cập. **Log/telemetry** cần allowlist và redaction trước khi dữ liệu rời process. **Core/heap dump** phải được xem như artifact nhạy cảm vì có thể chứa trạng thái runtime rộng hơn nhiều so với log.

Trong **RUNTIME_FUNDAMENTALS**, bảo mật và cô lập không dừng ở việc kiểm soát đầu vào hoặc lưu trữ dữ liệu chính. Runtime còn tạo ra các bản sao tạm thời và kênh chẩn đoán để hỗ trợ vận hành. Quản lý đúng environment, memory, log và dump giúp giảm khả năng secret bị phát tán, giới hạn hậu quả khi có sự cố và giữ cho việc debug vẫn có thể thực hiện trong phạm vi được kiểm soát — độc lập với ngôn ngữ lập trình.
