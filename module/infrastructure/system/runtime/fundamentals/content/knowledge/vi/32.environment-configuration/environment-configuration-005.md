# Thư mục làm việc, thư mục tạm và đường dẫn tìm tài nguyên

Một chương trình có thể chạy tốt trên máy phát triển nhưng không tìm thấy file cấu hình, template, certificate hoặc dữ liệu khi được khởi chạy từ service manager, container hay một thư mục khác. Một nguyên nhân phổ biến là chương trình dựa vào đường dẫn tương đối mà không xác định rõ thư mục gốc. Tương tự, một tác vụ có thể ghi được file tạm trên máy cá nhân nhưng thất bại trong môi trường triển khai vì thư mục tạm không tồn tại, không có quyền ghi hoặc đã hết quota.

Runtime sử dụng nhiều loại đường dẫn với mục đích khác nhau: **working directory** xác định ngữ cảnh của đường dẫn tương đối; **temporary directory** là nơi giữ dữ liệu trung gian có vòng đời ngắn; **resource search path** quy định nơi tìm module, thư viện, cấu hình hoặc tài nguyên. Nếu không phân biệt các khái niệm này, chương trình dễ phụ thuộc vào cách khởi chạy, thứ tự tìm kiếm hoặc cấu trúc filesystem tình cờ của một máy.

Trong module **RUNTIME_FUNDAMENTALS**, bài này giải thích cấu hình môi trường ở cấp chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. API và quy tắc đường dẫn cụ thể có thể khác theo hệ điều hành, runtime và môi trường triển khai; các nguyên tắc về ngữ cảnh, quyền, thứ tự tìm kiếm và vòng đời vẫn có giá trị rộng rãi.

## 1. Đường dẫn trong runtime

### 1.1. Path là gì?

**Path** (đường dẫn) là cách định danh vị trí của một file, thư mục hoặc tài nguyên trong một namespace. Path có thể:

- Chỉ đến một file hoặc thư mục trên filesystem.
- Chỉ đến tài nguyên trong package hoặc archive.
- Chỉ đến module trong một runtime loader.
- Chỉ đến tài nguyên được cung cấp qua virtual filesystem.
- Là địa chỉ logic được một ứng dụng ánh xạ sang nguồn dữ liệu khác.

Không phải mọi resource path đều là filesystem path. Một runtime có thể tìm class, module, plugin hoặc resource trong package, archive, cache hay provider riêng.

### 1.2. Absolute path và relative path

- **Absolute path** định danh vị trí từ một gốc được xác định bởi hệ thống hoặc namespace.
- **Relative path** được diễn giải dựa trên một ngữ cảnh hiện tại, thường là working directory hoặc một base path do ứng dụng chọn.

Ví dụ khái niệm:

~~~text
Working directory:
  /srv/app

Relative path:
  config/settings.json

Resolved path:
  /srv/app/config/settings.json
~~~

Kết quả chỉ đúng nếu base path thực sự là /srv/app. Nếu process được khởi chạy từ /tmp, cùng relative path có thể trỏ đến vị trí khác.

### 1.3. Đường dẫn không phải định danh tài nguyên bền vững

Một path có thể thay đổi khi:

- Ứng dụng được cài sang thư mục khác.
- Container mount volume ở vị trí khác.
- Symlink được thay đổi.
- Current working directory thay đổi.
- Package được cập nhật hoặc giải nén lại.
- Resource được chuyển sang provider khác.

Nếu cần định danh lâu dài, nên dùng ID, URI hoặc metadata ổn định phù hợp với hệ thống thay vì lưu một absolute path phụ thuộc máy.

### 1.4. Path có ngữ nghĩa theo nền tảng

Hệ điều hành có thể khác nhau về:

- Dấu phân cách thư mục.
- Quy tắc root và drive.
- Case sensitivity.
- Ký tự hợp lệ trong tên.
- Unicode normalization và encoding.
- Symlink, junction hoặc mount point.
- Quyền truy cập và semantics của rename/delete.

Không nên tự ghép path bằng cách nối chuỗi tùy tiện. Hãy dùng path API của runtime hoặc nền tảng để ghép, chuẩn hóa và kiểm tra đường dẫn.

## 2. Working directory

### 2.1. Working directory là gì?

**Current working directory (CWD)** là thư mục làm việc hiện tại mà process dùng làm base khi diễn giải nhiều đường dẫn tương đối của filesystem API.

Nếu ứng dụng mở một file bằng relative path, đường dẫn thường được giải quyết từ CWD của process tại thời điểm thao tác, trừ khi ứng dụng hoặc API chỉ định base khác.

### 2.2. CWD thường được kế thừa khi khởi chạy

Khi một process được tạo, nó thường bắt đầu với working directory được môi trường khởi chạy truyền vào hoặc kế thừa theo cơ chế của hệ điều hành.

Nguồn khởi chạy có thể là:

- Terminal hoặc shell.
- IDE hoặc debugger.
- Service manager.
- Scheduler.
- Container entrypoint.
- Test runner.
- Process cha tạo subprocess.

Hai cách khởi chạy cùng một executable có thể có CWD khác nhau. Vì vậy, một chương trình không nên giả định CWD luôn là thư mục chứa executable.

### 2.3. CWD khác executable directory

Đây là các khái niệm khác nhau:

| Khái niệm | Ý nghĩa |
|---|---|
| Working directory | Base mặc định cho nhiều relative filesystem path |
| Executable directory | Thư mục chứa file executable trên filesystem |
| Application/resource root | Thư mục hoặc provider được ứng dụng chọn làm gốc tài nguyên |
| Source directory | Thư mục mã nguồn trong môi trường phát triển |
| User data directory | Nơi lưu dữ liệu riêng của người dùng/ứng dụng |

Không có quy tắc phổ quát rằng các thư mục này phải trùng nhau. Khi triển khai, executable có thể nằm trong thư mục read-only, dữ liệu nằm ở volume khác và CWD là một thư mục vận hành riêng.

### 2.4. CWD có thể thay đổi

Một số runtime hoặc OS cho phép process thay đổi CWD. Nếu một thread thay đổi CWD trong khi thread khác đang mở file bằng relative path, kết quả có thể phụ thuộc thời điểm và gây race.

Trong ứng dụng đa luồng, cách an toàn thường là thiết lập CWD một lần lúc startup rồi giữ ổn định, hoặc tránh phụ thuộc CWD bằng cách resolve path từ base path tường minh.

### 2.5. Subprocess và working directory

Khi tạo subprocess, process cha có thể chọn working directory cho process con. Nếu không chỉ định, process con thường kế thừa CWD theo cơ chế nền tảng.

Một lệnh chạy đúng trong terminal có thể thất bại khi được gọi từ service vì subprocess kế thừa một CWD khác. Nên đặt working directory rõ ràng khi khởi chạy công cụ hoặc helper cần relative path.

### 2.6. CWD không nên là cấu hình ẩn

Nếu ứng dụng phụ thuộc một thư mục cụ thể, hãy đưa base path vào cấu hình hoặc xác định theo một quy tắc rõ ràng. Không dựa vào việc người vận hành chắc chắn sẽ chạy từ thư mục đúng.

## 3. Thiết kế base path cho ứng dụng

### 3.1. Chọn một gốc rõ ràng

Ứng dụng nên xác định các gốc cần thiết:

- Application root: nơi chứa thành phần triển khai bất biến.
- Resource root: nơi chứa template, schema, model hoặc asset.
- Config root: nơi đọc cấu hình.
- Data root: nơi lưu dữ liệu bền vững.
- Temp root: nơi lưu dữ liệu tạm.
- Log root: nơi lưu log nếu ứng dụng quản lý file log.

Không nhất thiết tất cả phải là thư mục con của executable. Trong môi trường container hoặc service, chúng có thể được mount từ các volume khác nhau.

### 3.2. Resolve một lần ở startup

Một pattern hữu ích là đọc cấu hình base path, kiểm tra quyền và resolve thành đường dẫn tuyệt đối trong startup. Các thành phần sau đó dùng path đã được resolve thay vì tự diễn giải relative path theo CWD tại từng nơi.

~~~text
Startup
  |
  +-- đọc environment/config
  +-- xác định resource root
  +-- xác định data root
  +-- xác định temp root
  +-- kiểm tra quyền và availability
  |
  v
Immutable path configuration
  |
  v
Runtime services
~~~

Điều này giúp các module dùng chung một quy tắc và tránh CWD thay đổi ngoài ý muốn.

### 3.3. Không hard-code path của máy phát triển

Các đường dẫn như thư mục người dùng cụ thể, ổ đĩa phát triển hoặc checkout repository không nên được giả định tồn tại trong production.

Đưa path có thể thay đổi vào cấu hình triển khai, environment variable hoặc platform API thích hợp. Giá trị mặc định cần an toàn và có tài liệu.

### 3.4. Phân biệt read-only và writable directory

Một số thư mục triển khai chỉ nên đọc:

- Executable và thư viện.
- Resource bất biến.
- Template/schema đã phát hành.

Những nơi cần ghi nên được cấu hình riêng:

- User data.
- Cache.
- Temporary files.
- Log.
- Runtime state.

Không cố ghi vào thư mục cài đặt nếu môi trường triển khai không cấp quyền hoặc nếu thư mục đó cần bất biến để bảo đảm integrity.

### 3.5. Path configuration có thể được kế thừa

Environment variable, command-line argument, config file hoặc host API có thể cung cấp base path. Cần định nghĩa precedence giữa các nguồn và cách xử lý khi giá trị mâu thuẫn.

Ví dụ một policy có thể là:

1. Giá trị command-line override dành cho vận hành.
2. Environment variable của deployment.
3. Config file được chỉ định rõ.
4. Default an toàn của ứng dụng.

Đây chỉ là ví dụ; ứng dụng cần công bố precedence thực tế và không để nhiều nguồn ghi đè ngầm.

## 4. Temporary directory

### 4.1. Thư mục tạm là gì?

**Temporary directory** là nơi lưu dữ liệu trung gian có vòng đời ngắn, chẳng hạn:

- Upload đang xử lý.
- File được giải nén trước khi kiểm tra.
- Output trung gian.
- Cache có thể tái tạo.
- Socket file hoặc IPC artifact tạm.
- File dùng để thay thế nguyên tử.
- Dữ liệu tạm trong quá trình export/import.

Temporary directory không mặc nhiên là nơi lưu trữ bền vững.

### 4.2. Nguồn xác định temp directory

Temp path có thể đến từ:

- OS API cung cấp thư mục tạm.
- Environment variable.
- Runtime configuration.
- Thư mục tạm riêng của ứng dụng.
- Volume tạm được container mount.

Ứng dụng nên dùng cơ chế được nền tảng khuyến nghị hoặc cấu hình triển khai rõ ràng, thay vì tự đoán một path cố định.

### 4.3. Temp directory có thể không tồn tại hoặc không ghi được

Trước khi dùng, cần xác định:

- Thư mục có tồn tại không?
- Process có quyền tạo file không?
- Filesystem có read-only không?
- Quota còn đủ không?
- Có giới hạn file size hoặc inode không?
- Volume có bị dọn khi instance thay thế không?

Tạo thư mục khi cần có thể hữu ích, nhưng cần kiểm tra quyền và xử lý trường hợp nhiều process cùng khởi tạo.

### 4.4. Temp data có thể bị xóa

Temp directory có thể được dọn bởi:

- Ứng dụng.
- OS cleanup service.
- Container runtime.
- Host reboot hoặc ephemeral volume replacement.
- Job định kỳ của hệ thống.

Không được giả định file tạm tồn tại qua restart hoặc luôn còn nguyên đến lần chạy sau.

### 4.5. Temp file lifecycle

~~~text
Create unique temp file
        |
        v
Write intermediate data
        |
        v
Flush/close as required
        |
        v
Consume or atomically publish
        |
        v
Delete temporary artifact
~~~

Nếu process crash giữa các bước, file tạm có thể còn sót. Ứng dụng cần quy tắc nhận diện và dọn file stale mà không xóa nhầm file của process khác đang hoạt động.

### 4.6. Tên file tạm phải tránh va chạm

Không dùng một tên cố định cho mọi request hoặc chỉ dựa vào timestamp có độ phân giải thấp. Nhiều process có thể tạo cùng lúc và ghi đè lẫn nhau.

Dùng API tạo file tạm an toàn của nền tảng hoặc cơ chế tạo tên khó đoán kết hợp thao tác tạo độc quyền (exclusive create). Không thực hiện pattern kiểm tra tên chưa tồn tại rồi mới tạo nếu hai bước không nguyên tử.

### 4.7. Quyền và dữ liệu nhạy cảm

Temp file có thể chứa upload, token, dữ liệu cá nhân hoặc nội dung giải mã. Cần:

- Quyền truy cập hạn chế theo user/process.
- Không đặt file nhạy cảm trong thư mục tạm dùng chung không an toàn.
- Tránh tên file dễ đoán nếu có nguy cơ bị chiếm trước.
- Không ghi secret vào tên path hoặc log.
- Xóa hoặc hết hạn dữ liệu theo retention policy.
- Cân nhắc mã hóa khi dữ liệu và threat model yêu cầu.

Xóa file không phải lúc nào cũng bảo đảm dữ liệu bị xóa vật lý khỏi thiết bị lưu trữ; cần hiểu semantics của filesystem, snapshot và storage layer.

### 4.8. Temp quota và disk pressure

Temp directory có thể nằm trên filesystem riêng hoặc cùng phân vùng với dữ liệu khác. Nhiều upload hoặc file trung gian lớn có thể làm đầy volume, hết inode hoặc vượt quota.

Nên đặt:

- Giới hạn kích thước mỗi file.
- Tổng quota tạm theo process/tenant.
- Số file đồng thời.
- TTL hoặc cleanup policy.
- Backpressure khi gần hết dung lượng.
- Metric theo dõi bytes và inode.

### 4.9. Atomic file replacement

Một pattern thường dùng là ghi vào file tạm trên cùng filesystem, flush theo yêu cầu durability, sau đó rename/replace sang tên đích theo semantics nền tảng. Cách này có thể giảm khả năng người đọc nhìn thấy file đích ở trạng thái ghi dở.

Tuy nhiên, atomic rename không đồng nghĩa dữ liệu đã bền vững qua mất điện. Durability có thể cần flush file và directory metadata theo contract của OS/filesystem.

## 5. Resource search path

### 5.1. Search path là gì?

**Resource search path** là danh sách vị trí hoặc provider mà runtime/ứng dụng lần lượt kiểm tra để tìm một tài nguyên theo tên hoặc định danh.

Tài nguyên có thể là:

- Shared library.
- Plugin hoặc module.
- Configuration file.
- Template, schema hoặc locale data.
- Model hoặc asset.
- Executable/helper tool.
- Runtime package hoặc class/module resource.

### 5.2. Search path có thứ tự

Nếu nhiều vị trí chứa cùng tên resource, thứ tự tìm kiếm quyết định resource nào được chọn.

~~~text
Lookup "settings.json"
        |
        v
1. Application config directory
        |
        v
2. Deployment override directory
        |
        v
3. Packaged default resources
        |
        v
Return first matching resource
~~~

Đây là ví dụ policy. Một runtime cụ thể có thể dùng thứ tự khác hoặc hợp nhất nhiều nguồn.

### 5.3. Precedence phải được tài liệu hóa

Nếu config override được tìm trước packaged default, người vận hành có thể thay đổi cấu hình mà không rebuild. Nhưng nếu một thư mục không tin cậy đứng trước thư mục ứng dụng, attacker có thể đặt file cùng tên để thay thế resource thật.

Thứ tự tìm kiếm là một phần của behavior và security boundary, không nên để thành kết quả ngẫu nhiên của môi trường.

### 5.4. Resource path khác library path

Loader của shared library có thể dùng search path riêng với resource loader của ứng dụng. Executable search path, plugin path, config path và data path cũng có thể độc lập.

Không nên giả định một biến môi trường hoặc một thư mục duy nhất kiểm soát tất cả loại resource.

### 5.5. First-match và merge semantics

Một resolver có thể:

- Chọn file đầu tiên khớp.
- Hợp nhất nhiều file theo thứ tự.
- Overlay cấu hình theo environment.
- Tìm trong package/archive rồi fallback ra filesystem.
- Dùng cache trước khi đọc nguồn.

Phải biết semantics cụ thể. Có trong search path không nói được resource sẽ được chọn hay hợp nhất thế nào.

### 5.6. Duplicate resource và shadowing

Nếu hai thư mục có cùng resource name, một resource có thể shadow resource còn lại. Điều này có thể là tính năng override có chủ ý hoặc là lỗi cấu hình/bảo mật.

Diagnostics nên ghi resource identity và nguồn thực tế đã được resolve, không chỉ ghi tên logic.

## 6. Đường dẫn tìm kiếm cho từng loại thành phần

### 6.1. Executable search path

Khi ứng dụng gọi một chương trình khác theo tên thay vì path tuyệt đối, hệ thống có thể tìm executable qua search path của môi trường. Nếu thứ tự hoặc nội dung search path thay đổi, một executable khác có thể được chạy.

Với thao tác nhạy cảm, nên chỉ định executable đáng tin cậy bằng path được cấu hình và xác minh, đồng thời truyền argument tách biệt thay vì ghép chuỗi command không an toàn.

### 6.2. Shared library search path

Dynamic loader tìm shared library theo quy tắc của OS, binary metadata, cấu hình loader và environment. Thứ tự tìm kiếm khác nhau theo nền tảng.

Không nên dựa vào một biến môi trường chung cho mọi OS. Cần tham khảo contract loader của target và kiểm tra library thực tế được nạp.

### 6.3. Plugin/module search path

Plugin manager có thể quét một hoặc nhiều thư mục. Mỗi plugin nên được kiểm tra:

- Nguồn và integrity.
- Format và architecture.
- ABI/API version.
- Dependency closure.
- Capability và quyền.
- Quy tắc initialization/unload.

Không tự động nạp mọi file có phần mở rộng phù hợp trong thư mục mà user không tin cậy có thể ghi.

### 6.4. Configuration search path

Cấu hình có thể đến từ command line, environment, file, secret provider hoặc remote config service. Cần định nghĩa precedence, merge behavior và cách validate.

Một cấu hình không tìm thấy có thể là lỗi startup nếu bắt buộc, hoặc dùng default nếu tùy chọn. Không nên âm thầm dùng default khi điều đó làm thay đổi bảo mật hoặc semantics nghiệp vụ.

### 6.5. Resource/package search

Resource có thể được đóng gói trong archive hoặc embedded trong binary. Khi đó, logical resource name được runtime ánh xạ sang package entry thay vì filesystem path.

Điều này giúp artifact tự chứa hơn, nhưng vẫn cần xử lý version, missing entry, integrity và resource size.

## 7. Chuẩn hóa và xác minh path

### 7.1. Join path bằng API phù hợp

Path separator và root semantics khác nhau theo nền tảng. Dùng path API để ghép thành phần thay vì nối chuỗi với dấu phân cách tùy tiện.

### 7.2. Normalize và canonicalize

- **Normalize** thường chuẩn hóa biểu diễn path, chẳng hạn xử lý separator hoặc thành phần thư mục hiện tại và thư mục cha.
- **Canonicalize/resolve** có thể xác định đường dẫn thực tế qua symlink, mount hoặc filesystem.

Hai thao tác không luôn tương đương. Chuỗi đã normalize chưa chắc xác định được file cuối cùng nếu có symlink hoặc mount point.

### 7.3. Thành phần thư mục hiện tại và thư mục cha

Path có thể chứa thành phần chỉ thư mục hiện tại hoặc thư mục cha. Khi kết hợp path do người dùng cung cấp với base directory, cần ngăn việc thoát khỏi vùng được phép nếu nghiệp vụ yêu cầu giới hạn thư mục.

Chỉ loại bỏ chuỗi traversal bằng replace đơn giản không đủ an toàn vì còn encoding, separator khác, symlink và race.

### 7.4. Symlink và path traversal

Một path nằm bên dưới thư mục cho phép ở dạng chuỗi có thể trỏ ra ngoài qua symlink. Nếu cần bảo đảm file nằm trong root tin cậy, phải kiểm tra theo semantics filesystem và tránh race giữa bước kiểm tra với bước mở file.

Các API mở file tương đối với directory handle hoặc cơ chế no-follow/sandbox của nền tảng có thể giúp giảm rủi ro, nhưng cần dùng đúng contract.

### 7.5. TOCTOU

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi chương trình kiểm tra một path hoặc quyền rồi mới mở file, nhưng trạng thái filesystem thay đổi giữa hai bước.

~~~text
Check: path trỏ đến file an toàn
          |
          v
Attacker thay symlink hoặc entry
          |
          v
Use: mở một file khác
~~~

Khi cần bảo vệ, hãy kết hợp kiểm tra và thao tác mở trong một API/transaction phù hợp, hoặc xác minh identity của handle sau khi mở.

### 7.6. Case sensitivity và Unicode

Hai tên path chỉ khác chữ hoa/thường có thể là cùng file trên filesystem này nhưng là hai file khác nhau trên filesystem khác. Unicode cũng có thể có nhiều biểu diễn tương đương về mặt hiển thị nhưng khác chuỗi byte.

Không nên dùng so sánh chuỗi đơn giản để kết luận hai path luôn cùng hoặc khác tài nguyên trên mọi nền tảng.

### 7.7. Path encoding

Tên file có thể chứa ký tự ngoài ASCII. API của OS/runtime có thể dùng Unicode string hoặc byte sequence theo nền tảng. Cần dùng encoding đúng và tránh chuyển đổi mất dữ liệu khi nhận path từ config hoặc network.

## 8. Environment variables và cấu hình đường dẫn

### 8.1. Environment là input của process

Environment variables là cặp tên/giá trị được cung cấp cho process khi khởi chạy hoặc qua cơ chế của runtime. Chúng thường được dùng để truyền:

- Working directory hoặc base path.
- Temp directory.
- Resource/plugin path.
- Runtime mode.
- Endpoint và timeout.
- Locale hoặc timezone.
- Feature flag.

Environment là một nguồn cấu hình, không phải nơi bí mật an toàn mặc định. Giá trị có thể bị kế thừa, ghi log hoặc lộ qua diagnostics nếu không cẩn thận.

### 8.2. Precedence và validation

Ứng dụng cần quy định nguồn nào ưu tiên và validate giá trị:

- Path có đúng định dạng?
- Có tồn tại hoặc có thể tạo không?
- Process có quyền cần thiết không?
- Có nằm trong root được phép không?
- Có phải filesystem read-only không?
- Có bị trỏ đến nơi không tin cậy không?

Nếu giá trị bắt buộc không hợp lệ, nên báo lỗi rõ khi startup thay vì tiếp tục với path mặc định ngoài ý muốn.

### 8.3. Environment inheritance

Subprocess thường có thể kế thừa environment từ process cha. Một biến path bị đặt sai ở service manager hoặc shell có thể lan đến mọi process con.

Khi tạo subprocess, có thể cần tạo environment tối thiểu, loại bỏ biến không cần hoặc đặt rõ các biến quan trọng.

### 8.4. Không lưu secret trong path

Path nên định danh vị trí. Không đưa password, access token hoặc secret vào tên thư mục, query string hay log path. Secret nên được lấy từ secret manager hoặc cơ chế bảo mật phù hợp.

## 9. Working directory trong các môi trường triển khai

### 9.1. Terminal

Khi chạy từ terminal, CWD thường là thư mục hiện tại của shell. Đổi thư mục trước khi chạy có thể làm relative path thay đổi.

### 9.2. IDE và test runner

IDE có thể cấu hình working directory riêng cho từng run configuration. Test chạy từ IDE có thể tìm resource được, trong khi chạy bằng CI lại thất bại vì CWD khác.

Test nên thiết lập working directory rõ hoặc dùng resource fixture có base path xác định.

### 9.3. Service manager

Service manager có thể đặt working directory, environment và quyền riêng. Service không nhất thiết chạy từ thư mục cài đặt. Một ứng dụng chạy bằng tài khoản dịch vụ cũng có thể không có quyền đọc thư mục người dùng.

### 9.4. Container

Container image có thể đặt working directory mặc định, nhưng orchestrator, entrypoint hoặc runtime override có thể thay đổi nó. Filesystem container cũng có thể read-only, ngoại trừ các volume được mount.

Temp directory trong container có thể nằm trên ephemeral storage và bị xóa khi container thay thế.

### 9.5. Scheduled job

Scheduler có thể khởi chạy job với CWD và environment tối giản. Job chạy đúng khi người vận hành gọi thủ công không chứng minh scheduler có cùng context.

### 9.6. Subprocess

Process cha cần xác định:

- Executable path.
- Working directory.
- Environment.
- User/permission.
- Timeout và cancellation.
- Cách thu stdout/stderr.

Thiếu một trong các cấu hình này có thể khiến subprocess tìm sai file hoặc không có quyền truy cập.

## 10. Resource path và thứ tự ưu tiên cấu hình

### 10.1. Một policy điển hình

Ứng dụng có thể tìm resource theo thứ tự:

1. Override được chỉ định rõ bởi operator.
2. Resource theo environment/deployment.
3. Resource đóng gói cùng ứng dụng.
4. Default nội bộ an toàn.

Thứ tự này phải được ghi rõ và phù hợp với threat model. Không nên tìm ở current directory không tin cậy trước các thư mục ứng dụng nếu resource có thể ảnh hưởng code hoặc security policy.

### 10.2. Merge hay replace

Khi có nhiều file cấu hình, cần xác định file sau:

- Thay thế hoàn toàn file trước.
- Chỉ override các field được chỉ định.
- Merge map/list theo quy tắc cụ thể.
- Bổ sung resource mới mà không ghi đè.

Nếu không có quy tắc rõ, kết quả có thể phụ thuộc thứ tự load hoặc implementation.

### 10.3. Default có thể che giấu lỗi

Nếu file cấu hình bắt buộc bị thiếu nhưng ứng dụng âm thầm dùng default, service có thể chạy với endpoint, quyền hoặc policy sai. Default chỉ nên dùng khi đó là hành vi được thiết kế và an toàn.

### 10.4. Ghi nhận nguồn cấu hình hiệu lực

Diagnostics nên cho biết một giá trị đến từ command line, environment, file nào hoặc default nào. Không nhất thiết log toàn bộ value nếu có secret; có thể log nguồn và tên key.

## 11. Security của working directory và search path

### 11.1. Current-directory attack

Nếu ứng dụng tìm executable, library hoặc config từ CWD trước thư mục tin cậy, một file cùng tên trong CWD có thể được chọn thay thế. Đây là nguy cơ khi CWD có thể bị người dùng hoặc process khác kiểm soát.

### 11.2. Search path injection

Một attacker có thể chèn thư mục không tin cậy vào search path để runtime nạp module hoặc resource giả. Rủi ro đặc biệt cao khi resource là executable, library, plugin hoặc policy file.

### 11.3. Least privilege

Process chỉ nên có quyền ghi vào thư mục cần ghi. Thư mục chứa executable và library nên được bảo vệ khỏi user không tin cậy nếu chúng được loader tìm tại đó.

### 11.4. Validate path nhưng tránh TOCTOU

Kiểm tra prefix chuỗi path không đủ để bảo vệ file boundary. Cần tính đến symlink, mount, case semantics và race. Ưu tiên API mở tương đối với directory handle hoặc sandbox filesystem nếu nền tảng hỗ trợ.

### 11.5. Temporary file security

File tạm cần tên không dễ đoán, tạo nguyên tử, quyền hạn chế và cleanup đúng. Tránh tạo file theo pattern có thể bị attacker chiếm trước rồi khiến ứng dụng ghi dữ liệu nhạy cảm vào file của họ.

### 11.6. Không nạp module tùy ý

Plugin path hoặc library search path cần được bảo vệ. Chỉ nạp module từ nguồn được phép, kiểm tra integrity, ABI/version và quyền cần thiết. ABI tương thích không chứng minh module đáng tin cậy.

## 12. Resource resolution và cache

### 12.1. Resource cache

Runtime có thể cache kết quả tìm resource để giảm filesystem lookup hoặc parse lặp. Cache cần gắn với identity/version của resource và có quy tắc invalidation.

### 12.2. Path cache và CWD thay đổi

Nếu cache kết quả resolve relative path nhưng CWD thay đổi, cached path có thể không còn phản ánh ngữ cảnh mới. Một thiết kế tốt resolve relative path theo base tường minh và giữ base đó ổn định.

### 12.3. File replacement

Resource có thể được cập nhật trong lúc process đang chạy. Runtime cần quy tắc:

- Dùng snapshot cũ đến hết request.
- Reload khi phát hiện version mới.
- Atomic replace và mở lại file.
- Cache theo version hoặc content hash.

Không nên giả định path không đổi nghĩa là nội dung file không đổi.

### 12.4. Open handle và path

Một file handle đã mở thường tham chiếu đến đối tượng file đã được hệ thống mở, trong khi path là tên được phân giải tại thời điểm mở. Nếu file được rename hoặc thay thế sau đó, path và handle có thể không còn chỉ đến cùng đối tượng.

Khi cần đảm bảo identity, hãy theo dõi handle/metadata phù hợp thay vì chỉ so sánh path string.

## 13. Resource path trong package và virtual filesystem

### 13.1. Resource đóng gói

Một ứng dụng có thể nhúng template, schema, locale hoặc model vào package/archive. Runtime tìm resource theo logical name, không nhất thiết theo filesystem path.

### 13.2. URI và provider

Resource có thể được cung cấp qua URI hoặc provider:

- Package entry.
- Archive member.
- Embedded resource.
- Remote object store.
- Virtual filesystem.
- In-memory resource provider.

Một API thống nhất có thể che giấu nguồn thực tế, nhưng error handling cần phân biệt not found, permission denied, unavailable và corrupt data.

### 13.3. Portability

Logical resource identifier giúp tránh phụ thuộc separator hoặc vị trí cài đặt. Tuy nhiên, provider vẫn phải quy định encoding, case, version và quyền truy cập.

### 13.4. Không giả định mọi resource có thể ghi

Resource trong binary hoặc package có thể read-only. Nếu ứng dụng cần chỉnh sửa, nên sao chép sang data root hoặc user data directory thay vì ghi ngược vào package.

## 14. Quản lý vòng đời file tạm và dữ liệu trung gian

### 14.1. Gắn temp file với operation

Một temp artifact nên có metadata đủ để liên hệ với operation hoặc job, nhưng không chứa secret. Điều này giúp cleanup khi job bị hủy hoặc process restart.

### 14.2. Cleanup khi lỗi

Cleanup cần được thực hiện khi:

- Operation thành công.
- Operation thất bại.
- Timeout hoặc cancellation.
- Client ngắt kết nối.
- Process shutdown graceful.

Forced termination có thể không chạy cleanup. Vì vậy cần startup janitor hoặc TTL để xử lý file stale.

### 14.3. Không xóa file đang được dùng

Janitor cần xác định file nào thực sự stale. Có thể dùng lease, lock, operation state, age threshold hoặc thư mục riêng theo instance. Chỉ dựa vào tên file hoặc thời gian tạo có thể xóa nhầm file của job dài.

### 14.4. Atomic publish

Với output cần người đọc không thấy dữ liệu dở, ghi temp rồi publish bằng rename/replace theo contract filesystem. Cần kiểm tra cùng filesystem, overwrite semantics và durability.

## 15. Diagnostics và observability

### 15.1. Ghi nhận path đã resolve

Khi lỗi file not found, log nên cho biết:

- Logical resource name.
- Base path/CWD liên quan.
- Search path đã áp dụng.
- Provider hoặc file thực tế được chọn nếu có.
- Runtime/user/container context phù hợp.
- Lỗi OS cụ thể.

Không log secret hoặc nội dung file nhạy cảm.

### 15.2. Các metric hữu ích

| Nhóm | Metric hoặc thông tin |
|---|---|
| Working directory | CWD hiệu lực lúc startup |
| Resource resolution | Lookup count, miss, source/provider, duration |
| Temp storage | File count, bytes, quota, stale file count |
| File operations | Open failure, permission error, handle count |
| Search path | Path entries, duplicate resource/shadowing |
| Cleanup | Success/failure, duration, stale artifact removed |
| Deployment | Image/version, mount, read-only filesystem state |

### 15.3. Không dựa vào log file not found chung chung

Một lỗi not found có thể do CWD sai, search path sai, mount thiếu, case mismatch, permission được che thành not found hoặc resource đã bị xóa. Ghi context đã resolve giúp thu hẹp nguyên nhân.

### 15.4. Chẩn đoán khác môi trường

So sánh:

- CWD thực tế.
- Environment variables liên quan.
- User và permission.
- Filesystem mount.
- Search path và thứ tự.
- Runtime/OS version.
- Path case và encoding.
- Temp quota và cleanup policy.

So sánh cấu hình hiệu lực quan trọng hơn chỉ so sánh file cấu hình nguồn.

## 16. Ví dụ tổng hợp: dịch vụ tạo báo cáo

Một service tạo báo cáo từ template, ghi file trung gian rồi đưa kết quả đến storage.

### 16.1. Cấu hình path

Service dùng:

- Application/resource root read-only để đọc template.
- Config root để đọc policy.
- Temp root riêng cho file đang tạo.
- Data/output provider để publish báo cáo cuối.

CWD được đặt rõ trong deployment và không được dùng làm base ngầm cho mọi resource.

### 16.2. Khởi động

Startup resolve các base path, kiểm tra template bắt buộc, xác nhận temp root ghi được và kiểm tra output provider. Nếu template thiếu, service không báo READY cho chức năng báo cáo.

### 16.3. Xử lý request

Mỗi request tạo một temp file duy nhất trong temp root. Service ghi theo chunk để giới hạn memory, flush theo yêu cầu rồi publish sang output provider.

### 16.4. Khi request bị hủy

Service đóng handle và xóa temp artifact. Nếu cleanup thất bại, ghi operation ID và đánh dấu để janitor xử lý sau.

### 16.5. Khi deploy sang container

Image chứa template bất biến; config được mount riêng; temp volume có quota; output được ghi sang storage bền vững. Working directory có thể khác thư mục executable mà service vẫn hoạt động vì các base path đã được cấu hình tường minh.

### 16.6. Khi resource bị shadow

Nếu một thư mục override chứa template cùng tên, resolver phải áp dụng precedence đã công bố và log nguồn được chọn. Không để CWD tình cờ quyết định template nào được dùng.

## 17. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Hướng xử lý |
|---|---|---|
| Giả định CWD là thư mục executable | File không tìm thấy khi chạy qua service/IDE | Chọn base path tường minh |
| Dùng relative path ở nhiều module | Mỗi nơi diễn giải theo context khác | Resolve path tập trung lúc startup |
| Thay CWD khi nhiều thread đang chạy | Race trong path resolution | Giữ CWD ổn định hoặc dùng absolute/base path |
| Ghi vào thư mục cài đặt | Permission denied hoặc phá tính bất biến | Tách data/temp/log root |
| Hard-code temp path | Không portable và có thể không ghi được | Dùng OS API hoặc cấu hình |
| Dùng tên temp cố định | Va chạm và ghi đè giữa request | Tạo file duy nhất một cách nguyên tử |
| Chỉ kiểm tra file chưa tồn tại rồi tạo | TOCTOU/race | Exclusive create |
| Lưu dữ liệu lâu dài trong temp | Mất dữ liệu sau restart/cleanup | Dùng persistent data storage |
| Temp directory không có quota/cleanup | Disk hoặc inode exhaustion | Budget, TTL, janitor và metrics |
| Search path chứa thư mục không tin cậy ở đầu | Resource/library hijacking | Search path có thứ tự tin cậy |
| Giả định một path áp dụng cho mọi resource | Loader và resource provider tìm khác nhau | Cấu hình từng loại path riêng |
| Chỉ normalize chuỗi để chống traversal | Symlink và TOCTOU vẫn còn | Dùng filesystem-aware validation |
| Không log nguồn resource đã resolve | Khó phát hiện shadowing | Ghi provider/path hiệu lực |
| Dùng default khi config bắt buộc thiếu | Service chạy với policy sai | Fail startup rõ ràng |
| Janitor xóa file chỉ theo tuổi | Xóa nhầm job còn hoạt động | Lease/operation state và age threshold |

## 18. Quy trình cấu hình và kiểm tra đường dẫn

1. **Liệt kê loại path.** CWD, executable root, config, resource, data, temp, log và plugin.
2. **Xác định owner và purpose.** Đường dẫn dùng để đọc, ghi hay load code?
3. **Chọn nguồn cấu hình.** OS API, command line, environment, config file hay host provider.
4. **Định nghĩa precedence.** Nguồn nào ghi đè nguồn nào và cách merge.
5. **Resolve base path.** Tạo path tuyệt đối hoặc logical resource identifier rõ ràng.
6. **Validate.** Kiểm tra tồn tại, quyền, type, quota, root boundary và integrity.
7. **Giữ ổn định context.** Tránh thay CWD trong lúc nhiều task đang hoạt động.
8. **Thiết kế temp lifecycle.** Unique create, permission, quota, cleanup và recovery.
9. **Thiết kế search path.** Thứ tự tin cậy, first-match/merge semantics và version.
10. **Kiểm tra security.** Symlink, traversal, TOCTOU, path injection và module trust.
11. **Ghi diagnostics.** Log nguồn cấu hình và resource đã resolve.
12. **Test môi trường triển khai.** Service, container, read-only filesystem, user permission và temp quota.

## 19. Checklist trước khi triển khai

- Working directory có được đặt rõ trong mọi cách khởi chạy?
- Ứng dụng có nhầm CWD với executable directory không?
- Các module có dùng base path thống nhất?
- Config/resource/data/temp/log root có tách biệt?
- Thư mục nào read-only và thư mục nào được phép ghi?
- Temp directory có tồn tại, ghi được và có đủ quota?
- Tên temp file được tạo duy nhất và nguyên tử?
- Temp file có cleanup khi success, error và cancellation?
- Có cơ chế dọn stale file sau crash?
- Resource search path có thứ tự và precedence được công bố?
- Có nguy cơ shadowing hoặc path injection?
- Có kiểm tra symlink, traversal và TOCTOU?
- Path encoding/case có được kiểm thử trên target OS?
- Subprocess có executable path, CWD và environment rõ ràng?
- Container volume và ephemeral storage có đúng mục đích?
- Diagnostics có ghi path/provider hiệu lực mà không lộ secret?

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Working directory là gì?

**Trả lời:** Là thư mục hiện tại của process được dùng làm base để diễn giải nhiều relative filesystem path.

**Câu 2.** Vì sao CWD không đồng nghĩa với executable directory?

**Trả lời:** CWD được cung cấp bởi môi trường khởi chạy và có thể được thay đổi; executable directory là vị trí file executable. Hai thư mục không bắt buộc trùng nhau.

**Câu 3.** Vì sao relative path có thể chạy trên máy dev nhưng lỗi trong production?

**Trả lời:** IDE, terminal, service manager hoặc container có thể khởi chạy process với CWD khác nhau.

**Câu 4.** Vì sao nên resolve base path tường minh lúc startup?

**Trả lời:** Nó tạo một context ổn định, giúp các module không phụ thuộc vào CWD tình cờ hoặc thay đổi giữa lúc chạy.

**Câu 5.** Temporary directory dùng để làm gì?

**Trả lời:** Giữ dữ liệu trung gian có vòng đời ngắn như upload đang xử lý, output tạm hoặc cache có thể tái tạo.

**Câu 6.** Vì sao không nên dùng tên temp file cố định?

**Trả lời:** Nhiều request/process có thể ghi đè lẫn nhau; cần tạo file duy nhất bằng thao tác nguyên tử.

**Câu 7.** Vì sao temp file không phải storage bền vững?

**Trả lời:** OS, container hoặc cleanup job có thể xóa thư mục tạm; dữ liệu có thể mất khi restart hoặc thay instance.

**Câu 8.** Resource search path có thứ tự quan trọng thế nào?

**Trả lời:** Khi nhiều vị trí có cùng resource name, thứ tự quyết định nguồn được chọn và có thể tạo shadowing.

**Câu 9.** Resource path khác library search path thế nào?

**Trả lời:** Chúng có thể do resolver/loader khác nhau quản lý, có precedence và security policy riêng.

**Câu 10.** Path normalization có đủ để chống path traversal không?

**Trả lời:** Không. Symlink, mount point và TOCTOU có thể khiến path thực tế đi ra ngoài root dù chuỗi đã normalize.

**Câu 11.** TOCTOU là gì?

**Trả lời:** Là race giữa lúc kiểm tra path/tài nguyên và lúc sử dụng nó, khi trạng thái có thể bị thay đổi ở giữa.

**Câu 12.** Vì sao cần ghi nguồn resource đã resolve?

**Trả lời:** Để phát hiện file bị shadow, search path sai hoặc môi trường đang dùng resource khác dự kiến.

**Câu 13.** Vì sao container cần cấu hình temp và data volume riêng?

**Trả lời:** Temp thường ephemeral và có quota riêng; dữ liệu cần giữ qua thay thế container phải nằm trên storage bền vững phù hợp.

**Câu 14.** Khi nào nên fail startup vì thiếu resource?

**Trả lời:** Khi resource là hard dependency cần thiết để bảo đảm chức năng hoặc security contract; không nên âm thầm dùng default không an toàn.

## 21. Tóm lược tư duy

Working directory là ngữ cảnh để diễn giải relative path; nó không mặc nhiên là thư mục chứa executable hoặc resource. Ứng dụng nên xác định base path rõ ràng cho config, resource, data, temp và log, resolve chúng theo một policy ổn định và kiểm tra quyền/availability trước khi sử dụng.

Temporary directory dành cho dữ liệu trung gian có vòng đời ngắn. File tạm cần được tạo duy nhất, có quyền phù hợp, quota, cleanup và cơ chế xử lý file stale sau crash. Resource search path có thứ tự và precedence; việc tìm thấy cùng một tên ở nhiều nơi có thể dẫn đến shadowing hoặc path injection nếu nguồn không được tin cậy.

Path cần được xử lý theo semantics của filesystem và nền tảng. Normalize chuỗi không đủ để giải quyết symlink, traversal hay TOCTOU. Diagnostics nên ghi context và nguồn resource đã resolve, còn deployment cần kiểm tra đúng CWD, environment, mount, permission và quota. Đây là nền tảng để quản lý thư mục làm việc, thư mục tạm và đường dẫn tìm tài nguyên trong runtime của chương trình và phần mềm nói chung.
