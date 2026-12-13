# Phát hiện phân tích rỗng hoặc tập kiểm thử không được chạy

Một pipeline continuous inspection có thể kết thúc với trạng thái xanh nhưng không thực sự kiểm tra mã nguồn. Scanner có thể phân tích không file nào, build có thể bỏ qua test, test runner có thể tìm thấy zero test, hoặc coverage report có thể rỗng. Nếu pipeline chỉ kiểm tra exit code và coi không có finding là thành công, một lần chạy thiếu bằng chứng có thể bị hiểu nhầm thành mã đạt chất lượng.

Độ tin cậy của kết quả phụ thuộc vào việc xác minh toàn bộ chuỗi bằng chứng: đúng revision được checkout, đúng source scope được phân tích, build tạo artifact mới, test suite được phát hiện và thực thi, coverage report được tạo từ lần chạy đó, scanner xử lý đúng project/branch và quality gate đánh giá kết quả cuối. Mỗi bước cần có điều kiện xác nhận rõ ràng.

Nguyên tắc quan trọng là phân biệt **không có vấn đề được phát hiện** với **không có dữ liệu để phát hiện vấn đề**. Một analysis hợp lệ có thể có zero finding; một analysis rỗng hoặc test không chạy là thiếu bằng chứng và phải được báo riêng.

## 1. Phân biệt các trạng thái dễ bị nhầm

Những trạng thái dưới đây không tương đương:

| Trạng thái | Ý nghĩa | Có thể kết luận chất lượng đạt không? |
| --- | --- | --- |
| Analysis hoàn tất, có source được phân tích, zero finding | Scanner đã xử lý phạm vi hợp lệ và không phát hiện finding theo rule đang bật. | Có thể đánh giá theo gate và các bằng chứng còn lại. |
| Analysis hoàn tất, có source, finding bằng zero | Có dữ liệu phân tích và kết quả không có finding. | Có, nếu scope, rule và revision đúng. |
| Analysis hoàn tất nhưng zero source files | Scanner chạy nhưng không có file nguồn được đưa vào phân tích. | Không; cần xác minh scope hoặc điều kiện hợp lệ của project. |
| Không tạo analysis task | Scanner chưa gửi hoặc chưa khởi tạo phân tích. | Không; thiếu kết quả. |
| Analysis pending hoặc timeout | Server chưa trả kết quả cuối hoặc pipeline ngừng chờ. | Không; trạng thái chưa hoàn tất. |
| Analysis failed | Scanner hoặc server báo lỗi. | Không; xử lý lỗi trước khi đánh giá gate. |
| Test task skipped | Pipeline không chạy test task theo điều kiện hoặc cấu hình. | Không thể coi là test pass. |
| Test task chạy, zero tests discovered | Runner hoạt động nhưng không tìm thấy test nào. | Không; cần xác minh discovery/filter. |
| Test task chạy, tất cả tests skipped/aborted | Test được phát hiện nhưng không thực thi assertion như mong đợi. | Không; cần xem nguyên nhân skip. |
| Test chạy, zero failures | Có test thực thi và không thất bại. | Có thể xem là test pass nếu số lượng và phạm vi đúng. |
| Coverage report không tồn tại hoặc rỗng | Không có dữ liệu coverage để nhập hoặc dữ liệu không đủ. | Không; không được diễn giải thành coverage 100% hay đạt gate. |

Một con số zero chỉ có ý nghĩa khi biết nó là zero của đại lượng nào. Zero finding sau khi phân tích hàng nghìn file khác hoàn toàn zero finding vì scanner không nhận được source nào.

## 2. Chuỗi bằng chứng cần xác minh

Để kết quả đáng tin cậy, hãy kiểm tra theo chuỗi từ revision đến quality gate:

~~~text
Checkout đúng commit
        |
        v
Xác minh source scope và module
        |
        v
Build production + test source
        |
        v
Phát hiện đúng test suites
        |
        v
Thực thi tests và lưu test reports
        |
        v
Tạo coverage execution data + XML report
        |
        v
Scanner phân tích source + bytecode
        |
        v
Server hoàn tất analysis
        |
        v
Xác minh report, revision và file counts
        |
        v
Đánh giá quality gate
~~~

Mỗi mũi tên là một phụ thuộc. Nếu test task bị skip, coverage report có thể không được tạo. Nếu build không compile generated source, scanner có thể bỏ sót một phần mã. Nếu scanner phân tích nhầm branch hoặc source scope, kết quả không đại diện cho commit đang được kiểm tra.

Không nên chỉ kiểm tra job cuối cùng có exit code bằng zero. Cần xác nhận từng bằng chứng bắt buộc đã được tạo và thuộc đúng revision.

## 3. Phát hiện scanner analysis rỗng

Analysis rỗng có thể xảy ra dù scanner command trả về thành công. Nguyên nhân thường nằm ở source scope, project metadata, checkout, filter hoặc cách gọi scanner.

### 3.1. Các dấu hiệu cảnh báo

- Số source files analyzed bằng zero hoặc thấp bất thường.
- Số lines of code bằng zero hoặc giảm đột ngột.
- Scanner log báo không tìm thấy source file phù hợp.
- Project key hoặc branch khác với dự kiến.
- Source/test directories không tồn tại trong workspace.
- Tất cả file bị loại bởi exclusions hoặc ignore patterns.
- Scanner nhận sai working directory hoặc base directory.
- Build tool không cung cấp project model hoặc compile metadata cần thiết.
- Analysis task được tạo nhưng không có file/component được index.
- Dashboard hiển thị kết quả cũ dù pipeline vừa chạy.

Không phải công cụ nào cũng có một metric duy nhất tên là analyzed files. Hãy dùng log, scanner context, component count, source count và project metadata mà công cụ cung cấp. Ghi lại cách đếm theo từng tool/version.

### 3.2. Kiểm tra source directory và working directory

Trước khi scan, pipeline nên kiểm tra:

1. Workspace đang ở đúng repository root.
2. Commit SHA được checkout đúng với event đang kích hoạt.
3. Source directories tồn tại.
4. Các file nguồn nằm trong phạm vi được khai báo.
5. Build tool nhận diện đúng module và source set.
6. Scanner được chạy từ thư mục hoặc project context phù hợp.

Một cấu hình scanner dùng đường dẫn tương đối có thể hoạt động trên máy developer nhưng thất bại trong CI nếu working directory khác. Hãy in đường dẫn tuyệt đối và danh sách source roots vào log để chẩn đoán.

### 3.3. Kiểm tra exclusions và inclusions

Một pattern loại trừ rộng có thể khiến toàn bộ source bị bỏ qua. Ví dụ, exclusion áp dụng nhầm cho package gốc, glob không khớp như dự kiến hoặc cấu hình source/test scope bị đảo.

Hãy kiểm tra:

- Pattern nào đang loại file?
- Pattern được áp dụng cho source, test, coverage hay duplication?
- Có cấu hình từ project, server và command line cùng lúc không?
- Có override từ branch hoặc module không?
- Số file trước và sau khi áp dụng filter là bao nhiêu?

Không sửa bằng cách xóa toàn bộ exclusions ngay lập tức. Hãy xác định pattern gây ra zero source và thu hẹp nó tới đúng phạm vi cần thiết.

### 3.4. Kiểm tra project và branch identity

Scanner có thể gửi kết quả tới nhầm project key, branch hoặc pull request. Khi đó pipeline có thể báo analysis thành công nhưng dashboard cần xem lại vẫn hiển thị kết quả cũ.

Mỗi analysis nên lưu:

- Repository URL hoặc repository identity.
- Project key.
- Branch hoặc pull request ID.
- Commit SHA.
- Scanner task/analysis ID.
- Thời điểm bắt đầu và hoàn tất.

Sau khi server xử lý xong, truy vấn đúng task ID và xác minh metadata trả về. Không chỉ tìm dashboard theo tên project chung rồi kết luận đó là kết quả của lần chạy hiện tại.

## 4. Phân biệt zero finding hợp lệ và analysis rỗng

Đây là kiểm tra cốt lõi của độ tin cậy.

| Bằng chứng | Zero finding hợp lệ | Analysis rỗng/không đáng tin |
| --- | --- | --- |
| Analysis task | Có task ID và trạng thái completed. | Không có task, pending, failed hoặc task không thuộc revision hiện tại. |
| Source files | Số file phù hợp với scope và baseline của project. | Zero file hoặc số lượng giảm bất thường. |
| Components/modules | Các module mong đợi đều được index. | Module quan trọng bị thiếu hoặc toàn bộ project không có component. |
| Rule/profile | Rule bắt buộc được bật và profile đúng. | Profile rỗng, sai ngôn ngữ hoặc rule bị tắt. |
| Revision | Đúng commit SHA cần kiểm tra. | SHA cũ, branch khác hoặc metadata không xác định. |
| Log | Có thông tin scan và thống kê file/component. | Log báo skip, no files, invalid path hoặc thiếu thông tin. |
| Gate | Gate được tính trên analysis hiện tại. | Gate cũ, không có kết quả hoặc mặc định pass khi thiếu dữ liệu. |

Một project nhỏ hoặc một module mới có thể hợp lệ khi không có finding. Số lượng file thấp không tự động chứng minh lỗi. Hãy so với expected scope, lịch sử và manifest của module.

### 4.1. Dùng ngưỡng cảnh báo theo baseline

Có thể đặt ngưỡng cảnh báo cho số file được phân tích, nhưng không nên dùng một con số cố định cho mọi repository. Ví dụ, module có 20 file Java và module có 20.000 file Java có expected count khác nhau.

Nên xác định:

- Expected source roots theo module.
- Số file hoặc component thường được phân tích.
- Mức giảm tối đa có thể chấp nhận giữa các lần chạy.
- Những thay đổi hợp lệ như xóa module, chuyển ngôn ngữ hoặc đổi source scope.
- Owner phê duyệt khi expected scope thay đổi.

Nếu số file giảm mạnh, yêu cầu review thay vì tự động kết luận scanner hỏng. Khi scope thay đổi có chủ đích, cập nhật baseline/manifest cùng lý do và thời điểm.

### 4.2. Không dùng finding count làm chỉ báo duy nhất

Finding count có thể giảm vì:

- Mã đã được sửa.
- Rule bị tắt hoặc profile đổi.
- Source scope bị thu hẹp.
- Scanner không nhận diện được ngôn ngữ.
- Analysis chỉ chạy trên một phần module.
- Finding lifecycle được cập nhật hoặc deduplicate.

Vì vậy, cần theo dõi cùng lúc source files, lines/components, rule coverage, tool version, revision và analysis status.

## 5. Phát hiện tập kiểm thử không được chạy

Một pipeline có thể build thành công nhưng không chạy test. Điều này xảy ra khi test task không được gọi, test discovery không tìm thấy test, filter loại hết test, profile build bỏ qua test hoặc CI chỉ chạy một task compile.

### 5.1. Các dấu hiệu thường gặp

- Test job bị skipped hoặc không xuất hiện trong workflow.
- Build chỉ chạy compile/package mà không chạy test lifecycle.
- Test runner báo zero tests found/discovered.
- Test report không được tạo.
- Test report tồn tại nhưng không có testcase.
- Tổng số tests giảm đột ngột so với baseline.
- Tất cả tests bị skipped, aborted hoặc disabled.
- Unit tests chạy nhưng integration tests không chạy.
- Test source không được compile hoặc không nằm trong test source set.
- Test filter, tag hoặc naming convention không khớp.
- CI condition chỉ chạy test trên một số branch hoặc event.

### 5.2. Phân biệt các bước test

| Bước | Điều cần xác minh |
| --- | --- |
| Test source discovery | Build tool có nhận diện đúng thư mục test không? |
| Test compilation | Test classes có được compile từ revision hiện tại không? |
| Test discovery | Runner có tìm thấy các test method/class dự kiến không? |
| Test execution | Test thực sự được gọi và chạy hay chỉ được phát hiện? |
| Test result | Bao nhiêu passed, failed, skipped, aborted và total? |
| Report publication | XML/HTML report có được tạo và upload không? |
| Coverage collection | Agent có được gắn vào đúng JVM/test task và ghi execution data không? |

Một bước có thể thành công trong khi bước tiếp theo thất bại. Ví dụ test compilation pass nhưng test discovery zero; test discovery có kết quả nhưng tất cả tests bị skip vì điều kiện runtime.

### 5.3. Số lượng test bằng zero không phải pass

Một số build tool hoặc runner có thể trả exit code zero khi không có test được phát hiện, tùy cấu hình. Nếu pipeline chỉ dựa vào exit code, việc đổi tên test hoặc thay đổi include pattern có thể khiến toàn bộ test biến mất mà job vẫn xanh.

Đặt điều kiện rõ ràng:

- Test suite bắt buộc phải được gọi.
- Có số lượng test được phát hiện tối thiểu theo expected inventory hoặc baseline.
- Có ít nhất một test thực thi khi suite được kỳ vọng không rỗng.
- Tỷ lệ skipped/aborted vượt ngưỡng phải được cảnh báo hoặc chặn.
- Test report phải có metadata và testcase records hợp lệ.

Không nên yêu cầu mọi project luôn có ít nhất một test nếu có module thuần tài nguyên hoặc module không có test theo thiết kế. Khi đó, module cần một khai báo ngoại lệ có owner, lý do, phạm vi và thời hạn review.

## 6. Kiểm tra Maven Surefire và Failsafe

Trong dự án Maven, cần phân biệt các lifecycle phase và plugin thực thi test.

- Maven Surefire thường chạy unit tests trong test phase.
- Maven Failsafe thường chạy integration tests qua integration-test và verify.
- Maven Compiler Plugin compile production/test source theo source roots.
- Một lệnh chỉ chạy compile hoặc package với cấu hình lifecycle đặc biệt có thể không thực thi đầy đủ test như nhóm mong đợi.

### 6.1. Xác nhận Surefire thực sự chạy

Kiểm tra:

- Maven command có đi qua test phase hoặc phase cao hơn phù hợp không?
- Surefire plugin có bị skip qua property hoặc profile không?
- Include/exclude patterns có tìm đúng test class không?
- Test framework provider có tương thích với JUnit/TestNG version không?
- Test report có được tạo trong thư mục reports của Surefire không?
- Report có testcase thực thi và trạng thái pass/fail/skip không?

Các property skip có thể được cấu hình từ POM, profile, command line hoặc biến môi trường CI. Đừng chỉ tìm một chỗ trong POM; kiểm tra command thực tế và effective configuration.

### 6.2. Xác nhận Failsafe thực sự chạy

Integration test thường có lifecycle riêng. Kiểm tra:

- Failsafe plugin có được khai báo và bind vào phase đúng không?
- Pipeline có gọi verify sau integration-test không?
- Naming convention hoặc include pattern có khớp test classes không?
- Environment/service dependencies có sẵn để test chạy không?
- Integration test report có được tạo và có testcase không?
- Có bước cleanup hoặc failure handling làm report không được publish không?

Nếu unit test chạy nhưng integration test bị bỏ qua, không được gắn nhãn toàn bộ test suite là pass. Báo cáo cần tách rõ test suite nào đã chạy và suite nào chưa có bằng chứng.

### 6.3. Kiểm tra report Surefire/Failsafe

Các report XML thường chứa suite name, số tests, failures, errors và skipped. Có thể kiểm tra tổng hợp:

~~~text
Surefire:
  suites discovered: 12
  tests: 146
  failures: 0
  errors: 0
  skipped: 2

Failsafe:
  suites discovered: 4
  tests: 28
  failures: 0
  errors: 0
  skipped: 0
~~~

Số liệu trên chỉ minh họa. Điều quan trọng là pipeline phải đọc report của đúng run và đối chiếu với expected suites. Không nên chỉ kiểm tra file report tồn tại vì file cũ có thể còn sót từ build trước.

## 7. Kiểm tra Gradle test tasks

Với Gradle, task graph cho biết test task có được lập lịch và thực thi không. Java plugin thường có task test cho source set test; integration test hoặc test suite bổ sung có thể dùng task riêng.

Kiểm tra:

- Task test có nằm trong task graph không?
- Task có trạng thái skipped, up-to-date hay executed?
- Có dùng --tests filter hoặc tag filter làm zero test không?
- Test framework đã được cấu hình đúng chưa?
- Test source set có được compile và gắn vào test task không?
- Task integrationTest/custom suite có được gọi riêng không?
- Test reports và binary results có được tạo từ run hiện tại không?

Trạng thái UP-TO-DATE có thể hợp lệ nếu Gradle xác định output còn đúng theo input và cache. Nhưng nếu yêu cầu kiểm tra bằng chứng mới cho từng commit hoặc có môi trường ngoài ảnh hưởng test, hãy hiểu rõ input/output tracking và cache behavior. Không nên mặc định mọi task UP-TO-DATE là test đã được thực thi lại.

### 7.1. Kiểm tra test task bị skip

Một task có thể bị skip do:

- Điều kiện onlyIf không thỏa.
- Exclude task hoặc command chỉ gọi task compile.
- CI workflow condition bỏ qua job.
- Test suite không có source hoặc không có test được discovery.
- Cấu hình build theo branch/profile.
- Task dependency không được khai báo đúng.

Log cần phân biệt task không được lập lịch, task được lập lịch nhưng skipped, task up-to-date và task thực sự executed. Các trạng thái này có ý nghĩa khác nhau khi chứng minh test evidence.

## 8. Kiểm tra coverage report rỗng hoặc không hợp lệ

Coverage report rỗng có thể do test không chạy, agent không được gắn, execution data không được ghi, report task không chạy hoặc class files không khớp với report.

### 8.1. Các trạng thái coverage

| Trạng thái | Diễn giải |
| --- | --- |
| Report hợp lệ, có class/source và counters | Có dữ liệu để đánh giá coverage. |
| Report tồn tại nhưng không có class/counter | Có thể không có dữ liệu hoặc report generation sai. |
| Report không tồn tại | Test/report task chưa chạy, lỗi hoặc output path sai. |
| Execution data không tồn tại | Coverage agent có thể chưa được gắn hoặc không ghi dữ liệu. |
| Execution data có nhưng report rỗng | Class files không khớp, dữ liệu không tương thích hoặc report task sai cấu hình. |
| Report có timestamp cũ | Có nguy cơ đang dùng report từ build trước. |
| Report không khớp revision | Không thể dùng làm bằng chứng coverage cho commit hiện tại. |

Không diễn giải report thiếu thành 0% coverage hoặc 100% coverage. Trạng thái đúng là unknown/unavailable cho đến khi có report hợp lệ.

### 8.2. Chuỗi kiểm tra JaCoCo

Trong dự án Java dùng JaCoCo, kiểm tra lần lượt:

1. Agent được gắn vào đúng test JVM hoặc task.
2. Test task có thực thi và hoàn tất.
3. Execution data file được tạo hoặc cập nhật trong workspace hiện tại.
4. Report task chạy sau test task.
5. XML report có package/class/source/counter theo phạm vi dự kiến.
6. Report dùng đúng production class files.
7. Scanner import đúng đường dẫn report và ghi nhận import thành công.

Với nhiều test task, cần xác minh execution data được hợp nhất đúng. Integration test chạy trong JVM khác có thể cần agent riêng. Không giả định JaCoCo tự thu thập coverage từ mọi tiến trình hoặc service bên ngoài.

### 8.3. Kiểm tra freshness và revision

Để tránh dùng report cũ:

- Dùng workspace sạch hoặc xóa output report trước khi tạo report mới theo cơ chế an toàn của build.
- Gắn report với commit SHA, build ID và test task.
- Ghi timestamp tạo report.
- Xác minh file được cập nhật trong lần chạy hiện tại.
- So sánh class files và report metadata nếu quy trình hỗ trợ.
- Không upload report từ cache nếu không chứng minh nó thuộc đúng input/revision.

Chỉ kiểm tra timestamp có thể chưa đủ trên filesystem có độ phân giải thấp hoặc artifact được sao chép. Tốt hơn là ghi manifest chứa revision, build ID, tool version và danh sách report.

## 9. Kiểm tra test inventory và expected scope

Để phát hiện test suite biến mất, cần biết pipeline mong đợi chạy những suite nào.

Một test inventory có thể mô tả:

| Trường | Ví dụ |
| --- | --- |
| Module | billing-service |
| Suite | unit |
| Build task | test |
| Framework | JUnit Platform |
| Expected source root | src/test/java |
| Expected report | Surefire XML report |
| Minimum discovered tests | Theo baseline hoặc quy tắc module |
| Required in PR | yes |
| Required on main | yes |
| Owner | team-billing |

Với integration test:

| Trường | Ví dụ |
| --- | --- |
| Module | billing-service |
| Suite | integration |
| Build task | verify / integrationTest |
| Environment | Test database và service dependencies |
| Expected report | Failsafe hoặc Gradle test report |
| Required in PR | Theo risk/change scope |
| Required on main | yes |

Inventory cần được quản lý cùng build configuration. Khi module chủ đích không có test hoặc đổi chiến lược test, thay đổi inventory phải được review thay vì âm thầm giảm expected count.

### 9.1. Dùng baseline có kiểm soát

Số test có thể tăng/giảm hợp lệ khi suite được chia, gộp hoặc xóa test lỗi thời. Vì vậy, không nên đặt ngưỡng cứng dựa trên số test lịch sử mà không có cơ chế cập nhật.

Có thể kiểm tra:

- Số suite được discovery.
- Số test được discovery.
- Số test thực thi.
- Tỷ lệ skipped/aborted.
- Số test theo module và loại suite.
- Chênh lệch với baseline gần nhất.

Khi giảm vượt ngưỡng, yêu cầu owner xác nhận nguyên nhân và cập nhật inventory/baseline bằng một thay đổi có review.

### 9.2. Phân biệt test không tồn tại và test không chạy

Module có thể chưa có test theo thiết kế hoặc đang ở giai đoạn bootstrap. Đây là một trạng thái coverage/testing maturity cần được ghi nhận. Nó khác với module có test nhưng CI vô tình bỏ qua chúng.

Một ngoại lệ cho module không có test cần nêu:

- Phạm vi module và lý do.
- Người chịu trách nhiệm.
- Biện pháp kiểm tra thay thế nếu có.
- Thời hạn hoặc ngày review.
- Điều kiện để bắt đầu yêu cầu test.

Không nên dùng ngoại lệ vĩnh viễn để che một test task bị cấu hình sai.

## 10. Thiết kế quality gate fail-closed khi thiếu bằng chứng

Quality gate cần phân biệt policy violation với evidence failure. Nếu điều kiện bắt buộc không có dữ liệu, kết quả không được tự động pass.

### 10.1. Điều kiện evidence gate

Một gate có thể yêu cầu:

- Analysis task completed.
- Project/branch/commit metadata khớp event.
- Source files analyzed lớn hơn zero hoặc nằm trong expected range.
- Các module bắt buộc đều có analysis evidence.
- Required test suites đã chạy.
- Test reports hợp lệ và có testcase thực thi theo inventory.
- Không có test failure/error vượt chính sách.
- Coverage report hợp lệ khi coverage là điều kiện bắt buộc.
- Scanner đã import report và trả kết quả cuối.

Ngưỡng cụ thể phải dựa trên dự án. Không nên đặt một số source files hoặc test count chung cho tất cả module.

### 10.2. Trạng thái gate nên rõ ràng

| Gate state | Điều kiện | Hành động |
| --- | --- | --- |
| PASS | Đủ bằng chứng và mọi condition đều đạt. | Cho phép bước tiếp theo theo policy. |
| FAIL | Có bằng chứng hợp lệ cho thấy một condition không đạt. | Sửa finding, test hoặc metric. |
| INCOMPLETE | Thiếu analysis, test hoặc report bắt buộc. | Chạy lại hoặc điều tra pipeline; không coi là pass. |
| ERROR | Công cụ hoặc integration gặp lỗi khiến không thể đánh giá. | Xử lý hạ tầng/cấu hình và chạy lại an toàn. |
| STALE | Kết quả thuộc revision cũ hoặc bị thay thế. | Tạo analysis cho revision hiện tại. |
| NOT_APPLICABLE | Control không áp dụng theo policy đã phê duyệt. | Lưu lý do và bằng chứng về phạm vi áp dụng. |

Một số CI provider chỉ biểu diễn success/failure/cancelled. Có thể ánh xạ INCOMPLETE, ERROR và STALE thành check không thành công hoặc trạng thái chờ có giới hạn; phần log phải nêu nguyên nhân cụ thể.

### 10.3. Không để lỗi hạ tầng bị hiểu thành lỗi mã

Nếu scanner server timeout, test runner không khởi động hoặc artifact store không truy cập được, đó là evidence/infrastructure failure. Nó không chứng minh mã có finding, nhưng cũng không chứng minh mã đạt.

Pipeline có thể cho phép retry có giới hạn đối với lỗi tạm thời. Sau số lần thử tối đa, trạng thái vẫn phải là ERROR/INCOMPLETE và cần xử lý; không tự chuyển thành PASS để tránh chặn phát hành.

## 11. Ví dụ kiểm tra tự động trước khi đánh giá gate

Một bước validation độc lập có thể kiểm tra manifest do các job trước tạo ra.

~~~yaml
inspection_evidence:
  revision: COMMIT_SHA
  build:
    status: completed
    production_classes: present
    test_classes: present
  analysis:
    status: completed
    project: billing-service
    branch: pull-request
    source_files_analyzed: 428
    analysis_id: ANALYSIS_ID
  tests:
    unit:
      status: executed
      discovered: 146
      executed: 144
      skipped: 2
      failures: 0
      report: reports/unit-tests.xml
    integration:
      status: executed
      discovered: 28
      executed: 28
      skipped: 0
      failures: 0
      report: reports/integration-tests.xml
  coverage:
    status: imported
    report: reports/jacoco.xml
    executable_lines: 1200
    covered_lines: 1014
~~~

Các giá trị trên là dữ liệu giả định để minh họa. Manifest nên được tạo từ output thực tế của build tool, test runner và scanner; không nhập tay các con số trong pipeline bắt buộc.

Logic validation khái niệm:

~~~text
if revision != expected_revision:
    return STALE

if analysis.status != completed:
    return INCOMPLETE

if analysis.source_files_analyzed < expected_minimum:
    return INCOMPLETE

for suite in required_test_suites:
    if suite.status != executed:
        return INCOMPLETE
    if suite.discovered < suite.minimum_expected:
        return INCOMPLETE
    if suite.report is missing_or_invalid:
        return INCOMPLETE

if coverage_is_required:
    if coverage.report is missing_or_empty:
        return INCOMPLETE
    if coverage.revision != expected_revision:
        return STALE

evaluate_policy_findings_and_metrics()
~~~

Đây là logic khái niệm. Việc kiểm tra report XML phải parse cấu trúc và counters, không chỉ kiểm tra file có tồn tại. Expected minimum cần được lấy từ test inventory hoặc baseline có quản lý.

## 12. Chẩn đoán theo thứ tự để tìm nguyên nhân

Khi phát hiện analysis rỗng hoặc tests không chạy, hãy đi từ đầu pipeline tới cuối.

### Bước 1: Xác minh event và revision

Kiểm tra workflow được kích hoạt bởi push, pull request, schedule hay manual run. Xác nhận branch, PR ID và commit SHA. Một filter sai có thể khiến workflow chạy ở branch không mong muốn.

### Bước 2: Xác minh checkout và workspace

Kiểm tra repository root, source files, submodules, sparse checkout và working directory. Đảm bảo không dùng workspace còn output cũ từ lần chạy khác.

### Bước 3: Xác minh build graph

Kiểm tra lệnh build, active profiles, task graph và source sets. Xác nhận production/test source đã được compile.

### Bước 4: Xác minh test discovery và execution

Đọc log runner, số suite/test, passed/failed/skipped/aborted và report. Đối chiếu test inventory để tìm suite bị thiếu.

### Bước 5: Xác minh coverage

Kiểm tra agent, execution data, report task, XML counters, class files và source mapping. Đối chiếu revision/build ID.

### Bước 6: Xác minh scanner

Kiểm tra source scope, exclusions, project key, branch, task ID, file/component counts và analysis status.

### Bước 7: Xác minh gate

Đọc condition-level result và evidence references. Xác nhận gate thuộc analysis hiện tại và thiếu dữ liệu không bị coi là pass.

### Bước 8: Sửa nguyên nhân và chạy lại

Chỉ retry khi đã xác định lỗi có khả năng hồi phục hoặc đã sửa cấu hình. Sau khi chạy lại, xác minh report mới và revision mới trước khi kết luận.

## 13. Các nguyên nhân thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Scanner báo zero source files | Sai source path, working directory hoặc exclusions. | Kiểm tra source roots, log file count và patterns. |
| Scanner phân tích rất ít file | Chỉ một module được build/index hoặc project filter quá hẹp. | Kiểm tra module list và project model. |
| Analysis task không xuất hiện | Upload không chạy, credentials hoặc network lỗi. | Kiểm tra command, auth, endpoint và log upload. |
| Dashboard vẫn hiển thị kết quả cũ | Query sai branch/project hoặc task mới chưa hoàn tất. | Đối chiếu task ID, commit SHA và server status. |
| Test job màu xanh nhưng zero tests | Runner cho phép no-tests success hoặc discovery pattern sai. | Đặt điều kiện minimum tests và kiểm tra report. |
| Unit tests chạy nhưng integration tests mất | Failsafe/custom task không được gọi hoặc environment chưa sẵn sàng. | Kiểm tra lifecycle/task graph và suite inventory. |
| Tất cả tests bị skipped | Filter, tag, assumption hoặc điều kiện runtime. | Xem skip reason và chính sách skip. |
| Test report có timestamp cũ | Output không được dọn hoặc artifact cũ được tái sử dụng. | Tạo report mới trong workspace sạch và gắn build ID. |
| Coverage XML rỗng | Không có execution data hoặc report task sai. | Kiểm tra agent, test task, class directories và XML counters. |
| Coverage giảm về zero | Report thiếu, mapping sai hoặc class files khác revision. | Xác minh import status, revision và class/source mapping. |
| Gate pass dù thiếu report | Gate không có evidence condition hoặc wrapper mặc định pass. | Bổ sung evidence validation và fail-closed behavior. |
| Test count giảm sau đổi build plugin | Discovery convention hoặc provider thay đổi. | So sánh test inventory, include patterns và runner version. |

## 14. Theo dõi độ tin cậy theo thời gian

Một lần kiểm tra thủ công có thể phát hiện lỗi hiện tại, nhưng tổ chức cần metrics để biết pipeline có thường xuyên bỏ sót bằng chứng hay không.

Có thể theo dõi:

- Tỷ lệ analysis hoàn tất thành công.
- Tỷ lệ analysis có zero source files.
- Tỷ lệ module không có analysis evidence.
- Tỷ lệ test jobs bị skipped.
- Tỷ lệ test runs có zero tests discovered.
- Số test suites bắt buộc bị thiếu.
- Tỷ lệ report XML không hợp lệ hoặc không được tạo.
- Tỷ lệ coverage import thành công.
- Số lần gate ở trạng thái INCOMPLETE/ERROR/STALE.
- Thời gian từ pipeline start tới evidence complete.
- Tỷ lệ retry và tỷ lệ thành công sau retry.

Nên phân nhóm theo repository, module, branch, runner image và tool version để nhận diện lỗi có hệ thống. Ví dụ, nếu mọi module Java trên một runner image đều mất coverage report sau nâng JDK, vấn đề có thể nằm ở image hoặc plugin integration.

### 14.1. Cảnh báo theo thay đổi bất thường

Ngoài ngưỡng zero tuyệt đối, có thể cảnh báo khi:

- Source file count giảm vượt tỷ lệ đã định.
- Test discovery giảm mạnh so với baseline.
- Skipped ratio tăng đột ngột.
- Coverage report size hoặc counters giảm về zero.
- Một module biến mất khỏi analysis.
- Analysis duration giảm bất thường tới mức không đủ thời gian xử lý.

Các tín hiệu bất thường chỉ nên kích hoạt điều tra, vì thay đổi hợp lệ như xóa module hoặc chia test suite có thể làm số lượng giảm. Cần kết hợp metadata change và owner review.

## 15. Quản lý ngoại lệ cho module không có test hoặc source

Không phải mọi module đều có production code hoặc test. Một module có thể chỉ chứa schema, resources, documentation hoặc build conventions. Hệ thống cần cho phép khai báo không áp dụng mà không biến thiếu dữ liệu ngoài ý muốn thành pass.

Một ngoại lệ hợp lệ nên có:

- Module ID và phạm vi source/test.
- Lý do không có source hoặc test.
- Owner chịu trách nhiệm.
- Bằng chứng xác nhận module đúng là loại không cần suite đó.
- Biện pháp kiểm tra thay thế nếu phù hợp.
- Ngày phê duyệt và ngày review.
- Điều kiện làm ngoại lệ hết hiệu lực, ví dụ module bắt đầu chứa runtime code.

Khi module được mở rộng hoặc đổi vai trò, phải review ngoại lệ. Không dùng một exclusion toàn repository cho một module đặc biệt.

## 16. Những lỗi thiết kế cần tránh

**Chỉ kiểm tra exit code:** một số cấu hình có thể kết thúc thành công dù không có test hoặc source. Kiểm tra counts và report.

**Coi zero findings là chất lượng hoàn hảo:** scanner có thể không nhận source. Xác minh file/component counts và profile.

**Coi zero tests là test pass:** test runner có thể không tìm thấy test. Đối chiếu inventory và minimum expected.

**Chỉ kiểm tra report tồn tại:** report cũ có thể còn trong workspace. Kiểm tra timestamp, build ID, revision và nội dung.

**Gộp skipped với passed:** test bị skip không cung cấp cùng bằng chứng với test đã thực thi. Báo cáo riêng các trạng thái.

**Chỉ chạy unit tests nhưng báo toàn bộ tests pass:** integration hoặc contract suite có thể chưa chạy. Tách suite và required status.

**Dùng coverage report cũ:** report không khớp class files hiện tại. Tạo report mới và xác minh revision.

**Cho gate pass khi scanner timeout:** chưa có kết quả cuối không phải bằng chứng đạt. Dùng trạng thái INCOMPLETE hoặc ERROR.

**Dùng ngưỡng file/test count giống nhau cho mọi module:** quy mô và vai trò module khác nhau. Dùng inventory theo module.

**Không quản lý thay đổi baseline:** số file/test giảm hợp lệ có thể gây cảnh báo sai hoặc che việc mất suite. Review thay đổi inventory.

**Retry mù khi report rỗng:** lỗi cấu hình sẽ lặp lại và tiêu tốn runner. Chẩn đoán nguyên nhân trước khi retry.

## 17. Checklist xác minh analysis và test evidence

- [ ] Workflow chạy cho đúng event, repository, branch/PR và commit SHA.
- [ ] Checkout và working directory đúng repository root.
- [ ] Expected source roots và module list tồn tại trong workspace.
- [ ] Scanner scope, inclusions và exclusions đã được kiểm tra.
- [ ] Analysis task ID được ghi lại và trạng thái server là completed.
- [ ] Source file/component counts phù hợp expected scope hoặc có review khi thay đổi.
- [ ] Project key, branch và revision trong analysis khớp pipeline event.
- [ ] Quality profile và rule bắt buộc được bật.
- [ ] Production và test source được phân loại đúng.
- [ ] Test task bắt buộc xuất hiện trong task graph/workflow.
- [ ] Test source được compile và test runner discovery tìm thấy suite mong đợi.
- [ ] Số test discovered/executed/skipped/failed được ghi nhận.
- [ ] Không có test suite bắt buộc bị skip hoặc thiếu report.
- [ ] Unit, integration và suite bổ sung được báo cáo riêng.
- [ ] Test reports hợp lệ, thuộc build hiện tại và có testcase records.
- [ ] Coverage agent được gắn vào đúng test process.
- [ ] Execution data và XML report được tạo từ revision hiện tại.
- [ ] Coverage report có class/counter hợp lệ và được scanner import.
- [ ] Gate phân biệt PASS, FAIL, INCOMPLETE, ERROR, STALE và NOT_APPLICABLE.
- [ ] Thiếu source/test/report bắt buộc không thể tự động thành PASS.
- [ ] Ngoại lệ cho module không có test/source có owner, lý do và ngày review.
- [ ] Log lưu đủ revision, task ID, tool version, counts và report paths để truy vết.

Một kết quả continuous inspection chỉ đáng tin khi pipeline chứng minh được nó đã phân tích đúng mã và thực thi đúng tập kiểm thử. Phát hiện zero source files, zero tests, report rỗng hoặc kết quả stale giúp ngăn một lần chạy thiếu bằng chứng bị hiểu nhầm là chất lượng đạt. Khi evidence validation được đặt trước quality gate và trạng thái thiếu dữ liệu được thể hiện rõ, nhóm có thể tin vào kết quả phân tích và xử lý đúng nguyên nhân khi pipeline gặp sự cố.
