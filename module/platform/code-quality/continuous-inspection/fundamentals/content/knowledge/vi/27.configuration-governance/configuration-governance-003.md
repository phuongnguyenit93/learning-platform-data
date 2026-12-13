# Đối chiếu thứ tự ưu tiên giữa cấu hình giao diện và tham số CI

Trong một hệ thống kiểm tra chất lượng mã liên tục, cùng một phân tích có thể nhận cấu hình từ nhiều nơi: giao diện quản trị của nền tảng, thiết lập cấp tổ chức hoặc project, file cấu hình trong repository, build plugin, biến môi trường của pipeline và tham số truyền trực tiếp cho scanner. Những nguồn này có thể cùng khai báo một thuộc tính như phạm vi source, exclusions, branch, pull request, đường dẫn report hoặc chế độ chờ quality gate. Nếu giá trị khác nhau, công cụ phải chọn một giá trị có hiệu lực theo quy tắc ưu tiên của sản phẩm.

Đối chiếu thứ tự ưu tiên giữa cấu hình giao diện và tham số CI giúp nhóm biết **giá trị nào thực sự được áp dụng**, vì sao nó thắng các giá trị khác và ai có quyền thay đổi nó. Việc này đặc biệt quan trọng khi triển khai trên nhiều repository, nhiều runner và nhiều nhánh. Một thiết lập trong giao diện có thể được CI ghi đè ở lần chạy cụ thể; ngược lại, một chính sách được quản lý trên server có thể không cho phép pipeline thay đổi. Quy tắc cụ thể phụ thuộc sản phẩm, phiên bản, loại tham số và cách tích hợp.

Không nên giả định rằng có một thứ tự ưu tiên duy nhất áp dụng cho mọi cấu hình. Cần phân loại từng loại setting, xác minh hành vi của nền tảng, thử nghiệm khi có xung đột và lưu lại cấu hình hiệu lực của từng analysis run. Nhờ đó, nhóm tránh được tình trạng giao diện hiển thị một chính sách nhưng pipeline thực thi một cấu hình khác mà không ai nhận ra.

## Vì sao phải đối chiếu cấu hình giao diện và tham số CI?

Giao diện quản trị thường được dùng để thiết lập chính sách tập trung như quality profile, rule đang bật, quality gate hoặc cấu hình mặc định của project. CI lại cần truyền thông tin cụ thể cho từng lần phân tích: project key, branch/PR, source/test path, report coverage, encoding, đường dẫn build output, scanner mode hoặc thời gian chờ kết quả.

Khi cùng một thuộc tính được khai báo ở nhiều nơi, các tình huống sau có thể xảy ra:

- Giao diện đặt source scope là thư mục **src**, nhưng tham số CI chỉ định **app/src**.
- File cấu hình trong repository loại trừ thư mục **generated**, trong khi pipeline thêm một exclusion khác.
- Giao diện gán quality profile chuẩn, nhưng người vận hành nghĩ rằng biến CI có thể chọn một profile khác.
- Pipeline gửi branch hoặc pull request metadata không khớp với revision đang build.
- Tham số CLI ghi đè giá trị trong file cấu hình nhưng log không cho biết nguồn nào thắng.
- Một runner dùng template mới, runner khác vẫn dùng tham số cũ.
- Thay đổi trên UI chưa được áp dụng do cache, quyền hoặc project đang dùng cấu hình khác.
- Token hoặc tham số nhạy cảm được truyền qua command line và vô tình xuất hiện trong log.

Nếu không biết giá trị hiệu lực, nhóm khó giải thích vì sao hai pipeline phân tích cùng repository nhưng cho kết quả khác nhau. Điều này ảnh hưởng trực tiếp đến coverage, duplication, complexity, finding, quality gate và khả năng so sánh kết quả giữa các lần chạy.

Đối chiếu cấu hình giúp:

1. Xác định nguồn có thẩm quyền cho từng loại setting.
2. Phát hiện xung đột giữa UI, repository, build tool và CI.
3. Bảo đảm các pipeline dùng chính sách nhất quán.
4. Giảm rủi ro ghi đè ngoài ý muốn hoặc thay đổi cấu hình không được review.
5. Tạo bằng chứng để truy vết một kết quả phân tích.
6. Tách lỗi cấu hình khỏi lỗi thực sự trong mã nguồn.

## Phân biệt cấu hình giao diện và tham số CI

Trong bài này, **cấu hình giao diện** là các thiết lập được quản lý qua web UI của nền tảng phân tích hoặc hệ thống quản trị có liên quan. **Tham số CI** là các giá trị pipeline truyền vào scanner, build plugin hoặc bước tích hợp khi chạy một analysis run.

Hai nguồn có vai trò khác nhau:

| Nguồn | Đặc điểm | Ví dụ |
|---|---|---|
| UI cấp tổ chức/server | Thiết lập dùng chung cho nhiều project, do quản trị viên kiểm soát | Quy tắc mặc định, chính sách chung, cấu hình tích hợp |
| UI cấp project | Thiết lập gắn với một project cụ thể | Quality profile được gán, quality gate được chọn, cấu hình project |
| File cấu hình repository | Có thể được version control cùng mã nguồn | Source/test path, exclusions, encoding, report path |
| Build plugin/task | Gắn với lifecycle và thông tin build | Project metadata, module, bytecode, task phân tích |
| Biến môi trường CI | Giá trị theo môi trường hoặc lần chạy, thường được quản lý trong secret/variable store | Token, server URL, branch context, đường dẫn report |
| Tham số CLI | Giá trị truyền trực tiếp lúc gọi scanner | Override một số thuộc tính phân tích, bật chế độ chờ gate |
| Giá trị mặc định của công cụ | Được dùng khi không có nguồn nào đặt giá trị | Default encoding hoặc hành vi mặc định của scanner |

Không phải sản phẩm nào cũng hỗ trợ đầy đủ mọi nguồn. Một số nền tảng không cho phép chọn quality profile qua CLI; một số cho phép truyền tham số phân tích từ nhiều lớp; một số tích hợp build plugin có cơ chế ưu tiên riêng. Cần xác minh tài liệu của đúng sản phẩm và phiên bản trước khi lập chính sách.

### Cấu hình bền vững và tham số theo lần chạy

Cấu hình trên UI thường tồn tại lâu dài và ảnh hưởng đến các lần phân tích tiếp theo cho đến khi được thay đổi. Tham số CI thường chỉ áp dụng trong một pipeline hoặc một job. Tuy nhiên, biến CI có thể đến từ project setting, group setting, organization variable, reusable workflow hoặc template dùng chung, nên vẫn có thể có phạm vi rộng.

Một tham số được truyền từ CI không nhất thiết là tạm thời về mặt quản trị. Nếu nó nằm trong template dùng chung, nó có thể ảnh hưởng hàng trăm repository. Vì vậy, cần ghi rõ cả **nơi khai báo** lẫn **phạm vi áp dụng** của tham số.

### Cấu hình phân tích và chính sách chất lượng

Nên phân biệt hai nhóm lớn:

- **Cấu hình thực thi phân tích:** hướng dẫn scanner tìm mã ở đâu, đọc report nào, dùng metadata branch/PR nào và kết nối server ra sao.
- **Chính sách chất lượng:** xác định rule nào được áp dụng, mức độ cảnh báo, quality profile, quality gate, định nghĩa new code và điều kiện đánh giá.

Nhóm thứ nhất thường có nhiều tham số được truyền từ repository hoặc CI. Nhóm thứ hai thường được quản trị tập trung trên nền tảng, qua UI hoặc API có kiểm soát. Có sản phẩm hỗ trợ override một số phần chính sách bằng tham số phân tích, nhưng không được giả định điều đó đúng cho mọi sản phẩm.

## Không có một thứ tự ưu tiên chung cho mọi thuộc tính

Một mô hình minh họa thường gặp cho các tham số phân tích là:

1. Giá trị mặc định của scanner.
2. Thiết lập toàn cục trên server.
3. Thiết lập cấp project trên server.
4. File cấu hình trong repository.
5. Tham số từ build plugin hoặc biến môi trường.
6. Tham số dòng lệnh được truyền trực tiếp.

Mô hình này chỉ dùng để giải thích cách nhiều lớp có thể cạnh tranh. **Không phải thứ tự chuẩn của mọi sản phẩm.** Có nền tảng xếp biến môi trường ở vị trí khác, có sản phẩm ưu tiên project UI hơn file cấu hình, có thuộc tính không thể override từ CI, và có thuộc tính chỉ được lấy từ server sau khi scanner đăng nhập.

Vì vậy, nhóm phải xây dựng bảng precedence riêng cho từng loại setting và từng sản phẩm. Nếu tài liệu nhà cung cấp không nói rõ, hãy kiểm tra trong môi trường thử nghiệm bằng các giá trị khác nhau có chủ đích và quan sát effective configuration.

### Xác định precedence theo từng setting

Với mỗi setting, cần trả lời:

1. Setting thuộc cấu hình thực thi hay chính sách chất lượng?
2. Các nguồn nào được phép khai báo setting này?
3. Khi có nhiều giá trị, nguồn nào thắng theo tài liệu sản phẩm?
4. Giá trị có được kế thừa từ cấp tổ chức xuống project không?
5. Có thể khóa setting để CI không override không?
6. Nếu giá trị không hợp lệ hoặc xung đột, pipeline fail, cảnh báo hay fallback?
7. Có log hoặc API nào cho biết giá trị hiệu lực và nguồn của nó không?

Nếu không xác định được câu trả lời cho một setting quan trọng, không nên dùng setting đó làm điều kiện gate cho đến khi được kiểm chứng.

## Phân loại setting trước khi so sánh

Một bảng phân loại giúp tránh việc so sánh nhầm hai thuộc tính có vai trò khác nhau.

| Nhóm setting | Ví dụ | Nguồn có thể quản lý | Câu hỏi cần xác minh |
|---|---|---|---|
| Nhận diện project | Project key, organization, project ID | UI, repository config, CI | Giá trị nào định danh project được phân tích? |
| Kết nối server | Server URL, endpoint, certificate | CI, runner config, UI tích hợp | Có nguồn nào override endpoint không? |
| Phạm vi source | Source roots, test roots, inclusions/exclusions | UI, file config, build/CLI | Scope được hợp nhất hay một giá trị thay thế giá trị khác? |
| Build metadata | Bytecode, compile database, module path | Build tool, CI | Scanner cần build trước hay tự suy ra? |
| Coverage/report | Report path, format, test report | File config, build tool, CI | Report nào được đọc và có thuộc đúng revision không? |
| SCM/branch/PR | Branch name, PR key, base/head revision | CI integration, scanner parameters, SCM | Metadata nào được xem là nguồn chính? |
| Rule/profile | Active rules, profile assignment, parameters | Thường là UI/server | CI có được phép override không? |
| Quality gate | Gate assignment, conditions, thresholds | Thường là UI/server | Pipeline chỉ chờ kết quả hay có thể chọn gate? |
| New code definition | Reference branch, version, date | Thường là project/server policy | CI có thể truyền baseline khác không? |
| Kết quả thực thi | Wait for gate, timeout, fail-on-error | CI/CLI/plugin | Giá trị nào quyết định job chờ và trả exit code? |
| Authentication | Token, client secret, certificate | Secret store/CI secure variable | Có bị lộ trong log hoặc command history không? |

Từ “thường” trong bảng không phải cam kết cho mọi sản phẩm. Hãy xác nhận bằng tài liệu và thử nghiệm cụ thể.

## Thứ tự ưu tiên thường gặp đối với tham số phân tích

Với các tham số thuần phân tích, một số công cụ cho phép giá trị ở lớp cụ thể ghi đè lớp tổng quát. Ví dụ, một tham số được đặt trong file cấu hình repository có thể bị thay thế bởi tham số truyền trực tiếp trong lệnh scanner. Một project-level setting trên UI có thể ghi đè giá trị global. Nhưng một số setting lại được hợp nhất theo danh sách, chẳng hạn nhiều path exclusion, hoặc được kế thừa theo cấp.

Do đó, phải phân biệt các phép kết hợp:

- **Override:** giá trị ở nguồn ưu tiên cao thay thế hoàn toàn giá trị ở nguồn thấp.
- **Merge/append:** các giá trị từ nhiều nguồn được gộp lại.
- **Inheritance:** project nhận giá trị mặc định từ cấp tổ chức nếu không có giá trị riêng.
- **Immutable/server-managed:** chỉ nguồn có thẩm quyền trên server mới thay đổi được.
- **Computed:** công cụ tự suy ra giá trị từ CI provider hoặc metadata repository.
- **Fallback:** nếu nguồn ưu tiên không cung cấp giá trị hợp lệ, công cụ dùng nguồn kế tiếp hoặc default.

Không được suy luận từ việc hai danh sách cùng xuất hiện trong log rằng chúng đã được merge. Một số scanner hiển thị giá trị cuối cùng sau khi đã thay thế, một số chỉ hiển thị giá trị đầu vào. Hãy dùng tài liệu hoặc phép thử để xác định semantics.

### Ví dụ minh họa về override

Giả sử repository có cấu hình:

~~~properties
analysis.sources=src/main
analysis.tests=src/test
analysis.exclusions=**/generated/**
~~~

Pipeline gọi scanner với:

~~~text
scanner \
  -Danalysis.sources=services/orders/src \
  -Danalysis.exclusions=**/generated/**,**/fixtures/**
~~~

Nếu sản phẩm quy định tham số CLI override thuộc tính cùng tên trong file cấu hình, source root hiệu lực sẽ là **services/orders/src**. Exclusions có thể được thay thế bằng danh sách mới hoặc được hợp nhất, tùy semantics của sản phẩm. Không nên tự giả định rằng generated vẫn được loại trừ chỉ vì nó có trong file repository; phải kiểm tra cách parser xử lý list và delimiter.

Ví dụ này chỉ minh họa xung đột. Tên thuộc tính và thứ tự ưu tiên cần được thay bằng cú pháp thật của scanner mà nhóm sử dụng.

## Phân biệt UI policy với tham số CI

Một sai lầm thường gặp là cho rằng mọi thiết lập nhìn thấy trên giao diện đều có thể bị thay đổi bằng tham số CI, hoặc mọi tham số CI đều có thể thay đổi chính sách trên server.

### Quality profile và rule activation

Quality profile quyết định tập rule áp dụng cho ngôn ngữ hoặc project. Rule có thể có severity, tham số và trạng thái active/inactive. Những thiết lập này thường được quản lý tập trung trên server để bảo đảm các lần phân tích của project dùng cùng chính sách.

CI có thể truyền một số thông tin để scanner biết project, branch hoặc chế độ phân tích. Điều đó không đồng nghĩa pipeline được phép thay profile hoặc tắt rule. Nếu sản phẩm hỗ trợ chọn profile qua tham số, cần ghi rõ quyền, precedence và audit trail. Nếu không, thay đổi profile phải đi qua UI hoặc API quản trị.

### Quality gate và điều kiện đánh giá

Quality gate chứa điều kiện như coverage trên mã mới, số issue mới hoặc các metric khác. Cần phân biệt:

- **Gate assignment:** project đang được gán vào quality gate nào.
- **Gate conditions:** ngưỡng và metric được dùng để đánh giá.
- **Gate evaluation:** kết quả pass/fail/error của một analysis run.
- **CI wait behavior:** pipeline có chờ kết quả gate hay không, chờ tối đa bao lâu và xử lý exit code thế nào.

Tham số CI có thể điều khiển việc chờ hoặc cách pipeline phản hồi, nhưng không nhất thiết có quyền đổi gate assignment hoặc điều kiện gate. Ví dụ, một cờ yêu cầu chờ quality gate chỉ có thể yêu cầu job chờ kết quả; nó không tự động thay ngưỡng coverage của project.

### New code definition

Định nghĩa mã mới xác định phần code được dùng để đánh giá một số điều kiện quality gate. Đây thường là một phần của chính sách project. Nếu CI truyền baseline hoặc branch metadata khác, cần biết nền tảng dùng giá trị nào và liệu có làm thay đổi cách tính new code hay không.

Không nên thay baseline chỉ để làm quality gate pass. Baseline phải phản ánh chính sách đã thống nhất và được quản trị có kiểm soát.

### Ví dụ phân biệt

| Câu hỏi | Cấu hình UI/server | Tham số CI |
|---|---|---|
| Project dùng profile nào? | Thường là nơi gán profile | Chỉ override nếu sản phẩm có hỗ trợ rõ ràng |
| Rule nào được bật? | Thường quản lý trong profile | Không giả định CI có thể tắt/bật tùy ý |
| Project dùng quality gate nào? | Thường là nơi gán gate | CI thường nhận kết quả hoặc điều khiển việc chờ |
| Gate có ngưỡng coverage bao nhiêu? | Thường là nơi quản lý điều kiện gate | Không giả định scanner CLI thay được ngưỡng |
| Scanner đọc thư mục source nào? | Có thể có default hoặc project setting | CI/file config thường cung cấp build-specific scope |
| Coverage report nằm ở đâu? | Có thể có project default | Build/CI thường biết artifact path cụ thể |
| Pipeline có chờ gate không? | UI có thể có thiết lập tích hợp | CI/CLI thường điều khiển hành vi chờ |

## Xây dựng ma trận precedence chính thức

Đừng chỉ ghi một dòng “CLI ưu tiên cao nhất”. Hãy lập ma trận cho từng thuộc tính, vì precedence và quyền override có thể khác nhau.

| Setting | UI global | UI project | Repository config | Build plugin | CI variable | CLI | Nguồn có thẩm quyền |
|---|---|---|---|---|---|---|---|
| Project identity | Default | Có thể đặt | Có thể có | Có thể truyền | Có thể truyền | Có thể truyền | Theo quy tắc sản phẩm; phải khớp project đã đăng ký |
| Source scope | Có thể có | Có thể có | Thường dùng | Có thể truyền | Có thể truyền | Có thể truyền | Xác minh merge/override theo sản phẩm |
| Coverage report path | Hiếm khi là nguồn duy nhất | Có thể có | Có thể đặt | Thường biết từ build | Có thể truyền | Có thể truyền | Build/CI của revision đang chạy |
| Quality profile | Thường có default | Thường gán tại đây | Không nên tự giả định | Không nên tự giả định | Không nên tự giả định | Chỉ nếu sản phẩm hỗ trợ | Server-side policy hoặc API được quản trị |
| Quality gate assignment | Có thể có default | Thường gán tại đây | Không nên tự giả định | Không nên tự giả định | Không nên tự giả định | Chỉ nếu sản phẩm hỗ trợ | Server-side policy hoặc API được quản trị |
| New code baseline | Có thể có default | Thường cấu hình tại project | Có thể khai báo một số metadata | Có thể truyền branch context | Có thể truyền branch context | Có thể truyền branch context | Theo semantics server/SCM của sản phẩm |
| Wait for gate | Có thể có tích hợp | Có thể có tích hợp | Có thể đặt | Có thể đặt | Có thể đặt | Thường có cờ điều khiển | CI invocation theo cấu hình pipeline |
| Authentication token | Không nên lưu ở UI hiển thị rộng | Không nên lưu dạng plain text | Không commit vào repo | Tránh hardcode | Secret store | Secret injection | Secret manager/CI secure variable |

Các ô “có thể” cần được chuyển thành trạng thái đã xác minh cho sản phẩm cụ thể: **Supported**, **Not supported**, **Overrides**, **Merges**, **Inherited**, **Computed** hoặc **Unknown**. Không để Unknown tồn tại với setting quan trọng khi triển khai production.

### Mẫu registry cho precedence

Nhóm có thể duy trì một registry cấu hình như sau:

~~~yaml
configuration_registry:
  product: quality-platform
  verified_version: "version-tested-by-team"
  settings:
    - key: analysis.sources
      category: analysis-scope
      authoritative_source: repository-or-ci
      precedence:
        - scanner-default
        - organization-ui
        - project-ui
        - repository-config
        - ci-parameter
        - cli-argument
      resolution: override
      conflict_action: warn-and-record
      owner: build-platform

    - key: quality.profile
      category: server-policy
      authoritative_source: project-ui
      precedence:
        - organization-default
        - project-assignment
      resolution: inheritance
      conflict_action: reject-unsupported-override
      owner: code-quality-governance

    - key: quality.gate
      category: server-policy
      authoritative_source: project-ui
      precedence:
        - organization-default
        - project-assignment
      resolution: inheritance
      conflict_action: reject-unsupported-override
      owner: code-quality-governance
~~~

Đây là schema nội bộ minh họa. Không sao chép thứ tự trong ví dụ vào sản phẩm khi chưa xác minh. Registry cần lưu phiên bản tài liệu tham chiếu, ngày thử nghiệm, môi trường thử nghiệm và người xác nhận. Khi nâng scanner hoặc server, cần kiểm tra lại các precedence đã ghi.

## Chọn nguồn có thẩm quyền cho từng nhóm cấu hình

Một cấu hình dễ quản trị khi mỗi setting có một nguồn chính được xác định trước. Các nguồn khác chỉ được cung cấp giá trị khi có mục đích rõ ràng.

### Chính sách tập trung trên UI/server

Thường phù hợp với:

- Quality profile và rule activation.
- Quality gate assignment và điều kiện gate.
- New code definition nếu nền tảng quản lý tập trung.
- Quyền truy cập, project governance và audit.
- Chính sách chung cho tổ chức.

Ưu điểm là quản trị viên có thể cập nhật chính sách đồng bộ mà không phải sửa nhiều repository. Rủi ro là thay đổi UI có thể ảnh hưởng nhiều project cùng lúc và không được review cùng code. Cần có quyền hạn, lịch sử thay đổi, phê duyệt và khả năng truy xuất phiên bản policy.

### Cấu hình theo repository

Thường phù hợp với:

- Source/test roots gắn với cấu trúc project.
- Exclusions cho generated code hoặc thư mục không phải source.
- Encoding và report paths có thể tái lập.
- Cấu hình module và build metadata.

Đặt trong repository giúp cấu hình đi cùng revision, được review qua pull request và có thể tái lập trên máy developer lẫn CI. Tuy nhiên, không nên lưu token hoặc bí mật ở đây. Cũng cần tránh cho mỗi repository tự thay đổi chính sách bảo mật tập trung nếu tổ chức muốn giữ một profile chung.

### Tham số CI và template dùng chung

Thường phù hợp với:

- Server endpoint theo môi trường.
- Token được inject từ secret store.
- Branch/PR metadata do CI provider cung cấp.
- Đường dẫn artifact sau build.
- Chế độ chờ quality gate và timeout.
- Tham số cần thay đổi theo job hoặc runner.

Template CI giúp chuẩn hóa cách gọi scanner. Nhưng nếu template chứa nhiều tham số override, repository có thể khó hiểu vì sao kết quả khác với cấu hình UI. Cần cung cấp log hiệu lực đã lọc secret, tài liệu precedence và cơ chế kiểm tra drift.

### Không đặt cùng một setting ở nhiều nơi nếu không cần

Nếu project key được khai báo trong file repository, template CI và CLI, ba giá trị có thể lệch nhau. Tốt hơn là chọn một nguồn chính và chỉ truyền giá trị từ nguồn đó. Nếu bắt buộc có nhiều lớp, cần quy định precedence và kiểm tra xung đột trước khi chạy scanner.

## Quy trình giải quyết xung đột cấu hình

Khi phát hiện UI và CI đặt khác nhau, không nên tùy tiện sửa một bên. Hãy xử lý theo các bước:

1. Xác định setting key và loại setting.
2. Thu thập tất cả nguồn có thể cung cấp giá trị.
3. Kiểm tra phạm vi kế thừa: global, organization, project, repository, branch hoặc job.
4. Đọc precedence của đúng sản phẩm/phiên bản.
5. Xác định giá trị hiệu lực và nguồn thắng.
6. Kiểm tra giá trị thắng có đúng với mục tiêu và chính sách không.
7. Nếu nguồn thắng không phù hợp, sửa tại nguồn có thẩm quyền.
8. Loại bỏ khai báo trùng hoặc làm rõ lý do cần override.
9. Chạy lại trên cùng commit và xác nhận effective configuration.
10. Lưu kết quả, owner và thay đổi vào audit trail.

Nếu không xác định được precedence, không nên đoán. Tạo một project thử nghiệm, đặt giá trị khác nhau có chủ đích và xác minh bằng log/API hoặc kết quả phân tích. Với setting có ảnh hưởng đến security policy, quality gate hoặc phạm vi source, nên dừng promotion lên production cho đến khi có kết luận.

## Ví dụ 1: UI và CI đặt source scope khác nhau

Một project trên UI có source root mặc định là **src**. Repository có file cấu hình chỉ định **src/main**. Pipeline lại truyền **services/payment/src**.

Trước khi kết luận scanner phân tích thiếu file, nhóm cần xác định:

- Setting có hỗ trợ ở cả ba nguồn không?
- Giá trị từ UI có phải default hay là project override?
- Repository config có được đọc trong working directory hiện tại không?
- CLI có override hay merge danh sách path?
- Scanner đang chạy từ root repository hay thư mục module?
- Log cho biết số file được index và file nào bị loại trừ?

Nếu CLI override file cấu hình, effective source root có thể là **services/payment/src**. Nếu các giá trị được merge, scope có thể rộng hơn dự kiến. Kết quả đúng phải được xác nhận qua effective config hoặc danh sách file scanner đã index.

Sau khi xác minh, nhóm nên chọn một nguồn chính cho source scope. Với monorepo, source root theo module có thể được truyền từ build/CI, nhưng cần ghi rõ mỗi module dùng giá trị nào.

## Ví dụ 2: UI gán quality profile nhưng CI truyền một tham số profile

Project được gán profile **secure-default** trên UI. Pipeline lại truyền tham số giả định **quality.profile=legacy-profile**.

Có ba khả năng:

1. Sản phẩm không hỗ trợ tham số đó; giá trị CI bị bỏ qua hoặc gây lỗi.
2. Sản phẩm cho phép override profile; profile trong CI có thể được áp dụng cho lần chạy.
3. Tham số chỉ hợp lệ trong một mode hoặc edition cụ thể.

Không thể suy luận kết quả chỉ từ tên biến. Nhóm cần đọc tài liệu đúng phiên bản và chạy thử trong project sandbox. Nếu profile là chính sách tập trung, nên loại tham số không được hỗ trợ khỏi template CI và kiểm tra lại profile hiệu lực trong analysis metadata.

## Ví dụ 3: Quality gate assignment và cờ chờ kết quả

Project được gán gate **new-code-policy** trên UI. Pipeline bật cờ yêu cầu chờ quality gate trước khi kết thúc job.

Hai thiết lập này có mục đích khác nhau:

- UI quyết định project được đánh giá theo gate nào và các điều kiện của gate.
- CI quyết định job có chờ kết quả gate hay không và xử lý kết quả trả về thế nào.

Nếu pipeline không chờ, job có thể kết thúc trước khi gate được đánh giá, tùy tích hợp. Điều đó không có nghĩa project đã pass. Nếu pipeline chờ nhưng gate fail, job cần phản ánh trạng thái fail theo policy. Cần kiểm tra hành vi timeout, lỗi kết nối và trạng thái pending để tránh biến “không nhận được kết quả” thành pass.

## Ví dụ 4: Tham số CI làm thay đổi baseline

UI định nghĩa new code theo reference branch **main**, nhưng pipeline truyền branch metadata không đúng hoặc base SHA cũ. Scanner có thể xác định diff sai, dẫn đến số finding new code và coverage new code khác dự kiến.

Nhóm cần kiểm tra:

- CI checkout đúng commit head không?
- Base branch và merge base có được cung cấp đúng không?
- Pipeline có shallow clone khiến thiếu SCM history không?
- PR metadata có bị lấy từ biến của job khác không?
- Server có dùng reference branch đã cấu hình hay giá trị CI truyền vào?

Không được thay baseline tùy tiện để làm quality gate pass. Sửa metadata và chạy lại trên commit chính xác, sau đó lưu cả head, base và analyzed revision.

## Ví dụ 5: Tham số khác nhau giữa hai runner

Hai runner dùng cùng repository và scanner version nhưng một runner lấy CI variable từ group cấp tổ chức, runner còn lại lấy variable ở project. Giá trị exclusions hoặc report path khác nhau.

Để tìm nguyên nhân:

- So sánh template/job definition.
- Kiểm tra variable inheritance và protected variable scope.
- Ghi giá trị không nhạy cảm sau khi resolve.
- So sánh working directory và artifact paths.
- Kiểm tra scanner command thực tế đã được chuẩn hóa.
- Đối chiếu số file được phân tích và report được nhập.

Nên tạo một shared template có version và một bước preflight để phát hiện biến bắt buộc bị thiếu hoặc bị override ngoài chính sách.

## Xác minh precedence bằng thử nghiệm có kiểm soát

Khi tài liệu chưa đủ rõ hoặc hành vi thay đổi theo phiên bản, hãy tạo một thử nghiệm nhỏ thay vì kiểm tra trực tiếp trên project production.

### Thiết kế phép thử

1. Tạo project thử nghiệm có mã nguồn nhỏ và không chứa dữ liệu nhạy cảm.
2. Chọn một setting có thể quan sát được, ví dụ source root hoặc exclusions.
3. Đặt giá trị A trên UI.
4. Đặt giá trị B trong repository config.
5. Đặt giá trị C qua CI variable hoặc build plugin.
6. Đặt giá trị D qua CLI nếu sản phẩm hỗ trợ.
7. Chạy scanner và thu thập effective configuration, log và file thực tế được index.
8. Thay đổi từng nguồn một để xác định quan hệ override/merge/inheritance.
9. Lặp lại trên đúng phiên bản server/scanner và loại pipeline sẽ dùng.
10. Ghi kết quả vào precedence registry.

Không nên thay đổi nhiều nguồn cùng lúc rồi suy luận nguồn thắng từ kết quả cuối. Mỗi lần thử chỉ thay một biến để quan hệ có thể được xác định.

### Ma trận thử nghiệm ví dụ

| Lần thử | UI | Repository | CI | CLI | Mục tiêu |
|---|---|---|---|---|---|
| T1 | A | Không đặt | Không đặt | Không đặt | Xác định giá trị UI/default |
| T2 | A | B | Không đặt | Không đặt | Kiểm tra UI so với file |
| T3 | A | B | C | Không đặt | Kiểm tra CI so với hai nguồn trước |
| T4 | A | B | C | D | Kiểm tra CLI so với CI |
| T5 | A | B | C | Không đặt | Kiểm tra list có merge hay override |
| T6 | Bỏ đặt | Bỏ đặt | Bỏ đặt | Bỏ đặt | Xác định default/fallback |

Với setting server-managed như quality profile hoặc gate, chỉ thử override nếu tài liệu cho phép. Không nên cố tình truyền tham số không được hỗ trợ vào production pipeline.

## Kiểm tra effective configuration và provenance

Kết quả phân tích nên đi kèm thông tin cho biết cấu hình nào đã được áp dụng. Tùy sản phẩm, thông tin này có thể đến từ:

- Scanner log ở chế độ debug.
- Summary của analysis run.
- API trả về metadata project/analysis.
- CI job summary.
- Report manifest do pipeline tạo.
- Audit log thay đổi cấu hình trên server.

Không phải scanner nào cũng hiển thị nguồn của từng giá trị. Nếu công cụ không cung cấp provenance, nhóm có thể tự tạo manifest trước khi chạy, lưu các giá trị đã resolve từ CI và đối chiếu với server settings. Phải tránh ghi token hoặc secret.

### Manifest cấu hình hiệu lực

Một manifest nội bộ có thể ghi:

~~~yaml
analysis_run:
  id: ci-run-1842
  repository: commerce-platform
  revision:
    head: 8f4c2a1
    base: 91d0b73
  scanner:
    name: scanner-cli
    version: 6.x-tested
  configuration:
    project_key:
      effective_value: commerce-payment
      source: ci-template
      precedence_rule: verified-for-product-version
    sources:
      effective_value:
        - services/payment/src
      source: ci-module-parameter
      precedence_rule: verified-cli-over-repository
    quality_profile:
      effective_value: secure-default
      source: project-server-assignment
      precedence_rule: server-managed
    quality_gate:
      effective_value: new-code-policy
      source: project-server-assignment
      precedence_rule: server-managed
    wait_for_gate:
      effective_value: true
      source: ci-template
  inputs:
    coverage_report_status: complete
    scm_metadata_status: complete
  secrets:
    token: "[REDACTED]"
~~~

Đây là ví dụ manifest, không phải định dạng chuẩn của scanner. Chỉ lưu giá trị cần thiết để truy vết. Với secret, chỉ ghi tên biến hoặc trạng thái đã được inject; không ghi giá trị thực, kể cả trong artifact private.

### Lưu cả giá trị và nguồn

Chỉ lưu giá trị hiệu lực là chưa đủ khi cần giải thích tại sao nó được chọn. Nên lưu:

- Setting key.
- Effective value đã được làm sạch.
- Nguồn cung cấp.
- Quy tắc precedence đã xác minh.
- Phạm vi áp dụng.
- Phiên bản công cụ/server.
- Thời điểm resolve.
- Người hoặc pipeline chịu trách nhiệm.

Nếu một giá trị được hợp nhất từ nhiều nguồn, ghi rõ danh sách nguồn và thứ tự merge. Điều này đặc biệt quan trọng với exclusions, rule parameters hoặc danh sách path.

## Phát hiện cấu hình drift

Configuration drift xảy ra khi các project hoặc pipeline lẽ ra dùng cùng chính sách nhưng thực tế khác nhau. Drift có thể đến từ:

- Người quản trị sửa UI trực tiếp mà không cập nhật cấu hình chuẩn.
- Một repository giữ file cấu hình cũ.
- CI template được fork và không nhận cập nhật.
- Biến môi trường khác nhau giữa runner.
- Scanner version khác nhau làm thay đổi cách parse setting.
- Project mới không được gán profile/gate đúng.
- Branch hoặc PR pipeline dùng tham số khác pipeline nhánh chính.

### Các kiểm tra drift hữu ích

- So sánh profile/gate assignment giữa các project cùng loại.
- So sánh hash hoặc version của repository config.
- So sánh scanner version và CI template version.
- Kiểm tra effective config của các pipeline đại diện.
- Phát hiện setting quan trọng bị khai báo ở nhiều nguồn.
- Phát hiện biến CI không còn được sử dụng hoặc không còn có owner.
- Kiểm tra project không có baseline hoặc scope rõ ràng.

Không phải mọi khác biệt đều là drift. Một module có thể cần source scope hoặc exclusions riêng. Khác biệt hợp lệ cần có lý do, owner và tài liệu; khác biệt không được giải thích mới là dấu hiệu cần xử lý.

## Quyền hạn và kiểm soát thay đổi cấu hình

Vì UI có thể tác động nhiều project và CI template có thể ảnh hưởng nhiều repository, quyền thay đổi cần được phân chia rõ.

| Vai trò | Trách nhiệm |
|---|---|
| Platform administrator | Quản lý server, quyền, tích hợp và cấu hình toàn cục |
| Quality governance owner | Quản lý quality profile, gate, rule policy và chuẩn new code |
| Repository maintainer | Review file cấu hình gắn với cấu trúc mã và module |
| CI/platform engineer | Quản lý template, biến môi trường, runner và scanner invocation |
| Security owner | Phê duyệt policy bảo mật, secret handling và ngoại lệ có rủi ro |
| Developer/team owner | Xác nhận phạm vi project, xử lý finding và phản hồi cấu hình không phù hợp |

Không nên cấp quyền quản trị toàn cục cho mọi developer chỉ để họ có thể thay đổi một source path. Tương tự, không nên cho pipeline dùng credential có quyền sửa policy nếu pipeline chỉ cần gửi kết quả phân tích.

### Thay đổi UI cần có audit

Khi thay đổi quality profile, gate hoặc project assignment, cần ghi:

- Giá trị trước và sau.
- Người thực hiện.
- Lý do và ticket/PR liên quan.
- Phạm vi project bị ảnh hưởng.
- Thời điểm hiệu lực.
- Kế hoạch rollback.
- Kết quả kiểm tra sau thay đổi.

Nếu sản phẩm có API quản trị, có thể đưa thay đổi vào quy trình Infrastructure as Code hoặc job quản trị có review. Không nên dùng API để bỏ qua audit hoặc quyền phê duyệt.

### Thay đổi tham số CI cần review

Các thay đổi trong template hoặc tham số scanner có thể thay đổi phạm vi phân tích và kết quả gate. Nên review như một thay đổi build quan trọng:

- Ai yêu cầu thay đổi?
- Setting nào bị ảnh hưởng?
- Nguồn precedence có thay đổi không?
- Có ảnh hưởng đến tất cả repository dùng template không?
- Có test trên project sandbox không?
- Có thể rollback nhanh không?

## Bảo vệ secret khi truyền tham số CI

Token và credential là một trường hợp đặc biệt. Không nên đặt secret trong UI có nhiều người xem, file cấu hình repository hoặc command line theo cách có thể bị ghi vào process log.

Thực hành nên áp dụng:

- Lưu token trong secret manager hoặc secure variable store của CI.
- Dùng quyền tối thiểu cần cho thao tác phân tích.
- Không commit token vào repository.
- Tránh echo toàn bộ command line nếu chứa secret.
- Dùng cơ chế masking và kiểm tra log sau khi chạy.
- Xoay vòng token theo chính sách.
- Thu hồi token khi pipeline hoặc project không còn sử dụng.
- Không đưa secret vào manifest effective configuration.

Nếu scanner hỗ trợ đọc token từ environment variable hoặc secure file, ưu tiên cách được sản phẩm khuyến nghị. Việc truyền token bằng CLI có thể làm lộ qua process listing hoặc log ở một số môi trường; phải đánh giá cách triển khai cụ thể.

## Xử lý lỗi và xung đột theo mức độ quan trọng

Không phải mọi xung đột cấu hình đều cần làm pipeline fail. Phản ứng nên phụ thuộc mức độ ảnh hưởng:

| Tình huống | Phản ứng gợi ý |
|---|---|
| Project key không khớp project được cấp quyền | Fail sớm, tránh phân tích nhầm project |
| Scanner không biết nguồn nào thắng cho source scope | Fail hoặc yêu cầu xác minh trong môi trường thử nghiệm |
| Quality profile/gate bị thay đổi trái chính sách | Chặn promotion hoặc báo lỗi quản trị |
| Coverage report path không tồn tại | Đánh dấu missing/error; không coi coverage là 0 hoặc pass |
| Branch/PR metadata thiếu | Báo lỗi hoặc chạy theo chế độ đã quy định rõ |
| CI variable tùy chọn bị thiếu | Dùng fallback đã được phê duyệt và ghi log |
| Scanner version không nằm trong dải hỗ trợ | Fail preflight hoặc cảnh báo theo policy |
| Setting style không quan trọng bị trùng | Cảnh báo và tạo việc dọn cấu hình |

Với setting có thể làm bỏ sót mã hoặc làm yếu policy bảo mật, ưu tiên fail closed hoặc yêu cầu xác minh. Với setting không ảnh hưởng đến độ tin cậy của kết quả, có thể cảnh báo và tiếp tục theo fallback đã được phê duyệt.

## Quy trình preflight cấu hình trong CI

Trước khi chạy scanner, pipeline có thể thực hiện một bước preflight để kiểm tra các giá trị bắt buộc và nguồn của chúng.

Preflight nên:

1. Xác nhận project/repository identity.
2. Xác nhận scanner version và endpoint.
3. Kiểm tra branch/PR metadata và revision.
4. Đọc file cấu hình repository đúng working directory.
5. Resolve các biến CI bắt buộc.
6. Xác định setting nào bị override và nguồn thắng.
7. Kiểm tra source/test paths và report paths.
8. Xác nhận quality profile/gate assignment theo API hoặc metadata nếu có.
9. Kiểm tra secret đã được inject mà không in giá trị.
10. Ghi manifest đã loại bỏ dữ liệu nhạy cảm.
11. Dừng pipeline nếu có xung đột nghiêm trọng chưa được giải quyết.

### Ví dụ pseudocode preflight

~~~text
load repository configuration
load approved CI template parameters
load server-managed project policy metadata

for each required setting:
    candidates = collect values from allowed sources
    rule = lookup verified precedence for this product version
    effective = resolve(candidates, rule)

    if effective is missing or invalid:
        fail preflight with setting name and source details

    if conflict violates governance policy:
        fail preflight and report the conflicting sources

    record sanitized effective value and winning source

verify project, revision, scope and required reports
write sanitized analysis manifest
start scanner
~~~

Pseudocode mô tả logic quản trị, không phải lệnh có thể chạy trực tiếp. Cần triển khai bằng script hoặc chức năng của CI hiện có, đồng thời bảo đảm log không chứa token hay secret.

## Quy trình xử lý thay đổi precedence khi nâng cấp công cụ

Nâng scanner, server hoặc plugin có thể thay đổi:

- Tên tham số hoặc cú pháp.
- Nguồn cấu hình được hỗ trợ.
- Thứ tự override.
- Cách merge danh sách.
- Cách suy ra branch/PR metadata.
- Giá trị mặc định.
- Cách xử lý tham số không hợp lệ.

Trước khi nâng cấp:

1. Lưu phiên bản scanner/server/plugin hiện tại.
2. Lưu precedence registry và manifest của các pipeline đại diện.
3. Đọc release notes và migration guide.
4. Chạy ma trận xung đột trên project sandbox.
5. So sánh effective configuration giữa phiên bản cũ và mới.
6. Kiểm tra scope, finding, coverage và quality gate trên cùng commit.
7. Cập nhật template/config nếu có thay đổi.
8. Review và phê duyệt precedence registry mới.
9. Triển khai thử trên một số repository.
10. Mở rộng sau khi kết quả và audit được xác nhận.

Không nên chỉ xác nhận scanner chạy thành công. Scanner có thể chạy nhưng dùng một source scope khác hoặc bỏ qua tham số cũ mà không làm job fail.

## Những sai lầm thường gặp

- **Cho rằng CLI luôn có ưu tiên cao nhất:** bỏ qua các setting server-managed hoặc quy tắc riêng của sản phẩm.
- **Cho rằng UI luôn thắng CI:** không nhận ra tham số phân tích có thể override giá trị project.
- **Dùng một thứ tự cho mọi setting:** không phân biệt override, merge, inheritance và computed value.
- **Nhầm quality gate với wait flag:** pipeline chờ kết quả không có nghĩa nó chọn hoặc thay đổi gate.
- **Nhầm profile assignment với scanner mode:** một tham số runtime không nhất thiết thay được rule policy.
- **Khai báo cùng setting ở nhiều nơi:** tạo xung đột khó truy vết.
- **Không kiểm tra working directory:** scanner đọc nhầm file cấu hình hoặc report path.
- **Không kiểm tra biến kế thừa:** group/project variable làm runner nhận giá trị khác dự kiến.
- **Không lưu effective configuration:** không thể giải thích kết quả sau vài tuần.
- **In toàn bộ command line:** có thể làm lộ token hoặc credential.
- **Coi missing report là metric bằng 0:** quality gate có thể đánh giá sai.
- **Không thử nghiệm sau nâng cấp:** precedence hoặc default thay đổi mà không được phát hiện.
- **Tự ý sửa UI để làm pipeline pass:** thay đổi chính sách không qua review.
- **Không có owner cho CI template:** các repository dần lệch cấu hình.
- **Không phân biệt drift hợp lệ và drift không kiểm soát:** hoặc chặn mọi tùy biến cần thiết, hoặc bỏ qua sai lệch nguy hiểm.

## Quy trình quản trị precedence có thể áp dụng

Một quy trình ngắn gọn để duy trì cấu hình nhất quán:

1. **Kiểm kê setting:** liệt kê các thuộc tính từ UI, repository, build tool và CI.
2. **Phân loại:** xác định setting là execution config, server policy, secret hay metadata.
3. **Chọn nguồn có thẩm quyền:** chỉ định owner và phạm vi cho từng setting.
4. **Xác minh precedence:** đọc tài liệu và thử nghiệm đúng phiên bản sản phẩm.
5. **Ghi registry:** lưu precedence, semantics override/merge, conflict action và bằng chứng.
6. **Chuẩn hóa khai báo:** loại bỏ giá trị trùng hoặc tạo cơ chế override có chủ đích.
7. **Thêm preflight:** phát hiện missing, invalid và conflict trước scanner.
8. **Lưu effective config:** ghi giá trị đã làm sạch, nguồn thắng và analysis ID.
9. **Kiểm tra drift:** so sánh UI policy, repository config và CI template định kỳ.
10. **Review thay đổi:** yêu cầu phê duyệt khi sửa setting có ảnh hưởng đến scope, profile hoặc gate.
11. **Kiểm tra sau nâng cấp:** chạy lại ma trận precedence và so sánh cùng commit.
12. **Rà soát quyền:** giới hạn người có thể sửa policy, template và secret.

## Checklist đối chiếu UI và CI

- [ ] Đã xác định đúng sản phẩm, server version, scanner version và plugin version.
- [ ] Đã liệt kê setting quan trọng được khai báo trên UI, repository, build tool và CI.
- [ ] Mỗi setting đã được phân loại là execution config, server policy, secret hay metadata.
- [ ] Đã xác định nguồn có thẩm quyền và owner cho từng setting.
- [ ] Đã xác minh precedence theo tài liệu hoặc thử nghiệm có kiểm soát.
- [ ] Đã phân biệt override, merge, inheritance, computed và fallback.
- [ ] Đã xác minh quality profile và rule activation đang có hiệu lực.
- [ ] Đã xác minh quality gate assignment và điều kiện gate.
- [ ] Đã phân biệt gate assignment với hành vi chờ gate của CI.
- [ ] Source/test scope, exclusions và report paths khớp repository đang phân tích.
- [ ] Branch, PR, base/head SHA và new-code baseline được xác định đúng.
- [ ] Không có tham số trùng hoặc override không được giải thích.
- [ ] Preflight phát hiện setting bắt buộc bị thiếu hoặc xung đột nghiêm trọng.
- [ ] Effective configuration được lưu cùng analysis ID và nguồn thắng.
- [ ] Manifest và log không chứa token, password hoặc secret.
- [ ] UI changes và CI template changes có owner, review và audit.
- [ ] Có kiểm tra drift giữa các project, runner và branch pipeline.
- [ ] Đã chạy lại kiểm chứng khi nâng scanner, server hoặc plugin.

## Kết luận

Đối chiếu thứ tự ưu tiên giữa cấu hình giao diện và tham số CI giúp nhóm biết giá trị nào thực sự điều khiển mỗi lần phân tích và ai có quyền thay đổi giá trị đó. Cần phân biệt cấu hình thực thi như source scope, report path và branch metadata với chính sách server như quality profile, rule activation, quality gate và new code definition. Precedence có thể khác theo từng thuộc tính và từng sản phẩm; các giá trị có thể được override, merge, kế thừa, tính toán hoặc chỉ được quản lý ở server. Vì vậy, nhóm cần xác minh bằng tài liệu và thử nghiệm có kiểm soát, duy trì precedence registry, chọn nguồn có thẩm quyền, kiểm tra xung đột trước khi chạy và lưu effective configuration đã loại bỏ secret cùng provenance của analysis run. Khi có preflight, audit và kiểm tra drift, pipeline sẽ áp dụng chính sách nhất quán hơn và các kết quả coverage, duplication, complexity, finding cùng quality gate có thể được giải thích và truy vết rõ ràng.
