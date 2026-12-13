# Phân biệt lỗi hạ tầng, lỗi cấu hình và vấn đề chất lượng mã

Khi pipeline CI chạy thất bại, thông báo màu đỏ chỉ cho biết một bước không hoàn tất; nó chưa nói rõ nguyên nhân nằm ở đâu. Một lần phân tích chất lượng có thể dừng vì runner hết dung lượng, mạng không tới được máy chủ, token thiếu quyền, scanner đọc sai cấu hình, build không tạo được binary hoặc analyzer phát hiện vấn đề thực sự trong mã. Những nguyên nhân này cần cách xử lý khác nhau.

Phân loại đúng giúp nhóm tránh sửa mã khi lỗi nằm ở hạ tầng, tránh thay đổi cấu hình để che một finding thật và tránh coi một lần phân tích chưa hoàn tất là quality gate đạt. Trong quy trình đánh giá chất lượng mã liên tục, cần tách ba nhóm chính: lỗi hạ tầng (infrastructure failure), lỗi cấu hình (configuration failure) và vấn đề chất lượng mã (code quality issue). Một sự cố có thể liên quan nhiều nhóm, vì vậy việc phân loại cần dựa trên bằng chứng từ đúng commit, đúng lần chạy và đúng cấu hình.

## 1. Ba nhóm nguyên nhân và phạm vi của chúng

### Lỗi hạ tầng

Lỗi hạ tầng xuất phát từ môi trường thực thi hoặc dịch vụ mà pipeline phụ thuộc. Mã nguồn và cấu hình có thể hoàn toàn hợp lệ nhưng runner không thể hoàn thành công việc.

Ví dụ:

- Runner không khởi động, bị mất kết nối hoặc bị hệ thống dừng.
- Máy chạy CI hết CPU, RAM, dung lượng đĩa hoặc inode.
- DNS không phân giải được máy chủ phân tích.
- Firewall hoặc proxy chặn kết nối.
- Máy chủ phân tích, registry hoặc dịch vụ artifact tạm thời không sẵn sàng.
- Container image hoặc package registry không tải được.
- Hệ thống lưu artifact hết quota hoặc gặp lỗi.
- Đồng hồ hệ thống lệch khiến chứng chỉ TLS hoặc token bị đánh giá sai thời hạn.

Dấu hiệu thường thấy là lỗi xảy ra trước khi analyzer thực sự đánh giá source, có tính gián đoạn hoặc ảnh hưởng nhiều project/job cùng môi trường. Tuy nhiên, một lỗi chỉ xuất hiện ở một project vẫn có thể do hạ tầng đặc thù như subnet, runner pool hoặc proxy route.

### Lỗi cấu hình

Lỗi cấu hình xảy ra khi công cụ, pipeline hoặc project được khai báo không đúng với môi trường và yêu cầu thực tế. Runner và dịch vụ có thể hoạt động bình thường, nhưng bước kiểm tra dùng sai tham số, sai đường dẫn, sai phiên bản hoặc sai quyền.

Ví dụ:

- Scanner dùng sai project key hoặc server URL.
- Source/test path bị khai báo sai hoặc bỏ sót module.
- Coverage report path không khớp với nơi test tạo báo cáo.
- Token hợp lệ nhưng thiếu quyền upload hoặc đọc project.
- Scanner version không tương thích với server hoặc runtime.
- Rule profile, quality gate hoặc baseline không đúng project.
- CI checkout thiếu Git history khiến PR analysis không xác định được merge base.
- Biến môi trường không được truyền vào đúng job hoặc container.
- Một rule bị tắt hoặc file bị exclude ngoài ý muốn.

Lỗi cấu hình thường có thể tái hiện ổn định với cùng một project, pipeline và tham số. Thông báo lỗi có thể xuất hiện dưới dạng 400, 401, 403, 404, thiếu file, không tìm thấy report hoặc scanner dùng cấu hình mặc định.

### Vấn đề chất lượng mã

Vấn đề chất lượng mã là finding được công cụ phát hiện sau khi phân tích đã chạy đủ trên phạm vi hợp lệ. Đây có thể là lỗi tiềm ẩn, vi phạm rule, rủi ro bảo mật, độ phức tạp cao, mã trùng lặp hoặc thiếu coverage theo chính sách.

Ví dụ:

- Có đường chạy gây null dereference.
- Tài nguyên không được đóng đúng cách.
- Một truy vấn được ghép chuỗi từ dữ liệu đầu vào.
- Phương thức vượt ngưỡng complexity.
- Đoạn mã mới lặp lại logic đã có.
- Mã mới không được test thực thi theo loại coverage được chọn.
- Một dependency có lỗ hổng theo dữ liệu scanner.

Những vấn đề này thường xuất hiện trong báo cáo analyzer, có rule ID, vị trí file/dòng, severity hoặc loại finding. Build có thể thành công nhưng quality gate thất bại vì finding hoặc metric không đạt điều kiện.

### Bảng phân biệt nhanh

| Tiêu chí | Lỗi hạ tầng | Lỗi cấu hình | Vấn đề chất lượng mã |
|---|---|---|---|
| Nơi phát sinh | Runner, mạng, dịch vụ, storage, registry | Pipeline, scanner, project, quyền, profile | Source code, test hoặc dependency được phân tích |
| Thời điểm thường gặp | Trước hoặc trong khi thực thi tác vụ | Khi khởi tạo hoặc cấu hình bước kiểm tra | Sau khi analyzer hoàn tất phân tích |
| Bằng chứng chính | Runner/system log, network trace, service health | Effective config, scanner log, permission, file path | Finding report, rule ID, vị trí code, metric |
| Khả năng tái hiện | Có thể gián đoạn hoặc ảnh hưởng nhiều job | Thường ổn định với cùng cấu hình | Thường gắn với commit và rule cụ thể |
| Cách xử lý | Khôi phục tài nguyên/kết nối/dịch vụ | Sửa tham số, quyền hoặc cấu hình | Sửa code/test hoặc xử lý finding có căn cứ |
| Kết quả quality gate | Thường chưa có kết luận nếu phân tích chưa chạy xong | Thường chưa có kết luận hợp lệ nếu dữ liệu thiếu/sai | Có thể pass hoặc fail sau phân tích hoàn tất |

## 2. Phân biệt lỗi thực thi với kết quả phân tích

Điểm quan trọng nhất là xác định analyzer đã hoàn tất phân tích hay chưa.

Một pipeline có thể có nhiều trạng thái:

| Trạng thái | Ý nghĩa | Có thể kết luận chất lượng mã? |
|---|---|---|
| Job queued/pending | Chưa có runner thực thi | Chưa |
| Runner unavailable | Không có môi trường thực thi | Chưa |
| Checkout/build failed | Chưa tạo đủ đầu vào phân tích | Thường chưa |
| Scanner failed before upload | Scanner chưa gửi báo cáo hợp lệ | Chưa |
| Upload failed/timeout | Không xác định chắc server đã nhận báo cáo hay chưa | Chưa, cần đối chiếu task/run |
| Analysis processing | Server đang xử lý báo cáo | Chưa có kết luận cuối |
| Analysis completed, gate passed | Phân tích hoàn tất và các điều kiện gate đạt | Có, trong phạm vi đã phân tích |
| Analysis completed, gate failed | Phân tích hoàn tất nhưng điều kiện chất lượng không đạt | Có, cần xem finding/metric |
| Analysis incomplete | Thiếu một phần dữ liệu hoặc bước bắt buộc | Chưa |

Không được ghi nhận lỗi scanner, thiếu report hoặc timeout thành “0 finding”. Số 0 chỉ có ý nghĩa khi phân tích đã hoàn tất và không có finding theo phạm vi, rule và baseline đã chọn.

Nếu scanner timeout sau khi upload, server có thể đã nhận báo cáo. Trước khi chạy lại, kiểm tra task ID, analysis ID hoặc CI run trên dịch vụ nếu có. Điều này tránh tạo kết quả trùng hoặc nhầm một lần phân tích cũ với commit hiện tại.

## 3. Quy trình chẩn đoán từ ngoài vào trong

Khi pipeline thất bại, hãy bắt đầu từ điểm đầu tiên không hoàn tất và đi theo thứ tự các phụ thuộc. Không thay đổi đồng thời runner, token, scanner và rule profile vì sẽ mất khả năng xác định nguyên nhân.

1. **Xác định phạm vi sự cố:** một job, một repository, một runner pool hay nhiều project?
2. **Xác định bước thất bại đầu tiên:** checkout, build, test, scanner startup, upload hay quality gate?
3. **Xác minh đầu vào:** commit SHA, branch/PR, build command và file cấu hình có đúng không?
4. **Kiểm tra runner:** trạng thái, tài nguyên, workspace, filesystem và process.
5. **Kiểm tra kết nối:** DNS, TCP, proxy, TLS và health của dịch vụ đích.
6. **Kiểm tra xác thực:** token có được truyền và còn hiệu lực không?
7. **Kiểm tra phân quyền:** danh tính CI có quyền trên repository/project và hành động cần thiết không?
8. **Kiểm tra cấu hình scanner:** project key, source/test scope, binary, report path, profile và baseline.
9. **Đọc báo cáo phân tích:** xác định analyzer hoàn tất và có finding nào.
10. **Xác minh quality gate:** kiểm tra điều kiện thực tế và trạng thái cuối gắn với đúng commit.

~~~mermaid
flowchart TD
    A[Pipeline hoặc quality check thất bại] --> B[Xác định bước thất bại đầu tiên]
    B --> C{Runner và dịch vụ sẵn sàng?}
    C -->|Không| D[Lỗi hạ tầng: tài nguyên, mạng, service]
    C -->|Có| E{Đầu vào và cấu hình hợp lệ?}
    E -->|Không| F[Lỗi cấu hình: path, token, version, scope]
    E -->|Có| G{Analyzer hoàn tất và báo cáo hợp lệ?}
    G -->|Không| H[Điều tra lỗi thực thi hoặc dữ liệu thiếu]
    G -->|Có| I{Quality gate đạt?}
    I -->|Có| J[Kiểm tra hoàn tất]
    I -->|Không| K[Vấn đề chất lượng mã hoặc metric]
    D --> L[Khắc phục và chạy lại cùng commit]
    F --> L
    H --> L
    K --> M[Phân loại finding và xử lý theo rủi ro]
    L --> N[Đối chiếu kết quả mới]
~~~

Sơ đồ là trình tự phân loại. Trong thực tế, lỗi có thể chồng lấp; ví dụ runner hết đĩa khiến report bị cắt, sau đó scanner báo thiếu coverage. Khi đó cần ghi nhận nguyên nhân gốc là hạ tầng và hậu quả là dữ liệu phân tích không đầy đủ.

## 4. Dấu hiệu từ log cho từng nhóm lỗi

### Lỗi hạ tầng

Một số thông báo gợi ý vấn đề ở runner hoặc dịch vụ:

| Dấu hiệu | Nguyên nhân có thể | Bằng chứng cần lấy |
|---|---|---|
| No space left on device | Workspace hoặc volume hết dung lượng/inode | Disk usage, inode usage, runner log |
| Out of memory / process killed | Thiếu RAM hoặc giới hạn container | Memory limit, exit code, kernel/container event |
| Connection timed out | Mạng, route, firewall hoặc endpoint chậm | DNS result, TCP check, proxy/network log |
| Could not resolve host | DNS hoặc hostname sai trong môi trường | Resolver config và kết quả lookup từ runner |
| 502/503/504 từ gateway | Proxy hoặc dịch vụ upstream gặp sự cố | Gateway log, service health, request ID |
| Image pull failed | Registry hoặc quyền truy cập image | Registry status, image reference, pull credentials |
| Runner lost / agent disconnected | Runner service hoặc kết nối điều khiển bị gián đoạn | Runner heartbeat và host/service log |

Một lỗi tài nguyên có thể làm bước build hoặc scanner dừng giữa chừng. Không kết luận mã có vấn đề chỉ vì job bị kill hoặc hết timeout.

### Lỗi cấu hình

| Dấu hiệu | Nguyên nhân có thể | Bằng chứng cần lấy |
|---|---|---|
| Project not found | Sai project key hoặc project chưa được tạo | Project mapping và effective scanner config |
| 401 Unauthorized | Token sai, hết hạn hoặc không được truyền | Secret reference, token status, auth log đã che dữ liệu |
| 403 Forbidden | Token hợp lệ nhưng thiếu quyền | Permission/scope trên project và API |
| File not found | Source, binary hoặc report path sai | Workspace tree và task output |
| No files to analyze | Source scope, include/exclude hoặc checkout sai | Scanner scope log và danh sách file |
| Coverage report not found | Test chưa tạo report hoặc đường dẫn sai | Test task outcome và report artifact |
| Unsupported version | Scanner/plugin/runtime không tương thích | Version manifest và compatibility matrix |
| Missing blame/SCM data | Checkout thiếu Git metadata hoặc history | Git status, log, merge base và fetch depth |

Một thông báo “no files to analyze” đôi khi do repository thật sự không có file thuộc ngôn ngữ đang quét. Cần kiểm tra phạm vi trước khi phân loại là lỗi cấu hình.

### Vấn đề chất lượng mã

| Dấu hiệu | Bằng chứng | Cách xử lý |
|---|---|---|
| Rule violation | Rule ID, message, file và vị trí | Đọc rule, xác minh code path và sửa nguyên nhân |
| Security finding | Loại rủi ro, source/sink hoặc dependency evidence | Đánh giá khả năng khai thác và mức ảnh hưởng |
| Complexity threshold exceeded | Metric và đơn vị đo | Xem lại control flow, tách trách nhiệm nếu phù hợp |
| Duplication detected | Block/line/token được xác định là trùng | Xác định abstraction chung có hợp lý không |
| Coverage condition failed | Coverage report hợp lệ và gate threshold | Bổ sung test có assertion phù hợp |
| New issue gate failed | Finding mới so với baseline | Xử lý finding trong thay đổi hiện tại |

Chỉ xếp vào nhóm chất lượng mã khi báo cáo cho thấy analyzer đã đánh giá đúng source và cấu hình. Nếu report bị thiếu hoặc phạm vi sai, cần xử lý lỗi cấu hình trước.

## 5. Kiểm tra runner và môi trường thực thi

Runner là nơi thực hiện checkout, build, test và scanner. Nhiều sự cố xuất phát từ sự khác nhau giữa máy phát triển và runner.

Các thông tin nên ghi nhận cho mỗi CI run:

- Runner ID, pool, loại máy hoặc container image.
- Hệ điều hành và kiến trúc.
- JDK/runtime, compiler và build tool version.
- CPU, RAM, disk và giới hạn container.
- Workspace path và dung lượng còn lại.
- Thời điểm bắt đầu/kết thúc, timeout và exit code.
- Các biến môi trường không nhạy cảm ảnh hưởng build.
- Phiên bản scanner và plugin.

### Kiểm tra tài nguyên

Trên Linux runner, có thể dùng các lệnh chẩn đoán cơ bản:

~~~bash
df -h
df -i
free -h
uname -a
java -version
~~~

Các lệnh này chỉ minh họa môi trường Linux. Trên Windows hoặc runner container, dùng công cụ tương ứng và kiểm tra giới hạn thực tế của container/VM. Không in toàn bộ environment variables vì có thể lộ token hoặc credential.

### Kiểm tra workspace

Nếu runner tái sử dụng workspace, file cũ có thể còn sót lại. Điều này có thể khiến scanner đọc report cũ hoặc build dùng generated source từ lần chạy trước. Kiểm tra:

- Checkout có đúng commit không?
- Workspace có chứa file không thuộc commit hiện tại không?
- Build có xóa hoặc tái tạo output cần thiết không?
- Report timestamp và CI run ID có khớp không?
- Các job song song có ghi vào cùng thư mục không?

Dùng workspace sạch hoặc clean checkout để kiểm chứng khi nghi ngờ dữ liệu cũ. Không xóa vùng cache dùng chung một cách tùy tiện vì có thể ảnh hưởng job khác.

## 6. Kiểm tra kết nối đến dịch vụ phân tích

Khi scanner không kết nối được server, phân loại theo từng lớp mạng và ứng dụng.

| Lớp | Câu hỏi | Ví dụ kiểm tra |
|---|---|---|
| DNS | Hostname có phân giải được từ runner không? | nslookup/getent hosts |
| TCP | Cổng đích có mở không? | nc hoặc công cụ tương đương |
| Proxy | Runner có đi qua proxy đúng không? | Kiểm tra proxy env/JVM properties |
| TLS | Certificate chain và hostname có hợp lệ không? | curl/openssl với log đã kiểm soát |
| HTTP | Endpoint có phản hồi không? | Status code và request ID |
| Authentication | Token/certificate có được nhận diện không? | Auth log và secret reference |
| Authorization | Danh tính có quyền trên project không? | Project permission và scope |

Không tắt TLS verification để làm pipeline chạy tiếp. Nếu có TLS inspection hoặc CA nội bộ, chỉ cài CA từ nguồn chính thức và xác minh fingerprint theo quy trình của tổ chức.

### Phân biệt mã HTTP

| HTTP status | Ý nghĩa thường gặp | Phân loại ban đầu |
|---|---|---|
| 400 | Request/parameter không hợp lệ | Cấu hình hoặc dữ liệu gửi |
| 401 | Chưa xác thực hoặc credential không hợp lệ | Credential/configuration |
| 403 | Không đủ quyền hoặc bị policy chặn | Authorization/configuration |
| 404 | Endpoint/project/path không tồn tại | URL hoặc project mapping |
| 407 | Proxy yêu cầu xác thực | Hạ tầng proxy/credential proxy |
| 429 | Rate limit hoặc quota | Chính sách dịch vụ/tải hệ thống |
| 500 | Server gặp lỗi nội bộ | Hạ tầng dịch vụ hoặc lỗi server |
| 502/503/504 | Gateway/upstream không sẵn sàng hoặc timeout | Hạ tầng/kết nối dịch vụ |

HTTP status là tín hiệu, không phải kết luận cuối. Ví dụ 403 có thể do token thiếu quyền, nhưng cũng có thể do policy mạng hoặc project bị khóa. Hãy dùng request ID và log phía server để xác nhận.

## 7. Xác minh cấu hình scanner và phạm vi phân tích

Khi runner và server hoạt động, bước tiếp theo là kiểm tra scanner có phân tích đúng project và đúng source không.

Các mục cần đối chiếu:

- Project key hoặc project identifier.
- Server URL và endpoint.
- Source/test directories.
- Binary/classes cần thiết cho analyzer.
- Coverage report path và định dạng.
- SCM metadata, branch name và PR key.
- Base commit, merge base và Git history.
- Rule profile, quality gate và baseline.
- Scanner, plugin, runtime và analyzer version.
- Exclusions, generated code và file extensions.

### Cấu hình sai có thể tạo kết quả trông như thành công

Scanner có thể kết thúc với exit code 0 nhưng chỉ phân tích một phần source, không nhập coverage hoặc dùng project khác. Vì vậy, không chỉ kiểm tra exit code. Hãy đọc summary: số file được phân tích, số file bị bỏ qua, report được nhập, project identity, commit SHA và trạng thái upload.

Ví dụ:

- Scanner phân tích 12 file trong khi PR thay đổi 40 file: kiểm tra source scope, language detection và exclusions.
- Coverage bằng 0 nhưng unit test passed: kiểm tra report path, format và thời điểm tạo report.
- Finding đột ngột giảm sau khi sửa pipeline: kiểm tra analyzer có bỏ qua module hoặc dùng nhầm project không.
- PR analysis không hiển thị new code: kiểm tra source/base SHA, fetch depth và PR metadata.

Không xem một số liệu tốt bất thường là bằng chứng cải thiện trước khi xác minh phạm vi.

## 8. Phân biệt lỗi build/test với finding chất lượng mã

Build và test là đầu vào quan trọng cho phân tích, nhưng trạng thái build/test không đồng nhất với quality gate.

### Build failure

Build có thể thất bại vì:

- Lỗi cú pháp hoặc type error trong source.
- Dependency không resolve được.
- Compiler/JDK không tương thích.
- Generated source không được tạo.
- Build script hoặc plugin cấu hình sai.
- Runner thiếu tài nguyên.

Lỗi compile do source không hợp lệ là vấn đề mã/build; lỗi tải dependency do registry không truy cập được là hạ tầng; plugin khai báo sai version là cấu hình. Cần xem bước và log đầu tiên gây lỗi.

### Test failure

Test có thể thất bại vì:

- Assertion cho thấy hành vi không đúng.
- Test flaky hoặc phụ thuộc thời gian/random.
- Test environment không sẵn sàng.
- Database/service test không kết nối được.
- Fixture hoặc test configuration sai.
- Mã thay đổi làm hỏng contract.

Một assertion failure lặp lại ổn định thường là bằng chứng về lỗi hành vi trong mã hoặc test expectation. Timeout kết nối database test có thể là hạ tầng. Sai URL hoặc credential test thường là cấu hình.

### Static analysis finding

Analyzer có thể chạy sau build hoặc độc lập tùy công cụ. Một finding không nhất thiết làm compile thất bại. Chẳng hạn code compile được nhưng vẫn có nguy cơ resource leak hoặc complexity cao. Vì vậy cần giữ riêng trạng thái build, test, analysis và gate trong báo cáo.

## 9. Dùng quality gate để phân biệt pass, fail và chưa có kết luận

Quality gate là quyết định dựa trên dữ liệu phân tích và điều kiện đã cấu hình. Gate chỉ có ý nghĩa khi dữ liệu đầy đủ và thuộc đúng commit.

Ba trạng thái cần tách:

- **Passed:** phân tích hoàn tất, dữ liệu cần thiết có mặt và tất cả điều kiện gate đạt.
- **Failed:** phân tích hoàn tất, nhưng ít nhất một điều kiện chất lượng không đạt.
- **Pending/Unknown/Incomplete:** phân tích chưa xong, report thiếu hoặc không xác định được kết quả.

Không chuyển lỗi hạ tầng hoặc lỗi cấu hình thành gate pass. Nếu pipeline dùng required check để bảo vệ merge, trạng thái incomplete cần được xử lý theo chính sách fail-open/fail-closed của tổ chức; không nên bị diễn giải thành đạt.

### Ví dụ

Một PR có các kết quả:

| Bước | Kết quả | Diễn giải |
|---|---|---|
| Checkout | Success | Source đã được lấy |
| Build | Success | Có thể tạo binary |
| Unit test | Success | Test đã chạy và đạt |
| Coverage report | Missing | Chưa có bằng chứng coverage |
| Scanner upload | Success | Báo cáo đã gửi |
| Server analysis | Completed | Server đã xử lý |
| Quality gate | Failed: coverage on new code | Vấn đề về điều kiện coverage hoặc dữ liệu coverage |

Trong trường hợp này, pipeline không có lỗi hạ tầng nếu các bước đã hoạt động. Cần kiểm tra coverage report có được tạo và nhập đúng không. Nếu report missing do path sai thì là lỗi cấu hình; nếu report hợp lệ nhưng coverage dưới ngưỡng thì là vấn đề cần cải thiện test/code. Không thể kết luận chỉ từ dòng “coverage gate failed”.

## 10. Khi một sự cố thuộc nhiều nhóm

Trong thực tế, một nguyên nhân có thể tạo ra nhiều triệu chứng. Hãy ghi nhận nguyên nhân gốc, tác động trực tiếp và trạng thái phân tích riêng.

Ví dụ:

**Tình huống A: Runner hết đĩa, coverage report không được ghi.**

- Nguyên nhân gốc: hạ tầng runner.
- Tác động: test/report generation không hoàn tất.
- Trạng thái phân tích: incomplete.
- Không kết luận coverage bằng 0 hoặc gate pass.

**Tình huống B: Token hợp lệ nhưng thiếu quyền upload.**

- Nguyên nhân gốc: cấu hình phân quyền.
- Tác động: scanner không gửi được report.
- Trạng thái phân tích: upload failed hoặc unknown.
- Không kết luận không có finding.

**Tình huống C: Scanner phân tích đúng và phát hiện null dereference.**

- Nguyên nhân: vấn đề chất lượng mã.
- Tác động: finding mới được ghi nhận.
- Trạng thái phân tích: completed.
- Quality gate có thể fail tùy rule và severity.

**Tình huống D: Source path cấu hình sai nên analyzer chỉ quét một module.**

- Nguyên nhân gốc: cấu hình scope.
- Tác động: finding và metric không đại diện toàn project.
- Trạng thái phân tích: có thể completed về mặt kỹ thuật nhưng phạm vi không hợp lệ.
- Cần sửa cấu hình và chạy lại; không dùng kết quả thiếu phạm vi làm bằng chứng chất lượng.

Khi ghi incident, nên có các trường: symptom, first failing step, root cause category, affected scope, analysis completeness, evidence, remediation, rerun commit và owner. Điều này giúp tránh gắn nhãn chung “CI failed” cho các sự cố khác bản chất.

## 11. Ví dụ chẩn đoán theo log

Giả sử một job Java chạy Gradle, tạo coverage bằng JaCoCo và gửi phân tích đến một quality server.

### Log 1: lỗi hạ tầng

~~~text
> Task :test
Process 'Gradle Test Executor' finished with non-zero exit value 137
Runner memory limit exceeded
~~~

Cách đọc:

- Exit 137 thường liên quan process bị kết thúc bằng SIGKILL trên môi trường Linux/container.
- Dòng memory limit cho thấy runner/container có thể thiếu RAM hoặc bị giới hạn.
- Chưa có bằng chứng analyzer đã hoàn tất.
- Kiểm tra memory limit, test fork, heap, parallelism và runner telemetry.
- Sau khi khắc phục, chạy lại cùng commit để tạo test/coverage report hợp lệ.

Không giảm quality gate để xử lý sự cố này.

### Log 2: lỗi cấu hình

~~~text
> Task :qualityScan
Coverage report not found:
build/reports/jacoco/test/jacocoTestReport.xml
~~~

Cách đọc:

- Scanner hoặc task tích hợp đang tìm một đường dẫn không tồn tại.
- Kiểm tra JaCoCo task có chạy không, tên task/report có đúng không và output path thực tế là gì.
- Kiểm tra task dependency để bảo đảm report được tạo trước khi scanner chạy.
- Sau khi sửa đường dẫn hoặc thứ tự task, xác minh report timestamp thuộc CI run hiện tại.

Nếu test không chạy do runner lỗi thì nguyên nhân gốc có thể là hạ tầng; nếu task không được khai báo hoặc path sai thì là cấu hình.

### Log 3: vấn đề chất lượng mã

~~~text
Rule: java:S2259
Severity: MAJOR
File: src/main/java/.../OrderService.java
Message: A null pointer dereference could occur
Analysis status: SUCCESS
Quality gate: FAILED
~~~

Cách đọc:

- Analyzer đã tạo finding cụ thể với rule và vị trí.
- Cần mở code path, xác định điều kiện null và kiểm tra khả năng thực thi.
- Bổ sung validation hoặc sửa luồng xử lý cùng test regression.
- Chạy lại analyzer trên commit sửa và xác nhận finding không còn.

Tên rule và severity trong ví dụ chỉ minh họa. Mỗi sản phẩm có rule ID và phân loại riêng.

## 12. Xây dựng mẫu incident report

Một mẫu ngắn giúp nhóm thu thập thông tin nhất quán:

| Trường | Nội dung cần ghi |
|---|---|
| Incident ID | Mã sự cố |
| Repository/project | Dự án bị ảnh hưởng |
| Commit/PR | Source SHA, target SHA và PR key |
| CI run | Run ID, job và runner |
| First failing step | Bước đầu tiên không hoàn tất |
| Symptom | Thông báo lỗi đã loại bỏ secret |
| Root cause category | Infrastructure, configuration, code quality hoặc mixed |
| Analysis completeness | Completed, failed, incomplete, unknown |
| Evidence | Log, request ID, report, metric, config revision |
| Impact | Module, branch, PR hoặc release bị ảnh hưởng |
| Remediation | Hành động khắc phục |
| Verification | Rerun ID và kết quả trên cùng commit |
| Owner | Nhóm chịu trách nhiệm |
| Follow-up | Hành động phòng ngừa và thời hạn |

### Ví dụ ghi nhận

~~~text
Incident: CI-2026-041
Project: order-service
Commit: 7f3a...
First failing step: coverage import
Category: Configuration
Symptom: coverage XML not found
Analysis completeness: Incomplete
Evidence: test task succeeded; report generated at alternate path
Remediation: corrected report path and task dependency
Verification: rerun on same commit; report imported; gate evaluated
Owner: build-platform
~~~

Ví dụ không chứa token hoặc thông tin xác thực. Trong incident thực tế, chỉ đính kèm log đã che secret, dữ liệu cá nhân và thông tin nội bộ không cần thiết.

## 13. Nguyên tắc sửa lỗi theo nhóm nguyên nhân

### Khi lỗi hạ tầng

- Khôi phục runner, network, proxy, registry hoặc dịch vụ.
- Điều chỉnh tài nguyên dựa trên telemetry và nhu cầu thật.
- Kiểm tra health check, capacity và timeout.
- Dùng retry có giới hạn cho lỗi tạm thời; không retry vô hạn.
- Giữ trạng thái phân tích incomplete cho đến khi có kết quả hợp lệ.
- Chạy lại trên cùng commit để tạo bằng chứng nhất quán.

Không dùng retry để che lỗi ổn định hoặc thay đổi code khi chưa có bằng chứng.

### Khi lỗi cấu hình

- So sánh effective configuration với file đã version hóa.
- Kiểm tra project key, URL, source/test scope và report path.
- Xác minh token, scope và quyền trên đúng project.
- Pin scanner/plugin/runtime version tương thích.
- Kiểm tra branch/PR metadata và Git history.
- Validate file cấu hình trước khi chạy phân tích.
- Lưu revision cấu hình và chạy lại cùng commit.

Không tắt rule, mở rộng quyền token hoặc loại trừ file chỉ để làm pipeline xanh.

### Khi có vấn đề chất lượng mã

- Đọc rule và bằng chứng tại vị trí finding.
- Xác minh đường chạy và mức ảnh hưởng.
- Sửa nguyên nhân gốc thay vì chỉ làm mất cảnh báo.
- Bổ sung test phù hợp, đặc biệt cho boundary/error path.
- Chạy analyzer lại trên commit sửa.
- Theo dõi finding có bị tái xuất hiện không.
- Nếu false positive hoặc accepted risk, ghi lý do, người xác nhận, phạm vi và thời hạn xem xét.

Không sửa cấu hình scanner để che một finding có thật.

## 14. Khi nào cần retry, rollback hoặc escalation?

Không phải lỗi nào cũng nên retry ngay.

| Tình huống | Hành động phù hợp |
|---|---|
| Runner tạm thời mất kết nối | Retry có giới hạn sau khi xác nhận runner/network đã phục hồi |
| Registry/server 5xx | Kiểm tra health và request ID; retry theo chính sách |
| Token hết hạn | Cấp/rotate credential theo quy trình rồi chạy lại |
| Sai project key hoặc path | Sửa cấu hình, review thay đổi và chạy lại |
| Analyzer phát hiện finding | Xử lý code hoặc phân loại finding có bằng chứng; không retry để mong gate đổi |
| Gate fail do threshold | Xem điều kiện và dữ liệu; chỉ thay threshold qua quy trình phê duyệt |
| Kết quả không ổn định giữa hai lần chạy | So sánh commit, config, environment và cache; điều tra tính không xác định |
| Không rõ server đã nhận report chưa | Tra cứu task/run ID trước khi upload lại |

Escalate cho đúng nhóm:

- Platform/infra: runner, network, storage, registry, service availability.
- Build/release engineering: build script, dependency resolution, plugin và pipeline configuration.
- Quality engineering: rule profile, baseline, analyzer, report mapping và quality gate.
- Development team: finding, test failure, logic và remediation.
- Security/identity team: token, certificate, permission và policy.

Một incident có thể cần nhiều nhóm, nhưng nên có một owner điều phối và một nguyên nhân gốc được ghi rõ.

## 15. Phòng ngừa phân loại sai trong pipeline

Thiết kế pipeline có thể giúp giảm sự cố và tránh kết luận sai:

- Tách trạng thái build, test, analysis upload, server processing và quality gate.
- Ghi commit SHA, PR key, scanner version và config revision trong log.
- Kiểm tra report tồn tại, không rỗng và thuộc CI run hiện tại trước khi upload.
- Xác nhận scanner đã phân tích đúng số file/module dự kiến.
- Không coi report missing là zero findings.
- Không coi timeout hoặc scanner error là gate passed.
- Dùng token có quyền tối thiểu và kiểm tra expiry.
- Pin version build tool, plugin và analyzer.
- Giữ baseline và phạm vi phân tích ổn định.
- Lưu artifact báo cáo có metadata và thời hạn phù hợp.
- Theo dõi tỷ lệ failure theo runner pool, project và bước pipeline.
- Có clean run hoặc smoke test để phân biệt lỗi do cache với lỗi tái hiện được.

### Theo dõi tỷ lệ lỗi theo nhóm

Nhóm có thể phân loại incident theo tuần hoặc sprint:

- Tỷ lệ job thất bại do runner/network.
- Tỷ lệ scanner failure do credential hoặc cấu hình.
- Tỷ lệ analysis incomplete vì report thiếu.
- Tỷ lệ quality gate failed do finding mới.
- Thời gian trung vị để khôi phục từng nhóm sự cố.
- Tỷ lệ lỗi tái diễn sau khi đã khắc phục.

Cần định nghĩa mẫu số rõ ràng. Ví dụ, tỷ lệ quality gate fail nên tính trên các lần phân tích đã hoàn tất, không trộn với job chưa có kết quả. Mục tiêu là tìm điểm nghẽn của quy trình, không xếp hạng nhóm hoặc cá nhân dựa trên số lỗi thô.

## 16. Checklist phân biệt ba nhóm nguyên nhân

- [ ] Đã xác định bước đầu tiên thất bại và lưu CI run ID.
- [ ] Đã xác nhận runner có khởi động và còn đủ tài nguyên.
- [ ] Đã kiểm tra workspace, filesystem và trạng thái container.
- [ ] Đã kiểm tra DNS, TCP, proxy, TLS và health của dịch vụ liên quan.
- [ ] Đã xác minh token/certificate được truyền đúng và có quyền cần thiết.
- [ ] Đã kiểm tra project key, source/test path, report path và Git metadata.
- [ ] Đã xác minh scanner/plugin/runtime version tương thích.
- [ ] Đã kiểm tra rule profile, quality gate, baseline và exclusions.
- [ ] Đã xác nhận analyzer hoàn tất trên đúng commit và đúng phạm vi.
- [ ] Đã phân biệt report missing với zero findings.
- [ ] Đã phân biệt analysis failure/incomplete với quality gate failed.
- [ ] Finding có rule ID, vị trí và bằng chứng để review.
- [ ] Nguyên nhân gốc, tác động và remediation được ghi riêng.
- [ ] Retry chỉ thực hiện sau khi có lý do và giới hạn rõ.
- [ ] Sau khắc phục, pipeline được chạy lại trên cùng commit hoặc commit được ghi nhận.
- [ ] Kết quả cuối và config revision được lưu để truy vết.
- [ ] Incident được giao đúng nhóm sở hữu và có hành động phòng ngừa.

Phân biệt lỗi hạ tầng, lỗi cấu hình và vấn đề chất lượng mã giúp nhóm phản ứng đúng với nguyên nhân thay vì chỉ xử lý biểu hiện pipeline đỏ. Hãy bắt đầu từ bước thất bại đầu tiên, xác minh môi trường và đầu vào, kiểm tra analyzer đã hoàn tất hay chưa, rồi mới diễn giải finding và quality gate. Khi trạng thái incomplete được tách khỏi gate failed, log gắn với đúng commit và incident có bằng chứng cùng owner, nhóm có thể khôi phục CI nhanh hơn và cải thiện chất lượng mã dựa trên dữ liệu đáng tin cậy.
